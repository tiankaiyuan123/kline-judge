"""Move price annotations towards both edges, and observe slider dates at the actual endpoints."""
from common import *
import subprocess
ROOT=D/'goal23'
def extrema(s):
    b=s['rect']
    return [t[:5] for g in s['geometry'] for t in g['text']
            if b['y']-3<=t[1]<=b['y']+.98*b['height'] and t[2]>b['x'] and t[0]<b['x']+b['width']
            and re.search(r'最高|最低|区间[高低]|^[▲▼△▽ ]*[高低][:： ]',t[4]) and re.search(r'\d',t[4])]
def capture(page,f,center,snap,desc):
    from safe import cleaned
    ctrl=(A/'controls.js').read_text()
    st=desc['states']; info=desc['actions']
    def measure(b):
        geo,_=cleaned(f.evaluate('window.__probe()'))
        return extrema(dict(rect=b,geometry=geo))
    b=center()
    try:h=f.evaluate(ctrl,b).get('slider')
    except Exception:h=None
    if h and len(h)>=3 and 0<h[2]<900:
        for j,key in enumerate(('leftEnd','rightEnd')):
            if not 0<h[j]<1280:continue
            page.mouse.move(h[j],h[2],steps=6)
            page.mouse.down()
            try:
                page.mouse.move(h[j]+(2 if j==0 else -2),h[2],steps=3)
                snap(key)
                st[key]['dateBoxes']=[t[:4] for t in f.evaluate(ctrl,b).get('spans',[]) if re.search(r'\d[-/.年月]\d',t[4]) and abs(t[1]-h[2])<50]
            finally:page.mouse.up()
            page.mouse.move(1,1)
    if not extrema(st['base']):return
    best={}
    for i in range(15):
        b=center()
        left=max(0,b['x']);right=min(1280,b['x']+b['width'])
        marks=measure(b)
        if not marks:break
        def distance(t):return min(t[0]-left,right-t[2])
        t=min(marks,key=distance)
        side='left' if t[0]-left<right-t[2] else 'right'
        dist=round(distance(t))
        rec=dict(step=i,side=side,dist=dist,box=t[:4],count=len(marks))
        info.append(rec)
        if dist<best.get(side,1e5) and (dist<=45 or i==0):
            page.wait_for_timeout(400)
            if t in measure(b):
                key='boundary'+str(i)
                snap(key)
                if t in extrema(st[key]):
                    rec['frame']=key;best[side]=dist
        if dist<-5:break
        if i>1 and info[-3]['box']==info[-2]['box']==t[:4]:break
        # Zoom towards the opposite side to displace this mark. Use a short pan
        # only near the edge so the mark does not leave the domain in one jump.
        y=max(5,min(892,b['y']+.4*b['height']))
        sign=-1 if side=='left' else 1
        if 0<=dist<53 and i%2==0:
            start=left+.5*(right-left)
            page.mouse.move(start,y);page.mouse.down()
            try:page.mouse.move(start+sign*(dist+16),y,steps=8)
            finally:page.mouse.up()
            rec['action']='pan'
        else:
            center_x=(t[0]+t[2])/2
            shift=max(25,min(.35*(right-left),max(5,dist)*2.3))
            mouse=max(left+25,min(right-25,center_x-sign*shift))
            page.mouse.move(mouse,y);page.mouse.wheel(0,-100)
            rec['action']='wheel'
        page.mouse.move(1,1)
        page.wait_for_timeout(400)
def frames(a,role):
    root=ROOT/a
    if not (root/'receipt.json').exists():return [],{}
    rec=read(root/'receipt.json')
    shots=[t for t in rec['actions'] if 'frame' in t and t['dist']<40]
    out=[];observations={}
    if shots:
        hit=min(shots,key=lambda t:t['dist'])
        out.append((hit['frame'],root/(hit['frame']+'.jpg')))
        observations['labelToEdgePx']=hit['dist']
        observations['labelBox']=hit['box']
    if role=='visual':
        for name in ('leftEnd','rightEnd'):
            if name in rec['states']:
                out.append((name,root/(name+'.jpg')))
                observations[name]=rec['states'][name].get('dateBoxes',[])[:4]
    return out,observations
def one(a):
    if not (ROOT/a/'receipt.json').is_file():subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=64,check=True)
if __name__=='__main__':
    if sys.argv[1]=='--one':
        from probe18 import capture as play
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('bad id')
        root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        play(*pkg(a,root),ROOT/a,'boundary',.5,.5)
    else:
        for name in sys.argv[1:]:
            ids=read(D/'goal16'/(name+'.json'))
            with ThreadPoolExecutor(8) as pool:list(pool.map(one,ids))
            facts=[frames(a,'visual')[1] for a in ids]
            print(name,len(ids),sum('leftEnd' in u for u in facts),sum('labelToEdgePx' in u for u in facts),sum(u.get('labelToEdgePx',0)<-5 for u in facts),flush=True)
