"""Build a numeric-only supplement from local plots. Do not send HTML or source text."""
from common import D,read
import re
def measure(a,requirement):
    path=D/'check15'/a
    obj=read(path/('states.json' if (path/'states.json').exists() else 'partial.json'))
    checks={}
    for stage,action in obj['actions']:
        if action and stage in ('in','panL','panR','out','reset'):
            checks[stage]=max(round(v[1]) for v in action)
    must=' '.join(requirement['must'])
    series=[r for c in obj['states']['initial'].get('charts',[]) for r in c['series']]
    bars=[r for r in series if r['kind']=='candlestick' and r.get('bars')]
    facts={'操作长任务毫秒':checks,'明确要求': [k for k,p in [('量图','成交量|量柱'),('极值','标记|标注|标出'),('交互','悬停|鼠标|交互'),('放大','放大|缩放')] if re.search(p,must)]}
    if bars:
        facts.update(可读蜡烛数=sum(len(b['bars']) for b in bars),含柱形系列=any(r['kind']=='bar' for r in series),
                     高低值不包住开收的条数=sum(len(b['invalid']) for b in bars),
                     高低坐标与数据错位条数=sum(len(b['errors']) for b in bars))
    from boundary16 import overlap
    facts['最低价标签进入量区标题附近的帧']=[key for group,key,*_ in overlap(a) if group=='check15' and key in ['panL','panR']]
    return facts
COMMON="""同一处异常只按主要影响扣一次。普通十字线、浮窗正常覆盖数据、均线穿过蜡烛、上下两张子图各有日期且互不干扰，都不算错。不得把相邻正常留白当成遮挡。注意半透明浮窗、图上方的行情栏、价格和量图的提示是否确实能读清。"""
FOCUS={
'visual':'检查全区间、放大、拖选、左右平移后新的左端日期。轴旁读数框只在实际挡住数据且妨碍阅读时算。图内最高低标注随缩放漂到画布外由布局项处理。区间端点日期在拖动中被裁切仍属于裁切。',
'interaction':'extraL、extraR 是进一步放大再往两侧平移。仔细寻找被甩出图外的极值标注、越过轴线的蜡烛、容器内多余缩略图。仅浮窗位置恒定但数值随指针改变也需说明其位置。至少两个操作均出现超过一秒的主线程阻塞才据此认定卡顿。图上重复动态日期若在同图区出现或干扰阅读才扣。',
'finance':'端点仅最后一格间隔不同、加密或显示非整数不能扣分，需指出刻度为何确实误导读数、相距仅0.01或压字。明确指出缺的是上界、下界或两者，检查浅色边线。仅数据异常未影响绘制时交由数据核对单列。'}
FOCUS['finance']+=' 不以空心阳线中有竖线、量柱和K线颜色不一致、极值圆点与柱体之间存在间隙作为错误依据。它们可能是绘图约定、使用前收判色或标记留白。只扣可复现的蜡烛异常，如实体缺失、异常灰柱未解释且并非平盘、明示图例与开收矛盾等。横线未恰好经过最高价不代表K线缺失。'
