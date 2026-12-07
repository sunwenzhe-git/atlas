#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_ROOT / "scripts"))
import recall_report  # noqa: E402
from recall_report import _comparison, _guardrails, build_report, render_markdown  # noqa: E402


def write_task(root: Path, task_id: str, closed: str, *, predicted=(), actual=(),
               states=None, domain="web", advisory=(), month="2026-11"):
    task_dir = root / ".atlas/tasks/archive" / month / task_id
    task_dir.mkdir(parents=True)
    impact = {"category": "impact", "touched_files": list(predicted), "inputs": {"paths": []},
              "layers": [], "aoci_candidates_2hop": list(advisory)}
    digest = hashlib.sha256(json.dumps(sorted(predicted), ensure_ascii=False).encode()).hexdigest()
    rec = {"schema_version": 2, "task_id": task_id, "closed_at": closed,
           "prediction_id": "p-" + task_id, "predicted_digest": digest,
           "actual_files": list(actual), "miss_known": [], "cross_domain_leak": [],
           "file_states": states or {p: "known" for p in actual}, "waiver": None,
           "skip_reason": [], "warns": [], "weak_base": False}
    manifest = {"schema_version": 1, "scope_paths": list(predicted),
                "aoci_candidates": list(predicted), "aoci_candidates_2hop": list(advisory),
                "cold_files": [],
                "injected": {"spec_chars": 10, "advisory_chars": 5}}
    (task_dir / "task.json").write_text(json.dumps({"id": task_id, "affected_domains": [domain]}), encoding="utf-8")
    (task_dir / "impact.json").write_text(json.dumps(impact), encoding="utf-8")
    (task_dir / "dispatch-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (task_dir / "impact-reconcile.json").write_text(json.dumps(rec), encoding="utf-8")
    return digest


def test_zero_denominators_are_na_and_non_ascii_is_deterministic(tmp_path: Path) -> None:
    write_task(tmp_path, "空", "2026-11-01T00:00:00+00:00")
    write_task(tmp_path, "有改动", "2026-11-02T00:00:00+00:00", predicted=["旧.py"], actual=["旧.py"])
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    first = build_report(tmp_path)
    second = build_report(tmp_path)
    assert first == second
    assert first["split"]["development"] == 1 and first["split"]["validation"] == 1
    assert first["conclusion"] == "insufficient_samples"
    assert first["metrics"]["unassigned"]["recall"]["n"] == 1
    assert first["metrics"]["unassigned"]["recall"]["value"] == 1.0
    assert first["metrics"]["unassigned"]["over_rate"]["denominator"] == 1
    assert before == {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert "Recall report" in render_markdown(first)


def test_empty_single_task_has_na_not_zero(tmp_path: Path) -> None:
    write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00")
    report = build_report(tmp_path, holdout="none")
    metrics = report["metrics"]["unassigned"]
    assert metrics["recall"]["value"] is None
    assert metrics["over_rate"]["value"] is None
    assert metrics["advisory_recall"]["value"] is None
    assert metrics["hard_miss"]["value"] == 0


def test_time_split_and_domain_holdout(tmp_path: Path) -> None:
    for i in range(10):
        write_task(tmp_path, f"T{i:02}", f"2026-11-{i + 1:02}T00:00:00+00:00",
                   domain="api" if i == 9 else "web")
    report = build_report(tmp_path, domain_holdout="api")
    assert report["split"] == {"development": 6, "validation": 3, "holdout": "last30",
                               "domain_holdout": "api", "held_domain_tasks": 1}
    assert report["domain_holdout"]["unassigned"]["recall"]["value"] is None


def test_preregistered_threshold_values_are_consumed() -> None:
    def record(escaped: int, hard: int, success: bool = True, over: int = 1) -> dict:
        return {"task_id": "T", "counts": {"escaped_defect": escaped, "hard_miss": hard,
                "over": over, "predicted": 100, "hits": 50, "actual": 100},
                "values": {"task_success": success}}
    result = _comparison([record(0, 0, True, 10)], [record(1, 1, False, 11)], {
        "escaped_defect_max_increase": 1, "task_success_min_decrease": 1,
        "production_hard_miss_non_increasing": False,
        "production_over_relative_increase_max": 0.2,
        "over_growth_requires_recall_improvement": False})
    assert all(check["pass"] is not False for check in result["checks"])


def test_task_success_regression_cannot_be_cancelled_by_another_pair() -> None:
    def record(task_id: str, success: bool) -> dict:
        return {"task_id": task_id, "counts": {"escaped_defect": 0},
                "values": {"task_success": success}}
    result = _comparison([record("A", True), record("B", False)],
                         [record("A", False), record("B", True)], {},
                         business=False)
    assert result["pass"] is False
    assert result["checks"][0]["worst_pair_delta"] == -1


def test_diff_base_mismatch_is_inconsistent_not_covered(tmp_path: Path) -> None:
    write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a"])
    path = tmp_path / ".atlas/tasks/archive/2026-11/T/impact-reconcile.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["warns"] = ["diff-base 不一致：a ≠ b"]
    path.write_text(json.dumps(data), encoding="utf-8")
    report = build_report(tmp_path)
    assert report["coverage"] == 0
    assert report["metrics"]["unassigned"]["measurement_validity"]["inconsistent"] == 1
    assert report["metrics"]["unassigned"]["recall"]["n"] == 0


def test_weak_base_is_excluded_from_metric_aggregation(tmp_path: Path) -> None:
    write_task(tmp_path, "WEAK", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a"])
    weak = tmp_path / ".atlas/tasks/archive/2026-11/WEAK/impact-reconcile.json"
    data = json.loads(weak.read_text(encoding="utf-8"))
    data["weak_base"] = True
    weak.write_text(json.dumps(data), encoding="utf-8")
    write_task(tmp_path, "GOOD", "2026-11-02T00:00:00+00:00", predicted=["a"], actual=["a", "b"],
               states={"a": "known", "b": "cold"})
    report = build_report(tmp_path)
    assert report["metrics"]["unassigned"]["recall"]["value"] == 0.5
    assert report["metrics"]["unassigned"]["measurement_validity"]["weak_base"] == 1
    assert report["coverage"] == 0.5


def test_time_split_keeps_all_arms_of_a_task_together(tmp_path: Path) -> None:
    base_digests = {task_id: write_task(tmp_path, task_id, closed, predicted=["a"], actual=["a"])
                    for task_id, closed in (("T1", "2026-11-01T00:00:00+00:00"),
                                            ("T2", "2026-11-02T00:00:00+00:00"))}
    candidate_digests = {task_id: write_task(tmp_path, task_id, closed, predicted=["a", "b"],
                                             actual=["a", "b"], month="2026-10")
                         for task_id, closed in (("T1", "2026-10-01T00:00:00+00:00"),
                                                 ("T2", "2026-10-02T00:00:00+00:00"))}
    results = [{"task_id": task_id, "arm": arm,
                "prediction_digest": candidate_digests[task_id] if arm == "candidate" else base_digests[task_id],
                "status": "pass", "task_success": True, "usage": {}}
               for task_id in base_digests for arm in ("off", "base", "candidate")]
    report = build_report(tmp_path, {"results": results})
    assert report["split"]["development"] == 1 and report["split"]["validation"] == 1
    assert report["comparisons"]["holdout"]["paired_tasks"] == 1


def test_no_paired_attempts_is_not_a_pass() -> None:
    result = _comparison([{"task_id": "T", "attempt": 1, "counts": {}, "values": {}}],
                         [{"task_id": "T", "attempt": 2, "counts": {}, "values": {}}], {})
    assert result["paired_tasks"] == 0 and result["pass"] is None
    assert all(check["evaluated"] is False for check in result["checks"])


def test_missing_closed_at_sorts_after_dated_tasks(tmp_path: Path) -> None:
    results = [{"task_id": "NEW", "arm": "off", "closed_at": "2026-11-20", "status": "pass"},
               {"task_id": "OLD", "arm": "off", "closed_at": "2026-11-01", "status": "pass"},
               {"task_id": "MISSING", "arm": "off", "status": "pass"}]
    report = build_report(tmp_path, {"results": results})
    assert report["split"]["development"] == 2 and report["split"]["validation"] == 1


def test_null_threshold_is_skipped_without_type_error() -> None:
    def record() -> dict:
        return {"task_id": "T", "counts": {"escaped_defect": 0}, "values": {"task_success": True}}
    result = _comparison([record()], [record()], {"task_success_min_decrease": None,
                                                   "escaped_defect_max_increase": None})
    assert next(c for c in result["checks"] if c["metric"] == "task_success")["evaluated"] is False
    assert next(c for c in result["checks"] if c["metric"] == "escaped_defect")["evaluated"] is False


def test_all_unevaluated_checks_do_not_pass() -> None:
    def record() -> dict:
        return {"task_id": "T", "counts": {"escaped_defect": 5}, "values": {"task_success": False}}
    result = _comparison([record()], [record()], {"task_success_min_decrease": None,
                                                   "escaped_defect_max_increase": None},
                         business=False)
    assert result["pass"] is None


def test_null_weak_base_budget_is_not_evaluated() -> None:
    arms = {"unassigned": {"measurement_validity": {"covered": 1, "weak_base": 1}}}
    checks = _guardrails(arms, {"weak_base_rate_max": None}, {})
    weak = next(c for c in checks if c["metric"] == "weak_base_rate")
    assert weak["evaluated"] is False and weak["pass"] is None


def test_single_sample_wall_time_is_not_evaluated() -> None:
    arms = {"base": {"time": {"p90": 1.0, "n": 1}},
            "candidate": {"time": {"p90": 3.0, "n": 1}}}
    check = next(c for c in _guardrails(arms, {"wall_time_p90_relative_increase_max": 1}, {})
                 if c["metric"] == "time")
    assert check["evaluated"] is False and check["pass"] is None


def test_two_sample_wall_time_is_evaluated() -> None:
    arms = {"base": {"time": {"p90": 1.0, "n": 2}},
            "candidate": {"time": {"p90": 1.5, "n": 2}}}
    checks = _guardrails(arms, {"wall_time_p90_relative_increase_max": 1}, {})
    assert next(c for c in checks if c["metric"] == "time")["pass"] is True
    arms["candidate"]["time"]["p90"] = 3.0
    checks = _guardrails(arms, {"wall_time_p90_relative_increase_max": 1}, {})
    assert next(c for c in checks if c["metric"] == "time")["pass"] is False


def test_same_prediction_digest_uses_distinct_arm_reconcile(tmp_path: Path) -> None:
    digest = write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a"])
    base_dir = tmp_path / ".atlas/tasks/archive/2026-11/T"
    candidate_dir = tmp_path / ".atlas/tasks/archive/2026-10/T"
    candidate_dir.mkdir(parents=True)
    for name in ("task.json", "impact.json", "dispatch-manifest.json"):
        shutil.copy2(base_dir / name, candidate_dir / name)
    base_report = json.loads((base_dir / "impact-reconcile.json").read_text())
    base_report["arm"] = "base"
    (base_dir / "impact-reconcile.json").write_text(json.dumps(base_report), encoding="utf-8")
    candidate_report = {**base_report, "arm": "candidate", "actual_files": ["a", "b"],
                        "file_states": {"a": "known", "b": "cold"}}
    (candidate_dir / "impact-reconcile.json").write_text(json.dumps(candidate_report), encoding="utf-8")
    results = [{"task_id": "T", "arm": arm, "prediction_digest": digest,
                "status": "pass", "task_success": True, "usage": {}}
               for arm in ("base", "candidate")]
    report = build_report(tmp_path, {"results": results})
    assert report["coverage"] == 1
    assert report["metrics"]["base"]["recall"]["value"] == 1.0
    assert report["metrics"]["candidate"]["recall"]["value"] == 0.5
    assert report["measurement_scope"] == "campaign_with_arm_reconcile"


def test_duplicate_task_prediction_key_is_inconsistent(tmp_path: Path) -> None:
    digest = write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a"])
    other = tmp_path / ".atlas/tasks/archive/2026-10/T"
    other.mkdir(parents=True)
    for name in ("task.json", "impact.json", "dispatch-manifest.json", "impact-reconcile.json"):
        source = tmp_path / ".atlas/tasks/archive/2026-11/T" / name
        (other / name).write_bytes(source.read_bytes())
    results = [{"task_id": "T", "arm": "candidate", "prediction_digest": digest,
                "status": "pass", "task_success": True, "usage": {}}]
    report = build_report(tmp_path, {"results": results})
    assert report["coverage"] == 0
    assert report["metrics"]["candidate"]["measurement_validity"]["inconsistent"] == 1


def test_flat_archive_layout_is_not_silently_dropped(tmp_path: Path) -> None:
    write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a"])
    source = tmp_path / ".atlas/tasks/archive/2026-11/T"
    target = tmp_path / ".atlas/tasks/archive/T"
    source.rename(target)
    report = build_report(tmp_path)
    assert report["sample_size"] == 1 and report["coverage"] == 1


def test_off_arm_is_excluded_from_measurement_coverage(tmp_path: Path) -> None:
    digest = write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00")
    results = [{"task_id": "T", "arm": "off", "prediction_digest": digest,
                "status": "pass", "task_success": True, "usage": {}}]
    report = build_report(tmp_path, {"results": results})
    assert report["coverage"] is None


def test_offline_duplicate_task_prediction_key_is_inconsistent(tmp_path: Path) -> None:
    write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a"])
    other = tmp_path / ".atlas/tasks/archive/2026-10/T"
    other.mkdir(parents=True)
    for name in ("task.json", "impact.json", "dispatch-manifest.json", "impact-reconcile.json"):
        source = tmp_path / ".atlas/tasks/archive/2026-11/T" / name
        (other / name).write_bytes(source.read_bytes())
    report = build_report(tmp_path)
    assert report["sample_size"] == 1 and report["coverage"] == 0
    assert report["metrics"]["unassigned"]["measurement_validity"]["inconsistent"] == 2


def test_legacy_and_missing_manifest_are_skipped(tmp_path: Path) -> None:
    task_dir = tmp_path / ".atlas/tasks/archive/2026-11/OLD"
    task_dir.mkdir(parents=True)
    (task_dir / "impact-reconcile.json").write_text(json.dumps({"schema_version": 1}), encoding="utf-8")
    report = build_report(tmp_path)
    assert report["sample_size"] == 1
    assert report["skipped"][0]["reason"] == "legacy_or_incomplete_reconcile"
    assert report["coverage"] == 0


def test_campaign_joins_by_prediction_digest_and_separates_off(tmp_path: Path) -> None:
    digest = write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a"], actual=["a", "b"],
                        states={"a": "known", "b": "cold"}, advisory=["b"])
    candidate_digest = write_task(tmp_path, "T", "2026-10-01T00:00:00+00:00", predicted=["a", "b"],
                                  actual=["a", "b"], month="2026-10")
    results = []
    for arm in ("off", "base", "candidate"):
        results.append({"task_id": "T", "arm": arm,
                        "prediction_digest": candidate_digest if arm == "candidate" else digest,
                        "status": "fail", "usage": {"total_tokens": 10}, "wall_seconds": 2,
                        "measurements": {"task_success": False, "escaped_defects": 0,
                                         "human_review_minutes": 1}})
    report = build_report(tmp_path, {"results": results}, {"tasks": ["T"], "budget": {"approved": True},
                                                           "thresholds": {}})
    assert set(report["metrics"]) == {"off", "base", "candidate"}
    assert report["metrics"]["base"]["recall"]["value"] == 0.5
    assert report["metrics"]["candidate"]["recall"]["value"] == 1.0
    assert report["metrics"]["base"]["advisory_recall"]["value"] == 1.0
    assert report["metrics"]["base"]["advisory_hard_miss"]["value"] == 0
    assert report["metrics"]["off"]["recall"]["value"] is None
    assert report["comparisons"]["all"]["paired_tasks"] == 1
    assert report["measurement_scope"] == "campaign_with_arm_reconcile"
    assert "hard_miss" not in report["not_evaluated"]


def test_over_growth_without_recall_improvement_fails_preregistered_guard() -> None:
    def record(over: int, hits: int) -> dict:
        return {"task_id": "T", "counts": {"over": over, "predicted": 10,
                "hits": hits, "actual": 10, "hard_miss": 0, "escaped_defect": 0},
                "values": {"task_success": True}}
    result = _comparison([record(1, 5)], [record(3, 5)],
                         {"production_over_relative_increase_max": 0.2})
    assert result["pass"] is False
    assert next(c for c in result["checks"] if c["metric"] == "over_rate")["pass"] is False


def test_zero_baseline_over_growth_is_regression() -> None:
    def record(over: int) -> dict:
        return {"task_id": "T", "counts": {"over": over, "predicted": 10,
                "hits": 5, "actual": 10, "hard_miss": 0, "escaped_defect": 0},
                "values": {"task_success": True}}
    result = _comparison([record(0)], [record(5)],
                         {"production_over_relative_increase_max": 0.2})
    assert result["pass"] is False


def test_p90_guardrail_uses_real_upper_percentile() -> None:
    records = [{"values": {"injected_chars": value}, "counts": {}} for value in (1, 2, 3, 100)]
    from recall_report import _aggregate
    assert _aggregate(records, "injected_chars")["p90"] > 50
    arms = {"candidate": {"injected_chars": _aggregate(records, "injected_chars"),
                          "measurement_validity": {"covered": 4}}}
    checks = _guardrails(arms, {"injected_chars_p90_max": 10}, {})
    assert next(c for c in checks if c["metric"] == "injected_chars")["pass"] is False


def test_false_positive_guardrail_is_independent_of_waiver() -> None:
    arms = {"candidate": {"false_positive_rate": {"value": 0.06},
                          "measurement_validity": {"covered": 9, "skipped": 1}}}
    checks = _guardrails(arms, {"false_positive_rate_max": 0.05,
                                "measurement_coverage_min": 0.8}, {})
    assert next(c for c in checks if c["metric"] == "false_positive_rate")["pass"] is False
    assert next(c for c in checks if c["metric"] == "measurement_coverage")["pass"] is True


def test_bad_task_metadata_skips_only_that_sample(tmp_path: Path) -> None:
    task_dir = tmp_path / ".atlas/tasks/archive/2026-11/BAD"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text("{not json", encoding="utf-8")
    (task_dir / "impact.json").write_text("{}", encoding="utf-8")
    (task_dir / "dispatch-manifest.json").write_text("{}", encoding="utf-8")
    (task_dir / "impact-reconcile.json").write_text('{"schema_version": 1}', encoding="utf-8")
    report = build_report(tmp_path)
    assert report["sample_size"] == 1 and report["coverage"] == 0
    assert report["skipped"][0]["reason"] == "legacy_or_incomplete_reconcile"


def test_skip_report_remains_in_coverage_denominator(tmp_path: Path) -> None:
    task_dir = tmp_path / ".atlas/tasks/archive/2026-11/SKIP"
    task_dir.mkdir(parents=True)
    (task_dir / "task.json").write_text(json.dumps({"id": "SKIP", "affected_domains": ["web"]}), encoding="utf-8")
    (task_dir / "impact-reconcile.skip.json").write_text(json.dumps({
        "schema_version": 2, "status": "skip", "skip_reason": "prediction_missing"}), encoding="utf-8")
    report = build_report(tmp_path)
    assert report["sample_size"] == 1 and report["coverage"] == 0
    assert report["metrics"]["unassigned"]["skip_bypass_rate"]["value"] == 1


def test_campaign_business_metrics_require_archived_reconcile(tmp_path: Path) -> None:
    results = [{"task_id": "T", "arm": "candidate", "prediction_digest": "a" * 64,
                "status": "pass", "task_success": True, "usage": {},
                "measurements": {"recall": 0.75, "production_hard_miss": 2,
                                 "injected_chars": 120}}]
    report = build_report(tmp_path, {"results": results})
    metrics = report["metrics"]["candidate"]
    assert metrics["recall"]["value"] is None
    assert metrics["hard_miss"]["value"] is None
    assert metrics["injected_chars"]["value"] is None
    assert metrics["measurement_validity"]["skipped"] == 1


def test_invalid_prediction_digest_is_inconsistent_not_measured(tmp_path: Path) -> None:
    task_dir = tmp_path / ".atlas/tasks/archive/2026-11/T"
    task_dir.mkdir(parents=True)
    (task_dir / "impact.json").write_text(json.dumps({"touched_files": ["a"], "layers": []}), encoding="utf-8")
    (task_dir / "dispatch-manifest.json").write_text("{}", encoding="utf-8")
    (task_dir / "impact-reconcile.json").write_text(json.dumps({
        "schema_version": 2, "task_id": "T", "closed_at": "2026-11-01", "prediction_id": "p",
        "predicted_digest": "wrong", "actual_files": [], "file_states": {}, "warns": []}), encoding="utf-8")
    report = build_report(tmp_path)
    assert report["sample_size"] == 1
    assert report["skipped"][0]["reason"] == "predicted_digest_mismatch"
    assert report["coverage"] == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))


def test_v2_without_classification_is_skipped_not_zero(tmp_path: Path) -> None:
    """F2 防污染：缺 miss_known/file_states 的 v2 报告不得按 hard_miss=0 计入观察窗。"""
    write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a.py"], actual=["a.py"])
    rec_path = tmp_path / ".atlas/tasks/archive/2026-11/T/impact-reconcile.json"
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    del rec["miss_known"]
    rec_path.write_text(json.dumps(rec), encoding="utf-8")
    report = build_report(tmp_path, holdout="none")
    validity = report["metrics"]["unassigned"]["measurement_validity"]
    assert validity["skipped"] == 1 and validity["covered"] == 0
    assert report["metrics"]["unassigned"]["hard_miss"]["value"] is None


def test_leak_unavailable_is_na_and_string_domains_handled(tmp_path: Path) -> None:
    """复评 F4：leak 不可判定 ⇒ domain_leak 记 N/A（不记 0）；affected_domains 字符串不按字符拆。"""
    write_task(tmp_path, "T", "2026-11-01T00:00:00+00:00", predicted=["a.py"], actual=["a.py"])
    task_dir = tmp_path / ".atlas/tasks/archive/2026-11/T"
    task_path = task_dir / "task.json"
    task_path.write_text(json.dumps({"id": "T", "affected_domains": "web"}), encoding="utf-8")
    rec_path = task_dir / "impact-reconcile.json"
    rec = json.loads(rec_path.read_text(encoding="utf-8"))
    rec["cross_domain_leak"] = []
    rec["warns"] = ["cross_domain_leak_unavailable:structure_meta"]
    rec_path.write_text(json.dumps(rec), encoding="utf-8")
    report = build_report(tmp_path, holdout="none")
    assert report["metrics"]["unassigned"]["domain_leak"]["value"] is None
    record = recall_report._business_record(tmp_path, rec_path)
    assert record["domains"] == ["web"] and record["domain"] == "web"
    assert "domain_leak" not in record["counts"]
    rec["warns"] = []
    rec_path.write_text(json.dumps(rec), encoding="utf-8")
    record_ok = recall_report._business_record(tmp_path, rec_path)
    assert record_ok["counts"]["domain_leak"] == 0
