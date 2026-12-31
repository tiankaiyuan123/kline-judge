"""Isolated comparison with last candidate on unseen, source-stratified original HTML."""
from pathlib import Path
import sys,threading
D=Path(__file__).resolve().parent
H=D.parent; N=H/'next'; C=H/'calibration'
sys.path.insert(0,str(N))
from replay import read,write,batch,digest,old,text_replay
from api import money,STORE
from partition import norm
import base_probe,screen,combine,svg_retry,browser,api
def probe(a):
    if not (D/'originals'/a/'index.json').exists():return
    old.probe(a)
    if read(D/'probes'/a/'result.json')['status']=='rendered':text_replay.probe(a)
def eligible():
    seen={read(p).get('sha') for root in (N,C) for p in (root/'probes').glob('*/result.json')}
    seen.update(x['page_sha'] for x in read(C/'current.json').values())
    queries={norm(read(p)['query'])[:52] for root in (N,C) for p in (root/'originals').glob('*/index.json')}
    queries.update(norm(read(p)['user'][0])[:52] for p in (H/'reference/input').glob('*.json'))
    for a in read(D/'source-selection.json')+(read(D/'extra/source-selection.json') if (D/'extra/source-selection.json').exists() else []):
        rp=D/'probes'/a/'result.json'
        if not rp.exists() or read(rp)['status']!='rendered':continue
        sha=read(rp)['sha']; q=norm(read(D/'originals'/a/'index.json')['query'])[:52]
        if sha in seen or q in queries:continue
        seen.add(sha);queries.add(q)
        yield a
def pkg(a):
    j=read(D/'probes'/a/'result.json')
    ws=D/'originals'/a/'files'
    if digest((ws/j['file']).read_bytes())!=j['sha']:raise ValueError('hash mismatch')
    return ws,j['file']
gate=threading.Semaphore(12)
def one(a,live):
    dst=D/'prior'/(a+'.json')
    if dst.exists():return
    path=D/'clips'/a
    if not (path/'states.json').exists():
        with gate:svg_retry.capture(*pkg(a),path)
    base_probe.baseline(a,live)
    pkt=read(D/'base'/a/'ui.json')
    res=screen.grade('align.prev.'+a,pkt,path,live)
    write(D/'ui'/dst.name,res)
    final=combine.combine(read(D/'base'/a/'result.json'),res,False)
    write(dst,dict(id=a,**final))
def run():
    old.D=D;old.RESULTS=D/'probes'
    text_replay.D=D;text_replay.RESULTS=D/'probes-text'
    base_probe.D=D;base_probe.pkg=pkg
    original=browser.capture
    def gated(*args):
        with gate:original(*args)
    browser.capture=gated
    if 'probe' in sys.argv:
        batch(probe,read(D/'source-selection.json'),9)
        chosen=[a for a in eligible() if a in read(D/'source-selection.json')]
        if (D/'ids.json').exists():assert chosen==read(D/'ids.json')
        else:write(D/'ids.json',chosen)
    if 'prior' in sys.argv:batch(lambda a:one(a,'--live' in sys.argv),read(D/'ids.json'),25)
if __name__=='__main__':run()

