"""Postprocess one or two V28 outputs without access to reference annotations."""
from copy import deepcopy
import json

from binary28 import INSTRUCTION, evidence
from common import digest
from finalize_binary import decide
from kline26 import G, packet
from results16 import groups, hierarchy, keys


def needs_check(record):
    labels = [record['items'][k]['label'] for k in keys]
    if len(labels) != 8 or any(type(v) not in (bool, int) or v not in (0, 1) for v in labels):
        raise ValueError('incomplete V28 verdict')
    return labels.count(0) in (1, 2)


def check_packet(records):
    rows, images = [], []
    if len(records) not in (1, 2) or len({r['id'] for r in records}) != len(records):
        raise ValueError('expected one or two distinct cases')
    for i, record in enumerate(records, 1):
        if not needs_check(record):
            raise ValueError('unexpected review')
        checks, frames = evidence(record['id'], record)
        names = [f'Q{i}-P{j}' for j in range(1, len(frames)+1)]
        rows.append(dict(case=i, images=names, **checks))
        images.extend(zip(names, frames))
    prompt = INSTRUCTION + json.dumps(rows, ensure_ascii=False)
    return rows, images, prompt


def validate(rows, reply):
    cases = reply.get('cases')
    if not isinstance(cases, list) or len(cases) != len(rows):
        raise ValueError('wrong number of reviews')
    for row, case in zip(rows, cases, strict=True):
        if case.get('case') != row['case'] or type(case.get('keep')) is not int or case['keep'] not in (0, 1):
            raise ValueError('bad review identity or verdict')
        if type(case.get('image')) is not int or not 1 <= case['image'] <= len(row['images']):
            raise ValueError('invalid evidence index')
        defects = case.get('confirmed')
        allowed = {r['item'] for r in row['checks']}
        if not isinstance(defects, list) or not set(defects) <= allowed or bool(case['keep']) == bool(defects):
            raise ValueError('review contradicts the verdict or introduces another item')
        text = case.get('reason')
        if not isinstance(text, str) or len(text.strip()) < 8 or '待复核' in text:
            raise ValueError('missing final reason')


def finalize(record, review=None):
    decision = decide(record['items'], review)
    result = deepcopy(record)
    for key, item in result['items'].items():
        label = decision['scores'][key]
        if label != item['label']:
            item['dismissed'] = item['findings']
            item['findings'] = []
        item.update(label=label, review=False)
    result['groups'] = {g: min(decision['scores'][k] for k in hierarchy[g]) for g in groups}
    result.update(review=[], initialFailures=decision['initial'], automaticReview=review,
                  keep=decision['keep'], decision='要' if decision['keep'] else '不要')
    return result


def screen(client, run, records):
    """Original V28 records remain immutable. The final decision never uses human labels."""
    targets = [r for r in records if needs_check(r)]
    reviews = {}
    for start in range(0, len(targets), 2):
        batch = targets[start:start+2]
        rows, images, prompt = check_packet(batch)
        task = 'verify-' + digest('|'.join(r['id'] for r in batch).encode())[:24]
        reply = client.call(run, task, prompt, images, lambda value: validate(rows, value))
        validate(rows, reply)
        meta = packet(G/run, task)
        for record, row, case in zip(batch, rows, reply['cases'], strict=True):
            name = row['images'][case['image']-1]
            frame = next(f for f in meta['images'] if f['name'] == name)
            reviews[record['id']] = dict(case, path=frame['path'], signature=meta['request'],
                                          receipt=meta['response'])
    return [finalize(r, reviews.get(r['id'])) for r in records]

