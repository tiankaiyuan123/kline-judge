"""Local-only ECharts test. Uses the same offline browser restrictions as probe18."""
from common import *
import re
import os
from replay import SHELL,SCRIPT,sync_playwright,urlsplit,unquote,quote
from playwright.sync_api import Error as PlaywrightError
TOOL="()=>{\nconst out=[];\nfor (const el of document.querySelectorAll('body *')) {\n if (out.length>40)break;\n if (/svg|path|rect|line|canvas|script|style/i.test(el.localName))continue;\n const c=getComputedStyle(el);\n if (!['absolute','fixed'].includes(c.position)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;\n const b=el.getBoundingClientRect();\n if(b.width<14||b.width>660||b.height<10||b.top>=900||b.bottom<=0)continue;\n const txt=el.innerText?.trim().replace(/\\s+/g,' ').slice(0,160);\n if(!txt||!/[0-9]/.test(txt))continue;\n const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);\n let clip=[0,0,1280,900];\n for(let a=el.parentElement;a&&a!==document.body;a=a.parentElement){\n   const css=getComputedStyle(a), box=a.getBoundingClientRect();\n   if(/hidden|clip/.test(css.overflowX)){clip[0]=Math.max(clip[0],box.left);clip[2]=Math.min(clip[2],box.right)}\n   if(/hidden|clip/.test(css.overflowY)){clip[1]=Math.max(clip[1],box.top);clip[3]=Math.min(clip[3],box.bottom)}\n }\n out.push([bounds,txt,c.backgroundColor,clip.map(Math.round),c.opacity]);\n}\nreturn out\n}\n"
def capture(ws,name,out,focus=False):
    action='series'
    ws=ws.resolve()
    q='blind'
    out.mkdir(exist_ok=True,parents=True)
    desc={'question':q,'files':[],'errors':[],'blocked':[],'states':{},'actions':[]}
    def serve(route):
        u=urlsplit(route.request.url)
        rel=unquote(u.path).lstrip('/')
        f=(ws/rel).resolve()
        if rel.startswith('app/') and not f.is_file() and (ws/rel[4:]).is_file():
            f=(ws/rel[4:]).resolve()
            desc.setdefault('workspace_alias',[]).append(rel)
        if u.scheme=='https' and u.netloc=='artifact.invalid' and f.is_relative_to(ws) and f.is_file() and (rel==name or f.suffix.lower() in ('.js','.css','.png','.jpg','.webp','.svg','.woff2','.json','.mjs')):
            if rel not in desc['files']:desc['files'].append(rel)
            route.fulfill(path=f,headers={'Access-Control-Allow-Origin':'*','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline' https://artifact.invalid; style-src 'unsafe-inline' https://artifact.invalid; img-src data: https://artifact.invalid; font-src data: https://artifact.invalid; connect-src https://artifact.invalid; base-uri 'none'; form-action 'none'"})
        else:
            if len(desc['blocked'])<10:desc['blocked'].append(u.path[-70:])
            route.abort()
    def open_page(width):
        page=b.new_page(device_scale_factor=2 if action=='labels' else 1,viewport={'width':width,'height':900},offline=True,service_workers='block',accept_downloads=False)
        page.add_init_script(script=SCRIPT+(N/'geometry.js').read_text()+(N/'svg.js').read_text())
        if action=='ink':page.add_init_script(script=(D/'ink23.js').read_text())
        page.set_default_timeout(4200)
        page.on('pageerror',lambda e:desc['errors'].append(type(e).__name__))
        page.on('popup',lambda p:p.close())
        page.route('**/*',serve)
        page.set_content('<style>*{margin:0}iframe{width:100vw;height:100vh;border:0;display:block}</style><iframe sandbox="allow-scripts"></iframe>')
        f=page.frames[1]
        f.goto('https://artifact.invalid/'+quote(name),timeout=15000)
        page.wait_for_timeout(920)
        return page,f

    def snap(key):
        page.wait_for_timeout(250)
        from safe import cleaned
        geometry,skipped=cleaned(f.evaluate('window.__probe()'))
        desc['states'][key]=dict(rect=plot.bounding_box(),geometry=geometry,skipped=skipped,width=f.evaluate('document.documentElement.scrollWidth'),pop=f.evaluate(TOOL))
        page.screenshot(path=out/(key+'.jpg'),quality=84)
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=SHELL,args=['--disable-dev-shm-usage'])
        page,f=open_page(1280)
        plots=f.locator('canvas,svg').all()[:90]
        if not plots: raise ValueError('lost surface')
        def visible_area(p):
            return p.evaluate('e=>{const r=e.getBoundingClientRect();return e.checkVisibility({opacityProperty:true,visibilityProperty:true})?Math.max(0,Math.min(innerWidth,r.right)-Math.max(0,r.left))*Math.max(0,Math.min(innerHeight,r.bottom)-Math.max(0,r.top)):0}')
        plot=max(plots,key=visible_area)
        if visible_area(plot)<=0:
            plot=max(plots,key=lambda p:p.evaluate('e=>e.checkVisibility()?e.clientWidth*e.clientHeight:0'))
            if not plot.evaluate('e=>e.checkVisibility()'): raise ValueError('no visible plot')
        def center():
            plot.evaluate('e=>e.scrollIntoView({block:"center"})')
            page.wait_for_timeout(175)
            return plot.bounding_box()
        box=center()
        def point(x,y):return (max(1,min(1278,box['x']+x*box['width'])),max(1,min(898,box['y']+y*box['height'])))
        def hover(x,y):
            pos=point(x,y)
            page.mouse.move(*pos,steps=5)
            page.wait_for_timeout(430)
            return pos
        def scale(n,delta,x=.5):
            hover(x,.4)
            for _ in range(n):
                page.mouse.wheel(0,delta);page.wait_for_timeout(120)
            page.mouse.move(1,1)
            page.wait_for_timeout(550)
        script=(D/'bars25.js').read_text()
        def sample(key):
            nonlocal box
            box=center()
            page.wait_for_timeout(320)
            series=f.evaluate(script)
            if not series:return False
            snap(key)
            desc['states'][key]['layers']=series
            return True
        if sample('base') and focus:
            # Re-centre near the lowest marker after each zoom. Its location can drift.
            def target(key):
                marks=[]
                for layer in desc['states'][key]['layers']:
                    x0,y0,x1,y1=layer['region']
                    if not any(s['type']=='bar' for s in layer['series']):continue
                    for bounds,txt,role in layer['labels']:
                        if role=='markPoint' and bounds[1]>y0+.4*(y1-y0):
                            marks.append((bounds[3],(bounds[0]+bounds[2])/2))
                return max(marks)[1] if marks else None
            px=target('base')
            for n in range(8):
                if px is None:break
                scale(6,-180,max(.06,min(.94,(px-box['x'])/box['width'])))
                key='focus'+str(n)
                if not sample(key):break
                px=target(key)
        elif desc['states']:
            for i,(x,n) in enumerate([(.5,2),(.32,3),(.75,4)]):
                scale(n,-135,x)
                sample('in'+str(i))
            scale(12,310)
            sample('reset')
            for width in [1440,1024]:
                page.set_viewport_size(dict(width=width,height=900))
                page.wait_for_timeout(850)
                if not sample('width'+str(width)):continue
                h=f.evaluate((A/'controls.js').read_text(),box).get('slider')
                if not h or not 0<h[2]<900:continue
                for j in range(2):
                    if not 0<h[j]<width:continue
                    page.mouse.move(h[j],h[2],steps=7)
                    page.mouse.down()
                    try:
                        page.mouse.move(h[j]+(2 if j==0 else -2),h[2],steps=2)
                        sample('held'+str(j)+'w'+str(width))
                    finally:page.mouse.up()
                    page.mouse.move(1,1)
        b.close()
    write(out/'receipt.json',desc)

def one(a):
    if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('invalid id')
    dest=D/'series25'/a
    if not (dest/'receipt.json').exists():
        root=next(r for r in (D,N,C,A,H/'precision') if (r/'probes'/a/'result.json').exists())
        capture(*pkg(a,root),dest)
if __name__=='__main__':
    import subprocess
    if sys.argv[1]=='--one':one(sys.argv[2])
    else:
        from packet21 import evidence_root
        def attempt(a):
            p=evidence_root(a)/'receipt.json'
            if p.exists() and read(p)['states']['base'].get('chartObjects')==[]:return
            subprocess.run([sys.executable,'-B',__file__,'--one',a],check=True,timeout=85)
        for group in sys.argv[1:]:
            ids=read(D/'goal16'/(group+'.json'))
            with ThreadPoolExecutor(6) as pool:
                tasks={pool.submit(attempt,a):a for a in ids}
                for t in as_completed(tasks):
                    if t.exception():print(tasks[t],t.exception(),flush=True)
            print(group,len(ids),sum((D/'series25'/a/'receipt.json').exists() for a in ids),flush=True)
