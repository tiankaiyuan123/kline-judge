"""V36 on-demand supplemental evidence. Inputs stop at the primary assessment."""
import re

ROLES = ('interaction', 'visual', 'finance')
GAP = re.compile(
    r'未命中|未触发|未覆盖|无法确认|无法判断|无法验证|证据不足|未能确认|未能验证|不确定|缺少.{0,6}(?:帧|证据|截图)'
)

def route(primary, failures):
    """The fraction is measured afterwards. No labels, batch quota or stochastic bypass."""
    if set(primary) != set(ROLES):
        raise ValueError('missing specialist')
    items = [item for role in ROLES for item in primary[role]['items']]
    if sorted(x['id'] for x in items) != list(range(8)) or any(x['label'] not in (0, 1) for x in items):
        raise ValueError('invalid primary assessment')
    requests = {r: primary[r]['action'] for r in ROLES
                if primary[r].get('action') not in (None, 'none')}
    gaps = []
    for role in requests:
        value = primary[role]
        evidence = ' '.join(t['reason'] for t in value['items'] if t['label'])
        if GAP.search(str(value.get('question','')) + ' ' + evidence):
            gaps.append(role)
    reasons = []
    # A single failing item already has its own independent automatic review.
    if len(failures) <= 1 and requests:
        if gaps:
            reasons.append('incomplete_evidence')
        if not failures:
            if any(not x['label'] for x in items):
                reasons.append('primary_browser_disagreement')
            if len(requests) >= 2:
                reasons.append('multiple_specialists_need_evidence')
    return dict(version='36', trigger=bool(reasons), reasons=reasons,
                requests=requests, unresolved=gaps, initialFailures=list(failures))
