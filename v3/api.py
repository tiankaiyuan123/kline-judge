"""Metered, content-addressed clients. Store only final outputs, never reasoning."""
import base64,hashlib,json,os,sys,time,threading
from pathlib import Path
from uuid import uuid4
from collections import defaultdict
import httpx
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'engine'))

import money
os.umask(0o077)
MODELS={'judge':'deepseek-v4.1-flash-1214','vision':'deepseek-v4.1-flash-1017','glm':'glm-5.4'}
STORE=ROOT/'runs'/'v3'
locks=defaultdict(threading.Lock)
def js(o):
    return json.dumps(o,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def read(p):return json.loads(p.read_text())
def write(p,o):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix('.'+uuid4().hex+'.tmp')
    tmp.write_text(js(o));tmp.replace(p)
def digest(b):return hashlib.sha256(b).hexdigest()
def ask(*args,**kwargs):
    raise RuntimeError('Legacy provider disabled. Use kline26.py')
def decode(text):
    return json.loads(text)
