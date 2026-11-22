"""P4 settings shell: nav/tabs, theme, pet page, click targets."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QScrollBar,
    QSlider,
    QTabBar,
    QWidget,
)

try:  # noqa: E402
    from .qt_cleanup import cleanup_qtwidgets
except ImportError:
    from qt_cleanup import cleanup_qtwidgets

from ai_quiz_overlay.config import AppConfig, load_config, save_config  # noqa: E402
from ai_quiz_overlay.ui.design.motion import MotionService  # noqa: E402
from ai_quiz_overlay.ui.main_window import MainWindow  # noqa: E402
from ai_quiz_overlay.ui.design.theme import TOKENS  # noqa: E402
from ai_quiz_overlay.ui.settings_panel import (  # noqa: E402
    PAGE_ACCESS,
    PAGE_PET,
    SettingsPanel,
    TAB_LABELS,
)


def _near(a, b, tolerance: int = 12) -> bool:
    return (abs(a.red() - b.red()) <= tolerance
            and abs(a.green() - b.green()) <= tolerance
            and abs(a.blue() - b.blue()) <= tolerance
            and abs(a.alpha() - b.alpha()) <= tolerance)


class SettingsRedesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_nav_has_seven_pages_and_long_labels(self) -> None:
        panel = SettingsPanel()
        self.assertEqual(panel.nav.count(), 7)
        self.assertEqual(panel.tabs.count(), 7)
        for index, label in enumerate(TAB_LABELS):
            self.assertEqual(panel.nav.item(index).text(), label)
            self.assertEqual(panel.tabs.tabText(index), label)
        panel.deleteLater()

    def test_theme_config_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            save_config(AppConfig(theme="dark", motion_mode="off"), path)
            loaded = load_config(path)
            self.assertEqual(loaded.theme, "dark")
            self.assertEqual(loaded.motion_mode, "off")

    def test_theme_selection_emits_preview(self) -> None:
        panel = SettingsPanel()
        emitted: list[str] = []
        panel.theme_preview.connect(emitted.append)
        panel.theme_segmented._group.button(1).click()
        self.assertEqual(emitted, ["dark"])
        panel.deleteLater()

    def test_motion_selection_and_values(self) -> None:
        panel = SettingsPanel()
        emitted: list[str] = []
        panel.motion_preview.connect(emitted.append)
        panel.motion_segmented._group.button(2).click()
        self.assertEqual(emitted, ["off"])
        self.assertEqual(panel.values().motion_mode, "off")
        panel.deleteLater()

    def test_emphasis_selection_and_values(self) -> None:
        panel = SettingsPanel()
        emitted: list[str] = []
        panel.emphasis_preview.connect(emitted.append)
        panel.emphasis_segmented._group.button(0).click()
        self.assertEqual(emitted, ["轻"])
        self.assertEqual(panel.values().control_emphasis, "轻")
        panel.set_values(AppConfig(control_emphasis="极淡"), None)
        self.assertEqual(panel.emphasis_segmented.current(), 2)
        self.assertEqual(panel.values().control_emphasis, "极淡")
        panel.deleteLater()

    def test_avatar_rows_preview_and_reset(self) -> None:
        import tempfile
        from pathlib import Path
        from PySide6.QtGui import QColor, QImage

        panel = SettingsPanel()
        self.assertEqual(
            set(panel.avatar_previews), {"user_avatar", "naiwa_avatar"})
        self.assertIn("线性人物", panel.avatar_status_labels[
            "user_avatar"].text())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "avatar.png"
            image = QImage(64, 64, QImage.Format.Format_ARGB32)
            image.fill(QColor("#c8a24a"))
            self.assertTrue(image.save(str(path), "PNG"))
            panel.set_asset_selected(
                "user_avatar", "avatar-user.png", str(path))
            self.assertIn("自定义", panel.avatar_status_labels[
                "user_avatar"].text())
            self.assertFalse(
                panel.avatar_previews["user_avatar"]._pixmap is None)
            panel.clear_asset("user_avatar")
            self.assertIn("线性人物", panel.avatar_status_labels[
                "user_avatar"].text())
        panel.deleteLater()

    def test_attachment_consent_group_and_revoke(self) -> None:
        panel = SettingsPanel()
        panel.set_attachment_consent(0)
        self.assertIn("尚未同意", panel.attachment_consent_label.text())
        self.assertFalse(panel.attachment_revoke_button.isEnabled())
        panel.set_attachment_consent(1)
        self.assertIn("已同意", panel.attachment_consent_label.text())
        self.assertTrue(panel.attachment_revoke_button.isEnabled())
        emitted: list[bool] = []
        panel.attachment_consent_revoked.connect(
            lambda: emitted.append(True))
        panel.attachment_revoke_button.click()
        self.assertEqual(emitted, [True])
        panel.attachment_token_spin.setValue(120000)
        self.assertEqual(panel.values().attachment_token_budget, 120000)
        panel.set_values(AppConfig(attachment_token_budget=64000), None)
        self.assertEqual(panel.attachment_token_spin.value(), 64000)
        panel.deleteLater()

    def test_pet_page_is_greyed_out_without_bridge(self) -> None:
        panel = SettingsPanel()
        panel._select_page(PAGE_PET)
        self.assertFalse(panel.pet_form.isEnabled())
        self.assertIn("未连接", panel.pet_hint.text())
        self.assertTrue(panel.pet_retry_button.isEnabled())
        panel.deleteLater()

    def test_pet_values_map_to_bridge_keys(self) -> None:
        panel = SettingsPanel()
        panel.pet_scale_slider.setValue(120)
        panel.pet_sound_checkbox.setChecked(False)
        panel.pet_volume_slider.setValue(0)
        panel.pet_mute_checkbox.setChecked(True)
        panel.pet_autohide_checkbox.setChecked(False)
        panel.pet_click_combo.setCurrentIndex(1)
        panel.pet_double_checkbox.setChecked(False)
        panel.pet_delay_slider.setValue(500)
        values = panel.pet_values()
        self.assertEqual(values["scale"], 120)
        self.assertFalse(values["sound"])
        self.assertEqual(values["volume"], 0)
        self.assertFalse(values["autohide"])
        self.assertFalse(values["click_chat"])
        self.assertFalse(values["double_click_actions"])
        self.assertEqual(values["click_delay_ms"], 500)
        panel.deleteLater()

    def test_settings_controls_meet_32_target(self) -> None:
        window = MainWindow()
        window.resize(1100, 760)
        window.show()
        window.show_settings_page()
        self.app.processEvents()
        panel = window.settings_panel
        for page in range(panel.page_stack.count()):
            panel._select_page(page)
            self.app.processEvents()
            for widget in panel.page_stack.currentWidget().findChildren(QWidget):
                if not isinstance(widget, (QAbstractButton, QLineEdit, QComboBox,
                                           QSlider, QPlainTextEdit, QListWidget,
                                           QTabBar)):
                    continue
                if isinstance(widget, QScrollBar):
                    continue
                if widget.objectName() == "largeSpinEditor":
                    continue  # the spin box wrapper is the 38 px target
                if isinstance(widget.parent(), (QComboBox, QAbstractSpinBox)):
                    continue  # the wrapper itself is the 32 px target
                if not widget.isVisible() or widget.width() < 2:
                    continue
                self.assertGreaterEqual(
                    widget.height(), 32,
                    f"{TAB_LABELS[page]} {type(widget).__name__} height")
        window.hide()
        window.deleteLater()

    def test_settings_keyboard_reaches_page_and_footer(self) -> None:
        window = MainWindow()
        window.resize(1100, 760)
        window.show()
        window.show_settings_page()
        self.app.processEvents()
        panel = window.settings_panel
        panel.nav.setFocus()
        self.app.processEvents()
        QTest.keyClick(panel.nav, Qt.Key.Key_Tab)
        self.app.processEvents()
        focus = self.app.focusWidget()
        self.assertIsNotNone(focus)
        self.assertIsNot(focus, panel.nav)
        self.assertTrue(panel.isAncestorOf(focus))
        panel.back_button.setFocus()
        QTest.keyClick(panel.back_button, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), panel.save_button)
        window.resize(700, 760)
        self.app.processEvents()
        panel.tabs.setFocus()
        QTest.keyClick(panel.tabs, Qt.Key.Key_Tab)
        self.app.processEvents()
        focus = self.app.focusWidget()
        self.assertIsNotNone(focus)
        self.assertTrue(panel.isAncestorOf(focus))
        window.hide()
        window.deleteLater()

    def test_settings_nav_backdrop_is_full_bleed_and_closed_narrow(self) -> None:
        window = MainWindow()
        window.resize(1100, 760)
        window.show()
        window.show_settings_page()
        MotionService.instance().finish_all()
        self.app.processEvents()
        panel = window.settings_panel
        image = window.grab().toImage()
        surface = QColor(TOKENS["light"]["surface"])
        # Left strip of the nav is the nav colour all the way down.
        for y in range(80, image.height() - 30, 40):
            self.assertTrue(_near(image.pixelColor(2, y), surface),
                            f"settings nav left y={y}")
        self.assertTrue(window._settings_backdrop.isVisible())
        self.assertEqual(panel.nav_panel.width(), 240)
        # No chat-margin strip may peek out at the top-left below the bar.
        self.assertTrue(_near(image.pixelColor(2, 82), surface),
                        "top-left strip is not the nav surface")
        footer = panel.findChild(QWidget, "settingsFooter")
        self.assertIsNotNone(footer)
        footer_rect = QRect(footer.mapTo(window, QPoint(0, 0)),
                            footer.size())
        self.assertGreaterEqual(footer_rect.right(), window.width() - 2)
        self.assertGreaterEqual(footer_rect.bottom(), window.height() - 2)
        window.resize(700, 760)
        MotionService.instance().finish_all()
        self.app.processEvents()
        self.assertFalse(window._settings_backdrop.isVisible())
        window.hide()
        window.deleteLater()

    def test_nav_indicator_lands_on_current_item_after_500_switches(self) -> None:
        import random
        panel = SettingsPanel()
        panel.resize(1100, 760)
        panel.show()
        self.app.processEvents()
        service = MotionService.instance()
        service.set_mode("on")
        service.use_test_clock(True)
        rng = random.Random(11)
        panel._syncing = True
        for _ in range(500):
            panel.nav.setCurrentRow(rng.randrange(panel.nav.count()))
            service.advance(rng.choice((0, 3, 17, 55)))
        service.finish_all()
        row = panel.nav.currentRow()
        self.assertAlmostEqual(panel.nav._indicator, float(row), places=3)
        panel.nav.viewport().repaint()
        target = panel.nav.visualItemRect(panel.nav.item(row))
        indicator = panel.nav.indicator_rect
        self.assertIsNotNone(indicator)
        self.assertAlmostEqual(indicator.top(), target.top() + 1, delta=1)
        self.assertAlmostEqual(indicator.height(), target.height() - 2, delta=1)
        self.assertAlmostEqual(indicator.width(), target.width() - 2, delta=1)
        panel._syncing = False
        panel.hide()
        panel.deleteLater()
        service.set_mode("system")

    def test_settings_footer_is_outside_the_page_scroll(self) -> None:
        panel = SettingsPanel()
        scroll = panel.scroll_areas[PAGE_ACCESS]
        self.assertFalse(scroll.isAncestorOf(panel.save_button))
        self.assertFalse(scroll.isAncestorOf(panel.back_button))
        panel.deleteLater()


if __name__ == "__main__":
    unittest.main()


def tearDownModule() -> None:
    cleanup_qtwidgets()
