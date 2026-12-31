"""Test deep wheel reversal, not just the first few steps. No model calls."""
from common import D,read,digest
from probe28 import package
from target26 import capture
from common36 import HIT
from playwright.sync_api import Error as BrowserError
import re

def eligible(source):
    # Prioritize custom handlers with discrete rounding. JS is never interpreted here.
    return bool(re.search(r"['\"]wheel['\"]|\bonwheel\b",source,re.I) and re.search(r'Math\.(round|floor|trunc)\s*\(',source))

def signature(state):
    rect=state.get('rect')
    if not rect:return None
    x,y,w,h=[rect[k] for k in ['x','y','width','height']]
    ticks=set()
    bars=set()
    for g in state.get('geometry',[]):
        for t in g.get('text',[]):
            if x<=t[0]<=x+w and y+.58*h<t[1]<y+h+20 and re.fullmatch(r'(?:\d{4}[-/年])?\d{1,2}[-/月]\d{1,2}日?',str(t[4])):
                ticks.add((round(t[0]),t[4]))
        for b in g.get('bars',[]):
            if x<b[0]<b[2]<x+w and y<=b[1]<=y+h and 1<=b[2]-b[0]<=w*.43:
                bars.add(round((b[0]+b[2])/2))
    return dict(count=len(bars),dates=sorted(ticks)[:20])

def stuck(seq):
    if len(seq)!=5 or not all(seq):return False
    base,deep,limit,reverse,repeat=seq
    return bool(base['count']>=6 and 2<=limit['count']<=base['count']/2
                and len(limit['dates'])>=2 and base['dates']!=limit['dates']
                and deep==limit==reverse==repeat)

def probe(page,f,plot,snap,desc):
    # Passive observer confirms wheel events reached the same visible chart.
    f.evaluate("""() => {window.__wheel37=[]; window.addEventListener('wheel',e=>{
      setTimeout(()=>window.__wheel37.push([Math.sign(e.deltaY),e.defaultPrevented]),0);
    },{capture:true,passive:true})}""")
    desc['series']=[]
    def center():
        plot.evaluate('el=>el.scrollIntoView({block:"center",behavior:"instant"})')
        page.wait_for_timeout(180)
        box=plot.bounding_box()
        if not box:return
        pos=[round(box['x']+box['width']*.53),round(box['y']+box['height']*.38)]
        if plot.evaluate(HIT,pos):return pos
    def save(key):
        page.mouse.move(1,1)
        page.wait_for_timeout(260)
        snap(key)
        desc['series'].append(signature(desc['states'][key]))
    def zoom(key,sign,n):
        xy=center()
        if not xy:return False
        page.mouse.move(*xy,steps=4)
        for i in range(n):
            if i%4==0 and not plot.evaluate(HIT,xy):return False
            page.mouse.wheel(0,sign*170)
            page.wait_for_timeout(74)
        save(key)
        return True
    try:
        if not center():return
        save('before')
        if not zoom('deep',-1,19):return
        if not zoom('limit',-1,6):return
        if not zoom('reverse',1,12):return
        if not zoom('retry',1,15):return
        wheels=f.evaluate('window.__wheel37')
        desc['wheelCounts']=[sum(d==sg and prevented for d,prevented in wheels)for sg in (-1,1)]
        desc['stuck']=stuck(desc['series']) and min(desc['wheelCounts'])>=15
    except BrowserError as e:desc['partial']=type(e).__name__

def collect(a,root):
    ws,name=package(a)
    out=root/'zoom37'/a
    capture(ws,name,out,local_probe=probe)
    path=out/'receipt.json'
    rec=read(path)
    proof=dict(counts=[s['count'] if s else None for s in rec['series']],events=rec.get('wheelCounts'),
               verified=bool(rec.get('stuck') and not rec['errors'] and not rec['blocked']),
               receipt=digest(path.read_bytes()))
    if proof['verified']:
        proof['images']=[dict(path=str(p.relative_to(D)),sha=digest(p.read_bytes())) for p in [out/(k+'.jpg') for k in ('before','deep','limit','reverse','retry')]]
    return proof
