"""Browser-only features. No human annotations, task text, filenames or source identifiers."""
from visual import D,H,folder,read,train
import sys,json,re,os
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path[:0]=[str(D/'deps'),str(H/'align')]
import prepare,detect
import numpy as np
from PIL import Image
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
def collect(a):
 p=D/'metrics'/(a+'.json')
 if p.exists():return
 root=folder(a)
 ctrl=root.parents[1]/'control'/a
 states=read(root/'states.json')['states']
 ft=Counter()
 try:
  signals=detect.extract(root,ctrl,ctrl)
 except (KeyError,ValueError,TypeError,ZeroDivisionError):signals={}
 for name,rows in signals.items():
  ft['issue.'+name]=len(rows)
  ft['init.'+name]=sum(r[0]=='initial' for r in rows)
 def pixels(k):return np.asarray(Image.open(root/(k+'.jpg')).convert('RGB'),dtype=np.int16)[::3,::3]
 init=pixels('initial')
 prior=None
 for key in ['initial','middle','left','right','low','zoom7','rightpan']:
  if key not in states:continue
  st=states[key];r=st.get('rect') or {}
  if not r:continue
  x,y,w,h=[r[i] for i in ('x','y','width','height')]
  f=Counter()
  f.update(dict(w=w,h=h,off=st['width']-1280,x=x,y=y))
  groups=st['geometry']
  f['layers']=len(groups)
  bars=[b for g in groups for b in g.get('bars',[]) if b[2]-b[0]<w*.06 and b[3]-b[1]>=2]
  f['bars']=len(bars)
  f['lines']=sum(len(g.get('lines',[])) for g in groups)
  rows=[t for g in groups for t in g.get('text',[]) if len(t[4])<65 and y-25<t[1]<y+h+30]
  f['dom']=sum(bool(g.get('dom')) for g in groups)
  f['n']=len(rows)
  f['dates']=len([t for t in rows if detect.date(t[4])])
  f['nums']=len([t for t in rows if detect.NUM.fullmatch(t[4])])
  f['marks']=sum(bool(detect.LABEL.search(t[4])) for t in rows)
  f['font']=min([t[3]-t[1] for t in rows if t[3]>t[1]] or [0])
  for g in groups:
   if g.get('dom'):continue
   l,u,b,v=g['bounds'][:4]
   for i,j,m,n,t in g.get('text',[]):
    if not t.strip() or m<l or i>b or j>v or n<u:continue
    k='date' if detect.date(t) else 'num' if detect.NUM.fullmatch(t) else 'label'
    delta=max(l-i,m-b,u-j,n-v)
    f['count.'+k]+=1
    if delta>0:
     f['cut.'+k]+=1
     f['maxcut.'+k]=max(f['maxcut.'+k],delta)
  pop=st.get('pop') or []
  f['popup']=len(pop)
  for box,tx,col,clip,*rest in pop:
   f['text']=max(f['text'],len(tx)); f['dup']+=int(len(re.findall(r'20\d\d[-/]\d+[-/]\d+',tx))>=2)
   f['opaque']+=int('rgba' not in col)
   f['spill']=max(f['spill'],box[2]-x-w,x-box[0],y-box[1],box[3]-y-h)
   f['area']=max(f['area'],(box[2]-box[0])*(box[3]-box[1])/max(1,w*h))
  cur=pixels(key)
  if init.shape==cur.shape:
   diff=np.abs(cur-init).max(axis=2)>35
   f['motion']=float(diff.mean());f['wide']=float((diff.mean(axis=1)>.25).mean())
   f['red']=float(((cur[:,:,0]-cur[:,:,1])>55).mean())
   f['green']=float(((cur[:,:,1]-cur[:,:,0])>45).mean())
   f['dark']=float((cur.mean(axis=2)<80).mean())
   f['edge']=float((np.abs(np.diff(cur,axis=1))>42).mean())
   if prior is not None and prior.shape==cur.shape:f['change']=float((np.abs(cur-prior).max(axis=2)>35).mean())
  prior=cur
  for k,v in f.items():
   for stage in (['hover'] if key in ['middle','left','right','low'] else ['moved'] if key!='initial' else ['static']):
    ft[stage+'.'+k]=max(ft[stage+'.'+k],v)
 p.parent.mkdir(exist_ok=True)
 p.write_text(json.dumps(dict(ft=ft,signals=signals),ensure_ascii=False))
def safe(a):
 try:collect(a)
 except Exception as e:print(a,type(e).__name__,str(e)[:55],flush=True)
if __name__=='__main__':
 (D/'metrics').mkdir(exist_ok=True)
 import csv
 ids=[x['id'] for x in csv.DictReader((H/'precision/points.csv').read_text(encoding='utf-8-sig').splitlines()) if x['cohort']!='regression']
 with ProcessPoolExecutor(10) as ex:list(ex.map(safe,ids+[p.parent.name for p in (D/'motion').glob('*/states.json')]))
