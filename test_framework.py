"""Acceptance tests for team presets, plugin imports and the previous API."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import framework
import kflow
import pipeline
from benchmark.baselines import load_preset
from modules.shared.builtins import registry

ROOT = pipeline.ROOT


class Framework(unittest.TestCase):
    def test_api_identity(self):
        for name in ('Result', 'Request', 'Task', 'Runner', 'Registry', 'compile_flow'):
            self.assertIs(getattr(framework, name), getattr(kflow, name))

    def test_plugin_graph(self):
        providers = registry()
        for team in ('renxi', 'tiankaiyuan'):
            providers.load('modules.' + team + '.plugin')
        nodes = framework.compile_flow(providers, pipeline.read(ROOT/'examples/bridge/flow.json'))
        self.assertEqual(nodes[-1].id, 'report')
        self.assertTrue(all(n.profile == 'kline.v1' for n in nodes))

    def test_config_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/'preset.json'
            for team in ('renxi','tiankaiyuan'):
                data = load_preset(ROOT/'configs'/(team+'.json'))
                for invalid in (dict(data, live=True), dict(data, allow_network=True),
                                dict(data, api=True), dict(data, baseline='unknown')):
                    pipeline.write(file, invalid)
                    with self.assertRaises(ValueError):
                        load_preset(file)

    def test_plans(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for name in ('kline/scoring/formal_reward.py', 'kline/scoring/reward_schemes.py',
                         'kline/__main__.py', 'evaluate'):
                (path/name).parent.mkdir(exist_ok=True, parents=True)
                (path/name).touch()
            def plan(*args):
                cmd = [sys.executable, 'baselines.py', 'run', 'examples/rollouts.jsonl',
                       '--plan', '--out', str(path/'out'), *args]
                return json.loads(subprocess.check_output(cmd, cwd=ROOT))
            for mode in ([], ['--live']):
                for name, team in [('v40','tiankaiyuan'), ('renxi','renxi')]:
                    extra = ['--rubrics', str(path)] if name == 'renxi' else []
                    self.assertEqual(plan('--only', name, *extra, *mode),
                                     plan('--config', 'configs/'+team+'.json', *extra, *mode))
            custom = path/'switches.json'
            pipeline.write(custom, dict(api=1,baseline='v40',rows=False,reset=False,
                                        rank=False,controls='off'))
            result = plan('--config', str(custom), '--live')
            self.assertIn('review.standard',result['stages'])
            self.assertNotIn('hover.dates',result['stages'])
            self.assertFalse((path/'out').exists())

    def test_legacy_schema_command(self):
        schema = subprocess.check_output([sys.executable, 'kflow/exchange.py'], cwd=ROOT)
        self.assertEqual(json.loads(schema), pipeline.read(ROOT/'contracts/kline.v1.schema.json'))
