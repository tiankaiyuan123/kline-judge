"""Merge overlapping provider receipts if its recent-history window rolls over."""
from common import D,read,Counter,json,os,time
def key(t):
    return tuple(t[k] for k in ['created_at','model_name','quota','prompt_tokens','completion_tokens'])
def merge(old,latest):
    past=Counter(map(key,old));current=Counter(map(key,latest))
    if not current or old and not past.keys()&current.keys():raise ValueError('unverifiable provider history')
    extra=current-past
    out=old[:]
    for t in latest:
        k=key(t)
        if extra[k]>0:out.append(t);extra[k]-=1
    return sorted(out,key=lambda t:-t['created_at'])
def reconcile(c):
    import httpx
    for attempt in range(3):
        try:
            status=c.get('api/status').raise_for_status().json()['data']
            if status['quota_per_unit']!=500000 or status['quota_display_type']!='USD':raise ValueError('currency')
            response=c.get('api/log/token').raise_for_status().json()
            if not response['success']:raise ValueError('no receipts')
            fresh=[{k:t[k] for k in ['created_at','model_name','quota','prompt_tokens','completion_tokens','type']} for t in response['data'] if t['type']==2 and t['model_name'] in ('gemini-4-neon','gemini-4-carbon','gemini-4-hydrogen')]
            p=D/'charges.json'
            merged=merge(read(p) if p.exists() else [],fresh) if fresh else (read(p) if p.exists() else [])
            tmp=p.with_suffix('.partial')
            tmp.write_text(json.dumps(merged));tmp.replace(p)
            return merged
        except (httpx.HTTPError,json.JSONDecodeError):
            if attempt==2:raise
            time.sleep(3*(attempt+1))
