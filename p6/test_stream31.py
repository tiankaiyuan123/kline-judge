import unittest,tempfile,threading
from pathlib import Path
from unittest.mock import patch
import batch31 as b
class Stream(unittest.TestCase):
 def test_stream(self):
    active=threading.Event();calls=[]
    def render(p,q,slots):
        if p.name=='bad':raise ValueError('invalid chart')
        return p.name
    def collect(a,slots,t,workers):
        self.assertEqual(workers,3)
        if a=='broken':raise ValueError('probe failure')
        return [a]
    def score(c,j,s,r,data,t):
        calls.append(data[0])
        if data[0]=='first' and not active.wait(2):raise AssertionError('blocked')
        if data[0]=='second':active.set()
        return dict(keep=1,items={'test':dict(label=1)})
    entries=[(k,'q') for k in ['first','second','bad','first','broken','second','last']]
    with tempfile.TemporaryDirectory() as d,patch.multiple(b,G=Path(d),render=render,prepare=collect,judge=score),patch.object(b,'spec',lambda *a:None):
        results=list(b.stream(entries,client=object(),run='dry',pages=2,window=3,api=3,workers=3))
        self.assertEqual(sorted(r[0]for r in results),list(range(len(entries))))
        self.assertEqual(sorted([r[0] for r in results if r[3]]),[2,4],str(results))
        self.assertCountEqual(calls,['first','second','last'])
        for _,path,_,err in results:
            if not err:self.assertTrue(path.is_file())
        with self.assertRaises(FileExistsError):list(b.stream(entries,client=object(),run='dry'))
 def test_ref(self):
    text='优先同时引用 priceLeft 和 priceRight 等同一区域左右悬停图。'
    self.assertEqual(b.references(text,'interaction-1',[('priceLeft',1),('priceRight',1)]),text)
    alt=b.references(text,'interaction-2',[('selection',1),('release',1)])
    self.assertNotIn('priceLeft',alt)
    self.assertIn('selection',alt)
    self.assertIn('uncertain',alt)
