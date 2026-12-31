"""Single entry point for local browser capture and optional metered K-line assessment."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from common import D, digest, read, write
from neon16 import G
from results16 import assemble, groups, hierarchy, keys
from evidence25 import apply, collect
from edge26 import observations


def save_once(path, value):
    value=json.loads(json.dumps(value,allow_nan=False))
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if read(path)!=value:raise FileExistsError(f'changed result at {path}')
        return
    tmp=path.with_suffix('.'+str(os.getpid())+'.tmp')
    write(tmp,value)
    try:
        os.link(tmp,path)
    except FileExistsError:
        if read(path)!=value:raise
    finally:tmp.unlink()


def prepare(directory,question):
    # Reuse exactly the same baseline capture and material isolation as the frozen version.
    from kline16 import stage
    a=stage(directory,question.read_text(encoding='utf-8'))
    subprocess.run([sys.executable,'-B','kline16.py','--directory',str(directory),
                    '--query-file',str(question)],check=True,timeout=1500)
    subprocess.run([sys.executable,'-B','target26.py','--one',a],check=True,timeout=100)
    return a


def offline(a):
    from packet21 import evidence_root
    obs=observations(a)
    if obs is None:raise FileNotFoundError('date replay missing')
    verified=collect(a)
    review=[]
    if obs['reselected']:review.append('multiple_charts_target_changed')
    if any(f['gap']<=0 for f in obs['frames']):review.append('left_tick_at_boundary')
    extra=verified['series'].get('date')
    if extra and extra['outside']>0:review.append('slider_text_at_boundary')
    images={v['image'] for v in obs['frames']}
    images.update(v['frame'] for v in verified['series'].values())
    hover=verified['hover']
    if hover:images.update(hover['path']+'/'+v['frame']+'.jpg' for v in hover['repeat'])
    images.update(str(p.relative_to(D)) for p in (D/'target26'/a).glob('*.jpg'))
    checks={p:digest((D/p).read_bytes()) for p in sorted(images)}
    return dict(id=a,stage='browser_only',measurements25=verified,dateTrace=obs,reviewSignals=review,
                additionalImages=checks,packets=str((evidence_root(a)/'packets.json').relative_to(D)))


def packet(root,task):
    response=read(root/(task+'.json'))
    if not response.get('ok'):raise ValueError('incomplete '+task)
    sig=response['signature']
    meta=read(root/'inputs'/(sig+'.json'))
    h=hashlib.sha256(meta['prompt'].encode())
    for f in meta['frames']:
        path=(D/f['path']).resolve()
        if not path.is_relative_to(D):raise ValueError('frame outside data root')
        data=path.read_bytes()
        if digest(data)!=f['sha']:raise ValueError('changed frame')
        h.update(f['name'].encode());h.update(data)
    if h.hexdigest()!=sig:raise ValueError('changed request')
    return dict(request=sig,model=meta['model'],effort=meta['effort'],maxTokens=meta['max_tokens'],
                images=meta['frames'],response=str((root/(task+'.json')).relative_to(D)))


def finish(run,a,probe):
    from agent16 import plan
    from experts16 import RUBRIC
    from post24 import apply as supplement
    if a!=probe['id']:raise ValueError('different browser input')
    root=G/run
    needed=[r+'-'+a for r in RUBRIC]+['follow-'+r+'-'+a for r,_ in plan(run,a)]
    requests={task:packet(root,task) for task in needed}
    raw=assemble(run,a)
    if 'lower_panel' not in raw['checks']:raw=supplement(raw)
    result=apply(raw,probe['measurements25'])
    if list(result['items'])!=list(keys) or len(keys)!=8:raise ValueError('incomplete items')
    for key,v in result['items'].items():
        expert=v['expert']
        src=requests[Path(expert['source']).stem]
        if expert['frame'] not in [f['name'] for f in src['images']]:raise ValueError('frame unavailable')
        if v['label']!=int(not v['findings']):raise ValueError('inconsistent verdict')
    for g in groups:
        if result['groups'][g]!=min(result['items'][k]['label'] for k in hierarchy[g]):
            raise ValueError('inconsistent primary score')
    if a.startswith('local-'):
        task='spec-'+hashlib.sha256(a.encode()).hexdigest()[:12]
        requests[task]=packet(root,task)
        output=read(root/(task+'.json'))['value']['requirements']
        if len(output)!=1 or output[0]['index']!=0 or any(output[0][k]!=v for k,v in result['requirements'].items()):
            raise ValueError('requirement receipt mismatch')
    result['checks']['dateTrace']=probe['dateTrace']
    result['evidence26']=dict(actualJudgeInputs=requests,localImages=probe['additionalImages'],
                              reviewSignals=probe['reviewSignals'],dateTraceAffectsScore=False)
    return result


def judge(run,a):
    from guard23 import before_dispatch
    from neon16 import Client
    from live16 import execute
    from agent16 import plan
    from experts16 import RUBRIC
    c=Client()
    try:
        root=G/run
        before_dispatch(c,run)
        if not (root/('intent-'+a+'.json')).exists():execute(c,'spec '+run+' '+a+' 1')
        if not (root/('intent-'+a+'.json')).exists():raise RuntimeError('requirement analysis missing')
        execute(c,'judge '+run+' '+a+' 3')
        if any(not (root/(r+'-'+a+'.json')).is_file() for r in RUBRIC):raise RuntimeError('specialist missing')
        execute(c,'agent '+run+' '+a+' 1')
        if any(not (root/('follow-'+r+'-'+a+'.json')).exists() for r,_ in plan(run,a)):
            raise RuntimeError('follow-up missing')
    finally:c.c.close()


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--directory',type=Path,required=True)
    cli.add_argument('--query-file',type=Path,required=True)
    cli.add_argument('--live',action='store_true')
    cli.add_argument('--run',default='local')
    args=cli.parse_args()
    if not re.fullmatch('[a-zA-Z0-9_-]{1,70}',args.run):cli.error('invalid run name')
    directory=args.directory.resolve(strict=True);question=args.query_file.resolve(strict=True)
    os.chdir(D);os.umask(0o077)
    a=prepare(directory,question)
    data=offline(a)
    out=G/'browser26'/(a+'.json')
    save_once(out,data)
    print('Local evidence',out,flush=True)
    if not args.live:return
    run='coverage21-v24-pipeline26-'+args.run
    judge(run,a)
    report=finish(run,a,data)
    path=G/run/('result26-'+a+'.json')
    save_once(path,report)
    print('Final verdict',path)


if __name__=='__main__':main()
