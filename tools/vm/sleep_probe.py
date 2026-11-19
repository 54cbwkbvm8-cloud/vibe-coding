"""Trigger the pet's sleep menu action and confirm it with pet.sleeping."""

from __future__ import annotations

import argparse
import ctypes
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.windll.user32
VK_END = 0x23
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_RETURN = 0x0D
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010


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


def main_window(pid: int):
    best = None
    best_area = 0

    @WNDENUMPROC
    def callback(hwnd, _):
        nonlocal best, best_area
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid:
            return True
        if not user32.IsWindowVisible(hwnd):
            return True
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        area = (rect.right - rect.left) * (rect.bottom - rect.top)
        if area > best_area:
            best, best_area = rect, area
        return True

    user32.EnumWindows(callback, 0)
    return best


def key(code: int) -> None:
    user32.keybd_event(code, 0, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(code, 0, 2, 0)
    time.sleep(0.05)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--token", default=None)
    parser.add_argument("--src", default=r"C:\Users\LOCAL_USER\work\merged\app\src")
    parser.add_argument("--out", default=r"C:\Users\LOCAL_USER\work\merged\docs\baseline\p2b\sleep-test9")
    args = parser.parse_args()
    sys.path.insert(0, args.src)
    from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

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
    client.call("event.subscribe", {"events": ["pet.sleeping"]})
    result = {"mode": "sleep"}

    rect = None
    window_deadline = time.monotonic() + 60
    while rect is None and time.monotonic() < window_deadline:
        rect = main_window(args.pid)
        if rect is None:
            print("WAIT_WINDOW", flush=True)
            time.sleep(2)
    if rect is None:
        result["error"] = "no_window"
        print(json.dumps(result), flush=True)
        return 2
    x = (rect.left + rect.right) // 2
    y = (rect.top + rect.bottom) // 2
    print(f"RECT {rect.left},{rect.top},{rect.right-rect.left},{rect.bottom-rect.top} CLICK {x},{y}", flush=True)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from shoot import capture
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    user32.SetCursorPos(x, y)
    time.sleep(0.2)
    user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
    time.sleep(0.8)
    capture(str(out / "menu.bmp"))
    key(VK_END)
    key(VK_RIGHT)
    time.sleep(0.5)
    key(VK_RIGHT)
    time.sleep(0.5)
    key(VK_END)
    time.sleep(0.2)
    key(VK_RETURN)
    time.sleep(0.6)
    capture(str(out / "after-menu.bmp"))

    started = time.monotonic()
    event = None
    while time.monotonic() - started < 6:
        try:
            message = client.receive(500)
        except TimeoutError:
            continue
        if message.get("kind") == "evt":
            event = message.get("name")
            if event == "pet.sleeping":
                break
    result["event"] = event
    result["elapsed_ms"] = round((time.monotonic() - started) * 1000)
    print(json.dumps(result), flush=True)
    client.close()
    return 0 if event == "pet.sleeping" else 1


if __name__ == "__main__":
    raise SystemExit(main())