"""Public module API. No browser, provider, or model dependencies at import time."""
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page, Frame, Locator

API_VERSION = 1
Kind = Literal['probe','rules','agent','judge','review','reward','report']
Status = Literal['ok','unavailable','skipped','error']
Data = dict[str,Any]


@dataclass(frozen=True)
class Task:
    id: str
    query: str
    answer: str
    workspace: Path
    html: str


@dataclass(frozen=True)
class FrameRef:
    id: str
    path: str
    sha256: str
    width: int
    dpr: int


@dataclass(frozen=True)
class Finding:
    item: str
    severity: Literal['mild','severe']
    reason: str
    frames: tuple[str,...]


@dataclass(frozen=True)
class Result:
    data: Data = field(default_factory=dict)
    status: Status = 'ok'
    reason: str = ''
    findings: tuple[Finding,...] = ()


@dataclass(frozen=True)
class Request:
    """An Agent may ask for a named, preconfigured probe, never arbitrary code."""
    tool: str
    reason: str


@dataclass(frozen=True)
class Context:
    task: Task
    node: str
    options: Data
    inputs: Mapping[str,Result]
    frames: Mapping[str,FrameRef]
    _root: Path
    _ask: Callable | None = None

    def ask(self, prompt: str, frame_ids: tuple[str,...]=()) -> Data:
        if self._ask is None:
            raise ValueError('no model selected')
        if not isinstance(prompt,str) or not prompt.strip() or len(frame_ids)>12:
            raise ValueError('empty prompt or too many frames')
        images = tuple((self.frames[k],self.image(k)) for k in frame_ids)
        return self._ask(ModelRequest(self.task.id,self.node,prompt,images))

    def image(self, frame_id: str) -> bytes:
        ref = self.frames[frame_id]
        path = (self._root/ref.path).resolve(strict=True)
        if not path.is_relative_to(self._root):
            raise ValueError('frame escapes case directory')
        payload = path.read_bytes()
        if sha256(payload).hexdigest()!=ref.sha256:
            raise ValueError('changed evidence: '+frame_id)
        return payload


@dataclass(frozen=True)
class Session:
    page: 'Page'
    frame: 'Frame'
    plot: 'Locator'
    folder: Path
    receipt: Data
    snap: Callable[[str],None]
    screenshot: Callable[[str],str]


class Probe(Protocol):
    def __call__(self, ctx: Context, session: Session) -> Result: ...


class Module(Protocol):
    def __call__(self, ctx: Context) -> Result: ...


class Agent(Protocol):
    def __call__(self, ctx: Context) -> Request | Result: ...


@dataclass(frozen=True)
class ModelRequest:
    task_id: str
    node: str
    prompt: str
    images: tuple[tuple[FrameRef,bytes],...]


class Model(Protocol):
    """Adapters own provider SDKs, authentication, timeouts and billing limits."""
    def __call__(self, request: ModelRequest) -> Data: ...
