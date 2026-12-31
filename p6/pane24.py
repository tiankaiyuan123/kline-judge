"""Locate a separate lower panel and test actual hit points, without presuming its contents."""
from common import *
import subprocess
ROOT=D/'pane24'
def find(s):
    b=s['rect']
    panels=[]
    for g in s['geometry']:
        if g.get('dom'):continue
        l,t,r,d=g['bounds']
        if not -2<=t-b['y']-b['height']<=50:continue
        if abs(l-b['x'])>42 or r-l<b['width']*.75 or not 35<=d-t<.55*b['height']:continue
        panels.append([l,t,r,d])
    return min(panels,key=lambda z:z[1]) if panels else None
def capture(page,f,snap,detail,desc):
    rect=find(desc['states']['base'])
    if not rect:return
    desc['panel']=rect
    if rect[3]>894:
        offset=round(rect[3]-825)
        f.evaluate('dy=>window.scrollBy(0,dy)',offset)
        page.wait_for_timeout(460)
        snap('aligned')
        rect=find(desc['states']['aligned'])
        if not rect:return
    l,t,r,d=rect
    detail('panelTicks',l+121,(t+d)/2)
    detail('panelRight',r-121,(t+d)/2)
    for k,fx in [('panelLeftHover',.19),('panelRightHover',.81)]:
        x,y=round(l+(r-l)*fx),round(t+(d-t)*.48)
        if not (0<x<1280 and 0<y<900):
            desc['actions'].append(dict(k=k,visible=False))
            continue
        page.mouse.move(x,y,steps=14)
        page.wait_for_timeout(430)
        snap(k)
        live=find(desc['states'][k])
        inside=bool(live and live[0]<x<live[2] and live[1]<y<live[3])
        hit=f.evaluate("""([x,y,l,t])=>document.elementsFromPoint(x,y).some(e=>{
            if(!e.matches('canvas,svg'))return false;
            const r=e.getBoundingClientRect();return Math.abs(l-r.x)<3&&Math.abs(t-r.y)<3
        })""",[x,y,l,t])
        desc['actions'].append(dict(k=k,xy=[x,y],inside=inside,directSurface=hit,visible=True))
    page.mouse.move(1,1)
    page.wait_for_timeout(450)
    snap('panelLeave')

def prepare(a):
    from packet21 import evidence_root
    if (ROOT/a/'receipt.json').is_file():return
    if find(read(evidence_root(a)/'receipt.json')['states']['base']):
        subprocess.run([sys.executable,'-B',__file__,'--one',a],check=True,timeout=70)
def facts(a):
    p=ROOT/a/'receipt.json'
    if not p.exists():return {}
    r=read(p);s=r['states']
    def tip(k):return [t[1] for t in s.get(k,{}).get('pop',[]) if re.search(r'收盘|成交|最高|开盘|涨跌',t[1])]
    left=tip('panelLeftHover');right=tip('panelRightHover')
    b=s['base']['rect']
    return dict(rect=r.get('panel'),oldTarget=round(b['y']+b['height']*.84),points=r['actions'],
                bothInside=len(r['actions'])==2 and all(t.get('inside') for t in r['actions']),
                bothSurface=len(r['actions'])==2 and all(t.get('directSurface') for t in r['actions']),
                readoutChanged=left!=right if left and right else None)
def attach(a,role):
    obs=facts(a)
    if not obs.get('bothInside'):return [],''
    names=['panelLeftHover','panelRightHover','panelLeave'] if role=='interaction' else ['panelTicks','panelRight']
    return [(k,ROOT/a/(k+'.jpg')) for k in names],(' 发现独立下方面板。panelTicks 和 panelRight 为下方面板两端。panelLeftHover、panelRightHover、panelLeave 为左右悬停和移出。旧 volLeft/Right 是主图下部，不能证明下方面板有无交互。先核实面板是成交量还是其他副图。DOM 无读数需再看画布和顶部读数变化。'+json.dumps(obs,ensure_ascii=False))
if __name__=='__main__':
    if sys.argv[1]=='--one':
        from probe18 import capture as play
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('id')
        root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        play(*pkg(a,root),ROOT/a,'panel',.5,.5)
    else:
        for name in sys.argv[1:]:
            ids=read(D/'goal16'/(name+'.json'))
            with ThreadPoolExecutor(5) as pool:list(pool.map(prepare,ids))
            meta={a:facts(a) for a in ids if facts(a)}
            write(D/'goal16'/('panel24-'+name+'.json'),meta)
            print(name,len(meta),sum(t['bothInside'] for t in meta.values()),sum(t['bothSurface'] for t in meta.values()),Counter(t['readoutChanged'] for t in meta.values()),flush=True)

def enabled(run,a):
    return run.startswith('coverage21-v24') or a.startswith('local-')

def supplement(run,a,role):
    if not enabled(run,a):return [],''
    prepare(a)
    from instruments24 import one,packet
    one(a)
    pane,description=attach(a,role)
    other,detail=packet(a)
    return other+pane,description+detail
