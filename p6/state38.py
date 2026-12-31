"""Verify actual controls in a browser. No HTML mutation or forced JS clicks."""
import re

from playwright.sync_api import Error as BrowserError

from common import digest, read
from target26 import capture
from zoom37 import signature

RESET = re.compile(r'显示全部|全区间|恢复全图|重置(?:视图|(?:图表)?缩放)?|还原|复位|放回全图|reset(?: view| zoom)?|show all|zoom out all', re.I)
CONTROL = re.compile(r'^[⤢⟲⟳↺↻⤺⤴🔄\s]*(' + RESET.pattern + r')[\s]*$', re.I)
ZOOM = re.compile(r'^(?:[+＋]|放大|zoom in)$', re.I)
BRUSH = re.compile(r'^(?:框选放大|区间缩放|框选缩放|区域缩放)$')
PERIOD = re.compile(r'^(?:近|最近)(?:1|3|6|一|三|六)个?月$')
GESTURE = re.compile(r'框选|缩放|放大|拖选|拖拉|zoom|brush|wheel|pointerdown|mousedown', re.I)
DATES = re.compile(r'20\d{2}[-/.年]\d{1,2}[-/.月]\d{1,2}')
CONTROL_HIT = """e=>{
 const b=e.getBoundingClientRect(), x=b.x+b.width/2, y=b.y+b.height/2;
 function hit(px,py){
   const t=document.elementFromPoint(px,py);
   return !t?'outside':e.contains(t)?'button':t.closest('svg,canvas')?'chart':'other'
 }
 return {point:[x,y],center:hit(x,y),grid:[.2,.5,.8].map(k=>hit(b.x+b.width*k,y))}
}"""


def eligible(html):
    return bool(RESET.search(html) and GESTURE.search(html))


def button(frame, regex):
    controls = frame.locator('button:visible,[role=button]:visible,input[type=button]:visible')
    labels = controls.evaluate_all("""a=>a.slice(0,60).map(e=>
        [e.innerText,e.value,e.getAttribute('aria-label'),e.title].map(v=>(v||'').trim()))""")
    for index, names in enumerate(labels):
        label = next((s for s in names if regex.fullmatch(s)), None)
        if label:
            return controls.nth(index), label
    return None, None


def probe(page, frame, plot, snap, desc):
    trace = desc['reset38'] = dict(states={}, clicks=[], status='no_control')
    states = trace['states']

    def position():
        plot.evaluate('e=>e.scrollIntoView({block:"start",inline:"start",behavior:"instant"})')
        page.wait_for_timeout(150)
        r = plot.bounding_box()
        if not r:
            raise ValueError('surface unavailable')
        x, y = max(1, r['x']), max(1, r['y'])
        w = min(1278, r['x']+r['width'])-x
        h = min(898, r['y']+r['height'])-y
        if w < 160 or h < 70:
            raise ValueError('surface too small')
        return (x+.14*w, y+.32*h), (x+.56*w, y+.32*h)

    def sample(key):
        page.mouse.move(1, 1)
        position()
        snap(key)
        labels = frame.evaluate("""()=>[...document.querySelectorAll('div,span,small,p,output')]
            .slice(0,1500).filter(e=>e.childElementCount<6&&e.getClientRects().length)
            .map(e=>e.innerText||'').filter(t=>t.length<240&&/区间|交易日|选中|选段|选取|框选/.test(t))
            .slice(-20)""")
        dates = [d[:2] for t in labels if len(d := DATES.findall(t)) >= 2]
        state = signature(desc['states'][key]) or {}
        states[key] = dict(dates=dates, bars=state.get('count'), ticks=state.get('dates'))
        states[key]['window'] = plot.evaluate(r'''e=>{
            const chart=e.ownerSVGElement||e;
            const ticks=[...chart.querySelectorAll('text')].filter(t=>t.getClientRects().length)
                .map(t=>t.textContent.trim()).filter(t=>/^(?:20\d\d[-/.年])?(?:0?[1-9]|1[0-2])[-/月](?:0?[1-9]|[12]\d|3[01])日?$/.test(t));
            const sliders=[...document.querySelectorAll('input[type=range]')].slice(0,6).map(i=>i.value);
            return [ticks.slice(0,40),sliders];
        }''')
        return states[key]

    try:
        before = sample('before')
        reset, _ = button(frame, CONTROL)
        plus, _ = button(frame, ZOOM)
        instructions = frame.locator('body').inner_text()[:5000]
        if plus is not None and plus.is_enabled():
            trace['action'] = 'zoom_button'
            plus.click(timeout=1200)
        else:
            brush, _ = button(frame, BRUSH)
            if brush is not None and brush.is_enabled():
                brush.click(timeout=1200)
                trace['activatedBrush'] = True
            start, end = position()
            trace['action'] = 'drag'
            page.mouse.move(*start)
            shift = re.search(r'Shift.{0,12}(框选|拖|选区)', instructions, re.I)
            if shift:
                trace['action'] = 'shift_drag'
                page.keyboard.down('Shift')
            try:
                page.mouse.down()
                page.mouse.move(*end, steps=14)
                page.mouse.up()
            finally:
                if shift:
                    page.keyboard.up('Shift')
        after = sample('zoomed')
        trace['selectedFrame'] = 'zoomed'
        if before == after and re.search('滚轮|wheel',instructions,re.I):
            trace['action'] += '_wheel'
            start,_ = position()
            page.mouse.move(*start)
            for _ in range(3):
                page.mouse.wheel(0,-160)
                page.wait_for_timeout(120)
            after = sample('wheel')
            trace['selectedFrame'] = 'wheel'
        if before == after and reset is not None:
            period,_ = button(frame, PERIOD)
            if period is not None and period.is_enabled():
                period.click(timeout=1200)
                trace['action'] += '_period'
                after = sample('period')
                trace['selectedFrame'] = 'period'
        ctl, name = button(frame, CONTROL)
        if ctl is None:
            if before != after and re.search('双击|double.?click',instructions,re.I):
                start,_ = position()
                page.mouse.dblclick(*start)
                trace['doubleClickRestored'] = sample('doubleclick') == before
                trace['status'] = 'doubleclick_only' if trace['doubleClickRestored'] else 'unverified'
            return
        trace.update(control=name, appeared=reset is None, status='unverified')
        if before == after:
            return
        for key in ('reset1', 'reset2'):
            ctl.evaluate('e=>e.scrollIntoView({block:"center",inline:"center",behavior:"instant"})')
            page.wait_for_timeout(180)
            hit = ctl.evaluate(CONTROL_HIT)
            if 'outside' in hit['grid']:
                return
            trace['clicks'].append(hit)
            page.mouse.click(*hit['point'])
            page.wait_for_timeout(350)
            if sample(key) == before:
                trace['status'] = 'restored'
                return
            ctl, name = button(frame, CONTROL)
            if ctl is None or name != trace['control']:
                return
        start, _ = position()
        page.mouse.dblclick(*start)
        trace['doubleClickRestored'] = sample('doubleclick') == before
        trace['status'] = 'tested'
    except BrowserError as error:
        trace.update(status='unverified', error=type(error).__name__)


def verified(trace):
    if trace['status'] != 'tested' or len(trace['clicks']) != 2:
        return False
    s = trace['states']
    before, after = s['before'], s[trace.get('selectedFrame','zoomed')]
    if before == after or not trace['doubleClickRestored']:
        return False
    for key in ('reset1', 'reset2'):
        click = s[key]
        if click == after:
            continue
        # A vertical crosshair can add one bar-shaped stroke. Require the same
        # selected dates and ticks as independent evidence in that case.
        if not (after['dates'] != before['dates'] and after['dates'] == click['dates']
                and after['ticks'] == click['ticks'] and after.get('window') == click.get('window')
                and after['bars'] and click['bars']
                and abs(after['bars'] - click['bars']) == 1):
            return False
    narrowed = (before['bars'] or 0) > (after['bars'] or 0) >= 3
    changed_range = bool(after['dates'] and after['dates'] != before['dates'])
    window_changed = bool(after.get('window') and after['window'] != before.get('window'))
    if not (narrowed or changed_range or window_changed):
        return False
    hits = [c['grid'] for c in trace['clicks']]
    return hits == [['chart']*3]*2 or (hits == [['button']*3]*2 and trace['appeared'])


def collect(ws, name, out):
    if not eligible((ws/name).read_text(errors='replace')):
        return dict(status='not_applicable', verified=False)
    try:
        capture(ws, name, out, local_probe=probe, pixel_ratio=2)
    except (ValueError, BrowserError) as exc:
        return dict(status='unverified', error=type(exc).__name__, verified=False)
    return summarize_receipt(out)


def summarize_receipt(out):
    rec = read(out/'receipt.json')
    trace = rec['reset38']
    trace['verified'] = not (rec['errors'] or rec['blocked']) and verified(trace)
    trace['receipt'] = digest((out/'receipt.json').read_bytes())
    trace['pixelRatio'] = 2
    if trace['status']=='tested' and not trace['verified']:
        trace['status']='unverified'
    if trace['verified']:
        trace['status'] = 'blocked' if trace['clicks'][0]['center']=='chart' else 'unresponsive'
    return trace
