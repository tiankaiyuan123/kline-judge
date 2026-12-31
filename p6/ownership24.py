"""Identify repeated descriptions of one visual event. No model scores or annotation access."""
import re,copy
def identifiers(text):
    return set(re.findall(r'(?<![\d.])\d+\.\d+(?![\d.])|20\d\d[-/]\d\d[-/]\d\d',text))
def kinds(text):
    result=set()
    if re.search(r'工具栏|工具箱|还原按钮|重置图标',text) and re.search(r'最[高低]|极值|价格标注',text):
        result.add('tool_and_label')
    if re.search(r'圆点|标记点|红点|绿点|圆圈|三角形',text) and re.search(r'压|盖|遮|重叠|相交',text) and re.search(r'文字|笔画|数字|字符|价签',text):
        result.add('marker_and_text')
    if re.search(r'虚线|最新价线|参考线|收盘价线',text) and re.search(r'量柱|成交量|量区',text) and re.search(r'横穿|溢出|飘出|侵入|进入|穿过|落入',text):
        result.add('price_and_volume')
    return result

def assign(record):
    r=copy.deepcopy(record)
    it=r['items']
    duplicate=it['usability']
    if not duplicate['findings'] or any(z[0]!='vision' for z in duplicate['findings']):return r
    text=duplicate['visual']
    if re.search(r'模糊|卡顿|停滞|空白|不居中|不铺满|不可操作|缩略|另有|另外|另[一处]|此外|消失|无响应|底框|超出容器|越出画布',text):return r
    events=kinds(text)
    if len(events)!=1:return r
    event=next(iter(events))
    owner='candle_text_overlap' if event=='marker_and_text' else 'element_overlay'
    main=it[owner]
    if not main['findings']:return r
    sources=[main['visual']]
    if event=='tool_and_label' and any(t[0]=='geometry' for t in main['findings']):
        # The physical detector knows the toolbar bounds but has no price text.
        # Require a separate image-based description of that same mark.
        sources.append(it['candle_text_overlap']['visual'])
    for other in sources:
        common=identifiers(text)&identifiers(other)
        if not common or event not in kinds(other):continue
        duplicate.update(label=1,review=True,provisional=duplicate['findings'],findings=[],
                         note='同一位置和数值的碰撞已计入另一项，保留原始观察')
        r['checks']['same_event']=dict(category=event,owner=owner,matching=sorted(common))
        r['review']=[k for k,x in it.items() if x['review']]
        for i,g in enumerate(r['groups']):
            r['groups'][g]=min(x['label'] for x in list(it.values())[4*i:4*i+4])
        return r
    return r
