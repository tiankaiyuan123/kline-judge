from prepare import *
from replay import SHELL,SCRIPT,sync_playwright,urlsplit,unquote,quote
from playwright.sync_api import Error as PlaywrightError
TOOL="()=>{\nconst out=[];\nfor (const el of document.querySelectorAll('body *')) {\n if (out.length>40)break;\n if (/svg|path|rect|line|canvas|script|style/i.test(el.localName))continue;\n const c=getComputedStyle(el);\n if (!['absolute','fixed'].includes(c.position)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;\n const b=el.getBoundingClientRect();\n if(b.width<14||b.width>660||b.height<10||b.top>=900||b.bottom<=0)continue;\n const txt=el.innerText?.trim().replace(/\\s+/g,' ').slice(0,160);\n if(!txt||!/[0-9]/.test(txt))continue;\n const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);\n let clip=[0,0,1280,900];\n for(let a=el.parentElement;a&&a!==document.body;a=a.parentElement){\n   const css=getComputedStyle(a), box=a.getBoundingClientRect();\n   if(/hidden|clip/.test(css.overflowX)){clip[0]=Math.max(clip[0],box.left);clip[2]=Math.min(clip[2],box.right)}\n   if(/hidden|clip/.test(css.overflowY)){clip[1]=Math.max(clip[1],box.top);clip[3]=Math.min(clip[3],box.bottom)}\n }\n out.push([bounds,txt,c.backgroundColor,clip.map(Math.round),c.opacity]);\n}\nreturn out\n}\n"
def capture(ws,name,out):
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
        plot=max(plots,key=lambda p:p.evaluate('e=>e.getBoundingClientRect().width*e.getBoundingClientRect().height'))
        def center():
            plot.evaluate('e=>e.scrollIntoView({block:"center"})')
            page.wait_for_timeout(175)
            return plot.bounding_box()
        box=center()
        def point(x,y):return (max(1,min(1278,box['x']+x*box['width'])),max(1,min(898,box['y']+y*box['height'])))
        import re
        for name,rx in [('month',r'^(?:近|最近)?(?:一|1)(?:个)?月$|^1[Mm]$'),('quarter',r'^(?:近|最近)?(?:三|3)(?:个)?月$|^3[Mm]$'),('all',r'^(?:全部(?:数据|区间|K线)?|全区间|全部显示|所有|全量|ALL)$')]:
            for el in f.get_by_text(re.compile(rx)).all()[:5]:
                if not el.is_visible():continue
                try:
                    el.click(timeout=950)
                    page.wait_for_timeout(500)
                    box=center()
                    page.mouse.move(1,1)
                    snap(name)
                    break
                except PlaywrightError:pass
        for name,x,y in [('edge',.977,.42),('edge2',.91,.42),('vol',.52,.78),('vol2',.64,.87)]:
            page.mouse.move(*point(x,y),steps=4)
            snap(name)
        b.close()
    write(out/'states.json',desc)
