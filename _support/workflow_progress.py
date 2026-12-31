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
  只认 verify 与 review.json（Minor-10 盲区注记）；
- 下一步建议与正式检查同判：报告完整性走 `review_report_state`（逐轮 findings 只是
  历史，不构成报告），PASS 之后按封口门 `_scope_matches` 的判据比索引内容，再按报告
  记录的工作树文件查审后编辑（与收口共享只读比较）；只读读面覆盖不到的面在建议里
  标「未证实」，由 finish 终判。

只读 git 白名单：暂存清单、`git show <SPEC>`（读索引 / HEAD blob）及
`git rev-parse --verify HEAD`，闭包实测见 `tests/test_guarded_continuation.py`。

纯标准库。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Callable

from _support import review_scope_core as scope_core
from _support.layout import TASK_CARD_PREFIX, review_artifact_prefixes
from _support.workflow_context import hit_path
from _support.workflow_evidence import render_evidence, task_evidence
from _support.workflow_finish import (
    MODE_UNPROVEN_WHY, _attempt_written_hashes, _scope_mode_unproven, declared_review_extras,
    latest_review_dir, read_delivery, read_review_report, reviewed_worktree_edits,
    review_report_passed, review_report_state,
    scan_review_rounds, staged_files,
)
from _support.workflow_plan import load_tasks
from _support.workflow_verify import (
    MATRIX_COLUMNS, MATRIX_FILE, check_state_blocker, first_table, matrix_row_findings, read_claim_rows,
)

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


def _classify_matrix(task_dir: Path, *, required: bool) -> tuple[dict, list[tuple[str, str]]]:
    """矩阵统计与同一次读取的领取引用。"""
    path = task_dir / MATRIX_FILE
    try:
        ids, refs, findings = read_claim_rows(task_dir)
    except OSError:
        ids, refs, findings = None, [], ["领取表不可读"]
    count = len(set(ids)) if ids is not None and not findings else None
    present = path.is_file()
    note = ""
    if not present:
        note = "无矩阵（本卡缺少 coverage-matrix.md）" if required else "无矩阵（旧非需求驱动卡，不判）"
    try:
        rows = (first_table(path.read_text(encoding="utf-8", errors="replace"), MATRIX_COLUMNS)
                if present else None)
    except OSError:
        rows = None
        note = "矩阵不可读"
    else:
        if ids is not None:
            findings.extend(matrix_row_findings(ids, rows, present=present))
    # 每条提示可能聚合大量 ID；限制摘要体积，完整判据仍由 verify 执行。
    result = {"present": present, "rows": 0, "columns": {}, "note": note,
              "claim_count": count, "finding_count": len(findings),
              "findings": [msg if len(msg) <= 160 else msg[:159] + "…" for msg in findings[:3]]}
    if rows is None:
        if not note:
            result["note"] = "矩阵存在但无合法表（表头须含 " + " / ".join(MATRIX_COLUMNS) + "）"
        return result, refs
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
    result.update(rows=len(data_rows), columns=columns)
    return result, refs


def _latest_review(rounds: list[tuple[str, int, Path]]) -> dict | None:
    """最近轮 = （目录日期, 轮号）排序最大者；结论读 `status`/`ok`（口径同终报）。"""
    if not rounds:
        return None
    date_str, round_no, path = rounds[-1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {"date": date_str, "round": round_no, "status": "UNKNOWN", "ok": None}
    return {"date": date_str, "round": round_no,
            "status": str(data.get("status") or "unknown").strip().upper(),
            "ok": data.get("ok")}


class _GitChannelDenied(Exception):
    """只读 git 包装器拒绝了 `show <SPEC>`（白名单未含该模板）。"""


_WRAPPER_DENIAL_RC = 126  # 只读 git 包装器对白名单外模板的退出码（tests/test_guarded_continuation.py）


def _blob_digest(root: Path, spec: str, *, cwd: Path | None = None,
                 git_oid: bool = False) -> str | None:
    """`git show <SPEC>` 的内容摘要；对象不存在或 git 不可用 ⇒ None。

    spec 取自报告数据：以 `-` 开头的一律不读（不得被当成 git 选项）。"""
    if spec.startswith("-"):
        return None
    try:
        pr = subprocess.run(["git", "show", spec], cwd=str(cwd or root), capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if pr.returncode == _WRAPPER_DENIAL_RC:
        raise _GitChannelDenied
    if pr.returncode != 0:
        return None
    if git_oid:
        header = f"blob {len(pr.stdout)}\0".encode("ascii")
        digest = hashlib.sha1(header, usedforsecurity=False)
        digest.update(pr.stdout)
        return digest.hexdigest()
    return hashlib.sha256(pr.stdout).hexdigest()


def _check_might_apply(root: Path, candidate: dict, staged: list[str] | None,
                       report_trees: list[dict] | None) -> bool:
    """探针只用白名单内读面排除已知不同的候选；索引模式不可见时保持未确认。"""
    files = candidate.get("files")
    specs = [{"root": scope_core.normalize_tree_root(root, tree)} for tree in candidate["trees"]]
    if "heads" in candidate:
        if not isinstance(files, list):
            return True
        for file in files:
            if (not isinstance(file, dict) or not isinstance(file.get("path"), str)
                    or file.get("mode") not in ("sha256", "size_mtime", "absent")):
                continue
            path = scope_core.normalize_rel(root, file["path"])
            tree, path = scope_core.split_tree_path(path, specs)
            value = _worktree_digest_at(scope_core.tree_abs(root, tree), path)
            if value is not None and value != file.get("blob"):
                return False
        return True
    if (not isinstance(files, list)
            or not all(isinstance(f, dict) and all(isinstance(f.get(k), str)
                                                   for k in ("path", "blob", "status", "mode"))
                       for f in files)):
        return True
    known_roots = [t["root"] for t in (report_trees or [{"root": "."}])]
    if staged is not None and known_roots == candidate["trees"] and all(
            f["status"] in ("A", "C", "D", "M", "R", "T") for f in files):
        excluded = review_artifact_prefixes(root)
        current_paths = {p.replace("\\", "/") for p in staged if not p.startswith(excluded)}
        if current_paths != {f["path"] for f in files}:
            return False
    try:
        for spec, base in zip(specs, candidate["bases"]):
            cwd = scope_core.tree_abs(root, spec["root"])
            if not cwd.is_dir():
                return False
            head = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=cwd,
                                  capture_output=True, timeout=15)
            if head.returncode == 0 and head.stdout.decode("ascii").strip() != base:
                return False
        for file in files:
            if file["mode"] not in ("000000", "100644", "100755", "120000") or len(file["blob"]) != 40:
                continue
            tree, path = scope_core.split_tree_path(file["path"], specs)
            current = _blob_digest(root, f":{path}", cwd=scope_core.tree_abs(root, tree), git_oid=True)
            if current is not None and current != file["blob"]:
                return False
    except (OSError, subprocess.SubprocessError, _GitChannelDenied):
        return True
    return True


def _worktree_digest(root: Path, rel: str) -> str | None:
    """工作树文件的内容摘要（口径同 `entry_for`：大文件退化为 size_mtime）；缺失、非法或不可读 ⇒ None。"""
    try:
        return scope_core.entry_for(root, rel, None)["sha256"]
    except (scope_core.ScopeError, OSError):
        return None


def _worktree_digest_at(tree_root: Path, rel: str) -> str | None:
    """指定树根下的工作树内容摘要；缺失返回 None（不借 status 猜删除）。"""
    p = tree_root / rel
    if not p.is_file() or p.is_symlink():
        return None
    try:
        st = p.stat()
        if st.st_size > scope_core.MAX_HASH_BYTES:
            return f"{scope_core.HASH_SIZE_MTIME}:{st.st_size}:{st.st_mtime_ns}"
        return scope_core.sha256_file(p)
    except OSError:
        return None


def _scope_trees(scope: object) -> list[dict] | None:
    if isinstance(scope, dict) and scope.get("schema_version") == 2 and isinstance(scope.get("trees"), list):
        return scope["trees"]
    return None


def _tree_of(path: str, trees: list[dict]) -> tuple[dict | None, str]:
    try:
        tr, rel = scope_core.split_tree_path(path, trees)
    except scope_core.ScopeError:
        return None, path
    for tree in trees:
        if tree.get("root") == tr:
            return tree, rel
    return None, path


def _scope_drift(root: Path, scope: dict | None, staged: list[str] | None,
                 allowed_extra: set[str], *, staleness: dict | None = None,
                 notes: list[str] | None = None,
                 allowed_post_writes: dict[str, str] | None = None) -> tuple[bool, str]:
    """内容封口的只读判断：与封口门 `_scope_matches` 同判据、同结论。

    索引 / 指定提交的 blob 走 `git show <SPEC>`，工作树走文件读，不触发白名单外 git
    子进程。只读包装器未放行 `show` 时读不到 blob，相关文件退回路径级判断（探针不
    空转）；其余读不到内容的情况与封口门同样 fail-closed。返回 `(已漂移, 人读原因)`，
    原因文案与封口门逐字一致。工作树源报告在 autocrlf 仓对未暂存实审文件偏保守
    （按字节比 HEAD blob，不走 git 的换行归一），见门册 C-17 盲区列。

    探针读不到的两面写进 `notes`（给调用方标「未证实」，不扩大 git 权限）：索引条目的
    Git 文件模式（白名单无模式读面；封口门终判）、被包装器拒掉的 `show`。v2 索引 /
    提交来源的 scope 缺模式锚（旧版产出）⇒ 与封口门同判，要求显式重审。
    """
    if not isinstance(scope, dict) or not scope.get("sha256"):
        if allowed_extra:
            return True, "缺陷 finish 要求带 sha256 的 v4 review_scope"
        return False, ""  # 旧报告兼容：无内容锚，无法比对
    if staged is None:
        return True, "无法读取暂存区，不能确认审查内容未被替换（请在 git 仓库内重跑 verify）"
    files = scope.get("files") or []
    if not isinstance(files, list) or not files:
        return True, ("审查后暂存区内容已变化（review_scope 摘要不一致；旧报告无逐文件锚，"
                      "无法自动分类）：实审文件内容已变 ⇒ 须重新审查（fresh review）后重跑 "
                      "verify；实审文件未变 ⇒ 通常是审查产物误入暂存面，unstage 后重跑 finish")
    hash_source = scope.get("hash_source", "worktree")
    head_ref = scope.get("head")
    trees = _scope_trees(scope)
    channel_denied = False

    def _reviewed_digest(rel: str) -> str | None:
        nonlocal channel_denied
        if trees:
            tree, tree_rel = _tree_of(rel, trees)
            if tree is None:
                return None
            tree_root = scope_core.tree_abs(root, str(tree.get("root") or "."))
            if hash_source == "worktree":
                return _worktree_digest_at(tree_root, tree_rel)
            if hash_source == "index":
                try:
                    return _blob_digest(root, f":{tree_rel}", cwd=tree_root)
                except _GitChannelDenied:
                    channel_denied = True
                    return None
            tree_head = str(tree.get("head") or "")
            if not tree_head:
                return None
            try:
                return _blob_digest(root, f"{tree_head}:{tree_rel}", cwd=tree_root)
            except _GitChannelDenied:
                channel_denied = True
                return None
        if hash_source == "worktree":
            return _worktree_digest(root, rel)
        try:
            return _blob_digest(root, f":{rel}" if hash_source == "index" else f"{head_ref}:{rel}")
        except _GitChannelDenied:
            channel_denied = True
            return None

    recorded = {f.get("path"): f.get("sha256", "") for f in files
                if isinstance(f, dict) and f.get("path")}
    staged_set = set(staged)
    if recorded and not staged_set:
        return True, "暂存区为空：请在提交前收口，或恢复暂存后重跑 finish"
    if hash_source == "index":
        previous = {f["path"] for f in (staleness or {}).get("files", []) if isinstance(f, dict) and f.get("path")}
        dropped = sorted((previous & set(recorded)) - staged_set)
        if dropped:
            return True, "受审文件已不在暂存面：" + " ".join(dropped) + "；恢复暂存后重跑 finish"
        for item in files:
            if not trees or item.get("sha256") != scope_core.HASH_ABSENT or item["path"] not in staged_set:
                continue
            tree, rel = _tree_of(item["path"], trees)
            if not tree:
                return True, f"无法确定删除文件所属仓：{item['path']}"
            try:
                current = _blob_digest(root, f"HEAD:{rel}", cwd=scope_core.tree_abs(root, tree["root"]))
            except _GitChannelDenied:
                return True, f"无法确认删除文件原文：{item['path']}"
            if current != item.get("base_sha256"):
                return True, f"暂存删除的原文已变（{item['path']}）：须重新审查后重跑 verify"
    def _matches_post_write_ro(rel: str, digest: str) -> bool:
        if not allowed_post_writes or hash_source not in ("worktree", "index"):
            return False
        expected = allowed_post_writes.get(rel)
        if not isinstance(expected, str) or len(expected) != 64:
            return False
        if trees:
            tree, _tree_rel = _tree_of(rel, trees)
            if tree is None or tree.get("root") != ".":
                return False
        target = root / rel
        if target.is_symlink() or not target.is_file():
            return False
        if digest != expected:
            return False
        if notes is not None:
            notes.append("受控写回文件模式（只读 git 白名单无模式读面，由 finish 终判）")
        return True

    extra = sorted(staged_set - set(recorded))
    missing = sorted(set(recorded) - staged_set)
    changed: list[str] = []
    post_write_matched: list[str] = []
    for p in sorted(set(recorded) & staged_set):
        current = _reviewed_digest(p)
        if current is None:
            if recorded[p] == scope_core.HASH_ABSENT:
                continue  # 记录为删除、现在也读不到 ⇒ 一致
            if channel_denied:
                continue  # 包装器未放行 ⇒ 该文件退回路径级判断
            changed.append(p)  # 暂存了却读不到内容 ⇒ 与封口门同样按已变处理
            continue
        if current != recorded[p]:
            if _matches_post_write_ro(p, current):
                post_write_matched.append(p)
            else:
                changed.append(p)
    prefixes = review_artifact_prefixes(root)
    extra_review = [q for q in extra if q.startswith(prefixes)]
    # 与封口门同口径（RFC-20261229-01 子案 A）：任务卡面是流程产物，不算漂移
    extra_other = [q for q in extra if not q.startswith(prefixes)
                   and q not in allowed_extra and not q.startswith(TASK_CARD_PREFIX)]
    # 未进暂存面的实审文件：tracked 且与 HEAD 无差异的文件 `git add` 不产生条目——其内容仍
    # 等于实审记录才算满足；读不到（未 tracked / 已取消暂存）即「未暂存」。
    still_missing = []
    for p in missing:
        current = _reviewed_digest(p)
        if current is None or channel_denied:
            if not channel_denied and recorded.get(p) != scope_core.HASH_ABSENT:
                still_missing.append(p)
            continue
        if hash_source == "worktree":
            try:
                if trees:
                    tree, tree_rel = _tree_of(p, trees)
                    head = str((tree or {}).get("head") or "")
                    tree_root = scope_core.tree_abs(root, str((tree or {}).get("root") or "."))
                    head_digest = (_blob_digest(root, f"{head}:{tree_rel}", cwd=tree_root)
                                   if head else None)
                else:
                    head_digest = _blob_digest(root, f"HEAD:{p}")
            except _GitChannelDenied:
                channel_denied = True
                continue
            if head_digest is None or head_digest != current:
                still_missing.append(p)  # 未 tracked，或工作树已偏离 HEAD
                continue
        if current != recorded[p]:
            if _matches_post_write_ro(p, current):
                post_write_matched.append(p)
            else:
                changed.append(p)
    parts = []
    if extra_review:
        parts.append("审查产物不得进暂存面：`git restore --staged "
                     + " ".join(extra_review)
                     + "` 后重跑 finish（实审文件未变时重跑 verify 无效）")
    if extra_other:
        parts.append("暂存面多出实审集之外的非审查产物路径：" + " ".join(extra_other)
                     + "（纳入实审需重新审查）")
    if still_missing:
        parts.append("实审文件未暂存：" + " ".join(still_missing) + "；暂存后重跑 verify")
    if changed:
        parts.append("实审文件内容已变（" + " ".join(changed)
                     + "）：须重新审查（fresh review）后重跑 verify")
    if not parts:
        if _scope_mode_unproven(scope):
            return True, MODE_UNPROVEN_WHY  # 与封口门同判：旧版 scope 的活跃报告须显式重审
        if notes is not None:
            if channel_denied:
                notes.append("暂存内容（只读 git 包装器未放行 show，按路径级判断）")
            if trees is not None and (hash_source in scope_core.GIT_SOURCES or any(
                    isinstance(f, dict) and scope_core.GIT_MODE_KEY in f for f in files)):
                notes.append("Git 文件模式（只读 git 白名单无模式读面）")
        if staged_set != set(recorded) or channel_denied or post_write_matched:
            return False, ""  # 差额只有合法产物 / 受控写回 / 吸收的实审文件，或包装器未放行的降级
        # 与封口门的整体摘要快速路径同判：路径集与内容逐项一致时，报告自洽即未漂移
        entries = {}
        for f in files:
            if isinstance(f, dict) and f.get("path"):
                entries[f["path"]] = {"path": f["path"], "sha256": f.get("sha256", ""),
                                      "hash_mode": f.get("hash_mode", scope_core.HASH_SHA256)}
        if trees:
            from _support import review_policy
            full = [f for f in files if isinstance(f, dict) and f.get("path")]
            digest = review_policy.manifest_digest(trees, full)
        else:
            digest = scope_core.scope_digest(list(entries.values()))
        if digest == scope.get("sha256"):
            return False, ""
        parts.append("暂存面与实审集内容均一致但整体摘要不一致（罕见）；请重跑 verify")
    return True, "；".join(parts)


def task_next_action(
    root: Path,
    task: dict,
    *,
    completed_ids: set[str] | None = None,
    has_dispatch: bool | None = None,
    staged: list[str] | None = None,
    staged_loader: Callable[[], list[str] | None] | None = None,
) -> dict[str, str]:
    """单源计算任务卡的下一步确定性动作（纯只读，零多模式分叉）。"""
    uid = str(task.get("id") or "")
    status = str(task.get("status") or "unknown").strip()
    archived = bool(task.get("_archived"))

    if status == "completed":
        task_dir = task.get("_dir")
        delivery = read_delivery(Path(task_dir)) if task_dir else {}
        if delivery.get("requirement") == "blocked":
            return {"stage": "finish",
                    "command": f"atlas workflow finish --unit {uid}",
                    "summary": delivery.get("next_step") or "需求写回未完成，处理后重试 finish"}
        if archived:
            if delivery.get("requirement") in ("pending", "manual"):
                return {"stage": "manual", "command": "",
                        "summary": delivery.get("next_step") or "任务已归档；需求仍需人工核对/收口"}
            return {"stage": "archived", "command": "", "summary": "已归档（只读历史记录）"}
        return {
            "stage": "archive",
            "command": f"atlas workflow archive --unit {uid}",
            "summary": "任务已完成，可归档至 .atlas/tasks/archive/",
        }

    if status in ("todo", "in_progress") and completed_ids is not None:
        deps = [str(d).strip() for d in (task.get("depends_on") or []) if str(d).strip()]
        missing_deps = [d for d in deps if d not in completed_ids]
        if missing_deps:
            return {
                "stage": "blocked",
                "command": "",
                "summary": f"等待前置依赖完成：{', '.join(missing_deps)}",
            }

    if status == "todo":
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

    verify = {"stage": "verify", "command": f"atlas workflow verify --unit {uid}"}
    # 正式报告：完整性与通过判据和 finish / verify 复核共用同一读面；PASS 之后按封口门
    # 判据比索引内容——进度建议与正式检查对同一实态给出同一个结论。
    report, reason, cause = review_report_state(root, uid)
    report_trees = _scope_trees(report.get("review_scope")) if isinstance(report, dict) else None

    def _get_staged() -> list[str] | None:
        # status 的共享加载器仅枚举根仓，成员仓报告须按实际树集读取。
        if report_trees and [t["root"] for t in report_trees] != ["."]:
            return staged_files(root, report_trees)
        if staged_loader is not None:
            return staged_loader()
        if staged is not None:
            return staged
        return staged_files(root, report_trees)

    if report is not None:
        passed, reason = review_report_passed(report)
        if passed:
            current_staged = _get_staged()
            notes: list[str] = []  # 只读探针读不到的面（标「未证实」，由 finish 终判）
            post_writes = _attempt_written_hashes(root, task)
            drift, why = _scope_drift(root, report.get("review_scope"), current_staged,
                                      declared_review_extras(root, task), notes=notes,
                                      staleness=report.get("worktree_staleness"),
                                      allowed_post_writes=post_writes or None)
            if not drift:
                # 审后编辑（与收口共享的只读比较）：封口门已过 ⇒ 这些编辑不在暂存面。
                edited, unconfirmed = reviewed_worktree_edits(
                    root, report.get("worktree_staleness"), trees=report_trees)
                if edited and post_writes:
                    ro_scope = report.get("review_scope") if isinstance(report.get("review_scope"), dict) else {}
                    ro_source = ro_scope.get("hash_source", "worktree")
                    if ro_source in ("worktree", "index"):
                        remaining = []
                        for p in edited:
                            target = root / p
                            expected = post_writes.get(p)
                            tree_ok = True
                            if report_trees:
                                tr, _trel = _tree_of(p, report_trees)
                                tree_ok = tr is not None and tr.get("root") == "."
                            if (tree_ok and isinstance(expected, str) and len(expected) == 64
                                    and not target.is_symlink() and target.is_file()
                                    and _worktree_digest(root, p) == expected):
                                notes.append("受控写回文件模式（只读 git 白名单无模式读面，由 finish 终判）")
                            else:
                                remaining.append(p)
                        edited = remaining
                if edited:
                    return {**verify,
                            "summary": "审查已 PASS 但审后工作树有未暂存编辑（" + " ".join(edited)
                                       + "）：先核对暂存面——需保留的编辑 git add 后重新审查"
                                       "（重跑 verify）；不保留的 git restore 还原后再 finish"}
                if unconfirmed:
                    notes.append("工作树陈旧（" + " ".join(unconfirmed) + "：类型变更条目没有只读读面）")
                blocker = check_state_blocker(
                    root, task_dir,
                    might_apply=lambda candidate: _check_might_apply(
                        root, candidate, current_staged, report_trees))
                if blocker:
                    return {"stage": "verify", "command": "", "summary": blocker[1]}
                summary = "最新审查已 PASS，若无新增未审改动可执行 finish 收口"
                if notes:
                    summary += "（只读探针未证实、由 finish 终判：" + "；".join(notes) + "）"
                return {
                    "stage": "finish",
                    "command": f"atlas workflow finish --unit {uid}",
                    "summary": summary,
                }
            return {**verify, "summary": "审查已 PASS 但封口门不放行：" + why}
        return {**verify,
                "summary": f"最近审查状态为 {report.get('status')}，请处置 findings 并暂存后重跑 verify"}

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

    if has_relevant_staged:
        if cause != "no_review_report":  # 报告半截 / 不可读：正式检查同样不认这份报告
            return {**verify, "summary": f"正式审查报告不可用：{reason}——请重跑 verify"}
        return {**verify, "summary": "已检测到暂存区改动，可运行独立审查；verify 默认不跑项目测试"}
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
                "command": f"atlas workflow plan --unit {unit} --requirement <需求落点>",
                "summary": "未找到任务卡，请先建需求落点并 plan 拆卡",
            },
        }

    snap: dict = {"unit": unit, "status": target.get("status", "unknown"),
                  "title": target.get("title", ""), "archived": bool(target.get("_archived"))}
    delivery = read_delivery(Path(target["_dir"])) if target.get("_dir") else {}
    if delivery:
        snap["delivery"] = delivery
    if snap["status"] in ("todo", "completed", "unknown"):
        snap["next_step"] = task_next_action(root, target, completed_ids=completed_ids)
        return snap  # 终态/未派工/未知态：只报状态，不探四格

    task_dir = Path(target.get("_dir") or (tasks_root / unit))
    paths = [str(p) for p in (target.get("paths") or []) if str(p).strip()]
    acs = target.get("acs") or []
    rounds = scan_review_rounds(root, unit)
    review_dir = latest_review_dir(root, unit)
    review_file = review_dir / "review.json" if review_dir else None
    latest_report = read_review_report(review_file)[0] if review_file and review_file.is_file() else None
    report_trees = _scope_trees(latest_report.get("review_scope")) if isinstance(latest_report, dict) else None
    cur_staged = staged_files(root, report_trees)
    has_dispatch = (task_dir / DISPATCH_FILE).is_file()
    latest_rv = _latest_review(rounds)
    matrix, refs = _classify_matrix(task_dir, required=bool(target.get("requirement_root")))
    if snap["status"] == "in_progress":
        if not latest_report or latest_report.get("unit", unit) != unit:
            review_file = None
        snap["evidence"] = task_evidence(root, target, refs, task_dir, review_file)
    snap["stages"] = {
        "dispatch": {"present": has_dispatch,
                     "acs": len(acs), "paths": paths},
        "staged": _classify_staged(cur_staged, paths),
        "review": {"days": len({d for d, _r, _p in rounds}),
                   "rounds": len(rounds), "latest": latest_rv},
        "matrix": matrix,
    }
    snap["next_step"] = task_next_action(
        root,
        target,
        completed_ids=completed_ids,
        has_dispatch=has_dispatch,
        staged=cur_staged,
    )
    return snap


def render_progress(snap: dict) -> str:
    """终端四格渲染（--json 走 cmd 层直出 snapshot）。"""
    unit, status = snap["unit"], snap["status"]
    if status == "missing":
        return f"progress @ {unit}: 未找到任务卡（先 `atlas workflow requirement` 建落点，再 `atlas workflow plan --requirement <落点>`）"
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
        archive = "已归档" if snap.get("archived") else "未归档"
        lines = [f"progress @ {unit} ({status}): 任务已完成，{archive}"]
        delivery = snap.get("delivery") or {}
        requirement = delivery.get("requirement")
        if delivery:
            labels = {"closed": "已收口", "pending": "等待关联项", "blocked": "受阻",
                      "manual": "需人工核对", "not_applicable": "不适用"}
            writeback = delivery.get("writeback")
            if writeback not in ("not_requested", "skipped", "applied", "partial", "blocked_env", "conflict", "error"):
                writeback = "未证实"
            permission = delivery.get("index_permission")
            if permission not in ("PASS", "FAIL", "SKIP"):
                permission = "未知"
            lines.append(f"  上次交付记录：需求{labels[requirement]}；写回：{writeback}；"
                         f"E2E 索引许可：{permission}；E2E 实际执行：未证实")
        else:
            lines.append("  无可用交付记录，写回未证实。")
        lines.append("  当前需求状态未核实，请先核对需求正文。")
        ns = snap.get("next_step") or {}
        if ns.get("stage") == "archive":
            lines.append(f"  归档命令：{ns['command']}")
        lines.append("  历史看 `atlas workflow status --all`")
        return "\n".join(lines)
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
    count = mx.get("claim_count")
    claims = "未知" if count is None else f"{count} 个不同条目 ID"
    matrix = mx["note"] or f"矩阵 {mx['rows']} 行"
    lines.append(f"  领取表：{claims}；{matrix}（未核实证据真伪及条目归属）")
    issues = mx.get("findings", [])
    if issues:
        total = mx["finding_count"]
        omitted = f"，已省略 {total - len(issues)} 条" if total > len(issues) else ""
        lines.append(f"  对账提示（共 {total} 条{omitted}）：")
        lines.extend(f"    - {issue}" for issue in issues)
    elif count and not mx["note"]:
        lines.append("  本卡表格检查未报缺项，不代表业务验收通过。")
    if snap.get("evidence"):
        lines.extend(render_evidence(snap["evidence"]))
    ns = snap.get("next_step") or {}
    if ns:
        cmd = ns.get("command") or ""
        summary = ns.get("summary") or ""
        if cmd and summary:
            lines.append(f"建议下一步: {cmd}（{summary}）")
        elif cmd or summary:
            lines.append(f"建议下一步: {cmd or summary}")
    return "\n".join(lines)
