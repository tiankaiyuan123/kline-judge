from common import *
from visual import folder
import subprocess
def run(a):
 if (D/'period'/a/'states.json').exists():return
 try:subprocess.run([sys.executable,'-B',__file__,a],timeout=48,check=True)
 except Exception as e:print('failed',a,type(e).__name__)
if len(sys.argv)>1:
 import period_replay as more
 a=sys.argv[1]
 more.capture(*pkg(a,folder(a).parents[1]),D/'period'/a)
else:
 ids=[x['a'] for x in read(D/'audit.json')];ids=[ids[i] for i in [82,3,9,56,8,17,60,25,64]]+list(dict.fromkeys(read(D/'fresh.json')[:31]+read(D/'same.json')));ids=list(dict.fromkeys(ids))
 with ThreadPoolExecutor(10) as pool:list(pool.map(run,ids))
