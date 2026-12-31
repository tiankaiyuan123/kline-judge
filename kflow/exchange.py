"""Compatibility exports from framework.exchange."""
if __name__ == "__main__" and not __package__:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from framework.exchange import *

if __name__ == '__main__':
    import json
    print(json.dumps(schema(), ensure_ascii=False, indent=2))
