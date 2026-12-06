"""Platform-independent regression tests for guest acceptance records."""
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from guest_acceptance import Journal, ProbeLog, classify, mirror_progress, planned_suite, run_path, tracked_identity


class GuestAcceptanceTests(unittest.TestCase):
    def test_id_cannot_select_other_folders(self):
        for value in ('../profile', 'a' * 31, 'A' * 32, 'a' * 32 + '/profile'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_path(Path('runs'), value)
        self.assertEqual(run_path(Path('runs'), 'a' * 32), Path('runs') / ('a' * 32))

    def test_classification_requires_evidence(self):
        self.assertEqual(classify('completed', 0, True), 'PASS')
        self.assertEqual(classify('completed', 0, False), 'UNVERIFIED')
        self.assertEqual(classify('completed', 1, True), 'UNVERIFIED')
        self.assertEqual(classify('environment_blocked', None, False), 'ENVIRONMENT_BLOCKED')
        self.assertEqual(classify('runner_error', None, False), 'HARNESS_FAIL')
        self.assertEqual(classify('stopped', None, True), 'UNVERIFIED')

    def test_status_refuses_reused_pid_and_unknown_identity(self):
        self.assertEqual(tracked_identity(800, 17, ('present', 17)), 'alive')
        self.assertEqual(tracked_identity(800, 17, ('present', 18)), 'pid_reused')
        self.assertEqual(tracked_identity(800, 17, ('absent', None)), 'gone')
        self.assertEqual(tracked_identity(800, 17, ('unknown', None)), 'unknown')

    def test_interrupted_journal_has_no_completion_marker(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            journal = Journal(root, {'id': 'b' * 32, 'state': 'starting'})
            journal.update(state='running', step='window_round_start')
            state = json.loads((root / 'status.json').read_text())
            self.assertEqual(state['step'], 'window_round_start')
            self.assertFalse((root / 'result.json').exists())
            journal.finish(state='completed', classification='PASS')
            self.assertEqual(json.loads((root / 'result.json').read_text())['classification'], 'PASS')
            self.assertEqual(json.loads((root / 'status.json').read_text())['state'], 'completed')

    def test_mirror_copies_only_guest_journals(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / ('b' * 32)
            root.mkdir()
            target = Path(tmp) / 'host' / root.name
            journal = Journal(root, {'id': root.name, 'state': 'running'})
            (root / 'probe.log').write_text('guest-only detailed diagnostics')
            self.assertFalse(mirror_progress(root, target))
            self.assertEqual(json.loads((target / 'status.json').read_text())['state'], 'running')
            self.assertFalse((target / 'result.json').exists())
            self.assertFalse((target / 'probe.log').exists())
            (root / 'events.jsonl').write_text('{"event":"pulse"}\n')
            journal.finish(state='completed', classification='PASS')
            self.assertTrue(mirror_progress(root, target))
            self.assertEqual((target / 'events.jsonl').read_text(), (root / 'events.jsonl').read_text())
            self.assertEqual((target / 'result.json').read_text(), (root / 'result.json').read_text())

    def test_single_legacy_cycle_cannot_pass_the_thirty_cycle_specialty(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = ProbeLog(StringIO(), Journal(root, {'id': 'b' * 32}))
            log.process('PASS tray cycle 1/1: visible, hidden, visible')
            self.assertFalse(log.verified('legacy-basic'))
            log.process('PASS tray exit closed both processes and completed cleanup')
            self.assertTrue(log.verified('legacy-basic'))
            self.assertFalse(log.verified('legacy'))

    def test_exceptional_exit_scenarios_are_single_fixed_probes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            modern = root / 'candidate'
            for suite, action in (('exit-crash', 'crash-host'), ('exit-stream', 'during-stream'),
                                  ('exit-stream-held', 'during-stream')):
                with self.subTest(suite=suite):
                    _, options = planned_suite(root, suite, modern, None)
                    expected = [modern, root / 'captures', '--group', 'C', '--exit', action]
                    if suite == 'exit-stream-held':
                        expected.append('--diagnostic-hold')
                    self.assertEqual(options, expected)
                    log = ProbeLog(StringIO(), Journal(root, {'id': 'b' * 32}))
                    log.process('{"event":"run_summary","requested":1,"passed":1,"failed":0}')
                    self.assertFalse(log.verified(suite))
                    log.process(json.dumps({'event': 'exit_mode', 'mode': action}))
                    self.assertFalse(log.verified(suite))
                    log.process(json.dumps({'event': 'lifecycle', 'sampling_errors': [],
                                            'observed': [{'component': component, 'state': 'exited'}
                                                         for component in ('tauri', 'webview2', 'python', 'pet')]}))
                    if suite == 'exit-stream-held':
                        self.assertFalse(log.verified(suite))
                        log.process('{"event":"diagnostic_chunk_visible","sample":1}')
                    self.assertTrue(log.verified(suite))
                    self.assertFalse(log.verified('exit-c'))

    def test_summary_cannot_replace_window_or_soak_evidence(self):
        with TemporaryDirectory() as tmp:
            log = ProbeLog(StringIO(), Journal(Path(tmp), {'id': 'b' * 32}))
            log.process('{"event":"run_summary","requested":1,"passed":1,"failed":0}')
            self.assertFalse(log.verified('windows'))
            log.process('{"event":"soak_complete","scenario":"interaction","elapsed_seconds":1799}')
            self.assertFalse(log.verified('interaction'))
            log.process('{"event":"soak_complete","scenario":"interaction","elapsed_seconds":1800}')
            self.assertTrue(log.verified('interaction'))

    def test_passive_focus_preview_requires_screen_capture_marker(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path, options = planned_suite(root, 'm3-focus-preview', root / 'bundle', None)
            self.assertEqual(path.name, 'native-stability.py')
            self.assertEqual(options[-3:], ['A', '--m3', '--focus-preview'])
            log = ProbeLog(StringIO(), Journal(root, {'id': 'b' * 32}))
            log.process('{"event":"run_summary","requested":1,"passed":1,"failed":0}')
            self.assertFalse(log.verified('m3-focus-preview'))
            log.process('{"event":"window_focus_preview","dpi":192}')
            self.assertTrue(log.verified('m3-focus-preview'))

    def test_ai_acceptance_requires_full_run_and_recovery_evidence(self):
        with TemporaryDirectory() as tmp:
            log = ProbeLog(StringIO(), Journal(Path(tmp), {'id': 'b' * 32}))
            for kind in ('ai_ready', 'ai_pet'):
                log.process(json.dumps({'event': kind}))
            log.process(json.dumps({'event': 'ai_exit', 'clean': True, 'observed': [
                {'state': 'exited', 'component': c} for c in ('tauri', 'webview2', 'python', 'pet')
            ]}))
            for case in ('complete', 'context', 'cancel', 'http_error'):
                log.process(json.dumps({'event': 'ai_result', 'case': case}))
            log.process('{"event":"ai_soak","elapsed_seconds":1799}')
            self.assertFalse(log.verified('ai-soak'))
            self.assertFalse(log.verified('ai-probe'))
            log.process('{"event":"ai_soak","elapsed_seconds":1800}')
            self.assertFalse(log.verified('ai-soak'))
            for i in range(1, 31):
                log.process(json.dumps({'event': 'ai_iteration', 'iteration': i,
                                        'case': 'answer' if i % 2 else 'auth'}))
            self.assertTrue(log.verified('ai-soak'))
            self.assertFalse(log.verified('ai-probe'))
            log.process('{"event":"ai_result","case":"recovery"}')
            self.assertTrue(log.verified('ai-probe'))

    def test_tray_recovery_requires_each_branded_restore_and_clean_exit(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path, options = planned_suite(root, 'm4-tray-recovery', root / 'bundle', None)
            self.assertEqual(path.name, 'native-ai.py')
            self.assertEqual(options[-3:], ['--m3', '--tray-recovery-rounds', '5'])
            for last_tooltip, last_focus, expected in (('brand', True, True), ('historical', True, False),
                                                       ('brand', False, False)):
                with self.subTest(last_tooltip=last_tooltip, last_focus=last_focus):
                    log = ProbeLog(StringIO(), Journal(root, {'id': 'b' * 32}))
                    for event in ({'event': 'ai_ready'}, {'event': 'ai_pet'}, {'event': 'ai_result', 'case': 'recovery'}):
                        log.process(json.dumps(event))
                    for iteration in range(1, 6):
                        log.process(json.dumps({'event': 'tray_recovery_round', 'iteration': iteration,
                                                'tooltip': last_tooltip if iteration == 5 else 'brand',
                                                'window': {'hwnd': 1, 'visible': True, 'minimized': False,
                                                           'foreground_hwnd': 1 if iteration < 5 or last_focus else 2}}))
                    self.assertFalse(log.verified('m4-tray-recovery'))
                    log.process(json.dumps({'event': 'ai_exit', 'clean': True, 'observed': [
                        {'state': 'exited', 'component': c} for c in ('tauri', 'webview2', 'python', 'pet')
                    ]}))
                    self.assertEqual(log.verified('m4-tray-recovery'), expected)

    def test_m41_tray_requires_crash_recovery_in_all_ten_cycles(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, options = planned_suite(root, 'm41-tray-recovery', root / 'bundle', None)
            self.assertEqual(options[-4:], ['--m3', '--tray-recovery-rounds', '10', '--recover-every-round'])
            for skipped in (None, 4):
                log = ProbeLog(StringIO(), Journal(root, {'id': 'a' * 32}))
                for name in ('ai_ready', 'ai_pet'):
                    log.process(json.dumps({'event': name}))
                for step in range(1, 11):
                    if step != skipped:
                        log.process(json.dumps({'event': 'ai_result', 'case': 'recovery'}))
                    log.process(json.dumps({'event': 'tray_recovery_round', 'iteration': step, 'tooltip': 'brand',
                                            'recovery_before_restore': step != skipped,
                                            'window': {'hwnd': 1, 'foreground_hwnd': 1, 'visible': True,
                                                       'minimized': False}}))
                self.assertFalse(log.verified('m41-tray-recovery'))
                log.process(json.dumps({'event': 'ai_exit', 'clean': True, 'observed': [
                    {'state': 'exited', 'component': c} for c in ('tauri', 'webview2', 'python', 'pet')
                ]}))
                self.assertEqual(log.verified('m41-tray-recovery'), skipped is None)

    def test_m41_workspace_soak_requires_native_restart_and_fifty_completed_operations(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, options = planned_suite(root, 'm41-workspace-soak', root / 'bundle', None)
            self.assertEqual(options[-4:], ['--minutes', '30', '--m3', '--workspace'])
            log = ProbeLog(StringIO(), Journal(root, {'id': 'a' * 32}))
            for event in ({'event': 'ai_ready'}, {'event': 'ai_pet'},
                          {'event': 'm41_workspace', 'context': True, 'provider_attachment': True, 'original_unchanged': True},
                          {'event': 'ai_exit', 'clean': True, 'observed': [
                              {'state': 'exited', 'component': c} for c in ('tauri', 'webview2', 'python', 'pet')]}):
                log.process(json.dumps(event))
            log.process('{"event":"ai_soak","elapsed_seconds":1800}')
            for index in range(1, 51):
                log.process(json.dumps({'event': 'ai_iteration', 'iteration': index,
                                        'case': ('answer', 'stop', 'attachment')[index % 3]}))
            self.assertFalse(log.verified('m41-workspace-soak'))
            log.process('{"event":"m41_restart","restored":true,"clean":true}')
            self.assertFalse(log.verified('m41-workspace-soak'))
            log.process('{"event":"m41_soak_setup","history":true,"provider":true}')
            self.assertTrue(log.verified('m41-workspace-soak'))
            self.assertFalse(log.verified('m41-workspace'))
            log.process('{"event":"m41_history_controls","delete_context":true,"clear_storage":false}')
            self.assertFalse(log.verified('m41-workspace'))
            log.process('{"event":"m41_history_controls","delete_context":true,"clear_storage":true}')
            self.assertTrue(log.verified('m41-workspace'))

    def test_m5_navigation_requires_twenty_strict_rounds_and_clean_exit(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, options = planned_suite(root, 'm5-navigation-audit', root / 'bundle', None)
            self.assertEqual(options[-3:], ['--m3', '--navigation-rounds', '20'])
            for invalid in (None, 'theme', 'route'):
                log = ProbeLog(StringIO(), Journal(root, {'id': 'a' * 32}))
                for name in ('ai_ready', 'ai_pet'):
                    log.process(json.dumps({'event': name}))
                for index in range(1, 21):
                    log.process(json.dumps({'event': 'm5_nav_round', 'iteration': index,
                                            'theme_matches': index != 20 or invalid != 'theme',
                                            'route_matches': index != 20 or invalid != 'route'}))
                self.assertFalse(log.verified('m5-navigation-audit'))
                log.process(json.dumps({'event': 'ai_exit', 'clean': True, 'observed': [
                    {'state': 'exited', 'component': c} for c in ('tauri', 'webview2', 'python', 'pet')
                ]}))
                self.assertEqual(log.verified('m5-navigation-audit'), invalid is None)

    def test_live_progress_includes_only_known_interaction_actions(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            journal = Journal(root, {'id': 'b' * 32})
            log = ProbeLog(StringIO(), journal)
            log.process('{"event":"interaction_step","step":"scroll_chat","iteration":5}')
            log.process('{"event":"interaction_step","step":"C:/private","iteration":5}')
            recent = json.loads((root / 'status.json').read_text())['recent']
            self.assertEqual(recent[0]['action'], 'scroll_chat')
            self.assertNotIn('action', recent[1])

    def test_transferable_failure_event_removes_absolute_path(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = ProbeLog(StringIO(), Journal(root, {'id': 'b' * 32}))
            log.process(json.dumps({'event': 'failed', 'sample': 1, 'reason': 'E:/unsafe/private.txt'}))
            exported = (root / 'events.jsonl').read_text()
            self.assertNotIn('private.txt', exported)
            self.assertEqual(json.loads(exported)['sample'], 1)


if __name__ == '__main__':
    unittest.main()
