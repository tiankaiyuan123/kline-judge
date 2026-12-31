"""Compute measurements for the first tick, including month labels. No label assignment."""
from common import *
import dates26
dates26.DATE=re.compile(r'(?:(?:\d{2}|\d{4})[-./年])?\d{1,2}[-/月]\d{1,2}日?|(?:\d{4}年)?\d{1,2}月|\d{4}-\d{2}')
def observations(a):
    folder=next((D/top/a for top in ['target26','dates26'] if (D/top/a/'receipt.json').is_file()),None)
    if not folder:return None
    blob=read(folder/'receipt.json')
    surface=blob.get('surface',{})
    result=dict(switch=blob['actions'],reselected=surface.get('chosen',surface.get('prior'))!=surface.get('prior'),frames=[])
    for key,st in blob['states'].items():
        for t in dates26.measure(st):
            if t['box'][0]>t['clip'][0]+3:continue
            frame=folder/(key+'.jpg')
            result['frames'].append(dict(**t,state=key,image=str(frame.relative_to(D))))
    return result
if __name__=='__main__':
    g=D/'goal16'
    for name in sys.argv[1:]:
        ids=read(g/(name+'.json'))
        found={a:t for a in ids if (t:=observations(a)) is not None}
        print(name,len(found),'reselected',sum(t['reselected'] for t in found.values()))
        if len(ids)==len(found):write(g/('edge26-'+name+'.json'),found)
