#!/usr/bin/env python3
"""工作树/暂存面变更集单源（A1 漂移门 + 审查陈旧锚）。

只做三件事，且只此一处：

1. **枚举**——暂存区清单（`--no-renames`）与 `git status --porcelain -z` 原始记录；
2. **作用域**——`暂存区 ∪ 任务 paths`，统一套用排除谓词（审查/ E2E / 运行产物 /
   任务自有目录 / 已申报本地面）；
3. **摘要**——逐文件内容 sha256；删除记 `absent`，symlink / 目录 / 类型变更记哨兵，
   不抛异常、不静默跳过。

`impact_reconcile` 的影响面枚举（`git diff <base>` ∪ untracked）语义不同，保留自己的
实现；本模块只共享排除谓词与逐文件摘要（评审 N-3 方案①：各消费者自带前缀集，
`exclusion_policy_sha256` 结构不变，历史报告可比）。

纯标准库。
"""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

from _support.review_scope_core import (
    HASH_ABSENT,
    HASH_SHA256,
    HASH_SIZE_MTIME,
    MAX_HASH_BYTES,
    ScopeError,
    normalize_rel,
    now_iso,
    scope_digest,
    sha256_file,
)

SENTINEL_SYMLINK = "symlink"
SENTINEL_TYPE = "type"
HASH_UNREADABLE = "type:unreadable"


def _run(root: Path, *args: str, strict: bool = False) -> subprocess.CompletedProcess[bytes] | None:
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        if strict:
            raise ScopeError(f"git {args[0]} 执行失败：{exc}") from exc
        return None
    if strict and result.returncode != 0:
        detail = result.stderr.decode("utf-8", "backslashreplace").strip()
        raise ScopeError(f"git {args[0]} 失败（exit {result.returncode}）：{detail}")
    return result


def staged_files(root: Path) -> list[str]:
    """暂存区改动清单（`--no-renames`：改名两侧都算改动，防丢旧路径）。

    A1 门、陈旧锚写入、陈旧锚复算共用本函数——不复用 finish 的默认改名检测，
    避免 rename 场景两端集合漂移（评审 N-2）。
    """
    pr = _run(root, "diff", "--cached", "--name-only", "--no-renames", "-z")
    if pr is None or pr.returncode != 0:
        return []
    return [item for item in pr.stdout.decode("utf-8", "surrogateescape").split("\0") if item]


def status_entries(root: Path, *, strict: bool = False) -> list[tuple[str, str]]:
    """`git status --porcelain -z -uall` → `[(XY, path)]`，**保留原始两列不做 strip**。

    `-z` 下 rename/copy 记录形如 `R  new\\0old\\0`，裸 `old` 没有 XY 前缀：
    X 或 Y 为 `R`/`C` 时 `i += 2` 跳过原路径，避免把 `old[:2]` 误读成状态
    （评审 N-1）。`T ` 与 ` T` 因此可区分：前者工作树干净，后者触发漂移。

    `strict` 用于收口：单独列出改名前后的路径，Git 失败时抛出 `ScopeError`。
    """
    args = ["status", "--porcelain", "-z", "--untracked-files=all"]
    if strict:
        args.append("--no-renames")
    pr = _run(root, *args, strict=strict)
    if pr is None or pr.returncode != 0:
        return []
    records = pr.stdout.decode("utf-8", "surrogateescape").split("\0")
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(records):
        rec = records[i]
        if not rec or len(rec) < 4:
            i += 1
            continue
        xy, path = rec[:2], rec[3:]
        out.append((xy, path.replace("\\", "/")))
        if xy[:1] in ("R", "C") or xy[1:2] in ("R", "C"):
            i += 2
        else:
            i += 1
    return out


def unstaged_content_paths(root: Path) -> set[str]:
    """收口用：追踪文件的实质差异与未跟踪文件，Git 失败时报错。"""
    diff = _run(root, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", "--",
                strict=True)
    assert diff is not None
    paths = {item for item in diff.stdout.decode("utf-8", "surrogateescape").split("\0") if item}
    paths.update(path for xy, path in status_entries(root, strict=True) if xy == "??")
    return paths


def declared_dirty_entries(root: Path) -> tuple[str, ...]:
    """`structure.local_dirty_paths`（`/` 结尾=前缀，否则精确）；fail-soft 空表。"""
    try:
        from _support.siblings import load_module
        refresh = load_module("refresh_structure")
        return tuple(refresh.load_local_dirty_paths(root))
    except Exception:  # noqa: BLE001 —— 装配缺脚本/配置坏形状一律按未申报
        return ()


def _layout_prefix(root: Path, attr: str, default: str) -> str:
    try:
        from _support.layout import load_layout
        path: Path = getattr(load_layout(root), attr)
        return path.relative_to(root.resolve()).as_posix().rstrip("/") + "/"
    except Exception:  # noqa: BLE001 —— 布局不可解析回落默认资产根
        return default


def excluded_prefixes(root: Path, unit: str) -> list[str]:
    """陈旧锚 / A1 的固定排除面（评审 N-6；I-2 单源）。

    审查产物、E2E 用例与索引、运行产物、任务自有目录、已申报本地面。
    条目以 `/` 结尾 ⇒ 前缀匹配；否则精确匹配（与 `local_dirty_paths` 同语义）。
    """
    root = root.resolve()
    items = [
        _layout_prefix(root, "reviews_dir", "product/reviews/"),
        _layout_prefix(root, "e2e_dir", "product/e2e/"),
        ".atlas/runs/",
        ".adapter-out/",
        f".atlas/tasks/{unit}/",
        *declared_dirty_entries(root),
    ]
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def is_excluded(path: str, prefixes: list[str] | tuple[str, ...]) -> bool:
    for prefix in prefixes:
        if prefix.endswith("/"):
            if path.startswith(prefix) or path == prefix.rstrip("/"):
                return True
        elif path == prefix:
            return True
    return False


def task_paths(root: Path, unit: str) -> list[str]:
    """任务卡 `paths`（文件精确 / 目录 `/` 结尾前缀，匹配语义见 `scope_paths`）。"""
    try:
        from _support.workflow_plan import PlanError, load_tasks
        tasks = load_tasks(root / ".atlas" / "tasks", include_archived=True)
    except Exception:  # noqa: BLE001 —— 任务卡不可读 / 装配缺失 ⇒ 无任务面
        return []
    task = next((item for item in tasks if item.get("id") == unit), None)
    if not task:
        return []
    raw = task.get("paths")
    return [str(p) for p in raw if str(p).strip()] if isinstance(raw, list) else []


def scope_paths(root: Path, unit: str, paths: list[str] | None = None) -> list[str]:
    """A1 门 / 陈旧锚共用的作用域：`暂存区 ∪ 任务 paths`，套用排除谓词。

    paths 匹配（评审 m-3）：文件精确；目录以 `/` 结尾按前缀；统一 `normalize_rel`。
    作用域仍非全工作区（m-4）：未暂存且不在任务 paths 的文件不进本门。
    """
    root = root.resolve()
    if paths is None:
        paths = task_paths(root, unit)
    records = status_entries(root)
    scope: set[str] = set()
    for raw in staged_files(root):
        try:
            scope.add(normalize_rel(root, raw))
        except ScopeError:
            continue
    for raw in paths:
        try:
            rel = normalize_rel(root, raw)
        except ScopeError:
            continue
        if rel.endswith("/"):
            for _xy, path in records:
                if path.startswith(rel):
                    scope.add(path)
        else:
            scope.add(rel)
    prefixes = excluded_prefixes(root, unit)
    return sorted(path for path in scope if not is_excluded(path, prefixes))


def digest(root: Path, paths: list[str], *,
           status_map: dict[str, str] | None = None) -> tuple[list[dict], list[str]]:
    """逐文件摘要 → `(files, skipped_unsupported)`。

    - 普通文件：工作树内容 sha256（> `MAX_HASH_BYTES` 退 `size_mtime`，显式标注）；
    - 删除：`absent`；
    - symlink：`symlink:<target>`；目录 / 非普通文件 / 不可读：`type:<...>` 哨兵；
    - `T`（类型变更）在 status 的 XY 中出现时直接记 `type:<XY>`，不让内容哈希漏判。
    哨兵路径同时进 `skipped_unsupported`，调用方可见「未逐字节封口」。
    """
    root = root.resolve()
    status_map = status_map or {}
    files: list[dict] = []
    skipped: list[str] = []
    for rel in sorted(set(paths)):
        path = root / rel
        status = status_map.get(rel, "")
        try:
            if "T" in status[:2]:
                files.append({"path": rel, "sha256": f"{SENTINEL_TYPE}:{status.strip() or 'T'}",
                              "hash_mode": SENTINEL_TYPE})
                skipped.append(rel)
                continue
            if path.is_symlink():
                target = os.readlink(path)
                files.append({"path": rel, "sha256": f"{SENTINEL_SYMLINK}:{target}",
                              "hash_mode": SENTINEL_SYMLINK})
                skipped.append(rel)
                continue
            if not path.exists():
                files.append({"path": rel, "sha256": HASH_ABSENT,
                              "size": 0, "hash_mode": HASH_ABSENT})
                continue
            mode = path.lstat().st_mode
            if stat.S_ISDIR(mode):
                files.append({"path": rel, "sha256": f"{SENTINEL_TYPE}:dir",
                              "hash_mode": SENTINEL_TYPE})
                skipped.append(rel)
                continue
            if not stat.S_ISREG(mode):
                files.append({"path": rel, "sha256": f"{SENTINEL_TYPE}:{stat.S_IFMT(mode):o}",
                              "hash_mode": SENTINEL_TYPE})
                skipped.append(rel)
                continue
            info = path.stat()
            if info.st_size > MAX_HASH_BYTES:
                files.append({"path": rel,
                              "sha256": f"{HASH_SIZE_MTIME}:{info.st_size}:{info.st_mtime_ns}",
                              "size": info.st_size, "hash_mode": HASH_SIZE_MTIME})
                continue
            files.append({"path": rel, "sha256": sha256_file(path),
                          "size": info.st_size, "hash_mode": HASH_SHA256})
        except OSError:
            files.append({"path": rel, "sha256": HASH_UNREADABLE,
                          "hash_mode": SENTINEL_TYPE})
            skipped.append(rel)
    return files, skipped


def worktree_staleness(root: Path, unit: str, paths: list[str] | None = None) -> dict:
    """审查落盘 / verify / finish 共用的陈旧锚载荷（不参与 receipt）。"""
    root = root.resolve()
    if paths is None:
        paths = task_paths(root, unit)
    status_map = {path: xy for xy, path in status_entries(root)}
    files, skipped = digest(root, scope_paths(root, unit, paths), status_map=status_map)
    return {
        "sha256": scope_digest(files),
        "files": files,
        "excluded_prefixes": excluded_prefixes(root, unit),
        "skipped_unsupported": skipped,
        "computed_at": now_iso(),
    }
