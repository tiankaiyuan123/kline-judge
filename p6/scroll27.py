"""Use a real horizontal wheel gesture. A CSS rule alone is not evidence of access."""
from common import *
from target26 import capture
import subprocess
ROOT=D/'scroll27'

def check(page,frame,plot,snap,desc):
    js=(D/'scroll27.js').read_text()
    desc['widths']={}
    for width in (1280,1024,768):
        page.set_viewport_size({'width':width,'height':900})
        page.wait_for_timeout(520)
        plot.evaluate('e=>e.scrollIntoView({block:"center",inline:"start"})')
        page.wait_for_timeout(350)
        before=plot.evaluate(js)
        if not before:continue
        l,t,r,b=before['plot']
        x=(before['left']+before['right'])/2;y=(max(0,t)+min(899,b))/2
        if not (0<=x<width and 0<=y<900 and l<x<r and t<y<b):continue
        if r<=before['right']+3 or before['port']['x']>1:continue
        key=str(width)
        snap('left'+key)
        page.mouse.move(x,y)
        page.mouse.wheel(before['port']['limit']+100,0)
        page.wait_for_timeout(640)
        page.mouse.move(1,1)
        page.wait_for_timeout(450)
        after=plot.evaluate(js)
        if not after:continue
        snap('right'+key)
        dx=after['port']['x']-before['port']['x']
        shift=r-after['plot'][2]
        readable=(dx>3 and abs(dx-shift)<2 and after['plot'][2]<=after['right']+1 and
                  after['plot'][2]>after['left']+100 and after['port']['x']>=after['port']['limit']-1)
        desc['widths'][key]=dict(before=before,after=after,reachable=readable)
        page.mouse.move(x,y)
        page.mouse.wheel(-before['port']['limit']-100,0)
        page.mouse.move(1,1)
        page.wait_for_timeout(380)

def one(a):
    if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('invalid sample')
    if (ROOT/a/'receipt.json').is_file():return
    package=next(r for r in (D,N,C,A,H/'precision') if (r/'probes'/a/'result.json').exists())
    capture(*pkg(a,package),ROOT/a,local_probe=check)
def facts(a):
    out={}
    for k,v in read(ROOT/a/'receipt.json')['widths'].items():
        if not v['reachable']:continue
        imgs=[ROOT/a/(s+k+'.jpg') for s in ['left','right']]
        out[k]=dict(dx=round(v['after']['port']['x']-v['before']['port']['x']),
            right=round(v['after']['plot'][2]),visible=round(v['after']['right']),
            images={str(p.relative_to(D)):digest(p.read_bytes()) for p in imgs})
    return out
if __name__=='__main__':
    if sys.argv[1]=='--one':one(sys.argv[2])
    else:
        def attempt(a):
            subprocess.run([sys.executable,'-B',__file__,'--one',a],check=True,timeout=80)
        for name in sys.argv[1:]:
            ids=read(D/'goal16'/(name+'.json'))
            with ThreadPoolExecutor(7) as pool:list(pool.map(attempt,ids))
            result={a:facts(a) for a in ids}
            print(name,len(result),'native horizontal scroll reached',sum(bool(x) for x in result.values()),flush=True)
            write(D/'goal16'/('scroll27-'+name+'.json'),result)
