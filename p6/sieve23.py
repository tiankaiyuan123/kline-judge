"""Find concrete locations for layout review, never grade from a statistical score."""
from common import *
from boundary23 import extrema
from packet21 import evidence_root

def limits(s):
    b=s['rect']; x,y=b['x'],b['y'];w,h=b['width'],b['height']
    lines=[v for g in s['geometry'] for v in g.get('lines',[]) if y<=v[1]<=y+h and x-1<=v[0]<=x+w+1]
    edges=Counter((a,c) for a,b,c,d,*_ in lines if c-a>w*.55 and d==b)
    if edges and edges.most_common(1)[0][1]>=3:return (*edges.most_common(1)[0][0],'horizontal')
    vertical=[a for a,b,c,d,*_ in lines if a==c and abs(d-b)>=h*.46]
    if len(set(vertical))>=4 and max(vertical)-min(vertical)>w*.65:
        return min(vertical),max(vertical),'vertical'
    return None

def signals(s):
    b=s['rect'];x,y=b['x'],b['y'];w,h=b['width'],b['height']
    bounds=limits(s)
    if not bounds:return {}
    l,r,src=bounds
    marks=extrema(s)
    bars=[v[:4] for g in s['geometry'] for v in g.get('bars',[]) if 1<=abs(v[2]-v[0])<.05*w and abs(v[3]-v[1])>4 and y<=v[1]<y+.75*h and x<=v[0]<x+w]
    out={}
    for key,boxes in [('tag',marks),('body',bars)]:
        if not boxes:continue
        gap=lambda t:max(l-min(t[0],t[2]),max(t[0],t[2])-r)
        v=max(boxes,key=gap);d=gap(v)
        if d>=6 and min(v[0],v[2])<r and max(v[0],v[2])>l:
            out[key]=dict(plot=[l,r],source=src,box=v[:4],outside=d)
    return out

def select(a):
    base=evidence_root(a)
    rows={}
    for root in [base,D/'goal23'/a,D/'drag22'/a,D/'goal16/reprobe'/a/'window_switch',D/'check13'/a]:
        p=root/('receipt.json' if (root/'receipt.json').exists() else 'states.json')
        if not p.exists():continue
        for k,s in read(p)['states'].items():
            if k.startswith('width') or not s.get('rect') or 'geometry' not in s:continue
            for kind,obs in signals(s).items():
                if obs['outside']<=rows.get(kind,{}).get('outside',0):continue
                img=root/(k+'.jpg')
                if img.exists():rows[kind]=dict(**obs,frame=k,image=str(img.relative_to(D)))
    return rows
if __name__=='__main__':
    for group in sys.argv[1:]:
        ids=read(D/'goal16'/(group+'.json'))
        results={a:select(a) for a in ids}
        write(D/'goal16'/('screen23-'+group+'.json'),results)
        print(group,[(i,[(k,t['frame'],t['outside']) for k,t in v.items()]) for i,v in enumerate(results.values()) if v],flush=True)
