"""No annotations in this module. Produce binary K-line quality results."""
from binary28 import R,D,read,keys,digest,save_once

def decide(items, review=None):
    failures=[k for k in keys if items[k]['label']==0]
    if any(type(items[k]['label']) not in (int,bool) or items[k]['label'] not in (0,1) for k in keys):
        raise ValueError('missing specialist output')
    if 1<=len(failures)<=2:
        if not review or not set(review['confirmed'])<=set(failures) or review['keep']!=int(not review['confirmed']):
            raise ValueError('invalid automatic review')
        confirmed=review['confirmed']
    else:
        if review is not None:raise ValueError('unexpected automatic review')
        confirmed=failures
    return dict(initial=failures,keep=int(not confirmed),scores={k:int(k not in confirmed) for k in keys},review=review)

