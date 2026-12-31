"""V29 batch adapter with separate limits for browser pages, per-page tests and API calls.

Provide a thread-safe metered client from the caller. No client means local-only collection.
One page failure never blocks a different page's automatic review. No human labels.
"""
from pathlib import Path
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from fast29 import prepare,render
from wire29 import lean_upload
from gate29 import HoverClient,confirm_hover,apply_hover
from kline26 import G,save_once
from kline28 import initial_result
from post28 import adjust
from intent16 import spec
from experts16 import expert,RUBRIC
from agent16 import plan,follow
from auto28 import screen

def submit_followups(client,requests,slots,run,a):
    # Serialize same-page cache writes. An API wait must never occupy a browser slot.
    jobs=[]
    class Dispatch:
        def call(self,*args,**kwargs):
            jobs.append(requests.submit(client.call,*args,**kwargs))
    with slots:
        steps=plan(run,a)
    for role,operation in steps:
        with slots:
            follow(Dispatch(),run,a,role,operation)
    for job in jobs:job.result()

class BoundedClient:
    def __init__(self,client,slots,extended_call=None):
        self.extended_call=extended_call
        self.lock_stats=threading.Lock()
        self.active=self.peak=self.calls=0
        self.busy=self.wait=0.0
        self.core=client
        self.gate=threading.BoundedSemaphore(slots)
    def call(self,*args,**kwargs):
        submitted=time.monotonic()
        with self.gate:
            started=time.monotonic()
            with self.lock_stats:
                self.wait+=started-submitted
                self.calls+=1
                self.active+=1
                self.peak=max(self.peak,self.active)
            try:
                return self.core.call(*args,**kwargs)
            except ValueError as exc:
                if str(exc)!='truncation' or self.extended_call is None:raise
                # Only an explicit, separately metered callback may raise the token ceiling.
                return self.extended_call(*args,**kwargs)
            finally:
                with self.lock_stats:
                    self.active-=1
                    self.busy+=time.monotonic()-started
    def __getattr__(self,key):return getattr(self.core,key)

def run_batch(inputs,*,client=None,run='local',pages=6,workers=2,api=100,browser_slots=8,window=100,extended_call=None,metrics=None):
    """Inputs are (directory, query_file) pairs. The caller owns budget, retries and client lifetime."""
    start=time.monotonic()
    slots=threading.BoundedSemaphore(browser_slots)
    if browser_slots<1:raise ValueError("invalid browser slots")
    if window<1 or pages<1 or not 1<=workers<=4 or not 1<=api<=100:raise ValueError('invalid limits')
    if not re.fullmatch('[a-zA-Z0-9_-]{1,64}',run):raise ValueError('invalid run name')
    run='coverage21-v24-pipeline26-v29-'+run
    items=enumerate(inputs)
    results={};failures={}
    intents={};intent_lock=threading.Lock()
    c=BoundedClient(client,api,extended_call) if client is not None else None
    def preflight(entry):
        directory,question=(Path(v).resolve() for v in entry)
        a=render(directory,question,slots)
        with intent_lock:
            if a not in intents:intents[a]=requests.submit(spec,c,run,[a])
            return (directory,question),a,intents[a]

    def browser(entry,a=None,receipt=None):
        directory,question=(Path(v).resolve() for v in entry)
        row=prepare(directory,question,workers,slots=slots,rendered=a)
        if a is not None and a!=row[0]:raise RuntimeError('render mismatch')
        return row,receipt

    def judge(row,receipt):
        a,data,scroll,volume,tip=row
        receipt.result()
        wrapped=HoverClient(c,a,tip)
        # Workers waiting for specialists never occupy the request pool.
        tasks={k:requests.submit(expert,wrapped,run,a,k) for k in RUBRIC}
        tasks['interaction'].result()
        # This read-only recheck depends solely on the interaction receipt.
        quality=requests.submit(confirm_hover,c,run,a,tip)
        for task in tasks.values():task.result()
        submit_followups(wrapped,requests,slots,run,a)
        before=initial_result(run,a,data,scroll,volume,adjust)
        decision=screen(c,run,[before])[0]
        final=apply_hover(decision,quality.result())
        path=G/run/('final29-'+a+'.json')
        save_once(path,final)
        return path
    # Bounded pool sizes avoid running Chromium for every page at once.
    with (lean_upload(client),ThreadPoolExecutor(api) as requests,
          ThreadPoolExecutor(api) as judges,ThreadPoolExecutor(pages) as browsers,
          ThreadPoolExecutor(min(2,browser_slots)) as renders):
        opening={};queued={};pending={};unique={};exhausted=False
        while True:
            # Never submit a whole campaign to the browser executor. Count each
            # input once until its final verdict (including retries) is available.
            open_count=len(opening)+len(queued)+sum(map(len,pending.values()))
            for _ in range(window-open_count):
                if exhausted:break
                item=next(items,None)
                if item is None:
                    exhausted=True
                    break
                i,entry=item
                if c is None:queued[browsers.submit(browser,entry)]=i
                else:opening[renders.submit(preflight,entry)]=i
            active=opening.keys() | queued.keys() | pending.keys()
            if not active:break
            done,_=wait(active,return_when=FIRST_COMPLETED)
            for job in done:
                if job in opening:
                    i=opening.pop(job)
                    try:queued[browsers.submit(browser,*job.result())]=i
                    except Exception as exc:failures[i]=type(exc).__name__+': '+str(exc)[:130]
                    continue
                if job in pending:
                    indices=pending.pop(job)
                    for i in indices:
                        try:results[i]=job.result()
                        except Exception as exc:failures[i]=type(exc).__name__+': '+str(exc)[:130]
                    continue
                i=queued.pop(job)
                try:
                    row,receipt=job.result()
                    if c is None:
                        results[i]=row[0]
                        continue
                    key=row[0]
                    if key not in unique:
                        j=judges.submit(judge,row,receipt)
                        unique[key]=j
                        pending[j]=[i]
                    elif unique[key] in pending:
                        pending[unique[key]].append(i)
                    else:
                        results[i]=unique[key].result()
                except Exception as exc:failures[i]=type(exc).__name__+': '+str(exc)[:130]
    if metrics is not None:
        elapsed=time.monotonic()-start
        metrics.update(seconds=elapsed,completed=len(results),errors=len(failures),
                       pages_per_minute=60*len(results)/max(elapsed,1e-6))
        if c is not None:
            metrics.update(client_peak=c.peak,client_avg=c.busy/elapsed,
                           client_utilization=c.busy/(api*elapsed),client_calls=c.calls,
                           semaphore_wait_seconds=c.wait)
    return results,failures
