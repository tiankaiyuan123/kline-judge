from common import D,N,A,C,H
import re
import os
from prepare import *
from common import D,N,A,C,H
from replay import SHELL,SCRIPT,sync_playwright,urlsplit,unquote,quote
from playwright.sync_api import Error as PlaywrightError
TOOL="()=>{\nconst out=[];\nfor (const el of document.querySelectorAll('body *')) {\n if (out.length>40)break;\n if (/svg|path|rect|line|canvas|script|style/i.test(el.localName))continue;\n const c=getComputedStyle(el);\n if (!['absolute','fixed'].includes(c.position)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;\n const b=el.getBoundingClientRect();\n if(b.width<14||b.width>660||b.height<10||b.top>=900||b.bottom<=0)continue;\n const txt=el.innerText?.trim().replace(/\\s+/g,' ').slice(0,160);\n if(!txt||!/[0-9]/.test(txt))continue;\n const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);\n let clip=[0,0,1280,900];\n for(let a=el.parentElement;a&&a!==document.body;a=a.parentElement){\n   const css=getComputedStyle(a), box=a.getBoundingClientRect();\n   if(/hidden|clip/.test(css.overflowX)){clip[0]=Math.max(clip[0],box.left);clip[2]=Math.min(clip[2],box.right)}\n   if(/hidden|clip/.test(css.overflowY)){clip[1]=Math.max(clip[1],box.top);clip[3]=Math.min(clip[3],box.bottom)}\n }\n out.push([bounds,txt,c.backgroundColor,clip.map(Math.round),c.opacity]);\n}\nreturn out\n}\n"
def capture(ws,name,out,action,fx,fy,steps=None):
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
        chart_js=(D/'chart15.js').read_text()
        def record(k):
            nonlocal box
            box=center()
            snap(k)
            try:
                c=f.evaluate(chart_js)
                desc['states'][k]['markets']=[dict(bars=len(series['bars']),invalid=len(series['invalid']),errors=len(series['errors']),sample=series['bars'][:1],zoom=ch['zoom']) for ch in c for series in ch['series'] if series.get('bars')]
            except PlaywrightError:desc['states'][k]['chart_error']=True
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
        def pan(x):
            hover(.5,.45)
            page.mouse.down()
            page.mouse.move(*point(x,.45),steps=7)
            record('dragging')
            page.mouse.up()
            page.wait_for_timeout(600)
            record('released')
        def detail(k,x,y):
            w,h=480,320
            l=max(0,min(1280-w,round(x-w/2)));t=max(0,min(900-h,round(y-h/2)))
            page.screenshot(path=out/(k+'.jpg'),quality=98,clip=dict(x=l,y=t,width=w,height=h))
            desc.setdefault('clips',{})[k]=[l,t,w,h]
        record('base')
        if action=='coverage':
            from walk21 import walk
            walk(page,f,point,snap,scale,detail,desc,out)
        elif action=='instruments':
            from instruments24 import scan
            scan(page,f,center,snap,desc,out)
        elif action=='panel':
            from pane24 import capture as capture_panel
            capture_panel(page,f,snap,detail,desc)
        elif action=='ink':
            from ink23 import observe
            observe(f,desc,detail)
        elif action=='boundary':
            from boundary23 import capture as record_boundary
            record_boundary(page,f,center,snap,desc)
        elif action=='labels':
            from labels22 import capture_labels
            capture_labels(page,desc,out)
        elif action=='fresh_drag':
            from drag22 import inspect
            inspect(page,center,snap,desc)
        elif action=='free':
            from free19 import explore
            desc['actions']=explore(page,steps,snap)
        elif action=='tour':
            for i,(x,y) in enumerate([(.055,.23),(.49,.60),(.954,.83),(.32,.88),(.69,.26)]):
                hover(x,y)
                snap('point'+str(i))
            scale(4,-180,.27)
            record('zoom')
            pan(.84)
            for i,width in enumerate((1024,768,1440,1280)):
                page.set_viewport_size(dict(width=width,height=900))
                page.wait_for_timeout(800)
                record('resize'+str(width))
                hover(.75,.77)
                snap('resizeHover'+str(width))
            scale(8,240,.5)
            record('zoomOut')
            page.mouse.dblclick(*point(.50,.42))
            page.wait_for_timeout(580)
            record('doubleClick')
        elif action in ('detail','zoom_detail','read_price'):
            if action=='zoom_detail':
                scale(4,-180,fx)
                record('zoom')
            pos=point(fx,fy)
            detail('detail',*pos)
            hover(fx,fy)
            record('active')
            detail('readout',*pos)
            hover(.86 if fx<.5 else .14,fy)
            record('other')
        elif action=='pan_edge':
            scale(6,-180,fx)
            record('zoom')
            pan(.09 if fx<.5 else .91)
            detail('detail',*point(fx,fy))
        elif action=='resize':
            scale(3,-180,fx)
            for width in (980,390,1280):
                page.set_viewport_size(dict(width=width,height=900))
                page.wait_for_timeout(850)
                record('width'+str(width))
        elif action=='range':
            options=f.locator('button,[role=button],a').filter(has_text=re.compile(r'^\s*(?:近|最近)?(?:[0-9一二三四五六七八九十]+\s*(?:个)?(?:交易)?(?:日|天|月|年)|半年|全部(?:[0-9]+日)?|所有|全区间|[0-9]+[DMY]|ALL)\s*$',re.I))
            choices=[el for el in options.all()[:12] if el.is_visible()]
            if choices:
                for i,el in enumerate([choices[min(int(fx*len(choices)),len(choices)-1)],choices[-1]]):
                    title=el.inner_text().strip()
                    el.click(timeout=1600)
                    page.mouse.move(1,1)
                    page.wait_for_timeout(720)
                    record('window'+str(i));desc['actions'].append(['button',title[:18]])
            else:
                info=f.evaluate((A/'controls.js').read_text(),box)
                if info.get('slider'):
                    s=info['slider'];j=int(fx>.5)
                    page.mouse.move(s[j],s[2]);page.mouse.down()
                    page.mouse.move(s[j]+.32*(s[1-j]-s[j]),s[2],steps=10)
                    snap('held');page.mouse.up()
                    page.wait_for_timeout(700);record('changed')
                    desc['actions'].append(['slider',info['zoom'],f.evaluate((A/'controls.js').read_text(),box)['zoom']])
                else:desc['unavailable']=True
        else:raise ValueError('unsupported')
        b.close()
    write(out/'receipt.json',dict(**desc,action=action,xy=[fx,fy]))
if __name__=='__main__':
    from common import *
    import subprocess
    G=D/'goal18'
    def run(a):
        if (G/a/'tour'/'receipt.json').exists():return
        try:subprocess.run([sys.executable,'-B',__file__,'--one',a,'tour','50','50'],timeout=74,check=True)
        except subprocess.SubprocessError as e:print(a,type(e).__name__,flush=True)
    if sys.argv[1]=='--one':
        a,op,x,y=sys.argv[2:]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a) or not re.fullmatch('[a-z_]+',op) or not all(v.isdigit() and 0<=int(v)<=100 for v in (x,y)):raise ValueError('invalid request')
        root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        capture(*pkg(a,root),G/a/('tour' if op=='tour' else f'{op}_{x}_{y}'),op,int(x)/100,int(y)/100)
    else:
        with ThreadPoolExecutor(8) as pool:
            for name in sys.argv[1:]:
                list(pool.map(run,read(D/'goal16'/(name+'.json'))))
                print(name,'done',flush=True)
