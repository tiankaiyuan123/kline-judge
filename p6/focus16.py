"""Second calibration after paired development replay. No task identifiers or prior grades."""
from boundary16 import dynamic_dates,overlap
from hover16 import overflow
from switch16 import missing
from review16 import candidates
from common import *
G=D/'goal16'
ADVICE={
'visual':'''先检查主K线、量图和区间控件，排除页面标题、正文和旁边的对比小图。分别逐字查看两侧日期、常驻轴标签、极值标记和柱体相交部分。对图层遮挡需仔细看线与柱的先后顺序。折线在穿过蜡烛后被遮断、图形中白色格线把柱体切开、量柱上冒进入主图、极值图标盖住蜡烛都要检查。移动均线穿过蜡烛而保持连续则正常。比较成交量区悬停后浮窗是否盖掉整段日期。极值文字被边缘裁切归3，缩放导致标签漂到图外还需单独记录布局后果。仅当看清文字实际缺字才扣分，禁止根据离边缘近推测。''',
'interaction':'''检查页面中主图、下方量区和滑块，不要因为某一处悬停成功就略过另一处。切换左右看量图悬停读数有没有变化。重复的动态日期是指鼠标对齐的两处轴标签同步更新，不含浮窗本身。检查悬停读数框有没有越过外层卡片、盖住相邻板块、或跑出视窗。两侧平移后注意极值说明是否飘出画图范围，蜡烛是否明显跨越轴线并挤到刻度，是否出现大片无数据区域。只接触边缘、数值处在最外两条浅色网格线以外或正常滚动未完全进入视口不算布局异常。缩放后价签挡住相邻模块才能扣分。''',
'finance':'''区分价格参考网格和轴本身。去掉多余网格线是常见设计。只在刻度对应价格错误、间隔小到影响读数、确实缺少必要组件或价格轴不可读时判错。最大价格高于最高标签、最低价格低于末个标签、两端没有外框等单独出现时通过。如同一问题影响两个项目，要分别给出各自独立的可见证据。'''
}
def enhance(a,role,imgs):
    if role=='finance':return imgs,ADVICE[role]
    extras=[];facts=candidates(a)
    if role=='interaction':
        for hit in missing(a)[:2]:
            name=hit['frame'];extras.append((name,G/'reprobe'/a/'window_switch'/(name+'.jpg')))
        for hit in (overflow(a) or [])[:1]:
            name=hit['frame'];extras.append((name,G/'reprobe'/a/'tips'/(name+'.jpg')))
        if not extras:
            for root,key in [('period','edge2'),('wide','bottom')]:
                p=D/root/a/(key+'.jpg')
                if p.exists():extras.append((key,p))
    if role=='visual':
        for key in ('vol2','edge2'):
            p=D/'period'/a/(key+'.jpg')
            if p.exists():extras.append((key,p))
    explain=' edge2、vol2及bottom是靠右或量区悬停，window数字是按钮切换后，tip数字是小窗口悬停。DOM信息只作线索，不能用未捕获DOM推断画面一定缺少浮窗。'
    return (imgs[:12-len(extras)]+extras),ADVICE[role]+explain+json.dumps(facts,ensure_ascii=False)
