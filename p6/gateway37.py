"""Private run ledger. Use one batch per working copy."""
import os
import meter30 as m
from meter30 import G,D,read,save_once,digest,threading,time,json,neon16,httpx
from wire29 import NeonTransport
from fair30 import Admission,PacedTransport
from collections import Counter
def setup(run):
    global R,RUN,CAP,ROOT
    RUN=run
    CAP=neon16.CAP
    ROOT=G/run
    if not neon16.RESERVE<=CAP<float('inf'):
        raise ValueError('Set finite KLINE_CAP_USD >= 1.60')
    if not neon16.BASE.startswith('https://') and not (
            neon16.BASE.startswith('http://') and os.getenv('KLINE_ALLOW_HTTP')=='1'):
        raise ValueError('Configure KLINE_API_BASE with HTTPS')
    R=G/('meter-'+run)
    R.mkdir(mode=0o700,exist_ok=False)
    m.CAP=neon16.CAP=CAP
    m.R=m.budget16.D=R
    m.RUN=RUN

class Client(m.Client):
    def __init__(self,run):
        setup(run)
        self.attempts=Counter(x['task'] for x in m.calls())
        self.busy=self.peak=0
        self.stats_lock=threading.Lock()
        super().__init__()
        self.queue=Admission(self.lock,lambda:CAP-self.used,timeout=2400)
        self.c=PacedTransport(NeonTransport(self.c),self.queue)
    def update(self):
        while not self.closed.wait(6):
            try:
                self.reconcile()
                self.queue.changed()
            except Exception as e:
                print('meter retry',type(e).__name__,flush=True)
    def call(self,run,task,prompt,images,validate):
        if run!=RUN:raise ValueError('run mismatch')
        if (ROOT/(task+'.json')).exists():
            return neon16.Client.call(self,run,task,prompt,images,validate)
        for trial in range(self.attempts[task],3):
            start=time.time()
            try:
                with self.gate:
                    admitted=time.time()
                    with self.stats_lock:
                        self.busy+=1
                        self.peak=max(self.peak,self.busy)
                    try:
                        self.attempts[task]+=1
                        return self.c.attempt(lambda *args:neon16.Client.call(self,*args),run,task,prompt,images,validate,reserve=neon16.RESERVE)
                    finally:
                        with self.stats_lock:
                            self.busy-=1
                            with (R/'network.jsonl').open('a') as f:
                                print(json.dumps([task,start,admitted,time.time(),self.busy,self.peak]),file=f)
            except (ValueError,httpx.HTTPError) as e:
                if str(e)=='packet size' or trial==2:raise
                if str(e)=='truncation':
                    prompt+=' 请直接逐项输出最简短的 JSON，不要重复核算或复述。'
                elif isinstance(e,ValueError):
                    prompt+=' 请严格使用实际图名。每项 frame 都必须在以下列表内。若有 frames 字段须引用两张不同的图。'+','.join(n for n,p in images)
                time.sleep(1)
        raise RuntimeError('attempt limit')

class Gateway:
    def __init__(self, run):
        self.core = Client(run)

    def call(self, run, task, prompt, images=(), validate=None):
        return self.core.call(run, task, prompt, images, validate)

    def close(self):
        self.core.close()
