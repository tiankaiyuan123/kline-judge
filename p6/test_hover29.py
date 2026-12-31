from pathlib import Path
import tempfile,unittest
import hover29 as h
import gate29 as g
from common import read
from target26 import capture

class TestHover(unittest.TestCase):
    def test_demands(self):
        for q in ('悬停能看到价格','鼠标滑过看价格','指着哪根就能看当根的开高低收','指着某根能看到日期','鼠标放哪根','悬浮看成交量','hover price','移上去能看到涨幅','不要只在点击时显示，要有悬浮提示'):
            self.assertTrue(h.requirements(q)['required'],q)
        for q in ('不需要鼠标悬停','无须悬浮窗','无需悬停','鼠标点击弹窗','鼠标点某天浮窗里得有日期','鼠标拖动区间','不用悬停，点击即可','no hover','别提供悬浮窗'):
            self.assertFalse(h.requirements(q)['required'],q)
        for q in ('鼠标悬浮时弹出详情','我要悬浮窗','鼠标停某天弹出当天开收','鼠标划过时显示浮窗','tooltip'):
            self.assertTrue(h.requirements(q)['window'],q)
    def test_verdict(self):
        normal=h.requirements('悬停看价格')
        explicit=h.requirements('悬停弹出浮窗')
        obs=dict(surface='readout',changed='yes',top='ok',bottom='ok',frames=['a','b'],reason='左边和右边行情随日期更新')
        self.assertIsNone(g.violation(normal,obs))
        self.assertEqual(g.violation(explicit,obs),'missing_popup')
        self.assertEqual(g.violation(normal,dict(obs,surface='none',changed='no')),'missing_hover')
        self.assertEqual(g.violation(normal,dict(obs,changed='no')),'unchanged_readout')
        for field in ['top','bottom']:
            v=dict(obs,surface='popup',**{field:'cut'})
            self.assertEqual(g.violation(normal,v),'popup_clipped')
            self.assertTrue(g.need_confirm(normal,v,[]))
        with self.assertRaises(ValueError):g.validate_hover(dict(obs,frames=['a','a']),{'a','b'})
        with self.assertRaises(ValueError):g.validate_hover({},[])
        self.assertTrue(g.need_confirm(normal,dict(obs,changed='uncertain'),[]))
        self.assertTrue(g.need_confirm(normal,obs,[]))
        self.assertFalse(g.need_confirm(normal,dict(obs,frames=['priceLeft','priceRight']),[]))
        self.assertFalse(g.opposite(['w1100_left','w1280_right']))
        self.assertFalse(g.opposite(['w1100_left','w1100_topL']))
        self.assertTrue(g.opposite(['w1100_bottomR','w1100_topL']))
    def test_edges(self):
        html="""<html><meta charset="utf-8"><style>body{margin:0}canvas{height:100vh;width:100vw}#tip{position:fixed;pointer-events:none;background:white;font:20px/28px sans-serif;left:140px;}</style><canvas width=900 height=640></canvas><div id=tip></div><script>
        const tip=document.getElementById('tip');
        document.querySelector('canvas').onmousemove=e=>{
          tip.innerText='收盘价 '+(e.clientX/20).toFixed(2)+'元';
          tip.style.top=(e.clientY<150?-16:e.clientY>innerHeight-150?innerHeight-14:200)+'px';
        }</script></html>"""
        with tempfile.TemporaryDirectory() as f:
            d=Path(f);(d/'chart.html').write_text(html)
            capture(d,'chart.html',d/'frames',local_probe=h.capture_hover)
            obs=h.summarize(read(d/'frames'/'receipt.json')['hover29'])
            self.assertEqual(12,len(obs))
            for o in obs:
                self.assertTrue(o['hit'])
                name=o['name']
                if 'top' in name:self.assertTrue(any(x['text'][1]>0 for x in o['bounds']))
                elif 'bottom' in name:self.assertTrue(any(x['text'][3]>0 for x in o['bounds']))
                else:self.assertFalse(o['bounds'])
if __name__=='__main__':unittest.main()
