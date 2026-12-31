"""Compare co-located lists of eight human and judge labels. Page-level metrics first."""
import json, sys

def page(row):
    if len(row)!=8 or any(v not in [None,0,1] for v in row):raise ValueError('need eight values: 0, 1, null')
    if 0 in row:return 0
    return None if None in row else 1

def evaluate(rows):
    metrics=dict(tp=0,fp=0,tn=0,fn=0,excluded=0)
    for r in rows:
        h,p=page(r['human']),page(r['judge'])
        if None in r['judge']:raise ValueError('incomplete judge')
        if h is None:metrics['excluded']+=1
        else:metrics[{(0,0):'tp',(0,1):'fn',(1,0):'fp',(1,1):'tn'}[h,p]]+=1
    a,b,c,d=[metrics[k] for k in ('tp','fp','tn','fn')]
    def divide(x,y):return x/y if y else None
    return dict(**metrics,recall=divide(a,a+d),precision=divide(a,a+b),agreement=divide(a+c,a+b+c+d))
if __name__=='__main__':
    with open(sys.argv[1],encoding='utf-8') as f:print(json.dumps(evaluate(json.loads(line) for line in f if line.strip()),indent=2))
