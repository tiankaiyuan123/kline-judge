"""Render eligibility and duplicate detection only. No human annotations."""
from common import *
import dispatch,subprocess,sys
G=D/'goal16'
def prepare(a):
    result=D/'probes'/a/'result.json'
    if result.exists():return
    try:subprocess.run([sys.executable,'-B',__file__,a],timeout=55,check=True)
    except Exception as e:print(type(e).__name__,a,flush=True)
def select(roster=None):
    if roster is None:roster=read(G/'roster.json')
    seen=set()
    for root in (D,C,N,A,H/'precision'):
        for p in (root/'originals').glob('*/index.json'):
            if p.parent.name not in roster:
                data=read(p)
                seen.add(norm(data['query'])[:52])
                seen.update(v for k,v in data['files'].items() if k.endswith('.html'))
    valid=[]
    for a in roster:
        path=D/'probes'/a/'result.json'
        if not path.exists():continue
        rec=read(path)
        if rec.get('status')!='rendered':continue
        q=norm(read(D/'originals'/a/'index.json')['query'])[:52]
        if rec['sha'] in seen or q in seen:continue
        valid.append(a);seen.update([rec['sha'],q])
    return valid
if __name__=='__main__':
    if len(sys.argv)>1:
        dispatch.setup()
        dispatch.collect(sys.argv[1])
    else:
        roster=read(G/'roster.json')
        done=set()
        with ThreadPoolExecutor(6) as pool:
            for _ in range(180):
                for a in roster:
                    if a not in done and (D/'originals'/a/'index.json').exists():
                        pool.submit(prepare,a);done.add(a)
                if len(done)==len(roster) or (G/'download-done').exists():break
                time.sleep(4)
        valid=select()
        print(len(valid))
        write(G/'eligible.json',valid)
