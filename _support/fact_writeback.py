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
import subprocess
import sys
import tempfile
from pathlib import Path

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
DOMAIN_HEADING_RE = re.compile(r"^#{1,6}\s+.*按域变更.*delta\s*$", re.M)
DOMAIN_SUB_RE = re.compile(r"^#{2,6}\s+域：(?P<slug>[a-z0-9][a-z0-9-]+|__global__)\s*$", re.M)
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
    out = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(root),
                         capture_output=True, timeout=15)
    return _sha256(out.stdout) if out.returncode == 0 else None


def _git_add(root: Path, rels: list[str]) -> None:
    if rels:
        subprocess.run(["git", "add", *rels], cwd=str(root), check=False,
                       capture_output=True, timeout=30)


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
    m = re.search(r"^#{1,6}\s+[^\n]*按域变更[^\n]*delta[^\n]*$", req_text, re.M)
    if not m:
        raise DeltaParseError(["缺「按域变更 delta」节（已确认态必填，§12.6 建议结构第 5 节）"])
    lines = req_text.splitlines()
    start = req_text[:m.start()].count("\n")
    level = len(m.group(0).strip().split(" ")[0])
    stop = len(lines)
    for j in range(start + 1, len(lines)):
        hm = re.match(r"^(#{1,%d})\s" % level, lines[j])
        if hm:
            stop = j
            break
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
            if not line.lstrip().startswith("|"):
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
    tmp = doc.with_name(doc.name + ".tmp")
    tmp.write_text(updated, encoding="utf-8", newline="\n")
    os.replace(tmp, doc)
    _git_add(root, [doc.relative_to(root).as_posix()])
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
    rows = [r for r in attempts_load(req_root) if not r.get("superseded_by")]
    return rows[-1] if rows else None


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
    return out


# ───────────────────── D3/D4：按域应用 + 逐行对账 ─────────────────────────────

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
        if op == "modify":
            if delta["before_cells"] and current_cells != delta["before_cells"]:
                conflicts.append(
                    f"{ttype} {tid} 变更前与现行行不一致（冲突摘要：delta 期望 "
                    f"{' | '.join(delta['before_cells'])}；现行 {' | '.join(current_cells)}）")
                continue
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


def _advance_status_line(text: str) -> str | None:
    """状态行推进：现值 ∈ {已拆, 已确认} ⇒ 已收口；否则 None（跳过记 finding）。"""
    m = re.search(r"^(\*\*状态\*\*[：:])(已拆|已确认)\s*$", text, re.M)
    if not m:
        return None
    return text[:m.start()] + m.group(1) + "已收口" + text[m.end():]


def run_closeout_gate(root: Path, req_root_rel: str, *,
                      dry_report: bool = False) -> dict:
    """收口门本体（cmd_finish 在 finish_task 返回后调用；宽车道——不齐走人工提示）。

    返回 {status, skipped_reason?, domains, report, written_files, status_advanced, findings}。
    """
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
        gate["skipped_reason"] = "already_closed"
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
    try:
        deltas = parse_domain_deltas(
            (req_dir / "requirement.md").read_text(encoding="utf-8", errors="replace"),
            affected, global_flag)
    except DeltaParseError as exc:
        gate["skipped_reason"] = "delta_parse_failed"
        gate["findings"] = exc.findings
        return gate
    closure = closure_check(deltas, affected, global_flag)
    if closure:
        gate["skipped_reason"] = "change_package_incomplete"
        gate["findings"] = closure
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

    # 逐域：对账 + 应用
    snapshot = _snapshot_hashes((req_dir / "requirement.md").read_text(encoding="utf-8",
                                                                  errors="replace"))
    domain_results: dict[str, dict] = {}
    written: dict[str, str] = {}
    requirements_meta_writes: list[str] = []
    any_applied = False
    attempt = current_attempt(req_dir)
    attempt_id = attempt["attempt_id"] if attempt else \
        f"fw-{_sha256((req_dir.name + str(len(attempts_load(req_dir)))).encode())[:8]}"
    req_text_current = None
    for slug in sorted(set(affected) | ({GLOBAL_KEY} if global_flag else set())):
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
        text = path.read_text(encoding="utf-8")
        work_sha = _file_sha256(path)
        need_rebase = snapshot.get(slug) not in (None, work_sha)
        conflicts: list[str] = []
        if need_rebase:
            # 逐行 before 匹配（可证明非重叠）
            lines = text.splitlines()
            for d in deltas_dom:
                if d["op"] == "add":
                    loc = _locate_target(lines, d)
                    if loc and loc[2] >= 0:
                        conflicts.append(f"{d['target_type']} {d['target_id']} add 目标已存在")
                else:
                    loc = _locate_target(lines, d)
                    if loc is None or loc[2] < 0:
                        conflicts.append(
                            f"{d['target_type']} {d['target_id']} 目标行不存在（漂移或 id 错）")
                    elif d["before_cells"] and \
                            split_row_cells(lines[loc[2]]) != d["before_cells"]:
                        conflicts.append(
                            f"{d['target_type']} {d['target_id']} 变更前与现行行不一致（漂移重叠）")
            if conflicts:
                domain_results[slug] = {"status": "conflict", "conflicts": conflicts,
                                        "written_files": []}
                continue
            # 自动 rebase：新 attempt + **单域**快照行重锚（旧 attempt superseded；
            # NF-A 初稿复用 build_snapshot_lines 全量重验把无关域拽进冲突——测试咬出）
            if attempt:
                attempt["superseded_by"] = f"{attempt_id}-rebased"
                attempts_append(req_dir, attempt)
            attempt_id = f"{attempt_id}-r{len(attempts_load(req_dir))}"
            if req_text_current is None:
                req_text_current = (req_dir / "requirement.md").read_text(encoding="utf-8")
            req_text_current = rebase_snapshot_line(req_text_current, slug, path, root)
        else:
            req_text_current = req_text_current  # 无 rebase：维持
        # 行编辑（内存成文）
        lines = text.splitlines()
        new_lines, dom_conflicts = _apply_deltas(lines, deltas_dom)
        # retire 依赖闭包（候选文档基面，NF2）
        new_lines, closure_conf = _apply_retire_netting(
            new_lines, deltas_dom, conflicts=dom_conflicts)
        conflicts.extend(closure_conf)
        if conflicts:
            domain_results[slug] = {"status": "conflict", "conflicts": conflicts,
                                    "written_files": []}
            continue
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
        readme_bundle = _readme_count_row_lines(root)
        readme_rel = None
        candidate_text = "\n".join(new_lines)
        counts = (
            len(set(FN_ID_RE.findall(candidate_text))),
            len(set(RULE_ID_RE.findall(candidate_text))),
            len(set(AC_ID_RE.findall(candidate_text))),
        )
        if readme_bundle:
            readme_path, rlines = readme_bundle
            rlines, readme_err = _sync_readme_counts(readme_path, rlines, slug, counts)
            if readme_err:
                domain_results[slug] = {"status": "failed", "reason": readme_err,
                                        "written_files": []}
                continue
            readme_rel = readme_path.relative_to(root).as_posix()
            written[readme_rel] = "\n".join(rlines) + "\n"
        written[rel_prd] = "\n".join(new_lines) + "\n"
        # 差分校验（先内存成文 → 校验 → 过才落盘）
        new_fails, env_errs = _differential_validate(root, written)
        if env_errs or new_fails:
            for k in [k for k in written if k in (readme_rel, rel_prd)]:
                written.pop(k, None)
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
        domain_results[slug] = {"status": "applied", "written_files": [rel_prd] +
                                ([readme_rel] if readme_rel else [])}
        any_applied = True
    # 落盘（applied 域）
    applied_files: list[str] = []
    if not dry_report:
        for rel, content in written.items():
            target = root / rel
            tmp = target.with_name(target.name + ".fw-tmp")
            tmp.write_text(content, encoding="utf-8", newline="\n")
            os.replace(tmp, target)
            applied_files.append(rel)
        _git_add(root, applied_files)
    # 需求元数据写（快照 rebase：顺序合成后的单一文本，一次落盘）
    if req_text_current is not None:
        doc = req_dir / "requirement.md"
        tmp = doc.with_name(doc.name + ".fw-tmp")
        tmp.write_text(req_text_current, encoding="utf-8", newline="\n")
        os.replace(tmp, doc)
        _git_add(root, [doc.relative_to(root).as_posix()])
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
            rec["written_sha256"] = _sha256(
                (root / (r.get("written_files") or [""])[0]).read_bytes()
            ) if r.get("written_files") else ""
            rec["fact_hash"] = snapshot.get(slug, "")
        else:
            rec["reason"] = r.get("reason") or "；".join(r.get("conflicts") or [])
        domains_rec[slug] = rec
    attempts_append(req_dir, {
        "attempt_id": attempt_id, "started_at": _now_iso(),
        "domains": domains_rec,
    })
    # 收口推进（复评 B-2 NF-A）：全部机器域 applied 且**无 skipped/failed/conflict**
    # 才推进——skipped 域（global_writeback_manual/domain_file_missing）的事实面
    # 机器未见证，机器不得代置已收口（§12.8 时序）；skipped 域列人工义务清单。
    status_advanced = False
    manual_duties = [f"域 {slug}：{r.get('reason') or r.get('skipped_reason') or 'skipped'}"
                     for slug, r in domain_results.items() if r["status"] == "skipped"]
    if (domain_results
            and all(r["status"] == "applied" for r in domain_results.values())
            and not any(r["status"] == "skipped" for r in domain_results.values())):
        doc = req_dir / "requirement.md"
        text = doc.read_text(encoding="utf-8")
        advanced = _advance_status_line(text)
        if advanced:
            tmp = doc.with_name(doc.name + ".fw-tmp")
            tmp.write_text(advanced, encoding="utf-8", newline="\n")
            os.replace(tmp, doc)
            _git_add(root, [doc.relative_to(root).as_posix()])
            status_advanced = True
        else:
            gate["findings"].append("状态行不在 {已拆,已确认}，跳过推进")
    # 索引刷新（≥1 域 applied 才刷）
    if any_applied and not dry_report:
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
    gate["written_files"] = applied_files
    gate["status_advanced"] = status_advanced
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
    from _support.workflow_plan import read_requirement_fields, resolve_requirement_root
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
        out.add(f"{req_dir.relative_to(root).as_posix()}/{ATTEMPTS_FILE}")
    except (LayoutError, ValueError, OSError):
        return out
    return out
