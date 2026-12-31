"""Separate reproducible defects from candidates. No human labels at inference."""
from visual import D, H, read, re
from itertools import combinations

def check(a,v,signals):
    root=D/'repeat10'/a
    complete=(root/'states.json').exists()
    states=read(root/('states.json' if complete else 'partial.json'))['states']
    drag=read(D/'drag10'/a/'states.json')
    findings=[[] for _ in range(8)]
    def add(j,source,reason):
        findings[j].append([source,reason])
    for key in ('leftdrag','rightdrag'):
        u=drag['states'].get(key)
        if not u:continue
        for l,t,r,b,txt in u['spans']:
            if re.fullmatch(r'\d{4}[-/]\d\d[-/]\d\d',txt) and max(-l,r-drag['rect']['width'])>=3:
                add(3,key,[txt,l,r,drag['rect']['width']])
    for stage,s in states.items():
        if stage in ['middle','low','right','left','rightpan','leftpan']:continue
        box=s['rect'];x,y=box['x'],box['y'];end=x+box['width']
        if stage=='initial' and s['width']>1300:add(7,stage,s['width'])
        texts=[t for g in s['geometry'] for t in g['text'] if y<t[1]<y+box['height'] and x-40<t[0]<end+5 and len(t[4])<35]
        for t in texts:
            if re.fullmatch(r'(?:\d{2,4}[-/])?\d\d[-/]\d\d',t[4]) and max(x-t[0],t[2]-end)>=4 and t[2]>x+4 and t[0]<end-4:add(3,stage,t)
        for t,u in combinations(texts[:140],2):
            if t[4]!=u[4] and all(re.fullmatch('[0-9./-]+万?',z[4]) for z in [t,u]) and min(t[2],u[2])-max(t[0],u[0])>3 and min(t[3],u[3])-max(t[1],u[1])>3:
                if '万' in t[4]+u[4] or '/' in t[4] or '-' in t[4] or v['s'][1]>=2:add(1,stage,[t,u])
    def dates(s):
        return {t[4] for g in s['geometry'] for t in g['text'] if t[1]<s['rect']['y'] and re.fullmatch(r'20\d\d[-/]\d\d[-/]\d\d',t[4])}
    mid,right=map(dates,[states['middle'],states['right']])
    feedback=bool(mid and right and mid!=right)
    why=[v['why'].get(str(j),'') if v['s'][j]>=2 else '' for j in range(8)]
    if why[0]:
        axis=re.search('纵轴(?!约)|轴刻度|坐标刻度',why[0][:90])
        if axis and re.search('刻度|轴上.*数字|轴.*叠字',why[0][:110]) and not re.search('动态标签|悬停.*动态价格|蜡烛.*压|量柱.*压|实体与.*轴|纵轴约|横轴.*之间',why[0][:100]):add(1,'axis-label',why[0])
        if (not axis or re.search('影线|蜡烛|K线|量柱|实体',why[0]) or (why[1] and re.search('量柱|蜡烛|影线|文字与|图内|价格图',why[0]))) and not re.search('引出的竖线|虚线直接穿过|圈注标记|圆点事件符号|圆圈压到',why[0][:100]):add(0,'vision',why[0])
    if why[1] and not re.search('动态显示|动态价格|随水平十字',why[1][:75]) and ('放大后平移' not in why[1] or '全状态' in why[1] or findings[1]):add(1,'vision',why[1])
    if 'tick_overlap' in signals[1] and signals[1]['tick_overlap'][0] in ('month','quarter','all','out'):add(1,'control',signals[1])
    if why[2] and re.search('滑块|右侧价格纵轴|极值说明|绘图区左下|图表卡片右边框|线.*被.*蜡烛|蜡烛.*遮挡.*线',why[2][:130]) and not (findings[1] and '纵轴刻度文字之上' in why[2]):add(2,'vision',why[2])
    if 'hover_date' in signals[2] and signals[2]['hover_date'][2]>=8 and why[2] and re.search('遮挡|遮住|遮盖|压盖|遮蔽',why[2]):add(2,'date-hidden',signals[2]['hover_date'])
    if why[3] and not re.search('视口|页面右|小图|副标题|浏览器',why[3][:90]):add(3,'vision',why[3])
    if 'slider' in signals[3]:add(3,'slider',signals[3]['slider'])
    ev=signals[4]
    if ('still' in ev and not feedback and why[4] and not findings[7]) or ('double' in ev and why[4] and (len(ev['double'][1])>=3 or '三处' in why[4])) or ('transparent' in ev and ev['transparent'][-1].endswith(', 0)')) or 'outside' in ev or 'tooltip_out' in ev or re.search('拖动未|失灵|无响应|没有任何反馈',why[4]):add(4,'interaction',ev or why[4])
    for j in (5,6):
        if (j==5 or not findings[5]) and why[j] and '放大后平移' not in why[j] and v['s'][j]>=3:add(j,'vision',why[j])
    if (why[7] and not findings[5] and not re.search('挤压|大片空白',why[7])) or ('axis_spill' in signals[7] and findings[3] and signals[7]['axis_spill'][0]!='initial'):add(7,'layout',why[7] or signals[7])
    scores=[int(not f) for f in findings]
    return dict(complete=complete,labels=scores+[min(scores[:4]),min(scores[4:])],findings=findings,review=[j for j in range(8) if scores[j] and (why[j] or signals[j])],external_feedback=feedback)

def screen10(a,cohort='verify'):
    from evidence15 import screen
    return screen(a,cohort)

if __name__=='__main__':
    import argparse,json
    cli=argparse.ArgumentParser()
    cli.add_argument('id')
    cli.add_argument('--cohort',choices=['verify','external'],default='verify')
    args=cli.parse_args()
    if not re.fullmatch('[A-Za-z0-9_-]+',args.id) or args.id not in read(D/(args.cohort+'.json')):
        cli.error('unknown chart')
    print(json.dumps(screen10(args.id,args.cohort),ensure_ascii=False,indent=2))
