"""Both sides can run this module without a model or a browser."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from kflow import Result, Runner, Task, compile_flow
from kflow.builtins import registry
from kflow.exchange import (DATA, BOUNDARIES, checked_counts, index, schema,
                            validate_port, validate_node)
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent
FLOW = 'examples/bridge/flow.json'
PLUGINS = ['examples.bridge.judge_side', 'examples.bridge.rubrics_side']


class Browser:
    launches = opens = 0

    def run(self, node, ctx, folder):
        self.opens += 1
        (folder/'test.jpg').write_bytes(b'fixture')
        data = dict(frames=[node.id+'/test.jpg'], observations=[])
        if node.lazy:
            data['action'] = 'zoom'
        return Result(data)

    def close(self):
        pass


def run_fixture(root, reward=True, browser=Browser):
    reg = registry()
    for plugin in PLUGINS:
        reg.load(plugin)
    reg.add('test.tool', 'probe', lambda c,s: None)
    graph = json.loads((ROOT/FLOW).read_text())
    nodes = {node['id']:node for node in graph['nodes']}
    nodes['zoom'].update(use='test.tool', options={})
    if not reward:
        graph['nodes'].remove(nodes['reward'])
        nodes['report']['needs'].remove('reward')
    task = Task('demo','检查缩放','','chart','index.html')
    return Runner(compile_flow(reg,graph),browser_factory=browser).run(task,root/'out')


def examples():
    with tempfile.TemporaryDirectory() as tmp:
        run = run_fixture(Path(tmp))
    modules = run['modules']
    data = dict(task=dict(id='demo',query='检查缩放',answer='',workspace='chart',html='index.html'),
                request=dict(tool='zoom',reason='补测缩放'),
                model_header=dict(task_id='demo',node='visual',prompt='检查刻度',frames=['evidence/test.jpg']),
                result=modules['report'], tool=modules['zoom']['data'])
    data.update({name:modules[name]['data'] for name in DATA})
    return [dict(port=k,data=v) for k,v in data.items()] + [
        dict(port='frame',data=v) for v in run['frames'].values()]


class Exchange(unittest.TestCase):
    def setUp(self):
        self.data = {row['port']:row['data'] for row in examples()}

    def check(self, name):
        ctx = SimpleNamespace(node=name, inputs={k:Result(v) for k,v in self.data.items()},
                              image=lambda key: self.assertIn(key, ['evidence/test.jpg','zoom/test.jpg']),
                              task=SimpleNamespace(id='demo'))
        validate_node(ctx,Result(self.data[name]))

    def test_contract_files(self):
        self.assertEqual(json.loads((ROOT/'contracts/kline.v1.schema.json').read_text()),schema())
        rows = json.loads((ROOT/'contracts/example.json').read_text())
        self.assertEqual(rows, json.loads(json.dumps(examples())))
        self.assertEqual(set(self.data),set(DATA)|set(BOUNDARIES))
        for row in rows:
            validate_port(**row)
        self.assertEqual(self.data['report']['rl']['reward'],0.9)

    def test_disable_reward(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = run_fixture(Path(tmp),False)
        self.assertIsNone(run['modules']['report']['data']['rl'])

    def test_unavailable_tool_preserves_unknown(self):
        class Miss(Browser):
            def run(self, node, ctx, folder):
                result = super().run(node,ctx,folder)
                return Result({},'unavailable','miss') if node.lazy else result

        with tempfile.TemporaryDirectory() as tmp:
            run = run_fixture(Path(tmp),browser=Miss)
        modules = run['modules']
        self.assertEqual(modules['reward']['status'],'unavailable')
        report = modules['report']['data']
        self.assertEqual(report['unresolved'],['I1'])
        self.assertIsNone(report['rl'])
        self.assertIsNone(report['labels']['interaction'])
        self.assertNotIn('zoom/test.jpg',run['trace'][-1]['visible'])

    def test_missing_role(self):
        config = json.loads((ROOT/FLOW).read_text())
        reg = registry()
        for plugin in PLUGINS:
            reg.load(plugin)
        config['nodes'][2]['needs'].remove('rules')
        with self.assertRaises(ValueError):
            compile_flow(reg,config)

    def test_missing_duplicate_misrouted(self):
        rows = self.data['visual']['checks']
        for checks in ([],rows*2,self.data['finance']['checks']):
            self.data['visual']['checks'] = checks
            with self.assertRaises(ValueError):
                self.check('visual')

    def test_conclusion_requires_evidence(self):
        self.data['visual']['checks'][0]['frames'] = []
        with self.assertRaises(ValueError):
            self.check('visual')

    def test_review_requires_severity(self):
        next(r for r in self.data['review']['decisions'] if r['outcome']=='fail')['severity']=None
        with self.assertRaises(ValueError):
            self.check('review')

    def test_root_gate_and_conflict(self):
        decisions = index(self.data['review']['decisions'],'rule_id')
        rules = index(self.data['rules']['rules'],'id')
        decisions['F1'].update(outcome='fail',root='demo-root',level='S0')
        rules['F1']['gate'] = True
        self.assertEqual(checked_counts(rules,decisions),(True,dict(S0=1,S1=0,S2=0)))
        with self.assertRaises(ValueError):
            self.check('reward')

    def test_no_fabricated_scores(self):
        self.data['reward']['reward']=1
        with self.assertRaises(ValueError):
            self.check('reward')
        self.data['reward']['reward']=0.9
        self.data['review']['decisions'][0]['outcome']='unknown'
        for name in ('reward','report'):
            with self.assertRaises(ValueError):
                self.check(name)

    @unittest.skipUnless(os.getenv('KFLOW_BROWSER_TEST'),'requires Chromium')
    def test_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'run'
            cmd = [sys.executable,'pipeline.py','examples/rollouts.jsonl','--flow',FLOW,'--out',str(out)]
            for plugin in PLUGINS:
                cmd.extend(['--plugin',plugin])
            subprocess.run(cmd,check=True,cwd=ROOT)
            result = json.loads((out/'results.json').read_text())[0]['judge']
            self.assertEqual(result['exchange_status'],'ok')
            self.assertEqual(result['exchange']['rl']['reward'],0.9)
