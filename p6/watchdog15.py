from batch15 import *
def retry(a):
 root=D/'check15'/a
 pending=[]
 for i in range(2):
  try:
   subprocess.run([sys.executable,'-B','batch15.py',a],env=dict(os.environ,SHORT_PAN='1'),timeout=26,check=True)
   return
  except subprocess.TimeoutExpired:
   f=root/'last-action.json'
   pending.append(read(f) if f.exists() else {})
 write(root/'timeouts.json',pending)
if __name__=='__main__':retry(sys.argv[1])
