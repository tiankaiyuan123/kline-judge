from copy import deepcopy
import unittest
from unittest.mock import patch
from post28 import volume_missing,stale_table

class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.obs=dict(errors=[],panels=[dict(w=900,h=400,i=0,y=100),dict(w=900,h=120,i=1,y=510,volume=True)],
            trials=[dict(role=r,panel=1,points=[dict(hit=True,popup=i==0,text=str(j*i),pixels=str(j*i)) for j in range(6)])
                    for r,i in [('main',0),('volume',1)]])
        for k,t in enumerate(self.obs['trials']):
            for j,p in enumerate(t['points']):
                p.update(text=str((1-k)*j),pixels=str((1-k)*j))
    def test_only_unresponsive_adjacent_panel(self):
        self.assertTrue(volume_missing(self.obs))
        for key,val in [('hit',False),('popup',True),('text','changed'),('pixels','changed')]:
            obs=deepcopy(self.obs)
            obs['trials'][1]['points'][2][key]=val
            self.assertFalse(volume_missing(obs))
        self.obs['panels'][1]['y']=800
        self.assertFalse(volume_missing(self.obs))
    def test_require_main_control(self):
        self.obs['trials'][0]['points'][1]['popup']=False
        self.assertFalse(volume_missing(self.obs))
    def test_table_visibility(self):
        cell=[5,10,40,20,'80.57']
        axis=[2,9,36,19,'70.12']
        rect=dict(x=0,y=0,width=800,height=400)
        chart=dict(geometry=[dict(text=[axis])],rect=rect)
        orig=deepcopy(chart)
        orig['geometry'].append(dict(dom=True,text=[cell]))
        obs=dict(states={'baseline':chart},tableCells=[['80.57',40,1024,False]])
        item=dict(label=0,expert=dict(label=1),findings=[['control',dict(tick_overlap=['out',axis,cell])]])
        with patch('post28.read',return_value={'states':{'out':orig}}):
            self.assertTrue(stale_table('sample',item,obs))
            obs['tableCells'][0][3]=True
            self.assertFalse(stale_table('sample',item,obs))
            obs['tableCells'][0][3]=False
            item['findings'].append(['vision','confirmed'])
            self.assertFalse(stale_table('sample',item,obs))
if __name__=='__main__':unittest.main()

