"""Rerun identical historical packages with action probes, no grade data."""
from api import *
import re
from prep import batch,rows
from browser import capture
def action(q):
    if re.search('框选|拖选|拖.{0,6}放大',q):return ['框选放大']
    if re.search('滑块|滑条',q):return ['滑块']
    if re.search('平移|拖动浏览',q):return ['拖动浏览']
    return ['缩放']
def replay(a):
    path=ROOT/'calibration'
    p=read(path/'probes'/a/'result.json')
    original=read(path/'originals'/a/'index.json')
    f=path/'originals'/a/'files'
    if digest((f/p['file']).read_bytes())!=p['sha']:raise ValueError('hash mismatch')
    out=STORE/'historic'/a
    if not (out/'page.json').exists():capture(f,p['file'],out,action(original['query']))
if __name__=='__main__':
    batch(replay,[a for split in sys.argv[1:] for a in rows('history',split)],7)
