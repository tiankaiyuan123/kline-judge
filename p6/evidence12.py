"""Score observable defects only. No trained risk model or reference labels."""
from visual import D, H, read

from judge10 import check

def screen(a,cohort):
    from batch10 import replay
    from sensitive import signals
    source=('zoom-' if cohort in ('fresh','same') else 'detail-')+cohort
    v=vote(a,source,'neon')
    if not v:
        raise ValueError('Missing Neon observations')
    replay(a)
    browser=signals(a)
    result=check(a,v,browser)
    if not result['complete']:
        raise ValueError('Incomplete browser replay')
    hierarchy=read(H/'qc/hierarchy.json')
    groups=list(hierarchy)[:2]
    keys=[k for g in groups for k in hierarchy[g]]
    items={}
    for j,key in enumerate(keys):
        findings=list(result['findings'][j])
        reason=(v['why'].get(str(j)) or '').strip()
        # Recover concrete geometry and clearly described defects. Transient
        # and ambiguous reports remain review-only.
        if not findings:
            for code,details in browser[j].items():
                if code in ('axis_cut','label_bar','mark_bar','tick_collision','underfill') and details and details[0]!='leftpan':
                    findings.append([code,details])
            if reason and v['s'][j]>=2 and '放大后平移' not in reason:
                if j in (1,2) and not any(s in reason for s in ('动态价格','动态显示','十字光标')):
                    findings.append(['vision',reason])
                if j==4 and not result['external_feedback'] and any(s in reason for s in ('超出视口','无悬浮','无反馈','未出现','不响应')):
                    findings.append(['vision',reason])
        items[key]=dict(label=int(not findings),findings=findings,visual=reason,
                        browser=browser[j],review=not findings and bool(browser[j] or reason))
    return dict(profile='evidence12',model=v['model'],items=items,
                groups={g:min(items[k]['label'] for k in hierarchy[g]) for g in groups},
                review=[k for k,x in items.items() if x['review']],usage=v['usage'])
