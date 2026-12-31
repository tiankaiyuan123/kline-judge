"""Conservative final adjudication. No reference labels, query IDs or ticker-specific rules."""
from pathlib import Path
from copy import deepcopy
import json,re

D=Path(__file__).resolve().parent
DATE=re.compile(r'20\d\d[-/.年]\d{1,2}[-/.月]\d{1,2}')
VOL=re.compile(r'成交量\s*[:：]?\s*([0-9][\d,.]*)\s*([千亿万]*[股手]?)')
SUB=re.compile(r'量能区|量图|量柱|量区|量能图|成交量[区图柱窗]|副图|子图|下图|下方.{0,6}(?:成交量|量能)|[Vv]olume (?:pane|panel)|[Ll]ower panel')
MISSING=re.compile(r'失灵|无.{0,16}(?:反馈|浮窗|响应|十字线)|未.{0,8}(?:更新|响应|显示|触发|联动)')
HARM=re.compile(r'遮|裁|挡|截|越界|错位|重叠|滞留|残留|卡死|丢失|不符|不一致|冻结|过界|溢出|挤压|错误|无法拖|不能拖|拖不|缩放失|重复|漂移|偏移|盖住|空白|缺字段|缺少字段|停止|乱跳|偏差|平移失败|越出|联动失败')
def read(p):return json.loads(p.read_text())
def panel_required(query,requirements):
    # A separate interaction surface is stronger than "show volume".
    return bool(SUB.search(query+' '+' '.join(map(str,requirements.get('must',[])))))

def changed_ohlcv(traces):
    evidence=[]
    for name in ('lowLeft','highRight'):
        state=traces.get(name,{})
        pops=state.get('pop',[])
        if len(pops)!=1:return
        box,text,_,clip,opacity=pops[0]
        if not (float(opacity)>.9 and box[0]>=max(clip[0],0) and box[1]>=max(clip[1],0)
                and box[2]<=min(clip[2],1280) and box[3]<=min(clip[3],900)):return
        date=DATE.search(text); volume=VOL.search(text)
        if not date or not volume or not all(re.search('(?:'+k+')'+r'\s*[:：]?\s*\d',text) for k in ('开盘|开','最高|高','最低|低','收盘|收')):return
        evidence.append([name,date.group(),volume.group(0)])
    if 'cleared' not in traces or traces['cleared'].get('pop')!=[]:return
    if evidence[0][1]==evidence[1][1] or evidence[0][2]==evidence[1][2]:return
    return evidence

def optional_only(query,requirements,review,items,states,audit):
    if panel_required(query,requirements):return
    if not review or review.get('confirmed')!=['interaction'] or review.get('keep')!=0:return
    if [k for k,x in items.items() if not x['label']]!=['interaction']:return
    if {x[0] for x in items['interaction']['findings']}-{'vision','volume_hover_absent'}:return
    msg=review['reason']
    if not SUB.search(msg) or not MISSING.search(msg) or HARM.search(msg):return
    if not re.search('价格区|上方|主图|K线区',msg) or not re.search(r'正常|可随|能随|可更新|同步更新',msg):return
    if re.search(r'拖选|拖动|平移|缩放|打不开|无响应的主图|价格区无',msg):return
    if not audit or audit.get('errors') or audit.get('blocked'):return
    samples=audit['samples']
    if len(samples)!=12 or any(not x['hit'] or x['bounds'] for x in samples):return
    return changed_ohlcv(states)

def evaluate(record,root=D):
    if record['keep'] or not record.get('automaticReview'):return record
    if record.get('checks',{}).get('hover29',{}).get('issue'):return record
    if record['automaticReview']['confirmed']!=['interaction']:return record
    a=record['id']
    if not re.fullmatch(r'[A-Za-z0-9_-]+',a):raise ValueError('invalid sample')
    paths=[root/'originals'/a/'index.json',root/'drag22'/a/'receipt.json',root/'edge_hover29'/a/'audit-v3.json']
    if not all(p.is_file() for p in paths):return record
    meta,drag,audit=map(read,paths)
    if drag.get('errors') or drag.get('blocked'):return record
    proof=optional_only(meta['query'],record['requirements'],record['automaticReview'],record['items'],drag['states'],audit)
    if not proof:return record
    out=deepcopy(record)
    item=out['items']['interaction']
    out['checks']['volume30']=dict(evidence=proof,prior=item['findings'],policy='optional_volume_panel')
    item.update(label=1,findings=[],note='主图两处悬停分别显示不同日期、开高低收和成交量，移出后清除。题目未要求独立量图交互。')
    from results16 import groups,hierarchy
    out['groups']={g:min(out['items'][k]['label'] for k in hierarchy[g]) for g in groups}
    out['keep']=min(out['groups'].values())
    out['decision']='要' if out['keep'] else '不要'
    return out
