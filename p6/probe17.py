from common import D,N,A,C,H
import re
import os
from prepare import *
from replay import SHELL,SCRIPT,sync_playwright,urlsplit,unquote,quote
from playwright.sync_api import Error as PlaywrightError
TOOL="()=>{\nconst out=[];\nfor (const el of document.querySelectorAll('body *')) {\n if (out.length>40)break;\n if (/svg|path|rect|line|canvas|script|style/i.test(el.localName))continue;\n const c=getComputedStyle(el);\n if (!['absolute','fixed'].includes(c.position)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;\n const b=el.getBoundingClientRect();\n if(b.width<14||b.width>660||b.height<10||b.top>=900||b.bottom<=0)continue;\n const txt=el.innerText?.trim().replace(/\\s+/g,' ').slice(0,160);\n if(!txt||!/[0-9]/.test(txt))continue;\n const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);\n let clip=[0,0,1280,900];\n for(let a=el.parentElement;a&&a!==document.body;a=a.parentElement){\n   const css=getComputedStyle(a), box=a.getBoundingClientRect();\n   if(/hidden|clip/.test(css.overflowX)){clip[0]=Math.max(clip[0],box.left);clip[2]=Math.min(clip[2],box.right)}\n   if(/hidden|clip/.test(css.overflowY)){clip[1]=Math.max(clip[1],box.top);clip[3]=Math.min(clip[3],box.bottom)}\n }\n out.push([bounds,txt,c.backgroundColor,clip.map(Math.round),c.opacity]);\n}\nreturn out\n}\n"
def capture(ws,name,out,action):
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
        page=b.new_page(viewport={'width':width,'height':900},offline=True,service_workers='block',accept_downloads=False)
        page.add_init_script(script=SCRIPT+(N/'geometry.js').read_text()+(N/'svg.js').read_text())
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
        info=plot.evaluate("""el=>{
            const rect=el.getBoundingClientRect()
            const surface=Array.from(document.querySelectorAll('canvas,svg')).filter(e=>e.checkVisibility() && e.clientWidth>=140 && e.clientHeight>=65)
            const canvas=surface.filter(e=>e.localName=='canvas').map(e=>[e.width,e.height,e.clientWidth,e.clientHeight])
            let axes=[]
            for(const e of document.querySelectorAll('svg text')){
                const b=e.getBoundingClientRect(),v=e.textContent.trim()
                if(b.height>2*b.width && b.height>=30 && /[价股元量手复权]/.test(v))axes.push([b.left,b.top,b.width,b.height].map(Math.round))
            }
            const tables=Array.from(document.querySelectorAll('table')).filter(t=>t.checkVisibility()).map(t=>[t.rows.length,t.rows[0]?.cells.length,t.scrollWidth,t.clientWidth])
            const extras=surface.map(e=>[e.clientWidth,e.clientHeight])
            return {canvas,axes,tables,extras,dpr:devicePixelRatio}
        }""")
        page.mouse.move(1,1)
        snap('overview')
        def region(k,l,t,w,h):
            left=max(0,round(l));top=max(0,round(t))
            width=min(1280-left,round(w));height=min(900-top,round(h))
            if min(width,height)<20:return
            area=dict(x=left,y=top,width=width,height=height)
            page.screenshot(path=out/(k+'.jpg'),quality=96,clip=area)
            info.setdefault('regions',{})[k]=area
        x,y,w,h=[box[v] for v in ('x','y','width','height')]
        region('rightDetail',x+w*.70,y,w*.30,h)
        region('bottomDetail',x,y+h*.60,w,h*.40)
        for j,(fx,fy) in enumerate([(.04,.33),(.965,.5),(.08,.81),(.93,.81)]):
            page.mouse.move(*point(fx,fy),steps=8)
            page.wait_for_timeout(500)
            snap('hover'+str(j))
        page.mouse.move(1,1)
        page.wait_for_timeout(300)
        for i,fx in enumerate((.15,.53,.86)):
            page.mouse.move(*point(fx,.41))
            for j in range(3):
                page.mouse.wheel(0,-230)
                page.wait_for_timeout(135)
            page.mouse.move(1,1)
            page.wait_for_timeout(550)
            box=center()
            snap('scale'+str(i))
            page.mouse.move(*point(.5,.42))
            page.mouse.down()
            page.mouse.move(*point(.12 if i%2==0 else .90,.42),steps=9)
            page.wait_for_timeout(210)
            snap('held'+str(i))
            page.mouse.up()
            page.mouse.move(1,1)
            page.wait_for_timeout(600)
            snap('released'+str(i))
        b.close()
    write(out/'evidence.json',dict(meta=info,states=desc['states']))

if __name__=='__main__':
    from common import *
    import subprocess
    G=D/'goal16'
    def run(a):
        if (G/'capture17'/a/'evidence.json').exists():return
        try:subprocess.run([sys.executable,'-B',__file__,'--one',a],timeout=68,check=True)
        except subprocess.SubprocessError as e:print(a,type(e).__name__,flush=True)
    if sys.argv[1]=='--one':
        a=sys.argv[2]
        if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('id')
        root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
        capture(*pkg(a,root),G/'capture17'/a,'multistate')
    else:
        with ThreadPoolExecutor(9) as pool:
            for name in sys.argv[1:]:
                list(pool.map(run,read(G/(name+'.json'))))
                print(name,'done',flush=True)
