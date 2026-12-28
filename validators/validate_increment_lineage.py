#!/usr/bin/env python3
"""Validate requirement increment lineage (RFC-20261202-01 批 4，FAIL 闭合）。

落点：
- 需求变更 `<base>/changes/<CHG-YYYYMMDD-NN>/`
- 缺陷     `<base>/bugs/<BUG-YYYYMMDD-NN>/`

I1–I7 机器可判项 FAIL；旧顶层节点、旧来源材料、symlink 逃逸以外的存量
只 WARN（永久、不搬迁、不设截止期），并读 `reviews/legacy-increment-landing.md`
做豁免签认标注。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _support.bug_record import RECORD_FILE
from _support.layout import LayoutError, load_layout
from _support.prd_tables import split_row_cells
from _support.workflow_plan import (
    INCREMENT_CONTAINERS, INCREMENT_KIND, NODE_ID_PATTERNS, REQUIREMENT_RELATED_RE,
    iter_requirement_bases, read_requirement_fields, requirement_lineage_nodes,
    requirement_type, strip_fences,
)

ITEMS_FILE = "items.md"
ALLOWED_STATUSES = ("已确认", "已拆", "已收口")


class Result:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, check: str, status: str, detail: str = "") -> None:
        self.checks.append({"check": check, "status": status, "detail": detail})

    @property
    def status(self) -> str:
        values = [item["status"] for item in self.checks]
        if "FAIL" in values:
            return "FAIL"
        if "WARN" in values:
            return "WARN"
        if values and all(value == "SKIP" for value in values):
            return "SKIP"
        return "PASS"

    @property
    def ok(self) -> bool:
        return self.status != "FAIL"


def _table_rows(text: str) -> list[list[str]]:
    """首个表头含 ID 的 markdown 表数据行（不含表头与分隔行）。"""
    lines = strip_fences(text).splitlines()
    for start, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in split_row_cells(line.strip())]
        if not any(c == "ID" or c.startswith("ID（") or c.startswith("ID(")
                   for c in cells):
            continue
        rows: list[list[str]] = []
        for raw in lines[start:]:
            s = raw.strip()
            if not s.startswith("|"):
                if rows:
                    break
                continue
            cs = [c.strip() for c in split_row_cells(s)]
            if cs and all(set(c) <= set("-: ") for c in cs):
                continue
            rows.append(cs)
        return rows[1:] if rows else []
    return []


def _item_ids(text: str) -> list[str]:
    return [row[0].strip() for row in _table_rows(text) if row and row[0].strip()]


def _is_merged_duplicate(base: Path, first: Path, second: Path,
                         first_row: list[str], second_row: list[str]) -> bool:
    """base 与已收口变更节点同条目：当 base requirement.md 带并入标记且行逐格相等。"""
    change = next((node for node in (first, second) if node.parent.name == "changes"), None)
    other = next((node for node in (first, second) if node != change), None)
    if change is None or other is None or other != base:
        return False
    if [cell.strip() for cell in first_row] != [cell.strip() for cell in second_row]:
        return False
    if requirement_type(change) != "需求变更":
        return False
    if read_requirement_fields(change).get("状态") != "已收口":
        return False
    try:
        text = (base / "requirement.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    from _support.fact_writeback import extract_merged_change_markers
    info = extract_merged_change_markers(text, change.name)
    return not info["malformed"] and not info["conflict"] and info["count"] == 1


EXEMPTION_REL = Path("reviews") / "legacy-increment-landing.md"
EXEMPTION_COLUMNS = ("path", "type", "判定", "证据", "处置", "责任人", "复核期限")
EXEMPTION_TYPES = ("需求变更", "缺陷", "unknown")
EXEMPTION_KINDS = ("top_level_change", "top_level_bug", "legacy_changes_dir",
                   "legacy_bugs_dir", "orphan_link")
EXEMPTION_ACTIONS = ("保留只读", "人工归并", "废弃")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _exemption_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    """豁免表首个含 path + 判定 表头的 (列名, 数据行)。"""
    lines = strip_fences(path.read_text(encoding="utf-8", errors="replace")).splitlines()
    for start, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        columns = _cells(line)
        if "path" not in columns or "判定" not in columns:
            continue
        rows: list[list[str]] = []
        for raw in lines[start:]:
            if not raw.strip().startswith("|"):
                if rows:
                    break
                continue
            cells = _cells(raw)
            if all(set(cell) <= set("-: ") for cell in cells):
                continue
            rows.append(cells)
        return columns, (rows[1:] if rows else [])
    return [], []


def _exemptions(assets_root: Path, res: Result) -> tuple[dict[str, dict[str, str]], bool]:
    """读豁免表做 WARN 标注；不搬文件、不改文件。返回 (按 path 索引, 表是否存在)。"""
    table = assets_root / EXEMPTION_REL
    if not table.is_file() or table.is_symlink():
        return {}, False
    try:
        columns, rows = _exemption_rows(table)
    except OSError as exc:
        res.add("exemption:table", "WARN", f"{EXEMPTION_REL} 不可读：{exc}")
        return {}, True
    if not columns:
        res.add("exemption:table", "WARN",
                f"{EXEMPTION_REL} 缺表头（需含 path / 判定）")
        return {}, True
    index = {name: columns.index(name) for name in EXEMPTION_COLUMNS if name in columns}
    missing = [name for name in EXEMPTION_COLUMNS if name not in index]
    issues: list[str] = []
    if missing:
        issues.append("缺列 " + "/".join(missing))
    entries: dict[str, dict[str, str]] = {}
    for number, row in enumerate(rows, start=2):
        values = {name: (row[index[name]] if index[name] < len(row) else "")
                  for name in index}
        rel = values.get("path", "")
        if not rel:
            issues.append(f"第 {number} 行缺 path")
            continue
        problems = []
        if values.get("type") not in EXEMPTION_TYPES:
            problems.append("type 非法")
        if values.get("判定") not in EXEMPTION_KINDS:
            problems.append("判定 非法")
        if not values.get("证据"):
            problems.append("缺证据")
        if values.get("处置") not in EXEMPTION_ACTIONS:
            problems.append("处置 非法")
        if not values.get("责任人"):
            problems.append("缺责任人")
        raw_date = values.get("复核期限", "")
        try:
            deadline = date.fromisoformat(raw_date)
        except ValueError:
            deadline = None
            problems.append("复核期限 非法")
        if problems:
            issues.append(f"{rel}：" + "、".join(problems))
        entries[rel] = {**values, "_deadline": deadline.isoformat() if deadline else ""}
    if issues:
        res.add("exemption:table", "WARN", f"{EXEMPTION_REL}：" + "；".join(issues))
    return entries, True


def _legacy_suffix(rel: str, entries: dict[str, dict[str, str]],
                   table_exists: bool, expected_type: str | None = None) -> str:
    if not table_exists:
        return f"；豁免：未签认（缺 {EXEMPTION_REL.as_posix()}）"
    entry = entries.get(rel)
    if entry is None:
        return "；豁免：未签认（豁免表无此行）"
    if expected_type is not None and entry.get("type") != expected_type:
        return (f"；豁免：type 不一致（表={entry.get('type')}，"
                f"实况={expected_type}）")
    deadline = entry.get("_deadline")
    if not deadline:
        return "；豁免：行不完整（见 exemption:table WARN）"
    if date.fromisoformat(deadline) < date.today():
        return f"；豁免：已过期（复核期限 {deadline}）"
    return (f"；豁免：已签认（处置={entry.get('处置')}，"
            f"责任人={entry.get('责任人')}，复核期限={deadline}）")


def _lineage_item_ids(base: Path) -> set[str]:
    ids: set[str] = set()
    for node in requirement_lineage_nodes(base):
        items = node / ITEMS_FILE
        if not items.is_file() or items.is_symlink():
            continue
        try:
            ids.update(_item_ids(items.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return ids


def _check_items(node: Path, node_rel: str, res: Result) -> None:
    items = node / ITEMS_FILE
    if not items.is_file() or items.is_symlink():
        res.add(f"items:{node_rel}", "FAIL", f"{node_rel} 缺 items.md（节点级逐字转录）")
        return
    try:
        text = items.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        res.add(f"items:{node_rel}", "FAIL", f"{node_rel} items.md 不可读：{exc}")
        return
    rows = _table_rows(text)
    match = re.search(r"^条目总数[：:]\s*(\d+)", strip_fences(text), re.MULTILINE)
    if match is None:
        res.add(f"items:{node_rel}", "FAIL",
                f"{node_rel} items.md 缺「条目总数」声明")
    elif len(rows) != int(match.group(1)):
        res.add(f"items:{node_rel}", "FAIL",
                f"{node_rel} items.md 行数 {len(rows)} ≠ 声明总数 {match.group(1)}")


def _field(node: Path, key: str) -> str:
    """节点 requirement.md 的单行字段（`基线需求状态` 不在共享 11 键内）。"""
    doc = node / "requirement.md"
    try:
        text = strip_fences(doc.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return ""
    match = re.search(rf"^\*\*{re.escape(key)}\*\*[：:][ \t]*(.*?)[ \t]*$",
                      text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _check_node(root: Path, base: Path, node: Path, container: str,
                lineage_ids: set[str], res: Result) -> None:
    node_rel = node.relative_to(root).as_posix()
    expected = INCREMENT_KIND[container]
    kind = requirement_type(node)
    if NODE_ID_PATTERNS[container].fullmatch(node.name) is None:
        res.add(f"name:{node_rel}", "FAIL",
                f"{node_rel} 目录名不符合 {container} 节点编号形态")
    if kind != expected:
        res.add(f"type:{node_rel}", "FAIL",
                f"{node_rel} 类型 {kind!r} 与容器 {container}（{expected}）不匹配")
    fields = read_requirement_fields(node)
    related = fields.get("关联需求")
    match = REQUIREMENT_RELATED_RE.fullmatch(related or "")
    if not related:
        res.add(f"related:{node_rel}", "FAIL",
                f"{node_rel} 缺关联需求（须指向物理父 base）")
    elif match is None:
        res.add(f"related:{node_rel}", "FAIL",
                f"{node_rel} 关联需求形态非法：{related!r}")
    elif match.group("slug") != base.name:
        res.add(f"related:{node_rel}", "FAIL",
                f"{node_rel} 关联需求 {related!r} 的 base "
                f"{match.group('slug')!r} ≠ 物理父 {base.name!r}")
    elif match.group("container"):
        ref_node = base / match.group("container") / match.group("node")
        if not ref_node.is_dir() or not (ref_node / "requirement.md").is_file():
            res.add(f"related:{node_rel}", "FAIL",
                    f"{node_rel} 关联节点不存在：{related!r}")
        elif match.group("item") not in lineage_ids:
            res.add(f"related:{node_rel}", "FAIL",
                    f"{node_rel} 关联条目不存在于谱系：{related!r}")
    elif match.group("item") not in lineage_ids:
        res.add(f"related:{node_rel}", "FAIL",
                f"{node_rel} 关联条目不存在于谱系：{related!r}")
    baseline = _field(node, "基线需求状态")
    if baseline not in ALLOWED_STATUSES:
        res.add(f"baseline:{node_rel}", "FAIL",
                f"{node_rel} 基线需求状态非法：{baseline or '缺失'!r}")
    base_status = read_requirement_fields(base).get("状态")
    if base_status == "候选":
        res.add(f"baseline:{node_rel}", "FAIL",
                f"{node_rel} 挂在候选态 base {base.name!r}：候选 base 不允许增量节点")
    elif base_status not in ALLOWED_STATUSES:
        res.add(f"baseline:{node_rel}", "FAIL",
                f"{node_rel} 物理父 base {base.name!r} 状态 "
                f"{base_status or '缺失'} 非法（须为已确认/已拆/已收口）")
    record = node / RECORD_FILE
    if not record.is_file() or record.is_symlink():
        res.add(f"record:{node_rel}", "FAIL",
                f"{node_rel} 缺 record.json（变更/缺陷分诊台账）")
    for nested in INCREMENT_CONTAINERS:
        nested_dir = node / nested
        if nested_dir.exists() or nested_dir.is_symlink():
            res.add(f"nested:{node_rel}", "FAIL",
                    f"{node_rel} 内嵌 {nested}/：增量节点不得再嵌节点容器")
    _check_items(node, node_rel, res)


def validate_node(root: Path, node: Path) -> Result:
    """单节点即时门（RFC §7.1 触发面）：只校验 req_root 自身，不扫全仓。

    写路径（`atlas change`/`atlas bug` 落盘后、`workflow verify` 评审前）用它，
    避免「同 base 的其它历史坏节点」连坐暂停无关卡片；全仓判定仍由 `validate` 承担。
    返回空 SKIP（req_root 不是增量节点，例如 base 卡）时调用方不阻断。
    """
    res = Result()
    root = Path(root).resolve()
    raw = Path(node)
    container = raw.parent.name
    if container not in INCREMENT_CONTAINERS:
        res.add("scope", "SKIP", f"{raw} 不在 changes/bugs 容器下：跳过增量谱系门")
        return res
    try:
        node_rel = raw.resolve().relative_to(root).as_posix()
    except (OSError, ValueError):
        node_rel = str(raw)
    if raw.is_symlink():
        res.add(f"node:{node_rel}", "FAIL", f"{node_rel} 为 symlink：拒绝目录逃逸")
        return res
    if not raw.is_dir():
        res.add(f"node:{node_rel}", "FAIL", f"{node_rel} 不是目录")
        return res
    doc = raw / "requirement.md"
    if doc.is_symlink() and NODE_ID_PATTERNS[container].fullmatch(raw.name):
        res.add(f"doc-symlink:{node_rel}", "FAIL",
                f"{node_rel}/requirement.md 为 symlink：拒绝目录逃逸")
        return res
    if not doc.is_file() or doc.is_symlink():
        res.add(f"legacy-material:{node_rel}", "WARN",
                f"{node_rel} 无 requirement.md：旧来源材料语义（{container}/ 只作节点容器）")
        return res
    base = raw.parent.parent.resolve()
    resolved = raw.resolve()
    _check_node(root, base, resolved, container, _lineage_item_ids(base), res)
    return res


def validate_base(root: Path, base: Path, *,
                  res: Result | None = None,
                  exemptions: dict | None = None,
                  table_exists: bool = False) -> Result:
    """校验单个 base 的容器/子节点 symlink、节点结构及同谱系跨节点 `R-NN` 唯一性。"""
    root = Path(root).resolve()
    base = Path(base).resolve()
    if res is None:
        res = Result()
    base_rel = base.relative_to(root).as_posix()
    lineage_ids = _lineage_item_ids(base)
    for container in INCREMENT_CONTAINERS:
        container_dir = base / container
        if not container_dir.exists() and not container_dir.is_symlink():
            continue
        if container_dir.is_symlink():
            res.add(f"container:{base_rel}/{container}", "FAIL",
                    f"{base_rel}/{container} 为 symlink：拒绝目录逃逸")
            continue
        if not container_dir.is_dir():
            res.add(f"container:{base_rel}/{container}", "WARN",
                    f"{base_rel}/{container} 不是目录")
            continue
        for child in sorted(container_dir.iterdir()):
            child_rel = child.relative_to(root).as_posix()
            if child.is_symlink():
                res.add(f"node:{child_rel}", "FAIL",
                        f"{child_rel} 为 symlink：拒绝目录逃逸")
                continue
            if not child.is_dir():
                res.add(f"node:{child_rel}", "WARN",
                        f"{child_rel} 放在 {container}/ 下但不是节点目录")
                continue
            doc = child / "requirement.md"
            if (doc.is_symlink()
                    and NODE_ID_PATTERNS[container].fullmatch(child.name)):
                res.add(f"doc-symlink:{child_rel}", "FAIL",
                        f"{child_rel}/requirement.md 为 symlink：拒绝目录逃逸")
                continue
            if not doc.is_file() or doc.is_symlink():
                suffix = (_legacy_suffix(child_rel, exemptions, table_exists, "unknown")
                          if exemptions is not None else "")
                res.add(f"legacy-material:{child_rel}", "WARN",
                        f"{child_rel} 无 requirement.md：旧来源材料语义"
                        f"（{container}/ 只作节点容器）" + suffix)
                continue
            _check_node(root, base, child, container, lineage_ids, res)

    seen: dict[str, tuple[Path, list[str]]] = {}
    for node in requirement_lineage_nodes(base):
        items = node / ITEMS_FILE
        if not items.is_file() or items.is_symlink():
            continue
        try:
            text = items.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        node_rel = node.relative_to(root).as_posix()
        node_seen: set[str] = set()
        for row in _table_rows(text):
            if not row or not row[0].strip():
                continue
            item_id = row[0].strip()
            if item_id in node_seen:
                res.add(f"lineage:{base_rel}", "FAIL",
                        f"节点内条目 ID 重复：{item_id}（{node_rel}）")
                continue
            node_seen.add(item_id)
            if item_id in seen:
                prev_node, prev_row = seen[item_id]
                if _is_merged_duplicate(base, prev_node, node, prev_row, row):
                    continue
                prev_rel = prev_node.relative_to(root).as_posix()
                res.add(f"lineage:{base_rel}", "FAIL",
                        f"谱系条目 ID 复用：{item_id}（{prev_rel} / {node_rel}）")
            else:
                seen[item_id] = (node, row)
    return res


def validate(root: Path) -> Result:
    res = Result()
    try:
        layout = load_layout(root)
    except LayoutError as exc:
        res.add("项目布局配置", "FAIL", str(exc))
        return res
    root = Path(root).resolve()
    requirements = layout.assets_root / "requirements"
    if not requirements.is_dir() or requirements.is_symlink():
        res.add("increment_lineage", "SKIP", "无 requirements/ 资产根")
        return res
    try:
        bases = iter_requirement_bases(root)
    except (LayoutError, OSError) as exc:
        res.add("increment_lineage", "FAIL", f"资产根不可读：{exc}")
        return res
    exemptions, table_exists = _exemptions(layout.assets_root, res)

    for base in bases:
        base_rel = base.relative_to(root).as_posix()
        kind = requirement_type(base)
        if kind in ("需求变更", "缺陷"):
            res.add(f"legacy:{base_rel}", "WARN",
                    f"{base_rel} 旧顶层{kind}节点（永久 WARN：不搬迁、不设截止期）"
                    + _legacy_suffix(base_rel, exemptions, table_exists, kind)
                    + "；处置指引：新节点请落 <base>/changes/<CHG-id>/ 或 <base>/bugs/<BUG-id>/"
                    "（旧顶层为历史留档，atlas 不提供搬迁命令，见 QUEUE 第二档）")
        validate_base(root, base, res=res, exemptions=exemptions, table_exists=table_exists)
    return res


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = validate(Path(args.root))
    if args.json:
        print(json.dumps({"status": result.status, "checks": result.checks},
                         ensure_ascii=False, indent=2))
    else:
        for item in result.checks:
            print(f"[{item['status']}] {item['check']} —— {item['detail']}")
        print(f"结果：{result.status}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
