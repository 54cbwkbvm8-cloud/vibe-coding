"""Exercise the native pet click, quick input, streaming, and fallback with synthetic replies."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
from threading import Event
import time
from unittest.mock import patch

from PySide6.QtCore import Qt, qInstallMessageHandler
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication


def wait_for(condition, description, timeout=12):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() >= deadline:
            raise RuntimeError(description)
        QTest.qWait(20)


class ControlledStream:
    def __init__(self):
        self.first = Event()
        self.rest = Event()
        self.closed = Event()

    def __iter__(self):
        assert self.first.wait(15), 'test did not release the first chunk'
        if not self.closed.is_set():
            yield '第一段：本地模拟。'
        assert self.rest.wait(15), 'test did not release the remaining chunks'
        if not self.closed.is_set():
            yield '\n第二段：' + '\n'.join(f'第{n}行合成文本。' for n in range(1, 11))

    def close(self):
        self.closed.set()
        self.first.set()
        self.rest.set()


class SyntheticProvider:
    def __init__(self, stream):
        self.stream = stream
        self.requests = []

    def open_stream(self, request):
        assert request.credential == 'synthetic-quick'
        self.requests.append(request.messages)
        return self.stream


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--preview', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    ctypes.windll.kernel32.SetErrorMode(0x0002)
    qInstallMessageHandler(lambda kind, _context, message: print(
        f"Qt {kind.name}: {message}", file=sys.stderr, flush=True,
    ))
    for env, folder in (('APPDATA', 'Roaming'), ('LOCALAPPDATA', 'Local')):
        profile = root / '_test_profile' / folder
        profile.mkdir(parents=True, exist_ok=True)
        os.environ[env] = str(profile)
    os.environ['NAIWA_PET_TEST_PROFILE'] = str(root / '_test_profile' / 'Pet')
    sys.path.insert(0, str(root / 'app' / 'src'))
    from ai_quiz_overlay.config import AppConfig
    from ai_quiz_overlay.controller import ApplicationController
    from ai_quiz_overlay.ui.design.motion import MotionService

    app = QApplication([])
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(False)
    user = ctypes.windll.user32
    user.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user.WindowFromPoint.argtypes = (wintypes.POINT,)
    user.WindowFromPoint.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user.GetDpiForWindow.argtypes = (wintypes.HWND,)
    cursor = wintypes.POINT()
    user.GetCursorPos(ctypes.byref(cursor))
    enum_cb = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user.EnumWindows.argtypes = (enum_cb, wintypes.LPARAM)
    user.IsWindowVisible.argtypes = (wintypes.HWND,)

    def rect(hwnd):
        result = wintypes.RECT()
        assert user.GetWindowRect(hwnd, ctypes.byref(result))
        return result

    def visible_windows(pid):
        result = []

        @enum_cb
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and user.IsWindowVisible(hwnd):
                bounds = rect(hwnd)
                if bounds.right - bounds.left > 40 and bounds.bottom - bounds.top > 40:
                    result.append(hwnd)
            return True

        user.EnumWindows(visit, 0)
        return result

    def click(x, y, hwnd=None):
        user.SetCursorPos(x, y)
        if hwnd is not None:
            assert user.WindowFromPoint(wintypes.POINT(x, y)) == hwnd, 'test action is occluded'
        user.mouse_event(2, 0, 0, 0, 0)
        user.mouse_event(4, 0, 0, 0, 0)

    preview = args.preview
    if preview:
        preview.mkdir(parents=True, exist_ok=True)

    def launch_pet():
        exe = root / 'pet-src' / '奶蛙桌宠.exe'
        return subprocess.Popen(
            [str(exe), '--bridge', '--test-hooks'], cwd=exe.parent,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    pet = launch_pet()
    controller = None
    try:
        with patch('ai_quiz_overlay.controller.load_api_key', return_value=None):
            controller = ApplicationController(app)
        MotionService.instance().set_mode('on')
        bridge = controller.pet_bridge
        assistant = controller.assistant
        assistant.configure(AppConfig(), 'synthetic-quick')
        controller.window.set_theme_mode('light')
        wait_for(lambda: bridge.streaming_supported, 'native stream negotiation failed', 24)
        assert (root / '_test_profile' / 'Pet' / 'bridge.log').is_file()
        click_signal = QSignalSpy(bridge.pet_clicked)
        replies = QSignalSpy(assistant.reply_completed)
        native_actions = QSignalSpy(bridge.bubble_event)
        last_pet_click = ui_wait = 0.0

        def query(name):
            return bridge.call(name, {})['payload']

        def export(name):
            if preview is not None:
                path = (preview / f'{name}.png').resolve()
                assert bridge.call('bubble.export', {'path': str(path)})['payload']['ok']
                assert path.is_file()

        def wait_for_height_to_settle(hwnd):
            last_height = None
            changed_at = time.monotonic()

            def settled():
                nonlocal last_height, changed_at
                bounds = rect(hwnd)
                height = bounds.bottom - bounds.top
                if height != last_height:
                    last_height = height
                    changed_at = time.monotonic()
                return time.monotonic() - changed_at > 0.18

            wait_for(settled, 'bubble height did not settle')

        def click_pet():
            nonlocal last_pet_click, ui_wait
            pet_info = query('pet.query')
            assert pet_info['visible'] and pet_info['click_chat']
            if not ui_wait:
                ui_wait = max(user.GetDoubleClickTime(), pet_info.get('click_delay_ms', 350)) / 1000
            wait_for(lambda: time.monotonic() - last_pet_click > ui_wait,
                     'prior pet click has not left the double-click interval')
            for fy in (.58, .66, .45):
                x = pet_info['x'] + pet_info['w'] // 2
                y = pet_info['y'] + round(pet_info['h'] * fy)
                target = user.WindowFromPoint(wintypes.POINT(x, y))
                if target in visible_windows(pet.pid):
                    click(x, y, target)
                    last_pet_click = time.monotonic()
                    wait_for(assistant.input_bar.isVisible, 'native pet click did not open quick input')
                    return target
            raise RuntimeError('no opaque region found on the synthetic pet')

        pet_window = click_pet()
        assert click_signal.count() == 1
        QTest.keyClick(assistant.input_bar.input, Qt.Key.Key_Escape)
        assert not assistant.input_bar.isVisible()
        controller._handle_hotkey('assistant')
        assert assistant.input_bar.isVisible()
        if preview is not None:
            wait_for(lambda: assistant.input_bar.width() >= 500, 'quick input animation did not settle')
            assert assistant.input_bar.grab().save(str(preview / 'quick-input-light.png'))
        print('PASS actual Win32 pet clicks, independent quick input and Escape', flush=True)

        def send(stream, question):
            provider = SyntheticProvider(stream)
            with patch('ai_quiz_overlay.assistant_controller.create_chat_provider', return_value=provider):
                assistant.input_bar.input.setText(question)
                QTest.keyClick(assistant.input_bar.input, Qt.Key.Key_Return)
                wait_for(lambda: assistant.is_busy and bool(provider.requests), 'Enter did not start the provider')
            return provider

        first = ControlledStream()
        send(first, '合成第一问')
        wait_for(lambda: query('pet.query')['state'] == 'thinking', 'thinking state was not received')
        wait_for(lambda: not assistant.bubble.isVisible(), 'native stream did not replace the Qt bubble')
        wait_for(lambda: bool([w for w in visible_windows(pet.pid) if w != pet_window]), 'native bubble did not appear')
        bubble = next(w for w in visible_windows(pet.pid) if w != pet_window)
        export('thinking-light')
        first.first.set()
        wait_for(lambda: '第一段' in query('bubble.query')['text'], 'first streamed chunk did not reach C#')
        assert query('pet.query')['state'] == 'responding'
        export('responding-light')
        initial_bounds = rect(bubble)
        initial_height = initial_bounds.bottom - initial_bounds.top
        first.rest.set()
        heights = {initial_height}

        def expanded():
            bounds = rect(bubble)
            heights.add(bounds.bottom - bounds.top)
            if (initial_height + 32 <= bounds.bottom - bounds.top <= initial_height + 250
                    and preview and not (preview / 'height-middle.png').exists()):
                export('height-middle')
            return len(heights) >= 3 and replies.count() == 1

        wait_for(expanded, 'streamed bubble skipped its intermediate native heights')
        wait_for(lambda: replies.count() == 1 and '第10行' in query('bubble.query')['text'], 'stream did not complete')
        wait_for(lambda: query('pet.query')['state'] == 'idle', 'pet did not settle after streaming')
        wait_for_height_to_settle(bubble)
        export('completed-light')
        controller.window.set_theme_mode('dark')
        query('bubble.query')
        export('completed-dark')
        active_id, response = replies.at(0)
        assert query('bubble.query')['text'] == response
        session = controller.session_store.get(active_id)
        assert session.source == 'quick' and session.turn_count == 1
        assert session.transcript()[-1]['text'] == response
        assert controller.session_store.active.source == 'quiz'
        print(f'PASS native stream and resize, {len(heights)} sampled window heights', flush=True)

        bounds = rect(bubble)
        scale = min(user.GetDpiForWindow(bubble) / 96, (bounds.right - bounds.left) / 134)
        click(bounds.right - round(98 * scale), bounds.top + round(18 * scale), bubble)
        wait_for(lambda: controller.session_store.active.id == active_id,
                 'full answer did not select the quick conversation')
        controller.window.hide()
        print('PASS native theme and full-answer action synchronizes the main transcript', flush=True)

        assistant._set_ai_state('listening')
        wait_for(lambda: query('pet.query')['state'] == 'listening', 'test cue did not start')
        export('listening-dark')
        assistant._set_ai_state('idle')
        wait_for(lambda: bubble not in visible_windows(pet.pid), 'listening cue did not hide')
        print('PASS native listening cue and idle restoration with synthetic state', flush=True)

        click_pet()
        if preview is not None:
            wait_for(lambda: assistant.input_bar.width() >= 500, 'dark quick input animation did not settle')
            assert assistant.input_bar.grab().save(str(preview / 'quick-input-dark.png'))
        stopped = ControlledStream()
        provider = send(stopped, '合成第二问')
        stopped.first.set()
        wait_for(lambda: '第一段' in query('bubble.query')['text'], 'follow-up did not stream')
        assert [entry['role'] for entry in provider.requests[0]] == ['system','user','assistant','user']
        bubble = next(w for w in visible_windows(pet.pid) if w != pet_window)
        bounds = rect(bubble)
        scale = min(user.GetDpiForWindow(bubble) / 96, (bounds.right - bounds.left) / 134)
        click(bounds.right - round(49 * scale), bounds.top + round(18 * scale), bubble)
        wait_for(lambda: not assistant.is_busy and stopped.closed.is_set(), 'native Stop did not cancel the provider')
        wait_for(lambda: '已停止生成' in query('bubble.query')['text'], 'native cancel result is missing')
        assert any(native_actions.at(i) == ['stop'] for i in range(native_actions.count()))
        assert session.turn_count == 1 and replies.count() == 1
        wait_for_height_to_settle(bubble)
        export('stopped-dark')
        print('PASS native Stop, follow-up context and no duplicate/cancelled messages', flush=True)

        click_pet()
        final = ControlledStream()
        send(final, '合成断线问答')
        final.first.set()
        wait_for(lambda: '第一段' in query('bubble.query')['text'], 'disconnect scenario did not start')
        pet.terminate()
        pet.wait(timeout=10)
        wait_for(lambda: not bridge.connected and assistant.bubble.isVisible(), 'disconnect did not restore the Qt bubble')
        final.rest.set()
        wait_for(lambda: replies.count() == 2 and not assistant.is_busy, 'fallback did not complete')
        assert session.turn_count == 2
        assert len(controller.window.message_list._bubbles) == 4
        pet = launch_pet()
        wait_for(lambda: bridge.streaming_supported, 'pet did not reconnect', 24)
        assert not query('bubble.query')['text']
        print('PASS in-flight disconnect fallback, session continuity and clean reconnect', flush=True)
    finally:
        if controller is not None:
            controller.assistant.stop_generation()
            wait_for(lambda: not controller.assistant.is_busy, 'test worker did not exit')
            controller.cleanup()
        if pet.poll() is None:
            pet.terminate()
            pet.wait(timeout=10)
        user.SetCursorPos(cursor.x, cursor.y)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
