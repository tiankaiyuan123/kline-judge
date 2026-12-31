"""Pure evidence adjudication. Replays do not receive annotations."""
from visual import D,H,read,re
from findings13 import probes13
from evidence12 import screen as previous

def combine(items,observations,states):
    import copy
    result=copy.deepcopy(items)
    values=list(result.values())
    def flag(j,code,value):
        values[j]['findings'].append([code,value])
    def hold(j):
        values[j]['review']=True
        values[j]['findings']=[]
    def dated_popup(k):
        return [p for p in states[k]['pop'] if re.search(r'20\d\d[-/年]',p[1]) and re.search('开盘|成交|收盘|最高|开 ',p[1])]
    for j in [1,3]:
        for code,v in observations[j].items():
            if code=='volume_scale' and not values[j]['visual']:
                values[j]['review']=True
            else:
                flag(j,code,v)
    if "underfill" in observations[7]:
        flag(7,"underfill",observations[7]["underfill"])
    if 'escaped' in observations[7] and not values[3]['findings']:
        flag(7,'escaped',observations[7]['escaped'])
    if values[0]['findings'] and all(f[0]=='mark_bar' for f in values[0]['findings']):
        marks=[f[1][1] for f in values[0]['findings']]
        if not any(re.search('买入|卖出|保本|成本|建仓|定投',m) for m in marks):
            hold(0)
    desc=values[2]['visual']
    if values[2]['findings'] and all(z[0]=='vision' for z in values[2]['findings']):
        if re.search('浮窗|提示框',desc) and not re.search('动态|悬停日期|滑块|量柱|蜡烛|遮挡.*操作|控件|交互区|极值|图例|状态文字|两处|完全被挡|仅.{0,3}侧露出',desc):
            hold(2)
    desc=values[4]['visual']
    if values[4]['findings']:
        if 'double' not in values[4]['browser'] and re.search('量图.*(无反馈|未出现)',desc) and all(dated_popup(k) for k in ('volL','volR')):
            hold(4)
        if '无法确认' in desc and not values[4]['browser'].get('outside'):
            hold(4)
    ev=values[4]['browser']
    if ('transparent' in ev and ev['transparent'][-1].endswith(', 0)') and '透明' not in desc
        and not set(ev).intersection({'outside','tooltip_out','still'})
        and len(ev.get('double',[None,[]])[1])<3):
        hold(4)
    for k in ['selected','outside','unchanged']:
        if k not in observations[4]:continue
        if (k=='selected' and not re.search('选中|选区',desc)) or (k=='unchanged' and not re.search('未出现|无响应|未显示',desc)):
            values[4]['review']=True
            continue
        flag(4,k,observations[4][k])
    tips=[dated_popup(k) for k in ('priceL','priceR','volL','volR')]
    if all(tips) and len({tuple(p[0][0][:2]) for p in tips})==1 and len({p[0][1] for p in tips})>1:
        values[4]['review']=True
        values[4]['fixed_popup']=tips[0][0][0]
    if re.search('错误重复联动|错误同步',desc):
        flag(4,'cross_panel',desc)
    for j,x in enumerate(values):
        x['label']=int(not x['findings'])
        x['review']=bool(x['label'] and x['review'])
        if observations[j]:x['probe13']=observations[j]
    return result

def screen(a,cohort):
    from batch13 import replay
    old=previous(a,cohort)
    replay(a)
    states=read(D/'check13'/a/'states.json')['states']
    items=combine(old['items'],probes13(a),states)
    hierarchy=read(H/'qc/hierarchy.json')
    return dict(old,profile='evidence13',items=items,
                groups={g:min(items[k]['label'] for k in hierarchy[g]) for g in list(hierarchy)[:2]},
                review=[k for k,x in items.items() if x['review']])
