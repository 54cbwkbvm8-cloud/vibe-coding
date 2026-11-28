"""Build Qt stylesheets from the generated design tokens."""

from __future__ import annotations

from .radius import BASE_RADIUS, radius_for_size
from .theme import (
    FONT_FALLBACK,
    FONT_FAMILY,
    FONT_MONO,
    LAYOUT,
    RADIUS,
    SPACE,
    TOKENS,
    TYPE,
)


def _type(name: str) -> str:
    data = TYPE[name]
    return (
        f"font-size: {data['size']}px; "
        f"font-weight: {data['weight']}; "
        f"line-height: {data['lineHeight']}px;"
    )


def build_qss(mode: str, direction: str = "A") -> str:
    colors = TOKENS[mode]
    base = BASE_RADIUS
    check = radius_for_size(16, 16)
    radio = radius_for_size(16, 16)
    scroll = radius_for_size(10, 24)
    progress = radius_for_size(8, 8)
    slider_groove = radius_for_size(4, 4)
    slider_handle = radius_for_size(16, 16)
    inner = max(0, base - 4)
    # Direction B deliberately strengthens the same tokens; it is used only by
    # the A/B preview tooling, never by the shipped theme.
    control_border = (
        colors["controlBorder"] if direction == "A" else colors["controlBorderHover"]
    )
    hover_fill = colors["hover"] if direction == "A" else colors["pressed"]
    return f"""
QWidget {{
    font-family: "{FONT_FAMILY}", "{FONT_FALLBACK}";
    font-size: 14px;
    line-height: 22px;
    color: {colors['text']};
    background: transparent;
}}
QMainWindow, QWidget#Root {{
    background: {colors['bg']};
}}
QDialog {{
    background: {colors['surface']};
}}
QDialog#AppDialog {{
    background: transparent;
}}
QFrame#Card, QWidget#Card, QFrame#SettingsCard {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QFrame#SettingsRow {{
    background: transparent;
    border: none;
}}
QFrame#settingsRowDivider {{
    background: {colors['borderSubtle']};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}
QLabel {{
    background: transparent;
}}
QLabel#pageTitle {{
    color: {colors['text']};
    {_type('pageTitle')}
}}
QLabel#pageSubtitle {{
    color: {colors['textMuted']};
    {_type('pageSubtitle')}
}}
QLabel#groupTitle, QLabel#settingsGroupTitle {{
    color: {colors['text']};
    {_type('groupTitle')}
}}
QLabel#rowTitle, QLabel#settingsFieldLabel {{
    color: {colors['text']};
    {_type('rowTitle')}
}}
QLabel#rowDescription, QLabel#settingsHint {{
    color: {colors['textMuted']};
    {_type('body')}
}}
QLabel#rowTitle:disabled, QLabel#settingsFieldLabel:disabled,
QLabel#rowDescription:disabled, QLabel#settingsHint:disabled {{
    color: {colors['textDisabled']};
}}
QLabel#settingsHint {{
    padding: 0;
}}
QLabel#settingsStatus {{
    color: {colors['textMuted']};
    {_type('body')}
    padding: 4px 0;
}}
QLabel#settingsWarning {{
    color: {colors['textMuted']};
    {_type('body')}
}}
QLabel#hotkeyAvailability {{
    color: {colors['textMuted']};
    {_type('body')}
}}
QLabel#hotkeyError {{
    color: {colors['text']};
    {_type('body')}
    font-weight: 600;
}}
QLabel[muted="true"] {{
    color: {colors['textMuted']};
}}
QLabel[heading="true"] {{
    {_type('pageTitle')}
}}
QLabel[subheading="true"] {{
    {_type('groupTitle')}
}}
QPushButton, QToolButton {{
    background: {colors['control']};
    color: {colors['text']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    min-height: 32px;
    min-width: 32px;
    padding: 0 {SPACE['md']}px;
}}
QPushButton:hover, QToolButton:hover {{
    background: {hover_fill};
    border-color: {control_border};
}}
QPushButton:pressed, QToolButton:pressed {{
    background: {colors['pressed']};
    border-color: {control_border};
}}
QPushButton:disabled, QToolButton:disabled {{
    color: {colors['textDisabled']};
    background: {colors['controlDisabled']};
    border-color: {colors['borderSubtle']};
}}
QPushButton:focus, QToolButton:focus {{
    border: 2px solid {colors['focus']};
}}
QPushButton[role="primary"], QPushButton#sendButton {{
    background: {colors['accentStrong']};
    color: {colors['accentText']};
    border-color: {colors['accentStrong']};
}}
QPushButton[role="primary"]:hover, QPushButton#sendButton:hover {{
    background: {colors['accentHover']};
    border-color: {colors['accentHover']};
}}
QPushButton[role="primary"]:pressed, QPushButton#sendButton:pressed {{
    background: {colors['accentPressed']};
    border-color: {colors['accentPressed']};
}}
QPushButton[role="primary"]:disabled, QPushButton#sendButton:disabled {{
    background: {colors['controlDisabled']};
    color: {colors['textDisabled']};
    border-color: {colors['borderSubtle']};
}}
QPushButton[role="danger"] {{
    background: {colors['danger']};
    color: {colors['dangerText']};
    border-color: {colors['danger']};
}}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {{
    background: {colors['field']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    padding: 4px 10px;
    selection-background-color: {colors['accent']};
    selection-color: {colors['accentText']};
    min-height: 32px;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{
    border: 1px solid {colors['controlBorderHover']};
}}
QLineEdit[keyboardFocus="true"], QTextEdit[keyboardFocus="true"],
QPlainTextEdit[keyboardFocus="true"], QComboBox[keyboardFocus="true"] {{
    border: 2px solid {colors['focus']};
}}
/* Animated inputs paint their own tweened surface; Qt paints only the text. */
AnimatedLineEdit, AnimatedTextEdit, AnimatedPlainTextEdit, AnimatedComboBox,
AnimatedLineEdit:focus, AnimatedTextEdit:focus,
AnimatedPlainTextEdit:focus, AnimatedComboBox:focus,
AnimatedLineEdit:disabled, AnimatedTextEdit:disabled,
AnimatedPlainTextEdit:disabled, AnimatedComboBox:disabled,
AnimatedLineEdit[keyboardFocus="true"], AnimatedTextEdit[keyboardFocus="true"],
AnimatedPlainTextEdit[keyboardFocus="true"],
AnimatedComboBox[keyboardFocus="true"] {{
    background: transparent;
    border: none;
}}
AnimatedLineEdit, AnimatedComboBox {{
    padding: 4px 10px;
    min-height: 32px;
}}
AnimatedTextEdit, AnimatedPlainTextEdit {{
    padding: 0;
}}
QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
QComboBox:disabled {{
    color: {colors['textDisabled']};
    background: {colors['controlDisabled']};
    border-color: {colors['borderSubtle']};
}}
QComboBox QAbstractItemView {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    selection-background-color: {colors['hover']};
    selection-color: {colors['text']};
    padding: 4px;
}}
QComboBox QAbstractItemView::item {{
    border-radius: {inner}px;
    min-height: 32px;
}}
QCheckBox, QRadioButton {{
    spacing: 8px;
    background: transparent;
    min-height: 32px;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {control_border};
    background: {colors['control']};
    border-radius: {check}px;
}}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {colors['accent']};
    border-color: {colors['accent']};
}}
QCheckBox:focus, QRadioButton:focus {{
    border: 2px solid {colors['focus']};
    border-radius: {check}px;
}}
QProgressBar {{
    background: {colors['well']};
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
    border: 1px solid {colors['accent']};
}}
QSlider::handle:horizontal:hover {{
    background: {colors['accentHover']};
}}
QSlider::groove:horizontal:disabled {{
    background: {colors['borderSubtle']};
}}
QSlider::handle:horizontal:disabled {{
    background: {colors['textDisabled']};
    border-color: {colors['textDisabled']};
}}
QListWidget, QTreeWidget, QTableWidget {{
    background: transparent;
    border: none;
}}
QListWidget::item, QTreeWidget::item {{
    padding: 0;
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: {colors['control']};
    color: {colors['textMuted']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    min-height: 32px;
    padding: 6px 12px;
    margin: 2px 4px;
}}
QTabBar::tab:selected {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QTabBar::tab:hover:!selected {{
    background: {hover_fill};
    color: {colors['text']};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px 0;
}}
QScrollBar::handle:vertical {{
    background: {colors['borderStrong']};
    border-radius: {scroll}px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {colors['textMuted']};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0;
    width: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 0 4px;
}}
QScrollBar::handle:horizontal {{
    background: {colors['borderStrong']};
    border-radius: {scroll}px;
    min-width: 24px;
}}
QMenu {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    padding: 6px;
}}
QMenu::item {{
    padding: 8px 18px;
    border-radius: {inner}px;
    min-height: 24px;
}}
QMenu::item:selected {{
    background: {colors['hover']};
}}
QMenu#TrayMenu {{
    border-color: {colors['controlBorder']};
}}
QMenu#TrayMenu::item {{
    padding: 4px 16px 4px 12px;
    min-height: 28px;
    margin: 2px;
}}
QMenu#TrayMenu::item:selected {{
    background: {colors['controlHover']};
    color: {colors['text']};
}}
QMenu#TrayMenu::item:disabled {{
    color: {colors['textDisabled']};
}}
QMenu#TrayMenu::separator {{
    height: 1px;
    margin: 4px 10px;
    background: {colors['borderSubtle']};
}}
QToolTip {{
    background: {colors['surface']};
    color: {colors['text']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
    min-height: 24px;
    padding: 2px 8px;
}}
QLabel#emptyGreeting {{
    color: {colors['text']};
    font-size: 24px;
    font-weight: 600;
    line-height: 32px;
}}
QLabel#emptySubtitle {{
    color: {colors['textMuted']};
    font-size: 14px;
    line-height: 22px;
}}
QPushButton#emptyChip {{
    background: {colors['surface']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    color: {colors['text']};
    font-size: 13px;
    padding: 6px 14px;
    min-height: 36px;
}}
QPushButton#emptyChip:hover {{
    background: {colors['hover']};
}}
QFrame#AttachmentChip {{
    background: {colors['surfaceAlt']};
    border: 1px solid {colors['controlBorder']};
    border-radius: {inner}px;
}}
QFrame#AttachmentChip:hover {{
    background: {colors['controlHover']};
    border-color: {colors['controlBorderHover']};
}}
QFrame#AttachmentChip[state="error"] {{
    border: 2px solid {colors['accent']};
}}
QLabel#AttachmentBadge {{
    color: {colors['textMuted']};
    font-size: 11px;
    font-weight: 600;
    min-width: 24px;
}}
QLabel#AttachmentBadge[state="error"] {{
    color: {colors['text']};
    font-weight: 700;
}}
QLabel#AttachmentName {{
    color: {colors['text']};
    font-size: 12px;
}}
QToolButton#attachmentClose {{
    background: transparent;
    border: none;
    border-radius: {slider_handle}px;
    color: {colors['textMuted']};
    min-width: 24px;
    min-height: 24px;
    font-size: 14px;
}}
QToolButton#scrollBottom {{
    background: {colors['surface']};
    border: 1px solid {colors['controlBorder']};
    border-radius: {slider_handle}px;
    color: {colors['text']};
    font-size: 16px;
    min-width: 34px;
    min-height: 34px;
}}
QToolButton#scrollBottom:hover {{
    background: {colors['controlHover']};
    border-color: {colors['controlBorderHover']};
}}
QToolButton#attachmentClose:hover {{
    background: {colors['controlPressed']};
    color: {colors['text']};
}}
QFrame#CodeBlock {{
    background: {colors['well']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QFrame#CodeHeader {{
    background: transparent;
    border: none;
    border-bottom: 1px solid {colors['border']};
}}
QLabel#CodeBody {{
    color: {colors['text']};
    font-family: "{FONT_MONO}", "Consolas";
    font-size: 12px;
    line-height: 20px;
    padding: 10px 12px;
}}
QLabel#CodeLanguage {{
    color: {colors['textMuted']};
    font-family: "{FONT_MONO}", "Consolas";
    font-size: 12px;
    font-weight: 600;
}}
QToolButton#codeCopyButton {{
    background: transparent;
    border: none;
    color: {colors['textMuted']};
    padding: 2px 8px;
    min-height: 28px;
}}
QToolButton#codeCopyButton:hover {{
    color: {colors['text']};
    background: {colors['hover']};
    border-radius: {radius_for_size(28, 28)}px;
}}
QFrame#AssistantStream {{
    background: transparent;
    border: none;
}}
QFrame#Composer {{
    background: {colors['field']};
    border: 1px solid {control_border};
    border-radius: {base}px;
}}
QPlainTextEdit#composerInput {{
    background: transparent;
    border: none;
    padding: 2px 2px;
    font-size: 14px;
    line-height: 24px;
}}
QPlainTextEdit#composerInput:focus {{
    border: none;
}}
QFrame#Banner {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QFrame#Banner[well="true"] {{
    background: {colors['well']};
    border: none;
}}
QFrame#Banner QLabel {{
    color: {colors['text']};
    {_type('body')}
}}
QWidget#SettingsNavPanel {{
    background: transparent;
    border: none;
}}
QWidget#SettingsNavBackdrop {{
    background: transparent;
}}
QListWidget#SettingsNav {{
    background: transparent;
    border: none;
}}
QLabel#settingsTitle {{
    color: {colors['text']};
    {_type('pageTitle')}
    padding: 0 0 8px 0;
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
QPushButton#selectionOption {{
    color: {colors['text']};
    text-align: left;
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    padding: 10px 14px;
    font-size: 14px;
    font-weight: 500;
}}
QPushButton#selectionOption:hover {{
    background: {hover_fill};
    border-color: {control_border};
}}
QPushButton#selectionOption:checked {{
    background: {colors['accent']};
    color: {colors['accentText']};
    border-color: {colors['accent']};
}}
QPushButton#selectionOption:disabled {{
    color: {colors['textDisabled']};
    background: {colors['controlDisabled']};
    border-color: {colors['borderSubtle']};
}}
QWidget#largeSpinBox {{
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {base}px;
}}
QLineEdit#largeSpinEditor {{
    background: transparent;
    border: none;
    color: {colors['text']};
    padding: 0;
}}
QLineEdit#hotkeyRecorder, QLineEdit#browserAddress {{
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    color: {colors['text']};
    padding: 4px 10px;
}}
QToolButton#hotkeyResetButton, QToolButton#secondaryButton {{
    color: {colors['text']};
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    padding: 0 12px;
}}
QToolButton#hotkeyResetButton:hover, QToolButton#secondaryButton:hover {{
    background: {hover_fill};
}}
QWidget#settingsPages QToolButton {{
    min-width: 32px;
    min-height: 32px;
}}
QWidget#settingsPages QComboBox,
QWidget#settingsPages QLineEdit,
QWidget#settingsPages QPlainTextEdit,
QWidget#settingsPages QSlider,
QWidget#settingsPages QSpinBox,
QWidget#settingsPages QDoubleSpinBox {{
    min-height: 32px;
}}
QWidget#screenshotPreview {{
    background: {colors['well']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QLabel#screenshotThumbnail {{
    background: {colors['control']};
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
QListWidget#ConversationList::item:selected {{
    background: transparent;
}}
QLabel#sessionTitle {{
    color: {colors['text']};
    font-size: 15px;
    font-weight: 600;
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
    border: 1px solid {colors['borderStrong']};
    border-radius: {base}px;
}}
QLabel#UserBubbleText {{
    color: {colors['accentText']};
}}
QLabel#ErrorBubbleText {{
    color: {colors['text']};
}}
QLabel#BubbleImage {{
    background: {colors['well']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QToolButton#bubbleCopy {{
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {radius_for_size(22, 22)}px;
    color: {colors['textMuted']};
    padding: 1px 8px;
}}
QToolButton#bubbleCopy:hover {{
    background: {hover_fill};
    color: {colors['text']};
}}
QToolButton#sidebarClear {{
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {radius_for_size(24, 24)}px;
    color: {colors['textMuted']};
    padding: 0 6px;
    min-width: 32px;
    min-height: 24px;
    max-height: 24px;
    font-size: 12px;
}}
QToolButton#sidebarClear:hover {{
    background: {hover_fill};
    color: {colors['text']};
}}
QToolButton#officialRiskBadge {{
    color: {colors['text']};
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {radius_for_size(24, 24)}px;
    padding: 2px 8px;
    font-size: 11px;
}}
QToolButton#deleteScreenshotButton {{
    color: {colors['text']};
    background: {colors['control']};
    border: 1px solid {control_border};
    border-radius: {radius_for_size(24, 24)}px;
    padding: 3px 8px;
}}
QLabel#sectionLabel {{
    color: {colors['textMuted']};
    font-size: 12px;
}}
QLabel#dialogTitle {{
    color: {colors['text']};
    font-size: 16px;
    font-weight: 600;
}}
QLabel#dialogBody, QLabel#messageDetails {{
    color: {colors['text']};
    font-size: 13px;
    font-weight: 400;
}}
QLabel#dialogBody[muted="true"], QLabel#messageDetails {{
    color: {colors['textMuted']};
}}
QLabel#screenPreviewImage {{
    background: {colors['well']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QPlainTextEdit#screenPromptEdit {{
    background: {colors['field']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    padding: 8px 10px;
}}
QLabel#listeningLabel {{
    color: {colors['textMuted']};
    font-size: 12px;
}}
QLineEdit#compactInput {{
    background: {colors['field']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    padding: 4px 10px;
}}
QDialog#officialRiskDialog {{
    background: {colors['surface']};
}}
QScrollArea#officialRiskScroll {{
    background: transparent;
    border: none;
}}
QWidget#officialRiskSection {{
    background: {colors['surface']};
    border: 1px solid {colors['border']};
    border-radius: {base}px;
}}
QLabel#officialRiskTitle {{
    color: {colors['text']};
    font-size: 22px;
    font-weight: 600;
}}
QLabel#officialRiskHeading {{
    color: {colors['text']};
    font-size: 14px;
    font-weight: 600;
}}
QLabel#officialRiskBody {{
    color: {colors['textMuted']};
    font-size: 13px;
}}
QLabel#officialRiskSource, QLabel#officialRiskCountdown {{
    color: {colors['textMuted']};
    font-size: 12px;
}}
QLabel#officialRiskPrompt {{
    color: {colors['text']};
    font-size: 13px;
}}
QLineEdit#officialRiskConfirmEdit {{
    background: {colors['field']};
    border: 1px solid {control_border};
    border-radius: {base}px;
    padding: 4px 10px;
}}
QFrame#settingsDivider {{
    background: {colors['borderSubtle']};
    max-height: 1px;
}}
QLabel#settingsGroupTitle {{
    color: {colors['text']};
    font-size: 14px;
    font-weight: 600;
}}
QLabel#settingsHint {{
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
    palette.setColor(QPalette.ColorRole.Base, QColor(colors["surfaceAlt"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(colors["surfaceAlt"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(colors["accent"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(colors["accentText"]))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(colors["textMuted"]))
    palette.setColor(QPalette.ColorRole.Link, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.LinkVisited, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(colors["surface"]))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(colors["text"]))
    disabled = QPalette.ColorGroup.Disabled
    palette.setColor(disabled, QPalette.ColorRole.Text, QColor(colors["textDisabled"]))
    palette.setColor(disabled, QPalette.ColorRole.ButtonText,
                     QColor(colors["textDisabled"]))
    palette.setColor(disabled, QPalette.ColorRole.WindowText,
                     QColor(colors["textDisabled"]))
    return palette
