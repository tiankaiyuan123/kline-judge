"""Two independent baselines. Use join to combine runs from different machines."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pipeline as p

NAMES = ('v40', 'renxi')


def fingerprints(row):
    """Portable across checkout paths. Include every delivered file, even assets."""
    files = []
    root = Path(row['workspace'])
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('workspace contains symlink')
        if path.is_file():
            with path.open('rb') as stream:
                digest = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
            files.append((path.relative_to(root).as_posix(), digest.hexdigest()))
    payload = [row[k] for k in ('id', 'query', 'answer', 'html')] + [files]
    def digest_of(parts):
        return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()

    return digest_of(payload), digest_of(payload[1:])


def fingerprint(row):
    return fingerprints(row)[0]


def inputs(a):
    rows = p.load_manifest(a)
    if any(not isinstance(row['answer'], str) for row in rows.values()):
        raise ValueError('invalid answer')
    return {key: fingerprint(row) for key, row in rows.items()}


def load_preset(path):
    """Only algorithm settings belong in a preset. Runtime permissions stay on the CLI."""
    data = p.read(path)
    if (not isinstance(data, dict) or type(data.get('api')) is not int
            or data['api'] != 1 or data.get('baseline') not in NAMES):
        raise ValueError('expected API 1 baseline preset')
    if data['baseline'] == 'v40':
        switches = ('rows', 'reset', 'rank')
        valid = (set(data) == {'api', 'baseline', 'controls', *switches}
                 and all(type(data[k]) is bool for k in switches)
                 and data['controls'] in ('off', 'v40'))
    else:
        valid = (set(data) == {'api', 'baseline', 'policy', 'judge'}
                 and data['policy'] in ('A', 'B', 'C', 'D') and data['judge'] in ('neon', 'flash'))
    if not valid:
        raise ValueError('invalid settings or unknown field in baseline preset')
    return data


def options(a, name, planning=False):
    args = [str(a.manifest), '--out', str(a.out/name)]
    if planning:
        args.append('--plan')
    if name == 'v40':
        args += ['--engine', 'v40']
        if a.config:
            for key in ('rows', 'reset', 'rank'):
                if key != 'rank' or a.live:
                    args.append(('--' if a.config[key] else '--no-') + key)
            args += ['--controls', a.config['controls']]
        if a.live:
            args.append('--live-v40')
    else:
        args += ['--engine', 'off', '--reward', 'live' if a.live else 'ledger',
                 '--rubrics', str(a.rubrics), '--policy', a.policy]
        if a.live:
            args += ['--judge', a.judge]
    if a.allow_network:
        args.append('--allow-network')
    return args


def prepare(a, name):
    args = options(a, name, a.plan)
    config = p.parse(args)
    # Ledger replay also binds to a task workspace for cross-machine comparison.
    if name == 'renxi' and not a.live:
        config.engine = 'fast'
    hashes = inputs(config)
    if name == 'renxi' and not a.live:
        for key, item in p.load_manifest(config).items():
            ledger = p.read(Path(item['ledger']))
            if ledger.get('id') != key or not ledger.get('ledger'):
                raise ValueError('baseline replay needs a non-empty ledger with matching id')
    return args, config, hashes


def bundle(name, mode, hashes, records, seconds):
    field = 'judge' if name == 'v40' else 'rl'
    if len(records) != len(hashes) or {r['id'] for r in records} != hashes.keys():
        raise ValueError('result IDs differ from inputs')
    data = {r['id']: r[field] for r in records}
    if name == 'v40':
        for next_id, record in data.items():
            if record.get('id') != next_id:
                raise ValueError('V40 task ID mismatch')
            if mode == 'live' and not record.get('labels'):
                raise ValueError('missing V40 labels')
            if record['status'] != ('scored' if mode == 'live' else 'collected'):
                raise ValueError('unexpected V40 status')
    else:
        policy = next(iter(data.values()))['policy']
        if policy not in ('A','B','C','D') or any(k != r['id'] for k,r in data.items()):
            raise ValueError('unexpected Renxi record')
        p.normalize(hashes, list(data.values()), policy)
    return dict(format='baselines.v1', name=name, mode=mode, seconds=seconds,
                inputs=hashes, results=data)


def join(left, right):
    sides = {}
    for name, path in zip(NAMES, (left, right)):
        doc = p.read(path)
        if doc['format'] != 'baselines.v1' or doc['name'] != name:
            raise ValueError('wrong baseline file')
        field = 'judge' if name == 'v40' else 'rl'
        records = [{'id': key, field: value} for key, value in doc['results'].items()]
        if not records or doc['mode'] not in ('live', 'offline'):
            raise ValueError('empty or invalid run')
        sides[name] = bundle(name, doc['mode'], doc['inputs'], records, doc['seconds'])
    v, r = sides.values()
    if v['mode'] != r['mode'] or v['inputs'] != r['inputs']:
        raise ValueError('different run modes, IDs or task contents')
    rows = []
    for key, digest in v['inputs'].items():
        judge, rl = v['results'][key], r['results'][key]
        rows.append(dict(id=key, input_sha256=digest,
                         v40=dict(status=judge['status'], labels=judge.get('labels'),
                                  hover39=judge.get('hover39'),
                                  issues=judge.get('issues'), severities=judge.get('severities')),
                         renxi=dict(status='scored' if r['mode']=='live' else 'replayed',
                                    **{k:rl.get(k) for k in ('policy','reward','counts',
                                                              'gate_failed','unavailable')})))
    return dict(mode=v['mode'], count=len(rows),
                seconds={name:doc['seconds'] for name,doc in sides.items()}, rows=rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)
    run = sub.add_parser('run')
    run.add_argument('manifest', type=Path)
    run.add_argument('--cohort', type=Path, help='directory created by benchmark.py freeze')
    selection = run.add_mutually_exclusive_group()
    selection.add_argument('--only', choices=NAMES)
    selection.add_argument('--config', type=Path, help='single-team JSON preset')
    run.add_argument('--rubrics', type=Path)
    run.add_argument('--policy', choices=list('ABCD'), default=None)
    run.add_argument('--judge', choices=['neon','flash'], default=None)
    run.add_argument('--live', action='store_true')
    run.add_argument('--allow-network', action='store_true')
    run.add_argument('--plan', action='store_true')
    combine = sub.add_parser('join')
    combine.add_argument('v40', type=Path)
    combine.add_argument('renxi', type=Path)
    for cmd in (run, combine):
        cmd.add_argument('--out', type=Path, required=True)
    a = parser.parse_args(argv)
    output = a.out/'comparison.json'
    if a.cmd == 'join':
        result = join(a.v40, a.renxi)
        a.out.mkdir(parents=True, exist_ok=False, mode=0o700)
        p.write(output, result)
        print(output)
        return
    if a.config:
        a.config = load_preset(a.config)
        a.only = a.config['baseline']
        if a.only == 'v40' and (a.policy or a.judge):
            parser.error('policy and judge are Renxi settings')
    a.policy = a.policy or (a.config or {}).get('policy', 'B')
    a.judge = a.judge or (a.config or {}).get('judge', 'neon')
    names = [a.only] if a.only else NAMES
    if 'renxi' in names and not a.rubrics:
        parser.error('--rubrics is required for renxi')
    prepared = {name:prepare(a,name) for name in names}
    if a.cohort:
        cohort = p.read(a.cohort/'cohort.json')
        if (cohort['format'] != 'cohort.v1'
                or any(hashes != cohort['inputs'] for _, _, hashes in prepared.values())
                or ('renxi' in names and cohort['policy'] != a.policy)):
            parser.error('inputs or policy differ from the frozen cohort')
    if a.plan:
        if 'renxi' in names and a.live and sys.platform != 'darwin':
            print('Renxi live requires macOS Seatbelt. Use separate runs and join.', file=sys.stderr)
        for name in names:
            subprocess.run([sys.executable, str(p.ROOT/'pipeline.py'),
                            *prepared[name][0]], check=True)
        return
    a.out.mkdir(parents=True, exist_ok=False, mode=0o700)
    for name, (args, config, hashes) in prepared.items():
        if inputs(config) != hashes:
            raise ValueError('inputs changed before run')
        start = time.monotonic()
        subprocess.run([sys.executable, str(p.ROOT/'pipeline.py'), *args], check=True)
        seconds = round(time.monotonic()-start, 3)
        if inputs(config) != hashes:
            raise ValueError('inputs changed during run')
        records = p.read(a.out/name/'results.json')
        doc = bundle(name, 'live' if a.live else 'offline', hashes, records, seconds)
        p.write(a.out/(name+'.json'), doc)
    if not a.only:
        p.write(output, join(a.out/'v40.json', a.out/'renxi.json'))
        print(output)


if __name__ == '__main__':
    os.umask(0o077)
    main()
