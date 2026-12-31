"""Refresh the checksums for tracked files only. Run after staging the intended files."""
from hashlib import sha256
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent


def main():
    tracked = subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
    rows = []
    for name in sorted(set(tracked)-{'','.gitignore','SHA256SUMS'}):
        path = root/name
        if (path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root)
                or '\n' in name or '\\' in name):
            raise ValueError('invalid distribution path: '+name)
        rows.append(f'{sha256(path.read_bytes()).hexdigest()}  {name}\n')
    (root/'SHA256SUMS').write_text(''.join(rows),encoding='utf-8')
    print(f'Updated {len(rows)} checksums. Review git diff before committing.')


if __name__=='__main__':
    main()
