"""Recompute window and full-history facts from ascending frozen price rows."""
import re
from decimal import Decimal


def price_stats(rows, previous=None):
    if not rows:
        raise ValueError('empty series')
    if any(a[0]>=b[0] for a,b in zip(rows,rows[1:])):
        raise ValueError('non-unique or unsorted dates')
    values=[Decimal(str(r[2])) for r in rows]
    first=values[0]
    last=values[-1]
    def pct(value,base):
        return float(round(100*(value/base-1),5))
    peak=0
    dd=(0,0,0)
    for i,v in enumerate(values):
        if v>values[peak]:
            peak=i
        loss=v/values[peak]-1
        if loss<dd[0]:
            dd=(loss,peak,i)
    pairs=list(zip(values,values[1:]))
    if previous is not None:
        pairs.insert(0,(Decimal(str(previous[2])),first))
    return dict(dates=[rows[0][0],rows[-1][0]],days=len(rows),
                first_to_last_pct=pct(last,first),
                prev_to_last_pct=pct(last,pairs[0][0]) if previous is not None else None,
                close_dd_pct=float(round(100*dd[0],5)),
                peak=rows[dd[1]][:3],trough=rows[dd[2]][:3],
                high=max(rows,key=lambda r:Decimal(str(r[3])))[:5],
                low=min(rows,key=lambda r:Decimal(str(r[4])))[:5],
                up_down_flat=[sum(b>a for a,b in pairs),sum(b<a for a,b in pairs),sum(b==a for a,b in pairs)],
                missing_previous=int(previous is None))


def chart_reference(rows,trials):
    data=dict(full=price_stats(rows))
    index={r[0]:i for i,r in enumerate(rows)}
    y=next(i for i,r in enumerate(rows) if r[0][:4]==rows[-1][0][:4])
    if y:
        data['ytd']=price_stats(rows[y:],rows[y-1])
    def window(pair):
        if not pair or any(d not in index for d in pair):
            return None
        a,b=map(index.get,pair)
        if a>b:
            return None
        return price_stats(rows[a:b+1],rows[a-1] if a else None)
    if len(trials)==2:
        for key in ('initial','selected'):
            if trials[0].get(key)==trials[1].get(key):
                values=window(trials[0].get(key))
                if values:
                    data[key]=values
        if 'selected' in data:
            counts=[]
            for t in trials:
                lines=[s for s in t['window_labels'] if all(d in s for d in data['selected']['dates'])]
                counts.append(sorted(set(int(n) for n in re.findall(r'(\d+)\s*(?:个?交易日|条记录)', ' '.join(lines)))))
            data['visible_counts']=counts
            if counts[0]==counts[1] and len(counts[0])==1:
                data['count_match']=counts[0][0]==data['selected']['days']
    return data



def window_offset(rows,window):
    """Use the task contract and last available session, never the sample ID."""
    from calendar import monthrange
    from datetime import date
    end=date.fromisoformat(rows[-1][0])
    if window=='半年':
        year,month=divmod(end.year*12+end.month-1-6,12)
        start=date(year,month+1,min(end.day,monthrange(year,month+1)[1]))
    elif window=='年初至今':
        start=end.replace(month=1,day=1)
    else:
        m=re.search(r'(\d+)\s*(?:个)?交易日',window)
        if not m or int(m[1])<1:
            raise ValueError('unknown analysis window')
        return max(0,len(rows)-int(m[1]))
    return next(i for i,r in enumerate(rows) if r[0]>=start.isoformat())


def narrow_verdict(widths):
    if any(type(w)==int and w>398 for w in widths):
        score=0
    elif len(widths)==3 and all(type(w)==int and 0<w<=398 for w in widths):
        score=1
    else:
        score='U'
    return [score,'390px视口，初开、拖动后缩窄、缩放平移后缩窄的文档宽度 '+str(widths)]
