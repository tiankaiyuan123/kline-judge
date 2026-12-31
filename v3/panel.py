import re
from api import read
def normday(text):
    return re.sub(r'(20[0-9]{2})[-年/.]([0-1]?[0-9])[-月/.]([0-3]?[0-9])日?',lambda m:f"{m[1]}-{int(m[2]):02}-{int(m[3]):02}",text)

def parse_panel(text):
    fields={}
    text=text.replace(',','').replace('，','')
    for i,pat in enumerate(['开盘价?|开','收盘价?|收','最高价?|高','最低价?|低','成交量|量']):
        m=re.search(r'(?<!昨)(?<!前)(?<!日)(?<!比)(?<!阳)(?<![上最])(?:'+pat+r')\s*[:：]?\s*[￥¥]?\s*(\d+\.?\d*)',text)
        if m:fields[i]=m[1]
    for i,pat in [(0,'开(?:盘价?)? *[/／] *收(?:盘价?)?'),(2,'最?高价? *[/／] *最?低价?')]:
        m=re.search(pat+r'\s*[:：]?\s*([\d.]+)\s*[/／]\s*([\d.]+)',text)
        if m:fields.update({i:m[1],i+1:m[2]})
    return fields
def match(f,s):
    return abs(float(f)-float(s))<=.50001*10**(-len(f.partition('.')[2]))
def observation(state,other,initial,candles):
    changed=[l.strip() for l in state['text'].splitlines() if l.strip() and l not in initial]
    varying=[l for l in changed if l not in other]
    text=' '.join(changed)
    values=parse_panel(text)
    def valid_days(s):
        return [d for d in re.findall('20[0-9]{2}-[01][0-9]-[0-3][0-9]',re.sub(r'前收\s*[:：]?\s*20\d\d-\d\d-\d\d','',normday(s))) if d in candles]
    dates=valid_days(' '.join(varying))
    all_dates=valid_days(text)
    canvas=[r['t'] for r in state['draw'] if r['k']=='canvas']
    nums=[j for j in values if j<4]
    def correct(d):return sum(match(values[j],candles[d][j+1]) for j in nums)
    hits=[d for d in candles if correct(d)==len(nums)] if len(nums)>=3 else []
    if len(hits)==1 and (not dates or hits[0] in dates):
        chosen=hits[0];via='ohlc'
    elif dates:
        chosen=max(dates,key=correct);via='hover'
    elif valid_days(' '.join(canvas)):
        chosen=valid_days(' '.join(canvas))[-1];via='axis'
    elif len(hits)==1:chosen=hits[0];via='ohlc'
    else:chosen=None;via='?'
    # A number can appear twice, in the static calendar and in a moving panel.
    # A whole-page set difference erases that number. Recover only local OHLC blocks.
    if chosen and len(nums)==4 and 4 not in values:
        blocks=re.findall(re.escape(chosen)+r'[ \n]+开[^\n]{1,90}\n低[^\n]{1,90}\n成交量[^\n]{1,90}',state['text'])
        if len(blocks)==1:
            local=parse_panel(blocks[0])
            if all(local.get(j)==values[j] for j in nums) and 4 in local and match(local[4],candles[chosen][5]):
                values[4]=local[4]
                text=blocks[0].replace('\n',' ')+' '+text
    miss={}
    if chosen:
        for j in nums:
            if not match(values[j],candles[chosen][j+1]):miss['OCHL'[j]]=[values[j],candles[chosen][j+1]]
    return dict(day=chosen,offset=list(candles).index(chosen)-len(candles) if chosen else None,via=via,values=values,mismatch=miss,text=text[:360])
def inspect(f,rows):
    data=read(f)

    candles={r[0]:r for r in rows}
    states=data['states']
    v={}
    for i,op,path in data['actions']:
        for prefix in (f'pre{i}',f'zoom{i}',f'after{i}'+op):
            if prefix+'m' not in states:continue
            points=[states[prefix+j] for j in 'lmrv']
            v[prefix]=[observation(p, set.intersection(*(set(u['text'].splitlines()) for u in points if u is not p)),set(states['chart']['text'].splitlines()),candles) for p in points]
    return {'readings':v,'motion':{k:[r['offset'] for r in rows] for k,rows in v.items()},'paths':data['actions']}
