"""Offline reprice and native evaluate from an external Rubrics checkout."""
import json
from pathlib import Path
import subprocess
import sys

from framework.batch import normalize, read, write


def offline_rewards(a, rows, out):
    sys.path.insert(0,str(a.rubrics))
    from kline.scoring.formal_reward import reprice
    records = []
    for i,item in enumerate(rows.values()):
        doc = read(Path(item['ledger']))
        if not doc.get('ledger') or doc.get('id',item['id'])!=item['id']:
            raise ValueError('empty or mismatched ledger')
        priced = reprice(doc,policy=a.policy)
        file = out/f'repriced-{i}.json'
        write(file,priced)
        records.append(dict(id=item['id'],reward=priced['score'],policy=priced['rewardPolicy'],
                            counts=priced['rewardCounts'],gate_failed=priced['gateFailed'],
                            scores=priced['rewardScores'],report=file.name,
                            unavailable=[k for k,v in doc.get('stateReview',{}).items()
                                         if v.get('status')=='unavailable'],
                            errors={k:v['error'] for k,v in doc.get('stateReview',{}).items()
                                    if v.get('error')}))
    return normalize(rows,records,a.policy)


def live_rewards(a, rows, out):
    source = out/'rollouts.jsonl'
    source.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows.values()),
                      encoding='utf-8')
    proc = subprocess.run([str(a.rubrics/'evaluate'),str(source),'--judge',a.judge,
                           '--policy',a.policy,'--cache',str(out/'rl-cache')],
                          cwd=a.rubrics, check=True, stdout=subprocess.PIPE, text=True)
    return normalize(rows,json.loads(proc.stdout),a.policy)
