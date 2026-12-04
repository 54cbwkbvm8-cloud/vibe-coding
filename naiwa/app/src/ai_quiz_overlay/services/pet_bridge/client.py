"""Named-pipe client with server identity verification."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from .pipe import PipeHandle, connect
from .protocol import (
    PROTOCOL_VERSION,
    ProtocolError,
    current_sid,
    decode_message,
    encode_frame,
    encode_message,
    pipe_name,
)

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TokenUser = 1

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.LocalFree.argtypes = [ctypes.c_void_p]
kernel32.LocalFree.restype = ctypes.c_void_p

advapi32.OpenProcessToken.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.HANDLE),
]
advapi32.OpenProcessToken.restype = wintypes.BOOL
advapi32.GetTokenInformation.argtypes = [
    wintypes.HANDLE,
    ctypes.c_int,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
]
advapi32.GetTokenInformation.restype = wintypes.BOOL
advapi32.ConvertSidToStringSidW.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(wintypes.LPWSTR),
]
advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL


class BridgeIdentityError(Exception):
    """The pipe server is not the pet we expect."""

    def __init__(self, code: str = "identity_mismatch") -> None:
        super().__init__(code)
        self.code = code


def _process_user_sid(pid: int) -> str:
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not process:
        return ""
    try:
        token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(process, TOKEN_QUERY, ctypes.byref(token)):
            return ""
        try:
            size = wintypes.DWORD(0)
            advapi32.GetTokenInformation(token, TokenUser, None, 0, ctypes.byref(size))
            if size.value <= 0:
                return ""
            buffer = ctypes.create_string_buffer(size.value)
            if not advapi32.GetTokenInformation(
                token, TokenUser, buffer, size.value, ctypes.byref(size)
            ):
                return ""
            sid_pointer = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
            text = wintypes.LPWSTR()
            if not advapi32.ConvertSidToStringSidW(
                sid_pointer, ctypes.byref(text)
            ):
                return ""
            try:
                return text.value or ""
            finally:
                kernel32.LocalFree(text)
        finally:
            kernel32.CloseHandle(token)
    finally:
        kernel32.CloseHandle(process)


def _process_image_path(pid: int) -> str:
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not process:
        return ""
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buffer))
        if not kernel32.QueryFullProcessImageNameW(
            process, 0, buffer, ctypes.byref(size)
        ):
            return ""
        return buffer.value[: size.value]
    finally:
        kernel32.CloseHandle(process)


def _same_path(left: str, right: str) -> bool:
    try:
        return os.path.normcase(os.path.abspath(left)) == os.path.normcase(
            os.path.abspath(right)
        )
    except (OSError, ValueError):
        return False


def verify_server(
    handle: PipeHandle,
    expected_pid: int | None,
    expected_exe: str | None,
) -> int:
    """Verify the pipe server before any bytes are written.

    - Spawned pet: the PID must equal the child process we started.
    - Pre-existing pet: the image path and the token user must match.
    """
    pid = handle.server_pid()
    if expected_pid is not None:
        if pid != expected_pid:
            raise BridgeIdentityError("pid_mismatch")
    else:
        if not expected_exe:
            raise BridgeIdentityError("path_required")
        image = _process_image_path(pid)
        if not image or not _same_path(image, expected_exe):
            raise BridgeIdentityError("path_mismatch")
    sid = _process_user_sid(pid)
    if not sid or sid.upper() != current_sid().upper():
        raise BridgeIdentityError("user_mismatch")
    return pid


class PetBridgeClient:
    def __init__(
        self,
        sid: str | None = None,
        expected_pid: int | None = None,
        expected_exe: str | None = None,
        path: str | None = None,
    ) -> None:
        self.path = path or pipe_name(sid or current_sid())
        self.expected_pid = expected_pid
        self.expected_exe = expected_exe
        self.handle: PipeHandle | None = None
        self.server_pid: int | None = None
        self._next_id = 1
        self._last_id = 0
        self.event_handler = None

    @property
    def connected(self) -> bool:
        return self.handle is not None

    def connect(self, timeout_ms: int = 3000) -> "PetBridgeClient":
        handle = connect(self.path, timeout_ms)
        try:
            self.server_pid = verify_server(
                handle, self.expected_pid, self.expected_exe
            )
        except Exception:
            handle.close()
            raise
        self.handle = handle
        return self

    def close(self) -> None:
        if self.handle is not None:
            self.handle.close()
            self.handle = None

    def handshake(
        self,
        client: str = "naiwa-glory",
        timeout_ms: int = 5000,
        token: str | None = None,
    ) -> dict:
        payload: dict = {"protocol": PROTOCOL_VERSION, "client": client}
        if token is not None:
            payload["token"] = token
        response = self.call("hello", payload, timeout_ms=timeout_ms)
        payload = response.get("payload", {})
        if payload.get("protocol") != PROTOCOL_VERSION:
            raise ProtocolError("version_mismatch")
        return response

    def send(self, name: str, payload: dict | None = None) -> int:
        if self.handle is None:
            raise ConnectionError("bridge is not connected")
        message_id = self._next_id
        self._next_id = 1 if self._next_id >= 0xFFFFFFFF else self._next_id + 1
        self._last_id = message_id
        body = encode_message(
            {
                "v": 1,
                "id": message_id,
                "kind": "cmd",
                "name": name,
                "payload": payload or {},
            }
        )
        self.handle.write(encode_frame(body))
        return message_id

    def receive(self, timeout_ms: int = 5000) -> dict:
        if self.handle is None:
            raise ConnectionError("bridge is not connected")
        header = self.handle.read_exact(4, timeout_ms)
        length = int.from_bytes(header, "big")
        if length == 0:
            raise ProtocolError("empty_frame")
        if length > 1024 * 1024:
            raise ProtocolError("frame_too_large")
        body = self.handle.read_exact(length, timeout_ms)
        return decode_message(body)

    def receive_if_ready(self, timeout_ms: int = 5000) -> dict | None:
        if self.handle is None:
            raise ConnectionError("bridge is not connected")
        if not self.handle.peek():
            return None
        return self.receive(timeout_ms)

    def show_bubble(
        self,
        blocks: list[dict],
        theme: str = "light",
        timeout_ms: int = 5000,
    ) -> dict:
        return self.call(
            "bubble.show", {"blocks": blocks, "theme": theme}, timeout_ms=timeout_ms
        )

    def append_bubble(self, blocks: list[dict], timeout_ms: int = 5000) -> dict:
        return self.call("bubble.append", {"blocks": blocks}, timeout_ms=timeout_ms)

    def hide_bubble(self, timeout_ms: int = 5000) -> dict:
        return self.call("bubble.hide", {}, timeout_ms=timeout_ms)

    def capture_hide(self, timeout_ms: int = 5000) -> dict:
        return self.call("capture.hide", {}, timeout_ms=timeout_ms)

    def capture_restore(self, timeout_ms: int = 5000) -> dict:
        return self.call("capture.restore", {}, timeout_ms=timeout_ms)

    def call(
        self,
        name: str,
        payload: dict | None = None,
        timeout_ms: int = 5000,
    ) -> dict:
        message_id = self.send(name, payload)
        while True:
            message = self.receive(timeout_ms)
            if message.get("id") == message_id and message.get("kind") in (
                "ack",
                "err",
            ):
                if message.get("kind") == "err":
                    raise ProtocolError(message.get("code", "error"))
                return message
            if message.get("kind") == "evt" and self.event_handler is not None:
                self.event_handler(message)


