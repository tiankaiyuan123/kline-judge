import json,csv,base64,time,re,os,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent
H=D.parent
def read(p):return json.loads(p.read_text())
def train():return [x['id'] for x in csv.DictReader((H/'precision/points.csv').read_text(encoding='utf-8-sig').splitlines()) if x['cohort']=='development']
def folder(a):
 for d in [D,H/'align',H/'precision']:
  if (d/'motion'/a/'states.json').exists():return d/'motion'/a
 raise FileNotFoundError(a)
