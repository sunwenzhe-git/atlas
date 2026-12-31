"""进度查询的只读证据索引。条目按节点定位，AC 和用例按卡列出，不推断逐条覆盖。"""
from __future__ import annotations

import re
from pathlib import Path

from _support import case_id
from _support.ac_coverage import split_acs
from _support.e2e_index_core import (
    MAIN_COLUMNS, main_case_rows, status_reason_presence_issue, status_vocab_issues,
)
from _support.e2e_external import external_results_path
from _support.layout import Layout, load_layout
from _support.workflow_verify import VERIFY_CHECK_FILE, read_check_state
from _support.workflow_plan import (
    AC_DOMAIN_CARD_RE, AC_PLAN_CARD_RE, AC_RE, _split_md_row, ac_definition_rows,
    logical_requirement_root_ref, resolve_requirement_root, strip_card_ignored,
)

_LIMIT = 8
_MAX_BYTES = 1024 * 1024


def _file(root: Path, path: Path) -> str | None:
    """只引用实际存在的仓内文件；不把符号链接重定向或不安全的路径交给下游。"""
    try:
        rel = path.relative_to(root).as_posix()
        if (len(rel) <= 300 and rel.isprintable() and path.resolve() == path
                and path.is_file()):
            return rel
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def _read(root: Path, path: Path) -> str:
    if not _file(root, path):
        raise ValueError("不可用的证据来源")
    with path.open("rb") as stream:
        data = stream.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("证据来源超过读取上限")
    return data.decode("utf-8")


def _items(root: Path, task: dict, refs: list[tuple[str, str]], out: dict) -> None:
    ref = task.get("requirement_root")
    if (not isinstance(ref, str) or not ref or not ref.isprintable() or len(ref) > 300
            or Path(ref).anchor or ".." in Path(ref).parts):
        raise ValueError("无有效落点")
    node = resolve_requirement_root(root, ref)
    if node is None or ref != logical_requirement_root_ref(root, node):
        raise ValueError("落点不唯一")
    path = node / "items.md"
    text = strip_card_ignored(_read(root, path))
    out["items_file"] = path.relative_to(root).as_posix()
    wanted = list(dict.fromkeys(iid for source, iid in refs
                                if source == ref and re.fullmatch(r"R-\d{2,3}", iid)))
    if len(wanted) != len(set(refs)):
        out["notes"].append("部分领取引用不属于本节点或编号无效，未关联。")
    out["omitted"]["items"] = max(0, len(wanted) - _LIMIT)
    wanted = wanted[:_LIMIT]
    excerpts: dict[str, str | None] = {}
    in_table = False
    for line in text.splitlines():
        cells = _split_md_row(line)
        if not cells:
            in_table = False
        elif cells == ["ID", "页码", "章节", "原文"]:
            in_table = True
        elif in_table and cells[0] in wanted:
            iid = cells[0]
            if iid in excerpts or len(cells) != 4 or not cells[3]:
                excerpts[iid] = None
                continue
            value = "".join(c if c.isprintable() else " " for c in cells[3])
            excerpts[iid] = value if len(value) <= 100 else value[:99] + "…"
    for iid in wanted:
        out["items"].append({"id": iid, "excerpt": excerpts.get(iid)})
    if any(not row['excerpt'] for row in out["items"]):
        out["notes"].append("条目原文缺失、重复或格式异常，请核对条目表。")


def _definitions(lay: Layout, out: dict) -> None:
    wanted = {row['id'] for row in out["acs"] if not AC_PLAN_CARD_RE.fullmatch(row['id'])}
    if not wanted:
        return
    facts = lay.facts
    if facts.conflicts():
        raise ValueError("事实目录冲突")
    locations: dict[str, str | None] = {}
    budget = 8 * _MAX_BYTES
    for path in facts.domains():
        budget -= path.stat().st_size
        if budget < 0:
            raise ValueError("事实扫描超过上限")
        for ac, line in ac_definition_rows(_read(lay.root, path)):
            if ac in wanted:
                rel = path.relative_to(lay.root).as_posix()
                locations[ac] = None if ac in locations else f"{rel}:{line}"
    for row in out["acs"]:
        row['definition'] = locations.get(row['id'])
    if any(not row['definition'] for row in out["acs"]):
        out["notes"].append("部分 AC 没有唯一的域产品事实定义。")


def _cases(lay: Layout, out: dict) -> None:
    lines = strip_card_ignored(_read(lay.root, lay.e2e_index)).splitlines()
    out["index"] = lay.e2e_index.relative_to(lay.root).as_posix()
    wanted = {row['id'] for row in out["acs"]}
    matches = {}
    seen = set()
    for _, cells in main_case_rows(lines):
        cid = cells[0]
        if cid in seen:
            matches.pop(cid, None)
            out["notes"].append("索引有重复用例编号，已排除。")
            continue
        seen.add(cid)
        acs = sorted(wanted.intersection(split_acs(cells[4])))
        if not acs:
            continue
        if len(cells) != len(MAIN_COLUMNS) or not re.fullmatch(case_id.GRAMMAR, cid):
            out["notes"].append("索引存在无效用例行，已跳过。")
            continue
        status, reason = cells[6:8]
        if status_vocab_issues(status, reason) or status_reason_presence_issue(status, reason):
            status = "unknown"
        matches[cid] = (acs, status, cells[8])
    for cid, (acs, status, link) in list(matches.items())[:_LIMIT]:
        if link.startswith("["):
            link = link.partition("](")[2].removesuffix(")") if link.endswith(")") else ""
        rel = link.split("#", 1)[0].removeprefix("./")
        shard = None
        if re.fullmatch(r"cases/[^\\\s()]+\.md", rel) and ".." not in Path(rel).parts:
            shard = _file(lay.root, lay.e2e_dir / rel)
        out["cases"].append({"id": cid, "acs": acs, "index_status": status, "shard": shard})
    out["omitted"]["cases"] = max(0, len(matches) - _LIMIT)
    if not matches:
        out["notes"].append("索引未定位到关联用例。")


def _checks(root: Path, task_dir: Path, out: dict) -> None:
    path = task_dir / VERIFY_CHECK_FILE
    if not path.exists() and not path.is_symlink():
        return
    rel = _file(root, path)
    if not rel or path.stat().st_size > _MAX_BYTES:
        raise ValueError("检查记录不可用")
    checks = read_check_state(task_dir)  # 旧命令只在内存转换，绝不回显原文。
    out["check_file"] = rel
    out["checks"] = [{"status": check["status"], "digest": (check.get("command_sha256") or "")[:12]}
                     for check in reversed(checks[-3:])]
    out["omitted"]["checks"] = max(0, len(checks) - 3)


def task_evidence(root: Path, task: dict, refs: list[tuple[str, str]], task_dir: Path,
                  review_file: Path | None) -> dict:
    out = {"items_file": None, "items": [], "acs": [], "index": None, "cases": [],
           "e2e_execution": "unverified", "e2e_files": [], "check_file": None, "checks": [],
           "review_file": _file(root, review_file) if review_file else None,
           "omitted": {}, "notes": []}
    try:
        _checks(root, task_dir, out)
    except (OSError, ValueError, RuntimeError):
        out["notes"].append("历史检查记录不可用。")
    try:
        _items(root, task, refs, out)
    except (OSError, ValueError, RuntimeError):
        out["notes"].append("需求条目表不可用，未提取原文。")
    declared = task.get("acs") or []
    valid = [ac for ac in declared if isinstance(ac, str) and len(ac) <= 100
             and (AC_RE.fullmatch(ac) or AC_DOMAIN_CARD_RE.fullmatch(ac))]
    if len(valid) != len(declared):
        out["notes"].append("已跳过无效 AC 编号。")
    ids = list(dict.fromkeys(valid))
    out["acs"] = [{"id": ac, "definition": None} for ac in ids[:_LIMIT]]
    out["omitted"]["acs"] = len(ids) - len(out["acs"])
    try:
        lay = load_layout(root)
    except (OSError, ValueError, RuntimeError):
        out["notes"].append("资产路径不可用。")
        return out
    if ids:
        try:
            _definitions(lay, out)
        except (OSError, ValueError, RuntimeError):
            out["notes"].append("域产品事实不可用、冲突或超过读取上限。")
        try:
            _cases(lay, out)
        except (OSError, ValueError, RuntimeError):
            out["notes"].append("用例索引缺失、不可用或超过读取上限，未定位关联用例。")
        for path in (lay.e2e_run_dir / "results.json", external_results_path(root), lay.console_ledger):
            rel = _file(root, path)
            if rel:
                out["e2e_files"].append(rel)
    out["notes"] = list(dict.fromkeys(out["notes"]))
    return out


def render_evidence(ev: dict) -> list[str]:
    lines = ["  证据位置（本卡范围，条目与 AC 不按顺序配对）："]
    if ev['items_file']:
        lines.append(f"    条目表：{ev['items_file']}")
    for row in ev["items"]:
        lines.append(f"    {row['id']} 原文摘录：{row['excerpt'] or '未定位'}")
    for row in ev["acs"]:
        lines.append(f"    {row['id']} 定义：{row['definition'] or '未定位'}")
    if ev["index"]:
        lines.append(f"    用例索引：{ev['index']}")
    for row in ev["cases"]:
        acs = "、".join(row["acs"])
        lines.append(f"    {row['id']} ← {acs}；索引 {row['index_status']}；{row['shard'] or '分片未定位'}")
    if ev['acs']:
        files = "、".join(ev['e2e_files']) or "未定位"
        lines.append(f"    仓级 E2E 记录（本次执行未证实）：{files}")
    if ev['check_file']:
        history = "、".join(" ".join((c["digest"] or "无摘要", c["status"])) for c in ev['checks'])
        lines.append(f"    历史检查（非本次结论）：{ev['check_file']} {history}")
    if ev['review_file']:
        lines.append(f"    历史审查报告：{ev['review_file']}")
    for key, label in [("items", "条目"), ("acs", "验收项"), ("cases", "用例"), ("checks", "历史检查")]: 
        if ev['omitted'].get(key):
            lines.append(f"    已省略 {ev['omitted'][key]} 个{label}，请查原文件。")
    lines.extend("    " + note for note in ev['notes'])
    return lines