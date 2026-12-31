import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import pipeline as p

SAMPLE = p.ROOT/'examples/rollouts.jsonl'
EXTERNAL = os.getenv('RUBRICS_TEST_ROOT')


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def parse(self,*args):
        return p.parse([str(SAMPLE),'--out',str(self.root/'out'),*args])

    def test_no_model_by_default(self):
        a = self.parse()
        self.assertEqual(a.engine,'fast')
        self.assertFalse(a.live_v40)
        self.assertFalse(a.allow_network)
        self.assertEqual(a.reward,'off')
        self.assertFalse(p.switches(a)['reset'])

    def test_active_stages(self):
        a=self.parse('--no-rows','--controls','off')
        self.assertEqual(p.stages(a,p.switches(a)),['validate','hover.dpr2','join.id'])
        a=self.parse('--engine','v40','--live-v40','--plan','--no-rank','--no-reset')
        stages=p.stages(a,p.switches(a))
        self.assertIn('review.standard',stages)
        self.assertNotIn('zoom.reset',stages)

    def test_rejects_conflicts(self):
        for opts in (['--live-v40'],['--engine','v40','--live-v40'],['--reward','live'],
                     ['--rank'],['--engine','off'],['--controls','rubrics'],['--policy','D']):
            with self.subTest(opts=opts), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.parse(*opts)

    def test_plan_never_executes(self):
        a = self.parse('--engine','v40','--live-v40','--plan','--no-rank')
        with patch('subprocess.run',side_effect=AssertionError),contextlib.redirect_stdout(io.StringIO()):
            p.run(a)
        self.assertFalse(a.out.exists())

    def test_invalid_paths_and_duplicates(self):
        a = self.parse()
        a.manifest = self.root/'manifest'
        item = json.loads(SAMPLE.read_text())
        item['workspace']=str(SAMPLE.parent/item['workspace'])
        a.manifest.write_text((json.dumps(item)+'\n')*2)
        with self.assertRaises(ValueError):
            p.load_manifest(a)
        item['html']='../fixture/index.html'
        a.manifest.write_text(json.dumps(item))
        with self.assertRaises(ValueError):
            p.load_manifest(a)

    def test_rewards_must_match(self):
        row=dict(id='a',reward=.8,policy='B')
        for records in ([],[row,row],[dict(row,id='x')],[dict(row,policy='A')],
                        [dict(row,errors={'row':'invalid'})],[dict(row,reward=float('nan'))]):
            with self.assertRaises(ValueError):
                p.normalize({'a':{}},records,'B')

    @unittest.skipUnless(EXTERNAL,'set RUBRICS_TEST_ROOT')
    def test_real_ledger(self):
        args = self.parse('--engine','off','--reward','ledger','--rubrics',EXTERNAL)
        with contextlib.redirect_stdout(io.StringIO()):
            p.run(args)
        entry, = p.read(args.out/'results.json')
        self.assertIsNone(entry['judge'])
        self.assertEqual(entry['rl']['reward'],.89)
        self.assertEqual(entry['rl']['counts'],{'S0':0,'S1':1,'S2':1})
        with self.assertRaises(FileExistsError):
            p.run(args)

    @unittest.skipUnless(EXTERNAL,'set RUBRICS_TEST_ROOT')
    def test_external_browser_and_switches(self):
        ws=self.root/'chart'
        ws.mkdir()
        (ws/'index.html').write_text("""<!doctype html><meta charset=utf-8>
        <h1>收盘价 前复权</h1><button>前复权</button><button>后复权</button>
        <canvas width=700 height=330></canvas>
        <script>
        const chart=document.querySelector('canvas').getContext('2d');
        const btns=[...document.querySelectorAll('button')];
        btns.forEach((btn,mode)=>btn.onclick=()=>{
          btns.forEach(other=>other.setAttribute('aria-pressed',String(other===btn)));
          chart.clearRect(0,0,700,330);
          for(let i=0;i<24;i++)chart.fillRect(i*26+12,60+i*(mode+1),12,18);
        });
        btns[0].click()
        </script>""",encoding='utf8')
        f=self.root/'data.jsonl'
        f.write_text(json.dumps(dict(id='a/1',workspace='chart',html='index.html',query='复权')))
        def invoke(name,controls):
            dest=self.root/name
            subprocess.run([sys.executable,str(p.ROOT/'pipeline.py'),str(f),'--out',str(dest),
                            '--no-rows','--controls',controls,'--rubrics',EXTERNAL],check=True)
            return p.read(dest/'results.json')[0]['judge']['interaction']
        data=invoke('enabled','rubrics')
        self.assertEqual(data['rows'],'disabled')
        self.assertEqual(data['candidates'],['adjustment'],data)
        self.assertEqual(len(data['rubrics']['evidence']),3)
        off=invoke('disabled','off')
        self.assertNotIn('rubrics',off)
        self.assertEqual(off['skip'],'disabled')

    def test_live_transport_mapping_without_network(self):
        a=self.parse()
        a.rubrics=self.root
        rows={'one':dict(id='one'),'two':dict(id='two')}
        reply=[dict(id=k,reward=.6,policy='B') for k in reversed(rows)]
        with patch('subprocess.run',return_value=subprocess.CompletedProcess([],0,json.dumps(reply))) as call:
            data=p.live_rewards(a,rows,self.root)
        self.assertEqual(data['one']['id'],'one')
        self.assertIn('--cache',call.call_args.args[0])


if __name__=='__main__':
    unittest.main()
