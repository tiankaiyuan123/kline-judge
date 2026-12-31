"""Fresh offline browser captures for reference review, independent of judge verdicts."""
from api import ROOT as H,read,write
import sys, re, csv, json, time, traceback
from urllib.parse import unquote, quote, urlsplit
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(H/'engine/browser'))
sys.path.insert(0,str(H/'calibration'))
from playwright.sync_api import sync_playwright
from instrument import SCRIPT,frames

import os
SHELL=os.environ.get('KLINE_CHROMIUM') or None
def capture(ws,name,out,operations,alternate=False):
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
        page.add_init_script(script=SCRIPT)
        page.set_default_timeout(4200)
        page.on('pageerror',lambda e:desc['errors'].append(type(e).__name__))
        page.on('popup',lambda p:p.close())
        page.route('**/*',serve)
        page.set_content('<style>*{margin:0}iframe{width:100vw;height:100vh;border:0;display:block}</style><iframe sandbox="allow-scripts"></iframe>')
        f=page.frames[1]
        f.goto('https://artifact.invalid/'+quote(name),timeout=15000)
        page.wait_for_timeout(920)
        return page,f
    def snap(key,full=True):
        log=dict(size=f.evaluate('[document.documentElement.scrollWidth, document.documentElement.scrollHeight]'),draw=frames(f))
        if full:
            log['text']=f.locator('body').inner_text()[:42000]
            page.screenshot(path=out/(key+'.jpg'),quality=84)
        desc['states'][key]=log
    def drag(s,t):
        page.mouse.move(*s);page.mouse.down();page.mouse.move(*t,steps=22);page.mouse.up()
    def wheel():
        page.mouse.move(*pos(.5,.36));page.mouse.wheel(0,-1070 if alternate else -500)
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=SHELL,args=['--disable-dev-shm-usage'])
        page,f=open_page(390)
        snap('fresh');page.close()
        for j in range(2):
            page,f=open_page(1280)
            if j==0:snap('top')
            plots=f.locator('canvas,svg').all()[:100]
            if not plots:
                snap('blank'+str(j));page.close()
                continue
            plot=max(plots,key=lambda e:e.evaluate('e=>e.getBoundingClientRect().width*e.getBoundingClientRect().height'))
            plot.evaluate('e=>e.scrollIntoView({block:"center"})')
            page.wait_for_timeout(250)
            box=plot.bounding_box()
            def pos(x,y):
                return (min(1278,max(1,round(box['x']+box['width']*x))),min(898,max(1,round(box['y']+box['height']*y))))
            if j==0:
                desc['box']=box
                desc['buttons']=f.locator('button:visible,[role=button]:visible').evaluate_all('els=>els.map(e=>e.innerText||e.title||"").slice(0,60)')
                snap('chart')
            def hover(prefix):
                for key,x,y in [('l',.19,.34),('m',.49,.36),('r',.78,.39),('v',.58,.804)]:
                    page.mouse.move(*pos(x,y),steps=1)
                    page.wait_for_timeout(265)
                    snap(prefix+key,True)
            hover('pre'+str(j))
            page.mouse.move(3,3);page.wait_for_timeout(180)
            for op in operations:
                path=''
                if '滑块' in op or (alternate and '选区两端' in f.locator('body').inner_text()):
                    ranges=f.locator('input[type=range]:visible')
                    handles=f.evaluate("""()=>[...document.querySelectorAll('div,span,button,[role=slider]')].filter(e=>/^(ew|e|w|col)-resize$/.test(getComputedStyle(e).cursor)).map(e=>e.getBoundingClientRect()).filter(b=>b.width<=46&&b.height>8&&b.top>0&&b.bottom<899).map(b=>[b.x+b.width/2,b.y+b.height/2]).sort((a,b)=>a[0]-b[0])""")
                    if ranges.count()>=2:
                        path='range'
                        for i in range(2):
                            el=ranges.nth(i)
                            el.evaluate('e=>e.scrollIntoView({block:"center"})')
                            u=el.bounding_box()
                            page.mouse.click(u['x']+u['width']*((.36 if i==0 else .76) if alternate else (.18 if i==0 else .82)),u['y']+u['height']/2)
                        plot.evaluate('e=>e.scrollIntoView({block:"center"})')
                    elif len(handles)==2:
                        path='handles'
                        for (x,y),dx in zip(handles,[120,-120]):drag((x,y),(x+dx,y))
                    else:
                        path='bottom'
                        drag(pos(.10,.96),pos(.33,.96))
                elif op in ('缩放','缩放选段'):
                    path='wheel';wheel()
                elif op in ('前后平移','拖动浏览'):
                    path='zoom-pan'
                    if '缩放' not in operations:
                        wheel();page.wait_for_timeout(500)
                    hover('zoom'+str(j))
                    drag(pos(.68,.39),pos(.39,.39))
                else:
                    button=f.get_by_role('button',name=re.compile(r'^(框选放大|拖动框选|框选|.*[:： ](关|关闭|未启用))$' if alternate else r'(拖拽|拖动|框选|区间选择).{0,10}[:： ](关|关闭|未启用)$'))
                    if button.count()==1:
                        button.click();page.wait_for_timeout(420)
                        plot.evaluate('e=>e.scrollIntoView({block:"center"})')
                        box=plot.bounding_box()
                        path='toggle+'
                    path+='select'
                    drag(pos(.26,.2),pos(.74,.57)) if alternate else drag(pos(.19,.34),pos(.78,.39))
                page.wait_for_timeout(600)
                key='after'+str(j)+op
                snap(key)
                hover(key)
                desc['actions'].append([j,op,path])
            if j==0:
                page.set_viewport_size({'width':390,'height':900})
                page.wait_for_timeout(650);snap('resized')
            page.close()
        b.close()
    write(out/'page.json',desc)

