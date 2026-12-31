"""V30 coverage follow-up packet builder, with the previous specialist result optional.
This module writes no actions or verdicts. Only the final packet is committed.
"""
from agent16 import G,read,images,BASE,RUBRIC,ACTIONS,take
import json,subprocess
def build(run,a,role,action,prior=None):
    root=G/run
    audit={'requested':action,'role':role,'attempts':[]}
    for op in dict.fromkeys([action,'hover_sweep' if role=='interaction' else 'axis_scan']):
        try:
            new,actions=take(a,op)
            audit['attempts'].append(dict(op=op,frames=[n for n,_ in new],range_change=actions))
            if new:break
        except (OSError,subprocess.SubprocessError) as e:
            audit['attempts'].append(dict(op=op,error=type(e).__name__))
    from packet21 import enabled as multi
    path=root/('actions-'+(role+'-' if multi(run,a) else '')+a+'.json')
    if not audit['attempts'][-1].get('frames'):raise ValueError('no new evidence')
    keep={t['frame'] for t in (prior or {}).get("items",[]) if t['label']==0}
    old=images(a,role)
    from review16 import packet
    extra,hints=packet(a,role,new)
    imgs=sorted(old,key=lambda x:x[0] not in keep)[:12-len(new)-len(extra)]+new+extra
    from packet21 import enabled,evidence_root,packet as coverage_packet
    if enabled(run,a):
        asked=(prior or {}).get('action','none')
        audit['modelRequest']=asked
        requested=[]
        if asked in ACTIONS and asked!=op and len(audit['attempts'])<2:
            try:
                extra_frames,_=take(a,asked)
                requested=extra_frames if len(extra_frames)<=2 else [extra_frames[0],extra_frames[-1]]
                audit['attempts'].append(dict(op=asked,frames=[n for n,_ in requested]))
                hints+=' 同时补测该专项原请求 '+asked+'，仅看实际附图。'
            except (OSError,subprocess.SubprocessError) as e:
                audit['attempts'].append(dict(op=asked,error=type(e).__name__))
        from pane24 import supplement as panel_evidence
        panes,context=panel_evidence(run,a,role)
        pinned=[t for t in coverage_packet(a,role,old,required=panes)[0] if t[0] in keep]
        detail=[]
        if role in ('visual','interaction'):
            from labels22 import images as labels
            detail=labels(a)
            if role=='interaction':
                detail=sorted(detail,key=lambda z:z[0]!='eventLabel')
                hints+=' 对布局项查看事件标注在网格线附近是否有笔画糊成一团、文字描边遮住字符、长标记挤出边界的现象。仅字小且完整可辨则不扣。'
            hints+=' highLabel、lowLabel、volumeLabel、eventLabel 为重新打开初始图的最高、最低、成交量、事件局部，设备像素比 2，画布可能重新渲染。对照 base，检查标签笔画被切掉、图形压字，尤其最低价与蜡烛。不要拿局部图四边当成页面边界，高清下正常不能推翻原图确有的截字。'
        from evidence23 import attach
        targeted,focus=attach(a,role)
        imgs,more=coverage_packet(a,role,old,required=requested+new+pinned+[('base',evidence_root(a)/'base.jpg')]+panes+targeted+detail)
        if panes:hints+=context
        if targeted and all(t in imgs for t in targeted):hints+=focus
        hints+=more
        if op=='fresh_drag':
            hints+=' 新开页面每步重新定位，无滚轮干扰。lowLeft 与 highRight 左下右上悬停，dragStart、held、dropped 是水平拖选前中后，newHover 为再悬停，cleared 移出。priorScrollY 是旧轮滚动位移，滚动本身正常。核对两点浮窗位置与读数、松手后旧价签是否滞留或遮挡。startReadoutStillAtDrop 说明松手约 0.9 秒后仍显示起点读数。请对照横轴，确认区间已经改变且仍展示与光标不符的信息，单独数值不变不扣分。只有浮窗横移、无阅读影响时不要据此扣分。实测像素 '+json.dumps(actions,ensure_ascii=False)
        new=[(k,p) for k,p in requested+new if (k,p) in imgs]
        audit['sentFrames']=[k for k,p in imgs]
        audit['deliveredRequest']=any(t['op']==asked and set(t.get('frames',[])).intersection(audit['sentFrames']) for t in audit['attempts']) if asked in ACTIONS else None
    intent=read(root/('intent-'+a+'.json'))
    prompt=BASE+'\n本次为最后复核，action 置 none。逐项从全部证据独立复判。补测动作 '+op+' 新帧 '+str([n for n,_ in new])+'。sweep为左右价格、左右量区，edge为偏移缩放，after为交互后修改宽度。只对明确要求移动端的题依据手机宽度单独扣分。未点中控件不能认定失败。专项标准 '+json.dumps(RUBRIC[role],ensure_ascii=False)+'\n本题要求 '+json.dumps(intent,ensure_ascii=False)
    if run!="pilot":
        from context16 import COMMON,FOCUS,measure
        prompt+=hints+COMMON+FOCUS[role]+json.dumps(measure(a,intent),ensure_ascii=False)
    if run not in ('pilot','develop'):
        from focus16 import ADVICE
        prompt+=ADVICE[role]
    return prompt,imgs,audit
