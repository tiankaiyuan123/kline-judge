"""Partition by question and repeated HTML before examining development errors."""
from pathlib import Path
import collections
import re, hashlib, json, random, os, unicodedata
D=Path(__file__).resolve().parent
H=D.parent
os.umask(0o077)
def read(f):return json.loads(f.read_text())
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
def norm(s):return re.sub(r'[\W_]+','',unicodedata.normalize('NFKC',s).lower())
