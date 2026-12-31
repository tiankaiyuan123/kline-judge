"""Reconcile receipts without saving auth headers."""
from common import *
import statistics
G=D/'goal16'
def report():
    logs=[json.loads(t) for t in (G/'calls.jsonl').read_text().splitlines() if t]
    rows=read(D/'charges.json')
    initial=[]
    price=lambda rows:sum(x['quota'] for x in rows)/500000
    credit=defaultdict(list)
    for x in rows:
        credit[x['model_name'],x['prompt_tokens'],x['completion_tokens']].append(x['quota'])
    groups=defaultdict(list)
    for t in logs:
        usage=t.get('usage') or {}
        amounts=credit[t['model'],usage.get('prompt_tokens'),usage.get('completion_tokens')]
        name=t['task'].split('-')[0]
        groups[(t['run'],name)].append(dict(ok=bool(t.get('ok')),seconds=t['seconds'],tokens=usage.get('total_tokens',0),input=usage.get('prompt_tokens',0),output=usage.get('completion_tokens',0),quota=amounts.pop() if amounts else None))
    out=[]
    for (run,name),data in groups.items():
        out.append(dict(run=run,stage=name,n=len(data),errors=sum(not t['ok'] for t in data),median_seconds=statistics.median(t['seconds'] for t in data),tokens=sum(t['tokens'] for t in data),input=sum(t['input'] for t in data),output=sum(t['output'] for t in data),usd=sum((t['quota'] or 0) for t in data)/500000,unmatched=sum(t['quota'] is None for t in data)))
    return dict(prior=price(initial),cumulative=price(rows),increase=round(price(rows)-price(initial),6),receipts=sum(x['usd'] for x in out),tokens=sum(x['tokens'] for x in out),breakdown=out)
if __name__=='__main__':
    r=report();write(G/'ledger.json',r)
    print({k:v for k,v in r.items() if k!='breakdown'})
    for v in r['breakdown']:print(v['run'],v['stage'],v['n'],v['errors'],v['unmatched'],round(v['usd'],3))
