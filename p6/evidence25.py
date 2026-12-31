"""Complement a signed V24 record with reproducible measurements. No API or label access."""
from common import *
import copy
from motion25 import test
from focus25 import inspect
from series25 import one
from results16 import hierarchy,groups
from drag22 import one as fresh_drag

def collect(a):
    if not re.fullmatch('[a-zA-Z0-9_-]+',a):raise ValueError('id')
    fresh_drag(a)
    one(a)
    return dict(hover=test(a),series=inspect(a))

def apply(record,measurements):
    r=copy.deepcopy(record)
    items=r['items']
    r['checks']['measurements25']=measurements
    def flag(k,name,value,paths):
        files=[D/p for p in paths]
        if not files or not all(p.is_file() and p.resolve().is_relative_to(D) for p in files):
            raise ValueError('missing screenshot')
        proof=dict(measure=value,images={str(p.relative_to(D)):digest(p.read_bytes()) for p in files})
        t=items[k]
        if not any(tag==name for tag,_ in t['findings']):t['findings'].append([name,proof])
        t.update(label=0,review=False)
    obs=measurements['hover']
    if obs.get('verified'):
        flag('interaction','center_locked_popup',obs,[obs['path']+'/'+s['frame']+'.jpg' for s in obs['repeat']])
    bar=measurements['series'].get('bar')
    if bar:
        dx,dy=bar['pixels']; l,t,u,b=bar['bounds']
        # Candlestick bounding boxes contain empty space. Only a filled bar is eligible.
        if dx>=4 and dy>=max(4,(b-t)/2) and re.search(r'\d',bar['text']):
            flag('candle_text_overlap','mark_on_volume_bar',bar,[bar['frame']])
    r['groups']={g:min(items[k]['label'] for k in hierarchy[g]) for g in groups}
    r['review']=[k for k,v in items.items() if v['review']]
    return r
if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=2:raise ValueError('expected single-page result JSON')
    path=Path(sys.argv[1])
    r=read(path)
    if not r['id'].startswith('local-') or 'lower_panel' not in r['checks']:raise ValueError('need local V24 result')
    out=path.with_name('result-v25-'+r['id']+'.json')
    v=apply(r,collect(r['id']))
    if out.exists() and read(out)!=v:raise FileExistsError(out)
    write(out,v)
    print(out)
