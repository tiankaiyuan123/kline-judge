"""Controlled operator entry. A single exclusive budget lock covers the session."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from neon16 import Client,G,read
from intent16 import spec
import re,sys,os,importlib
os.umask(0o077)
def execute(c,command):
    action,run,roster,workers=command.split()
    if not all(re.fullmatch(r'[a-zA-Z0-9_-]+',x) for x in (run,roster)):raise ValueError('name')
    ids=read(G/(roster+'.json'))
    if not ids or not all(re.fullmatch('[a-zA-Z0-9_-]+',x) for x in ids):raise ValueError('roster')
    if run.startswith('coverage21') and action=='judge':
        from walk21 import one,ROOT
        with ThreadPoolExecutor(6) as pool:list(pool.map(one,ids))
        if any(not (ROOT/a/'receipt.json').exists() for a in ids):
            raise RuntimeError('incomplete browser coverage, check before judging')
    jobs=[]
    if action=='spec':
        jobs=[(spec,(c,run,ids[i:i+6])) for i in range(0,len(ids),6)]
    elif action in ('judge','rerun','agent'):
        import experts16
        importlib.reload(experts16)
        jobs=experts16.jobs(c,run,ids,action)
    else:raise ValueError('action')
    if len(jobs)>150:raise ValueError('split batch')
    print('jobs',len(jobs),flush=True)
    with ThreadPoolExecutor(min(48,int(workers))) as pool:
        futures=[pool.submit(fn,*args) for fn,args in jobs]
        for f in as_completed(futures):
            try:f.result()
            except Exception as e:print('job failed',type(e).__name__,str(e)[:90] if isinstance(e,(RuntimeError,ValueError,FileNotFoundError)) else '',flush=True)
    c.reconcile()
if __name__=='__main__':
    c=Client()
    try:
        commands=sys.argv[1:]
        while True:
            cmd=commands.pop(0) if commands else input('action run roster workers / stop: ')
            if cmd=='stop':break
            execute(c,cmd)
    finally:c.c.close()
