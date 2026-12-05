"""Run repeatable M1.1 lifecycle and soak cases in a Windows interactive session."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import time

spec = importlib.util.spec_from_file_location('m11_perf', Path(__file__).with_name('native-perf.py'))
perf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(perf)
smoke = perf.smoke
user = smoke.user
M3 = False

def event(kind, **values):
    print(json.dumps({'event': kind, **values}, ensure_ascii=True), flush=True)


def failure_reason(error):
    # Windows exceptions can include the full bundle or profile path. Keep
    # the measurable error detail without exporting its command arguments.
    if isinstance(error, subprocess.TimeoutExpired):
        return f'Test process did not finish within {error.timeout:g} seconds'
    if isinstance(error, OSError):
        code = getattr(error, 'winerror', None) or error.errno
        return f'Windows test operation failed (code {code})'
    return str(error)


def hotkey_state(hwnd, visible):
    smoke.keys(*smoke.HOTKEY)
    smoke.wait_for(lambda: bool(user.IsWindowVisible(hwnd)) == visible, 'Unexpected hotkey visibility')
    assert smoke.find() == hwnd

def navigate(hwnd, control, arrived, failure, *, invoke_even_if_arrived=False):
    if not invoke_even_if_arrived and arrived():
        return
    if M3:
        def target():
            coords = smoke.point(control, hwnd, scroll=True, clickable=True)
            return coords if coords and user.GetForegroundWindow() == hwnd and smoke.root_hit(coords) == hwnd else None

        coords = smoke.wait_for(target, f'Owned navigation control not hit: {control}')
        event('navigation_target', control=control, coordinates=coords, window=smoke.window_snapshot(hwnd))
        smoke.click_owned_control(hwnd, coords)
    else:
        smoke.invoke_named(control, hwnd)
    try:
        smoke.wait_for(arrived, failure, timeout=5)
    except AssertionError:
        if M3:
            event('navigation_unconfirmed', control=control,
                  control_exists=bool(smoke.point(control, hwnd, exists=True)),
                  window=smoke.window_snapshot(hwnd))
        # Independently focus the real navigation control before sending Enter.
        smoke.wait_for(lambda: smoke.point(control, hwnd, focus_target=True),
                       f'Navigation control did not receive focus: {control}')
        smoke.keys(0x0D, foreground=hwnd)
        smoke.wait_for(arrived, failure)


def open_settings(hwnd, scroll_to_pet=False):
    def settings_arrived():
        if M3:
            return bool(smoke.point('设置分类', hwnd, exists=True))
        return (smoke.point('Windows 窗口', hwnd, exists=True)
                and not smoke.point('对话', hwnd, exists=True)
                and not smoke.point('按钮和表单', hwnd, exists=True))

    navigate(hwnd, '设置', settings_arrived, 'Settings did not replace the prior page')
    if M3 and scroll_to_pet:
        navigate(hwnd, '桌宠', lambda: smoke.point('启动桌宠', hwnd), 'Pet settings category did not open')
        return
    if not scroll_to_pet or smoke.point('启动桌宠', hwnd):
        return
    # Focusing the known control scrolls its own WebView2 container without
    # relying on which content happens to be under the physical pointer.
    if smoke.point('启动桌宠', hwnd, focus=True) == (0, 0):
        smoke.wait_for(lambda: smoke.point('启动桌宠', hwnd), 'Focused pet controls did not scroll into view')
        return
    left, top, right, bottom = smoke.rect(hwnd)
    point = (right - max(40, (right-left)//8), (top+bottom)//2)
    hit = user.WindowFromPoint(smoke.w.POINT(*point))
    assert user.GetAncestor(hit, 2) == hwnd, 'Settings scrolling target is covered'
    assert user.SetCursorPos(*point)
    user.mouse_event(0x0800, 0, 0, -720, 0)
    smoke.wait_for(lambda: smoke.point('启动桌宠', hwnd), 'Pet settings did not scroll into view')


def select_theme(hwnd, theme):
    if M3:
        open_settings(hwnd)
        navigate(hwnd, '外观', lambda: smoke.point('深色', hwnd), 'Appearance category did not open')
        smoke.click_named(theme, hwnd)
        smoke.wait_for(lambda: smoke.point(theme, hwnd, selected=True), f'Theme radio selection was not confirmed: {theme}')
        return
    def select():
        return smoke.point(theme, hwnd, scroll=True, select=True)

    result = select()
    if not result and smoke.point('打开对话框', hwnd):
        event('settings_navigation_changed', page='gallery')
        open_settings(hwnd)
    if not result:
        smoke.wait_for(select, f'Theme is not reachable: {theme}', timeout=12)
    smoke.wait_for(lambda: smoke.point(theme, hwnd, selected=True), f'Theme selection was not confirmed: {theme}')


def pet_start(hwnd, *, expected=None):
    open_settings(hwnd, scroll_to_pet=True)
    if expected is not None:
        assert smoke.find('NaiwaDesktop.Source.v1') == expected, 'Desktop pet changed before status refresh'
    before = time.perf_counter()
    if not smoke.point('已验证身份 · 可见', hwnd):
        smoke.invoke_named('启动桌宠', hwnd)
    pet = smoke.wait_for(lambda: smoke.find('NaiwaDesktop.Source.v1'), 'Pet HWND missing', timeout=30)
    if expected is not None:
        assert pet == expected, 'Returning to settings started a different desktop pet'
    smoke.wait_for(lambda: smoke.point('已验证身份 · 可见', hwnd), 'Pet authentication missing', timeout=30)
    return pet, round(time.perf_counter()-before, 3)

def chat_active(hwnd):
    if M3:
        return (smoke.point('对话内容', hwnd, exists=True)
                and smoke.point('输入你的问题', hwnd)
                and not smoke.point('设置分类', hwnd, exists=True)
                and not smoke.point('按钮和表单', hwnd, exists=True))
    return (smoke.point('对话', hwnd, exists=True)
            and not smoke.point('按钮和表单', hwnd, exists=True)
            and not smoke.point('Windows 窗口', hwnd, exists=True))


def new_chat(hwnd):
    def conversation_is_clear():
        return chat_active(hwnd) and not smoke.point('分片通过 Rust 送达。', hwnd, exists=True)

    navigate(hwnd, '新建对话', conversation_is_clear, 'The empty chat did not replace the prior page',
             invoke_even_if_arrived=True)


def navigation_check(hwnd):
    navigate(hwnd, '基础组件', lambda: smoke.point('按钮和表单', hwnd, exists=True),
             'Component gallery did not open')
    assert smoke.point('输入你的问题', hwnd, exists=True), 'The example composer should exist in the gallery'
    assert not chat_active(hwnd), 'The gallery example composer was mistaken for the chat page'
    open_settings(hwnd)
    new_chat(hwnd)
    send(hwnd)
    event('navigation_verified')



def send(hwnd, stop=False):
    editor = '输入你的问题'
    smoke.wait_for(lambda: chat_active(hwnd) and smoke.point(editor, hwnd),
                   'Chat page was not active before sending')
    if not smoke.point(editor, hwnd, focused=True):
        smoke.click_named(editor, hwnd)
    smoke.wait_for(lambda: user.GetForegroundWindow() == hwnd and smoke.point(editor, hwnd, focused=True),
                   'The owned chat editor did not receive keyboard focus')
    message = 'M1.1 合成问题 🐸'
    smoke.unicode_input(message, hwnd)
    # React replaces Send with Stop in the same composer slot. Locate the
    # slot before submitting so UI Automation startup cannot outlast the stream.
    stop_point = smoke.wait_for(lambda: smoke.point('发送', hwnd), 'Composer action missing') if stop else None
    start = time.perf_counter()
    smoke.keys(0x0D, foreground=hwnd)
    if stop_point is not None:
        hit = user.WindowFromPoint(smoke.w.POINT(*stop_point))
        assert user.GetAncestor(hit, 2) == hwnd
        smoke.click(*stop_point)
        smoke.wait_for(lambda: smoke.point(message, hwnd), 'Cancelled user message missing')
        assert not smoke.point('停止生成', hwnd), 'Stream cancellation did not end'
        assert not smoke.point('分片通过 Rust 送达。', hwnd), 'Stop arrived after the full reply'
        return {}
    heading, tail = 'Python 离线演示', '分片通过 Rust 送达。'
    visible = smoke.wait_for(
        lambda: ('heading', p) if (p := smoke.point(heading, hwnd)) else
        (('tail', p) if (p := smoke.point(tail, hwnd)) else None),
        'Fixture reply did not reach WebView2')
    observed = time.perf_counter()
    if visible[0] == 'heading':
        smoke.wait_for(lambda: smoke.point(tail, hwnd), 'Fixture stream did not finish')
        return {'first_chunk_upper_s': round(observed-start, 3),
                'complete_upper_s': round(time.perf_counter()-start, 3)}
    # Auto-scroll may place the start of a complete reply outside the viewport.
    # Verify it using real wheel input without assigning a first-fragment time.
    wheel_in_window(hwnd, visible[1])
    paragraph = smoke.wait_for(lambda: smoke.point(heading, hwnd), 'Initial fixture paragraph was not rendered')
    wheel_in_window(hwnd, paragraph, delta=-1200)
    smoke.wait_for(lambda: smoke.point(tail, hwnd), 'Complete fixture reply is no longer reachable')
    event('reply_heading_after_scroll', window=smoke.window_snapshot(hwnd))
    return {'first_chunk_upper_s': None, 'complete_upper_s': round(observed-start, 3)}

def stats(root, window, pet, before, previous_clock, previous_system):
    current = perf.tree_sample(root)
    now = time.perf_counter()
    system = perf.system_cpu()
    elapsed = now - previous_clock
    for pid, record in current.items():
        if pid in before and before[pid]['created'] == record['created']:
            record['cpu_single_core_percent'] = round(100 * (record['cpu']-before[pid]['cpu']) / elapsed, 5)
    delta = tuple(b-a for a, b in zip(previous_system, system))
    usage = 100 * (1 - delta[0]/(delta[1]+delta[2])) if delta[1] + delta[2] else None
    totals = {}
    for field in ('working_set', 'private_working_set', 'private', 'commit_size', 'handles', 'threads',
                  'cpu_single_core_percent'):
        values = [record.get(field) for record in current.values()]
        totals[field] = sum(values) if values and all(value is not None for value in values) else None
    event('resource_sample', elapsed_seconds=round(elapsed, 3), visible=bool(user.IsWindowVisible(window)),
          pet_visible=bool(pet and user.IsWindowVisible(pet)), windows_cpu_percent=usage,
          process_count=len(current), observed_tree_totals=totals, processes=current)
    return current, now, system

def idle_soak(root, hwnd, pet, seconds):
    hotkey_state(hwnd, False)
    began = time.perf_counter()
    before, measured, counters = perf.tree_sample(root), began, perf.system_cpu()
    while time.perf_counter() - began < seconds:
        time.sleep(min(60, max(0, seconds - (time.perf_counter() - began))))
        current_main = smoke.find(pid=root)
        assert current_main == hwnd, f'Idle main HWND changed: expected {hwnd}, observed {current_main}'
        assert not user.IsWindowVisible(hwnd), 'Idle main window became visible'
        current_pet = smoke.find('NaiwaDesktop.Source.v1')
        if current_pet != pet:
            owner = smoke.w.DWORD()
            if current_pet:
                user.GetWindowThreadProcessId(current_pet, smoke.ctypes.byref(owner))
            raise AssertionError(f'Idle pet HWND changed: expected {pet}, observed {current_pet}, PID {owner.value}')
        before, measured, counters = stats(root, hwnd, pet, before, measured, counters)
    hotkey_state(hwnd, True)
    pet_start(hwnd, expected=pet)
    smoke.invoke_named('当前对话', hwnd)
    event('soak_complete', scenario='idle', elapsed_seconds=round(time.perf_counter()-began, 3))


def compact_checks(hwnd):
    if not M3:
        open_settings(hwnd)
    label = '紧凑模式' if M3 else '紧凑窗口'
    def click():
        if M3:
            point = smoke.wait_for(lambda: smoke.point(label, hwnd), label)
            smoke.click_owned_control(hwnd, point)
        else:
            smoke.click_named(label, hwnd)

    click()
    compact = user.GetDpiForWindow(hwnd) * 500 / 96
    smoke.wait_for(lambda: smoke.rect(hwnd)[2]-smoke.rect(hwnd)[0] <= compact,
                   'Compact window is too wide')
    click()
    smoke.wait_for(lambda: smoke.rect(hwnd)[2]-smoke.rect(hwnd)[0] > compact,
                   'Window did not leave compact mode')


def window_combinations(hwnd, pid, seed):
    def toggle_hotkey():
        hotkey_state(hwnd, False)
        hotkey_state(hwnd, True)

    operations = [
        ('shortcut', toggle_hotkey),
        ('maximize_restore', lambda: smoke.maximize_restore_checks(hwnd, atomic=M3)),
        ('minimize_restore', lambda: smoke.minimize_restore_checks(hwnd, pid, atomic=M3)),
        ('compact', lambda: compact_checks(hwnd)),
    ]
    rng = random.Random(seed)
    for combination in range(1, 4):
        rng.shuffle(operations)
        for name, action in operations:
            event('window_combination_step', combination=combination, operation=name, seed=seed,
                  bounds=smoke.rect(hwnd))
            action()
            assert smoke.find(pid=pid) == hwnd and user.IsWindowVisible(hwnd) and not user.IsIconic(hwnd)
        event('window_combination_pass', combination=combination, bounds=smoke.rect(hwnd))


def wheel_in_window(hwnd, point, *, delta=1200):
    assert user.SetCursorPos(*point), 'Could not move to the chat viewport'
    cursor = smoke.w.POINT()
    assert user.GetCursorPos(smoke.ctypes.byref(cursor)) and (cursor.x, cursor.y) == point
    assert smoke.root_hit((cursor.x, cursor.y)) == hwnd, 'Chat scroll target is covered'
    user.mouse_event(0x0800, 0, 0, delta, 0)


def scroll_chat(hwnd):
    for _ in range(4):
        if not smoke.point('对话', hwnd):
            break
        send(hwnd)
    assert not smoke.point('对话', hwnd), 'Fixture replies did not overflow the chat viewport'
    point = smoke.wait_for(lambda: smoke.point('分片通过 Rust 送达。', hwnd),
                           'Latest synthetic reply is not visible for scrolling')
    wheel_in_window(hwnd, point)
    smoke.wait_for(lambda: smoke.point('对话', hwnd), 'Chat heading did not return after scrolling')


def interact(hwnd, pet, rng, iteration):
    event('interaction_step', iteration=iteration, step='wake')
    hotkey_state(hwnd, False)
    hotkey_state(hwnd, True)
    open_settings(hwnd)
    theme = rng.choice(('浅色','深色','跟随系统'))
    event('interaction_step', iteration=iteration, step='theme', theme=theme)
    select_theme(hwnd, theme)
    event('interaction_step', iteration=iteration, step='pet_visibility')
    pet_start(hwnd, expected=pet)
    for expected in (False, True):
        smoke.invoke_named('切换显隐', hwnd)
        smoke.wait_for(lambda: bool(user.IsWindowVisible(pet)) == expected, 'Unexpected pet visibility')
    smoke.invoke_named('测试气泡', hwnd)
    smoke.wait_for(lambda: smoke.pet_bubble_window(pet), 'Owned synthetic pet bubble is not visible')
    event('interaction_step', iteration=iteration, step='new_chat')
    new_chat(hwnd)
    event('interaction_step', iteration=iteration, step='stream')
    send(hwnd, stop=iteration % 2 == 0)
    event('interaction_step', iteration=iteration, step='drag')
    left, top, _, _ = smoke.rect(hwnd)
    smoke.drag_title(hwnd, rng.choice((-16, 16)), rng.choice((-16, 16)))
    smoke.wait_for(lambda: smoke.rect(hwnd)[:2] != (left, top), 'Title drag failed during soak')
    left, top, right, bottom = smoke.rect(hwnd)
    direction = -16 if right-left > 1900 else 16
    smoke.drag(right-4, (top+bottom)//2, direction, 0)
    smoke.wait_for(lambda: (smoke.rect(hwnd)[2] - right) * direction > 0, 'East edge did not resize during soak')
    if iteration % 5 == 0:
        event('interaction_step', iteration=iteration, step='scroll_chat')
        scroll_chat(hwnd)
        event('interaction_step', iteration=iteration, step='tray_restore')
        smoke.minimize_restore_checks(hwnd, smoke.hwnd_pid(hwnd))
        event('interaction_step', iteration=iteration, step='pet_reconnect')
        pet_start(hwnd, expected=pet)
        smoke.invoke_named('停止桌宠', hwnd)
        smoke.wait_for(lambda: not smoke.find('NaiwaDesktop.Source.v1'), 'Stopped pet window remained')
        pet, delay = pet_start(hwnd)
        smoke.invoke_named('当前对话', hwnd)
        event('pet_reconnected', iteration=iteration, trusted_upper_s=delay)
    return pet


def exit_after_interaction(hwnd, pet, before_selection):
    pid = smoke.hwnd_pid(hwnd)
    try:
        smoke.tray_exit(pid, before_selection=before_selection)
    except smoke.OwnedPetCoversTray:
        # Keep the owned sidecar running. A normal UI hide can clear the shell
        # target when its window is physically covered by this run's pet.
        event('tray_pet_occlusion', window=smoke.window_snapshot(hwnd))
        pet_start(hwnd, expected=pet)
        smoke.invoke_named('切换显隐', hwnd)
        smoke.wait_for(lambda: not user.IsWindowVisible(pet), 'Owned pet did not clear the tray target')
        assert smoke.find('NaiwaDesktop.Source.v1') == pet, 'Owned pet exited before tray quit'
        event('tray_pet_hidden_for_quit')
        smoke.tray_exit(pid, before_selection=before_selection)

def run(exe, output, args, sample):
    slot = f'fresh-{min(sample, args.fresh_runs)}' if args.fresh_runs else 'reused'
    profile = output / 'profiles' / slot
    reused = (profile / 'webview').is_dir()
    started = time.perf_counter()
    env = smoke.profile_env(profile)
    if args.diagnostic_hold:
        env['NAIWA_M1_HOLD_TEST_STREAM'] = '1'
    process = subprocess.Popen([exe], env=env, cwd=exe.parent)
    hwnd = None
    try:
        with perf.ProcessTrace(process.pid) as trace:
            try:
                hwnd = smoke.wait_for(lambda: smoke.find(pid=process.pid), 'Native app failed to open')
                smoke.wait_for(lambda: user.IsWindowVisible(hwnd), 'Native app failed to become visible')
                visible = time.perf_counter()
                smoke.wait_for(lambda: smoke.point('输入你的问题', hwnd), 'WebView2 editor missing')
                ready = time.perf_counter()
                pet, pet_trusted, stream = None, None, {}
                if args.group == 'C':
                    pet, pet_trusted = pet_start(hwnd)
                    smoke.invoke_named('当前对话', hwnd)
                if args.group in ('B', 'C') and args.exit != 'during-stream':
                    stream = send(hwnd)
                event('startup', sample=sample, group=args.group,
                      profile='reused' if reused else 'fresh',
                      dpi=user.GetDpiForWindow(hwnd), first_visible_s=round(visible-started, 3),
                      interactive_upper_s=round(ready-started, 3), pet_trusted_upper_s=pet_trusted,
                      workload_ready_upper_s=round(time.perf_counter()-started, 3), **stream)
                if args.sample_seconds:
                    for visible in (True, False):
                        if bool(user.IsWindowVisible(hwnd)) != visible:
                            hotkey_state(hwnd, visible)
                        before = perf.tree_sample(process.pid)
                        measured, counters = time.perf_counter(), perf.system_cpu()
                        time.sleep(args.sample_seconds)
                        stats(process.pid, hwnd, pet, before, measured, counters)
                    hotkey_state(hwnd, True)
                if args.window_rounds:
                    rng = random.Random(args.seed)
                    for iteration in range(1, args.window_rounds+1):
                        event('window_round_start', iteration=iteration, dpi=user.GetDpiForWindow(hwnd),
                              bounds=smoke.rect(hwnd), seed=args.seed, window=smoke.window_snapshot(hwnd))
                        hotkey_state(hwnd, False)
                        hotkey_state(hwnd, True)
                        open_settings(hwnd)
                        if M3:
                            navigate(hwnd, '通用', lambda: smoke.point('唤出时不抢焦点', hwnd),
                                     'Native window settings category did not open')
                        smoke.activation_checks(hwnd)
                        direction = 1 if iteration % 2 else -1
                        smoke.geometry_checks(hwnd, restore_from_tray=process.pid,
                                              drag_offset=(18*direction, 20*direction), atomic=M3)
                        compact_checks(hwnd)
                        theme = rng.choice(('浅色','深色','跟随系统'))
                        if M3:
                            select_theme(hwnd, theme)
                        else:
                            smoke.click_named(theme, hwnd)
                        event('window_round_pass', iteration=iteration, bounds=smoke.rect(hwnd),
                              window=smoke.window_snapshot(hwnd))
                    window_combinations(hwnd, process.pid, args.seed)
                if args.focus_preview:
                    open_settings(hwnd)
                    navigate(hwnd, '通用', lambda: smoke.point('唤出时不抢焦点', hwnd),
                             'Native window settings category did not open')
                    smoke.activation_checks(hwnd, evidence=output)
                    assert (output / 'native-passive.png').is_file(), 'Owned passive window capture missing'
                    event('window_focus_preview', dpi=user.GetDpiForWindow(hwnd), window=smoke.window_snapshot(hwnd))
                if args.navigation_check:
                    navigation_check(hwnd)
                if args.idle_minutes:
                    idle_soak(process.pid, hwnd, pet, args.idle_minutes*60)
                if args.interactive_minutes:
                    began = time.perf_counter()
                    rng = random.Random(args.seed)
                    iteration = 0
                    before, measured, counters = perf.tree_sample(process.pid), began, perf.system_cpu()
                    while time.perf_counter()-began < args.interactive_minutes*60:
                        iteration += 1
                        pet = interact(hwnd, pet, rng, iteration)
                        event('interaction', iteration=iteration, seed=args.seed)
                        before, measured, counters = stats(process.pid, hwnd, pet, before, measured, counters)
                    event('soak_complete', scenario='interaction', iterations=iteration,
                          elapsed_seconds=round(time.perf_counter()-began,3))
                if args.exit == 'crash-host':
                    trace.mark_exit()
                    process.terminate()
                    code = process.wait(timeout=15)
                    assert code != 0, 'Termination did not record a fault'
                    event('exit_mode', sample=sample, mode='crash-host', exit_code=code)
                elif args.exit == 'during-stream':
                    # Resolve Explorer's slow accessibility lookups before starting
                    # the short fixture. The tray still validates all actual hit targets.
                    controls = smoke.tray_controls()

                    def worker_active():
                        return any(name == 'm1-python.exe' and perf.read_proc(pid)
                                   for pid, name in perf.process_tree(process.pid).items())

                    smoke.click_named('输入你的问题', hwnd)
                    smoke.unicode_input('M1.2 合成退出检查', hwnd)
                    smoke.keys(0x0D, foreground=hwnd)
                    smoke.wait_for(worker_active, 'Python worker did not start before tray exit')
                    if args.diagnostic_hold:
                        smoke.wait_for(lambda: smoke.point('合成进程退出验证', hwnd),
                                       'The diagnostic fragment did not reach WebView2')
                        event('diagnostic_chunk_visible', sample=sample)

                    def mark_stream_exit():
                        assert worker_active(), 'Python worker finished before the actual tray click'
                        trace.mark_exit()

                    smoke.tray_exit(process.pid, before_selection=mark_stream_exit, controls=controls)
                    assert process.wait(timeout=15) == 0, 'Exit during stream returned nonzero'
                    event('exit_mode', sample=sample, mode='during-stream', exit_code=0)
                else:
                    if args.interactive_minutes:
                        exit_after_interaction(hwnd, pet, trace.mark_exit)
                    else:
                        smoke.tray_exit(process.pid, before_selection=trace.mark_exit)
                    assert process.wait(timeout=15) == 0, 'Application normal tray exit returned nonzero'
                evidence = trace.finish()
                event('lifecycle', sample=sample, group=args.group, **evidence)
                assert not evidence['sampling_errors']
                assert all(item['state']=='exited' for item in evidence['observed']), 'Observed descendant remained'
                expected = {'tauri', 'webview2'} | ({'python'} if args.group in ('B','C') else set())
                if args.group == 'C':
                    expected.add('pet')
                assert {item['component'] for item in evidence['observed']} >= expected, 'Missing process identity'
            except (AssertionError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                event('failed', sample=sample, group=args.group, error_type=type(error).__name__,
                      reason=failure_reason(error), window=smoke.window_snapshot(hwnd) if hwnd else None)
                try:
                    if hwnd:
                        try:
                            saved = smoke.screenshot(hwnd, output / f'failed-{sample:02}.png')
                            event('failure_capture', sample=sample, group=args.group, saved=saved)
                        except (OSError, RuntimeError) as capture_error:
                            event('failure_capture_error', sample=sample, group=args.group,
                                  error_type=type(capture_error).__name__)
                    if process.poll() is None:
                        trace.mark_exit()
                        process.terminate()
                        process.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired) as cleanup_error:
                    event('failure_cleanup_error', sample=sample, group=args.group,
                          reason=failure_reason(cleanup_error))
                finally:
                    event('failure_lifecycle', sample=sample, group=args.group, **trace.finish())
                raise
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)

@smoke.exclusive_native_desktop()
def main():
    global M3
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--group', choices=('A','B','C'), required=True)
    parser.add_argument('--runs', type=int, default=1)
    parser.add_argument('--window-rounds', type=int, default=0)
    parser.add_argument('--fresh-runs', type=int, default=0)
    parser.add_argument('--sample-seconds', type=int, default=0)
    parser.add_argument('--idle-minutes', type=int, default=0)
    parser.add_argument('--interactive-minutes', type=int, default=0)
    parser.add_argument('--seed', type=int, default=20261202)
    parser.add_argument('--exit', choices=('tray','crash-host','during-stream'), default='tray')
    parser.add_argument('--diagnostic-hold', action='store_true')
    parser.add_argument('--navigation-check', action='store_true')
    parser.add_argument('--focus-preview', action='store_true')
    parser.add_argument('--m3', action='store_true')
    args = parser.parse_args()
    M3 = args.m3
    if args.diagnostic_hold and args.exit != 'during-stream':
        parser.error('The independent hold fixture is only for active stream exit')
    if args.runs < 1 or min(args.window_rounds, args.sample_seconds, args.idle_minutes, args.interactive_minutes) < 0 or not 0 <= args.fresh_runs <= args.runs:
        parser.error('Invalid run count')
    if args.exit == 'during-stream' and args.group == 'A':
        parser.error('Stream exit requires a Python group')
    if (args.idle_minutes or args.interactive_minutes) and args.group != 'C':
        parser.error('Soak requires both sidecars in group C')
    user.SetProcessDpiAwarenessContext(smoke.ctypes.c_void_p(-4))
    assert not smoke.find() and not smoke.find('NaiwaDesktop.Source.v1'), 'A product session already exists'
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    cursor = smoke.w.POINT()
    user.GetCursorPos(smoke.ctypes.byref(cursor))
    failed = 0
    try:
        for sample in range(1, args.runs+1):
            assert not smoke.find() and not smoke.find('NaiwaDesktop.Source.v1'), 'A prior session is still visible to the harness'
            try:
                run(args.bundle.resolve() / 'naiwa-modern.exe', output, args, sample)
            except (AssertionError, OSError, RuntimeError, subprocess.TimeoutExpired):
                failed += 1
    finally:
        user.SetCursorPos(cursor.x, cursor.y)
    event('run_summary', requested=args.runs, failed=failed, passed=args.runs-failed)
    return int(failed != 0)

if __name__ == '__main__':
    raise SystemExit(main())
