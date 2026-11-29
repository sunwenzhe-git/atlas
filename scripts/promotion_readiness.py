#!/usr/bin/env python3
"""Read-only promotion readiness evaluator for duty-review registries."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

SCHEMA_VERSION = 1
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
LANES = {"fast", "slow"}
OPERATORS = {"eq", "ne", "gt", "gte", "lt", "lte", "in", "not_in", "contains"}
STATUS_PRIORITY = {"blocked": 4, "evidence_stale": 3, "not_ready": 2, "ready": 1}


class RegistryError(ValueError):
    pass


def _no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise RegistryError(f"JSON 重复键：{key}")
        out[key] = value
    return out


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicates)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RegistryError(f"无法读取 JSON {path}：{exc}") from exc


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _safe_path(root: Path, rel: object) -> Path:
    if not isinstance(rel, str) or not rel or rel.startswith(("/", "\\")) or "\\" in rel:
        raise RegistryError(f"证据路径非法：{rel!r}")
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise RegistryError(f"证据路径非法/逃逸：{rel!r}")
    path = root / rel
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise RegistryError(f"证据路径越界：{rel!r}") from exc
    if path.is_symlink() or not path.is_file():
        raise RegistryError(f"证据不是普通文件：{rel!r}")
    return path


def _fact(data: dict, prefix: str, path: str):
    if path in data:
        value = data[path]
    else:
        value = data
        for part in path.split("."):
            if isinstance(value, dict) and part in value:
                value = value[part]
            elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
                value = value[int(part)]
            else:
                raise RegistryError(f"事实不存在：{prefix}.{path}")
    if value is None:
        raise RegistryError(f"事实为 null：{prefix}.{path}")
    return value


def _adapt(adapter: str, data: dict) -> dict:
    if adapter == "json_file":
        return data
    if adapter == "recall_report":
        comparisons = data.get("comparisons")
        guardrails = data.get("guardrails")
        if not isinstance(comparisons, dict) or not isinstance(guardrails, list):
            raise RegistryError("recall_report comparisons/guardrails 形状非法")
        normalized_guardrails = {}
        for item in guardrails:
            if not isinstance(item, dict) or not isinstance(item.get("metric"), str):
                raise RegistryError("recall_report guardrail 形状非法")
            if item["metric"] in normalized_guardrails:
                raise RegistryError(f"recall_report guardrail 重复：{item['metric']}")
            normalized_guardrails[item["metric"]] = {"pass": item.get("pass"), "value": item.get("value")}
        return {
            "sample_size": data.get("sample_size"),
            "coverage": data.get("coverage"),
            "preregistered": data.get("preregistered"),
            "measurement_scope": data.get("measurement_scope"),
            "not_evaluated": data.get("not_evaluated"),
            "conclusion": data.get("conclusion"),
            "run_id": data.get("run_id"),
            "manifest_sha": data.get("manifest_sha"),
            "experiment_id": data.get("experiment_id"),
            "comparisons": {name: {"pass": item.get("pass"), "paired_tasks": item.get("paired_tasks")}
                            for name, item in comparisons.items() if isinstance(item, dict)},
            "guardrails": normalized_guardrails,
        }
    if adapter == "campaign_ledger":
        results = data.get("results")
        if not isinstance(results, list):
            raise RegistryError("campaign_ledger.results 必须为数组")
        return {
            "run_id": data.get("run_id"), "manifest_sha": data.get("manifest_sha"),
            "experiment_id": data.get("experiment_id"), "exit_code": data.get("exit_code"),
            "gate_failures": data.get("gate_failures"), "result_count": len(results),
            "model_config_sha": data.get("model_config_sha"),
            "host_toolset_sha": data.get("host_toolset_sha"),
            "registry_sha256": data.get("registry_sha256"),
            "blinding_mapping_sha256": data.get("blinding_mapping_sha256"),
        }
    if adapter == "promotion_summary":
        return {
            "status": data.get("status"), "run_id": data.get("run_id"),
            "manifest_sha": data.get("manifest_sha"), "experiment_id": data.get("experiment_id"),
            "experiment_date": data.get("experiment_date"), "p3_missing": data.get("p3_missing"),
            "blind_review": data.get("blind_review"), "source_verification": data.get("source_verification"),
        }
    raise RegistryError(f"未知证据适配器：{adapter}")


def _validate_registry(data: dict) -> dict:
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise RegistryError(f"registry schema_version 必须为 {SCHEMA_VERSION}")
    required = {"schema_version", "id", "title", "target_level", "authority_ref", "default",
                "lane", "evidence", "rules", "freshness"}
    if set(data) != required:
        raise RegistryError(f"registry 键必须且只能为 {sorted(required)}")
    if not isinstance(data["id"], str) or not ID_RE.fullmatch(data["id"]):
        raise RegistryError("registry.id 形状非法")
    for key in ("title", "target_level", "authority_ref"):
        if not isinstance(data[key], str) or not data[key].strip():
            raise RegistryError(f"registry.{key} 必须为非空字符串")
    if data["default"] != "hold" or not isinstance(data["lane"], str) or data["lane"] not in LANES:
        raise RegistryError("registry.default 必须为 hold，lane 必须为 fast/slow")
    if not isinstance(data["evidence"], list) or not data["evidence"]:
        raise RegistryError("registry.evidence 必须为非空数组")
    seen = set()
    for item in data["evidence"]:
        if not isinstance(item, dict) or set(item) != {"id", "adapter", "path", "sha256"}:
            raise RegistryError("evidence 条目形状非法")
        if not isinstance(item["id"], str) or not ID_RE.fullmatch(item["id"]) or item["id"] in seen:
            raise RegistryError("evidence.id 重复或形状非法")
        seen.add(item["id"])
        if not isinstance(item["adapter"], str) or not item["adapter"]:
            raise RegistryError("evidence.adapter 必须为非空字符串")
        if "sha256" in item and (not isinstance(item["sha256"], str) or not SHA256_RE.fullmatch(item["sha256"])):
            raise RegistryError("evidence.sha256 形状非法")
    if not isinstance(data["rules"], list) or not data["rules"]:
        raise RegistryError("registry.rules 必须为非空数组")
    freshness = data["freshness"]
    if not isinstance(freshness, dict) or set(freshness) != {"fact", "max_age_days"}:
        raise RegistryError("freshness 形状非法")
    if not isinstance(freshness["fact"], str) or type(freshness["max_age_days"]) is not int or freshness["max_age_days"] <= 0:
        raise RegistryError("freshness 参数非法")
    return data


def _validate_rule(rule, evidence_ids: set[str], where: str) -> None:
    if not isinstance(rule, dict):
        raise RegistryError(f"{where} 必须为对象")
    if "id" not in rule or not isinstance(rule["id"], str) or not ID_RE.fullmatch(rule["id"]):
        raise RegistryError(f"{where}.id 必须为合法 ID")
    keys = set(rule) - {"id"}
    if keys == {"all"} or keys == {"any"}:
        if not isinstance(rule[next(iter(keys))], list) or not rule[next(iter(keys))]:
            raise RegistryError(f"{where} 布尔规则必须为非空数组")
        for index, child in enumerate(rule[next(iter(keys))]):
            _validate_rule(child, evidence_ids, f"{where}.{next(iter(keys))}[{index}]")
        return
    if keys == {"not"}:
        _validate_rule(rule["not"], evidence_ids, f"{where}.not")
        return
    if not {"fact", "op"} <= keys or not keys <= {"fact", "op", "value", "value_from"}:
        raise RegistryError(f"{where} 叶子规则形状非法")
    if not isinstance(rule["op"], str) or rule["op"] not in OPERATORS:
        raise RegistryError(f"{where} 未知操作符：{rule['op']}")
    if ("value" in rule) == ("value_from" in rule):
        raise RegistryError(f"{where} 必须且只能声明 value/value_from")
    fact = rule["fact"]
    if not isinstance(fact, str) or "." not in fact or fact.split(".", 1)[0] not in evidence_ids:
        raise RegistryError(f"{where}.fact 必须引用已声明证据")
    if "value_from" in rule:
        ref = rule["value_from"]
        if not isinstance(ref, str) or "." not in ref or ref.split(".", 1)[0] not in evidence_ids:
            raise RegistryError(f"{where}.value_from 必须引用已声明证据")
    if rule["op"] in ("in", "not_in", "contains") and "value" in rule and not isinstance(rule["value"], list):
        raise RegistryError(f"{where}.value 必须为数组")


def _rule_ids(rule: dict) -> list[str]:
    ids = [rule["id"]]
    for key in ("all", "any"):
        for child in rule.get(key, []):
            ids.extend(_rule_ids(child))
    if "not" in rule:
        ids.extend(_rule_ids(rule["not"]))
    return ids


def _compare(actual, op: str, expected) -> bool:
    if op == "exists":
        return actual is not None
    if op == "missing":
        return actual is None
    if op == "eq":
        return actual == expected and type(actual) is type(expected)
    if op == "ne":
        return not (actual == expected and type(actual) is type(expected))
    if op in ("gt", "gte", "lt", "lte"):
        if isinstance(actual, bool) or isinstance(expected, bool) or not isinstance(actual, (int, float)) or not isinstance(expected, (int, float)):
            raise RegistryError("数值比较两侧必须为数字")
        return {"gt": actual > expected, "gte": actual >= expected,
                "lt": actual < expected, "lte": actual <= expected}[op]
    if op in ("in", "not_in"):
        if not isinstance(expected, list) or not expected:
            raise RegistryError("in/not_in 的期望值必须为非空数组")
        matched = any(type(actual) is type(item) and actual == item for item in expected)
        return matched if op == "in" else not matched
    if op == "contains":
        if not isinstance(expected, list) or not expected or not isinstance(actual, (list, str, dict)):
            raise RegistryError("contains 需要非空数组期望值与容器")
        if isinstance(actual, str):
            if not all(isinstance(item, str) for item in expected):
                raise RegistryError("字符串 contains 的期望值必须为字符串")
            return all(item in actual for item in expected)
        if isinstance(actual, list):
            return all(any(type(item) is type(value) and item == value for value in actual)
                       for item in expected)
        return all(any(type(item) is type(key) and item == key for key in actual)
                   for item in expected)
    raise RegistryError(f"未知操作符：{op}")


def _eval_rule(rule: dict, facts: dict, where: str):
    if "all" in rule or "any" in rule:
        op = "all" if "all" in rule else "any"
        values = []
        errors = []
        for index, child in enumerate(rule[op]):
            try:
                values.append(_eval_rule(child, facts, f"{where}.{op}[{index}]"))
            except RegistryError as exc:
                errors.append(str(exc))
        if errors:
            raise RegistryError("; ".join(errors))
        return all(values) if op == "all" else any(values)
    if "not" in rule:
        return not _eval_rule(rule["not"], facts, f"{where}.not")
    actual = _fact(facts, "", rule["fact"])
    expected = _fact(facts, "", rule["value_from"]) if "value_from" in rule else rule["value"]
    return _compare(actual, rule["op"], expected)


def _parse_date(value) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise RegistryError("新鲜度事实必须为 YYYY-MM-DD 日期字符串")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise RegistryError(f"新鲜度日期非法：{value}") from exc


def evaluate_registry(root: Path, path: Path, now: date) -> dict:
    registry = _validate_registry(_load_json(path))
    evidence_ids = {item["id"] for item in registry["evidence"]}
    try:
        for index, rule in enumerate(registry["rules"]):
            _validate_rule(rule, evidence_ids, f"rules[{index}]")
        rule_ids = [rule_id for rule in registry["rules"] for rule_id in _rule_ids(rule)]
    except RecursionError as exc:
        raise RegistryError("rule 嵌套过深") from exc
    if len(rule_ids) != len(set(rule_ids)):
        raise RegistryError("rule.id 不得重复")
    facts = {}
    evidence_out = []
    blocked = []
    stale = []
    for item in registry["evidence"]:
        try:
            evidence_path = _safe_path(root, item["path"])
            digest = _sha(evidence_path)
            if item.get("sha256") and digest != item["sha256"]:
                raise RegistryError("证据摘要不符")
            raw = _load_json(evidence_path)
            if not isinstance(raw, dict):
                raise RegistryError("证据根必须为对象")
            adapted = _adapt(item["adapter"], raw)
            facts[item["id"]] = adapted
            evidence_out.append({"id": item["id"], "path": item["path"], "sha256": digest, "status": "ok"})
        except Exception as exc:
            reason = str(exc).replace(str(root), ".")
            blocked.append(f"evidence:{item['id']}:{reason}")
            evidence_out.append({"id": item["id"], "path": item["path"], "status": "blocked", "reason": reason})
    try:
        freshness_fact = registry["freshness"]["fact"]
        observed = _parse_date(_fact(facts, "", freshness_fact))
        age = (now - observed).days
        if age < 0:
            blocked.append("freshness_future")
        elif age > registry["freshness"]["max_age_days"]:
            stale.append("evidence_stale")
    except RegistryError as exc:
        blocked.append(f"freshness:{exc}")
    failed_rules = []
    if not blocked:
        for index, rule in enumerate(registry["rules"]):
            rule_id = rule.get("id") if isinstance(rule, dict) else None
            try:
                if not _eval_rule(rule, facts, f"rules[{index}]"):
                    failed_rules.append(rule_id or f"rules[{index}]")
            except RegistryError as exc:
                blocked.append(f"rule:{rule_id or index}:{exc}")
    candidates = [("ready", not failed_rules), ("not_ready", bool(failed_rules)),
                  ("evidence_stale", bool(stale)), ("blocked", bool(blocked))]
    status = max((name for name, present in candidates if present), key=lambda name: STATUS_PRIORITY[name])
    reasons = sorted(set(blocked + stale + [f"rule:{item}" for item in failed_rules]))
    return {
        "schema_version": 1, "id": registry["id"], "title": registry["title"],
        "target_level": registry["target_level"], "status": status, "reason_codes": reasons,
        "failed_rules": failed_rules, "evidence": evidence_out,
        "transition_key": json.dumps([registry["id"], registry["target_level"], status, reasons],
                                      ensure_ascii=False, separators=(",", ":")),
        "evaluated_at": now.isoformat(), "authority_ref": registry["authority_ref"],
        "default": "hold", "lane": registry["lane"],
    }


def evaluate_all(root: Path, registry_dir: Path, now: date, only_id: str | None = None) -> list[dict]:
    if not registry_dir.is_dir():
        return []
    results = []
    for path in sorted(registry_dir.glob("*.json")):
        if path.name == "schema.json":
            continue
        try:
            result = evaluate_registry(root, path, now)
            if path.stem != result["id"]:
                raise RegistryError("registry 文件名必须等于 id")
            results.append(result)
        except Exception as exc:
            reason = f"registry:{type(exc).__name__}:{str(exc).replace(str(root), '.')}"
            results.append({"schema_version": 1, "id": path.stem, "title": path.stem,
                            "target_level": "unknown", "status": "blocked",
                            "reason_codes": [reason], "failed_rules": [], "evidence": [],
                            "transition_key": json.dumps([path.stem, "unknown", "blocked", [reason]],
                                                          ensure_ascii=False, separators=(",", ":")),
                            "evaluated_at": now.isoformat(), "authority_ref": "",
                            "default": "hold", "lane": "slow"})
    counts = {}
    for result in results:
        counts[result["id"]] = counts.get(result["id"], 0) + 1
    for result in results:
        if counts[result["id"]] > 1:
            reason = "registry:duplicate_id"
            result["status"] = "blocked"
            result["reason_codes"] = sorted(set(result.get("reason_codes", []) + [reason]))
            result["transition_key"] = json.dumps(
                [result["id"], result.get("target_level", "unknown"), "blocked", result["reason_codes"]],
                ensure_ascii=False, separators=(",", ":"))
    if only_id:
        results = [result for result in results if result["id"] == only_id]
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--registry", default="duty-review/promotions")
    ap.add_argument("--now", help="评估日期 YYYY-MM-DD（测试/回放用）")
    ap.add_argument("--id", dest="only_id")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    try:
        now = date.fromisoformat(args.now) if args.now else datetime.now().astimezone().date()
    except ValueError:
        ap.error("--now 必须为 YYYY-MM-DD")
    registry_dir = Path(args.registry)
    if not registry_dir.is_absolute():
        registry_dir = root / registry_dir
    try:
        results = evaluate_all(root, registry_dir, now, args.only_id)
    except RegistryError as exc:
        print(f"promotion-readiness: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"schema_version": 1, "results": results}, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        for result in results:
            print(f"{result['id']}: {result['status']} ({', '.join(result.get('reason_codes', [])) or 'ready'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
