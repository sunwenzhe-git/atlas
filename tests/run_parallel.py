#!/usr/bin/env python3
"""纯标准库 LPT 并行出厂测试执行器（RFC-20261207-03）。

特性：
  1. 零第三方依赖（不要求 pytest-xdist），仅用标准库多进程调度。
  2. 不拆分子集、不设轻/重模式分叉：默认运行全量 `tests/`（先跑 `test_suite_hygiene.py`，
     再按 LPT 调度全部测试文件 / 重文件节点分片，并强制校验 `tests/` 下无未登记的未知 `.py` 文件）。
  3. 并发卫生：默认注入 `PYTHONDONTWRITEBYTECODE=1`、`-p no:cacheprovider` 与隔离的
     `ATLAS_ABLATION_HOME`，并设 `ATLAS_RUN_PARALLEL_ACTIVE=1` 重入守卫防止自测递归爆炸。
"""
from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]

# 非测试框架收集的独立脚本白名单；任何不在测试队列又不在本表的 `tests/**/*.py` 一律 fail-closed 拒绝。
NON_TEST_ALLOWLIST = frozenset({
    "tests/test_suite_hygiene.py",
    "tests/refresh_count_anchors.py",
    "tests/run_parallel.py",
    "tests/_platform.py",
})

IGNORED_DIRS = frozenset({"__pycache__", "fixtures", "ablation_corpus"})

# 实测耗时头部文件权重（秒，取自 v0.7.0-beta.13 CI full-suite-windows junit.xml Top 25，
# 并保留既有低权重快文件覆盖防字节倒挂）与节点级分片数（无状态、独立 tmp_path 夹具文件可分片拉平长尾）。
FILE_WEIGHTS: dict[str, float] = {
    "tests/test_atlas_workflow.py": 359.0,
    "tests/test_apply_record.py": 248.9,
    "tests/test_atlas_solution.py": 186.2,
    "tests/test_atlas_review.py": 117.1,
    "tests/test_bug_workflow_integration.py": 115.0,
    "tests/test_bug_backflow.py": 98.1,
    "tests/test_copy_drift.py": 80.1,
    "tests/test_fact_writeback.py": 79.0,
    "tests/test_recall_campaign.py": 76.5,
    "tests/test_atlas_eval.py": 56.2,
    "tests/test_solution_definition_contract.py": 56.2,
    "tests/test_atlas_verify_playground.py": 52.5,
    "tests/test_gen_e2e_scripts.py": 51.5,
    "tests/test_solution_e2e_view.py": 46.8,
    "tests/test_workflow_progress.py": 44.2,
    "tests/test_atlas_check.py": 41.2,
    "tests/test_install_selfcheck.py": 38.9,
    "tests/test_e2e_external_holdout.py": 38.7,
    "tests/test_solution_task.py": 30.5,
    "tests/test_guarded_continuation.py": 30.0,
    "tests/test_blind_arms.py": 23.6,
    "tests/test_guarded_continuation_p2.py": 23.5,
    "tests/test_refresh_facts.py": 23.4,
    "tests/test_ablation.py": 19.5,
    "tests/test_review_closure.py": 18.2,
    "tests/test_solution_guards.py": 18.0,
    "tests/test_atlas_verify.py": 17.7,
    "tests/test_validators.py": 6.0,
    "tests/test_e2e_console.py": 8.0,
    "tests/test_canonical_consistency.py": 8.0,
}

SHARD_COUNTS: dict[str, int] = {
    "tests/test_atlas_workflow.py": 4,
    "tests/test_apply_record.py": 4,
    "tests/test_atlas_solution.py": 2,
}

_TWO_TOKEN_PYTEST_FLAGS = frozenset({
    "-k", "-m", "-o", "-p", "-c", "-W", "--tb", "--maxfail", "--durations",
    "--junitxml", "--rootdir", "--confcutdir", "--ignore", "--deselect",
})


class ParallelRunnerError(RuntimeError):
    """发现/参数/重入守卫失败（exit 2）。"""


@dataclass(frozen=True)
class TaskItem:
    label: str
    targets: tuple[str, ...]
    weight: float


@dataclass
class TaskResult:
    label: str
    returncode: int
    duration_s: float
    stdout: str
    stderr: str
    counts: dict[str, int]


def _check_untracked_non_test_scripts(root: Path, unknown_files: list[str]) -> None:
    """守卫（M299）：任何既不进入测试队列又不在白名单中的 `.py` 文件必须显式报错阻断。"""
    if unknown_files:
        raise ParallelRunnerError(
            "发现未登记的非测试脚本（防静默漏跑阻断）："
            + ", ".join(sorted(unknown_files)))


def discover_test_files(root: Path) -> list[str]:
    """递归发现 `root/tests` 下全部测试文件，并对非测试 `.py` 执行闭集白名单校验。"""
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        raise ParallelRunnerError(f"测试目录不存在：{tests_dir}")

    test_files: list[str] = []
    unknown_non_tests: list[str] = []
    for path in sorted(tests_dir.rglob("*.py")):
        rel_parts = path.relative_to(tests_dir).parts
        if any(part in IGNORED_DIRS or part.startswith(".") for part in rel_parts):
            continue
        rel = path.relative_to(root).as_posix()
        if rel in NON_TEST_ALLOWLIST:
            continue
        if path.name.startswith("test_") or path.name.endswith("_test.py"):
            test_files.append(rel)
        else:
            unknown_non_tests.append(rel)

    _check_untracked_non_test_scripts(root, unknown_non_tests)
    if not test_files:
        raise ParallelRunnerError(f"在 {tests_dir} 下未发现任何测试文件")
    return test_files


def _worker_env(ablation_home: str | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["ATLAS_RUN_PARALLEL_ACTIVE"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if ablation_home and "ATLAS_ABLATION_HOME" not in env:
        env["ATLAS_ABLATION_HOME"] = ablation_home
    return env


def _collect_nodeids(root: Path, rel: str, env: dict[str, str]) -> list[str]:
    cmd = [sys.executable, "-m", "pytest", rel, "--collect-only", "-q", "-p", "no:cacheprovider"]
    proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    if proc.returncode != 0:
        raise ParallelRunnerError(
            f"收集 {rel} 节点失败 (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}")
    prefix = f"{rel}::"
    nodes = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip().startswith(prefix)]
    if not nodes:
        raise ParallelRunnerError(f"收集 {rel} 未发现任何测试用例节点")
    return nodes


def _build_tasks(
    root: Path,
    selected_files: list[str],
    *,
    workers: int,
    shard: bool,
    explicit_nodeids: list[str],
    has_filter: bool,
    env: dict[str, str],
) -> list[TaskItem]:
    if explicit_nodeids and not selected_files:
        return [TaskItem(label=nid, targets=(nid,), weight=10.0) for nid in explicit_nodeids]

    tasks: list[TaskItem] = []
    for rel in selected_files:
        weight = FILE_WEIGHTS.get(
            rel, min(15.0, max(1.0, (root / rel).stat().st_size / 2048.0))
        )
        k = SHARD_COUNTS.get(rel, 1) if (shard and workers >= 4 and not has_filter) else 1
        if k > 1:
            nodes = _collect_nodeids(root, rel, env)
            k = min(k, len(nodes))
            if k > 1:
                chunks = [nodes[i::k] for i in range(k)]
                for idx, chunk in enumerate(chunks, 1):
                    tasks.append(TaskItem(
                        label=f"{rel} [shard {idx}/{k}]",
                        targets=tuple(chunk),
                        weight=weight / k,
                    ))
                continue
        tasks.append(TaskItem(label=rel, targets=(rel,), weight=weight))

    for nid in explicit_nodeids:
        tasks.append(TaskItem(label=nid, targets=(nid,), weight=10.0))

    # LPT：按预估耗时降序排列，减少长尾阻塞
    tasks.sort(key=lambda item: (-item.weight, item.label))
    return tasks


def parse_pytest_summary(output: str) -> dict[str, int]:
    """解析测试框架汇总行，先剥除 `subtests passed` 避免与 `passed` 重叠计数。"""
    counts = {
        "passed": 0, "skipped": 0, "subtests_passed": 0,
        "failed": 0, "errors": 0, "xfailed": 0, "xpassed": 0,
    }
    lines = [ln.strip() for ln in (output or "").splitlines() if ln.strip()]
    summary = ""
    for ln in reversed(lines):
        if re.search(r"\b(?:passed|failed|skipped|error|errors|xfailed|xpassed|no tests ran)\b", ln):
            summary = ln
            break
    if not summary:
        return counts

    m_sub = re.search(r"(\d+)\s+subtests?\s+passed\b", summary)
    if m_sub:
        counts["subtests_passed"] = int(m_sub.group(1))
        summary = summary[:m_sub.start()] + " " + summary[m_sub.end():]

    for key, pat in (
        ("passed", r"(\d+)\s+passed\b"),
        ("skipped", r"(\d+)\s+skipped\b"),
        ("failed", r"(\d+)\s+failed\b"),
        ("errors", r"(\d+)\s+errors?\b"),
        ("xfailed", r"(\d+)\s+xfailed\b"),
        ("xpassed", r"(\d+)\s+xpassed\b"),
    ):
        m = re.search(pat, summary)
        if m:
            counts[key] = int(m.group(1))
    return counts


def _split_passthrough(raw_args: list[str], root: Path, all_files: list[str]) -> tuple[list[str], list[str], list[str]]:
    """分离显式测试路径/节点与透传 pytest 参数。"""
    selected: list[str] = []
    nodeids: list[str] = []
    flags: list[str] = []
    all_set = set(all_files)
    i = 0
    saw_double_dash = False
    while i < len(raw_args):
        tok = raw_args[i]
        if tok == "--" and not saw_double_dash:
            saw_double_dash = True
            i += 1
            continue
        if not saw_double_dash and tok.startswith("-"):
            flags.append(tok)
            if tok in _TWO_TOKEN_PYTEST_FLAGS and i + 1 < len(raw_args):
                flags.append(raw_args[i + 1])
                i += 2
            else:
                i += 1
            continue
        if not saw_double_dash:
            norm = tok.replace("\\", "/")
            if "::" in norm:
                file_part = norm.split("::", 1)[0]
                if not (root / file_part).is_file():
                    raise ParallelRunnerError(f"指定的测试节点文件不存在：{tok}")
                nodeids.append(norm)
                i += 1
                continue
            cand = Path(norm)
            if not cand.is_absolute():
                rel = norm.lstrip("./")
            else:
                try:
                    rel = cand.resolve().relative_to(root.resolve()).as_posix()
                except ValueError as exc:
                    raise ParallelRunnerError(f"测试路径超出项目根：{tok}") from exc
            if rel in all_set:
                selected.append(rel)
                i += 1
                continue
            if (root / rel).is_dir():
                prefix = rel.rstrip("/") + "/"
                matched = [f for f in all_files if f.startswith(prefix)]
                if not matched:
                    raise ParallelRunnerError(f"目录 {tok} 下无匹配测试文件")
                selected.extend(matched)
                i += 1
                continue
            if (root / rel).is_file():
                selected.append(rel)
                i += 1
                continue
            raise ParallelRunnerError(f"指定的测试路径不存在：{tok}")
        flags.append(tok)
        i += 1

    if selected:
        selected = sorted(set(selected))
    return selected, nodeids, flags


def _run_hygiene(root: Path, env: dict[str, str]) -> int:
    hygiene = root / "tests" / "test_suite_hygiene.py"
    if not hygiene.is_file():
        return 0
    proc = subprocess.run([sys.executable, str(hygiene)], cwd=str(root),
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    if proc.returncode != 0:
        print("=== FAIL: tests/test_suite_hygiene.py ===", file=sys.stderr)
        if proc.stdout:
            print(proc.stdout.rstrip(), file=sys.stderr)
        if proc.stderr:
            print(proc.stderr.rstrip(), file=sys.stderr)
    return proc.returncode


def _run_task(root: Path, task: TaskItem, flags: list[str], env: dict[str, str]) -> TaskResult:
    cmd = [sys.executable, "-m", "pytest", *task.targets, "-q", "-p", "no:cacheprovider", *flags]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)
    dt = time.perf_counter() - t0
    counts = parse_pytest_summary((proc.stdout or "") + "\n" + (proc.stderr or ""))
    return TaskResult(
        label=task.label,
        returncode=proc.returncode,
        duration_s=dt,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
        counts=counts,
    )


def _has_filter_flag(flags: list[str], nodeids: list[str]) -> bool:
    if nodeids:
        return True
    return any(
        f == "-k" or f.startswith("-k") or f == "-m" or f.startswith("-m")
        for f in flags
    )


def run_suite(
    root: Path,
    *,
    workers: int,
    shard: bool = True,
    raw_passthrough: list[str] | None = None,
    list_only: bool = False,
) -> int:
    """运行并行测试套并返回进程退出码（0=全绿；1=用例/门失败；2=调用/发现错误）。"""
    root = root.resolve()
    if os.environ.get("ATLAS_RUN_PARALLEL_ACTIVE") == "1" and root == PKG_ROOT.resolve():
        raise ParallelRunnerError(
            "检测到嵌套自举调用（ATLAS_RUN_PARALLEL_ACTIVE=1 且 --root 指向当前源包）；"
            "单测请使用隔离 tmp_path 目录")

    all_files = discover_test_files(root)
    selected, nodeids, flags = _split_passthrough(raw_passthrough or [], root, all_files)
    is_full_run = not selected and not nodeids and not _has_filter_flag(flags, nodeids)
    targets = selected if (selected or nodeids) else all_files

    with tempfile.TemporaryDirectory(prefix="atlas-test-ablation-") as ab_home:
        env = _worker_env(ab_home)
        has_filter = _has_filter_flag(flags, nodeids)
        tasks = _build_tasks(
            root, targets, workers=workers, shard=shard,
            explicit_nodeids=nodeids, has_filter=has_filter, env=env,
        )

        if list_only:
            for t in tasks:
                print(f"{t.weight:6.1f}  {t.label}  ({len(t.targets)} targets)")
            return 0

        if is_full_run:
            h_rc = _run_hygiene(root, env)
            if h_rc != 0:
                return h_rc

        t0 = time.perf_counter()
        results: list[TaskResult] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for res in pool.map(lambda t: _run_task(root, t, flags, env), tasks):
                results.append(res)
        wall = time.perf_counter() - t0

    totals = {
        "passed": 0, "skipped": 0, "subtests_passed": 0,
        "failed": 0, "errors": 0, "xfailed": 0, "xpassed": 0,
    }
    failed_tasks: list[TaskResult] = []
    ok_zero_count = 0
    for res in results:
        for k in totals:
            totals[k] += res.counts.get(k, 0)
        if res.returncode == 0:
            ok_zero_count += 1
        elif has_filter and res.returncode == 5:
            continue
        else:
            failed_tasks.append(res)

    for res in failed_tasks:
        print(f"\n=== FAIL ({res.returncode}, {res.duration_s:.2f}s): {res.label} ===")
        if res.stdout.strip():
            print(res.stdout.rstrip())
        if res.stderr.strip():
            print(res.stderr.rstrip(), file=sys.stderr)

    # 全量/筛选下若出现任何失败任务，或筛选模式全部空命中（0 通过且 0 跳过），必判非零（M299）
    empty_filtered_run = has_filter and not failed_tasks and (
        ok_zero_count == 0 or (totals["passed"] + totals["skipped"] + totals["xfailed"] == 0)
    )
    overall_rc = 1 if (failed_tasks or empty_filtered_run) else 0

    failed_names = ", ".join(r.label for r in failed_tasks) if failed_tasks else (
        "no tests ran" if empty_filtered_run else "none"
    )
    print(
        f"Parallel summary: workers={workers} tasks={len(results)} wall={wall:.2f}s\n"
        f"Totals: {totals['passed']} passed, {totals['skipped']} skipped, "
        f"{totals['subtests_passed']} subtests passed, {totals['failed']} failed, "
        f"{totals['errors']} errors\n"
        f"FAILED_FILES: {failed_names}"
    )
    return overall_rc


def resolve_worker_count(requested: int | None = None, *, os_name: str = os.name, cpu_count: int | None = None) -> int:
    """计算跨平台默认/上限并发 worker 数：Windows 上限 min(4, cpu_count)。"""
    cpus = max(1, cpu_count if cpu_count is not None else (os.cpu_count() or 4))
    cap = min(4, cpus) if os_name == "nt" else min(8, cpus)
    if requested is None:
        return cap
    return min(requested, cap) if os_name == "nt" else requested


def main(argv: list[str] | None = None) -> int:
    env_workers = os.environ.get("ATLAS_TEST_WORKERS")
    default_workers = resolve_worker_count(int(env_workers) if env_workers else None)
    ap = argparse.ArgumentParser(description=__doc__, add_help=True)
    ap.add_argument("--root", default=str(PKG_ROOT), help="Atlas 源包根目录（默认当前仓）")
    ap.add_argument("--workers", type=int, default=default_workers, help="并发 worker 数")
    ap.add_argument("--no-shard", action="store_true", help="禁用重文件节点分片，按文件调度")
    ap.add_argument("--list", action="store_true", help="仅列出调度队列，不执行")
    args, remainder = ap.parse_known_intermixed_args(argv)

    if args.workers < 1:
        print("ERROR: --workers 必须 >= 1", file=sys.stderr)
        return 2
    effective_workers = resolve_worker_count(args.workers)
    try:
        return run_suite(
            Path(args.root),
            workers=effective_workers,
            shard=not args.no_shard,
            raw_passthrough=remainder,
            list_only=args.list,
        )
    except ParallelRunnerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
