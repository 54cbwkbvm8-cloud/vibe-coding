"""Render the production persona settings with a synthetic preference."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'app' / 'src'))

from ai_quiz_overlay.services.persona import PersonaConfig
from ai_quiz_overlay.ui.design.motion import MotionService
from ai_quiz_overlay.ui.design.theme_manager import ThemeManager
from ai_quiz_overlay.ui.main_window import MainWindow


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--theme', choices=('light', 'dark'), required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--height', type=int, default=660)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    app = QApplication([])
    app.setStyle('Fusion')
    ThemeManager(app, args.theme).apply()
    MotionService.instance().set_mode('off')
    window = MainWindow()
    window.set_theme_mode(args.theme)
    window.resize(960, args.height)
    window.show_settings_page()
    window.settings_panel.show_persona_page()
    window.settings_panel.set_persona_values(PersonaConfig(
        'light', 'classmate', '少用感叹号，并在合适的时候告诉我如何复核。',
    ))
    window.show()
    if not QTest.qWaitForWindowExposed(window):
        raise RuntimeError('The persona settings window did not become visible')
    window.settings_panel.persona_prompt.clearFocus()
    if not window.grab().save(str(args.out)):
        raise RuntimeError('Could not save the persona settings render')
    print(f'PASS persona settings {args.theme}, DPR {window.devicePixelRatioF():g}')
    window.prepare_exit()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
