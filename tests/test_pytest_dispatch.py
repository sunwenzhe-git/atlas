#!/usr/bin/env python3
"""Unit tests for .github/scripts/pytest_dispatch.py and skip_audit_plugin.py."""
from __future__ import annotations

import importlib.util
import json
import os
import re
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


def _workflow_full_suite_shards(yml_text: str) -> dict[str, int]:
    """按 job/step 结构解析 tests.yml 中各轨 `Run full pytest suite` 的 `--shards` 值。"""
    import re

    shards: dict[str, int] = {}
    in_jobs = False
    cur_job = ""
    cur_step = ""
    for line in yml_text.splitlines():
        if line == "jobs:":
            in_jobs = True
            continue
        if not in_jobs:
            continue
        if line and not line.startswith(" "):
            break
        m_job = re.match(r"^  ([a-zA-Z0-9_-]+):\s*$", line)
        if m_job:
            cur_job = m_job.group(1)
            cur_step = ""
            continue
        m_step = re.match(r"^      - name:\s*(.+?)\s*$", line)
        if m_step:
            cur_step = m_step.group(1)
            continue
        if cur_step == "Run full pytest suite" and "--shards" in line:
            m_sh = re.search(r"--shards\s+(\d+)", line)
            if m_sh:
                shards[cur_job] = int(m_sh.group(1))
    return shards


def test_split_full_files_uses_runtime_weights_and_windows_shards_4(tmp_path: Path) -> None:
    """M469：_split_full_files 按实测耗时权重 LPT 分片（封顶 15.0s）且 tests.yml Windows 两轨为 --shards 4。"""
    (tmp_path / "tests").mkdir(parents=True, exist_ok=True)
    # 4 个高权重极小文件 + 1 个低权重超大文件 + 1 个未登记小文件
    sizes = {
        "tests/test_atlas_workflow.py": 20,
        "tests/test_apply_record.py": 20,
        "tests/test_atlas_solution.py": 20,
        "tests/test_atlas_review.py": 20,
        "tests/test_validators.py": 300_000,
        "tests/test_atlas_verify.py": 20,
        "tests/test_unregistered_huge.py": 600_000,
        "tests/test_unregistered_huge2.py": 600_000,
    }
    for rel, sz in sizes.items():
        (tmp_path / rel).write_bytes(b"a" * sz)

    heavy = [
        "tests/test_atlas_workflow.py",
        "tests/test_apply_record.py",
        "tests/test_atlas_solution.py",
        "tests/test_atlas_review.py",
    ]
    buckets = pd._split_full_files(
        tmp_path, [*heavy, "tests/test_validators.py", "tests/test_unregistered_huge.py"], 4
    )
    assert len(buckets) == 4 and all(buckets)
    heavy_bucket_ids = {
        next(i for i, b in enumerate(buckets) if h in b) for h in heavy
    }
    assert len(heavy_bucket_ids) == 4, buckets

    # 验证未登记大文件权重封顶 15.0（低于 test_atlas_verify.py 的 17.7）
    cap_buckets = pd._split_full_files(
        tmp_path,
        [
            "tests/test_atlas_review.py",
            "tests/test_atlas_verify.py",
            "tests/test_unregistered_huge.py",
            "tests/test_unregistered_huge2.py",
        ],
        2,
    )
    review_bucket = next(b for b in cap_buckets if "tests/test_atlas_review.py" in b)
    assert review_bucket == ["tests/test_atlas_review.py"], cap_buckets

    # 按 job/step 核验 tests.yml 分片数：两条 Windows 全量轨 = 4，POSIX 保持 2
    yml = (PKG_ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    shards = _workflow_full_suite_shards(yml)
    assert shards.get("windows") == 4, shards
    assert shards.get("windows-native") == 4, shards
    assert shards.get("posix") == 2, shards


# --- RFC-20261231-03 §2.6 F: changed-tests event selection ---


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _commit_all(repo: Path, message: str) -> str:
    if not (repo / ".git").is_dir():
        for args in (("init", "-q"), ("config", "user.email", "t@t"),
                     ("config", "user.name", "t"), ("config", "core.autocrlf", "false")):
            assert _git(repo, *args).returncode == 0, args
    assert _git(repo, "add", "-A").returncode == 0
    assert _git(repo, "commit", "-q", "-m", message).returncode == 0
    proc = _git(repo, "rev-parse", "HEAD")
    assert proc.returncode == 0
    return proc.stdout.strip()


def _run_changed_tests_cli(
    repo: Path,
    out_dir: Path,
    *,
    event_name: str,
    before: str | None = None,
    pr_base: str | None = None,
    extra_args: list[str] | None = None,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    env = {**os.environ, "GITHUB_EVENT_NAME": event_name}
    for key, val in (("GITHUB_EVENT_BEFORE", before), ("GITHUB_PR_BASE_SHA", pr_base)):
        if val is None:
            env.pop(key, None)
        else:
            env[key] = val
    env.update(env_extra or {})
    cmd = [
        sys.executable, str(DISPATCH_PATH), "--root", str(repo), "--run",
        "--mode", "selected", "--changed-tests", "--env", "windows-native",
        "--job", "Windows changed tests (native)", "--out-dir", str(out_dir),
        *(extra_args or []),
    ]
    return subprocess.run(
        cmd, cwd=str(PKG_ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", env=env,
    )


def test_changed_tests_push_selects_add_modify_rename_and_skips_delete(tmp_path: Path) -> None:
    """M459（RFC-20261231-03 §2.6 F/P4）：push 按改动选 A/M/R/D 测试，跳过删除并记录 selected marker。"""
    repo = _mk_mini_repo(tmp_path / "repo")
    for name, body in (
        ("test_old.py", "def test_old():\n    assert True\n"),
        ("test_mod.py", "def test_mod_one():\n    assert True\n"),
        ("test_deleted.py", "def test_deleted():\n    assert True\n"),
        ("helper.py", "VALUE = 1\n"),
    ):
        (repo / "tests" / name).write_text(body, encoding="utf-8")
    (repo / "scripts").mkdir(exist_ok=True)
    (repo / "scripts" / "tool.py").write_text("x = 1\n", encoding="utf-8")
    base = _commit_all(repo, "base")

    (repo / "tests" / "test_new.py").write_text("def test_new():\n    assert True\n", encoding="utf-8")
    (repo / "tests" / "test_mod.py").write_text(
        "def test_mod_one():\n    assert True\n\ndef test_mod_two():\n    assert True\n",
        encoding="utf-8",
    )
    assert _git(repo, "mv", "tests/test_old.py", "tests/test_renamed.py").returncode == 0
    (repo / "tests" / "test_deleted.py").unlink()
    (repo / "tests" / "helper.py").write_text("VALUE = 2\n", encoding="utf-8")
    (repo / "scripts" / "tool.py").write_text("x = 2\n", encoding="utf-8")
    head = _commit_all(repo, "changes")
    # 即使是合法的测试文件，未进本次提交也不能混入选集。
    (repo / "tests/test_untracked.py").write_text("def test_untracked(): assert False\n", encoding="utf-8")
    out = tmp_path / "out"

    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    expected = ["tests/test_mod.py", "tests/test_new.py", "tests/test_renamed.py"]
    assert all(rel in proc.stdout for rel in expected)
    assert all(bad not in proc.stdout for bad in (
        "test_deleted.py", "test_ok.py", "tests/helper.py", "scripts/tool.py"))
    assert base in proc.stdout and "nodes=4" in proc.stdout and "elapsed=" in proc.stdout
    marker = json.loads((out / f"selected-ok-{head}.json").read_text(encoding="utf-8"))
    assert marker["mode"] == "selected" and marker["selection"] == "changed_tests"
    assert marker["base"] == base and marker["changed_files"] == expected
    assert marker["skip_audit_passed"] is True and not list(out.glob("full-suite-ok-*.json"))
    counts = pd._parse_junit_counts(out / "junit.xml")
    assert counts["tests"] == 4 and counts["failures"] == 0 and counts["errors"] == 0


def test_changed_tests_empty_space_and_smoke_whole_file_dedup(tmp_path: Path) -> None:
    # 空集
    repo = _mk_mini_repo(tmp_path / "empty")
    (repo / "scripts").mkdir(exist_ok=True)
    (repo / "scripts" / "tool.py").write_text("x = 1\n", encoding="utf-8")
    base = _commit_all(repo, "base")
    (repo / "scripts" / "tool.py").write_text("x = 2\n", encoding="utf-8")
    _commit_all(repo, "non-test")
    out = tmp_path / "out-empty"
    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base)
    assert proc.returncode == 0 and base in proc.stdout
    assert "空集" in proc.stdout and "files=0" in proc.stdout and "nodes=0" in proc.stdout
    assert not (out / "junit.xml").exists()

    # 带空格路径
    repo = _mk_mini_repo(tmp_path / "space")
    base = _commit_all(repo, "base")
    rel = "tests/test_space name.py"
    (repo / rel).write_text("def test_space_name():\n    assert True\n", encoding="utf-8")
    head = _commit_all(repo, "space")
    out = tmp_path / "out-space"
    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    marker = json.loads((out / f"selected-ok-{head}.json").read_text(encoding="utf-8"))
    assert marker["changed_files"] == [rel] and rel in proc.stdout
    assert pd._parse_junit_counts(out / "junit.xml")["tests"] == 1

    # smoke 整文件去重；仅个别节点在 smoke 的文件仍跑整文件
    repo = _mk_mini_repo(tmp_path / "dedup")
    (repo / "tests" / "test_partial.py").write_text(
        "def test_a():\n    assert True\n\ndef test_b():\n    assert True\n",
        encoding="utf-8",
    )
    base = _commit_all(repo, "base")
    (repo / "tests" / "ci_smoke.list").write_text(
        "tests/test_ok.py\ntests/test_partial.py::test_a\n", encoding="utf-8"
    )
    (repo / "tests" / "test_ok.py").write_text(
        "def test_one():\n    assert True\n\ndef test_two():\n    assert True\n\n"
        "def test_three():\n    assert True\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_partial.py").write_text(
        "def test_a():\n    assert True\n\ndef test_b():\n    assert True\n\n"
        "def test_c():\n    assert True\n",
        encoding="utf-8",
    )
    _commit_all(repo, "changes")
    out = tmp_path / "out-dedup"
    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base)
    assert proc.returncode == 0 and "去重" in proc.stdout
    marker = json.loads(next(out.glob("selected-ok-*.json")).read_text(encoding="utf-8"))
    assert marker["changed_files"] == ["tests/test_partial.py"]
    assert marker["deduped_files"] == ["tests/test_ok.py"]
    assert pd._parse_junit_counts(out / "junit.xml")["tests"] == 3


def test_changed_tests_bad_base_git_collect_and_unsafe_paths_fail_closed(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path / "repo")
    _commit_all(repo, "base")
    out = tmp_path / "out"
    bad = _run_changed_tests_cli(repo, out, event_name="push", before="not-a-sha")
    assert bad.returncode == 2 and "40 位" in bad.stderr
    assert _run_changed_tests_cli(repo, out, event_name="push").returncode == 2
    assert _run_changed_tests_cli(repo, out, event_name="pull_request", pr_base="0" * 40).returncode == 2

    nongit = _mk_mini_repo(tmp_path / "nongit")
    git_fail = _run_changed_tests_cli(nongit, tmp_path / "out-nongit", event_name="push", before="a" * 40)
    assert git_fail.returncode == 2 and "ERROR" in git_fail.stderr

    broken = _mk_mini_repo(tmp_path / "broken")
    base = _commit_all(broken, "base")
    (broken / "tests" / "test_broken.py").write_text("def test_broken(:\n    assert True\n", encoding="utf-8")
    _commit_all(broken, "broken")
    proc = _run_changed_tests_cli(broken, tmp_path / "out-broken", event_name="push", before=base)
    assert proc.returncode == 2 and "collect-only" in proc.stderr

    validate_path = getattr(pd, "_validate_git_changed_path", None)
    validate_file = getattr(pd, "_validate_changed_test_file", None)
    assert validate_path is not None and validate_file is not None
    for path in ("/etc/passwd", "C:/Windows/test_evil.py", "tests/../evil.py", "tests/..\\evil.py"):
        with pytest.raises(pd.DispatchError):
            validate_path(path)
    (repo / "tests" / "test_dir.py").mkdir()
    with pytest.raises(pd.DispatchError, match="普通文件|符号链接"):
        validate_file(repo, "tests/test_dir.py")


def test_changed_tests_zero_unreachable_fallback_and_pr_merge_base(tmp_path: Path) -> None:
    for label, before in (("zero", "0" * 40), ("unreachable", "deadbeef" * 5)):
        repo = _mk_mini_repo(tmp_path / label)
        (repo / "tests" / "test_extra.py").write_text("def test_extra():\n    assert True\n", encoding="utf-8")
        head = _commit_all(repo, "init")
        (repo / "tests" / "test_untracked.py").write_text(
            "def test_untracked():\n    assert True\n", encoding="utf-8"
        )
        out = tmp_path / f"out-{label}"
        proc = _run_changed_tests_cli(repo, out, event_name="push", before=before)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "WARNING" in proc.stderr and "退回" in proc.stderr
        marker = json.loads((out / f"selected-ok-{head}.json").read_text(encoding="utf-8"))
        assert marker["changed_files"] == ["tests/test_extra.py", "tests/test_ok.py"]
        assert "tests/test_untracked.py" not in proc.stdout
        assert marker["diff_base"] is None and marker["fallback_reason"]
        assert pd._parse_junit_counts(out / "junit.xml")["tests"] == 3

    repo = _mk_mini_repo(tmp_path / "pr")
    c0 = _commit_all(repo, "c0")
    assert _git(repo, "checkout", "-q", "-b", "base").returncode == 0
    (repo / "tests" / "test_ok.py").write_text(
        "def test_one():\n    assert True\n\ndef test_two():\n    assert True\n\n"
        "def test_main_only():\n    assert True\n",
        encoding="utf-8",
    )
    c2 = _commit_all(repo, "base advanced")
    assert _git(repo, "checkout", "-q", "-b", "feature", c0).returncode == 0
    (repo / "tests" / "test_feature.py").write_text("def test_feature():\n    assert True\n", encoding="utf-8")
    _commit_all(repo, "feature")
    out = tmp_path / "out-pr"
    proc = _run_changed_tests_cli(repo, out, event_name="pull_request", pr_base=c2)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    marker = json.loads(next(out.glob("selected-ok-*.json")).read_text(encoding="utf-8"))
    assert marker["changed_files"] == ["tests/test_feature.py"] and marker["diff_base"] == c0
    assert pd._parse_junit_counts(out / "junit.xml")["tests"] == 1

    # 同样的两条分支若由 push 触发（改写历史），before 存在但已不是 HEAD 的祖先。
    selection = pd.select_changed_tests(repo, {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_BEFORE": c2})
    assert selection["diff_base"] is None and selection["fallback_reason"]
    assert selection["files"] == ["tests/test_feature.py", "tests/test_ok.py"]


def test_changed_tests_audit_failure_and_out_dir_isolation(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path / "audit")
    base = _commit_all(repo, "base")
    (repo / "tests" / "test_skip.py").write_text(
        "import pytest\n\n@pytest.mark.skip(reason='unregistered')\ndef test_skip():\n    assert True\n",
        encoding="utf-8",
    )
    head = _commit_all(repo, "skip")
    out = tmp_path / "out-audit"
    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base)
    assert proc.returncode == 1 and "skip audit 失败" in proc.stderr and "未登记" in proc.stderr
    marker = json.loads((out / f"selected-ok-{head}.json").read_text(encoding="utf-8"))
    assert marker["skip_audit_passed"] is False and marker["pytest_exit_code"] == 0
    assert any("未登记" in err for err in marker["audit_errors"])

    repo = _mk_mini_repo(tmp_path / "isolation")
    base = _commit_all(repo, "base")
    (repo / "tests" / "test_new.py").write_text("def test_new():\n    assert True\n", encoding="utf-8")
    _commit_all(repo, "new")
    runner_temp = tmp_path / "runner_temp"
    runner_temp.mkdir()
    sentinels = {name: runner_temp / name for name in ("junit.xml", "skip-audit.json")}
    for path in sentinels.values():
        path.write_text("SMOKE", encoding="utf-8")
    out = tmp_path / "out-isolated"
    env_extra = {"RUNNER_TEMP": str(runner_temp)}
    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base, env_extra=env_extra)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert all(path.read_text(encoding="utf-8") == "SMOKE" for path in sentinels.values())
    assert (out / "junit.xml").is_file() and (out / "skip-audit.json").is_file()
    same = _run_changed_tests_cli(repo, runner_temp, event_name="push", before=base, env_extra=env_extra)
    assert same.returncode == 2 and "--out-dir" in same.stderr
    mutex = _run_changed_tests_cli(
        repo, out, event_name="push", before=base, extra_args=["--expr", "tests/test_ok.py"]
    )
    assert mutex.returncode == 2 and "互斥" in mutex.stderr


def test_changed_tests_over_400_nodes_not_truncated_and_recorded(tmp_path: Path) -> None:
    repo = _mk_mini_repo(tmp_path / "repo")
    base = _commit_all(repo, "base")
    body = "\n\n".join(f"def test_many_{i}():\n    assert True" for i in range(405)) + "\n"
    (repo / "tests" / "test_many.py").write_text(body, encoding="utf-8")
    head = _commit_all(repo, "many")
    out = tmp_path / "out"
    proc = _run_changed_tests_cli(repo, out, event_name="push", before=base)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "nodes=405" in proc.stdout and "WARNING" in proc.stderr and "400" in proc.stderr
    marker = json.loads((out / f"selected-ok-{head}.json").read_text(encoding="utf-8"))
    assert marker["collected"] == 405 and marker["passed"] == 405
    assert marker["exceeds_smoke_budget"] is True
    assert pd._parse_junit_counts(out / "junit.xml")["tests"] == 405


def _workflow_job_text(yml: str, job_name: str) -> str:
    lines = yml.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln == f"  {job_name}:")
    end = next((i for i in range(start + 1, len(lines))
                if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[i])), len(lines))
    return "\n".join(lines[start:end])


def test_changed_tests_workflow_wiring_windows_native_after_smoke() -> None:
    yml = (PKG_ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    job = _workflow_job_text(yml, "windows-native")
    assert "shell: pwsh" in job and "--shards 4" in job
    steps: list[tuple[str, list[str]]] = []
    for line in job.splitlines():
        match = re.match(r"^      - name:\s*(.+?)\s*$", line)
        if match:
            steps.append((match.group(1), [line]))
        elif steps:
            steps[-1][1].append(line)
    names = [name for name, _ in steps]
    smoke_name = "Run PR smoke list"
    changed_name = "Run changed tests after smoke (windows-native)"
    assert smoke_name in names and changed_name in names, names
    assert names.index(smoke_name) < names.index(changed_name)
    smoke = "\n".join(dict(steps)[smoke_name])
    changed = "\n".join(dict(steps)[changed_name])
    assert "tests/ci_smoke.list" in smoke and "--mode smoke" in smoke
    for needle in (
        "tests/ci_smoke.list", "--changed-tests", "--mode selected", "--env windows-native",
        "--out-dir", "${{ runner.temp }}/changed-tests",
        "GITHUB_EVENT_NAME: ${{ github.event_name }}",
        "GITHUB_EVENT_BEFORE: ${{ github.event.before }}",
        "GITHUB_PR_BASE_SHA: ${{ github.event.pull_request.base.sha }}",
        "inputs.baseline_mode != 'raw'", "github.event_name == 'push'",
        "github.event_name == 'pull_request'",
    ):
        assert needle in changed, needle
    for forbidden in ("schedule", "workflow_dispatch", "full_suite", "PREFLIGHT_BASE",
                      "ATLAS_DEFER_DIFF_BASE", "bash", "shell:"):
        assert forbidden not in changed, forbidden
    run_lines = [ln.strip() for ln in changed.splitlines() if ln.strip().startswith("run:")]
    assert len(run_lines) == 1
    assert run_lines[0].startswith("run: python .github/scripts/pytest_dispatch.py")
