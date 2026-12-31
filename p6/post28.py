"""Two small V27 overrides. Only deterministic browser measurements may change a grade."""
from copy import deepcopy

from common import D, read, digest
from results16 import groups, hierarchy
from probe28 import PROBE, package


def volume_missing(obs: dict) -> bool:
    trials = obs['trials']
    if [t['role'] for t in trials] != ['main', 'volume']:
        return False
    main, sub = [t['points'] for t in trials]
    if any(len(seq) != 6 or not all(p['hit'] for p in seq[1:5]) for seq in (main,sub)):
        return False
    panels = obs['panels']
    price = max(panels, key=lambda t:t['w']*t['h'])
    panel = next(t for t in panels if t['i'] == trials[1]['panel'])
    # Separate cards with an unrelated chart between them are not a paired subplot.
    if not panel['volume'] or not -3 <= panel['y']-price['y']-price['h'] <= 60:
        return False
    active = main[1:5]
    if not all(p['popup'] for p in active) or len({p['text'] for p in active}) < 2:
        return False
    if any(p['popup'] for p in sub):
        return False
    # Canvas, SVG, DOM and fixed readout responses all veto this finding.
    return len({(p['pixels'],p['text']) for p in sub}) == 1


def stale_table(a: str, item: dict, obs: dict) -> bool:
    if item['label'] or item['expert']['label'] != 1 or len(item['findings']) != 1:
        return False
    tag, value = item['findings'][0]
    if tag != 'control' or not isinstance(value,dict) or set(value) != {'tick_overlap'}:
        return False
    stage, first, second = value['tick_overlap']
    if stage != 'out':
        return False
    orig = read(D/'wide'/a/'states.json')['states']['out']
    chart = obs['states']['baseline']
    def layer(state,dom):
        return [t for g in state['geometry'] if bool(g.get('dom')) == dom for t in g['text']]
    def same(x,y):
        return x[4] == y[4] and all(abs(u-v)<=3 for u,v in zip(x[:4],y[:4]))
    if any(abs(orig['rect'][k]-chart['rect'][k])>3 for k in ['width','height','x','y']):
        return False
    for cell, axis in ((first,second),(second,first)):
        if cell not in layer(orig,True) or axis not in layer(orig,False):
            continue
        if not any(same(t,axis) for t in layer(chart,False)):
            continue
        if any(t[4]==cell[4] for flag in (False,True) for t in layer(chart,flag)):
            continue
        matches=[r for r in obs['tableCells'] if r[0]==cell[4]]
        if len(matches)==1 and not matches[0][3] and matches[0][2]>=900:
            return True
    return False


def adjust(record: dict, manifest: dict) -> dict:
    r=deepcopy(record)
    a=r['id']
    ws,file=package(a)
    path=PROBE/a/'receipt.json'
    if digest(path.read_bytes())!=manifest['receipt'] or digest((ws/file).read_bytes())!=manifest['html']:
        raise ValueError('receipt or source changed')
    obs=read(path)
    for key,sha in manifest['frames'].items():
        if digest((PROBE/a/(key+'.jpg')).read_bytes())!=sha:
            raise ValueError('frame changed')
    items=r['items']
    changes=[]
    if not obs['errors'] and not obs['blocked']:
        axis=items['axis_text_overlap']
        if stale_table(a,axis,obs):
            axis.update(label=1,review=True,provisional=axis.get('provisional',[])+axis['findings'],
                        findings=[],note='同宽复测只见原刻度，另一读数仅在屏外表格，移交复核。')
            changes.append('axis_text_overlap')
        inter=items['interaction']
        if inter['label']==1 and volume_missing(obs):
            inter.update(label=0,review=False,findings=[['volume_hover_absent',obs['trials']]],
                         note='主图悬停读数变化，相邻独立成交量图四处实测均无浮窗、画面和读数均未变化。')
            changes.append('interaction')
    r['checks']['browser28']=dict(manifest=manifest,changed=changes,
        captureErrors=obs['errors'],blocked=len(obs['blocked']),trials=len(obs['trials']))
    r['groups']={g:min(items[k]['label'] for k in hierarchy[g]) for g in groups}
    r['review']=[k for k,t in items.items() if t['review']]
    return r

