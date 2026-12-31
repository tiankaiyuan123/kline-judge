"""Cross-check dated OHLC series in rendered HTML against packaged quote files."""
from common import *
from finance15 import named_rows
import math,datetime
def day(v):
    s=str(v).strip().replace('/','-')
    if re.fullmatch(r'20\d{6}',s):s=s[:4]+'-'+s[4:6]+'-'+s[6:]
    if not re.fullmatch(r'20\d\d-\d\d-\d\d',s):raise ValueError('not a day')
    return datetime.date.fromisoformat(s).isoformat()
def prices(row):
    v=tuple(float(x) for x in row)
    if len(v)!=4 or not all(math.isfinite(x) and x>0 for x in v):raise ValueError('invalid price')
    return v
def series(node,field='',depth=0):
    if depth>6:return
    if isinstance(node,dict):
        for k,v in node.items():
            if isinstance(v,(list,dict)):yield from series(v,k,depth+1)
    if not isinstance(node,list) or len(node)<3:return
    out={}
    for row in node[:20000]:
        try:
            if isinstance(row,dict):
                m={str(k).lower():v for k,v in row.items()}
                dt=day(next(m[k] for k in ('date','day','time','trade_date','d','日期') if k in m))
                val=prices(next(m[k] for k in terms if k in m) for terms in [('open','o','开盘'),('close','c','收盘'),('low','l','最低'),('high','h','最高')])
            elif isinstance(row,list) and field in ('qfqday','hfqday','day'):
                dt=day(row[0]);val=prices([row[1],row[2],row[4],row[3]])
            else:continue
            if dt in out and out[dt]!=val:return
            out[dt]=val
        except (TypeError,ValueError,StopIteration,IndexError,RuntimeError):continue
    if len(out)>=3:yield out
def audit(a):
    root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
    ws,name=pkg(a,root)
    src=[]
    for f,sha in read(ws.parent/'index.json')['files'].items():
        p=(ws/f).resolve()
        if p.suffix.lower()!='.json' or not p.is_relative_to(ws.resolve()) or not p.is_file() or p.stat().st_size>12500000:continue
        b=p.read_bytes()
        if digest(b)!=sha:raise ValueError('source digest changed')
        try:data=json.loads(b)
        except (UnicodeError,ValueError,RecursionError):continue
        src.extend((sha,t) for t in series(data))
    base=D/'check15'/a
    states=read(base/('states.json' if (base/'states.json').exists() else 'partial.json'))['states']
    rendered=[]
    for chart in states['initial'].get('charts',[]):
        for r in chart['series']:
            if r['kind']=='candlestick':rendered.append(('echarts',r.get('bars',[])))
    if not rendered:rendered.append(('embedded',list(named_rows((ws/name).read_text(errors='ignore')))))
    checks=[]
    for kind,bars in rendered:
        dt={}
        for row in bars:
            try:dt[day(row[0])]=prices(row[1:])
            except (TypeError,ValueError):continue
        for sha,series_data in src:
            dates=sorted(dt.keys()&series_data.keys())
            if len(dates)<3:continue
            diffs=[d for d in dates if any(abs(x-y)>.005001 for x,y in zip(dt[d],series_data[d]))]
            checks.append(dict(kind=kind,source_sha=sha,overlap=len(dates),equal=len(dates)-len(diffs),differ=len(diffs),
                examples=[[d,dt[d],series_data[d]] for d in diffs[:2]]))
    return dict(source_series=len(src),checks=checks,status='matched' if any(not c['differ'] for c in checks) else 'review_basis' if checks else 'not_comparable')
if __name__=='__main__':
    for name in sys.argv[1:]:
        ids=read(D/'goal16'/(name+'.json'))
        with ThreadPoolExecutor(6) as pool:out=dict(zip(ids,pool.map(audit,ids)))
        print(name,Counter(r['status'] for r in out.values()),sum(bool(r['source_series']) for r in out.values()))
        write(D/'goal16'/('market-'+name+'.json'),out)
