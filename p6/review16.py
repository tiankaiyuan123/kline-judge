"""Escalate from real interactions and geometry, never human labels."""
from common import *
from boundary16 import dynamic_dates,overlap,popup_margin
from hover16 import overflow
from visual import folder
G=D/'goal16'
def candidates(a):
    obs={}
    from switch16 import missing
    if miss:=missing(a):obs["切换后价格区红绿色像素消失"]=miss
    if x:=popup_margin(a):obs['浮窗越出绘图矩形的帧']=[t['frame'] for t in x][:8]
    if x:=dynamic_dates(a):obs['两处同日标签随光标同步改变的状态数']=len(x)
    if x:=overlap(a):obs['最低价标签与量图标题相邻']=[k for _,k,*_ in x][:4]
    if x:=overflow(a):obs['1100x720悬停超出窗口像素']=[e['hidden'] for e in x]
    path=G/'sweep'/a/'trace.json'
    if path.exists() and (last:=read(path)[-1]).get('stable'):obs['缩放时标签部分越界']=True
    root=G/'reprobe'/a/'tips'/'states.json'
    if root.exists():
        st=read(root)['states']
        movement=[]
        for i in range(6):
            tips=[p for p in st['tip'+str(i)]['pop'] if re.search(r'收盘|开盘|最高|成交量|开 |收 ',p[1]) and p[0][3]-p[0][1]>30]
            movement.append(bool(tips))
        obs['小屏价格两点及下部四点取到行情浮窗DOM']=movement
    return obs
def needs(a,observations):
    if observations.get("切换后价格区红绿色像素消失"):return "interaction","window_switch"
    if observations.get('1100x720悬停超出窗口像素'):return 'interaction','hover_sweep'
    if observations.get('最低价标签与量图标题相邻'):return 'interaction','edge_zoom'
    if observations.get('缩放时标签部分越界'):return 'interaction','edge_zoom'
    if observations.get('浮窗越出绘图矩形的帧'):return 'interaction','hover_sweep'
    mv=observations.get('小屏价格两点及下部四点取到行情浮窗DOM',[])
    if any(mv[:2]) and not any(mv[2:4]):return 'interaction','hover_sweep'
def packet(a,role,imgs):
    additions=[];hints=candidates(a)
    if role in ('visual','interaction'):
        tips=G/'reprobe'/a/'tips'
        if (tips/'states.json').exists():
            for i in (overflow(a) or [])[:1]:
                additions.append(('laptop'+i['frame'],tips/(i['frame']+'.jpg')))
            if not additions:additions=[('laptoptip2',tips/'tip2.jpg'),('laptoptip3',tips/'tip3.jpg')]
        path=G/'sweep'/a
        if (path/'trace.json').exists() and (z:=read(path/'trace.json')[-1]).get('stable'):
            additions.insert(0,('extreme',path/(z['frame']+'.jpg')))
    if role=='interaction':
        outside=sorted(popup_margin(a),key=lambda q:-q['px'])
        if outside:
            key=outside[0]['frame']
            if key.startswith('tip'):additions.insert(0,('margin'+key,G/'reprobe'/a/'tips'/(key+'.jpg')))
    text='仅作复核线索，必须与实际画面对照。laptoptip0、1 为小窗口价格区，2 至 5 是量区附近，极值追踪帧名 extreme。DOM 未捕获不能证明无交互。浮窗超出绘图矩形后若越出图卡或覆盖相邻模块、导致读数被裁，判交互有问题。仅在图卡内贴边不扣。'+json.dumps(hints,ensure_ascii=False)
    return additions[:2],text
