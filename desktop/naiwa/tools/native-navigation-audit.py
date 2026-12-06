"""Compare real Windows page, theme and focus with a known synthetic action sequence."""
from collections import deque
from contextlib import contextmanager
import ctypes
import json
import random
from threading import Event, Thread
import time

SEED = 4150


@contextmanager
def own_window_mouse(smoke, hwnd):
    """Observe button-down provenance only inside this isolated top-level window."""
    user, w = smoke.user, smoke.w
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, w.WPARAM, w.LPARAM)

    class MouseEvent(ctypes.Structure):
        _fields_ = [('position', w.POINT), ('data', w.DWORD), ('flags', w.DWORD),
                    ('time', w.DWORD), ('marker', ctypes.c_size_t)]

    kernel.GetModuleHandleW.argtypes = (w.LPCWSTR,)
    kernel.GetModuleHandleW.restype = w.HMODULE
    user.SetWindowsHookExW.argtypes = (ctypes.c_int, callback_type, w.HMODULE, w.DWORD)
    user.SetWindowsHookExW.restype = w.HANDLE
    user.UnhookWindowsHookEx.argtypes = (w.HANDLE,)
    user.CallNextHookEx.argtypes = (w.HANDLE, ctypes.c_int, w.WPARAM, w.LPARAM)
    user.CallNextHookEx.restype = ctypes.c_ssize_t
    user.GetMessageW.argtypes = (ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
    user.GetMessageW.restype = ctypes.c_int
    user.PostThreadMessageW.argtypes = (w.DWORD, w.UINT, w.WPARAM, w.LPARAM)
    button_down = {0x201, 0x204, 0x207, 0x20B}
    events = deque(maxlen=32)
    started = Event()
    thread_id, issues = [], []

    @callback_type
    def callback(code, message, raw):
        try:
            if code == 0 and message in button_down and user.GetForegroundWindow() == hwnd:
                item = ctypes.cast(raw, ctypes.POINTER(MouseEvent)).contents
                if smoke.root_hit((item.position.x, item.position.y)) == hwnd:
                    origin = ('tagged_probe' if item.marker == smoke.OWNED_POINTER_TAG and item.flags & 1 else
                              'other_injection' if item.flags & 1 else 'unmarked')
                    events.append({'moment': round(time.monotonic(), 3), 'origin': origin})
        except (OSError, ValueError) as error:
            issues.append(type(error).__name__)
        return user.CallNextHookEx(None, code, message, raw)

    def monitor():
        msg = w.MSG()
        user.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        thread_id.append(kernel.GetCurrentThreadId())
        hook = user.SetWindowsHookExW(14, callback, kernel.GetModuleHandleW(None), 0)
        if not hook:
            issues.append('mouse_observer_unavailable')
        started.set()
        if not hook:
            return
        try:
            while user.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user.DispatchMessageW(ctypes.byref(msg))
        finally:
            user.UnhookWindowsHookEx(hook)

    thread = Thread(target=monitor, daemon=True)
    thread.start()
    try:
        assert started.wait(5) and not issues, 'The isolated pointer observer did not start'
        yield events
        assert not issues, 'The isolated pointer observer failed'
    finally:
        if thread_id:
            user.PostThreadMessageW(thread_id[0], 0x12, 0, 0)
            thread.join(5)


def run(api, workspace, args, hwnd, pid, calls, profile):
    with own_window_mouse(api.smoke, hwnd) as mouse:
        try:
            inspect_navigation(api, workspace, args, hwnd, pid, calls, profile, mouse)
        finally:
            api.event('m5_nav_pointer', tagged=sum(row['origin'] == 'tagged_probe' for row in mouse),
                      recent_pointer=list(mouse), window=api.smoke.window_snapshot(hwnd))


def inspect_navigation(api, workspace, args, hwnd, pid, calls, profile, mouse):
    smoke, stability = api.smoke, api.stability
    appearance = profile / 'Local' / 'NaiwaModern' / 'appearance-v1.json'
    file = args.output / 'm5-合成附件.txt'
    file.write_text('M5 synthetic fixture for local parsing', encoding='utf-8')
    theme = 'dark'
    api.event('m5_nav_action', iteration=0, action='start_pet', target='pet_settings', source='uia_pointer',
              window=smoke.window_snapshot(hwnd), moment=time.monotonic())
    pet, duration = stability.pet_start(hwnd)
    api.event('ai_pet', connected=True, elapsed_seconds=duration)
    api.event('m5_nav_action', iteration=0, action='hide_pet', target='pet_visibility', source='uia',
              window=smoke.window_snapshot(hwnd), moment=time.monotonic())
    smoke.invoke_named('切换显隐', hwnd)
    api.wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')

    def record(iteration, action, target, source):
        api.event('m5_nav_action', iteration=iteration, action=action, target=target, source=source,
                  window=smoke.window_snapshot(hwnd), moment=time.monotonic())

    def verify(page):
        snapshot = smoke.window_snapshot(hwnd)
        settings = bool(api.present(hwnd, '设置分类'))
        editor = bool(api.present(hwnd, '输入你的问题'))
        actual = json.loads(appearance.read_text(encoding='utf-8'))['theme']
        if (settings, editor) != ((True, False) if page == 'settings' else (False, True)) or actual != theme or (
                snapshot['foreground_hwnd'] != hwnd or snapshot['maximized'] or smoke.user.IsWindowVisible(pet)):
            api.event('m5_nav_drift', expected_page=page, settings=settings, editor=editor, expected_theme=theme,
                      actual_theme=actual, window=snapshot, pet_visible=bool(smoke.user.IsWindowVisible(pet)),
                      preference_modified_ns=appearance.stat().st_mtime_ns,
                      recent_pointer=list(mouse)[-8:])
            raise AssertionError('Navigation, theme, focus or visibility departed from the declared action')

    def chat():
        smoke.invoke_named('当前对话', hwnd)
        smoke.wait_for(lambda: stability.chat_active(hwnd), 'Chat navigation did not settle')

    def open_appearance():
        smoke.invoke_named('设置', hwnd)
        api.wait_text(hwnd, '设置分类')
        smoke.invoke_named('外观', hwnd)
        api.wait_text(hwnd, '浅色')

    open_appearance()
    api.click_owned(hwnd, '深色')
    smoke.wait_for(lambda: smoke.point('深色', hwnd, selected=True)
                   and json.loads(appearance.read_text(encoding='utf-8'))['theme'] == theme,
                   'Dark appearance was not selected and written')
    chat()
    verify('chat')

    def answer(text, stop=False):
        count = len(calls)
        api.submit_accessibly(hwnd, text)
        smoke.wait_for(lambda: len(calls) == count + 1, 'Synthetic question did not reach the Provider')
        assert calls[-1]['messages'][-1]['content'] == text
        if stop:
            api.click_owned(hwnd, '停止生成')
        api.wait_text(hwnd, '已停止生成' if stop else api.SUCCESS)
        smoke.wait_for(lambda: not api.present(hwnd, '停止生成'), 'Composer did not reach its terminal state')

    bank = ('answer M5 合成会话甲', 'answer M5 合成会话乙')
    for text in bank:
        api.new_chat(hwnd, semantic=True)
        answer(text)
    active = 1
    actions = ['stop', 'attachment', 'settings', 'hotkey', 'tray'] * (args.navigation_rounds // 5)
    assert len(actions) == args.navigation_rounds
    random.Random(SEED).shuffle(actions)
    for i, action in enumerate(actions, 1):
        verify('chat')
        selected = 0 if active != 0 else 1
        record(i, 'switch', 'sidebar_session', 'uia')
        smoke.invoke_named(bank[selected], hwnd)
        api.wait_text(hwnd, f'会话操作 {bank[selected]}')
        smoke.wait_for(lambda: not smoke.point(bank[selected], hwnd, invoke=False, clickable=True),
                       'The selected sidebar session retained its inactive accessibility label')
        active = selected
        verify('chat')
        record(i, action, {'stop': 'composer_stop', 'attachment': 'owned_file_dialog',
                           'settings': 'appearance', 'hotkey': 'window_visibility', 'tray': 'notification_icon'}[action],
               {'stop': 'uia_pointer', 'attachment': 'uia_win32', 'settings': 'uia_pointer',
                'hotkey': 'win32_keys', 'tray': 'win32_pointer'}[action])
        if action == 'stop':
            api.new_chat(hwnd, semantic=True)
            active = None
            answer(f'stop M5 合成取消 {i}', stop=True)
        elif action == 'attachment':
            smoke.invoke_named('添加附件', hwnd)
            workspace.choose_file(smoke, hwnd, '选择要分析的本地文件', file)
            api.wait_text(hwnd, '已就绪')
            smoke.invoke_named(f'移除 {file.name}', hwnd)
            smoke.wait_for(lambda: not api.present(hwnd, file.name), 'Removed fixture remained attached')
        elif action == 'settings':
            open_appearance()
            verify('settings')
            theme = 'light' if theme == 'dark' else 'dark'
            label = '浅色' if theme == 'light' else '深色'
            record(i, 'theme', theme, 'verified_pointer')
            api.click_owned(hwnd, label)
            smoke.wait_for(lambda: smoke.point(label, hwnd, selected=True)
                           and json.loads(appearance.read_text(encoding='utf-8'))['theme'] == theme,
                           'The requested appearance was not persisted')
            verify('settings')
            chat()
        elif action == 'hotkey':
            stability.hotkey_state(hwnd, False)
            stability.hotkey_state(hwnd, True)
            smoke.wait_for(lambda: smoke.user.GetForegroundWindow() == hwnd, 'Global shortcut did not restore focus')
        else:
            assert smoke.minimize_restore_checks(hwnd, restore_from_tray=pid, atomic=True) == 'brand'
            smoke.wait_for(lambda: smoke.user.GetForegroundWindow() == hwnd, 'Tray did not restore focus')
        verify('chat')
        record(i, 'send', 'composer', 'uia')
        answer(f'answer M5 合成问答 {i}')
        verify('chat')
        api.event('m5_nav_round', iteration=i, route_matches=True, theme_matches=True, action=action, seed=SEED,
                  recent_pointer=list(mouse)[-8:])
