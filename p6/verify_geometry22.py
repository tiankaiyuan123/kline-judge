"""Only physical intersections. Measured CSS pixels, no labels from human review."""
import re
from itertools import combinations

def intersection(a,b):
    return [min(a[i+2],b[i+2])-max(a[i],b[i]) for i in range(2)]

def detect(states):
    found={}
    for name in ('base','peakWindow','zoom0','zoom1','zoom2','leave','restore'):
        s=states.get(name,{})
        for chart in s.get('chartObjects',[]):
            tools=[p['spot'] for p in chart['props'] if p['role']=='toolbox' and p['type']=='path']
            for t in chart['props']:
                if t['type']!='tspan' or not re.search(r'最高|最低|区间[高低]',t['label']):continue
                a=t['spot']
                for b in tools:
                    dx,dy=intersection(a,b)
                    if dx>=5 and dy>=max(4,(a[3]-a[1])*.3):
                        found.setdefault('element_overlay',dict(frame=name,boxes=[a,b],pixels=[dx,dy],reason='极值文字与工具按钮相交'))
        if not s or name=='peakWindow':continue
        r=s['rect']; x,y,w,h=[r[k] for k in ('x','y','width','height')]
        labels=[v for g in s['geometry'] for v in g['text'] if re.fullmatch(r'\d+(?:\.\d+)?',v[4]) and
                x<=v[0]<v[2]<=x+w and y<=v[1]<v[3]<=y+h and (v[0]<x+.15*w or v[2]>x+.85*w)]
        for a,b in combinations(labels[:110],2):
            if a[4]==b[4] or '.' not in a[4]+b[4]:continue
            dx,dy=intersection(a,b)
            if dx>=max(4,.4*min(t[2]-t[0] for t in (a,b))) and dy>=max(5,.5*min(t[3]-t[1] for t in (a,b))):
                found.setdefault('axis_text_overlap',dict(frame=name,boxes=[a,b],pixels=[dx,dy],reason='轴侧两个不同数字重叠'))
    return found
