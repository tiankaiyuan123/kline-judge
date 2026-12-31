import re
from itertools import combinations
from visual import D,read
from PIL import Image

def probes13(a):
    import numpy as np
    root=D/'check13'/a
    states=read(root/'states.json')['states']
    evidence=[{} for _ in range(8)]
    def hit(j,k,*v):
        evidence[j].setdefault(k,v)
    def image(k):
        with Image.open(root/(k+'.jpg')) as im:
            return np.asarray(im.convert('L'),dtype=np.int16)
    base=image('initial')
    motion=[]
    for k in ['priceL','priceR','volL','volR','corner']:
        motion.append(int((abs(image(k)-base)>30).sum()))
    if max(motion)<15 and not any(states[k]['pop'] for k in ('priceL','priceR','volL','volR')):
        hit(4,'unchanged','priceL','priceR','volL','volR','corner',motion)
    for k,s in states.items():
        b=s['rect'];x,y,w,h=[b[z] for z in ['x','y','width','height']]
        ts=[t for g in s['geometry'] for t in g['text'] if x-45<t[0]<x+w+20 and y<t[1]<y+h and t[2]>x]
        if k in ['initial','full','zoom','pan']:
            dates=[t for t in ts if re.fullmatch(r'(?:(?:\d{2,4}[/-])?\d\d[/-]\d\d|\d{1,2}月)',t[4])]
            nums=[t for t in ts if re.fullmatch(r'\d+[.]?\d*[万亿](?:手|股)?',t[4])]
            for t,u in combinations(nums[:50],2):
                if t[4]!=u[4] and abs(t[0]-u[0])<4 and 4<abs(t[1]-u[1])<max(t[3]-t[1],u[3]-u[1]):
                    hit(1,'volume_scale',k,t,u)
            if k=='pan':
                def selected(im):
                    rgb=np.asarray(im.convert('RGB'),dtype=int)
                    return (rgb[:,:,2]>150)&(rgb[:,:,0]<90)&(rgb[:,:,1]>60)&(rgb[:,:,1]<145)&(rgb[:,:,2]-rgb[:,:,1]>65)
                with Image.open(root/'pan.jpg') as pic,Image.open(root/'zoom.jpg') as old:
                    blue=selected(pic)&~selected(old)
                covered=[t[4] for t in ts if 0<=t[0]<t[2]<=1280 and 0<=t[1]<t[3]<=900 and blue[t[1]:t[3],t[0]:t[2]].mean()>.20]
                if len(set(covered))>=3:hit(4,'selected',k,covered[:6])
            for t in dates:
                if t[2]>x+5 and t[0]<x+w-5 and max(x-t[0],t[2]-x-w)>3:hit(3,'cut',k,t,[x,x+w])
            for l,r in combinations(dates[:80],2):
                if l[4]!=r[4] and min(l[2],r[2])-max(l[0],r[0])>=4 and min(l[3],r[3])-max(l[1],r[1])>=4:
                    hit(1,'collision',k,l,r)
            for t in ts:
                if re.search('最高|最低|买入|区间高|区间低',t[4]) and len(t[4])<24 and t[0]<x+w-6 and t[2]>x+6 and max(x-t[0],t[2]-x-w)>7:
                    hit(7,'escaped',k,t,[x,x+w])
        else:
            for box,txt,*_ in s['pop']:
                if re.search('开盘|成交|20[0-9]{2}[-/]',txt) and max(box[2]-1280,box[3]-900,-box[0],-box[1])>6:
                    hit(4,'outside',k,box)
    from fill13 import fill
    span=fill(a)
    if span and span[1]<span[2]*.65 and span[1]-span[0]<span[2]*.60:
        hit(7,"underfill","full",span)
    return evidence
