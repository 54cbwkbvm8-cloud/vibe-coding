"""Build Qt stylesheets from the generated design tokens."""

from __future__ import annotations

from .theme import FONT_FAMILY, RADIUS, SPACE, TOKENS


def build_qss(mode: str) -> str:
    colors = TOKENS[mode]
    radius = RADIUS["control"]
    small = RADIUS["checkbox"]
    lg = RADIUS["container"]
    scroll = RADIUS["scrollbar"]
    half_indicator = RADIUS["control"] // 2
    slider_groove = RADIUS["scrollbar"] // 2
    slider_handle = RADIUS["control"] // 2
    return f"""
QWidget {{
    font-family: "{FONT_FAMILY}";
    font-size: 14px;
    color: {colors['text']};
    background: transparent;
}}
QMainWindow, QDialog, QWidget#Root {{
    background: {colors['bg']};
}}
QFrame#Card, QWidget#Card {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {lg}px;
}}
QLabel {{
    background: transparent;
}}
QLabel[muted="true"] {{
    color: {colors['textMuted']};
}}
QLabel[heading="true"] {{
    font-size: 20px;
    font-weight: 600;
}}
QLabel[subheading="true"] {{
    font-size: 16px;
    font-weight: 600;
}}
QPushButton {{
    background: {colors['surface']};
    color: {colors['text']};
    border: 1px solid {colors['border']};
    border-radius: {radius}px;
    min-height: 32px;
    min-width: 32px;
    padding: 0 {SPACE['lg']}px;
}}
QPushButton:hover {{
    background: {colors['surfaceAlt']};
    border-color: {colors['borderStrong']};
}}
QPushButton:pressed {{
    background: {colors['border']};
}}
QPushButton:disabled {{
    color: {colors['textDisabled']};
    border-color: {colors['border']};
}}
QPushButton:focus {{
    border: 2px solid {colors['focus']};
}}
QPushButton[role="primary"] {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QPushButton[role="primary"]:hover {{
    background: {colors['text']};
}}
QPushButton[role="primary"]:disabled {{
    background: {colors['surfaceAlt']};
    color: {colors['textDisabled']};
    border-color: {colors['border']};
}}
QPushButton[role="segment"] {{
    border-radius: {radius}px;
    border-right-width: 0;
}}
QPushButton[role="segment"]:checked {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QPushButton[role="segment"]:first {{
    border-right-width: 1px;
}}
QPushButton[role="ghost"] {{
    background: transparent;
    border-color: transparent;
}}
QPushButton[role="ghost"]:hover {{
    background: {colors['surfaceAlt']};
    border-color: {colors['border']};
}}
QPushButton[role="danger"] {{
    background: {colors['danger']};
    color: {colors['dangerText']};
    border-color: {colors['danger']};
}}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {radius}px;
    padding: 4px 8px;
    selection-background-color: {colors['accent']};
    selection-color: {colors['accentText']};
    min-height: 28px;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border: 2px solid {colors['focus']};
}}
QLineEdit:disabled, QTextEdit:disabled, QComboBox:disabled {{
    color: {colors['textDisabled']};
    background: {colors['surfaceAlt']};
}}
QComboBox QAbstractItemView {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    selection-background-color: {colors['surfaceAlt']};
    selection-color: {colors['text']};
}}
QCheckBox, QRadioButton {{
    spacing: 8px;
    background: transparent;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {colors['borderStrong']};
    background: {colors['surface']};
}}
QCheckBox::indicator {{ border-radius: {small}px; }}
QRadioButton::indicator {{ border-radius: {half_indicator}px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {colors['accent']};
    border-color: {colors['accent']};
}}
QCheckBox:focus, QRadioButton:focus {{
    border: 2px solid {colors['focus']};
    border-radius: {small}px;
}}
QProgressBar {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {scroll}px;
    height: 8px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {colors['accent']};
    border-radius: {scroll}px;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: {colors['border']};
    border-radius: {slider_groove}px;
}}
QSlider::handle:horizontal {{
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: {slider_handle}px;
    background: {colors['accent']};
}}
QSlider:focus {{
    border: 2px solid {colors['focus']};
}}
QListWidget, QTreeWidget, QTableWidget {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {radius}px;
}}
QListWidget::item, QTreeWidget::item {{
    padding: 6px 8px;
    border-radius: {radius}px;
}}
QListWidget::item:selected, QTreeWidget::item:selected {{
    background: {colors['accent']};
    color: {colors['accentText']};
}}
QListWidget::item:hover, QTreeWidget::item:hover {{
    background: {colors['surfaceAlt']};
}}
QTabBar::tab {{
    background: transparent;
    color: {colors['textMuted']};
    padding: 8px 12px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {colors['text']};
    border-bottom: 2px solid {colors['accent']};
}}
QTabBar::tab:hover {{
    color: {colors['text']};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {colors['borderStrong']};
    border-radius: {scroll}px;
    min-height: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0;
}}
QMenu {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 20px;
    border-radius: {radius}px;
}}
QMenu::item:selected {{
    background: {colors['surfaceAlt']};
}}
QToolTip {{
    background: {colors['surface']};
    color: {colors['text']};
    border: 1px solid {colors['border']};
    padding: 4px 8px;
}}
QFrame#Banner {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {lg}px;
}}
QFrame#Banner[level="error"] {{
    border-color: {colors['danger']};
}}
QFrame#Banner[level="error"] QLabel {{
    color: {colors['danger']};
}}
"""


def build_palette(mode: str):
    from PySide6.QtGui import QColor, QPalette

    colors = TOKENS[mode]
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(colors["bg"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(colors["surface"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(colors["surface"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(colors["accent"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(colors["accentText"]))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(colors["textMuted"]))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(colors["surface"]))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(colors["text"]))
    return palette