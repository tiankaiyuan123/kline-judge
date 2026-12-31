"""Offline SVG and Canvas time-axis measurement. Uses the same offline browser restrictions as probe18."""
from common import *
import re
import os
from contextlib import contextmanager
from replay import SHELL,SCRIPT,sync_playwright,urlsplit,unquote,quote
from playwright.sync_api import Error as PlaywrightError
TOOL="()=>{\nconst out=[];\nfor (const el of document.querySelectorAll('body *')) {\n if (out.length>40)break;\n if (/svg|path|rect|line|canvas|script|style/i.test(el.localName))continue;\n const c=getComputedStyle(el);\n if (!['absolute','fixed'].includes(c.position)||!el.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;\n const b=el.getBoundingClientRect();\n if(b.width<14||b.width>660||b.height<10||b.top>=900||b.bottom<=0)continue;\n const txt=el.innerText?.trim().replace(/\\s+/g,' ').slice(0,160);\n if(!txt||!/[0-9]/.test(txt))continue;\n const bounds=[b.left,b.top,b.right,b.bottom].map(Math.round);\n let clip=[0,0,1280,900];\n for(let a=el.parentElement;a&&a!==document.body;a=a.parentElement){\n   const css=getComputedStyle(a), box=a.getBoundingClientRect();\n   if(/hidden|clip/.test(css.overflowX)){clip[0]=Math.max(clip[0],box.left);clip[2]=Math.min(clip[2],box.right)}\n   if(/hidden|clip/.test(css.overflowY)){clip[1]=Math.max(clip[1],box.top);clip[3]=Math.min(clip[3],box.bottom)}\n }\n out.push([bounds,txt,c.backgroundColor,clip.map(Math.round),c.opacity]);\n}\nreturn out\n}\n"
@contextmanager
def isolated_browser(shared):
    if shared is None:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=SHELL,args=['--disable-dev-shm-usage'])
            try:
                yield browser
            finally:
                browser.close()
        return
    # A borrowed browser belongs to one sequential worker. Never reuse page state.
    existing = list(shared.contexts)
    try:
        yield shared
    finally:
        for context in list(shared.contexts):
            if context not in existing:
                context.close()


def capture(ws,name,out,*,local_probe=None, pixel_ratio=1, shared=None, width=1280):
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
        page=b.new_page(device_scale_factor=pixel_ratio,viewport={'width':width,'height':900},offline=True,service_workers='block',accept_downloads=False)
        page.add_init_script(script=SCRIPT+(N/'geometry.js').read_text()+(N/'svg.js').read_text()+'\n;window.__judgeHoverGeometry39 = window.__probe;')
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
    with isolated_browser(shared) as b:
        page,f=open_page(width)
        plots=f.locator('canvas,svg').all()[:90]
        if not plots: raise ValueError('lost surface')
        def visible_area(p):
            return p.evaluate('e=>{const r=e.getBoundingClientRect();return e.checkVisibility({opacityProperty:true,visibilityProperty:true})?Math.max(0,Math.min(innerWidth,r.right)-Math.max(0,r.left))*Math.max(0,Math.min(innerHeight,r.bottom)-Math.max(0,r.top)):0}')
        plot=max(plots,key=visible_area)
        if visible_area(plot)<=0:
            plot=max(plots,key=lambda p:p.evaluate('e=>e.checkVisibility()?e.clientWidth*e.clientHeight:0'))
            if not plot.evaluate('e=>e.checkVisibility()'): raise ValueError('no visible plot')
        choice=f.evaluate((D/'locate26.js').read_text())
        choice['prior']=plots.index(plot)
        if 'chosen' in choice and choice['chosen']<len(plots):
            plot=plots[choice['chosen']]
        desc['surface']=choice
        def center():
            plot.evaluate('e=>e.scrollIntoView({block:"center"})')
            page.wait_for_timeout(175)
            return plot.bounding_box()
        if local_probe is not None:
            local_probe(page,f,plot,snap,desc)
            write(out/'receipt.json',desc)
            return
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
        script=(D/'dates26.js').read_text()
        def sample(key):
            nonlocal box
            box=center()
            page.wait_for_timeout(310)
            snap(key)
            st=desc['states'][key]
            st['svgText']=f.evaluate(script)
            st['dates']=measure(st)
        sample('base')
        pattern=re.compile(r'^\s*(?:全部|所有|全区间|全量|完整|全历史|ALL)\s*(?:K\s*线|数据|走势|区间|历史)?\s*[（(]?\s*(?:自\s*\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?)?\s*\d*\s*(?:个)?(?:交易)?(?:日|根|天|月|年)?\s*[）)]?\s*$',re.I)
        buttons=f.locator('button,[role=button],a,label,span.btn,div.btn').filter(has_text=pattern).all()[:8]
        for ctl in buttons:
            if not ctl.is_visible() or not ctl.is_enabled():continue
            try:
                title=ctl.inner_text().strip()
                ctl.click(timeout=1300)
                page.mouse.move(1,1)
                page.wait_for_timeout(610)
                sample('all')
                desc['actions'].append(['all',title])
                break
            except PlaywrightError:continue
        scale(9,240)
        sample('out')
        hover(.034,.41)
        sample('first')
        page.mouse.move(1,1)
        scale(4,-180,.14)
        sample('near')
    write(out/'receipt.json',desc)
DATE=re.compile(r'(?:(?:\d{2}|\d{4})[-./年])?\d{1,2}[-/月]\d{1,2}日?')
def measure(s):
    found=[]
    for g in s['svgText']+[v for v in s['geometry'] if not v.get('dom') and not v.get('svg')]:
        x,y,r,d=g['bounds']
        if r-x<130:continue
        candidates=[t for t in g['text'] if DATE.fullmatch(t[4].strip()) and y+(d-y)*.52<t[1]<d and t[2]>x and t[0]<r]
        for t in candidates:
            aligned=[v for v in candidates if abs(v[1]-t[1])<3 and v[4]!=t[4]]
            if len(aligned)<2:continue
            gap=round(min(t[0]-x,r-t[2]),1)
            if gap<3:
                found.append(dict(label=t[4],box=t[:4],clip=g['bounds'],gap=gap,type=g.get('source','canvas'),ticks=1+len(aligned)))
    return sorted(found,key=lambda v:v['gap'])
def probe(a):
    if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('sample')
    dest=D/'target26'/a
    if not (dest/'receipt.json').exists():
        root=next(r for r in (D,N,C,A,H/'precision') if (r/'probes'/a/'result.json').exists())
        capture(*pkg(a,root),dest)
if __name__=='__main__':
    import subprocess
    if sys.argv[1]=='--one':probe(sys.argv[2])
    else:
        def attempt(a):
            root=next(r for r in (D,N,C,A,H/'precision') if (r/'probes'/a/'result.json').exists())
            w,n=pkg(a,root)
            source=(w/n).read_text(errors='ignore')
            if len(re.findall('<(?:canvas|svg)\\b',source,re.I))<2 and not re.search(r'(?:<span|<div)[^>]{0,140}>\s*全[部段]|全部[（(]自',source):return
            subprocess.run([sys.executable,'-B',__file__,'--one',a],check=True,timeout=80)
        for group in sys.argv[1:]:
            ids=read(D/'goal16'/(group+'.json'))
            with ThreadPoolExecutor(7) as pool:
                tasks={pool.submit(attempt,a):a for a in ids}
                for f in as_completed(tasks):
                    if f.exception():print(tasks[f],f.exception(),flush=True)
            print(group,sum((D/'target26'/a/'receipt.json').exists() for a in ids),flush=True)
