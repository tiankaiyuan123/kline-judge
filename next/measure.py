"""Measure physical label collisions and shifts on actual rendered charts."""
from replay import D,read,write,ids,H,rows,batch
from collections import Counter,defaultdict
from itertools import combinations
import sys,re
import k
DATE=re.compile(r'^(?:(?:20\d\d)[年./-])?(?:\d{1,2}[-/.月]\d{1,2}日?|\d{1,2}月|\d{1,2}日|\d{4}[-年/]\d{1,2})$')
NUM=re.compile(r'^[−+-]?[\d.]+(?:万|亿|K|M|B|%)?$',re.I)
def folder(a):
    return next(p/a for p in (D/'svg-clips',D/'clips') if (p/a/'states.json').exists())
def intersection(a,b):
    return min(a[2],b[2])-max(a[0],b[0]),min(a[3],b[3])-max(a[1],b[1])
def features(state,zoom):
    box=state['rect']
    L,T,W,Hh=[round(box[k]) for k in ['x','y','width','height']]
    B=T+Hh;R=L+W;area=(L-8,T-16,R+12,B+44)
    texts=[];bars=[];clips=[];hits=[];lines=[]
    for g in state['geometry']:
        bounds=g['bounds']
        for a in g['text']:
            x,y,r,b,t=a
            if min(intersection(a,area))<3 or r<=x or b<=y:continue
            u,v=intersection(a,bounds)
            if u<3 or v<3:continue
            if t.count('.')==1 and NUM.match(t):date=False
            else:date=bool(DATE.match(t))
            if max(r-x-u,b-y-v)>3 and (r-x-u<.85*(r-x) and b-y-v<.8*(b-y)):
                clips.append(['date' if date else 'value' if NUM.match(t) else 'label',t,x,y,r-x-u,b-y-v])
            texts.append((x,y,r,b,t,date))
        for w in ['bars','lines']:
            for x,y,r,b,c in g.get(w,[]):
                x,r=sorted((x,r));y,b=sorted((y,b))
                if not (L-5<=x<=R+4 and y>=T-3 and b<=B+5):continue
                if b-y<3 or b-y>Hh*.72 or r-x>min(60,W*.085):continue
                if w=='lines' and r-x>1:continue
                (bars if w=='bars' else lines).append((x,y,r,b,c))
    texts=sorted(set(texts))[:240]
    bars=sorted(set(bars))
    if len(bars)<5:bars=sorted(set(lines))
    for a,b in combinations(texts,2):
        if a[4]==b[4] or b[0]>=a[2]-1:continue
        u,v=intersection(a,b)
        if u<3 or v<5:continue
        kind='axis' if (a[5] and b[5]) or (NUM.match(a[4]) and NUM.match(b[4]) and (a[0]<L+65 or b[0]>R-75)) else 'text'
        hits.append([kind,a[4],b[4],u,v,a[0],a[1]])
    above=[]
    if len(bars)>=5:
        for a in texts:
            if a[5] or len(a[4])<3 or len(a[4])>42:continue
            crosses=[]
            for r in bars:
                if r[0]>a[2]:break
                u,v=intersection(a,r)
                if v>=5 and (u>=2 or (r[2]-r[0]<=1 and a[0]+2<r[0]<a[2]-2)):crosses.append(r)
            if crosses:
                code='axis_bar' if NUM.match(a[4]) and (a[0]<L+48 or a[2]>R-54) else 'text_bar'
                above.append([code,a[4],a[0],a[1],len(crosses),crosses[0][:4]])
    dates=[a[4] for a in texts if a[5]]
    strip=[b for b in bars if b[1]<B-Hh*.2]
    span=round((max(x[2] for x in strip)-min(x[0] for x in strip))/W,3) if len(strip)>5 else None
    return dict(bars=len(bars),span=span,dates=dates[:2]+dates[-2:] if len(dates)>4 else dates,issues=hits[:6]+above[:6]+clips[:5])
def collect_features(path):
    v=read(path/'states.json')
    allstates={s:features(t,s) for s,t in v['states'].items() if t.get('rect') and s not in ('left','right')}
    markers={}
    for state,info in allstates.items():
        for c in info['issues']:
            key=tuple(c[:2])
            if key not in markers:markers[key]=[state,c]
    return dict(geometry=list(markers.values())[:21],spans={s:[t[k] for k in ['bars','span','dates']] for s,t in allstates.items()},
                buttons=v.get('choices',[])[:10],tested=v.get('actions',[]),errors=v['errors'][:4])
def measure(a):
    d=folder(a)
    write(d/'features.json',collect_features(d))
if __name__=='__main__':
    batch(measure,sorted({p.parent.name for sub in ('clips','svg-clips') for p in (D/sub).glob('*/states.json')}),8)

