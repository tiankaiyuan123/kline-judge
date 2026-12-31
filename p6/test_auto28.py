import unittest
from unittest.mock import patch
from auto28 import keys, screen, validate, finalize


def sample(n):
    return dict(id='case1', items={key:dict(label=int(i>=n),findings=[] if i>=n else [['vision','example']])
                                  for i,key in enumerate(keys)})


class RoutingTest(unittest.TestCase):
    def test_no_review_needed(self):
        for n in (0,*range(3,9)):
            result=screen(None,'offline',[sample(n)])[0]
            self.assertEqual(result['keep'],int(n==0))
            self.assertEqual(result['review'],[])

    def test_automatic(self):
        for n in (1,2):
            before=sample(n)
            for keep in (0,1):
                review=dict(case=1,keep=keep,confirmed=[] if keep else [keys[0]],
                            image=1,reason='图片中的标签和日期没有重叠。')
                result=finalize(before,review)
                self.assertEqual(result['keep'],keep)
                self.assertEqual(min(result['groups'].values()),keep)
                self.assertEqual(before,sample(n))
            self.assertRaises(ValueError,finalize,before)

    def test_require_evidence(self):
        rows=[dict(case=1,images=['base'],checks=[dict(item=keys[0])])]
        valid=dict(case=1,keep=1,confirmed=[],image=1,reason='图中最高价标注与影线之间留有空隙。')
        validate(rows,dict(cases=[valid]))
        for delta in [dict(image=0),dict(keep=0),dict(confirmed=[keys[1]],keep=0),dict(reason='')]:
            self.assertRaises(ValueError,validate,rows,dict(cases=[dict(valid,**delta)]))

    @patch('auto28.packet',return_value=dict(images=[dict(name='Q1-P1',path='base.jpg')],
                                             request='sig',response='audit.json'))
    @patch('auto28.evidence',return_value=(dict(checks=[dict(item=keys[0])]),['base.jpg']))
    def test_single_case(self, evidence, packet):
        class Stub:
            def call(self,run,task,prompt,images,check):
                value=dict(cases=[dict(case=1,keep=1,confirmed=[],image=1,
                                       reason='图中最高价标注与影线之间留有空隙。')])
                check(value)
                return value
        result=screen(Stub(),'offline',[sample(1)])[0]
        self.assertEqual(result['decision'],'要')
        self.assertEqual(result['automaticReview']['path'],'base.jpg')
        self.assertEqual(result['items'][keys[0]]['findings'],[])


if __name__=='__main__':
    unittest.main()

