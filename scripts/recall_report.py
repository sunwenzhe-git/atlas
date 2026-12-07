#!/usr/bin/env python3
"""Read-only recall measurement over archived task reports and campaign ledgers."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

COUNT_METRICS = {"hard_miss", "advisory_hard_miss", "domain_leak", "escaped_defect"}
RATE_METRICS = {
    "recall": ("hits", "actual"), "advisory_recall": ("exposure_hits", "actual"),
    "cold_share": ("cold", "actual"), "stale_row_rate": ("stale", "stale_ledger_rows"),
    "invalid_row_rate": ("invalid", "ledger_rows"), "over_rate": ("over", "predicted"),
    "advisory_over_rate": ("advisory_over", "exposure"),
    "false_positive_rate": ("false_positives", "alerts"),
    "waiver_rate": ("waived", "eligible"), "skip_bypass_rate": ("skipped", "eligible"),
}
VALUE_METRICS = {"injected_chars", "human_review_minutes", "token", "time", "task_success"}


def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"不是 JSON 对象：{path}")
    return data


def _predicted(impact: dict) -> set[str]:
    out = set(impact.get("touched_files") or []) | set((impact.get("inputs") or {}).get("paths") or [])
    for layer in impact.get("layers") or []:
        out.update(layer.get("files") or [])
    return out


def _ratio(num: float, den: float) -> float | None:
    return num / den if den else None


def _metric_record(rec: dict, name: str):
    if name in COUNT_METRICS:
        if name not in rec["counts"]:
            return None, 0
        return rec["counts"][name], 1
    if name in RATE_METRICS:
        num, den = RATE_METRICS[name]
        return rec["counts"].get(num, 0), rec["counts"].get(den, 0)
    value = rec["values"].get(name)
    return value, 1 if value is not None else 0


def _task_domains(task: dict) -> list[str]:
    raw = task.get("affected_domains") or []
    if isinstance(raw, str):
        raw = [raw]
    return [str(d) for d in raw if str(d).strip()]


def _skip_record(root: Path, path: Path, reason: str) -> dict:
    task_path = path.parent / "task.json"
    try:
        task = _load(task_path) if task_path.is_file() else {}
    except (OSError, ValueError, json.JSONDecodeError):
        task = {}
    parts = path.parts
    month = "1970-01"
    if "archive" in parts:
        candidate = parts[parts.index("archive") + 1]
        if re.fullmatch(r"\d{4}-\d{2}", candidate):
            month = candidate
    return {
        "task_id": task.get("id") or path.parent.name,
        "domain": (_task_domains(task) or [None])[0],
        "domains": _task_domains(task),
        "closed_at": task.get("closed_at") or task.get("completed_at") or f"{month}-01T00:00:00+00:00",
        "prediction_digest": None, "validity": "skipped",
        "counts": {"eligible": 1, "skipped": 1}, "values": {}, "skip_reason": reason,
    }


def _business_record(root: Path, path: Path) -> dict:
    rec = _load(path)
    if rec.get("schema_version") != 2 or not all(
            rec.get(key) for key in ("task_id", "closed_at", "prediction_id", "predicted_digest")):
        raise ValueError("legacy_or_incomplete_reconcile")
    impact_path = path.parent / "impact.json"
    manifest_path = path.parent / "dispatch-manifest.json"
    if not impact_path.is_file() or not manifest_path.is_file():
        raise ValueError("impact_or_manifest_missing")
    impact = _load(impact_path)
    manifest = _load(manifest_path)
    predicted = _predicted(impact)
    digest = hashlib.sha256(json.dumps(sorted(predicted), ensure_ascii=False).encode()).hexdigest()
    if rec.get("predicted_digest") != digest:
        raise ValueError("predicted_digest_mismatch")
    # 分类面必填（P1 期无 miss_*/file_states 的 v2 报告不得按 hard_miss=0 计入观察窗）
    if not isinstance(rec.get("file_states"), dict) or not isinstance(rec.get("miss_known"), list):
        raise ValueError("classification_missing")
    actual = set(rec.get("actual_files") or [])
    exposure = set(manifest.get("scope_paths") or [])
    exposure |= set(manifest.get("aoci_candidates_2hop") or [])
    exposure |= set(manifest.get("cold_files") or [])
    states = rec.get("file_states") or {}
    known = {p for p, state in states.items() if state == "known"}
    cold = {p for p, state in states.items() if state == "cold"}
    stale = {p for p, state in states.items() if state == "stale"}
    invalid = {p for p, state in states.items() if state == "invalid"}
    task_path = path.parent / "task.json"
    try:
        task = _load(task_path) if task_path.is_file() else {}
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("task_metadata_invalid") from exc
    waiver = rec.get("waiver")
    waived = bool(isinstance(waiver, dict) and waiver.get("reason") and waiver.get("reviewer"))
    skipped = bool(rec.get("skip_reason"))
    validity = "weak_base" if rec.get("weak_base") else "skipped" if skipped else "covered"
    if any(any(token in w for token in ("prediction_id", "预测快照 head", "diff-base 不一致",
                                         "预测快照 base 不一致"))
           for w in rec.get("warns") or []):
        validity = "inconsistent"
    injected = manifest.get("injected") or {}
    row_stats = rec.get("fras_row_stats") or {}
    result = {
        "task_id": rec.get("task_id") or path.parent.name,
        "domain": (_task_domains(task) or [None])[0],
        "domains": _task_domains(task),
        "closed_at": rec.get("closed_at") or "",
        "prediction_digest": digest,
        "arm": rec.get("arm"),
        "validity": validity,
        "counts": {
            "actual": len(actual), "predicted": len(predicted), "exposure": len(exposure),
            "hits": len(predicted & actual), "exposure_hits": len(exposure & actual),
            "over": len(predicted - actual), "advisory_over": len(exposure - actual),
            "cold": len(cold & actual),
            "stale": int(row_stats.get("stale_rows", len(stale))),
            "stale_ledger_rows": int(row_stats.get("related_valid_rows", len(stale) + len(known))),
            "invalid": int(row_stats.get("invalid_rows", len(invalid))),
            "ledger_rows": int(row_stats.get("valid_rows", len(stale) + len(invalid) + len(known))) +
                           int(row_stats.get("invalid_rows", len(invalid))),
            "hard_miss": len(set(rec.get("miss_known") or [])),
            "advisory_hard_miss": len((actual & known) - exposure),
            "eligible": 1, "waived": int(waived), "skipped": int(skipped),
        },
        "values": {"injected_chars": sum(int(v or 0) for v in injected.values())},
    }
    leak_unavailable = any(str(w).startswith("cross_domain_leak_unavailable")
                           for w in rec.get("warns") or [])
    if not leak_unavailable:
        result["counts"]["domain_leak"] = len(rec.get("cross_domain_leak") or [])
    return result


def _campaign_records(ledger: dict | None) -> list[dict]:
    if not ledger:
        return []
    out = []
    for item in ledger.get("results") or ledger.get("cases") or []:
        if not isinstance(item, dict):
            continue
        measurements = item.get("measurements") or {}
        usage = item.get("usage") or {}
        value = lambda key: measurements.get(key, item.get(key))
        counts = {
            "eligible": 1,
            "skipped": max(int(item.get("status") not in ("pass", "fail")),
                           int(measurements.get("skipped") or 0)),
            "escaped_defect": int(value("escaped_defects") or value("escaped_defect") or 0),
            "false_positives": int(measurements.get("false_positives") or 0),
            "alerts": int(measurements.get("alerts") or 0),
            "waived": int(bool(measurements.get("waiver"))),
        }
        out.append({
            "task_id": item.get("task_id"), "arm": item.get("arm"),
            "prediction_digest": item.get("prediction_digest"),
            "closed_at": item.get("closed_at") or "", "domain": item.get("domain"),
            "domains": [item["domain"]] if item.get("domain") else [],
            "attempt": item.get("attempt", 1),
            "reliability": bool(item.get("reliability")),
            "validity": "covered" if item.get("status") in ("pass", "fail") else "skipped",
            "counts": counts,
            "values": {
                "task_success": value("task_success"), "human_review_minutes": value("human_review_minutes"),
                "token": usage.get("total_tokens", usage.get("tokens")),
                "time": item.get("wall_seconds", measurements.get("wall_seconds")),
            },
        })
    return out


def _aggregate(records: list[dict], name: str) -> dict:
    pairs = [_metric_record(rec, name) for rec in records]
    pairs = [(num, den) for num, den in pairs
             if num is not None and (name not in RATE_METRICS or den > 0)]
    num = sum(float(pair[0]) for pair in pairs)
    den = sum(float(pair[1]) for pair in pairs)
    per_task = [float(n) / d if d else None for n, d in pairs]
    observed = sorted(v for v in per_task if v is not None)
    return {
        "value": _ratio(num, den) if name in RATE_METRICS else
        ((num if pairs else None) if name in COUNT_METRICS else (num / len(pairs) if pairs else None)),
        "numerator": num, "denominator": den, "n": len(pairs),
        "median": _percentile(observed, 0.5), "p10": _percentile(observed, 0.1),
        "p90": _percentile(observed, 0.9),
    }


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def _split(records: list[dict], holdout: str, fraction: float = 0.7) -> tuple[list[dict], list[dict]]:
    groups: dict[str, list[dict]] = {}
    for record in records:
        groups.setdefault(record.get("task_id") or "", []).append(record)
    ordered = sorted(groups.items(), key=lambda item: (
        min(((r.get("closed_at") or "~") for r in item[1])), item[0]))
    if holdout == "none" or len(ordered) < 2:
        return [r for _, rows in ordered for r in rows], []
    cut = max(1, int(len(ordered) * fraction))
    return ([r for _, rows in ordered[:cut] for r in rows],
            [r for _, rows in ordered[cut:] for r in rows])


def _comparison(base: list[dict], candidate: list[dict], thresholds: dict,
                business: bool = True) -> dict:
    b = {(r["task_id"], r.get("attempt", 1)): r for r in base}
    c = {(r["task_id"], r.get("attempt", 1)): r for r in candidate}
    common = sorted(b.keys() & c.keys())
    if not common:
        return {"paired_tasks": 0,
                "checks": [{"metric": name, "evaluated": False, "pass": None}
                           for name in ("task_success", "hard_miss", "escaped_defect",
                                        "over_rate", "advisory_over_rate")],
                "pass": None}
    checks = []
    success_pairs = [(_metric_record(b[t], "task_success")[0],
                      _metric_record(c[t], "task_success")[0]) for t in common]
    allowed = thresholds.get("task_success_min_decrease", 0)
    if allowed is None:
        checks.append({"metric": "task_success", "evaluated": False, "pass": None})
    elif any(bv is None or cv is None for bv, cv in success_pairs):
        checks.append({"metric": "task_success", "delta": None, "pass": None})
    else:
        delta = sum(float(cv) - float(bv) for bv, cv in success_pairs)
        worst = min((float(cv) - float(bv) for bv, cv in success_pairs), default=0)
        checks.append({"metric": "task_success", "delta": delta, "worst_pair_delta": worst,
                       "pass": worst >= -allowed})
    escaped_limit = thresholds.get("escaped_defect_max_increase", 0)
    for name in ("hard_miss", "escaped_defect"):
        if name == "hard_miss" and (not business or not thresholds.get(
                "production_hard_miss_non_increasing", True)):
            checks.append({"metric": name, "evaluated": False, "pass": None})
            continue
        pairs = [(_metric_record(b[t], name)[0], _metric_record(c[t], name)[0]) for t in common]
        delta = (sum(cv - bv for bv, cv in pairs)
                 if all(bv is not None and cv is not None for bv, cv in pairs) else None)
        limit = escaped_limit if name == "escaped_defect" else 0
        evaluated = (business or name == "escaped_defect") and limit is not None
        checks.append({"metric": name, "delta": delta, "evaluated": evaluated,
                       "pass": None if not evaluated or delta is None else delta <= limit})
    if not business:
        for name in ("over_rate", "advisory_over_rate"):
            checks.append({"metric": name, "evaluated": False, "pass": None})
        return {"paired_tasks": len(common), "checks": checks,
                "pass": (all(check["pass"] is not False for check in checks)
                         if any(check.get("evaluated", True) for check in checks) else None)}
    for name in ("over_rate", "advisory_over_rate"):
        bv = _aggregate([b[t] for t in common], name)["value"]
        cv = _aggregate([c[t] for t in common], name)["value"]
        delta = None if bv is None or cv is None else cv - bv
        limit_key = ("production_over_relative_increase_max" if name == "over_rate"
                     else "advisory_over_relative_increase_max")
        limit = thresholds.get(limit_key)
        if limit is None:
            checks.append({"metric": name, "base": bv, "candidate": cv, "delta": delta, "pass": None})
            continue
        recall_name = "recall" if name == "over_rate" else "advisory_recall"
        br = _aggregate([b[t] for t in common], recall_name)["value"]
        cr = _aggregate([c[t] for t in common], recall_name)["value"]
        relative = None if delta is None or bv in (None, 0) else delta / bv
        requires_recall = thresholds.get("over_growth_requires_recall_improvement", True)
        if bv == 0 and delta is not None and delta > 0:
            passed = False
        elif delta is not None and delta > 0 and requires_recall and (br is None or cr is None):
            passed = None
        else:
            passed = None if relative is None else relative <= limit and (
                delta <= 0 or not requires_recall or (br is not None and cr is not None and cr > br))
        checks.append({"metric": name, "base": bv, "candidate": cv, "delta": delta,
                       "relative_increase": relative, "recall_base": br, "recall_candidate": cr,
                       "pass": passed})
    return {"paired_tasks": len(common), "checks": checks,
            "pass": (all(check["pass"] is not False for check in checks)
                     if any(check.get("evaluated", True) for check in checks) else None)}


def _guardrails(per_arm: dict, thresholds: dict, comparisons: dict,
                campaign: bool = False, coverage: float | None = None) -> list[dict]:
    checks = []
    base = per_arm.get("base") or per_arm.get("unassigned", {})
    candidate = per_arm.get("candidate") or per_arm.get("unassigned", {})
    for name, key, op in (
        ("false_positive_rate", "false_positive_rate_max", "max"),
        ("skip_bypass_rate", "skip_bypass_rate_max", "max"),
        ("waiver_rate", "waiver_rate_budget", "max"),
        ("injected_chars", "injected_chars_p90_max", "max"),
        ("measurement_coverage", "measurement_coverage_min", "min"),
    ):
        if key not in thresholds:
            continue
        if name == "measurement_coverage":
            total = sum(candidate.get("measurement_validity", {}).values())
            value = coverage if coverage is not None else _ratio(
                candidate.get("measurement_validity", {}).get("covered", 0), total)
        else:
            value = candidate.get(name, {}).get("p90" if name == "injected_chars" else "value")
        limit = thresholds[key]
        evaluated = not (campaign and name == "injected_chars") and limit is not None
        if not evaluated:
            checks.append({"metric": name, "value": value, "limit": limit,
                           "evaluated": False, "pass": None})
            continue
        no_alerts = name == "false_positive_rate" and value is None
        checks.append({"metric": name, "value": value, "limit": limit,
                       "evaluated": True, "note": "no_alerts" if no_alerts else None,
                       "pass": True if no_alerts else
                       None if value is None else value <= limit if op == "max" else value >= limit})
    for name, key in (("token", "token_p90_relative_increase_max"),
                      ("time", "wall_time_p90_relative_increase_max")):
        if key not in thresholds:
            continue
        # wall 时间是实测噪声源：每臂样本不足 2 时 p90 即单次实测，机器负载波动
        # 就会越界（串行全量下曾偶发 guardrail:time 假红）。显式未求值，不把噪声
        # 当回归；token 是确定性计量，不受此限。
        if name == "time" and min(base.get(name, {}).get("n") or 0,
                                  candidate.get(name, {}).get("n") or 0) < 2:
            checks.append({"metric": name, "relative_increase": None,
                           "limit": thresholds[key], "evaluated": False, "pass": None})
            continue
        bv, cv = base.get(name, {}).get("p90"), candidate.get(name, {}).get("p90")
        delta = None if bv in (None, 0) or cv is None else (cv - bv) / bv
        checks.append({"metric": name, "relative_increase": delta, "limit": thresholds[key],
                       "pass": None if delta is None else delta <= thresholds[key]})
    for stat, key in (("median", "human_review_median_increase_minutes_max"),
                      ("p90", "human_review_p90_increase_minutes_max")):
        if key not in thresholds:
            continue
        bv = base.get("human_review_minutes", {}).get(stat)
        cv = candidate.get("human_review_minutes", {}).get(stat)
        delta = None if bv is None or cv is None else cv - bv
        checks.append({"metric": f"human_review_{stat}", "delta": delta, "limit": thresholds[key],
                       "pass": None if delta is None else delta <= thresholds[key]})
    if "weak_base_rate_max" in thresholds:
        validity = candidate.get("measurement_validity", {})
        total = sum(validity.values())
        rate = _ratio(validity.get("weak_base", 0), total)
        limit = thresholds["weak_base_rate_max"]
        checks.append({"metric": "weak_base_rate", "value": rate,
                       "limit": limit, "evaluated": not campaign and limit is not None,
                       "pass": None if campaign or limit is None or rate is None else rate <= limit})
    domain = comparisons.get("domain_holdout")
    if domain:
        allowed = thresholds.get("domain_holdout_regression_allowed", False)
        checks.append({"metric": "domain_holdout_regression",
                       "pass": True if allowed else domain["pass"]})
    return checks


def build_report(root: Path, ledger: dict | None = None, manifest: dict | None = None,
                 holdout: str = "last30", domain_holdout: str | None = None) -> dict:
    root = Path(root)
    archive = root / ".atlas/tasks/archive"
    business = []
    skipped = []
    if archive.is_dir():
        task_dirs = {path for path in archive.glob("*/*") if path.is_dir()}
        task_dirs |= {path for path in archive.glob("*") if path.is_dir()
                      and not re.fullmatch(r"\d{4}-\d{2}", path.name)}
        for task_dir in sorted(task_dirs):
            main = task_dir / "impact-reconcile.json"
            skip = task_dir / "impact-reconcile.skip.json"
            path = main if main.is_file() else skip
            if not path.is_file() and not (task_dir / "impact.json").is_file():
                continue
            try:
                if path == skip or not path.is_file():
                    reason = (_load(skip).get("skip_reason", "reconcile_missing")
                              if skip.is_file() else "reconcile_missing")
                    business.append(_skip_record(root, skip, reason))
                else:
                    business.append(_business_record(root, path))
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                skipped.append({"path": path.relative_to(root).as_posix(), "reason": str(exc)})
                business.append(_skip_record(root, path, str(exc)))
    campaign = _campaign_records(ledger)
    campaign_mode = ledger is not None
    by_key: dict[tuple[str, str, str | None], dict] = {}
    duplicate_keys: set[tuple[str, str, str | None]] = set()
    for record in business:
        key = (record.get("task_id"), record.get("prediction_digest"), record.get("arm"))
        if key in by_key:
            duplicate_keys.add(key)
        by_key[key] = record
    by_task = {r["task_id"]: r for r in business}
    digest_arms: dict[tuple[str, str], set[str]] = {}
    for run in campaign:
        if run.get("arm") in ("base", "candidate") and run.get("prediction_digest"):
            digest_arms.setdefault((run.get("task_id"), run["prediction_digest"]), set()).add(run["arm"])
    records = []
    for run in campaign:
        merged = dict(run)
        digest_key = (run.get("task_id"), run.get("prediction_digest"))
        exact_key = (run.get("task_id"), run.get("prediction_digest"), run.get("arm"))
        legacy_key = (run.get("task_id"), run.get("prediction_digest"), None)
        linked = by_key.get(exact_key)
        legacy_linked = False
        if linked is None and len(digest_arms.get(digest_key, set())) == 1:
            linked = by_key.get(legacy_key)
            legacy_linked = linked is not None
        if exact_key in duplicate_keys or (legacy_linked and legacy_key in duplicate_keys):
            merged["validity"] = "inconsistent"
            merged["counts"] = {**merged["counts"], "eligible": 1, "skipped": 1}
        elif linked and run.get("arm") in ("base", "candidate"):
            merged["closed_at"] = linked["closed_at"] or run["closed_at"]
            merged["domain"] = linked["domain"] or run["domain"]
            merged["domains"] = linked.get("domains") or merged.get("domains") or []
            merged["counts"] = {**run["counts"], **linked["counts"]}
            merged["counts"]["skipped"] = max(run["counts"].get("skipped", 0),
                                              linked["counts"].get("skipped", 0))
            merged["counts"]["waived"] = max(run["counts"].get("waived", 0),
                                             linked["counts"].get("waived", 0))
            merged["values"] = {**run["values"], **linked["values"]}
            merged["validity"] = linked["validity"]
        elif run.get("arm") in ("base", "candidate"):
            merged["validity"] = "inconsistent" if len(digest_arms.get(digest_key, set())) > 1 else "skipped"
            merged["counts"] = {**merged["counts"], "eligible": 1, "skipped": 1}
        records.append(merged)
    if ledger is None:
        records = []
        for record in business:
            key = (record.get("task_id"), record.get("prediction_digest"), record.get("arm"))
            if key in duplicate_keys:
                record = {**record, "validity": "inconsistent",
                          "counts": {**record["counts"], "eligible": 1, "skipped": 1}}
            records.append({**record, "arm": "unassigned", "attempt": 1})
    domain_holdout = domain_holdout or (manifest or {}).get("split", {}).get("domain_holdout")
    held_ids = {r.get("task_id") for r in records
                if domain_holdout and domain_holdout in (r.get("domains") or [])}
    analysis = [r for r in records if r.get("task_id") not in held_ids]
    held_domain = [r for r in records if r.get("task_id") in held_ids]
    fraction = (manifest or {}).get("split", {}).get("development_fraction", 0.7)
    development, validation = _split(analysis, holdout, fraction)
    measured = [r for r in analysis if r.get("validity") == "covered"]
    business_available = (not campaign_mode or all(
        any(r.get("arm") == arm and "hits" in r.get("counts", {}) for r in measured)
        for arm in ("base", "candidate")))
    campaign_common_only = campaign_mode and not business_available
    arms = sorted({r.get("arm") for r in analysis if r.get("arm")})
    metrics = sorted(set(COUNT_METRICS) | set(RATE_METRICS) | set(VALUE_METRICS) |
                     {"measurement_validity"})
    per_arm = {}
    for arm in arms:
        arm_records = [r for r in measured if r.get("arm") == arm]
        result = {name: _aggregate(arm_records, name) for name in metrics}
        for name in ("skip_bypass_rate", "waiver_rate"):
            result[name] = _aggregate([r for r in analysis if r.get("arm") == arm], name)
        validity = {key: sum(r.get("validity") == key for r in analysis if r.get("arm") == arm)
                    for key in ("covered", "skipped", "weak_base", "inconsistent")}
        result["measurement_validity"] = validity
        per_arm[arm] = result
    thresholds = (manifest or {}).get("thresholds") or {}
    comparisons = {}
    if "base" in arms and "candidate" in arms:
        primary = [r for r in measured if r.get("attempt", 1) == 1]
        comparisons["all"] = _comparison([r for r in primary if r["arm"] == "base"],
                                         [r for r in primary if r["arm"] == "candidate"],
                                         thresholds, business=business_available)
        comparisons["holdout"] = _comparison(
            [r for r in validation if r["arm"] == "base" and r.get("validity") == "covered"],
            [r for r in validation if r["arm"] == "candidate" and r.get("validity") == "covered"],
            thresholds, business=business_available)
        reliability = [r for r in measured if r.get("reliability")]
        if reliability:
            comparisons["reliability"] = _comparison(
                [r for r in reliability if r["arm"] == "base"],
                [r for r in reliability if r["arm"] == "candidate"],
                thresholds, business=business_available)
        if held_domain:
            comparisons["domain_holdout"] = _comparison(
                [r for r in held_domain if r["arm"] == "base" and r.get("attempt", 1) == 1
                 and r.get("validity") == "covered"],
                [r for r in held_domain if r["arm"] == "candidate" and r.get("attempt", 1) == 1
                 and r.get("validity") == "covered"],
                thresholds, business=business_available)
    n = len({r.get("task_id") for r in records})
    coverage_records = ([r for r in records if r.get("arm") in ("base", "candidate")]
                        if campaign_mode else records)
    coverage = _ratio(sum(r.get("validity") == "covered" for r in coverage_records),
                      len(coverage_records))
    pending = (not manifest or not manifest.get("tasks") or not thresholds or
               thresholds.get("waiver_rate_budget") is None or
               str(domain_holdout or "").startswith("REQUIRED_"))
    conclusion = "not_preregistered" if pending else "direction_only" if n <= 30 else "ready_for_preregistered_analysis"
    if n < 20:
        conclusion = "insufficient_samples"
    if any(check.get("pass") is False for comparison in comparisons.values()
           for check in comparison.get("checks", [])):
        conclusion = "candidate_regression"
    guardrails = _guardrails(per_arm, thresholds, comparisons,
                             campaign=campaign_common_only, coverage=coverage)
    if any(check.get("pass") is False for check in guardrails):
        conclusion = "candidate_regression"
    not_evaluated = sorted({check["metric"] for check in guardrails if check.get("evaluated") is False} |
                           {check["metric"] for comparison in comparisons.values()
                            if comparison.get("paired_tasks", 0) > 0
                            for check in comparison.get("checks", []) if check.get("evaluated") is False} |
                           ({"recall", "advisory_recall", "hard_miss", "advisory_hard_miss",
                             "cold_share", "stale_row_rate", "invalid_row_rate", "over_rate",
                             "advisory_over_rate", "domain_leak", "injected_chars", "weak_base_rate"}
                            if campaign_common_only else set()))
    return {
        "schema_version": 1, "sample_size": n, "conclusion": conclusion,
        "run_id": (ledger or {}).get("run_id"),
        "manifest_sha": (ledger or {}).get("manifest_sha"),
        "experiment_id": (manifest or {}).get("experiment_id"),
        "model_config_sha": (ledger or {}).get("model_config_sha"),
        "host_toolset_sha": (ledger or {}).get("host_toolset_sha"),
        "registry_sha256": (ledger or {}).get("registry_sha256"),
        "blinding_mapping_sha256": (ledger or {}).get("blinding_mapping_sha256"),
        "preregistered": not pending,
        "measurement_scope": ("campaign_common_only" if campaign_common_only else
                              "campaign_with_arm_reconcile" if campaign_mode else "archived_reconcile"),
        "not_evaluated": not_evaluated,
        "split": {"development": len({r.get("task_id") for r in development}),
                  "validation": len({r.get("task_id") for r in validation}),
                  "holdout": holdout, "domain_holdout": domain_holdout,
                  "held_domain_tasks": len(held_ids)},
        "coverage": coverage, "metrics": per_arm, "comparisons": comparisons,
        "guardrails": guardrails,
        "domain_holdout": {arm: {name: _aggregate([r for r in held_domain if r["arm"] == arm], name)
                                 for name in sorted(metrics)}
                           for arm in sorted({r["arm"] for r in held_domain})} if held_domain else None,
        "skipped": skipped,
        "limits": ["N=20–30 is direction-only", "zero denominator is N/A",
                   "injection is exposure, not evidence of reading"],
    }


def render_markdown(report: dict) -> str:
    lines = ["# Recall report", "", f"- conclusion: `{report['conclusion']}`",
             f"- sample_size: `{report['sample_size']}`", f"- coverage: `{report['coverage']}`",
             f"- split: `{report['split']}`", ""]
    for arm, metrics in report["metrics"].items():
        lines += [f"## {arm}", "", "| metric | value | n | median | p10 | p90 |", "|---|---:|---:|---:|---:|---:|"]
        for name, item in metrics.items():
            if name == "measurement_validity":
                lines.append(f"| {name} | {json.dumps(item, sort_keys=True)} | — | — | — | — |")
            else:
                cells = ["N/A" if item[key] is None else item[key]
                         for key in ("value", "median", "p10", "p90")]
                lines.append(f"| {name} | {cells[0]} | {item['n']} | {cells[1]} | {cells[2]} | {cells[3]} |")
        lines.append("")
    lines += ["## Comparisons", "", "```json", json.dumps(report["comparisons"], ensure_ascii=False,
              sort_keys=True, indent=2), "```", "", "## Guardrails", "", "```json",
              json.dumps(report["guardrails"], ensure_ascii=False, sort_keys=True, indent=2), "```", ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--ledger")
    ap.add_argument("--manifest")
    ap.add_argument("--holdout", choices=("last30", "none"), default="last30")
    ap.add_argument("--domain-holdout")
    ap.add_argument("--format", choices=("json", "markdown", "both"), default="json")
    ap.add_argument("--json", action="store_true", help="等价于 --format json")
    ap.add_argument("--out")
    args = ap.parse_args()
    if args.json:
        args.format = "json"
    try:
        root = Path(args.root).resolve()
        if args.out:
            out = Path(args.out).resolve()
            tasks = root / ".atlas/tasks"
            if out == tasks or tasks in out.parents:
                print("recall-report: --out 不得写入任务目录", file=sys.stderr)
                return 2
        ledger = _load(Path(args.ledger)) if args.ledger else None
        manifest = _load(Path(args.manifest)) if args.manifest else None
        report = build_report(root, ledger, manifest, args.holdout, args.domain_holdout)
        if args.out:
            out = Path(args.out)
            out.mkdir(parents=True, exist_ok=True)
            (out / "recall-report.json").write_text(
                json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            (out / "recall-report.md").write_text(render_markdown(report), encoding="utf-8")
        if args.format in ("json", "both"):
            print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
        if args.format in ("markdown", "both"):
            print(render_markdown(report))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"recall-report: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
