"""Replay previously unscored pages. No grades enter this module."""
from common import *
from prepare import old,text_replay,base_probe,screen,browser,combine,probe
import prepare,bounded,vision,adjust,partial,fcntl
gate=threading.Semaphore(17)
def setup():
    prepare.D=base_probe.D=D
    old.D=D;old.RESULTS=D/'probes'
    text_replay.D=D;text_replay.RESULTS=D/'probes-text'
    base_probe.pkg=lambda a:pkg(a,D)
    oc=browser.capture
    def capture(*args):
        with gate:return oc(*args)
    browser.capture=capture
    hook=k.judge
    def judge(job,prompt,packet,keys,live,rep=0):
        for n in [rep,5,6]:
            try:return hook('p5.'+job,prompt,packet,keys,live,n)
            except (ValueError,RuntimeError) as ex:
                if not re.search('format failure|incomplete response|attempts exhausted|transport',str(ex)):raise
        raise ValueError('three invalid responses')
    k.judge=judge
    image=vision.vision
    def image_retry(job,frames,live=False,rep=0):
        for n in (rep,2,3):
            try:return image('p5.'+job,frames,live,n)
            except RuntimeError as e:
                if not re.search('incomplete response|transport',str(e)):raise
        raise RuntimeError('image failure')
    vision.vision=image_retry
def collect(a):
    deadline=time.time()+1400
    while not (D/'originals'/a/'index.json').exists():
        if time.time()>deadline:raise FileNotFoundError(a)
        time.sleep(2)
    probe(a)
    return a
def extras(a):
    ws,name=pkg(a,D)
    for mode in ('motion','control'):
        out=D/mode/a
        if (out/'states.json').exists():continue
        if mode=='control':
            st=read(D/'motion'/a/'states.json')['states']['initial']
            if not any(x.get('svg') for x in st['geometry']) and 'echarts' not in (ws/name).read_text(errors='ignore').lower():
                write(out/'states.json',dict(states={},not_applicable=True));continue
        bounded.run(mode,ws,name,out)
    write(D/'signals'/(a+'.json'),partial.fields(D/'motion'/a,D/'control'/a,D/'control'/a))
def model(a):
    dest=D/'prior'/(a+'.json')
    if dest.exists():return
    clips=D/'clips'/a
    if not (clips/'states.json').exists():
        with gate:bounded.run('clips',*pkg(a,D),clips)
    base_probe.baseline(a,'--live' in sys.argv)
    packet=read(D/'base'/a/'ui.json')
    u=screen.grade('replay.'+a,packet,clips,'--live' in sys.argv)
    write(D/'ui'/dest.name,u)
    write(dest,dict(id=a,**combine.combine(read(D/'base'/a/'result.json'),u,False)))
def job(fn,a):
    try:
        (D/'locks').mkdir(exist_ok=True)
        with (D/'locks'/(fn.__name__+a)).open('a') as f:
            fcntl.flock(f.fileno(),fcntl.LOCK_EX)
            fn(a)
    except Exception as e:
        print('error',fn.__name__,a,type(e).__name__,str(e)[:95],flush=True)
        return False
    return True
def run():
    setup()
    seen={read(p).get('sha') for root in (N,C,A) for p in (root/'probes').glob('*/result.json')}
    seen.update(x['page_sha'] for x in read(C/'current.json').values())
    queries={norm(read(p)['query'])[:52] for root in (N,C,A) for p in (root/'originals').glob('*/index.json')}
    queries.update(norm(read(p)['user'][0])[:52] for p in (H/'reference/input').glob('*.json'))
    ids=read(D/'source-selection.json')
    futures=[];processed=set();approved=[]
    with ThreadPoolExecutor(8) as pool,ThreadPoolExecutor(10) as motion,ThreadPoolExecutor(60) as roll:
        while not (D/'end').exists():
            ready=[a for a in ids if a not in processed and (D/'originals'/a/'index.json').exists()]
            for a in pool.map(collect,ready):
                processed.add(a)
                rec=read(D/'probes'/a/'result.json')
                if rec['status']!='rendered':continue
                sha=rec['sha']; q=norm(read(D/'originals'/a/'index.json')['query'])[:52]
                if sha in seen or q in queries:continue
                seen.add(sha);queries.add(q);approved.append(a)
                futures.append(motion.submit(job,extras,a));futures.append(roll.submit(job,model,a))
            if ready:
                write(D/'ids.json',approved)
                print('admitted',len(approved),len(processed),flush=True)
            if len(processed)==len(ids) or len(approved)>=150 or '--once' in sys.argv:break
            time.sleep(3)
        print('failures',sum(not f.result() for f in futures),flush=True)
if __name__=='__main__':run()
