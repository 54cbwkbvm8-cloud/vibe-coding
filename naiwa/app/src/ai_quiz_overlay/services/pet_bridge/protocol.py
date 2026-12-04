"""Wire protocol: strict JSON subset, envelope validation and framing.

The same rules are implemented in C# in BridgeProtocol.cs. Any change must be
mirrored on both sides and reflected in protocol/samples.
"""

from __future__ import annotations

import hashlib
import json
import struct
from typing import Any

PROTOCOL_VERSION = 1
MAX_FRAME = 1024 * 1024
MAX_DEPTH = 8
MAX_STRING = 65536
MAX_ITEMS = 256

PIPE_PREFIX = "NaiwaGlory.PetBridge.v1."

VALID_KINDS = {"cmd", "ack", "err", "evt"}
TOP_LEVEL_KEYS = {"v", "id", "kind", "name", "ok", "code", "payload"}


class ProtocolError(Exception):
    """A protocol violation carrying a stable error code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _duplicate_guard(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("duplicate_key")
        result[key] = value
    return result


def _int_guard(text: str) -> int:
    value = int(text)
    if value < -(2**63) or value > 2**63 - 1:
        raise ProtocolError("number_overflow")
    return value


def _float_guard(text: str) -> float:
    value = float(text)
    if value != value or value in (float("inf"), float("-inf")):
        raise ProtocolError("invalid_json")
    return value


def _constant_guard(_text: str) -> Any:
    raise ProtocolError("invalid_json")


def _check_tree(value: Any, depth: int) -> None:
    if depth > MAX_DEPTH:
        raise ProtocolError("depth_exceeded")
    if isinstance(value, dict):
        if len(value) > MAX_ITEMS:
            raise ProtocolError("too_large")
        for key, item in value.items():
            if len(key) > MAX_STRING:
                raise ProtocolError("string_too_long")
            _check_tree(item, depth + 1)
    elif isinstance(value, list):
        if len(value) > MAX_ITEMS:
            raise ProtocolError("too_large")
        for item in value:
            _check_tree(item, depth + 1)
    elif isinstance(value, str):
        if len(value) > MAX_STRING:
            raise ProtocolError("string_too_long")


def _as_uint(value: Any, allow_zero: bool) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ProtocolError("bad_id")
    minimum = 0 if allow_zero else 1
    if value < minimum or value > 0xFFFFFFFF:
        raise ProtocolError("bad_id")
    return value


def decode_message(payload: bytes) -> dict[str, Any]:
    """Decode and validate one message body (without the length prefix)."""
    if not payload:
        raise ProtocolError("invalid_json")
    if len(payload) > MAX_FRAME:
        raise ProtocolError("too_large")
    try:
        text = payload.decode("utf-8", "strict")
    except UnicodeDecodeError as exc:
        raise ProtocolError("invalid_utf8") from exc
    try:
        value = json.loads(
            text,
            object_pairs_hook=_duplicate_guard,
            parse_int=_int_guard,
            parse_float=_float_guard,
            parse_constant=_constant_guard,
        )
    except ProtocolError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ProtocolError("invalid_json") from exc
    _check_tree(value, 0)
    if not isinstance(value, dict):
        raise ProtocolError("not_object")
    for key in value:
        if key not in TOP_LEVEL_KEYS:
            raise ProtocolError("unknown_field")

    if "v" not in value:
        raise ProtocolError("missing_field")
    version = value["v"]
    if not isinstance(version, int) or isinstance(version, bool) or version != PROTOCOL_VERSION:
        raise ProtocolError("bad_version")

    kind = value.get("kind")
    if kind is None:
        raise ProtocolError("missing_field")
    if kind not in VALID_KINDS:
        raise ProtocolError("bad_kind")

    if kind != "evt":
        if "id" not in value:
            raise ProtocolError("missing_field")
        value["id"] = _as_uint(value["id"], allow_zero=(kind == "err"))
    elif "id" in value:
        value["id"] = _as_uint(value["id"], allow_zero=True)

    if kind in ("cmd", "evt"):
        if "name" not in value:
            raise ProtocolError("missing_field")
        name = value["name"]
        if not isinstance(name, str) or not name or len(name) > 64:
            raise ProtocolError("bad_name")
    elif "name" in value and not isinstance(value["name"], (str, type(None))):
        raise ProtocolError("bad_name")

    if "ok" in value and not isinstance(value["ok"], bool):
        raise ProtocolError("bad_payload")
    if "code" in value:
        code = value["code"]
        if not isinstance(code, str) or len(code) > 64:
            raise ProtocolError("bad_payload")
    if "payload" in value and not isinstance(value["payload"], dict):
        raise ProtocolError("bad_payload")
    return value


def encode_message(message: dict[str, Any]) -> bytes:
    """Encode a message produced by this client (never trusts arbitrary input)."""
    return json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def encode_frame(payload: bytes) -> bytes:
    if not payload:
        raise ProtocolError("empty_frame")
    if len(payload) > MAX_FRAME:
        raise ProtocolError("frame_too_large")
    return struct.pack(">I", len(payload)) + payload


def decode_frame(data: bytes) -> tuple[bytes, bytes]:
    if len(data) < 4:
        raise ProtocolError("truncated_frame")
    (length,) = struct.unpack(">I", data[:4])
    if length == 0:
        raise ProtocolError("empty_frame")
    if length > MAX_FRAME:
        raise ProtocolError("frame_too_large")
    if len(data) < 4 + length:
        raise ProtocolError("truncated_frame")
    return data[4 : 4 + length], data[4 + length :]


def sid_hash(sid: str) -> str:
    digest = hashlib.sha256(sid.upper().encode("utf-8")).digest()
    return digest[:4].hex()


def pipe_name(sid: str) -> str:
    return PIPE_PREFIX + sid_hash(sid)


def current_sid() -> str:
    """Return the current user's SID string (S-1-5-...)."""
    import ctypes
    from ctypes import wintypes

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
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

    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(
        kernel32.GetCurrentProcess(), 0x0008, ctypes.byref(token)
    ):
        raise OSError(ctypes.get_last_error(), "OpenProcessToken failed")
    try:
        size = wintypes.DWORD(0)
        advapi32.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if size.value <= 0:
            raise OSError(ctypes.get_last_error(), "GetTokenInformation failed")
        buffer = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(
            token, 1, buffer, size.value, ctypes.byref(size)
        ):
            raise OSError(ctypes.get_last_error(), "GetTokenInformation failed")
        sid_pointer = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        text = wintypes.LPWSTR()
        if not advapi32.ConvertSidToStringSidW(sid_pointer, ctypes.byref(text)):
            raise OSError(ctypes.get_last_error(), "ConvertSidToStringSidW failed")
        try:
            return text.value or ""
        finally:
            kernel32.LocalFree(text)
    finally:
        kernel32.CloseHandle(token)