#!/usr/bin/env python3
"""backend ABI v2.1 —— 冻结契约的纯函数实现（P0）。

本模块只做「解析 / 校验 / 判定」，**不接线** `validators/validate_ac_alignment.py`
与 `adapters/ac/*`，也不改变 v1 的任何行为。契约正文见
`docs/guide/backend-abi-v2.md`，记录 schema 见
`shared/schemas/backend-abi-v2.json`。

设计约束（2026-12-07 冻结）：
  * manifest / execution 都是 NDJSON；test_id 是跨次稳定的唯一身份。
  * waiver 只记欠账（`waived_debt`），**不计覆盖**。
  * 基线按 AC 的 `{covered, dims}` 比对，净减即退化。
  * 退出码：0 通过、1 真实缺口/测试失败、2 契约/配置错误、3 未就绪。
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from _support.ac_coverage import AC_REF_RE, DIM_IDS, parse_dim_token  # noqa: E402
from _support.governance_schema import load_schema, validate as validate_schema  # noqa: E402
from _support.win_compat import is_any_absolute  # noqa: E402

SCHEMA_VERSION = 2
DIM_ID_SET = frozenset(DIM_IDS)
BASELINE_PATH = Path(".atlas/runs/backend-abi-v2-baseline.json")
OUTCOMES = ("passed", "failed", "skipped", "error")
WEAK_REASONS = frozenset({"marked_skip", "marked_xfail", "conditional", "scope_unknown"})
WAIVER_TOKEN = "waiver:"
REPORT_DIR = ".adapter-out"

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_CONTRACT = 2
EXIT_NOT_READY = 3

_SCHEMA: dict | None = None


# --------------------------------------------------------------------------- #
# 结果容器
# --------------------------------------------------------------------------- #
@dataclass
class ManifestResult:
    header: dict | None = None
    tests: list[dict] = field(default_factory=list)
    footer: dict | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return EXIT_CONTRACT if self.errors else EXIT_PASS


@dataclass
class ExecutionResult:
    records: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return EXIT_CONTRACT if self.errors else EXIT_PASS


@dataclass
class DeclarationResult:
    status: str = "N/A"  # "N/A" | "OK"
    mode: str = "advisory"
    targets: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    not_ready: list[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        if self.errors:
            return EXIT_CONTRACT
        if self.not_ready:
            return EXIT_NOT_READY
        return EXIT_PASS


@dataclass
class GateResult:
    status: str = "PASS"  # "PASS" | "WARN" | "FAIL"
    exit_code: int = EXIT_PASS
    coverage: dict[str, dict] = field(default_factory=dict)
    dangling_acs: list[str] = field(default_factory=list)
    orphan_acs: list[str] = field(default_factory=list)
    waived_debt: list[str] = field(default_factory=list)
    failed_tests: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    not_ready: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def _schema() -> dict:
    global _SCHEMA
    if _SCHEMA is None:
        _SCHEMA = load_schema("backend-abi-v2")
    return _SCHEMA


def _schema_errors(record: Any) -> list[str]:
    return [f"schema: {err}" for err in validate_schema(record, _schema())]


def parse_ndjson(text: str) -> tuple[list[Any], list[str]]:
    """逐行解析 NDJSON；空行忽略，非法行记错误（不中断其余行）。"""
    records: list[Any] = []
    errors: list[str] = []
    for lineno, line in enumerate(str(text or "").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"第 {lineno} 行非法 JSON：{exc.msg}")
            continue
        if not isinstance(value, dict):
            errors.append(f"第 {lineno} 行不是 JSON 对象")
            continue
        records.append(value)
    return records, errors


def _cap(items: list[str], limit: int = 8) -> str:
    if len(items) <= limit:
        return "、".join(items)
    return "、".join(items[:limit]) + f"…（共 {len(items)}）"


def _is_relative_posix(path: str) -> bool:
    p = Path(path)
    return not is_any_absolute(path) and not p.is_absolute() and ".." not in p.parts and "\\" not in path


# --------------------------------------------------------------------------- #
# manifest
# --------------------------------------------------------------------------- #
def _normalize_test(record: dict, warnings: list[str]) -> dict:
    rec = json.loads(json.dumps(record))
    tid = str(rec.get("test_id", "<unknown>"))
    for ac in rec.get("acs") or []:
        if not isinstance(ac, dict):
            continue
        original_bad = list(ac.get("dims_bad") or [])
        good: list[str] = []
        bad: list[str] = original_bad[:]
        for token in ac.get("dims") or []:
            matched = parse_dim_token(token)
            if matched:
                good.append(matched)
            else:
                bad.append(str(token))
        good = list(dict.fromkeys(good))
        bad = list(dict.fromkeys(bad))
        moved = [token for token in bad if token not in original_bad]
        ac["dims"] = good
        ac["dims_bad"] = bad
        if moved:
            warnings.append(f"{tid}: 非法维度 token 已移入 dims_bad：{_cap(moved, 4)}")
        ac_id = ac.get("id")
        if isinstance(ac_id, str) and not AC_REF_RE.fullmatch(ac_id):
            warnings.append(f"{tid}: AC id 形态可疑：{ac_id!r}")
    return rec


def parse_manifest(text: str) -> ManifestResult:
    """解析 manifest NDJSON 并校验跨记录不变量。"""
    result = ManifestResult()
    records, result.errors = parse_ndjson(text)
    if not records:
        if not result.errors:
            result.errors.append("manifest 为空：缺少 header")
        return result

    first = records[0]
    if first.get("kind") != "header":
        result.errors.append("首条记录必须是 kind=header")
    else:
        result.header = first
        result.errors.extend(_schema_errors(first))

    body = records[1:]
    tail: dict | None = None
    if body and body[-1].get("kind") == "footer":
        tail = body[-1]
        body = body[:-1]

    for rec in body:
        if rec.get("kind") != "test":
            result.errors.append(f"只允许 header/test*/footer，发现 kind={rec.get('kind')!r}")
            continue
        result.errors.extend(_schema_errors(rec))
        result.tests.append(_normalize_test(rec, result.warnings))

    if tail is None:
        result.errors.append("缺少 footer")
    else:
        result.footer = tail
        result.errors.extend(_schema_errors(tail))
        expected = tail.get("count")
        if isinstance(expected, int) and expected != len(result.tests):
            result.errors.append(f"footer.count={expected} 与实际 test 记录数 {len(result.tests)} 不符")

    ids = [rec.get("test_id") for rec in result.tests]
    if any(not isinstance(tid, str) or not tid for tid in ids):
        result.errors.append("test_id 必须是非空字符串")
    elif len(ids) != len(set(ids)):
        dupes = sorted({tid for tid in ids if ids.count(tid) > 1})
        result.errors.append(f"test_id 重复：{_cap(dupes)}")
    elif ids != sorted(ids):
        result.errors.append("test 记录必须按 test_id 升序排列")

    for rec in result.tests:
        file = rec.get("file")
        if isinstance(file, str) and not _is_relative_posix(file):
            result.errors.append(
                f"{rec.get('test_id')}: file 必须是项目根相对 POSIX 路径：{file!r}")
    return result


# --------------------------------------------------------------------------- #
# execution
# --------------------------------------------------------------------------- #
def parse_execution(text: str) -> ExecutionResult:
    """解析 execution NDJSON；不做覆盖判定，只校验记录形态。"""
    result = ExecutionResult()
    records, result.errors = parse_ndjson(text)
    seen: set[str] = set()
    for rec in records:
        if rec.get("kind") != "execution":
            result.errors.append(
                f"execution 记录 kind 必须为 'execution'，实际 {rec.get('kind')!r}")
        result.errors.extend(_schema_errors(rec))
        tid = rec.get("test_id")
        if isinstance(tid, str):
            if tid in seen:
                result.errors.append(f"execution test_id 重复：{tid}")
            seen.add(tid)
        result.records.append(rec)
    return result


# --------------------------------------------------------------------------- #
# 声明校验
# --------------------------------------------------------------------------- #
def _check_report_path(report: Any, label: str, not_ready: list[str]) -> None:
    if not isinstance(report, str) or not report.strip():
        not_ready.append(f"{label}: report_path 必须是非空字符串")
        return
    if not _is_relative_posix(report):
        not_ready.append(f"{label}: report_path 必须是项目根相对 POSIX 路径：{report!r}")
        return
    if Path(report).parts[:1] != (REPORT_DIR,):
        not_ready.append(f"{label}: report_path 必须位于 {REPORT_DIR}/：{report!r}")


def validate_declaration(cfg: Any) -> DeclarationResult:
    """校验 `backend_test` 声明；返回 2（配置错误）/ 3（未就绪）/ N/A。"""
    if cfg in (None, {}, []):
        return DeclarationResult(status="N/A")

    result = DeclarationResult(status="OK")
    if not isinstance(cfg, dict):
        result.errors.append("backend_test 必须是对象")
        return result

    mode = cfg.get("mode", "advisory")
    if mode not in ("advisory", "enforce"):
        result.errors.append(f"backend_test.mode 非法：{mode!r}")
    result.mode = mode if isinstance(mode, str) else "advisory"

    raw_targets = cfg.get("targets")
    if raw_targets is None:
        result.errors.append("backend_test.targets 缺失；v2 只接受 targets[]，不再兼容顶层平铺字段")
        raw_targets = []
    elif not isinstance(raw_targets, list):
        result.errors.append("backend_test.targets 必须是数组")
        raw_targets = []

    names: set[str] = set()
    for index, target in enumerate(raw_targets):
        label = f"targets[{index}]"
        if not isinstance(target, dict):
            result.errors.append(f"{label} 必须是对象")
            continue
        name = target.get("name")
        if not isinstance(name, str) or not name.strip():
            result.errors.append(f"{label}.name 必须是非空字符串")
        elif name in names:
            result.errors.append(f"targets 重名：{name}")
        else:
            names.add(name)
            label = f"targets[{name}]"

        if target.get("extractor") and target.get("extractor_command"):
            result.errors.append(f"{label}: extractor 与 extractor_command 互斥")
        if target.get("result") and target.get("result_command"):
            result.errors.append(f"{label}: result 与 result_command 互斥")

        test_dir = target.get("test_dir")
        if test_dir is not None and (
            not isinstance(test_dir, str) or not _is_relative_posix(test_dir)
        ):
            result.errors.append(f"{label}: test_dir 必须是项目根相对 POSIX 路径：{test_dir!r}")

        report = target.get("report_path")
        if report is not None:
            _check_report_path(report, label, result.not_ready)

        if result.mode == "enforce":
            if not (target.get("extractor") or target.get("extractor_command")):
                result.not_ready.append(f"{label}: enforce 模式缺 extractor/extractor_command（未就绪）")
            if not (target.get("result") or target.get("result_command")):
                result.not_ready.append(f"{label}: enforce 模式缺 result/result_command（未就绪）")

        result.targets.append(target)
    return result


# --------------------------------------------------------------------------- #
# 报告新鲜度
# --------------------------------------------------------------------------- #
def check_report_freshness(
    report_path: str | Path,
    *,
    root: str | Path,
    run_started_at: float,
) -> list[str]:
    """报告必须位于 `.adapter-out/`、存在且 mtime ≥ 本次启动时间；返回未就绪原因。"""
    text = str(report_path)
    if not _is_relative_posix(text):
        return [f"report_path 必须是项目根相对 POSIX 路径：{text!r}"]
    if Path(text).parts[:1] != (REPORT_DIR,):
        return [f"report_path 必须位于 {REPORT_DIR}/：{text!r}"]
    full = Path(root) / text
    if not full.is_file():
        return [f"报告不存在：{text}"]
    if full.stat().st_mtime < run_started_at:
        return [f"报告过期：{text} 的 mtime 早于本次启动时间"]
    return []


# --------------------------------------------------------------------------- #
# 基线
# --------------------------------------------------------------------------- #
def compare_baseline(current: dict[str, dict], baseline: dict[str, dict]) -> list[str]:
    """按 AC 的 {covered, dims} 比对；返回净减项（空 = 无退化）。"""
    regressions: list[str] = []
    for ac, prev in sorted(baseline.items()):
        prev_covered = bool(prev.get("covered"))
        curr = current.get(ac) or {"covered": False, "dims": []}
        if prev_covered and not curr.get("covered"):
            regressions.append(f"{ac} 覆盖净减")
            continue
        if prev_covered and curr.get("covered"):
            lost = sorted(set(prev.get("dims") or []) - set(curr.get("dims") or []))
            if lost:
                regressions.append(f"{ac} 维度净减={','.join(lost)}")
    return regressions


def normalize_coverage(coverage: Any) -> dict[str, dict]:
    """校验并归一化 `{AC: {covered, dims}}`；非法抛 `ValueError`。"""
    if not isinstance(coverage, dict):
        raise ValueError("coverage 必须是对象")
    normalized: dict[str, dict] = {}
    for ac, entry in sorted(coverage.items()):
        if not isinstance(entry, dict):
            raise ValueError(f"{ac}: coverage 项必须是对象")
        dims = entry.get("dims") or []
        if not isinstance(dims, list) or not all(isinstance(dim, str) for dim in dims):
            raise ValueError(f"{ac}: dims 必须是字符串数组")
        normalized[ac] = {"covered": bool(entry.get("covered")), "dims": sorted(set(dims))}
    return normalized


def load_baseline(path: str | Path) -> dict[str, dict]:
    """读取基线；文件不存在 ⇒ `{}`，内容非法 ⇒ `ValueError`。"""
    baseline_path = Path(path)
    if not baseline_path.is_file():
        return {}
    return normalize_coverage(
        json.loads(baseline_path.read_text(encoding="utf-8")))


# --------------------------------------------------------------------------- #
# 门判定
# --------------------------------------------------------------------------- #
def evaluate_gate(
    manifest: ManifestResult,
    execution: ExecutionResult,
    owned_acs: set[str] | list[str],
    *,
    mode: str = "advisory",
    baseline: dict[str, dict] | None = None,
    debt_policy: bool = False,
    not_ready: list[str] | None = None,
) -> GateResult:
    """合成 manifest + execution 与 PRD AC 集合，给出覆盖与门判定。"""
    owned = set(owned_acs)
    errors = list(manifest.errors) + list(execution.errors)
    warnings = list(manifest.warnings) + list(execution.warnings)
    pending = list(not_ready or [])
    if mode not in ("advisory", "enforce"):
        errors.append(f"mode 非法：{mode!r}")
    if errors:
        return GateResult(status="FAIL", exit_code=EXIT_CONTRACT,
                          warnings=warnings, errors=errors, not_ready=pending)
    if pending:
        return GateResult(status="FAIL", exit_code=EXIT_NOT_READY,
                          warnings=warnings, errors=[], not_ready=pending)

    header = manifest.header or {}
    coverage_complete = bool(header.get("coverage_complete"))
    parse_errors = header.get("parse_errors") or []

    exec_map: dict[str, dict] = {}
    for rec in execution.records:
        tid = rec.get("test_id")
        if isinstance(tid, str):
            exec_map[tid] = rec

    manifest_ids = {rec["test_id"] for rec in manifest.tests}
    for tid in exec_map:
        if tid not in manifest_ids:
            warnings.append(f"[EXEC] execution 引用了 manifest 未知 test_id：{tid}")

    coverage: dict[str, dict] = {}
    cited: set[str] = set()
    covered_ids: set[str] = set()
    waived_ids: set[str] = set()

    for test in manifest.tests:
        tid = test["test_id"]
        rec = exec_map.get(tid)
        if rec is None:
            warnings.append(f"[EXEC] 缺少执行结果：{tid}")
        if rec is not None and rec.get("outcome") == "skipped":
            if WAIVER_TOKEN in str(rec.get("skip_reason") or ""):
                waived_ids.add(tid)
        for ac in test.get("acs") or []:
            ac_id = ac["id"]
            cited.add(ac_id)
            entry = coverage.setdefault(ac_id, {"covered": False, "dims": set()})
            clean = not (test.get("weak_reasons") or [])
            if (coverage_complete and rec is not None
                    and rec.get("outcome") == "passed" and clean):
                entry["covered"] = True
                covered_ids.add(tid)
                entry["dims"].update(ac.get("dims") or [])

    for entry in coverage.values():
        entry["dims"] = sorted(entry["dims"])

    waived_debt = sorted({
        ac["id"]
        for test in manifest.tests if test["test_id"] in waived_ids
        for ac in (test.get("acs") or [])
        if not coverage.get(ac["id"], {}).get("covered")
    })
    dangling = sorted(cited - owned)
    orphan = sorted(owned - cited)
    covered_acs = {ac for ac, entry in coverage.items() if entry["covered"]}
    uncovered = sorted((owned & cited) - covered_acs)
    failed = sorted({
        tid for tid, rec in exec_map.items()
        if rec.get("outcome") in ("failed", "error")
    })

    hard: list[str] = []
    if failed:
        hard.append(f"[TEST] 执行失败：{_cap(failed)}")
    if dangling:
        hard.append(f"[DANGLING] 测试引用了无主 AC：{_cap(dangling)}")
    if orphan:
        hard.append(f"[ORPHAN] PRD AC 无测试挂载：{_cap(orphan)}")
    if not coverage_complete:
        hard.append("[INCOMPLETE] coverage_complete=false，不能宣称覆盖完整")
    if parse_errors:
        files = [
            str(item.get("file", "?")) if isinstance(item, dict) else str(item)
            for item in parse_errors
        ]
        hard.append(f"[PARSE] 提取器报告解析错误：{_cap(files)}")

    if debt_policy:
        gaps = [ac for ac in uncovered if ac not in waived_debt]
        if waived_debt:
            warnings.append(f"[DEBT] waiver 债务不计覆盖（debt 策略放行）：{_cap(waived_debt)}")
    else:
        gaps = uncovered
    if gaps:
        hard.append(f"[GAP] AC 未覆盖：{_cap(gaps)}")

    if baseline is not None:
        regressions = compare_baseline(coverage, baseline)
        if regressions:
            hard.append(f"[BASELINE] 基线净减：{_cap(regressions)}")

    if hard:
        blocking_prefix = ("[TEST]", "[BASELINE]")
        if mode == "advisory" and not any(item.startswith(blocking_prefix) for item in hard):
            return GateResult(status="WARN", exit_code=EXIT_PASS, coverage=coverage,
                              dangling_acs=dangling, orphan_acs=orphan,
                              waived_debt=waived_debt, failed_tests=failed,
                              warnings=warnings + hard)
        return GateResult(status="FAIL", exit_code=EXIT_FAIL, coverage=coverage,
                          dangling_acs=dangling, orphan_acs=orphan,
                          waived_debt=waived_debt, failed_tests=failed,
                          warnings=warnings + hard, errors=[])
    return GateResult(status="WARN" if warnings else "PASS", exit_code=EXIT_PASS,
                      coverage=coverage, dangling_acs=dangling, orphan_acs=orphan,
                      waived_debt=waived_debt, failed_tests=failed, warnings=warnings)
