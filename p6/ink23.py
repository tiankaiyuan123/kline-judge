"""Verify text against the matching label background in the same Canvas drawing pass."""
from common import *
import subprocess
ROOT=D/'ink23'
def observe(f,desc,detail):
    labels=f.evaluate('window.__labelInk()')
    desc['ink']=labels
    for label in labels:
        if label['frame'] and max(label['top'],label['bottom'])>=1:
            name=label['kind']+'Ink'
            if name in desc.get('clips',{}):continue
            x,y,r,b=label['glyph']
            detail(name,(x+r)/2,(y+b)/2)
def facts(a):
    root=ROOT/a
    if not (root/'receipt.json').exists():return []
    return [v for v in read(root/'receipt.json')['ink'] if v['frame'] and max(v['top'],v['bottom'])>=1]
def one(a):
    if not (ROOT/a/'receipt.json').is_file():subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=50,check=True)
if __name__=='__main__':
    if sys.argv[1]=='--one':
        from probe18 import capture
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('bad id')
        root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        capture(*pkg(a,root),ROOT/a,'ink',.5,.5)
    else:
        for name in sys.argv[1:]:
            ids=read(D/'goal16'/(name+'.json'))
            with ThreadPoolExecutor(6) as pool:list(pool.map(one,ids))
            print(name,len(ids),[(i,[(t['kind'],t['top'],t['bottom']) for t in facts(a)[:3]]) for i,a in enumerate(ids) if facts(a)],flush=True)
