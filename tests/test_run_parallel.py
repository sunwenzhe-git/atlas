#!/usr/bin/env python3
"""纯标准库并行测试执行器 `tests/run_parallel.py` 回归测试（RFC-20261207-03）。

全部用例均在隔离 `tmp_path` 微型测试集上运行，严禁对真实源包 `PKG_ROOT/tests` 自举。

变异证明：
  M299（摘除 `_check_untracked_non_test_scripts` 未登记非测试脚本阻断，或吞掉子进程非零退出码
        ⇒ `test_unknown_non_test_script_fails_closed` 与 `test_worker_failure_propagates_nonzero` 红）
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = PKG_ROOT / "tests" / "run_parallel.py"

_spec = importlib.util.spec_from_file_location("run_parallel_under_test", RUNNER_PATH)
rp = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
sys.modules["run_parallel_under_test"] = rp
_spec.loader.exec_module(rp)


def _mk_mini_repo(root: Path, files: dict[str, str]) -> Path:
    (root / "tests").mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("ATLAS_RUN_PARALLEL_ACTIVE", None)
    return env


def test_discover_finds_nested_and_suffix_tests_and_ignores_allowlist(tmp_path: Path) -> None:
    _mk_mini_repo(tmp_path, {
        "tests/test_alpha.py": "def test_a():\n    assert True\n",
        "tests/nested/beta_test.py": "def test_b():\n    assert True\n",
        "tests/test_suite_hygiene.py": "# standalone\n",
        "tests/refresh_count_anchors.py": "# helper\n",
        "tests/_platform.py": "# helper\n",
        "tests/fixtures/bad_helper.py": "raise RuntimeError('should not collect')\n",
    })
    discovered = rp.discover_test_files(tmp_path)
    assert discovered == ["tests/nested/beta_test.py", "tests/test_alpha.py"]


def test_unknown_non_test_script_fails_closed(tmp_path: Path) -> None:
    """M299-a：摘除 `_check_untracked_non_test_scripts` ⇒ 未知 `.py` 不被拦截、本钉红。"""
    _mk_mini_repo(tmp_path, {
        "tests/test_ok.py": "def test_ok():\n    assert True\n",
        "tests/sneaky_uncollected.py": "def check():\n    assert False\n",
    })
    with pytest.raises(rp.ParallelRunnerError, match="未登记的非测试脚本"):
        rp.discover_test_files(tmp_path)


def test_parallel_run_aggregates_counts_including_subtests(tmp_path: Path) -> None:
    _mk_mini_repo(tmp_path, {
        "tests/test_one.py": (
            "import unittest\n"
            "class Suite(unittest.TestCase):\n"
            "    def test_sub(self):\n"
            "        for i in range(3):\n"
            "            with self.subTest(i=i):\n"
            "                self.assertTrue(True)\n"
        ),
        "tests/test_two.py": (
            "import pytest\n"
            "def test_pass():\n    assert True\n"
            "@pytest.mark.skip(reason='s')\n"
            "def test_skip():\n    assert False\n"
        ),
    })
    p = subprocess.run(
        [sys.executable, str(RUNNER_PATH), "--root", str(tmp_path), "--workers", "2"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=_clean_env(), timeout=60,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert "2 passed, 1 skipped, 3 subtests passed, 0 failed, 0 errors" in p.stdout
    assert "FAILED_FILES: none" in p.stdout


def test_worker_failure_propagates_nonzero_and_lists_tail(tmp_path: Path) -> None:
    """M299-b：子进程非零退出码必须总判失败且尾行包含失败文件名。"""
    _mk_mini_repo(tmp_path, {
        "tests/test_ok.py": "def test_ok():\n    assert True\n",
        "tests/test_broken.py": "def test_fail():\n    assert 1 == 2\n",
    })
    p = subprocess.run(
        [sys.executable, str(RUNNER_PATH), "--root", str(tmp_path), "--workers", "2"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=_clean_env(), timeout=60,
    )
    assert p.returncode == 1, p.stdout + p.stderr
    tail = "\n".join(p.stdout.strip().splitlines()[-15:])
    assert "FAILED_FILES: tests/test_broken.py" in tail


def test_filter_k_allows_partial_rc5_but_fails_if_nothing_ran(tmp_path: Path) -> None:
    _mk_mini_repo(tmp_path, {
        "tests/test_a.py": "def test_match_me():\n    assert True\n",
        "tests/test_b.py": "def test_other():\n    assert True\n",
    })
    p_hit = subprocess.run(
        [sys.executable, str(RUNNER_PATH), "--root", str(tmp_path), "--workers", "2", "-k", "match_me"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=_clean_env(), timeout=60,
    )
    assert p_hit.returncode == 0, p_hit.stdout + p_hit.stderr
    assert "1 passed" in p_hit.stdout

    p_miss = subprocess.run(
        [sys.executable, str(RUNNER_PATH), "--root", str(tmp_path), "--workers", "2", "-k", "never_exists_xyz"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=_clean_env(), timeout=60,
    )
    assert p_miss.returncode == 1, p_miss.stdout + p_miss.stderr
    assert "FAILED_FILES: no tests ran" in p_miss.stdout


def test_empty_test_file_without_filter_is_not_swallowed(tmp_path: Path) -> None:
    _mk_mini_repo(tmp_path, {
        "tests/test_empty_not_allowlisted.py": "# accidentally empty\n",
    })
    p = subprocess.run(
        [sys.executable, str(RUNNER_PATH), "--root", str(tmp_path), "--workers", "1"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=_clean_env(), timeout=60,
    )
    assert p.returncode == 1, p.stdout + p.stderr
    assert "FAILED_FILES: tests/test_empty_not_allowlisted.py" in p.stdout


def test_reentrancy_guard_blocks_recursive_self_invocation(monkeypatch) -> None:
    monkeypatch.setenv("ATLAS_RUN_PARALLEL_ACTIVE", "1")
    with pytest.raises(rp.ParallelRunnerError, match="嵌套自举"):
        rp.run_suite(PKG_ROOT, workers=1)


def test_parse_pytest_summary_keeps_subtests_separate() -> None:
    counts = rp.parse_pytest_summary("2933 passed, 10 skipped, 14 subtests passed in 12.3s")
    assert counts["passed"] == 2933
    assert counts["skipped"] == 10
    assert counts["subtests_passed"] == 14


def test_windows_worker_cap_and_path_and_utf8_output(tmp_path) -> None:
    """Windows worker 上限 min(4, cpu_count)，且跨平台中文/UTF-8 输出无 DecodeError。"""
    assert rp.resolve_worker_count(None, os_name="nt", cpu_count=16) == 4
    assert rp.resolve_worker_count(8, os_name="nt", cpu_count=16) == 4
    assert rp.resolve_worker_count(None, os_name="nt", cpu_count=2) == 2
    assert rp.resolve_worker_count(8, os_name="posix", cpu_count=16) == 8

    _mk_mini_repo(tmp_path, {
        "tests/test_win_utf8.py": (
            "def test_cjk_output():\n"
            "    print('中文路径 C:\\\\work\\\\项目 输出正常')\n"
            "    assert True\n"
        ),
    })
    files = rp.discover_test_files(tmp_path)
    assert files == ["tests/test_win_utf8.py"]
    p = subprocess.run(
        [sys.executable, str(RUNNER_PATH), "--root", str(tmp_path), "--workers", "2", "-s"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=_clean_env(), timeout=60,
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert "1 passed" in p.stdout
    assert "Parallel summary:" in p.stdout
