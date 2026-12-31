"""Optional scheduling for V30. The first measurement-driven check needs only its own specialist."""
from agent16 import plan,follow
from experts16 import RUBRIC,expert
from gate29 import HoverClient,confirm_hover,apply_hover
from verify30 import screen
from policy30 import evaluate
from kline28 import initial_result
from post28 import adjust
from kline26 import save_once,G
from packet21 import enabled,request_recheck
from review16 import needs,candidates
from drag22 import evidence

def fixed_request(run,a):
    if not enabled(run,a):return None
    request=needs(a,candidates(a))
    if request and request[1]=='window_switch':return request
    if evidence(a)[0]:return 'interaction','fresh_drag'
    return request or request_recheck(a)

def judge(client,requests,slots,run,row):
    """Call after intent is ready from a case worker, never from the API pool.
    Client provides all billing and concurrency guards, including retries.
    Cache keys and final records use a separate run name supplied by the caller.
    """
    a,browser,scroll,volume,tip=row
    wrapped=HoverClient(client,a,tip)
    jobs={k:requests.submit(expert,wrapped,run,a,k) for k in RUBRIC}
    checks=[]
    class Remote:
        def call(self,*args,**kwargs):
            checks.append(requests.submit(wrapped.call,*args,**kwargs))
    def send(step):
        with slots:follow(Remote(),run,a,*step)
    with slots:first=fixed_request(run,a)
    if first and first[0]!='interaction':
        jobs[first[0]].result()
        send(first)
    jobs['interaction'].result()
    hover=requests.submit(confirm_hover,client,run,a,tip)
    if first and first[0]=='interaction':send(first)
    for j in jobs.values():j.result()
    with slots:steps=plan(run,a)
    if first and steps[:1]!=[first]:raise RuntimeError('inconsistent first operation')
    for step in steps[int(bool(first)):]:send(step)
    for x in checks:x.result()
    raw=initial_result(run,a,browser,scroll,volume,adjust)
    reviewed=screen(client,run,raw)
    final=evaluate(apply_hover(reviewed,hover.result()))
    path=G/run/('final30-'+a+'.json')
    save_once(path,final)
    return path
