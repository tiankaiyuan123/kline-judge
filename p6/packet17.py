"""Prioritize missing evidence while keeping the same high-reasoning model and image cap."""
from common import *
from hover16 import overflow
from switch16 import missing,buttons
from boundary16 import dynamic_dates,overlap,popup_margin
from collections import defaultdict
import hashlib
G=D/'goal16'
def native_samples(a):
    p=G/'native'/a/'native.json'
    if not p.exists():return []
    titles=read(p)['titles'];out=[]
    for t in titles:
        words=re.findall(r'成交量|成交额|涨跌幅|换手率|日期|开盘|收盘|最高|最低|交易日|涨跌|开|收|高|低|股|亿|万|手|元|周[一二三四五六日]|[0-9.:% |，、。↑↓+\-\n\u3000]',t['txt'])
        out.append(dict(kind=t['type'],xy=[round(t['x']),round(t['y'])],length=len(t['txt']),lines=len(t['txt'].splitlines()),sample=''.join(words)[:150]))
    return out
def meta(a):
    root=G/'capture17'/a
    p=root/'evidence.json'
    if not p.exists():raise ValueError('missing additional browser evidence')
    r=read(p);s=r['states'];m=r['meta']
    titles=native_samples(a)
    result={'nativeCount':len(titles),'nativeExamples':titles[:1]+titles[-1:] if len(titles)>1 else titles,
        'canvasPixelsVsCSS':m['canvas'][:5],'dpr':m['dpr'],'rotatedAxisBounds':m['axes'][:4],'tableRowsColumnsWidths':m['tables'][:4],
        'duplicateDynamicDateFrames':list(dynamic_dates(a)),'overlayFrames':[u[1] for u in overlap(a)][:6],
        'windowButtons':list(buttons(a)),'windowEmptyEvidence':missing(a)}
    hover=[]
    for k in ['hover0','hover1','hover2','hover3']:
        box=s[k]['rect']
        for v in s[k]['pop']:
            if len(v[1])<15 or not re.search(r'开盘|成交量|成交额|最高|最低|开 |收 ',v[1]):continue
            l,t,rr,b=v[0];x,y,w,h=[box[c] for c in ('x','y','width','height')]
            hover.append(dict(frame=k,rect=v[0],beyondChart=round(max(0,x-l,y-t,rr-x-w,b-y-h)),transparent=bool(v[2].endswith(', 0)'))))
    result['hover']=hover[:6]
    crossing=[]
    for k,st in s.items():
        b=st['rect'];x=b['x'];end=x+b['width']
        if not k.startswith(('scale','held','released')):continue
        for g in st['geometry']:
            for t in g['text']:
                if not (b['y']<t[1]<b['y']+b['height'] and t[2]>x+5 and t[0]<end-5 and len(t[4])<35):continue
                if re.search('最高|最低|区间低|区间高|高[:： ]|低[:： ]',t[4]) and max(x-t[0],t[2]-end)>3:crossing.append([k,t[:4],[x,end]])
    result['crossing']=crossing[:5]
    return result
GUIDE="""补充证据说明。先按操作前后同位置核对，再分别给交互和布局判分。页面可能采用 SVG 原生 title，浏览器截图经常漏掉系统浮窗。nativeExamples 是鼠标实际可命中元素的标题字段与分隔符，日期及开高低收挤成一长行、字段没有分组且难查阅属于浮窗排版问题，不能只因使用原生提示就扣分。没有截图时不得声称看见浮窗位置。hover0/1是左右价格区，hover2/3是成交量区附近，beyondChart仅表明超出绘图区的像素，不等同于跑出卡片。rect为边框，transparent是容器底色透明，仍须对照截图检查内层背景。rightDetail和bottomDetail是图内右侧与下部实拍局部图，局部图边缘不用判断裁切。rotatedAxisBounds给出纵排坐标标题的位置宽高。留意竖排文字不易辨认、连续数据挤作一行、非必要的侧栏小图挤占主K线、缩略图重复、模糊、空图、极值标注漂到量图区。以影响阅读为准。canvasPixelsVsCSS依次为画布宽高和显示宽高，小差值不能证明模糊。scale/held/released分别为滚轮后、按住平移中、松开。window是点击具体区间，extreme为追踪极值越界的现场。每项证据必须明确指出可见位置或数值，不允许根据测试线索直接猜错。"""
def packet(a,old):
    if not (G/'capture17'/a/'evidence.json').exists():
        return old[:12],'补充采集未完成，不能推断未观察到的状态。仅按可见证据判断。'
    v=meta(a)
    root=G/'capture17'/a
    frames={};rank=[]
    def put(k,p):
        if p.exists() and k not in frames:
            frames[k]=p;rank.append(k)
    put('initial',D/'check13'/a/'initial.jpg')
    for z in v['windowEmptyEvidence'][:2]:
        put(z['frame'],G/'reprobe'/a/'window_switch'/(z['frame']+'.jpg'))
    for z in v['crossing'][:1]:put(z[0],root/(z[0]+'.jpg'))
    path=G/'sweep'/a/'trace.json'
    if path.exists() and (last:=read(path)[-1]).get('stable'):put('extreme',path.parent/(last['frame']+'.jpg'))
    for z in sorted(v['hover'],key=lambda u:-u['beyondChart'])[:1]:
        put(z['frame'],root/(z['frame']+'.jpg'))
    for t in (overflow(a) or [])[:1]:put('small'+t['frame'],G/'reprobe'/a/'tips'/(t['frame']+'.jpg'))
    if overlap(a):
        group,key,*_=overlap(a)[0]
        put('overlay',D/group/a/(key+'.jpg'))
    if v['nativeCount']:put('native0',G/'native'/a/'native0.jpg')
    for k in ('rightDetail','bottomDetail','hover0','hover1','hover2','hover3','held1','released1','scale2','released2'):
        put(k,root/(k+'.jpg'))
    for key,p in old:put(key,p)
    for directory,states in [('period',['all','month','quarter']),('drag10',['leftdrag','rightdrag']),('wide',['out','volume','bottom'])]:
        for k in states:put(k,D/directory/a/(k+'.jpg'))
    chosen=[];seen={};same={}
    for k in rank:
        sha=hashlib.sha256(frames[k].read_bytes()).hexdigest()
        if sha in seen:
            same[k]=seen[sha]
        elif len(chosen)<12:
            chosen.append(k)
            seen[sha]=k
    v['identicalFrames']=same
    v['imagesSent']=chosen
    v['crossing']=[z for z in v['crossing'] if z[0] in chosen]
    v['windowEmptyEvidence']=[z for z in v['windowEmptyEvidence'] if z['frame'] in chosen]
    if 'initial' not in chosen:raise ValueError('missing baseline')
    v['hover']=[t for t in v['hover'] if t['frame'] in chosen]
    audit=dict(signals=v,frames=[dict(key=k,path=str(frames[k].relative_to(D)),sha=hashlib.sha256(frames[k].read_bytes()).hexdigest()) for k in chosen])
    (G/'packets17').mkdir(exist_ok=True)
    write(G/'packets17'/(a+'.json'),audit)
    return [(k,frames[k]) for k in chosen],GUIDE+' identicalFrames列出了与已发帧逐字节相同而被省略的操作。需要引用相同帧时请填写实际发送的帧名。未出现画面变化不等于已确认操作失效。'+json.dumps(v,ensure_ascii=False)

def supplement(a,base,new,priority):
    """Keep the first verdict's evidence, then fresh action frames, with no duplicate image."""
    import hashlib
    sent,info=packet(a,base)
    result=[];used=set();seen=set()
    for key,path in sorted(sent,key=lambda x:x[0] not in priority)[:len(priority)]+new+sent:
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if key in used or digest in seen:continue
        result.append((key,path));seen.add(digest);used.add(key)
        if len(result)==12:break
    if '{"nativeCount"' not in info:return result,info
    hints=json.loads(info[info.index('{"nativeCount"'):])
    hints['imagesSent']=[k for k,_ in result]
    hints['identicalFrames']={k:v for k,v in hints['identicalFrames'].items() if v in used}
    hints['hover']=[t for t in hints['hover'] if t['frame'] in used]
    hints['crossing']=[t for t in hints['crossing'] if t[0] in used]
    hints['windowEmptyEvidence']=[t for t in hints['windowEmptyEvidence'] if t['frame'] in used]
    return result,GUIDE+json.dumps(hints,ensure_ascii=False)
