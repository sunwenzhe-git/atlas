#!/usr/bin/env python3
"""批次预检的出厂测试（2026-11-17 账本设计案步 5 / 审计 F1）。

钉住四件事：
  1. 反查命中：模块名 / 相对路径 / 文件名任一出现即命中（过近似方向）；
  2. 窄集：账本正文、装配面各自的固定落点；
  3. 无覆盖必须显式列出，不许静默放过（也不许假装通过）；
  4. 批次范围 = 提交 + 工作树 + 未跟踪；空批次 exit 2 而不是退回 HEAD~1。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PKG_ROOT = TESTS_DIR.parent
for extra in (TESTS_DIR, PKG_ROOT / "scripts"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import preflight  # noqa: E402

NARROW = ("test_canonical_consistency.py", "test_map_anchors.py",
          "test_ledger_snapshot.py", "test_gate_registry.py",
          "test_assembly_surface.py", "test_cli_commands.py",
          "test_project_wiring.py", "test_orchestrator_rehearsal.py",
          "test_release_gate.py", "test_pytest_dispatch.py",
          "test_platform_skips.py", "test_cross_platform_smoke.py")


def _mk_root(tmp: Path) -> Path:
    for d in ("tests", "scripts", "validators", "_support", "docs/map",
              "shared", "bin", ".github/workflows"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    (tmp / "tests" / "test_a.py").write_text(
        'from x import load_module\n'
        'M = load_module("foo")\n'
        'P = "validators/bar.py"\n'
        'Q = "install.py"\n', encoding="utf-8")
    (tmp / "tests" / "test_b.py").write_text(
        'def test_b():\n    assert True\n', encoding="utf-8")
    (tmp / "tests" / "test_dotted.py").write_text(
        'from validators.baz import y\n', encoding="utf-8")
    (tmp / "tests" / "test_import_form.py").write_text(
        'from validators import baz\n', encoding="utf-8")
    (tmp / "tests" / "test_atlas_check.py").write_text(
        'def test_placeholder():\n    pass\n', encoding="utf-8")
    for name in NARROW:
        (tmp / "tests" / name).write_text(
            'def test_placeholder():\n    pass\n', encoding="utf-8")
    (tmp / "tests" / "fixtures" / "platform_collected").mkdir(parents=True, exist_ok=True)
    (tmp / "tests" / "fixtures" / "cross_platform_core").mkdir(parents=True, exist_ok=True)
    (tmp / "tests" / "ci_smoke.list").write_text("tests/test_a.py\n", encoding="utf-8")
    (tmp / "tests" / "platform_skips.json").write_text("{}\n", encoding="utf-8")
    (tmp / "tests" / "_platform.py").write_text("ENV = 'ubuntu-posix'\n", encoding="utf-8")
    (tmp / "tests" / "test_uses_platform.py").write_text("from tests._platform import ENV\n", encoding="utf-8")
    (tmp / "tests" / "fixtures" / "platform_collected" / "windows-native.json").write_text("{}\n", encoding="utf-8")
    (tmp / "tests" / "fixtures" / "cross_platform_core" / "expected_state.json").write_text("{}\n", encoding="utf-8")
    (tmp / "scripts" / "foo.py").write_text("x = 1\n", encoding="utf-8")
    (tmp / "validators" / "bar.py").write_text("y = 1\n", encoding="utf-8")
    (tmp / "validators" / "baz.py").write_text("y = 1\n", encoding="utf-8")
    (tmp / "install.py").write_text("z = 1\n", encoding="utf-8")
    return tmp


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t",
                    "-c", "user.name=t", *args],
                   capture_output=True, text=True,
                   encoding="utf-8", errors="replace", check=True)


def test_maps_module_name_and_path_references(tmp_path):
    """M329：validators 只取窄集、不并路径/点号反查 ⇒ 本用例红。"""
    root = _mk_root(tmp_path)
    mapping, uncovered = preflight.select(
        root, ["scripts/foo.py", "validators/bar.py", "validators/baz.py"])
    assert mapping["scripts/foo.py"] == ["tests/test_a.py"]
    # validators/* 是派生键的源（复盘 R4）：窄集之外还要并上路径/点号反查
    ledger = ["tests/test_canonical_consistency.py", "tests/test_gate_registry.py",
              "tests/test_ledger_snapshot.py", "tests/test_map_anchors.py",
              "tests/test_orchestrator_rehearsal.py"]
    assert mapping["validators/bar.py"] == sorted(ledger + ["tests/test_a.py"])
    assert mapping["validators/baz.py"] == sorted(
        ledger + ["tests/test_dotted.py", "tests/test_import_form.py"])
    assert uncovered == []


def test_changed_test_file_runs_itself(tmp_path):
    root = _mk_root(tmp_path)
    mapping, uncovered = preflight.select(root, ["tests/test_b.py"])
    assert mapping["tests/test_b.py"] == ["tests/test_b.py"]
    assert uncovered == []


def test_test_change_also_selects_sync_artifacts_when_present(tmp_path):
    """C1 联动税：仓内有 test_sync_artifacts 时，改测试/平台夹具会把它并进命中集。"""
    root = _mk_root(tmp_path)
    (root / "tests" / "test_sync_artifacts.py").write_text(
        "def test_sync_artifacts_check_green_on_current_repo():\n    pass\n", encoding="utf-8")
    mapping, uncovered = preflight.select(
        root,
        ["tests/test_b.py", "tests/platform_skips.json",
         "tests/fixtures/platform_collected/windows-native.json", "shared/gates.md"],
    )
    assert uncovered == []
    assert mapping["tests/test_b.py"] == ["tests/test_b.py", "tests/test_sync_artifacts.py"]
    assert "tests/test_sync_artifacts.py" in mapping["tests/platform_skips.json"]
    assert "tests/test_sync_artifacts.py" in mapping[
        "tests/fixtures/platform_collected/windows-native.json"]
    assert "tests/test_sync_artifacts.py" in mapping["shared/gates.md"]


def test_deleted_changed_test_file_is_not_selected(tmp_path):
    """批次里已删除的测试文件不得进入 pytest 参数（否则 exit 4 而非用例失败）。"""
    root = _mk_root(tmp_path)
    mapping, uncovered = preflight.select(root, ["tests/test_gone.py"])
    assert "tests/test_gone.py" not in mapping
    assert "tests/test_gone.py" in uncovered


def test_ledger_and_assembly_narrow_sets(tmp_path):
    root = _mk_root(tmp_path)
    mapping, _ = preflight.select(
        root, ["DESIGN.md", "shared/gates.md", "docs/map/index.md",
               "scripts/atlas_check.py", "validators/validate_x.py",
               "install.py", ".github/workflows/tests.yml"])
    ledger = ["tests/test_canonical_consistency.py", "tests/test_ledger_snapshot.py",
              "tests/test_map_anchors.py", "tests/test_gate_registry.py",
              "tests/test_orchestrator_rehearsal.py"]
    assembly = [
        "tests/test_assembly_surface.py", "tests/test_cli_commands.py",
        "tests/test_project_wiring.py", "tests/test_orchestrator_rehearsal.py",
        "tests/test_release_gate.py", "tests/test_pytest_dispatch.py",
        "tests/test_platform_skips.py", "tests/test_cross_platform_smoke.py",
    ]
    assert mapping["DESIGN.md"] == sorted(ledger)
    assert mapping["shared/gates.md"] == sorted(ledger)
    # 派生源改动必须触发账本测试（复盘 R4/C4/B2：改源必改派生值）；
    # atlas_check 另并上定向专测；validators 的专测由路径/点号反查并入。
    assert mapping["scripts/atlas_check.py"] == sorted(ledger + ["tests/test_atlas_check.py"])
    assert mapping["validators/validate_x.py"] == sorted(ledger)
    assert mapping["install.py"] == sorted(assembly)
    assert mapping[".github/workflows/tests.yml"] == sorted(assembly)


def test_cross_platform_manifest_and_fixture_mappings(tmp_path):
    """ci_smoke.list / platform_skips.json / platform_collected / cross_platform_core / _platform 均精确映射。"""
    root = _mk_root(tmp_path)
    mapping, uncovered = preflight.select(
        root,
        [
            "tests/ci_smoke.list",
            "tests/platform_skips.json",
            "tests/fixtures/platform_collected/windows-native.json",
            "tests/fixtures/cross_platform_core/expected_state.json",
            "tests/_platform.py",
        ],
    )
    assert uncovered == []
    assert mapping["tests/ci_smoke.list"] == ["tests/test_pytest_dispatch.py"]
    assert mapping["tests/platform_skips.json"] == [
        "tests/test_platform_skips.py",
        "tests/test_pytest_dispatch.py",
    ]
    assert mapping["tests/fixtures/platform_collected/windows-native.json"] == [
        "tests/test_platform_skips.py"
    ]
    assert mapping["tests/fixtures/cross_platform_core/expected_state.json"] == [
        "tests/test_cross_platform_smoke.py"
    ]
    assert set(mapping["tests/_platform.py"]) == {
        "tests/test_platform_skips.py",
        "tests/test_uses_platform.py",
    }


def test_t3_hint_on_judgement_surface(tmp_path, capsys):
    """判据面改动打印非阻断 T3 提示；普通测试改动不打印（RFC-20261204-02 §6）。"""
    root = _mk_root(tmp_path)
    assert preflight.main(["--root", str(root), "--files", "validators/bar.py",
                           "--list"]) == 0
    assert "[T3]" in capsys.readouterr().out
    assert preflight.main(["--root", str(root), "--files", "tests/test_b.py",
                           "--list"]) == 0
    assert "[T3]" not in capsys.readouterr().out


def test_uncovered_file_is_explicit(tmp_path, capsys):
    root = _mk_root(tmp_path)
    rc = preflight.main(["--root", str(root), "--files", "scripts/brand_new.py",
                         "--list"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "[无覆盖]" in out and "scripts/brand_new.py" in out


def test_empty_batch_exits_2(tmp_path, capsys):
    root = _mk_root(tmp_path)
    assert preflight.main(["--root", str(root), "--files"]) == 2
    assert "批次为空" in capsys.readouterr().out


def test_list_does_not_run_pytest(tmp_path, capsys, monkeypatch):
    root = _mk_root(tmp_path)

    def _boom(*a, **k):  # 一旦调用就说明 --list 失效
        raise AssertionError("--list 不应执行 pytest")
    monkeypatch.setattr(preflight.subprocess, "run", _boom)
    assert preflight.main(["--root", str(root), "--files", "scripts/foo.py",
                           "--list"]) == 0
    assert "tests/test_a.py" in capsys.readouterr().out


def test_changed_files_covers_commit_worktree_and_untracked(tmp_path):
    root = _mk_root(tmp_path)
    (root / "tests" / "test_a.py").write_text("x = 0\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    (root / "tests" / "test_a.py").write_text("x = 1\n", encoding="utf-8")
    (root / "scripts" / "new_untracked.py").write_text("n = 1\n", encoding="utf-8")
    assert preflight.changed_files(root, "HEAD") == [
        "scripts/new_untracked.py", "tests/test_a.py"]
    _git(root, "add", "tests/test_a.py")
    _git(root, "commit", "-q", "-m", "batch")
    assert preflight.changed_files(root, "HEAD~1") == [
        "scripts/new_untracked.py", "tests/test_a.py"]


def test_require_tests_flag_makes_uncovered_batch_exit_2(tmp_path, capsys):
    """RFC-20261224-02：`--require-tests` 把「没有可运行的测试」变成 rc 2（发版闸用）；
    不带旗标保持 rc 0（CI push/PR 既有入口）；`--list` 早返回仍 0。"""
    root = _mk_root(tmp_path)
    rc = preflight.main(["--root", str(root), "--files", "scripts/brand_new.py",
                         "--require-tests"])
    assert rc == 2
    out = capsys.readouterr().out
    assert "未验证" in out and "无法界定" in out
    rc_plain = preflight.main(["--root", str(root), "--files", "scripts/brand_new.py"])
    assert rc_plain == 0
    rc_list = preflight.main(["--root", str(root), "--files", "scripts/brand_new.py",
                              "--list", "--require-tests"])
    assert rc_list == 0


def test_preflight_routes_four_plus_files_to_run_parallel_and_preserves_guards(
    tmp_path, capsys, monkeypatch
):
    """M468：>=4 文件默认分流 run_parallel.py（无 "--"/无冗余 "-q"/显式 --root），保重入/--serial/rc=2/缺件回退。"""
    import shutil

    root = _mk_root(tmp_path)
    extra_files = ["tests/test_b.py", "tests/test_p2.py", "tests/test_p3.py", "tests/test_p4.py"]
    for rel in extra_files[1:]:
        (root / rel).write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    # 夹具仓无 tests/run_parallel.py ⇒ 自动回退单进程 pytest
    monkeypatch.delenv("ATLAS_RUN_PARALLEL_ACTIVE", raising=False)
    real_run = subprocess.run
    seen_cmds: list[list[str]] = []

    def _fake_run(cmd, cwd=None, **kw):  # noqa: ARG001
        seen_cmds.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(preflight.subprocess, "run", _fake_run)
    assert preflight.main(["--root", str(root), "--files", *extra_files]) == 0
    assert seen_cmds[-1][:3] == [sys.executable, "-m", "pytest"]

    # 放入真实 run_parallel.py 后，>=4 文件默认委托 run_parallel.py（无 "--"/无冗余 "-q"/带 --root）
    shutil.copyfile(PKG_ROOT / "tests" / "run_parallel.py", root / "tests" / "run_parallel.py")
    assert preflight.main(["--root", str(root), "--files", *extra_files]) == 0
    cmd = seen_cmds[-1]
    assert "run_parallel.py" in cmd[1]
    assert "--root" in cmd and str(root.resolve()) in cmd
    assert "--" not in cmd
    assert "-q" not in cmd
    assert all(f in cmd for f in extra_files)

    # 真实调用 run_parallel.py --list 验证子集精确等于 4 个 selected 文件（不退化为全量）
    real_list = real_run([*cmd, "--list"], cwd=root, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", check=True)
    listed = sorted(ln.split()[1] for ln in real_list.stdout.splitlines() if ln.strip())
    assert listed == sorted(extra_files), real_list.stdout

    # --jobs 2 透传 --workers 2；--jobs 0 exit 2；--serial 忽略 --jobs
    assert preflight.main(["--root", str(root), "--files", *extra_files, "--jobs", "2"]) == 0
    assert "--workers" in seen_cmds[-1] and "2" in seen_cmds[-1]
    assert preflight.main(["--root", str(root), "--files", *extra_files, "--jobs", "0"]) == 2
    assert preflight.main(["--root", str(root), "--files", *extra_files, "--serial", "--jobs", "2"]) == 0
    assert seen_cmds[-1][:3] == [sys.executable, "-m", "pytest"]

    # 重入守卫：ATLAS_RUN_PARALLEL_ACTIVE=1 走单进程 pytest
    monkeypatch.setenv("ATLAS_RUN_PARALLEL_ACTIVE", "1")
    assert preflight.main(["--root", str(root), "--files", *extra_files]) == 0
    assert seen_cmds[-1][:3] == [sys.executable, "-m", "pytest"]
    monkeypatch.delenv("ATLAS_RUN_PARALLEL_ACTIVE", raising=False)

    # rc == 2 透传（不压成 exit 1 或误报 pytest exit 2）
    monkeypatch.setattr(
        preflight.subprocess, "run", lambda cmd, cwd=None, **kw: subprocess.CompletedProcess(cmd, 2)
    )
    capsys.readouterr()
    assert preflight.main(["--root", str(root), "--files", *extra_files]) == 2
    out = capsys.readouterr().out
    assert "run_parallel exit 2" in out and "pytest exit 2" not in out
