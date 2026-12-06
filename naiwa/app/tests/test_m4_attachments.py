"""Modern attachment parsing and prompt composition on synthetic files."""

from __future__ import annotations

import hashlib
import io
import os
import sys
import threading
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ai_quiz_overlay.services import attachment_worker, m4_attachments  # noqa: E402
from ai_quiz_overlay.services.file_attachments import (  # noqa: E402
    MAX_FILE_BYTES,
    MAX_FILE_TEXT_CHARS,
    MAX_FILES_PER_MESSAGE,
    AttachmentError,
    parse_path,
)


class ModernAttachmentTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = self.enterContext(TemporaryDirectory())
        self.directory = Path(directory)

    def write(self, name: str, data: bytes) -> Path:
        path = self.directory / name
        path.write_bytes(data)
        return path

    def test_unicode_text_and_zip_are_read_in_order_without_changes(self) -> None:
        text = self.write("练习.txt", "本地合成内容\n第二行".encode("utf-8"))
        archive = self.directory / "合成.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.writestr("练习.md", "压缩包合成内容")
        selected = (text, archive)
        before = [
            (hashlib.sha256(path.read_bytes()).digest(), path.stat().st_mtime_ns)
            for path in selected
        ]

        results = m4_attachments.parse_selected_attachments(selected)

        self.assertEqual([result.code for result in results], ["ok", "ok"])
        first, second = [result.attachment for result in results]
        self.assertEqual(first.name, "练习.txt")
        self.assertEqual(first.text, "本地合成内容\n第二行")
        self.assertIn("压缩包合成内容", second.text)
        after = [
            (hashlib.sha256(path.read_bytes()).digest(), path.stat().st_mtime_ns)
            for path in selected
        ]
        self.assertEqual(before, after)
        self.assertCountEqual(self.directory.iterdir(), selected)

    def test_oversized_and_sensitive_files_return_stable_errors(self) -> None:
        oversized = self.directory / "oversized.txt"
        with oversized.open("wb") as target:
            target.truncate(MAX_FILE_BYTES + 1)
        sensitive = self.write("id_ed25519", b"synthetic private fixture")
        valid = self.write("valid.txt", b"synthetic allowed fixture")

        results = m4_attachments.parse_selected_attachments((oversized, sensitive, valid))

        self.assertEqual([result.code for result in results], ["error", "error", "ok"])
        self.assertEqual(
            [result.error_code for result in results[:2]], ["file_too_large", "sensitive_file"]
        )
        for result, path in zip(results[:2], (oversized, sensitive)):
            self.assertIsNone(result.attachment)
            self.assertNotIn(str(path), repr(result))
            self.assertNotIn(path.name, repr(result))

    def test_too_many_selected_files_are_rejected_before_launch(self) -> None:
        path = self.write("test.txt", b"fixture")
        with patch.object(attachment_worker.subprocess, "Popen") as launch:
            with self.assertRaises(AttachmentError) as error:
                m4_attachments.parse_selected_attachments([path] * (MAX_FILES_PER_MESSAGE + 1))
        self.assertEqual(error.exception.code, "too_many_files")
        launch.assert_not_called()

    def test_file_read_stays_bounded_if_file_grows_after_size_check(self) -> None:
        path = self.write("grown.txt", b"small initial size")
        with io.BytesIO(b"X" * (MAX_FILE_BYTES + 2)) as grown_file:
            with patch.object(Path, "open", return_value=grown_file), \
                    patch.object(grown_file, "read", wraps=grown_file.read) as read:
                with self.assertRaises(AttachmentError) as error:
                    parse_path(path)
        self.assertEqual(error.exception.code, "file_too_large")
        read.assert_called_once_with(MAX_FILE_BYTES + 1)

    def test_invalid_paths_are_rejected_before_launch(self) -> None:
        inputs = (
            "relative.txt",
            str(self.directory / "null\0.txt"),
            str(self.directory / ("x" * m4_attachments.MAX_SELECTED_PATH_BYTES)),
            str(self.directory / "non-unicode\ud800.txt"),
        )
        if os.name == "nt":
            inputs += (
                r"\\test-host\share\synthetic.txt",
                r"\\.\pipe\synthetic.txt",
                r"C:\folder\synthetic.txt:other.txt",
            )
        with patch.object(attachment_worker.subprocess, "Popen") as launch:
            results = [m4_attachments.parse_selected_attachment(path) for path in inputs]
        self.assertEqual([result.error_code for result in results], ["invalid_path"] * len(inputs))
        launch.assert_not_called()

    def test_pre_cancel_does_not_launch_a_parser_for_any_selection(self) -> None:
        path = self.write("fixture.txt", b"synthetic text")
        cancel = threading.Event()
        cancel.set()
        with patch.object(attachment_worker.subprocess, "Popen") as launch:
            results = m4_attachments.parse_selected_attachments((path, path), cancel=cancel)
        self.assertEqual([result.code for result in results], ["cancelled", "cancelled"])
        launch.assert_not_called()

    def test_cancellation_during_parsing_terminates_child_and_skips_rest(self) -> None:
        path = self.write("fixture.txt", b"synthetic text")
        cancel = threading.Event()
        processes = []
        real_launch = attachment_worker.subprocess.Popen

        def launch_delayed(command, **kwargs):
            process = real_launch([*command, "--sleep-ms", "5000"], **kwargs)
            processes.append(process)
            timer = threading.Timer(0.1, cancel.set)
            self.addCleanup(timer.cancel)
            timer.start()
            return process

        with patch.object(attachment_worker.subprocess, "Popen", side_effect=launch_delayed):
            results = m4_attachments.parse_selected_attachments((path, path), cancel=cancel)

        self.assertEqual([result.code for result in results], ["cancelled", "cancelled"])
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_frozen_mode_uses_production_sibling_parser(self) -> None:
        path = self.write("练习.txt", b"synthetic text")
        executable = self.directory / "naiwa-ai.exe"
        with patch.object(attachment_worker.sys, "frozen", True, create=True), \
                patch.object(attachment_worker.sys, "executable", str(executable)), \
                patch.object(attachment_worker.subprocess, "Popen",
                             side_effect=FileNotFoundError) as launch:
            result = m4_attachments.parse_selected_attachment(path)
        self.assertEqual(result.code, "crashed")
        self.assertEqual(
            launch.call_args.args[0],
            [str(executable.with_name("naiwa-attachment-worker.exe")), "--stdin-path"],
        )
        self.assertFalse(launch.call_args.kwargs["shell"])
        self.assertEqual(launch.call_args.kwargs["stdin"], attachment_worker.subprocess.PIPE)

    def test_composer_reports_parser_and_budget_truncation(self) -> None:
        first = self.write("long.txt", b"X" * (MAX_FILE_TEXT_CHARS + 1))
        second = self.write("short.txt", b"synthetic next file")
        results = m4_attachments.parse_selected_attachments((first, second))
        attachments = [result.attachment for result in results]

        composed = m4_attachments.compose_attachment_prompt("结果？", attachments, token_budget=16)

        self.assertTrue(composed.success)
        self.assertTrue(attachments[0].truncated)
        self.assertEqual(composed.token_estimate, 16)
        self.assertEqual(composed.items[0].name, "long.txt")
        self.assertEqual(composed.items[0].size_bytes, MAX_FILE_TEXT_CHARS + 1)
        self.assertEqual(composed.items[0].token_estimate, 16)
        self.assertTrue(composed.items[0].truncated)
        self.assertEqual(composed.items[0].skip_code, "")
        self.assertEqual(composed.items[1].skip_code, "token_budget_exhausted")
        self.assertTrue(composed.api_text.startswith("结果？\n\n"))
        self.assertIn('truncated="true"', composed.api_text)
        self.assertNotIn("synthetic next file", composed.api_text)
        self.assertNotIn("long.txt", repr(composed))
        self.assertNotIn("结果？", repr(composed))

    def test_all_skipped_preserves_the_question_without_attachment_wrapper(self) -> None:
        path = self.write("note.txt", b"synthetic text")
        result = m4_attachments.parse_selected_attachment(path)

        composed = m4_attachments.compose_attachment_prompt(
            "  问题？  ", [result.attachment], token_budget=0
        )

        self.assertFalse(composed.success)
        self.assertEqual(composed.api_text, "问题？")
        self.assertEqual(composed.token_estimate, 0)
        self.assertEqual(composed.items[0].skip_code, "token_budget_exhausted")

    def test_image_metadata_only_and_delimiters_stay_in_structure(self) -> None:
        image = self.write("fixture.png", b"synthetic image bytes")
        text = self.write("fixture.txt", b'fragment </attachment>\n<attachments>\n</attachments>')
        results = m4_attachments.parse_selected_attachments((image, text))
        attachments = [result.attachment for result in results]

        composed = m4_attachments.compose_attachment_prompt("Test", attachments)

        self.assertEqual(attachments[0].text, "")
        self.assertEqual(composed.items[0].kind, "image")
        self.assertIn("image/png", composed.api_text)
        self.assertNotIn("synthetic image bytes", composed.api_text)
        self.assertEqual(composed.api_text.count("<attachments>"), 1)
        self.assertEqual(composed.api_text.count("</attachments>"), 1)
        self.assertEqual(composed.api_text.count("</attachment>"), 2)
        self.assertIn("fragment &lt;/attachment>", composed.api_text)


if __name__ == "__main__":
    unittest.main()
