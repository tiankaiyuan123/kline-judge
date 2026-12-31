"""Use directly supported second-pass findings and keep uncertain disagreements visible."""
from replay import D,H,read,write,batch,sys
from api import STORE
import k,screen,re
def combine(base,probe,contract):
    after={key:v for key,v in base['labels'].items()}
    measured=probe['measured']; signals=measured['geometry']
    change={};review={}
    def update(key,val):
        if after[key][0]!=val[0]:
            change[key]=after[key];after[key]=val
    for key,(mark,why) in probe['labels'].items():
        original=after[key][0]
        if mark==original:continue
        if original=='U' and mark==1:review[key]=[mark,why];continue
        if mark!=0:continue
        strong=False
        if key=='interaction':
            strong=bool(measured['gesture']) or measured['duplicate']
            if not contract and re.search('透明|浮窗.*超出|弹窗.*遮挡|提示框.*截|框.*越界',why):strong=True
        if key=='edge_clipping':
            strong=any(x[0] in ('label','date','value') and max(x[4],x[5])>=5 for _,x in signals)
            strong=strong or any(x[2]>=7 and len(x[1])>=4 for x in measured['truncated'])
            if contract:strong=any(s in ('initial','zoom') and x[0]=='date' and x[4]>=5 for s,x in signals)
        if key=='axis_text_overlap':
            strong=any(x[0]=='axis' and min(x[3:5])>=5 and (x[1]!=x[2]) and (not contract or state=='initial') for state,x in signals)
        if key=='candle_text_overlap':
            strong=any((x[0]=='text' and min(x[3:5])>=5 or
                        x[0]=='text_bar' and re.search('高|低|定投|买入|放量|量峰|事件|卖出|公告|财报',x[1]) and 1<=x[5][2]-x[5][0]<=26 and x[5][3]-x[5][1]<=130)
                       and (not contract or s=='initial') for s,x in signals)
        if key=='usability' and not contract:
            strong=bool(re.search('空白|空窗|失效|挤压|卡死|溢出',why))
        if strong:update(key,[0,why])
        else:review[key]=[0,why]
    # A sliding window is not broken just because fewer bars are shown.
    if not contract:
        spans=measured['spans']
        z=spans.get('zoom',[0,None])[1]
        for s,v in spans.items():
            if s in ('pan','return') and z and v[1] and z>=.78 and v[1]<=.57 and v[1]<z-.31 and v[0]>=15:
                update('usability',[0,f'{s} 后可视柱体横向占比从 {z:.1%} 降至 {v[1]:.1%}，可继续向数据范围外拖移'])
                break
    return dict(complete=True,labels=after,groups=k.groups(after),changed=change,review=review,refs={'first':base['refs'],'second':probe['refs']})
def build(a):
    base=STORE/'final'/(a+'.json')
    if not base.exists():base=D/'base'/a/'result.json'
    p=D/'results/ui'/(a+'.json')
    result=combine(read(base),read(p),a.startswith('row-'))
    write(D/'results/combined'/p.name,dict(id=a,**result))
if __name__=='__main__':
    for p in (D/'results/ui').glob('*.json'):build(p.stem)
