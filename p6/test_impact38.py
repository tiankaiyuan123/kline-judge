"""Offline regression. No requests to models or use of human answers."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import batch31
import common36
import current_kline
import pipeline36
import probe28
import recall37
import severity38
import state38
from common import digest, read
from results16 import keys


def record(*failures):
    items = {}
    for k in keys:
        label = int(k not in failures)
        items[k] = dict(label=label,findings=[] if label else [['vision','test']],
                        expert=dict(label=label,severity='severe'))
    return dict(id='example',checks={},items=items,keep=int(not failures))


class Levels(unittest.TestCase):
    def test_soft(self):
        original=record('edge_clipping')
        impact=dict(level='mild',kind='cosmetic',reason='擦到边框仍可辨',evidence=[1])
        original['automaticReview']=dict(keep=0,impacts=dict(edge_clipping=impact))
        final=severity38.complete(original,dict(verified=False))
        self.assertEqual(final['severities'],['mild'])
        self.assertEqual(final['labels']['edge_clipping'],0)
        self.assertTrue(final['items']['edge_clipping']['findings'])
        self.assertNotIn('keep',final['automaticReview'])
        self.assertEqual(original['automaticReview']['keep'],0)
        self.assertFalse({'decision','keep','strictKeep'} & final.keys())

    def test_both_levels(self):
        row=record('interaction','content_axis','edge_clipping')
        row['items']['interaction']['expert']['severity']='mild'
        row['items']['edge_clipping']['expert']['severity']='mild'
        result=severity38.complete(row,dict(verified=False))
        self.assertEqual(result['severities'],['mild','severe'])
        self.assertEqual(len(result['issues']),3)
        self.assertEqual(result['items']['edge_clipping']['severities'],['mild'])
        self.assertEqual(result['labels']['content_axis'],0)
        self.assertEqual(min(result['groups'].values()),0)

    def test_same_item_multiple_levels(self):
        row=record('interaction')
        impact=dict(level='mild',kind='cosmetic',reason='框线贴边',evidence=[2])
        row['automaticReview']=dict(impacts=dict(interaction=impact))
        row['checks']['hover29']=dict(issue='missing_hover')
        result=severity38.complete(row,dict(verified=True,receipt='proof',control='显示全部'))
        self.assertEqual(result['items']['interaction']['severities'],['mild','severe'])
        self.assertEqual([z['kind'] for z in result['issues']],['cosmetic','missing_hover','reset_failed'])

    def test_measurement_not_automatically_severe(self):
        row=record('edge_clipping')
        row['items']['edge_clipping']['findings']=[['geometry',{}]]
        result=severity38.complete(row,dict(verified=False))
        self.assertEqual(result['labels']['edge_clipping'],0)
        self.assertIsNone(result['issues'][0]['severity'])

    def test_pair_required(self):
        rows=[dict(case=1,images=['a','b','c'],checks=[dict(item='interaction')],
                   hoverPair=dict(idle=1,left=2,right=3))]
        defect=dict(level='severe',kind='hover_overlay',reason='左右两处连续走势均不可读',evidence=[1,2])
        reply=dict(cases=[dict(case=1,keep=0,image=2,reason=defect['reason'],
               confirmed=['interaction'],impacts=dict(interaction=defect))])
        with self.assertRaises(ValueError):
            severity38.validate_review(rows,reply)
        defect['evidence'].append(3)
        severity38.validate_review(rows,reply)
        defect.update(kind='lost',level='mild')
        with self.assertRaises(ValueError):
            severity38.validate_review(rows,reply)
        defect.update(kind='cosmetic',level='mild')
        severity38.validate_review(rows,reply)

    def test_two_hits_same_width(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            names=['w1280_idle','w1280_left','w1280_right']
            audit=dict(images={},samples=[])
            for name in names:
                content=name.encode()
                (folder/(name+'.jpg')).write_bytes(content)
                audit['images'][name]=digest(content)
                audit['samples'].append(dict(name=name,hit=True))
            pics=[]
            self.assertEqual(severity38.hover_pair(audit,folder,pics),{'idle':1,'left':2,'right':3})
            audit['samples'][-1]['hit']=False
            self.assertIsNone(severity38.hover_pair(audit,folder,[]))
            audit['samples'][-1]['hit']=True
            (folder/'w1280_idle.jpg').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                severity38.hover_pair(audit,folder,[])


class Reset(unittest.TestCase):
    def test_no_control(self):
        self.assertFalse(state38.eligible('<canvas>价格</canvas>'))
        self.assertFalse(state38.verified(dict(status='no_control')))
        self.assertIsNotNone(state38.CONTROL.fullmatch('⟲ 显示全部'))
        self.assertIsNone(state38.CONTROL.fullmatch('全部'))

    def test_strict_proof(self):
        full=dict(bars=100,dates=[],ticks=[])
        selected=dict(bars=20,dates=[['01','02']],ticks=[])
        trace=dict(status='tested',clicks=[dict(grid=['chart']*3)]*2,
                   states=dict(before=full,zoomed=selected,reset1=selected,reset2=selected),
                   appeared=True,doubleClickRestored=True)
        self.assertTrue(state38.verified(trace))
        trace['states']['reset2']=full
        self.assertFalse(state38.verified(trace))
        trace['states']['reset2']=dict(selected,bars=21)
        self.assertTrue(state38.verified(trace))
        trace['states']['reset2']=dict(selected,bars=21,dates=[])
        self.assertFalse(state38.verified(trace))

    def test_offline_stream(self):
        reason=dict(status='blocked',control='显示全部',receipt='receipt',verified=True)
        with (tempfile.TemporaryDirectory() as folder,
              patch.multiple(batch31,G=Path(folder),render=lambda p,*_:p.name,
                    prepare=lambda *args,**opts:['one',{'common36':{}},None,None,{}]),
              patch.object(batch31,"spec",lambda *a:None),
              patch.object(probe28,'package',return_value=(None,None)),
              patch.object(state38,'collect',return_value=reason),
              patch.object(common36,'protect',return_value=set()),
              patch.object(common36,'drag_trace',return_value={}),
              patch.object(pipeline36,'judge',return_value=record()),
              patch.object(recall37,'after_review',side_effect=lambda r,*a:r)):
            for run,client in [('collect',None),('stub',Mock())]:
                (_,path,timing,error),=current_kline.stream([('one','query')],client=client,
                    run=run,recall_guard=True,impact38=True)
                self.assertIsNone(error)
                self.assertEqual(timing['reset_status'],'blocked')
                if client is None:
                    self.assertIsNone(path)
                else:
                    self.assertEqual(read(path)['severities'],['severe'])
                    self.assertNotIn('decision',read(path))
                    self.assertIn('impact38',str(path))

class Recheck(unittest.TestCase):
    def test_packet_to_export(self):
        rows=[dict(case=1,images=['Q1-P1'],checks=[dict(item='edge_clipping')])]
        case=dict(case=1,confirmed=['edge_clipping'],keep=0,image=1,reason='文字接触边框但数字清晰完整',
                  impacts=dict(edge_clipping=dict(level='mild',kind='cosmetic',evidence=[1],reason='价格完整可读')))
        class Fake:
            def call(self,run,task,prompt,pics,validate):
                payload={'cases':[case]}
                validate(payload)
                return payload
        with patch.object(severity38,'review_packet',return_value=(rows,[],'prompt')),patch.object(
                severity38,'packet',return_value=dict(images=[dict(path='pic')],request='s',response='r')):
            result=severity38.screen(Fake(),'offline',record('edge_clipping'),{})
            export=severity38.complete(result,dict(verified=False))
            self.assertEqual(export['items']['edge_clipping']['label'],0)
            self.assertEqual(export['issues'][0]['severity'],'mild')
            self.assertEqual(export['automaticReview']['path'],'pic')
            self.assertNotIn('decision',export)

    def test_no_defect(self):
        out=severity38.complete(record(),dict(verified=False,status='no_control'))
        self.assertEqual(out['issues'],[])
        self.assertEqual(out['severities'],[])
        self.assertTrue(all(out['labels'].values()))
        self.assertNotIn('keep',out)
