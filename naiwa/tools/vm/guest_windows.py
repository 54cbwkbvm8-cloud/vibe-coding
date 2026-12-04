"""Read-only Windows session preflight for the guest-side test runner."""
import ctypes
from ctypes import wintypes as w
import os
import time


def session_id(pid=None):
    session = w.DWORD()
    if not ctypes.windll.kernel32.ProcessIdToSessionId(pid if pid is not None else os.getpid(),
                                                      ctypes.byref(session)):
        if pid is not None:
            return None
        raise OSError('Cannot query Windows session')
    return session.value


def input_desktop_default(user):
    user.OpenInputDesktop.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    user.OpenInputDesktop.restype = w.HANDLE
    user.CloseDesktop.argtypes = (w.HANDLE,)
    user.GetUserObjectInformationW.argtypes = (w.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                               w.DWORD, ctypes.POINTER(w.DWORD))
    desktop = user.OpenInputDesktop(0, False, 1)
    if not desktop:
        return False
    try:
        name = ctypes.create_unicode_buffer(128)
        needed = w.DWORD()
        return bool(user.GetUserObjectInformationW(desktop, 2, name,
                                                    ctypes.sizeof(name), ctypes.byref(needed))
                    and name.value == 'Default')
    finally:
        user.CloseDesktop(desktop)


def window_facts(user):
    user.GetForegroundWindow.restype = w.HWND
    user.IsWindowVisible.argtypes = (w.HWND,)
    user.GetWindowThreadProcessId.argtypes = (w.HWND, ctypes.POINTER(w.DWORD))
    user.FindWindowW.argtypes = (w.LPCWSTR, w.LPCWSTR)
    user.FindWindowW.restype = w.HWND
    user.GetClassNameW.argtypes = (w.HWND, w.LPWSTR, ctypes.c_int)
    user.GetDpiForSystem.restype = w.UINT
    user.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    foreground = user.GetForegroundWindow()
    pid = w.DWORD()
    if foreground:
        user.GetWindowThreadProcessId(foreground, ctypes.byref(pid))
    menus = []
    target_labels = {
        '奶蛙的荣光': 'legacy', '奶蛙的荣光 M1': 'modern', 'NaiwaDesktop.Source.v1': 'pet',
    }
    target_windows = [name for label, name in target_labels.items() if user.FindWindowW(None, label)]
    front_class = ctypes.create_unicode_buffer(96)
    if foreground:
        user.GetClassNameW(foreground, front_class, len(front_class))
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = (callback, w.LPARAM)

    @callback
    def visit(hwnd, _):
        if user.IsWindowVisible(hwnd):
            text = ctypes.create_unicode_buffer(128)
            user.GetClassNameW(hwnd, text, len(text))
            if text.value == '#32768' or (text.value.startswith('Qt') and 'PopupSaveBits' in text.value):
                menus.append(hwnd)
        return True

    user.EnumWindows(visit, 0)
    return {'foreground_pid': pid.value, 'foreground_present': bool(foreground),
            'foreground_modal_dialog': front_class.value == '#32770',
            'target_present': sorted(set(target_windows)), 'visible_menu_count': len(menus),
            'system_dpi': user.GetDpiForSystem()}


class ProcessEntry(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('usage', w.DWORD), ('pid', w.DWORD),
                ('heap', ctypes.c_size_t), ('module', w.DWORD), ('threads', w.DWORD),
                ('parent', w.DWORD), ('priority', w.LONG), ('flags', w.DWORD),
                ('exe', w.WCHAR * 260)]


def existing_product_processes(kernel, current_session):
    known = {'naiwa-modern.exe': 'modern', '奶蛙的荣光.exe': 'legacy', '奶蛙桌宠.exe': 'pet'}
    kernel.CreateToolhelp32Snapshot.argtypes = (w.DWORD, w.DWORD)
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    kernel.Process32FirstW.argtypes = (w.HANDLE, ctypes.POINTER(ProcessEntry))
    kernel.Process32NextW.argtypes = (w.HANDLE, ctypes.POINTER(ProcessEntry))
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return None
    try:
        entry = ProcessEntry(size=ctypes.sizeof(ProcessEntry))
        exists = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        groups = set()
        while exists:
            group = known.get(entry.exe.lower())
            if group and session_id(entry.pid) == current_session:
                groups.add(group)
            exists = kernel.Process32NextW(snapshot, ctypes.byref(entry))
        return sorted(groups)
    finally:
        kernel.CloseHandle(snapshot)


class MemoryStatus(ctypes.Structure):
    _fields_ = [('length', w.DWORD), ('load', w.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in ('total', 'avail', 'page_total', 'page_avail',
                                                'virtual_total', 'virtual_avail', 'extended_avail')
    ]


def system_load(kernel):
    times = [w.FILETIME() for _ in range(3)]

    def read_times():
        if not kernel.GetSystemTimes(*(ctypes.byref(t) for t in times)):
            return None
        return [(t.dwHighDateTime << 32) | t.dwLowDateTime for t in times]

    before = read_times()
    time.sleep(1)
    end = read_times()
    if before is None or end is None:
        return None
    idle, system, user = [end[index] - before[index] for index in range(3)]
    return round(100 * (1 - idle / (system + user)), 2) if system + user else None


def inspect_desktop():
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    facts = window_facts(user)
    facts.update(session_id=session_id(), default_input_desktop=input_desktop_default(user),
                 guest_cpu_percent=system_load(kernel))
    facts['product_processes'] = existing_product_processes(kernel, facts['session_id'])
    memory = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
    facts['free_memory_mib'] = memory.avail // 1048576 if kernel.GlobalMemoryStatusEx(ctypes.byref(memory)) else None
    blockers = []
    if not facts['session_id'] or not facts['default_input_desktop'] or not facts['foreground_present']:
        blockers.append('interactive_input_desktop_unavailable')
    if facts['target_present'] or facts['product_processes']:
        blockers.append('existing_product_instance')
    if facts['visible_menu_count']:
        blockers.append('existing_visible_menu')
    if facts['foreground_modal_dialog']:
        blockers.append('foreground_modal_dialog')
    if facts['free_memory_mib'] is not None and facts['free_memory_mib'] < 256:
        blockers.append('insufficient_memory')
    return facts, blockers
