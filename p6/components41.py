"""Browser component boundary. External checks run inside our existing offline frame."""
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


@lru_cache(maxsize=4)
def control_provider(root):
    source = Path(root) / 'experiments/qc/impact_controls.py'
    spec = spec_from_file_location('rubrics_controls', source)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check


class FrameAdapter:
    def __init__(self, page, frame):
        self.locator = frame.locator
        self.evaluate_handle = frame.evaluate_handle
        self.mouse = page.mouse
        self.wait_for_timeout = page.wait_for_timeout
        self.screenshot = page.screenshot


def external_controls(root):
    check = control_provider(root)

    def run(page, frame, plot, out, result):
        data = check(FrameAdapter(page, frame), '', out)
        result['rubrics'] = data
        coverage = data['coverage']
        if coverage.get('controls_error'):
            result['errors'].append(['rubrics', 'controls_error'])
            return
        for item in data['findings']:
            key = {'period_switch': 'period', 'range_switch': 'range',
                   'adjustment_label': 'adjustment'}.get(item['code'])
            if key:
                result[key] = 'candidate'
        result['controls_observed'] = len(coverage['controls'])

    return run


def fast(path, out, switches):
    import hover39
    import probe40
    import state38
    doc = (path.parent, path.name)
    hover = hover39.collect(*doc, out/'hover')
    evidence = probe40.collect(*doc, out/'interaction', hover['status'], switches=switches)
    reset = {'status': 'disabled'}
    if switches['reset']:
        if hover['status'] == 'hover_canvas_growth':
            reset = {'status': 'skipped_runaway_canvas'}
        else:
            reset = state38.collect(*doc, out/'reset')
    return dict(status='collected', hover=hover, interaction=evidence, reset=reset)


if __name__ == '__main__':
    import sys
    import json
    from judge38 import main
    config = json.loads(Path(sys.argv.pop(1)).read_text(encoding='utf-8'))
    raise SystemExit(main(hover39=True, probe40=True, components=config))
