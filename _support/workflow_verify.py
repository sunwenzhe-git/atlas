#!/usr/bin/env python3
"""需求条目覆盖矩阵的 verify 期判据（#71/#72/#73，2026-11-21；落点模式 RFC-20261122-03）。

纪律面 WARN 起步（升格 FAIL 另案）：`atlas workflow verify` 在独立审查通过后调用
`coverage_matrix_findings`（逐卡）与 `requirement_root_findings`（跨卡落点对账），
把条目覆盖缺口以 WARN 行打到 stderr，不改退出码。
契约落点：`shared/single-source.md` §4「需求原文优先序与条目覆盖」。

判据：
- 卡目录无 `requirement-items.md` ⇒ 非需求驱动卡，沉默（不制造假阳性）；
- 直填模式（表头含「原文」）：既有判据不变——矩阵缺席 / 零数据行未声明豁免 /
  格留空 / 词表外 / UNRESOLVED / 条目⇔矩阵双向差集 ⇒ WARN；
- 落点模式（表头含「来源」，RFC-20261122-03）：卡条目表 = 领取引用表，ID = 落点条目
  ID、来源 = `<落点路径>#<落点ID>`；零领取未声明豁免 / 来源语法非法 / 引用 ID 与
  本行 ID 不一致 ⇒ WARN；矩阵判据复用（行 = 领取 ID）；
- `requirement_root_findings`（跨卡）：落点 `items.md` 缺席 / 零条目 / 漏领（落点条目
  无任何卡领取）/ 幽灵引用（引用 ID 不在落点条目表）/ 状态机不一致（有卡领取但
  状态候选或缺失；关联卡全部收口但状态未推进已收口；已拆但无关联卡）⇒ WARN。

条目↔卡语义 = at-least-once 共担合法（同一条目跨卡实现是常态），按覆盖性不按计数。
纯标准库。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, TextIO

from _support import change_set, proc_group
from _support import review_scope_core as scope_core
from _support.layout import LayoutError
from _support.siblings import load_module
from _support.workflow_plan import (
    REQUIREMENT_TYPES, is_archived_task_dir, logical_requirement_root_ref,
    normalize_requirement_ref, read_requirement_fields, requirement_lineage_base,
    requirement_lineage_nodes, requirement_relation_findings, requirement_type,
    resolve_requirement_root, strip_fences,
)

ITEMS_FILE = "requirement-items.md"
MATRIX_FILE = "coverage-matrix.md"
MATRIX_COLUMNS = ("PRD", "设计文档", "实现", "E2E")
NO_REQUIREMENT_MARKER = "无外部需求原件"
# 落点模式（RFC-20261122-03）
CLAIM_NONE_MARKER = "不承接需求条目"
REQUIREMENT_DOC_FILE = "requirement.md"
REQUIREMENT_ROOT_ITEMS_FILE = "items.md"
SOURCE_REF_RE = re.compile(r"^(?P<path>\S+)#(?P<id>\S+)$")


VERIFY_CHECK_FILE = "verify-check.json"


def check_candidate(root: Path, trees: list[str], *, range_trees: list[dict] | None = None) -> dict:
    """复用独立审查的候选身份；范围候选保留各树的已解析提交对。"""
    review = load_module("atlas_review")
    pinned = range_trees or scope_core.pin_trees(root, trees, hash_source="index")
    try:
        if range_trees is not None:
            top = pinned[0]
            ranged = review.range_candidate(root, top["base"], top["head"], pinned)
            return {"trees": [t["root"] for t in pinned], "bases": [t["base"] for t in pinned],
                    "heads": [t["head"] for t in pinned], "sha256": ranged["sha256"],
                    "files": ranged["files"]}
        staged = review.staged_candidate(root, pinned)
    except review.CandidateError as exc:
        raise scope_core.ScopeError(str(exc)) from exc
    return {"trees": [t["root"] for t in pinned], "bases": [t["base"] for t in pinned],
            "sha256": staged["sha256"],
            "files": [{k: entry[k] for k in ("path", "blob", "status", "mode")}
                      for entry in staged["files"]]}


def _same_candidate(left: dict, right: dict) -> bool:
    return all(left.get(key) == right.get(key) for key in ("trees", "bases", "heads", "sha256"))


def _refresh_candidate(root: Path, candidate: dict) -> dict:
    trees = candidate["trees"]
    heads = candidate.get("heads")
    if heads is None:
        return check_candidate(root, trees)
    specs = [{"root": tree, "base": base, "head": head, "hash_source": "worktree"}
             for tree, base, head in zip(trees, candidate["bases"], heads)]
    scope_core.validate_scope_trees(root, specs)
    return check_candidate(root, trees, range_trees=specs)


def read_check_state(task_dir: Path, *, migrate: bool = False) -> list[dict]:
    path = task_dir / VERIFY_CHECK_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    migrated = normalize_check_state(data, path)
    if migrate and migrated:
        scope_core.atomic_write_json(path, data)
    return data["checks"]


def normalize_check_state(data: dict, path: Path) -> bool:
    """校验台账、就地迁移旧命令，供工作树与独立暂存稿分别使用。"""
    migrated = False
    checks = data.get("checks") if isinstance(data, dict) else None
    if not isinstance(checks, list):
        raise ValueError(f"检查状态无效：{path}")
    for check in checks:
        candidate = check.get("candidate") if isinstance(check, dict) else None
        if (not isinstance(candidate, dict)
                or not isinstance(candidate.get("trees"), list)
                or not candidate["trees"]
                or not all(isinstance(tree, str) for tree in candidate["trees"])
                or not isinstance(candidate.get("bases"), list)
                or not isinstance(candidate.get("sha256"), str)
                or check.get("status") not in ("pending", "failed", "passed")):
            raise ValueError(f"检查状态无效：{path}")
        if "heads" in candidate:
            for refs in (candidate["bases"], candidate["heads"]):
                if (not isinstance(refs, list) or len(refs) != len(candidate["trees"])
                        or not all(isinstance(ref, str) and re.fullmatch(r"[0-9a-f]{40}", ref)
                                   for ref in refs)):
                    raise ValueError(f"范围检查状态缺少有效提交对：{path}")
        scopes = check.get("report_scopes", [])
        if not isinstance(scopes, list) or not all(isinstance(scope, str) for scope in scopes):
            raise ValueError(f"检查状态的审查范围无效：{path}")
        history = check.get("rebindings", [])
        if not isinstance(history, list) or any(
                not isinstance(item, dict) or set(item) != {"from", "to", "reason"}
                or item["reason"] not in ("typo", "tool-change", "lost")
                or any(not isinstance(item[k], str) or not re.fullmatch(r"[0-9a-f]{64}", item[k])
                       for k in ("from", "to")) for item in history):
            raise ValueError(f"检查重绑记录无效：{path}")
        for key in ("command", "retry_command"):
            field = key + "_sha256"
            if key in check:  # 只读探针只做内存迁移，写入时不再携带原文。
                if not isinstance(check[key], str) or field in check:
                    raise ValueError(f"检查状态的命令无效：{path}")
                check[field] = check_command_digest(check.pop(key))
                migrated = True
            if field in check and (not isinstance(check[field], str)
                                   or not re.fullmatch(r"[0-9a-f]{64}", check[field])):
                raise ValueError(f"检查状态的命令摘要无效：{path}")
        if "pending_commands" in check:
            raw = check.pop("pending_commands")
            if ("pending_command_sha256s" in check or not isinstance(raw, list)
                    or not all(isinstance(c, str) and c.strip() for c in raw)):
                raise ValueError(f"检查状态的待重跑命令无效：{path}")
            check["pending_command_sha256s"] = [check_command_digest(c) for c in raw]
            migrated = True
        if "pending_command_sha256s" in check:
            pending = check["pending_command_sha256s"]
            if (not isinstance(pending, list) or not pending or check["status"] == "passed"
                    or not all(isinstance(c, str) and re.fullmatch(r"[0-9a-f]{64}", c)
                               for c in pending)
                    or check.get("retry_command_sha256", pending[0]) != pending[0]):
                raise ValueError(f"检查状态的待重跑摘要无效：{path}")
    return migrated


def check_command_digest(command: str) -> str:
    return hashlib.sha256(command.strip().encode("utf-8")).hexdigest()


def add_rebind_argument(parser) -> None:
    parser.add_argument("--rebind-check", nargs=2, metavar=("DIGEST", "REASON"),
                        help="经维护者确认更正检查命令：旧摘要前 12 位及原因 typo/tool-change/lost；须带 --check-cmd 实跑")


def _pending_digests(check: dict) -> list[str]:
    """旧台账的首个绑定与最后一次失败均须保留。新队列仅含尚未通过的摘要。"""
    if check["status"] == "passed":
        return []
    if "pending_command_sha256s" in check:
        return check["pending_command_sha256s"]
    return list(dict.fromkeys(c for c in (check.get("retry_command_sha256"),
                                          check.get("command_sha256")) if c))


def _command_hint(check: dict) -> str:
    required = _pending_digests(check)
    return (f"（命令摘要：{'、'.join(c[:12] for c in required)}，请核对原调用记录）" if required else
            "（旧记录无命令摘要，请核对原调用记录后显式重跑以建立绑定）")


def write_check_state(task_dir: Path, checks: list[dict], candidate: dict,
                      status: str, *, report_scope: str | None = None,
                      command: str | None = None) -> list[dict]:
    remaining = []
    report_scopes = {report_scope} if report_scope else set()
    pending: dict[str, None] = {}
    rebindings = []
    for check in checks:
        if _same_candidate(check["candidate"], candidate):
            report_scopes.update(check.get("report_scopes", []))
            rebindings.extend(check.get("rebindings", []))
            pending.update(dict.fromkeys(_pending_digests(check)))
        else:
            remaining.append(check)
    if status == "passed":
        pending.pop(command, None)
        if pending:
            status = "failed"
    elif command:
        pending[command] = None
    entry = {"candidate": candidate, "status": status}
    if command is not None:
        entry["command_sha256"] = command
    if pending:
        entry["pending_command_sha256s"] = list(pending)
        entry["retry_command_sha256"] = next(iter(pending))
    if rebindings:
        entry["rebindings"] = rebindings
    if report_scopes:
        entry["report_scopes"] = sorted(report_scopes)
    remaining.append(entry)
    scope_core.atomic_write_json(task_dir / VERIFY_CHECK_FILE, {"checks": remaining})
    return remaining


def worktree_drift(root: Path, scope_paths: list[str],
                   trees: list[dict] | None = None) -> list[str]:
    """A1：作用域内工作树列非空，或属于未跟踪路径。"""
    status = {path: xy for xy, path in change_set.status_entries(root, trees=trees)}
    dirty = []
    for path in scope_paths:
        xy = status.get(path, "")
        if xy == "??" or (len(xy) > 1 and xy[1] != " "):
            dirty.append(path)
    return sorted(set(dirty))


class ExplicitCheck:
    """同一审查候选的检查事务。调用方负责持有工作流写锁。"""

    def __init__(self, root: Path, task_dir: Path, unit: str, trees: list[str], *,
                 range_trees: list[dict] | None = None, command: str | None = None,
                 rebind: list[str] | None = None):
        self.root = root
        self.task_dir = task_dir
        self.unit = unit
        self.command = check_command_digest(command) if isinstance(command, str) else None
        self.checks = read_check_state(task_dir)
        self.candidate = check_candidate(root, trees, range_trees=range_trees)
        if rebind:
            prefix, reason = rebind
            pending = self._required_commands()
            matches = [c for c in pending if prefix in (c, c[:12])]
            if (len(matches) != 1 or not self.command or self.command in pending
                    or reason not in ("typo", "tool-change", "lost")):
                raise ValueError("重绑须匹配唯一未通过的旧命令摘要，指定新命令及原因 typo/tool-change/lost")
            old = matches[0]
            for row in self.checks:
                if _same_candidate(row["candidate"], self.candidate) and old in _pending_digests(row):
                    row.setdefault("rebindings", []).append({"from": old, "to": self.command, "reason": reason})
                    row["pending_command_sha256s"] = [
                        self.command if c == old else c for c in _pending_digests(row)]
        self.record("pending")

    def _required_commands(self) -> list[str]:
        return list(dict.fromkeys(c for row in self.checks
                                  if _same_candidate(row["candidate"], self.candidate)
                                  for c in _pending_digests(row)))

    def binding_conflict(self) -> str | None:
        remaining = [c[:12] for c in self._required_commands() if c != self.command]
        if not remaining:
            return None
        return ("本次检查命令与上次未通过（或未完成）的命令不同，失败记录保留。"
                f"请逐条重跑并通过，命令摘要：{'、'.join(remaining)}"
                f"（记录：{self.task_dir / VERIFY_CHECK_FILE}）。")

    def reject(self) -> None:
        """仅移除刚通过的命令，其余检查继续阻断。"""
        self.checks = write_check_state(self.task_dir, self.checks, self.candidate, "passed",
                                        command=self.command)

    def record(self, status: str, *, report: tuple[Path, str] | None = None) -> str | None:
        """落盘检查结果；`passed` 因命令不符被拒时返回说明，其余返回 None。"""
        if status == "passed":
            conflict = self.binding_conflict()
            if conflict:
                self.reject()
                return conflict
        report_scope = _report_scope_key(self.root, *report) if report else None
        self.checks = write_check_state(self.task_dir, self.checks, self.candidate, status,
                                        report_scope=report_scope, command=self.command)
        return None

    def changed(self) -> bool:
        trees = self.candidate["trees"]
        after = _refresh_candidate(self.root, self.candidate)
        if not _same_candidate(after, self.candidate):
            self.checks = write_check_state(self.task_dir, self.checks, after, "pending",
                                            command=self.command)
            return True
        if "heads" in self.candidate:
            return False
        specs = [{"root": tree} for tree in trees]
        paths = change_set.scope_paths(self.root, self.unit, trees=specs)
        return bool(worktree_drift(self.root, paths, specs))


_RANGE_CHECK_RETRY = "请按原 --from/--to 范围带 --check-cmd 重跑 atlas review"


def _report_scope_key(root: Path, review_dir: Path, digest: str) -> str:
    path = review_dir.resolve()
    if path.is_relative_to(root.resolve()):
        path = path.relative_to(root.resolve())
    return f"{path.as_posix()}#{digest}"


def _failed_report_link(root: Path, task_dir: Path, checks: list[dict]) -> bool:
    links = {scope for check in checks if check["status"] != "passed"
             for scope in check.get("report_scopes", ())}
    if not links:
        return False
    from _support.workflow_finish import latest_review_dir, read_review_report
    review_dir = latest_review_dir(root, task_dir.name)
    if review_dir is None:
        return False
    report, _, _ = read_review_report(review_dir / "review.json")
    scope = report.get("review_scope") if isinstance(report, dict) else None
    sha = scope.get("sha256") if isinstance(scope, dict) else None
    return isinstance(sha, str) and _report_scope_key(root, review_dir, sha) in links


def check_report_blocked(root: Path, task_dir: Path) -> bool:
    return _failed_report_link(root, task_dir, read_check_state(task_dir))


def range_resume_blocked(root: Path, task_dir: Path, trees: list[dict]) -> bool:
    pending = [row["candidate"] for row in read_check_state(task_dir)
               if row["status"] != "passed" and "heads" in row["candidate"]]
    if not pending:
        return False
    candidate = check_candidate(root, [t["root"] for t in trees], range_trees=trees)
    return any(_same_candidate(old, candidate) for old in pending)


def check_state_blocker(root: Path, task_dir: Path, *, include_report: bool = True,
                        might_apply: Callable[[dict], bool] | None = None) -> tuple[str, str] | None:
    try:
        checks = read_check_state(task_dir)
        if include_report and _failed_report_link(root, task_dir, checks):
            return "verify_command_failed", f"当前审查报告关联未通过的范围检查，{_RANGE_CHECK_RETRY}"
        current: dict[tuple, dict] = {}
        for check in checks:
            if check["status"] == "passed":
                continue
            candidate = check["candidate"]
            heads = candidate.get("heads")
            if might_apply is not None:
                if might_apply(candidate):
                    if heads is not None:
                        return ("verify_command_failed",
                                f"有未通过或未完成的范围检查记录，{_RANGE_CHECK_RETRY}")
                    return ("verify_command_failed",
                            "有未通过或未完成的显式检查记录，请核对当前候选并重跑 verify --check-cmd"
                            + _command_hint(check))
                continue
            trees = tuple(candidate["trees"])
            if any(not scope_core.tree_abs(root, scope_core.normalize_tree_root(root, tree)).is_dir()
                   for tree in trees):
                continue  # 旧候选引用的树已不存在
            key = (trees, tuple(candidate["bases"]), tuple(heads)) if heads is not None else (trees,)
            if key not in current:
                current[key] = _refresh_candidate(root, candidate)
            if _same_candidate(candidate, current[key]):
                status = "失败" if check["status"] == "failed" else "未完成"
                if heads is not None:
                    return ("verify_command_failed",
                            f"当前范围候选的显式检查{status}，{_RANGE_CHECK_RETRY}{_command_hint(check)}")
                return ("verify_command_failed",
                        f"当前暂存候选的显式检查{status}，请用同一条命令重跑 verify --check-cmd"
                        f"{_command_hint(check)}")
    except (OSError, ValueError, scope_core.ScopeError) as exc:
        return "environment", f"无法确认显式检查状态：{exc}"
    return None


def run_toolchain_check(root: Path, command: str, timeout: int, *,
                        output: TextIO | None = None) -> tuple[dict, int]:
    print(f"toolchain: 运行检查（命令摘要：{check_command_digest(command)[:12]}）", file=output)
    try:
        result = proc_group.run_with_group_kill(
            command, shell=True, cwd=str(root), timeout=timeout)
        detail = f"exit={result.returncode}"
    except subprocess.TimeoutExpired as exc:
        result = subprocess.CompletedProcess(command, 124, exc.output, exc.stderr)
        detail = f"timeout={timeout}s（进程组已清理）"
        print(f"WARN: 确定性检查超时（{timeout}s），进程组已清理", file=sys.stderr)
    if result.stdout:
        print(result.stdout.rstrip(), file=output)
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    return {"name": "toolchain", "status": "FAIL" if result.returncode else "ok",
            "detail": detail}, result.returncode


def first_table(text: str, header_needles: tuple[str, ...]) -> list[list[str]] | None:
    """第一张表头含任一 needle 的 markdown 表（header 在首行）；无 ⇒ None。"""
    lines = strip_fences(text).splitlines()
    for start, line in enumerate(lines):
        if not line.lstrip().startswith("|") or not any(n in line for n in header_needles):
            continue
        rows: list[list[str]] = []
        for raw in lines[start:]:
            s = raw.strip()
            if not s.startswith("|"):
                if rows:
                    break
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue  # 分隔行
            rows.append(cells)
        return rows if rows else None
    return None


def read_requirement_status(req_root: Path) -> str | None:
    """读需求落点首部状态字段；围栏示例不参与。"""
    return read_requirement_fields(req_root).get("状态")


def _parse_claim_rows(
    rows: list[list[str]], items_text: str
) -> tuple[list[str], list[tuple[str, str]], list[str]]:
    """落点模式卡条目表（领取引用表）解析：返回 (领取 ID, (路径, ID) 引用, findings)。"""
    findings: list[str] = []
    src_idx = next(i for i, c in enumerate(rows[0]) if "来源" in c)
    ids: list[str] = []
    refs: list[tuple[str, str]] = []
    for row_no, row in enumerate(rows[1:], 1):
        row_id = row[0].strip() if row else ""
        src = row[src_idx].strip() if len(row) > src_idx else ""
        if not row_id:
            findings.append(f"{ITEMS_FILE} 第 {row_no} 行缺条目 ID（落点模式：ID = 落点条目 ID）")
            continue
        m = SOURCE_REF_RE.match(src)
        if not m:
            findings.append(
                f"{ITEMS_FILE} 第 {row_no} 行（{row_id}）「来源」列非法：{src!r}"
                "（须为 <落点路径>#<落点ID> 引用，不复制正文——RFC-20261122-03）")
            continue
        if m.group("id") != row_id:
            findings.append(
                f"{ITEMS_FILE} 第 {row_no} 行（{row_id}）「来源」引用 ID 不一致：{m.group('id')!r}")
            continue
        ids.append(row_id)
        refs.append((m.group("path"), m.group("id")))
    if not ids and CLAIM_NONE_MARKER not in items_text:
        findings.append(
            f"{ITEMS_FILE} 零领取行且未声明「{CLAIM_NONE_MARKER}」："
            "落点模式卡须从落点 items.md 写引用行领取（RFC-20261122-03）")
    return ids, refs, findings


def read_claim_rows(task_dir: Path) -> tuple[list[str] | None, list[tuple[str, str]], list[str]]:
    """保留领取来源；None 表示没有可用的领取表，区别于零行。"""
    items_path = task_dir / ITEMS_FILE
    if not items_path.is_file():
        return None, [], []
    items_text = strip_fences(items_path.read_text(encoding="utf-8", errors="replace"))
    # 三态（RFC-20261222-01）：先独立探测任意 markdown 表头行；表存在且含「来源」⇒ claim；
    # 表存在但不含「来源」⇒ 旧直填格式 WARN 短路；无表头行 ⇒ 同样按旧格式 WARN 短路。
    header_cells: list[str] | None = None
    for line in items_text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{1,}:?", c or "") and "-" in (c or "") for c in cells):
            continue
        header_cells = cells
        break
    if header_cells is None or "来源" not in header_cells:
        return None, [], ["本卡条目表非领取引用表（旧直填格式已退役），请跑 `atlas workflow migrate-legacy`"]
    items_rows = first_table(items_text, ("来源",)) or [header_cells]
    return _parse_claim_rows(items_rows, items_text)


def coverage_matrix_findings(task_dir: Path) -> list[str]:
    """返回条目覆盖缺口清单（空 = 干净或非需求驱动卡）；调用方以 WARN 呈现。"""
    task_dir = Path(task_dir)
    item_ids, _refs, findings = read_claim_rows(task_dir)
    if item_ids is None:
        return findings
    matrix_path = task_dir / MATRIX_FILE
    present = matrix_path.is_file()
    rows = (first_table(matrix_path.read_text(encoding="utf-8", errors="replace"), MATRIX_COLUMNS)
            if present else None)
    return findings + matrix_row_findings(item_ids, rows, present=present)


def matrix_row_findings(item_ids: list[str], matrix_rows: list[list[str]] | None, *,
                        present: bool) -> list[str]:
    """verify 与 progress 共用同一份条目/列检查，不验证证据内容。"""
    findings: list[str] = []
    if not present:
        findings.append(
            f"{MATRIX_FILE} 不存在：需求条目覆盖矩阵未建"
            "（每格 覆盖（位置）/ 不涉及（理由）/ UNRESOLVED 三选一）")
        return findings

    if matrix_rows is None:
        findings.append(
            f"{MATRIX_FILE} 无合法表（表头须含 {' / '.join(MATRIX_COLUMNS)}）")
        return findings
    header = matrix_rows[0]
    col_idx: dict[str, int] = {}
    for name in MATRIX_COLUMNS:
        idx = next((i for i, c in enumerate(header) if name in c), None)
        if idx is None:
            findings.append(f"{MATRIX_FILE} 表头缺「{name}」列：{header}")
            return findings
        col_idx[name] = idx

    matrix_ids: list[str] = []
    unresolved: list[str] = []
    for row_no, row in enumerate(matrix_rows[1:], 1):
        row_id = row[0].strip() if row else ""
        if not row_id:
            findings.append(f"{MATRIX_FILE} 第 {row_no} 行缺条目 ID")
            continue
        matrix_ids.append(row_id)
        for name in MATRIX_COLUMNS:
            idx = col_idx[name]
            value = row[idx].strip() if len(row) > idx else ""
            if not value:
                findings.append(
                    f"{MATRIX_FILE} 第 {row_no} 行（{row_id}）「{name}」列留空："
                    "覆盖（位置）/ 不涉及（理由）/ UNRESOLVED 三选一")
            elif "UNRESOLVED" in value:
                unresolved.append(f"第 {row_no} 行（{row_id}）「{name}」")
            elif not (value.startswith("覆盖") or value.startswith("不涉及")):
                findings.append(
                    f"{MATRIX_FILE} 第 {row_no} 行（{row_id}）「{name}」列值非法：{value!r}"
                    "（只认 覆盖（位置）/ 不涉及（理由）/ UNRESOLVED）")
    if unresolved:
        findings.append(
            f"{MATRIX_FILE} 存在 UNRESOLVED（待裁决面）：{'；'.join(unresolved)}")
    matrix_id_set = set(matrix_ids)
    missing = [i for i in item_ids if i not in matrix_id_set]
    if missing:
        findings.append(f"{MATRIX_FILE} 缺条目行（漏覆盖）：{'、'.join(missing)}")
    item_id_set = set(item_ids)
    ghost = [i for i in matrix_ids if i not in item_id_set]
    if ghost:
        findings.append(f"{MATRIX_FILE} 行 ID 不在条目表（幽灵行）：{'、'.join(ghost)}")
    return findings


def requirement_root_findings(root: Path) -> list[str]:
    """需求落点 ⇄ Σ卡领取 覆盖性对账 + 状态机一致性（RFC-20261122-03，WARN 纪律面）。

    RFC-20261202-01 批 1：条目索引与领取对账按谱系并集
    （base + 全部变更 + 全部缺陷）；来源路径归一化后只要落在同一谱系内即认领。
    """
    root = Path(root)
    tasks_root = root / ".atlas" / "tasks"
    if not tasks_root.is_dir():
        return []

    ledger_findings: list[str] = []
    seen_ids: dict[str, str | None] = {}
    duplicate_roots: set[str] = set()
    ledger_invalid = False
    cards: list[dict] = []
    for p in sorted(tasks_root.rglob("task.json")):
        try:
            meta = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            ledger_findings.append(f"任务账本不可读：{p}（{exc}）")
            ledger_invalid = True
            continue
        if not isinstance(meta, dict) or not meta.get("id"):
            ledger_findings.append(f"任务卡缺少 id：{p}")
            ledger_invalid = True
            continue
        task_id = str(meta["id"])
        archived = (is_archived_task_dir(tasks_root, p.parent)
                    and p.parent.name == meta.get("id"))
        raw_root = meta.get("requirement_root")
        has_raw_root = isinstance(raw_root, str) and bool(raw_root.strip())
        req_ref = (normalize_requirement_ref(root, raw_root)
                   if has_raw_root else None)
        if task_id in seen_ids:
            prior_root = seen_ids[task_id]
            duplicate_roots.update(r for r in (prior_root, req_ref) if r)
            ledger_findings.append(
                f"任务 ID 重复：{task_id}（{prior_root or '无落点'} / {req_ref or '无落点'}），"
                "拒绝判定全部收口")
            ledger_invalid = True
        else:
            seen_ids[task_id] = req_ref
        if req_ref is None:
            if not archived:
                nested = meta.get("meta") if isinstance(meta.get("meta"), dict) else {}
                if nested.get("solution"):
                    hint = ("旧跨仓成员卡请运行 `atlas solution task create --requirement "
                            f"{nested.get('requirement') or '<REQ>'} --apply` 迁移")
                else:
                    hint = ("旧活跃直填卡请运行 `atlas workflow migrate-legacy "
                            f"--unit {task_id} --apply` 迁移")
                ledger_findings.append(
                    f"任务卡 {task_id} 缺 requirement_root（requirement 模式必填）：{hint}")
            continue
        candidate = root / req_ref
        try:
            # Python 3.13+ 的非严格解析会忽略符号链接循环；归档后的逻辑路径则允许不存在。
            try:
                candidate = candidate.resolve(strict=True)
            except FileNotFoundError:
                candidate = candidate.resolve()
        except (OSError, RuntimeError) as exc:
            ledger_findings.append(f"需求落点 {req_ref} 路径不可解析：{exc}")
            continue
        if root.resolve() not in candidate.parents and candidate != root.resolve():
            ledger_findings.append(
                f"需求落点 {req_ref} 路径越界（项目根外）：领取引用须指向项目根内落点")
            continue
        try:
            req_dir = resolve_requirement_root(root, req_ref)
        except (LayoutError, OSError) as exc:
            ledger_findings.append(f"需求落点 {req_ref} 无法解析：{exc}")
            continue
        if req_dir is None:
            ledger_findings.append(
                f"需求落点 {req_ref} 非法或不存在（须为配置资产根内唯一 requirements/<slug>）："
                "检查 slug 是否复用、归档是否完整或路径是否越界")
            continue
        claims: list[tuple[str, str]] = []
        items_path = p.parent / ITEMS_FILE
        if items_path.is_file():
            rows = first_table(
                strip_fences(items_path.read_text(encoding="utf-8", errors="replace")),
                ("来源",))
            if rows and any("来源" in c for c in rows[0]):
                src_idx = next(i for i, c in enumerate(rows[0]) if "来源" in c)
                for r in rows[1:]:
                    if not (r and r[0].strip()):
                        continue
                    m = SOURCE_REF_RE.match(r[src_idx].strip() if len(r) > src_idx else "")
                    if m:
                        claims.append((m.group("path"), m.group("id")))
        cards.append({
            "id": meta.get("id", "?"), "declared": req_ref, "dir": req_dir,
            "archived": archived, "status": meta.get("status", ""), "claims": claims,
        })

    findings: list[str] = list(ledger_findings)
    groups: dict[str, dict] = {}
    for card in cards:
        base_dir = requirement_lineage_base(card["dir"])
        try:
            base_ref = logical_requirement_root_ref(root, base_dir)
        except (LayoutError, OSError):
            base_ref = normalize_requirement_ref(root, base_dir)
        group = groups.setdefault(base_ref, {
            "base_dir": base_dir, "claimed": set(), "cards": [],
            "cross": {}, "nodes": requirement_lineage_nodes(base_dir),
        })
        group["cards"].append(card)
        lineage_refs = set()
        for node in group["nodes"]:
            try:
                lineage_refs.add(logical_requirement_root_ref(root, node))
            except (LayoutError, OSError):
                lineage_refs.add(normalize_requirement_ref(root, node))
        # RFC-20261202-01 §12.10 #5：来源必须与 requirement_root 指向**同一节点**，
        # 不是在谱系并集内的任一节点（否则 base 卡可把变更/缺陷条目算作已覆盖）。
        card_node_ref = normalize_requirement_ref(root, card["dir"])
        for source_path, item_id in card["claims"]:
            try:
                source_dir = resolve_requirement_root(
                    root, normalize_requirement_ref(root, source_path))
            except (LayoutError, OSError):
                source_dir = None
            source_ref = (normalize_requirement_ref(root, source_dir)
                          if source_dir is not None else source_path)
            if source_dir is None or source_ref not in lineage_refs:
                group["cross"].setdefault(card["id"], []).append(
                    f"任务 {card['id']} 领取来源路径 {source_ref!r} "
                    f"与 requirement_root {card['declared']!r} 不一致：拒绝跨落点冒领")
            elif source_ref != card_node_ref:
                group["cross"].setdefault(card["id"], []).append(
                    f"任务 {card['id']} 领取来源 {source_ref!r} 与 requirement_root "
                    f"{card_node_ref!r} 不是同一节点：拒绝同谱系跨节点冒领")
            else:
                group["claimed"].add(item_id)

    for base_ref, group in groups.items():
        nodes = group["nodes"]
        for node in nodes:
            try:
                node_ref = logical_requirement_root_ref(root, node)
            except (LayoutError, OSError):
                node_ref = normalize_requirement_ref(root, node)
            node_cards = [c for c in group["cards"] if c["dir"] == node]
            items_file = node / REQUIREMENT_ROOT_ITEMS_FILE
            if node_cards and not items_file.is_file():
                findings.append(
                    f"需求落点 {node_ref} 缺 {REQUIREMENT_ROOT_ITEMS_FILE}："
                    "条目正文唯一住址未建（RFC-20261122-03）")
            if not node_cards:
                continue
            try:
                relation_findings = requirement_relation_findings(root, node)
            except OSError as exc:
                findings.append(f"需求落点 {node_ref} 元数据不可读：{exc}")
                continue
            findings.extend(relation_findings)
            cross = [msg for card in node_cards
                     for msg in group["cross"].get(card["id"], [])]
            findings.extend(cross)
            try:
                status = read_requirement_status(node)
                kind = requirement_type(node)
            except OSError as exc:
                findings.append(f"需求落点 {node_ref} 元数据不可读：{exc}")
                continue
            valid_type = kind in REQUIREMENT_TYPES
            if not valid_type:
                findings.append(f"需求落点 {node_ref} 类型非法：{kind!r}，不推进收口")
            if status not in ("已确认", "已拆", "已收口"):
                findings.append(
                    f"需求落点 {node_ref} 状态 = {status or '缺失'} 但已有卡领取："
                    "先过确认门（候选 → 已确认）")
            all_done = (valid_type and not ledger_invalid and not cross
                        and not relation_findings and node_ref not in duplicate_roots
                        and bool(node_cards) and all(
                            c["archived"] and c["status"] == "completed"
                            for c in node_cards))
            if status == "已收口" and valid_type and kind not in ("缺陷", "跨仓子需求"):
                try:
                    from _support.workflow_plan import read_requirement_fields as _rrf
                    _fields = _rrf(node)
                    _meta_ok = ("affected_domains" in _fields
                                and "fact_snapshot" in _fields)
                    from _support.fact_writeback import attempts_load
                    _rows = attempts_load(node)
                    _machine_seen = any(
                        (r.get("domains") or {})
                        # 必须**至少一个域真 applied**：全部 skipped 时下面那个 all() 对空
                        # 生成器恒真 ⇒ 会把「机器什么都没见证」误算成有见证（评审 m4）。
                        and any((d or {}).get("status") == "applied"
                                for d in (r.get("domains") or {}).values())
                        and all((d or {}).get("status") == "applied"
                                for d in (r.get("domains") or {}).values()
                                if (d or {}).get("status") != "skipped")
                        for r in _rows)
                    if _meta_ok and not _machine_seen:
                        from _support.fact_writeback import (
                            _parse_domain_list as _pdl, no_fact_delta_declared)
                        _affected = _pdl(_fields.get("affected_domains"))
                        _global = _fields.get("affects_global_fact") == "是"
                        _doc_p = node / REQUIREMENT_DOC_FILE
                        _doc_text = (_doc_p.read_text(encoding="utf-8", errors="replace")
                                     if _doc_p.is_file() else "")
                        # 零受影响事实面已显式声明（delta 节整行「无」）：机器可复算的
                        # 见证就是这份声明，无写回面 ⇒ 不报假收口（RFC-20261224-01 §2.3）。
                        if not no_fact_delta_declared(_doc_text, _affected, _global):
                            _hint = ""
                            if not _affected and not _global:
                                _hint = ("；本次未声明任何受影响域：若确无产品事实 delta，"
                                         "请在「按域变更 delta」节体内单独写一行「无」后重跑 verify")
                            findings.append(
                                f"需求落点 {node_ref} 状态 = 已收口 但无机器写回 attempt "
                                "（RFC-20261128-01-B3）：疑似人工假收口——按域应用无机器见证，"
                                f"请核对域产品事实是否已按 delta 沉淀{_hint}")
                except Exception:  # noqa: BLE001 —— 软校验失败静默（不咬主判据）
                    pass
            if all_done and status != "已收口":
                if kind == "缺陷":
                    findings.append(
                        f"需求落点 {node_ref} 关联卡已全部归档且 completed，状态 = {status or '缺失'}："
                        "推进为「已收口」；仅当产品事实缺失或错误时回写")
                elif kind == "跨仓子需求":
                    findings.append(
                        f"需求落点 {node_ref} 关联卡已全部归档且 completed，状态 = {status or '缺失'}："
                        "推进为「已收口」；成员产品事实如有变化按需经 finish conditional 处理")
                else:
                    findings.append(
                        f"需求落点 {node_ref} 关联卡已全部归档且 completed，状态 = {status or '缺失'}："
                        "推进为「已收口」并按域沉淀回产品事实（RFC-20261122-03 B5）")
        root_ids: list[str] = []
        for node in nodes:
            items_file = node / REQUIREMENT_ROOT_ITEMS_FILE
            if not items_file.is_file():
                continue
            try:
                rows = first_table(
                    strip_fences(items_file.read_text(encoding="utf-8", errors="replace")),
                    ("原文",))
            except OSError:
                continue
            if rows:
                root_ids.extend(r[0].strip() for r in rows[1:]
                                if r and r[0].strip())
        claimed = group["claimed"]
        if not claimed:
            if root_ids:
                findings.append(
                    f"需求落点 {base_ref} 无任何卡领取条目（共 {len(root_ids)} 条）："
                    "先拆卡并写领取引用行")
        else:
            missing = [i for i in root_ids if i not in claimed]
            if missing:
                findings.append(
                    f"需求落点 {base_ref} 漏领条目（无任何卡领取）：{'、'.join(missing)}")
            ghost = sorted(claimed - set(root_ids))
            if ghost:
                findings.append(
                    f"需求落点 {base_ref} 幽灵引用（ID 不在 items.md）：{'、'.join(ghost)}")
    return findings


# ─────────────── 项目测试提示（只读；RFC-20261220-02 收窄版）───────────────
# 为什么只提示不执行：`verify` 是 agent 高频入口（agent-pointer「提交前 verify」），
# 执行面会引入 e2e/快照/覆盖率写盘、进程孤儿、采纳仓 .gitignore 不可控等连带，
# 两轮对抗评审均判爆炸半径超收益（见 RFC-20261220-02 §评审记录）。
# 故只把「项目声明了哪些测试命令、怎么跑」如实告诉用户，不替它跑。

_ADAPTER_OUT_DIRNAME = ".adapter-out"


def project_test_commands(root: Path) -> tuple[list[str], str]:
    """从适配器快照读项目测试命令（去重）。

    返回 `(命令列表, 状态)`；状态 ∈ `executed`（有命令）/ `command_undetermined`
    （有测试文件但命令未取定）/ `no_tests`（无快照或无测试文件）。

    数据源 = `.adapter-out/tests/<app>.json`（`adapters/tests.py` 产物），
    **不是** `stack-profile.yaml`——后者只有 `adapters.tests` 适配器名，无命令字段。
    去重口径与 `scripts/refresh_structure.py::render_tour` 一致（保序、不重复）。
    """
    out_dir = root / _ADAPTER_OUT_DIRNAME / "tests"
    if not out_dir.is_dir():
        return [], "no_tests"
    cmds: list[str] = []
    saw_items = False
    for path in sorted(out_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for item in data.get("items") or []:
            if not isinstance(item, dict):
                continue
            saw_items = True
            rc = (item.get("run_command") or "").strip()
            if rc and rc not in cmds:
                cmds.append(rc)
    if cmds:
        return cmds, "executed"
    # 有 items 但命令全空 ⇒ 适配器因后缀族/配置族冲突主动不产命令
    # （`adapters/tests.py::runner_for`）。这与「真没测试」必须分开，
    # 否则正是本 RFC 要治的「隐式跳过」。
    return [], "command_undetermined" if saw_items else "no_tests"


def project_tests_hint(root: Path, check_cmd: str | None = None) -> str | None:
    """verify 结论面的一行提示；`None` = 无话可说（不占输出）。

    只在**没有** `--check-cmd` 时调用——传了就是用户已显式接管，不再啰嗦。
    """
    if check_cmd:
        return None
    cmds, state = project_test_commands(root)
    if state == "executed":
        joined = " / ".join(f'--check-cmd "{c}"' for c in cmds)
        return f"项目测试：未执行。要跑：{joined}"
    if state == "command_undetermined":
        return ("项目测试：未执行。适配器发现测试文件但未取定运行命令"
                "（后缀族与配置族冲突，见 refresh_structure 的 WARN）")
    return "项目测试：未执行（无适配器快照；先跑 refresh_structure --chain 才有命令可提示）"
