from visual import *
def refs():
 return {x['id']:x['ref'] for x in csv.DictReader((H/'precision/points.csv').read_text(encoding='utf-8-sig').splitlines()) if x['cohort']!='regression'}
def stats(pairs):
 pairs=[(str(x),str(y)) for x,y in pairs if str(x) in '01']
 t=sum(x==y=='0' for x,y in pairs)
 f=sum(x=='1' and y=='0' for x,y in pairs)
 n=sum(x=='0' and y!='0' for x,y in pairs)
 good=sum(x==y for x,y in pairs)
 return dict(correct=good,total=len(pairs),agreement=round(good/max(len(pairs),1),4),tp=t,fp=f,fn=n,f1=round(2*t/max(1,2*t+f+n),4))
def summary(labels,pred):
 pairs=[[(labels[a][j],p[j]) for a,p in pred.items()] for j in range(10)]
 return {'primary':stats(pairs[8]+pairs[9]),'readability':stats(pairs[8]),'function':stats(pairs[9]),'secondary':stats(sum(pairs[:8],[]))}
def convert(s,threshold):
 v=[int(x<t) for x,t in zip(s,threshold)]
 return v+[min(v[:4]),min(v[4:])]
if __name__=='__main__':
 labels=refs()
 for root in (D/'votes/dev').glob('*'):
  d={p.stem:read(p)['s'] for p in root.glob('*.json')}
  for i in (1,2,3):
   r=summary(labels,{a:convert(s,[i]*8) for a,s in d.items()})
   print(root.name,len(d),i,r['primary'],r['secondary']['agreement'])
