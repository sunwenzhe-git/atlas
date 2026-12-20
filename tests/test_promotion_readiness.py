#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

from _platform import platform_skip

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_ROOT / "scripts"))
import promotion_readiness as readiness  # noqa: E402


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def registry(tmp_path: Path, *, rules=None, evidence=None, freshness=None):
    evidence = evidence or [
        {"id": "report", "adapter": "json_file", "path": "report.json"},
        {"id": "ledger", "adapter": "json_file", "path": "ledger.json"},
    ]
    for item in evidence:
        if "sha256" not in item:
            path = tmp_path / item["path"]
            item["sha256"] = readiness._sha(path) if path.is_file() else "0" * 64
    data = {
        "schema_version": 1, "id": "demo", "title": "Demo", "target_level": "hard_gate",
        "authority_ref": "RFC-demo:1", "default": "hold", "lane": "slow",
        "evidence": evidence,
        "rules": rules or [
            {"id": "sample", "fact": "report.sample_size", "op": "gte", "value": 31},
            {"id": "green", "fact": "report.comparisons.all.pass", "op": "eq", "value": True},
            {"id": "bound", "fact": "report.run_id", "op": "eq", "value_from": "ledger.run_id"},
        ],
        "freshness": freshness or {"fact": "report.date", "max_age_days": 30},
    }
    path = tmp_path / "registry.json"
    write_json(path, data)
    return path


def seed(tmp_path: Path, *, sample_size=36, passed=True, run_id="r1", observed="2026-11-01"):
    write_json(tmp_path / "report.json", {"sample_size": sample_size, "date": observed,
                                           "run_id": run_id, "blocked": False,
                                           "comparisons": {"all": {"pass": passed}}})
    write_json(tmp_path / "ledger.json", {"run_id": run_id})


def test_synthetic_ready_is_deterministic(tmp_path: Path) -> None:
    seed(tmp_path)
    path = registry(tmp_path)
    first = readiness.evaluate_registry(tmp_path, path, date(2026, 11, 29))
    second = readiness.evaluate_registry(tmp_path, path, date(2026, 11, 29))
    assert first == second
    assert first["status"] == "ready"
    assert first["default"] == "hold"
    assert json.loads(first["transition_key"])[:3] == ["demo", "hard_gate", "ready"]


def test_boolean_rules_and_value_from(tmp_path: Path) -> None:
    seed(tmp_path, sample_size=40, passed=True)
    rules = [{"id": "logic", "all": [
        {"id": "either", "any": [
            {"id": "no", "fact": "report.sample_size", "op": "lt", "value": 10},
            {"id": "yes", "fact": "report.sample_size", "op": "gte", "value": 31},
        ]},
        {"id": "not-blocked", "not": {"id": "blocked", "fact": "report.blocked", "op": "eq", "value": True}},
        {"id": "same-run", "fact": "report.run_id", "op": "eq", "value_from": "ledger.run_id"},
    ]}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))
    assert result["status"] == "ready"


def test_transition_key_ignores_metric_and_digest_only_changes(tmp_path: Path) -> None:
    seed(tmp_path, sample_size=36)
    path = registry(tmp_path)
    first = readiness.evaluate_registry(tmp_path, path, date(2026, 11, 29))
    seed(tmp_path, sample_size=40)
    registry(tmp_path)
    second = readiness.evaluate_registry(tmp_path, path, date(2026, 11, 29))
    assert first["status"] == second["status"] == "ready"
    assert first["transition_key"] == second["transition_key"]


def test_not_ready_when_rule_fails(tmp_path: Path) -> None:
    seed(tmp_path, sample_size=20)
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path), date(2026, 11, 29))
    assert result["status"] == "not_ready"
    assert result["failed_rules"] == ["sample"]


def test_missing_and_null_facts_are_blocked(tmp_path: Path) -> None:
    seed(tmp_path)
    report = json.loads((tmp_path / "report.json").read_text())
    report["sample_size"] = None
    write_json(tmp_path / "report.json", report)
    result = readiness.evaluate_registry(
        tmp_path, registry(tmp_path, rules=[{"id": "nullable", "fact": "report.sample_size", "op": "eq", "value": None}]),
        date(2026, 11, 29))
    assert result["status"] == "blocked"
    assert any("null" in reason for reason in result["reason_codes"])


def test_stale_evidence_has_priority_over_not_ready(tmp_path: Path) -> None:
    seed(tmp_path, sample_size=20, observed="2026-01-01")
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path), date(2026, 11, 29))
    assert result["status"] == "evidence_stale"


def test_blocked_has_priority_over_stale(tmp_path: Path) -> None:
    seed(tmp_path, observed="2026-01-01")
    (tmp_path / "ledger.json").unlink()
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_digest_mismatch_and_unknown_adapter_are_blocked(tmp_path: Path) -> None:
    seed(tmp_path)
    evidence = [{"id": "report", "adapter": "json_file", "path": "report.json", "sha256": "0" * 64}]
    rules = [{"id": "sample", "fact": "report.sample_size", "op": "gte", "value": 31}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, evidence=evidence, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"
    evidence = [{"id": "report", "adapter": "shell", "path": "report.json"}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, evidence=evidence, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_path_escape_and_symlink_are_blocked(tmp_path: Path) -> None:
    seed(tmp_path)
    outside = tmp_path.parent / f"{tmp_path.name}-outside.json"
    write_json(outside, {"sample_size": 36, "date": "2026-11-01", "run_id": "r1",
                         "comparisons": {"all": {"pass": True}}})
    evidence = [{"id": "report", "adapter": "json_file", "path": f"../{outside.name}"}]
    rules = [{"id": "sample", "fact": "report.sample_size", "op": "gte", "value": 31}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, evidence=evidence, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"
    (tmp_path / "report.json").unlink()
    (tmp_path / "report.json").symlink_to(outside)
    evidence = [{"id": "report", "adapter": "json_file", "path": "report.json"}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, evidence=evidence, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_duplicate_keys_and_unknown_operator_are_blocked(tmp_path: Path) -> None:
    seed(tmp_path)
    (tmp_path / "report.json").write_text('{"sample_size": 36, "sample_size": 37}', encoding="utf-8")
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path), date(2026, 11, 29))
    assert result["status"] == "blocked"
    seed(tmp_path)
    rules = [{"id": "bad", "fact": "report.sample_size", "op": "regex", "value": ".*"}]
    with pytest.raises(readiness.RegistryError):
        readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))


def test_future_and_malformed_dates_are_blocked(tmp_path: Path) -> None:
    seed(tmp_path, observed="2099-01-01")
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path), date(2026, 11, 29))
    assert result["status"] == "blocked" and "freshness_future" in result["reason_codes"]
    seed(tmp_path, observed="2026-11-01junk")
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_any_does_not_hide_missing_fact(tmp_path: Path) -> None:
    seed(tmp_path)
    rules = [{"id": "logic", "any": [
        {"id": "ok", "fact": "report.sample_size", "op": "gte", "value": 1},
        {"id": "missing", "fact": "report.does_not_exist", "op": "eq", "value": 1},
    ]}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_bad_adapter_shapes_and_duplicate_guardrails_are_blocked(tmp_path: Path) -> None:
    seed(tmp_path)
    evidence = [{"id": "report", "adapter": "recall_report", "path": "report.json"}]
    rules = [{"id": "r", "fact": "report.sample_size", "op": "gte", "value": 1}]
    write_json(tmp_path / "report.json", {"sample_size": 36, "date": "2026-11-01", "run_id": "r1",
                                           "comparisons": [], "guardrails": []})
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, evidence=evidence, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"
    write_json(tmp_path / "report.json", {"sample_size": 36, "date": "2026-11-01", "run_id": "r1",
                                           "comparisons": {}, "guardrails": [{"metric": "x", "pass": False}, {"metric": "x", "pass": True}]})
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, evidence=evidence, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_sha256_is_required_and_rule_ids_cannot_collide(tmp_path: Path) -> None:
    seed(tmp_path)
    path = registry(tmp_path)
    data = json.loads(path.read_text())
    del data["evidence"][0]["sha256"]
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(readiness.RegistryError):
        readiness.evaluate_registry(tmp_path, path, date(2026, 11, 29))
    rules = [{"id": "a,rule:b", "fact": "report.sample_size", "op": "gte", "value": 31}]
    with pytest.raises(readiness.RegistryError):
        readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))


def test_registry_fallback_is_complete_and_isolated(tmp_path: Path) -> None:
    reg_dir = tmp_path / "promotions"
    reg_dir.mkdir()
    (reg_dir / "bad.json").write_text("{bad", encoding="utf-8")
    seed(tmp_path)
    good = registry(tmp_path)
    shutil.move(good, reg_dir / "demo.json")
    results = readiness.evaluate_all(tmp_path, reg_dir, date(2026, 11, 29))
    assert len(results) == 2
    bad = next(item for item in results if item["id"] == "bad")
    assert bad["status"] == "blocked"
    assert {"transition_key", "target_level", "lane", "failed_rules", "evidence"} <= set(bad)
    assert next(item for item in results if item["id"] == "demo")["status"] == "ready"


def test_registry_filename_must_match_declared_id(tmp_path: Path) -> None:
    reg_dir = tmp_path / "promotions"
    reg_dir.mkdir()
    seed(tmp_path)
    first = registry(tmp_path)
    shutil.copy2(first, reg_dir / "wrong.json")
    results = readiness.evaluate_all(tmp_path, reg_dir, date(2026, 11, 29))
    assert len(results) == 1 and results[0]["status"] == "blocked"


def test_schema_and_runtime_operator_sets_match() -> None:
    schema = json.loads((PKG_ROOT / "duty-review/promotions/schema.json").read_text())
    leaf = schema["$defs"]["rule"]["oneOf"][-1]
    assert set(leaf["properties"]["op"]["enum"]) == readiness.OPERATORS
    assert "sha256" in schema["properties"]["evidence"]["items"]["required"]


def test_contains_is_type_strict_and_string_safe(tmp_path: Path) -> None:
    seed(tmp_path)
    write_json(tmp_path / "report.json", {"sample_size": 36, "date": "2026-11-01", "run_id": "r1",
                                           "v": [1], "text": "abc", "comparisons": {"all": {"pass": True}}})
    rules = [{"id": "c", "fact": "report.v", "op": "contains", "value": [True]}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))
    assert result["status"] == "not_ready"
    rules = [{"id": "c", "fact": "report.text", "op": "contains", "value": [1]}]
    result = readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))
    assert result["status"] == "blocked"


def test_duplicate_rule_ids_are_rejected(tmp_path: Path) -> None:
    seed(tmp_path)
    rules = [{"id": "same", "fact": "report.sample_size", "op": "gte", "value": 31},
             {"id": "same", "fact": "report.run_id", "op": "eq", "value": "r1"}]
    with pytest.raises(readiness.RegistryError):
        readiness.evaluate_registry(tmp_path, registry(tmp_path, rules=rules), date(2026, 11, 29))


def test_real_recall_p3_golden_is_not_ready() -> None:
    result = readiness.evaluate_registry(
        PKG_ROOT, PKG_ROOT / "duty-review/promotions/recall-p3.json", date(2026, 11, 29))
    assert result["status"] == "not_ready"
    assert "rule:campaign-green" in result["reason_codes"]
    assert "rule:independent-review" in result["reason_codes"]


@platform_skip(
    expected_on=["windows-native"],
    kind="platform_exclusive",
    reason="duty_signals.sh 需 POSIX bash 或 Windows Git Bash 运行环境",
)
def test_duty_signals_reads_readiness_without_breaking_minimal_repo(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "duty-review").mkdir()
    shutil.copy2(PKG_ROOT / "scripts/duty_signals.sh", root / "scripts/duty_signals.sh")
    shutil.copy2(PKG_ROOT / "scripts/promotion_readiness.py", root / "scripts/promotion_readiness.py")
    (root / "duty-review/families.py").write_text("print('{}')\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "t@t"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "t"], check=True)
    seed(root, observed=date.today().isoformat())
    registry(root)
    (root / "duty-review/promotions").mkdir()
    shutil.move(root / "registry.json", root / "duty-review/promotions/demo.json")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "init"], check=True)
    from _support.win_compat import bash_executable
    env = {k: v for k, v in os.environ.items() if k != "ATLAS_PLAYGROUND_ROOT"}
    pr = subprocess.run([bash_executable(), str(root / "scripts/duty_signals.sh"), "yesterday"], cwd=root,
                        env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert pr.returncode == 0, pr.stderr
    assert "升档就绪台账" in pr.stdout
    assert '"id": "demo"' in pr.stdout and '"status": "ready"' in pr.stdout


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
