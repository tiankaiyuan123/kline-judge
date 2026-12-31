"""A self-contained example maintained outside the core package."""
from kflow import Context, Finding, ModelRequest, Request, Result, Session

API_VERSION = 1


def rules(ctx: Context):
    text = ctx.task.query.lower()
    return Result({'volume': '成交量' in text, 'zoom': '缩放' in text or 'zoom' in text})


def geometry(ctx: Context, session: Session):
    session.plot.evaluate('el=>el.scrollIntoView({block:"center"})')
    rect = session.plot.bounding_box()
    if not rect:
        return Result({},'unavailable','plot_missing')
    return Result({'rect':rect,'frame':session.screenshot('overview')})


def route(ctx: Context):
    # The second call can see the requested tool result, never an arbitrary page handle.
    if not ctx.inputs['rules'].data['zoom']:
        return Result({'decision':'no zoom requested'})
    if 'zoom_tool' not in ctx.inputs:
        return Request('zoom_tool','Inspect zoom because the task asks for zoom.')
    tool = ctx.inputs['zoom_tool']
    if tool.status!='ok':
        return Result({},'unavailable','zoom target not hit')
    return Result({'decision':'evidence collected','steps':tool.data['steps']})


def demo_provider(request: ModelRequest):
    # A local test double. It checks transport only and never grades an image.
    return {'received':[ref.id for ref,raw in request.images if raw]}


def review_transport(ctx: Context):
    ids = tuple(sorted(ctx.frames))
    if not ids:
        return Result({},'unavailable','missing screenshot')
    return Result(ctx.ask('Confirm which evidence was delivered.',ids))


def layout(ctx: Context):
    # Intentional example threshold, a diagnostic only, not a V40 grade.
    info = ctx.inputs['chart']
    if info.status!='ok':
        return Result({},'unavailable','no measured plot')
    box = info.data['rect']
    key = info.data['frame']
    if box['x']+box['width'] > ctx.frames[key].width+2:
        return Result({},findings=(Finding('layout','mild','主图右侧超出当前视口，需核对可滚动区域。',(key,)),))
    return Result({'within_right_edge':True})


def register(registry):
    registry.add('team.rules','rules',rules)
    registry.add('team.geometry','probe',geometry)
    registry.add('team.route','agent',route,inputs={'rules':'rules','chart':'probe'})
    registry.add('team.layout','judge',layout,inputs={'chart':'probe'})
    registry.add('team.transport','review',review_transport)
    registry.model('demo.offline',demo_provider,online=False)
