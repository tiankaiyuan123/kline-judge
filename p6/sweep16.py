"""Follow plotted extrema through zoom and repeated small pans."""
from common import *
import subprocess
G=D/'goal16'
def test(a):
    out=G/'sweep'/a
    if (out/'trace.json').exists():return
    s=read(D/'check13'/a/'states.json')['states']
    if not any(re.search('最高|最低|区间高|区间低|高[:： ]|低[:： ]',t[4]) for k in ('initial','zoom') for g in s[k]['geometry'] for t in g['text'] if re.search(r"\d",t[4])):return
    try:subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=64,check=True)
    except Exception as e:print(a,type(e).__name__,flush=True)
def run(a):
    from probe16 import capture
    root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
    capture(*pkg(a,root),G/'sweep'/a,'follow_extrema')
if __name__=='__main__':
    if sys.argv[1]=='--one':run(sys.argv[2])
    else:
        with ThreadPoolExecutor(9) as pool:
            for roster in sys.argv[1:]:
                list(pool.map(test,read(G/(roster+'.json'))))
                print('done',roster,flush=True)
