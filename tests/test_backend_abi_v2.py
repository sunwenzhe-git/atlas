#!/usr/bin/env python3
"""backend ABI v2.1 冻结契约的出厂测试（P0）。

覆盖：正控 / 空控 / 非法 JSON / 重复 test_id / 非法路径 / 未知维度 /
覆盖不完整 / execution 未知 id / 失败结果 / skipped 不计覆盖 /
enforce 缺 result / 报告过期 / waiver 只记债务 / 基线净减 / targets 重名。
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


abi = _load("backend_abi_v2", "_support/backend_abi_v2.py")

AC = "AC-PAYMENT-001"


def ndjson(*records) -> str:
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n"


def header(**over) -> dict:
    base = {
        "kind": "header",
        "schema_version": 2,
        "producer": {"name": "pytest", "version": "8.0"},
        "coverage_complete": True,
        "parse_errors": [],
        "warnings": [],
    }
    base.update(over)
    return base


def _test_rec(test_id: str, acs=(), weak=(), file: str = "backend/tests/test_x.py",
             line: int = 1) -> dict:
    return {
        "kind": "test",
        "test_id": test_id,
        "name": test_id.split("::")[-1],
        "file": file,
        "line": line,
        "acs": [
            {"id": ac, "source": "marker", "dims": list(dims), "dims_bad": []}
            for ac, dims in acs
        ],
        "weak_reasons": list(weak),
    }


def footer(count: int) -> dict:
    return {"kind": "footer", "count": count}


def manifest(*tests, **header_over) -> str:
    return ndjson(header(**header_over), *tests, footer(len(tests)))


def exec_rec(test_id: str, outcome: str, **extra) -> dict:
    return {
        "kind": "execution",
        "schema_version": 2,
        "test_id": test_id,
        "outcome": outcome,
        **extra,
    }


def executions(*records) -> str:
    return ndjson(*records)


def _valid_pair():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
    e = abi.parse_execution(executions(exec_rec("t1", "passed")))
    return m, e


def test_positive_control_passes():
    m, e = _valid_pair()
    assert m.exit_code == 0 and not m.errors
    assert e.exit_code == 0 and not e.errors
    res = abi.evaluate_gate(m, e, {AC})
    assert res.status == "PASS" and res.exit_code == 0
    assert res.coverage[AC] == {"covered": True, "dims": ["C01"]}


def test_empty_declaration_is_na():
    decl = abi.validate_declaration(None)
    assert decl.status == "N/A" and decl.exit_code == 0


def test_invalid_json_is_contract_error():
    m = abi.parse_manifest('{"kind": "header"}\nnot-json\n')
    assert m.exit_code == 2
    assert any("非法 JSON" in err for err in m.errors)
    res = abi.evaluate_gate(m, abi.parse_execution(""), set())
    assert res.exit_code == 2


def test_duplicate_test_id_is_contract_error():
    m = abi.parse_manifest(manifest(_test_rec("t1"), _test_rec("t1")))
    assert m.exit_code == 2
    assert any("重复" in err for err in m.errors)


def test_absolute_or_parent_path_rejected():
    absolute = abi.parse_manifest(manifest(_test_rec("t1", file="/etc/passwd")))
    assert any("项目根相对" in err for err in absolute.errors)
    parent = abi.parse_manifest(manifest(_test_rec("t1", file="../escape.py")))
    assert any("项目根相对" in err for err in parent.errors)
    assert absolute.exit_code == 2 and parent.exit_code == 2


def test_unknown_dim_moves_to_dims_bad():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01", "C99"])])))
    assert m.exit_code == 0
    ac = m.tests[0]["acs"][0]
    assert ac["dims"] == ["C01"]
    assert "C99" in ac["dims_bad"]
    assert any("dims_bad" in warn for warn in m.warnings)


def test_coverage_complete_false_blocks_in_enforce():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])]),
                                    coverage_complete=False))
    e = abi.parse_execution(executions(exec_rec("t1", "passed")))
    assert abi.evaluate_gate(m, e, {AC}, mode="enforce").status == "FAIL"
    assert abi.evaluate_gate(m, e, {AC}, mode="enforce").exit_code == 1
    assert abi.evaluate_gate(m, e, {AC}, mode="advisory").exit_code == 0
    assert abi.evaluate_gate(m, e, {AC}).coverage[AC]["covered"] is False


def test_execution_unknown_id_is_warning():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
    e = abi.parse_execution(executions(exec_rec("t1", "passed"), exec_rec("ghost", "passed")))
    res = abi.evaluate_gate(m, e, {AC})
    assert res.exit_code == 0
    assert any("未知 test_id" in warn for warn in res.warnings)


def test_failed_or_error_outcome_fails():
    for outcome in ("failed", "error"):
        m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
        e = abi.parse_execution(executions(exec_rec("t1", outcome)))
        res = abi.evaluate_gate(m, e, {AC}, mode="advisory")
        assert res.status == "FAIL" and res.exit_code == 1
        assert res.failed_tests == ["t1"]


def test_skipped_does_not_count_coverage():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
    e = abi.parse_execution(executions(exec_rec("t1", "skipped")))
    res = abi.evaluate_gate(m, e, {AC}, mode="enforce")
    assert res.coverage[AC]["covered"] is False
    assert res.status == "FAIL" and res.exit_code == 1


def test_enforce_missing_result_not_ready():
    cfg = {
        "mode": "enforce",
        "targets": [
            {"name": "backend", "extractor": "pytest", "test_dir": "backend/tests"}
        ],
    }
    decl = abi.validate_declaration(cfg)
    assert decl.exit_code == 3
    assert any("result" in reason for reason in decl.not_ready)


def test_stale_report_not_ready(tmp_path: Path):
    out = tmp_path / ".adapter-out"
    out.mkdir()
    report = out / "result.json"
    report.write_text("{}", encoding="utf-8")
    os.utime(report, (1000, 1000))
    reasons = abi.check_report_freshness(
        ".adapter-out/result.json", root=tmp_path, run_started_at=2000
    )
    assert reasons and "过期" in reasons[0]
    fresh = abi.check_report_freshness(
        ".adapter-out/result.json", root=tmp_path, run_started_at=500
    )
    assert fresh == []
    m, e = _valid_pair()
    res = abi.evaluate_gate(m, e, {AC}, not_ready=reasons)
    assert res.exit_code == 3


def test_waiver_only_records_debt():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
    e = abi.parse_execution(
        executions(exec_rec("t1", "skipped", skip_reason="waiver: 外部沙箱未就绪"))
    )
    res = abi.evaluate_gate(m, e, {AC}, mode="enforce")
    assert res.coverage[AC]["covered"] is False
    assert res.waived_debt == [AC]
    assert res.status == "FAIL" and res.exit_code == 1

    debt = abi.evaluate_gate(m, e, {AC}, mode="enforce", debt_policy=True)
    assert debt.waived_debt == [AC]
    assert debt.coverage[AC]["covered"] is False
    assert debt.status == "WARN" and debt.exit_code == 0


def test_baseline_net_decrease_fails():
    m = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
    e = abi.parse_execution(executions(exec_rec("t1", "skipped")))
    baseline = {AC: {"covered": True, "dims": ["C01"]}}
    res = abi.evaluate_gate(m, e, {AC}, mode="advisory", baseline=baseline)
    assert res.exit_code == 1
    assert any("覆盖净减" in warn for warn in res.warnings)

    m2 = abi.parse_manifest(manifest(_test_rec("t1", acs=[(AC, ["C01"])])))
    e2 = abi.parse_execution(executions(exec_rec("t1", "passed")))
    dim_baseline = {AC: {"covered": True, "dims": ["C01", "C02"]}}
    res2 = abi.evaluate_gate(m2, e2, {AC}, mode="enforce", baseline=dim_baseline)
    assert res2.exit_code == 1
    assert any("维度净减" in warn for warn in res2.warnings)


def test_duplicate_target_name_is_contract_error():
    cfg = {
        "mode": "advisory",
        "targets": [
            {"name": "backend", "extractor": "pytest"},
            {"name": "backend", "extractor": "pytest"},
        ],
    }
    decl = abi.validate_declaration(cfg)
    assert decl.exit_code == 2
    assert any("重名" in err for err in decl.errors)


def test_flat_declaration_is_rejected():
    decl = abi.validate_declaration({"mode": "advisory", "extractor": "pytest"})
    assert decl.exit_code == 2
    assert any("targets" in err for err in decl.errors)


def test_v1_records_are_rejected():
    v1_header = {
        "kind": "header",
        "schema_version": 1,
        "producer": {"name": "legacy", "version": "1"},
        "coverage_complete": True,
        "parse_errors": [],
        "warnings": [],
    }
    manifest = abi.parse_manifest(ndjson(v1_header, footer(0)))
    assert manifest.exit_code == 2
    assert manifest.errors

    v1_exec = abi.parse_execution(
        ndjson({"kind": "execution", "schema_version": 1, "test_id": "t1", "outcome": "passed"})
    )
    assert v1_exec.exit_code == 2
    assert v1_exec.errors


def test_frozen_schema_loads_and_accepts_valid_records():
    schema_errors = abi._schema_errors(header())
    assert schema_errors == []


# --------------------------------------------------------------------------- #
# 接线校验器（路线 A）
# --------------------------------------------------------------------------- #
vabi = _load("validate_backend_abi_v2", "validators/validate_backend_abi_v2.py")


def _project(
    tmp_path: Path,
    *,
    prd_acs=("AC-PAYMENT-001",),
    test_code: str | None = None,
    exec_records: list[dict] | None = None,
    with_targets: bool = True,
    with_backend_test: bool = True,
    with_result: bool = True,
    mode: str = "enforce",
    baseline: dict | None = None,
) -> Path:
    prd_dir = tmp_path / "product" / "facts"
    prd_dir.mkdir(parents=True)
    lines = ["# PRD", "## 五、验收标准", "| AC ID | 场景 | 回指规则 |", "|---|---|---|"]
    for ac in prd_acs:
        lines.append(f"| `{ac}` | Given x When y Then z | `R-001` |")
    (prd_dir / "test-facts.md").write_text("\n".join(lines), encoding="utf-8")

    profile = [
        "product: 测试项目",
        "origin: greenfield",
        "apps:",
        "  - name: backend",
        "    path: backend",
        "    kind: backend",
        "    role: landing",
        "    stack: python",
    ]
    if with_backend_test:
        profile += ["backend_test:", f"  mode: {mode}"]
        if with_targets:
            profile += [
                "  targets:",
                "    - name: backend",
                "      test_dir: backend/tests",
                "      extractor: pytest",
            ]
            if with_result:
                profile += ["      result: .adapter-out/exec.ndjson"]
    (tmp_path / "product" / "stack-profile.yaml").write_text(
        "\n".join(profile), encoding="utf-8")

    test_dir = tmp_path / "backend" / "tests"
    test_dir.mkdir(parents=True)
    code = test_code if test_code is not None else (
        'import pytest\n\n'
        '@pytest.mark.ac("AC-PAYMENT-001")\n'
        'def test_ok():\n'
        '    assert True\n'
    )
    (test_dir / "test_sample.py").write_text(code, encoding="utf-8")

    out = tmp_path / ".adapter-out"
    out.mkdir(exist_ok=True)
    records = exec_records if exec_records is not None else [
        {"test_id": "backend/tests/test_sample.py::test_ok", "outcome": "passed"}
    ]
    (out / "exec.ndjson").write_text(
        "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")

    if baseline is not None:
        baseline_path = tmp_path / abi.BASELINE_PATH
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(
            json.dumps(baseline, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_validator_pass(tmp_path: Path):
    root = _project(
        tmp_path,
        baseline={"AC-PAYMENT-001": {"covered": True, "dims": []}},
    )
    code, payload = vabi.validate(root)
    assert code == 0, payload
    assert payload["status"] == "PASS"
    assert payload["coverage"]["AC-PAYMENT-001"]["covered"] is True


def test_validator_missing_baseline_is_warn_not_block(tmp_path: Path):
    code, payload = vabi.validate(_project(tmp_path, mode="advisory"))
    assert code == 0
    assert payload["status"] == "WARN"
    assert any("基线未落盘" in check["detail"] for check in payload["checks"])


def test_validator_missing_baseline_in_enforce_is_not_ready(tmp_path: Path):
    code, payload = vabi.validate(_project(tmp_path))
    assert code == 3
    assert payload["status"] == "未就绪"


def test_validator_baseline_regression_fails_in_advisory(tmp_path: Path):
    root = _project(
        tmp_path,
        mode="advisory",
        baseline={"AC-PAYMENT-001": {"covered": True, "dims": ["C01"]}},
        exec_records=[
            {"test_id": "backend/tests/test_sample.py::test_ok", "outcome": "skipped"}
        ],
    )
    code, payload = vabi.validate(root)
    assert code == 1
    assert any("[BASELINE]" in check["detail"] for check in payload["checks"])


def test_validator_corrupt_baseline_is_contract_error(tmp_path: Path):
    root = _project(tmp_path)
    baseline_path = root / abi.BASELINE_PATH
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text("not-json", encoding="utf-8")
    code, payload = vabi.validate(root)
    assert code == 2
    assert payload["status"] == "FAIL"


def test_validator_failed_outcome(tmp_path: Path):
    root = _project(
        tmp_path,
        baseline={"AC-PAYMENT-001": {"covered": True, "dims": []}},
        exec_records=[
            {"test_id": "backend/tests/test_sample.py::test_ok", "outcome": "failed"}
        ],
    )
    code, payload = vabi.validate(root)
    assert code == 1
    assert payload["status"] == "FAIL"


def test_validator_flat_config_is_not_ready(tmp_path: Path):
    code, payload = vabi.validate(_project(tmp_path, with_targets=False))
    assert code == 3
    assert payload["status"] == "未就绪"


def test_validator_missing_result_is_not_ready(tmp_path: Path):
    code, payload = vabi.validate(_project(tmp_path, with_result=False))
    assert code == 3
    assert payload["status"] == "未就绪"


def test_validator_dangling_ac_fails_in_enforce(tmp_path: Path):
    root = _project(
        tmp_path,
        prd_acs=("AC-OK-001",),
        baseline={"AC-OK-001": {"covered": True, "dims": []}},
        test_code=(
            'import pytest\n\n'
            '@pytest.mark.ac("AC-GHOST-999")\n'
            'def test_ok():\n'
            '    assert True\n'
        ),
    )
    facts = root / "product/facts/test-facts.md"
    original = facts.read_text(encoding="utf-8")
    facts.write_text(original + "\n\n仅引用 AC-GHOST-999\n"
                     "<!--\n| AC-GHOST-999 | 已退役 | R-001 |\n-->\n"
                     "~~~md\n| AC-GHOST-999 | 示例 | R-001 |\n~~~\n", encoding="utf-8")
    code, payload = vabi.validate(root)
    assert code == 1
    assert payload["dangling_acs"] == ["AC-GHOST-999"]


def test_validator_without_backend_test_is_na(tmp_path: Path):
    code, payload = vabi.validate(_project(tmp_path, with_backend_test=False))
    assert code == 0
    assert payload["status"] == "N/A"


# --------------------------------------------------------------------------- #
# 基线落盘脚本
# --------------------------------------------------------------------------- #
baseline_script = _load("backend_abi_v2_baseline", "scripts/backend_abi_v2_baseline.py")


def test_baseline_plan_accepts_coverage_growth():
    current = {"AC-1": {"covered": True, "dims": ["C02", "C01"]}}
    previous = {"AC-1": {"covered": True, "dims": ["C01"]}}
    baseline, reasons = baseline_script.plan_baseline(current, previous)
    assert reasons == []
    assert baseline == {"AC-1": {"covered": True, "dims": ["C01", "C02"]}}


def test_baseline_plan_rejects_regression():
    current = {"AC-1": {"covered": False, "dims": []}}
    previous = {"AC-1": {"covered": True, "dims": ["C01"]}}
    baseline, reasons = baseline_script.plan_baseline(current, previous)
    assert baseline is None
    assert any("净减" in reason for reason in reasons)


def test_baseline_plan_force_overrides_regression():
    current = {"AC-1": {"covered": False, "dims": []}}
    previous = {"AC-1": {"covered": True, "dims": ["C01"]}}
    baseline, reasons = baseline_script.plan_baseline(current, previous, force=True)
    assert reasons == []
    assert baseline == {"AC-1": {"covered": False, "dims": []}}


def test_baseline_plan_rejects_empty():
    baseline, reasons = baseline_script.plan_baseline({}, {})
    assert baseline is None
    assert any("覆盖为空" in reason for reason in reasons)


def test_baseline_script_writes_snapshot(tmp_path: Path):
    root = _project(tmp_path)
    proc = subprocess.run(
        [sys.executable, str(PKG_ROOT / "scripts" / "backend_abi_v2_baseline.py"),
         "--root", str(root), "--write"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    path = root / ".atlas" / "runs" / "backend-abi-v2-baseline.json"
    assert path.is_file()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data == {"AC-PAYMENT-001": {"covered": True, "dims": []}}
