import ctypes, sys
from ctypes import wintypes
user32 = ctypes.windll.user32
class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
target = int(sys.argv[1])
rows = []
@WNDENUMPROC
def cb(hwnd, _):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    r = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    if pid.value == target:
        rows.append((hwnd, bool(user32.IsWindowVisible(hwnd)), r.left, r.top, r.right - r.left, r.bottom - r.top))
    return True
user32.EnumWindows(cb, 0)
print("MATCH", len(rows))
for row in rows:
    print(row)
