"""At most two complementary specialists per page. Never execute model-generated code or selectors."""
import json,sys,subprocess,re,threading
from experts16 import RUBRIC,BASE,validate,images,ACTIONS,G,D,read
from pathlib import Path
gate=threading.BoundedSemaphore(6)
def plan(run,a):
    root=G/run
    intent=read(root/('intent-'+a+'.json'))
    must=' '.join(intent['must'])
    from review16 import needs,candidates
    request=needs(a,candidates(a))
    from packet21 import enabled,request_recheck
    if enabled(run,a):
        from drag22 import evidence,one
        one(a)
        steer,frames,facts=evidence(a)
        if steer and (not request or request[1]!='window_switch'):
            request='interaction','fresh_drag'
        if not request:request=request_recheck(a)
    steps=[request] if request else []
    for role in ('interaction','finance','visual'):
        obj=read(root/(role+'-'+a+'.json'))['value']
        ask=obj.get('action','none')
        if ask in ACTIONS:steps.append((role,ask))
    if not steps:
        if re.search('手机|移动端',must):steps.append(('visual','narrow'))
        elif re.search('拖选|滑块',must):steps.append(('interaction','drag_handles'))
        elif re.search('切换',must):steps.append(('interaction','window_switch'))
        else:
            for role in ('interaction','finance','visual'):
                for t in read(root/(role+'-'+a+'.json'))['value']['items']:
                    if re.search('无法确认|无法验证|未能确认|证据不足|无法判断|疑似',t['reason']):
                        steps.append((role,{4:'hover_sweep',7:'edge_zoom'}.get(t['id'],'axis_scan')))
    if not enabled(run,a):return steps[:1]
    return bounded(steps)

def bounded(steps):
    # A request with a different role needs its own verdict even if both want the same operation.
    selected={}
    for role,op in steps:
        selected.setdefault(role,op)
        if len(selected)==2:break
    return list(selected.items())

def routing(run,a):
    root=G/run
    planned=dict(plan(run,a))
    requests={r:read(root/(r+'-'+a+'.json'))['value'].get('action','none') for r in RUBRIC}
    return dict(requested=requests,scheduled=planned,
                unserved={k:v for k,v in requests.items() if v in ACTIONS and k not in planned},
                substituted={k:v for k,v in requests.items() if v in ACTIONS and k in planned and planned[k]!=v})

def take(a,action):
    if action=='fresh_drag':
        from drag22 import evidence
        _,frames,facts=evidence(a)
        return frames,facts
    if action not in ACTIONS:raise ValueError(action)
    root=G/'reprobe'/a/action
    if not (root/'states.json').exists():
        with gate:
            subprocess.run([sys.executable,'-B',str(D/'probe16.py'),a,action],timeout=52,check=True,stderr=subprocess.DEVNULL)
    st=read(root/'states.json')
    return [(name,root/(name+'.jpg')) for name in st['states'] if name!='before'][:5],st['actions']
def follow(c,run,a,role,action):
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
    path.write_text(json.dumps(audit,ensure_ascii=False))
    if not audit['attempts'][-1].get('frames'):raise ValueError('no new evidence')
    prior=read(root/(role+'-'+a+'.json'))['value']['items']
    keep={t['frame'] for t in prior if t['label']==0}
    old=images(a,role)
    from review16 import packet
    extra,hints=packet(a,role,new)
    imgs=sorted(old,key=lambda x:x[0] not in keep)[:12-len(new)-len(extra)]+new+extra
    if run.startswith('evidence17') and role=='interaction':
        from packet17 import supplement
        imgs,hints=supplement(a,old,new,keep)
        new=[(k,p) for k,p in new if (k,p) in imgs]
        if not new:
            audit['no_new_frame']=True
            (root/('actions-'+a+'.json')).write_text(json.dumps(audit,ensure_ascii=False))
            return
    from packet21 import enabled,evidence_root,packet as coverage_packet
    if enabled(run,a):
        asked=read(root/(role+'-'+a+'.json'))['value'].get('action','none')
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
        path.write_text(json.dumps(audit,ensure_ascii=False))
    intent=read(root/('intent-'+a+'.json'))
    prompt=BASE+'\n本次为最后复核，action 置 none。逐项从全部证据独立复判。补测动作 '+op+' 新帧 '+str([n for n,_ in new])+'。sweep为左右价格、左右量区，edge为偏移缩放，after为交互后修改宽度。只对明确要求移动端的题依据手机宽度单独扣分。未点中控件不能认定失败。专项标准 '+json.dumps(RUBRIC[role],ensure_ascii=False)+'\n本题要求 '+json.dumps(intent,ensure_ascii=False)
    if run!="pilot":
        from context16 import COMMON,FOCUS,measure
        prompt+=hints+COMMON+FOCUS[role]+json.dumps(measure(a,intent),ensure_ascii=False)
    if run not in ('pilot','develop'):
        from focus16 import ADVICE
        prompt+=ADVICE[role]
    if enabled(run,a) and (G/'calls.jsonl').exists():
        history=(json.loads(line) for line in (G/'calls.jsonl').read_text().splitlines() if line.strip())
        if any(r.get('finish')=='length' and r['task']=='follow-'+role+'-'+a and r['run']==run for r in history):
            prompt+=' 本次补测上次触达输出上限。只看指定项目，按优先级核对可见证据，每项只给一个实例和简短结论，严禁逐蜡烛枚举、输出过程或扩展其他项目。'
    return c.call(run,'follow-'+role+'-'+a,prompt,imgs,lambda v:validate(v,role,{k for k,_ in imgs}))
def repair(c,run,a):
    from experts16 import expert
    if not (G/run/('intent-'+a+'.json')).exists():
        from intent16 import spec
        spec(c,run,[a])
        if (G/(run+'-pair.json')).exists():
            from carbon16 import Paired
            try:expert(Paired(c),run,a,'interaction')
            except Exception as e:print('pair incomplete',type(e).__name__,flush=True)
    if (G/(run+'-pair.json')).exists():
        from carbon16 import Paired
        if not (G/run/('interaction-'+a+'.json')).exists():
            expert(c,run,a,'interaction')
    for r in RUBRIC:
        if not (G/run/(r+'-'+a+'.json')).exists():expert(c,run,a,r)
    for role,act in plan(run,a):
        if not (G/run/('follow-'+role+'-'+a+'.json')).exists():follow(c,run,a,role,act)

def follow_roles(c,run,a,steps):
    # Serialize shared browser-cache writes for the same page.
    for role,op in steps:follow(c,run,a,role,op)

def schedule(c,run,ids):
    jobs=[]
    if (G/(run+'-pair.json')).exists():
        from experts16 import expert
        from carbon16 import Paired
        jobs.extend((expert,(Paired(c),run,a,'interaction')) for a in ids if (G/run/('intent-'+a+'.json')).exists() and not (G/'carbonpair'/('interaction-'+a+'.json')).exists())
    for a in ids:
        if not all((G/run/(r+'-'+a+'.json')).exists() for r in RUBRIC):
            jobs.append((repair,(c,run,a)))
            continue
        pending=[(role,act) for role,act in plan(run,a) if not (G/run/('follow-'+role+'-'+a+'.json')).exists()]
        if pending:jobs.append((follow_roles,(c,run,a,pending)))
    return jobs
