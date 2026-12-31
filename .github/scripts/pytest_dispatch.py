#!/usr/bin/env python3
"""Cross-platform CI pytest dispatcher, input validator, and skip-audit runner."""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = Path(__file__).resolve().parent
for _p in (str(PKG_ROOT), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pytest  # noqa: E402
from _support.win_compat import split_command  # noqa: E402
from skip_audit_plugin import SkipAuditPlugin  # noqa: E402

VALID_ENV_LABELS = (
    "ubuntu-posix",
    "macos",
    "windows-git-bash",
    "windows-native",
)
FIXED_SKIP_KINDS = frozenset({
    "platform_exclusive",
    "capability_missing",
    "dependency_missing",
})
VALID_SKIP_KINDS = FIXED_SKIP_KINDS | frozenset({"runtime_guard"})
SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
ZERO_SHA = "0" * 40
MAX_SMOKE_NODES = 400

ALLOWED_ZERO_ARG_FLAGS = frozenset({"-q", "-x"})
ALLOWED_VALUE_FLAGS = frozenset({"-k", "-m", "--tb", "--maxfail", "--durations"})
FORBIDDEN_FLAGS = frozenset({
    "--ignore",
    "--ignore-glob",
    "--deselect",
    "-p",
    "-c",
    "-o",
    "--rootdir",
    "--basetemp",
    "--confcutdir",
    "--junitxml",
    "--override-ini",
})


class DispatchError(ValueError):
    """Fail-closed error for invalid dispatch inputs or audit failures."""


def _norm_rel(path_str: str) -> str:
    """只把路径段的分隔符归一为 POSIX；nodeid 参数段保留原样（禁整串反斜杠替换）。"""
    if "::" in path_str:
        path_part, node_part = path_str.split("::", 1)
        return path_part.replace("\\", "/") + "::" + node_part
    return path_str.replace("\\", "/")


def _validate_test_target(raw: str, root: Path, *, verify_nodeid: bool = True) -> str:
    norm = _norm_rel(raw.strip())
    if not norm:
        raise DispatchError("空测试路径")
    if "\0" in norm:
        raise DispatchError("测试路径含空字符")
    if "::" in norm:
        file_part, node_part = norm.split("::", 1)
        if not node_part:
            raise DispatchError(f"测试节点后缀为空：{raw!r}")
    else:
        file_part, node_part = norm, ""

    # Reject Windows drive letters, UNC paths, leading slashes, or parent traversal.
    if file_part.startswith("/") or re.match(r"^[A-Za-z]:", file_part):
        raise DispatchError(f"拒绝绝对路径：{raw!r}")
    parts = [p for p in file_part.split("/") if p]
    if ".." in parts or parts[0:1] != ["tests"]:
        raise DispatchError(f"测试路径必须位于 tests/ 下且不得含 ..：{raw!r}")

    tests_root = (root / "tests").resolve()
    candidate = root / Path(*parts)
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise DispatchError(f"测试文件不存在或不可解析：{raw!r} ({exc})") from exc

    if not resolved.is_relative_to(tests_root):
        raise DispatchError(f"测试路径逃逸 tests/（symlink 逃逸拒绝）：{raw!r}")
    if not resolved.is_file():
        raise DispatchError(f"测试目标不是文件：{raw!r}")
    if not resolved.name.startswith("test_") or resolved.suffix != ".py":
        raise DispatchError(f"测试目标必须匹配 tests/test_*.py：{raw!r}")

    rel_posix = resolved.relative_to(root.resolve()).as_posix()
    normalized = f"{rel_posix}::{node_part}" if node_part else rel_posix

    if node_part and verify_nodeid:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", normalized],
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            detail = (proc.stdout + "\n" + proc.stderr).strip()
            raise DispatchError(f"指定测试节点不存在或收集失败：{normalized}\n{detail}")
    return normalized


def _validate_flag_value(flag: str, value: str) -> None:
    if not value:
        raise DispatchError(f"参数 {flag} 缺少值")
    if flag == "--tb" and value not in ("short", "line"):
        raise DispatchError(f"--tb 只允许 short|line，收到：{value!r}")
    if flag in ("--maxfail", "--durations") and not re.fullmatch(r"\d+", value):
        raise DispatchError(f"{flag} 需要非负整数，收到：{value!r}")


def parse_pytest_expr(expr: str, root: Path, *, verify_nodeid: bool = True) -> list[str]:
    """Parse and validate a user-supplied pytest expression against strict whitelists."""
    raw = (expr or "").strip()
    if not raw:
        return []
    try:
        tokens = split_command(raw)
    except Exception as exc:
        raise DispatchError(f"pytest 参数解析失败：{exc}") from exc

    parsed: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "--":
            raise DispatchError("不允许使用 `--` 透传未审计参数")
        if tok.startswith("-"):
            flag_name, eq, eq_val = tok.partition("=")
            if flag_name in FORBIDDEN_FLAGS:
                raise DispatchError(f"拒绝危险旗标：{flag_name}")
            if flag_name in ALLOWED_ZERO_ARG_FLAGS and not eq:
                parsed.append(flag_name)
                i += 1
                continue
            if flag_name in ALLOWED_VALUE_FLAGS:
                if eq:
                    _validate_flag_value(flag_name, eq_val)
                    parsed.append(f"{flag_name}={eq_val}")
                    i += 1
                else:
                    if i + 1 >= len(tokens):
                        raise DispatchError(f"参数 {flag_name} 缺少值")
                    val = tokens[i + 1]
                    _validate_flag_value(flag_name, val)
                    parsed.extend([flag_name, val])
                    i += 2
                continue
            raise DispatchError(f"不在白名单内的旗标：{tok!r}")

        parsed.append(_validate_test_target(tok, root, verify_nodeid=verify_nodeid))
        i += 1

    if not any(not t.startswith("-") for t in parsed):
        raise DispatchError("自定义 pytest 参数必须至少包含一个 tests/test_*.py 目标")
    return parsed


def load_smoke_list(path: Path, root: Path) -> list[str]:
    """Load and validate tests/ci_smoke.list entries."""
    if not path.is_file():
        raise DispatchError(f"smoke 清单不存在：{path}")
    targets: list[str] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            targets.append(_validate_test_target(stripped, root, verify_nodeid=False))
        except DispatchError as exc:
            raise DispatchError(f"{path}:{lineno}: {exc}") from exc
    if not targets:
        raise DispatchError(f"smoke 清单为空：{path}")
    return targets


def count_collected(targets: list[str], root: Path) -> list[str]:
    """Run pytest --collect-only -q and return normalized collected nodeids."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *targets, "--collect-only", "-q", "-p", "no:cacheprovider"],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise DispatchError(
            f"pytest --collect-only 失败 (exit {proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
        )
    nodes = [
        _norm_rel(ln.strip())
        for ln in proc.stdout.splitlines()
        if "::" in ln and not ln.startswith(" ")
    ]
    return nodes


def _run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    except OSError as exc:
        raise DispatchError(f"git 调用失败：{exc}") from exc


def _validate_git_changed_path(raw: str) -> str:
    if not raw:
        raise DispatchError("git 变更路径为空")
    if "\0" in raw:
        raise DispatchError(f"git 变更路径含空字符：{raw!r}")
    norm = raw.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        raise DispatchError(f"git 变更路径为绝对路径或盘符：{raw!r}")
    if any(part == ".." for part in norm.split("/")):
        raise DispatchError(f"git 变更路径含父级穿越：{raw!r}")
    return norm


def _is_changed_test_path(norm: str) -> bool:
    parts = norm.split("/")
    return (
        len(parts) >= 2 and parts[0] == "tests"
        and parts[-1].startswith("test_") and parts[-1].endswith(".py")
    )


def _validate_changed_test_file(root: Path, norm: str) -> str:
    candidate = root / Path(*norm.split("/"))
    try:
        st = candidate.lstat()
    except OSError as exc:
        raise DispatchError(f"变更测试目标不存在或不可解析：{norm!r} ({exc})") from exc
    if stat.S_ISLNK(st.st_mode):
        raise DispatchError(f"变更测试目标为符号链接（拒绝）：{norm!r}")
    if not stat.S_ISREG(st.st_mode):
        raise DispatchError(f"变更测试目标不是普通文件（异常类型变化）：{norm!r}")
    return _validate_test_target(norm, root, verify_nodeid=False)


def _select_test_targets(root: Path, paths: list[str]) -> list[str]:
    targets: set[str] = set()
    for raw in paths:
        norm = _validate_git_changed_path(raw)
        if not _is_changed_test_path(norm):
            continue
        targets.add(_validate_changed_test_file(root, norm))
    return sorted(targets)


def _discover_head_test_files(root: Path) -> list[str]:
    proc = _run_git(root, ["ls-tree", "-rz", "--name-only", "HEAD", "--", "tests/"])
    if proc.returncode != 0:
        detail = (proc.stdout + proc.stderr).strip()
        raise DispatchError(f"git ls-tree 失败 (exit {proc.returncode})：{detail}")
    paths = [p for p in proc.stdout.split("\0") if p]
    return _select_test_targets(root, paths)


def _smoke_whole_file_targets(smoke_path: Path, root: Path) -> set[str]:
    if not smoke_path.is_file():
        return set()
    return {t for t in load_smoke_list(smoke_path, root) if "::" not in t}


def _changed_test_targets(root: Path, base: str) -> list[str]:
    proc = _run_git(
        root,
        ["diff", "--name-only", "-z", "--diff-filter=ACMRT",
         "--find-renames", base, "HEAD", "--"],
    )
    if proc.returncode != 0:
        detail = (proc.stdout + proc.stderr).strip()
        raise DispatchError(f"git diff 失败 (exit {proc.returncode})：{detail}")
    paths = [p for p in proc.stdout.split("\0") if p]
    return _select_test_targets(root, paths)


def _validated_sha(env: dict[str, str], key: str, label: str) -> str:
    raw = (env.get(key) or "").strip()
    if not raw:
        raise DispatchError(f"{label} 缺少环境变量 {key}")
    if not SHA40_RE.fullmatch(raw):
        raise DispatchError(f"{label} 必须为完整 40 位十六进制 SHA，收到：{raw!r}")
    return raw.lower()


def _resolve_changed_base(root: Path, env: dict[str, str]) -> tuple[str, str | None, str | None]:
    event_name = (env.get("GITHUB_EVENT_NAME") or "").strip()
    if event_name == "push":
        base = _validated_sha(env, "GITHUB_EVENT_BEFORE", "push before")
        if base == ZERO_SHA:
            return base, None, "push 首推 before 全零，退回 HEAD 下全部合格测试"
    elif event_name == "pull_request":
        base = _validated_sha(env, "GITHUB_PR_BASE_SHA", "pull_request base.sha")
        if base == ZERO_SHA:
            raise DispatchError("pull_request base.sha 不得为全零")
    else:
        raise DispatchError(f"changed-tests 仅支持 push/pull_request 事件，收到：{event_name!r}")
    # 缺少对象或 push 改写历史时保守全选；Git 自身故障不能伪装成缺基点。
    lookup = _run_git(root, ["rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"])
    if lookup.returncode == 1:
        return base, None, f"{event_name} 旧基点不可达（{base}），退回 HEAD 下全部合格测试"
    if lookup.returncode:
        raise DispatchError(f"git rev-parse 失败：{lookup.stderr.strip()}")
    mb = _run_git(root, ["merge-base", base, "HEAD"])
    if mb.returncode == 1:
        return base, None, (
            f"{event_name} 基点与 HEAD 无 merge-base（{base}），退回 HEAD 下全部合格测试"
        )
    if mb.returncode != 0:
        detail = (mb.stdout + mb.stderr).strip()
        raise DispatchError(f"git merge-base 失败 (exit {mb.returncode})：{detail}")
    merge_base = mb.stdout.strip().lower()
    if not SHA40_RE.fullmatch(merge_base):
        raise DispatchError(f"git merge-base 返回非法 SHA：{merge_base!r}")
    if event_name == "push" and merge_base != base:
        return base, None, f"push 旧基点不在 HEAD 祖先链（{base}），退回 HEAD 下全部合格测试"
    return base, merge_base, None


def select_changed_tests(root: Path, env: dict[str, str], *, smoke_list: Path | None = None) -> dict:
    root = root.resolve()
    head = _run_git(root, ["rev-parse", "--verify", "HEAD"])
    head_sha = head.stdout.strip().lower()
    if head.returncode != 0 or not SHA40_RE.fullmatch(head_sha):
        detail = (head.stdout + head.stderr).strip()
        raise DispatchError(f"git 调用失败（无法解析 HEAD）：{detail}")
    event_name = (env.get("GITHUB_EVENT_NAME") or "").strip()
    requested_base, diff_base, fallback_reason = _resolve_changed_base(root, env)
    if fallback_reason:
        candidates = _discover_head_test_files(root)
    else:
        assert diff_base is not None
        candidates = _changed_test_targets(root, diff_base)
    smoke_path = smoke_list if smoke_list is not None else (root / "tests" / "ci_smoke.list")
    whole_smoke = _smoke_whole_file_targets(smoke_path, root)
    return {
        "event": event_name,
        "base": requested_base,
        "diff_base": diff_base,
        "fallback_reason": fallback_reason,
        "files": [f for f in candidates if f not in whole_smoke],
        "deduped_files": [f for f in candidates if f in whole_smoke],
    }

def check_smoke_list_budget(path: Path, root: Path, *, max_nodes: int = MAX_SMOKE_NODES) -> tuple[list[str], list[str]]:
    targets = load_smoke_list(path, root)
    nodes = count_collected(targets, root)
    if not nodes:
        raise DispatchError(f"smoke 清单未收集到任何测试节点：{path}")
    if len(nodes) > max_nodes:
        raise DispatchError(
            f"smoke 清单节点数超限：{len(nodes)} > {max_nodes}（{path}）"
        )
    return targets, nodes


def validate_manifest_complete(manifest_path: Path) -> dict:
    """Validate that tests/platform_skips.json has complete partition, baselines, and entries."""
    if not manifest_path.is_file():
        raise DispatchError("normal mode requires complete tests/platform_skips.json baselines")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DispatchError(
            f"normal mode requires complete tests/platform_skips.json baselines ({exc})"
        ) from exc
    if not isinstance(data, dict):
        raise DispatchError("normal mode requires complete tests/platform_skips.json baselines")
    for req_key in ("product_path_modules", "non_product_modules", "core_product_modules", "baselines", "entries"):
        if req_key not in data:
            raise DispatchError("normal mode requires complete tests/platform_skips.json baselines")
    baselines = data.get("baselines")
    if not isinstance(baselines, dict) or set(baselines) != set(VALID_ENV_LABELS):
        raise DispatchError("normal mode requires complete tests/platform_skips.json baselines")
    for env in VALID_ENV_LABELS:
        entry = baselines.get(env)
        if not isinstance(entry, dict) or "collected" not in entry or "accepted_skips" not in entry:
            raise DispatchError("normal mode requires complete tests/platform_skips.json baselines")
    if not isinstance(data.get("entries"), list):
        raise DispatchError("normal mode requires complete tests/platform_skips.json baselines")
    return data


def validate_inputs(
    env: dict[str, str],
    root: Path,
    *,
    check_head: bool = False,
    verify_nodeid: bool = True,
) -> dict:
    """Validate workflow_dispatch / CI inputs fail-closed."""
    event_name = (env.get("GITHUB_EVENT_NAME") or "").strip()
    baseline_mode = (env.get("INPUT_BASELINE_MODE") or "normal").strip()
    if baseline_mode not in ("normal", "raw"):
        raise DispatchError(f"非法 baseline_mode={baseline_mode!r}")

    expected_sha = (env.get("INPUT_EXPECTED_HEAD_SHA") or "").strip()
    if expected_sha:
        if not SHA40_RE.fullmatch(expected_sha):
            raise DispatchError(
                f"expected_head_sha 必须为完整 40 位十六进制 SHA，收到：{expected_sha!r}"
            )
        if check_head:
            head_proc = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            actual_head = head_proc.stdout.strip().lower()
            if head_proc.returncode != 0 or actual_head != expected_sha.lower():
                raise DispatchError(
                    f"HEAD SHA 不匹配：实际 {actual_head or '?'} != expected_head_sha {expected_sha.lower()}"
                )

    if baseline_mode == "normal":
        validate_manifest_complete(root / "tests" / "platform_skips.json")

    windows_track = (env.get("INPUT_WINDOWS_TRACK") or "").strip()
    full_suite = (env.get("INPUT_FULL_SUITE") or "").strip()
    windows_pytest = (env.get("INPUT_WINDOWS_PYTEST") or "").strip()
    macos_pytest = (env.get("INPUT_MACOS_PYTEST") or "").strip()
    posix_pytest = (env.get("INPUT_POSIX_PYTEST") or "").strip()

    if event_name == "workflow_dispatch":
        windows_track = windows_track or "native"
        full_suite = full_suite or "false"
        if windows_track not in ("native", "git-bash", "both"):
            raise DispatchError(f"非法 windows_track={windows_track!r}")
        if full_suite not in ("false", "true"):
            raise DispatchError(f"非法 full_suite={full_suite!r}")
        if full_suite == "true":
            if windows_track != "both":
                raise DispatchError("full_suite=true 时要求 windows_track=both")
            if windows_pytest or macos_pytest or posix_pytest:
                raise DispatchError("full_suite=true 时不允许非空 *_pytest 输入")
    else:
        if windows_track and windows_track not in ("native", "git-bash", "both"):
            raise DispatchError(f"非法 windows_track={windows_track!r}")
        if full_suite and full_suite not in ("false", "true"):
            raise DispatchError(f"非法 full_suite={full_suite!r}")

    active_env = (env.get("ATLAS_TEST_ENV") or "").strip()
    parse_targets: dict[str, str] = {}
    if not active_env or active_env in ("windows-native", "windows-git-bash"):
        parse_targets["windows_pytest"] = windows_pytest
    if not active_env or active_env == "macos":
        parse_targets["macos_pytest"] = macos_pytest
    if not active_env or active_env == "ubuntu-posix":
        parse_targets["posix_pytest"] = posix_pytest

    parsed_exprs = {
        key: parse_pytest_expr(val, root, verify_nodeid=verify_nodeid)
        for key, val in parse_targets.items()
    }
    return {
        "event_name": event_name,
        "baseline_mode": baseline_mode,
        "windows_track": windows_track or "native",
        "full_suite": full_suite == "true",
        "expected_head_sha": expected_sha.lower(),
        "parsed": parsed_exprs,
    }


def _load_collected_from_file(path: Path) -> tuple[set[str], set[str]]:
    if path.suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        nodes = {_norm_rel(n) for n in (data.get("nodes") or [])}
        col_skips = {
            _norm_rel(item["module"] if isinstance(item, dict) else str(item))
            for item in (data.get("collection_skipped_modules") or [])
        }
        return nodes, col_skips
    lines = [_norm_rel(ln.strip()) for ln in path.read_text(encoding="utf-8").splitlines()]
    nodes = {ln for ln in lines if "::" in ln and not ln.startswith(" ")}
    return nodes, set()


def _expand_fixed_entries(
    manifest: dict,
    env_label: str,
    collected_nodes: set[str],
    collection_skipped_modules: set[str],
) -> tuple[set[str], dict[str, dict]]:
    fixed_expected: set[str] = set()
    runtime_guards: dict[str, dict] = {}
    for entry in manifest.get("entries") or []:
        node = _norm_rel(str(entry.get("node") or "").strip())
        kind = str(entry.get("kind") or "").strip()
        expected_on = list(entry.get("expected_on") or [])
        if kind == "runtime_guard":
            runtime_guards[node] = entry
            continue
        if kind not in FIXED_SKIP_KINDS:
            raise DispatchError(f"未知 skip kind：{kind!r}")
        if env_label not in expected_on:
            continue
        if "::" in node:
            fixed_expected.add(node)
        else:
            prefix = f"{node}::"
            matched = {n for n in collected_nodes if n.startswith(prefix)}
            if matched:
                fixed_expected.update(matched)
            elif node in collection_skipped_modules:
                fixed_expected.add(f"{node}::<collection-skip>")
    return fixed_expected, runtime_guards


def audit_check(
    *,
    env_label: str,
    audit_data: dict,
    manifest: dict,
    mode: str = "full",
    collected_override: Path | None = None,
) -> tuple[bool, list[str]]:
    """Verify runtime skip-audit.json against tests/platform_skips.json."""
    if env_label not in VALID_ENV_LABELS:
        return False, [f"未知 env_label={env_label!r}"]
    errors: list[str] = []

    empty_reasons = audit_data.get("empty_reasons") or []
    if empty_reasons:
        errors.append(f"存在空 skip reason：{empty_reasons[:10]}")

    run_collected = {_norm_rel(n) for n in (audit_data.get("collected_nodes") or [])}
    run_col_skips = {
        _norm_rel(item["module"])
        for item in (audit_data.get("collection_skips") or [])
        if isinstance(item, dict) and item.get("module")
    }
    if collected_override is not None:
        ref_collected, ref_col_skips = _load_collected_from_file(collected_override)
    else:
        ref_collected, ref_col_skips = run_collected, run_col_skips

    fixed_expected, runtime_guards = _expand_fixed_entries(
        manifest, env_label, ref_collected, ref_col_skips
    )
    if mode != "full":
        run_modules = {n.split("::", 1)[0] for n in run_collected} | run_col_skips
        fixed_expected = {
            n for n in fixed_expected
            if (n in run_collected)
            or (n.endswith("::<collection-skip>") and n.split("::", 1)[0] in run_modules)
        }

    actual_skipped = {_norm_rel(n) for n in (audit_data.get("skipped_nodes") or [])}
    triggered_guards: set[str] = set()
    for node in sorted(actual_skipped):
        if node in fixed_expected:
            continue
        mod = node.split("::", 1)[0]
        guard_entry = runtime_guards.get(node) or runtime_guards.get(mod)
        if guard_entry is None:
            errors.append(f"未登记的 skipped 节点：{node}")
            continue
        if env_label not in (guard_entry.get("expected_on") or []):
            errors.append(f"runtime_guard {node} 未授权在 {env_label} 跳过")
            continue
        triggered_guards.add(node)

    missing_fixed = sorted(fixed_expected - actual_skipped)
    if missing_fixed:
        errors.append(f"应跳过但未跳过的 fixed 节点：{missing_fixed[:10]}")

    if mode == "full":
        for mod in manifest.get("product_path_modules") or []:
            mod_norm = _norm_rel(mod)
            mod_nodes = {n for n in run_collected if n.startswith(f"{mod_norm}::")}
            if f"{mod_norm}::<collection-skip>" in actual_skipped:
                errors.append(f"产品路径模块在收集阶段整模块被跳过：{mod_norm}")
                continue
            if mod_nodes and mod_nodes.issubset(actual_skipped):
                errors.append(f"产品路径模块全部 collected 节点均被跳过：{mod_norm}")

    for core_mod in manifest.get("core_product_modules") or []:
        core_norm = _norm_rel(core_mod)
        core_skips = [
            n for n in actual_skipped
            if n == f"{core_norm}::<collection-skip>" or n.startswith(f"{core_norm}::")
        ]
        if core_skips:
            errors.append(f"核心产品模块禁止 skip，实跳 {len(core_skips)} 个：{core_skips[:5]}")

    return not errors, errors


def _current_head_sha(root: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.stdout.strip().lower() if proc.returncode == 0 else ""


def _parse_junit_counts(junit_path: Path) -> dict[str, int]:
    if not junit_path.is_file():
        return {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "exists": 0}
    tree = ET.parse(junit_path)
    root_el = tree.getroot()
    suites = [root_el] if root_el.tag == "testsuite" else list(root_el.findall("testsuite"))
    tests = sum(int(s.attrib.get("tests", 0)) for s in suites)
    failures = sum(int(s.attrib.get("failures", 0)) for s in suites)
    errors = sum(int(s.attrib.get("errors", 0)) for s in suites)
    skipped = sum(int(s.attrib.get("skipped", 0)) for s in suites)
    return {"tests": tests, "failures": failures, "errors": errors, "skipped": skipped, "exists": 1}


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".marker-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _marker_filename(mode: str, head_sha: str) -> str:
    prefix = "full-suite" if mode == "full" else mode
    return f"{prefix}-ok-{head_sha}.json"


def _discover_full_test_files(root: Path) -> list[str]:
    """full 分片单元 = tests/test_*.py（当前仓测试文件全平铺在该目录）。"""
    files = sorted(p.relative_to(root).as_posix()
                   for p in (root / "tests").glob("test_*.py"))
    if not files:
        raise DispatchError(f"full 分片找不到测试文件：{root / 'tests' / 'test_*.py'}")
    return files


# 实测耗时权重（秒，取自 v0.7.0-beta.13 CI full-suite-windows junit.xml Top 25，
# 保留低权重快文件覆盖防字节倒挂；与 tests/run_parallel.py 故意解耦以便独立调用）。
FILE_RUNTIME_WEIGHTS: dict[str, float] = {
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
    "tests/test_blind_arms.py": 23.6,
    "tests/test_guarded_continuation_p2.py": 23.5,
    "tests/test_refresh_facts.py": 23.4,
    "tests/test_ablation.py": 19.5,
    "tests/test_review_closure.py": 18.2,
    "tests/test_atlas_verify.py": 17.7,
    "tests/test_validators.py": 6.0,
    "tests/test_e2e_console.py": 8.0,
    "tests/test_canonical_consistency.py": 8.0,
}

# 未登记文件的字节回退权重封顶（低于 Top 25 最小值 17.7s，防大体积快测试霸占前桶）。
_FALLBACK_WEIGHT_CAP = 15.0


def _split_full_files(root: Path, files: list[str], shards: int) -> list[list[str]]:
    """按实测耗时权重（未登记按字节数封顶 15.0s 回退）贪心 LPT 分片；shards ≤ 文件数时每片至少 1 个文件。"""
    count = max(1, min(shards, len(files)))
    weighted = sorted(
        (
            FILE_RUNTIME_WEIGHTS.get(
                f, min(_FALLBACK_WEIGHT_CAP, max(1.0, (root / f).stat().st_size / 2048.0))
            ),
            f,
        )
        for f in files
    )
    buckets: list[list[str]] = [[] for _ in range(count)]
    loads = [0.0] * count
    for weight, rel in reversed(weighted):
        i = min(range(count), key=lambda j: loads[j])
        buckets[i].append(rel)
        loads[i] += weight
    return [sorted(b) for b in buckets if b]


def _merge_junit_xml(junit_paths: list[Path], out_path: Path) -> None:
    """把各分片 junit.xml 的 <testsuite> 并到一个 <testsuites>；缺/坏文件跳过。"""
    root_el = ET.Element("testsuites")
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for jp in junit_paths:
        if not jp.is_file():
            continue
        try:
            r = ET.parse(jp).getroot()
        except ET.ParseError:
            continue
        suites = [r] if r.tag == "testsuite" else list(r.findall("testsuite"))
        for s in suites:
            el = ET.SubElement(root_el, "testsuite", dict(s.attrib))
            for child in list(s):
                el.append(child)
            for k in totals:
                totals[k] += int(s.attrib.get(k, 0) or 0)
    for k, v in totals.items():
        root_el.set(k, str(v))
    ET.ElementTree(root_el).write(out_path, encoding="utf-8", xml_declaration=True)


def _merge_audit_dicts(parts: list[dict]) -> dict:
    """合并分片 skip-audit.json：collected=并集；计数求和；跳过表/集合并集。"""
    collected: set[str] = set()
    skipped: dict[str, dict] = {}
    collection_skips: list[dict] = []
    xfailed: set[str] = set()
    xpassed: set[str] = set()
    empty: set[str] = set()
    passed = failed = errors = 0
    for d in parts:
        collected.update(d.get("collected_nodes") or [])
        skipped.update(d.get("skipped") or {})
        collection_skips.extend(d.get("collection_skips") or [])
        xfailed.update(d.get("xfailed") or [])
        xpassed.update(d.get("xpassed") or [])
        empty.update(d.get("empty_reasons") or [])
        passed += int(d.get("passed_count") or 0)
        failed += int(d.get("failed_count") or 0)
        errors += int(d.get("error_count") or 0)
    return {
        "env_label": parts[0].get("env_label") if parts else "",
        "collected_count": len(collected),
        "collected_nodes": sorted(collected),
        "skipped_nodes": sorted(skipped),
        "skipped": {k: skipped[k] for k in sorted(skipped)},
        "collection_skips": sorted(collection_skips,
                                   key=lambda x: str(x.get("nodeid") or "")),
        "xfailed": sorted(xfailed),
        "xpassed": sorted(xpassed),
        "passed_count": passed,
        "failed_count": failed,
        "error_count": errors,
        "empty_reasons": sorted(empty),
    }


def run_full_sharded(*, root: Path, env_label: str, job_name: str,
                     out_dir: Path, shards: int) -> int:
    """full 模式 N 片并发（2026-12-24）：Windows 全量 ~22min 分片并行缩短墙钟。

    子进程 = 同脚本 `--run --mode full --shard-files ... --baseline-mode raw`
    （raw 只跳过子进程内 audit，仍写自己的 skip-audit.json / junit.xml）；父进程
    合并 audit/junit，再跑与单进程 full 相同的 audit_check 与 marker 口径
    （collected == baseline_collected == manifest 基线；collected 为并集）。
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    buckets = _split_full_files(root, _discover_full_test_files(root), shards)
    if len(buckets) <= 1:
        return run_pytest_with_audit(
            root=root, mode="full", env_label=env_label, job_name=job_name,
            out_dir=out_dir, files=buckets[0] if buckets else None)
    procs: list[subprocess.Popen] = []
    shard_dirs: list[Path] = []
    for idx, bucket in enumerate(buckets):
        sd = out_dir / f".shard-{idx + 1}"
        shard_dirs.append(sd)
        ff = out_dir / f".shard-{idx + 1}.files.txt"
        ff.write_text("\n".join(bucket) + "\n", encoding="utf-8")
        cmd = [
            sys.executable, str(Path(__file__).resolve()),
            "--root", str(root), "--run", "--mode", "full", "--env", env_label,
            "--job", f"{job_name} [shard {idx + 1}/{len(buckets)}]",
            "--out-dir", str(sd), "--shard-files", str(ff),
            "--baseline-mode", "raw",
        ]
        procs.append(subprocess.Popen(cmd))

    exit_codes = [p.wait() for p in procs]
    rc = next((c for c in exit_codes if c != 0), 0)

    parts: list[dict] = []
    jpaths: list[Path] = []
    for sd in shard_dirs:
        ad = sd / "skip-audit.json"
        if ad.is_file():
            try:
                parts.append(json.loads(ad.read_text(encoding="utf-8")))
            except ValueError:
                pass
        jpaths.append(sd / "junit.xml")
    audit = _merge_audit_dicts(parts)
    _atomic_write_json(out_dir / "skip-audit.json", audit)
    _merge_junit_xml(jpaths, out_dir / "junit.xml")

    manifest = validate_manifest_complete(root / "tests" / "platform_skips.json")
    baseline_collected = (manifest.get("baselines") or {}).get(env_label, {}).get("collected")
    audit_passed = False
    audit_errors: list[str] = []
    try:
        audit_passed, audit_errors = audit_check(
            env_label=env_label, audit_data=audit, manifest=manifest, mode="full")
    except DispatchError as exc:
        audit_errors = [str(exc)]
    if audit_errors:
        print("skip audit 失败（分片合并后）：", file=sys.stderr)
        for err in audit_errors:
            print(f"  - {err}", file=sys.stderr)
    head_sha = _current_head_sha(root)
    marker = {
        "mode": "full", "job": job_name, "env_label": env_label, "head_sha": head_sha,
        "collected": audit["collected_count"], "baseline_collected": baseline_collected,
        "passed": audit["passed_count"], "failed": audit["failed_count"],
        "errors": audit["error_count"], "skipped": len(audit["skipped_nodes"]),
        "skip_audit_passed": audit_passed, "audit_errors": audit_errors,
        "pytest_exit_code": rc, "shards": len(buckets),
    }
    _atomic_write_json(out_dir / _marker_filename("full", head_sha), marker)
    if rc != 0:
        return rc
    if not audit_passed:
        return 1
    return 0


def run_pytest_with_audit(
    *,
    root: Path,
    mode: str,
    env_label: str,
    job_name: str,
    out_dir: Path,
    smoke_list: Path | None = None,
    expr_env: str | None = None,
    expr_value: str | None = None,
    baseline_mode: str = "normal",
    files: list[str] | None = None,
    event_selection: dict | None = None,
) -> int:
    if mode not in ("full", "smoke", "selected"):
        raise DispatchError(f"非法 --mode={mode!r}")
    if env_label not in VALID_ENV_LABELS:
        raise DispatchError(f"非法 --env={env_label!r}")
    if event_selection is not None:
        if mode != "selected":
            raise DispatchError("event_selection 仅支持 selected 模式")
        if expr_value is not None or expr_env:
            raise DispatchError("changed-tests 事件选集与 --expr/--expr-env 互斥")
    started = time.monotonic()

    if mode == "full":
        pytest_args = [*(files or ["tests/"]), "-q"]
    elif mode == "smoke":
        smoke_path = smoke_list or (root / "tests" / "ci_smoke.list")
        targets, _ = check_smoke_list_budget(smoke_path, root)
        pytest_args = [*targets, "-q"]
    else:
        if event_selection is not None:
            event_targets = list(event_selection.get("files") or [])
            if not event_targets:
                raise DispatchError("changed-tests 非空执行收到空目标列表")
            count_collected(event_targets, root)
            pytest_args = [*event_targets, "-q"]
        else:
            raw_expr = expr_value if expr_value is not None else os.environ.get(expr_env or "", "")
            if not raw_expr.strip():
                print(f"selected 模式表达式为空，跳过执行（mode={mode}, env={env_label}）")
                return 0
            pytest_args = parse_pytest_expr(raw_expr, root, verify_nodeid=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    junit_path = out_dir / "junit.xml"
    audit_path = out_dir / "skip-audit.json"
    head_sha = _current_head_sha(root)

    plugin = SkipAuditPlugin(env_label=env_label, out_path=audit_path)
    full_args = [*pytest_args, "-p", "no:cacheprovider", f"--junitxml={junit_path}"]

    old_cwd = Path.cwd()
    os.chdir(root)
    try:
        rc = int(pytest.main(full_args, plugins=[plugin]))
    finally:
        os.chdir(old_cwd)

    audit_data = plugin.to_dict()
    audit_passed = False
    audit_errors: list[str] = []
    baseline_collected = None

    if baseline_mode != "raw":
        try:
            manifest = validate_manifest_complete(root / "tests" / "platform_skips.json")
            baseline_collected = (manifest.get("baselines") or {}).get(env_label, {}).get("collected")
            audit_passed, audit_errors = audit_check(
                env_label=env_label,
                audit_data=audit_data,
                manifest=manifest,
                mode=mode,
            )
        except DispatchError as exc:
            audit_passed = False
            audit_errors = [str(exc)]

    elapsed = time.monotonic() - started
    marker = {
        "mode": mode,
        "job": job_name,
        "env_label": env_label,
        "head_sha": head_sha,
        "collected": audit_data["collected_count"],
        "baseline_collected": baseline_collected,
        "passed": audit_data["passed_count"],
        "failed": audit_data["failed_count"],
        "errors": audit_data["error_count"],
        "skipped": len(audit_data["skipped_nodes"]),
        "skip_audit_passed": audit_passed,
        "audit_errors": audit_errors,
        "pytest_exit_code": rc,
    }
    if event_selection is not None:
        marker.update({
            "selection": "changed_tests",
            "base": event_selection.get("base"),
            "diff_base": event_selection.get("diff_base"),
            "fallback_reason": event_selection.get("fallback_reason"),
            "changed_files": list(event_selection.get("files") or []),
            "deduped_files": list(event_selection.get("deduped_files") or []),
            "duration_seconds": round(elapsed, 3),
            "smoke_budget": MAX_SMOKE_NODES,
            "exceeds_smoke_budget": audit_data["collected_count"] > MAX_SMOKE_NODES,
        })
    marker_path = out_dir / _marker_filename(mode, head_sha)
    _atomic_write_json(marker_path, marker)

    if audit_errors:
        print("skip audit 失败：", file=sys.stderr)
        for err in audit_errors:
            print(f"  - {err}", file=sys.stderr)
    if event_selection is not None:
        print(
            f"changed-tests summary：base={event_selection.get('base')} "
            f"files={len(event_selection.get('files') or [])} "
            f"nodes={audit_data['collected_count']} elapsed={elapsed:.2f}s "
            f"pytest_rc={rc} audit_passed={audit_passed}"
        )
        if audit_data["collected_count"] > MAX_SMOKE_NODES:
            print(
                f"WARNING: changed-tests collected {audit_data['collected_count']} nodes > "
                f"smoke budget {MAX_SMOKE_NODES}; selected mode does not truncate",
                file=sys.stderr,
            )
    if rc != 0:
        return rc
    if baseline_mode != "raw" and not audit_passed:
        return 1
    return 0


def run_changed_tests(
    *,
    root: Path,
    env: dict[str, str],
    env_label: str,
    job_name: str,
    out_dir: Path,
    smoke_list: Path | None = None,
    baseline_mode: str = "normal",
) -> int:
    started = time.monotonic()
    selection = select_changed_tests(root, env, smoke_list=smoke_list)
    if selection["fallback_reason"]:
        print(f"WARNING: {selection['fallback_reason']}", file=sys.stderr)
    print(
        f"changed-tests：event={selection['event']} base={selection['base']} "
        f"diff_base={selection['diff_base'] or 'ALL-HEAD'}"
    )
    if selection["deduped_files"]:
        print(
            f"changed-tests：已在 smoke 整文件覆盖，去重 {len(selection['deduped_files'])} 个："
            + ", ".join(selection["deduped_files"])
        )
    if not selection["files"]:
        elapsed = time.monotonic() - started
        print(
            f"changed-tests 空集：base={selection['base']} files=0 nodes=0 "
            f"elapsed={elapsed:.2f}s"
        )
        return 0
    print("changed-tests files：\n" + "\n".join(f"  {rel}" for rel in selection["files"]))
    return run_pytest_with_audit(
        root=root, mode="selected", env_label=env_label, job_name=job_name,
        out_dir=out_dir, baseline_mode=baseline_mode, event_selection=selection,
    )


def check_marker_and_junit(*, root: Path, mode: str, out_dir: Path) -> None:
    head_sha = _current_head_sha(root)
    if not head_sha:
        raise DispatchError("无法解析当前仓库 HEAD SHA")
    marker_path = out_dir / _marker_filename(mode, head_sha)
    if not marker_path.is_file():
        raise DispatchError(f"缺少执行标记文件：{marker_path}")
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    if marker.get("mode") != mode:
        raise DispatchError(f"marker mode 不符：{marker.get('mode')!r} != {mode!r}")
    if str(marker.get("head_sha") or "").lower() != head_sha:
        raise DispatchError(f"marker head_sha 不匹配：{marker.get('head_sha')!r} != {head_sha}")
    if marker.get("skip_audit_passed") is not True:
        raise DispatchError(f"marker skip_audit_passed 未通过：{marker.get('audit_errors')}")

    junit = _parse_junit_counts(out_dir / "junit.xml")
    if not junit["exists"]:
        raise DispatchError(f"缺少 junit.xml：{out_dir / 'junit.xml'}")
    if junit["tests"] <= 0 or junit["failures"] != 0 or junit["errors"] != 0:
        raise DispatchError(f"junit 结果异常：{junit}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Atlas cross-platform pytest dispatcher")
    ap.add_argument("--root", default=str(PKG_ROOT), help="仓库根目录")
    ap.add_argument("--validate-inputs", action="store_true")
    ap.add_argument("--check-head", action="store_true")
    ap.add_argument("--smoke-list", default=None)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--mode", default="full")
    ap.add_argument("--env", default="")
    ap.add_argument("--job", default="")
    ap.add_argument("--out-dir", default="")
    ap.add_argument("--expr-env", default="")
    ap.add_argument("--expr", default=None)
    ap.add_argument("--changed-tests", action="store_true",
                    help="selected 模式按 push/pull_request 事件与 Git 变更选集测试文件")
    ap.add_argument("--baseline-mode", default=os.environ.get("INPUT_BASELINE_MODE") or "normal")
    ap.add_argument("--audit-check", nargs=2, metavar=("ENV_LABEL", "SKIP_AUDIT_JSON"))
    ap.add_argument("--collected", default=None)
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--check-marker", action="store_true")
    ap.add_argument("--shards", type=int, default=1,
                    help="full 模式分片数：N>1 并发 N 个 pytest 子进程后合并 audit/junit/marker")
    ap.add_argument("--shard-files", default="",
                    help="内部：分片子进程的显式测试文件清单（每行一个相对路径）")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    out_dir = Path(args.out_dir) if args.out_dir else Path(
        os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()
    )

    try:
        if args.changed_tests and not args.run:
            raise DispatchError("--changed-tests 仅与 --run 一起使用")
        if args.validate_inputs:
            validate_inputs(dict(os.environ), root, check_head=args.check_head)
            print("dispatch inputs 校验通过")
            return 0
        if args.smoke_list and not args.run:
            targets, nodes = check_smoke_list_budget(Path(args.smoke_list), root)
            print(f"smoke 清单校验通过：{len(targets)} 个文件，{len(nodes)} 个 collected 节点 (<= {MAX_SMOKE_NODES})")
            return 0
        if args.audit_check:
            env_lbl, audit_file = args.audit_check
            manifest_path = Path(args.manifest) if args.manifest else (root / "tests" / "platform_skips.json")
            manifest = validate_manifest_complete(manifest_path)
            audit_data = json.loads(Path(audit_file).read_text(encoding="utf-8"))
            ok, errs = audit_check(
                env_label=env_lbl,
                audit_data=audit_data,
                manifest=manifest,
                mode=args.mode,
                collected_override=Path(args.collected) if args.collected else None,
            )
            if not ok:
                for err in errs:
                    print(f"FAIL: {err}", file=sys.stderr)
                return 1
            print(f"skip audit 通过：{env_lbl} ({args.mode})")
            return 0
        if args.check_marker:
            check_marker_and_junit(root=root, mode=args.mode, out_dir=out_dir)
            print(f"marker & junit 校验通过 ({args.mode})")
            return 0
        if args.run:
            if args.changed_tests:
                if args.mode != "selected":
                    raise DispatchError("--changed-tests 仅支持 --mode selected")
                if args.expr is not None or args.expr_env:
                    raise DispatchError("--changed-tests 与 --expr/--expr-env 互斥")
                if not args.out_dir:
                    raise DispatchError("--changed-tests 必须指定独立 --out-dir")
                default_out = Path(
                    os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()
                ).resolve()
                if out_dir.resolve() == default_out:
                    raise DispatchError("--changed-tests 的 --out-dir 不得与 smoke 默认目录相同")
                if args.shard_files or args.shards != 1:
                    raise DispatchError("--changed-tests 不支持分片参数")
                env_label = args.env or os.environ.get("ATLAS_TEST_ENV", "")
                return run_changed_tests(
                    root=root,
                    env=dict(os.environ),
                    env_label=env_label,
                    job_name=args.job,
                    out_dir=out_dir,
                    smoke_list=Path(args.smoke_list) if args.smoke_list else None,
                    baseline_mode=args.baseline_mode,
                )
            smoke_path = Path(args.smoke_list) if args.smoke_list else None
            files: list[str] | None = None
            if args.shard_files:
                files = [ln.strip() for ln in
                         Path(args.shard_files).read_text(encoding="utf-8").splitlines()
                         if ln.strip()]
            env_label = args.env or os.environ.get("ATLAS_TEST_ENV", "")
            if args.mode == "full" and not files and args.shards and args.shards > 1:
                return run_full_sharded(
                    root=root, env_label=env_label, job_name=args.job,
                    out_dir=out_dir, shards=args.shards,
                )
            return run_pytest_with_audit(
                root=root,
                mode=args.mode,
                env_label=env_label,
                job_name=args.job,
                out_dir=out_dir,
                smoke_list=smoke_path,
                expr_env=args.expr_env or None,
                expr_value=args.expr,
                baseline_mode=args.baseline_mode,
                files=files,
            )
        ap.print_help()
        return 2
    except DispatchError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
