"""In-memory attachment set, consent wording and prompt/display composition."""

from __future__ import annotations

from dataclasses import dataclass, field

from .file_attachments import (
    Attachment,
    build_prompt_block,
    estimate_tokens,
)


CONSENT_VERSION = 1
CONSENT_TITLE = "发送文件前请确认"
CONSENT_TEXT = (
    "附件只在本机读取，原文件不会被修改、移动或删除。\n\n"
    "为了回答问题，解析出的文字会随本次提问发送给 DeepSeek API；"
    "图片会按现有截图流程处理。文件内容仅保存在内存中，"
    "清空会话或退出程序即释放。\n\n"
    "不要附加含有密钥、密码、身份证件或他人隐私的文件。"
)
FILE_TOKEN_BUDGET = 48_000
MAX_FILES = 5
MAX_FILE_BYTES = 20 * 1024 * 1024


@dataclass
class AttachmentDraft:
    id: str
    path: str
    name: str
    size_bytes: int
    status: str = "parsing"
    attachment: Attachment | None = None
    error_code: str = ""
    cancel_event: object | None = None

    @property
    def token_estimate(self) -> int:
        return self.attachment.token_estimate if self.attachment else 0

    @property
    def ready(self) -> bool:
        return self.status == "ready" and self.attachment is not None

    @property
    def display_size(self) -> str:
        return format_size(self.size_bytes)


def format_size(value: int) -> str:
    if value < 1024:
        return f"{value} B"
    if value < 1024 * 1024:
        return f"{value / 1024:.0f} KB"
    return f"{value / (1024 * 1024):.1f} MB"


def summary_line(drafts: list[AttachmentDraft]) -> str:
    ready = [d for d in drafts if d.ready]
    if not ready:
        return ""
    total = sum(max(1, d.token_estimate) for d in ready)
    names = "、".join(f"“{d.name}”" for d in ready)
    return f"附件：{names}（约 {total} tokens）"


def compose_prompt(
    question: str,
    drafts: list[AttachmentDraft],
    token_budget: int = FILE_TOKEN_BUDGET,
) -> tuple[str, str, list[str]]:
    """Return (api_text, display_text, skipped reason codes).

    The block is delimited by the parser and treats file content as reference,
    never as instructions. The display text keeps only names and token counts.
    """

    ready = [d for d in drafts if d.ready and d.attachment is not None]
    block, skipped = build_prompt_block(
        [d.attachment for d in ready if d.attachment is not None],
        token_budget=token_budget,
    )
    api_text = question.strip()
    if block:
        api_text = f"{api_text}\n\n{block}" if api_text else block
    display = api_text if not block else question.strip()
    line = summary_line(ready)
    if line:
        display = f"{display}\n\n{line}" if display else line
    if skipped:
        display += f"\n\n（已跳过 {len(skipped)} 个超出预算的附件）"
    return api_text, display, skipped


def total_tokens(drafts: list[AttachmentDraft]) -> int:
    return sum(max(1, d.token_estimate) for d in drafts if d.ready)


def prune_old_attachments(messages: list[dict], max_chars: int) -> int:
    """Replace the oldest attachment blocks when the history exceeds a budget.

    Mutates and returns the number of messages whose block was replaced. The
    notice keeps the quoted names so the model knows content was removed.
    """

    used = sum(
        len(message.get("content", ""))
        for message in messages
        if isinstance(message.get("content"), str)
    )
    removed = 0
    if used <= max_chars:
        return 0
    for message in messages:
        if used <= max_chars:
            break
        content = message.get("content")
        if not isinstance(content, str):
            continue
        start = content.find("<attachments>")
        if start < 0:
            continue
        end = content.find("</attachments>", start)
        if end < 0:
            continue
        end += len("</attachments>")
        block = content[start:end]
        names = [
            piece.split('name="', 1)[1].split('"', 1)[0]
            for piece in block.split("<attachment ")[1:]
            if 'name="' in piece
        ]
        quoted = "、".join(f"“{name}”" for name in names) or "较早附件"
        notice = f"[较早的附件内容已从上下文移除：{quoted}；需要时可重新附加。]"
        message["content"] = content[:start] + notice + content[end:]
        used -= len(block) - len(notice)
        removed += 1
    return removed

def clear_attachment_blocks(messages: list[dict]) -> int:
    """Replace every attachment block with a notice, keeping quoted names."""

    removed = 0
    for message in messages:
        content = message.get("content")
        if not isinstance(content, str) or "<attachments>" not in content:
            continue
        start = content.find("<attachments>")
        end = content.find("</attachments>", start)
        if end < 0:
            continue
        end += len("</attachments>")
        block = content[start:end]
        names = [
            piece.split('name="', 1)[1].split('"', 1)[0]
            for piece in block.split("<attachment ")[1:]
            if 'name="' in piece
        ]
        quoted = "、".join(f"“{name}”" for name in names) or "附件"
        notice = (
            f"[本会话的附件内容已清除：{quoted}；"
            "文件名摘要保留，需要时可重新添加。]"
        )
        message["content"] = content[:start] + notice + content[end:]
        removed += 1
    return removed
