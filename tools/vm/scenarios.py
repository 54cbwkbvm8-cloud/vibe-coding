"""Render bubble placement scenarios and capture screenshots.

Run inside the Windows VM with a solid-color backdrop already visible.
The pet must be running with --bridge; pass its pid and token.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.windll.user32
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010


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


def main_windows(pid: int) -> list[tuple[int, RECT]]:
    found: list[tuple[int, RECT]] = []

    @WNDENUMPROC
    def callback(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid or not user32.IsWindowVisible(hwnd):
            return True
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        if rect.right - rect.left > 40 and rect.bottom - rect.top > 40:
            found.append((hwnd, rect))
        return True

    user32.EnumWindows(callback, 0)
    return found


def move_window(hwnd: int, x: int, y: int) -> None:
    user32.SetWindowPos(hwnd, 0, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--out", required=True)
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--theme", default="light", choices=["light", "dark"])
    parser.add_argument("--no-shot", action="store_true", help="only set up the scene")
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    args = parser.parse_args()
    sys.path.insert(0, args.src)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient
    from shoot import capture

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    def connect() -> PetBridgeClient:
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
        return client

    client = connect()
    windows = main_windows(args.pid)
    if not windows:
        print("NO_PET_WINDOW", flush=True)
        return 2
    hwnd, rect = max(windows, key=lambda item: (item[1].right - item[1].left) * (item[1].bottom - item[1].top))
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    screen_w = user32.GetSystemMetrics(0)
    screen_h = user32.GetSystemMetrics(1)
    meta = {"scenario": args.scenario, "screen": [screen_w, screen_h], "pet": [width, height]}

    text = "奶蛙正在解释这一步：先看题目给出的条件，再决定用哪个公式。"
    blocks = [
        {"type": "p", "text": text},
        {"type": "code", "runs": [{"text": "x = (-b + sqrt(b*b - 4*a*c)) / (2*a)", "code": True}]},
        {"type": "p", "text": "代入后得到两个根，取符合题意的那一个。"},
    ]

    try:
        if args.scenario == "above":
            move_window(hwnd, (screen_w - width) // 2, screen_h - height - 120)
            time.sleep(0.4)
            client.call("bubble.show", {"blocks": blocks, "theme": args.theme})
            time.sleep(1.2)
            meta["anchor"] = [(screen_w - width) // 2, screen_h - height - 120]
        elif args.scenario == "below":
            move_window(hwnd, (screen_w - width) // 2, 80)
            time.sleep(0.4)
            client.call("bubble.show", {"blocks": blocks, "theme": args.theme})
            time.sleep(1.2)
            meta["anchor"] = [(screen_w - width) // 2, 80]
        elif args.scenario == "edge":
            move_window(hwnd, screen_w - width - 8, screen_h // 2 - height // 2)
            time.sleep(0.4)
            client.call("bubble.show", {"blocks": blocks, "theme": args.theme})
            time.sleep(1.2)
            meta["anchor"] = [screen_w - width - 8, screen_h // 2 - height // 2]
        elif args.scenario == "scale":
            client.call("pet.set", {"values": {"scale": 160}})
            time.sleep(0.6)
            windows = main_windows(args.pid)
            hwnd, rect = max(windows, key=lambda item: (item[1].right - item[1].left) * (item[1].bottom - item[1].top))
            width = rect.right - rect.left
            height = rect.bottom - rect.top
            move_window(hwnd, (screen_w - width) // 2, (screen_h - height) // 2)
            time.sleep(0.4)
            client.call("bubble.show", {"blocks": blocks, "theme": args.theme})
            time.sleep(1.2)
            meta["pet"] = [width, height]
        elif args.scenario == "long":
            move_window(hwnd, (screen_w - width) // 2, screen_h - height - 120)
            long_text = "这是一段用于测试截断的长文本，包含数字 1234567890 与公式 a^2+b^2=c^2。" * 1800
            long_text = long_text[:70000]
            client.call("bubble.show", {"blocks": [{"type": "p", "text": long_text}], "theme": args.theme})
            time.sleep(1.5)
            meta["anchor"] = [(screen_w - width) // 2, screen_h - height - 120]
        elif args.scenario == "streaming":
            move_window(hwnd, (screen_w - width) // 2, screen_h - height - 120)
            time.sleep(0.4)
            client.call("bubble.show", {"blocks": [{"type": "p", "text": "正在思考第一步……"}], "theme": args.theme})
            for i in range(4):
                time.sleep(0.3)
                client.call("bubble.append", {"blocks": [{"type": "p", "text": f"第 {i + 1} 步：整理已知条件并代入公式。"}]})
            time.sleep(0.8)
            meta["anchor"] = [(screen_w - width) // 2, screen_h - height - 120]
        else:
            print("UNKNOWN_SCENARIO", flush=True)
            return 2

        shot = out / f"{args.scenario}-{args.theme}.bmp"
        if args.no_shot:
            print("SCENE_READY " + args.scenario, flush=True)
            return 0
        capture(str(shot))
        # Also record every visible window rect so the analysis can crop.
        meta["windows"] = [
            {"rect": [r.left, r.top, r.right - r.left, r.bottom - r.top]}
            for _, r in main_windows(args.pid)
        ]
        (out / f"{args.scenario}-{args.theme}.json").write_text(json.dumps(meta), encoding="utf-8")
        print("SHOT " + str(shot), flush=True)
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())