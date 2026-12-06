"""Run native WebView2 AI workflows against a synthetic HTTP server in an isolated profile."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
import ctypes
import importlib.util
from pathlib import Path
import random
import subprocess
import sys
import time

spec = importlib.util.spec_from_file_location('stability', Path(__file__).with_name('native-stability.py'))
stability = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stability)
perf, smoke, event = stability.perf, stability.smoke, stability.event
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'app/tests'))
from ai_http_fixture import synthetic_http

SUCCESS = '正式 Provider 已接收网络回复。'
CREDENTIAL = '请先在设置中保存 DeepSeek API Key。'
FAILURES = {
    'auth': (401, 'DeepSeek 拒绝了 API Key，请检查设置。'),
    'limit': (429, '请求太频繁，请稍后重试。'),
    'server': (503, 'DeepSeek 服务暂时不可用，请稍后重试。'),
    'sse': ('malformed', 'DeepSeek 的流式回复无效或中断。'),
    'timeout': ('first_wait', '等待 DeepSeek 回复超时，请重试。'),
}


def scenario(payload):
    question = payload['messages'][-1]['content']
    label = question.split()[0]
    if label == 'preview':
        return 'native_preview'
    if label in ('stop', 'crash'):
        return 'between_chunks'
    return FAILURES.get(label, ('native', None))[0]


def present(hwnd, name):
    return smoke.point(name, hwnd, exists=True)


def wait_text(hwnd, name):
    smoke.wait_for(lambda: present(hwnd, name), f'Native AI control or text unavailable: {name}')


def click_owned(hwnd, label):
    def owned_point():
        point = smoke.point(label, hwnd, scroll=True, clickable=stability.M3)
        return point if point and smoke.root_hit(point) == hwnd else None

    coordinates = smoke.wait_for(owned_point, f'Could not positively locate {label} in the app window')
    if stability.M3:
        smoke.click_owned_control(hwnd, coordinates)
    else:
        smoke.click(*coordinates)


def new_chat(hwnd, previous=None, *, semantic=False):
    def cleared():
        return (stability.chat_active(hwnd) and not present(hwnd, SUCCESS)
                and (previous is None or not (present(hwnd, previous) or present(hwnd, '你'))))

    if semantic:
        smoke.invoke_named('新建对话', hwnd)
        smoke.wait_for(cleared, 'Previous answer was not cleared by the accessibility operation')
    else:
        stability.navigate(hwnd, '新建对话', cleared, 'Previous answer was not cleared', invoke_even_if_arrived=True)


def enter_question(hwnd, text, stop, *, pointer=None):
    if pointer is None:
        pointer = stability.M3
    editor = '输入你的问题'
    def focused():
        return smoke.user.GetForegroundWindow() == hwnd and smoke.point(editor, hwnd, focused=True)

    if not focused():
        coordinates = smoke.wait_for(lambda: smoke.point(editor, hwnd), 'Owned AI editor is not visible')
        hit = smoke.root_hit(coordinates)
        event('ai_focus', visible_hit_owned=hit == hwnd, window=smoke.window_snapshot(hwnd))
        if hit == hwnd:
            if stability.M3:
                smoke.click_owned_control(hwnd, coordinates)
            else:
                smoke.click(*coordinates)
        if smoke.user.GetForegroundWindow() != hwnd:
            smoke.user.SetForegroundWindow(hwnd)
        if smoke.user.GetForegroundWindow() == hwnd and not focused():
            smoke.point(editor, hwnd, focus_target=True)
    try:
        smoke.wait_for(focused, 'AI input did not acquire focus')
    except AssertionError:
        event('ai_focus', visible_hit_owned=False, window=smoke.window_snapshot(hwnd))
        raise
    try:
        smoke.unicode_input(text, hwnd)
    except AssertionError:
        event('ai_focus', visible_hit_owned=False, window=smoke.window_snapshot(hwnd))
        raise
    smoke.wait_for(lambda: smoke.point(editor, hwnd, value=text), 'Editor did not accept the full synthetic question')
    point = smoke.point('发送', hwnd) if stop else None
    start = time.perf_counter()
    if pointer:
        click_owned(hwnd, '发送')
    else:
        smoke.keys(0x0D, foreground=hwnd)
    return start, point


def submit_accessibly(hwnd, question):
    editor = '输入你的问题'
    smoke.wait_for(lambda: smoke.point(editor, hwnd, set_value=question),
                   'The owned WebView2 editor did not accept an accessibility value')
    started = time.perf_counter()
    smoke.invoke_named('发送', hwnd)
    return started


def crash_and_recover(hwnd, owner, calls, output):
    new_chat(hwnd, 'answer 深色合成数据')
    count = len(calls)
    enter_question(hwnd, 'crash 合成子进程退出', False)
    smoke.wait_for(lambda: len(calls) == count + 1, 'Crash test did not reach the synthetic HTTP service')
    children = [(pid, perf.read_proc(pid)) for pid, parent, name, _ in perf.tree_entries(owner)
                if parent == owner and name == 'naiwa-ai.exe']
    assert len(children) == 1 and children[0][1], 'Could not bind the single owned worker'
    pid, identity = children[0]
    kernel = perf.kernel
    kernel.TerminateProcess.argtypes = (smoke.w.HANDLE, smoke.w.UINT)
    handle = kernel.OpenProcess(0x101001, False, pid)
    assert handle, 'Could not open the test-owned process'
    try:
        times = [smoke.w.FILETIME() for _ in range(4)]
        assert kernel.GetProcessTimes(handle, *(ctypes.byref(value) for value in times))
        assert perf.filetime(times[0]) == identity['created'], 'Owned worker PID was reused'
        assert kernel.TerminateProcess(handle, 42), 'Could not inject the owned worker exit'
    finally:
        kernel.CloseHandle(handle)
    wait_text(hwnd, 'AI 服务意外退出。下次发送会重新启动服务。')
    assert smoke.screenshot(hwnd, output / 'ai-recover.png'), 'Could not capture recovery message'
    enter_question(hwnd, 'answer 服务恢复后首问', False)
    wait_text(hwnd, SUCCESS)
    assert len(calls) == count + 2 and len(calls[-1]['messages']) == 2
    event('ai_result', case='recovery', calls=len(calls), worker_pid=pid,
          worker_creation_filetime=identity['created'])


def run(args):
    stability.M3 = args.m3
    smoke.user.SetProcessDpiAwarenessContext(smoke.ctypes.c_void_p(-4))
    rng = random.Random(20412)
    args.output.mkdir(parents=True, exist_ok=True)
    profile = args.output / 'profile'
    env = smoke.profile_env(profile)
    workspace = None
    if args.workspace or args.picker_probe or args.recover_every_round or args.navigation_rounds:
        spec = importlib.util.spec_from_file_location('native_workspace', Path(__file__).with_name('native-workspace.py'))
        workspace = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(workspace)
        if args.workspace or args.recover_every_round or args.navigation_rounds:
            env['NAIWA_M4_FIXTURE'] = '1'
    endpoint = nullcontext((None, [], None)) if args.production else synthetic_http(scenario, isolate_profile=False)
    with smoke.exclusive_native_desktop(), endpoint as (origin, calls, _):
        if origin:
            env['NAIWA_M2_FIXTURE_ORIGIN'] = origin
        if args.dom_soak:
            assert origin and not args.production
            env['NAIWA_M3_SOAK_FIXTURE'] = '1'
        prepared_key = None
        if (args.workspace and args.minutes) or args.navigation_rounds:
            prepared_key = workspace.seed_provider(args.bundle, env, profile)
            event('m41_seeded', configured=True)
        born = time.perf_counter()
        app = subprocess.Popen([str(args.bundle / 'naiwa-modern.exe')], env=env,
                               cwd=args.bundle, creationflags=subprocess.CREATE_NO_WINDOW)
        hwnd = None
        try:
            with perf.ProcessTrace(app.pid) as trace:
                hwnd = smoke.wait_for(lambda: smoke.find(pid=app.pid), 'WebView2 HWND did not appear')
                label = 'AI 服务就绪 · 待配置 API Key' if args.production or ((args.workspace or args.recover_every_round) and prepared_key is None) else 'AI 服务就绪'
                wait_text(hwnd, label)
                event('ai_ready', elapsed_seconds=round(time.perf_counter() - born, 3),
                      dpi=smoke.user.GetDpiForWindow(hwnd))
                if args.picker_probe:
                    workspace.picker_probe(sys.modules[__name__], args, hwnd, app.pid)
                elif args.production:
                    if args.m3:
                        enter_question(hwnd, '合成验收，无凭据', False, pointer=True)
                    else:
                        submit_accessibly(hwnd, '合成验收，无凭据')
                    wait_text(hwnd, CREDENTIAL)
                    assert smoke.screenshot(hwnd, args.output / 'ai-production.png')
                    event('ai_production_boundary', credential_missing=True)
                elif args.navigation_rounds:
                    spec = importlib.util.spec_from_file_location(
                        'native_navigation_audit', Path(__file__).with_name('native-navigation-audit.py'))
                    audit = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(audit)
                    audit.run(sys.modules[__name__], workspace, args, hwnd, app.pid, calls, profile)
                elif args.workspace:
                    _, workspace_key, archive_title = workspace.run_workspace(
                        sys.modules[__name__], args, hwnd, app.pid, calls, prepared_key)
                elif args.dom_soak:
                    dom_sustained(hwnd, app.pid, calls)
                elif args.minutes:
                    sustained(args, hwnd, app.pid, calls, rng)
                elif args.visual:
                    visual(args, hwnd, app.pid, calls)
                elif args.tray_recovery_rounds:
                    if args.recover_every_round:
                        workspace.configure_provider(sys.modules[__name__], hwnd)
                    tray_recovery(args, hwnd, app.pid, calls)
                else:
                    primary(args, hwnd, app.pid, calls)
                if not args.production:
                    assert smoke.find('NaiwaDesktop.Source.v1'), 'Desktop pet unexpectedly stopped before exit'
                elif args.pet:
                    stability.pet_start(hwnd)
                    event('ai_pet', connected=True)
                    smoke.invoke_named('切换显隐', hwnd)
                try:
                    smoke.tray_exit(app.pid, before_selection=trace.mark_exit, controls=smoke.tray_controls())
                except smoke.OwnedPetCoversTray:
                    raise AssertionError('Owned desktop pet covered the verified tray target')
                try:
                    code = app.wait(12)
                finally:
                    evidence = trace.finish()
                    pending = [record['component'] for record in evidence['observed'] if record['state'] != 'exited']
                    if app.poll() is None:
                        event('ai_exit_timeout', **evidence, pending_components=pending)
                assert code == 0, 'Native host did not exit normally'
                remaining = [
                    record for record in evidence['observed'] if record['state'] != 'exited'
                ]
                event('ai_exit', **evidence, clean=not trace.errors and not remaining)
                assert not trace.errors, 'Process instrumentation failed'
                assert not remaining, 'An owned process remained active'
        except Exception:
            if hwnd and not args.picker_probe and smoke.user.GetForegroundWindow() == hwnd:
                smoke.screenshot(hwnd, args.output / 'ai-failure.png')
            raise
        finally:
            if app.poll() is None:
                app.terminate()
                app.wait(8)
        if args.workspace:
            workspace.inspect_after_exit(profile, workspace_key, archive_title, check_avatar=not args.minutes)
            workspace.restart(sys.modules[__name__], args, env, profile, calls, archive_title)


def primary(args, hwnd, pid, calls):
    if args.m3:
        assert smoke.screenshot(hwnd, args.output / 'm3-welcome.png', outer_frame=True)
    stability.open_settings(hwnd)
    stability.select_theme(hwnd, '浅色')
    if args.m3:
        assert smoke.screenshot(hwnd, args.output / 'm3-settings.png', outer_frame=True)
    stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Chat did not open for light theme')
    first, _ = enter_question(hwnd, 'answer 初次合成问题 🐸', False, pointer=False)
    wait_text(hwnd, SUCCESS)
    assert len(calls) == 1 and calls[0]['stream'] and calls[0]['messages'][-1]['content'].endswith('🐸')
    event('ai_result', case='complete', calls=len(calls), upper_seconds=round(time.perf_counter() - first, 3))
    assert smoke.screenshot(hwnd, args.output / 'ai-stream-light.png')
    enter_question(hwnd, 'answer 追问记住内容', False)
    smoke.wait_for(lambda: len(calls) == 2, 'Second Provider HTTP request was not received')
    assert [item['role'] for item in calls[1]['messages']] == ['system', 'user', 'assistant', 'user']
    assert calls[1]['messages'][1]['content'] == calls[0]['messages'][-1]['content']
    smoke.wait_for(lambda: not present(hwnd, '停止生成'), 'Follow-up still active')
    event('ai_result', case='context', calls=len(calls))
    assert smoke.screenshot(hwnd, args.output / 'ai-context.png')

    new_chat(hwnd, 'answer 追问记住内容')
    if args.m3:
        started, point = enter_question(hwnd, 'stop 合成取消', True, pointer=True)
    else:
        started, point = enter_question(hwnd, 'stop 合成取消', True)
    smoke.wait_for(lambda: len(calls) == 3, 'Cancelled request never reached the HTTP server')
    hit = smoke.root_hit(point) if point else None
    if hit != hwnd:
        raise AssertionError('Stop position did not belong to the target HWND')
    if args.m3:
        smoke.click_owned_control(hwnd, point)
    else:
        smoke.click(*point)
    smoke.wait_for(lambda: not present(hwnd, '停止生成'), 'Cancelled request did not restore the composer')
    event('ai_result', case='cancel', upper_seconds=round(time.perf_counter() - started, 3))
    assert not present(hwnd, SUCCESS)
    assert not present(hwnd, FAILURES['timeout'][1]), 'Stop only ended after the Provider read timeout'
    assert smoke.screenshot(hwnd, args.output / 'ai-stop.png')
    enter_question(hwnd, 'auth 合成错误', False)
    wait_text(hwnd, FAILURES['auth'][1])
    assert len(calls[-1]['messages']) == 2
    assert smoke.screenshot(hwnd, args.output / 'ai-error.png')
    event('ai_result', case='http_error', calls=len(calls))

    pet, handshake = stability.pet_start(hwnd)
    event('ai_pet', connected=True, elapsed_seconds=handshake)
    assert smoke.screenshot(hwnd, args.output / 'ai-pet-connected.png')
    smoke.invoke_named('切换显隐', hwnd)
    wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')
    stability.select_theme(hwnd, '深色')
    stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Chat did not reopen')
    new_chat(hwnd, 'auth 合成错误')
    enter_question(hwnd, 'answer 深色合成数据', False)
    wait_text(hwnd, SUCCESS)
    assert smoke.screenshot(hwnd, args.output / 'ai-stream-dark.png')

    crash_and_recover(hwnd, pid, calls, args.output)
    new_chat(hwnd, 'answer 服务恢复后首问')
    enter_question(hwnd, 'preview 合成流式动效', False)
    smoke.sample_motion(hwnd, args.output, 'ai-stream-motion', 2.3)
    wait_text(hwnd, SUCCESS)
    if args.m3:
        assert smoke.screenshot(hwnd, args.output / 'm3-code.png', outer_frame=True)
        preview_shell(args, hwnd, pid)


def visual(args, hwnd, pid, calls):
    assert smoke.screenshot(hwnd, args.output / 'm3-welcome.png', outer_frame=True)
    preview_shell(args, hwnd, pid)
    stability.pet_start(hwnd)
    event('ai_pet', connected=True)
    assert smoke.screenshot(hwnd, args.output / 'ai-pet-connected.png', outer_frame=True)
    click_owned(hwnd, '切换显隐')
    wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')
    stability.select_theme(hwnd, '深色')
    assert smoke.screenshot(hwnd, args.output / 'm3-settings.png', outer_frame=True)
    stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Chat did not open for visual capture')
    enter_question(hwnd, 'preview 合成富文本', False)
    smoke.sample_motion(hwnd, args.output, 'ai-stream-motion', 2.3)
    wait_text(hwnd, SUCCESS)
    assert len(calls) == 1 and calls[0]['stream']
    assert smoke.screenshot(hwnd, args.output / 'm3-code.png', outer_frame=True)
    event('ai_result', case='complete', calls=len(calls))


def tray_recovery(args, hwnd, pid, calls):
    pet, handshake = stability.pet_start(hwnd)
    event('ai_pet', connected=True, elapsed_seconds=handshake)
    click_owned(hwnd, '切换显隐')
    wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')
    assert not smoke.user.IsWindowVisible(pet), 'Trusted pet window did not hide'
    stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Chat did not reopen')
    if not args.recover_every_round:
        crash_and_recover(hwnd, pid, calls, args.output)

    if not args.recover_every_round:
        compact_drawer_checks(hwnd)

    for iteration in range(1, args.tray_recovery_rounds + 1):
        if args.recover_every_round:
            crash_and_recover(hwnd, pid, calls, args.output)
        assert smoke.find('NaiwaDesktop.Source.v1') == pet, 'Trusted pet window changed during the tray sequence'
        tooltip = smoke.minimize_restore_checks(hwnd, restore_from_tray=pid, atomic=True)
        smoke.wait_for(lambda: smoke.user.GetForegroundWindow() == hwnd, 'Tray restore did not acquire focus')
        event('tray_recovery_round', iteration=iteration, tooltip=tooltip, window=smoke.window_snapshot(hwnd),
              recovery_before_restore=args.recover_every_round)
        assert tooltip == 'brand', 'Native tray tooltip still uses the historical product label'
    wait_text(hwnd, SUCCESS)


def preview_shell(args, hwnd, pid):
    smoke.invoke_named('基础组件', hwnd)
    wait_text(hwnd, '按钮和表单')
    assert smoke.screenshot(hwnd, args.output / 'm3-gallery.png', outer_frame=True)
    click_owned(hwnd, '打开对话框')
    wait_text(hwnd, '组件确认')
    assert smoke.screenshot(hwnd, args.output / 'm3-modal.png', outer_frame=True)
    smoke.keys(0x1B, foreground=hwnd)
    smoke.wait_for(lambda: not present(hwnd, '组件确认'), 'Escape did not close the modal')
    stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Could not return to the conversation')
    click_owned(hwnd, '切换侧栏')
    smoke.wait_for(lambda: not smoke.point('新建对话', hwnd), 'Sidebar still visible')
    assert smoke.screenshot(hwnd, args.output / 'm3-rail.png', outer_frame=True)
    click_owned(hwnd, '切换侧栏')
    smoke.wait_for(lambda: smoke.point('新建对话', hwnd), 'Sidebar did not reopen')
    click_owned(hwnd, '最大化或还原')
    smoke.wait_for(lambda: smoke.user.IsZoomed(hwnd), 'App title bar did not maximize the HWND')
    assert smoke.screenshot(hwnd, args.output / 'm3-wide.png', outer_frame=True)
    click_owned(hwnd, '最大化或还原')
    smoke.wait_for(lambda: not smoke.user.IsZoomed(hwnd), 'App title bar did not restore the HWND')
    compact_drawer_checks(hwnd, args.output)
    smoke.minimize_restore_checks(hwnd, restore_from_tray=pid, atomic=True)
    before = smoke.rect(hwnd)
    smoke.drag_title(hwnd, 18, 20)
    smoke.wait_for(lambda: smoke.rect(hwnd)[:2] != before[:2], 'Visual title bar did not drag the native HWND')
    smoke.resize_checks(hwnd)
    stability.open_settings(hwnd)
    stability.navigate(hwnd, '通用', lambda: present(hwnd, '唤出时不抢焦点'), 'Window settings did not open')
    smoke.activation_checks(hwnd, evidence=args.output)
    event('m3_shell', screenshot_count=9, dpi=smoke.user.GetDpiForWindow(hwnd), geometry='all_edges_and_corners')


def compact_drawer_checks(hwnd, output=None):
    def logical_width():
        left, _, right, _ = smoke.rect(hwnd)
        return (right - left) * 96 / smoke.user.GetDpiForWindow(hwnd)

    click_owned(hwnd, '紧凑模式')
    smoke.wait_for(lambda: logical_width() <= 520, 'Compact app window did not resize')
    if output:
        smoke.wait_for(lambda: smoke.screenshot(hwnd, output / 'm3-compact.png'),
                       'Compact window pixels were not available from the owned client area')
    click_owned(hwnd, '切换侧栏')
    wait_text(hwnd, '会话导航')
    if output:
        smoke.wait_for(lambda: smoke.screenshot(hwnd, output / 'm3-drawer.png'),
                       'Compact navigation pixels were not available from the owned client area')
    smoke.keys(0x1B, foreground=hwnd)
    smoke.wait_for(lambda: not present(hwnd, '会话导航'), 'Escape did not close compact navigation')
    click_owned(hwnd, '紧凑模式')
    smoke.wait_for(lambda: logical_width() > 660, 'Normal app window was not restored')


def sustained(args, hwnd, pid, calls, rng):
    pet, handshake = stability.pet_start(hwnd)
    event('ai_pet', connected=True, elapsed_seconds=handshake)
    smoke.invoke_named('切换显隐', hwnd)
    wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')
    stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Chat did not reopen')

    began = time.perf_counter()
    next_sample = began + 60
    total = 0
    previous = None
    baseline = (perf.tree_sample(pid), began, perf.system_cpu())
    while time.perf_counter() - began < args.minutes * 60:
        # The soak traverses native semantic controls without moving the
        # mouse. Physical gestures and page changes have their own probe.
        new_chat(hwnd, previous, semantic=args.m3)
        label = rng.choice(('answer', 'answer', 'answer', *FAILURES))
        count = len(calls)
        text = f'{label} 合成持续交互 {total}'
        if args.m3:
            smoke.wait_for(lambda: smoke.point('输入你的问题', hwnd, exists=True)
                           and not smoke.point('设置分类', hwnd, exists=True), 'Chat page was not active immediately before input')
        started = submit_accessibly(hwnd, text)
        smoke.wait_for(lambda: len(calls) > count, 'Submitted question did not reach the synthetic HTTP service')
        wait_text(hwnd, SUCCESS if label == 'answer' else FAILURES[label][1])
        assert len(calls) == count + 1 and len(calls[-1]['messages']) == 2
        smoke.wait_for(lambda: not present(hwnd, '停止生成'), 'An AI request left the composer busy')
        total += 1
        previous = text
        now = time.perf_counter()
        event('ai_iteration', iteration=total, elapsed_seconds=round(now-began, 3),
              case=label, upper_seconds=round(now-started, 3))
        if now >= next_sample:
            baseline = stability.stats(pid, hwnd, pet, *baseline)
            next_sample += 60
    event('ai_soak', elapsed_seconds=round(time.perf_counter()-began, 3), iterations=total)


def dom_sustained(hwnd, pid, calls):
    assert not calls
    click_owned(hwnd, '启动 M3 合成交互')
    began = time.perf_counter()
    smoke.wait_for(lambda: present(hwnd, 'M3 桌宠已连接') or present(hwnd, 'M3 合成交互失败'),
                   'Native scripted run did not report pet readiness', timeout=65)
    assert not present(hwnd, 'M3 合成交互失败'), 'The renderer could not start the isolated pet'
    pet = smoke.find('NaiwaDesktop.Source.v1')
    assert pet and not smoke.user.IsWindowVisible(pet), 'Trusted owned pet did not enter the hidden state'
    event('ai_pet', connected=True, elapsed_seconds=round(time.perf_counter()-began, 3))
    next_sample = began + 60
    baseline = (perf.tree_sample(pid), began, perf.system_cpu())
    pattern = ('answer', 'auth', 'sse', 'limit', 'answer', 'server', 'timeout')
    counted = 0
    check_status_at = began + 30
    while time.perf_counter()-began < 1920:
        smoke.checkpoint()
        now = time.perf_counter()
        while counted < len(calls):
            entry = calls[counted]
            label = pattern[counted % len(pattern)]
            assert entry['stream'] and len(entry['messages']) == 2
            assert entry['messages'][-1]['content'] == f'{label} M3-合成持续验收-{counted}'
            counted += 1
            event('ai_iteration', iteration=counted, elapsed_seconds=round(now-began, 3), case=label)
        # Query accessibility only for periodic health and the actual terminal.
        # Per-request receipts come from the loopback server without UIA churn.
        if now >= check_status_at:
            if present(hwnd, 'M3 合成交互失败'):
                raise AssertionError('WebView2 reported a scripted composer assertion failure')
            if now-began >= 1800 and present(hwnd, 'M3 合成交互完成'):
                elapsed = round(time.perf_counter()-began, 3)
                assert counted >= 30
                event('m3_dom_verified', checked_calls=counted,
                      ambient_input_observed=bool(present(hwnd, 'M3 外部输入已隔离')))
                event('ai_soak', elapsed_seconds=elapsed, iterations=counted)
                return
            check_status_at = now + (5 if now-began >= 1800 else 30)
        if now >= next_sample:
            baseline = stability.stats(pid, hwnd, pet, *baseline)
            next_sample += 60
        time.sleep(2)
    raise AssertionError('WebView2 did not report a completed 30-minute scripted soak')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--production', action='store_true')
    parser.add_argument('--pet', action='store_true')
    parser.add_argument('--dom-soak', action='store_true')
    parser.add_argument('--visual', action='store_true')
    parser.add_argument('--m3', action='store_true')
    parser.add_argument('--minutes', type=int, default=0)
    parser.add_argument('--tray-recovery-rounds', type=int, default=0)
    parser.add_argument('--recover-every-round', action='store_true')
    parser.add_argument('--workspace', action='store_true')
    parser.add_argument('--picker-probe', action='store_true')
    parser.add_argument('--navigation-rounds', type=int, choices=(20,), default=0)
    run(parser.parse_args())


if __name__ == '__main__':
    main()
