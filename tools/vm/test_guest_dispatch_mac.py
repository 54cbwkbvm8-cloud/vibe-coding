"""Test the host transport without touching a virtual machine."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from guest_dispatch_mac import collect_mirror, dispatch, mirror_status


class DispatchTests(unittest.TestCase):
    def test_mirror_never_treats_live_status_as_a_terminal_result(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / ('b' * 32)
            root.mkdir()
            self.assertEqual(mirror_status(root)['state'], 'mirror_pending')
            record = {'id': root.name, 'state': 'completed', 'finished': '2026-12-03T00:00:00+00:00',
                      'heartbeat': '2026-12-03T00:00:00+00:00', 'classification': 'PASS'}
            (root / 'status.json').write_text(json.dumps(record))
            self.assertEqual(mirror_status(root)['state'], 'mirror_finishing')
            (root / 'result.json').write_text(json.dumps({**record, 'id': 'wrong'}))
            self.assertEqual(mirror_status(root)['state'], 'mirror_invalid')
            (root / 'result.json').write_text(json.dumps({**record, 'finished': None}))
            self.assertEqual(mirror_status(root)['state'], 'mirror_invalid')
            (root / 'result.json').write_text(json.dumps(record))
            self.assertEqual(mirror_status(root)['classification'], 'PASS')
            destination = Path(tmp) / 'archive'
            self.assertEqual(collect_mirror(root, destination), 1)
            (root / 'events.jsonl').write_text('{"event":"pulse"}\n')
            self.assertEqual(collect_mirror(root, destination), 0)
            self.assertEqual((destination / root.name / 'events.jsonl').read_text(),
                             (root / 'events.jsonl').read_text())

    def test_receipt_releases_host_client_while_it_is_running(self):
        key = 'a' * 32
        # Print JSON and then emulate a transport that never returns on its own.
        code = 'import json,time; print(json.dumps({"id":"%s","state":"dispatched"}),flush=True); time.sleep(30)' % key
        started = time.monotonic()
        result = dispatch(key, [sys.executable, '-c', code], timeout=3)
        self.assertEqual(result['state'], 'dispatched')
        self.assertLess(time.monotonic() - started, 3)

    def test_foreign_receipt_does_not_create_success(self):
        key = 'a' * 32
        code = 'print(\'{"id":"different","state":"dispatched"}\')'
        result = dispatch(key, [sys.executable, '-c', code], timeout=3)
        self.assertEqual(result, {'id': key, 'state': 'transport_unknown'})


if __name__ == '__main__':
    unittest.main()
