"""Route visual measurements to the actual frame, retain the V28 review contract."""
from auto28 import check_packet,validate,finalize,needs_check
from kline26 import packet,save_once,G
from common import D,digest,read
from policy30 import panel_required
from retry_live28d import clean
from compact28d import compact
from binary28 import INSTRUCTION
import json,re
def build(v):
    rows,pics,_=check_packet([compact(v)])
    a=v['id'];row=rows[0]
    def attach(p):
        p=p.resolve()
        if not p.is_relative_to(D) or not p.is_file():raise ValueError('missing original state')
        for i,(_,old) in enumerate(pics,1):
            if old.resolve()==p:return i
        name='Q1-P'+str(len(pics)+1)
        row['images'].append(name);pics.append((name,p))
        return len(pics)
    for ref in row['checks']:
        k=ref.get('rule','')
        if re.fullmatch(r'wheel[0-9]+|initial|leftpanConfirm|rightpanConfirm',k):
            ref['images']=[attach(D/'repeat10'/a/(k+'.jpg'))]
        if k=='escaped':
            stage=next(f[1][0] for f in v['items'][ref['item']]['findings'] if f[0]==k)
            if not re.fullmatch('[a-zA-Z0-9_-]+',stage):raise ValueError('unknown state')
            ref['images']=[attach(D/'check13'/a/(stage+'.jpg'))]
    if not v['items']['interaction']['label']:
        q=read(D/'originals'/a/'index.json')['query']
        row['independentVolumeRequested']=panel_required(q,v['requirements'])
        row['comparison']={key:attach(D/'drag22'/a/(key+'.jpg')) for key in ('lowLeft','highRight','cleared') if (D/'drag22'/a/(key+'.jpg')).exists()}
    prompt=INSTRUCTION.split('以下按顺序')[0]+""" 复核时，几何报警要看同一操作下的图片，不能拿不同窗口宽度的图当证据。comparison 的 lowLeft、highRight 是主图左右悬停，cleared 是鼠标移出。若主图在两个不同日期能显示不同的完整开高低收及成交量，且 independentVolumeRequested 为 false，不能只因下方量柱无独立入口而淘汰。需要分清浮窗越出图卡与浮窗文字超出视口、被裁切，后者必须拦截。坐标轴叠字、拖选卡死或读数错位不可因悬停正常豁免。输出简短证据，不要逐根枚举。"""+json.dumps(rows,ensure_ascii=False)
    if len(pics)>12 or len(prompt)>14000 or sum(p.stat().st_size for _,p in pics)>6500000:raise ValueError('oversize')
    return rows,pics,prompt

def screen(c,run,v):
    if not needs_check(v):return finalize(v)
    rows,pics,prompt=build(v)
    task='verify-'+digest(v['id'].encode())[:24]
    reply=c.call(run,task,prompt,pics,lambda x:validate(rows,x))
    validate(rows,reply)
    meta=packet(G/run,task)
    case=reply['cases'][0]
    frame=meta['images'][case['image']-1]
    return finalize(v,dict(case,path=frame['path'],signature=meta['request'],receipt=meta['response']))
