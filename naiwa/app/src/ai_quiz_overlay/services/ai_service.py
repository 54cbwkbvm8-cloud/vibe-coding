"""Versioned AI service over the inherited binary stdin/stdout streams."""

from collections.abc import Callable
import json
import struct
import sys
from threading import Event, Thread
from typing import BinaryIO

from ..config import AppConfig, load_config, validate_base_url
from ..credentials import CredentialError, get_api_key_path, load_api_key, save_api_key
from .chat_provider import ChatRequest, ProviderRequestError, ProviderUnavailableError
from .chat_session import ASSISTANT_SYSTEM_PROMPT, SYSTEM_PROMPT
from .persona import apply_persona, record_answer_structure
from .provider_execution import ProviderExecution
from .provider_registry import create_chat_provider

VERSION = 2
FRAME_LIMIT = 256 * 1024
TEXT_LIMIT = 2000
HISTORY_LIMIT = 48 * 1024
ANSWER_LIMIT = 512 * 1024
MAX_ID = 2**32 - 1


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


class AIService:
    def __init__(self, read_config: Callable[[], AppConfig], read_key: Callable[[], str | None],
                 key_exists: Callable[[], bool], write_key: Callable[[str], None] | None = None) -> None:
        self.read_config = read_config
        self.read_key = read_key
        self.key_exists = key_exists
        self.write_key = write_key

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
        elif kind == "save_key" and self.write_key and _fields(frame, {"key"}) and _text(frame["key"], 512):
            key = frame.pop("key").strip()
            if not (key.isascii() and all(33 <= ord(char) <= 126 for char in key)):
                reply("rejected", id=request_id, code="bad_input")
                return 0
            try:
                self.write_key(key)
            except (CredentialError, OSError):
                reply("rejected", id=request_id, code="credential_error")
            else:
                reply("saved", id=request_id)
        elif kind in ("health", "config", "capabilities") and _fields(frame, set()):
            self._status(reply, request_id)
        elif (kind == "start" and _fields(frame, {"session", "text", "history"})
              and _id(frame["session"]) and _text(frame["text"], TEXT_LIMIT) and _history(frame["history"])):
            self._start(source, reply, frame)
        else:
            reply("rejected", id=request_id, code="bad_input")
        return 0

    def _status(self, reply: Callable, request_id: int) -> None:
        try:
            config = self.read_config()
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

    def _start(self, source: BinaryIO, reply: Callable, frame: dict) -> None:
        identity = {"id": frame["id"], "session": frame["session"]}
        reply("accepted", **identity)
        try:
            config = self.read_config()
            provider = create_chat_provider(config.access_method)
            key = self.read_key()
        except CredentialError:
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

        quiz = config.work_mode == "quiz"
        context = [{"role": "system", "content": SYSTEM_PROMPT if quiz else ASSISTANT_SYSTEM_PROMPT},
                   *frame["history"], {"role": "user", "content": frame["text"]}]
        context = apply_persona(context, config.persona, "quiz" if quiz else "assistant")
        execution = ProviderExecution(provider, ChatRequest(config, key, context))

        invalid_control = Event()

        def watch_control() -> None:
            try:
                control = read_frame(source)
                if (type(control.get("v")) is int and control["v"] == VERSION
                        and _fields(control, {"session"})
                        and control.get("kind") in ("cancel", "shutdown")
                        and _id(control["id"]) and _id(control["session"])
                        and control["id"] == identity["id"] and control["session"] == identity["session"]):
                    execution.stop()
                    return
                invalid_control.set()
            except BadFrame:
                invalid_control.set()
            except (EOFError, OSError):
                pass
            execution.stop()

        Thread(target=watch_control, daemon=True).start()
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


def _read_production_config() -> AppConfig:
    config = load_config(persist=False)
    validate_base_url(config.base_url)
    return config


def run_stdio(service: AIService) -> int:
    # The control reader uses unbuffered reads so it holds no interpreter
    # BufferedReader lock when the one-shot worker exits after its terminal.
    try:
        return service.serve(sys.stdin.buffer.raw, sys.stdout.buffer)
    except (BrokenPipeError, OSError):
        return 2


def main() -> int:
    return run_stdio(AIService(_read_production_config, load_api_key, get_api_key_path().is_file, save_api_key))
