"""域级 PRD 表锚单源（RFC-20261128-01-B3 提案 §3）。

fact_writeback 写回引擎的行定位锚在此单源化；`validators/validate_facts.py`
现有内联锚记为**待迁移债**——本模块不得反向 import validators（`tests/
test_shared_kernel.py` 棘轮：`_support/` 不得加载 validators，存量只减不增），
漂移防线 = 每锚一条 fixture 双跑比对钉（`tests/test_fact_writeback.py` 同口径族）。

行操作模型（B3 提案 D2/D3）：
- 单元格切分：先按未转义竖线切列，单元格内 `\\|` 转义还原；序列化时反向转义。
- 锚定：按「列头名 + 单元格值」定位行，不依赖列序号。
"""
from __future__ import annotations

import re
from pathlib import Path

# 与 validators/validate_facts.py 同口径的正则词表（待迁移债；同口径钉防漂移）。
FN_ID_RE = re.compile(r"FN-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+")
RULE_ID_RE = re.compile(r"\b[A-Z][A-Z0-9]+(?:-[A-Z0-9]+)*-R-\d+")
_AC_CODE = r"[A-Z0-9]+(?:-[A-Z0-9]+)*"
AC_ID_RE = re.compile(rf"AC-{_AC_CODE}-\d{{2,3}}")
STRUCT_LIST_HEAD = "#### 结构类 AC 清单"
UNVER_LIST_HEAD = "#### 不可验 AC 清单"
RULE_FUNC_COL = "所属功能"


def split_row_cells(line: str) -> list[str]:
    """表格行 → 单元格序列：先按未转义竖线切列，`\\|` 还原为 `|`，两端 strip。"""
    cells: list[str] = []
    buf: list[str] = []
    escaped = False
    for ch in line:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\":
            buf.append("\\")
            escaped = True
            continue
        if ch == "|":
            cells.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    cells.append("".join(buf))
    # 去掉行首尾空列（管道定界），转义还原，strip
    trimmed = cells[1:] if cells and cells[0].strip() == "" else cells
    if trimmed and trimmed[-1].strip() == "":
        trimmed = trimmed[:-1]
    return [c.strip().replace("\\|", "|") for c in trimmed]


def join_row_cells(cells: list[str]) -> str:
    """单元格序列 → 表格行：`|` 转义为 `\\|`，管道定界。"""
    escaped = [c.replace("\\", "\\\\").replace("|", "\\|") for c in cells]
    return "| " + " | ".join(escaped) + " |"


def heading_span(text: str, heading_re: re.Pattern[str]) -> tuple[int, int, int]:
    """标题节边界：返回 (标题行号, 节起始内容行, 节结束行)——至下一个同级或更高级标题。"""
    lines = text.splitlines()
    start = None
    level = 0
    for i, line in enumerate(lines):
        m = heading_re.match(line)
        if m:
            start = i
            level = len(m.group(1))
            break
    if start is None:
        return -1, -1, -1
    stop_re = re.compile(r"^(#{1,%d})\s" % level)
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if stop_re.match(lines[j]):
            end = j
            break
    return start, start + 1, end


def find_table_span(lines: list[str], lo: int, hi: int,
                    header_needles: tuple[str, ...]) -> tuple[int, int] | None:
    """在 [lo, hi) 内找第一张表头含全部 needle 的表格，返回 (表头行号, 表尾行号+1)。"""
    for i in range(lo, min(hi, len(lines))):
        if lines[i].lstrip().startswith("|") and all(n in lines[i] for n in header_needles):
            j = i + 1
            if j < hi and re.match(r"^\|[\s\-:|]+\|\s*$", lines[j]):
                j += 1
            while j < min(hi, len(lines)) and lines[j].lstrip().startswith("|"):
                j += 1
            return i, j
    return None


def locate_id_row(lines: list[str], lo: int, hi: int, id_re: re.Pattern[str],
                  cell_index: int = 0) -> int:
    """在 [lo, hi) 内找首行：其第 cell_index 个单元格匹配 id_re。返回行号或 -1。"""
    for i in range(lo, min(hi, len(lines))):
        line = lines[i]
        if not line.lstrip().startswith("|") or re.match(r"^\|[\s\-:|]+\|\s*$", line):
            continue
        cells = split_row_cells(line)
        if len(cells) > cell_index and id_re.fullmatch(cells[cell_index].strip().strip("`")):
            return i
    return -1


def last_table_row(lines: list[str], lo: int, hi: int) -> int:
    """[lo, hi) 内最后一个表格数据行号（append 位置 = 该行 + 1）。返回 -1 表示无表。"""
    last = -1
    for i in range(lo, min(hi, len(lines))):
        s = lines[i].lstrip()
        if s.startswith("|") and not re.match(r"^\|[\s\-:|]+\|\s*$", s):
            last = i
    return last


def section_text(text: str, section_num: str) -> str:
    """按节号取节文本（与 validate_facts.section_of 同口径：`## <num>、` 前缀）。"""
    m = re.search(rf"^##\s*{re.escape(section_num)}[、\.].*?(?=^##\s|\Z)", text, re.M | re.S)
    return m.group(0) if m else ""


def version_of(text: str) -> str | None:
    m = re.search(r"^version:\s*(\d+(?:\.\d+){1,2})\s*$", text, re.M)
    return m.group(1) if m else None


def bump_version(text: str) -> tuple[str, str] | None:
    """frontmatter version patch+1，返回 (新文本, 新版本)；无 frontmatter version ⇒ None。"""
    m = re.search(r"^version:\s*(\d+)\.(\d+)\.(\d+)\s*$", text, re.M)
    if not m:
        return None
    new_v = f"{m.group(1)}.{m.group(2)}.{int(m.group(3)) + 1}"
    return (text[:m.start()] + f"version: {new_v}" + text[m.end():], new_v)
