"""Exercise the extracted release in the interactive Windows test session."""

from __future__ import annotations

import argparse
import base64
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from native_test_session import checkpoint, exclusive_native_desktop

user32 = ctypes.windll.user32
user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
user32.FindWindowW.restype = wintypes.HWND
user32.WindowFromPoint.argtypes = (wintypes.POINT,)
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
user32.GetAncestor.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND
user32.IsWindowVisible.argtypes = (wintypes.HWND,)
user32.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.keybd_event.argtypes = (wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t)
user32.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class NotifyIconIdentifier(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('window', wintypes.HWND),
                ('id', wintypes.UINT), ('guid', ctypes.c_byte * 16)]


def wait_for(check, description, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        checkpoint()
        value = check()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError(description)


def send_keys(*keys):
    for key in keys:
        user32.keybd_event(key, 0, 0, 0)
    for key in reversed(keys):
        user32.keybd_event(key, 0, 2, 0)


def click(x, y, *, right=False):
    assert user32.SetCursorPos(round(x), round(y))
    time.sleep(0.08)
    down, up = (8, 16) if right else (2, 4)
    user32.mouse_event(down, 0, 0, 0, 0)
    time.sleep(0.04)
    user32.mouse_event(up, 0, 0, 0, 0)


def app_windows(pid):
    candidates = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback_type
    def collect(hwnd, _data):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            title = ctypes.create_unicode_buffer(96)
            user32.GetWindowTextW(hwnd, title, len(title))
            if title.value == '奶蛙的荣光':
                candidates.append(hwnd)
        return 1

    user32.EnumWindows(collect, 0)
    return candidates


def app_window(pid):
    return next(iter(app_windows(pid)), None)


def record_hotkey_windows(pid, watched, phase):
    print(json.dumps({'event': 'legacy_hotkey_state', 'phase': phase, 'watched': watched,
                      'windows': [{'hwnd': hwnd, 'visible': bool(user32.IsWindowVisible(hwnd))}
                                  for hwnd in app_windows(pid)]}), flush=True)


def automation_matches(names, env, pid=0, *, invoke=False):
    # Query only fixed UI labels in the test app or the Windows notification area.
    values = ','.join(f"'{name}'" for name in names)
    script = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::RootElement
$prop=[Windows.Automation.AutomationElement]::NameProperty
$names=@(__NAMES__)
foreach($name in $names){
 $condition=[Windows.Automation.PropertyCondition]::new($prop,$name)
 foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
  if(__PID__ -gt 0 -and $node.Current.ProcessId -ne __PID__){continue}
  if($node.Current.IsOffscreen){continue}
  if(__INVOKE__){
   $pattern=$null
   if($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){
    $pattern.Invoke()
    Write-Output ('{0}|0|0' -f $name)
    continue
   }
  }
  $r=$node.Current.BoundingRectangle
  if($r.Width -gt 0 -and $r.Height -gt 0){
   Write-Output ('{0}|{1}|{2}' -f $name,([int]($r.X+$r.Width/2)),([int]($r.Y+$r.Height/2)))
  }
 }
}
'''.replace('__NAMES__', values).replace('__PID__', str(pid)).replace('__INVOKE__', '$true' if invoke else '$false')
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    response = subprocess.run(
        ['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
        check=True, capture_output=True, encoding='utf-8', timeout=20, env=env,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return {name: (int(x), int(y)) for name, x, y in (line.split('|') for line in response.stdout.splitlines())}


def tray_icons(*pids):
    read_rect = ctypes.windll.shell32.Shell_NotifyIconGetRect
    read_rect.argtypes = (ctypes.POINTER(NotifyIconIdentifier), ctypes.POINTER(wintypes.RECT))
    found = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback_type
    def collect(hwnd, _data):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value in pids:
            for icon_id in range(8):
                identifier = NotifyIconIdentifier(ctypes.sizeof(NotifyIconIdentifier), hwnd, icon_id)
                bounds = wintypes.RECT()
                if read_rect(ctypes.byref(identifier), ctypes.byref(bounds)) == 0:
                    found.append((owner.value, icon_id, bounds))
        return 1

    user32.EnumWindows(collect, 0)
    return found


def pet_tray_rect(pet_handle):
    pet_pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(pet_handle, ctypes.byref(pet_pid))
    return next((bounds for _, icon_id, bounds in tray_icons(pet_pid.value) if icon_id == 1), None)


def window_at(position):
    hit = user32.WindowFromPoint(wintypes.POINT(*position))
    return user32.GetAncestor(hit, 2) if hit else None


def window_class(hwnd):
    name = ctypes.create_unicode_buffer(120)
    if hwnd:
        user32.GetClassNameW(hwnd, name, len(name))
    return name.value


def owned_popups(pid):
    matches = []
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback
    def visit(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            name = window_class(hwnd)
            if name.startswith('Qt') and 'Popup' in name:
                matches.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    return matches


def activate_tray_item(env, label, pid, pet_handle):
    caret = ('Show hidden icons', '显示隐藏的图标')
    entries = automation_matches(caret, env)
    button = next((entries[name] for name in caret if name in entries), None)
    taskbar = user32.FindWindowW('Shell_TrayWnd', None)
    overflow_class = 'TopLevelWindowForOverflowXamlIsland'

    def is_overflow(rect):
        return (button is not None and rect.left <= button[0] < rect.right
                and rect.top <= button[1] < rect.bottom)

    wait_for(lambda: pet_tray_rect(pet_handle), 'packaged native tray icon is missing')

    def interactable_icon():
        bounds = pet_tray_rect(pet_handle)
        if bounds is None or is_overflow(bounds):
            return None
        width, height = bounds.right - bounds.left, bounds.bottom - bounds.top
        # A tooltip or another overlay can cover the center of a valid icon.
        # Every candidate remains inside the current shell-reported icon.
        for x, y in ((2, 2), (1, 2), (3, 2), (2, 1), (2, 3)):
            point = (bounds.left + width * x // 4, bounds.top + height * y // 4)
            hit = window_at(point)
            if hit and (hit == taskbar or window_class(hit) == overflow_class):
                return point
        return None

    overflow = user32.FindWindowW(overflow_class, None)
    if (not interactable_icon() and button is not None
            and not (overflow and user32.IsWindowVisible(overflow))):
        # Explorer may keep reporting an icon's last overflow rectangle even
        # after dismissing the flyout. Check the actual hit before opening it.
        assert window_at(button) == taskbar, 'notification-area chevron is covered'
        click(*button)
    try:
        point = wait_for(interactable_icon, 'packaged tray icon is covered or still in closed overflow')
    except AssertionError as error:
        bounds = pet_tray_rect(pet_handle)
        overflow = user32.FindWindowW(overflow_class, None)
        icon_rect = None
        hit_class = None
        if bounds:
            icon_rect = bounds.left, bounds.top, bounds.right, bounds.bottom
            hit_class = window_class(window_at(((bounds.left + bounds.right) // 2,
                                                (bounds.top + bounds.bottom) // 2)))
            if hit_class not in ('Shell_TrayWnd', overflow_class):
                hit_class = 'other'
        raise AssertionError(f'{error}; icon_rect={icon_rect}, hit={hit_class}, '
                             f'chevron={button}, overflow_visible={bool(overflow and user32.IsWindowVisible(overflow))}') from error
    shell_window = window_at(point)
    shell_pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(shell_window, ctypes.byref(shell_pid))
    labelled = automation_matches(('奶蛙的荣光',), env, shell_pid.value).get('奶蛙的荣光')
    bounds = pet_tray_rect(pet_handle)
    if (labelled and bounds is not None
            and bounds.left <= labelled[0] < bounds.right and bounds.top <= labelled[1] < bounds.bottom
            and window_at(labelled) == shell_window):
        point = labelled
    def click_when_settled():
        current = interactable_icon()
        if not current:
            return False
        current_shell = window_at(current)
        latest = pet_tray_rect(pet_handle)
        chosen = current
        if (labelled and latest is not None
                and latest.left <= labelled[0] < latest.right
                and latest.top <= labelled[1] < latest.bottom
                and window_at(labelled) == current_shell):
            chosen = labelled
        if not user32.SetCursorPos(*chosen):
            return False
        ctypes.windll.dwmapi.DwmFlush()
        cursor = wintypes.POINT()
        current = interactable_icon()
        latest = pet_tray_rect(pet_handle)
        if not current or not latest or not user32.GetCursorPos(ctypes.byref(cursor)):
            return False
        if not (latest.left < cursor.x < latest.right and latest.top < cursor.y < latest.bottom
                and window_at((cursor.x, cursor.y)) == window_at(current)):
            return False
        for event in (8, 16):
            user32.mouse_event(event, 0, 0, 0, 0)
            time.sleep(0.04)
        return True

    assert not owned_popups(pid), 'Previous Qt popup still covers the notification area'
    wait_for(click_when_settled, 'owned tray icon moved or is covered')
    visible = wait_for(lambda: owned_popups(pid), 'Right click did not open an owned Qt popup')
    print(json.dumps({'event': 'legacy_tray_popup', 'popup_count': len(visible),
                      'target_action': label, 'pid': pid}), flush=True)

    def menu_action():
        coords = automation_matches((label,), env, pid).get(label)
        if not coords:
            return None
        popup = window_at(coords)
        owner = wintypes.DWORD()
        if popup:
            user32.GetWindowThreadProcessId(popup, ctypes.byref(owner))
        return (coords, popup) if owner.value == pid else None

    try:
        coords, popup = wait_for(menu_action, f'tray item missing: {label}')
    except AssertionError as error:
        latest = pet_tray_rect(pet_handle)
        icon_bounds = (latest.left, latest.top, latest.right, latest.bottom) if latest else None
        foreground = user32.GetForegroundWindow()
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(foreground, ctypes.byref(owner))
        role = 'assistant' if owner.value == pid else 'explorer' if owner.value == shell_pid.value else 'other'
        raise AssertionError(
            f'{error}; click={point}, icon_rect={icon_bounds}, exact_label={labelled}, '
            f'foreground={role}, owned_popups={len(owned_popups(pid))}'
        ) from error
    invoked = automation_matches((label,), env, pid, invoke=True)
    if (0, 0) not in invoked.values():
        assert window_at(coords) == popup, 'tray action is covered'
        click(*coords)
    wait_for(lambda: not user32.IsWindowVisible(popup), f'tray menu did not close: {label}')


def log_has(path, message):
    return path.is_file() and message in path.read_text(encoding='utf-8-sig', errors='replace')


@exclusive_native_desktop()
def main():
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('profile', type=Path)
    parser.add_argument('--idle-seconds', type=int, default=0)
    parser.add_argument('--tray-cycles', type=int, default=1)
    args = parser.parse_args()
    if args.tray_cycles < 1:
        parser.error('--tray-cycles must be positive')
    bundle = args.bundle.resolve()
    profile = args.profile.resolve()
    profile.mkdir(parents=True, exist_ok=False)
    exe = bundle / '奶蛙的荣光.exe'
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('NAIWA_', 'QT_', 'PYTHON'))}
    windows = Path(os.environ['SystemRoot'])
    env.update(PATH=os.pathsep.join(str(p) for p in (windows / 'System32', windows)),
               APPDATA=str(profile / 'Roaming'), LOCALAPPDATA=str(profile / 'Local'))
    assert all(subprocess.run(['where.exe', name], env=env, cwd=bundle, capture_output=True).returncode != 0
               for name in ('python.exe', 'dotnet.exe'))
    print('PASS isolated process PATH contains no Python or .NET SDK commands', flush=True)

    worker = bundle / 'naiwa-attachment-worker.exe'
    sample = profile / '中文合成附件.txt'
    content = '发布包附件合成样本'
    sample.write_text(content, encoding='utf-8')
    initial_hash = hashlib.sha256(sample.read_bytes()).digest()
    result = subprocess.run([worker, sample, '--crash'], check=True, env=env,
                            cwd=bundle, capture_output=True, timeout=12)
    output = result.stdout.splitlines()
    assert len(output) == 1 and not result.stderr
    payload = json.loads(output[0])
    assert payload['ok'] and content in payload['attachment']['text']
    assert hashlib.sha256(sample.read_bytes()).digest() == initial_hash
    sensitive = profile / 'id_rsa'
    sensitive.write_bytes(b'synthetic rejected sample')
    blocked = subprocess.run([worker, sensitive], check=True, env=env,
                             cwd=bundle, capture_output=True, timeout=12)
    assert json.loads(blocked.stdout) == {'ok': False, 'error': 'sensitive_file'}
    print('PASS frozen worker handles a Unicode attachment read-only and rejects a sensitive filename', flush=True)

    voice_report = profile / 'voice-test.json'
    voice_env = dict(env, NAIWA_VOICE_BUNDLE_SELFTEST='1', NAIWA_VOICE_SELFTEST_OUTPUT=str(voice_report))
    assert subprocess.run([exe], cwd=bundle, env=voice_env, timeout=45).returncode == 0
    voice = json.loads(voice_report.read_text(encoding='utf-8'))
    assert voice['ok'] and voice['sherpa_onnx_loaded'] and voice['sounddevice_loaded']
    print('PASS frozen native audio libraries loaded without recording', flush=True)

    prefs = Path(env['APPDATA']) / 'AIQuizOverlay'
    prefs.mkdir(parents=True)
    config = prefs / 'config.json'
    config.write_text(json.dumps({'access_method': 'official_browser', 'theme': 'dark'}), encoding='utf-8')
    pet_log = Path(env['LOCALAPPDATA']) / 'NaiwaDesktopPet' / 'bridge.log'
    app_log = prefs / 'logs' / 'app.log'
    cursor = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(cursor))
    pet = lambda: user32.FindWindowW(None, 'NaiwaDesktop.Source.v1')
    assert not pet(), 'a desktop pet already existed before testing the release'
    app = subprocess.Popen([exe], env=env, cwd=bundle)
    duplicate = None
    try:
        wait_for(lambda: log_has(pet_log, 'trusted'), 'packaged pet did not authenticate', timeout=45)
        pet_handle = wait_for(pet, 'packaged pet window missing')
        assert json.loads(config.read_text(encoding='utf-8-sig'))['access_method'] == 'api'
        print('PASS Chinese extraction path, isolated profile, trusted pet and optional-component fallback', flush=True)

        hwnd = wait_for(lambda: app_window(app.pid), 'packaged assistant window missing')
        initial = bool(user32.IsWindowVisible(hwnd))
        record_hotkey_windows(app.pid, hwnd, 'before_toggle')
        send_keys(0x11, 0x12, 0x51)
        try:
            wait_for(lambda: bool(user32.IsWindowVisible(hwnd)) != initial, 'registered global hotkey did not toggle')
        finally:
            record_hotkey_windows(app.pid, hwnd, 'after_toggle')
        send_keys(0x11, 0x12, 0x51)
        try:
            wait_for(lambda: bool(user32.IsWindowVisible(hwnd)) == initial, 'global hotkey did not restore visibility')
        finally:
            record_hotkey_windows(app.pid, hwnd, 'after_restore')
        duplicate = subprocess.Popen([exe], env=env, cwd=bundle)
        wait_for(lambda: log_has(app_log, 'duplicate_instance_blocked'), 'single-instance guard did not activate')
        dialog = wait_for(lambda: app_window(duplicate.pid), 'single-instance dialog missing')
        user32.PostMessageW(dialog, 0x0010, 0, 0)
        assert duplicate.wait(timeout=10) == 0 and app.poll() is None
        print('PASS registered global hotkey, keyboard-visible duplicate dialog and single instance', flush=True)

        for cycle in range(1, args.tray_cycles + 1):
            activate_tray_item(env, '显示/隐藏桌宠', app.pid, pet_handle)
            wait_for(lambda: not user32.IsWindowVisible(pet_handle), 'system tray did not hide the desktop pet')
            activate_tray_item(env, '显示/隐藏桌宠', app.pid, pet_handle)
            wait_for(lambda: user32.IsWindowVisible(pet_handle), 'system tray did not show the desktop pet')
            assert pet() == pet_handle, 'tray cycle replaced the owned pet'
            windows = app_windows(app.pid)
            visible_windows = sum(bool(user32.IsWindowVisible(window)) for window in windows)
            assert visible_windows <= 1 and app.poll() is None, 'duplicate visible assistant or lost process'
            pet_pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(pet_handle, ctypes.byref(pet_pid))
            icons = tray_icons(app.pid, pet_pid.value)
            assert [(pid, icon) for pid, icon, _ in icons] == [(pet_pid.value, 1)], 'expected one desktop pet tray icon'
            print(f'PASS tray cycle {cycle}/{args.tray_cycles}: visible, hidden, visible; '
                  f'assistant windows={len(windows)}/{visible_windows} visible, tray icons={len(icons)}', flush=True)
        print('PASS actual Windows tray right-click, shared menu and pet hide/show', flush=True)

        if args.idle_seconds:
            from pet_lifecycle_smoke import process_counters

            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(pet_handle, ctypes.byref(owner))
            pids = {'main': app.pid, 'pet': owner.value}
            initial = {name: process_counters(pid) for name, pid in pids.items()}
            started = time.monotonic()
            time.sleep(args.idle_seconds)
            elapsed = time.monotonic() - started
            for name, pid in pids.items():
                cpu, mem, handles = process_counters(pid)
                first_cpu, first_mem, first_handles = initial[name]
                print(f'IDLE {name} {elapsed:.1f}s one_core={100*(cpu-first_cpu)/elapsed:.2f}% '
                      f'MiB={first_mem:.1f}->{mem:.1f} handles={first_handles}->{handles}', flush=True)

        activate_tray_item(env, '退出', app.pid, pet_handle)
        assert app.wait(timeout=15) == 0
        wait_for(lambda: not pet(), 'desktop pet remained after tray exit')
        assert log_has(app_log, 'app_cleanup_finished') and log_has(pet_log, 'bridge_quit_requested')
        assert not log_has(app_log, 'unhandled_exception')
        print('PASS tray exit closed both processes and completed cleanup', flush=True)
    finally:
        if duplicate is not None and duplicate.poll() is None:
            duplicate.terminate()
        if app.poll() is None:
            app.terminate()
            app.wait(timeout=10)
        user32.SetCursorPos(cursor.x, cursor.y)


if __name__ == '__main__':
    main()
