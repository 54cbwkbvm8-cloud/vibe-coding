"""Minimal full-screen capture using GDI, no third-party libraries."""

from __future__ import annotations

import argparse
import ctypes
import struct
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

SRCCOPY = 0x00CC0020 | 0x40000000  # CAPTUREBLT keeps layered windows in the capture
BI_RGB = 0
DIB_RGB_COLORS = 0


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def capture(path: str) -> tuple[int, int]:
    width = user32.GetSystemMetrics(0)
    height = user32.GetSystemMetrics(1)
    screen = user32.GetDC(0)
    mem = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, width, height)
    old = gdi32.SelectObject(mem, bmp)
    gdi32.BitBlt(mem, 0, 0, width, height, screen, 0, 0, SRCCOPY)

    info = BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = BI_RGB

    stride = width * 4
    size = stride * height
    buffer = ctypes.create_string_buffer(size)
    gdi32.GetDIBits(mem, bmp, 0, height, buffer, ctypes.byref(info), DIB_RGB_COLORS)

    header_size = 14 + ctypes.sizeof(BITMAPINFOHEADER)
    with open(path, "wb") as handle:
        handle.write(b"BM")
        handle.write(struct.pack("<IHHI", header_size + size, 0, 0, header_size))
        handle.write(bytes(info.bmiHeader))
        handle.write(buffer.raw)

    gdi32.SelectObject(mem, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(0, screen)
    return width, height


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--delay", type=float, default=0.0)
    args = parser.parse_args()
    if args.delay:
        time.sleep(args.delay)
    width, height = capture(args.out)
    print(f"CAPTURED {width}x{height} {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())