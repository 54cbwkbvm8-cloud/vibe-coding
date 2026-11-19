"""capture.hide pixel check: every pet window must be absent after the ack."""

from __future__ import annotations

import argparse
import ctypes
import json
import struct
import sys
import time
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.windll.user32


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.SetWindowPos.restype = wintypes.BOOL


def visible_windows(pid: int) -> list[list[int]]:
    found: list[list[int]] = []

    @WNDENUMPROC
    def callback(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid or not user32.IsWindowVisible(hwnd):
            return True
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w > 20 and h > 20:
            found.append([rect.left, rect.top, w, h])
        return True

    user32.EnumWindows(callback, 0)
    return found


def read_bmp(path: str):
    data = Path(path).read_bytes()
    offset = struct.unpack_from("<I", data, 10)[0]
    width = struct.unpack_from("<i", data, 18)[0]
    height = struct.unpack_from("<i", data, 22)[0]
    bpp = struct.unpack_from("<H", data, 28)[0] // 8
    top_down = height < 0
    height = abs(height)
    stride = width * bpp

    def pixel(x: int, y: int) -> tuple[int, int, int]:
        row = y if top_down else height - 1 - y
        i = offset + row * stride + x * bpp
        b, g, r = data[i], data[i + 1], data[i + 2]
        return (r, g, b)

    return width, height, pixel


def background_color(pixel, width: int, height: int) -> tuple[int, int, int]:
    points = [(2, 2), (width - 3, 2), (2, height - 3), (width - 3, height - 3)]
    colors = [pixel(x, y) for x, y in points]
    return max(set(colors), key=colors.count)


def region_match(pixel, rect: list[int], color) -> tuple[int, int, float]:
    x, y, w, h = rect
    total = 0
    same = 0
    for yy in range(y, y + h, 3):
        for xx in range(x, x + w, 3):
            total += 1
            if pixel(xx, yy) == color:
                same += 1
    return same, total, (same / total if total else 0.0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--wait-ms", type=int, default=12000)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()
    sys.path.insert(0, args.src)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient
    from shoot import capture

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result: dict = {}

    deadline = time.monotonic() + 20
    client = PetBridgeClient(expected_pid=args.pid)
    while True:
        try:
            client.connect(timeout_ms=1000)
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)
    client.handshake(token=args.token)
    try:
        blocks = [
            {"type": "p", "text": "截图前气泡内容，用来确认 hide 后不存在。"},
            {"type": "p", "text": "第二段文字。"},
        ]
        client.call("bubble.show", {"blocks": blocks, "theme": "light"})
        started = time.monotonic()
        while time.monotonic() - started < args.wait_ms / 1000:
            if len(visible_windows(args.pid)) >= 7:
                break
            time.sleep(0.5)
        windows_before = visible_windows(args.pid)
        result["windows_before"] = len(windows_before)
        before = out / "before.bmp"
        capture(str(before))

        ack = client.call("capture.hide", {})
        result["ack_ok"] = bool(ack.get("ok"))
        after = out / "after.bmp"
        capture(str(after))
        restored_shot = out / "restored.bmp"

        width, height, pixel_after = read_bmp(str(after))
        color = background_color(pixel_after, width, height)
        result["background"] = list(color)
        checks = []
        for rect in windows_before:
            same, total, ratio = region_match(pixel_after, rect, color)
            checks.append({"rect": rect, "match": same, "total": total, "ratio": round(ratio, 4)})
        result["after_checks"] = checks
        result["windows_after_hide"] = len(visible_windows(args.pid))

        client.call("capture.restore", {})
        time.sleep(1.0)
        capture(str(restored_shot))
        width2, height2, pixel_restored = read_bmp(str(restored_shot))
        color2 = background_color(pixel_restored, width2, height2)
        main = max(visible_windows(args.pid), key=lambda r: r[2] * r[3]) if visible_windows(args.pid) else None
        if main:
            same, total, ratio = region_match(pixel_restored, main, color2)
            result["restored_main"] = {"rect": main, "ratio": round(ratio, 4)}
        result["windows_after_restore"] = len(visible_windows(args.pid))
        (out / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result), flush=True)
        all_clear = all(c["ratio"] >= 0.999 for c in checks) and result["windows_after_hide"] == 0
        return 0 if all_clear else 1
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())