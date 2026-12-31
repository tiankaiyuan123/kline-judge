"""Review independently moving axes of each tooltip. No training or evaluation input."""
from common import *
from free19 import run
from drag22 import ROOT

def extract(s):
    pop=[(box,t) for box,t,*_ in s.get('pop',[]) if box[3]-box[1]>35 and
         re.search(r'收盘|开盘|最高|收 |开 |成交量',t)]
    if len(pop)==1:return pop[0]

def observe(actions,states):
    rows=[]
    for name,pos in actions:
        if not pos or name not in states:continue
        obs=extract(states[name])
        if not obs:continue
        box,text=obs
        rows.append(dict(frame=name,mouse=pos,box=box,cy=(box[1]+box[3])/2,
                         readout=digest(text.encode())[:10]))
    return rows

def anchored(trace):
    states=trace['states']
    start=observe([(k,p) for k,p in trace['actions'] if k in ('lowLeft','highRight','dragStart','newHover')],states)
    if len(start)<3:return []
    b=states['base']['rect']
    if max(p['mouse'][1] for p in start)-min(p['mouse'][1] for p in start)<b['height']*.28:return []
    if max(p['cy'] for p in start)-min(p['cy'] for p in start)>3:return []
    if max(abs(p['cy']-(b['y']+.5*b['height'])) for p in start)>.1*b['height']:return []
    if max(p['box'][0] for p in start)-min(p['box'][0] for p in start)<.20*b['width']:return []
    if len({p['readout'] for p in start})<2:return []
    return start

def test(a):
    src=ROOT/a/'receipt.json'
    if not src.exists():return {}
    trace=read(src)
    rows=anchored(trace)
    if not rows:return {}
    b=trace['states']['base']['rect']
    steps=[dict(op='move',x=round((b['x']+x*b['width'])*100/1279),
                y=round((b['y']+y*b['height'])*100/899)) for x,y in
            [(.32,.18),(.32,.61),(.68,.61),(.68,.18)]]
    if any(not (1<=s[t]<=99) for s in steps for t in ('x','y')):return {}
    path=run(a,steps)
    t=read(path/'receipt.json')
    pts=observe([(k,p) for k,_,p in t['actions']],t['states'])
    result=dict(candidate=rows,repeat=pts,path=str(path.relative_to(D)),verified=False)
    if len(pts)!=4:return result
    if max(p['cy'] for p in pts)-min(p['cy'] for p in pts)>3:return result
    for l,r in [(pts[0],pts[1]),(pts[2],pts[3])]:
        if l['mouse'][0]!=r['mouse'][0] or l['readout']!=r['readout']:return result
        if abs(l['mouse'][1]-r['mouse'][1])<b['height']*.35:return result
        if abs(l['cy']-rows[0]['cy'])>3 or abs(l['cy']-r['cy'])>3:return result
    if pts[0]['readout']==pts[2]['readout'] or abs(pts[0]['box'][0]-pts[2]['box'][0])<55:return result
    result.update(verified=True,reason='浮窗固定在图中央水平带，横移会换日期，同一列上下移动时不跟随。')
    return result
if __name__=='__main__':
    for group in sys.argv[1:]:
        ids=read(D/'goal16'/(group+'.json'))
        obs={a:v for a in ids if (v:=test(a))}
        print(group,len(ids),sum((ROOT/a/'receipt.json').is_file() for a in ids),
              'candidate',len(obs),'repeated',sum(v['verified'] for v in obs.values()),flush=True)
        write(D/'goal16'/('motion25-'+group+'.json'),obs)
