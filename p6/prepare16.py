from common import *
import dispatch,measure6,subprocess,functools,batch10,batch13,batch15,select16
G=D/'goal16'
def extra(script,folder,a):
    if not (D/folder/a/"states.json").exists():subprocess.run([sys.executable,"-B",str(D/(script+".py")),a],timeout=52,check=True)
def work(a):
    for fn in (batch13.replay,batch15.replay,dispatch.extras,measure6.collect,functools.partial(extra,"expand6","wide"),functools.partial(extra,"period","period"),batch10.replay):
        try:fn(a)
        except Exception as e: print('failed',a,fn.__module__,type(e).__name__,str(e)[:100],flush=True)
    print('done',a,flush=True)
if __name__=='__main__':
    dispatch.setup()
    done=set()
    with ThreadPoolExecutor(9) as pool:
        for _ in range(90):
            valid=read(G/(sys.argv[1]+'.json')) if len(sys.argv)>1 else select16.select()
            for a in valid:
                if a not in done:pool.submit(work,a);done.add(a)
            if len(sys.argv)>1 or (G/'eligible.json').exists():break
            time.sleep(15)
