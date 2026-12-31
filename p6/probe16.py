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
        snap('before')
        def waitshot(k):
            page.wait_for_timeout(500)
            snap(k)
        if action=='tips':
            page.set_viewport_size({'width':1100,'height':720})
            page.wait_for_timeout(650)
            box=center()
            for i,(x,y) in enumerate([(.12,.29),(.91,.29),(.16,.8),(.88,.8),(.50,.89),(.76,.65)]):
                page.mouse.move(*point(x,y),steps=3)
                page.wait_for_timeout(200)
                snap('tip'+str(i))
        elif action=='follow_extrema':
            from safe import cleaned
            log=[]
            def inspect(k):
                page.wait_for_timeout(215)
                geo,_=cleaned(f.evaluate('window.__probe()'))
                left=box['x'];right=left+box['width']
                labels=[t[:5] for g in geo for t in g['text'] if box['y']<t[1]<box['y']+box['height'] and re.search(r"\d",t[4]) and re.search('最高|最低|区间高|区间低|高[:： ]|低[:： ]',t[4])]
                cut=[t for t in labels if t[0]<right-8 and t[2]>left+8 and max(left-t[0],t[2]-right)>5]
                log.append(dict(frame=k,bounds=[left,right],labels=labels,cut=cut))
                if cut:
                    page.wait_for_timeout(380)
                    snap(k)
                    visible=[t[:5] for g in desc['states'][k]['geometry'] for t in g['text']]
                    log[-1]['stable']=[t for t in cut if t in visible]
                    return bool(log[-1]['stable'])
                return False
            for i in range(8):
                page.mouse.move(*point(.56,.42))
                page.mouse.wheel(0,-150)
                page.mouse.move(1,1)
                if inspect('wheel'+str(i)):break
            else:
                for i,direction in enumerate([1]*9+[-1]*18):
                    page.mouse.move(*point(.5,.42))
                    page.mouse.down()
                    page.mouse.move(*point(.50+direction*.093,.42),steps=3)
                    page.mouse.up()
                    page.mouse.move(1,1)
                    if inspect('pan'+str(i)):break
            write(out/'trace.json',log)
        elif action=='narrow':
            page.mouse.move(*point(.72,.4))
            page.mouse.wheel(0,-240)
            for w in (390,720):
                page.set_viewport_size(dict(width=w,height=900))
                page.wait_for_timeout(650)
                box=center()
                waitshot('after'+str(w))
        elif action=='hover_sweep':
            for i,(x,y) in enumerate([(.07,.53),(.94,.44),(.12,.84),(.93,.83)]):
                page.mouse.move(*point(x,y),steps=6)
                waitshot('sweep'+str(i))
        elif action=='window_switch':
            options=f.locator('button,[role=button],a').filter(has_text=re.compile('^\\s*(?:近|最近)?(?:[0-9一二三四五六七八九十]+\\s*(?:个)?(?:交易)?(?:日|天|月|年)|半年|全部(?:[0-9]+日)?|所有|全区间|[0-9]+[DMY]|ALL)\\s*$',re.I))
            for i,el in enumerate(options.all()[:6]):
                if not el.is_visible():continue
                title=el.inner_text().strip()[:18]
                el.click(timeout=1500)
                desc.setdefault('buttons',{})['window'+str(i)]=title
                page.mouse.move(1,1)
                box=center()
                waitshot('window'+str(i))
        elif action=='drag_handles':
            for j in (0,1):
                info=f.evaluate((A/'controls.js').read_text(),box)
                s=info.get('slider')
                if not s:break
                x,y=s[j],s[2]
                page.mouse.move(x,y)
                page.mouse.down()
                page.mouse.move(x+.27*(s[1-j]-x),y,steps=10)
                snap('drag'+str(j))
                page.mouse.up()
                desc['actions'].append([info['zoom'],f.evaluate((A/'controls.js').read_text(),box)['zoom']])
                waitshot('release'+str(j))
        elif action in ('axis_scan','edge_zoom'):
            for i,x in enumerate([.12,.92]):
                page.mouse.move(*point(x,.46))
                for _ in range(4):
                    page.mouse.wheel(0,230 if i and action=='axis_scan' else -180)
                    page.wait_for_timeout(140)
                page.mouse.move(1,1)
                box=center()
                waitshot('edge'+str(i))
        else:raise ValueError('unknown action')
        b.close()
    write(out/'states.json',desc)

if __name__=='__main__':
    import sys
    from common import pkg,D,N,C,A,H,re
    a,action=sys.argv[1:]
    if not re.fullmatch('[A-Za-z0-9_-]+',a) or not re.fullmatch('[a-z_]+',action):raise ValueError('path')
    root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
    capture(*pkg(a,root),D/'goal16'/'reprobe'/a/action,action)
