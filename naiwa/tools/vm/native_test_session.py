"""Keep GUI acceptance runners from sharing a Windows input session."""

from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
from ctypes import wintypes


class AcceptanceStopped(KeyboardInterrupt):
    """Cooperative stop request for the currently scoped test."""


def checkpoint():
    marker = os.environ.get('NAIWA_ACCEPTANCE_STOP_FILE')
    if marker and Path(marker).is_file():
        raise AcceptanceStopped


@contextmanager
def exclusive_native_desktop(name=r'Local\Naiwa.GuiAcceptance'):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateMutexW(None, False, name)
    status = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(status)
    try:
        # The handle keeps the session marker alive even when the host CLI
        # disconnects. Windows closes it if the guest runner itself terminates.
        if status == 183:  # ERROR_ALREADY_EXISTS
            raise RuntimeError('A Naiwa GUI acceptance runner already owns this Windows session')
        yield
    finally:
        kernel.CloseHandle(handle)
