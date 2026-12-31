"""Fresh, wheel-free drag and sweep to distinguish page scroll from chart interaction."""
from common import *
import subprocess
ROOT=D/'drag22'
def inspect(page,center,snap,desc):
    def move(k,x,y):
        b=center()
        px=b['x']+x*b['width']; py=b['y']+y*b['height']
        if not (0<px<1280 and 0<py<900):
            desc['actions'].append([k,None])
            return False
        page.mouse.move(px,py,steps=14)
        page.wait_for_timeout(410)
        snap(k)
        desc['actions'].append([k,[round(px),round(py)]])
        return True
    move('lowLeft',.14,.59)
    move('highRight',.82,.15)
    if move('dragStart',.24,.35):
        page.mouse.down()
        try:
            b=desc['states']['dragStart']['rect']
            tx=b['x']+.74*b['width'];ty=b['y']+.35*b['height']
            if 0<tx<1280 and 0<ty<900:
                page.mouse.move(tx,ty,steps=22)
                snap('held')
                desc['actions'].append(['held',[round(tx),round(ty)]])
        finally:page.mouse.up()
        page.wait_for_timeout(650)
        snap('dropped')
    move('newHover',.61,.48)
    page.mouse.move(1,1,steps=12)
    page.wait_for_timeout(610)
    snap('cleared')
def one(a):
    if (ROOT/a/'receipt.json').is_file():return
    subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=70,check=True)
def evidence(a):
    from packet21 import evidence_root
    root=ROOT/a
    trace=read(root/'receipt.json')
    st=trace['states']
    old=read(evidence_root(a)/'receipt.json')['states']
    shift=round(old['cursorBefore']['rect']['y']-old['base']['rect']['y'])
    tips={};readouts={}
    for k,s in st.items():
        for rect,t,*_ in s.get('pop',[]):
            if rect[3]-rect[1]>35 and re.search('收盘|开盘|最高|收 |开 |成交量',t):
                tips[k]=rect;readouts[k]=t
                break
    left=tips.get('lowLeft');right=tips.get('highRight')
    flat=bool(left and right and abs(left[1]-right[1])<3 and abs(left[0]-right[0])>50)
    held=bool('dragStart' in tips and readouts['dragStart']==readouts.get('dropped'))
    changed=bool('newHover' in tips and readouts.get('newHover')!=readouts.get('dropped'))
    steer=abs(shift)>30 or flat or held or 'cleared' in tips
    frames=[(k,root/(k+'.jpg')) for k in st if k!='base']
    facts=dict(priorScrollY=shift,positions=trace['actions'],popup=tips,startReadoutStillAtDrop=held,changedOnNextHover=changed)
    return steer,frames,facts
if __name__=='__main__':
    if sys.argv[1]=='--one':
        from probe18 import capture
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('bad id')
        package=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        capture(*pkg(a,package),ROOT/a,'fresh_drag',.5,.5)
    else:
        for name in sys.argv[1:]:
            ids=read(D/'goal16'/(name+'.json'))
            with ThreadPoolExecutor(6) as pool:list(pool.map(one,ids))
            print(name,len(ids),flush=True)
