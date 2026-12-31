"""Detect repeated date labels on separate plot axes, distinguishing them from transient redraws."""
import re, json
from collections import defaultdict,Counter
from pathlib import Path

ISO=re.compile(r'(?<![0-9])((?:20[0-9]{2}[-/.年])?[01]?[0-9][-/月.][0-3]?[0-9]日?)(?![.0-9%])')
def candidates(records):
    dates=defaultdict(list)
    for rec in records:
        s=rec['t'].strip()
        for d in ISO.findall(s):
            if '.' in d and d.count('.')!=2:continue
            if re.fullmatch(r'[\d./-]+',d) and '/' in d and len(d)<5:continue
            dates[d].append(rec)
    return dates

def duplicate(frames):
    static=candidates(frames[0])
    seen=Counter()
    evidence=[]
    for i,frame in enumerate(frames[1:]):
        for day,recs in candidates(frame).items():
            # A moving label may paint dozens of times. Count distinct final rows only.
            seen[day]+=1
            latest={}
            for r in recs:
                if len(recs)<5 and any(abs(o['y']-r['y'])<6 and abs(o['x']-r['x'])<5 for o in static.get(day,[])):continue
                latest[r['y']]=r
            rows=[v for v in latest.values() if v['k']=='canvas' and abs(v['spill'])>0]
            same=any(abs(a['x']-b['x'])<=8 and abs(a['y']-b['y'])>=38 for a in rows for b in rows)
            if same and (len(recs)>=4 or len(recs)>len(static.get(day,[]))):
                evidence.append((i,day,[a['y'] for a in rows],len(recs)))
    # Only the most persistent dynamic pair in each frame survives, not the path of the cursor.
    evidence=[max([e for e in evidence if e[0]==i],key=lambda e:e[3]) for i in sorted({e[0] for e in evidence})]
    selected=[e for e in evidence if seen[e[1]]<=2 or e[3]>=5]
    positive=len(set(s[0] for s in selected))>=2 and len(set(s[1] for s in selected))>=2
    return positive,selected

def compare(part):
    from profile_labels import D,read,all_items,latest
    human={r['traj_id']:r for r in all_items()}
    stat=Counter()
    details=[]
    for r in map(json.loads,(D/'human'/(part+'.jsonl')).read_text().splitlines()):
        if r['schema']!='细分' or r['status']!='rendered':continue
        p=D/'probes-text'/r['id']/'text-frames.json'
        if not p.exists():continue
        label=latest(human[r['id']])['payload']['artifact']['interaction']
        if label in ('na','uncertain'):continue
        signal,e=duplicate(read(p))
        tag='duplicate' if label=='fail_dup' else 'pass' if label=='pass' else 'other'
        stat[(signal,tag)]+=1
        if signal or label=='fail_dup':details.append((r['id'],signal,label,e[:1]))
    print(part,stat)
    if part=='dev':
        print(*details[:14],sep='\n')
    return stat
if __name__=='__main__':compare('dev')

