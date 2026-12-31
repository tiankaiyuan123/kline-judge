"""Supply empty geometry for a missing stage, never reuse neighboring frames."""
from prepare import D,read,write
from detect import analyze
def fields(folder,ctrl,slider):
    raw=read(folder/'states.json')
    stages=raw['states']
    if raw.get('timed_out'):
        for key in ['rightpan','leftpan']:
            stages.setdefault(key,dict(geometry=[]))
    def aux(d):return read(d/'states.json')['states'] if (d/'states.json').exists() else {}
    return analyze(stages,aux(ctrl),aux(slider))
def precompute(a):
    d=D/'motion'/a
    if (d/'partial.json').exists() and read(d/'states.json').get('timed_out'):
        write(D/'measures'/(a+'.json'),fields(d,D/'control'/a,D/'slider'/a))

