"""Operational consensus. Keep observations alongside every adjudication."""
import re
from boundary16 import dynamic_dates
from hover16 import overflow
from switch16 import missing

def apply(a,items,info):
    def issue(k,code,evidence):
        x=items[k]
        x['findings'].append([code,evidence])
        x.update(label=0,review=False)
    def uncertain(k,note):
        x=items[k]
        if not x['findings'] or any(f[0]!='vision' for f in x['findings']):return
        x.update(label=1,review=True,provisional=x['findings'],findings=[],note=note)
    if evidence:=dynamic_dates(a):
        issue('interaction','two_dynamic_axis_dates',evidence)
    if clips:=overflow(a):
        info['laptop_hover']=clips
        if len(clips)>=2:issue('interaction','clipped_popup_twice',clips)
        elif items['interaction']['label']:items['interaction']['review']=True
    if blank:=missing(a):
        info['window_check']=blank
        if len(blank)>=2:issue('usability','empty_price_panel_after_switch',blank)
        if len(blank)>=2 and re.search('空白|消失|消隐|空网格|空图|没有蜡烛',items['interaction']['visual']):
            uncertain('interaction','切换空图已记入布局与操作稳定性')
    why=items['content_axis']['visual']
    if re.search('边界|上下界|上界|下界|极端刻度|网格|水平线|价格刻度.*覆盖|纵轴.*(最高|最低)',why) and not re.search(r'0\.01(?!\d)|标注缺失|缺少(?:了)?(?:成交量|均线|MA|标记)|未(?:画|绘制|提供|显示)(?:成交量|均线|MA|标记)|蜡烛图缺失|图例.*不符|刻度倒置|刻度错位',why):
        uncertain('content_axis','外层水平边线或末格间距不足以证明坐标轴错误，保留复核')
    why=items['candle_render']['visual']
    if re.search('空心.*贯穿|成交量柱.*颜色|量柱.*配色|极值.*间隙',why):
        uncertain('candle_render','需核实绘制约定或涨跌基准')
    for k in ('candle_text_overlap','edge_clipping','axis_text_overlap','element_overlay'):
        why=items[k]['visual']
        if re.search('对比图|对比曲线|相对走势|对比.*折线图|表格标题|顶部摘要|导航栏',why) and not re.search('主图.*(?:重叠|被裁)|蜡烛.*被裁',why):
            uncertain(k,'辅助图或页面摘要，尚未证实主图有同样问题')
    layout=items['usability']['visual']
    if re.search('量级|单位|万手|亿股|万股|数量级|小数位',layout) and not re.search('消失|卡住|重叠|被裁|超出容器|越出图|阻塞|不铺满',layout):
        uncertain('usability','成交量单位或十字线读数需核对换算，未发现布局损坏')
    elif re.search('对比.*折线|对比图|侧栏|摘要卡',layout) and not re.search('主图.*(超出|越界|卡顿)',layout):
        uncertain('usability','仅辅助区域有异常，主图操作未受影响')
    elif re.search('极值|最高|最低',layout) and re.search('截断|裁切|被裁|裁剪',layout) and not items['edge_clipping']['label'] and not re.search('蜡烛.{0,8}(超出|越过)|卡顿|不铺满|消失|空白',layout):
        uncertain('usability','极值标签裁切已记在边缘裁切，未发现第二种布局后果')
    elif re.search('间距|粘连|紧贴',layout) and not re.search('重叠|无法辨认|不可读|越界|卡顿|遮住',layout):
        uncertain('usability','仅间距偏小，内容仍能辨认')
    for k,x in items.items():
        assert x['label']==int(not x['findings'])
    return items
