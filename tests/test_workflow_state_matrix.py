#!/usr/bin/env python3
"""`atlas workflow` 任务状态 × 命令矩阵（`RFC-20261205-02`）。

只锁**现有运行时行为**，不改运行期状态机：
- `dispatch` 接受 `todo` / `in_progress`，拒绝 `completed` 与其余未知值；
- `plan` 写出的权威词 = `todo`（D204 / `RFC-20261122-07` N1）；
- 走查门 `ACTIVE_STATUSES` 与运行期词表一致（`todo` 在扫、`planning` 走遗留态）。
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_workflow.py"
WALK = PKG_ROOT / "validators" / "validate_walkthrough.py"


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=60)


def make_project(root: Path) -> Path:
    (root / "product" / "facts").mkdir(parents=True, exist_ok=True)
    (root / "product" / "facts" / "home-facts.md").write_text(
        "# 首页 PRD\n\n| AC ID | 验收断言 |\n|---|---|\n| AC-HOME-001 | 首页标题展示 |\n",
        encoding="utf-8")
    return root


def make_req(root: Path, slug: str = "auto-req") -> str:
    req = root / "product" / "requirements" / slug
    req.mkdir(parents=True, exist_ok=True)
    (req / "requirement.md").write_text(
        "# 需求\n\n**类型**：初始需求\n**状态**：已确认\n\n## 1. 背景与目标\n\n"
        "落实 AC-HOME-001\n", encoding="utf-8")
    (req / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-01 | — | — | 落实 AC-HOME-001 |\n\n条目总数：1\n", encoding="utf-8")
    return f"product/requirements/{slug}"


def _set_status(task_dir: Path, status: str) -> None:
    p = task_dir / "task.json"
    meta = json.loads(p.read_text(encoding="utf-8"))
    meta["status"] = status
    p.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")


def test_plan_writes_authoritative_todo(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, "plan", "--unit", "T-01", "--requirement", make_req(root))
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas" / "tasks" / "T-01" / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["status"] == "todo"


@pytest.mark.parametrize(("status", "ok", "fragment"), [
    ("todo", True, ""),
    ("in_progress", True, ""),
    ("completed", False, "completed"),
    ("planning", False, "不可派发"),
    ("in-progress", False, "不可派发"),
    ("blocked", False, "不可派发"),
])
def test_dispatch_status_matrix(tmp_path: Path, status: str, ok: bool, fragment: str) -> None:
    root = make_project(tmp_path)
    run(root, "plan", "--unit", "T-02", "--requirement", make_req(root))
    task_dir = root / ".atlas" / "tasks" / "T-02"
    _set_status(task_dir, status)

    p = run(root, "dispatch", "--unit", "T-02")
    if ok:
        assert p.returncode == 0, p.stdout + p.stderr
        assert (task_dir / "dispatch.md").is_file()
        assert json.loads((task_dir / "task.json").read_text(encoding="utf-8"))["status"] == "in_progress"
    else:
        assert p.returncode != 0, p.stdout + p.stderr
        assert fragment in (p.stdout + p.stderr)


def test_walkthrough_status_vocabulary_matches_runtime() -> None:
    spec = importlib.util.spec_from_file_location("validate_walkthrough_matrix", WALK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.ACTIVE_STATUSES == {"todo", "in_progress"}
    assert mod.LEGACY_STATUSES == {"planning"}
    assert mod.ARCHIVED_STATUSES == {"completed"}
    # 旧词表与主扫集不得重叠：重叠会让遗留分支永远走不到
    assert not (mod.ACTIVE_STATUSES & mod.LEGACY_STATUSES)
