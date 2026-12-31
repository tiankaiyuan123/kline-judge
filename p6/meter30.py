"""New batch only. USD hard ceiling and explicit per-call reservations."""
from pathlib import Path
import collections,json,time,threading,os,getpass,httpx,hashlib,fcntl
import neon16,budget16
from common import read,D,digest
from kline26 import save_once,G
R=D
RUN=None
CAP=neon16.CAP
def lines(path):
    if not path.exists():return []
    return [json.loads(l) for l in path.read_text().splitlines() if RUN in l]
def calls():return [t for t in lines(G/'calls.jsonl') if t['run']==RUN]
def accounting(receipts):
    out=calls()
    reserve=[i.split('/')[-1] for x in lines(D/'reserved.jsonl') for i in x['ids'] if i.startswith(RUN+'/')]
    sent=collections.Counter(reserve)
    for x in out:sent[x['task']]-=1
    if any(x<0 for x in sent.values()):raise ValueError('reservation missing')
    start=read(R/'start.json')['when']
    rows=collections.defaultdict(list)
    for x in receipts:
        if x['created_at']>=start-8:rows[x['model_name'],x['prompt_tokens'],x['completion_tokens']].append(x['quota'])
    for unit in rows.values():unit.sort()
    total=held=tokens=missing=0
    for x in out:
        use=x.get('usage') or {}
        k=(x['model'],use.get('prompt_tokens'),use.get('completion_tokens'))
        tokens+=use.get('total_tokens',0)
        if rows[k]:total+=rows[k].pop()
        else:
            missing+=1
            held+=4.90 if x['max_tokens']>32768 else 1.60
    for task,num in sent.items():
        if num:held+=num*(4.90 if (R/'extended'/task).is_file() else 1.60)
    return dict(time=time.time(),calls=len(out),failed=sum(not x.get('ok') for x in out),
                usd=total/500000,held=round(held,4),tokens=tokens,missing=missing,pending=sum(sent.values()))
class Client(neon16.Client):
    def __init__(self):
        self.lock=threading.Lock()
        self.ledger=G/'calls.jsonl'
        key = getpass.getpass('Gateway key: ').strip()
        if not key:
            raise ValueError('Missing key')
        self.c=httpx.Client(base_url=neon16.BASE,headers={'Authorization':'Bearer '+key},trust_env=False,timeout=httpx.Timeout(1200,read=1900))
        self.used=CAP
        if not (R/'charges.json').exists():save_once(R/'charges.json',[])
        if not (R/'start.json').exists():
            assert not calls()
            save_once(R/'start.json',dict(run=RUN,when=time.time(),cap=CAP))
        if self.reconcile()['pending']:raise RuntimeError('pending request on startup')
        self.gate=threading.BoundedSemaphore(100)
        self.closed=threading.Event()
        self.thread=threading.Thread(target=self.update,daemon=True)
        self.thread.start()
    def update(self):
        while not self.closed.wait(15):
            try:self.reconcile()
            except Exception as e:print('reconcile pending',type(e).__name__,flush=True)
    def reconcile(self):
        rows=budget16.reconcile(self.c)
        with self.lock:
            bill=accounting(rows)
            self.used=bill['usd']+bill['held']
            with open(R/'cost.jsonl','a') as f:print(json.dumps(bill),file=f)
            print('bill',bill,flush=True)
            if self.used>CAP+1e-7:raise RuntimeError('unexpected rate')
            return bill
    def close(self):
        self.closed.set();self.thread.join()
        try:self.reconcile()
        finally:self.c.close()
