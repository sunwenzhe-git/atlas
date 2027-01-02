#!/usr/bin/env python3
"""Requirement-change/defect diff analysis, canonical backflow, and finish validation."""
# ATLAS_CHANGE_AUTO_V1
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path

from _support.bug_record import (
    ALL_REPORT_PATHS, BugRecordError, OBJECT_TYPES, RECORD_FILE, REPORT_PATHS, append_history,
    atomic_write_bytes, canonical_bytes, dedupe_identity, is_allowed_document_path,
    is_federated_solution_root, new_record, read_record, refresh_hashes, sha256_bytes, utc_now,
    validate_record, write_record,
)
from _support.layout import LayoutError, load_layout
from _support.review_policy import SCOPE_TREE_ROOT_RE
from _support.semver import parse as parse_semver
from _support.siblings import load_module
from _support.workflow_context import hit_path, select_specs
from _support.workflow_plan import (
    INCREMENT_CONTAINERS, NODE_ID_PATTERNS, PlanError, REQUIREMENT_DOC_FILE,
    REQUIREMENT_RELATED_RE, REQUIREMENT_TYPES, REQUIREMENTS_INDEX_FILE,
    _requirement_item_exists,
    load_tasks, logical_requirement_root_ref, read_requirement_fields,
    requirement_lineage_base, requirement_lineage_nodes, requirement_relation_findings,
    requirement_type,
    resolve_related_requirement, resolve_requirement_ref, strip_fences,
)

IDENTIFIER_RES = (
    ("testid", re.compile(r"data-testid['\"]?\s*[:=]\s*[\"'`]([^\"'`]+)[\"'`]")),
    ("ac", re.compile(r"\bAC-[A-Z0-9]+-\d+\b")),
    ("e2e", re.compile(r"\bE2E-[A-Z0-9-]+-\d+\b")),
    ("api", re.compile(r"[\"'`](/[A-Za-z0-9_{}?&=./:-]+)[\"'`]")),
    ("error", re.compile(r"\b(?:E|ERR)_[A-Z0-9_]{2,}\b")),
    ("field", re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[\"'`]")),
    # 三分支同引号匹配：避免反引号起点与字面量内部双引号跨段误配对截断（RFC-20261230-02 子案 A / #163）。
    ("field_value", re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\s*:\s*(?:\"([^\"]*)\"|'([^']*)'|`([^`]*)`)")),
)
# 反引号包裹的纯语法 tag 片段（不含具体语言/ORM/框架名，global-rules §1）。
_TAG_SPAN_RE = re.compile(r"`[^`]*\b[a-z_][a-z0-9_]*:\"[^\"]*\"[^`]*`")
# 强锚新增/删除均阻断；弱 token 只拦「代码删除且权威文档仍引用」，避免样式值/测试字面量/
# 常见键名/全大写常量把单次变更放大成几十条机械冲突（RFC-20261223-05 §2.1）。
HARD_IDENTIFIER_KINDS = frozenset(("testid", "ac", "e2e", "api", "error"))
# Markdown 正文不跑 api 正则（避免改写散文路由产生死冲突，#172②）；保留 error 与 .txt（守 M431/C_H1/M439/M440）。
MARKDOWN_DOC_SUFFIXES = frozenset((".md", ".markdown", ".mdx", ".rst"))
NON_CODE_DOC_SUFFIXES = MARKDOWN_DOC_SUFFIXES | frozenset((".txt",))
PROCESS_ARTIFACT_PREFIXES = (".atlas/tasks/",)
DIFF_HEADER_RE = re.compile(r'^diff --git (?:".*?"|\S+) "?b/(.+?)"?$')
AUTHORITY_FIELDS = ("类型", "关联需求", "状态", "结论", "证据")
REQUIREMENT_ROOT_ITEMS_FILE = "items.md"
CHANGE_TYPES = ("需求变更", "缺陷")


class BackflowError(ValueError):
    def __init__(self, message: str, cause: str = "bug_backflow_invalid"):
        super().__init__(message)
        self.cause = cause


def _run(root: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(args, cwd=str(root), capture_output=True, text=True,
                            errors="replace", timeout=60)
    if check and result.returncode != 0:
        raise BackflowError(f"命令失败：{' '.join(args)}：{(result.stderr or result.stdout).strip()}",
                            cause="bug_backflow_invalid")
    return result


def _git(root: Path, *args: str, check: bool = True) -> str:
    return _run(root, ["git", *args], check=check).stdout


def _git_bytes(root: Path, *args: str, check: bool = True) -> bytes:
    result = subprocess.run(["git", *args], cwd=str(root), capture_output=True, timeout=60)
    if check and result.returncode != 0:
        raise BackflowError(f"git 命令失败：{' '.join(args)}", cause="bug_backflow_invalid")
    return result.stdout


def default_base(root: Path) -> str:
    for ref in ("origin/main", "main", "master"):
        if _run(root, ["git", "rev-parse", "--verify", ref], check=False).returncode == 0:
            return ref
    raise BackflowError("无法确定默认基线：请显式传 --from <range|staged>",
                        cause="bug_backflow_missing")


def resolve_defect_root(root: Path, slug: str) -> Path | None:
    """解析落点：完整/相对路径、裸 CHG-id/BUG-id（全仓唯一）、legacy slug。"""
    return resolve_requirement_ref(Path(root), slug)


def strict_requirement_fields(req_root: Path) -> tuple[dict[str, str], list[str]]:
    path = Path(req_root) / REQUIREMENT_DOC_FILE
    if not path.is_file() or path.is_symlink():
        return {}, ["requirement.md 缺失或为 symlink"]
    try:
        text = strip_fences(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        return {}, [f"requirement.md 不可读：{exc}"]
    fields: dict[str, str] = {}
    findings: list[str] = []
    for key in AUTHORITY_FIELDS:
        matches = re.findall(rf"^\*\*{re.escape(key)}\*\*[：:]\s*(.*?)\s*$", text, re.M)
        if len(matches) > 1:
            findings.append(f"requirement.md 的 {key} 重复 {len(matches)} 次")
        elif matches:
            fields[key] = matches[0].strip()
    return fields, findings


def defect_intent(req_root: Path) -> bool:
    return ((Path(req_root) / RECORD_FILE).is_file()
            or any((Path(req_root) / rel).is_file() for rel in ALL_REPORT_PATHS))


def _related_target(root: Path, related: str) -> tuple[Path, str]:
    resolved = resolve_related_requirement(Path(root), related)
    if resolved is None:
        if REQUIREMENT_RELATED_RE.fullmatch(related) is None:
            raise BackflowError(f"关联需求形态非法：{related!r}", cause="bug_backflow_missing")
        raise BackflowError(f"关联需求找不到唯一落点：{related}",
                            cause="bug_backflow_missing")
    target, item = resolved
    fields = read_requirement_fields(target)
    if fields.get("状态") not in ("已确认", "已拆", "已收口"):
        raise BackflowError("关联需求基线状态非法", cause="bug_backflow_missing")
    if not _requirement_item_exists(target, item):
        raise BackflowError(f"关联需求条目不存在：{related}", cause="bug_backflow_missing")
    return target, item


def _increment_destination(root: Path, slug: str, target: Path,
                           kind: str) -> tuple[str, Path, Path]:
    """增量节点落点解析：需求变更→`changes/`，缺陷→`bugs/`（RFC-20261202-01）。

    `slug` 接受裸编号或限定 `<base>/<container>/<ID>`；base 由关联需求派生。
    """
    base = requirement_lineage_base(target)
    # 归档 base 只读（RFC §9.1 / §10.1）：新增量只写活跃 base，归档只是镜像。
    requirements = (load_layout(root).assets_root / "requirements").resolve()
    try:
        base_rel = base.resolve().relative_to(requirements)
    except ValueError:
        base_rel = None
    if base_rel is not None and "archive" in base_rel.parts:
        raise BackflowError(
            f"归档 base 只读：拒绝在 {base_rel.as_posix()} 下新建增量节点",
            cause="bug_backflow_invalid")
    container = "changes" if kind == "需求变更" else "bugs"
    if "/" in slug:
        parts = [part for part in slug.strip("/").split("/") if part]
        if (len(parts) != 3 or parts[0] != base.name
                or parts[1] != container):
            raise BackflowError(
                f"增量节点落点非法：{slug!r}（须为 {base.name}/{container}/<ID>）",
                cause="bug_backflow_missing")
        node_id = parts[2]
    else:
        node_id = slug
    if NODE_ID_PATTERNS[container].fullmatch(node_id) is None:
        pattern = "CHG-YYYYMMDD-NN" if container == "changes" else "BUG-YYYYMMDD-NN"
        other = "bugs" if container == "changes" else "changes"
        hint = ""
        if NODE_ID_PATTERNS[other].fullmatch(node_id) is not None:
            # 编号前缀对应另一种类型：指到正确入口（RFC-20261229-01 子案 E）
            hint = ("；`BUG-` 对应缺陷：用 `atlas bug` 或 `--kind 缺陷`" if container == "changes"
                    else "；`CHG-` 对应需求变更：用 `atlas change` 或 `--kind 需求变更`")
        raise BackflowError(
            f"增量节点编号非法：{node_id!r}（须为 {pattern}）{hint}",
            cause="bug_backflow_missing")
    parent = base / container
    if parent.is_symlink():
        raise BackflowError(f"{container}/ 不得经 symlink 改道", cause="bug_backflow_invalid")
    return node_id, parent, base


def _next_lineage_item_id(base: Path) -> str:
    """谱系内下一个 R-NN（base + 全部变更/缺陷节点并集）。"""
    highest = 0
    for node in requirement_lineage_nodes(base):
        items = node / "items.md"
        if not items.is_file() or items.is_symlink():
            continue
        try:
            text = items.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in re.finditer(r"^\|\s*R-(\d{2,3})\s*\|",
                                 strip_fences(text), re.MULTILINE):
            highest = max(highest, int(match.group(1)))
    return f"R-{highest + 1:02d}"


def _prune_empty_dir(path: Path) -> None:
    """尽力删除空目录（`requirements/.tmp/`）；非空/被占用时静默保留。"""
    try:
        path.rmdir()
    except OSError:
        pass


def bootstrap_defect(root: Path, slug: str, related: str, report_text: str,
                     stage: str, kind: str = "缺陷", *, dry_run: bool = False,
                     source_mode: str = "staged",
                     report_appendix: str = "") -> Path:
    if kind not in CHANGE_TYPES:
        raise BackflowError(f"非法变更类型：{kind!r}", cause="bug_backflow_missing")
    target, _item = _related_target(root, related)
    layout = load_layout(root)
    requirements = layout.assets_root / "requirements"
    if requirements.is_symlink():
        raise BackflowError("requirements 不得经 symlink 改道", cause="bug_backflow_invalid")
    node_id, dest_parent, target_base = _increment_destination(root, slug, target, kind)
    if resolve_defect_root(root, slug) is not None:
        raise BackflowError(f"落点已存在：{slug}", cause="bug_backflow_invalid")
    destination = dest_parent / node_id
    if destination.exists() or destination.is_symlink():
        raise BackflowError(f"落点已存在：{slug}", cause="bug_backflow_invalid")
    if dry_run:
        return destination
    baseline = read_requirement_fields(target_base).get("状态") or ""
    baseline_line = f"**基线需求状态**：{baseline}\n"
    report_rel = REPORT_PATHS[kind]
    if kind == "需求变更":
        new_item = _next_lineage_item_id(target_base)
        item_rows = (f"| {new_item} | {report_rel} §2 | 关联需求 | "
                     f"引用 {related}（正文唯一住址） |\n")
        items_tail = "\n条目总数：1\n"
    else:
        item_rows = ""
        items_tail = "\n条目总数：0（缺陷复用既有行为条款）\n"
    dest_parent.mkdir(parents=True, exist_ok=True)
    # 临时目录放 requirements/.tmp（同卷可 rename；崩溃残留不污染 changes/、bugs/）。
    tmp_root = requirements / ".tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=f"{node_id}.", dir=str(tmp_root)))
    try:
        (temp / "work").mkdir()
        requirement = (
            f"# {kind} {node_id}\n\n"
            f"**类型**：{kind}\n"
            f"**关联需求**：{related}\n"
            f"{baseline_line}"
            "**状态**：候选\n\n"
            f"> 审计台账：`record.json`；证据正文唯一住址：`{report_rel}`。\n"
        )
        items = (
            "# 落点条目表\n\n"
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{item_rows}"
            f"{items_tail}"
        )
        report = report_text.rstrip() + "\n"
        if report_appendix.strip():
            report += "\n" + report_appendix.strip("\n") + "\n"
        (temp / REQUIREMENT_DOC_FILE).write_text(requirement, encoding="utf-8", newline="\n")
        (temp / REQUIREMENT_ROOT_ITEMS_FILE).write_text(items, encoding="utf-8", newline="\n")
        (temp / report_rel).write_text(report, encoding="utf-8", newline="\n")
        record = new_record(node_id, related, stage, sha256_bytes(report.encode("utf-8")),
                            report_path=report_rel, source_mode=source_mode)
        findings = validate_record(record, root=root if source_mode == "solution" else None)
        if findings:
            raise BackflowError("；".join(findings), cause="bug_backflow_invalid")
        atomic_write_bytes(temp / RECORD_FILE,
                           json.dumps(record, ensure_ascii=False, indent=2,
                                      sort_keys=True).encode("utf-8") + b"\n")
        if destination.exists() or destination.is_symlink():
            raise BackflowError(f"落点已存在：{slug}", cause="bug_backflow_invalid")
        os.rename(temp, destination)
        return destination
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    finally:
        # 成功（rename 后 temp 已不在）与异常（rmtree 后）都清掉空的 `.tmp/`；
        # SIGKILL 无法执行 finally，残留由 validate_bug_ledger 排除 `.tmp/` 兜底。
        _prune_empty_dir(tmp_root)


def _diff_spec_for_source(mode: str, base: str | None, head: str | None = None) -> tuple[str, str | None]:
    """统一判定 diff 源（staged vs range），兼容 `mode='solution'`（RFC-20261228-02）。"""
    if mode == "staged":
        return "staged", None
    if mode == "solution":
        if (head == "WORKTREE" or head is None) and (base in (None, "HEAD")):
            return "staged", None
        return "range", base
    return "range", base


def _solution_doc_entry_allowed(root: Path, req_root: Path | None, rel: str) -> bool:
    if req_root is None:
        req_root = Path(root)
    candidate, err = is_allowed_document_path(root, req_root, rel)
    return err is None and candidate is not None


def _validate_tree_root(root: Path, raw: object, *, cause: str = "environment") -> str:
    from _support import review_scope_core as scope_core
    if not isinstance(raw, str):
        raise BackflowError(f"树根非法：{raw!r}", cause=cause)
    if "\\" in raw:
        raise BackflowError(f"树根不接受反斜杠：{raw!r}", cause=cause)
    try:
        tr = scope_core.normalize_tree_root(root, raw)
    except scope_core.ScopeError as exc:
        raise BackflowError(str(exc), cause=cause) from exc
    bad_seg = tr != "." and any(
        part in ("", ".", "..") or any(ch.isspace() for ch in part)
        for part in tr.split("/")
    )
    if not SCOPE_TREE_ROOT_RE.fullmatch(tr) or bad_seg:
        raise BackflowError(f"树根非法：{raw!r}", cause=cause)
    return tr


def _validate_tree_rel(tree_root: Path, tree_rel: str, *, cause: str = "bug_backflow_invalid") -> Path:
    if (not isinstance(tree_rel, str) or not tree_rel
            or tree_rel.startswith("/") or tree_rel.endswith("/")
            or "\\" in tree_rel
            or any(part in ("", ".", "..") for part in tree_rel.split("/"))):
        raise BackflowError(f"树内路径非法：{tree_rel!r}", cause=cause)
    base = tree_root.resolve()
    raw_path = tree_root / tree_rel
    # 检查所有已存在的中间目录与目标本身不经 symlink 逃逸树根（含删除项父路径）。
    cur = tree_root
    for part in tree_rel.split("/")[:-1]:
        cur = cur / part
        if cur.is_symlink() and not cur.resolve().is_relative_to(base):
            raise BackflowError(f"路径中间目录经 symlink 逃逸树根：{tree_rel}", cause=cause)
    try:
        resolved = raw_path.resolve()
    except (OSError, RuntimeError) as exc:
        raise BackflowError(f"路径无法解析：{tree_rel}：{exc}", cause=cause) from exc
    if not resolved.is_relative_to(base):
        raise BackflowError(f"路径逃逸树根：{tree_rel}", cause=cause)
    return raw_path


def _assert_safe_diff_base(diff_base: str | None) -> str:
    if not diff_base:
        raise BackflowError("range 模式缺 base..head", cause="bug_backflow_missing")
    if diff_base.startswith("-"):
        raise BackflowError(f"range 基线非法（不得以 '-' 开头）：{diff_base!r}",
                            cause="bug_backflow_invalid")
    return diff_base


def _object_format_abbrev(repo_root: Path) -> int:
    object_format = _git(repo_root, "rev-parse", "--show-object-format").strip()
    return 64 if object_format == "sha256" else 40


def resolve_backflow_trees(root: Path, explicit: Sequence[str] | None = None, *,
                           prior_scope: dict | None = None,
                           record: dict | None = None,
                           paths: list[str] | None = None) -> list[str]:
    """树集合单源解析：显式 `--tree` ＞ `atlas.solution.yaml` ＞ `prior_scope` ＞ `record.source.trees` ＞ `.`。"""
    from _support import review_scope_core as scope_core
    root = Path(root).resolve()
    norm_explicit: list[str] | None = None
    if explicit is not None:
        norm_explicit = [_validate_tree_root(root, raw, cause="environment") for raw in explicit]
    rec_trees = (record.get("source") or {}).get("trees") if isinstance(record, dict) else None
    effective_prior = prior_scope
    if (not scope_core._infer_prior_roots(prior_scope)
            and isinstance(rec_trees, list) and rec_trees):
        effective_prior = {"trees": rec_trees}
    try:
        resolved = scope_core.resolve_review_trees(
            root, norm_explicit, prior_scope=effective_prior, paths=paths)
    except scope_core.ScopeError as exc:
        raise BackflowError(str(exc), cause="environment") from exc
    return [_validate_tree_root(root, tr, cause="environment") for tr in resolved]


def pin_backflow_trees(root: Path, tree_roots: Sequence[str | dict], *,
                       mode: str, base: str | None) -> list[dict] | None:
    """将树根集归一化并钉住；仅归一化后严格等于 `["."]` 返回 `None`（保持单树字节不变）。"""
    from _support import review_scope_core as scope_core
    root = Path(root).resolve()
    seen: set[str] = {"."}
    for raw in tree_roots or []:
        value = raw.get("root") if isinstance(raw, dict) else raw
        seen.add(_validate_tree_root(root, value, cause="environment"))
    normalized = ["."] + sorted(item for item in seen if item != ".")
    if normalized == ["."]:
        return None
    try:
        if mode == "staged":
            scope_core.validate_scope_trees(
                root, [{"root": r, "hash_source": "index"} for r in normalized])
            for r in normalized:
                if _object_format_abbrev(scope_core.tree_abs(root, r)) != 40:
                    raise BackflowError(
                        f"多树 staged 回推暂仅支持 SHA-1 对象格式仓（{r} 为 sha256）",
                        cause="environment")
            return scope_core.pin_trees(
                root, normalized, base="HEAD", head="INDEX", hash_source="index")
        if mode == "range":
            safe_base = _assert_safe_diff_base(base)
            specs = [{"root": r, "hash_source": "commit"} for r in normalized]
            scope_core.validate_scope_trees(root, specs)
            return [{"root": r, "hash_source": "commit", "base": safe_base, "head": ""}
                    for r in normalized]
    except scope_core.ScopeError as exc:
        raise BackflowError(str(exc), cause="environment") from exc
    raise BackflowError(f"不支持的多树模式：{mode!r}", cause="bug_backflow_invalid")


def _tree_projection(trees: list[dict]) -> list[dict]:
    return [{"root": t.get("root"), "hash_source": t.get("hash_source"),
             "base": "" if t.get("base") is None else t.get("base"),
             "head": "" if t.get("head") is None else t.get("head")}
            for t in trees]


def _raw_entries(root: Path, mode: str, base: str | None,
                 trees: list[dict] | None = None, *,
                 head: str | None = None) -> list[dict]:
    diff_kind, diff_base = _diff_spec_for_source(mode, base, head)
    if trees and len(trees) > 1:
        return _raw_entries_trees(root, diff_kind, diff_base, trees)
    abbrev = _object_format_abbrev(root)
    if diff_kind == "staged":
        args = ["diff", "--cached", "--raw", "-z", "--no-renames", f"--abbrev={abbrev}"]
    else:
        safe_base = _assert_safe_diff_base(diff_base)
        args = ["diff", "--raw", "-z", "--no-renames", f"--abbrev={abbrev}", safe_base]
    raw = _git_bytes(root, *args)
    parts = raw.split(b"\0")
    entries: list[dict] = []
    index = 0
    while index < len(parts):
        header = parts[index].decode("ascii", errors="replace")
        index += 1
        if not header:
            continue
        if index >= len(parts):
            raise BackflowError("git raw diff 缺路径", cause="bug_backflow_invalid")
        path = parts[index].decode("utf-8", errors="surrogateescape")
        index += 1
        match = re.match(r"^:(\d{6}) (\d{6}) ([0-9a-f]+) ([0-9a-f]+) ([A-Z])$", header)
        if not match:
            raise BackflowError(f"无法解析 git raw diff：{header}", cause="bug_backflow_invalid")
        old_mode, new_mode, old_oid, new_oid, status = match.groups()
        if old_mode == "120000" or new_mode == "120000":
            obj_type = "symlink"
        elif old_mode == "160000" or new_mode == "160000":
            obj_type = "commit"
        elif status == "T":
            obj_type = "unknown"
        else:
            obj_type = "blob"
        entries.append({
            "path": path, "old_oid": old_oid, "new_oid": new_oid,
            "old_mode": old_mode, "new_mode": new_mode, "obj_type": obj_type,
            "status": status,
        })
    return entries


def _under_prefix(path: str, prefix: str) -> bool:
    clean = prefix.rstrip("/")
    return bool(clean) and (path == clean or path.startswith(clean + "/"))


def _excluded_implementation(path: str, exclude_prefixes: tuple[str, ...]) -> bool:
    return any(_under_prefix(path, prefix) for prefix in exclude_prefixes)


def _prefix_hit(path: str, prefixes: tuple[str, ...] | list[str]) -> bool:
    return any(_under_prefix(path, p) for p in prefixes)


def fingerprint_excludes(root: Path, req_root: Path) -> tuple[str, ...]:
    try:
        req_rel = Path(req_root).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        req_rel = ""
    return tuple(prefix for prefix in (*PROCESS_ARTIFACT_PREFIXES, req_rel) if prefix)


def lineage_base_doc_excludes(root: Path, req_root: Path, *, mode: str = "staged") -> set[str]:
    """变更/缺陷子节点回推排除 lineage base 的 requirement.md / items.md（精确文件集，#169/#172①）。

    base 重写稿由 `verify_change_merged_into_base` 单独核验，且仍受 v4 `review_scope` 覆盖；
    `mode == "solution"` 或独立需求（base == req_root）返回空集。
    """
    if mode == "solution":
        return set()
    try:
        root_res = Path(root).resolve()
        req_res = Path(req_root).resolve()
        base_dir = requirement_lineage_base(req_res)
        if base_dir == req_res:
            return set()
        base_rel = base_dir.relative_to(root_res).as_posix()
    except (LayoutError, PlanError, OSError, ValueError):
        return set()
    return {
        f"{base_rel}/{REQUIREMENT_DOC_FILE}",
        f"{base_rel}/{REQUIREMENT_ROOT_ITEMS_FILE}",
    }


def _derived_index_rel(root: Path) -> str | None:
    try:
        root_res = Path(root).resolve()
        return (load_layout(root_res).assets_root / "requirements" / REQUIREMENTS_INDEX_FILE) \
            .relative_to(root_res).as_posix()
    except (LayoutError, OSError, ValueError):
        return None


def other_increment_doc_excludes(root: Path, req_root: Path, paths: list[str]) -> set[str]:
    """结构性排除非本节点增量落点、子节点 `<base>/work/**`、其它顶层 base 权威元数据与派生导航 `_index.md`（#168/#177/#178/#190）。

    独立于 `task.paths` 与 `load_tasks`；绝不排除 `product/facts/**`、`.atlas/spec/**` 或其它顶层 base 的 `work/**`
    （守 M388a/M388b/M431/C_H1/M440/M444/M482）。
    """
    if not paths:
        return set()
    try:
        root_res = Path(root).resolve()
        req_res = Path(req_root).resolve()
        req_base_rel = load_layout(root_res).assets_root.relative_to(root_res).as_posix() + "/requirements"
    except (LayoutError, PlanError, OSError, ValueError):
        return set()
    derived_index_rel = f"{req_base_rel}/{REQUIREMENTS_INDEX_FILE}"
    try:
        base_dir = requirement_lineage_base(req_res)
        own_base_work_prefix = (
            base_dir.relative_to(root_res).as_posix() + "/work/"
            if base_dir != req_res else None
        )
    except (LayoutError, PlanError, OSError, ValueError):
        own_base_work_prefix = None
    containers = "|".join(re.escape(c) for c in INCREMENT_CONTAINERS)
    inc_pattern = re.compile(rf"^{re.escape(req_base_rel)}/[^/]+/(?:{containers})/[^/]+(?:/|$)")
    meta_files = "|".join(
        re.escape(name) for name in (REQUIREMENT_DOC_FILE, REQUIREMENT_ROOT_ITEMS_FILE, RECORD_FILE))
    top_meta_pattern = re.compile(rf"^{re.escape(req_base_rel)}/(?P<slug>[^/]+)/(?:{meta_files})$")
    excluded: set[str] = set()
    for raw in paths:
        norm = str(raw).replace("\\", "/")
        if norm == derived_index_rel:
            excluded.add(raw)
            continue
        if own_base_work_prefix and norm.startswith(own_base_work_prefix):
            excluded.add(raw)
            continue
        meta_match = top_meta_pattern.match(norm)
        if meta_match:
            slug = meta_match.group("slug")
            if slug != "archive":
                try:
                    node_dir = (root_res / req_base_rel / slug).resolve()
                except (OSError, ValueError):
                    continue
                if node_dir != req_res:
                    excluded.add(raw)
            continue
        match = inc_pattern.match(norm)
        if not match:
            continue
        node_rel = match.group(0).rstrip("/")
        if node_rel.split("/")[-2] == "archive":
            continue
        try:
            node_dir = (root_res / node_rel).resolve()
        except (OSError, ValueError):
            continue
        if node_dir != req_res:
            excluded.add(raw)
    return excluded


def ownership_exclusion(root: Path, req_root: Path, staged_paths: list[str]) -> set[str]:
    """其它活跃卡独占声明的暂存路径（RFC-20261229-01 子案 B）。

    逐文件口径：命中任一**其它活跃卡**的 `paths` 且未命中**本节点卡**的 `paths` 才出视野。
    本节点无活跃卡、或本卡未声明 `paths` ⇒ 不过滤（视野保持全集）；本卡与其它卡同时
    命中的路径留在本节点视野；卡面 / 布局读不出来 ⇒ 不过滤。
    """
    try:
        logical = logical_requirement_root_ref(root, req_root)
        own: set[str] = set()
        others: list[str] = []
        for task in load_tasks(root / ".atlas" / "tasks"):
            patterns = [p for p in (task.get("paths") or []) if isinstance(p, str) and p.strip()]
            owner = str(task.get("requirement_root") or "")
            try:
                owner = logical_requirement_root_ref(root, root / owner) if owner else ""
            except (LayoutError, PlanError, OSError, ValueError):
                pass
            if owner == logical:
                own.update(patterns)
            else:
                others.extend(patterns)
        if not own:
            return set()
    except (LayoutError, PlanError, OSError, ValueError):
        return set()
    return {path for path in staged_paths
            if any(hit_path(path, glob) for glob in others)
            and not any(hit_path(path, glob) for glob in own)}


def owned_source_snapshot(root: Path, req_root: Path, mode: str, base: str | None,
                          artifact_paths: set[str], *, trees: list[dict] | None = None,
                          exclude_prefixes: tuple[str, ...] | None = None,
                          head: str | None = None,
                          base_doc_excludes: set[str] | None = None) -> tuple[dict, set[str]]:
    """按卡归属收窄的实现快照：返回 (快照, 出视野的其它卡路径)。

    排除集在 `source_snapshot` 的非 blob 拒绝之前生效——其它卡暂存的 symlink /
    子模块不炸本节点回推。solution 模式只看方案层文档，不涉及归属，原样透传。
    """
    if mode == "solution":
        return source_snapshot(root, mode, base, artifact_paths, trees=trees,
                               exclude_prefixes=exclude_prefixes, head=head,
                               req_root=req_root), set()
    excluded = tuple(exclude_prefixes or ())
    probe = _raw_entries(root, mode, base, trees, head=head)
    staged = [entry["path"] for entry in probe
              if entry["path"] not in artifact_paths
              and not _excluded_implementation(entry["path"], excluded)]
    structural_excluded = other_increment_doc_excludes(root, req_root, staged)
    # 派生导航 _index.md 仅在 obj_type == "blob" 时排除；symlink/gitlink/类型变更仍须拒止（M482）。
    derived_index_rel = _derived_index_rel(root)
    if derived_index_rel and derived_index_rel in structural_excluded:
        probe_by_path = {entry["path"]: entry for entry in probe}
        index_entry = probe_by_path.get(derived_index_rel)
        if index_entry is not None and index_entry.get("obj_type") != "blob":
            structural_excluded.discard(derived_index_rel)
    base_excluded = (lineage_base_doc_excludes(root, req_root, mode=mode)
                     if base_doc_excludes is None else set(base_doc_excludes))
    remaining = [p for p in staged if p not in structural_excluded and p not in base_excluded]
    ownership_excluded = ownership_exclusion(root, req_root, remaining)
    snapshot = source_snapshot(
        root, mode, base,
        set(artifact_paths) | ownership_excluded | structural_excluded | base_excluded,
        trees=trees, exclude_prefixes=excluded, head=head)
    return snapshot, ownership_excluded


def source_equivalent(record_source: dict, snapshot: dict,
                      exclude_prefixes: tuple[str, ...], *,
                      ownership_excluded: set[str] | None = None,
                      base_doc_excludes: set[str] | None = None,
                      structural_excluded: set[str] | None = None) -> bool:
    if any(record_source.get(key) != snapshot.get(key) for key in ("mode", "base", "head")):
        return False
    if record_source.get("mode") == "solution":
        return record_source.get("sha256") == snapshot.get("sha256")
    if record_source.get("trees") != snapshot.get("trees"):
        return False

    def identity(items: object) -> list[tuple[str, ...]]:
        if not isinstance(items, list):
            return []
        return sorted(
            tuple(str(item.get(key, "")) for key in
                  ("path", "tree", "old_oid", "new_oid", "old_mode", "new_mode", "obj_type"))
            for item in items if isinstance(item, dict)
        )

    extra_out = (ownership_excluded or set()) | (base_doc_excludes or set()) | (structural_excluded or set())
    recorded = [item for item in record_source.get("implementation_files", [])
                if isinstance(item, dict)
                and str(item.get("path", "")) not in extra_out
                and not _excluded_implementation(str(item.get("path", "")), exclude_prefixes)]
    return identity(recorded) == identity(snapshot.get("implementation_files", []))


def _raw_entries_trees(root: Path, mode: str, base: str | None,
                       trees: list[dict], abbrev: int | None = None) -> list[dict]:
    from _support import review_scope_core as scope_core
    norm_trees: list[dict] = []
    for tree in trees:
        tr = _validate_tree_root(root, tree.get("root"), cause="environment")
        norm_trees.append({**tree, "root": tr})
    try:
        scope_core.validate_scope_trees(root, norm_trees)
    except scope_core.ScopeError as exc:
        raise BackflowError(str(exc), cause="environment") from exc
    nested_map = scope_core.tree_excluded_prefixes(norm_trees)
    entries: list[dict] = []
    for tree in norm_trees:
        tr = tree["root"]
        tree_root = scope_core.tree_abs(root, tr)
        tree_abbrev = abbrev if abbrev is not None else _object_format_abbrev(tree_root)
        tree_base = tree.get("base") or base
        if mode == "staged":
            args = ["diff", "--cached", "--raw", "-z", "--no-renames", f"--abbrev={tree_abbrev}"]
        else:
            safe_base = _assert_safe_diff_base(str(tree_base) if tree_base else None)
            args = ["diff", "--raw", "-z", "--no-renames", f"--abbrev={tree_abbrev}", safe_base]
        raw = _git_bytes(tree_root, *args)
        parts = raw.split(b"\0")
        nested = nested_map.get(tr, [])
        index = 0
        while index < len(parts):
            header = parts[index].decode("ascii", errors="replace")
            index += 1
            if not header:
                continue
            if index >= len(parts):
                raise BackflowError("git raw diff 缺路径", cause="bug_backflow_invalid")
            rel = parts[index].decode("utf-8", "surrogateescape").replace("\\", "/")
            index += 1
            if _prefix_hit(rel, nested):
                continue
            match = re.match(r"^:(\d{6}) (\d{6}) ([0-9a-f]+) ([0-9a-f]+) ([A-Z])$", header)
            if not match:
                raise BackflowError(f"无法解析 git raw diff：{header}", cause="bug_backflow_invalid")
            old_mode, new_mode, old_oid, new_oid, status = match.groups()
            if old_mode == "120000" or new_mode == "120000":
                obj_type = "symlink"
            elif old_mode == "160000" or new_mode == "160000":
                obj_type = "commit"
            elif status == "T":
                obj_type = "unknown"
            else:
                obj_type = "blob"
            entries.append({
                "path": f"{tr}/{rel}" if tr != "." else rel,
                "tree": tr,
                "old_oid": old_oid, "new_oid": new_oid,
                "old_mode": old_mode, "new_mode": new_mode, "obj_type": obj_type,
                "status": status,
            })
    return entries


def source_snapshot(root: Path, mode: str, base: str | None,
                    artifact_paths: set[str], *, trees: list[dict] | None = None,
                    exclude_prefixes: tuple[str, ...] | list[str] | None = None,
                    head: str | None = None,
                    req_root: Path | None = None) -> dict:
    excluded = tuple(exclude_prefixes or ())
    diff_kind, diff_base = _diff_spec_for_source(mode, base, head)
    entries = [entry for entry in _raw_entries(root, mode, base, trees, head=head)
               if not _prefix_hit(entry["path"], excluded)]
    if mode == "solution":
        # 先按方案层允许文档路径白名单过滤，再检查非 blob；solution_files 仅作内存哈希输入不落盘。
        allowed_entries = [
            entry for entry in entries
            if entry["path"] not in artifact_paths
            and _solution_doc_entry_allowed(root, req_root, entry["path"])
        ]
        unsupported = [e["path"] for e in allowed_entries if e["obj_type"] != "blob"]
        if unsupported:
            raise BackflowError(
                "不支持的非 blob 方案层变更：" + "、".join(unsupported),
                cause="bug_backflow_unsupported_object_type")
        solution_files = sorted(
            ({k: entry[k] for k in ("path", "old_oid", "new_oid", "old_mode", "new_mode", "obj_type")}
             for entry in allowed_entries),
            key=lambda item: item["path"],
        )
        base_value = "HEAD" if diff_kind == "staged" else (diff_base or "HEAD")
        head_value = "WORKTREE" if diff_kind == "staged" else (diff_base or "HEAD")
        hash_payload = {"mode": "solution", "base": base_value, "head": head_value,
                        "solution_files": solution_files}
        payload = {"mode": "solution", "base": base_value, "head": head_value,
                   "implementation_files": []}
        return {**payload, "sha256": sha256_bytes(canonical_bytes(hash_payload))}
    unsupported = [e["path"] for e in entries
                   if e["path"] not in artifact_paths and e["obj_type"] != "blob"]
    if unsupported:
        raise BackflowError(
            "不支持的非 blob 实现变更：" + "、".join(unsupported),
            cause="bug_backflow_unsupported_object_type")
    multi_tree = bool(trees and len(trees) > 1)
    files = []
    for entry in entries:
        if entry["path"] in artifact_paths:
            continue
        item = {k: entry[k] for k in (
            "path", "old_oid", "new_oid", "old_mode", "new_mode", "obj_type")}
        if multi_tree and entry.get("tree"):
            item["tree"] = entry["tree"]
        files.append(item)
    files.sort(key=lambda item: item["path"])
    head_out = "WORKTREE" if mode == "staged" else (base or "")
    base_value = "HEAD" if mode == "staged" else (base or "")
    payload = {"mode": mode, "base": base_value, "head": head_out,
               "implementation_files": files}
    if multi_tree:
        assert trees is not None
        payload["trees"] = _tree_projection(trees)
    return {**payload, "sha256": sha256_bytes(canonical_bytes(payload))}


def _all_changed_paths(root: Path, mode: str, base: str | None) -> list[str]:
    return [entry["path"] for entry in _raw_entries(root, mode, base)]


def staged_paths(root: Path, trees: Sequence[str | dict] | None = None) -> set[str]:
    if trees:
        seen: set[str] = {"."}
        for raw in trees:
            value = raw.get("root") if isinstance(raw, dict) else raw
            seen.add(_validate_tree_root(root, value, cause="environment"))
        ordered = ["."] + sorted(item for item in seen if item != ".")
        if len(ordered) > 1:
            from _support import change_set
            return set(change_set.staged_files(root, [{"root": tr} for tr in ordered]))
    raw = _git_bytes(root, "diff", "--cached", "--name-only", "-z", "--no-renames")
    return {p.decode("utf-8", errors="surrogateescape") for p in raw.split(b"\0") if p}


def _index_worktree_state(root: Path, rel: str) -> str:
    """比较 index 与工作树的 Git 对象 ID（防 Windows core.autocrlf 下 CRLF 误报）。"""
    try:
        index = subprocess.run(["git", "rev-parse", "--verify", "-q", f":{rel}"],
                               cwd=str(root), capture_output=True, text=True, timeout=60)
        if index.returncode != 0:
            return "missing_index"
        worktree = subprocess.run(["git", "hash-object", f"--path={rel}", "--", rel],
                                  cwd=str(root), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "error"
    if worktree.returncode != 0:
        return "error"
    return "match" if index.stdout.strip() == worktree.stdout.strip() else "mismatch"


def index_worktree_findings(root: Path, source: dict, artifact_paths: set[str]) -> list[str]:
    from _support import review_scope_core as scope_core
    findings: list[str] = []
    trees = source.get("trees")
    multi_trees: list[dict] | None = None
    if isinstance(trees, list) and trees:
        multi_trees = [
            {**t, "root": _validate_tree_root(root, t.get("root"), cause="bug_backflow_invalid")}
            for t in trees if isinstance(t, dict)
        ]
        try:
            scope_core.validate_scope_trees(root, multi_trees)
        except scope_core.ScopeError as exc:
            raise BackflowError(str(exc), cause="bug_backflow_invalid") from exc
    for item in source.get("implementation_files", []):
        rel = item["path"]
        if multi_trees:
            try:
                tr, tree_rel = scope_core.split_tree_path(rel, multi_trees)
            except scope_core.ScopeError as exc:
                raise BackflowError(str(exc), cause="bug_backflow_invalid") from exc
            if item.get("tree") is not None and item.get("tree") != tr:
                raise BackflowError(
                    f"实现路径树归属不一致：{rel}（tree={item.get('tree')!r} != {tr!r}）",
                    cause="bug_backflow_invalid")
            tree_root = scope_core.tree_abs(root, tr)
            path = _validate_tree_rel(tree_root, tree_rel, cause="bug_backflow_invalid")
        else:
            tree_root = Path(root)
            tree_rel = rel
            path = Path(root) / rel
        if item["new_oid"] == "0" * len(item["new_oid"]):
            if path.exists() or path.is_symlink():
                findings.append(f"删除路径仍在工作树：{rel}")
            continue
        if not path.is_file() or path.is_symlink():
            findings.append(f"实现路径不是普通工作树文件：{rel}")
            continue
        state = _index_worktree_state(tree_root, tree_rel)
        if state == "missing_index":
            findings.append(f"无法读取 index blob：{rel}")
        elif state == "mismatch":
            findings.append(f"index/worktree 不一致：{rel}")
        elif state == "error":
            try:
                index_bytes = _git_bytes(tree_root, "show", f":{tree_rel}")
            except BackflowError:
                findings.append(f"无法读取 index blob：{rel}")
                continue
            if index_bytes != path.read_bytes():
                findings.append(f"index/worktree 不一致：{rel}")
    for rel in sorted(artifact_paths):
        path = Path(root) / rel
        if not path.is_file() or path.is_symlink():
            findings.append(f"回推产物不是普通工作树文件：{rel}")
            continue
        state = _index_worktree_state(root, rel)
        if state == "missing_index":
            findings.append(f"回推产物未暂存：{rel}")
        elif state == "mismatch":
            findings.append(f"回推产物 index/worktree 不一致：{rel}")
        elif state == "error":
            try:
                if _git_bytes(root, "show", f":{rel}") != path.read_bytes():
                    findings.append(f"回推产物 index/worktree 不一致：{rel}")
            except BackflowError:
                findings.append(f"回推产物未暂存：{rel}")
    return findings


def _diff_chunks(root: Path, mode: str, base: str | None,
                 implementation_paths: list[str], *,
                 trees: list[dict] | None = None) -> list[tuple[str, str]]:
    from _support import review_scope_core as scope_core
    diff_kind, diff_base = _diff_spec_for_source(mode, base)
    multi_trees: list[dict] | None = None
    if isinstance(trees, list) and len(trees) > 1:
        multi_trees = [
            {**t, "root": _validate_tree_root(root, t.get("root"), cause="bug_backflow_invalid")}
            for t in trees if isinstance(t, dict)
        ]
        try:
            scope_core.validate_scope_trees(root, multi_trees)
        except scope_core.ScopeError as exc:
            raise BackflowError(str(exc), cause="bug_backflow_invalid") from exc
    chunks: list[tuple[str, str]] = []
    for rel in implementation_paths:
        if multi_trees:
            try:
                tr, tree_rel = scope_core.split_tree_path(rel, multi_trees)
            except scope_core.ScopeError as exc:
                raise BackflowError(str(exc), cause="bug_backflow_invalid") from exc
            tree_root = scope_core.tree_abs(root, tr)
            _validate_tree_rel(tree_root, tree_rel, cause="bug_backflow_invalid")
            tree_spec = next((t for t in multi_trees if t["root"] == tr), None)
            effective_base = (tree_spec.get("base") if tree_spec else None) or diff_base
        else:
            tree_root = Path(root)
            tree_rel = rel
            effective_base = diff_base
        if diff_kind == "staged":
            args = ["-c", "core.quotepath=false", "diff", "--cached", "-U0", "--no-renames", "--", tree_rel]
        else:
            safe_base = _assert_safe_diff_base(str(effective_base) if effective_base else None)
            args = ["-c", "core.quotepath=false", "diff", "-U0", "--no-renames", safe_base, "--", tree_rel]
        chunks.append((rel, _git(tree_root, *args)))
    return chunks


def _rewrite_diff_headers(rel: str, text: str) -> str:
    quoted = any(ch in rel for ch in (' ', '\t', '"', '\\'))
    a_ref = f'"a/{rel}"' if quoted else f"a/{rel}"
    b_ref = f'"b/{rel}"' if quoted else f"b/{rel}"
    in_hunk = False
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        if not in_hunk:
            if line.startswith(("@@ ", "Binary files ", "GIT binary patch")):
                in_hunk = True
            elif line.startswith("diff --git "):
                ending = "\n" if line.endswith("\n") else ""
                out.append(f"diff --git {a_ref} {b_ref}{ending}")
                continue
            elif line.startswith(("--- a/", '--- "a/')):
                ending = "\n" if line.endswith("\n") else ""
                out.append(f"--- {a_ref}{ending}")
                continue
            elif line.startswith(("+++ b/", '+++ "b/')):
                ending = "\n" if line.endswith("\n") else ""
                out.append(f"+++ {b_ref}{ending}")
                continue
        out.append(line)
    return "".join(out)


def _diff_text(root: Path, mode: str, base: str | None,
               implementation_paths: list[str], *,
               trees: list[dict] | None = None) -> str:
    chunks = _diff_chunks(root, mode, base, implementation_paths, trees=trees)
    if not (isinstance(trees, list) and len(trees) > 1):
        return "".join(chunk for _rel, chunk in chunks)
    from _support import review_scope_core as scope_core
    parts: list[str] = []
    for rel, chunk in chunks:
        tr, _tree_rel = scope_core.split_tree_path(rel, trees)
        parts.append(_rewrite_diff_headers(rel, chunk) if tr != "." else chunk)
    return "".join(parts)


def _is_noisy_weak_value(value: str) -> bool:
    """弱 token field_value 去噪：排除纯数字、单字符、无字母数字与复合字面量截断片段。"""
    if len(value) < 2:
        return True
    if value[0] in "{[" or value.isdigit():
        return True
    return not any(ch.isalnum() for ch in value)


def _in_tag_span(tag_spans: list[tuple[int, int]], start: int, end: int) -> bool:
    return any(ts <= start and end <= te for ts, te in tag_spans)


def _token_pattern(token: str) -> re.Pattern[str]:
    """统一词边界匹配：`_occurrences` 与 `_apply_transaction` 共用同一口径（#163）。"""
    return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(token)}(?![A-Za-z0-9_-])")


def _identifiers(text: str, *, added: bool,
                 current_file: str | None = None) -> dict[str, dict[str, list[tuple[str, str]]]]:
    found: dict[str, dict[str, list[tuple[str, str]]]] = {kind: {} for kind, _ in IDENTIFIER_RES}
    active_file = current_file or ""
    track_header = current_file is None
    for line in text.splitlines():
        if track_header:
            header = DIFF_HEADER_RE.match(line)
            if header:
                active_file = header.group(1)
                continue
        if added:
            if not line.startswith("+") or line.startswith("+++"):
                continue
            line = line[1:]
        else:
            if not line.startswith("-") or line.startswith("---"):
                continue
            line = line[1:]
        tag_spans = [m.span() for m in _TAG_SPAN_RE.finditer(line)]
        is_markdown = Path(active_file).suffix.lower() in MARKDOWN_DOC_SUFFIXES
        for kind, regex in IDENTIFIER_RES:
            if is_markdown and kind in ("api", "ac"):
                continue
            is_weak = kind not in HARD_IDENTIFIER_KINDS
            for match in regex.finditer(line):
                if is_weak and tag_spans and _in_tag_span(tag_spans, match.start(), match.end()):
                    continue
                if kind == "field_value":
                    value = match.group(1)
                    if value is None:
                        value = match.group(2)
                    if value is None:
                        value = match.group(3)
                    if value is None or _is_noisy_weak_value(value):
                        continue
                else:
                    value = match.group(1) if match.lastindex else match.group(0)
                found[kind].setdefault(value, []).append((active_file, line.strip()))
    return found


def _doc_files(root: Path, req_root: Path, specs: list[dict]) -> list[Path]:
    layout = load_layout(root)
    paths = [Path(req_root) / REQUIREMENT_DOC_FILE, Path(req_root) / REQUIREMENT_ROOT_ITEMS_FILE]
    paths.extend(sorted(layout.prd_dir.rglob("*.md")))
    paths.extend(sorted(layout.e2e_dir.rglob("*.md")))
    if is_federated_solution_root(root):
        paths.append(Path(root) / "atlas.solution.yaml")
    paths.extend(Path(root) / spec["rel"] for spec in specs)
    return [path for path in dict.fromkeys(paths) if path.is_file() and not path.is_symlink()]


def _occurrences(path: Path, token: str) -> list[int]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    pattern = _token_pattern(token)
    return [index for index, line in enumerate(lines, 1) if pattern.search(line)]


def _stable_id(prefix: str, *values: str) -> str:
    raw = "\0".join(values).encode("utf-8")
    return f"{prefix}-{hashlib.sha256(raw).hexdigest()[:12]}"


def merge_conflicts(previous: list[dict], current: list[dict], *, same: bool,
                    allow_obsolete: bool) -> list[dict]:
    """旧 `conflicts` 与本轮产出合并（RFC-20261223-05 §2.2 + RFC-20261229-01 子案 C）。

    - 同 ID 且旧为 `resolved`、源未变、本轮为 `open` ⇒ 保留既有签字；
    - `allow_obsolete`（仅无决策文件的分析跑）：旧 `open` 本轮未再产出 ⇒ 置 `obsolete`
      留痕。带决策文件的跑**不转**——那一跑的分析快照排除了签字目标文档
      （`analysis_artifacts |= decision_paths`），「本轮没出现」不等于「已失效」；
    - 本轮重新出现的条目覆盖回 `open`（旧状态非 `resolved` 不走保留分支）。
    """
    merged = {item.get("id"): dict(item) for item in (previous or []) if isinstance(item, dict)}
    current_ids = set()
    for item in current or []:
        current_ids.add(item["id"])
        prior = merged.get(item["id"])
        if (prior and prior.get("status") == "resolved" and same
                and item.get("status") == "open"):
            continue
        merged[item["id"]] = dict(item)
    if allow_obsolete:
        for item in merged.values():
            if item.get("status") == "open" and item.get("id") not in current_ids:
                item["status"] = "obsolete"
    return [merged[key] for key in sorted(merged)]


def analyze_impact(root: Path, req_root: Path, source: dict,
                   artifact_paths: set[str] | None = None) -> tuple[list[dict], list[dict]]:
    artifact_paths = artifact_paths or set()
    if source.get("mode") == "solution":
        # 方案层文档回推：跳过代码 executable_files 冲突检查，直接锚定变更的方案层允许文档。
        excludes = fingerprint_excludes(root, req_root)
        entries = [
            entry for entry in _raw_entries(
                root, "solution", source.get("base"), head=source.get("head"))
            if not _prefix_hit(entry["path"], excludes)
            and entry["path"] not in artifact_paths
            and _solution_doc_entry_allowed(root, req_root, entry["path"])
        ]
        impacts: list[dict] = []
        conflicts: list[dict] = []
        for entry in sorted(entries, key=lambda e: e["path"]):
            rel = entry["path"]
            kind = "e2e" if "/e2e/" in rel else ("spec" if rel.startswith(".atlas/spec/") else "prd")
            impacts.append({
                "id": _stable_id("impact", "solution", rel, kind),
                "conflict_id": None,
                "kind": kind,
                "target": f"{rel}#L1",
                "evidence": f"solution 文档变更：{rel}",
                "action": "confirmed",
            })
        if not impacts:
            target_doc = Path(req_root) / REQUIREMENT_DOC_FILE
            rel = target_doc.resolve().relative_to(Path(root).resolve()).as_posix()
            cid = _stable_id("conflict", rel, "", "", "方案层未检测到允许文档变更")
            impacts.append({
                "id": _stable_id("impact", cid, "prd"),
                "conflict_id": cid,
                "kind": "prd",
                "target": f"{rel}#L1",
                "evidence": f"{rel}:1",
                "action": "pending",
            })
            conflicts.append({
                "id": cid, "path": rel, "old": "", "new": "",
                "reason": "方案层未检测到允许文档变更", "status": "open",
            })
        return impacts, conflicts
    chunks = _diff_chunks(
        root, source["mode"], None if source["mode"] == "staged" else source["base"],
        [item["path"] for item in source["implementation_files"]],
        trees=source.get("trees"),
    )
    specs = select_specs(root, paths=[item["path"] for item in source["implementation_files"]])
    docs = _doc_files(root, req_root, specs)
    removed: dict[str, dict[str, list[tuple[str, str]]]] = {kind: {} for kind, _ in IDENTIFIER_RES}
    added: dict[str, dict[str, list[tuple[str, str]]]] = {kind: {} for kind, _ in IDENTIFIER_RES}
    for rel, chunk in chunks:
        chunk_removed = _identifiers(chunk, added=False, current_file=rel)
        chunk_added = _identifiers(chunk, added=True, current_file=rel)
        for token_kind in removed:
            for token, locs in chunk_removed[token_kind].items():
                removed[token_kind].setdefault(token, []).extend(locs)
            for token, locs in chunk_added[token_kind].items():
                added[token_kind].setdefault(token, []).extend(locs)
    impacts: list[dict] = []
    conflicts: list[dict] = []
    confirmed_impacts: list[dict] = []

    def resolved_kind(path: Path, kind: str) -> str:
        rel = path.relative_to(root).as_posix()
        return "spec" if rel.startswith(".atlas/spec/") else kind

    def add_pending(path: Path, line: int, old: str, new: str, reason: str,
                    kind: str = "prd", *, conflict_id: str | None = None,
                    evidence: str | None = None) -> None:
        rel = path.relative_to(root).as_posix()
        kind = resolved_kind(path, kind)
        if conflict_id is None:
            conflict_id = _stable_id("conflict", rel, old, new, reason)
        impacts.append({
            "id": _stable_id("impact", conflict_id, kind),
            "conflict_id": conflict_id,
            "kind": kind,
            "target": f"{rel}#L{line}",
            "evidence": evidence or f"{rel}:{line}",
            "action": "pending",
        })
        conflicts.append({
            "id": conflict_id, "path": rel, "old": old, "new": new,
            "reason": reason, "status": "open",
        })

    def add_confirmed(path: Path, line: int, token: str, kind: str) -> None:
        rel = path.relative_to(root).as_posix()
        kind = resolved_kind(path, kind)
        confirmed_impacts.append({
            "id": _stable_id("impact", "confirmed", rel, token, kind),
            "conflict_id": None,
            "kind": kind,
            "target": f"{rel}#L{line}",
            "evidence": f"标识符 {token} 在 {rel}:{line} 保持对应",
            "action": "confirmed",
        })

    weak_removed_by_doc: dict[Path, tuple[int, list[str]]] = {}
    for token_kind, values in removed.items():
        for old, locations in values.items():
            if old in added[token_kind]:
                for path in docs:
                    lines = _occurrences(path, old)
                    if lines:
                        kind = "e2e" if token_kind in ("testid", "e2e") else (
                            "ac" if token_kind == "ac" else "prd")
                        add_confirmed(path, lines[0], old, kind)
                continue
            for path in docs:
                lines = _occurrences(path, old)
                if not lines:
                    continue
                if token_kind not in HARD_IDENTIFIER_KINDS:
                    first_line, tokens = weak_removed_by_doc.get(path, (lines[0], []))
                    if old not in tokens:
                        tokens.append(old)
                    weak_removed_by_doc[path] = (first_line, tokens)
                    continue
                kind = "e2e" if token_kind in ("testid", "e2e") else (
                    "ac" if token_kind == "ac" else "prd")
                add_pending(path, lines[0], old, "",
                            f"代码删除标识符 {old}，权威文档仍引用该值", kind)
    for token_kind, values in added.items():
        for token, locations in values.items():
            if token in removed[token_kind]:
                continue
            matched = False
            for path in docs:
                lines = _occurrences(path, token)
                if lines:
                    matched = True
                    kind = "e2e" if token_kind in ("testid", "e2e") else (
                        "ac" if token_kind == "ac" else "prd")
                    add_confirmed(path, lines[0], token, kind)
            if not matched:
                if token_kind not in HARD_IDENTIFIER_KINDS:
                    continue
                if token_kind in ("ac", "error") and locations and all(
                        Path(src).suffix.lower() in MARKDOWN_DOC_SUFFIXES for src, _ in locations):
                    continue
                target_doc = docs[0] if docs else Path(req_root) / REQUIREMENT_DOC_FILE
                add_pending(target_doc, 1, "", token,
                            f"代码新增行为标识符 {token}，文档/AC/E2E 无对应",
                            "e2e" if token_kind in ("testid", "e2e") else "prd")

    executable_files: list[str] = []
    for rel, chunk in chunks:
        if Path(rel).suffix.lower() in NON_CODE_DOC_SUFFIXES:
            continue
        for line in chunk.splitlines():
            if not (line.startswith("+") or line.startswith("-")) or line.startswith(("+++", "---")):
                continue
            content = line[1:].strip()
            if not content or content.startswith(("#", "//", "/*", "*", "*/")):
                continue
            if rel and rel not in executable_files:
                executable_files.append(rel)
                break
    if executable_files:
        target_doc = docs[0] if docs else Path(req_root) / REQUIREMENT_DOC_FILE
        req_rel = req_root.resolve().relative_to(Path(root).resolve()).as_posix()
        weak_tokens = sorted({tok for _, toks in weak_removed_by_doc.values() for tok in toks})
        evidence_text = ("可执行 hunk：" + "、".join(executable_files)
                         + "；无语言 adapter 等价证明")
        if weak_tokens:
            evidence_text += "；关联删除弱标识符：" + "、".join(weak_tokens)
        add_pending(target_doc, 1, "", "",
                    "可执行 hunk 无语言 adapter 等价证明，需要签字确认行为语义",
                    conflict_id=_stable_id("conflict", "adapter-proof", req_rel),
                    evidence=evidence_text)
    else:
        for path, (first_line, tokens) in sorted(
                weak_removed_by_doc.items(), key=lambda item: item[0].relative_to(root).as_posix()):
            rel = path.relative_to(root).as_posix()
            add_pending(path, first_line, "", "",
                        "代码删除弱标识符 " + "、".join(sorted(tokens))
                        + "，请人工确认文档语义是否仍适用（无需逐字替换）",
                        conflict_id=_stable_id("conflict", "weak-removed", rel),
                        evidence=f"{rel}:{first_line}")
        impacts.extend(confirmed_impacts)
    if not impacts:
        target_doc = docs[0] if docs else Path(req_root) / REQUIREMENT_DOC_FILE
        add_pending(target_doc, 1, "", "",
                    "改动未命中 spec paths 或文档标识符，无法证明无偏移")
    return impacts, conflicts


def _safe_document_path(root: Path, req_root: Path, rel: str) -> Path:
    candidate, err = is_allowed_document_path(root, req_root, rel)
    if err is not None or candidate is None:
        raise BackflowError(f"决策路径{err or '无法解析'}：{rel}", cause="bug_backflow_invalid")
    return candidate


def _atomic_write_text(path: Path, text: str) -> None:
    """tmp + os.replace 原子写：进程被杀不留半截文档。"""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def _bump_version_and_change(path: Path, bug_id: str, change_ref: str,
                             kind: str = "缺陷") -> tuple[bool, str | None, str | None]:
    if path.suffix.lower() in (".yaml", ".yml", ".json"):
        raise BackflowError(
            f"禁止向非 Markdown 文件追加变更记录表格：{path.name}（仅允许 action=confirmed）",
            cause="bug_backflow_invalid")
    text = path.read_text(encoding="utf-8")
    supported = False
    before: str | None = None
    after: str | None = None
    row_version = "—"
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end >= 0:
            header = text[3:end]
            match = re.search(r"^version:\s*(\S+)\s*$", header, re.M)
            if match is not None:
                raw_version = match.group(1)
                row_version = raw_version
                parsed = parse_semver(raw_version)
                if parsed is not None:
                    (major, minor, patch), pre = parsed
                    before = raw_version
                    after = f"{major}.{minor}.{patch + 1}" + (("-" + ".".join(pre)) if pre else "")
                    header = re.sub(r"^version:.*$", f"version: {after}", header, count=1, flags=re.M)
                    header = re.sub(r"^date:.*$", f"date: {utc_now()[:10]}", header, count=1, flags=re.M)
                    text = text[:3] + header + text[end:]
                    supported = True
                    row_version = after
    row = (f"| {row_version} | {utc_now()[:10]} | {bug_id} {kind}回推（{change_ref}） | "
           "代码 diff 与权威资产对账 | 已校验 |")
    lines = text.splitlines()
    stripped = strip_fences(text).splitlines()
    heading_re = re.compile(r"^##\s+[^\n]*(?:变更记录|修订记录)[^\n]*$")
    heading_index = next((i for i, line in enumerate(stripped) if heading_re.match(line)), None)
    if heading_index is not None:
        end_index = next((j for j in range(heading_index + 1, len(stripped))
                          if re.match(r"^##\s", stripped[j])), len(lines))
        insert_at = end_index
        while insert_at > heading_index + 1 and not lines[insert_at - 1].strip():
            insert_at -= 1
        lines.insert(insert_at, row)
        trailing = "\n" if text.endswith("\n") else ""
        text = "\n".join(lines) + trailing
    else:
        text = text.rstrip() + "\n\n## 变更记录\n\n| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n|---|---|---|---|---|\n" + row + "\n"
    _atomic_write_text(path, text)
    return supported, before, after


def _load_claim_module():
    return load_module("write_claim")


def _current_version(path: Path) -> tuple[bool, str | None, str | None]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return False, None, None
    end = text.find("\n---", 3)
    if end < 0:
        return False, None, None
    match = re.search(r"^version:\s*(\S+)\s*$", text[3:end], re.M)
    if not match or parse_semver(match.group(1)) is None:
        return False, None, None
    return True, match.group(1), match.group(1)


def _apply_transaction(root: Path, req_root: Path, record: dict,
                       replacements: list[dict], confirmed_documents: list[str], *,
                       include_structure: bool,
                       finalize: Callable[[], None] | None = None) -> tuple[list[dict], dict[str, str]]:
    claim = _load_claim_module()
    owner = f"{record['id']}:{uuid.uuid4().hex}"
    record_rel = (Path(req_root) / RECORD_FILE).relative_to(root).as_posix()
    stub_rel = ".atlas/spec/conventions/testid.md"
    fields = read_requirement_fields(Path(req_root))
    kind = fields.get("类型") if fields.get("类型") in CHANGE_TYPES else "缺陷"
    document_paths = {item["path"] for item in replacements} | set(confirmed_documents)
    conflict_by_id = {item.get("id"): item for item in record.get("conflicts", [])
                      if isinstance(item, dict)}
    decision_by_conflict = {item.get("conflict_id"): item for item in replacements}
    for conflict in record.get("conflicts", []):
        if conflict.get("status") != "open":
            continue
        decision = decision_by_conflict.get(conflict.get("id"))
        if decision is None:
            raise BackflowError(f"冲突未签字：{conflict.get('id')}", cause="bug_backflow_pending")
        if decision.get("path") != conflict.get("path"):
            raise BackflowError("决策 path 与 conflict.path 不一致", cause="bug_backflow_pending")
        if conflict.get("old") and decision.get("old") != conflict.get("old"):
            raise BackflowError("决策 old 与 conflict.old 不一致", cause="bug_backflow_pending")
    ordered_decisions = sorted(replacements, key=lambda item: (item["path"], item["id"]))
    known_decisions = {item["id"] for item in record["decisions"]}
    decision_by_path: dict[str, str] = {}
    for item in ordered_decisions:
        if item["id"] in known_decisions:
            raise BackflowError(f"新候选不得复用决策 id：{item['id']}", cause="bug_backflow_pending")
        decision_by_path.setdefault(item["path"], item["id"])
    targets: dict[str, bytes | None] = {}
    for rel in sorted(document_paths):
        path = _safe_document_path(root, req_root, rel)
        if not path.is_file():
            raise BackflowError(f"决策目标不存在：{rel}", cause="bug_backflow_invalid")
        targets[rel] = path.read_bytes()
    stub_path = root / stub_rel
    targets[stub_rel] = stub_path.read_bytes() if stub_path.is_file() else None
    targets[record_rel] = (root / record_rel).read_bytes() if (root / record_rel).is_file() else None
    acquired: list[str] = []
    journal: list[tuple[Path, bytes | None]] = []
    try:
        for rel in sorted(targets):
            claim.take(root, rel, owner)
            acquired.append(rel)
        simulated: dict[str, str] = {}
        for rel in document_paths:
            data = targets[rel]
            assert data is not None
            simulated[rel] = data.decode("utf-8")
        for decision in ordered_decisions:
            rel = decision["path"]
            text = simulated.get(rel)
            if text is None:
                raise BackflowError(f"决策目标不可读：{rel}", cause="bug_backflow_invalid")
            base_bytes = targets.get(rel)
            assert base_bytes is not None
            allowed_hashes = {sha256_bytes(text.encode("utf-8")), sha256_bytes(base_bytes)}
            if decision.get("old_sha256") not in allowed_hashes:
                raise BackflowError(f"决策文档摘要不匹配：{rel}", cause="bug_backflow_pending")
            conflict = conflict_by_id.get(decision.get("conflict_id"))
            no_text = (conflict is not None
                       and not conflict.get("old") and not conflict.get("new"))
            if no_text:
                if decision["old"] or decision["new"]:
                    raise BackflowError("无文本冲突只允许空 old/new 签字",
                                        cause="bug_backflow_pending")
                continue
            if not decision["old"]:
                raise BackflowError("决策 old 不能为空", cause="bug_backflow_pending")
            if conflict is not None and conflict.get("old"):
                # 标识符删除冲突：与 `_occurrences` 统一词边界口径（#163）。
                old_pat = _token_pattern(decision["old"])
                if len(old_pat.findall(text)) != 1:
                    raise BackflowError(f"old 文本在 {rel} 中不是唯一出现", cause="bug_backflow_pending")
                simulated[rel] = old_pat.sub(lambda _: decision["new"], text, count=1)
            else:
                # 代码新增冲突（conflict.old 为空）：审查者手选自由 Markdown 锚文本保持逐字匹配。
                if text.count(decision["old"]) != 1:
                    raise BackflowError(f"old 文本在 {rel} 中不是唯一出现", cause="bug_backflow_pending")
                simulated[rel] = text.replace(decision["old"], decision["new"], 1)
        after_hashes: dict[str, str] = {}
        documents: list[dict] = []
        replacement_paths = {item["path"] for item in replacements}
        for rel in sorted(document_paths):
            path = root / rel
            old_bytes = targets[rel]
            assert old_bytes is not None
            if rel in replacement_paths:
                if path.name == "atlas.solution.yaml" or path.suffix.lower() in (".yaml", ".yml", ".json"):
                    raise BackflowError(
                        f"{rel} 仅允许 action=confirmed，禁止回推替换写回",
                        cause="bug_backflow_invalid")
                # 先记账后写（崩溃回滚面包含本路径），且原子写不留半截。
                journal.append((path, old_bytes))
                _atomic_write_text(path, simulated[rel])
                supported, before_version, after_version = _bump_version_and_change(
                    path, record["id"], decision_by_path[rel], kind)
                action = "update"
            else:
                supported, before_version, after_version = (
                    (False, None, None) if path.suffix.lower() in (".yaml", ".yml", ".json")
                    else _current_version(path))
                action = "confirmed"
            after_bytes = path.read_bytes()
            after_hash = sha256_bytes(after_bytes)
            after_hashes[rel] = after_hash
            documents.append({
                "path": rel, "action": action,
                "version": {"supported": supported, "before": before_version, "after": after_version},
                "change_ref": decision_by_path.get(rel) if action == "update" else None,
                "before_sha256": sha256_bytes(old_bytes), "after_sha256": after_hash,
            })
        for conflict in record.get("conflicts", []):
            if conflict.get("status") != "open":
                continue
            path = root / conflict["path"]
            text = path.read_text(encoding="utf-8")
            if conflict.get("old") and _token_pattern(conflict["old"]).search(text):
                raise BackflowError(f"冲突旧值仍存在：{conflict['path']}", cause="bug_backflow_pending")
            if conflict.get("new") and not _token_pattern(conflict["new"]).search(text):
                raise BackflowError(f"冲突新值未落入文档：{conflict['path']}", cause="bug_backflow_pending")
        record["documents"] = documents
        record["decisions"].extend(ordered_decisions)
        # 只把本轮签字覆盖的 open 置 resolved；obsolete（留痕）与既有 resolved 原样保留
        # （RFC-20261229-01 子案 C：全量刷 resolved 会让 obsolete 缺 decision 而整体回滚）。
        record["conflicts"] = [{**item, "status": "resolved"} if item.get("status") == "open" else item
                               for item in record["conflicts"]]
        record["impact"] = [{**item, "action": "update" if item.get("conflict_id") else "confirmed"}
                            for item in record["impact"]]
        record["backflow_status"] = "ready"
        append_history(record, "decision_applied" if replacements else "analysis",
                       source_sha256=record["source"]["sha256"],
                       document_sha256=after_hashes)
        write_record(req_root, record, root=root)
        journal.append((root / record_rel, targets[record_rel]))
        journal.append((stub_path, targets[stub_rel]))
        results = run_validators(root, include_structure=include_structure)
        failed = [item for item in results if item["returncode"] != 0]
        if failed:
            detail = "；".join(f"{item['validator']}: {item['output']}" for item in failed)
            raise BackflowError(f"回推校验失败：{detail}", cause="bug_backflow_invalid")
        if stub_path.is_file():
            stub_after = stub_path.read_bytes()
            stub_hash = sha256_bytes(stub_after)
            if targets[stub_rel] != stub_after:
                after_hashes[stub_rel] = stub_hash
                record["documents"].append({
                    "path": stub_rel, "action": "update",
                    "version": {"supported": False, "before": None, "after": None},
                    "change_ref": None,
                    "before_sha256": sha256_bytes(targets[stub_rel] or b""),
                    "after_sha256": stub_hash,
                })
        record["backflow_status"] = "applied"
        append_history(record, "validated", source_sha256=record["source"]["sha256"],
                       document_sha256=after_hashes)
        write_record(req_root, record, root=root)
        if finalize is not None:
            finalize()
        return results, after_hashes
    except Exception:
        for path, old_bytes in reversed(journal):
            try:
                if old_bytes is None:
                    path.unlink(missing_ok=True)
                else:
                    atomic_write_bytes(path, old_bytes)
            except OSError:
                pass
        raise
    finally:
        for rel in reversed(acquired):
            try:
                claim.release(root, rel, owner)
            except Exception:
                pass


def run_validators(root: Path, *, include_structure: bool) -> list[dict]:
    names = ["validate_facts", "validate_e2e_index", "validate_testids"]
    if include_structure:
        names.append("validate_structure")
    results: list[dict] = []
    for name in names:
        local = root / ".atlas" / "validators" / f"{name}.py"
        script = local if local.is_file() else Path(__file__).resolve().parents[1] / "validators" / f"{name}.py"
        result = _run(root, [sys.executable, str(script), "--root", str(root), "--json"], check=False)
        try:
            payload = json.loads(result.stdout or "{}")
            status = payload.get("status", "FAIL" if result.returncode else "PASS")
        except json.JSONDecodeError:
            status = "FAIL" if result.returncode else "PASS"
        results.append({"validator": name, "status": status,
                        "returncode": result.returncode,
                        "output": (result.stdout + result.stderr).strip()[:4000]})
    return results


def artifact_paths(root: Path, req_root: Path, record: dict) -> set[str]:
    req_rel = Path(req_root).relative_to(root).as_posix()
    paths = {f"{req_rel}/{RECORD_FILE}", f"{req_rel}/{REQUIREMENT_DOC_FILE}",
             f"{req_rel}/{REQUIREMENT_ROOT_ITEMS_FILE}", f"{req_rel}/{record['report']['path']}"}
    for document in record.get("documents", []):
        paths.add(document["path"])
    return paths


def required_staged_paths(root: Path, req_root: Path, record: dict) -> set[str]:
    paths = {(Path(req_root) / RECORD_FILE).relative_to(root).as_posix()}
    for document in record.get("documents", []):
        if document.get("before_sha256") != document.get("after_sha256"):
            paths.add(document["path"])
    req_rel = Path(req_root).relative_to(root).as_posix()
    for rel in (f"{req_rel}/{REQUIREMENT_DOC_FILE}", f"{req_rel}/{REQUIREMENT_ROOT_ITEMS_FILE}",
                f"{req_rel}/{record['report']['path']}"):
        tracked = _run(root, ["git", "ls-files", "--error-unmatch", "--", rel],
                       check=False).returncode == 0
        changed = _run(root, ["git", "diff", "--cached", "--quiet", "HEAD", "--", rel],
                       check=False).returncode != 0
        if not tracked or changed:
            paths.add(rel)
    return paths


def _legacy_artifact_paths(root: Path, req_root: Path, record: dict) -> set[str]:
    paths = {(Path(req_root) / RECORD_FILE).relative_to(root).as_posix()}
    paths.update(item["path"] for item in record.get("documents", []))
    return paths


def review_anchor(root: Path, req_root: Path, record: dict, *, legacy: bool = False,
                  trees: list[dict] | None = None) -> dict:
    paths = _legacy_artifact_paths(root, req_root, record) if legacy else artifact_paths(root, req_root, record)
    artifacts = []
    for rel in sorted(paths):
        path = root / rel
        artifacts.append({"path": rel, "sha256": sha256_bytes(path.read_bytes())})
    deleted = []
    for item in record.get("source", {}).get("implementation_files", []):
        if item["new_oid"] == "0" * len(item["new_oid"]):
            deleted.append({"path": item["path"], "old_oid": item["old_oid"]})
    anchor = {
        "record_sha256": record["content_sha256"],
        "artifacts": artifacts,
        "history": [{"seq": event["seq"], "event_sha256": event["event_sha256"]}
                    for event in record.get("history", [])],
        "deleted_files": deleted,
    }
    return anchor if legacy else {"anchor_version": 2, **anchor}


def validate_review_anchor(review_data: dict, root: Path, req_root: Path,
                           record: dict) -> list[str]:
    current = review_data.get("change_backflow")
    legacy = review_data.get("bug_backflow")
    if current is not None and legacy is not None:
        return ["review.json 同时含 change_backflow 与 bug_backflow，语义不唯一"]
    scope_trees = None
    if isinstance(review_data.get("review_scope"), dict):
        scope_obj = review_data["review_scope"]
        if scope_obj.get("schema_version") == 2 and isinstance(scope_obj.get("trees"), list):
            scope_trees = scope_obj["trees"]
    if current is not None:
        if not isinstance(current, dict) or current.get("anchor_version") != 2:
            return ["review.json.change_backflow 缺 anchor_version=2"]
        expected = review_anchor(root, req_root, record, trees=scope_trees)
        label = "change_backflow"
    elif legacy is not None:
        if not isinstance(legacy, dict):
            return ["review.json.bug_backflow 不是 object"]
        expected = review_anchor(root, req_root, record, legacy=True, trees=scope_trees)
        label = "bug_backflow"
        legacy_paths = _legacy_artifact_paths(root, req_root, record)
        uncovered = sorted(artifact_paths(root, req_root, record) - legacy_paths)
        for rel in uncovered:
            tracked = _run(root, ["git", "ls-files", "--error-unmatch", "--", rel],
                           check=False).returncode == 0
            changed = _run(root, ["git", "diff", "--cached", "--quiet", "HEAD", "--", rel],
                           check=False).returncode != 0
            if not tracked or changed:
                return [f"legacy bug_backflow 未覆盖 canonical 产物且已变化：{rel}；必须 reverify"]
    else:
        return ["review.json 缺 change_backflow 独立锚"]
    if (current if current is not None else legacy) != expected:
        return [f"review.json.{label} 与当前台账/产物/历史/删除锚不一致"]
    scope = review_data.get("review_scope")
    if review_data.get("schema_version") != 4:
        return ["change finish 要求 schema_version=4 审查报告"]
    if not isinstance(scope, dict) or not isinstance(scope.get("sha256"), str) or not scope["sha256"]:
        return ["change finish 要求带 sha256 的 v4 review_scope"]
    if not isinstance(scope.get("files"), list):
        return ["change finish 要求 v4 review_scope.files"]
    reviewed = {item.get("path") for item in scope["files"] if isinstance(item, dict)}
    excludes = fingerprint_excludes(root, req_root)
    base_doc_excl = lineage_base_doc_excludes(root, req_root, mode=str(record["source"].get("mode") or "staged"))
    recorded_paths = [str(item.get("path", "")) for item in record["source"]["implementation_files"]
                      if isinstance(item, dict)]
    structural_excl = other_increment_doc_excludes(root, req_root, recorded_paths)
    implemented = [
        item["path"] for item in record["source"]["implementation_files"]
        if isinstance(item, dict)
        and not _excluded_implementation(str(item.get("path", "")), excludes)
        and str(item.get("path", "")) not in base_doc_excl
        and str(item.get("path", "")) not in structural_excl
        and item.get("new_oid") != "0" * len(str(item.get("new_oid", "")))
    ]
    missing = [path for path in implemented if path not in reviewed]
    if missing:
        return ["实现文件未进入实审集：" + "、".join(sorted(set(missing)))]
    return []


def validate_backflow(root: Path, task: dict, review_data: dict | None = None, *,
                      trees: list[dict] | None = None) -> dict:
    root = Path(root).resolve()
    req_ref = task.get("requirement_root")
    if not req_ref:
        return {"applicable": False, "findings": [], "warnings": [], "cause": "",
                "artifacts": {}}
    req_root = resolve_defect_root(root, str(req_ref))
    if req_root is None:
        return {"applicable": True, "findings": ["需求落点无法解析"], "warnings": [],
                "cause": "bug_backflow_missing", "artifacts": {}}
    fields, field_findings = strict_requirement_fields(req_root)
    declared = fields.get("类型")
    if declared and declared not in REQUIREMENT_TYPES:
        return {"applicable": True, "findings": [f"需求类型非法：{declared!r}"],
                "warnings": [], "cause": "bug_backflow_invalid", "artifacts": {}}
    if declared not in CHANGE_TYPES:
        record_present = ((req_root / RECORD_FILE).is_file()
                          or (req_root / RECORD_FILE).is_symlink())
        if declared in ("初始需求", "跨仓子需求") and not record_present:
            warnings: list[str] = []
            if defect_intent(req_root):
                warnings.append(
                    f"落点类型为「{declared}」但存在缺陷/变更报告文件："
                    "无父级缺陷不建台账，证据请写 requirement.md 正文或 work/ 其它文件名"
                    "（不阻断；record.json 仍按类型非法 FAIL）")
            return {"applicable": False, "findings": [], "warnings": warnings,
                    "cause": "", "artifacts": {}}
        if defect_intent(req_root):
            return {"applicable": True,
                    "findings": ["record/变更或缺陷报告存在但类型不是需求变更/缺陷"],
                    "warnings": [], "cause": "bug_backflow_invalid", "artifacts": {}}
        return {"applicable": False, "findings": [], "warnings": [], "cause": "",
                "artifacts": {}}
    findings = list(field_findings)
    record = read_record(req_root)
    if record is None:
        return {"applicable": True, "findings": [f"{declared}未执行 atlas change：缺 record.json"],
                "warnings": [], "cause": "bug_backflow_missing", "artifacts": {}}
    findings.extend(validate_record(record, requirement_root=req_root, root=root))
    findings.extend(dedupe_findings(root, record, req_root))
    if findings:
        return {"applicable": True, "findings": findings, "warnings": [],
                "cause": "bug_backflow_invalid", "artifacts": {}}
    if record["backflow_status"] in ("pending", "needs_decision"):
        return {"applicable": True, "findings": [f"{declared}回推待完成或待签字"],
                "warnings": [], "cause": "bug_backflow_pending", "artifacts": {}}
    if record["backflow_status"] == "not_applicable":
        return {"applicable": True, "findings": ["not_applicable 不得用于任务卡收口"],
                "warnings": [], "cause": "bug_backflow_invalid", "artifacts": {}}
    if record["source"]["mode"] == "solution":
        if not is_federated_solution_root(root):
            return {"applicable": True, "findings": ["source.mode=solution 仅允许在合法 federated solution 根下使用"],
                    "warnings": [], "cause": "bug_backflow_invalid", "artifacts": {}}
        artifacts = artifact_paths(root, req_root, record)
        excludes = fingerprint_excludes(root, req_root)
        try:
            snapshot = source_snapshot(
                root, "solution", record["source"]["base"], artifacts,
                exclude_prefixes=excludes, head=record["source"]["head"], req_root=req_root)
        except BackflowError as exc:
            return {"applicable": True, "findings": [str(exc)], "warnings": [],
                    "cause": exc.cause, "artifacts": {}}
        if snapshot["sha256"] != record["source"]["sha256"]:
            return {"applicable": True, "findings": ["方案层文档 diff 已变化，回推记录过期"],
                    "warnings": [], "cause": "bug_backflow_stale", "artifacts": {}}
        for document in record["documents"]:
            path = root / document["path"]
            if not path.is_file() or sha256_bytes(path.read_bytes()) != document["after_sha256"]:
                return {"applicable": True, "findings": [f"回推文档已变化：{document['path']}"],
                        "warnings": [], "cause": "bug_backflow_stale", "artifacts": {}}
        return {"applicable": True, "findings": [], "warnings": [], "cause": "",
                "artifacts": {rel: sha256_bytes((root / rel).read_bytes()) for rel in sorted(artifacts)}}
    if record["source"]["mode"] != "staged":
        return {"applicable": True, "findings": ["range 回推记录不能用于 finish，请 --from staged 重跑"],
                "warnings": [], "cause": "bug_backflow_mode_not_finish_ready", "artifacts": {}}
    artifacts = artifact_paths(root, req_root, record)
    legacy_implementation_artifacts = {
        item["path"] for item in record["source"].get("implementation_files", [])
        if item.get("path") in artifacts
    }
    excludes = fingerprint_excludes(root, req_root)
    rec_trees = record.get("source", {}).get("trees")
    has_rec_trees = isinstance(rec_trees, list) and len(rec_trees) > 1
    try:
        if trees is None and has_rec_trees:
            trees = pin_backflow_trees(
                root, [t.get("root") for t in rec_trees if isinstance(t, dict)],
                mode="staged", base=None)
        if has_rec_trees and review_data is not None:
            scope_obj = review_data.get("review_scope") if isinstance(review_data, dict) else None
            if (not isinstance(scope_obj, dict) or scope_obj.get("schema_version") != 2
                    or not isinstance(scope_obj.get("trees"), list)):
                return {"applicable": True,
                        "findings": ["多树回推记录要求 v2 review_scope.trees"],
                        "warnings": [], "cause": "bug_backflow_stale", "artifacts": {}}
            if trees is not None and _tree_projection(scope_obj["trees"]) != _tree_projection(trees):
                return {"applicable": True,
                        "findings": ["review_scope.trees 与当前多树基线不一致，回推记录过期"],
                        "warnings": [], "cause": "bug_backflow_stale", "artifacts": {}}
        snapshot, ownership_excluded = owned_source_snapshot(
            root, req_root, "staged", None, artifacts - legacy_implementation_artifacts,
            trees=trees, exclude_prefixes=excludes)
    except BackflowError as exc:
        return {"applicable": True, "findings": [str(exc)], "warnings": [],
                "cause": exc.cause, "artifacts": {}}
    base_doc_excl = lineage_base_doc_excludes(root, req_root, mode="staged")
    recorded_paths = [str(item.get("path", "")) for item in record["source"].get("implementation_files", [])
                      if isinstance(item, dict)]
    structural_excl = other_increment_doc_excludes(root, req_root, recorded_paths)
    if (snapshot["sha256"] != record["source"]["sha256"]
            and not source_equivalent(record["source"], snapshot, excludes,
                                      ownership_excluded=ownership_excluded,
                                      base_doc_excludes=base_doc_excl,
                                      structural_excluded=structural_excl)):
        return {"applicable": True, "findings": ["实现 diff 已变化，回推记录过期"],
                "warnings": [], "cause": "bug_backflow_stale", "artifacts": {}}
    findings.extend(index_worktree_findings(root, snapshot, artifacts))
    if findings:
        return {"applicable": True, "findings": findings, "warnings": [],
                "cause": "bug_backflow_worktree_diverged", "artifacts": {}}
    staged = staged_paths(root)
    required = required_staged_paths(root, req_root, record)
    missing_staged = sorted(required - staged)
    if missing_staged:
        return {"applicable": True,
                "findings": ["回推产物未暂存：" + "、".join(missing_staged)],
                "warnings": [], "cause": "bug_backflow_unstaged", "artifacts": {}}
    for document in record["documents"]:
        path = root / document["path"]
        if not path.is_file() or sha256_bytes(path.read_bytes()) != document["after_sha256"]:
            return {"applicable": True, "findings": [f"回推文档已变化：{document['path']}"],
                    "warnings": [], "cause": "bug_backflow_stale", "artifacts": {}}
        if document.get("change_ref") and document["change_ref"] not in path.read_text(encoding="utf-8"):
            return {"applicable": True, "findings": [f"回推变更记录缺失：{document['path']}"],
                    "warnings": [], "cause": "bug_backflow_invalid", "artifacts": {}}
    if review_data is not None:
        findings.extend(validate_review_anchor(review_data, root, req_root, record))
        if findings:
            return {"applicable": True, "findings": findings, "warnings": [],
                    "cause": "bug_backflow_stale", "artifacts": {}}
    return {"applicable": True, "findings": [], "warnings": [], "cause": "",
            "artifacts": {rel: sha256_bytes((root / rel).read_bytes()) for rel in sorted(artifacts)}}


def declared_artifacts(root: Path, task: dict) -> set[str]:
    """变更/缺陷回推登记声明的合法产物集（只读、零 git 子进程）。

    与 `validate_backflow` 成功路径放行的 `artifacts` 同集，但不跑其 git 校验：
    供受只读 git 白名单约束的调用方（进度探针）复用同一份清单。无落点 / 落点解析不出 /
    类型不是变更或缺陷 / 缺合法登记 ⇒ 空集；登记是否合规由 finish 的回推门判。
    """
    req_ref = task.get("requirement_root")
    if not req_ref:
        return set()
    root = Path(root).resolve()
    try:
        req_root = resolve_defect_root(root, str(req_ref))
        if req_root is None:
            return set()
        fields, _findings = strict_requirement_fields(req_root)
        if fields.get("类型") not in CHANGE_TYPES:
            return set()
        record = read_record(req_root)
        if not isinstance(record, dict):
            return set()
        return set(artifact_paths(root, req_root, record))
    except (KeyError, TypeError, ValueError, OSError):
        return set()


def _dedupe_fingerprint(identity: tuple[str, str, str, str]) -> tuple[str, str, str, str]:
    """报告路径归一为文件名：work/ 与落点根扁平是同一份证据，不得各记一条。"""
    kind, report_path, related, digest = identity
    return kind, Path(report_path).name, related, digest


def dedupe_findings(root: Path, record: dict, req_root: Path) -> list[str]:
    identity = dedupe_identity(record.get("dedupe_key"))
    if identity is None:
        return []
    fingerprint = _dedupe_fingerprint(identity)

    def same(other: dict | None) -> bool:
        other_identity = dedupe_identity(other.get("dedupe_key")) if other else None
        if other_identity is None:
            return False
        return (other_identity == identity
                or _dedupe_fingerprint(other_identity) == fingerprint)

    base = load_layout(root).assets_root / "requirements"
    archive = base / "archive"
    candidates: list[Path] = []
    if base.is_dir():
        candidates.extend(sorted(base.glob("*/record.json")))
        for container in INCREMENT_CONTAINERS:
            candidates.extend(sorted(base.glob(f"*/{container}/*/record.json")))
    if archive.is_dir():
        candidates.extend(sorted(archive.glob("*/*/record.json")))
        for container in INCREMENT_CONTAINERS:
            candidates.extend(sorted(archive.glob(f"*/*/{container}/*/record.json")))
    duplicates: list[str] = []
    for candidate in candidates:
        if candidate.parent == req_root:
            continue
        if same(read_record(candidate.parent)):
            try:
                duplicates.append(candidate.parent.relative_to(base).as_posix())
            except ValueError:
                duplicates.append(candidate.parent.name)
    return [f"dedupe_key 与其它变更/缺陷重复：{name}" for name in sorted(set(duplicates))]
