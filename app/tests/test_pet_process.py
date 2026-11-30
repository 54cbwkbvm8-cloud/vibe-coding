"""Desktop pet ownership is limited to a process launched by this app."""

import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from ai_quiz_overlay.services.pet_bridge.process import OwnedPetProcess


class RecordingPipe(io.BytesIO):
    def close(self):
        self.sent = self.getvalue()
        super().close()


class PetProcessTests(unittest.TestCase):
    def setUp(self):
        patcher = patch('ai_quiz_overlay.services.pet_bridge.process.log_event')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_uses_stdin_token_and_parent_pid_and_only_stops_owned_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / '奶蛙桌宠.exe'
            exe.touch()
            proc = Mock(pid=42, stdin=RecordingPipe())
            proc.poll.return_value = None
            with patch('ai_quiz_overlay.services.pet_bridge.process.subprocess.Popen', return_value=proc) as spawn:
                lease = OwnedPetProcess(exe)
                self.assertTrue(lease.start())
                self.assertFalse(lease.start())
                pid, token = lease.identity()
                self.assertEqual(pid, 42)
                self.assertRegex(token, r'^[0-9a-f]{64}$')
                self.assertEqual(proc.stdin.sent, (token+'\n').encode('ascii'))
                arguments = spawn.call_args.args[0]
                self.assertEqual(arguments, [str(exe), '--bridge', '--bridge-token-stdin', '--parent-pid', str(os.getpid())])
                self.assertNotIn(token, arguments)
                notify = Mock()
                lease.stop(notify)
                notify.assert_called_once_with()
                proc.terminate.assert_not_called()
                self.assertIsNone(lease.identity())

    def test_skips_missing_binary_and_terminates_only_after_owned_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / '奶蛙桌宠.exe'
            lease = OwnedPetProcess(exe)
            with patch('ai_quiz_overlay.services.pet_bridge.process.subprocess.Popen') as spawn:
                self.assertFalse(lease.start())
                spawn.assert_not_called()
                exe.touch()
                proc = Mock(pid=42, stdin=RecordingPipe())
                spawn.return_value = proc
                proc.poll.return_value = None
                proc.wait.side_effect = [subprocess.TimeoutExpired([], 1), 0]
                self.assertTrue(lease.start())
                lease.stop(Mock())
                proc.terminate.assert_called_once_with()
                self.assertIsNone(lease.identity())
