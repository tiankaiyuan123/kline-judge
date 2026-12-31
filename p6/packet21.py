"""Choose role-specific evidence by browser observations, never by annotation or earlier grade."""
from common import *
from walk21 import ROOT
from packet17 import native_samples
from switch16 import missing
from inputs15 import page
import hashlib
from itertools import combinations
def enabled(run,a):
    return run.startswith('coverage21') or a.startswith('local-') and (ROOT/a/'receipt.json').exists()
def evidence_root(a):
    newer=D/'goal22'/a
    return newer if (newer/'receipt.json').exists() else ROOT/a
def requirements(a):
    question=page(a)[0]
    return dict(revenue=bool(re.search('营收|营业收入',question)),profit='净利' in question,
                yoy='同比' in question,annualized='年化' in question)
def issues(s):
    b=s['rect']
    x,y=b['x'],b['y'];right=x+b['width'];bottom=y+b['height']
    result={}
    def note(name,data):result.setdefault(name,data)
    bars=[p for g in s['geometry'] for p in g.get('bars',[]) if 1<=abs(p[0]-p[2])<=45 and abs(p[3]-p[1])>4][:2500]
    texts=[t for g in s['geometry'] for t in g['text'] if t[2]>x and t[0]<right and y-6<=t[1]<bottom and 0<len(t[4])<=55]
    axis=[]
    for l,t,r,d,word in texts:
        box=[l,t,r,d]
        if re.search(r'最高|最低|成交量|除息|区间[高低]|[高低][:：]',word):
            if max(x-l,r-right,y-t,d-bottom)>2:note('markOutside',box)
            for a,c,e,f,*_ in bars:
                if min(r,max(a,e))-max(l,min(a,e))>2 and min(d,max(c,f))-max(t,min(c,f))>3:
                    note('markOverBar',[box,[a,c,e,f]])
                    break
        if re.fullmatch(r'[\d.,:万亿年月日/手股元%-]+',word):
            if max(x-l,r-right)>2 and re.search('[-/年月日]',word):note('dateOutside',box)
            if l<x+.15*b['width'] or r>right-.15*b['width'] or t>bottom-.22*b['height']:axis.append((box,word))
    for (a,w),(b2,v) in combinations(axis[:110],2):
        if w==v or min(a[2],b2[2])-max(a[0],b2[0])<2:continue
        gap=max(a[1],b2[1])-min(a[3],b2[3])
        if gap<0:note('tickOverlap',[a,b2])
        elif gap<=2:note('tightTicks',[a,b2])
    for p in s.get('pop',[]):
        if len(p[1])<12:continue
        l,t,r,d=p[0]
        if r>1280 or l<0 or t<0 or d>900:note('tipOutside',[l,t,r,d])
        if str(p[2]).endswith(', 0)'):note('transparentContainer',[l,t,r,d])
    return result
GUIDE="""新增实测。base 初始，zoom0 至 zoom2 连续放大，peakWindow 尝试把最高价移到右侧，peakTool 对应工具区局部，toolCorner 深度放大后右上工具区，mark 为放大后的标注局部，priceAxis 和 volAxis 是价量刻度局部，firstDate、lastDate 为横轴两端。leftHeld/rightHeld 是图表滑块按住时的日期，nativeHeld和nativeUp为网页原生滑块拖动和松开，值没有变化不证明功能失效。cursorBefore、selection、release、cursorAfter、leave 分别为拖选前、拖选中、松手、移到另一处、移出画布。对照动态收盘价签和浮窗是否同步，检查有无残留或遮住蜡烛。bottomCorner 是右下角。switch 是真实区间切换。局部图截边不等于页面裁切。测量框为屏幕像素，几何信号可能来自重复绘制，一定要用对应帧证实。浮窗仅越过卡片而信息完全可见不单独扣分。相邻间距差一分可能来自正常舍入。DOM关键词没命中只表示当前可见文本没检出，不能证明整份产物缺失。"""
def packet(a,role,prior=(),required=()):
    root=evidence_root(a)
    rec=read(root/'receipt.json');states=rec['states']
    if not all(k in states for k in ['base','release','leave','zoom2','bottomCorner','volLeft']):raise ValueError('incomplete multi-state replay')
    flags={k:issues(s) for k,s in states.items() if not k.startswith('width')}
    preference={'visual':['tickOverlap','markOverBar','dateOutside','tightTicks','markOutside'],
                'interaction':['tipOutside','transparentContainer','markOutside','dateOutside'],
                'finance':['tickOverlap','tightTicks']}[role]
    priority=[]
    for key in preference:
        match=next((k for k in flags if key in flags[k]),None)
        if match:priority.append(match)
    sequence={'visual':['base','zoom2','leftHeld','rightHeld','toolCorner','volAxis','priceAxis','mark0','firstDate','lastDate','zoom1','release','mark1'],
              'interaction':['base','bottomCorner','cursorBefore','selection','release','cursorAfter','leave','priceLeft','priceRight','volLeft','volRight','zoom2','restore'],
              'finance':['base','priceAxis','volAxis','zoom2','priceLeft','priceRight','volRight','firstDate','lastDate','restore','zoom0','mark0','mark1','mark2']}[role]
    from verify_geometry22 import detect
    hits=detect(states)
    paths=list(required)
    if role=='visual':
        for hit in hits.values():paths.append((hit['frame'],root/(hit['frame']+'.jpg')))
    if role=='visual':
        sequence[4:4]=['peakWindow','peakTool']+[k for k in states if k.startswith('nativeHeld')]
    if role=='interaction':
        sequence[7:7]=[k for k in states if k.startswith('nativeUp')]
    if role=='interaction':
        for hit in missing(a)[:1]:paths.append(('switch',D/'goal16/reprobe'/a/'window_switch'/(hit['frame']+'.jpg')))
    split={'visual':6,'finance':4,'interaction':7}[role]
    for k in sequence[:split]+priority+sequence[split:]:paths.append((k,root/(k+'.jpg')))
    paths.extend((k,root/(k+'.jpg')) for k in ('width1024','width768','toolCorner','volAxis','firstDate','lastDate'))
    paths+=list(prior)
    selected={};known={};same={}
    for key,p in paths:
        if key in selected or key in same or not p.exists():continue
        sig=hashlib.sha256(p.read_bytes()).hexdigest()
        if sig in known:same[key]=known[sig];continue
        if len(selected)==12:continue
        selected[key]=p;known[sig]=key
    if not selected:raise ValueError('empty chart evidence')
    obs=dict(identical=same,nativeSliders=rec.get("nativeSliders",[]),signals={k:v for k,v in flags.items() if v and k in selected},handleSkip=rec.get('handleSkip'),
             dateBoxes={k:[t[:4] for t in states[k].get('handleDates',[])[:5]] for k in ('leftHeld','rightHeld') if k in states})
    if role=='visual':
        obs.update(intersections=[hit for hit in hits.values() if hit['frame'] in selected])
    if len(selected)<3:obs['limitedEvidence']='画面缺少变化，勿仅据此推断交互失效'
    if role=='finance':
        obs.update(ticks={k:states[k].get('ticks',{}) for k in ['base','zoom2']},requestMentions=requirements(a),visibleTerms=rec.get('visibleTerms'))
    if role=='interaction':
        obs.update(native=native_samples(a)[:2],popupXYXY={k:[v[0] for v in s['pop'][:3]] for k,s in states.items() if k in selected})
    return list(selected.items()),GUIDE+json.dumps(obs,ensure_ascii=False)

def dry_manifest(a):
    from experts16 import images
    data={}
    for role in ['visual','interaction','finance']:
        from pane24 import supplement
        panes,context=supplement('coverage21-v24-dry',a,role)
        frames,hints=packet(a,role,images(a,role),required=panes)
        hints=context+hints
        if len(hints)>9500 or sum(p.stat().st_size for k,p in frames)>6500000:
            raise ValueError('chart packet too large')
        data[role]=dict(frames=[dict(name=k,path=str(p.relative_to(D)),sha=hashlib.sha256(p.read_bytes()).hexdigest()) for k,p in frames],measurements=hints)
    write(evidence_root(a)/'packets.json',data)
    print('Specialist evidence',[(k,len(v['frames'])) for k,v in data.items()])

def request_recheck(a):
    """Escalate only when a measurement needs confirmation in another browser state."""
    rec=read(evidence_root(a)/'receipt.json')
    st=rec['states']
    if rec.get('sameAs',{}).get('priceLeft')=='base' and rec.get('sameAs',{}).get('priceRight')=='base':
        if not native_samples(a):return 'interaction','hover_sweep'
    for k in ('zoom0','zoom1','zoom2','release','leave'):
        flags=issues(st[k])
        if 'dateOutside' in flags or 'markOutside' in flags:return 'visual','edge_zoom'
        if 'tickOverlap' in flags or 'tightTicks' in flags:return 'visual','axis_scan'
    if any(t['status']=='not confirmed' for t in rec.get('nativeSliders',[])):return 'interaction','drag_handles'
    return None
