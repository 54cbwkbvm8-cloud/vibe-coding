"""Exercise the M1 release in an interactive Windows session using synthetic data."""
from __future__ import annotations

import argparse
import base64
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import time

from PIL import Image, ImageChops, ImageGrab

session_guard = Path(__file__).resolve().parents[3] / 'tools' / 'vm' / 'native_test_session.py'
session_tools = runpy.run_path(str(session_guard))
exclusive_native_desktop = session_tools['exclusive_native_desktop']
checkpoint = session_tools['checkpoint']
user = ctypes.WinDLL('user32', use_last_error=True)
user.FindWindowW.argtypes = (w.LPCWSTR, w.LPCWSTR)
user.FindWindowW.restype = w.HWND
user.FindWindowExW.argtypes = (w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR)
user.FindWindowExW.restype = w.HWND
user.GetForegroundWindow.restype = w.HWND
user.GetWindowLongPtrW.argtypes = (w.HWND, ctypes.c_int)
user.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user.SetForegroundWindow.argtypes = (w.HWND,)
user.GetDpiForWindow.argtypes = (w.HWND,)
user.GetWindowRect.argtypes = (w.HWND, ctypes.POINTER(w.RECT))
user.GetWindowThreadProcessId.argtypes = (w.HWND, ctypes.POINTER(w.DWORD))
user.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
user.IsWindowVisible.argtypes = (w.HWND,)
user.IsIconic.argtypes = (w.HWND,)
user.IsZoomed.argtypes = (w.HWND,)
user.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
user.RegisterHotKey.argtypes = (w.HWND, ctypes.c_int, w.UINT, w.UINT)
user.UnregisterHotKey.argtypes = (w.HWND, ctypes.c_int)
user.CreateWindowExW.argtypes = (w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
                                 ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                 w.HWND, w.HMENU, w.HINSTANCE, ctypes.c_void_p)
user.CreateWindowExW.restype = w.HWND
user.DestroyWindow.argtypes = (w.HWND,)
user.SetWindowPos.argtypes = (w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT)
user.WindowFromPoint.argtypes = (w.POINT,)
user.WindowFromPoint.restype = w.HWND
user.GetAncestor.argtypes = (w.HWND, w.UINT)
user.GetAncestor.restype = w.HWND
user.ClientToScreen.argtypes = (w.HWND, ctypes.POINTER(w.POINT))
user.UpdateWindow.argtypes = (w.HWND,)
user.MonitorFromWindow.argtypes = (w.HWND, w.DWORD)
user.MonitorFromWindow.restype = w.HMONITOR


class MonitorInfo(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('monitor', w.RECT), ('work', w.RECT), ('flags', w.DWORD)]


user.GetMonitorInfoW.argtypes = (w.HMONITOR, ctypes.POINTER(MonitorInfo))


class GuiThreadInfo(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('flags', w.DWORD)] + [
        (name, w.HWND) for name in ('active', 'focus', 'capture', 'menu_owner', 'move_size', 'caret')
    ] + [('caret_bounds', w.RECT)]


user.GetGUIThreadInfo.argtypes = (w.DWORD, ctypes.POINTER(GuiThreadInfo))

TRAY_LABELS = {'奶蛙的荣光': 'brand', '奶蛙的荣光 M1': 'historical'}
MODERN_WINDOW_TITLES = ('超级奶蛙助手', '奶蛙的荣光 M1')
HOTKEY = (0x11, 0x12, 0x79)
NO_ACTIVATE = 0x08000000
TOPMOST = 0x8
OWNED_POINTER_TAG = 0x4E41495741

UIA = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
if(__CLICKABLE__){Add-Type -AssemblyName WindowsBase}
$root=if(__HANDLE__){[Windows.Automation.AutomationElement]::FromHandle([IntPtr]__HANDLE__)}else{[Windows.Automation.AutomationElement]::RootElement}
$condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,'__NAME__')
$fallback=$null
foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
 if(__SET_VALUE__){
   $value=$null
   if($node.Current.IsEnabled -and $node.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$value) -and !$value.Current.IsReadOnly){
     try {$value.SetValue('__VALUE__')} catch {continue}
     if($value.Current.Value -ceq '__VALUE__'){'0|0'; return}
   }
   continue
 }
 if(__MATCH_VALUE__){
   $value=$null
   if($node.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$value) -and
      $value.Current.Value -ceq '__VALUE__'){'0|0'; return}
   $text=$null
   if($node.TryGetCurrentPattern([Windows.Automation.TextPattern]::Pattern,[ref]$text) -and
      $text.DocumentRange.GetText(2100).TrimEnd([char]13,[char]10) -ceq '__VALUE__'){'0|0'; return}
   continue
 }
 if(__EXISTS__){'0|0'; return}
 if(__FOCUS_TARGET__){
   if($node.Current.IsEnabled -and $node.Current.IsKeyboardFocusable){
     try {$node.SetFocus()} catch {continue}
     if($node.Current.HasKeyboardFocus){'0|0'; return}
   }
   continue
 }
 if(__FOCUSED__){
   if($node.Current.HasKeyboardFocus){'0|0'; return}
   continue
 }
 if($node.Current.IsOffscreen){
   if(__FOCUS__ -and $node.Current.IsKeyboardFocusable -and $node.Current.IsEnabled){
     $node.SetFocus()
     Write-Output '0|0'
     return
   }
   $scroll=$null
   if(__SCROLL__ -and $node.TryGetCurrentPattern([Windows.Automation.ScrollItemPattern]::Pattern,[ref]$scroll)){
     $scroll.ScrollIntoView()
   }
   if($node.Current.IsOffscreen){continue}
 }
 if(__INVOKE__){
   $invoke=$null
   if($node.Current.IsEnabled -and $node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$invoke)){
     $invoke.Invoke()
     Write-Output '0|0'
     return
   }
   continue
 }
 if(__SELECTED__ -or __SELECT__){
   $selection=$null
   if($node.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$selection)){
     if($selection.Current.IsSelected){
       Write-Output '0|0'
       return
     }
     if(__SELECT__ -and $node.Current.IsEnabled){
       try {$selection.Select()} catch {continue}
       Write-Output '0|0'
       return
     }
   }
   continue
 }
 if(__CLICKABLE__){
   if(!$node.Current.IsEnabled -or !$node.Current.IsKeyboardFocusable){continue}
   $position = New-Object System.Windows.Point
   if(!$node.TryGetClickablePoint([ref]$position)){continue}
   $hit=[Windows.Automation.AutomationElement]::FromPoint($position)
   $walker=[Windows.Automation.TreeWalker]::RawViewWalker
   while($hit -and !$hit.Equals($node) -and $hit.Current.ProcessId -eq $node.Current.ProcessId){
     $hit=$walker.GetParent($hit)
   }
   if($hit -and $hit.Equals($node)){
     Write-Output ('{0}|{1}' -f ([int]$position.X),([int]$position.Y))
     return
   }
   continue
 }
 $r=$node.Current.BoundingRectangle
 if($r.Width -gt 0 -and $r.Height -gt 0){
   $coords=('{0}|{1}' -f ([int]($r.X+$r.Width/2)),([int]($r.Y+$r.Height/2)))
   if($node.Current.IsKeyboardFocusable -and $node.Current.IsEnabled){
     Write-Output $coords
     return
   }
   if(!$fallback){$fallback=$coords}
 }
}
if($fallback){Write-Output $fallback}
'''

def wait_for(predicate, label, timeout=20):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        checkpoint()
        value = predicate()
        if value:
            return value
        time.sleep(0.04)
    raise AssertionError(label)


def find(title=None, pid=None):
    for label in (title,) if title is not None else MODERN_WINDOW_TITLES:
        hwnd = user.FindWindowW(None, label)
        owner = w.DWORD()
        if hwnd:
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if pid is None or owner.value == pid:
                return hwnd
    return None


def rect(hwnd):
    bounds = w.RECT()
    assert user.GetWindowRect(hwnd, ctypes.byref(bounds))
    return (bounds.left, bounds.top, bounds.right, bounds.bottom)


def window_snapshot(hwnd):
    foreground = user.GetForegroundWindow()
    return {'hwnd': hwnd, 'pid': hwnd_pid(hwnd), 'foreground_hwnd': foreground,
            'foreground_pid': hwnd_pid(foreground), 'visible': bool(user.IsWindowVisible(hwnd)),
            'minimized': bool(user.IsIconic(hwnd)), 'maximized': bool(user.IsZoomed(hwnd)),
            'no_activate': bool(user.GetWindowLongPtrW(hwnd, -20) & NO_ACTIVATE)}


def screenshot(hwnd, output, outer_frame=False):
    if not user.IsWindowVisible(hwnd):
        return False
    left, top, right, bottom = rect(hwnd)
    monitor = MonitorInfo()
    monitor.size = ctypes.sizeof(monitor)
    if not user.GetMonitorInfoW(user.MonitorFromWindow(hwnd, 2), ctypes.byref(monitor)):
        return False
    safe = monitor.work
    bounds = (max(left, safe.left), max(top, safe.top), min(right, safe.right), min(bottom, safe.bottom))
    left, top, right, bottom = bounds
    if right <= left or bottom <= top:
        return False
    # The WebView2 compositor is not captured by PrintWindow on this VM. Cover the
    # target region with an owned white backdrop before grabbing the visible pixels.
    backdrop = user.CreateWindowExW(0x08000088, 'STATIC', '', 0x80000006,
                                     left, top, right - left, bottom - top, None, None, None, None)
    if not backdrop:
        return False
    try:
        if not user.SetWindowPos(backdrop, hwnd, left, top, right - left, bottom - top, 0x0050):
            return False
        user.UpdateWindow(backdrop)
        ctypes.windll.dwmapi.DwmFlush()
        for x in (left + 1, (left + right) // 2, right - 2):
            for y in (top + 1, (top + bottom) // 2, bottom - 2):
                hit = user.WindowFromPoint(w.POINT(x, y))
                if user.GetAncestor(hit, 2) not in (hwnd, backdrop):
                    return False
        image = ImageGrab.grab(bbox=bounds, include_layered_windows=True, all_screens=True)
        colors = image.resize((64, 48)).getcolors(3072)
        if colors is not None and len(colors) < 15:
            return False
        if not outer_frame:
            margin = max(16, int(user.GetDpiForWindow(hwnd) * 15 / 96))
            image = image.crop((margin, margin, image.width - margin, image.height - margin))
        image.save(output)
        return True
    finally:
        user.DestroyWindow(backdrop)


def sample_motion(hwnd, output, name, seconds):
    destination = output / 'frames' / name
    destination.mkdir(parents=True, exist_ok=True)
    frames = []
    timestamps = []
    started = time.perf_counter()
    while time.perf_counter() - started < seconds and user.IsWindowVisible(hwnd):
        frame = destination / f'{len(frames) + 1:02}.png'
        before = time.perf_counter()
        if screenshot(hwnd, frame):
            with Image.open(frame) as captured:
                image = captured.convert('RGB')
            image.thumbnail((850, 650))
            if not frames or ImageChops.difference(image, frames[-1]).getbbox():
                frames.append(image)
                timestamps.append(time.perf_counter())
        remaining = 0.08 - (time.perf_counter() - before)
        if remaining > 0:
            time.sleep(remaining)
    if len(frames) >= 2:
        intervals = [max(50, round((end - start) * 1000)) for start, end in zip(timestamps, timestamps[1:])]
        frames[0].save(output / f'{name}.gif', save_all=True, append_images=frames[1:],
                       duration=[*intervals, 520], loop=0)
        print('CAPTURE', f'{name}.gif', 'distinct_frames', len(frames), flush=True)


def point(name, hwnd=None, scroll=False, invoke=False, selected=False, focus=False, select=False,
          focused=False, exists=False, focus_target=False, value=None, set_value=None, clickable=False):
    script = (
        UIA.replace('__HANDLE__', str(hwnd or 0))
        .replace('__NAME__', name.replace("'", "''"))
        .replace('__SCROLL__', '$true' if scroll else '$false')
        .replace('__INVOKE__', '$true' if invoke else '$false')
        .replace('__SELECTED__', '$true' if selected else '$false')
        .replace('__FOCUS__', '$true' if focus else '$false')
        .replace('__FOCUSED__', '$true' if focused else '$false')
        .replace('__EXISTS__', '$true' if exists else '$false')
        .replace('__SET_VALUE__', '$true' if set_value is not None else '$false')
        .replace('__MATCH_VALUE__', '$true' if value is not None else '$false')
        .replace('__VALUE__', (set_value or value or '').replace("'", "''"))
        .replace('__FOCUS_TARGET__', '$true' if focus_target else '$false')
        .replace('__CLICKABLE__', '$true' if clickable else '$false')
        .replace('__SELECT__', '$true' if select else '$false')
    )
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    try:
        response = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                                  check=True, capture_output=True, encoding='utf-8', timeout=8,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        return None
    line = response.stdout.strip()
    return tuple(map(int, line.split('|'))) if line else None


def open_keyboard_overflow(taskbar):
    owner = hwnd_pid(taskbar)
    if not owner:
        return False
    # Win+B is the Windows shortcut for the notification area. Enter only
    # after the focused control is confirmed to be Explorer's overflow button.
    keys(0x5B, 0x42)
    script = f'''
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$node=[Windows.Automation.AutomationElement]::FocusedElement
if($node.Current.ProcessId -eq {owner} -and $node.Current.Name -in @('Show hidden icons','显示隐藏的图标')){{'owned'}}
'''
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    response = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                              check=True, capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    if response.stdout.strip() != b'owned':
        return False
    keys(0x0D)
    return True


def click(x, y, right=False):
    assert user.SetCursorPos(x, y)
    time.sleep(0.045)
    for event in ((8, 16) if right else (2, 4)):
        user.mouse_event(event, 0, 0, 0, 0)
        time.sleep(0.03)


def click_named(name, hwnd=None, right=False):
    coords = wait_for(lambda: point(name, hwnd, scroll=hwnd is not None), name, timeout=12)
    click(*coords, right=right)


def invoke_named(name, hwnd):
    # WebView2 follows the accessible action for real semantic buttons. Use
    # pointer tests separately for focus, resize, tray and capture.
    wait_for(lambda: point(name, hwnd, scroll=True, invoke=True),
             f'Owned accessibility action missing: {name}', timeout=12)


def keys(*codes, foreground=None):
    if foreground is not None:
        assert user.GetForegroundWindow() == foreground, 'Owned input window lost foreground focus'
    for code in codes:
        user.keybd_event(code, 0, 0, 0)
    for code in reversed(codes):
        user.keybd_event(code, 0, 2, 0)


class Keyboard(ctypes.Structure):
    _fields_ = [('vk', w.WORD), ('scan', w.WORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', ctypes.c_size_t)]


class Mouse(ctypes.Structure):
    _fields_ = [('x', w.LONG), ('y', w.LONG), ('data', w.DWORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', ctypes.c_size_t)]


class InputData(ctypes.Union):
    _fields_ = [('keyboard', Keyboard), ('mouse', Mouse)]


class Input(ctypes.Structure):
    _fields_ = [('kind', w.DWORD), ('data', InputData)]


def click_owned_control(hwnd, coordinates, *, right=False):
    x, y = coordinates
    if root_hit(coordinates) != hwnd:
        raise AssertionError('The target control is covered by another window')
    left, top, width, height = (user.GetSystemMetrics(code) for code in (76, 77, 78, 79))
    assert width > 1 and height > 1 and left <= x < left+width and top <= y < top+height
    normalized_x = round((x-left) * 65535 / (width-1))
    normalized_y = round((y-top) * 65535 / (height-1))
    # Keep pointer movement and button input in one SendInput packet.
    down, up = (8, 16) if right else (2, 4)
    moves = (
        Mouse(normalized_x, normalized_y, 0, 0xC001, 0, OWNED_POINTER_TAG),
        Mouse(0, 0, 0, down, 0, OWNED_POINTER_TAG),
        Mouse(0, 0, 0, up, 0, OWNED_POINTER_TAG),
    )
    values = (Input * len(moves))(*(Input(0, InputData(mouse=move)) for move in moves))
    assert user.SendInput(len(values), values, ctypes.sizeof(Input)) == len(values)


def shortcut_unavailable():
    ctypes.set_last_error(0)
    if user.RegisterHotKey(None, 754, 3, HOTKEY[-1]):
        user.UnregisterHotKey(None, 754)
        return False
    return ctypes.get_last_error() == 1409


def unicode_input(text, foreground):
    assert user.GetForegroundWindow() == foreground, 'Owned input window lost foreground focus'
    raw = text.encode('utf-16-le')
    values = [Input(1, InputData(keyboard=Keyboard(0, code, flags))) for code in struct.unpack(f'<{len(raw)//2}H', raw) for flags in (4, 6)]
    array = (Input * len(values))(*values)
    assert user.SendInput(len(array), array, ctypes.sizeof(Input)) == len(array)


def profile_env(profile):
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith(('NAIWA_', 'WEBVIEW2_', 'QT_', 'PYTHON'))}
    windows = Path(os.environ['SystemRoot'])
    profile.mkdir(parents=True, exist_ok=True)
    env.update(APPDATA=str(profile / 'Roaming'), LOCALAPPDATA=str(profile / 'Local'),
               PATH=os.pathsep.join(map(str, (windows / 'System32', windows))),
               WEBVIEW2_USER_DATA_FOLDER=str(profile / 'webview'))
    return env


class NotifyIconIdentifier(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('window', w.HWND), ('id', w.UINT), ('guid', ctypes.c_byte * 16)]


def tray_rect(pid):
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = (callback, w.LPARAM)
    read = ctypes.windll.shell32.Shell_NotifyIconGetRect
    read.argtypes = (ctypes.POINTER(NotifyIconIdentifier), ctypes.POINTER(w.RECT))
    found = []

    @callback
    def visit(hwnd, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            for icon_id in range(8):
                icon = NotifyIconIdentifier(ctypes.sizeof(NotifyIconIdentifier), hwnd, icon_id)
                bounds = w.RECT()
                if read(ctypes.byref(icon), ctypes.byref(bounds)) == 0:
                    found.append((bounds.left, bounds.top, bounds.right, bounds.bottom))
                    return False
        return True

    user.EnumWindows(visit, 0)
    return found[0] if found else None


def tray_exit(pid, before_selection=None, *, controls=None):
    # Exit is available directly from the tray. Closing the main window first
    # introduces a taskbar relayout and changes the interaction under test.
    select_tray_item(pid, 2, before_selection, controls=controls)


def hwnd_pid(hwnd):
    owner = w.DWORD()
    if hwnd:
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    return owner.value


def root_hit(coords):
    return user.GetAncestor(user.WindowFromPoint(w.POINT(*coords)), 2)


def tray_controls():
    taskbar = user.FindWindowW('Shell_TrayWnd', None)
    caret_names = ('Show hidden icons', '显示隐藏的图标')
    # Explorer can expose its XAML notification button from the desktop UIA
    # root without making it a descendant of the taskbar's HWND element.
    chevron = next((p for scope in (taskbar, None) for title in caret_names
                    if (p := point(title, scope)) and root_hit(p) == taskbar), None)
    return taskbar, chevron


def tray_tooltip_at(coords, shell):
    shell_pid = hwnd_pid(shell)
    if not shell_pid:
        return None
    x, y = coords
    checks = ' '.join(f"if($name -ceq '{text}'){{'{label}'; return}}" for text, label in TRAY_LABELS.items())
    script = f'''
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase
$position=[System.Windows.Point]::new({x},{y})
$walker=[Windows.Automation.TreeWalker]::RawViewWalker
$node=[Windows.Automation.AutomationElement]::FromPoint($position)
while($node -and $node.Current.ProcessId -eq {shell_pid}){{
    $name=$node.Current.Name
    if(!$node.Current.IsOffscreen -and $node.Current.IsEnabled){{
        {checks}
    }}
    $node=$walker.GetParent($node)
}}
'''
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    try:
        response = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                                  capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        return None
    if response.returncode == 0:
        return next((label for label in TRAY_LABELS.values() if response.stdout.strip() == label.encode('ascii')), None)
    return None


def keyboard_tray_context(shell, bounds, *, verify_only=False):
    shell_pid = hwnd_pid(shell)
    if not shell_pid:
        return False
    left, top, right, bottom = bounds
    labels = ','.join(f"'{name}'" for name in TRAY_LABELS)
    tooltip = ' '.join(f"if($label -ceq '{name}'){{'{value}|'+[int]$mid_x+'|'+[int]$mid_y; return}}"
                       for name, value in TRAY_LABELS.items())
    script = f"""
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::FromHandle([IntPtr]{shell})
foreach($label in @({labels})){{
$name=[Windows.Automation.PropertyCondition]::new(
    [Windows.Automation.AutomationElement]::NameProperty,$label)
foreach($icon in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$name)){{
    if($icon.Current.ProcessId -ne {shell_pid} -or $icon.Current.IsOffscreen -or
       !$icon.Current.IsEnabled -or !$icon.Current.IsKeyboardFocusable){{continue}}
    $r=$icon.Current.BoundingRectangle
    $mid_x=$r.X+$r.Width/2; $mid_y=$r.Y+$r.Height/2
    if($mid_x -lt {left} -or $mid_x -ge {right} -or $mid_y -lt {top} -or $mid_y -ge {bottom}){{continue}}
    $icon.SetFocus()
    $focused=[Windows.Automation.AutomationElement]::FocusedElement
    if($focused -eq $icon -and $focused.Current.ProcessId -eq {shell_pid}){{{tooltip}}}
}}
}}
"""
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    try:
        response = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                                  capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        return False
    foreground = user.GetForegroundWindow()
    fields = response.stdout.strip().split(b'|')
    matched = next((value for value in TRAY_LABELS.values() if fields[0] == value.encode('ascii')), None)
    if (response.returncode or not matched or len(fields) != 3
            or hwnd_pid(foreground) != shell_pid or not all(value.lstrip(b'-').isdigit() for value in fields[1:])):
        return False
    point = tuple(map(int, fields[1:]))
    if verify_only:
        return matched, point
    keys(0x10, 0x79, foreground=foreground)
    print(json.dumps({'event': 'tray_keyboard_context', 'shell_pid': shell_pid,
                      'shell_hwnd': shell, 'icon_rect': bounds}), flush=True)
    return matched



class OwnedPetCoversTray(AssertionError):
    pass


def click_tray_icon(pid, *, right, controls=None):
    wait_for(lambda: tray_rect(pid), 'Owned Tauri tray icon not found')
    taskbar, chevron = controls if controls is not None else tray_controls()
    overflow_class = 'TopLevelWindowForOverflowXamlIsland'

    def locate():
        bounds = tray_rect(pid)
        if not bounds:
            return None
        left, top, right, bottom = bounds
        if chevron and left <= chevron[0] < right and top <= chevron[1] < bottom:
            return None
        midpoint = ((left + right) // 2, (top + bottom) // 2)
        hit = root_hit(midpoint)
        overflow = user.FindWindowW(overflow_class, None)
        if hit and hit in (taskbar, overflow) and hwnd_pid(hit) == hwnd_pid(taskbar):
            return midpoint, bounds, hit
        return None

    # Explorer can report the last flyout rectangle while the flyout is closed.
    overflow = user.FindWindowW(overflow_class, None)
    if not locate() and not (overflow and user.IsWindowVisible(overflow)):
        if chevron and root_hit(chevron) == taskbar:
            click(*chevron)
        elif open_keyboard_overflow(taskbar):
            print(json.dumps({'event': 'tray_overflow_keyboard'}), flush=True)

    def click_when_settled():
        initial = locate()
        if not initial:
            return None
        coords, bounds, target = initial
        tooltip = tray_tooltip_at(coords, target)
        # Explorer can report a cached rectangle while its XAML layout moves.
        # Require both the registered ownership and the exact element at the point.
        if locate() != initial:
            return None
        if not tooltip:
            # XAML hit testing can return the icon host rather than its accessibility node.
            match = keyboard_tray_context(target, bounds, verify_only=True)
            if not match or locate() != initial:
                return None
            tooltip, coords = match
            if root_hit(coords) != target:
                return None
        click_owned_control(target, coords, right=right)
        return coords, bounds, target, tooltip

    try:
        return wait_for(click_when_settled, 'Owned tray item is not interactable', timeout=13)
    except AssertionError as error:
        overflow = user.FindWindowW(overflow_class, None)
        bounds = tray_rect(pid)
        midpoint = ((bounds[0]+bounds[2])//2, (bounds[1]+bounds[3])//2) if bounds else None
        hit = root_hit(midpoint) if midpoint else None
        owner = hwnd_pid(hit)
        known_owners = {hwnd_pid(taskbar): 'Explorer', pid: 'Tauri'}
        pet = find('NaiwaDesktop.Source.v1')
        if pet:
            known_owners[hwnd_pid(pet)] = 'C# pet'
            if (right and bounds and owner == hwnd_pid(pet) and overflow
                    and user.IsWindowVisible(overflow) and hwnd_pid(overflow) == hwnd_pid(taskbar)):
                if keyboard_tray_context(overflow, bounds):
                    return midpoint, bounds, overflow, None
                raise OwnedPetCoversTray('Owned pet covers the registered tray icon') from error
        component = known_owners.get(owner, 'other process') if owner else 'no window'
        placement = 'taskbar' if hit and hit == taskbar else 'overflow' if hit and hit == overflow else 'other'
        raise AssertionError(f'{error}; rect={bounds}, hit={placement}, component={component}, chevron={chevron}, '
                             f'overflow_visible={bool(overflow and user.IsWindowVisible(overflow))}') from error


class MenuBarInfo(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('bounds', w.RECT), ('menu', w.HMENU),
                ('submenu', w.HWND), ('flags', w.DWORD)]


def menu_row(popup, index, name):
    user.GetMenuBarInfo.argtypes = (w.HWND, w.LONG, w.LONG, ctypes.POINTER(MenuBarInfo))
    user.GetMenuStringW.argtypes = (w.HMENU, w.UINT, w.LPWSTR, ctypes.c_int, w.UINT)
    info = MenuBarInfo(size=ctypes.sizeof(MenuBarInfo))
    # OBJID_CLIENT selects the displayed popup. GetMenuBarInfo indexes items from 1.
    if not user.GetMenuBarInfo(popup, -4, index + 1, ctypes.byref(info)) or not info.menu:
        return None
    label = ctypes.create_unicode_buffer(128)
    if not user.GetMenuStringW(info.menu, index, label, len(label), 0x400) or label.value != name:
        return None
    row = info.bounds
    if row.right <= row.left or row.bottom <= row.top:
        return None
    return (row.left + row.right) // 2, (row.top + row.bottom) // 2


def select_tray_item(pid, item, before_selection=None, *, controls=None):
    if item not in (0, 1, 2):
        raise ValueError('Unknown native tray menu item')

    def owned_menu():
        popup = user.FindWindowExW(None, None, '#32768', None)
        while popup:
            owner = w.DWORD()
            user.GetWindowThreadProcessId(popup, ctypes.byref(owner))
            if owner.value == pid and user.IsWindowVisible(popup):
                return popup
            popup = user.FindWindowExW(None, popup, '#32768', None)
        return None

    for attempt in range(2):
        coords, original_bounds, target, _ = click_tray_icon(pid, right=True, controls=controls)
        try:
            popup = wait_for(owned_menu, 'Owned tray popup not opened', timeout=8)
            break
        except AssertionError as error:
            current_icon = tray_rect(pid)
            if attempt == 0 and current_icon and current_icon != original_bounds:
                print(json.dumps({'event': 'tray_relocated', 'before': original_bounds,
                                  'after': current_icon}), flush=True)
                continue
            if attempt == 0 and current_icon == original_bounds and keyboard_tray_context(target, current_icon):
                popup = wait_for(owned_menu, 'Owned tray popup did not open through the keyboard', timeout=8)
                break
            labelled = tray_tooltip_at(coords, target)
            raise AssertionError(
                f'{error}; click={coords}, initial_rect={original_bounds}, '
                f'current_rect={current_icon}, exact_label={labelled}'
            ) from error
    names = ('显示窗口', '隐藏窗口', '退出奶蛙')
    coords = menu_row(popup, item, names[item])
    locator = 'win32_menu_label' if coords else 'accessible_menu_name'
    if not coords:
        coords = point(names[item], popup)
    assert coords, 'Owned tray item label is unavailable'

    def menu_row_ready():
        if not user.IsWindowVisible(popup) or hwnd_pid(popup) != pid:
            return False
        hit = user.WindowFromPoint(w.POINT(*coords))
        return hit == popup or user.GetAncestor(hit, 2) == popup

    pointer = w.POINT()

    def pointer_matches():
        return (user.GetCursorPos(ctypes.byref(pointer)) and (pointer.x, pointer.y) == coords
                and menu_row_ready())

    def position_pointer():
        return menu_row_ready() and user.SetCursorPos(*coords) and pointer_matches()

    try:
        wait_for(position_pointer, 'Owned tray menu row could not maintain pointer hit', timeout=5)
        if before_selection is not None:
            before_selection()
        assert pointer_matches(), 'Owned tray menu row lost pointer hit before dispatch'
    except AssertionError:
        foreground = user.GetForegroundWindow()
        hit = user.WindowFromPoint(pointer)
        print(json.dumps({'event': 'tray_selection_blocked', 'item': names[item], 'locator': locator,
                          'popup_hwnd': popup, 'popup_pid': hwnd_pid(popup), 'point': coords,
                          'pointer': [pointer.x, pointer.y], 'hit_hwnd': hit, 'hit_pid': hwnd_pid(hit),
                          'foreground_hwnd': foreground, 'foreground_pid': hwnd_pid(foreground)}), flush=True)
        raise
    user.mouse_event(2, 0, 0, 0, 0)
    user.mouse_event(4, 0, 0, 0, 0)
    print(json.dumps({'event': 'tray_menu_selection', 'item': names[item], 'locator': locator,
                      'popup_hwnd': popup, 'popup_pid': pid}), flush=True)


def pet_bubble_window(pet):
    owner = w.DWORD()
    user.GetWindowThreadProcessId(pet, ctypes.byref(owner))
    matches = []
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = (callback, w.LPARAM)

    @callback
    def check(hwnd, _):
        pid = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if hwnd != pet and pid.value == owner.value and user.IsWindowVisible(hwnd):
            left, top, right, bottom = rect(hwnd)
            if right-left >= 120 and bottom-top >= 45:
                matches.append(hwnd)
        return True

    user.EnumWindows(check, 0)
    return matches[0] if len(matches) == 1 else None


def activation_checks(hwnd, evidence=None):
    click_named('唤出时不抢焦点', hwnd)
    wait_for(lambda: user.GetWindowLongPtrW(hwnd, -20) & NO_ACTIVATE,
             'Native passive window style was not enabled')
    keys(*HOTKEY)
    wait_for(lambda: not user.IsWindowVisible(hwnd), 'Passive window did not hide')
    title = 'M1 synthetic focus ready'
    program = """
Add-Type -AssemblyName System.Windows.Forms
$form=New-Object Windows.Forms.Form
$form.Text='M1 synthetic focus fixture'
$form.StartPosition='Manual'
$form.Left=32
$form.Top=32
$form.TopMost=$true
$form.Width=260
$form.Height=130
$editor=New-Object Windows.Forms.TextBox
$editor.Dock='Top'
$editor.AccessibleName='M1 synthetic focus input'
$editor.add_TextChanged({if($editor.Text -eq 'M1.1'){$form.Text='M1 synthetic focus typed'}})
$editor.add_MouseDown({$form.Text='M1 synthetic focus clicked'})
$form.Controls.Add($editor)
$form.add_Shown({
    $form.Activate()
    $editor.Select()
    $form.BeginInvoke([Action]{$form.Text='M1 synthetic focus ready'}) | Out-Null
})
[Windows.Forms.Application]::Run($form)
"""
    encoded = base64.b64encode(program.encode('utf-16-le')).decode('ascii')
    helper = subprocess.Popen(['powershell.exe', '-NoProfile', '-STA', '-NonInteractive', '-EncodedCommand', encoded],
                              creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        backdrop = wait_for(lambda: find(title, helper.pid), 'Synthetic focus fixture did not open')
        def edit_control():
            candidate = user.FindWindowExW(backdrop, None, None, None)
            while candidate:
                name = ctypes.create_unicode_buffer(160)
                user.GetClassNameW(candidate, name, len(name))
                if '.EDIT.' in name.value.upper():
                    return candidate
                candidate = user.FindWindowExW(backdrop, candidate, None, None)
            return None

        child = wait_for(edit_control, 'Fixture edit control did not open')

        def ready_input():
            left, top, right, bottom = rect(child)
            coords = ((left+right)//2, (top+bottom)//2)
            hit = user.WindowFromPoint(w.POINT(*coords))
            if user.IsWindowVisible(child) and user.GetAncestor(hit, 2) == backdrop:
                return coords
            return None

        fixture_thread = user.GetWindowThreadProcessId(backdrop, None)

        def focused_control():
            info = GuiThreadInfo(size=ctypes.sizeof(GuiThreadInfo))
            if user.GetGUIThreadInfo(fixture_thread, ctypes.byref(info)):
                return info.focus
            return None

        def edit_has_focus():
            return focused_control() == child and user.GetForegroundWindow() == backdrop

        focus_method = 'fixture_opened'
        try:
            if not edit_has_focus():
                focus_method = 'fixture_activation'
                user.SetForegroundWindow(backdrop)
                if not edit_has_focus():
                    focus_method = 'owned_pointer'
                    coords = wait_for(ready_input, 'Fixture input is covered')
                    assert user.SetCursorPos(*coords), 'Could not move to the fixture input'
                    pointer = w.POINT()
                    assert user.GetCursorPos(ctypes.byref(pointer)) and (pointer.x, pointer.y) == coords
                    assert user.WindowFromPoint(pointer) == child, 'Pointer no longer hits the exact fixture edit control'
                    user.mouse_event(2, 0, 0, 0, 0)
                    user.mouse_event(4, 0, 0, 0, 0)
                    wait_for(lambda: find('M1 synthetic focus clicked', helper.pid),
                             'Fixture edit did not receive pointer input')
            wait_for(edit_has_focus, 'Synthetic editor did not acquire foreground focus')
            assert not user.IsWindowVisible(hwnd), 'Application became visible before the passive shortcut'
            assert user.GetWindowLongPtrW(hwnd, -20) & NO_ACTIVATE, 'Application lost its passive policy while hidden'
        finally:
            print(json.dumps({'event': 'focus_fixture', 'fixture': backdrop, 'editor': child,
                              'method': focus_method, 'focused': focused_control(),
                              'foreground': user.GetForegroundWindow(), 'window': window_snapshot(hwnd)}), flush=True)
        keys(*HOTKEY)
        wait_for(lambda: user.IsWindowVisible(hwnd), 'Passive window did not appear')
        assert edit_has_focus(), 'Passive window moved focus away from the synthetic input'
        unicode_input('M1.1', backdrop)
        if evidence:
            screenshot(hwnd, evidence / 'native-passive.png')
        wait_for(lambda: find('M1 synthetic focus typed', helper.pid), 'Other window did not receive input')
        click_named('当前对话', hwnd)
        click_named('输入你的问题', hwnd)
        wait_for(lambda: user.GetForegroundWindow() == hwnd, 'Explicit input did not activate application')
        assert not user.GetWindowLongPtrW(hwnd, -20) & NO_ACTIVATE
    finally:
        if helper.poll() is None:
            helper.terminate()
            helper.wait(5)

def drag(x, y, dx, dy, *, title_window=None):
    assert user.SetCursorPos(x, y)
    time.sleep(0.08)
    if title_window:
        pointer = w.POINT()
        assert user.GetCursorPos(ctypes.byref(pointer)), 'Could not confirm titlebar pointer'
        hit = user.WindowFromPoint(pointer)
        assert user.GetAncestor(hit, 2) == title_window, 'Titlebar pointer hit a different window'
        assert user.GetForegroundWindow() == title_window, 'Titlebar window has not regained foreground focus'
    user.mouse_event(2, 0, 0, 0, 0)
    try:
        for step in range(1, 8):
            user.SetCursorPos(x + dx * step // 7, y + dy * step // 7)
            time.sleep(0.04)
    finally:
        user.mouse_event(4, 0, 0, 0, 0)



def drag_title(hwnd, dx, dy):
    left, top, right, _ = rect(hwnd)
    x, y = (left + right) // 2, top + round(15 * user.GetDpiForWindow(hwnd) / 96)
    if user.GetForegroundWindow() != hwnd:
        print(json.dumps({'event': 'titlebar_activation', 'window': window_snapshot(hwnd)}), flush=True)
        assert not user.GetWindowLongPtrW(hwnd, -20) & NO_ACTIVATE, 'Titlebar target remains passive'
        assert user.GetAncestor(user.WindowFromPoint(w.POINT(x, y)), 2) == hwnd, 'Titlebar target is covered'
        assert user.SetCursorPos(x, y), 'Could not move to the title bar'
        pointer = w.POINT()
        assert user.GetCursorPos(ctypes.byref(pointer)) and (pointer.x, pointer.y) == (x, y)
        assert user.GetAncestor(user.WindowFromPoint(pointer), 2) == hwnd, 'Titlebar target changed before activation'
        user.mouse_event(2, 0, 0, 0, 0)
        user.mouse_event(4, 0, 0, 0, 0)
        wait_for(lambda: user.GetForegroundWindow() == hwnd, 'Titlebar click did not activate the target HWND')
    drag(x, y, dx, dy, title_window=hwnd)


def resize_checks(hwnd):
    directions = (
        ('east', 1, 0), ('west', -1, 0), ('south', 0, 1), ('north', 0, -1),
        ('south-east', 1, 1), ('south-west', -1, 1),
        ('north-east', 1, -1), ('north-west', -1, -1),
    )
    for name, horizontal, vertical in directions:
        left, top, right, bottom = before = rect(hwnd)

        def selected_edges_moved():
            new_left, new_top, new_right, new_bottom = rect(hwnd)
            movement = (new_left - left, new_top - top, right - new_right, bottom - new_bottom)
            selected = (horizontal == -1, vertical == -1, horizontal == 1, vertical == 1)
            return all(delta >= 12 if active else abs(delta) <= 4
                       for delta, active in zip(movement, selected))

        for inset in (4, 8, 12, 16, 20):
            x = {-1: left + inset, 0: (left + right) // 2, 1: right - inset}[horizontal]
            y = {-1: top + inset, 0: (top + bottom) // 2, 1: bottom - inset}[vertical]
            hit = user.WindowFromPoint(w.POINT(x, y))
            if not hit or user.GetAncestor(hit, 2) != hwnd:
                continue
            drag(x, y, -32 * horizontal, -32 * vertical)
            if rect(hwnd) != before:
                break
        wait_for(selected_edges_moved, f'{name} resize did not move the expected HWND edges', timeout=3)
        print('PASS resize', name, before, rect(hwnd), flush=True)


def maximize_restore_checks(hwnd, evidence=None, *, atomic=False):
    if atomic:
        control = wait_for(lambda: point('最大化或还原', hwnd), 'Maximize control is unavailable')
        click_owned_control(hwnd, control)
    else:
        click_named('最大化或还原', hwnd)
    wait_for(lambda: user.IsZoomed(hwnd), 'Maximize did not change native HWND')
    def restore_point():
        coords = point('最大化或还原', hwnd)
        if coords and user.GetAncestor(user.WindowFromPoint(w.POINT(*coords)), 2) == hwnd:
            return coords
        return None

    control = wait_for(restore_point, 'Restore control is not available on the maximized HWND', timeout=12)
    if evidence:
        screenshot(hwnd, evidence / 'native-maximized.png')
    if atomic:
        click_owned_control(hwnd, control)
    else:
        click(*control)
    wait_for(lambda: not user.IsZoomed(hwnd), 'Restore did not change native HWND')
    if evidence:
        wait_for(restore_point, 'Title control did not settle after restoring the HWND')
        screenshot(hwnd, evidence / 'native-restored.png')


def minimize_restore_checks(hwnd, restore_from_tray=None, *, atomic=False):
    if atomic:
        control = wait_for(lambda: point('最小化', hwnd), 'Minimize control is unavailable')
        click_owned_control(hwnd, control)
    else:
        click_named('最小化', hwnd)
    wait_for(lambda: user.IsIconic(hwnd), 'Minimize did not change native HWND')
    if restore_from_tray is None:
        keys(*HOTKEY)
        wait_for(lambda: user.IsWindowVisible(hwnd) and not user.IsIconic(hwnd), 'Minimized window did not restore')
        return None
    before = window_snapshot(hwnd)
    cursor, bounds, target, tooltip = click_tray_icon(restore_from_tray, right=False)
    print(json.dumps({'event': 'tray_restore_dispatched', 'point': cursor, 'icon_rect': bounds,
                      'shell_pid': hwnd_pid(target), 'tooltip': tooltip, 'window': before}), flush=True)
    try:
        wait_for(lambda: user.IsWindowVisible(hwnd) and not user.IsIconic(hwnd), 'Minimized window did not restore')
    finally:
        print(json.dumps({'event': 'tray_restore_result', 'window': window_snapshot(hwnd)}), flush=True)
    return tooltip


def geometry_checks(hwnd, restore_from_tray=None, evidence=None, drag_offset=(18, 20), *, atomic=False):
    maximize_restore_checks(hwnd, evidence, atomic=atomic)
    minimize_restore_checks(hwnd, restore_from_tray, atomic=atomic)
    wait_for(lambda: user.GetForegroundWindow() == hwnd, 'Restored window did not acquire focus')
    left, top, right, bottom = rect(hwnd)
    drag_title(hwnd, *drag_offset)
    wait_for(lambda: rect(hwnd)[:2] != (left, top), 'Titlebar drag did not move HWND')
    resize_checks(hwnd)


def minimum_size_check(hwnd):
    left, top, right, bottom = rect(hwnd)
    dpi = user.GetDpiForWindow(hwnd)
    drag(right - 4, (top + bottom) // 2, -(right - left - 230), 0)
    wait_for(lambda: rect(hwnd)[2] - rect(hwnd)[0] < right - left, 'Minimum width drag had no effect')
    left, top, right, bottom = rect(hwnd)
    drag((left + right) // 2, bottom - 4, 0, -(bottom - top - 160))
    wait_for(lambda: rect(hwnd)[3] - rect(hwnd)[1] < bottom - top, 'Minimum height drag had no effect')
    left, top, right, bottom = rect(hwnd)
    actual = (right - left, bottom - top)
    minimum = (460 * dpi // 96, 400 * dpi // 96)
    assert all(target <= measured <= target + 64 for target, measured in zip(minimum, actual))
    print('PASS native minimum size', dpi, actual, minimum, flush=True)


@exclusive_native_desktop()
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('output', type=Path)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--content-only', action='store_true', help='Exercise themes, Python, C# and tray independently of the window scenario.')
    scope.add_argument('--geometry-only', action='store_true', help='Exercise drag, resize, sizing limits and system states from a fresh window.')
    args = parser.parse_args()
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = profile_env(output / 'profile')
    exe = args.bundle.resolve() / 'naiwa-modern.exe'
    assert not find(), 'An M1 window already exists. Preserve its session.'
    assert not find('NaiwaDesktop.Source.v1'), 'A desktop pet already exists. Preserve its session.'
    cursor = w.POINT()
    user.GetCursorPos(ctypes.byref(cursor))
    full = not (args.content_only or args.geometry_only)
    acquired = full and bool(user.RegisterHotKey(None, 753, 0x3, HOTKEY[-1]))
    assert not full or acquired, 'Hotkey occupied outside this test.'
    proc = None
    duplicate = None
    try:
        started = time.perf_counter()
        proc = subprocess.Popen([exe], env=env, cwd=exe.parent)
        hwnd = wait_for(lambda: find(pid=proc.pid), 'Tauri native HWND did not open', timeout=35)
        created = time.perf_counter() - started
        wait_for(lambda: user.IsWindowVisible(hwnd), 'Tauri native HWND did not become visible')
        wait_for(lambda: point('输入你的问题', hwnd), 'WebView2 composer was not accessible', timeout=40)
        interactive = time.perf_counter() - started
        # Tao retains WS_CAPTION to cooperate with native resizing. The absence of
        # a rendered titlebar is reflected in client-area geometry, not that bit.
        origin = w.POINT()
        assert user.ClientToScreen(hwnd, ctypes.byref(origin))
        client_top = origin.y - rect(hwnd)[1]
        assert 0 <= client_top <= max(4, user.GetDpiForWindow(hwnd) // 24), 'Unexpected non-client caption height'
        assert user.GetWindowLongPtrW(hwnd, -20) & TOPMOST
        print(json.dumps({'native': True, 'dpi': user.GetDpiForWindow(hwnd), 'bounds': rect(hwnd),
                          'hwnd_seconds': round(created, 3), 'input_ready_seconds': round(interactive, 3)}), flush=True)
        print('PASS AMD64 packaged window loaded WebView2 and owned a topmost frameless HWND', flush=True)
        if screenshot(hwnd, output / 'native-chat-initial.png'):
            print('CAPTURE native-chat-initial.png', flush=True)

        if args.geometry_only:
            geometry_checks(hwnd, evidence=output)
            minimum_size_check(hwnd)
            click_named('关闭窗口', hwnd)
            wait_for(lambda: not user.IsWindowVisible(hwnd), 'Close did not hide')
            tray_exit(proc.pid)
            assert proc.wait(timeout=15) == 0
            print('PASS fresh-window geometry and tray exit', flush=True)
            return 0

        if full:
            keys(*HOTKEY)
            time.sleep(0.3)
            assert user.IsWindowVisible(hwnd), 'Conflicting shortcut must not toggle'
            assert user.UnregisterHotKey(None, 753)
            acquired = False
            click_named('设置', hwnd)
            click_named('全局快捷键', hwnd)
            wait_for(shortcut_unavailable, 'Windows did not register the retried shortcut')
            keys(*HOTKEY)
            wait_for(lambda: not user.IsWindowVisible(hwnd), 'Shortcut did not hide after successful retry')
            keys(*HOTKEY)
            wait_for(lambda: user.IsWindowVisible(hwnd), 'Shortcut did not show after successful retry')
            print('PASS external shortcut conflict and retry, hide and show', flush=True)
            keys(*HOTKEY)
            wait_for(lambda: not user.IsWindowVisible(hwnd), 'Window did not hide for duplicate run')
            duplicate = subprocess.Popen([exe], env=env, cwd=exe.parent)
            assert duplicate.wait(timeout=8) == 0
            wait_for(lambda: user.IsWindowVisible(hwnd), 'Duplicate launch did not revive original window')
            assert proc.poll() is None
            print('PASS single-instance check with a second native process', flush=True)

            click_named('保持置顶', hwnd)
            wait_for(lambda: not user.GetWindowLongPtrW(hwnd, -20) & TOPMOST, 'Topmost did not turn off')
            click_named('保持置顶', hwnd)
            wait_for(lambda: user.GetWindowLongPtrW(hwnd, -20) & TOPMOST, 'Topmost did not turn back on')
            activation_checks(hwnd, evidence=output)
            print('PASS topmost toggle, passive hotkey reveal, and explicit input activation', flush=True)
            geometry_checks(hwnd, evidence=output)
            print('PASS maximize, restore, minimize, titlebar drag, and four edges and four corners', flush=True)

        click_named('设置', hwnd)
        click_named('浅色', hwnd)
        if screenshot(hwnd, output / 'native-settings-light.png'):
            print('CAPTURE native-settings-light.png', flush=True)
        click_named('当前对话', hwnd)
        wait_for(lambda: point('输入你的问题', hwnd), 'Light editor not accessible')
        if screenshot(hwnd, output / 'native-chat-light.png'):
            print('CAPTURE native-chat-light.png', flush=True)
        click_named('设置', hwnd)
        click_named('紧凑窗口', hwnd)
        max_compact_width = user.GetDpiForWindow(hwnd) * 500 / 96
        wait_for(lambda: rect(hwnd)[2] - rect(hwnd)[0] <= max_compact_width, 'Compact HWND did not resize')
        click_named('当前对话', hwnd)
        wait_for(lambda: point('输入你的问题', hwnd), 'Compact editor missing')
        if screenshot(hwnd, output / 'native-chat-narrow.png'):
            print('CAPTURE native-chat-narrow.png', flush=True)
        click_named('设置', hwnd)
        click_named('紧凑窗口', hwnd)
        wait_for(lambda: rect(hwnd)[2] - rect(hwnd)[0] > max_compact_width, 'Expanded HWND did not resize')
        click_named('深色', hwnd)
        click_named('基础组件', hwnd)
        wait_for(lambda: point('打开对话框', hwnd), 'Gallery not accessible')
        if screenshot(hwnd, output / 'native-gallery-dark.png'):
            print('CAPTURE native-gallery-dark.png', flush=True)
        click_named('打开对话框', hwnd)
        wait_for(lambda: point('组件确认', hwnd), 'Native dialog did not open')
        if screenshot(hwnd, output / 'native-dialog-dark.png'):
            print('CAPTURE native-dialog-dark.png', flush=True)
        keys(0x1B)
        wait_for(lambda: not point('组件确认', hwnd), 'Native dialog did not close with Escape')
        wait_for(lambda: point('打开对话框', hwnd), 'Dialog trigger did not become available again')
        print('PASS WebView2 dialog opened in the owned native window and closed by Escape', flush=True)
        click_named('当前对话', hwnd)
        wait_for(lambda: point('输入你的问题', hwnd), 'Dark editor not accessible')
        if screenshot(hwnd, output / 'native-chat-dark.png'):
            print('CAPTURE native-chat-dark.png', flush=True)
        click_named('输入你的问题', hwnd)
        unicode_input('合成中文 🐸', hwnd)
        keys(0x0D, foreground=hwnd)
        sample_motion(hwnd, output, 'native-python-stream', 1.5)
        wait_for(lambda: point('分片通过 Rust 送达。', hwnd), 'Python text did not reach WebView2', timeout=25)
        print('PASS React → Rust → packaged x64 Python → Rust → React streaming', flush=True)

        click_named('设置', hwnd)
        click_named('启动桌宠', hwnd)
        pet = wait_for(lambda: find('NaiwaDesktop.Source.v1'), 'Desktop pet HWND did not appear', timeout=30)
        wait_for(lambda: point('已验证身份 · 可见', hwnd), 'Trusted C# pet status missing', timeout=35)
        click_named('测试气泡', hwnd)
        if screenshot(hwnd, output / 'native-pet-status.png'):
            print('CAPTURE native-pet-status.png', flush=True)
        bubble = wait_for(lambda: pet_bubble_window(pet), 'Owned test bubble did not appear')
        if screenshot(bubble, output / 'native-pet-bubble.png', outer_frame=True):
            print('CAPTURE native-pet-bubble.png', flush=True)
        assert user.IsWindowVisible(pet)
        click_named('切换显隐', hwnd)
        wait_for(lambda: not user.IsWindowVisible(pet), 'Pet did not hide')
        click_named('切换显隐', hwnd)
        wait_for(lambda: user.IsWindowVisible(pet), 'Pet did not show')
        print('PASS C# test pet started and responded to owned bridge visibility commands', flush=True)

        close_coords = wait_for(lambda: point('关闭窗口', hwnd), 'Window close control not accessible')
        click(*close_coords)
        sample_motion(hwnd, output, 'native-window-close', 0.3)
        wait_for(lambda: not user.IsWindowVisible(hwnd), 'Close did not hide')
        assert proc.poll() is None
        tray_exit(proc.pid)
        assert proc.wait(timeout=15) == 0
        wait_for(lambda: not find('NaiwaDesktop.Source.v1'), 'Owned pet survived explicit tray exit')
        print('PASS window close hides, tray exit terminates application and owned pet', flush=True)
    finally:
        if acquired:
            user.UnregisterHotKey(None, 753)
        if duplicate is not None and duplicate.poll() is None:
            duplicate.terminate()
            duplicate.wait(5)
        if proc is not None and proc.poll() is None:
            proc.terminate()
            proc.wait(5)
        user.SetCursorPos(cursor.x, cursor.y)


if __name__ == '__main__':
    sys.exit(main())
