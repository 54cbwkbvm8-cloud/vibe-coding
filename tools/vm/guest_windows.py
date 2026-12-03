"""Read-only Windows session preflight for the guest-side test runner."""
import ctypes
from ctypes import wintypes as w
import os
import time


def session_id():
    session = w.DWORD()
    if not ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(session)):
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
    user.GetWindowTextW.argtypes = (w.HWND, w.LPWSTR, ctypes.c_int)
    user.GetClassNameW.argtypes = (w.HWND, w.LPWSTR, ctypes.c_int)
    user.GetDpiForSystem.restype = w.UINT
    user.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    foreground = user.GetForegroundWindow()
    pid = w.DWORD()
    if foreground:
        user.GetWindowThreadProcessId(foreground, ctypes.byref(pid))
    target_windows = []
    menus = []
    target_labels = {
        '奶蛙的荣光': 'legacy', '奶蛙的荣光 M1': 'modern', 'NaiwaDesktop.Source.v1': 'pet',
    }
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = (callback, w.LPARAM)

    @callback
    def visit(hwnd, _):
        text = ctypes.create_unicode_buffer(128)
        user.GetWindowTextW(hwnd, text, len(text))
        group = target_labels.get(text.value)
        if group:
            target_windows.append(group)
        if user.IsWindowVisible(hwnd):
            user.GetClassNameW(hwnd, text, len(text))
            if text.value == '#32768' or (text.value.startswith('Qt') and 'PopupSaveBits' in text.value):
                menus.append(hwnd)
        return True

    user.EnumWindows(visit, 0)
    return {'foreground_pid': pid.value, 'foreground_present': bool(foreground),
            'target_present': sorted(set(target_windows)), 'visible_menu_count': len(menus),
            'system_dpi': user.GetDpiForSystem()}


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
    memory = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
    facts['free_memory_mib'] = memory.avail // 1048576 if kernel.GlobalMemoryStatusEx(ctypes.byref(memory)) else None
    blockers = []
    if not facts['session_id'] or not facts['default_input_desktop'] or not facts['foreground_present']:
        blockers.append('interactive_input_desktop_unavailable')
    if facts['target_present']:
        blockers.append('existing_product_window')
    if facts['visible_menu_count']:
        blockers.append('existing_visible_menu')
    if facts['free_memory_mib'] is not None and facts['free_memory_mib'] < 256:
        blockers.append('insufficient_memory')
    return facts, blockers
