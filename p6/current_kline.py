"""Project batch entry. Keep the low-agent baseline selectable separately from any calibration."""
from batch31 import stream as _stream

def stream(entries,*,client,run,recall_guard=False,workers=2,**limits):
    return _stream(entries,client=client,run=run,workers=workers,on_demand=True,
                   recall_guard=recall_guard,**limits)
