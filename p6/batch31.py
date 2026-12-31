"""Streaming K-line judge. The caller supplies an already metered Gemini client.
Use a fresh run name and preserve per-call receipts in G / run. No credentials,
reference labels or experimental rosters are read by this entry point.
"""
import re,time,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from batch29 import BoundedClient
from wire29 import lean_upload
from fast29 import render
from kline26 import G,save_once
from browser31 import prepare
from pipeline31 import judge
from frame31 import references
from intent16 import spec
STYLE='\n本次做快速严格验收。遵循以上全部判据和字段。每项定位一个最清楚的证据后即结束该项，不逐根逐日枚举、不抄录整表或长串数字。每个 reason 用一句短句写清位置和证据，最多 55 字。无需描述核查过程。仅证据不足时请求一次必要操作。'

class ScopedClient:
    """Apply the reference fix at both effort levels. The backend handles retries."""
    def __init__(self,client):self.client=client
    def call(self,run,task,prompt,images=(),validate=None):
        prompt=references(prompt,task,images)
        if not task.startswith('spec-'):prompt+=STYLE
        if run.startswith(('coverage21-v24-pipeline26-impact38-', 'coverage21-v24-pipeline26-hover39-', 'coverage21-v24-pipeline26-probe40-')) and re.match(
                r'(?:(?:follow|inspect)-)?(?:interaction|visual|finance)-', task):
            from severity38 import SPECIALIST
            prompt += SPECIALIST
        return self.client.call(run,task,prompt,images,validate)

def stream(entries,*,client,run,pages=4,browser_slots=21,api=100,window=24,workers=7,adaptive=False,on_demand=False,recall_guard=False,impact38=False,hover39=False,probe40=False,components=None):
    """Yield (input index, result path, latency record, error) in completion order.
    Set on_demand=True for the V36 evidence gate and common chart probes.
    Use workers=3 for lower peak browser memory. This is a concurrency limit,
    not a hard memory cap. The default retains the seven-way schedule.
    Each input is a (chart directory, UTF-8 query file) pair. Budget and model
    effort are explicit client choices. Failures have no pass/fail verdict.
    """
    if not 1<=workers<=7:raise ValueError("expected 1-7 probe workers per page")
    if not (1<=api<=100 and 1<=pages<=window and browser_slots>=1):raise ValueError('invalid scheduling limits')
    if not re.fullmatch('[A-Za-z0-9_-]{1,64}',run):raise ValueError('invalid run id')
    if probe40:
        hover39 = True
    if hover39:
        impact38 = recall_guard = on_demand = True
    if impact38 and not recall_guard:
        raise ValueError('impact38 needs recall_guard')
    if recall_guard and not on_demand:
        raise ValueError('recall_guard needs on_demand')
    if adaptive and on_demand:
        raise ValueError('select at most one agent mode')
    if on_demand:
        from pipeline36 import judge as score_case
    elif adaptive:
        from guard34 import judge as score_case
    else:
        score_case=judge
    version='probe40' if probe40 else 'hover39' if hover39 else 'impact38' if impact38 else 'recall37' if recall_guard else 'demand36' if on_demand else 'adaptive341' if adaptive else 'speed31'
    run='coverage21-v24-pipeline26-'+version+'-'+run
    root=G/run
    root.mkdir(mode=0o700,exist_ok=False)
    slots=threading.BoundedSemaphore(browser_slots)
    work=enumerate(entries)
    bounded=BoundedClient(client,api)
    c=ScopedClient(bounded)
    def acquire(entry):
        times={'start':time.time()}
        a=render(*map(Path,entry),slots)
        times['rendered']=time.time()
        return a,times
    def collect(a,ts):
        req=network.submit(spec,c,run,[a]) if client is not None else None
        trace={}
        if on_demand:
            from common36 import collect_common,protect,drag_trace
            row=prepare(a,slots,trace,workers=workers,common_probe=lambda case:collect_common(case,root))
            row[1]["common36"].update(protected=sorted(protect(a)),dragTrace=drag_trace(a))
        else:
            row=prepare(a,slots,trace,workers=workers)
        if impact38:
            from state38 import collect as check_reset
            from probe28 import package
            if hover39:
                from hover39 import collect as check_hover
                with slots:
                    start = time.monotonic()
                    hover = check_hover(*package(a),root/'hover39'/a)
                    ts['hover39_seconds'] = round(time.monotonic()-start,3)
                save_once(root/'state39'/(a+'.json'),hover)
                ts['hover39'] = a+'.json'
                ts['hover39_status'] = hover['status']
                row[1]['hover39'] = hover
                if probe40:
                    from probe40 import collect as inspect_page
                    with slots:
                        evidence40 = inspect_page(*package(a), root/'probe40'/a, hover['status'],
                                                  switches=components)
                    save_once(root/'state40'/(a+'.json'),evidence40)
                    ts['probe40'] = a+'.json'
                    ts['probe40_seconds'] = evidence40['seconds']
                    row[1]['probe40'] = evidence40
                    row[1]['rank41'] = (components or {}).get('rank', True)
            with slots:
                start = time.monotonic()
                if components and not components['reset']:
                    evidence = dict(status='disabled',verified=False)
                elif hover39 and hover['status'] == 'hover_canvas_growth':
                    # Drag and wheel sequences could multiply the backing store on each move.
                    evidence = dict(status='skipped_runaway_canvas', verified=False)
                else:
                    evidence = check_reset(*package(a),root/'reset38'/a)
                ts['reset_seconds'] = round(time.monotonic()-start,3)
            save_once(root/'state38'/(a+'.json'),evidence)
            ts['state38'] = a+'.json'
            ts['reset_status'] = evidence['status']
            row[1]['reset38'] = evidence
        ts['browser_end']=time.time()
        save_once(root/'measurements'/(a+'.json'),trace)
        return row,req
    def score(data,ts):
        row,req=data
        if req is None:return None
        req.result()
        output=score_case(c,network,slots,run,row,ts)
        if recall_guard:
            from recall37 import after_review
            output=after_review(output,row[4],root,slots,ts)
        if impact38:
            from severity38 import complete
            output = complete(output,row[1]['reset38'],row[1].get('hover39'))
            if probe40:
                output['checks']['probe40'] = row[1]['probe40']
            ts['done'] = time.time()
        elif output['keep']!=min(x['label'] for x in output['items'].values()):raise ValueError('inconsistent scores')
        path=root/('final-'+row[0]+'.json')
        save_once(path,output)
        save_once(root/'timing'/(row[0]+'.json'),ts)
        return path
    with (lean_upload(client),ThreadPoolExecutor(api) as network,
          ThreadPoolExecutor(min(2,pages)) as renders,ThreadPoolExecutor(pages) as probes,
          ThreadPoolExecutor(min(window,api)) as cases):
        running={};watchers={};finished={};exhausted=False
        while True:
            while len(running)+sum(len(v)-1 for v in watchers.values())<window and not exhausted:
                pair=next(work,None)
                if pair is None:exhausted=True;break
                i,entry=pair
                running[renders.submit(acquire,entry)]=(i,'render',None,{})
            if not running:return
            for job in wait(running,return_when=FIRST_COMPLETED).done:
                i,stage,a,ts=running.pop(job)
                try:
                    data=job.result()
                    if stage=='render':
                        a,ts=data
                        if a in finished:
                            yield (i,*finished[a])
                        elif a in watchers:watchers[a].append(i)
                        else:
                            watchers[a]=[i]
                            running[probes.submit(collect,a,ts)]=(i,'probe',a,ts)
                        continue
                    if stage=='probe':
                        running[cases.submit(score,data,ts)]=(i,'score',a,ts)
                        continue
                    result=data,ts,None
                except Exception as exc:
                    result=None,ts,type(exc).__name__+' '+str(exc)[:128]
                if a is None:
                    yield (i,*result)
                    continue
                finished[a]=result
                for idx in watchers.pop(a):yield (idx,*result)
