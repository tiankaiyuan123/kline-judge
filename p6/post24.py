"""Deterministic, content-based post-checks on the unchanged judge response."""
from common import *
from ownership24 import assign
from axis24 import detect
from pane24 import facts
import copy
def desktop_evidence(item):
    if not item.get('provisional') or not item['label'] or '题面未要求窄屏' not in item.get('note',''):return False
    frame=item['expert']['frame']
    if not frame or re.search(r'width|narrow|after\d+|phone|mobile',frame,re.I):return False
    reason=item['expert']['reason']
    first=re.split(r'；|。|另外|另在|此外',reason)[0]
    if re.search(r'宽度|窄屏|width\d|手机|移动端|after\d',first):return False
    return bool(re.search('遮|重叠|截断|实质相交|被裁|缺失|压盖|压住|切掉|越出|溢出',first))
def apply(row):
    r=copy.deepcopy(row);a=r['id']
    checks=r['checks'];items=r['items']
    for k,v in items.items():
        if desktop_evidence(v):
            v.update(label=0,review=False,findings=v['provisional'],note='主证据来自桌面帧，另有窄屏说明')
            checks.setdefault('desktop_restored',[]).append(k)
    hit=detect(a)
    if hit:
        v=items['axis_text_overlap']
        if not any(f[0]=='price_badge' for f in v['findings']):v['findings'].append(['price_badge',hit])
        v.update(label=0,review=False)
        checks['badge_overlap']=hit
    checks['lower_panel']=facts(a)
    r=assign(r)
    for i,g in enumerate(r['groups']):
        r['groups'][g]=min(v['label'] for v in list(r['items'].values())[4*i:4*i+4])
    r['review']=[k for k,v in r['items'].items() if v['review']]
    return r
