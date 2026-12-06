"""Operate M4.1 against an isolated, real Windows desktop and loopback Provider."""
import ctypes
import base64
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import random
import secrets
import sqlite3
import subprocess
import time

from PIL import Image, ImageDraw


def fill_field(smoke, hwnd, label, text):
    def focus():
        if smoke.user.GetForegroundWindow() != hwnd:
            return False
        return smoke.point(label, hwnd, focused=True) or smoke.point(label, hwnd, focus_target=True)

    smoke.wait_for(focus, f'Cannot verify focus on owned field: {label}')
    smoke.keys(0x11, 0x41, foreground=hwnd)
    if text:
        smoke.unicode_input(text, hwnd)
    else:
        smoke.keys(0x08, foreground=hwnd)


def configure_provider(api, hwnd):
    api.click_owned(hwnd, '设置')
    api.wait_text(hwnd, '设置分类')
    api.click_owned(hwnd, '浅色')
    api.click_owned(hwnd, 'AI 模型')
    model = 'deepseek-v4-pro'
    smoke = api.smoke
    smoke.wait_for(lambda: smoke.user.GetForegroundWindow() == hwnd
                   and smoke.point('模型名称', hwnd, set_value=model),
                   'The owned settings field did not accept the synthetic model')
    smoke.wait_for(lambda: smoke.point('模型名称', hwnd, value=model),
                   'The settings field did not retain the requested model before save')
    api.click_owned(hwnd, '保存 AI 设置')
    api.wait_text(hwnd, 'AI 设置已保存。')
    smoke.wait_for(lambda: smoke.point('模型名称', hwnd, value=model),
                   'Saved settings did not return the requested model')
    key = secrets.token_hex(24)
    fill_field(api.smoke, hwnd, 'DeepSeek API Key', key)
    api.click_owned(hwnd, '保存 Key')
    api.wait_text(hwnd, 'API Key 已加密保存。')
    assert smoke.point('模型名称', hwnd, value=model), 'Credential update did not preserve the selected model'
    return key


def seed_provider(bundle, env, profile):
    assert Path(env['LOCALAPPDATA']).resolve() == (profile / 'Local').resolve()
    assert Path(env['APPDATA']).resolve() == (profile / 'Roaming').resolve()
    assert env.get('NAIWA_M4_FIXTURE') == '1' and env.get('NAIWA_M2_FIXTURE_ORIGIN', '').startswith('http://127.0.0.1:')
    spec = importlib.util.spec_from_file_location('production_worker_probe',
                                                  Path(__file__).with_name('m4-production-worker.py'))
    probe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    worker = bundle / 'sidecars' / 'python' / 'naiwa-ai.exe'
    key = secrets.token_hex(24)
    config = {'schema_version': 1, 'model': 'deepseek-v4-pro', 'mode': 'quiz',
              'timeout_seconds': 60, 'system_prompt': None}

    def command(kind, **fields):
        return probe.isolation_command(worker, env, kind, excluded_values=(key,), **fields)

    assert command('settings_get')['data']['credential'] == 'missing', 'Expected a new isolated profile'
    assert command('settings_update', settings=config)['data']['model'] == config['model']
    assert command('save_key', key=key)['kind'] == 'saved'
    settings = command('settings_get')['data']
    assert settings['credential'] == 'configured' and settings['model'] == config['model']
    return key


def run_workspace(api, args, hwnd, pid, calls, prepared_key):
    smoke, stability = api.smoke, api.stability

    def owned(label):
        api.click_owned(hwnd, label)

    def field(label, text):
        fill_field(smoke, hwnd, label, text)

    def capture(name):
        assert smoke.screenshot(hwnd, args.output / f'm41-{name}.png', outer_frame=True), f'Could not capture {name}'
        api.event('m41_step', scene=name)

    def submit_chat(text):
        editor = '输入你的问题'
        count = len(calls)

        def owned_page():
            return smoke.user.GetForegroundWindow() == hwnd

        def settings_selected():
            return owned_page() and not api.present(hwnd, editor) and api.present(hwnd, '设置分类')

        def reopen_current():
            api.event('m41_soak_navigation', window=smoke.window_snapshot(hwnd), settings_visible=True)
            smoke.invoke_named('当前对话', hwnd)
            smoke.wait_for(lambda: owned_page() and stability.chat_active(hwnd),
                           'The current session did not return to the foreground chat')

        if not owned_page():
            raise AssertionError('The workspace lost foreground before accessible input')
        reopened = bool(settings_selected())
        if reopened:
            reopen_current()
        try:
            api.submit_accessibly(hwnd, text)
        except AssertionError:
            if reopened or len(calls) != count or not settings_selected():
                raise
            reopen_current()
            api.submit_accessibly(hwnd, text)

    def answer(text, *, motion=False, accessible=False):
        count = len(calls)
        if accessible or prepared_key is not None:
            submit_chat(text)
        else:
            field('输入你的问题', text)
            smoke.wait_for(lambda: smoke.point('输入你的问题', hwnd, value=text),
                           'Owned editor did not retain the question')
            owned('发送')
        if motion:
            smoke.sample_motion(hwnd, args.output, 'm41-stream', 2.3)
        smoke.wait_for(lambda: len(calls) > count, 'The local fixture did not receive the question')
        api.wait_text(hwnd, api.SUCCESS)
        smoke.wait_for(lambda: not api.present(hwnd, '停止生成'), 'Answer did not finish')
        assert len(calls) == count + 1
        assert calls[-1]['model'] == 'deepseek-v4-pro', 'The request did not use the saved model'
        messages = calls[-1]['messages']
        assert messages[-1]['content'] == text, 'The Provider did not receive the exact question'
        return messages

    def new_chat():
        smoke.invoke_named('新建对话', hwnd)
        smoke.wait_for(lambda: stability.chat_active(hwnd) and api.present(hwnd, '会话操作 新对话')
                       and not api.present(hwnd, api.SUCCESS), 'New persisted session did not become active')

    def chat():
        if prepared_key is not None:
            if smoke.user.GetForegroundWindow() != hwnd:
                raise AssertionError('The app lost foreground during chat navigation')
            if not stability.chat_active(hwnd):
                smoke.invoke_named('当前对话', hwnd)
            smoke.wait_for(lambda: stability.chat_active(hwnd), 'Chat could not be reopened by accessibility')
        else:
            stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Chat could not be reopened')

    def select_file(label, title, path):
        if prepared_key is not None:
            chat()
            smoke.invoke_named(label, hwnd)
        else:
            owned(label)
        choose_file(smoke, hwnd, title, path)
        smoke.wait_for(lambda: smoke.find(title, pid=pid) is None, 'The file dialog did not close')

    fixture = args.output / 'fixtures'
    fixture.mkdir(exist_ok=True)
    document = fixture / '合成文档.txt'
    document.write_text('M41-ATTACHMENT-MARKER 合成文件正文', encoding='utf-8')
    digest = sha256(document.read_bytes()).hexdigest()
    rejected = fixture / '.env'
    rejected.write_text('SYNTHETIC_ATTACHMENT_REFUSAL=fixture', encoding='ascii')
    avatar = fixture / '合成头像.png'
    sample = Image.new('RGB', (160, 120), (224, 219, 210))
    ImageDraw.Draw(sample).ellipse((35, 14, 118, 96), fill=(75, 82, 69))
    sample.save(avatar)

    if prepared_key is None:
        key = configure_provider(api, hwnd)
        capture('provider-settings')
        archive_title = '合成归档会话'
        chat()
        answer('answer M41-VOLATILE-ONLY')
        owned('设置')
        api.wait_text(hwnd, '设置分类')

        owned('隐私与安全')
        api.wait_text(hwnd, '会话仅留在运行内存中。')
        owned('启用会话保存')
        owned('确认启用')
        api.wait_text(hwnd, '会话标题和消息保存在这台电脑。')
        capture('history-settings')
        chat()

        answer('preview 合成会话甲', motion=True)
        capture('chat-stream')
        new_chat()
        answer('answer 合成会话乙')
        field('搜索会话', '合成会话甲')
        api.wait_text(hwnd, 'preview 合成会话甲')
        smoke.wait_for(lambda: not api.present(hwnd, '会话操作 answer 合成会话乙'), 'Search did not filter the other conversation')
        capture('search')
        field('搜索会话', '')
        owned('preview 合成会话甲')
        api.wait_text(hwnd, '会话操作 preview 合成会话甲')
        owned('会话操作 preview 合成会话甲')
        owned('重命名会话')
        field('会话标题', '合成归档会话')
        smoke.wait_for(lambda: smoke.point('会话标题', hwnd, value='合成归档会话'), 'Rename input did not reflect the new title')
        capture('rename')
        owned('保存标题')
        api.wait_text(hwnd, '合成归档会话')

        owned('编辑消息')
        field('修改问题', 'answer 合成修订问题')
        smoke.wait_for(lambda: smoke.point('修改问题', hwnd, value='answer 合成修订问题'), 'Edit input did not reflect the revised question')
        capture('edit')
        previous = len(calls)
        owned('发送修改')
        smoke.wait_for(lambda: len(calls) == previous + 1, 'Edited question was not received')
        api.wait_text(hwnd, api.SUCCESS)
        assert not any('合成会话甲' in row['content'] for row in calls[-1]['messages'])
        assert calls[-1]['messages'][-1]['content'] == 'answer 合成修订问题'
        smoke.wait_for(lambda: not api.present(hwnd, '停止生成'), 'Edited request remained busy')
        owned('重新生成或重试')
        api.wait_text(hwnd, '重新生成回答')
        smoke.wait_for(lambda: smoke.point('确认', hwnd, clickable=True), 'Regeneration dialog did not settle')
        capture('regenerate')
        owned('确认')
        smoke.wait_for(lambda: len(calls) == previous + 2, 'Regenerated question was not received')
        api.wait_text(hwnd, api.SUCCESS)
        assert calls[-1]['messages'][-1]['content'] == 'answer 合成修订问题'
        smoke.wait_for(lambda: not api.present(hwnd, '停止生成'), 'Regenerated request remained busy')

        select_file('添加附件', '选择要分析的本地文件', document)
        api.wait_text(hwnd, '合成文档.txt')
        api.wait_text(hwnd, '已就绪')
        owned('合成文档.txt')
        api.wait_text(hwnd, '附件详情')
        capture('attachment-detail')
        owned('关闭')
        count = len(calls)
        owned('发送')
        api.wait_text(hwnd, '确认发送附件内容')
        capture('attachment-confirm')
        assert len(calls) == count
        owned('确认发送')
        smoke.wait_for(lambda: len(calls) == count + 1, 'Confirmed attachment never reached the Provider')
        api.wait_text(hwnd, api.SUCCESS)
        assert 'M41-ATTACHMENT-MARKER' in calls[-1]['messages'][-1]['content']
        assert sha256(document.read_bytes()).hexdigest() == digest
        smoke.wait_for(lambda: not api.present(hwnd, '停止生成'), 'Attachment request remained busy')
        followup = answer('answer 合成附件追问')
        assert not any('M41-ATTACHMENT-MARKER' in row['content'] for row in followup)

        select_file('添加附件', '选择要分析的本地文件', avatar)
        api.wait_text(hwnd, '仅发送图片文件信息')
        owned('合成头像.png')
        api.wait_text(hwnd, '附件详情')
        capture('attachment-image')
        owned('关闭')
        owned('移除 合成头像.png')
        select_file('添加附件', '选择要分析的本地文件', rejected)
        api.wait_text(hwnd, '敏感文件已拒绝')
        capture('attachment-rejected')
        owned('移除 .env')
        api.event('m41_workspace', context=True, provider_attachment=True, original_unchanged=True)

        owned('设置')
        owned('个性化')
        select_file('选择图片', '选择用户头像', avatar)
        api.wait_text(hwnd, '裁剪头像')
        capture('avatar-crop')
        owned('保存头像')
        api.wait_text(hwnd, '头像已保存。')
        owned('外观')
        owned('深色')
        smoke.wait_for(lambda: smoke.point('深色', hwnd, selected=True), 'Dark theme selection was not committed')
        capture('dark-settings')
        pet, handshake = stability.pet_start(hwnd)
        api.event('ai_pet', connected=True, elapsed_seconds=handshake)
        smoke.invoke_named('切换显隐', hwnd)
        api.wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')
        capture('pet-status')
        chat()
        api.wait_text(hwnd, '合成归档会话')
        capture('dark-chat')
        owned('紧凑模式')
        dpi = smoke.user.GetDpiForWindow(hwnd)
        smoke.wait_for(lambda: (smoke.rect(hwnd)[2] - smoke.rect(hwnd)[0]) * 96 / dpi <= 500,
                       'Compact layout did not reach its native width')
        capture('compact')
        owned('紧凑模式')
        smoke.wait_for(lambda: (smoke.rect(hwnd)[2] - smoke.rect(hwnd)[0]) * 96 / dpi > 500,
                       'Normal window width was not restored')
    else:
        key = prepared_key
        archive_title = 'answer 合成附件追问'
        smoke.invoke_named('设置', hwnd)
        api.wait_text(hwnd, '设置分类')
        smoke.invoke_named('外观', hwnd)
        api.wait_text(hwnd, '深色')
        owned('深色')
        smoke.wait_for(lambda: smoke.point('深色', hwnd, selected=True), 'Dark theme setup did not commit')
        smoke.invoke_named('隐私与安全', hwnd)
        api.wait_text(hwnd, '会话仅留在运行内存中。')
        smoke.invoke_named('启用会话保存', hwnd)
        smoke.invoke_named('确认启用', hwnd)
        api.wait_text(hwnd, '会话标题和消息保存在这台电脑。')

        pet, handshake = stability.pet_start(hwnd)
        api.event('ai_pet', connected=True, elapsed_seconds=handshake)
        smoke.invoke_named('切换显隐', hwnd)
        api.wait_text(hwnd, '已验证身份 · 隐藏 · 收到可见性事件')
        chat()
        first = answer(archive_title, accessible=True)
        assert [entry['role'] for entry in first] == ['system', 'user']
        api.event('m41_soak_setup', history=True, provider=True)

    if args.minutes:
        started = time.perf_counter()
        sample_due = started + 60
        baseline = (api.perf.tree_sample(pid), started, api.perf.system_cpu())
        rng = random.Random(4150)
        rounds = 0
        attachment_operations = 0
        cancelled = 0
        while time.perf_counter() - started < args.minutes * 60:
            new_chat()
            case = rng.choice(('answer', 'answer', 'stop', 'attachment'))
            question = f'answer 综合合成 {rounds}'
            if case == 'attachment':
                select_file('添加附件', '选择要分析的本地文件', document)
                api.wait_text(hwnd, '已就绪')
                smoke.invoke_named('移除 合成文档.txt', hwnd)
                smoke.wait_for(lambda: not api.present(hwnd, '合成文档.txt'), 'Removed attachment stayed in composer')
                attachment_operations += 1
            if case == 'stop':
                count = len(calls)
                question = f'stop 综合合成 {rounds}'
                stop_point = smoke.wait_for(lambda: smoke.point('发送', hwnd),
                                            'Workspace submit/stop position was unavailable')
                assert smoke.user.GetForegroundWindow() == hwnd, 'The stop test lost foreground'
                submit_chat(question)
                smoke.wait_for(lambda: len(calls) == count + 1, 'Cancellable question did not reach the local HTTP service')
                assert calls[-1]['messages'][-1]['content'] == question
                assert smoke.root_hit(stop_point) == hwnd
                smoke.click_owned_control(hwnd, stop_point)
                api.wait_text(hwnd, '已停止生成')
                cancelled += 1
            else:
                # ValuePattern injects through the owned, rendered WebView2
                # control. Foreground-only keyboard injection occasionally lost
                # a draft after a session or common-dialog transition.
                try:
                    sent = answer(question, accessible=True)
                except AssertionError:
                    api.event('m41_soak_input', iteration=rounds + 1,
                              window=smoke.window_snapshot(hwnd),
                              composer_present=bool(api.present(hwnd, '输入你的问题')),
                              editor_focused=bool(smoke.point('输入你的问题', hwnd, focused=True)),
                              expected_text_present=bool(smoke.point('输入你的问题', hwnd, value=question)))
                    raise
                assert not any('M41-ATTACHMENT-MARKER' in row['content'] for row in sent)
            rounds += 1
            now = time.perf_counter()
            api.event('ai_iteration', iteration=rounds, case=case, elapsed_seconds=round(now - started, 3))
            if now >= sample_due:
                baseline = stability.stats(pid, hwnd, pet, *baseline)
                sample_due += 60
        assert rounds >= 50 and cancelled > 0 and attachment_operations > 0
        api.event('ai_soak', elapsed_seconds=round(time.perf_counter() - started, 3), iterations=rounds,
                  attached_and_removed=attachment_operations, cancelled=cancelled)
        smoke.wait_for(lambda: smoke.point('搜索会话', hwnd, set_value=archive_title),
                       'Could not isolate the original persisted session by title')
        smoke.invoke_named(archive_title, hwnd)
        api.wait_text(hwnd, 'answer 合成附件追问')
    return pet, key, archive_title


def picker_probe(api, args, hwnd, pid):
    path = args.output / '合成文件选择.txt'
    path.write_text('隔离测试文件', encoding='utf-8')
    api.click_owned(hwnd, '添加附件')
    choose_file(api.smoke, hwnd, '选择要分析的本地文件', path, diagnostics=True)
    api.smoke.wait_for(lambda: api.smoke.find('选择要分析的本地文件', pid=pid) is None, 'The owned file dialog remained open')
    api.wait_text(hwnd, '合成文件选择.txt')
    api.wait_text(hwnd, '已就绪')
    api.event('m41_picker', parsed=True)


def describe_dialog_edits(dialog, pid):
    script = f'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::FromHandle([IntPtr]{dialog})
$selector=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
$walker=[Windows.Automation.TreeWalker]::ControlViewWalker
$items=@(foreach($child in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$selector)){{
    if($child.Current.ProcessId -ne {pid}){{continue}}
    $parent=$walker.GetParent($child)
    @{{id=$child.Current.AutomationId; class=$child.Current.ClassName; hwnd=$child.Current.NativeWindowHandle; visible=!$child.Current.IsOffscreen; enabled=$child.Current.IsEnabled; focus=$child.Current.HasKeyboardFocus; parent_id=$parent.Current.AutomationId; parent_class=$parent.Current.ClassName}}
}})
ConvertTo-Json -InputObject $items -Compress
'''
    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                            capture_output=True, check=True, encoding='utf-8', timeout=8,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    items = json.loads(result.stdout)
    print(json.dumps({'event': 'm41_dialog_edits', 'items': items}), flush=True)


def choose_file(smoke, owner, title, path, *, diagnostics=False):
    user, w = smoke.user, smoke.w
    pid = smoke.hwnd_pid(owner)
    user.GetWindow.argtypes = (w.HWND, w.UINT)
    user.GetWindow.restype = w.HWND
    user.GetDlgItem.argtypes = (w.HWND, ctypes.c_int)
    user.GetDlgItem.restype = w.HWND
    user.GetClassNameW.argtypes = (w.HWND, w.LPWSTR, ctypes.c_int)
    user.IsChild.argtypes = (w.HWND, w.HWND)
    user.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)

    def usable_edit(child):
        if not child or smoke.hwnd_pid(child) != pid or not user.IsWindowVisible(child) or not user.IsWindowEnabled(child):
            return False
        buf = ctypes.create_unicode_buffer(64)
        return bool(user.GetClassNameW(child, buf, len(buf))) and buf.value == 'Edit'

    def target():
        found = smoke.find(title, pid=pid)
        if found and user.GetWindow(found, 4) == owner and user.GetForegroundWindow() == found:
            return found
        return None

    dialog = smoke.wait_for(target, 'Cannot verify the native file dialog belongs to this app')
    if diagnostics:
        describe_dialog_edits(dialog, pid)
    def find_editor():
        edit = user.GetDlgItem(dialog, 0x480)
        if usable_edit(edit):
            return edit
        combo = user.GetDlgItem(dialog, 0x47C)
        if not combo:
            return None
        hits = []
        visit_t = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        enum = user.EnumChildWindows
        enum.argtypes = (w.HWND, visit_t, w.LPARAM)

        @visit_t
        def visit(child, _):
            if usable_edit(child):
                hits.append(child)
            return True

        enum(combo, visit, 0)
        return hits[0] if len(hits) == 1 else None

    # The modal may become foreground before the shell has created its controls.
    try:
        edit = smoke.wait_for(find_editor, 'Native file-name control not ready', timeout=6)
    except AssertionError:
        edit = None
    filename = str(Path(path).resolve())
    if usable_edit(edit) and user.IsChild(dialog, edit):
        # The modal's standard file-name control is addressed by its validated HWND.
        send = user.SendMessageTimeoutW
        send.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, ctypes.POINTER(ctypes.c_size_t))
        send.restype = w.LPARAM
        text = ctypes.create_unicode_buffer(filename)
        result = ctypes.c_size_t()
        assert target() == dialog and send(edit, 0x000C, 0, ctypes.addressof(text), 2, 3000, ctypes.byref(result))
        echoed = ctypes.create_unicode_buffer(len(filename) + 1)
        assert result.value and send(edit, 0x000D, len(echoed), ctypes.addressof(echoed), 2, 3000, ctypes.byref(result))
        assert echoed.value == filename, 'The owned file-name editor did not accept the fixture'
    else:
        labels = ('文件名(N):', '文件名(N)：', '文件名:', 'File name:')
        assert any(smoke.point(label, dialog, set_value=filename) for label in labels), 'Owned file name editor not found'
    ok = user.GetDlgItem(dialog, 1)
    assert (target() == dialog and ok and user.IsChild(dialog, ok) and smoke.hwnd_pid(ok) == pid
            and user.IsWindowEnabled(ok))
    assert user.PostMessageW(dialog, 0x0111, 1, ok)


def inspect_after_exit(profile, key, archive_title, *, check_avatar):
    root = profile / 'Local' / 'NaiwaModern'
    db = root / 'history-v1.sqlite3'
    assert db.is_file()
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as conn:
        assert conn.execute("SELECT id FROM conversations WHERE title=?", (archive_title,)).fetchone()
        assert not conn.execute("SELECT count(*) FROM messages WHERE status='pending'").fetchone()[0]
    markers = [key.encode('utf-8'), key.encode('utf-16-le')]
    for path in profile.rglob('*'):
        if path.is_file():
            assert not has_any_marker(path, markers), 'Unexpected plaintext credential in the isolated profile'
        if path.is_file() and (path == db or path.name.startswith(db.name + '-')):
            saved = ['M41-ATTACHMENT-MARKER', 'M41-VOLATILE-ONLY', '合成会话甲']
            assert not has_any_marker(path, [value.encode() for value in saved]), 'Unexpected content in saved history'
    if check_avatar:
        assert (root / 'personalization' / 'user-avatar.png').is_file()


def has_any_marker(path, markers):
    overlap = max(map(len, markers)) - 1
    suffix = b''
    with path.open('rb') as source:
        while piece := source.read(1024 * 1024):
            segment = suffix + piece
            if any(marker in segment for marker in markers):
                return True
            suffix = segment[-overlap:]
    return False


def verify_history_controls(api, args, hwnd, calls):
    smoke, stability = api.smoke, api.stability
    saved_title = '合成归档会话'
    removed = 'answer M41-NATIVE-DELETED-TURN'
    retained = 'answer 合成删除验证'
    volatile = 'answer M41-NATIVE-PAUSED'

    def owned(label):
        api.click_owned(hwnd, label)

    def answer(question):
        count = len(calls)
        assert smoke.user.GetForegroundWindow() == hwnd, 'The history workflow lost foreground'
        api.submit_accessibly(hwnd, question)
        smoke.wait_for(lambda: len(calls) == count + 1, 'History control request did not reach the fixture')
        api.wait_text(hwnd, api.SUCCESS)
        smoke.wait_for(lambda: not api.present(hwnd, '停止生成'), 'History control request remained busy')
        messages = calls[-1]['messages']
        assert messages[-1]['content'] == question, 'The Provider did not receive the history test question'
        return messages

    def chat():
        stability.navigate(hwnd, '当前对话', lambda: stability.chat_active(hwnd), 'Could not reopen the chat')

    def privacy():
        owned('设置')
        api.wait_text(hwnd, '设置分类')
        owned('隐私与安全')
        api.wait_text(hwnd, '清除本机历史')

    chat()
    api.new_chat(hwnd, 'answer 合成附件追问', semantic=True)
    answer(removed)
    owned('删除消息')
    api.wait_text(hwnd, '删除此轮消息')
    api.wait_text(hwnd, '确认')
    assert smoke.screenshot(hwnd, args.output / 'm41-delete-message.png', outer_frame=True)
    owned('确认')
    smoke.wait_for(lambda: not api.present(hwnd, removed) and not api.present(hwnd, api.SUCCESS),
                   'Deleted turn was still displayed')
    followup = answer(retained)
    assert [row['role'] for row in followup] == ['system', 'user']
    assert followup[-1]['content'] == retained

    owned(f'会话操作 {retained}')
    owned('删除会话')
    api.wait_text(hwnd, '确认')
    assert smoke.screenshot(hwnd, args.output / 'm41-delete-conversation.png', outer_frame=True)
    owned('确认')
    smoke.wait_for(lambda: not api.present(hwnd, retained), 'Deleted session was still displayed')
    api.wait_text(hwnd, saved_title)

    privacy()
    owned('关闭会话保存')
    owned('确认关闭')
    api.wait_text(hwnd, '会话仅留在运行内存中。')
    smoke.wait_for(lambda: not api.present(hwnd, saved_title), 'Saved workspace was still rendered with persistence disabled')
    chat()
    answer(volatile)
    privacy()
    owned('启用会话保存')
    owned('确认启用')
    api.wait_text(hwnd, saved_title)
    assert not api.present(hwnd, volatile)

    owned('关闭会话保存')
    owned('确认关闭')
    api.wait_text(hwnd, '会话仅留在运行内存中。')
    owned('清除本机历史')
    owned('确认清除')
    api.wait_text(hwnd, '已清除保存的本机历史。')
    owned('启用会话保存')
    owned('确认启用')
    api.wait_text(hwnd, '会话标题和消息保存在这台电脑。')
    assert not any(api.present(hwnd, title) for title in (saved_title, retained, volatile))


def restart(api, args, env, profile, calls, archive_title):
    smoke, perf = api.smoke, api.perf
    app = subprocess.Popen([str(args.bundle / 'naiwa-modern.exe')], env=env,
                           cwd=args.bundle, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        with perf.ProcessTrace(app.pid) as trace:
            hwnd = smoke.wait_for(lambda: smoke.find(pid=app.pid), 'The restored native window did not open')
            api.wait_text(hwnd, archive_title)
            api.wait_text(hwnd, 'answer 合成附件追问')
            appearance = profile / 'Local' / 'NaiwaModern' / 'appearance-v1.json'
            assert json.loads(appearance.read_text(encoding='utf-8'))['theme'] == 'dark'
            assert smoke.screenshot(hwnd, args.output / 'm41-restored.png')
            if not args.minutes:
                api.click_owned(hwnd, '设置')
                api.click_owned(hwnd, '个性化')
                api.wait_text(hwnd, '当前用户头像')
                verify_history_controls(api, args, hwnd, calls)
            smoke.tray_exit(app.pid, before_selection=trace.mark_exit, controls=smoke.tray_controls())
            assert app.wait(12) == 0
            evidence = trace.finish()
            assert not trace.errors and all(item['state'] == 'exited' for item in evidence['observed'])
            api.event('m41_restart', restored=True, clean=True, **evidence)
            if not args.minutes:
                db = profile / 'Local' / 'NaiwaModern' / 'history-v1.sqlite3'
                with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as conn:
                    assert conn.execute('SELECT count(*) FROM conversations').fetchone() == (0,)
                    assert conn.execute('SELECT count(*) FROM messages').fetchone() == (0,)
                api.event('m41_history_controls', delete_context=True, clear_storage=True)
    finally:
        if app.poll() is None:
            app.terminate()
            app.wait(8)
