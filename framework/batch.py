"""Batch file contract shared by both native adapters."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n',
                    encoding='utf-8')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def normalize(rows, records, policy=None):
    if not isinstance(records,list):
        raise ValueError('expected result list')
    mapped = {r['id']:r for r in records}
    if len(mapped)!=len(records) or mapped.keys()!=rows.keys():
        raise ValueError('missing, unknown or duplicate result ids')
    for record in records:
        if policy:
            score = record['reward']
            if (type(score) not in (float,int) or not math.isfinite(score) or not 0<=score<=1
                    or record['policy']!=policy or record.get('errors')):
                raise ValueError('invalid or incomplete RL output')
        elif record['status'] not in ('collected','scored'):
            raise ValueError('incomplete V40 result')
    return mapped
