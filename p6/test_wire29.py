"""No network: compare streamed bytes to the actual HTTPX JSON serializer."""
import httpx,json,hashlib,base64,threading,sys,tracemalloc
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from wire29 import NeonTransport

def payload(r,p):
    rec=json.loads(p.read_text())
    content=[dict(type='text',text=rec['prompt'])]
    for f in rec['frames']:
        raw=(r/f['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==f['sha']
        content.extend([dict(type='text',text=f['name']),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(raw).decode()))])
    return dict(model=rec['model'],messages=[dict(role='user',content=content)],max_tokens=rec['max_tokens'],reasoning_effort='high',temperature=0,response_format={'type':'json_object'})
def run(count,lean):
    r=Path.cwd()
    run=json.load(open('goal28d/start.json'))['run']
    paths=sorted((r/'goal16'/run/'inputs').glob('*.json'))
    paths=[p for p in paths if json.loads(p.read_text())['frames']][:count]
    hashes=[]
    for p in paths:
        body=payload(r,p)
        req=httpx.Request('POST','https://test.invalid',json=body)
        hashes.append(hashlib.sha256(req.content).digest())
    del body,req
    state={}
    def snapshot():
        state['inflight']=round(tracemalloc.get_traced_memory()[0]/2**20,2)
        state['pss']=round(int(Path('/proc/self/smaps_rollup').read_text().split('Pss:')[1].split()[0])/1024,1)
    barrier=threading.Barrier(count,action=snapshot,timeout=20)
    class Sink(httpx.BaseTransport):
        def handle_request(self,request):
            sha=hashlib.sha256()
            length=0
            for block in request.stream:
                sha.update(block)
                length+=len(block)
            del block
            assert length==int(request.headers['content-length'])
            assert sha.digest()==hashes[int(request.headers['x-case'])]
            barrier.wait()
            return httpx.Response(200,json={'ok':True})
    with httpx.Client(transport=Sink(),base_url='https://test.invalid') as c:
        transport=NeonTransport(c) if lean else c
        def one(i):
            body=payload(r,paths[i])
            return transport.post('v1/chat/completions',json=body,headers={'x-case':str(i)}).is_success
        tracemalloc.start()
        with ThreadPoolExecutor(count) as pool:assert all(pool.map(one,range(count)))
        state.update(peak=round(tracemalloc.get_traced_memory()[1]/2**20,2),n=count,stream=lean)
        tracemalloc.stop()
    return state
if __name__=='__main__':print(json.dumps(run(16,sys.argv[1]=='lean')))
