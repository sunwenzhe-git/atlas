#!/usr/bin/env python3
"""backend ABI v2.1 —— execution 生产者（路线 A 第一步）。

职责：把「测试跑完后的结果」变成 ABI v2 的 execution 记录。本模块不含具体框架知识：

  * `result_command`：外部生产者，stdout 输出 execution 记录
    （NDJSON / JSON 数组 / `{"executions": [...]}`）；
  * `result`：结果文件（`.ndjson` / `.jsonl` / `.json` / JUnit `.xml`），
    Atlas 可选先跑 `target.command`（测试失败导致非 0 退出不阻断结果读取）。

不接线 `atlas_check`；wiring 与 v1 退役是后续步骤。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from _support import backend_abi_v2 as abi
from _support import proc_group  # noqa: E402
from _support.win_compat import is_any_absolute  # noqa: E402
from _support.win_compat import split_command  # noqa: E402

TIMEOUT_SECONDS = 120
MAX_OUTPUT_BYTES = 10_000_000
MAX_RESULT_BYTES = 10_000_000


class _NotReady(Exception):
    pass


class _Contract(Exception):
    pass


@dataclass
class ProduceResult:
    execution: abi.ExecutionResult = field(default_factory=abi.ExecutionResult)
    errors: list[str] = field(default_factory=list)
    not_ready: list[str] = field(default_factory=list)
    command: list[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        if self.errors:
            return abi.EXIT_CONTRACT
        if self.not_ready:
            return abi.EXIT_NOT_READY
        return abi.EXIT_PASS


def _tail(text: str, n: int = 3) -> str:
    lines = [line for line in (text or "").strip().splitlines() if line.strip()]
    return " | ".join(lines[-n:])


def _cap(items: list[str], limit: int = 8) -> str:
    if len(items) <= limit:
        return "、".join(items)
    return "、".join(items[:limit]) + f"…（共 {len(items)}）"


def _run_for_result(argv: list[str], root: Path, timeout: int, path: Path, label: str) -> None:
    """运行时让结果路径空出来；没有产出时恢复旧文件，供离线读。"""
    backup = None
    try:
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise _Contract(f"{label}: 结果路径必须在项目内且不是链接：{path}")
        if path.exists() and not path.is_file():
            raise _Contract(f"{label}: 结果路径不是普通文件：{path}")
        if path.is_file():
            # 构建命令可能清空整个输出目录，旧文件移到项目根下独占的临时位置。
            with tempfile.NamedTemporaryFile(dir=root, prefix=".atlas-result-", delete=False) as f:
                backup = Path(f.name)
            try:
                path.replace(backup)
            except OSError:
                backup.unlink(missing_ok=True)
                raise
        try:
            proc = _run(argv, root, timeout)
        finally:
            if (path.is_symlink() or not path.resolve().is_relative_to(root.resolve())
                    or (path.exists() and not path.is_file())):
                detail = f"，旧结果保留在 {backup}" if backup else ""
                raise _NotReady(f"{label}: 结果路径类型已变：{path}{detail}")
            produced = path.is_file() and path.stat().st_size > 0
            if backup is not None:
                if produced:
                    backup.unlink()
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    backup.replace(path)
        if not produced:
            raise _NotReady(f"{label}: command 退出码 {proc.returncode}，本次未生成结果文件：{path}")
    except OSError as exc:
        raise _NotReady(f"{label}: 无法隔离或恢复结果文件 {path}：{exc}") from exc


def _relative_path(root: Path, value: Any) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    if is_any_absolute(value) or path.is_absolute() or ".." in path.parts or "\\" in value:
        return None
    return root / path


def _safe_report_path(root: Path, report: Any) -> Path | None:
    path = _relative_path(root, report)
    if path is None or path.relative_to(root).parts[:1] != (abi.REPORT_DIR,):
        return None
    return path


def _run(argv: list[str], root: Path, timeout: int) -> subprocess.CompletedProcess:
    # 进程组清理（RFC-20261220-02 评审 P2-5）：裸 subprocess.run 超时只杀直接子进程，
    # npx / gradle 起的孤儿会在门返回后继续写工作树。与 `scripts/atlas_review.py`
    # 的 --check-cmd 共用 `proc_group` 同一实现。
    try:
        return proc_group.run_with_group_kill(
            argv, cwd=str(root), timeout=timeout, shell=False,
        )
    except FileNotFoundError as exc:
        raise _NotReady(f"命令不存在：{argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise _NotReady(f"命令超时（{timeout}s）：{argv[0]}") from exc
    except OSError as exc:
        raise _NotReady(f"命令启动失败：{exc}") from exc


def _normalize_record(record: Any, label: str) -> dict:
    if not isinstance(record, dict):
        raise _Contract(f"{label}: execution 记录必须是对象")
    out = dict(record)
    out.setdefault("kind", "execution")
    out.setdefault("schema_version", 2)
    return out


def _records_from_payload(payload: Any, label: str) -> list[dict]:
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        records = None
        for key in ("executions", "records", "results"):
            if isinstance(payload.get(key), list):
                records = payload[key]
                break
        if records is None:
            if payload.get("kind") == "execution" \
                    or ("test_id" in payload and "outcome" in payload):
                records = [payload]
            else:
                raise _Contract(f"{label}: JSON 顶层缺 executions/records/results 数组")
    else:
        raise _Contract(f"{label}: 执行结果顶层必须是数组或对象")
    return [_normalize_record(record, label) for record in records]


def _records_from_ndjson(text: str, label: str) -> list[dict]:
    records: list[dict] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _Contract(f"{label}: 第 {lineno} 行非法 JSON：{exc.msg}") from exc
        records.append(_normalize_record(value, label))
    return records


def _records_from_text(text: str, label: str) -> list[dict]:
    stripped = text.strip()
    if not stripped:
        raise _Contract(f"{label}: 执行结果为空")
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        return _records_from_ndjson(stripped, label)
    return _records_from_payload(payload, label)


def _property(node: ET.Element, name: str) -> str | None:
    props = node.find("properties")
    if props is None:
        return None
    for prop in props.findall("property"):
        if prop.get("name") == name:
            return prop.get("value")
    return None


def _parse_junit(text: str, label: str) -> list[dict]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise _Contract(f"{label}: JUnit XML 非法：{exc}") from exc

    records: list[dict] = []
    missing: list[str] = []
    for case in root.iter("testcase"):
        test_id = _property(case, "atlas.test_id")
        display = f"{case.get('classname', '?')}#{case.get('name', '?')}"
        if not test_id:
            missing.append(display)
            continue

        outcome = "passed"
        skip_reason = None
        if case.find("error") is not None:
            outcome = "error"
        elif case.find("failure") is not None:
            outcome = "failed"
        elif case.find("skipped") is not None:
            outcome = "skipped"
            node = case.find("skipped")
            skip_reason = (node.get("message") if node is not None else None) \
                or (node.text if node is not None else None)

        record = {
            "kind": "execution",
            "schema_version": 2,
            "test_id": test_id,
            "outcome": outcome,
        }
        if skip_reason:
            record["skip_reason"] = skip_reason.strip()
        time_attr = case.get("time")
        if time_attr:
            try:
                record["duration_ms"] = max(0, int(round(float(time_attr) * 1000)))
            except ValueError:
                pass
        records.append(record)

    if missing:
        raise _Contract(
            f"{label}: JUnit testcase 缺 atlas.test_id 属性（无法对齐 manifest）：{_cap(missing)}")
    return records


def _records_from_file(path: Path, label: str) -> list[dict]:
    if path.stat().st_size > MAX_RESULT_BYTES:
        raise _Contract(f"{label}: 结果文件超过 10MB 上限：{path.name}")
    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    if suffix == ".xml":
        return _parse_junit(text, label)
    if suffix in (".ndjson", ".jsonl"):
        return _records_from_ndjson(text, label)
    return _records_from_text(text, label)


def _produce_into(
    result: ProduceResult,
    target: Any,
    root: Path,
    run_command: bool,
    timeout: int,
) -> None:
    if not isinstance(target, dict):
        raise _Contract("target 必须是对象")
    name = target.get("name") or "<target>"
    if not isinstance(name, str) or not name.strip():
        raise _Contract("target.name 必须是非空字符串")
    label = f"targets[{name}]"

    result_command = target.get("result_command")
    result_file = target.get("result")
    report_path = target.get("report_path")

    if result_file is not None and report_path is not None and result_file == report_path:
        raise _Contract(f"{label}: result 与 report_path 不能是同一文件")

    started = time.time()
    if report_path is not None:
        old = _safe_report_path(root, report_path)
        if old is not None and old.is_file():
            try:
                old.unlink()
            except OSError:
                pass

    if result_command is not None:
        if not isinstance(result_command, str) or not result_command.strip():
            raise _Contract(f"{label}: result_command 必须是非空字符串")
        argv = split_command(result_command)
        if not argv:
            raise _Contract(f"{label}: result_command 为空")
        result.command = argv
        proc = _run(argv, root, timeout)
        if proc.returncode != 0:
            raise _NotReady(
                f"{label}: result_command 退出码 {proc.returncode}：{_tail(proc.stderr or proc.stdout)}")
        if len(proc.stdout.encode("utf-8", errors="ignore")) > MAX_OUTPUT_BYTES:
            raise _Contract(f"{label}: result_command stdout 超过 10MB 上限")
        records = _records_from_text(proc.stdout, label)
    elif result_file is not None:
        if not isinstance(result_file, str) or not result_file.strip():
            raise _Contract(f"{label}: result 必须是非空字符串")
        if _relative_path(root, result_file) is None:
            raise _Contract(f"{label}: result 必须是项目根相对 POSIX 路径：{result_file!r}")
        path = root / result_file
        command = target.get("command")
        if command and run_command:
            if not isinstance(command, str) or not command.strip():
                raise _Contract(f"{label}: command 必须是非空字符串")
            argv = split_command(command)
            if not argv:
                raise _Contract(f"{label}: command 为空")
            result.command = argv
            _run_for_result(argv, root, timeout, path, label)
        if not path.is_file():
            raise _NotReady(f"{label}: 结果文件不存在：{result_file}")
        records = _records_from_file(path, label)
    else:
        raise _NotReady(f"{label}: 未声明 result/result_command（缺执行结果生产者）")

    ndjson = "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
    result.execution = abi.parse_execution(ndjson)

    if report_path is not None:
        reasons = abi.check_report_freshness(
            report_path, root=root, run_started_at=started)
        result.not_ready.extend(f"{label}: {reason}" for reason in reasons)


def produce(
    target: Any,
    *,
    root: str | Path,
    run_command: bool = True,
    timeout: int = TIMEOUT_SECONDS,
) -> ProduceResult:
    """按 target 声明产出 execution 记录；返回 2（契约）/ 3（未就绪）/ 0（已产出）。"""
    result = ProduceResult()
    try:
        _produce_into(result, target, Path(root), run_command, timeout)
    except _NotReady as exc:
        result.not_ready.append(str(exc))
    except _Contract as exc:
        result.errors.append(str(exc))
    result.errors.extend(result.execution.errors)
    return result
