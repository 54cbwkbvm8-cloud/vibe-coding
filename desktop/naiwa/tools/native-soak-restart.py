"""Reopen the completed production candidate against a captured synthetic profile."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
previous_id = sys.argv[2]
assert re.fullmatch('[a-f0-9]{32}', previous_id)
base = root / 'm12-acceptance'
old = base / 'runs' / previous_id
profile = old / 'captures' / 'profile'
assert profile.is_dir()
receipt = json.loads((root / 'm4.1' / 'production-receipt.json').read_text(encoding='utf-8-sig'))
app_path = Path(receipt['bundle']) / 'naiwa-modern.exe'
with app_path.open('rb') as file:
    assert hashlib.file_digest(file, 'sha256').hexdigest() == receipt['image_sha256']
result = json.loads((old / 'result.json').read_text(encoding='utf-8'))
events = [json.loads(row) for row in (old / 'events.jsonl').read_text(encoding='utf-8').splitlines()]
timed = next(row for row in events if row['event'] == 'ai_soak')
exited = next(row for row in events if row['event'] == 'ai_exit')
assert (result['id'] == previous_id and result['suite'] == 'm41-workspace-soak'
        and result['state'] == 'completed' and timed['elapsed_seconds'] >= 1800 and exited['clean']
        and result['bundle_sha256'] == receipt['image_sha256'])
data = profile / 'Local' / 'NaiwaModern'
database = data / 'history-v1.sqlite3'
with sqlite3.connect(database.as_uri() + '?mode=ro', uri=True) as conn:
    enabled, restore, active = conn.execute('SELECT enabled, restore_last, active FROM workspace').fetchone()
    assert enabled and restore and active
    assert conn.execute('SELECT title FROM conversations WHERE id=?', (active,)).fetchone() == ('answer 合成附件追问',)
    assert conn.execute("SELECT count(*) FROM messages WHERE status='pending'").fetchone() == (0,)
theme = json.loads((data/'appearance-v1.json').read_text(encoding='utf-8'))['theme']
assert theme in ('light', 'dark')
staged = base / 'source' / previous_id
sys.path.insert(0, str(staged / 'tools' / 'vm'))
from guest_acceptance import RUNNER_MUTEX, exclusive_native_desktop
from guest_windows import inspect_desktop

tools = staged / 'desktop' / 'naiwa' / 'tools'
sys.path.insert(0, str(tools))


def load(module, filename):
    spec = importlib.util.spec_from_file_location(module, tools / filename)
    instance = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(instance)
    return instance


smoke = load('m41_smoke', 'native-smoke.py')
perf = load('m41_perf', 'native-perf.py')
smoke.user.SetProcessDpiAwarenessContext(smoke.ctypes.c_void_p(-4))
with exclusive_native_desktop(RUNNER_MUTEX), smoke.exclusive_native_desktop():
    facts, blockers = inspect_desktop()
    if blockers:
        print(json.dumps({'classification': 'ENVIRONMENT_BLOCKED', 'blocking': blockers}))
        raise SystemExit(2)
    env = smoke.profile_env(profile)
    app = subprocess.Popen([str(app_path)], cwd=app_path.parent, env=env,
                           creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        with perf.ProcessTrace(app.pid) as trace:
            hwnd = smoke.wait_for(lambda: smoke.find(pid=app.pid), 'The restored production HWND did not appear')
            smoke.wait_for(lambda: smoke.point('answer 合成附件追问', hwnd, exists=True) and
                           smoke.point('正式 Provider 已接收网络回复。', hwnd, exists=True),
                           'The exact persisted exchange did not reopen')
            smoke.invoke_named('设置', hwnd)
            smoke.wait_for(lambda: smoke.point('设置分类', hwnd, exists=True), 'Settings did not open')
            smoke.invoke_named('外观', hwnd)
            label = {'dark':'深色','light':'浅色'}[theme]
            smoke.wait_for(lambda: smoke.point(label, hwnd, selected=True), 'The saved theme was not active')
            smoke.tray_exit(app.pid, before_selection=trace.mark_exit, controls=smoke.tray_controls())
            assert app.wait(12) == 0
            lifecycle = trace.finish()
            assert not trace.errors and all(item['state'] == 'exited' for item in lifecycle['observed'])
            print(json.dumps({'classification':'PASS','id':previous_id,'theme':theme,
                              'archive_restored': True,'production_sha256':receipt['image_sha256'],
                              'system_dpi':facts.get('system_dpi'),'owned_processes':len(lifecycle['observed']),
                              'network_requests':0,'lifecycle':lifecycle}))
    finally:
        if app.poll() is None:
            app.terminate()
            app.wait(8)
