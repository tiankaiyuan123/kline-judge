"""Bounded, offline, feedback-driven browser tool. Model input never becomes code."""
import math
from pathlib import Path
from common import read, digest
from probe28 import package, PANELS
from target26 import capture
from hover29 import JS
from playwright.sync_api import Error as BrowserError

OPS = ('hover', 'drag', 'zoom')
PANES = ('price', 'volume')
def validate(spec):
    if not isinstance(spec, dict) or set(spec) != {'op', 'pane', 'x', 'y'}:
        raise ValueError('invalid probe keys')
    if spec['op'] not in OPS or spec['pane'] not in PANES:
        raise ValueError('invalid tool')
    for key in ('x', 'y'):
        x = spec[key]
        if type(x) not in (float,int) or not math.isfinite(x) or not .02 <= x <= .98:
            raise ValueError('invalid relative point')
    return spec

def probe(page, frame, plot, snap, desc, spec):
    """Reacquire after scrolling. A missed target never counts as an interaction failure."""
    from PIL import Image, ImageChops
    import io
    validate(spec)
    desc['tool'] = spec
    desc['steps'] = []
    volume = spec['pane'] == 'volume'
    op = spec['op']
    page.set_viewport_size(dict(width=1280,height=900))
    def locate(x, y):
        panels = frame.evaluate(PANELS)
        if not panels:
            return None
        main = max(panels, key=lambda p:p['w']*p['h'])
        lower = [p for p in panels if p['i'] != main['i'] and
                 p['y'] >= main['y']+.62*main['h'] and p['w'] >= .55*main['w']]
        target = max(lower,key=lambda p:(p['volume'],p['w']*p['h'])) if volume and lower else main
        loc = frame.locator('canvas,svg').nth(target['i'])
        loc.evaluate('e=>e.scrollIntoView({block:"center",inline:"center",behavior:"instant"})')
        page.wait_for_timeout(160)
        if volume and not lower:
            y = .74 + y*.21
        result=loc.evaluate("""(el,[x,y])=>{
          const r=el.getBoundingClientRect(),u=Math.round(r.left+x*r.width),v=Math.round(r.top+y*r.height);
          const at=document.elementFromPoint(u,v);
          if(!at || !el.checkVisibility() || u<=1 || v<=1 || u>=innerWidth-1 || v>=innerHeight-1)return null;
          const hit=el.contains(at)||el===at||at.closest('svg')===el;
          if(!hit){
            const b=at.getBoundingClientRect();
            if(!el.parentElement.contains(at)||Math.abs(b.left-r.left)>8||Math.abs(b.top-r.top)>8||
               Math.abs(b.width-r.width)>12||Math.abs(b.height-r.height)>12)return null;
          }
          return [u,v,Math.round(r.width),Math.round(r.height)]
        }""",[x,y])
        if result is None:return None
        return dict(point=result[:2],panel=target['i'],size=result[2:],integrated=volume and not lower)
    def shot(key,hit):
        page.wait_for_timeout(315)
        raw=page.screenshot(type='png')
        im=Image.open(io.BytesIO(raw)).convert('RGB')
        im.save(Path(desc['_out'])/(key+'.jpg'),quality=89)
        pop=frame.evaluate(JS,hit['point'])['boxes']
        return im, [b['textClip'] for b in pop if max(b['textClip'])>0][:3]
    def changed(im0,im1):
        # Used only for routing. Crosshair motion is not proof of valid data feedback.
        diff=ImageChops.difference(im0,im1).convert('L')
        return sum(diff.histogram()[24:])
    x,y=spec['x'],spec['y']
    for round_no in range(2):
        page.mouse.move(1,1)
        if round_no:
            x,y=(.26 if x>.5 else .74),(.63 if y<.5 else .35)
            if op=='zoom':
                page.set_viewport_size({'width':1100,'height':720})
                page.wait_for_timeout(350)
        hit=locate(x,y)
        attempt={'index':round_no,'hit':bool(hit)}
        desc['steps'].append(attempt)
        if not hit:continue
        attempt.update(hit)
        u,v=hit['point']
        page.mouse.move(u,v,steps=5)
        start,ca=shot('pointA',hit)
        dest=locate(.18 if x>.5 else .82,y)
        if not dest or dest['panel']!=hit['panel'] or abs(dest['point'][0]-u)<20:
            attempt['hit']=False
            continue
        if op=='drag':
            page.mouse.down()
            try:page.mouse.move(*dest['point'],steps=14)
            finally:page.mouse.up()
        elif op=='zoom':
            page.mouse.wheel(0,-245 if not round_no else 245)
            page.wait_for_timeout(270)
            dest=hit
        else:
            page.mouse.move(*dest['point'],steps=6)
        after,cb=shot('pointB',dest)
        delta=changed(start,after)
        attempt.update(end=dest['point'],changedPixels=delta,textClip=[ca,cb])
        page.mouse.move(1,1)
        shot('pointOut',dest)
        desc['selected']=round_no
        if delta>=120:break
    if not desc['steps'][-1]['hit']:
        desc.pop('selected',None)
    del desc['_out']

def explore(a,spec,out):
    validate(spec)
    out=Path(out)
    ws,name=package(a)
    html=digest((ws/name).read_bytes())
    if not (out/'receipt.json').is_file():
        def collect(page,frame,plot,snap,desc):
            desc.update(_out=str(out),html=html)
            probe(page,frame,plot,snap,desc,spec)
        capture(ws,name,out,local_probe=collect)
    obs=read(out/'receipt.json')
    if obs['tool']!=spec or obs['html']!=html:raise ValueError('stale agent probe')
    if obs['blocked'] or obs['errors'] or 'selected' not in obs:return [],obs
    pics=[(k,out/(k+'.jpg')) for k in ('pointA','pointB','pointOut')]
    if any(not p.is_file() for _,p in pics):raise ValueError('incomplete adaptive evidence')
    return pics,obs
