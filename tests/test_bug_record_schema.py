#!/usr/bin/env python3
"""Conservation between the frozen bug-record schema and runtime contract."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from _support import bug_record as records

PKG_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((PKG_ROOT / "templates/bug/record.schema.json").read_text(encoding="utf-8"))


def test_schema_and_runtime_key_sets_match() -> None:
    assert set(SCHEMA["required"]) == records.TOP_KEYS
    assert set(SCHEMA["properties"]) == records.TOP_KEYS
    mapping = {
        "report": "report", "impact": "impact", "conflicts": "conflicts",
        "documents": "documents", "decisions": "decisions", "history": "history",
        "source": "source", "links": "links",
    }
    for schema_key, runtime_key in mapping.items():
        schema_object = SCHEMA["properties"][schema_key]
        if schema_key in {"impact", "conflicts", "documents", "decisions", "history"}:
            schema_keys = set(schema_object["items"]["properties"])
        else:
            schema_keys = set(schema_object["properties"])
        assert schema_keys == records.NESTED_KEYS[runtime_key]
    assert set(SCHEMA["properties"]["documents"]["items"]["properties"]["version"]["properties"]) == records.NESTED_KEYS["version"]
    assert set(SCHEMA["properties"]["source"]["properties"]["implementation_files"]["items"]["properties"]) == records.NESTED_KEYS["implementation_files"]
    assert "minLength" not in SCHEMA["properties"]["decisions"]["items"]["properties"]["old"]


def test_schema_and_runtime_enums_match() -> None:
    props = SCHEMA["properties"]
    assert set(props["report"]["properties"]["path"]["enum"]) == set(records.ALL_REPORT_PATHS)
    assert tuple(props["backflow_status"]["enum"]) == records.BACKFLOW_STATUSES
    assert tuple(props["stage"]["enum"]) == records.STAGES
    assert tuple(props["impact"]["items"]["properties"]["kind"]["enum"]) == records.IMPACT_KINDS
    assert tuple(props["impact"]["items"]["properties"]["action"]["enum"]) == records.IMPACT_ACTIONS
    assert tuple(props["conflicts"]["items"]["properties"]["status"]["enum"]) == records.CONFLICT_STATUSES
    assert tuple(props["history"]["items"]["properties"]["event"]["enum"]) == records.HISTORY_EVENTS
    assert tuple(props["source"]["properties"]["mode"]["enum"]) == records.SOURCE_MODES
    assert tuple(props["source"]["properties"]["implementation_files"]["items"]["properties"]["obj_type"]["enum"]) == records.OBJECT_TYPES


def test_schema_dedupe_key_shape_matches_runtime() -> None:
    pattern = re.compile(SCHEMA["properties"]["dedupe_key"]["pattern"])
    digest = "a" * 64
    assert pattern.fullmatch(f"需求变更:work/变更请求.md:base#R-01:{digest}")
    assert pattern.fullmatch(f"需求变更:变更请求.md:base#R-01:{digest}")
    assert pattern.fullmatch(f"缺陷:work/缺陷报告.md:base#R-01:{digest}")
    assert pattern.fullmatch(f"缺陷:缺陷报告.md:base#R-01:{digest}")
    assert pattern.fullmatch(f"base#R-01:{digest}")
    assert not pattern.fullmatch(f"需求变更:缺陷报告.md:base#R-01:{digest}")
    assert not pattern.fullmatch(f"缺陷:变更请求.md:base#R-01:{digest}")
    assert not pattern.fullmatch("x")


def _report_rule(path: str) -> dict:
    rules = [item for item in SCHEMA["allOf"]
             if item.get("if", {}).get("properties", {}).get("report")]
    return next(item for item in rules
                if item["if"]["properties"]["report"]["properties"]["path"]["const"] == path)


def test_schema_dedupe_prefix_is_bound_to_report_path() -> None:
    digest = "a" * 64
    work_change = _report_rule("work/变更请求.md")["then"]["properties"]["dedupe_key"]["pattern"]
    flat_change = _report_rule("变更请求.md")["then"]["properties"]["dedupe_key"]["pattern"]
    work_defect = _report_rule("work/缺陷报告.md")["then"]["properties"]["dedupe_key"]["pattern"]
    flat_defect = _report_rule("缺陷报告.md")["then"]["properties"]["dedupe_key"]["pattern"]
    assert re.fullmatch(work_change, f"需求变更:work/变更请求.md:base#R-01:{digest}")
    assert re.fullmatch(flat_change, f"需求变更:变更请求.md:base#R-01:{digest}")
    assert not re.fullmatch(flat_change, f"需求变更:work/变更请求.md:base#R-01:{digest}")
    assert not re.fullmatch(work_change, f"base#R-01:{digest}")
    assert re.fullmatch(work_defect, f"缺陷:work/缺陷报告.md:base#R-01:{digest}")
    assert re.fullmatch(work_defect, f"base#R-01:{digest}")
    assert re.fullmatch(flat_defect, f"缺陷:缺陷报告.md:base#R-01:{digest}")
    assert re.fullmatch(flat_defect, f"base#R-01:{digest}")
    assert not re.fullmatch(flat_defect, f"需求变更:变更请求.md:base#R-01:{digest}")


def test_resolve_report_path_tristate(tmp_path: Path) -> None:
    req = tmp_path / "req"
    req.mkdir()
    assert records.resolve_report_path(req, "缺陷") == "work/缺陷报告.md"
    (req / "缺陷报告.md").write_text("evidence\n", encoding="utf-8")
    assert records.resolve_report_path(req, "缺陷") == "缺陷报告.md"
    (req / "work").mkdir()
    (req / "work" / "缺陷报告.md").write_text("evidence\n", encoding="utf-8")
    with pytest.raises(records.BugRecordError):
        records.resolve_report_path(req, "缺陷")


def test_flat_report_record_roundtrip() -> None:
    digest = "a" * 64
    record = records.new_record("bug-flat", "base#R-01", "prod", digest,
                                report_path="缺陷报告.md")
    assert record["report"] == {"path": "缺陷报告.md", "sha256": digest}
    assert record["dedupe_key"] == f"缺陷:缺陷报告.md:base#R-01:{digest}"
    assert records.validate_record(record) == []
    assert records.dedupe_identity(record["dedupe_key"])[:2] == ("缺陷", "缺陷报告.md")


def test_requirement_change_record_uses_typed_report_and_dedupe() -> None:
    digest = "a" * 64
    record = records.new_record("change-1", "base#R-01", "prod", digest,
                                report_path="work/变更请求.md")
    assert record["report"] == {"path": "work/变更请求.md", "sha256": digest}
    assert record["dedupe_key"] == f"需求变更:work/变更请求.md:base#R-01:{digest}"
    assert records.validate_record(record) == []


def test_schema_ready_requires_implementation_and_resolved_state() -> None:
    ready = next(item for item in SCHEMA["allOf"]
                 if item.get("if", {}).get("properties", {}).get("backflow_status", {}).get("enum") == ["ready", "applied"]
                 and "source" not in item.get("if", {}).get("properties", {}))
    then = ready["then"]["properties"]
    assert then["impact"]["minItems"] == 1
    assert then["documents"]["minItems"] == 1
    # RFC-20261229-01 子案 C：ready/applied 态冲突只能是 resolved 或 obsolete（本轮未再产出的旧 open 留痕）
    assert then["conflicts"]["items"]["properties"]["status"].get("enum") == ["resolved", "obsolete"]
    impl_gate = next(item for item in SCHEMA["allOf"]
                     if item.get("if", {}).get("properties", {}).get("source", {}).get("properties", {}).get("mode", {}).get("enum") == ["staged", "range"])
    assert impl_gate["then"]["properties"]["source"]["properties"]["implementation_files"]["minItems"] == 1


def test_schema_solution_mode_allows_empty_implementation_files_with_documents() -> None:
    record = records.new_record(
        "CHG-20261228-01", "REQ-001#R-01", "prod", "a" * 64,
        report_path="work/变更请求.md", source_mode="solution",
    )
    doc_sha = "b" * 64
    record["backflow_status"] = "applied"
    record["root_cause"] = "方案层规则变更"
    record["impact"] = [{
        "id": "impact-1", "conflict_id": None, "kind": "prd",
        "target": "product/facts/demo-facts.md#L1", "evidence": "doc diff", "action": "confirmed",
    }]
    record["documents"] = [{
        "path": "product/facts/demo-facts.md", "action": "confirmed",
        "version": {"supported": False, "before": None, "after": None},
        "change_ref": None, "before_sha256": doc_sha, "after_sha256": doc_sha,
    }]
    records.refresh_hashes(record)
    assert record["source"]["implementation_files"] == []
    assert "solution" in SCHEMA["properties"]["source"]["properties"]["mode"]["enum"]
    # 校验 Draft 2020-12 allOf 中 staged/range 规则不命中 mode=solution
    mode_gate = next(
        item for item in SCHEMA["allOf"]
        if item.get("if", {}).get("properties", {}).get("source", {}).get("properties", {}).get("mode", {}).get("enum") == ["staged", "range"]
    )
    assert mode_gate["if"]["required"] == ["backflow_status", "source"]
    assert mode_gate["if"]["properties"]["source"]["required"] == ["mode"]
    assert record["source"]["mode"] not in mode_gate["if"]["properties"]["source"]["properties"]["mode"]["enum"]
    # 静态无 root 的 validate_record 必须拒绝伪造 source.mode=solution
    assert any("root" in f for f in records.validate_record(record))
