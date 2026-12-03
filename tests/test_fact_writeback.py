"""RFC-20261128-01-B3 写回引擎测试（提案 §4 场景 1–11 的机器面）。

核心纯函数全覆盖（解析 fail-closed / 单元格序列 / 行编辑三操作 / 四联动 /
retire 依赖闭包〔候选文档基面，NF2〕/ 漂移逐行匹配 / attempt 台账 / 状态行推进）；
收口门集成测试以 monkeypatch 隔离差分校验（validate_prd 需要 full PRD 资产，
属 test_validators 域）——NB1（新鲜度门 allowed_extra）在 test_atlas_workflow.py
收口门族以 v4 夹具真锚覆盖。
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from _support.fact_writeback import (
    ATTEMPTS_FILE, DeltaParseError, _advance_status_line, _apply_deltas,
    _apply_retire_netting, _expiry_conflicts, _parse_domain_list,
    _retire_closure_conflicts, _sha256, _snapshot_hashes, _snapshot_span,
    _sync_readme_counts, attempts_append, attempts_load, build_snapshot_lines,
    closure_check, current_attempt, parse_domain_deltas, refresh_snapshot_block,
    register_fact_snapshot, render_preview, run_closeout_gate,
)
from _support.prd_tables import join_row_cells, split_row_cells
from _support.workflow_finish import check_task_review_passed
from _support.workflow_plan import REQUIREMENT_DOC_FILE, read_requirement_fields


def _git_repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True,
                   capture_output=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True,
                   capture_output=True)
    return tmp_path


def _make_req(root: Path, slug: str = "demo-req", *, status: str = "已确认",
              metadata: dict[str, str] | None = None) -> Path:
    req = root / "product" / "requirements" / slug
    (req / "work").mkdir(parents=True, exist_ok=True)
    lines = ["# 演示需求", ""]
    if status:
        lines.append(f"**状态**：{status}")
    for k, v in (metadata or {}).items():
        lines.append(f"**{k}**：{v}")
    lines += ["", "## Scope", "", "- 事项甲", ""]
    (req / REQUIREMENT_DOC_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    (req / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | 原文 |\n",
        encoding="utf-8")
    return req


def _make_domain(root: Path, slug: str = "demo") -> Path:
    """最小域文件：§二/§四/§五/§七 + frontmatter version + 文案表（行操作锚齐全）。"""
    prd = root / "product" / "prd"
    prd.mkdir(parents=True, exist_ok=True)
    text = "\n".join([
        "---",
        f"domain: {slug}",
        "version: 1.0.0",
        "---",
        f"# {slug} 域",
        "",
        "## 二、功能清单",
        "",
        "| 功能号 | 功能名 |",
        "|---|---|",
        "| FN-DEMO-001 | 演示功能甲 |",
        "",
        "### FN-DEMO-001 演示功能甲",
        "",
        "| 场景 | 文案 |",
        "|---|---|",
        "| 空状态 | 暂无数据 |",
        "",
        "## 四、业务规则",
        "",
        "| 规则 ID | 规则内容 | 所属功能 |",
        "|---|---|---|",
        "| DEMO-R-01 | 规则一 | FN-DEMO-001 |",
        "",
        "## 五、验收标准",
        "",
        "| AC ID | 回指规则 | 验证方式 |",
        "|---|---|---|",
        "| AC-DEMO-001 | DEMO-R-01 | MANUAL-01 |",
        "",
        "#### 结构类 AC 清单",
        "",
        "| AC ID | 结构 |",
        "|---|---|",
        "| AC-DEMO-001 | 页面初值即终态 |",
        "",
        "## 七、变更记录",
        "",
        "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |",
        "|---|---|---|---|---|",
        "| 1.0.0 | 2026-11-01 | 初版 | — | — |",
        "",
    ]) + "\n"
    path = prd / f"{slug}-prd.md"
    path.write_text(text, encoding="utf-8")
    return path


# ── 单元格序列（坑三转义模型）───────────────────────────────────────────────

def test_cells_roundtrip_with_escaped_pipe() -> None:
    row = "| a | b\\|c | d |"
    cells = split_row_cells(row)
    assert cells == ["a", "b|c", "d"]
    assert split_row_cells(join_row_cells(cells)) == cells


def test_delta_parse_ok_and_closure() -> None:
    req = "\n".join([
        "# t", "**状态**：已确认",
        "## 按域变更 delta", "",
        "### 域：demo", "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| modify | FN | FN-DEMO-001 | FN-DEMO-001 \\| 演示功能甲 | FN-DEMO-001 \\| 演示功能乙 |",
        "| add | AC | AC-DEMO-002 | | AC-DEMO-002 \\| DEMO-R-01 \\| MANUAL-02 |",
        "",
        "### 域：__global__", "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| add | RULE | __global__ | | 全局规则 |",
    ]) + "\n"
    deltas = parse_domain_deltas(req, ["demo"], True)
    assert set(deltas) == {"demo", "__global__"}
    assert deltas["demo"][0]["op"] == "modify"
    assert deltas["demo"][0]["after_cells"] == ["FN-DEMO-001", "演示功能乙"]
    assert closure_check(deltas, ["demo"], True) == []
    assert closure_check(deltas, ["demo"], False)  # __global__ 有小节但未声明全局


def test_delta_parse_failclosed_table() -> None:
    base = ["# t", "## 按域变更 delta", "", "### 域：demo", ""]
    header = "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |", "|---|---|---|---|---|"
    cases = {
        "bad_op": ["| 改 | FN | FN-DEMO-001 | | x |"],
        "bad_type": ["| add | XXX | FN-DEMO-001 | | x |"],
        "bad_id": ["| add | FN | 坏ID | | x |"],
        "dup": ["| add | FN | FN-DEMO-001 | | x |", "| add | FN | FN-DEMO-001 | | y |"],
        "bare_pipe": ["| modify | FN | FN-DEMO-001 | a | x | y |"],
        "copy_bare": ["| add | COPY | 空状态 | | x |"],
    }
    for name, rows in cases.items():
        with pytest.raises(DeltaParseError):
            parse_domain_deltas("\n".join(base + list(header) + rows) + "\n", ["demo"], False)


def test_delta_parse_missing_section_failclosed() -> None:
    with pytest.raises(DeltaParseError) as ei:
        parse_domain_deltas("# t\n**状态**：已确认\n", ["demo"], False)
    assert "按域变更" in ei.value.findings[0]


# ── D1 快照块 ────────────────────────────────────────────────────────────────

def test_snapshot_span_and_insert_point() -> None:
    text = "# t\n**状态**：已确认\n**affected_domains**：demo\n\n## Scope\n正文 **fact_snapshot**：示例\n"
    span = _snapshot_span(text.splitlines())
    assert span is None  # 围栏外首部无键行（正文命中不算——在标题后）
    refreshed = refresh_snapshot_block(text, ["**fact_snapshot**：如下", "demo：x @ abc sha256:00"])
    assert "**fact_snapshot**：如下" in refreshed
    assert refreshed.index("fact_snapshot") < refreshed.index("## Scope")


def test_register_requires_committed_tree(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _make_req(root, metadata={"affected_domains": "demo",
                                    "affects_global_fact": "否"})
    _make_domain(root)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True, capture_output=True)
    result = register_fact_snapshot(root, req)
    assert result["status"] == "registered"
    fields = read_requirement_fields(req)
    assert "fact_snapshot" in fields
    # 脏树：工作树内容 ≠ HEAD blob ⇒ 拒绝（D1 前置校验）
    _make_domain(root)  # touch（mtime 变但内容同 → sha 同）；改内容制造真脏
    (root / "product" / "prd" / "demo-prd.md").write_text(
        (root / "product" / "prd" / "demo-prd.md").read_text(encoding="utf-8") + "\n<!-- dirty -->\n",
        encoding="utf-8")
    result2 = register_fact_snapshot(root, req, force=True)
    assert result2["status"] == "rejected"
    assert any("HEAD blob" in f for f in result2["findings"])


def test_register_state_gates(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    req = _make_req(root, status="候选", metadata={"affected_domains": "demo"})
    result = register_fact_snapshot(root, req)
    assert result["status"] == "rejected" and "候选" in result["findings"][0]


# ── D3 行编辑三操作 + retire 闭包（候选文档基面，NF2）────────────────────────

def _lines() -> list[str]:
    return _make_domain(Path("/tmp")).read_text(encoding="utf-8").splitlines()


def test_apply_modify_add() -> None:
    lines = _make_domain(Path("/tmp")).read_text(encoding="utf-8").splitlines()
    deltas = [
        {"op": "modify", "target_type": "FN", "target_id": "FN-DEMO-001",
         "before_cells": ["FN-DEMO-001", "演示功能甲"],
         "after_cells": ["FN-DEMO-001", "演示功能乙"]},
        {"op": "add", "target_type": "RULE", "target_id": "DEMO-R-02",
         "before_cells": [],
         "after_cells": ["DEMO-R-02", "规则二", "FN-DEMO-001"]},
    ]
    new_lines, conflicts = _apply_deltas(lines.copy(), deltas)
    assert conflicts == []
    text = "\n".join(new_lines)
    assert "演示功能乙" in text and "DEMO-R-02" in text


def test_apply_retire_with_narrow_exception_and_closure() -> None:
    lines = _make_domain(Path("/tmp")).read_text(encoding="utf-8").splitlines()
    # retire AC ⇒ 结构类清单行窄例外顺带删
    deltas = [{"op": "retire", "target_type": "AC", "target_id": "AC-DEMO-001",
               "before_cells": [], "after_cells": []}]
    new_lines, conflicts = _apply_deltas(lines.copy(), deltas)
    assert conflicts == []
    text = "\n".join(new_lines)
    assert "AC-DEMO-001" not in text  # §五行 + 清单行都删了
    # retire RULE 而 AC 仍回指 ⇒ 闭包冲突（候选文档基面）
    deltas2 = [{"op": "retire", "target_type": "RULE", "target_id": "DEMO-R-01",
                "before_cells": [], "after_cells": []}]
    lines3 = _make_domain(Path("/tmp")).read_text(encoding="utf-8").splitlines()
    new3, _ = _apply_deltas(lines3.copy(), deltas2)
    closure = _retire_closure_conflicts(new3, deltas2)
    assert closure and "DEMO-R-01" in closure[0]


def test_retire_netting_candidate_base_nf2() -> None:
    """NF2：modify AC 去掉回指 + 同批 retire 规则 ⇒ 候选文档上无冲突。"""
    lines = _make_domain(Path("/tmp")).read_text(encoding="utf-8").splitlines()
    deltas = [
        {"op": "modify", "target_type": "AC", "target_id": "AC-DEMO-001",
         "before_cells": ["AC-DEMO-001", "DEMO-R-01", "MANUAL-01"],
         "after_cells": ["AC-DEMO-001", "DEMO-R-99", "MANUAL-01"]},
        {"op": "retire", "target_type": "RULE", "target_id": "DEMO-R-01",
         "before_cells": [], "after_cells": []},
    ]
    new_lines, conflicts = _apply_deltas(lines.copy(), deltas)
    assert conflicts == []
    assert _retire_closure_conflicts(new_lines, deltas) == []


# ── 四联动 ────────────────────────────────────────────────────────────────────

def test_readme_count_sync(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(
        "| 域 | 域级文件 | 说明 | 状态 | FN | R | AC |\n|---|---|---|---|---|---|---|\n"
        "| 演示 | `demo-prd.md` | — | 已覆盖 | 1 | 1 | 1 |\n", encoding="utf-8")
    rlines = readme.read_text(encoding="utf-8").splitlines()
    # counts 由调用面从域候选文本统计（域文件加一条 FN 行验证计数 1→2）
    domain_lines = _make_domain(tmp_path).read_text(encoding="utf-8").splitlines()
    domain_lines.append("| FN-DEMO-002 | 演示功能乙 |")
    counts = (2, 1, 1)
    new_lines, err = _sync_readme_counts(readme, rlines, "demo", counts)
    assert err is None
    assert "| 2 | 1 | 1 |" in "\n".join(new_lines)
    _, err2 = _sync_readme_counts(readme, rlines, "nope", counts)
    assert err2 and "nope" in err2


def test_expiry_precheck(tmp_path: Path) -> None:
    _make_domain(tmp_path)
    text = (_make_domain(tmp_path).read_text(encoding="utf-8")
            + "\n#### 不可验 AC 清单\n\n| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n"
              "|---|---|---|---|\n| AC-DEMO-001 | 造数不可行 | 1.0.1 | MANUAL-01 |\n")
    conflicts = _expiry_conflicts(text, "1.0.1")
    assert conflicts and "AC-DEMO-001" in conflicts[0]
    assert _expiry_conflicts(text, "1.0.0") == []


def test_advance_status_line() -> None:
    assert "**状态**：已收口" in _advance_status_line("**状态**：已拆\n")
    assert "**状态**：已收口" in _advance_status_line("**状态**：已确认\n")
    assert _advance_status_line("**状态**：已收口\n") is None
    assert _advance_status_line("无状态行\n") is None


# ── D5 attempt 台账 ──────────────────────────────────────────────────────────

def test_attempt_ledger_lifecycle(tmp_path: Path) -> None:
    req = _make_req(tmp_path)
    assert attempts_load(req) == [] and current_attempt(req) is None
    attempts_append(req, {"attempt_id": "fw-a", "domains": {
        "demo": {"status": "applied", "written_files": ["product/prd/demo-prd.md"]}}})
    attempts_append(req, {"attempt_id": "fw-b", "domains": {
        "demo": {"status": "conflict"}}})
    assert current_attempt(req)["attempt_id"] == "fw-b"
    files = {f for r in attempts_load(req) for d in (r.get("domains") or {}).values()
             for f in d.get("written_files") or []}
    assert "product/prd/demo-prd.md" in files


# ── D6 收口门（差分校验 monkeypatch 隔离）────────────────────────────────────

def _prepare_gate_fixture(root: Path) -> Path:
    """已确认 + 快照已登记（HEAD==工作树）+ delta 节 + 已拆态的落点。"""
    req = _make_req(root, metadata={"affected_domains": "demo",
                                    "affects_global_fact": "否"})
    _make_domain(root)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=root, check=True, capture_output=True)
    result = register_fact_snapshot(root, req)
    assert result["status"] == "registered", result
    # 推已拆 + 落 delta 节
    doc = req / REQUIREMENT_DOC_FILE
    text = doc.read_text(encoding="utf-8").replace("**状态**：已确认", "**状态**：已拆")
    text += "\n## 按域变更 delta\n\n### 域：demo\n\n" + "\n".join([
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| modify | FN | FN-DEMO-001 | FN-DEMO-001 \\| 演示功能甲 | FN-DEMO-001 \\| 演示功能乙 |",
    ]) + "\n"
    doc.write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "deltas"], cwd=root, check=True, capture_output=True)
    return req


def test_gate_happy_path_applies_and_advances(tmp_path: Path, monkeypatch) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "applied", gate
    assert gate["status_advanced"] is True
    prd = (root / "product" / "prd" / "demo-prd.md").read_text(encoding="utf-8")
    assert "演示功能乙" in prd
    fields = read_requirement_fields(req)
    assert fields["状态"] == "已收口"
    # 四联动①③：version bump 与来源需求 ID 都落在域文件（契约 §12.8）
    prd_text = (root / "product" / "prd" / "demo-prd.md").read_text(encoding="utf-8")
    assert "version: 1.0.1" in prd_text
    assert "**source_requirement_ids**：demo-req" in prd_text
    # 重跑幂等：已收口 ⇒ skipped
    gate2 = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate2["skipped_reason"] == "already_closed"


def test_closeout_gate_blocks_base_with_pending_increment(tmp_path: Path, monkeypatch) -> None:
    """B2：base 收口前先看谱系在途增量；有在途 ⇒ 不推进 base 状态行。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    node = req / "changes" / "CHG-20261202-01"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-01\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已确认\n**状态**：候选\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-09 | p1 | behavior | 变更 |\n\n条目总数：1\n", encoding="utf-8")
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["skipped_reason"] == "increments_pending", gate
    assert any("增量在途" in finding for finding in gate["findings"]), gate
    assert read_requirement_fields(req)["状态"] == "已拆"


def test_gate_conflict_keeps_split(tmp_path: Path, monkeypatch) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    # 制造漂移重叠：改掉现行 FN 行（before 失配）
    prd = root / "product" / "prd" / "demo-prd.md"
    prd.write_text(prd.read_text(encoding="utf-8").replace("演示功能甲", "被并行改过的名字"),
                   encoding="utf-8")
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "conflict", gate
    demo = gate["domains"]["demo"]
    assert demo["status"] == "conflict" and demo["conflicts"]
    assert read_requirement_fields(req)["状态"] == "已拆"  # 保持已拆
    assert "演示功能乙" not in prd.read_text(encoding="utf-8")  # 未写回


def test_gate_skips_incomplete_and_manual_global(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _make_req(root, status="已拆")  # 无变更包元数据
    _make_domain(root)
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["skipped_reason"] == "change_package_incomplete"
    # __global__ 降范围
    (root / "s2" / ".atlas").mkdir(parents=True)
    req2 = _make_req(root / "s2", slug="g-req", status="已拆",
                     metadata={"affected_domains": "demo", "affects_global_fact": "是"})
    _make_domain(root / "s2")
    doc = req2 / REQUIREMENT_DOC_FILE
    text = doc.read_text(encoding="utf-8")
    text += ("\n## 按域变更 delta\n\n### 域：__global__\n\n"
             "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
             "| add | RULE | __global__ | | 全局规则行 |\n\n"
             "### 域：demo\n\n"
             "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
             "| add | FN | FN-DEMO-077 | | FN-DEMO-077 \\| 全局联动新增 |\n")
    doc.write_text(text, encoding="utf-8")
    # 快照块手工补（跳过 git 前置：直接 refresh）
    from _support.fact_writeback import refresh_snapshot_block
    doc.write_text(refresh_snapshot_block(text, ["**fact_snapshot**：如下", "demo：x @ a sha256:" + "0" * 64]), encoding="utf-8")
    gate2 = run_closeout_gate(root / "s2", "product/requirements/g-req")
    assert gate2.get("domains", {}).get("__global__", {}).get(
        "skipped_reason") == "global_writeback_manual", gate2


def test_gate_children_pending(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    parent = _make_req(root, slug="parent-req", status="已拆",
                       metadata={"affected_domains": "demo", "affects_global_fact": "否"})
    _make_domain(root)
    doc = parent / REQUIREMENT_DOC_FILE
    text = doc.read_text(encoding="utf-8")
    text += ("\n## 按域变更 delta\n\n### 域：demo\n\n"
             "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
             "| add | FN | FN-DEMO-009 | | FN-DEMO-009 \\| 新功能 |")
    doc.write_text(text, encoding="utf-8")
    from _support.fact_writeback import refresh_snapshot_block
    doc.write_text(refresh_snapshot_block(
        text, ["**fact_snapshot**：如下", "demo：product/prd/demo-prd.md @ a sha256:" + "0" * 64]),
        encoding="utf-8")
    # 子需求：未收口 + parent 反指
    child = _make_req(root, slug="child-req", status="已拆",
                      metadata={"parent_requirement": "parent-req#R-01",
                                "slice_disposition": "active"})
    gate = run_closeout_gate(root, "product/requirements/parent-req")
    assert gate["skipped_reason"] == "children_pending"
    assert any("child-req" in f for f in gate["findings"])


def test_preview_warns_on_drift(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    prd = root / "product" / "prd" / "demo-prd.md"
    prd.write_text(prd.read_text(encoding="utf-8").replace("演示功能甲", "漂移后的名字"),
                   encoding="utf-8")
    text, findings = render_preview(root, "product/requirements/demo-req")
    assert "漂移" in text  # D7 先对账：顶部显式警示
    # 漂移下 delta 无法应用 ⇒ 预览如实渲染冲突摘要（不做基于快照的重建——快照无内容副本）
    assert "冲突（未应用）" in text and "演示功能甲" in text


# ── M 钉（门册登记 M271–M275）───────────────────────────────────────────────

def test_batch_duplicate_target_failclosed_M271() -> None:
    """M271：批内重复目标 fail-closed 摘除 ⇒ 重复 delta 静默 last-write-wins 钉红。"""
    req = "\n".join([
        "# t", "## 按域变更 delta", "", "### 域：demo", "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| modify | FN | FN-DEMO-001 | a | x |",
        "| modify | FN | FN-DEMO-001 | b | y |",
    ]) + "\n"
    with pytest.raises(DeltaParseError):
        parse_domain_deltas(req, ["demo"], False)


def test_children_pending_gate_M273(tmp_path: Path) -> None:
    """M273：父子切片反指门摘除 ⇒ 机器把父需求推成已收口（机器版假收口）钉红。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    parent = _make_req(root, slug="parent-req", status="已拆",
                       metadata={"affected_domains": "demo", "affects_global_fact": "否"})
    _make_domain(root)
    doc = parent / REQUIREMENT_DOC_FILE
    text = doc.read_text(encoding="utf-8") + (
        "\n## 按域变更 delta\n\n### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| add | FN | FN-DEMO-009 | | FN-DEMO-009 \\| 新功能 |")
    doc.write_text(refresh_snapshot_block(
        text, ["**fact_snapshot**：如下", "demo：product/prd/demo-prd.md @ a sha256:" + "0" * 64]),
        encoding="utf-8")
    _make_req(root, slug="child-req", status="已拆",
              metadata={"parent_requirement": "parent-req#R-01",
                        "slice_disposition": "active"})
    gate = run_closeout_gate(root, "product/requirements/parent-req")
    assert gate["skipped_reason"] == "children_pending"
    assert read_requirement_fields(parent)["状态"] == "已拆"


def test_allowed_extra_nb1_M274(tmp_path: Path) -> None:
    """M274：_scope_matches allowed_extra 摘除 ⇒ 重试被 scope_stale 拦死（NB1）。"""
    root = _git_repo(tmp_path)
    src = root / "src"
    src.mkdir()
    (src / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    # 审查发生在暂存面：src/a.ts 保持已暂存不提交（提交后即 missing）
    # v4 报告：实审集 = src/a.ts（当前内容）
    from _support import review_scope_core as scope_core
    staged = ["src/a.ts"]
    manifest = scope_core.build_manifest(root, staged, head=None, hash_source="worktree")
    review = root / "product" / "reviews" / "2026-11-29-impl-review-T-X"
    review.mkdir(parents=True)
    (review / "review.json").write_text(json.dumps({
        "status": "PASS", "ok": True, "schema_version": 4,
        "review_scope": {"sha256": manifest["scope_sha256"], "files": manifest["files"],
                         "hash_source": "worktree"},
    }), encoding="utf-8")
    # 写回文件已暂存（attempt written_files）
    prd = root / "product" / "prd"
    prd.mkdir(parents=True)
    (prd / "demo-prd.md").write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "add", "product/prd/demo-prd.md"], cwd=root, check=True,
                   capture_output=True)
    data = json.loads((review / "review.json").read_text(encoding="utf-8"))
    ok_with, _, _ = check_task_review_passed(
        root, "T-X", bug_artifacts={"product/prd/demo-prd.md"})
    assert ok_with is True
    ok_without, why, cause = check_task_review_passed(root, "T-X")
    assert ok_without is False and cause == "scope_stale"  # NB1：无 allowed_extra ⇒ 重试被拦


def test_archived_requirement_zero_action_M272(tmp_path: Path) -> None:
    """M272：归档回落零动作摘除 ⇒ 机器对不可变归档文件写回钉红。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _make_req(root, slug="arch-req", status="已拆",
                    metadata={"affected_domains": "demo", "affects_global_fact": "否"})
    _make_domain(root)
    doc = req / REQUIREMENT_DOC_FILE
    text = doc.read_text(encoding="utf-8") + (
        "\n## 按域变更 delta\n\n### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| add | FN | FN-DEMO-077 | | FN-DEMO-077 \\| 新功能 |")
    from _support.fact_writeback import refresh_snapshot_block
    doc.write_text(refresh_snapshot_block(
        text, ["**fact_snapshot**：如下", "demo：product/prd/demo-prd.md @ a sha256:" + "0" * 64]),
        encoding="utf-8")
    month = root / "product" / "requirements" / "archive" / "2026-11"
    month.mkdir(parents=True)
    req.rename(month / "arch-req")
    prd_before = (root / "product" / "prd" / "demo-prd.md").read_text(encoding="utf-8")
    gate = run_closeout_gate(root, "product/requirements/arch-req")
    assert gate["skipped_reason"] == "archived_requirement"
    assert (root / "product" / "prd" / "demo-prd.md").read_text(encoding="utf-8") == prd_before


def test_fake_closeout_warn_M275(tmp_path: Path) -> None:
    """M275：verify 假收口 WARN 摘除 ⇒ 人工手推已收口无机器见证钉红。"""
    root = _git_repo(tmp_path)
    from test_fact_writeback import _make_domain as _md
    _make_req(root, status="已收口",
              metadata={"affected_domains": "demo", "affects_global_fact": "否",
                        "fact_snapshot": "如下"})
    _md(root)
    (root / ".atlas" / "tasks").mkdir(parents=True)
    task_dir = root / ".atlas" / "tasks" / "T-FW"
    task_dir.mkdir()
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-FW", "title": "T-FW", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-01",
        "requirement_root": "product/requirements/demo-req"}), encoding="utf-8")
    (task_dir / "requirement-items.md").write_text(
        "| ID | 来源 |\n|---|---|\n| R-01 | product/requirements/demo-req#R-01 |\n",
        encoding="utf-8")
    from _support.workflow_verify import requirement_root_findings
    findings = requirement_root_findings(root)
    assert any("疑似人工假收口" in f for f in findings)


def test_skipped_domain_blocks_advance_and_warn_exempt_NFA(tmp_path: Path, monkeypatch) -> None:
    """NF-A：skipped 域（global_writeback_manual）⇒ 不推进已收口 + 人工义务清单；
    attempt 记 skipped 一等态；假收口 WARN 豁免基 = 非 skipped 域全 applied。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _make_req(root, status="已拆",
                    metadata={"affected_domains": "demo", "affects_global_fact": "是"})
    _make_domain(root)
    doc = req / REQUIREMENT_DOC_FILE
    text = doc.read_text(encoding="utf-8") + (
        "\n## 按域变更 delta\n\n### 域：__global__\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| add | RULE | __global__ | | 全局规则行 |\n\n"
        "### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| add | FN | FN-DEMO-077 | | FN-DEMO-077 \\| 全局联动新增 |")
    from _support.fact_writeback import refresh_snapshot_block
    doc.write_text(refresh_snapshot_block(
        text, ["**fact_snapshot**：如下", "demo：product/prd/demo-prd.md @ a sha256:" + "0" * 64]),
        encoding="utf-8")
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "partial" and gate["status_advanced"] is False  # skipped 阻断推进
    assert gate["domains"]["__global__"]["status"] == "skipped"
    assert gate["domains"]["__global__"]["skipped_reason"] == "global_writeback_manual"
    assert any("人工义务清单" in f for f in gate["findings"])
    assert read_requirement_fields(req)["状态"] == "已拆"
    # WARN 豁免基：非 skipped 域全 applied ⇒ 假收口 WARN 不告警
    from _support.fact_writeback import attempts_load
    rows = attempts_load(req)
    machine_seen = any(
        (r.get("domains") or {})
        and all((d or {}).get("status") == "applied"
                for d in (r.get("domains") or {}).values()
                if (d or {}).get("status") != "skipped")
        for r in rows)
    assert machine_seen is True


def test_second_delta_table_failclosed_NFD() -> None:
    """NF-D：小节内第二张 delta 表 ⇒ fail-closed（静默忽略=丢 delta）。"""
    req = "\n".join([
        "# t", "## 按域变更 delta", "", "### 域：demo", "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| add | FN | FN-DEMO-001 | | FN-DEMO-001 \\| 新 |",
        "",
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |",
        "|---|---|---|---|---|",
        "| add | FN | FN-DEMO-002 | | FN-DEMO-002 \\| 新二 |",
    ]) + "\n"
    with pytest.raises(DeltaParseError) as ei:
        parse_domain_deltas(req, ["demo"], False)
    assert any("第二张" in f for f in ei.value.findings)
