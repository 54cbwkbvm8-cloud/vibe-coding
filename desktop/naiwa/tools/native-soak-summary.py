"""Summarize Windows GUI resource samples against the verified exit identities."""
import collections
import json
from pathlib import Path
import statistics
import sys

source = Path(sys.argv[1])
events = [json.loads(row) for row in (source / 'events.jsonl').read_text().splitlines()]
samples = [row for row in events if row['event'] == 'resource_sample']
exit_observation = next((row for row in events if row['event'] == 'ai_exit'), None)
owns = {(str(row['pid']), row['created_filetime']) for row in exit_observation['observed']} if exit_observation else set()
raw_count = [len(sample['processes']) for sample in samples]
if owns:
    for sample in samples:
        sample['processes'] = {pid: record for pid, record in sample['processes'].items()
                               if (pid, record['created']) in owns}
        sample['process_count'] = len(sample['processes'])
counts = collections.Counter(row['case'] for row in events if row['event'] == 'ai_iteration')
process_metrics = ['private_working_set', 'private', 'working_set', 'commit_size', 'handles', 'threads', 'cpu_single_core_percent']


def series(values, convert=lambda n: n):
    points = [convert(value) for value in values if value is not None]
    if not points:
        return None
    return {'samples': len(points), 'first': round(points[0], 3), 'last': round(points[-1], 3),
            'min': round(min(points), 3), 'median': round(statistics.median(points), 3), 'max': round(max(points), 3)}


def component(name):
    names = {'naiwa-modern.exe': 'tauri', 'msedgewebview2.exe': 'webview2', 'naiwa-ai.exe': 'python',
             'm1-python.exe': 'python', '奶蛙桌宠.exe': 'pet'}
    return names.get(name.lower(), 'other')


def grouping(sample):
    by_component = collections.defaultdict(list)
    for row in sample['processes'].values():
        by_component[component(row['name'])].append(row)
    return by_component


def aggregate(rows, key):
    if not rows or any(row.get(key) is None for row in rows):
        return None
    return sum(row[key] for row in rows)


def summarize(processes):
    return {key: series((aggregate(rows, key) for rows in processes),
                        (lambda n: n / (1024 * 1024)) if key in process_metrics[:4] else (lambda n: n))
            for key in process_metrics}


by_component = [grouping(row) for row in samples]
observed_names = sorted({name for sample in by_component for name in sample})
result = json.loads((source / 'result.json').read_text())
exit_events = [row for row in events if row['event'] in ('ai_exit', 'm41_restart')]
summary = {
    'id': result['id'], 'classification': result['classification'], 'suite': result['suite'],
    'found_samples': len(samples), 'arm64_guest_native_dpi': result['preflight']['system_dpi'],
    'windows_cpu_percent': series(row.get('windows_cpu_percent') for row in samples),
    'process_identity_filter': 'pid_and_creation_filetime' if owns else None,
    'raw_process_count': series(raw_count),
    'process_count': series(row.get('process_count') for row in samples),
    'completed_loops': dict(counts),
    'soak_end': next((row for row in events if row['event'] == 'ai_soak'), None),
    'tray_rounds': [row['iteration'] for row in events if row['event'] == 'tray_recovery_round'],
    'navigation_observations': sum(row['event']=='m41_soak_navigation' for row in events),
    'process_tree': summarize([list(row['processes'].values()) for row in samples]),
    'components': {name: summarize([sample.get(name) for sample in by_component]) for name in observed_names},
    'exit_processes': [{ 'name': row['event'], 'total': len(row['observed']),
                       'pending': sum(p['state'] != 'exited' for p in row['observed']),
                       'components': collections.Counter(p['component'] for p in row['observed']),
                       'positive_exit_latency_ms': series(p.get('exit_from_request_ms') for p in row['observed']
                                                         if p.get('exit_from_request_ms') is not None and p['exit_from_request_ms'] >= 0),
                       'details': {key: value for key, value in row.items() if key not in ('observed', 'event')}}
                      for row in exit_events],
}
print(json.dumps(summary, ensure_ascii=False, indent=2))
