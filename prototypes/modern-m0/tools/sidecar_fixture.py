"""A synthetic framed sidecar fixture; never loads app configuration or opens a network connection."""
import json
import struct
import sys


MAX_FRAME = 4096
FIXED_CHUNKS = ('离线', '模拟', '完成')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


def read_frame(source):
    header = source.read(4)
    if len(header) != 4:
        raise ValueError('header')
    (length,) = struct.unpack('>I', header)
    if not 0 < length <= MAX_FRAME:
        raise ValueError('length')
    body = source.read(length)
    if len(body) != length:
        raise ValueError('truncated')
    return json.loads(body.decode('utf-8', errors='strict'), object_pairs_hook=unique_object)


def write_frame(target, payload):
    body = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    target.write(struct.pack('>I', len(body)) + body)
    target.flush()


def main():
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    try:
        value = read_frame(source)
        if (value != {'v': 1, 'id': 1, 'cmd': 'sample'}
                or type(value['v']) is not int or type(value['id']) is not int):
            return 2
        for sequence, chunk in enumerate(FIXED_CHUNKS):
            write_frame(sink, {'v': 1, 'id': 1, 'kind': 'chunk', 'sequence': sequence, 'text': chunk})
        write_frame(sink, {'v': 1, 'id': 1, 'kind': 'done'})
        return 0
    except (ValueError, OSError):
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
