"""Compose the soft-palette comparison sheets from rendered PNGs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter
from PySide6.QtWidgets import QApplication

PRESETS = (("qing", "轻"), ("gengqing", "更轻"), ("jidan", "极淡"))
STATES = (("default", "默认"), ("hover", "悬停"), ("pressed", "按下"),
          ("focus", "键盘聚焦"), ("attached", "有附件"))


def _fonts() -> None:
    for font in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
        if Path(font).exists():
            QFontDatabase.addApplicationFont(font)


def _load(path: Path) -> QImage:
    image = QImage(str(path))
    if image.isNull():
        raise SystemExit(f"missing render: {path}")
    return image


def _fit(image: QImage, width: int) -> QImage:
    return image.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)


def _sheet(width: int, height: int, theme: str) -> tuple[QImage, QPainter]:
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("#FFFFFF" if theme == "light" else "#111111"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    return image, painter


def _label(painter: QPainter, x: int, y: int, w: int, text: str,
           theme: str, size: int = 16, bold: bool = False) -> None:
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(size)
    font.setBold(bold)
    painter.setFont(font)
    painter.setPen(QColor("#171512" if theme == "light" else "#F4F1EB"))
    painter.drawText(QRect(x, y, w, size + 12),
                     Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                     text)


def compose_main(data: Path, theme: str, out: Path) -> None:
    column = 720
    gap = 18
    header = 44
    images = []
    for slug, label in PRESETS:
        images.append((label, _fit(_load(data / f"main-{slug}-{theme}.png"), column)))
    before = _fit(_load(data / f"main-before-{theme}.png"), column)
    settings = [("settings", _fit(
        _load(data / f"settings-{slug}-{theme}.png"), column))
        for slug, _ in PRESETS]
    settings_before = _fit(_load(data / f"settings-before-{theme}.png"), column)
    row_h = max(image.height() for _, image in images)
    settings_h = max([art.height() for _, art in settings] + [settings_before.height()])
    width = gap + (column + gap) * 4
    height = gap + header + row_h + gap * 2 + header + settings_h + gap
    image, painter = _sheet(width, height, theme)
    for index, (name, art) in enumerate(images + [("现在这版", before)]):
        x = gap + index * (column + gap)
        _label(painter, x, gap, column, f"{name}" + ("（候选）" if index < 3 else ""),
               theme, 18, True)
        painter.drawImage(x, gap + header, art)
    # Settings band
    y = gap + header + row_h + gap * 2
    for index, (_, art) in enumerate(settings):
        x = gap + index * (column + gap)
        _label(painter, x, y, column,
               f"设置 · 外观 · {PRESETS[index][1]}", theme, 16, True)
        painter.drawImage(x, y + header, art)
    x = gap + 3 * (column + gap)
    _label(painter, x, y, column, "设置 · 外观 · 现在这版", theme, 16, True)
    painter.drawImage(x, y + header, settings_before)
    painter.end()
    target = out / f"compare-main-settings-{theme}.png"
    image.save(str(target), "PNG")
    print("SAVED", target, flush=True)


def compose_composer(data: Path, theme: str, out: Path) -> None:
    column = 560
    gap = 16
    label_w = 110
    header = 40
    strips = {}
    for state, _ in STATES:
        for slug, _ in PRESETS:
            strips[(state, slug)] = _fit(
                _load(data / f"composer-{state}-{slug}-{theme}.png"), column)
    before = _fit(_load(data / f"composer-default-before-{theme}.png"), column)
    row_h = max(image.height() for image in strips.values())
    width = label_w + gap + (column + gap) * 4
    height = header + (row_h + gap) * len(STATES) + gap
    image, painter = _sheet(width, height, theme)
    for index, (_, name) in enumerate(PRESETS + (("before", "现在这版"),)):
        x = label_w + gap + index * (column + gap)
        _label(painter, x, gap, column, name, theme, 16, True)
    for row, (state, title) in enumerate(STATES):
        y = header + row * (row_h + gap)
        _label(painter, gap, y, label_w, title, theme, 14)
        for index, (slug, _) in enumerate(PRESETS):
            painter.drawImage(
                label_w + gap + index * (column + gap), y,
                strips[(state, slug)])
        if state == "default":
            painter.drawImage(label_w + gap + 3 * (column + gap), y, before)
    painter.end()
    target = out / f"compare-composer-{theme}.png"
    image.save(str(target), "PNG")
    print("SAVED", target, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True)
    parser.add_argument("--theme", choices=["light", "dark"], required=True)
    args = parser.parse_args()
    QApplication.instance() or QApplication([])
    _fonts()
    data = Path(args.dir)
    compose_main(data, args.theme, data)
    compose_composer(data, args.theme, data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())