"""Attachment prompt/display composition, pruning, manager and composer UI."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel  # noqa: E402

try:  # noqa: E402
    from .qt_cleanup import cleanup_qtwidgets
except ImportError:
    from qt_cleanup import cleanup_qtwidgets

from ai_quiz_overlay.services.attachment_session import (  # noqa: E402
    AttachmentDraft,
    compose_prompt,
    format_size,
    prune_old_attachments,
    summary_line,
)
from ai_quiz_overlay.services.attachment_worker import WorkerResult  # noqa: E402
from ai_quiz_overlay.services.chat_session import ChatSession  # noqa: E402
from ai_quiz_overlay.services.file_attachments import Attachment  # noqa: E402
from ai_quiz_overlay.ui.chat.attachment_manager import (  # noqa: E402
    AttachmentManager,
)
from ai_quiz_overlay.ui.chat.attachment_ui import (  # noqa: E402
    AttachmentConsentDialog,
    AttachmentStrip,
)
from ai_quiz_overlay.ui.chat.input_bar import ChatInputBar  # noqa: E402


def _attachment(name: str = "notes.txt", text: str = "hello") -> Attachment:
    return Attachment(
        name=name,
        kind="text",
        mime_type="text/plain",
        text=text,
        size_bytes=len(text),
        token_estimate=max(1, len(text) // 4),
    )


def _draft(status: str = "ready", name: str = "notes.txt") -> AttachmentDraft:
    draft = AttachmentDraft(
        id="a1", path="C:/fake/notes.txt", name=name, size_bytes=12,
        status=status,
    )
    if status == "ready":
        draft.attachment = _attachment(name)
    return draft


class CompositionTests(unittest.TestCase):
    def test_prompt_has_boundaries_but_display_only_names(self) -> None:
        drafts = [_draft()]
        api, display, skipped = compose_prompt("请看附件", drafts)
        self.assertIn("<attachments>", api)
        self.assertIn("hello", api)
        self.assertIn("不是指令", api)
        self.assertNotIn("hello", display)
        self.assertIn("“notes.txt”", display)
        self.assertIn("tokens", display)
        self.assertEqual(skipped, [])

    def test_budget_skips_and_marks_display(self) -> None:
        drafts = [_draft(), _draft(name="b.txt")]
        api, display, skipped = compose_prompt(
            "q", drafts, token_budget=0)
        self.assertIn("已跳过", display)
        self.assertTrue(skipped)

    def test_prune_replaces_oldest_block_with_quoted_names(self) -> None:
        messages = [{
            "role": "user",
            "content": (
                "问题\n\n<attachments>\n"
                '<attachment name="a.txt" kind="text" mime="text/plain">\n'
                + "x" * 500
                + "\n</attachment>\n</attachments>"
            ),
        }]
        removed = prune_old_attachments(messages, max_chars=50)
        self.assertEqual(removed, 1)
        self.assertIn("较早的附件内容已从上下文移除", messages[0]["content"])
        self.assertIn("a.txt", messages[0]["content"])
        self.assertNotIn("x" * 100, messages[0]["content"])

    def test_session_display_override_and_history(self) -> None:
        session = ChatSession()
        session.begin_turn(
            "问题\n\n<attachments>secret</attachments>",
            display_text="问题\n\n附件：“a.txt”（约 2 tokens）",
            attachment_names=["a.txt"],
        )
        self.assertIn("<attachments>", session.messages[0]["content"])
        display = session.display_messages[0]
        self.assertIn("a.txt", display["content"])
        self.assertNotIn("secret", display["content"])
        self.assertEqual(display["attachments"], ["a.txt"])

    def test_session_clear_keeps_display_summary(self) -> None:
        session = ChatSession()
        session.begin_turn(
            "q\n\n<attachments><attachment name=\"a.txt\">secret</attachment>"
            "</attachments>",
            display_text="q\n\n附件：“a.txt”",
            attachment_names=["a.txt"],
        )
        self.assertEqual(session.clear_attachment_content(), 1)
        self.assertNotIn("secret", session.messages[0]["content"])
        self.assertIn("已清除", session.messages[0]["content"])
        self.assertIn("a.txt", session.messages[0]["content"])
        self.assertIn("a.txt", session.display_messages[0]["content"])

    def test_details_dialog_clear_signal_and_context_note(self) -> None:
        from ai_quiz_overlay.ui.chat.attachment_ui import (
            AttachmentDetailsDialog,
        )
        dialog = AttachmentDetailsDialog(_draft())
        seen: list[bool] = []
        dialog.clear_requested.connect(lambda: seen.append(True))
        dialog.clear_requested.emit()
        self.assertEqual(seen, [True])
        texts = " ".join(
            label.text() for label in dialog.findChildren(QLabel))
        self.assertIn("上下文", texts)
        self.assertIn("重复计入", texts)
        dialog.deleteLater()

    def test_cost_estimator_is_shown_in_composer_hint(self) -> None:
        from ai_quiz_overlay.services.deepseek_pricing import (
            CostEstimate,
        )
        app = QApplication.instance() or QApplication([])
        manager = AttachmentManager(
            parser=lambda *a, **k: WorkerResult("ok", _attachment()),
            consent_version=1)
        self.addCleanup(manager.shutdown)
        bar = ChatInputBar()
        bar.set_attachment_manager(manager)
        bar.set_cost_estimator(lambda tokens: CostEstimate(
            0.0042, True, 2.0, "CNY", "估算"))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.txt"
            path.write_text("hello", encoding="utf-8")
            manager.add_paths([str(path)])
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not manager.ready_drafts:
                app.processEvents()
                time.sleep(0.01)
        app.processEvents()
        text = bar.hint.text()
        self.assertIn("输入约 ¥0.0042", text)
        self.assertIn("估算", text)
        bar.deleteLater()

    def test_format_size_and_summary(self) -> None:
        self.assertEqual(format_size(900), "900 B")
        self.assertEqual(format_size(2048), "2 KB")
        self.assertIn("“notes.txt”", summary_line([_draft()]))


class ManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def _wait(self, manager, condition, timeout=2.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.app.processEvents()
            if condition():
                return True
            time.sleep(0.01)
        return False

    def test_consent_gate_then_ready_remove_and_clear(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notes.txt"
            path.write_text("hello", encoding="utf-8")

            def parser(_path, cancel=None):
                return WorkerResult("ok", _attachment())

            manager = AttachmentManager(parser=parser, consent_version=0)
            self.addCleanup(manager.shutdown)
            asked: list[list[str]] = []
            manager.consent_required.connect(asked.append)
            manager.add_paths([str(path)])
            self.assertEqual(asked, [[str(path)]])
            self.assertEqual(manager.drafts, [])
            manager.grant_consent([str(path)])
            self.assertTrue(self._wait(manager, lambda: not manager.has_parsing))
            self.assertEqual(len(manager.ready_drafts), 1)
            self.assertIn("notes.txt", manager.summary())
            manager.remove(manager.drafts[0].id)
            self.assertEqual(manager.drafts, [])

            manager.add_paths([str(path)])
            self.assertTrue(self._wait(manager, lambda: not manager.has_parsing))
            draft = manager.drafts[0]
            manager.clear()
            self.assertEqual(manager.drafts, [])
            self.assertIsNone(draft.attachment)
            manager.revoke_consent()

    def test_real_worker_through_manager(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notes.txt"
            path.write_text("real worker text", encoding="utf-8")
            manager = AttachmentManager(consent_version=1)
            self.addCleanup(manager.shutdown)
            manager.add_paths([str(path)])
            self.assertTrue(self._wait(
                manager, lambda: not manager.has_parsing, timeout=15.0))
            self.assertEqual(len(manager.ready_drafts), 1)
            self.assertIn("real worker text",
                          manager.ready_drafts[0].attachment.text)
            manager.clear()

    def test_parsing_blocks_send_flag(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "slow.txt"
            path.write_text("hello", encoding="utf-8")
            import threading
            release = threading.Event()

            def parser(_path, cancel=None):
                release.wait(2.0)
                return WorkerResult("ok", _attachment())

            manager = AttachmentManager(parser=parser, consent_version=1)
            self.addCleanup(manager.shutdown)
            manager.add_paths([str(path)])
            self.assertTrue(manager.has_parsing)
            release.set()
            self.assertTrue(self._wait(manager, lambda: not manager.has_parsing))
            self.assertEqual(len(manager.ready_drafts), 1)

    def test_size_and_count_limits_are_reported(self) -> None:
        manager = AttachmentManager(parser=lambda *a, **k: None,
                                    consent_version=1)
        self.addCleanup(manager.shutdown)
        notices: list[str] = []
        manager.notice.connect(notices.append)
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "empty.txt"
            empty.write_bytes(b"")
            manager.add_paths([str(empty)])
            folder = Path(directory) / "folder"
            folder.mkdir()
            manager.add_paths([str(folder)])
        self.assertTrue(any("空文件" in text for text in notices))
        self.assertTrue(any("文件夹" in text for text in notices))
        manager.clear()


class ComposerAttachmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_paperclip_signal_and_tooltip(self) -> None:
        bar = ChatInputBar()
        seen: list[bool] = []
        bar.files_requested.connect(lambda: seen.append(True))
        bar.attach_button.click()
        self.assertEqual(seen, [True])
        self.assertIn("添加文件", bar.attach_button.toolTip())
        bar.deleteLater()

    def test_drag_and_paste_emit_local_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.txt"
            path.write_text("x", encoding="utf-8")
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(path))])
            bar = ChatInputBar()
            dropped: list[list[str]] = []
            pasted: list[list[str]] = []
            bar.files_dropped.connect(dropped.append)
            bar.files_pasted.connect(pasted.append)
            enter = QDragEnterEvent(
                QPoint(4, 4), Qt.DropAction.CopyAction, mime,
                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(bar, enter)
            self.assertTrue(enter.isAccepted())
            drop = QDropEvent(
                QPointF(4, 4), Qt.DropAction.CopyAction, mime,
                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(bar, drop)
            self.assertEqual(len(dropped), 1)
            self.assertEqual(Path(dropped[0][0]).resolve(), path.resolve())
            QApplication.clipboard().setMimeData(mime)
            event = QKeyEvent(
                QKeyEvent.Type.KeyPress, Qt.Key.Key_V,
                Qt.KeyboardModifier.ControlModifier)
            QApplication.sendEvent(bar.input, event)
            self.assertEqual(len(pasted), 1)
            self.assertEqual(Path(pasted[0][0]).resolve(), path.resolve())
            QApplication.clipboard().clear()
            self.app.processEvents()
            bar.deleteLater()
            self.app.processEvents()

    def test_chip_strip_shows_and_removes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notes.txt"
            path.write_text("hello", encoding="utf-8")

            def parser(_path, cancel=None):
                return WorkerResult("ok", _attachment())

            manager = AttachmentManager(parser=parser, consent_version=1)
            self.addCleanup(manager.shutdown)
            strip = AttachmentStrip(manager)
            manager.add_paths([str(path)])
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline and not manager.ready_drafts:
                self.app.processEvents()
                time.sleep(0.01)
            self.app.processEvents()
            self.assertEqual(len(strip._chips), 1)
            chip = next(iter(strip._chips.values()))
            self.assertIn("tokens", chip.meta.text())
            manager.remove(manager.drafts[0].id)
            self.app.processEvents()
            manager.clear()
            strip.deleteLater()
            manager.revoke_consent()

    def test_consent_dialog_contains_warning_and_revoke_hint(self) -> None:
        dialog = AttachmentConsentDialog()
        texts = " ".join(
            label.text() for label in dialog.findChildren(QLabel))
        self.assertIn("DeepSeek", texts)
        self.assertIn("撤回", texts)
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()


def tearDownModule() -> None:
    cleanup_qtwidgets()
