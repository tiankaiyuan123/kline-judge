"""Evidence-gated amendments, postprocessing the two prior DPSK verdicts."""
import re
from prepare import read,write,D,N,H,STORE
from detect import signals
import k
def decide(prior,probe,f,contract=False):
    v=prior['labels'].copy()
    diffs={}
    review={}
    def setmark(key,mark,reason):
        if v[key][0]==mark:return
        diffs.setdefault(key,v[key])
        v[key]=[mark,reason]
    def report(key,source,why):
        if source not in f:return
        setmark(key,0,why+' '+str(f[source][0]))
    def start(source):return source in f and f[source][0][0]=='initial'
    # An accusation that is contradicted by a second inspection is not automatically reliable.
    for key,(mark,why) in prior['labels'].items():
        if key not in probe['labels']:continue
        second,proof=probe['labels'][key]
        if second==mark:continue
        if mark==0 and second==1:
            review[key]=[mark,why,second,proof]
            if key=='element_overlay' and not contract and not re.search('无法|大面积|固定遮|重合区域',why):
                setmark(key,1,'复查未确认持续遮挡，保留原分歧。'+proof)
            if key=='edge_clipping' and not contract and not re.search('左端日期|右端日期|滑块|滑条|缩放条|年月日|只露|仅露',why):
                setmark(key,1,'未复现持续裁切。'+proof)
        if key=='candle_text_overlap' and second==0 and not contract and re.search('蜡烛|影线|K柱|K线|柱体|标注|买入|量柱',proof):
            setmark(key,0,'复查定位图文碰撞。'+proof)
    axis='axis_text_overlap'
    if start('back'):report(axis,'back','含价格或注释的底色框侵入轴刻度字形。')
    for name in ['ticks','dates']:
        if name in f and (not contract or start(name)) and (name!='dates' or start(name) or len(f[name])>1):
            report(axis,name,'刻度与相邻文字发生可测相交。')
    if 'hover_date' in f and ('hover_price' in f or prior['labels']['element_overlay'][0]==0):report('element_overlay','hover_date','动态日期的一部分被浮窗挡住。')
    if 'hover_price' in f and 'slider' in f and 'double' not in f:report('element_overlay','hover_price','悬浮数值与静态轴读数重叠。')
    if start('mark_bar'):report('candle_text_overlap','mark_bar','图内固定注释被柱体或影线穿过。')
    if start('notes'):report('candle_text_overlap','notes','固定注释与文本相交。')
    if start('date_bar'):report('candle_text_overlap','date_bar','日期文字与柱体相交。')
    if start('date_clip'):report('edge_clipping','date_clip','边界裁掉部分日期。')
    if start('note_clip'):report('edge_clipping','note_clip','标注文字被图框截断。')
    report('usability','blank','放大拖动后，柱体跨度不足原图宽度的六成。')
    if not contract:
        if 'slider' in f:
            report('edge_clipping','slider','悬停滑块，日期超出画布。')
        if 'no_box' in f and ('still' in f or v['interaction'][0]=='U' or probe['labels']['interaction'][0]=='U'):
            report('interaction','no_box','主图与量图多点未见悬浮明细，按历史悬浮框口径复核。')
        if 'overplot' in f:report('interaction','overplot','浮窗超出图面。')
        if 'overplot' in f and 'mark_bar' in f:report('usability','overplot','图中标注相交，指针移动后浮窗越过图界。')
        if 'dates' in f and 'notes' in f:report('usability','notes','操作后多处标注与日期拥挤。')
        if 'note_clip' in f and not start('note_clip') and len(f['note_clip'])>=2:report('usability','note_clip','缩放或拖动后数据标签出界。')
        if 'overaxis' in f:report('usability','overaxis','操作后图元侵入轴区。')
    report('interaction','outside','明细超出容器裁切边界。')
    if 'double' in f and len(f['double'])>=2 and v['interaction'][0]=='U':report('interaction','double','多处指针位置动态日期重复。')
    for key in list(diffs):
        if v[key][0]==diffs[key][0]:del diffs[key]
    return dict(id=prior['id'],labels=v,groups=k.groups(v),complete=True,refs=prior['refs'],review=review,delta=diffs,measurements=f)
def outcome(a,save=False):
    q=a+'.json'
    if (D/'originals'/a).exists():
        p=D/'prior'/q;t=D/'ui'/q
    else:
        p=N/'results/combined'/q;t=N/'results/ui'/q
    f=read(D/'measures'/q) if (D/'measures'/q).exists() else signals(a)
    z=decide(read(p),read(t),f,a.startswith('row-'))
    if save:write(D/'output'/q,z)
    return read(p),z

