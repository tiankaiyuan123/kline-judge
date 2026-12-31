from common import *
import subprocess
def replay(a):
 if (D/'check13'/a/'states.json').exists():return
 subprocess.run([sys.executable,'-B',__file__,a],timeout=52,check=True)
def safe(a):
 try:replay(a)
 except Exception as e:print(a,type(e).__name__,flush=True)
if __name__=='__main__':
 if len(sys.argv)>1:
  import probe13
  a=sys.argv[1]
  root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
  probe13.capture(*pkg(a,root),D/'check13'/a)
 else:
  ids=read(D/'fresh.json')[:31]+read(D/'same.json')+read(D/'verify.json')
  with ThreadPoolExecutor(13) as pool:list(pool.map(safe,ids))
