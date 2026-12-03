"""Verify the shared test session lock without opening a GUI window."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time


def main():
    repo = Path(__file__).resolve().parents[2]
    guard = repo / 'tools' / 'vm' / 'native_test_session.py'
    modern = repo / 'desktop' / 'naiwa' / 'tools'
    entries = [
        repo / 'tools' / 'vm' / 'release_smoke.py',
        modern / 'native-smoke.py',
        modern / 'native-perf.py',
        modern / 'native-stability.py',
    ]
    owner_code = '''import runpy, sys, time
from pathlib import Path
with runpy.run_path(sys.argv[1])['exclusive_native_desktop']():
    Path(sys.argv[2]).touch()
    time.sleep(45)
'''
    with TemporaryDirectory(prefix='naiwa-m11-session-check-') as directory:
        ready = Path(directory) / 'ready'
        owner = subprocess.Popen([sys.executable, '-c', owner_code, str(guard), str(ready)])
        try:
            deadline = time.monotonic() + 8
            while not ready.is_file() and owner.poll() is None and time.monotonic() < deadline:
                time.sleep(0.04)
            assert ready.is_file(), 'Owner did not obtain the test session lock'
            for entry in entries:
                result = subprocess.run([sys.executable, str(entry), '--help'], capture_output=True, timeout=12)
                assert result.returncode != 0 and b'already owns this Windows session' in result.stderr, entry.name
                print('PASS concurrent invocation refused', entry.name, flush=True)
        finally:
            owner.terminate()
            owner.wait(5)
        for entry in entries:
            result = subprocess.run([sys.executable, str(entry), '--help'], capture_output=True, timeout=12)
            assert result.returncode == 0 and b'usage:' in result.stdout, entry.name
            print('PASS owner termination released lock', entry.name, flush=True)


if __name__ == '__main__':
    main()
