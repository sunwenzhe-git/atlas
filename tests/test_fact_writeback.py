"""RFC-20261128-01-B3 写回引擎测试（提案 §4 场景 1–11 的机器面）。

核心纯函数全覆盖（解析 fail-closed / 单元格序列 / 行编辑三操作 / 四联动 /
retire 依赖闭包〔候选文档基面，NF2〕/ 漂移逐行匹配 / attempt 台账 / 状态行推进）；
收口门集成测试以 monkeypatch 隔离差分校验（validate_facts 需要 full PRD 资产，
属 test_validators 域）——NB1（新鲜度门 allowed_extra）在 test_atlas_workflow.py
收口门族以 v4 夹具真锚覆盖。差分校验本体另有一组不打桩的用例（文件尾「差分校验真跑」），
含装配后布局的端到端。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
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
    subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=tmp_path, check=True,
                   capture_output=True)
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
    (req / REQUIREMENT_DOC_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (req / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | 原文 |\n",
        encoding="utf-8", newline="\n")
    return req


def _make_domain(root: Path, slug: str = "demo") -> Path:
    """最小域文件：§二/§四/§五/§七 + frontmatter version + 文案表（行操作锚齐全）。"""
    prd = root / "product" / "facts"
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
    path = prd / f"{slug}-facts.md"
    path.write_text(text, encoding="utf-8", newline="\n")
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
    doc = req / REQUIREMENT_DOC_FILE
    before = doc.read_bytes()
    lock = root / ".git" / "index.lock"
    lock.touch()
    try:
        failed = register_fact_snapshot(root, req)
        assert failed["status"] == "error" and "index.lock" in str(failed["findings"])
        assert doc.read_bytes() == before
    finally:
        lock.unlink()
    rel = doc.relative_to(root).as_posix()

    def git(*args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout

    staged_only = before + b"<!-- staged-only snapshot draft -->\n"
    doc.write_bytes(staged_only)
    git("add", "--", rel)
    doc.write_bytes(before)
    index_before = git("ls-files", "--stage", "--", rel)
    rejected = register_fact_snapshot(root, req)
    assert rejected["status"] == "error" and "暂存" in str(rejected["findings"]), rejected
    assert doc.read_bytes() == before
    assert git("ls-files", "--stage", "--", rel) == index_before
    assert git("show", f":{rel}") == staged_only
    assert current_attempt(req) is None
    with doc.open("ab") as handle:
        handle.write(b"<!-- later snapshot draft -->\n")
    rejected = register_fact_snapshot(root, req)
    assert rejected["status"] == "error" and "未暂存" in str(rejected["findings"]), rejected
    assert b"later snapshot draft" in doc.read_bytes()
    assert current_attempt(req) is None
    assert git("show", f":{rel}") == staged_only
    git("add", "--", rel)
    result = register_fact_snapshot(root, req)
    assert result["status"] == "registered"
    fields = read_requirement_fields(req)
    assert "fact_snapshot" in fields
    # 脏树：工作树内容 ≠ HEAD blob ⇒ 拒绝（D1 前置校验）
    _make_domain(root)  # touch（mtime 变但内容同 → sha 同）；改内容制造真脏
    (root / "product" / "facts" / "demo-facts.md").write_text(
        (root / "product" / "facts" / "demo-facts.md").read_text(encoding="utf-8") + "\n<!-- dirty -->\n",
        encoding="utf-8", newline="\n")
    result2 = register_fact_snapshot(root, req, force=True)
    assert result2["status"] == "rejected"
    assert any("HEAD blob" in f for f in result2["findings"])


def test_register_state_gates(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    req = _make_req(root, status="候选", metadata={"affected_domains": "demo"})
    result = register_fact_snapshot(root, req)
    assert result["status"] == "rejected" and "候选" in result["findings"][0]


def test_register_refuses_unmerged_index_before_first_stage(tmp_path: Path, monkeypatch) -> None:
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    req = _make_req(root, metadata={"affected_domains": "demo"})
    _make_domain(root)
    _commit_all(root)
    doc = req / REQUIREMENT_DOC_FILE
    rel = doc.relative_to(root).as_posix()
    before = doc.read_bytes()

    def git(*args: str, data: bytes | None = None) -> bytes:
        return subprocess.run(["git", *args], cwd=root, check=True,
                              input=data, capture_output=True).stdout

    base_oid = git("rev-parse", f":{rel}").decode().strip()
    ours = git("hash-object", "-w", "--stdin", data=before + b"ours\n").decode().strip()
    theirs = git("hash-object", "-w", "--stdin", data=before + b"theirs\n").decode().strip()
    conflict = [f"0 {'0' * len(base_oid)}\t{rel}"]
    conflict.extend(f"100644 {oid} {stage}\t{rel}"
                    for stage, oid in enumerate((base_oid, ours, theirs), 1))
    conflict_data = ("\n".join(conflict) + "\n").encode()
    git("update-index", "--index-info", data=conflict_data)
    index_before = git("ls-files", "--unmerged", "--", rel)
    assert len(index_before.splitlines()) == 3

    blocked = register_fact_snapshot(root, req)
    assert blocked["status"] == "error" and "索引冲突" in str(blocked["findings"]), blocked
    assert git("ls-files", "--unmerged", "--", rel) == index_before
    assert doc.read_bytes() == before and current_attempt(req) is None
    git("add", "--", rel)

    real_add = fw._git_add

    def add_with_new_conflict(*args, **kwargs):
        git("update-index", "--index-info", data=conflict_data)
        return real_add(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(fw, "_git_add", add_with_new_conflict)
        raced = register_fact_snapshot(root, req)
    assert raced["status"] == "error" and "索引冲突" in str(raced["findings"]), raced
    assert git("ls-files", "--unmerged", "--", rel) == index_before
    assert doc.read_bytes() == before and current_attempt(req) is None

    git("add", "--", rel)
    recovered = register_fact_snapshot(root, req)
    assert recovered["status"] == "registered", recovered
    assert git("show", f":{rel}") == doc.read_bytes()


# ── D3 行编辑三操作 + retire 闭包（候选文档基面，NF2）────────────────────────

def test_apply_modify_add(tmp_path: Path) -> None:
    lines = _make_domain(tmp_path).read_text(encoding="utf-8").splitlines()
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


def test_apply_retire_with_narrow_exception_and_closure(tmp_path: Path) -> None:
    lines = _make_domain(tmp_path).read_text(encoding="utf-8").splitlines()
    # retire AC ⇒ 结构类清单行窄例外顺带删
    deltas = [{"op": "retire", "target_type": "AC", "target_id": "AC-DEMO-001",
               "before_cells": ["AC-DEMO-001", "DEMO-R-01", "MANUAL-01"], "after_cells": []}]
    new_lines, conflicts = _apply_deltas(lines.copy(), deltas)
    assert conflicts == []
    text = "\n".join(new_lines)
    assert "AC-DEMO-001" not in text  # §五行 + 清单行都删了
    # retire RULE 而 AC 仍回指 ⇒ 闭包冲突（候选文档基面）
    deltas2 = [{"op": "retire", "target_type": "RULE", "target_id": "DEMO-R-01",
                "before_cells": ["DEMO-R-01", "规则一", "FN-DEMO-001"], "after_cells": []}]
    lines3 = _make_domain(tmp_path).read_text(encoding="utf-8").splitlines()
    new3, _ = _apply_deltas(lines3.copy(), deltas2)
    closure = _retire_closure_conflicts(new3, deltas2)
    assert closure and "DEMO-R-01" in closure[0]


def test_retire_without_original_cells_is_refused_and_doc_unchanged(tmp_path: Path) -> None:
    """M410：modify/retire 没有变更前原值不得覆盖或删行；预览共用判据。"""
    lines = _make_domain(tmp_path).read_text(encoding="utf-8").splitlines()
    delta = {"op": "retire", "target_type": "AC", "target_id": "AC-DEMO-001",
             "before_cells": [], "after_cells": []}
    changed, conflicts = _apply_deltas(lines.copy(), [delta])
    assert changed == lines and "变更前" in conflicts[0]


def test_retire_netting_candidate_base_nf2(tmp_path: Path) -> None:
    """NF2：modify AC 去掉回指 + 同批 retire 规则 ⇒ 候选文档上无冲突。"""
    lines = _make_domain(tmp_path).read_text(encoding="utf-8").splitlines()
    deltas = [
        {"op": "modify", "target_type": "AC", "target_id": "AC-DEMO-001",
         "before_cells": ["AC-DEMO-001", "DEMO-R-01", "MANUAL-01"],
         "after_cells": ["AC-DEMO-001", "DEMO-R-99", "MANUAL-01"]},
        {"op": "retire", "target_type": "RULE", "target_id": "DEMO-R-01",
         "before_cells": ["DEMO-R-01", "规则一", "FN-DEMO-001"], "after_cells": []},
    ]
    new_lines, conflicts = _apply_deltas(lines.copy(), deltas)
    assert conflicts == []
    assert _retire_closure_conflicts(new_lines, deltas) == []


# ── 四联动 ────────────────────────────────────────────────────────────────────

def test_readme_count_sync(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(
        "| 域 | 域级文件 | 说明 | 状态 | FN | R | AC |\n|---|---|---|---|---|---|---|\n"
        "| 演示 | `demo-facts.md` | — | 已覆盖 | 1 | 1 | 1 |\n", encoding="utf-8")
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
        "demo": {"status": "applied", "written_files": ["product/facts/demo-facts.md"]}}})
    attempts_append(req, {"attempt_id": "fw-b", "domains": {
        "demo": {"status": "conflict"}}})
    assert current_attempt(req)["attempt_id"] == "fw-b"
    files = {f for r in attempts_load(req) for d in (r.get("domains") or {}).values()
             for f in d.get("written_files") or []}
    assert "product/facts/demo-facts.md" in files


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


@pytest.mark.parametrize("fail_second", [False, True])
def test_shared_counts_and_partial_domain_retry(tmp_path: Path, monkeypatch, fail_second: bool) -> None:
    from _support import fact_writeback as fw

    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _make_req(root, metadata={"affected_domains": "demo, other", "affects_global_fact": "否"})
    demo = _make_domain(root)
    other = _make_domain(root, "other")
    other.write_text(other.read_text(encoding="utf-8").replace("DEMO", "OTHER"), encoding="utf-8")
    readme = demo.parent / "README.md"
    readme.write_text("".join(f"| {s} | {s}-facts.md | — | 已覆盖 | 1 | 1 | 1 |\n"
                             for s in ("demo", "other")), encoding="utf-8")
    _commit_all(root)
    assert register_fact_snapshot(root, req)["status"] == "registered"
    with (req / REQUIREMENT_DOC_FILE).open("a", encoding="utf-8") as doc:
        doc.write("\n## 按域变更 delta\n")
        for slug in ("demo", "other"):
            fn = f"FN-{slug.upper()}-002"
            doc.write(f"\n### 域：{slug}\n\n| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n"
                      f"|---|---|---|---|---|\n| add | FN | {fn} | | {fn} \\| 新功能 |\n")
    _commit_all(root)
    req_rel = req.relative_to(root).as_posix()
    readme_rel = readme.relative_to(root).as_posix()
    demo_rel = demo.relative_to(root).as_posix()
    other_rel = other.relative_to(root).as_posix()

    def validate(_root, written):
        return (["other invalid"] if fail_second and other_rel in written else [], [])

    monkeypatch.setattr(fw, "_differential_validate", validate)
    gate = run_closeout_gate(root, req_rel)
    if fail_second:
        assert gate["status"] == "partial", gate
        assert readme.read_text(encoding="utf-8").count("| 2 | 1 | 1 |") == 1
        assert set(gate["written_files"]) == {readme_rel, demo_rel}
        original = demo.read_bytes()
        fail_second = False
        demo.write_bytes(original + b"local edit\n")
        blocked = run_closeout_gate(root, req_rel)
        assert not blocked["status_advanced"] and demo.read_bytes() == original + b"local edit\n"
        demo.write_bytes(original)
        counted = readme.read_bytes()
        readme.write_bytes(counted.replace(b"| 2 |", b"| 9 |"))
        assert run_closeout_gate(root, req_rel)["status"] == "conflict"
        readme.write_bytes(counted)
        gate = run_closeout_gate(root, req_rel)
        assert demo.read_bytes() == original
    assert gate["status"] == "applied" and gate["status_advanced"], gate
    assert readme.read_text(encoding="utf-8").count("| 2 | 1 | 1 |") == 2
    assert subprocess.check_output(["git", "show", f":{readme_rel}"], cwd=root) == readme.read_bytes()
    assert fw.attempt_written_files(root, req_rel) == {readme_rel, demo_rel, other_rel}


def test_initial_snapshot_preserves_independently_staged_requirement(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    req = _make_req(root, metadata={"affected_domains": "demo"})
    _make_domain(root)
    _commit_all(root)
    doc = req / REQUIREMENT_DOC_FILE
    rel = doc.relative_to(root).as_posix()
    original = doc.read_bytes()
    doc.write_bytes(original + b"staged draft\n")
    subprocess.run(["git", "add", "--", rel], cwd=root, check=True)
    doc.write_bytes(original + b"unstaged draft\n")
    result = register_fact_snapshot(root, req)
    assert result["status"] == "error" and "索引" in str(result["findings"])
    assert doc.read_bytes() == original + b"unstaged draft\n"
    assert subprocess.check_output(["git", "show", f":{rel}"], cwd=root) == original + b"staged draft\n"


def test_gate_happy_path_applies_and_advances(tmp_path: Path, monkeypatch) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "applied", gate
    assert gate["status_advanced"] is True
    prd = (root / "product" / "facts" / "demo-facts.md").read_text(encoding="utf-8")
    assert "演示功能乙" in prd
    fields = read_requirement_fields(req)
    assert fields["状态"] == "已收口"
    # 四联动①③：version bump 与来源需求 ID 都落在域文件（契约 §12.8）
    prd_text = (root / "product" / "facts" / "demo-facts.md").read_text(encoding="utf-8")
    assert "version: 1.0.1" in prd_text
    assert "**source_requirement_ids**：demo-req" in prd_text
    # 重跑幂等：已收口 ⇒ skipped
    gate2 = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate2["skipped_reason"] == "already_closed"


def _rewrite_base_with_marker(base: Path, node: Path, *, body_note: str = "",
                              bare: bool = False, stage: bool = False, root: Path | None = None) -> str:
    """按 RFC-20261228-01 把变更语义重写进 base/requirement.md 并附加来源 marker。"""
    import _support.fact_writeback as fw
    doc = base / "requirement.md"
    marker = (fw.merged_change_marker(node.name) if bare
              else fw.merged_change_marker(node.name, fw.change_doc_sha256(node / "requirement.md")))
    text = doc.read_text(encoding="utf-8").rstrip("\n")
    if body_note:
        text += f"\n\n{body_note}"
    text += f"\n\n{marker}\n"
    doc.write_text(text, encoding="utf-8", newline="\n")
    if stage and root is not None:
        subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                       check=True, capture_output=True)
    return marker


def test_change_closeout_merges_into_base_single_fact(tmp_path: Path, monkeypatch) -> None:
    """M395 / M411：未重写 base 拦截且零域写盘；重写带 sha256 marker 后并入 items、不追加变更节、幂等。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    base_gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert base_gate["status_advanced"] is True, base_gate
    node = base / "changes" / "CHG-20261202-01"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-01\n\n"
        "**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n"
        "**基线需求状态**：已收口\n"
        "**状态**：已拆\n"
        "**affected_domains**：demo\n"
        "**affects_global_fact**：否\n"
        "**fact_snapshot**：—\n\n"
        "> 审计台账：`record.json`；证据正文唯一住址：`work/变更请求.md`。\n\n"
        "**变更原因**：把演示功能乙改名为演示功能丙。\n\n"
        "## 1. 背景与目标\n\n把演示功能乙改名为演示功能丙。\n\n"
        "## Delta 计算规则\n\n保留原文标题。\n\n"
        "## 按域变更 delta\n\n### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| modify | FN | FN-DEMO-001 | FN-DEMO-001 \\| 演示功能乙 | FN-DEMO-001 \\| 演示功能丙 |\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-02 | p2 | 变更 | 变更后的条目原文 |\n\n条目总数：1\n", encoding="utf-8")
    rel = node.relative_to(root).as_posix()
    before_facts = (root / "product" / "facts" / "demo-facts.md").read_bytes()
    # 未重写 base ⇒ 预检直返 conflict、零域写盘、不推进（M395）
    unrewritten = run_closeout_gate(root, rel)
    assert unrewritten["status"] == "conflict" and not unrewritten["status_advanced"], unrewritten
    assert unrewritten["conflict_code"] == "base_rewrite_required"
    assert (root / "product" / "facts" / "demo-facts.md").read_bytes() == before_facts
    assert "## 变更 CHG-20261202-01" not in (base / "requirement.md").read_text(encoding="utf-8")
    # 语义重写 base 并带 sha256 marker，但不暂存 ⇒ precheck 返回 base_merge_unstaged
    marker = _rewrite_base_with_marker(base, node, body_note="演示功能丙已生效。")
    unstaged = run_closeout_gate(root, rel)
    assert unstaged["status"] == "conflict" and unstaged["conflict_code"] == "base_merge_unstaged", unstaged
    doc = base / REQUIREMENT_DOC_FILE
    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    before = {p: p.read_bytes() for p in (
        node / REQUIREMENT_DOC_FILE, base / REQUIREMENT_DOC_FILE, base / "items.md",
        root / "product" / "facts" / "demo-facts.md",
    )}
    # 域已写入、尚未暂存时并入 base 失败：恢复本轮，不能将失败写成已应用（M411）。
    def fail_merge(*args, **kwargs):
        assert "演示功能丙" in (root / "product/facts/demo-facts.md").read_text(encoding="utf-8")
        raise OSError("模拟并入失败")

    with monkeypatch.context() as patch:
        patch.setattr(fw, "merge_change_into_base", fail_merge)
        index = subprocess.check_output(["git", "write-tree"], cwd=root)
        broken = run_closeout_gate(root, rel)
        assert not broken["status_advanced"] and broken["status"] == "error", broken
        assert "模拟并入失败" in str(broken["findings"])
        assert all(p.read_bytes() == data for p, data in before.items())
        assert current_attempt(node) is None and subprocess.check_output(["git", "write-tree"], cwd=root) == index
    lock = root / ".git" / "index.lock"
    lock.touch()
    try:
        failure = run_closeout_gate(root, rel)
        assert failure["status"] == "error" and "index.lock" in str(failure["findings"]), failure
        assert not failure["status_advanced"] and current_attempt(node) is None
        assert all(p.read_bytes() == data for p, data in before.items())
    finally:
        lock.unlink()
    with doc.open("ab") as handle:
        handle.write(b"<!-- reviewer's unstaged base edit -->\n")
    blocked = run_closeout_gate(root, rel)
    assert blocked["status"] == "conflict" and blocked["conflict_code"] == "base_merge_unstaged", blocked
    assert current_attempt(node) is None and b"reviewer's unstaged base edit" in doc.read_bytes()
    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    draft = node / REQUIREMENT_DOC_FILE
    with draft.open("ab") as handle:
        handle.write(b"<!-- later child draft -->\n")
    # 变更稿正文改动后 sha256 失配 ⇒ base_merge_source_stale
    stale = run_closeout_gate(root, rel)
    assert stale["status"] == "conflict" and stale["conflict_code"] == "base_merge_source_stale", stale
    # 还原源稿改动后再收口 ⇒ 通过且不追加 ## 变更 节
    draft.write_bytes(before[draft])
    subprocess.run(["git", "add", "--", draft.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    gate = run_closeout_gate(root, rel)
    assert gate["status_advanced"] is True, gate
    base_text = (base / "requirement.md").read_text(encoding="utf-8")
    assert "## 变更 CHG-20261202-01" not in base_text
    assert "演示功能丙已生效。" in base_text
    assert marker in base_text
    base_items = (base / "items.md").read_text(encoding="utf-8")
    assert "| R-02 | p2 | 变更 | 变更后的条目原文 |" in base_items
    assert "条目总数：2" in base_items
    # 收口推进 **状态** 为 已收口 后，change_doc_sha256 不变，幂等不自撞 stale
    assert read_requirement_fields(node)["状态"] == "已收口"
    assert fw.verify_change_merged_into_base(root, base, node)["status"] == "ok"
    assert fw.merge_change_into_base(root, node)["merged"] is False
    gate2 = run_closeout_gate(root, rel)
    assert gate2["skipped_reason"] == "already_closed"
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_text
    assert (base / "items.md").read_text(encoding="utf-8") == base_items


def test_change_closeout_merge_fail_closed_on_items_conflict(tmp_path: Path, monkeypatch) -> None:
    """并入 items 冲突/结构非法 ⇒ fail-closed：不写 base、不推进已收口。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    assert run_closeout_gate(root, "product/requirements/demo-req")["status_advanced"] is True
    node = base / "changes" / "CHG-20261202-01"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-01\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已收口\n"
        "**状态**：已拆\n**affected_domains**：demo\n"
        "**affects_global_fact**：否\n**fact_snapshot**：—\n\n"
        "## 按域变更 delta\n\n### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| modify | FN | FN-DEMO-001 | FN-DEMO-001 \\| 演示功能乙 | FN-DEMO-001 \\| 演示功能丙 |\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-01 | p1 | §1 | 与 base 不同的改写 |\n\n条目总数：1\n", encoding="utf-8")
    before_doc = (base / "requirement.md").read_bytes()
    gate = run_closeout_gate(root, "product/requirements/demo-req/changes/CHG-20261202-01")
    assert gate["status_advanced"] is False, gate
    assert any("并入 base 失败" in finding for finding in gate["findings"]), gate
    assert (base / "requirement.md").read_bytes() == before_doc
    assert read_requirement_fields(node)["状态"] == "已拆"


def test_sync_closed_changes_into_base_backfills_legacy_closed_node(tmp_path: Path) -> None:
    """存量修复：未重写 base 的已收口节点报冲突；含历史手工节者只补裸 marker 并入条目且幂等。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    node = base / "changes" / "CHG-20261202-02"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-02\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已拆\n"
        "**状态**：已收口\n\n## 1. 背景与目标\n\n存量已收口变更正文。\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-03 | p3 | 存量 | 存量已收口条目 |\n\n条目总数：1\n", encoding="utf-8")
    unrewritten = fw.sync_closed_changes_into_base(root, base)
    assert unrewritten["merged"] == [] and any("base_rewrite_required" in e for e in unrewritten["errors"])
    # 模拟存量手工 `## 变更 <CHG-id>` 节：仅补裸 marker + 条目，不重复追加正文
    doc = base / "requirement.md"
    doc.write_text(doc.read_text(encoding="utf-8") + "\n## 变更 CHG-20261202-02\n\n历史手工内容。\n",
                   encoding="utf-8")
    first = fw.sync_closed_changes_into_base(root, base)
    assert first["merged"] == ["CHG-20261202-02"], first
    assert first["warnings"]
    after = doc.read_text(encoding="utf-8")
    assert after.count("## 变更 CHG-20261202-02") == 1 and "历史手工内容。" in after
    assert "<!-- atlas:merged-change:CHG-20261202-02 -->" in after
    base_items = (base / "items.md").read_text(encoding="utf-8")
    assert "| R-03 | p3 | 存量 | 存量已收口条目 |" in base_items
    assert "条目总数：2" in base_items
    second = fw.sync_closed_changes_into_base(root, base)
    assert second["merged"] == [] and not second["files"], second
    assert doc.read_text(encoding="utf-8") == after


def test_already_closed_gate_sync_backfills_and_records_attempt(
        tmp_path: Path, monkeypatch) -> None:
    """存量补并：already_closed 分支写入 base 并记入 attempt（不留无主暂存物）。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    assert run_closeout_gate(root, "product/requirements/demo-req")["status_advanced"] is True
    node = base / "changes" / "CHG-20261202-02"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-02\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已拆\n"
        "**状态**：已收口\n\n## 1. 背景与目标\n\n已收口存量正文。\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-03 | p3 | 存量 | 已收口存量条目 |\n\n条目总数：1\n", encoding="utf-8")
    rel = "product/requirements/demo-req/changes/CHG-20261202-02"
    doc = base / REQUIREMENT_DOC_FILE
    doc.write_text(doc.read_text(encoding="utf-8") + "\n## 变更 CHG-20261202-02\n\n已收口存量正文。\n",
                   encoding="utf-8")
    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    edited = b"<!-- editor wrote after merge -->"
    git_add = fw._git_add

    def stage_with_competing_edit(stage_root: Path, files: list[str], *, validate) -> None:
        try:
            git_add(stage_root, files, validate=validate)
        except RuntimeError:
            with doc.open("ab") as handle:
                handle.write(edited + b"\n")
            raise

    lock = root / ".git" / "index.lock"
    lock.touch()
    try:
        with monkeypatch.context() as stage_patch:
            stage_patch.setattr(fw, "_git_add", stage_with_competing_edit)
            failure = run_closeout_gate(root, rel)
        assert "index.lock" in str(failure["findings"]), failure
        assert "写盘后内容变化" in str(failure["findings"]), failure
        assert edited in doc.read_bytes()
        assert not failure["written_files"] and not attempts_load(node)
    finally:
        lock.unlink()
    blocked = run_closeout_gate(root, rel)
    assert "未暂存" in str(blocked["findings"]) and not blocked["written_files"], blocked
    assert edited in doc.read_bytes() and not attempts_load(node)
    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    gate = run_closeout_gate(root, rel)
    assert gate["skipped_reason"] == "already_closed"
    rel_base_doc = "product/requirements/demo-req/requirement.md"
    rel_base_items = "product/requirements/demo-req/items.md"
    assert {rel_base_doc, rel_base_items} <= set(gate["written_files"])
    assert "已收口存量正文。" in (base / "requirement.md").read_text(encoding="utf-8")
    assert edited in doc.read_bytes()
    assert "R-03" in (base / "items.md").read_text(encoding="utf-8")
    rows = attempts_load(node)
    assert any(rel_base_doc in (row.get("merged_files") or []) for row in rows)
    count = len(rows)
    gate2 = run_closeout_gate(root, rel)
    assert gate2.get("skipped_reason") == "already_closed"
    assert len(attempts_load(node)) == count


def test_already_closed_gate_recovers_marker_without_attempt(
        tmp_path: Path, monkeypatch) -> None:
    """崩溃/部分成功重试：marker 已在 base 但无 attempt ⇒ owned_files 补齐台账。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    assert run_closeout_gate(root, "product/requirements/demo-req")["status_advanced"] is True
    node = base / "changes" / "CHG-20261202-03"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-03\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已拆\n"
        "**状态**：已收口\n\n## 1. 背景与目标\n\n已并入但缺 attempt。\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-05 | p5 | 补 | 补并条目 |\n\n条目总数：1\n", encoding="utf-8")
    doc = base / "requirement.md"
    doc.write_text(
        doc.read_text(encoding="utf-8")
        + "\n## 变更 CHG-20261202-03\n\n已并入但缺 attempt。\n\n"
        + "<!-- atlas:merged-change:CHG-20261202-03 -->\n", encoding="utf-8")
    rel = "product/requirements/demo-req/changes/CHG-20261202-03"
    staged_before = subprocess.run(["git", "diff", "--cached", "--binary"], cwd=root,
                                   check=True, capture_output=True).stdout
    blocked = run_closeout_gate(root, rel)
    assert "未暂存" in str(blocked["findings"]) and not blocked["written_files"], blocked
    assert not attempts_load(node) and "<!-- atlas:merged-change:" in doc.read_text(encoding="utf-8")
    assert subprocess.run(["git", "diff", "--cached", "--binary"], cwd=root,
                          check=True, capture_output=True).stdout == staged_before
    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    gate = run_closeout_gate(root, rel)
    assert gate["skipped_reason"] == "already_closed"
    assert "product/requirements/demo-req/requirement.md" in gate["written_files"]
    assert "R-05" in (base / "items.md").read_text(encoding="utf-8")
    rows = attempts_load(node)
    assert any("product/requirements/demo-req/requirement.md"
               in (row.get("merged_files") or []) for row in rows)


def test_merge_detects_manual_heading_without_duplicate_body(tmp_path: Path) -> None:
    """旧仓已手工并入同名 `## 变更` 节 ⇒ 只补 marker + 条目，不重复追加正文。"""
    root = _git_repo(tmp_path)
    # 独立最小 base（不经 gate），避免 git/快照依赖
    base = root / "product" / "requirements" / "demo-req"
    base.mkdir(parents=True)
    (base / "requirement.md").write_text(
        "# 演示需求\n\n**状态**：已收口\n\n## 变更 CHG-20261202-01\n\n手工内容。\n",
        encoding="utf-8")
    (base / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | 原文 |\n\n条目总数：1\n",
        encoding="utf-8")
    node = base / "changes" / "CHG-20261202-01"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-01\n\n**类型**：需求变更\n**状态**：已收口\n\n"
        "## 1. 背景与目标\n\n机器内容。\n", encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-04 | p4 | 新增 | 新条目 |\n\n条目总数：1\n",
        encoding="utf-8")
    import _support.fact_writeback as fw
    # allow_legacy_heading=False（新变更收口）：贴手工标题也不得绕过 sha256 marker
    blocked = fw.merge_change_into_base(root, node, allow_legacy_heading=False)
    assert blocked["status"] == "conflict" and blocked["code"] == "base_rewrite_required"
    # allow_legacy_heading=True（存量已收口回填）：只补裸 marker + 条目，不重复正文
    result = fw.merge_change_into_base(root, node, allow_legacy_heading=True)
    assert result["manual_detected"] is True
    assert result["warnings"]
    text = (base / "requirement.md").read_text(encoding="utf-8")
    assert text.count("## 变更 CHG-20261202-01") == 1
    assert "手工内容。" in text and "机器内容。" not in text
    assert "<!-- atlas:merged-change:CHG-20261202-01 -->" in text
    assert "R-04" in (base / "items.md").read_text(encoding="utf-8")


def test_finish_json_runs_writeback_gate(tmp_path: Path, monkeypatch, capsys) -> None:
    """`finish --json` 必须触发收口门、回传 writeback_gate 且真实并入 base。"""
    from scripts import atlas_workflow as workflow
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    node = base / "changes" / "CHG-20261202-01"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261202-01\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已拆\n"
        "**状态**：已拆\n**affected_domains**：demo\n"
        "**affects_global_fact**：否\n**fact_snapshot**：—\n\n"
        "## 1. 背景与目标\n\nJSON finish 并入正文。\n\n"
        "## 按域变更 delta\n\n### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| modify | FN | FN-DEMO-001 | FN-DEMO-001 \\| 演示功能甲 | FN-DEMO-001 \\| 演示功能乙 |\n",
        encoding="utf-8")
    (node / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        "| R-02 | p2 | 变更 | JSON 并入条目 |\n\n条目总数：1\n", encoding="utf-8")
    rel_node = "product/requirements/demo-req/changes/CHG-20261202-01"
    task_dir = root / ".atlas" / "tasks" / "T-J"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-J", "title": "T-J", "status": "todo", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-11-22",
        "requirement_root": rel_node,
    }), encoding="utf-8")
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    monkeypatch.setattr(workflow, "_finish_change_backflow", lambda *a, **k: None)
    _rewrite_base_with_marker(base, node, body_note="JSON finish 并入正文。", stage=True, root=root)
    fake_res = {
        "bug_backflow": {"applicable": False},
        "e2e_precondition": {"status": "SKIP", "reason": ""},
        "structure_freshness": {"status": "SKIP", "reason": ""},
        "impact_reconcile": {"status": "skip", "skip_reason": []},
        "archived": {"status": "ok", "path": "p"},
        "requirement_closeout": {
            "product_fact_writeback": "required", "all_cards_closed": True,
            "requirement_status_target": "已收口", "findings": []},
        "completed_tasks": 1, "total_tasks": 1, "all_done": True,
    }
    monkeypatch.setattr(workflow, "finish_task", lambda *a, **k: fake_res)
    args = argparse.Namespace(unit="T-J", json=True, dry_run=False, force=False)
    rc = workflow.cmd_finish(args, root)
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["writeback_gate"]["status_advanced"] is True, payload["writeback_gate"]
    base_text = (base / "requirement.md").read_text(encoding="utf-8")
    assert "## 变更 CHG-20261202-01" not in base_text and "JSON finish 并入正文。" in base_text
    assert "<!-- atlas:merged-change:CHG-20261202-01 sha256:" in base_text
    assert "R-02" in (base / "items.md").read_text(encoding="utf-8")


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


def test_empty_before_never_overwrites_parallel_edit(tmp_path: Path) -> None:
    """M410：空 before 遇并行修订必须冲突，不能覆盖事实。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    doc = req / REQUIREMENT_DOC_FILE
    doc.write_text(doc.read_text(encoding="utf-8").replace(r"FN-DEMO-001 \| 演示功能甲", ""), encoding="utf-8")
    fact = root / "product/facts/demo-facts.md"
    fact.write_text(fact.read_text(encoding="utf-8").replace("演示功能甲", "并行修订"), encoding="utf-8")
    subprocess.run(["git", "commit", "-qam", "parallel"], cwd=root, check=True)
    original = fact.read_bytes()
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert not gate["status_advanced"] and fact.read_bytes() == original, gate
    assert "变更前" in str(gate)
    preview, findings = render_preview(root, "product/requirements/demo-req")
    assert "变更前" in str(findings) + preview


def test_gate_conflict_keeps_split(tmp_path: Path, monkeypatch) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    # 制造漂移重叠：改掉现行 FN 行（before 失配）
    prd = root / "product" / "facts" / "demo-facts.md"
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
        text, ["**fact_snapshot**：如下", "demo：product/facts/demo-facts.md @ a sha256:" + "0" * 64]),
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
    prd = root / "product" / "facts" / "demo-facts.md"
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
        text, ["**fact_snapshot**：如下", "demo：product/facts/demo-facts.md @ a sha256:" + "0" * 64]),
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
    (review / "README.md").write_text("review", encoding="utf-8")
    (review / "review.json").write_text(json.dumps({
        "status": "PASS", "ok": True, "schema_version": 4,
        "unit": "T-X", "round": 1, "root": str(root), "scope": "staged",
        "expected": 1, "reviewed": 1, "checks": [], "other": [],
        "review_scope": {"manifest": "scope-manifest.json", "sha256": manifest["scope_sha256"],
                         "files": manifest["files"],
                         "hash_source": "worktree"},
    }), encoding="utf-8")
    # 写回文件已暂存（attempt written_files）
    prd = root / "product" / "facts"
    prd.mkdir(parents=True)
    (prd / "demo-facts.md").write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "add", "product/facts/demo-facts.md"], cwd=root, check=True,
                   capture_output=True)
    data = json.loads((review / "review.json").read_text(encoding="utf-8"))
    ok_with, _, _ = check_task_review_passed(
        root, "T-X", bug_artifacts={"product/facts/demo-facts.md"})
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
        text, ["**fact_snapshot**：如下", "demo：product/facts/demo-facts.md @ a sha256:" + "0" * 64]),
        encoding="utf-8")
    month = root / "product" / "requirements" / "archive" / "2026-11"
    month.mkdir(parents=True)
    req.rename(month / "arch-req")
    prd_before = (root / "product" / "facts" / "demo-facts.md").read_text(encoding="utf-8")
    gate = run_closeout_gate(root, "product/requirements/arch-req")
    assert gate["skipped_reason"] == "archived_requirement"
    assert (root / "product" / "facts" / "demo-facts.md").read_text(encoding="utf-8") == prd_before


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
    """M412 / NF-A：skipped 域（global_writeback_manual）⇒ 不推进已收口 + 人工义务清单；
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
        text, ["**fact_snapshot**：如下", "demo：product/facts/demo-facts.md @ a sha256:" + "0" * 64]),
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
    fact = root / "product/facts/demo-facts.md"
    original = fact.read_bytes()
    retry = run_closeout_gate(root, "product/requirements/demo-req")
    assert retry["domains"]["demo"]["status"] == "applied", retry
    assert fact.read_bytes() == original and retry["written_files"] == []
    fact.write_bytes(original + b"\nmanual edit\n")
    changed = run_closeout_gate(root, "product/requirements/demo-req")
    assert changed["domains"]["demo"]["status"] == "conflict"
    assert fact.read_bytes().endswith(b"manual edit\n")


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


# ── D6 收口门：差分校验真跑（issue #93）──────────────────────────────────────
#
# 上面的收口门用例把 `_differential_validate` 整体打桩成「无新 FAIL」，等于差分校验本体从未被
# 跑过——它按项目根找 `validators/validate_facts.py`，而项目根下有该目录的只有 Atlas 源仓自身，
# 装配后的业务仓（校验器在 `.atlas/validators/`）每个域都会被判 failed。下面这组不打桩。

PKG_ROOT = Path(__file__).resolve().parents[1]


def _commit_all(root: Path) -> None:
    for argv in (["git", "add", "-A"], ["git", "commit", "-qm", "snapshot"]):
        subprocess.run(argv, cwd=root, check=True, capture_output=True)


def _run_installed_gate(proj: Path) -> dict:
    """用**装配副本**（`<项目根>/.atlas/`）跑收口门：独立进程、`_support` 只从装配目录导入。"""
    code = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "import _support.fact_writeback as fw\n"
        "pkg = Path(sys.argv[2]).resolve()\n"
        "assert Path(fw.__file__).resolve().is_relative_to(pkg), fw.__file__\n"
        "gate = fw.run_closeout_gate(sys.argv[1], 'product/requirements/demo-req')\n"
        "print(json.dumps(gate, ensure_ascii=False))\n"
    )
    env = dict(os.environ, PYTHONPATH=str(proj / ".atlas"))
    r = subprocess.run([sys.executable, "-c", code, str(proj), str(proj / ".atlas")],
                       cwd=str(proj / ".atlas"), env=env, capture_output=True, text=True,
                       timeout=120)
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-800:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_differential_validate_locates_validator_from_package(tmp_path: Path) -> None:
    """校验器按**运行中代码所在的包**定位：项目根下没有 `validators/` 也必须能跑。

    变异 **M349**（issue #93 逃逸案，D131 闭环）：把 `_locate_facts_validator` 退回
    「按项目根找 `validators/validate_prd.py`」（#93 修前形态）⇒ 本夹具项目根无
    `validators/` ⇒ 定位返回 None ⇒ `env_errs` 非空 ⇒ 本钉红。这正是装配后业务仓
    「每域判 failed、PRD 不落盘」的直接成因；还原后逐字节一致、复绿。
    """
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    assert not (root / "validators").is_dir()      # 夹具 = 项目根无 validators/ 的装配后形态
    _make_domain(root)
    _commit_all(root)
    new_fails, env_errs = fw._differential_validate(root, {})
    assert env_errs == [], env_errs
    assert new_fails == []


def test_differential_validate_reports_only_new_fail(tmp_path: Path) -> None:
    """差分归因：基线已有的 FAIL 不算，候选文件**新引入**的 FAIL 才记红。"""
    import _support.fact_writeback as fw
    from test_validators import mk_prd
    root = _git_repo(tmp_path)
    mk_prd(root)
    _commit_all(root)
    rel = "product/facts/demo-facts.md"
    good = (root / rel).read_text(encoding="utf-8")
    new_fails, env_errs = fw._differential_validate(root, {rel: good + "\n"})
    assert env_errs == [] and new_fails == [], (env_errs, new_fails)
    broken = good.replace("`DEMO-R-001` |", "`DEMO-R-999` |", 1)   # AC 回指不存在的规则
    assert broken != good
    new_fails, env_errs = fw._differential_validate(root, {rel: broken})
    assert env_errs == [] and new_fails, (env_errs, new_fails)


def test_differential_validate_validator_crash_is_env_error(tmp_path: Path, monkeypatch) -> None:
    """校验器没跑起来（崩溃）≠ 没有新 FAIL：必须按环境错误上报，不得放行候选。

    打的是 `_run_validator` 这一层（不是标准库 `subprocess.run`）：后者会连
    `git checkout-index` 一起替换，靠包装器转发才不出事。
    """
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    _make_domain(root)
    _commit_all(root)
    real_run = fw._run_validator

    def crashing(validator, tree):
        raise RuntimeError("差分校验校验器未能运行（exit 1）：SyntaxError: invalid syntax")

    monkeypatch.setattr(fw, "_run_validator", crashing)
    new_fails, env_errs = fw._differential_validate(
        root, {"product/facts/demo-facts.md": "# 候选\n"})
    assert new_fails == []
    assert env_errs and "SyntaxError" in env_errs[0], env_errs
    monkeypatch.setattr(fw, "_run_validator", real_run)


def test_gate_env_error_is_skipped_not_failed(tmp_path: Path, monkeypatch) -> None:
    """差分校验的环境前置不满足（如项目不是 git 仓）⇒ 域记 skipped + 人工义务，不冒充域内容失败。"""
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    monkeypatch.setattr(fw, "_differential_validate",
                        lambda root, written: ([], ["候选树物化失败：not a git repository"]))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    demo = gate["domains"]["demo"]
    assert demo["status"] == "skipped", demo
    assert demo["skipped_reason"] == "differential_env_unavailable"
    assert "候选树物化失败" in demo["reason"]
    assert gate["status_advanced"] is False
    assert "演示功能乙" not in (root / "product/facts/demo-facts.md").read_text(encoding="utf-8")
    assert read_requirement_fields(req)["状态"] == "已拆"
    assert any("demo" in duty for duty in gate["manual_duties"]), gate.get("manual_duties")


def test_gate_runs_real_differential_validation(tmp_path: Path) -> None:
    """源仓布局且项目根 ≠ 包根：差分校验真跑，收口门应用写回并推进状态行。"""
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "applied", gate
    assert gate["domains"]["demo"]["status"] == "applied"
    assert "演示功能乙" in (root / "product/facts/demo-facts.md").read_text(encoding="utf-8")
    assert read_requirement_fields(req)["状态"] == "已收口"


@pytest.mark.parametrize("atlas_tracked", [False, True],
                         ids=["atlas-untracked", "atlas-tracked"])
def test_closeout_gate_applies_in_installed_layout(tmp_path: Path, atlas_tracked: bool) -> None:
    """装配后布局端到端：项目根下只有 `.atlas/validators/`，用装配副本跑收口门，差分校验不打桩。

    `atlas-untracked` = `.atlas/` 未入库（刚 init 完的形态）：候选树（`git checkout-index`）
    里没有 `.atlas/`，校验器必须靠自身所在位置跑起来。
    """
    if not (PKG_ROOT / "install.py").is_file():
        pytest.skip("副本态无 install.py —— 装配后布局只在源包验证")
    stage = tmp_path / "stage"
    stage.mkdir()
    r = subprocess.run(
        [sys.executable, str(PKG_ROOT / "install.py"), "--target", str(stage),
         "--no-wiring", "--no-skill"],
        capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-400:])
    proj = tmp_path / "proj"
    shutil.copytree(stage, proj)
    assert (proj / ".atlas" / "validators" / "validate_facts.py").is_file()
    assert not (proj / "validators").exists()
    root = _git_repo(proj)
    if not atlas_tracked:
        (root / ".gitignore").write_text(".atlas/\n", encoding="utf-8")
    req = _prepare_gate_fixture(root)
    tracked = subprocess.run(["git", "ls-files", ".atlas"], cwd=root, capture_output=True, text=True)
    assert bool(tracked.stdout.strip()) is atlas_tracked
    gate = _run_installed_gate(root)
    assert gate["status"] == "applied", gate
    assert gate["domains"]["demo"]["status"] == "applied", gate["domains"]
    assert "演示功能乙" in (root / "product/facts/demo-facts.md").read_text(encoding="utf-8")
    assert read_requirement_fields(req)["状态"] == "已收口"


def test_differential_validate_rejects_silent_interpreter(tmp_path: Path) -> None:
    """「解释器存在但空跑」不得被读成「校验通过」（评审 Major）。

    `ATLAS_PYTHON` 指向一个能执行、退出码合法、但没有输出的东西（坏 shim / `/usr/bin/false`）时，
    旧逻辑看到「无 FAIL 行」就放行候选 ⇒ 域 applied、需求被推进「已收口」。必须按环境错误拦下。
    """
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    _make_domain(root)
    _commit_all(root)
    from _platform import write_py_cli_shim
    silent = write_py_cli_shim(tmp_path, "silent-python", "raise SystemExit(0)\n")
    old = os.environ.get("ATLAS_PYTHON")
    os.environ["ATLAS_PYTHON"] = str(silent)
    try:
        new_fails, env_errs = fw._differential_validate(
            root, {"product/facts/demo-facts.md": "# 候选\n"})
    finally:
        if old is None:
            os.environ.pop("ATLAS_PYTHON", None)
        else:
            os.environ["ATLAS_PYTHON"] = old
    assert new_fails == []
    assert env_errs and "可识别的报告" in env_errs[0], env_errs


def test_differential_validate_reports_unlaunchable_interpreter(tmp_path: Path) -> None:
    """解释器起不来（路径不存在）⇒ env_errs，不得把 OSError 穿出收口门（评审 m1）。"""
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    _make_domain(root)
    _commit_all(root)
    old = os.environ.get("ATLAS_PYTHON")
    os.environ["ATLAS_PYTHON"] = str(tmp_path / "no-such-python")
    try:
        new_fails, env_errs = fw._differential_validate(root, {})
    finally:
        if old is None:
            os.environ.pop("ATLAS_PYTHON", None)
        else:
            os.environ["ATLAS_PYTHON"] = old
    assert new_fails == []
    assert env_errs and "无法启动" in env_errs[0], env_errs


def test_differential_validate_baseline_with_existing_fail(tmp_path: Path) -> None:
    """差分归因必须真的做差：基线已有 FAIL 时，候选没新增 ⇒ new_fails 为空。

    此前这条只验证了「基线零 FAIL」的路径，实现退化成「返回全部 FAIL」也照样绿。
    """
    import _support.fact_writeback as fw
    from test_validators import mk_prd
    root = _git_repo(tmp_path)
    mk_prd(root)
    rel = "product/facts/demo-facts.md"
    broken = (root / rel).read_text(encoding="utf-8").replace(
        "`DEMO-R-001` |", "`DEMO-R-999` |", 1)     # AC 回指不存在的规则 ⇒ 基线自带 FAIL
    (root / rel).write_text(broken, encoding="utf-8")
    _commit_all(root)
    # ① 候选与基线一致 ⇒ 无新增
    new_fails, env_errs = fw._differential_validate(root, {rel: broken})
    assert env_errs == [], env_errs
    assert new_fails == [], f"基线自带的 FAIL 不得算作新增：{new_fails}"
    # ② 候选再引入一处**新的**错（第二条规则也没 AC 回指）⇒ 只报新的那条
    worse = broken.replace(
        "| `DEMO-R-002` | 演示规则二 | `FN-DEMO-001` | 保存 | P1 | 演示域 |",
        "| `DEMO-R-777` | 演示规则三 | `FN-DEMO-001` | 保存 | P1 | 演示域 |", 1)
    assert worse != broken
    new_fails2, _ = fw._differential_validate(root, {rel: worse})
    assert new_fails2, "候选新引入的 FAIL 必须报出来"
    assert any("DEMO-R-777" in f for f in new_fails2), new_fails2


def test_run_validator_rejects_other_exit_codes(tmp_path: Path) -> None:
    """退出码 2 / 被信号杀（负值）都算「没跑成」，不得当成合法报告（评审 m6）。"""
    import _support.fact_writeback as fw
    root = tmp_path
    (root / "validate_facts.py").write_text("print('x')\n", encoding="utf-8")
    from _platform import write_py_cli_shim
    silent = write_py_cli_shim(root, "silent", "raise SystemExit(2)\n")
    old = os.environ.get("ATLAS_PYTHON")
    os.environ["ATLAS_PYTHON"] = str(silent)
    try:
        with pytest.raises(RuntimeError) as ei:
            fw._run_validator(root / "validate_facts.py", root)
    finally:
        if old is None:
            os.environ.pop("ATLAS_PYTHON", None)
        else:
            os.environ["ATLAS_PYTHON"] = old
    assert "exit 2" in str(ei.value), ei.value


def test_candidate_induced_crash_is_reported_as_candidate_issue(tmp_path: Path, monkeypatch) -> None:
    """基线能跑、候选后崩 ⇒ 归因候选内容，不是环境（评审 m10）。"""
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    _make_domain(root)
    _commit_all(root)
    calls = {"n": 0}

    def flaky(validator, tree):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise RuntimeError("差分校验校验器未能运行（exit 1）：SyntaxError")
        return []

    monkeypatch.setattr(fw, "_run_validator", flaky)
    new_fails, env_errs = fw._differential_validate(
        root, {"product/facts/demo-facts.md": "# 候选\n"})
    assert env_errs == [], env_errs
    assert new_fails and "候选内容" in new_fails[0], new_fails


def test_gate_status_blocked_env_distinct_from_conflict(tmp_path: Path) -> None:
    """域全部是环境前置不满足的 skipped ⇒ 顶层 status = `blocked_env`，不是 `conflict`（评审 m2）。"""
    import _support.fact_writeback as fw
    assert fw._gate_status({"demo": {"status": "skipped"}}, False, False) == "blocked_env"
    assert fw._gate_status({"demo": {"status": "skipped"},
                            "x": {"status": "skipped"}}, False, False) == "blocked_env"
    # 内容冲突仍是 conflict；部分成功仍是 partial；全部应用仍是 applied
    assert fw._gate_status({"demo": {"status": "conflict"}}, False, False) == "conflict"
    assert fw._gate_status({"demo": {"status": "failed"}}, False, False) == "conflict"
    assert fw._gate_status({"demo": {"status": "applied"},
                            "x": {"status": "skipped"}}, False, True) == "partial"
    assert fw._gate_status({"demo": {"status": "applied"}}, True, True) == "applied"
    # 空域集合不算 blocked_env（没东西可拦）
    assert fw._gate_status({}, False, False) == "conflict"


# ── RFC-20261224-01（issue #120）：零产品事实 delta 的变更收口 ──────────────────

def _make_zero_fact_change(base: Path, chg_id: str = "CHG-20261224-01", *,
                           delta_body: str = "无（本次变更不改产品事实）",
                           status: str = "已拆", with_items: bool = True) -> Path:
    """已确认形态的零受影响事实面需求变更节点（delta 节 + 显式声明行）。"""
    node = base / "changes" / chg_id
    node.mkdir(parents=True)
    text = (
        f"# 需求变更 {chg_id}\n\n"
        "**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n"
        "**基线需求状态**：已收口\n"
        f"**状态**：{status}\n"
        "**affected_domains**：\n"
        "**affects_global_fact**：否\n"
        "**fact_snapshot**：无（本次变更不改产品事实）\n\n"
        "> 审计台账：`record.json`；证据正文唯一住址：`work/变更请求.md`。\n\n"
        "**变更原因**：调整交付切片顺序，不涉及任何域产品事实。\n\n"
        "## 1. 背景与目标\n\n调整交付切片顺序。\n\n"
        "## 按域变更 delta\n\n" + delta_body + "\n"
    )
    (node / REQUIREMENT_DOC_FILE).write_text(text, encoding="utf-8", newline="\n")
    if with_items:
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-02 | p2 | 变更 | 切片二先于切片一交付 |\n\n条目总数：1\n",
            encoding="utf-8", newline="\n")
    return node


def _closed_base_with_zero_fact_change(root: Path, monkeypatch, **kw):
    """已收口 base（有域演示夹具已收口）+ 零域变更节点；返回 (base, node, rel_node)。"""
    import _support.fact_writeback as fw
    (root / ".atlas").mkdir()
    base = _prepare_gate_fixture(root)
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    base_gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert base_gate["status_advanced"] is True, base_gate
    node = _make_zero_fact_change(base, **kw)
    _commit_all(root)
    return base, node, "product/requirements/demo-req/changes/CHG-20261224-01"


def test_zero_fact_delta_change_attested_closes_and_merges(tmp_path: Path, monkeypatch) -> None:
    """M396/M400：已声明零产品事实 delta 的变更 ⇒ 重写核验通过后推进已收口、并入 items、刷索引。"""
    root = _git_repo(tmp_path)
    base, node, rel_node = _closed_base_with_zero_fact_change(root, monkeypatch)
    _rewrite_base_with_marker(base, node, body_note="调整交付切片顺序", stage=True, root=root)
    facts_path = root / "product" / "facts" / "demo-facts.md"
    facts_before = facts_path.read_text(encoding="utf-8")
    gate = run_closeout_gate(root, rel_node)
    assert gate["status"] == "applied", gate
    assert gate["status_advanced"] is True
    assert gate["no_fact_delta"] is True
    assert gate["domains"] == {}
    assert read_requirement_fields(node)["状态"] == "已收口"
    assert facts_path.read_text(encoding="utf-8") == facts_before  # 零写入域事实
    base_text = (base / "requirement.md").read_text(encoding="utf-8")
    assert "## 变更 CHG-20261224-01" not in base_text
    assert "<!-- atlas:merged-change:CHG-20261224-01 sha256:" in base_text
    assert "调整交付切片顺序" in base_text
    base_items = (base / "items.md").read_text(encoding="utf-8")
    assert "| R-02 | p2 | 变更 | 切片二先于切片一交付 |" in base_items
    rows = attempts_load(node)
    assert rows and rows[-1]["domains"] == {}
    assert set(rows[-1].get("merged_files") or []) == {
        "product/requirements/demo-req/requirement.md",
        "product/requirements/demo-req/items.md",
    }
    index_path = root / "product" / "requirements" / "_index.md"
    assert index_path.is_file()
    assert "| demo-req/changes/CHG-20261224-01 | 需求变更 | 已收口 |" in \
        index_path.read_text(encoding="utf-8")
    # 重跑幂等：already_closed 且 base 两文件逐字节不变
    gate2 = run_closeout_gate(root, rel_node)
    assert gate2.get("skipped_reason") == "already_closed"
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_text
    assert (base / "items.md").read_text(encoding="utf-8") == base_items


@pytest.mark.parametrize("delta_body", ["", "无产品事实 delta", "这次不涉及产品事实"])
def test_zero_fact_delta_without_explicit_declaration_is_skipped(
        tmp_path: Path, monkeypatch, delta_body: str) -> None:
    """M398：期望面为空但未显式声明 ⇒ skipped + 写法指引；零写入零推进。"""
    root = _git_repo(tmp_path)
    base, node, rel_node = _closed_base_with_zero_fact_change(
        root, monkeypatch, delta_body=delta_body)
    base_before = (base / "requirement.md").read_text(encoding="utf-8")
    gate = run_closeout_gate(root, rel_node)
    assert gate["skipped_reason"] == "change_package_incomplete", gate
    assert gate["status_advanced"] is False
    assert any("按域变更 delta" in f and "无" in f for f in gate["findings"]), gate["findings"]
    assert read_requirement_fields(node)["状态"] == "已拆"
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_before
    assert attempts_load(node) == []  # 零写入（不落 attempt 行）


@pytest.mark.parametrize("delta_body,expected_reason", [
    # 3a 无域小节的裸表（解析器视野外 ⇒ 声明判定接住）
    ("无（本次变更不改产品事实）\n\n"
     "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
     "| modify | FN | FN-DEMO-001 | a | b |", "change_package_incomplete"),
    # 3b 仅表头的域小节（零数据行 ⇒ parse 不报 ⇒ 声明判定接住）
    ("无（本次变更不改产品事实）\n\n### 域：demo\n\n"
     "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|",
     "change_package_incomplete"),
    # 3c 域小节带数据行 ⇒ parse 红（∉ affected_domains）⇒ delta_parse_failed + 指针
    ("无（本次变更不改产品事实）\n\n### 域：demo\n\n"
     "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
     "| modify | FN | FN-DEMO-001 | a | b |", "delta_parse_failed"),
    # 3d 裸围栏示例表 ⇒ raw 基面判残留（与解析器同观、围栏盲）
    ("无（本次变更不改产品事实）\n\n```\n"
     "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
     "| modify | FN | FN-DEMO-001 | a | b |\n```", "change_package_incomplete"),
], ids=["bare_table", "domain_header_only", "domain_with_rows", "fenced_table"])
def test_zero_fact_delta_residual_delta_or_domain_section_not_attested(
        tmp_path: Path, monkeypatch, delta_body: str, expected_reason: str) -> None:
    """M399：声明行 + 残留 delta（表 / 域小节 / 围栏表）⇒ 判未声明，不推进。"""
    root = _git_repo(tmp_path)
    base, node, rel_node = _closed_base_with_zero_fact_change(
        root, monkeypatch, delta_body=delta_body)
    base_before = (base / "requirement.md").read_text(encoding="utf-8")
    gate = run_closeout_gate(root, rel_node)
    assert gate["skipped_reason"] == expected_reason, gate
    assert gate["status_advanced"] is False
    assert any("按域变更 delta" in f and "无" in f for f in gate["findings"]), gate["findings"]
    assert read_requirement_fields(node)["状态"] == "已拆"
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_before


def test_zero_fact_delta_initial_requirement_closes(tmp_path: Path, monkeypatch) -> None:
    """初始需求零域已声明 ⇒ 同样 vacuous 推进（门内判定不分节点类型）。"""
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _make_req(root, status="已拆", metadata={
        "affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"})
    _make_domain(root)
    doc = req / REQUIREMENT_DOC_FILE
    doc.write_text(doc.read_text(encoding="utf-8") + "\n## 按域变更 delta\n\n无\n",
                   encoding="utf-8")
    _commit_all(root)
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "applied", gate
    assert gate["status_advanced"] is True
    assert gate["no_fact_delta"] is True
    assert read_requirement_fields(req)["状态"] == "已收口"
    assert attempts_load(req)[-1]["domains"] == {}


def test_fake_closeout_warn_exempts_declared_zero_fact_delta(tmp_path: Path) -> None:
    """M397：已声明零事实 delta 的已收口节点免报假收口；未声明照报且带写法指引。"""
    from _support.workflow_verify import requirement_root_findings
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _make_req(root, status="已收口", metadata={
        "affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"})
    node = _make_zero_fact_change(base, status="已收口")
    rel_node = "product/requirements/demo-req/changes/CHG-20261224-01"
    (root / ".atlas" / "tasks").mkdir(parents=True)
    task_dir = root / ".atlas" / "tasks" / "T-ZD"
    task_dir.mkdir()
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-ZD", "title": "T-ZD", "status": "completed", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-12-24",
        "requirement_root": rel_node}), encoding="utf-8")
    (task_dir / "requirement-items.md").write_text(
        f"| ID | 来源 |\n|---|---|\n| R-02 | {rel_node}#R-02 |\n", encoding="utf-8")
    findings = requirement_root_findings(root)
    assert not any("疑似人工假收口" in f for f in findings), findings
    doc = node / REQUIREMENT_DOC_FILE
    doc.write_text(doc.read_text(encoding="utf-8").replace(
        "无（本次变更不改产品事实）", "无产品事实 delta"), encoding="utf-8")
    findings2 = requirement_root_findings(root)
    fake = [f for f in findings2 if "疑似人工假收口" in f]
    assert fake, findings2
    assert any("按域变更 delta" in f and "无" in f for f in fake), fake


def test_zero_fact_delta_change_merge_failure_keeps_split(tmp_path: Path, monkeypatch) -> None:
    """残余入口①：已声明零域变更并入 base 失败 ⇒ conflict + 可读 finding、不推进不写盘。"""
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    base, node, rel_node = _closed_base_with_zero_fact_change(root, monkeypatch)
    _rewrite_base_with_marker(base, node, body_note="调整交付切片顺序", stage=True, root=root)
    base_before = (base / "requirement.md").read_text(encoding="utf-8")
    items_before = (base / "items.md").read_text(encoding="utf-8")

    def boom(*a, **k):
        raise RuntimeError("写入失败")

    monkeypatch.setattr(fw, "merge_change_into_base", boom)
    gate = run_closeout_gate(root, rel_node)
    assert gate["status"] == "conflict", gate
    assert gate["status_advanced"] is False
    assert any("变更并入 base 失败" in f for f in gate["findings"]), gate["findings"]
    assert read_requirement_fields(node)["状态"] == "已拆"
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_before
    assert (base / "items.md").read_text(encoding="utf-8") == items_before


def test_advance_status_line_tolerates_space_after_colon(tmp_path: Path, monkeypatch) -> None:
    """§2.5 连带修正：冒号后/行尾空白与 read_requirement_fields 同口径（防域已写盘却不推进的半收口）。"""
    assert _advance_status_line("**状态**： 已拆\n") == "**状态**：已收口\n"
    assert _advance_status_line("**状态**:\t已确认\n") == "**状态**:已收口\n"
    # r2 复核补口（M-j1 / A-m3）：全角空格（U+3000）行尾与冒号后；围栏内示例行不算
    assert _advance_status_line("**状态**：已拆\u3000") == "**状态**：已收口"
    assert _advance_status_line("**状态**：\u3000已拆\n") == "**状态**：已收口\n"
    fenced = "```\n**状态**： 已拆\n```\n**状态**：已拆\n"
    assert _advance_status_line(fenced) == "```\n**状态**： 已拆\n```\n**状态**：已收口\n"
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    doc = req / REQUIREMENT_DOC_FILE
    doc.write_text(doc.read_text(encoding="utf-8").replace(
        "**状态**：已拆", "**状态**： 已拆"), encoding="utf-8")
    _commit_all(root)
    import _support.fact_writeback as fw
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    gate = run_closeout_gate(root, "product/requirements/demo-req")
    assert gate["status"] == "applied", gate
    assert gate["status_advanced"] is True
    assert read_requirement_fields(req)["状态"] == "已收口"


@pytest.mark.parametrize("json_mode", [False, True])
def test_finish_zero_fact_delta_closeout_text_and_json(
        tmp_path: Path, monkeypatch, capsys, json_mode: bool) -> None:
    """finish 文本面与 JSON 面都回传/打印零产品事实 delta 的收口形态。"""
    from scripts import atlas_workflow as workflow
    import _support.fact_writeback as fw
    root = _git_repo(tmp_path)
    base, node, rel_node = _closed_base_with_zero_fact_change(root, monkeypatch)
    _rewrite_base_with_marker(base, node, body_note="调整交付切片顺序", stage=True, root=root)
    task_dir = root / ".atlas" / "tasks" / "T-Z"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "T-Z", "title": "T-Z", "status": "todo", "depends_on": [],
        "affected_domains": [], "acs": [], "created_at": "2026-12-24",
        "requirement_root": rel_node}), encoding="utf-8")
    _commit_all(root)
    monkeypatch.setattr(workflow, "_finish_change_backflow", lambda *a, **k: None)
    fake_res = {
        "bug_backflow": {"applicable": False},
        "e2e_precondition": {"status": "SKIP", "reason": ""},
        "structure_freshness": {"status": "SKIP", "reason": ""},
        "impact_reconcile": {"status": "skip", "skip_reason": []},
        "archived": {"status": "ok", "path": "p"},
        "requirement_closeout": {
            "product_fact_writeback": "required", "all_cards_closed": True,
            "requirement_status_target": "已收口", "findings": [],
            "change_package": {"affected_domains": []}},
        "completed_tasks": 1, "total_tasks": 1, "all_done": True,
    }
    monkeypatch.setattr(workflow, "finish_task", lambda *a, **k: fake_res)
    args = argparse.Namespace(unit="T-Z", json=json_mode, dry_run=False, force=False)
    rc = workflow.cmd_finish(args, root)
    out = capsys.readouterr().out
    assert rc == 0
    if json_mode:
        payload = json.loads(out)
        assert payload["writeback_gate"].get("no_fact_delta") is True, payload["writeback_gate"]
        assert payload["writeback_gate"].get("status_advanced") is True, payload["writeback_gate"]
    else:
        assert "无产品事实 delta" in out, out
        assert "落点状态行已推进为「已收口」" in out


def test_no_fact_delta_declared_grammar() -> None:
    """§2.1.1 声明文法正反例 + 不抛契约（splitlines 基面 / 围栏外计数 / raw 残留判定）。"""
    from _support.fact_writeback import no_fact_delta_declared as declare

    def doc(body: str, heading: str = "## 按域变更 delta") -> str:
        return f"# 变更\n\n**状态**：已拆\n\n{heading}\n\n{body}\n"

    for body in ("无", "无（本次变更不改产品事实）", "不适用（理由：纯文档）",
                 "- 无", "* 不适用（理由：x）", "无。", "无(半角括号理由)",
                 "无（外层（嵌套））"):
        assert declare(doc(body), [], False) is True, body
    # 标题带尾文仍成立（DELTA_HEADING_RE 取解析器内联模式语义）
    assert declare(doc("无", heading="## 按域变更 delta（本次为空）"), [], False) is True
    # 标题分隔符限同行空白 `[ \t]+`（A-m1）：跨行假标题不成立；TAB 分隔标题按真实级数
    assert declare("##\n\n这是一段提到按域变更 delta 的普通段落\n", [], False) is False
    assert declare(doc("### 段落\n\n无", heading="##\t按域变更 delta"), [], False) is True
    # 多节（A-N1）：全文不止一个「按域变更 delta」节 ⇒ 声明不成立
    two = doc("无") + "\n## 按域变更 delta（实现补充）\n\n说明\n"
    assert declare(two, [], False) is False
    # CRLF 文本成立（splitlines 逐行基面）
    assert declare(doc("无").replace("\n", "\r\n"), [], False) is True
    # 反例：自由句 / 近义负例 / 列表编号 / 加粗 / 括号后尾文 / 空节
    for body in ("无法确定", "无误", "无需写回", "无产品事实 delta",
                 "1. 无", "**无**", "无（理由）如下", ""):
        assert declare(doc(body), [], False) is False, body
    # 围栏内的「无」样例行不算声明
    assert declare(doc("```\n无\n```"), [], False) is False
    # 有域 / 全局受影响 ⇒ 恒 False
    assert declare(doc("无"), ["demo"], False) is False
    assert declare(doc("无"), [], True) is False
    # 缺 delta 节 / 非 str / 任意异常输入 ⇒ False 不抛（verify 调用点在 except 内）
    assert declare("# 变更\n\n无\n", [], False) is False
    assert declare(None, [], False) is False
    assert declare(123, [], False) is False


def test_closed_changes_merge_status_three_states(tmp_path: Path) -> None:
    """§2.6 预览只读：三态（待并入 / 已并入 / 在途）+ 零写盘。"""
    from _support.fact_writeback import closed_changes_merge_status
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _make_req(root, status="已收口", metadata={
        "affected_domains": "demo", "affects_global_fact": "否", "fact_snapshot": "如下"})
    _make_zero_fact_change(base, chg_id="CHG-20261224-01", status="已收口")
    _make_zero_fact_change(base, chg_id="CHG-20261224-02", status="已收口", with_items=False)
    base_doc = base / "requirement.md"
    base_doc.write_text(base_doc.read_text(encoding="utf-8") + "\n"
                        "<!-- atlas:merged-change:CHG-20261224-02 -->\n", encoding="utf-8")
    _make_zero_fact_change(base, chg_id="CHG-20261224-03", status="已拆")
    _commit_all(root)
    base_before = base_doc.read_text(encoding="utf-8")
    items_before = (base / "items.md").read_text(encoding="utf-8")
    rows = closed_changes_merge_status(root, base)
    assert {r["change_id"]: r["state"] for r in rows} == {
        "CHG-20261224-01": "pending",
        "CHG-20261224-02": "merged",
        "CHG-20261224-03": "open",
    }
    assert base_doc.read_text(encoding="utf-8") == base_before
    assert (base / "items.md").read_text(encoding="utf-8") == items_before


def test_sync_changes_apply_merges_records_and_is_idempotent(
        tmp_path: Path, capsys) -> None:
    """§2.6：--apply 并入 + base 台账记账 + 幂等；CLI 预览/并入/归档拒绝。"""
    from scripts import atlas_workflow as workflow
    from _support.fact_writeback import apply_closed_changes_merge
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _make_req(root, status="已收口", metadata={
        "affected_domains": "demo", "affects_global_fact": "否", "fact_snapshot": "如下"})
    _make_zero_fact_change(base, chg_id="CHG-20261224-01", status="已收口")
    _make_zero_fact_change(base, chg_id="CHG-20261224-03", status="已拆")
    _commit_all(root)
    base_doc = base / "requirement.md"
    # 模拟存量手工 `## 变更 <CHG-id>` 节：sync-changes 仅补裸 marker + 条目，不重复追加
    base_doc.write_text(
        base_doc.read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-01\n\n存量内容。\n",
        encoding="utf-8")
    _commit_all(root)
    base_before = base_doc.read_text(encoding="utf-8")
    items_before = (base / "items.md").read_bytes()
    # CLI 预览：只读
    args = argparse.Namespace(requirement="product/requirements/demo-req",
                              apply=False, json=False, dry_run=False)
    assert workflow.cmd_sync_changes(args, root) == 0
    out = capsys.readouterr().out
    assert "待并入 1" in out and "已并入 0" in out and "在途 1" in out, out
    assert base_doc.read_text(encoding="utf-8") == base_before  # 预览零写盘
    # 纯函数 --apply：并入 + 记账
    result = apply_closed_changes_merge(root, base)
    assert result["merged"] == ["CHG-20261224-01"], result
    assert result["files"] == [
        "product/requirements/demo-req/requirement.md",
        "product/requirements/demo-req/items.md",
    ], result
    assert result["errors"] == []
    merged_text = base_doc.read_text(encoding="utf-8")
    assert "## 变更 CHG-20261224-01" in merged_text
    assert "<!-- atlas:merged-change:CHG-20261224-01 -->" in merged_text
    base_items = (base / "items.md").read_text(encoding="utf-8")
    assert "| R-02 | p2 | 变更 | 切片二先于切片一交付 |" in base_items
    rows = attempts_load(base)
    assert rows and rows[-1]["attempt_id"] == "merge-demo-req"
    assert rows[-1]["merged_files"] == result["files"]
    (base / "items.md").write_bytes(items_before)
    assert workflow.cmd_sync_changes(args, root) == 0
    assert "待并入 1" in capsys.readouterr().out
    assert attempts_load(base) == rows
    (base / "items.md").write_text(base_items, encoding="utf-8", newline="\n")
    # 重跑幂等
    again = apply_closed_changes_merge(root, base)
    assert again["merged"] == [] and again["files"] == [] and again["errors"] == []
    assert base_doc.read_text(encoding="utf-8") == merged_text
    assert (base / "items.md").read_text(encoding="utf-8") == base_items
    # CLI --apply（已是收口态下再跑：幂等，不重复并入）
    args2 = argparse.Namespace(requirement="product/requirements/demo-req",
                               apply=True, json=False, dry_run=False)
    assert workflow.cmd_sync_changes(args2, root) == 0
    assert "并入 0 个变更节点" in capsys.readouterr().out
    # 归档 base 拒绝（唯一归档实体、活跃无同名 ⇒ 解析成功 ⇒ 撞归档只读守卫）
    arch = root / "product" / "requirements" / "archive" / "2026-12" / "archived-req"
    arch.mkdir(parents=True)
    (arch / "requirement.md").write_text("# 归档需求\n\n**状态**：已收口\n", encoding="utf-8")
    args3 = argparse.Namespace(requirement="product/requirements/archive/2026-12/archived-req",
                               apply=False, json=False, dry_run=False)
    assert workflow.cmd_sync_changes(args3, root) != 0
    assert "归档" in capsys.readouterr().err


def test_zero_fact_delta_multiple_delta_sections_not_attested(
        tmp_path: Path, monkeypatch) -> None:
    """A-N1：多个「按域变更 delta」节（后节含真表）⇒ 声明不成立 ⇒ skip（不静默丢表）。"""
    root = _git_repo(tmp_path)
    body = ("无（本次变更不改产品事实）\n\n"
            "## 按域变更 delta（实现补充）\n\n### 域：demo\n\n"
            "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
            "| modify | FN | FN-DEMO-001 | a | b |")
    base, node, rel_node = _closed_base_with_zero_fact_change(
        root, monkeypatch, delta_body=body)
    base_before = (base / "requirement.md").read_text(encoding="utf-8")
    gate = run_closeout_gate(root, rel_node)
    assert gate["skipped_reason"] == "change_package_incomplete", gate
    assert gate["status_advanced"] is False
    assert any("按域变更 delta" in f and "无" in f for f in gate["findings"]), gate["findings"]
    assert read_requirement_fields(node)["状态"] == "已拆"
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_before


def test_sync_changes_apply_holds_write_lock(tmp_path: Path) -> None:
    """A-m2 / B-M-j2：sync-changes --apply 进写锁名单（持锁 ⇒ exit 2）；--apply --dry-run 走预览零写盘。"""
    from _support.guarded_continuation import WriteLock
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _make_req(root, status="已收口", metadata={
        "affected_domains": "demo", "affects_global_fact": "否", "fact_snapshot": "如下"})
    _make_zero_fact_change(base, chg_id="CHG-20261224-01", status="已收口")
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-01\n\n存量。\n",
        encoding="utf-8")
    _commit_all(root)
    base_before = (base / "requirement.md").read_text(encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

    def run(*extra: str):
        return subprocess.run(
            [sys.executable, str(script), "--root", str(root), "sync-changes",
             "--requirement", "product/requirements/demo-req", *extra],
            capture_output=True, text=True, timeout=60, env=env)

    with WriteLock(root, holder="test-holder"):
        p_locked = run("--apply")
        assert p_locked.returncode == 2, (p_locked.returncode, p_locked.stderr)
        assert "写链互斥锁冲突" in p_locked.stderr, p_locked.stderr
        p_dry = run("--apply", "--dry-run")
        assert p_dry.returncode == 0, p_dry.stderr
        assert "待并入 1" in p_dry.stdout, p_dry.stdout
    assert (base / "requirement.md").read_text(encoding="utf-8") == base_before
    p_ok = run("--apply")
    assert p_ok.returncode == 0, p_ok.stderr
    assert "## 变更 CHG-20261224-01" in (base / "requirement.md").read_text(encoding="utf-8")


def test_sync_changes_reports_index_failure_and_recovers(tmp_path: Path) -> None:
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    base = _make_req(root, status="已收口")
    _make_zero_fact_change(base, "CHG-20261224-00", status="已收口", with_items=False)
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-00\n\n存量。\n",
        encoding="utf-8")
    _commit_all(root)
    script = Path(__file__).resolve().parents[1] / "scripts" / "atlas_workflow.py"
    env = dict(os.environ, PYTHONUTF8="1")

    def sync(path: Path):
        return subprocess.run(
            [sys.executable, str(script), "--root", str(root), "sync-changes",
             "--requirement", path.relative_to(root).as_posix(), "--apply", "--json"],
            capture_output=True, encoding="utf-8", timeout=60, env=env)

    def git(*args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout

    initial = sync(base)
    assert initial.returncode == 0, initial.stdout
    rows = attempts_load(base)
    assert rows[-1]["merged_files"] == ["product/requirements/demo-req/requirement.md"]

    node = _make_zero_fact_change(base, status="已收口")
    other = _make_zero_fact_change(base, "CHG-20261224-02", status="已收口")
    other_items = other / "items.md"
    other_items.write_text(other_items.read_text(encoding="utf-8").replace("R-02", "R-03"),
                           encoding="utf-8", newline="\n")
    base_doc, base_items = base / "requirement.md", base / "items.md"
    base_doc.write_text(
        base_doc.read_text(encoding="utf-8")
        + "\n## 变更 CHG-20261224-01\n\n存量1。\n\n## 变更 CHG-20261224-02\n\n存量2。\n",
        encoding="utf-8")
    base_doc.write_bytes(base_doc.read_bytes().replace(b"\n", b"\r\n"))
    _commit_all(root)
    user_file = root / "user.md"
    user_file.write_bytes(b"staged user content\n")
    git("add", "user.md")
    user_file.write_bytes(b"later worktree content\n")
    staged_before = git("diff", "--cached", "--binary")
    before = {path: path.read_bytes() for path in (base_doc, base_items)}

    lock = root / ".git" / "index.lock"
    lock.touch()
    try:
        failed = sync(node)
        assert failed.returncode == 1, (failed.stdout, failed.stderr)
        result = json.loads(failed.stdout)
        error = "\n".join(result["errors"])
        assert "git add" in error and "index.lock" in error and "128" in error, error
        assert not result["merged"] and not result["files"]
        assert attempts_load(base) == rows
        assert git("diff", "--cached", "--binary") == staged_before
        assert {path: path.read_bytes() for path in before} == before
    finally:
        lock.unlink()

    later_edit = b"<!-- later base edit -->"
    changed = [path.relative_to(root).as_posix() for path in before]
    with base_doc.open("ab") as doc:
        doc.write(b"\r\n<!-- user's staged base edit -->\r\n")
    unstaged = sync(base)
    assert unstaged.returncode == 1, unstaged.stdout
    assert "未暂存" in str(json.loads(unstaged.stdout)["errors"])
    assert git("diff", "--cached", "--binary") == staged_before
    assert attempts_load(base) == rows
    git("add", changed[0])
    staged_doc = git("show", f":{changed[0]}")
    with base_doc.open("ab") as doc:
        doc.write(b"\r\n" + later_edit + b"\r\n")
    conflicted = sync(base)
    assert conflicted.returncode == 1, conflicted.stdout
    assert "未暂存" in str(json.loads(conflicted.stdout)["errors"])
    assert git("show", f":{changed[0]}") == staged_doc
    assert later_edit in base_doc.read_bytes()
    assert attempts_load(base) == rows
    git("add", changed[0])
    recovered = sync(base)
    assert recovered.returncode == 0, (recovered.stdout, recovered.stderr)
    result = json.loads(recovered.stdout)
    assert result["merged"] == [node.name, other.name]
    assert current_attempt(base)["merged_files"] == changed
    assert len(attempts_load(base)) == len(rows) + 1
    assert git("show", ":user.md") == b"staged user content\n"
    assert user_file.read_bytes() == b"later worktree content\n"
    assert later_edit in base_doc.read_bytes()
    assert git("show", f":{changed[0]}") == base_doc.read_bytes()
    assert git("show", f":{changed[1]}") == base_items.read_bytes()
    assert all(base_doc.read_text(encoding="utf-8").count(f"## 变更 {chg.name}") == 1
               for chg in (node, other))
    again = sync(base)
    assert again.returncode == 0, again.stdout
    assert json.loads(again.stdout) == {"merged": [], "files": [], "added_items": [], "errors": []}
    assert len(attempts_load(base)) == len(rows) + 1


def test_sync_changes_keeps_index_on_ignored_new_items(tmp_path: Path, monkeypatch) -> None:
    from _support.fact_writeback import apply_closed_changes_merge
    root = _git_repo(tmp_path)
    base = _make_req(root, status="已收口")
    _make_zero_fact_change(base, status="已收口")
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-01\n\n存量。\n",
        encoding="utf-8")
    items = base / "items.md"
    before_items = items.read_bytes()
    ignore = root / ".gitignore"
    ignore.write_text(items.relative_to(root).as_posix() + "\n", encoding="utf-8")
    _commit_all(root)
    doc = base / REQUIREMENT_DOC_FILE
    before = doc.read_bytes()

    result = apply_closed_changes_merge(root, base)
    assert not result["merged"] and not result["files"]
    assert "git add" in str(result["errors"]) and "items.md" in str(result["errors"])
    assert not attempts_load(base)
    assert doc.read_bytes() == before and items.read_bytes() == before_items
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=root,
                            check=True, capture_output=True).stdout
    assert not staged

    ignore.write_text("", encoding="utf-8")
    subprocess.run(["git", "add", "--", items.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    staged_before = subprocess.run(["git", "diff", "--cached", "--binary"], cwd=root,
                                   check=True, capture_output=True).stdout
    real_run = subprocess.run
    edit = b"<!-- edit between preflight and add -->\n"

    def run_with_competing_edit(command, **kwargs):
        proc = real_run(command, **kwargs)
        if "add" in command and "--dry-run" in command and proc.returncode == 0:
            with doc.open("ab") as handle:
                handle.write(edit)
        return proc

    with monkeypatch.context() as stage_patch:
        stage_patch.setattr(subprocess, "run", run_with_competing_edit)
        raced = apply_closed_changes_merge(root, base)
    assert "写盘后内容变化" in str(raced["errors"]), raced
    assert edit in doc.read_bytes() and items.read_bytes() == before_items and not attempts_load(base)
    staged = subprocess.run(["git", "diff", "--cached", "--binary"], cwd=root,
                            check=True, capture_output=True).stdout
    assert staged == staged_before
    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    recovered = apply_closed_changes_merge(root, base)
    assert recovered["merged"] == ["CHG-20261224-01"] and not recovered["errors"]
    assert "| R-02 |" in items.read_text(encoding="utf-8")


def test_sync_changes_preserves_edit_between_child_merges(tmp_path: Path, monkeypatch) -> None:
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    base = _make_req(root, status="已收口")
    first = _make_zero_fact_change(base, status="已收口")
    second = _make_zero_fact_change(base, "CHG-20261224-02", status="已收口", with_items=False)
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8")
        + "\n## 变更 CHG-20261224-01\n\n存量1。\n\n## 变更 CHG-20261224-02\n\n存量2。\n",
        encoding="utf-8")
    _commit_all(root)
    doc = base / REQUIREMENT_DOC_FILE
    items = base / "items.md"
    before_items = items.read_bytes()
    edit = b"<!-- edit between child merges -->\n"
    merge = fw.merge_change_into_base

    def merge_with_competing_edit(merge_root: Path, child: Path, *, writeback=None,
                                  allow_legacy_heading: bool = False) -> dict:
        result = merge(merge_root, child, writeback=writeback,
                       allow_legacy_heading=allow_legacy_heading)
        if child == first and result["merged"]:
            with doc.open("ab") as handle:
                handle.write(edit)
        return result

    with monkeypatch.context() as merge_patch:
        merge_patch.setattr(fw, "merge_change_into_base", merge_with_competing_edit)
        failed = fw.apply_closed_changes_merge(root, base)
    assert not failed["files"] and "写盘后内容变化" in str(failed["errors"]), failed
    assert edit in doc.read_bytes() and items.read_bytes() == before_items
    assert not attempts_load(base)
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=root,
                            check=True, capture_output=True).stdout
    assert not staged

    subprocess.run(["git", "add", "--", doc.relative_to(root).as_posix()], cwd=root,
                   check=True, capture_output=True)
    recovered = fw.apply_closed_changes_merge(root, base)
    assert recovered["merged"] == [first.name, second.name] and not recovered["errors"]
    assert edit.rstrip(b"\r\n") in doc.read_bytes()
    assert "| R-02 |" in items.read_text(encoding="utf-8")


def test_sync_changes_recovers_interrupted_merge_on_previously_recorded_path(
        tmp_path: Path, monkeypatch) -> None:
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    base = _make_req(root, status="已收口")
    first = _make_zero_fact_change(base, status="已收口", with_items=False)
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-01\n\n存量1。\n",
        encoding="utf-8")
    _commit_all(root)
    assert fw.apply_closed_changes_merge(root, base)["merged"] == [first.name]
    ledger = base / ATTEMPTS_FILE
    legacy = dict(current_attempt(base))
    legacy.pop("merged_change_ids", None)
    ledger.write_text(json.dumps(legacy, ensure_ascii=False) + "\n", encoding="utf-8")
    _commit_all(root)

    second = _make_zero_fact_change(base, "CHG-20261224-02", status="已收口", with_items=False)
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-02\n\n存量2。\n",
        encoding="utf-8")
    _commit_all(root)
    doc = base / REQUIREMENT_DOC_FILE
    before = doc.read_bytes()

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(fw, "_git_add", interrupt)
        with pytest.raises(KeyboardInterrupt):
            fw.apply_closed_changes_merge(root, base)
    assert doc.read_bytes() == before
    assert attempts_load(base) == [legacy]

    # 模拟进程在写盘后终止，跳过正常调用栈上的回滚。
    assert fw.sync_closed_changes_into_base(root, base)["merged"] == [second.name]
    states = {row["change_id"]: row["state"] for row in fw.closed_changes_merge_status(root, base)}
    assert states == {first.name: "merged", second.name: "pending"}, states
    dirty = doc.read_bytes()
    blocked = fw.apply_closed_changes_merge(root, base)
    assert blocked["errors"] and not blocked["files"], blocked
    assert doc.read_bytes() == dirty and attempts_load(base) == [legacy]
    rel = doc.relative_to(root).as_posix()
    subprocess.run(["git", "add", "--", rel], cwd=root, check=True, capture_output=True)
    recovered = fw.apply_closed_changes_merge(root, base)
    assert recovered["files"] == [rel] and not recovered["errors"], recovered
    assert second.name in current_attempt(base)["merged_change_ids"]

    third = _make_zero_fact_change(base, "CHG-20261224-03", status="已收口", with_items=False)
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-03\n\n存量3。\n",
        encoding="utf-8")
    _commit_all(root)
    count = len(attempts_load(base))
    with monkeypatch.context() as patch:
        patch.setattr(fw, "attempts_append", interrupt)
        with pytest.raises(KeyboardInterrupt):
            fw.apply_closed_changes_merge(root, base)
    staged = subprocess.run(["git", "show", f":{rel}"], cwd=root,
                            check=True, capture_output=True).stdout
    assert fw.merged_change_marker(third.name).encode() in staged
    assert len(attempts_load(base)) == count
    with doc.open("ab") as handle:
        handle.write(b"<!-- later human edit -->\n")
    recovered = fw.apply_closed_changes_merge(root, base)
    assert recovered["files"] == [rel] and not recovered["errors"], recovered
    assert third.name in current_attempt(base)["merged_change_ids"]
    assert doc.read_bytes().endswith(b"<!-- later human edit -->\n")
    assert subprocess.run(["git", "show", f":{rel}"], cwd=root,
                          check=True, capture_output=True).stdout == staged
    assert fw.apply_closed_changes_merge(root, base)["files"] == []
    assert len(attempts_load(base)) == count + 1


def test_sync_changes_verifies_index_when_git_add_returns_zero(tmp_path: Path) -> None:
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    base = _make_req(root, status="已收口")
    node = _make_zero_fact_change(base, status="已收口")
    (base / "requirement.md").write_text(
        (base / "requirement.md").read_text(encoding="utf-8") + "\n## 变更 CHG-20261224-01\n\n存量。\n",
        encoding="utf-8")
    _commit_all(root)
    items = base / "items.md"
    rel = items.relative_to(root).as_posix()
    before = items.read_bytes()
    subprocess.run(["git", "update-index", "--assume-unchanged", "--", rel], cwd=root,
                   check=True, capture_output=True)
    failed = fw.apply_closed_changes_merge(root, base)
    assert "git add 未写入预期索引内容" in str(failed["errors"]), failed
    assert not failed["files"] and not attempts_load(base)
    assert items.read_bytes() == before
    assert subprocess.run(["git", "show", f":{rel}"], cwd=root,
                          check=True, capture_output=True).stdout == before
    assert fw.closed_changes_merge_status(root, base)[0]["state"] == "pending"

    subprocess.run(["git", "update-index", "--no-assume-unchanged", "--", rel], cwd=root,
                   check=True, capture_output=True)
    recovered = fw.apply_closed_changes_merge(root, base)
    assert recovered["merged"] == [node.name] and not recovered["errors"], recovered
    assert current_attempt(base)["merged_change_ids"] == [node.name]
    assert subprocess.run(["git", "show", f":{rel}"], cwd=root,
                          check=True, capture_output=True).stdout == items.read_bytes()
    assert fw.closed_changes_merge_status(root, base)[0]["state"] == "merged"


def test_closeout_flags_and_partial_stage_keep_recovery_pending(tmp_path: Path, monkeypatch) -> None:
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir()
    req = _prepare_gate_fixture(root)
    monkeypatch.setattr(fw, "_differential_validate", lambda root, written: ([], []))
    req_rel = req.relative_to(root).as_posix()
    doc = req / REQUIREMENT_DOC_FILE
    before = doc.read_bytes()
    fact_rel = "product/facts/demo-facts.md"

    def git(*args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout

    git("update-index", "--assume-unchanged", "--", fact_rel)
    guarded = run_closeout_gate(root, req_rel)
    assert guarded["status"] == "error" and "assume-unchanged" in str(guarded["findings"]), guarded
    assert doc.read_bytes() == before and not git("diff", "--cached", "--name-only")
    git("update-index", "--no-assume-unchanged", "--", fact_rel)
    git("update-index", "--skip-worktree", "--", fact_rel)
    sparse = run_closeout_gate(root, req_rel)
    assert sparse["status"] == "error" and fact_rel in str(sparse["findings"]), sparse
    assert doc.read_bytes() == before and not git("diff", "--cached", "--name-only")
    git("update-index", "--no-skip-worktree", "--", fact_rel)
    git("update-index", "--assume-unchanged", "--", fact_rel)

    read_entries = fw._index_entries

    def hide_flags(*args):
        return {rel: [entry._replace(flag="H") for entry in entries]
                for rel, entries in read_entries(*args).items()}

    with monkeypatch.context() as patch:
        patch.setattr(fw, "_index_entries", hide_flags)
        partial = run_closeout_gate(root, req_rel)
    assert partial["status"] == "error" and "git add 未写入" in str(partial["findings"]), partial
    assert read_requirement_fields(req)["状态"] == "已收口"
    assert current_attempt(req) is None
    blocked = run_closeout_gate(root, req_rel)
    assert blocked["status"] == "error" and blocked["skipped_reason"] == "writeback_stage_pending"
    assert not blocked["written_files"]

    git("update-index", "--no-assume-unchanged", "--", fact_rel)
    doc.write_bytes(before)
    git("add", "--", doc.relative_to(root).as_posix())
    recovered = run_closeout_gate(root, req_rel)
    assert recovered["status_advanced"], recovered
    assert run_closeout_gate(root, req_rel)["skipped_reason"] == "already_closed"


def test_rewrite_merge_marker_conflicts_malformed_and_fences(tmp_path: Path) -> None:
    """RFC-20261228-01：双 marker / 畸形 marker / 围栏内示例 marker / 裸 marker 兼容。"""
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    base = _make_req(root, status="已收口")
    node = _make_zero_fact_change(base, status="已拆", with_items=False)
    sha = fw.change_doc_sha256(node / "requirement.md")
    good_marker = fw.merged_change_marker(node.name, sha)
    # 围栏内示例 marker 不算数
    fenced = fw.verify_change_merged_into_base(
        root, base, node, base_text=f"# 需求\n\n```\n{good_marker}\n```\n")
    assert fenced["status"] == "conflict" and fenced["code"] == "base_rewrite_required"
    # 畸形 sha256 marker ⇒ base_merge_marker_malformed
    malformed = fw.verify_change_merged_into_base(
        root, base, node, base_text=f"# 需求\n\n<!-- atlas:merged-change:{node.name} sha256:bad -->\n")
    assert malformed["status"] == "conflict" and malformed["code"] == "base_merge_marker_malformed"
    # 旧裸 marker + 新 sha256 marker 并存 ⇒ base_merge_marker_conflict
    conflict = fw.verify_change_merged_into_base(
        root, base, node,
        base_text=f"# 需求\n\n<!-- atlas:merged-change:{node.name} -->\n{good_marker}\n")
    assert conflict["status"] == "conflict" and conflict["code"] == "base_merge_marker_conflict"
    # 存量裸 marker 兼容放行
    bare = fw.verify_change_merged_into_base(
        root, base, node, base_text=f"# 需求\n\n<!-- atlas:merged-change:{node.name} -->\n")
    assert bare["status"] == "ok"


def test_rewrite_merge_ac_coverage_retire_and_multisegment(tmp_path: Path) -> None:
    """RFC-20261228-01：多段 AC 必检；retire 旧 AC 不误拦；围栏示例 AC 不误报。"""
    from _support import fact_writeback as fw
    root = _git_repo(tmp_path)
    base = _make_req(root, status="已收口")
    node = base / "changes" / "CHG-20261228-09"
    node.mkdir(parents=True)
    (node / "requirement.md").write_text(
        "# 需求变更 CHG-20261228-09\n\n**类型**：需求变更\n"
        "**关联需求**：demo-req#R-01\n**基线需求状态**：已收口\n**状态**：已拆\n\n"
        "```\nAC-EXAMPLE-999\n```\n\n"
        "## 按域变更 delta\n\n### 域：demo\n\n"
        "| 操作 | 目标类型 | 目标 ID | 变更前 | 变更后 |\n|---|---|---|---|---|\n"
        "| retire | AC | AC-OLD-001 | AC-OLD-001 \\| 旧条款 | — |\n"
        "| add | AC | AC-AUTH-LOGIN-001 | — | AC-AUTH-LOGIN-001 \\| 新条款 |\n",
        encoding="utf-8")
    sha = fw.change_doc_sha256(node / "requirement.md")
    marker = fw.merged_change_marker(node.name, sha)
    # 缺新增多段 AC ⇒ base_merge_ac_missing
    missing = fw.verify_change_merged_into_base(
        root, base, node, base_text=f"# 需求\n\n{marker}\n")
    assert missing["status"] == "conflict" and missing["code"] == "base_merge_ac_missing"
    assert missing["missing_acs"] == ["AC-AUTH-LOGIN-001"]
    # 含多段 AC、不含 retire 旧 AC 与围栏 AC-EXAMPLE-999 ⇒ ok
    ok = fw.verify_change_merged_into_base(
        root, base, node, base_text=f"# 需求\n\n覆盖 AC-AUTH-LOGIN-001。\n\n{marker}\n")
    assert ok["status"] == "ok"


def test_rewrite_merge_sha256_ignores_status_and_fact_snapshot_and_crlf(tmp_path: Path) -> None:
    """RFC-20261228-01：norm-sha256 对 **状态**、**fact_snapshot** 块与 CRLF 稳定，正文改动必变。"""
    from _support import fact_writeback as fw
    doc = tmp_path / "requirement.md"
    base_text = (
        "# 变更\n\n**类型**：需求变更\n**状态**：已拆\n"
        "**fact_snapshot**：如下\n- demo：product/facts/demo-facts.md @ abc sha256:111\n\n"
        "## 正文\n\n业务规则说明。\n"
    )
    doc.write_text(base_text, encoding="utf-8", newline="\n")
    h1 = fw.change_doc_sha256(doc)
    # 推进状态 + rebase 快照 + 转 CRLF ⇒ 哈希不变
    rewritten = base_text.replace("**状态**：已拆", "**状态**：已收口").replace(
        "sha256:111", "sha256:222")
    doc.write_bytes(rewritten.replace("\n", "\r\n").encode("utf-8"))
    assert fw.change_doc_sha256(doc) == h1
    # 改业务正文 ⇒ 哈希必变
    doc.write_text(rewritten.replace("业务规则说明。", "新业务规则说明。"), encoding="utf-8")
    assert fw.change_doc_sha256(doc) != h1
    # 存量手工节回填保留 CRLF
    base_dir = tmp_path / "base"
    base_dir.mkdir()
    base_doc = base_dir / "requirement.md"
    base_doc.write_bytes(b"# base\r\n\r\n## \xe5\x8f\x98\xe6\x9b\xb4 CHG-20261228-01\r\n\r\nold\r\n")
    chg_dir = base_dir / "changes" / "CHG-20261228-01"
    chg_dir.mkdir(parents=True)
    (chg_dir / "requirement.md").write_text(
        "# 变更\n\n**类型**：需求变更\n**状态**：已收口\n\n正文。\n", encoding="utf-8")
    res = fw.merge_change_into_base(tmp_path, chg_dir, allow_legacy_heading=True)
    assert res["manual_detected"] is True
    assert b"\r\n<!-- atlas:merged-change:CHG-20261228-01 -->\r\n" in base_doc.read_bytes()


def test_change_doc_sha_strips_auto_backflow_rows_only(tmp_path: Path) -> None:
    """M445b（RFC-20261231-01 子案 B / #169 + #172③）：
    仅剥离 `_bump_version_and_change` 自动追加的固定格式回推表格行（兼容 `## 七、变更记录`
    与全自动新建空节 `## 变更记录`）；手工记录/同名业务节/文末注释改动仍改变 sha256。"""
    from _support import fact_writeback as fw
    doc = tmp_path / "requirement.md"
    core = "# 变更\n\n**类型**：需求变更\n**状态**：已确认\n\n## 正文\n\n业务说明。\n"
    doc.write_text(core, encoding="utf-8")
    h_base = fw.change_doc_sha256(doc)

    # 自动新建 `## 变更记录` + 固定回推表格行 ⇒ sha256 不变
    auto_sec = (
        core + "\n## 变更记录\n\n"
        "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n"
        "|---|---|---|---|---|\n"
        "| 1.0.1 | 2026-12-31 | CHG-20261231-01 需求变更回推（dec-1） | 代码 diff 与权威资产对账 | 已校验 |\n"
    )
    doc.write_text(auto_sec, encoding="utf-8")
    assert fw.change_doc_sha256(doc) == h_base

    # `## 七、变更记录` 编号节内追加回推表格行 ⇒ sha256 稳定
    numbered = (
        core + "\n## 七、变更记录\n\n"
        "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n"
        "|---|---|---|---|---|\n"
        "| 1.0.0 | 2026-12-30 | 初始创建 | — | 已确认 |\n"
    )
    doc.write_text(numbered, encoding="utf-8")
    h_num = fw.change_doc_sha256(doc)
    numbered_plus = numbered + "| 1.0.1 | 2026-12-31 | CHG-20261231-01 需求变更回推（dec-2） | 代码 diff 与权威资产对账 | 已校验 |\n"
    doc.write_text(numbered_plus, encoding="utf-8")
    assert fw.change_doc_sha256(doc) == h_num

    # 同名业务节或手工行改动 ⇒ sha256 必变
    doc.write_text(numbered + "| 1.0.2 | 2026-12-31 | 手工业务修改 | AC-1 | 已确认 |\n", encoding="utf-8")
    assert fw.change_doc_sha256(doc) != h_num
    doc.write_text(core + "\n## 变更记录校验规则\n\n业务约束。\n", encoding="utf-8")
    assert fw.change_doc_sha256(doc) != h_base

    # base_rewrite_required 默认提示裸 marker，亦兼容 sha256 marker
    msg = fw._format_merge_conflict_message(
        "CHG-20261231-01",
        {"code": "base_rewrite_required", "source_path": "x/requirement.md",
         "expected_marker": "<!-- atlas:merged-change:CHG-20261231-01 sha256:abc -->"},
    )
    assert "<!-- atlas:merged-change:CHG-20261231-01 -->" in msg


def test_closeout_gate_lock_held_and_work_sha_drift_fail_closed(tmp_path: Path, monkeypatch) -> None:
    """M447（RFC-20261231-01 子案 D-1 / #171）：
    1) `_lock_held=True` 持锁态下不自锁死；未持锁直调 `_lock_held=False` 遇锁返回中文 status=error；
    2) 落盘前磁盘 `work_sha` 漂移 ⇒ fail-closed 返回 conflict 且不覆写并发修改；
    3) `sync_closed_changes_into_base` 产 errors 时 `historical_sync_errors` 与 `delivery.warnings` 非空。"""
    from _support import fact_writeback as fw
    from _support.workflow_finish import delivery_summary
    from _support.guarded_continuation import WriteLock

    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir(exist_ok=True)
    req_dir = _prepare_gate_fixture(root)
    facts = root / "product" / "facts" / "demo-facts.md"
    rel = req_dir.relative_to(root).as_posix()
    # 模拟 _differential_validate 期间发生并发改写 ⇒ fail-closed conflict 不覆写并发内容
    orig_diff = fw._differential_validate

    def racing_diff(r, candidate):
        res = orig_diff(r, candidate)
        facts.write_text(facts.read_text(encoding="utf-8") + "\n<!-- concurrent-edit -->\n", encoding="utf-8")
        return res

    with monkeypatch.context() as mp:
        mp.setattr(fw, "_differential_validate", racing_diff)
        drifted = fw.run_closeout_gate(root, rel)
    assert drifted["status"] == "conflict", drifted
    assert "并发改动" in str(drifted["findings"]), drifted
    assert "<!-- concurrent-edit -->" in facts.read_text(encoding="utf-8")

    # 模拟未持锁直调撞锁 ⇒ 中文 error；持锁调用方透传 _lock_held=True ⇒ 不自锁死
    with WriteLock(root, holder="other", unit="U-1"):
        locked = fw.run_closeout_gate(root, rel, _lock_held=False)
        assert locked["status"] == "error" and "写锁冲突" in str(locked["findings"]), locked
        reentrant = fw.run_closeout_gate(root, rel, _lock_held=True, dry_report=True)
        assert reentrant["status"] != "error", reentrant

    # delivery_summary 透出 historical_sync_errors 与 post_review_writes（保持 writeback="applied"）
    summary = delivery_summary(
        "U-1", {"status": "PASS"}, {"product_fact_writeback": "required"},
        {"status": "applied", "status_advanced": True,
         "written_files": ["product/facts/demo-facts.md"],
         "historical_sync_errors": ["存量变更并入失败：CHG-OLD"]},
    )
    assert summary["writeback"] == "applied"
    assert summary["warnings"] == ["存量变更并入失败：CHG-OLD"]
    assert summary["post_review_writes"] == ["product/facts/demo-facts.md"]


def test_closeout_gate_dry_report_writes_nothing(tmp_path: Path) -> None:
    """M471（RFC-20270101-01 子案 B2 封口 / #186）：`run_closeout_gate(dry_report=True)` 零写盘——
    域事实文件、`requirement.md`（快照 rebase 路径）、`apply-attempts.jsonl`
    与暂存面逐字节不变；随后的真实门无 `reused`、域事实实际被改写（干跑不留假 attempt）。"""
    from _support.guarded_continuation import WriteLock
    from _support import fact_writeback as fw

    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir(exist_ok=True)
    req_dir = _prepare_gate_fixture(root)
    rel = req_dir.relative_to(root).as_posix()
    facts = root / "product" / "facts" / "demo-facts.md"
    doc = req_dir / "requirement.md"
    ledger = req_dir / "apply-attempts.jsonl"
    # 只改域文件的无关内容，触发可自动重锚分支（原行仍可匹配）。
    old_sha = _snapshot_hashes(doc.read_text(encoding="utf-8"))["demo"]
    facts.write_bytes(facts.read_bytes() + b"\n")
    _commit_all(root)
    assert _sha256(facts.read_bytes()) != old_sha

    def snap(path):
        return path.read_bytes() if path.exists() else None

    before = {p: snap(p) for p in (facts, doc, ledger)}

    def _porcelain() -> str:
        return subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=str(root),
                              capture_output=True, text=True).stdout

    with WriteLock(root, holder="workflow-plan", unit="T-DRY"):
        porcelain_before = _porcelain()
        dry = fw.run_closeout_gate(root, rel, dry_report=True, _lock_held=True)
    assert dry["status_advanced"] and dry["domains"]["demo"]["status"] == "applied", dry
    for path, raw in before.items():
        assert snap(path) == raw, f"dry 预演改写了 {path.relative_to(root)}"
    porcelain_after = _porcelain()
    assert porcelain_after == porcelain_before, (
        "dry 预演改变了暂存面/未跟踪面：新增 "
        f"{sorted(set(porcelain_after.splitlines()) - set(porcelain_before.splitlines()))}"
        f"，消失 {sorted(set(porcelain_before.splitlines()) - set(porcelain_after.splitlines()))}")

    real = fw.run_closeout_gate(root, rel)
    assert real["status_advanced"] and not real["domains"]["demo"].get("reused"), real
    assert _snapshot_hashes(doc.read_text(encoding="utf-8"))["demo"] != old_sha
    assert snap(facts) != before[facts], "真实门未实际改写域事实"


def test_post_review_writes_verified_by_sha_and_mode(tmp_path: Path, monkeypatch) -> None:
    """M454（RFC-20261231-02 子案 E / #179）：域 facts 在 review_scope.files 与 worktree_staleness 内，
    写回暂存后 `_scope_matches`、`check_task_review_passed` 与 `workflow_progress._scope_drift` 均通过；
    手工改 1 字节或改文件模式（chmod +x）仍判 `scope_stale`；跨域同路径哈希冲突时剔除（fail-closed）；
    另覆盖 CRLF `hash_source="index"` 回验。"""
    import hashlib
    import os
    from _support import change_set, fact_writeback as fw, review_scope_core as scope_core
    from _support import workflow_finish as wf, workflow_progress as wp

    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir(exist_ok=True)
    req_dir = _prepare_gate_fixture(root)
    rel_req = req_dir.relative_to(root).as_posix()
    facts_rel = "product/facts/demo-facts.md"
    facts = root / facts_rel
    src = root / "src" / "a.py"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text("x = 1\n", encoding="utf-8")
    _commit_all(root)
    # 暂存代码 + 域 facts，构造 v4 PASS 审查报告（含 review_scope 与 worktree_staleness）
    src.write_text("x = 2\n", encoding="utf-8")
    facts.write_text(facts.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    subprocess.run(["git", "add", "--", "src/a.py", facts_rel], cwd=root, check=True)
    unit = "T-POST"
    task_dir = root / ".atlas" / "tasks" / unit
    task_dir.mkdir(parents=True, exist_ok=True)
    task = {"id": unit, "status": "in_progress", "requirement_root": rel_req, "paths": ["src/a.py", facts_rel]}
    (task_dir / "task.json").write_text(json.dumps(task, ensure_ascii=False), encoding="utf-8")
    manifest = scope_core.build_manifest(root, ["src/a.py", facts_rel], trees=["."],
                                         hash_source="index", round_no=1)
    staleness = change_set.worktree_staleness(root, unit, trees=manifest["trees"])
    review_dir = root / "product" / "reviews" / f"2026-12-31-impl-review-{unit}"
    review_dir.mkdir(parents=True, exist_ok=True)
    (review_dir / "README.md").write_text("review\n", encoding="utf-8")
    review_data = {
        "schema_version": 4, "ok": True, "status": "PASS", "unit": unit, "round": 1,
        "scope": "staged", "root": str(root), "expected": 2, "reviewed": 2,
        "checks": [], "other": [],
        "review_scope": {
            "manifest": "scope-manifest.json",
            "sha256": manifest["scope_sha256"], "schema_version": 2,
            "hash_source": "index", "trees": manifest["trees"],
            "files": manifest["files"],
        },
        "worktree_staleness": staleness,
    }
    (review_dir / "review.json").write_text(json.dumps(review_data, ensure_ascii=False), encoding="utf-8")

    with monkeypatch.context() as mp:
        mp.setattr(fw, "_differential_validate", lambda r, w: ([], []))
        gate = fw.run_closeout_gate(root, rel_req)
    assert gate["status"] == "applied", gate
    # 隔离验证域 facts 豁免：将状态推进产生的 metadata_files（requirement.md）还原至 HEAD，
    # 单独验证域 facts 在 review_scope.files 与 worktree_staleness 内的受控写回放行。
    req_doc_rel = f"{rel_req}/requirement.md"
    subprocess.run(["git", "restore", "--staged", "--worktree", "--", req_doc_rel], cwd=root, check=True)
    post_writes = wf._attempt_written_hashes(root, task)
    assert facts_rel in post_writes, post_writes
    matched, why = wf._scope_matches(root, review_data, allowed_post_writes=post_writes)
    assert matched, why
    passed, reason, cause = wf.check_task_review_passed(
        root, unit, allowed_post_writes=post_writes)
    assert passed, (reason, cause)
    drift, drift_why = wp._scope_drift(
        root, review_data["review_scope"], ["src/a.py", facts_rel], set(),
        staleness=staleness, allowed_post_writes=post_writes)
    assert not drift, drift_why

    # 改 1 字节并暂存 ⇒ scope_stale
    orig_bytes = facts.read_bytes()
    facts.write_bytes(orig_bytes + b"x")
    subprocess.run(["git", "add", "--", facts_rel], cwd=root, check=True)
    m_tamper, _ = wf._scope_matches(root, review_data, allowed_post_writes=post_writes)
    assert not m_tamper
    p_tamper, _, c_tamper = wf.check_task_review_passed(
        root, unit, allowed_post_writes=post_writes)
    assert not p_tamper and c_tamper == "scope_stale"

    # 还原字节但篡改模式（100644 -> 100755 并暂存）⇒ 仍拒收
    facts.write_bytes(orig_bytes)
    os.chmod(facts, 0o755)
    subprocess.run(["git", "update-index", "--chmod=+x", "--", facts_rel], cwd=root, check=True)
    m_mode, _ = wf._scope_matches(root, review_data, allowed_post_writes=post_writes)
    assert not m_mode
    os.chmod(facts, 0o644)
    subprocess.run(["git", "update-index", "--chmod=-x", "--", facts_rel], cwd=root, check=True)
    subprocess.run(["git", "add", "--", facts_rel], cwd=root, check=True)

    # CRLF clean-filter 回验（hash_source="index"：盘上 CRLF sha256 与台账一致且匹配 index blob）
    subprocess.run(["git", "config", "core.autocrlf", "true"], cwd=root, check=True)
    crlf_bytes = orig_bytes.replace(b"\n", b"\r\n")
    facts.write_bytes(crlf_bytes)
    subprocess.run(["git", "add", "--", facts_rel], cwd=root, check=True)
    crlf_sha = hashlib.sha256(crlf_bytes).hexdigest()
    crlf_matched, crlf_why = wf._scope_matches(
        root, review_data, allowed_post_writes={facts_rel: crlf_sha})
    assert crlf_matched, crlf_why

    # 跨域同路径哈希冲突 ⇒ attempt_written_file_hashes 剔除（fail-closed）
    fw.attempts_append(req_dir, {
        "attempt_id": "conflict-attempt", "started_at": "2026-12-31T00:00:00Z",
        "domains": {
            "d1": {"status": "applied", "written_files_sha256": {facts_rel: "a" * 64}},
            "d2": {"status": "applied", "written_files_sha256": {facts_rel: "b" * 64}},
            "d3": {"status": "skipped", "written_files_sha256": {"other.md": "c" * 64}},
        },
    })
    assert fw.attempt_written_file_hashes(root, rel_req) == {}


def test_stage_rejects_preexisting_unstaged_hunk_and_recovers(tmp_path: Path) -> None:
    """M455（RFC-20261231-02 子案 F / #180）：
    1) 已跟踪域 facts 工作区含写回前他人未暂存 hunk 时，`_stage_with_retry` fail-closed 拒收，
       index 不含他人 hunk、工作区保留他人改动且机器写入回滚；
    2) 还原工作区与索引一致后重试成功，且 `stage_retry` 置 `pending: False`；
    3) symlink/目录目标拒收，机器新建文件正常暂存；覆盖 `:1555` `sync_closed_changes_into_base` 脏文件拒收。"""
    from _support import fact_writeback as fw

    root = _git_repo(tmp_path)
    (root / ".atlas").mkdir(exist_ok=True)
    facts_rel = "product/facts/demo-facts.md"
    facts = root / facts_rel
    facts.parent.mkdir(parents=True, exist_ok=True)
    base_bytes = b"# Demo\n\nline1\n"
    facts.write_bytes(base_bytes)
    req_dir = root / "product" / "requirements" / "demo-req"
    req_dir.mkdir(parents=True, exist_ok=True)
    _commit_all(root)

    # 工作区先存在他人未暂存 hunk
    dirty_bytes = base_bytes + b"<!-- other unstaged -->\n"
    facts.write_bytes(dirty_bytes)
    wb = fw._WritebackFiles()
    wb.write(facts, dirty_bytes.decode("utf-8") + "<!-- machine row -->\n")
    with pytest.raises(RuntimeError, match="不一致"):
        fw._stage_with_retry(root, req_dir, "closeout", wb, [facts_rel])
    idx_after = subprocess.check_output(["git", "show", f":{facts_rel}"], cwd=root)
    assert idx_after == base_bytes, idx_after
    assert facts.read_bytes() == dirty_bytes
    assert fw._pending_stage_retry(req_dir, "closeout") is not None

    # 还原工作区与索引一致后重试成功，stage_retry 归档 pending=False
    facts.write_bytes(base_bytes)
    wb2 = fw._WritebackFiles()
    wb2.write(facts, base_bytes.decode("utf-8") + "<!-- machine row -->\n")
    fw._stage_with_retry(root, req_dir, "closeout", wb2, [facts_rel])
    assert b"machine row" in subprocess.check_output(["git", "show", f":{facts_rel}"], cwd=root)
    assert fw._pending_stage_retry(req_dir, "closeout") is None

    # 机器新建文件（before is None，未跟踪）正常暂存
    new_rel = "product/facts/brand-new.md"
    new_file = root / new_rel
    wb_new = fw._WritebackFiles()
    wb_new.write(new_file, "# brand new\n")
    fw._stage_with_retry(root, req_dir, "closeout", wb_new, [new_rel])
    assert subprocess.check_output(["git", "show", f":{new_rel}"], cwd=root) == b"# brand new\n"

    # symlink 目标拒收
    sym_rel = "product/facts/sym.md"
    (root / sym_rel).symlink_to(facts)
    wb_sym = fw._WritebackFiles()
    with pytest.raises(RuntimeError, match="不一致"):
        wb_sym.stage(root, [sym_rel])

    # `:1555` sync_closed_changes_into_base 场景：直调 writeback.stage 含脏非 merge 文件同样拒收
    base_dir = root / "product" / "requirements" / "b1"
    base_dir.mkdir(parents=True, exist_ok=True)
    (base_dir / "requirement.md").write_text("# B\n\n**类型**：初始需求\n**状态**：已收口\n", encoding="utf-8")
    (base_dir / "items.md").write_text("| ID | 原文 |\n|---|---|\n| R-01 | x |\n", encoding="utf-8")
    _commit_all(root)
    facts.write_bytes(facts.read_bytes() + b"<!-- other dirty -->\n")
    wb_sync = fw._WritebackFiles()
    wb_sync.write(facts, facts.read_text(encoding="utf-8") + "<!-- sync -->\n")
    with pytest.raises(RuntimeError, match="不一致"):
        wb_sync.stage(root, [facts_rel], merge_files=[])
