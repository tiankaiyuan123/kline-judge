from common import *
import subprocess,stable10
def run(a):
 try:subprocess.run([sys.executable,'-B',__file__,a],check=True,timeout=55)
 except Exception as e:print(a,type(e).__name__)
if __name__=='__main__':
 ids=[]
 if len(sys.argv)>1:
  a=sys.argv[1]
  root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
  stable10.capture(*pkg(a,root),D/'repeat10'/a)
 else:
  order=[48,1,32,27,28,6,2,30,56,15,18,55]
  with ThreadPoolExecutor(10) as pool:list(pool.map(run,[ids[i] for i in dict.fromkeys(order+list(range(64))) if not (D/'repeat10'/ids[i]/'states.json').exists()]))
