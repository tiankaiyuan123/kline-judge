import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import batch31
import pipeline36
import common36
from common import digest
from gate36 import route

def responses():
    return {role:dict(action='none',question='',items=[dict(id=i,label=1,reason='已确认') for i in indexes])
            for role,indexes in [('visual',range(4)),('interaction',[4,7]),('finance',[5,6])]}

class Gate(unittest.TestCase):
    def test_gap(self):
        r=responses()
        r['interaction']['question']='拖选未命中'
        self.assertFalse(route(r,[])['trigger'])
        r['interaction']['action']='fresh_drag'
        self.assertTrue(route(r,[])['trigger'])
        self.assertTrue(route(r,['interaction'])['trigger'])
        self.assertFalse(route(r,['interaction','usability'])['trigger'])
    def test_disagreement(self):
        r=responses()
        r['visual']['action']='axis_scan'
        self.assertFalse(route(r,[])['trigger'])
        r['visual']['items'][0]['label']=0
        self.assertEqual(route(r,[])['reasons'],['primary_browser_disagreement'])
        r['visual']['items'][0]['label']=1
        r['interaction']['action']='fresh_drag'
        self.assertEqual(route(r,[])['reasons'],['multiple_specialists_need_evidence'])
        r['visual']['items'].pop()
        with self.assertRaises(ValueError):route(r,[])
    def test_stream(self):
        def collect(a,slots,trace,workers,common_probe):
            return [a,{'common36':common_probe(a)}]
        def score(c,pool,slots,run,row,ts):
            self.assertIn('demand36-',run)
            self.assertEqual(row[1]['common36']['a'],row[0])
            return dict(keep=1,items={'item':dict(label=1)})
        with tempfile.TemporaryDirectory() as d,patch.multiple(batch31,G=Path(d),render=lambda p,*_:p.name,prepare=collect),patch.object(batch31,'spec',lambda *a:None),patch.object(common36,'drag_trace',lambda a:{}),patch.object(common36,'protect',lambda a:set()),patch.object(common36,'collect_common',lambda a,root:dict(a=a)),patch.object(pipeline36,'judge',score):
            entries=[('first','q'),('second','q'),('first','q')]
            results=list(batch31.stream(entries,client=object(),run='dry',on_demand=True,workers=2))
            self.assertEqual(sorted(r[0] for r in results),[0,1,2])
            for _,path,_,err in results:
                self.assertFalse(err,str(err))
                self.assertTrue(path.is_file())
            with self.assertRaises(ValueError):
                list(batch31.stream(entries,client=object(),run='dry2',on_demand=True,adaptive=True))
    def test_evidence(self):
        with tempfile.TemporaryDirectory() as d,patch.object(common36,'D',Path(d)):
            def pic(n):
                p=Path(d)/n
                p.write_bytes(n.encode())
                return (n,p)
            protected=['base','priceLeft','priceRight','volLeft','volRight','selection','release']
            imgs=[pic(n)for n in protected+['zoom1','leave','restore','zoom2','width768']]
            frames={}
            for k in ['dragNarrow','volEdgeL','volEdgeR']:
                name,p=pic(k)
                frames[k]=dict(path=name,sha=digest(p.read_bytes()),flags=['possibleTextCut'] if k=='volEdgeL' else [])
            api=Mock()
            client=common36.Enriched(api,'a',dict(frames=frames))
            client.call('run','interaction-a','start',imgs)
            self.assertEqual(len(imgs),12)
            self.assertTrue(set(protected+['volEdgeL','dragNarrow'])<=set(dict(imgs)))
            self.assertIn('dragNarrow',api.call.call_args.args[2])
            self.assertIs(imgs,api.call.call_args.args[3])
            frames['volEdgeR']['sha']='invalid'
            with self.assertRaises(ValueError):common36.enrich('interaction',imgs,dict(frames=frames))

class Integration(unittest.TestCase):
    def test_judge_keeps_hover_and_review(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        from kline26 import save_once
        for ask in [False,True]:
            values=responses()
            if ask:
                values['interaction'].update(action='fresh_drag',question='拖选无法确认')
            row=['case',{'common36':dict(frames={})},None,None,{}]
            ts={}
            rec=dict(checks={},items={k:dict(label=1) for k in pipeline36.keys})
            with tempfile.TemporaryDirectory() as folder,ThreadPoolExecutor(2) as pool:
                def mock_expert(c,run,a,role):
                    save_once(Path(folder)/run/(role+'-'+a+'.json'),dict(value=values[role]))
                review=Mock(side_effect=lambda c,run,x:x)
                hv=Mock(return_value='paired')
                apply=Mock(side_effect=lambda r,v:r)
                after=Mock(return_value=rec)
                agent=Mock()
                with patch.multiple(pipeline36,G=Path(folder),expert=mock_expert,primary=lambda *a:rec,
                    plan=lambda *a:[('interaction','fresh_drag')],supplement=agent,initial_result=after,
                    confirm_hover=hv,screen=review,apply_hover=apply,evaluate=lambda x:x):
                    result=pipeline36.judge(object(),pool,threading.BoundedSemaphore(1),'dry',row,ts)
                self.assertEqual(agent.call_count,int(ask))
                self.assertEqual(after.call_count,int(ask))
                self.assertEqual(ts['agent_triggered'],ask)
                self.assertEqual(result['checks']['agent36']['trigger'],ask)
                hv.assert_called_once()
                review.assert_called_once()
                apply.assert_called_once_with(rec,'paired')

    def test_protect_original_signals(self):
        with tempfile.TemporaryDirectory() as d,patch.object(common36,'D',Path(d)):
            def pic(n):
                p=Path(d)/n
                p.write_bytes(n.encode())
                return n,p
            original=[pic('x'+str(i)) for i in range(11)]+[pic('zoom1')]
            n,p=pic('periodA')
            data=dict(frames={n:dict(path=n,sha=digest(p.read_bytes()),flags=['signal'])},protected=['zoom1'])
            self.assertEqual(common36.enrich('visual',original,data),(original,{}))

    def test_drag_dates_require_sent_frames(self):
        def sample(end):
            return {'rect':dict(x=0,y=0,width=640,height=300),
                    'geometry':[dict(text=[[10,280,20,296,'09/23'],[550,280,590,296,end],
                                           [280,30,310,50,'10/31'],[130,260,149,290,'11.20'],[110,260,149,290,'09/31']])],
                    'pop':[[[],'2026-10-09 开盘 12.00 其他内容']]}
        states={'cursorBefore':sample('10/14'),'selection':sample('10/08'),'release':sample('10/08')}
        rows=common36.timeline(states)
        self.assertEqual(rows['release']['popup'],['2026-10-09'])
        self.assertEqual(len(rows['selection']['ticks']),2)
        with tempfile.TemporaryDirectory() as folder:
            before,held=Path(folder)/'before',Path(folder)/'held'
            before.write_bytes(b'before')
            held.write_bytes(b'held')
            for key,v in rows.items():
                v['sha']=digest((before if key=='cursorBefore' else held).read_bytes())
            self.assertFalse(common36.trace_prompt(rows,[('cursorBefore',before)]))
            msg=common36.trace_prompt(rows,[('cursorBefore',before),('selection',held)])
            self.assertIn('"sameAs":"selection"',msg)
            self.assertNotIn('其他内容',msg)
            self.assertNotIn('10/31',msg)
        states['release']=states['cursorBefore']
        self.assertFalse(common36.timeline(states))
