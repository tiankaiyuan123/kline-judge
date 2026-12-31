"""Always-on checks for the chart. No model drafts, labels or sample IDs are consulted."""
from common import *
from ticks19 import inspect
import hashlib,subprocess
ROOT=D/'goal21'
def walk(page,frame,point,snap,scale,detail,desc,out):
    st=desc['states']
    controls=(A/'controls.js').read_text()
    def bounds(k):
        s=st[k]
        try:
            c=frame.evaluate(controls,s['rect'])
            s['handles']=c.get('slider')
            s['handleDates']=[t for t in c.get('spans',[]) if re.search(r'\d[-/.年月]\d',t[4])][:32]
            s['window']=c.get('zoom')
        except Exception:s['controlsUnavailable']=True
        s['ticks']=inspect(s)
        if k in ('base','leftHeld','rightHeld','peakWindow','zoom2','leave'):
            try:s['chartObjects']=frame.evaluate((D/'geometry22.js').read_text())
            except Exception:s['chartObjectsUnavailable']=True
    def shot(k):
        snap(k)
        bounds(k)
    def hover(k,x,y):
        page.mouse.move(*point(x,y),steps=9)
        page.wait_for_timeout(330)
        shot(k)
    # Keep only keyword counts, never send full page text.
    desc['visibleTerms']=frame.evaluate(r'''() => {
        const t=document.body.innerText.replace(/\s+/g,'');
        return {revenue:(t.match(/营业收入|营业总收入|营收|主营收入/g)||[]).length,
        profit:(t.match(/净利润|净利|归母利润|税后利润/g)||[]).length,
        yoy:(t.match(/同比|较上年|上年同期|YoY/gi)||[]).length,
        annualized:(t.match(/年化|复合年增长/g)||[]).length,
        years:[...new Set(t.match(/20[012]\d/g)||[])].slice(0,15)};
    }''')
    bounds('base')
    desc['initial']=dict(width=1280,height=900)
    # The still-open tooltip and the price tag after pointer exit need separate photos.
    for key,x,y in [('priceLeft',.18,.37),('priceRight',.82,.42),('volLeft',.18,.84),('volRight',.81,.84),('bottomCorner',.956,.91)]:
        hover(key,x,y)
    page.mouse.move(1,1)
    shot('beforeZoom')
    # Capture both ends while the handles are held, before transient date labels vanish.
    for i in (0,1):
        s=st['beforeZoom' if not i else 'leftUp']
        h=s.get('handles')
        if not h or len(h)<3 or not (0<h[2]<900 and 0<h[i]<1280):
            desc['handleSkip']='no reachable chart handle'
            break
        side='right' if i else 'left'
        page.mouse.move(h[i],h[2],steps=6)
        page.mouse.down()
        try:
            page.mouse.move(h[i]+(h[1-i]-h[i])*.19,h[2],steps=13)
            shot(side+'Held')
        finally:page.mouse.up()
        page.mouse.move(1,1)
        page.wait_for_timeout(300)
        shot(side+'Up')
    # Deep zoom can remove the very annotation being checked. First bring the
    # current peak close to the right-hand toolbox by adjusting the window end.
    up=st.get('rightUp',{})
    h=up.get('handles')
    if h and h[4]>h[3] and h[1]-h[0]>90:
        b=up['rect']
        labels=[t for g in up['geometry'] for t in g['text'] if b['y']<=t[1]<=b['y']+.46*b['height'] and h[3]<=t[0]<t[2]<=h[4] and len(t[4])<50 and re.search('最高|区间高|高[:： ]',t[4])]
        if labels:
            mark=min(labels,key=lambda t:t[1])
            ratio=((mark[0]+mark[2])/2-h[3])/(h[4]-h[3])
            end=h[0]+(h[1]-h[0])*ratio/.945
            if h[0]+45<end<h[4] and 0<h[2]<900:
                page.mouse.move(h[1],h[2],steps=4)
                page.mouse.down()
                try:page.mouse.move(end,h[2],steps=14)
                finally:page.mouse.up()
                page.mouse.move(1,1)
                page.wait_for_timeout(550)
                shot('peakWindow')
                detail('peakTool',*point(.88,.11))
    # Native sliders can coexist with a canvas. Drag their actual thumb and read the change.
    desc['nativeSliders']=[]
    native=frame.locator('input[type="range"]').all()[:4]
    for j,el in enumerate(native):
        facts=el.evaluate("""e=>({min:Number(e.min||0),max:Number(e.max||100),v:e.valueAsNumber,disabled:e.disabled})""")
        r=el.bounding_box()
        log=dict(index=j,initial=facts['v'],status='not reachable')
        desc['nativeSliders'].append(log)
        if not r or r['width']<70 or facts['disabled'] or facts['max']<=facts['min']:continue
        y=r['y']+r['height']/2
        q=(facts['v']-facts['min'])/(facts['max']-facts['min'])
        x=r['x']+8+q*(r['width']-16)
        if not (0<x<1280 and 0<y<900):continue
        dest=r['x']+8+(.78 if q>.5 else .22)*(r['width']-16)
        page.mouse.move(x,y,steps=6)
        page.mouse.down()
        try:
            page.mouse.move(dest,y,steps=14)
            shot('nativeHeld'+str(j))
        finally:page.mouse.up()
        page.wait_for_timeout(380)
        shot('nativeUp'+str(j))
        if el.count():
            log['after']=el.evaluate('e=>e.valueAsNumber')
            log['status']='value changed' if log['initial']!=log['after'] else 'not confirmed'
    # Force deep zoom, retain both axes, toolbox, annotations and volume panel at the same zoom.
    for n,x in enumerate([.26,.76,.58]):
        scale(3,-210,x)
        shot('zoom'+str(n))
    b=st['zoom2']['rect']
    for key,x,y in [('toolCorner',.87,.1),('priceAxis',.91,.46),('volAxis',.9,.84),('firstDate',.10,.92),('lastDate',.92,.92)]:
        detail(key,*point(x,y))
    # Zoom about a price extremum only if it is actually measurable, otherwise take the centre.
    labels=[t for g in st['zoom2']['geometry'] for t in g['text'] if b['y']<=t[1]<b['y']+b['height'] and b['x']<=t[0]<=b['x']+b['width'] and re.search('最高|最低|除息|最高价|最低价',t[4])]
    for i,t in enumerate(labels[:3]):detail('mark'+str(i),(t[0]+t[2])/2,(t[1]+t[3])/2)
    hover('cursorBefore',.26,.4)
    page.mouse.down()
    try:
        page.mouse.move(*point(.79,.47),steps=18)
        shot('selection')
    finally:page.mouse.up()
    page.wait_for_timeout(520)
    shot('release')
    hover('cursorAfter',.16,.26)
    page.mouse.move(1,1,steps=10)
    page.wait_for_timeout(720)
    shot('leave')
    scale(7,240,.56)
    shot('restore')
    # Test whether the original data are still readable after a real viewport change.
    for w in [1024,768,1280]:
        page.set_viewport_size(dict(width=w,height=900))
        page.wait_for_timeout(700)
        shot('width'+str(w))
    desc['sameAs']={}
    seen={}
    for k in st:
        sig=hashlib.sha256((out/(k+'.jpg')).read_bytes()).hexdigest()
        if sig in seen:desc['sameAs'][k]=seen[sig]
        else:seen[sig]=k
    desc['source']='coverage21'
def run(a):
    from probe18 import capture
    root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
    capture(*pkg(a,root),ROOT/a,'coverage',.5,.5)
def one(a):
    if (ROOT/a/'receipt.json').exists() and 'nativeSliders' in read(ROOT/a/'receipt.json'):return
    try:subprocess.run([sys.executable,'-B',__file__,'--one',a],check=True,timeout=118)
    except (subprocess.SubprocessError,OSError) as e:print(a,type(e).__name__,flush=True)
if __name__=='__main__':
    if sys.argv[1]=='--one':run(sys.argv[2])
    else:
        with ThreadPoolExecutor(7) as pool:
            for name in sys.argv[1:]:
                ids=read(D/'goal16'/(name+'.json'))
                list(pool.map(one,ids))
                print(name,sum((ROOT/a/'receipt.json').exists() for a in ids),len(ids),flush=True)
