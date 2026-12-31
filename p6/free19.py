"""Bounded browser primitives. Only the model decides what sequence to try."""
from common import *
import hashlib
def validate(v):
    if type(v)!=list or not 1<=len(v)<=5:raise ValueError('steps')
    for s in v:
        if s['op'] not in ('move','drag','click','double','wheel','width'):raise ValueError('op')
        for k in ('x','y','x2','y2'):
            if type(s.get(k,50))!=int or not 0<=s.get(k,50)<=100:raise ValueError(k)
        if s['op']=='wheel' and s['delta'] not in [-720,-240,240,720]:raise ValueError('delta')
        if s['op']=='width' and s['width'] not in [390,768,1024,1280,1440]:raise ValueError('width')
def explore(page,steps,snap):
    validate(steps)
    log=[]
    for i,s in enumerate(steps):
        def pt(suffix):
            return tuple(round((page.viewport_size[dim]-1)*s.get(k+suffix,50)/100) for dim,k in [('width','x'),('height','y')])
        op=s['op'];key='step'+str(i)
        start=pt('')
        if op=='width':page.set_viewport_size(dict(width=s['width'],height=900))
        else:
            page.mouse.move(*start,steps=7)
            if op=='drag':
                page.mouse.down()
                page.mouse.move(*pt('2'),steps=12)
                snap(key+'held')
                page.mouse.up()
            if op=='click':page.mouse.click(*start)
            if op=='double':page.mouse.dblclick(*start)
            if op=='wheel':page.mouse.wheel(0,s['delta'])
        page.wait_for_timeout(700)
        snap(key)
        log.append([key,op,start])
    return log
def run(a,steps):
    from probe18 import capture
    validate(steps)
    root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
    out=D/'goal19'/a/hashlib.sha256(json.dumps(steps,sort_keys=True).encode()).hexdigest()[:20]
    if not (out/'receipt.json').exists():capture(*pkg(a,root),out,'free',.5,.5,steps)
    return out
if __name__=='__main__':
    print(run(sys.argv[1],json.loads(sys.argv[2])))
