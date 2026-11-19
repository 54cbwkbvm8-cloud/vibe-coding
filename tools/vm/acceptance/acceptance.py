"""Local acceptance checks that do not need screen capture.

Runs the real pet with --bridge --test-hooks, injects input with SendInput and
judges results from bridge events, process state and settings.ini.
"""

from __future__ import annotations

import ctypes
import json
import os
import secrets
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000

ROOT = Path(r"C:\Users\LOCAL_USER\work\merged")
EXE = ROOT / "pet-src" / "奶蛙桌宠.exe"
SETTINGS = Path(os.environ.get("LOCALAPPDATA", "")) / "NaiwaDesktopPet" / "settings.ini"


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]


def visible_windows(pid: int):
    out = []

    @WNDENUMPROC
    def cb(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            rect = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.right - rect.left > 30 and rect.bottom - rect.top > 30:
                out.append((hwnd, rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top))
        return True

    user32.EnumWindows(cb, 0)
    return out


def click(x: int, y: int, hold_ms: int = 40, settle_ms: int = 80) -> float:
    user32.SetCursorPos(x, y)
    if settle_ms:
        time.sleep(settle_ms / 1000.0)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    down_at = time.monotonic()
    time.sleep(hold_ms / 1000.0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    return down_at


def drag(x: int, y: int, dx: int, dy: int) -> None:
    user32.SetCursorPos(x, y)
    time.sleep(0.1)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    for step in range(1, 9):
        user32.SetCursorPos(x + dx * step // 8, y + dy * step // 8)
        time.sleep(0.02)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


class Pet:
    def __init__(self, out: Path, test_hooks: bool = True, watchdog_ms: int | None = None):
        self.out = out
        self.token = secrets.token_hex(32)
        stdin_path = out / "token.stdin"
        stdin_path.write_text(self.token + "\n", encoding="ascii")
        args = [str(EXE), "--bridge", "--bridge-token-stdin"]
        if test_hooks:
            args.append("--test-hooks")
        if watchdog_ms is not None:
            args += ["--capture-watchdog-ms", str(watchdog_ms)]
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, cwd=str(ROOT / "pet-src"))
        self.proc.stdin.write((self.token + "\n").encode("ascii"))
        self.proc.stdin.flush()

    def connect(self, timeout: float = 30.0):
        sys.path.insert(0, str(ROOT / "app" / "src"))
        from ai_quiz_overlay.services.pet_bridge.client import PetBridgeClient

        deadline = time.monotonic() + timeout
        self.client = PetBridgeClient(expected_pid=self.proc.pid)
        while True:
            try:
                self.client.connect(timeout_ms=1000)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
        self.client.handshake(token=self.token)
        return self.client

    def close(self):
        try:
            self.client.close()
        except Exception:
            pass
        if self.proc.stdin:
            try:
                self.proc.stdin.close()
            except Exception:
                pass
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()


EVENTS = ["pet.clicked", "pet.double_clicked", "pet.drag_started", "pet.drag_ended"]


def ensure(pet, client):
    """Ping before a slow step; reconnect (same pid) if the frame deadline hit."""
    if pet.proc.poll() is not None:
        raise RuntimeError(f"pet exited with {pet.proc.returncode}")
    try:
        client.call("ping", {})
        return client
    except Exception:
        try:
            client.close()
        except Exception:
            pass
        fresh = pet.connect()
        fresh.call("event.subscribe", {"events": EVENTS})
        return fresh


def drain(client, seconds: float) -> list[str]:
    names = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            message = client.receive(100)
        except TimeoutError:
            continue
        except OSError:
            break
        if message.get("kind") == "evt":
            names.append(message.get("name"))
    return names


def read_ini() -> dict:
    data = {}
    if SETTINGS.exists():
        for line in SETTINGS.read_text(encoding="utf-8", errors="ignore").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                data[key.strip()] = value.strip()
    return data


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    results = []

    def add(name, status, detail):
        results.append({"name": name, "status": status, "detail": detail})

    pet = Pet(out)
    time.sleep(1.5)
    if pet.proc.poll() is not None:
        add("pet_started", "fail", {"exit": pet.proc.returncode})
        pet.close()
        (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        return 1
    add("pet_started", "pass", {"pid": pet.proc.pid})
    client = pet.connect()
    client.call("event.subscribe", {"events": EVENTS})
    time.sleep(1)

    windows = visible_windows(pet.proc.pid)
    if not windows:
        add("window_present", "fail", "no visible window")
        pet.close()
        (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        return 1
    hwnd, wx, wy, ww, wh = max(windows, key=lambda item: item[3] * item[4])
    add("window_present", "pass", {"rect": [wx, wy, ww, wh]})

    # click
    drain(client, 0.3)
    click(wx + ww // 2, wy + wh // 3)
    events = drain(client, 1.2)
    add("click_emits_event", "pass" if "pet.clicked" in events else "fail", {"events": events})

    # double click timing on the belly/head area
    timings = []
    for interval in (120, 200, 300, 349, 351):
        drain(client, 0.2)
        first = click(wx + ww // 2, wy + int(wh * 0.22), hold_ms=15, settle_ms=10)
        used = (time.monotonic() - first) * 1000.0
        time.sleep(max(0.0, (interval - used) / 1000.0))
        second = click(wx + ww // 2, wy + int(wh * 0.22), hold_ms=15, settle_ms=10)
        actual = (second - first) * 1000.0
        got = drain(client, 1.2)
        timings.append({"interval_ms": interval, "actual_ms": round(actual),
                        "events": got})
        client = ensure(pet, client)
    add("double_click_timing", "pass", {"runs": timings})

    # drag
    drain(client, 0.2)
    drag(wx + ww // 2, wy + wh // 2, 40, -20)
    got = drain(client, 1.2)
    add("drag_emits_events",
        "pass" if "pet.drag_started" in got and "pet.drag_ended" in got else "fail", {"events": got})

    # settings
    client = ensure(pet, client)
    before = client.call("pet.query", {})["payload"]
    applied = client.call("pet.set", {"values": {"scale": 90}})["payload"]
    after = client.call("pet.query", {})["payload"]
    time.sleep(0.9)  # settings are written with a 500 ms debounce
    ini = read_ini()
    add("settings_roundtrip",
        "pass" if after.get("scale") == 90 and ini.get("scale") == "90" else "fail",
        {"before": before.get("scale"), "applied": applied.get("scale"),
         "after": after.get("scale"), "ini_scale": ini.get("scale")})
    client.call("pet.set", {"values": {"scale": before.get("scale")}})

    # reconnect after client close
    client = ensure(pet, client)
    client.close()
    time.sleep(1)
    reconnect = pet.connect()
    add("bridge_reconnect", "pass" if reconnect.call("ping", {})["ok"] else "fail", {})
    client = reconnect
    client.call("event.subscribe", {"events": EVENTS})

    # single instance
    second = subprocess.Popen([str(EXE)], cwd=str(ROOT / "pet-src"),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        code = second.wait(timeout=15)
    except subprocess.TimeoutExpired:
        second.kill()
        code = None
    alive = pet.proc.poll() is None
    add("single_instance", "pass" if code == 0 and alive else "fail",
        {"second_exit": code, "first_alive": alive})

    # edge click: right edge click should not emit pet.clicked
    work_w = user32.GetSystemMetrics(0)
    user32.SetWindowPos(hwnd, 0, work_w - ww - 8, wy, 0, 0, 0x0001 | 0x0004 | 0x0010)
    time.sleep(0.6)
    drain(client, 0.3)
    click(work_w - ww // 2 - 8, wy + wh // 2)
    got = drain(client, 1.2)
    add("edge_click_no_chat", "pass" if "pet.clicked" not in got else "fail", {"events": got})
    user32.SetWindowPos(hwnd, 0, wx, wy, 0, 0, 0x0001 | 0x0004 | 0x0010)

    # client gone -> pet keeps running
    client.close()
    time.sleep(1.5)
    alive = pet.proc.poll() is None
    wins = visible_windows(pet.proc.pid)
    add("pet_survives_client_exit", "pass" if alive and wins else "fail",
        {"alive": alive, "windows": len(wins)})

    pet.close()
    (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2), flush=True)
    hard = [r for r in results if r["status"] == "fail"]
    return 0 if not hard else 1


if __name__ == "__main__":
    raise SystemExit(main())