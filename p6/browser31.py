"""Schedule V30 probes by actual prerequisites. All browser openings share one semaphore."""
import fcntl,subprocess,sys,time,threading
from concurrent.futures import ThreadPoolExecutor,wait
import batch10,batch13,batch15,dispatch,measure6,hover29
from fast29 import probe_volume,offline,facts,D,read,save_once,G
from prepare16 import extra
from packet21 import dry_manifest
def prepare(a,slots,trace,workers=7,common_probe=None):
    def run(name,func,*args):
        t=time.time()
        with slots:
            s=time.time()
            try:return func(*args)
            finally:trace[name]=[t,s,time.time()]
    def job(module,*args):
        return run(module,launch,module,*args)
    def launch(module,*args):
        subprocess.run([sys.executable,'-B',module+'.py',*args,a],check=True,timeout=250)
    def motion():
        run('motion',dispatch.extras,a)
        run('metrics',measure6.collect,a)
    def walk():
        job('walk21','--one')
        job('pane24')
    def pre():
        run('check13',batch13.replay,a)
        job('sweep16')
    def after_motion():
        m.result()
        run('expand',extra,'expand6','wide',a)
    def period():
        m.result()
        run('period',extra,'period','period',a)
    def validate():
        for x in required:x.result()
        job('check16')
        if not read(G/('ready-'+a+'.json'))[a]['complete']:raise RuntimeError('incomplete browser test')
    with (D/'originals'/a/'stage.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if read(D/'probes'/a/'result.json')['status']!='rendered':raise ValueError('invalid chart')
        with ThreadPoolExecutor(workers) as pool:
            m=pool.submit(motion)
            base=[m,pool.submit(run,'repeat',batch10.replay,a),pool.submit(pre),pool.submit(run,'check15',batch15.replay,a)]
            extra_job=pool.submit(run,'common36',common_probe,a) if common_probe else None
            other=[pool.submit(walk),pool.submit(job,'probe17'),pool.submit(job,'drag22')]
            base.extend([pool.submit(after_motion),pool.submit(period)])
            required=tuple(base)
            jobs=base+other+[pool.submit(validate)]
            jobs.extend(pool.submit(job,mod) for mod in ('instruments24','labels22','native17','ink23','hover16','switch16','boundary23'))
            jobs.extend(pool.submit(job,mod,'--one') for mod in ('target26','scroll27'))
            volume=pool.submit(run,'volume',probe_volume,a)
            hover=pool.submit(run,'hover',hover29.collect,a)
            for x in jobs:x.result()
            vol=volume.result()
            tip=hover.result()
        dry_manifest(a)
        data=offline(a);scroll=facts(a)
        save_once(G/'browser26'/(a+'.json'),data)
        save_once(G/'browser27'/(a+'.json'),dict(browser=data,scroll=scroll))
        if extra_job is not None:
            data=dict(data,common36=extra_job.result())
        return a,data,scroll,vol,tip
