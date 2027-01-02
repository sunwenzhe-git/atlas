"""需求变更包写回引擎（RFC-20261128-01-B3，提案 §2.1 D1–D7）。

单主题承载：delta 解析 → 快照登记/对账 → 按域行编辑（四联动）→ attempt 状态机
→ 差分校验 → 冲突摘要。只读面走 `_support.workflow_plan`（11 键解析器复用，
严禁第四份 requirement.md 解析器）；表锚单源在 `_support.prd_tables`（待迁移债
+ 同口径钉）；校验走 subprocess（棘轮：`_support/` 不得 import validators）。

硬边界：本模块是首个对产品事实（`<资产根>/facts/<slug>-facts.md`；旧仓 `prd/<slug>-prd.md`）的机器写面——写回只走
delta 闭集；`__global__` 降范围（登记+解析，写回 skip 留人工）；缺陷 conditional
不进机器车道；跨文件不做单事务（单域文件原子）。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from _support.layout import LayoutError, load_layout
from _support.prd_tables import (
    AC_ID_RE, FN_ID_RE, RULE_ID_RE, STRUCT_LIST_HEAD, UNVER_LIST_HEAD,
    bump_version, find_table_span, join_row_cells, last_table_row,
    locate_id_row, section_text, split_row_cells,
)

OPS = ("add", "modify", "retire")
TARGET_TYPES = ("FN", "RULE", "AC", "COPY")
GLOBAL_KEY = "__global__"
ATTEMPTS_FILE = "apply-attempts.jsonl"
DELTA_HEADING_RE = re.compile(r"^#{1,6}[ \t]+[^\n]*按域变更[^\n]*delta[^\n]*$", re.M)
DOMAIN_SUB_RE = re.compile(r"^#{2,6}\s+域：(?P<slug>[a-z0-9][a-z0-9-]+|__global__)\s*$", re.M)
NONE_DECL_RE = re.compile(r"^(?:[-*+]\s+)?(?:无|不适用)(?:\s*[（(].*[）)])?[。.．]?$")
FENCE_LINE_RE = re.compile(r"^\s*(```|~~~)")
ZERO_FACT_DECL_FINDING = (
    "本次变更未声明任何受影响域（affected_domains 键在值空、affects_global_fact≠是）："
    "若确无产品事实 delta，请只保留一个「按域变更 delta」节标题并在节体内单独写一行「无」"
    "（或「不适用（理由…）」；整行写，自由句不算），节内不得留 delta 表或「域：」小节；"
    "否则补全 affected_domains 与各域 delta 小节")
# 预检拦截集（RFC-20270101-01）：plan 预检与 finish 归档前预检只认「确认稿形态」两项 skip；
# 其余 skip / error / conflict / 成功形态一律放行——它们不是确认稿形态问题，预检不该拦。
WRITEBACK_PRECHECK_BLOCKING = frozenset({"change_package_incomplete", "delta_parse_failed"})
# 与 validate_facts 同口径（待迁移债）：id → 定位正则
TARGET_ID_RES = {"FN": FN_ID_RE, "RULE": RULE_ID_RE, "AC": AC_ID_RE}


class DeltaParseError(Exception):
    """delta 节形态违例（fail-closed；findings 逐条透出）。"""

    def __init__(self, findings: list[str]):
        self.findings = findings
        super().__init__("；".join(findings))


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file_sha256(path: Path) -> str | None:
    try:
        return _sha256(path.read_bytes())
    except OSError:
        return None


def _head_blob_sha256(root: Path, rel: str) -> str | None:
    out = subprocess.run(["git", "show", f"HEAD:./{rel}"], cwd=str(root),
                         capture_output=True, timeout=15)
    return _sha256(out.stdout) if out.returncode == 0 else None


def _git_add(root: Path, rels: list[str], *, validate: Callable[[], None]) -> None:
    if not rels:
        return
    # git add 对混有 ignored 文件的多路径调用可能返回失败但更新部分索引。
    for options in ((["--dry-run"], []) if len(rels) > 1 else ([],)):
        if not options:
            validate()
        try:
            proc = subprocess.run(["git", "--literal-pathspecs", "add", *options, "--", *rels],
                                  cwd=root, capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"git add 失败：{exc}") from exc
        if proc.returncode:
            detail = (proc.stderr or proc.stdout).decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"git add 失败（exit {proc.returncode}）：{detail}")


class _IndexEntry(NamedTuple):
    oid: str
    stage: str
    flag: str
    mode: str


def _index_entries(root: Path, rels: list[str]) -> dict[str, list[_IndexEntry]]:
    if not rels:
        return {}
    index = subprocess.run(
        ["git", "--literal-pathspecs", "ls-files", "--stage", "-v", "-z", "--", *rels],
        cwd=root, capture_output=True, timeout=15, check=True,
    )
    entries: dict[str, list[_IndexEntry]] = {}
    for line in index.stdout.decode("utf-8", errors="surrogateescape").split("\0"):
        if line:
            info, rel = line.split("\t", 1)
            flag, mode, oid, stage = info.split()
            entries.setdefault(rel, []).append(_IndexEntry(oid, stage, flag, mode))
    return entries


def _index_content_matches(root: Path, rel: str, indexed: list[_IndexEntry],
                           data: bytes | None) -> bool:
    if len(indexed) != 1 or indexed[0].stage != "0" or data is None:
        return not indexed and data is None
    mode = indexed[0].mode
    if mode not in ("100644", "100755"):
        return False
    executable = bool((root / rel).stat().st_mode & stat.S_IXUSR)
    if executable != (mode == "100755"):
        filemode = subprocess.run(["git", "config", "--bool", "core.filemode"], cwd=root,
                                  capture_output=True, timeout=15)
        if filemode.returncode != 0 or filemode.stdout.strip() != b"false":
            return False
    # 用 Git 的 clean 过滤口径对账，包括换行规范化。
    oid = subprocess.run(
        ["git", "hash-object", f"--path={rel}", "--stdin"], input=data,
        cwd=root, capture_output=True, timeout=15, check=True,
    ).stdout.decode("ascii").strip()
    return indexed[0].oid == oid


def _domain_artifacts_intact(root: Path, prior: dict) -> bool:
    """重试沿用已应用域前，逐文件核对工作树字节与索引条目。"""
    rels = prior.get("written_files") or []
    hashes = prior.get("written_files_sha256") or {}
    if not rels or not all(isinstance(r, str) and r in hashes for r in rels):
        return False
    indexed = _index_entries(root, rels)
    for rel in rels:
        path = root / rel
        if path.is_symlink() or not path.is_file():
            return False
        data = path.read_bytes()
        if _sha256(data) != hashes[rel]:
            return False
        if not _index_content_matches(root, rel, indexed.get(rel, []), data):
            return False
    return True


def _atomic_replace(path: Path, data: bytes) -> None:
    fd, name = tempfile.mkstemp(prefix=path.name + ".fw-", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists():
            tmp.chmod(path.stat().st_mode)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class _WritebackFiles:
    """暂存失败时只还原当前批次写入且仍匹配的字节。"""

    def __init__(self) -> None:
        self.changes: dict[Path, tuple[bytes | None, bytes]] = {}
        self.index_before: dict[str, list[_IndexEntry]] | None = None

    def write(self, path: Path, text: str) -> None:
        if path.is_symlink():
            raise OSError(f"写回目标不得为 symlink：{path}")
        previous_change = self.changes.get(path)
        if previous_change is not None:
            before, previous = previous_change
            if path.read_bytes() != previous:
                raise OSError(f"写盘后内容变化，写回中止：{path}")
        else:
            before = path.read_bytes() if path.exists() else None
        after = text.encode("utf-8")
        self.changes[path] = (before, after)
        try:
            _atomic_replace(path, after)
        except OSError:
            if previous_change is not None:
                self.changes[path] = previous_change
            else:
                self.changes.pop(path)
            raise

    def include(self, other: _WritebackFiles) -> None:
        for path, (before, _) in other.changes.items():
            if path in self.changes and self.changes[path][1] != before:
                raise OSError(f"写盘后内容变化，写回中止：{path}")
        for path, (before, after) in other.changes.items():
            if path in self.changes:
                before, _ = self.changes[path]
            self.changes[path] = (before, after)

    def rollback(self, *, keep: set[Path] | None = None) -> list[str]:
        errors = []
        for path, (before, after) in reversed(self.changes.items()):
            if keep is not None and path in keep:
                continue
            try:
                current = path.read_bytes() if path.is_file() and not path.is_symlink() else None
                if not path.is_symlink() and current == before:
                    continue
                if current != after:
                    errors.append(f"写盘后内容变化，未还原 {path}；请核对工作区与暂存区")
                elif before is None:
                    path.unlink()
                else:
                    _atomic_replace(path, before)
            except OSError as exc:
                errors.append(f"还原 {path} 失败：{exc}；请核对工作区与暂存区")
        return errors

    def _check_stage_inputs(self, root: Path, rels: list[str], entries: dict[str, list[_IndexEntry]],
                            merge_files: list[str], retry: dict | None) -> None:
        retry = retry or {}
        preimages = retry.get("preimages", {})
        previous_index = retry.get("index_preimages", {})
        index_before = self.index_before or {}
        dirty = []
        for rel in rels:
            path = root / rel
            if path not in self.changes and (path.is_symlink() or (path.exists() and not path.is_file())):
                dirty.append(rel)
                continue
            current_index = entries.get(rel, [])
            index_moved = current_index != index_before.get(rel, [])
            before = (self.changes[path][0] if path in self.changes
                      else (path.read_bytes() if path.is_file() else None))
            retry_drift = rel in preimages and (
                preimages[rel] != (_sha256(before) if before is not None else None)
                or previous_index.get(rel) != [list(entry) for entry in current_index]
            )
            reconcile = retry_drift or index_moved
            # 与 register_fact_snapshot:673 同源：已跟踪/已暂存/HEAD 删索引目标首轮即校验
            # worktree == index（防整文件 git add 卷入他人未暂存 hunk，RFC-20261231-02 子案 F / #180）。
            if (rel not in merge_files and not reconcile
                    and not current_index and _head_blob_sha256(root, rel) is None):
                continue
            if ((reconcile and not current_index)
                    or not _index_content_matches(root, rel, current_index, before)):
                dirty.append(rel)
        if dirty:
            raise RuntimeError("暂存目标的工作区与索引不一致（未暂存或独立暂存修改），请先核对并处理后重试："
                               + "、".join(dirty))

    def _indexed_writes(self, root: Path) -> set[Path]:
        written = {p.relative_to(root).as_posix(): p for p in self.changes}
        index = _index_entries(root, list(written))
        return {path for rel, path in written.items() if _index_content_matches(
            root, rel, index.get(rel, []), self.changes[path][1])}

    def stage(self, root: Path, rels: list[str], *, merge_files: list[str] | None = None,
              verify_flags: bool = False, retry: dict | None = None) -> None:
        rels = list(dict.fromkeys(rels))
        add_started = False

        def reject_unmerged(entries: dict[str, list[_IndexEntry]]) -> None:
            unmerged = [rel for rel, rows in entries.items() if any(row.stage != "0" for row in rows)]
            if unmerged:
                raise RuntimeError("暂存目标存在索引冲突，请先解决冲突后重试：" + "、".join(unmerged))

        def validate() -> None:
            nonlocal add_started
            # 实际暂存前重新读索引，保留检查期间发生的暂存或冲突。
            entries = _index_entries(root, rels)
            reject_unmerged(entries)
            if verify_flags:
                blocked = [rel for rel, rows in entries.items() if root / rel in self.changes
                           and any(row.flag.islower() or row.flag == "S" for row in rows)]
                if blocked:
                    raise RuntimeError("暂存目标带有 assume-unchanged 或 skip-worktree 标记："
                                       + "、".join(blocked))
            self._check_stage_inputs(root, rels, entries, merge_files or [], retry)
            for path, (_, after) in self.changes.items():
                if path.is_symlink() or not path.is_file() or path.read_bytes() != after:
                    raise RuntimeError(f"写盘后内容变化，暂存中止：{path}")
            add_started = True

        def staged_or_unknown() -> set[Path]:
            if not add_started:
                return set()
            try:
                return self._indexed_writes(root)
            except (OSError, subprocess.SubprocessError):
                # 索引不可读取，保留写盘供下次对账。
                return set(self.changes)

        try:
            self.index_before = _index_entries(root, rels)
            reject_unmerged(self.index_before)
            _git_add(root, rels, validate=validate)
        except KeyboardInterrupt:
            self.rollback(keep=staged_or_unknown())
            raise
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            raise RuntimeError("；".join([str(exc), *self.rollback(keep=staged_or_unknown())])) from exc
        try:
            staged = self._indexed_writes(root)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"无法核对暂存结果，请核对工作区与暂存区：{exc}") from exc
        missing = self.changes.keys() - staged
        if missing:
            rels = sorted(path.relative_to(root).as_posix() for path in missing)
            raise RuntimeError("；".join(["git add 未写入预期索引内容：" + "、".join(rels),
                                          *self.rollback(keep=staged)]))


def _parse_domain_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [d.strip() for d in re.split(r"[、,，]", raw) if d.strip()]


def _facts_dir(root: Path) -> Path:
    return load_layout(root).facts_dir


def _fact_path(root: Path, slug: str) -> Path:
    return load_layout(root).domain_fact(slug)


# 兼容别名：旧调用面继续可用，语义已是产品事实。
def _prd_dir(root: Path) -> Path:
    return _facts_dir(root)


# ───────────────────────── D2：delta 解析（fail-closed）─────────────────────────

def _is_delta_table_row(line: str) -> bool:
    """delta 表格行判定（解析器数据行循环与声明残留判定共用：lstrip 后 `|` 开头）。"""
    return line.lstrip().startswith("|")


def _delta_section_span(req_text: str) -> tuple[int, int] | None:
    """「按域变更 delta」节跨度 [标题行, 终止行)；找不到标题 ⇒ None。

    节标题定位正则（DELTA_HEADING_RE：`#{1,6}[ \\t]+…按域变更…delta…`，分隔符
    限同行空白——旧内联 `\\s+` 可跨行被普通段落冒领，且 `split(" ")[0]` 算级数
    对 TAB 标题出错，均在 r2 复核后纠正；delta 后允许带尾文）、节跨度、域小节
    正则（DOMAIN_SUB_RE）、表格行判定（`_is_delta_table_row`）与
    parse_domain_deltas / no_fact_delta_declared 共用（单源；旧死常量
    DOMAIN_HEADING_RE 已删）。
    """
    m = DELTA_HEADING_RE.search(req_text)
    if not m:
        return None
    lines = req_text.splitlines()
    start = req_text[:m.start()].count("\n")
    level = len(re.match(r"^#+", lines[start]).group(0))
    stop = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^(#{1,%d})\s" % level, lines[j]):
            stop = j
            break
    return start, stop


def no_fact_delta_declared(req_text, affected, affects_global) -> bool:
    """零受影响事实面 ∧ delta 节显式声明「无」/「不适用」∧ 节内无残留 delta。

    可无项必须显式（global-rules §5）：空域变更要过机器收口门，delta 节体内须有
    整行 `无` / `不适用`（可带括号理由）；自由说明句不算。判定以 splitlines 逐行
    为基面（CRLF 安全）；声明行只在围栏外计数，残留判定与解析器同观（raw、围栏
    盲）——节内任何表格行 / 域小节行都判未声明（fail-closed：声明「无」却留 delta
    表 = 静默丢 delta）。**全文须恰有一个「按域变更 delta」节**（多节时解析器只看
    首节，后续节里的真表会被静默忽略——零域已声明路径 fail-closed 拒认，A-N1）。
    对一切异常输入返回 False，不得抛（verify 调用点在 `except Exception: pass`
    内，抛异常会静默吞掉整段假收口检查）。
    """
    try:
        if affected or affects_global or not isinstance(req_text, str):
            return False
        if len(DELTA_HEADING_RE.findall(req_text)) != 1:
            return False
        span = _delta_section_span(req_text)
        if span is None:
            return False
        start, stop = span
        lines = req_text.splitlines()
        in_fence = False
        declared = False
        for line in lines[start + 1:stop]:
            if FENCE_LINE_RE.match(line):
                in_fence = not in_fence
            if _is_delta_table_row(line) or DOMAIN_SUB_RE.match(line):
                return False
            if not in_fence and NONE_DECL_RE.match(line.strip()):
                declared = True
        return declared
    except Exception:  # noqa: BLE001 —— 不抛契约
        return False


def parse_domain_deltas(req_text: str,
                        affected: list[str],
                        affects_global: bool) -> dict[str, list[dict]]:
    """解析「按域变更 delta」节。返回 {domain: [delta]}；形态违例 ⇒ DeltaParseError。

    三方闭包（提案 D2）：delta 域集合 == affected ∪ ({__global__} if 是) —— 不等由
    调用面归 `change_package_incomplete`（不 fail-closed）；本函数只管节内形态。
    before/after = 目标行整行内容（单元格 ` | ` 拼接、`\\|` 转义）；modify = 整行替换。
    批内重复目标 (类型, ID) ⇒ fail-closed（复评 A NF1：last-write-wins 丢 delta）。
    """
    findings: list[str] = []
    span = _delta_section_span(req_text)
    if span is None:
        raise DeltaParseError(["缺「按域变更 delta」节（已确认态必填，§12.6 建议结构第 5 节）"])
    lines = req_text.splitlines()
    start, stop = span
    deltas: dict[str, list[dict]] = {}
    seen_keys: set[tuple[str, str, str]] = set()
    i = start + 1
    while i < stop:
        sub = DOMAIN_SUB_RE.match(lines[i])
        if not sub:
            i += 1
            continue
        slug = sub.group("slug")
        sub_end = stop
        for j in range(i + 1, stop):
            if DOMAIN_SUB_RE.match(lines[j]):
                sub_end = j
                break
        span = find_table_span(lines, i + 1, sub_end, ("操作",))
        if span is None:
            findings.append(f"域 {slug} 小节无 delta 表（须含 操作/目标类型/目标 ID 表头）")
            i = sub_end
            continue
        second = find_table_span(lines, span[1], sub_end, ("操作",))
        if second:
            findings.append(
                f"域 {slug} 小节存在第二张 delta 表（复评 B-2 NF-D：静默忽略=丢 delta）"
                "——拆成独立小节或并入首表")
            i = sub_end
            continue
        header = split_row_cells(lines[span[0]])
        try:
            col = {name: k for k, name in enumerate(header)}
            ci_op, ci_type, ci_id = col["操作"], col["目标类型"], col["目标 ID"]
        except KeyError:
            findings.append(f"域 {slug} delta 表头缺 操作/目标类型/目标 ID 列")
            i = sub_end
            continue
        ci_before = col.get("变更前")
        ci_after = col.get("变更后")
        data_rows = 0
        for r in range(span[0] + 2, span[1]):
            line = lines[r]
            if not _is_delta_table_row(line):
                continue
            cells = split_row_cells(line)
            if all(not c for c in cells):
                continue
            data_rows += 1
            if ci_before is None or ci_after is None:
                findings.append(f"域 {slug} 声明缺变更前/后列但 delta 表有数据行（零 delta 须无数据行）")
                continue
            if len(cells) != len(header):  # 裸竖线未转义会裂出多余列 ⇒ fail-closed
                findings.append(f"域 {slug} 第 {r - span[0]} 行列数不足（{len(cells)} < {len(header)}）")
                continue
            op, ttype, tid = (cells[ci_op].strip(), cells[ci_type].strip(),
                              cells[ci_id].strip().strip("`"))
            if op not in OPS:
                findings.append(f"域 {slug} 操作越闭集：{op!r}（add/modify/retire）")
                continue
            if ttype not in TARGET_TYPES:
                findings.append(f"域 {slug} 目标类型越闭集：{ttype!r}（FN/RULE/AC/COPY）")
                continue
            if ttype == "COPY":
                if "#" not in tid:
                    findings.append(
                        f"域 {slug} COPY 目标 ID 须为复合锚 <FN-ID>#<场景>：{tid!r}")
                    continue
                fn_ref, scene = tid.split("#", 1)
                if FN_ID_RE.fullmatch(fn_ref.strip()) is None:
                    findings.append(f"域 {slug} COPY 复合锚 FN 段非法：{tid!r}")
                    continue
            elif tid not in ("__global__",) and TARGET_ID_RES.get(ttype) and \
                    TARGET_ID_RES[ttype].fullmatch(tid) is None:
                findings.append(f"域 {slug} 目标 ID 文法非法：{ttype} {tid!r}")
                continue
            key = (slug, ttype, tid)
            if key in seen_keys:
                findings.append(f"域 {slug} 批内重复目标 {ttype} {tid}（last-write-wins 禁止）")
                continue
            seen_keys.add(key)
            before_cells = split_row_cells(f"| {cells[ci_before]} |") if ci_before is not None and cells[ci_before] else []
            after_cells = split_row_cells(f"| {cells[ci_after]} |") if ci_after is not None and cells[ci_after] else []
            deltas.setdefault(slug, []).append({
                "op": op, "target_type": ttype, "target_id": tid,
                "before_cells": before_cells, "after_cells": after_cells,
            })
        if slug in deltas and slug != GLOBAL_KEY and slug not in affected:
            findings.append(f"域 {slug} 小节 ∉ affected_domains（须先补元数据）")
        i = sub_end
    if findings:
        raise DeltaParseError(findings)
    expected = set(affected) | ({GLOBAL_KEY} if affects_global else set())
    if set(deltas) - expected:
        raise DeltaParseError(
            [f"delta 域 {sorted(set(deltas) - expected)} 超出 affected_domains 声明"])
    return deltas


def closure_check(deltas: dict[str, list[dict]], affected: list[str],
                  affects_global: bool) -> list[str]:
    """三方闭包：delta 域集合 == affected ∪ ({__global__} if 是)。返回不等 findings。"""
    expected = set(affected) | ({GLOBAL_KEY} if affects_global else set())
    actual = {s for s, ds in deltas.items() if ds} | (set(deltas) & {GLOBAL_KEY})
    declared = set(deltas)
    findings = []
    if declared != expected:
        missing = sorted(expected - declared)
        extra = sorted(declared - expected)
        if missing:
            findings.append(f"affected_domains 缺 delta 小节：{missing}")
        if extra:
            findings.append(f"delta 小节超出声明域：{extra}")
    return findings


# ───────────────────── D1：快照登记（独立命令面）─────────────────────────────

def _snapshot_span(lines: list[str]) -> tuple[int, int] | None:
    """fact_snapshot 块 [键行, 终止行) —— 终止 = 下一个键行/首个 ATX 标题/EOF。"""
    key_re = re.compile(r"^\*\*([^*]+)\*\*[：:]")
    heading_re = re.compile(r"^#{1,6}\s")
    start = None
    for i, line in enumerate(lines):
        m = key_re.match(line)
        if m and m.group(1).strip() == "fact_snapshot":
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = key_re.match(lines[j])
        if m and m.group(1).strip() == "fact_snapshot":
            end = j
            break
        if key_re.match(lines[j]) or heading_re.match(lines[j]):
            end = j
            break
    return start, end


def build_snapshot_lines(root: Path, domains: list[str],
                         global_flag: bool) -> tuple[list[str], list[str]]:
    """构造快照块行：每域 `slug：路径 @ 短SHA sha256:...`；登记前置 = HEAD blob ⇔ 工作树哈希一致。"""
    from _support.workflow_plan import _requirements_base  # noqa: 延迟导入
    base = _requirements_base(Path(root))
    lines: list[str] = ["**fact_snapshot**：如下"]
    findings: list[str] = []
    try:
        facts = load_layout(Path(root)).facts
    except LayoutError as exc:
        return [], [f"布局不可读：{exc}"]
    conflicts = facts.conflicts()
    if conflicts:
        return [], conflicts
    targets: list[tuple[str, Path]] = [(s, facts.domain(s)) for s in domains]
    if global_flag:
        targets.append((GLOBAL_KEY, facts.global_file))
    for slug, path in targets:
        rel = path.relative_to(root).as_posix()
        if not path.is_file():
            findings.append(f"域 {slug} 事实文件不存在：{rel}（先建域文件或从 affected_domains 移除）")
            continue
        work = _file_sha256(path)
        head = _head_blob_sha256(Path(root), rel)
        if work is None or head is None or work != head:
            findings.append(
                f"域 {slug} 工作树内容 ≠ HEAD blob（{rel}）——先提交再登记（脏树登记会让漂移对照物失效）")
            continue
        short = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(root),
                               capture_output=True, text=True, timeout=10).stdout.strip()
        lines.append(f"{slug}：{rel} @ {short} sha256:{work}")
    return lines, findings


def refresh_snapshot_block(req_text: str, new_lines: list[str]) -> str:
    """替换/插入 fact_snapshot 块（原文行号映射，围栏不错位）。"""
    lines = req_text.splitlines()
    span = _snapshot_span(lines)
    if span:
        s, e = span
        out = lines[:s] + new_lines + lines[e:]
    else:
        key_re = re.compile(r"^\*\*([^*]+)\*\*[：:]")
        heading_re = re.compile(r"^#{1,6}\s")
        last_key, first_heading = -1, -1
        for i, line in enumerate(lines):
            if key_re.match(line):
                last_key = i
            if first_heading < 0 and heading_re.match(line) and i > 0:
                first_heading = i
        at = (last_key + 1) if last_key >= 0 else (
            first_heading if first_heading > 0 else len(lines))
        out = lines[:at] + new_lines + lines[at:]
    return "\n".join(out) + ("\n" if req_text.endswith("\n") else "")


def rebase_snapshot_line(req_text: str, slug: str, path: Path, root: Path) -> str:
    """D4 自动 rebase：只重锚**漂移域**的快照行（其余域行不动、不做 HEAD 检查——
    rebase 本义 = 证明非重叠后重锚到漂移后内容；初稿复用 build_snapshot_lines
    全量重验把无关域拽进冲突，测试咬出）。"""
    lines = req_text.splitlines()
    work = _file_sha256(path)
    rel = path.relative_to(Path(root).resolve()).as_posix()
    short = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(root),
                           capture_output=True, text=True, timeout=10).stdout.strip()
    new_line = f"{slug}：{rel} @ {short} sha256:{work}"
    span = _snapshot_span(lines)
    if span:
        s, e = span
        for i in range(s + 1, e):
            if lines[i].strip().startswith(f"{slug}："):
                lines[i] = new_line
                return "\n".join(lines) + ("\n" if req_text.endswith("\n") else "")
        lines.insert(e, new_line)
        return "\n".join(lines) + ("\n" if req_text.endswith("\n") else "")
    return refresh_snapshot_block(req_text, ["**fact_snapshot**：如下", new_line])


def register_fact_snapshot(root: Path, req_root: Path, *,
                           force: bool = False, check_only: bool = False) -> dict:
    """D1 登记命令本体：状态门 + 前置校验 + 块替换（幂等）。返回 {status, findings, diff}。"""
    from _support.workflow_plan import read_requirement_fields
    root = Path(root).resolve()
    doc = Path(req_root) / "requirement.md"
    if not doc.is_file() or doc.is_symlink():
        return {"status": "error", "findings": ["requirement.md 缺失或为 symlink"]}
    fields = read_requirement_fields(req_root)
    status = fields.get("状态")
    if status == "候选":
        return {"status": "rejected", "findings": ["候选态不登记快照（无意义）"]}
    if status not in ("已确认", "已拆"):
        return {"status": "rejected", "findings": [f"状态 {status!r} 不在 登记面（已确认/已拆）"]}
    affected = _parse_domain_list(fields.get("affected_domains"))
    global_flag = fields.get("affects_global_fact") == "是"
    if not affected and not global_flag:
        return {"status": "skipped", "findings": ["affected_domains 未声明，无登记对象"]}
    new_lines, findings = build_snapshot_lines(root, affected, global_flag)
    if findings:
        return {"status": "rejected", "findings": findings}
    current = doc.read_text(encoding="utf-8")
    span = _snapshot_span(current.splitlines())
    updated = refresh_snapshot_block(current, new_lines)
    diff = "" if span else "新建 fact_snapshot 块"
    if span and check_only:
        return {"status": "check", "findings": [], "diff": "块已存在；--check 仅预演"}
    if span and status == "已拆" and not force:
        return {"status": "rejected",
                "findings": ["已拆态刷新需 --force（防静默再基线化漂移内容，漂移门失效）"]}
    if check_only:
        return {"status": "check", "findings": [], "diff": diff}
    rel = doc.relative_to(root).as_posix()
    writeback = _WritebackFiles()
    try:
        # 首次登记也保护索引独有的版本，不能等暂存失败后才开始比对前像。
        rows = _index_entries(root, [rel]).get(rel, [])
        if rows and any(entry.stage != "0" for entry in rows):
            return {"status": "error", "findings": [f"暂存目标存在索引冲突：{rel}"]}
        if (rows or _head_blob_sha256(root, rel)) and not _index_content_matches(
                root, rel, rows, doc.read_bytes()):
            return {"status": "error", "findings": [f"工作区与索引不一致（未暂存或独立暂存修改）：{rel}"]}
        writeback.write(doc, updated)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "error", "findings": [str(exc)]}
    except KeyboardInterrupt:
        writeback.rollback()
        raise
    try:
        _stage_with_retry(root, req_root, "snapshot", writeback, [rel])
    except RuntimeError as exc:
        return {"status": "error", "findings": [str(exc)]}
    return {"status": "registered", "findings": [], "diff": diff}


# ───────────────────── D5：attempt 台账（落点根，按需求寻址）─────────────────────────

def _attempts_path(req_root: Path) -> Path:
    return Path(req_root) / ATTEMPTS_FILE


def attempts_load(req_root: Path) -> list[dict]:
    path = _attempts_path(req_root)
    if not path.is_file():
        return []
    rows: list[dict] = []
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rows.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return rows


def attempts_append(req_root: Path, row: dict) -> None:
    path = _attempts_path(req_root)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def current_attempt(req_root: Path) -> dict | None:
    rows = [r for r in attempts_load(req_root)
            if not r.get("superseded_by") and not r.get("stage_retry")]
    return rows[-1] if rows else None


def _pending_stage_retry(req_dir: Path, operation: str) -> dict | None:
    retry = next((row for row in reversed(attempts_load(req_dir))
                  if row.get("stage_retry") == operation), {})
    return retry if retry.get("pending") else None


def _stage_with_retry(root: Path, req_dir: Path, operation: str, writeback: _WritebackFiles,
                      rels: list[str], *, merge_files: list[str] | None = None) -> None:
    """登记暂存失败时的工作区和索引前像，保护重试之间的人工改动。"""
    merge_files = merge_files or []
    previous = _pending_stage_retry(req_dir, operation)
    preimages = {(path.relative_to(root).as_posix()): before
                 for path, (before, _) in writeback.changes.items()
                 if path.relative_to(root).as_posix() not in merge_files}
    try:
        writeback.stage(root, rels, merge_files=merge_files, verify_flags=operation == "closeout",
                        retry=previous)
    except (RuntimeError, KeyboardInterrupt) as exc:
        known = (previous or {}).get("preimages", {})
        new_paths = preimages.keys() - known.keys()
        if previous is None or new_paths:
            pending = {**known, **{rel: _sha256(preimages[rel]) if preimages[rel] is not None else None
                                  for rel in sorted(new_paths)}}
            index_preimages = dict((previous or {}).get("index_preimages", {}))
            if writeback.index_before is not None:
                for rel in sorted(new_paths):
                    index_preimages[rel] = [list(entry) for entry in writeback.index_before.get(rel, [])]
            try:
                attempts_append(req_dir, {"stage_retry": operation, "pending": True,
                                          "preimages": pending, "index_preimages": index_preimages})
            except OSError as log_error:
                if not isinstance(exc, KeyboardInterrupt):
                    raise RuntimeError(f"{exc}；暂存重试记录写入失败：{log_error}") from exc
        raise
    if previous is not None:
        try:
            attempts_append(req_dir, {"stage_retry": operation, "pending": False})
        except OSError as exc:
            raise RuntimeError(f"暂存成功，重试记录未能更新：{exc}") from exc


def attempt_written_files(root: Path, req_root_rel: str) -> set[str]:
    """当前（未 superseded）attempt 的 written_files 相对路径集——NB1：并入新鲜度门 allowed_extra。"""
    root = Path(root).resolve()
    try:
        from _support.workflow_finish import normalize_requirement_ref, resolve_requirement_root
        rel = normalize_requirement_ref(root, req_root_rel)
        req_dir = resolve_requirement_root(root, rel)
    except Exception:  # noqa: BLE001 —— 布局异常视为无 attempt
        return set()
    if req_dir is None:
        return set()
    attempt = current_attempt(req_dir)
    if not attempt:
        return set()
    out: set[str] = set()
    for domain in (attempt.get("domains") or {}).values():
        for f in domain.get("written_files") or []:
            out.add(str(f))
    for f in attempt.get("merged_files") or []:
        out.add(str(f))
    return out


_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def attempt_written_file_hashes(root: Path, req_root_rel: str) -> dict[str, str]:
    """当前（未 superseded）attempt 中已 applied 域的逐文件写回后 sha256（#179）。

    仅收 `status == "applied"` 且值为 64 位小写 hex；同一相对路径跨域哈希冲突时剔除（fail-closed）。
    """
    root = Path(root).resolve()
    try:
        from _support.workflow_finish import normalize_requirement_ref, resolve_requirement_root
        rel = normalize_requirement_ref(root, req_root_rel)
        req_dir = resolve_requirement_root(root, rel)
    except Exception:  # noqa: BLE001 —— 布局异常视为无受控写回哈希
        return {}
    if req_dir is None:
        return {}
    attempt = current_attempt(req_dir)
    if not attempt:
        return {}
    hashes: dict[str, str] = {}
    conflicts: set[str] = set()
    for domain in (attempt.get("domains") or {}).values():
        if not isinstance(domain, dict) or domain.get("status") != "applied":
            continue
        raw = domain.get("written_files_sha256")
        if not isinstance(raw, dict):
            continue
        for f_rel, digest in raw.items():
            if not isinstance(f_rel, str) or not f_rel or not isinstance(digest, str):
                continue
            if not _HEX64_RE.fullmatch(digest):
                conflicts.add(f_rel)
                continue
            prev = hashes.get(f_rel)
            if prev is not None and prev != digest:
                conflicts.add(f_rel)
                continue
            hashes[f_rel] = digest
    for f_rel in conflicts:
        hashes.pop(f_rel, None)
    return hashes


# ───────────────────── D7：增量收口核验与并入 base（一份需求一份唯一事实）─────────────────
# 项目底线（2026-12-24 维护者定案；RFC-20261228-01 r2 修正实现）：
# 外层 `requirements/<base>/requirement.md` + `items.md` 是需求的唯一最新事实，
# `changes/<CHG-id>/` 是不可变历史/在途 delta；变更收口不再自动追加 `## 变更 <CHG-id>`，
# 改为核验重写后的 base 携带来源 marker（兼容裸 marker 与 sha256: 绑定）、items 与 AC 覆盖。

MERGED_CHANGE_MARKER_RE = re.compile(
    r"<!--\s*atlas:merged-change:(?P<id>[^\s>-]+(?:-[^\s>-]+)*)"
    r"(?:\s+sha256:(?P<sha>[0-9a-f]{64}))?\s*-->"
)
_AC_BOUNDARY_RE = re.compile(rf"(?<![A-Z0-9-]){AC_ID_RE.pattern}(?![A-Z0-9-])")
_CHANGE_STATUS_LINE_RE = re.compile(r"^\*\*状态\*\*[：:].*$")
_DELTA_HEADING_RE = re.compile(r"^#{1,6}\s+.*按域变更.*delta.*$", re.IGNORECASE)


def merged_change_marker(change_id: str, source_sha256: str | None = None) -> str:
    if source_sha256:
        return f"<!-- atlas:merged-change:{change_id} sha256:{source_sha256} -->"
    return f"<!-- atlas:merged-change:{change_id} -->"


def _strip_fences_preserve_lines(text: str) -> str:
    """把围栏代码块内部行替换为空行，保留行号对齐。"""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else line)
    return "\n".join(out)


def extract_merged_change_markers(text: str, change_id: str) -> dict:
    """单源解析 `base/requirement.md` 中目标 `<CHG-id>` 的合并 marker（剥围栏）。"""
    from _support.workflow_plan import strip_fences
    cleaned = strip_fences(text)
    any_re = re.compile(
        rf"<!--\s*atlas:merged-change:{re.escape(change_id)}(?:(?=\s)|(?=-->))[^\n]*?-->"
    )
    raw_hits = [m.group(0) for m in any_re.finditer(cleaned)]
    valid: list[re.Match[str]] = []
    malformed = False
    for hit in raw_hits:
        match = MERGED_CHANGE_MARKER_RE.fullmatch(hit)
        if not match or match.group("id") != change_id:
            malformed = True
            continue
        valid.append(match)
    if malformed:
        return {"count": len(valid), "bare": False, "sha256": None,
                "malformed": True, "conflict": False}
    if len(valid) > 1:
        return {"count": len(valid), "bare": False, "sha256": None,
                "malformed": False, "conflict": True}
    if not valid:
        return {"count": 0, "bare": False, "sha256": None,
                "malformed": False, "conflict": False}
    sha = valid[0].group("sha")
    return {"count": 1, "bare": sha is None, "sha256": sha,
            "malformed": False, "conflict": False}


_BACKFLOW_SECTION_RE = re.compile(r"^##\s+[^\n]*(?:变更记录|修订记录)[^\n]*$")
_AUTO_BACKFLOW_HEADING_RE = re.compile(r"^##\s+变更记录\s*$")
_AUTO_BACKFLOW_HEADER_LINE = "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |"
_AUTO_BACKFLOW_SEP_LINE = "|---|---|---|---|---|"
_BACKFLOW_TABLE_ROW_RE = re.compile(
    r"^\|\s*[^|]+\|\s*\d{4}-\d{2}-\d{2}\s*\|\s*[^|]+(?:缺陷|需求变更)回推（[^）]*）\s*\|[^|]*\|[^|]*\|\s*$"
)


def _normalize_change_doc_for_sha(text: str) -> str:
    """统一 LF，并剥离机器收口门会原地改写的 `**状态**` 行、`**fact_snapshot**` 块及回推自动表格行。"""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    masked = _strip_fences_preserve_lines(normalized).split("\n")
    remove: set[int] = set()
    for idx, mline in enumerate(masked):
        if _CHANGE_STATUS_LINE_RE.match(mline.strip()):
            remove.add(idx)
    while True:
        # 逐块剔除 fact_snapshot（含重复块兜底），始终对齐围栏掩码
        cur_masked = ["" if i in remove else masked[i] for i in range(len(masked))]
        span = _snapshot_span(cur_masked)
        if span is None:
            break
        remove.update(range(span[0], span[1]))
    # 仅剥离围栏外变更/修订记录节内由 _bump_version_and_change 自动追加的固定格式回推表格行；
    # 若严格字面量 `## 变更记录` 节去掉回推行与空行后仅剩自动新建表头两行，则连新建空节一并剥离。
    idx = 0
    while idx < len(masked):
        heading = masked[idx]
        if idx not in remove and _BACKFLOW_SECTION_RE.match(heading):
            end = idx + 1
            while end < len(masked) and not re.match(r"^##\s", masked[end]):
                end += 1
            row_removes = {
                j for j in range(idx + 1, end)
                if j not in remove and _BACKFLOW_TABLE_ROW_RE.match(masked[j].strip())
            }
            if row_removes:
                remove.update(row_removes)
                if _AUTO_BACKFLOW_HEADING_RE.match(heading):
                    remaining = [
                        (j, masked[j].strip()) for j in range(idx + 1, end)
                        if j not in remove and masked[j].strip()
                    ]
                    if ([t for _, t in remaining] == [_AUTO_BACKFLOW_HEADER_LINE, _AUTO_BACKFLOW_SEP_LINE]):
                        remove.add(idx)
                        remove.update(j for j, _ in remaining)
                        # 同时剥离自动新建节时插入的前置空行及节内空行
                        for j in range(idx + 1, end):
                            if j not in remove and not masked[j].strip():
                                remove.add(j)
                        prev = idx - 1
                        while prev >= 0 and prev not in remove and not masked[prev].strip():
                            remove.add(prev)
                            prev -= 1
            idx = end
            continue
        idx += 1
    kept = [line for idx, line in enumerate(lines) if idx not in remove]
    return "\n".join(kept)


def change_doc_sha256(change_doc: Path) -> str:
    """计算变更确认稿 `requirement.md` 规范化 SHA-256（缺失/symlink/坏 UTF-8 均 fail-closed）。"""
    path = Path(change_doc)
    if path.is_symlink():
        raise ValueError(f"变更确认稿不得为 symlink：{path}")
    if not path.is_file():
        raise ValueError(f"变更确认稿缺失：{path}")
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"变更确认稿 UTF-8 解码失败：{path}（{exc}）") from exc
    return hashlib.sha256(_normalize_change_doc_for_sha(text).encode("utf-8")).hexdigest()


def _extract_ac_ids(text: str) -> set[str]:
    return set(_AC_BOUNDARY_RE.findall(text))


def _delta_section_lines(masked_lines: list[str]) -> tuple[int, int] | None:
    """定位围栏外 `按域变更 delta` 节 [标题行, 下一同级/更高级标题或 EOF)。"""
    for idx, line in enumerate(masked_lines):
        m = re.match(r"^(#{1,6})\s+", line)
        if m and _DELTA_HEADING_RE.match(line):
            level = len(m.group(1))
            end = len(masked_lines)
            for j in range(idx + 1, len(masked_lines)):
                m2 = re.match(r"^(#{1,6})\s+", masked_lines[j])
                if m2 and len(m2.group(1)) <= level:
                    end = j
                    break
            return idx, end
    return None


def _required_change_acs(change_text: str, added_item_lines: list[str]) -> set[str]:
    """提取变更节点要求出现在重写后 base（requirement.md 或 items.md）中的 AC ID。"""
    from _support.workflow_plan import read_requirement_fields
    normalized = change_text.replace("\r\n", "\n").replace("\r", "\n")
    masked = _strip_fences_preserve_lines(normalized)
    masked_lines = masked.split("\n")
    delta_span = _delta_section_span(masked)

    retired_or_replaced: set[str] = set()
    required_from_add: set[str] = set()
    required_from_delta: set[str] = set()

    if delta_span is not None:
        d_start, d_stop = delta_span
        delta_text = "\n".join(masked_lines[d_start:d_stop])
        parsed_domains: dict[str, list[dict]] | None = None
        try:
            # 提取小节声明的域集合，使 parse_domain_deltas 复用单源表格解析而不误拒域外小节
            found_domains = [m.group("slug") for m in DOMAIN_SUB_RE.finditer(delta_text)]
            affects_global = GLOBAL_KEY in found_domains
            affected = [d for d in found_domains if d != GLOBAL_KEY]
            parsed_domains = parse_domain_deltas(delta_text, affected, affects_global)
        except DeltaParseError:
            parsed_domains = None
        if parsed_domains is not None:
            for _slug, rows in parsed_domains.items():
                for row in rows:
                    op = (row.get("op") or "").strip().lower()
                    target_type = (row.get("target_type") or "").strip().upper()
                    target_id = (row.get("target_id") or "").strip()
                    before_text = " ".join(str(c) for c in (row.get("before_cells") or []))
                    after_text = " ".join(str(c) for c in (row.get("after_cells") or []))
                    before_acs = _extract_ac_ids(before_text)
                    after_acs = _extract_ac_ids(after_text)
                    target_acs = _extract_ac_ids(target_id) if target_type == "AC" else set()
                    if op == "retire":
                        retired_or_replaced.update(target_acs | before_acs)
                    elif op == "modify":
                        retired_or_replaced.update(before_acs - after_acs)
                        required_from_delta.update(target_acs | after_acs)
                    elif op == "add":
                        required_from_add.update(target_acs | after_acs)
                        required_from_delta.update(target_acs | after_acs)
        else:
            # 降级：解析表格各行（跳过 retire 行的目标与变更前）
            for line in masked_lines[d_start:d_stop]:
                if not line.lstrip().startswith("|"):
                    continue
                cells = split_row_cells(line)
                if len(cells) >= 5:
                    op = cells[0].strip().lower()
                    target_type = cells[1].strip().upper()
                    target_id = cells[2].strip().strip("`")
                    before_acs = _extract_ac_ids(cells[3])
                    after_acs = _extract_ac_ids(cells[4])
                    target_acs = _extract_ac_ids(target_id) if target_type == "AC" else set()
                    if op == "retire":
                        retired_or_replaced.update(target_acs | before_acs)
                    elif op == "modify":
                        retired_or_replaced.update(before_acs - after_acs)
                        required_from_delta.update(target_acs | after_acs)
                    elif op == "add":
                        required_from_add.update(target_acs | after_acs)
                        required_from_delta.update(target_acs | after_acs)
        non_delta_lines = masked_lines[:d_start] + masked_lines[d_stop:]
    else:
        non_delta_lines = masked_lines

    _ = read_requirement_fields
    required_from_body = _extract_ac_ids("\n".join(non_delta_lines))
    required_from_items = _extract_ac_ids("\n".join(added_item_lines))
    return (required_from_delta | required_from_body | required_from_items) - (
        retired_or_replaced - required_from_add
    )


def _items_rows_from_text(text: str) -> list[list[str]]:
    lines = text.splitlines()
    span = find_table_span(lines, 0, len(lines), ("ID",))
    if span is None:
        return []
    start = span[0] + 1
    if start < span[1] and re.match(r"^\|[\s\-:|]+\|\s*$", lines[start]):
        start += 1
    rows: list[list[str]] = []
    for line in lines[start:span[1]]:
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row_cells(line)
        if cells and cells[0].strip():
            rows.append(cells)
    return rows


def _merge_items_text(base_text: str, change_text: str) -> tuple[str, list[str]]:
    """把变更节点 items.md 的新增条目原样并入 base items.md；返回 (新文本, 新增 ID)。

    fail-closed：变更节点有 table 但 base 无表 / 缺表头、或同 ID 行内容不同 ⇒ ValueError
    （变更节点 items 只允许新增条目，既有条目的改写请走人工/新建条目 ID）。
    """
    change_lines = change_text.splitlines()
    change_span = find_table_span(change_lines, 0, len(change_lines), ("ID",))
    if change_span is None:
        if any(line.lstrip().startswith("|") for line in change_lines):
            raise ValueError("变更节点 items.md 缺 ID 表头，无法并入 base")
        return base_text, []
    c_start = change_span[0] + 1
    if c_start < change_span[1] and re.match(r"^\|[\s\-:|]+\|\s*$", change_lines[c_start]):
        c_start += 1
    change_rows: list[tuple[str, list[str], str]] = []
    for line in change_lines[c_start:change_span[1]]:
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row_cells(line)
        if not cells or not cells[0].strip():
            continue
        change_rows.append((cells[0].strip(), [c.strip() for c in cells], line.strip()))
    if not change_rows:
        return base_text, []
    lines = base_text.splitlines()
    span = find_table_span(lines, 0, len(lines), ("ID",))
    if span is None:
        raise ValueError("base items.md 缺 ID 表头，无法并入变更条目；请先修复 base items.md")
    base_cols = len(split_row_cells(lines[span[0]].strip()))
    change_cols = len(split_row_cells(change_lines[change_span[0]].strip()))
    if change_cols != base_cols:
        raise ValueError(f"变更节点 items.md 列数 {change_cols} ≠ base items.md 列数 {base_cols}")
    for _item_id, norm, _raw in change_rows:
        if len(norm) != base_cols:
            raise ValueError(f"条目 {_item_id} 列数 {len(norm)} ≠ base items.md 列数 {base_cols}")
    start = span[0] + 1
    if start < span[1] and re.match(r"^\|[\s\-:|]+\|\s*$", lines[start]):
        start += 1
    base_rows: dict[str, list[str]] = {}
    for row in _items_rows_from_text(base_text):
        if row and row[0].strip():
            base_rows[row[0].strip()] = [c.strip() for c in row]
    added: list[str] = []
    insert_lines: list[str] = []
    for item_id, norm, raw in change_rows:
        existing = base_rows.get(item_id)
        if existing is not None:
            if existing != norm:
                raise ValueError(
                    f"条目 {item_id} 在 base 与变更节点内容不同；变更节点 items 只允许新增条目"
                    "（既有条目改写请人工处理或改用新条目 ID）")
            continue
        base_rows[item_id] = norm
        added.append(item_id)
        insert_lines.append(raw)
    if not added:
        return base_text, []
    lines[span[1]:span[1]] = insert_lines
    new_text = "\n".join(lines)
    total = len(_items_rows_from_text(new_text))
    if re.search(r"^条目总数[：:]\s*\d+", new_text, re.M):
        new_text = re.sub(r"^条目总数[：:]\s*\d+.*$", f"条目总数：{total}",
                          new_text, count=1, flags=re.M)
    else:
        new_text = new_text.rstrip("\n") + f"\n\n条目总数：{total}\n"
    if not new_text.endswith("\n"):
        new_text += "\n"
    return new_text, added


def _change_heading_present(text: str, change_id: str) -> bool:
    from _support.workflow_plan import strip_fences
    return re.search(rf"^#{{2,6}}\s+变更\s+{re.escape(change_id)}\b",
                     strip_fences(text), re.M) is not None


def _rel_or_posix(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def verify_change_merged_into_base(root: Path, base_dir: Path, change_dir: Path, *,
                                   base_text: str | None = None,
                                   base_items_text: str | None = None,
                                   allow_legacy_heading: bool = False) -> dict:
    """纯只读核验：确认 `change_dir` 已通过语义重写并入 `base_dir`（RFC-20261228-01 r2）。

    零写盘、零 git-stage 副作用，供收口预检、`merge_change_into_base` 与 solution `close` 复用。
    """
    from _support.workflow_plan import read_requirement_fields, strip_fences
    root = Path(root).resolve()
    raw_change = Path(change_dir)
    if raw_change.is_symlink():
        raise ValueError(f"变更节点不得为 symlink：{raw_change}")
    change_dir = raw_change.resolve()
    base = Path(base_dir).resolve()
    try:
        rel_parts = base.relative_to(root).parts
    except ValueError:
        rel_parts = base.parts
    if "archive" in rel_parts:
        raise ValueError("归档 base 只读：拒绝并入需求事实")
    base_doc = base / "requirement.md"
    base_items = base / "items.md"
    change_doc = change_dir / "requirement.md"
    change_items = change_dir / "items.md"
    if not base_doc.is_file() or base_doc.is_symlink():
        raise ValueError(f"base 需求事实缺失：{base_doc}")
    if base_items.is_symlink():
        raise ValueError(f"base items.md 不得为 symlink：{base_items}")
    if change_items.is_symlink():
        raise ValueError(f"变更 items.md 不得为 symlink：{change_items}")
    source_sha = change_doc_sha256(change_doc)
    expected = merged_change_marker(change_dir.name, source_sha)
    source_rel = _rel_or_posix(root, change_doc)
    diag: dict = {
        "status": "ok",
        "code": "",
        "source_path": source_rel,
        "source_sha256": source_sha,
        "expected_marker": expected,
        "pending_items": [],
        "missing_acs": [],
        "warnings": [],
        "manual_detected": False,
        "marker_info": {},
    }
    if base_text is None:
        base_text = base_doc.read_bytes().decode("utf-8", errors="strict")
    change_text = change_doc.read_bytes().decode("utf-8", errors="strict")
    # 预演 items.md 合并（内存态）
    added_items: list[str] = []
    added_item_lines: list[str] = []
    base_items_exists = base_items.is_file() and not base_items.is_symlink()
    old_items_str = (base_items_text if base_items_text is not None
                     else (base_items.read_text(encoding="utf-8") if base_items_exists else ""))
    new_items_str = old_items_str
    if change_items.is_file():
        change_items_text = change_items.read_text(encoding="utf-8")
        new_items_str, added_items = _merge_items_text(old_items_str, change_items_text)
        added_item_lines = [
            " | ".join(row) for row in _items_rows_from_text(change_items_text)
            if row and row[0].strip() in set(added_items)
        ]
    diag["pending_items"] = list(added_items)
    # 预先算 AC 缺失（用于报错指引）
    required_acs = _required_change_acs(change_text, added_item_lines)
    haystack_acs = _extract_ac_ids(strip_fences(base_text) + "\n" + new_items_str)
    missing_acs = sorted(required_acs - haystack_acs)
    diag["missing_acs"] = missing_acs

    marker_info = extract_merged_change_markers(base_text, change_dir.name)
    diag["marker_info"] = marker_info
    heading_hit = _change_heading_present(base_text, change_dir.name)

    if marker_info["malformed"]:
        diag["status"] = "conflict"
        diag["code"] = "base_merge_marker_malformed"
        return diag
    if marker_info["conflict"]:
        diag["status"] = "conflict"
        diag["code"] = "base_merge_marker_conflict"
        return diag
    if marker_info["count"] == 0:
        if allow_legacy_heading and heading_hit:
            diag["manual_detected"] = True
            diag["warnings"].append(
                f"{change_dir.name} 命中存量手工变更节，已仅补裸 marker；建议将该历史变更节语义重写为通顺最新事实"
            )
        else:
            diag["status"] = "conflict"
            diag["code"] = "base_rewrite_required"
            return diag
    elif marker_info["sha256"] is not None and marker_info["sha256"] != source_sha:
        diag["status"] = "conflict"
        diag["code"] = "base_merge_source_stale"
        return diag

    if missing_acs:
        diag["status"] = "conflict"
        diag["code"] = "base_merge_ac_missing"
        return diag

    if marker_info["count"] == 1 and heading_hit:
        diag["warnings"].append(
            f"base/requirement.md 仍含 `## 变更 {change_dir.name}` 标题；建议将该变更节语义重写为通顺最新事实"
        )
    # 避免误调用非变更节点
    _ = read_requirement_fields
    return diag


def _format_merge_conflict_message(change_id: str, diag: dict) -> str:
    code = diag.get("code") or "base_rewrite_required"
    bare_marker = merged_change_marker(change_id)
    if code == "base_rewrite_required":
        parts = [
            f"变更 {change_id} 尚未语义重写并入 base/requirement.md（{code}）",
            f"源稿：{diag.get('source_path')}",
            f"请在重写后的 base/requirement.md 末尾写入：{bare_marker}"
            f"（亦兼容带 sha256 的 {diag.get('expected_marker')}；自动回推表格行不触发 sha256 漂移）",
        ]
        if diag.get("pending_items"):
            parts.append("待并入条目：" + "、".join(diag["pending_items"]))
        if diag.get("missing_acs"):
            parts.append("尚未出现在 base 的 AC：" + "、".join(diag["missing_acs"]))
        return "；".join(parts)
    if code == "base_merge_source_stale":
        return (
            f"变更 {change_id} 来源哈希已漂移（{code}）：源稿 {diag.get('source_path')} "
            f"在重写 base 后被修改；请复核重写并更新 marker 为 {diag.get('expected_marker')}"
            f"（或改用裸 marker {bare_marker}）"
        )
    if code == "base_merge_ac_missing":
        return (
            f"变更 {change_id} 重写稿缺少 AC 覆盖（{code}）："
            + "、".join(diag.get("missing_acs") or [])
        )
    if code == "base_merge_marker_conflict":
        return f"变更 {change_id} 在 base/requirement.md 存在多个重复合并 marker（{code}），请只保留一个"
    if code == "base_merge_marker_malformed":
        return (
            f"变更 {change_id} 在 base/requirement.md 的合并 marker 格式非法（{code}），"
            f"期望：{diag.get('expected_marker')}"
        )
    return f"变更 {change_id} 并入 base 核验失败（{code}）"


def _append_bare_marker_preserving_eol(text: str, marker: str) -> str:
    eol = "\r\n" if "\r\n" in text else "\n"
    stripped = text.rstrip("\r\n")
    return f"{stripped}{eol}{eol}{marker}{eol}"


def merge_change_into_base(root: Path, change_dir: Path, *,
                           writeback: _WritebackFiles | None = None,
                           allow_legacy_heading: bool = False) -> dict:
    """核验并同步需求变更到所属 base（RFC-20261228-01 r2）：不再自动追加 `## 变更 <CHG-id>`。

    返回 `status`（`ok`/`conflict`）、`verified`、`merged`（本次是否实际写盘）、
    `files`、`owned_files` 与结构化诊断字段。
    """
    from _support.workflow_plan import (read_requirement_fields,
                                        requirement_lineage_base)
    root = Path(root).resolve()
    raw_change_dir = Path(change_dir)
    if raw_change_dir.is_symlink():
        raise ValueError(f"变更节点不得为 symlink：{raw_change_dir}")
    change_dir = raw_change_dir.resolve()
    result: dict = {
        "change_id": change_dir.name, "status": "ok", "code": "",
        "merged": False, "verified": False, "files": [],
        "added_items": [], "owned_files": [], "manual_detected": False,
        "warnings": [],
    }
    base = requirement_lineage_base(change_dir)
    if base == change_dir or change_dir.parent.name != "changes":
        return result
    fields = read_requirement_fields(change_dir)
    if fields.get("类型") != "需求变更":
        return result
    base_doc = base / "requirement.md"
    base_items = base / "items.md"
    change_items = change_dir / "items.md"
    diag = verify_change_merged_into_base(
        root, base, change_dir, allow_legacy_heading=allow_legacy_heading)
    for k in ("status", "code", "source_path", "source_sha256", "expected_marker",
              "pending_items", "missing_acs", "warnings", "manual_detected"):
        result[k] = diag[k]
    if diag["status"] != "ok":
        return result

    base_raw = base_doc.read_bytes().decode("utf-8", errors="strict")
    doc_changed = False
    new_doc = base_raw
    if diag["manual_detected"]:
        # 存量已收口手工节回填：只补裸 marker，保留原 CRLF/LF
        new_doc = _append_bare_marker_preserving_eol(base_raw, merged_change_marker(change_dir.name))
        doc_changed = True

    old_items_text: str | None = None
    new_items_text: str | None = None
    added: list[str] = []
    base_items_exists = base_items.is_file() and not base_items.is_symlink()
    if change_items.is_file():
        change_items_text = change_items.read_text(encoding="utf-8")
        old_items_text = base_items.read_text(encoding="utf-8") if base_items_exists else ""
        new_items_text, added = _merge_items_text(old_items_text, change_items_text)
    items_changed = bool(new_items_text is not None and old_items_text is not None
                         and new_items_text != old_items_text and added)
    result["verified"] = True
    if not doc_changed and not items_changed:
        result["owned_files"].append(base_doc.relative_to(root).as_posix())
        if base_items_exists and change_items.is_file():
            result["owned_files"].append(base_items.relative_to(root).as_posix())
        return result
    child_writes = _WritebackFiles()
    try:
        if doc_changed:
            child_writes.write(base_doc, new_doc)
            result["merged"] = True
            result["files"].append(base_doc.relative_to(root).as_posix())
        if items_changed and new_items_text is not None and old_items_text is not None:
            child_writes.write(base_items, new_items_text)
            result["added_items"] = added
            result["merged"] = True
            result["files"].append(base_items.relative_to(root).as_posix())
        if writeback is not None:
            writeback.include(child_writes)
    except (Exception, KeyboardInterrupt) as exc:
        errors = child_writes.rollback()
        if errors and not isinstance(exc, KeyboardInterrupt):
            raise RuntimeError("；".join([str(exc), *errors])) from exc
        raise
    result["owned_files"].append(base_doc.relative_to(root).as_posix())
    if items_changed or (base_items_exists and change_items.is_file()):
        result["owned_files"].append(base_items.relative_to(root).as_posix())
    return result


def sync_closed_changes_into_base(root: Path, base_dir: Path, *,
                                  writeback: _WritebackFiles | None = None) -> dict:
    """同步 base 下所有已收口变更节点（幂等；逐子隔离，冲突与失败累计 errors）。"""
    from _support.workflow_plan import read_requirement_fields
    root = Path(root).resolve()
    base = Path(base_dir).resolve()
    result: dict = {"merged": [], "files": [], "added_items": [], "owned_changes": {},
                    "errors": [], "warnings": []}
    changes_dir = base / "changes"
    if not changes_dir.is_dir() or changes_dir.is_symlink():
        return result
    for child in sorted(changes_dir.iterdir()):
        if not child.is_dir() or child.is_symlink():
            continue
        try:
            fields = read_requirement_fields(child)
            if fields.get("类型") != "需求变更" or fields.get("状态") != "已收口":
                continue
            merged = merge_change_into_base(
                root, child, writeback=writeback, allow_legacy_heading=True)
        except KeyboardInterrupt:
            if writeback is not None:
                writeback.rollback()
            raise
        except Exception as exc:  # noqa: BLE001 —— 逐子隔离：一个坏节点不连坐整批
            result["errors"].append(f"{child.name}: {exc}")
            continue
        if merged.get("warnings"):
            result["warnings"].extend(merged["warnings"])
        if merged.get("status") == "conflict":
            result["errors"].append(_format_merge_conflict_message(child.name, merged))
            continue
        if merged.get("merged"):
            result["merged"].append(child.name)
        result["files"].extend(merged.get("files") or [])
        result["added_items"].extend(merged.get("added_items") or [])
        if merged["owned_files"]:
            result["owned_changes"][child.name] = merged["owned_files"]
    return result


def _indexed_merge_changes(root: Path, base: Path, change_ids: list[str]) -> set[str]:
    if not change_ids:
        return set()
    doc_rel, items_rel = [(base / name).relative_to(root).as_posix()
                          for name in ("requirement.md", "items.md")]
    entries = _index_entries(root, [doc_rel, items_rel])

    def read_index(rel: str) -> str:
        indexed = entries.get(rel, [])
        if len(indexed) != 1 or indexed[0].stage != "0":
            return ""
        proc = subprocess.run(["git", "cat-file", "blob", indexed[0].oid], cwd=root,
                              capture_output=True, timeout=15, check=True)
        return proc.stdout.decode("utf-8")

    doc = read_index(doc_rel)
    marked: list[str] = []
    for change_id in change_ids:
        info = extract_merged_change_markers(doc, change_id)
        if info["malformed"] or info["conflict"] or info["count"] != 1:
            continue
        if info["sha256"] is not None:
            try:
                cur_sha = change_doc_sha256(base / "changes" / change_id / "requirement.md")
            except (OSError, ValueError):
                continue
            if info["sha256"] != cur_sha:
                continue
        marked.append(change_id)
    items = None
    work_items = None
    complete = set()
    for change_id in marked:
        child_items = base / "changes" / change_id / "items.md"
        if child_items.is_file():
            try:
                if items is None:
                    items = read_index(items_rel)
                    work_items = (base / "items.md").read_text(encoding="utf-8")
                child_text = child_items.read_text(encoding="utf-8")
                _, missing = _merge_items_text(items, child_text)
                _, work_missing = _merge_items_text(work_items, child_text)
            except (OSError, ValueError):
                continue
            if missing or work_missing:
                continue
        complete.add(change_id)
    return complete


def _merge_record_plan(root: Path, base: Path, record_dir: Path, files: list[str],
                       merged: list[str], owned: dict[str, list[str]]) -> tuple[list[str], list[str], list[str]]:
    """实际写入须暂存，已存在的合并须有逐变更索引证据。"""
    recorded = {change_id for row in attempts_load(record_dir)
                for change_id in row.get("merged_change_ids") or []}
    indexed = _indexed_merge_changes(root, base, list(owned))
    stage_files = list(files)
    record_files = list(files)
    change_ids = []
    for change_id, owned_files in owned.items():
        if change_id in merged or change_id not in indexed:
            stage_files.extend(owned_files)
        elif change_id in recorded:
            continue
        record_files.extend(owned_files)
        change_ids.append(change_id)
    return list(dict.fromkeys(stage_files)), list(dict.fromkeys(record_files)), change_ids


def closed_changes_merge_status(root: Path, base_dir: Path) -> list[dict]:
    """只读：base 下 changes/ 需求变更节点三态（待并入 / 已并入 / 在途）。

    `pending` = 已收口但工作区与索引尚未都包含合并；`merged` = 两侧均含正文与条目；
    `open` = 未收口。零写盘。
    """
    root = Path(root).resolve()
    base = Path(base_dir).resolve()
    from _support.workflow_plan import read_requirement_fields
    doc = base / "requirement.md"
    base_text = doc.read_text(encoding="utf-8", errors="replace") if doc.is_file() else ""
    out: list[dict] = []
    changes_dir = base / "changes"
    if not changes_dir.is_dir() or changes_dir.is_symlink():
        return out
    for child in sorted(changes_dir.iterdir()):
        if not child.is_dir() or child.is_symlink():
            continue
        fields = read_requirement_fields(child)
        if fields.get("类型") != "需求变更":
            continue
        status = fields.get("状态")
        state = "pending" if status == "已收口" else "open"
        out.append({"change_id": child.name, "status": status, "state": state})
    marked: list[str] = []
    for row in out:
        if row["state"] != "pending":
            continue
        info = extract_merged_change_markers(base_text, row["change_id"])
        if info["malformed"]:
            row["reason"] = "marker_malformed"
            continue
        if info["conflict"]:
            row["reason"] = "marker_conflict"
            continue
        if info["count"] != 1:
            continue
        if info["sha256"] is not None:
            try:
                cur_sha = change_doc_sha256(base / "changes" / row["change_id"] / "requirement.md")
            except (OSError, ValueError):
                row["reason"] = "source_unreadable"
                continue
            if info["sha256"] != cur_sha:
                row["reason"] = "source_stale"
                continue
        marked.append(row["change_id"])
    indexed = _indexed_merge_changes(root, base, marked)
    for row in out:
        if row["change_id"] in indexed:
            row["state"] = "merged"
        elif row["change_id"] in marked and "reason" not in row:
            row["reason"] = "index_out_of_sync"
    return out


def apply_closed_changes_merge(root: Path, base_dir: Path, *,
                               record_dir: Path | None = None) -> dict:
    """把 base 下已收口未并入的变更节点并入 base；返回 {merged, files, added_items, errors}。

    `--apply` 语义（RFC-20261224-01 §2.6）：sync + git add 写盘文件 + 把 owned_files
    中未记账者补进 files + 暂存成功后追加台账。CLI 记入 base，收口门记入被重跑节点。
    """
    root = Path(root).resolve()
    base = Path(base_dir).resolve()
    record_dir = Path(record_dir).resolve() if record_dir is not None else base
    writeback = _WritebackFiles()
    try:
        sync = sync_closed_changes_into_base(root, base, writeback=writeback)
        stage_files, files, change_ids = _merge_record_plan(
            root, base, record_dir, sync["files"], sync["merged"], sync["owned_changes"])
    except KeyboardInterrupt:
        writeback.rollback()
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        return {"merged": [], "files": [], "added_items": [],
                "errors": [str(exc), *writeback.rollback()]}
    if files:
        try:
            writeback.stage(root, stage_files, merge_files=stage_files)
        except RuntimeError as exc:
            return {"merged": [], "files": [], "added_items": [],
                    "errors": [*sync["errors"], str(exc)]}
        current = current_attempt(record_dir) or {}
        merged_prev = list(dict.fromkeys(
            [*(current.get("merged_files") or []), *files]))
        attempts_append(record_dir, {
            "attempt_id": current.get("attempt_id") or f"merge-{record_dir.name}",
            "started_at": _now_iso(),
            "domains": current.get("domains") or {},
            "merged_files": merged_prev,
            "merged_change_ids": change_ids,
        })
    return {"merged": sync.get("merged") or [], "files": files,
            "added_items": sync.get("added_items") or [],
            "errors": sync.get("errors") or []}


def _snapshot_hashes(req_text: str) -> dict[str, str]:
    """快照块 → {domain: sha256}。"""
    lines = req_text.splitlines()
    span = _snapshot_span(lines)
    out: dict[str, str] = {}
    if not span:
        return out
    for line in lines[span[0] + 1:span[1]]:
        m = re.match(r"^([^：：]+)：\S+\s+@\s+\S+\s+sha256:([0-9a-f]{64})\s*$", line.strip())
        if m:
            out[m.group(1).strip()] = m.group(2)
    return out


def _fn_subsection_span(lines: list[str], fn_id: str) -> tuple[int, int] | None:
    for i, line in enumerate(lines):
        if re.match(r"^#{2,6}\s", line) and fn_id in line:
            level = len(line.strip().split(" ")[0])
            stop = len(lines)
            for j in range(i + 1, len(lines)):
                m = re.match(rf"^(#{{1,{level}}})\s", lines[j])
                if m:
                    stop = j
                    break
            return i + 1, stop
    return None


def _locate_target(lines: list[str], delta: dict) -> tuple[int, int, int] | None:
    """定位目标行：返回 (表头行, 表尾行+1, 目标行或 -1)；表不存在 ⇒ None。

    锚定 = 首单元格精确等于目标 ID（初版用通用词表取首行——把既有的第一行
    当成 add 目标判「已存在」，测试咬出）；表边界从目标行/类型锚行上下走表。
    """
    ttype, tid = delta["target_type"], delta["target_id"]
    text = "\n".join(lines)
    if ttype == "COPY":
        fn_ref = tid.split("#", 1)[0]
        sub = _fn_subsection_span(lines, fn_ref)
        if not sub:
            return None
        span = find_table_span(lines, sub[0], sub[1], ("场景",))
        if not span:
            return None
        scene = tid.split("#", 1)[1].strip()
        row = -1
        for i in range(span[0] + 2, span[1]):
            cells = split_row_cells(lines[i])
            if cells and cells[0] == scene:
                row = i
                break
        return span[0], span[1], row
    sec_num = {"FN": "二", "RULE": "四", "AC": "五"}.get(ttype)
    if sec_num is None:
        return None
    sec_txt = section_text(text, sec_num)
    if not sec_txt:
        return None
    lo = text[:text.find(sec_txt)].count("\n")
    hi = lo + sec_txt.count("\n") + 1
    generic = {"FN": FN_ID_RE, "RULE": RULE_ID_RE, "AC": AC_ID_RE}[ttype]
    tid_re = re.compile(r"^" + re.escape(tid) + "$")

    def _bounds(row: int) -> tuple[int, int]:
        h = row
        while h > lo and lines[h - 1].lstrip().startswith("|"):
            h -= 1
        e = row + 1
        while e < hi and lines[e].lstrip().startswith("|"):
            e += 1
        return h, e

    tid_row = locate_id_row(lines, lo, hi, tid_re)
    if tid_row >= 0:
        h, e = _bounds(tid_row)
        return h, e, tid_row
    anchor = locate_id_row(lines, lo, hi, generic)
    if anchor >= 0:
        h, e = _bounds(anchor)
        return h, e, -1
    span = find_table_span(lines, lo, hi, ("|",))
    return (span[0], span[1], -1) if span else None


def _apply_deltas(lines: list[str], deltas: list[dict]) -> tuple[list[str], list[str]]:
    """在行数组上应用 delta（内存成文）；返回 (新行, conflicts)。不做落盘。"""
    conflicts: list[str] = []
    # 先删后加（retire/midify 行定位不受 add 影响——按提案顺序逐条）
    pending_adds: list[tuple[int, str]] = []
    for delta in deltas:
        op, ttype, tid = delta["op"], delta["target_type"], delta["target_id"]
        loc = _locate_target(lines, delta)
        if op == "add":
            if loc and loc[2] >= 0:
                conflicts.append(f"{ttype} {tid} 已存在，add 目标须不存在")
                continue
            sec_text = "\n".join(lines)
            sec = section_text(sec_text, "二" if ttype == "FN" else
                               "四" if ttype == "RULE" else
                               "五" if ttype == "AC" else "")
            if ttype == "COPY":
                fn_ref = tid.split("#", 1)[0]
                sub = _fn_subsection_span(lines, fn_ref)
                if not sub or not find_table_span(lines, sub[0], sub[1], ("场景",)):
                    conflicts.append(f"COPY {tid} 功能文案表不存在（fn {fn_ref}）")
                    continue
                span = find_table_span(lines, sub[0], sub[1], ("场景",))
                insert_at = span[1]
            elif sec and loc:
                insert_at = loc[1]
            else:
                conflicts.append(f"{ttype} {tid} 目标表不存在（域文件缺对应章节）")
                continue
            if delta["before_cells"]:
                conflicts.append(f"{ttype} {tid} add 的变更前须空")
                continue
            if len(delta["after_cells"]) != len(split_row_cells(lines[loc[0]])):
                conflicts.append(
                    f"{ttype} {tid} 变更后列数 {len(delta['after_cells'])} ≠ 表头 {len(split_row_cells(lines[loc[0]]))}")
                continue
            pending_adds.append((insert_at, join_row_cells(delta["after_cells"])))
            continue
        if loc is None or loc[2] < 0:
            conflicts.append(
                f"{ttype} {tid} 目标行不存在（modify/retire 目标须存在；漂移或 id 错）")
            continue
        row = lines[loc[2]]
        current_cells = split_row_cells(row)
        if current_cells != delta["before_cells"]:
            conflicts.append(
                f"{ttype} {tid} 变更前与现行行不一致（冲突摘要：delta 期望 "
                f"{' | '.join(delta['before_cells']) or '未提供'}；现行 {' | '.join(current_cells)}）")
            continue
        if op == "modify":
            if len(delta["after_cells"]) != len(current_cells):
                conflicts.append(f"{ttype} {tid} 变更后列数 {len(delta['after_cells'])} ≠ 现行 {len(current_cells)}")
                continue
            lines[loc[2]] = join_row_cells(delta["after_cells"])
        elif op == "retire":
            # 窄例外：retire AC 顺带删结构类/不可验清单行
            if ttype == "AC":
                for head in (STRUCT_LIST_HEAD, UNVER_LIST_HEAD):
                    for i, line in enumerate(lines):
                        if line.strip() == head:
                            j = i + 1
                            while j < len(lines) and not lines[j].strip():
                                j += 1  # 空行跳过（清单表与标题之间的空行，实测咬出）
                            while j < len(lines) and lines[j].lstrip().startswith("|"):
                                cells = split_row_cells(lines[j])
                                if cells and cells[0].strip().strip("`") == tid:
                                    del lines[j]
                                    break
                                j += 1
            # 依赖闭包在候选文档统一判（apply_all 后）
            del lines[loc[2]]
    # add 插入（倒序保持行号）
    for at, row_text in sorted(pending_adds, key=lambda x: -x[0]):
        lines.insert(at, row_text)
    return lines, conflicts


def _retire_closure_conflicts(lines: list[str], deltas: list[dict]) -> list[str]:
    """候选文档上的 retire 依赖闭包（复评 B：基面=内存成文后候选）。"""
    conflicts: list[str] = []
    text = "\n".join(lines)
    for delta in deltas:
        if delta["op"] != "retire":
            continue
        ttype, tid = delta["target_type"], delta["target_id"]
        if ttype == "RULE":
            sec = section_text(text, "五")
            for line in sec.splitlines():
                cells = split_row_cells(line)
                if len(cells) > 1 and RULE_ID_RE.search(cells[1] or "") and \
                        cells[1].strip().strip("`") == tid:
                    conflicts.append(f"RULE {tid} 仍被 AC 回指（{cells[0]}）——需同批 retire 依赖 AC")
        elif ttype == "FN":
            sec = section_text(text, "四")
            for line in sec.splitlines():
                cells = split_row_cells(line)
                if len(cells) > 2 and RULE_ID_RE.search(cells[0] or "") and \
                        tid in (cells[2] or ""):
                    conflicts.append(f"FN {tid} 仍被规则 {cells[0]} 服务——需同批 retire 依赖规则")
    return conflicts


def _readme_count_row_lines(root: Path) -> tuple[Path, list[str]] | None:
    try:
        readme = load_layout(Path(root)).facts_readme
    except LayoutError:
        return None
    if not readme.is_file():
        return None
    return readme, readme.read_text(encoding="utf-8", errors="replace").splitlines()


def _sync_readme_counts(readme_path: Path, lines: list[str], slug: str,
                        counts: tuple[int, int, int]) -> tuple[list[str], str | None]:
    """四联动④：README 追溯总表该域计数行确定性改写（行缺失 ⇒ 指名）。

    counts 由调用面从**域候选文本**统计（初稿算 README 行——FN/R/AC 全零，
    测试咬出）。"""
    pat = re.compile(rf"^\|\s*[^|]+\|\s*`?{re.escape(slug)}-(?:facts|prd)\.md`?\s*\|")
    for i, line in enumerate(lines):
        if pat.match(line):
            cells = split_row_cells(line)
            if len(cells) >= 7:
                cells[4], cells[5], cells[6] = str(counts[0]), str(counts[1]), str(counts[2])
                lines[i] = join_row_cells(cells)
                return lines, None
            return lines, f"README 追溯总表 {slug} 行列数不足"
    return lines, f"README 追溯总表缺 {slug} 行（计数无法联动）"


def _expiry_conflicts(candidate_text: str, new_version: str) -> list[str]:
    """version bump 后不可验清单到期预检（复评 A-F12）。"""
    from _support.prd_tables import version_of  # 局部复用
    def vt(v: str):
        return tuple(int(x) for x in v.split("."))
    conflicts: list[str] = []
    m = re.search(r"(#### 不可验 AC 清单.*?)(?=^#{1,6}\s|\Z)", candidate_text, re.M | re.S)
    if not m:
        return conflicts
    for line in m.group(1).splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = split_row_cells(line)
        if len(cells) >= 4 and AC_ID_RE.fullmatch(cells[0].strip().strip("`") or ""):
            exp = cells[2].strip().strip("`")
            if re.fullmatch(r"\d+(?:\.\d+){1,2}", exp) and vt(exp) <= vt(new_version):
                conflicts.append(
                    f"不可验 AC {cells[0]} 已到期（到期 {exp} ≤ bump 后 {new_version}）——需人工处理清单")
    return conflicts


def _locate_facts_validator() -> Path | None:
    """校验器路径：按**本模块所在包**（源仓根 / `<项目根>/.atlas`）定位。

    优先 `validate_facts.py`；旧装配副本仍可能只有 `validate_prd.py`，按兼容面读取。
    """
    for base in Path(__file__).resolve().parents:
        for name in ("validate_facts.py", "validate_prd.py"):
            cand = base / "validators" / name
            if cand.is_file():
                return cand
    return None


def _locate_prd_validator() -> Path | None:
    """兼容别名（测试/旧调用面）。"""
    return _locate_facts_validator()


def _run_validator(validator: Path, root: Path) -> list[str]:
    """跑一次产品事实校验器并返回 FAIL 行；跑不成 / 没真跑 ⇒ 抛 RuntimeError（转 env_errs）。

    单列成函数是给测试留的缝：打桩这一层就不必替换标准库的 `subprocess.run`。
    """
    try:
        from _support.win_compat import subprocess_target  # noqa: PLC0415 — Windows .cmd shim 包装
        cli = os.environ.get("ATLAS_PYTHON") or sys.executable
        cmd = subprocess_target(cli, [str(validator), "--root", str(root)])
        r = subprocess.run(cmd, cwd=str(root),
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        # 解释器起不来 / 超时：与环境前置不满足同类，转 env_errs 而不是穿出去
        raise RuntimeError(f"差分校验校验器无法启动：{exc}") from exc
    if r.returncode not in (0, 1) or "Traceback (most recent call last)" in r.stderr:
        # validate_facts 只以 0 / 1 退出；崩溃时输出里没有 FAIL 行，不拦就等于放行未校验的候选
        raise RuntimeError(
            f"差分校验校验器未能运行（exit {r.returncode}）："
            f"{(r.stderr.strip().splitlines() or ['(无输出)'])[-1]}")
    # 「解释器存在但空跑」（`ATLAS_PYTHON` 指向能执行、退出 0/1、无输出的东西）：
    # 退出码合法不代表校验真跑过。要求输出带契约标记（首行 `validate_facts @ ` 且有总判定行），
    # 否则同样按环境错误拦下——不拦就是静默放行未校验的候选。
    if ("validate_facts @ " not in r.stdout and "validate_prd @ " not in r.stdout) or not any(
            ln.strip() in ("PASS", "FAIL", "WARN", "NA") for ln in r.stdout.splitlines()):
        raise RuntimeError(
            "差分校验校验器没有产出可识别的报告（解释器可能不是 Python 或空跑）："
            f"stdout 前 80 字符={r.stdout[:80]!r}")
    return [ln for ln in (r.stdout + r.stderr).splitlines() if "FAIL" in ln]


def _differential_validate(root: Path, written: dict[str, str]) -> tuple[list[str], list[str]]:
    """差分归因校验：基线树物化 → 覆盖候选文件 → 两次产品事实校验，仅新增 FAIL 记红。

    返回 `(new_fails, env_errs)`：`new_fails` = 候选**新引入**的 FAIL 行（域内容问题）；
    `env_errs` = 校验器没跑成的原因（环境前置不满足，与域内容无关）。
    校验器按**本模块所在包**定位、用**当前解释器**启动：源仓包根 = 仓库根，装配后包根 =
    `<项目根>/.atlas`；项目根下有 `validators/` 的只有 Atlas 源仓自身，不能按项目根找。
    """
    validator = _locate_facts_validator()
    if validator is None:
        return [], ["差分校验校验器定位失败（本模块所在包内没有 validators/validate_facts.py）："
                    "若以单文件包 / 仅字节码形态安装，请改用目录安装后重试"]
    with tempfile.TemporaryDirectory(prefix="atlas-fw-diff-") as td:
        tmp = Path(td) / "tree"
        tmp.mkdir()
        checkout = subprocess.run(
            ["git", "checkout-index", "--all", f"--prefix={tmp}/"],
            cwd=str(root), capture_output=True, text=True, timeout=120)
        if checkout.returncode != 0:
            return [], [f"候选树物化失败（差分校验需要 git 索引）：{checkout.stderr.strip()}"]

        def run() -> list[str]:
            return _run_validator(validator, tmp)

        # 基线崩溃 = 环境问题（候选还没进来）；候选覆盖后崩溃 = 大概率候选内容有问题。
        # 两者分开报（2026-12-15 评审 m10）：同槽会把人工排查指向环境。
        try:
            baseline = run()
        except RuntimeError as exc:
            return [], [str(exc)]
        for rel, content in written.items():
            target = tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
        try:
            after = run()
        except RuntimeError as exc:
            return [f"应用候选后校验器崩溃（更可能是候选内容问题）：{exc}"], []
        base_set = set(baseline)
        return [ln for ln in after if ln not in base_set], []


_STATUS_LINE_RE = re.compile(r"^(\*\*状态\*\*[：:])[^\S\n]*(已拆|已确认)[^\S\n]*$")


def _advance_status_line(text: str) -> str | None:
    """状态行推进：现值 ∈ {已拆, 已确认} ⇒ 已收口；否则 None（跳过记 finding）。

    与 `read_requirement_fields`（strip 后读值）同口径：
    - 冒号后 / 行尾容忍任意非换行空白 `[^\\S\\n]*`（含全角空格 U+3000；旧版只
      吃 `[ \\t]*` 比基线 `\\s*` 更窄，`**状态**：已拆　` 行尾全角空格会退回
      「域事实已写盘而节点永不推进」的半收口）；
    - 围栏内代码块里的示例状态行不算（`read_requirement_fields` 走 strip_fences
      同观），只改写围栏外首个匹配行；重写为规范形 `**状态**：已收口`（冒号原样）。
    """
    lines = text.splitlines()
    in_fence = False
    for i, line in enumerate(lines):
        if FENCE_LINE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _STATUS_LINE_RE.match(line)
        if m:
            lines[i] = m.group(1) + "已收口"
            return "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    return None


def _fact_counts(text: str) -> tuple[int, int, int]:
    return (len(set(FN_ID_RE.findall(text))), len(set(RULE_ID_RE.findall(text))),
            len(set(AC_ID_RE.findall(text))))


def precheck_change_merge(root: Path, req_root_rel: str) -> dict | None:
    """只读预检：在 `finish_task` 置 completed 与归档前拦截可修复的变更并入 base 前置问题（#174）。

    完整复用 `run_closeout_gate` 的前置 skip 条件；仅在确属「即将触发需求变更并入 base」
    时校验 `verify_change_merged_into_base` 与 `base_merge_unstaged`。零写盘、零暂存。
    """
    from _support.workflow_plan import (
        lineage_status, read_requirement_fields, requirement_lineage_base,
        resolve_requirement_root,
    )
    from _support.workflow_finish import normalize_requirement_ref as _norm
    root = Path(root).resolve()
    rel = _norm(root, req_root_rel)
    try:
        if load_layout(root).facts_conflicts():
            return None
    except LayoutError:
        return None
    req_dir = resolve_requirement_root(root, rel)
    if req_dir is None:
        return None
    if "archive" in req_dir.resolve().relative_to(_requirements_base_safe(root)).parts:
        return None
    fields = read_requirement_fields(req_dir)
    kind = fields.get("类型") or "初始需求"
    if fields.get("状态") not in ("已拆", "已确认"):
        return None
    try:
        if requirement_lineage_base(req_dir) == req_dir.resolve():
            summary = lineage_status(req_dir)
            if list(summary.get("open_changes") or []) + list(summary.get("open_bugs") or []):
                return None
    except (LayoutError, OSError):
        pass
    if "affected_domains" not in fields or "fact_snapshot" not in fields:
        return None
    affected = _parse_domain_list(fields.get("affected_domains"))
    global_flag = fields.get("affects_global_fact") == "是"
    zero_expected = not affected and not global_flag
    req_text = (req_dir / "requirement.md").read_text(encoding="utf-8", errors="replace")
    try:
        deltas = parse_domain_deltas(req_text, affected, global_flag)
    except DeltaParseError:
        return None
    if closure_check(deltas, affected, global_flag):
        return None
    if zero_expected and not no_fact_delta_declared(req_text, affected, global_flag):
        return None
    try:
        base = _requirements_base_safe(root)
        for child in sorted(base.iterdir()):
            if child.name.startswith((".", "_")) or child.name == "archive" or \
                    child.name == req_dir.name or not child.is_dir() or child.is_symlink():
                continue
            cdoc = child / "requirement.md"
            if not cdoc.is_file():
                continue
            ctext = cdoc.read_text(encoding="utf-8", errors="replace")
            if re.search(rf"^\*\*parent_requirement\*\*[：:]\s*{re.escape(req_dir.name)}#",
                         ctext, re.M):
                cfields = read_requirement_fields(child)
                disp = cfields.get("slice_disposition")
                if cfields.get("状态") not in ("已收口",) and disp not in ("cancelled", "superseded"):
                    return None
    except (LayoutError, OSError):
        pass
    if kind != "需求变更" or requirement_lineage_base(req_dir) == req_dir.resolve():
        return None
    try:
        base_dir = requirement_lineage_base(req_dir)
        base_doc_p = base_dir / "requirement.md"
        diag = verify_change_merged_into_base(
            root, base_dir, req_dir, allow_legacy_heading=False)
        if diag["status"] != "ok":
            return {
                "cause": "fact_writeback_conflict",
                "code": diag["code"],
                "message": _format_merge_conflict_message(req_dir.name, diag),
            }
        if (root / ".git").exists():
            base_doc_rel = base_doc_p.relative_to(root).as_posix()
            indexed = _index_entries(root, [base_doc_rel]).get(base_doc_rel, [])
            if not _index_content_matches(root, base_doc_rel, indexed, base_doc_p.read_bytes()):
                return {
                    "cause": "bug_backflow_unstaged",
                    "code": "base_merge_unstaged",
                    "message": f"base/requirement.md 存在未暂存修改，请先 `git add {base_doc_rel}` 后重跑 finish",
                }
    except Exception as exc:  # noqa: BLE001
        return {
            "cause": "fact_writeback_conflict",
            "code": "change_merge_precheck_failed",
            "message": f"变更并入 base 失败（预检）：{exc}",
        }
    return None


def precheck_writeback(root: Path, req_root_rel: str, *, _lock_held: bool) -> str | None:
    """只前移确认稿形态错误；域冲突、等待其他节点等仍由正式写回处理。"""
    preview = run_closeout_gate(root, req_root_rel, dry_report=True, _lock_held=_lock_held)
    reason = preview.get("skipped_reason")
    if reason not in WRITEBACK_PRECHECK_BLOCKING:
        return None
    detail = "；".join(preview.get("findings") or []) or (
        "请补齐 affected_domains、fact_snapshot 与按域变更 delta 节。确无产品事实变更时，"
        "affected_domains 留空、affects_global_fact 写否、fact_snapshot 写无，delta 节单独一行「无」")
    return f"需求落点 {req_root_rel} 写回预检 {reason}：{detail}"


def run_closeout_gate(root: Path, req_root_rel: str, *,
                      dry_report: bool = False,
                      _lock_held: bool = False) -> dict:
    """收口门本体（正式写回与归档前只读预检共享，交付结论由 delivery_summary 分流）。

    返回 {status, skipped_reason?, domains, report, written_files, status_advanced, no_fact_delta, findings, historical_sync_errors?}。
    `_lock_held=True` 供已持 WriteLock 的调用方（cmd_finish / atlas_continue / plan 预检 /
    finish 归档前预检）透传，避免重入自锁死。`dry_report=True` 是完整只读预演（零写盘零暂存），
    供 plan 预检与 finish 归档前预检复用同一判据，不另立第二套规则。
    """
    from contextlib import nullcontext
    from _support.guarded_continuation import WriteLock, WriteLockError
    root = Path(root).resolve()
    try:
        lock_ctx = nullcontext() if _lock_held else WriteLock(
            root, holder="cli-closeout-gate", unit=str(req_root_rel))
        with lock_ctx:
            return _run_closeout_gate_locked(root, req_root_rel, dry_report=dry_report)
    except WriteLockError as exc:
        return {
            "status": "error", "domains": {}, "report": [],
            "written_files": [], "status_advanced": False,
            "findings": [f"收口门写锁冲突：{exc}"],
        }


def _run_closeout_gate_locked(root: Path, req_root_rel: str, *,
                              dry_report: bool = False) -> dict:
    from _support.workflow_plan import (
        lineage_status, read_requirement_fields, requirement_lineage_base,
        resolve_requirement_root, normalize_requirement_ref,
    )
    from _support.workflow_finish import normalize_requirement_ref as _norm
    root = Path(root).resolve()
    rel = _norm(root, req_root_rel)
    gate: dict = {"status": "skipped", "domains": {}, "report": [],
                  "written_files": [], "status_advanced": False, "findings": []}
    try:
        conflicts = load_layout(root).facts_conflicts()
    except LayoutError as exc:
        gate["skipped_reason"] = "facts_layout_conflict"
        gate["findings"] = [f"布局不可读：{exc}"]
        return gate
    if conflicts:
        gate["skipped_reason"] = "facts_layout_conflict"
        gate["findings"] = conflicts
        return gate
    req_dir = resolve_requirement_root(root, rel)
    if req_dir is None:
        gate["skipped_reason"] = "requirement_root_unresolvable"
        return gate
    if "archive" in req_dir.resolve().relative_to(_requirements_base_safe(root)).parts:
        gate["skipped_reason"] = "archived_requirement"
        return gate
    fields = read_requirement_fields(req_dir)
    kind = fields.get("类型") or "初始需求"
    if fields.get("状态") == "已收口":
        if _pending_stage_retry(req_dir, "closeout") is not None:
            gate["status"] = "error"
            gate["skipped_reason"] = "writeback_stage_pending"
            gate["findings"].append("上次收口暂存未完成，请核对域事实和状态行的工作区与索引，"
                                    "恢复到待收口状态后重试")
            return gate
        gate["skipped_reason"] = "already_closed"
        if not dry_report:
            try:
                sync = apply_closed_changes_merge(
                    root, requirement_lineage_base(req_dir), record_dir=req_dir)
                if sync["errors"]:
                    err_msgs = [f"存量变更并入失败：{item}" for item in sync["errors"]]
                    gate["findings"].extend(err_msgs)
                    gate["historical_sync_errors"] = err_msgs
                if sync["files"]:
                    gate["merged_files"] = sync["files"]
                    gate["written_files"] = sync["files"]
            except Exception as exc:  # noqa: BLE001
                err_msg = f"变更并入 base 失败：{exc}"
                gate["findings"].append(err_msg)
                gate["historical_sync_errors"] = [err_msg]
        return gate
    affected = _parse_domain_list(fields.get("affected_domains"))
    global_flag = fields.get("affects_global_fact") == "是"
    if fields.get("状态") not in ("已拆", "已确认"):
        gate["skipped_reason"] = "state_not_ready"
        return gate
    # RFC-20261202-01 §6.3：谱系 base 收口前先看 changes/、bugs/ 在途。
    # 有增量未收口 ⇒ 不推进 base 状态行（增量先收口，base 才能收口）。
    try:
        if requirement_lineage_base(req_dir) == req_dir.resolve():
            summary = lineage_status(req_dir)
            pending = list(summary.get("open_changes") or []) + list(summary.get("open_bugs") or [])
            if pending:
                gate["skipped_reason"] = "increments_pending"
                gate["findings"] = [
                    "谱系有增量在途：changes="
                    + (",".join(summary.get("open_changes") or []) or "—")
                    + "；bugs="
                    + (",".join(summary.get("open_bugs") or []) or "—")
                    + "（增量先收口，base 才能收口；RFC-20261202-01 §6.3）"
                ]
                return gate
    except (LayoutError, OSError):
        pass
    if "affected_domains" not in fields or "fact_snapshot" not in fields:
        gate["skipped_reason"] = "change_package_incomplete"
        return gate
    zero_expected = not affected and not global_flag
    try:
        deltas = parse_domain_deltas(
            (req_dir / "requirement.md").read_text(encoding="utf-8", errors="replace"),
            affected, global_flag)
    except DeltaParseError as exc:
        gate["skipped_reason"] = "delta_parse_failed"
        gate["findings"] = list(exc.findings)
        if zero_expected:
            # 零域是同一缺陷的两种残缺形态之一（缺节/解析失败）⇒ 给同等质量的写法指针
            gate["findings"].append(ZERO_FACT_DECL_FINDING)
        return gate
    closure = closure_check(deltas, affected, global_flag)
    if closure:
        gate["skipped_reason"] = "change_package_incomplete"
        gate["findings"] = closure
        return gate
    # 零受影响事实面：可无项必须显式（global-rules §5）——delta 节须有整行「无」声明，
    # 空集才视为「全部事实面已应用」（vacuous）；否则按元数据不齐 skip 并给写法指引，
    # 不写盘、不推进、不并入（与「忘了填域」不能同形：找不到 finding 就是漏填）。
    if zero_expected and not no_fact_delta_declared(
            (req_dir / "requirement.md").read_text(encoding="utf-8", errors="replace"),
            affected, global_flag):
        gate["skipped_reason"] = "change_package_incomplete"
        gate["findings"] = [ZERO_FACT_DECL_FINDING]
        return gate
    # 父子切片门（复评 B-F8）：扫描 parent_requirement 反指
    try:
        base = _requirements_base_safe(root)
        for child in sorted(base.iterdir()):
            if child.name.startswith((".", "_")) or child.name == "archive" or \
                    child.name == req_dir.name or not child.is_dir() or child.is_symlink():
                continue
            cdoc = child / "requirement.md"
            if not cdoc.is_file():
                continue
            ctext = cdoc.read_text(encoding="utf-8", errors="replace")
            if re.search(rf"^\*\*parent_requirement\*\*[：:]\s*{re.escape(req_dir.name)}#",
                         ctext, re.M):
                cfields = read_requirement_fields(child)
                disp = cfields.get("slice_disposition")
                if cfields.get("状态") not in ("已收口",) and disp not in ("cancelled", "superseded"):
                    gate["skipped_reason"] = "children_pending"
                    gate["findings"] = [f"子需求 {child.name} 未收口（§12.9.3：父需求保持已拆）"]
                    return gate
    except (LayoutError, OSError):
        pass

    # 初始需求的零域收口仍需 git 暂存状态行；非 git 项目保留人工回写提示。
    if zero_expected and kind == "初始需求" and not (root / ".git").exists():
        gate["skipped_reason"] = "not_git"
        gate["findings"] = ["非 git 仓：无法暂存收口状态行，请人工核对需求状态"]
        return gate

    # 需求变更并入预检：在写域事实前验证 base 重写 marker/sha256/items/AC，避免半态（RFC-20261228-01 r2）。
    if kind == "需求变更" and requirement_lineage_base(req_dir) != req_dir.resolve():
        try:
            base_dir = requirement_lineage_base(req_dir)
            base_doc_p = base_dir / "requirement.md"
            diag = verify_change_merged_into_base(
                root, base_dir, req_dir, allow_legacy_heading=False)
            if diag["status"] != "ok":
                gate["status"] = "conflict"
                gate["skipped_reason"] = "change_merge_precheck_failed"
                gate["conflict_code"] = diag["code"]
                gate["merge_check"] = diag
                gate["findings"].append(_format_merge_conflict_message(req_dir.name, diag))
                return gate
            if (root / ".git").exists():
                base_doc_rel = base_doc_p.relative_to(root).as_posix()
                indexed = _index_entries(root, [base_doc_rel]).get(base_doc_rel, [])
                if not _index_content_matches(root, base_doc_rel, indexed, base_doc_p.read_bytes()):
                    gate["status"] = "conflict"
                    gate["skipped_reason"] = "change_merge_precheck_failed"
                    gate["conflict_code"] = "base_merge_unstaged"
                    gate["findings"].append(
                        f"base/requirement.md 存在未暂存修改，请先 `git add {base_doc_rel}` 后重跑 finish")
                    return gate
            if diag.get("warnings"):
                gate["findings"].extend(diag["warnings"])
        except Exception as exc:  # noqa: BLE001
            gate["status"] = "conflict"
            gate["skipped_reason"] = "change_merge_precheck_failed"
            gate["findings"].append(f"变更并入 base 失败（预检）：{exc}")
            return gate

    # 逐域：对账 + 应用
    snapshot = _snapshot_hashes((req_dir / "requirement.md").read_text(encoding="utf-8",
                                                                  errors="replace"))
    domain_results: dict[str, dict] = {}
    written: dict[str, str] = {}
    expected_work_shas: dict[str, str] = {}
    requirements_meta_writes: list[str] = []
    any_applied = False
    attempt = current_attempt(req_dir)
    # 已写回的域必须仍属于本轮变更，且产物、索引和变更内容都未漂移。
    for slug, prior in ((attempt or {}).get("domains") or {}).items():
        if prior.get("status") != "applied":
            continue
        if (slug not in affected or slug not in deltas
                or prior.get("delta_hash") != _sha256(json.dumps(deltas[slug], sort_keys=True).encode())
                or not _domain_artifacts_intact(root, prior)):
            gate["status"] = "conflict"
            message = f"已应用域 {slug} 与上次写回或本轮变更不一致，请核对事实和索引"
            gate["domains"][slug] = {"status": "conflict", "written_files": [],
                                     "conflicts": [message]}
            gate["findings"].append(message)
            return gate
        domain_results[slug] = {**prior, "reused": True}
    superseded_attempts = []
    attempt_id = attempt["attempt_id"] if attempt else \
        f"fw-{_sha256((req_dir.name + str(len(attempts_load(req_dir)))).encode())[:8]}"
    req_text_current = None
    for slug in sorted(set(affected) | ({GLOBAL_KEY} if global_flag else set())):
        if slug in domain_results:
            continue
        if slug == GLOBAL_KEY:
            domain_results[slug] = {
                "status": "skipped", "skipped_reason": "global_writeback_manual",
                "written_files": []}
            continue
        path = _fact_path(root, slug)
        if not path.is_file():
            domain_results[slug] = {"status": "skipped",
                                    "skipped_reason": "domain_file_missing",
                                    "written_files": []}
            continue
        deltas_dom = deltas.get(slug) or []
        if not deltas_dom:
            domain_results[slug] = {"status": "skipped",
                                    "skipped_reason": "no_deltas", "written_files": []}
            continue
        content = path.read_bytes()
        text = content.decode("utf-8")
        work_sha = _sha256(content)
        delta_hash = _sha256(json.dumps(deltas_dom, sort_keys=True).encode())
        need_rebase = snapshot.get(slug) not in (None, work_sha)
        # 与预览共用原行核对；只有全部匹配的候选才可重锚。
        new_lines, conflicts = _apply_deltas(text.splitlines(), deltas_dom)
        new_lines, closure_conf = _apply_retire_netting(new_lines, deltas_dom, conflicts=conflicts)
        conflicts.extend(closure_conf)
        if conflicts:
            domain_results[slug] = {"status": "conflict", "conflicts": conflicts,
                                    "written_files": []}
            continue
        if need_rebase:
            # 自动 rebase：新 attempt + **单域**快照行重锚（旧 attempt superseded；
            # NF-A 初稿复用 build_snapshot_lines 全量重验把无关域拽进冲突——测试咬出）
            if attempt:
                attempt["superseded_by"] = f"{attempt_id}-rebased"
                superseded_attempts.append(dict(attempt))
            attempt_id = f"{attempt_id}-r{len(attempts_load(req_dir)) + len(superseded_attempts)}"
            if req_text_current is None:
                req_text_current = (req_dir / "requirement.md").read_text(encoding="utf-8")
            req_text_current = rebase_snapshot_line(req_text_current, slug, path, root)
        # 四联动
        bumped = bump_version("\n".join(new_lines))
        if not bumped:
            domain_results[slug] = {"status": "conflict",
                                    "conflicts": ["frontmatter 缺 version，无法联动"], "written_files": []}
            continue
        new_text, new_version = bumped
        expiry = _expiry_conflicts(new_text, new_version)
        if expiry:
            domain_results[slug] = {"status": "conflict", "conflicts": expiry,
                                    "written_files": []}
            continue
        new_text = _append_change_record(new_text, new_version, req_dir.name,
                                         deltas_dom, is_global=False)
        new_lines = new_text.splitlines()
        new_lines, src_findings = _append_source_ids(new_lines, req_dir.name)
        rel_prd = path.relative_to(root).as_posix()
        candidate = written.copy()
        readme_bundle = _readme_count_row_lines(root)
        readme_rel = None
        candidate_text = "\n".join(new_lines)
        counts = _fact_counts(candidate_text)
        if readme_bundle:
            readme_path, rlines = readme_bundle
            readme_rel = readme_path.relative_to(root).as_posix()
            if readme_rel not in expected_work_shas and readme_path.is_file():
                expected_work_shas[readme_rel] = _sha256(readme_path.read_bytes())
            if readme_rel in written:
                rlines = written[readme_rel].splitlines()
            rlines, readme_err = _sync_readme_counts(readme_path, rlines, slug, counts)
            if readme_err:
                domain_results[slug] = {"status": "failed", "reason": readme_err,
                                        "written_files": []}
                continue
            candidate[readme_rel] = "\n".join(rlines) + "\n"
        expected_work_shas.setdefault(rel_prd, work_sha)
        candidate[rel_prd] = candidate_text + "\n"
        # 仅在该域通过后接纳整份候选，失败不能丢弃前面域已经通过的共享总表。
        new_fails, env_errs = _differential_validate(root, candidate)
        if env_errs or new_fails:
            if new_fails:
                # 校验器跑过了、候选新引入 FAIL ⇒ 域内容失败
                domain_results[slug] = {
                    "status": "failed",
                    "reason": "；".join(env_errs + new_fails[:4]) or "differential_red",
                    "written_files": []}
            else:
                # 校验器没跑成 ⇒ 环境前置不满足（skip 一等态）：不是域内容失败，
                # 但机器同样没见证 ⇒ 不写盘、不推进，列入人工义务清单
                domain_results[slug] = {
                    "status": "skipped", "skipped_reason": "differential_env_unavailable",
                    "reason": "；".join(env_errs), "written_files": []}
            continue
        written = candidate
        domain_results[slug] = {"status": "applied", "delta_hash": delta_hash,
                                "written_files": [rel_prd] +
                                ([readme_rel] if readme_rel else [])}
        any_applied = True
    # 落盘（applied 域）
    writeback = _WritebackFiles()
    applied_files: list[str] = []
    metadata_files: list[str] = []
    try:
        if not dry_report:
            for rel, expected_sha in expected_work_shas.items():
                if rel not in written:
                    continue
                target_path = root / rel
                cur_sha = _sha256(target_path.read_bytes()) if target_path.is_file() else None
                if cur_sha != expected_sha:
                    msg = f"写盘前检测到并发改动：{rel}（work_sha 已漂移），请核对后重跑 finish"
                    gate["status"] = "conflict"
                    gate["findings"].append(msg)
                    for slug, r in domain_results.items():
                        if rel in (r.get("written_files") or []):
                            domain_results[slug] = {"status": "conflict", "conflicts": [msg],
                                                    "written_files": []}
                    gate["domains"] = domain_results
                    return gate
            for rel, content in written.items():
                writeback.write(root / rel, content)
                applied_files.append(rel)
        if req_text_current is not None and not dry_report:
            doc = req_dir / "requirement.md"
            writeback.write(doc, req_text_current)
            metadata_files.append(doc.relative_to(root).as_posix())
    except OSError as exc:
        gate["status"] = "error"
        gate["findings"].extend([str(exc), *writeback.rollback()])
        return gate
    except KeyboardInterrupt:
        writeback.rollback()
        raise
    # attempt 记账
    domains_rec = {}
    for slug, r in domain_results.items():
        rec = {"status": r["status"],
               "written_files": r.get("written_files") or []}
        if r["status"] == "skipped":
            rec["skipped_reason"] = r.get("skipped_reason") or r.get("reason") or "skipped"
            # 具体错误（如「校验器缺失：…」）也要进台账（评审 m3）：否则事后翻
            # apply-attempts.jsonl 只看得到一个 reason 码，无从归因。
            if r.get("reason"):
                rec["reason"] = r["reason"]
        elif r["status"] == "applied":
            rec["delta_hash"] = r["delta_hash"]
            rec["written_files_sha256"] = {
                rel: _sha256((root / rel).read_bytes()) for rel in (r.get("written_files") or [])}
            rec["written_sha256"] = _sha256(
                (root / (r.get("written_files") or [""])[0]).read_bytes()
            ) if r.get("written_files") else ""
            rec["fact_hash"] = snapshot.get(slug, "")
        else:
            rec["reason"] = r.get("reason") or "；".join(r.get("conflicts") or [])
        domains_rec[slug] = rec
    # 收口推进（复评 B-2 NF-A）：全部机器域 applied 且**无 skipped/failed/conflict**
    # 才推进——skipped 域（global_writeback_manual/domain_file_missing）的事实面
    # 机器未见证，机器不得代置已收口（§12.8 时序）；skipped 域列人工义务清单。
    # 零受影响事实面已显式声明（zero_expected，§2.1.1）：空集 vacuous applied——
    # 未声明者在上面已提前 skip 返回，故到达此处 domain_results == {} ⇔ 已声明。
    status_advanced = False
    merged_files: list[str] = []
    manual_duties = [f"域 {slug}：{r.get('reason') or r.get('skipped_reason') or 'skipped'}"
                     for slug, r in domain_results.items() if r["status"] == "skipped"]
    no_fact_delta = zero_expected
    all_applied = ((no_fact_delta or bool(domain_results))
                   and all(r["status"] == "applied" for r in domain_results.values())
                   and not any(r["status"] == "skipped" for r in domain_results.values()))
    # 需求变更收口：在置已收口前把本次 delta 并入 base 唯一需求事实（维护者底线：
    # 外层 requirement.md/items.md 始终是唯一最新事实；变更节点只是本批 delta）。
    is_change_node = (kind == "需求变更"
                      and requirement_lineage_base(req_dir) != req_dir.resolve())
    merged_changes: list[str] = []
    owned_changes: dict[str, list[str]] = {}
    if all_applied and is_change_node and not dry_report:
        try:
            current = merge_change_into_base(
                root, req_dir, writeback=writeback, allow_legacy_heading=False)
            if current.get("warnings"):
                gate["findings"].extend(current["warnings"])
            if current.get("status") == "conflict":
                gate["findings"].append(_format_merge_conflict_message(req_dir.name, current))
                rollback_errors = writeback.rollback()
                gate["findings"].extend(rollback_errors)
                gate["conflict_code"] = current.get("code")
                gate["merge_check"] = current
                gate["status"] = "error" if rollback_errors else "conflict"
                return gate
            merged_files.extend(current.get("files") or [])
            if current["merged"]:
                merged_changes.append(req_dir.name)
            if current["owned_files"]:
                owned_changes[req_dir.name] = current["owned_files"]
        except KeyboardInterrupt:
            writeback.rollback()
            raise
        except Exception as exc:  # noqa: BLE001
            gate["findings"].append(f"变更并入 base 失败：{exc}")
            # 本次尚未暂存，失败不能把域变更计入下一次重试的已应用集合。
            rollback_errors = writeback.rollback()
            gate["findings"].extend(rollback_errors)
            gate["status"] = "error" if rollback_errors or isinstance(exc, OSError) else "conflict"
            return gate
    if all_applied:
        doc = req_dir / "requirement.md"
        text = doc.read_text(encoding="utf-8")
        advanced = _advance_status_line(text)
        if advanced:
            # 状态行推进是写盘点：只读预演只给结论（status_advanced），不落盘。
            if not dry_report:
                try:
                    writeback.write(doc, advanced)
                except OSError as exc:
                    gate["status"] = "error"
                    gate["findings"].extend([str(exc), *writeback.rollback()])
                    return gate
                except KeyboardInterrupt:
                    writeback.rollback()
                    raise
                metadata_files.append(doc.relative_to(root).as_posix())
            status_advanced = True
        else:
            gate["findings"].append("状态行不在 {已拆,已确认}，跳过推进")
    # 同步存量已收口但未并入 base 的变更节点（幂等修复旧仓）。
    if status_advanced and not dry_report:
        try:
            sync = sync_closed_changes_into_base(
                root, requirement_lineage_base(req_dir), writeback=writeback)
            if sync.get("warnings"):
                gate["findings"].extend(sync["warnings"])
            if sync.get("errors"):
                err_msgs = [f"存量变更并入失败：{item}" for item in sync["errors"]]
                gate["findings"].extend(err_msgs)
                gate.setdefault("historical_sync_errors", []).extend(err_msgs)
            for rel in sync.get("files") or []:
                if rel not in merged_files:
                    merged_files.append(rel)
            merged_changes.extend(sync["merged"])
            owned_changes.update(sync["owned_changes"])
        except Exception as exc:  # noqa: BLE001
            err_msg = f"存量变更并入 base 失败：{exc}"
            gate["findings"].append(err_msg)
            gate.setdefault("historical_sync_errors", []).append(err_msg)
    # 工作区 marker 遇到重跑时，按变更核对索引再记账。
    try:
        merge_stage_files, merged_files, merged_change_ids = _merge_record_plan(
            root, requirement_lineage_base(req_dir), req_dir,
            merged_files, merged_changes, owned_changes)
    except (OSError, subprocess.SubprocessError) as exc:
        gate["status"] = "error"
        gate["findings"].extend([str(exc), *writeback.rollback()])
        return gate
    except KeyboardInterrupt:
        writeback.rollback()
        raise
    if not dry_report:
        # 只读预演不暂存、不写 attempt 台账（RFC-20270101-01）。dry 下 domains_rec 已是 applied 且
        # written_files_sha256 取自未写盘的原文件，若落台账，随后的真实门会沿复用路径跳过写盘却
        # 推进状态行——delta 从未写入域事实。
        try:
            _stage_with_retry(root, req_dir, "closeout", writeback,
                              applied_files + metadata_files + merge_stage_files,
                              merge_files=merge_stage_files)
        except RuntimeError as exc:
            gate["status"] = "error"
            gate["findings"].append(str(exc))
            return gate
        for superseded in superseded_attempts:
            attempts_append(req_dir, superseded)
        attempts_append(req_dir, {
            "attempt_id": attempt_id, "started_at": _now_iso(),
            "domains": domains_rec,
            **({"merged_files": merged_files} if merged_files else {}),
            **({"merged_change_ids": merged_change_ids} if merged_change_ids else {}),
        })
    # 索引刷新（≥1 域 applied，或零事实面已声明推进后）
    if (any_applied or status_advanced) and not dry_report:
        try:
            from _support.workflow_plan import write_requirements_index
            idx_warn = write_requirements_index(root)
            if idx_warn:
                gate["findings"].append(idx_warn)
        except Exception as exc:  # noqa: BLE001
            gate["findings"].append(f"索引刷新失败（不阻断）：{exc}")
    if manual_duties:
        gate["manual_duties"] = manual_duties
        gate["findings"].append("人工义务清单：" + "；".join(manual_duties)
                                + "（skipped 域机器未见证 ⇒ 不推进已收口）")
    gate["domains"] = domain_results
    gate["attempt_id"] = attempt_id
    gate["written_files"] = applied_files + merged_files
    if merged_files:
        gate["merged_files"] = merged_files
    gate["status_advanced"] = status_advanced
    gate["no_fact_delta"] = no_fact_delta
    gate["status"] = _gate_status(domain_results, status_advanced, any_applied)
    return gate


def _gate_status(domain_results: dict[str, dict], status_advanced: bool,
                 any_applied: bool) -> str:
    """收口门顶层状态：applied / partial / blocked_env / conflict。

    `blocked_env` 单列（2026-12-15 评审）：域全部是环境前置不满足的 skipped 时，机器**什么
    都没见证**，既不是内容冲突（`conflict`），也不是部分成功（`partial`）。此前它落到
    `conflict` 槽，写进 WAL 的 `fact_writeback_status` 会把「机器没跑成」误报成「内容冲突」。
    """
    if status_advanced:
        return "applied"
    if any_applied or any(r["status"] == "applied" for r in domain_results.values()):
        return "partial"
    if domain_results and all(r["status"] == "skipped" for r in domain_results.values()):
        return "blocked_env"
    return "conflict"


def _apply_retire_netting(lines: list[str], deltas: list[dict], *,
                          conflicts: list[str]) -> tuple[list[str], list[str]]:
    """retire 依赖闭包（候选文档基面，NF2 修订）。"""
    closure = _retire_closure_conflicts(lines, deltas)
    return lines, closure


def _append_change_record(text: str, version: str, slug: str,
                          deltas: list[dict], *, is_global: bool) -> str:
    """三联动②：§七变更记录 5 列行（全局 §十一 4 列随 __global__ 降范围延后）。"""
    sec = section_text(text, "七") if not is_global else section_text(text, "十一")
    if not sec:
        return text
    lines = text.splitlines()
    lo = text[:text.find(sec)].count("\n")
    hi = lo + sec.count("\n") + 1
    span = find_table_span(lines, lo, hi, ("版本",))
    from datetime import date
    today = date.today().isoformat()
    ids = "、".join(f"{d['target_type']} {d['target_id']}" for d in deltas) or "—"
    row = join_row_cells([version, today, f"{slug} 按域应用", ids, "已收口"])
    last = last_table_row(lines, lo, hi)
    if span and last >= 0:
        lines.insert(last + 1, row)
    return "\n".join(lines)


def _append_source_ids(lines: list[str], slug: str) -> tuple[list[str], list[str]]:
    """三联动③：`**source_requirement_ids**` 幂等追加（行缺省 = frontmatter 后创建）。"""
    key_re = re.compile(r"^\*\*source_requirement_ids\*\*[：:][ \t]*(.*?)[ \t]*$", re.M)
    findings: list[str] = []
    for i, line in enumerate(lines):
        m = key_re.match(line)
        if m:
            existing = [s.strip() for s in re.split(r"[、,，]", m.group(1)) if s.strip()]
            if slug in existing:
                return lines, findings
            merged = "、".join(existing + [slug]) if existing else slug
            lines[i] = f"**source_requirement_ids**：{merged}"
            return lines, findings
    # 创建：frontmatter 之后
    fm_end = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                fm_end = j + 1
                break
    lines.insert(fm_end, f"**source_requirement_ids**：{slug}")
    return lines, findings


def _now_iso() -> str:
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _requirements_base_safe(root: Path):
    from _support.workflow_plan import _requirements_base
    return _requirements_base(Path(root))


def render_preview(root: Path, req_root_rel: str) -> tuple[str, list[str]]:
    """D7 目标态预览：先对账（漂移警示），渲染受影响行投影；零写 prd/。"""
    from _support.workflow_plan import read_requirement_fields, resolve_requirement_root
    root = Path(root).resolve()
    rel = normalize_req_rel(root, req_root_rel)
    req_dir = resolve_requirement_root(root, rel)
    if req_dir is None:
        return "", ["需求落点无法解析"]
    fields = read_requirement_fields(req_dir)
    affected = _parse_domain_list(fields.get("affected_domains"))
    global_flag = fields.get("affects_global_fact") == "是"
    try:
        conflicts = load_layout(root).facts_conflicts()
    except LayoutError as exc:
        return "", [f"布局不可读：{exc}"]
    if conflicts:
        return "", conflicts
    findings: list[str] = []
    if "affected_domains" not in fields or "fact_snapshot" not in fields:
        return "", ["变更包元数据不齐全（affected_domains/fact_snapshot）——预览不可用"]
    try:
        deltas = parse_domain_deltas(
            (req_dir / "requirement.md").read_text(encoding="utf-8", errors="replace"),
            affected, global_flag)
    except DeltaParseError as exc:
        return "", [f"delta 解析失败：{f}" for f in exc.findings]
    snapshot = _snapshot_hashes((req_dir / "requirement.md").read_text(encoding="utf-8",
                                                                  errors="replace"))
    out: list[str] = [
        "> 目标态预览 = 派生投影（RFC-20261128-01-B3 D7），非真相源、不进 prd/。",
        "",
    ]
    for slug in sorted(set(affected)):
        path = _fact_path(root, slug)
        if not path.is_file():
            out.append(f"## 域：{slug}\n\n（域文件不存在——skipped: domain_file_missing）\n")
            continue
        text = path.read_text(encoding="utf-8")
        if snapshot.get(slug) not in (None, _file_sha256(path)):
            out.append(f"## 域：{slug}\n\n> ⚠ 快照漂移：以下投影基于**当前**文件，收口时将逐行对账。\n")
        lines = text.splitlines()
        new_lines, conflicts = _apply_deltas(lines.copy(), deltas.get(slug) or [])
        out.append(f"## 域：{slug}")
        if conflicts:
            out.append("")
            out.append("冲突（未应用）：")
            out.extend(f"- {c}" for c in conflicts)
        else:
            for d in deltas.get(slug) or []:
                out.append("")
                tid = d["target_id"]
                out.append(f"- {d['op']} {d['target_type']} `{tid}`：")
                if d["before_cells"]:
                    out.append(f"  - 变更前：`{' | '.join(d['before_cells'])}`")
                if d["after_cells"]:
                    out.append(f"  - 变更后：`{' | '.join(d['after_cells'])}`")
        out.append("")
    return "\n".join(out), findings


def normalize_req_rel(root: Path, rel: str) -> str:
    from _support.workflow_finish import normalize_requirement_ref
    return normalize_requirement_ref(Path(root).resolve(), rel)


def fact_writeback_allowed_files(root: Path, req_root_rel: str) -> set[str]:
    """D8：写回授权集动态推导（affected 域文件 + README + requirement.md +
    落点根 apply-attempts.jsonl）——治理链（guarded_continuation）经 meta 透传，
    CLI/非治理路径不消费本函数。"""
    root = Path(root).resolve()
    from _support.workflow_plan import (
        read_requirement_fields, requirement_lineage_base, resolve_requirement_root)
    rel = normalize_req_rel(root, req_root_rel)
    req_dir = resolve_requirement_root(root, rel)
    if req_dir is None:
        return set()
    fields = read_requirement_fields(req_dir)
    affected = _parse_domain_list(fields.get("affected_domains"))
    global_flag = fields.get("affects_global_fact") == "是"
    out: set[str] = set()
    try:
        facts = load_layout(root).facts
        base_rel = facts.dir.relative_to(root).as_posix()
        for slug in affected:
            out.add(f"{base_rel}/{slug}{facts.suffix}")
        out.add(f"{base_rel}/README.md")
        if global_flag:
            out.add(f"{base_rel}/{facts.global_name()}")
        out.add(f"{req_dir.relative_to(root).as_posix()}/requirement.md")
        out.add(f"{req_dir.relative_to(root).as_posix()}/items.md")
        out.add(f"{req_dir.relative_to(root).as_posix()}/{ATTEMPTS_FILE}")
        lineage_base = requirement_lineage_base(req_dir)
        if lineage_base != req_dir.resolve():
            base_doc_rel = lineage_base.relative_to(root).as_posix()
            out.add(f"{base_doc_rel}/requirement.md")
            out.add(f"{base_doc_rel}/items.md")
        req_index = (load_layout(root).assets_root / "requirements" / "_index.md")
        if req_index.exists():
            out.add(req_index.relative_to(root).as_posix())
    except (LayoutError, ValueError, OSError):
        return out
    return out
