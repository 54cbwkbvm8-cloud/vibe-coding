"""Exercise the same formal wire contract in an isolated Python or frozen worker."""
from contextlib import contextmanager
import argparse
import json
import os
from pathlib import Path
import random
import statistics
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'app/tests'))
from ai_http_fixture import ANSWER, synthetic_http


def frame(value):
    data = json.dumps(value, ensure_ascii=False).encode()
    return struct.pack('>I', len(data)) + data


def send(proc, value):
    proc.stdin.write(frame({'v': 2, **value}))
    proc.stdin.flush()


def receive(proc):
    header = proc.stdout.read(4)
    assert len(header) == 4, 'Worker sent no complete header'
    size, = struct.unpack('>I', header)
    assert 1 <= size <= 256 * 1024
    return json.loads(proc.stdout.read(size).decode('utf-8'))


@contextmanager
def worker(command, origin):
    with TemporaryDirectory(prefix='naiwa-m2-matrix-') as profile:
        env = {**os.environ, 'NAIWA_M2_FIXTURE_ORIGIN': origin, 'APPDATA': profile, 'LOCALAPPDATA': profile}
        with subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            try:
                assert receive(proc) == {'v': 2, 'kind': 'hello'}
                yield proc
            finally:
                proc.stdin.close()
                if proc.poll() is None:
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                assert proc.stderr.read() == b'', 'Worker produced unexpected stderr'


def operate(proc, identifier, action, records, arrived, first_ms, cancel_ms):
    identity = {'id': identifier, 'session': 1}
    start = time.perf_counter()
    send(proc, {'kind': 'start', **identity, 'text': action + ' 合成数据 🐸', 'history': []})
    assert receive(proc) == {'v': 2, 'kind': 'accepted', **identity}
    if action == 'early':
        cut = time.perf_counter()
        send(proc, {'kind': 'cancel', **identity})
    elif action == 'first_wait':
        assert arrived.wait(4), 'The Provider never started HTTP'
        cut = time.perf_counter()
        send(proc, {'kind': 'cancel', **identity})
    elif action == 'crash':
        assert arrived.wait(4), 'The Provider never started HTTP'
        proc.kill()
        proc.wait(3)
        assert proc.stdout.read() == b''
        return 'crash'
    output = []
    while True:
        message = receive(proc)
        assert (message['id'], message['session']) == tuple(identity.values())
        if message['kind'] != 'chunk':
            end = message
            break
        assert message['seq'] == len(output)
        if not output and action == 'normal':
            first_ms.append(round((time.perf_counter() - start) * 1000, 3))
        output.append(message['text'])
        if action == 'between_chunks' and len(output) == 1:
            cut = time.perf_counter()
            send(proc, {'kind': 'cancel', **identity})
    if action in ('early', 'first_wait', 'between_chunks'):
        assert end['kind'] == 'cancelled'
        cancel_ms.append(round((time.perf_counter() - cut) * 1000, 3))
        return 'cancelled'
    if action != 'normal':
        assert (end['kind'], end['code']) == {
            'auth': ('failed', 'api_key_invalid'),
            'limit': ('failed', 'rate_limited'),
            'server': ('failed', 'server_error'),
            'malformed': ('failed', 'invalid_response'),
            'disconnect': ('failed', 'invalid_response'),
        }[action]
        assert len(records) == 1
        return 'failed'
    assert end['kind'] == 'completed' and ''.join(output) == ANSWER
    assert len(records) == 1 and records[0]['stream'] is True
    return 'completed'


def distribution(values):
    return {'median_ms': round(statistics.median(values), 3), 'min_ms': min(values), 'max_ms': max(values)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', nargs='+')
    args = parser.parse_args()
    seed = 20412
    order = ['normal'] * 100 + ['early', 'first_wait', 'between_chunks'] * 10
    order += ['auth', 'limit', 'server', 'malformed', 'disconnect'] * 4
    random.Random(seed).shuffle(order)
    # Each deliberate termination is followed by another legitimate request.
    order += ['crash', 'normal'] * 3
    counts = {}
    boot, chunks, cancel = [], [], []
    for identifier, action in enumerate(order, 1):
        mode = {'early': 'first_wait', 'crash': 'first_wait', 'normal': 'answer', 'auth': 401,
                'limit': 429, 'server': 503}.get(action, action)
        with synthetic_http(mode, isolate_profile=False) as (url, records, arrived):
            start = time.perf_counter()
            with worker(args.worker, url) as proc:
                boot.append(round((time.perf_counter() - start) * 1000, 3))
                outcome = operate(proc, identifier, action, records, arrived, chunks, cancel)
            if outcome != 'crash':
                assert proc.returncode == 0
            counts[outcome] = counts.get(outcome, 0) + 1
            print(json.dumps({'step': identifier, 'case': action, 'result': outcome}), flush=True)
    print(json.dumps({'seed': seed, 'counts': counts, 'process_to_hello': distribution(boot),
                      'request_to_first_chunk': distribution(chunks), 'cancel_to_terminal': distribution(cancel)}))


if __name__ == '__main__':
    main()
