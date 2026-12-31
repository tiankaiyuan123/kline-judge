"""Conservative operator budget independent of other callers' token receipts."""
from common import *
from neon16 import G, RESERVE, CAP
def accounting():
    cap=read(G/'allocation22.json')
    logs=[json.loads(s) for s in (G/'calls.jsonl').read_text().splitlines() if s.strip()][cap['first_call_line']-1:]
    rows=read(D/'charges.json')
    total=sum(t['quota'] for t in rows)/500000
    # A matched receipt is already included in total. On timeout the charge is
    # unknown. Keep room even when somebody else has paid for a similar request.
    unresolved=sum(not t.get('usage') for t in logs)
    reserve=round(cap['held']+unresolved*RESERVE,6)
    effective=min(float(CAP),cap['cap_usd'],cap['start_usd']+cap['additional_usd'])
    return dict(ceiling=effective,settled=total,reserved=reserve,
        unknown_attempts=unresolved,headroom=round(effective-total-reserve,6),
        max_next_batch=max(0,int((effective-total-reserve)/RESERVE)))

def before_dispatch(c,run):
    if not run.startswith('coverage21-') or not (G/'allocation22.json').exists():return
    if not hasattr(c,'used'):return
    info=accounting()
    c.used=max(c.used,CAP-info['headroom'])
    print('additional unresolved hold',info['reserved'],'next batch capacity',info['max_next_batch'],flush=True)
    with (G/'budget23.jsonl').open('a') as f:
        print(json.dumps(dict(time=time.time(),run=run,**info)),file=f)
if __name__=='__main__':print(accounting())
