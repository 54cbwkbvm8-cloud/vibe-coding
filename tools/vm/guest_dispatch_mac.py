"""Wait for a dispatch receipt, then release the Mac Parallels client."""
import json
import os
import selectors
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


def main():
    run_id, *command = sys.argv[1:]
    result = dispatch(run_id, command)
    print(json.dumps(result))
    return {'dispatched': 0, 'launch_refused': 2, 'transport_unknown': 3}[result['state']]


if __name__ == '__main__':
    sys.exit(main())
