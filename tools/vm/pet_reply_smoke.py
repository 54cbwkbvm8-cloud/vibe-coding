"""Windows interactive smoke for the existing assistant's pet destination."""
import argparse
import ctypes
import faulthandler
from ctypes import wintypes
from pathlib import Path
import os
import subprocess
import sys
import time
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("root", type=Path)
parser.add_argument("--preview", type=Path)
args = parser.parse_args()
root = args.root.resolve()
for variable, folder in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
    profile = root / "_test_profile" / folder
    profile.mkdir(parents=True, exist_ok=True)
    os.environ[variable] = str(profile)
sys.path.insert(0, str(root / "app" / "src"))
from ai_quiz_overlay.controller import ApplicationController
from ai_quiz_overlay.config import AppConfig
from ai_quiz_overlay.ui.design.motion import MotionService
from ai_quiz_overlay.services.pet_settings import PetSettingsService

app = QApplication([])
faulthandler.dump_traceback_later(30, repeat=False)
app.setStyle("Fusion")
app.setQuitOnLastWindowClosed(False)
MotionService.instance().set_mode("off")
user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = (EnumProc, wintypes.LPARAM)
user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
user32.IsWindowVisible.argtypes = (wintypes.HWND,)
user32.WindowFromPoint.argtypes = (wintypes.POINT,)
user32.WindowFromPoint.restype = wintypes.HWND
user32.SendMessageTimeoutW.argtypes = (
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
)
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))

def wait_for(condition, label, timeout=12):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() >= deadline:
            raise RuntimeError(label)
        QTest.qWait(25)

def visible_windows(pid):
    result = []
    @EnumProc
    def visit(hwnd, _):
        process = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process))
        if process.value == pid and user32.IsWindowVisible(hwnd):
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if r.right > r.left + 20 and r.bottom > r.top + 20:
                result.append((int(hwnd), r.left, r.top, r.right, r.bottom))
        return True
    user32.EnumWindows(visit, 0)
    return result

def click(point, right=False):
    user32.SetCursorPos(*point)
    user32.mouse_event(8 if right else 2, 0, 0, 0, 0)
    user32.mouse_event(16 if right else 4, 0, 0, 0, 0)

class Stream:
    def __iter__(self):
        yield "本地模拟第一段。"
        yield "本地模拟第二段。"
    def close(self):
        pass

class Provider:
    def open_stream(self, request):
        assert request.credential == "synthetic-pet-reply"
        return Stream()

exe = root / "pet-src" / "奶蛙桌宠.exe"
pet = subprocess.Popen(
    [str(exe), "--bridge", "--test-hooks"], cwd=exe.parent,
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
controller = None
clipboard_sequence = None
try:
    controller = ApplicationController(app)
    listener = controller.pet_bridge
    wait_for(lambda: listener.connected, "verified native pipe did not connect", 24)
    settings = PetSettingsService(bridge=listener)
    assert settings.connect() and settings.connected
    QTest.qWait(5500)
    assert listener.connected and listener.call("ping", {})["ok"]
    print("PASS real pipe identity, single-connection settings and idle heartbeat", flush=True)
    assistant = controller.assistant
    assistant.configure(AppConfig(), "synthetic-pet-reply")
    assistant.activate()
    before = {window[0] for window in visible_windows(pet.pid)}
    shown = QSignalSpy(listener.bubble_displayed)
    with patch("ai_quiz_overlay.assistant_controller.create_chat_provider", return_value=Provider()):
        assistant.send("合成快问")
        wait_for(lambda: shown.count() == 1 and not assistant.is_busy
                 and not assistant.bubble.isVisible(),
                 "native delivery was not acknowledged by the GUI")
    expected = "本地模拟第一段。本地模拟第二段。"
    assert listener.call("bubble.query", {})["payload"]["text"] == expected
    assert not assistant.bubble.isVisible()

    def export_bubble(theme):
        if args.preview is not None:
            args.preview.mkdir(parents=True, exist_ok=True)
            path = (args.preview / f"bubble-{theme}.png").resolve()
            response = listener.call("bubble.export", {"path": str(path)})
            assert response["payload"]["ok"] and path.is_file()

    assert listener.resend_theme("dark")
    assert listener.call("bubble.query", {})["payload"]["text"] == expected
    print("PASS synthetic assistant -> real C# bubble; theme and Qt fallback", flush=True)
    bubbles = [row for row in visible_windows(pet.pid) if row[0] not in before]
    assert len(bubbles) == 1, f"matched {len(bubbles)} bubble windows"
    hwnd, left, top, right, bottom = bubbles[0]
    events = QSignalSpy(listener.bubble_event)
    center = ((left + right) // 2, (top + bottom) // 2)
    scale = min(user32.GetDpiForWindow(ctypes.c_void_p(hwnd)) / 96, (right - left) / 134)

    def action_point(inset):
        position = wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(position)):
            raise RuntimeError("native bubble no longer has a window")
        point = (position.right - round(inset * scale), position.top + round(18 * scale))
        assert user32.WindowFromPoint(wintypes.POINT(*point)) == hwnd, "action is not on the visible bubble"
        return point

    def hit_test(x, y):
        result = ctypes.c_size_t()
        packed = (y & 0xffff) << 16 | (x & 0xffff)
        assert user32.SendMessageTimeoutW(hwnd, 0x0084, 0, packed, 2, 2000, ctypes.byref(result))
        return ctypes.c_ssize_t(result.value).value

    assert hit_test(*center) == 1, "opaque bubble center must accept input"
    assert hit_test(left, top) == -1, "corner must allow input to pass through"
    print("PASS opaque client hit-test and transparent corner", flush=True)

    before_clipboard = user32.GetClipboardSequenceNumber()
    click(action_point(49))
    wait_for(lambda: events.count() >= 1, "native copy action not delivered")
    assert events.at(0) == ["copy"], events.at(0)
    clipboard_sequence = user32.GetClipboardSequenceNumber()
    assert clipboard_sequence != before_clipboard
    click(action_point(98))
    wait_for(lambda: events.count() >= 2, "native view action not delivered")
    assert events.at(1) == ["show"], events.at(1)
    expected_conversation, = shown.at(0)
    wait_for(lambda: controller.window.session_store.active.id == expected_conversation,
             "full answer did not select the corresponding conversation")
    click(action_point(18))
    wait_for(lambda: events.count() >= 3, "native close action not delivered")
    assert events.at(2) == ["close"], events.at(2)
    print("PASS native copy, full-answer selection and close", flush=True)

    with patch("ai_quiz_overlay.assistant_controller.create_chat_provider", return_value=Provider()):
        assistant.send("断线降级模拟")
        wait_for(lambda: shown.count() == 2 and not assistant.is_busy, "second reply did not reach pet")
    export_bubble("light")
    assert listener.resend_theme("dark")
    assert listener.call("bubble.query", {})["payload"]["text"] == expected
    export_bubble("dark")
    if pet.poll() is None:
        pet.terminate()
        pet.wait(timeout=10)
    wait_for(lambda: not listener.connected and assistant.bubble.isVisible(),
             "disconnect did not restore the Qt bubble")
    pet = subprocess.Popen(
        [str(exe), "--bridge", "--test-hooks"], cwd=exe.parent,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    wait_for(lambda: listener.connected, "pet bridge did not reconnect")
    assert listener.call("ping", {})["ok"]
    print("PASS real disconnect fallback and reconnect", flush=True)
finally:
    faulthandler.cancel_dump_traceback_later()
    if clipboard_sequence is not None and user32.GetClipboardSequenceNumber() == clipboard_sequence:
        app.clipboard().clear()
    if controller is not None:
        controller.cleanup()
    if pet.poll() is None:
        pet.terminate()
        pet.wait(timeout=10)
