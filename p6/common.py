from pathlib import Path
import sys,os,json,threading,time,re
from concurrent.futures import ThreadPoolExecutor,as_completed
D=Path(__file__).resolve().parent;H=D.parent;A=H/'align';N=H/'next';C=H/'calibration'
sys.path[:0]=[str(D/'deps'),str(A),str(H/'precision')]
from prepare import read,write,STORE,digest,norm
import k,api
from api import money
from collections import Counter,defaultdict
def training():
    return sum(read(A/'sealed.json')['groups'].values(),[])
def pkg(a,root):
    m=read(root/'probes'/a/'result.json')
    ws=root/'originals'/a/'files'
    if digest((ws/m['file']).read_bytes())!=m['sha']:raise ValueError('page changed')
    return ws,m['file']

