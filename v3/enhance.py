from api import *
from k import *
from focus import proof,candidates
from collections import Counter
from statistics import median,mean

NEWVIEW="""仅评桌面截图的可读性和功能。不得用金融文字、统计口径、通常默认多展示一段历史、快照或摘要的算错去扣UI。只查明示的图表组件。两图先分清哪个是日K。识图会漏看也会幻觉，尤其容易把单独显示的“23日”“8月”误当缺字，轴刻度省略年、月本身正常。图内锚点中的最后一项是文字超出画布的像素，负数=在框内。小于3像素不可断言。对照focus每格原本要画的文字和实际可见局部，量峰、一次性和两端极值重点看。即使识图说完整，只显示后半且有实测越框就必须判裁切。对图内几根蜡烛的基准色带、左上读数栏遮住极值、文字压在量柱上均判图层；图标、K柱、箭头刺入价格或文字叠压判图内文字，正常引线贴点通过。移动浮窗避让后可读不扣。重点看故障后果，避免重复。量柱异常高遮挡和缩成基线是实质问题。刻度合理、蜡烛可辨且无反证即可判通过，不强求逐根验真。初始与缩放后空白占大半或挤成一团才判稳定性问题。"""
MOV="""运动测量第一优先。每行是左、中、右及量图交易日编号，-1为最新，第四列不当作右端。pre为初始，zoom为平移前，after为每次操作后。拖选必须跨度缩小且保留原中点，三点相同/错序或中点跑到新窗口外是失败，不能当缩放成功。只有明确的主图框选不能用手柄代替，开关启用后成功可过。可拖动浏览时区间发生合理变化即可，右端留白可据左中两点判断。悬停只要至少两个位置证实必需读数动态更新，偶尔一个点落空不扣；固定栏亦可。成交量需区分量图和读数，要求昨收必须有实际数，要求量含单位不能仅有无量纲原值。interaction只评悬停、缩放与拖选，不得用静态摘要矛盾扣这项。"""
NEWFIN="""注意统计窗口和视图分开，产品允许自由调整展示范围，较宽图窗或全量交易日历统计不能被当成题面区间计算有误，除非明确说初开就是那个区间。日报、月报和异常统计可有独立窗口。不因行情文件量纲未声明判错，明确矛盾才判。finance.drawdown只含价格极值与回撤，不含最大成交量、定投或新闻。finance.return只评申明的区间涨跌及其摘要首尾价，不评单日涨跌、定投收益或基准比较。finance.count须有涨跌天数、阴阳根数、阈值或异动统计，不能因出现交易日数量或单日涨跌就打分。finance.claim只看另外的研究判断、比较、最大量、消息或回测主张，不能重复前四项。定投检验本金=每期金额乘期数，单位差百倍即使另有算对也扣。按附加程序底稿检查量峰和公告日计数，附录中阴阳按开收比；检查“以上”“达到”的等号和阈值清单遗漏。引述未经证实的其他消息须区分原文还是推断。"""
def movement(packet):
    results=[]
    for key in ('main','extra'):
        if key not in packet:continue
        p=packet[key]; m=p['motion']
        for i,action,path in p['paths']:
            if not path.endswith('select'):continue
            pre=m['pre'+str(i)][:3]
            post=m['after'+str(i)+action][:3]
            if None in pre or pre!=sorted(set(pre)):continue
            r={'action':action,'path':path,'pre':pre,'post':post}
            if None not in post:
                r['valid']=bool(post[0]<post[1]<post[2] and post[0]-1<=pre[1]<=post[2]+1 and post[2]-post[0]<pre[2]-pre[0])
            elif post[1]!=None and abs(post[1]-pre[1])>(pre[2]-pre[0])*.52:r['valid']=False
            results.append(r)
    return results
def enrich(packet,folder,job,live,rows=None,extra=None):
    page=read(folder/'page.json')
    focus,ref=proof(job,folder,live)
    packet['focus']=focus
    packet['labels_at_edges']=[r for r in candidates(page) if r[-1]>=4][:15]
    packet['movement_check']=movement(packet)
    packet['box']=page.get('box')
    if extra:
        for name,path in extra.items():
            if path.exists():
                record=read(path)
                if name=='events':
                    packet['click']={key:r for key,r in record.items() if key.startswith('event')}
                else:
                    log=inspect(path,rows)
                    packet['special_probe']=dict(paths=log['paths'],motion=log['motion'],sample=log['readings'].get('pre0',[]))
    return ref
def reconcile(labels,packet):
    revised={}
    def rule(key,explanation):
        if labels[key][0]!=0:
            revised[key]=labels[key]
            labels[key]=[0,explanation]
    mc=packet.get('movement_check',[])
    ops=packet.get('contract',{}).get('区间操作','')
    if len(mc)>=2 and all(m.get('valid') is False for m in mc) and ('框选' in ops or not any(z[2] in ('handles','range') for z in packet.get('extra',{}).get('paths',[]))):
        rule('interaction','两次主图拖选无法同时缩小跨度、维持日期顺序并保留中点 '+str([(z['pre'],z['post']) for z in mc[:2]]))
    for _,name,x,y,t,spill in packet.get('labels_at_edges',[]):
        if (name=='top' or '缩放' in name or '平移' in name or '浏览' in name) and 9<=spill<=len(t)*8-3 and len(t)>=6 and re.search('高|低|最新|买入|量峰|^B[0-9]',t):
            rule('edge_clipping',f'{name} 绘制「{t}」越过画布 {spill}px，局部图复核')
            break
    return revised
def supplements(packet):
    w=packet['raw'][-packet['stats']['days']:]
    packet['stats']['yang_yin_flat']=[sum((float(r[2])>float(r[1]))-(float(r[2])<float(r[1]))==s for r in w) for s in (1,-1,0)]
    if packet.get('announcements'):
        try:packet['announcement_counts']=dict(Counter(r['date'] for r in json.loads(packet['announcements'])['items'] if r['date']>=w[0][0]))
        except (ValueError,KeyError):pass
    if '定投' in packet['contract']['专项复核']:
        def simulate(items,j):
            n=len(items)
            shares=sum(1/float(w[i][j])/n for i in items)
            return [n,round((shares*float(w[-1][2])-1)*100,6)]
        days=[i for i,r in enumerate(w) if not i or w[i-1][0][:7]!=r[0][:7]]
        packet['frictionless_equal_budget']={name:{j:simulate(idx,t) for t,j in [(1,'open'),(2,'close')]} for name,idx in [('daily',range(len(w))),('monthly',days),('full_months',days[1:]),('once',[0])] if idx}
    if '阈值' in packet['contract']['专项复核'] or '异常日' in packet['contract']['专项复核']:
        series=packet['raw']
        vol=[float(r[5]) for r in series]
        amp=[0]+[100*(float(r[3])-float(r[4]))/float(prev[2]) for prev,r in zip(series,series[1:])]
        packet['anomaly_candidates']=[[series[i][0],round(amp[i],4),round(vol[i]/mean(vol[i-20:i]),4),round(vol[i]/median(vol[i-20:i]),4)] for i in range(max(20,len(series)-len(w)),len(series)) if (amp[i]>=4 or vol[i]>=1.4*min(mean(vol[i-20:i]),median(vol[i-20:i]))) and min(mean(vol[i-20:i]),median(vol[i-20:i]))>0]
        packet['anomaly_columns']='date,振幅%,比前20日均量,比前20日中位量；仅候选非全表'
    return packet

