"""Evidence exceptions to isolated visual alarms, independent of any labels."""
import copy
import re
from common import D,digest
from results16 import hierarchy,groups

def normal_crossing(text):
    """A moving average behind a candle may disappear inside its body."""
    if not re.search(r'MA\s*\d+|均线|移动平均线',text,re.I):return False
    if not re.search(r'蜡烛|实体|柱体|K线',text,re.I):return False
    # Preserve mixed or material findings. Do not excuse an obscured candlestick.
    if re.search(r'；|;|此外|另有|同时|浮窗|轴|文字|格线|网格|刻度|量柱|成交量|标签|气泡|标[签注记]|图标|色块|无法辨|读不|坐标|不清|振幅|丢失|跨区|错误|滑块|最高|最低|日期|虚线|极值|图例',text):
        return False
    if re.search(r'(?:遮挡|盖住|遮住|遮蔽|压住|掩盖).{0,10}(?:蜡烛|实体|K线|影线)',text):
        return False
    return bool(re.search(r'(?:均线|MA\s*\d+|折线).{0,35}被.{0,8}(?:实体|蜡烛|柱体|K线).{0,4}(?:遮断|挡住|覆盖|遮挡|遮住)',text,re.I))

def reachable(a,expert,states):
    match=re.fullmatch(r'width(\d+)',expert['frame'] or '')
    if not match:return False
    width=match[1]
    obs=states.get(width)
    text=expert['reason']
    if not obs or not re.search('右端|右边|右侧|右界',text):return False
    if re.search(r'左侧|左端|上沿|下沿|底边|滑块|浮窗|缩放|悬停|仍然|滚动后|平移后|多处|此外|另有|；|顶部|底部|极值',text):return False
    if any(w!=width for w in re.findall(r'(?:width|宽度)?(\d{3,4})(?=\s*(?:宽|px|像素))',text)):return False
    if obs['dx']<4 or obs['right']>obs['visible']+1:return False
    expected={'scroll27/'+a+'/'+s+width+'.jpg' for s in ('left','right')}
    if set(obs['images'])!=expected:return False
    for name,h in obs['images'].items():
        f=(D/name).resolve()
        if not f.is_relative_to(D) or digest(f.read_bytes())!=h:raise ValueError('invalid scroll evidence')
    return True

def adjust(record,states):
    out=copy.deepcopy(record)
    items=out['items']
    out['checks']['horizontalScroll']=states
    for key in ['edge_clipping','element_overlay']:
        v=items[key]
        if v['label'] or v.get('browser') or len(v['findings'])!=1:continue
        tag,text=v['findings'][0]
        if tag!='vision' or text!=v['expert']['reason'] or v['expert']['label']!=0:continue
        if key=='element_overlay' and normal_crossing(text):
            note='仅均线在蜡烛实体下方局部中断，保留复核，不据此判图层遮挡。'
        elif key=='edge_clipping' and reachable(out['id'],v['expert'],states):
            note='同宽度真实横滚到右端，图框已进入可视区域。保留首屏和横滚截图供复核。'
        else:continue
        v.update(provisional=v['findings'],note=note,label=1,review=True,findings=[])
    out['groups']={g:min(items[k]['label'] for k in hierarchy[g]) for g in groups}
    out['review']=[k for k,v in items.items() if v['review']]
    return out
