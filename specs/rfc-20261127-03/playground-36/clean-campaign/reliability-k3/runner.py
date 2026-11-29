from __future__ import annotations

import hashlib
import json
import os
import random
import subprocess
import sys
import uuid
from pathlib import Path

ATLAS = Path('/Users/sunwenzhe/Desktop/atlas')
HOST = Path('/tmp/atlas-clean-k3-host')
OUT = Path('/tmp/atlas-clean-k3-run')
WORK = Path('/tmp/atlas-clean-k3-worktrees')
sys.path.insert(0, str(ATLAS / 'scripts'))
import atlas_eval
import recall_campaign

behavior = json.loads(Path('/tmp/atlas-clean-behavior.json').read_text())
tasks = [t for t in json.loads(Path('/tmp/atlas-clean-tasks.json').read_text()) if t['task_id'] in {'RECALL-T14', 'RECALL-T17', 'RECALL-T20'}]
OUT.mkdir(exist_ok=True)
ledger_path = OUT / 'ledger.json'
if ledger_path.is_file():
    ledger = json.loads(ledger_path.read_text())
    run_id = ledger['run_id']
else:
    run_id = uuid.uuid4().hex
    ledger = {
        'schema_version': 1, 'mode': 'clean_k3_reliability', 'run_id': run_id,
        'model_config_sha': hashlib.sha256(Path('/tmp/atlas-pi-model.json').read_bytes()).hexdigest(),
        'host_toolset_sha': behavior['host_toolset_sha'], 'results': [], 'errors': [], 'off_sanitization': [],
        'budget': {'max_runs': 108, 'max_cost_usd': 1000},
        'scope': 'T14/T17/T20 attempts 2-3; attempt-1 reused from clean campaign',
    }
env = {**os.environ, 'ATLAS_HOST_ROOT': str(HOST), 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'}
tracked = []
sessions = {row['session_id'] for row in ledger['results']}
completed = {(row['task_id'], row['arm'], row['attempt']) for row in ledger['results']}


def save():
    ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + '\n')


def invoke(argv, cwd, log):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, env=env, timeout=660)
    log.write_text((result.stdout or '') + (result.stderr or ''))
    return result


def collect(task, arm, attempt, dest):
    identity = ['--task', task['task_id'], '--arm', arm, '--run-id', run_id, '--attempt', str(attempt)]
    result = invoke(['python3', '/tmp/atlas_pi_adapter_clean.py', 'collect'] + identity + ['--out', str(dest)], dest, dest / 'collect.log')
    if result.returncode:
        raise RuntimeError(f'collect failed: {task["task_id"]}/{arm}/{attempt}: {result.stderr[-300:]}')
    payload = json.loads(result.stdout)
    expected = {
        'run_id': run_id, 'task_id': task['task_id'], 'arm': arm, 'attempt': attempt,
        'prediction_digest': behavior['prediction_digests'][task['task_id']].get(arm, behavior['exposures']['off']),
        'prompt_sha': hashlib.sha256(task['prompt'].encode()).hexdigest(),
        'host_toolset_sha': behavior['host_toolset_sha'],
        'atlas_exposure_sha': behavior['exposures'][arm], 'domain': task['domain'],
    }
    payload = recall_campaign._validate_result(payload, expected=expected, out=dest, sessions=sessions)
    payload['result_path'] = str((dest / 'campaign-result.json').relative_to(OUT))
    (dest / 'campaign-result.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    return payload


try:
    base = atlas_eval._add_worktree(ATLAS, 'v0.4.0-beta.16', WORK / run_id / 'base', tracked)
    candidate = Path('/tmp/atlas-recall-k3-candidate-frozen')
    sources = {'base': base, 'candidate': candidate}
    for arm, source in sources.items():
        assert recall_campaign._exposure_signature(source) == behavior['exposures'][arm]
    jobs = [(task, arm, attempt) for task in tasks for arm in ('off', 'base', 'candidate') for attempt in (2, 3)]
    random.Random(run_id).shuffle(jobs)
    for task, arm, attempt in jobs:
        key = (task['task_id'], arm, attempt)
        if key in completed:
            print('reuse-result', *key, flush=True)
            continue
        dest = OUT / 'results' / task['task_id'] / arm / f'attempt-{attempt}'
        dest.mkdir(parents=True, exist_ok=True)
        if not (dest / 'state.json').is_file():
            wt = atlas_eval._add_worktree(HOST, task['parent_commit'], WORK / run_id / f'{task["task_id"]}-{arm}-{attempt}', tracked)
            try:
                if arm == 'off':
                    sanitized = recall_campaign._sanitize_off(wt, HOST, task['parent_commit'], list(sources.values()))
                    sanitized['off_commit'] = recall_campaign._commit_off(wt, task['parent_commit'])
                    ledger['off_sanitization'].append({'task_id': task['task_id'], 'attempt': attempt, **sanitized})
                    probe = invoke(['python3', '/tmp/atlas_pi_adapter_clean.py', 'probe', '--task', task['task_id'],
                                    '--arm', arm, '--prompt', task['prompt'], '--out', str(dest)], wt, dest / 'probe.log')
                    assert probe.returncode == 0, probe.stderr
                else:
                    atlas_eval._assemble_host(sources[arm], wt, no_skill=False, no_wiring=False, timeout=300)
                identity = ['--task', task['task_id'], '--arm', arm, '--run-id', run_id, '--attempt', str(attempt)]
                ran = invoke(['python3', '/tmp/atlas_pi_adapter_clean.py', 'run'] + identity + [
                    '--prompt', task['prompt'], '--out', str(dest),
                ], wt, dest / 'run.log')
                if ran.returncode:
                    raise RuntimeError(f'run failed: {task["task_id"]}/{arm}/{attempt}: {ran.stderr[-300:]}')
                print('ran', *key, flush=True)
            finally:
                removed = atlas_eval._git(HOST, 'worktree', 'remove', '--force', str(wt))
                if removed.returncode == 0 and (HOST, wt) in tracked:
                    tracked.remove((HOST, wt))
        payload = collect(task, arm, attempt, dest)
        ledger['results'].append(payload)
        completed.add(key)
        save()
        print('completed', len(completed), '/', len(jobs), flush=True)
    assert len(completed) == len(jobs)
    ledger['exit_code'] = 0
    ledger['summary'] = {
        arm: {'runs': sum(r['arm'] == arm for r in ledger['results']),
              'task_success': sum(r['task_success'] for r in ledger['results'] if r['arm'] == arm),
              'cost_usd': sum(r['usage'].get('cost_usd', 0) for r in ledger['results'] if r['arm'] == arm)}
        for arm in ('off', 'base', 'candidate')
    }
    save()
    print('DONE', len(completed), flush=True)
except Exception as exc:
    ledger['errors'].append(f'{type(exc).__name__}: {exc}')
    ledger['exit_code'] = 2
    save()
    raise
finally:
    atlas_eval._cleanup_tracked_worktrees(tracked, WORK / run_id)
