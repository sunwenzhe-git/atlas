#!/usr/bin/env python3
"""atlas-ablate 层 2 守卫语料：固定回归测试（源包内）。

两档：
  * 默认：校验语料清单自身完整（机制覆盖、mutation/原因齐、路径相对）；
  * 设置 `ATLAS_CORPUS_HOST=<采纳仓根>`：对宿主跑完整矩阵，断言全部命中且 P 臂正交。

宿主只提供基线资产；语料与期望判定都在本目录，随源包版本管理。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CORPUS = HERE / "ablation_corpus"
CASES = CORPUS / "cases.json"

VALIDATORS = (
    "validate_stack_profile", "validate_structure", "validate_e2e_index",
    "validate_testids",
    "validate_prd", "validate_design_exemptions", "validate_adr",
    "validate_walkthrough", "validate_task_card", "validate_apply_record",
    "validate_adopt_facts", "validate_migration", "validate_incident",
    "validate_docs_governance", "validate_runtime_topology", "validate_contracts",
    "validate_receipt", "validate_calibration", "validate_bug_ledger",
    "validate_backend_abi_v2", "validate_increment_lineage", "validate_deferred",
)
INLINE = (
    "check_layout", "check_serial_execution",
    "check_review_report", "check_drift", "check_version", "check_write_claims",
    "check_ablation_residue", "check_e2e",
    "check_repo_surface", "check_deferred_registration",
)
REQUIRED = set(VALIDATORS) | set(INLINE)


def _load() -> dict:
    return json.loads(CASES.read_text(encoding="utf-8"))


def test_corpus_manifest_is_complete() -> None:
    manifest = _load()
    assert manifest["schema_version"] == 2
    mapping = manifest["row_to_mechanism"]
    seen: dict[str, dict] = {}
    for case in manifest["cases"]:
        gate = case["gate"]
        mech = mapping.get(gate, gate)
        assert mech not in seen, f"机制重复登记：{mech}"
        seen[mech] = case
        assert case["expect"] in {"FAIL", "WARN", "UNCOVERED"}, gate
        assert case.get("host", "target") in {"target", "source"}, gate
        if case["expect"] == "UNCOVERED":
            assert case.get("reason", "").strip(), f"{gate} 未覆盖但没写原因"
            assert not case.get("mutations"), f"{gate} 未覆盖不应带 mutation"
        else:
            assert case.get("mutations"), f"{gate} 缺少 mutation"
            assert case.get("construction", "").strip(), f"{gate} 缺少构造说明"
            assert case.get("proves", "").strip(), f"{gate} 缺少证明目标"
            for op in case["mutations"]:
                assert not Path(op["path"]).is_absolute(), f"{gate} 路径必须相对宿主根"
                assert op["op"] in {"write", "delete", "replace", "replace_line"}, gate
                if op["op"] == "replace":
                    assert op.get("find"), f"{gate} 缺少锚点"
                if op["op"] == "replace_line":
                    assert int(op.get("line", 0)) >= 1, f"{gate} 行号必须从 1 起"
    assert REQUIRED <= set(seen), f"机制覆盖缺口：缺 {sorted(REQUIRED - set(seen))}"
    assert set(seen) - REQUIRED <= {"evidence_columns_row"}, (
        f"登记了非门机制：{sorted(set(seen) - REQUIRED - {'evidence_columns_row'})}"
    )


def test_corpus_runs_against_host() -> None:
    host = __import__("os").environ.get("ATLAS_CORPUS_HOST", "").strip()
    if not host:
        pytest.skip("未设置 ATLAS_CORPUS_HOST（语料清单已校验；矩阵运行需显式宿主）")
    import importlib.util

    spec = importlib.util.spec_from_file_location("atlas_ablation_corpus", CORPUS / "run.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.run_corpus(Path(host))
    summary = result["summary"]
    assert not summary["misses"], f"未命中：{summary['misses']}"
    minimum = 2 if mod._host_mode(Path(host)) == "source" else 20
    assert summary["covered"] >= minimum, f"覆盖用例过少：{summary['covered']}"


def _run_mod():
    import importlib.util

    spec = importlib.util.spec_from_file_location("atlas_ablation_corpus", CORPUS / "run.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_classify_requires_orthogonal_and_triple_evidence() -> None:
    mod = _run_mod()
    guard = mod._classify(hit=True, changed=["g"], gate="g", r1_other=[], triple="not_run")
    assert guard[0] == "guard_needed", guard
    non_orth = mod._classify(hit=True, changed=["g", "x"], gate="g",
                             r1_other=None, triple="not_run")
    assert non_orth[0] == "incomparable" and "非正交" in non_orth[1], non_orth
    redundant = mod._classify(hit=True, changed=["g"], gate="g",
                              r1_other=["m"], triple="confirmed")
    assert redundant[0] == "redundant", redundant
    unproven = mod._classify(hit=True, changed=["g"], gate="g",
                             r1_other=["m"], triple="not_materialized")
    assert unproven[0] == "incomparable", unproven
    miss = mod._classify(hit=False, changed=["g"], gate="g", r1_other=None, triple="not_run")
    assert miss[0] == "no_hit", miss


def test_post_state_ok_detects_lost_mutation(tmp_path: Path) -> None:
    mod = _run_mod()
    bad = tmp_path / "a.txt"
    bad.write_text("BAD", encoding="utf-8")
    case = {"mutations": [
        {"op": "replace", "path": "a.txt", "find": "OK", "replace": "BAD"}]}
    assert mod._post_state_ok(case, tmp_path)
    bad.write_text("OK", encoding="utf-8")
    assert not mod._post_state_ok(case, tmp_path)


def test_replace_line_mutation_is_host_independent(tmp_path: Path) -> None:
    mod = _run_mod()
    version = tmp_path / "VERSION"
    version.write_text("deadbeefdeadbeef\n2026-12-08T00:00:00+08:00\n", encoding="utf-8")
    case = {"gate": "装配版本", "mutations": [
        {"op": "replace_line", "path": "VERSION", "line": 1, "replace": "0000000000000000"}]}
    mod._apply_mutations(case, tmp_path)
    assert version.read_text(encoding="utf-8").startswith("0000000000000000\n")
    assert mod._post_state_ok(case, tmp_path)
    version.write_text("deadbeefdeadbeef\n", encoding="utf-8")
    assert not mod._post_state_ok(case, tmp_path)


def test_triple_state_requires_no_remaining_catcher_and_live_defect() -> None:
    mod = _run_mod()
    baseline = {"g": "ok", "m": "ok", "x": "ok"}
    confirmed = mod._triple_state(
        after2={"g": "SKIP", "m": "SKIP", "x": "ok"}, baseline=baseline,
        target_rows={"g"}, other_rows={"m"}, post_ok=True)
    assert confirmed == "confirmed", confirmed
    remain = mod._triple_state(
        after2={"g": "SKIP", "m": "SKIP", "x": "FAIL"}, baseline=baseline,
        target_rows={"g"}, other_rows={"m"}, post_ok=True)
    assert remain == "other_catchers", remain
    lost = mod._triple_state(
        after2={"g": "SKIP", "m": "SKIP", "x": "ok"}, baseline=baseline,
        target_rows={"g"}, other_rows={"m"}, post_ok=False)
    assert lost == "not_materialized", lost
    assert mod._classify(hit=True, changed=["g"], gate="g",
                         r1_other=["m"], triple=confirmed)[0] == "redundant"
