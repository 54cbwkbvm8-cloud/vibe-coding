"""Verify the distributable worker protocol without running the desktop shell."""
from pathlib import Path
import json
import struct
import subprocess
import sys
import unittest

WORKER = Path(__file__).resolve().parents[1] / 'sidecars' / 'python_fixture.py'


class PythonWorkerTests(unittest.TestCase):
    def test_diagnostic_flags_are_not_shipped(self):
        for flag in ('--crash-test', '--stall-test', '--oversize-test'):
            with self.subTest(flag=flag):
                result = subprocess.run([sys.executable, WORKER, flag], input=b'',
                                        capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b'')

    def test_unicode_request_preserves_reply_sequence(self):
        message = json.dumps({'v': 1, 'id': 42, 'text': '合成 🐸'}, ensure_ascii=False).encode('utf-8')
        result = subprocess.run([sys.executable, WORKER], input=struct.pack('>I', len(message)) + message,
                                capture_output=True, timeout=5, check=True)
        raw = result.stdout
        packets = []
        while raw:
            length, = struct.unpack_from('>I', raw)
            packets.append(json.loads(raw[4:4+length]))
            raw = raw[4+length:]
        self.assertEqual(packets[0], {'v': 1, 'kind': 'hello'})
        self.assertEqual(packets[-1], {'v': 1, 'id': 42, 'kind': 'done'})
        self.assertEqual([message['seq'] for message in packets[1:-1]], [0, 1, 2])
        self.assertTrue(all(message['id'] == 42 for message in packets[1:]))


if __name__ == '__main__':
    unittest.main()
