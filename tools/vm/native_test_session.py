"""Keep GUI acceptance runners from sharing a Windows input session."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes


@contextmanager
def exclusive_native_desktop():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateMutexW(None, False, r'Local\Naiwa.GuiAcceptance')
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
