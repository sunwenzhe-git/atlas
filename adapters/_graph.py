#!/usr/bin/env python3
"""atlas 轻量语义透镜辅助层 —— 两级 cognition.fras 的行解析与反向 1-hop 反查。

定案（RFC-20261119-01 / D202，2026-11-19）：外部 AST 图谱（cgc / FalkorDB）退役，
本模块收敛为纯 FRAS 辅助层：读全局（`.atlas/spec/structure/global/cognition.fras`）
与业务域（`.atlas/spec/structure/current/<domain>/cognition.fras`）的语义行
（另兼容仓根 `aoci.code.txt`），只做两件事——紧凑行解析、以及「R 边指向目标
文件集」的反向单跳反查。消费者 = `scripts/impact_report.py`（aoci_candidates
候选面）与 `_support/recall.py`（结构事实召回）。透镜行由 AOCI 管线 / 人工
增量维护，本层只读不产；中间产物单一位点纪律（`.adapter-out/`）不涉本层。
"""
from __future__ import annotations

import re
from pathlib import Path

# ---------------------------------------------------------------- 轻量语义透镜 (FRAS) 辅助解析

_COGNITION_LINE_RE = re.compile(
    r"^(\S+)\[([A-Z0-9\-]+)\]:\s*F:(.*?)(?:\s*\|\s*R:(.*?))?(?:\s*\|\s*A:(.*?))?(?:\s*\|\s*S:(.*?))?$")


def read_cognition_fras_line(line: str) -> dict | None:
    """解析单条 FRAS 行（语法单源）；坏行/注释/空行返回 None。"""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    m = _COGNITION_LINE_RE.match(line)
    if not m:
        return None
    rel_path, tag, f_desc, r_deps, a_exp, s_const = m.groups()
    deps = []
    if r_deps:
        for item in r_deps.split(","):
            item = item.strip()
            if item.startswith("code:"):
                deps.append(item[5:])
            elif item and item != "-":
                deps.append(item)
    return {
        "path": rel_path,
        "tag": tag,
        "f": (f_desc or "").strip(),
        "r": deps,
        "a": (a_exp or "").strip(),
        "s": (s_const or "").strip(),
    }


def read_cognition_fras(path: Path) -> list[dict]:
    """解析单个 cognition.fras 或 aoci.code.txt 文件中的 FRAS 紧凑条目。"""
    entries = []
    p = Path(path)
    if not p.is_file():
        return entries
    content = p.read_text(encoding="utf-8", errors="replace")
    for line in content.splitlines():
        entry = read_cognition_fras_line(line)
        if entry is not None:
            entries.append(entry)
    return entries


def reverse_1hop_callers(root: Path, target_paths: list[str]) -> list[str]:
    """反向 1-hop 单跳查询：寻找哪些文件的 R 边指向了 target_paths。"""
    root = Path(root)
    normalized_targets = {p.replace("\\", "/").lstrip("./") for p in target_paths if p}
    callers = set()

    candidate_files = []
    structure_root = root / ".atlas" / "spec" / "structure"
    if structure_root.is_dir():
        for fras_file in structure_root.glob("**/cognition.fras"):
            candidate_files.append(fras_file)
    aoci_txt = root / "aoci.code.txt"
    if aoci_txt.is_file():
        candidate_files.append(aoci_txt)

    for cfile in candidate_files:
        for entry in read_cognition_fras(cfile):
            src_path = entry["path"].replace("\\", "/").lstrip("./")
            deps = {d.replace("\\", "/").lstrip("./") for d in entry["r"]}
            if deps.intersection(normalized_targets):
                callers.add(src_path)

    return sorted(callers)


def symbols_in_files(root: Path, touched: list[str]) -> list[dict]:
    """触达文件 → 种子符号候选（path 级透镜：一个文件即一个候选符号）。"""
    return [{"name": p.replace("\\", "/"), "path": p.replace("\\", "/")} for p in touched]
