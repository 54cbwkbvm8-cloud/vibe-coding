"""隔离子进程入口：解析一个文件并输出单行 JSON。

由源码的 ``python -I`` 或随包独立解析程序调用。
正常输出恰好一行 JSON：

* 成功：``{"ok": true, "attachment": {...}}``
* 失败：``{"ok": false, "error": "<稳定错误码>"}``

不输出摘要、路径、文件名、文件内容或 traceback。

测试钩子（仅在 argv 中出现时生效）：

* ``--sleep-ms N``：解析前休眠 N 毫秒（也可放在分配内存之后）。
* ``--allocate-mb N``：解析前分配并持有 N MiB 的 bytes 缓冲区。
* ``--crash``：在输出任何内容前调用 ``os._exit(3)``。

为避免一次性申请过大内存后监控来不及反应，``--allocate-mb`` 在
``--sleep-ms`` 之前执行，让缓冲区在休眠期间保持存活。
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path


def _import_source_root() -> None:
    """在 ``python -I`` 下把 ``<repo>/app/src`` 加回 sys.path。

    优先使用任务约定的 ``parents[3] / "app" / "src"``，同时兼容实际
    文件位置（``<repo>/app/src/ai_quiz_overlay/services/``）。
    """

    resolved = Path(__file__).resolve()
    candidates = (
        resolved.parents[3] / "app" / "src",
        resolved.parents[4] / "app" / "src",
        resolved.parents[2],
    )
    for candidate in candidates:
        if (
            candidate / "ai_quiz_overlay" / "services"
            / "file_attachments.py"
        ).is_file():
            entry = str(candidate)
            if entry not in sys.path:
                sys.path.insert(0, entry)
            return


if not getattr(sys, "frozen", False):
    _import_source_root()

from ai_quiz_overlay.services.file_attachments import (  # noqa: E402
    AttachmentError,
    parse_path,
)


def _hook_int(arguments: list[str], flag: str) -> int | None:
    try:
        index = arguments.index(flag)
    except ValueError:
        return None
    if index + 1 >= len(arguments):
        return None
    try:
        value = int(arguments[index + 1])
    except (TypeError, ValueError):
        return None
    return max(0, value)


def _write_payload(payload: dict[str, object]) -> None:
    line = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )
    sys.stdout.buffer.write(line.encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()


def _attachment_payload(attachment: object) -> dict[str, object]:
    return dict(asdict(attachment))


def main(argv: list[str]) -> int:
    arguments = list(argv[1:])
    path = arguments[0] if arguments else ""
    hooks = [] if getattr(sys, "frozen", False) else arguments[1:]
    if path == "--stdin-path":
        raw_path = sys.stdin.buffer.read(16 * 1024 + 1)
        try:
            if not raw_path or len(raw_path) > 16 * 1024 or b"\0" in raw_path:
                raise ValueError
            path = raw_path.decode("utf-8")
        except ValueError:
            _write_payload({"ok": False, "error": "invalid_path"})
            return 0

    if "--crash" in hooks:
        os._exit(3)

    allocate_mb = _hook_int(hooks, "--allocate-mb")
    sleep_ms = _hook_int(hooks, "--sleep-ms")

    held_buffer = b""
    try:
        if allocate_mb:
            size = allocate_mb * 1024 * 1024
            held_buffer = bytearray(size)
            # 每个内存页写入一个字节，迫使页面成为私有常驻页；只读零页
            # 会被 Windows 映射到共享零页，工作集监控看不到分配。
            page_count = (size + 4095) // 4096
            held_buffer[::4096] = b"\x01" * page_count
        if sleep_ms:
            time.sleep(sleep_ms / 1000.0)
        attachment = parse_path(path)
    except AttachmentError as error:
        _write_payload({"ok": False, "error": error.code})
        return 0
    except MemoryError:
        # 内存上限触发的分配失败与工作集兜底统一归为 memory。
        _write_payload({"ok": False, "error": "memory"})
        return 0
    except Exception:
        _write_payload({"ok": False, "error": "parse_failed"})
        return 0

    # 保持缓冲到成功输出之后再释放。
    _write_payload(
        {"ok": True, "attachment": _attachment_payload(attachment)}
    )
    del held_buffer
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
