"""Check only explicitly named OHLC fields and ECharts data dimensions."""
import json,re
from inputs15 import page

def requirements(query):
    patterns={'candlestick':'蜡烛图|[kK]\\s*线','volume':'成交量|量柱','hover':'悬停|悬浮|鼠标|指到','zoom':'缩放|放大|缩小','pan':'拖动|平移|拖拽','extrema':'最高点|最低点|高低点'}
    return [k for k,v in patterns.items() if re.search(v,query)]+sorted(set(re.findall(r'\bMA\s*\d+',query.upper())))

def named_rows(s):
    decoder=json.JSONDecoder()
    for m in re.finditer(r'\{\s*"(?:date|d|time|o|open)"\s*:',s):
        try:
            v,_=decoder.raw_decode(s,m.start())
            dt=v.get('date',v.get('d',v.get('time')))
            if not isinstance(dt,str) or not re.fullmatch(r'20\d\d[-/]?\d\d[-/]?\d\d',dt):continue
            row=[v.get(k,v.get(k[0])) for k in ('open','close','low','high')]
            if all(isinstance(t,(int,float)) for t in row):yield [dt,*row]
        except (ValueError,AttributeError):continue

def finance(a,states):
    q,s=page(a)
    rows=list(named_rows(s))
    result=dict(requirements=requirements(q),named_rows=len(rows),named_invalid=[],charts=[],component_review=[])
    for dt,o,c,l,h in rows:
        if not l<=min(o,c)<=max(o,c)<=h:result['named_invalid'].append([dt,o,c,l,h])
    for idx,chart in enumerate(states['initial'].get('charts',[])):
        for r in chart['series']:
            if r['kind']!='candlestick' or not r['bars']:continue
            result['charts'].append(dict(index=idx,name=r['name'],rows=len(r['bars']),invalid=len(r['invalid']),sample=r['invalid'][:2],geometry_errors=r['errors'][:2]))
    series=[r for chart in states['initial'].get('charts',[]) for r in chart['series']]
    if result['charts']:
        if 'volume' in result['requirements'] and not any(r['kind']=='bar' for r in series):result['component_review'].append('volume')
        for k in result['requirements']:
            if k.startswith('MA') and not any(k.replace(' ','') in r['name'].upper().replace(' ','') for r in series):result['component_review'].append(k)
    return result
