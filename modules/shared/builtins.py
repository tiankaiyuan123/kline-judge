"""Adapters for the existing judge and separately installed upstream checks."""
from framework.interfaces import Finding, Result
from framework.registry import Registry


def snapshot(ctx, s):
    s.plot.evaluate('e=>e.scrollIntoView({block:"center"})')
    s.page.wait_for_timeout(160)
    return Result(dict(frame=s.screenshot('initial'),rect=s.plot.bounding_box()))


def hover(ctx, s):
    from hover39 import run_probe, summarize_receipt
    from common import write
    run_probe(s.page,s.frame,s.plot,s.folder,s.receipt)
    write(s.folder/'receipt.json',s.receipt)
    trace = summarize_receipt(s.folder)
    if trace['status']=='unverified':
        return Result(trace,'unavailable',trace.get('reason') or 'unverified')
    return Result(trace)


def reset(ctx, s):
    from state38 import eligible, probe, summarize_receipt
    from common import write
    if not eligible((ctx.task.workspace/ctx.task.html).read_text(errors='replace')):
        return Result(dict(status='not_applicable',verified=False),'unavailable','not_applicable')
    probe(s.page,s.frame,s.plot,s.snap,s.receipt)
    write(s.folder/'receipt.json',s.receipt)
    trace = summarize_receipt(s.folder)
    if trace['status']=='unverified':
        return Result(trace,'unavailable','unverified')
    return Result(trace)


def rows(ctx, s):
    from probe40 import check_rows
    data = dict(samples=[],rows='unavailable')
    try:
        check_rows(s.page,s.frame,s.plot,s.folder,data)
    except ValueError as exc:
        if str(exc)!='unstable_plot':
            raise
        return Result(data,'unavailable','unstable_plot')
    if data['rows'] in ('unavailable','inconclusive'):
        return Result(data,'unavailable',data['rows'])
    return Result(data)


def controls(ctx, s):
    from probe40 import check_controls
    data = dict(steps={},period='unavailable',range='unavailable')
    check_controls(s.page,s.frame,s.plot,s.folder,data)
    if all(data[k]=='unavailable' for k in ('period','range')):
        return Result(data,'unavailable','no_comparable_controls')
    return Result(data)


def action_options(options):
    if (set(options)!={'op','pane','x','y'} or options['op'] not in ('hover','zoom','drag')
            or options['pane'] not in ('price','volume')
            or any(type(options[k]) not in (int,float) or not .02<=options[k]<=.98 for k in ('x','y'))):
        raise ValueError('expected bounded tool coordinates, operation and pane')


def action(ctx, s):
    from explore34 import probe
    s.receipt['_out'] = str(s.folder)
    probe(s.page,s.frame,s.plot,s.snap,s.receipt,ctx.options)
    data = {k:s.receipt[k] for k in ('tool','steps','selected') if k in s.receipt}
    if 'selected' not in data:
        return Result(data,'unavailable','target_not_hit')
    return Result(data)


def action_payload(ctx, s):
    """Expose a stable projection of the existing browser tool to external agents."""
    import json
    result=action(ctx,s)
    if result.status!='ok':
        return Result({},'unavailable',result.reason)
    selected=result.data['selected']
    step=result.data['steps'][selected]
    refs=[ctx.node+'/'+key+'.jpg' for key in ('pointA','pointB','pointOut')]
    return Result(dict(action=ctx.options['op'],frames=refs,observations=[
        dict(key='selected_step',text=json.dumps(step,ensure_ascii=False),frames=refs)
    ]))


def hover_judge(ctx):
    from framework.evidence import legacy_path
    legacy_path()
    from hover39 import finding
    if len(ctx.inputs)!=1:
        raise ValueError('provide a single DPR trace')
    source,result = next(iter(ctx.inputs.items()))
    if result.status!='ok':
        return Result({},'unavailable','no_verified_trace')
    hit = finding(result.data)
    if not hit:
        return Result(dict(triggered=False))
    refs = tuple(source+'/'+p for p in hit['evidence'])
    issue = Finding(hit['item'],hit['severity'],hit['reason'],refs)
    return Result(dict(triggered=True,kind=hit['kind']),findings=(issue,))


def summary(ctx):
    return Result(dict(by_source={k:dict(status=v.status,reason=v.reason,
                                        findings=len(v.findings)) for k,v in ctx.inputs.items()},
                       images=len(ctx.frames)))


def registry(rubrics=None):
    r = Registry()
    r.add('snapshot','probe',snapshot)
    r.add('hover.dpr2','probe',hover,version='39')
    r.add('hover.dates','probe',rows,version='40')
    r.add('zoom.reset','probe',reset,version='38')
    r.add('controls.v40','probe',controls,version='40')
    r.add('exchange.action','probe',action_payload,validate=action_options)
    r.add('browser.action','probe',action,version='34',validate=action_options)
    r.add('judge.dpr2','judge',hover_judge,version='39')
    r.add('report.coverage','report',summary)
    if rubrics:
        def upstream(ctx, s):
            from components41 import external_controls
            data = dict(errors=[],period='unavailable',range='unavailable',adjustment='unavailable')
            external_controls(rubrics)(s.page,s.frame,s.plot,s.folder,data)
            if data['errors'] or not data.get('controls_observed'):
                return Result(data,'unavailable','no_comparable_controls')
            return Result(data)
        r.add('controls.rubrics','probe',upstream)
    return r


def fast_flow(config):
    nodes = [dict(id='hover',use='hover.dpr2',dpr=2)]
    if config['rows']:
        nodes.append(dict(id='rows',use='hover.dates',needs=['hover']))
    if config['controls']!='off':
        nodes.append(dict(id='controls',use='controls.'+config['controls'],needs=['hover']))
    if config['reset']:
        nodes.append(dict(id='reset',use='zoom.reset',needs=['hover'],dpr=2))
    nodes.append(dict(id='dpr_verdict',use='judge.dpr2',needs=['hover']))
    nodes.append(dict(id='coverage',use='report.coverage',needs=[n['id'] for n in nodes]))
    return dict(api=1,nodes=nodes)


def compatibility(report):
    """Original fast result keys remain readable. See flow.json for all source paths."""
    modules = report['modules']
    hover = modules['hover']['data']
    interaction = dict(rows='disabled',range='disabled',period='disabled',samples=[],steps={},errors=[])
    elapsed = 0
    for key in ('rows','controls'):
        if key not in modules:
            continue
        module = modules[key]
        interaction.update(module['data'])
        if module['status']=='skipped':
            interaction['skip'] = module['reason']
            for field in (('rows',) if key=='rows' else ('range','period')):
                interaction[field]='unavailable'
        elapsed += next(e['seconds'] for e in report['trace'] if e['node']==key)
    if not {'rows','controls'} & modules.keys():
        interaction['skip']='disabled'
    interaction['seconds']=round(elapsed,3)
    interaction['candidates']=[k for k in ('rows','period','range','adjustment')
                               if interaction.get(k)=='candidate']
    reset = modules.get('reset',dict(data=dict(status='disabled')))
    return dict(status='collected',hover=hover,interaction=interaction,
                reset=reset['data'] or dict(status=reset['reason']))
