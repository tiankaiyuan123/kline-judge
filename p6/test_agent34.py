"""Real offline browser fixtures and recording client for V34. No network needed."""
import copy
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import agent34
import explore34
from common import read
from kline26 import save_once
from target26 import capture

SPEC=dict(op='hover',pane='price',x=.25,y=.42)

def sample():
    return dict(items=[dict(id=i,label=1,reason='证据完整',frame='base') for i in [4,7]],
                action='none',question='读数是否跟随光标',probe=SPEC)

class Tests(unittest.TestCase):
    def test_constraints(self):
        for change in [dict(op='evaluate'),dict(path='/'),dict(pane='body'),dict(y=1.4),
                       dict(y=float('nan')),dict(x=True),dict(x=.01),dict(x='0.2')]:
            with self.assertRaises(ValueError):explore34.validate(SPEC|change)
        self.assertEqual(explore34.validate(SPEC),SPEC)

    def test_review_pins(self):
        prior=sample()
        prior['items'][0]['frame']='p11'
        imgs=[('base',None)]+[('p'+str(i),None) for i in range(1,12)]
        more=[(k,None) for k in ['pointA','pointB','pointOut']]
        selected=agent34.pack(imgs,prior,more)
        self.assertEqual(len(selected),12)
        self.assertIn(('p11',None),selected)
        self.assertEqual(selected[-3:],more)
        new=copy.deepcopy(prior);new['probe']=None
        new['items'][0].update(label=0,reason='当前日期比真实位置晚一天')
        with self.assertRaises(ValueError):agent34.checked(new,'interaction',selected,last=True,prior=prior)
        new['items'][0]['frame']='pointA'
        agent34.checked(new,'interaction',selected,last=True,prior=prior)
        with self.assertRaises(ValueError):agent34.checked(prior,'interaction',selected,last=True)
        with self.assertRaises(ValueError):agent34.checked(prior,'interaction',[('base',None)])

    def test_browser_feedback(self):
        # No pixel response forces a different physical point. A working chart exits immediately.
        for handler,tries in [('',2),('onmousemove="this.style.background=event.clientX<600?\'red\':\'blue\'"',1)]:
            with tempfile.TemporaryDirectory() as fd:
                root=Path(fd)
                (root/'index.html').write_text('<canvas width=1100 height=440 '+handler+'></canvas>')
                out=root/'shots'
                with patch.object(explore34,'package',return_value=(root,'index.html')):
                    frames,r=explore34.explore('test',SPEC,out)
                    self.assertEqual(len(frames),3)
                    self.assertEqual(len(r['steps']),tries)
                    if tries==2:self.assertNotEqual(r['steps'][0]['point'],r['steps'][1]['point'])
                    with self.assertRaises(ValueError):explore34.explore('test',SPEC|{'x':.6},out)

    def test_feedback_loop(self):
        slots=threading.BoundedSemaphore(1)
        for needed in (False,True):
            with tempfile.TemporaryDirectory() as fd:
                root=Path(fd)
                path=root/'plot.jpg';path.write_bytes(b'jpeg')
                calls=[]
                test=self
                class Client:
                    def call(self,run,task,prompt,imgs,validate):
                        test.assertTrue(slots.acquire(False))
                        slots.release()
                        calls.append(task)
                        v=sample()
                        if len(calls)>1 or not needed:v['probe']=None
                        validate(v)
                        save_once(root/run/(task+'.json'),dict(value=v))
                        return v
                def tool(a,spec,out):
                    self.assertFalse(slots.acquire(False))
                    self.assertEqual(spec,SPEC)
                    return [(k,path) for k in ['pointA','pointB','pointOut']],dict(steps=[{'hit':True}],selected=0)
                with patch.multiple(agent34,G=root,packet=lambda *a:dict(request='signature'),explore=tool):
                    agent34.step(Client(),slots,'run','id','interaction','', [('base',path)],dict(sentFrames=['base'],attempts=[]))
                self.assertEqual(len(calls),1+int(needed))
                audit=read(root/'run/actions-interaction-id.json')
                self.assertEqual(audit['adaptive']['extraCalls'],int(needed))
                self.assertIsNone(read(root/'run/follow-interaction-id.json')['value']['probe'])
