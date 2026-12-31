"""Preplanned probes for recurring gaps, using one isolated browser per chart."""
import json,re
from datetime import date
from pathlib import Path
from common import D,read,digest
from target26 import capture
from probe28 import PANELS,package
from packet21 import issues
from hover29 import JS
from playwright.sync_api import Error as BrowserError

PERIOD = re.compile(r'^\s*(?:近|最近)?(?:[0-9一二三四五六七八九十]+\s*(?:个)?(?:交易)?(?:日|天|周|月|年)|半年|全部|所有|全区间|[0-9]+[DWMY]|ALL)\s*$',re.I)
HIT = """(e,[x,y])=>{
 const a=document.elementFromPoint(x,y);
 if(!a)return false;
 if(e.contains(a)||a.closest('svg')===e)return true;
 const r=e.getBoundingClientRect(),b=a.getBoundingClientRect();
 return e.parentElement!==document.body && e.parentElement.contains(a) &&
 Math.abs(r.left-b.left)<12 && Math.abs(r.top-b.top)<12 &&
 Math.abs(r.width-b.width)<16 && Math.abs(r.height-b.height)<16;
}"""
GUIDE = """ 附加取证。periodA/B 是点击两个可用区间后的视图，核对首尾日期、极值标注、价签与刻度。
offsetZoom 是靠右放大后的图。volEdgeL/R 为靠左右边缘的下部悬停，量价可能共用画布，未命中独立量图不能据此判断无交互。
dragRelease 是横拖松手后，dragNarrow 是随后缩到 1024 宽并重新悬停。只有清晰可见的日期滞留、错误读数、
文字或数字裁切、遮住关键信息才扣。边框圆角或阴影越界不扣。测量只作定位，不能单凭候选标志判错。仅引用实际附图。"""

def inspect(page,f,plot,snap,desc):
    marks=desc['common']={}
    def locate(volume=False):
        panels=f.evaluate(PANELS)
        if not panels:return None,False
        root=max(panels,key=lambda p:p['w']*p['h'])
        lower=[p for p in panels if p['i']!=root['i'] and
               root['y']+.65*root['h']<=p['y']<=root['y']+root['h']+64 and
               p['w']>.65*root['w'] and p['h']<.70*root['h']]
        target=max(lower,key=lambda p:(p['volume'],p['w'])) if volume and lower else root
        loc=f.locator('canvas,svg').nth(target['i'])
        loc.evaluate('e=>e.scrollIntoView({block:"center",inline:"center",behavior:"instant"})')
        page.wait_for_timeout(120)
        return loc,volume and bool(lower)
    def point(el,x,y):
        if el is None:return
        b=el.bounding_box()
        if not b:return
        xy=[round(b['x']+x*b['width']),round(b['y']+y*b['height'])]
        if el.evaluate(HIT,xy):return xy
    def save(name,el,xy=None,**meta):
        page.wait_for_timeout(200)
        snap(name)
        state=desc['states'][name]
        state['rect']=el.bounding_box()
        if not state['rect']:return
        flags=list(issues(state))
        if xy:
            boxes=f.evaluate(JS,xy)['boxes']
            if any(max(b['textClip'])>1 for b in boxes):flags.append('possibleTextCut')
        marks[name]=dict(flags=flags,point=xy,**meta)
    def move(xy):page.mouse.move(*xy,steps=5)
    def measure():
        lower,separate=locate(True)
        for key,x in [('volEdgeL',.075),('volEdgeR',.925)]:
            xy=point(lower,x,.5 if separate else .845)
            if xy:
                move(xy)
                save(key,lower,xy,separate=separate)
        page.mouse.move(1,1)
        buttons=f.locator('button,[role=button],label,span.btn,div.btn').filter(has_text=PERIOD)
        used=set()
        for i in range(min(8,buttons.count())):
            control=buttons.nth(i)
            if not control.is_visible() or not control.is_enabled():continue
            title=control.inner_text().strip()
            if title in used or not PERIOD.fullmatch(title):continue
            try:control.click(timeout=900)
            except BrowserError:continue
            used.add(title)
            page.mouse.move(1,1)
            page.wait_for_timeout(270)
            el,_=locate()
            if el:save('periodA' if len(used)==1 else 'periodB',el,period=title[:25])
            if len(used)==2:break
        el,_=locate()
        xy=point(el,.88,.45)
        if xy:
            move(xy)
            for _ in range(3):
                page.mouse.wheel(0,-180)
                page.wait_for_timeout(100)
            page.mouse.move(1,1)
            page.wait_for_timeout(210)
            el,_=locate()
            if el:save('offsetZoom',el)
        start=point(el,.26,.46)
        end=point(el,.72,.46)
        if start and end:
            move(start)
            page.mouse.down()
            try:page.mouse.move(*end,steps=16)
            finally:page.mouse.up()
            page.wait_for_timeout(320)
            save('dragRelease',el,end)
            page.set_viewport_size(dict(width=1024,height=720))
            page.wait_for_timeout(370)
            el,_=locate()
            right=point(el,.92,.22)
            if right:
                move(right)
                save('dragNarrow',el,right)
    try:measure()
    except BrowserError as error:
        desc['partial']=type(error).__name__

def collect_common(a,root):
    ws,name=package(a)
    out=root/'common36'/a
    capture(ws,name,out,local_probe=inspect)
    data=read(out/'receipt.json')
    frames={}
    if not data['blocked'] and not data['errors']:
        for k,meta in data['common'].items():
            image=out/(k+'.jpg')
            frames[k]=dict(path=str(image.relative_to(D)),sha=digest(image.read_bytes()),**meta)
    return dict(frames=frames,partial=data.get('partial'),blocked=len(data['blocked']),
                errors=len(data['errors']),receipt=digest((out/'receipt.json').read_bytes()))

def enrich(role,imgs,manifest):
    """Keep the mandatory original and hover pairs. No extra model requests."""
    available=manifest['frames']
    if role=='visual':
        candidates=['periodB','periodA','offsetZoom']
        optional=['zoom1','zoom','release']
    elif role=='interaction':
        candidates=['dragNarrow','volEdgeR','volEdgeL','dragRelease']
        optional=['restore','zoom2']
    else:return [],{}
    candidates=[k for k in candidates if k in available]
    candidates.sort(key=lambda k:not available[k]['flags'])
    existing=dict(imgs)
    known={digest(p.read_bytes())for _,p in imgs}
    audit={}
    for k in candidates:
        if len(audit)>=2:break
        rec=available[k]
        if rec['sha'] in known:continue
        path=D/rec['path']
        if not path.resolve().is_relative_to(D) or digest(path.read_bytes())!=rec['sha']:
            raise ValueError('invalid supplemental frame')
        if len(existing)>=12:
            replaceable=optional+(['width1024'] if k=='dragNarrow' else [])
            drop=next((name for name in replaceable if name in existing and name not in manifest.get("protected",())),None)
            if drop is None:break
        else:drop=None
        if sum(p.stat().st_size for n,p in existing.items() if n!=drop)+path.stat().st_size>6500000:
            continue
        if drop:del existing[drop]
        existing[k]=path
        known.add(rec['sha'])
        audit[k]={f:v for f,v in rec.items() if f in ('period','flags','separate')}
    return list(existing.items()),audit

class Enriched:
    def __init__(self,client,a,manifest):
        self.client,self.a,self.manifest=client,a,manifest
    def call(self,run,task,prompt,images=(),validate=None):
        if task in ('visual-'+self.a,'interaction-'+self.a):
            updated,info=enrich(task.split('-')[0],images,self.manifest)
            if info:
                text=prompt+GUIDE+json.dumps(info,ensure_ascii=False)
                if len(text)<13500:
                    # expert() validates the same per-request list via a closure.
                    images[:]=updated
                    prompt=text
        if task=='interaction-'+self.a:
            clue=self.manifest.get('hint40','')
            if len(prompt)+len(clue)<13500:
                prompt+=clue
            trace=trace_prompt(self.manifest.get('dragTrace'),images)
            if len(prompt)+len(trace)<12200:prompt+=trace
        return self.client.call(run,task,prompt,images,validate)

def protect(a):
    """Preserve flagged original evidence even when all twelve slots are occupied."""
    from packet21 import evidence_root
    from verify_geometry22 import detect
    states=read(evidence_root(a)/'receipt.json')['states']
    return {name for name,state in states.items() if issues(state)} | {hit['frame'] for hit in detect(states).values()}

def carry(run,a,role,prompt,imgs,audit):
    """Reattach cited common screenshots to the follow-up for that same specialist."""
    from kline26 import G,packet
    root=G/run
    task=role+'-'+a
    original=read(root/(task+'.json'))['value']
    cited={x['frame'] for x in original['items'] if not x['label']}
    if not cited:return prompt,imgs,audit
    extra=[(f['name'],D/f['path']) for f in packet(root,task)['images']
           if f['name'] in cited and (D/f['path']).parent==root/'common36'/a]
    if not extra:return prompt,imgs,audit
    fixed={'base',*cited}
    for op in audit['attempts']:
        fixed.update(op.get('frames',[]))
    imgs=list(imgs)
    names=set(dict(imgs))
    for name,path in extra:
        if name in names:continue
        if len(imgs)>=12:
            drop=next((i for i in reversed(range(len(imgs))) if imgs[i][0] not in fixed),None)
            if drop is None:continue
            imgs.pop(drop)
        imgs.append((name,path))
    audit['sentFrames']=[k for k,_ in imgs]
    audit['commonCitations']=[k for k,_ in extra if k in audit['sentFrames']]
    if audit['commonCitations']:prompt+=GUIDE
    return prompt,imgs,audit

TICK_DATE=re.compile(r'(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/]\d{1,2})')
HOVER_DATE=re.compile(r'(?<!\d)\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?!\d)')
TRACE_GUIDE=""" 同次横拖的日期对照。ticks 是横轴靠底部可识别的日期刻度，popup 是行情浮窗的首个日期。
cursorBefore、selection、release 分别为拖前、拖中、松手。若横轴移动后日期滞留，须结合实际蜡烛位置、图中可见范围和松手状态确认。
稀疏刻度不等于区间边界，未提取到文字不表示没有交互。sameAs 指松手截图与所列原图完全相同，仅引用本次提供的图。"""

def timeline(states):
    """Extract only numeric dates and positions. Sparse axis labels are never a verdict."""
    result={}
    for key in ('cursorBefore','selection','release'):
        state=states.get(key,{})
        rect=state.get('rect')
        if not rect:continue
        labels=set()
        for g in state.get('geometry',[]):
            for t in g.get('text',[]):
                if not TICK_DATE.fullmatch(str(t[4]).strip()):continue
                parts=[int(n) for n in re.split(r'[-/.]',str(t[4]).strip())]
                try:date(*(parts if len(parts)==3 else [2000,*parts]))
                except ValueError:continue
                if not rect['x']<=t[0]<=rect['x']+rect['width']:continue
                if not rect['y']+.65*rect['height']<=t[1]<=rect['y']+rect['height']+24:continue
                labels.add((round(t[0]),str(t[4]).strip()))
        ordered=sorted(labels)
        if len(ordered)<2 or ordered[-1][0]-ordered[0][0]<.20*rect['width']:continue
        dates=[]
        for pop in state.get('pop',[]):
            if not re.search('开盘|收盘|成交量|开[:：]|收[:：]',str(pop[1])):continue
            found=HOVER_DATE.search(str(pop[1]))
            if found:dates.append(found.group())
        result[key]=dict(ticks=ordered if len(ordered)<=8 else ordered[:4]+ordered[-4:],popup=dates[:2])
    if not {'cursorBefore','release'}<=set(result):return {}
    if not result['release']['popup']:return {}
    if result['cursorBefore']['ticks']==result['release']['ticks']:return {}
    return result

def drag_trace(a):
    from packet21 import evidence_root
    root=evidence_root(a)
    rows=timeline(read(root/'receipt.json')['states'])
    for k in rows:
        path=root/(k+'.jpg')
        if not path.is_file():return {}
        rows[k]['sha']=digest(path.read_bytes())
    return rows

def trace_prompt(rows,images):
    if not rows:return ''
    lookup={digest(p.read_bytes()):n for n,p in images}
    subset={}
    for name,row in rows.items():
        alias=lookup.get(row['sha'])
        if not alias:continue
        data={k:row[k] for k in ('ticks','popup')}
        if alias!=name:data['sameAs']=alias
        subset[name]=data
    if not {'cursorBefore','release'}<=set(subset):return ''
    return TRACE_GUIDE+json.dumps(subset,ensure_ascii=False,separators=(',',':'))
