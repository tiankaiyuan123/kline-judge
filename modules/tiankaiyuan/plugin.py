"""Real screenshots and tools with synthetic conclusions for interoperability testing."""
from framework import Request, Result
from framework.exchange import ROLES, make_report

API_VERSION = 1


def evidence(ctx, session):
    session.plot.evaluate('el=>el.scrollIntoView({block:"center"})')
    key=session.screenshot("initial")
    return Result(dict(frames=[key],observations=[]))


def judge(ctx):
    if any(v.status!="ok" for v in ctx.inputs.values()):
        return Result({},"unavailable","no initial evidence")
    checks=[]
    for rule in ctx.inputs["rules"].data["rules"]:
        if rule["role"]==ctx.node:
            checks.append(dict(rule_id=rule["id"],outcome="unknown" if ctx.node=="interaction" else "pass",
                               frames=ctx.inputs["evidence"].data["frames"],reason="联调模拟初判"))
    return Result(dict(checks=checks))


def agent(ctx):
    if ctx.inputs["interaction"].status!="ok":
        return Result({},"unavailable","no interaction checks")
    pending=[x for x in ctx.inputs["interaction"].data["checks"] if x["outcome"]=="unknown"]
    if not pending:
        return Result(dict(observations=[]))
    if "zoom" not in ctx.inputs:
        return Request("zoom","联调样例申请缩放前后截图")
    if ctx.inputs["zoom"].status!="ok":
        return Result({},"unavailable","target not hit")
    frames=ctx.inputs["zoom"].data["frames"]
    return Result(dict(observations=[dict(rule_id=x["rule_id"],text="已采集缩放图",frames=frames)
                                     for x in pending]))


def review(ctx):
    if any(ctx.inputs[k].status!="ok" for k in ("rules",*ROLES)):
        return Result({},"unavailable","missing initial decision")
    supplemental={v["rule_id"]:v["frames"] for v in ctx.inputs["agent"].data.get("observations",[])}
    decisions=[]
    for role in ROLES:
        for check in ctx.inputs[role].data["checks"]:
            row=dict(check,root=None,severity=None,level=None)
            if check["rule_id"] in supplemental:
                # Simulated negative result exercises both severities without inferring one from the other.
                row.update(outcome="fail",reason="模拟异常，仅测试跨模块数据传递",
                           frames=supplemental[check["rule_id"]],root="demo-root",level="S1",severity="severe")
            decisions.append(row)
    return Result(dict(decisions=decisions))


def report(ctx):
    if ctx.inputs["review"].status!="ok" or ctx.inputs["rules"].status!="ok":
        return Result({},"unavailable","missing decisions")
    return Result(make_report(ctx))


def register(registry):
    registry.add("fixture.capture","probe",evidence)
    registry.add("fixture.judge","judge",judge)
    registry.add("fixture.agent","agent",agent)
    registry.add("fixture.review","review",review)
    registry.add("fixture.report","report",report)
