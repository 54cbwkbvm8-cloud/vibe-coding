"""Measure the M1 process tree in the Windows user session, with a synthetic workload."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes as w
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import time

smoke_path = Path(__file__).with_name('native-smoke.py')
spec = importlib.util.spec_from_file_location('m1_native_smoke', smoke_path)
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi', use_last_error=True)
kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
kernel.OpenProcess.restype = w.HANDLE
kernel.CloseHandle.argtypes = (w.HANDLE,)
kernel.CreateToolhelp32Snapshot.argtypes = (w.DWORD, w.DWORD)
kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
kernel.GetProcessTimes.argtypes = (w.HANDLE, *(ctypes.POINTER(w.FILETIME),) * 4)
kernel.GetProcessHandleCount.argtypes = (w.HANDLE, ctypes.POINTER(w.DWORD))
kernel.GetExitCodeProcess.argtypes = (w.HANDLE, ctypes.POINTER(w.DWORD))
kernel.GetSystemTimes.argtypes = (ctypes.POINTER(w.FILETIME),) * 3


class ProcessEntry(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('usage', w.DWORD), ('pid', w.DWORD), ('heap', ctypes.c_size_t),
                ('module', w.DWORD), ('threads', w.DWORD), ('ppid', w.DWORD), ('priority', w.LONG),
                ('flags', w.DWORD), ('exe', w.WCHAR * 260)]


class ProcessMemory(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('faults', w.DWORD)] + [
        (name, ctypes.c_size_t) for name in
        ('peak_rss', 'rss', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile', 'private')]


kernel.Process32FirstW.argtypes = (w.HANDLE, ctypes.POINTER(ProcessEntry))
kernel.Process32NextW.argtypes = (w.HANDLE, ctypes.POINTER(ProcessEntry))
psapi.GetProcessMemoryInfo.argtypes = (w.HANDLE, ctypes.POINTER(ProcessMemory), w.DWORD)


def process_tree(root):
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    entry = ProcessEntry(ctypes.sizeof(ProcessEntry))
    entries = []
    try:
        found = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while found:
            entries.append((entry.pid, entry.ppid, entry.exe.lower()))
            found = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    owned = {root}
    while True:
        expanded = owned | {pid for pid, parent, _ in entries if parent in owned}
        if expanded == owned:
            return {pid: name for pid, _, name in entries if pid in owned}
        owned = expanded


def filetime(value):
    return (value.dwHighDateTime << 32) | value.dwLowDateTime


def read_proc(pid):
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        memory = ProcessMemory(ctypes.sizeof(ProcessMemory))
        create, exit_time, cpu_kernel, cpu_user = (w.FILETIME() for _ in range(4))
        handles = w.DWORD()
        if not kernel.GetProcessTimes(handle, *(ctypes.byref(x) for x in (create, exit_time, cpu_kernel, cpu_user))):
            return None
        # Popen may keep an exited process object open. Query actual liveness
        # rather than counting retained handles as running processes.
        exit_code = w.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(exit_code)) or exit_code.value != 259:
            return None
        mem_ok = psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.size)
        count_ok = kernel.GetProcessHandleCount(handle, ctypes.byref(handles))
        return dict(created=filetime(create), cpu=(filetime(cpu_kernel) + filetime(cpu_user)) / 1e7,
                    working_set=memory.rss if mem_ok else None, private=memory.private if mem_ok else None,
                    handles=handles.value if count_ok else None)
    finally:
        kernel.CloseHandle(handle)


def tree_sample(root):
    result = {}
    for pid, name in process_tree(root).items():
        if values := read_proc(pid):
            result[pid] = dict(name=name, **values)
    return result


def system_cpu():
    counters = [w.FILETIME() for _ in range(3)]
    return tuple(map(filetime, counters)) if kernel.GetSystemTimes(*(ctypes.byref(v) for v in counters)) else None


def idle_stats(root, seconds):
    start = time.perf_counter()
    before = tree_sample(root)
    whole_start = system_cpu()
    processes = dict(before)
    while time.perf_counter() - start < seconds:
        time.sleep(1.0)
        current = tree_sample(root)
        processes.update(current)
    elapsed = time.perf_counter() - start
    whole_end = system_cpu()
    summaries = []
    for pid, end in processes.items():
        initial = before.get(pid)
        cpu = end['cpu'] - initial['cpu'] if initial and end['created'] == initial['created'] else end['cpu']
        summaries.append({k: v for k, v in end.items() if k not in ('created', 'cpu')} | {'cpu_single_core_percent': round(100 * cpu / elapsed, 4)})
    totals = {key: sum(row[key] for row in summaries) if all(row[key] is not None for row in summaries) else None
              for key in ('cpu_single_core_percent',)}
    for key in ('working_set', 'private', 'handles'):
        values = [row[key] for row in current.values()]
        totals[key] = sum(values) if all(v is not None for v in values) else None
    totals['cpu_all_logical_capacity_percent'] = totals['cpu_single_core_percent'] / os.cpu_count()
    if whole_start and whole_end:
        idle, cpu_kernel, cpu_user = (end - begin for begin, end in zip(whole_start, whole_end))
        total_cpu = cpu_kernel + cpu_user
        totals['windows_system_cpu_percent'] = round((1 - idle / total_cpu) * 100, 4) if total_cpu > 0 else None
    count = len(current)
    return {'duration_seconds': round(elapsed, 3), 'observed_process_count': len(summaries),
            'end_process_count': count, 'processes': summaries, 'totals': totals}


def source_window(exe, output, group, run):
    env = smoke.profile_env(output / 'profiles' / group)
    start = time.perf_counter()
    proc = subprocess.Popen([exe], cwd=exe.parent, env=env)
    try:
        hwnd = smoke.wait_for(lambda: smoke.find(pid=proc.pid), 'Tauri did not start', timeout=35)
        window_seconds = time.perf_counter() - start
        smoke.wait_for(lambda: smoke.user.IsWindowVisible(hwnd), 'HWND did not become visible')
        smoke.wait_for(lambda: smoke.point('输入你的问题', hwnd), 'Renderer did not expose composer', timeout=40)
        ready_seconds = time.perf_counter() - start
        row = {'profile': 'fresh' if run == 0 else 'reused', 'hwnd_seconds': round(window_seconds, 3),
               'a11y_poll_ready_seconds': round(ready_seconds, 3), 'dpi': smoke.user.GetDpiForWindow(hwnd)}
        if group == 'C':
            smoke.click_named('设置', hwnd)
            start_pet = time.perf_counter()
            smoke.click_named('启动桌宠', hwnd)
            smoke.wait_for(lambda: smoke.find('NaiwaDesktop.Source.v1'), 'Owned pet did not open', timeout=30)
            row['pet_window_seconds_including_uia'] = round(time.perf_counter() - start_pet, 3)
            # The probe waits for the actual status text set by the completed handshake.
            smoke.wait_for(lambda: smoke.point('已验证身份 · 可见', hwnd), 'Bridge was not trusted', timeout=35)
            row['pet_trusted_seconds_including_uia'] = round(time.perf_counter() - start_pet, 3)
            smoke.click_named('当前对话', hwnd)
        if group in ('B', 'C'):
            smoke.click_named('输入你的问题', hwnd)
            smoke.unicode_input('M1 性能合成测试 🐸')
            begin = time.perf_counter()
            smoke.keys(0x0D)
            smoke.wait_for(lambda: smoke.point('Python 离线演示', hwnd), 'Stream first heading was not exposed')
            row['stream_first_heading_upper_bound_seconds'] = round(time.perf_counter() - begin, 3)
            smoke.wait_for(lambda: smoke.point('分片通过 Rust 送达。', hwnd), 'Stream did not complete')
            row['stream_complete_upper_bound_seconds'] = round(time.perf_counter() - begin, 3)
        if run == 4:
            row['idle'] = idle_stats(proc.pid, 60)
        tree = tuple(process_tree(proc.pid))
        try:
            smoke.tray_exit(proc.pid)
            row['exit'] = 'tray' if proc.wait(timeout=12) == 0 else 'nonzero'
        except (AssertionError, subprocess.TimeoutExpired):
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
            row['exit'] = 'controlled_benchmark_cleanup_after_tray_probe_failed'
        deadline = time.perf_counter() + 3
        alive = sum(read_proc(pid) is not None for pid in tree)
        while alive and time.perf_counter() < deadline:
            time.sleep(0.1)
            alive = sum(read_proc(pid) is not None for pid in tree)
        row['owned_pids_remaining_after_exit'] = alive
        return row
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--group', choices=('A', 'B', 'C'), required=True)
    args = parser.parse_args()
    smoke.user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    assert not smoke.find() and not smoke.find('NaiwaDesktop.Source.v1'), 'A test window or desktop pet already exists'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    exe = args.bundle.resolve() / 'naiwa-modern.exe'
    rows = []
    for run in range(5):
        row = source_window(exe, output, args.group, run)
        print(json.dumps({'group': args.group, 'sample': run + 1, **row}, ensure_ascii=True), flush=True)
        rows.append(row)
    fields = ('hwnd_seconds', 'a11y_poll_ready_seconds')
    summary = {field: [min(r[field] for r in rows), statistics.median(r[field] for r in rows), max(r[field] for r in rows)]
               for field in fields}
    print(json.dumps({'group': args.group, 'range_median_range_seconds': summary, 'logical_processors': os.cpu_count(),
                      'exe_bytes': exe.stat().st_size, 'portable_tree_bytes': sum(p.stat().st_size for p in exe.parent.rglob('*') if p.is_file())}), flush=True)


if __name__ == '__main__':
    main()
