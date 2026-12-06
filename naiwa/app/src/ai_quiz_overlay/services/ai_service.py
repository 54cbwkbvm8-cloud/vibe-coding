"""Versioned AI service over the inherited binary stdin/stdout streams."""

from collections.abc import Callable
from dataclasses import replace
import json
import struct
import sys
from threading import Event, Thread
from typing import BinaryIO

from ..config import AppConfig, get_config_path
from ..credentials import CredentialError, delete_api_key, get_api_key_path, load_api_key, save_api_key
from ..platform_support import UnsupportedPlatformError
from .chat_provider import ChatRequest, ProviderRequestError, ProviderUnavailableError
from .chat_session import ASSISTANT_SYSTEM_PROMPT, SYSTEM_PROMPT
from .modern_ai_settings import ModernAISettings, ModernAISettingsStore, SETTINGS_FILE_NAME, require_official_origin
from .persona import apply_persona, record_answer_structure
from .provider_execution import ProviderExecution
from .provider_registry import create_chat_provider

from .deepseek_pricing import estimate_input_cost, load_pricing
from .m4_attachments import compose_attachment_prompt, parse_selected_attachment, signature

VERSION = 2
FRAME_LIMIT = 256 * 1024
TEXT_LIMIT = 2000
HISTORY_LIMIT = 48 * 1024
ANSWER_LIMIT = 512 * 1024
MAX_ID = 2**32 - 1
KEY_LIMIT = 512
TEST_TIMEOUT = 10


class BadFrame(ValueError):
    """An invalid message without verbatim peer data."""


def _read_exact(source: BinaryIO, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = source.read(size - len(data))
        if not chunk:
            raise EOFError
        data.extend(chunk)
    return bytes(data)


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise BadFrame
        result[key] = value
    return result


def _nonfinite(_: str) -> object:
    raise BadFrame


def _check_depth(value: object, depth: int = 0) -> None:
    if depth > 8:
        raise BadFrame
    if isinstance(value, dict):
        for item in value.values():
            _check_depth(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _check_depth(item, depth + 1)
    elif isinstance(value, str):
        value.encode("utf-8")  # Reject escaped, unpaired surrogates too.


def read_frame(source: BinaryIO) -> dict:
    size, = struct.unpack(">I", _read_exact(source, 4))
    if not 1 <= size <= FRAME_LIMIT:
        raise BadFrame
    try:
        frame = json.loads(_read_exact(source, size).decode("utf-8"), object_pairs_hook=_unique,
                           parse_constant=_nonfinite)
        _check_depth(frame)
    except (ValueError, RecursionError) as exc:
        raise BadFrame from exc
    if not isinstance(frame, dict):
        raise BadFrame
    return frame


def _id(value: object) -> bool:
    return type(value) is int and 0 < value <= MAX_ID


def _text(value: object, limit: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value.encode("utf-8")) <= limit


def _fields(frame: dict, fields: set[str]) -> bool:
    return set(frame) == {"v", "kind", "id", *fields}


def _valid_key(value: str) -> bool:
    return 1 <= len(value) <= KEY_LIMIT and all(33 <= ord(char) <= 126 for char in value)


def _history(value: object) -> bool:
    if not isinstance(value, list) or len(value) > 32 or len(value) % 2:
        return False
    total = 0
    for index, message in enumerate(value):
        if (not isinstance(message, dict) or set(message) != {"role", "content"}
                or message["role"] != ("user" if index % 2 == 0 else "assistant")
                or not _text(message["content"], TEXT_LIMIT if index % 2 == 0 else HISTORY_LIMIT)):
            return False
        total += len(message["content"].encode("utf-8"))
    return total <= HISTORY_LIMIT


def _attached_files(frame: dict) -> bool:
    fields = {"session", "text", "history"}
    if _fields(frame, fields):
        return True
    if not _fields(frame, fields | {"attachments"}):
        return False
    selected = frame["attachments"]
    return isinstance(selected, list) and 1 <= len(selected) <= 5 and all(
        isinstance(item, dict) and set(item) == {"path", "signature"}
        and _text(item["path"], 16 * 1024) and isinstance(item["signature"], str)
        and len(item["signature"]) == 64 and all(char in "0123456789abcdef" for char in item["signature"])
        for item in selected
    )


class AIService:
    def __init__(self, read_config: Callable[[], AppConfig], read_key: Callable[[], str | None],
                 key_exists: Callable[[], bool], write_key: Callable[[str], None] | None = None,
                 *, settings: ModernAISettingsStore | None = None,
                 delete_key: Callable[[], None] | None = None) -> None:
        self.read_config = read_config
        self.read_key = read_key
        self.key_exists = key_exists
        self.write_key = write_key
        self.settings = settings
        self.delete_key = delete_key

    def serve(self, source: BinaryIO, sink: BinaryIO) -> int:
        def reply(kind: str, **fields: object) -> None:
            body = json.dumps({"v": VERSION, "kind": kind, **fields},
                              ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(body) > FRAME_LIMIT:
                raise BadFrame
            sink.write(struct.pack(">I", len(body)) + body)
            sink.flush()

        reply("hello")
        try:
            frame = read_frame(source)
        except EOFError:
            return 0
        except BadFrame:
            return 2
        request_id = frame.get("id")
        if not _id(request_id):
            return 2
        if type(frame.get("v")) is not int or frame["v"] != VERSION:
            reply("rejected", id=request_id, code="bad_version")
            return 0
        kind = frame.get("kind")
        if kind == "shutdown" and _fields(frame, set()):
            reply("closed", id=request_id)
        elif (kind == "save_key" and self.write_key and _fields(frame, {"key"})
              and _text(frame["key"], KEY_LIMIT)):
            self._save_key(reply, request_id, frame.pop("key").strip())
        elif kind == "delete_key" and self.delete_key and _fields(frame, set()):
            self._delete_key(reply, request_id)
        elif self.settings is not None and (
            (kind in ("settings_get", "settings_reset") and _fields(frame, set()))
            or (kind == "settings_update" and _fields(frame, {"settings"}))
        ):
            self._settings(reply, request_id, kind, frame.get("settings"))
        elif kind == "test_connection" and _fields(frame, set()):
            self._test_connection(reply, request_id)
        elif kind in ("health", "config", "capabilities") and _fields(frame, set()):
            self._status(reply, request_id)
        elif kind == "preview_attachment" and _fields(frame, {"path"}) and _text(frame["path"], 16 * 1024):
            self._preview_attachment(reply, request_id, frame["path"])
        elif (kind == "start" and _attached_files(frame)
              and _id(frame["session"]) and _text(frame["text"], TEXT_LIMIT) and _history(frame["history"])):
            self._start(source, reply, frame)
        else:
            reply("rejected", id=request_id, code="bad_input")
        return 0

    def _configuration(self) -> tuple[AppConfig, str | None]:
        if self.settings is None:
            return self.read_config(), None
        snapshot = self.settings.read()
        return snapshot.runtime(), snapshot.settings.system_prompt

    def _credential(self, config: AppConfig) -> str | None:
        if self.settings is not None:
            require_official_origin(config)
        key = self.read_key()
        if key is not None and not _valid_key(key):
            raise CredentialError("invalid stored API key")
        return key

    def _save_key(self, reply: Callable, request_id: int, key: str) -> None:
        if not _valid_key(key):
            reply("rejected", id=request_id, code="bad_input")
            return
        if self.settings is not None:
            try:
                self._configuration()
            except (ValueError, OSError, RuntimeError):
                reply("rejected", id=request_id, code="config_error")
                return
        try:
            self.write_key(key)
        except (CredentialError, UnsupportedPlatformError, OSError):
            reply("rejected", id=request_id, code="credential_error")
        else:
            reply("saved", id=request_id)

    def _delete_key(self, reply: Callable, request_id: int) -> None:
        try:
            self.delete_key()
        except (CredentialError, UnsupportedPlatformError, OSError):
            reply("rejected", id=request_id, code="credential_error")
        else:
            reply("deleted", id=request_id)

    def _settings(self, reply: Callable, request_id: int, kind: str, fields: object) -> None:
        try:
            updated = ModernAISettings.parse(fields) if kind == "settings_update" else ModernAISettings()
        except ValueError:
            reply("rejected", id=request_id, code="bad_input")
            return
        try:
            credential = "configured" if self.key_exists() else "missing"
            if kind == "settings_get":
                snapshot = self.settings.read()
                settings, source = snapshot.settings, snapshot.source
            else:
                self.settings.write(updated)
                settings, source = updated, "saved"
            data = {**settings.document(), "source": source, "credential": credential}
        except (OSError, RuntimeError):
            reply("rejected", id=request_id, code="config_error")
        else:
            reply("settings", id=request_id, data=data)

    def _status(self, reply: Callable, request_id: int) -> None:
        try:
            config, _ = self._configuration()
            provider = create_chat_provider(config.access_method)
            reply("ready", id=request_id, data={
                "credential": "configured" if self.key_exists() else "missing",
                "model": config.model,
                "mode": config.work_mode,
                "streaming": provider.capabilities.streaming,
                "images": provider.capabilities.images and provider.image_support_error(config.model) is None,
                "timeout_seconds": config.timeout_seconds,
            })
        except (ValueError, OSError, RuntimeError):
            reply("rejected", id=request_id, code="config_error")

    def _test_connection(self, reply: Callable, request_id: int) -> None:
        try:
            config, _ = self._configuration()
            provider = create_chat_provider(config.access_method)
            key = self._credential(config)
        except (CredentialError, UnsupportedPlatformError):
            reply("rejected", id=request_id, code="credential_error")
            return
        except ProviderUnavailableError:
            reply("rejected", id=request_id, code="provider_unavailable")
            return
        except (ValueError, OSError, RuntimeError):
            reply("rejected", id=request_id, code="config_error")
            return
        if key is None:
            reply("rejected", id=request_id, code="credential_missing")
            return

        probe = replace(config, timeout_seconds=min(config.timeout_seconds, TEST_TIMEOUT))
        request = ChatRequest(probe, key, [{"role": "user", "content": "Reply with OK."}], max_tokens=1)
        received = 0

        def limit_response(text: str) -> None:
            nonlocal received
            received += len(text.encode("utf-8"))
            if received > 4096:
                raise ProviderRequestError("connection test response exceeds its limit", "response_limit")

        result = ProviderExecution(provider, request).run(limit_response)
        if result is not None and result.status == "completed" and result.answer.strip():
            reply("connection_tested", id=request_id)
        else:
            reply("rejected", id=request_id, code=(result.code if result else None) or "invalid_response")

    def _preview_attachment(self, reply: Callable, request_id: int, path: str) -> None:
        result = parse_selected_attachment(path)
        if result.attachment is None:
            reply("attachment_preview", id=request_id, data={
                "state": result.code, "reason": result.error_code or result.code
            })
            return
        item = result.attachment
        prompt = compose_attachment_prompt("", [item])
        info = prompt.items[0]
        # Render a bounded plain-text excerpt. The full payload never leaves the worker.
        cost = None
        pricing_date = None
        try:
            config, _ = self._configuration()
            value = estimate_input_cost(info.token_estimate, config.model)
            if value is not None:
                cost = value.cost_cny
                pricing_date = load_pricing().get("read_date")
        except (OSError, ValueError, RuntimeError):
            pass
        reply("attachment_preview", id=request_id, data={
            "state": "ok", "signature": signature(item), "kind": item.kind,
            "size_bytes": item.size_bytes, "estimated_tokens": info.token_estimate,
            "truncated": info.truncated, "preview": item.text[:1000] or item.descriptor[:300],
            "estimated_cny": cost, "pricing_date": pricing_date,
        })

    def _start(self, source: BinaryIO, reply: Callable, frame: dict) -> None:
        identity = {"id": frame["id"], "session": frame["session"]}
        reply("accepted", **identity)
        try:
            config, custom_prompt = self._configuration()
            provider = create_chat_provider(config.access_method)
            key = self._credential(config)
        except (CredentialError, UnsupportedPlatformError):
            reply("failed", **identity, code="credential_error")
            return
        except ProviderUnavailableError:
            reply("failed", **identity, code="provider_unavailable")
            return
        except (ValueError, OSError, RuntimeError):
            reply("failed", **identity, code="config_error")
            return
        if not key:
            reply("failed", **identity, code="credential_missing")
            return

        invalid_control = Event()
        cancelled = Event()
        execution = None

        def watch_control() -> None:
            try:
                control = read_frame(source)
                if not (type(control.get("v")) is int and control["v"] == VERSION
                        and _fields(control, {"session"})
                        and control.get("kind") in ("cancel", "shutdown")
                        and _id(control["id"]) and _id(control["session"])
                        and control["id"] == identity["id"] and control["session"] == identity["session"]):
                    invalid_control.set()
            except BadFrame:
                invalid_control.set()
            except (EOFError, OSError):
                pass
            cancelled.set()
            if execution is not None:
                execution.stop()

        Thread(target=watch_control, daemon=True).start()
        question = frame["text"]
        attachments = []
        for item in frame.get("attachments", []):
            parsed = parse_selected_attachment(item["path"], cancel=cancelled)
            if invalid_control.is_set():
                reply("failed", **identity, code="bad_input")
                return
            if cancelled.is_set():
                reply("cancelled", **identity)
                return
            if parsed.attachment is None or signature(parsed.attachment) != item["signature"]:
                reply("failed", **identity, code="attachment_changed")
                return
            attachments.append(parsed.attachment)
        if attachments:
            prompt = compose_attachment_prompt(question, attachments)
            if not prompt.success:
                reply("failed", **identity, code="attachment_invalid")
                return
            question = prompt.api_text
        quiz = config.work_mode == "quiz"
        system_prompt = custom_prompt if custom_prompt is not None else (SYSTEM_PROMPT if quiz else ASSISTANT_SYSTEM_PROMPT)
        context = [{"role": "system", "content": system_prompt},
                   *frame["history"], {"role": "user", "content": question}]
        context = apply_persona(context, config.persona, "quiz" if quiz else "assistant")
        execution = ProviderExecution(provider, ChatRequest(config, key, context))
        if cancelled.is_set():
            execution.stop()

        sequence = 0
        total = 0

        def emit(text: str) -> None:
            nonlocal sequence, total
            total += len(text.encode("utf-8"))
            if total > ANSWER_LIMIT or sequence >= 16000:
                raise ProviderRequestError("回答超出长度限制。", "response_limit")
            for start in range(0, len(text), 512):
                reply("chunk", **identity, seq=sequence, text=text[start:start + 512])
                sequence += 1

        result = execution.run(emit)
        if invalid_control.is_set():
            reply("failed", **identity, code="bad_input")
        elif result is not None:
            if result.status == "completed" and not result.answer.strip():
                reply("failed", **identity, code="invalid_response")
                return
            if result.status == "completed":
                record_answer_structure("quiz" if quiz else "assistant", result.answer)
            error = {"code": result.code} if result.code else {}
            reply(result.status, **identity, **error)


def run_stdio(service: AIService) -> int:
    # The control reader uses unbuffered reads so it holds no interpreter
    # BufferedReader lock when the one-shot worker exits after its terminal.
    try:
        return service.serve(sys.stdin.buffer.raw, sys.stdout.buffer)
    except (BrokenPipeError, OSError):
        return 2


def main() -> int:
    legacy = get_config_path()
    settings = ModernAISettingsStore(legacy.with_name(SETTINGS_FILE_NAME), legacy)
    return run_stdio(AIService(AppConfig, load_api_key, get_api_key_path().is_file, save_api_key,
                               settings=settings, delete_key=delete_api_key))
