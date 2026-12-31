"""Renxi team plugin. The fixture namespace is reserved for offline contract tests."""
from framework import Result
from framework.exchange import checked_counts, index

API_VERSION = 1


def rules(ctx):
    # Fixture IDs remain stable across reviewers. A real plugin freezes generated rules.
    return Result(dict(revision="fixture-1",rules=[
        dict(id="V1",role="visual",item="axis_text_overlap",gate=False,requirement="刻度可读"),
        dict(id="I1",role="interaction",item="interaction",gate=False,requirement="缩放有响应"),
        dict(id="F1",role="finance",item=None,gate=False,requirement="收益区间符合题意"),
    ]))


def reward(ctx):
    if any(r.status!="ok" for r in ctx.inputs.values()):
        return Result({},"unavailable","missing input")
    rules_by_id=index(ctx.inputs["rules"].data["rules"],"id")
    decisions=index(ctx.inputs["review"].data["decisions"],"rule_id")
    try:
        gate,counts=checked_counts(rules_by_id,decisions)
    except ValueError:
        return Result({},"unavailable","unresolved RL observations")
    # The fixture only exercises policy B. A production adapter can call native reprice.
    loss = 20*counts["S0"] + 10*counts["S1"] + counts["S2"]
    return Result(dict(policy="B",reward=0 if gate else max(0,100-loss)/100,
                       gate_failed=gate,counts=counts))


def register(registry):
    registry.add("fixture.atoms","rules",rules)
    registry.add("fixture.score","reward",reward)
