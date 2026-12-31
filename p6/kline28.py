"""K-line production entry. Capture offline, score with automatic review on --live."""
import argparse
import os
import re
from pathlib import Path
from common import D,digest
from kline26 import G,prepare,offline,finish,save_once
from scroll27 import one,facts
from post27 import adjust

def run_specialists(c,run,a):
    from guard23 import before_dispatch
    from live16 import execute
    from agent16 import plan
    from experts16 import RUBRIC
    root=G/run
    before_dispatch(c,run)
    if not (root/('intent-'+a+'.json')).exists():execute(c,'spec '+run+' '+a+' 1')
    if not (root/('intent-'+a+'.json')).exists():raise RuntimeError('requirement analysis missing')
    execute(c,'judge '+run+' '+a+' 3')
    if any(not (root/(r+'-'+a+'.json')).is_file() for r in RUBRIC):raise RuntimeError('specialist missing')
    execute(c,'agent '+run+' '+a+' 1')
    if any(not (root/('follow-'+r+'-'+a+'.json')).exists() for r,_ in plan(run,a)):
        raise RuntimeError('follow-up missing')


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--directory',type=Path,required=True)
    cli.add_argument('--query-file',type=Path,required=True)
    cli.add_argument('--live',action='store_true')
    cli.add_argument('--run',default='local')
    args=cli.parse_args()
    if not re.fullmatch('[a-zA-Z0-9_-]{1,70}',args.run):cli.error('invalid run name')
    directory=args.directory.resolve(strict=True)
    question=args.query_file.resolve(strict=True)
    os.chdir(D)
    os.umask(0o077)
    a=prepare(directory,question)
    data=offline(a)
    save_once(G/'browser26'/(a+'.json'),data)
    one(a)
    scroll=facts(a)
    dest=G/'browser27'/(a+'.json')
    save_once(dest,dict(browser=data,scroll=scroll))
    print('Local evidence',dest,flush=True)
    from probe28 import run as probe_volume
    from post28 import adjust as adjust28
    receipt=probe_volume(a)
    print('V28 browser evidence in goal28/pages/'+a)
    if not args.live:return
    run='coverage21-v24-pipeline26-'+args.run
    from neon16 import Client
    from auto28 import screen
    client=Client()
    try:
        run_specialists(client,run,a)
        enhanced=initial_result(run,a,data,scroll,receipt,adjust28)
        result=screen(client,run,[enhanced])[0]
        path=G/run/('final28-'+a+'.json')
        save_once(path,result)
        print('Final verdict',result['decision'],path)
    finally:
        client.c.close()


def initial_result(run,a,data,scroll,receipt,adjust28):
    old=finish(run,a,data)
    orig=G/run/('result26-'+a+'.json')
    save_once(orig,old)
    updated=adjust(old,scroll)
    updated['revision27']=dict(parent=digest(orig.read_bytes()),localCheckOnly=True,
        changed=[k for k,v in updated['items'].items() if v['label']!=old['items'][k]['label']])
    output=G/run/('result27-'+a+'.json')
    save_once(output,updated)
    enhanced=adjust28(updated,receipt)
    enhanced['revision28']=dict(parent=digest(output.read_bytes()),localCheckOnly=True)
    final=G/run/('result28-'+a+'.json')
    save_once(final,enhanced)
    print('V28 initial',final)
    return enhanced

if __name__=='__main__':main()
