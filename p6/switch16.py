from common import *
from inputs15 import page
import subprocess
G=D/'goal16'
def buttons(a):
    root=G/'reprobe'/a/'window_switch'
    if not (root/'states.json').exists():return {}
    return read(root/'states.json').get('buttons',{})
def take(a):
    s=page(a)[1]
    if not re.search(r'(?:最近|近|全部)\s*\d+\s*(?:个)?(?:交易)?(?:日|天)',s):return
    if buttons(a):return
    try:subprocess.run([sys.executable,'-B','probe16.py',a,'window_switch'],timeout=45,check=True)
    except subprocess.SubprocessError as e:print(type(e).__name__,flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(7) as pool:
        for name in sys.argv[1:]:
            ids=read(G/(name+'.json'))
            list(pool.map(take,ids))
            print(name,sum(bool(buttons(a)) for a in ids),flush=True)

def missing(a):
    if not buttons(a):return []
    import numpy as np
    from PIL import Image
    root=G/'reprobe'/a/'window_switch'
    def ink(k,s):
        b=s['rect']
        with Image.open(root/(k+'.jpg')) as im:
            rgb=np.array(im.convert('RGB'),dtype=np.int16)
        x,y=int(b['x']),int(b['y'])
        w,h=int(b['width']),int(b['height'])
        im=rgb[max(0,y+int(.08*h)):y+int(.68*h),max(0,x+int(.08*w)):x+int(.90*w)]
        r,g,b=im.transpose(2,0,1)
        return int((((r-g>48)&(r-b>35))|((g-r>40)&(g-b>0))).sum())
    counts={k:ink(k,v) for k,v in read(root/'states.json')['states'].items()}
    return [dict(frame=k,before=counts['before'],after=c) for k,c in counts.items() if counts['before']>=600 and c<20]
