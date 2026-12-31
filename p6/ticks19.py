"""Read displayed, evenly spaced axis ticks; keep rounding differences as evidence."""
from common import *
from decimal import Decimal
from itertools import combinations
def inspect(s):
    b=s['rect']
    rows=defaultdict(set)
    for g in s['geometry']:
        for l,t,r,u,txt,*_ in g['text']:
            if not (b['y']-6<t<b['y']+.82*b['height']):continue
            if not re.fullmatch(r'\d{1,6}(?:\.\d{1,4})?',txt):continue
            if b['x']+.2*b['width']<l<b['x']+.77*b['width']:continue
            for kind,x in [('left',l),('right',r)]:rows[kind,round(x)].add((round(t),txt))
    best=[]
    for (_,x),vals in rows.items():
        if not 4<=len(vals)<=50:continue
        vals=sorted(vals)
        for i,j in combinations(range(len(vals)),2):
            dy=vals[j][0]-vals[i][0]
            if dy<14 or Decimal(vals[i][1])<=Decimal(vals[j][1]):continue
            chain=[vals[i],vals[j]]
            for t,txt in vals[j+1:]:
                if abs(t-chain[-1][0]-dy)<=2 and Decimal(txt)<Decimal(chain[-1][1]):chain.append((t,txt))
            if len(chain)>len(best):best=chain
    if len(best)<4:return {}
    units=[Decimal(txt) for _,txt in best]
    steps=[a-b for a,b in zip(units,units[1:])]
    unit=Decimal(1).scaleb(min(t.as_tuple().exponent for t in units))
    diff=max(steps)-min(steps)
    return dict(values=[txt for y,txt in best],y=[y for y,txt in best],steps=list(map(str,steps)),adjacent_cent=any(abs(a-b)==Decimal('.01') for a,b in zip(steps,steps[1:])),step_span=str(diff),within_rounding=diff<=unit,tick_gap_cent=min(steps)==Decimal('.01'))
def batch(ids):
    out={}
    for a in ids:
        states=read(D/'check13'/a/'states.json')['states']
        out[a]={k:inspect(states[k]) for k in ('initial','full','zoom','pan') if k in states}
    return out
if __name__=='__main__':
    g=D/'goal16'
    from validate import truth
    for name,ids in [('baseline',list(read(D/'notes13.json'))),('blind',read(g/'eligible.json'))]:
        r=batch(ids);write(g/(name+'-ticks19.json'),r)
        h=truth(ids)
        for key in ['initial','all']:
            pick=lambda v: [l for k,l in v.items() if l and k in (['initial'] if key=='initial' else v)]
            available=[a for a,v in r.items() if pick(v)]
            subset=[a for a in available if any(t['adjacent_cent'] and t['within_rounding'] for t in pick(r[a]))]
            print(name,key,len(available),len(subset),Counter(h[a][6] for a in subset),sum(any(t['tick_gap_cent'] for t in pick(r[a])) for a in available))
