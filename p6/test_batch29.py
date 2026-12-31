"""No paid calls. Test that a delayed page cannot hold a completed peer."""
from unittest.mock import patch
import unittest,threading,time
import batch29 as b
from gate29 import HoverClient
class Scheduling(unittest.TestCase):
    def test_async(self):
        event=threading.Event()
        def prepare(directory,question,workers,slots,rendered):
            n=directory.name
            if n=='slow' and not event.wait(5):raise RuntimeError('head-of-line blocking')
            if n=='bad':raise RuntimeError('isolated failure')
            return n,None,None,None,None
        def complete(v,o):
            if v['id']=='fast':event.set()
            return v
        def run(c,r,row):return row
        class NoApi:pass
        with patch.object(b,"spec",lambda *x:None),patch.multiple(b,render=lambda d,*x:d.name,prepare=prepare,expert=lambda *x:None,plan=lambda *x:[],initial_result=lambda run,a,*x:dict(id=a),screen=run,confirm_hover=lambda *x:None,apply_hover=complete,save_once=lambda *x:None):
            d,e=b.run_batch([('slow','q'),('fast','q'),('bad','q')],client=NoApi(),pages=2,workers=1,api=2)
        self.assertEqual(set(d),{0,1},str(e))
        self.assertEqual(set(e),{2})
        self.assertTrue(event.is_set())
    def test_parallel_hover(self):
        entered=threading.Event()
        def prepare(directory,question,workers,slots,rendered):
            return 'case',None,None,None,None
        def confirm(*args):
            if not entered.wait(3):raise AssertionError('unable to overlap follow-up')
            return 'case'
        def follow(*args):
            entered.set()
        with patch.object(b,'spec',lambda *x:None),patch.multiple(b,render=lambda d,*x:d.name,prepare=prepare,expert=lambda *x:None,
                 plan=lambda *x:[('interaction','probe')],follow=follow,
                 initial_result=lambda *x:dict(id='case'),screen=lambda c,r,v:v,
                 confirm_hover=confirm,apply_hover=lambda r,o:r,save_once=lambda *x:None):
            result,errors=b.run_batch([('case','q')],client=object(),api=2)
        self.assertEqual(errors,{})
        self.assertIn(0,result)
    def test_follows_overlap_and_free_browser(self):
        slots=threading.BoundedSemaphore(1)
        barrier=threading.Barrier(2,timeout=3)
        calls=[]
        class Fake:
            def call(self,role):
                barrier.wait()
                with slots:calls.append(role)
        def send(c,run,a,role,operation):
            self.assertFalse(slots.acquire(False))
            c.call(role)
        with patch.multiple(b,plan=lambda *x:[('visual','a'),('interaction','b')],follow=send):
            with b.ThreadPoolExecutor(2) as pool:b.submit_followups(Fake(),pool,slots,'run','a')
        self.assertCountEqual(calls,['visual','interaction'])
    def test_browser_limit(self):
        with self.assertRaises(ValueError):b.run_batch([],browser_slots=0)
    def test_extension(self):
        seen=[]
        class Stub:
            def call(self,*args,**kwargs):
                seen.append((args,kwargs))
                raise ValueError(args[0])
        def extended(*args,**kwargs):
            seen.append((args,kwargs))
            return 'ok'
        c=b.BoundedClient(Stub(),1,extended)
        self.assertEqual(c.call('truncation','task','prompt',images=['same']),'ok')
        self.assertEqual(seen[0],seen[1])
        with self.assertRaises(ValueError):c.call('invalid')
        with self.assertRaises(ValueError):b.BoundedClient(Stub(),1).call('truncation')
        self.assertEqual(len(seen),4)
    def test_limit(self):
        class Stub:
            def __init__(self):
                self.count=self.peak=0
                self.lock=threading.Lock()
            def call(self,n):
                with self.lock:
                    self.count+=1
                    self.peak=max(self.peak,self.count)
                time.sleep(.03)
                with self.lock:self.count-=1
        fake=Stub()
        c=b.BoundedClient(fake,3)
        with b.ThreadPoolExecutor(12) as t:list(t.map(c.call,range(30)))
        self.assertEqual(fake.peak,3)
    def test_required_in_prompt(self):
        class Stub:
            def call(self,run,task,prompt,images,validate):
                self.prompt=prompt
                validate({'items':[]})
        stub=Stub()
        c=HoverClient(stub,'case',{'request':{'required':True,'window':True}})
        with self.assertRaisesRegex(ValueError,'hover'):c.call('run','interaction-case','prompt')
        self.assertIn('只有固定栏更新不能替代浮窗',stub.prompt)
        self.assertIn('bottom',stub.prompt)
        self.assertIn('top',stub.prompt)
if __name__=='__main__':unittest.main()
