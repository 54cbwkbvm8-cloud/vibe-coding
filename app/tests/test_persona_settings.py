"""Settings page round-trip for persona preferences."""

from dataclasses import replace
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtWidgets import QApplication, QPushButton

from ai_quiz_overlay.config import AppConfig
from ai_quiz_overlay.services.persona import PersonaConfig
from ai_quiz_overlay.ui.settings_panel import PAGE_PERSONA, SettingsPanel


class PersonaSettingsTests(unittest.TestCase):
    def test_persona_page_loads_edits_and_restores_defaults(self):
        app = QApplication.instance() or QApplication([])
        panel = SettingsPanel()
        try:
            initial = PersonaConfig("off", "slow", "保留我的语气偏好。")
            panel.set_values(replace(AppConfig(), persona=initial), None)
            panel.show_persona_page()
            self.assertEqual(panel.tabs.currentIndex(), PAGE_PERSONA)
            self.assertEqual(panel.values().persona, initial)
            panel.persona_style.setCurrentIndex(panel.persona_style.findData("lab"))
            panel.persona_strength._group.button(2).click()
            panel.persona_prompt.setPlainText("用一行交代验证方式。")
            self.assertEqual(panel.values().persona, PersonaConfig("full", "lab", "用一行交代验证方式。"))
            panel.findChild(QPushButton, "personaResetButton").click()
            self.assertEqual(panel.values().persona, PersonaConfig())
        finally:
            panel.close()
            panel.deleteLater()
            app.processEvents()
