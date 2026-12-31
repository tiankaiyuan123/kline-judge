"""Candidate V34. Confirm the assigned specialist before spending tokens on its follow-up."""
import time
from agent16 import plan,follow
from agent34 import prepare_step,step
from experts16 import expert
from overlap30 import fixed_request
from gate29 import HoverClient,confirm_hover,apply_hover
from verify30 import screen
from policy30 import evaluate
from kline28 import initial_result
from post28 import adjust

def judge(client,pool,slots,run,row,ts):
    a,browser,scroll,volume,tip=row
    c=HoverClient(client,a,tip)
    ts['start_models']=time.time()
    roles={role:pool.submit(expert,c,run,a,role) for role in ('interaction','visual','finance')}
    with slots:fixed=fixed_request(run,a)
    pending=[]
    class Remote:
        def call(self,*args,**kwargs):
            pending.append(pool.submit(c.call,*args,**kwargs))
    def launch(pair,adaptive):
        role,action=pair
        with slots:
            if not adaptive:
                follow(Remote(),run,a,role,action)
                return
            prompt,imgs,audit=prepare_step(run,a,role,action)
        ts['adaptive_role']=role
        pending.append(pool.submit(step,c,slots,run,a,role,prompt,imgs,audit))
    if fixed:
        roles[fixed[0]].result()
        launch(fixed,True)
    roles['interaction'].result()
    hv=pool.submit(confirm_hover,client,run,a,tip)
    for job in roles.values():job.result()
    ts['primary_done']=time.time()
    with slots:steps=plan(run,a)
    if fixed and steps[:1]!=[fixed]:raise RuntimeError('unstable priority')
    for i,pair in enumerate(steps):
        if not (fixed and i==0):launch(pair,i==0)
    for job in pending:job.result()
    ts['supplement_done']=time.time()
    raw=initial_result(run,a,browser,scroll,volume,adjust)
    ts['review_start']=time.time()
    result=evaluate(apply_hover(screen(client,run,raw),hv.result()))
    ts['done']=time.time()
    return result
