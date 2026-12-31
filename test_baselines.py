import tempfile
import unittest
from pathlib import Path

import baselines as b


class Baselines(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.v = self.root/'v.json'
        self.r = self.root/'r.json'
        self.ids = {'a':'123','b':'456'}
        self.vrows = [dict(id=k, judge=dict(id=k,status='collected')) for k in self.ids]
        self.rrows = [dict(id=k, rl=dict(id=k,policy='B',reward=score))
                      for k,score in [('b',0.5),('a',1)]]
        b.p.write(self.v,b.bundle('v40','offline',self.ids,self.vrows,1))
        b.p.write(self.r,b.bundle('renxi','offline',self.ids,self.rrows,2))

    def test_order_and_status(self):
        a, second = b.join(self.v,self.r)['rows']
        self.assertEqual(a['renxi']['reward'],1)
        self.assertEqual(second['renxi']['status'],'replayed')
        self.assertIsNone(a['v40']['labels'])

    def test_check_identity_and_mode(self):
        for change in [dict(mode='live'),dict(inputs={'a':'123','b':'changed'})]:
            b.p.write(self.r,dict(b.bundle('renxi','offline',self.ids,self.rrows,2),**change))
            with self.assertRaises(ValueError):
                b.join(self.v,self.r)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            b.bundle('renxi','offline',self.ids,self.rrows[:1]*2,0)

    def test_reject_incomplete_live(self):
        self.vrows[0]['judge']['status']='scored'
        with self.assertRaises(ValueError):
            b.bundle('v40','live',self.ids,self.vrows,0)

    def test_portable_digest(self):
        def task(path):
            path.mkdir()
            (path/'index.html').write_text('test')
            return dict(workspace=path,id='a',query='q',answer='',html='index.html')
        a, other = task(self.root/'a'),task(self.root/'b')
        self.assertEqual(b.fingerprint(a),b.fingerprint(other))
        self.assertNotEqual(b.fingerprint(a),b.fingerprint(dict(other,answer='different')))
        (other['workspace']/'asset.js').write_text('changed')
        self.assertNotEqual(b.fingerprint(a),b.fingerprint(other))
