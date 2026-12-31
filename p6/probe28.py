"""Collect independent panel responses and table visibility with the V27 offline browser."""
import hashlib
import re
from pathlib import Path

from common import A, C, D, H, N, digest, pkg, read
from target26 import capture

ROOT = D / 'goal28'
PROBE = ROOT / 'pages'
PANELS = r"""() => [...document.querySelectorAll('canvas,svg')].slice(0,90).map((e,i)=>{
 const r=e.getBoundingClientRect();
 const name=[e.id,e.getAttribute('class'),e.getAttribute('aria-label'),e.parentElement.id].join(' ');
 return {i,name:name.slice(0,220),x:r.left,y:r.top+scrollY,w:r.width,h:r.height,
    volume:/\b(vchart|vol(?:ume)?(?:[-_]?(?:chart|canvas|panel|svg))?)\b|成交量/i.test(name),
    visible:e.checkVisibility({visibilityProperty:true,opacityProperty:true})};
}).filter(e=>e.visible&&e.w>=310&&e.h>=55)"""
TABLES = r"""() => [...document.querySelectorAll('td,th,[role=cell]')].filter(e=>/^\d+(\.\d+)?$/.test(e.innerText?.trim())).slice(0,3000).map(e=>{
 const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
 return [e.innerText.trim(),Math.round(x),Math.round(y),e.contains(document.elementFromPoint(x,y))];
})"""
HIT = """(e,[x,y])=>e.contains(document.elementFromPoint(x,y))"""
TOOL = """() => [...document.querySelectorAll('body *')].some(e=>{
 if(e.closest('svg,canvas')||!['absolute','fixed'].includes(getComputedStyle(e).position))return false;
 const r=e.getBoundingClientRect(),s=e.innerText?.trim()||'';
 return e.checkVisibility({opacityProperty:true,visibilityProperty:true})&&r.width>=30&&r.width<660&&
 r.height>=22&&r.top<900&&r.bottom>0&&s.length<450&&/开盘|收盘|最高|成交量|\\d{4}[-/.]\\d/.test(s)
})"""

def package(a: str):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',a):
        raise ValueError('invalid sample')
    root=next(r for r in (D,N,C,A,H/'precision') if (r/'probes'/a/'result.json').is_file())
    return pkg(a,root)


def test_page(page,frame,plot,snap,desc: dict) -> None:
    def center(loc):
        loc.evaluate('e=>e.scrollIntoView({block:"center"})')
        page.wait_for_timeout(350)
        return loc.bounding_box()
    center(plot)
    snap('baseline')
    desc['tableCells']=frame.evaluate(TABLES)
    panels=frame.evaluate(PANELS)
    desc['panels']=panels
    desc['trials']=[]
    if len(panels)<2:
        return
    root=max(panels,key=lambda x:x['w']*x['h'])
    surfaces=frame.locator('canvas,svg')
    for panel in panels:
        if not (panel['volume'] and panel['y']>=root['y']+root['h']-3 and
                panel['h']<=root['h']*.65 and abs(panel['x']-root['x'])<55 and
                .78*root['w']<=panel['w']<=1.2*root['w']):
            continue
        # Check actual full-page pixels as well as HTML readouts so canvas and linked
        # responses in a neighbouring panel cannot be mistaken for a missing tooltip.
        for role,entry in [('main',root),('volume',panel)]:
            surface=surfaces.nth(entry['i'])
            page.mouse.move(1,1)
            box=center(surface)
            trial={'panel':panel['i'],'role':role,'points':[]}
            desc['trials'].append(trial)
            if not box:
                continue
            for j,(dx,dy) in enumerate([(0,0),(.2,.5),(.8,.5),(.32,.66),(.68,.36),(0,0)]):
                x=round(box['x']+box['width']*dx) if dx else 1
                y=round(box['y']+box['height']*dy) if dy else 1
                if not (0<x<1280 and 0<y<900):
                    break
                page.mouse.move(x,y,steps=6)
                page.wait_for_timeout(360)
                key=f'{role}{panel["i"]}_{j}'
                snap(key)
                trial['points'].append(dict(frame=key,xy=[x,y],hit=surface.evaluate(HIT,[x,y]),
                    popup=frame.evaluate(TOOL),pixels=digest(page.screenshot()),
                    text=digest(frame.locator('body').inner_text().encode())))
        break


def run(a: str) -> dict:
    ws,name=package(a)
    out=PROBE/a
    capture(ws,name,out,local_probe=test_page)
    receipt=out/'receipt.json'
    rec=read(receipt)
    if not rec['states'].get('baseline'):
        raise ValueError('missing baseline')
    return dict(html=digest((ws/name).read_bytes()),receipt=digest(receipt.read_bytes()),
                frames={s:digest((out/(s+'.jpg')).read_bytes()) for s in rec['states']})

