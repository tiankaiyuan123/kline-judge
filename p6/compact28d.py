"""Compact oversized measurements by omitting byte-identical duplicates only."""
import json
from retry_live28d import clean
def compact(raw):
    copy=clean(raw)
    for t in copy['items'].values():
        unique={}
        for finding in t['findings']:
            unique.setdefault(json.dumps(finding,ensure_ascii=False),finding)
        t['findings']=list(unique.values())
    return copy
