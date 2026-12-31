"""Pure geometry from expanded.extra, recall.flag and sensitive.detect_more, recomputed without previous votes or prediction files."""
from visual import D,read,folder,re
date=re.compile(r'(?:(?:20)?\d\d[年/.-])?\d{1,2}[月/.-]\d{1,2}日?')
def extra(a):
 root=folder(a)
 base=read(root/'states.json')['states']
 wide=read(D/'wide'/a/'states.json')['states']
 sig=read(D/'metrics'/(a+'.json'))['signals']
 out={}
 if 'slider' in sig:out['slider']=sig['slider'][:2]
 for stage,st in [('initial',base['initial']),('out',wide['out'])]:
  for group in st['geometry']:
   if group.get('dom'):continue
   left,top,right,bottom=group['bounds'][:4]
   if right-left<120:continue
   for x,y,b,z,t in group['text']:
    if not date.fullmatch(t.strip()) or re.fullmatch(r'\d+\.\d+',t) or y<top or z>bottom+2 or b<=left+3 or x>=right-3:continue
    if max(left-x,b-right)>2:
     out.setdefault('axis_cut',[]).append([stage,t,x,b,left,right])
 def dates(s):
  return {(x,y,t) for g in s['geometry'] for x,y,b,z,t in g['text'] if date.fullmatch(t.strip()) and not re.fullmatch(r'\d+\.\d+',t)}
 for stage in ['left','middle','right','low']:
  if stage not in base:continue
  hover=base[stage];changed=dates(hover)-dates(base['initial'])
  dyn=[k[1] for k in hover.get('pop',[]) if k not in base['initial'].get('pop',[]) and len(k[1])>=12]
  for x,y,t in changed:
   if any(b[0]-2<=x<=b[2]+2 and b[1]-2<=y<=b[3]+2 for b,*_ in hover.get('pop',[]) if b[3]-b[1]>30):continue
   if any(t in msg for msg in dyn) or any(u==t and abs(yy-y)>25 for xx,yy,u in changed):
    out.setdefault('duplicate',{})[stage]=t
 if 'double' in sig:out['double']=sig['double'][:2]
 if 'hover_date' in sig:out['cover']=sig['hover_date'][:2]
 if 'mark_bar' in sig:out['mark']=sig['mark_bar'][:2]
 if 'outside' in sig:out['outside']=sig['outside'][:2]
 return out
from itertools import combinations
def flag(a):
 t=read(D/'period'/a/'states.json')['states']
 hits={}
 def add(k,v):hits.setdefault(k,[]).append(v)
 for stage,s in t.items():
  r=s['rect'];x=r['x'];y=r['y'];end=x+r['width'];bottom=y+r['height']
  if stage in ('month','quarter','all'):
   dates={tuple(z) for g in s['geometry'] for z in g['text'] if date.fullmatch(z[4]) and not re.fullmatch(r'\d+\.\d+',z[4]) and y+.5*r['height']<z[1]<bottom+8}
   for i,j in combinations(sorted(dates),2):
    overlap=min(i[2],j[2])-max(i[0],j[0])
    if i[4]!=j[4] and abs(i[1]-j[1])<4 and overlap>=3:add('tick_collision',[stage,i,j,overlap])
   for z in dates:
    if x<z[2] and end>z[0] and max(x-z[0],z[2]-end)>2:add('candidate_cut',[stage,z])
  for b,txt,_,c,*_ in s['pop']:
   if len(txt)>12 and b[3]-b[1]>28 and max(c[0]-b[0],b[2]-c[2],c[1]-b[1],b[3]-c[3])>10:add('tooltip_out',[stage,b,c])
 orig=read(folder(a)/'states.json')['states']
 if not any(s['pop'] for s in list(orig.values())+list(t.values())):add('no_dom_popup','check canvas or fixed panel')
 return hits
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from math import ceil
import itertools
def detect_more(a):
 root=folder(a)
 st=read(root/'states.json')['states']
 more=read(D/'period'/a/'states.json')['states']
 more.update(read(D/'wide'/a/'states.json')['states'])
 sig=read(D/'metrics'/(a+'.json'))['signals']
 new=flag(a);ex=extra(a)
 findings=[{} for _ in range(8)]
 def hit(k,name,reason):
  findings[k].setdefault(name,reason)
 for j,names,src in [(0,['mark_bar','notes'],sig),(1,['dates','ticks','overaxis'],sig),(1,['tick_collision'],new),(2,['hover_date','hover_price','back'],sig),(3,['date_clip','note_clip','slider'],sig),(3,['axis_cut'],ex),(4,['outside','still','transparent','double'],sig),(4,['tooltip_out'],new),(7,['blank'],sig)]:
  for k in names:
   if src.get(k):hit(j,k,src[k][0])
 if len(set(ex.get('duplicate',{}).values()))>=2:hit(4,'dynamic_dates',ex['duplicate'])
 static=['initial','month','quarter','all','zoom3','zoom7','rightpan','leftpan','out']
 for stage,view in {**st,**more}.items():
  box=view.get('rect')
  if not box:continue
  x,y,w,h=[box[k] for k in ['x','y','width','height']]
  right=x+w;bottom=y+h
  if view['width']>1290:hit(7,'overflow',[stage,view['width']])
  if stage not in static:continue
  text=set();bars=[]
  for g in view['geometry']:
   for t in g.get('text',[]):
    if x-10<t[2] and t[0]<right+10 and y<t[1]<bottom+8 and 0<len(t[4])<50:text.add(tuple(t))
   for l,t,b,u,col in g.get('bars',[]):
    if 1<=b-l<=min(48,w*.055) and 3<=u-t<=h*.48 and x-2<=l<=right and y-5<=t<bottom:bars.append((l,t,b,u))
  ticks=sorted(t for t in text if date.fullmatch(t[4]) and not re.fullmatch(r'\d+\.\d+',t[4]) and t[1]>y+h*.45)
  nums=sorted(t for t in text if re.fullmatch(r'[-+]?\d+(?:\.\d+)?(?:万|亿|%|万股|万手)?',t[4]) and (t[0]<x+75 or t[2]>right-75))
  for a1,b1 in combinations((ticks+nums)[:110],2):
   if a1[4]!=b1[4] and min(a1[2],b1[2])-max(a1[0],b1[0])>=3 and min(a1[3],b1[3])-max(a1[1],b1[1])>=3:hit(1,'tick_overlap',[stage,a1,b1])
  for z in ticks+nums:
   if max(x-z[0],z[2]-right)>2 and z[2]>x+3 and z[0]<right-3:hit(3,'tick_edge',[stage,z])
  if len(nums)>=4:
   values=sorted({float(z[4]) for z in nums if re.fullmatch(r'\d+\.\d+',z[4])})
   if sum(0<b-c<.011 for c,b in zip(values,values[1:]))>=2:hit(6,'small_tick_step',[stage,values[:9]])
  if len(bars)>=12:
   span=(max(t[2] for t in bars)-min(t[0] for t in bars))/max(w,1)
   if span<.54:hit(7,'underfill',[stage,round(span,3)])
   for z in sorted(text):
    if not re.search('峰|低|高|振幅|放量|建仓|买入|卖出|保本|回撤|事件',z[4]):continue
    for b in bars:
     if min(z[2],b[2])-max(z[0],b[0])>=2 and min(z[3],b[3])-max(z[1],b[1])>=4:
      hit(0,'label_bar',[stage,z,b]);break
   for z in nums:
    if any(min(z[2],b[2])-max(z[0],b[0])>=3 and min(z[3],b[3])-max(z[1],b[1])>=4 for b in bars):
     hit(7,'axis_spill',[stage,z])
 return findings
signals=detect_more
