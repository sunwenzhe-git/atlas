#!/usr/bin/env python3
"""Day-0 上手引导、CLI 分层帮助与退役模板清理测试（RFC-20261207-01）。

变异证明：
  M296（摘除 `assembled_unonboarded` 引导或破坏第 0 列顶格输出 ⇒ `test_guidance_assembled_unonboarded_and_column0_format` 红）
  M297（占位符检测退回 raw 文本扫描 ⇒ `test_guidance_ignores_angle_brackets_in_comments` 红）
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
ATLAS_BIN = PKG_ROOT / "bin" / "atlas.js"
INSTALL_PY = PKG_ROOT / "install.py"
STACK_TPL = PKG_ROOT / "templates" / "stack-profile.yaml"
ATLAS_CHECK = PKG_ROOT / "scripts" / "atlas_check.py"

_spec = importlib.util.spec_from_file_location("atlas_check_under_test", ATLAS_CHECK)
ac = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(ac)


def _node_available() -> bool:
    return shutil.which("node") is not None


@pytest.mark.skipif(not _node_available(), reason="需要 node 运行时")
def test_cli_help_grouped_and_preserves_all_commands() -> None:
    p = subprocess.run(["node", str(ATLAS_BIN), "--help"], capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    out = p.stdout
    for heading in ("核心日常命令:", "多仓与迁移命令:", "高阶治理与维护者工具:", "基础命令:"):
        assert heading in out, f"缺少分层标题: {heading}"
    for cmd in (
        "init", "check", "workflow", "change", "bug", "review", "console", "update", "upgrade",
        "solution", "migrate", "e2e", "incident", "docs", "topology", "contracts", "receipt",
        "classify", "calibrate", "metrics", "eval", "report", "version", "help",
        "--profile=audit", "缺陷",
    ):
        assert cmd in out, f"帮助输出丢失关键字: {cmd}"


def test_stack_profile_template_and_installer_remove_retired_graph_probe() -> None:
    tpl = STACK_TPL.read_text(encoding="utf-8")
    assert "backend: cgc" not in tpl
    assert "# graph:" not in tpl

    inst = INSTALL_PY.read_text(encoding="utf-8")
    assert "graph_backend" not in inst
    assert "127.0.0.1:7897" not in inst

    with tempfile.TemporaryDirectory() as td:
        dry = subprocess.run(
            [sys.executable, str(INSTALL_PY), "--target", td, "--dry-run", "--no-wiring"],
            capture_output=True, text=True, timeout=60,
        )
        assert dry.returncode == 0, dry.stdout + dry.stderr
        assert "装配完成。" not in dry.stdout

        real = subprocess.run(
            [sys.executable, str(INSTALL_PY), "--target", td, "--no-wiring"],
            capture_output=True, text=True, timeout=60,
        )
        assert real.returncode == 0, real.stdout + real.stderr
        assert "装配完成。" in real.stdout
        assert "atlas-apply adopt" in real.stdout
        assert "atlas-apply all" in real.stdout
        assert "atlas check --fast" in real.stdout


def test_m333_debris_allows_init_and_project_state_allows_update(tmp_path: Path) -> None:
    """M333：init/update 仍只看 `.atlas` 目录存在 ⇒ debris 卡 init、clone 卡 update，本用例红。"""
    debris = tmp_path / "debris"
    debris.mkdir()
    check = subprocess.run(
        [sys.executable, str(ATLAS_CHECK), "--root", str(debris), "--fast"],
        capture_output=True, text=True, timeout=120)
    assert check.returncode == 0, check.stdout + check.stderr
    assert (debris / ".atlas/runs/check-events.jsonl").is_file()
    init = subprocess.run(
        [sys.executable, str(INSTALL_PY), "--target", str(debris),
         "--no-wiring", "--no-skill"], capture_output=True, text=True, timeout=120)
    assert init.returncode == 0, init.stdout + init.stderr
    assert (debris / ".atlas/VERSION").is_file()

    runs_only = tmp_path / "runs-only"
    (runs_only / ".atlas/runs").mkdir(parents=True)
    update = subprocess.run(
        [sys.executable, str(INSTALL_PY), "--update", "--target", str(runs_only),
         "--no-wiring", "--no-skill"], capture_output=True, text=True, timeout=120)
    assert update.returncode == 1, update.stdout + update.stderr
    assert "尚未装配" in update.stdout + update.stderr

    clone = tmp_path / "clone"
    clone.mkdir()
    assert subprocess.run(
        [sys.executable, str(INSTALL_PY), "--target", str(clone),
         "--no-wiring", "--no-skill"], capture_output=True, text=True, timeout=120).returncode == 0
    for rel in (".atlas/validators", ".atlas/VERSION", ".atlas/MANIFEST.json"):
        path = clone / rel
        if path.is_dir():
            shutil.rmtree(path)
        elif path.is_file():
            path.unlink()
    repaired = subprocess.run(
        [sys.executable, str(INSTALL_PY), "--update", "--target", str(clone),
         "--no-wiring", "--no-skill"], capture_output=True, text=True, timeout=120)
    assert repaired.returncode == 0, repaired.stdout + repaired.stderr
    assert (clone / ".atlas/VERSION").is_file()


def test_guidance_uninstalled_and_source_repo(tmp_path: Path) -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = subprocess.run(
            [sys.executable, str(ATLAS_CHECK), "--root", str(root), "--fast", "--json"],
            capture_output=True, text=True, timeout=60,
        )
        assert p.returncode == 0, p.stdout + p.stderr
        data = json.loads(p.stdout)
        assert data["guidance"]["stage"] == "uninstalled"
        assert "atlas init" in data["guidance"]["next_step"]
        assert ac.payload_violations(data) == []

    # 源包仓根即使已存在 `.atlas/runs/`，也应识别为源包开发态而非已装配仓
    env = dict(os.environ)
    env["ATLAS_ABLATION_HOME"] = str(tmp_path / "ablation-home")
    p_src = subprocess.run(
        [sys.executable, str(ATLAS_CHECK), "--root", str(PKG_ROOT), "--fast", "--json"],
        capture_output=True, text=True, timeout=60, env=env,
    )
    assert p_src.returncode == 0, p_src.stdout + p_src.stderr
    src_data = json.loads(p_src.stdout)
    assert src_data["guidance"]["stage"] == "uninstalled"
    assert "pytest tests/" in src_data["guidance"]["next_step"]
    assert ac.payload_violations(src_data) == []


def test_guidance_assembled_unonboarded_and_column0_format() -> None:
    """M296：摘除 `assembled_unonboarded` 引导或给引导行加两空格缩进 ⇒ 本钉红。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        inst = subprocess.run(
            [sys.executable, str(INSTALL_PY), "--target", str(root), "--no-wiring"],
            capture_output=True, text=True, timeout=60,
        )
        assert inst.returncode == 0, inst.stdout + inst.stderr

        p_json = subprocess.run(
            [sys.executable, str(root / ".atlas" / "scripts" / "atlas_check.py"), "--root", str(root), "--fast", "--json"],
            capture_output=True, text=True, timeout=60,
        )
        assert p_json.returncode == 1, p_json.stdout + p_json.stderr
        data = json.loads(p_json.stdout)
        assert data["guidance"]["stage"] == "assembled_unonboarded"
        assert "/atlas-apply adopt" in data["guidance"]["next_step"]
        assert ac.payload_violations(data) == []

        p_txt = subprocess.run(
            [sys.executable, str(root / ".atlas" / "scripts" / "atlas_check.py"), "--root", str(root), "--fast"],
            capture_output=True, text=True, timeout=60,
        )
        assert p_txt.returncode == 1, p_txt.stdout + p_txt.stderr
        lines = p_txt.stdout.splitlines()
        stage_lines = [l for l in lines if l.startswith("当前阶段:")]
        next_lines = [l for l in lines if l.startswith("建议下一步:")]
        assert len(stage_lines) == 1 and len(next_lines) == 1, lines
        # 守住 `test_atlas_check.py` 对 `startswith("  ")` 门行数量的断言
        indented = [l for l in lines if l.startswith("  ")]
        assert len(indented) == len(data["rows"])


def test_guidance_ignores_angle_brackets_in_comments() -> None:
    """M297：占位符检测若直接扫 raw 文本 ⇒ 含注释 `<...>` 的正常画像误退回未开户，本钉红。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / ".atlas" / "validators").mkdir(parents=True)
        (root / "product").mkdir(parents=True)
        profile_text = (
            "product: DemoApp\n"
            "origin: adopt\n"
            "apps:\n"
            "  - name: web\n"
            "    path: web\n"
            "    kind: frontend\n"
            "    role: landing\n"
            "    stack: web\n"
            "#   endpoint: <OAuth2 表单端点>\n"
            "#   command: <test command>\n"
        )
        (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
        assert ac._profile_has_factory_placeholders(root / "product" / "stack-profile.yaml") is False

        rows = ac.Row()
        rows.add("validate_stack_profile", "ok", "PASS")
        rows.add("validate_structure", "SKIP", "未跑")
        rows.add("validate_facts", "ok", "NA")
        rows.add("validate_e2e_index", "N/A", "未建")
        g_adopt = ac._onboarding_guidance(root, rows)
        assert g_adopt["stage"] == "profile_ready_light"
        assert "atlas workflow plan --unit <ID>" in g_adopt["next_step"]

        rows_gf = ac.Row()
        rows_gf.add("validate_stack_profile", "ok", "PASS")
        rows_gf.add("validate_facts", "FAIL", "缺 product/facts/facts.md")
        g_gf = ac._onboarding_guidance(root, rows_gf)
        assert g_gf["stage"] == "profile_ready_light"
        assert "/atlas-apply all" in g_gf["next_step"]


def test_guidance_layout_error_and_active_states() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "atlas.config.yaml").write_text("assets_root: ../escape\n", encoding="utf-8")
        rows_bad = ac.Row()
        rows_bad.add("项目布局配置", "FAIL", "路径越界")
        g_bad = ac._onboarding_guidance(root, rows_bad)
        assert g_bad["stage"] == "layout_error"

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / ".atlas" / "validators").mkdir(parents=True)
        (root / "product" / "facts").mkdir(parents=True)
        (root / "product" / "facts" / "facts.md").write_text("# Demo\n", encoding="utf-8")
        (root / "product" / "stack-profile.yaml").write_text(
            "product: Demo\norigin: greenfield\napps:\n  - name: web\n    path: web\n    kind: frontend\n    role: landing\n",
            encoding="utf-8",
        )
        rows_ok = ac.Row()
        rows_ok.add("validate_stack_profile", "ok", "PASS")
        rows_ok.add("validate_facts", "ok", "PASS")
        g_ok = ac._onboarding_guidance(root, rows_ok)
        assert g_ok["stage"] == "active"

        rows_fail = ac.Row()
        rows_fail.add("validate_stack_profile", "FAIL", "broken")
        g_fail = ac._onboarding_guidance(root, rows_fail)
        assert g_fail["stage"] == "active"
        assert "Failures Breakdown" in g_fail["next_step"]
