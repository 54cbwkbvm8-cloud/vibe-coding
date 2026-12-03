"""Wait for a dispatch receipt, then release the Mac Parallels client."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import selectors
from shutil import copyfile
import subprocess
import sys
import time


def dispatch(run_id, command, timeout=60):
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + timeout
            buffer = b''
            while (remaining := deadline - time.monotonic()) > 0:
                if not selector.select(remaining):
                    break
                chunk = os.read(process.stdout.fileno(), 8192)
                if not chunk:
                    break
                buffer += chunk
                while b'\n' in buffer:
                    line, buffer = buffer.split(b'\n', 1)
                    try:
                        record = json.loads(line)
                    except (ValueError, UnicodeError):
                        continue
                    if (isinstance(record, dict) and record.get('id') == run_id
                            and record.get('state') in ('dispatched', 'launch_refused')):
                        return record
                if len(buffer) > 65536:
                    break
        return {'id': run_id, 'state': 'transport_unknown'}
    finally:
        # This is only the Mac-side transport process. Windows keeps the
        # detached run and remains authoritative about its status.
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process.stdout.close()


def mirror_status(root):
    # Host sees durable records only and cannot verify a Windows PID here.
    for name in ('result.json', 'status.json'):
        try:
            record = json.loads((root / name).read_text(encoding='utf-8'))
            if record.get('id') != root.name:
                return {'id': root.name, 'state': 'mirror_invalid'}
            if name == 'result.json':
                return record if record.get('finished') else {'id': root.name, 'state': 'mirror_invalid'}
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(record['heartbeat'])).total_seconds()
        except FileNotFoundError:
            continue
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            return {'id': root.name, 'state': 'mirror_invalid'}
        if record.get('finished'):
            record.update(state='mirror_finishing', classification='UNVERIFIED')
        record.update(owner='unverified', heartbeat_age_seconds=round(age, 2), heartbeat_stale=age > 20)
        return record
    return {'id': root.name, 'state': 'mirror_pending'}


def collect_mirror(root, destination):
    result = mirror_status(root)
    if not (root / 'result.json').is_file() or not result.get('finished'):
        return 1
    # Older runs may have a terminal status mirror without the event journal.
    if not (root / 'events.jsonl').is_file():
        return 1
    archive = destination / root.name
    archive.mkdir(parents=True, exist_ok=True)
    for name in ('events.jsonl', 'status.json', 'result.json'):
        copyfile(root / name, archive / name)
    return 0


def main():
    run_id, *command = sys.argv[1:]
    if run_id == 'mirror-status':
        print(json.dumps(mirror_status(Path(command[0]))))
        return 0
    if run_id == 'mirror-collect':
        return collect_mirror(Path(command[0]), Path(command[1]))
    result = dispatch(run_id, command)
    print(json.dumps(result))
    return {'dispatched': 0, 'launch_refused': 2, 'transport_unknown': 3}[result['state']]


if __name__ == '__main__':
    sys.exit(main())
