from common import *
import subprocess
def replay(a):
 for script,dest in [('drag10','drag10'),('repeat10','repeat10')]:
  if (D/dest/a/'states.json').exists():continue
  cmd=[sys.executable,'-B',script+'.py',a]
  try:
   subprocess.run(cmd,check=True,timeout=80)
  except subprocess.TimeoutExpired:
   if script!='repeat10':raise
   subprocess.run(cmd,check=True,timeout=60,env=dict(os.environ,SHORT_PAN='1'))
def handle(a):
 try:replay(a)
 except Exception as e:print(a,type(e).__name__,flush=True)
if __name__=='__main__':
 ids=read(D/'verify.json')+read(D/'fresh.json')[:31]+read(D/'same.json')
 with ThreadPoolExecutor(12) as pool:list(pool.map(handle,ids))
