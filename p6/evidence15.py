"""Evidence-only profile. Rare display preferences remain notes."""
from visual import D,H,read,re
from evidence13 import screen as previous
from finance15 import finance
from convention15 import observe
from itertools import combinations

def collect(a):
    from watchdog15 import retry
    from batch15 import replay
    import subprocess
    root=D/'check15'/a
    if not (root/'timeouts.json').exists():
        try:replay(a)
        except subprocess.TimeoutExpired:retry(a)
    complete=(root/'states.json').exists()
    packet=read(root/('states.json' if complete else 'partial.json'))
    timeouts=read(root/'timeouts.json') if not complete else []
    return dict(modes=observe(a),complete=complete,actions=packet['actions'],timeouts=timeouts,finance=finance(a,packet['states']))

def refine(items,info):
    modes=info['modes']
    def fail(k,source,data):
        items[k]['findings'].append([source,data])
    def note(k,source):
        items[k]['note']=source
    if 'header' in modes:note('interaction','顶部行情栏更新，未捕获随动浮窗')
    if 'fixed' in modes:fail('interaction','fixed_popup',modes['fixed'])
    overlay=items['element_overlay']
    if 'partial' in modes and overlay['findings']:
        desc=overlay['visual']
        if (re.search('浮窗|悬停日期|动态日期',desc)
            and not re.search('纵轴|量柱|蜡烛|极值|曲线|控件失效|无法读取|无法操作|参考线|均线|遮挡操作',desc)
            and all(t[0] in ('date-hidden','vision') for t in overlay['findings'])):
            overlay['findings']=[]
            note('element_overlay','横轴日期局部被挡，浮窗仍给出同一完整日期')
    times=info['timeouts']
    if len(times)>=2 and times[0]==times[1] and times[0].get('phase') in ('wheel','renderer'):
        fail('usability','repeated_timeout',times)
    slow=[(stage,max(v[1] for v in ev)) for stage,ev in info['actions'] if ev and max(v[1] for v in ev)>=1000]
    if len(slow)>=2:fail('usability','long_tasks_ms',slow)
    f=info['finance']
    for z in f['charts']:
        if z['invalid']:fail('candle_render','ohlc_bounds',z)
        if z['geometry_errors']:fail('candle_render','price_coordinates',z['geometry_errors'])
    if f['component_review'] or f['named_invalid']:
        items['content_axis']['review']=True
    for v in items.values():
        v['label']=int(not v['findings'])
        if not v['label']:v['review']=False
    return items

def screen(a,cohort):
    out=previous(a,cohort)
    info=collect(a)
    items=refine(out['items'],info)
    hierarchy=read(H/'qc/hierarchy.json')
    out.update(profile='evidence15',checks=info,groups={g:min(items[k]['label'] for k in hierarchy[g]) for g in list(hierarchy)[:2]},
               review=[k for k,x in items.items() if x['review']])
    return out
