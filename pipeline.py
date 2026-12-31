"""One rollout manifest, independent browser evidence, labels and RL rewards."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

from framework.batch import ROOT, normalize, read, write
from modules.renxi.adapter import live_rewards, offline_rewards
from modules.tiankaiyuan.adapter import full


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest', type=Path, help='UTF-8 rollout JSONL')
    p.add_argument('--out', type=Path, help='fresh directory outside every workspace')
    p.add_argument('--engine', choices=['fast','v40','off'], default='fast')
    p.add_argument('--rows', action=argparse.BooleanOptionalAction, default=None)
    p.add_argument('--reset', action=argparse.BooleanOptionalAction, default=None)
    p.add_argument('--rank', action=argparse.BooleanOptionalAction, default=None)
    p.add_argument('--controls', choices=['v40','rubrics','off'])
    p.add_argument('--reward', choices=['off','ledger','live'], default='off')
    p.add_argument('--policy', choices=list('ABCD'))
    p.add_argument('--judge', choices=['flash','neon'], help='upstream RL model only')
    p.add_argument('--rubrics', type=Path, help='trusted kline-rl-rubrics checkout')
    p.add_argument('--live-v40', action='store_true', help='paid V40 model grading')
    p.add_argument('--allow-network', action='store_true', help='authorize selected live engines')
    p.add_argument('--plan', action='store_true', help='validate inputs and print stages only')
    p.add_argument('--flow',type=Path,help='JSON module graph in place of the default fast graph')
    p.add_argument('--plugin',action='append',default=[],help='trusted importable Python module')
    a = p.parse_args(argv)
    if a.plugin and not a.flow:
        p.error('--plugin requires --flow')
    if a.flow and (a.engine!='fast' or any(v is not None for v in (a.rows,a.reset,a.controls))):
        p.error('--flow replaces the fast graph. Configure its probes in the flow file.')
    if not a.plan and not a.out:
        p.error('--out required')
    if a.engine=='off':
        if a.reward=='off':
            p.error('no active component')
        if any(x is not None for x in (a.rows,a.reset,a.controls)):
            p.error('browser switches require --engine fast or v40')
    if a.live_v40 and a.engine!='v40':
        p.error('--live-v40 requires --engine v40')
    if a.rank is not None and not a.live_v40:
        p.error('ranking applies only to --live-v40')
    if a.judge and a.reward!='live':
        p.error('--judge applies only to --reward live')
    if a.policy and a.reward=='off':
        p.error('--policy requires reward')
    if not a.plan and (a.live_v40 or a.reward=='live') and not a.allow_network:
        p.error('live engines require explicit --allow-network')
    if not a.plan and a.reward=='live' and sys.platform!='darwin':
        p.error('upstream live RL requires macOS Seatbelt')
    if a.controls=='rubrics' or a.reward!='off':
        if not a.rubrics:
            p.error('supply --rubrics PATH or keep external components off')
        a.rubrics = a.rubrics.resolve(strict=True)
        files = []
        if a.controls=='rubrics':
            files.append('experiments/qc/impact_controls.py')
        if a.reward!='off':
            files.append('kline/scoring/formal_reward.py')
        if a.reward=='live':
            files.append('evaluate')
        for name in files:
            if not (a.rubrics/name).is_file():
                p.error('missing upstream component '+name)
    a.policy = a.policy or 'B'
    a.judge = a.judge or 'neon'
    return a


def switches(a):
    return dict(rows=a.rows is not False, reset=a.reset if a.reset is not None else a.engine=='v40',
                controls=a.controls or 'v40', rank=a.live_v40 and a.rank is not False,
                rubrics=str(a.rubrics) if a.controls=='rubrics' else None)


def load_manifest(a):
    base = a.manifest.resolve().parent
    rows = {}
    for line in a.manifest.read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        key = entry['id']
        if not isinstance(key,str) or not key.strip() or key in rows:
            raise ValueError('invalid or duplicate id')
        item = {'id':key}
        if a.engine!='off' or a.reward=='live':
            ws = (base/entry['workspace']).resolve(strict=True)
            html = Path(entry['html'])
            if not ws.is_dir() or html.is_absolute() or '..' in html.parts:
                raise ValueError('expected workspace and relative HTML')
            if any(x.is_symlink() for x in ws.rglob('*')):
                raise ValueError('workspace contains symlinks')
            doc = (ws/html).resolve(strict=True)
            if not doc.is_relative_to(ws) or not doc.is_file() or doc.suffix.lower()!='.html':
                raise ValueError('invalid HTML')
            if a.engine=='v40' and [x for x in ws.rglob('*') if x.is_file() and x.suffix.lower()=='.html']!=[doc]:
                raise ValueError('V40 expects one HTML per workspace')
            if a.manifest.resolve().is_relative_to(ws) or (a.out and a.out.resolve().is_relative_to(ws)):
                raise ValueError('manifest and output must be outside workspace')
            if not isinstance(entry['query'],str) or not entry['query'].strip():
                raise ValueError('empty query')
            if a.reward=='live' and not isinstance(entry.get('answer'),str):
                raise ValueError('live RL requires explicit answer')
            item.update(query=entry['query'],answer=entry.get('answer',''),
                        workspace=str(ws),html=str(html))
        if a.reward=='ledger':
            item['ledger'] = str((base/entry['ledger']).resolve(strict=True))
        rows[key] = item
    if not rows:
        raise ValueError('empty batch')
    return rows


def stages(a, config):
    order = ['validate']
    if a.reward=='ledger':
        order.append('rubrics.reprice.'+a.policy)
    if a.engine!='off':
        if a.engine=='v40':
            order.append('v40.evidence')
        order.append('hover.dpr2')
        if config['rows']:
            order.append('hover.dates')
        if config['controls']!='off':
            order.append('controls.'+config['controls'])
        if config['reset']:
            order.append('zoom.reset')
        if a.live_v40:
            order.extend(['v40.specialists','review.ranked' if config['rank'] else 'review.standard',
                          'v40.labels'])
    if a.reward=='live':
        order.append('rubrics.evaluate.'+a.policy)
    return order+['join.id']


def run(a):
    rows = load_manifest(a)
    nodes = []
    config = switches(a) if a.engine!='off' else {}
    plan = dict(count=len(rows),stages=stages(a,config),engine=a.engine,
                components={k:v for k,v in config.items() if k!='rubrics'},live_v40=a.live_v40,
                reward=a.reward,policy=a.policy if a.reward!='off' else None,
                judge=a.judge if a.reward=='live' else None)
    if a.reward!='off' or config.get('controls')=='rubrics':
        providers = ['experiments/qc/impact_controls.py'] if config.get('controls')=='rubrics' else []
        if a.reward!='off':
            providers.extend(['kline/scoring/formal_reward.py','kline/scoring/reward_schemes.py'])
        if a.reward=='live':
            providers.append('kline/__main__.py')
        plan['rubrics_sha256'] = {f:hashlib.sha256((a.rubrics/f).read_bytes()).hexdigest()
                                  for f in providers}
    if a.engine=='fast':
        from framework import compile_flow
        from modules.shared.builtins import fast_flow, registry
        providers = registry(a.rubrics.resolve() if a.rubrics else None)
        for plugin in a.plugin:
            providers.load(plugin)
        graph = read(a.flow) if a.flow else fast_flow(config)
        nodes = compile_flow(providers,graph,allow_network=a.allow_network or a.plan)
        plan['profile'] = graph.get('profile')
        plan['nodes'] = [node.describe() for node in nodes]
        plan['plugins'] = a.plugin
        plan['stages'] = (['validate']+(['rubrics.reprice.'+a.policy] if a.reward=='ledger' else [])
                          +[n.id for n in nodes if not n.lazy]
                          +(['rubrics.evaluate.'+a.policy] if a.reward=='live' else [])+['join.id'])
        if a.flow:
            plan['components'] = config = {}
            if any(n.use=='controls.rubrics' for n in nodes):
                key = 'experiments/qc/impact_controls.py'
                plan.setdefault('rubrics_sha256',{})[key] = hashlib.sha256((a.rubrics/key).read_bytes()).hexdigest()
    if a.plan:
        print(json.dumps(plan,ensure_ascii=False,indent=2))
        return
    out = a.out.resolve()
    out.mkdir(parents=True,exist_ok=False,mode=0o700)
    write(out/'plan.json',plan)
    write(out/'switches.json',config)
    evidence, rewards = {}, {}
    if a.reward=='ledger':
        rewards = offline_rewards(a,rows,out)
    if a.engine=='fast':
        from framework import Runner,Task
        from modules.shared.builtins import compatibility
        runner = Runner(nodes)
        for i,item in enumerate(rows.values()):
            folder = out/f'case-{i}'
            task = Task(item['id'],item['query'],item['answer'],Path(item['workspace']),item['html'])
            report = runner.run(task,folder)
            data = dict(status='collected') if a.flow else compatibility(report)
            data.update(flow='flow.json',browser=report['browser'],
                        findings={k:r['findings'] for k,r in report['modules'].items() if r['findings']})
            if report['profile']:
                final = report['modules']['report']
                data['exchange'] = final['data'] if final['status']=='ok' else None
                data['exchange_status'] = final['status']
            write(folder/'evidence.json',data)
            evidence[item['id']] = dict(data,artifacts=folder.name)
    elif a.engine=='v40':
        evidence = full(a,rows,out,config)
    if a.reward=='live':
        rewards = live_rewards(a,rows,out)
    records = [dict(id=key,judge=evidence.get(key),rl=rewards.get(key)) for key in rows]
    write(out/'results.tmp',records)
    (out/'results.tmp').rename(out/'results.json')
    print(out/'results.json')


if __name__=='__main__':
    os.umask(0o077)
    run(parse())
