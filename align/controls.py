from prepare import *
DEEP="({x,y,width,height})=>{\n const collect = [];\n for(const svg of document.querySelectorAll('svg')){\n   const s=svg.getBoundingClientRect();\n   if(s.width<195||s.height<70||s.top>900||s.bottom<0)continue;\n   for(const e of svg.querySelectorAll('rect,path')){\n     const r=e.getBoundingClientRect(),style=getComputedStyle(e);\n     if(style.fill==='none'||style.fillOpacity<0.4||style.opacity<.5||!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue\n     if(r.width>=35&&r.width<=400&&r.height>=10&&r.height<=120)collect.push([r.left,r.top,r.right,r.bottom].map(Math.round))\n   }\n }\n let slider=null, ech=false, spans=[],zoom=null\n if(window.echarts&&echarts.getInstanceByDom){\n for(const el of document.querySelectorAll('[_echarts_instance_]')){\n  const b=el.getBoundingClientRect();if(Math.abs(b.top-y)>12||Math.abs(b.width-width)>20)continue;\n  const chart=echarts.getInstanceByDom(el);if(!chart)continue;\n  ech=true;\n  const model=chart.getModel()\n  model.eachComponent('dataZoom',z=>{\n   if(z.subType!=='slider'||z.get('show')===false)return;\n   const view=chart.getViewOfComponentModel(z), grp=view._sliderGroup||view._displayables?.sliderGroup\n   if(!grp||!grp.transform||!view._size||!view._handleEnds)return;\n   const [a,c,d,e,f,g]=grp.transform,[w,h]=view._size;\n   if(!a||!w)return;\n   const ends=view._handleEnds.map(v=>Math.round(b.left+f+a*v+d*h*.5))\n   slider=[...ends,Math.round(b.top+g+e*h*.5),Math.round(b.left+f),Math.round(b.left+f+a*w)];\n   zoom=[z.get('start'),z.get('end')]\n  })\n  for (const v of chart.getZr().storage.getDisplayList()){\n    if(v.ignore||v.invisible||v.type!=='tspan')continue\n    const r=v.getBoundingRect().clone();if(v.transform)r.applyTransform(v.transform);\n    if(r.y<b.height*.79)continue\n    spans.push([Math.round(r.x),Math.round(r.y),Math.round(r.x+r.width),Math.round(r.y+r.height),String(v.style.text).slice(0,40)])\n  }\n }\n }\n return {collect:collect.slice(0,60),slider,spans:spans.slice(-50),ech,zoom}\n}\n"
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
        def evidence(label):
            page.wait_for_timeout(175)
            desc['states'][label]=f.evaluate(DEEP,box)
        evidence('start')
        info=desc['states']['start']
        desc['rect']=box
        if info['slider']:
            left,right,y,low,high=info['slider']
            for s,x,target in [('left',left,low+1),('right',right,high-1)]:
                if not 0<=x<1280 or not 0<=y<900:continue
                page.mouse.move(x,y,steps=4)
                evidence(s)
                page.mouse.down()
                page.mouse.move(target,y,steps=8)
                evidence(s+'drag')
                page.screenshot(path=out/(s+'.jpg'),quality=85)
                page.mouse.up()
        b.close()
    write(out/'states.json',desc)
def deep(a):
    out=D/'control'/a
    if (out/'states.json').exists():return
    st=read(D/'motion'/a/'states.json')['states']['initial']
    svg=any(x.get('svg') for x in st['geometry'])
    path,name=pkg(a) if (D/'originals'/a).exists() else svg_retry.pkg(a)
    meta=(path/name).read_text(errors='ignore')
    if not svg and 'echarts' not in meta.lower():
        write(out/'states.json',dict(states={},not_applicable=True));return
    capture(path,name,out)
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    import time
    done=set()
    with ThreadPoolExecutor(6) as pool:
        def work(a):
            try:deep(a)
            except Exception as e:print('miss',a,type(e).__name__,str(e)[:90],flush=True)
        for _ in range(500):
            todo=[q.parent.name for q in (D/'motion').glob('*/states.json') if q.parent.name not in done]
            if todo:
                print('probes',len(done),len(todo),flush=True)
                done.update(todo)
                list(pool.map(work,todo))
            if ('once' in sys.argv) or all((D/i/'ids.json').exists() for i in ('large','addon')) and len(done)>=145+sum(len(read(D/i/'ids.json')) for i in ('.','extra','large','addon')):break
            time.sleep(3)
