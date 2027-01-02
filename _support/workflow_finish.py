#!/usr/bin/env python3
"""Atlas Workflow Finish —— 收口校验与账本流转引擎 (Phase Finish)。

职责：
1. 校验当前任务是否已通过独立审查（检查对应任务目录下或 reviews/ 下的 `review.json` 证明）；
2. 校验确定性测试/门禁是否全绿，无未解决的 Critical/Major findings；
3. 将任务状态原子流转至 `completed`；
4. 检查 DAG 中全部任务：若所有工作单元均已 completed，执行全局收口归档。

纯标准库实现。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

from _support import change_set
from _support import review_scope_core as scope_core
from _support.ac_coverage import iter_md_tables, split_acs, strip_md_cell
from _support.bug_backflow import declared_artifacts, validate_backflow
from _support.e2e_index_core import MAIN_COLUMNS, status_reason_presence_issue, status_vocab_issues
from _support.governance_io import atomic_write_bytes
from _support.guarded_continuation import WriteLock, WriteLockError, fsync_dir
from _support.layout import (
    Layout, LayoutError, TASK_CARD_PREFIX, load_layout, review_artifact_prefixes)
from _support.prd_tables import section_text
from _support.review_policy import validate_report_data, validate_v2_report_fields
from _support.siblings import load_module
from _support.workflow_plan import (
    ARCHIVE_DIR, REQUIREMENT_ITEMS_FILE, REQUIREMENT_TYPES, PlanError, is_archived_task_dir,
    load_tasks,
    atomic_write_json, lineage_status, normalize_requirement_ref,
    requirement_lineage_base, requirement_relation_findings,
    requirement_type, resolve_requirement_root, strip_fences, UNIT_RE,
    read_requirement_fields, _parse_domain_list, requirement_card_gate,
)
from _support.workflow_causes import FALLBACK_CAUSE
from _support.workflow_verify import (
    SOURCE_REF_RE, VERIFY_CHECK_FILE, check_state_blocker, first_table, normalize_check_state, read_check_state,
)
from _support.win_compat import join_command


class FinishError(ValueError):
    """收口校验异常。

    `cause` 为 RFC-20261122-07 失败原因词表成员（缺省 `unclassified` = 保守扣预算，
    fallback 规则）；调用方按 `cause` 分流退出码（同一位点不同 cause 不同码）。"""

    def __init__(self, msg: str, cause: str | None = None):
        super().__init__(msg)
        self.cause = cause


REVIEW_DIR_PREFIX_RE = r"^\d{4}-\d{2}-\d{2}-impl-review-"

# 审查证据命名契约单源（RFC-20261122-02）：目录 `<date>-impl-review-<unit>/findings/<unit>.r<N>.json`。
# 取号（当日）与跨日扫描（进度探针）双方 import 同一构造，命名契约改名时全部消费点自动跟随。
_REVIEW_DIR_NAME_RE = re.compile(REVIEW_DIR_PREFIX_RE + r"(.+)$")
_FINDINGS_FILE_TMPL = "{unit}.r{round}.json"


def review_findings_dir(root: Path, day: str, unit: str) -> Path:
    """某日某任务的审查 findings 目录构造（`_next_review_round` 取号用）。"""
    return load_layout(root).reviews_dir / f"{day}-impl-review-{unit}" / "findings"


def scan_review_rounds(root: Path, unit: str, *,
                       day: str | None = None) -> list[tuple[str, int, Path]]:
    """跨日扫描某任务的审查轮次文件，按（目录日期, 轮号）升序。

    轮号按日重置（每日目录独立取号），跨日轮次不连续——消费方不得直接对轮号求和。
    `day` 限定单日（当日取号用）；缺省扫全部日期（进度探针用）。
    返回 `(date_str, round, findings_file_path)` 三元组列表。
    """
    base = load_layout(root).reviews_dir
    if not base.is_dir():
        return []
    rounds: list[tuple[str, int, Path]] = []
    for d in sorted(base.iterdir()):
        m = _REVIEW_DIR_NAME_RE.fullmatch(d.name)
        if not m or m.group(1) != unit or not d.is_dir():
            continue
        date_str = d.name[:10]
        if day is not None and date_str != day:
            continue
        fdir = d / "findings"
        if not fdir.is_dir():
            continue
        pat = re.compile(rf"{re.escape(unit)}\.r(\d+)\.json")
        for p in fdir.iterdir():
            fm = pat.fullmatch(p.name)
            if fm:
                rounds.append((date_str, int(fm.group(1)), p))
    return sorted(rounds, key=lambda t: (t[0], t[1]))


def staged_files(root: Path, trees: list[dict] | None = None) -> list[str] | None:
    """暂存区文件清单；`None` = git 不可用/非 git 仓库（与「暂存为空」`[]` 区分）。

    RFC-20261122-02：提升为公共入口，workflow_progress 探针复用同一读面（吞错口径单源）。
    `--no-renames`：改名两侧都算改动（与 `change_set.staged_files` 同口径，防旧路径丢失）。
    `trees` 给出多树时逐树枚举并过滤 gitlink / 嵌套树根。
    """
    if trees and len([t for t in trees if isinstance(t, dict)]) > 1:
        return change_set.staged_files(root, trees)
    try:
        pr = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--no-renames",
             "--diff-filter=ACDMRT", "-z"],
            cwd=str(root), capture_output=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if pr.returncode != 0:
        return None
    return [item for item in pr.stdout.decode("utf-8", "surrogateescape").split("\0") if item]


def _tracked_unchanged(root: Path, path: str) -> bool:
    """已 tracked 且索引/工作树与 HEAD 无差异（这类文件 `git add` 不会产生暂存条目）。"""
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", path],
            cwd=str(root), capture_output=True, text=True, timeout=15,
        )
        if tracked.returncode != 0:
            return False
        diff = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", path],
            cwd=str(root), capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return diff.returncode == 0


def _scope_is_v2(scope: object) -> bool:
    return isinstance(scope, dict) and scope.get("schema_version") == 2 and isinstance(scope.get("trees"), list)


def _scope_trees(scope: dict) -> list[dict] | None:
    return scope.get("trees") if _scope_is_v2(scope) else None


MODE_UNPROVEN_WHY = ("review_scope 缺 Git 文件模式锚（旧版审查产出），无法证明暂存候选的文件模式经审查："
                     "须显式重审（fresh review）")


def _scope_mode_unproven(scope: object) -> bool:
    """v2 索引 / 提交来源（或已钉住提交 `head` 的工作树来源）的 scope 未逐文件带 `git_mode`
    ⇒ 文件模式没有审查锚。

    新审查的逐文件身份含 Git 文件模式；旧版产出的 scope 缺该键，按原摘要读得进来，
    但不能当作当前候选的模式证明——活跃报告要求显式重审。v1 与未钉住 `head` 的工作树
    来源不带模式，不在本判据内。"""
    if not _scope_is_v2(scope):
        return False
    trees = scope["trees"]
    first = trees[0] if trees and isinstance(trees[0], dict) else {}
    source = scope.get("hash_source") or first.get("hash_source")
    if source in scope_core.GIT_SOURCES:
        return any(not isinstance(f, dict) or scope_core.GIT_MODE_KEY not in f
                   for f in (scope.get("files") or []))
    if source == "worktree":
        tree_map = {t.get("root"): t for t in trees if isinstance(t, dict)}
        for f in (scope.get("files") or []):
            if not isinstance(f, dict) or scope_core.GIT_MODE_KEY in f:
                continue
            tr = tree_map.get(f.get("tree"))
            if isinstance(tr, dict) and tr.get("head"):
                return True
    return False


def _entry_drift(entry: dict, recorded: dict) -> str:
    """重建条目相对实审记录的差异：`''` 一致 / `'content'` 内容已变 / `'mode'` 文件模式已变。"""
    if entry.get("sha256") != recorded.get("sha256"):
        return "content"
    if (scope_core.GIT_MODE_KEY in recorded
            and entry.get(scope_core.GIT_MODE_KEY) != recorded[scope_core.GIT_MODE_KEY]):
        return "mode"
    return ""


def _scope_rebuild(root: Path, paths: list[str], scope: dict) -> dict:
    """按报告 scope 重建清单（v2 携带 trees 与 review_round；v1 旧路径）。"""
    if _scope_is_v2(scope):
        rounds = {f.get("path"): f.get("review_round") for f in scope.get("files") or []
                  if isinstance(f, dict) and isinstance(f.get("path"), str)
                  and isinstance(f.get("review_round"), int)}
        return scope_core.build_manifest(
            root, paths, trees=scope["trees"], pin_refs=False,
            hash_source=scope.get("hash_source", "worktree"),
            review_rounds=rounds, round_no=None)
    hash_source = scope.get("hash_source", "worktree")
    head_ref = "INDEX" if hash_source == "index" else scope.get("head")
    return scope_core.build_manifest(root, paths, head=head_ref, hash_source=hash_source)


def _head_blob_sha256(root: Path, rel: str, trees: list[dict] | None) -> str | None:
    try:
        if trees:
            tree, rel = scope_core.split_tree_path(rel, trees)
            root = scope_core.tree_abs(root, tree)
        return scope_core.base_blob_sha256(root, "HEAD", rel) or scope_core.HASH_ABSENT
    except (OSError, scope_core.ScopeError, ValueError):
        return None


def _empty_staged_reason(root: Path, recorded: dict[str, str], trees: list[dict] | None) -> str:
    """暂存区为空时，按文件所属仓区分已提交和取消暂存。"""
    committed = sorted(p for p, sha in recorded.items() if _head_blob_sha256(root, p, trees) == sha)
    if len(committed) == len(recorded):
        return ("受审内容已提交到 HEAD（暂存区为空）：`workflow finish` 要求受审实现留在暂存区——"
                "请在提交前收口；或恢复暂存（如 `git reset --soft HEAD~1`）后重跑 finish")
    if committed:
        return ("受审内容部分已提交到 HEAD（" + " ".join(committed)
                + "），其余不在暂存区：`workflow finish` 要求受审实现留在暂存区——"
                "请在提交前收口；或恢复暂存后重跑 finish")
    return ("暂存区为空：受审内容不在暂存区（未暂存或已取消暂存）——请重新暂存受审文件后重跑 "
            "finish；确认内容有变须重新审查（fresh review）")


def _staleness_diagnosis(stale: dict, current: dict) -> tuple[str, str]:
    """陈旧锚摘要不一致时的可区分诊断：内容变了（review_worktree_stale）vs
    受审文件已不在暂存面（已提交或取消暂存，scope_stale）。"""
    old_files = {f.get("path"): f.get("sha256") for f in stale.get("files") or []
                 if isinstance(f, dict) and f.get("path")}
    cur_files = {f.get("path"): f.get("sha256") for f in current.get("files") or []
                 if isinstance(f, dict) and f.get("path")}
    changed = sorted(p for p in old_files if p in cur_files and old_files[p] != cur_files[p])
    dropped = sorted(p for p in old_files if p not in cur_files)
    if dropped and not changed:
        return ("受审文件已不在暂存面（已提交或取消暂存：" + " ".join(dropped)
                + "）：`workflow finish` 要求受审实现留在暂存区——请在提交前收口；"
                "或恢复暂存后重跑 finish", "scope_stale")
    detail = ("：" + " ".join(changed)) if changed else ""
    return ("审查后工作树又发生变化（worktree_staleness 摘要不一致" + detail
            + "）：请重新审查（fresh review）", "review_worktree_stale")


def _matches_post_write(root: Path, rel: str, entry: dict, recorded_item: object,
                        scope: dict, allowed_post_writes: dict[str, str] | None) -> bool:
    """独立核验锚后受控写面（RFC-20261231-02 子案 E / #179）：不依赖 `_entry_drift`。

    逐项检查：64-hex 台账哈希、recorded_item 非空、hash_source ∈ {worktree, index}、
    单树/根树、非 symlink 普通文件、HASH_SHA256、显式 git_mode 未漂移、内容哈希严格匹配
    （index 源 CRLF clean filter 回退须 `_index_content_matches` 且盘字节 sha256 == expected）。
    """
    if not allowed_post_writes or not isinstance(recorded_item, dict):
        return False
    expected = allowed_post_writes.get(rel)
    if not isinstance(expected, str) or len(expected) != 64:
        return False
    hash_source = scope.get("hash_source", "worktree")
    if hash_source not in ("worktree", "index"):
        return False
    trees = _scope_trees(scope)
    if trees:
        try:
            tree_root, _tree_rel = scope_core.split_tree_path(rel, trees)
        except scope_core.ScopeError:
            return False
        if tree_root != ".":
            return False
    target = root / rel
    if target.is_symlink() or not target.is_file():
        return False
    if entry.get("hash_mode") != scope_core.HASH_SHA256:
        return False
    # 显式核对 Git 文件模式（防止内容变化短路跳过 mode_changed）
    if scope_core.GIT_MODE_KEY in recorded_item:
        recorded_mode = recorded_item[scope_core.GIT_MODE_KEY]
        entry_mode = entry.get(scope_core.GIT_MODE_KEY)
        if entry_mode is not None and entry_mode != recorded_mode:
            return False
        if hash_source == "worktree" or entry_mode is None:
            try:
                idx_mode = scope_core._entry_git_mode(root, "index", None, rel)
            except (OSError, scope_core.ScopeError, subprocess.SubprocessError):
                return False
            if idx_mode != recorded_mode:
                return False
    if entry.get("sha256") == expected:
        return True
    if hash_source == "index":
        try:
            from _support.fact_writeback import _index_content_matches, _index_entries
            raw = target.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected:
                return False
            entries = _index_entries(root, [rel]).get(rel, [])
            if not _index_content_matches(root, rel, entries, raw):
                return False
            if (scope_core.GIT_MODE_KEY in recorded_item
                    and entries[0].mode != recorded_item[scope_core.GIT_MODE_KEY]):
                return False
            return True
        except Exception:  # noqa: BLE001 —— 任一读错保守 fail-closed
            return False
    return False


def _scope_matches(root: Path, data: dict, *,
                   allowed_extra: set[str] | None = None,
                   allowed_post_writes: dict[str, str] | None = None) -> tuple[bool, str]:
    """检查报告落盘后暂存区内容未被替换（v4 内容封口）。

    三分类诊断（2026-11-21，自进化 campaign T3 三撞实测）：extra（暂存面多出实审集
    之外的路径——典型 = 审查产物误入暂存）/ missing（实审文件未暂存）/ changed
    （实审文件内容已变）。v2 走 `trees` 逐树重建；v1 分支保持旧路径。逐文件身份含
    Git 文件模式：快速路径靠摘要覆盖，回退路径单列「文件模式已变」；v2 索引 / 提交
    来源的 scope 缺模式锚（旧版产出）⇒ 不能证明当前候选经审查，要求显式重审。
    """
    scope = data.get("review_scope")
    if not isinstance(scope, dict) or not scope.get("sha256"):
        if allowed_extra:
            return False, "缺陷 finish 要求带 sha256 的 v4 review_scope"
        return True, ""  # 旧报告兼容：无内容锚，无法比对
    if allowed_extra and data.get("schema_version") != 4:
        return False, "缺陷 finish 要求 schema_version=4 审查报告"
    trees = _scope_trees(scope)
    staged = staged_files(root, trees)
    if staged is None:
        return False, "无法读取暂存区，不能确认审查内容未被替换（请核对 Git 仓库及索引）"
    files = scope.get("files") or []
    recorded_items = {f.get("path"): f for f in files
                      if isinstance(f, dict) and f.get("path")}
    recorded = {path: item.get("sha256", "") for path, item in recorded_items.items()}
    if recorded and not staged:
        return False, _empty_staged_reason(root, recorded, trees)
    # 重建会固定原审查的 base，不能区分同路径上针对不同 HEAD 内容的两次删除。
    if trees and scope.get("hash_source") == "index":
        for item in files:
            if (item.get("sha256") == scope_core.HASH_ABSENT and item["path"] in staged
                    and _head_blob_sha256(root, item["path"], trees) != item.get("base_sha256")):
                return False, f"暂存删除的原文已变（{item['path']}）：须重新审查"
    try:
        manifest = _scope_rebuild(root, staged, scope)
    except Exception as exc:  # noqa: BLE001 —— 路径/状态异常一律视为不可封口
        return False, f"暂存区内容无法重算摘要：{exc}"
    def _index_mode_drift(p: str, recorded_item: dict, entry: dict) -> bool:
        if (scope.get("hash_source") != "worktree"
                or scope_core.GIT_MODE_KEY not in recorded_item
                or entry.get("sha256") == scope_core.HASH_ABSENT):
            return False
        tree_root, tree_rel = (scope_core.split_tree_path(p, trees) if trees else (".", p))
        try:
            idx_mode = scope_core._entry_git_mode(
                scope_core.tree_abs(root, tree_root), "index", None, tree_rel)
        except (OSError, scope_core.ScopeError, subprocess.SubprocessError):
            return True
        return idx_mode != recorded_item[scope_core.GIT_MODE_KEY]

    if manifest.get("scope_sha256") == scope.get("sha256"):
        if scope.get("hash_source") == "worktree":
            rebuilt_map = {f.get("path"): f for f in (manifest.get("files") or [])
                           if isinstance(f, dict) and f.get("path")}
            mode_changed = [
                p for p in sorted(set(recorded) & set(staged))
                if _index_mode_drift(p, recorded_items[p], rebuilt_map.get(p, {}))
            ]
            if mode_changed:
                return False, ("实审文件模式已变（" + " ".join(mode_changed)
                               + "）：文件模式是候选身份的一部分，须重新审查（fresh review）")
        return True, ""
    if not files:
        return False, ("审查后暂存区内容已变化（review_scope 摘要不一致；旧报告无逐文件锚，"
                       "无法自动分类）：实审文件内容已变 ⇒ 须重新审查（fresh review）；"
                       "实审文件未变 ⇒ 通常是审查产物误入暂存面，unstage 后重跑 finish")
    extra = sorted(set(staged) - set(recorded))
    missing = sorted(set(recorded) - set(staged))
    changed = []
    mode_changed = []
    post_write_matched = []
    for p in sorted(set(recorded) & set(staged)):
        try:
            m = _scope_rebuild(root, [p], scope)
        except Exception:  # noqa: BLE001
            changed.append(p)
            continue
        entry = (m.get("files") or [{}])[0]
        kind = _entry_drift(entry, recorded_items[p])
        if kind == "content":
            if _matches_post_write(root, p, entry, recorded_items.get(p), scope, allowed_post_writes):
                post_write_matched.append(p)
            else:
                changed.append(p)
        elif kind == "mode" or _index_mode_drift(p, recorded_items[p], entry):
            mode_changed.append(p)
    prefixes = review_artifact_prefixes(root)
    extra_review = [q for q in extra if q.startswith(prefixes)]
    extra_bug = [q for q in extra if q in (allowed_extra or set())]
    # 任务卡面是流程产物（RFC-20261229-01 子案 A）：审查者不审它，新鲜度门对 `.atlas/`
    # 早已豁免；放行只改「卡面可与代码同提交」，产品代码的覆盖要求不动（extra_other 仍红）。
    # 多树成员路径形如 `<member>/.atlas/tasks/...` 不命中根相对前缀，保守保持红。
    extra_card = [q for q in extra if q.startswith(TASK_CARD_PREFIX)]
    extra_other = [q for q in extra if not q.startswith(prefixes)
                   and q not in (allowed_extra or set()) and not q.startswith(TASK_CARD_PREFIX)]
    # 未改动的 tracked 文件进不了暂存面（`git add` 不产生条目）：索引/工作树与 HEAD
    # 无差异且内容摘要与实审记录一致 ⇒ 视为满足。v2 的已提交删除同样靠按树重建判定。
    still_missing = []
    for p in missing:
        if not _tracked_unchanged(root, p) and trees is None:
            still_missing.append(p)
            continue
        try:
            m = _scope_rebuild(root, [p], scope)
        except Exception:  # noqa: BLE001
            still_missing.append(p)
            continue
        entry = (m.get("files") or [{}])[0]
        kind = _entry_drift(entry, recorded_items[p])
        if kind == "content":
            if _matches_post_write(root, p, entry, recorded_items.get(p), scope, allowed_post_writes):
                post_write_matched.append(p)
            else:
                changed.append(p)
        elif kind == "mode" or _index_mode_drift(p, recorded_items[p], entry):
            mode_changed.append(p)
    missing = still_missing
    absorbed = bool(set(recorded) - set(staged)) and not missing
    parts = []
    if extra_review:
        parts.append("审查产物不得进暂存面：`git restore --staged "
                     + " ".join(extra_review)
                     + "` 后重跑 finish（实审文件未变时重跑 verify 无效）")
    if extra_other:
        parts.append("暂存面多出实审集之外的非审查产物路径：" + " ".join(extra_other)
                     + "（纳入实审需重新审查）")
    if missing:
        parts.append("实审文件未暂存：" + " ".join(missing) + "；请核对后重新暂存")
    if changed:
        parts.append("实审文件内容已变（" + " ".join(changed)
                     + "）：须重新审查（fresh review）")
    if mode_changed:
        parts.append("实审文件模式已变（" + " ".join(mode_changed)
                     + "）：文件模式是候选身份的一部分，须重新审查（fresh review）")
    if _scope_mode_unproven(scope):
        parts.append(MODE_UNPROVEN_WHY)
    if not parts and (extra_bug or extra_card or post_write_matched):
        # 差额只有合法产物（回推白名单 ∪ 任务卡面 ∪ 逐字节验真的锚后受控写面）⇒ 放行
        return True, ""
    if not parts and absorbed:
        # 差额全部来自「tracked 且与 HEAD 无差异」的实审文件（不可能进暂存面）⇒ 放行
        return True, ""
    if not parts:
        parts.append("暂存面与实审集内容均一致但整体摘要不一致（罕见）；请重新审查")
    return False, "；".join(parts)


def _attempt_written_extras(root: Path, task: dict) -> set[str]:
    """重试路径的写回暂存物（B3 NB1）：无落点/无 attempt ⇒ 空集零影响。"""
    rel = task.get("requirement_root")
    if not isinstance(rel, str) or not rel.strip():
        return set()
    try:
        from _support.fact_writeback import attempt_written_files
        return set(attempt_written_files(root, rel) or ())
    except Exception:  # noqa: BLE001 —— 台账不可得视为无写回暂存物
        return set()


def _attempt_written_hashes(root: Path, task: dict) -> dict[str, str]:
    """锚后受控写回文件的写后 sha256（RFC-20261231-02 子案 E / #179）。"""
    rel = task.get("requirement_root")
    if not isinstance(rel, str) or not rel.strip():
        return {}
    try:
        from _support.fact_writeback import attempt_written_file_hashes
        return dict(attempt_written_file_hashes(root, rel) or {})
    except Exception:  # noqa: BLE001 —— 台账不可得视为无受控写回哈希
        return {}


def review_allowed_extras(root: Path, task: dict, backflow: dict | None = None) -> set[str]:
    """封口门 / receipt 允许的合法产物集合：回推产物 ∪ attempt 写回物。

    verify 与 finish 共用同一集合，避免两侧白名单分叉（M327）。
    """
    check = backflow if backflow is not None else validate_backflow(root, task)
    return set(check.get("artifacts") or ()) | _attempt_written_extras(root, task)


def latest_review_dir(root: Path, unit: str) -> Path | None:
    """最新审查目录 `<date>-impl-review-<unit>`（按目录名排序取末位）；无 ⇒ None。"""
    return _latest_review_dir(load_layout(Path(root).resolve()).reviews_dir, unit)


def _latest_review_dir(reviews_dir: Path, unit: str) -> Path | None:
    if not reviews_dir.is_dir():
        return None
    candidates = sorted(
        p for p in reviews_dir.iterdir()
        if p.is_dir() and re.fullmatch(
            REVIEW_DIR_PREFIX_RE + re.escape(unit) + "$", p.name)
    )
    return candidates[-1] if candidates else None


def read_review_report(review_file: Path) -> tuple[dict | None, str, str]:
    """读正式报告并判完整性（只读、零 git）：返回 `(报告体, 原因, cause)`。

    报告体非 None ⇔ 可解析且带合法 `status` 和 v4 必填范围；是否通过与内容封口由调用方按
    `review_report_passed` / `_scope_matches` 判。报告体为 None 时 cause ∈
    {`environment`（不可读）, `review_artifact_incomplete`（半截 / 缺合法 status）}。"""
    try:
        data = json.loads(review_file.read_text(encoding="utf-8"))
    except OSError as exc:
        return None, f"读取 {review_file} 失败：{exc}", "environment"
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, (f"评审产物不完整（需重跑审查）：{review_file} 解析失败：{exc}"), \
            "review_artifact_incomplete"
    if not isinstance(data, dict):
        return None, (f"评审产物不完整（需重跑审查）：{review_file} 顶层不是 JSON 对象"), \
            "review_artifact_incomplete"

    # 先保留旧报告的状态诊断；正式 v4 报告与转换时共用完整的静态校验。
    status_raw = data.get("status")
    status = str(status_raw or "").strip().upper()
    if status not in {"PASS", "WARN", "FAIL"}:
        return None, (f"评审产物不完整（需重跑审查）：{review_file} 缺合法 status"
                      f"（当前: {status_raw!r}）"), "review_artifact_incomplete"
    version = data.get("schema_version", 1)
    if type(version) is not int or version < 1:
        return None, (f"评审产物不完整（需重跑审查）：{review_file} "
                      "schema_version 必须为正整数"), "review_artifact_incomplete"
    errors = []
    if version >= 4:
        result = validate_report_data(review_file.parent, data)
        errors = [c["detail"] for c in result.checks if c["level"] == "FAIL"]
    elif version >= 2:
        errors = validate_v2_report_fields(data)
    if errors:
        return None, (f"评审产物不完整（需重跑审查）：{review_file} "
                      + "；".join(errors)), "review_artifact_incomplete"
    return data, "", ""


def review_report_state(root: Path, unit: str) -> tuple[dict | None, str, str]:
    """正式报告完整性判定的单源读面（finish / verify 复核 / 进度探针共用）：
    返回 `(报告体或 None, 原因, cause)`。

    逐轮 `findings/*.rN.json` 只是轮次历史，不构成报告：最新目录缺 review.json ⇒
    `no_review_report`。报告体非 None 时 PASS 与否由 `review_report_passed` 判。"""
    try:
        layout = load_layout(Path(root).resolve())
    except LayoutError as exc:
        return None, f"审查报告布局不可读：{exc}", "environment"
    latest = _latest_review_dir(layout.reviews_dir, unit)
    if latest is None:
        if not layout.reviews_dir.is_dir():
            return None, (f"未找到 {layout.print_value('reviews')} 目录（尚未执行独立审查；"
                          f"须先运行 atlas workflow verify --unit {unit}）"), "no_review_report"
        return None, f"未找到任务 {unit} 的审查报告（须先执行 atlas workflow verify --unit {unit}，其内含独立审查）", "no_review_report"
    review_file = latest / "review.json"
    if not review_file.is_file():
        return None, f"报告目录 {latest.name} 缺少 review.json", "no_review_report"
    return read_review_report(review_file)


def review_report_passed(data: dict) -> tuple[bool, str]:
    """通过判据单源：`status == PASS` 且 `ok is not False`（WARN / FAIL / ok=false 均阻断）。"""
    status_raw = data.get("status")
    status = str(status_raw or "").strip().upper()
    if status != "PASS":
        return False, f"审查报告状态未通过（status: {status_raw}；收口需 PASS，WARN/FAIL 均阻断）"
    if data.get("ok") is False:
        return False, "审查报告 ok=false（存在未解决的阻断问题）"
    return True, ""


def declared_review_extras(root: Path, task: dict) -> set[str]:
    """`review_allowed_extras` 的只读白名单面（零 git 子进程）：回推登记声明的产物 ∪ attempt 写回物。

    封口门放行的集合与它同源；进度探针受只读 git 白名单约束，不能跑 `validate_backflow`
    的 git 校验，回推登记是否合规由 finish 的回推门判。"""
    return declared_artifacts(Path(root), task) | _attempt_written_extras(root, task)


def reviewed_worktree_edits(root: Path, stale: object, *,
                            trees: list[dict] | None = None) -> tuple[list[str], list[str]]:
    """审查后工作树编辑的只读比较（进度探针与收口共用同一读面；零 git 子进程）。

    按报告 `worktree_staleness.files[]` 记录的路径与内容摘要重读工作树文件，返回
    `(edited, unconfirmed)`：`edited` = 当前摘要与记录不同（审查后被编辑）；`unconfirmed` =
    读不到、路径越界，或记录的是类型哨兵而无 Git 状态读面不能复算（未证实，不当作已变）。
    不枚举记录之外的路径：新增未跟踪文件归收口的完整陈旧锚判。
    """
    root = root.resolve()
    if not isinstance(stale, dict) or not isinstance(stale.get("files"), list):
        return [], []
    specs = [t for t in (trees or []) if isinstance(t, dict) and isinstance(t.get("root"), str)]
    if not specs and isinstance(stale.get("trees"), list):
        specs = [t for t in stale["trees"] if isinstance(t, dict) and isinstance(t.get("root"), str)]
    if not specs:
        specs = [{"root": "."}]
    edited: list[str] = []
    unconfirmed: list[str] = []
    for item in stale["files"]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not item["path"]:
            continue
        path = item["path"]
        try:
            tree_root, rel = scope_core.split_tree_path(path, specs)
            tree_abs = scope_core.tree_abs(root, tree_root)
            current, _skipped = change_set.digest(tree_abs, [scope_core.normalize_rel(tree_abs, rel)])
        except (scope_core.ScopeError, OSError):
            unconfirmed.append(path)
            continue
        if not current or current[0].get("sha256") == item.get("sha256"):
            continue
        if item.get("hash_mode") == change_set.SENTINEL_TYPE:
            unconfirmed.append(path)  # 类型哨兵含 Git 状态位，只读比较无状态读面
            continue
        edited.append(path)
    return edited, unconfirmed


def _staleness_post_write_only(root: Path, stale: dict, current: dict, scope: dict,
                                 recorded_items: dict[str, dict],
                                 allowed_post_writes: dict[str, str] | None) -> bool:
    """`worktree_staleness` 全部差异是否都由受控锚后写回（逐字节 + git_mode）解释。"""
    if not allowed_post_writes or not isinstance(scope, dict):
        return False
    if stale.get("trees") != current.get("trees"):
        return False
    if stale.get("excluded_prefixes") != current.get("excluded_prefixes"):
        return False
    if not (set(current.get("skipped_unsupported") or []) <= set(stale.get("skipped_unsupported") or [])):
        return False
    old_map = {f["path"]: f for f in (stale.get("files") or [])
               if isinstance(f, dict) and isinstance(f.get("path"), str)}
    cur_map = {f["path"]: f for f in (current.get("files") or [])
               if isinstance(f, dict) and isinstance(f.get("path"), str)}
    diff_paths = (set(old_map) ^ set(cur_map)) | {
        p for p in (set(old_map) & set(cur_map))
        if (old_map[p].get("sha256") != cur_map[p].get("sha256")
            or old_map[p].get("hash_mode") != cur_map[p].get("hash_mode"))
    }
    if not diff_paths:
        return False
    for p in diff_paths:
        cur_item = cur_map.get(p)
        if cur_item is None:
            return False
        if not _matches_post_write(root, p, cur_item, recorded_items.get(p), scope, allowed_post_writes):
            return False
    return True


def check_task_review_passed(root: Path, unit: str, *,
                             bug_artifacts: set[str] | None = None,
                             allowed_post_writes: dict[str, str] | None = None) -> tuple[bool, str, str]:
    """检查指定任务是否已产出合规的 review.json 且未被拦截；返回 `(passed, reason, cause)`。

    `cause` 为 RFC-20261122-07 失败原因词表成员：报告缺失/未执行 ⇒ `no_review_report`
    （不扣，流程顺序）；报告半截/不可解析/缺合法 status ⇒ `review_artifact_incomplete`
    （不扣，需重跑审查）；文件级不可读 ⇒ `environment`（不扣）；status ≠ PASS 或
    ok=false ⇒ `review_not_passed`（扣）；内容封口红 ⇒ `scope_stale`（扣）。"""
    root = root.resolve()
    data, reason, cause = review_report_state(root, unit)
    if data is None:
        return False, reason, cause
    passed, reason = review_report_passed(data)
    if not passed:
        return False, reason, "review_not_passed"

    matched, why = _scope_matches(
        root, data, allowed_extra=bug_artifacts, allowed_post_writes=allowed_post_writes)
    if not matched:
        return False, why, "scope_stale"

    # 陈旧锚（B）：审查后工作树是否又变过。verify 收尾也调用本函数，但此时 review
    # 刚落盘、作用域未变 ⇒ 天然一致；实际只有 finish 消费旧审查，故 verify 不会因
    # 陈旧锚转红（提案 M-3）。旧报告无该字段 ⇒ 兼容跳过。先走与进度探针共享的只读比较
    # 点名审后编辑（封口门已过 ⇒ 这些编辑不在暂存面），再按完整陈旧锚终判。
    stale = data.get("worktree_staleness")
    if isinstance(stale, dict) and stale.get("sha256"):
        scope = data.get("review_scope") if isinstance(data.get("review_scope"), dict) else {}
        recorded_items = {
            f.get("path"): f for f in (scope.get("files") or [])
            if isinstance(f, dict) and isinstance(f.get("path"), str)
        }
        trees = _scope_trees(scope) if scope else None
        edited, _unconfirmed = reviewed_worktree_edits(root, stale, trees=trees)
        if edited and allowed_post_writes:
            remaining: list[str] = []
            for p in edited:
                cur, _skip = change_set.digest(root, [p])
                cur_item = cur[0] if cur else {}
                if not _matches_post_write(
                        root, p, cur_item, recorded_items.get(p), scope, allowed_post_writes):
                    remaining.append(p)
            edited = remaining
        if edited:
            return False, ("审查后工作树又发生变化（审后未暂存编辑：" + " ".join(edited)
                           + "）：先核对暂存面——需保留的编辑 git add 后重新审查（fresh review）"
                           "；不保留的 git restore 还原后再 finish"), \
                "review_worktree_stale"
        current = change_set.worktree_staleness(root, unit, trees=trees)
        if current.get("sha256") != stale.get("sha256") and not _staleness_post_write_only(
                root, stale, current, scope, recorded_items, allowed_post_writes):
            reason, cause = _staleness_diagnosis(stale, current)
            return False, reason, cause

    return True, str(latest_review_dir(root, unit)), ""


# ───────────────── 存量缺陷登记 deferred（RFC-20261122-07 §3.1.3）─────────────────

DEFERRED_FILE = "deferred.md"
DEFERRED_HEADER = (
    "# 存量缺陷登记（deferred；RFC-20261122-07 §3.1.3）\n\n"
    "来源 = 最新轮独立审查报告的 `pre_existing` 未关闭 findings；"
    "状态闭集复用 D154（开放｜已修·待复验｜已出库）。只登记不分诊（消费归巡检/人工节奏）。\n"
)
# D154 状态闭集（与 duty-review/bugs.md 制式段同源）：本登记面只产出「开放」，
# 推进到「已修·待复验 / 已出库」由人工编辑。
DEFERRED_STATUS_CLOSED = ("fixed", "false_positive", "intentional", "ignored")
_DEFERRED_OPEN_RE = re.compile(r"^-\s+DW-\d+\s*〔[^〕]*｜开放")
_DEFERRED_ID_RE = re.compile(r"DW-(\d+)")


def _deferred_key(check: dict) -> str:
    """幂等去重键：fingerprint 优先（审查契约中为可选字段，v2 推荐），缺省回退
    `target + check 名 + detail` 的 sha256 前 16 位（复核轮 Nit 修正）。"""
    fp = str(check.get("fingerprint") or "").strip()
    if fp:
        return f"fp={fp}"
    raw = "|".join(str(check.get(k) or "") for k in ("target", "check", "detail"))
    return f"k={hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}"


def deferred_open_count(t_dir: Path) -> int:
    """deferred.md 中状态「开放」的条目数（`workflow status` 聚合口径；文件缺失 ⇒ 0）。"""
    p = Path(t_dir) / DEFERRED_FILE
    if not p.is_file():
        return 0
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    return sum(1 for ln in text.splitlines() if _DEFERRED_OPEN_RE.match(ln.strip()))


def plan_deferred_findings(root: Path, task: dict, t_dir: Path) -> dict:
    """只读计算最新轮审查报告中待登记的存量缺陷，不写磁盘。"""
    root = Path(root).resolve()
    unit = str(task.get("id") or "")
    deferred_path = Path(t_dir) / DEFERRED_FILE
    empty = {
        "registered": 0,
        "blocking": 0,
        "deferred_path": str(deferred_path),
        "content": None,
        "shown": "",
    }
    latest = latest_review_dir(root, unit) if unit else None
    if latest is None:
        return empty
    try:
        data = json.loads((latest / "review.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    checks = data.get("checks") or []
    if not isinstance(checks, list):
        return empty
    round_no = str(data.get("round") or "").strip()
    if deferred_path.is_file():
        try:
            existing = deferred_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return empty
    else:
        existing = DEFERRED_HEADER
    next_no = 1 + max((int(m.group(1)) for m in _DEFERRED_ID_RE.finditer(existing)),
                      default=0)
    registered = 0
    blocking = 0
    lines: list[str] = []
    for c in checks:
        if not isinstance(c, dict) or c.get("pre_existing") is not True:
            continue
        disposition = str(c.get("disposition") or "open").strip().lower()
        if disposition in DEFERRED_STATUS_CLOSED:
            continue
        key = _deferred_key(c)
        if key in existing:
            continue
        level = str(c.get("level") or "unknown").strip() or "unknown"
        detail = " ".join(str(c.get("detail") or "").split()) or "（无描述）"
        target = str(c.get("target") or "").strip()
        round_tag = f" r{round_no}" if round_no else ""
        loc = f"（{target}）" if target else ""
        lines.append(
            f"- DW-{next_no} 〔{date.today().isoformat()}｜开放｜族:{level}｜证:{key}{round_tag}〕"
            f"{detail}{loc}")
        if level in ("Critical", "Major"):
            blocking += 1
        next_no += 1
        registered += 1
    if not registered:
        return empty
    try:
        shown = deferred_path.resolve().relative_to(root).as_posix()
    except ValueError:
        shown = str(deferred_path)
    return {
        "registered": registered,
        "blocking": blocking,
        "deferred_path": str(deferred_path),
        "content": existing.rstrip("\n") + "\n" + "\n".join(lines) + "\n",
        "shown": shown,
    }


def extract_deferred_findings(root: Path, task: dict, t_dir: Path) -> dict:
    """把最新轮审查报告的存量缺陷（`pre_existing` ∧ 未关闭）登记进任务卡 deferred.md。

    **在 finish 门判定之前调用**（RFC-20261122-07 复核轮 Major 修正）：open pre_existing
    Critical/Major 会以 WARN 下限阻断收口（收口需 PASS），若绑定成功路径则头条病案
    永远到不了台账——无论收口成败先落账，fingerprint 幂等兜底复跑重复。
    只登记不分诊（bmad-loop sweep 的 LLM 分诊轮明确不吸收，`RFC-20261119-03` R1 同源）。
    返回 `{registered, blocking}`（registered = 本次**新**登记条数）。"""
    root = Path(root).resolve()
    unit = str(task.get("id") or "")
    latest = latest_review_dir(root, unit) if unit else None
    if latest is None:
        return {"registered": 0, "blocking": 0}
    try:
        data = json.loads((latest / "review.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"registered": 0, "blocking": 0}  # 报告损坏：登记面沉默（损坏由审查门点名）
    checks = data.get("checks") or []
    if not isinstance(checks, list):
        return {"registered": 0, "blocking": 0}
    round_no = str(data.get("round") or "").strip()
    deferred_path = Path(t_dir) / DEFERRED_FILE
    if deferred_path.is_file():
        try:
            existing = deferred_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return {"registered": 0, "blocking": 0}
    else:
        existing = DEFERRED_HEADER
    next_no = 1 + max((int(m.group(1)) for m in _DEFERRED_ID_RE.finditer(existing)),
                      default=0)
    registered = 0
    blocking = 0
    lines: list[str] = []
    for c in checks:
        if not isinstance(c, dict) or c.get("pre_existing") is not True:
            continue
        disposition = str(c.get("disposition") or "open").strip().lower()
        if disposition in DEFERRED_STATUS_CLOSED:
            continue
        key = _deferred_key(c)
        if key in existing:
            continue
        level = str(c.get("level") or "unknown").strip() or "unknown"
        detail = " ".join(str(c.get("detail") or "").split()) or "（无描述）"
        target = str(c.get("target") or "").strip()
        round_tag = f" r{round_no}" if round_no else ""
        loc = f"（{target}）" if target else ""
        lines.append(
            f"- DW-{next_no} 〔{date.today().isoformat()}｜开放｜族:{level}｜证:{key}{round_tag}〕"
            f"{detail}{loc}")
        if level in ("Critical", "Major"):
            blocking += 1
        next_no += 1
        registered += 1
    if not registered:
        return {"registered": 0, "blocking": 0}
    try:
        deferred_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".deferred-", suffix=".tmp", dir=str(deferred_path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(existing.rstrip("\n") + "\n" + "\n".join(lines) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, deferred_path)
            fsync_dir(deferred_path.parent)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
    except OSError as exc:
        print(f"WARN（deferred 登记失败）: {exc}", file=sys.stderr)
        return {"registered": 0, "blocking": 0}
    try:
        shown = deferred_path.resolve().relative_to(root).as_posix()
    except ValueError:
        shown = str(deferred_path)
    print(f"  存量缺陷登记：{registered} 条（其中阻断中 {blocking} 条）→ {shown}")
    return {"registered": registered, "blocking": blocking}


def _acceptance_evidence(lay: Layout, acs: set[str]) -> dict:
    """按域事实 §五的 AC 定义定位相关的用户验收走查留痕。"""
    reviews = lay.e2e_reviews_dir
    if not reviews.is_dir():
        return {"status": "SKIP", "reason": "无 E2E 验收走查留痕目录（人工责任）"}
    facts = lay.facts
    seen_domains: set[str] = set()
    for readme in sorted(reviews.glob("*-acceptance-*/README.md"), reverse=True):
        match = re.fullmatch(r"\d{4}-\d{2}-\d{2}-acceptance-(.+)", readme.parent.name)
        if not match or not readme.is_file():
            continue
        domain = match[1]
        if domain in seen_domains:
            continue
        seen_domains.add(domain)
        try:
            text = facts.domain(domain).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        section = section_text(strip_fences(text), "五")
        for header, rows in iter_md_tables(section):
            if strip_md_cell(header[0]) != "AC ID":
                continue
            if any(strip_md_cell(row[0]) in acs for row in rows):
                return {"status": "PASS", "path": str(readme.parent.relative_to(lay.root)),
                        "reason": f"找到相关域 {domain} 的验收走查留痕"}
            break
    return {"status": "SKIP", "reason": "未见与本任务 AC 所属域相符的验收走查留痕（人工责任）"}


def check_e2e_precondition(root: Path, task: dict) -> dict:
    """收口前把 E2E 结论纳入校验输入（issue #69）。

    - 与本任务 AC 关联的用例存在 `red` 或状态字段不合规 ⇒ `FAIL`（阻断收口）；
    - 索引缺失 / 任务卡无 AC / 本任务 AC 未出现在索引 / 含 `skipped` ⇒ `SKIP`（显式记录原因，
      不静默当作通过）；
    - 其余合法状态 ⇒ `PASS`。
    已关联和未关联 AC、相关域验收走查留痕随结论记录。
    """
    try:
        lay = load_layout(root)
    except LayoutError as exc:
        return {"status": "SKIP", "reason": f"布局不可解析：{exc}"}
    index = lay.e2e_index
    if not index.is_file():
        return {"status": "SKIP", "reason": f"未找到 E2E 索引（{index.relative_to(root)}）：按人工责任处理"}
    try:
        tabs = list(iter_md_tables(index.read_text(encoding="utf-8")))
    except OSError as exc:
        return {"status": "SKIP", "reason": f"E2E 索引不可读：{exc}"}
    if not tabs:
        return {"status": "SKIP", "reason": "E2E 索引无可解析表格"}
    matched = next(((h, r) for h, r in tabs if h == MAIN_COLUMNS), None)
    if matched is None:
        return {"status": "SKIP",
                "reason": f"E2E 主表列头不可识别（期望 {MAIN_COLUMNS}）"}
    header, rows = matched
    grid = [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rows]
    acs = [str(a) for a in (task.get("acs") or []) if str(a).strip()]
    if not acs:
        return {"status": "SKIP", "reason": "任务卡未声明 AC，无法定位 E2E 适用面", "acs": []}
    task_acs = set(acs)
    scoped = []
    linked = set()
    for g in grid:
        overlap = task_acs.intersection(split_acs(g["关联AC"]))
        if overlap:
            scoped.append(g)
            linked.update(overlap)
    linked_acs = [a for a in acs if a in linked]
    unlinked_acs = [a for a in acs if a not in linked]
    coverage = f"已关联 AC：{linked_acs}；未关联 AC：{unlinked_acs}"
    out = {"acs": acs, "linked_acs": linked_acs, "unlinked_acs": unlinked_acs,
           "acceptance": _acceptance_evidence(lay, task_acs)}
    if not scoped:
        out.update(status="SKIP", reason=f"本任务 AC 未出现在 E2E 索引；{coverage}")
        return out
    counts = dict(Counter(g["状态"] for g in scoped))
    cases = [g["用例ID"] or "?" for g in scoped]
    red = [cid for cid, g in zip(cases, scoped) if g["状态"] == "red"]
    skipped = [cid for cid, g in zip(cases, scoped) if g["状态"] == "skipped"]
    invalid = []
    for cid, g in zip(cases, scoped):
        issue = status_reason_presence_issue(g["状态"], g["状态原因"])
        vocab = status_vocab_issues(g["状态"], g["状态原因"])
        invalid.extend(f"{cid}:{detail}" for detail in ([issue] if issue else []) + vocab)
    out.update(cases=cases, counts=counts)
    if invalid:
        out.update(status="FAIL", reason=f"E2E 关联用例状态或原因无效：{invalid}")
    elif red:
        out.update(status="FAIL", reason=f"E2E 关联用例存在 red：{red}")
    elif skipped:
        out.update(status="SKIP", reason=f"E2E 关联用例含 skipped（不得当通过）：{skipped}")
    else:
        out.update(status="PASS", reason=f"E2E 关联用例无 red（{counts}）")
    out["reason"] += f"；{coverage}"
    return out


def _git_out(root: Path, *args: str) -> tuple[bool, str]:
    """本地 git 只读探测；(False, "") = 调用失败/非零退出（与 staged_files 同吞错口径）。"""
    try:
        pr = subprocess.run(["git", *args], cwd=str(root),
                            capture_output=True, encoding="utf-8", errors="surrogateescape", timeout=15)
    except (OSError, subprocess.SubprocessError):
        return False, ""
    if pr.returncode != 0:
        return False, ""
    return True, pr.stdout.strip()


def _load_refresh_helpers() -> tuple | None:
    """惰性加载 `refresh_structure` 的新鲜度判据单源（RFC-20261122-05）。

    源仓布局（scripts/ 与 _support/ 同根）与采纳仓布局（.atlas/scripts/ 与
    .atlas/_support/ 同根）都按「父目录的 scripts/」解析；两处都没有 = 装配残缺
    ⇒ 返回 None。硬前置不走 atlas_check 的 WARN 降级模式——降级成放行恰好复制
    本门要治的「静默通过」病（评审 M2），由调用方 FAIL 响亮指名重装配。
    """
    here = Path(__file__).resolve().parent
    for cand in (here.parent / "scripts", here.parent):
        if (cand / "refresh_structure.py").is_file():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            break
    try:
        from refresh_structure import (  # noqa: E402
            clean_exempt_prefixes, declared_dirty_hit, load_local_dirty_paths,
            sha_matches_prefix)
    except Exception:  # noqa: BLE001 —— ImportError 与旧装配同名模块损坏同吃
        return None
    return clean_exempt_prefixes, sha_matches_prefix, load_local_dirty_paths, declared_dirty_hit


def _load_index_digest_helper():
    """基础 helper 已加载；旧版 refresh_structure 无摘要函数时兼容提交号。"""
    try:
        from refresh_structure import product_index_digest  # noqa: E402
    except ImportError:
        return None
    return product_index_digest


def _worktree_dirty_paths(root: Path, prefixes: tuple[str, ...],
                          trees: list[dict] | None = None) -> list[str] | None:
    """非豁免的**未暂存（工作树≠索引）∪ 未跟踪**路径（门脏面，RFC-20261122-05）。"""
    member = tuple(str(t.get("root")) + "/" for t in trees or []
                   if isinstance(t, dict) and str(t.get("root") or ".") != ".")
    try:
        paths = change_set.unstaged_content_paths(root, trees)
    except Exception:  # noqa: BLE001
        return None
    return sorted(p for p in paths
                  if not p.startswith(prefixes) and not p.startswith(member))


def check_structure_freshness(root: Path, trees: list[dict] | None = None) -> dict:
    """结构事实新鲜度：根仓暂存摘要匹配（旧稿比 HEAD），且无非豁免脏路径。

    三态复刻 `check_e2e_precondition`。SKIP 仅两种：无 `_meta.json`（未开户，
    与 atlas_check `validate_structure` 前置同口径）/ 无 `.git`（非 git 仓）；
    其余一律 FAIL 或 PASS（响亮原则）。脏面三分诊（RFC-20261126-01）：半暂存
    （暂存∩脏）与未申报库外脏面 ⇒ FAIL（charged 同 `freshness_fail`）；
    `structure.local_dirty_paths` 申报面 ⇒ 豁免并在 PASS reason 逐条留痕（人审点，
    归档 task.json 入库可审）。判据盲区（gates.md §2.1 同步声明）：
    暂存面内容一致性（review 封口门辖区）、键级漂移登记语义（未终审漂移经
    F26 baseline 冻结在有已提交改动时间接阻断，终审通道 `--advance-baseline`，
    RFC-20261126-01 起扩越脏树）、适配器产物与源码实时一致、内容级漂移、
    `baseline.branch` 方向。
    """
    root = root.resolve()
    meta_path = root / ".atlas" / "spec" / "structure" / "_meta.json"
    if not meta_path.is_file():
        return {"status": "SKIP", "reason": "结构环未开户（无 .atlas/spec/structure/_meta.json）"}
    if not (root / ".git").exists():
        return {"status": "SKIP", "reason": "非 git 仓，结构事实新鲜度机器不可证"}
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"status": "FAIL", "reason": f"无法解析 {meta_path.relative_to(root)}：{exc}"}
    baseline = meta.get("baseline") if isinstance(meta, dict) else None
    if not isinstance(baseline, dict):
        baseline = {}   # 坏形状（非 dict）⇒ 不抛异常，落「未登记（占位）」FAIL
    old = str(baseline.get("commit") or "").strip()
    if not old or old.startswith("[必填") or old == "—":
        return {"status": "FAIL", "reason": "结构事实 baseline 未登记（占位）——重跑 refresh_structure.py 重锚"}
    helpers = _load_refresh_helpers()
    if helpers is None:
        return {"status": "FAIL",
                "reason": "装配缺 scripts/refresh_structure.py（新鲜度判据单源）——重跑 install.sh --update 后重试"}
    clean_exempt_prefixes, sha_matches_prefix, load_local_dirty_paths, declared_dirty_hit = helpers
    ok, head = _git_out(root, "rev-parse", "HEAD")
    if not ok:
        return {"status": "FAIL", "reason": "git 探测失败（rev-parse HEAD 不可得）——结构事实新鲜度不可证"}
    try:
        prefixes = clean_exempt_prefixes(root)
    except LayoutError as exc:
        return {"status": "FAIL", "reason": f"布局配置不可读，豁免面无法判定：{exc}"}
    cur = head.splitlines()[0] if head else ""
    dirty = _worktree_dirty_paths(root, prefixes, trees)
    if dirty is None:
        return {"status": "FAIL", "reason": "git 探测失败（工作树状态不可读）——结构事实新鲜度不可证"}
    # 脏面三分诊（RFC-20261126-01）：半暂存（暂存∩脏，审查锚失效风险）与未申报库外
    # 脏面 ⇒ FAIL（charged 不变）；已申报常驻本地面（structure.local_dirty_paths，
    # 判据单源 refresh_structure）⇒ 豁免，PASS reason 逐条留痕（评审 C1 人审点：
    # 归档 task.json 在 .atlas/tasks/ 白名单内入库可审）。声明成员树根豁免。
    member_prefixes = tuple(str(t.get("root")) + "/" for t in (trees or [])
                            if isinstance(t, dict) and str(t.get("root") or ".") != ".")
    staged = {p for p in (staged_files(root, trees) or [])
              if not p.startswith(member_prefixes)}
    declared = load_local_dirty_paths(root)
    half = sorted(p for p in dirty if p in staged)
    declared_hits = sorted(p for p in dirty
                           if p not in staged and declared_dirty_hit(p, declared))
    undeclared = sorted(p for p in dirty
                        if p not in staged and not declared_dirty_hit(p, declared))
    if half:
        # 半暂存优先于摘要不等分类：暂存/工作树分叉先治分叉（charged `freshness_fail` 不变），
        # 不因摘要不等改判 `structure_baseline_stale`。
        shown = " ".join(half[:3]) + ("…" if len(half) > 3 else "")
        return {"status": "FAIL", "reason": (
            f"产品侧存在半暂存改动（{shown}）：暂存与工作树内容分叉会让审查锚与提交"
            "内容不一致——先 git add 并入审查或 restore 还原后重试"
            "（structure.local_dirty_paths 申报不豁免半暂存面）")}
    anchor = f"baseline ≡ HEAD（{cur[:12]}）"
    refresh_cmd = join_command([sys.executable, ".atlas/scripts/refresh_structure.py", "--root", ".", "--chain"])
    has_digest = "index_digest" in baseline
    digest_fn = _load_index_digest_helper() if has_digest else None
    if has_digest and digest_fn is None:
        # 混装（旧 scripts/ + 新 _support/）：回退 commit 判据并留痕，不整门 FAIL（D-3）。
        print("WARN: 装配缺 scripts/refresh_structure.py 的 product_index_digest（混装）"
              "——结构事实新鲜度回退 commit 判据", file=sys.stderr)
    if has_digest and digest_fn is not None:
        # D1：锚暂存树摘要——摘要相等才放行；不可得 / 坏摘要 / 不等一律 FAIL（不放行）。
        cur_digest = digest_fn(root)
        if cur_digest is None:
            return {"status": "FAIL", "reason": (
                "暂存面摘要不可得（存在未合并索引或 git 取证失败）——"
                "结构事实新鲜度不可证：先解决冲突 / 修复 git 后重刷结构事实")}
        recorded = baseline.get("index_digest")
        if not (isinstance(recorded, str) and len(recorded) == 64
                and all(c in "0123456789abcdef" for c in recorded)):
            return {"status": "FAIL", "reason": (
                "结构事实 baseline.index_digest 非法（坏摘要）——"
                "重跑 refresh_structure.py 重锚")}
        if recorded != cur_digest:
            return {"status": "FAIL", "cause": "structure_baseline_stale", "reason": (
                f"结构事实落后当前暂存面（摘要 {recorded[:12]} ≠ {cur_digest[:12]}）——先重刷结构事实："
                f"{refresh_cmd}"
                "（树非干净——含未申报本地面——时追加 --advance-baseline 显式背书；"
                "facts 由 agent 维持、无适配器时同样以 --advance-baseline 背书）")}
        anchor = f"事实摘要 ≡ 暂存态（{cur_digest[:12]}）"
    elif not sha_matches_prefix(cur, old):
        # 存量 `_meta.json` 无 `index_digest` ⇒ 沿用 commit ≡ HEAD 判据（不迁移存量）。
        return {"status": "FAIL", "cause": "structure_baseline_stale", "reason": (
            f"结构事实 baseline（{old[:12]}）落后当前 HEAD（{cur[:12]}）——先重刷结构事实："
            f"{refresh_cmd}"
            "（树非干净——含未申报本地面——时追加 --advance-baseline 显式背书；"
            "facts 由 agent 维持、无适配器时同样以 --advance-baseline 背书）")}
    if undeclared:
        shown = " ".join(undeclared[:3]) + ("…" if len(undeclared) > 3 else "")
        return {"status": "FAIL", "reason": (
            f"产品侧存在未申报的未暂存/未跟踪改动（{shown}）：先暂存并入审查"
            "（暂存面由审查封口门背书）或清理后重试；确属常驻不打算提交的本地面，"
            "在 .atlas/config.yaml 申报 structure.local_dirty_paths（目录条目以 / "
            "结尾按前缀匹配，其余精确匹配；申报消费留痕可审）")}
    note = ""
    if declared_hits:
        note = (f"；已申报本地脏面豁免 {len(declared_hits)} 条"
                f"（structure.local_dirty_paths）：{' '.join(declared_hits)}")
    return {"status": "PASS", "reason": f"{anchor}且无非豁免未暂存/未跟踪改动" + note}


def archive_month(t_dir: Path, tasks_root: Path, task_id: str | None = None) -> str | None:
    """任务目录若已在 `archive/<YYYY-MM>/<ID>/` 下，返回月份名；否则 None。"""
    if not is_archived_task_dir(tasks_root, t_dir):
        return None
    if task_id is not None and t_dir.name != task_id:
        return None
    return t_dir.parent.name


def prepare_archive_checks(task_dir: Path) -> None:
    try:
        read_check_state(task_dir, migrate=True)
    except (OSError, ValueError) as exc:
        raise FinishError(f"归档前检查记录无法迁移：{exc}", cause="environment") from exc


def _archive_pointer(root: Path, source: Path, dest: Path) -> str | None:
    if not (source / "solution.md").is_file():
        return None
    task = json.loads((source / "task.json").read_text(encoding="utf-8"))
    meta = task.get("meta") if isinstance(task, dict) else None
    if isinstance(meta, dict) and meta.get("solution") and meta.get("member"):
        return (dest / "solution.md").relative_to(root).as_posix()
    return None


def archive_context(root: Path, source: Path, dest: Path) -> dict[str, bytes]:
    """提前算出成员卡两条托管路径的精确变化，普通同名笔记不参与。"""
    try:
        expected = _archive_pointer(root, source, dest)
        if not expected:
            return {}
        return load_module("solution_task").context_updates(source, expected)
    except (OSError, ValueError) as exc:
        raise FinishError(f"归档前无法核对成员任务上下文：{exc}", cause="environment") from exc


def _archive_index_edits(root: Path, dest: Path, source: Path | None = None,
                         *, dry_run: bool = False) -> bytes:
    """按已暂存对象迁移路径，只改写任务状态与托管指针。绝不扫入目录中新文件。"""
    if not (root / ".git").exists():
        return b""

    def git(*args: str, data: bytes | None = None) -> bytes:
        return subprocess.run(["git", *args], cwd=root, input=data, capture_output=True,
                              check=True, timeout=15).stdout

    tasks = root / ".atlas" / "tasks"
    candidates = [source] if source else [tasks / dest.name, tasks / ARCHIVE_DIR / dest.name]
    if source is None:
        # 落盘后重试时，旧目录名未必是卡号。只看已从工作树移走的索引卡，
        # 以暂存的 id 认领来源；同名异卡和多个来源均不改动索引。
        deleted = git("ls-files", "--deleted", "-z", "--", ":(glob).atlas/tasks/**/task.json")
        for raw in deleted.split(b"\0"):
            if not raw:
                continue
            rel = os.fsdecode(raw)
            old = (root / rel).parent
            if old.exists() or old.is_symlink() or archive_month(old, tasks, dest.name):
                continue
            card = json.loads(git("show", ":" + rel))
            if isinstance(card, dict) and card.get("id") == dest.name:
                if old not in candidates:
                    candidates.append(old)
            elif old.name == dest.name:
                raise ValueError(f"旧索引任务卡与归档 ID 不一致：{rel}，保留索引，请核对")
    new = dest.relative_to(root).as_posix()
    prefixes = [p.relative_to(root).as_posix() for p in candidates if not p.exists() and not p.is_symlink()]
    entries = []
    origins = set()
    for row in git("--literal-pathspecs", "ls-files", "--stage", "-z", "--", *prefixes, new).split(b"\0"):
        if not row:
            continue
        fields, raw = row.split(b"\t", 1)
        mode, oid, stage = fields.split()
        rel = os.fsdecode(raw)
        if stage != b"0":
            raise ValueError(f"{rel} 存在未解决的索引冲突")
        prefix = next((p for p in [*prefixes, new] if rel.startswith(p + "/")), None)
        if prefix is None:
            raise ValueError(f"索引记录不是任务目录：{rel}")
        origins.add(prefix)
        entries.append((mode, oid, rel, new + rel[len(prefix):]))
    if not entries:
        return b""
    if len(origins) != 1:
        raise ValueError("源卡和目标归档存在多份已跟踪记录，保留索引，请核对")
    moving = new not in origins
    if moving:
        names = b"".join(os.fsencode(target) + b"\0" for _, _, _, target in entries)
        ignored = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root,
                                 input=names, capture_output=True, timeout=15)
        if ignored.returncode == 0:
            raise ValueError("目标被 Git 忽略：" + os.fsdecode(ignored.stdout.split(b"\0")[0]))
        if ignored.returncode != 1:
            ignored.check_returncode()
    pointer = _archive_pointer(root, dest, dest)
    edits = []
    for mode, oid, rel, target in entries:
        name = target[len(new) + 1:]
        update = None
        if name in ("implement.jsonl", "check.jsonl", "task.json", VERIFY_CHECK_FILE) and mode not in (b"100644", b"100755"):
            raise ValueError(f"任务元数据不是普通文件：{rel}")
        if pointer and name in ("implement.jsonl", "check.jsonl"):
            before = git("show", ":" + rel)
            update = load_module("solution_task").updated_context_bytes(before, pointer)
        elif name == VERIFY_CHECK_FILE:
            # 不把工作树中的新结果带入暂存稿，也不能把旧版命令原文迁入归档。
            staged = json.loads(git("show", ":" + rel))
            if normalize_check_state(staged, root / rel):
                update = (json.dumps(staged, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        elif moving and name == "task.json":
            # finish 在移动前写入这三个字段；其余内容沿用原暂存版本。
            raw_current = (root / target).read_bytes()
            before = json.loads(git("show", ":" + rel))
            current = json.loads(raw_current)
            if not isinstance(before, dict) or not isinstance(current, dict):
                raise ValueError(f"任务元数据格式无效：{rel}")
            if before.get("id") and before["id"] != dest.name:
                raise ValueError(f"暂存任务卡与归档 ID 不一致：{rel}，保留索引，请核对")
            if current.get("status") == "completed":
                keys = ("status", "e2e_precondition", "structure_freshness")
                merged = before | {k: current[k] for k in keys if k in current}
                # 按 JSON 值比较，区分 true 与 1；仅机器字段变化时复用工作树的原始排版。
                canonical = json.dumps(merged, sort_keys=True)
                if canonical != json.dumps(before, sort_keys=True):
                    if canonical == json.dumps(current, sort_keys=True):
                        update = raw_current
                    else:
                        update = json.dumps(merged, ensure_ascii=False, indent=2).encode("utf-8")
                        if raw_current.endswith(b"\n"):
                            update += b"\n"
                        if b"\r\n" in raw_current:
                            update = update.replace(b"\n", b"\r\n")
        if update is None and not moving:
            continue
        if moving:
            edits.append(b"0 " + oid + b"\t" + os.fsencode(rel) + b"\0")
        if update is not None:
            write = [] if dry_run else ["-w"]
            oid = git("hash-object", *write, f"--path={target}", "--stdin", data=update).strip()
            if name in ("implement.jsonl", "check.jsonl") and oid != git("hash-object", f"--path={target}", "--", target).strip():
                raise ValueError(f"{target} 另有未暂存改动，保留索引，请核对上下文")
        edits.append(mode + b" " + oid + b"\t" + os.fsencode(target) + b"\0")
    return b"".join(edits)


def archive_task(root: Path, tasks_root: Path, t_dir: Path, t_id: str,
                 *, _lock_held: bool = False) -> dict:
    """把已收口任务移到 `.atlas/tasks/archive/<YYYY-MM>/<id>/`（幂等；issue #70）。

    月份取归档当天。历史扁平存档（`archive/<id>/`）或缺/错月份层的目录会在
    下次归档时迁入当月，从而重新进入判据与封条的扫描面。
    """
    if not UNIT_RE.match(t_id):
        raise FinishError(f"非法任务标识：{t_id!r}", cause="no_task_card")
    if t_dir.is_symlink():
        raise FinishError(f"源任务目录为 symlink，拒绝归档：{t_dir}", cause="environment")
    root = root.resolve()
    already = archive_month(t_dir, tasks_root, t_id) is not None
    from contextlib import nullcontext
    try:
        lock_ctx = nullcontext() if _lock_held else WriteLock(root, holder="cli-archive", unit=t_id)
        with lock_ctx:
            archive_root = tasks_root / ARCHIVE_DIR
            month_dir = t_dir.parent if already else archive_root / date.today().strftime("%Y-%m")
            if archive_root.is_symlink() or month_dir.is_symlink():
                raise FinishError("归档链含 symlink，拒绝移出任务账本", cause="environment")
            try:
                month_resolved = month_dir.resolve()
                dest_resolved = (month_dir / t_id).resolve()
            except (OSError, RuntimeError) as exc:
                raise FinishError(f"归档目标不可解析：{exc}", cause="environment") from exc
            if (month_resolved.parent != archive_root.resolve()
                    or tasks_root not in dest_resolved.parents or root not in dest_resolved.parents):
                raise FinishError("归档目标越界，拒绝移动", cause="environment")
            dest = month_dir / t_id
            if not already and (dest.exists() or dest.is_symlink()):
                raise FinishError(f"归档目标已存在：{dest}（源目录仍在 {t_dir}；请人工核对后处理）",
                                  cause="state_transition")
            prepare_archive_checks(t_dir)
            updates = archive_context(root, t_dir, dest)
            src_parent = t_dir.parent
            try:
                if not already:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(t_dir), str(dest))
                for name, content in updates.items():
                    atomic_write_bytes(dest / name, content)
                fsync_dir(dest)
                fsync_dir(dest.parent)
                fsync_dir(archive_root)
                if src_parent.exists():
                    fsync_dir(src_parent)
            except OSError as exc:
                raise FinishError(f"归档未完成：{t_dir} → {dest}（{exc}）；"
                                  f"处理后重跑 atlas workflow archive --unit {t_id}",
                                  cause="environment") from exc
            info = {"status": "already" if already else "moved", "path": str(dest.relative_to(root))}
            if updates:
                info["context_updated"] = True
            return info
    except WriteLockError as exc:
        raise FinishError(f"写链互斥锁冲突：{exc}", cause="environment") from exc


def _reindex_archived_card(root: Path, t_dir: Path, archived: dict) -> None:
    """一次 Git 索引事务迁移已跟踪的卡；失败不撤销落盘的归档，可按卡号重试。"""
    if not (root / ".git").exists() or not archived.get("path"):
        return
    dest = root / archived["path"]
    source = t_dir if archived.get("status") == "moved" else None
    try:
        edits = _archive_index_edits(root, dest, source)
        if edits:
            subprocess.run(["git", "update-index", "-z", "--index-info"], cwd=root,
                           input=edits, capture_output=True, check=True, timeout=30)
            archived["index_updated"] = True
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        detail = os.fsdecode(exc.stderr).strip() if isinstance(exc, subprocess.CalledProcessError) else str(exc)
        warning = (f"任务已归档但 Git 索引迁移未完成：{detail}。"
                   f"处理后重跑 atlas workflow archive --unit {dest.name} 补登")
        archived["index_warning"] = warning
        print(f"WARN: {warning}", file=sys.stderr)


def archive_index_reminder(root: Path, rel_path: str) -> dict | None:
    """归档目录里尚未进 git 索引的账本文件（未跟踪 + 未暂存修改）⇒ `git add` 提醒载荷。

    只读查询（不自动暂存）；非 git 仓 / 空路径 / 查询失败一律返回 None（fail-soft）。
    """
    root = Path(root).resolve()
    rel_posix = str(rel_path).replace("\\", "/").strip()
    if not rel_posix or not (root / ".git").exists():
        return None
    files: set[str] = set()
    commands = (
        ["git", "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard",
         "-z", "--", rel_posix],
        ["git", "-c", "core.quotePath=false", "diff", "--no-ext-diff", "--name-only",
         "-z", "--", rel_posix],
    )
    try:
        for cmd in commands:
            proc = subprocess.run(cmd, cwd=str(root), capture_output=True, timeout=15)
            if proc.returncode != 0:
                return None
            for raw in proc.stdout.split(b"\0"):
                if raw:
                    files.add(raw.decode("utf-8", "surrogateescape").replace("\\", "/"))
    except (OSError, subprocess.SubprocessError):
        return None
    if not files:
        return None
    return {"path": rel_posix, "files": sorted(files), "command": f'git add -- "{rel_posix}"'}


def record_delivery(task_dir: Path, delivery: dict) -> None:
    """结论放旁路文件，不改变任务状态机或历史 task.json 哈希。"""
    atomic_write_json(task_dir / "delivery.json", {"version": 1, **delivery})


def read_delivery(task_dir: Path) -> dict:
    path = task_dir / "delivery.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != 1:
        return {}
    if data.get("requirement") not in ("closed", "pending", "manual", "blocked", "not_applicable"):
        return {}
    return data


def delivery_summary(unit: str, e2e: dict, closeout: dict, gate: dict) -> dict:
    """归档、索引许可均不能证明本次用例实际跑过。只在输出层合成，不改历史卡。"""
    from _support.fact_writeback import WRITEBACK_PRECHECK_BLOCKING

    skipped = gate.get("skipped_reason")
    domains = (gate.get("domains") or {}).values()
    domain_skips = {d.get("skipped_reason") for d in domains if d.get("status") == "skipped"}
    cause = None
    if (gate.get("status") == "error"
            or skipped in ("facts_layout_conflict", "requirement_root_unresolvable", "writeback_stage_pending")
            or domain_skips.intersection({"differential_env_unavailable", "domain_file_missing"})):
        cause = "environment"
    elif (gate.get("status") == "conflict" or skipped in WRITEBACK_PRECHECK_BLOCKING
          or skipped == "change_merge_precheck_failed" or "no_deltas" in domain_skips
          or any(d.get("status") in ("failed", "conflict") for d in domains)):
        cause = "fact_writeback_conflict"
    elif skipped in ("archived_requirement", "state_not_ready"):
        cause = "state_transition"
    if cause:
        requirement, step = "blocked", f"需求未收口，请核对写回失败原因，处理后重跑 atlas workflow finish --unit {unit}"
    elif gate.get("status_advanced") or skipped == "already_closed":
        requirement, step = "closed", ""
    elif not closeout:
        requirement, step = "not_applicable", ""
    elif closeout.get("product_fact_writeback") == "pending" or skipped in (
            "children_pending", "increments_pending"):
        requirement, step = "pending", "核对关联任务、子需求和在途增量，完成后重试收口"
    elif skipped == "not_git":
        requirement, step = "manual", "非 Git 仓无法暂存收口状态行，请人工核对需求状态"
    elif (closeout.get("product_fact_writeback") == "conditional"
          or (skipped is None and domain_skips == {"global_writeback_manual"})):
        requirement, step = "manual", "核对需求状态与人工回写义务，确认事实同步后再关闭需求"
    else:
        cause = "environment"
        requirement, step = "blocked", f"需求未收口，请核对写回结果后重跑 atlas workflow finish --unit {unit}"
    warnings = list(gate.get("historical_sync_errors") or [])
    result = {"requirement": requirement, "writeback": gate.get("status", "not_requested"),
              "index_permission": e2e.get("status", "SKIP"), "e2e_execution": "unverified",
              "next_step": step, "cause": cause}
    if warnings:
        result["warnings"] = warnings
    post_writes = list(gate.get("written_files") or [])
    if post_writes:
        result["post_review_writes"] = post_writes
    return result


def requirement_closeout(root: Path, req_root_rel: str, *,
                         assume_completed_unit: str | None = None) -> dict:
    """按需求类型生成收口待办；只有关联卡全部归档才推进落点状态。"""
    root = Path(root).resolve()
    req_root_rel = normalize_requirement_ref(root, req_root_rel)
    try:
        req_dir = resolve_requirement_root(root, req_root_rel)
        declared_type = requirement_type(req_dir) if req_dir is not None else None
    except (LayoutError, OSError):
        req_dir = None
        declared_type = None
    valid_type = declared_type in REQUIREMENT_TYPES
    kind = declared_type if valid_type else "未知"
    findings: list[str] = []
    try:
        relation_findings = (requirement_relation_findings(root, req_dir)
                             if req_dir is not None else ["需求落点无法解析"])
        findings.extend(relation_findings)
    except OSError as exc:
        relation_findings = [f"需求落点元数据不可读：{exc}"]
        findings.extend(relation_findings)
    load_error: str | None = None
    try:
        related = [
            t for t in load_tasks((root / ".atlas" / "tasks"), include_archived=True)
            if normalize_requirement_ref(root, t.get("requirement_root", ""))
            == req_root_rel
        ]
    except (PlanError, OSError) as exc:
        related = []
        load_error = str(exc)
        findings.append(f"任务账本不可读或存在重复 ID：{load_error}")
    claim_findings: list[str] = []
    for task in related:
        items_path = Path(task["_dir"]) / REQUIREMENT_ITEMS_FILE
        if not items_path.is_file():
            continue
        try:
            rows = first_table(
                strip_fences(items_path.read_text(encoding="utf-8", errors="replace")),
                ("来源",))
        except (OSError, UnicodeError) as exc:
            claim_findings.append(f"任务 {task.get('id')} 领取表不可读：{exc}")
            continue
        if not rows or not any("来源" in cell for cell in rows[0]):
            continue
        src_idx = next(i for i, cell in enumerate(rows[0]) if "来源" in cell)
        for row in rows[1:]:
            source = row[src_idx].strip() if len(row) > src_idx else ""
            match = SOURCE_REF_RE.match(source)
            if match and normalize_requirement_ref(root, match.group("path")) != req_root_rel:
                claim_findings.append(
                    f"任务 {task.get('id')} 领取来源 {match.group('path')!r} "
                    f"与 {req_root_rel!r} 不一致：拒绝跨落点冒领")
    findings.extend(claim_findings)
    # RFC-20261202-01 §6.3：base 收口必须等谱系内全部增量先收口。
    # 仅当本落点就是谱系 base 时计入 changes/、bugs/ 在途；增量节点自身不受影响。
    lineage_pending: list[str] = []
    if req_dir is not None:
        try:
            if requirement_lineage_base(req_dir) == req_dir.resolve():
                summary = lineage_status(req_dir)
                lineage_pending = (list(summary.get("open_changes") or [])
                                   + list(summary.get("open_bugs") or []))
        except (LayoutError, OSError):
            lineage_pending = []
    if lineage_pending:
        findings.append("谱系有增量在途：" + "、".join(sorted(lineage_pending))
                        + "（增量先收口，base 才能收口）")
    all_closed = (bool(req_dir) and valid_type and not load_error and not relation_findings
                  and not claim_findings and not lineage_pending and bool(related) and all(
                      (t.get("id") == assume_completed_unit)
                      or (t.get("_archived") and t.get("status") == "completed")
                      for t in related))
    if not all_closed:
        writeback = "pending"
    elif kind in ("缺陷", "跨仓子需求"):
        writeback = "conditional"
    else:
        writeback = "required"
    if req_dir is None:
        findings.append("需求落点无法解析为唯一合法目录")
    elif not valid_type:
        findings.append(f"需求类型非法：{declared_type!r}")
    # 变更包纯报告字段（RFC-20261128-01-B2）：判定输入零变化——all_closed /
    # writeback / findings 三个键与改动前逐键相等（负断言钉住，防存量已拆
    # 缺字段 ⇒ 收口提示永不出现踩「存量零阻断」硬边界）。
    change_fields = read_requirement_fields(req_dir) if req_dir is not None else {}
    raw_domains = change_fields.get("affected_domains")
    domains = None if raw_domains is None else _parse_domain_list(raw_domains)
    change_package = {
        "primary_domain": change_fields.get("primary_domain"),
        "affected_domains": domains,
        "affects_global_fact": change_fields.get("affects_global_fact"),
        "has_fact_snapshot": "fact_snapshot" in change_fields,
        "parent_requirement": change_fields.get("parent_requirement"),
        "slice_disposition": change_fields.get("slice_disposition"),
    }
    writeback_plan = {
        "product_fact_writeback": writeback,
        # 键级表达（坑三红线内）：逐域 fact_snapshot 登记核对归第三批
        "fact_snapshot": "已声明" if "fact_snapshot" in change_fields else "未声明",
        "domains": [
            {"domain": domain,
             "affects_global_fact": change_fields.get("affects_global_fact") or "—",
             "slice_disposition": change_fields.get("slice_disposition") or "—"}
            for domain in (domains or [])
        ],
        "note": ("按域应用与幂等写回归第三批（RFC-20261128-01）；本计划为人读提示，"
                 "第三批机器面以 closeout 门重算为准，不以本字段为输入"),
    }
    return {
        "requirement_root": req_root_rel,
        "type": kind,
        "all_cards_closed": all_closed,
        "product_fact_writeback": writeback,
        "requirement_status_target": "已收口" if all_closed else None,
        "findings": findings,
        "change_package": change_package,
        "writeback_plan": writeback_plan,
    }


def _validate_finish_gates(root: Path, task: dict, t_dir: Path, tasks_root: Path, *,
                           force: bool = False,
                           require_full_onboarding: bool = False) -> dict:
    """共享 finish 门判定核心（预检只读模式与真实收口复用同一契约）。"""
    t_id = str(task.get("id") or "")
    if not task.get("_archived"):
        req_gate = requirement_card_gate(root, task, phase="finish")
        if not req_gate["ok"]:
            raise FinishError(req_gate["message"], cause=req_gate["cause"])
    if require_full_onboarding:
        if force:
            raise FinishError("P2 写链禁止 --force 绕过人工审查", cause="review_not_passed")
        if not (root / ".git").exists():
            raise FinishError("M3 写链要求 git 仓库，当前目录无 .git", cause="environment")
        try:
            prd_file = load_layout(root).facts_global
        except LayoutError as exc:
            raise FinishError(f"M3 写链布局配置不可读：{exc}", cause="environment") from exc
        meta_path = root / ".atlas" / "spec" / "structure" / "_meta.json"
        if not prd_file.is_file() or not meta_path.is_file():
            raise FinishError("M3 写链前置不满足：须完整装配且具备产品事实与结构基线 _meta.json", cause="environment")
        if task.get("status") != "in_progress":
            raise FinishError(f"任务 {t_id} 状态须为 in_progress，当前 {task.get('status')!r}",
                              cause="state_transition")
        if archive_month(t_dir, tasks_root, t_id) is not None:
            raise FinishError(f"任务 {t_id} 已归档，不能重复收口", cause="state_transition")

    check_blocker = check_state_blocker(root, t_dir)
    if check_blocker:
        cause, reason = check_blocker
        raise FinishError(f"任务 {t_id} 无法收口：{reason}", cause=cause)

    bug_check = validate_backflow(root, task)
    for warning in bug_check.get("warnings") or []:
        print(f"WARN（缺陷意图）: {warning}", file=sys.stderr)
    if bug_check["findings"]:
        raise FinishError(f"任务 {t_id} 无法收口：{'；'.join(bug_check['findings'])}",
                          cause=bug_check["cause"])
    bug_artifacts = set(bug_check.get("artifacts") or {})
    # B3 NB1（RFC-20261128-01-B3）：重试路径的写回暂存物并入 allowed_extra——
    # attempt 台账 written_files 与 bug_artifacts 同构；无落点/无 attempt ⇒ 空集零影响。
    # fw_artifacts 非空时沿 bug_artifacts 既有契约要求 v4 review_scope（legacy 报告
    # 重试 ⇒ 指引重新 verify，同缺陷收口口径）。
    fw_artifacts = _attempt_written_extras(root, task)
    post_writes = _attempt_written_hashes(root, task)
    review_dir: str | None = None
    if bug_check["applicable"]:
        passed, reason, cause = check_task_review_passed(
            root, t_id, bug_artifacts=bug_artifacts | fw_artifacts,
            allowed_post_writes=post_writes or None)
        if not passed:
            raise FinishError(f"任务 {t_id} 无法收口：{reason}", cause=cause)
        review_dir = reason
        try:
            review_data = json.loads((Path(reason) / "review.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise FinishError(f"变更/缺陷审查锚不可读：{exc}", cause="environment")
        anchored = validate_backflow(root, task, review_data)
        for warning in anchored.get("warnings") or []:
            print(f"WARN（缺陷意图）: {warning}", file=sys.stderr)
        if anchored["findings"]:
            raise FinishError(f"任务 {t_id} 无法收口：{'；'.join(anchored['findings'])}",
                              cause=anchored["cause"])
    elif not force:
        passed, reason, cause = check_task_review_passed(
            root, t_id, bug_artifacts=fw_artifacts or None,
            allowed_post_writes=post_writes or None)
        if not passed:
            raise FinishError(f"任务 {t_id} 无法收口：{reason}", cause=cause)
        review_dir = reason
    e2e = check_e2e_precondition(root, task)
    if e2e["status"] == "FAIL":
        raise FinishError(f"任务 {t_id} 无法收口：{e2e['reason']}", cause="e2e_red")

    # 结构事实新鲜度前置（RFC-20261122-05）：没刷 spec 拒收。--force 不绕本门
    # （force 语义 = 跳过人工审查，非跳过事实锚，评审 M4）。
    report_trees: list[dict] | None = None
    if review_dir:
        try:
            review_data = json.loads((Path(review_dir) / "review.json").read_text(encoding="utf-8"))
            scope = review_data.get("review_scope") if isinstance(review_data, dict) else None
            report_trees = _scope_trees(scope) if isinstance(scope, dict) else None
        except (OSError, ValueError):
            report_trees = None
    structure = check_structure_freshness(root, report_trees)
    if structure["status"] == "FAIL" or (require_full_onboarding and structure["status"] != "PASS"):
        # D3（RFC-20270101-01 §2.D3）：基线落后（摘要不等 / commit 落后）计
        # `structure_baseline_stale`（uncharged，exit 2）；脏面类仍 `freshness_fail`。
        raise FinishError(f"任务 {t_id} 无法收口：{structure['reason']}",
                          cause=str(structure.get("cause") or "freshness_fail"))

    return {
        "bug_check": bug_check,
        "bug_artifacts": bug_artifacts,
        "review_dir": review_dir,
        "e2e": e2e,
        "structure": structure,
    }


def _resolve_task_scope(root: Path, task: dict) -> tuple[Path, str, Path, Path]:
    root = root.resolve()
    t_id = str(task.get("id") or "")
    if not UNIT_RE.match(t_id):
        raise FinishError(f"非法任务标识：{t_id!r}", cause="no_task_card")
    tasks_root = (root / ".atlas" / "tasks").resolve()
    t_dir = Path(task.get("_dir") or (tasks_root / t_id)).resolve()
    if t_dir != tasks_root and tasks_root not in t_dir.parents:
        raise FinishError(f"任务目录越界：{t_dir}（必须在 {tasks_root} 之内）",
                          cause="no_task_card")
    if not t_dir.is_dir():
        raise FinishError(f"任务目录不存在：{t_dir}", cause="no_task_card")
    if archive_month(t_dir, tasks_root, t_id) is None:
        archive_dest = tasks_root / ARCHIVE_DIR / date.today().strftime("%Y-%m") / t_id
        if archive_dest.exists():
            raise FinishError(
                f"归档目标已存在：{archive_dest}（源目录仍在 {t_dir}；请人工核对后处理）",
                cause="state_transition")
    return root, t_id, tasks_root, t_dir


def preflight_finish(root: Path, task: dict, *, force: bool = False,
                     require_full_onboarding: bool = False) -> dict:
    """纯只读预检：校验收口全部门禁与待写面，不写 attempts/deferred/receipt/.adapter-out。"""
    root, t_id, tasks_root, t_dir = _resolve_task_scope(root, task)
    deferred_plan = plan_deferred_findings(root, task, t_dir)
    gates = _validate_finish_gates(
        root, task, t_dir, tasks_root,
        force=force, require_full_onboarding=require_full_onboarding,
    )
    ok_head, head_out = _git_out(root, "rev-parse", "HEAD")
    return {
        "ok": True,
        "unit": t_id,
        "task_dir": str(t_dir),
        "head_commit": head_out.splitlines()[0] if ok_head and head_out else None,
        "staged_files": staged_files(root) or [],
        "deferred_plan": deferred_plan,
        "bug_backflow": {
            "applicable": gates["bug_check"]["applicable"],
            "artifacts": sorted(gates["bug_artifacts"]),
            "review": gates["review_dir"],
        },
        "e2e_precondition": gates["e2e"],
        "structure_freshness": gates["structure"],
        "archive_dest": str(tasks_root / ARCHIVE_DIR / date.today().strftime("%Y-%m") / t_id),
    }


def _run_impact_reconcile(root: Path, task_id: str, t_dir: Path) -> dict:
    """finish 入口的唯一对账调度（RFC-20261127-03 F1）：单一实现 = scripts/impact_reconcile。

    对账是观察面：无预测快照 ⇒ 显式 SKIP 报告，不得用收口 diff 反推预测；
    基础设施异常也返回 error 态（零新业务 FAIL），不阻断收口。
    """
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        import impact_reconcile  # noqa: PLC0415
        return impact_reconcile.reconcile(
            root, task_id=task_id, task_dir=t_dir, require_prediction=True,
        )
    except Exception as exc:  # noqa: BLE001 —— 对账器缺陷不得把收口变成崩溃现场
        return {"status": "error", "reason": f"{type(exc).__name__}: {exc}"}


def finish_task(root: Path, task: dict, *, force: bool = False,
                _lock_held: bool = False) -> dict:
    """完成单个任务的收口流转。"""
    root, t_id, tasks_root, t_dir = _resolve_task_scope(root, task)
    if not task.get("_archived"):
        req_gate = requirement_card_gate(root, task, phase="finish")
        if not req_gate["ok"]:
            raise FinishError(req_gate["message"], cause=req_gate["cause"])
    from contextlib import nullcontext
    try:
        lock_ctx = nullcontext() if _lock_held else WriteLock(root, holder="cli-finish", unit=t_id)
        with lock_ctx:
            # 影响面对账（RFC-20261127-03 F1）：finish 入口、状态写入/归档前跑唯一实现；
            # 已归档任务重跑保持既有报告，不改写历史产物。
            reconcile_info = None
            if archive_month(t_dir, tasks_root, t_id) is None:
                reconcile_info = _run_impact_reconcile(root, t_id, t_dir)
            # 存量缺陷登记（RFC-20261122-07 §3.1.3）：finish 门判定**之前**执行——无论收口
            # 成败先落账（open pre_existing Critical/Major 以 WARN 下限阻断收口，绑定成功
            # 路径则头条病案永远到不了台账；fingerprint 幂等兜底复跑重复）。
            deferred_info = extract_deferred_findings(root, task, t_dir)
            gates = _validate_finish_gates(
                root, task, t_dir, tasks_root,
                force=force, require_full_onboarding=False,
            )
            # 归档前只读预检（RFC-20261231-01 子案 F / #174）：末卡变更并入 base 预检失败时
            # 不改 task.json.status=completed、不移动卡目录至归档区，修完可直接重跑 verify/finish。
            if task.get("requirement_root") and archive_month(t_dir, tasks_root, t_id) is None:
                preview_closeout = requirement_closeout(
                    root, task["requirement_root"], assume_completed_unit=t_id)
                if preview_closeout.get("product_fact_writeback") == "required":
                    from _support.fact_writeback import precheck_change_merge, precheck_writeback
                    req_rel = str(task["requirement_root"])
                    error = precheck_writeback(root, req_rel, _lock_held=True)
                    if error:
                        raise FinishError(f"任务 {t_id} 未归档：{error}。修复后重新 verify、finish",
                                          cause="fact_writeback_conflict")
                    pre_err = precheck_change_merge(root, req_rel)
                    if pre_err is not None:
                        raise FinishError(
                            f"任务 {t_id} 无法收口：{pre_err['message']}",
                            cause=str(pre_err.get("cause") or "fact_writeback_conflict"))
            bug_check = gates["bug_check"]
            bug_artifacts = gates["bug_artifacts"]
            review_dir = gates["review_dir"]
            e2e = gates["e2e"]
            structure = gates["structure"]
            # 更新 task.json 状态为 completed（E2E 前置结论一并落盘，issue #69）
            task_json_file = t_dir / "task.json"
            if task_json_file.is_file():
                try:
                    meta = json.loads(task_json_file.read_text(encoding="utf-8"))
                except Exception:
                    meta = task
            else:
                meta = task

            meta["status"] = "completed"
            meta["e2e_precondition"] = e2e
            meta["structure_freshness"] = structure
            atomic_write_json(task_json_file, meta)
            fsync_dir(task_json_file.parent)

            # 归档（issue #70）：completed 任务移出活跃区；幂等，失败显式报错
            archived = archive_task(root, tasks_root, t_dir, t_id, _lock_held=True)
            _reindex_archived_card(root, t_dir, archived)
            if reconcile_info and reconcile_info.get("report") and archived.get("status") == "moved":
                old_report = Path(reconcile_info["report"])
                if not old_report.is_file():
                    moved = root / str(archived.get("path") or "") / old_report.name
                    if moved.is_file():
                        reconcile_info["report"] = str(moved)

            # 检查整体工作流是否全部收工（含归档任务）；账本读取失败不得把已归档任务变成崩溃现场。
            task_load_error: str | None = None
            try:
                all_tasks = load_tasks(tasks_root, include_archived=True)
            except (PlanError, OSError) as exc:
                all_tasks = [{**task, "status": "completed", "_archived": True}]
                task_load_error = str(exc)
            total = len(all_tasks)
            completed_count = sum(1 for t in all_tasks if t.get("status") == "completed")

            return {
                "unit": t_id,
                "status": "completed",
                "total_tasks": total,
                "completed_tasks": completed_count,
                "all_done": (task_load_error is None and total > 0 and completed_count == total),
                "task_load_error": task_load_error,
                "requirement_closeout": (
                    requirement_closeout(root, task["requirement_root"])
                    if task.get("requirement_root") else None),
                "bug_backflow": {
                    "applicable": bug_check["applicable"],
                    "artifacts": sorted(bug_artifacts),
                    "review": review_dir,
                },
                "change_backflow": {
                    "applicable": bug_check["applicable"],
                    "artifacts": sorted(bug_artifacts),
                    "review": review_dir,
                },
                "e2e_precondition": e2e,
                "structure_freshness": structure,
                "impact_reconcile": reconcile_info,
                "deferred_registration": deferred_info,
                "archived": archived,
            }
    except WriteLockError as exc:
        raise FinishError(f"写链互斥锁冲突：{exc}", cause="environment") from exc
