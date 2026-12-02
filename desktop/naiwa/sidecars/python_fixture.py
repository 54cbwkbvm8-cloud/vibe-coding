"""M1 synthetic worker, invoked only by the owning desktop process over inherited pipes."""
import json
import struct
import sys
import time

LIMIT = 8192


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate')
        result[key] = value
    return result


def receive(source):
    header = source.read(4)
    if len(header) != 4:
        raise ValueError('header')
    size, = struct.unpack('>I', header)
    if not 0 < size <= LIMIT:
        raise ValueError('size')
    payload = source.read(size)
    if len(payload) != size:
        raise ValueError('truncated')
    return json.loads(payload.decode('utf-8'), object_pairs_hook=unique)


def send(target, value):
    body = json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if not 0 < len(body) <= LIMIT:
        raise ValueError('size')
    target.write(struct.pack('>I', len(body)) + body)
    target.flush()


def run(source, sink, *, diagnostic=None):
    send(sink, {'v': 1, 'kind': 'hello'})
    request = receive(source)
    if (not isinstance(request, dict) or set(request) != {'v','id','text'}
            or type(request['v']) is not int or request['v'] != 1 or type(request['id']) is not int
            or not 1 <= request['id'] <= 2**32-1 or not isinstance(request['text'], str)
            or not 0 < len(request['text'].encode('utf-8')) <= 2000):
        raise ValueError('schema')
    request_id = request['id']
    if diagnostic == '--crash-test':
        return 3
    if diagnostic == '--stall-test':
        time.sleep(20)
    if diagnostic == '--oversize-test':
        sink.write(struct.pack('>I', LIMIT+1)); sink.flush()
        return 4
    for seq, part in enumerate(('### Python 离线演示\n\n', '已收到合成问题。', '\n\n分片通过 Rust 送达。')):
        time.sleep(0.18)
        send(sink, {'v':1,'id':request_id,'kind':'chunk','seq':seq,'text':part})
    send(sink, {'v':1,'id':request_id,'kind':'done'})
    return 0


def main():
    flags = sys.argv[1:]
    if flags not in ([], ['--crash-test'], ['--stall-test'], ['--oversize-test']):
        return 2
    try:
        return run(sys.stdin.buffer, sys.stdout.buffer, diagnostic=flags[0] if flags else None)
    except (ValueError, OSError, UnicodeError):
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
