"""Grade measured interaction evidence. No human or reference grades as inputs."""
from measure import collect_features,folder,DATE,NUM
from replay import D,H,read,write,rows,batch,ids,sys
from api import STORE
from base_probe import eligible
import k,policy,re
from collections import Counter
PROMPT="""审阅网页候选故障。只有截图观察、几何或操作实测支持才报错，不要以‘功能存在’代替检查布局与读数。
geometry为实测文字边界与图元。initial初开，zoom滚轮后，pan右拖后，return反拖后，rangeN点过的区间按钮。axis是两刻度及重叠宽高、位置，text为两文本相交，text_bar为标注与竖条相交，axis_bar为价格文字与图元相交，附文字坐标、相交数及第一个竖条边界。宽度很窄、长度接近整个图的竖线可能是网格或十字线，宽度明显大于相邻蜡烛且包含整个标注的矩形可能是文字底色。区分这些情况。date/label/value的末两数为被容器裁掉的宽高像素。truncated为另一路绘制时越界量，列表为状态、文字、像素、横坐标、纵坐标。画布主动省略年份、正常出窗不算，部分文字截断才算。
spans逐状态提供估计图元数、横向占比、可识别的日期，仅为近似。初开正常也要看操作后的布局、空白、错位和切换。真实交互导致半幅以上空白或图衰减至空、控件失效判usability。区间操作后两头标记越出正常布局且遮住界面也算失稳。不要仅因缩放后显示的天数减少、未实现题面没要求的手势或坐标轴变化而判不稳。滚轮后平移仍有余白需看数据是否明显被挤出图。
悬停读数即使在顶部也可，多个位置都重复显示两套相同动态日期时属于交互缺陷。随鼠标移动的提示正常，不重复判图层。核查多点开高低收后判断，方法不同不扣。标注与K柱、箭头、均线穿过文字判candle_text_overlap，非文字层如说明框、量柱或工具面板遮住蜡烛判element_overlay，两个静态坐标刻度重叠判axis_text_overlap。功能和布局分别判。"""
def evidence(pack,path):
    f=collect_features(path)
    states=read(path/'states.json')['states']
    over={}
    for status,s in states.items():
        if status in ('left','right'):continue
        for t in s['labels']:
            text=t['t']
            if t['k']!='canvas' or not 4<=t['spill']<=len(text)*7.2:continue
            if not (DATE.fullmatch(text) or re.search('最高|最低|高点|低点|买入|放量|量峰|收盘|日$|月$',text)):continue
            over.setdefault(text,[status,text,t['spill'],t['x'],t['y']])
    f['truncated']=list(over.values())[:14]
    f['duplicate']=pack.get('drawing',{}).get('duplicate_signal',False)
    f['gesture']=gesture(pack)
    return f
def gesture(p):
    for key,details in p.get('actions',{}).items():
        if not isinstance(details,dict) or details.get('repeated'):continue
        valid=0;lost=0
        for ok,path,b,a in details.get('detail',[]):
            if not path.endswith('select') or None in b:continue
            if ok:valid+=1
            if a[2]!=None and a[2]<b[1]-1 and (a[1]==None or a[1]<b[1]):lost+=1
        if lost>=2 and not valid:return [key,lost,'拖选后右侧测点落到原中点左侧，重复丢失选区']
    return []
def revise(initial,packet,f):
    v={key:list(pair) for key,pair in initial.items()}
    if 'contract' in packet:policy.finalize(v,packet)
    if f['gesture']:v['interaction']=[0,str(f['gesture'])]
    if f['duplicate']:v['interaction']=[0,'多个指针位置在主副图出现同一天的两套动态日期 '+str(packet['drawing']['duplicate_traces'][:2])]
    for state,c in f['geometry']:
        if c[0]=='axis' and min(c[3:5])>=5:v['axis_text_overlap']=[0,f'{state} 两刻度重叠 {c[1:5]}']
        if c[0]=='date' and c[4]>=5:v['edge_clipping']=[0,f'{state} 日期 {c[1]} 被图框截去 {c[4]} 像素']
    return v
def grade(job,pack,path,live=False,rep=0):
    f=evidence(pack,path)
    prompt=k.FORMAT+PROMPT+(k.MOVEMENT if 'contract' in pack else '')
    values,ref=k.judge(job+'.review',prompt,dict(pack,measurements=f),k.UI,live,rep)
    v=revise(values,pack,f)
    return dict(complete=True,labels=v,groups=k.groups(v),measured=f,initial=values,refs={'ui':ref})
def run(a,live=False):
    dst=D/'results/ui'/(a+'.json')
    if dst.exists():return
    packet=STORE/'packets3'/a/'ui.json'
    if not packet.exists():packet=D/'base'/a/'ui.json'
    d=grade('next.ui.'+a,read(packet),folder(a),live)
    write(dst,dict(id=a,**d))
def cases(s):
    if s=='fresh':return eligible()
    if s.startswith('K'):return rows('K',s[1:])
    return ids(s)
if __name__=='__main__':
    batch(lambda a:run(a,'--live' in sys.argv),[a for s in sys.argv[1:] if not s.startswith('-') for a in cases(s)],36)
