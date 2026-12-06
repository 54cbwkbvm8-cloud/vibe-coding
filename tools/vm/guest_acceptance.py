"""Windows-local acceptance runner with persistent, queryable run identity."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import ctypes
from ctypes import wintypes as w
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sys
from threading import Event, Lock, Thread
import time

from native_test_session import checkpoint, exclusive_native_desktop

RUN_ID = re.compile(r'[0-9a-f]{32}')
RUNNER_MUTEX = r'Local\Naiwa.GuestAcceptance'
BASELINE_EXE_SHA256 = 'c36d780629d748f998547aba64fe78b2927a2a99cceab830f4d471925ea60c58'
LEGACY_CYCLES = {'legacy': 30, 'legacy-basic': 1}
M4_TRAY_RECOVERY = 'm4-tray-recovery'
M41_TRAY_RECOVERY = 'm41-tray-recovery'
M5_NAV = 'm5-navigation-audit'
TRAY_RECOVERY_ROUNDS = {M4_TRAY_RECOVERY: 5, M41_TRAY_RECOVERY: 10}
AI_SUITES = ('ai-probe', 'ai-soak', 'ai-production', 'm3-probe', 'm3-soak', 'm3-production', 'm3-visual',
             'm3-dom-soak', 'm4-production', 'm41-production', 'm41-picker', 'm41-workspace', 'm41-workspace-soak', M5_NAV, *TRAY_RECOVERY_ROUNDS)
EXIT_MATRICES = ('exit-a', 'exit-b', 'exit-c')
EXCEPTIONAL_EXITS = {'exit-crash': 'crash-host', 'exit-stream': 'during-stream',
                     'exit-stream-held': 'during-stream'}
INTERACTION_ACTIONS = {'wake', 'theme', 'pet_visibility', 'stream', 'drag',
                       'scroll_chat', 'tray_restore', 'pet_reconnect', 'new_chat'}
M3_WINDOWS = ('m3-windows', 'm3-focus-preview')
SCENARIOS = ('pulse', 'smoke', 'windows', *M3_WINDOWS, 'interaction', 'navigation', *LEGACY_CYCLES, *EXIT_MATRICES, *EXCEPTIONAL_EXITS, *AI_SUITES)
PROGRESS_EVENTS = {
    'preflight', 'startup', 'navigation_verified', 'window_round_start', 'window_round_pass', 'window_combination_step',
    'window_combination_pass', 'interaction_step', 'interaction', 'resource_sample', 'soak_complete',
    'pet_reconnected', 'failed', 'failure_lifecycle', 'failure_capture_error', 'failure_cleanup_error',
    'lifecycle', 'exit_mode', 'diagnostic_chunk_visible', 'run_summary', 'tray_restore_dispatched', 'tray_menu_selection',
    'tray_selection_blocked', 'tray_keyboard_context', 'reply_heading_after_scroll', 'failure_capture',
    'tray_pet_occlusion', 'tray_pet_hidden_for_quit', 'tray_recovery_round', 'tray_restore_result',
    'ai_ready', 'ai_result', 'ai_pet', 'ai_focus', 'ai_iteration', 'ai_soak', 'ai_exit', 'ai_exit_timeout', 'ai_production_boundary',
    'm3_sidebar_check', 'm3_shell', 'm3_dom_verified', 'm41_step', 'm41_workspace', 'm41_restart', 'm41_picker', 'm41_dialog_edits', 'm41_history_controls', 'm41_soak_input', 'm41_seeded', 'm41_soak_navigation', 'm41_soak_setup',
    'm5_nav_action', 'm5_nav_round', 'm5_nav_drift', 'm5_nav_pointer',
    'legacy_tray_popup', 'legacy_hotkey_state', 'focus_fixture', 'titlebar_activation', 'window_focus_preview', 'pulse',
}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def run_path(root, value):
    if not RUN_ID.fullmatch(value):
        raise ValueError('Expected a 32-character lowercase hexadecimal run ID')
    return root / value


def classify(state, returncode, verified):
    if state == 'environment_blocked':
        return 'ENVIRONMENT_BLOCKED'
    if state == 'runner_error':
        return 'HARNESS_FAIL'
    if state == 'completed' and returncode == 0 and verified:
        return 'PASS'
    return 'UNVERIFIED'


def transferable_reason(message):
    return 'See locally scoped diagnostics' if re.search(r'(:[\\/]|\\\\|/Users/)', message) else message[:400]


def tracked_identity(pid, creation, observed):
    availability, observed_creation = observed
    if not pid or creation is None or availability == 'unknown':
        return 'unknown'
    if availability == 'absent':
        return 'gone'
    return 'alive' if creation == observed_creation else 'pid_reused'


def atomic_json(path, value):
    temp = path.with_name('.' + path.name + '.tmp')
    with temp.open('w', encoding='utf-8') as writing:
        json.dump(value, writing, ensure_ascii=True, sort_keys=True)
        writing.write('\n')
        writing.flush()
    # A simultaneous Windows status read may briefly deny file replacement.
    for attempt in range(5):
        try:
            os.replace(temp, path)
            return
        except PermissionError as error:
            if attempt == 4 or getattr(error, 'winerror', None) not in (5, 32, 33):
                raise
            time.sleep(0.025)


def mirror_progress(source, target):
    """Copy structured state after it is durable on the guest volume."""
    target.mkdir(parents=True, exist_ok=True)
    for name in ('status.json', 'result.json'):
        try:
            record = json.loads((source / name).read_text(encoding='utf-8'))
        except FileNotFoundError:
            return False
        if record.get('id') != source.name:
            raise ValueError('Source journal identity mismatch')
        if name == 'result.json':
            events = source / 'events.jsonl'
            if events.is_file():
                temporary = target / '.events.jsonl.tmp'
                shutil.copyfile(events, temporary)
                os.replace(temporary, target / events.name)
        atomic_json(target / name, record)
    for name in ('m3-welcome.png', 'm3-settings.png', 'm3-gallery.png', 'm3-code.png', 'm3-compact.png', 'm3-wide.png', 'm3-rail.png',
                 'm3-modal.png', 'm3-drawer.png', 'native-passive.png', 'ai-stream-light.png', 'ai-stream-dark.png', 'ai-context.png', 'ai-error.png', 'ai-recover.png',
                 'failed-01.png', 'ai-stop.png', 'ai-stream-motion.gif', 'ai-pet-connected.png', 'ai-production.png', 'ai-failure.png',
                 'm41-provider-settings.png', 'm41-history-settings.png', 'm41-chat-stream.png', 'm41-stream.gif', 'm41-search.png',
                 'm41-rename.png', 'm41-edit.png', 'm41-regenerate.png', 'm41-attachment-detail.png',
                 'm41-attachment-confirm.png', 'm41-attachment-image.png', 'm41-attachment-rejected.png',
                 'm41-avatar-crop.png', 'm41-dark-settings.png', 'm41-dark-chat.png', 'm41-restored.png',
                 'm41-pet-status.png', 'm41-compact.png', 'm41-delete-message.png', 'm41-delete-conversation.png'):
        image = source / 'captures' / name
        if image.is_file() and image.stat().st_size <= 8 * 1024 * 1024:
            stash = target / ('.' + name + '.tmp')
            shutil.copyfile(image, stash)
            os.replace(stash, target / name)
    return True


class Journal:
    def __init__(self, root, initial):
        self.root = root
        self.lock = Lock()
        self.data = initial.copy()
        self.update()

    def update(self, **fields):
        with self.lock:
            self.data.update(fields, heartbeat=timestamp())
            atomic_json(self.root / 'status.json', self.data)

    def finish(self, **fields):
        self.update(**fields, finished=timestamp())
        atomic_json(self.root / 'result.json', self.data)


def process_identity(pid):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    kernel.OpenProcess.restype = w.HANDLE
    kernel.GetProcessTimes.argtypes = (w.HANDLE,) + (ctypes.POINTER(w.FILETIME),) * 4
    kernel.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
    kernel.WaitForSingleObject.restype = w.DWORD
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    handle = kernel.OpenProcess(0x101000, False, pid)
    if not handle:
        return ('absent' if ctypes.get_last_error() == 87 else 'unknown'), None
    try:
        outcome = kernel.WaitForSingleObject(handle, 0)
        if outcome == 0:
            return 'absent', None
        times = [w.FILETIME() for _ in range(4)]
        if outcome != 0x102 or not kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
            return 'unknown', None
        return 'present', (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
    finally:
        kernel.CloseHandle(handle)


def read_status(root):
    if not root.is_dir():
        return {'id': root.name, 'state': 'not_registered'}
    for name in ('result.json', 'status.json'):
        try:
            record = json.loads((root / name).read_text(encoding='utf-8'))
        except FileNotFoundError:
            continue
        if record.get('id') != root.name:
            raise ValueError('Run identity does not match the directory')
        if name == 'result.json':
            return record
        pid = record.get('pid')
        observation = process_identity(pid) if type(pid) is int and pid > 0 else ('unknown', None)
        identity = tracked_identity(pid, record.get('creation_filetime'), observation)
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(record['heartbeat'])).total_seconds()
        record.update(owner=identity, heartbeat_age_seconds=round(age, 2), heartbeat_stale=age > 20)
        if identity in ('gone', 'pid_reused'):
            record.update(state='interrupted', classification='UNVERIFIED')
        return record
    return {'id': root.name, 'state': 'registration_incomplete', 'classification': 'UNVERIFIED'}


def desktop_preflight(root):
    from guest_windows import inspect_desktop
    facts, blockers = inspect_desktop()
    facts['free_disk_mib'] = shutil.disk_usage(root).free // 1048576
    if facts['free_disk_mib'] < 512:
        blockers.append('insufficient_disk')
    try:
        with exclusive_native_desktop():
            pass
    except RuntimeError:
        blockers.append('existing_gui_probe')
    return facts, blockers


def planned_suite(root, suite, modern, legacy):
    repo = Path(__file__).resolve().parents[2]
    if suite in LEGACY_CYCLES:
        return repo / 'tools/vm/release_smoke.py', [legacy, root / 'profile', '--tray-cycles', str(LEGACY_CYCLES[suite])]
    tools = repo / 'desktop/naiwa/tools'
    if suite == 'smoke':
        return tools / 'native-smoke.py', [modern, root / 'captures']
    if suite in AI_SUITES:
        options = ['--minutes', '30'] if suite in ('ai-soak', 'm3-soak', 'm41-workspace-soak') else []
        if suite.startswith(('m3-', 'm4-', 'm41-', 'm5-')):
            options.append('--m3')
        if suite == M5_NAV:
            options += ['--navigation-rounds', '20']
        if suite in TRAY_RECOVERY_ROUNDS:
            options += ['--tray-recovery-rounds', str(TRAY_RECOVERY_ROUNDS[suite])]
        if suite == M41_TRAY_RECOVERY:
            options.append('--recover-every-round')
        if suite == 'm3-visual':
            options.append('--visual')
        if suite == 'm3-dom-soak':
            options.append('--dom-soak')
        if suite in ('m41-workspace', 'm41-workspace-soak'):
            options.append('--workspace')
        if suite == 'm41-picker':
            options += ['--production', '--picker-probe', '--pet']
        if suite in ('ai-production', 'm3-production', 'm4-production', 'm41-production'):
            options += ['--production', '--pet']
        return tools / 'native-ai.py', [modern, root / 'captures', *options]
    args = [modern, root / 'captures', '--group']
    if suite in ('windows', 'm3-windows'):
        args += ['A', '--window-rounds', '20']
        if suite == 'm3-windows':
            args.append('--m3')
    elif suite == 'm3-focus-preview':
        args += ['A', '--m3', '--focus-preview']
    elif suite == 'interaction':
        args += ['C', '--interactive-minutes', '30']
    elif suite == 'navigation':
        args += ['C', '--navigation-check']
    elif suite in EXCEPTIONAL_EXITS:
        args += ['C', '--exit', EXCEPTIONAL_EXITS[suite]]
        if suite == 'exit-stream-held':
            args.append('--diagnostic-hold')
    else:
        args += [suite[-1].upper(), '--runs', '20', '--fresh-runs', '5']
    return tools / 'native-stability.py', args


class ProbeLog:
    """Keep detailed output local and update small snapshots from safe milestones."""
    def __init__(self, file, journal):
        self.file, self.journal = file, journal
        self.buffer = ''
        self.last_summary = None
        self.recent = []
        self.markers = set()
        self.tray_recovery_rounds = []
        self.tray_recovered_rounds = []
        self.iterations = set()
        self.combinations = set()
        self.soak_seconds = 0
        self.exit_mode = None
        self.exit_clean = False
        self.ai_iterations = {}
        self.m5_nav_rounds = []
        self.m5_nav_drift = False

    def write_event(self, data):
        with (self.journal.root / 'events.jsonl').open('a', encoding='utf-8') as evidence:
            evidence.write(json.dumps(data, ensure_ascii=True, separators=(',', ':')) + '\n')

    def write(self, data):
        self.file.write(data)
        self.file.flush()
        self.buffer += data
        while '\n' in self.buffer:
            line, self.buffer = self.buffer.split('\n', 1)
            self.process(line)
        return len(data)

    def flush(self):
        self.file.flush()

    def process(self, line):
        cycle = re.match(r'PASS tray cycle (\d+)/(\d+):', line)
        if cycle and cycle[1] == cycle[2]:
            self.markers.add('legacy_cycles_' + cycle[2])
        elif line.startswith('PASS tray exit'):
            self.markers.add('legacy_exit')
        elif line.startswith('PASS window close hides, tray exit terminates application and owned pet'):
            self.markers.add('smoke_exit')
        if line.startswith('PASS '):
            evidence = {'event': 'assertion_pass', 'assertion': line[:300]}
            self.write_event(evidence)
            self.journal.update(step='assertion_pass', last_assertion=evidence['assertion'])
        if not line.startswith('{'):
            return
        try:
            data = json.loads(line)
        except ValueError:
            return
        name = data.get('event')
        if name not in PROGRESS_EVENTS:
            return
        # These probes emit only synthetic fixtures and process observations.
        # Paths or exception command arguments are confined to the local log.
        if isinstance(data.get('reason'), str):
            data['reason'] = transferable_reason(data['reason'])
        self.write_event(data)
        evidence = {'event': name}
        for key in ('sample', 'iteration', 'combination', 'elapsed_seconds', 'requested', 'passed', 'failed'):
            value = data.get(key)
            if type(value) in (int, float):
                evidence[key] = value
        action = data.get('step')
        if name == 'interaction_step' and isinstance(action, str) and action in INTERACTION_ACTIONS:
            evidence['action'] = action
        scene = data.get('scene')
        if name == 'm41_step' and isinstance(scene, str) and re.fullmatch(r'[a-z-]{1,32}', scene):
            evidence['scene'] = scene
        self.recent = [*self.recent[-7:], evidence]
        if name == 'run_summary':
            self.last_summary = data
        elif name in ('diagnostic_chunk_visible', 'navigation_verified', 'window_focus_preview'):
            self.markers.add(name)
        elif name == 'ai_result':
            self.markers.add('ai_' + str(data.get('case')))
        elif name in ('ai_ready', 'ai_pet', 'ai_production_boundary', 'm3_shell', 'm3_dom_verified'):
            self.markers.add(name)
        elif name == 'm41_soak_setup' and data.get('history') is True and data.get('provider') is True:
            self.markers.add(name)
        elif name == 'm41_workspace' and all(data.get(key) is True for key in ('context', 'provider_attachment', 'original_unchanged')):
            self.markers.add(name)
        elif name == 'm41_restart' and data.get('restored') is True and data.get('clean') is True:
            self.markers.add(name)
        elif name == 'm41_history_controls' and data.get('delete_context') is True and data.get('clear_storage') is True:
            self.markers.add(name)
        elif name == 'm41_picker' and data.get('parsed') is True:
            self.markers.add(name)
        elif name == 'ai_exit' and data.get('clean') is True:
            observed = data.get('observed', ())
            if all(item['state'] == 'exited' for item in observed) and {
                item['component'] for item in observed
            } >= {'tauri', 'webview2', 'python', 'pet'}:
                self.markers.add(name)
        elif name == 'tray_recovery_round':
            window = data.get('window')
            restored = (isinstance(window, dict) and window.get('visible') is True and window.get('minimized') is False
                        and window.get('hwnd') and window['hwnd'] == window.get('foreground_hwnd'))
            iteration = data.get('iteration')
            branded = data.get('tooltip') == 'brand'
            self.tray_recovery_rounds.append(iteration if type(iteration) is int and restored and branded else None)
            if data.get('recovery_before_restore') is True:
                self.tray_recovered_rounds.append(iteration)
        elif name == 'm5_nav_drift':
            self.m5_nav_drift = True
        elif name == 'm5_nav_round':
            self.m5_nav_rounds.append(data.get('iteration') if data.get('theme_matches') is True
                                      and data.get('route_matches') is True else None)
        elif name == 'ai_iteration':
            self.ai_iterations[data.get('iteration')] = data.get('case')
        elif name == 'ai_soak':
            self.soak_seconds = data.get('elapsed_seconds', 0)
        elif name == 'exit_mode':
            self.exit_mode = data.get('mode')
        elif name == 'lifecycle':
            observed = data.get('observed', ())
            self.exit_clean = (data.get('sampling_errors') == []
                               and all(item['state'] == 'exited' for item in observed)
                               and {item['component'] for item in observed} >= {'tauri', 'webview2', 'python', 'pet'})
        elif name == 'window_round_pass':
            self.iterations.add(data.get('iteration'))
        elif name == 'window_combination_pass':
            self.combinations.add(data.get('combination'))
        elif name == 'soak_complete' and data.get('scenario') == 'interaction':
            self.soak_seconds = data.get('elapsed_seconds', 0)
        self.journal.update(step=name, recent=self.recent)

    def verified(self, suite):
        if suite == M5_NAV:
            return (not self.m5_nav_drift and self.m5_nav_rounds == list(range(1, 21))
                    and self.markers >= {'ai_ready', 'ai_pet', 'ai_exit'})
        if suite in TRAY_RECOVERY_ROUNDS:
            rounds = TRAY_RECOVERY_ROUNDS[suite]
            return (self.markers >= {'ai_ready', 'ai_pet', 'ai_recovery', 'ai_exit'}
                    and self.tray_recovery_rounds == list(range(1, rounds + 1))
                    and (suite != M41_TRAY_RECOVERY or self.tray_recovered_rounds == list(range(1, rounds + 1))))
        if suite in ('ai-production', 'm3-production', 'm4-production', 'm41-production'):
            return self.markers >= {'ai_ready', 'ai_pet', 'ai_production_boundary', 'ai_exit'}
        if suite == 'm41-picker':
            return self.markers >= {'ai_ready', 'm41_picker', 'ai_pet', 'ai_exit'}
        if suite in ('m41-workspace', 'm41-workspace-soak'):
            if self.markers < {'ai_ready', 'ai_pet', 'm41_restart', 'ai_exit'}:
                return False
            if suite == 'm41-workspace':
                return self.markers >= {'m41_workspace', 'm41_history_controls'}
            if 'm41_soak_setup' not in self.markers:
                return False
            outcomes = set(self.ai_iterations.values())
            count = len(self.ai_iterations)
            return (self.soak_seconds >= 1800 and count >= 50 and outcomes >= {'answer', 'stop', 'attachment'}
                    and set(self.ai_iterations) == set(range(1, count + 1)))
        if suite == 'm3-visual':
            return self.markers >= {'ai_ready', 'ai_complete', 'ai_pet', 'm3_shell', 'ai_exit'}
        if suite in ('ai-probe', 'm3-probe'):
            required = {'ai_ready', 'ai_pet', 'ai_complete', 'ai_context', 'ai_cancel', 'ai_http_error',
                        'ai_recovery', 'ai_exit'}
            if suite == 'm3-probe':
                required.add('m3_shell')
            return self.markers >= required
        if suite in ('ai-soak', 'm3-soak', 'm3-dom-soak'):
            if suite == 'm3-dom-soak' and 'm3_dom_verified' not in self.markers:
                return False
            outcomes = set(self.ai_iterations.values())
            return (self.markers >= {'ai_ready', 'ai_pet', 'ai_exit'} and self.soak_seconds >= 1800
                    and len(self.ai_iterations) >= 30 and 'answer' in outcomes and len(outcomes) >= 2
                    and set(self.ai_iterations) == set(range(1, len(self.ai_iterations) + 1)))
        if suite in LEGACY_CYCLES:
            return self.markers >= {'legacy_cycles_' + str(LEGACY_CYCLES[suite]), 'legacy_exit'}
        if suite == 'smoke':
            return 'smoke_exit' in self.markers
        if suite in ('windows', 'm3-windows') and (
                self.iterations != set(range(1, 21)) or self.combinations != {1, 2, 3}):
            return False
        if suite == 'interaction' and self.soak_seconds < 1800:
            return False
        if suite == 'navigation' and 'navigation_verified' not in self.markers:
            return False
        if suite == 'm3-focus-preview' and 'window_focus_preview' not in self.markers:
            return False
        summary = self.last_summary
        if suite == 'exit-stream-held' and 'diagnostic_chunk_visible' not in self.markers:
            return False
        if suite in EXCEPTIONAL_EXITS and (self.exit_mode != EXCEPTIONAL_EXITS[suite] or not self.exit_clean):
            return False
        count = 20 if suite in EXIT_MATRICES else 1
        return bool(summary and summary.get('requested') == count and summary.get('passed') == count
                    and summary.get('failed') == 0)


def run_pulse(log):
    for tick in range(30):
        checkpoint()
        print(json.dumps({'event': 'pulse', 'iteration': tick}), file=log, flush=True)
        time.sleep(1)
    return 0


def diagnostic_bundle(root, normal, worker, journal):
    runtime = root / 'diagnostic-bundle'
    worker_dir = runtime / 'sidecars' / 'python'
    shutil.copytree(worker.parent, worker_dir, ignore=shutil.ignore_patterns(worker.name))
    shutil.copyfile(worker, worker_dir / 'm1-python.exe')
    shutil.copytree(normal / 'sidecars' / 'pet', runtime / 'sidecars' / 'pet')
    shutil.copyfile(normal / 'naiwa-modern.exe', runtime / 'naiwa-modern.exe')
    with worker.open('rb') as executable:
        journal.update(diagnostic_python_sha256=hashlib.file_digest(executable, 'sha256').hexdigest())
    return runtime


def run_suite(root, args, journal):
    if args.suite != 'pulse':
        facts, blockers = desktop_preflight(root)
        journal.update(state='preflight', step='desktop', preflight=facts, blockers=blockers)
        if blockers:
            return 'environment_blocked', None, False
        bundle = args.legacy if args.suite in LEGACY_CYCLES else args.modern
        if not bundle or not bundle.is_dir():
            journal.update(blockers=['isolated_bundle_missing'])
            return 'environment_blocked', None, False
        if args.suite not in LEGACY_CYCLES:
            image_path = bundle / 'naiwa-modern.exe'
            if not image_path.is_file():
                journal.update(blockers=['baseline_executable_missing'])
                return 'environment_blocked', None, False
            with image_path.open('rb') as exe:
                image = hashlib.file_digest(exe, 'sha256').hexdigest()
            journal.update(bundle_sha256=image)
            if image != args.image_sha256:
                journal.update(blockers=['baseline_bundle_hash_mismatch'])
                return 'environment_blocked', None, False
            pet_path = bundle / 'sidecars' / 'pet' / '奶蛙桌宠.exe'
            if not pet_path.is_file():
                journal.update(blockers=['candidate_pet_missing'])
                return 'environment_blocked', None, False
            with pet_path.open('rb') as pet:
                journal.update(bundle_pet_sha256=hashlib.file_digest(pet, 'sha256').hexdigest())
            worker = 'naiwa-ai.exe' if args.suite in (*AI_SUITES, *M3_WINDOWS) else 'm1-python.exe'
            worker_path = bundle / 'sidecars' / 'python' / worker
            if not worker_path.is_file():
                journal.update(blockers=['candidate_worker_missing'])
                return 'environment_blocked', None, False
            with worker_path.open('rb') as worker:
                journal.update(bundle_python_sha256=hashlib.file_digest(worker, 'sha256').hexdigest())
    modern = args.modern
    if args.suite == 'exit-stream-held':
        if not args.diagnostic_worker or not args.diagnostic_worker.is_file():
            journal.update(blockers=['diagnostic_worker_missing'])
            return 'environment_blocked', None, False
        modern = diagnostic_bundle(root, modern, args.diagnostic_worker, journal)
    journal.update(state='running', step='starting_probe')
    os.environ['NAIWA_ACCEPTANCE_STOP_FILE'] = str(root / 'stop.request')
    with (root / 'probe.log').open('w', encoding='utf-8', buffering=1) as file:
        log = ProbeLog(file, journal)
        if args.suite == 'pulse':
            code = run_pulse(log)
            return 'completed', code, code == 0
        script, options = planned_suite(root, args.suite, modern, args.legacy)
        original = sys.argv
        try:
            sys.argv = [str(script), *map(str, options)]
            with redirect_stdout(log), redirect_stderr(log):
                try:
                    runpy.run_path(str(script), run_name='__main__')
                    code = 0
                except SystemExit as result:
                    code = result.code if isinstance(result.code, int) else int(result.code is not None)
                except (AssertionError, RuntimeError, OSError) as error:
                    reason = transferable_reason(str(error)) if isinstance(error, AssertionError) else None
                    journal.update(probe_exception=type(error).__name__, probe_failure=reason)
                    code = 1
        finally:
            sys.argv = original
    return 'completed', code, log.verified(args.suite)


def execute(root, args):
    from guest_windows import session_id
    with exclusive_native_desktop(RUNNER_MUTEX):
        root.mkdir(parents=False, exist_ok=False)
        pid = os.getpid()
        available, created = process_identity(pid)
        if available != 'present':
            raise RuntimeError('Cannot bind acceptance run to a process identity')
        journal = Journal(root, {'id': root.name, 'suite': args.suite, 'pid': pid,
                                 'creation_filetime': created, 'session_id': session_id(),
                                 'started': timestamp(), 'state': 'starting', 'step': 'register'})
        finish = Event()

        def heartbeat():
            while not finish.wait(3):
                journal.update()

        worker = Thread(target=heartbeat, daemon=True)
        worker.start()
        published = Event()

        def mirror():
            target = run_path(args.mirror, root.name)
            while True:
                try:
                    if mirror_progress(root, target):
                        return
                except OSError:
                    # A disconnected host share cannot stop guest tests.
                    pass
                if published.wait(3):
                    try:
                        mirror_progress(root, target)
                    except OSError:
                        pass
                    return

        relay = Thread(target=mirror, daemon=True) if args.mirror else None
        if relay:
            relay.start()
        try:
            state, code, verified = run_suite(root, args, journal)
        except KeyboardInterrupt:
            state, code, verified = 'stopped', None, False
        except Exception as error:
            journal.update(runner_exception=type(error).__name__)
            state, code, verified = 'runner_error', None, False
        finally:
            finish.set()
            worker.join()
        label = classify(state, code, verified)
        journal.finish(state=state, returncode=code, classification=label, verified=verified)
        published.set()
        if relay:
            relay.join(timeout=2)
        return int(label != 'PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run', 'status', 'stop'))
    parser.add_argument('root', type=Path)
    parser.add_argument('id')
    parser.add_argument('--suite', choices=SCENARIOS, default='pulse')
    parser.add_argument('--modern', type=Path)
    parser.add_argument('--legacy', type=Path)
    parser.add_argument('--mirror', type=Path)
    parser.add_argument('--diagnostic-worker', type=Path)
    parser.add_argument('--image-sha256', default=BASELINE_EXE_SHA256)
    args = parser.parse_args()
    if not re.fullmatch(r'[a-f0-9]{64}', args.image_sha256):
        parser.error('Expected a lowercase SHA-256 image digest')
    root = run_path(args.root.resolve(), args.id)
    if args.action == 'run':
        try:
            return execute(root, args)
        except (FileExistsError, RuntimeError) as error:
            print(json.dumps({'id': args.id, 'state': 'launch_refused', 'error': type(error).__name__}))
            return 2
    report = read_status(root)
    if args.action == 'stop':
        from guest_windows import session_id
        if (report.get('owner') != 'alive' or report.get('session_id') != session_id()
                or report.get('state') not in ('starting', 'preflight', 'running')):
            print(json.dumps({'id': args.id, 'state': 'stop_refused'}))
            return 2
        (root / 'stop.request').touch()
    print(json.dumps(report, ensure_ascii=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
