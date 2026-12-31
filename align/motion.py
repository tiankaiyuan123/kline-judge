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
        snap('initial')
        for key,x,y in [('left',.055,.40),('middle',.54,.45),('right',.94,.48),('low',.57,.86)]:
            page.mouse.move(*point(x,y),steps=4)
            snap(key)
        def wheel(n):
            for _ in range(n):
                page.mouse.move(*point(.545,.45)); page.mouse.wheel(0,-170)
                page.wait_for_timeout(95)
            page.mouse.move(1,1)
        wheel(3)
        snap('zoom3')
        wheel(4)
        snap('zoom7')
        write(out/'partial.json',desc)
        for key,x,y in [('rightpan',.23,.90),('leftpan',.85,.08)]:
            page.mouse.move(*point(x,.42));page.mouse.down()
            page.mouse.move(*point(y,.42),steps=14);page.mouse.up()
            page.mouse.move(1,1);snap(key)
        b.close()
    write(out/'states.json',desc)
def extra(a):
    out=D/'motion'/a
    if (out/'states.json').exists():return
    capture(*(pkg(a) if (D/'originals'/a).exists() else svg_retry.pkg(a)),out)
if __name__=='__main__':
    import json
    from base_probe import eligible as previous
    group=sys.argv[1]
    todo={'old':lambda:list(previous()), 'pilot':lambda:read(D/'ids.json'), 'more':lambda:read(D/'extra/ids.json'),
          'dev':lambda:list(svg_retry.ids('dev')),'current':lambda:sum([list(svg_retry.rows('K',s)) for s in ('dev','validation','test')],[])}
    batch(extra,todo[group](),int(sys.argv[2]))

