import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

from kflow import Finding, Registry, Request, Result, Runner, Task, compile_flow


class FakeBrowser:
    launches = 0
    opens = 0

    def run(self, node, ctx, folder):
        self.opens += 1
        (folder/'image.jpg').write_bytes(b'fixture')
        return node.spec.handler(ctx,None)

    def close(self):
        pass


class Contract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.task = Task('test/id','chart','',self.root,'plot.html')
        self.reg = Registry()
        self.reg.add('shot','probe',lambda c,s:Result({'frame':c.node+'/image.jpg'}))
        self.reg.add('route','agent',lambda c:Result() if 'tool' in c.inputs else Request('tool','inspect'))
        self.reg.add('sink','report',lambda c:Result())
        self.snap = dict(id='base',use='shot')
        self.tool = dict(id='tool',use='shot',lazy=True)
        self.agent = dict(id='first',use='route',tools=['tool'])

    def build(self,*rows):
        return compile_flow(self.reg,dict(api=1,nodes=list(rows)))

    def run_case(self,*rows):
        return Runner(self.build(*rows),browser_factory=FakeBrowser).run(self.task,self.root/'out')

    def test_cycle_missing_disabled_and_bad_id(self):
        for rows in [
            [dict(self.snap,id='../x')], [self.snap,self.snap],
            [dict(self.snap,needs=['missing'])],
            [dict(self.snap,enabled=False),dict(id='report',use='sink',needs=['base'])],
            [dict(self.snap,needs=['base'])],
            [dict(self.tool,needs=['first']),self.agent]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.build(*rows)

    def test_typed_dependencies(self):
        self.reg.add('j','judge',lambda c:Result(),inputs={'base':'probe'})
        with self.assertRaises(ValueError):
            self.build(dict(id='base',use='sink'),dict(id='j',use='j',needs=['base']))

    def test_shared_tool(self):
        report=self.run_case(self.agent,self.tool,dict(self.agent,id='second'))
        self.assertEqual(report['browser']['contexts'],1)
        calls=[row['calls'][0]['cached'] for row in report['trace'] if row['calls']]
        self.assertEqual(calls,[False,True])

    def test_unused_probe_never_opens(self):
        report=self.run_case(dict(id='done',use='sink'),self.tool)
        self.assertEqual(report['unused_tools'],['tool'])
        self.assertEqual(report['browser']['contexts'],0)

    def test_budget_and_whitelist(self):
        result=self.run_case(self.tool,dict(self.agent,required=False,budget=0),
                             dict(id='other',use='route',required=False))
        self.assertEqual(result['browser']['contexts'],0)
        self.assertTrue(all(m['status']=='error' for m in result['modules'].values()))

    def test_forged_and_changed_frame(self):
        def judge(ctx):
            key='base/image.jpg'
            if ctx.node=='tamper':
                (self.root/'out'/key).write_bytes(b'other')
            return Result(findings=(Finding('axis','mild','test',(key,)),))
        self.reg.add('j','judge',judge)
        report=self.run_case(self.snap,dict(id='unrelated',use='j',required=False),
                             dict(id='tamper',use='j',needs=['base'],required=False))
        for name in ('unrelated','tamper'):
            self.assertEqual(report['modules'][name]['status'],'error')

    def test_provider_permissions_and_limit(self):
        self.reg.model('provider',lambda r:{})
        self.reg.model('mock',lambda r:{},online=False)
        self.reg.add('twice','judge',lambda c:(c.ask('a'),c.ask('b'),Result())[-1])
        n=dict(id='j',use='twice',model='provider')
        with self.assertRaises(ValueError):
            self.build(n)
        report=self.run_case(dict(n,model='mock',required=False))
        self.assertEqual(report['modules']['j']['status'],'error')
        self.assertEqual(len(report['trace'][0]['model_requests']),1)

    def test_invalid_reward_stops_publish(self):
        self.reg.add('bad','reward',lambda c:Result({'reward':1.01}))
        with self.assertRaises(RuntimeError):
            self.run_case(dict(id='score',use='bad'),dict(id='sink',use='sink',needs=['score']))
        report=json.loads((self.root/'out/flow.json').read_text())
        self.assertEqual(report['modules']['sink']['status'],'skipped')

    def test_runaway_stops_actions_but_allows_reports(self):
        self.reg.add('hover.dpr2','probe',lambda c,s:Result({'status':'hover_canvas_growth'}))
        report=self.run_case(dict(id='guard',use='hover.dpr2',dpr=2),
                             dict(self.snap,needs=['guard']),dict(id='end',use='sink',needs=['base']))
        self.assertEqual(report['browser']['contexts'],1)
        self.assertEqual(report['modules']['base']['reason'],'hover_canvas_growth')
        self.assertEqual(report['modules']['end']['status'],'ok')


@unittest.skipUnless(os.environ.get('KFLOW_BROWSER_TEST'), 'set KFLOW_BROWSER_TEST=1')
class Demo(unittest.TestCase):
    def test_shared_zoom(self):
        root=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'run'
            subprocess.run([sys.executable,'pipeline.py','examples/rollouts.jsonl',
                            '--plugin','examples.team_plugin','--flow','examples/team.json',
                            '--out',str(dest)],cwd=root,check=True)
            report=json.loads((dest/'case-0/flow.json').read_text())
            self.assertEqual(report['browser'],dict(launches=1,contexts=2))
            self.assertEqual([c['cached'] for e in report['trace'] for c in e['calls']],[False,True])
            self.assertEqual(set(report['frames']),set(report['modules']['review']['data']['received']))
            self.assertEqual(len(report['frames']),4)


if __name__=='__main__':
    unittest.main()
