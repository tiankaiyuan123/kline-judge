"""Apply the frozen historical evidence process to new data only."""
from replay import D,C,H,ids,pkg,read,write,batch
import sys
import history,k,vision,policy,api,browser
from pathlib import Path
from partition import norm
def baseline(a,live):
    out=D/'base'/a
    if (out/'result.json').exists():return
    probe=read(D/'probes'/a/'result.json')
    query=read(D/'originals'/a/'index.json')['query']
    pics=[D/'probes'/a/(s+'.jpg') for s in ('initial','hover0','hover1','hover2')]
    job='next.original.'+a
    refs={}
    visual,refs['vision']=vision.vision(job,pics,live)
    packet=dict(question=query,vision=visual,hover=probe.get('samples'),errors=probe.get('errors'),drawing=k.drawing(read(D/'probes-text'/a/'text-frames.json')))
    if not (out/'page.json').exists():browser.capture(*pkg(a),out,history.action(query))
    refs['focus']=policy.enrich(packet,out,job,live)
    page=read(out/'page.json')
    packet['ops']=page['actions']
    packet['before_after']={s:t.get('text','')[:520] for s,t in page['states'].items() if s=='chart' or (s.startswith('after0') and s[-1] not in 'lmrv')}
    write(out/'ui.json',packet)
    labels,refs['ui']=k.judge(job+'.ui',k.FORMAT+policy.NEWVIEW+k.HISTORY,packet,k.UI,live)
    previous=policy.reconcile(labels,packet)
    write(out/'result.json',dict(id=a,labels=labels,groups=k.groups(labels),refs=refs,initial=previous,complete=True))
def eligible():
    seen={read(p).get('sha') for p in (C/'probes').glob('*/result.json')}
    seen.update(x['page_sha'] for x in read(C/'current.json').values())
    queries={norm(read(p)['query'])[:52] for p in (C/'originals').glob('*/index.json')}
    queries.update(norm(read(p)['user'][0])[:52] for p in (H/'reference/input').glob('*.json'))
    for a in ids('fresh'):
        sha=read(D/'probes'/a/'result.json')['sha']
        q=norm(read(D/'originals'/a/'index.json')['query'])[:52]
        if sha in seen or q in queries:continue
        seen.add(sha);queries.add(q)
        yield a
if __name__=='__main__':
    import threading
    guard=threading.Semaphore(5)
    capture=browser.capture
    def gated(*args):
        with guard:capture(*args)
    browser.capture=gated
    selected=list(eligible())
    print('selected',len(selected),flush=True)
    batch(lambda a:baseline(a,'--live' in sys.argv),selected,24)
