"""Own only the desktop pet process launched by this application."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import secrets
import subprocess
from typing import Callable

from ...logging_config import log_event
from ...platform_support import IS_WINDOWS
from .protocol import ProtocolError


class OwnedPetProcess:
    def __init__(self, executable: Path) -> None:
        self.executable = executable
        self._child: subprocess.Popen[bytes] | None = None
        self._lease: tuple[int, str] | None = None

    def identity(self) -> tuple[int, str] | None:
        child = self._child
        if child is not None and child.poll() is None:
            return self._lease
        return None

    @property
    def exit_code(self) -> int | None:
        child = self._child
        return child.poll() if child is not None else None

    def start(self) -> bool:
        if self.identity() is not None or not self.executable.is_file():
            return False
        token = secrets.token_hex(32)
        try:
            child = subprocess.Popen(
                [str(self.executable), '--bridge', '--bridge-token-stdin',
                 '--parent-pid', str(os.getpid())],
                cwd=self.executable.parent,
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError as error:
            log_event('pet_launch_failed', error_type=type(error).__name__)
            return False
        self._child = child
        self._lease = (child.pid, token)
        try:
            assert child.stdin is not None
            with child.stdin as standard_input:
                standard_input.write((token + '\n').encode('ascii'))
        except OSError as error:
            log_event('pet_launch_token_failed', error_type=type(error).__name__)
            self.stop()
            return False
        log_event('owned_pet_started')
        return True

    def stop(self, request_quit: Callable[[], None] | None = None) -> None:
        child = self._child
        if child is None:
            return
        try:
            if child.poll() is not None:
                return
            if request_quit is not None:
                try:
                    request_quit()
                except (OSError, ProtocolError) as error:
                    log_event('pet_graceful_exit_unavailable', error_type=type(error).__name__)
            try:
                child.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                log_event('owned_pet_exit_timeout')
                child.terminate()
                child.wait(timeout=2.0)
        except (OSError, subprocess.TimeoutExpired) as error:
            log_event('owned_pet_exit_failed', error_type=type(error).__name__)
        finally:
            self._child = None
            self._lease = None


def desktop_pet_exists() -> bool:
    if not IS_WINDOWS:
        return False
    find_window = ctypes.WinDLL('user32', use_last_error=True).FindWindowW
    find_window.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p)
    find_window.restype = ctypes.c_void_p
    return bool(find_window(None, 'NaiwaDesktop.Source.v1'))
