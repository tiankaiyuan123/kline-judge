"""Separate browser observation from annotation concordance."""
from visual import D,H,read,train,folder,re,json
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
date=re.compile(r'20\d\d[-/]\d\d[-/]\d\d')
def observe(a):
 s=read(folder(a)/'states.json')['states']
 found={}
 samples=['left','middle','right','low']
 def tips(k):
  return [p for p in s[k]['pop'] if date.search(p[1]) and re.search('开盘|成交|收盘|最高|开 ',p[1])]
 bypos={}
 for k in samples:
  s0=s[k]
  for g in s0['geometry']:
   for t in g['text']:
    if t[3]<=s0['rect']['y'] and date.search(t[4]):
     bypos.setdefault((t[0]//30,t[1]),{})[k]=date.search(t[4])[0]
 for loc,values in bypos.items():
  if len(set(values.values()))>=2 and not any(s[k]['pop'] for k in samples):
   found['header']=[loc,values]
 valid=[p for k in samples if (p:=tips(k))]
 if len(valid)>=3 and all(len(p)==1 for p in valid):
  boxes=[p[0][0] for p in valid]
  if all(max(z)-min(z)<=3 for z in zip(*[b[:2] for b in boxes])) and len({date.search(p[0][1])[0] for p in valid})>=2:
   found['fixed']=boxes[0]
 for k in samples:
  st=s[k];b=st['rect']
  for box,text,*_ in tips(k):
   x,y,r,t=box
   if not (0<=x<r<=1280 and 0<=y<t<=900):continue
   day=date.search(text)[0]
   for g in st['geometry']:
    for l,u,v,w,txt in g['text']:
     if txt!=day or u<b['y']+b['height']*.42:continue
     dx=min(v,r)-max(l,x);dy=min(t,w)-max(y,u)
     if 6<=dx<v-l-3 and dy>=5:found.setdefault('partial',[]).append([k,txt,dx,dy])
 return found
if __name__=='__main__':
 ids=train()+read(D/'fresh.json')[:31]+read(D/'same.json')+read(D/'verify.json')
 assert len(set(ids))==len(ids)
 with ThreadPoolExecutor(10) as pool:obs=dict(zip(ids,pool.map(observe,ids)))
 (D/'conventions15.json').write_text(json.dumps(obs))
