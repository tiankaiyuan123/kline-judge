"""V29 candidate. Bounded independent browser jobs, no changes to V28 evidence budgets."""
from pathlib import Path
from contextlib import nullcontext
import json,os,subprocess,sys,time,shutil,fcntl
from concurrent.futures import ThreadPoolExecutor
from common import D,read,digest
from kline26 import G,save_once,offline
from kline16 import stage
import hover29
from scroll27 import facts
from probe28 import run as probe_volume

def stage29(directory,q,*,cache_tag=""):
    if directory.is_file():
        if directory.suffix.lower()!='.html' or directory.is_symlink():
            raise ValueError('expected a verified main HTML or a chart folder')
        # Do not include unrelated tasks stored in sibling folders.
        directory=directory.parent
    staged=stage(directory,q)
    src=D/'originals'/staged
    # Distinct cache namespace so benchmarking cannot reuse V28 screenshots.
    vid=digest(b''.join((D/n).read_bytes() for n in ('fast29.py','hover29.py','target26.py','probe28.py')))
    a='local-'+digest((vid+staged+cache_tag).encode())[:24]
    dst=D/'originals'/a
    meta=read(src/'index.json')
    for rel,h in meta['files'].items():
        p=dst/'files'/rel
        p.parent.mkdir(exist_ok=True,parents=True)
        if not p.exists():shutil.copyfile(src/'files'/rel,p)
        if digest(p.read_bytes())!=h:raise ValueError('input changed')
    save_once(dst/'index.json',dict(meta,id=a))
    save_once(G/(a+'.json'),[a])
    return a

def render(directory,question,slots):
    """Only the initial render. The API can parse the query before the full probe starts."""
    a=stage29(directory,question.read_text(encoding='utf8'))
    with (D/'originals'/a/'stage.lock').open('a') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX)
        with slots:
            subprocess.run([sys.executable,'-B','select16.py',a],check=True,timeout=250)
        if read(D/'probes'/a/'result.json')['status']!='rendered':
            raise ValueError('no rendered chart')
    return a

def prepare(directory,question,workers=2,on_rendered=None,slots=None,rendered=None):
    start=time.monotonic()
    a=rendered or stage29(directory,question.read_text(encoding='utf8'))
    print('Case',a,flush=True)
    def local(fn,*args):
        with slots if slots is not None else nullcontext():
            return fn(*args)
    def job(module,*args):
        t=time.monotonic()
        with slots if slots is not None else nullcontext():
            subprocess.run([sys.executable,'-B',module+'.py',*args,a],check=True,
                           timeout=580 if module=='prepare16' else 250)
        print(module,round(time.monotonic()-t,2),flush=True)
    def baseline():
        job('prepare16')
        job('check16')
        if not read(G/('ready-'+a+'.json'))[a]['complete']:
            raise RuntimeError('incomplete browser test')
        job('sweep16')
    def movement():
        job('walk21','--one')
        job('pane24')
    with (D/'originals'/a/'stage.lock').open('a') as fd:
        fcntl.flock(fd,fcntl.LOCK_EX)
        if rendered is None:job('select16')
        if read(D/'probes'/a/'result.json')['status']!='rendered':raise ValueError('no rendered chart')
        if on_rendered is not None:on_rendered(a)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            tasks=[pool.submit(baseline),pool.submit(movement)]
            for mod in ('probe17','drag22','instruments24','labels22','native17','ink23','hover16','switch16','boundary23'):
                tasks.append(pool.submit(job,mod))
            tasks.append(pool.submit(job,'target26','--one'))
            tasks.append(pool.submit(job,'scroll27','--one'))
            volume=pool.submit(local,probe_volume,a)
            tips=pool.submit(local,hover29.collect,a)
            for item in tasks:item.result()
            receipt=volume.result()
            hover=tips.result()
        from packet21 import dry_manifest
        dry_manifest(a)
        data=offline(a)
        scroll=facts(a)
        save_once(G/'browser26'/(a+'.json'),data)
        save_once(G/'browser27'/(a+'.json'),dict(browser=data,scroll=scroll))
        print('Offline seconds',round(time.monotonic()-start,2),flush=True)
        return a,data,scroll,receipt,hover

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--directory',required=True,type=Path)
    p.add_argument('--query-file',required=True,type=Path)
    p.add_argument('--workers',default=2,type=int,choices=[1,2,3,4])
    opt=p.parse_args()
    os.umask(0o077)
    prepare(opt.directory,opt.query_file,opt.workers)

