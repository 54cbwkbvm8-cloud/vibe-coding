"""Per-file subprocess parsing with consent, cancel and memory-only state."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot

from ...services.attachment_session import (
    CONSENT_VERSION,
    MAX_FILE_BYTES,
    MAX_FILES,
    AttachmentDraft,
    summary_line,
    total_tokens,
)

Parser = Callable[..., object]


class _ParseWorker(QObject):
    finished = Signal(str, object)

    def __init__(self, draft_id: str, path: str,
                 cancel: threading.Event, parser: Parser) -> None:
        super().__init__()
        self._draft_id = draft_id
        self._path = path
        self._cancel = cancel
        self._parser = parser

    @Slot()
    def run(self) -> None:
        try:
            result = self._parser(self._path, cancel=self._cancel)
        except Exception:
            from ...services.attachment_worker import WorkerResult
            result = WorkerResult("crashed", None, "parse_failed")
        self.finished.emit(self._draft_id, result)


class AttachmentManager(QObject):
    changed = Signal()
    consent_required = Signal(list)
    notice = Signal(str)

    def __init__(self, parent=None, parser: Parser | None = None,
                 consent_version: int = 0) -> None:
        super().__init__(parent)
        self._parser = parser
        self._consent_version = int(consent_version)
        self._drafts: list[AttachmentDraft] = []
        self._threads: dict[str, tuple[QThread, _ParseWorker]] = {}
        self._pending_consent: list[str] = []

    # -- consent -----------------------------------------------------
    @property
    def consented(self) -> bool:
        return self._consent_version >= CONSENT_VERSION

    def set_consent_version(self, value: int) -> None:
        self._consent_version = int(value)

    def grant_consent(self, paths: list[str] | None = None) -> None:
        self._consent_version = CONSENT_VERSION
        pending = paths if paths is not None else self._pending_consent
        self._pending_consent = []
        if pending:
            self.add_paths(pending)

    def decline_consent(self) -> None:
        self._pending_consent = []

    def revoke_consent(self) -> None:
        self._consent_version = 0
        self.clear()

    # -- collection --------------------------------------------------
    @property
    def drafts(self) -> list[AttachmentDraft]:
        return list(self._drafts)

    @property
    def has_parsing(self) -> bool:
        return any(draft.status == "parsing" for draft in self._drafts)

    @property
    def ready_drafts(self) -> list[AttachmentDraft]:
        return [draft for draft in self._drafts if draft.ready]

    @property
    def tokens(self) -> int:
        return total_tokens(self._drafts)

    def summary(self) -> str:
        return summary_line(self._drafts)

    def _parser_callable(self) -> Parser:
        if self._parser is not None:
            return self._parser
        from ...services.attachment_worker import parse_in_subprocess
        return parse_in_subprocess

    def add_paths(self, paths: list[str]) -> None:
        if not paths:
            return
        if not self.consented:
            self._pending_consent = [str(path) for path in paths]
            self.consent_required.emit(list(self._pending_consent))
            return
        accepted: list[str] = []
        for raw in paths:
            path = Path(raw)
            if not path.is_file():
                self.notice.emit("只能添加文件，不能添加文件夹。")
                continue
            try:
                size = path.stat().st_size
            except OSError:
                self.notice.emit("无法读取所选文件。")
                continue
            if size <= 0:
                self.notice.emit(f"“{path.name}”是空文件，已跳过。")
                continue
            if size > MAX_FILE_BYTES:
                self.notice.emit(f"“{path.name}”超过 20 MiB，已跳过。")
                continue
            if any(draft.path == str(path) for draft in self._drafts):
                continue
            if len(self._drafts) + len(accepted) >= MAX_FILES:
                self.notice.emit(f"每条消息最多 {MAX_FILES} 个文件。")
                break
            accepted.append(str(path))
        for raw in accepted:
            self._start(raw)
        if accepted:
            self.changed.emit()

    def _start(self, path: str) -> None:
        draft = AttachmentDraft(
            id=uuid.uuid4().hex[:12],
            path=path,
            name=Path(path).name,
            size_bytes=Path(path).stat().st_size,
            cancel_event=threading.Event(),
        )
        self._drafts.append(draft)
        thread = QThread(self)
        worker = _ParseWorker(
            draft.id, path, draft.cancel_event, self._parser_callable())
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_finished)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self._threads[draft.id] = (thread, worker)
        thread.start()

    @Slot(str, object)
    def _on_finished(self, draft_id: str, result) -> None:
        entry = self._threads.pop(draft_id, None)
        if entry is not None:
            entry[0].quit()
            entry[0].wait(500)
        draft = next((d for d in self._drafts if d.id == draft_id), None)
        if draft is None:
            return
        code = getattr(result, "code", "crashed")
        if code == "ok":
            draft.attachment = getattr(result, "attachment", None)
            draft.status = "ready" if draft.attachment is not None else "error"
            draft.error_code = ""
            if draft.attachment is not None:
                draft.size_bytes = draft.attachment.size_bytes
        elif code == "cancelled":
            draft.status = "cancelled"
        else:
            draft.status = "error"
            draft.error_code = getattr(result, "error_code", code) or code
        self.changed.emit()

    def remove(self, draft_id: str) -> None:
        draft = next((d for d in self._drafts if d.id == draft_id), None)
        if draft is None:
            return
        if draft.status == "parsing" and draft.cancel_event is not None:
            draft.cancel_event.set()
        entry = self._threads.pop(draft_id, None)
        if entry is not None:
            entry[0].quit()
        self._drafts = [d for d in self._drafts if d.id != draft_id]
        self.changed.emit()

    def cancel(self, draft_id: str) -> None:
        draft = next((d for d in self._drafts if d.id == draft_id), None)
        if draft is not None and draft.cancel_event is not None:
            draft.cancel_event.set()

    def clear(self) -> None:
        for draft in self._drafts:
            if draft.cancel_event is not None:
                draft.cancel_event.set()
            draft.attachment = None
        for thread, _worker in self._threads.values():
            thread.quit()
            thread.wait(1000)
        self._threads.clear()
        self._drafts.clear()
        self.changed.emit()

    def shutdown(self) -> None:
        self.clear()