"""Freeze the test cohort before grading. Keep human references out of both judges."""
import argparse
import json
import os
from pathlib import Path

from . import baselines
from framework.exchange import ITEMS
import pipeline

VERSION = 'cohort.v1'


def check_rule(policy, threshold):
    if policy not in ('A', 'B', 'C', 'D') or type(threshold) not in (int, float) or not 0 < threshold <= 1:
        raise ValueError('expected a reward policy and a threshold in (0, 1]')


def freeze(manifest, out, policy, threshold):
    check_rule(policy, threshold)
    config = pipeline.parse([str(manifest), '--engine', 'v40', '--plan', '--out', str(out)])
    rows = pipeline.load_manifest(config)
    hashes = {}
    seen = {}
    for key, row in rows.items():
        if not isinstance(row['answer'], str):
            raise ValueError('answer must be text')
        digest, content = baselines.fingerprints(row)
        if content in seen:
            raise ValueError(f'identical tasks under different IDs: {seen[content]}, {key}')
        seen[content] = key
        hashes[key] = digest
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    pipeline.write(out/'cohort.json', dict(format=VERSION, inputs=hashes, policy=policy,
                                            problem_below=threshold))
    with (out/'human.jsonl').open('x', encoding='utf-8') as stream:
        for key, digest in hashes.items():
            print(json.dumps(dict(id=key, input_sha256=digest, problem=None),
                             ensure_ascii=False), file=stream)


def references(path, hashes):
    result = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = row['id']
        if key in result or key not in hashes or row['input_sha256'] != hashes[key]:
            raise ValueError('duplicate, unknown or stale human reference')
        value = row['problem']
        if value is not None and type(value) is not bool:
            raise ValueError('human problem must be true, false or null')
        result[key] = value
    if result.keys() != hashes.keys():
        raise ValueError('missing human rows: retain null for pending annotations')
    return result


def metrics(rows, name):
    tp = fp = fn = tn = 0
    for row in rows:
        actual, predicted = row['problem'], row[name]
        if actual is None:
            continue
        if predicted:
            if actual:
                tp += 1
            else:
                fp += 1
        elif actual:
            fn += 1
        else:
            tn += 1

    def ratio(n, d):
        return dict(numerator=n, denominator=d, value=n/d if d else None)

    return dict(tp=tp, fp=fp, fn=fn, tn=tn, accuracy=ratio(tp+tn, tp+tn+fp+fn),
                precision=ratio(tp, tp+fp), recall=ratio(tp, tp+fn),
                f1=ratio(2*tp, 2*tp+fp+fn))


def evaluate(cohort, truth, paired):
    if cohort['format'] != VERSION or paired['mode'] != 'live':
        raise ValueError('requires a frozen cohort and two live runs')
    policy, threshold = cohort['policy'], cohort['problem_below']
    check_rule(policy, threshold)
    hashes = cohort['inputs']
    records = paired['rows']
    if (not hashes or len(records) != len(hashes) or truth.keys() != hashes.keys()
            or {r['id']: r['input_sha256'] for r in records} != hashes):
        raise ValueError('runs do not match frozen tasks')
    cases = []
    for record in records:
        key = record['id']
        v, r = record['v40'], record['renxi']
        labels = v['labels']
        if (v['status'] != 'scored' or not isinstance(labels, dict) or set(labels) != set(ITEMS)
                or any(type(x) is not int or x not in (0, 1) for x in labels.values())):
            raise ValueError('expected all eight V40 labels')
        if (r['status'] != 'scored' or r['policy'] != policy or type(r['reward']) not in (int, float)
                or not 0 <= r['reward'] <= 1 or not isinstance(r['unavailable'], list)
                or not all(isinstance(x, str) for x in r['unavailable'])):
            raise ValueError('incomplete Renxi result or different policy')
        cases.append(dict(id=key, problem=truth[key], v40=0 in labels.values(),
                          renxi=r['reward'] < threshold, reward=r['reward'],
                          failed_items=[k for k in ITEMS if labels[k] == 0],
                          unavailable=r['unavailable']))

    summary = dict(count=len(cases), annotated=sum(c['problem'] is not None for c in cases),
                   policy=policy, problem_below=threshold, seconds=paired['seconds'],
                   pending=[c['id'] for c in cases if c['problem'] is None],
                   disagreements=[c['id'] for c in cases if c['v40'] != c['renxi']],
                   unavailable=[c['id'] for c in cases if c['unavailable']])
    for name in baselines.NAMES:
        summary[name] = dict(metrics=metrics(cases, name),
                             false_positives=[c['id'] for c in cases if c['problem'] is False and c[name]],
                             false_negatives=[c['id'] for c in cases if c['problem'] is True and not c[name]])
    return summary, cases


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd', required=True)
    lock = commands.add_parser('freeze')
    lock.add_argument('manifest', type=Path)
    lock.add_argument('--policy', choices=list('ABCD'), default='B')
    lock.add_argument('--problem-below', type=float, required=True)
    score = commands.add_parser('score')
    score.add_argument('cohort', type=Path)
    score.add_argument('v40', type=Path)
    score.add_argument('renxi', type=Path)
    for cmd in (lock, score):
        cmd.add_argument('--out', required=True, type=Path)
    args = parser.parse_args(argv)
    if args.cmd == 'freeze':
        freeze(args.manifest, args.out, args.policy, args.problem_below)
        print(args.out/'human.jsonl')
        return
    cohort = pipeline.read(args.cohort/'cohort.json')
    truth = references(args.cohort/'human.jsonl', cohort['inputs'])
    summary, cases = evaluate(cohort, truth, baselines.join(args.v40, args.renxi))
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    pipeline.write(args.out/'metrics.json', summary)
    pipeline.write(args.out/'cases.json', cases)
    print(args.out/'metrics.json')


if __name__ == '__main__':
    os.umask(0o077)
    main()
