"""Take device-scale screenshots at initial extrema before the zoom can remove them."""
from common import *
import subprocess
ROOT=D/'labels22'
def capture_labels(page,desc,out):
    s=desc['states']['base']
    b=s['rect']
    labels=[]
    for g in s['geometry']:
        for l,t,r,d,text in g['text']:
            if not b['x']<=l<=r<=b['x']+b['width'] or not b['y']-8<=t<d<=b['y']+b['height']:continue
            if not (0<t<895 and 0<l<1278 and len(text)<42):continue
            match=re.search(r'(?:最高|最低|区间高|区间低|^高|^低|成交量|除息)',text)
            if not match:continue
            if re.search('高|低',match.group()) and not re.search(r'\d',text):continue
            key='highLabel' if '高' in match.group() else 'lowLabel' if '低' in match.group() else 'volumeLabel' if '成交量' in text else 'eventLabel'
            labels.append((key,[l,t,r,d]))
    desc['clips']={}
    for key,box in labels:
        if key in desc['clips']:continue
        x=max(0,min(940,round((box[0]+box[2])/2-170)))
        y=max(0,min(710,round((box[1]+box[3])/2-95)))
        clip=dict(x=x,y=y,width=340,height=190)
        page.screenshot(path=out/(key+'.jpg'),clip=clip,quality=98,scale='device')
        desc['clips'][key]=dict(clip=clip,box=box)
    desc['scale']=page.evaluate('devicePixelRatio')
def one(a):
    if (ROOT/a/'receipt.json').exists():return
    subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=50,check=True)
def images(a):
    root=ROOT/a
    if not (root/'receipt.json').exists():return []
    c=read(root/'receipt.json')
    return [(k,root/(k+'.jpg')) for k in ('highLabel','lowLabel','volumeLabel','eventLabel') if k in c['clips']]
if __name__=='__main__':
    if sys.argv[1]=='--one':
        from probe18 import capture
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('bad id')
        package=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        capture(*pkg(a,package),ROOT/a,'labels',.5,.5)
    else:
        for name in sys.argv[1:]:
            ids=read(D/'goal16'/(name+'.json'))
            with ThreadPoolExecutor(6) as pool:list(pool.map(one,ids))
            print(name,len(ids),Counter(k for a in ids for k,_ in images(a)),flush=True)
