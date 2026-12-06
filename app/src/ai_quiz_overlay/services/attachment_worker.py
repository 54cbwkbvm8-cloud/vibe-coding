"""在隔离子进程中解析文件附件。

父进程只负责启动、限时、限内存和取消子进程，再把子进程输出的单行 JSON
还原成 :class:`Attachment`。任何情况下都不会把文件路径、文件名、文件内容
或解析器异常文本写入结果、父进程 stdout 或日志。

源码使用 ``python -I`` 启动同目录的解析脚本。发布包使用随包解析程序。
两个入口均只输出一行 JSON。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .file_attachments import Attachment


# 稳定的公共结果码。
RESULT_OK = "ok"
RESULT_TIMEOUT = "timeout"
RESULT_CANCELLED = "cancelled"
RESULT_CRASHED = "crashed"
RESULT_MEMORY = "memory"
RESULT_ERROR = "error"

DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MEMORY_MB = 384

_MONITOR_INTERVAL_S = 0.05
_CANCEL_GRACE_S = 0.5
_ERROR_CODE_PATTERN = re.compile(r"[a-z0-9_]{1,40}")
_FALLBACK_ERROR_CODE = "parse_failed"

_CHILD_PATH = Path(__file__).resolve().with_name(
    "attachment_worker_child.py"
)
_BUNDLED_WORKER_NAME = "naiwa-attachment-worker.exe"

_CREATE_NO_WINDOW = (
    getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    if os.name == "nt"
    else 0
)

# Windows Job Object 常量。
_JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


@dataclass(frozen=True, slots=True)
class WorkerResult:
    """一次子进程解析的结果。

    ``code`` 是稳定结果码：``ok``、``timeout``、``cancelled``、
    ``crashed``、``memory`` 或 ``error``。``error_code`` 只在
    ``code == "error"`` 时给出子进程报告的通用错误码。
    """

    code: str
    attachment: Attachment | None = None
    error_code: str = ""


def parse_in_subprocess(
    path: str | Path,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    memory_mb: int = DEFAULT_MEMORY_MB,
    cancel: threading.Event | None = None,
    extra_args: list[str] | tuple[str, ...] = (),
    *,
    private_path: bool = False,
) -> WorkerResult:
    """在隔离子进程中只读解析一个文件。

    ``cancel`` 可以是 :class:`threading.Event`，大约每 50 毫秒轮询一次，
    置位后终止子进程并返回 ``cancelled``。

    ``extra_args`` 仅供测试注入子进程测试钩子（``--sleep-ms``、
    ``--allocate-mb``、``--crash``），正常调用应保持为空。
    """

    path_arg = "--stdin-path" if private_path else str(path)
    if getattr(sys, "frozen", False):
        bundled_worker = Path(sys.executable).with_name(_BUNDLED_WORKER_NAME)
        command = [str(bundled_worker), path_arg]
    else:
        command = [sys.executable, "-I", str(_CHILD_PATH), path_arg]
        command.extend(str(argument) for argument in extra_args)

    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE if private_path else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            shell=False,
            creationflags=_CREATE_NO_WINDOW,
        )
    except (OSError, ValueError):
        return WorkerResult(code=RESULT_CRASHED)

    state = _TerminationState()
    stop_event = threading.Event()
    job = _apply_job_memory_limit(process, memory_mb)
    memory_cap_bytes = None
    if (
        os.name == "nt"
        and job is None
        and isinstance(memory_mb, int)
        and memory_mb > 0
    ):
        memory_cap_bytes = memory_mb * 1024 * 1024

    monitor = threading.Thread(
        target=_monitor_process,
        args=(process, cancel, state, stop_event, memory_cap_bytes),
        name="attachment-worker-monitor",
        daemon=True,
    )
    monitor.start()

    stdout = b""
    try:
        try:
            stdout, _stderr = process.communicate(input=str(path).encode("utf-8") if private_path else None, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            state.set(RESULT_TIMEOUT)
            _force_kill(process)
            try:
                stdout, _stderr = process.communicate(timeout=2.0)
            except subprocess.TimeoutExpired:
                stdout = b""
    finally:
        stop_event.set()
        monitor.join(timeout=1.0)
        if job is not None:
            _close_job(job)
        if process.poll() is None:
            _force_kill(process)

    reason = state.reason
    if reason in (RESULT_TIMEOUT, RESULT_CANCELLED, RESULT_MEMORY):
        return WorkerResult(code=reason)

    if process.returncode != 0:
        # STATUS_NO_MEMORY 等原生分配失败也归为内存超限。
        if process.returncode in (0xC0000017, -1073741801):
            return WorkerResult(code=RESULT_MEMORY)
        return WorkerResult(code=RESULT_CRASHED)

    return _decode_child_output(stdout)


def parse_paths_in_subprocesses(
    paths: list[str | Path] | tuple[str | Path, ...],
    timeout_s: float = DEFAULT_TIMEOUT_S,
    memory_mb: int = DEFAULT_MEMORY_MB,
    cancel: threading.Event | None = None,
) -> list[WorkerResult]:
    """按顺序逐个子进程解析多个文件。"""

    return [
        parse_in_subprocess(
            path,
            timeout_s=timeout_s,
            memory_mb=memory_mb,
            cancel=cancel,
        )
        for path in paths
    ]


class _TerminationState:
    """在监控线程和主线程之间传递终止原因，先写入者优先。"""

    __slots__ = ("_lock", "_reason")

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._reason = ""

    def set(self, reason: str) -> None:
        with self._lock:
            if not self._reason:
                self._reason = reason

    @property
    def reason(self) -> str:
        with self._lock:
            return self._reason


def _is_cancelled(cancel: object | None) -> bool:
    if cancel is None:
        return False
    is_set = getattr(cancel, "is_set", None)
    if not callable(is_set):
        return False
    try:
        return bool(is_set())
    except Exception:
        return True


def _force_kill(process: subprocess.Popen) -> None:
    try:
        process.kill()
    except (OSError, ValueError):
        pass


def _stop_child(process: subprocess.Popen) -> None:
    """先 terminate，短暂宽限后 kill，确保子进程退出。"""

    try:
        process.terminate()
    except (OSError, ValueError):
        return
    deadline = time.monotonic() + _CANCEL_GRACE_S
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return
        time.sleep(0.02)
    if process.poll() is None:
        _force_kill(process)


def _monitor_process(
    process: subprocess.Popen,
    cancel: object | None,
    state: _TerminationState,
    stop_event: threading.Event,
    memory_cap_bytes: int | None,
) -> None:
    """轮询取消事件，并在需要时轮询子进程工作集。"""

    probe = (
        _ProcessTreeProbe(process.pid)
        if memory_cap_bytes is not None
        else None
    )
    try:
        while not stop_event.is_set():
            if state.reason:
                return
            if process.poll() is not None:
                return
            if _is_cancelled(cancel):
                state.set(RESULT_CANCELLED)
                _stop_child(process)
                return
            if probe is not None:
                used = probe.max_working_set()
                if used is not None and used > memory_cap_bytes:
                    state.set(RESULT_MEMORY)
                    _stop_child(process)
                    return
            stop_event.wait(_MONITOR_INTERVAL_S)
    finally:
        if probe is not None:
            probe.close()


def _decode_child_output(stdout: bytes) -> WorkerResult:
    """解析子进程唯一的一行 JSON；空输出或坏 JSON 视为崩溃。"""

    if not stdout:
        return WorkerResult(code=RESULT_CRASHED)
    try:
        payload = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return WorkerResult(code=RESULT_CRASHED)
    if not isinstance(payload, dict):
        return WorkerResult(code=RESULT_CRASHED)

    ok = payload.get("ok")
    if ok is False:
        error_code = _sanitize_error_code(payload.get("error"))
        if error_code in ("memory", "out_of_memory"):
            return WorkerResult(code=RESULT_MEMORY, error_code=error_code)
        return WorkerResult(code=RESULT_ERROR, error_code=error_code)
    if ok is not True:
        return WorkerResult(code=RESULT_CRASHED)

    attachment = _attachment_from_payload(payload.get("attachment"))
    if attachment is None:
        return WorkerResult(code=RESULT_CRASHED)
    return WorkerResult(code=RESULT_OK, attachment=attachment)


def _sanitize_error_code(value: object) -> str:
    if not isinstance(value, str):
        return _FALLBACK_ERROR_CODE
    candidate = value.strip().lower()
    if _ERROR_CODE_PATTERN.fullmatch(candidate):
        return candidate
    return _FALLBACK_ERROR_CODE


def _attachment_from_payload(payload: object) -> Attachment | None:
    """只读取已知字段，未知字段一律忽略。"""

    if not isinstance(payload, dict):
        return None
    name = payload.get("name")
    kind = payload.get("kind")
    mime_type = payload.get("mime_type")
    if not all(
        isinstance(value, str) for value in (name, kind, mime_type)
    ):
        return None

    text = payload.get("text", "")
    descriptor = payload.get("descriptor", "")
    if not isinstance(text, str) or not isinstance(descriptor, str):
        return None
    size_bytes = payload.get("size_bytes", 0)
    token_estimate = payload.get("token_estimate", 0)
    truncated = payload.get("truncated", False)
    if not _is_plain_int(size_bytes):
        return None
    if not _is_plain_int(token_estimate):
        return None
    if not isinstance(truncated, bool):
        return None

    return Attachment(
        name=name,
        kind=kind,
        mime_type=mime_type,
        text=text,
        size_bytes=size_bytes,
        truncated=truncated,
        token_estimate=token_estimate,
        descriptor=descriptor,
    )


def _is_plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


# ---------------------------------------------------------------------------
# Windows 内存上限：Job Object + 工作集兜底
# ---------------------------------------------------------------------------


def _apply_job_memory_limit(
    process: subprocess.Popen,
    memory_mb: int,
) -> object | None:
    """给子进程套上 Job Object 内存上限。

    成功返回 Job Object 句柄；任何一步失败返回 ``None``，调用方应改用
    工作集监控。非 Windows 平台直接返回 ``None``，保证模块可导入可测试。
    """

    if os.name != "nt" or not isinstance(memory_mb, int) or memory_mb <= 0:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class JobBasicLimitInformation(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IoCounters(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_uint64),
                ("WriteOperationCount", ctypes.c_uint64),
                ("OtherOperationCount", ctypes.c_uint64),
                ("ReadTransferCount", ctypes.c_uint64),
                ("WriteTransferCount", ctypes.c_uint64),
                ("OtherTransferCount", ctypes.c_uint64),
            ]

        class JobExtendedLimitInformation(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", JobBasicLimitInformation),
                ("IoInfo", IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = [
            wintypes.LPVOID,
            wintypes.LPCWSTR,
        ]

        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None

        information = JobExtendedLimitInformation()
        information.BasicLimitInformation.LimitFlags = (
            _JOB_OBJECT_LIMIT_PROCESS_MEMORY
        )
        information.ProcessMemoryLimit = memory_mb * 1024 * 1024
        configured = kernel32.SetInformationJobObject(
            job,
            _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(information),
            ctypes.sizeof(information),
        )
        if not configured:
            kernel32.CloseHandle(job)
            return None

        process_handle = wintypes.HANDLE(int(process._handle))
        assigned = kernel32.AssignProcessToJobObject(job, process_handle)
        if not assigned:
            kernel32.CloseHandle(job)
            return None
        return job
    except Exception:
        return None


def _close_job(job: object) -> None:
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CloseHandle(job)
    except Exception:
        pass


_WINDOWS_MEMORY_API: object | None = None
_TOOLHELP_SNAPPROCESS = 0x00000002


def _windows_memory_api():
    """懒加载 psapi/Toolhelp32 接口；失败时返回 ``None``。"""

    global _WINDOWS_MEMORY_API
    if _WINDOWS_MEMORY_API is not None:
        return _WINDOWS_MEMORY_API or None
    try:
        import ctypes
        import types
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        class ProcessEntry32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.CreateToolhelp32Snapshot.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
        ]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32FirstW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessEntry32W),
        ]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessEntry32W),
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]

        _WINDOWS_MEMORY_API = types.SimpleNamespace(
            ctypes=ctypes,
            kernel32=kernel32,
            psapi=psapi,
            counters=ProcessMemoryCounters,
            entry=ProcessEntry32W,
            invalid_handle=ctypes.c_void_p(-1).value,
        )
    except Exception:
        _WINDOWS_MEMORY_API = False
    return _WINDOWS_MEMORY_API or None


class _ProcessTreeProbe:
    """轮询子进程及其后代的工作集。

    Windows 的 venv ``python.exe`` 是一个启动器，会再启动真正的解释器，
    因此只盯 ``Popen.pid`` 会漏掉实际解析进程；这里通过 Toolhelp32 枚举
    后代进程并取其中最大的工作集。
    """

    __slots__ = ("_root_pid", "_api", "_handles")

    def __init__(self, pid: int) -> None:
        self._root_pid = int(pid)
        self._handles: dict[int, object] = {}
        self._api = (
            _windows_memory_api() if os.name == "nt" else None
        )

    def _tree_pids(self) -> set[int]:
        pids = {self._root_pid}
        api = self._api
        if api is None:
            return pids
        snapshot = None
        try:
            snapshot = api.kernel32.CreateToolhelp32Snapshot(
                _TOOLHELP_SNAPPROCESS,
                0,
            )
            if (
                not snapshot
                or int(snapshot) == api.invalid_handle
            ):
                return pids
            entry = api.entry()
            entry.dwSize = api.ctypes.sizeof(entry)
            children: dict[int, list[int]] = {}
            if api.kernel32.Process32FirstW(
                snapshot,
                api.ctypes.byref(entry),
            ):
                while True:
                    children.setdefault(
                        int(entry.th32ParentProcessID), []
                    ).append(int(entry.th32ProcessID))
                    if not api.kernel32.Process32NextW(
                        snapshot,
                        api.ctypes.byref(entry),
                    ):
                        break
        except Exception:
            return pids
        finally:
            if snapshot:
                try:
                    api.kernel32.CloseHandle(snapshot)
                except Exception:
                    pass

        stack = [self._root_pid]
        while stack:
            parent = stack.pop()
            for child in children.get(parent, ()):
                if child not in pids:
                    pids.add(child)
                    stack.append(child)
        return pids

    def max_working_set(self) -> int | None:
        api = self._api
        if api is None:
            return None
        pids = self._tree_pids()
        for pid in list(self._handles):
            if pid not in pids:
                handle = self._handles.pop(pid)
                try:
                    api.kernel32.CloseHandle(handle)
                except Exception:
                    pass

        maximum: int | None = None
        for pid in pids:
            handle = self._handles.get(pid)
            if handle is None:
                try:
                    handle = api.kernel32.OpenProcess(
                        _PROCESS_QUERY_LIMITED_INFORMATION,
                        False,
                        pid,
                    )
                except Exception:
                    handle = None
                if handle:
                    self._handles[pid] = handle
            if not handle:
                continue
            try:
                counters = api.counters()
                counters.cb = api.ctypes.sizeof(counters)
                success = api.psapi.GetProcessMemoryInfo(
                    handle,
                    api.ctypes.cast(
                        api.ctypes.byref(counters),
                        api.ctypes.c_void_p,
                    ),
                    counters.cb,
                )
                if not success:
                    continue
                value = int(counters.WorkingSetSize)
            except Exception:
                continue
            maximum = value if maximum is None else max(maximum, value)
        return maximum

    def close(self) -> None:
        api = self._api
        if api is None:
            return
        for handle in self._handles.values():
            try:
                api.kernel32.CloseHandle(handle)
            except Exception:
                pass
        self._handles.clear()


__all__ = [
    "DEFAULT_MEMORY_MB",
    "DEFAULT_TIMEOUT_S",
    "RESULT_CANCELLED",
    "RESULT_CRASHED",
    "RESULT_ERROR",
    "RESULT_MEMORY",
    "RESULT_OK",
    "RESULT_TIMEOUT",
    "WorkerResult",
    "parse_in_subprocess",
    "parse_paths_in_subprocesses",
]
