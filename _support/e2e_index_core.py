"""E2E 索引主表列头与状态字段判据（`rings/e2e/reference.md` §5.2 / §5.4）。"""
from __future__ import annotations

from _support.ac_coverage import split_md_row

MAIN_COLUMNS = ["用例ID", "页面", "中文标题", "类型", "关联AC", "需求", "状态", "状态原因", "分片"]
_STATES = {"red", "prototype-pass", "green", "blocked", "skipped"}
_REASON_STATES = {"blocked", "skipped"}
_REASON_PREFIXES = {"ENV_ISSUE", "NOT_IMPLEMENTED", "SPEC_AMBIGUOUS", "BLOCKED_DEP", "DEFERRED", "OUT_OF_SCOPE", "OTHER"}


def status_reason_presence_issue(status: str, reason: str) -> str | None:
    if (status in _REASON_STATES) != bool(reason):
        return "状态原因/状态不匹配"
    return None


def status_vocab_issues(status: str, reason: str) -> list[str]:
    issues = []
    if status not in _STATES:
        issues.append(f"状态={status}")
    if reason:
        prefix, _, detail = reason.partition("：")
        if prefix not in _REASON_PREFIXES or not detail.strip():
            issues.append(f"状态原因={reason}")
    return issues


def main_case_rows(lines: list[str]):
    """按校验器的单元格规则定位主表和原始行号，跳过其余表格。"""
    header = None
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            header = None
            continue
        cells = split_md_row(line)
        if header is None:
            header = cells
        elif header == MAIN_COLUMNS and len(cells) >= 8 and cells[0].startswith("E2E-"):
            yield i, cells
