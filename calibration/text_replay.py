"""Offline historical calibration. No model, labels, or external resources are used."""
from pathlib import Path
from instrument import frames,SCRIPT
import re, json, sys, time, math, hashlib, os
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit,unquote,quote

D=Path(__file__).resolve().parent
B=D.parent/'engine/browser'
sys.path.insert(0,str(B))
from playwright.sync_api import sync_playwright

import os
SHELL=os.environ.get('KLINE_CHROMIUM') or None
RESULTS=D/'probes-text'
CHART=r'k\s*线|蜡烛|candlesticks?|\bkline\b|阴阳线'
def choose(m):
    query=m['query']
    ids=set(re.findall(r'(?<!\d)\d{6}(?!\d)',query))
    files=[]
    for f,h in m['files'].items():
        if not f.lower().endswith('.html') or re.search(r'(^|/)evaluator/|template|模板|(^|/)(?:trace|preview|debug)\.html$',f,re.I):continue
        p=D/'originals'/m['id']/'files'/f
        if hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('HTML changed')
        html=p.read_text(errors='replace')
        visible=' '.join(re.sub('<[^>]*>',' ',re.sub(r'<(?:style|script)\b.*?</(?:style|script)>','',html,flags=re.I|re.S)).split())[:1400]
        matches=ids & set(re.findall(r'\d{6}',Path(f).name+' '+visible))
        chart=bool(re.search(CHART,html,re.I))
        common=len(set(query[i:i+4] for i in range(len(query)-3) if query[i:i+4] in visible+' '+f))
        weight=(bool(matches),chart,min(common,30),len(visible))
        files.append((weight,f,h))
    files.sort(reverse=True)
    if not files:return None,'no_html'
    w,f,h=files[0]
    if not w[1]:return None,'not_chart'
    if len(files)>1 and not (w[0] or w[2]>=2) and files[1][0][1]:return None,'ambiguous'
    if ids and not w[0] and w[2]<2:return None,'unmatched'
    if len(files)>1 and files[1][0][:3]==w[:3] and files[1][-1]!=h:return None,'ambiguous'
    return f,'selected'

def measure(browser,m,name,out):
    ws=(D/'originals'/m['id']/'files').resolve()
    errors=[];blocked=[]
    page=browser.new_page(viewport={'width':1280,'height':900},service_workers='block',accept_downloads=False,offline=True)
    page.add_init_script(script=SCRIPT)
    page.set_default_timeout(4500)
    page.on('pageerror',lambda e:errors.append(type(e).__name__))
    page.on('popup',lambda p:p.close())
    def serve(route):
        u=urlsplit(route.request.url)
        rel=unquote(u.path).lstrip('/')
        p=(ws/rel).resolve()
        if u.scheme=='https' and u.netloc=='artifact.invalid' and rel in m['files'] and p.is_relative_to(ws) and (rel==name or p.suffix.lower() in ('.js','.css','.png','.jpg','.webp','.svg','.woff2','.json','.mjs')):
            route.fulfill(path=p,headers={'Access-Control-Allow-Origin':'*','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline' https://artifact.invalid; style-src 'unsafe-inline' https://artifact.invalid; img-src data: https://artifact.invalid; font-src data: https://artifact.invalid; connect-src https://artifact.invalid; base-uri 'none'; form-action 'none'"})
        else:blocked.append('blocked');route.abort()
    page.route('**/*',serve)
    try:
        page.set_content('<style>*{margin:0}iframe{width:100vw;height:100vh;border:0;display:block}</style><iframe sandbox="allow-scripts"></iframe>')
        f=page.frames[1]
        f.goto('https://artifact.invalid/'+quote(name),timeout=12000)
        page.wait_for_timeout(850)
        page.screenshot(path=out/'initial.jpg')
        plots=f.locator('svg,canvas').all()[:60]
        data=dict(errors=errors,blocked=len(blocked),count=len(plots),width=f.evaluate('document.documentElement.scrollWidth'))
        if not plots:return dict(data,status='no_surface')
        loc=max(plots,key=lambda e:e.evaluate('el=>el.getBoundingClientRect().width*el.getBoundingClientRect().height'))
        loc.evaluate('el=>el.scrollIntoView({block:"center"})')
        box=loc.bounding_box()
        if not box or box['width']<220 or box['height']<90:return dict(data,status='small_surface')
        samples=[]
        text_frames=[frames(f)]
        old=f.locator('body').inner_text().splitlines()
        for j,ratio in enumerate([.23,.52,.79]):
            x=max(1,min(1278,box['x']+ratio*box['width']))
            y=max(1,min(898,box['y']+.45*box['height']))
            page.mouse.move(x,y,steps=5)
            page.wait_for_timeout(240)
            page.screenshot(path=out/f'hover{j}.jpg')
            text_frames.append(frames(f))
            delta=[s.strip() for s in f.locator('body').inner_text().splitlines() if s not in old and s.strip()]
            samples.append(' '.join(delta)[:460])
        (out/'text-frames.json').write_text(json.dumps(text_frames,ensure_ascii=False))
        return dict(data,status='rendered',box=box,samples=samples)
    finally:page.close()

def probe(t):
    folder=D/'originals'/t
    out=RESULTS/t
    if (out/'result.json').exists() and json.loads((out/'result.json').read_text()).get('revision')==3:return
    out.mkdir(exist_ok=True,parents=True)
    m=json.loads((folder/'index.json').read_text())
    f,status=choose(m)
    result=dict(id=t,file=f,status=status,revision=3)
    if f:
        result['sha']=m['files'][f]
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=SHELL,args=['--disable-dev-shm-usage'])
                result.update(measure(browser,m,f,out))
                browser.close()
        except Exception as e:
            result.update(status='probe_error',error=type(e).__name__)
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':
    os.umask(0o077)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(probe,[p.parent.name for p in (D/'originals').glob('*/index.json')]))
    from collections import Counter
    print(Counter(json.loads(p.read_text())['status'] for p in RESULTS.glob('*/result.json')))
