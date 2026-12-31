from visual import D,read
def fill(a):
    import numpy as np
    from PIL import Image
    root=D/'check13'/a
    s=read(root/'states.json')['states']['full']
    b=s['rect']
    x,y,w,h=[round(b[k]) for k in ('x','y','width','height')]
    if x<0 or y<0 or x+w>1280 or y+h>900 or w<500 or h<200:return
    with Image.open(root/'full.jpg') as image:
        p=np.asarray(image,dtype=int)[y+h//10:y+int(h*.95),x:x+int(w*.9)]
    red=(p[:,:,0]-p[:,:,1]>38)&(p[:,:,0]-p[:,:,2]>24)
    green=(p[:,:,1]-p[:,:,0]>32)&(p[:,:,1]-p[:,:,2]>6)
    if min(red.sum(),green.sum())<240:return
    cols=np.flatnonzero((red|green).sum(axis=0)>5)
    if len(cols)>40:return [int(cols[0]),int(cols[-1]),w]
if __name__=='__main__':
 from inspect13 import *
 for i,a in enumerate(ids):
    b=fill(a)
    if b and b[1]/b[2]<.75:print(i,b)
