"""Trusted picker input and in-memory attachment composition for the AI worker."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
import os
import hashlib
import json
from pathlib import Path
import re
from threading import Event

from . import attachment_worker
from .attachment_session import FILE_TOKEN_BUDGET
from .file_attachments import (
    MAX_FILES_PER_MESSAGE,
    Attachment,
    AttachmentError,
    build_prompt_block_details,
)


MAX_SELECTED_PATH_BYTES = 16 * 1024
_WINDOWS_DRIVE = re.compile(r"(?:\\\\\?\\)?[a-z]:", re.IGNORECASE | re.ASCII)
_REFERENCE_TAG = re.compile(r"<(?=/?attachments?\b)", re.IGNORECASE | re.ASCII)


def _is_selected_path(path: str | Path) -> bool:
    if not isinstance(path, (str, Path)):
        return False
    raw = str(path)
    try:
        if "\0" in raw or len(raw.encode("utf-8")) > MAX_SELECTED_PATH_BYTES:
            return False
    except UnicodeEncodeError:
        return False

    candidate = Path(raw)
    if not candidate.is_absolute() or not candidate.name or ".." in candidate.parts:
        return False
    if os.name == "nt":
        return _WINDOWS_DRIVE.fullmatch(candidate.drive) is not None and all(
            ":" not in part for part in candidate.parts[1:]
        )
    return True


def parse_selected_attachment(
    path: str | Path, *, cancel: Event | None = None
) -> attachment_worker.WorkerResult:
    """Accept an absolute path supplied by the Rust native file picker."""

    if cancel is not None and cancel.is_set():
        return attachment_worker.WorkerResult(attachment_worker.RESULT_CANCELLED)
    if not _is_selected_path(path):
        return attachment_worker.WorkerResult(
            attachment_worker.RESULT_ERROR, error_code="invalid_path"
        )

    candidate = Path(path)
    try:
        # A linked/reparse source is outside the file selected in the picker.
        if candidate.is_symlink() or (getattr(candidate.lstat(), "st_file_attributes", 0) & 0x400):
            return attachment_worker.WorkerResult(attachment_worker.RESULT_ERROR, error_code="invalid_path")
    except (OSError, ValueError):
        return attachment_worker.WorkerResult(attachment_worker.RESULT_ERROR, error_code="io_error")
    result = attachment_worker.parse_in_subprocess(path, cancel=cancel, private_path=True)
    if cancel is not None and cancel.is_set():
        return attachment_worker.WorkerResult(attachment_worker.RESULT_CANCELLED)
    return result


def parse_selected_attachments(
    paths: Sequence[str | Path], *, cancel: Event | None = None
) -> tuple[attachment_worker.WorkerResult, ...]:
    """Limit each selection and return per-file results in picker order."""

    if len(paths) > MAX_FILES_PER_MESSAGE:
        raise AttachmentError("too_many_files")
    return tuple(parse_selected_attachment(path, cancel=cancel) for path in paths)


@dataclass(frozen=True, slots=True)
class AttachmentPromptItem:
    name: str = field(repr=False)
    kind: str
    size_bytes: int
    token_estimate: int
    truncated: bool
    skip_code: str


@dataclass(frozen=True, slots=True)
class AttachmentPrompt:
    api_text: str = field(repr=False)
    items: tuple[AttachmentPromptItem, ...]
    token_estimate: int

    @property
    def success(self) -> bool:
        return any(not item.skip_code for item in self.items)


def compose_attachment_prompt(
    question: str,
    attachments: Sequence[Attachment],
    *,
    token_budget: int = FILE_TOKEN_BUDGET,
) -> AttachmentPrompt:
    """Compose a provider-only question and expose the per-file budget decisions."""

    if len(attachments) > MAX_FILES_PER_MESSAGE:
        raise AttachmentError("too_many_files")
    if type(token_budget) is not int or token_budget < 0:
        raise AttachmentError("invalid_budget")

    escaped_attachments = [
        replace(attachment, text=_REFERENCE_TAG.sub("&lt;", attachment.text))
        for attachment in attachments
    ]
    block, details = build_prompt_block_details(escaped_attachments, token_budget)
    items = tuple(
        AttachmentPromptItem(
            name=attachment.name,
            kind=attachment.kind,
            size_bytes=attachment.size_bytes,
            token_estimate=detail.token_estimate,
            truncated=detail.truncated or attachment.truncated,
            skip_code=detail.skip_code,
        )
        for attachment, detail in zip(attachments, details, strict=True)
    )
    api_parts = [question.strip()]
    if any(not item.skip_code for item in items):
        api_parts.append(block)
    text = "\n\n".join(part for part in api_parts if part)
    return AttachmentPrompt(text, items, sum(item.token_estimate for item in items))


def signature(attachment: Attachment) -> str:
    """Bind a confirmation to the exact parsed data prepared for submission."""
    material = [attachment.name, attachment.kind, attachment.mime_type, attachment.size_bytes,
                attachment.truncated, attachment.text, attachment.descriptor]
    return hashlib.sha256(json.dumps(material, ensure_ascii=False).encode("utf-8")).hexdigest()
