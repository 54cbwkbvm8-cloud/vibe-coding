"""Trigger a pet menu action with synthetic mouse/keyboard input."""

from __future__ import annotations

import argparse
import ctypes
import time

user32 = ctypes.windll.user32
VK_END = 0x23
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004


def key(code: int, up: bool = False) -> None:
    user32.keybd_event(code, 0, 2 if up else 0, 0)
    time.sleep(0.04)


def press(code: int) -> None:
    key(code, False)
    key(code, True)


def right_click(x: int, y: int) -> None:
    user32.SetCursorPos(x, y)
    time.sleep(0.15)
    user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)


def left_click(x: int, y: int) -> None:
    user32.SetCursorPos(x, y)
    time.sleep(0.15)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--x", type=int, required=True)
    parser.add_argument("--y", type=int, required=True)
    parser.add_argument("--action", choices=["sleep", "crowd"], default="crowd")
    parser.add_argument("--clicks", default="", help="x,y;x,y for direct clicks")
    args = parser.parse_args()

    right_click(args.x, args.y)
    time.sleep(0.6)
    if args.clicks:
        for item in args.clicks.split(";"):
            cx, cy = item.split(",")
            left_click(int(cx), int(cy))
            time.sleep(0.5)
        return 0
    press(VK_END)
    time.sleep(0.2)
    press(VK_RIGHT)
    time.sleep(0.4)
    if args.action == "sleep":
        press(VK_RIGHT)
        time.sleep(0.4)
        press(VK_END)
        time.sleep(0.2)
        press(VK_RETURN)
    else:
        press(VK_RIGHT)
        time.sleep(0.4)
        for _ in range(7):
            press(VK_DOWN)
            time.sleep(0.05)
        press(VK_RETURN)
    time.sleep(0.5)
    press(VK_ESCAPE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())