"""Measure the existing Windows release with a fresh synthetic profile each run."""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools' / 'vm'))
from release_smoke import app_window, log_has, send_keys, user32, wait_for
from pet_lifecycle_smoke import process_counters


def gpu_samples(pids):
    selectors = '|'.join(f'pid_{pid}_' for pid in pids)
    command = f'''$ErrorActionPreference='Stop'; $rows=@(Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine);
    if (!$rows) {{exit 2}}
    $selected=@($rows | Where-Object Name -match '{selectors}');
    if (!$selected) {{exit 3}}
    foreach($r in $selected) {{ if($r.Name -match '^pid_(\\d+)_.*_engtype_(.+)$') {{"$($matches[1])|$($matches[2])|$($r.UtilizationPercentage)"}} }}'''
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', command],
                            capture_output=True, text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode or not result.stdout.strip():
        return {'status': 'unavailable', 'probe_exit': result.returncode}
    readings = {}
    for line in result.stdout.splitlines():
        pid, engine, usage = line.split('|')
        reading = readings.setdefault(pid, {})
        reading[engine] = max(reading.get(engine, 0), int(usage))
    return {'status': 'sampled', 'max_engine_percent_by_process': [readings.get(str(pid)) for pid in pids]}


def native_hotkey_probe():
    api = ctypes.WinDLL('user32', use_last_error=True)
    slot = 0x2271
    mask = 0x4000 | 0x0001 | 0x0002 | 0x0004
    key = 0x7B  # F12, synthetic modifier combination
    for candidate in range(key, key - 7, -1):
        if api.RegisterHotKey(None, slot, mask, candidate):
            key = candidate
            break
    else:
        raise RuntimeError('No isolated test hotkey available')
    child = ('import ctypes,sys; w=ctypes.WinDLL("user32",use_last_error=True); '
             'ok=w.RegisterHotKey(None,37,int(sys.argv[1]),int(sys.argv[2])); '
             'print(int(ok),ctypes.get_last_error()); '
             'w.UnregisterHotKey(None,37) if ok else None')
    try:
        conflict = subprocess.check_output([sys.executable, '-c', child, str(mask), str(key)], text=True).split()
        assert conflict == ['0', '1409'], conflict
    finally:
        assert api.UnregisterHotKey(None, slot)
    recovered = subprocess.check_output([sys.executable, '-c', child, str(mask), str(key)], text=True).split()
    assert recovered[0] == '1', recovered
    return 'registration, cross-process conflict 1409, release and recovery'


def one_run(exe, profile, idle_seconds):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('QT_', 'NAIWA_', 'PYTHON'))}
    env.update(APPDATA=str(profile / 'Roaming'), LOCALAPPDATA=str(profile / 'Local'))
    pref = Path(env['APPDATA']) / 'AIQuizOverlay'
    pref.mkdir(parents=True)
    (pref / 'config.json').write_text(json.dumps({'theme': 'light', 'motion_mode': 'off'}))
    pet_log = Path(env['LOCALAPPDATA']) / 'NaiwaDesktopPet' / 'bridge.log'
    app_log = pref / 'logs' / 'app.log'
    assert not user32.FindWindowW(None, 'NaiwaDesktop.Source.v1'), 'another pet is running'
    start = time.monotonic()
    with subprocess.Popen([exe], cwd=exe.parent, env=env) as app:
        try:
            wait_for(lambda: log_has(app_log, 'app_started'), 'assistant startup marker missing')
            started = time.monotonic() - start
            wait_for(lambda: log_has(pet_log, 'trusted'), 'desktop pet did not authenticate')
            ready = time.monotonic() - start
            pet = wait_for(lambda: user32.FindWindowW(None, 'NaiwaDesktop.Source.v1'), 'pet window missing')
            window = wait_for(lambda: app_window(app.pid), 'assistant window missing')
            reveal = None
            if not user32.IsWindowVisible(window):
                after_key = time.monotonic()
                send_keys(0x11, 0x12, 0x51)  # Ctrl+Alt+Q in this fresh profile.
                wait_for(lambda: user32.IsWindowVisible(window), 'registered shortcut did not reveal assistant')
                reveal = round(time.monotonic() - after_key, 3)
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(pet, ctypes.byref(owner))
            output = {'app_started_s': round(started, 3), 'pet_trusted_s': round(ready, 3),
                      'reveal_after_shortcut_s': reveal,
                      'in_scope_processes': 2, 'window_dpi': user32.GetDpiForWindow(window)}
            if idle_seconds:
                pids = (app.pid, owner.value)
                first = [process_counters(pid) for pid in pids]
                tick = time.monotonic()
                output['gpu'] = gpu_samples(pids)
                time.sleep(max(0, idle_seconds - (time.monotonic() - tick)))
                elapsed = time.monotonic() - tick
                output['idle_seconds'] = round(elapsed, 2)
                for process, pid, old in zip(('assistant', 'pet'), pids, first):
                    cpu, memory, handles = process_counters(pid)
                    output[process] = {'single_core_cpu_percent': round((cpu-old[0])*100/elapsed, 2),
                                       'working_set_mib': [round(old[1], 1), round(memory, 1)],
                                       'handles': [old[2], handles]}
            return output
        finally:
            if app.poll() is None:
                app.terminate()
                app.wait(timeout=10)
            wait_for(lambda: not user32.FindWindowW(None, 'NaiwaDesktop.Source.v1'), 'owned pet remained after parent exit')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    user32.GetDpiForWindow.argtypes = (wintypes.HWND,)
    cursor = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(cursor))
    exe = args.bundle.resolve() / '奶蛙的荣光.exe'
    try:
        with tempfile.TemporaryDirectory(prefix='naiwa-m0-') as place:
            samples = []
            for index in range(3):
                sample = one_run(exe, Path(place) / str(index), 60 if index == 0 else 0)
                samples.append(sample)
                print(json.dumps({'launch': index+1, **sample}), flush=True)
            print(json.dumps({'median_app_started_s': statistics.median(x['app_started_s'] for x in samples),
                              'median_pet_trusted_s': statistics.median(x['pet_trusted_s'] for x in samples),
                              'native_win32_hotkey': native_hotkey_probe()}))
    finally:
        user32.SetCursorPos(cursor.x, cursor.y)


if __name__ == '__main__':
    main()
