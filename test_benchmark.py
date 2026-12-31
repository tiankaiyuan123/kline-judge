import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import benchmark as b
from benchmark import baselines, pipeline


class Benchmark(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ws = self.root/'chart'
        self.ws.mkdir()
        (self.ws/'index.html').write_text('<html></html>')
        self.manifest = self.root/'rollouts.jsonl'
        self.tasks = [dict(id=k, query='question '+k, answer='', workspace='chart', html='index.html')
                      for k in 'abcde']
        self.lock = self.root/'frozen'
        self.save()
        b.freeze(self.manifest, self.lock, 'B', .9)
        self.cohort = pipeline.read(self.lock/'cohort.json')
        self.human = self.lock/'human.jsonl'
        rows = [json.loads(line) for line in self.human.read_text().splitlines()]
        for row, problem in zip(rows, (True, False, True, False, None)):
            row['problem'] = problem
        self.human.write_text(''.join(json.dumps(row)+'\n' for row in reversed(rows)))
        self.truth = b.references(self.human, self.cohort['inputs'])
        self.paths = []
        for name in baselines.NAMES:
            records = []
            for key, score in zip('abcde', (.8, .9, .89, 1, .1)):
                labels = dict.fromkeys(b.ITEMS, 1)
                if key in 'ab':
                    labels['interaction'] = 0
                records.append(dict(id=key, judge=dict(id=key, status='scored', labels=labels),
                                    rl=dict(id=key, policy='B', reward=score,
                                            unavailable=['row'] if key == 'c' else [])))
            doc = baselines.bundle(name, 'live', self.cohort['inputs'], records, 1)
            self.paths.append(self.root/(name+'.json'))
            pipeline.write(self.paths[-1], doc)
        self.pair = baselines.join(*self.paths)

    def save(self):
        self.manifest.write_text(''.join(json.dumps(row)+'\n' for row in self.tasks))

    def test_cli_metrics(self):
        out = self.root/'score'
        with contextlib.redirect_stdout(io.StringIO()):
            b.main(['score', str(self.lock), *map(str,self.paths), '--out', str(out)])
        s = pipeline.read(out/'metrics.json')
        self.assertEqual(s['pending'], ['e'])
        self.assertEqual(s['annotated'], 4)
        self.assertEqual(s['unavailable'], ['c'])
        self.assertEqual(s['disagreements'], ['b','c','e'])
        self.assertEqual(s['v40']['false_positives'], ['b'])
        self.assertEqual(s['v40']['false_negatives'], ['c'])
        for name in ('precision','recall','accuracy','f1'):
            self.assertEqual(s['v40']['metrics'][name]['value'], .5)
            self.assertEqual(s['renxi']['metrics'][name]['value'], 1)
        self.assertEqual(s['renxi']['metrics']['accuracy']['denominator'], 4)

    def test_empty_denominator(self):
        self.assertIsNone(b.metrics([], 'renxi')['f1']['value'])

    def test_duplicate_deliveries(self):
        self.tasks[1]['query'] = self.tasks[0]['query']
        self.save()
        with self.assertRaisesRegex(ValueError, 'identical tasks'):
            b.freeze(self.manifest, self.root/'duplicate', 'B', 1)

    def test_reject_changed_inputs_before_start(self):
        (self.ws/'asset.js').write_text('change')
        with patch('subprocess.run') as proc, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                baselines.main(['run', str(self.manifest), '--only', 'v40', '--live',
                                '--allow-network', '--cohort', str(self.lock),
                                '--out', str(self.root/'no-run')])
            proc.assert_not_called()

    def test_invalid_annotations(self):
        row = json.loads(self.human.read_text().splitlines()[0])
        for bad in (dict(row, problem=1), dict(row, input_sha256='stale'), row):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.human.write_text(json.dumps(bad)+'\n'+json.dumps(row))
                b.references(self.human, self.cohort['inputs'])

    def test_offline_and_incomplete(self):
        with self.assertRaises(ValueError):
            b.evaluate(self.cohort, self.truth, dict(self.pair, mode='offline'))
        with self.assertRaises(ValueError):
            b.evaluate(dict(self.cohort, policy='C'), self.truth, self.pair)
        self.pair['rows'][0]['v40']['labels'].pop('interaction')
        with self.assertRaises(ValueError):
            b.evaluate(self.cohort, self.truth, self.pair)

    def test_threshold_bounds(self):
        for value in (0, 1.01, float('nan'), True):
            with self.assertRaises(ValueError):
                b.check_rule('B', value)
