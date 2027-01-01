#!/usr/bin/env python3
"""RFC-20261222-01：requirement 模式唯一入口、状态门 A、活跃无根卡硬拒与 migrate-legacy。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_workflow.py"
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support.guarded_continuation import WriteLock  # noqa: E402
from _support.workflow_causes import load_attempts  # noqa: E402
from _support.workflow_plan import (  # noqa: E402
    PlanError, read_requirement_fields, requirement_card_gate, write_task_card,
)
from _support.workflow_verify import coverage_matrix_findings  # noqa: E402
from _support.bug_backflow import validate_backflow  # noqa: E402


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=60)


def make_project(root: Path) -> Path:
    (root / "product" / "facts").mkdir(parents=True, exist_ok=True)
    (root / "product" / "facts" / "home-facts.md").write_text(
        "# 首页\n\n| AC ID | 验收断言 |\n|---|---|\n| AC-HOME-001 | x |\n",
        encoding="utf-8")
    return root


def write_req(root: Path, slug: str = "req-one", *, status: str | None = "已确认",
              body: str = "实现 AC-HOME-001", kind: str = "初始需求") -> Path:
    req = root / "product" / "requirements" / slug
    req.mkdir(parents=True, exist_ok=True)
    lines = [f"# {slug}", "", f"**类型**：{kind}"]
    if status is not None:
        lines.append(f"**状态**：{status}")
    lines += ["", "## 1. 背景与目标", "", body]
    (req / "requirement.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (req / "items.md").write_text(
        "# 需求条目表\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-01 | — | — | 实现 AC-HOME-001 |\n\n条目总数：1\n", encoding="utf-8")
    return req


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(root), check=True, capture_output=True)


def make_git_project(root: Path) -> Path:
    make_project(root)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init")
    return root


def _card(root: Path, unit: str, meta: dict) -> Path:
    d = root / ".atlas" / "tasks" / unit
    d.mkdir(parents=True, exist_ok=True)
    payload = {"id": unit, "title": unit, "status": "in_progress", "depends_on": [],
               "affected_domains": [], "acs": [], "created_at": "2026-11-01"}
    payload.update(meta)
    (d / "task.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                 encoding="utf-8")
    (d / "prd.md").write_text("# 卡\n", encoding="utf-8")
    return d


# ── workflow requirement 命令 ──────────────────────────────────────────────────

def test_workflow_requirement_creates_root_and_items(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, "requirement", "--slug", "req-one", "--json",
            "--text", "- 实现 AC-HOME-001\n1. 补充第二项")
    assert p.returncode == 0, p.stderr
    payload = json.loads(p.stdout)
    assert payload == {"status": "ok", "slug": "req-one",
                       "requirement_root": "product/requirements/req-one",
                       "items": 2, "written": True}
    req = root / "product" / "requirements" / "req-one"
    fields = read_requirement_fields(req)
    assert fields["类型"] == "初始需求" and fields["状态"] == "候选"
    assert fields["affected_domains"] == "" and fields["fact_snapshot"] == "无"
    assert fields["affects_global_fact"] == "否"
    items = (req / "items.md").read_text(encoding="utf-8")
    assert "| ID | 页码 | 章节 | 原文 |" in items
    assert "| R-01 | — | — | 实现 AC-HOME-001 |" in items
    assert "| R-02 | — | — | 补充第二项 |" in items
    assert "条目总数：2" in items
    # 无结构化行 ⇒ 正文非标题非空行逐行
    p2 = run(root, "requirement", "--slug", "req-two", "--text",
             "# 标题\n第一行正文\n\n第二行正文\n")
    assert p2.returncode == 0, p2.stderr
    items2 = (root / "product/requirements/req-two/items.md").read_text(encoding="utf-8")
    assert "| R-01 | — | — | 第一行正文 |" in items2
    assert "| R-02 | — | — | 第二行正文 |" in items2
    assert "条目总数：2" in items2


def test_workflow_requirement_file_validation_and_dry_run(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    src = root / "req.txt"
    src.write_text("- 来自文件\n", encoding="utf-8")
    p_dry = run(root, "requirement", "--slug", "from-file", "--from-file", "req.txt",
                "--dry-run", "--json")
    assert p_dry.returncode == 0, p_dry.stderr
    payload = json.loads(p_dry.stdout)
    assert payload["written"] is False and payload["items"] == 1
    assert not (root / "product" / "requirements" / "from-file").exists()
    p = run(root, "requirement", "--slug", "from-file", "--from-file", "req.txt")
    assert p.returncode == 0, p.stderr
    assert (root / "product/requirements/from-file/requirement.md").is_file()

    # 已有/保留名/非法 slug/symlink 碰撞
    assert run(root, "requirement", "--slug", "from-file", "--text", "x").returncode == 2
    assert run(root, "requirement", "--slug", "archive", "--text", "x").returncode == 2
    assert run(root, "requirement", "--slug", "bad/slug", "--text", "x").returncode == 2
    # 条目原文含未转义 `|` / 0 条 / >999 条
    p_pipe = run(root, "requirement", "--slug", "pipe", "--text", "- 甲 | 乙")
    assert p_pipe.returncode == 2 and "|" in p_pipe.stderr
    assert not (root / "product/requirements/pipe").exists()
    p_zero = run(root, "requirement", "--slug", "zero", "--text", "# 只有标题\n")
    assert p_zero.returncode == 2
    too_many = "\n".join(f"- 条目{i}" for i in range(1000))
    p_many = run(root, "requirement", "--slug", "many", "--text", too_many)
    assert p_many.returncode == 2 and "999" in p_many.stderr
    # 归档同名拒绝
    arch = root / "product" / "requirements" / "archive" / "2026-11" / "archived"
    arch.mkdir(parents=True)
    (arch / "requirement.md").write_text("# a\n", encoding="utf-8")
    assert run(root, "requirement", "--slug", "archived", "--text", "x").returncode == 2


def test_workflow_requirement_write_lock_scope(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    with WriteLock(root, holder="test-holder"):
        assert run(root, "requirement", "--slug", "dry-lock", "--text", "- x",
                   "--dry-run").returncode == 0
        assert run(root, "requirement", "--slug", "write-lock", "--text", "- x").returncode == 2
    assert run(root, "requirement", "--slug", "write-lock", "--text", "- x").returncode == 0


# ── plan 入口 / 状态门 A ─────────────────────────────────────────────────────

def test_plan_requirement_only_entry_and_status_gate(tmp_path: Path) -> None:
    """**M359**：摘 `plan` 唯一入口/状态门守卫（缺 --requirement 与 plan 门 A）⇒ 本钉红。"""
    root = make_project(tmp_path)
    req = write_req(root, "good", status="已确认")
    p_none = run(root, "plan", "--unit", "T-N")
    assert p_none.returncode == 2 and "缺少 --requirement" in p_none.stderr
    p_text = run(root, "plan", "--unit", "T-T", "--requirement", "直接文本")
    assert p_text.returncode == 2 and "已退役" in p_text.stderr
    plain = root / "plain.txt"
    plain.write_text("直接文件", encoding="utf-8")
    p_file = run(root, "plan", "--unit", "T-F", "--requirement", "plain.txt")
    assert p_file.returncode == 2 and "普通文件" in p_file.stderr
    assert not (root / ".atlas/tasks/T-T").exists()
    assert not (root / ".atlas/tasks/T-F").exists()

    p_ok = run(root, "plan", "--unit", "T-OK", "--requirement",
               "product/requirements/good", "--json")
    assert p_ok.returncode == 0, p_ok.stderr
    payload = json.loads(p_ok.stdout)
    assert payload["split_source"] == "requirement"
    assert payload["requirement"]["status"] == "已确认"

    for idx, (status, fragment) in enumerate((
            ("候选", "已确认"), (None, "缺失"), ("已收口", "已收口"), ("乱写", "已确认/已拆"))):
        r = write_req(root, f"st-{idx}", status=status)
        p = run(root, "plan", "--unit", "T-GATE", "--requirement",
                f"product/requirements/{r.name}")
        assert p.returncode == 2, p.stdout + p.stderr
        assert fragment in p.stderr
        if status == "已收口":
            assert "置回" not in p.stderr and "已确认" not in p.stderr
        assert not (root / ".atlas/tasks/T-GATE").exists()

    # 归档回落同样过门 A：已收口 ⇒ exit2
    ar = write_req(root, "arch-closed", status="已收口")
    month = root / "product" / "requirements" / "archive" / "2026-11"
    month.mkdir(parents=True)
    ar.rename(month / "arch-closed")
    p_arch = run(root, "plan", "--unit", "T-ARCH", "--requirement", "arch-closed")
    assert p_arch.returncode == 2 and "已收口" in p_arch.stderr
    assert not (root / ".atlas/tasks/T-ARCH").exists()


def test_run_dry_run_validates_requirement_first(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, "run", "--unit", "T-R", "--dry-run")
    assert p.returncode == 2 and "缺少 --requirement" in p.stderr
    p2 = run(root, "run", "--unit", "T-R", "--requirement", "文本", "--dry-run")
    assert p2.returncode == 2 and "已退役" in p2.stderr
    write_req(root, "cand", status="候选")
    p3 = run(root, "run", "--unit", "T-R", "--requirement", "product/requirements/cand",
             "--dry-run")
    assert p3.returncode == 2 and "候选" in p3.stderr
    write_req(root, "ok", status="已确认")
    p4 = run(root, "run", "--unit", "T-R", "--requirement", "product/requirements/ok",
             "--dry-run")
    assert p4.returncode == 0 and "dry-run" in p4.stdout
    assert not (root / ".atlas/tasks").exists()


def test_plan_rejects_active_legacy_no_root_card(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    write_req(root)
    _card(root, "T-OLD", {})
    _card(root, "T-OLD-01", {})
    p = run(root, "plan", "--unit", "T-OLD", "--requirement", "product/requirements/req-one")
    assert p.returncode == 2
    assert "活跃旧直填卡" in p.stderr and "migrate-legacy" in p.stderr
    p2 = run(root, "plan", "--unit", "T-OLD", "--requirement",
             "product/requirements/req-one", "--prune-orphans")
    assert p2.returncode == 2
    assert (root / ".atlas/tasks/T-OLD-01/task.json").is_file()


# ── verify / finish 门 ────────────────────────────────────────────────────────

def test_verify_finish_reject_active_legacy_card_uncharged_and_force_no_bypass(
        tmp_path: Path) -> None:
    """**M360**：摘活跃无根卡 verify/finish `requirement_mode_required` 门（含 uncharged/rc2/--force 不绕）⇒ 本钉红。"""
    root = make_git_project(tmp_path)
    _card(root, "T-OLD", {})
    _card(root, "T-SOL", {"meta": {"solution": "demo", "requirement": "REQ-001",
                                    "member": "web"}})
    (root / "src" / "a.ts").write_text("export const a = 2\n", encoding="utf-8")
    _git(root, "add", "src/a.ts")
    p = run(root, "verify", "--unit", "T-OLD", "--json")
    assert p.returncode == 2
    assert "requirement_mode_required" in p.stdout + p.stderr
    rows, _ = load_attempts(root / ".atlas/tasks", "T-OLD")
    assert len(rows) == 1 and rows[0]["cause"] == "requirement_mode_required"
    assert rows[0]["charged"] is False
    # dry-run 只读判不记账
    p_dry = run(root, "verify", "--unit", "T-OLD", "--dry-run", "--json")
    assert p_dry.returncode == 2
    rows2, _ = load_attempts(root / ".atlas/tasks", "T-OLD")
    assert len(rows2) == 1
    # solution 成员旧卡指引 task create --apply，不得指向不存在的 solution requirement migrate
    p_sol = run(root, "verify", "--unit", "T-SOL")
    assert p_sol.returncode == 2
    err = p_sol.stdout + p_sol.stderr
    assert "atlas solution task create --requirement REQ-001 --apply" in err
    assert "solution requirement migrate" not in err
    # finish --force 不绕；dry-run 也不绕且不记账
    f = run(root, "finish", "--unit", "T-OLD", "--force", "--json")
    assert f.returncode == 2
    assert "requirement_mode_required" in f.stdout + f.stderr
    f_dry = run(root, "finish", "--unit", "T-OLD", "--dry-run")
    assert f_dry.returncode == 2 and "缺 requirement_root" in f_dry.stderr
    fr, _ = load_attempts(root / ".atlas/tasks", "T-OLD")
    assert [r["cmd"] for r in fr] == ["verify", "finish"]
    assert all(r["charged"] is False for r in fr)


def test_verify_missing_card_no_attempts_file_and_broken_ledger_environment(
        tmp_path: Path) -> None:
    root = make_git_project(tmp_path)
    p = run(root, "verify", "--unit", "NO-CARD")
    assert p.returncode == 2 and "任务卡不存在" in p.stderr
    assert not (root / ".atlas/tasks/NO-CARD/attempts.jsonl").exists()
    # 坏账本 ⇒ environment rc2（不裸崩）
    bad = root / ".atlas/tasks/BAD/task.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("{oops", encoding="utf-8")
    p2 = run(root, "verify", "--unit", "BAD")
    assert p2.returncode == 2
    assert "Traceback" not in p2.stderr
    rows, _ = load_attempts(root / ".atlas/tasks", "BAD")
    assert rows and rows[-1]["cause"] == "environment" and rows[-1]["charged"] is False


def test_verify_finish_status_gate_layers_and_unresolvable_root(tmp_path: Path) -> None:
    root = make_git_project(tmp_path)
    req = write_req(root, "cand", status="候选")
    _card(root, "T-CAND", {"requirement_root": "product/requirements/cand"})
    (root / "src" / "a.ts").write_text("export const a = 3\n", encoding="utf-8")
    _git(root, "add", "src/a.ts")
    p = run(root, "verify", "--unit", "T-CAND")
    assert p.returncode == 2 and "候选" in p.stderr
    assert "requirement_unconfirmed" in json.loads(
        run(root, "verify", "--unit", "T-CAND", "--json").stdout)["paused_reason"]
    f = run(root, "finish", "--unit", "T-CAND")
    assert f.returncode == 2 and "候选" in f.stderr
    assert "requirement_unconfirmed" in json.loads(
        run(root, "finish", "--unit", "T-CAND", "--json").stdout)["paused_reason"]

    # 已收口：verify/finish 放行（不因状态门拦），plan 硬拒
    closed = write_req(root, "closed", status="已收口")
    _card(root, "T-CLOSED", {"requirement_root": "product/requirements/closed"})
    p_closed = run(root, "verify", "--unit", "T-CLOSED")
    assert "启动独立质检管线" in p_closed.stdout
    assert "requirement_unconfirmed" not in p_closed.stderr
    gate = requirement_card_gate(root, {"id": "T-CLOSED",
                                        "requirement_root": "product/requirements/closed"},
                                 phase="verify")
    assert gate["ok"] is True
    assert requirement_card_gate(
        root, {"id": "T-CLOSED", "requirement_root": "product/requirements/closed"},
        phase="plan")["cause"] == "requirement_unconfirmed"

    # root 不可解析
    _card(root, "T-GONE", {"requirement_root": "product/requirements/gone"})
    p_gone = run(root, "verify", "--unit", "T-GONE")
    assert p_gone.returncode == 2 and "无法解析" in p_gone.stderr
    assert "requirement_root_unresolvable" in json.loads(
        run(root, "verify", "--unit", "T-GONE", "--json").stdout)["paused_reason"]
    assert requirement_card_gate(root, {"id": "T-GONE",
                                        "requirement_root": "product/requirements/gone"},
                                 phase="finish")["cause"] == "requirement_root_unresolvable"


def test_archived_old_card_is_skipped_by_finish_gate(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    d = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-ARCH-OLD"
    d.mkdir(parents=True)
    (d / "task.json").write_text(json.dumps({
        "id": "T-ARCH-OLD", "title": "old", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-10-01",
    }), encoding="utf-8")
    p = run(root, "finish", "--unit", "T-ARCH-OLD", "--dry-run")
    assert p.returncode == 0, p.stderr
    assert "requirement_mode_required" not in p.stderr


# ── migrate-legacy ───────────────────────────────────────────────────────────

def _legacy_project(root: Path) -> Path:
    make_project(root)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init")
    card = root / ".atlas" / "tasks" / "T-OLD"
    card.mkdir(parents=True)
    meta = {
        "id": "T-OLD", "title": "旧卡标题", "status": "in_progress", "depends_on": [],
        "affected_domains": ["home"], "acs": ["AC-HOME-001"],
        "created_at": "2026-11-01", "paths": ["src/a"], "verify_attempts_tier": "常规",
        "custom_unknown": {"keep": [1, 2]},
        "resolves_incidents": ["INC-20261125-001"], "doc_ids": ["DOC-x"],
        "classification_required": True,
    }
    (card / "task.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (card / "prd.md").write_text(
        "# 任务需求卡 — 旧卡标题\n\n"
        "**任务编号**：`T-OLD`  \n"
        "**前置依赖**：`无`  \n"
        "**影响业务域**：`home`\n\n"
        "<!-- ATLAS:START -->\n"
        "atlas-acceptance: AC-HOME-001\n"
        "<!-- ATLAS:END -->\n\n"
        "## 1. 任务背景与目标\n旧正文第一行\n旧正文第二行\n\n"
        "## 2. 确认口径与证据台账 (Confirmed)\n\n"
        "| 确认项 | 确认口径 | 证据状态 | 证据指针 |\n|---|---|---|---|\n"
        "| 验收基准 AC-HOME-001 | 满足 | pending | N/A |\n"
        "| 人工补充项 | 保留 | verified | 人工证据 |\n\n"
        "## 3. 变更范围与完成定义\n- [ ] 人工勾选行\n",
        encoding="utf-8")
    (card / "requirement-items.md").write_text(
        "# 需求条目表\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-01 | p1 | §1 | 旧原文一 |\n"
        "| R-02 | p2 | §2 | 旧原文二 |\n\n条目总数：2\n", encoding="utf-8")
    (card / "coverage-matrix.md").write_text(
        "| ID | PRD | 设计文档 | 实现 | E2E |\n|---|---|---|---|---|\n"
        "| R-01 | 覆盖（a） | 不涉及（无） | 覆盖（b） | 不涉及（无） |\n"
        "| R-02 | 不涉及（无） | 不涉及（无） | 不涉及（无） | 不涉及（无） |\n",
        encoding="utf-8")
    return root


def test_migrate_legacy_apply_preserves_keys_and_non_section1(tmp_path: Path) -> None:
    """**M361**：摘 `migrate-legacy` 转换/merge 键保留/幂等守卫 ⇒ 迁移用例红。"""
    root = _legacy_project(tmp_path)
    card = root / ".atlas" / "tasks" / "T-OLD"
    old_task = json.loads((card / "task.json").read_text(encoding="utf-8"))
    old_prd = (card / "prd.md").read_text(encoding="utf-8")
    old_matrix = (card / "coverage-matrix.md").read_bytes()
    # dry-run 不写盘
    p_dry = run(root, "migrate-legacy", "--unit", "T-OLD", "--json")
    assert p_dry.returncode == 0, p_dry.stderr
    assert json.loads(p_dry.stdout)["status"] == "created"
    assert not (root / "product/requirements/t-old").exists()
    assert (card / "task.json").read_text(encoding="utf-8") == json.dumps(
        old_task, ensure_ascii=False, indent=2)
    # apply
    p = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    assert payload["status"] == "created"
    assert payload["slug"] == "T-OLD"
    root_dir = root / "product/requirements/T-OLD"
    assert (root_dir / "requirement.md").is_file()
    assert read_requirement_fields(root_dir)["状态"] == "候选"
    items = (root_dir / "items.md").read_text(encoding="utf-8")
    assert "| R-01 | p1 | §1 | 旧原文一 |" in items
    assert "| R-02 | p2 | §2 | 旧原文二 |" in items
    assert "条目总数：2" in items
    new_task = json.loads((card / "task.json").read_text(encoding="utf-8"))
    assert new_task["requirement_root"] == "product/requirements/T-OLD"
    for key, value in old_task.items():
        assert new_task[key] == value, key
    assert set(new_task) == set(old_task) | {"requirement_root"}
    prd = (card / "prd.md").read_text(encoding="utf-8")
    old_sec1 = old_prd[old_prd.index("## 1."):old_prd.index("## 2.")]
    new_sec1 = prd[prd.index("## 1."):prd.index("## 2.")]
    assert "需求正文唯一住址" in new_sec1 and "旧正文第一行" not in new_sec1
    old_tail = old_prd[old_prd.index("## 2."):]
    new_tail = prd[prd.index("## 2."):]
    assert new_tail == old_tail  # §2/§3 逐字节保留
    assert (card / "requirement-items.legacy.md").read_text(encoding="utf-8").startswith("# 需求条目表")
    claim = (card / "requirement-items.md").read_text(encoding="utf-8")
    assert "| ID | 来源 |" in claim
    assert "| R-01 | product/requirements/T-OLD#R-01 |" in claim
    assert "| R-02 | product/requirements/T-02#R-02 |" not in claim
    assert "领取条目数：2" in claim
    assert (card / "coverage-matrix.md").read_bytes() == old_matrix
    # 幂等跳过
    p_again = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p_again.returncode == 0
    assert json.loads(p_again.stdout)["status"] == "skipped"


def test_migrate_legacy_keeps_relative_links_valid(tmp_path: Path) -> None:
    """issue #128：迁移正文时相对证据链接仍指向同一目标——旧卡 work/ 随正文复制到新落点，
    仓内其它目标改写为等价相对路径，无法解析 / 代码内的引用原样保留并告警。"""
    root = _legacy_project(tmp_path)
    card = root / ".atlas" / "tasks" / "T-OLD"
    other = root / ".atlas" / "tasks" / "T-OTHER"
    other.mkdir(parents=True)
    (other / "note.md").write_text("# 旁证\n", encoding="utf-8")
    (card / "work" / "sub").mkdir(parents=True)
    (card / "work" / "evidence.md").write_text("证据正文\n", encoding="utf-8")
    (card / "work" / "sub" / "shot.png").write_bytes(b"\x89PNG\r\n")
    prd = card / "prd.md"
    text = prd.read_text(encoding="utf-8")
    old_sec1 = "## 1. 任务背景与目标\n旧正文第一行\n旧正文第二行\n"
    assert old_sec1 in text
    text = text.replace(old_sec1, (
        "## 1. 任务背景与目标\n旧正文第一行\n"
        "证据见 [证据](work/evidence.md#一) 与 ![截图](work/sub/shot.png)，"
        "旁证见 [旁证](../T-OTHER/note.md)，外部 [官网](https://example.com/a)，"
        "锚点 [本节](#2-确认口径与证据台账)，缺失 [不存在](work/none.md)，"
        "代码内 `[伪](work/evidence.md)` 不改，\n"
        "```\n[围栏内](work/evidence.md)\n```\n"
        "旧正文第二行\n"))
    prd.write_text(text, encoding="utf-8")

    dry = run(root, "migrate-legacy", "--unit", "T-OLD", "--json")
    assert dry.returncode == 0, dry.stderr
    assert not (root / "product/requirements/T-OLD").exists()
    dry_links = json.loads(dry.stdout).get("links")
    assert dry_links is not None, "dry-run 也要报告链接处理结果"
    assert dry_links["warn"], "无法自动处理的引用须列入告警"

    p = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    new_dir = root / "product/requirements/T-OLD"
    assert (new_dir / "work" / "evidence.md").is_file(), "旧卡 work/ 应随正文复制到新落点"
    doc = (new_dir / "requirement.md").read_text(encoding="utf-8")
    assert "[证据](work/evidence.md#一)" in doc
    assert "![截图](work/sub/shot.png)" in doc
    assert (new_dir / "work" / "evidence.md").read_text(encoding="utf-8") == "证据正文\n"
    assert (new_dir / "work" / "sub" / "shot.png").read_bytes() == b"\x89PNG\r\n"
    assert "[旁证](../../../.atlas/tasks/T-OTHER/note.md)" in doc
    assert "[官网](https://example.com/a)" in doc
    assert "[本节](#2-确认口径与证据台账)" in doc
    assert "[不存在](work/none.md)" in doc
    assert "`[伪](work/evidence.md)`" in doc
    assert "[围栏内](work/evidence.md)" in doc
    assert any("work/none.md" in w["link"] for w in payload["links"]["warn"])
    assert any(w["to"] == "../../../.atlas/tasks/T-OTHER/note.md"
               for w in payload["links"]["rewritten"])

    again = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert json.loads(again.stdout)["status"] == "skipped"
    assert (new_dir / "requirement.md").read_text(encoding="utf-8") == doc


def test_migration_respects_fenced_headings_and_longer_delimiters(tmp_path: Path) -> None:
    root = _legacy_project(tmp_path)
    card = root / ".atlas/tasks/T-OLD"
    prd = card / "prd.md"
    (card / "notes.md").write_text("evidence", encoding="utf-8")
    body = ("正文\n````markdown\n## 示例标题\n```\n[代码](notes.md)\n````\n"
            "~~~md\n## 1. 任务背景与目标\n~~~\n正文结尾")
    prd.write_text(prd.read_text(encoding="utf-8").replace("旧正文第一行\n旧正文第二行", body),
                   encoding="utf-8")
    result = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    new = (root / "product/requirements/T-OLD/requirement.md").read_text(encoding="utf-8")
    assert body in new
    old = prd.read_text(encoding="utf-8")
    assert "正文结尾" not in old and "人工补充项" in old


def test_migration_preserves_code_links_and_rebases_prose(tmp_path: Path) -> None:
    root = _legacy_project(tmp_path)
    card = root / ".atlas/tasks/T-OLD"
    prd = card / "prd.md"
    (card / "notes.md").write_text("evidence", encoding="utf-8")
    code = ("    [literal](notes.md)\n\n"
            "示例 `跨行\n    缩进续行\n[literal](notes.md)\n结束`，"
            "``包含 `\n[literal](notes.md)`` ")
    body = code + "正文 [real](notes.md)"
    prd.write_text(prd.read_text(encoding="utf-8").replace("旧正文第一行\n旧正文第二行", body),
                   encoding="utf-8")
    result = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    doc = (root / "product/requirements/T-OLD/requirement.md").read_text(encoding="utf-8")
    assert code + "正文 [real](../../../.atlas/tasks/T-OLD/notes.md)" in doc
    links = json.loads(result.stdout)["links"]
    assert len(links["rewritten"]) == len(links["warn"]) == 1


def test_migration_rebases_references_and_nested_work_links(tmp_path: Path) -> None:
    from urllib.parse import unquote

    root = _legacy_project(tmp_path)
    card = root / ".atlas/tasks/T-OLD"
    prd = card / "prd.md"
    other = card.parent / "T-OTHER"
    other.mkdir()
    (other / "space file.md").write_text("space", encoding="utf-8")
    (other / "note(v2).md").write_text("brackets", encoding="utf-8")
    (card / "notes.md").write_text("sibling", encoding="utf-8")
    nested = card / "work/sub/index.md"
    nested.parent.mkdir(parents=True)
    nested.write_bytes(b"[side](../../notes.md#details)\r\n[here](../evidence.md)\r\n")
    (card / "work/evidence.md").write_text("copy", encoding="utf-8")
    body = ("[side](notes.md#details)\n[space](<../T-OTHER/space file.md>)\n"
            "[encoded](../T-OTHER/space%20file.md)\n[parens](../T-OTHER/note(v2).md)\n"
            "[ref][source]\n\n[source]: ../T-OTHER/note\\(v2\\).md \"title\"\n"
            "[next][src]\n\n[src]:\n  notes.md\n")
    prd.write_text(prd.read_text(encoding="utf-8").replace("旧正文第一行", body), encoding="utf-8")
    args = ("migrate-legacy", "--unit", "T-OLD", "--json")
    dry = run(root, *args)
    result = run(root, *args, "--apply")
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["links"] == json.loads(dry.stdout)["links"]
    dest = root / "product/requirements/T-OLD"
    new = unquote((dest / "requirement.md").read_text(encoding="utf-8"))
    assert "[side](../../../.atlas/tasks/T-OLD/notes.md#details)" in new
    assert "[src]:\n  ../../../.atlas/tasks/T-OLD/notes.md" in new
    assert new.count("../../../.atlas/tasks/T-OTHER/space file.md") == 2
    assert new.count("../../../.atlas/tasks/T-OTHER/note(v2).md") == 2 and '"title"' in new
    assert (dest / "work/sub/index.md").read_bytes() == (
        b"[side](../../../../../.atlas/tasks/T-OLD/notes.md#details)\r\n[here](../evidence.md)\r\n")
    assert nested.read_bytes().startswith(b"[side](../../notes.md#details)")


def test_migrate_legacy_exempt_and_generated_r01_and_param_guards(tmp_path: Path) -> None:
    root = _legacy_project(tmp_path)
    card = root / ".atlas" / "tasks" / "T-OLD"
    # 豁免标记：零条目、不伪造 R-01、卡领取表写 marker
    (card / "requirement-items.md").write_text(
        "# 需求条目表\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n\n"
        "条目总数：0（本卡无外部需求原件）\n", encoding="utf-8")
    p = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads(p.stdout)["exempt"] is True
    items = (root / "product/requirements/T-OLD/items.md").read_text(encoding="utf-8")
    assert "R-01" not in items and "条目总数：0" in items
    claim = (card / "requirement-items.md").read_text(encoding="utf-8")
    assert "领取条目数：0（本卡不承接需求条目）" in claim

    # 生成 R-01（无条目表/零行非豁免）
    root2 = make_project(tmp_path / "gen")
    _git(root2, "init", "-q")
    _git(root2, "config", "user.email", "t@example.com")
    _git(root2, "config", "user.name", "T")
    c2 = root2 / ".atlas/tasks/T-GEN"
    c2.mkdir(parents=True)
    (c2 / "task.json").write_text(json.dumps({"id": "T-GEN", "title": "生成卡",
                                              "status": "todo"}), encoding="utf-8")
    (c2 / "prd.md").write_text(
        "# x\n## 1. 任务背景与目标\n生成正文\n## 2. 确认\n", encoding="utf-8")
    p2 = run(root2, "migrate-legacy", "--unit", "T-GEN", "--apply", "--json")
    assert p2.returncode == 0, p2.stderr
    payload2 = json.loads(p2.stdout)
    assert payload2["generated"] is True and payload2["items"] == 1
    matrix = (c2 / "coverage-matrix.md").read_text(encoding="utf-8")
    assert "| R-01 |" in matrix

    # 参数组合 / 非法形态 / 互斥
    bad_cases = [
        ("migrate-legacy",),
        ("migrate-legacy", "--unit", "T-OLD", "--all"),
        ("migrate-legacy", "--all", "--slug", "x"),
        ("migrate-legacy", "--all", "--text", "x"),
        ("migrate-legacy", "--slug", "x"),
        ("migrate-legacy", "--unit", "bad id"),
        ("migrate-legacy", "--unit", "T-OLD", "--apply", "--dry-run"),
        ("migrate-legacy", "--unit", "T-OLD", "--text", "x", "--from-file", "y"),
    ]
    for args in bad_cases:
        assert run(root, *args).returncode == 2, args


def test_migrate_legacy_repair_after_partial_and_errors(tmp_path: Path) -> None:
    root = _legacy_project(tmp_path)
    card = root / ".atlas" / "tasks" / "T-OLD"
    old_task = (card / "task.json").read_text(encoding="utf-8")
    # 人为半完成：根已存在且与预期逐字节一致，卡仍无 root
    body = "旧正文第一行\n旧正文第二行"
    from _support.workflow_plan import (  # noqa: E402
        render_requirement_doc, render_requirement_items_md, write_requirement_root_files,
    )
    items = [
        {"id": "R-01", "page": "p1", "section": "§1", "text": "旧原文一"},
        {"id": "R-02", "page": "p2", "section": "§2", "text": "旧原文二"},
    ]
    write_requirement_root_files(
        root, "T-OLD",
        render_requirement_doc(kind="初始需求", status="候选", title="旧卡标题", body=body),
        render_requirement_items_md(items))
    p = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    assert json.loads(p.stdout)["status"] == "repaired"
    # 命中已有根且内容不一致 ⇒ 报错不动
    root3 = _legacy_project(tmp_path / "conflict")
    c3 = root3 / ".atlas/tasks/T-OLD"
    r3 = root3 / "product/requirements/T-OLD"
    r3.mkdir(parents=True)
    (r3 / "requirement.md").write_text(
        "# x\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    (r3 / "items.md").write_text("| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n", encoding="utf-8")
    p3 = run(root3, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p3.returncode == 2 and "不一致" in (p3.stdout + p3.stderr)
    assert "requirement_root" not in json.loads((c3 / "task.json").read_text(encoding="utf-8"))

    # meta.solution 旧卡指向 solution task create --apply
    root4 = make_project(tmp_path / "sol")
    c4 = root4 / ".atlas/tasks/T-SOL"
    c4.mkdir(parents=True)
    (c4 / "task.json").write_text(json.dumps({
        "id": "T-SOL", "title": "x", "status": "todo",
        "meta": {"solution": "demo", "requirement": "REQ-001", "member": "web"},
    }), encoding="utf-8")
    p4 = run(root4, "migrate-legacy", "--unit", "T-SOL", "--apply", "--json")
    assert p4.returncode == 2
    assert "atlas solution task create --requirement REQ-001 --apply" in (p4.stdout + p4.stderr)
    # --all 逐卡独立：坏卡 error 不影响好卡 created，最终 exit2
    alpha = root4 / ".atlas/tasks/A-GOOD"
    alpha.mkdir(parents=True)
    (alpha / "task.json").write_text(json.dumps({"id": "A-GOOD", "title": "good",
                                                 "status": "todo"}), encoding="utf-8")
    (alpha / "prd.md").write_text(
        "# x\n## 1. 任务背景与目标\n正文\n## 2. 确认\n", encoding="utf-8")
    p_all = run(root4, "migrate-legacy", "--all", "--apply", "--json")
    assert p_all.returncode == 2
    results = json.loads(p_all.stdout)["results"]
    by_unit = {r["unit"]: r["status"] for r in results}
    assert by_unit["A-GOOD"] == "created" and by_unit["T-SOL"] == "error"

    # 旧表畸形（ID 非法 / 列数非 4）报错不写
    root5 = _legacy_project(tmp_path / "malformed")
    c5 = root5 / ".atlas/tasks/T-OLD"
    (c5 / "requirement-items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| X-1 | p1 | s | 原文 |\n\n条目总数：1\n",
        encoding="utf-8")
    p5 = run(root5, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
    assert p5.returncode == 2 and "ID" in (p5.stdout + p5.stderr)
    assert not (root5 / "product/requirements/T-OLD").exists()

    # --text 覆盖缺失 §1
    root6 = _legacy_project(tmp_path / "override")
    c6 = root6 / ".atlas/tasks/T-OLD"
    (c6 / "prd.md").write_text("# x\n没有第一节\n", encoding="utf-8")
    p6 = run(root6, "migrate-legacy", "--unit", "T-OLD", "--text", "覆盖正文",
             "--apply", "--json")
    assert p6.returncode == 0, p6.stderr
    assert "覆盖正文" in (root6 / "product/requirements/T-OLD/requirement.md").read_text(encoding="utf-8")


def test_migrate_legacy_apply_only_holds_write_lock(tmp_path: Path) -> None:
    root = _legacy_project(tmp_path)
    with WriteLock(root, holder="test-holder"):
        p_dry = run(root, "migrate-legacy", "--unit", "T-OLD", "--json")
        assert p_dry.returncode == 0
        p_apply = run(root, "migrate-legacy", "--unit", "T-OLD", "--apply", "--json")
        assert p_apply.returncode == 2 and "写链互斥锁冲突" in p_apply.stderr
    assert not (root / "product/requirements/T-OLD").exists()


# ── write_task_card merge / partial prd / extra_meta ─────────────────────────

def test_write_task_card_merge_preserves_unknown_keys_and_partial_prd(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    card = root / ".atlas/tasks/T-M"
    write_task_card(card, {
        "id": "T-M", "title": "卡1", "acs": ["AC-HOME-001"], "depends_on": [],
        "affected_domains": ["home"], "details": "旧详情",
    }, requirement_root_rel="product/requirements/req-one")
    meta = json.loads((card / "task.json").read_text(encoding="utf-8"))
    meta["custom_unknown"] = {"keep": True}
    meta["resolves_incidents"] = ["INC-1"]
    meta["assignee"] = "alice"
    meta["status"] = "in_progress"
    (card / "task.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    prd = (card / "prd.md").read_text(encoding="utf-8")
    manual = prd.replace("## 2. 确认口径与证据台账 (Confirmed)",
                         "## 2. 确认口径与证据台账 (Confirmed)\n\n人工备注行")
    manual += "\n## 4. 人工新增节\n普通内容保留\n"
    manual = manual.replace(
        "| 验收基准 AC-HOME-001 | 满足对应断言并经独立审查通过 | pending | N/A |",
        "| 验收基准 AC-HOME-001 | 人工口径 | verified | PR#1 |")
    (card / "prd.md").write_text(manual, encoding="utf-8")
    write_task_card(card, {
        "id": "T-M", "title": "卡2", "acs": ["AC-HOME-001"], "depends_on": ["T-DEP"],
        "affected_domains": ["home"], "details": "新详情行",
    }, requirement_root_rel="product/requirements/req-one",
        extra_meta={"solution": "demo", "requirement": "REQ-1", "member": "web"},
        assignee="bob")
    new_meta = json.loads((card / "task.json").read_text(encoding="utf-8"))
    assert new_meta["custom_unknown"] == {"keep": True}
    assert new_meta["resolves_incidents"] == ["INC-1"]
    assert new_meta["status"] == "in_progress"
    assert new_meta["title"] == "卡2" and new_meta["depends_on"] == ["T-DEP"]
    assert new_meta["assignee"] == "bob"
    assert new_meta["meta"] == {"solution": "demo", "requirement": "REQ-1", "member": "web"}
    new_prd = (card / "prd.md").read_text(encoding="utf-8")
    assert "新详情行" in new_prd and "旧详情" not in new_prd
    assert "人工备注行" in new_prd and "## 4. 人工新增节" in new_prd
    assert "| 验收基准 AC-HOME-001 | 人工口径 | verified | PR#1 |" in new_prd
    assert "**前置依赖**：`T-DEP`" in new_prd
    with pytest.raises(PlanError):
        write_task_card(card, {"id": "T-M", "title": "x", "acs": [],
                               "depends_on": [], "affected_domains": []})


# ── coverage 三态 ─────────────────────────────────────────────────────────────

def test_coverage_matrix_three_states(tmp_path: Path) -> None:
    assert coverage_matrix_findings(tmp_path) == []
    (tmp_path / "requirement-items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | s | x |\n",
        encoding="utf-8")
    legacy = coverage_matrix_findings(tmp_path)
    assert len(legacy) == 1
    assert "旧直填格式已退役" in legacy[0] and "migrate-legacy" in legacy[0]
    (tmp_path / "requirement-items.md").write_text(
        "| ID | 来源 |\n|---|---|\n| R-01 | product/requirements/x#R-01 |\n\n领取条目数：1\n",
        encoding="utf-8")
    findings = coverage_matrix_findings(tmp_path)
    assert len(findings) == 1 and "coverage-matrix.md 不存在" in findings[0]


# ── defect_intent warnings 两态 ───────────────────────────────────────────────

def test_validate_backflow_defect_intent_warnings_and_record_still_fails(
        tmp_path: Path, capsys) -> None:
    root = make_project(tmp_path)
    req = write_req(root, "init-defect", status="已确认", body="缺陷应有行为")
    task = {"id": "T-1", "requirement_root": "product/requirements/init-defect"}
    checked = validate_backflow(root, task)
    assert checked["applicable"] is False and checked["warnings"] == []
    (req / "缺陷报告.md").write_text("报告原文", encoding="utf-8")
    checked2 = validate_backflow(root, task)
    assert checked2["applicable"] is False and checked2["findings"] == []
    assert checked2["warnings"] and "缺陷/变更报告" in checked2["warnings"][0]
    (req / "record.json").write_text("{}", encoding="utf-8")
    checked3 = validate_backflow(root, task)
    assert checked3["applicable"] is True
    assert checked3["cause"] == "bug_backflow_invalid"
    assert checked3["findings"]


def test_finish_prints_defect_intent_warning(tmp_path: Path) -> None:
    root = make_git_project(tmp_path)
    write_req(root, "init-defect", status="已确认", body="缺陷应有行为")
    (root / "product/requirements/init-defect/缺陷报告.md").write_text("报告", encoding="utf-8")
    _card(root, "T-W", {"requirement_root": "product/requirements/init-defect"})
    (root / "product/reviews/2026-11-26-impl-review-T-W").mkdir(parents=True)
    _git(root, "add", "-A")
    result = run(root, "finish", "--unit", "T-W", "--force")
    assert "WARN（缺陷意图）" in result.stderr


def test_unclosed_fence_preserves_manual_sections_on_replan_and_migration(tmp_path: Path) -> None:
    root = _legacy_project(tmp_path)
    card = root / ".atlas/tasks/T-OLD"
    prd = card / "prd.md"
    edited = prd.read_text(encoding="utf-8").replace("旧正文第一行", "~~~text\n旧正文第一行")
    prd.write_bytes(edited.encode())
    before = {p: p.read_bytes() for p in card.iterdir() if p.is_file()}
    for flags in ([], ["--apply"]):
        p = run(root, "migrate-legacy", "--unit", "T-OLD", "--text", "替换正文", *flags)
        assert p.returncode != 0 and "围栏" in p.stdout + p.stderr
        assert not (root / "product/requirements/T-OLD").exists()
    with pytest.raises(PlanError, match="围栏"):
        write_task_card(card, {"id": "T-OLD", "title": "新标题", "acs": [],
                               "depends_on": [], "affected_domains": []},
                        requirement_root_rel="product/requirements/T-OLD")
    assert {p: p.read_bytes() for p in before} == before
