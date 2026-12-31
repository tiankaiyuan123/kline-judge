import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from types import SimpleNamespace
import recall37,zoom37,current_kline,batch31,common36,pipeline36
from common import read,D
from results16 import keys

class Guard(unittest.TestCase):
    def test_svg(self):
        titles=[dict(type='svg',txt=f'2025-01-0{i} 开100 最高100 最低80 收90',visible='rect',x=20*i) for i in (1,2)]
        def test(q='',html='<svg>',base='aaaaaa',hits='bb'):
            return recall37.qualifies(q,html,titles,list(base),list(hits))
        self.assertTrue(test())
        self.assertFalse(test('输出一份静态网页'))
        self.assertFalse(test('不用悬停'))
        self.assertFalse(test(html='<style>.x:hover{}</style>'))
        self.assertFalse(test(html='<script src="chart.js"></script>'))
        self.assertFalse(test(base='aaaaab'))
        self.assertFalse(test(hits='ab'))
        titles[0]['txt']=titles[1]['txt']
        self.assertFalse(test())
    def test_wheel(self):
        one=dict(count=18,dates=['01','09'])
        two=dict(count=3,dates=['07','09'])
        self.assertTrue(zoom37.stuck([one]+[two]*4))
        self.assertFalse(zoom37.stuck([one]+[two]*3+[one]))
        self.assertFalse(zoom37.stuck([two]*5))
        self.assertFalse(zoom37.stuck([one]+[dict(count=3,dates=[])]*4))
    def test_early_exit_and_labels(self):
        x={'keep':0}
        self.assertIs(recall37.finish(x,None,None),x)
        row=dict(id='a',items={k:dict(label=1,findings=[]) for k in keys},keep=1,checks={})
        with patch.object(recall37,'evidence',return_value={'frames':[]}),patch.object(recall37,'clipping',return_value=None):
            changed=recall37.finish(row,None,None)
            self.assertEqual(changed['decision'],'不要')
            self.assertEqual(changed['items']['interaction']['label'],0)
            self.assertEqual(row['keep'],1)
            row['checks']['hover29']=dict(initial=dict(surface='readout',changed='yes'))
            self.assertEqual(recall37.finish(row,None,lambda:None)['keep'],1)
    def test_presets(self):
        with tempfile.TemporaryDirectory() as root,patch.multiple(batch31,G=Path(root),render=lambda p,*args:p.name,
             prepare=lambda a,slots,trace,workers,common_probe:[a,{'common36':{}},None,None,{}]),patch.object(batch31,'spec',lambda *x:None),patch.object(common36,'protect',lambda a:set()),patch.object(common36,'drag_trace',lambda a:{}),patch.object(pipeline36,'judge',lambda *args:dict(keep=1,items={k:dict(label=1)for k in keys})),patch.object(recall37,'after_review',side_effect=lambda x,*args:x)as guard:
            for i,opts in enumerate([{},dict(recall_guard=True)]):
                items=list(current_kline.stream([('abc','q')],client=object(),run=str(i),**opts))
                self.assertIsNone(items[0][3])
                self.assertIn(['demand36','recall37'][i],str(items[0][1]))
                self.assertEqual(guard.call_count,i)
