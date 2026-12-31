"""Native V40 evidence collection and grading."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from framework.batch import ROOT, normalize, read


def full(a, rows, out, config):
    # V40 writes beside its code. Copy only the reviewed distribution, never caches.
    target = out/'v40'
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        digest,name = line.split('  ',1)
        src = (ROOT/name).resolve(strict=True)
        if not src.is_relative_to(ROOT) or Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('unsafe release path')
        if hashlib.sha256(src.read_bytes()).hexdigest()!=digest:
            raise ValueError('distribution changed: '+name)
        dest = target/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
    manifest = out/'tasks.jsonl'
    with manifest.open('w',encoding='utf-8') as stream:
        for i,item in enumerate(rows.values()):
            q = out/f'query-{i}.txt'
            q.write_text(item['query'],encoding='utf-8')
            print(json.dumps(dict(id=item['id'],directory=item['workspace'],query_file=q.name)),file=stream)
    args = [sys.executable,'-B','components41.py',str(out/'switches.json'),
            '--manifest',str(manifest),'--run','batch','--pages','2','--browser-slots','4']
    if a.live_v40:
        args.append('--live')
    subprocess.run(args,cwd=target/'p6',check=True,stdout=sys.stderr)
    root = target/'p6/goal16/coverage21-v24-pipeline26-probe40-batch'
    records = [json.loads(line) for line in (root/'results.jsonl').read_text().splitlines()]
    for record in records:
        if record['status']!=('scored' if a.live_v40 else 'collected'):
            raise ValueError('unexpected V40 status')
        record['artifacts'] = str(root.relative_to(out))
        if 'probe40' in record:
            record['interaction'] = read(root/record['probe40']['summary'])
    return normalize(rows,records)
