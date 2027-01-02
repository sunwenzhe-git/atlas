#!/usr/bin/env python3
"""Atlas Workflow 自建执行层调度器的单元回归测试 (D204)。

覆盖：
1. Plan 阶段：大任务拆解、生成标准 Task Card (`prd.md` + `task.json`)；
2. Dispatch 阶段：状态流转为 in_progress，生成最小上下文派单包 (`dispatch.md`)；
3. Verify 阶段：参数透传与 staged 调用；
4. Finish 阶段：无合格 review.json 时强制阻断，有合规报告时顺利收口；
5. Status 阶段：任务清单与依赖状态呈现。
6. 需求条目与覆盖（#71/#72/#73）：plan 骨架生成、覆盖矩阵判据词表、条目 ⇄ 矩阵差集对账。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_workflow.py"
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))


def _month() -> str:
    """归档月份目录名（与写入侧同口径：归档当天）。"""
    return date.today().strftime("%Y-%m")


def run(root: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=60, env=e)


def make_clean_project(root: Path) -> Path:
    (root / "product" / "facts").mkdir(parents=True, exist_ok=True)
    (root / "product" / "facts" / "home-facts.md").write_text(
        "# 首页 PRD\n\n| AC ID | 验收断言 |\n|---|---|\n| AC-HOME-001 | 首页标题展示 |\n",
        encoding="utf-8"
    )
    return root


def write_split(req_dir: Path, rows: list[tuple[str, str, str, str]],
                name: str = "split.md") -> Path:
    """写需求节点拆分声明 split.md（RFC-20261221-02；4 列：组 | 条目 | 依赖 | 标题）。"""
    path = req_dir / name
    lines = ["# 拆分声明", "", "| 组 | 条目 | 依赖 | 标题 |", "|---|---|---|---|"]
    lines += [f"| {g} | {e} | {d} | {t} |" for g, e, d, t in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def make_split_root(root: Path, *, slug: str = "demo-req",
                    item_ids: tuple[str, ...] = ("R-01", "R-02"),
                    item_texts: dict[str, str] | None = None,
                    body: list[str] | None = None) -> Path:
    """需求落点夹具（元数据齐全、声明域 demo 并带合法域 delta，过 plan 写回预检、无 WARN），
    可按需覆盖 items.md 原文列。"""
    req = make_requirement_root(
        root, slug=slug, status="已确认", item_ids=item_ids,
        metadata={"primary_domain": "demo", "affected_domains": "demo",
                  "fact_snapshot": "demo → 事实路径"}, body=body)
    if item_texts:
        lines = ["# 落点条目表", "", "| ID | 页码 | 章节 | 原文 |", "|---|---|---|---|"]
        for i in item_ids:
            lines.append(f"| {i} | p1 | §2 | {item_texts.get(i, f'条目原文 {i}')} |")
        (req / "items.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return req


def test_plan_creates_task_card_and_meta(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-01", "--requirement", text_req(root, "请落实 AC-HOME-001 首页标题修改"))
    assert p.returncode == 0, p.stdout + p.stderr

    task_dir = root / ".atlas" / "tasks" / "T-01"
    assert (task_dir / "prd.md").is_file()
    assert (task_dir / "task.json").is_file()

    prd_text = (task_dir / "prd.md").read_text(encoding="utf-8")
    assert "atlas-acceptance: AC-HOME-001" in prd_text
    assert "## 2. 确认口径与证据台账 (Confirmed)" in prd_text
    section = prd_text.split("## 3. 变更范围与完成定义")[1]
    assert "[ ]" not in section and "atlas workflow progress --unit T-01" in section
    assert "未跟踪" in section and "verify` 默认不跑项目测试" in section
    assert "实际执行凭据" in section and "特殊完成条件" in section

    meta = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    assert meta["id"] == "T-01"
    assert meta["status"] == "todo"
    assert "AC-HOME-001" in meta["acs"]


def test_plan_decomposes_multiple_tasks(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "步骤一：改动接口 AC-HOME-001"),
        ("G2", "R-02", "—", "步骤二：前端展示"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr

    t1_dir = root / ".atlas" / "tasks" / "T-02-01"
    t2_dir = root / ".atlas" / "tasks" / "T-02-02"
    assert t1_dir.is_dir() and t2_dir.is_dir()

    meta1 = json.loads((t1_dir / "task.json").read_text(encoding="utf-8"))
    meta2 = json.loads((t2_dir / "task.json").read_text(encoding="utf-8"))
    assert meta1["depends_on"] == []
    assert meta2["depends_on"] == []
    assert meta1["split_group"] == "G1" and meta1["split_entries"] == ["R-01"]
    assert meta1["acs"] == ["AC-HOME-001"]
    claims1 = (t1_dir / "requirement-items.md").read_text(encoding="utf-8")
    assert "| R-01 | product/requirements/demo-req#R-01 |" in claims1
    assert "领取条目数：1" in claims1
    assert "开工前确认" in p.stdout and "实现后、verify 前" in p.stdout
    assert "开工前补全" not in p.stdout
    prd1 = (t1_dir / "prd.md").read_text(encoding="utf-8")
    assert "拆分声明组：G1" in prd1


def test_plan_explicit_dependency_gates_dispatch(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02", "R-03"))
    write_split(req, [
        ("G1", "R-01", "—", "步骤一：建数据表"),
        ("G2", "R-02", "G1", "步骤二：接入接口"),
        ("G3", "R-03", "G1", "步骤三：前端联调"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr

    base = root / ".atlas" / "tasks"
    meta2 = json.loads((base / "T-02-02" / "task.json").read_text(encoding="utf-8"))
    meta3 = json.loads((base / "T-02-03" / "task.json").read_text(encoding="utf-8"))
    assert meta2["depends_on"] == ["T-02-01"]
    assert meta3["depends_on"] == ["T-02-01"]

    p_pick = run(root, "dispatch", "--unit", "T-02")
    assert p_pick.returncode == 0, p_pick.stdout + p_pick.stderr
    assert (base / "T-02-01" / "dispatch.md").is_file()
    assert not (base / "T-02-02" / "dispatch.md").exists()

    p_blocked = run(root, "dispatch", "--unit", "T-02-02")
    assert p_blocked.returncode == 2
    assert "前置依赖未完成" in p_blocked.stderr

    t1_file = base / "T-02-01" / "task.json"
    t1_meta = json.loads(t1_file.read_text(encoding="utf-8"))
    t1_meta["status"] = "completed"
    t1_file.write_text(json.dumps(t1_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    p_ok = run(root, "dispatch", "--unit", "T-02-02")
    assert p_ok.returncode == 0, p_ok.stdout + p_ok.stderr
    assert (base / "T-02-02" / "dispatch.md").is_file()


def test_plan_rejects_unresolvable_dependency(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "步骤一：建数据表"),
        ("G2", "R-02", "Redis 缓存先行", "步骤二：接入接口"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "依赖" in p.stderr and "不在本表声明的组中" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-02-01").exists()


def test_plan_rejects_dependency_cycle(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "G2", "A"),
        ("G2", "R-02", "G1", "B"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "成环" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-02-01").exists()


def test_plan_rejects_self_dependency(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "G1", "A"),
        ("G2", "R-02", "—", "B"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "不能依赖自身" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-02-01").exists()


def test_plan_rejects_out_of_range_index(tmp_path: Path) -> None:
    """split 依赖列只收组 id：未知组 ⇒ PlanError（原越界序号概念消失）。"""
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "G9", "A"),
        ("G2", "R-02", "—", "B"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "不在本表声明的组中" in p.stderr


def test_plan_rejects_dependency_declaration_in_single_card(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-01", "--requirement", text_req(root, "单卡任务\n依赖：01"))
    assert p.returncode == 2
    assert "单卡模式不支持" in p.stderr
    assert "split.md" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-01").exists()


def test_plan_parses_multi_value_dependency_line(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02", "R-03"))
    write_split(req, [
        ("G1", "R-01", "—", "A"),
        ("G2", "R-02", "—", "B"),
        ("G3", "R-03", "G2，G1 G2", "C"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    meta3 = json.loads(
        (root / ".atlas" / "tasks" / "T-02-03" / "task.json").read_text(encoding="utf-8"))
    assert meta3["depends_on"] == ["T-02-02", "T-02-01"]


def test_plan_forward_dependency_gates_dispatch(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02", "R-03"))
    write_split(req, [
        ("G1", "R-01", "G3", "步骤一：收尾"),
        ("G2", "R-02", "—", "步骤二：独立项"),
        ("G3", "R-03", "—", "步骤三：先行项"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    base = root / ".atlas" / "tasks"

    p_pick = run(root, "dispatch", "--unit", "T-02")
    assert p_pick.returncode == 0, p_pick.stdout + p_pick.stderr
    assert (base / "T-02-02" / "dispatch.md").is_file()
    assert not (base / "T-02-01" / "dispatch.md").exists()

    p_blocked = run(root, "dispatch", "--unit", "T-02-01")
    assert p_blocked.returncode == 2
    assert "前置依赖未完成" in p_blocked.stderr


def test_plan_rerun_preserves_status_and_rewrites_deps(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "A"),
        ("G2", "R-02", "G1", "B"),
    ])
    assert run(root, "plan", "--unit", "T-02", "--requirement",
               "product/requirements/demo-req").returncode == 0
    run(root, "dispatch", "--unit", "T-02-01")

    t1_file = root / ".atlas" / "tasks" / "T-02-01" / "task.json"
    p_rerun = run(root, "plan", "--unit", "T-02", "--requirement",
                  "product/requirements/demo-req")
    assert p_rerun.returncode == 0, p_rerun.stdout + p_rerun.stderr
    meta1 = json.loads(t1_file.read_text(encoding="utf-8"))
    assert meta1["status"] == "in_progress"
    assert meta1["depends_on"] == []
    assert "WARN" not in p_rerun.stderr


def test_plan_warns_when_replan_rewrites_inflight_card(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "A"),
        ("G2", "R-02", "—", "B"),
    ])
    assert run(root, "plan", "--unit", "T-02", "--requirement",
               "product/requirements/demo-req").returncode == 0
    run(root, "dispatch", "--unit", "T-02-01")

    write_split(req, [
        ("G1", "R-01", "G2", "A"),
        ("G2", "R-02", "—", "B"),
    ])
    p = run(root, "plan", "--unit", "T-02", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "WARN" in p.stderr and "T-02-01" in p.stderr
    meta1 = json.loads(
        (root / ".atlas" / "tasks" / "T-02-01" / "task.json").read_text(encoding="utf-8"))
    assert meta1["status"] == "in_progress"
    assert meta1["depends_on"] == ["T-02-02"]
    for verb in ("status", "progress"):
        data = json.loads(run(root, verb, "--unit", "T-02-01", "--json").stdout)
        action = data["tasks"][0]["next_action"] if verb == "status" else data["next_step"]
        assert action["stage"] == "blocked" and "T-02-02" in action["summary"]
    blocked = run(root, "dispatch", "--unit", "T-02-01")
    assert blocked.returncode != 0 and "前置依赖未完成" in blocked.stderr
    group = run(root, "dispatch", "--unit", "T-02", "--json")
    assert group.returncode == 0 and json.loads(group.stdout)["unit"] == "T-02-02"
    assert json.loads(run(root, "dispatch", "--json").stdout)["unit"] == "T-02-02"


def test_dispatch_generates_curated_context(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    with (root / "product/facts/home-facts.md").open("a", encoding="utf-8") as f:
        f.write("| AC-HOME-002 | 标题颜色 |\n")
    run(root, "plan", "--unit", "T-03", "--requirement", text_req(root, "落实 AC-HOME-001 和 AC-HOME-002"))
    p = run(root, "dispatch", "--unit", "T-03")
    assert p.returncode == 0, p.stdout + p.stderr

    t_dir = root / ".atlas" / "tasks" / "T-03"
    dispatch_file = t_dir / "dispatch.md"
    assert dispatch_file.is_file()
    text = dispatch_file.read_text(encoding="utf-8")
    scope = text.split("## 2. 权威验收标准 (AC Scope)")[1].split("## 3.")[0]
    assert scope.count("逐项对照") == 1
    assert scope.strip().splitlines()[-2:] == ["- **`AC-HOME-001`**", "- **`AC-HOME-002`**"]
    assert "实现后、verify 前" in p.stdout
    # 只查生成器的执行说明，需求原文可以提及 review。verify 已包含暂存区审查。
    heading = "## 5. 执行规范与完成定义 (Instructions for Agent)"
    assert text.count(heading) == 1
    instructions = text.partition(heading)[2]
    assert "atlas workflow verify --unit T-03" in instructions
    assert "atlas review" not in instructions
    assert "atlas_review.py" not in instructions

    meta = json.loads((t_dir / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "in_progress"


def test_finish_blocks_without_review(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-04", "--requirement", text_req(root, "普通任务"))
    run(root, "dispatch", "--unit", "T-04")

    # 未执行 review，尝试 finish 应被阻断。退出码语义（RFC-20261122-07）：
    # 报告缺失 = 流程顺序错（no_review_report，不扣）⇒ 2（前置不满足），非门红 1。
    p = run(root, "finish", "--unit", "T-04")
    assert p.returncode == 2
    assert "无法收口" in p.stderr or "未找到" in p.stderr
    # 阻断提示必须指向单写者入口 verify，不得把人引向绕行面 review --staged。
    assert "atlas workflow verify --unit T-04" in p.stderr
    assert "atlas review --unit T-04 --staged" not in p.stderr


def test_finish_succeeds_with_valid_review(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-05", "--requirement", text_req(root, "测试收口"))
    run(root, "dispatch", "--unit", "T-05")

    # 构造不带内容锚的历史审查报告（status/ok/checks；无 summary 键）
    r_dir = root / "product" / "reviews" / "2026-11-19-impl-review-T-05"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(json.dumps({
        "schema_version": 3, "ok": True, "status": "PASS", "checks": [], "other": []
    }), encoding="utf-8")

    p = run(root, "finish", "--unit", "T-05")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "status: completed" in p.stdout

    archived_card = (root / ".atlas" / "tasks" / "archive" / _month() / "T-05")
    meta = json.loads((archived_card / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "completed"
    assert meta["e2e_precondition"]["status"] == "SKIP"  # 无 E2E 索引：显式 SKIP，不静默通过
    assert not (root / ".atlas" / "tasks" / "T-05").exists()  # 已归档出活跃区

    # 正例：归档卡仍在判据（archive/*/*/prd.md）与封条（archive/*/<ID>/<tail>）的扫描面内
    assert archived_card.joinpath("prd.md") in set(
        (root / ".atlas" / "tasks").glob("archive/*/*/prd.md"))
    from _support.solution_seal import _resolve_card_file
    sealed = _resolve_card_file(root, ".atlas/tasks/T-05/prd.md")
    assert sealed is not None and sealed.resolve() == (archived_card / "prd.md").resolve()

    # finish 幂等：已归档任务重跑不报错、不重复移动
    p2 = run(root, "finish", "--unit", "T-05")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert "already" in p2.stdout


def test_finish_blocks_warn_report(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-07", "--requirement", text_req(root, "测试 WARN 阻断"))
    run(root, "dispatch", "--unit", "T-07")

    r_dir = root / "product" / "reviews" / "2026-11-19-impl-review-T-07"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(json.dumps({
        "schema_version": 3, "ok": True, "status": "WARN",
        "checks": [{"id": "D1", "level": "Major", "check": "design_consistency",
                    "target": "src/a.ts:1-2", "detail": "x", "disposition": "open"}],
    }), encoding="utf-8")

    p = run(root, "finish", "--unit", "T-07")
    assert p.returncode == 1
    assert "WARN" in p.stderr


def test_finish_rejects_incomplete_v4_review_scope(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-V4")
    report_dir = root / "product/reviews/2026-12-25-impl-review-T-V4"
    report_dir.mkdir(parents=True)
    report = report_dir / "review.json"
    data = {"schema_version": 4, "ok": True, "status": "PASS"}

    for fields, diagnostic in (({}, "review_scope"),
                               ({"review_scope": {"manifest": "scope-manifest.json", "files": []}}, "review_scope"),
                               ({"schema_version": "4"}, "schema_version")):
        report.write_text(json.dumps({**data, **fields}), encoding="utf-8")
        result = run(root, "finish", "--unit", "T-V4", "--json")
        assert result.returncode == 2, result.stdout + result.stderr
        assert json.loads(result.stdout)["paused_reason"] == "review_artifact_incomplete"
        assert diagnostic in result.stderr
        assert json.loads((root / ".atlas/tasks/T-V4/task.json").read_text(encoding="utf-8"))["status"] == "in_progress"


def test_replan_preserves_advanced_status(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = text_req(root, "落实 AC-HOME-001")
    run(root, "plan", "--unit", "T-08", "--requirement", req)
    run(root, "dispatch", "--unit", "T-08")
    run(root, "plan", "--unit", "T-08", "--requirement", req)

    meta = json.loads((root / ".atlas" / "tasks" / "T-08" / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "in_progress"


def test_dispatch_group_prefix_resolves_first_subtask(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "步骤一 AC-HOME-001"),
        ("G2", "R-02", "—", "步骤二"),
    ])
    run(root, "plan", "--unit", "T-09", "--requirement", "product/requirements/demo-req")
    p = run(root, "dispatch", "--unit", "T-09")
    assert p.returncode == 0, p.stdout + p.stderr

    meta = json.loads((root / ".atlas" / "tasks" / "T-09-01" / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "in_progress"
    assert (root / ".atlas" / "tasks" / "T-09-01" / "dispatch.md").is_file()


@pytest.mark.parametrize("archived", [False, True])
def test_plan_does_not_reuse_another_requirements_card(tmp_path: Path, archived: bool) -> None:
    root = make_clean_project(tmp_path)
    for slug in ("alpha", "beta"):
        req = make_split_root(root, slug=slug)
        write_split(req, [("G1", "R-01", "—", "A"), ("G2", "R-02", "G1", "B")])
    plan = ("plan", "--unit", "OWNER", "--requirement")
    assert run(root, *plan, "product/requirements/alpha").returncode == 0
    assert run(root, "dispatch", "--unit", "OWNER-01").returncode == 0
    tasks = root / ".atlas/tasks"
    card = tasks / "OWNER-01/task.json"
    if archived:
        meta = json.loads(card.read_text(encoding="utf-8"))
        meta["status"] = "completed"
        card.write_text(json.dumps(meta), encoding="utf-8")
        assert run(root, "archive", "--unit", "OWNER-01").returncode == 0
    before = {p: p.read_bytes() for p in tasks.rglob("task.json")}
    refused = run(root, *plan, "product/requirements/beta")
    assert refused.returncode == EXIT_USAGE and "requirement_root" in refused.stderr
    assert {p: p.read_bytes() for p in tasks.rglob("task.json")} == before


def test_run_follows_dispatch_when_topological_order_differs(tmp_path: Path) -> None:
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "base")
    req = make_split_root(root, item_ids=("R-01", "R-02", "R-03"))
    write_split(req, [("G1", "R-01", "G3", "A"), ("G2", "R-02", "—", "B"),
                      ("G3", "R-03", "—", "C")])
    args = ("--unit", "RUN", "--requirement", "product/requirements/demo-req")
    assert run(root, "plan", *args, "--paths", "src/a.ts").returncode == 0
    for uid in ("RUN-03", "RUN-02"):
        assert run(root, "dispatch", "--unit", uid).returncode == 0
    paused = run(root, "run", *args)
    assert "dispatch @ RUN-02" in paused.stdout
    assert "派工单：.atlas/tasks/RUN-02/dispatch.md" in paused.stdout
    _staged_impl(root)
    (root / "src/a.ts").write_text("dirty\n", encoding="utf-8")
    failed = run(root, "run", *args)
    assert failed.returncode != 0
    tasks = root / ".atlas/tasks"
    assert not (tasks / "RUN-03/attempts.jsonl").exists()
    attempt = json.loads((tasks / "RUN-02/attempts.jsonl").read_text(encoding="utf-8"))
    assert attempt["unit"] == "RUN-02" and attempt["cause"] == "worktree_dirty"


def test_run_stops_before_verify_when_index_empty(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)

    p = run(root, "run", "--unit", "T-10", "--requirement", text_req(root, "落实 AC-HOME-001"))
    assert p.returncode == 2
    assert "暂存区为空" in p.stdout
    assert (root / ".atlas" / "tasks" / "T-10" / "dispatch.md").is_file()


def test_plan_writes_atlas_store(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    (root / ".atlas" / "tasks").mkdir(parents=True, exist_ok=True)
    p = run(root, "plan", "--unit", "T-11", "--requirement", text_req(root, "落实 AC-HOME-001"))
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas" / "tasks" / "T-11" / "task.json").is_file()


@pytest.mark.parametrize("assets_root", ["product", "docs"])
def test_verify_session_executor_unblocks_finish(tmp_path: Path, assets_root: str) -> None:
    """无审查 CLI 的宿主：verify 先待审（派工包），子代理产物落盘后复跑即可收口（issue #68）。"""
    root = make_clean_project(tmp_path)
    requirement = text_req(root, "落实 AC-HOME-001")
    if assets_root != "product":
        (root / "product").rename(root / assets_root)
        (root / "atlas.config.yaml").write_text(
            f"version: 1\nlayout:\n  assets_root: {assets_root}\n", encoding="utf-8")
        requirement = requirement.replace("product/", f"{assets_root}/", 1)
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    plan = run(root, "plan", "--unit", "T-12", "--requirement", requirement)
    assert plan.returncode == 0, plan.stdout + plan.stderr
    dispatch = run(root, "dispatch", "--unit", "T-12")
    assert dispatch.returncode == 0, dispatch.stdout + dispatch.stderr
    subprocess.run(["git", "add", "src/a.ts"], cwd=str(root), check=True)

    p1 = run(root, "verify", "--unit", "T-12")
    assert p1.returncode == 2, p1.stdout + p1.stderr
    assert "PENDING" in p1.stdout and "review-request.md" in p1.stdout

    r_dir = root / assets_root / "reviews" / f"{date.today().isoformat()}-impl-review-T-12"
    assert (r_dir / "review-request.md").is_file()
    assert f"禁入 `{assets_root}/reviews/`" in (r_dir / "review-request.md").read_text(encoding="utf-8")
    if assets_root != "product":
        assert not (root / "product/reviews").exists()
    (r_dir / "cli.json").write_text(json.dumps({
        "status": "completed",
        "executor": "session-subagent",
        "summary": {"files_reviewed": 1, "comments": 0},
        "focus_questions": {
            "impact_radius": "none",
            "responsibility": "none",
            "special_cases_legacy": "none",
        },
        "comments": [], "warnings": [],
        "manifest": {"coverage": {
            "selected": [{"path": "src/a.ts"}],
            "completed": [{"path": "src/a.ts"}],
            "failed": [], "waived": [], "reused": [],
        }},
    }), encoding="utf-8")

    p2 = run(root, "verify", "--unit", "T-12")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert (r_dir / "review.json").is_file()
    progress = run(root, "progress", "--unit", "T-12", "--json")
    assert progress.returncode == 0, progress.stdout + progress.stderr
    assert json.loads(progress.stdout)["stages"]["review"]["latest"]["round"] == 1
    if assets_root != "product":
        old = root / "product/reviews/2099-01-01-impl-review-T-12"
        old.mkdir(parents=True)
        (old / "review.json").write_text('{"status":"FAIL"}', encoding="utf-8")

    # F5 幂等（2026-12-24，并行 worktree 试点）：PASS 后复跑 verify 不再开新轮
    p2b = run(root, "verify", "--unit", "T-12")
    assert p2b.returncode == 0 and "幂等" in p2b.stdout, p2b.stdout + p2b.stderr

    if assets_root != "product":
        report = f"{assets_root}/reviews/{r_dir.name}/review.json"
        subprocess.run(["git", "add", report], cwd=root, check=True)
        blocked = run(root, "finish", "--unit", "T-12")
        assert blocked.returncode == 1, blocked.stdout + blocked.stderr
        assert f"git restore --staged {report}" in blocked.stderr
        progress = run(root, "progress", "--unit", "T-12", "--json")
        assert "git restore --staged" in json.loads(progress.stdout)["next_step"]["summary"]
        subprocess.run(["git", "rm", "--cached", report], cwd=root, check=True)

    p3 = run(root, "finish", "--unit", "T-12")
    assert p3.returncode == 0, p3.stdout + p3.stderr
    meta = json.loads((root / ".atlas" / "tasks" / "archive" / _month() / "T-12"
                       / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "completed"


def test_next_review_round_autoincrements(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location("atlas_workflow", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    d = (tmp_path / "product" / "reviews"
         / f"{date.today().isoformat()}-impl-review-U" / "findings")
    d.mkdir(parents=True)
    (d / "U.r1.json").write_text("{}", encoding="utf-8")
    (d / "U.r2.json").write_text("{}", encoding="utf-8")

    assert mod._next_review_round(tmp_path, "U") == 3
    assert mod._next_review_round(tmp_path, "V") == 1


def test_verify_review_cmd_forwards_escalation_args(tmp_path: Path) -> None:
    """T7 dogfood 缺陷钉：verify 须把 --escalate-to/--escalate-reason 透传给 review。

    缺透传时 round ≥ 4 的闭环只能 `finish --force` 绕过（cli_review_convert 强制登记）。
    """
    import argparse

    spec = importlib.util.spec_from_file_location("atlas_workflow_esc", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    args = argparse.Namespace(
        unit="T-ESC", check_cmd=None, resolves=None, dry_run=True,
        escalate_to="arch-lead", escalate_reason="round4 收敛争议复议",
        escalate_approved_by="arch-owner",
    )
    cmd = mod.build_verify_review_cmd(args, tmp_path, 4, tmp_path / "atlas_review.py")
    assert cmd[cmd.index("--escalate-to") + 1] == "arch-lead"
    assert cmd[cmd.index("--escalate-reason") + 1] == "round4 收敛争议复议"
    assert "--escalate-approved-by" in cmd, cmd
    assert cmd[cmd.index("--escalate-approved-by") + 1] == "arch-owner"
    assert "--dry-run" in cmd


def test_status_presents_task_list(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-06", "--requirement", text_req(root, "查看状态"))
    p = run(root, "status")
    assert p.returncode == 0
    assert "[T-06]" in p.stdout


def test_finish_does_not_match_longer_unit(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-1", "--requirement", text_req(root, "短 id"))
    run(root, "dispatch", "--unit", "T-1")
    run(root, "plan", "--unit", "T-10", "--requirement", text_req(root, "长 id"))
    run(root, "dispatch", "--unit", "T-10")
    reviews = root / "product" / "reviews"
    (reviews / "2026-11-19-impl-review-T-10").mkdir(parents=True)
    (reviews / "2026-11-19-impl-review-T-10" / "review.json").write_text(
        json.dumps({"schema_version": 3, "ok": True, "status": "PASS"}), encoding="utf-8")
    p = run(root, "finish", "--unit", "T-1")
    # 退出码随 cause 分流更新（RFC-20261122-07：no_review_report ⇒ 2；v1 口径 rc==1 已废）
    assert p.returncode == 2, "T-1 不得复用 T-10 的 PASS 报告"
    assert "T-1" in p.stderr


def test_dispatch_refuses_completed_and_blocked(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-11", "--requirement", text_req(root, "落实 AC-HOME-001"))
    run(root, "dispatch", "--unit", "T-11")
    r_dir = root / "product" / "reviews" / "2026-11-19-impl-review-T-11"
    r_dir.mkdir(parents=True)
    (r_dir / "review.json").write_text(
        json.dumps({"schema_version": 3, "ok": True, "status": "PASS"}), encoding="utf-8")
    assert run(root, "finish", "--unit", "T-11").returncode == 0

    p = run(root, "dispatch", "--unit", "T-11")
    assert p.returncode == 2 and "completed" in p.stderr


def test_finish_unknown_or_traversal_unit(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "finish", "--unit", "NOPE", "--force")
    assert p.returncode == 2
    assert not (root / ".atlas" / "tasks" / "NOPE" / "task.json").exists()

    p2 = run(root, "finish", "--unit", "../escape", "--force")
    assert p2.returncode != 0


def test_dispatch_paths_persist_to_card(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-12", "--requirement", text_req(root, "落实 AC-HOME-001"))
    p = run(root, "dispatch", "--unit", "T-12", "--paths", "apps/web/a.ts")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/T-12/task.json").read_text(encoding="utf-8"))
    assert meta["paths"] == ["apps/web/a.ts"]


E2E_HEADER = (
    "| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
)


def _write_pass_review(root: Path, unit: str) -> None:
    r_dir = root / "product" / "reviews" / f"2026-11-19-impl-review-{unit}"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(
        json.dumps({"schema_version": 3, "ok": True, "status": "PASS"}), encoding="utf-8")


def _write_e2e_index(root: Path, row: str) -> None:
    p = root / "product" / "e2e" / "e2e-index.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# E2E 索引\n\n" + E2E_HEADER + row + "\n", encoding="utf-8")


def test_m330_plan_ac_match_is_token_exact(tmp_path: Path) -> None:
    """M330：plan 用子串匹配 AC ⇒ 本用例红（AC-HOME-011 不得带出 AC-HOME-01）。"""
    root = make_clean_project(tmp_path)
    prd = root / "product" / "facts" / "home-facts.md"
    prd.write_text(prd.read_text(encoding="utf-8")
                   + "| AC-HOME-01 | 邻号短 AC |\n| AC-HOME-011 | 邻号长 AC |\n",
                   encoding="utf-8")
    p = run(root, "plan", "--unit", "T-30", "--requirement", text_req(root, "落实 AC-HOME-011"))
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/T-30/task.json").read_text(encoding="utf-8"))
    assert meta["acs"] == ["AC-HOME-011"], meta["acs"]


def test_m330_finish_ac_match_is_token_exact(tmp_path: Path) -> None:
    """M330：finish 用子串匹配 AC ⇒ 邻号 AC 的 red/green 会误伤或借绿，本用例红。"""
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-31", "--requirement", text_req(root, "落实 AC-HOME-001"))
    run(root, "dispatch", "--unit", "T-31")
    task_json = root / ".atlas/tasks/T-31/task.json"
    meta = json.loads(task_json.read_text(encoding="utf-8"))
    meta["acs"] = ["AC-HOME-01"]
    task_json.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    _write_pass_review(root, "T-31")
    _write_e2e_index(
        root, "| E2E-HOME-011 | home | 邻号 | 功能 | AC-HOME-011 | T-31 | red | 失败 | cases/x.md |")

    p = run(root, "finish", "--unit", "T-31")
    assert p.returncode == 0, p.stdout + p.stderr
    archived = json.loads((root / ".atlas/tasks/archive" / _month() / "T-31/task.json")
                          .read_text(encoding="utf-8"))
    assert archived["e2e_precondition"]["status"] == "SKIP"


def test_finish_blocks_e2e_red_for_task_acs(tmp_path: Path) -> None:
    """#69：本任务 AC 关联的 E2E 用例为 red 时，finish 必须阻断。"""
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-20", "--requirement", text_req(root, "落实 AC-HOME-001"))
    run(root, "dispatch", "--unit", "T-20")
    _write_pass_review(root, "T-20")
    _write_e2e_index(
        root, "| E2E-HOME-001 | home | 首页 | acceptance | AC-HOME-001 | T-20 | red | | cases/home.md |")

    p = run(root, "finish", "--unit", "T-20")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "red" in p.stderr and "E2E" in p.stderr
    meta = json.loads((root / ".atlas/tasks/T-20/task.json").read_text(encoding="utf-8"))
    assert meta["status"] != "completed"


@pytest.mark.parametrize("state,reason", [("green", ""), ("blocked", "BLOCKED_DEP：等待依赖")])
def test_finish_distinguishes_index_from_current_execution(tmp_path: Path, state, reason) -> None:
    """M417：索引许可 PASS 不等于当前代码的 E2E 执行证据；未证实不得冒充已通过。"""
    root = make_clean_project(tmp_path)
    _write_e2e_index(root, f"| E2E-HOME-001 | home | 首页 | acceptance | AC-HOME-001 | OLD | {state} | {reason} | cases/home.md |")
    _plan_and_dispatch(root, "T-NOW")
    _write_pass_review(root, "T-NOW")
    result = run(root, "finish", "--unit", "T-NOW", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["status"] == "completed" and data["e2e_precondition"]["status"] == "PASS"
    assert data.get("delivery", {}).get("e2e_execution") == "unverified"
    assert data["delivery"]["requirement"] == "manual"
    assert data["delivery"]["index_permission"] == "PASS"
    assert data["delivery"]["next_step"]
    archived = run(root, "verify", "--unit", "T-NOW")
    assert archived.returncode == 2 and "人工核对" in archived.stderr and "--staged" not in archived.stderr


def test_required_writeback_skip_is_not_silent() -> None:
    """M486：实际写回的跳过原因分流；等待、显式人工义务和已收口不是失败。"""
    from _support.workflow_finish import delivery_summary

    def summary(**gate):
        return delivery_summary("U", {}, {"product_fact_writeback": "required"}, gate)

    for reason, cause in [("change_package_incomplete", "fact_writeback_conflict"),
                          ("delta_parse_failed", "fact_writeback_conflict"),
                          ("archived_requirement", "state_transition"),
                          ("state_not_ready", "state_transition"),
                          ("writeback_stage_pending", "environment"),
                          ("unknown_skip", "environment")]:
        result = summary(status="skipped", skipped_reason=reason)
        assert (result["requirement"], result["cause"]) == ("blocked", cause), reason
    for reason, state in [("already_closed", "closed"), ("not_git", "manual"),
                          ("children_pending", "pending"), ("increments_pending", "pending")]:
        result = summary(status="skipped", skipped_reason=reason)
        assert (result["requirement"], result["cause"]) == (state, None), reason
    domains = {"__global__": {"status": "skipped", "skipped_reason": "global_writeback_manual"}}
    assert summary(status="blocked_env", domains=domains)["requirement"] == "manual"
    domains["demo"] = {"status": "skipped", "skipped_reason": "domain_file_missing"}
    assert summary(status="blocked_env", domains=domains)["cause"] == "environment"
    domains["demo"]["skipped_reason"] = "no_deltas"
    assert summary(status="partial", domains=domains)["cause"] == "fact_writeback_conflict"


def test_finish_keeps_archive_but_signals_failed_writeback(tmp_path: Path, monkeypatch, capsys) -> None:
    import argparse
    from _support import fact_writeback as fw

    root = make_clean_project(tmp_path)
    unit = "T-WRITE"
    _plan_and_dispatch(root, unit)
    _write_pass_review(root, unit)
    ns = argparse.Namespace(unit=unit, json=True, dry_run=False, force=False)
    workflow = _wf_mod()
    for gate, expected in [({"status": "conflict"}, 1),
                           ({"status": "partial", "domains": {"a": {"status": "failed"}}}, 1),
                           ({"status": "error"}, 2),
                           ({"status": "blocked_env", "domains": {"a": {"status": "skipped",
                            "skipped_reason": "differential_env_unavailable"}}}, 2),
                           ({"status": "applied", "status_advanced": True}, 0)]:
        monkeypatch.setattr(fw, "run_closeout_gate", lambda *args, **kwargs: gate)
        rc = workflow.cmd_finish(ns, root)
        data = json.loads(capsys.readouterr().out)
        assert rc == expected, data
        assert data["status"] == "completed" and data["archived"]["status"] in ("moved", "already")
        if rc:
            assert data["delivery"]["requirement"] == "blocked"
            assert f"finish --unit {unit}" in data["delivery"]["next_step"]
        else:
            assert data["delivery"]["requirement"] == "closed"
        assert not (root / ".atlas/tasks" / unit).exists()
        archived_dir = root / data["archived"]["path"]
        assert json.loads((archived_dir / "delivery.json").read_text())["requirement"] == data["delivery"]["requirement"]
        result = run(root, "progress", "--unit", unit, "--json")
        if rc:
            step = json.loads(result.stdout)["next_step"]
            assert step["stage"] == "finish" and f"finish --unit {unit}" in step["command"]
            assert json.loads(result.stdout)["delivery"]["requirement"] == "blocked"


def test_finish_records_e2e_pass_and_acceptance(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    (root / "product/facts/cross-network-sync-facts.md").write_text(
        "# 跨网同步\n\n## 五、验收标准\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
        "| `AC-SYNC-001` | 同步首页 | SYNC-R-001 |\n", encoding="utf-8")
    run(root, "plan", "--unit", "T-21", "--requirement", text_req(root, "落实 AC-SYNC-001"))
    run(root, "dispatch", "--unit", "T-21")
    _write_pass_review(root, "T-21")
    _write_e2e_index(
        root, "| E2E-HOME-001 | home | 首页 | acceptance | AC-SYNC-001 | T-21 | green | | cases/home.md |")
    reviews = root / "product/e2e/reviews"
    related = reviews / "2026-11-20-acceptance-cross-network-sync"
    for acc in (related, reviews / "2026-11-21-acceptance-sync"):
        acc.mkdir(parents=True)
        (acc / "README.md").write_text("# 验收走查\n", encoding="utf-8")

    p = run(root, "finish", "--unit", "T-21")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-21/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["e2e_precondition"]["status"] == "PASS"
    assert meta["e2e_precondition"]["acceptance"]["status"] == "PASS"
    assert Path(meta["e2e_precondition"]["acceptance"]["path"]) == related.relative_to(root)


@pytest.mark.parametrize(("state", "reason"), [
    ("unknown", ""),
    ("", ""),
    ("blocked", ""),
    ("skipped", ""),
    ("blocked", "UNKNOWN：有说明"),
    ("skipped", "OTHER："),
    ("green", "OTHER：多余原因"),
])
def test_finish_rejects_invalid_e2e_state_or_reason(tmp_path: Path, state: str, reason: str) -> None:
    root = make_clean_project(tmp_path)
    assert run(root, "plan", "--unit", "T-20", "--requirement", text_req(root, "落实 AC-HOME-001")).returncode == 0
    assert run(root, "dispatch", "--unit", "T-20").returncode == 0
    _write_pass_review(root, "T-20")
    baseline = "| E2E-HOME-001 | home | 首页 | acceptance | AC-HOME-001 | | skipped | OTHER：当前不适用 | cases/home.md |"
    invalid = f"| E2E-HOME-002 | home | 详情 | acceptance | AC-HOME-001 | T-20 | {state} | {reason} | cases/home.md |"
    _write_e2e_index(root, baseline + "\n" + invalid)

    p = run(root, "finish", "--unit", "T-20")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "E2E 关联用例状态或原因无效" in p.stderr and "E2E-HOME-002" in p.stderr
    card = root / ".atlas/tasks/T-20/task.json"
    assert json.loads(card.read_text(encoding="utf-8"))["status"] == "in_progress"

    _write_e2e_index(root, baseline)
    resumed = run(root, "finish", "--unit", "T-20")
    assert resumed.returncode == 0, resumed.stdout + resumed.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-20/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["e2e_precondition"]["status"] == "SKIP"


def test_finish_skips_unrelated_e2e_acceptance(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    (root / "product/facts/other-facts.md").write_text(
        "# 其他域\n\n提及 AC-HOME-001。\n\n## 五、验收标准\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
        "| AC-OTHER-001 | 其他域首页 | OTHER-R-001 |\n", encoding="utf-8")
    assert run(root, "plan", "--unit", "T-21", "--requirement", text_req(root, "落实 AC-HOME-001")).returncode == 0
    assert run(root, "dispatch", "--unit", "T-21").returncode == 0
    _write_pass_review(root, "T-21")
    _write_e2e_index(
        root, "| E2E-HOME-001 | home | 首页 | acceptance | AC-HOME-001 | | green | | cases/home.md |")
    unrelated = root / "product/e2e/reviews/2026-11-20-acceptance-other"
    unrelated.mkdir(parents=True)
    (unrelated / "README.md").write_text("# 验收走查\n", encoding="utf-8")

    p = run(root, "finish", "--unit", "T-21")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-21/task.json")
                      .read_text(encoding="utf-8"))
    e2e = meta["e2e_precondition"]
    assert e2e["status"] == "PASS"
    assert e2e["acceptance"]["status"] == "SKIP"
    assert "path" not in e2e["acceptance"]


def test_finish_reports_partial_e2e_coverage(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    facts = root / "product/facts/home-facts.md"
    with facts.open("a", encoding="utf-8") as f:
        f.write("| AC-HOME-002 | 首页说明 |\n| AC-HOME-003 | 首页导航 |\n")
    assert run(root, "plan", "--unit", "T-21", "--requirement",
               text_req(root, "落实 AC-HOME-001、AC-HOME-002、AC-HOME-003")).returncode == 0
    assert run(root, "dispatch", "--unit", "T-21").returncode == 0
    _write_pass_review(root, "T-21")
    _write_e2e_index(root,
                     "| E2E-HOME-001 | home | 首页 | acceptance | AC-HOME-001，AC-HOME-002 | | blocked | BLOCKED_DEP：转交外部依赖 | cases/home.md |\n"
                     "| E2E-HOME-002 | home | 存量 | acceptance | AC-HOME-001 | | prototype-pass | | cases/home.md |\n"
                     "| E2E-HOME-003 | home | 邻号 | acceptance | AC-HOME-030 | | unknown | | cases/home.md |")

    p = run(root, "finish", "--unit", "T-21")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-21/task.json")
                      .read_text(encoding="utf-8"))
    e2e = meta["e2e_precondition"]
    assert e2e["status"] == "PASS"
    assert e2e["counts"] == {"blocked": 1, "prototype-pass": 1}
    assert e2e["linked_acs"] == ["AC-HOME-001", "AC-HOME-002"]
    assert e2e["unlinked_acs"] == ["AC-HOME-003"]
    assert "已关联 AC：['AC-HOME-001', 'AC-HOME-002']" in p.stdout
    assert "未关联 AC：['AC-HOME-003']" in p.stdout


def test_finish_skips_e2e_when_task_acs_unmapped(tmp_path: Path) -> None:
    """任务卡无 AC：E2E 结论无法定位适用面 ⇒ 显式 SKIP，不静默当通过。"""
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-22", "--requirement", text_req(root, "普通任务"))
    run(root, "dispatch", "--unit", "T-22")
    _write_pass_review(root, "T-22")
    _write_e2e_index(
        root, "| E2E-OTHER-001 | other | 其他 | 功能 | AC-OTHER-001 | T-99 | red | x | cases/other.md |")

    p = run(root, "finish", "--unit", "T-22")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-22/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["e2e_precondition"]["status"] == "SKIP"
    assert "无法定位" in meta["e2e_precondition"]["reason"]


def test_archive_migrates_completed_and_status_all(tmp_path: Path) -> None:
    """#70：既存 completed 单元可一次性迁入 archive；status 默认只看活跃，--all 才显示归档。"""
    root = make_clean_project(tmp_path)
    t_dir = root / ".atlas" / "tasks" / "T-30"
    t_dir.mkdir(parents=True)
    (t_dir / "task.json").write_text(json.dumps({
        "id": "T-30", "title": "旧完成项", "status": "completed", "depends_on": [], "acs": [],
    }), encoding="utf-8")

    assert "[T-30]" in run(root, "status").stdout  # 尚未归档，仍在活跃区
    p = run(root, "archive", "--unit", "T-30")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas/tasks/archive" / _month() / "T-30/task.json").is_file()

    assert "[T-30]" not in run(root, "status").stdout
    p_all = run(root, "status", "--all")
    assert "[T-30]" in p_all.stdout and "[archived]" in p_all.stdout

    p_again = run(root, "archive", "--unit", "T-30")
    assert p_again.returncode == 0 and "无待归档项" in p_again.stdout


def test_archive_relocates_legacy_flat_layout(tmp_path: Path) -> None:
    """历史扁平存档（archive/<ID>/）应迁入当月，重新进入判据扫描面。"""
    root = make_clean_project(tmp_path)
    flat = root / ".atlas" / "tasks" / "archive" / "T-40"
    flat.mkdir(parents=True)
    (flat / "task.json").write_text(json.dumps({
        "id": "T-40", "title": "旧扁平存档", "status": "completed", "depends_on": [], "acs": [],
    }), encoding="utf-8")

    p = run(root, "archive", "--unit", "T-40")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas/tasks/archive" / _month() / "T-40/task.json").is_file()
    assert not flat.exists()


def test_archive_refuses_non_completed(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-31", "--requirement", text_req(root, "普通任务"))
    p = run(root, "archive", "--unit", "T-31")
    # 顺序错归「前置不满足」（RFC-20261122-07 退出码语义修正：1→2）
    assert p.returncode == 2 and "尚未 completed" in p.stderr
    assert (root / ".atlas/tasks/T-31/task.json").is_file()


def test_status_filters_by_unit_and_reports_corrupt_card(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-13", "--requirement", text_req(root, "落实 AC-HOME-001"))
    run(root, "plan", "--unit", "OTHER", "--requirement", text_req(root, "落实 AC-HOME-001"))
    p = run(root, "status", "--unit", "T-13")
    assert p.returncode == 0
    assert "T-13" in p.stdout and "OTHER" not in p.stdout

    (root / ".atlas/tasks/OTHER/task.json").write_text("{bad", encoding="utf-8")
    p2 = run(root, "status")
    assert p2.returncode == 2
    assert "任务卡损坏" in p2.stderr and "Traceback" not in p2.stderr


def test_run_dry_run_writes_nothing(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "run", "--unit", "T-14", "--requirement", text_req(root, "落实 AC-HOME-001"), "--dry-run")
    assert p.returncode == 0
    assert not (root / ".atlas/tasks/T-14").exists()


def test_plan_prunes_orphan_subcards(tmp_path: Path) -> None:
    """默认只报告不删；`--prune-orphans` 显式才清理（#87 评审 B1 / RFC-20261221-02）。"""
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "A AC-HOME-001"),
        ("G2", "R-02", "—", "B"),
    ])
    run(root, "plan", "--unit", "T-15", "--requirement", "product/requirements/demo-req")
    assert (root / ".atlas/tasks/T-15-01").is_dir()
    assert (root / ".atlas/tasks/T-15-02").is_dir()
    (req / "split.md").unlink()
    p = run(root, "plan", "--unit", "T-15", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas/tasks/T-15-01").is_dir() and (root / ".atlas/tasks/T-15-02").is_dir()
    assert "未删除" in p.stderr and "T-15-02" in p.stderr
    p_json = run(root, "plan", "--unit", "T-15", "--requirement", "product/requirements/demo-req",
                 "--json")
    assert set(json.loads(p_json.stdout)["orphans"]) == {"T-15-01", "T-15-02"}
    p_prune = run(root, "plan", "--unit", "T-15", "--requirement", "product/requirements/demo-req",
                  "--prune-orphans")
    assert p_prune.returncode == 0, p_prune.stdout + p_prune.stderr
    assert not (root / ".atlas/tasks/T-15-01").exists()
    assert not (root / ".atlas/tasks/T-15-02").exists()


def test_verify_refuses_empty_staged(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-16", "--requirement", text_req(root, "落实 AC-HOME-001"))
    p = run(root, "verify", "--unit", "T-16")
    assert p.returncode == 2 and "暂存区为空" in p.stderr


def test_finish_scope_mismatch_blocks_stale_review(tmp_path: Path) -> None:
    sys.path.insert(0, str(PKG_ROOT))
    from _support import review_scope_core as scope_core
    from _support.workflow_finish import _scope_matches

    root = make_clean_project(tmp_path)
    assert subprocess.run(["git", "init", "-q"], cwd=root).returncode == 0
    (root / "app.txt").write_text("v1", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=root, check=True)
    manifest = scope_core.build_manifest(root, ["app.txt"])
    data = {"review_scope": {"sha256": manifest["scope_sha256"]}}
    assert _scope_matches(root, data)[0]
    (root / "app.txt").write_text("v2", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=root, check=True)
    ok, why = _scope_matches(root, data)
    assert not ok and "已变化" in why and "重新审查" in why


@pytest.mark.parametrize("review_path", ["product/reviews", "docs/reviews", "docs/e2e/reviews"])
def test_finish_scope_extra_review_products_points_to_unstage(tmp_path: Path, review_path: str) -> None:
    """审查产物误入暂存面 ⇒ 指名路径 + unstage 指引（实审文件未变时重跑 verify 无效）。"""
    sys.path.insert(0, str(PKG_ROOT))
    from _support import review_scope_core as scope_core
    from _support.workflow_finish import _scope_matches

    root = make_clean_project(tmp_path)
    if review_path.startswith("docs/"):
        (root / "atlas.config.yaml").write_text(
            "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    assert subprocess.run(["git", "init", "-q"], cwd=root).returncode == 0
    (root / "app.txt").write_text("v1", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=root, check=True)
    manifest = scope_core.build_manifest(root, ["app.txt"])
    data = {"review_scope": {"sha256": manifest["scope_sha256"],
                             "files": manifest["files"]}}
    assert _scope_matches(root, data)[0]
    # 审查产物进入暂存面（实审文件 app.txt 未动）
    rev = root / review_path / "2026-11-21-impl-review-X"
    rev.mkdir(parents=True)
    (rev / "review.json").write_text("{}", encoding="utf-8")
    subprocess.run(["git", "add", review_path], cwd=root, check=True)
    ok, why = _scope_matches(root, data)
    assert not ok
    assert f"git restore --staged {review_path}/2026-11-21-impl-review-X/review.json" in why
    assert "重跑 verify 无效" in why


def test_scope_accepts_tracked_unchanged_reviewed_file(tmp_path: Path) -> None:
    """T7 dogfood 缺陷钉：实审集里的 tracked 只读文件（HEAD 无差异）不得永久阻断收口。

    这类文件 `git add` 不产生暂存条目；旧判据把它们算「未暂存」⇒ 每轮 finish 必红。
    """
    from _support import review_scope_core as scope_core
    from _support.workflow_finish import _scope_matches

    root = _git_repo(tmp_path)
    (root / "app.txt").write_text("v1", encoding="utf-8")
    (root / "README.md").write_text("readme", encoding="utf-8")
    _commit_all(root, "base")
    (root / "app.txt").write_text("v2", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=root, check=True)
    manifest = scope_core.build_manifest(root, ["app.txt", "README.md"], hash_source="index")
    data = {"schema_version": 4, "review_scope": {
        "sha256": manifest["scope_sha256"], "hash_source": "index",
        "files": manifest["files"]}}
    ok, why = _scope_matches(root, data)
    assert ok, why


def test_scope_still_flags_missing_when_content_differs(tmp_path: Path) -> None:
    """放行只限「与 HEAD 无差异」：tracked 但工作树已改且未暂存 ⇒ 仍判未暂存。"""
    from _support import review_scope_core as scope_core
    from _support.workflow_finish import _scope_matches

    root = _git_repo(tmp_path)
    (root / "app.txt").write_text("v1", encoding="utf-8")
    (root / "README.md").write_text("readme", encoding="utf-8")
    _commit_all(root, "base")
    (root / "app.txt").write_text("v2", encoding="utf-8")
    subprocess.run(["git", "add", "app.txt"], cwd=root, check=True)
    manifest = scope_core.build_manifest(root, ["app.txt", "README.md"], hash_source="index")
    data = {"schema_version": 4, "review_scope": {
        "sha256": manifest["scope_sha256"], "hash_source": "index",
        "files": manifest["files"]}}
    (root / "README.md").write_text("changed but unstaged", encoding="utf-8")
    ok, why = _scope_matches(root, data)
    assert not ok
    assert "实审文件未暂存" in why or "内容已变" in why


def _card_scope_repo(tmp_path: Path, *, reviewed: list[str],
                     staged: list[str]) -> tuple[Path, dict]:
    """git 宿主 + 一张最小卡面；按 `reviewed` 生成 v4 实审集、按 `staged` 暂存。"""
    from _support import review_scope_core as scope_core
    root = _git_repo(tmp_path)
    (root / "app.txt").write_text("v1", encoding="utf-8")
    (root / "other.txt").write_text("o1", encoding="utf-8")
    _commit_all(root, "base")
    # 卡面在基线提交之后创建：`git add` 才会把它放进暂存面（HEAD 无差异的文件不产生条目）
    card = root / ".atlas" / "tasks" / "T-CARD"
    card.mkdir(parents=True)
    (card / "task.json").write_text('{"id": "T-CARD"}\n', encoding="utf-8")
    (card / "prd.md").write_text("# prd\n", encoding="utf-8")
    (root / "app.txt").write_text("v2", encoding="utf-8")
    (root / "other.txt").write_text("o2", encoding="utf-8")
    subprocess.run(["git", "add", "--", *staged], cwd=root, check=True)
    staged_now = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=root,
                                capture_output=True, text=True, check=True).stdout.split()
    assert sorted(staged_now) == sorted(staged), staged_now
    manifest = scope_core.build_manifest(root, reviewed, hash_source="index")
    data = {"schema_version": 4, "review_scope": {
        "sha256": manifest["scope_sha256"], "hash_source": "index", "files": manifest["files"]}}
    return root, data


CARD = [".atlas/tasks/T-CARD/task.json", ".atlas/tasks/T-CARD/prd.md"]


def test_scope_allows_staged_task_card_products(tmp_path: Path) -> None:
    """M428 / M429（RFC-20261229-01 子案 A，issue #152）：卡面 `.atlas/tasks/**` 是流程产物，
    进暂存面不判 scope_stale。M428 注入 = 摘掉 `_scope_matches` 的卡面分类 ⇒ 卡面回
    `extra_other` ⇒ 红；M429 注入 = 尾部放行条件退回 `if not parts and extra_bug` ⇒
    仅多出卡面、无回推 allowed_extra 时落到「整体摘要不一致」catch-all ⇒ 红。"""
    from _support.workflow_finish import _scope_matches
    root, data = _card_scope_repo(
        tmp_path, reviewed=["app.txt"], staged=["app.txt", *CARD])
    ok, why = _scope_matches(root, data)
    assert ok, why
    assert "整体摘要不一致" not in why


def test_scope_still_flags_unreviewed_product_code_alongside_cards(tmp_path: Path) -> None:
    """守恒：卡面放行不吞产品代码漏审——另一份产品代码暂存但未审仍判 scope_stale。"""
    from _support.workflow_finish import _scope_matches
    root, data = _card_scope_repo(
        tmp_path, reviewed=["app.txt"], staged=["app.txt", "other.txt", *CARD])
    ok, why = _scope_matches(root, data)
    assert not ok
    assert "other.txt" in why and "非审查产物路径" in why
    assert ".atlas/tasks/" not in why


def test_scope_card_prefix_requires_trailing_slash(tmp_path: Path) -> None:
    """钉尾斜杠：`.atlas/tasks.json` 这类同前缀文件不是卡面，仍按未审路径拦截。"""
    from _support.workflow_finish import _scope_matches
    root = _git_repo(tmp_path)
    (root / "app.txt").write_text("v1", encoding="utf-8")
    (root / ".atlas" / "tasks.json").parent.mkdir(parents=True)
    (root / ".atlas" / "tasks.json").write_text("{}\n", encoding="utf-8")
    _commit_all(root, "base")
    (root / "app.txt").write_text("v2", encoding="utf-8")
    (root / ".atlas" / "tasks.json").write_text('{"x": 1}\n', encoding="utf-8")
    subprocess.run(["git", "add", "--", "app.txt", ".atlas/tasks.json"], cwd=root, check=True)
    from _support import review_scope_core as scope_core
    manifest = scope_core.build_manifest(root, ["app.txt"], hash_source="index")
    data = {"schema_version": 4, "review_scope": {
        "sha256": manifest["scope_sha256"], "hash_source": "index", "files": manifest["files"]}}
    ok, why = _scope_matches(root, data)
    assert not ok
    assert ".atlas/tasks.json" in why


def test_scope_drift_agrees_with_finish_gate_on_staged_cards(tmp_path: Path) -> None:
    """progress 的内容封口对「暂存面仅多出卡面」与 finish 同判：未漂移。"""
    from _support import workflow_progress as wp
    root, data = _card_scope_repo(
        tmp_path, reviewed=["app.txt"], staged=["app.txt", *CARD])
    drift, why = wp._scope_drift(root, data["review_scope"], ["app.txt", *CARD], set())
    assert (drift, why) == (False, "")
    (tmp_path / "with-unreviewed").mkdir()
    root, data = _card_scope_repo(
        tmp_path / "with-unreviewed", reviewed=["app.txt"],
        staged=["app.txt", "other.txt", *CARD])
    drift, why = wp._scope_drift(root, data["review_scope"], ["app.txt", "other.txt", *CARD], set())
    assert drift is True and "other.txt" in why


# ── RFC-20261229-01 子案 D（issue #154）：AC 认领按分句窗口判定；域 slug 以机器行 / 域文件为准 ──

AAA_FACTS = ("# 域 aaa-bbb\n\n| AC ID | 验收断言 |\n|---|---|\n"
             "| AC-AAA-001 | 登录失败不得继续 |\n")


def _plan_with_body(tmp_path: Path, body: str, *,
                    metadata: dict[str, str] | None = None) -> tuple[subprocess.CompletedProcess, dict, dict]:
    root = make_clean_project(tmp_path)
    (root / "product" / "facts" / "aaa-bbb-facts.md").write_text(AAA_FACTS, encoding="utf-8")
    # 缺省不带变更包骨架（保持正文行号稳定；本夹具测 AC / 域查找，不测变更包）；
    # 声明了受影响域时补 fact_snapshot，让写回预检只看 delta 形态。
    meta = dict(metadata or {})
    if "affected_domains" in meta and "fact_snapshot" not in meta:
        meta["fact_snapshot"] = "无"
    make_requirement_root(root, status="已确认", metadata=meta, body=["## Scope", body])
    proc = run(root, "plan", "--unit", "T-D", "--requirement",
               "product/requirements/demo-req", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json").read_text(encoding="utf-8"))
    return proc, task, json.loads(proc.stdout)


def test_plan_skips_invariant_declaration_ac(tmp_path: Path) -> None:
    """确认稿只写「AC-X 语义不变，本卡不改」⇒ 不认领；`skipped_acs` 结构化可见（行号 + 片段）
    + stderr WARN；不写入 task.json（不称持久）。"""
    proc, task, payload = _plan_with_body(tmp_path, "AC-AAA-001 语义不变，本卡不改")
    assert task["acs"] == []
    assert "skipped_acs" not in task
    assert [item["ac"] for item in payload["skipped_acs"]] == ["AC-AAA-001"]
    assert payload["skipped_acs"][0]["line"] == 5
    assert "语义不变" in payload["skipped_acs"][0]["snippet"]
    assert "AC-AAA-001" in proc.stderr and "不变声明" in proc.stderr


@pytest.mark.parametrize("body, claimed, skipped", [
    # 肯定认领动词 ⇒ 认领（含动词的不变声明也认领 = 现状，宁多认不漏认）
    ("修改既有 AC-AAA-001 的校验规则", ["AC-AAA-001"], []),
    ("保持 AC-AAA-001 兼容但修改超时", ["AC-AAA-001"], []),
    ("AC-AAA-001 的不变量校验，本卡实现", ["AC-AAA-001"], []),
    ("AC-AAA-001 行为不变，仅调整超时上限", ["AC-AAA-001"], []),
    ("AC-AAA-001 行为不变（仅重构内部实现）", ["AC-AAA-001"], []),
    ("AC-AAA-001 语义不变；另：本卡修改 AC-AAA-001 的超时", ["AC-AAA-001"], []),
    ("沿用 AC-AAA-001", ["AC-AAA-001"], []),
    ("保持 AC-AAA-001", ["AC-AAA-001"], []),
    ("AC-AAA-001 不变量校验", ["AC-AAA-001"], []),
    # 精确不变短语 ∧ 剥离后无动词 ⇒ 不认领
    ("AC-AAA-001 不做修改", [], ["AC-AAA-001"]),
    ("AC-AAA-001 保持不变", [], ["AC-AAA-001"]),
    ("AC-AAA-001 不变", [], ["AC-AAA-001"]),
    ("AC-AAA-001 非本卡范围", [], ["AC-AAA-001"]),
    ("AC-AAA-001 不在范围内", [], ["AC-AAA-001"]),
    ("AC-AAA-001 不受影响", [], ["AC-AAA-001"]),
    # `|` 不切分：表格里 AC 单元格与「语义不变」描述单元格同窗
    ("| AC-AAA-001 | 语义不变，非本卡范围 |", [], ["AC-AAA-001"]),
    # 窗口止于下一个含候选 AC 的分句：两个 AC 互不串扰
    ("修改 AC-AAA-001，不影响 AC-HOME-001", ["AC-AAA-001"], ["AC-HOME-001"]),
    ("AC-HOME-001 语义不变，本卡实现 AC-AAA-001 重试", ["AC-AAA-001"], ["AC-HOME-001"]),
    # 落刀批 fresh-context 审查 M1：不变短语后接常见修改表达（改为 / 补上 / 换成 / 只调 /
    # 更新 / 引号内旧文案）⇒ 认领；闭集漏词 = 误跳 = `task.json.acs` 缩水
    ("AC-AAA-001 语义不变，仅把超时上限改为 5s。", ["AC-AAA-001"], []),
    ("AC-AAA-001 行为不变，只在错误响应里补上 retry_after 字段。", ["AC-AAA-001"], []),
    ("AC-AAA-001 语义不变，返回值从对象换成数组。", ["AC-AAA-001"], []),
    ("把 AC-AAA-001 的文案从『保持不变』改成『已更新』。", ["AC-AAA-001"], []),
    ("AC-AAA-001 语义不变，本卡不改其断言，只调阈值。", ["AC-AAA-001"], []),
    ("AC-AAA-001 行为不变，仅更新文案。", ["AC-AAA-001"], []),
    ("AC-AAA-001 语义不变，本卡接入新的重试策略。", ["AC-AAA-001"], []),
    ("AC-AAA-001 保持不变，但本卡移除了它的降级分支。", ["AC-AAA-001"], []),
    # 纯不变声明 + 同样是否定语气的尾句 ⇒ 仍不认领
    ("AC-AAA-001 语义不变，本卡不改。", [], ["AC-AAA-001"]),
    ("AC-AAA-001 行为不变，不在本卡范围。", [], ["AC-AAA-001"]),
])
def test_plan_ac_claim_window_rule(tmp_path: Path, body: str,
                                  claimed: list[str], skipped: list[str]) -> None:
    _proc, task, payload = _plan_with_body(tmp_path, body)
    assert task["acs"] == claimed
    assert [item["ac"] for item in payload["skipped_acs"]] == skipped


def test_ac_claim_closed_sets_are_code_constants() -> None:
    """两个闭集以代码常量为唯一真相源；钉住关键样本。裸「不变」带后视条件（结尾 / 右括号），
    「不变量 / 不变式」不算不变短语。否定语气由流程保证（先剥离不变短语再查动词），不由
    正则自身保证——词集含单字「改 / 调」时单看正则必然命中「不修改」。"""
    from _support.workflow_plan import (
        AC_CLAIM_VERBS, AC_INVARIANT_PHRASES, _AC_CLAIM_VERB_RE, _AC_INVARIANT_RE,
    )
    for phrase in ("语义不变", "行为不变", "逻辑不变", "保持不变", "维持不变",
                   "保持原样", "维持原状", "不做修改", "不修改", "不改动", "不改",
                   "非本卡范围", "非范围", "不在本卡", "不在范围", "范围外",
                   "不涉及", "不受影响", "不影响"):
        assert phrase in AC_INVARIANT_PHRASES, phrase
    for verb in ("实现", "修改", "新增", "支持", "满足", "覆盖", "完成", "交付", "重构", "重写",
                 "优化", "调整", "修复", "变更", "扩展", "微调", "收紧", "放宽", "缩短", "延长",
                 "减少", "增加", "替换", "删除",
                 # 落刀批审查 M1 扩入的常见修改表达
                 "改为", "改成", "补上", "换成", "更新", "移除", "启用", "取消", "调", "改"):
        assert verb in AC_CLAIM_VERBS, verb
    assert len(set(AC_INVARIANT_PHRASES)) == len(AC_INVARIANT_PHRASES)
    assert len(set(AC_CLAIM_VERBS)) == len(AC_CLAIM_VERBS)
    assert _AC_INVARIANT_RE.search("AC-X 不变")
    assert _AC_INVARIANT_RE.search("（AC-X 不变）")
    assert not _AC_INVARIANT_RE.search("AC-X 不变量校验")
    assert not _AC_INVARIANT_RE.search("AC-X 不变式")
    assert not _AC_INVARIANT_RE.search("沿用 AC-X")
    # 否定语气经「先剥离不变短语」消解；「做修改」（本卡做修改）本身是肯定认领，不排除
    for negation in ("不修改", "不做修改", "不改", "不改动"):
        assert not _AC_CLAIM_VERB_RE.search(_AC_INVARIANT_RE.sub("", negation)), negation
    assert _AC_CLAIM_VERB_RE.search("改为 5s") and _AC_CLAIM_VERB_RE.search("只调阈值")


# ── RFC-20261230-01 子案 B（issue #158）：参照/基准句与带修饰语的否定句不认领 ──

@pytest.mark.parametrize("body, skipped", [
    # 参照/基准与带修饰语的否定句 ⇒ 不认领
    ("无新增或修改产品事实层 Rule/AC；验收以 items.md R-01 与本稿 §三 为准，"
     "回归基准为既有 AC-ITEM-001（列表项既有行为均不受本次修改影响）。", ["AC-ITEM-001"]),
    ("回归基准为既有 AC-ITEM-001", ["AC-ITEM-001"]),
    ("以既有 AC-ITEM-001 为回归基准", ["AC-ITEM-001"]),
    ("AC-ITEM-001 行为保持现状（不重验）", ["AC-ITEM-001"]),
    ("AC-ITEM-001 行为保持现状", ["AC-ITEM-001"]),
    ("AC-ITEM-001 仅作对照，不承接本次验收", ["AC-ITEM-001"]),
    ("AC-ITEM-001 不在本次修改范围", ["AC-ITEM-001"]),
    ("AC-ITEM-001 不做任何修改", ["AC-ITEM-001"]),
    ("| AC-ITEM-001 | 回归基准，非本次范围 |", ["AC-ITEM-001"]),
    # 守恒：同句/同窗含肯定认领动词 ⇒ 仍认领
    ("修改既有 AC-ITEM-001 的校验规则", []),
    ("以 AC-ITEM-001 为回归基准，同时修改 AC-ITEM-001 的超时上限", []),
    ("AC-ITEM-001 不受影响，但需同步更新其文案", []),
    ("AC-ITEM-001 行为不变，仅调整超时上限", []),
    ("AC-ITEM-001 保持现状，新增一个可选字段", []),
    ("AC-ITEM-001 仅作参考，不新增任何处理逻辑", ["AC-ITEM-001"]),
    ("AC-ITEM-001 不受本次卡改动影响，但增加重试", []),
    ("把回归基准改为 AC-ITEM-001", []),
    # M443（RFC-20261230-02 子案 E / #167）& M456（RFC-20261231-02 子案 G / #181）：
    # 句界停止、空白分句分隔符回并、全窗口多字否定剥离、长定语
    ("回归基准为既有 AC-ITEM-001。本次修改菜单样式。", ["AC-ITEM-001"]),
    ("回归基准为既有 AC-ITEM-001， ；本次修改菜单样式。", ["AC-ITEM-001"]),
    ("回归基准为既有 AC-ITEM-001， \n本次修改菜单样式。", ["AC-ITEM-001"]),
    ("回归基准为既有 AC-ITEM-001（菜单展开不切换会话）。", ["AC-ITEM-001"]),
    ("无新增或修改产品事实层 Rule/AC；回归基准为既有 AC-ITEM-001"
     "（按钮显隐、菜单展开不切换会话，均不受本次焦点调整影响）。", ["AC-ITEM-001"]),
    ("回归基准为既有 AC-ITEM-001，本次不切换会话、不新增参数", ["AC-ITEM-001"]),
    ("以 AC-ITEM-001 为回归基准，本次不调整超时", ["AC-ITEM-001"]),
    # 守恒：无触发短语 / 括号内外仍有真认领动词 ⇒ 仍认领
    ("AC-ITEM-001 不支持旧格式", []),
    ("回归基准为既有 AC-ITEM-001（不切换会话，而是修改超时上限）。", []),
    ("回归基准为既有 AC-ITEM-001，不切换会话，而是修改超时上限。", []),
    ("AC-ITEM-001 不新增参数，改为调整阈值。", []),
    ("本次修改 AC-ITEM-001 的超时上限为 5s。", []),
    ("AC-ITEM-001 行为不变，但新增可选字段。", []),
])
def test_plan_ac_reference_and_negation_skips(body: str, skipped: list[str]) -> None:
    """纯函数参数表：`_ac_claim_skips` 对参照/基准句与带修饰语否定句跳过、含动词句守恒。"""
    from _support.workflow_plan import _ac_claim_skips

    got = _ac_claim_skips(body, ["AC-ITEM-001", "AC-ITEM-002"])
    assert sorted(item["ac"] for item in got) == sorted(skipped), (body, got)


def test_plan_ac_reference_multi_ac_window() -> None:
    """多 AC 同窗互不串扰：认领句里的 AC-ITEM-002 仍认领，只跳过参照 AC-ITEM-001。"""
    from _support.workflow_plan import _ac_claim_skips, _mentioned_acs

    text = "修改 AC-ITEM-002，回归基准为既有 AC-ITEM-001"
    got = _ac_claim_skips(text, ["AC-ITEM-001", "AC-ITEM-002"])
    assert [item["ac"] for item in got] == ["AC-ITEM-001"], got
    assert _mentioned_acs(text, ["AC-ITEM-001", "AC-ITEM-002"]) == ["AC-ITEM-002"]


def test_plan_reference_declaration_not_claimed_end_to_end(tmp_path: Path) -> None:
    """端到端落卡：确认稿只把既有 AC 当回归基准 ⇒ `task.acs` 与 `affected_domains` 均空。"""
    proc, task, payload = _plan_with_body(
        tmp_path,
        "无新增或修改产品事实层 Rule/AC；验收以 items.md R-01 与本稿 §三 为准，"
        "回归基准为既有 AC-AAA-001（列表项既有行为均不受本次修改影响）。",
        metadata={"affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"})
    assert task["acs"] == []
    assert task["affected_domains"] == []
    assert [item["ac"] for item in payload["skipped_acs"]] == ["AC-AAA-001"]
    assert "WARN（AC 认领）" in proc.stderr and "AC-AAA-001" in proc.stderr


def test_plan_mixed_claim_and_reference_end_to_end(tmp_path: Path) -> None:
    """端到端混合句：本卡修改 AC-HOME-001，AC-AAA-001 仅作回归基准 ⇒ 只认领前者。"""
    _proc, task, payload = _plan_with_body(
        tmp_path, "修改 AC-HOME-001 的校验规则；回归基准为既有 AC-AAA-001",
        metadata={"affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"})
    assert task["acs"] == ["AC-HOME-001"]
    assert [item["ac"] for item in payload["skipped_acs"]] == ["AC-AAA-001"]


def test_ac_claim_reference_patterns_are_code_constants() -> None:
    """参照短语与有界否定正则均为代码常量（唯一真相源）；不变量/不变式仍不算否定短语。"""
    from _support import workflow_plan as wp

    patterns = getattr(wp, "AC_INVARIANT_EXTRA_PATTERNS", ())
    assert len(patterns) >= 3, patterns
    for phrase in ("回归基准", "回归参照", "保持现状", "维持现状",
                   "仅作对照", "仅作参照", "仅作参考", "不重验", "不承接"):
        assert phrase in wp.AC_INVARIANT_PHRASES, phrase
    assert wp._AC_INVARIANT_RE.search("不受本次修改影响")
    assert wp._AC_INVARIANT_RE.search("不做任何修改")
    assert wp._AC_INVARIANT_RE.search("不在本次修改范围")
    assert not wp._AC_INVARIANT_RE.search("AC-X 不变量校验")


def test_plan_domains_follow_machine_row_when_present(tmp_path: Path) -> None:
    """机器行键在有值 ⇒ 以机器行为准（顿号切分），不被 AC 反查覆盖。"""
    _proc, task, _payload = _plan_with_body(
        tmp_path, "实现 AC-AAA-001", metadata={"affected_domains": "zzz、yyy"})
    assert task["affected_domains"] == ["zzz", "yyy"]


def test_plan_domains_declared_empty_is_not_looked_up(tmp_path: Path) -> None:
    """机器行键在值空 = 已声明空 ⇒ `[]`，不反查。"""
    proc, task, _payload = _plan_with_body(
        tmp_path, "实现 AC-AAA-001", metadata={"affected_domains": ""})
    assert task["affected_domains"] == []
    assert "反推" not in proc.stderr


def test_plan_domains_missing_row_uses_defining_facts_file(tmp_path: Path) -> None:
    """机器行键缺 ⇒ 按 AC 定义所在 `<slug>-facts.md` 反查真实 slug 作建议值 + WARN
    （修复前取编号中段 ⇒ `["aaa"]`）。"""
    proc, task, _payload = _plan_with_body(tmp_path, "实现 AC-AAA-001")
    assert task["affected_domains"] == ["aaa-bbb"]
    assert "建议值" in proc.stderr and "aaa-bbb" in proc.stderr


@pytest.mark.parametrize("rel", ["README.md", "archive/old-facts.md", "notes.md"])
def test_plan_domain_lookup_only_accepts_direct_facts_files(tmp_path: Path, rel: str) -> None:
    """反查限 facts 根直属的 `<slug>-facts.md`：README / 子目录 / 非 facts 命名不算域文件 ⇒
    AC 仍可认领，但域 `[]` + WARN。"""
    root = make_clean_project(tmp_path)
    path = root / "product" / "facts" / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("| AC ID | 验收断言 |\n|---|---|\n| AC-ODD-001 | 旧断言 |\n", encoding="utf-8")
    make_requirement_root(root, status="已确认", metadata={}, body=["## Scope", "实现 AC-ODD-001"])
    proc = run(root, "plan", "--unit", "T-D", "--requirement",
               "product/requirements/demo-req", "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json").read_text(encoding="utf-8"))
    assert task["acs"] == ["AC-ODD-001"]
    assert task["affected_domains"] == []
    assert "AC-ODD-001" in proc.stderr and "无法反查" in proc.stderr


def test_dispatch_manifest_ac_domains_share_plan_lookup(tmp_path: Path) -> None:
    """`recall.py` 的 `domains.ac` / `domains.union` 与 plan 同源：取 AC 定义所在域文件的真实
    slug，不再把编号中段（`aaa`）写进派工清单。"""
    from _support import recall
    root = make_clean_project(tmp_path)
    (root / "product" / "facts" / "aaa-bbb-facts.md").write_text(AAA_FACTS, encoding="utf-8")
    manifest = recall.build_dispatch_manifest(
        root, {"id": "T-R", "acs": ["AC-AAA-001", "AC-HOME-001"], "affected_domains": []},
        [], {"status": "not_ready"}, "")
    assert manifest["domains"]["ac"] == ["aaa-bbb", "home"]
    assert manifest["domains"]["union"] == ["aaa-bbb", "home"]


def test_plan_split_skips_invariant_declaration_in_items(tmp_path: Path) -> None:
    """split 路径同窗判定：组内 `items.md` 原文写「AC-X 语义不变」⇒ 该组卡 acs 不含 AC-X 且进
    `skipped_acs`；`_warn_unclaimed_acs` 不再对被跳过的 AC 报「未被任何组认领」。"""
    root = make_clean_project(tmp_path)
    (root / "product" / "facts" / "aaa-bbb-facts.md").write_text(AAA_FACTS, encoding="utf-8")
    req = make_split_root(root, item_ids=("R-01", "R-02"),
                          item_texts={"R-01": "实现 AC-HOME-001", "R-02": "AC-AAA-001 语义不变"},
                          body=["## Scope", "AC-AAA-001 语义不变"])
    write_split(req, [("G1", "R-01", "—", "步骤一"), ("G2", "R-02", "—", "步骤二")])
    proc = run(root, "plan", "--unit", "T-S", "--requirement",
               req.relative_to(root).as_posix(), "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    tasks_dir = root / ".atlas" / "tasks"
    assert json.loads((tasks_dir / "T-S-01" / "task.json").read_text(encoding="utf-8"))["acs"] == ["AC-HOME-001"]
    assert json.loads((tasks_dir / "T-S-02" / "task.json").read_text(encoding="utf-8"))["acs"] == []
    assert [item["ac"] for item in json.loads(proc.stdout)["skipped_acs"]] == ["AC-AAA-001"]
    assert "未被任何组认领" not in proc.stderr


def test_plan_split_body_invariant_does_not_list_claimed_ac(tmp_path: Path) -> None:
    """落刀批独立审查 m1：组标题已认领 AC-X 时，正文里的「AC-X 语义不变」不再把它列进
    `skipped_acs`、也不报「未计入本卡 acs」（否则结构化信号与 `task.acs` 自相矛盾）。"""
    root = make_clean_project(tmp_path)
    (root / "product" / "facts" / "aaa-bbb-facts.md").write_text(AAA_FACTS, encoding="utf-8")
    req = make_split_root(root, item_ids=("R-01",), item_texts={"R-01": "条目原文 R-01"},
                          body=["## Scope", "AC-AAA-001 语义不变"])
    write_split(req, [("G1", "R-01", "—", "实现 AC-AAA-001")])
    proc = run(root, "plan", "--unit", "T-S3", "--requirement",
               req.relative_to(root).as_posix(), "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert json.loads(proc.stdout)["skipped_acs"] == []
    assert "不变声明" not in proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-S3" / "task.json").read_text(encoding="utf-8"))
    assert task["acs"] == ["AC-AAA-001"]


def test_plan_domain_lookup_follows_symlinked_facts_root(tmp_path: Path) -> None:
    """落刀批独立审查 m2：facts 根是项目内的符号链接时，直属 `<slug>-facts.md` 照常反查
    （「直属」按真实路径判，两侧同 resolve）。"""
    root = make_clean_project(tmp_path)
    real = tmp_path / "real-facts"
    (root / "product" / "facts" / "aaa-bbb-facts.md").write_text(AAA_FACTS, encoding="utf-8")
    (root / "product" / "facts").rename(real)
    (root / "product" / "facts").symlink_to(real, target_is_directory=True)
    _proc, task, _payload = _plan_with_body(tmp_path, "实现 AC-AAA-001")
    assert task["affected_domains"] == ["aaa-bbb"]


def test_plan_domain_lookup_rejects_facts_root_escaping_project(tmp_path: Path) -> None:
    """守恒：facts 根经符号链接逃出项目根 ⇒ 反查按 fail-closed 落空（`[]` + WARN），不会把外部域文件
    当作直属域文件（布局层本身不拒这种 facts 根，`plan` 仍 rc 0）。"""
    import shutil
    import tempfile
    root = make_clean_project(tmp_path)
    outside = Path(tempfile.mkdtemp(prefix="atlas-outside-facts-"))
    try:
        (outside / "aaa-bbb-facts.md").write_text(AAA_FACTS, encoding="utf-8")
        (root / "product" / "facts").rename(tmp_path / "old-facts")
        (root / "product" / "facts").symlink_to(outside, target_is_directory=True)
        make_requirement_root(root, status="已确认", metadata={}, body=["## Scope", "实现 AC-AAA-001"])
        proc = run(root, "plan", "--unit", "T-D", "--requirement",
                   "product/requirements/demo-req", "--json")
        assert proc.returncode == 0, proc.stdout + proc.stderr
        task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json").read_text(encoding="utf-8"))
        assert task["acs"] == ["AC-AAA-001"]
        assert task["affected_domains"] == []
        assert "无法反查" in proc.stderr
    finally:
        (root / "product" / "facts").unlink()
        shutil.rmtree(outside, ignore_errors=True)


def test_sync_changes_accepts_logical_increment_form(tmp_path: Path) -> None:
    """子案 F 补钉（独立审查 m4）：写操作入口 `sync-changes` 与 plan 共用解析，
    `--requirement <base>/changes/<ID>` 两段逻辑形态可解析到所属 base。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已确认")
    make_requirement_root(root, slug="demo-req/changes/CHG-20261202-01",
                          kind="需求变更", related="demo-req#R-01", item_ids=("R-09",))
    for ref in ("demo-req/changes/CHG-20261202-01", "CHG-20261202-01"):
        proc = run(root, "sync-changes", "--requirement", ref, "--json")
        assert proc.returncode == 0, (ref, proc.stdout + proc.stderr)
        payload = json.loads(proc.stdout)
        assert payload["base"] == "demo-req", payload
        assert [row["change_id"] for row in payload["changes"]] == ["CHG-20261202-01"]


@pytest.mark.parametrize("verb,blocker", [("archive", "lock"), ("finish", "lock"), ("archive", "ignore")])
def test_archive_index_failure_is_visible_and_retryable(tmp_path: Path, verb: str, blocker: str) -> None:
    root = make_clean_project(_git_repo(tmp_path))
    unit = "T-INDEX"
    # 另一张卡尚未完成，避免把需求状态行暂存与归档目录的索引失败混在一起。
    _plan_and_dispatch(root, unit)
    other = run(root, "plan", "--unit", "OTHER", "--requirement", "product/requirements/req-t-index")
    assert other.returncode == 0, other.stderr
    card = root / ".atlas/tasks" / unit
    if verb == "archive":
        meta = json.loads((card / "task.json").read_text(encoding="utf-8"))
        meta["status"] = "completed"
        (card / "task.json").write_text(json.dumps(meta), encoding="utf-8")
    _commit_all(root, "track active task")
    old = f".atlas/tasks/{unit}/task.json"
    new = f".atlas/tasks/archive/{_month()}/{unit}/task.json"
    args = [verb, "--unit", unit, "--json"] + (["--force"] if verb == "finish" else [])
    stop = root / (".git/index.lock" if blocker == "lock" else ".git/info/exclude")
    before = stop.read_bytes() if stop.exists() else None
    stop.write_bytes((before or b"") + b"\n.atlas/tasks/archive/\n")
    try:
        first = run(root, *args)
        assert first.returncode == 0 and "索引" in first.stderr, first.stdout + first.stderr
        payload = json.loads(first.stdout)["archived"]
        assert (payload[0] if verb == "archive" else payload)["index_warning"]
        assert (root / new).is_file()
        assert subprocess.check_output(["git", "ls-files", "--", old, new], cwd=root).decode().splitlines() == [old]
    finally:
        if before is None:
            stop.unlink()
        else:
            stop.write_bytes(before)
    retried = run(root, *args)
    assert retried.returncode == 0, retried.stdout + retried.stderr
    assert subprocess.check_output(["git", "ls-files", "--", old, new], cwd=root).decode().splitlines() == [new]
    assert json.loads(subprocess.check_output(["git", "show", ":" + new], cwd=root))["status"] == "completed"


@pytest.mark.parametrize("state", ["clean", "lock", "split", "eol"])
def test_archive_repairs_only_managed_context_in_tracked_archive(tmp_path: Path, state: str) -> None:
    root = _git_repo(tmp_path)
    unit = "AB"
    dest = root / ".atlas/tasks/archive/2026-11" / unit
    dest.mkdir(parents=True)
    meta = {"id": unit, "status": "completed", "meta": {"member": "api", "solution": "demo"}}
    (dest / "task.json").write_text(json.dumps(meta), encoding="utf-8")
    (dest / "solution.md").write_text("# parent\n", encoding="utf-8")
    old = json.dumps({"file": ".atlas/tasks/AB/solution.md", "reason": "跨仓任务父级指针"}) + "\n"
    for name in ("implement.jsonl", "check.jsonl"):
        (dest / name).write_text(old, encoding="utf-8")
    path = dest / "check.jsonl"
    if state == "eol":
        subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=root, check=True)
        path.write_bytes(b'{"file":"note"}\n' + old.encode())
    _commit_all(root, "legacy archive")
    rel = path.relative_to(root).as_posix()
    args = ["archive", "--unit", unit]
    if state == "eol":
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n", 1))
    original = path.read_bytes()
    if state == "split":
        path.write_bytes(b'{"file":"staged"}\n' + original)
        subprocess.run(["git", "add", "--", rel], cwd=root, check=True)
        path.write_bytes(b'{"file":"unstaged"}\n' + original)
    preview = run(root, *args, "--dry-run")
    assert preview.returncode == 0 and "AB" in preview.stdout and "上下文" in preview.stdout
    assert original in path.read_bytes()
    if state == "lock":
        lock = root / ".git/index.lock"
        lock.touch()
        try:
            assert "索引" in run(root, *args).stderr
        finally:
            lock.unlink()
    retry = run(root, *args, "--json")
    assert retry.returncode == 0, retry.stdout + retry.stderr
    indexed = subprocess.check_output(["git", "show", ":" + rel], cwd=root)
    if state == "split":
        assert "索引" in retry.stderr and b"staged" in indexed and b"unstaged" not in indexed
        assert b"unstaged" in path.read_bytes()
    elif state == "eol":
        assert indexed.startswith(b'{"file":"note"}\n') and path.read_bytes().startswith(b'{"file":"note"}\r\n')
        assert "索引" in retry.stderr
    else:
        assert json.loads(indexed)["file"] == rel.rsplit("/", 1)[0] + "/solution.md"
        assert not subprocess.check_output(["git", "diff", "--name-only"], cwd=root)


@pytest.mark.parametrize("source", ["MOVE", "archive/2026-13/MOVE", "archive/2026-13/legacy"],
                         ids=["active", "bad-month", "renamed"])
def test_archive_retry_moves_staged_content_without_adding_private_files(tmp_path: Path, source: str) -> None:
    root = _git_repo(tmp_path)
    active = root / ".atlas/tasks" / source
    active.mkdir(parents=True)
    (active / "task.json").write_text('{"id":"MOVE","status":"completed"}', encoding="utf-8")
    state = active / "verify-check.json"
    check = {"status": "passed", "command": "run --private",
             "candidate": {"trees": ["."], "bases": [], "sha256": "a" * 64}}
    state.write_text(json.dumps({"checks": [check]}), encoding="utf-8")
    note = active / "notes.md"
    note.write_bytes(b"base\n")
    _commit_all(root)
    note.write_bytes(b"staged\n")
    subprocess.run(["git", "add", "--", str(note)], cwd=root, check=True)
    note.write_bytes(b"unstaged\n")
    state.write_text(json.dumps({"checks": []}), encoding="utf-8")
    lock = root / ".git/index.lock"
    lock.touch()
    args = ["archive", "--unit", "MOVE"]
    try:
        assert "索引" in run(root, *args).stderr
    finally:
        lock.unlink()
    dest = f".atlas/tasks/archive/{_month()}/MOVE"
    (root / dest / "private-note.txt").write_bytes(b"private")
    preview = run(root, *args, "--dry-run")
    retried = run(root, *args, "--json")
    assert retried.returncode == 0, retried.stdout + retried.stderr
    assert subprocess.check_output(["git", "show", f":{dest}/notes.md"], cwd=root) == b"staged\n"
    assert (root / dest / "notes.md").read_bytes() == b"unstaged\n"
    assert not subprocess.check_output(["git", "ls-files", "--", f"{dest}/private-note.txt"], cwd=root)
    indexed = subprocess.check_output(["git", "show", f":{dest}/verify-check.json"], cwd=root)
    assert b"--private" not in indexed and "command_sha256" in json.loads(indexed)["checks"][0]
    assert json.loads((root / dest / state.name).read_bytes())["checks"] == []
    assert "MOVE" in preview.stdout and "索引" in preview.stdout
    assert not subprocess.check_output(["git", "ls-files", "--", active.relative_to(root).as_posix()], cwd=root)


def test_archive_retry_never_adopts_a_different_task_by_directory_name(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    old = root / ".atlas/tasks/archive/2026-13/MOVE"
    old.mkdir(parents=True)
    (old / "task.json").write_text('{"id":"OTHER","status":"completed"}', encoding="utf-8")
    _commit_all(root)
    (old / "task.json").unlink()
    old.rmdir()
    dest = root / ".atlas/tasks/archive" / _month() / "MOVE"
    dest.mkdir(parents=True)
    (dest / "task.json").write_text('{"id":"MOVE","status":"completed"}', encoding="utf-8")
    before = subprocess.check_output(["git", "ls-files", "--stage"], cwd=root)
    result = run(root, "archive", "--unit", "MOVE", "--json")
    assert subprocess.check_output(["git", "ls-files", "--stage"], cwd=root) == before
    assert "索引" in result.stderr


def test_archive_index_merges_machine_fields_into_completed_staged_card_on_retry(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    unit = "STG"
    active = root / ".atlas/tasks" / unit
    active.mkdir(parents=True)
    card = active / "task.json"
    card.write_text(json.dumps({"id": unit, "status": "in_progress"}), encoding="utf-8")
    _commit_all(root)
    rel = card.relative_to(root).as_posix()
    staged = {"id": unit, "status": "completed", "note": "staged", "staged_only": "keep",
              "e2e_precondition": {"status": "SKIP"}}
    card.write_bytes(json.dumps(staged, indent=2).encode())
    subprocess.run(["git", "add", "--", rel], cwd=root, check=True)
    gates = {"e2e_precondition": {"status": "PASS"}, "structure_freshness": {"status": "SKIP"}}
    current = {"id": unit, "status": "completed", "note": "worktree", "worktree_only": "drop", **gates}
    current_raw = (json.dumps(current, indent=2) + "\n").replace("\n", "\r\n").encode()
    card.write_bytes(current_raw)
    lock = root / ".git/index.lock"
    lock.touch()
    try:
        first = run(root, "archive", "--unit", unit, "--json")
        assert first.returncode == 0 and "索引" in first.stderr, first.stdout + first.stderr
    finally:
        lock.unlink()
    retried = run(root, "archive", "--unit", unit, "--json")
    assert retried.returncode == 0, retried.stdout + retried.stderr
    new = f".atlas/tasks/archive/{_month()}/{unit}/task.json"
    indexed = subprocess.check_output(["git", "show", ":" + new], cwd=root)
    expected = json.dumps({**staged, **gates}, indent=2) + "\n"
    assert indexed == expected.replace("\n", "\r\n").encode()
    assert (root / new).read_bytes() == current_raw
    assert not subprocess.check_output(["git", "ls-files", "--", rel], cwd=root)


@pytest.mark.parametrize("count", [True, 1], ids=["unchanged", "updated-count"])
def test_archive_index_only_updates_changed_machine_fields(tmp_path: Path, count: bool | int) -> None:
    root = _git_repo(tmp_path)
    card = root / ".atlas/tasks/KEEP/task.json"
    card.parent.mkdir(parents=True)
    staged = {"id": "KEEP", "status": "completed", "note": "staged",
              "e2e_precondition": {"status": "PASS", "count": True}, "structure_freshness": {"status": "SKIP"}}
    original = json.dumps(staged, separators=(",", ":")).encode()
    card.write_bytes(original)
    _commit_all(root)
    gate = {"status": "PASS", "count": count}
    card.write_bytes(json.dumps({"id": "KEEP", "status": "completed", "note": "private",
                                 "e2e_precondition": gate}, indent=2).encode())
    result = run(root, "archive", "--unit", "KEEP")
    assert result.returncode == 0, result.stdout + result.stderr
    new = f".atlas/tasks/archive/{_month()}/KEEP/task.json"
    indexed = subprocess.check_output(["git", "show", ":" + new], cwd=root)
    actual = json.loads(indexed)
    assert actual == {**staged, "e2e_precondition": gate}
    assert type(actual["e2e_precondition"]["count"]) is type(count)
    if count is True:
        assert indexed == original


@pytest.mark.parametrize("indent,tail,clean", [
    (2, "", False), (2, "\r\n", False), (None, "\r\n", False), (2, "\r\n", True),
], ids=["finish", "trailing-crlf", "single-line", "archive-attributes"])
def test_archive_index_crlf_card_stays_clean_after_merge(
        tmp_path: Path, indent: int | None, tail: str, clean: bool) -> None:
    root = _git_repo(tmp_path)  # core.autocrlf=false
    if clean:
        (root / ".gitattributes").write_bytes(b".atlas/tasks/archive/**/task.json text eol=crlf\n")
    card = root / ".atlas/tasks/CRLF/task.json"
    card.parent.mkdir(parents=True)
    staged = {"id": "CRLF", "status": "completed" if tail else "in_progress", "note": "same"}
    card.write_bytes(json.dumps(staged, indent=indent).replace("\n", "\r\n").encode())
    _commit_all(root)
    current = {**staged, "status": "completed", "e2e_precondition": {"status": "PASS"},
               "structure_freshness": {"status": "SKIP"}}
    current_raw = (json.dumps(current, indent=indent).replace("\n", "\r\n") + tail).encode()
    card.write_bytes(current_raw)
    result = run(root, "archive", "--unit", "CRLF", "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    new = f".atlas/tasks/archive/{_month()}/CRLF/task.json"
    assert (root / new).read_bytes() == current_raw
    indexed = subprocess.check_output(["git", "show", ":" + new], cwd=root)
    assert indexed == (current_raw.replace(b"\r\n", b"\n") if clean else current_raw)
    assert subprocess.check_output(["git", "diff", "--name-only"], cwd=root) == b""


def test_reindex_archived_card_moves_index_entry(tmp_path: Path) -> None:
    """T7 dogfood 缺陷钉：归档后索引跟随迁移，避免 active + archive 双份同 ID 卡同树。"""
    import shutil as _shutil

    from _support.workflow_finish import _reindex_archived_card

    root = _git_repo(tmp_path)
    card = root / ".atlas" / "tasks" / "T-ARC"
    card.mkdir(parents=True)
    (card / "task.json").write_text("{}", encoding="utf-8")
    subprocess.run(["git", "add", ".atlas/tasks/T-ARC"], cwd=root, check=True)
    _commit_all(root, "card")
    dest = root / ".atlas" / "tasks" / "archive" / _month() / "T-ARC"
    dest.parent.mkdir(parents=True)
    _shutil.move(str(card), str(dest))
    _reindex_archived_card(root, card, {"status": "moved",
                                        "path": dest.relative_to(root).as_posix()})
    tracked = set(subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True,
                                 text=True).stdout.split("\0"))
    assert f".atlas/tasks/archive/{_month()}/T-ARC/task.json" in tracked
    assert ".atlas/tasks/T-ARC/task.json" not in tracked


def write_spec(root: Path, rel: str, globs: list[str], body: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    fm = "---\npaths:\n" + "".join(f"  - '{g}'\n" for g in globs) + "---\n\n"
    p.write_text(fm + body, encoding="utf-8")


def test_context_is_read_only_and_scoped(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    write_spec(root, ".atlas/spec/structure/tour.md", ["**"], "# 导航")
    write_spec(root, ".atlas/spec/structure/domains/web.md", ["apps/web/**"], "# 前端规范")
    write_spec(root, ".atlas/spec/structure/domains/api.md", ["apps/api/**"], "# 后端规范")

    p = run(root, "context", "--paths", "apps/web/a.ts")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "web.md" in p.stdout and "前端规范" in p.stdout
    assert "api.md" not in p.stdout
    assert not (root / ".atlas" / "tasks").exists(), "context 不得建任务目录"
    assert not (root / ".atlas" / "tasks" / "T-01" / "dispatch.md").exists()


def test_context_explicit_scope_has_no_tour_fallback(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    write_spec(root, ".atlas/spec/structure/tour.md", ["**"], "# 导航")
    p = run(root, "context", "--paths", "apps/web/a.ts")
    assert p.returncode == 0
    assert "tour.md" not in p.stdout and "导航" not in p.stdout


def test_context_unit_matches_dispatch(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    write_spec(root, ".atlas/spec/structure/domains/web.md", ["apps/web/**"], "# 前端规范")
    write_spec(root, ".atlas/spec/structure/domains/api.md", ["apps/api/**"], "# 后端规范")
    run(root, "plan", "--unit", "T-02", "--requirement", text_req(root, "请落实 AC-HOME-001"))
    run(root, "dispatch", "--unit", "T-02", "--paths", "apps/web/a.ts")

    p = run(root, "context", "--unit", "T-02")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "web.md" in p.stdout and "api.md" not in p.stdout


def test_context_requires_paths_or_unit(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "context")
    assert p.returncode == 2 and "至少提供" in p.stderr


# ── 需求条目与覆盖（#71/#72/#73，2026-11-21）────────────────────────────────

from _support.workflow_verify import coverage_matrix_findings  # noqa: E402


def test_plan_with_requirement_writes_items_and_matrix(tmp_path: Path) -> None:
    """M472（RFC-20270101-01 子案 A / #189）：单卡默认预填本节点全部条目——
    领取表机器行 `| R-NN | <落点>#R-NN |` 与 `领取条目数：N`；矩阵同步 N 行四格 `UNRESOLVED`
    （verify 恰一条汇总 WARN，不是 4N 条留空）；零领取出口的说明行保留。"""
    root = make_clean_project(tmp_path)
    req_rel = text_req(root, "请落实 AC-HOME-001")
    p = run(root, "plan", "--unit", "T-01", "--requirement", req_rel)
    assert p.returncode == 0, p.stdout + p.stderr
    task_dir = root / ".atlas" / "tasks" / "T-01"
    items_text = (task_dir / "requirement-items.md").read_text(encoding="utf-8")
    assert "| ID | 来源 |" in items_text
    assert "领取条目数：待填" not in items_text
    assert "领取条目数：0（本卡不承接需求条目）" in items_text  # 零领取出口的说明行保留
    rows = [ln for ln in items_text.splitlines() if ln.startswith("| R-")]
    assert rows, items_text
    for ln in rows:
        rid = ln.strip("|").split("|")[0].strip()
        assert ln == f"| {rid} | {req_rel}#{rid} |", ln
    n = len(rows)
    assert f"领取条目数：{n}" in items_text
    assert "实现后、verify 前" in p.stdout
    findings = coverage_matrix_findings(task_dir)
    assert len(findings) == 1 and "UNRESOLVED" in findings[0], findings
    matrix_text = (task_dir / "coverage-matrix.md").read_text(encoding="utf-8")
    assert "| ID | PRD | 设计文档 | 实现 | E2E |" in matrix_text
    matrix_rows = [ln for ln in matrix_text.splitlines() if ln.startswith("| R-")]
    assert [ln.strip("|").split("|")[0].strip() for ln in matrix_rows] == [
        ln.strip("|").split("|")[0].strip() for ln in rows]
    assert all([c.strip() for c in ln.strip("|").split("|")[1:]] == ["UNRESOLVED"] * 4
               for ln in matrix_rows), matrix_rows


def test_plan_without_requirement_skips_skeletons(tmp_path: Path) -> None:
    """requirement 模式唯一入口：缺 --requirement ⇒ exit2，不写任何卡/骨架。"""
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-03")
    assert p.returncode == 2
    assert "缺少 --requirement" in p.stderr
    task_dir = root / ".atlas" / "tasks" / "T-03"
    assert not task_dir.exists()


def test_coverage_matrix_skips_cards_without_items(tmp_path: Path) -> None:
    assert coverage_matrix_findings(tmp_path) == []


def _write_items(task_dir: Path, ids: list[str], *, no_req_marker: bool = False) -> None:
    """领取引用表夹具（requirement 模式；旧直填四列表由 test_legacy_items_table_short_circuits 单独测）。"""
    lines = ["# 需求条目领取表", "", "| ID | 来源 |", "|---|---|"]
    lines += [f"| {i} | product/requirements/demo-req#{i} |" for i in ids]
    if no_req_marker:
        lines += ["", "领取条目数：0（本卡不承接需求条目）"]
    else:
        lines += ["", f"领取条目数：{len(ids)}"]
    (task_dir / "requirement-items.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")


def _write_legacy_items(task_dir: Path, ids: list[str]) -> None:
    lines = ["# 需求条目表", "", "| ID | 页码 | 章节 | 原文 |", "|---|---|---|---|"]
    lines += [f"| {i} | p{i} | §1 | 原文 {i} |" for i in ids]
    (task_dir / "requirement-items.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")


def test_legacy_items_table_short_circuits(tmp_path: Path) -> None:
    """旧直填四列表：WARN 指引 migrate-legacy 并短路（不再做矩阵漏覆盖对账）。"""
    _write_legacy_items(tmp_path, ["R-001"])
    findings = coverage_matrix_findings(tmp_path)
    assert len(findings) == 1
    assert "旧直填格式已退役" in findings[0] and "migrate-legacy" in findings[0]


def _write_matrix(task_dir: Path, rows: list[tuple[str, ...]],
                  header: str = "| ID | PRD | 设计文档 | 实现 | E2E |") -> None:
    lines = ["# 需求条目覆盖矩阵", "", header, "|---|---|---|---|---|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    (task_dir / "coverage-matrix.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")


def test_matrix_missing_is_reported(tmp_path: Path) -> None:
    _write_items(tmp_path, ["R-001"])
    findings = coverage_matrix_findings(tmp_path)
    assert len(findings) == 1 and "coverage-matrix.md 不存在" in findings[0]


def test_items_zero_rows_undeclared_is_reported(tmp_path: Path) -> None:
    _write_items(tmp_path, [])
    findings = coverage_matrix_findings(tmp_path)
    assert any("零领取行" in f for f in findings)


def test_items_zero_rows_declared_only_matrix_missing(tmp_path: Path) -> None:
    _write_items(tmp_path, [], no_req_marker=True)
    findings = coverage_matrix_findings(tmp_path)
    assert len(findings) == 1 and "coverage-matrix.md 不存在" in findings[0]


def test_matrix_blank_and_unresolved_cells_are_reported(tmp_path: Path) -> None:
    _write_items(tmp_path, ["R-001", "R-002"])
    _write_matrix(tmp_path, [
        ("R-001", "覆盖（new-version-selector.tsx）", "", "不涉及（无 UI）", "覆盖（cases/app.md）"),
        ("R-002", "UNRESOLVED", "覆盖（prd.md）", "覆盖（impl.ts）", "覆盖（e2e.md）"),
    ])
    findings = coverage_matrix_findings(tmp_path)
    assert any("留空" in f and "R-001" in f for f in findings)
    assert any("UNRESOLVED" in f and "R-002" in f for f in findings)
    assert not any("漏覆盖" in f or "幽灵行" in f for f in findings)


def test_matrix_illegal_cell_value_is_reported(tmp_path: Path) -> None:
    _write_items(tmp_path, ["R-001"])
    _write_matrix(tmp_path, [("R-001", "已做", "覆盖（b）", "覆盖（c）", "覆盖（d）")])
    findings = coverage_matrix_findings(tmp_path)
    assert any("值非法" in f and "已做" in f for f in findings)


def test_matrix_bad_header_is_reported(tmp_path: Path) -> None:
    _write_items(tmp_path, ["R-001"])
    _write_matrix(tmp_path, [("R-001", "覆盖（a）", "覆盖（b）", "覆盖（c）", "覆盖（d）")],
                  header="| ID | PRD | 设计 | 实现 | E2E |")
    findings = coverage_matrix_findings(tmp_path)
    assert any("表头缺「设计文档」" in f for f in findings)


def test_matrix_clean_passes(tmp_path: Path) -> None:
    _write_items(tmp_path, ["R-001"])
    _write_matrix(tmp_path, [("R-001", "覆盖（prd.md）", "覆盖（design.md）",
                              "覆盖（impl.ts）", "覆盖（e2e.md）")])
    assert coverage_matrix_findings(tmp_path) == []


def test_matrix_row_diff_reported_both_directions(tmp_path: Path) -> None:
    _write_items(tmp_path, ["R-001", "R-002"])
    _write_matrix(tmp_path, [
        ("R-001", "覆盖（a）", "覆盖（b）", "覆盖（c）", "覆盖（d）"),
        ("R-999", "覆盖（a）", "覆盖（b）", "覆盖（c）", "覆盖（d）"),
    ])
    findings = coverage_matrix_findings(tmp_path)
    assert any("漏覆盖" in f and "R-002" in f for f in findings)
    assert any("幽灵行" in f and "R-999" in f for f in findings)


# ── 需求落点模式（RFC-20261122-03，2026-11-22）────────────────────────────────

from _support.workflow_plan import (  # noqa: E402
    CLAIM_NONE_MARKER, REQUIREMENT_DOC_FILE, detect_requirement_root,
    logical_requirement_root_ref, requirement_pointer_text,
    resolve_requirement_root, claim_table_item_ids,
)
from _support.workflow_verify import (  # noqa: E402
    read_requirement_status, requirement_root_findings,
)


def _legal_delta_lines(affected_raw: str) -> list[str]:
    """按声明的受影响域生成合法的「按域变更 delta」节行（空域 ⇒ 节体整行「无」）。
    RFC-20270101-01 子案 B2 起 plan 对已声明变更包的确认稿做写回预检，夹具声明了域就得合法。"""
    declared = [d.strip() for d in re.split(r"[、,，]", str(affected_raw or "")) if d.strip()]
    out = ["", "## 按域变更 delta"]
    if not declared:
        return out + ["", "无"]
    for slug_ in declared:
        fn = f"FN-{re.sub(r'[^A-Za-z0-9]+', '-', slug_).strip('-').upper()}-001"
        out += ["", f"### 域：{slug_}", "",
                "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
                "|---|---|---|---|---|",
                f"| add | FN | {fn} | | {fn} \\| 新功能 |"]
    return out


def make_requirement_root(root: Path, slug: str = "demo-req", *,
                          status: str | None = "已确认",
                          item_ids: tuple[str, ...] = ("R-01", "R-02"),
                          kind: str | None = None,
                          related: str | None = None,
                          metadata: dict[str, str] | None = None,
                          body: list[str] | None = None) -> Path:
    """需求落点夹具：<assets_root>/requirements/<slug>/（确认稿 + 条目表 + 转换稿）。

    `metadata`（RFC-20261128-01-B2）：变更包元数据行，插在状态行之后。`None`（缺省）且非增量
    类型 ⇒ 按 RFC-20270101-01 子案 B1 的模板骨架给缺省三行 + 文末零域 delta 节（plan 的写回
    预检才放行）；传 `{}` ⇒ 显式不带（专测「缺字段」的用例）。
    `body`（#87）：确认稿正文行；缺省为最小 Scope 段。
    """
    req_dir = root / "product" / "requirements" / slug
    (req_dir / "work").mkdir(parents=True, exist_ok=True)
    is_increment = kind in ("需求变更", "缺陷")
    default_package = metadata is None and not is_increment
    if default_package:
        metadata = {"affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"}
    lines = ["# 演示需求", ""]
    if kind is not None:
        lines.append(f"**类型**：{kind}")
    if related is not None:
        lines.append(f"**关联需求**：{related}")
    if is_increment:
        lines.append("**基线需求状态**：已确认")
    if status is not None:
        lines.append(f"**状态**：{status}")
    for key, value in (metadata or {}).items():
        lines.append(f"**{key}**：{value}")
    lines += body if body is not None else ["", "## Scope", "", "- 事项甲", "- 事项乙", ""]
    if default_package:
        lines += ["", "## 按域变更 delta", "", "无"]
    elif isinstance(metadata, dict) and "affected_domains" in metadata \
            and not any("按域变更 delta" in ln for ln in lines):
        # 显式声明了受影响域（含空）且正文未自带 delta 节 ⇒ 自动补合法 delta（夹具「声明了域就合法」）；
        # 专测缺字段 / 缺节的用例请自行控制 metadata 与 body。
        lines += _legal_delta_lines(str(metadata.get("affected_domains") or ""))
    (req_dir / REQUIREMENT_DOC_FILE).write_text("\n".join(lines), encoding="utf-8")
    table = ["# 落点条目表", "", "| ID | 页码 | 章节 | 原文 |", "|---|---|---|---|"]
    table += [f"| {i} | p1 | §2 | 条目原文 {i} |" for i in item_ids]
    if is_increment:
        table += ["", f"条目总数：{len(item_ids)}"]
    (req_dir / "items.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    source_name = {"缺陷": "缺陷报告.md", "需求变更": "变更请求.md"}.get(
        kind, "需求PDF-全文.md")
    source_text = "<!-- page 1 -->\n条目原文 R-01\n"
    if kind == "需求变更":
        source_text += "\n**变更原因**：验收范围调整。\n**阶段**：prod\n"
    (req_dir / "work" / source_name).write_text(source_text, encoding="utf-8")
    return req_dir


def text_req(root: Path, text: str, *, slug: str | None = None,
              metadata: dict[str, str] | None = None) -> str:
    """把直填文本转成已确认需求落点（requirement 模式测试夹具）；`metadata` 透传给
    `make_requirement_root`（`{}` = 不带变更包骨架，专测缺字段 / 绕开写回门）。"""
    base = slug or ("auto-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10])
    candidate = base
    idx = 1
    while True:
        req_dir = root / "product" / "requirements" / candidate
        if not req_dir.exists():
            break
        doc = req_dir / REQUIREMENT_DOC_FILE
        try:
            if doc.is_file() and text in doc.read_text(encoding="utf-8"):
                return f"product/requirements/{candidate}"
        except OSError:
            pass
        idx += 1
        candidate = f"{base}-{idx}"
    make_requirement_root(root, slug=candidate, status="已确认", metadata=metadata,
                          body=["", "## 正文", ""] + text.splitlines())
    return f"product/requirements/{candidate}"


def _write_claims(task_dir: Path, ids: list[str], *,
                  root_rel: str = "product/requirements/demo-req",
                  source_cell: str | None = None,
                  none_marker: bool = False) -> None:
    """领取引用表夹具：source_cell 非空时覆盖所有行的来源列（非法形态测试用）。"""
    lines = ["# 需求条目领取表", "", "| ID | 来源 |", "|---|---|"]
    for i in ids:
        cell = source_cell if source_cell is not None else f"{root_rel}#{i}"
        lines.append(f"| {i} | {cell} |")
    if none_marker:
        lines += ["", f"领取条目数：0（{CLAIM_NONE_MARKER}）"]
    (task_dir / "requirement-items.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")


def test_detect_requirement_root_modes(tmp_path: Path) -> None:
    req_dir = make_requirement_root(tmp_path)
    assert detect_requirement_root(req_dir) == req_dir
    assert detect_requirement_root(req_dir / REQUIREMENT_DOC_FILE) == req_dir
    plain = tmp_path / "plain.txt"
    plain.write_text("普通直填文本", encoding="utf-8")
    assert detect_requirement_root(plain) is None
    assert detect_requirement_root(tmp_path / "no-such-dir") is None


def test_archived_increment_node_resolves_and_falls_back(tmp_path: Path) -> None:
    """批 4 工具链落点：归档后的嵌套节点仍可解析，逻辑引用回落活跃形态。"""
    import shutil

    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    make_requirement_root(root, slug="demo-req/changes/CHG-20261202-01",
                          kind="需求变更", related="demo-req#R-01")
    active = root / "product" / "requirements" / "demo-req"
    archive = root / "product" / "requirements" / "archive" / "2026-12"
    archive.mkdir(parents=True)
    shutil.move(str(active), str(archive / "demo-req"))
    archived_node = archive / "demo-req" / "changes" / "CHG-20261202-01"
    ref = archived_node.relative_to(root).as_posix()
    assert resolve_requirement_root(root, ref) == archived_node.resolve()
    assert logical_requirement_root_ref(root, archived_node) == (
        "product/requirements/demo-req/changes/CHG-20261202-01")


def _increment_nodes(root: Path) -> tuple[Path, Path]:
    """base + 一个缺陷节点 + 一个变更节点（RFC-20261229-01 子案 F 夹具）。"""
    from _support.workflow_plan import resolve_requirement_argument  # noqa: F401
    make_requirement_root(root)
    make_requirement_root(root, slug="demo-req/bugs/BUG-20261202-01",
                          kind="缺陷", related="demo-req#R-01")
    make_requirement_root(root, slug="demo-req/changes/CHG-20261202-01",
                          kind="需求变更", related="demo-req#R-01")
    reqs = root / "product" / "requirements"
    return (reqs / "demo-req" / "bugs" / "BUG-20261202-01").resolve(), \
        (reqs / "demo-req" / "changes" / "CHG-20261202-01").resolve()


def test_requirement_argument_accepts_requirements_root_relative_forms(tmp_path: Path) -> None:
    """`<base>/<container>/<ID>` 与 `archive/<YYYY-MM>/<base-slug>` 是仓内既有引用形态
    （`_increment_destination` 接受它作 `--unit`），四个 `--requirement` 入口共用本解析（RFC-20261229-01 子案 F）。"""
    import shutil

    from _support.workflow_plan import resolve_requirement_argument
    root = make_clean_project(tmp_path)
    bug_node, chg_node = _increment_nodes(root)
    req_root, state, _cands = resolve_requirement_argument(root, "demo-req/bugs/BUG-20261202-01")
    assert (req_root, state) == (bug_node, "ok")
    req_root, state, _cands = resolve_requirement_argument(root, "demo-req/changes/CHG-20261202-01")
    assert (req_root, state) == (chg_node, "ok")
    archive = root / "product" / "requirements" / "archive" / "2026-12"
    archive.mkdir(parents=True)
    shutil.move(str(root / "product" / "requirements" / "demo-req"), str(archive / "demo-req"))
    req_root, state, _cands = resolve_requirement_argument(root, "archive/2026-12/demo-req")
    assert (req_root, state) == ((archive / "demo-req").resolve(), "ok")


def test_plan_requirement_root_relative_increment_dir_resolves(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    _increment_nodes(root)
    p = run(root, "plan", "--unit", "T-01", "--requirement", "demo-req/bugs/BUG-20261202-01", "--dry-run")
    assert p.returncode == 0, p.stdout + p.stderr


def test_requirement_argument_decoy_dir_at_root_falls_back_to_logical(tmp_path: Path) -> None:
    """项目根下同名干扰目录（含 requirement.md）不得遮蔽资产根内的真落点：直判实体过布局校验才早退。"""
    from _support.workflow_plan import resolve_requirement_argument
    root = make_clean_project(tmp_path)
    bug_node, _chg_node = _increment_nodes(root)
    decoy = root / "demo-req" / "bugs" / "BUG-20261202-01"
    decoy.mkdir(parents=True)
    (decoy / "requirement.md").write_text("# 干扰目录\n", encoding="utf-8")
    req_root, state, _cands = resolve_requirement_argument(root, "demo-req/bugs/BUG-20261202-01")
    assert (req_root, state) == (bug_node, "ok")
    assert req_root != decoy.resolve()


def test_plan_requirement_layout_error_still_dies_without_fallback(tmp_path: Path) -> None:
    """守恒：布局损坏（requirements 经 symlink 逃逸）时逻辑形态回落不得把它变成 fail-open。"""
    import shutil

    root = make_clean_project(tmp_path)
    _increment_nodes(root)
    outside = tmp_path / "outside"
    shutil.move(str(root / "product" / "requirements"), str(outside))
    (root / "product" / "requirements").symlink_to(outside, target_is_directory=True)
    p = run(root, "plan", "--unit", "T-01", "--requirement", "demo-req/bugs/BUG-20261202-01", "--dry-run")
    assert p.returncode == 2, p.stdout + p.stderr
    assert not (root / ".atlas" / "tasks" / "T-01").exists()


def test_plan_requirement_separator_error_keeps_requirement_hint(tmp_path: Path) -> None:
    """含路径分隔符的引用解析失败：不再挂「直填文本已退役」归因，但保留建落点指引。"""
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-01", "--requirement", "no-such/bugs/BUG-20261202-01", "--dry-run")
    assert p.returncode == 2, p.stdout + p.stderr
    err = p.stdout + p.stderr
    assert "需求落点引用无法解析" in err
    assert "已退役" not in err
    assert "先运行 `atlas workflow requirement" in err
    p = run(root, "plan", "--unit", "T-01", "--requirement", "just some text", "--dry-run")
    assert p.returncode == 2, p.stdout + p.stderr
    assert "已退役" in p.stdout + p.stderr


def test_plan_requirement_root_mode_points_not_copies(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req_dir = make_requirement_root(root)
    p = run(root, "plan", "--unit", "T-10", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "落点模式" in p.stdout

    task_dir = root / ".atlas" / "tasks" / "T-10"
    prd_text = (task_dir / "prd.md").read_text(encoding="utf-8")
    # 单源：卡 §1 是指针，不复制确认稿/条目正文
    assert "唯一住址" in prd_text
    assert "事项甲" not in prd_text and "条目原文" not in prd_text
    items_text = (task_dir / "requirement-items.md").read_text(encoding="utf-8")
    assert "| ID | 来源 |" in items_text
    assert "条目原文" not in items_text  # 领取表不复制正文
    meta = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    assert meta["requirement_root"] == "product/requirements/demo-req"
    matrix_text = (task_dir / "coverage-matrix.md").read_text(encoding="utf-8")
    assert "| ID | PRD | 设计文档 | 实现 | E2E |" in matrix_text


def test_plan_requirement_root_unconfirmed_warns_not_blocks(tmp_path: Path) -> None:
    """状态门 A（plan 硬拒）：候选 / 缺状态 ⇒ exit 2，不写卡。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="候选")
    p = run(root, "plan", "--unit", "T-11", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 2
    assert "候选" in p.stderr and "已确认" in p.stderr
    assert not (root / ".atlas/tasks/T-11").exists()

    root2 = make_clean_project(tmp_path / "s2")
    make_requirement_root(root2, status=None)
    p2 = run(root2, "plan", "--unit", "T-11", "--requirement",
             "product/requirements/demo-req")
    assert p2.returncode == 2
    assert "缺失" in p2.stderr
    assert not (root2 / ".atlas/tasks/T-11").exists()

    root3 = make_clean_project(tmp_path / "s3")
    # B2 起已确认缺变更包字段会有字段 WARN（test_plan_change_package_warns_and_json_summary 钉）；
    # 本段钉「补齐后零 WARN」：字段齐 + 无其他落点问题 ⇒ stderr 无任何需求落点 WARN
    make_requirement_root(root3, status="已确认",
                          metadata={"primary_domain": "billing",
                                    "affected_domains": "billing",
                                    "fact_snapshot": "billing → p1"})
    p3 = run(root3, "plan", "--unit", "T-11", "--requirement",
             "product/requirements/demo-req")
    assert p3.returncode == 0 and "WARN（需求落点）" not in p3.stderr


def test_plan_requirement_root_template_body_single_card(tmp_path: Path) -> None:
    """#87：模板化单需求确认稿不得按排版拆卡（红先：修复前 9 个标记 → 9 卡）。"""
    root = make_clean_project(tmp_path)
    body = [
        "## 1. 背景与目标", "工具注册与契约需要一次原子改动。",
        "## 3. 目标行为",
        "1. **工具注册与契约**：注册 `billing.tool`。",
        "2. 校验入参。", "3. 落库。", "4. 返回结果。", "5. 记录审计。",
        "## 5. 按域变更 delta", "### 域：demo", "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| add | FN | FN-DEMO-001 | | FN-DEMO-001 \\| 演示功能 |",
        "## 9. 确认记录",
        "1. 与维护者确认范围。", "2. 与维护者确认验收。", "3. 与维护者确认排期。",
    ]
    make_requirement_root(
        root, status="已确认", body=body,
        metadata={"primary_domain": "demo", "affected_domains": "demo",
                  "fact_snapshot": "demo → 事实路径"})
    p = run(root, "plan", "--unit", "T-87", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas" / "tasks" / "T-87").is_dir()
    assert not (root / ".atlas" / "tasks" / "T-87-01").exists()
    assert "生成 1 个工作单元" in p.stdout
    assert "9 处排版标记" in p.stderr and "split.md" in p.stderr


def test_plan_requirement_doc_checkboxes_do_not_split(tmp_path: Path) -> None:
    """#87：确认稿里的验收勾选框只是正文，不做拆卡触发。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, body=[
        "## 8. 上线与验收边界", "- [ ] 通过验收", "- [ ] 通过回归", "- [x] 已完成项"])
    p = run(root, "plan", "--unit", "T-88", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas" / "tasks" / "T-88").is_dir()
    assert not (root / ".atlas" / "tasks" / "T-88-01").exists()
    assert "3 处排版标记" in p.stderr


def test_plan_split_file_splits_with_deps(tmp_path: Path) -> None:
    """split.md 4 列表：组/条目/依赖/标题；标题去 Markdown 装饰；split_source=split_file。"""
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [
        ("G1", "R-01", "—", "**接口层** `AC-HOME-001`"),
        ("G2", "R-02", "G1", "页面层"),
    ])
    p = run(root, "plan", "--unit", "T-89", "--requirement",
            "product/requirements/demo-req", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    assert payload["split_source"] == "split_file"
    assert [t["id"] for t in payload["tasks"]] == ["T-89-01", "T-89-02"]
    base = root / ".atlas" / "tasks"
    meta1 = json.loads((base / "T-89-01" / "task.json").read_text(encoding="utf-8"))
    meta2 = json.loads((base / "T-89-02" / "task.json").read_text(encoding="utf-8"))
    assert meta1["title"] == "接口层 AC-HOME-001"
    assert meta1["acs"] == ["AC-HOME-001"]
    assert meta2["depends_on"] == ["T-89-01"]


def test_plan_split_single_group_single_card(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01",))
    write_split(req, [("G1", "R-01", "—", "只有一个任务")])
    p = run(root, "plan", "--unit", "T-90", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas" / "tasks" / "T-90" / "task.json").is_file()
    assert not (root / ".atlas" / "tasks" / "T-90-01").exists()
    meta = json.loads((root / ".atlas" / "tasks" / "T-90" / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["split_group"] == "G1"


def test_plan_split_empty_table_fail_closed(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root)
    (req / "split.md").write_text("| 组 | 条目 | 依赖 | 标题 |\n|---|---|---|---|\n",
                                  encoding="utf-8")
    p = run(root, "plan", "--unit", "T-91", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "无数据行" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-91").exists()


def test_plan_split_unreadable_symlink_dir_fail_closed(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root)
    target = tmp_path / "elsewhere.md"
    target.write_text("| 组 | 条目 | 依赖 | 标题 |\n|---|---|---|---|\n| G1 | R-01 | — | A |\n",
                      encoding="utf-8")
    (req / "split.md").symlink_to(target)
    p = run(root, "plan", "--unit", "T-92", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2 and "symlink" in p.stderr
    (req / "split.md").unlink()
    (req / "split.md").mkdir()
    p2 = run(root, "plan", "--unit", "T-92", "--requirement", "product/requirements/demo-req")
    assert p2.returncode == 2 and "不是普通文件" in p2.stderr
    (req / "split.md").rmdir()
    (req / "split.md").write_bytes(b"\xff\xfe\x00bad")
    p3 = run(root, "plan", "--unit", "T-92", "--requirement", "product/requirements/demo-req")
    assert p3.returncode == 2 and "不可读" in p3.stderr
    assert "Traceback" not in (p3.stdout + p3.stderr)


def test_plan_split_malformed_and_multi_table_fail_closed(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root)
    (req / "split.md").write_text("| 组 | 条目 | 标题 |\n|---|---|---|\n| G1 | R-01 | A |\n",
                                  encoding="utf-8")
    p = run(root, "plan", "--unit", "T-93", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2 and "缺表头" in p.stderr
    (req / "split.md").write_text(
        "| 组 | 条目 | 依赖 | 标题 |\n|---|---|---|---|\n| G1 | R-01 | — | A |\n"
        "| 组 | 条目 | 依赖 | 标题 |\n|---|---|---|---|\n| G2 | R-02 | — | B |\n",
        encoding="utf-8")
    p2 = run(root, "plan", "--unit", "T-93", "--requirement", "product/requirements/demo-req")
    assert p2.returncode == 2 and "只能有一张" in p2.stderr


def test_plan_split_acs_and_unclaimed_warn(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    (root / "product" / "facts" / "home-facts.md").write_text(
        "# PRD\n| AC-HOME-001 | a |\n| AC-HOME-002 | b |\n", encoding="utf-8")
    req = make_split_root(
        root, item_ids=("R-01",), item_texts={"R-01": "只认第一条 AC-HOME-001"},
        body=["## Scope", "覆盖 AC-HOME-002 的上下文"])
    write_split(req, [("G1", "R-01", "—", "组标题")])
    p = run(root, "plan", "--unit", "T-94", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas" / "tasks" / "T-94" / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["acs"] == ["AC-HOME-001"]
    assert "AC-HOME-002" in p.stderr and "未被任何组认领" in p.stderr


def test_plan_split_rejects_ghost_item(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root)
    write_split(req, [("G1", "R-99", "—", "A")])
    p = run(root, "plan", "--unit", "T-95", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "不在本节点 items.md" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-95").exists()


def test_plan_split_rejects_cross_node_item(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root)
    make_requirement_root(root, slug="demo-req/changes/CHG-20261202-01",
                          kind="需求变更", related="demo-req#R-01", item_ids=("R-09",))
    write_split(req, [("G1", "R-09", "—", "A")])
    p = run(root, "plan", "--unit", "T-96", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2
    assert "跨节点" in p.stderr and "R-09" in p.stderr


def test_plan_split_rejects_duplicate_group_empty_entries_single_dep(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root)
    write_split(req, [("G1", "R-01", "—", "A"), ("G1", "R-02", "—", "B")])
    p = run(root, "plan", "--unit", "T-97", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2 and "组 id 重复" in p.stderr
    write_split(req, [("G1", "—", "—", "A")])
    p2 = run(root, "plan", "--unit", "T-97", "--requirement", "product/requirements/demo-req")
    assert p2.returncode == 2 and "条目列为空" in p2.stderr
    write_split(req, [("G1", "R-01", "G1", "A")])
    p3 = run(root, "plan", "--unit", "T-97", "--requirement", "product/requirements/demo-req")
    assert p3.returncode == 2 and "只有 1 组" in p3.stderr


def test_plan_split_unreferenced_items_warn(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A")])
    p = run(root, "plan", "--unit", "T-98", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "未被任何组引用" in p.stderr and "R-02" in p.stderr


def test_plan_split_claim_rewrite_preserves_manual_rows(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02", "R-03"))
    write_split(req, [
        ("G1", "R-01", "—", "A"),
        ("G2", "R-02", "—", "B"),
    ])
    run(root, "plan", "--unit", "T-99", "--requirement", "product/requirements/demo-req")
    claim = root / ".atlas" / "tasks" / "T-99-01" / "requirement-items.md"
    with claim.open("a", encoding="utf-8") as fh:
        fh.write("| R-03 | manual |\n\n人工备注：保留这一行\n")
    write_split(req, [
        ("G1", "R-01, R-02", "—", "A"),
        ("G2", "R-03", "—", "B"),
    ])
    p = run(root, "plan", "--unit", "T-99", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "WARN" in p.stderr and "T-99-01" in p.stderr
    text = claim.read_text(encoding="utf-8")
    assert "| R-01 | product/requirements/demo-req#R-01 |" in text
    assert "| R-02 | product/requirements/demo-req#R-02 |" in text
    assert "| R-03 | manual |" in text
    assert "人工备注：保留这一行" in text


def test_plan_split_guard_no_requirement_and_n1(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A"), ("G2", "R-02", "—", "B")])
    run(root, "plan", "--unit", "T-GUARD", "--requirement", "product/requirements/demo-req")
    p = run(root, "plan", "--unit", "T-GUARD")
    assert p.returncode == 2 and "缺少 --requirement" in p.stderr
    p_dry = run(root, "plan", "--unit", "T-GUARD", "--dry-run")
    assert p_dry.returncode == 2
    req1 = make_split_root(tmp_path / "n1", item_ids=("R-01",))
    write_split(req1, [("G1", "R-01", "—", "A")])
    run(tmp_path / "n1", "plan", "--unit", "T-N1", "--requirement", "product/requirements/demo-req")
    p_n1 = run(tmp_path / "n1", "plan", "--unit", "T-N1")
    assert p_n1.returncode == 2 and "缺少 --requirement" in p_n1.stderr


def test_plan_split_archived_skip_and_mismatch(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A"), ("G2", "R-02", "—", "B")])
    run(root, "plan", "--unit", "T-ARC", "--requirement", "product/requirements/demo-req")
    src = root / ".atlas" / "tasks" / "T-ARC-01"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-ARC-01"
    dest.parent.mkdir(parents=True)
    meta = json.loads((src / "task.json").read_text(encoding="utf-8"))
    meta["status"] = "completed"
    (src / "task.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    src.rename(dest)
    p = run(root, "plan", "--unit", "T-ARC", "--requirement",
            "product/requirements/demo-req", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    assert payload["archived_skipped"] == ["T-ARC-01"]
    assert not (root / ".atlas" / "tasks" / "T-ARC-01").exists()
    assert (root / ".atlas" / "tasks" / "T-ARC-02").is_dir()
    write_split(req, [("G2", "R-02", "—", "B"), ("G1", "R-01", "—", "A")])
    p2 = run(root, "plan", "--unit", "T-ARC", "--requirement", "product/requirements/demo-req")
    assert p2.returncode == 2 and "属组" in p2.stderr
    write_split(req, [("G1", "R-01, R-02", "—", "A"), ("G2", "R-02", "—", "B")])
    p3 = run(root, "plan", "--unit", "T-ARC", "--requirement", "product/requirements/demo-req")
    assert p3.returncode == 0, p3.stdout + p3.stderr
    assert "split_entries 与本轮不同" in p3.stderr


def test_plan_split_all_archived_zero_cards_and_n1_archived(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A"), ("G2", "R-02", "—", "B")])
    run(root, "plan", "--unit", "T-ZERO", "--requirement", "product/requirements/demo-req")
    for tid in ("T-ZERO-01", "T-ZERO-02"):
        src = root / ".atlas" / "tasks" / tid
        dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / tid
        dest.parent.mkdir(parents=True, exist_ok=True)
        meta = json.loads((src / "task.json").read_text(encoding="utf-8"))
        meta["status"] = "completed"
        (src / "task.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        src.rename(dest)
    p = run(root, "plan", "--unit", "T-ZERO", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2 and "本轮产出 0 卡" in p.stderr
    root2 = tmp_path / "n1"
    req2 = make_split_root(root2, item_ids=("R-01",))
    write_split(req2, [("G1", "R-01", "—", "A")])
    run(root2, "plan", "--unit", "T-N1A", "--requirement", "product/requirements/demo-req")
    src = root2 / ".atlas" / "tasks" / "T-N1A"
    dest = root2 / ".atlas" / "tasks" / "archive" / "2026-11" / "T-N1A"
    dest.parent.mkdir(parents=True)
    src.rename(dest)
    p2 = run(root2, "plan", "--unit", "T-N1A", "--requirement",
             "product/requirements/demo-req")
    assert p2.returncode == 2 and "归档命名空间" in p2.stderr


def test_plan_split_base_card_orphan_prune_and_protect(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    run(root, "plan", "--unit", "T-BASE", "--requirement", "product/requirements/demo-req")
    write_split(req, [("G1", "R-01", "—", "A"), ("G2", "R-02", "—", "B")])
    p = run(root, "plan", "--unit", "T-BASE", "--requirement",
            "product/requirements/demo-req", "--prune-orphans")
    assert p.returncode == 0, p.stdout + p.stderr
    assert not (root / ".atlas" / "tasks" / "T-BASE").exists()
    assert (root / ".atlas" / "tasks" / "T-BASE-01").is_dir()
    root2 = tmp_path / "prot"
    req2 = make_split_root(root2, item_ids=("R-01", "R-02"))
    run(root2, "plan", "--unit", "T-BASE2", "--requirement", "product/requirements/demo-req")
    cov = root2 / ".atlas" / "tasks" / "T-BASE2" / "coverage-matrix.md"
    cov.write_text(cov.read_text(encoding="utf-8") + "| R-01 | 覆盖 | 不涉及 | 覆盖 | 不涉及 |\n",
                   encoding="utf-8")
    write_split(req2, [("G1", "R-01", "—", "A"), ("G2", "R-02", "—", "B")])
    p2 = run(root2, "plan", "--unit", "T-BASE2", "--requirement",
             "product/requirements/demo-req", "--prune-orphans")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert (root2 / ".atlas" / "tasks" / "T-BASE2").is_dir()
    assert "保留未删" in p2.stderr and "coverage-matrix.md 人工覆盖" in p2.stderr


def test_plan_split_no_split_hint_all_modes(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-HINT", "--json")
    assert p.returncode == 2 and "缺少 --requirement" in p.stderr
    req = make_split_root(root)
    p2 = run(root, "plan", "--unit", "T-HINT2", "--requirement",
             "product/requirements/demo-req")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert "在本节点写 split.md" in p2.stderr


def test_plan_split_ac_filters_invalid_solution_and_truncated(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    (root / "product" / "facts" / "home-facts.md").write_text(
        "# PRD\n| AC-HOME-001 | a |\n| AC-HOME-01 | b |\n| AC-HOME-0012 | c |\n"
        "| AC-SOLUTION-001 | d |\n| AC-2FA-001 | e |\n", encoding="utf-8")
    req = make_split_root(root, item_ids=("R-01",))
    write_split(req, [("G1", "R-01", "—",
                       "组 AC-HOME-001 AC-HOME-01 AC-HOME-0012 AC-SOLUTION-001 AC-2FA-001")])
    p = run(root, "plan", "--unit", "T-AC", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/T-AC/task.json").read_text(encoding="utf-8"))
    assert meta["acs"] == ["AC-HOME-001"]
    assert "词形非法或不在" in p.stderr
    assert "方案层 AC" in p.stderr
    assert "AC-HOME-0012" in p.stderr


def test_plan_prune_orphans_keeps_cards_with_user_content(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A AC-HOME-001"), ("G2", "R-02", "—", "B")])
    run(root, "plan", "--unit", "T-95", "--requirement", "product/requirements/demo-req")
    work = root / ".atlas" / "tasks" / "T-95-02" / "work"
    work.mkdir()
    (work / "需求PDF-全文.md").write_text("原文\n", encoding="utf-8")
    (req / "split.md").unlink()
    p = run(root, "plan", "--unit", "T-95", "--requirement", "product/requirements/demo-req",
            "--prune-orphans")
    assert p.returncode == 0, p.stdout + p.stderr
    assert not (root / ".atlas" / "tasks" / "T-95-01").exists()
    assert (work / "需求PDF-全文.md").is_file()
    assert "T-95-02" in p.stderr and "保留未删" in p.stderr


def test_plan_preserves_partial_claims_on_rerun(tmp_path: Path) -> None:
    """M488（RFC-20270102-01 §2.4 / #192）：非 split 单卡重跑 plan 保留人工收窄的领取表——
    三条缩一条 + 四格有效证据 + 去计数行后，两表逐字节不变且不报假漏覆盖；缺矩阵按现有领取行
    重建；落点新增条目不扩写。"""
    root = make_clean_project(tmp_path)
    req_dir = make_requirement_root(root, item_ids=("R-01", "R-02", "R-03"))
    req_rel = "product/requirements/demo-req"
    task_dir = root / ".atlas" / "tasks" / "T-488"
    items = task_dir / "requirement-items.md"
    matrix = task_dir / "coverage-matrix.md"

    def _plan() -> None:
        p = run(root, "plan", "--unit", "T-488", "--requirement", req_rel)
        assert p.returncode == 0, p.stdout + p.stderr

    def _matrix_ids() -> list[str]:
        return [ln.strip("|").split("|")[0].strip()
                for ln in matrix.read_text(encoding="utf-8").splitlines()
                if ln.startswith("| R-")]

    _plan()
    assert claim_table_item_ids(items.read_text(encoding="utf-8")) == ["R-01", "R-02", "R-03"]

    # 人工收窄：三条缩一条、去计数行；矩阵同步一行四格有效证据
    items.write_text("\n".join(
        ln for ln in items.read_text(encoding="utf-8").splitlines()
        if ln.startswith("| R-01 |")
        or not (ln.startswith("| R-") or ln.startswith("领取条目数"))) + "\n",
        encoding="utf-8")
    _write_matrix(task_dir, [("R-01", "覆盖（prd.md）", "覆盖（design.md）",
                              "覆盖（src/app.ts）", "不涉及（无 E2E 面）")])
    items_before, matrix_before = items.read_bytes(), matrix.read_bytes()

    _plan()
    assert items.read_bytes() == items_before
    assert matrix.read_bytes() == matrix_before
    assert coverage_matrix_findings(task_dir) == []

    # 缺矩阵按现有领取行重建
    matrix.unlink()
    _plan()
    assert items.read_bytes() == items_before
    assert _matrix_ids() == ["R-01"]
    findings = coverage_matrix_findings(task_dir)
    assert not any("漏覆盖" in f or "幽灵行" in f for f in findings), findings

    # 落点新增条目不扩写
    with (req_dir / "items.md").open("a", encoding="utf-8") as fh:
        fh.write("| R-04 | p1 | §2 | 条目原文 R-04 |\n")
    _plan()
    assert items.read_bytes() == items_before
    assert _matrix_ids() == ["R-01"]

    items.write_bytes(b"")
    p = run(root, "plan", "--unit", "T-488", "--requirement", req_rel)
    assert p.returncode == 0 and "表结构不符" in p.stderr and items.read_bytes() == b""

    for path in (items, matrix):
        path.unlink()
        path.symlink_to(tmp_path / path.name)
    _plan()
    assert all(path.is_symlink() and not path.exists() for path in (items, matrix))


def test_plan_single_card_prefill_guards(tmp_path: Path) -> None:
    """M473（RFC-20270101-01 子案 A / #189 边界）：
    ① 计数行带「不承接需求条目」标记 ⇒ 重跑 plan 领取表整文件逐字节不变、恰一条计数行；
    ② 孤儿判据「整文件等于生成器输出」：预填的 split 子卡（矩阵已有 `UNRESOLVED` 行）可清，
       表外备注 ⇒ 保护；既有 `test_plan_prune_orphans_keeps_cards_with_user_content` 覆盖 `work/` 保护；
    ③ 三级回退只认 `is None`：meta `split_entries == []` 的显式空拆分重跑不扩写成全节点。"""
    marker = "不承接需求条目"
    root = make_clean_project(tmp_path)
    req_rel = text_req(root, "请落实 AC-HOME-001")
    tasks = root / ".atlas" / "tasks"

    def _plan(unit: str, *extra: str):
        return run(root, "plan", "--unit", unit, "--requirement", req_rel, *extra)

    # ① marker 守卫（非 split）
    assert _plan("T-P1").returncode == 0
    items = tasks / "T-P1" / "requirement-items.md"
    n = len(claim_table_item_ids(items.read_text(encoding="utf-8")))
    assert n >= 1
    narrowed = "\n".join(ln for ln in items.read_text(encoding="utf-8").splitlines()
                         if not ln.startswith("| R-"))
    narrowed = narrowed.replace(f"领取条目数：{n}", f"领取条目数：0（本卡{marker}）")
    items.write_text(narrowed, encoding="utf-8")
    assert _plan("T-P1").returncode == 0
    assert items.read_text(encoding="utf-8") == narrowed
    assert len(re.findall(r"^领取条目数[：:]", narrowed, re.M)) == 1  # 计数行按行首计，说明行是 `> `

    # ② 孤儿判据正反面（孤儿 = 拆卡后删 split.md 重跑同 unit 的子卡；反向从单卡拆成多卡时，原单卡也可成为孤儿）
    root2 = make_clean_project(tmp_path / "orphan")
    req2 = make_split_root(root2, item_ids=("R-01", "R-02"))
    write_split(req2, [("G1", "R-01", "—", "A AC-HOME-001"), ("G2", "R-02", "—", "B")])
    p = run(root2, "plan", "--unit", "T-Q", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    t2 = root2 / ".atlas" / "tasks"
    assert (t2 / "T-Q-01").exists() and (t2 / "T-Q-02").exists()  # 纯预填子卡
    it2 = t2 / "T-Q-02" / "requirement-items.md"  # 表外备注 ⇒ 保护
    it2.write_text(it2.read_text(encoding="utf-8") + "人工备注：保留\n", encoding="utf-8")
    (req2 / "split.md").unlink()
    p = run(root2, "plan", "--unit", "T-Q", "--requirement", "product/requirements/demo-req",
            "--prune-orphans")
    assert p.returncode == 0, p.stdout + p.stderr
    assert not (t2 / "T-Q-01").exists(), "纯预填子卡应可清"
    assert (t2 / "T-Q-02").exists() and "T-Q-02" in p.stderr  # 表外备注 ⇒ 保护

    # ③ 显式空拆分不扩写
    assert _plan("T-P6").returncode == 0
    tjson = tasks / "T-P6" / "task.json"
    meta = json.loads(tjson.read_text(encoding="utf-8"))
    meta["split_group"], meta["split_entries"] = "G0", []
    tjson.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    items6 = tasks / "T-P6" / "requirement-items.md"
    items6.write_text("\n".join(
        ln for ln in items6.read_text(encoding="utf-8").splitlines()
        if not ln.startswith("| R-")).replace(f"领取条目数：{n}", "领取条目数：0") + "\n",
        encoding="utf-8")
    before6 = items6.read_bytes()
    assert _plan("T-P6").returncode == 0
    assert items6.read_bytes() == before6, "显式空拆分被扩写成全节点"

    # 输入缺失不是零领取声明，不可重写已填的引用或把它判成可清骨架。
    (root / req_rel / "items.md").unlink()
    p = _plan("T-P7")
    assert "items.md" in p.stderr and "空骨架" in p.stderr, p.stderr
    assert "| R-" not in (tasks / "T-P7/requirement-items.md").read_text(encoding="utf-8")



def test_requirement_template_embeds_change_package_skeleton(tmp_path: Path) -> None:
    """M474（RFC-20270101-01 子案 B1 / #186）：初始需求确认稿模板内置收口必需骨架——
    三行变更包元数据（`affected_domains` 空 = 已声明空、`affects_global_fact` 否、`fact_snapshot` 无）
    + 文末唯一「按域变更 delta」节体整行「无」；零域声明判据直接通过；说明注释逐条单行且不被
    delta 解析正则命中；body / extra_fields 自带键或节时不重复追加；其他类型模板逐字不变。"""
    from _support.fact_writeback import DELTA_HEADING_RE, no_fact_delta_declared
    from _support.workflow_plan import read_requirement_fields, render_requirement_doc

    root = make_clean_project(tmp_path)
    p = run(root, "requirement", "--slug", "sk", "--text", "正文一条。", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    req_dir = root / json.loads(p.stdout)["requirement_root"]
    doc = (req_dir / "requirement.md").read_text(encoding="utf-8")
    fields = read_requirement_fields(req_dir)
    assert fields.get("affected_domains") == "", fields
    assert fields.get("affects_global_fact") == "否", fields
    assert fields.get("fact_snapshot") == "无", fields
    assert len(DELTA_HEADING_RE.findall(doc)) == 1, doc
    assert no_fact_delta_declared(doc, [], False), doc
    comments = [ln for ln in doc.splitlines() if ln.startswith("<!--")]
    assert comments and all(ln.endswith("-->") for ln in comments), comments
    assert not any(DELTA_HEADING_RE.match(ln) for ln in comments), comments
    # 候选态：状态门拒绝 plan，且不产生变更包 WARN（findings 对候选态零输出）
    p = run(root, "plan", "--unit", "T-SK", "--requirement", "product/requirements/sk")
    assert p.returncode == 2 and "未确认" in p.stderr, p.stdout + p.stderr
    assert "变更包元数据缺" not in p.stderr, p.stderr

    # body 自带键 ⇒ 不追加缺省同名键；其余缺省键仍追加
    rendered = render_requirement_doc(kind="初始需求", status="候选", title="t",
                                      body="**affected_domains**：auth\n\n正文。")
    assert len(re.findall(r"^\*\*affected_domains\*\*[：:]", rendered, re.M)) == 1, rendered
    assert rendered.count("**affected_domains**：auth") == 1, rendered
    assert re.search(r"^\*\*fact_snapshot\*\*：无$", rendered, re.M), rendered
    # extra_fields 同键覆盖缺省行
    rendered = render_requirement_doc(kind="初始需求", status="候选", title="t", body="正文。",
                                      extra_fields={"fact_snapshot": "如下"})
    assert rendered.count("**fact_snapshot**：") == 1 and "**fact_snapshot**：如下" in rendered, rendered
    # body 自带 delta 节 ⇒ 恰一节
    rendered = render_requirement_doc(kind="初始需求", status="候选", title="t",
                                      body="正文。\n\n## 按域变更 delta\n\n无\n")
    assert len(DELTA_HEADING_RE.findall(rendered)) == 1, rendered
    # 围栏内键行只是示例，不能吃掉模板必需字段。
    fenced = render_requirement_doc(kind="初始需求", status="候选", title="t",
                                    body="```md\n**affected_domains**：demo\n```\n")
    assert "**affected_domains**：\n" in fenced
    # 其他类型不动
    other = render_requirement_doc(kind="需求变更", status="候选", title="t", body="正文。")
    assert "**affected_domains**" not in other and "按域变更 delta" not in other, other


def test_plan_prechecks_writeback_before_creating_cards(tmp_path: Path) -> None:
    """M475（RFC-20270101-01 子案 B2 / #186）：plan 对已确认的初始需求落点调用写回门本体的只读预演——
    缺「按域变更 delta」节 ⇒ rc 2、不建卡、不入 attempts、finding 原样透出（finish 必败提前到 plan）；
    模板自带骨架的落点照常通过；缺陷类型不触发预检；plan 持锁下不报锁冲突。"""
    root = make_clean_project(tmp_path)
    req_rel = text_req(root, "请落实 AC-HOME-001")
    doc_path = root / req_rel / "requirement.md"
    intact = doc_path.read_text(encoding="utf-8")
    # 模板骨架稿：预检通过，正常建卡
    p = run(root, "plan", "--unit", "T-W1", "--requirement", req_rel)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "写锁冲突" not in p.stderr, p.stderr
    assert (root / ".atlas" / "tasks" / "T-W1" / "task.json").is_file()
    # 删去 delta 节 ⇒ 预检拦截（夹具落点无尾换行）
    broken = re.sub(r"\n## 按域变更 delta\n\n无$", "", intact)
    assert "按域变更 delta" not in broken
    doc_path.write_text(broken, encoding="utf-8")
    p = run(root, "plan", "--unit", "T-W2", "--requirement", req_rel)
    assert p.returncode == 2, p.stdout + p.stderr
    assert "缺「按域变更 delta」节" in p.stderr and "delta_parse_failed" in p.stderr, p.stderr
    assert not (root / ".atlas" / "tasks" / "T-W2").exists()
    assert not (root / ".atlas" / "tasks" / "T-W2" / "attempts.jsonl").exists()
    # 修复后恢复通过
    doc_path.write_text(intact, encoding="utf-8")
    assert run(root, "plan", "--unit", "T-W2", "--requirement", req_rel).returncode == 0
    # 缺陷类型不触发预检（无 delta 节也放行）
    make_requirement_root(root, slug="bug-req", kind="缺陷", status="已确认",
                          related="product/requirements/sk")
    assert run(root, "plan", "--unit", "T-W3", "--requirement",
               "product/requirements/bug-req").returncode == 0
    # 键缺（还没开始填变更包）只 WARN 不拦（维护者 2027-01-01 拍板收窄）
    doc_path.write_text(re.sub(r"^\*\*(affected_domains|affects_global_fact|fact_snapshot)\*\*：.*\n",
                               "", intact, flags=re.M), encoding="utf-8")
    p = run(root, "plan", "--unit", "T-W4", "--requirement", req_rel)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "变更包元数据缺" in p.stderr and "预检" not in p.stderr, p.stderr


def test_plan_bare_slug_resolves_visibly(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    p = run(root, "plan", "--unit", "T-96", "--requirement", "demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "逻辑 slug 解析" in p.stderr and "product/requirements/demo-req" in p.stderr
    meta = json.loads((root / ".atlas" / "tasks" / "T-96" / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["requirement_root"] == "product/requirements/demo-req"

    # 唯一归档实体回落（D211）
    root2 = make_clean_project(tmp_path / "arch")
    req = make_requirement_root(root2)
    archive = root2 / "product" / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    req.rename(archive / req.name)
    p2 = run(root2, "plan", "--unit", "T-96", "--requirement", "demo-req")
    assert p2.returncode == 0, p2.stdout + p2.stderr


def test_plan_bare_slug_ambiguous_fails(tmp_path: Path) -> None:
    import shutil

    root = make_clean_project(tmp_path)
    req = make_requirement_root(root)
    archive = root / "product" / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    shutil.copytree(req, archive / req.name)
    p = run(root, "plan", "--unit", "T-97", "--requirement", "demo-req")
    assert p.returncode == 2
    assert "有歧义" in p.stderr and "archive/2026-11/demo-req" in p.stderr


def test_plan_root_title_from_heading(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root)
    (req / REQUIREMENT_DOC_FILE).write_text(
        "**状态**：已确认\n**类型**：初始需求\n# 真实标题\n## 目标行为\n无\n",
        encoding="utf-8")
    run(root, "plan", "--unit", "T-98", "--requirement", "product/requirements/demo-req")
    meta = json.loads((root / ".atlas" / "tasks" / "T-98" / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["title"] == "真实标题"


def test_fact_snapshot_and_preview_accept_bare_slug(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    p_prev = run(root, "preview", "--requirement", "demo-req")
    assert "无法解析" not in (p_prev.stdout + p_prev.stderr)
    p_snap = run(root, "fact-snapshot", "--requirement", "demo-req", "--check")
    assert "无法解析" not in (p_snap.stdout + p_snap.stderr)


def test_run_forwards_requirement_and_reports_rerun_flags(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A AC-HOME-001"), ("G2", "R-02", "—", "B")])
    p = run(root, "run", "--unit", "T-99", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 2, p.stdout + p.stderr
    assert "暂存区为空" in p.stdout
    assert '--requirement "product/requirements/demo-req"' in p.stdout
    assert (root / ".atlas" / "tasks" / "T-99-01").is_dir()


def test_plan_requirement_root_split_keeps_pointer_and_group_line(tmp_path: Path) -> None:
    """落点 + split.md：卡正文仍是指针（不复制需求正文），并标注拆分声明组。"""
    root = make_clean_project(tmp_path)
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "第一件事"), ("G2", "R-02", "—", "第二件事")])
    p = run(root, "plan", "--unit", "T-101", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    prd = (root / ".atlas" / "tasks" / "T-101-01" / "prd.md").read_text(encoding="utf-8")
    assert "唯一住址" in prd and "拆分声明组：G1（第一件事）" in prd
    assert "事项甲" not in prd
    meta = json.loads((root / ".atlas" / "tasks" / "T-101-01" / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["requirement_root"] == "product/requirements/demo-req"


def test_plan_end_to_end_delta_heading_survives_writeback(tmp_path: Path) -> None:
    """#87 后半：`### 域：<slug>` 不再是拆卡触发行，同时仍被回写解析器识别。"""
    from _support.fact_writeback import parse_domain_deltas

    root = make_clean_project(tmp_path)
    make_requirement_root(root, body=[
        "## 5. 按域变更 delta", "### 域：demo", "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| add | FN | FN-DEMO-001 | | FN-DEMO-001 \\| 演示功能 |"], metadata={
            "primary_domain": "demo", "affected_domains": "demo",
            "fact_snapshot": "demo → 事实路径"})
    p = run(root, "plan", "--unit", "T-100", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert (root / ".atlas" / "tasks" / "T-100").is_dir()
    text = (root / "product" / "requirements" / "demo-req"
            / REQUIREMENT_DOC_FILE).read_text(encoding="utf-8")
    deltas = parse_domain_deltas(text, ["demo"], False)
    assert set(deltas) == {"demo"}


def test_plan_requirement_root_skeleton_idempotent(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    run(root, "plan", "--unit", "T-12", "--requirement", "product/requirements/demo-req")
    task_dir = root / ".atlas" / "tasks" / "T-12"
    _write_claims(task_dir, ["R-01"])
    run(root, "plan", "--unit", "T-12", "--requirement", "product/requirements/demo-req")
    text = (task_dir / "requirement-items.md").read_text(encoding="utf-8")
    assert "| R-01 | product/requirements/demo-req#R-01 |" in text  # 重跑不覆盖已填


def test_claim_mode_per_card_findings(tmp_path: Path) -> None:
    # a) 来源列非法（正文复制进卡 = 单源击穿）
    _write_claims(tmp_path, ["R-01"], source_cell="条目原文 R-01 被复制进卡")
    findings = coverage_matrix_findings(tmp_path)
    assert any("「来源」列非法" in f for f in findings)
    # b) 引用 ID 与本行 ID 不一致
    _write_claims(tmp_path, ["R-01"], source_cell="product/requirements/demo-req#R-02")
    findings = coverage_matrix_findings(tmp_path)
    assert any("引用 ID 不一致" in f for f in findings)
    # c) 零领取且未声明豁免
    _write_claims(tmp_path, [])
    findings = coverage_matrix_findings(tmp_path)
    assert any("零领取行" in f for f in findings)
    # d) 零领取但显式豁免 ⇒ 只剩矩阵缺席
    _write_claims(tmp_path, [], none_marker=True)
    findings = coverage_matrix_findings(tmp_path)
    assert len(findings) == 1 and "coverage-matrix.md 不存在" in findings[0]
    # e) 干净：合法引用 + 矩阵覆盖
    _write_claims(tmp_path, ["R-01"])
    _write_matrix(tmp_path, [("R-01", "覆盖（prd.md）", "覆盖（design.md）",
                              "覆盖（impl.ts）", "覆盖（e2e.md）")])
    assert coverage_matrix_findings(tmp_path) == []


def _make_claim_card(root: Path, unit: str, req_root_rel: str,
                     claim_ids: list[str], *, status: str = "in_progress") -> None:
    """跨卡对账夹具：手工落一张带 requirement_root 的卡（不经 plan 全流程）。"""
    t_dir = root / ".atlas" / "tasks" / unit
    t_dir.mkdir(parents=True, exist_ok=True)
    meta = {"id": unit, "title": unit, "status": status, "depends_on": [],
            "affected_domains": [], "acs": [],
            "created_at": "2026-11-22", "requirement_root": req_root_rel}
    (t_dir / "task.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    if claim_ids:
        _write_claims(t_dir, claim_ids, root_rel=req_root_rel)


def test_requirement_root_coverage_scenarios(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root)  # items: R-01, R-02
    rel = "product/requirements/demo-req"
    _make_claim_card(root, "T-A", rel, ["R-01"])
    findings = requirement_root_findings(root)
    assert any("漏领条目" in f and "R-02" in f for f in findings)

    root = make_clean_project(tmp_path / "ghost")
    make_requirement_root(root)
    _make_claim_card(root, "T-A", rel, ["R-01", "R-09"])
    findings = requirement_root_findings(root)
    assert any("幽灵引用" in f and "R-09" in f for f in findings)

    root = make_clean_project(tmp_path / "noclaim")
    make_requirement_root(root)
    _make_claim_card(root, "T-A", rel, [])
    findings = requirement_root_findings(root)
    assert any("无任何卡领取" in f for f in findings)

    root = make_clean_project(tmp_path / "unconfirmed")
    make_requirement_root(root, status="候选")
    _make_claim_card(root, "T-A", rel, ["R-01"])
    findings = requirement_root_findings(root)
    assert any("状态 = 候选" in f and "确认门" in f for f in findings)

    root = make_clean_project(tmp_path / "stuckclosed")
    make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-A", rel, ["R-01", "R-02"], status="completed")
    source = root / ".atlas" / "tasks" / "T-A"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    findings = requirement_root_findings(root)
    assert any("已全部归档且 completed" in f and "已收口" in f for f in findings)

    root = make_clean_project(tmp_path / "noitems")
    make_requirement_root(root)
    (root / "product" / "requirements" / "demo-req" / "items.md").unlink()
    _make_claim_card(root, "T-A", rel, ["R-01"])
    findings = requirement_root_findings(root)
    assert any("缺 items.md" in f for f in findings)

    root = make_clean_project(tmp_path / "clean")
    make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-A", rel, ["R-01", "R-02"])
    assert requirement_root_findings(root) == []


def test_requirement_root_escape_and_empty_root(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    _make_claim_card(root, "T-A", "../outside/req", ["R-01"])
    findings = requirement_root_findings(root)
    assert any("路径越界" in f for f in findings)
    assert requirement_root_findings(tmp_path / "no-tasks-dir") == []


def test_read_requirement_status(tmp_path: Path) -> None:
    req_dir = make_requirement_root(tmp_path, status="已确认")
    assert read_requirement_status(req_dir) == "已确认"
    make_requirement_root(tmp_path / "s2", status=None)
    assert read_requirement_status(tmp_path / "s2" / "demo-req") is None
    assert read_requirement_status(tmp_path / "nope") is None


def test_finish_requirement_root_writeback_reminder(tmp_path: Path) -> None:
    """M485：旧稿能建卡，缺写回字段时末卡不得归档；补齐后仍可在原卡收口。"""
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root)
    req = make_requirement_root(root, metadata={})
    p = run(root, "plan", "--unit", "T-13", "--requirement", "product/requirements/demo-req")
    assert p.returncode == 0 and "affected_domains" in p.stderr
    assert run(root, "dispatch", "--unit", "T-13").returncode == 0
    _write_pass_review(root, "T-13")
    card = root / ".atlas/tasks/T-13/task.json"
    before = card.read_bytes()
    for extra in [(), ("--json", "--force")]:
        p = run(root, "finish", "--unit", "T-13", *extra)
        assert p.returncode == 1, p.stdout + p.stderr
        assert all(s in p.stderr for s in ("未归档", "change_package_incomplete", "affected_domains",
                                           "fact_snapshot", "按域变更 delta", "无")), p.stderr
        if extra:
            assert json.loads(p.stdout)["paused_reason"] == "fact_writeback_conflict"
        assert card.read_bytes() == before and not (req / "apply-attempts.jsonl").exists()
    make_requirement_root(root)
    subprocess.run(["git", "add", "--", str(req / REQUIREMENT_DOC_FILE)], cwd=root, check=True)
    p = run(root, "finish", "--unit", "T-13", "--json")
    assert p.returncode == 0 and json.loads(p.stdout)["delivery"]["requirement"] == "closed", p.stderr


def test_plan_warns_on_invalid_requirement_type(tmp_path: Path) -> None:
    """M209：摘除类型/关联检查调用后，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, kind="未知类型")
    p = run(root, "plan", "--unit", "T-14", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "类型" in p.stderr and "非法" in p.stderr


@pytest.mark.parametrize("kind", ["需求变更", "缺陷"])
def test_plan_warns_when_change_or_bug_has_no_related_requirement(
        tmp_path: Path, kind: str) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root, kind=kind)
    p = run(root, "plan", "--unit", "T-15", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" in p.stderr and "必填" in p.stderr


def test_plan_warns_on_missing_related_target_and_item(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path / "missing")
    make_clean_project(root)
    make_requirement_root(root, slug="change", kind="需求变更", related="absent#R-01")
    p = run(root, "plan", "--unit", "T-16", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" in p.stderr and "absent" in p.stderr

    root2 = make_clean_project(tmp_path / "item")
    make_requirement_root(root2)
    make_requirement_root(root2, slug="change", kind="需求变更",
                          related="demo-req#R-99")
    p2 = run(root2, "plan", "--unit", "T-16", "--requirement",
             "product/requirements/change")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert "R-99" in p2.stderr


def test_plan_resolves_archived_related_requirement(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    base = make_requirement_root(root)
    archive = root / "product" / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    base.rename(archive / base.name)
    make_requirement_root(root, slug="change", kind="需求变更",
                          related="demo-req#R-01")
    p = run(root, "plan", "--unit", "T-17", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" not in p.stderr


def test_plan_warns_on_related_requirement_cycle(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="a", kind="需求变更", related="b#R-01")
    make_requirement_root(root, slug="b", kind="需求变更", related="a#R-01")
    p = run(root, "plan", "--unit", "T-18", "--requirement",
            "product/requirements/a")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" in p.stderr and "循环" in p.stderr


def test_plan_warns_on_self_relation_and_ambiguous_archive(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path / "self")
    make_requirement_root(root, slug="a", kind="需求变更", related="a#R-01")
    p = run(root, "plan", "--unit", "T-18A", "--requirement",
            "product/requirements/a")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "自引" in p.stderr

    root2 = make_clean_project(tmp_path / "ambiguous")
    for month in ("2026-10", "2026-11"):
        target = root2 / "product" / "requirements" / "archive" / month / "base"
        target.mkdir(parents=True)
        (target / "requirement.md").write_text("**状态**：已收口\n", encoding="utf-8")
        (target / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
            encoding="utf-8")
    make_requirement_root(root2, slug="change", kind="需求变更", related="base#R-01")
    p2 = run(root2, "plan", "--unit", "T-18B", "--requirement",
             "product/requirements/change")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert "唯一落点" in p2.stderr


def test_requirement_root_rejects_cross_root_claim(tmp_path: Path) -> None:
    """M207：摘除领取来源路径校验后，跨落点冒领必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="a")
    make_requirement_root(root, slug="b")
    _make_claim_card(root, "T-A", "product/requirements/a", ["R-01"])
    claims = root / ".atlas" / "tasks" / "T-A" / "requirement-items.md"
    claims.write_text(
        "# 领取表\n\n| ID | 来源 |\n|---|---|\n"
        "| R-01 | product/requirements/b#R-01 |\n", encoding="utf-8")
    findings = requirement_root_findings(root)
    assert any("来源路径" in f and "冒领" in f for f in findings)


def test_same_lineage_cross_node_claim_is_rejected(tmp_path: Path) -> None:
    """S5：同谱系不同节点也算冒领（base 卡不得领取变更节点条目）。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="r-a")
    make_requirement_root(
        root, slug="r-a/changes/CHG-20261202-01", kind="需求变更",
        related="r-a#R-01", item_ids=("R-09",))
    task_dir = root / ".atlas" / "tasks" / "T-S5"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-S5", "title": "T-S5", "status": "todo", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-12-03",
        "requirement_root": "product/requirements/r-a"}), encoding="utf-8")
    claims = task_dir / "requirement-items.md"
    claims.write_text(
        "# 领取表\n\n| ID | 来源 |\n|---|---|\n"
        "| R-01 | product/requirements/r-a/changes/CHG-20261202-01#R-09 |\n",
        encoding="utf-8")
    findings = requirement_root_findings(root)
    assert any("同一节点" in f and "跨节点" in f for f in findings), findings
    # 正控：卡落点改到变更节点，同一来源不再报跨节点。
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-S5", "title": "T-S5", "status": "todo", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-12-03",
        "requirement_root": "product/requirements/r-a/changes/CHG-20261202-01"}),
        encoding="utf-8")
    findings = requirement_root_findings(root)
    assert not any("同一节点" in f for f in findings), findings


def test_requirement_root_resolves_archived_task_target(tmp_path: Path) -> None:
    """M208：摘除归档 slug 回落解析后，本用例必须红。"""
    root = make_clean_project(tmp_path)
    req_dir = make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01", "R-02"])
    archive = root / "product" / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    req_dir.rename(archive / req_dir.name)
    findings = requirement_root_findings(root)
    assert findings == []


def test_requirement_root_resolves_custom_assets_root_archive(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    req_dir = make_requirement_root(root, status="已拆")
    docs = root / "docs"
    docs.mkdir()
    (root / "product" / "requirements").rename(docs / "requirements")
    moved = docs / "requirements" / "demo-req"
    archive = docs / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    moved.rename(archive / moved.name)
    (root / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    _make_claim_card(root, "T-A", "docs/requirements/demo-req", ["R-01", "R-02"])
    findings = requirement_root_findings(root)
    assert findings == []


def test_replan_without_requirement_preserves_pointer(tmp_path: Path) -> None:
    """RFC-20261222-01：无参重跑退役（恒 exit 2），既有指针不被破坏。
    **M211 语义反转**：旧钉「无参重跑保指针」随无参入口退役；新钉断言缺 --requirement exit2。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    run(root, "plan", "--unit", "T-19", "--requirement",
        "product/requirements/demo-req")
    p = run(root, "plan", "--unit", "T-19")
    assert p.returncode == 2 and "缺少 --requirement" in p.stderr
    prd = (root / ".atlas" / "tasks" / "T-19" / "prd.md").read_text(encoding="utf-8")
    assert "需求正文唯一住址" in prd
    assert "product/requirements/demo-req" in prd


@pytest.mark.parametrize(
    ("kind", "expected_writeback"),
    [("初始需求", "required"), ("需求变更", "required")],
)
def test_requirement_closeout_returns_type_aware_result(
        tmp_path: Path, kind: str, expected_writeback: str) -> None:
    """M210：摘除 finish 类型收口待办后，本用例必须红。"""
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    related = "demo-req#R-01" if kind != "初始需求" else None
    if related:
        make_requirement_root(root)
    make_requirement_root(root, slug="typed", kind=kind, related=related)
    _make_claim_card(root, "T-20", "product/requirements/typed", ["R-01"],
                     status="completed")
    source = root / ".atlas" / "tasks" / "T-20"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-20"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    closeout = requirement_closeout(root, "product/requirements/typed")
    assert closeout["type"] == kind
    assert closeout["product_fact_writeback"] == expected_writeback
    assert closeout["requirement_status_target"] == "已收口"


def test_requirement_closeout_defect_is_conditional(tmp_path: Path) -> None:
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    make_requirement_root(root, slug="typed", kind="缺陷", related="demo-req#R-01")
    _make_claim_card(root, "T-20", "product/requirements/typed", ["R-01"],
                     status="completed")
    source = root / ".atlas" / "tasks" / "T-20"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-20"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    closeout = requirement_closeout(root, "product/requirements/typed")
    assert closeout["type"] == "缺陷"
    assert closeout["product_fact_writeback"] == "conditional"
    assert closeout["requirement_status_target"] == "已收口"


@pytest.mark.parametrize(
    ("other_status", "other_archived"),
    [("todo", False), ("completed", False), ("todo", True)],
)
def test_finish_waits_for_all_requirement_cards(
        tmp_path: Path, other_status: str, other_archived: bool) -> None:
    """M212：把归档条件退回 completed 或 archived 任一成立，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01"])
    _make_claim_card(root, "T-B", "product/requirements/demo-req", ["R-02"],
                     status=other_status)
    if other_archived:
        source = root / ".atlas" / "tasks" / "T-B"
        dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-B"
        dest.parent.mkdir(parents=True)
        source.rename(dest)
    run(root, "dispatch", "--unit", "T-A")
    r_dir = root / "product" / "reviews" / "2026-11-22-impl-review-T-A"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(json.dumps({
        "schema_version": 3, "ok": True, "status": "PASS", "checks": [], "other": []
    }), encoding="utf-8")
    p = run(root, "finish", "--unit", "T-A", "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    closeout = json.loads(p.stdout)["requirement_closeout"]
    assert closeout["all_cards_closed"] is False
    assert closeout["product_fact_writeback"] == "pending"
    assert closeout["requirement_status_target"] is None


@pytest.mark.parametrize(
    ("status", "archived", "expect_closed"),
    [("completed", False, False), ("todo", True, False), ("completed", True, True)],
)
def test_requirement_root_closeout_requires_archived_completed_card(
        tmp_path: Path, status: str, archived: bool, expect_closed: bool) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01", "R-02"],
                     status=status)
    if archived:
        source = root / ".atlas" / "tasks" / "T-A"
        dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
        dest.parent.mkdir(parents=True)
        source.rename(dest)
    findings = requirement_root_findings(root)
    assert any("已全部归档且 completed" in f for f in findings) is expect_closed


def test_finish_invalid_type_does_not_issue_closeout(tmp_path: Path) -> None:
    """M216：非法类型不再阻断收口待办时，本用例必须红。"""
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    make_requirement_root(root, kind="未知类型")
    closeout = requirement_closeout(root, "product/requirements/demo-req")
    assert closeout["type"] == "未知"
    assert closeout["product_fact_writeback"] == "pending"
    assert closeout["requirement_status_target"] is None


def test_finish_ambiguous_archive_does_not_issue_closeout(tmp_path: Path) -> None:
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    for month in ("2026-10", "2026-11"):
        target = root / "product" / "requirements" / "archive" / month / "base"
        target.mkdir(parents=True)
        (target / "requirement.md").write_text("**状态**：已收口\n", encoding="utf-8")
        (target / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
            encoding="utf-8")
    closeout = requirement_closeout(root, "product/requirements/base")
    assert closeout["type"] == "未知"
    assert closeout["product_fact_writeback"] == "pending"
    assert closeout["requirement_status_target"] is None


def test_requirement_root_rejects_non_requirements_directory(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    rogue = root / "product" / "facts"
    (rogue / "requirement.md").write_text("**状态**：已拆\n", encoding="utf-8")
    (rogue / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
        encoding="utf-8")
    _make_claim_card(root, "T-A", "product/facts", ["R-01"])
    findings = requirement_root_findings(root)
    assert any("需求落点" in f and "非法" in f for f in findings)


def test_requirement_relation_rejects_symlink_escape(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    (outside / "work").mkdir(parents=True)
    (outside / "requirement.md").write_text("**状态**：已确认\n", encoding="utf-8")
    (outside / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
        encoding="utf-8")
    link = root / "product" / "requirements" / "base"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside, target_is_directory=True)
    make_requirement_root(root, slug="change", kind="需求变更", related="base#R-01")
    p = run(root, "plan", "--unit", "T-21", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" in p.stderr and ("根内" in p.stderr or "非法" in p.stderr)


def test_requirement_relation_ignores_fenced_item(tmp_path: Path) -> None:
    """M214：嵌套围栏关闭条件放宽后，本用例必须红。"""
    root = make_clean_project(tmp_path)
    base = make_requirement_root(root, item_ids=())
    (base / "items.md").write_text(
        "# items\n\n````md\n```md\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-01 | p1 | §1 | fake |\n```\n````\n", encoding="utf-8")
    make_requirement_root(root, slug="change", kind="需求变更",
                          related="demo-req#R-01")
    p = run(root, "plan", "--unit", "T-22", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "R-01" in p.stderr and "不存在" in p.stderr


def test_requirement_relation_rejects_candidate_baseline(tmp_path: Path) -> None:
    """M215：候选基线不再被拒绝时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="候选")
    make_requirement_root(root, slug="change", kind="需求变更",
                          related="demo-req#R-01")
    p = run(root, "plan", "--unit", "T-23", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "候选" in p.stderr and "基线" in p.stderr


def test_requirement_relation_rejects_slug_reuse_and_bad_archive_month(
        tmp_path: Path) -> None:
    """M213：活跃/归档同名 slug 不再视为复用时，本用例必须红。"""
    root = make_clean_project(tmp_path / "reuse")
    archived = root / "product" / "requirements" / "archive" / "2026-10" / "base"
    archived.mkdir(parents=True)
    (archived / "requirement.md").write_text("**状态**：已收口\n", encoding="utf-8")
    (archived / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | old |\n",
        encoding="utf-8")
    make_requirement_root(root, slug="base")
    make_requirement_root(root, slug="change", kind="需求变更", related="base#R-01")
    p = run(root, "plan", "--unit", "T-24", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "复用" in p.stderr or "唯一落点" in p.stderr

    root2 = make_clean_project(tmp_path / "month")
    bad = root2 / "product" / "requirements" / "archive" / "not-a-month" / "base"
    bad.mkdir(parents=True)
    (bad / "requirement.md").write_text("**状态**：已收口\n", encoding="utf-8")
    (bad / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | old |\n",
        encoding="utf-8")
    make_requirement_root(root2, slug="change", kind="需求变更", related="base#R-01")
    p2 = run(root2, "plan", "--unit", "T-24", "--requirement",
             "product/requirements/change")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert "唯一落点" in p2.stderr

    root3 = make_clean_project(tmp_path / "invalid-collision")
    (root3 / "product" / "requirements" / "archive" / "not-a-month" / "base").mkdir(
        parents=True)
    make_requirement_root(root3, slug="base")
    make_requirement_root(root3, slug="change", kind="需求变更", related="base#R-01")
    p3 = run(root3, "plan", "--unit", "T-24C", "--requirement",
             "product/requirements/change")
    assert p3.returncode == 0, p3.stdout + p3.stderr
    assert "唯一落点" in p3.stderr


def test_requirement_relation_rejects_incomplete_archive_collision(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    (root / "product" / "requirements" / "archive" / "2026-10" / "base").mkdir(parents=True)
    make_requirement_root(root, slug="base")
    make_requirement_root(root, slug="change", kind="需求变更", related="base#R-01")
    p = run(root, "plan", "--unit", "T-27", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "唯一落点" in p.stderr


def test_requirement_root_rejects_stale_default_root_when_assets_root_changed(
        tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    (root / "docs").mkdir()
    (root / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01", "R-02"])
    findings = requirement_root_findings(root)
    assert any("需求落点" in f and "非法" in f for f in findings)


def test_requirement_root_normalizes_logical_paths(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01"])
    _make_claim_card(root, "T-B", "product/requirements/./demo-req", ["R-02"])
    assert requirement_root_findings(root) == []


def test_requirement_metadata_ignores_fenced_example(tmp_path: Path) -> None:
    from _support.workflow_plan import requirement_type

    root = make_clean_project(tmp_path)
    req = make_requirement_root(root)
    (req / "requirement.md").write_text(
        "# demo\n\n````md\n**类型**：未知\n**状态**：候选\n```\n````\n\n"
        "**状态**：已确认\n", encoding="utf-8")
    assert requirement_type(req) == "初始需求"
    assert read_requirement_status(req) == "已确认"


def test_requirement_relation_rejects_symlinked_authority_files(tmp_path: Path) -> None:
    """M221：权威文件 symlink 边界摘除后，本用例必须红。"""
    root = make_clean_project(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-files"
    outside.mkdir()
    (outside / "requirement.md").write_text("**状态**：已确认\n", encoding="utf-8")
    (outside / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
        encoding="utf-8")
    base = root / "product" / "requirements" / "base"
    base.mkdir(parents=True)
    (base / "requirement.md").symlink_to(outside / "requirement.md")
    (base / "items.md").symlink_to(outside / "items.md")
    make_requirement_root(root, slug="change", kind="需求变更", related="base#R-01")
    p = run(root, "plan", "--unit", "T-25", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" in p.stderr and "唯一落点" in p.stderr


def test_requirement_relation_rejects_symlinked_archive_month(tmp_path: Path) -> None:
    """M220：归档月份 symlink 守卫摘除后，本用例必须红。"""
    root = make_clean_project(tmp_path)
    real = root / "product" / "requirements" / "archive" / "foo" / "base"
    real.mkdir(parents=True)
    (real / "requirement.md").write_text("**状态**：已收口\n", encoding="utf-8")
    (real / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
        encoding="utf-8")
    (real.parent.parent / "2026-11").symlink_to(real.parent, target_is_directory=True)
    make_requirement_root(root, slug="change", kind="需求变更", related="base#R-01")
    p = run(root, "plan", "--unit", "T-26", "--requirement",
            "product/requirements/change")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "关联需求" in p.stderr and "唯一落点" in p.stderr


@pytest.mark.parametrize("archive_path", ["archive/not-a-month/T-B", "archive/T-B"])
def test_finish_closeout_rejects_invalid_task_archive(
        tmp_path: Path, archive_path: str) -> None:
    """M217：任务归档不再校验月份形态时，本用例必须红。"""
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    _make_claim_card(root, "T-B", "product/requirements/demo-req", ["R-01", "R-02"],
                     status="completed")
    source = root / ".atlas" / "tasks" / "T-B"
    dest = root / ".atlas" / "tasks" / archive_path
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    closeout = requirement_closeout(root, "product/requirements/demo-req")
    assert closeout["all_cards_closed"] is False
    assert closeout["requirement_status_target"] is None


def test_archived_and_logical_refs_share_one_requirement_identity(tmp_path: Path) -> None:
    """M218：归档实体不再归一为逻辑 slug 时，本用例必须红。"""
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, status="已拆")
    archive = root / "product" / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    req.rename(archive / req.name)
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01"],
                     status="completed")
    _make_claim_card(root, "T-B", "product/requirements/archive/2026-11/demo-req",
                     ["R-02"], status="todo")
    assert requirement_root_findings(root) == []
    closeout = requirement_closeout(root, "product/requirements/demo-req")
    assert closeout["all_cards_closed"] is False


def test_finish_closeout_handles_io_error(tmp_path: Path, monkeypatch) -> None:
    """M219：finish 不再捕获 OSError 时，本用例必须红。"""
    from _support import workflow_finish

    root = make_clean_project(tmp_path)
    make_requirement_root(root)

    def fail(_req_root):
        raise OSError("read failed")

    monkeypatch.setattr(workflow_finish, "requirement_type", fail)
    closeout = workflow_finish.requirement_closeout(root, "product/requirements/demo-req")
    assert closeout["type"] == "未知"
    assert closeout["product_fact_writeback"] == "pending"
    assert closeout["requirement_status_target"] is None
    assert closeout["findings"]


def test_requirement_closeout_reports_relation_findings(tmp_path: Path) -> None:
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    make_requirement_root(root, kind="需求变更")
    closeout = requirement_closeout(root, "product/requirements/demo-req")
    assert any("关联需求" in finding for finding in closeout["findings"])
    assert closeout["product_fact_writeback"] == "pending"


def test_finish_closeout_handles_requirement_read_error(
        tmp_path: Path, monkeypatch) -> None:
    """M219：真实需求文件读取错误未被转成 pending 时，本用例必须红。"""
    from _support import workflow_finish

    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    original = Path.read_text

    def read_text(path, *args, **kwargs):
        if path.name == "requirement.md":
            raise PermissionError("denied")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)
    closeout = workflow_finish.requirement_closeout(root, "product/requirements/demo-req")
    assert closeout["type"] == "未知"
    assert closeout["product_fact_writeback"] == "pending"
    assert closeout["requirement_status_target"] is None
    assert closeout["findings"]


def test_archive_month_requires_directory_name_match(tmp_path: Path) -> None:
    """M222：归档目录名不等于任务 ID 仍被认作已归档时，本用例必须红。"""
    from _support.workflow_finish import archive_month

    tasks = tmp_path / ".atlas" / "tasks"
    wrong = tasks / "archive" / "2026-11" / "WRONG"
    wrong.mkdir(parents=True)
    assert archive_month(wrong, tasks, "T-A") is None


def test_load_tasks_rejects_duplicate_ids(tmp_path: Path) -> None:
    """M223：重复任务 ID 不再拒绝时，本用例必须红。"""
    from _support.workflow_plan import PlanError, load_tasks

    root = make_clean_project(tmp_path)
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01"],
                     status="completed")
    source = root / ".atlas" / "tasks" / "T-A"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01"])
    with pytest.raises(PlanError, match="重复"):
        load_tasks(root / ".atlas" / "tasks", include_archived=True)


def test_requirement_pointer_uses_generic_source_for_bug(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_requirement_root(root, kind="缺陷", related="base#R-01")
    make_requirement_root(root, slug="base")
    run(root, "plan", "--unit", "T-29", "--requirement",
        "product/requirements/demo-req")
    prd = (root / ".atlas" / "tasks" / "T-29" / "prd.md").read_text(encoding="utf-8")
    assert "来源材料（`work/` 或落点根报告）" in prd
    assert "work/需求PDF-全文.md" not in prd


def test_requirement_root_bug_closeout_does_not_require_fact_writeback(
        tmp_path: Path) -> None:
    """M224：缺陷关闭提示不再区分类型时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="bug", kind="缺陷", related="base#R-01",
                          status="已拆")
    make_requirement_root(root, slug="base")
    _make_claim_card(root, "T-A", "product/requirements/bug", ["R-01", "R-02"],
                     status="completed")
    source = root / ".atlas" / "tasks" / "T-A"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    findings = requirement_root_findings(root)
    assert any("仅当产品事实缺失或错误时回写" in f for f in findings)
    assert not any("按域沉淀回产品事实" in f for f in findings)


def test_plan_accepts_logical_slug_for_archived_requirement(tmp_path: Path) -> None:
    """M225：逻辑 slug 不再回落唯一归档实体时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root)
    archive = root / "product" / "requirements" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    req.rename(archive / req.name)
    p = run(root, "plan", "--unit", "T-30", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas" / "tasks" / "T-30" / "task.json").read_text())
    assert meta["requirement_root"] == "product/requirements/demo-req"
    assert (root / ".atlas" / "tasks" / "T-30" / "requirement-items.md").is_file()


def test_plan_rejects_rebuilding_archived_task_id(tmp_path: Path) -> None:
    """M226：已归档任务 ID 重建 guard 摘除后，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    run(root, "plan", "--unit", "T-31", "--requirement",
        "product/requirements/demo-req")
    source = root / ".atlas" / "tasks" / "T-31"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-31"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    p = run(root, "plan", "--unit", "T-31", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 2
    assert "归档命名空间" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-31").exists()


def test_requirement_root_rejects_duplicate_ids_across_archive_months(
        tmp_path: Path) -> None:
    """M227：verify 不再拒绝重复任务 ID 时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    for month in ("2026-10", "2026-11"):
        task = root / ".atlas" / "tasks" / "archive" / month / "T-A"
        task.mkdir(parents=True)
        (task / "task.json").write_text(json.dumps({
            "id": "T-A", "title": "T-A", "status": "completed", "depends_on": [],
            "affected_domains": [], "acs": [], "created_at": "2026-11-01",
            "requirement_root": "product/requirements/demo-req",
        }), encoding="utf-8")
        _write_claims(task, ["R-01", "R-02"])
    findings = requirement_root_findings(root)
    assert any("任务 ID 重复" in f for f in findings)
    assert not any("已全部归档且 completed" in f for f in findings)


def test_requirement_root_invalid_type_does_not_close(tmp_path: Path) -> None:
    """M228：verify 非法类型不再阻断收口时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, kind="未知类型", status="已拆")
    _make_claim_card(root, "T-A", "product/requirements/demo-req", ["R-01", "R-02"],
                     status="completed")
    source = root / ".atlas" / "tasks" / "T-A"
    dest = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    dest.parent.mkdir(parents=True)
    source.rename(dest)
    findings = requirement_root_findings(root)
    assert any("类型非法" in f for f in findings)
    assert not any("推进为「已收口」" in f for f in findings)


def test_normalize_requirement_ref_accepts_null(tmp_path: Path) -> None:
    from _support.workflow_plan import normalize_requirement_ref

    assert normalize_requirement_ref(tmp_path, None) == ""


def test_finish_task_load_error_does_not_report_all_done(
        tmp_path: Path, monkeypatch) -> None:
    """M229：账本失败兜底不再禁止 all_done 时，本用例必须红。"""
    from _support import workflow_finish
    from _support.workflow_plan import load_tasks

    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    run(root, "plan", "--unit", "T-32", "--requirement",
        "product/requirements/demo-req")
    run(root, "dispatch", "--unit", "T-32")
    task = load_tasks(root / ".atlas" / "tasks")[0]
    r_dir = root / "product" / "reviews" / "2026-11-22-impl-review-T-32"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(json.dumps({
        "schema_version": 3, "ok": True, "status": "PASS", "checks": [], "other": []
    }), encoding="utf-8")

    def fail(*_args, **_kwargs):
        raise OSError("ledger unreadable")

    monkeypatch.setattr(workflow_finish, "load_tasks", fail)
    result = workflow_finish.finish_task(root, task)
    assert result["all_done"] is False
    assert result["task_load_error"]
    assert result["requirement_closeout"]["product_fact_writeback"] == "pending"


def test_plan_rejects_unresolved_requirement_path(tmp_path: Path) -> None:
    """M230：路径型需求引用解析失败不再退成直填时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    for month in ("2026-10", "2026-11"):
        target = root / "product" / "requirements" / "archive" / month / "base"
        target.mkdir(parents=True)
        (target / "requirement.md").write_text("**状态**：已收口\n", encoding="utf-8")
        (target / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
            encoding="utf-8")
    p = run(root, "plan", "--unit", "T-33", "--requirement",
            "product/requirements/base")
    assert p.returncode == 2
    assert "无法解析" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-33").exists()


def test_requirement_root_duplicate_without_root_invalidates_closeout(
        tmp_path: Path) -> None:
    """M231：无落点同 ID 卡不再参与全局重复校验时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    task = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({
        "id": "T-A", "title": "T-A", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/demo-req",
    }), encoding="utf-8")
    _write_claims(task, ["R-01", "R-02"])
    _make_claim_card(root, "T-A", "product/requirements/other", ["R-01"])
    findings = requirement_root_findings(root)
    assert any("任务 ID 重复" in f for f in findings)
    assert not any("已全部归档且 completed" in f for f in findings)


def test_requirement_root_bad_ledger_invalidates_closeout(tmp_path: Path) -> None:
    """M232：损坏任务账本不再阻断收口提示时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    task = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({
        "id": "T-A", "title": "T-A", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/demo-req",
    }), encoding="utf-8")
    _write_claims(task, ["R-01", "R-02"])
    broken = root / ".atlas" / "tasks" / "broken"
    broken.mkdir()
    (broken / "task.json").write_text("{", encoding="utf-8")
    findings = requirement_root_findings(root)
    assert any("任务账本不可读" in f for f in findings)
    assert not any("已全部归档且 completed" in f for f in findings)


def test_plan_reserves_ids_in_invalid_archive_paths(tmp_path: Path) -> None:
    """M233：非法归档形态中的 ID 不再保留时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    task = root / ".atlas" / "tasks" / "archive" / "not-a-month" / "T-34"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({
        "id": "T-34", "title": "T-34", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
    }), encoding="utf-8")
    p = run(root, "plan", "--unit", "T-34", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 2
    assert "归档命名空间" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-34").exists()


def test_requirement_archive_root_symlink_is_rejected(tmp_path: Path) -> None:
    """M234：归档根 symlink 逃逸不再拒绝时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-archive"
    (outside / "2026-11" / "base").mkdir(parents=True)
    (outside / "2026-11" / "base" / "requirement.md").write_text(
        "**状态**：已收口\n", encoding="utf-8")
    (outside / "2026-11" / "base" / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | x |\n",
        encoding="utf-8")
    archive_link = root / "product" / "requirements" / "archive"
    archive_link.parent.mkdir(parents=True)
    archive_link.symlink_to(outside, target_is_directory=True)
    make_requirement_root(root, slug="base")
    make_requirement_root(root, slug="change", kind="需求变更", related="base#R-01")
    p = run(root, "plan", "--unit", "T-35", "--requirement",
            "product/requirements/change")
    assert p.returncode == 2
    assert "symlink" in p.stderr


def test_normalize_requirement_ref_handles_symlink_loop(tmp_path: Path) -> None:
    """M235：规范化路径的 OSError 不再被兜底时，本用例必须红。"""
    from _support.workflow_plan import normalize_requirement_ref

    loop = tmp_path / "loop"
    loop.symlink_to(loop)
    assert normalize_requirement_ref(tmp_path, "loop") == "loop"


def test_plan_keeps_plain_file_direct_mode(tmp_path: Path) -> None:
    """M236 反转（RFC-20261222-01）：普通文件直填退役 ⇒ exit 2 并指引先建落点。"""
    root = make_clean_project(tmp_path)
    req = root / "req.txt"
    req.write_text("实现首页标题", encoding="utf-8")
    p = run(root, "plan", "--unit", "T-36", "--requirement", "req.txt")
    assert p.returncode == 2
    assert "普通文件" in p.stderr and "直填模式已退役" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-36").exists()


def test_plan_rejects_missing_absolute_requirement_path(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-37", "--requirement",
            str(tmp_path / "missing.md"))
    assert p.returncode == 2
    assert "无法解析" in p.stderr


def test_plan_reserves_archive_directory_without_task_json(tmp_path: Path) -> None:
    """M237：无 task.json 的归档目录 ID 不再保留时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root)
    (root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-38").mkdir(parents=True)
    p = run(root, "plan", "--unit", "T-38", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 2
    assert "归档命名空间" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-38").exists()


@pytest.mark.parametrize("ref", ["loop", "loop/child"])
def test_requirement_root_symlink_loop_returns_finding(tmp_path: Path, ref: str) -> None:
    """M238：落点或其父目录成环时，不能退化为普通的落点缺失。"""
    root = make_clean_project(tmp_path)
    (root / "loop").symlink_to(root / "loop", target_is_directory=True)
    _make_claim_card(root, "T-A", ref, ["R-01"])
    _make_claim_card(root, "T-B", "product/requirements/missing", ["R-02"])
    findings = requirement_root_findings(root)
    assert any(f"需求落点 {ref} 路径不可解析" in f for f in findings)
    assert any("需求落点 product/requirements/missing 非法或不存在" in f for f in findings)


def test_requirement_root_invalid_utf8_returns_finding(tmp_path: Path) -> None:
    """M239：非法 UTF-8 账本不再转坏账本 finding 时，本用例必须红。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆")
    broken = root / ".atlas" / "tasks" / "broken"
    broken.mkdir(parents=True)
    (broken / "task.json").write_bytes(b"\xff")
    findings = requirement_root_findings(root)
    assert any("任务账本不可读" in f for f in findings)


def test_finish_closeout_rejects_cross_root_claim(tmp_path: Path) -> None:
    """M240：finish 不再拒绝跨落点冒领时，本用例必须红。"""
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="a", status="已拆")
    make_requirement_root(root, slug="b", status="已拆")
    task = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({
        "id": "T-A", "title": "T-A", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/a",
    }), encoding="utf-8")
    _write_claims(task, ["R-01", "R-02"], root_rel="product/requirements/b")
    closeout = requirement_closeout(root, "product/requirements/a")
    assert closeout["all_cards_closed"] is False
    assert closeout["requirement_status_target"] is None
    assert any("冒领" in f for f in closeout["findings"])


def test_plan_keeps_slash_text_direct_mode(tmp_path: Path) -> None:
    """M241 反转（RFC-20261222-01）：含斜杠文本同样不是需求落点 ⇒ exit 2。
    报错口径随 RFC-20261229-01 子案 F：含分隔符的引用不挂「已退役」归因，但保留建落点指引。"""
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-41", "--requirement", "实现 /api/users 接口")
    assert p.returncode == 2
    assert "无法解析" in p.stderr and "已退役" not in p.stderr
    assert "先运行 `atlas workflow requirement" in p.stderr


def test_load_tasks_rejects_non_string_id(tmp_path: Path) -> None:
    """M242：任务 ID 非字符串不再拒绝时，本用例必须红。"""
    from _support.workflow_plan import PlanError, load_tasks

    root = make_clean_project(tmp_path)
    task = root / ".atlas" / "tasks" / "bad"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({"id": ["T-A"]}), encoding="utf-8")
    with pytest.raises(PlanError, match="合法字符串 id"):
        load_tasks(root / ".atlas" / "tasks")


def test_archive_task_rejects_symlink_month(tmp_path: Path) -> None:
    """M243：归档月份 symlink 不再拒绝时，本用例必须红。"""
    from _support.workflow_finish import FinishError, archive_task

    root = make_clean_project(tmp_path)
    tasks = root / ".atlas" / "tasks"
    source = tasks / "T-A"
    source.mkdir(parents=True)
    outside = tmp_path.parent / f"{tmp_path.name}-month"
    outside.mkdir()
    (tasks / "archive").mkdir()
    (tasks / "archive" / _month()).symlink_to(outside, target_is_directory=True)
    with pytest.raises(FinishError, match="symlink"):
        archive_task(root, tasks, source, "T-A")
    assert source.is_dir()


def test_relation_findings_block_requirement_closeout(tmp_path: Path) -> None:
    """M244：关联/缺陷报告缺失不再阻断收口时，本用例必须红。"""
    from _support.workflow_finish import requirement_closeout

    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="bug", kind="缺陷", status="已拆")
    task = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-A"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({
        "id": "T-A", "title": "T-A", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/bug",
    }), encoding="utf-8")
    _write_claims(task, ["R-01", "R-02"], root_rel="product/requirements/bug")
    assert any("推进为「已收口」" in f for f in requirement_root_findings(root)) is False
    closeout = requirement_closeout(root, "product/requirements/bug")
    assert closeout["requirement_status_target"] is None
    assert closeout["findings"]


def test_requirement_pointer_text_mentions_authority_order() -> None:
    """指针串对齐规范权威改判（RFC-20261128-01-B2 同批，提案 §2.1.5）：钉串逐字。"""
    text = requirement_pointer_text("product/requirements/x")
    assert "唯一住址" in text
    assert "确认稿 = 已确认范围内目标行为的规范" in text
    assert "登记冲突并重新确认" in text


def _git_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=tmp_path,
                   check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path,
                   check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path,
                   check=True, capture_output=True)
    return tmp_path


# ---------------------------------------------------------------------------
# finish 结构事实新鲜度前置（RFC-20261122-05）
# ---------------------------------------------------------------------------

def _commit_all(root: Path, msg: str = "c") -> str:
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=str(root), check=True, capture_output=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root), check=True,
                          capture_output=True, text=True).stdout.strip()


def _write_meta(root: Path, commit: str) -> None:
    p = root / ".atlas" / "spec" / "structure" / "_meta.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"baseline": {"branch": "main", "commit": commit},
                             "domains": []}, ensure_ascii=False), encoding="utf-8")


def _plan_and_dispatch(root: Path, unit: str, *,
                     metadata: dict[str, str] | None = None) -> None:
    slug = "req-" + re.sub(r"[^A-Za-z0-9._-]", "-", unit).lower()
    run(root, "plan", "--unit", unit, "--requirement",
        text_req(root, "落实 AC-HOME-001", slug=slug, metadata=metadata))
    run(root, "dispatch", "--unit", unit)


def test_finish_structure_skip_without_meta(tmp_path: Path) -> None:
    """RFC-20261122-05：结构环未开户（无 _meta.json）⇒ SKIP，不拦收口。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-S1")
    p = run(root, "finish", "--unit", "T-S1", "--force")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-S1/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["structure_freshness"]["status"] == "SKIP"


def test_finish_structure_skip_non_git_with_meta(tmp_path: Path) -> None:
    """RFC-20261122-05：有 _meta.json 但非 git 仓 ⇒ SKIP（存量手工仓不追杀）。"""
    root = make_clean_project(tmp_path)
    _write_meta(root, "abc1234")
    _plan_and_dispatch(root, "T-S2")
    p = run(root, "finish", "--unit", "T-S2", "--force")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-S2/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["structure_freshness"]["status"] == "SKIP"


def test_finish_structure_blocks_bad_meta_json(tmp_path: Path) -> None:
    """RFC-20261122-05：_meta.json 坏 JSON ⇒ FAIL（响亮可修），不得静默放行。"""
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "init")
    p_meta = root / ".atlas" / "spec" / "structure" / "_meta.json"
    p_meta.parent.mkdir(parents=True, exist_ok=True)
    p_meta.write_text("{oops", encoding="utf-8")
    _plan_and_dispatch(root, "T-S3")
    p = run(root, "finish", "--unit", "T-S3", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "无法解析" in p.stderr
    meta = json.loads((root / ".atlas/tasks/T-S3/task.json").read_text(encoding="utf-8"))
    assert meta["status"] != "completed"


def test_finish_structure_blocks_placeholder_baseline(tmp_path: Path) -> None:
    """RFC-20261122-05：baseline 占位（模板兜底 `[必填` 与 `—` 两种）⇒ FAIL。"""
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "init")
    for unit, ph in (("T-S4", "[必填：commit]"), ("T-S5", "—")):
        _write_meta(root, ph)
        _plan_and_dispatch(root, unit)
        p = run(root, "finish", "--unit", unit, "--force")
        assert p.returncode == 1, (unit, p.stdout + p.stderr)
        assert "baseline 未登记" in p.stderr


def test_finish_structure_blocks_stale_baseline(tmp_path: Path) -> None:
    """M196：摘 finish_task 的结构新鲜度门调用 ⇒ 本钉变绿（FAIL 不再发生）。

    RFC-20261122-05 主钉：提交后未重刷结构事实（baseline 落后 HEAD）必须拒收，
    文案带 --chain 与 --advance-baseline 双通道；--force 不绕本门（评审 M4）。
    """
    root = make_clean_project(_git_repo(tmp_path))
    sha1 = _commit_all(root, "init")
    _write_meta(root, sha1)
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text("x\n", encoding="utf-8")
    _commit_all(root, "feat")
    _plan_and_dispatch(root, "T-S6")
    p = run(root, "finish", "--unit", "T-S6", "--force")
    assert p.returncode == 2, p.stdout + p.stderr
    attempt = json.loads((root / ".atlas/tasks/T-S6/attempts.jsonl").read_text().splitlines()[-1])
    assert attempt["cause"] == "structure_baseline_stale" and not attempt["charged"]
    assert "refresh_structure.py" in p.stderr and "--advance-baseline" in p.stderr
    meta = json.loads((root / ".atlas/tasks/T-S6/task.json").read_text(encoding="utf-8"))
    assert meta["status"] != "completed"


def test_finish_structure_blocks_unstaged_dirty(tmp_path: Path) -> None:
    """RFC-20261122-05：未跟踪 / 未暂存修改 ⇒ FAIL；文案不指引提交（评审 C1）。"""
    root = make_clean_project(_git_repo(tmp_path))
    sha1 = _commit_all(root, "init")
    _write_meta(root, sha1)
    _plan_and_dispatch(root, "T-S7")
    # 未跟踪（非豁免路径）
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text("x\n", encoding="utf-8")
    p = run(root, "finish", "--unit", "T-S7", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "未暂存/未跟踪" in p.stderr
    # 未暂存修改（已跟踪文件再改；先提交并重锚 baseline，隔离出脏路径单因素）
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "src"], cwd=str(root), check=True, capture_output=True)
    sha2 = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root), check=True,
                          capture_output=True, text=True).stdout.strip()
    _write_meta(root, sha2)
    (root / "src" / "a.py").write_text("x2\n", encoding="utf-8")
    p = run(root, "finish", "--unit", "T-S7", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "未暂存/未跟踪" in p.stderr
    # 暂存面不入判据（评审 C1）：同文件 git add 后放行
    subprocess.run(["git", "add", "src/a.py"], cwd=str(root), check=True, capture_output=True)
    p = run(root, "finish", "--unit", "T-S7", "--force")
    assert p.returncode == 0, p.stdout + p.stderr


def test_finish_structure_blocks_broken_git(tmp_path: Path) -> None:
    """评审 M1：`.git` 在而 git 探测失败 ⇒ FAIL，不得混叠成「非 git」SKIP。"""
    root = make_clean_project(tmp_path)
    (root / ".git").write_text("gitdir: /nonexistent\n", encoding="utf-8")
    _write_meta(root, "abc1234")
    _plan_and_dispatch(root, "T-S8")
    p = run(root, "finish", "--unit", "T-S8", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "git 探测失败" in p.stderr


def test_finish_structure_passes_anchored_clean(tmp_path: Path) -> None:
    """RFC-20261122-05：baseline ≡ HEAD 且无非豁免未暂存/未跟踪改动 ⇒ PASS 留痕。"""
    root = make_clean_project(_git_repo(tmp_path))
    sha = _commit_all(root, "init")
    _write_meta(root, sha)
    _plan_and_dispatch(root, "T-S9")
    p = run(root, "finish", "--unit", "T-S9", "--force")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-S9/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["structure_freshness"]["status"] == "PASS"


def test_finish_c1_staged_impl_with_scope_seal_passes(tmp_path: Path) -> None:
    """RFC-20261122-05 评审 C1 e2e：暂存实现 + v4 scope 封口一致 ⇒ 两门共存放行。

    收口契约 = finish 时实现恰在暂存区（review 封口门对暂存面整体摘要）；
    结构门只判未暂存/未跟踪侧 + baseline ≡ HEAD，不得把暂存面算脏。
    """
    from _support import review_scope_core as scope_core
    root = make_clean_project(_git_repo(tmp_path))
    sha = _commit_all(root, "init")
    _write_meta(root, sha)
    (root / "src").mkdir()
    (root / "src" / "impl.py").write_text("impl v2\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/impl.py"], cwd=str(root), check=True, capture_output=True)
    manifest = scope_core.build_manifest(root, ["src/impl.py"], trees=["."],
                                         hash_source="index", round_no=1)
    r_dir = root / "product" / "reviews" / "2026-11-22-impl-review-T-S10"
    r_dir.mkdir(parents=True)
    scope = {"manifest": "scope-manifest.json", "sha256": manifest["scope_sha256"],
             "schema_version": 2, "hash_source": "index", "trees": manifest["trees"],
             "files": manifest["files"]}
    report = r_dir / "review.json"
    (r_dir / "README.md").write_text("review", encoding="utf-8")
    data = {"schema_version": 4, "ok": True, "status": "PASS", "round": 1,
            "unit": "T-S10", "scope": "staged", "root": str(root), "expected": 1,
            "reviewed": 1, "checks": [], "other": []}
    tampered = {**scope, "files": [{**scope["files"][0], "sha256": "a" * 64}]}
    report.write_text(json.dumps({**data, "review_scope": tampered}), encoding="utf-8")
    _plan_and_dispatch(root, "T-S10")

    rejected = run(root, "finish", "--unit", "T-S10", "--json")
    assert rejected.returncode == 2, rejected.stdout + rejected.stderr
    assert json.loads(rejected.stdout)["paused_reason"] == "review_artifact_incomplete"
    assert "manifest_digest" in rejected.stderr

    report.write_text(json.dumps({**data, "review_scope": scope}), encoding="utf-8")
    p = run(root, "finish", "--unit", "T-S10")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-S10/task.json")
                      .read_text(encoding="utf-8"))
    assert meta["structure_freshness"]["status"] == "PASS"


def test_finish_structure_import_failure_fails_loud(tmp_path: Path, monkeypatch) -> None:
    """评审 M2：判据单源导入失败 ⇒ FAIL（响亮指名重装配），不走 WARN 降级。"""
    from _support import workflow_finish
    root = make_clean_project(_git_repo(tmp_path))
    _write_meta(root, "abc1234")
    monkeypatch.setattr(workflow_finish, "_load_refresh_helpers", lambda: None)
    res = workflow_finish.check_structure_freshness(root)
    assert res["status"] == "FAIL" and "install.sh" in res["reason"]


def test_finish_adapterless_reanchor_channel_reachable(tmp_path: Path) -> None:
    """RFC-20261122-05 评审 C2 e2e：空转态仓（无适配器）经 --chain --advance-baseline
    显式人工背书重锚后，finish 可达 PASS（修复路径不可达 = 门锁死仓，方案错）。
    """
    root = make_clean_project(_git_repo(tmp_path))
    sha1 = _commit_all(root, "init")
    _write_meta(root, sha1)
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text("x\n", encoding="utf-8")
    sha2 = _commit_all(root, "feat")
    _plan_and_dispatch(root, "T-S11")
    p = run(root, "finish", "--unit", "T-S11", "--force")
    assert p.returncode == 2, p.stdout + p.stderr
    r = subprocess.run(
        [sys.executable, str(PKG_ROOT / "scripts" / "refresh_structure.py"),
         "--root", str(root), "--chain", "--advance-baseline"],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    meta_now = json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json")
                          .read_text(encoding="utf-8"))
    assert meta_now["baseline"]["commit"] == sha2
    p = run(root, "finish", "--unit", "T-S11", "--force")
    assert p.returncode == 0, p.stdout + p.stderr


def test_finish_structure_declared_dirty_passes_with_audit_reason(tmp_path: Path) -> None:
    """RFC-20261126-01：已申报常驻本地面（structure.local_dirty_paths）不阻断 finish；
    PASS reason 逐条列豁免清单（评审 C1 人审点：归档 task.json 在 .atlas/tasks/ 白名单
    内入库可审）。"""
    root = make_clean_project(_git_repo(tmp_path))
    sha = _commit_all(root, "init")
    _write_meta(root, sha)
    (root / ".atlas" / "config.yaml").write_text(
        "structure:\n  local_dirty_paths:\n    - scratch/\n    - notes.md\n",
        encoding="utf-8")
    (root / "scratch").mkdir()
    (root / "scratch" / "local.txt").write_text("常驻本地面\n", encoding="utf-8")
    (root / "notes.md").write_text("常驻笔记\n", encoding="utf-8")
    _plan_and_dispatch(root, "T-S12")
    p = run(root, "finish", "--unit", "T-S12", "--force")
    assert p.returncode == 0, p.stdout + p.stderr
    meta = json.loads((root / ".atlas/tasks/archive" / _month() / "T-S12/task.json")
                      .read_text(encoding="utf-8"))
    st = meta["structure_freshness"]
    assert st["status"] == "PASS"
    assert "已申报本地脏面豁免" in st["reason"]
    assert "scratch/local.txt" in st["reason"] and "notes.md" in st["reason"]


def test_finish_structure_undeclared_dirty_names_declaration_knob(tmp_path: Path) -> None:
    """RFC-20261126-01：未申报库外脏面仍 FAIL（charged 不变），文案带申报旋钮指引；
    T-S7 文案子串「未暂存/未跟踪」保留（评审 M3）。"""
    root = make_clean_project(_git_repo(tmp_path))
    sha = _commit_all(root, "init")
    _write_meta(root, sha)
    _plan_and_dispatch(root, "T-S13")
    (root / "src").mkdir()
    (root / "src" / "a.py").write_text("x\n", encoding="utf-8")
    p = run(root, "finish", "--unit", "T-S13", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "未暂存/未跟踪" in p.stderr
    assert "structure.local_dirty_paths" in p.stderr


def test_finish_structure_half_staged_fails_even_when_declared(tmp_path: Path) -> None:
    """RFC-20261126-01：半暂存（暂存∩脏同路径）恒 FAIL——申报不豁免半暂存面
    （审查锚封的是 index 内容，工作树分叉会让审查锚与提交内容不一致）。"""
    root = make_clean_project(_git_repo(tmp_path))
    sha = _commit_all(root, "init")
    _write_meta(root, sha)
    (root / ".atlas" / "config.yaml").write_text(
        "structure:\n  local_dirty_paths:\n    - src/impl.py\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "impl.py").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/impl.py"], cwd=str(root), check=True, capture_output=True)
    (root / "src" / "impl.py").write_text("v2（工作树再改）\n", encoding="utf-8")
    _plan_and_dispatch(root, "T-S14")
    p = run(root, "finish", "--unit", "T-S14", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "半暂存" in p.stderr
    meta = json.loads((root / ".atlas/tasks/T-S14/task.json").read_text(encoding="utf-8"))
    assert meta["status"] != "completed"


def test_finish_structure_declared_entry_is_prefix_or_exact(tmp_path: Path) -> None:
    """RFC-20261126-01 评审 M1：条目 `/` 结尾=前缀匹配，否则全路径精确；
    `notes.md` 不得豁免 `notes.md.bak`（负例钉）。"""
    root = make_clean_project(_git_repo(tmp_path))
    sha = _commit_all(root, "init")
    _write_meta(root, sha)
    (root / ".atlas" / "config.yaml").write_text(
        "structure:\n  local_dirty_paths:\n    - notes.md\n", encoding="utf-8")
    (root / "notes.md").write_text("常驻\n", encoding="utf-8")
    (root / "notes.md.bak").write_text("不在申报内\n", encoding="utf-8")
    _plan_and_dispatch(root, "T-S15")
    p = run(root, "finish", "--unit", "T-S15", "--force")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "notes.md.bak" in p.stderr
    (root / "notes.md.bak").unlink()
    p2 = run(root, "finish", "--unit", "T-S15", "--force")
    assert p2.returncode == 0, p2.stdout + p2.stderr


# ── workflow 回收面（RFC-20261122-07：双轨失败分类学 + 尝试记账 + 退出码封闭）────

import argparse  # noqa: E402

from _support.workflow_causes import (  # noqa: E402
    CAUSES, EXIT_GATE_FAIL, EXIT_INTERRUPTED, EXIT_OK, EXIT_USAGE, attempts_path,
    exit_code_for, load_attempts, record_attempt,
)


def _verify_args(unit: str) -> argparse.Namespace:
    return argparse.Namespace(unit=unit, dry_run=False, json=False, check_cmd=None,
                              resolves=None, round=None, staged=True)


def _wf_mod():
    """进程内加载调度器模块（记账断言用；e2e 面仍走 run() 子进程）。"""
    spec = importlib.util.spec_from_file_location("atlas_workflow_recycle_mod", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _staged_impl(root: Path, name: str = "a.ts") -> None:
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / name).write_text("export const a = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", f"src/{name}"], cwd=str(root), check=True,
                   capture_output=True)


def test_verify_uncharged_staged_empty_never_blocks(tmp_path) -> None:
    """不扣轨：staged_empty 入记账不计数（真 e2e）；反复撞前置不继承旧账为闸。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-B2")
    for _ in range(5):
        p = run(root, "verify", "--unit", "T-B2")
        assert p.returncode == EXIT_USAGE and "暂存区为空" in p.stderr
    rows, _ = load_attempts(root / ".atlas" / "tasks", "T-B2")
    assert len(rows) == 5
    assert all(r["cause"] == "staged_empty" and r["charged"] is False for r in rows)
    assert sum(1 for r in rows if r.get("charged") is True) == 0


def test_verify_pending_records_uncharged(tmp_path) -> None:
    """会话待审（rc==2 PENDING）⇒ no_review_report 不计 charged（真 e2e，无 mock）。"""
    root = make_clean_project(_git_repo(tmp_path))
    _plan_and_dispatch(root, "T-B3")
    _staged_impl(root)
    p = run(root, "verify", "--unit", "T-B3")
    assert p.returncode == EXIT_USAGE and "PENDING" in p.stdout
    rows, _ = load_attempts(root / ".atlas" / "tasks", "T-B3")
    assert len(rows) == 1
    assert (rows[0]["cause"], rows[0]["charged"]) == ("no_review_report", False)


def test_verify_recheck_failure_is_charged_once_with_paused_reason(tmp_path, monkeypatch,
                                                                   capsys) -> None:
    """verify 复核失败（审查子进程 rc=0、review.json=WARN）须按 cause 记账一次并输出
    paused_reason；摘除复核失败分支的记账或 paused JSON ⇒ 本测试红。"""
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "base")
    _plan_and_dispatch(root, "T-B5")
    _staged_impl(root)
    review = root / "product/reviews" / f"{date.today().isoformat()}-impl-review-T-B5"
    review.mkdir(parents=True)
    (review / "review.json").write_text(
        json.dumps({"status": "WARN", "ok": True, "unit": "T-B5"}), encoding="utf-8")
    mod = _wf_mod()
    real_run = subprocess.run
    fake = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, *a, **k: fake if any("atlas_review.py" in str(x) for x in argv)
        else real_run(argv, *a, **k))
    ns = argparse.Namespace(unit="T-B5", dry_run=False, json=True, check_cmd=None,
                            resolves=None, round=None, staged=True)
    assert mod.cmd_verify(ns, root) == EXIT_GATE_FAIL
    payload = json.loads(capsys.readouterr().out or "{}")
    assert payload == {"unit": "T-B5", "status": "paused",
                       "paused_reason": "review_not_passed"}
    rows, bad = load_attempts(root / ".atlas" / "tasks", "T-B5")
    assert bad == 0
    assert [(r["cmd"], r["cause"], r["charged"]) for r in rows] == [
        ("verify", "review_not_passed", True)]


def test_exit_code_allocation_closed() -> None:
    """封闭分配 0/1/2/130（3 随预算门退役）；charged ⇒ 1；不扣 ⇒ 2；
    fallback unclassified 保守标 charged ⇒ 1；同位点不同 cause 不同码
    （no_review_report 2 vs review_not_passed 1）。"""
    assert (EXIT_OK, EXIT_GATE_FAIL, EXIT_USAGE, EXIT_INTERRUPTED) == (0, 1, 2, 130)
    assert "budget_exceeded" not in CAUSES
    for cause, charged in CAUSES.items():
        assert exit_code_for(cause) == (EXIT_GATE_FAIL if charged else EXIT_USAGE)
    assert exit_code_for("unclassified") == EXIT_GATE_FAIL  # fallback 保守标 charged
    assert exit_code_for("no_review_report") == EXIT_USAGE
    assert exit_code_for("review_not_passed") == EXIT_GATE_FAIL


def test_attempts_bad_lines_skipped_fail_soft(tmp_path) -> None:
    """读侧 fail-soft：半行 JSON 跳过计数；status 人读面出坏行数，不炸。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-B5")
    record_attempt(root / ".atlas" / "tasks", "T-B5", cmd="verify",
                   cause="blocking_critical")
    p = attempts_path(root / ".atlas" / "tasks", "T-B5")
    with p.open("a", encoding="utf-8") as fh:
        fh.write('{"ts": "x", "unit": "T-B5", "cmd": "verify", "cause": "blo\n')  # 半行
    rows, bad = load_attempts(root / ".atlas" / "tasks", "T-B5")
    assert len(rows) == 1 and bad == 1
    assert sum(1 for r in rows if r.get("charged") is True) == 1
    out = run(root, "status", "--unit", "T-B5")
    assert out.returncode == 0 and "坏行 1" in out.stdout


# ── deferred 台账通道（RFC-20261122-07 §3.1.3）────────────────────────────────

_DEFERRED_REPORT_CHECKS = [
    {"id": "P1", "level": "Critical", "check": "legacy_bug", "target": "src/old.py:10",
     "detail": "存量空指针", "pre_existing": True, "disposition": "open",
     "fingerprint": "fp-legacy-001"},
    {"id": "N1", "level": "Minor", "check": "nit", "target": "src/nit.py:2",
     "detail": "存量命名", "pre_existing": True, "disposition": "open"},
    {"id": "F1", "level": "Major", "check": "fixed_one", "target": "src/a.py:1",
     "detail": "已修存量", "pre_existing": True, "disposition": "fixed",
     "disposition_by": "维护者", "disposition_evidence": "diff"},
    {"id": "C1", "level": "Major", "check": "fresh_bug", "target": "src/new.py:5",
     "detail": "本次改动引入", "pre_existing": False, "disposition": "open"},
]


def _write_warn_report(root: Path, unit: str, *, checks: list, round_no: int = 1) -> None:
    r_dir = root / "product" / "reviews" / f"2026-11-22-impl-review-{unit}"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(json.dumps({
        "schema_version": 3, "ok": True, "status": "WARN", "round": round_no,
        "checks": checks,
    }), encoding="utf-8")


def test_deferred_registered_even_when_blocked(tmp_path) -> None:
    """M201：摘 extract_deferred_findings 调用 ⇒ 本测试 deferred.md 断言红（负断言）。

    open pre_existing Critical 以 WARN 下限阻断收口（收口需 PASS）——即便如此
    deferred.md 也要落账（提取在门判定之前）；本次改动引入的（pre_existing=False）
    与已关闭的不登记。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-D1")
    _write_warn_report(root, "T-D1", checks=_DEFERRED_REPORT_CHECKS)
    p = run(root, "finish", "--unit", "T-D1")
    assert p.returncode == EXIT_GATE_FAIL and "WARN" in p.stderr  # 仍阻断
    dw = (root / ".atlas" / "tasks" / "T-D1" / "deferred.md").read_text(encoding="utf-8")
    assert "DW-1" in dw and "存量空指针" in dw and "族:Critical" in dw
    assert "fp=fp-legacy-001" in dw and "r1" in dw
    assert "DW-2" in dw and "存量命名" in dw and "族:Minor" in dw  # 无 fingerprint ⇒ 回退键
    assert "k=" in dw
    assert "已修存量" not in dw  # disposition 关闭 ⇒ 不登记
    assert "本次改动引入" not in dw  # pre_existing=False ⇒ 不登记
    assert "阻断中 1 条" in p.stdout and "登记：2 条" in p.stdout


def test_deferred_fingerprint_idempotent_on_rerun(tmp_path) -> None:
    """fingerprint 幂等：同报告复跑 finish 不产生重复 DW 条目（第二次零新登记不出声）。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-D2")
    _write_warn_report(root, "T-D2", checks=_DEFERRED_REPORT_CHECKS)
    assert run(root, "finish", "--unit", "T-D2").returncode == EXIT_GATE_FAIL
    assert run(root, "finish", "--unit", "T-D2").returncode == EXIT_GATE_FAIL
    dw = (root / ".atlas" / "tasks" / "T-D2" / "deferred.md").read_text(encoding="utf-8")
    assert "DW-1" in dw and "DW-2" in dw and "DW-3" not in dw


def test_status_aggregates_attempts_and_deferred(tmp_path) -> None:
    """status 双聚合（含 --json 逐卡字段）：attempts charged/坏行 + deferred 开放数。

    先跑一次被阻断的 finish（触发 deferred 提取 + finish 失败记账），再查 status。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-D3")
    _write_warn_report(root, "T-D3", checks=_DEFERRED_REPORT_CHECKS)
    assert run(root, "finish", "--unit", "T-D3").returncode == EXIT_GATE_FAIL
    out = run(root, "status", "--unit", "T-D3")
    assert out.returncode == 0
    assert "charged 1，" in out.stdout and "deferred 开放 2" in out.stdout
    pj = run(root, "status", "--unit", "T-D3", "--json")
    assert pj.returncode == 0
    data = json.loads(pj.stdout)
    task = next(t for t in data["tasks"] if t["id"] == "T-D3")
    assert task["attempts"] == {"charged": 1, "uncharged": 0, "bad_lines": 0}
    assert task["deferred_open"] == 2


def test_finish_charged_row_written_on_warn_block(tmp_path) -> None:
    """finish 阻断按 cause 入记账：WARN 报告 ⇒ review_not_passed（扣）⇒ rc 1。"""
    root = make_clean_project(tmp_path)
    _plan_and_dispatch(root, "T-D4")
    _write_warn_report(root, "T-D4", checks=[])
    p = run(root, "finish", "--unit", "T-D4")
    assert p.returncode == EXIT_GATE_FAIL  # 语义钉保持：review_not_passed 门红 rc==1
    rows, _ = load_attempts(root / ".atlas" / "tasks", "T-D4")
    assert len(rows) == 1
    assert (rows[0]["cause"], rows[0]["charged"], rows[0]["cmd"]) == \
        ("review_not_passed", True, "finish")


# ── 需求变更包机器面（RFC-20261128-01-B2：只读软校验，WARN 不写回）────────────

import re  # noqa: E402

from _support.workflow_plan import (  # noqa: E402
    REQUIREMENTS_INDEX_BEGIN, REQUIREMENTS_INDEX_END, REQUIREMENT_FIELD_KEYS,
    _global_fact_snapshot_segment, format_requirement_change_package_summary,
    read_requirement_fields, requirement_change_package_findings,
    requirement_change_package_summary, write_requirements_index,
)
from _support.workflow_plan import requirement_relation_findings  # noqa: E402,F811
from _support.bug_backflow import strict_requirement_fields  # noqa: E402
from _support.workflow_finish import requirement_closeout  # noqa: E402


def _strip_index_stamp(text: str) -> str:
    return re.sub(r"机器生成 \d{4}-\d{2}-\d{2}T\d{2}:\d{2}", "机器生成 <stamp>", text)


def test_requirement_fields_superset_backward_compatible(tmp_path: Path) -> None:
    """键集超集（B2 坑二）：旧式落点解析逐键不变；新六键可读。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, metadata={})  # 旧式：只状态行
    assert read_requirement_fields(req) == {"状态": "已确认"}
    rich = make_requirement_root(
        root, slug="rich", metadata={
            "primary_domain": "billing", "affected_domains": "billing、console",
            "affects_global_fact": "否", "fact_snapshot": "billing → p1",
            "parent_requirement": "base-req#R-01", "slice_disposition": "active"})
    fields = read_requirement_fields(rich)
    assert fields["primary_domain"] == "billing"
    assert fields["affected_domains"] == "billing、console"
    assert fields["fact_snapshot"] == "billing → p1"  # 仅键存在语义，值=首行余文
    assert set(fields) <= set(REQUIREMENT_FIELD_KEYS)
    assert len(REQUIREMENT_FIELD_KEYS) == 12


def test_requirement_fields_duplicate_takes_first(tmp_path: Path) -> None:
    """新键重复行取首现、不判重复（与既有 re.search 行为一致，零新增 WARN 面）。"""
    req = tmp_path / "req"
    req.mkdir()
    (req / REQUIREMENT_DOC_FILE).write_text(
        "# t\n**状态**：已确认\n**affected_domains**：a、b\n**affected_domains**：c\n",
        encoding="utf-8")
    assert read_requirement_fields(req)["affected_domains"] == "a、b"


def test_change_package_plan_gating_table(tmp_path: Path) -> None:
    """状态门控全表（B2 坑一）：plan={已确认,已拆}；verify={已拆} 且本卡作用域；
    候选/已收口/状态行缺失/状态非法 ⇒ 零字段零值面 WARN。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, metadata={})  # 已确认，无变更包字段
    findings = requirement_change_package_findings
    assert len(findings(root, req, "plan")) == 2  # affected_domains + fact_snapshot 键缺
    assert len(findings(root, req, "verify")) == 2  # RFC-20261222-01：verify 门控扩为 {已确认,已拆}
    doc = req / REQUIREMENT_DOC_FILE
    doc.write_text("# t\n**状态**：已拆\n## Scope\n", encoding="utf-8")
    assert len(findings(root, req, "plan")) == 2
    assert len(findings(root, req, "verify")) == 2
    for status_line in ("**状态**：候选", "**状态**：已收口", "", "**状态**：乱写的"):
        doc.write_text(f"# t\n{status_line}\n## Scope\n", encoding="utf-8")
        assert findings(root, req, "plan") == []
        assert findings(root, req, "verify") == []


def test_change_package_candidate_gate_M265(tmp_path: Path) -> None:
    """M265：摘状态门控（候选态点火字段 WARN）⇒ 本钉变红。候选保持旧行为。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, status="候选")
    assert requirement_change_package_findings(root, req, "plan") == []


def test_change_package_closed_gate_M266(tmp_path: Path) -> None:
    """M266：摘已收口豁免 ⇒ 本钉变红。已收口只读不迁移。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, status="已收口")
    assert requirement_change_package_findings(root, req, "plan") == []


def test_change_package_archive_fallback_silent_M269(tmp_path: Path) -> None:
    """M269：摘「归档优先于状态」⇒ 本钉变红。归档回落实体（状态=已拆）一律零 WARN；
    JSON 摘要带 archived: true。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, slug="arch-req", status="已拆")
    month = root / "product" / "requirements" / "archive" / "2026-11"
    month.mkdir(parents=True)
    req.rename(month / "arch-req")
    assert requirement_change_package_findings(root, month / "arch-req", "plan") == []
    summary = requirement_change_package_summary(root, month / "arch-req")
    assert summary["archived"] is True and summary["status"] == "已拆"


def test_defect_key_exemption_M267_value_face_M268(tmp_path: Path) -> None:
    """M267：摘缺陷键缺豁免 ⇒ 本钉首段变红（缺陷缺两键仍静默）。
    M268：豁免吞值面 ⇒ 次段变红——缺陷 + 是 + 快照键缺 / 键在段内无 __global__
    两支都归值面点火（复评 A 盲区修补：豁免仅限键缺 WARN，值面对缺陷照常）。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root, kind="缺陷", status="已确认")
    assert requirement_change_package_findings(root, req, "plan") == []  # M267
    doc = req / REQUIREMENT_DOC_FILE
    doc.write_text("# t\n**类型**：缺陷\n**状态**：已确认\n"
                   "**affects_global_fact**：是\n## Scope\n", encoding="utf-8")
    findings = requirement_change_package_findings(root, req, "plan")
    assert len(findings) == 1 and "__global__" in findings[0]  # M268：键缺支
    doc.write_text("# t\n**类型**：缺陷\n**状态**：已确认\n"
                   "**affects_global_fact**：是\n**fact_snapshot**：billing → p1\n"
                   "## Scope\n", encoding="utf-8")
    findings = requirement_change_package_findings(root, req, "plan")
    assert len(findings) == 1 and "__global__" in findings[0]  # 段内无保留键支


def test_change_package_value_face_table(tmp_path: Path) -> None:
    """值面一致性（单行可判）：非法 affects_global_fact / =是∧快照缺 __global__
    （键缺∨段内无两形态）/ slice_disposition 闭集 / 缺父 / parent 形态。"""
    root = make_clean_project(tmp_path)
    req = make_requirement_root(root)
    doc = req / REQUIREMENT_DOC_FILE

    def findings(text: str) -> list[str]:
        doc.write_text(text, encoding="utf-8")
        return requirement_change_package_findings(root, req, "plan")

    base = ("# t\n**状态**：已确认\n**affected_domains**：billing\n"
            "**fact_snapshot**：x\n")
    assert findings(base + "**affects_global_fact**：乱值\n## Scope\n")
    # =是 ∧ 快照键整缺 ⇒ 两条（键缺 WARN + 值面 __global__，同根因双提示可接受）
    assert len(findings("# t\n**状态**：已确认\n**affected_domains**：b\n"
                        "**affects_global_fact**：是\n## Scope\n")) == 2
    assert len(findings(base + "**affects_global_fact**：是\n## Scope\n")) == 1  # 段内无保留键
    assert findings(base + "**slice_disposition**：乱值\n## Scope\n")
    assert findings(base + "**slice_disposition**：active\n## Scope\n")  # 缺父
    assert findings(base + "**parent_requirement**：bad-format\n## Scope\n")
    assert findings(base + "**slice_disposition**：active\n"
                    "**parent_requirement**：base-req#R-01\n"
                    "**affects_global_fact**：否\n## Scope\n") == []


def test_global_fact_segment_termination() -> None:
    """`__global__` 有界段落：键闭集行/ATX 标题/EOF 三者最先终止；映射行任何
    书写风格（含加粗域键行）不参与终止。"""
    text = ("**状态**：已确认\n"
            "**fact_snapshot**：如下\n"
            "**billing**：p1\n"                       # 加粗域键映射行——不终止
            "- **__global__**：g1\n"                  # 列表风格映射行——命中保留键
            "## 一、背景\n"
            "**parent_requirement**：x#R-01\n")       # ATX 标题之后——不在段内
    seg = _global_fact_snapshot_segment(text)
    assert "__global__" in seg
    assert "parent_requirement" not in seg
    assert _global_fact_snapshot_segment("# t\n**状态**：已确认\n") == ""


def test_plan_change_package_warns_and_json_summary(tmp_path: Path) -> None:
    """plan 接线：缺字段 ⇒ stderr WARN、rc0、attempts 零新增（坑四：WARN 不入记账）；
    --json 透传 requirement 摘要；补齐字段后零 WARN。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已确认", metadata={})
    p = run(root, "plan", "--unit", "T-P1", "--requirement",
            "product/requirements/demo-req")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "affected_domains" in p.stderr and "fact_snapshot" in p.stderr
    assert not (root / ".atlas" / "tasks" / "T-P1" / "attempts.jsonl").exists()
    (root / "product/requirements/demo-req" / REQUIREMENT_DOC_FILE).write_text(
        "# 演示需求\n**状态**：已确认\n**primary_domain**：billing\n"
        "**affected_domains**：billing、console\n**affects_global_fact**：否\n"
        "**fact_snapshot**：billing → 事实路径\n## Scope\n\n- 事项甲\n- 事项乙\n"
        + "\n".join(_legal_delta_lines("billing、console")),
        encoding="utf-8")
    p2 = run(root, "plan", "--unit", "T-P1", "--requirement",
             "product/requirements/demo-req", "--json")
    assert p2.returncode == 0 and "变更包元数据缺" not in p2.stderr
    summary = json.loads(p2.stdout)["requirement"]
    assert summary["primary_domain"] == "billing"
    assert summary["affected_domains"] == ["billing", "console"]
    assert summary["affects_global_fact"] == "否"
    assert summary["has_fact_snapshot"] is True
    assert summary["archived"] is False and summary["slug"] == "demo-req"


def test_plan_json_summary_value_empty_is_list(tmp_path: Path) -> None:
    """JSON 形态钉：键在值空 ⇒ []（已声明空）；键缺 ⇒ null；直填 ⇒ 键恒缺。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已确认", metadata={"affected_domains": "", "fact_snapshot": "无"})
    p = run(root, "plan", "--unit", "T-P2", "--requirement",
            "product/requirements/demo-req", "--json")
    assert json.loads(p.stdout)["requirement"]["affected_domains"] == []
    root2 = make_clean_project(tmp_path / "s2")
    make_requirement_root(root2, status="已确认", metadata={})
    p2 = run(root2, "plan", "--unit", "T-P2", "--requirement",
             "product/requirements/demo-req", "--json")
    assert json.loads(p2.stdout)["requirement"]["affected_domains"] is None
    root3 = make_clean_project(tmp_path / "s3")
    p3 = run(root3, "plan", "--unit", "T-P2", "--requirement", "落实 AC-HOME-003",
             "--json")
    assert p3.returncode == 2  # 直填退役：不再产出无 requirement 的成功 JSON


def test_direct_fill_untouched_by_b2(tmp_path: Path) -> None:
    """直填退役（RFC-20261222-01）：普通文本不再是合法 --requirement ⇒ exit2。"""
    root = make_clean_project(tmp_path)
    p = run(root, "plan", "--unit", "T-D1", "--requirement", "落实 AC-HOME-004")
    assert p.returncode == 2
    assert "已退役" in p.stderr
    assert not (root / "product" / "requirements").exists()
    assert not (root / ".atlas/tasks/T-D1").exists()


def test_requirements_index_lifecycle(tmp_path: Path) -> None:
    """_index.md 按域派生索引：三态幂等 + 手工内容保留 + 计数≠1 WARN 跳过 +
    symlink 设防 + __global__ 不成域节。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="r-a", status="已确认",
                          metadata={"primary_domain": "billing",
                                    "affected_domains": "billing、console"})
    make_requirement_root(root, slug="r-b", status="候选")
    make_requirement_root(root, slug="r-a/changes/CHG-20261202-01",
                          item_ids=("R-09",), kind="需求变更",
                          related="r-a#R-01")
    idx = root / "product" / "requirements" / "_index.md"
    assert write_requirements_index(root) is None
    text = idx.read_text(encoding="utf-8")
    assert text.count(REQUIREMENTS_INDEX_BEGIN) == 1
    assert text.count(REQUIREMENTS_INDEX_END) == 1
    assert "| r-a |" in text and "| r-b |" in text
    assert "| 父需求 |" in text
    assert "| r-a/changes/CHG-20261202-01 |" in text
    assert "## 域：billing" in text and "## 域：console" in text
    assert "- r-a" in text and "滞后" in text and "非真相源" in text
    first = text
    assert write_requirements_index(root) is None  # 重跑幂等
    assert _strip_index_stamp(first) == _strip_index_stamp(idx.read_text(encoding="utf-8"))
    # 存量手工文件无标记对 ⇒ 追加末尾、手工内容保留
    idx.write_text("# 手工登记\n\n| 旧 | 表 |\n|---|---|\n| x | y |\n", encoding="utf-8")
    assert write_requirements_index(root) is None
    text3 = idx.read_text(encoding="utf-8")
    assert text3.startswith("# 手工登记") and "| x | y |" in text3
    assert REQUIREMENTS_INDEX_BEGIN in text3
    # 标记对计数≠1 ⇒ WARN 跳过、文件不动（撕裂写坏靠 WARN 可见 + 人工修复）
    broken = REQUIREMENTS_INDEX_BEGIN + "\nbroken\n"
    idx.write_text(broken, encoding="utf-8")
    warn = write_requirements_index(root)
    assert warn is not None and "计数≠1" in warn
    assert idx.read_text(encoding="utf-8") == broken
    # symlink ⇒ WARN 跳过（防越出 requirements/ 写入）
    idx.unlink()
    outside = root / "outside.md"
    outside.write_text("t\n", encoding="utf-8")
    idx.symlink_to(outside)
    warn2 = write_requirements_index(root)
    assert warn2 is not None and "symlink" in warn2
    assert outside.read_text(encoding="utf-8") == "t\n"
    # __global__ 不得成为域节（合法性 WARN 由 validate_facts 追溯行负责）
    idx.unlink()
    make_requirement_root(root, slug="r-g", status="已确认",
                          metadata={"affected_domains": "__global__"})
    assert write_requirements_index(root) is None
    assert "## 域：__global__" not in idx.read_text(encoding="utf-8")


def test_change_package_summary_formatter() -> None:
    """人读汇总行：键缺省项不打印，不写「未知」。"""
    assert format_requirement_change_package_summary({
        "slug": "s", "status": "已确认", "primary_domain": "billing",
        "affected_domains": ["billing", "console"], "affects_global_fact": "否",
        "has_fact_snapshot": True, "parent_requirement": None,
        "slice_disposition": None, "archived": False,
    }) == "需求变更包：主域 billing / 影响域 billing、console / 全局=否"
    assert format_requirement_change_package_summary({
        "slug": "s", "status": "已确认", "primary_domain": None,
        "affected_domains": None, "affects_global_fact": None,
        "has_fact_snapshot": False, "parent_requirement": None,
        "slice_disposition": None, "archived": False,
    }) == "需求变更包：元数据未登记"


def test_verify_target_requirement_root_resolution(tmp_path: Path) -> None:
    """verify 本卡落点解析：有落点 ⇒ 路径；无落点/直填卡 ⇒ None（键恒缺同律）。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, status="已拆", metadata={})
    task_dir = root / ".atlas" / "tasks" / "T-V1"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-V1", "title": "T-V1", "status": "in_progress", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/demo-req"}), encoding="utf-8")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "atlas_workflow_b2_mod", Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._verify_target_requirement_root(root, "T-V1") == (
        root / "product" / "requirements" / "demo-req")
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-V1", "title": "T-V1", "status": "in_progress", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01"}), encoding="utf-8")
    assert mod._verify_target_requirement_root(root, "T-V1") is None
    # verify 相位门控：已拆 ⇒ 字段 WARN；已确认 ⇒ verify 相位静默（plan 相位管）
    findings = requirement_change_package_findings
    assert len(findings(root, root / "product/requirements/demo-req", "verify")) == 2


def test_verify_resolves_nested_node_when_same_id_exists_in_other_base(tmp_path: Path) -> None:
    """B1：per-base 同编号时 verify 必须按完整 requirement_root 解析，不得 Path.name 歧义。"""
    import importlib.util
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="a")
    make_requirement_root(root, slug="b")
    for base in ("a", "b"):
        make_requirement_root(
            root, slug=f"{base}/changes/CHG-20261202-01", kind="需求变更",
            related=f"{base}#R-01", item_ids=("R-03",))
    task_dir = root / ".atlas" / "tasks" / "T-B1"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-B1", "title": "T-B1", "status": "in_progress", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-12-03",
        "requirement_root": "product/requirements/b/changes/CHG-20261202-01"}),
        encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "atlas_workflow_b1_mod", Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._verify_target_requirement_root(root, "T-B1") == (
        root / "product" / "requirements" / "b" / "changes" / "CHG-20261202-01")
    assert mod._change_kind(root, mod._change_task(root, "T-B1")) == "需求变更"


def test_verify_json_success_line_requirement_key(tmp_path: Path, monkeypatch,
                                                  capsys) -> None:
    """verify --json 成功路径行（B2 新增面）：requirement 摘要进 payload；
    无落点卡 ⇒ requirement 键恒缺。"""
    import importlib.util
    root = make_clean_project(_git_repo(tmp_path))
    make_requirement_root(root, status="已拆",
                          metadata={"primary_domain": "billing",
                                    "affected_domains": "billing",
                                    "fact_snapshot": "billing → p1"})
    run(root, "plan", "--unit", "T-J1", "--requirement",
        "product/requirements/demo-req")
    run(root, "dispatch", "--unit", "T-J1")
    _staged_impl(root)
    spec = importlib.util.spec_from_file_location(
        "atlas_workflow_b2_verify", Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    real_run = subprocess.run
    fake = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, *a, **k: fake if any("atlas_review.py" in str(x) for x in argv)
        else real_run(argv, *a, **k))
    monkeypatch.setattr(mod, "check_task_review_passed",
                        lambda root, unit, **k: (True, str(root / "review"), None))
    ns = argparse.Namespace(unit="T-J1", dry_run=False, json=True, check_cmd=None,
                            resolves=None, round=None, staged=True)
    assert mod.cmd_verify(ns, root) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ok"
    assert payload["requirement"]["primary_domain"] == "billing"
    assert payload["requirement"]["has_fact_snapshot"] is True
    assert payload["lineage"]["base_status"] == "已拆"
    assert payload["lineage"]["open_changes"] == []
    assert payload["lineage"]["open_bugs"] == []


def test_verify_json_success_line_without_requirement(tmp_path: Path, monkeypatch,
                                                      capsys) -> None:
    """requirement 模式卡必有 requirement_root：verify JSON 成功行恒有 requirement 键。"""
    import importlib.util
    root = make_clean_project(_git_repo(tmp_path))
    _plan_and_dispatch(root, "T-J2")
    _staged_impl(root)
    spec = importlib.util.spec_from_file_location(
        "atlas_workflow_b2_verify2", Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    real_run = subprocess.run
    fake = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, *a, **k: fake if any("atlas_review.py" in str(x) for x in argv)
        else real_run(argv, *a, **k))
    monkeypatch.setattr(mod, "check_task_review_passed",
                        lambda root, unit, **k: (True, str(root / "review"), None))
    ns = argparse.Namespace(unit="T-J2", dry_run=False, json=True, check_cmd=None,
                            resolves=None, round=None, staged=True)
    assert mod.cmd_verify(ns, root) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ok"
    assert payload["requirement"]["slug"] == "req-t-j2"


def test_finish_closeout_change_package_report(tmp_path: Path) -> None:
    """finish 待写回计划（纯报告）：legacy 落点 fact_snapshot=未声明、domains=[]；
    判定三键（writeback/requirement_status_target/findings）与改动前逐键相等。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="demo-req", status="已拆", metadata={})  # legacy：无变更包字段
    task_dir = root / ".atlas" / "tasks" / "T-F1"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-F1", "title": "T-F1", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/demo-req"}), encoding="utf-8")
    closeout = requirement_closeout(root, "product/requirements/demo-req")
    assert closeout["product_fact_writeback"] == "pending"
    assert closeout["requirement_status_target"] is None
    plan = closeout["writeback_plan"]
    assert plan["product_fact_writeback"] == "pending"
    assert plan["fact_snapshot"] == "未声明"
    assert plan["domains"] == []
    assert "第三批" in plan["note"]
    assert closeout["change_package"]["affected_domains"] is None
    assert closeout["change_package"]["has_fact_snapshot"] is False


def test_finish_closeout_writeback_plan_domains(tmp_path: Path) -> None:
    """元数据齐全的已拆落点：writeback_plan 逐域行（无逐域快照列——坑三红线内
    的键级表达）+ fact_snapshot=已声明。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="rich", status="已拆",
                          metadata={"primary_domain": "billing",
                                    "affected_domains": "billing、console",
                                    "affects_global_fact": "否",
                                    "fact_snapshot": "billing → p1",
                                    "slice_disposition": "active",
                                    "parent_requirement": "base#R-01"})
    archived = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-F2"
    archived.mkdir(parents=True)
    (archived / "task.json").write_text(json.dumps({
        "id": "T-F2", "title": "T-F2", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/rich"}), encoding="utf-8")
    _write_claims(archived, ["R-01", "R-02"], root_rel="product/requirements/rich")
    closeout = requirement_closeout(root, "product/requirements/rich")
    assert closeout["all_cards_closed"] is True
    assert closeout["requirement_status_target"] == "已收口"
    plan = closeout["writeback_plan"]
    assert plan["fact_snapshot"] == "已声明"
    assert [row["domain"] for row in plan["domains"]] == ["billing", "console"]
    assert all("fact_snapshot" not in row for row in plan["domains"])


def test_finish_closeout_counts_lineage_pending_increment(tmp_path: Path) -> None:
    """B2：base 自己的卡全归档，但谱系还有变更在途 ⇒ all_cards_closed=False。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="base-x", status="已拆")
    make_requirement_root(
        root, slug="base-x/changes/CHG-20261202-01", kind="需求变更",
        related="base-x#R-01", item_ids=("R-09",), status="候选")
    archived = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-B2"
    archived.mkdir(parents=True)
    (archived / "task.json").write_text(json.dumps({
        "id": "T-B2", "title": "T-B2", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/base-x"}), encoding="utf-8")
    _write_claims(archived, ["R-01", "R-02"], root_rel="product/requirements/base-x")
    closeout = requirement_closeout(root, "product/requirements/base-x")
    assert closeout["all_cards_closed"] is False, closeout
    assert closeout["requirement_status_target"] is None
    assert any("增量在途" in finding for finding in closeout["findings"]), closeout


def test_finish_closeout_ignores_missing_change_fields_M270(tmp_path: Path) -> None:
    """M270：把变更包字段 findings 接进收口门 ⇒ 本钉变红（存量零阻断硬边界）。
    存量已拆（缺全部新字段）+ 关联卡全归档 ⇒ all_closed 照旧 True、
    writeback=required、findings 空——判定输入零变化（G7 负断言）。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="legacy", status="已拆")
    archived = root / ".atlas" / "tasks" / "archive" / "2026-11" / "T-F3"
    archived.mkdir(parents=True)
    (archived / "task.json").write_text(json.dumps({
        "id": "T-F3", "title": "T-F3", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/legacy"}), encoding="utf-8")
    _write_claims(archived, ["R-01", "R-02"], root_rel="product/requirements/legacy")
    closeout = requirement_closeout(root, "product/requirements/legacy")
    assert closeout["all_cards_closed"] is True
    assert closeout["product_fact_writeback"] == "required"
    assert closeout["requirement_status_target"] == "已收口"
    assert closeout["findings"] == []


def test_regression_strict_fields_ignores_new_keys(tmp_path: Path) -> None:
    """回归（G6）：bug_backflow.strict_requirement_fields 仍只读 AUTHORITY_FIELDS
    五键——扩键集不得让另一份解析器面漂移。"""
    req = tmp_path / "req"
    req.mkdir()
    (req / REQUIREMENT_DOC_FILE).write_text(
        "# t\n**类型**：缺陷\n**状态**：已确认\n**primary_domain**：billing\n"
        "**affected_domains**：billing\n**fact_snapshot**：x\n", encoding="utf-8")
    fields, findings = strict_requirement_fields(req)
    assert set(fields) == {"类型", "状态"} and findings == []


def test_regression_relation_findings_with_new_keys(tmp_path: Path) -> None:
    """回归（G6）：relation findings 在新键在场时照旧工作（缺报告 finding 仍在）。"""
    root = make_clean_project(tmp_path)
    make_requirement_root(root, slug="demo-req")
    make_requirement_root(root, slug="chg", status="已确认", kind="需求变更",
                          related="demo-req#R-01",
                          metadata={"primary_domain": "billing",
                                    "affected_domains": "billing"})
    findings = requirement_relation_findings(
        root, root / "product" / "requirements" / "chg")
    # 夹具已带 work/变更请求.md、关联与基线均合法 ⇒ findings 空（新键在场零扰动）
    assert findings == []


# ── A1 工作树漂移门 + B 陈旧锚（issue #81/#82）────────────────────────────────

def _write_cli_json(r_dir: Path, path: str = "src/a.ts", *,
                    paths: list[str] | None = None) -> None:
    files = paths if paths is not None else [path]
    (r_dir / "cli.json").write_text(json.dumps({
        "status": "completed",
        "executor": "session-subagent",
        "summary": {"files_reviewed": len(files), "comments": 0},
        "focus_questions": {
            "impact_radius": "none",
            "responsibility": "none",
            "special_cases_legacy": "none",
        },
        "comments": [], "warnings": [],
        "manifest": {"coverage": {
            "selected": [{"path": p} for p in files],
            "completed": [{"path": p} for p in files],
            "failed": [], "waived": [], "reused": [],
        }},
    }), encoding="utf-8")


def _verification_project(tmp_path: Path, unit: str) -> Path:
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "base")
    _plan_and_dispatch(root, unit)
    _staged_impl(root)
    return root


def _counted_check(root: Path) -> str:
    check = root / "explicit-check.py"
    check.write_text(
        "from pathlib import Path\n"
        "count = Path('check-invocations')\n"
        "with count.open('a') as stream:\n"
        "    stream.write('ran\\n')\n"
        "print('explicit check log')\n"
        "raise SystemExit(0 if Path('check-fixed').exists() else 27)\n",
        encoding="utf-8")
    return f'"{sys.executable}" "{check}"'


def test_verify_runs_new_check_after_review_and_preserves_findings(tmp_path: Path, monkeypatch) -> None:
    unit = "T-CHECK-REUSE"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir)
    assert run(root, *verify).returncode == 0
    files = [review_dir / "review.json", *sorted((review_dir / "findings").glob("*.json"))]
    original = {p: p.read_bytes() for p in files}

    command = _counted_check(root)
    dry_run = run(root, *verify, "--check-cmd", command, "--dry-run", "--json")
    assert dry_run.returncode == 0, dry_run.stdout + dry_run.stderr
    assert json.loads(dry_run.stdout)["status"] == "ok"
    assert not (root / "check-invocations").exists()

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    ns = _verify_args(unit)
    ns.check_cmd = command
    mod = _wf_mod()
    with monkeypatch.context() as patch:
        patch.setattr(mod, "run_toolchain_check", interrupt)
        with pytest.raises(KeyboardInterrupt):
            mod.cmd_verify(ns, root)
    interrupted = run(root, "finish", "--unit", unit, "--json")
    assert interrupted.returncode == EXIT_GATE_FAIL, interrupted.stdout + interrupted.stderr
    assert json.loads(interrupted.stdout)["paused_reason"] == "verify_command_failed"
    assert "未完成" in interrupted.stderr

    for times in (1, 2):
        failure = run(root, *verify, "--check-cmd", command, "--json")
        assert failure.returncode == EXIT_GATE_FAIL, failure.stdout + failure.stderr
        failure_result = json.loads(failure.stdout)
        assert failure_result["paused_reason"] == "verify_command_failed"
        assert failure_result["check"] == {"name": "toolchain", "status": "FAIL", "detail": "exit=27"}
        assert "explicit check log" in failure.stderr
        assert (root / "check-invocations").read_text().splitlines() == ["ran"] * times

    omission = run(root, *verify, "--json")
    assert omission.returncode == EXIT_GATE_FAIL
    assert json.loads(omission.stdout)["paused_reason"] == "verify_command_failed"
    progress = ("progress", "--unit", unit, "--json")
    blocked = json.loads(run(root, *progress).stdout)["next_step"]
    assert blocked["stage"] == "verify" and blocked["command"] == ""
    assert "--check-cmd" in blocked["summary"]
    (root / "check-fixed").touch()
    success = run(root, *verify, "--check-cmd", command, "--json")
    assert success.returncode == 0, success.stdout + success.stderr
    success_result = json.loads(success.stdout)
    assert success_result["status"] == "ok"
    assert success_result["check"] == {"name": "toolchain", "status": "ok", "detail": "exit=0"}
    assert (root / "check-invocations").read_text().splitlines() == ["ran"] * 3
    assert {p: p.read_bytes() for p in files} == original
    assert sorted((review_dir / "findings").glob("*.json")) == files[1:]
    assert json.loads(run(root, *progress).stdout)["next_step"]["stage"] == "finish"
    assert run(root, "finish", "--unit", unit).returncode == 0
    archive = root / ".atlas/tasks/archive" / _month() / unit
    checks = json.loads((archive / "verify-check.json").read_text(encoding="utf-8"))["checks"]
    assert len(checks) == 1
    assert checks[0]["status"] == "passed"
    assert checks[0]["candidate"]["trees"] == ["."]


def test_finish_blocks_failed_check_with_passing_review_then_recovers(tmp_path: Path) -> None:
    unit = "T-CHECK-FINISH"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    command = _counted_check(root)
    assert run(root, *verify).returncode == EXIT_USAGE
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir)
    failure = run(root, *verify, "--check-cmd", command, "--json")
    assert failure.returncode == EXIT_GATE_FAIL, failure.stdout + failure.stderr
    assert json.loads(failure.stdout)["paused_reason"] == "verify_command_failed"
    assert "cli_review_convert" in failure.stderr and "explicit check log" in failure.stderr
    assert json.loads((review_dir / "review.json").read_text(encoding="utf-8"))["status"] == "PASS"

    finish = ("finish", "--unit", unit, "--json")
    blocked = run(root, *finish)
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    assert json.loads(blocked.stdout)["paused_reason"] == "verify_command_failed"
    assert (root / ".atlas/tasks" / unit / "task.json").is_file()

    (root / "check-fixed").touch()
    assert run(root, *verify, "--check-cmd", command).returncode == 0
    assert run(root, *finish).returncode == 0
    assert (root / ".atlas/tasks/archive" / _month() / unit / "task.json").is_file()


def test_digest_ledger_handles_legacy_queue_and_rebinding(tmp_path: Path) -> None:
    from _support.workflow_verify import ExplicitCheck, check_command_digest, read_check_state

    root = _git_repo(tmp_path)
    (root / "source").write_bytes(b"base")
    _commit_all(root)
    (root / "source").write_bytes(b"staged")
    subprocess.run(["git", "add", "source"], cwd=root, check=True)
    task = root / ".atlas/tasks/BIND"
    task.mkdir(parents=True)
    state = task / "verify-check.json"
    old, second, replacement = "one --private", "two --private", "new --private"
    a, b, c = map(check_command_digest, (old, second, replacement))
    first = ExplicitCheck(root, task, "BIND", ["."], command=old)
    first.record("failed")
    row = {"candidate": first.candidate, "status": "failed", "command_sha256": a,
           "retry_command_sha256": a}
    state.write_text(json.dumps({"checks": [row]}), encoding="utf-8")
    other = ExplicitCheck(root, task, "BIND", ["."], command=second)
    assert a[:12] in other.record("passed")
    assert read_check_state(task)[0]["status"] == "failed"
    row = {"candidate": first.candidate, "status": "failed", "command": second,
           "retry_command": old, "pending_commands": [old, second]}
    state.write_text(json.dumps({"checks": [row]}), encoding="utf-8")
    before = state.read_bytes()
    assert read_check_state(task)[0]["pending_command_sha256s"] == [a, b]
    assert state.read_bytes() == before
    with pytest.raises(ValueError):
        ExplicitCheck(root, task, "BIND", ["."], command=old, rebind=[b[:12], "typo"])
    replaced = ExplicitCheck(root, task, "BIND", ["."], command=replacement, rebind=[b[:12], "typo"])
    assert a[:12] in replaced.record("passed")
    saved = read_check_state(task)[0]
    assert saved["rebindings"] == [{"from": b, "to": c, "reason": "typo"}]
    assert saved["pending_command_sha256s"] == [a] and b"--private" not in state.read_bytes()
    assert ExplicitCheck(root, task, "BIND", ["."], command=old).record("passed") is None


def test_each_failed_check_must_recover_on_the_same_candidate(tmp_path: Path) -> None:
    unit = "T-CHECK-MANY"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    _write_cli_json(next((root / "product/reviews").glob(f"*-impl-review-{unit}")))
    commands = []
    for name in ("lint", "types", "tests"):
        script = root / f"check-{name}.py"
        script.write_text("from pathlib import Path\n"
                          f"raise SystemExit(not Path('{name}.ok').exists())\n", encoding="utf-8")
        commands.append(f'"{sys.executable}" "{script}"')
        result = run(root, *verify, "--check-cmd", commands[-1], "--json")
        assert json.loads(result.stdout)["paused_reason"] == "verify_command_failed"
    for idx in (0, 2, 1):
        (root / ("lint.ok", "types.ok", "tests.ok")[idx]).touch()
        result = run(root, *verify, "--check-cmd", commands[idx], "--json")
        finish = run(root, "finish", "--unit", unit, "--json")
        if idx == 1:
            assert result.returncode == finish.returncode == 0, result.stderr + finish.stderr
        else:
            assert result.returncode == finish.returncode == EXIT_GATE_FAIL
            assert hashlib.sha256(commands[1].encode()).hexdigest()[:12] in finish.stderr
            assert all(cmd not in finish.stderr for cmd in commands)


def test_invalid_pass_report_cannot_be_reused_or_archived(tmp_path: Path) -> None:
    unit = "T-INVALID-PASS"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit, "--json")
    assert run(root, *verify).returncode == EXIT_USAGE
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir)
    receipt = review_dir / "cli.json"
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data["comments"] = [{"severity": "low", "category": "style", "path": "src/a.ts",
                         "start_line": 1, "end_line": 1, "content": "Readability: align wording."}] * 2
    data["summary"]["comments"] = 2
    receipt.write_text(json.dumps(data), encoding="utf-8")
    for args in (verify, ("finish", "--unit", unit, "--json")):
        result = run(root, *args)
        assert result.returncode != 0, result.stdout
        assert json.loads(result.stdout)["paused_reason"] == "review_artifact_incomplete"
        assert "重复 finding 指纹" in result.stderr
    retry = run(root, *verify)
    assert retry.returncode != 0, retry.stdout
    assert not json.loads(retry.stdout).get("reused")


def test_failed_check_cannot_be_cleared_by_a_different_command(tmp_path: Path) -> None:
    """M405（issue #123）：同一候选换一条必然通过的命令，不得清除失败记录。"""
    unit = "T-CHECK-BIND"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir)
    command = _counted_check(root)
    failure = run(root, *verify, "--check-cmd", command, "--json")
    assert failure.returncode == EXIT_GATE_FAIL, failure.stdout + failure.stderr

    swapped = run(root, *verify, "--check-cmd", f'"{sys.executable}" -c "pass"', "--json")
    assert swapped.returncode == EXIT_GATE_FAIL, swapped.stdout + swapped.stderr
    assert json.loads(swapped.stdout)["paused_reason"] == "verify_command_failed"
    digest = hashlib.sha256(command.encode()).hexdigest()
    assert digest[:12] in swapped.stderr and command not in swapped.stderr
    state = root / ".atlas/tasks" / unit / "verify-check.json"
    entry = json.loads(state.read_text(encoding="utf-8"))["checks"][0]
    assert entry["status"] == "failed"
    assert entry["retry_command_sha256"] == digest
    assert "explicit-check.py" not in state.read_text(encoding="utf-8")
    assert command not in failure.stderr
    # 老记录只读查询不改盘，提示与归档均不带命令原文。
    del entry["retry_command_sha256"], entry["command_sha256"], entry["pending_command_sha256s"]
    entry["command"] = command
    state.write_text(json.dumps({"checks": [entry]}), encoding="utf-8")
    before = state.read_bytes()
    progress = run(root, "progress", "--unit", unit, "--json")
    assert digest[:12] in progress.stdout and "explicit-check.py" not in progress.stdout
    assert state.read_bytes() == before
    blocked = run(root, "finish", "--unit", unit, "--json")
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    assert digest[:12] in blocked.stderr and command not in blocked.stderr

    (root / "check-fixed").touch()
    recovered = run(root, *verify, "--check-cmd", command, "--json")
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr
    assert json.loads(recovered.stdout)["status"] == "ok"
    assert run(root, "finish", "--unit", unit).returncode == 0


def test_mode_change_cannot_keep_review_and_drop_check(tmp_path: Path) -> None:
    unit = "T-MODE"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    _write_cli_json(next((root / "product/reviews").glob(f"*-impl-review-{unit}")))
    assert run(root, *verify, "--check-cmd", _counted_check(root)).returncode == EXIT_GATE_FAIL
    subprocess.run(["git", "update-index", "--chmod=+x", "src/a.ts"], cwd=root, check=True)
    result = run(root, "finish", "--unit", unit, "--json")
    assert result.returncode == EXIT_GATE_FAIL, result.stdout + result.stderr
    assert json.loads(result.stdout)["paused_reason"] == "scope_stale"


def test_archive_upgrades_legacy_command_without_revealing_it(tmp_path: Path) -> None:
    unit = "T-OLD-CHECK"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    _write_cli_json(next((root / "product/reviews").glob(f"*-impl-review-{unit}")))
    assert run(root, *verify).returncode == 0
    state = root / ".atlas/tasks" / unit / "verify-check.json"
    state.write_text(json.dumps({"checks": [{"status": "passed", "command": "run --token=old-secret",
                     "candidate": {"trees": ["."], "bases": [], "sha256": "a" * 64}}]}), encoding="utf-8")
    assert run(root, "finish", "--unit", unit).returncode == 0
    data = (root / ".atlas/tasks/archive" / _month() / unit / state.name).read_text(encoding="utf-8")
    assert "old-secret" not in data and "command_sha256" in data


def test_check_rebind_is_explicit_audited_and_still_runs(tmp_path: Path) -> None:
    """M416：命令摘要不可逆时，显式核对旧摘要并留痕重绑，仍必须让新命令通过。"""
    unit = "T-REBIND"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit, "--json")
    assert run(root, *verify).returncode == EXIT_USAGE
    _write_cli_json(next((root / "product/reviews").glob(f"*-impl-review-{unit}")))
    old = f'"{sys.executable}" -c "exit(27)"'
    assert run(root, *verify, "--check-cmd", old).returncode == EXIT_GATE_FAIL
    new = _counted_check(root)
    digest = hashlib.sha256(old.encode()).hexdigest()
    rejected = run(root, *verify, "--check-cmd", new, "--rebind-check", "0" * 12, "typo")
    assert rejected.returncode != 0 and not (root / "check-invocations").exists()
    failed = run(root, *verify, "--check-cmd", new, "--rebind-check", digest[:12], "typo")
    assert failed.returncode == EXIT_GATE_FAIL, failed.stderr
    assert (root / "check-invocations").read_text().splitlines() == ["ran"]
    assert run(root, "finish", "--unit", unit).returncode == EXIT_GATE_FAIL
    (root / "check-fixed").touch()
    assert run(root, *verify, "--check-cmd", new).returncode == 0
    assert run(root, "finish", "--unit", unit).returncode == 0
    state = root / ".atlas/tasks/archive" / _month() / unit / "verify-check.json"
    checks = json.loads(state.read_text(encoding="utf-8"))["checks"]
    assert checks[0]["rebindings"] == [{"from": digest, "to": hashlib.sha256(new.encode()).hexdigest(),
                                        "reason": "typo"}]
    assert "explicit-check.py" not in state.read_text(encoding="utf-8")


def test_standalone_check_command_swap_keeps_failed_record(tmp_path: Path) -> None:
    """M406（issue #123）：直接暂存审查入口同判——换命令通过不写 `passed`，也不新开审查轮。"""
    from _platform import write_py_cli_shim

    unit = "T-DIRECT-SWAP"
    root = _verification_project(tmp_path, unit)
    command = _counted_check(root)
    fake_path = PKG_ROOT / "tests/fixtures/fake_review_cli.py"
    cli = write_py_cli_shim(root, "review_cli", fake_path.read_text(encoding="utf-8"))
    (root / "product/stack-profile.yaml").write_text(
        f"impl_review:\n  executor: cli\n  cli: {cli.as_posix()}\n  llm: local\n",
        encoding="utf-8")

    def review(check: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT.with_name("atlas_review.py")), "--root", str(root),
             "--unit", unit, "--staged", "--check-cmd", check, *args],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "FAKE_REVIEW_FILE": "src/a.ts"})

    failed = review(command)
    assert failed.returncode == EXIT_GATE_FAIL, failed.stdout + failed.stderr
    report_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    swapped = review(f'"{sys.executable}" -c "pass"', "--round", "2")
    assert swapped.returncode == EXIT_GATE_FAIL, swapped.stdout + swapped.stderr
    assert command not in swapped.stderr and hashlib.sha256(command.encode()).hexdigest()[:12] in swapped.stderr
    assert not (report_dir / "findings" / f"{unit}.r2.json").exists()
    state = json.loads((root / ".atlas/tasks" / unit / "verify-check.json").read_text(encoding="utf-8"))
    assert state["checks"][0]["status"] == "failed"

    (root / "check-fixed").touch()
    repaired = review(command, "--round", "2")
    assert repaired.returncode == 0, repaired.stdout + repaired.stderr
    assert run(root, "finish", "--unit", unit, "--json").returncode == 0


def test_standalone_staged_check_blocks_task_finish_and_can_recover(tmp_path: Path) -> None:
    from _platform import write_py_cli_shim
    from _support.guarded_continuation import WriteLock

    unit = "T-DIRECT-CHECK"
    root = _verification_project(tmp_path, unit)
    command = _counted_check(root)
    fake_path = PKG_ROOT / "tests/fixtures/fake_review_cli.py"
    cli = write_py_cli_shim(root, "review_cli", fake_path.read_text(encoding="utf-8"))
    (root / "product/stack-profile.yaml").write_text(
        f"impl_review:\n  executor: cli\n  cli: {cli.as_posix()}\n  llm: local\n",
        encoding="utf-8")

    def review(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT.with_name("atlas_review.py")), "--root", str(root),
             "--unit", unit, "--staged", "--check-cmd", command, *args],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "FAKE_REVIEW_FILE": "src/a.ts"})

    failed = review()
    assert failed.returncode == EXIT_GATE_FAIL, failed.stdout + failed.stderr
    report_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    assert json.loads((report_dir / "review.json").read_text(encoding="utf-8"))["status"] == "PASS"
    first = report_dir / "findings" / f"{unit}.r1.json"
    original = first.read_bytes()
    finish = ("finish", "--unit", unit, "--json")
    blocked = run(root, *finish)
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    assert json.loads(blocked.stdout)["paused_reason"] == "verify_command_failed"
    omitted = run(root, "verify", "--unit", unit, "--json")
    assert json.loads(omitted.stdout)["paused_reason"] == "verify_command_failed"

    (root / "check-fixed").touch()
    with WriteLock(root, holder="test-finish", unit=unit):
        concurrent = review("--round", "2")
    assert concurrent.returncode == EXIT_USAGE, concurrent.stdout + concurrent.stderr
    assert "test-finish" in concurrent.stderr
    assert (root / "check-invocations").read_text().splitlines() == ["ran"]
    assert not (report_dir / "findings" / f"{unit}.r2.json").exists()

    repaired = review("--round", "2")
    assert repaired.returncode == 0, repaired.stdout + repaired.stderr
    assert (root / "check-invocations").read_text().splitlines() == ["ran", "ran"]
    assert first.read_bytes() == original
    final = run(root, *finish)
    assert final.returncode == 0, final.stdout + final.stderr
    assert json.loads(final.stdout)["status"] == "completed"


def _active_range_project(tmp_path: Path, unit: str) -> Path:
    from _platform import write_py_cli_shim

    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "base")
    _staged_impl(root)
    (root / "src/range-context.ts").write_text("export const context = 1\n", encoding="utf-8")
    _commit_all(root, "real review range")
    _plan_and_dispatch(root, unit)
    (root / "src/a.ts").write_text("export const a = 2\n", encoding="utf-8")
    fake_path = PKG_ROOT / "tests/fixtures/fake_review_cli.py"
    cli = write_py_cli_shim(root, "review_cli", fake_path.read_text(encoding="utf-8"))
    (root / "product/stack-profile.yaml").write_text(
        f"impl_review:\n  executor: cli\n  cli: {cli.as_posix()}\n  llm: local\n",
        encoding="utf-8")
    return root


def _range_review(root: Path, unit: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT.with_name("atlas_review.py")), "--root", str(root),
         "--unit", unit, "--from", "HEAD~1", "--to", "HEAD", *args],
        capture_output=True, text=True, timeout=60,
        env={**os.environ, "FAKE_REVIEW_FILE": "src/a.ts"})


@pytest.mark.parametrize("staged_first", [True, False])
def test_range_check_blocks_unchanged_content_after_staging_then_recovers(
        tmp_path: Path, staged_first: bool) -> None:
    unit = "T-RANGE-CHECK"
    root = _active_range_project(tmp_path, unit)
    if staged_first:
        subprocess.run(["git", "add", "src/a.ts"], cwd=root, check=True)
    staged = subprocess.check_output(["git", "diff", "--cached", "--name-only"], cwd=root)
    assert bool(staged) is staged_first
    command = _counted_check(root)
    failed = _range_review(root, unit, "--check-cmd", command)
    assert failed.returncode == EXIT_GATE_FAIL, failed.stdout + failed.stderr
    review = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    report = json.loads((review / "review.json").read_text(encoding="utf-8"))
    assert report["status"] == "PASS" and report["review_scope"]["hash_source"] == "worktree"
    first_findings = review / "findings" / f"{unit}.r1.json"
    original_findings = first_findings.read_bytes()

    if not staged_first:
        subprocess.run(["git", "add", "src/a.ts"], cwd=root, check=True)
    finish = ("finish", "--unit", unit, "--json")
    blocked = run(root, *finish)
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    assert json.loads(blocked.stdout)["paused_reason"] == "verify_command_failed"
    advice = json.loads(run(root, "progress", "--unit", unit, "--json").stdout)["next_step"]
    assert advice["stage"] == "verify" and advice["command"] == "" and "--from/--to" in advice["summary"]

    omitted = _range_review(root, unit, "--round", "2")
    assert omitted.returncode == EXIT_GATE_FAIL, omitted.stdout + omitted.stderr
    assert not (review / "findings" / f"{unit}.r2.json").exists()
    assert json.loads(run(root, *finish).stdout)["paused_reason"] == "verify_command_failed"
    (root / "check-fixed").touch()
    recovered = _range_review(root, unit, "--round", "2", "--check-cmd", command)
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr
    assert (root / "check-invocations").read_text().splitlines() == ["ran", "ran"]
    assert first_findings.read_bytes() == original_findings
    done = run(root, *finish)
    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(done.stdout)["status"] == "completed"


def test_range_session_receipt_cannot_resume_without_the_failed_check(tmp_path: Path) -> None:
    unit = "T-RANGE-SESSION"
    root = _active_range_project(tmp_path, unit)
    (root / "product/stack-profile.yaml").write_text(
        "impl_review:\n  executor: session\n", encoding="utf-8")
    command = _counted_check(root)
    pending = _range_review(root, unit, "--check-cmd", command)
    assert pending.returncode == EXIT_USAGE and "PENDING" in pending.stdout
    review = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review)
    receipt = (review / "cli.json").read_bytes()
    subprocess.run(["git", "add", "src/a.ts"], cwd=root, check=True)

    omitted = _range_review(root, unit)
    assert omitted.returncode == EXIT_GATE_FAIL, omitted.stdout + omitted.stderr
    assert "--from/--to" in omitted.stderr and "--check-cmd" in omitted.stderr
    assert (review / "cli.json").read_bytes() == receipt
    assert not (review / "review.json").exists()

    (root / "check-fixed").touch()
    recovered = _range_review(root, unit, "--check-cmd", command)
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr
    assert json.loads((review / "review.json").read_text(encoding="utf-8"))["status"] == "PASS"
    assert (root / "check-invocations").read_text().splitlines() == ["ran", "ran"]
    assert run(root, "finish", "--unit", unit).returncode == 0


@pytest.mark.parametrize("fresh_range", [False, True])
def test_old_failed_range_report_cannot_be_reused_after_unreviewed_content_changes(
        tmp_path: Path, fresh_range: bool) -> None:
    from _support.workflow_finish import check_task_review_passed

    unit = "T-RANGE-LINK"
    root = _active_range_project(tmp_path, unit)
    subprocess.run(["git", "add", "src/a.ts"], cwd=root, check=True)
    failed = _range_review(root, unit, "--check-cmd", _counted_check(root))
    assert failed.returncode == EXIT_GATE_FAIL, failed.stdout + failed.stderr
    review = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    report = json.loads((review / "review.json").read_text(encoding="utf-8"))
    assert {entry["path"] for entry in report["review_scope"]["files"]} == {"src/a.ts"}
    (root / "src/range-context.ts").write_text("export const context = 2\n", encoding="utf-8")
    assert check_task_review_passed(root, unit)[0], "old report still matches its selected scope"

    finish = ("finish", "--unit", unit, "--json")
    blocked = run(root, *finish)
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    assert json.loads(blocked.stdout)["paused_reason"] == "verify_command_failed"
    if fresh_range:
        next_dir = review.parent / f"2099-01-01-impl-review-{unit}"
        fresh = _range_review(root, unit, "--out", str(next_dir))
        assert fresh.returncode == 0, fresh.stdout + fresh.stderr
        next_report = json.loads((next_dir / "review.json").read_text(encoding="utf-8"))
        assert next_report["review_scope"]["sha256"] == report["review_scope"]["sha256"]
    else:
        fresh = run(root, "verify", "--unit", unit, "--json", env={"FAKE_REVIEW_FILE": "src/a.ts"})
        assert fresh.returncode == 0, fresh.stdout + fresh.stderr
        assert not json.loads(fresh.stdout).get("idempotent")
        assert (review / "findings" / f"{unit}.r2.json").is_file()
    progress = run(root, "progress", "--unit", unit, "--json")
    assert json.loads(progress.stdout)["next_step"]["stage"] == "finish"
    assert run(root, *finish).returncode == 0


def test_verify_check_result_cannot_move_to_a_changed_staged_candidate(tmp_path: Path) -> None:
    unit = "T-CHECK-SCOPE"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit, "--json")
    command = root / "mutates-index.py"
    command.write_text(
        "from pathlib import Path\n"
        "import subprocess\n"
        "Path('src/a.ts').write_text('different candidate\\n')\n"
        "subprocess.run(['git', 'add', 'src/a.ts'], check=True)\n",
        encoding="utf-8")
    invalidated = run(root, *verify, "--check-cmd", f'"{sys.executable}" "{command}"')
    assert invalidated.returncode == EXIT_GATE_FAIL, invalidated.stdout + invalidated.stderr
    assert json.loads(invalidated.stdout)["paused_reason"] == "verify_command_failed"
    assert "检查期间候选发生变化" in invalidated.stderr
    assert (root / "src/a.ts").read_text() == "different candidate\n"

    for contents in ("different candidate\n", "export const a = 1\n", "new candidate\n"):
        (root / "src/a.ts").write_text(contents)
        subprocess.run(["git", "add", "src/a.ts"], cwd=root, check=True)
        result = run(root, *verify)
        expected = "no_review_report" if contents == "new candidate\n" else "verify_command_failed"
        assert json.loads(result.stdout)["paused_reason"] == expected, result.stderr
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir)
    fresh = run(root, *verify)
    assert fresh.returncode == 0, fresh.stdout + fresh.stderr
    progress = run(root, "progress", "--unit", unit, "--json")
    assert json.loads(progress.stdout)["next_step"]["stage"] == "finish"
    assert run(root, "finish", "--unit", unit).returncode == 0


def test_verify_json_reports_pending_invalid_critical_and_fresh_pass(tmp_path: Path) -> None:
    unit = "T-REVIEW-CAUSE"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit, "--json")
    pending = run(root, *verify)
    assert pending.returncode == EXIT_USAGE, pending.stdout + pending.stderr
    assert json.loads(pending.stdout)["paused_reason"] == "no_review_report"
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    cli = review_dir / "cli.json"
    _write_cli_json(review_dir)
    valid = json.loads(cli.read_text(encoding="utf-8"))
    invalid_reports = [
        "{",
        json.dumps({**valid, "focus_questions": {}}),
        json.dumps({**valid, "comments": [12]}),
        json.dumps({**valid, "manifest": {"coverage": {
            **valid["manifest"]["coverage"], "completed": [{"path": "src/missing.ts"}],
        }}}),
    ]
    for invalid in invalid_reports:
        cli.write_text(invalid, encoding="utf-8")
        result = run(root, *verify)
        assert result.returncode == EXIT_USAGE, result.stdout + result.stderr
        assert json.loads(result.stdout)["paused_reason"] == "review_artifact_incomplete"
        assert not (review_dir / "review.json").exists()
    critical = {**valid, "comments": [{
        "path": "src/a.ts", "start_line": 1, "severity": "critical",
        "category": "security", "content": "Synthetic blocking critical",
    }]}
    cli.write_text(json.dumps(critical), encoding="utf-8")
    result = run(root, *verify)
    assert result.returncode == EXIT_GATE_FAIL, result.stdout + result.stderr
    assert json.loads(result.stdout)["paused_reason"] == "blocking_critical"
    assert json.loads((review_dir / "review.json").read_text(encoding="utf-8"))["status"] == "FAIL"

    next_round = run(root, *verify)
    assert next_round.returncode == EXIT_USAGE, next_round.stdout + next_round.stderr
    assert json.loads(next_round.stdout)["paused_reason"] == "no_review_report", next_round.stderr
    cli.write_text(json.dumps(valid), encoding="utf-8")
    passed = run(root, *verify)
    assert passed.returncode == 0, passed.stdout + passed.stderr
    assert json.loads(passed.stdout)["status"] == "ok"
    assert "idempotent" not in json.loads(passed.stdout)
    assert "cli_review_convert" in passed.stderr


def test_verify_json_reports_executor_error_without_critical(tmp_path: Path) -> None:
    from _platform import write_py_cli_shim

    unit = "T-REVIEW-EXECUTOR"
    root = _verification_project(tmp_path, unit)
    cli = write_py_cli_shim(root, "review_cli", (
        "import os, sys\n"
        "from pathlib import Path\n"
        "if '--preview' in sys.argv:\n"
        "    print('Will review 1')\n"
        "    sys.exit(0)\n"
        "print('fake executor logs')\n"
        "if not os.environ.get('TEST_VERIFY_EXECUTOR_FIXED'):\n"
        "    sys.exit(7)\n"
        "output = Path(sys.argv[sys.argv.index('--output') + 1])\n"
        "output.write_bytes(Path('reviewer-fixture/cli.json').read_bytes())\n"))
    fixture = root / "reviewer-fixture"
    fixture.mkdir()
    _write_cli_json(fixture)
    (root / "product/stack-profile.yaml").write_text(
        f"impl_review:\n  executor: cli\n  cli: {cli.as_posix()}\n  llm: local\n",
        encoding="utf-8")

    failure = run(root, "verify", "--unit", unit, "--json")
    assert failure.returncode == EXIT_USAGE, failure.stdout + failure.stderr
    assert json.loads(failure.stdout)["paused_reason"] == "review_executor_error"
    assert "fake executor logs" in failure.stderr
    assert not list((root / "product/reviews").glob("*/review.json"))
    recovered = run(root, "verify", "--unit", unit, "--json",
                    env={"TEST_VERIFY_EXECUTOR_FIXED": "1"})
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr
    assert json.loads(recovered.stdout)["status"] == "ok"


def test_verify_executor_must_write_fresh_receipt_for_each_round(tmp_path: Path) -> None:
    from _platform import write_py_cli_shim

    unit = "T-FRESH-REVIEW"
    root = _verification_project(tmp_path, unit)
    fake_path = PKG_ROOT / "tests/fixtures/fake_review_cli.py"
    cli = write_py_cli_shim(root, "review_cli", fake_path.read_text(encoding="utf-8"))
    (root / "product/stack-profile.yaml").write_text(
        f"impl_review:\n  executor: cli\n  cli: {cli.as_posix()}\n  llm: local\n",
        encoding="utf-8")
    verify = ("verify", "--unit", unit, "--json")
    env = {"FAKE_REVIEW_FILE": "src/a.ts"}
    first = run(root, *verify, env=env)
    assert first.returncode == 0, first.stdout + first.stderr
    assert json.loads(first.stdout)["status"] == "ok"
    review = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    round_one = review / "findings" / f"{unit}.r1.json"
    round_two = review / "findings" / f"{unit}.r2.json"
    unchanged = {p: p.read_bytes() for p in (review / "cli.json", review / "review.json", round_one)}

    omitted = run(root, *verify, "--round", "2", env={**env, "FAKE_SKIP_REVIEW_OUTPUT": "1"})
    assert omitted.returncode == EXIT_USAGE, omitted.stdout + omitted.stderr
    assert json.loads(omitted.stdout)["paused_reason"] == "review_executor_error"
    assert "fake reviewer omitted output" in omitted.stderr
    assert not round_two.exists()
    assert {p: p.read_bytes() for p in unchanged} == unchanged

    # A freshly written receipt can be byte-identical when the reviewed candidate is unchanged.
    repaired = run(root, *verify, "--round", "2", env=env)
    assert repaired.returncode == 0, repaired.stdout + repaired.stderr
    assert json.loads(repaired.stdout)["status"] == "ok"
    assert json.loads(round_two.read_text(encoding="utf-8"))["status"] == "PASS"
    assert round_one.read_bytes() == unchanged[round_one]
    assert (review / "cli.json").read_bytes() == unchanged[review / "cli.json"]


def test_verify_worktree_drift_pauses_before_review(tmp_path: Path) -> None:
    """A1：暂存后继续改同一文件 ⇒ verify 停在 worktree_dirty（不计 charged），不烧审查。"""
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root, "base")
    (root / "src").mkdir()
    (root / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    _plan_and_dispatch(root, "T-WD")
    subprocess.run(["git", "add", "src/a.ts"], cwd=str(root), check=True)
    (root / "src" / "a.ts").write_text("export const a = 2\n", encoding="utf-8")

    p = run(root, "verify", "--unit", "T-WD")
    assert p.returncode == 2, p.stdout + p.stderr
    assert "src/a.ts" in p.stderr and "git add" in p.stderr
    rows, bad = load_attempts(root / ".atlas" / "tasks", "T-WD")
    assert bad == 0 and rows[-1]["cause"] == "worktree_dirty"
    assert rows[-1]["charged"] is False


def test_change_set_rename_skips_bare_old_path_and_worktree_clean(tmp_path: Path) -> None:
    """N-1：`-z` rename 的裸原路径不参与 XY 解析；已暂存改名不算漂移。"""
    from _support import change_set

    root = _git_repo(tmp_path)
    (root / "old.txt").write_text("x\n", encoding="utf-8")
    _commit_all(root, "base")
    subprocess.run(["git", "mv", "old.txt", "new.txt"], cwd=str(root), check=True)

    entries = change_set.status_entries(root)
    assert entries == [("R ", "new.txt")]
    assert sorted(change_set.staged_files(root)) == ["new.txt", "old.txt"]
    scope = change_set.scope_paths(root, "T-RN")
    assert scope == ["new.txt", "old.txt"]
    mod = _wf_mod()
    assert mod._worktree_drift(root, scope) == []


def test_change_set_symlink_sentinel_not_silent(tmp_path: Path) -> None:
    """M-1：symlink 记 `symlink:<target>` 哨兵并显式列入 skipped_unsupported。"""
    from _support import change_set

    root = _git_repo(tmp_path)
    (root / "target.txt").write_text("x\n", encoding="utf-8")
    (root / "link.txt").symlink_to("target.txt")

    files, skipped = change_set.digest(root, ["link.txt"])
    assert files[0]["sha256"] == "symlink:target.txt"
    assert skipped == ["link.txt"]


def test_finish_rejects_review_worktree_stale(tmp_path: Path) -> None:
    """B：审查后工作树又改过（索引未变）⇒ finish 以 review_worktree_stale 拒绝。"""
    root = make_clean_project(_git_repo(tmp_path))
    (root / "src").mkdir()
    (root / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    _plan_and_dispatch(root, "T-STALE")
    subprocess.run(["git", "add", "src/a.ts"], cwd=str(root), check=True)

    p1 = run(root, "verify", "--unit", "T-STALE")
    assert p1.returncode == 2, p1.stdout + p1.stderr
    r_dir = root / "product" / "reviews" / f"{date.today().isoformat()}-impl-review-T-STALE"
    _write_cli_json(r_dir)

    p2 = run(root, "verify", "--unit", "T-STALE")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    review = json.loads((r_dir / "review.json").read_text(encoding="utf-8"))
    stale = review["worktree_staleness"]
    assert stale["computed_at"] and len(stale["sha256"]) == 64
    assert [item["path"] for item in stale["files"]] == ["src/a.ts"]

    # 索引不动，只改工作树：内容锚仍一致，陈旧锚必须拦下
    (root / "src" / "a.ts").write_text("export const a = 2\n", encoding="utf-8")
    step = json.loads(run(root, "progress", "--unit", "T-STALE", "--json").stdout)["next_step"]
    assert step["stage"] == "verify" and "暂存" in step["summary"], step
    p3 = run(root, "finish", "--unit", "T-STALE")
    assert p3.returncode == 1, p3.stdout + p3.stderr
    assert "审后未暂存编辑" in p3.stderr and "重新审查" in p3.stderr


def test_finish_diagnoses_committed_content(tmp_path: Path) -> None:
    """issue #127：先提交再收口——报错指明受审内容已提交到 HEAD（与「内容已变」区分）。"""
    unit = "T-COMMIT"
    root = _verification_project(tmp_path, unit)
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir)
    assert run(root, *verify).returncode == 0

    subprocess.run(["git", "commit", "-qm", "commit reviewed"], cwd=str(root), check=True)
    assert json.loads(run(root, "progress", "--unit", unit, "--json").stdout)["next_step"]["stage"] == "verify"
    blocked = run(root, "finish", "--unit", unit)
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    assert "已提交到 HEAD" in blocked.stderr and "留在暂存区" in blocked.stderr, blocked.stderr
    assert "worktree_staleness" not in blocked.stderr

    subprocess.run(["git", "reset", "--soft", "HEAD~1"], cwd=str(root), check=True)
    recovered = run(root, "finish", "--unit", unit)
    assert recovered.returncode == 0, recovered.stdout + recovered.stderr


def test_finish_diagnoses_partially_committed_content(tmp_path: Path) -> None:
    """issue #127：只提交部分受审文件——报「受审文件已不在暂存面」并列出路径（scope_stale），
    不报含糊的「工作树又发生变化」。"""
    unit = "T-PARTIAL"
    root = _verification_project(tmp_path, unit)
    _staged_impl(root, "b.ts")
    verify = ("verify", "--unit", unit)
    assert run(root, *verify).returncode == EXIT_USAGE
    review_dir = next((root / "product/reviews").glob(f"*-impl-review-{unit}"))
    _write_cli_json(review_dir, paths=["src/a.ts", "src/b.ts"])
    assert run(root, *verify).returncode == 0

    subprocess.run(["git", "commit", "-qm", "commit a only", "--", "src/a.ts"],
                   cwd=str(root), check=True)
    assert json.loads(run(root, "progress", "--unit", unit, "--json").stdout)["next_step"]["stage"] == "verify"
    blocked = run(root, "finish", "--unit", unit, "--json")
    assert blocked.returncode == EXIT_GATE_FAIL, blocked.stdout + blocked.stderr
    result = json.loads(blocked.stdout)
    assert result["paused_reason"] == "scope_stale", result
    assert "不在暂存面" in blocked.stderr and "src/a.ts" in blocked.stderr, blocked.stderr
    assert "worktree_staleness" not in blocked.stderr


@pytest.mark.parametrize("body", ['{"status": "PA', "[]", '{"ok": true}'])
def test_review_artifact_incomplete_has_distinct_cause(tmp_path: Path, body: str) -> None:
    """半截/非对象/缺 status 的 review.json 不得伪装成正常审查结论。"""
    from _support.workflow_finish import check_task_review_passed

    r_dir = tmp_path / "product" / "reviews" / "2026-12-02-impl-review-T-INC"
    r_dir.mkdir(parents=True)
    (r_dir / "review.json").write_text(body, encoding="utf-8")
    passed, why, cause = check_task_review_passed(tmp_path, "T-INC")
    assert not passed
    assert cause == "review_artifact_incomplete"
    assert "产物不完整" in why and "需重跑" in why


# ─────────────────── 尝试次数档位（2026-12-09，RFC-20261209-01 D） ───────────────────


def test_verify_json_stdout_stays_parseable_with_test_hint(tmp_path: Path, monkeypatch,
                                                           capsys) -> None:
    """`--json` 的 stdout 必须始终是单行合法 JSON——项目测试提示只能走 stderr。

    变异钉：把 `project_tests_hint` 的打印从 stderr 改回 stdout ⇒ 本测试红
    （`json.loads` 抛 JSONDecodeError）。这是 RFC-20261220-02 收窄版落地时
    实际踩到的回归：提示行混进 stdout，把 `--json` 消费方（含既有三处钉子）打红。
    """
    import importlib.util
    root = make_clean_project(_git_repo(tmp_path))
    _plan_and_dispatch(root, "T-JH")
    _staged_impl(root)
    # 造一份有命令的适配器快照，确保提示行一定会出
    snap = root / ".adapter-out" / "tests"
    snap.mkdir(parents=True, exist_ok=True)
    (snap / "web.json").write_text(
        json.dumps({"category": "tests",
                    "items": [{"location": "src/a.test.ts",
                               "run_command": "npx vitest run"}]}),
        encoding="utf-8")
    spec = importlib.util.spec_from_file_location(
        "atlas_workflow_hint_json", Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    real_run = subprocess.run
    fake = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
    monkeypatch.setattr(
        mod.subprocess, "run",
        lambda argv, *a, **k: fake if any("atlas_review.py" in str(x) for x in argv)
        else real_run(argv, *a, **k))
    monkeypatch.setattr(mod, "check_task_review_passed",
                        lambda root, unit, **k: (True, str(root / "review"), None))
    ns = argparse.Namespace(unit="T-JH", dry_run=False, json=True, check_cmd=None,
                            resolves=None, round=None, staged=True)
    assert mod.cmd_verify(ns, root) == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)          # ← 混进提示行就抛 JSONDecodeError
    assert payload["status"] == "ok"
    assert "项目测试" in captured.err, "提示行必须走 stderr"


def test_verify_and_finish_point_group_id_at_member_cards(tmp_path: Path) -> None:
    """verify / finish 只认卡 id；传组号要指名组内卡号，而不是只报「任务卡不存在」。"""
    root = make_clean_project(tmp_path)
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    req = make_split_root(root, item_ids=("R-01", "R-02"))
    write_split(req, [("G1", "R-01", "—", "A AC-HOME-001"), ("G2", "R-02", "—", "B")])
    run(root, "plan", "--unit", "T-77", "--requirement", "product/requirements/demo-req")
    subprocess.run(["git", "add", "src/a.ts"], cwd=str(root), check=True)

    p = run(root, "verify", "--unit", "T-77")
    assert p.returncode != 0, p.stdout + p.stderr
    assert "任务组标识" in p.stderr, p.stderr
    assert "T-77-01" in p.stderr and "T-77-02" in p.stderr, p.stderr

    f = run(root, "finish", "--unit", "T-77")
    assert f.returncode == 2, f.stdout + f.stderr
    assert "任务组标识" in f.stderr, f.stderr
    assert "T-77-01" in f.stderr, f.stderr


# ── 合并后快检（RFC-20261227-01 件 1；2026-12-27）──────────────────────────────

_CHECK_STUB = (
    "import json, sys\n"
    "fail = {fail!r}\n"
    "rows = [{{\"status\": \"FAIL\", \"name\": \"stub-door\", \"detail\": \"stub red\"}}] if fail else []\n"
    "print(json.dumps({{\"ok\": not fail, \"rows\": rows}}))\n"
    "sys.exit(1 if fail else 0)\n"
)


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(cwd), check=True,
                          capture_output=True, text=True).stdout.strip()


def _bare_repo(path: Path) -> Path:
    """最小 git 仓（不装配 Atlas）——只验撤销提示的分档判定。"""
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(path, "config", "user.email", "t@example.com")
    _git(path, "config", "user.name", "T")
    (path / "base.txt").write_text("base\n", encoding="utf-8")
    _git(path, "add", "base.txt")
    _git(path, "commit", "-q", "-m", "base")
    return path


def _commit(path: Path, name: str, text: str, msg: str) -> None:
    (path / name).write_text(text, encoding="utf-8")
    _git(path, "add", name)
    _git(path, "commit", "-q", "-m", msg)


def _write_check(path: Path, *, fail: bool = False, sleep: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if sleep:
        path.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
        return
    path.write_text(_CHECK_STUB.format(fail=fail), encoding="utf-8")


def _wt_project(tmp_path: Path, *, check_fails: bool) -> Path:
    """装配态最小仓：`.atlas/scripts/` 下有 refresh 与 atlas_check 两份桩。"""
    root = make_clean_project(tmp_path / "repo")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / ".atlas" / "scripts").mkdir(parents=True, exist_ok=True)
    (root / ".atlas" / "scripts" / "refresh_structure.py").write_text(
        "import sys\nsys.exit(0)\n", encoding="utf-8")
    (root / ".atlas" / "config.yaml").write_text("workflow: {}\n", encoding="utf-8")
    _write_check(root / ".atlas" / "scripts" / "atlas_check.py", fail=check_fails)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    return root


def test_post_merge_hint_true_merge_uses_minus_m_one(tmp_path: Path) -> None:
    r = _bare_repo(tmp_path / "r")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "s.txt", "s\n", "s1")
    _git(r, "checkout", "-q", "main")
    _commit(r, "m.txt", "m\n", "m1")                  # 主干与分支各自前进 ⇒ 合并必为真合并
    from _support import post_merge_check as pmc
    st = pmc.pre_merge_state(r, "side")
    _git(r, "merge", "-q", "--no-edit", "side")
    head = _git(r, "rev-parse", "HEAD")
    hint = pmc.revert_hint(r, st)
    assert hint["case"] == "merge", hint
    assert hint["hint"] == f"git revert -m 1 {head}", hint


def test_post_merge_hint_fast_forward_without_merges_uses_range(tmp_path: Path) -> None:
    r = _bare_repo(tmp_path / "r")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "s.txt", "s1\n", "s1")
    _commit(r, "s.txt", "s1\ns2\n", "s2")
    _git(r, "checkout", "-q", "main")
    from _support import post_merge_check as pmc
    st = pmc.pre_merge_state(r, "side")
    _git(r, "merge", "-q", "--no-edit", "side")
    head = _git(r, "rev-parse", "HEAD")
    hint = pmc.revert_hint(r, st)
    assert hint["case"] == "ff", hint
    assert hint["hint"] == f"git revert {st['pre']}..{head}", hint


def test_post_merge_hint_fast_forward_onto_merge_commit_gives_no_command(tmp_path: Path) -> None:
    """M422（RFC-20261227-01 件 1）：分支先合过主干再合回：主干快进到一个本身是合并提交的 HEAD——按父数判会撤错方向。"""
    r = _bare_repo(tmp_path / "r")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "s.txt", "s\n", "s1")
    _git(r, "checkout", "-q", "main")
    _commit(r, "m.txt", "m\n", "m1")
    _git(r, "checkout", "-q", "side")
    _git(r, "merge", "-q", "--no-edit", "main")
    _git(r, "checkout", "-q", "main")
    from _support import post_merge_check as pmc
    st = pmc.pre_merge_state(r, "side")
    _git(r, "merge", "-q", "--no-edit", "side")
    assert _git(r, "rev-parse", "HEAD") == st["tip"]
    hint = pmc.revert_hint(r, st)
    assert hint["case"] == "manual", hint
    assert hint["hint"] is None, hint
    assert "合并提交" in hint["message"], hint


def test_post_merge_hint_fast_forward_with_merge_in_range_gives_no_command(tmp_path: Path) -> None:
    """M420（RFC-20261227-01 件 1）：快进到普通提交、但区间里有更早的合并提交：实测 range revert 会先撤一半再报错。"""
    r = _bare_repo(tmp_path / "r")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "s.txt", "s1\n", "s1")
    _git(r, "checkout", "-q", "-b", "other")
    _commit(r, "o.txt", "o\n", "o1")
    _git(r, "checkout", "-q", "side")
    _commit(r, "s.txt", "s1\ns1b\n", "s1b")
    _git(r, "merge", "-q", "--no-edit", "other")
    _commit(r, "s.txt", "s1\ns1b\ns2\n", "s2")
    _git(r, "checkout", "-q", "main")
    from _support import post_merge_check as pmc
    st = pmc.pre_merge_state(r, "side")
    _git(r, "merge", "-q", "--no-edit", "side")
    hint = pmc.revert_hint(r, st)
    assert hint["case"] == "manual", hint
    assert hint["hint"] is None, hint


def test_post_merge_hint_rerun_after_merge_is_noop(tmp_path: Path) -> None:
    """M421（RFC-20261227-01 件 1）：对已并入的分支重跑 merge：git 报 Already up to date 仍退出 0，不得给出指向无关提交的撤销命令。"""
    r = _bare_repo(tmp_path / "r")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "s.txt", "s\n", "s1")
    _git(r, "checkout", "-q", "main")
    _git(r, "merge", "-q", "--no-edit", "side")
    _commit(r, "m.txt", "m\n", "m1")
    from _support import post_merge_check as pmc
    st = pmc.pre_merge_state(r, "side")
    _git(r, "merge", "-q", "--no-edit", "side")
    hint = pmc.revert_hint(r, st)
    assert hint["case"] == "noop", hint
    assert hint["hint"] is None, hint
    assert "主干未变化" in hint["message"], hint


def test_post_merge_hint_foreign_merge_head_gives_no_command(tmp_path: Path) -> None:
    r = _bare_repo(tmp_path / "r")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "s.txt", "s\n", "s1")
    _git(r, "checkout", "-q", "-b", "other")
    _commit(r, "o.txt", "o\n", "o1")
    _git(r, "checkout", "-q", "main")
    _commit(r, "m.txt", "m\n", "m1")
    from _support import post_merge_check as pmc
    # 模拟「重跑 merge 把别人的半截合并提交掉」之后的现场：主干已前进，MERGE_HEAD 指向别的分支
    hint = pmc.revert_hint(r, {"pre": _git(r, "rev-parse", "HEAD~1"),
                               "tip": _git(r, "rev-parse", "side"),
                               "merge_head": _git(r, "rev-parse", "other")})
    assert hint["case"] == "foreign_merge", hint
    assert hint["hint"] is None, hint
    assert "先处理" in hint["message"], hint


def test_post_merge_state_reports_pending_merge_head(tmp_path: Path) -> None:
    r = _bare_repo(tmp_path / "r")
    _commit(r, "idx.txt", "base\n", "idx")
    _git(r, "checkout", "-q", "-b", "side")
    _commit(r, "idx.txt", "side\n", "side-idx")
    _git(r, "checkout", "-q", "main")
    _commit(r, "idx.txt", "main\n", "main-idx")
    p = subprocess.run(["git", "merge", "-q", "--no-edit", "side"], cwd=str(r),
                       capture_output=True, text=True)
    assert p.returncode != 0, p.stdout + p.stderr
    from _support import post_merge_check as pmc
    st = pmc.pre_merge_state(r, "side")
    assert st["merge_head"] == st["tip"], st
    assert st["pre"] != st["tip"], st


def test_post_merge_check_prefers_assembled_copy(tmp_path: Path) -> None:
    from _support import post_merge_check as pmc
    root = tmp_path / "proj"
    root.mkdir()
    _write_check(root / ".atlas" / "scripts" / "atlas_check.py", fail=True)
    _write_check(tmp_path / "src" / "atlas_check.py", fail=False)
    res = pmc.run_check(root, tmp_path / "src")
    assert res["status"] == "FAIL", res
    assert [f["name"] for f in res["fails"]] == ["stub-door"], res


def test_post_merge_check_falls_back_to_source_and_reports_unavailable(tmp_path: Path) -> None:
    from _support import post_merge_check as pmc
    root = tmp_path / "proj"
    root.mkdir()
    _write_check(tmp_path / "src" / "atlas_check.py", fail=False)
    assert pmc.run_check(root, tmp_path / "src")["status"] == "ok"
    assert pmc.run_check(root, tmp_path / "nowhere")["status"] == "unavailable"


def test_post_merge_check_timeout_is_fail_and_reaps_process_group(tmp_path: Path) -> None:
    from _support import post_merge_check as pmc
    root = tmp_path / "proj"
    root.mkdir()
    _write_check(root / ".atlas" / "scripts" / "atlas_check.py", sleep=True)
    res = pmc.run_check(root, tmp_path / "nowhere", timeout=1)
    assert res["status"] == "FAIL", res
    assert "timeout" in res["detail"], res


def test_worktree_merge_post_check_red_exits_gate_fail_with_revert_hint(tmp_path: Path) -> None:
    """M419（RFC-20261227-01 件 1）：摘掉合并后快检调用 ⇒ 本用例必红（断言「已合并 wt-a」）。"""
    root = _wt_project(tmp_path, check_fails=False)
    _write_cond_check(root, tmp_path / "calls-a.log", {"new.txt": ("stub-door", "stub red")})
    _commit_paths(root, ".atlas/scripts/atlas_check.py", msg="cond stub")
    wt = tmp_path / "wt-a"
    p = run(root, "worktree", "init", "--name", "a", "--path", str(wt))
    assert p.returncode == 0, p.stdout + p.stderr
    _commit(root, "main.txt", "m\n", "main moves")
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    p2 = run(root, "worktree", "merge", "--name", "a")
    assert p2.returncode == 1, p2.stdout + p2.stderr
    assert "合并后快检：FAIL" in p2.stdout, p2.stdout
    assert "git revert -m 1" in p2.stdout, p2.stdout
    assert (root / "new.txt").is_file(), "合并已发生，快检红不回滚"


def test_worktree_merge_json_reports_post_check(tmp_path: Path) -> None:
    root = _wt_project(tmp_path, check_fails=False)
    _write_cond_check(root, tmp_path / "calls-j.log", {"new.txt": ("stub-door", "stub red")})
    _commit_paths(root, ".atlas/scripts/atlas_check.py", msg="cond stub")
    wt = tmp_path / "wt-a"
    run(root, "worktree", "init", "--name", "a", "--path", str(wt))
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    p = run(root, "worktree", "merge", "--name", "a", "--json")
    assert p.returncode == 1, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    assert payload["status"] == "merged", payload
    assert payload["post_merge_check"]["status"] == "FAIL", payload
    assert payload["post_merge_check"]["revert_hint"]["case"] == "ff", payload
    assert payload["post_merge_check"]["revert_hint"]["hint"].startswith("git revert "), payload


def test_worktree_merge_post_check_ok_and_no_check_skip(tmp_path: Path) -> None:
    root = _wt_project(tmp_path, check_fails=False)
    wt = tmp_path / "wt-a"
    run(root, "worktree", "init", "--name", "a", "--path", str(wt))
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    p = run(root, "worktree", "merge", "--name", "a")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "合并后快检：ok" in p.stdout, p.stdout

    wt_b = tmp_path / "wt-b"
    run(root, "worktree", "init", "--name", "b", "--path", str(wt_b))
    _write_check(root / ".atlas" / "scripts" / "atlas_check.py", fail=True)
    _commit(wt_b, "new2.txt", "hi2\n", "wt-b change")
    p3 = run(root, "worktree", "merge", "--name", "b", "--no-check")
    assert p3.returncode == 0, p3.stdout + p3.stderr
    assert "已跳过合并后快检" in p3.stdout, p3.stdout
    assert (root / "new2.txt").is_file()


def test_worktree_init_and_merge_smoke(tmp_path: Path) -> None:
    """2026-12-24 并行 worktree 试点 F1/F2/F3：init（建树+拷装配）与 merge 合回。"""
    root = make_clean_project(tmp_path / "repo")
    subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=str(root), check=True)
    (root / ".atlas" / "scripts").mkdir(parents=True, exist_ok=True)
    (root / ".atlas" / "scripts" / "refresh_structure.py").write_text(
        "import sys\nsys.exit(0)\n", encoding="utf-8")
    (root / ".atlas" / "config.yaml").write_text("workflow: {}\n", encoding="utf-8")
    _write_check(root / ".atlas" / "scripts" / "atlas_check.py")
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(root), check=True)
    # 未入库装配件（.atlas/* 被 ignore 的那类）→ 只有 init 的拷贝能带过去
    (root / ".atlas" / "untracked-note.txt").write_text("asm\n", encoding="utf-8")

    wt = tmp_path / "wt-a"
    p = run(root, "worktree", "init", "--name", "a", "--path", str(wt))
    assert p.returncode == 0, p.stdout + p.stderr
    assert (wt / ".atlas" / "untracked-note.txt").is_file(), "未入库装配件没拷过去（F1）"
    assert "refresh rc=0" in p.stdout, p.stdout
    assert "wt-a" in subprocess.run(
        ["git", "branch", "--list", "wt-a"], cwd=str(root),
        capture_output=True, text=True).stdout

    (wt / "new.txt").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "new.txt"], cwd=str(wt), check=True)
    subprocess.run(["git", "commit", "-q", "-m", "wt-a change"], cwd=str(wt), check=True)
    p2 = run(root, "worktree", "merge", "--name", "a")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert (root / "new.txt").is_file()
    assert "合并后快检：ok" in p2.stdout, p2.stdout


def test_run_only_dispatches_cards_planned_for_this_requirement(tmp_path: Path) -> None:
    root = make_clean_project(_git_repo(tmp_path))
    other = make_split_root(root, slug="alpha")
    current = make_split_root(root, slug="beta")
    write_split(current, [("G1", "R-01", "—", "A"), ("G2", "R-02", "—", "B")])
    assert run(root, "plan", "--unit", "RUN-03", "--requirement",
               other.relative_to(root).as_posix()).returncode == 0
    assert run(root, "dispatch", "--unit", "RUN-03").returncode == 0
    prior = root / ".atlas/tasks/RUN-03/dispatch.md"
    prior.write_bytes(b"manual handoff")
    paused = run(root, "run", "--unit", "RUN", "--requirement", current.relative_to(root).as_posix())
    assert "派工单：.atlas/tasks/RUN-01/dispatch.md" in paused.stdout
    assert prior.read_bytes() == b"manual handoff"
    ambiguous = run(root, "dispatch", "--unit", "RUN")
    assert ambiguous.returncode == EXIT_USAGE and "requirement_root" in ambiguous.stderr


def test_archive_does_not_treat_a_personal_solution_note_as_member_metadata(tmp_path: Path) -> None:
    root = make_clean_project(_git_repo(tmp_path))
    _plan_and_dispatch(root, "LOCAL")
    card = root / ".atlas/tasks/LOCAL"
    (card / "solution.md").write_bytes(b"user notes")
    task = json.loads((card / "task.json").read_text(encoding="utf-8"))
    task["status"] = "completed"
    (card / "task.json").write_text(json.dumps(task), encoding="utf-8")
    before = {p.name: p.read_bytes() for p in card.glob("*.jsonl")}
    result = run(root, "archive", "--unit", "LOCAL")
    assert result.returncode == 0, result.stderr
    dest = card.parent / "archive" / _month() / "LOCAL"
    assert {p.name: p.read_bytes() for p in dest.glob("*.jsonl")} == before


# ── RFC-20261230-01 子案 C（issue #159）：合并后快检基线归因 + 归档账本暂存提醒 ──


def _write_cond_check(root: Path, calls_file: Path, markers: dict[str, tuple[str, str]]) -> None:
    """条件快检桩：主树存在 marker 文件才产出对应 FAIL 行；每次调用往 calls_file 追加一行。"""
    src = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "args = sys.argv\n"
        f"calls = Path({str(calls_file)!r})\n"
        "try:\n"
        "    calls.parent.mkdir(parents=True, exist_ok=True)\n"
        "    with calls.open('a', encoding='utf-8') as fh:\n"
        "        fh.write('call\\n')\n"
        "except OSError:\n"
        "    pass\n"
        "root = Path(args[args.index('--root') + 1]) if '--root' in args else Path('.')\n"
        f"markers = {markers!r}\n"
        "rows = [{'status': 'FAIL', 'name': name, 'detail': detail}\n"
        "        for marker, (name, detail) in markers.items() if (root / marker).exists()]\n"
        "print(json.dumps({'ok': not rows, 'rows': rows}))\n"
        "sys.exit(1 if rows else 0)\n"
    )
    (root / ".atlas" / "scripts").mkdir(parents=True, exist_ok=True)
    (root / ".atlas" / "scripts" / "atlas_check.py").write_text(src, encoding="utf-8")


def _commit_paths(root: Path, *paths: str, msg: str = "stub") -> None:
    subprocess.run(["git", "add", *paths], cwd=str(root), check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.name=Atlas Test", "-c", "user.email=atlas-test@example.invalid",
                    "commit", "-qm", msg], cwd=str(root), check=True, capture_output=True)


def _calls_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else 0


def test_worktree_merge_pre_existing_failures_exit_zero_without_revert(tmp_path: Path) -> None:
    """M435（RFC-20261230-01 子案 C，issue #159）：合并前后完全一致的存量失败不算本次合并引入
    ⇒ 退出 0、列出存量但不给撤销合并建议（落刀变异：去掉纯存量抑制判据即红）。"""
    from _support import post_merge_check as pmc

    root = _wt_project(tmp_path, check_fails=True)
    wt = tmp_path / "wt-a"
    assert run(root, "worktree", "init", "--name", "a", "--path", str(wt)).returncode == 0
    _commit(root, "main.txt", "m\n", "main moves")
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    p = run(root, "worktree", "merge", "--name", "a")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "合并后快检：ok" in p.stdout, p.stdout
    assert "撤销本次合并：git revert" not in p.stdout, p.stdout
    assert "存量 FAIL stub-door stub red" in p.stdout, p.stdout
    sub = tmp_path / "b"
    root2 = _wt_project(sub, check_fails=True)
    wt2 = sub / "wt-b"
    assert run(root2, "worktree", "init", "--name", "b", "--path", str(wt2)).returncode == 0
    _commit(wt2, "new2.txt", "hi2\n", "wt-b change")
    pj = run(root2, "worktree", "merge", "--name", "b", "--json")
    assert pj.returncode == 0, pj.stdout + pj.stderr
    payload = json.loads(pj.stdout)
    check = payload.get("post_merge_check") or {}
    assert check.get("status") == "ok", payload
    assert check.get("pre_existing_fails") == [{"name": "stub-door", "detail": "stub red"}], payload
    assert (check.get("revert_hint") or {}).get("hint") is None, payload
    attr = getattr(pmc, "attribute_baseline", None)
    assert callable(attr), "缺 attribute_baseline"
    post = {"status": "FAIL", "fails": [{"name": "stub-door", "detail": "stub red"}],
            "detail": "exit=1", "rows_parsed": True}
    r = attr(post, dict(post))
    assert r["status"] == "ok" and r["introduced_fails"] == [], r
    assert r["pre_existing_fails"] == post["fails"], r


def test_worktree_merge_runs_pre_and_post_check_and_no_check_skips_both(tmp_path: Path) -> None:
    """合并前采一次基线快检 + 合并后再跑一次（共 2 次）；--no-check 两次都不跑。"""
    root = _wt_project(tmp_path, check_fails=False)
    calls = tmp_path / "calls.log"
    _write_cond_check(root, calls, {})
    _commit_paths(root, ".atlas/scripts/atlas_check.py", msg="cond stub")
    wt = tmp_path / "wt-a"
    assert run(root, "worktree", "init", "--name", "a", "--path", str(wt)).returncode == 0
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    before = _calls_count(calls)
    p = run(root, "worktree", "merge", "--name", "a")
    assert p.returncode == 0, p.stdout + p.stderr
    assert _calls_count(calls) - before == 2, "合并前基线 + 合并后快检应各跑一次"
    wt_b = tmp_path / "wt-b"
    assert run(root, "worktree", "init", "--name", "b", "--path", str(wt_b)).returncode == 0
    _commit(wt_b, "new2.txt", "hi2\n", "wt-b change")
    before2 = _calls_count(calls)
    p2 = run(root, "worktree", "merge", "--name", "b", "--no-check")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert "已跳过合并后快检" in p2.stdout, p2.stdout
    assert _calls_count(calls) - before2 == 0, "--no-check 不应跑基线也不应跑合后快检"


def test_worktree_merge_mixed_preexisting_and_new_failures_only_reverts_for_new(tmp_path: Path) -> None:
    """M436（RFC-20261230-01 子案 C）：pre 有 old-door、post 在 old-door 之外新增 new-door ⇒
    仍判 FAIL + 给 revert 建议，但 introduced_fails 恰为 new-door、pre_existing_fails 恰为 old-door。"""
    from _support import post_merge_check as pmc

    markers = {"old-marker": ("old-door", "old err"), "new.txt": ("new-door", "new err")}
    root = _wt_project(tmp_path, check_fails=False)
    _write_cond_check(root, tmp_path / "calls-mix.log", markers)
    _commit_paths(root, ".atlas/scripts/atlas_check.py", msg="cond stub")
    _commit(root, "old-marker", "o\n", "old marker")
    wt = tmp_path / "wt-a"
    assert run(root, "worktree", "init", "--name", "a", "--path", str(wt)).returncode == 0
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    p = run(root, "worktree", "merge", "--name", "a")
    assert p.returncode == 1, p.stdout + p.stderr
    assert "合并后快检：FAIL" in p.stdout and "撤销本次合并：git revert" in p.stdout, p.stdout
    assert "  FAIL new-door new err" in p.stdout, p.stdout
    assert "存量 FAIL old-door old err" in p.stdout, p.stdout
    assert p.stdout.count("old-door") == 1, p.stdout
    sub = tmp_path / "json"
    root2 = _wt_project(sub, check_fails=False)
    _write_cond_check(root2, sub / "calls-mix2.log", markers)
    _commit_paths(root2, ".atlas/scripts/atlas_check.py", msg="cond stub")
    _commit(root2, "old-marker", "o\n", "old marker")
    wt2 = sub / "wt-a"
    assert run(root2, "worktree", "init", "--name", "a", "--path", str(wt2)).returncode == 0
    _commit(wt2, "new.txt", "hi\n", "wt-a change")
    pj = run(root2, "worktree", "merge", "--name", "a", "--json")
    assert pj.returncode == 1, pj.stdout + pj.stderr
    check = (json.loads(pj.stdout).get("post_merge_check") or {})
    assert check.get("introduced_fails") == [{"name": "new-door", "detail": "new err"}], check
    assert check.get("pre_existing_fails") == [{"name": "old-door", "detail": "old err"}], check
    attr = getattr(pmc, "attribute_baseline", None)
    assert callable(attr), "缺 attribute_baseline"
    f_old = {"name": "old-door", "detail": "old err"}
    pre = {"status": "FAIL", "fails": [f_old], "detail": "exit=1", "rows_parsed": True}
    post = {"status": "FAIL", "fails": [f_old], "detail": "exit=2", "rows_parsed": True}
    r = attr(post, pre)
    assert r["status"] == "FAIL" and r["introduced_fails"] == [], r
    assert r["pre_existing_fails"] == [f_old], r
    rendered = "\n".join(pmc.render_text({**r, "revert_hint": {"hint": "git revert x"}}))
    assert rendered.count("old-door") == 1, rendered
    r2 = attr({"status": "FAIL", "fails": [], "detail": "exit=2", "rows_parsed": True}, pre)
    assert r2["status"] == "FAIL", r2
    assert attr({"status": "FAIL", "fails": [f_old], "detail": "exit=1"},
                {"status": "FAIL", "rows_parsed": False})["status"] == "FAIL"


@pytest.mark.parametrize("pre_check", [
    {"status": "FAIL", "fails": [], "detail": "timeout=1800s（进程组已清理）", "rows_parsed": False},
    {"status": "unavailable", "fails": [], "rows_parsed": False,
     "detail": "未找到 atlas_check.py（装配副本与运行脚本同目录都没有）"},
    {"status": "FAIL", "fails": [], "rows_parsed": False, "detail": "exit=2（输出不是 JSON，按退出码判）"},
], ids=["timeout", "unavailable", "non_json"])
def test_worktree_merge_baseline_untrusted_keeps_fail_and_revert(tmp_path: Path, monkeypatch, capsys,
                                                                 pre_check: dict) -> None:
    """基线不可信（unavailable / 非 JSON / 超时）⇒ fail-closed 维持 FAIL + 原撤销提示；pre 绿 post 红守恒。"""
    import argparse
    from _support import post_merge_check as pmc_mod

    root = _wt_project(tmp_path, check_fails=False)
    _write_cond_check(root, tmp_path / "calls-c4.log", {"new.txt": ("new-door", "new err")})
    _commit_paths(root, ".atlas/scripts/atlas_check.py", msg="cond stub")
    wt = tmp_path / "wt-a"
    assert run(root, "worktree", "init", "--name", "a", "--path", str(wt)).returncode == 0
    _commit(wt, "new.txt", "hi\n", "wt-a change")
    mod = _wf_mod()
    seq = iter([
        dict(pre_check),
        {"status": "FAIL", "fails": [{"name": "new-door", "detail": "new err"}],
         "detail": "exit=1", "rows_parsed": True},
    ])
    monkeypatch.setattr(pmc_mod, "run_check", lambda *a, **k: next(seq))
    ns = argparse.Namespace(action="merge", name="a", path=None, json=True,
                            dry_run=False, no_check=False)
    rc = mod.cmd_worktree(ns, root)
    out, _err = capsys.readouterr()
    payload = json.loads(out)
    check = payload.get("post_merge_check") or {}
    assert rc == 1, payload
    assert check.get("status") == "FAIL", payload
    assert (check.get("revert_hint") or {}).get("hint"), payload
    assert check.get("introduced_fails") == [{"name": "new-door", "detail": "new err"}], payload
    assert check.get("pre_existing_fails") == [], payload


def test_archive_json_and_finish_json_expose_git_add_reminder(tmp_path: Path) -> None:
    """归档后未暂存/未跟踪账本文件 ⇒ archive/finish 给出 `git add --` 提醒（不自动暂存）。"""
    import importlib

    root = _git_repo(tmp_path)
    make_clean_project(root)
    uid = "T-ARC"
    t = root / ".atlas" / "tasks" / uid
    t.mkdir(parents=True)
    (t / "task.json").write_text(json.dumps({
        "id": uid, "title": "归档测试", "status": "completed", "depends_on": [], "acs": []}),
        encoding="utf-8")
    (t / "prd.md").write_text("# card\n", encoding="utf-8")
    _commit_paths(root, ".atlas/tasks", "product", msg="card")
    (t / "notes.txt").write_text("n\n", encoding="utf-8")
    p = run(root, "archive", "--unit", uid, "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    items = [i for i in payload["archived"] if i["id"] == uid]
    assert items, payload
    rel_dir = items[0]["path"]
    rel_posix = str(rel_dir).replace("\\", "/")
    rem = items[0].get("git_add_reminder")
    assert isinstance(rem, dict), items[0]
    assert rem.get("path") == rel_posix, rem
    assert rem.get("command") == f'git add -- "{rel_posix}"', rem
    assert any(f.endswith("notes.txt") for f in rem.get("files", [])), rem

    uid2 = "T-ARC2"
    t2 = root / ".atlas" / "tasks" / uid2
    t2.mkdir(parents=True)
    (t2 / "task.json").write_text(json.dumps({
        "id": uid2, "title": "归档测试2", "status": "completed", "depends_on": [], "acs": []}),
        encoding="utf-8")
    (t2 / "prd.md").write_text("# card2\n", encoding="utf-8")
    _commit_paths(root, ".atlas/tasks", msg="card2")
    (t2 / "notes2.txt").write_text("n\n", encoding="utf-8")
    pt = run(root, "archive", "--unit", uid2)
    assert pt.returncode == 0, pt.stdout + pt.stderr
    assert "git add --" in pt.stdout, pt.stdout

    wf_mod = importlib.import_module("_support.workflow_finish")
    reminder_fn = getattr(wf_mod, "archive_index_reminder", None)
    assert callable(reminder_fn), "缺 archive_index_reminder"
    subprocess.run(["git", "add", "--", rel_dir], cwd=str(root), check=True)
    assert reminder_fn(root.resolve(), rel_dir) is None
    assert reminder_fn(root.resolve(), ".atlas/tasks/no-such-dir") is None
    sp_rel = ".atlas/tasks/archive/2026-12/中文 卡"
    sp_dir = root / sp_rel
    sp_dir.mkdir(parents=True)
    (sp_dir / "笔记 一.txt").write_text("x\n", encoding="utf-8")
    rem_sp = reminder_fn(root.resolve(), sp_rel)
    assert isinstance(rem_sp, dict), rem_sp
    assert rem_sp.get("command") == f'git add -- "{sp_rel}"', rem_sp
    assert f"{sp_rel}/笔记 一.txt" in rem_sp.get("files", []), rem_sp


def test_finish_json_exposes_git_add_reminder_on_stderr_only(tmp_path: Path) -> None:
    """finish --json：提醒写 archived.git_add_reminder 与 stderr WARN，stdout 仍是纯 JSON。"""
    root = _git_repo(tmp_path)
    make_clean_project(root)
    unit = "T-FIN"
    _plan_and_dispatch(root, unit)
    _write_pass_review(root, unit)
    _commit_all(root, "init card")
    p = run(root, "finish", "--unit", unit, "--json")
    assert p.returncode == 0, p.stdout + p.stderr
    payload = json.loads(p.stdout)
    rem = (payload.get("archived") or {}).get("git_add_reminder")
    assert isinstance(rem, dict) and "git add --" in str(rem.get("command")), payload.get("archived")
    assert "WARN" in p.stderr and "git add --" in p.stderr, p.stderr


def test_finish_bad_delta_stays_active_until_fixed(tmp_path: Path) -> None:
    """M476：末卡确认稿损坏时不归档，真实写回只能在修复后发生。"""
    root = make_clean_project(_git_repo(tmp_path))
    _commit_all(root)
    _plan_and_dispatch(root, "T-PRE")
    card = root / ".atlas/tasks/T-PRE"
    meta = json.loads((card / "task.json").read_bytes())
    doc = root / meta["requirement_root"] / REQUIREMENT_DOC_FILE
    original = doc.read_text(encoding="utf-8")
    for bad, reason in [(original.split("## 按域变更 delta")[0], "delta_parse_failed"),
                        (original.replace("**affected_domains**：", "**affected_domains**：demo"),
                         "change_package_incomplete")]:
        doc.write_text(bad, encoding="utf-8")
        p = run(root, "finish", "--unit", "T-PRE", "--json", "--force")
        assert p.returncode == 1 and json.loads(p.stdout)["status"] == "paused", p.stdout + p.stderr
        assert reason in p.stderr and "fact_writeback_conflict" in p.stdout
        assert json.loads((card / "task.json").read_bytes()) == meta
        assert not list((card.parent / "archive").glob("*/T-PRE"))
        assert not (doc.parent / "apply-attempts.jsonl").exists()
    doc.write_text(original, encoding="utf-8")
    subprocess.run(["git", "add", "--", str(doc)], cwd=root, check=True)
    p = run(root, "finish", "--unit", "T-PRE", "--json", "--force")
    assert p.returncode == 0 and json.loads(p.stdout)["delivery"]["requirement"] == "closed", p.stdout + p.stderr
    assert not card.exists() and "**状态**：已收口" in doc.read_text(encoding="utf-8")


def test_finish_prechecks_change_merge_before_archive_and_verify_detects_archived(tmp_path: Path, monkeypatch) -> None:
    """M449（RFC-20261231-01 子案 F / #174）：
    1) 末卡变更节点 base/requirement.md 未暂存时，finish 在归档前拦截并返回 uncharged exit 2
       (`bug_backflow_unstaged`)，卡仍在活跃目录且 status 未改 `completed`；
    2) 对已归档卡运行 verify，直扫 archive 并给出准确状态与重试指引（不含误导性「任务卡不存在」）。"""
    from _support import workflow_finish as wf
    from _support.workflow_finish import finish_task, FinishError

    root = _git_repo(tmp_path)
    make_clean_project(root)
    base_dir = root / "product" / "requirements" / "demo"
    base_dir.mkdir(parents=True, exist_ok=True)
    (base_dir / "requirement.md").write_text(
        "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n\n原始需求。\n", encoding="utf-8")
    (base_dir / "items.md").write_text("| ID | 原文 |\n|---|---|\n| R-01 | 原始 |\n", encoding="utf-8")
    chg_rel = "product/requirements/demo/changes/CHG-20261231-01"
    chg_dir = root / chg_rel
    (chg_dir / "work").mkdir(parents=True, exist_ok=True)
    (chg_dir / "requirement.md").write_text(
        "# 变更\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已确认\n"
        "**affected_domains**：\n**affects_global_fact**：否\n"
        "**fact_snapshot**：如下\n\n## 按域变更 delta\n\n无\n",
        encoding="utf-8")
    (chg_dir / "items.md").write_text("# items\n", encoding="utf-8")
    (chg_dir / "work" / "变更请求.md").write_text("# req\n", encoding="utf-8")
    unit = "T-CHG-1"
    task_dir = root / ".atlas" / "tasks" / unit
    task_dir.mkdir(parents=True, exist_ok=True)
    task = {"id": unit, "status": "in_progress", "requirement_root": chg_rel, "paths": ["src/a.py"]}
    (task_dir / "task.json").write_text(json.dumps(task, ensure_ascii=False), encoding="utf-8")
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
    _commit_all(root, "init change card")
    # 写入裸 marker 到 base/requirement.md 但不暂存 ⇒ base_merge_unstaged
    (base_dir / "requirement.md").write_text(
        "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n\n已合并说明。\n\n"
        "<!-- atlas:merged-change:CHG-20261231-01 -->\n", encoding="utf-8")
    _write_pass_review(root, unit)
    monkeypatch.setattr(wf, "validate_backflow", lambda *a, **kw: {
        "applicable": False, "findings": [], "warnings": [], "cause": "", "artifacts": {},
    })
    with pytest.raises(FinishError) as exc_info:
        finish_task(root, task, force=True)
    assert exc_info.value.cause == "bug_backflow_unstaged", exc_info.value
    assert task_dir.is_dir(), "预检失败不应移动卡目录"
    assert json.loads((task_dir / "task.json").read_text(encoding="utf-8"))["status"] == "in_progress"
    assert not list((root / ".atlas" / "tasks" / "archive").rglob(f"{unit}/task.json"))

    # 已归档卡执行 verify ⇒ 直扫归档区给出准确指引
    arch_dir = root / ".atlas" / "tasks" / "archive" / "2026-12" / "T-ARCH"
    arch_dir.mkdir(parents=True, exist_ok=True)
    (arch_dir / "task.json").write_text(json.dumps({"id": "T-ARCH", "status": "completed"}), encoding="utf-8")
    vp = run(root, "verify", "--unit", "T-ARCH")
    assert vp.returncode == 2
    assert "已归档于" in vp.stderr and "atlas workflow finish --unit T-ARCH" in vp.stderr, vp.stderr
    assert "任务卡不存在" not in vp.stderr


def test_verify_archived_completed_card_guides_atlas_change(tmp_path: Path) -> None:
    """M450（RFC-20261231-02 子案 A / #175；RFC-20261231-05 子案 A / #183 #184）：归档 `completed` 卡
    `verify` 保持 rc=2、`no_task_card` 与原 `finish` 重试指引；单仓合格活跃根输出裸 slug#R-NN 的
    完整 `atlas change`/`atlas bug` 预览模板且经真实 CLI 预览 rc=0 落点正确零写盘；跨仓指针或
    `跨仓子需求` 类型只输出父仓 `change`/`bug` 预览模板且经真实父仓 CLI 预览 rc=0；候选/归档/非规范
    路径/链接别名/已删节点/损坏 meta 不给可执行本地命令且不回显脏值；非 `completed` 不提示。"""
    import shlex

    def fill(template: str, req: str, num: str, report: str) -> list[str]:
        s = (template.replace("#R-NN", "#R-01").replace("YYYYMMDD-NN", num)
             .replace("<prod|integration|test>", "test").replace("<path>", report)
             .replace("<父REQ-id>", req))
        return shlex.split(s)

    root = _git_repo(tmp_path)
    make_clean_project(root)
    reqs = root / "product" / "requirements"
    for slug, kind, status in (
        ("demo", "初始需求", "已收口"), ("cand", "初始需求", "候选"),
        ("nostatus", "初始需求", ""), ("xc", "跨仓子需求", "已收口"),
    ):
        d = reqs / slug
        d.mkdir(parents=True, exist_ok=True)
        st_line = f"**状态**：{status}\n" if status else ""
        (d / "requirement.md").write_text(
            f"# {slug}\n\n**类型**：{kind}\n{st_line}", encoding="utf-8")
        (d / "items.md").write_text(
            "| ID | 原文 |\n|---|---|\n| R-01 | x |\n", encoding="utf-8")
    chg_dir = reqs / "demo" / "changes" / "CHG-20261231-01"
    chg_dir.mkdir(parents=True, exist_ok=True)
    (chg_dir / "requirement.md").write_text(
        "# C\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已收口\n", encoding="utf-8")
    arch_base = reqs / "archive" / "2026-12" / "archbase"
    arch_base.mkdir(parents=True, exist_ok=True)
    (arch_base / "requirement.md").write_text(
        "# A\n\n**类型**：初始需求\n**状态**：已收口\n", encoding="utf-8")
    try:
        os.symlink("demo", reqs / "alias", target_is_directory=True)
        os.symlink("loop", reqs / "loop", target_is_directory=True)
    except OSError:
        pass

    arch_root = root / ".atlas" / "tasks" / "archive" / "2026-12"
    cases = [
        ("T-DONE", "product/requirements/demo/changes/CHG-20261231-01", None, "local"),
        ("T-BASE", "product/requirements/demo", None, "local"),
        ("T-SOL-PTR", "product/requirements/gone-member", {"solution": "sol-1", "requirement": "REQ-777"}, "solution"),
        ("T-SOL-BOTH", "product/requirements/xc", {"solution": "sol-1"}, "solution"),
        ("T-SOL", "product/requirements/xc", None, "solution"),
        ("T-SOL-DEMO", "product/requirements/demo", {"solution": "sol-demo"}, "solution"),
        ("T-CAND", "product/requirements/cand", None, "none"),
        ("T-NOSTATUS", "product/requirements/nostatus", None, "none"),
        ("T-ARCHBASE", "product/requirements/archbase", None, "none"),
        ("T-DIRTY", "product/requirements/demo; rm -rf /", None, "none"),
        ("T-DOT", "./product/requirements/demo", None, "none"),
        ("T-DOUBLES", "product//requirements/demo", None, "none"),
        ("T-TRAIL", "product/requirements/demo/", None, "none"),
        ("T-ABS", str(reqs / "demo"), None, "none"),
        ("T-ALIAS", "product/requirements/alias", None, "none"),
        ("T-LOOP", "product/requirements/loop", None, "none"),
        ("T-GONE", "product/requirements/demo/changes/CHG-20990101-99", None, "none"),
        ("T-META-BAD", "product/requirements/demo", "broken", "none"),
        ("T-SOL-WS", "product/requirements/demo", {"solution": "   "}, "none"),
        ("T-OPEN", "product/requirements/demo", None, "open"),
    ]
    for uid, rroot, m, _ in cases:
        d = arch_root / uid
        d.mkdir(parents=True, exist_ok=True)
        payload = {"id": uid, "status": "in_progress" if _ == "open" else "completed",
                   "requirement_root": rroot}
        if m is not None:
            payload["meta"] = m
        (d / "task.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    null_meta_dir = arch_root / "T-META-NULL"
    null_meta_dir.mkdir(parents=True, exist_ok=True)
    (null_meta_dir / "task.json").write_text(json.dumps(
        {"id": "T-META-NULL", "status": "completed",
         "requirement_root": "product/requirements/demo", "meta": None}), encoding="utf-8")
    p_null_meta = run(root, "verify", "--unit", "T-META-NULL")
    assert p_null_meta.returncode == 2 and "atlas change --unit " not in p_null_meta.stderr
    assert "atlas bug --unit " not in p_null_meta.stderr and "--requirement" not in p_null_meta.stderr

    report_file = root / "报告 草稿.md"
    report_file.write_text("变更说明。\n", encoding="utf-8")
    for uid, _rroot, _m, expect in cases:
        p = run(root, "verify", "--unit", uid)
        assert p.returncode == 2 and "Traceback" not in p.stderr, (uid, p.stderr)
        assert "已归档于" in p.stderr and f"atlas workflow finish --unit {uid}" in p.stderr
        local_change = "atlas change --unit " in p.stderr
        local_bug = "atlas bug --unit " in p.stderr
        if expect == "local":
            assert local_change and local_bug and "--requirement demo#R-NN" in p.stderr
            assert "product/requirements/demo#" not in p.stderr
        elif expect == "solution":
            assert not local_change and not local_bug
            assert "atlas solution requirement create" not in p.stderr
            assert "sol-1" not in p.stderr and "REQ-777" not in p.stderr and "sol-demo" not in p.stderr
            assert "父仓根目录" in p.stderr and "--dry-run" in p.stderr and "--apply" in p.stderr
            assert "atlas solution requirement change " in p.stderr and "atlas solution requirement bug " in p.stderr
        else:
            assert not local_change and not local_bug, (uid, p.stderr)
            assert "--requirement" not in p.stderr
            assert "rm -rf" not in p.stderr and "alias" not in p.stderr and "product//" not in p.stderr

    # 反例：带目录前缀的关联需求仍被真实增量入口拒绝。
    bad = subprocess.run(
        [sys.executable, str(SCRIPT.parent / "atlas_change.py"), "--root", str(root),
         "--unit", "CHG-20261231-91", "--requirement", "product/requirements/demo#R-01",
         "--report", str(report_file), "--stage", "test", "--dry-run"],
        cwd=root, capture_output=True, text=True)
    assert bad.returncode == 2

    # 从真实提示提取命令，仅替换占位参数后交给真实 CLI 预览。
    stderr_local = run(root, "verify", "--unit", "T-BASE").stderr
    for cli, sub, prefix in (("atlas_change.py", "change", "CHG-"), ("atlas_bug.py", "bug", "BUG-")):
        m = re.search(rf"`(atlas {sub} [^`]+)`", stderr_local)
        assert m is not None, stderr_local
        argv = fill(m.group(1), "", "20261231-91", str(report_file))[2:]
        p = subprocess.run([sys.executable, str(SCRIPT.parent / cli), "--root", str(root), *argv],
                           cwd=root, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        body = json.loads(p.stdout)
        container = "changes" if sub == "change" else "bugs"
        assert body["status"] == "preview"
        assert body["requirement_root"] == f"product/requirements/demo/{container}/{prefix}20261231-91"
        assert not (root / body["requirement_root"]).exists()

    # 归档卡的 --json / --dry-run 契约保持。
    pj = run(root, "verify", "--unit", "T-SOL-PTR", "--json", "--dry-run")
    assert pj.returncode == 2 and json.loads(pj.stdout)["paused_reason"] == "no_task_card"
    assert "atlas solution requirement change " in pj.stderr
    assert not list((root / ".atlas" / "tasks" / "archive" / "2026-12" / "T-SOL-PTR").glob("attempts*"))

    # 自定义资产根同样取根目录短名。
    (tmp_path / "custom").mkdir()
    croot = _git_repo(tmp_path / "custom")
    (croot / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: custom-assets\n", encoding="utf-8")
    cd = croot / "custom-assets" / "requirements" / "cdemo"
    cd.mkdir(parents=True)
    (cd / "requirement.md").write_text("# C\n\n**类型**：初始需求\n**状态**：已收口\n", encoding="utf-8")
    (cd / "items.md").write_text("| ID | 原文 |\n|---|---|\n| R-01 | x |\n", encoding="utf-8")
    ca = croot / ".atlas" / "tasks" / "archive" / "2026-12" / "T-CUSTOM"
    ca.mkdir(parents=True)
    (ca / "task.json").write_text(json.dumps(
        {"id": "T-CUSTOM", "status": "completed", "requirement_root": "custom-assets/requirements/cdemo"}),
        encoding="utf-8")
    pc = run(croot, "verify", "--unit", "T-CUSTOM")
    assert pc.returncode == 2 and "--requirement cdemo#R-NN" in pc.stderr

    # 真实合法父仓：从 T-SOL-PTR 提示提取命令，在父仓根执行预览。
    sroot = tmp_path / "sol-root"
    (sroot / "product" / "facts").mkdir(parents=True)
    (sroot / "product" / "facts" / "solution-facts.md").write_text(
        "# solution\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n| AC-SOLUTION-001 | G | R-1 |\n",
        encoding="utf-8")
    (sroot / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    (sroot / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: sol-x\nmode: federated\n"
        "definition:\n  domain: solution\n  path: product/facts/solution-facts.md\n"
        "acceptance_cutover: 2027-03-31\nmin_atlas: 0.4.0\ncontracts: []\n"
        "members:\n  - name: web\n    path: web\n    assets: member\n    kind: frontend\n"
        "requirements:\n  - id: REQ-777\n    member: web\n    task_slug: req-777-web\n"
        "    acs: AC-SOLUTION-001\n    requirement_root: product/requirements/req-777-web\n",
        encoding="utf-8")
    preq = sroot / "product" / "requirements" / "REQ-777"
    preq.mkdir(parents=True)
    (preq / "requirement.md").write_text(
        "# P\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    (preq / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | — | — | x |\n", encoding="utf-8")
    (sroot / "parent report.md").write_text("父仓增量说明。\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=sroot, check=True)
    sscript = SCRIPT.parent / "atlas_solution.py"
    stderr_sol = run(root, "verify", "--unit", "T-SOL-PTR").stderr
    for sub, num in (("change", "20261231-95"), ("bug", "20261231-95")):
        m = re.search(rf"`(atlas solution requirement {sub} [^`]+)`", stderr_sol)
        assert m is not None, stderr_sol
        argv = fill(m.group(1), "REQ-777", num, "parent report.md")[2:]
        p = subprocess.run([sys.executable, str(sscript), *argv], cwd=sroot, capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        container = "changes" if sub == "change" else "bugs"
        node_id = f"CHG-{num}" if sub == "change" else f"BUG-{num}"
        assert f"product/requirements/REQ-777/{container}/{node_id}" in p.stdout
        assert not (sroot / "product" / "requirements" / "REQ-777" / container / node_id).exists()
    assert not list(sroot.rglob("changes")) and not list(sroot.rglob("bugs"))


def test_requirement_from_file_strips_duplicate_header(tmp_path: Path) -> None:
    """M451（RFC-20261231-02 子案 B / #176；RFC-20261231-05 子案 B / #185）：`--from-file`（含 UTF-8 BOM）传入自带前导 H1、
    固定头碰撞键（含交错在非碰撞键之后的 `**状态**`）与围栏/深处示例时，产出仅保留单个 H1 与
    单个 `**状态**`/`**类型**`、原地保留非碰撞键，stderr 打印剥离键值 INFO 且 `--json` 保持 5 键；
    `render_requirement_doc` 碰撞 `fact_snapshot` 时整段剥离映射行且遇空行即停。"""
    from _support.workflow_plan import render_requirement_doc, strip_fences

    root = _git_repo(tmp_path)
    make_clean_project(root)
    draft = root / "draft.md"
    draft.write_bytes(
        "\ufeff# 草稿标题\n\n"
        "**类型**：需求变更\n"
        "**affected_domains**：auth\n"
        "**状态**：已确认\n\n"
        "正文第一条要求。\n\n"
        "```markdown\n# 围栏标题\n**状态**：已确认\n```\n\n"
        "后文示例：**状态**：草稿\n".encode("utf-8")
    )
    proc = run(root, "requirement", "--slug", "hdr-demo", "--from-file", str(draft), "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert set(payload.keys()) == {"status", "slug", "requirement_root", "items", "written"}
    assert "INFO（首部归一化）" in proc.stderr and "已确认" in proc.stderr and "草稿标题" in proc.stderr
    doc = (root / payload["requirement_root"] / "requirement.md").read_text(encoding="utf-8")
    stripped_doc = strip_fences(doc)
    assert len([ln for ln in stripped_doc.splitlines() if re.match(r"^# ", ln)]) == 1, doc
    assert len([ln for ln in stripped_doc.splitlines() if re.match(r"^\*\*类型\*\*：", ln)]) == 1, doc
    assert "**类型**：初始需求" in stripped_doc, doc
    assert len([ln for ln in stripped_doc.splitlines() if re.match(r"^\*\*状态\*\*：", ln)]) == 1, doc
    assert "**状态**：候选" in stripped_doc, doc
    assert "**affected_domains**：auth" in stripped_doc, doc
    assert "# 围栏标题" in doc and "后文示例：**状态**：草稿" in doc, doc

    rendered = render_requirement_doc(
        kind="初始需求", status="候选", title="新标题",
        extra_fields={"fact_snapshot": "如下\ndemo：new sha256:" + "1" * 64},
        body="# 旧标题\n**fact_snapshot**：如下\nold：x sha256:" + "0" * 64 + "\n\n真正文第一行。\n",
    )
    assert rendered.count("**fact_snapshot**：") == 1, rendered
    assert "old：x sha256:" not in rendered and "真正文第一行。" in rendered, rendered
    assert len([ln for ln in rendered.splitlines() if re.match(r"^# ", ln)]) == 1, rendered
    # 未传入 fact_snapshot 碰撞键时保留草稿原样
    kept = render_requirement_doc(
        kind="初始需求", status="候选", title="新标题",
        body="**fact_snapshot**：如下\ndemo：keep sha256:" + "2" * 64 + "\n\n正文。\n",
    )
    assert "demo：keep sha256:" in kept, kept
    # 围栏起始块不剥离
    fenced = render_requirement_doc(
        kind="初始需求", status="候选", title="新标题",
        body="```md\n# 示例\n**状态**：已确认\n```\n",
    )
    assert "```md\n# 示例\n**状态**：已确认\n```" in fenced, fenced

    # RFC-20261231-05 子案 B / #185：前导 fact_snapshot 完整映射行不占条目号，确认稿保留快照。
    from _support.workflow_plan import (
        PlanError as WfPlanError, create_requirement_root, extract_requirement_entries,
    )
    sha_a = "a" * 64
    sha_b = "B" * 64
    prod_line = f"domain-a：custom facts/domain a-facts.md @ e454ab6 sha256:{sha_b}"
    draft_b = root / "draft-snapshot.md"
    draft_b.write_bytes((
        "\ufeff# 快照草稿\n**affected_domains**：domain-a\n**fact_snapshot**：如下\n"
        f"{prod_line}\n__global__：sha256:{sha_a}\n\n正文需求一。\n正文需求二：保留。\n"
    ).encode("utf-8"))
    pb = run(root, "requirement", "--slug", "fs-multi", "--from-file", str(draft_b), "--json")
    assert pb.returncode == 0, pb.stdout + pb.stderr
    assert json.loads(pb.stdout)["items"] == 2
    fb = root / json.loads(pb.stdout)["requirement_root"]
    items_text = (fb / "items.md").read_text(encoding="utf-8")
    assert "| R-01 | — | — | 正文需求一。 |" in items_text
    assert "| R-02 | — | — | 正文需求二：保留。 |" in items_text
    assert "条目总数：2" in items_text and "sha256:" not in items_text
    doc_b = (fb / "requirement.md").read_text(encoding="utf-8")
    assert doc_b.count("# 快照草稿") == 1, doc_b
    assert prod_line in doc_b and "sha256:" + sha_a in doc_b and "**affected_domains**：domain-a" in doc_b

    short_draft = f"\ufeff**fact_snapshot**：\n  domain-a：sha256:{sha_a}\n\n正文需求描述一行。"
    assert extract_requirement_entries(short_draft) == extract_requirement_entries(
        short_draft.removeprefix("\ufeff")) == [
        {"page": "—", "section": "—", "text": "正文需求描述一行。", "id": "R-01"}]
    pr = run(root, "requirement", "--slug", "fs-text", "--text", short_draft, "--json")
    assert pr.returncode == 0 and json.loads(pr.stdout)["items"] == 1

    # 停止边界：空行/键/标题/围栏后的同形行保留，非快照值不开启映射，正文深处示例不动。
    boundary_cases = [
        (f"**fact_snapshot**：如下\n__global__: sha256:{sha_a}\n\nkeep-a：sha256:{sha_a}\n", 1, "keep-a：sha256:" + sha_a),
        (f"**fact_snapshot**：如下\n说明：普通正文句\n", 1, "说明：普通正文句"),
        (f"**fact_snapshot**：无\ndomain-a：sha256:{sha_a}\n", 1, f"domain-a：sha256:{sha_a}"),
        (f"**fact_snapshot**：\n## 小节\ndomain-a：sha256:{sha_a}\n", 1, f"domain-a：sha256:{sha_a}"),
        (f"正文先写。\n**fact_snapshot**：如下\ndomain-a：sha256:{sha_a}\n", 2, f"domain-a：sha256:{sha_a}"),
        (f"**fact_snapshot**：\n```\n", 0, ""),
        (f"#\t标题\n**fact_snapshot**：\n  domain-a：sha256:{sha_a}\n\n正文。", 1, "正文。"),
        (f"**fact_snapshot**：\n  domain-a ： sha256:{sha_a}\n\n正文。", 1, "正文。"),
    ]
    for src, expected_n, must_keep in boundary_cases:
        if expected_n == 0:
            with pytest.raises(WfPlanError):
                extract_requirement_entries(src)
            continue
        got = extract_requirement_entries(src)
        assert len(got) == expected_n, (src, got)
        if must_keep:
            assert must_keep in [item["text"] for item in got], (src, got)

    with pytest.raises(WfPlanError):
        create_requirement_root(root, "fs-only", text=f"**fact_snapshot**：\n  domain-a：sha256:{sha_a}\n")
    assert not (root / "product" / "requirements" / "fs-only").exists()
    assert create_requirement_root(
        root, "fs-zero", text=f"**fact_snapshot**：\n  domain-a：sha256:{sha_a}\n",
        allow_empty_items=True, dry_run=True)["items"] == 0


def test_root_requirement_type_comment_explains_base_identity() -> None:
    """issue #182：`render_requirement_doc` 对 `初始需求` 附加自明 HTML 注释澄清根需求 base 身份，
    不改变 `read_requirement_fields` / 枚举闭集，且不影响增量节点类型。"""
    from _support.workflow_plan import render_requirement_doc

    root_doc = render_requirement_doc(kind="初始需求", status="候选", title="根需求", body="内容")
    assert "**类型**：初始需求" in root_doc and "**状态**：候选" in root_doc
    assert "根需求（base）唯一事实身份" in root_doc and "请勿手工改写枚举" in root_doc
    chg_doc = render_requirement_doc(kind="需求变更", status="候选", title="变更", body="内容")
    assert "根需求（base）唯一事实身份" not in chg_doc


# ── RFC-20261231-03 子案 H / P5：单卡显式 AC 声明（认领 AC / 参照 AC，M463–M465）──

DECLARED_FACTS = (
    "# 域 aaa-bbb\n\n| AC ID | 验收断言 |\n|---|---|\n"
    "| AC-AAA-001 | 登录失败不得继续 |\n"
    "| AC-AAA-002 | 登录超时提示 |\n"
)


def _declared_project(root: Path) -> Path:
    root = make_clean_project(root)
    (root / "product" / "facts" / "aaa-bbb-facts.md").write_text(
        DECLARED_FACTS, encoding="utf-8")
    return root


def _declared_req(root: Path, metadata_lines: list[str], body_lines: list[str], *,
                  slug: str = "demo-req") -> Path:
    """显式声明夹具：1=H1,2=空行,3=状态,4..=元数据行,随后空行/## Scope/正文。
    声明了受影响域时自动补 `fact_snapshot` 与合法 delta 节（plan 写回预检放行）。"""
    req = make_requirement_root(root, slug=slug, status="已确认", metadata=None,
                                body=["## Scope", "占位"])
    meta_lines = list(metadata_lines)
    affected = next((ln.split("：", 1)[1].strip() for ln in meta_lines
                     if ln.startswith("**affected_domains**")), None)
    if affected is not None and not any(ln.startswith("**fact_snapshot**") for ln in meta_lines):
        meta_lines.append("**fact_snapshot**：无")
    lines = ["# 演示需求", "", "**状态**：已确认", *meta_lines, "",
             "## Scope", *body_lines, ""]
    if affected is not None and not any("按域变更 delta" in ln for ln in lines):
        lines += _legal_delta_lines(affected)
    (req / REQUIREMENT_DOC_FILE).write_text("\n".join(lines), encoding="utf-8")
    return req


def _plan_declared(root: Path, unit: str = "T-D") -> subprocess.CompletedProcess:
    return run(root, "plan", "--unit", unit, "--requirement",
               "product/requirements/demo-req", "--json")


def test_declared_ac_explicit_mode_overrides_heuristic_and_propagates(tmp_path: Path) -> None:
    """M463：显式声明优先于旧词表启发式（正文写「语义不变」仍按认领、写修改仍按参照）；
    只把认领写入 task.json.acs，参照进 skipped_acs 并指向声明行，stderr 中性提示；
    不新增卡字段；中文逗号/空白/保序去重；机器行 affected_domains 优先；prd 同步。"""
    root = _declared_project(tmp_path)
    _declared_req(root, [
        "**认领 AC**： AC-AAA-002 ， AC-AAA-001, AC-AAA-002 ",
        "**参照 AC**：AC-HOME-001",
        "**affected_domains**：zzz",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], [
        "AC-AAA-001 语义不变，本卡不改",
        "实现 AC-HOME-001 的超时调整",
    ])
    proc = _plan_declared(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    task_dir = root / ".atlas" / "tasks" / "T-D"
    task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    assert task["acs"] == ["AC-AAA-002", "AC-AAA-001"]
    assert task["affected_domains"] == ["zzz"]
    assert "skipped_acs" not in task and "认领 AC" not in task and "参照 AC" not in task
    assert payload["skipped_acs"] == [{
        "ac": "AC-HOME-001", "line": 5,
        "snippet": "**参照 AC**：AC-HOME-001"}]
    assert "AC-HOME-001" in proc.stderr and "参照" in proc.stderr
    assert "未计入本卡 acs" in proc.stderr
    assert "WARN（AC 认领）" not in proc.stderr and "不变声明" not in proc.stderr
    prd = (task_dir / "prd.md").read_text(encoding="utf-8")
    assert "atlas-acceptance: AC-AAA-002, AC-AAA-001" in prd
    assert "AC-HOME-001" not in prd


def test_declared_ac_zero_claim_and_reference_optional(tmp_path: Path) -> None:
    """`**认领 AC**：无` = 零认领；参照键可省；显式模式按声明覆盖正文词表。"""
    root = _declared_project(tmp_path)
    _declared_req(root, [
        "**认领 AC**：无",
        "**affected_domains**：aaa-bbb",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["仅改文档，不触碰任何 AC"])
    proc = _plan_declared(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json")
                      .read_text(encoding="utf-8"))
    assert task["acs"] == []
    assert json.loads(proc.stdout)["skipped_acs"] == []

    root2 = _declared_project(tmp_path / "with-ref")
    _declared_req(root2, [
        "**认领 AC**：无",
        "**参照 AC**：AC-HOME-001",
        "**affected_domains**：aaa-bbb",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["修改 AC-HOME-001 的超时"])
    proc2 = _plan_declared(root2)
    assert proc2.returncode == 0, proc2.stdout + proc2.stderr
    payload2 = json.loads(proc2.stdout)
    task2 = json.loads((root2 / ".atlas" / "tasks" / "T-D" / "task.json")
                       .read_text(encoding="utf-8"))
    assert task2["acs"] == []
    assert [item["ac"] for item in payload2["skipped_acs"]] == ["AC-HOME-001"]
    assert payload2["skipped_acs"][0]["line"] == 5
    assert "修改" not in proc2.stderr and "不变声明" not in proc2.stderr


def test_declared_ac_metadata_scope_ignores_body_and_fenced_text(tmp_path: Path) -> None:
    """新键只从首个 H1 后、首个正文小节前连续元数据区读取：围栏示例与 `## Scope`
    内的声明行都不能开显式模式；旧单卡启发式/行号行为保持不变。"""
    root = _declared_project(tmp_path)
    req = make_requirement_root(root, slug="demo-req", status="已确认", metadata=None,
                                body=["## Scope", "占位"])
    (req / REQUIREMENT_DOC_FILE).write_text("\n".join([
        "# 演示需求",
        "**状态**：已确认",
        "```md",
        "**认领 AC**：AC-AAA-001",
        "```",
        "## Scope",
        "**认领 AC**：AC-AAA-001",
        "AC-HOME-001 语义不变",
        "",
    ]), encoding="utf-8")
    proc = _plan_declared(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json")
                      .read_text(encoding="utf-8"))
    payload = json.loads(proc.stdout)
    assert task["acs"] == ["AC-AAA-001"]
    assert [item["ac"] for item in payload["skipped_acs"]] == ["AC-HOME-001"]
    assert payload["skipped_acs"][0]["line"] == 8
    assert "不变声明" in proc.stderr


_DECLARED_BAD_CASES = [
    ("missing_claim", ["**参照 AC**：AC-AAA-001"], ["实现 AC-AAA-001"],
     4, ["第 4 行", "认领 AC", "无"]),
    ("repeated_key", ["**认领 AC**：AC-AAA-001", "**认领 AC**：AC-AAA-002"],
     ["实现 AC-AAA-001 AC-AAA-002"], 5, ["第 5 行", "重复"]),
    ("empty_value", ["**认领 AC**："], ["仅文档"],
     4, ["第 4 行", "值为空", "无"]),
    ("empty_item", ["**认领 AC**：AC-AAA-001,, AC-AAA-002"],
     ["实现 AC-AAA-001 AC-AAA-002"], 4, ["第 4 行", "空项"]),
    ("trailing_empty_item", ["**认领 AC**：AC-AAA-001,"], ["实现 AC-AAA-001"],
     4, ["第 4 行", "空项"]),
    ("none_mixed", ["**认领 AC**：无, AC-AAA-001"], ["实现 AC-AAA-001"],
     4, ["第 4 行", "混写"]),
    ("unknown", ["**认领 AC**：AC-ZZZ-001"], ["仅文档"],
     4, ["第 4 行", "未知", "AC-ZZZ-001"]),
    ("plan_level", ["**认领 AC**：AC-SOLUTION-001"], ["仅文档"],
     4, ["第 4 行", "方案层", "专属投影"]),
    ("bad_form", ["**认领 AC**：AC-AAA-01"], ["仅文档"],
     4, ["第 4 行", "词形", "AC-AAA-01"]),
    ("intersection", ["**认领 AC**：AC-AAA-001", "**参照 AC**：AC-AAA-001"],
     ["实现 AC-AAA-001"], 5, ["第 5 行", "同时出现", "AC-AAA-001"]),
    ("uncovered_body", ["**认领 AC**：AC-AAA-001"],
     ["AC-AAA-001 语义不变，本卡不改", "实现 AC-HOME-001"],
     8, ["第 8 行", "AC-HOME-001", "覆盖", "建议"]),
    ("uncovered_invariant_without_ref", ["**认领 AC**：无"],
     ["AC-AAA-001 语义不变"], 7, ["第 7 行", "AC-AAA-001", "覆盖"]),
    ("reference_unknown", ["**认领 AC**：无", "**参照 AC**：AC-ZZZ-001"],
     ["仅文档"], 5, ["第 5 行", "未知", "AC-ZZZ-001"]),
    ("reference_none_mixed", ["**认领 AC**：无", "**参照 AC**：无, AC-HOME-001"],
     ["仅文档"], 5, ["第 5 行", "混写"]),
]


@pytest.mark.parametrize("case, metadata_lines, body_lines, line_no, needles",
                         _DECLARED_BAD_CASES,
                         ids=[c[0] for c in _DECLARED_BAD_CASES])
def test_declared_ac_validation_errors_no_write(tmp_path: Path, case: str,
                                                metadata_lines: list[str],
                                                body_lines: list[str], line_no: int,
                                                needles: list[str]) -> None:
    """M464：重键/空值/空项/无混写/未知/非域级词形/方案层/集合相交/正文漏覆盖
    均 PlanError exit 2，带行号与建议，且在写卡前失败（不产生任何任务卡）。"""
    root = _declared_project(tmp_path)
    _declared_req(root, metadata_lines, body_lines)
    proc = _plan_declared(root)
    assert proc.returncode == 2, (case, proc.stdout + proc.stderr)
    text = proc.stdout + proc.stderr
    assert "Traceback" not in text
    for needle in needles:
        assert needle in text, (case, needle, text)
    assert not (root / ".atlas" / "tasks" / "T-D").exists()
    assert not (root / ".atlas" / "tasks" / "T-D-01").exists()


def test_declared_ac_html_comment_not_declaration(tmp_path: Path) -> None:
    """多行 HTML 注释内的 `**认领 AC**` 行不是声明：不开显式模式、不算重复键。"""
    root = _declared_project(tmp_path)
    req = make_requirement_root(root, slug="demo-req", status="已确认", metadata=None,
                                body=["## Scope", "占位"])
    (req / REQUIREMENT_DOC_FILE).write_text("\n".join([
        "# 演示需求",
        "**状态**：已确认",
        "<!--",
        "**认领 AC**：AC-AAA-001",
        "-->",
        "## Scope",
        "AC-HOME-001 语义不变",
        "",
    ]), encoding="utf-8")
    proc = _plan_declared(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json")
                      .read_text(encoding="utf-8"))
    payload = json.loads(proc.stdout)
    assert task["acs"] == ["AC-AAA-001"]
    assert [item["ac"] for item in payload["skipped_acs"]] == ["AC-HOME-001"]
    assert payload["skipped_acs"][0]["line"] == 7

    root2 = _declared_project(tmp_path / "with-real")
    req2 = make_requirement_root(root2, slug="demo-req", status="已确认", metadata=None,
                                 body=["## Scope", "占位"])
    (req2 / REQUIREMENT_DOC_FILE).write_text("\n".join([
        "# 演示需求",
        "**状态**：已确认",
        "<!--",
        "**认领 AC**：AC-AAA-001",
        "-->",
        "**认领 AC**：AC-AAA-002",
        "## Scope",
        "实现 AC-AAA-002",
        "",
    ]), encoding="utf-8")
    proc2 = _plan_declared(root2)
    assert proc2.returncode == 0, proc2.stdout + proc2.stderr
    task2 = json.loads((root2 / ".atlas" / "tasks" / "T-D" / "task.json")
                       .read_text(encoding="utf-8"))
    assert task2["acs"] == ["AC-AAA-002"]
    assert json.loads(proc2.stdout)["skipped_acs"] == []


def test_declared_ac_missing_fields_falls_back_to_old_heuristic_boundary(tmp_path: Path) -> None:
    """边界（r3）：声明行缺失/删除后无字段走旧启发式，不触发显式模式缩水保护；
    既有卡不自动迁移，声明丢失须人工核对。"""
    root = _declared_project(tmp_path)
    _declared_req(root, [
        "**认领 AC**：AC-AAA-001, AC-HOME-001",
        "**affected_domains**：demo",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["实现 AC-AAA-001 AC-HOME-001"])
    first = _plan_declared(root, "T-BD")
    assert first.returncode == 0, first.stdout + first.stderr
    _declared_req(root, [
        "**affected_domains**：demo",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["AC-AAA-001 语义不变"])
    second = _plan_declared(root, "T-BD")
    assert second.returncode == 0, second.stdout + second.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-BD" / "task.json")
                      .read_text(encoding="utf-8"))
    assert task["acs"] == []
    assert [item["ac"] for item in json.loads(second.stdout)["skipped_acs"]] == [
        "AC-AAA-001"]


def test_declared_ac_split_conflict_no_write(tmp_path: Path) -> None:
    """split.md 与单卡显式声明并用：写卡前报冲突并给迁移指引（单组也走 split）。"""
    root = _declared_project(tmp_path)
    req = _declared_req(root, [
        "**认领 AC**：AC-AAA-001",
        "**affected_domains**：demo",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["AC-AAA-001"])
    write_split(req, [("G1", "R-01", "—", "组标题")])
    proc = run(root, "plan", "--unit", "T-S", "--requirement",
               "product/requirements/demo-req", "--json")
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "split.md" in proc.stderr and "冲突" in proc.stderr
    assert "删除" in proc.stderr
    assert not (root / ".atlas" / "tasks" / "T-S").exists()
    assert not (root / ".atlas" / "tasks" / "T-S-01").exists()


def test_declared_ac_rerun_shrink_rejected_preserves_card(tmp_path: Path) -> None:
    """M465：重跑比现有同卡少任何已认领项 ⇒ 拒绝覆盖、保留原卡字节，提示核对与
    既有变更流程；新增项（超集）不误拦。"""
    root = _declared_project(tmp_path)
    req = _declared_req(root, [
        "**认领 AC**：AC-AAA-001, AC-HOME-001",
        "**affected_domains**：demo",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["实现 AC-AAA-001 AC-HOME-001"])
    first = _plan_declared(root, "T-SH")
    assert first.returncode == 0, first.stdout + first.stderr
    task_dir = root / ".atlas" / "tasks" / "T-SH"
    original_json = (task_dir / "task.json").read_bytes()
    original_prd = (task_dir / "prd.md").read_bytes()
    assert json.loads(original_json)["acs"] == ["AC-AAA-001", "AC-HOME-001"]

    _declared_req(root, [
        "**认领 AC**：AC-AAA-001",
        "**affected_domains**：demo",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["实现 AC-AAA-001"])
    second = _plan_declared(root, "T-SH")
    assert second.returncode == 2, second.stdout + second.stderr
    assert "减少" in second.stderr and "保留原卡" in second.stderr
    assert "变更流程" in second.stderr and "AC-HOME-001" in second.stderr
    assert (task_dir / "task.json").read_bytes() == original_json
    assert (task_dir / "prd.md").read_bytes() == original_prd

    _declared_req(root, [
        "**认领 AC**：AC-AAA-001, AC-HOME-001, AC-AAA-002",
        "**affected_domains**：demo",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["实现 AC-AAA-001 AC-HOME-001"])
    third = _plan_declared(root, "T-SH")
    assert third.returncode == 0, third.stdout + third.stderr
    updated = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    assert updated["acs"] == ["AC-AAA-001", "AC-HOME-001", "AC-AAA-002"]


def test_declared_ac_domains_explicit_priority_and_reverse_lookup(tmp_path: Path) -> None:
    """显式声明路径：affected_domains 机器行优先；键缺时按认领 AC 定义所在域反查。"""
    root = _declared_project(tmp_path)
    _declared_req(root, [
        "**认领 AC**：AC-AAA-001",
        "**affected_domains**：zzz",
        "**affects_global_fact**：否",
        "**fact_snapshot**：无",
    ], ["实现 AC-AAA-001"])
    proc = _plan_declared(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json")
                      .read_text(encoding="utf-8"))
    assert task["affected_domains"] == ["zzz"]

    root2 = _declared_project(tmp_path / "lookup")
    _declared_req(root2, ["**认领 AC**：AC-AAA-001"], ["实现 AC-AAA-001"])
    proc2 = _plan_declared(root2)
    assert proc2.returncode == 0, proc2.stdout + proc2.stderr
    task2 = json.loads((root2 / ".atlas" / "tasks" / "T-D" / "task.json")
                       .read_text(encoding="utf-8"))
    assert task2["affected_domains"] == ["aaa-bbb"]
    assert "建议值" in proc2.stderr and "aaa-bbb" in proc2.stderr


def test_declared_ac_fields_compat_snapshot_and_no_body_promotion(tmp_path: Path) -> None:
    """新键不入 REQUIREMENT_FIELD_KEYS / read_requirement_fields；不截断旧快照块；
    render_requirement_doc / --from-file 不把正文里的声明提升为元数据。"""
    from _support.workflow_plan import (
        REQUIREMENT_FIELD_KEYS, _global_fact_snapshot_segment, read_requirement_fields,
        render_requirement_doc, strip_fences,
    )

    assert len(REQUIREMENT_FIELD_KEYS) == 12
    assert "认领 AC" not in REQUIREMENT_FIELD_KEYS
    assert "参照 AC" not in REQUIREMENT_FIELD_KEYS

    root = _declared_project(tmp_path)
    doc_lines = [
        "# 演示需求",
        "**状态**：已确认",
        "**affected_domains**：aaa-bbb",
        "**affects_global_fact**：是",
        "**fact_snapshot**：如下",
        "**认领 AC**：AC-AAA-001",
        "__global__ → 全局产品事实 sha256:" + "0" * 64,
        "",
        "## Scope",
        "AC-AAA-001",
        "",
    ]
    req = _declared_req(root, [], ["占位"])
    (req / REQUIREMENT_DOC_FILE).write_text("\n".join(doc_lines + _legal_delta_lines("aaa-bbb、__global__")), encoding="utf-8")
    fields = read_requirement_fields(req)
    assert set(fields) == {"状态", "affected_domains", "affects_global_fact", "fact_snapshot"}
    assert "认领 AC" not in fields and "参照 AC" not in fields
    segment = _global_fact_snapshot_segment(strip_fences((req / REQUIREMENT_DOC_FILE)
                                                         .read_text(encoding="utf-8")))
    assert "__global__" in segment
    proc = _plan_declared(root)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "__global__" not in proc.stderr
    task = json.loads((root / ".atlas" / "tasks" / "T-D" / "task.json")
                      .read_text(encoding="utf-8"))
    assert task["acs"] == ["AC-AAA-001"]

    rendered = render_requirement_doc(
        kind="初始需求", status="候选", title="新标题",
        body="**认领 AC**：AC-HOME-001\n\n正文。\n")
    assert rendered.index("## 1. 背景与目标") < rendered.index("**认领 AC**：AC-HOME-001")

    from_file_dir = tmp_path / "from-file"
    from_file_dir.mkdir()
    git_root = _git_repo(from_file_dir)
    make_clean_project(git_root)
    draft = git_root / "draft.md"
    draft.write_text(
        "# 草稿\n**状态**：已确认\n**认领 AC**：无\n## Scope\nAC-HOME-001 语义不变\n",
        encoding="utf-8")
    created = run(git_root, "requirement", "--slug", "fromfile", "--from-file",
                  str(draft), "--json")
    assert created.returncode == 0, created.stdout + created.stderr
    doc_path = git_root / "product" / "requirements" / "fromfile" / "requirement.md"
    doc_text = doc_path.read_text(encoding="utf-8").replace(
        "**状态**：候选", "**状态**：已确认")
    doc_path.write_text(doc_text, encoding="utf-8")
    assert doc_text.index("## 1. 背景与目标") < doc_text.index("**认领 AC**：无")
    planned = run(git_root, "plan", "--unit", "T-FF", "--requirement",
                  "product/requirements/fromfile", "--json")
    assert planned.returncode == 0, planned.stdout + planned.stderr
    ff_task = json.loads((git_root / ".atlas" / "tasks" / "T-FF" / "task.json")
                         .read_text(encoding="utf-8"))
    assert ff_task["acs"] == []
    assert [item["ac"] for item in json.loads(planned.stdout)["skipped_acs"]] == [
        "AC-HOME-001"]
