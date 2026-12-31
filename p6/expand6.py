from common import *
from visual import folder
import subprocess
def run(a):
 if (D/'wide'/a/'states.json').exists():return
 try:subprocess.run([sys.executable,'-B',__file__,a],timeout=48,check=True)
 except Exception as e:print('failed',a,type(e).__name__)
if len(sys.argv)>1:
 import wide_replay as more
 a=sys.argv[1]
 more.capture(*pkg(a,folder(a).parents[1]),D/'wide'/a)
else:
 ids=read(D/'fresh.json')+read(D/'same.json')
 with ThreadPoolExecutor(10) as pool:list(pool.map(run,ids))
