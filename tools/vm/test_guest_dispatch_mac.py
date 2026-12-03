"""Test the host transport without touching a virtual machine."""
import sys
import time
import unittest

from guest_dispatch_mac import dispatch


class DispatchTests(unittest.TestCase):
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
