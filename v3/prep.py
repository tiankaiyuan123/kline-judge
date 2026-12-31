from vision import vision,pictures
from api import *
from concurrent.futures import ThreadPoolExecutor,as_completed

def rows(family,split):
    if family=='history':
        for line in (ROOT/f'calibration/human/{split}.jsonl').read_text().splitlines():
            item=json.loads(line)
            if item['status']=='rendered':yield item['id']
    else:
        for a,v in read(ROOT/'calibration/current.json').items():
            if v['query'][0]==family and v['split']==split:yield a

def visuals(a):
    if a.startswith('row-'):return pictures(ROOT/'reference/views'/a)
    path=ROOT/'calibration/probes'/a
    return [path/(s+'.jpg') for s in ['initial','hover0','hover1','hover2'] if (path/(s+'.jpg')).exists()]

def batch(work,items,workers):
    errors=0
    with ThreadPoolExecutor(workers) as pool:
        jobs={pool.submit(work,a):a for a in items}
        for i,f in enumerate(as_completed(jobs)):
            try:f.result()
            except Exception as e:
                errors+=1
                print(jobs[f],type(e).__name__,str(e)[:98] if isinstance(e,(RuntimeError,ValueError)) else '',flush=True)
                if errors==5 and i<10:
                    for job in jobs:job.cancel()
                    break
            if i%10==9:print(i+1,money.totals(),flush=True)
    print('summary',len(jobs),errors,money.totals(),flush=True)
    if errors:sys.exit(1)

if __name__=='__main__':
    split=sys.argv[1]
    batch(lambda a:vision(split+'.'+a,visuals(a),True),list(rows('K',split))+list(rows('history',split)),int(sys.argv[2]))
