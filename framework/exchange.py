"""kline.v1: checked data ports between independently developed plugins."""
from __future__ import annotations

import json
import re

PROFILE = "kline.v1"
ROLES = ("visual", "interaction", "finance")
ITEMS = ("candle_text_overlap", "axis_text_overlap", "element_overlay", "edge_clipping",
         "interaction", "candle_render", "content_axis", "usability")
# kind and exact direct dependencies. Only the optional reward changes this graph.
PORTS = {
    "rules": ("rules", ()),
    "evidence": ("probe", ()),
    **{role: ("judge", ("rules", "evidence")) for role in ROLES},
    "agent": ("agent", ("rules", "evidence", *ROLES)),
    "review": ("review", ("rules", "evidence", *ROLES, "agent")),
    "reward": ("reward", ("rules", "review")),
    "report": ("report", ("rules", "review")),
}


def check_graph(nodes):
    expected = set(PORTS) - {"reward"}
    if not expected <= nodes.keys():
        raise ValueError(f"missing exchange ports: {sorted(expected - nodes.keys())}")
    for name, node in nodes.items():
        if name not in PORTS:
            if not node.lazy or node.needs:
                raise ValueError("extra nodes must be independent lazy probes")
            continue
        kind, inputs = PORTS[name]
        if name == "report" and "reward" in nodes:
            inputs += ("reward",)
        if node.lazy or not node.required or node.spec.kind != kind or set(inputs) != set(node.needs):
            raise ValueError(f"{name}: expected required {kind}, needs {list(inputs)}")


# A single field definition supplies Python validation and the portable JSON Schema.
def obj(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def seq(item, minimum=0):
    return dict(type="array", items=item, minItems=minimum)


def choice(*values):
    return {"enum": list(values)}


TEXT = dict(type="string", pattern=r"\S")
BOOL = dict(type="boolean")
SCORE = dict(type="number", minimum=0, maximum=1)
LEVEL = choice(None, "S0", "S1", "S2")
GRADE = choice(None, "mild", "severe")
REFS = seq(TEXT)
RULE = obj(id=TEXT, role=choice(*ROLES), item=choice(None, *ITEMS), requirement=TEXT, gate=BOOL)
CHECK = obj(rule_id=TEXT, outcome=choice("pass", "fail", "unknown"), reason=TEXT, frames=REFS)
DECISION = obj(**CHECK["properties"], root={"type":["string","null"],"pattern":r"\S"}, severity=GRADE, level=LEVEL)
LABELS = obj(**{name:choice(0, 1, None) for name in ITEMS})
DATA = {
    "rules": obj(revision=TEXT, rules=seq(RULE,1)),
    "evidence": obj(frames=seq(TEXT,1), observations=seq(obj(key=TEXT, text=TEXT, frames=REFS))),
    **{role: obj(checks=seq(CHECK)) for role in ROLES},
    "agent": obj(observations=seq(obj(rule_id=TEXT, text=TEXT, frames=REFS))),
    "review": obj(decisions=seq(DECISION,1)),
    "reward": obj(policy=choice("A","B","C","D"), reward=SCORE, gate_failed=BOOL,
                  counts=obj(**{s:dict(type="integer",minimum=0) for s in ("S0","S1","S2")})),
}
DATA["report"] = obj(id=TEXT, labels=LABELS, unresolved=REFS,
                     rl={"anyOf":[{"type":"null"},DATA["reward"]]})
BOUNDARIES = {
    "tool": obj(action=TEXT, frames=seq(TEXT,1), observations=seq(obj(key=TEXT,text=TEXT,frames=REFS))),
    "result": obj(status=choice("ok","unavailable","skipped","error"), reason={"type":"string"},
                  data={"type":"object"},findings={"type":"array","maxItems":0}),
    "task": obj(id=TEXT, query=TEXT, answer={"type":"string"}, workspace=TEXT, html=TEXT),
    "frame": obj(id=TEXT, path=TEXT, sha256={"type":"string","pattern":"^[0-9a-f]{64}$"},
                 width=dict(type="integer",minimum=360,maximum=1920),dpr=choice(1,2)),
    "request": obj(tool=TEXT,reason=TEXT),
    "model_header": obj(task_id=TEXT,node=TEXT,prompt=TEXT,frames=seq(TEXT)),
}


def schema():
    return {"$schema":"https://json-schema.org/draft/2020-12/schema",
            "title":PROFILE, "$defs":{**BOUNDARIES,**DATA},
            "oneOf":[obj(port=choice(k),data={"$ref":"#/$defs/"+k}) for k in (*BOUNDARIES,*DATA)]}


def shape(value, spec, path):
    """Check the subset used in DATA and BOUNDARIES. No runtime dependency."""
    if "anyOf" in spec:
        for option in spec["anyOf"]:
            try:
                shape(value,option,path)
                return
            except ValueError:
                continue
        raise ValueError(path+": invalid variant")
    if "enum" in spec:
        if not any(type(value) is type(v) and value==v for v in spec["enum"]):
            raise ValueError(path+": invalid enumeration")
        return
    kind = spec["type"]
    if isinstance(kind,list):
        if value is None:
            return
        kind = "string"
    if kind=="object":
        if "properties" not in spec:
            if type(value) is not dict:
                raise ValueError(path+": expected object")
            return
        fields=spec["properties"]
        if type(value) is not dict or fields.keys()!=value.keys():
            raise ValueError(f"{path}: expected fields {list(fields)}")
        for key,field in fields.items():
            shape(value[key],field,path+"."+key)
    elif kind=="array":
        if type(value) is not list or not spec.get("minItems",0)<=len(value)<=spec.get("maxItems",float("inf")):
            raise ValueError(path+": invalid array")
        for i,item in enumerate(value):
            shape(item,spec["items"],f"{path}[{i}]")
    elif kind=="string":
        if type(value) is not str or not re.search(spec.get("pattern",""),value):
            raise ValueError(path+": invalid text")
    elif kind=="boolean":
        if type(value) is not bool:
            raise ValueError(path+": expected boolean")
    elif kind in ("integer","number"):
        types=(int,) if kind=="integer" else (int,float)
        if type(value) not in types or not spec["minimum"]<=value<=spec.get("maximum",float("inf")):
            raise ValueError(path+": invalid number")
    elif kind!="null" or value is not None:
        raise ValueError(path+": invalid type")


def validate_port(port, data):
    """Validate one successful payload independently of any browser."""
    shape(data, (DATA | BOUNDARIES)[port], port)


def index(rows, key):
    result={row[key]:row for row in rows}
    if len(result)!=len(rows):
        raise ValueError("duplicate "+key)
    return result


def labels(rules, decisions):
    out={}
    for item in ITEMS:
        group=[decisions[k]["outcome"] for k,r in rules.items() if r["item"]==item]
        out[item] = 0 if "fail" in group else 1 if group and set(group)=={"pass"} else None
    return out


def checked_counts(rules, decisions):
    roots={}
    gate=False
    for k,d in decisions.items():
        if d["outcome"]=="unknown" or (d["outcome"]=="fail" and not d["level"]):
            raise ValueError("unresolved RL decision requires unavailable reward")
        if d["outcome"]=="fail":
            gate |= rules[k]["gate"]
            roots[d["root"]]=min(roots.get(d["root"],"S2"),d["level"])
    return gate, {k:list(roots.values()).count(k) for k in ("S0","S1","S2")}


def validate_node(ctx, result):
    """Verify joins and provenance in addition to the portable shape checks."""
    name = ctx.node
    validate_port("result",dict(status=result.status,reason=result.reason,
                                data=result.data,findings=list(result.findings)))
    if result.findings:
        raise ValueError("exchange nodes use checks/decisions, not parallel findings")
    if result.status!="ok":
        if result.data:
            raise ValueError("unavailable exchange node must have empty data")
        return
    data=result.data
    validate_port(name if name in PORTS else "tool",data)

    def evidence(refs):
        if len(set(refs))!=len(refs):
            raise ValueError("duplicate evidence id")
        for key in refs:
            ctx.image(key)

    if name=="rules":
        index(data["rules"],"id")
        return
    if name=="evidence" or name not in PORTS:
        evidence(data["frames"])
        if len(set(data["frames"]))!=len(data["frames"]) or set(data["frames"])!=set(ctx.frames):
            raise ValueError("expected the complete initial evidence index")
        for obs in data["observations"]:
            evidence(obs["frames"])
        return
    if ctx.inputs["rules"].status!="ok":
        raise ValueError("missing rules")
    rules=index(ctx.inputs["rules"].data["rules"],"id")
    if name=="agent":
        for obs in data["observations"]:
            if obs["rule_id"] not in rules:
                raise ValueError("unknown observation rule")
            evidence(obs["frames"])
        return
    if name in ROLES or name=="review":
        review=name=="review"
        rows=index(data["decisions" if review else "checks"],"rule_id")
        if set(rows)!={k for k,r in rules.items() if review or r["role"]==name}:
            raise ValueError("missing, unknown or misrouted rule")
        for k,row in rows.items():
            evidence(row["frames"])
            if not review and ctx.inputs["evidence"].status!="ok" and row["outcome"]!="unknown":
                raise ValueError("initial decision without available evidence")
            if row["outcome"]!="unknown" and not row["frames"]:
                raise ValueError("conclusive check needs evidence")
            if not review:
                continue
            if row["outcome"]=="fail":
                if not row["root"] or (rules[k]["item"] and not row["severity"]):
                    raise ValueError("failed decision lacks root or V40 severity")
            elif any(row[f] is not None for f in ("root","level","severity")):
                raise ValueError("non-failure cannot have a penalty")
        return
    if ctx.inputs["review"].status!="ok":
        raise ValueError("missing review")
    decisions=index(ctx.inputs["review"].data["decisions"],"rule_id")
    if name=="reward":
        gate,counts=checked_counts(rules,decisions)
        if data["gate_failed"]!=gate or data["counts"]!=counts or (gate and data["reward"]!=0):
            raise ValueError("inconsistent gate or root counts")
        if data["policy"]=="B":
            expected=max(0,100-20*counts["S0"]-10*counts["S1"]-counts["S2"])/100
            if not gate and data["reward"]!=expected:
                raise ValueError("inconsistent B score")
    else:
        if data!=make_report(ctx):
            raise ValueError("report diverges from reviewed decisions")


def make_report(ctx):
    rules=index(ctx.inputs["rules"].data["rules"],"id")
    decisions=index(ctx.inputs["review"].data["decisions"],"rule_id")
    rl=ctx.inputs.get("reward")
    return dict(id=ctx.task.id,labels=labels(rules,decisions),
                unresolved=[k for k in rules if decisions[k]["outcome"]=="unknown"],
                rl=rl.data if rl and rl.status=="ok" else None)


if __name__=="__main__":
    print(json.dumps(schema(),ensure_ascii=False,indent=2))
