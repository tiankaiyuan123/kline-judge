"""Local collection by default. The live adapter needs a private, writable copy."""
import argparse
import json
import os
import re
from pathlib import Path
from contextlib import nullcontext, closing

from current_kline import stream
from kline26 import D, G


def inputs(args):
    if args.manifest:
        if args.query_file:
            raise ValueError("Use query_file in manifest")
        base = args.manifest.resolve().parent
        rows = [json.loads(line) for line in args.manifest.read_text(encoding='utf-8').splitlines() if line.strip()]
    else:
        if not args.query_file:
            raise ValueError("Missing --query-file")
        base = Path.cwd()
        rows = [dict(id="one", directory=args.directory, query_file=args.query_file)]
    entries = {}
    for row in rows:
        key = str(row["id"])
        chart = (base / row["directory"]).resolve(strict=True)
        query = (base / row["query_file"]).resolve(strict=True)
        if not key or key in entries or not chart.is_dir() or not query.is_file():
            raise ValueError(f"Invalid or duplicate entry {key}")
        entries[key] = (chart, query)
    if not entries:
        raise ValueError("Empty input")
    return entries


def main(*, hover39=False, probe40=False, components=None):
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--manifest", type=Path)
    group.add_argument("--directory", type=Path)
    parser.add_argument("--query-file", type=Path)
    parser.add_argument("--run", required=True)
    parser.add_argument("--live", action="store_true")
    for name, default in [('pages',22), ('browser-slots',44), ('window',45), ('api',100), ('workers',2)]:
        parser.add_argument('--'+name, type=int, default=default)
    args = parser.parse_args()
    if not re.fullmatch('[A-Za-z0-9_-]{1,64}', args.run):
        parser.error("Invalid run id")
    entries = inputs(args)
    names = list(entries)
    os.chdir(D)
    version = 'probe40' if probe40 else 'hover39' if hover39 else 'impact38'
    full = 'coverage21-v24-pipeline26-' + version + '-' + args.run
    root = G / full
    if root.exists():
        parser.error("Choose a fresh run id")
    if args.live:
        from gateway37 import Gateway
        manager = closing(Gateway(full))
    else:
        manager = nullcontext(None)
    failed = 0
    dest = root / "results.jsonl"
    with manager as client:
        for i, path, times, error in stream(entries.values(), client=client, run=args.run,
                recall_guard=True, impact38=True, hover39=hover39, probe40=probe40, components=components, workers=args.workers, pages=args.pages, browser_slots=args.browser_slots,
                window=args.window, api=args.api):
            row = dict(id=names[i], timing=times)
            if error or (args.live and not path):
                failed += 1
                row.update(status='error', error=error or "no verdict")
            elif path:
                obj = json.loads(path.read_text())
                row.update(status='scored', file=path.name, labels=obj['labels'],
                           issues=obj['issues'], severities=obj['severities'])
            else:
                row.update(status='collected')
            if hover39 and 'hover39' in times:
                state_path = Path('state39')/times['hover39']
                summary = json.loads((root/state_path).read_text(encoding='utf-8'))
                row['hover39'] = dict(status=summary['status'],verified=summary['verified'],
                                      clipBaselineReady=summary['clipBaselineReady'],
                                      summary=str(state_path),frames=str(Path('hover39')/state_path.stem))
            if probe40 and 'probe40' in times:
                location = Path('state40')/times['probe40']
                data = json.loads((root/location).read_text(encoding='utf8'))
                row['probe40'] = dict(summary=str(location),frames=str(Path('probe40')/location.stem),
                                      **{k:data[k] for k in ('rows','range','period','errors','seconds','candidates')})
                if 'skip' in data:
                    row['probe40']['skip'] = data['skip']
            with dest.open('a', encoding='utf-8') as out:
                print(json.dumps(row, ensure_ascii=False), file=out)
            print(names[i], row['status'], ','.join(row.get('severities',[])), flush=True)
    print(dest)
    return int(failed > 0)


if __name__ == '__main__':
    raise SystemExit(main())
