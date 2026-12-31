"""Re-run centred zoom where a floating mark is above the volume panel."""
from common import *
from series25 import capture
from verify_geometry22 import intersection
def inspect(a):
    f=D/'series25'/a/'receipt.json'
    if not f.exists():return {}
    main=read(f)['states']
    if not main:return {}
    roots=[('series25',main)]
    if any(any(s['type']=='bar' for s in l['series']) and any(t[2]=='markPoint' for t in l['labels']) for l in main['base']['layers']):
        dest=D/'focus25'/a
        if not (dest/'receipt.json').exists():
            root=next(r for r in (D,N,C,A,H/'precision') if (r/'probes'/a/'result.json').exists())
            capture(*pkg(a,root),dest,focus=True)
        roots.append(('focus25',read(dest/'receipt.json')['states']))
    out={}
    for typ,states in roots:
        for k,st in states.items():
            for layer in st['layers']:
                x,y,r,b=layer['region']
                for bounds,txt,role in layer['labels']:
                    frame=str((D/typ/a/(k+'.jpg')).relative_to(D))
                    if role=='dataZoom' and re.search(r'\d[-/.年]\d',txt):
                        outside=max(x-bounds[0],bounds[2]-r)
                        if outside>out.get('date',{}).get('outside',0):
                            out['date']=dict(outside=outside,text=txt,bounds=bounds,chart=layer['region'],frame=frame)
                    if role!='markPoint':continue
                    for s in layer['series']:
                        for box in s['shapes']:
                            dx,dy=intersection(bounds,box)
                            if dx<=0 or dy<=0:continue
                            kind=s['type']
                            if dx*dy>out.get(kind,{}).get('area',0):
                                out[kind]=dict(box=box,bounds=bounds,text=txt,pixels=[dx,dy],area=dx*dy,frame=frame)
    return out
if __name__=='__main__':
    for g in sys.argv[1:]:
        ids=read(D/'goal16'/(g+'.json'))
        with ThreadPoolExecutor(4) as pool:v=dict(zip(ids,pool.map(inspect,ids)))
        write(D/'goal16'/('focus25-'+g+'.json'),v)
        print(g,Counter(k for obs in v.values() for k in obs),flush=True)
