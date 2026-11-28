"""Tests for themed message dialogs and their keyboard behavior."""
from pathlib import Path
import sys
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_quiz_overlay.ui.design.components import Dialog
from ai_quiz_overlay.ui.message_dialog import MessageDialog


class MessageDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_message_uses_shared_shell_and_literal_text(self) -> None:
        dialog = MessageDialog()
        dialog.setWindowTitle("<b>确认</b>")
        dialog.setText("<b>文件</b>")
        dialog.setInformativeText("说明")
        self.assertIsInstance(dialog, Dialog)
        for object_name, expected in (
            ("dialogTitle", "<b>确认</b>"),
            ("dialogBody", "<b>文件</b>"),
            ("messageDetails", "说明"),
        ):
            label = dialog.findChild(type(dialog.heading), object_name)
            self.assertEqual(label.textFormat(), Qt.TextFormat.PlainText)
            self.assertEqual(label.text(), expected)
        dialog.deleteLater()

    def test_enter_activates_default_button_and_escape_rejects(self) -> None:
        for key, expected_result in (
            (Qt.Key.Key_Return, MessageDialog.DialogCode.Accepted),
            (Qt.Key.Key_Escape, MessageDialog.DialogCode.Rejected),
        ):
            with self.subTest(key=key):
                dialog = MessageDialog()
                proceed = dialog.addButton("继续", MessageDialog.ButtonRole.AcceptRole)
                dialog.addButton("取消", MessageDialog.ButtonRole.RejectRole)
                dialog.setDefaultButton(proceed)
                dialog.show()
                QTest.keyClick(dialog, key)
                self.assertEqual(dialog.result(), expected_result)
                self.assertIs(dialog.clickedButton(), proceed if expected_result else None)
                dialog.deleteLater()
