import tempfile
from pathlib import Path
import unittest
from PIL import Image
from common import digest
from probe40 import collect, days_for, dates, split, verdict
from risk40 import hint
from severity38 import hover_pair


class Probe40(unittest.TestCase):
    def test_dates(self):
        self.assertFalse(dates('2026年2月29日'))
        self.assertTrue(split(['2026-12-11','2026-12-14','2026-12-14']))
        self.assertFalse(split(['2026-12-11','2026-12-14','2026-12-11']))
        self.assertFalse(split(['2026-12-11',None,'2026-12-14']))

    def test_guard(self):
        self.assertEqual(collect(None,None,'.','hover_canvas_growth')['skip'],'hover_canvas_growth')

    def test_buttons(self):
        self.assertEqual(days_for('近三个月'),93)
        self.assertEqual(days_for('近半年'),186)
        self.assertIsNone(days_for('复位（近20日）'))
        s=dict(active=[True,False],chart='a',span=20,ticks=3)
        t=dict(s,active=[False,True])
        self.assertEqual(verdict([s,t,s],20),'insufficient_history')
        self.assertEqual(verdict([s,s,s],1),'unavailable')
        self.assertEqual(verdict([s,t,t],0),'unavailable')
        self.assertEqual(verdict([s,dict(t,chart='b'),s],20),'changed')
        self.assertEqual(verdict([s,t,dict(s,chart='b')],20),'inconclusive')

    def test_ranking(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audit = dict(samples=[],images={})
            for width in (1280,1100):
                for key in ('idle','left','right'):
                    name=f'w{width}_{key}'
                    path=root/(name+'.jpg')
                    Image.new('RGB',(120,100),'white' if key=='idle' or width==1280 else 'black').save(path)
                    audit['images'][name]=digest(path.read_bytes())
                    audit['samples'].append(dict(name=name,hit=True))
            pics=[]
            hover_pair(audit,root,pics,ranked=True)
            self.assertEqual([p.stem for _,p in pics],['w1100_idle','w1100_left','w1100_right'])
            self.assertIsNone(hover_pair(audit,root,pics*4,ranked=True))

    def run_chart(self, broken):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            html="""<!doctype html><meta charset=utf-8><style>button.on{color:red}</style>
            <div><button class=on>近20日</button><button>近60日</button></div>
            <canvas width=800 height=400></canvas><div id=tip></div>
            <script>
            const faulty=FAULTY, canvas=document.querySelector('canvas'), g=canvas.getContext('2d');
            function draw(n){
              g.clearRect(0,0,800,400);
              for(let i=0;i<20;i++)g.fillRect(40+i*32,60+5*i+n,20,20);
              g.fillText('2026-01-01',20,360);g.fillText('2026-05-01',600,360);
            }
            draw(0);
            canvas.onmousemove=e=>{
              const i=Math.floor((e.offsetX-40+(faulty?22:0))/32)+1;
              tip.textContent='2026-01-'+String(i).padStart(2,'0');
            };
            canvas.onmouseleave=()=>tip.textContent='';
            const buttons=[...document.querySelectorAll('button')];
            buttons.forEach((b,i)=>b.onclick=()=>{
              buttons.forEach(t=>t.className=t===b?'on':'');
              draw(faulty?0:30*i);
            });
            </script>"""
            (root/'chart.html').write_text(html.replace('FAULTY',str(broken).lower()))
            return collect(root,'chart.html',root/'proof','no_trigger')

    def test_real_browser_faults(self):
        data=self.run_chart(True)
        self.assertEqual(data['rows'],'candidate',data)
        self.assertEqual(data['range'],'candidate',data)
        self.assertIn('近20日',hint(data))

    def test_real_browser_control(self):
        data=self.run_chart(False)
        self.assertEqual(data['rows'],'observed',data)
        self.assertEqual(data['range'],'changed',data)
        self.assertEqual(hint(data),'')

    def test_candidates_reach_only_interaction(self):
        from unittest.mock import Mock
        from common36 import Enriched
        client=Mock()
        wrapper=Enriched(client,'a',dict(hint40='candidate40'))
        from unittest.mock import patch
        with patch('common36.enrich',return_value=([],None)):
            wrapper.call('r','interaction-a','prompt',[])
            self.assertIn('candidate40',client.call.call_args.args[2])
            wrapper.call('r','visual-a','prompt',[])
            self.assertNotIn('candidate40',client.call.call_args.args[2])

    def test_stream40(self):
        from test_hover39 import (record, state, sample, patch, Mock, batch31, common36, hover39,
                                  probe28, state38, pipeline36, recall37, current_kline, read)
        previous=record("usability")
        previous["items"]["usability"]["expert"]["severity"]="mild"
        alert=dict(verified=True,status="hover_canvas_growth",receipt="proof",
                   frames=["before.jpg","entry.jpg","move.jpg"],
                   states=sample(state(800),state(1600),state(3200)))
        with (tempfile.TemporaryDirectory() as tmp,
              patch.multiple(batch31,G=Path(tmp),render=lambda *a:"one",
                prepare=lambda *a,**kw:["one",{"common36":{}},None,None,{}]),
              patch.object(batch31,"spec",lambda *a:None),
              patch.object(probe28,"package",return_value=(None,None)),
              patch.object(common36,"protect",return_value=set()),
              patch.object(common36,"drag_trace",return_value={}),
              patch.object(state38,"collect") as reset,
              patch.object(hover39,"collect",return_value=alert) as guard,
              patch.object(pipeline36,"judge",return_value=previous),
              patch.object(recall37,"after_review",side_effect=lambda r,*a:r)):
            for run,client in [("offline",None),("scored",Mock())]:
                (_,path,ts,err),=current_kline.stream([("one","query")],client=client,
                            run=run,probe40=True,browser_slots=1)
                self.assertIsNone(err)
                self.assertEqual(ts["hover39_status"],"hover_canvas_growth")
                if client is None:
                    self.assertIsNone(path)
                else:
                    self.assertIn("probe40-",str(path))
                    result=read(path)
                    self.assertEqual(result["checks"]["probe40"]["skip"],"hover_canvas_growth")
                    self.assertEqual(result["labels"]["usability"],0)
                    self.assertEqual(result["severities"],["mild","severe"])
                    self.assertEqual(result["issues"][-1]["kind"],alert["status"])
                    self.assertNotIn("keep",result)
            self.assertEqual(guard.call_count,2)
            reset.assert_not_called()


    def test_period_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            html="""<!doctype html><meta charset=utf-8><style>.on{color:red}</style>
            <div><button class=on>日K</button><button>周K</button></div>
            <canvas width=800 height=400></canvas><script>
            const ctx=document.querySelector('canvas').getContext('2d');
            for(let i=1;i<=5;i++)ctx.fillText('2026-01-0'+i,120*i,350);
            const bs=[...document.querySelectorAll('button')];
            bs.forEach(b=>b.onclick=()=>bs.forEach(t=>t.className=t===b?'on':''));
            </script>"""
            (root/'chart.html').write_text(html)
            result=collect(root,'chart.html',root/'proof','no_trigger')
            self.assertEqual(result['period'],'candidate',result)
            self.assertEqual(result['candidates'],['period'])
