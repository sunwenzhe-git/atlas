#!/usr/bin/env python3
"""Atlas Workflow Plan —— 大任务拆解与任务卡结构化生成引擎 (Phase Plan)。

职责：
1. 读取业务需求输入（文本/Markdown，或需求落点 `<assets_root>/requirements/<slug>/`，
   RFC-20261122-03），结合项目单源事实表（产品事实、AC、架构透镜 FRAS）；
2. 按需求节点 `split.md` 拆分声明（RFC-20261221-02；表 `| 组 | 条目 | 依赖 | 标题 |`）
   拆分为平级工作单元清单（Task DAG，严禁无限深度的子任务树；默认各卡互相独立、
   可并行派发，先后关系由 split.md 依赖列显式声明）；无 split.md 时单卡；
3. 生成符合 Atlas 契约规范的任务卡（`prd.md`，带 `atlas-acceptance:` 与四列 Confirmed 表）
   及元数据描述（`task.json`）。

纯标准库实现。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import uuid
from datetime import date, datetime
from pathlib import Path

# 本模块会被**按文件路径**加载（`solution_task._write_task_card` 等），此时包根不在
# `sys.path` 上，下面两行裸导入会报 `ModuleNotFoundError`——#86：`atlas solution task
# create --apply` 自 v0.4.0-beta.8 起在真实入口直接崩、任务卡不落盘。与
# `solution_e2e.py` 同款自引导（issue #86 / RFC-20261214-02 R9）。
if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _support.layout import LayoutError, load_layout  # noqa: E402
from _support.prd_tables import STRUCT_LIST_HEAD, UNVER_LIST_HEAD  # noqa: E402

AC_RE = re.compile(r"(?<![A-Za-z0-9_-])AC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2,3}(?![A-Za-z0-9_-])")
# 比 AC_RE 更宽的探测族：用于发现非法词形 / 截断 / 方案层 token（RFC-20261221-02）
AC_LOOSE_RE = re.compile(r"\bAC-[A-Za-z0-9][A-Za-z0-9_-]*-\d+[A-Za-z0-9_-]*\b")
# 成员仓 validate_task_card 的合法词形（域级 3 位单段；方案层单独识别并过滤）
AC_VALID_CARD_RE = re.compile(
    r"^AC-(?:(?:SOLUTION|CONTRACT)-\d{3}|(?!SOLUTION-|CONTRACT-)[A-Z][A-Z0-9_]*-\d{3})$")
AC_DOMAIN_CARD_RE = re.compile(r"^AC-(?!SOLUTION-|CONTRACT-)[A-Z][A-Z0-9_]*-\d{3}$")
AC_PLAN_CARD_RE = re.compile(r"^AC-(?:SOLUTION|CONTRACT)-\d{3}$")
DEP_LINE_RE = re.compile(r"^\s*依赖[:：]")
SPLIT_DOC_FILE = "split.md"
SPLIT_GROUP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,15}$")
UNIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
# 诊断用：旧拆卡语法（`### 标题` / `1.` / `- [ ]`）的行首标记计数。
LAYOUT_MARKER_RE = re.compile(r"^(?:###\s+|\d+\.\s+|-\s*\[[ xX]\]\s*)(.+)$")
BARE_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
ARCHIVE_DIR = "archive"  # `.atlas/tasks/archive/<YYYY-MM>/<ID>/`：已收口任务归档区（issue #70）
ARCHIVE_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class PlanError(ValueError):
    """输入或规划预检错误。"""


AC_LINE_RE = re.compile(r"^[ \t]*atlas-acceptance:[ \t]*(.+?)\s*$")
NONE_RE = re.compile(
    r"^none(?:[（(](.*?)[）)])?$", re.S)
CARD_KV_RE = re.compile(r"(\w+)\s*=\s*([^；;]+)")


def strip_card_ignored(text: str) -> str:
    """去围栏代码块与 HTML 注释块（I5）；保留行结构以便报行号。"""
    return strip_fences(text, card=True)


def accepted_acs(text: str) -> tuple[str | None, list[str], dict, int]:
    """返回 `(raw, acs, none_fields, line_no)`；`raw is None` = 无专用行。"""
    cleaned = strip_card_ignored(text)
    for index, line in enumerate(cleaned.splitlines(), 1):
        m = AC_LINE_RE.match(line)
        if not m:
            continue
        raw = m.group(1).strip()
        none = NONE_RE.match(raw)
        if none:
            fields = {k: v.strip() for k, v in CARD_KV_RE.findall(none.group(1) or "")}
            return raw, [], fields, index
        tokens = [t.strip() for t in re.split(r"[,，、]", raw) if t.strip()]
        return raw, tokens, {}, index
    return None, [], {}, 0


_AC_SECTION_RE = re.compile(r"^(?:[五5][、.．]\s*)?(?:验收|AC\b)")
_AC_LIST_TITLES = tuple(h.split(" ", 1)[1] for h in (STRUCT_LIST_HEAD, UNVER_LIST_HEAD))
_AC_REFERENCE_RE = re.compile(
    r"^(?:已?退役|历史(?:引用)?|不可验|引用|变更记录)(?:\s*AC)?(?:\s*(?:清单|列表|记录|表))?(?:$|[\s（(:：])")


def _is_excluded_acs_heading(title: str) -> bool:
    # 只排除清单标题，不把「设备退役管理」等业务名称当作退役声明。
    plain = re.sub(r"^(?:\d+(?:\.\d+)*[、.．]?\s*)?(?:AC\s+)?", "", _plain_title(title))
    # 显式标注也可放在标题末尾，如「验收标准（已退役）」。
    labels = [plain, *re.findall(r"[（(]([^（）()]+)[）)]", plain)]
    return any(label.strip().startswith(_AC_LIST_TITLES) or _AC_REFERENCE_RE.match(label.strip())
               for label in labels)


def defined_acs(text: str) -> set[str]:
    """认验收定义表及旧版无表头的定义行，引用清单与其它章节的表不注册 AC。"""
    return {cid for cid, _ in ac_definition_rows(text)}


def ac_definition_rows(text: str):
    """保留定义行号和重复项，供进度查询定位原文。"""
    lines = strip_card_ignored(text).splitlines()
    # 有验收节时只认该节；否则允许首个二级标题前的旧式独立表。
    in_section = not any(_AC_SECTION_RE.match(m[1]) for line in lines
                         if (m := re.match(r"^ {0,3}##\s+(.+)", line)))
    legacy = in_section
    excluded_level: int | None = None
    in_table: bool | None = None
    for number, line in enumerate(lines, 1):
        heading = re.match(r"^ {0,3}(#{1,6})\s+(.+)", line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            in_table = None
            if excluded_level is not None and level <= excluded_level:
                excluded_level = None
            if excluded_level is None and _is_excluded_acs_heading(title):
                excluded_level = level
            if level == 2:
                in_section = bool(_AC_SECTION_RE.match(title))
            continue
        cells = _split_md_row(line)
        if not cells:
            in_table = None
            continue
        if excluded_level is not None or not in_section or len(cells) < 2:
            continue
        cid = cells[0].strip("` ")
        is_id = AC_RE.fullmatch(cid) or AC_DOMAIN_CARD_RE.fullmatch(cid)
        if in_table is None:
            # 独立旧表的第二列名可自定义，但退役与引用表不定义 AC。
            column = cells[1]
            header = (legacy and cid == "AC ID") or (
                cid in {"AC ID", "AC"} and column.startswith(("场景", "描述", "验收", "断言")))
            reference = re.search(r"退役|历史|引用|不可验|结构类|变更记录", column)
            in_table = bool(is_id or (header and column and not reference))
        if in_table and is_id and cells[1]:
            yield cid, number


def scan_known_acs(root: Path) -> dict[str, str]:
    """扫描项目内所有已知的 AC ID 及来源文件相对路径。"""
    root = root.resolve()
    try:
        lay = load_layout(root)
    except LayoutError:
        return {}
    dirs = [lay.facts_dir]
    legacy = lay.assets_root / "prd"
    if legacy != lay.facts_dir and legacy.is_dir():
        dirs.append(legacy)
    acs: dict[str, str] = {}
    for base in dirs:
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = str(p.relative_to(root)).replace("\\", "/")
            for ac_id in sorted(defined_acs(text)):
                acs.setdefault(ac_id, rel)
    return acs


def _check_group_acyclic(tasks: list[dict]) -> None:
    """组内依赖图无环校验；成环 ⇒ PlanError（环路径入报错）。

    账本侧 `load_tasks` 对已写坏的卡也有拓扑成环兜底，本检查把拦截
    前移到落卡之前，环不进账本。
    """
    graph: dict[str, list[str]] = {t["id"]: list(t.get("depends_on") or []) for t in tasks}
    state = dict.fromkeys(graph, 0)  # 0 未访 / 1 在栈 / 2 已定
    for start in graph:
        if state[start]:
            continue
        state[start] = 1
        path = [start]
        stack = [(start, iter(graph[start]))]
        while stack:
            node, edges = stack[-1]
            advanced = False
            for nxt in edges:
                if state[nxt] == 1:
                    cycle = path[path.index(nxt):] + [nxt]
                    raise PlanError("任务依赖成环：" + " → ".join(cycle))
                if state[nxt] == 0:
                    state[nxt] = 1
                    path.append(nxt)
                    stack.append((nxt, iter(graph[nxt])))
                    advanced = True
                    break
            if not advanced:
                state[node] = 2
                path.pop()
                stack.pop()


def _plain_title(text: str) -> str:
    """任务标题归一：去 Markdown 装饰（`#` / `**` / `__` / 反引号 / 尾井号）。"""
    value = str(text).strip()
    value = re.sub(r"^#{1,6}\s*", "", value)
    value = value.replace("**", "").replace("__", "").replace("`", "")
    value = re.sub(r"\s*#{1,6}\s*$", "", value)
    return re.sub(r"\s+", " ", value).strip()


def count_layout_markers(text: str) -> int:
    """旧排布语法（`###` / `N.` / 勾选框）的行首标记数——只用于单卡提示，不参与拆卡。"""
    return sum(1 for line in strip_fences(text).splitlines()
               if LAYOUT_MARKER_RE.match(line.strip()))


def _heading_title(text: str) -> str | None:
    """落点确认稿的标题：首个 `#`/`##` 标题的纯文本（围栏示例不参与）。"""
    for line in strip_fences(text).splitlines():
        match = re.match(r"^#{1,2}\s+(.+?)\s*$", line)
        if match:
            title = _plain_title(match.group(1))
            if title:
                return title
    return None


def _split_md_row(line: str) -> list[str] | None:
    """解析一行 Markdown 表：支持 `\\|` 转义，返回单元格（去首尾空白）。"""
    s = line.strip()
    if not s.startswith("|"):
        return None
    cells: list[str] = []
    cur: list[str] = []
    i, n = 1, len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n and s[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail or not cells:
        cells.append(tail)
    return cells


def _node_items_map(req_root: Path, *, strict: bool = True) -> dict[str, str]:
    """本节点自己 items.md 的条目 ID → 原文列文本（与 verify 同 first_table 口径）。"""
    items_file = Path(req_root) / "items.md"
    if items_file.is_symlink() or not items_file.is_file():
        return {}
    try:
        raw = items_file.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        if strict:
            raise PlanError(f"items.md 不可读：{items_file}（{exc}）") from exc
        return {}
    from _support.workflow_verify import first_table  # 惰性导入避免循环依赖
    rows = first_table(strip_fences(raw), ("原文",))
    if not rows:
        if strict:
            raise PlanError(f"本节点 items.md 缺含「原文」列的表：{items_file}")
        return {}
    header = rows[0]
    src_idx = next((i for i, c in enumerate(header) if "原文" in c), None)
    if src_idx is None:
        if strict:
            raise PlanError(f"本节点 items.md 缺「原文」列：{items_file}")
        return {}
    out: dict[str, str] = {}
    for row in rows[1:]:
        if not row:
            continue
        iid = row[0].strip()
        if not iid:
            continue
        txt = row[src_idx].strip() if len(row) > src_idx else ""
        if iid not in out:
            out[iid] = txt
    return out


def requirement_item_ids(req_root: Path) -> list[str] | None:
    """本节点全部条目 ID（键序 = `items.md` 表序），供非 split 单卡默认预填领取表
    （RFC-20270101-01 子案 A）。条目表不可解析 ⇒ None 并点名——空骨架自带零领取标记，
    不点名就等于机器代写「本卡不承接需求条目」。
    """
    try:
        ids = list(_node_items_map(req_root, strict=True))
        if not ids:
            raise PlanError(f"{req_root / 'items.md'} 缺失或无可领取条目")
        return ids
    except PlanError as exc:
        print(f"WARN（需求落点）: 条目表不可解析，领取表回退空骨架：{exc}", file=sys.stderr)
        return None


def _item_in_other_nodes(req_root: Path, eid: str) -> str | None:
    """只读搜索谱系其他节点，判断条目是否属于另一节点（用于跨节点报错）。"""
    try:
        nodes = requirement_lineage_nodes(req_root)
        own = Path(req_root).resolve()
    except OSError:
        return None
    for node in nodes:
        try:
            if node.resolve() == own:
                continue
        except OSError:
            pass
        if eid in _node_items_map(node, strict=False):
            return str(node)
    return None


def load_requirement_split(req_root: Path) -> dict | None:
    """读取并校验需求节点自己的 split.md 拆分声明；无文件 ⇒ None。

    返回 {"groups": [{id,title,entries,depends_on}], "items": {id: 原文}}。
    所有解析/校验错误 fail-closed 为 PlanError（exit 2）。
    """
    req_root = Path(req_root)
    path = req_root / SPLIT_DOC_FILE
    if path.is_symlink():
        raise PlanError(f"拆分声明 {SPLIT_DOC_FILE} 不得是 symlink：{path}")
    if not path.exists():
        return None
    if not path.is_file():
        raise PlanError(f"拆分声明 {SPLIT_DOC_FILE} 不是普通文件：{path}")
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise PlanError(f"拆分声明不可读：{path}（{exc}）") from exc
    lines = strip_fences(raw).splitlines()
    header_idxs = [i for i, ln in enumerate(lines)
                   if _split_md_row(ln) == ["组", "条目", "依赖", "标题"]]
    if not header_idxs:
        raise PlanError("拆分声明缺表头：须为 `| 组 | 条目 | 依赖 | 标题 |`（4 列固定）")
    if len(header_idxs) > 1:
        raise PlanError("拆分声明只能有一张「| 组 | 条目 | 依赖 | 标题 |」表")
    start = header_idxs[0]
    sep_idx = start + 1
    sep_cells = _split_md_row(lines[sep_idx]) if sep_idx < len(lines) else None
    if (not sep_cells or len(sep_cells) != 4
            or not all(re.fullmatch(r":?-{1,}:?", c or "") and "-" in (c or "")
                       for c in sep_cells)):
        raise PlanError("拆分声明表头后缺合法分隔行（| --- | --- | --- | --- |）")
    raw_rows: list[tuple[int, list[str]]] = []
    i = sep_idx + 1
    while i < len(lines):
        s = lines[i].strip()
        if not s.startswith("|"):
            break
        cells = _split_md_row(lines[i])
        if cells is None or len(cells) != 4:
            raise PlanError(f"拆分声明表第 {i + 1} 行列数≠4：须为 `| 组 | 条目 | 依赖 | 标题 |`")
        raw_rows.append((i + 1, cells))
        i += 1
    if not raw_rows:
        raise PlanError("拆分声明表无数据行（至少 1 组）")
    items_file = req_root / "items.md"
    own_items = _node_items_map(req_root, strict=True)
    groups: list[dict] = []
    seen_ids: set[str] = set()
    for line_no, cells in raw_rows:
        gid = cells[0].strip()
        if not SPLIT_GROUP_ID_RE.fullmatch(gid):
            raise PlanError(
                f"拆分声明第 {line_no} 行组 id 非法：{gid!r}（须匹配 [A-Za-z0-9][A-Za-z0-9._-]{{0,15}}）")
        if gid in seen_ids:
            raise PlanError(f"拆分声明组 id 重复：{gid}")
        seen_ids.add(gid)
        entries_raw = cells[1].strip()
        if entries_raw in ("", "—", "-"):
            raise PlanError(f"拆分声明组 {gid} 的条目列为空：每组至少引用 1 个本节点 items.md 条目 ID")
        tokens = [tok for tok in re.split(r"[，,、;；\s]+", entries_raw) if tok]
        if not tokens:
            raise PlanError(f"拆分声明组 {gid} 的条目列为空：每组至少引用 1 个本节点 items.md 条目 ID")
        entries: list[str] = []
        for eid in tokens:
            if eid in entries:
                continue
            if re.search(r"[\s#]", eid):
                raise PlanError(f"拆分声明组 {gid} 条目 ID 含空白或 `#`：{eid!r}")
            if eid not in own_items:
                other = _item_in_other_nodes(req_root, eid)
                if other is not None:
                    raise PlanError(
                        f"拆分声明组 {gid} 引用的条目「{eid}」属于节点 {other}，本落点卡不得跨节点领取")
                if not items_file.is_file() or items_file.is_symlink():
                    raise PlanError(
                        f"拆分声明组 {gid} 引用条目 {eid}，但本节点缺 items.md（{req_root}）")
                raise PlanError(
                    f"拆分声明组 {gid} 引用的条目「{eid}」不在本节点 items.md 中（幽灵条目）")
            entries.append(eid)
        title = _plain_title(cells[3])
        if not title:
            raise PlanError(f"拆分声明组 {gid} 的标题为空")
        deps_raw = cells[2].strip()
        if deps_raw in ("", "—", "-"):
            dep_tokens: list[str] = []
        else:
            dep_tokens = [tok for tok in re.split(r"[，,、;；\s]+", deps_raw) if tok]
        groups.append({"id": gid, "title": title, "entries": entries,
                       "dep_tokens": dep_tokens, "line": line_no})
    if len(groups) == 1 and groups[0]["dep_tokens"]:
        raise PlanError("拆分声明只有 1 组，依赖列必须为空（无其他组可依赖）")
    gids = {g["id"] for g in groups}
    for g in groups:
        deps: list[str] = []
        for tok in g["dep_tokens"]:
            if tok == g["id"]:
                raise PlanError(f"拆分声明组 {g['id']} 不能依赖自身")
            if tok not in gids:
                raise PlanError(
                    f"拆分声明组 {g['id']} 的依赖「{tok}」不在本表声明的组中"
                    f"（已有组：{'、'.join(sorted(gids))}）")
            if tok not in deps:
                deps.append(tok)
        g["depends_on"] = deps
    _check_group_acyclic([{"id": g["id"], "depends_on": g["depends_on"]} for g in groups])
    return {"groups": groups, "items": own_items}


def _reject_dependency_line(text: str) -> None:
    for line in text.splitlines():
        if DEP_LINE_RE.match(line):
            raise PlanError(
                "单卡模式不支持「依赖：」声明：拆分关系请写入需求节点的 split.md 拆分声明"
                "（RFC-20261221-02）；或改写措辞避开行首保留字「依赖：」")


def decompose_requirement(root: Path, requirement_text: str, unit: str, *,
                          split: dict | None = None,
                          root_mode: bool = False,
                          skipped_acs: list[dict] | None = None,
                          explicit_ac_out: list[bool] | None = None) -> list[dict]:
    """将需求文本解析为结构化的任务单元列表 (Task DAG)。

    RFC-20261221-02：
    - `split is None` ⇒ 单卡，排版只打提示；行首「依赖：」仍 PlanError（改指 split.md）；
    - `split` 非空（需求节点 split.md）⇒ 按组拆卡（≥2 组 `<unit>-01..NN`、1 组 `<unit>`），
      组间依赖由 split.md 依赖列显式声明；AC 只取组标题 + 引用条目 items.md 原文列
      命中且过校验器词形的域级 token。

    返回列表中的每一项包含：
    - id: 任务唯一标识
    - title: 任务简述
    - acs: 关联的 AC 列表
    - depends_on: 前置依赖任务 ID 列表
    - affected_domains: 涉及的业务域
    - details: 任务详细说明

    `skipped_acs`（RFC-20261229-01 子案 D）：传入列表则收集被判为不变声明、未认领的
    AC（`[{ac, line, snippet}]`），供 plan JSON 透出；不写入 task.json。
    `explicit_ac_out`（RFC-20261231-03 子案 H）：可选单元素结果列表，显式声明模式
    写 True、旧启发式/split 写 False（可被调用方复用，避免重复解析）。
    """
    if not UNIT_RE.fullmatch(unit):
        raise PlanError(f"unit「{unit}」含有不合法字符")

    text = requirement_text.strip()
    if split is None:
        if not text:
            raise PlanError("需求文本为空，无法进行任务分解")
        _reject_dependency_line(text)
        known_acs = scan_known_acs(root)
        declaration = parse_ac_declarations(requirement_text, known_acs)
        if declaration is not None:
            # 显式声明模式（RFC-20261231-03 子案 H）：只认声明，不跑旧词表启发式。
            claims = declaration["claims"]
            explicit_skipped: list[dict] = []
            for ac in declaration["references"]:
                explicit_skipped.append({
                    "ac": ac,
                    "line": declaration["reference_line"],
                    "snippet": declaration["reference_snippet"][:80],
                })
                print(
                    f"提示（AC 声明）: 第 {declaration['reference_line']} 行"
                    f"「**{AC_REFERENCE_FIELD}**：」声明 {ac} 仅作参照、未计入本卡 acs",
                    file=sys.stderr)
            if skipped_acs is not None:
                skipped_acs.extend(explicit_skipped)
            title = _heading_title(text) or unit
            if explicit_ac_out is not None:
                explicit_ac_out.append(True)
            return [{
                "id": unit,
                "title": title,
                "acs": claims,
                "depends_on": [],
                "affected_domains": _card_affected_domains(
                    root, claims, requirement_text),
                "details": text,
            }]
        skipped: list[dict] = []
        if explicit_ac_out is not None:
            explicit_ac_out.append(False)
        mentioned_acs = _mentioned_acs(text, known_acs, skipped=skipped)
        _warn_skipped_acs(skipped)
        if skipped_acs is not None:
            skipped_acs.extend(skipped)
        title = _heading_title(text) or unit
        details = text
        item_acs = mentioned_acs
        single_task = {
            "id": unit,
            "title": title,
            "acs": item_acs,
            "depends_on": [],
            "affected_domains": _card_affected_domains(root, item_acs, requirement_text),
            "details": details,
        }
        return [single_task]

    known_acs = scan_known_acs(root)
    declaration_entries = _ac_declaration_entries(requirement_text)
    if declaration_entries:
        first = declaration_entries[0]
        raise PlanError(
            f"需求确认稿第 {first['line']} 行含显式 AC 声明（「**{first['key']}**：」），"
            "与 split.md 拆分声明冲突：全局声明不会自动分配给各拆卡组。请二选一："
            "删除单卡声明行（拆卡继续在组标题或引用条目 items.md 原文列声明 AC），"
            "或删除 split.md 改用单卡显式声明")
    if explicit_ac_out is not None:
        explicit_ac_out.append(False)
    groups = split["groups"]
    items_map = split["items"]
    referenced: set[str] = set()
    for g in groups:
        referenced.update(g["entries"])
    unreferenced = [iid for iid in items_map if iid not in referenced]
    if unreferenced:
        print("WARN（拆分声明）: items.md 条目未被任何组引用：" + "、".join(unreferenced),
              file=sys.stderr)
    idx_by_gid = {g["id"]: i for i, g in enumerate(groups, 1)}

    def _card_id(gid: str) -> str:
        return unit if len(groups) == 1 else f"{unit}-{idx_by_gid[gid]:02d}"

    flagged: set[str] = set()
    skipped: list[dict] = []
    tasks: list[dict] = []
    for g in groups:
        title_tokens = set(AC_LOOSE_RE.findall(g["title"]))
        item_text = "\n".join(items_map.get(eid, "") for eid in g["entries"])
        item_tokens = set(AC_LOOSE_RE.findall(item_text))
        for tok in sorted(title_tokens | item_tokens):
            src = "组标题" if tok in title_tokens else "items.md 原文列"
            valid_form = AC_VALID_CARD_RE.fullmatch(tok) is not None
            if not valid_form or tok not in known_acs:
                flagged.add(tok)
                print(f"WARN（拆分声明）: AC {tok} 词形非法或不在产品事实/PRD 已知 AC"
                      f"（来自 {src}；不计入 acs）", file=sys.stderr)
            elif AC_PLAN_CARD_RE.fullmatch(tok):
                flagged.add(tok)
                print(f"WARN（拆分声明）: 方案层 AC {tok}（来自 {src}）不自动计入 split 组卡 acs"
                      "（需 solution.md acs: 投影声明）", file=sys.stderr)
        source_text = g["title"] + "\n" + item_text
        group_skipped: list[dict] = []
        item_acs = [tok for tok in _mentioned_acs(source_text, known_acs, skipped=group_skipped)
                    if AC_DOMAIN_CARD_RE.fullmatch(tok) and tok not in flagged]
        for item in group_skipped:
            # split 提取源是「组标题 + items.md 原文列」的拼接文本：行号相对该拼接源。
            skipped.append({**item, "group": g["id"]})
        tasks.append({
            "id": _card_id(g["id"]),
            "title": g["title"],
            "acs": item_acs,
            "depends_on": [_card_id(d) for d in g["depends_on"]],
            "affected_domains": _card_affected_domains(root, item_acs, requirement_text),
            "details": "",
            "split_group": g["id"],
            "split_entries": list(g["entries"]),
        })
    _check_group_acyclic(tasks)
    # 正文里的不变声明不经组认领：同样不进「未被任何组认领」的口径矛盾 WARN；已被某个组
    # 认领的 AC 不重复列进 skipped（否则 `skipped_acs` 与 `task.acs` 自相矛盾——落刀批审查 m1）。
    claimed_acs = {ac for t in tasks for ac in t["acs"]}
    seen = {item["ac"] for item in skipped}
    for item in _ac_claim_skips(text, known_acs):
        if item["ac"] not in seen and item["ac"] not in claimed_acs:
            seen.add(item["ac"])
            skipped.append(item)
    _warn_skipped_acs(skipped)
    if skipped_acs is not None:
        skipped_acs.extend(skipped)
    _warn_unclaimed_acs(known_acs, text, [ac for t in tasks for ac in t["acs"]],
                        excluded=flagged | {item["ac"] for item in skipped})
    return tasks


def _ac_present(ac: str, text: str) -> bool:
    """AC token 边界匹配：`AC-HOME-01` 不命中 `AC-HOME-011`（M330）。"""
    return re.search(r"(?<![A-Za-z0-9_-])" + re.escape(ac) + r"(?![A-Za-z0-9_-])",
                     text) is not None


# AC 认领判定的两个闭集（RFC-20261229-01 子案 D-2）——代码常量是唯一真相源；
# `rings/facts/reference.md` §12.3 只写规则与常量指针，不抄词表。
AC_INVARIANT_PHRASES = (
    "语义不变", "行为不变", "逻辑不变", "保持不变", "维持不变",
    "保持原样", "维持原状", "不做修改", "不修改", "不改动", "不改",
    "非本卡范围", "非范围", "不在本卡", "不在范围", "范围外",
    "不涉及", "不受影响", "不影响",
    # RFC-20261230-01 子案 B（issue #158）：参照 / 基准 / 非承接措辞
    "回归基准", "回归参照", "保持现状", "维持现状",
    "仅作对照", "仅作参照", "仅作参考", "不重验", "不承接",
)
# 有界否定正则（整段剥离，防内部「修改/变更」泄漏成肯定动词）：
# - 字符类排除全部切句符与顿号（`window` 用 `，` 连接分句），上限 8 字 ⇒ 无 ReDoS、不跨分句；
# - `不做任何修改` / `不在本次修改范围` 等带修饰语的否定句整段吞掉。
AC_INVARIANT_EXTRA_PATTERNS = (
    r"不受[^。；;，,、\n]{0,24}?影响",
    r"不[做作](?:任何)?(?:修改|改动|变更)",
    r"不在(?:本卡|本次|当前)?(?:修改|改动|变更)?范围",
    r"非(?:本卡|本次|当前)?范围",
)
AC_CLAIM_VERBS = (
    "实现", "修改", "新增", "支持", "满足", "覆盖", "完成", "交付", "重构", "重写",
    "优化", "调整", "修复", "变更", "扩展", "微调", "收紧", "放宽", "缩短", "延长",
    "减少", "增加", "替换", "删除",
    # 落刀批 fresh-context 审查 M1：r3 词集漏掉常见修改 / 替换 / 删改 / 开关表达，
    # 「AC-X 语义不变，仅把超时上限改为 5s」这类真实认领句被误跳（= acs 缩水）。
    # 宁多认不漏认：多收只会多认领（回到修复前的行为），漏收才会缩小 E2E 红门范围。
    "改为", "改成", "变为", "变成", "改变", "换为", "换成", "换回", "补上", "补充",
    "补齐", "引入", "接入", "升级", "提升", "迁移", "移动", "合并", "并入", "整合",
    "拆分", "拆成", "重命名", "改名", "移除", "去掉", "去除", "撤销", "清理", "修正",
    "修订", "更正", "纠正", "更新", "更改", "启用", "开启", "禁用", "关闭", "切换",
    "下线", "上线", "取消", "添加", "追加", "加上", "改造", "重做",
    # 单字：覆盖「只调阈值 / 加一个字段 / 删掉 / 换个写法 / 补字段 / 拆开」等省略式
    "调", "改", "换", "删", "补", "加", "拆",
)
# 裸「不变」须后接结尾 / 右括号（分句内分隔符已被切掉），排除「不变量 / 不变式」。
# 有界否定正则放最前：整段优先剥离，避免「不受本次修改影响」里的「修改」外泄为动词。
_AC_INVARIANT_RE = re.compile("|".join((
    *AC_INVARIANT_EXTRA_PATTERNS,
    *sorted((*AC_INVARIANT_PHRASES, r"不变(?=$|[)）\]】])"), key=len, reverse=True),
)))
# 「修改」负向后行同时排除「不」与「做」；长词优先于单字（先剥离不变短语再查动词）。
_AC_CLAIM_VERB_RE = re.compile("|".join(
    r"(?<![不做])修改" if verb == "修改" else verb
    for verb in sorted(AC_CLAIM_VERBS, key=len, reverse=True)))
_AC_CLAUSE_RE = re.compile(r"[^。；;，,\n]+")
_AC_CLAUSE_WITH_SEP_RE = re.compile(r"([^。；;，,\n]+)([。；;，,\n]*)")
_AC_SENTENCE_SEPS = frozenset("。；;\n")
# RFC-20261231-02 子案 G（#181，DR1 修订 D245 子案 E）：多字「不+认领动词」对整个
# 剥离触发词后的窗口生效（单字动词不通配，避免误剥；`不调` 等单字否定维持保守认领）。
# 罕见双重否定（如「保持现状，但不代表不修改超时」）可能被跳过，依赖 `skipped_acs` 人工复核。
_AC_NEGATED_CLAIM_RE = re.compile(
    r"不(?:" + "|".join(
        sorted((v for v in AC_CLAIM_VERBS if len(v) >= 2), key=len, reverse=True)
    ) + r")"
)


def _strip_ac_non_claims(window: str) -> str:
    """先剥离触发短语，再在整个窗口内剥离多字否定认领动词（trigger 优先）。"""
    stripped = _AC_INVARIANT_RE.sub("", window)
    return _AC_NEGATED_CLAIM_RE.sub("", stripped)


def _ac_claim_skips(text: str, candidates: list[str]) -> list[dict]:
    """返回被判为不变 / 非范围 / 参照否定声明、不该认领的 AC：`[{ac, line, snippet}]`。

    切分：按 `。；;，,` 与换行切分句并保留分隔符流，`|` 不切（表格里 AC 单元格与描述
    单元格同窗）；空白分句的句界分隔符回并到前一条保留分句，绝不丢失句界。
    **AC 归属窗口** = 含该 AC 的分句 + 其后连续不含候选 AC 且未跨句界（`。；;\n`）的
    逗号级分句。窗口命中否定短语（字面词表或有界正则）∧ 剥离命中段与多字否定认领
    动词后不命中肯定认领动词 ⇒ 不认领；同一 AC 任一窗口认领即认领（宁多认不漏认：
    `task.json.acs` 缩水会缩小 finish 的 E2E 红门检查范围）。
    已知边界：单字否定（如「不调」）维持保守认领；罕见双重否定可能跳过，须复核 `skipped_acs`。
    """
    present = [ac for ac in candidates if _ac_present(ac, text)]
    if not present:
        return []
    clauses: list[list] = []
    for m in _AC_CLAUSE_WITH_SEP_RE.finditer(text):
        body, sep = m.group(1).strip(), m.group(2)
        if body:
            clauses.append([m.start(), body, sep])
        elif clauses and sep:
            clauses[-1][2] += sep
    tokens_in = [[ac for ac in present if _ac_present(ac, clause)] for _, clause, _ in clauses]
    skipped: list[dict] = []
    for ac in present:
        first_skipped: tuple[int, str] | None = None
        claimed = False
        for index, tokens in enumerate(tokens_in):
            if ac not in tokens:
                continue
            end = index + 1
            while (end < len(clauses)
                   and not tokens_in[end]
                   and not any(ch in clauses[end - 1][2] for ch in _AC_SENTENCE_SEPS)):
                end += 1
            window = "，".join(clause for _, clause, _ in clauses[index:end])
            if not _AC_INVARIANT_RE.search(window) or _AC_CLAIM_VERB_RE.search(
                    _strip_ac_non_claims(window)):
                claimed = True
                break
            if first_skipped is None:
                first_skipped = (clauses[index][0], clauses[index][1])
        if not claimed and first_skipped is not None:
            start, clause = first_skipped
            skipped.append({"ac": ac, "line": text.count("\n", 0, start) + 1,
                            "snippet": clause[:80]})
    return skipped


def _warn_skipped_acs(skipped: list[dict]) -> None:
    """被跳过的 AC 提及 ⇒ stderr WARN（可见信号；不写入 task.json）。

    split 组来源（带 `group`）的行号相对「组标题 + items.md 原文列」拼接源；正文来源相对需求落点。
    """
    for item in skipped:
        if item.get("group"):
            where = f"组 {item['group']} 第 {item['line']} 行（行号相对「组标题 + items.md 原文列」拼接源）"
            source = "split 提取源"
        else:
            where = f"第 {item['line']} 行"
            source = "需求落点"
        print(f"WARN（AC 认领）: {item['ac']} 的提及被判为不变声明/参照声明，未计入本卡 acs："
              f"{where}「{item['snippet']}」（{source}）；"
              f"若本卡确需认领，请把认领单独写一行（如「实现 {item['ac']} …」）",
              file=sys.stderr)


def _mentioned_acs(text: str, candidates: list[str], *,
                   skipped: list[dict] | None = None) -> list[str]:
    """需求文本认领的 AC：分句窗口判定（`_ac_claim_skips`），不变/参照否定声明不认领。"""
    skips = _ac_claim_skips(text, candidates)
    if skipped is not None:
        skipped.extend(skips)
    skip_ids = {item["ac"] for item in skips}
    return [ac for ac in candidates if ac not in skip_ids and _ac_present(ac, text)]


def _warn_unclaimed_acs(known_acs, requirement_text: str,
                        claimed: list[str], *, excluded: set[str] | None = None) -> None:
    """需求正文提到、但没有任何组认领的 AC ⇒ stderr WARN（不置红）。"""
    if not requirement_text.strip():
        return
    skip = excluded or set()
    unclaimed = [ac for ac in known_acs
                 if ac not in skip and _ac_present(ac, requirement_text)
                 and ac not in claimed]
    if unclaimed:
        print("WARN（拆分声明）: 确认稿提到的 AC 未被任何组认领："
              + "、".join(unclaimed)
              + "（split 提取源 = 组标题 + items.md 原文列；"
              "确认稿 AC 责任列不参与，请在组标题点名）",
              file=sys.stderr)


def resolve_ac_domains(root: Path, acs: list[str]) -> list[str]:
    """按 AC 定义所在域文件反查真实域 slug（RFC-20261229-01 子案 D-1）。

    只认 `facts_dir` **直属**的 `<slug>-facts.md`；`README.md`、子目录、legacy `prd/`
    来源不算域文件——反查不到的 AC 不产 slug 并 stderr WARN。plan 落卡与
    `_support/recall.py` 的派工清单同用本函数，不再按 AC 编号中段猜域。

    「直属」按**真实路径**判（两侧都 resolve）：facts 根本身是项目内的符号链接时照常反查
    （落刀批审查 m2）；事实根或域文件经符号链接逃出项目根 ⇒ 不算直属（fail-closed）。
    """
    root = Path(root).resolve()
    if not acs:
        return []
    try:
        lay = load_layout(root)
        facts_real = lay.facts_dir.resolve()
        facts_real.relative_to(root)  # 事实根须在项目内
    except (LayoutError, OSError, ValueError):
        lay = None
        facts_real = None
    known = scan_known_acs(root)
    domains: set[str] = set()
    unresolved: list[str] = []
    for ac in acs:
        source = Path(known.get(ac) or "")
        match = re.fullmatch(r"(.+)-facts\.md", source.name)
        try:
            direct = lay is not None and match and (root / source).resolve().parent == facts_real
        except OSError:
            direct = False
        if direct:
            domains.add(match.group(1))
        else:
            unresolved.append(ac)
    if unresolved:
        print("WARN（AC 域反查）: AC 定义不在 facts 根直属的 `<slug>-facts.md`，无法反查域 slug："
              + "、".join(unresolved)
              + "；请在 **affected_domains**：机器行显式声明", file=sys.stderr)
    return sorted(domains)


def _fences_stripped(text: str) -> str:
    """围栏剥离；围栏未闭合时按原文取值（围栏错误的 die 归 `read_requirement_fields` 的调用面）。"""
    try:
        return strip_fences(text)
    except PlanError:
        return text


def _card_affected_domains(root: Path, acs: list[str], requirement_text: str) -> list[str]:
    """任务卡 `affected_domains` 取值：域归属以机器行为准，反查只作带 WARN 的建议默认值。

    机器行键在有值 ⇒ 机器行（顿号 / 逗号切分）；键在值空 ⇒ 已声明空 `[]`，不反查；
    键缺 ⇒ `resolve_ac_domains` 反查 + WARN「建议值」；反查不到 ⇒ `[]`。
    """
    raw = _requirement_fields_from_text(_fences_stripped(requirement_text)).get("affected_domains")
    if raw is not None:
        return _parse_domain_list(raw)
    domains = resolve_ac_domains(root, acs)
    if domains:
        print("WARN（AC 域反推）: 机器行缺 **affected_domains**：，由 AC 定义所在域反推"
              "（建议值）：" + "、".join(domains) + "；请在机器行显式确认", file=sys.stderr)
    return domains


def render_prd_markdown(task: dict) -> str:
    """渲染符合 validate_task_card 校验契约的 prd.md。"""
    acs_str = ", ".join(task["acs"]) if task["acs"] else "none"
    lines = [
        f"# 任务需求卡 — {task['title']}",
        "",
        f"**任务编号**：`{task['id']}`  ",
        f"**前置依赖**：`{', '.join(task['depends_on']) if task['depends_on'] else '无'}`  ",
        f"**影响业务域**：`{', '.join(task['affected_domains']) if task['affected_domains'] else '通用'}`",
        "",
        "<!-- ATLAS:START -->",
        f"atlas-acceptance: {acs_str}",
        "<!-- ATLAS:END -->",
        "",
        "## 1. 任务背景与目标",
        task.get("details") or "根据需求完成相应模块改动及验收测试。",
        "",
        "## 2. 确认口径与证据台账 (Confirmed)",
        "",
        "| 确认项 | 确认口径 | 证据状态 | 证据指针 |",
        "|---|---|---|---|",
    ]
    if task["acs"]:
        for ac in task["acs"]:
            lines.append(f"| 验收基准 {ac} | 满足对应断言并经独立审查通过 | pending | N/A |")
    else:
        lines.append(f"| 功能实现 | 代码实现符合既有规范且测试绿灯 | pending | N/A |")

    lines.extend([
        "",
        "## 3. 变更范围与完成定义",
        "- 核对实现范围和未跟踪文件，完成独立审查。",
        "- 跑项目测试、工具链和适用验收，保留实际执行凭据。`verify` 默认不跑项目测试。",
        f"- `atlas workflow progress --unit {task['id']}` 只读查看记录，不能替代测试或验收。",
        "- 如有特殊完成条件，在本节补充。",
        "",
    ])
    return "\n".join(lines)


def atomic_write_json(path: Path, data: dict) -> None:
    """任务账本写入必须原子：写临时文件后 os.replace，避免半截 JSON。"""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


REQUIREMENT_ITEMS_FILE = "requirement-items.md"
COVERAGE_MATRIX_FILE = "coverage-matrix.md"
# 需求落点（RFC-20261122-03）：`<assets_root>/requirements/<slug>/`
REQUIREMENT_DOC_FILE = "requirement.md"
REQUIREMENT_TYPES = ("初始需求", "需求变更", "缺陷", "跨仓子需求")
# 增量节点容器（RFC-20261202-01）：changes/ = 需求变更，bugs/ = 缺陷。
INCREMENT_CONTAINERS = ("changes", "bugs")
NODE_ID_PATTERNS = {
    "changes": re.compile(r"^CHG-\d{8}-\d{2}$"),
    "bugs": re.compile(r"^BUG-\d{8}-\d{2}$"),
}
INCREMENT_KIND = {"changes": "需求变更", "bugs": "缺陷"}
ARCHIVE_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
REQUIREMENT_RELATED_RE = re.compile(
    r"^(?P<slug>[A-Za-z0-9][A-Za-z0-9._-]{0,63})"
    r"(?:/(?P<container>changes|bugs)/(?P<node>[A-Za-z0-9][A-Za-z0-9._-]{0,63}))?"
    r"#(?P<item>R-\d{2,3})$")
CLAIM_NONE_MARKER = "不承接需求条目"


def detect_requirement_root(ref: Path, root: Path | None = None) -> Path | None:
    """`--requirement` 落点模式判定：实体目录/文件，或唯一归档实体。"""
    ref = Path(ref)
    if ref.is_dir() and (ref / REQUIREMENT_DOC_FILE).is_file():
        return ref
    if ref.is_file() and ref.name == REQUIREMENT_DOC_FILE:
        return ref.parent
    if root is not None:
        try:
            return resolve_requirement_root(root, ref)
        except (LayoutError, OSError):
            return None
    return None


def _strip_inline_comments(line: str, depth: int) -> tuple[str, int]:
    """注释可跨行嵌套；只有行内配对的反引号能保护注释标记。"""
    out: list[str] = []
    start = pos = 0
    while pos < len(line):
        pattern = r"<!--|-->" if depth else r"<!--|(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)"
        match = re.compile(pattern).search(line, pos)
        if not match:
            break
        pos = match.end()
        if match[0] == "<!--":
            if not depth:
                out.append(line[start:match.start()])
            depth += 1
        elif match[0] == "-->":
            depth -= 1
            start = pos
    if not depth:
        out.append(line[start:])
    return "".join(out), depth


def strip_fences(text: str, *, require_closed: bool = False, card: bool = False) -> str:
    """剥离 Markdown 围栏；关闭必须同字符且长度不短于开启。"""
    out: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    comment_depth = 0

    def fence_match(line: str) -> re.Match[str] | None:
        if card:
            line = line.lstrip()
            if fence_char is None:
                # 仅起始围栏可直接跟在列表标记之后。
                line = re.sub(r"^(?:(?:[-+*]|[0-9]{1,9}[.)])[ \t]+)+", "", line)
        match = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        # 反引号围栏的说明不能再含反引号，单行代码片段不打开新块。
        if card and match and match[1][0] == "`" and "`" in match[2]:
            return None
        return match

    for line in text.splitlines():
        match = fence_match(line)
        # 注释和代码块互不解析对方的开闭符。
        if card and fence_char is None and (comment_depth or (not match and "<!--" in line)):
            line, comment_depth = _strip_inline_comments(line, comment_depth)
            match = fence_match(line)
        if fence_char is None:
            if match:
                fence_char = match.group(1)[0]
                fence_len = len(match.group(1))
                out.append("")
            else:
                out.append(line)
            continue
        if (match and match.group(1)[0] == fence_char
                and len(match.group(1)) >= fence_len and not match.group(2).strip()):
            fence_char = None
            fence_len = 0
        out.append("")
    if require_closed and fence_char is not None:
        raise PlanError("Markdown 代码围栏未闭合，无法安全判断章节边界")
    return "\n".join(out)


# ── 单卡显式 AC 声明（RFC-20261231-03 子案 H / P5）──
# 新键只从「首个 H1 后、首个正文小节前连续元数据区」读取，不进 REQUIREMENT_FIELD_KEYS
# （避免正文/围栏示例开模式，也不截断旧 fact_snapshot 段）。
AC_CLAIM_FIELD = "认领 AC"
AC_REFERENCE_FIELD = "参照 AC"
AC_DECLARATION_FIELD_KEYS = (AC_CLAIM_FIELD, AC_REFERENCE_FIELD)
_AC_DECL_H1_RE = re.compile(r"^#[ \t]+\S")
_AC_DECL_HEADING_RE = re.compile(r"^#{1,6}[ \t]+\S")
_AC_DECL_META_RE = re.compile(r"^\*\*([^*]+)\*\*[：:]")


def _requirement_ac_declaration_region(
        text: str) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """返回 `(元数据区行, 正文行)`，均按去围栏后 1-based 行号。

    数据区边界：首个 H1 之后、首个正文小节（ATX 标题）之前；只收连续元数据行
    （`**key**：`、HTML 注释、fact_snapshot 映射续行、空行），遇普通正文即停。
    围栏由 `strip_fences` 剥离为等行号空行，示例不能开模式。
    """
    try:
        cleaned = strip_fences(text)
    except PlanError:
        cleaned = text
    if cleaned.startswith("\ufeff"):
        cleaned = cleaned[1:]
    lines = cleaned.splitlines()
    h1_idx = next((i for i, ln in enumerate(lines) if _AC_DECL_H1_RE.match(ln)), None)
    if h1_idx is None:
        return [], [(i + 1, ln) for i, ln in enumerate(lines)]
    region: list[tuple[int, str]] = []
    i = h1_idx + 1
    snapshot_mode = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            region.append((i + 1, line))
            snapshot_mode = False
            i += 1
            continue
        if _AC_DECL_HEADING_RE.match(line):
            break
        if stripped.startswith("<!--"):
            region.append((i + 1, ""))
            if "-->" not in stripped:
                i += 1
                while i < len(lines):
                    region.append((i + 1, ""))
                    if "-->" in lines[i]:
                        i += 1
                        break
                    i += 1
            else:
                i += 1
            snapshot_mode = False
            continue
        match = _AC_DECL_META_RE.match(line)
        if match:
            region.append((i + 1, line))
            snapshot_mode = match.group(1).strip() == "fact_snapshot"
            i += 1
            continue
        if snapshot_mode and ("sha256:" in line or "：" in line or ":" in line):
            region.append((i + 1, line))
            i += 1
            continue
        break
    region_nos = {no for no, _ in region}
    body = [(idx + 1, ln) for idx, ln in enumerate(lines)
            if idx != h1_idx and (idx + 1) not in region_nos]
    return region, body


def _ac_entries_from_region(region: list[tuple[int, str]]) -> list[dict]:
    entries: list[dict] = []
    for line_no, line in region:
        match = _AC_DECL_META_RE.match(line)
        if not match:
            continue
        key = match.group(1).strip()
        if key not in AC_DECLARATION_FIELD_KEYS:
            continue
        entries.append({"key": key, "value": line[match.end():].strip(),
                        "line": line_no, "raw": line.strip()})
    return entries


def _ac_declaration_entries(text: str) -> list[dict]:
    """从元数据区取 `**认领 AC**` / `**参照 AC**` 原始条目（保序，含重复行）。"""
    region, _ = _requirement_ac_declaration_region(text)
    return _ac_entries_from_region(region)


def _parse_ac_declaration_value(entry: dict, known_acs: dict[str, str]) -> list[str]:
    key, value, line_no = entry["key"], entry["value"], entry["line"]
    if value == "":
        hint = (f"建议零认领写「**{AC_CLAIM_FIELD}**：无」" if key == AC_CLAIM_FIELD
                else "建议无需参照时省略该行；空值不合法")
        raise PlanError(f"确认稿第 {line_no} 行「**{key}**：」空值（值为空）；{hint}")
    tokens: list[str] = []
    for part in re.split(r"[,，]", value):
        tok = part.strip()
        if not tok:
            raise PlanError(
                f"确认稿第 {line_no} 行「**{key}**：」存在空项；建议按中英文逗号分隔 AC，"
                "勿留多余逗号或空项")
        tokens.append(tok)
    if "无" in tokens:
        if len(tokens) != 1:
            raise PlanError(
                f"确认稿第 {line_no} 行「**{key}**：」的「无」不得与其他 AC 混写"
                "（禁止「无」混写）；建议全不声明只写「无」")
        return []
    deduped: list[str] = []
    for tok in tokens:
        if tok not in deduped:
            deduped.append(tok)
    for tok in deduped:
        if AC_PLAN_CARD_RE.fullmatch(tok):
            raise PlanError(
                f"确认稿第 {line_no} 行「**{key}**：」含方案层 AC「{tok}」；建议方案层 AC 沿用"
                " solution.md acs: 专属投影，不得经此字段声明或降级")
        if AC_DOMAIN_CARD_RE.fullmatch(tok) is None:
            raise PlanError(
                f"确认稿第 {line_no} 行「**{key}**：」的「{tok}」非已知域级 AC 词形"
                "（须形如 AC-<DOMAIN>-NNN）；建议核对编号与分隔符（中英文逗号）后重填")
        if tok not in known_acs:
            raise PlanError(
                f"确认稿第 {line_no} 行「**{key}**：」的「{tok}」不在产品事实/PRD 已知 AC 中"
                "（未知 AC）；建议先定义该 AC 或改填已知编号")
    return deduped


def parse_ac_declarations(text: str, known_acs: dict[str, str]) -> dict | None:
    """解析单卡显式 AC 声明；无任一新键 ⇒ None（走旧启发式）。

    返回 `{claims, references, claim_line, reference_line, reference_snippet}`；
    重键/缺认领键/空值/空项/无混写/非域级词形/方案层/未知/集合相交/正文漏覆盖
    均抛 PlanError（带行号与建议）。
    """
    region, body_lines = _requirement_ac_declaration_region(text)
    entries = _ac_entries_from_region(region)
    if not entries:
        return None
    by_key: dict[str, list[dict]] = {}
    for entry in entries:
        by_key.setdefault(entry["key"], []).append(entry)
    for key, items in by_key.items():
        if len(items) > 1:
            raise PlanError(
                f"确认稿第 {items[1]['line']} 行「**{key}**：」重键：重复声明"
                f"（首次在第 {items[0]['line']} 行）；建议只保留一行")
    claim_entry = (by_key.get(AC_CLAIM_FIELD) or [None])[0]
    ref_entry = (by_key.get(AC_REFERENCE_FIELD) or [None])[0]
    if claim_entry is None:
        assert ref_entry is not None
        raise PlanError(
            f"确认稿第 {ref_entry['line']} 行声明了「**{AC_REFERENCE_FIELD}**：」但缺少"
            f"「**{AC_CLAIM_FIELD}**：」（认领键必有）；建议显式声明写出认领键，零认领写"
            f"「**{AC_CLAIM_FIELD}**：无」")
    claims = _parse_ac_declaration_value(claim_entry, known_acs)
    references = (_parse_ac_declaration_value(ref_entry, known_acs)
                  if ref_entry is not None else [])
    ref_set = set(references)
    for ac in claims:
        if ac in ref_set:
            raise PlanError(
                f"确认稿第 {ref_entry['line']} 行：「{ac}」同时出现在"
                f"「**{AC_CLAIM_FIELD}**」（第 {claim_entry['line']} 行）与"
                f"「**{AC_REFERENCE_FIELD}**」（第 {ref_entry['line']} 行）"
                "（集合相交）；建议同一 AC 只归入一栏，删去误写项")
    covered = set(claims) | ref_set
    uncovered: list[tuple[int, str]] = []
    for ac in sorted(known_acs):
        if AC_DOMAIN_CARD_RE.fullmatch(ac) is None or ac in covered:
            continue
        hit = next((no for no, ln in body_lines if _ac_present(ac, ln)), None)
        if hit is not None:
            uncovered.append((hit, ac))
    if uncovered:
        uncovered.sort()
        detail = "；".join(f"第 {no} 行「{ac}」" for no, ac in uncovered)
        raise PlanError(
            f"确认稿正文已知候选未被「**{AC_CLAIM_FIELD}**」或"
            f"「**{AC_REFERENCE_FIELD}**」任一栏覆盖：{detail}；建议补入声明行"
            "（认领或仅参照）或移出正文")
    return {
        "claims": claims,
        "references": references,
        "claim_line": claim_entry["line"],
        "reference_line": ref_entry["line"] if ref_entry is not None else 0,
        "reference_snippet": ref_entry["raw"] if ref_entry is not None else "",
    }


def read_requirement_fields(req_root: Path) -> dict[str, str]:
    """读取需求落点首部元数据；围栏示例不参与。

    键集 = 首部元数据全 11 键（RFC-20261128-01 第一批契约 + B2 机器面扩展）。
    对旧键消费方是零破坏超集（全部 `.get()` 旧键）；新键重复行取首现、不判重复；
    `fact_snapshot` 是多行映射，单行正则天然只抓首行——本层对它的全部机器语义
    = 键存在与否（值取首行余文、永不结构化，结构校验归第三批，坑三红线）。
    """
    doc = Path(req_root) / REQUIREMENT_DOC_FILE
    if not doc.is_file() or doc.is_symlink():
        return {}
    return _requirement_fields_from_text(
        strip_fences(doc.read_text(encoding="utf-8", errors="replace")))


def _requirement_fields_from_text(text: str) -> dict[str, str]:
    """围栏已剥离的确认稿文本 ⇒ 首部元数据键值（`read_requirement_fields` 的文本形态）。"""
    fields: dict[str, str] = {}
    for key in REQUIREMENT_FIELD_KEYS:
        # `[ \t]` 不跨行：`\s*` 会吞掉换行、让空值行捕获到下一行内容（坑三
        # 「键在值空容忍」被毒值破坏——B2 修复；旧五键非空值行为逐字节不变）。
        match = re.search(rf"^\*\*{re.escape(key)}\*\*[：:][ \t]*(.*?)[ \t]*$",
                          text, re.MULTILINE)
        if match:
            fields[key] = match.group(1).strip()
    return fields


def requirement_type(req_root: Path) -> str:
    """缺省类型为初始需求；显式非法值原样返回，不得静默默认。"""
    return read_requirement_fields(req_root).get("类型") or "初始需求"


# ── 需求变更包机器面（RFC-20261128-01-B2：只读软校验，WARN 不写回）──

REQUIREMENT_FIELD_KEYS = (
    "类型", "关联需求", "状态", "结论", "证据",
    "primary_domain", "affected_domains", "affects_global_fact",
    "fact_snapshot", "parent_requirement", "slice_disposition",
    "跨仓来源",
)
GLOBAL_FACT_KEY = "__global__"
GLOBAL_FACT_FLAG_VALUES = ("是", "否")
SLICE_DISPOSITIONS = ("active", "cancelled", "superseded")
# 状态门控（坑一：存量/新建机器不可区分 ⇒ 判据只能状态门控）。
# plan 含已拆 = 有意加严（已拆态重拆卡是常见路径），超出矩阵存量行字面处如实声明。
PLAN_GATE_STATUSES = ("已确认", "已拆")
VERIFY_GATE_STATUSES = ("已确认", "已拆")


def _global_fact_snapshot_segment(text: str) -> str:
    """`fact_snapshot` 有界段落：自键行起，终止于三者最先出现——
    ①下一个键行（键 = REQUIREMENT_FIELD_KEYS 全 11 键，映射行任何书写风格
    不参与终止，防加粗域键行截断段落产生假 WARN）②首个 ATX 标题行 ③EOF。
    判定基面 = strip_fences 后文本（与 read_requirement_fields 同基）。
    这是子键存在判据（`__global__` 在不在段内），不是结构校验，不越坑三。
    """
    key_line_re = re.compile(r"^\*\*([^*]+)\*\*[：:]")
    heading_re = re.compile(r"^#{1,6}\s")
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        match = key_line_re.match(line)
        if match and match.group(1).strip() == "fact_snapshot":
            start = i
            break
    if start is None:
        return ""
    segment: list[str] = [lines[start]]
    for line in lines[start + 1:]:
        match = key_line_re.match(line)
        if match and match.group(1).strip() in REQUIREMENT_FIELD_KEYS:
            break
        if heading_re.match(line):
            break
        segment.append(line)
    return "\n".join(segment)


def requirement_change_package_findings(root: Path, req_root: Path,
                                        phase: str) -> list[str]:
    """变更包字段完整性 + 值面一致性 WARN 判据（RFC-20261128-01-B2）。

    门控总则：字段与值面 WARN 同面同门控——plan 对 {已确认,已拆}、verify 对
    {已拆} 且作用域=本卡落点（非全仓）；状态行缺失/非法/候选/已收口 ⇒ 零输出；
    归档回落实体（位于 requirements/archive/）优先于状态 ⇒ 一律零输出
    （归档不可变，不催人编辑归档文件补字段）。
    缺陷豁免仅限两条键缺 WARN（矩阵：缺陷可缺省、需回写时必填，回写判据归
    第三批收口门）；值面一致性 WARN 对缺陷照常生效。WARN 不入记账、不改退出码。
    """
    root = Path(root)
    req_root = Path(req_root)
    doc = req_root / REQUIREMENT_DOC_FILE
    if not doc.is_file() or doc.is_symlink():
        return []
    try:
        base = _requirements_base(root)
        if "archive" in req_root.resolve().relative_to(base).parts:
            return []
    except (LayoutError, ValueError, OSError):
        return []
    fields = read_requirement_fields(req_root)
    status = fields.get("状态")
    if status not in ("已确认", "已拆", "已收口"):
        return []
    gate = PLAN_GATE_STATUSES if phase == "plan" else VERIFY_GATE_STATUSES
    if status not in gate:
        return []
    if fields.get("类型") == "跨仓子需求":
        return []
    defect = fields.get("类型") == "缺陷"
    findings: list[str] = []
    if "affected_domains" not in fields and not defect:
        findings.append("变更包元数据缺「**affected_domains**：」——已确认态必填"
                        "（RFC-20261128-01 生效矩阵），请补字段")
    if "fact_snapshot" not in fields and not defect:
        findings.append("变更包元数据缺「**fact_snapshot**：」——已确认态必填"
                        "（RFC-20261128-01 生效矩阵），请补字段")
    flag = fields.get("affects_global_fact")
    if flag is not None and flag not in GLOBAL_FACT_FLAG_VALUES:
        findings.append(f"「**affects_global_fact**」值非法：{flag!r}"
                        "（闭集 是/否；显式非法值不得静默默认）")
    if flag == "是":
        segment = _global_fact_snapshot_segment(strip_fences(doc.read_text(
            encoding="utf-8", errors="replace")))
        if GLOBAL_FACT_KEY not in segment:
            findings.append("「**affects_global_fact**：是」但 fact_snapshot 未登记 "
                            "__global__ 快照（§12.6：是 ⇒ 必须同时提供 __global__ "
                            "快照与全局 delta）")
    disposition = fields.get("slice_disposition")
    if disposition is not None and disposition not in SLICE_DISPOSITIONS:
        findings.append(f"「**slice_disposition**」值非法：{disposition!r}"
                        "（闭集 active/cancelled/superseded）")
    if disposition is not None and "parent_requirement" not in fields:
        findings.append("声明了「**slice_disposition**」但缺「**parent_requirement**：」"
                        "——子需求必须声明父需求（§12.9）")
    parent = fields.get("parent_requirement")
    if parent is not None and REQUIREMENT_RELATED_RE.fullmatch(parent) is None:
        findings.append(f"「**parent_requirement**」格式非法：{parent!r}"
                        "（须为 <slug>#R-NN）")
    return findings


def requirement_change_package_summary(root: Path, req_root: Path) -> dict:
    """变更包元数据摘要（plan/verify JSON 透传；形态钉死）。

    `affected_domains`：键缺 ⇒ null；键在值空 ⇒ []（已声明空）；有值 ⇒ 顿号/
    逗号切分的 slug 列表。归档回落实体带 `archived: true`；其余键缺省 ⇒ null。
    直填模式无落点，调用面不构造本对象（键恒缺）。
    """
    fields = read_requirement_fields(req_root)
    raw_domains = fields.get("affected_domains")
    if raw_domains is None:
        domains: list[str] | None = None
    else:
        domains = [d.strip() for d in re.split(r"[、,，]", raw_domains) if d.strip()]
    archived = False
    try:
        base = _requirements_base(Path(root))
        archived = "archive" in Path(req_root).resolve().relative_to(base).parts
    except (LayoutError, ValueError, OSError):
        archived = False
    return {
        "slug": Path(req_root).resolve().name,
        "status": fields.get("状态"),
        "primary_domain": fields.get("primary_domain"),
        "affected_domains": domains,
        "affects_global_fact": fields.get("affects_global_fact"),
        "has_fact_snapshot": "fact_snapshot" in fields,
        "parent_requirement": fields.get("parent_requirement"),
        "slice_disposition": fields.get("slice_disposition"),
        "archived": archived,
    }


def format_requirement_change_package_summary(summary: dict) -> str:
    """人读汇总行：键缺省的项不打印，不写「未知」。"""
    parts = []
    if summary.get("primary_domain"):
        parts.append(f"主域 {summary['primary_domain']}")
    domains = summary.get("affected_domains") or []
    if domains:
        parts.append("影响域 " + "、".join(domains))
    if summary.get("affects_global_fact"):
        parts.append(f"全局={summary['affects_global_fact']}")
    if summary.get("parent_requirement"):
        parts.append(f"父需求 {summary['parent_requirement']}")
    if summary.get("slice_disposition"):
        parts.append(f"切片 {summary['slice_disposition']}")
    return "需求变更包：" + (" / ".join(parts) if parts else "元数据未登记")


REQUIREMENTS_INDEX_FILE = "_index.md"
REQUIREMENTS_INDEX_BEGIN = "<!-- atlas:requirements-index begin -->"
REQUIREMENTS_INDEX_END = "<!-- atlas:requirements-index end -->"


def _parse_domain_list(raw: str | None) -> list[str]:
    """`affected_domains` 机器行取值：顿号/逗号分隔单行；键在值空 ⇒ []。"""
    if not raw:
        return []
    return [d.strip() for d in re.split(r"[、,，]", raw) if d.strip()]


def write_requirements_index(root: Path) -> str | None:
    """刷新 `requirements/_index.md` 按域派生索引（RFC-20261128-01-B2）。

    派生导航视图，非真相源、不作判据输入（权威 = requirement.md）；状态列
    可能滞后——刷新只在 plan 落点模式触发，不声明自动保鲜。标记对三态：
    段存在 ⇒ 原地替换；无标记 ⇒ 追加末尾（手工登记内容原样保留）；文件不存在
    ⇒ 新建标题行+标记对。begin/end 各恰一次且 begin 在前才写，否则 WARN 跳过
    （撕裂写坏不自愈，靠 WARN 可见 + 人工修复）。写入走 tmp + os.replace
    原子写（防并行 plan 撕裂标记对）。返回 None = 成功；字符串 = WARN 文案
    （调用面打印，不阻断）。反目标：不创建/不修改任何 requirement.md、
    不创建落点、不动 items.md——机器只写 _index.md 标记对内内容。
    """
    try:
        base = _requirements_base(Path(root))
    except (LayoutError, OSError) as exc:
        return f"需求索引刷新跳过：布局不可读（{exc}）"
    index_path = base / REQUIREMENTS_INDEX_FILE
    if index_path.is_symlink():
        return (f"需求索引刷新跳过：{REQUIREMENTS_INDEX_FILE} 是 symlink"
                "（symlink 纪律，防越出 requirements/ 写入）")
    rows: list[dict] = []
    domain_map: dict[str, list[str]] = {}
    if base.is_dir():
        for child in sorted(base.iterdir()):
            if child.name.startswith((".", "_")) or child.name == "archive":
                continue
            if not child.is_dir() or child.is_symlink():
                continue
            if not _valid_requirement_dir(child, base, child.name):
                continue
            for node in requirement_lineage_nodes(child):
                fields = read_requirement_fields(node)
                domains = _parse_domain_list(fields.get("affected_domains"))
                is_base = node.parent == base
                label = (child.name if is_base
                         else f"{child.name}/{node.parent.name}/{node.name}")
                rows.append({
                    "slug": label,
                    "type": fields.get("类型") or "—",
                    "status": fields.get("状态") or "—",
                    "primary": fields.get("primary_domain") or "—",
                    "domains": "、".join(domains) if domains else "—",
                    "global": fields.get("affects_global_fact") or "—",
                    "slice": fields.get("slice_disposition") or "—",
                    "parent": "—" if is_base else child.name,
                })
                if not is_base:
                    continue
                listed: set[str] = set()
                if fields.get("primary_domain"):
                    listed.add(fields["primary_domain"].strip())
                listed.update(domains)
                for slug in sorted(listed):
                    if not slug or slug == GLOBAL_FACT_KEY:
                        continue  # __global__ 不得成为域节（合法性 WARN 由 validate_facts 面）
                    domain_map.setdefault(slug, []).append(child.name)
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M")
    lines = [
        f"> 派生导航视图（机器生成 {stamp}，RFC-20261128-01-B2），非真相源、"
        "不作判据输入；权威 = requirement.md。",
        "> 状态列可能滞后：刷新只在 plan 落点模式触发，状态以 requirement.md 为准。",
        "",
        "| slug | 类型 | 状态 | 主域 | 影响域 | 全局 | 切片态 | 父需求 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['slug']} | {row['type']} | {row['status']} | {row['primary']} "
            f"| {row['domains']} | {row['global']} | {row['slice']} | {row['parent']} |")
    for slug in sorted(domain_map):
        lines.append("")
        lines.append(f"## 域：{slug}")
        for slug_ref in domain_map[slug]:
            lines.append(f"- {slug_ref}")
    machine_block = (f"{REQUIREMENTS_INDEX_BEGIN}\n" + "\n".join(lines)
                     + f"\n{REQUIREMENTS_INDEX_END}\n")
    try:
        if not index_path.exists():
            content = "# 需求索引（requirements）\n\n" + machine_block
        else:
            current = index_path.read_text(encoding="utf-8", errors="replace")
            begin_count = current.count(REQUIREMENTS_INDEX_BEGIN)
            end_count = current.count(REQUIREMENTS_INDEX_END)
            begin_at = current.find(REQUIREMENTS_INDEX_BEGIN)
            end_at = current.find(REQUIREMENTS_INDEX_END)
            if (begin_count, end_count) == (1, 1) and 0 <= begin_at < end_at:
                head = current[:begin_at]
                tail = current[end_at + len(REQUIREMENTS_INDEX_END):]
                if not head.endswith("\n"):
                    head += "\n"
                tail = tail.lstrip("\n")
                content = head + machine_block + (tail if tail else "")
            elif (begin_count, end_count) == (0, 0):
                content = current.rstrip("\n") + "\n\n" + machine_block
            else:
                return ("需求索引刷新跳过：_index.md 标记对计数≠1 或顺序倒置"
                        "（修复 <!-- atlas:requirements-index begin/end --> 标记对"
                        "后重跑 plan 刷新）")
        tmp_path = index_path.with_name(index_path.name + ".tmp")
        tmp_path.write_text(content, encoding="utf-8")
        os.replace(tmp_path, index_path)
    except OSError as exc:
        return f"需求索引刷新失败（不阻断 plan）：{exc}"
    return None


REQUIREMENT_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
RESERVED_REQUIREMENT_SLUGS = frozenset({"archive", "changes", "bugs"})
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)、]\s+)(.+?)\s*$")


def _is_table_separator(cells: list[str] | None) -> bool:
    if not cells:
        return False
    return all(re.fullmatch(r":?-{1,}:?", c or "") and "-" in (c or "") for c in cells)


_SNAPSHOT_MAP_LINE_RE = re.compile(
    r"^[ \t]*(?:[A-Za-z0-9][A-Za-z0-9._-]*|__global__)[ \t]*[：:][ \t]*(?:"
    r"sha256:[0-9a-fA-F]{64}"
    r"|\S.*?[ \t]+@[ \t]+[0-9a-fA-F]{4,64}[ \t]+sha256:[0-9a-fA-F]{64}"
    r")[ \t]*$")


def _leading_snapshot_map_lines(raw_lines: list[str]) -> set[int]:
    """前导 `fact_snapshot`（值为空或「如下」）紧接的连续完整映射行下标（#185）。"""
    skip: set[int] = set()
    i, n = 0, len(raw_lines)
    while i < n and not raw_lines[i].strip():
        i += 1
    if i < n and _LEADING_H1_RE.match(raw_lines[i]):
        i += 1
        while i < n and not raw_lines[i].strip():
            i += 1
    while i < n:
        line = raw_lines[i]
        if not line.strip():
            i += 1
            continue
        m = _LEADING_META_KEY_RE.match(line)
        if not m:
            break
        if m.group(1).strip() == "fact_snapshot" and line[m.end():].strip() in ("", "如下"):
            j = i + 1
            while j < n and _SNAPSHOT_MAP_LINE_RE.match(raw_lines[j]):
                skip.add(j)
                j += 1
            i = j
            continue
        i += 1
    return skip


def _extract_requirement_entries(text: str, *, allow_zero: bool = False) -> list[dict]:
    """从需求正文提取条目（RFC-20261222-01：四列表 `ID | 页码 | 章节 | 原文`）。

    提取顺序：Markdown 表格数据行 → 列表/编号行；两者皆无时按正文非标题非空行逐行。
    单行即条目（不跨行折叠）；无来源列值写 `—`；原文含未转义 `|` ⇒ 整条拒绝。
    条目数为 0（除非 allow_zero）或 >999 ⇒ PlanError。
    """
    clean_text = str(text or "").removeprefix("\ufeff")
    raw_list = clean_text.splitlines()
    skip_idx = _leading_snapshot_map_lines(raw_list)
    for idx in skip_idx:
        raw_list[idx] = ""
    lines = strip_fences("\n".join(raw_list)).splitlines()
    raw: list[dict] = []
    structured = False
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith("|"):
            j = i
            block_lines: list[str] = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                block_lines.append(lines[j])
                j += 1
            rows = [_split_md_row(b) for b in block_lines]
            rows = [r for r in rows if r is not None]
            header: list[str] | None = None
            data_rows: list[list[str]] = []
            if len(rows) >= 2 and _is_table_separator(rows[1]):
                header = rows[0]
                data_rows = [r for r in rows[2:] if not _is_table_separator(r)]
            else:
                data_rows = [r for r in rows if not _is_table_separator(r)]
            if data_rows:
                structured = True
            orig_idx = page_idx = section_idx = None
            if header is not None:
                orig_idx = next((k for k, c in enumerate(header) if "原文" in c), None)
                page_idx = next((k for k, c in enumerate(header) if "页码" in c), None)
                section_idx = next((k for k, c in enumerate(header) if "章节" in c), None)
            for row in data_rows:
                if not row:
                    continue
                if orig_idx is not None and orig_idx < len(row):
                    entry_text = row[orig_idx].strip()
                    page = (row[page_idx].strip() if page_idx is not None
                            and page_idx < len(row) else "") or "—"
                    section = (row[section_idx].strip() if section_idx is not None
                               and section_idx < len(row) else "") or "—"
                elif len(row) >= 4:
                    page = row[1].strip() or "—"
                    section = row[2].strip() or "—"
                    entry_text = row[3].strip()
                else:
                    entry_text = " ".join(c.strip() for c in row if c.strip())
                    page = section = "—"
                if not entry_text:
                    continue
                raw.append({"page": page, "section": section, "text": entry_text})
            i = j
            continue
        m = _LIST_ITEM_RE.match(lines[i])
        if m and m.group(1).strip():
            structured = True
            raw.append({"page": "—", "section": "—", "text": m.group(1).strip()})
        i += 1
    if not structured:
        for line in lines:
            s = line.strip()
            if not s:
                continue
            if re.match(r"^#{1,6}\s", s):
                continue
            if re.match(r"^\*\*[^*]+\*\*[：:]", s):
                continue
            if re.fullmatch(r"[-*_—\s]{3,}", s):
                continue
            raw.append({"page": "—", "section": "—", "text": s})
    items: list[dict] = []
    for entry in raw:
        entry_text = entry["text"]
        if "|" in entry_text:
            raise PlanError(
                "需求条目原文含未转义 `|`：表格解析不支持转义竖线，禁止破坏逐字真源；"
                "请改写该条或拆分条目后重试")
        if "\n" in entry_text or "\r" in entry_text:
            raise PlanError("需求条目原文不得跨行（单行即条目）")
        items.append(entry)
    if not items and not allow_zero:
        raise PlanError("未能从需求正文提取任何条目（至少 1 条；列表/编号/表格行或正文行）")
    if len(items) > 999:
        raise PlanError(f"需求条目数 {len(items)} 超过上限 999（ID 词形 R-\\d{{2,3}}）")
    for idx, entry in enumerate(items, 1):
        entry["id"] = f"R-{idx:02d}"
    return items


def extract_requirement_entries(text: str) -> list[dict]:
    """公开提取入口：返回带 `id` 的标准条目列表（RFC-20261222-01）。"""
    return _extract_requirement_entries(text)


def render_requirement_items_md(items: list[dict]) -> str:
    lines = ["# 需求条目表", "", "| ID | 页码 | 章节 | 原文 |", "|---|---|---|---|"]
    for item in items:
        lines.append(
            f"| {item['id']} | {item.get('page') or '—'} | "
            f"{item.get('section') or '—'} | {item['text']} |")
    lines += ["", f"条目总数：{len(items)}", ""]
    return "\n".join(lines)


_LEADING_H1_RE = re.compile(r"^#[ \t]+\S")
_LEADING_META_KEY_RE = re.compile(r"^\*\*([^*]+)\*\*[：:]")
_LEADING_FENCE_RE = re.compile(r"^[ \t]*(?:```|~~~)")
_LEADING_HEADING_RE = re.compile(r"^#{1,6}[ \t]+\S")


def strip_leading_requirement_header(
    body: str,
    *,
    header_keys: frozenset[str] | set[str] = frozenset(("类型", "状态")),
) -> tuple[str, list[tuple[str, str]]]:
    """剥离正文前导的单个重复 H1 与固定头碰撞元数据行（RFC-20261231-02 子案 B / #176）。

    返回 `(归一化后正文, [(标签, 原始行), ...])`；不扫正文深处、不丢非碰撞元数据行。
    """
    raw = str(body or "")
    if not raw:
        return "", []
    lines = raw.splitlines()
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx >= len(lines) or _LEADING_FENCE_RE.match(lines[idx]):
        return raw, []
    stripped: list[tuple[str, str]] = []
    start = idx
    if _LEADING_H1_RE.match(lines[idx]):
        stripped.append(("#", lines[idx]))
        idx += 1
        while idx < len(lines) and not lines[idx].strip():
            idx += 1
    kept_header: list[str] = []
    saw_meta = False
    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            if saw_meta:
                kept_header.append(line)
            idx += 1
            continue
        match = _LEADING_META_KEY_RE.match(line)
        if not match:
            break
        saw_meta = True
        key = match.group(1).strip()
        if key in header_keys:
            stripped.append((key, line))
            idx += 1
            if key == "fact_snapshot":
                # 仅在固定头确实渲染了 fact_snapshot 时连同其连续快照映射行一并剔除；
                # 遇空行、围栏起始、ATX 标题、下一个键行或不含快照映射符号的正文即停。
                while idx < len(lines):
                    cont = lines[idx]
                    if (not cont.strip() or _LEADING_FENCE_RE.match(cont)
                            or _LEADING_HEADING_RE.match(cont)
                            or _LEADING_META_KEY_RE.match(cont)):
                        break
                    if "sha256:" not in cont and "：" not in cont and ":" not in cont:
                        break
                    stripped.append((key, cont))
                    idx += 1
            continue
        kept_header.append(line)
        idx += 1
    if not stripped:
        return raw, []
    while kept_header and not kept_header[-1].strip():
        kept_header.pop()
    tail = lines[idx:]
    prefix = lines[:start] if start and not stripped else []
    rebuilt: list[str] = []
    rebuilt.extend(prefix)
    if kept_header:
        rebuilt.extend(kept_header)
        if tail:
            rebuilt.append("")
    rebuilt.extend(tail)
    return "\n".join(rebuilt), stripped


_CHANGE_PACKAGE_DEFAULTS: tuple[tuple[str, str], ...] = (
    ("affected_domains", ""),          # 值空 = 已声明空（零产品事实默认态）；写「无」会被当域 slug
    ("affects_global_fact", "否"),     # 闭集 是/否
    ("fact_snapshot", "无"),           # 门只看键存在性；零域时无登记对象，按 §5 可无项显式
)


def render_requirement_doc(*, kind: str, status: str, title: str, body: str,
                           extra_fields: dict[str, str] | None = None) -> str:
    lines = [f"# {title}", "", f"**类型**：{kind}", f"**状态**：{status}"]
    extras = dict(extra_fields or {})
    raw_body = str(body or "")
    if kind == "初始需求":
        # 说明注释逐条单行、位于 delta 节之外、行首不以 `#` 起头——delta 解析以 raw 全文为基面
        # 且不剥 HTML 注释，多行或行首带标题字面的注释会被当成真节 / 真域小节。
        lines.append("<!-- 「初始需求」表示非增量根需求（base）唯一事实身份，非初稿；变更并入后仍保持此类型值，请勿手工改写枚举 -->")
        lines.append("<!-- 变更包元数据：affected_domains 留空 = 零产品事实（文末 delta 节体保持整行「无」）；"
                     "会影响某域产品事实时填域 slug（顿号分隔），把文末 delta 节改为「域：<slug>」小节 + delta 表，"
                     "并运行 atlas workflow fact-snapshot 登记快照。 -->")
        # 缺省行只在 body 与 extra_fields 均无该键时追加（RFC-20270101-01 子案 B1）：
        # --from-file 稿与迁移稿可能自带快照键，无条件追加会让键计 2。
        provided = _requirement_fields_from_text(strip_fences(raw_body))
        for key, default in _CHANGE_PACKAGE_DEFAULTS:
            if key not in extras and key not in provided:
                extras[key] = default
    collision_keys = frozenset(("类型", "状态")) | frozenset(extras.keys())
    ordered: list[tuple[str, str]] = []
    if "fact_snapshot" in extras:
        ordered.append(("fact_snapshot", extras.pop("fact_snapshot")))
    tail = extras.pop("跨仓来源", None)
    ordered.extend(extras.items())
    if tail is not None:
        ordered.append(("跨仓来源", tail))
    for key, value in ordered:
        value_lines = str(value).splitlines() or [""]
        lines.append(f"**{key}**：{value_lines[0]}")
        lines.extend(value_lines[1:])
    lines += ["", "## 1. 背景与目标", ""]
    normalized_body, _ = strip_leading_requirement_header(raw_body, header_keys=collision_keys)
    body_text = normalized_body.rstrip("\n")
    if body_text:
        lines.extend(body_text.splitlines())
    if kind == "初始需求":
        from _support.fact_writeback import DELTA_HEADING_RE  # 惰性：避免顶层循环导入
        if not DELTA_HEADING_RE.search(body_text):
            # 文末唯一「按域变更 delta」节，节体整行「无」（标题不带序号，不与用户自加节撞号）
            lines += ["", "## 按域变更 delta", "", "无"]
    lines.append("")
    return "\n".join(lines)


def write_requirement_root_files(root: Path, slug: str, doc_text: str,
                                 items_text: str, *, dry_run: bool = False,
                                 extra_files: dict[str, bytes] | None = None) -> dict:
    """原子写入已渲染好的 `requirement.md` + `items.md`（及可选附带文件，供迁移工具复用同卷临时目录）。"""
    root = Path(root).resolve()
    slug = str(slug or "").strip()
    if not REQUIREMENT_SLUG_RE.fullmatch(slug):
        raise PlanError(
            f"需求 slug 非法：{slug!r}（须匹配 [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}）")
    if slug in RESERVED_REQUIREMENT_SLUGS:
        raise PlanError(f"需求 slug 为保留名：{slug!r}（archive/changes/bugs 不可用）")
    try:
        base = _requirements_base(root)
    except (LayoutError, OSError) as exc:
        raise PlanError(f"需求落点布局不可读：{exc}") from exc
    if base.is_symlink():
        raise PlanError(f"requirements 目录不得为 symlink：{base}")
    if base.exists() and not base.is_dir():
        raise PlanError(f"requirements 不是目录：{base}")
    target = base / slug
    if target.exists() or target.is_symlink():
        raise PlanError(f"需求落点已存在或为 symlink：{target.relative_to(root).as_posix()}")
    try:
        collisions = _archived_slug_collisions(base, slug)
    except (LayoutError, OSError) as exc:
        raise PlanError(f"归档区不可读：{exc}") from exc
    if collisions:
        raise PlanError(
            "需求 slug 与归档同名（slug 不复用）："
            + "、".join(c.relative_to(root).as_posix() for c in collisions))
    req_rel = target.relative_to(root).as_posix()
    result = {"status": "ok", "slug": slug, "requirement_root": req_rel,
              "written": False}
    if dry_run:
        return result
    base.mkdir(parents=True, exist_ok=True)
    tmp_root = base / ".tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = tmp_root / f"{slug}.{uuid.uuid4().hex[:8]}"
    try:
        tmp_dir.mkdir(exist_ok=False)
        (tmp_dir / REQUIREMENT_DOC_FILE).write_bytes(doc_text.encode("utf-8"))
        (tmp_dir / "items.md").write_bytes(items_text.encode("utf-8"))
        for rel, data in (extra_files or {}).items():
            rel_path = Path(rel)
            if rel_path.is_absolute() or ".." in rel_path.parts or not rel_path.parts:
                raise PlanError(f"附带文件路径非法：{rel!r}")
            dest = tmp_dir / rel_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        if target.exists() or target.is_symlink():
            raise PlanError(f"需求落点已存在或为 symlink：{req_rel}（拒绝覆盖）")
        os.rename(tmp_dir, target)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            tmp_root.rmdir()
        except OSError:
            pass
        raise
    try:
        tmp_root.rmdir()
    except OSError:
        pass
    result["written"] = True
    return result


def create_requirement_root(root: Path, slug: str, *, text: str,
                            title: str | None = None,
                            kind: str = "初始需求",
                            status: str = "候选",
                            extra_fields: dict[str, str] | None = None,
                            dry_run: bool = False,
                            allow_empty_items: bool = False,
                            refresh_index: bool = False) -> dict:
    """原子创建需求落点 `<assets_root>/requirements/<slug>/`（RFC-20261222-01）。

    返回 `{status, slug, requirement_root, items, written}`；dry-run 不写盘、不持锁。
    临时目录复用 `<requirements>/.tmp/<slug>.<rand>/` 同卷容器；rename 前复检碰撞。
    """
    root = Path(root).resolve()
    slug = str(slug or "").strip()
    if not REQUIREMENT_SLUG_RE.fullmatch(slug):
        raise PlanError(
            f"需求 slug 非法：{slug!r}（须匹配 [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}）")
    if slug in RESERVED_REQUIREMENT_SLUGS:
        raise PlanError(f"需求 slug 为保留名：{slug!r}（archive/changes/bugs 不可用）")
    try:
        base = _requirements_base(root)
    except (LayoutError, OSError) as exc:
        raise PlanError(f"需求落点布局不可读：{exc}") from exc
    if base.is_symlink():
        raise PlanError(f"requirements 目录不得为 symlink：{base}")
    if base.exists() and not base.is_dir():
        raise PlanError(f"requirements 不是目录：{base}")
    target = base / slug
    if target.exists() or target.is_symlink():
        raise PlanError(f"需求落点已存在或为 symlink：{target.relative_to(root).as_posix()}")
    try:
        collisions = _archived_slug_collisions(base, slug)
    except (LayoutError, OSError) as exc:
        raise PlanError(f"归档区不可读：{exc}") from exc
    if collisions:
        raise PlanError(
            "需求 slug 与归档同名（slug 不复用）："
            + "、".join(c.relative_to(root).as_posix() for c in collisions))
    entries = _extract_requirement_entries(text, allow_zero=allow_empty_items)
    resolved_title = (title or "").strip() or _heading_title(str(text or "")) or slug
    req_rel = target.relative_to(root).as_posix()
    collision_keys = frozenset(("类型", "状态")) | frozenset((extra_fields or {}).keys())
    _, stripped_header = strip_leading_requirement_header(
        str(text or ""), header_keys=collision_keys)
    doc_text = render_requirement_doc(
        kind=kind, status=status, title=resolved_title, body=str(text or ""),
        extra_fields=extra_fields)
    items_text = render_requirement_items_md(entries)
    result = {"status": "ok", "slug": slug, "requirement_root": req_rel,
              "items": len(entries), "written": False}
    if stripped_header:
        result["stripped_header"] = stripped_header
    if dry_run:
        return result
    base.mkdir(parents=True, exist_ok=True)
    tmp_root = base / ".tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = tmp_root / f"{slug}.{uuid.uuid4().hex[:8]}"
    try:
        tmp_dir.mkdir(exist_ok=False)
        (tmp_dir / REQUIREMENT_DOC_FILE).write_bytes(doc_text.encode("utf-8"))
        (tmp_dir / "items.md").write_bytes(items_text.encode("utf-8"))
        if target.exists() or target.is_symlink():
            raise PlanError(
                f"需求落点已存在或为 symlink：{req_rel}（拒绝覆盖）")
        os.rename(tmp_dir, target)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            tmp_root.rmdir()
        except OSError:
            pass
        raise
    try:
        tmp_root.rmdir()
    except OSError:
        pass
    if refresh_index:
        result["index_warn"] = write_requirements_index(root)
    result["written"] = True
    return result


def _requirement_item_exists(req_root: Path, item_id: str) -> bool:
    """条目存在性 = 谱系并集（base + 全部变更 + 全部缺陷，RFC-20261202-01 批 1）。"""
    for node in requirement_lineage_nodes(req_root):
        items = node / "items.md"
        if not items.is_file() or items.is_symlink():
            continue
        try:
            text = strip_fences(items.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if re.search(rf"^\|\s*{re.escape(item_id)}\s*\|", text, re.MULTILINE):
            return True
    return False


def _requirements_base(root: Path) -> Path:
    root = Path(root).resolve()
    assets = load_layout(root).assets_root.resolve()
    base = (assets / "requirements").resolve()
    if base.parent != assets or root not in base.parents:
        raise LayoutError("requirements 必须位于配置资产根内且不得经 symlink 逃逸")
    return base


def _valid_requirement_dir(path: Path, base: Path, slug: str,
                           month: str | None = None) -> bool:
    if path.is_symlink():
        return False
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", slug):
        return False
    if month is not None:
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            return False
        if (base / "archive" / month).is_symlink():
            return False
    expected_parent = base if month is None else base / "archive" / month
    resolved = path.resolve()
    if resolved.name != slug or resolved.parent != expected_parent.resolve():
        return False
    if base not in resolved.parents:
        return False
    doc = resolved / REQUIREMENT_DOC_FILE
    items = resolved / "items.md"
    if doc.is_symlink() or not doc.is_file():
        return False
    try:
        if doc.resolve().parent != resolved:
            return False
        if items.exists() or items.is_symlink():
            if items.is_symlink() or not items.is_file() or items.resolve().parent != resolved:
                return False
        return True
    except OSError:
        return False


def _valid_increment_dir(path: Path, container: str, node_id: str) -> bool:
    """增量节点目录判据（RFC-20261202-01）：目录名 / 容器 / requirement.md。"""
    if container not in INCREMENT_CONTAINERS:
        return False
    if path.is_symlink() or not path.is_dir():
        return False
    if NODE_ID_PATTERNS[container].fullmatch(node_id) is None:
        return False
    if path.name != node_id or path.parent.name != container:
        return False
    if path.parent.is_symlink():
        return False
    doc = path / REQUIREMENT_DOC_FILE
    if doc.is_symlink() or not doc.is_file():
        return False
    items = path / "items.md"
    if items.exists() or items.is_symlink():
        if items.is_symlink() or not items.is_file():
            return False
    try:
        return doc.resolve().parent == path.resolve()
    except OSError:
        return False


def is_increment_node(path: Path, container: str | None = None) -> bool:
    """路径是否为合法增量节点；未给容器时按父目录名推断。"""
    path = Path(path)
    container = container or path.parent.name
    if container not in INCREMENT_CONTAINERS:
        return False
    return _valid_increment_dir(path, container, path.name)


def requirement_lineage_base(path: Path) -> Path:
    """增量节点归到物理父 base；base 自身原样返回。"""
    path = Path(path)
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    if (resolved.parent.name in INCREMENT_CONTAINERS
            and _valid_increment_dir(resolved, resolved.parent.name, resolved.name)):
        return resolved.parent.parent.resolve()
    return resolved


def requirement_lineage_nodes(path: Path) -> list[Path]:
    """谱系并集：base + 全部合法变更节点 + 全部合法缺陷节点。"""
    base = requirement_lineage_base(path)
    nodes = [base]
    for container in INCREMENT_CONTAINERS:
        container_dir = base / container
        if not container_dir.is_dir() or container_dir.is_symlink():
            continue
        for child in sorted(container_dir.iterdir()):
            if is_increment_node(child, container):
                nodes.append(child.resolve())
    return nodes


def iter_requirement_bases(root: Path) -> list[Path]:
    """列出配置资产根内全部顶层 base（含唯一归档实体）。"""
    base = _requirements_base(Path(root))
    if not base.is_dir() or base.is_symlink():
        return []
    out: list[Path] = []
    for item in sorted(base.iterdir()):
        if item.name == "archive" or item.is_symlink() or not item.is_dir():
            continue
        if _valid_requirement_dir(item, base, item.name):
            out.append(item.resolve())
    archive = base / "archive"
    if archive.is_dir() and not archive.is_symlink():
        for month in sorted(archive.iterdir()):
            if month.is_symlink() or not month.is_dir():
                continue
            if ARCHIVE_MONTH_RE.fullmatch(month.name) is None:
                continue
            for item in sorted(month.iterdir()):
                if item.is_symlink() or not item.is_dir():
                    continue
                if _valid_requirement_dir(item, base, item.name, month.name):
                    out.append(item.resolve())
    return out


def iter_increment_nodes(root: Path, node_id: str | None = None,
                         container: str | None = None) -> list[Path]:
    """全仓增量节点扫描；裸 CHG-id/BUG-id 的唯一性判定共用此入口。"""
    containers = (container,) if container in INCREMENT_CONTAINERS else INCREMENT_CONTAINERS
    out: list[Path] = []
    for base in iter_requirement_bases(root):
        for name in containers:
            container_dir = base / name
            if not container_dir.is_dir() or container_dir.is_symlink():
                continue
            for child in sorted(container_dir.iterdir()):
                if node_id is not None and child.name != node_id:
                    continue
                if is_increment_node(child, name):
                    out.append(child.resolve())
    return out


def resolve_related_requirement(root: Path, related: str) -> tuple[Path, str] | None:
    """解析 `**关联需求**`：返回 (目标节点或 base, 条目 ID)；不支持节点引用时 None。"""
    match = REQUIREMENT_RELATED_RE.fullmatch(related or "")
    if not match:
        return None
    try:
        base = resolve_requirement_root_by_slug(root, match.group("slug"))
    except (LayoutError, OSError):
        return None
    if base is None:
        return None
    container = match.group("container")
    node_id = match.group("node")
    if container and node_id:
        target = base / container / node_id
        if not is_increment_node(target, container):
            return None
        return target.resolve(), match.group("item")
    return base, match.group("item")


def resolve_requirement_ref(root: Path, ref: str | Path) -> Path | None:
    """解析完整路径 / requirements 相对路径 / 裸 CHG-id/BUG-id / legacy slug。"""
    text = str(ref).strip()
    if not text:
        return None
    if any(pattern.fullmatch(text) for pattern in NODE_ID_PATTERNS.values()):
        hits = iter_increment_nodes(root, node_id=text)
        legacy = resolve_requirement_root_by_slug(root, text)
        if legacy is not None:
            hits.append(legacy)
        unique = list(dict.fromkeys(hits))
        return unique[0] if len(unique) == 1 else None
    candidates = [Path(text)]
    if not Path(text).is_absolute():
        try:
            candidates.append(_requirements_base(root) / text)
        except (LayoutError, OSError):
            pass
    for candidate in candidates:
        try:
            resolved = resolve_requirement_root(root, candidate)
        except (LayoutError, OSError):
            resolved = None
        if resolved is not None:
            return resolved
    try:
        return resolve_requirement_root_by_slug(root, text)
    except (LayoutError, OSError):
        return None


def _legal_requirement_root(root: Path, target: Path) -> bool:
    """直判实体是否位于合法布局内。

    `LayoutError`（requirements / archive 经 symlink 逃逸等）原样抛出由调用方 fail-closed——
    吞掉会把「布局非法」退化成「无法解析」，丢诊断信息。只把 OSError 当不合法继续下行。
    """
    try:
        return resolve_requirement_root(root, target) is not None
    except OSError:
        return False


def resolve_requirement_argument(root: Path, ref: str | Path) -> tuple[Path | None, str, list[Path]]:
    """解析 `--requirement` 入参：实体路径 / 裸 slug / 裸 CHG-id / BUG-id（D211）。

    返回 `(落点, 状态, 候选)`；状态闭集 `ok | absent | ambiguous`：
    - 实体目录或 `requirement.md` 文件路径 ⇒ `ok`；
    - 裸 slug / CHG-id / BUG-id：唯一合法实体 ⇒ `ok`；无命中 ⇒ `absent`
      （调用方按直填文本处理）；多命中（活跃 + 归档碰撞、多归档月、同名节点）
      ⇒ `ambiguous`（调用方 fail-closed，不静默退成直填）。
    """
    text = str(ref).strip()
    if not text:
        return None, "absent", []
    root = Path(root).resolve()
    candidate = Path(text)
    if not candidate.is_absolute():
        candidate = root / candidate
    direct = detect_requirement_root(candidate)
    # 直判实体须过布局校验才早退（RFC-20261229-01 子案 F）：项目根下的同名干扰目录
    # （含 requirement.md）不得遮蔽资产根内的真落点，布局非法时继续下行。
    if direct is not None and _legal_requirement_root(root, direct):
        return direct, "ok", [direct]
    # 逻辑路径 / 归档回落（旧 detect 的 root 分支语义，D211）：路径型引用解析失败
    # 仍由调用方按 path_like 报错，不退成直填。
    try:
        resolved = resolve_requirement_root(root, candidate)
    except (LayoutError, OSError):
        resolved = None
    if resolved is not None:
        return resolved, "ok", [resolved]
    # requirements 根相对的逻辑形态（RFC-20261229-01 子案 F）：<base>/<container>/<ID>、
    # archive/<YYYY-MM>/<base-slug>（三段）与归档增量（五段）——形状校验由
    # resolve_requirement_root 原生承担，这里不双写形状清单。
    try:
        logical = resolve_requirement_root(root, _requirements_base(root) / text)
    except (LayoutError, OSError):
        logical = None
    if logical is not None:
        return logical, "ok", [logical]
    if "/" in text or "\\" in text or BARE_REF_RE.fullmatch(text) is None:
        return None, "absent", []
    hits: list[Path] = []
    try:
        if any(pattern.fullmatch(text) for pattern in NODE_ID_PATTERNS.values()):
            hits.extend(iter_increment_nodes(root, node_id=text))
        base = _requirements_base(root)
        active = base / text
        if _valid_requirement_dir(active, base, text):
            hits.append(active.resolve())
        archive = base / "archive"
        if archive.is_dir() and not archive.is_symlink():
            for month in sorted(archive.iterdir()):
                if month.is_symlink() or not month.is_dir():
                    continue
                if ARCHIVE_MONTH_RE.fullmatch(month.name) is None:
                    continue
                archived = month / text
                if _valid_requirement_dir(archived, base, text, month.name):
                    hits.append(archived.resolve())
    except (LayoutError, OSError):
        return None, "absent", []
    unique = list(dict.fromkeys(hits))
    if not unique:
        return None, "absent", []
    if len(unique) > 1:
        return None, "ambiguous", unique
    return unique[0], "ok", unique


def lineage_status(path: Path) -> dict:
    """谱系收口派生量（不落文件）：base_status / open_changes / open_bugs。"""
    base = requirement_lineage_base(path)
    nodes = requirement_lineage_nodes(base)
    open_changes: list[str] = []
    open_bugs: list[str] = []
    for node in nodes[1:]:
        if read_requirement_fields(node).get("状态") == "已收口":
            continue
        if node.parent.name == "changes":
            open_changes.append(node.name)
        else:
            open_bugs.append(node.name)
    closed = all(read_requirement_fields(node).get("状态") == "已收口"
                 for node in nodes)
    return {
        "base_status": read_requirement_fields(base).get("状态"),
        "open_changes": sorted(open_changes),
        "open_bugs": sorted(open_bugs),
        "lineage_status": "已收口" if closed else "有增量在途",
    }


def _archived_slug_collisions(base: Path, slug: str) -> list[Path]:
    archive_path = base / "archive"
    if archive_path.is_symlink():
        raise LayoutError("requirements/archive 不得经 symlink 改道")
    archive = archive_path.resolve()
    if archive.parent != base:
        raise LayoutError("requirements/archive 必须留在配置资产根内")
    if not archive.is_dir():
        return []
    collisions: list[Path] = []
    for month in archive.iterdir():
        if not month.is_dir() and not month.is_symlink():
            continue
        candidate = month / slug
        if candidate.exists() or candidate.is_symlink():
            collisions.append(candidate)
    return collisions


def resolve_requirement_root_by_slug(root: Path, slug: str) -> Path | None:
    """按稳定 slug 解析唯一合法落点；任何同名归档碰撞都阻止活跃复用。"""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", slug):
        return None
    base = _requirements_base(root)
    active = base / slug
    collisions = _archived_slug_collisions(base, slug)
    active_valid = _valid_requirement_dir(active, base, slug)
    if active_valid:
        return None if collisions else active.resolve()
    if active.exists() or active.is_symlink() or len(collisions) != 1:
        return None
    archived = collisions[0]
    if not _valid_requirement_dir(archived, base, slug, archived.parent.name):
        return None
    return archived.resolve()


def normalize_requirement_ref(root: Path, ref: str | Path | None) -> str:
    """把活跃/归档实体统一为同一逻辑 slug 路径；非法路径保留规范化字面。"""
    if ref is None or not str(ref).strip():
        return ""
    root = Path(root).resolve()
    try:
        resolved = resolve_requirement_root(root, ref)
    except (LayoutError, OSError):
        resolved = None
    if resolved is not None:
        try:
            return logical_requirement_root_ref(root, resolved)
        except (LayoutError, OSError):
            pass
    ref_path = Path(ref)
    candidate = ref_path if ref_path.is_absolute() else root / ref_path
    try:
        candidate = candidate.resolve()
    except (OSError, RuntimeError):
        return str(ref).replace("\\", "/")
    try:
        return candidate.relative_to(root).as_posix()
    except ValueError:
        return candidate.as_posix()


def resolve_requirement_root(root: Path, ref: str | Path) -> Path | None:
    """接受 base 或增量节点：`requirements/<slug>`、`<slug>/changes/<CHG>`、
    `<slug>/bugs/<BUG>` 及其唯一归档同构（RFC-20261202-01 批 1）。"""
    root = Path(root).resolve()
    base = _requirements_base(root)
    ref_path = Path(ref)
    candidate = ref_path if ref_path.is_absolute() else root / ref_path
    try:
        candidate = candidate.resolve()
    except RuntimeError as exc:
        raise OSError(str(exc)) from exc
    if root not in candidate.parents:
        return None
    try:
        logical = candidate.relative_to(base)
    except ValueError:
        return None
    parts = logical.parts
    if len(parts) == 1:
        return resolve_requirement_root_by_slug(root, parts[0])
    if (len(parts) == 3 and parts[0] == "archive"
            and ARCHIVE_MONTH_RE.fullmatch(parts[1])):
        resolved = resolve_requirement_root_by_slug(root, parts[2])
        return resolved if resolved == candidate else None
    if (len(parts) == 3 and parts[0] != "archive"
            and parts[1] in INCREMENT_CONTAINERS):
        base_dir = resolve_requirement_root_by_slug(root, parts[0])
        if base_dir is None:
            return None
        node = base_dir / parts[1] / parts[2]
        if node.resolve() != candidate:
            return None
        return (node.resolve()
                if _valid_increment_dir(node, parts[1], parts[2]) else None)
    if (len(parts) == 5 and parts[0] == "archive"
            and ARCHIVE_MONTH_RE.fullmatch(parts[1])
            and parts[3] in INCREMENT_CONTAINERS):
        base_dir = resolve_requirement_root_by_slug(root, parts[2])
        if base_dir is None:
            return None
        node = base_dir / parts[3] / parts[4]
        if node.resolve() != candidate:
            return None
        return (node.resolve()
                if _valid_increment_dir(node, parts[3], parts[4]) else None)
    return None


def logical_requirement_root_ref(root: Path, req_root: Path) -> str:
    """任务卡始终保存活跃形态逻辑路径，实体归档后仍可唯一回落。

    增量节点回落为「活跃 base 逻辑路径 + /changes/<CHG> 或 /bugs/<BUG>」。
    """
    root = Path(root).resolve()
    resolved = resolve_requirement_root(root, req_root)
    if resolved is None:
        raise LayoutError(f"非法需求落点：{req_root}")
    base = _requirements_base(root)
    logical = resolved.relative_to(base)
    parts = logical.parts
    if parts[0] == "archive":
        slug = parts[2]
        rest = parts[3:]
    else:
        slug = parts[0]
        rest = parts[1:]
    target = base / slug
    if rest:
        if len(rest) != 2 or rest[0] not in INCREMENT_CONTAINERS:
            raise LayoutError(f"非法需求落点：{req_root}")
        target = target / rest[0] / rest[1]
    return target.relative_to(root).as_posix()


def requirement_relation_findings(root: Path, req_root: Path, *,
                                  require_report: bool = True) -> list[str]:
    """需求变更/缺陷的基线关联检查，返回 WARN 文案。

    RFC-20261202-01 批 1：`关联需求` 支持节点引用
    `<base>/changes/<CHG>#R-NN` / `<base>/bugs/<BUG>#R-NN`；
    条目存在性按谱系并集（base + 全部变更 + 全部缺陷）。
    """
    req_root = Path(req_root).resolve()
    fields = read_requirement_fields(req_root)
    declared_type = fields.get("类型")
    if declared_type and declared_type not in REQUIREMENT_TYPES:
        return [f"需求类型非法：{declared_type!r}（允许：{'/'.join(REQUIREMENT_TYPES)}）"]
    kind = declared_type or "初始需求"
    findings: list[str] = []
    if kind == "跨仓子需求":
        source = fields.get("跨仓来源")
        if not source:
            findings.append("跨仓子需求缺「**跨仓来源**：<solution>#<REQ-id>」")
        elif re.fullmatch(r"[^\s#]+#[A-Za-z0-9][A-Za-z0-9._-]{0,63}", source) is None:
            findings.append(
                f"跨仓来源格式非法：{source!r}（须为 <solution>#<REQ-id>）")
        return findings
    if kind in ("缺陷", "需求变更") and require_report:
        # 报告路径单源在 bug_record（本模块被其顶层引用，故惰性导入防循环）。
        from _support.bug_record import REPORT_PATH_CHOICES
        choices = REPORT_PATH_CHOICES[kind]
        if not any((req_root / rel).is_file() for rel in choices):
            if kind == "缺陷":
                findings.append(
                    f"缺陷类型缺 {' 或 '.join(choices)}：先落现象、期望、实际、复现与环境证据")
            else:
                findings.append(
                    f"需求变更类型缺 {' 或 '.join(choices)}：先落变更原因、范围与验收影响")
    related = fields.get("关联需求")
    if kind in ("需求变更", "缺陷") and not related:
        findings.append(f"{kind}的关联需求必填：指向既有需求落点")
        return findings
    if not related:
        return findings
    match = REQUIREMENT_RELATED_RE.fullmatch(related)
    if not match:
        findings.append(
            f"关联需求形态非法：{related!r}（须为 <slug>#R-NN、"
            "<slug>/changes/<CHG>#R-NN 或 <slug>/bugs/<BUG>#R-NN）")
        return findings
    resolved = resolve_related_requirement(root, related)
    if resolved is None:
        findings.append(
            f"关联需求找不到唯一落点（非法、slug 复用、归档歧义或路径越界）：{related}")
        return findings
    target, item_id = resolved
    try:
        if target.resolve() == req_root:
            findings.append("关联需求不得自引")
            return findings
    except OSError:
        pass
    target_status = read_requirement_fields(target).get("状态")
    if target_status not in ("已确认", "已拆", "已收口"):
        findings.append(
            f"关联需求基线状态非法：{related} 当前 {target_status or '缺失'}，"
            "须为已确认/已拆/已收口")
    if not _requirement_item_exists(target, item_id):
        findings.append(f"关联需求条目不存在：{related}")
        return findings
    seen: list[str] = []
    try:
        seen.append(logical_requirement_root_ref(root, req_root))
    except (LayoutError, OSError):
        seen.append(str(req_root))
    current = target
    while True:
        next_ref = read_requirement_fields(current).get("关联需求")
        if not next_ref:
            break
        if REQUIREMENT_RELATED_RE.fullmatch(next_ref) is None:
            break
        next_resolved = resolve_related_requirement(root, next_ref)
        if next_resolved is None:
            break
        next_root = next_resolved[0]
        try:
            key = logical_requirement_root_ref(root, next_root)
        except (LayoutError, OSError):
            key = str(next_root)
        if key in seen:
            findings.append(f"关联需求循环：{' → '.join(seen + [key])}")
            break
        seen.append(key)
        current = next_root
    return findings


PLAN_ALLOWED_STATUSES = ("已确认", "已拆")
VERIFY_ALLOWED_STATUSES = ("已确认", "已拆", "已收口")


def requirement_card_gate(root: Path, task: dict, *, phase: str) -> dict:
    """活跃任务卡 requirement 门（RFC-20261222-01）：返回 `{ok,cause,message,root}`。

    phase ∈ `plan|verify|finish`：先解析 requirement_root（归档唯一回落可；越界/多命中/
    坏归档 ⇒ requirement_root_unresolvable），再判状态（plan 门 A 含已收口；verify/finish
    只硬拒 候选/缺状态/非法，已收口与归档回落放行）。归档旧卡由调用方跳过。
    """
    def fail(cause: str, message: str, req_root: Path | None = None) -> dict:
        return {"ok": False, "cause": cause, "message": message, "root": req_root}

    raw = task.get("requirement_root")
    meta = task.get("meta") if isinstance(task.get("meta"), dict) else {}
    if not isinstance(raw, str) or not raw.strip():
        if meta.get("solution"):
            hint = ("旧跨仓成员卡不再支持运行时双轨：运行 `atlas solution task create "
                    f"--requirement {meta.get('requirement') or '<REQ>'} --apply` 原地迁移")
        else:
            hint = ("旧活跃直填卡不再支持运行时双轨：运行 `atlas workflow migrate-legacy "
                    f"--unit {task.get('id') or '<ID>'} --apply` 原地迁移")
        return fail("requirement_mode_required",
                    f"任务卡 {task.get('id')} 缺 requirement_root（requirement 模式必填）；{hint}")
    try:
        resolved = resolve_requirement_root(root, raw.strip())
    except (LayoutError, OSError) as exc:
        return fail("requirement_root_unresolvable",
                    f"任务卡 {task.get('id')} 的 requirement_root 无法解析：{raw}（{exc}）")
    if resolved is None:
        return fail("requirement_root_unresolvable",
                    f"任务卡 {task.get('id')} 的 requirement_root 无法解析为唯一合法落点：{raw}"
                    "（越界 / 多命中 / 坏归档）")
    status = read_requirement_fields(resolved).get("状态")
    allowed = PLAN_ALLOWED_STATUSES if phase == "plan" else VERIFY_ALLOWED_STATUSES
    if status in allowed:
        return {"ok": True, "cause": "", "message": "", "root": resolved}
    if phase == "plan":
        if status == "已收口":
            return fail(
                "requirement_unconfirmed",
                f"需求落点 {raw} 状态 = 已收口：已收口节点不再拆卡；"
                "已有在途卡按 verify/finish 正常推进，收口由 finish 收口门统一推进",
                resolved)
        if status == "候选":
            return fail(
                "requirement_unconfirmed",
                f"需求落点 {raw} 状态 = 候选（未确认）：补全确认稿并置 **状态**：已确认 后再 plan",
                resolved)
        return fail(
            "requirement_unconfirmed",
            f"需求落点 {raw} 状态 = {status or '缺失'}（须为 已确认/已拆）："
            "补全确认稿并置 **状态**：已确认 后再 plan", resolved)
    if status == "候选":
        return fail(
            "requirement_unconfirmed",
            f"需求落点 {raw} 状态 = 候选（未确认）：补全确认稿并置 **状态**：已确认（或已拆）"
            f" 后再 {phase}", resolved)
    return fail(
        "requirement_unconfirmed",
        f"需求落点 {raw} 状态 = {status or '缺失'} 非法（{phase} 要求 已确认/已拆/已收口）："
        "先修 requirement.md 状态行", resolved)


def requirement_pointer_text(requirement_root_rel: str) -> str:
    """落点模式卡的 §1 正文指针：需求正文唯一住址在落点，本卡不复制正文。

    权威语义句逐字取 `shared/single-source.md` §4（RFC-20261128-01 规范权威
    改判：原文 = 证据与逐字转录来源；确认稿 = 已确认范围内目标行为的规范；
    冲突不得静默二选一）。连接标点与句前缀属压缩适配，钉串逐字。
    """
    return (
        f"> 需求正文唯一住址：`{requirement_root_rel}`"
        "（requirement.md 确认稿 + 来源材料（`work/` 或落点根报告）；"
        "RFC-20261122-03，本卡不复制正文）。\n"
        f"> 本卡领取条目见本卡 `requirement-items.md` 领取引用表"
        "（来源 = `<落点路径>#<落点ID>`）。\n"
        "> 权威源排序 = 需求原文（转换稿） > 需求 PRD（确认稿） > 任务 PRD"
        " > 设计文档 > 代码惯例；原文 = 证据与逐字转录来源；确认稿 = "
        "已确认范围内目标行为的规范（未变化行为以当前域产品事实为准，"
        "变化行为以已确认需求 delta 为准）；确认稿与原文冲突时不得静默二选一"
        "——登记冲突并重新确认，只有纯转录错误可直接回原文裁决"
        "（RFC-20261128-01）。")


def _claim_table_cells(line: str) -> list[str] | None:
    s = line.strip()
    if not s.startswith("|"):
        return None
    return [c.strip() for c in s.strip("|").split("|")]


def render_claim_items_text(task: dict, requirement_root_rel: str,
                            entries: list[str] | None) -> str:
    """领取表新建时的全文（RFC-20261122-03 / RFC-20261221-02）。

    `entries is None` ⇒ 空骨架（无数据行、无计数行）；否则机器行 + `领取条目数：N`。
    `write_claim_items` 新建路径与孤儿扫描的「整文件等于生成器输出」判据共用本函数。
    """
    lines = [
        f"# 需求条目领取表 — {task['title']}",
        "",
        f"> 落点模式（RFC-20261122-03）：本节点条目在 `{requirement_root_rel}/items.md`（需求变更收口须将正文语义重写并入所属 base 的 `requirement.md` 并带来源 marker，新增条目并入 `items.md`）；"
        "本卡**不复制正文**，只写领取引用行。",
        "> `ID` = 落点条目 ID（如 `R-01`）；`来源` = `<落点路径>#<落点ID>`（项目根相对 POSIX 路径）。",
        "> 条目↔卡允许共担（同一条目跨卡实现合法），覆盖性由 `atlas workflow verify` 跨卡对账。",
        "> 本卡确不承接需求条目时：① 把计数行改为 `领取条目数：0（本卡不承接需求条目）`；"
        "② 删掉全部领取行；③ 同步删掉 coverage-matrix.md 对应行。",
        "",
        "| ID | 来源 |",
        "|---|---|",
    ]
    if entries is None:
        lines.append("")
        return "\n".join(lines)
    lines += [f"| {eid} | {requirement_root_rel}#{eid} |" for eid in entries]
    lines += ["", f"领取条目数：{len(entries)}", ""]
    return "\n".join(lines)


def render_coverage_matrix_text(task: dict, item_ids: list[str]) -> str:
    """覆盖矩阵新建时的全文（#73）：表头 + 每个 ID 一行四格 `UNRESOLVED`。"""
    lines = [
        f"# 需求条目覆盖矩阵 — {task['title']}",
        "",
        "> 每格只能是「覆盖（位置）」或「不涉及（理由）」，两者都给不出写 `UNRESOLVED`；"
        "留空格或存在 UNRESOLVED ⇒ `atlas workflow verify` WARN（纪律面起步，升格 FAIL 另案）。",
        "> 行 = `requirement-items.md` 的条目 ID；实现列以**当前代码**取证，"
        "文档说覆盖而代码没有按未覆盖处理。",
        "",
        "| ID | PRD | 设计文档 | 实现 | E2E |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {eid} | UNRESOLVED | UNRESOLVED | UNRESOLVED | UNRESOLVED |" for eid in item_ids]
    lines.append("")
    return "\n".join(lines)


def claim_table_item_ids(items_text: str) -> list[str]:
    """领取表全部数据行的 ID 列（表序；分隔行与表头不计）。"""
    from _support.workflow_verify import first_table
    rows = first_table(strip_fences(items_text), ("来源",)) or []
    return [row[0] for row in rows[1:] if row and row[0]]


def write_claim_items(task_dir: Path, task: dict,
                      requirement_root_rel: str, *,
                      entries: list[str] | None = None) -> Path:
    """落点模式卡条目领取表（RFC-20261122-03 / RFC-20261221-02）。

    首建按 entries 预填，None 为空骨架。已有表保留人工内容和格式告警，
    仅显式拆分传入列表刷新机器行。
    """
    path = task_dir / REQUIREMENT_ITEMS_FILE
    if path.is_symlink():
        print(f"WARN: 领取表是符号链接，不读写：{path}", file=sys.stderr)
        return path
    if not path.exists():
        path.write_text(render_claim_items_text(task, requirement_root_rel, entries), encoding="utf-8")
        return path

    count_re = re.compile(r"^(\s*领取条目数\s*[：:]\s*)(?:待填|\d+)")

    def _count_line(n: int) -> str:
        return f"领取条目数：{n}"

    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"WARN: 领取表不可读，保留原文件不重写：{path}（{exc}）", file=sys.stderr)
        return path
    # 「本卡不承接需求条目」是人工收窄出口：不回填机器行、不插计数行（否则 0/N 并存）。
    # 判据 = 计数行带标记（骨架说明行本身就含该字串，不能按子串判）。split 与非 split 两分支共用。
    if any(count_re.match(ln) and CLAIM_NONE_MARKER in ln for ln in raw.splitlines()):
        print(f"WARN: {path.name} 已声明「{CLAIM_NONE_MARKER}」，保留原文件不重写", file=sys.stderr)
        return path
    lines = raw.splitlines()
    header_idx = None
    for idx, line in enumerate(lines):
        cells = _claim_table_cells(line)
        if cells and len(cells) >= 2 and cells[0] == "ID" and "来源" in cells[1]:
            header_idx = idx
            break
    if header_idx is None or header_idx + 1 >= len(lines):
        print(f"WARN: {path.name} 表结构不符（缺 | ID | 来源 | 表），保留原文件不重写",
              file=sys.stderr)
        return path
    if entries is None:
        return path
    row_idx = header_idx + 1
    sep_cells = _claim_table_cells(lines[row_idx]) or []
    if sep_cells and all(set(c) <= set("-: ") for c in sep_cells):
        row_idx += 1
    existing: list[tuple[str, str, str]] = []
    j = row_idx
    while j < len(lines):
        cells = _claim_table_cells(lines[j])
        if cells is None:
            break
        if not cells or not cells[0].strip():
            break
        src = cells[1].strip() if len(cells) > 1 else ""
        existing.append((cells[0].strip(), src, lines[j]))
        j += 1
    row_end = j
    manual_rows: list[tuple[str, str]] = []
    manual_by_id: dict[str, str] = {}
    for rid, src, raw_line in existing:
        cells = _claim_table_cells(raw_line) or []
        is_machine = (len(cells) == 2 and src == f"{requirement_root_rel}#{rid}")
        if is_machine:
            continue
        manual_rows.append((rid, raw_line))
        if rid not in manual_by_id:
            manual_by_id[rid] = raw_line
    new_rows: list[str] = []
    used_manual: set[str] = set()
    for eid in entries:
        if eid in manual_by_id:
            new_rows.append(manual_by_id[eid])
            used_manual.add(eid)
        else:
            new_rows.append(f"| {eid} | {requirement_root_rel}#{eid} |")
    for rid, raw_line in manual_rows:
        if rid in used_manual or rid in entries:
            continue
        new_rows.append(raw_line)
    suffix = lines[row_end:]
    count_updated = False
    new_suffix: list[str] = []
    for ln in suffix:
        if count_re.match(ln) and CLAIM_NONE_MARKER not in ln:
            new_suffix.append(count_re.sub(lambda m: m.group(1) + str(len(new_rows)), ln))
            count_updated = True
        else:
            new_suffix.append(ln)
    out_lines = lines[:header_idx + 2] + new_rows + new_suffix
    if not count_updated:
        k = len(out_lines)
        while k > 0 and out_lines[k - 1].strip() == "":
            k -= 1
        out_lines.insert(k, _count_line(len(new_rows)))
    text_out = "\n".join(out_lines)
    if raw.endswith("\n"):
        text_out += "\n"
    path.write_text(text_out, encoding="utf-8")
    return path


def write_coverage_matrix(task_dir: Path, task: dict) -> Path:
    """需求条目覆盖矩阵骨架（#73）：行 = 条目 ID，列 = 四个资产面。

    已存在则跳过；新建时按同目录领取表的数据行 ID 预填，四格 `UNRESOLVED`（plan 时点
    尚未判定；verify 对 `UNRESOLVED` 汇总为一条 WARN，留空则逐格报）。矩阵格值词表与
    verify 判据见 `_support/workflow_verify.py`。
    """
    path = task_dir / COVERAGE_MATRIX_FILE
    if path.is_symlink() or path.exists():
        return path
    items_path = task_dir / REQUIREMENT_ITEMS_FILE
    ids: list[str] = []
    if items_path.is_file() and not items_path.is_symlink():
        try:
            ids = claim_table_item_ids(items_path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            ids = []
    path.write_text(render_coverage_matrix_text(task, ids), encoding="utf-8")
    return path


def update_prd_markdown(existing: str, task: dict) -> str:
    """已有任务卡 `prd.md` 局部更新（RFC-20261222-01/02）。

    只更新 header 机器行（任务编号 / 前置依赖 / 影响业务域）、ATLAS 标记区内
    `atlas-acceptance:` 行与 §1 正文；§2 Confirmed 表、§3 与人工新增节逐字节保留。
    """
    acs = list(task.get("acs") or [])
    acs_str = ", ".join(acs) if acs else "none"
    deps = ", ".join(task.get("depends_on") or []) or "无"
    domains = ", ".join(task.get("affected_domains") or []) or "通用"
    details = task.get("details") or "根据需求完成相应模块改动及验收测试。"
    eol = "\r\n" if "\r\n" in existing else "\n"
    lines = existing.splitlines(keepends=True)
    prose = strip_fences(existing, require_closed=True).split("\n")
    sec1 = next((i for i, ln in enumerate(prose) if re.match(r"^ {0,3}##\s+1\.", ln)), None)
    header_end = sec1 if sec1 is not None else len(lines)
    new_header: list[str] = []
    for ln in lines[:header_end]:
        stripped = ln.rstrip("\r\n")
        if stripped.startswith("**任务编号**："):
            new_header.append(f"**任务编号**：`{task['id']}`  {eol}")
        elif stripped.startswith("**前置依赖**："):
            new_header.append(f"**前置依赖**：`{deps}`  {eol}")
        elif stripped.startswith("**影响业务域**："):
            new_header.append(f"**影响业务域**：`{domains}`{eol}")
        else:
            new_header.append(ln)
    found_acceptance = False
    in_atlas = False
    updated_header: list[str] = []
    for ln in new_header:
        stripped = ln.strip()
        if stripped == "<!-- ATLAS:START -->":
            in_atlas = True
            updated_header.append(ln)
            continue
        if stripped == "<!-- ATLAS:END -->":
            if in_atlas and not found_acceptance:
                updated_header.append(f"atlas-acceptance: {acs_str}{eol}")
                found_acceptance = True
            in_atlas = False
            updated_header.append(ln)
            continue
        if in_atlas and stripped.startswith("atlas-acceptance:"):
            updated_header.append(f"atlas-acceptance: {acs_str}{eol}")
            found_acceptance = True
            continue
        updated_header.append(ln)
    if not found_acceptance:
        if updated_header and updated_header[-1].strip():
            updated_header.append(eol)
        updated_header += [
            f"<!-- ATLAS:START -->{eol}",
            f"atlas-acceptance: {acs_str}{eol}",
            f"<!-- ATLAS:END -->{eol}",
            eol,
        ]
    body_lines = [eol] + [line + eol for line in details.splitlines()] + [eol]
    if sec1 is not None:
        heading = lines[sec1]
        if not heading.endswith(("\n", "\r\n")):
            heading += eol
        end = len(lines)
        for idx in range(sec1 + 1, len(lines)):
            if re.match(r"^ {0,3}##\s", prose[idx]):
                end = idx
                break
        return "".join(updated_header + [heading] + body_lines + lines[end:])
    heading = f"## 1. 任务背景与目标{eol}"
    if updated_header and updated_header[-1].strip():
        updated_header.append(eol)
    return "".join(updated_header + [heading] + body_lines)


def write_task_card(task_dir: Path, task: dict, *,
                    with_requirement_items: bool | None = None,
                    requirement_root_rel: str | None = None,
                    extra_meta: dict | None = None,
                    assignee: str | None = None,
                    requirement_item_ids: list[str] | None = None) -> Path:
    """写入单个任务卡目录（prd.md 与 task.json 增量 merge 写，RFC-20261222-01）。

    - `requirement_root_rel` 必填（requirement 模式：无 root 不写新卡）；
    - 已有 `task.json` 采用增量 merge：只更新本卡已知键，保留未知键（meta / assignee /
      治理键等）；新卡写全量；
    - 已有 `prd.md` 局部更新（header / ATLAS 区 `atlas-acceptance:` / §1 正文），
      §2 Confirmed 表、§3 与人工新增节逐字节保留；
    - `extra_meta` 原子写入 `meta` 嵌套键，`assignee` 原子写入顶层（供 solution task 用）；
    - `requirement_item_ids` = 非 split 单卡默认预填的本节点条目 ID（RFC-20270101-01 子案 A），
      由调用方从落点 `items.md` 解析；领取行 `entries` 三级回退、每级只认 `is None`：
      本卡 `split_entries` → 增量 merge 后保留在 meta 的 `split_entries` → `requirement_item_ids`
      （`[]` 是显式空拆分，不按真值回退）。第三级只在领取表尚不存在时首建（RFC-20270102-01 §2.4）：
      已有表按 `entries=None` 原样保留。
    """
    if task.get("id") == ARCHIVE_DIR:
        raise PlanError(f"任务标识 {ARCHIVE_DIR!r} 与归档目录保留名冲突")
    if not isinstance(requirement_root_rel, str) or not requirement_root_rel.strip():
        raise PlanError("任务卡必须提供 requirement_root（requirement 模式：无根不写卡）")
    requirement_root_rel = requirement_root_rel.strip()
    task_dir.mkdir(parents=True, exist_ok=True)
    prd_path = task_dir / "prd.md"
    task_json_path = task_dir / "task.json"

    prev = None
    if task_json_path.is_file():
        try:
            loaded = json.loads(task_json_path.read_text(encoding="utf-8"))
            prev = loaded if isinstance(loaded, dict) else None
        except (OSError, json.JSONDecodeError):
            prev = None

    if isinstance(prev, dict):
        meta = dict(prev)
        meta["id"] = task["id"]
        meta["title"] = task["title"]
        meta["status"] = (prev.get("status")
                          if prev.get("status") in ("todo", "in_progress", "completed")
                          else "todo")
        meta["depends_on"] = task["depends_on"]
        meta["affected_domains"] = task["affected_domains"]
        meta["acs"] = task["acs"]
        if not (isinstance(prev.get("created_at"), str) and prev["created_at"]):
            meta["created_at"] = date.today().isoformat()
        meta["requirement_root"] = requirement_root_rel
        if task.get("paths"):
            meta["paths"] = list(task["paths"])
        if task.get("split_group"):
            meta["split_group"] = task["split_group"]
            if isinstance(task.get("split_entries"), list):
                meta["split_entries"] = list(task["split_entries"])
        old_split = (prev.get("split_group"), prev.get("split_entries"))
        if meta.get("split_group") is None and prev.get("split_group"):
            meta["split_group"] = prev["split_group"]
            if isinstance(prev.get("split_entries"), list):
                meta["split_entries"] = list(prev["split_entries"])
            print(f"WARN: 卡 {task['id']} 本轮无 split.md 声明，"
                  f"沿用既有拆分归属 {prev['split_group']}", file=sys.stderr)
        new_split = (meta.get("split_group"), meta.get("split_entries"))
        if (old_split[0] is not None or new_split[0] is not None) and old_split != new_split:
            print(f"WARN: 卡 {task['id']} 的拆分声明归属被重跑 plan 改写："
                  f"{old_split[0]}/{old_split[1]} → {new_split[0]}/{new_split[1]}",
                  file=sys.stderr)
        if prev.get("status") != "todo" and (
                prev.get("depends_on") != meta["depends_on"]
                or prev.get("title") != meta["title"]):
            print(f"WARN: 卡 {task['id']} 已推进（{prev.get('status')}），"
                  "重跑 plan 改写了其依赖或标题；请核对该卡的派发约束是否仍符预期",
                  file=sys.stderr)
    else:
        meta = {
            "id": task["id"],
            "title": task["title"],
            "status": "todo",
            "depends_on": task["depends_on"],
            "affected_domains": task["affected_domains"],
            "acs": task["acs"],
            "created_at": date.today().isoformat(),
            "requirement_root": requirement_root_rel,
        }
        if task.get("paths"):
            meta["paths"] = list(task["paths"])
        if task.get("split_group"):
            meta["split_group"] = task["split_group"]
        if isinstance(task.get("split_entries"), list):
            meta["split_entries"] = list(task["split_entries"])

    if extra_meta is not None:
        existing_meta = meta.get("meta") if isinstance(meta.get("meta"), dict) else {}
        merged = dict(existing_meta)
        merged.update({k: v for k, v in extra_meta.items() if v is not None})
        meta["meta"] = merged
    if assignee is not None:
        meta["assignee"] = assignee

    if prd_path.is_file():
        try:
            existing_prd = prd_path.read_bytes().decode("utf-8")
        except (OSError, UnicodeError) as exc:
            raise PlanError(f"已有任务卡不可读，拒绝覆盖：{prd_path}（{exc}）") from exc
        prd_text = update_prd_markdown(existing_prd, task)
    else:
        prd_text = render_prd_markdown(task)
    prd_path.write_bytes(prd_text.encode("utf-8"))
    atomic_write_json(task_json_path, meta)
    # 领取行三级回退（每级只认 is None；RFC-20270101-01 子案 A）：本卡 split_entries →
    # 增量 merge 后保留在 meta 的 split_entries（存量卡曾有 split 归属而本轮无 split.md 时不扩写）
    # → 调用方传入的本节点条目 ID（非 split 单卡默认全领，RFC-20270102-01 §2.4：仅领取表
    # 尚不存在时首建；已有表按 entries=None 原样保留，人工收窄与去计数行不被重跑改写）。
    entries = task.get("split_entries")
    if entries is None:
        entries = meta.get("split_entries")
    if entries is None and requirement_item_ids is not None \
            and not (task_dir / REQUIREMENT_ITEMS_FILE).exists():
        entries = list(requirement_item_ids)
    write_claim_items(task_dir, task, requirement_root_rel, entries=entries)
    write_coverage_matrix(task_dir, task)
    return task_dir


def is_archived_task_dir(tasks_root: Path, task_dir: Path) -> bool:
    """只认 archive/<合法 YYYY-MM>/<任务ID> 三层归档形态。"""
    try:
        rel = Path(task_dir).relative_to(Path(tasks_root))
    except ValueError:
        return False
    return (len(rel.parts) == 3 and rel.parts[0] == ARCHIVE_DIR
            and ARCHIVE_MONTH_RE.fullmatch(rel.parts[1]) is not None)


def load_tasks(tasks_root: Path, *, include_archived: bool = False) -> list[dict]:
    """读取任务元数据并做依赖拓扑排序。

    `include_archived=False`（缺省）只扫**活跃**任务；归档在
    `<tasks_root>/archive/`（issue #70，由 finish / `atlas workflow archive` 迁入），
    带 `_archived: True` 标记，只能经 `include_archived=True` 或 `status --all` 看到。
    """
    if not tasks_root.is_dir():
        return []
    tasks: dict[str, dict] = {}
    for p in sorted(tasks_root.rglob("task.json")):
        rel = p.parent.relative_to(tasks_root)
        under_archive = bool(rel.parts) and rel.parts[0] == ARCHIVE_DIR
        archived_shape = is_archived_task_dir(tasks_root, p.parent)
        if under_archive and not include_archived:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise PlanError(f"任务卡损坏或不可读：{p}（{exc}）") from exc
        if not (isinstance(data, dict) and isinstance(data.get("id"), str)
                and data["id"].strip()):
            raise PlanError(f"任务卡缺少合法字符串 id：{p}")
        if data["id"] in tasks:
            raise PlanError(f"任务 ID 重复：{data['id']}（{tasks[data['id']]['_dir']} / {p.parent}）")
        archived = archived_shape and rel.parts[2] == data["id"]
        data["_dir"] = str(p.parent)
        if archived:
            data["_archived"] = True
        tasks[data["id"]] = data

    # 简单拓扑排序
    sorted_tasks: list[dict] = []
    visited: set[str] = set()

    def visit(tid: str, path: list[str]) -> None:
        if tid in path:
            raise PlanError(f"任务依赖成环：{' -> '.join(path + [tid])}")
        if tid in visited or tid not in tasks:
            return
        for dep in tasks[tid].get("depends_on") or []:
            visit(dep, path + [tid])
        visited.add(tid)
        sorted_tasks.append(tasks[tid])

    for tid in sorted(tasks.keys()):
        visit(tid, [])

    return sorted_tasks
