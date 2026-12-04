"""Windows interactive lifecycle and capture-handshake smoke using a synthetic frame."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def wait_for(predicate, reason, timeout=24):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise RuntimeError(reason)
        QTest.qWait(25)


def process_counters(pid):
    class MemoryCounters(ctypes.Structure):
        _fields_ = [
            ('cb', wintypes.DWORD), ('page_faults', wintypes.DWORD),
            *[(name, ctypes.c_size_t) for name in (
                'peak_working_set', 'working_set', 'peak_paged', 'paged',
                'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile',
            )],
        ]

    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    kernel.GetProcessHandleCount.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
    get_memory.argtypes = (wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD)
    handle = kernel.OpenProcess(0x0410, False, pid)
    assert handle
    try:
        times = [wintypes.FILETIME() for _ in range(4)]
        assert kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in times))
        cpu = sum((value.dwHighDateTime << 32) + value.dwLowDateTime for value in times[2:]) / 10_000_000
        memory = MemoryCounters()
        memory.cb = ctypes.sizeof(memory)
        assert get_memory(handle, ctypes.byref(memory), memory.cb)
        handles = wintypes.DWORD()
        assert kernel.GetProcessHandleCount(handle, ctypes.byref(handles))
        return cpu, memory.working_set / (1024 ** 2), handles.value
    finally:
        kernel.CloseHandle(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--idle-seconds', type=int, default=0)
    args = parser.parse_args()
    root = args.root.resolve()
    profile = root / '_p6_profile'
    for key, folder in (('APPDATA', 'Roaming'), ('LOCALAPPDATA', 'Local'),
                        ('NAIWA_PET_TEST_PROFILE', 'Pet-External')):
        place = profile / folder
        place.mkdir(parents=True, exist_ok=True)
        os.environ[key] = str(place)
    sys.path.insert(0, str(root / 'app' / 'src'))
    from ai_quiz_overlay.controller import ApplicationController
    from ai_quiz_overlay.services.pet_bridge.process import desktop_pet_exists
    from ai_quiz_overlay.services.pet_bridge.protocol import ProtocolError
    from ai_quiz_overlay.ui.design.motion import MotionService

    app = QApplication([])
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(False)
    exe = root / 'pet-src' / '奶蛙桌宠.exe'
    assert not desktop_pet_exists(), 'a desktop pet was already running before the isolated smoke'
    controller = None
    external = None
    orphan_owner = None

    def app_controller():
        with patch('ai_quiz_overlay.controller.load_api_key', return_value=None):
            result = ApplicationController(app)
        MotionService.instance().set_mode('off')
        result.start()
        return result

    def query(bridge):
        return bridge.call('pet.query', {})['payload']

    try:
        controller = app_controller()
        bridge = controller.pet_bridge
        wait_for(lambda: bridge.trusted and controller.tray.pet_visibility_action.isVisible(),
                 'owned pet did not authenticate or retain the single tray')
        owned = controller._owned_pet._child
        assert owned is not None and query(bridge)['visible'] and not controller.tray.is_visible
        assert (profile / 'Local' / 'NaiwaDesktopPet' / 'bridge.log').is_file()
        print('PASS owned subprocess authentication, redirected settings directory and single tray', flush=True)

        if args.idle_seconds > 0:
            controller.window.hide()
            pids = {'assistant': os.getpid(), 'pet': owned.pid}
            initial = {name: process_counters(pid) for name, pid in pids.items()}
            started = time.monotonic()
            idle = QEventLoop()
            QTimer.singleShot(1000 * args.idle_seconds, idle.quit)
            idle.exec()
            elapsed = time.monotonic() - started
            for name, pid in pids.items():
                cpu, working_set, handles = process_counters(pid)
                previous_cpu, previous_set, previous_handles = initial[name]
                print(
                    f'IDLE {name} wall={elapsed:.1f}s cpu_one_core={100 * (cpu - previous_cpu) / elapsed:.2f}% '
                    f'working_set_mib={previous_set:.1f}->{working_set:.1f} '
                    f'handles={previous_handles}->{handles}', flush=True,
                )

        received = []

        class SyntheticScreen:
            def grabWindow(self, handle):
                assert handle == 0
                assert not query(bridge)['visible'], 'capture started before the pet became hidden'
                frame = QPixmap(48, 32)
                frame.fill(QColor('#e4e4e4'))
                return frame

        controller.pet_capture.grab(SyntheticScreen(), lambda frame, denied: received.append((frame, denied)))
        wait_for(lambda: bool(received), 'capture did not complete after hiding')
        frame, denied = received[0]
        assert not denied and frame.width() == 48
        wait_for(lambda: query(bridge)['visible'], 'desktop pet did not restore after capture')
        print('PASS actual pet hide and restore around an entirely synthetic screen frame', flush=True)

        controller.tray.pet_visibility_action.trigger()
        wait_for(lambda: not query(bridge)['visible'], 'tray did not hide the pet')
        bridge.call('capture.restore', {})
        assert not query(bridge)['visible']
        controller.tray.pet_visibility_action.trigger()
        wait_for(lambda: query(bridge)['visible'], 'tray did not show the pet')
        print('PASS unified tray hides and shows the pet without disturbing the capture state', flush=True)

        owned.terminate()
        owned.wait(timeout=10)
        wait_for(lambda: bridge.trusted and controller._owned_pet._child is not owned,
                 'owned pet did not restart after a crash')
        restarted = controller._owned_pet._child
        assert restarted is not None and restarted.poll() is None
        controller.cleanup()
        assert restarted.wait(timeout=10) == 0, 'owned pet did not exit via its trusted quit command'
        wait_for(lambda: not desktop_pet_exists(), 'owned pet still has a window after exit')
        print('PASS one owned restart and graceful trusted quit', flush=True)

        external = subprocess.Popen(
            [str(exe), '--bridge', '--test-hooks'], cwd=exe.parent,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        wait_for(desktop_pet_exists, 'external test pet did not start')
        controller = app_controller()
        bridge = controller.pet_bridge
        wait_for(lambda: bridge.connected and not controller.tray.is_visible,
                 'pre-existing pet did not connect or the fallback tray remained visible')
        assert not bridge.trusted and controller._owned_pet.identity() is None
        try:
            bridge.call('pet.toggle_visibility', {})
        except ProtocolError as error:
            assert error.code == 'command_forbidden'
        else:
            raise AssertionError('reduced-trust peer hid the pet')
        controller.cleanup()
        assert external.poll() is None
        print('PASS reduced-trust external pet persists after assistant exit', flush=True)
        external.terminate()
        external.wait(timeout=10)
        wait_for(lambda: not desktop_pet_exists(), 'external fixture did not exit')

        # This process owns only the synthetic third pet. Its exit signal must reach the pet.
        helper = (
            'import os, sys, time; from pathlib import Path; '
            'from ai_quiz_overlay.services.pet_bridge.process import OwnedPetProcess; '
            'pet=OwnedPetProcess(Path(sys.argv[1])); assert pet.start(); '
            'print("READY", flush=True); time.sleep(30); os._exit(3)'
        )
        environment = os.environ.copy()
        environment['PYTHONPATH'] = str(root / 'app' / 'src')
        orphan_owner = subprocess.Popen(
            [sys.executable, '-c', helper, str(exe)], env=environment,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        wait_for(desktop_pet_exists, 'parent-loss fixture did not start')
        orphan_owner.terminate()
        orphan_owner.wait(timeout=10)
        wait_for(lambda: not desktop_pet_exists(), 'pet did not exit after losing its owning process')
        print('PASS pet exits after its owning process is lost', flush=True)
    finally:
        if controller is not None:
            controller.cleanup()
        for process in (external, orphan_owner):
            if process is not None and process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
