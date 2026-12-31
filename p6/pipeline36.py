"""On-demand agent with independent mandatory hover and final automatic reviews."""
from pathlib import Path
import time
from common import read, digest
from kline26 import packet, save_once, G
from results16 import assemble, keys, groups, hierarchy
from evidence23 import apply as ink
from post24 import apply as panel
from evidence25 import apply as extra
from post27 import adjust as adjust27
from post28 import adjust as adjust28
from gate29 import HoverClient, confirm_hover, apply_hover
from verify30 import screen
from policy30 import evaluate
from experts16 import expert
from agent16 import plan
from experts16 import validate
from common36 import carry
from agent34 import prepare_step, step
from guard34 import Readability
from gate36 import route, ROLES
from kline28 import initial_result


def primary(run, row):
    """Apply the same browser checks even when there is no follow-up model receipt."""
    a, browser, scroll, volume, _ = row
    if browser['id'] != a:
        raise ValueError('browser identity mismatch')
    root = G / run
    if any((root / f'follow-{role}-{a}.json').exists() for role in ROLES):
        raise ValueError('expected fresh run before routing')
    requests = {role+'-'+a: packet(root,role+'-'+a) for role in ROLES}
    v = assemble(run, a, follow=False)
    ink(a,v)
    v = extra(panel(v),browser['measurements25'])
    if list(v['items']) != list(keys) or len(keys) != 8:
        raise ValueError('incomplete primary grades')
    for item in v['items'].values():
        t = item['expert']
        frames = requests[Path(t['source']).stem]['images']
        if t['frame'] not in {f['name'] for f in frames} or item['label'] != int(not item['findings']):
            raise ValueError('unverified grade')
    if a.startswith('local-'):
        task = 'spec-'+digest(a.encode())[:12]
        requests[task] = packet(root,task)
        reqs = read(root/(task+'.json'))['value']['requirements']
        if len(reqs)!=1 or reqs[0]['index']!=0 or any(reqs[0][k]!=x for k,x in v['requirements'].items()):
            raise ValueError('wrong requirement packet')
    v['checks']['dateTrace'] = browser['dateTrace']
    v['evidence26'] = dict(actualJudgeInputs=requests,localImages=browser['additionalImages'],
                           reviewSignals=browser['reviewSignals'],dateTraceAffectsScore=False)
    v = adjust28(adjust27(v,scroll),volume)
    if any(v['groups'][g]!=min(v['items'][k]['label'] for k in hierarchy[g]) for g in groups):
        raise ValueError('inconsistent primary scores')
    return v


def supplement(c, pool, slots, run, a, steps):
    """Keep the two-specialist ceiling. Only the first may request a new action."""
    if not 1 <= len(steps) <= 2:
        raise ValueError('unexpected supplemental plan')
    pending = []
    def secondary(role,prompt,imgs,audit):
        save_once(G/run/('actions-'+role+'-'+a+'.json'),audit)
        names=set(dict(imgs))
        return c.call(run,'follow-'+role+'-'+a,prompt,imgs,lambda v:validate(v,role,names))
    for i,(role,action) in enumerate(steps):
        with slots:
            inputs = carry(run,a,role,*prepare_step(run,a,role,action))
        if i==0:
            pending.append(pool.submit(step,c,slots,run,a,role,*inputs))
        else:
            pending.append(pool.submit(secondary,role,*inputs))
    for job in pending:
        job.result()


def judge(client,pool,slots,run,row,ts):
    a,browser,scroll,volume,tip = row
    client = Readability(client)
    c = HoverClient(client,a,tip)
    if 'common36' in browser:
        from common36 import Enriched
        c = Enriched(c,a,browser['common36'])
    if 'probe40' in browser:
        from risk40 import hint
        c.manifest['hint40'] = hint(browser['probe40'])
    ts['start_models'] = time.time()
    jobs = {role:pool.submit(expert,c,run,a,role) for role in ROLES}
    jobs['interaction'].result()
    hv = pool.submit(confirm_hover,client,run,a,tip)
    for job in jobs.values():
        job.result()
    ts['primary_done'] = time.time()
    raw = primary(run,row)
    values = {r:read(G/run/(r+'-'+a+'.json'))['value'] for r in ROLES}
    decision = route(values,[k for k in keys if not raw['items'][k]['label']])
    save_once(G/run/('route-'+a+'.json'),decision)
    ts['agent_triggered'] = decision['trigger']
    ts['route_done'] = time.time()
    if decision['trigger']:
        with slots:
            steps = plan(run,a)
        supplement(c,pool,slots,run,a,steps)
        raw = initial_result(run,a,browser,scroll,volume,adjust28)
    ts['supplement_done'] = time.time()
    raw['checks']['agent36'] = decision
    if 'common36' in browser:
        raw['checks']['common36'] = browser['common36']
    ts['review_start'] = time.time()
    if 'reset38' in browser:
        from severity38 import screen as screen38
        reviewed = screen38(client,run,raw,tip,ranked=browser.get('rank41',True)) if 'probe40' in browser else screen38(client,run,raw,tip)
        result = evaluate(apply_hover(reviewed,hv.result()))
    else:
        result = evaluate(apply_hover(screen(client,run,raw),hv.result()))
    ts['done'] = time.time()
    return result
