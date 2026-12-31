"""Repeat hover on laptop dimensions. Ignore page margins and non-data decorations."""
from common import *
import subprocess
G=D/'goal16'
def take(a):
    root=G/'reprobe'/a/'tips'
    if not (root/'states.json').exists():
        try:subprocess.run([sys.executable,'-B','probe16.py',a,'tips'],check=True,timeout=40)
        except subprocess.SubprocessError as e:print(a,type(e).__name__,flush=True)
def overflow(a):
    root=G/'reprobe'/a/'tips'
    if not (root/'states.json').exists():return None
    states=read(root/'states.json')['states']
    out=[]
    for name,st in states.items():
        if not name.startswith('tip'):continue
        for b,txt,_,c,opacity in st.get('pop',[]):
            if not re.search('收盘|开盘|最高|成交量|收 |开 ',txt) or not re.search(r'\d',txt) or b[3]-b[1]<30:continue
            missed=max(0,-b[0],b[2]-1100,b[3]-720,-b[1],c[0]-b[0],c[1]-b[1],b[2]-c[2],b[3]-c[3])
            if missed>10 and b[1]<720 and b[0]<1100:out.append(dict(frame=name,bounds=b,hidden=missed))
    return out
if __name__=='__main__':
    with ThreadPoolExecutor(10) as pool:
        for name in sys.argv[1:]:
            ids=read(G/(name+'.json'))
            list(pool.map(take,ids))
            print(name,sum(bool(overflow(a)) for a in ids),flush=True)
