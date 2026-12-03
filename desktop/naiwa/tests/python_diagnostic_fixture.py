"""Fault-injection process for local Rust tests. It is staged outside the package."""
import struct
import sys
import time

from python_fixture import LIMIT, accept_request, reply


def main():
    flags = sys.argv[1:]
    if flags not in ([], ['--crash-test'], ['--stall-test'], ['--oversize-test']):
        return 2
    try:
        sink = sys.stdout.buffer
        request_id = accept_request(sys.stdin.buffer, sink)
        if flags == ['--crash-test']:
            return 3
        if flags == ['--stall-test']:
            time.sleep(20)
        if flags == ['--oversize-test']:
            sink.write(struct.pack('>I', LIMIT + 1))
            sink.flush()
            return 4
        return reply(sink, request_id)
    except (ValueError, OSError, UnicodeError):
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
