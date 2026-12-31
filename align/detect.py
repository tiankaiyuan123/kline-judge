"""No labels, source names or answer keys are inputs. Compare chart-local coordinates only."""
import re
from itertools import combinations
from collections import Counter,defaultdict
from prepare import read,write,D
from measure import intersection
DATE=re.compile(r'(?:(?:20)?\d\d[年/.-])?\d{1,2}[月/.-]\d{1,2}日?')
NUM=re.compile(r'[-+]?\d+(?:\.\d+)?(?:万|亿|万手|万股|股|手|%|K|M)?')
LABEL=re.compile(r'高|低|定投|放量|量峰|财报|事件|回撤|买|卖|公告|极值|收盘|涨幅|最大|最小|开盘')
def date(t):return DATE.fullmatch(t) and not NUM.fullmatch(t)

def box(r):return tuple(round(v) for v in r[:4])
def shape(t,s):
    u,v=intersection(t,s)
    return u>=max(5,(t[2]-t[0])*.5) and v>=max(4,(t[3]-t[1])*.45)
def analyze(states,ctrl,slider):
    found=defaultdict(list)
    def put(k,s,*msg):
        row=[s,*msg]
        if len(found[k])<6 and row not in found[k]:found[k].append(row)
    rect=states['initial']['rect']
    w=rect['width'];l=rect['x'];r=l+w;y=rect['y'];h=rect['height'];bottom=y+h
    if slider.get('start',{}).get('slider'):
        for s,state in slider.items():
            if s=='start':continue
            for x,t,x2,b,name in state['spans']:
                if date(name) and t>h*.82 and (x<-3 or x2>w+3) and x2>3 and x<w-3:
                    put('slider',s,name,round(max(-x,x2-w)),[x,x2,round(w)])
    def flatten(st):
        return {tuple(x) for g in st['geometry'] for x in g['text'] if l-4<x[2] and x[0]<r+4 and y-4<x[1]<bottom+4 and x[2]>x[0]+2 and x[3]>x[1]+3}
    initial=flatten(states['initial'])
    patterns=[]
    volumes=[]
    for s in ['left','middle','right','low']:
        st=states[s]; extra=flatten(st)-initial
        changed=[p for p in st.get('pop',[]) if p not in states['initial'].get('pop',[]) and len(p[1])>10 and p[0][3]-p[0][1]>30]
        if changed:patterns.append(s)
        for b,text,bg,c,opacity in changed:
            if len(text)<15 or not re.search('价|收|量|开|低|高|MA|涨|跌',text):continue
            u,v=intersection(b,c)
            if min(u,v)>10 and (b[2]-b[0]-u>=10 or b[3]-b[1]-v>=14):put('outside',s,text[:22],b,c)
            if (b[0]<l-20 or b[2]>r+20 or b[3]>bottom+22 or b[1]<y-22) and s!='low':put('overplot',s,b)
            if bg.endswith(', 0)') or float(opacity)<.72:put('transparent',s,text[:22],bg)
        dates=[t for t in extra if date(t[-1])]
        for b,txt,bg,c,opacity in changed:
            for z in dates:
                if z[4] not in txt or z[1]<y+h*.4:continue
                u,v=intersection(z,b)
                if 5<=u<=z[2]-z[0]-2 and v>=5 and (z[0]<b[0] or z[2]>b[2]):
                    put('hover_date',s,z[4],u,v)
        for a in extra:
            if not NUM.fullmatch(a[4]) or (a[0]>l+70 and a[2]<r-70):continue
            for t in initial:
                if not NUM.fullmatch(t[4]) or t[4]==a[4]:continue
                u,v=intersection(t,a)
                if u>=6 and v>=4:put('hover_price',s,a[4],t[4])
        if len(set(t[-1] for t in dates))<len(dates) and any(a[-1]==b[-1] and abs(a[1]-b[1])>25 for a,b in combinations(dates,2)):
            put('double',s,[x[-1] for x in dates[:3]])
        if not changed and not extra:volumes.append(s)
    if all(s in volumes for s in ('left','middle','right','low')):put('still','hover','四处悬停未出现图内新增文字或浮窗')
    if not patterns:put('no_box','hover','未检测到独立 HTML 悬浮窗')
    spans={}
    for s in ['initial','zoom3','zoom7','rightpan','leftpan']:
        st=states[s];tx=sorted(flatten(st));back=[];bars=[];lines=[]
        if s=='initial':back.extend(ctrl.get('start',{}).get('collect',[]))
        for g in st['geometry']:
            bounds=g['bounds']
            for t in g['text']:
                u,v=intersection(t,bounds);dx=t[2]-t[0]-u
                if (t[1]>=y-2 and t[3]<=bottom+3 and 5<=dx and 4<=u and v>=4 and dx<=t[2]-t[0]-4):
                    if date(t[4]):put('date_clip',s,t[4],dx)
                    if LABEL.search(t[4]):put('note_clip',s,t[4],dx)
            for kind in ('bars','lines'):
                for a,b,c,d,col in g.get(kind,[]):
                    a,c=sorted([a,c]);b,d=sorted([b,d])
                    if a<l-3 or c>r+3 or b<y-2 or d>bottom+3 or d-b<3:continue
                    if kind=='bars' and c-a>=22 and 11<=d-b<=47:back.append([a,b,c,d])
                    if kind=='bars' and 1<=c-a<=44 and 3<=d-b<h*.52:bars.append((a,b,c,d))
                    if kind=='lines' and c==a and 4<=d-b<h*.46:lines.append((a,b,c,d))
        nums=[a for a in tx if NUM.fullmatch(a[4]) and (a[0]<l+85 or a[2]>r-90)]
        def is_tick(a):
            return sum(abs(a[0]-t[0])<=2 or abs(a[2]-t[2])<=2 for t in nums if t[4]!=a[4])>=2
        ticks=[t for t in nums if is_tick(t)]
        if s=='initial':
            for b in back:
                if b[0]<l+7 and b[2]>r-7:continue
                count=sum(bool(shape(t,b)) for t in nums)
                if count and any(0<intersection(t,b)[1]<t[3]-t[1] and intersection(t,b)[0]>=9 for t in nums) and b[2]-b[0]>40:
                    put('box_review',s,b)
        for b in back:
            inner=[t for t in tx if shape(t,b) and t[0]>=b[0]-2 and t[2]<=b[2]+2 and t[1]>=b[1]-2 and t[3]<=b[3]+2 and t not in ticks]
            if not inner:continue
            for t in ticks:
                if t[4] in [a[4] for a in inner]:continue
                u,v=intersection(t,b)
                if u>=7 and v>=2 and v<t[3]-t[1]+1:
                    put('back',s,inner[0][4],t[4],[u,v])
        for a,b in combinations(tx[:270],2):
            if a[4]==b[4] or a[2]-b[0]<3:continue
            u,v=intersection(a,b)
            if u<4 or v<5:continue
            if date(a[4]) and date(b[4]) and abs(a[1]-b[1])<=6:
                put('dates',s,a[4],b[4],[u,v])
            elif a in ticks or b in ticks:put('ticks',s,a[4],b[4],[u,v])
            elif LABEL.search(a[4]+b[4]):put('notes',s,a[4],b[4],[u,v])
        bars=sorted(set(bars));lines=sorted(set(lines))
        if len(bars)>=5:
            strip=[b for b in bars if b[1]<y+h*.68]
            if len(strip)>5:spans[s]=[round((max(u[2] for u in strip)-min(u[0] for u in strip))/w,2),len(strip)]
        for a in tx:
            if not (LABEL.search(a[4]) or date(a[4]) or a in ticks) or len(a[4])<3:continue
            if any(shape(a,b) for b in back):continue
            for b in bars+lines:
                if b[2]-b[0]>w*.031 or b[1]>bottom-h*.14:continue
                u,v=intersection(a,b)
                if v>=5 and (u>=3 or (b[0]==b[2] and a[0]+2<b[0]<a[2]-2)):
                    tag='overaxis' if a in ticks else ('date_bar' if date(a[4]) else 'mark_bar')
                    put(tag,s,a[4],list(b));break
    for s,(v,n) in spans.items():
        if s=='initial':continue
        if spans.get('initial',[0])[0]>=.77 and v<=.57 and n>=10:put('blank',s,v,n)
    return dict(found)
def extract(folder,control,slider):
    return analyze(read(folder/'states.json')['states'],read(control/'states.json')['states'] if (control/'states.json').exists() else {},read(slider/'states.json')['states'] if (slider/'states.json').exists() else {})
def signals(a):
    return extract(D/'motion'/a,D/'control'/a,D/'slider'/a)

