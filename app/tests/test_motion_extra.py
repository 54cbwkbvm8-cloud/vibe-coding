"""Message enter, thinking dots, scroll button, page cross-fade, dialog scale."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMenu  # noqa: E402

try:  # noqa: E402
    from .qt_cleanup import cleanup_qtwidgets
except ImportError:
    from qt_cleanup import cleanup_qtwidgets

from ai_quiz_overlay.services.conversation_store import ConversationStore  # noqa: E402
from ai_quiz_overlay.ui.chat.message_view import (  # noqa: E402
    ChatMessageList,
    MessageBubble,
    ThinkingDots,
)
from ai_quiz_overlay.ui.chat.conversation_list import ConversationList  # noqa: E402
from ai_quiz_overlay.ui.chat.controls import StatusDot  # noqa: E402
from ai_quiz_overlay.ui.design.components import Dialog, Progress, Slider  # noqa: E402
from ai_quiz_overlay.ui.design.inputs import AnimatedComboBox  # noqa: E402
from ai_quiz_overlay.ui.design.popup_motion import install_popup_motion  # noqa: E402
from ai_quiz_overlay.ui.design.scrim import ModalScrim  # noqa: E402
from ai_quiz_overlay.ui.design.window_scale import animate_window_scale  # noqa: E402
from ai_quiz_overlay.ui.screenshot_preview import ScreenshotPreview  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402
from ai_quiz_overlay.ui.settings_panel import SettingsPanel  # noqa: E402


class MotionExtraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.service = MotionService.instance()
        self.service.set_mode("on")
        self.service.use_test_clock(True)
        self.service.finish_all()
        ThemeManager(self.app, "light").apply()

    def tearDown(self) -> None:
        self.service.finish_all()
        self.service.use_test_clock(False)

    def test_message_enters_with_opacity_and_offset(self) -> None:
        bubble = MessageBubble("user", "你好")
        bubble.show()
        self.app.processEvents()
        self.service.advance(40)
        self.assertGreater(bubble._enter_effect.opacity(), 0.0)
        self.assertLess(bubble._enter_effect.opacity(), 1.0)
        self.service.advance(200)
        self.assertIsNone(bubble.bubble.graphicsEffect())
        self.assertEqual(bubble.body.contentsMargins().top(),
                         bubble._base_margins.top())
        bubble.hide()
        bubble.deleteLater()

    def test_thinking_dots_stop_and_are_removed_on_first_chunk(self) -> None:
        bubble = MessageBubble("assistant", "")
        bubble.show()
        self.app.processEvents()
        dots = bubble._thinking
        self.assertIsInstance(dots, ThinkingDots)
        self.assertTrue(dots._timer.isActive())
        bubble.append_chunk("answer")
        self.assertIsNone(bubble._thinking)
        dots.hide()
        self.assertFalse(dots._timer.isActive())
        bubble.hide()
        bubble.deleteLater()

    def test_scroll_button_appears_above_bottom_and_scrolls(self) -> None:
        view = ChatMessageList()
        view.resize(600, 260)
        view.show()
        self.app.processEvents()
        for index in range(12):
            view.add_user(f"第 {index} 条消息")
        self.app.processEvents()
        self.service.finish_all()
        self.app.processEvents()
        bar = view.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(0)
        self.app.processEvents()
        self.service.finish_all()
        self.assertTrue(view.scroll_button.isVisible())
        view.scroll_button.click()
        self.service.finish_all()
        self.app.processEvents()
        self.service.finish_all()
        self.assertEqual(bar.value(), bar.maximum())
        self.assertFalse(view.scroll_button.isVisible())
        view.hide()
        view.deleteLater()

    def test_settings_page_crossfade_has_one_overlay_and_cleans_up(self) -> None:
        panel = SettingsPanel()
        panel.resize(1100, 760)
        panel.show()
        self.app.processEvents()
        panel._last_page_switch = 0.0
        panel._select_page(2)
        self.assertIsNotNone(panel._page_overlay)
        self.service.advance(100)
        panel._select_page(3)
        self.assertIsNotNone(panel._page_overlay)
        self.service.advance(300)
        self.assertIsNone(panel._page_overlay)
        panel.hide()
        panel.deleteLater()

    def test_main_settings_switch_crossfade(self) -> None:
        window = MainWindow(ConversationStore())
        window.resize(1000, 720)
        window.show()
        self.app.processEvents()
        window.show_settings_page()
        self.assertIsNotNone(window._page_overlay)
        self.service.finish_all()
        self.assertIsNone(window._page_overlay)
        window.show_chat_page()
        self.assertIsNotNone(window._page_overlay)
        self.service.finish_all()
        self.assertIsNone(window._page_overlay)
        window.hide()
        window.deleteLater()

    def test_window_scale_starts_at_98_and_settles(self) -> None:
        from PySide6.QtWidgets import QWidget
        from PySide6.QtGui import QImage
        widget = QWidget()
        widget.setGeometry(100, 100, 400, 300)
        base = widget.geometry()
        animate_window_scale(widget)
        self.service.advance(40)
        self.assertLess(widget.width(), base.width())
        self.assertGreater(widget.width(), round(base.width() * 0.97))
        self.service.finish_all()
        self.assertEqual(widget.geometry(), base)
        # Interruption leaves one keyed animation and still converges.
        animate_window_scale(widget)
        self.service.advance(30)
        animate_window_scale(widget)
        self.service.finish_all()
        self.assertEqual(widget.geometry(), base)
        widget.deleteLater()

    def test_modal_scrim_fades(self) -> None:
        from PySide6.QtWidgets import QWidget
        parent = QWidget()
        parent.resize(300, 200)
        parent.show()
        self.app.processEvents()
        scrim = ModalScrim(parent)
        scrim.show_fade()
        self.service.advance(30)
        image = scrim.grab().toImage()
        self.assertGreater(image.pixelColor(10, 10).alpha(), 0)
        self.service.advance(200)
        image = scrim.grab().toImage()
        self.assertGreater(image.pixelColor(10, 10).alpha(), 0)
        scrim.hide()
        parent.hide()
        scrim.deleteLater()
        parent.deleteLater()

    def test_compact_toggle_has_intermediate_height_and_can_reverse(self) -> None:
        window = MainWindow()
        window.resize(950, 650)
        window.show()
        self.app.processEvents()
        expanded = window.height()
        window.toggle_compact_mode()
        self.service.advance(45)
        intermediate = window.height()
        self.assertLess(intermediate, expanded)
        self.assertGreater(intermediate, 180)
        self.assertIsNotNone(window._compact_transition)
        window.toggle_compact_mode()
        self.assertEqual(window.height(), intermediate)
        self.service.advance(250)
        self.assertFalse(window.is_compact)
        self.assertEqual(window.height(), expanded)
        self.assertIsNone(window._compact_transition)
        window.hide()
        window.deleteLater()

    def test_sidebar_width_and_backdrop_retarget_together(self) -> None:
        window = MainWindow()
        window.resize(970, 650)
        window.show()
        self.app.processEvents()
        viewport = window._sidebar_viewport
        self.assertEqual(viewport.width(), 260)
        window._update_sidebar_width(0, animate=True)
        self.service.advance(45)
        width = viewport.width()
        self.assertGreater(width, 0)
        self.assertLess(width, 260)
        self.assertEqual(window.sidebar.width(), 260)
        self.assertEqual(window._sidebar_backdrop.width(), width + 12)
        window._update_sidebar_width(260, animate=True)
        self.assertEqual(viewport.width(), width)
        self.service.advance(250)
        self.assertEqual(viewport.width(), 260)
        window.hide()
        window.deleteLater()

    def test_sidebar_overlay_retargets_without_jumping(self) -> None:
        window = MainWindow()
        window.resize(680, 620)
        window.show()
        self.app.processEvents()
        window.toggle_sidebar()
        self.service.advance(45)
        x = window._overlay.x()
        self.assertLess(x, 0)
        self.assertGreater(x, -window._overlay.width())
        window.toggle_sidebar()
        self.assertEqual(window._overlay.x(), x)
        self.service.advance(250)
        self.assertFalse(window._overlay.isVisible())
        window.hide()
        window.deleteLater()

    def test_conversation_list_animates_added_and_removed_rows(self) -> None:
        widget = ConversationList()
        widget.resize(240, 250)
        widget.show()
        row_a = {"id": 1, "title": "示例一", "source": "搜题"}
        row_b = {"id": 2, "title": "示例二", "source": "搜题"}
        widget.set_conversations([row_a], 1)
        self.service.finish_all()
        original = widget.item(0)
        widget.set_conversations([dict(row_a)], 1)
        self.assertIs(widget.item(0), original)
        widget.set_conversations([row_b, row_a], 2)
        self.assertIsNotNone(widget._rows_overlay)
        self.service.advance(45)
        self.assertIsNotNone(widget._rows_overlay)
        widget.set_conversations([row_b], 2)
        self.assertIsNotNone(widget._rows_overlay)
        self.service.advance(250)
        self.assertIsNone(widget._rows_overlay)
        self.assertEqual(widget.count(), 1)
        widget.set_conversations([], None)
        self.assertIsNotNone(widget._rows_overlay)
        self.service.advance(250)
        self.assertIsNone(widget._rows_overlay)
        self.assertEqual(widget.count(), 0)
        widget.hide()
        widget.deleteLater()

    def test_slider_and_progress_tween_only_displayed_values(self) -> None:
        for widget in (Slider(), Progress()):
            with self.subTest(widget=type(widget).__name__):
                widget.setRange(0, 100)
                widget.setValue(0)
                widget.show()
                self.app.processEvents()
                widget.setValue(80)
                self.service.advance(50)
                intermediate = widget._display_value
                self.assertGreater(intermediate, 0.0)
                self.assertLess(intermediate, 80.0)
                self.assertEqual(widget.value(), 80)
                widget.setValue(25)
                self.assertEqual(widget._display_value, intermediate)
                self.service.advance(250)
                self.assertEqual(widget._display_value, 25.0)
                widget.hide()
                widget.deleteLater()

    def test_combo_popup_fade_finishes_and_can_be_dismissed(self) -> None:
        combo = AnimatedComboBox()
        combo.addItems(["浅色", "深色"])
        combo.show()
        combo.showPopup()
        popup = combo.view().window()
        self.assertTrue(popup.isVisible())
        self.assertLess(popup.windowOpacity(), 1.0)
        self.service.advance(250)
        self.assertEqual(popup.windowOpacity(), 1.0)
        combo.hidePopup()
        self.assertFalse(popup.isVisible())
        combo.showPopup()
        combo.hidePopup()
        self.service.advance(250)
        self.assertFalse(popup.isVisible())
        combo.hide()
        combo.deleteLater()

    def test_menus_and_tooltips_fade_and_cancel_cleanly(self) -> None:
        handler = install_popup_motion(self.app)
        widgets = (QMenu(), QLabel("提示", None, Qt.WindowType.ToolTip))
        widgets[0].addAction("示例")
        try:
            for widget in widgets:
                widget.show()
                self.assertLess(widget.windowOpacity(), 1.0)
                self.service.advance(45)
                self.assertGreater(widget.windowOpacity(), 0.0)
                self.assertLess(widget.windowOpacity(), 1.0)
                widget.hide()
                self.assertEqual(widget.windowOpacity(), 1.0)
                self.service.advance(250)
                self.assertFalse(widget.isVisible())
                widget.deleteLater()
        finally:
            self.app.removeEventFilter(handler)
            handler.deleteLater()

    def test_status_dot_timer_only_while_busy(self) -> None:
        dot = StatusDot()
        dot.show()
        self.app.processEvents()
        dot.set_state("thinking")
        self.assertTrue(dot._timer.isActive())
        dot.set_state("idle")
        self.assertFalse(dot._timer.isActive())
        dot.hide()
        dot.deleteLater()

    def test_screenshot_preview_fades_in(self) -> None:
        from PySide6.QtGui import QImage
        preview = ScreenshotPreview()
        image = QImage(20, 20, QImage.Format.Format_ARGB32)
        image.fill(0)
        preview.set_image(image)
        self.service.advance(30)
        self.assertGreater(preview._effect.opacity(), 0.0)
        self.service.advance(200)
        self.assertAlmostEqual(preview._effect.opacity(), 1.0, places=2)
        preview.hide()
        preview.deleteLater()

    def test_dialog_scales_from_96_percent(self) -> None:
        dialog = Dialog("标题", "正文")
        dialog.resize(520, 300)
        dialog.show()
        self.app.processEvents()
        base = dialog._dialog_base
        self.service.advance(40)
        self.assertLess(dialog.width(), base.width())
        self.service.advance(300)
        self.assertEqual(dialog.size(), base.size())
        dialog.hide()
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()


def tearDownModule() -> None:
    cleanup_qtwidgets()
