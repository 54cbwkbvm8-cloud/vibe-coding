import io
from pathlib import Path
import struct
import subprocess
import sys
import unittest

from sidecar_fixture import write_frame, read_frame


ENTRY = Path(__file__).with_name('sidecar_fixture.py')


class FixtureTests(unittest.TestCase):
    def call(self, data):
        return subprocess.run([sys.executable, '-I', str(ENTRY)], input=data, capture_output=True, timeout=8)

    def test_stream_and_child_exit(self):
        request = io.BytesIO()
        write_frame(request, {'v': 1, 'id': 1, 'cmd': 'sample'})
        result = self.call(request.getvalue())
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b'')
        frames = io.BytesIO(result.stdout)
        chunks = [read_frame(frames) for _ in range(3)]
        self.assertEqual([frame['sequence'] for frame in chunks], [0, 1, 2])
        self.assertEqual(''.join(frame['text'] for frame in chunks), '离线模拟完成')
        self.assertEqual(read_frame(frames), {'v': 1, 'id': 1, 'kind': 'done'})
        self.assertEqual(frames.read(), b'')

    def test_rejects_invalid_frames(self):
        for frame in (b'123', struct.pack('>I', 8192), struct.pack('>I', 5)+b'{}', struct.pack('>I', 1)+b'\xff'):
            with self.subTest(frame=frame):
                result = self.call(frame)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b'', b''))

    def test_rejects_undefined_command(self):
        for body in (b'{"v":1,"id":1,"cmd":"undefined"}', b'{"v":true,"id":1,"cmd":"sample"}',
                     b'{"v":1,"v":1,"id":1,"cmd":"sample"}'):
            with self.subTest(body=body):
                result = self.call(struct.pack('>I',len(body)) + body)
                self.assertEqual((result.returncode, result.stdout), (2, b''))


if __name__ == '__main__':
    unittest.main()
