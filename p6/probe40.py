"""Additional offline evidence. A missing reading is never a passing test."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path
from statistics import median
import re
import time
from playwright.sync_api import Error
from target26 import capture
from safe import cleaned

DATE = re.compile(r'(?<!\d)(20\d\d)[年./-](\d\d?)[月./-](\d\d?)(?!\d)')
RANGE = re.compile(r'(?:最近|近)?([1-9]\d{0,2})(?:个)?(?:交易)?[日天]')
PERIOD = re.compile(r'([日周月])(?:线|K线?)?', re.I)


def dates(text):
    result = Counter()
    for parts in DATE.findall(text):
        try:
            result[date(*map(int, parts)).isoformat()] += 1
        except ValueError:
            continue
    return result


def bars_for(layers, box):
    """Reject flat-bottom volume columns, ambiguous overlapping bars and irregular grids."""
    groups = defaultdict(set)
    for j, layer in enumerate(layers):
        for x, y, r, b, *_ in layer.get('bars', []):
            x, r = sorted((x, r))
            y, b = sorted((y, b))
            if (3 <= r-x <= 55 and b > y and box['x'] <= x < r <= box['x']+box['width']
                    and box['y']-1 <= y < b <= box['y']+box['height']+1):
                groups[j, round((r-x)/3)].add((x, y, r, b))
    valid = []
    for bars in groups.values():
        bottoms = Counter(b for x,y,r,b in bars)
        tops = Counter(y for x,y,r,b in bars)
        bars = sorted(v for v in bars if max(tops[v[1]], bottoms[v[3]]) < .32*len(bars))
        if len(bars) < 10:
            continue
        gaps = [v[0]-u[0] for u,v in zip(bars,bars[1:])]
        step = median(gaps)
        if step < 4 or sum(abs(d-step)<=1 for d in gaps) < .65*len(gaps):
            continue
        if min(len({v[k] for v in bars}) for k in (1,3)) < 6:
            continue
        valid.append([v for v in bars if v[3]-v[1]>=3 and v[2]-v[0]<=step+1
                      and 1<v[0]<v[2]<1279 and 2<v[1]<v[3]<898])
    return max(valid,key=len,default=[])


def split(days):
    if len(days)!=3 or not all(days):
        return False
    a,b,c = days
    return b in (a,c) and 1 <= (date.fromisoformat(c)-date.fromisoformat(a)).days <= 15


def read_plot(frame):
    return cleaned(frame.evaluate('window.__judgeHoverGeometry39()'))[0]


def check_rows(page, frame, plot, out, result):
    plot.evaluate('e=>e.scrollIntoView({block:"center"})')
    page.wait_for_timeout(180)
    box = plot.bounding_box()
    bars = bars_for(read_plot(frame), box)
    result['bodies'] = len(bars)
    if len(bars)<4:
        return
    def visible():
        return dates(frame.locator('body').inner_text()[:120000])
    before = visible()
    samples = result['samples']
    def read_three(bar, record=False):
        x,y,r,b = bar
        days = []
        for i,frac in enumerate((.23,.5,.77)):
            page.mouse.move(x+(r-x)*frac,(y+b)/2)
            page.wait_for_timeout(145)
            current = plot.bounding_box(timeout=800)
            if not current or any(abs(box[k]-current[k])>2 for k in box):
                raise ValueError('unstable_plot')
            delta = visible()-before
            days.append(next(iter(delta)) if len(delta)==1 else None)
            if record:
                page.screenshot(path=out/f'bar-{x}-{i}.jpg', quality=88)
        return days
    # Spend extra moves only after a reproducible split. Include both ends,
    # where cell-centered and endpoint-based indexing diverge the most.
    visited = set()
    for k,frac in enumerate((.18,.39,.61,.82,.03,.07,.12,.88,.93,.97)):
        if k>=4 and len({s['days'][0] for s in samples if split(s['days'])})!=1:
            break
        bar = bars[round((len(bars)-1)*frac)]
        if bar in visited:
            continue
        visited.add(bar)
        days = read_three(bar)
        if not all(days):
            continue
        if len(set(days))>1 and read_three(bar,True)!=days:
            continue
        samples.append(dict(box=bar,days=days))
    page.mouse.move(1,1)
    page.wait_for_timeout(200)
    bad = [s for s in samples if split(s['days'])]
    if any(abs(a['box'][0]-b['box'][0])>max(a['box'][2]-a['box'][0],b['box'][2]-b['box'][0])
           and a['days'][0]!=b['days'][0] for a in bad for b in bad):
        result['rows']='candidate'
    elif len({s['days'][0] for s in samples if len(set(s['days']))==1})>=2:
        result['rows']='observed' if not bad else 'inconclusive'


ACTIVE = """e=>[e.matches('[aria-pressed=true],[aria-selected=true],[data-state=active],:checked'),
String(e.className),...['color','backgroundColor','fontWeight','borderBottomColor'].map(k=>getComputedStyle(e)[k])]"""


def verdict(states, small):
    a,b,c = states
    if a['chart']!=c['chart']:
        return 'inconclusive'
    if a['chart']!=b['chart']:
        return 'changed'
    if a['active']!=c['active'] or not all(x!=y for x,y in zip(a['active'],b['active'])):
        return 'unavailable'
    if small:
        if a['span'] <= small*2:
            return 'insufficient_history'
    elif a['ticks'] < 4:
        return 'insufficient_history'
    return 'candidate'


def days_for(label):
    day = RANGE.fullmatch(label)
    if day:
        return int(day[1])
    if label in ('全部','全部区间','全部数据','全区间'):
        return 1000000
    label = label.replace('半年度','6月').replace('半年','6月')
    for i,word in enumerate('一二三四五六七八九',1):
        label=label.replace(word,str(i))
    period = re.fullmatch(r'(?:最近|近)?([1-9]\d?)(?:个)?(月|年)',label)
    if period:
        return int(period[1])*(31 if period[2]=='月' else 366)
    return None


def check_controls(page,frame,plot,out,result):
    buttons = frame.locator('button:visible,[role=button]:visible').all()[:70]
    groups = defaultdict(dict)
    for button in buttons:
        label = re.sub(r'\s+','',button.inner_text(timeout=500))
        m,p = days_for(label), PERIOD.fullmatch(label)
        if not (m or p) or not button.is_enabled(timeout=500):
            continue
        parent = button.evaluate('e=>Array.from(document.querySelectorAll("*")).indexOf(e.parentElement)')
        key = m if m else '日周月'.index(p[1])
        groups[parent,bool(m)][key] = (button,label)
    for kind in (True,False):
        group = max((g for (_,k),g in groups.items() if k==kind),key=len,default={})
        if len(group)<2:
            continue
        field = 'range' if kind else 'period'
        pair = [group[min(group)], group[max(group)]]
        states = result['steps'][field] = []
        for j,idx in enumerate((0,1,0)):
            ctl,label = pair[idx]
            ctl.click(timeout=950)
            page.mouse.move(1,1)
            page.wait_for_timeout(420)
            plot.evaluate('e=>e.scrollIntoView({block:"center"})')
            page.wait_for_timeout(110)
            box = plot.bounding_box(timeout=800)
            if not box or box['width']<180 or box['height']<80 or box['height']>1800:
                break
            ticks = set()
            for layer in read_plot(frame):
                for x,y,r,b,t in layer.get('text',[]):
                    if (box['x']<=x<=box['x']+box['width'] and
                        box['y']<=y<=box['y']+box['height']+35 and DATE.fullmatch(str(t).rstrip('日'))):
                        ticks.update(dates(str(t)))
            span = (date.fromisoformat(max(ticks))-date.fromisoformat(min(ticks))).days if ticks else 0
            active = [btn.evaluate(ACTIVE) for btn,_ in pair]
            img = plot.screenshot(path=out/f'{field}-{j}.png',timeout=1500)
            states.append(dict(label=label,chart=sha256(img).hexdigest(),active=active,
                               span=span,ticks=len(ticks)))
        if len(states)==3:
            result[field] = verdict(states,min(group) if kind else 0)


def collect(ws,name,out,prior,*,switches=None):
    start = time.monotonic()
    out = Path(out)
    result = dict(rows='unavailable',range='unavailable',period='unavailable',
                  samples=[],steps={},errors=[])
    checks = []
    config = switches or {'rows': True, 'controls': 'v40'}
    if config['rows']:
        checks.append(check_rows)
    else:
        result['rows'] = 'disabled'
    if config['controls']=='v40':
        checks.append(check_controls)
    elif config['controls']=='rubrics':
        from components41 import external_controls
        checks.append(external_controls(config['rubrics']))
        result['adjustment'] = 'unavailable'
    elif config['controls']=='off':
        result.update(period='disabled',range='disabled')
    else:
        raise ValueError('unknown control provider')
    def probe(page,frame,plot,snap,desc):
        for check in checks:
            try:
                check(page,frame,plot,out,result)
            except (Error,ValueError,TypeError,KeyError) as err:
                result['errors'].append([check.__name__, 'unstable_plot' if str(err)=='unstable_plot' else type(err).__name__])
                if check==check_rows:
                    break
    if not checks:
        result['skip']='disabled'
    elif prior in ('hover_canvas_growth','hover_plot_clipped'):
        result['skip']=prior
    else:
        try:
            capture(ws,name,out,local_probe=probe)
        except (Error,ValueError) as err:
            result['errors'].append(['capture',type(err).__name__])
    result['candidates'] = [key for key in ('rows','period','range','adjustment') if result.get(key)=='candidate']
    result['seconds']=round(time.monotonic()-start,3)
    return result
