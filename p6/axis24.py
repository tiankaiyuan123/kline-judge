"""Measure a price badge background covering a different tick, including after stock switches."""
from common import *
from verify_geometry22 import intersection
from packet21 import evidence_root
from instruments24 import ROOT as SERIES
def measure(s):
    b=s.get('rect')
    if not b:return None
    x,y,w,h=[b[t] for t in ('x','y','width','height')]
    for layer in s.get('geometry',[]):
        labels=[v for v in layer['text'] if re.fullmatch(r'\d+(?:\.\d+)?',v[4]) and
                x<=v[0]<v[2]<=x+w and y<=v[1]<v[3]<=y+h and (v[0]<x+.15*w or v[2]>x+.85*w)]
        if len(labels)<2:continue
        for l,t,r,d,*style in layer.get('bars',[]):
            if not (22<=r-l<=100 and 12<=d-t<=36 and (l<x+.15*w or r>x+w*.85)):continue
            if not style or not re.fullmatch(r'#[a-fA-F0-9]{6}|rgb\([0-9, ]+\)',str(style[0])):continue
            for j,label in enumerate(labels):
                if not (l+1<=label[0] and r-1>=label[2] and t<=label[1] and d>=label[3]):continue
                if abs(label[1]+label[3]-t-d)>4:continue
                for other in labels[:j]:
                    if float(label[4])==float(other[4]):continue
                    dx,dy=intersection([l,t,r,d],other)
                    if dx>=.6*(other[2]-other[0]) and dy>=max(3,.45*(other[3]-other[1])):
                        return dict(badge=[l,t,r,d],color=style[0],price=label,tick=other,hidden=[dx,dy])
def detect(a,history=False):
    root=evidence_root(a)
    probes=[(D/'check13'/a,'states.json')] if history else [(root,'receipt.json'),(SERIES/a,'receipt.json')]
    for folder,key in probes:
        if not (folder/key).exists():continue
        rec=read(folder/key)
        names=['initial','full','zoom','pan'] if history else ['base','zoom0','zoom1','zoom2','leave','restore']
        names+=[v['frame'] for v in rec.get('actions',[]) if isinstance(v,dict) and v.get('changed')]
        for name in names:
            hit=measure(rec['states'].get(name,{}))
            if hit:
                image=folder/(name+'.jpg')
                if not image.exists():raise ValueError('missing price tick image')
                return dict(**hit,frame=name,image=str(image.relative_to(D)))
if __name__=='__main__':
    for group in sys.argv[1:]:
        ids=read(D/'goal16'/(group+'.json'))
        hits={a:h for a in ids if (h:=detect(a,group=='history23'))}
        print(group,len(ids),[(ids.index(a),h['frame'],h['price'][4],h['tick'][4],h['hidden']) for a,h in hits.items()],flush=True)
        write(D/'goal16'/('axis24-'+group+'.json'),hits)
