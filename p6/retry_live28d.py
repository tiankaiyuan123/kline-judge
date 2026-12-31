"""Retry incomplete jobs with unchanged V28, omitting local image paths in geometry measurements only."""
from copy import deepcopy
from pathlib import Path
import time,json,os
def clean(record):
    out=deepcopy(record)
    for item in out['items'].values():
        for code,val in item['findings']:
            if code=='price_badge' and isinstance(val,dict) and 'image' in val:
                del val['image']
    return out
