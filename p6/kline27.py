"""The V26 single-page run plus a separate, reproducible scroll & overlay review."""
import argparse
import os
import re
from pathlib import Path
from common import D,digest
from kline26 import G,prepare,offline,judge,finish,save_once
from scroll27 import one,facts
from post27 import adjust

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
    if not args.live:return
    run='coverage21-v24-pipeline26-'+args.run
    judge(run,a)
    old=finish(run,a,data)
    orig=G/run/('result26-'+a+'.json')
    save_once(orig,old)
    updated=adjust(old,scroll)
    updated['revision27']=dict(parent=digest(orig.read_bytes()),localCheckOnly=True,
        changed=[k for k,v in updated['items'].items() if v['label']!=old['items'][k]['label']])
    output=G/run/('result27-'+a+'.json')
    save_once(output,updated)
    print('V26 verdict',orig)
    print('V27 verdict',output)

if __name__=='__main__':main()
