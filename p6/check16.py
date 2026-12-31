"""Check rendering, numeric data and missing operations before blind scoring."""
from results16 import *
from unittest.mock import patch
from context16 import measure
from experts16 import images
def test(a):
    try:
        measure(a,dict(must=[]))
        browser=signals(a)
        physical=check(a,dict(s=[0]*8,why={}),browser)
        assert physical['complete']
        obs=probes13(a)
        info=collect(a)
        for r in RUBRIC:assert len(images(a,r))>=4
        return dict(complete=True,ohlc=bool(info['finance']['named_rows'] or info['finance']['charts']),timeouts=info['timeouts'])
    except Exception as e:return dict(complete=False,error=type(e).__name__,why=str(e)[:140])
if __name__=='__main__':
    if True:
        for name in sys.argv[1:]:
            ids=read(G/(name+'.json'))
            with ThreadPoolExecutor(5) as pool:out=dict(zip(ids,pool.map(test,ids)))
            write(G/('ready-'+name+'.json'),out)
            print(name,len(ids),sum(x['complete'] for x in out.values()),sum(x.get('ohlc',False) for x in out.values()),flush=True)
            for a,x in out.items():
                if not x['complete']:print(a,x,flush=True)
