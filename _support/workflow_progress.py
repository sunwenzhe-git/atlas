#!/usr/bin/env python3
"""Atlas Workflow Progress —— in_progress 任务进度只读探针 (RFC-20261122-02)。

四格聚合「做到哪」的**既有证据**（纯派生：不写盘、不改状态、零新字段、零新门）：
  派工（dispatch.md + AC/paths）· 实现（暂存区 diff ∩ paths，中性计数）
  审查（product/reviews 轮次，按〔日期,轮号〕排序）· 对账（coverage-matrix 填写进度）

口径纪律：
- 暂存区是仓库级：范围外文件**含其他在途任务的正常暂存**，不暗示跑偏（Major-3）；
- 轮号按日重置：跨日轮次不连续，计数必须按「跨 N 日共 M 轮」分段（Minor-4）；
- git 不可用与暂存为空分开呈现（复用 `staged_files` 的 `None`/`[]` 语义，Minor-6）；
- 命中 = 路径级存在性（`hit_path` 同 dispatch 口径），**非内容级证据**——AC 级结论
  只认 verify 与 review.json（Minor-10 盲区注记）。

纯标准库。
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Callable

from _support.workflow_context import hit_path
from _support.workflow_finish import REVIEW_DIR_PREFIX_RE, scan_review_rounds, staged_files
from _support.workflow_plan import load_tasks
from _support.workflow_verify import MATRIX_COLUMNS, first_table

MATRIX_FILE = "coverage-matrix.md"
DISPATCH_FILE = "dispatch.md"
UNRESOLVED_TOKEN = "UNRESOLVED"


def _classify_staged(staged: list[str] | None, paths: list[str] | None) -> dict:
    """实现格：暂存文件按任务 paths 分内外（中性计数；None = 非 git 环境）。"""
    if staged is None:
        return {"kind": "unavailable", "inside": [], "outside": [],
                "note": "非 git 环境（无法读取暂存区）"}
    if not staged:
        return {"kind": "empty", "inside": [], "outside": [],
                "note": "暂存区为空（尚未 `git add`）"}
    globs = [str(p).strip() for p in (paths or []) if str(p).strip()]
    if not globs:
        return {"kind": "partial", "inside": [], "outside": sorted(staged),
                "note": f"暂存 {len(staged)} 文件；任务卡未声明 paths，无法分内外"}
    inside = [f for f in staged if any(hit_path(f, g) for g in globs)]
    outside = [f for f in staged if f not in inside]
    return {"kind": "partial", "inside": inside, "outside": outside,
            "note": "范围外含其他在途任务的正常暂存，不必然是跑偏"}


def _classify_matrix(task_dir: Path) -> dict:
    """对账格：coverage-matrix 逐列「已填 / 总行 / UNRESOLVED」（无矩阵不报错）。"""
    path = task_dir / MATRIX_FILE
    if not path.is_file():
        return {"present": False, "rows": 0, "columns": {},
                "note": "无矩阵（plan 未带 --requirement 的非需求驱动卡，不判）"}
    rows = first_table(path.read_text(encoding="utf-8", errors="replace"), MATRIX_COLUMNS)
    if rows is None:
        return {"present": True, "rows": 0, "columns": {},
                "note": "矩阵存在但无合法表（表头须含 " + " / ".join(MATRIX_COLUMNS) + "）"}
    header, data_rows = rows[0], rows[1:]
    col_idx = {name: next((i for i, c in enumerate(header) if name in c), None)
               for name in MATRIX_COLUMNS}
    columns: dict[str, dict] = {}
    for name, idx in col_idx.items():
        filled = unresolved = 0
        for row in data_rows:
            value = row[idx].strip() if (idx is not None and len(row) > idx) else ""
            if not value:
                continue
            if UNRESOLVED_TOKEN in value:
                unresolved += 1
            else:
                filled += 1
        columns[name] = {"filled": filled, "unresolved": unresolved}
    return {"present": True, "rows": len(data_rows), "columns": columns, "note": ""}


def _latest_review(rounds: list[tuple[str, int, Path]]) -> dict | None:
    """最近轮 = （目录日期, 轮号）排序最大者；结论读 `status`/`ok`（口径同终报）。"""
    if not rounds:
        return None
    date_str, round_no, path = rounds[-1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"date": date_str, "round": round_no, "status": "UNKNOWN", "ok": None}
    return {"date": date_str, "round": round_no,
            "status": str(data.get("status") or "unknown").strip().upper(),
            "ok": data.get("ok")}


def _latest_review_report(root: Path, unit: str) -> dict | None:
    """只读读取最新审查报告：优先最新 `<date>-impl-review-<unit>/review.json`，无则回退 findings 轮次。"""
    reviews_dir = root / "product" / "reviews"
    if reviews_dir.is_dir():
        pat = re.compile(REVIEW_DIR_PREFIX_RE + re.escape(unit) + "$")
        candidates = sorted(p for p in reviews_dir.iterdir() if p.is_dir() and pat.match(p.name))
        if candidates:
            review_file = candidates[-1] / "review.json"
            if review_file.is_file():
                try:
                    data = json.loads(review_file.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    return {"status": "UNKNOWN", "ok": None, "scope": None, "source": "review.json"}
                if isinstance(data, dict):
                    return {
                        "status": str(data.get("status") or "UNKNOWN").strip().upper(),
                        "ok": data.get("ok"),
                        "scope": data.get("review_scope") if isinstance(data.get("review_scope"), dict) else None,
                        "source": "review.json",
                    }
    rounds = scan_review_rounds(root, unit)
    rv = _latest_review(rounds)
    if rv is None:
        return None
    return {"status": rv.get("status", "UNKNOWN"), "ok": rv.get("ok"), "scope": None, "source": "findings"}


def _review_scope_stale(root: Path, scope: dict | None, staged: list[str] | None) -> bool:
    """纯文件级只读新鲜度核对（不触发白名单外 git 子进程）。"""
    if not isinstance(scope, dict) or not staged:
        return False
    files = scope.get("files") or []
    if not isinstance(files, list) or not files:
        return False
    recorded = {f.get("path"): f.get("sha256", "") for f in files if isinstance(f, dict) and f.get("path")}
    if not recorded:
        return False
    review_prefixes = ("product/reviews/", "product/e2e/reviews/")
    for p in staged:
        if p not in recorded and not p.startswith(review_prefixes):
            return True
    if scope.get("hash_source", "worktree") == "worktree":
        for p in set(recorded) & set(staged):
            fp = root / p
            if not fp.is_file():
                return True
            try:
                digest = hashlib.sha256(fp.read_bytes()).hexdigest()
            except OSError:
                return True
            if digest != recorded[p]:
                return True
    return False


def _review_is_ready_for_finish(rv: dict | None) -> bool:
    """严格对齐 check_task_review_passed：必须 status == PASS 且 ok is not False。"""
    if not isinstance(rv, dict):
        return False
    return str(rv.get("status") or "").strip().upper() == "PASS" and rv.get("ok") is not False


def task_next_action(
    root: Path,
    task: dict,
    *,
    completed_ids: set[str] | None = None,
    latest_review: dict | None = None,
    has_dispatch: bool | None = None,
    staged: list[str] | None = None,
    staged_loader: Callable[[], list[str] | None] | None = None,
) -> dict[str, str]:
    """单源计算任务卡的下一步确定性动作（纯只读，零多模式分叉）。"""
    uid = str(task.get("id") or "")
    status = str(task.get("status") or "unknown").strip()
    archived = bool(task.get("_archived"))

    if status == "completed":
        if archived:
            return {"stage": "archived", "command": "", "summary": "已归档（只读历史记录）"}
        return {
            "stage": "archive",
            "command": f"atlas workflow archive --unit {uid}",
            "summary": "任务已完成，可归档至 .atlas/tasks/archive/",
        }

    if status == "todo":
        deps = [str(d).strip() for d in (task.get("depends_on") or []) if str(d).strip()]
        if completed_ids is not None:
            missing_deps = [d for d in deps if d not in completed_ids]
            if missing_deps:
                return {
                    "stage": "blocked",
                    "command": "",
                    "summary": f"等待前置依赖完成：{', '.join(missing_deps)}",
                }
        return {
            "stage": "dispatch",
            "command": f"atlas workflow dispatch --unit {uid}",
            "summary": "提取最小上下文并派发任务",
        }

    if status != "in_progress":
        return {"stage": "unknown", "command": "", "summary": f"状态为 {status}，请核对 task.json"}

    task_dir = Path(task.get("_dir") or (root / ".atlas" / "tasks" / uid))
    dispatch_ok = (task_dir / DISPATCH_FILE).is_file() if has_dispatch is None else has_dispatch
    if not dispatch_ok:
        return {
            "stage": "dispatch",
            "command": f"atlas workflow dispatch --unit {uid}",
            "summary": "尚未生成派工单，先派发最小上下文",
        }

    def _get_staged() -> list[str] | None:
        if staged_loader is not None:
            return staged_loader()
        if staged is not None:
            return staged
        return staged_files(root)

    rv = latest_review if latest_review is not None else _latest_review_report(root, uid)
    if _review_is_ready_for_finish(rv):
        cur_staged = _get_staged() if rv and rv.get("scope") else None
        if not _review_scope_stale(root, rv.get("scope") if rv else None, cur_staged):
            return {
                "stage": "finish",
                "command": f"atlas workflow finish --unit {uid}",
                "summary": "最新审查已 PASS，若无新增未审改动可执行 finish 收口",
            }
        return {
            "stage": "verify",
            "command": f"atlas workflow verify --unit {uid}",
            "summary": "审查后暂存区已有新改动，请重跑 verify 独立审查",
        }

    cur_staged = _get_staged()
    paths = [str(p).strip() for p in (task.get("paths") or []) if str(p).strip()]
    if cur_staged:
        if paths:
            cls = _classify_staged(cur_staged, paths)
            has_relevant_staged = bool(cls["inside"])
        else:
            has_relevant_staged = True
    else:
        has_relevant_staged = False

    if rv is not None and str(rv.get("status") or "").strip().upper() in ("WARN", "FAIL"):
        return {
            "stage": "verify",
            "command": f"atlas workflow verify --unit {uid}",
            "summary": f"最近审查状态为 {rv.get('status')}，请处置 findings 并暂存后重跑 verify",
        }
    if has_relevant_staged:
        return {
            "stage": "verify",
            "command": f"atlas workflow verify --unit {uid}",
            "summary": "已检测到暂存区改动，可运行独立审查与测试验证",
        }
    if cur_staged and paths:
        return {
            "stage": "implement",
            "command": f"atlas workflow verify --unit {uid}",
            "summary": "暂存区仅见任务 paths 之外改动；完成本卡实现并 git add 后运行 verify",
        }
    return {
        "stage": "implement",
        "command": f"atlas workflow verify --unit {uid}",
        "summary": "按派工单完成实现并 git add 暂存后运行 verify",
    }


def progress_snapshot(root: Path, unit: str) -> dict:
    """主入口：返回四格进度快照（纯只读；不做 AC 级判定）。"""
    root = Path(root)
    tasks_root = root / ".atlas" / "tasks"
    tasks = load_tasks(tasks_root, include_archived=True)
    completed_ids = {str(t.get("id") or "") for t in tasks if t.get("status") == "completed"}

    target = next((t for t in tasks if t["id"] == unit), None)
    if target is None:
        # 组 ID（plan 拆出的 <unit>-NN）：不猜落点，列成员卡要求精确 ID。
        # 坏卡无需在此处理：load_tasks 对解析失败的卡指名抛 PlanError（被 main 捕获 die(2)），
        # 评审 Minor-8 假设的「静默跳过」路径不存在。
        members = sorted(t["id"] for t in tasks if t["id"].startswith(f"{unit}-"))
        if members:
            return {
                "unit": unit,
                "status": "group",
                "members": members,
                "next_step": {
                    "stage": "group",
                    "command": "",
                    "summary": f"请指定具体子任务卡（可用：{', '.join(members)}）",
                },
            }
        return {
            "unit": unit,
            "status": "missing",
            "next_step": {
                "stage": "plan",
                "command": f"atlas workflow plan --unit {unit}",
                "summary": "未找到任务卡，请先规划拆卡",
            },
        }

    snap: dict = {"unit": unit, "status": target.get("status", "unknown"),
                  "title": target.get("title", ""), "archived": bool(target.get("_archived"))}
    if snap["status"] in ("todo", "completed", "unknown"):
        snap["next_step"] = task_next_action(root, target, completed_ids=completed_ids)
        return snap  # 终态/未派工/未知态：只报状态，不探四格

    task_dir = Path(target.get("_dir") or (tasks_root / unit))
    paths = [str(p) for p in (target.get("paths") or []) if str(p).strip()]
    acs = target.get("acs") or []
    rounds = scan_review_rounds(root, unit)
    cur_staged = staged_files(root)
    has_dispatch = (task_dir / DISPATCH_FILE).is_file()
    latest_rv = _latest_review(rounds)
    snap["stages"] = {
        "dispatch": {"present": has_dispatch,
                     "acs": len(acs), "paths": paths},
        "staged": _classify_staged(cur_staged, paths),
        "review": {"days": len({d for d, _r, _p in rounds}),
                   "rounds": len(rounds), "latest": latest_rv},
        "matrix": _classify_matrix(task_dir),
    }
    report_rv = _latest_review_report(root, unit)
    snap["next_step"] = task_next_action(
        root,
        target,
        completed_ids=completed_ids,
        latest_review=report_rv,
        has_dispatch=has_dispatch,
        staged=cur_staged,
    )
    return snap


def render_progress(snap: dict) -> str:
    """终端四格渲染（--json 走 cmd 层直出 snapshot）。"""
    unit, status = snap["unit"], snap["status"]
    if status == "missing":
        return f"progress @ {unit}: 未找到任务卡（先 `atlas workflow plan`）"
    if status == "group":
        members = "、".join(snap.get("members") or [])
        return (f"progress @ {unit}: 组标识（plan 拆出成员卡），请给精确 ID。\n"
                f"  成员：{members}")
    if status == "todo":
        ns = snap.get("next_step") or {}
        if ns.get("stage") == "blocked":
            return f"progress @ {unit} ({status}): {ns.get('summary')}"
        return f"progress @ {unit} ({status}): 未派工；先 `atlas workflow dispatch`"
    if status == "completed":
        suffix = " [archived]" if snap.get("archived") else ""
        return (f"progress @ {unit} ({status}){suffix}: 已收口；"
                "历史看 `atlas workflow status --all`")
    if status != "in_progress":
        return f"progress @ {unit}: 状态 {status}，不探进度（探针只对 in_progress 展开）"

    st = snap["stages"]
    disp = st["dispatch"]
    lines = [f"atlas workflow progress @ {unit} (in_progress) —— {snap.get('title', '')}",
             f"  派工：{'dispatch.md 已生成' if disp['present'] else 'dispatch.md 缺失'}；"
             f"AC {disp['acs']} 条"
             + (f"；paths: {', '.join(disp['paths'])}" if disp["paths"] else "；无 paths 声明")]
    sg = st["staged"]
    if sg["kind"] in ("unavailable", "empty"):
        lines.append(f"  实现：{sg['note']}")
    else:
        inside = "、".join(sg["inside"]) or "（无）"
        outside = "、".join(sg["outside"]) or "（无）"
        lines.append(f"  实现：暂存 paths 内 {len(sg['inside'])} / paths 外 {len(sg['outside'])}"
                     f" —— {sg['note']}")
        lines.append(f"        内：{inside}")
        lines.append(f"        外：{outside}")
    rv = st["review"]
    latest = rv["latest"]
    if latest:
        latest_text = (f"最近轮 {latest['date']} r{latest['round']}"
                       f" —— status={latest['status']}"
                       + (f" ok={str(latest['ok']).lower()}" if latest["ok"] is not None else ""))
    else:
        latest_text = "尚无审查轮次（先 `atlas workflow verify`）"
    lines.append(f"  审查：跨 {rv['days']} 日共 {rv['rounds']} 轮；{latest_text}")
    mx = st["matrix"]
    if not mx["present"] or mx["note"]:
        lines.append(f"  对账：{mx['note'] or '矩阵存在但无合法表'}")
    else:
        if mx["rows"] == 0:
            lines.append("  对账：矩阵骨架 0 数据行（条目枚举未填，#72 开工前置）")
        else:
            cols = "；".join(f"{name} {c['filled']}/{mx['rows']}"
                             + (f"（UNRESOLVED {c['unresolved']}）" if c["unresolved"] else "")
                             for name, c in mx["columns"].items())
            lines.append(f"  对账：矩阵 {mx['rows']} 行 —— {cols}")
    ns = snap.get("next_step") or {}
    if ns:
        cmd = ns.get("command") or ""
        summary = ns.get("summary") or ""
        if cmd and summary:
            lines.append(f"建议下一步: {cmd}（{summary}）")
        elif cmd or summary:
            lines.append(f"建议下一步: {cmd or summary}")
    return "\n".join(lines)
