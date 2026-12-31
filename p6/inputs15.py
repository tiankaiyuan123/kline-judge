from common import *
def page(a):
 root=next(d for d in (D,N,C,A,H/'precision') if (d/'probes'/a/'result.json').exists())
 ws,name=pkg(a,root)
 return read(root/'originals'/a/'index.json')['query'],(ws/name).read_text(errors='replace')
if __name__=='__main__':
 ids=read(D/'fresh.json')[:31]+read(D/'same.json')+read(D/'verify.json')
 for i in [3,6,26,69,93,132,143,145,161]:
  q,s=page(ids[i])
  print(i, [m.group()[:107] for m in re.finditer(r'(?:const|let|var) +\w+\s*=\s*\[.{90}',s)][:2])
  print([m[:90] for m in s.splitlines() if re.search('fillStyle|strokeStyle|candle|lowest|series:',m,re.I) and len(m)<300][:4])
