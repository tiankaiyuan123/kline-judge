"""Replay original packages without labels. Keep fresh and legacy evidence apart."""
from pathlib import Path
import sys, json, hashlib
D=Path(__file__).resolve().parent.parent/"next"
H=D.parent
C=H/'calibration'
sys.path[:0]=[str(H/'v3'),str(C)]
from api import read,write,digest
from prep import batch,rows
import browser
import probe_history as old
import text_replay
from playwright.sync_api import sync_playwright
def ids(split):
    if split=='fresh':
        for a in read(D/'fresh.json'):
            p=D/'probes'/a/'result.json'
            if p.exists() and read(p)['status']=='rendered':yield a
    else:
        for a in rows('history',split):
            if a in DETAILS: yield a
def fresh_source(a):
    old.D=D;old.RESULTS=D/'probes'
    text_replay.D=D;text_replay.RESULTS=D/'probes-text'
    if not (D/'originals'/a/'index.json').exists():return
    old.probe(a)
    if read(D/'probes'/a/'result.json')['status']=='rendered':text_replay.probe(a)
DETAILS=set()


from playwright.sync_api import Error as PlaywrightError
import re
from urllib.parse import unquote, quote, urlsplit
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(H/'engine/browser'))
sys.path.insert(0,str(H/'calibration'))
from playwright.sync_api import sync_playwright
from instrument import SCRIPT,frames

import os
SHELL=os.environ.get('KLINE_CHROMIUM') or None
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
        page.add_init_script(script=SCRIPT+(D/'geometry.js').read_text()+(D/'svg.js').read_text())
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
        page.wait_for_timeout(410)
        from safe import cleaned
        geometry,skipped=cleaned(f.evaluate('window.__probe()'))
        desc['states'][key]=dict(rect=plot.bounding_box(),geometry=geometry,skipped=skipped,width=f.evaluate('document.documentElement.scrollWidth'),labels=browser.frames(f))
        page.screenshot(path=out/(key+'.jpg'),quality=89)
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
        for key,x in [('left',.05),('right',.94)]:
            page.mouse.move(*point(x,.4));snap(key)
        page.mouse.move(*point(.49,.35));page.mouse.wheel(0,-900)
        page.mouse.move(1,1);snap('zoom')
        write(out/'partial.json',desc)
        for key,x,y in [('pan',.30,.88),('return',.90,.09)]:
            page.mouse.move(*point(x,.4));page.mouse.down()
            page.mouse.move(*point(y,.4),steps=15);page.mouse.up()
            page.mouse.move(1,1);snap(key)
        options=f.locator('button:visible,[role=button]:visible').all()[:60]
        chosen=[]
        for el in options:
            name=(el.text_content() or '').strip()
            if re.fullmatch(r'(?:最近|近|显示|近约)?\s*(?:\d{1,3}\s*(?:日|条|根|天|月|个月|个交易日|交易日|周|年|[mMyYdD])|近?半年|全部|全量|年初至今|复位)',name):chosen.append((el,name))
        desc['choices']=[name for _,name in chosen]
        for j,(el,name) in enumerate([chosen[i] for i in sorted({0,len(chosen)//2,len(chosen)-1})] if chosen else []):
            try:
                el.click(timeout=1200)
                box=center()
                if not box:break
                page.mouse.move(1,1)
                snap('range'+str(j))
                desc['actions'].append(name)
            except PlaywrightError:
                desc['errors'].append('range unverified')
        b.close()
    write(out/'states.json',desc)
def pkg(a):
    if a.startswith('row-'):
        m=read(C/'current.json')[a]
        return H/'pages'/m['tag'],read(H/'samples'/(m['tag']+'.json'))['page']
    path=C if a in DETAILS else D
    p=read(path/'probes'/a/'result.json')
    ws=path/'originals'/a/'files'
    if digest((ws/p['file']).read_bytes())!=p['sha']:raise ValueError('hash mismatch')
    return ws,p['file']
def collect(a):
    out=D/'svg-clips'/a
    if not (out/'states.json').exists():capture(*pkg(a),out)
if __name__=='__main__':
    batch(collect,[a for s in sys.argv[1:] for a in (rows('K',s[1:]) if s.startswith('K') else ids(s))],8)

