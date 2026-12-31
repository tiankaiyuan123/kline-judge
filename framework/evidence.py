"""The only browser owner. One Chromium per case, a fresh context per probe."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import sys

from .interfaces import FrameRef, Result, Session
from .registry import NAME


def legacy_path():
    directory = str(Path(__file__).resolve().parents[1]/'p6')
    if directory not in sys.path:
        sys.path.insert(0,directory)


class Browser:
    def __init__(self):
        self.stack = ExitStack()
        self.shared = None
        self.opens = 0
        self.launches = 0

    def close(self):
        self.stack.close()

    def run(self, node, ctx, folder):
        legacy_path()
        from target26 import capture, isolated_browser
        if self.shared is None:
            self.shared = self.stack.enter_context(isolated_browser(None))
            self.launches += 1
        self.opens += 1
        output = None
        receipt = {}

        def act(page,frame,plot,snap,desc):
            nonlocal output,receipt
            receipt = desc

            def screenshot(name):
                if not NAME.fullmatch(name) or (folder/(name+'.jpg')).exists():
                    raise ValueError('invalid or duplicate screenshot name')
                page.screenshot(path=folder/(name+'.jpg'),quality=88,scale='css',timeout=4200)
                return node.id+'/'+name+'.jpg'

            def geometry(name):
                if not NAME.fullmatch(name) or (folder/(name+'.jpg')).exists():
                    raise ValueError('invalid or duplicate snapshot name')
                snap(name)

            output = node.spec.handler(ctx,Session(page,frame,plot,folder,desc,geometry,screenshot))

        capture(ctx.task.workspace,ctx.task.html,folder,local_probe=act,
                shared=self.shared,width=node.width,pixel_ratio=node.dpr)
        if receipt.get('errors') or receipt.get('blocked'):
            return Result({} if node.profile else output.data,'unavailable','page_error_or_blocked_resource')
        return output


def index_frames(root, node, folder):
    frames = {}
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValueError('unsafe screenshot')
        key = node.id+'/'+path.name
        width=node.width
        if node.use in ("browser.action","exchange.action"):
            from PIL import Image
            with Image.open(path) as img:
                width=round(img.width/node.dpr)
        frames[key] = FrameRef(key,str(path.relative_to(root)),sha256(path.read_bytes()).hexdigest(),
                               width,node.dpr)
    return frames
