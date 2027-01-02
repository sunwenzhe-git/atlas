#!/usr/bin/env python3
"""Issue #75/#76 regression coverage: defect backflow through review and finish.

Fixtures are real Git repositories.  The happy path stages an implementation,
a confirmed backflow document, and record.json, then seals a v4 review against
the index.  Negative cases mutate one finish precondition at a time.
"""
from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support import review_scope_core as scope_core
from _support.bug_backflow import (
    artifact_paths, required_staged_paths, review_anchor, source_snapshot,
    validate_backflow,
)
from _support.bug_record import (
    RECORD_FILE, append_history, canonical_bytes, new_record, read_record,
    refresh_hashes, sha256_bytes, write_record,
)
from _support.workflow_causes import load_attempts
from _support.workflow_finish import (
    FinishError, check_task_review_passed, finish_task, review_allowed_extras,
)
from _support.workflow_plan import lineage_status, load_tasks
from _support.workflow_progress import progress_snapshot
from scripts import atlas_workflow as workflow
from scripts.atlas_review import seal_bug_anchor
from test_atlas_workflow import (
    _make_claim_card, make_clean_project, make_requirement_root,
    run as workflow_run,
)
from test_review_scope import git, init_repo

ATLAS_BIN = PKG_ROOT / "bin" / "atlas.js"
BUG = "bug-75"
UNIT = "T-BUG-75"
IMPL = "src/app.py"
PRD = "product/facts/home-facts.md"
BUG_REL = f"product/requirements/{BUG}"
RECORD_REL = f"{BUG_REL}/{RECORD_FILE}"
BUG_ARTIFACTS = {RECORD_REL, PRD, f"{BUG_REL}/requirement.md", f"{BUG_REL}/items.md",
                 f"{BUG_REL}/work/缺陷报告.md"}
REVIEW_REL = f"product/reviews/2026-11-26-impl-review-{UNIT}"


@dataclass
class BugFixture:
    root: Path
    req_root: Path
    record: dict
    artifacts: set[str]

    @property
    def task(self) -> dict:
        return next(t for t in load_tasks(self.root / ".atlas" / "tasks")
                    if t["id"] == UNIT)

    @property
    def review_file(self) -> Path:
        return self.root / REVIEW_REL / "review.json"


def _git_text(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True,
        capture_output=True, text=True, timeout=30,
    ).stdout


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def _make_bug_fixture(tmp_path: Path, *, delete_impl: bool = False,
                      kind: str = "缺陷", slug: str = BUG) -> BugFixture:
    root = tmp_path
    init_repo(root)
    # Keep this downstream fixture schema-valid on Git versions whose default
    # raw-diff abbreviation is seven hex digits.  The unconfigured case is
    # covered separately by test_staged_source_snapshot_has_full_object_ids.
    git(root, "config", "core.abbrev", "40")
    make_clean_project(root)
    (root / "product" / "stack-profile.yaml").write_text("origin: adopt\n", encoding="utf-8")
    make_requirement_root(root)
    (root / "src").mkdir()
    (root / IMPL).write_text("print('before')\n", encoding="utf-8")
    node_items = ("R-03",) if "/" in slug else ("R-01",)
    nested_change = kind == "需求变更" and "/changes/" in slug
    req_root = make_requirement_root(
        root, slug=slug, item_ids=node_items, kind=kind, related="demo-req#R-01",
        metadata={"affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"}
        if nested_change else None)
    if nested_change:
        from _support.fact_writeback import change_doc_sha256, merged_change_marker
        marker = merged_change_marker(req_root.name, change_doc_sha256(req_root / "requirement.md"))
        with (req_root.parents[1] / "requirement.md").open("a", encoding="utf-8") as doc:
            doc.write(f"\n\n条目 R-03 纳入交付范围。\n\n{marker}\n")
    req_rel = req_root.relative_to(root).as_posix()
    record_rel = f"{req_rel}/{RECORD_FILE}"
    report_rel = "work/缺陷报告.md" if kind == "缺陷" else "work/变更请求.md"
    report_bytes = (req_root / report_rel).read_bytes()
    write_record(req_root, new_record(
        Path(slug).name, "demo-req#R-01", "prod", sha256_bytes(report_bytes),
        report_path=report_rel))
    git(root, "add", "-A")
    git(root, "commit", "-qm", f"bootstrap {kind}")

    _make_claim_card(root, UNIT, req_rel, list(node_items))
    if delete_impl:
        git(root, "rm", "--", IMPL)
    else:
        (root / IMPL).write_text("AC_ID = 'AC-HOME-001'\nprint(AC_ID)\n", encoding="utf-8")
        git(root, "add", "--", IMPL)

    prd_path = root / PRD
    before_prd = _git_text(root, "show", f"HEAD:{PRD}").encode("utf-8")
    with prd_path.open("a", encoding="utf-8") as handle:
        handle.write("\n回推确认：AC-HOME-001 的实现语义保持不变。\n")
    after_prd = prd_path.read_bytes()
    git(root, "add", "--", PRD)

    record = read_record(req_root)
    assert record is not None
    source = source_snapshot(root, "staged", None, artifact_paths(root, req_root, record) | {PRD})
    record["source"] = source
    record["root_cause"] = "实现与既有验收契约的映射需要独立确认。"
    record["backflow_status"] = "applied"
    record["impact"] = [{
        "id": "impact-home-001", "conflict_id": None, "kind": "ac",
        "target": f"{PRD}#L3", "evidence": f"{PRD}:3", "action": "confirmed",
    }]
    record["documents"] = [{
        "path": PRD, "action": "confirmed",
        "version": {"supported": False, "before": None, "after": None},
        "change_ref": None,
        "before_sha256": sha256_bytes(before_prd),
        "after_sha256": sha256_bytes(after_prd),
    }]
    refresh_hashes(record)
    append_history(record, "validated", source_sha256=source["sha256"],
                   document_sha256={PRD: sha256_bytes(after_prd)})
    write_record(req_root, record)

    git(root, "add", "--", PRD, record_rel)
    artifacts = artifact_paths(root, req_root, record)
    fixture = BugFixture(root, req_root, record, artifacts)
    checked = validate_backflow(root, fixture.task)
    assert checked == {
        "applicable": True, "findings": [], "warnings": [], "cause": "",
        "artifacts": checked["artifacts"],
    }
    assert set(checked["artifacts"]) == artifacts
    return fixture


def _make_change_intake_fixture(tmp_path: Path,
                                slug: str = "change-75") -> BugFixture:
    root = tmp_path
    init_repo(root)
    git(root, "config", "core.abbrev", "40")
    make_clean_project(root)
    (root / "product" / "stack-profile.yaml").write_text("origin: adopt\n", encoding="utf-8")
    make_requirement_root(root)
    (root / "src").mkdir()
    (root / IMPL).write_text("print('before')\n", encoding="utf-8")
    node_items = ("R-03",) if "/" in slug else ("R-01",)
    req_root = make_requirement_root(
        root, slug=slug, item_ids=node_items, kind="需求变更",
        related="demo-req#R-01")
    report_rel = "work/变更请求.md"
    write_record(req_root, new_record(
        Path(slug).name, "demo-req#R-01", "prod",
        sha256_bytes((req_root / report_rel).read_bytes()), report_path=report_rel))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "bootstrap requirement change")
    _make_claim_card(root, UNIT, req_root.relative_to(root).as_posix(), list(node_items))
    (root / IMPL).write_text("print('before')\n# AC-HOME-001\n", encoding="utf-8")
    git(root, "add", "--", IMPL)
    return BugFixture(root, req_root, {}, set())


def _write_review(fixture: BugFixture, *, with_anchor: bool = True,
                  anchor: dict | None = None) -> dict:
    root = fixture.root
    manifest = scope_core.build_manifest(
        root, [IMPL], base="HEAD", head="INDEX", hash_source="index")
    data = {
        "schema_version": 4, "unit": UNIT, "round": 1,
        "root": str(root), "scope": "staged", "expected": 1, "reviewed": 1,
        "ok": True, "status": "PASS", "checks": [], "other": [],
        "review_scope": {
            "manifest": "scope-manifest.json",
            "sha256": manifest["scope_sha256"], "files": manifest["files"],
            "hash_source": "index", "base": "HEAD", "head": "INDEX",
        },
    }
    if with_anchor:
        data["change_backflow"] = (copy.deepcopy(anchor) if anchor is not None
                                   else review_anchor(root, fixture.req_root, fixture.record))
    _write_json(fixture.review_file, data)
    fixture.review_file.with_name("README.md").write_text("review", encoding="utf-8")
    return data


def _finish(fixture: BugFixture, *extra: str) -> subprocess.CompletedProcess:
    return workflow_run(fixture.root, "finish", "--unit", UNIT, "--json", *extra)


def _assert_blocked(result: subprocess.CompletedProcess, cause: str, text: str) -> None:
    assert result.returncode == (1 if cause in {
        "bug_backflow_stale", "bug_backflow_invalid", "scope_stale"
    } else 2), result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "paused"
    assert payload["paused_reason"] == cause
    assert text in result.stderr


def test_staged_source_snapshot_has_full_object_ids(tmp_path: Path) -> None:
    init_repo(tmp_path)
    path = tmp_path / IMPL
    path.parent.mkdir()
    path.write_text("before\n", encoding="utf-8")
    git(tmp_path, "add", "--", IMPL)
    git(tmp_path, "commit", "-qm", "init")
    path.write_text("after\n", encoding="utf-8")
    git(tmp_path, "add", "--", IMPL)

    source = source_snapshot(tmp_path, "staged", None, set())
    item = source["implementation_files"][0]
    assert len(item["old_oid"]) in (40, 64)
    assert len(item["new_oid"]) in (40, 64)


def test_node_atlas_bug_help_and_route_to_project_script(tmp_path: Path) -> None:
    root = tmp_path
    init_repo(root)
    make_clean_project(root)
    make_requirement_root(root)

    top = subprocess.run(["node", str(ATLAS_BIN), "--help"], cwd=root,
                         capture_output=True, text=True, timeout=60)
    assert top.returncode == 0, top.stderr
    assert "change" in top.stdout and "bug" in top.stdout and "缺陷" in top.stdout

    help_result = subprocess.run(["node", str(ATLAS_BIN), "bug", "--help"], cwd=root,
                                 capture_output=True, text=True, timeout=60)
    assert help_result.returncode == 0, help_result.stderr
    assert "canonical requirement-change/defect" in help_result.stdout
    assert "--decision-file" in help_result.stdout

    routed = subprocess.run(["node", str(ATLAS_BIN), "bug", "list", "--json"], cwd=root,
                            capture_output=True, text=True, timeout=60)
    assert routed.returncode == 0, routed.stdout + routed.stderr
    assert json.loads(routed.stdout) == {"status": "ok", "changes": [], "bugs": []}
    change_help = subprocess.run(["node", str(ATLAS_BIN), "change", "--help"], cwd=root,
                                 capture_output=True, text=True, timeout=60)
    assert change_help.returncode == 0, change_help.stderr
    assert "--auto-stage" in change_help.stdout

    old_workflow = root / ".atlas" / "scripts" / "atlas_workflow.py"
    old_workflow.parent.mkdir(parents=True)
    old_workflow.write_text("print('LOCAL_OLD_WORKFLOW')\n", encoding="utf-8")
    workflow_help = subprocess.run(["node", str(ATLAS_BIN), "workflow", "--help"], cwd=root,
                                   capture_output=True, text=True, timeout=60)
    assert workflow_help.returncode == 0, workflow_help.stderr
    assert "LOCAL_OLD_WORKFLOW" not in workflow_help.stdout

    partial_change = root / ".atlas" / "scripts" / "atlas_change.py"
    partial_change.write_text("# ATLAS_CHANGE_AUTO_V1\nprint('PARTIAL_CHANGE')\n",
                              encoding="utf-8")
    old_bug = root / ".atlas" / "scripts" / "atlas_bug.py"
    old_bug.write_text("def main():\n    pass\n", encoding="utf-8")
    change_help = subprocess.run(["node", str(ATLAS_BIN), "change", "--help"], cwd=root,
                                 capture_output=True, text=True, timeout=60)
    assert change_help.returncode == 0, change_help.stderr
    assert "PARTIAL_CHANGE" not in change_help.stdout


def test_finish_accepts_index_scope_and_exact_bug_artifact_extras(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path)
    _write_review(fixture)

    # The reviewed set contains only implementation.  The other staged paths are
    # exact registered backflow artifacts, not blanket product/** exemptions.
    assert set(_git_text(fixture.root, "diff", "--cached", "--name-only").splitlines()) == {
        IMPL, PRD, RECORD_REL,
    }
    result = _finish(fixture)
    assert result.returncode == 0, result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "completed"
    assert payload["requirement_closeout"]["product_fact_writeback"] == "conditional"
    assert payload["bug_backflow"]["applicable"] is True
    assert payload["bug_backflow"]["artifacts"] == sorted(BUG_ARTIFACTS)


def test_finish_accepts_unchanged_confirmed_document_and_existing_stub(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path)
    root = fixture.root
    git(root, "checkout", "HEAD", "--", PRD)
    stub = root / ".atlas/spec/conventions/testid.md"
    stub.parent.mkdir(parents=True, exist_ok=True)
    stub.write_text("# pre-existing testid stub\n", encoding="utf-8")
    git(root, "add", "--", stub.relative_to(root).as_posix())
    git(root, "commit", "-qm", "track testid stub", "--", stub.relative_to(root).as_posix())
    prd_bytes = (root / PRD).read_bytes()
    record = read_record(fixture.req_root)
    record["source"] = source_snapshot(
        root, "staged", None, artifact_paths(root, fixture.req_root, record) | {PRD})
    record["documents"][0]["before_sha256"] = sha256_bytes(prd_bytes)
    record["documents"][0]["after_sha256"] = sha256_bytes(prd_bytes)
    refresh_hashes(record)
    write_record(fixture.req_root, record)
    fixture.record = record
    git(root, "add", "--", RECORD_REL)
    checked = validate_backflow(root, fixture.task)
    assert checked["findings"] == []
    assert set(checked["artifacts"]) == BUG_ARTIFACTS
    _write_review(fixture)
    result = _finish(fixture)
    assert result.returncode == 0, result.stdout + result.stderr


def test_unregistered_review_scope_extra_blocks_finish(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path)
    _write_review(fixture)
    extra = fixture.root / "product" / "requirements" / BUG / "record.json.bak"
    extra.write_text("not a registered artifact\n", encoding="utf-8")
    git(fixture.root, "add", "--", extra.relative_to(fixture.root).as_posix())

    artifacts = artifact_paths(fixture.root, fixture.req_root, fixture.record)
    passed, reason, cause = check_task_review_passed(
        fixture.root, UNIT, bug_artifacts=artifacts)
    assert not passed
    assert cause == "scope_stale"
    assert "record.json.bak" in reason and "实审集之外" in reason
    result = _finish(fixture)
    assert result.returncode != 0
    meta = json.loads((fixture.root / ".atlas" / "tasks" / UNIT / "task.json")
                      .read_text(encoding="utf-8"))
    assert meta["status"] == "in_progress"


@pytest.mark.parametrize("force", [False, True], ids=["normal", "force"])
@pytest.mark.parametrize("case", ["missing", "pending", "stale", "unstaged", "diverged", "range"])
def test_finish_blocks_invalid_backflow_even_with_force(
        tmp_path: Path, case: str, force: bool) -> None:
    """M253：摘除 finish 的缺陷回推门后，本组阻断用例必须变绿。"""
    fixture = _make_bug_fixture(tmp_path)
    _write_review(fixture)
    root = fixture.root
    record = read_record(fixture.req_root)
    assert record is not None

    if case == "missing":
        (root / RECORD_REL).unlink()
        cause, text = "bug_backflow_missing", "缺 record.json"
    elif case == "pending":
        record["backflow_status"] = "pending"
        refresh_hashes(record)
        write_record(fixture.req_root, record)
        git(root, "add", "--", RECORD_REL)
        cause, text = "bug_backflow_pending", "待完成"
    elif case == "stale":
        (root / IMPL).write_text("print('changed after backflow')\n", encoding="utf-8")
        git(root, "add", "--", IMPL)
        cause, text = "bug_backflow_stale", "过期"
    elif case == "unstaged":
        # Commit the artifact itself while leaving implementation staged.  The
        # artifact is then absent from the staged set but index == worktree,
        # isolating the missing-staged gate from index/worktree divergence.
        git(root, "commit", "-qm", "record and confirmed document", "--", PRD, RECORD_REL)
        cause, text = "bug_backflow_unstaged", "未暂存"
    elif case == "diverged":
        (root / IMPL).write_text("print('unstaged divergence')\n", encoding="utf-8")
        cause, text = "bug_backflow_worktree_diverged", "index/worktree 不一致"
    else:
        record["source"]["mode"] = "range"
        record["source"]["base"] = "HEAD"
        record["source"]["head"] = "HEAD"
        payload = {k: v for k, v in record["source"].items() if k != "sha256"}
        record["source"]["sha256"] = sha256_bytes(canonical_bytes(payload))
        refresh_hashes(record)
        write_record(fixture.req_root, record)
        git(root, "add", "--", RECORD_REL)
        cause, text = "bug_backflow_mode_not_finish_ready", "range 回推记录"

    with pytest.raises(FinishError) as raised:
        finish_task(root, fixture.task, force=force)
    assert getattr(raised.value, "cause", None) == cause
    assert text in str(raised.value)
    meta = json.loads((root / ".atlas" / "tasks" / UNIT / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "in_progress"
    assert not (root / ".atlas" / "tasks" / "archive").exists()


def test_review_verify_seals_and_rechecks_bug_backflow_anchor(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path)
    expected = review_anchor(fixture.root, fixture.req_root, fixture.record)
    review_file = fixture.review_file
    _write_review(fixture, with_anchor=False)
    seal_bug_anchor(fixture.root, UNIT, review_file.parent)

    sealed = json.loads(review_file.read_text(encoding="utf-8"))
    assert sealed["change_backflow"] == expected
    assert validate_backflow(fixture.root, fixture.task, sealed)["findings"] == []

    mutations = []
    missing = copy.deepcopy(sealed)
    del missing["change_backflow"]
    mutations.append(missing)
    for field in ("record_sha256", "artifacts", "history"):
        changed = copy.deepcopy(sealed)
        if field == "record_sha256":
            changed["change_backflow"][field] = "0" * 64
        elif field == "artifacts":
            changed["change_backflow"][field][0]["sha256"] = "0" * 64
        else:
            changed["change_backflow"][field][0]["event_sha256"] = "0" * 64
        mutations.append(changed)

    for data in mutations:
        findings = validate_backflow(fixture.root, fixture.task, data)["findings"]
        assert any("change_backflow" in finding for finding in findings), findings

    result = _finish(fixture)
    assert result.returncode == 0, result.stdout + result.stderr


def test_deleted_implementation_is_captured_in_bug_backflow_anchor(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path, delete_impl=True)
    deleted = fixture.record["source"]["implementation_files"]
    assert len(deleted) == 1 and deleted[0]["path"] == IMPL
    assert deleted[0]["new_oid"] == "0" * len(deleted[0]["old_oid"])

    anchor = review_anchor(fixture.root, fixture.req_root, fixture.record)
    assert anchor["deleted_files"] == [{"path": IMPL, "old_oid": deleted[0]["old_oid"]}]
    _write_review(fixture, with_anchor=False)
    seal_bug_anchor(fixture.root, UNIT, fixture.review_file.parent)
    sealed = json.loads(fixture.review_file.read_text(encoding="utf-8"))
    assert sealed["change_backflow"]["deleted_files"] == anchor["deleted_files"]
    assert validate_backflow(fixture.root, fixture.task, sealed)["findings"] == []

    tampered = copy.deepcopy(sealed)
    tampered["change_backflow"]["deleted_files"] = []
    assert any("删除锚" in finding for finding in validate_backflow(
        fixture.root, fixture.task, tampered)["findings"])


def test_bug_finish_requires_v4_scope_sha(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path)
    data = _write_review(fixture)
    del data["review_scope"]["sha256"]
    _write_json(fixture.review_file, data)
    result = _finish(fixture)
    _assert_blocked(result, "review_artifact_incomplete", "review_scope.sha256")


def test_non_defect_finish_is_unaffected_and_needs_no_bug_anchor(tmp_path: Path) -> None:
    root = tmp_path
    init_repo(root)
    make_clean_project(root)
    (root / "src").mkdir()
    (root / IMPL).write_text("print('base')\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    (root / IMPL).write_text("print('feature')\n", encoding="utf-8")
    git(root, "add", "--", IMPL)
    make_requirement_root(root, slug="normal-req", status="已确认")
    _make_claim_card(root, "T-NORMAL", "product/requirements/normal-req", [])

    manifest = scope_core.build_manifest(
        root, [IMPL], base="HEAD", head="INDEX", hash_source="index")
    review = root / "product/reviews/2026-11-26-impl-review-T-NORMAL/review.json"
    _write_json(review, {
        "schema_version": 4, "ok": True, "status": "PASS", "checks": [], "other": [],
        "unit": "T-NORMAL", "round": 1, "root": str(root), "scope": "staged",
        "expected": 1, "reviewed": 1,
        "review_scope": {
            "manifest": "scope-manifest.json",
            "sha256": manifest["scope_sha256"], "files": manifest["files"],
            "hash_source": "index",
        },
    })
    review.with_name("README.md").write_text("review", encoding="utf-8")
    task = load_tasks(root / ".atlas/tasks")[0]
    assert validate_backflow(root, task) == {
        "applicable": False, "findings": [], "warnings": [], "cause": "", "artifacts": {},
    }
    result = workflow_run(root, "finish", "--unit", "T-NORMAL", "--json")
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["bug_backflow"]["applicable"] is False


def test_verify_automatically_backflows_requirement_change(tmp_path: Path) -> None:
    fixture = _make_change_intake_fixture(tmp_path)
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)
    task = fixture.task

    assert workflow._verify_change_backflow(args, fixture.root, task) is None

    record = read_record(fixture.req_root)
    assert record is not None
    assert record["backflow_status"] == "applied"
    assert record["report"]["path"] == "work/变更请求.md"
    assert record["root_cause"] == "验收范围调整。"
    assert record["stage"] == "prod"
    assert [item["path"] for item in record["source"]["implementation_files"]] == [IMPL]
    staged = set(_git_text(fixture.root, "diff", "--cached", "--name-only").splitlines())
    assert required_staged_paths(fixture.root, fixture.req_root, record) <= staged
    assert validate_backflow(fixture.root, task)["findings"] == []


def test_verify_automatically_backflows_nested_change_node(tmp_path: Path) -> None:
    """批 2：变更节点下沉后 verify 仍能解析并自动回推。"""
    fixture = _make_change_intake_fixture(
        tmp_path, slug="demo-req/changes/CHG-20261202-01")
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)
    task = fixture.task

    assert workflow._verify_change_backflow(args, fixture.root, task) is None

    record = read_record(fixture.req_root)
    assert record is not None
    assert record["id"] == "CHG-20261202-01"
    assert record["backflow_status"] == "applied"
    assert validate_backflow(fixture.root, task)["findings"] == []


def test_nested_bug_node_flow_verify_then_finish(tmp_path: Path) -> None:
    """批 3：缺陷节点下沉后 bootstrap→verify→finish 全链仍可用且不写 base。"""
    fixture = _make_bug_fixture(
        tmp_path, slug="demo-req/bugs/BUG-20261202-01")
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)
    assert workflow._verify_change_backflow(args, fixture.root, fixture.task) is None
    assert read_record(fixture.req_root)["backflow_status"] == "applied"
    _write_review(fixture)
    base_doc = fixture.root / "product" / "requirements" / "demo-req" / "requirement.md"
    before = base_doc.read_bytes()
    result = _finish(fixture)
    assert result.returncode == 0, result.stdout + result.stderr
    assert base_doc.read_bytes() == before, "缺陷 finish 不得改写 base requirement.md"


def test_verify_runs_increment_lineage_gate(tmp_path: Path) -> None:
    """S7：verify 触发 validate_increment_lineage；坏节点（缺基线）在评审前红。"""
    fixture = _make_change_intake_fixture(
        tmp_path, slug="demo-req/changes/CHG-20261202-01")
    doc = fixture.req_root / "requirement.md"
    doc.write_text(doc.read_text(encoding="utf-8").replace(
        "**基线需求状态**：已确认\n", ""), encoding="utf-8")
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)
    assert workflow._verify_change_backflow(args, fixture.root, fixture.task) == 1
    rows, _ = load_attempts(fixture.root / ".atlas" / "tasks", UNIT)
    assert rows[-1]["cause"] == "increment_lineage_invalid"


def test_cmd_verify_runs_change_backflow_before_review(tmp_path: Path, monkeypatch) -> None:
    """M255：摘除 verify 自动回推调用后，本用例必须红。"""
    fixture = _make_change_intake_fixture(tmp_path)
    real_run = subprocess.run
    reviewed = []

    def fake_review(argv, *args, **kwargs):
        if any("atlas_review.py" in str(item) for item in argv):
            reviewed.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, *args, **kwargs)

    monkeypatch.setattr(workflow.subprocess, "run", fake_review)
    monkeypatch.setattr(workflow, "check_task_review_passed",
                        lambda root, unit, **kwargs: (True, str(root / "product/reviews/fake"), ""))
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True, check_cmd=None,
                              resolves=None, round=None, staged=True)
    assert workflow.cmd_verify(args, fixture.root) == 0
    assert reviewed and read_record(fixture.req_root)["backflow_status"] == "applied"


def test_verify_session_binding_survives_backflow_restage(tmp_path: Path) -> None:
    """issue #105：变更类任务连跑两次 verify（真实审查脚本，不打桩）——自动回推的暂存物
    在两次之间字节稳定，不被派工绑定误判为候选变化，子代理产物照常消费。"""
    fixture = _make_change_intake_fixture(tmp_path)
    p1 = workflow_run(fixture.root, "verify", "--unit", UNIT)
    assert p1.returncode == 2 and "PENDING" in p1.stdout, p1.stdout + p1.stderr
    r_dir = fixture.root / "product" / "reviews" / f"{date.today().isoformat()}-impl-review-{UNIT}"
    assert (r_dir / "review-dispatch.json").is_file()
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
            "selected": [{"path": IMPL}], "completed": [{"path": IMPL}],
            "failed": [], "waived": [], "reused": [],
        }},
    }), encoding="utf-8")

    p2 = workflow_run(fixture.root, "verify", "--unit", UNIT)

    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert not (r_dir / "cli.stale").exists()


def test_m327_verify_seals_with_backflow_artifacts_and_rejects_extra(
        tmp_path: Path, monkeypatch) -> None:
    """M327：verify 不传回推产物白名单 ⇒ 本用例红。"""
    fixture = _make_bug_fixture(tmp_path)
    _write_review(fixture)  # review_scope 只含 IMPL，回推产物在暂存面
    real_run = subprocess.run

    def fake_review(argv, *args, **kwargs):
        if any("atlas_review.py" in str(item) for item in argv):
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, *args, **kwargs)

    monkeypatch.setattr(workflow.subprocess, "run", fake_review)
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True, check_cmd=None,
                              resolves=None, round=None, staged=True)
    assert workflow.cmd_verify(args, fixture.root) == 0


def test_verify_whitelist_excludes_extra_staged_file(tmp_path: Path) -> None:
    """白名单只放合法回推产物：额外路径仍必须被 scope_stale 拦住。"""
    fixture = _make_bug_fixture(tmp_path)
    extra = fixture.root / "src/extra.py"
    extra.write_text("print('extra')\n", encoding="utf-8")
    git(fixture.root, "add", "--", "src/extra.py")
    _write_review(fixture)
    extras = review_allowed_extras(fixture.root, fixture.task)
    passed, reason, cause = check_task_review_passed(
        fixture.root, UNIT, bug_artifacts=extras or None)
    assert not passed and cause == "scope_stale"
    assert "src/extra.py" in reason or "extra.py" in reason


def test_progress_advice_matches_seal_when_backflow_artifacts_are_staged(tmp_path: Path) -> None:
    """回推产物在暂存面（封口门白名单放行）时，进度建议须与封口门同判为 `finish`，
    不得把人导回 verify 空转；白名单外的额外路径两边都拦。"""
    fixture = _make_bug_fixture(tmp_path)
    _write_review(fixture)  # review_scope 只含 IMPL，回推产物在暂存面
    (fixture.root / ".atlas" / "tasks" / UNIT / "dispatch.md").write_text("# dispatch\n", encoding="utf-8")
    extras = review_allowed_extras(fixture.root, fixture.task)
    assert check_task_review_passed(fixture.root, UNIT, bug_artifacts=extras or None)[0]
    snap = progress_snapshot(fixture.root, UNIT)
    assert (snap["next_step"]["stage"], snap["next_step"]["command"]) == (
        "finish", f"atlas workflow finish --unit {UNIT}")

    (fixture.root / "src/extra.py").write_text("print('extra')\n", encoding="utf-8")
    git(fixture.root, "add", "--", "src/extra.py")
    assert check_task_review_passed(
        fixture.root, UNIT, bug_artifacts=extras or None)[2] == "scope_stale"
    assert progress_snapshot(fixture.root, UNIT)["next_step"]["stage"] == "verify"


def test_verify_pending_backflow_is_uncharged(tmp_path: Path, monkeypatch,
                                               capsys) -> None:
    fixture = _make_change_intake_fixture(tmp_path)
    report = fixture.req_root / "work" / "变更请求.md"
    write_record(fixture.req_root, new_record(
        "change-75", "demo-req#R-01", "prod", sha256_bytes(report.read_bytes()),
        report_path="work/变更请求.md"))
    git(fixture.root, "add", "--", "product/requirements/change-75/record.json")
    monkeypatch.setattr(workflow, "_run_change_backflow",
                        lambda root, task: (0, {"status": "ok"}, ""))
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)

    assert workflow._verify_change_backflow(args, fixture.root, fixture.task) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["paused_reason"] == "bug_backflow_pending"
    rows, bad = load_attempts(fixture.root / ".atlas" / "tasks", UNIT)
    assert bad == 0 and rows[-1]["cause"] == "bug_backflow_pending"
    assert rows[-1]["charged"] is False


def test_verify_backflow_runner_failure_pauses_with_cause(tmp_path: Path, monkeypatch,
                                                          capsys) -> None:
    """回推执行器**失败**（rc≠0）⇒ 暂停并抄送 payload 的 cause，不得当成通过。

    2026-12-08 注入实验实证：把 `if rc != 0:` 改成 `if False:`，三个测试文件 285 条
    无一条变红（此前只有「跑通但发现缺口」那条路被钉住）。本钉专钉失败分支。
    """
    fixture = _make_change_intake_fixture(tmp_path)
    monkeypatch.setattr(workflow, "_run_change_backflow",
                        lambda root, task: (1, {"cause": "bug_backflow_invalid",
                                                "message": "回推存在未签字冲突"}, ""))
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)

    assert workflow._verify_change_backflow(args, fixture.root, fixture.task) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["paused_reason"] == "bug_backflow_invalid"
    assert "未签字冲突" in json.dumps(payload, ensure_ascii=False)
    rows, bad = load_attempts(fixture.root / ".atlas" / "tasks", UNIT)
    assert bad == 0 and rows[-1]["cause"] == "bug_backflow_invalid"


def test_finish_auto_backflow_requires_fresh_review(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path, kind="需求变更", slug="change-75")
    _write_review(fixture)
    old_review = json.loads(fixture.review_file.read_text(encoding="utf-8"))
    git(fixture.root, "commit", "-qm", "implementation", "--", IMPL)
    (fixture.root / IMPL).write_text(
        "AC_ID = 'AC-HOME-001'\nprint(AC_ID)\n# AC-HOME-001\n",
        encoding="utf-8")
    git(fixture.root, "add", "--", IMPL)
    args = argparse.Namespace(unit=UNIT, dry_run=False, json=True)

    rc = workflow._finish_change_backflow(args, fixture.root, fixture.task)

    assert rc == 2
    record = read_record(fixture.req_root)
    assert record is not None and record["backflow_status"] == "applied"
    assert record["source"]["sha256"] != fixture.record["source"]["sha256"]
    assert validate_backflow(fixture.root, fixture.task, old_review)["findings"]
    rows, _ = load_attempts(fixture.root / ".atlas" / "tasks", UNIT)
    assert rows[-1]["cause"] == "change_backflow_reverify_required"
    assert rows[-1]["charged"] is False


def test_legacy_anchor_is_readable_and_ambiguous_anchors_fail(tmp_path: Path) -> None:
    fixture = _make_bug_fixture(tmp_path)
    data = _write_review(fixture, with_anchor=False)
    data["bug_backflow"] = review_anchor(
        fixture.root, fixture.req_root, fixture.record, legacy=True)
    assert validate_backflow(fixture.root, fixture.task, data)["findings"] == []

    ambiguous = copy.deepcopy(data)
    ambiguous["change_backflow"] = review_anchor(
        fixture.root, fixture.req_root, fixture.record)
    assert any("同时含" in finding for finding in validate_backflow(
        fixture.root, fixture.task, ambiguous)["findings"])

    unversioned = _write_review(fixture)
    del unversioned["change_backflow"]["anchor_version"]
    assert any("anchor_version=2" in finding for finding in validate_backflow(
        fixture.root, fixture.task, unversioned)["findings"])


def test_legacy_source_fingerprint_and_anchor_cannot_hide_root_change(tmp_path: Path) -> None:
    """M256：放宽 legacy 锚的 canonical 产物守卫后，本用例必须红。

    M392：旧记录 source.implementation_files 含 requirement.md 时，验证面按等价豁免放行；
    摘除等价逻辑 ⇒ 首个 validate_backflow findings == [] 断言红。
    """
    fixture = _make_bug_fixture(tmp_path)
    root = fixture.root
    req_rel = fixture.req_root.relative_to(root).as_posix()
    requirement_rel = f"{req_rel}/requirement.md"
    requirement = root / requirement_rel
    requirement.write_text(requirement.read_text(encoding="utf-8") + "\nchanged root\n",
                           encoding="utf-8")
    git(root, "add", "--", requirement_rel)
    record = read_record(fixture.req_root)
    record["source"] = source_snapshot(root, "staged", None, {RECORD_REL, PRD})
    refresh_hashes(record)
    write_record(fixture.req_root, record)
    git(root, "add", "--", RECORD_REL)
    fixture.record = record

    assert validate_backflow(root, fixture.task)["findings"] == []
    data = _write_review(fixture, with_anchor=False)
    data["bug_backflow"] = review_anchor(root, fixture.req_root, record, legacy=True)
    data["review_scope"]["files"].append({"path": requirement_rel})
    findings = validate_backflow(root, fixture.task, data)["findings"]
    assert any("legacy bug_backflow 未覆盖 canonical 产物" in finding for finding in findings)


def test_bug_bootstrap_error_names_parentless_direct_fill_route(tmp_path: Path) -> None:
    """RFC-20261126-02：无父级落点 bootstrap 报错改双通道指引——有父级 --requirement
    建落点；无父级走 workflow plan 直填建卡（--unit 记号区分落点 slug 与任务卡 ID，
    评审 m4；台账必须锚定需求立场不变，eb25713）。"""
    root = tmp_path
    init_repo(root)
    make_clean_project(root)
    p = subprocess.run(["node", str(ATLAS_BIN), "bug", "--unit", "legacy-bug", "--json"],
                       cwd=root, capture_output=True, text=True, timeout=60)
    assert p.returncode != 0
    err = p.stdout + p.stderr
    assert "--requirement <slug#R-NN>" in err
    assert "atlas workflow requirement --slug" in err
    assert "atlas workflow plan --unit" in err
    assert "record.json" in err
    assert "任务卡ID" in err


def test_lineage_rollup_closed_base_with_open_defect(tmp_path: Path) -> None:
    """M288（纯函数面）：已收口 base + 活跃缺陷 ⇒ rollup「有增量在途」。
    base 状态行的真实写路径断言见 test_fact_writeback::test_closeout_gate_blocks_base_with_pending_increment。"""
    root = make_clean_project(tmp_path)
    base = make_requirement_root(root, status="已收口")
    make_requirement_root(
        root, slug="demo-req/bugs/BUG-20261202-01", kind="缺陷",
        related="demo-req#R-01", status="候选")
    summary = lineage_status(base)
    assert summary["base_status"] == "已收口"
    assert summary["open_changes"] == []
    assert summary["open_bugs"] == ["BUG-20261202-01"]
    assert summary["lineage_status"] == "有增量在途"
    assert "**状态**：已收口" in (base / "requirement.md").read_text(encoding="utf-8")


def test_seal_bug_anchor_resolves_qualified_node_with_duplicate_bare_id(tmp_path: Path) -> None:
    """B1：另一个 base 存在同编号节点时，seal_bug_anchor 仍按完整路径封印。"""
    fixture = _make_bug_fixture(
        tmp_path, slug="demo-req/bugs/BUG-20261202-01")
    _write_review(fixture)
    make_requirement_root(fixture.root, slug="other")
    make_requirement_root(
        fixture.root, slug="other/bugs/BUG-20261202-01", kind="缺陷",
        related="other#R-01", item_ids=("R-09",))
    seal_bug_anchor(fixture.root, UNIT, fixture.review_file.parent)
    payload = json.loads(fixture.review_file.read_text(encoding="utf-8"))
    assert payload["change_backflow"]["anchor_version"] == 2


def test_increment_finish_never_writes_base_status(tmp_path: Path) -> None:
    """M282：finish 收口嵌套变更节点时不得改写 base 的**状态**行。

    变更事实并入 base 由收口门的 `merge_change_into_base` 承载（另测），
    本钉只守「增量收口不重写 base 生命周期状态」。
    """
    fixture = _make_bug_fixture(
        tmp_path, kind="需求变更", slug="demo-req/changes/CHG-20261202-01")
    _write_review(fixture)
    base_doc = fixture.root / "product" / "requirements" / "demo-req" / "requirement.md"
    result = _finish(fixture)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["delivery"]["requirement"] == "closed"
    assert "**状态**：已收口" in (fixture.req_root / "requirement.md").read_text(encoding="utf-8")
    assert "**状态**：已确认" in base_doc.read_text(encoding="utf-8")
    from validators import validate_increment_lineage as lineage
    assert lineage.validate(fixture.root).status == "PASS"


def test_backflow_uses_bound_requirement_even_when_unit_names_another_node(tmp_path: Path) -> None:
    fixture = _make_change_intake_fixture(tmp_path, slug="demo-req/changes/CHG-20261202-01")
    other = make_requirement_root(
        fixture.root, slug=UNIT, kind="缺陷", related="demo-req#R-01", item_ids=("R-01",))
    write_record(other, new_record(
        UNIT, "demo-req#R-01", "test", sha256_bytes((other / "work/缺陷报告.md").read_bytes())))
    before = (other / RECORD_FILE).read_bytes()
    result, payload, _ = workflow._run_change_backflow(fixture.root, fixture.task)
    assert result == 0, payload
    assert (other / RECORD_FILE).read_bytes() == before
    assert read_record(fixture.req_root)["backflow_status"] == "applied"


def _make_multi_tree_workflow_fixture(tmp_path: Path) -> tuple[Path, Path, str, str]:
    root = tmp_path
    init_repo(root)
    git(root, "config", "core.autocrlf", "false")
    git(root, "config", "core.abbrev", "40")
    make_clean_project(root)
    (root / "product" / "stack-profile.yaml").write_text("origin: adopt\n", encoding="utf-8", newline="\n")
    (root / "product" / "requirements").mkdir(parents=True, exist_ok=True)
    (root / "product" / "requirements" / "_index.md").write_text("# 索引\n\nold\n", encoding="utf-8", newline="\n")
    (root / ".atlas" / "spec" / "structure" / "domains").mkdir(parents=True, exist_ok=True)
    (root / ".atlas" / "spec" / "structure" / "domains" / "demo.md").write_text(
        "---\npaths:\n  - web/src/**\n---\n\n# Demo\n\n规范。\n", encoding="utf-8", newline="\n",
    )
    (root / "product" / "facts").mkdir(parents=True, exist_ok=True)
    (root / "product" / "facts" / "demo-facts.md").write_text(
        "---\nversion: 1.0.0\ndate: 2027-01-01\n---\n\n# Demo\n\n页面按钮。\n", encoding="utf-8", newline="\n",
    )
    make_requirement_root(root, slug="demo-req", status="已确认", item_ids=("R-01",))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "parent init")

    web = root / "web"
    web.mkdir()
    init_repo(web)
    git(web, "config", "core.autocrlf", "false")
    git(web, "config", "core.abbrev", "40")
    (web / "src").mkdir(parents=True)
    (web / "src" / "App.tsx").write_text("export const App = () => <div>old</div>;\n", encoding="utf-8", newline="\n")
    (web / "src" / "App.css").write_text(".btn { color: black; }\n", encoding="utf-8", newline="\n")
    git(web, "add", "-A")
    git(web, "commit", "-qm", "web init")

    slug = "demo-req/changes/CHG-20270101-01"
    req_root = make_requirement_root(
        root, slug=slug, kind="需求变更", related="demo-req#R-01",
        status="已确认", item_ids=("R-02",),
    )
    report = req_root / "work" / "变更请求.md"
    report_text = "# 变更请求\n\n**变更原因**：子仓界面与样式变更\n\n## 2. 说明\n更新样式。\n"
    report.write_text(report_text, encoding="utf-8", newline="\n")
    rec = new_record("CHG-20270101-01", "demo-req#R-01", "test",
                     sha256_bytes(report_text.encode("utf-8")), report_path="work/变更请求.md")
    write_record(req_root, rec, root=root)
    req_rel = f"product/requirements/{slug}"
    _make_claim_card(root, UNIT, req_rel, ["R-02"])
    return root, web, slug, req_rel


def test_multi_tree_verify_finish_and_seal_guards(tmp_path: Path) -> None:
    root, web, _slug, req_rel = _make_multi_tree_workflow_fixture(tmp_path)
    (root / "product" / "requirements" / "_index.md").write_text("# 索引\n\nupdated\n", encoding="utf-8", newline="\n")
    git(root, "add", "--", "product/requirements/_index.md")
    (web / "src" / "App.tsx").write_text("export const App = () => <div>new</div>;\n", encoding="utf-8", newline="\n")
    (web / "src" / "App.css").write_text(".btn { color: red; }\n", encoding="utf-8", newline="\n")
    git(web, "add", "-A")

    # 1) verify --tree . --tree web 先跑回推并停在未签字冲突（不收入 _index.md）
    rc, payload, _ = workflow._run_change_backflow(root, {"requirement_root": req_rel}, trees=[".", "web"])
    assert rc == 2, payload
    req_root = root / req_rel
    rec = read_record(req_root)
    assert rec is not None
    assert [f["path"] for f in rec["source"]["implementation_files"]] == ["web/src/App.css", "web/src/App.tsx"]

    # 2) 首跑 _resolve_verify_trees（无 --tree、无 review.json）从 record.source.trees 恢复多树
    args_auto = argparse.Namespace(unit=UNIT, tree=None)
    assert workflow._resolve_verify_trees(root, args_auto, {"requirement_root": req_rel, "paths": ["web/src/**"]}) == [".", "web"]
    # 显式 --tree . 必须压过 record.source.trees
    args_narrow = argparse.Namespace(unit=UNIT, tree=["."])
    assert workflow._resolve_verify_trees(root, args_narrow, {"requirement_root": req_rel, "paths": ["web/src/**"]}) == ["."]

    # 3) 签字应用并暂存
    conflict = next(c for c in rec["conflicts"] if c["status"] == "open")
    doc_path = root / conflict["path"]
    decision_file = root / "decision.json"
    _write_json(decision_file, {
        "unit": rec["id"], "bug": rec["id"], "source_sha256": rec["source"]["sha256"],
        "decisions": [{
            "id": "DEC-MT-01", "conflict_id": conflict["id"], "path": conflict["path"],
            "old_sha256": sha256_bytes(doc_path.read_bytes()), "old": "", "new": "",
            "by": "maintainer", "at": "2027-01-01T00:00:00+00:00", "conclusion": "ok",
        }],
    })
    apply_res = subprocess.run(
        [sys.executable, str(PKG_ROOT / "scripts" / "atlas_change.py"), "--root", str(root),
         "run", "--unit", req_rel, "--from", "staged", "--tree", ".", "--tree", "web",
         "--decision-file", str(decision_file), "--auto-stage", "--json"],
        capture_output=True, text=True, timeout=60,
    )
    assert apply_res.returncode == 0, apply_res.stdout + apply_res.stderr
    git(root, "add", "--", f"{req_rel}/requirement.md", f"{req_rel}/items.md",
        f"{req_rel}/work/变更请求.md", f"{req_rel}/record.json", conflict["path"])

    # 4) seal_bug_anchor 拒绝用单树封口 staged 多树台账
    outdir = root / REVIEW_REL
    outdir.mkdir(parents=True, exist_ok=True)
    pinned = scope_core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    manifest = scope_core.build_manifest(
        root, ["web/src/App.css", "web/src/App.tsx", conflict["path"]],
        trees=pinned, pin_refs=False, hash_source="index", round_no=1,
    )
    _write_json(outdir / "review.json", {
        "schema_version": 4, "status": "PASS",
        "review_scope": {**manifest, "sha256": manifest["scope_sha256"]},
    })
    from _support.bug_backflow import BackflowError
    with pytest.raises(BackflowError) as exc_info:
        seal_bug_anchor(root, UNIT, outdir, [{"root": ".", "hash_source": "index", "base": "", "head": "INDEX"}])
    assert exc_info.value.cause == "bug_backflow_stale"

    # 5) 多树封口通过，validate_backflow（无/有 review_data）均通过
    seal_bug_anchor(root, UNIT, outdir, pinned)
    review_data = json.loads((outdir / "review.json").read_text(encoding="utf-8"))
    assert review_data["change_backflow"]["anchor_version"] == 2
    task = {"id": UNIT, "requirement_root": req_rel, "paths": ["web/src/**"]}
    assert validate_backflow(root, task)["findings"] == []
    assert validate_backflow(root, task, review_data)["findings"] == []

    # 6) range 多树记录进 seal_bug_anchor 时保留 bug_backflow_mode_not_finish_ready（A-r2-m2）
    range_rec = read_record(req_root)
    assert range_rec is not None
    range_rec["source"]["mode"] = "range"
    range_rec["source"]["base"] = "HEAD..HEAD"
    range_rec["source"]["head"] = "HEAD..HEAD"
    range_rec["source"]["trees"] = [
        {"root": ".", "hash_source": "commit", "base": "HEAD..HEAD", "head": ""},
        {"root": "web", "hash_source": "commit", "base": "HEAD..HEAD", "head": ""},
    ]
    source_payload = {k: v for k, v in range_rec["source"].items() if k != "sha256"}
    range_rec["source"]["sha256"] = sha256_bytes(canonical_bytes(source_payload))
    refresh_hashes(range_rec)
    write_record(req_root, range_rec, root=root)
    with pytest.raises(BackflowError) as range_exc:
        seal_bug_anchor(root, UNIT, outdir, [{"root": ".", "hash_source": "index", "base": "", "head": "INDEX"}])
    assert range_exc.value.cause == "bug_backflow_mode_not_finish_ready"


def test_solution_node_workflow_does_not_forward_member_trees(tmp_path: Path, monkeypatch) -> None:
    root, _web, _slug, req_rel = _make_multi_tree_workflow_fixture(tmp_path)
    (root / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: federated\n"
        "members:\n  - name: web\n    path: web\n    assets: member\n",
        encoding="utf-8", newline="\n",
    )
    seen_cmds: list[list[str]] = []
    real_run = subprocess.run

    def fake_run(cmd, *args, **kwargs):
        if isinstance(cmd, list) and any("atlas_change.py" in str(x) for x in cmd):
            seen_cmds.append([str(x) for x in cmd])
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"status": "ok"}), "")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(workflow.subprocess, "run", fake_run)
    workflow._run_change_backflow(root, {"requirement_root": req_rel}, trees=[".", "web"])
    assert seen_cmds and "--tree" not in seen_cmds[0]


def test_run_change_backflow_forwards_explicit_dot_tree(tmp_path: Path, monkeypatch) -> None:
    root, _web, _slug, req_rel = _make_multi_tree_workflow_fixture(tmp_path)
    seen_cmds: list[list[str]] = []

    def fake_run(cmd, *args, **kwargs):
        seen_cmds.append([str(x) for x in cmd])
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"status": "ok"}), "")

    monkeypatch.setattr(workflow.subprocess, "run", fake_run)
    workflow._run_change_backflow(root, {"requirement_root": req_rel}, trees=["."])
    assert seen_cmds
    assert seen_cmds[0].count("--tree") == 1
    idx = seen_cmds[0].index("--tree")
    assert seen_cmds[0][idx + 1] == "."
