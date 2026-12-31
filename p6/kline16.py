"""Single chart entry point. Execute from p6. Live calls require an interactive key."""
from common import *
from neon16 import G
from results16 import assemble
import argparse,hashlib,subprocess
def stage(directory,question):
    root=Path(directory).resolve(strict=True)
    if not root.is_dir() or not question.strip():raise ValueError('expected a chart directory and question')
    files={};total=0
    for p in sorted(root.rglob('*')):
        if p.is_symlink():raise ValueError('symlinks are not supported')
        rel=p.relative_to(root)
        if any(v.startswith('.') for v in rel.parts) or p.suffix.lower() not in {'.html','.json','.js','.mjs','.css','.svg','.jpg','.png','.webp','.woff2'} or not p.is_file():continue
        total+=p.stat().st_size
        if total>64000000 or len(files)>=300:raise ValueError('artifact too large')
        files[str(rel)]=digest(p.read_bytes())
    if sum(p.lower().endswith('.html') for p in files)!=1:raise ValueError('supply one HTML and its dependencies')
    a='local-'+hashlib.sha256(json.dumps([question,files],sort_keys=True).encode()).hexdigest()[:24]
    target=D/'originals'/a
    for rel,sha in files.items():
        p=target/'files'/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        if not p.exists():p.write_bytes((root/rel).read_bytes())
        if digest(p.read_bytes())!=sha:raise ValueError('input changed')
    write(target/'index.json',dict(id=a,query=question,files=files))
    write(G/(a+'.json'),[a])
    return a
def run():
    os.umask(0o077)
    cli=argparse.ArgumentParser()
    cli.add_argument('--directory',required=True)
    cli.add_argument('--query-file',required=True)
    cli.add_argument('--live',action='store_true')
    cli.add_argument('--run',default='coverage21-local')
    args=cli.parse_args()
    if not re.fullmatch('[A-Za-z0-9_-]+',args.run):cli.error('invalid run name')
    os.chdir(D)
    a=stage(args.directory,Path(args.query_file).read_text())
    print('Case',a,flush=True)
    def execute(script,*params,timeout=250):
        subprocess.run([sys.executable,'-B',script,*params],timeout=timeout,check=True)
    execute('select16.py',a,timeout=75)
    status=read(D/'probes'/a/'result.json')['status']
    if status!='rendered':raise ValueError('no chart rendered: '+status)
    execute('prepare16.py',a,timeout=580)
    execute('check16.py',a)
    if not read(G/('ready-'+a+'.json'))[a]['complete']:raise RuntimeError('incomplete browser test')
    execute('sweep16.py',a)
    execute('hover16.py',a)
    execute('switch16.py',a)
    execute('walk21.py','--one',a,timeout=150)
    execute('instruments24.py',a)
    execute('pane24.py',a)
    execute('ink23.py',a)
    execute('boundary23.py',a)
    execute('labels22.py',a)
    execute('drag22.py',a)
    execute('native17.py',a)
    execute('probe17.py',a)
    if args.run.startswith('agent18'):
        execute('probe18.py','--one',a,'tour','50','50')
    from packet21 import dry_manifest
    dry_manifest(a)
    if not args.live:
        print('Browser replay only. No API calls.')
        return
    from live16 import execute as issue
    from neon16 import Client
    c=Client()
    try:
        if args.run.startswith('agent18'):
            issue(c,' '.join(['agent',args.run,a,'1']))
            dest=G/args.run/('result-'+a+'.json')
            if not dest.exists():raise RuntimeError('agent assessment incomplete')
            print(dest)
            return
        for step in ('spec','judge','agent'):
            issue(c,' '.join([step,args.run,a,'3']))
        from agent16 import plan
        for role,_ in plan(args.run,a):
            if not (G/args.run/('follow-'+role+'-'+a+'.json')).exists():
                raise RuntimeError('follow-up verdict missing')
        record=assemble(args.run,a)
        dest=G/args.run/('result-'+a+'.json')
        write(dest,record)
        print(dest)
    finally:c.c.close()
if __name__=='__main__':run()
