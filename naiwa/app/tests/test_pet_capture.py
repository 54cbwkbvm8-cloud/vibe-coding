"""A visible desktop pet must acknowledge hiding before screen capture."""
from concurrent.futures import Future
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from PySide6.QtWidgets import QApplication

from ai_quiz_overlay.services.pet_bridge.capture import PetCapture
from ai_quiz_overlay.services.pet_bridge.protocol import ProtocolError


class PetCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.bridge = Mock(connected=True)
        self.ack = Future()
        self.calls = []
        self.screen = Mock()
        self.ready = Mock()
        self.screen.grabWindow.side_effect = lambda _: self.calls.append('grab') or 'synthetic-frame'

        def submit(command, _payload, _timeout):
            self.calls.append(command)
            return self.ack if command == 'capture.hide' else Future()

        self.bridge.submit.side_effect = submit
        self.capture = PetCapture(self.bridge)
        log = patch('ai_quiz_overlay.services.pet_bridge.capture.log_event')
        log.start()
        self.addCleanup(log.stop)

    def test_grabs_after_ack_and_restores_before_delivering(self):
        self.capture.grab(self.screen, self.ready)
        self.assertEqual(self.calls, ['capture.hide'])
        self.assertTrue(self.capture.pending)
        self.ack.set_result({'kind': 'ack'})
        self.app.processEvents()
        self.assertEqual(self.calls, ['capture.hide', 'grab', 'capture.restore'])
        self.ready.assert_called_once_with('synthetic-frame', False)
        self.assertFalse(self.capture.pending)

    def test_rejection_and_standalone_pet_never_grab(self):
        self.capture.grab(self.screen, self.ready)
        self.ack.set_exception(ProtocolError('rate_limited'))
        self.app.processEvents()
        self.ready.assert_called_once_with(None, True)
        self.screen.grabWindow.assert_not_called()
        self.ready.reset_mock()
        self.bridge.connected = False
        with patch('ai_quiz_overlay.services.pet_bridge.capture.desktop_pet_exists', return_value=True):
            self.capture.grab(self.screen, self.ready)
        self.ready.assert_called_once_with(None, True)
        self.screen.grabWindow.assert_not_called()

    def test_cancel_while_hiding_restores_without_grabbing(self):
        self.capture.grab(self.screen, self.ready)
        self.capture.cancel()
        self.ack.set_result({'kind': 'ack'})
        self.app.processEvents()
        self.assertEqual(self.calls, ['capture.hide', 'capture.restore'])
        self.ready.assert_not_called()
        self.screen.grabWindow.assert_not_called()
