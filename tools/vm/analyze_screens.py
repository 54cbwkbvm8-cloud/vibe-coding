"""Pixel checks for acceptance screenshots.

Usage:
    python analyze_screens.py backdrop <png> [--color RRGGBB]
    python analyze_screens.py diff <before.png> <after.png>
    python analyze_screens.py region <png> <x> <y> <w> <h> [--color RRGGBB]
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter

from PIL import Image


def backdrop_color(image: Image.Image) -> tuple[int, int, int]:
    rgb = image.convert("RGB")
    w, h = rgb.size
    points = [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]
    counts = Counter(rgb.getpixel(p) for p in points)
    return counts.most_common(1)[0][0]


def cmd_backdrop(path: str, color: str | None) -> int:
    image = Image.open(path)
    detected = backdrop_color(image)
    expected = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) if color else detected
    rgb = image.convert("RGB")
    total = rgb.size[0] * rgb.size[1]
    same = sum(1 for p in rgb.getdata() if p == expected)
    print(f"size={rgb.size} corner={detected} expected={expected} match={same}/{total} ({same * 100.0 / total:.2f}%)")
    return 0 if same == total else 1


def cmd_diff(a: str, b: str) -> int:
    ia = Image.open(a).convert("RGB")
    ib = Image.open(b).convert("RGB")
    if ia.size != ib.size:
        print(f"size_mismatch {ia.size} {ib.size}")
        return 2
    diff = 0
    for pa, pb in zip(ia.getdata(), ib.getdata()):
        if pa != pb:
            diff += 1
    total = ia.size[0] * ia.size[1]
    print(f"different_pixels={diff}/{total} ({diff * 100.0 / total:.3f}%)")
    return 0 if diff else 0


def cmd_region(path: str, x: int, y: int, w: int, h: int, color: str | None) -> int:
    image = Image.open(path).convert("RGB")
    crop = image.crop((x, y, x + w, y + h))
    expected = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4)) if color else backdrop_color(image)
    total = crop.size[0] * crop.size[1]
    same = sum(1 for p in crop.getdata() if p == expected)
    print(f"region=({x},{y},{w},{h}) expected={expected} match={same}/{total} ({same * 100.0 / total:.2f}%)")
    return 0 if same == total else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["backdrop", "diff", "region"])
    parser.add_argument("args", nargs=argparse.REMAINDER)
    parser.add_argument("--color", default=None)
    ns = parser.parse_args()
    args = ns.args
    if ns.command == "backdrop":
        return cmd_backdrop(args[0], ns.color)
    if ns.command == "diff":
        return cmd_diff(args[0], args[1])
    if ns.command == "region":
        return cmd_region(args[0], int(args[1]), int(args[2]), int(args[3]), int(args[4]), ns.color)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())