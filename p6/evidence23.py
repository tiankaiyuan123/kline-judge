"""Attach narrow, observed failures and mark unconfirmed boundary cases for review."""
from common import *
from boundary23 import frames
from ink23 import ROOT,facts

def confirmed(a):
    # A background close to a single label may be an unrelated drawing.
    # Require two independent price annotations outside their own frames on the same side.
    records=facts(a)
    for side in ('top','bottom'):
        distinct={t['kind']:t for t in records if t['kind'] in ('high','low') and t[side]>=2
                  and t['frame'][3]-t['frame'][1]>=10}
        if len(distinct)==2 and distinct['high']['frame']!=distinct['low']['frame']:
            return list(distinct.values())
    return []

def attach(a,role):
    images,fact=frames(a,role)
    if role=='interaction':
        from sieve23 import select
        for kind,record in select(a).items():
            k='grid'+kind
            pic=D/record.pop('image')
            if not any(same==pic for _,same in images):
                images.append((k,pic))
                fact[k]=record
        observed=facts(a)
        for t in observed[:2]:
            k=t['kind']+'Ink'
            images.append((k,ROOT/a/(k+'.jpg')))
        if observed:fact['textInFrame']=observed[:2]
    if not fact:return images,''
    return images,' 额外定向补测。gridtag、gridbody 是边界候选。plot 来自网格线，不一定是图框。仅超出首末网格且仍在图内不扣，需看到确实侵入刻度、邻区或框外。boundary 是追踪极值到图边的画面，labelToEdgePx 是文字到图表外沿的水平距离，负数仅代表越出测量范围。leftEnd/rightEnd 是刚开始拖动端点。Ink 图为标注近景，glyph 与 frame 是文字笔画和其底框的屏幕坐标，top 或 bottom 为正表示超出对应边。与截图对照，不能把局部图边缘当作网页裁切。'+json.dumps(fact,ensure_ascii=False)

def apply(a,record):
    hits=confirmed(a)
    record['checks']['label_frame']=dict(measured=facts(a),confirmed=bool(hits))
    if hits:
        t=record['items']['usability']
        proof=dict(evidence=hits,images=[str((ROOT/a/(v['kind']+'Ink.jpg')).relative_to(D)) for v in hits])
        assert all((D/p).is_file() for p in proof['images'])
        if not any(k=='text_outside_badge' for k,_ in t['findings']):
            t['findings'].append(['text_outside_badge',proof])
        t.update(label=0,review=False)
        from results16 import groups,hierarchy
        record['groups']={g:min(record['items'][k]['label'] for k in hierarchy[g]) for g in groups}
        record['review']=[k for k,x in record['items'].items() if x['review']]
    return record
