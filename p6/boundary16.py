"""Label boxes intruding into the neighbouring volume panel."""
from common import D,read,re
def overlap(a):
    out=[]
    for group in ['check15','check13']:
        path=D/group/a/'states.json'
        if not path.exists():continue
        for k,s in read(path)['states'].items():
            if k in ('priceL','priceR','volL','volR','corner'):continue
            b=s['rect']
            texts=[t[:5] for g in s['geometry'] for t in g['text'] if b['x']<=t[0]<b['x']+b['width'] and b['y']<t[1]<b['y']+b['height'] and len(t[4])<32]
            tags=[t for t in texts if re.search('区间低|最低|低[:： ]',t[4]) and re.search(r'\d',t[4])]
            titles=[t for t in texts if re.search('成交量|量能|VOL',t[4]) and t[1]>b['y']+b['height']*.48]
            for l,u,r,w,text in tags:
                for t in titles:
                    if min(t[2],r)-max(t[0],l)>5 and t[1]<=u<t[3]+7 and any(re.fullmatch(r'20\d\d[-/][01]\d[-/][0-3]\d',v[4]) and w<=v[1]<=w+13 and v[0]<r and v[2]>l for v in texts):
                        out.append([group,k,[l,u,r,w,text],t])
    return out

def dynamic_dates(a):
    from visual import folder
    from itertools import combinations
    st=read(folder(a)/'states.json')['states']
    def dates(k):
        return {tuple(t[:5]) for g in st[k]['geometry'] for t in g['text'] if re.fullmatch(r'(?:20\d\d[-/])?\d{1,2}[-/]\d{1,2}',t[4])}
    base=dates('initial')
    hits={}
    for k in ['left','middle','right','low']:
        for t,u in combinations(sorted(dates(k)-base),2):
            if t[4]==u[4] and abs(t[0]-u[0])<4 and abs(t[1]-u[1])>22:
                hits[k]=[t,u]
    for root,base_name in ((D/'check13'/a,'initial'),(D/'goal16'/'reprobe'/a/'tips','before')):
        if not (root/'states.json').exists():continue
        st=read(root/'states.json')['states']
        base=dates(base_name)
        for k in st:
            if not k.startswith(('tip','vol','price','corner')):continue
            for t,u in combinations(sorted(dates(k)-base),2):
                if t[4]==u[4] and abs(t[0]-u[0])<4 and abs(t[1]-u[1])>22:hits[k]=[t,u]
    return hits if len({v[0][4] for v in hits.values()})>=2 else {}

def popup_margin(a):
    result=[]
    for root in (D/'check13'/a,D/'goal16'/'reprobe'/a/'tips'):
        if not (root/'states.json').exists():continue
        for k,s in read(root/'states.json')['states'].items():
            b=s['rect'];x,y,w,h=[b[z] for z in ['x','y','width','height']]
            for p in s['pop']:
                l,t,r,d=p[0]
                if d-t<=30 or len(p[1])<25 or not re.search('开盘|最高|成交量|收盘|开 |收 ',p[1]):continue
                outside=int(max(x-l,y-t,r-x-w,d-y-h))
                if outside>12:result.append(dict(frame=k,px=outside,popup=p[0],chart=b))
    return result
