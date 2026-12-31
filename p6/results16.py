"""Join fresh specialist evidence to physical observations. No human labels."""
from common import *
from experts16 import RUBRIC,G,validate
from judge10 import check
from findings13 import probes13
from evidence13 import combine
from evidence15 import refine,collect
from geometry16 import signals
hierarchy=read(H/'qc/hierarchy.json')
groups=list(hierarchy)[:2]
keys=[k for g in groups for k in hierarchy[g]]
def assemble(run,a,follow=True):
    root=G/run
    intent=read(root/('intent-'+a+'.json'))
    verdict={}
    for role in RUBRIC:
        for prefix in (['','follow-'] if follow else ['']):
            p=root/(prefix+role+'-'+a+'.json')
            if prefix and not p.exists():continue
            packet=read(p)
            if packet.get('ok')!=True:raise ValueError('missing judge')
            validate(packet['value'],role,set(packet['frames']))
            for t in packet['value']['items']:
                verdict[t['id']]=dict(**t,source=p.name)
    browser=signals(a)
    physical=check(a,dict(s=[0]*8,why={}),browser)
    if not physical['complete']:raise ValueError('missing states')
    items={}
    for j,key in enumerate(keys):
        model=verdict[j]
        findings=list(physical['findings'][j])
        for code,value in browser[j].items():
            if code in ('axis_cut','label_bar','mark_bar','tick_collision','underfill') and value and value[0]!='leftpan':
                findings.append([code,value])
        reason=model['reason'] if not model['label'] else ''
        if reason:findings.append(['vision',reason])
        items[key]=dict(label=int(not findings),findings=findings,visual=reason,browser=browser[j],review=False,expert=model)
    st=read(D/'check13'/a/'states.json')['states']
    items=combine(items,probes13(a),st)
    info=collect(a)
    items=refine(items,info)
    from boundary16 import overlap
    from market16 import audit
    info['packaged_market']=audit(a)
    info['panel_intrusion']=overlap(a)
    if info['panel_intrusion']:
        v=items['usability']
        v['findings'].append(['label_over_volume_heading',info['panel_intrusion'][0]])
        v.update(label=0,review=False)
    sweep=G/'sweep'/a/'trace.json'
    if sweep.exists():
        trace=read(sweep)
        info['zoom_sweep']=dict(count=len(trace),stable=[z for z in trace if z.get('stable')])
        if info['zoom_sweep']['stable'] and items['usability']['label']:items['usability']['review']=True
    from rules16 import apply
    if run!="pilot":items=apply(a,items,info)
    from packet21 import enabled,evidence_root
    if enabled(run,a):
        from verify_geometry22 import detect
        folder=evidence_root(a)
        hits=detect(read(folder/'receipt.json')['states'])
        info['intersections']=hits
        for key,hit in hits.items():
            path=folder/(hit['frame']+'.jpg')
            if not path.is_file():raise ValueError('missing intersection evidence')
            hit['image']=str(path.relative_to(D))
            items[key]['findings'].append(['geometry',hit])
            items[key].update(label=0,review=False)
        from reconcile22 import reconcile
        reconcile(items,hits,intent)
    action=root/('actions-'+a+'.json')
    agent=read(action) if follow and action.exists() else None
    if enabled(run,a) and follow:
        from agent16 import routing
        info['routing']=routing(run,a)
        reviews=[read(path) for role in RUBRIC if (path:=root/('actions-'+role+'-'+a+'.json')).exists()]
        if reviews:agent=dict(reviews=reviews,attempts=[t for v in reviews for t in v['attempts']])
    result=dict(id=a,run=run,requirements=intent,items=items,checks=info,agent=agent,
        groups={g:min(items[k]['label'] for k in hierarchy[g]) for g in groups},
        review=[k for k,x in items.items() if x['review']])
    if enabled(run,a) and follow:
        from evidence23 import apply as attach_ink
        attach_ink(a,result)
        from pane24 import enabled as panel_enabled, facts
        if panel_enabled(run,a):
            from post24 import apply as postcheck
            result=postcheck(result)
    return result
def batch(run,roster,name,follow=True):
    ids=read(G/(roster+'.json'))
    target=G/(name+'.json')
    if target.exists():raise FileExistsError(target)
    pred={a:assemble(run,a,follow) for a in ids}
    write(target,pred)
if __name__=='__main__':batch(*sys.argv[1:4],follow='--first' not in sys.argv)
