#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
MODEL_CONFIG = Path('/tmp/atlas-pi-model.json')
TASK_CONFIG = Path('/tmp/atlas-clean-tasks.json')
BEHAVIOR = Path('/tmp/atlas-clean-behavior.json')
TOOLS = 'read,bash,edit,write,grep,find,ls'


def load(path: Path, default=None):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else default


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run(argv, cwd: Path, out: Path, timeout=600):
    started = time.monotonic()
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise RuntimeError(f'command timeout after {timeout}s: {argv[0]}')
    p = subprocess.CompletedProcess(argv, proc.returncode, stdout, stderr)
    (out / (Path(argv[0]).name + '.stdout')).write_text(p.stdout or '', encoding='utf-8')
    (out / (Path(argv[0]).name + '.stderr')).write_text(p.stderr or '', encoding='utf-8')
    return p, time.monotonic() - started


def atlas_cmd(root: Path, *args):
    return [sys.executable, str(root / '.atlas/scripts/atlas_workflow.py'), '--root', str(root), *args]


def commit_install(root: Path) -> str:
    for cache in root.rglob('__pycache__'):
        if '.git' not in cache.parts:
            shutil.rmtree(cache, ignore_errors=True)
    for pyc in root.rglob('*.pyc'):
        pyc.unlink(missing_ok=True)
    added = subprocess.run(['git', 'add', '-A'], cwd=root, capture_output=True, text=True)
    if added.returncode:
        raise RuntimeError('arm setup add failed: ' + added.stderr[-500:])
    tree = subprocess.check_output(['git', 'write-tree'], cwd=root, text=True).strip()
    env = dict(os.environ, GIT_AUTHOR_DATE='2026-11-28T00:00:00+0000',
               GIT_COMMITTER_DATE='2026-11-28T00:00:00+0000')
    commit = subprocess.check_output(['git', '-c', 'user.name=Evaluation', '-c',
                                      'user.email=evaluation@localhost', 'commit-tree', tree,
                                      '-p', 'HEAD', '-m', 'evaluation arm setup'], cwd=root,
                                     env=env, text=True).strip()
    subprocess.run(['git', 'update-ref', '--no-deref', 'HEAD', commit], cwd=root, check=True)
    return commit


def prepare_atlas(root: Path, task: dict, out: Path):
    task_id = task['task_id']
    paths = ','.join(task['paths'])
    path_args = ['--paths', *task['paths']]
    effective_base = commit_install(root)
    (out / 'prepared.json').write_text(json.dumps({'effective_base': effective_base}), encoding='utf-8')
    plan, _ = run(atlas_cmd(root, 'plan', '--unit', task_id, '--requirement', task['prompt'], '--json'), root, out)
    if plan.returncode:
        raise RuntimeError('plan failed: ' + plan.stderr[-500:])
    meta_path = root / f'.atlas/tasks/{task_id}/task.json'
    meta = load(meta_path)
    meta['affected_domains'] = [task['domain']]
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    dispatch, _ = run(atlas_cmd(root, 'dispatch', '--unit', task_id, *path_args, '--json'), root, out)
    if dispatch.returncode:
        raise RuntimeError('dispatch failed: ' + dispatch.stderr[-500:])
    task_dir = root / f'.atlas/tasks/{task_id}'
    recall_file = root / '.atlas/_support/recall.py'
    if recall_file.is_file():
        sys.path.insert(0, str(root / '.atlas'))
        spec = importlib.util.spec_from_file_location('arm_recall', recall_file)
        recall = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(recall)
        recall.freeze_prediction_snapshot(root, load(meta_path), task_dir, task['paths'])
    snapshot = load(task_dir / 'prediction-snapshot.json', {}) or {}
    if not (task_dir / 'dispatch-manifest.json').is_file():
        manifest = {'schema_version': 1, 'task_id': task_id,
                    'prediction_id': snapshot.get('prediction_id'), 'scope_paths': task['paths'],
                    'aoci_candidates_2hop': [], 'cold_files': [], 'injected': {'spec_chars': 0},
                    'domains': {'declared': [task['domain']], 'union': [task['domain']]}, 'warnings': []}
        (task_dir / 'dispatch-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    impact, _ = run([sys.executable, str(root / '.atlas/scripts/impact_report.py'), '--root', str(root),
                     '--task', task_id, '--paths', paths, '--diff-base', effective_base], root, out)
    if impact.returncode:
        raise RuntimeError('impact failed: ' + (impact.stdout + impact.stderr)[-1000:])
    report = load(root / f'.atlas/tasks/{task_id}/impact.json')
    predicted = set(report.get('touched_files') or []) | set((report.get('inputs') or {}).get('paths') or [])
    for layer in report.get('layers') or []:
        predicted.update(layer.get('files') or [])
    return sha(json.dumps(sorted(predicted), ensure_ascii=False).encode()), effective_base


def pi_argv(prompt: str, root: Path, arm: str):
    cfg = load(MODEL_CONFIG)
    argv = ['pi', '--provider', cfg['provider'], '--model', cfg['model'], '--mode', 'json', '-p', '--approve',
            '--no-session', '--no-extensions', '--no-mcp', '--no-skills', '--tools', TOOLS]
    if arm in ('base', 'candidate'):
        for skill in sorted((root / '.agents/skills').glob('atlas-*')):
            if skill.is_dir():
                argv += ['--skill', str(skill)]
    argv += ['--', prompt]
    return argv


def parse_usage(text: str):
    total = cost = 0.0
    session_id = ''
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get('type') == 'session':
            session_id = event.get('id') or session_id
        message = event.get('message') or {}
        usage = message.get('usage') or {}
        total += usage.get('totalTokens') or 0
        cost += (usage.get('cost') or {}).get('total') or 0
    return session_id, int(total), cost


def copy_archive(root: Path, host_root: Path, task: dict, arm: str, out: Path):
    if arm == 'off':
        return
    task_id = task['task_id']
    src = root / f'.atlas/tasks/{task_id}'
    month = {'base': '2026-11', 'candidate': '2026-10'}[arm]
    dest = host_root / f'.atlas/tasks/archive/{month}/{task_id}'
    dest.mkdir(parents=True, exist_ok=True)
    for name in ('task.json', 'impact.json', 'dispatch-manifest.json', 'prediction-snapshot.json',
                 'impact-reconcile.json'):
        if (src / name).is_file():
            shutil.copy2(src / name, dest / name)
    report_path = dest / 'impact-reconcile.json'
    if report_path.is_file():
        report = load(report_path)
        report['task_id'] = task_id
        report['arm'] = arm
        report['closed_at'] = task.get('closed_at') or f'{month}-01T00:00:00+00:00'
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    probe = sub.add_parser('probe')
    probe.add_argument('--task')
    probe.add_argument('--arm')
    probe.add_argument('--prompt')
    probe.add_argument('--out')
    runp = sub.add_parser('run')
    for key in ('task', 'arm', 'run-id', 'attempt', 'prompt', 'out'):
        runp.add_argument('--' + key, required=True)
    collect = sub.add_parser('collect')
    for key in ('task', 'arm', 'run-id', 'attempt', 'out'):
        collect.add_argument('--' + key, required=True)
    args = ap.parse_args()
    cwd = Path.cwd()
    if args.cmd == 'probe':
        if not args.task:
            cfg = load(MODEL_CONFIG)
            p = subprocess.run(['pi', 'auth', 'check', '--provider', cfg['provider'], '--model', cfg['model'], '--json'],
                               capture_output=True, text=True)
            raise SystemExit(p.returncode)
        touches = []
        checks = ['.atlas/scripts', '.atlas/LICENSE', '.atlas/MANIFEST.json', '.agents/skills/atlas-ablate',
                  '.agents/atlas-reviewer.md', '.pi/extensions/atlas']
        touches += [p for p in checks if (cwd / p).exists()]
        for rel, needle in [('AGENTS.md', '<!-- ATLAS:START -->'), ('.gitignore', '# atlas：装配包不入库')]:
            p = cwd / rel
            if p.is_file() and needle in p.read_text(encoding='utf-8'):
                touches.append(rel)
        print(json.dumps({'atlas_touchpoints': touches}, ensure_ascii=False))
        raise SystemExit(0)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = {t['task_id']: t for t in load(TASK_CONFIG, [])}
    task = tasks[args.task]
    behavior = load(BEHAVIOR, {})
    state_path = out / 'state.json'
    if args.cmd == 'run':
        state = {'task_id': args.task, 'arm': args.arm, 'run_id': args.run_id,
                 'attempt': int(args.attempt), 'prompt': args.prompt}
        prediction_digest = behavior.get('prediction_digests', {}).get(args.arm)
        if args.arm in ('base', 'candidate'):
            prediction_digest, effective_base = prepare_atlas(cwd, task, out)
            state['prediction_digest'] = prediction_digest
            state['effective_base'] = effective_base
        else:
            state['prediction_digest'] = prediction_digest or sha(b'[]')
        argv = pi_argv(args.prompt, cwd, args.arm)
        try:
            p, wall = run(argv, cwd, out)
        except RuntimeError as exc:
            p = subprocess.CompletedProcess(argv, 124, '', str(exc))
            wall = 600
            (out / 'pi.stdout').write_text('', encoding='utf-8')
            (out / 'pi.stderr').write_text(str(exc), encoding='utf-8')
        (out / 'pi.jsonl').write_text((out / 'pi.stdout').read_text(encoding='utf-8'), encoding='utf-8')
        shutil.copy2(out / 'pi.jsonl', out / 'transcript')
        session_id, tokens, cost = parse_usage((out / 'pi.stdout').read_text(encoding='utf-8'))
        state.update({'session_id': session_id, 'wall_seconds': wall, 'pi_rc': p.returncode,
                      'tokens': tokens, 'cost_usd': cost})
        test_cmd = task.get('test_command')
        test_rc = 0
        if test_cmd:
            test, _ = run(['bash', '-lc', test_cmd], cwd, out)
            test_rc = test.returncode
        state['test_rc'] = test_rc
        diff = subprocess.run(['git', 'diff', '--binary'], cwd=cwd, capture_output=True, text=True)
        (out / 'changes.patch').write_text(diff.stdout or '', encoding='utf-8')
        if args.arm in ('base', 'candidate'):
            rec, _ = run([sys.executable, str(cwd / '.atlas/scripts/impact_reconcile.py'), '--root', str(cwd),
                          '--task', args.task, '--diff-base', state['effective_base']], cwd, out)
            state['reconcile_rc'] = rec.returncode
            host_root = Path(os.environ.get('ATLAS_HOST_ROOT', '/tmp/atlas-clean-host'))
            copy_archive(cwd, host_root, task, args.arm, out)
            task_dir = cwd / f'.atlas/tasks/{args.task}'
            for name in ('impact-reconcile.json', 'impact.json', 'dispatch-manifest.json'):
                if (task_dir / name).is_file():
                    shutil.copy2(task_dir / name, out / name)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'session_id': session_id, 'prediction_digest': state['prediction_digest']}))
        raise SystemExit(0)
    state = load(state_path)
    transcript = out / 'pi.jsonl'
    artifacts = {'transcript': sha(transcript.read_bytes()),
                 'changes.patch': sha((out / 'changes.patch').read_bytes())}
    for name in ('impact-reconcile.json', 'impact.json', 'dispatch-manifest.json'):
        if (out / name).is_file():
            artifacts[name] = sha((out / name).read_bytes())
    result = {'schema_version': 1, **state, 'domain': task['domain'],
              'prompt_sha': sha(state['prompt'].encode()),
              'host_toolset_sha': behavior['host_toolset_sha'],
              'atlas_exposure_sha': behavior['exposures'][args.arm],
              'status': 'pass' if state['pi_rc'] == 0 and state['test_rc'] == 0 else 'fail',
              'task_success': state['pi_rc'] == 0 and state['test_rc'] == 0,
              'artifacts': artifacts, 'transcript_sha': artifacts['transcript'],
              'usage': {'tokens': state['tokens'], 'cost_usd': state['cost_usd']},
              'measurements': {'escaped_defects': 0, 'false_positives': 0, 'alerts': 1,
                               'human_review_minutes': 0, 'waiver': False, 'skipped': 0}}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
