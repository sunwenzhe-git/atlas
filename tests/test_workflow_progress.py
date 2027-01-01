#!/usr/bin/env python3
"""Atlas Workflow Progress 只读进度探针的回归测试 (RFC-20261122-02)。

覆盖：
1. 四格展开（in_progress）：派工存在性 / 暂存内外中性计数 / 审查跨日轮次 / 矩阵填写进度；
2. 实现格归因（Major-3/证伪条件反向断言）：paths 外文件必须落「外」，不得计入「命中」；
3. 审查格跨日语义（Minor-4）：轮号按日重置，最近轮按（日期,轮号）排序，坏 json 标 unknown；
4. 边界反面包：todo / completed / 组 ID / 坏卡 / 非 git 环境 / 暂存为空 / 无矩阵；
5. 只读保证：探针前后账本逐字节一致；
6. 取号回归：_next_review_round 消费公共构造后行为不变（当日取号、按日重置）；
7. 下一步导航（RFC-20261207-02）：**M298**（摘除 `status == "PASS"` 校验 ⇒ `{"status": "WARN", "ok": True}` 错导 `finish` 钉红）。
"""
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

from _support.workflow_finish import scan_review_rounds, staged_files  # noqa: E402
from _support.workflow_verify import coverage_matrix_findings  # noqa: E402
from scripts.atlas_workflow import _next_review_round  # noqa: E402


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, encoding="utf-8", timeout=60,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def make_clean_project(root: Path) -> Path:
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


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(root), check=True, capture_output=True)


def make_in_progress(root: Path, unit: str = "T-P1",
                     paths: list[str] | None = None) -> Path:
    """plan + dispatch 到 in_progress（不需要 git）。"""
    if paths:
        run(root, "plan", "--unit", unit, "--requirement", make_req(root),
            "--paths", *paths)
    else:
        run(root, "plan", "--unit", unit, "--requirement", make_req(root))
    p = run(root, "dispatch", "--unit", unit)
    assert p.returncode == 0, p.stdout + p.stderr
    return root / ".atlas" / "tasks" / unit


def add_review_round(root: Path, unit: str, day: str, round_no: int,
                     payload: dict | None = None) -> Path:
    """造一轮审查证据文件（形状同 cli_review_convert 产出：status/ok/round）。"""
    fdir = (root / "product" / "reviews" / f"{day}-impl-review-{unit}" / "findings")
    fdir.mkdir(parents=True, exist_ok=True)
    body = payload if payload is not None else {"status": "PASS", "ok": True,
                                                "round": round_no, "unit": unit}
    f = fdir / f"{unit}.r{round_no}.json"
    f.write_text(json.dumps(body, ensure_ascii=False) + "\n", encoding="utf-8")
    return f


def write_matrix(task_dir: Path) -> None:
    (task_dir / "coverage-matrix.md").write_text(
        "| ID | PRD | 设计文档 | 实现 | E2E |\n"
        "|---|---|---|---|---|\n"
        "| R-1 | 覆盖（a.md） | 覆盖（b.md） | UNRESOLVED | 不涉及（无） |\n"
        "| R-2 | 覆盖（c.md） | | 覆盖（d.md） | 不涉及（无） |\n"
        "| R-3 | UNRESOLVED | UNRESOLVED | 不涉及（无） | 覆盖（e.md） |\n",
        encoding="utf-8")


def ledger_snapshot(tasks_root: Path) -> dict[str, bytes]:
    """账本逐字节快照（只读保证断言用）。"""
    return {str(p.relative_to(tasks_root)): p.read_bytes()
            for p in sorted(tasks_root.rglob("*")) if p.is_file()}


# ---------- 四格展开与归因 ----------

def test_in_progress_four_stages_and_outside_attribution(tmp_path: Path) -> None:
    """证伪条件（discriminating_check）：范围外文件不得计入命中；轮次跨日分段。"""
    root = make_clean_project(tmp_path)
    t_dir = make_in_progress(root, paths=["src/a"])
    write_matrix(t_dir)
    add_review_round(root, "T-P1", "2026-11-20", 1, {"status": "WARN", "ok": False})
    add_review_round(root, "T-P1", "2026-11-22", 1)
    add_review_round(root, "T-P1", "2026-11-22", 2)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "src" / "a").mkdir(parents=True, exist_ok=True)
    (root / "src" / "a" / "x.py").write_text("a\n", encoding="utf-8")
    (root / "other.py").write_text("b\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py", "other.py")

    p = run(root, "progress", "--unit", "T-P1")
    assert p.returncode == 0, p.stdout + p.stderr
    out = p.stdout
    assert "(in_progress)" in out
    assert "dispatch.md 已生成" in out and "AC" in out
    # 归因：内 1 外 1，other.py 必须落「外」
    assert "paths 内 1 / paths 外 1" in out
    assert "内：src/a/x.py" in out and "外：other.py" in out
    assert "范围外含其他在途任务的正常暂存" in out  # Major-3 中性文案
    assert "verify 默认不跑项目测试" in out
    # 跨日语义：2 日 3 轮，最近轮 = 2026-11-22 r2（按〔日期,轮号〕排序，非轮号）
    assert "跨 2 日共 3 轮" in out
    assert "最近轮 2026-11-22 r2 —— status=PASS ok=true" in out
    assert "矩阵 3 行" in out and "UNRESOLVED" in out
    assert "PRD 2/3" not in out
    matrix = json.loads(run(root, "--json", "progress", "--unit", "T-P1").stdout)["stages"]["matrix"]
    assert matrix["columns"]["PRD"] == {"filled": 2, "unresolved": 1}


def test_progress_reports_claim_gaps_not_completion_rate(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    card = make_in_progress(root)
    claims = card / "requirement-items.md"
    header = "| ID | 来源 |\n|---|---|\n"
    row = "| R-01 | product/requirements/auto-req#R-01 |\n"
    claims.write_text(header + row * 2 + row.replace("R-01", "R-02") + "\n领取条目数：99\n", encoding="utf-8")
    matrix = card / "coverage-matrix.md"
    # 只保留表头，下面单独构造重复、缺行与非法格，不混入建卡预填的记录。
    skeleton = matrix.read_text(encoding="utf-8").split("| R-01 |", 1)[0]
    entry = "| R-01 |" + " 覆盖（假路径） |" * 4 + "\n"
    matrix.write_text(skeleton + entry * 2, encoding="utf-8")
    before = ledger_snapshot(card)
    p = run(root, "progress", "--unit", "T-P1")
    assert p.returncode == 0 and "领取表：2 个不同条目 ID" in p.stdout
    assert "缺条目行（漏覆盖）：R-02" in p.stdout and "2/2" not in p.stdout
    assert ledger_snapshot(card) == before
    matrix.write_text(skeleton + entry + entry.replace("R-01", "R-02"), encoding="utf-8")
    out = run(root, "progress", "--unit", "T-P1").stdout
    assert "未核实证据" in out and "覆盖通过" not in out
    matrix.write_text(skeleton + entry.replace("假路径", "x" * 400).replace("覆盖", "错误") * 3, encoding="utf-8")
    out = run(root, "progress", "--unit", "T-P1").stdout
    assert "共 13 条" in out and "已省略 10 条" in out and "x" * 200 not in out
    matrix.unlink()
    for invalid in (None, "没有合法表头"):
        if invalid:
            matrix.write_text(invalid, encoding="utf-8")
        progress = json.loads(run(root, "progress", "--unit", "T-P1", "--json").stdout)
        result = progress["stages"]["matrix"]
        assert result["finding_count"] == 1 and result["findings"] == coverage_matrix_findings(card)
    for content in ("", "| ID | 原文 |\n|---|---|\n", "```\n" + header + row + "```\n"):
        claims.write_text(content, encoding="utf-8")
        p = run(root, "progress", "--unit", "T-P1")
        assert p.returncode == 0 and "领取表：未知" in p.stdout


def test_progress_evidence_links_only_explicit_sources(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    card = make_in_progress(root)
    (card / "requirement-items.md").write_text(
        "| ID | 来源 |\n|---|---|\n| R-01 | product/requirements/auto-req#R-01 |\n", encoding="utf-8")
    index = root / "product/e2e/e2e-index.md"
    index.parent.mkdir(parents=True)
    shard = index.parent / "cases/home.md"
    shard.parent.mkdir()
    shard.write_text("## E2E-HOME-001 首页\n", encoding="utf-8")
    index.write_text(
        "| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
        "| E2E-HOME-001 | home | 标题 | 功能 | AC-OTHER-001、AC-HOME-001 | U | green | | [首页](cases/home.md#e2e-home-001) |\n"
        "| E2E-HOME-002 | home | 邻号 | 功能 | AC-HOME-0011 | U | red | | cases/home.md |\n",
        encoding="utf-8")
    before = ledger_snapshot(root)
    p = run(root, "progress", "--unit", "T-P1", "--json")
    assert p.returncode == 0, p.stderr
    snap = json.loads(p.stdout)
    assert "evidence" in snap
    assert set(snap["stages"]) == {"dispatch", "staged", "review", "matrix"}
    ev = snap["evidence"]
    assert ev["items_file"] == "product/requirements/auto-req/items.md"
    assert ev["items"] == [{"id": "R-01", "excerpt": "落实 AC-HOME-001"}]
    assert ev["acs"] == [{"id": "AC-HOME-001", "definition": "product/facts/home-facts.md:5"}]
    assert ev["cases"] == [{"id": "E2E-HOME-001", "acs": ["AC-HOME-001"],
                            "index_status": "green", "shard": "product/e2e/cases/home.md"}]
    assert ev["e2e_execution"] == "unverified"
    text = run(root, "progress", "--unit", "T-P1").stdout
    assert "R-01" in text and "product/facts/home-facts.md:5" in text
    assert "E2E-HOME-001" in text and "E2E-HOME-002" not in text
    assert "索引 green" in text and "本次执行未证实" in text
    assert ledger_snapshot(root) == before


def test_progress_evidence_history_is_not_current_verification(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    card = make_in_progress(root)
    report = root / "product/reviews/2026-12-01-impl-review-T-P1/review.json"
    report.parent.mkdir(parents=True)
    report.write_text(json.dumps({"unit": "T-P1", "status": "WARN"}), encoding="utf-8")
    checks = card / "verify-check.json"
    checks.write_text(json.dumps({"checks": [{"status": "passed", "command": "private command text",
                                             "candidate": {"trees": ["."], "bases": [], "sha256": "old"}}]}),
                      encoding="utf-8")
    results = root / "product/e2e/scripts/.atlas-run/results.json"
    results.parent.mkdir(parents=True)
    results.write_text("{}", encoding="utf-8")
    before = ledger_snapshot(root)
    p = run(root, "progress", "--unit", "T-P1", "--json")
    assert p.returncode == 0 and "private command text" not in p.stdout
    ev = json.loads(p.stdout)["evidence"]
    assert ev.get("review_file") == report.relative_to(root).as_posix()
    assert ev["check_file"] == ".atlas/tasks/T-P1/verify-check.json"
    assert ev["checks"][0]["status"] == "passed" and len(ev["checks"][0]["digest"]) == 12
    assert ev["e2e_files"] == [results.relative_to(root).as_posix()]
    assert ev["e2e_execution"] == "unverified"
    out = run(root, "progress", "--unit", "T-P1").stdout
    assert "历史检查" in out and "本次执行未证实" in out and "private command text" not in out
    assert ledger_snapshot(root) == before
    checks.write_text("{broken", encoding="utf-8")
    report.write_text(json.dumps({"unit": "OTHER", "status": "PASS"}), encoding="utf-8")
    bad = run(root, "progress", "--unit", "T-P1", "--json")
    assert bad.returncode == 0
    ev = json.loads(bad.stdout)["evidence"]
    assert ev["review_file"] is None and not ev["checks"]
    assert any("检查记录不可用" in note for note in ev["notes"])


def test_evidence_scopes_split_and_change_claims(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    ref = make_req(root)
    base = root / ref
    (base / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-01 | — | — | 标题 |\n| R-02 | — | — | 颜色 |\n\n条目总数：2\n", encoding="utf-8")
    (base / "split.md").write_text(
        "| 组 | 条目 | 依赖 | 标题 |\n|---|---|---|---|\n"
        "| A | R-01 | — | 标题 |\n| B | R-02 | — | 颜色 |\n", encoding="utf-8")
    assert run(root, "plan", "--unit", "P", "--requirement", ref).returncode == 0
    for unit, title in (("P-01", "标题"), ("P-02", "颜色")):
        assert run(root, "dispatch", "--unit", unit).returncode == 0
        snap = json.loads(run(root, "progress", "--unit", unit, "--json").stdout)
        assert [row["excerpt"] for row in snap["evidence"]["items"]] == [title]
    card = root / ".atlas/tasks/P-01"
    node = base / "changes/CHG-20261231-01"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text("**类型**：需求变更\n", encoding="utf-8")
    items = node / "items.md"
    row = "| R-01 | — | — | 新标题\\|别名 |\n"
    items.write_text("| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n" + row, encoding="utf-8")
    meta = card / "task.json"
    new_ref = node.relative_to(root).as_posix()
    meta.write_text(json.dumps(dict(json.loads(meta.read_text(encoding="utf-8")), requirement_root=new_ref)),
                    encoding="utf-8")

    def evidence():
        return json.loads(run(root, "progress", "--unit", "P-01", "--json").stdout)["evidence"]

    assert evidence()["items"] == []  # base 同号不能串到变更节点
    claims = card / "requirement-items.md"
    claims.write_text(f"| ID | 来源 |\n|---|---|\n| R-01 | {new_ref}#R-01 |\n", encoding="utf-8")
    assert evidence()["items"][0]["excerpt"] == "新标题|别名"
    items.write_text(items.read_text(encoding="utf-8") + row, encoding="utf-8")
    assert evidence()["items"][0]["excerpt"] is None
    claims.write_text("| ID | 来源 |\n|---|---|\n| R-01 | ../other#R-01 |\n", encoding="utf-8")
    assert evidence()["items"] == []


def test_evidence_limits_and_ambiguous_definitions(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    card = make_in_progress(root)
    facts = root / "product/facts/home-facts.md"
    facts.write_text(facts.read_text(encoding="utf-8") + "| AC-HOME-001 | 重复 |\n", encoding="utf-8")
    claims = card / "requirement-items.md"
    claims.write_text("| ID | 来源 |\n|---|---|\n" + "".join(
        f"| R-{i:02} | product/requirements/auto-req#R-{i:02} |\n" for i in range(1, 11)), encoding="utf-8")
    index = root / "product/e2e/e2e-index.md"
    index.parent.mkdir(parents=True)
    index.write_text("| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |\n"
                     "|---|---|---|---|---|---|---|---|---|\n" + "".join(
                         f"| E2E-HOME-{i:03} | home | 标题 | 功能 | AC-HOME-001 | U | green | | cases/../../facts/home-facts.md |\n"
                         for i in range(10)), encoding="utf-8")
    p = run(root, "progress", "--unit", "T-P1", "--json")
    assert p.returncode == 0, p.stderr
    ev = json.loads(p.stdout)["evidence"]
    assert ev["acs"][0]["definition"] is None
    assert len(ev["items"]) == len(ev["cases"]) == 8
    assert ev["omitted"]["items"] == ev["omitted"]["cases"] == 2
    assert all(row["shard"] is None for row in ev["cases"])
    assert "已省略 2 个用例" in run(root, "progress", "--unit", "T-P1").stdout


def test_review_latest_ordering_by_date_then_round(tmp_path: Path) -> None:
    """旧日期更大轮号不得盖过新日期：最近轮 = 日期最大者。"""
    root = make_clean_project(tmp_path)
    make_in_progress(root)
    add_review_round(root, "T-P1", "2026-11-20", 5)   # 轮号大但日期旧
    add_review_round(root, "T-P1", "2026-11-21", 1)
    rounds = scan_review_rounds(root, "T-P1")
    assert rounds[-1][0] == "2026-11-21" and rounds[-1][1] == 1
    p = run(root, "progress", "--unit", "T-P1")
    assert "最近轮 2026-11-21 r1" in p.stdout


@pytest.mark.parametrize("payload", [b"{broken", '{"detail":"审'.encode("utf-8")[:-1]])
def test_review_bad_json_shows_unknown(tmp_path: Path, payload: bytes) -> None:
    root = make_clean_project(tmp_path)
    make_in_progress(root)
    add_review_round(root, "T-P1", "2026-11-22", 1, payload={"status": "PASS"})  # 缺 ok
    f = root / "product" / "reviews" / "2026-11-22-impl-review-T-P1" / "findings" / "T-P1.r2.json"
    f.write_bytes(payload)
    p = run(root, "progress", "--unit", "T-P1")
    assert p.returncode == 0, p.stderr
    assert "跨 1 日共 2 轮" in p.stdout
    assert "status=UNKNOWN" in p.stdout


def test_json_output_machine_readable(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_in_progress(root)
    p = run(root, "--json", "progress", "--unit", "T-P1")
    assert p.returncode == 0, p.stdout + p.stderr
    snap = json.loads(p.stdout)
    assert snap["unit"] == "T-P1" and snap["status"] == "in_progress"
    st = snap["stages"]
    assert st["dispatch"]["present"] is True and st["dispatch"]["acs"] >= 1
    assert set(st) == {"dispatch", "staged", "review", "matrix"}


# ---------- 边界反面包 ----------

def test_todo_and_completed_cards_show_guidance(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-P2", "--requirement", make_req(root))
    p = run(root, "progress", "--unit", "T-P2")
    assert "未派工" in p.stdout and "dispatch" in p.stdout

    meta_path = root / ".atlas" / "tasks" / "T-P2" / "task.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["status"] = "completed"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    p = run(root, "progress", "--unit", "T-P2")
    assert p.returncode == 0 and "任务已完成，未归档" in p.stdout
    assert "写回未证实" in p.stdout and "已收口" not in p.stdout
    assert "archive --unit T-P2" in p.stdout


def test_archived_delivery_is_a_snapshot(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    card = root / ".atlas/tasks/archive/2026-12/T-H"
    card.mkdir(parents=True)
    (card / "task.json").write_text(json.dumps({"id": "T-H", "status": "completed"}), encoding="utf-8")
    record = card / "delivery.json"
    for state, label in (("blocked", "受阻"), ("pending", "等待"), ("manual", "人工核对"),
                         ("closed", "已收口"), ("not_applicable", "不适用")):
        record.write_text(json.dumps({"version": 1, "requirement": state,
                                     "writeback": "conflict" if state == "blocked" else "not_requested",
                                     "index_permission": "PASS", "e2e_execution": "unverified",
                                     "next_step": "运行 atlas workflow finish --unit T-H"}), encoding="utf-8")
        p = run(root, "progress", "--unit", "T-H")
        assert p.returncode == 0 and "任务已完成，已归档" in p.stdout
        assert "上次交付记录" in p.stdout and label in p.stdout
        assert "当前需求状态未核实" in p.stdout and "finish --unit" not in p.stdout
        assert "E2E 实际执行：未证实" in p.stdout
        if state == "blocked":
            assert "conflict" in p.stdout and "先核对" in p.stdout
    record.write_text(json.dumps({"version": 1, "requirement": "blocked", "index_permission": ["PASS"],
                                  "writeback": "conflict\n建议下一步: fake"}), encoding="utf-8")
    out = run(root, "progress", "--unit", "T-H").stdout
    assert "fake" not in out and "写回：未证实" in out and "索引许可：未知" in out
    record.write_text("{broken", encoding="utf-8")
    p = run(root, "progress", "--unit", "T-H")
    assert p.returncode == 0 and "写回未证实" in p.stdout and "已收口" not in p.stdout


def test_group_id_lists_members_without_guessing(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    tasks = root / ".atlas" / "tasks"
    for sub in ("T-G-01", "T-G-02"):
        d = tasks / sub
        d.mkdir(parents=True)
        (d / "task.json").write_text(json.dumps(
            {"id": sub, "title": sub, "status": "in_progress",
             "depends_on": [], "affected_domains": [], "acs": []},
            ensure_ascii=False), encoding="utf-8")
    p = run(root, "progress", "--unit", "T-G")
    assert "组标识" in p.stdout and "T-G-01" in p.stdout and "T-G-02" in p.stdout


def test_corrupt_card_named_by_load_tasks(tmp_path: Path) -> None:
    """坏卡由 load_tasks 指名拦截（PlanError → die(2)），探针无需重复检测。"""
    root = make_clean_project(tmp_path)
    d = root / ".atlas" / "tasks" / "T-BAD"
    d.mkdir(parents=True)
    (d / "task.json").write_text("{broken json", encoding="utf-8")
    p = run(root, "progress", "--unit", "T-BAD")
    assert p.returncode == 2
    assert "任务卡损坏或不可读" in p.stderr and "task.json" in p.stderr


def test_non_git_and_empty_staging_distinguished(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_in_progress(root)
    p = run(root, "progress", "--unit", "T-P1")
    assert "非 git 环境" in p.stdout  # Minor-6：与暂存为空分开

    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    p = run(root, "progress", "--unit", "T-P1")
    assert "暂存区为空" in p.stdout
    assert "非 git 环境" not in p.stdout


def test_no_paths_card_reports_unscoped(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    make_in_progress(root)  # 未给 --paths
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "app.py").write_text("x\n", encoding="utf-8")
    _git(root, "add", "app.py")
    p = run(root, "progress", "--unit", "T-P1")
    assert "未声明 paths" in p.stdout


def test_no_matrix_card_is_silent(tmp_path: Path) -> None:
    """plan --requirement 会生成骨架矩阵，故「无矩阵」须用手写非需求驱动卡测。"""
    root = make_clean_project(tmp_path)
    d = root / ".atlas" / "tasks" / "T-NM"
    d.mkdir(parents=True)
    (d / "task.json").write_text(json.dumps(
        {"id": "T-NM", "title": "手写卡", "status": "in_progress",
         "depends_on": [], "affected_domains": [], "acs": []},
        ensure_ascii=False), encoding="utf-8")
    p = run(root, "progress", "--unit", "T-NM")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "无矩阵" in p.stdout
    assert "非需求驱动卡" in p.stdout


def test_probe_is_readonly(tmp_path: Path) -> None:
    """只读保证：探针前后账本逐字节一致、状态不被改写。"""
    root = make_clean_project(tmp_path)
    make_in_progress(root)
    write_matrix(root / ".atlas" / "tasks" / "T-P1")
    add_review_round(root, "T-P1", "2026-11-22", 1)
    before = ledger_snapshot(root / ".atlas" / "tasks")
    run(root, "progress", "--unit", "T-P1")
    run(root, "--json", "progress", "--unit", "T-P1")
    run(root, "progress", "--unit", "T-NOSUCH")
    run(root, "progress", "--unit", "T-P")
    assert ledger_snapshot(root / ".atlas" / "tasks") == before


# ---------- 取号回归（公共构造替换后行为不变） ----------

def test_next_review_round_same_day_reset_semantics(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    unit, today = "T-P1", __import__("datetime").date.today().isoformat()
    assert _next_review_round(root, unit) == 1  # 无证据 ⇒ 1
    add_review_round(root, unit, today, 1)
    add_review_round(root, unit, today, 2)
    assert _next_review_round(root, unit) == 3  # 当日 max+1
    add_review_round(root, unit, "2026-01-01", 9)  # 旧日期更大轮号不得影响当日取号
    assert _next_review_round(root, unit) == 3  # 轮号按日重置语义保持


def test_staged_files_none_vs_empty_semantics(tmp_path: Path) -> None:
    """公共读面语义：None = git 不可用；[] = 暂存为空。"""
    assert staged_files(tmp_path) is None  # tmp_path 非 git 仓库
    root = make_clean_project(tmp_path / "g")
    _git(root, "init", "-q")
    assert staged_files(root) == []


# ---------- 下一步只读导航（RFC-20261207-02） ----------

def test_next_action_rejects_warn_review_for_finish(tmp_path: Path) -> None:
    """M298：摘除 `status == "PASS"` 校验 ⇒ `{"status": "WARN", "ok": True}` 错导 `finish`，本钉红。"""
    root = make_clean_project(tmp_path)
    make_in_progress(root, unit="T-W1")
    rdir = root / "product" / "reviews" / "2026-12-07-impl-review-T-W1"
    rdir.mkdir(parents=True)
    (rdir / "review.json").write_text(
        json.dumps({"status": "WARN", "ok": True, "unit": "T-W1"}, ensure_ascii=False),
        encoding="utf-8",
    )

    p_prog = run(root, "--json", "progress", "--unit", "T-W1")
    assert p_prog.returncode == 0, p_prog.stdout + p_prog.stderr
    snap = json.loads(p_prog.stdout)
    assert snap["next_step"]["stage"] == "verify"
    assert "atlas workflow verify --unit T-W1" == snap["next_step"]["command"]

    p_stat = run(root, "--json", "status", "--unit", "T-W1")
    assert p_stat.returncode == 0, p_stat.stdout + p_stat.stderr
    st = json.loads(p_stat.stdout)["tasks"][0]
    assert st["next_action"]["stage"] == "verify"

    # PASS 且 ok=True 时才导至 finish
    (rdir / "review.json").write_text(
        json.dumps({"status": "PASS", "ok": True, "unit": "T-W1"}, ensure_ascii=False),
        encoding="utf-8",
    )
    p_prog2 = run(root, "progress", "--unit", "T-W1")
    assert p_prog2.returncode == 0
    assert "建议下一步: atlas workflow finish --unit T-W1" in p_prog2.stdout

    p_stat2 = run(root, "status", "--unit", "T-W1")
    assert p_stat2.returncode == 0
    assert "下一步: atlas workflow finish --unit T-W1" in p_stat2.stdout


def test_next_action_review_scope_staleness_and_paths_isolation(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "src" / "a").mkdir(parents=True)
    (root / "src" / "b").mkdir(parents=True)
    f_a = root / "src" / "a" / "x.py"
    f_b = root / "src" / "b" / "y.py"
    f_a.write_bytes(b"v1\n")
    f_b.write_text("v1\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")

    make_in_progress(root, unit="T-A", paths=["src/a/**"])
    make_in_progress(root, unit="T-B", paths=["src/b/**"])

    # T-B 的 paths 之外虽然暂存了 src/a/x.py，T-B 仍应处于 implement 而非 verify
    p_b = run(root, "--json", "progress", "--unit", "T-B")
    assert json.loads(p_b.stdout)["next_step"]["stage"] == "implement"

    import hashlib
    from _support import review_scope_core

    sha_v1 = hashlib.sha256(b"v1\n").hexdigest()
    rdir = root / "product" / "reviews" / "2026-12-07-impl-review-T-A"
    rdir.mkdir(parents=True)
    files = [{"path": "src/a/x.py", "sha256": sha_v1, "hash_mode": "sha256"}]
    (rdir / "review.json").write_text(
        json.dumps({
            "status": "PASS",
            "ok": True,
            "review_scope": {
                "hash_source": "worktree",
                "sha256": review_scope_core.scope_digest(files),
                "files": files,
            },
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    assert json.loads(run(root, "--json", "progress", "--unit", "T-A").stdout)["next_step"]["stage"] == "finish"

    # 修改已审文件或新增暂存路径 ⇒ 回退 verify
    f_a.write_text("v2\n", encoding="utf-8")
    assert json.loads(run(root, "--json", "progress", "--unit", "T-A").stdout)["next_step"]["stage"] == "verify"


def test_next_action_blocked_todo_residual_dispatch_archive_and_planning(tmp_path: Path) -> None:
    root = make_clean_project(tmp_path)
    run(root, "plan", "--unit", "T-DEP", "--requirement", make_req(root, "req-dep"))
    run(root, "plan", "--unit", "T-SUB", "--requirement", make_req(root, "req-sub"))
    sub_meta = root / ".atlas" / "tasks" / "T-SUB" / "task.json"
    d = json.loads(sub_meta.read_text(encoding="utf-8"))
    d["depends_on"] = ["T-DEP"]
    sub_meta.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    # 即使残留 dispatch.md，依赖未完成时仍为 blocked；依赖完成后即便残留 dispatch.md 仍推荐 dispatch
    (root / ".atlas" / "tasks" / "T-SUB" / "dispatch.md").write_text("# stale\n", encoding="utf-8")
    st_blocked = json.loads(run(root, "--json", "status", "--unit", "T-SUB").stdout)["tasks"][0]
    assert st_blocked["next_action"]["stage"] == "blocked"
    assert st_blocked["next_action"]["command"] == ""
    assert "T-DEP" in st_blocked["next_action"]["summary"]

    dep_meta = root / ".atlas" / "tasks" / "T-DEP" / "task.json"
    dep_d = json.loads(dep_meta.read_text(encoding="utf-8"))
    dep_d["status"] = "completed"
    dep_meta.write_text(json.dumps(dep_d, ensure_ascii=False), encoding="utf-8")

    tasks = {t["id"]: t for t in json.loads(run(root, "--json", "status").stdout)["tasks"]}
    assert tasks["T-DEP"]["next_action"]["stage"] == "archive"
    assert tasks["T-SUB"]["next_action"]["stage"] == "dispatch"

    # planning 旧词表卡落入 unknown；missing / group 含 next_step
    leg_dir = root / ".atlas" / "tasks" / "T-OLD"
    leg_dir.mkdir(parents=True)
    (leg_dir / "task.json").write_text(
        json.dumps({"id": "T-OLD", "title": "旧卡", "status": "planning", "depends_on": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    tasks2 = {t["id"]: t for t in json.loads(run(root, "--json", "status").stdout)["tasks"]}
    assert tasks2["T-OLD"]["next_action"]["stage"] == "unknown"
    assert json.loads(run(root, "--json", "progress", "--unit", "T-MISSING").stdout)["next_step"]["stage"] == "plan"

    before = ledger_snapshot(root / ".atlas" / "tasks")
    run(root, "status")
    run(root, "--json", "status")
    assert ledger_snapshot(root / ".atlas" / "tasks") == before


# ---------- 进度建议 ⇔ 正式检查同判（逐轮记录只作历史；索引内容按封口门口径） ----------

def _git_repo(root: Path) -> None:
    """带基线提交的 git 仓（索引来源报告要与 HEAD 比对）。"""
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "README.md").write_text("base\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")


def _formal_report(root: Path, unit: str, paths: list[str], *, status: str = "PASS",
                   with_scope: bool = True, v2: bool = False,
                   with_staleness: bool = False) -> Path:
    """造一份正式报告，形态同 `cli_review_convert` v4 产出（`atlas review --staged` ⇒ hash_source=index）。

    `v2=True` ⇒ scope 契约 v2（`atlas review --staged` 的真实形态：逐文件带 `git_mode`）；
    `with_staleness=True` ⇒ 附审查落盘时的工作树陈旧锚（`atlas review` 的 `_write_worktree_staleness`）。
    """
    from _support import review_scope_core

    data: dict = {"schema_version": 4 if with_scope else 3, "ok": status != "FAIL",
                  "status": status, "unit": unit, "round": 1, "root": str(root),
                  "scope": "staged", "checks": [], "other": [], "expected": len(paths),
                  "reviewed": len(paths), "budget_exceeded": status == "WARN"}
    trees = None
    if with_scope:
        if v2:
            trees = review_scope_core.pin_trees(root, ["."], base="HEAD", head="INDEX",
                                                hash_source="index")
            scope = review_scope_core.build_manifest(root, paths, trees=trees, pin_refs=False,
                                                     hash_source="index", round_no=1)
            data["review_scope"] = {"manifest": "scope-manifest.json", "sha256": scope["scope_sha256"],
                                    "schema_version": 2, "hash_source": "index",
                                    "trees": scope["trees"], "files": scope["files"]}
            data["round"] = 1  # v2 的 review_round 来源轮须 ≤ 报告 round
        else:
            scope = review_scope_core.build_manifest(root, paths, base="HEAD", head="INDEX",
                                                     hash_source="index")
            data["review_scope"] = {"manifest": "scope-manifest.json", "sha256": scope["scope_sha256"],
                                    "hash_source": "index", "base": "HEAD", "head": "INDEX",
                                    "files": scope["files"]}
    if with_staleness:
        from _support import change_set
        data["worktree_staleness"] = change_set.worktree_staleness(root, unit, trees=trees)
    rdir = root / "product" / "reviews" / f"2026-12-19-impl-review-{unit}"
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "README.md").write_text("review", encoding="utf-8")
    report = rdir / "review.json"
    report.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return report


def _both_entries(root: Path, unit: str) -> tuple[str, bool, str]:
    """两个入口各读一次实态：`(进度建议 stage, 正式检查 passed, 正式检查 cause)`。"""
    from _support.workflow_finish import check_task_review_passed

    result = run(root, "--json", "progress", "--unit", unit)
    assert result.returncode == 0, result.stderr
    snap = json.loads(result.stdout)
    passed, _reason, cause = check_task_review_passed(root, unit)
    return snap["next_step"]["stage"], passed, cause


def test_workflow_git_paths_preserve_chinese_filename(tmp_path: Path) -> None:
    from _support import change_set
    from scripts.atlas_workflow import _staged_files

    _git_repo(tmp_path)
    rel = "文件.py"
    (tmp_path / rel).write_text("content\n", encoding="utf-8")
    _git(tmp_path, "add", "--", rel)

    assert staged_files(tmp_path) == [rel]
    assert _staged_files(tmp_path) == [rel]
    assert change_set.staged_files(tmp_path) == [rel]
    assert change_set.status_entries(tmp_path) == [("A ", rel)]

    unit = "T-UNICODE"
    make_in_progress(tmp_path, unit=unit, paths=[rel])
    _formal_report(tmp_path, unit, [rel])
    assert _both_entries(tmp_path, unit) == ("finish", True, "")


def test_index_source_report_drift_matches_finish_seal(tmp_path: Path) -> None:
    """M344：索引来源报告的同一路径改成新内容并重新暂存 ⇒ 进度建议回 `verify`（与 finish
    封口门同判）；摘除索引内容比对 ⇒ 本钉红。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    make_in_progress(root, unit="T-IX", paths=["src/a/**"])
    f = root / "src" / "a" / "x.py"
    f.parent.mkdir(parents=True)
    f.write_text("v1\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")
    _formal_report(root, "T-IX", ["src/a/x.py"])

    assert _both_entries(root, "T-IX") == ("finish", True, "")
    f.write_text("v2\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")
    assert _both_entries(root, "T-IX") == ("verify", False, "scope_stale")
    st = json.loads(run(root, "--json", "status", "--unit", "T-IX").stdout)["tasks"][0]
    assert st["next_action"]["stage"] == "verify"


def test_findings_only_pass_is_history_not_a_finish_ticket(tmp_path: Path) -> None:
    """M345：只有逐轮 findings 显示 PASS、未生成 review.json ⇒ 进度不得导 `finish`（与正式检查
    `no_review_report` 同判）；恢复「回退读 findings 判 finish」⇒ 本钉红。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    make_in_progress(root, unit="T-FD")
    (root / "app.py").write_text("x\n", encoding="utf-8")
    _git(root, "add", "app.py")
    add_review_round(root, "T-FD", "2026-12-19", 1)  # 只有逐轮记录，没有 review.json

    snap = json.loads(run(root, "--json", "progress", "--unit", "T-FD").stdout)
    assert snap["next_step"]["stage"] == "verify"
    assert snap["stages"]["review"]["latest"]["status"] == "PASS"  # 逐轮记录仍用于展示历史
    assert _both_entries(root, "T-FD") == ("verify", False, "no_review_report")


def test_progress_advice_and_finish_seal_agree_across_report_states(tmp_path: Path) -> None:
    """逐态对拍：除登记盲区（未暂存工作树微调）外，进度建议与正式检查结论必须一致。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    make_in_progress(root, unit="T-AG")
    f = root / "src" / "a" / "x.py"
    f.parent.mkdir(parents=True)
    f.write_text("v1\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")
    unit = "T-AG"

    # 无任何报告：两边都不到 finish
    assert _both_entries(root, unit) == ("verify", False, "no_review_report")

    report = _formal_report(root, unit, ["src/a/x.py"])
    assert _both_entries(root, unit) == ("finish", True, "")

    # 暂存面多出实审集之外的非审查路径 ⇒ 封口红，进度不得再说 finish
    other = root / "src" / "other.py"
    other.write_text("o\n", encoding="utf-8")
    _git(root, "add", "src/other.py")
    assert _both_entries(root, unit) == ("verify", False, "scope_stale")
    _git(root, "rm", "-q", "--cached", "src/other.py")
    assert _both_entries(root, unit) == ("finish", True, "")

    # 已写成 PASS 的第四轮报告也不能绕过复议签名。
    data = json.loads(report.read_text(encoding="utf-8"))
    data.update(round=4, escalation={"to": "owner", "reason": "reconsider"})
    report.write_text(json.dumps(data), encoding="utf-8")
    assert _both_entries(root, unit) == ("verify", False, "review_artifact_incomplete")
    data["escalation"]["approved_by"] = "reviewer"
    report.write_text(json.dumps(data), encoding="utf-8")
    assert _both_entries(root, unit) == ("finish", True, "")

    # 报告半截
    report.write_text("{broken", encoding="utf-8")
    assert _both_entries(root, unit) == ("verify", False, "review_artifact_incomplete")

    report.write_bytes('{"detail":"审'.encode("utf-8")[:-1])
    assert _both_entries(root, unit) == ("verify", False, "review_artifact_incomplete")

    # 报告在但未过
    _formal_report(root, unit, ["src/a/x.py"], status="WARN")
    assert _both_entries(root, unit) == ("verify", False, "review_not_passed")

    # 旧报告（无内容锚）：两边都放行
    _formal_report(root, unit, [], with_scope=False)
    assert _both_entries(root, unit) == ("finish", True, "")

    # 实审文件被取消暂存（工作树仍是改后内容）⇒ 封口红
    _formal_report(root, unit, ["src/a/x.py"])
    _git(root, "rm", "-q", "--cached", "src/a/x.py")
    assert _both_entries(root, unit) == ("verify", False, "scope_stale")

    # 实审集含 tracked 且未改的上下文文件 ⇒ 不进暂存面也放行
    _git(root, "add", "src/a/x.py")
    _formal_report(root, unit, ["src/a/x.py", "README.md"])
    assert _both_entries(root, unit) == ("finish", True, "")


def test_duplicated_scope_entries_keep_progress_and_seal_in_agreement(tmp_path: Path) -> None:
    """v4 报告 `files[]` 出现重复条目时，进度和收口都报告产物不完整。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    make_in_progress(root, unit="T-DUP")
    f = root / "src" / "a" / "x.py"
    f.parent.mkdir(parents=True)
    f.write_text("v1\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")
    report = _formal_report(root, "T-DUP", ["src/a/x.py"])
    data = json.loads(report.read_text(encoding="utf-8"))
    data["review_scope"]["files"] = data["review_scope"]["files"] * 2
    report.write_text(json.dumps(data), encoding="utf-8")

    assert _both_entries(root, "T-DUP") == ("verify", False, "review_artifact_incomplete")


def test_blob_digest_never_passes_report_data_as_git_option(tmp_path: Path) -> None:
    """报告数据拼进 `git show <SPEC>` 时不得被当成 git 选项：以 `-` 开头的 spec 不读、不执行。"""
    from _support.workflow_progress import _blob_digest

    root = make_clean_project(tmp_path)
    _git_repo(root)
    assert _blob_digest(root, "--output=x") is None
    assert _blob_digest(root, "-p") is None
    assert not (root / "x").exists()  # 守卫卸除时 `git show --output=x` 会在仓根落出文件 x


def test_staged_files_keeps_both_sides_of_rename(tmp_path: Path) -> None:
    """finish/progress 共用的暂存清单保留改名两侧（与 change_set.staged_files 同口径）。"""
    from _support import change_set

    root = tmp_path
    _git_repo(root)
    (root / "old.txt").write_text("x\n", encoding="utf-8")
    _git(root, "add", "old.txt")
    _git(root, "commit", "-qm", "old")
    _git(root, "mv", "old.txt", "new.txt")

    assert sorted(staged_files(root)) == ["new.txt", "old.txt"]
    assert sorted(change_set.staged_files(root)) == ["new.txt", "old.txt"]


def test_finish_seal_accepts_staged_rename_after_deleted_side_recorded(tmp_path: Path) -> None:
    """暂存改名（旧路径删除 + 新路径新增）：两侧都进封口清单时 finish 与进度一致放行。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    make_in_progress(root, unit="T-RN", paths=["src/a.py", "src/b.py"])
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "a.py").write_text("v1\n", encoding="utf-8")
    _git(root, "add", "src/a.py")
    _git(root, "commit", "-qm", "add a")
    _git(root, "mv", "src/a.py", "src/b.py")
    _formal_report(root, "T-RN", ["src/a.py", "src/b.py"])

    assert _both_entries(root, "T-RN") == ("finish", True, "")


# ---------- Git 文件模式与封口门（RFC-20261226-01 §2.2；M414 属本文件） ----------

def _staged_impl(root: Path, unit: str, text: str = "v1\n") -> Path:
    """已派工卡 + 暂存实现文件；返回该文件。"""
    make_in_progress(root, unit=unit, paths=["src/a/**"])
    f = root / "src" / "a" / "x.py"
    f.parent.mkdir(parents=True)
    f.write_text(text, encoding="utf-8")
    _git(root, "add", "src/a/x.py")
    return f


def _chmod_staged(root: Path, rel: str) -> None:
    """只改索引里的文件模式（blob 不变）；跨平台，不依赖文件系统权限位。"""
    _git(root, "update-index", "--chmod=+x", rel)


def test_finish_seal_rejects_mode_only_change(tmp_path: Path) -> None:
    """M414：封口门认文件模式——blob 不变、暂存模式 100644 → 100755 ⇒ `scope_stale`，回退路径点名
    「文件模式」与路径；未变的 tracked 上下文文件照旧放行。摘掉封口对模式的比对 ⇒ 本钉红。
    （进度探针受只读 git 白名单约束读不到模式 ⇒ 不判漂移、只标未证实，见 M415 组。）"""
    from _support.workflow_finish import check_task_review_passed

    root = make_clean_project(tmp_path)
    _git_repo(root)
    _staged_impl(root, "T-MD")
    _formal_report(root, "T-MD", ["src/a/x.py", "README.md"], v2=True)  # README = 未变上下文
    assert _both_entries(root, "T-MD") == ("finish", True, "")

    _chmod_staged(root, "src/a/x.py")
    assert check_task_review_passed(root, "T-MD")[::2] == (False, "scope_stale")
    why = check_task_review_passed(root, "T-MD")[1]
    assert "src/a/x.py" in why and "文件模式" in why and "README.md" not in why, why


def test_old_scope_without_mode_anchor_requires_explicit_rereview(tmp_path: Path) -> None:
    """v2 索引 scope 缺文件模式锚（M414 组；旧版审查产出的活跃报告）⇒ 无法证明暂存候选的文件模式
    经审查，进度与 finish 同判要求显式重审；把缺字段当成当前证明 ⇒ 本钉红。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    _staged_impl(root, "T-OLD")
    y = root / "src" / "a" / "y.py"
    y.write_text("y\n", encoding="utf-8")
    _git(root, "add", "src/a/y.py")
    report = _formal_report(root, "T-OLD", ["src/a/x.py", "src/a/y.py"], v2=True)
    assert _both_entries(root, "T-OLD") == ("finish", True, "")

    from _support.review_policy import manifest_digest
    data = json.loads(report.read_text(encoding="utf-8"))
    scope = data["review_scope"]
    next(item for item in scope["files"] if item["path"] == "src/a/x.py").pop("git_mode")
    scope["sha256"] = manifest_digest(scope["trees"], scope["files"])
    report.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    assert _both_entries(root, "T-OLD") == ("verify", False, "scope_stale")
    from _support.workflow_finish import check_task_review_passed
    why = check_task_review_passed(root, "T-OLD")[1]
    assert "缺 Git 文件模式锚" in why and "显式重审" in why, why
    snap = json.loads(run(root, "--json", "progress", "--unit", "T-OLD").stdout)
    summary = snap["next_step"]["summary"]
    assert "缺 Git 文件模式锚" in summary and "显式重审" in summary, summary


def test_committed_deletion_still_passes_with_mode_anchor(tmp_path: Path) -> None:
    """已提交删除保留：v2 索引报告审过暂存删除（absent / base_sha256 / 000000），该删除先提交、
    其余实现仍在暂存区 ⇒ 封口照旧放行。"""
    root = make_clean_project(tmp_path)
    _git_repo(root)
    (root / "gone.txt").write_text("g\n", encoding="utf-8")
    _git(root, "add", "gone.txt")
    _git(root, "commit", "-qm", "add gone")
    x = _staged_impl(root, "T-DEL")
    _git(root, "rm", "-q", "gone.txt")
    report = _formal_report(root, "T-DEL", ["gone.txt", "src/a/x.py"], v2=True)
    by_path = {f["path"]: f for f in json.loads(report.read_text(encoding="utf-8"))["review_scope"]["files"]}
    assert by_path["gone.txt"]["sha256"] == "absent" and by_path["gone.txt"].get("git_mode") == "000000"
    assert _both_entries(root, "T-DEL") == ("finish", True, "")

    _git(root, "commit", "-qm", "retire gone", "--", "gone.txt")  # 只提交删除；x.py 仍在暂存区
    assert _both_entries(root, "T-DEL") == ("finish", True, "")


# ---------- 进度陈旧：与收口共享只读比较（RFC-20261226-01 §2.2；M415 属本文件） ----------

def _next(root: Path, unit: str) -> dict:
    result = run(root, "--json", "progress", "--unit", unit)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["next_step"]


def test_post_review_unstaged_edit_directs_to_reconcile_staging_not_finish(tmp_path: Path) -> None:
    """M415：审后未暂存编辑——报告带审查时的工作树陈旧锚，之后改了实审文件但不 `git add`：
    进度不得再导 `finish`（finish 实际以 `review_worktree_stale` 拒绝），改导 verify 并给
    「先核对暂存再重审」指引；finish 侧同一比较点名路径。摘掉进度侧的只读比较 ⇒ 本钉红。"""
    from _support.workflow_finish import check_task_review_passed

    root = make_clean_project(tmp_path)
    _git_repo(root)
    f = _staged_impl(root, "T-ST")
    _formal_report(root, "T-ST", ["src/a/x.py"], v2=True, with_staleness=True)
    assert _both_entries(root, "T-ST") == ("finish", True, "")

    f.write_text("v2\n", encoding="utf-8")  # 审后编辑，未暂存
    assert _both_entries(root, "T-ST") == ("verify", False, "review_worktree_stale")
    nxt = _next(root, "T-ST")
    assert nxt["stage"] == "verify" and nxt["command"] == "atlas workflow verify --unit T-ST"
    assert "未暂存" in nxt["summary"] and "src/a/x.py" in nxt["summary"], nxt["summary"]
    assert "先核对暂存" in nxt["summary"] and "重新审查" in nxt["summary"], nxt["summary"]
    task = json.loads(run(root, "--json", "status", "--unit", "T-ST").stdout)["tasks"][0]
    assert task["next_action"]["stage"] == "verify" and "先核对暂存" in task["next_action"]["summary"]
    why = check_task_review_passed(root, "T-ST")[1]
    assert "审查后工作树又发生变化" in why and "src/a/x.py" in why and "先核对暂存" in why, why

    f.write_text("v1\n", encoding="utf-8")  # 不保留的编辑还原 ⇒ 回到已审状态
    assert _both_entries(root, "T-ST") == ("finish", True, "")
    f.write_text("v2\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")  # 保留的编辑纳入暂存 ⇒ 候选变了 ⇒ 须重审
    assert _both_entries(root, "T-ST") == ("verify", False, "scope_stale")
    f.write_text("v1\n", encoding="utf-8")
    _git(root, "add", "src/a/x.py")
    assert _both_entries(root, "T-ST") == ("finish", True, "")


def test_finish_advice_marks_mode_unverified_for_readonly_probe(tmp_path: Path) -> None:
    """只读 git 白名单没有模式读面（M415 组）⇒ 进度给 finish 时显式标「未证实」，不冒充已全部核对，
    也不扩大 git 权限；不带模式锚的 v1 旧报告不标。"""
    from _support import review_scope_core, workflow_progress as wp

    root = make_clean_project(tmp_path)
    _git_repo(root)
    _staged_impl(root, "T-UV")
    report = _formal_report(root, "T-UV", ["src/a/x.py"], v2=True, with_staleness=True)
    nxt = _next(root, "T-UV")
    assert nxt["stage"] == "finish", nxt
    assert "未证实" in nxt["summary"] and "文件模式" in nxt["summary"], nxt["summary"]

    scope = json.loads(report.read_text(encoding="utf-8"))["review_scope"]
    notes: list[str] = []
    assert wp._scope_drift(root, scope, ["src/a/x.py"], set(), notes=notes) == (False, "")
    assert notes and "文件模式" in notes[0], notes

    worktree = review_scope_core.build_manifest(root, ["src/a/x.py"], trees=["."],
                                                hash_source="worktree", round_no=1)
    wt_scope = {"schema_version": 2, "sha256": worktree["scope_sha256"], "hash_source": "worktree",
                "trees": worktree["trees"], "files": worktree["files"]}
    plain: list[str] = []
    assert wp._scope_drift(root, wt_scope, ["src/a/x.py"], set(), notes=plain) == (False, "")
    assert plain == []  # 未钉住提交的工作树清单不带模式锚 ⇒ 无「未证实」可标

    # 已钉住 head 提交的工作树清单带 git_mode（用已提交文件取提交树模式）
    committed = root / "src" / "a" / "base.py"
    committed.write_text("b\n", encoding="utf-8")
    _git(root, "add", "src/a/base.py")
    _git(root, "commit", "-qm", "add base")
    pinned_wt = review_scope_core.build_manifest(root, ["src/a/base.py"], trees=["."],
                                                 hash_source="worktree", head="HEAD", round_no=1)
    pwt_scope = {"schema_version": 2, "sha256": pinned_wt["scope_sha256"], "hash_source": "worktree",
                 "trees": pinned_wt["trees"], "files": pinned_wt["files"]}
    assert pwt_scope["files"][0].get("git_mode") == "100644"
    pwt_notes: list[str] = []
    assert wp._scope_drift(root, pwt_scope, ["src/a/base.py"], set(), notes=pwt_notes) == (False, "")
    assert pwt_notes and "文件模式" in pwt_notes[0], pwt_notes

    _formal_report(root, "T-UV", ["src/a/x.py"])  # v1 旧报告
    assert "未证实" not in _next(root, "T-UV")["summary"]


def test_scope_drift_marks_unverified_when_show_is_denied(tmp_path: Path, monkeypatch) -> None:
    """只读包装器未放行 `show`：索引内容读不到 ⇒ 退回路径级判断（不崩、不新增 git 调用），
    并把「未证实」交给下一步建议。"""
    from _support import workflow_progress as wp

    root = make_clean_project(tmp_path)
    _git_repo(root)
    _staged_impl(root, "T-DN")
    scope = json.loads(_formal_report(root, "T-DN", ["src/a/x.py"]).read_text(encoding="utf-8"))["review_scope"]

    def denied(*_args, **_kwargs):
        raise wp._GitChannelDenied

    monkeypatch.setattr(wp, "_blob_digest", denied)
    notes: list[str] = []
    import inspect
    assert "notes" in inspect.signature(wp._scope_drift).parameters  # 前置：未证实项有出口
    assert wp._scope_drift(root, scope, ["src/a/x.py"], set(), notes=notes) == (False, "")
    assert len(notes) == 1 and "show" in notes[0], notes  # 建议侧冠以「只读探针未证实」


def test_reviewed_worktree_edits_is_readonly_and_tree_aware(tmp_path: Path) -> None:
    """共享只读比较：按记录的工作树文件重读内容，零 git 子进程；逐树定位成员树路径；
    读不到 / 记录的是类型哨兵 ⇒ 未证实而不是已变。"""
    import subprocess

    from _support import change_set, workflow_finish
    from _support import review_scope_core as core
    from test_multi_repo_review_scope import add_member, make_root

    root = make_root(tmp_path)
    web = add_member(root)
    (web / "x.ts").write_text("v1\n", encoding="utf-8")
    _git(web, "add", "-A")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    stale = change_set.worktree_staleness(root, "T-WT", trees=trees)
    assert hasattr(workflow_finish, "reviewed_worktree_edits")  # 前置：共享只读比较存在
    assert [item["path"] for item in stale["files"]] == ["web/x.ts"]  # 作用域 = 暂存面

    def no_git(*_args, **_kwargs):
        raise AssertionError("只读比较不得调用 git 子进程")

    monkeypatch_git = subprocess.run
    subprocess.run = no_git
    try:
        assert workflow_finish.reviewed_worktree_edits(root, stale, trees=trees) == ([], [])
    finally:
        subprocess.run = monkeypatch_git

    (web / "x.ts").write_text("v2\n", encoding="utf-8")
    assert workflow_finish.reviewed_worktree_edits(root, {"files": [
        {"path": "web/x.ts", "sha256": change_set.digest(web, ["x.ts"])[0][0]["sha256"],
         "hash_mode": "sha256"}]}) == ([], [])  # 无 trees 时按单树读 ⇒ web/x.ts 不存在 ⇒ 未证实
    edited, _unconfirmed = workflow_finish.reviewed_worktree_edits(root, stale, trees=trees)
    assert edited == ["web/x.ts"]
    assert workflow_finish.reviewed_worktree_edits(root, {
        "files": [{"path": "../outside.txt", "sha256": "0" * 64, "hash_mode": "sha256"},
                  {"path": "src/a.ts", "sha256": "type:T", "hash_mode": "type"}]}) == (
        [], ["../outside.txt", "src/a.ts"])
    assert workflow_finish.reviewed_worktree_edits(root, {"sha256": "0" * 64}) == ([], [])


def test_real_review_report_drives_consistent_progress_and_finish(tmp_path: Path) -> None:
    """真实 `atlas review --staged` 产出的报告（带模式锚与工作树陈旧锚）：审后未暂存编辑时
    进度与 finish 同判，不给已知错误的 finish 指令。"""
    from test_atlas_review import SESSION_REVIEW, init_git, make_project, report_dir
    from test_atlas_review import run as run_review
    from test_atlas_review import stage

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    make_in_progress(root, unit="U", paths=["src/a.ts"])
    assert run_review(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    assert run_review(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["review_scope"]["files"][0]["git_mode"] == "100644"
    assert any(item["path"] == "src/a.ts" for item in review["worktree_staleness"]["files"])
    assert _both_entries(root, "U") == ("finish", True, "")

    (root / "src" / "a.ts").write_text("export const a = 3\n", encoding="utf-8")  # 审后未暂存编辑
    assert _both_entries(root, "U") == ("verify", False, "review_worktree_stale")
    assert "先核对暂存" in _next(root, "U")["summary"]
