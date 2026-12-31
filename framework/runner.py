"""Run one isolated case. No credentials or Playwright objects in judge inputs."""
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
from time import monotonic

from .interfaces import Context, Finding, Request, Result, Task
from .evidence import Browser, index_frames
from .registry import Node
from .exchange import validate_node, validate_port


def encode(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2)


def validate(result, node, available):
    if not isinstance(result,Result) or not isinstance(result.data,dict):
        raise TypeError('module must return Result with object data')
    if result.status not in ('ok','unavailable') or (result.status!='ok' and not result.reason):
        raise ValueError('invalid result status or missing reason')
    if result.findings and (node.spec.kind not in ('judge','review') or result.status!='ok'):
        raise ValueError('only successful judges or reviewers may issue findings')
    for f in result.findings:
        if (not isinstance(f,Finding) or f.severity not in ('mild','severe')
                or not f.item.strip() or not f.reason.strip() or not f.frames
                or not set(f.frames)<=available):
            raise ValueError('invalid finding or unknown evidence')
    if node.spec.kind=='reward' and result.status=='ok':
        score = result.data.get('reward')
        if type(score) not in (float,int) or not 0<=score<=1:
            raise ValueError('reward must be in [0,1]')
    encode(asdict(result))


class Runner:
    def __init__(self, nodes: list[Node], *, browser_factory=Browser):
        self.nodes = {n.id:n for n in nodes}
        self.browser_factory = browser_factory

    def run(self, task: Task, folder: Path):
        profile = next(iter(self.nodes.values())).profile
        if profile:
            validate_port('task', dict(asdict(task),workspace=str(task.workspace)))
        root = folder.resolve()
        root.mkdir(parents=True,exist_ok=False,mode=0o700)
        browser = self.browser_factory()
        results,frames,access,events = {},{},{},[]
        stop_browser = None

        def execute(name):
            nonlocal stop_browser
            if name in results:
                return results[name]
            node = self.nodes[name]
            start = monotonic()
            directory = root/name
            directory.mkdir()
            deps = list(node.needs)
            visible = set().union(*(access[k] for k in deps))
            calls = []
            requests = []

            def ask(request):
                if requests and requests[-1]['round']==len(calls):
                    raise ValueError('one model request allowed per decision')
                if profile:
                    validate_port('model_header',dict(task_id=request.task_id,node=request.node,
                                  prompt=request.prompt,frames=[r.id for r,_ in request.images]))
                requests.append(dict(model=node.model,round=len(calls),images=[ref.id for ref,_ in request.images]))
                reply = node.provider(request)
                if not isinstance(reply,dict):
                    raise TypeError('model must return JSON object')
                encode(reply)
                return reply

            def context():
                return Context(task,name,deepcopy(node.options),
                               deepcopy({k:results[k] for k in deps}),
                               {k:frames[k] for k in sorted(visible)},root,ask if node.provider else None)

            blocked = [k for k in deps if results[k].status=='error' or
                       (results[k].status=='skipped' and results[k].reason.startswith('failed dependencies'))]
            try:
                if blocked:
                    result = Result({},'skipped','failed dependencies: '+','.join(blocked))
                elif node.spec.kind=='probe' and stop_browser:
                    result = Result({},'skipped',stop_browser)
                else:
                    if node.spec.kind=='probe':
                        result = browser.run(node,context(),directory)
                        captured = index_frames(root,node,directory)
                        if profile:
                            for ref in captured.values():
                                validate_port('frame',asdict(ref))
                        frames.update(captured)
                        if not profile or result.status=='ok':
                            visible.update(captured)
                        if node.use=='hover.dpr2' and result.data.get('status') in (
                                'hover_canvas_growth','hover_plot_clipped'):
                            stop_browser = result.data['status']
                    else:
                        result = node.spec.handler(context())
                        while isinstance(result,Request):
                            if profile:
                                validate_port('request',asdict(result))
                            tool = result.tool
                            if (node.spec.kind!='agent' or tool not in node.tools
                                    or len(calls)>=node.budget or tool in deps
                                    or not result.reason.strip()):
                                raise ValueError('invalid, repeated or over-budget tool request')
                            calls.append(dict(tool=tool,reason=result.reason,cached=tool in results))
                            reply = execute(tool)
                            deps.append(tool)
                            visible.update(access[tool])
                            if reply.status=='error' or reply.reason.startswith('failed dependencies'):
                                raise RuntimeError('requested probe failed')
                            result = node.spec.handler(context())
                    validate(result,node,visible)
                    if profile:
                        validate_node(context(),result)
                    if result.findings:
                        reader = context()
                        for finding in result.findings:
                            for frame_id in finding.frames:
                                reader.image(frame_id)
            except Exception as exc:
                result = Result({},'error',type(exc).__name__)
                # Keep the local diagnostic separate from portable results.
                if not (node.spec.online or node.model_online):
                    (directory/'error.txt').write_text(str(exc)[:1000],encoding='utf-8')
            results[name] = result
            access[name] = visible
            event = dict(node=name,use=node.use,status=result.status,reason=result.reason,
                         calls=calls,model_requests=requests,inputs=deps,visible=sorted(visible),
                         seconds=round(monotonic()-start,3))
            events.append(event)
            (directory/'result.json').write_text(encode(asdict(result)),encoding='utf-8')
            with (root/'trace.jsonl').open('a',encoding='utf-8') as log:
                print(json.dumps(event,ensure_ascii=False),file=log)
            return result

        try:
            for node in self.nodes.values():
                if not node.lazy:
                    execute(node.id)
        finally:
            browser.close()
        failed = [k for k,v in results.items() if self.nodes[k].required and
                  (v.status=='error' or (v.status=='skipped' and v.reason.startswith('failed dependencies')))]
        report = dict(id=task.id,profile=profile,failed=failed,modules={k:asdict(v) for k,v in results.items()},
                      frames={k:asdict(v) for k,v in frames.items()},trace=events,
                      unused_tools=[k for k,v in self.nodes.items() if v.lazy and k not in results],
                      browser=dict(launches=browser.launches,contexts=browser.opens))
        (root/'flow.json').write_text(encode(report),encoding='utf-8')
        if failed:
            raise RuntimeError('required modules failed: '+','.join(failed))
        return report
