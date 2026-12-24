#!/usr/bin/env python3
"""Unit tests for .github/scripts/pytest_dispatch.py and skip_audit_plugin.py."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
DISPATCH_PATH = PKG_ROOT / ".github" / "scripts" / "pytest_dispatch.py"
PLUGIN_PATH = PKG_ROOT / ".github" / "scripts" / "skip_audit_plugin.py"
SMOKE_LIST = PKG_ROOT / "tests" / "ci_smoke.list"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pd = _load("pytest_dispatch_under_test", DISPATCH_PATH)
sap = _load("skip_audit_plugin_under_test", PLUGIN_PATH)


def _mk_mini_repo(tmp: Path, *, with_manifest: bool = True) -> Path:
    (tmp / "tests").mkdir(parents=True, exist_ok=True)
    (tmp / "tests" / "test_ok.py").write_text(
        "import pytest\n\ndef test_one():\n    assert True\n\ndef test_two():\n    assert True\n",
        encoding="utf-8",
    )
    if with_manifest:
        manifest = {
            "version": 1,
            "maintainers": ["@sunwenzhe"],
            "product_path_modules": ["tests/test_ok.py"],
            "non_product_modules": [],
            "core_product_modules": [],
            "baselines": {
                env: {"collected": 2, "accepted_skips": 0, "triggered_runtime_guards": []}
                for env in pd.VALID_ENV_LABELS
            },
            "entries": [],
        }
        (tmp / "tests" / "platform_skips.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return tmp


def test_parse_pytest_expr_allows_safe_flags_and_targets(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path)
    parsed = pd.parse_pytest_expr(
        r'"tests\test_ok.py::test_one" -q -k "one or two" --tb=short --maxfail=1 --durations=5',
        repo,
        verify_nodeid=True,
    )
    assert parsed == [
        "tests/test_ok.py::test_one",
        "-q",
        "-k",
        "one or two",
        "--tb=short",
        "--maxfail=1",
        "--durations=5",
    ]


@pytest.mark.parametrize(
    "bad_expr",
    [
        "tests/test_ok.py --ignore=tests",
        "tests/test_ok.py --deselect tests/test_ok.py::test_one",
        "tests/test_ok.py -p no:terminal",
        "tests/test_ok.py -c /tmp/evil.ini",
        "tests/test_ok.py -o addopts=-s",
        "tests/test_ok.py --rootdir=/tmp",
        "tests/test_ok.py --basetemp=/tmp/b",
        "tests/test_ok.py --confcutdir=/tmp",
        "tests/test_ok.py --junitxml=/tmp/j.xml",
        "tests/test_ok.py --unknown-flag",
        "tests/../scripts/release.py",
        "/etc/passwd",
        "C:\\Windows\\System32\\cmd.exe",
        "scripts/release.py",
        "tests/not_a_test.py",
        "tests/test_missing.py",
        "tests/test_ok.py::test_nonexistent",
        "-q",
    ],
)
def test_parse_pytest_expr_rejects_unsafe_inputs(tmp_path: Path, bad_expr: str) -> None:
    repo = _mk_mini_repo(tmp_path)
    (repo / "tests" / "not_a_test.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.raises(pd.DispatchError):
        pd.parse_pytest_expr(bad_expr, repo, verify_nodeid=True)


def test_parse_pytest_expr_rejects_symlink_escape(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path / "repo")
    outside = tmp_path / "outside.py"
    outside.write_text("def test_evil(): pass\n", encoding="utf-8")
    link = repo / "tests" / "test_escape.py"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"当前环境不支持文件 symlink：{exc}")
    with pytest.raises(pd.DispatchError, match="逃逸"):
        pd.parse_pytest_expr("tests/test_escape.py", repo, verify_nodeid=False)


def test_validate_inputs_handles_full_suite_mutex_and_sha40(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path)
    # Non-dispatch empty inputs must succeed when manifest is complete.
    res = pd.validate_inputs({"GITHUB_EVENT_NAME": "push"}, repo)
    assert res["baseline_mode"] == "normal"

    with pytest.raises(pd.DispatchError, match="windows_track=both"):
        pd.validate_inputs(
            {
                "GITHUB_EVENT_NAME": "workflow_dispatch",
                "INPUT_FULL_SUITE": "true",
                "INPUT_WINDOWS_TRACK": "native",
            },
            repo,
        )
    with pytest.raises(pd.DispatchError, match="非空"):
        pd.validate_inputs(
            {
                "GITHUB_EVENT_NAME": "workflow_dispatch",
                "INPUT_FULL_SUITE": "true",
                "INPUT_WINDOWS_TRACK": "both",
                "INPUT_WINDOWS_PYTEST": "tests/test_ok.py -q",
            },
            repo,
        )
    with pytest.raises(pd.DispatchError, match="40 位"):
        pd.validate_inputs(
            {
                "GITHUB_EVENT_NAME": "workflow_dispatch",
                "INPUT_EXPECTED_HEAD_SHA": "01e74c0",
            },
            repo,
        )
    ok = pd.validate_inputs(
        {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "INPUT_FULL_SUITE": "true",
            "INPUT_WINDOWS_TRACK": "both",
            "INPUT_EXPECTED_HEAD_SHA": "01e74c0e9b90591b8c420a38a557362d6fec5ef1",
        },
        repo,
    )
    assert ok["full_suite"] is True

    push_ok = pd.validate_inputs(
        {
            "GITHUB_EVENT_NAME": "push",
            "INPUT_WINDOWS_TRACK": "",
            "INPUT_FULL_SUITE": "",
            "INPUT_WINDOWS_PYTEST": "",
            "INPUT_MACOS_PYTEST": "",
            "INPUT_POSIX_PYTEST": "",
        },
        repo,
    )
    assert push_ok["full_suite"] is False


def test_normal_mode_fails_closed_without_complete_manifest(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path, with_manifest=False)
    with pytest.raises(pd.DispatchError, match="normal mode requires complete tests/platform_skips.json baselines"):
        pd.validate_inputs({"GITHUB_EVENT_NAME": "workflow_dispatch", "INPUT_BASELINE_MODE": "normal"}, repo)

    raw_ok = pd.validate_inputs(
        {"GITHUB_EVENT_NAME": "workflow_dispatch", "INPUT_BASELINE_MODE": "raw"},
        repo,
    )
    assert raw_ok["baseline_mode"] == "raw"


def test_subprocess_startup_from_repo_root_and_smoke_list_budget() -> None:
    proc = subprocess.run(
        [sys.executable, str(DISPATCH_PATH), "--root", str(PKG_ROOT), "--smoke-list", str(SMOKE_LIST)],
        cwd=str(PKG_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f"<= {pd.MAX_SMOKE_NODES}" in proc.stdout


def test_split_command_cross_platform_quotes() -> None:
    tokens = pd.split_command('tests/test_ok.py -k "alpha beta"')
    assert tokens == ["tests/test_ok.py", "-k", "alpha beta"]


def test_audit_check_exact_match_and_runtime_guard_rules() -> None:
    manifest = {
        "product_path_modules": ["tests/test_prod.py"],
        "non_product_modules": ["tests/test_nonprod.py"],
        "core_product_modules": ["tests/test_core.py"],
        "baselines": {env: {"collected": 3, "accepted_skips": 1} for env in pd.VALID_ENV_LABELS},
        "entries": [
            {
                "node": "tests/test_nonprod.py::test_posix",
                "kind": "platform_exclusive",
                "expected_on": ["windows-native"],
                "reason": "POSIX only",
            },
            {
                "node": "tests/test_prod.py::test_guarded",
                "kind": "runtime_guard",
                "expected_on": list(pd.VALID_ENV_LABELS),
                "reason": "guard",
            },
        ],
    }
    audit_ok = {
        "collected_nodes": [
            "tests/test_prod.py::test_main",
            "tests/test_prod.py::test_guarded",
            "tests/test_nonprod.py::test_posix",
            "tests/test_core.py::test_smoke",
        ],
        "skipped_nodes": ["tests/test_nonprod.py::test_posix"],
        "collection_skips": [],
        "empty_reasons": [],
    }
    ok, errs = pd.audit_check(env_label="windows-native", audit_data=audit_ok, manifest=manifest, mode="full")
    assert ok, errs

    # Unregistered skip must fail.
    bad_unreg = {**audit_ok, "skipped_nodes": ["tests/test_nonprod.py::test_posix", "tests/test_prod.py::test_main"]}
    ok2, errs2 = pd.audit_check(env_label="windows-native", audit_data=bad_unreg, manifest=manifest, mode="full")
    assert not ok2 and any("未登记" in e for e in errs2)

    # Full product module skipped via runtime_guard must still fail.
    manifest_full_guard = {
        **manifest,
        "entries": [
            manifest["entries"][0],
            {
                "node": "tests/test_prod.py",
                "kind": "runtime_guard",
                "expected_on": list(pd.VALID_ENV_LABELS),
                "reason": "module guard",
            },
        ],
    }
    bad_full_prod = {
        **audit_ok,
        "skipped_nodes": [
            "tests/test_nonprod.py::test_posix",
            "tests/test_prod.py::test_main",
            "tests/test_prod.py::test_guarded",
        ],
    }
    ok3, errs3 = pd.audit_check(
        env_label="windows-native", audit_data=bad_full_prod, manifest=manifest_full_guard, mode="full"
    )
    assert not ok3 and any("产品路径模块全部 collected" in e for e in errs3)


def test_skip_audit_plugin_collection_skip_xfail_and_marker(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path / "repo")
    (repo / "tests" / "test_colskip.py").write_text(
        "import pytest\npytest.importorskip('no_such_module_xyz_123')\ndef test_never(): pass\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_xf.py").write_text(
        "import pytest\n@pytest.mark.xfail(reason='known')\ndef test_xf(): assert False\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "t"], check=True)
    manifest = {
        "version": 1,
        "maintainers": ["@sunwenzhe"],
        "product_path_modules": ["tests/test_ok.py", "tests/test_xf.py"],
        "non_product_modules": ["tests/test_colskip.py"],
        "core_product_modules": [],
        "baselines": {
            env: {"collected": 3, "accepted_skips": 1, "triggered_runtime_guards": []}
            for env in pd.VALID_ENV_LABELS
        },
        "entries": [
            {
                "node": "tests/test_colskip.py",
                "kind": "dependency_missing",
                "expected_on": list(pd.VALID_ENV_LABELS),
                "reason": "missing dep",
            }
        ],
    }
    (repo / "tests" / "platform_skips.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)
    out_dir = tmp_path / "out"
    proc = subprocess.run(
        [
            sys.executable,
            str(DISPATCH_PATH),
            "--root",
            str(repo),
            "--run",
            "--mode",
            "full",
            "--env",
            "macos",
            "--job",
            "macOS (core smoke / platform-neutral)",
            "--out-dir",
            str(out_dir),
        ],
        cwd=str(PKG_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    audit = json.loads((out_dir / "skip-audit.json").read_text(encoding="utf-8"))
    assert audit["skipped_nodes"] == ["tests/test_colskip.py::<collection-skip>"]
    assert audit["xfailed"] == ["tests/test_xf.py::test_xf"]
    pd.check_marker_and_junit(root=repo, mode="full", out_dir=out_dir)


def test_full_shards_merge_audit_junit_and_marker(tmp_path: Path) -> None:
    """2026-12-24：full 模式 --shards N 并发分片 → 合并 audit（collected=并集）/ junit / marker。"""
    repo = _mk_mini_repo(tmp_path / "repo")
    (repo / "tests" / "test_two.py").write_text(
        "def test_a():\n    assert True\n\ndef test_b():\n    assert True\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_three.py").write_text(
        "def test_c():\n    assert True\n", encoding="utf-8")
    manifest = json.loads((repo / "tests" / "platform_skips.json").read_text(encoding="utf-8"))
    manifest["product_path_modules"] = [
        "tests/test_ok.py", "tests/test_two.py", "tests/test_three.py"]
    for env in pd.VALID_ENV_LABELS:
        manifest["baselines"][env]["collected"] = 5
    (repo / "tests" / "platform_skips.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "t"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)
    out_dir = tmp_path / "out-shards"
    proc = subprocess.run(
        [sys.executable, str(DISPATCH_PATH), "--root", str(repo), "--run",
         "--mode", "full", "--env", "macos",
         "--job", "macOS (core smoke / platform-neutral)",
         "--out-dir", str(out_dir), "--shards", "2"],
        cwd=str(PKG_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    audit = json.loads((out_dir / "skip-audit.json").read_text(encoding="utf-8"))
    assert audit["collected_count"] == 5
    assert audit["passed_count"] == 5
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    marker = json.loads((out_dir / f"full-suite-ok-{head}.json").read_text(encoding="utf-8"))
    assert marker["shards"] == 2 and marker["skip_audit_passed"] is True
    pd.check_marker_and_junit(root=repo, mode="full", out_dir=out_dir)
