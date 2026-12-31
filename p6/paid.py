from visual import *
import fcntl
from collections import Counter
os.umask(0o077)
# Allocations are serialized. Previously reserved, still pending jobs are
# charged at the full remaining ceiling by limit(), including the original batch.
lock=(D/'allocation.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
def limit(rows):
 calls=Counter(x['model_name'].split('-')[-1] for x in rows)
 reserve={'carbon':2.1,'neon':1.60,'hydrogen':.65}
 # Includes pilots and all requests dispatched at time of first stop.
 issued=Counter()
 if (D/'reserved.jsonl').exists():
  for record in (D/'reserved.jsonl').read_text().splitlines():
   item=json.loads(record);issued[item['model']]+=len(item['ids'])
   if item.get('group')=='detail-verify':reserve['neon']=1.6
 pending=issued-calls
 spent=sum(x['quota'] for x in rows)/500000
 held=sum(reserve[k]*n for k,n in pending.items())
 print('USD',round(spent,4),'pending',pending,'reserved',round(held,2),flush=True)
 for x in rows:
  m=x['model_name'].split('-')[-1]
  if x['quota']/500000>reserve[m] or x['quota']>15*(x['prompt_tokens']+x['completion_tokens'])+1:raise ValueError('unexpected tariff')
 return spent+held,reserve
