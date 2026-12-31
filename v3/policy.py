"""Measured gesture and layout checks provided alongside independent vision."""
from enhance import *
UI_RULE="""只看桌面图面，区间数字、涨跌统计、比较结论等金融项完全另审，不能扣UI。units只在题面明确要成交量单位时检查，不能因接口没写手或股扣组件或交互。只有contract写昨收才硬性要求昨收数值，较前收变化给涨跌就行。只要多点实际更新且有效读数、相应动作实测成立，就算通过；个别落空可看复测。拖动放大允许底部两端手柄，明确框选则只接受主图或开启框选后操作。缩放跨度变化1个交易日就可生效，主图右侧留白时只看左与中。actions为代码量测，若同时有其他缺字段等反例仍扣。无需每个刻度都验证。
独立识图及局部图有幻觉，特别容易把正常引线、相邻的坐标轴刻度、临时浮窗、底部日期省略格式当成压字。优先看实际绘制值与局部读数对比。只在文字互压、引线或蜡烛穿过字形导致难读才扣candle_text_overlap；无证据的疑似箭头贴到数字不扣。axis_text_overlap必须有两个相邻静态刻度相压，十字线、动态标签压到刻度正常。图层遮挡须有固定数据栏、价格带、量柱等覆盖无法读的具体内容，贴在一起且可辨不算遮挡。edge_clipping注意区分图内文字实测越框和截图局部边缘，短日期“2月”“5日”并非截字。拖选跑偏使标记随位置离开画面不能重扣裁切，只有稳定图窗仍露半截才扣。量图若异常缩为基线或遮住大批K线需要报告。组件按题面，未要求均线或量图不强加，极值圈注不强求同时在图内显示日期和数值，悬停可查也可。不同图窗默认长度不直接扣组件。稳定性看交互前后大面积空白、控件卡死。已有正常图面与数值佐证且无反例可判通过。"""
def measure(packet):
    spec=packet.get('contract')
    if not spec:return {}
    evidence={}
    required=spec['悬停必查字段']
    probes=[packet[key] for key in ('main','extra','special_probe') if key in packet]
    samples=packet['main']['samples']
    text=' '.join(r['text'] for r in samples)
    if '昨收' in required and re.search(r'前收\s*20\d\d-',text) and not re.search(r'(?:昨收|前收)(?:盘价?)?\s*[:：]?\s*\d+\.\d+',text):
        evidence['missing']='只有前收日期，未显示昨收价格'
    if '量含单位' in required and re.search('单位未标注|未标注单位|未给出单位',text):
        evidence['missing']='明确要求量含单位，悬停显示未标注'
    for s in samples:
        raw=packet['main']['check_days'].get(s['day'])
        value=s['values'].get(4,s['values'].get('4'))
        if raw and value and float(value)>0 and abs(float(raw[5])/float(value)-100)<.3 and re.search(r'量\s*[\d,]+\s*手',s['text']):
            evidence['verify_volume']=[raw[0],raw[5],value,'原始量到手缩小100倍，查原文有无声明原始量本身是手再判定']
    for op in spec['区间操作'].split('|'):
        hits=[]
        for probe in probes:
            for i,name,path in probe['paths']:
                if op!=name:continue
                m=probe['motion']
                pre=m.get('zoom'+str(i),m['pre'+str(i)])[:3] if path=='zoom-pan' else m['pre'+str(i)][:3]
                end=m.get('after'+str(i)+op,[None]*3)[:3]
                ok=None
                if path=='zoom-pan':
                    pairs=[(l,r) for l,r in zip(pre,end) if l!=None and r!=None]
                    if len(pairs)>=2:
                        delta=[r-l for l,r in pairs]
                        if sum(v>0 for v in delta)>=2 or sum(v<0 for v in delta)>=2:ok=True
                        elif delta==[0]*len(pairs):ok=False
                elif None not in pre and pre[0]<pre[1]<pre[2]:
                    if None not in end:
                        spread=end[2]-end[0]
                        ok=end[0]<end[1]<end[2] and spread<pre[2]-pre[0]
                        if path.endswith('select'):
                            ok=ok and end[0]-1<=pre[1]<=end[2]+1
                        elif '框选' in op:ok=False
                        elif path=='bottom':ok=None
                    elif path.endswith('select') and end[1]!=None and abs(end[1]-pre[1])>(pre[2]-pre[0])*.52:ok=False
                if path=='wheel' and pre[0]==None and None not in pre[1:]+end[1:] and end[2]>end[1]:
                    ok=end[2]-end[1]<pre[2]-pre[1]
                hits.append([ok,path,pre,end])
        if hits:
            evidence[op]=dict(repeated=sum(h[0] is True for h in hits)>=2,
                              failed=len(hits)>=2 and all(h[0] is False for h in hits),detail=hits)
    return evidence

def finalize(v,packet):
    if 'contract' not in packet:return {}
    old={}
    def change(key,new):
        if v[key][0]!=new[0]:
            old[key]=v[key]
            v[key]=new
    actions=packet['actions']
    failures=[(op,t['detail'][0]) for op,t in actions.items() if isinstance(t,dict) and t['failed']]
    if failures:change('interaction',[0,'重复操作未满足指定手势、跨度和选区中点要求 '+str(failures)])
    if actions.get('missing'):change('interaction',[0,actions['missing']])
    if 'verify_volume' in actions and re.search(r'(原始|接口|原值).{0,13}(?:为手|单位为手|单位[：:]手|按手)',packet['page']):
        change('interaction',[0,'原值声明手，实测再除100 '+str(actions['verify_volume'][:3])])
    for _,name,x,y,t,spill in packet['labels_at_edges']:
        if (name=='top' or '缩放' in name or '平移' in name or '浏览' in name) and 12<=spill<=len(t)*8-3 and len(t)>=6 and re.search('高|低|最新|买入|量峰|^B[0-9]',t):
            change('edge_clipping',[0,f'{name} 标注「{t}」超出画布 {spill}px，见局部图'])
            break
    return old
def prepare_ui(packet):
    packet['actions']=measure(packet)
    # Omit transient drawings from failed range changes.
    if any(t.get('failed') for t in packet['actions'].values() if isinstance(t,dict)):
        packet['labels_at_edges']=[r for r in packet['labels_at_edges'] if r[1]=='top']
    return packet

