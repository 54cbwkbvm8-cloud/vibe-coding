"""Validate Win32 feasibility using only a synthetic locally owned window."""
import ctypes
from ctypes import wintypes as types
import json

from windows_baseline import native_hotkey_probe


def main():
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    user.CreateWindowExW.argtypes = (types.DWORD, types.LPCWSTR, types.LPCWSTR, types.DWORD,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     types.HWND, types.HMENU, types.HINSTANCE, ctypes.c_void_p)
    user.CreateWindowExW.restype = types.HWND
    user.GetForegroundWindow.restype = types.HWND
    user.GetWindowLongPtrW.argtypes = (types.HWND, ctypes.c_int)
    user.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user.SetWindowPos.argtypes = (types.HWND, types.HWND, *(ctypes.c_int,) * 4, types.UINT)
    user.GetWindowRect.argtypes = (types.HWND, ctypes.POINTER(types.RECT))
    user.GetDpiForWindow.argtypes = (types.HWND,)
    user.DestroyWindow.argtypes = (types.HWND,)
    dwm = ctypes.windll.dwmapi
    dwm.DwmSetWindowAttribute.argtypes = (types.HWND, types.DWORD, ctypes.c_void_p, types.DWORD)
    foreground = user.GetForegroundWindow()
    ex_noactivate, ex_toolwindow, popup = 0x08000000, 0x80, 0x80000000
    window = user.CreateWindowExW(ex_noactivate | ex_toolwindow, 'STATIC', 'Naiwa M0 Win32 fixture', popup,
                                  100, 100, 320, 180, None, None, None, None)
    if not window:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        assert user.SetWindowPos(window, types.HWND(-1), 120, 140, 400, 240, 0x0010 | 0x0040)
        old_focus = user.GetForegroundWindow()
        style = user.GetWindowLongPtrW(window, -20)
        rect = types.RECT()
        assert user.GetWindowRect(window, ctypes.byref(rect))
        assert (rect.left, rect.top, rect.right-rect.left, rect.bottom-rect.top) == (120, 140, 400, 240)
        assert old_focus == foreground and old_focus != window
        assert style & ex_noactivate and style & 0x8
        round_pref = types.DWORD(2)
        result = dwm.DwmSetWindowAttribute(window, 33, ctypes.byref(round_pref), ctypes.sizeof(round_pref))
        print(json.dumps({'topmost': True, 'show_without_activation': True, 'programmatic_move_resize': True,
                          'dpi': user.GetDpiForWindow(window), 'dwm_corner_request_hresult': result}))
    finally:
        assert user.DestroyWindow(window)
    print(json.dumps({'hotkey': native_hotkey_probe()}))


if __name__ == '__main__':
    main()
