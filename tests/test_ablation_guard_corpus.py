#!/usr/bin/env python3
"""atlas-ablate 层 2 守卫语料：固定回归测试（源包内）。

两档：
  * 默认：校验语料清单自身完整（机制覆盖、mutation/原因齐、路径相对）；
  * 设置 `ATLAS_CORPUS_HOST=<采纳仓根>`：对宿主跑完整矩阵，断言全部命中且独占性符合声明。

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
    "validate_testids", "validate_e2e_mocks", "validate_ac_alignment",
    "validate_prd", "validate_design_exemptions", "validate_adr",
    "validate_walkthrough", "validate_task_card", "validate_apply_record",
    "validate_adopt_facts", "validate_migration", "validate_incident",
    "validate_docs_governance", "validate_runtime_topology", "validate_contracts",
    "validate_receipt", "validate_calibration", "validate_bug_ledger",
)
INLINE = (
    "check_layout", "check_factory", "check_serial_execution", "check_generated",
    "check_review_report", "check_drift", "check_version", "check_write_claims",
    "check_ablation_residue", "check_e2e",
)
REQUIRED = set(VALIDATORS) | set(INLINE)


def _load() -> dict:
    return json.loads(CASES.read_text(encoding="utf-8"))


def test_corpus_manifest_is_complete() -> None:
    manifest = _load()
    assert manifest["schema_version"] == 1
    mapping = manifest["row_to_mechanism"]
    seen: dict[str, dict] = {}
    for case in manifest["cases"]:
        gate = case["gate"]
        mech = mapping.get(gate, gate)
        assert mech not in seen, f"机制重复登记：{mech}"
        seen[mech] = case
        assert case["expect"] in {"FAIL", "WARN", "UNCOVERED"}, gate
        if case["expect"] == "UNCOVERED":
            assert case.get("reason", "").strip(), f"{gate} 未覆盖但没写原因"
            assert not case.get("mutations"), f"{gate} 未覆盖不应带 mutation"
        else:
            assert case.get("mutations"), f"{gate} 缺少 mutation"
            assert case.get("construction", "").strip(), f"{gate} 缺少构造说明"
            assert case.get("proves", "").strip(), f"{gate} 缺少证明目标"
            for op in case["mutations"]:
                assert not Path(op["path"]).is_absolute(), f"{gate} 路径必须相对宿主根"
                assert op["op"] in {"write", "delete", "replace"}, gate
                if op["op"] == "replace":
                    assert op.get("find"), f"{gate} 缺少锚点"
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
    assert not summary["exclusive_misses"], f"独占性不符：{summary['exclusive_misses']}"
    assert summary["covered"] >= 20, f"覆盖用例过少：{summary['covered']}"
