"""Minimal Win32 named-pipe wrapper (client + test server) using ctypes."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3

PIPE_ACCESS_DUPLEX = 0x00000003
PIPE_TYPE_BYTE = 0x00000000
PIPE_READMODE_BYTE = 0x00000000
PIPE_WAIT = 0x00000000

ERROR_FILE_NOT_FOUND = 2
ERROR_PIPE_BUSY = 231
ERROR_PIPE_CONNECTED = 535

kernel32.CreateNamedPipeW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
]
kernel32.CreateNamedPipeW.restype = wintypes.HANDLE

kernel32.ConnectNamedPipe.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
kernel32.ConnectNamedPipe.restype = wintypes.BOOL

kernel32.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
kernel32.DisconnectNamedPipe.restype = wintypes.BOOL

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
kernel32.CreateFileW.restype = wintypes.HANDLE

kernel32.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
kernel32.WaitNamedPipeW.restype = wintypes.BOOL

kernel32.ReadFile.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
kernel32.ReadFile.restype = wintypes.BOOL

kernel32.WriteFile.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
kernel32.WriteFile.restype = wintypes.BOOL

kernel32.PeekNamedPipe.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.PeekNamedPipe.restype = wintypes.BOOL

kernel32.FlushFileBuffers.argtypes = [wintypes.HANDLE]
kernel32.FlushFileBuffers.restype = wintypes.BOOL

kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

kernel32.GetNamedPipeServerProcessId.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(wintypes.ULONG),
]
kernel32.GetNamedPipeServerProcessId.restype = wintypes.BOOL


class PipeError(OSError):
    pass


def _last_error(message: str) -> PipeError:
    code = ctypes.get_last_error()
    return PipeError(code, f"{message} (win32 {code})")


def _full_path(path: str) -> str:
    if path.startswith("\\\\"):
        return path
    return "\\\\.\\pipe\\" + path


class PipeHandle:
    def __init__(self, handle: int) -> None:
        self.handle = handle
        self.closed = False

    def write(self, data: bytes) -> None:
        if self.closed:
            raise PipeError("pipe is closed")
        buffer = ctypes.create_string_buffer(data, len(data))
        written = wintypes.DWORD(0)
        if not kernel32.WriteFile(
            self.handle, buffer, len(data), ctypes.byref(written), None
        ):
            raise _last_error("WriteFile")
        if written.value != len(data):
            raise PipeError("short write")

    def flush(self) -> None:
        kernel32.FlushFileBuffers(self.handle)

    def peek(self) -> int:
        available = wintypes.DWORD(0)
        if not kernel32.PeekNamedPipe(
            self.handle, None, 0, None, ctypes.byref(available), None
        ):
            raise _last_error("PeekNamedPipe")
        return available.value

    def read(self, count: int) -> bytes:
        if count <= 0:
            return b""
        buffer = ctypes.create_string_buffer(count)
        read = wintypes.DWORD(0)
        if not kernel32.ReadFile(
            self.handle, buffer, count, ctypes.byref(read), None
        ):
            raise _last_error("ReadFile")
        return buffer.raw[: read.value]

    def read_exact(self, count: int, timeout_ms: int = 5000) -> bytes:
        deadline = time.monotonic() + timeout_ms / 1000.0
        chunks = bytearray()
        while len(chunks) < count:
            available = self.peek()
            if available > 0:
                chunks.extend(self.read(min(available, count - len(chunks))))
                continue
            if time.monotonic() > deadline:
                raise TimeoutError("pipe read timed out")
            time.sleep(0.005)
        return bytes(chunks)

    def server_pid(self) -> int:
        pid = wintypes.ULONG(0)
        if not kernel32.GetNamedPipeServerProcessId(self.handle, ctypes.byref(pid)):
            raise _last_error("GetNamedPipeServerProcessId")
        return int(pid.value)

    def close(self) -> None:
        if not self.closed:
            kernel32.CloseHandle(self.handle)
            self.closed = True

    def __enter__(self) -> "PipeHandle":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


def connect(path: str, timeout_ms: int = 3000) -> PipeHandle:
    full = _full_path(path)
    if not kernel32.WaitNamedPipeW(full, timeout_ms):
        raise _last_error("WaitNamedPipe")
    handle = kernel32.CreateFileW(
        full,
        GENERIC_READ | GENERIC_WRITE,
        0,
        None,
        OPEN_EXISTING,
        0,
        None,
    )
    if handle == INVALID_HANDLE_VALUE:
        raise _last_error("CreateFile")
    return PipeHandle(handle)


class PipeServer:
    """A one-instance test server. accept() blocks until a client connects."""

    def __init__(self, path: str, instances: int = 1) -> None:
        self.path = path
        self.handle = kernel32.CreateNamedPipeW(
            _full_path(path),
            PIPE_ACCESS_DUPLEX,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
            instances,
            65536,
            65536,
            0,
            None,
        )
        if self.handle == INVALID_HANDLE_VALUE:
            raise _last_error("CreateNamedPipe")

    def accept(self) -> PipeHandle:
        if not kernel32.ConnectNamedPipe(self.handle, None):
            code = ctypes.get_last_error()
            if code != ERROR_PIPE_CONNECTED:
                raise _last_error("ConnectNamedPipe")
        return PipeHandle(self.handle)

    def close(self) -> None:
        kernel32.CloseHandle(self.handle)