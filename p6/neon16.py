"""Single-process budgeted Neon client. Credentials live only in getpass and HTTP client."""
import base64, os, time, hashlib, json, threading, getpass
from pathlib import Path
import httpx
from visual import D,read

G=D/'goal16'
BASE=os.getenv('KLINE_API_BASE','').strip().rstrip('/')+'/'
MODEL='gemini-4-neon'
CAP=float(os.getenv('KLINE_CAP_USD','0'))
RESERVE=1.60
class Client:
    def __init__(self):
        if not BASE.startswith('https://') or not 0<CAP<float('inf'):
            raise RuntimeError('Configure HTTPS KLINE_API_BASE and positive KLINE_CAP_USD first')
        import paid
        self.lock=threading.Lock()
        self.c=httpx.Client(base_url=BASE,headers={'Authorization':'Bearer '+getpass.getpass('A key: ')},trust_env=False,timeout=1100)
        from budget16 import reconcile
        self.paid=paid
        self.paid.reconcile=reconcile
        self.pending=0
        self.ledger=G/'calls.jsonl'
        self.reconcile()
    def reconcile(self):
        rows=self.paid.reconcile(self.c)
        self.used,self.rates=self.paid.limit(rows)
        hold=G/'budget-close21.json'
        if hold.exists():
            self.used=max(self.used,sum(t['quota'] for t in rows)/500000+read(hold)['unconfirmed_reserve_usd'])
        extra=G/'allocation22.json'
        if extra.exists():
            self.used+=max(0,CAP-read(extra)['start_usd']-read(extra)['additional_usd'])
        return self.used
    def call(self,run,task,prompt,images=(),validate=None):
        root=G/run
        root.mkdir(exist_ok=True,parents=True)
        digest=hashlib.sha256(prompt.encode())
        evidence=[]
        content=[dict(type='text',text=prompt)]
        for name,path in images:
            binary=path.read_bytes()
            digest.update(name.encode());digest.update(binary)
            evidence.append(dict(name=name,path=str(path.resolve().relative_to(D)),sha=hashlib.sha256(binary).hexdigest()))
            content.extend([dict(type='text',text=name),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(binary).decode()))])
        sig=digest.hexdigest()
        dest=root/(task+'.json')
        if dest.exists():
            obj=read(dest)
            if obj['signature']!=sig:raise RuntimeError('changed input, create a new run')
            if validate:validate(obj['value'])
            return obj['value']
        if len(images)>12 or sum(p.stat().st_size for _,p in images)>6500000 or len(prompt)>14000:raise ValueError('packet size')
        with self.lock:
            if self.used+RESERVE>CAP:raise RuntimeError('insufficient budget')
            # Keep only the actual prompt, frame inventory and settings. Never store auth headers.
            root_inputs=root/'inputs'
            root_inputs.mkdir(exist_ok=True,mode=0o700)
            snapshot=root_inputs/(sig+'.json')
            payload=dict(prompt=prompt,frames=evidence,model=MODEL,effort='high',max_tokens=32768,temperature=0)
            if snapshot.exists():
                if read(snapshot)!=payload:raise RuntimeError('snapshot mismatch')
            else:
                tmp=snapshot.with_suffix('.tmp')
                with tmp.open('x') as out:
                    os.fchmod(out.fileno(),0o600)
                    json.dump(payload,out,ensure_ascii=False)
                tmp.replace(snapshot)
            self.used+=RESERVE
            with (D/'reserved.jsonl').open('a') as log:
                print(json.dumps(dict(group='g16',model='neon',ids=[run+'/'+task])),file=log)
        start=time.monotonic()
        meta=dict(task=task,run=run,signature=sig,model=MODEL,effort='high',max_tokens=32768,frames=[name for name,_ in images],start=time.time())
        try:
            r=self.c.post('v1/chat/completions',json=dict(model=MODEL,messages=[dict(role='user',content=content)],max_tokens=32768,reasoning_effort='high',temperature=0,response_format={'type':'json_object'}))
            meta['http']=r.status_code
            r.raise_for_status()
            res=r.json()
            meta.update(usage=res.get('usage'),actual=res.get('model'),finish=res['choices'][0].get('finish_reason'))
            if meta['finish']=='length':raise ValueError('truncation')
            raw=res['choices'][0]['message']['content'].strip()
            val=json.loads(raw.removeprefix('```json').removesuffix('```').strip())
            if validate:validate(val)
            meta['ok']=True
            return val
        except Exception as e:
            meta['error']=type(e).__name__
            raise
        finally:
            meta['seconds']=round(time.monotonic()-start,2)
            with self.lock:
                with self.ledger.open('a') as log:print(json.dumps(meta),file=log)
                if meta.get('ok'):
                    temp=dest.with_suffix('.tmp')
                    temp.write_text(json.dumps(dict(**meta,value=val),ensure_ascii=False))
                    temp.replace(dest)
                print(task[:20],meta.get('error','ok'),meta['seconds'],flush=True)
