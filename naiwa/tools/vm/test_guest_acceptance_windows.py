"""Synthetic Windows integration test. It never starts a GUI application."""
from pathlib import Path
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from guest_acceptance import atomic_json, read_status, run_path

RUNNER = Path(__file__).with_name('guest_acceptance.py')


def await_status(path, predicate):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        row = read_status(path)
        if predicate(row):
            return row
        time.sleep(0.05)
    raise AssertionError('Expected guest run state was not published')


def launch(base, key):
    return subprocess.Popen([sys._base_executable, str(RUNNER), 'run', str(base), key, '--suite', 'pulse'],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def check():
    with TemporaryDirectory(prefix='naiwa-guest-runner-test-') as temp:
        base = Path(temp)
        active = run_path(base, 'a' * 32)
        owner = launch(base, active.name)
        try:
            moment = await_status(active, lambda row: row.get('owner') == 'alive')
            assert moment['pid'] == owner.pid and moment['session_id'] > 0
            status = await_status(active, lambda row: row.get('recent'))
            assert status['id'] == active.name and status['creation_filetime'] == moment['creation_filetime']
            print('PASS active run can be reattached by id and creation time', flush=True)

            contender = run_path(base, 'b' * 32)
            second = launch(base, contender.name)
            receipt, _ = second.communicate(timeout=15)
            assert second.returncode == 2 and b'launch_refused' in receipt and not contender.exists()
            print('PASS competing run refuses to start while session marker is held', flush=True)

            # A stale receipt with another creation time cannot own the live process.
            stale = run_path(base, 'c' * 32)
            stale.mkdir()
            atomic_json(stale / 'status.json', {**moment, 'id': stale.name,
                                               'creation_filetime': moment['creation_filetime'] + 1})
            assert read_status(stale)['owner'] == 'pid_reused'
            print('PASS reused PID is rejected by the actual Windows creation time', flush=True)
            (active / 'stop.request').touch()
            final = await_status(active, lambda row: row.get('state') == 'stopped')
            assert final['classification'] == 'UNVERIFIED'
            owner.communicate(timeout=15)
            print('PASS cooperative stop stores a terminal result under the same id', flush=True)
        finally:
            if owner.poll() is None:
                owner.kill()
                owner.communicate(timeout=15)

        crash = run_path(base, 'd' * 32)
        crashing = launch(base, crash.name)
        try:
            await_status(crash, lambda row: row.get('owner') == 'alive')
        finally:
            crashing.kill()
            crashing.communicate(timeout=15)
        assert read_status(crash)['state'] == 'interrupted' and not (crash / 'result.json').exists()
        print('PASS crash is reported as interrupted without a fabricated result', flush=True)

        recovered = run_path(base, 'e' * 32)
        recovery = launch(base, recovered.name)
        try:
            await_status(recovered, lambda row: row.get('owner') == 'alive')
            (recovered / 'stop.request').touch()
            await_status(recovered, lambda row: row.get('state') == 'stopped')
            recovery.communicate(timeout=15)
        finally:
            if recovery.poll() is None:
                recovery.kill()
                recovery.communicate(timeout=15)
        print('PASS guest session marker is reclaimed after the owner dies', flush=True)


if __name__ == '__main__':
    if os.name != 'nt':
        sys.exit('This integration test requires an interactive Windows session')
    check()
