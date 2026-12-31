"""Resolve duplicate categories without deleting the original expert observation."""
import re

def reconcile(items,hits,requirements):
    def exclude(key,note):
        item=items[key]
        if not item['findings'] or any(code!='vision' for code,_ in item['findings']):return
        item.update(label=1,review=True,provisional=item['findings'],note=note,findings=[])
    text=items['candle_text_overlap']['visual']
    if 'element_overlay' in hits and re.search('工具栏|工具按钮|工具箱|还原图标|重置图标',text) and not re.search('影线|实体|量柱|成交量|另[有外]|同时.*蜡烛',text):
        exclude('candle_text_overlap','文字和工具按钮的同一处重叠已记入图层遮挡')
    if 'axis_text_overlap' in hits and re.search('(刻度|价签).*(刻度|价签)',text) and not re.search('影线|实体|量柱|蜡烛|K线',text):
        exclude('candle_text_overlap','轴侧两个数值相交已记入坐标轴叠字')
    w=items['candle_render']['visual']
    if re.search('图例',w) and re.search('收盘价.*折线|均线.*配色|基准.*颜色',w) and not re.search('实体|上下影|阳线|阴线|柱体|涨跌色',w):
        exclude('candle_render','附加曲线的图例和颜色有出入，未指明蜡烛本身有误')
    for key,t in items.items():
        w=t['visual']
        if re.search('相对表现子图|相对表现副图|超额收益子图',w) and not re.search('主图|蜡烛|量柱',w):
            exclude(key,'辅助图的独立问题，保留原报告')
        if re.search('窄屏|width768|width1024|after390|after720',w) and not re.search('手机|窄屏|移动端|自适应|响应式',' '.join(requirements['must'])):
            if not re.search('初始|桌面|base|1280|zoom[012]|选区|拖选|放大后',w):
                exclude(key,'题面未要求窄屏，单列适配问题')
        assert t['label']==int(not t['findings'])
