"""Memory-efficient POST for private, single-use Neon request bodies."""
import json
from contextlib import contextmanager
from threading import BoundedSemaphore

_ENCODER=json.JSONEncoder(ensure_ascii=False,separators=(',',':'),allow_nan=False)

class Upload:
    """Match the installed HTTPX JSON encoder, release screenshots after upload."""
    def __init__(self,body,gate):
        self.body=body
        self.gate=gate
        self.sent=False

    def __iter__(self):
        if self.sent:raise RuntimeError('rebuild the request for a retry')
        self.sent=True
        with self.gate:
            # Only a small number of threads encode the large image fields at once.
            buf=bytearray()
            for part in _ENCODER.iterencode(self.body):
                buf.extend(part.encode('utf-8'))
                if len(buf)>=65536:
                    yield bytes(buf)
                    buf.clear()
            if buf:yield bytes(buf)
            self.body['messages'][0]['content'].clear()
            self.body=None

class NeonTransport:
    def __init__(self,http,builders=4):
        self.http=http
        self.builders=BoundedSemaphore(builders)

    def __getattr__(self,name):
        return getattr(self.http,name)

    def post(self,url,**kwargs):
        body=kwargs.get('json')
        if url!='v1/chat/completions' or not isinstance(body,dict) or len(body.get('messages',()))!=1:
            return self.http.post(url,**kwargs)
        entries=body['messages'][0]['content']
        if not isinstance(entries,list) or not any(t.get('type')=='image_url' for t in entries):
            return self.http.post(url,**kwargs)
        # The Neon client creates this list anew on each call, including a retry.
        with self.builders:
            size=sum(len(part.encode('utf-8')) for part in _ENCODER.iterencode(body))
        headers=dict(kwargs.pop('headers',{}))
        headers.update({'Content-Length':str(size),'Content-Type':'application/json'})
        kwargs.pop('json')
        return self.http.post(url,headers=headers,content=Upload(body,self.builders),**kwargs)

@contextmanager
def lean_upload(client):
    """Use only on a dedicated Neon client, never on a shared external HTTP session."""
    from neon16 import Client
    if not isinstance(client,Client):
        yield
        return
    previous=client.c
    if getattr(previous,'follow_redirects',False):
        raise ValueError('streamed uploads require redirects disabled')
    client.c=NeonTransport(previous)
    try:yield
    finally:client.c=previous
