"""Optional K-line acceptance policy. No data selection, labels or model requests."""
import re
from copy import deepcopy
from common import D,read,digest
from inputs15 import page
from packet21 import evidence_root
from results16 import hierarchy,groups

EXEMPT=re.compile(r'静态|不.{0,6}(?:交互|悬停|悬浮|鼠标|浮窗)|无(?:须|需).{0,5}(?:交互|悬停|悬浮|鼠标|浮窗)|原生提示|(?:原生|浏览器).{0,5}title|static\b|no hover',re.I)
ACTIVE=re.compile(r'\b(?:addEventListener|on(?:mouse|touch|pointer)\w*|onfocus|onwheel|onhover|onload|requestAnimationFrame)\b|:hover|:focus|@import|<(?:iframe|link|animate|set|object|embed)\b|<script[^>]*\bsrc\s*=',re.I)
VIEWS=('base','priceLeft','priceRight','volLeft','volRight','bottomCorner')
DATE=re.compile(r'20\d\d[-/.年]\d{1,2}[-/.月]\d{1,2}')

def qualifies(q,source,titles,primary,native):
    if EXEMPT.search(q) or ACTIVE.search(source):return False
    if len(titles)<2 or len(primary)!=len(VIEWS) or len(native)!=2:return False
    if len(set(primary))!=1 or len(set(native))!=1:return False
    dates=set()
    for item in titles[:2]:
        if item.get('type')!='svg' or not item.get('visible'):return False
        text=item['txt']
        date=DATE.search(text)
        if not date or not all(k in text for k in ('开','收','高','低')):return False
        dates.add(date[0])
    return len(dates)==2 and abs(titles[0]['x']-titles[1]['x'])>=3

def evidence(a):
    root=evidence_root(a)
    native=D/'goal16/native'/a
    if not (native/'native.json').exists():return
    obs=read(native/'native.json')
    if len(obs['titles'])<2:return
    paths=[root/(k+'.jpg') for k in VIEWS]+[native/(k+'.jpg') for k in ('native0','native1')]
    if not all(p.is_file() and p.stat().st_size>0 for p in paths):return
    hashes=[digest(p.read_bytes()) for p in paths]
    if len(set(hashes[:6]))!=1 or hashes[6]!=hashes[7]:return
    data=read(root/'receipt.json')
    if data.get('errors') or data.get('blocked'):return
    if any(k not in data['states'] or data['states'][k].get('pop') for k in VIEWS):return
    q,source=page(a)
    if not qualifies(q,source,obs['titles'],hashes[:6],hashes[6:]):return
    return dict(dates=[DATE.search(t['txt'])[0] for t in obs['titles'][:2]],
                frames=[dict(path=str(p.relative_to(D)),sha=h) for p,h in zip(paths,hashes,strict=True)])

def apply(record):
    """Only the strict chart-interaction preset treats native-only feedback as inadequate."""
    if not record['items']['interaction']['label']:return record
    hv=record.get('checks',{}).get('hover29',{})
    decision=(hv.get('confirmed') or {}).get('result') or hv.get('initial') or {}
    if decision.get('surface') in ('popup','readout') and decision.get('changed')=='yes':return record
    proof=evidence(record['id'])
    if not proof:return record
    out=deepcopy(record)
    out['checks']['native37']=proof
    it=out['items']['interaction']
    it['findings'].append(['only_native_svg_title',proof])
    it.update(label=0,review=False,note='两个不同交易日的蜡烛仅有 SVG 原生 title。价格区、量区及蜡烛命中复测均未显示页面内浮窗或更新行情栏。')
    out['groups']={g:min(out['items'][k]['label'] for k in hierarchy[g]) for g in groups}
    out.update(keep=0,decision='不要')
    return out

def clipping(root):
    """Only two distinct dates with actual clipped text on the same edge in both viewports."""
    raw=read(root/'receipt.json')
    if raw.get('errors') or raw.get('blocked'):return
    observed=raw['hover29']
    for edge,i in [('top',1),('bottom',3)]:
        evidence=[]
        for width in (1280,1100):
            idle={x['hash'] for x in observed.get(f'w{width}_idle',{}).get('boxes',[])}
            dates=set()
            for side in ('L','R'):
                key=f'w{width}_{edge}{side}'
                at=observed.get(key,{})
                if not at.get('hit'):continue
                for bounds in at.get('boxes',[]):
                    if bounds['hash'] in idle or bounds['numeric']<3 or bounds['textClip'][i]<8:continue
                    for pop in raw['states'][key]['pop']:
                        if max(abs(a-b) for a,b in zip(pop[0],bounds['box'],strict=True))>2:continue
                        day=DATE.search(pop[1])
                        if not day or not re.search('开盘|收盘|成交量|最高|最低',pop[1]):continue
                        dates.add(day[0])
                        path=root/(key+'.jpg')
                        evidence.append(dict(frame=key,date=day[0],lost=bounds['textClip'][i],
                                             path=str(path.relative_to(D)),sha=digest(path.read_bytes())))
                        break
                    if evidence and evidence[-1]['frame']==key:break
            if len(dates)!=2:break
        if len(evidence)==4:return dict(edge=edge,images=evidence)

def mark(record,key,proof,message):
    result=deepcopy(record)
    result['checks'][key]=proof
    item=result['items']['interaction']
    item['findings'].append([key,proof])
    item.update(label=0,review=False,note=message)
    result['groups']={g:min(result['items'][k]['label'] for k in hierarchy[g]) for g in groups}
    result.update(keep=0,decision='不要')
    return result

def finish(record,hover_root,zoom_probe):
    if not record['keep']:return record
    result=apply(record)
    if not result['keep']:return result
    clipped=clipping(hover_root)
    if clipped:
        side='上' if clipped['edge']=='top' else '下'
        return mark(result,'hoverClip37',clipped,f'两种视口左右两次悬停时，不同交易日的行情正文都在{side}沿被裁掉至少 8 像素。')
    probe=zoom_probe()
    if probe and probe['verified']:
        return mark(result,'wheel37',probe,'放大后连续两轮反向滚动，图表接收了事件，但横轴日期和可见柱数均未恢复。')
    if probe:
        result=deepcopy(result)
        result['checks']['wheel37']=probe
    return result

def after_review(record,tip,run_root,slots,ts):
    import time
    from zoom37 import eligible,collect
    from hover29 import BASE
    a=record['id']
    def additional():
        if not eligible(page(a)[1]):return
        with slots:
            start=time.monotonic()
            proof=collect(a,run_root)
            ts['zoom_probe_seconds']=time.monotonic()-start
            return proof
    dest=BASE/a
    if tip['retarget']:dest=dest/'retarget'
    result=finish(record,dest,additional)
    ts['done']=time.time()
    return result
