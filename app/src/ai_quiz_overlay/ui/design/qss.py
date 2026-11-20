"""Build Qt stylesheets from the generated design tokens."""

from __future__ import annotations

from .radius import BASE_RADIUS, radius_for_size
from .theme import FONT_FAMILY, RADIUS, SPACE, TOKENS


def build_qss(mode: str) -> str:
    colors = TOKENS[mode]
    base = BASE_RADIUS
    # Small painted elements: their own thickness caps the radius.
    check = int(RADIUS["checkbox"])  # user-approved functional exception
    radio = radius_for_size(16, 16)
    scroll = radius_for_size(6, 24)
    progress = radius_for_size(8, 8)
    slider_groove = radius_for_size(4, 4)
    slider_handle = radius_for_size(16, 16)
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
    border-radius: {base}px;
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
    border-radius: {base}px;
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
    border-radius: 0;
    border-right-width: 0;
}}
QPushButton[role="segment"][segmentPos="first"] {{
    border-top-left-radius: {base}px;
    border-bottom-left-radius: {base}px;
}}
QPushButton[role="segment"][segmentPos="last"] {{
    border-top-right-radius: {base}px;
    border-bottom-right-radius: {base}px;
    border-right-width: 1px;
}}
QPushButton[role="segment"][segmentPos="only"] {{
    border-radius: {base}px;
    border-right-width: 1px;
}}
QPushButton[role="segment"]:checked {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QToolButton {{
    border-radius: {base}px;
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
    border-radius: {base}px;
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
    border-radius: {base}px;
    selection-background-color: {colors['surfaceAlt']};
    selection-color: {colors['text']};
}}
QComboBox QAbstractItemView::item {{
    border-radius: {base}px;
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
QCheckBox::indicator {{ border-radius: {check}px; }}
QRadioButton::indicator {{ border-radius: {radio}px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {colors['accent']};
    border-color: {colors['accent']};
}}
QCheckBox:focus {{
    border: 2px solid {colors['focus']};
    border-radius: {check}px;
}}
QRadioButton:focus {{
    border: 2px solid {colors['focus']};
    border-radius: {radio}px;
}}
QProgressBar {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {progress}px;
    height: 8px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {colors['accent']};
    border-radius: {progress}px;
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
QSlider::groove:horizontal:disabled {{
    background: {colors['border']};
}}
QSlider::handle:horizontal:disabled {{
    background: {colors['textDisabled']};
}}
QLabel#settingsFieldLabel:disabled,
QWidget#petForm QLabel:disabled {{
    color: {colors['textDisabled']};
}}
QListWidget, QTreeWidget, QTableWidget {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QListWidget::item, QTreeWidget::item {{
    padding: 6px 8px;
    border-radius: {base}px;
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
    border-radius: {base}px;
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
    border-radius: {base}px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 20px;
    border-radius: {base}px;
}}
QMenu::item:selected {{
    background: {colors['surfaceAlt']};
}}
QToolTip {{
    background: {colors['surface']};
    color: {colors['text']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    padding: 4px 8px;
}}
QFrame#Banner {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QFrame#Banner[level="error"] {{
    border-color: {colors['danger']};
}}
QFrame#Banner[level="error"] QLabel {{
    color: {colors['danger']};
}}

QWidget#SettingsNavPanel {{
    background: transparent;
    border: none;
}}
QListWidget#SettingsNav {{
    background: transparent;
    border: none;
}}
QListWidget#SettingsNav::item {{
    border-radius: {base}px;
    padding: 0;
}}
QLabel#settingsTitle {{
    color: {colors['text']};
    font-size: 20px;
    font-weight: 600;
    padding: 0 0 6px 0;
}}
QWidget#settingsFooter {{
    background: {colors['surface']};
    border-top: 1px solid {colors['border']};
}}
QScrollArea#settingsScroll, QWidget#settingsContent,
QWidget#settingsPages, QScrollArea#settingsScroll > QWidget > QWidget,
QScrollArea#settingsScroll QWidget#qt_scrollarea_viewport {{
    background: transparent;
    border: none;
}}
QLabel#settingsGroupTitle {{
    color: {colors['text']};
    font-size: 16px;
    font-weight: 600;
}}
QLabel#settingsFieldLabel {{
    color: {colors['textMuted']};
    font-size: 12px;
}}
QLabel#settingsHint {{
    color: {colors['text']};
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    padding: 6px 8px;
    font-size: 12px;
}}
QLabel#settingsStatus {{
    color: {colors['textMuted']};
    padding: 4px 24px;
}}
QFrame#settingsDivider {{
    background: {colors['border']};
    border: none;
    max-height: 1px;
}}
QPushButton#selectionOption {{
    color: {colors['text']};
    text-align: left;
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    padding: 8px 10px;
    font-size: 12px;
}}
QPushButton#selectionOption:hover {{
    background: {colors['surfaceAlt']};
    border-color: {colors['borderStrong']};
}}
QPushButton#selectionOption:checked {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QPushButton#selectionOption:disabled {{
    color: {colors['textDisabled']};
    background: {colors['surfaceAlt']};
}}
QPushButton#sendButton {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border: 1px solid {colors['accent']};
}}
QPushButton#secondaryButton {{
    background: {colors['surface']};
    color: {colors['text']};
    border: 1px solid {colors['border']};
}}
QWidget#largeSpinBox {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QLineEdit#largeSpinEditor {{
    background: transparent;
    border: none;
    color: {colors['text']};
}}
QLineEdit#hotkeyRecorder, QLineEdit#browserAddress {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    color: {colors['text']};
    padding: 4px 8px;
}}
QToolButton#hotkeyResetButton {{
    color: {colors['text']};
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    padding: 4px 8px;
}}
QToolButton#hotkeyResetButton:hover {{
    background: {colors['border']};
}}
QTabBar#settingsTabs {{
    background: transparent;
}}
QTabBar#settingsTabs::tab {{
    min-height: 32px;
    background: {colors['surface']};
    color: {colors['textMuted']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    padding: 6px 10px;
    margin: 4px 3px;
}}
QTabBar#settingsTabs::tab:selected {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QTabBar#settingsTabs::tab:hover:!selected {{
    background: {colors['surfaceAlt']};
}}
QWidget#settingsPages QToolButton {{
    min-width: 32px;
    min-height: 32px;
}}
QWidget#settingsPages QComboBox,
QWidget#settingsPages QLineEdit,
QWidget#settingsPages QPlainTextEdit {{
    min-height: 32px;
}}
QWidget#settingsPages QSlider,
QWidget#settingsPages QSpinBox,
QWidget#settingsPages QDoubleSpinBox {{
    min-height: 32px;
}}
QWidget#screenshotPreview {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QLabel#screenshotThumbnail {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}

QWidget#ChatSidebar {{
    background: transparent;
    border: none;
}}

QWidget#ChatTopBar {{
    background: {colors['bg']};
}}
QWidget#ChatBody, QWidget#ChatMainColumn, QWidget#ChatPage,
QWidget#ChatMessageList, QWidget#ChatInputBar {{
    background: transparent;
}}

QListWidget#ConversationList {{
    background: transparent;
    border: none;
}}
QLabel#sessionTitle {{
    color: {colors['text']};
}}
QFrame#AssistantBubble {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QFrame#UserBubble {{
    background: {colors['accent']};
    border: 1px solid {colors['accent']};
    border-radius: {base}px;
}}
QFrame#ErrorBubble {{
    background: {colors['surface']};
    border: 1px solid {colors['danger']};
    border-radius: {base}px;
}}
QLabel#UserBubbleText {{
    color: {colors['accentText']};
}}
QLabel#ErrorBubbleText {{
    color: {colors['text']};
}}
QLabel#BubbleImage {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QToolButton#bubbleCopy {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {radius_for_size(22, 22)}px;
    color: {colors['textMuted']};
    padding: 1px 8px;
}}
QToolButton#bubbleCopy:hover {{
    background: {colors['border']};
    color: {colors['text']};
}}
QToolButton#sidebarClear {{
    background: transparent;
    border: none;
    color: {colors['textMuted']};
    padding: 1px 4px;
}}
QToolButton#sidebarClear:hover {{
    color: {colors['text']};
}}
QToolButton#officialRiskBadge {{
    color: {colors['text']};
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {radius_for_size(24, 24)}px;
    padding: 2px 8px;
    font-size: 11px;
}}
QWidget#settingsPages QToolButton {{
    min-width: 32px;
    min-height: 32px;
}}
QWidget#settingsPages QComboBox,
QWidget#settingsPages QLineEdit,
QWidget#settingsPages QPlainTextEdit {{
    min-height: 32px;
}}
QWidget#settingsPages QSlider,
QWidget#settingsPages QSpinBox,
QWidget#settingsPages QDoubleSpinBox {{
    min-height: 32px;
}}
QWidget#screenshotPreview {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QLabel#screenshotThumbnail {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QToolButton#deleteScreenshotButton {{
    color: {colors['danger']};
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {radius_for_size(24, 24)}px;
    padding: 3px 8px;
}}
QLabel#sectionLabel {{
    color: {colors['textMuted']};
    font-size: 12px;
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