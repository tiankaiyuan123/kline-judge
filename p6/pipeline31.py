"""Parallelize a guaranteed first follow-up. Never trust it until evidence matches."""
from concurrent.futures import ThreadPoolExecutor,wait
import time,json
from kline26 import G,read,save_once,digest,packet
from experts16 import RUBRIC,expert,validate
from agent16 import follow,plan
from overlap30 import fixed_request
from gate29 import HoverClient,confirm_hover,apply_hover
from verify30 import screen
from policy30 import evaluate
from kline28 import initial_result
from post28 import adjust
from draft31 import build

def same(p1,im1,p2,im2):
    def keyed(ims):return sorted((n,digest(p.read_bytes())) for n,p in ims)
    return p1==p2 and keyed(im1)==keyed(im2) and len(set(n for n,_ in im1))==len(im1)

def judge(client,pool,slots,run,row,ts):
    a,browser,scroll,volume,tip=row
    c=HoverClient(client,a,tip)
    ts['start_models']=time.time()
    # Start the most time-consuming role first.
    roles={r:pool.submit(expert,c,run,a,r) for r in ('interaction','visual','finance')}
    checks=[]; speculative=None
    with slots:
        fixed=fixed_request(run,a)
        if fixed:
            role,op=fixed
            prompt,imgs,info=build(run,a,role,op)
            check=lambda v:validate(v,role,{n for n,_ in imgs})
            speculative=pool.submit(c.call,run,'early-'+role+'-'+a,prompt,imgs,check)
            ts['early']=time.time()
    class Call:
        def call(self,run,task,text,images,validate):
            if speculative and task=='follow-'+fixed[0]+'-'+a and same(prompt,imgs,text,images):
                def commit():
                    try:value=speculative.result()
                    except (ValueError,TimeoutError):return c.call(run,task,text,images,validate)
                    validate(value)
                    name='early-'+fixed[0]+'-'+a
                    # The original request has its own signed receipt and task ID.
                    meta=packet(G/run,name)
                    data=read(G/run/(name+'.json'))
                    if data['signature']!=meta['request']:raise ValueError('bad receipt')
                    save_once(G/run/(task+'.json'),data)
                    ts['reused']=True
                checks.append(pool.submit(commit))
            else:checks.append(pool.submit(c.call,run,task,text,images,validate))
    def send(step):
        with slots:follow(Call(),run,a,*step)
    if fixed and fixed[0]!='interaction':
        roles[fixed[0]].result()
        send(fixed)
    roles['interaction'].result()
    hv=pool.submit(confirm_hover,client,run,a,tip)
    if fixed and fixed[0]=='interaction':send(fixed)
    for j in roles.values():j.result()
    ts['primary_done']=time.time()
    with slots:steps=plan(run,a)
    if fixed and steps[:1]!=[fixed]:raise RuntimeError('unstable route')
    for step in steps[int(bool(fixed)):]:send(step)
    for j in checks:j.result()
    ts['supplement_done']=time.time()
    raw=initial_result(run,a,browser,scroll,volume,adjust)
    ts['review_start']=time.time()
    reviewed=screen(client,run,raw)
    final=evaluate(apply_hover(reviewed,hv.result()))
    ts['done']=time.time()
    return final
