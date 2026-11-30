"""子进程附件解析隔离测试：全部使用临时生成的文件。"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.services import attachment_worker as aw  # noqa: E402
from ai_quiz_overlay.services.file_attachments import (  # noqa: E402
    Attachment,
)


CHILD_PATH = Path(aw.__file__).with_name("attachment_worker_child.py")


class _PopenCapture:
    """记录子进程对象，便于断言子进程确实退出。"""

    def __init__(self) -> None:
        self.processes: list[subprocess.Popen] = []
        self._real = subprocess.Popen

    def __call__(self, *args, **kwargs):
        process = self._real(*args, **kwargs)
        self.processes.append(process)
        return process


def _write(directory: str, name: str, data: bytes) -> Path:
    path = Path(directory) / name
    path.write_bytes(data)
    return path


class AttachmentWorkerTests(unittest.TestCase):
    def test_frozen_mode_uses_bundled_parser_and_excludes_test_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "合成样本.txt"
            application = Path(directory) / "奶蛙的荣光.exe"
            worker = application.with_name("naiwa-attachment-worker.exe")
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "executable", str(application)), \
                    patch.object(subprocess, "Popen", side_effect=FileNotFoundError) as launch:
                result = aw.parse_in_subprocess(path, extra_args=["--crash"])
        self.assertEqual(result.code, "crashed")
        self.assertEqual(launch.call_args.args[0], [str(worker), str(path)])
        self.assertFalse(launch.call_args.kwargs["shell"])

    def test_normal_parse_returns_attachment_and_keeps_hash(self) -> None:
        content = "attachment worker sample\n第二行内容\n"
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "sample.txt", content.encode("utf-8"))
            expected_size = path.stat().st_size
            before = hashlib.sha256(path.read_bytes()).hexdigest()

            capture = _PopenCapture()
            with patch.object(subprocess, "Popen", capture):
                result = aw.parse_in_subprocess(path)

            after = hashlib.sha256(path.read_bytes()).hexdigest()

        self.assertEqual(result.code, "ok")
        self.assertIsInstance(result.attachment, Attachment)
        self.assertIn("attachment worker sample", result.attachment.text)
        self.assertIn("第二行内容", result.attachment.text)
        self.assertEqual(result.attachment.size_bytes, expected_size)
        self.assertEqual(before, after)
        rendered = repr(result)
        self.assertNotIn(directory, rendered)
        self.assertNotIn(str(path), rendered)

    def test_timeout_kills_child(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "slow.txt", b"slow")
            capture = _PopenCapture()
            started = time.monotonic()
            with patch.object(subprocess, "Popen", capture):
                result = aw.parse_in_subprocess(
                    path,
                    timeout_s=0.4,
                    extra_args=["--sleep-ms", "5000"],
                )
            elapsed = time.monotonic() - started

        self.assertEqual(result.code, "timeout")
        self.assertLess(elapsed, 5.0)
        self.assertEqual(len(capture.processes), 1)
        self.assertIsNotNone(capture.processes[0].poll())

    def test_child_crash_returns_crashed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "crash.txt", b"crash")
            capture = _PopenCapture()
            with patch.object(subprocess, "Popen", capture):
                result = aw.parse_in_subprocess(
                    path,
                    extra_args=["--crash"],
                )

        self.assertEqual(result.code, "crashed")
        self.assertIsNone(result.attachment)
        self.assertEqual(len(capture.processes), 1)
        self.assertIsNotNone(capture.processes[0].poll())

    def test_cancel_terminates_child(self) -> None:
        cancel = threading.Event()
        timer = threading.Timer(0.1, cancel.set)
        timer.start()
        try:
            with tempfile.TemporaryDirectory() as directory:
                path = _write(directory, "cancel.txt", b"cancel")
                capture = _PopenCapture()
                started = time.monotonic()
                with patch.object(subprocess, "Popen", capture):
                    result = aw.parse_in_subprocess(
                        path,
                        timeout_s=10.0,
                        cancel=cancel,
                        extra_args=["--sleep-ms", "5000"],
                    )
                elapsed = time.monotonic() - started
        finally:
            timer.cancel()

        self.assertEqual(result.code, "cancelled")
        self.assertLess(elapsed, 3.0)
        self.assertEqual(len(capture.processes), 1)
        self.assertIsNotNone(capture.processes[0].poll())

    def test_sensitive_file_is_rejected_without_leak(self) -> None:
        secret = "FAKE-PRIVATE-KEY-MATERIAL-abcdef"
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "id_rsa", secret.encode("utf-8"))
            result = aw.parse_in_subprocess(path)

        self.assertEqual(result.code, "error")
        self.assertEqual(result.error_code, "sensitive_file")
        self.assertIsNone(result.attachment)
        rendered = repr(result)
        self.assertNotIn("id_rsa", rendered)
        self.assertNotIn(secret, rendered)
        self.assertNotIn(directory, rendered)
        self.assertNotIn(str(path), rendered)

    @unittest.skipUnless(
        os.name == "nt",
        "内存上限只在 Windows 上实施",
    )
    def test_memory_cap_terminates_child(self) -> None:
        # 两条路径（Job Object / 工作集兜底）都归为 memory。
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "memory.txt", b"memory")
            capture = _PopenCapture()
            with patch.object(subprocess, "Popen", capture):
                result = aw.parse_in_subprocess(
                    path,
                    timeout_s=10.0,
                    memory_mb=64,
                    extra_args=[
                        "--allocate-mb",
                        "512",
                        "--sleep-ms",
                        "1000",
                    ],
                )

        self.assertEqual(result.code, "memory")
        self.assertEqual(len(capture.processes), 1)
        self.assertIsNotNone(capture.processes[0].poll())

    @unittest.skipUnless(
        os.name == "nt",
        "工作集兜底只在 Windows 上启用",
    )
    def test_working_set_fallback_returns_memory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = _write(directory, "fallback.txt", b"fallback")
            capture = _PopenCapture()
            with patch.object(
                aw,
                "_apply_job_memory_limit",
                return_value=None,
            ), patch.object(subprocess, "Popen", capture):
                result = aw.parse_in_subprocess(
                    path,
                    timeout_s=10.0,
                    memory_mb=64,
                    extra_args=[
                        "--allocate-mb",
                        "256",
                        "--sleep-ms",
                        "1000",
                    ],
                )

        self.assertEqual(result.code, "memory")
        self.assertEqual(len(capture.processes), 1)
        self.assertIsNotNone(capture.processes[0].poll())

    def test_child_stdout_is_single_json_line(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = _write(
                directory,
                "note.txt",
                b"child stdout sample",
            )
            completed = subprocess.run(
                [sys.executable, "-I", str(CHILD_PATH), str(path)],
                capture_output=True,
                timeout=20,
            )
            stdout = completed.stdout.decode("utf-8")
            lines = stdout.splitlines()

            self.assertEqual(completed.returncode, 0)
            self.assertEqual(len(lines), 1)
            payload = json.loads(lines[0])
            self.assertTrue(payload["ok"])
            self.assertNotIn(directory, stdout)
            self.assertNotIn(
                "Traceback",
                completed.stderr.decode("utf-8", errors="replace"),
            )

            secret = "FAKE-CHILD-SECRET-123456"
            sensitive = _write(
                directory,
                "id_rsa",
                secret.encode("utf-8"),
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(CHILD_PATH),
                    str(sensitive),
                ],
                capture_output=True,
                timeout=20,
            )
            stdout = completed.stdout.decode("utf-8")
            lines = stdout.splitlines()

        self.assertEqual(len(lines), 1)
        self.assertEqual(
            json.loads(lines[0]),
            {"ok": False, "error": "sensitive_file"},
        )
        self.assertNotIn("id_rsa", stdout)
        self.assertNotIn(secret, stdout)
        self.assertNotIn(directory, stdout)


if __name__ == "__main__":
    unittest.main()
