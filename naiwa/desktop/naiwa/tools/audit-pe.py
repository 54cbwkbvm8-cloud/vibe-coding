"""Read PE machine and subsystem and hash only the intended portable tree."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

AMD64 = 0x8664


def headers(path):
    with path.open('rb') as handle:
        assert handle.read(2) == b'MZ', f'no MZ header: {path.name}'
        handle.seek(0x3c)
        offset, = struct.unpack('<I', handle.read(4))
        assert 64 <= offset < path.stat().st_size - 92, f'invalid PE offset: {path.name}'
        handle.seek(offset)
        assert handle.read(4) == b'PE\0\0', f'invalid PE signature: {path.name}'
        machine, = struct.unpack('<H', handle.read(2))
        handle.seek(offset + 24)
        magic, = struct.unpack('<H', handle.read(2))
        handle.seek(offset + 24 + 68)
        subsystem, = struct.unpack('<H', handle.read(2))
    return machine, subsystem, magic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    parser.add_argument('--fixtures-only', action='store_true')
    parser.add_argument('--worker', choices=('m1-python.exe', 'naiwa-ai.exe'), default='m1-python.exe')
    args = parser.parse_args()
    paths = sorted(path for path in args.stage.rglob('*') if path.is_file())
    rejected = []
    executables = {
        f'sidecars/python/{args.worker}': 3,
        'sidecars/pet/奶蛙桌宠.exe': 2,
    }
    if not args.fixtures_only:
        executables['naiwa-modern.exe'] = 2
    for name in executables:
        if not (args.stage / name).is_file():
            rejected.append(name)
    for path in paths:
        name = path.relative_to(args.stage).as_posix()
        if path.suffix.lower() not in ('.exe', '.dll', '.pyd'):
            continue
        machine, subsystem, magic = headers(path)
        print(json.dumps({'file': name, 'machine': f'0x{machine:04X}', 'subsystem': subsystem,
                          'bytes': path.stat().st_size, 'sha256': hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()}))
        if machine != AMD64 or magic != 0x20B or (name in executables and subsystem != executables[name]):
            rejected.append(name)
    print(json.dumps({'file_count': len(paths), 'total_bytes': sum(path.stat().st_size for path in paths),
                      'unexpected_or_missing': rejected}))
    if rejected:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
