#!/usr/bin/env python3
"""backend ABI v2.1 门（路线 A 接线；v1 门已于 2026-12-07 退役删除）。

流程：
  1. 读 `backend_test.targets[]`（未声明 ⇒ 未就绪，显式 exit 3，不冒充通过）；
  2. 用 `adapters/ac` 的 extractor 产出 v2 manifest；
  3. 用 `_support/backend_exec_v2.py` 产出 execution；
  4. 交给 `_support/backend_abi_v2.evaluate_gate`。

退出码：0 通过/告警、1 真实缺口、2 契约/配置错误、3 未就绪。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _support.layout import LayoutError, load_layout  # noqa: E402
from _support.siblings import load_module  # noqa: E402
from _support import backend_abi_v2 as abi  # noqa: E402
from _support import backend_exec_v2 as exec_v2  # noqa: E402

_sp = load_module("stack_profile")
AC_ID_RE = re.compile(r"\b(AC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2,3})\b")

try:
    import adapters.ac as ac_adapters
    from adapters.ac import command as ac_command
except Exception as exc:  # 装配缺失必须响亮
    ac_adapters = None
    ac_command = None
    _ADAPTER_IMPORT_ERROR = exc


class _NotReady(Exception):
    pass


class _Contract(Exception):
    pass


def _cap(items: list[str], limit: int = 8) -> str:
    if len(items) <= limit:
        return "、".join(items)
    return "、".join(items[:limit]) + f"…（共 {len(items)}）"


def collect_prd_acs(lay) -> set[str]:
    prd_dir = lay.prd_dir
    if not prd_dir.is_dir():
        return set()
    files = sorted(prd_dir.glob("*-prd.md"))
    if (prd_dir / "prd.md").is_file():
        files.insert(0, prd_dir / "prd.md")
    found: set[str] = set()
    for path in files:
        found |= set(AC_ID_RE.findall(path.read_text(encoding="utf-8")))
    return found


def _manifest_text(result, warnings: list[str]) -> str:
    tests: list[dict] = []
    seen: set[str] = set()
    for record in result.tests:
        test_id = f"{record.get('file', '')}::{record.get('name', '')}"
        if test_id in seen:
            raise _Contract(f"提取器产出重复 test_id：{test_id}")
        seen.add(test_id)

        marker_acs = sorted(record.get("marker_acs") or record.get("acs") or [])
        doc_acs = sorted(record.get("doc_acs") or [])
        all_acs = sorted(set(record.get("acs") or []) | set(marker_acs))
        if doc_acs:
            warnings.append(f"{test_id}: doc AC 并入 marker（v2 无 doc source）：{_cap(doc_acs, 4)}")

        dims = sorted(record.get("dims") or [])
        dims_bad = sorted(set(record.get("dims_bad") or []))
        multi = len(marker_acs) > 1
        if multi and dims:
            warnings.append(f"{test_id}: 一测多 AC 带 dims，维度不归属单 AC")

        reasons: list[str] = []
        if record.get("marker_scope_unsupported"):
            reasons.append("scope_unknown")
        if record.get("skipped"):
            reasons.append("marked_skip")
        elif record.get("weak"):
            reasons.append("conditional")

        item: dict[str, Any] = {
            "kind": "test",
            "test_id": test_id,
            "name": record.get("name") or test_id,
            "acs": [
                {
                    "id": ac,
                    "source": "marker",
                    "dims": [] if multi else dims,
                    "dims_bad": dims_bad,
                }
                for ac in all_acs
            ],
            "weak_reasons": reasons,
        }
        if isinstance(record.get("file"), str) and record["file"]:
            item["file"] = record["file"]
        if isinstance(record.get("line"), int) and record["line"] > 0:
            item["line"] = record["line"]
        tests.append(item)

    tests.sort(key=lambda item: item["test_id"])
    header = {
        "kind": "header",
        "schema_version": 2,
        "producer": {"name": "adapters.ac", "version": "1"},
        "coverage_complete": not result.parse_errors,
        "parse_errors": [{"file": "", "reason": reason} for reason in result.parse_errors],
        "warnings": list(result.scan_face) + warnings,
    }
    footer = {"kind": "footer", "count": len(tests)}
    lines = [json.dumps(header, ensure_ascii=False)]
    lines += [json.dumps(item, ensure_ascii=False) for item in tests]
    lines.append(json.dumps(footer, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def _extract(target: dict, root: Path, cfg: dict) -> Any:
    test_dir = target.get("test_dir") or "backend/tests"
    if not (root / test_dir).is_dir():
        raise _NotReady(f"test_dir 不存在：{test_dir}")
    command = target.get("extractor_command")
    if command:
        return ac_command.run(command, root, root / test_dir)
    explicit = target.get("extractor")
    adapter = ac_adapters.resolve(explicit) if explicit else ac_adapters.resolve(None)
    if adapter is None:
        raise _NotReady(f"extractor={explicit!r} 未注册")
    return adapter.extract(root, root / test_dir, cfg)


def _extract_all(targets: list[dict], root: Path, cfg: dict):
    merged = SimpleNamespace(tests=[], parse_errors=[], scan_face=[])
    for target in targets:
        result = _extract(target, root, cfg)
        merged.tests.extend(result.tests)
        merged.parse_errors.extend(result.parse_errors)
        merged.scan_face.extend(result.scan_face)
    return merged


def _execution_text(targets: list[dict], root: Path) -> tuple[str, list[str]]:
    records: list[dict] = []
    seen: set[str] = set()
    warnings: list[str] = []
    for target in targets:
        produced = exec_v2.produce(target, root=root)
        if produced.errors:
            raise _Contract("；".join(produced.errors))
        if produced.not_ready:
            raise _NotReady("；".join(produced.not_ready))
        for record in produced.execution.records:
            test_id = record.get("test_id")
            if test_id in seen:
                warnings.append(f"多个 target 产出同一 test_id，保留首条：{test_id}")
                continue
            seen.add(test_id)
            records.append(record)
    text = "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
    return text, warnings


def validate(root: Path, *, require_baseline: bool = True) -> tuple[int, dict]:
    checks: list[dict] = []

    def add(status: str, name: str, detail: str = "") -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    try:
        lay = load_layout(root)
    except LayoutError as exc:
        add("FAIL", "项目布局配置", str(exc))
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    profile: dict = {}
    if lay.stack_profile.is_file():
        try:
            profile = _sp.parse_profile(lay.stack_profile.read_text(encoding="utf-8"))
        except Exception as exc:
            add("FAIL", "stack-profile 解析", f"{type(exc).__name__}: {exc}")
            return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    cfg = profile.get("backend_test") or {}
    if not cfg:
        add("N/A", "ABI v2 适用性", "未声明 backend_test（合法降级）")
        return 0, {"status": "N/A", "exit_code": 0, "checks": checks}
    if not isinstance(cfg, dict):
        add("FAIL", "backend_test 声明", "backend_test 必须是对象")
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}
    if "targets" not in cfg:
        add("N/A", "ABI v2 适用性",
            "backend_test 未声明 targets[]；ABI v2 门不接管（记未就绪），迁移后启用")
        return 3, {"status": "未就绪", "exit_code": 3, "checks": checks}

    decl = abi.validate_declaration(cfg)
    if decl.errors:
        for error in decl.errors:
            add("FAIL", "ABI v2 声明", error)
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}
    if decl.not_ready:
        for reason in decl.not_ready:
            add("N/A", "ABI v2 未就绪", reason)
        return 3, {"status": "未就绪", "exit_code": 3, "checks": checks}

    if ac_adapters is None or ac_command is None:
        add("FAIL", "AC 提取器注册表", f"adapters/ac 加载失败：{_ADAPTER_IMPORT_ERROR}")
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    owned = collect_prd_acs(lay)
    warnings: list[str] = []
    try:
        manifest_text = _manifest_text(
            _extract_all(decl.targets, root, cfg), warnings)
    except _NotReady as exc:
        add("N/A", "ABI v2 未就绪", str(exc))
        return 3, {"status": "未就绪", "exit_code": 3, "checks": checks}
    except _Contract as exc:
        add("FAIL", "ABI v2 契约", str(exc))
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    manifest = abi.parse_manifest(manifest_text)
    if manifest.errors:
        for error in manifest.errors:
            add("FAIL", "manifest 契约", error)
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    try:
        execution_text, exec_warnings = _execution_text(decl.targets, root)
    except _NotReady as exc:
        add("N/A", "ABI v2 未就绪", str(exc))
        return 3, {"status": "未就绪", "exit_code": 3, "checks": checks}
    except _Contract as exc:
        add("FAIL", "ABI v2 契约", str(exc))
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}
    warnings.extend(exec_warnings)

    execution = abi.parse_execution(execution_text)
    if execution.errors:
        for error in execution.errors:
            add("FAIL", "execution 契约", error)
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    baseline: dict[str, dict] = {}
    baseline_path = root / abi.BASELINE_PATH
    if baseline_path.is_file():
        try:
            baseline = abi.load_baseline(baseline_path)
        except (OSError, ValueError) as exc:
            add("FAIL", "基线契约", f"{abi.BASELINE_PATH}：{exc}")
            return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}
        if not baseline:
            message = (f"基线为空：{abi.BASELINE_PATH}"
                       "（运行 scripts/backend_abi_v2_baseline.py --write）")
            if decl.mode == "enforce" and require_baseline:
                add("N/A", "ABI v2 未就绪", message)
                return 3, {"status": "未就绪", "exit_code": 3, "checks": checks}
            warnings.append(message + "；advisory 不阻断")
    else:
        message = (f"基线未落盘：{abi.BASELINE_PATH}"
                   "（运行 scripts/backend_abi_v2_baseline.py --write）")
        if decl.mode == "enforce" and require_baseline:
            add("N/A", "ABI v2 未就绪", message)
            return 3, {"status": "未就绪", "exit_code": 3, "checks": checks}
        warnings.append(message + "；advisory 不阻断")

    gate = abi.evaluate_gate(
        manifest, execution, owned, mode=decl.mode,
        baseline=baseline or None, debt_policy=True)
    for warning in warnings + gate.warnings:
        add("WARN", "ABI v2 告警", warning)
    for error in gate.errors:
        add("FAIL", "ABI v2 契约", error)
    for reason in gate.not_ready:
        add("N/A", "ABI v2 未就绪", reason)

    if gate.exit_code == 0:
        status = "WARN" if (gate.status == "WARN" or warnings) else "PASS"
    elif gate.exit_code == 3:
        status = "未就绪"
    else:
        status = "FAIL"
    add(status, "ABI v2 门", gate.status)
    payload = {
        "status": status,
        "exit_code": gate.exit_code,
        "mode": decl.mode,
        "coverage": gate.coverage,
        "dangling_acs": gate.dangling_acs,
        "orphan_acs": gate.orphan_acs,
        "waived_debt": gate.waived_debt,
        "checks": checks,
    }
    return gate.exit_code, payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="项目根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    parser.add_argument("--allow-missing-baseline", action="store_true",
                        help="基线缺失/为空时不判未就绪（基线落盘器专用）")
    args = parser.parse_args()

    root = args.root.resolve()
    code, payload = validate(root, require_baseline=not args.allow_missing_baseline)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"validate_backend_abi_v2 @ {root}")
        for check in payload["checks"]:
            detail = f" —— {check['detail']}" if check["detail"] else ""
            print(f"  [{check['status']:<4}] {check['check']}{detail}")
        print(payload["status"])
    return code


if __name__ == "__main__":
    sys.exit(main())
