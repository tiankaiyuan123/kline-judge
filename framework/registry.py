"""Validate the whole dependency graph before starting any task."""
from dataclasses import dataclass
from graphlib import TopologicalSorter
from inspect import signature
from importlib import import_module
import re
from typing import Callable

from .interfaces import API_VERSION, Agent, Data, Kind, Model, Module, Probe

NAME = re.compile(r'[A-Za-z][A-Za-z0-9_.-]{0,63}')
KINDS = {'probe','rules','agent','judge','review','reward','report'}


@dataclass(frozen=True)
class Spec:
    kind: Kind
    handler: Probe | Module | Agent
    version: str
    online: bool
    validate: Callable[[Data],None] | None
    inputs: dict[str,Kind]


class Registry:
    def __init__(self):
        self.specs: dict[str,Spec] = {}
        self.models: dict[str,tuple[Model,bool]] = {}

    def model(self, name: str, provider: Model, *, online=True):
        if not NAME.fullmatch(name) or name in self.models or type(online) is not bool:
            raise ValueError('duplicate or invalid model')
        signature(provider).bind(None)
        self.models[name] = (provider,online)

    def add(self, name, kind: Kind, handler, *, version='1', online=False, validate=None, inputs=None):
        if not NAME.fullmatch(name) or name in self.specs or kind not in KINDS or type(online) is not bool:
            raise ValueError('duplicate or invalid component: '+name)
        signature(handler).bind(*([None]* (2 if kind=='probe' else 1)))
        if any(k not in KINDS for k in (inputs or {}).values()):
            raise ValueError('unknown input kind')
        self.specs[name] = Spec(kind,handler,version,online,validate,dict(inputs or {}))

    def load(self, path):
        # Only trusted modules explicitly specified by the operator are imported.
        plugin = import_module(path)
        if getattr(plugin,'API_VERSION',None)!=API_VERSION:
            raise ValueError('incompatible plugin: '+path)
        plugin.register(self)


@dataclass(frozen=True)
class Node:
    id: str
    use: str
    spec: Spec
    needs: tuple[str,...]
    tools: tuple[str,...]
    options: Data
    budget: int
    required: bool
    lazy: bool
    model: str | None
    provider: Model | None
    model_online: bool
    width: int
    dpr: int
    profile: str | None = None

    def describe(self):
        return dict(id=self.id,profile=self.profile,use=self.use,kind=self.spec.kind,version=self.spec.version,
                    online=self.spec.online or self.model_online,model=self.model,needs=self.needs,tools=self.tools,
                    options=self.options,required=self.required,lazy=self.lazy,
                    budget=self.budget if self.spec.kind=='agent' else None,
                    viewport=[self.width,900,self.dpr] if self.spec.kind=='probe' else None)


def compile_flow(registry: Registry, config: Data, *, allow_network=False) -> list[Node]:
    from .exchange import PROFILE, check_graph
    profile = config.get('profile')
    if profile not in (None,PROFILE):
        raise ValueError('unsupported exchange profile')
    if config.get('api')!=API_VERSION or set(config)-{'api','nodes','profile'}:
        raise ValueError('expected flow api=1 and nodes')
    nodes = {}
    seen = set()
    for row in config['nodes']:
        name = row['id']
        if not NAME.fullmatch(name) or name in seen or name in ('flow.json','evidence.json','trace.jsonl'):
            raise ValueError('duplicate or unsafe node id: '+name)
        seen.add(name)
        if set(row)-{'id','use','needs','tools','options','budget','required','lazy','width','dpr','enabled','model'}:
            raise ValueError('unknown configuration key: '+name)
        for key in ('enabled','required','lazy'):
            if key in row and type(row[key]) is not bool:
                raise ValueError('expected Boolean: '+key)
        if not row.get('enabled',True):
            continue
        use = row['use']
        if use not in registry.specs:
            raise ValueError('unregistered component: '+use)
        spec = registry.specs[use]
        model = row.get('model')
        if model is not None and (spec.kind=='probe' or model not in registry.models):
            raise ValueError('unknown model or model on browser probe')
        provider,model_online = registry.models.get(model,(None,False))
        if (spec.online or model_online) and not allow_network:
            raise ValueError('network authorization required: '+use)
        opts = row.get('options',{})
        if not isinstance(opts,dict) or (opts and not spec.validate):
            raise ValueError('unsupported options: '+name)
        if spec.validate:
            spec.validate(opts)
        for key in ('needs','tools'):
            items = row.get(key,[])
            if not isinstance(items,list) or not all(isinstance(k,str) for k in items) or len(items)!=len(set(items)):
                raise ValueError('expected unique node names: '+key)
        if spec.kind!='agent' and ('tools' in row or 'budget' in row):
            raise ValueError('tools/budget only apply to agents')
        if spec.kind!='probe' and set(row)&{'lazy','width','dpr'}:
            raise ValueError('lazy/viewport only apply to probes')
        width,dpr,budget = row.get('width',1280),row.get('dpr',1),row.get('budget',1)
        if (any(type(x)!=int for x in (width,dpr,budget)) or not 360<=width<=1920
                or dpr not in (1,2) or not 0<=budget<=4):
            raise ValueError('invalid viewport or tool budget')
        if use in ('hover.dpr2','zoom.reset') and (width,dpr)!=(1280,2):
            raise ValueError(use+' requires width=1280 and dpr=2')
        if use in ('hover.dates','controls.v40','browser.action','exchange.action') and width!=1280:
            raise ValueError(use+' requires width=1280')
        nodes[name] = Node(name,use,spec,tuple(row.get('needs',[])),tuple(row.get('tools',[])),
                           opts,budget,row.get('required',True),row.get('lazy',False),model,provider,model_online,width,dpr,profile)
    if not nodes or not any(not n.lazy for n in nodes.values()):
        raise ValueError('empty pipeline')
    if profile:
        check_graph(nodes)
    edges = {}
    for n in nodes.values():
        for key in n.needs+n.tools:
            if key not in nodes:
                raise ValueError(f'{n.id} needs missing or disabled node {key}')
        if any(nodes[k].lazy for k in n.needs):
            raise ValueError('lazy probes can only be accessed via tools')
        if any(not nodes[k].lazy for k in n.tools):
            raise ValueError('agent tools must be lazy probes')
        for port,kind in n.spec.inputs.items():
            if port not in n.needs or nodes[port].spec.kind!=kind:
                raise ValueError(f'{n.id} expects {port} from {kind}')
        edges[n.id] = n.needs+n.tools
    return [nodes[k] for k in TopologicalSorter(edges).static_order()]
