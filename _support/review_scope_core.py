#!/usr/bin/env python3
"""共享内核 —— 审查范围内容封口 + apply 基线（RFC-20261103-01）。

给实例⑤的 `review.json` v4 提供**内容锚**：不是「CLI 说审了这些路径」，而是
「这些路径在报告落盘时的内容摘要」。同一套机器同时服务 apply 起始脏工作区基线
（A4）：只记录、只告警，不阻断执行层的 apply 边界。

逐文件身份 = 内容摘要 + Git 文件模式：scope 契约 v2 的索引 / 提交来源条目（以及已钉住
提交 `head` 的工作树来源条目）带 `git_mode`（取自索引条目或提交树，删除记 `000000`）；
未钉住 `head` 的工作树来源不从文件系统权限位推断。旧清单的条目没有该键，按原投影
读取与复算；文件模式是否有审查锚由收口封口门判。

纯标准库。路径只接受项目根内的相对路径；哈希按 1 MiB 分块流式读取；
超过 `MAX_HASH_BYTES` 的文件退化为 `size_mtime` 模式并显式标注，不冒充逐字节封口。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from _support.win_compat import is_any_absolute

SCHEMA_VERSION = 1
MANIFEST_SCHEMA_VERSION = 2
MAX_HASH_BYTES = 10 * 1024 * 1024
HASH_SHA256 = "sha256"
HASH_SIZE_MTIME = "size_mtime"
HASH_ABSENT = "absent"
GIT_MODE_KEY = "git_mode"
GIT_MODE_ABSENT = "000000"  # 删除侧的确定标记（与 `git diff --raw` 的缺省侧一致）
GIT_SOURCES = ("index", "commit")
UNIT_RE_STR = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"
INDEX_HEAD = "INDEX"


class ScopeError(Exception):
    """输入/路径/状态错误（调用方按 exit 2 处理）。"""


class ScopePathError(ScopeError):
    """输入路径非法，或在声明的内容来源中确实不存在。"""


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def normalize_rel(root: Path, raw: object) -> str:
    """项目根内相对路径；拒绝绝对路径、`..` 与逃逸到根外的解析结果。"""
    s = str(raw or "").strip().replace("\\", "/")
    if not s:
        raise ScopePathError("路径为空")
    p = Path(s)
    if is_any_absolute(s) or p.is_absolute():
        raise ScopePathError(f"不接受绝对路径：{s}")
    if ".." in p.parts:
        raise ScopePathError(f"不接受 `..`：{s}")
    if s.startswith("./"):
        s = s[2:]
    target = (root / s).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ScopePathError(f"路径逃逸项目根：{s}")
    return s


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(root: Path, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(["git", *args], cwd=str(root), capture_output=True, timeout=timeout)


def normalize_tree_root(root: Path, raw: object) -> str:
    """树根（清单根内相对路径）；`.` 表示清单根本身。"""
    s = str(raw or "").strip().replace("\\", "/")
    if s in ("", "."):
        return "."
    s = normalize_rel(root, s).rstrip("/")
    if not s or s == ".":
        return "."
    return s


def tree_abs(root: Path, tree_root: str) -> Path:
    root = root.resolve()
    return root if tree_root == "." else (root / tree_root).resolve()


def split_tree_path(path: str, trees: list[dict]) -> tuple[str, str]:
    """root-relative 路径归到最长路径段前缀树，返回 `(tree_root, tree_rel)`。"""
    best: tuple[int, str] | None = None
    for tree in trees:
        tr = str(tree.get("root") or "")
        if tr == "." or path == tr or path.startswith(tr + "/"):
            rank = 0 if tr == "." else len(tr)
            if best is None or rank > best[0]:
                best = (rank, tr)
    if best is None:
        raise ScopeError(f"路径不属于任何声明树：{path}")
    tr = best[1]
    if tr == ".":
        return ".", path
    if path == tr:
        raise ScopeError(f"路径是树根目录本身，不是文件：{path}")
    return tr, path[len(tr) + 1:]


def tree_excluded_prefixes(trees: list[dict]) -> dict[str, list[str]]:
    """每棵树的树内相对排除前缀：仅剔除严格位于该树内部的其它声明树根。"""
    roots = [str(t.get("root") or ".") for t in trees]
    out: dict[str, list[str]] = {}
    for tr in roots:
        items: list[str] = []
        for other in roots:
            if other == tr or other == ".":
                continue
            if tr == ".":
                items.append(other + "/")
            elif other.startswith(tr + "/"):
                items.append(other[len(tr) + 1:] + "/")
        out[tr] = sorted(set(items))
    return out


def _resolve_commit(path: Path, ref: str, *, allow_unborn_head: bool = False) -> str:
    try:
        pr = _git(path, "rev-parse", "--verify", f"{ref}^{{commit}}")
    except (OSError, subprocess.SubprocessError) as exc:
        raise ScopeError(f"无法解析 {path} 的 {ref}：{exc}") from exc
    if pr.returncode == 0:
        oid = pr.stdout.decode("ascii", "replace").strip()
        if re.fullmatch(r"[0-9a-f]{40}", oid):
            return oid
        raise ScopeError(f"无法解析 {path} 的 {ref} 为 40 位提交 OID：{oid!r}")
    if allow_unborn_head and ref == "HEAD":
        sym = _git(path, "symbolic-ref", "-q", "HEAD")
        if sym.returncode == 0 and sym.stdout.strip():
            return ""
    detail = pr.stderr.decode("utf-8", "replace").strip()
    raise ScopeError(f"无法解析 {path} 的 {ref} 为提交：{detail or 'rev-parse 失败'}")


def validate_scope_trees(root: Path, trees: list[dict]) -> None:
    """现场层树根校验：目录存在、非符号链接、是独立的 git 仓根（根树非 git 仅 worktree 允许）。"""
    root = root.resolve()
    for tree in trees:
        tr = str(tree.get("root") or ".")
        abs_path = tree_abs(root, tr)
        if not abs_path.is_relative_to(root):
            raise ScopeError(f"树根逃逸清单根：{tr}")
        if abs_path.is_symlink():
            raise ScopeError(f"树根不接受符号链接：{tr}")
        if not abs_path.is_dir():
            raise ScopeError(f"树根目录不存在：{tr}")
        try:
            pr = _git(abs_path, "rev-parse", "--show-toplevel")
        except (OSError, subprocess.SubprocessError) as exc:
            raise ScopeError(f"读取树根 {tr} 的 git 顶层失败：{exc}") from exc
        if pr.returncode == 0:
            top = Path(pr.stdout.decode("utf-8", "replace").strip()).resolve()
            if top != abs_path:
                raise ScopeError(f"树根 {tr} 不是独立 git 仓根（顶层={top}）")
            continue
        if tr == "." and tree.get("hash_source") == "worktree":
            continue
        raise ScopeError(f"树根 {tr} 不是 git 仓根")


def pin_trees(root: Path, specs: list[str | dict], *, base: str | None = None,
              head: str | None = None, hash_source: str | None = None) -> list[dict]:
    """把树根/ref 钉成 v2 `trees[]`（每棵 40 位 commit OID；index 的 head='INDEX'）。"""
    root = root.resolve()
    raw_specs: list[dict] = []
    for spec in specs or []:
        if isinstance(spec, str):
            raw_specs.append({"root": spec})
        elif isinstance(spec, dict):
            raw_specs.append(dict(spec))
        else:
            raise ScopeError(f"树声明形态非法：{spec!r}")
    if not raw_specs:
        raw_specs = [{"root": "."}]
    # `.` 恒在首位；显式树去重；`--tree .` 只保留根树
    by_root: dict[str, dict] = {}
    for spec in raw_specs:
        tr = normalize_tree_root(root, spec.get("root"))
        if tr not in by_root:
            by_root[tr] = spec
    by_root.setdefault(".", {"root": "."})
    ordered = [by_root["."]] + [by_root[k] for k in sorted(k for k in by_root if k != ".")]

    inferred = {s.get("hash_source") for s in ordered if isinstance(s.get("hash_source"), str)}
    if len(inferred) > 1:
        raise ScopeError(f"同一清单的树 hash_source 不一致：{sorted(inferred)}")
    hs = hash_source or (next(iter(inferred)) if inferred else "worktree")
    if hs not in ("worktree", "index", "commit"):
        raise ScopeError(f"未知 hash_source：{hs}")
    if inferred and hash_source is not None and hs not in inferred:
        raise ScopeError(f"树声明 hash_source 与显式值冲突：{sorted(inferred)} vs {hash_source}")
    validate_scope_trees(root, [{"root": normalize_tree_root(root, s.get("root")),
                                 "hash_source": s.get("hash_source") or hs} for s in ordered])

    pinned: list[dict] = []
    for spec in ordered:
        tr = normalize_tree_root(root, spec.get("root"))
        abs_path = tree_abs(root, tr)
        base_ref = spec.get("base_ref")
        head_ref = spec.get("head_ref")
        if base_ref is None:
            base_ref = base if base is not None else ("HEAD" if hs == "index" else "")
        if head_ref is None:
            if hs == "index":
                head_ref = INDEX_HEAD
            elif head is not None:
                head_ref = head
            else:
                head_ref = ""
        base_ref = str(base_ref or "")
        head_ref = str(head_ref or "")
        is_git = True
        try:
            is_git = _git(abs_path, "rev-parse", "--show-toplevel").returncode == 0
        except (OSError, subprocess.SubprocessError):
            is_git = False
        if not is_git:
            if tr != "." or hs != "worktree" or base_ref or head_ref:
                raise ScopeError(f"非 git 根树只允许根树 worktree 且无 refs：{tr}")
            base_oid = head_oid = ""
        else:
            base_oid = ""
            if base_ref:
                if base_ref == INDEX_HEAD:
                    raise ScopeError(f"树 {tr} 的 base_ref 不能是 INDEX")
                base_oid = _resolve_commit(abs_path, base_ref, allow_unborn_head=base_ref == "HEAD")
            if hs == "index":
                if head_ref != INDEX_HEAD:
                    raise ScopeError(f"树 {tr} 的 index 模式 head_ref 必须为 INDEX，当前 {head_ref!r}")
                head_oid = INDEX_HEAD
            else:
                if head_ref == INDEX_HEAD:
                    raise ScopeError(f"树 {tr} 的 {hs} 模式不接受 head_ref=INDEX")
                if hs == "commit" and not head_ref:
                    raise ScopeError(f"树 {tr} 的 commit 模式缺 head_ref")
                head_oid = _resolve_commit(abs_path, head_ref) if head_ref else ""
        pinned.append({"root": tr, "hash_source": hs, "base": base_oid,
                       "base_ref": base_ref, "head": head_oid, "head_ref": head_ref})
    return pinned


def _infer_prior_roots(prior_scope: dict | None) -> list[str]:
    if not isinstance(prior_scope, dict):
        return []
    scope = prior_scope.get("review_scope") if isinstance(prior_scope.get("review_scope"), dict) else prior_scope
    trees = scope.get("trees") if isinstance(scope, dict) else None
    if not isinstance(trees, list):
        return []
    roots: list[str] = []
    for tree in trees:
        if not isinstance(tree, dict) or not isinstance(tree.get("root"), str):
            return []
        roots.append(tree["root"])
    return roots


def resolve_review_trees(root: Path, explicit: list[str] | None = None, *,
                         prior_scope: dict | None = None,
                         paths: list[str] | None = None,
                         status_probe: object | None = None) -> list[str]:
    """树集合单源解析：显式 `[.]∪explicit` ＞ solution 声明 ＞ prior 回退 ＞ `[.]`。"""
    del status_probe  # 现场探测由调用方/validate_scope_trees 做；接口保留给消费者统一传参
    root = root.resolve()
    if explicit:
        roots = {"."}
        for raw in explicit:
            roots.add(normalize_tree_root(root, raw))
        return ["."] + sorted(r for r in roots if r != ".")
    manifest = root / "atlas.solution.yaml"
    if manifest.is_file():
        try:
            from _support.solution import SolutionError, load_manifest_lenient
        except Exception as exc:  # noqa: BLE001 —— 装配缺 solution 模块按声明不可解析
            raise ScopeError(f"无法载入 solution 解析器：{exc}") from exc
        try:
            data = load_manifest_lenient(root)
        except SolutionError as exc:
            raise ScopeError(f"atlas.solution.yaml 解析失败：{exc}") from exc
        members = data.get("members") if isinstance(data, dict) else None
        if not isinstance(members, list) or not members:
            raise ScopeError("atlas.solution.yaml members 为空")
        roots = {"."}
        for item in members:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                raise ScopeError("atlas.solution.yaml members[].path 非法")
            tr = normalize_tree_root(root, item["path"])
            abs_path = tree_abs(root, tr)
            # 声明成员缺席/非 git：无路径引用时按 fresh clone 跳过；被引用则报错
            referenced = any(p == tr or p.startswith(tr + "/") for p in (paths or []))
            is_git = False
            if abs_path.is_dir() and not abs_path.is_symlink():
                try:
                    is_git = _git(abs_path, "rev-parse", "--show-toplevel").returncode == 0
                except (OSError, subprocess.SubprocessError):
                    is_git = False
            if not is_git:
                if referenced:
                    raise ScopeError(f"solution 成员树不可用且被路径引用：{tr}")
                continue
            roots.add(tr)
        return ["."] + sorted(r for r in roots if r != ".")
    prior_roots = _infer_prior_roots(prior_scope)
    if prior_roots:
        roots = {"."}
        for raw in prior_roots:
            roots.add(normalize_tree_root(root, raw))
        return ["."] + sorted(r for r in roots if r != ".")
    return ["."]


def git_status_map(root: Path) -> dict[str, str]:
    """`git status --porcelain -z --no-renames` → {path: XY}；非 git 仓返回空表（状态只作人读）。

    `--no-renames`：改名折叠会把旧路径藏进 `R new\\0old` 的裸原路径记录（旧路径不在表内
    ⇒ 暂存删除被当成「索引里不存在」）；关闭后改名两侧分别报 `A new` / `D old`。
    同路径多条记录（`git rm --cached`：索引 `D` + 工作树 `??`）保留非 `??` 状态。
    """
    try:
        out = _git(root, "status", "--porcelain", "-z", "--untracked-files=all",
                   "--no-renames")
    except (OSError, subprocess.SubprocessError):
        return {}
    if out.returncode != 0:
        return {}
    raw = out.stdout.decode("utf-8", errors="surrogateescape")
    records = raw.split("\0")
    result: dict[str, str] = {}
    i = 0
    while i < len(records):
        rec = records[i]
        if not rec:
            i += 1
            continue
        if len(rec) < 4:
            i += 1
            continue
        xy, path = rec[:2], rec[3:]
        key = path.replace("\\", "/")
        code = xy.strip() or "clean"
        if code != "??" or key not in result:
            result[key] = code
        if xy[:1] in ("R", "C") or xy[1:2] in ("R", "C"):
            # `-z` 的 rename/copy：下一条是原路径，不属于当前条目（`--no-renames` 下不出现）
            i += 2
        else:
            i += 1
    return result


def _show_blob(root: Path, spec: str) -> subprocess.CompletedProcess[bytes]:
    return _git(root, "show", spec)


def _entry_git_mode(root: Path, hash_source: str, head: str | None, rel: str) -> str:
    """索引 / 提交树里该路径的 Git 文件模式；只读 Git 对象，不看工作树权限位。"""
    if hash_source == "index":
        pr = _git(root, "ls-files", "--stage", "-z", "--", f":(literal){rel}")
    else:
        pr = _git(root, "ls-tree", "-z", head or "HEAD", "--", f":(literal){rel}")
    first = pr.stdout.decode("utf-8", "surrogateescape").split("\0", 1)[0] if pr.returncode == 0 else ""
    meta = first.split("\t", 1)[0].split(" ") if first else []
    if len(meta) != 3:
        raise ScopeError(f"{hash_source} 条目模式不可读：{rel}")
    return meta[0]


def _worktree_head_git_mode(root: Path, head: str, rel: str) -> str | None:
    """工作树源已钉住提交 `head` 时，只读该提交树的 Git 文件模式；路径不在 `head` 返回 None。"""
    pr = _git(root, "ls-tree", "-z", head, "--", f":(literal){rel}")
    if pr.returncode != 0:
        raise ScopeError(f"提交树 {head[:12]} 模式不可读：{rel}")
    if not pr.stdout:
        return None
    first = pr.stdout.decode("utf-8", "surrogateescape").split("\0", 1)[0]
    meta = first.split("\t", 1)[0].split(" ") if first else []
    if len(meta) != 3:
        raise ScopeError(f"提交树 {head[:12]} 条目模式不可读：{rel}")
    return meta[0]


def _base_blob(root: Path, base: str, rel: str) -> bytes | None:
    """读 `<base>:<rel>`；返回 None = 基线里没有该路径；基线对象不可读 ⇒ ScopeError。"""
    if not base:
        raise ScopeError(f"删除条缺少基线 OID：{rel}")
    pr = _show_blob(root, f"{base}:{rel}")
    if pr.returncode == 0:
        return pr.stdout
    # 列树成功且无条目才证明路径不存在；有条目但读不出 blob 属于 Git 错误。
    listing = _git(root, "ls-tree", "-z", base, "--", f":(literal){rel}")
    if listing.returncode != 0 or listing.stdout:
        raise ScopeError(f"基线对象不可读或不存在：{base}（{rel}）")
    return None


def base_blob_sha256(root: Path, base: str, rel: str) -> str | None:
    """复算指定基线的文件内容锚，路径在基线中缺席时返回 None。"""
    try:
        blob = _base_blob(root, base, rel)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ScopeError(f"读取基线对象失败：{base}（{rel}）：{exc}") from exc
    return hashlib.sha256(blob).hexdigest() if blob is not None else None


def entry_for(root: Path, rel: str, status_map: dict[str, str] | None = None, *,
              hash_source: str = "worktree", head: str | None = None,
              base: str | None = None, schema_version: int = 1) -> dict:
    """单个路径的内容条目。删除 ⇒ `absent`；大文件 ⇒ `size_mtime`。

    `schema_version=2` 时删除条必须能读到基线 blob 并写 `base_sha256`；v1 分支
    逐字保留第一块行为（删除条无基线锚）。v2 的索引 / 提交来源另带 `git_mode`
    （删除记 `000000`）；v1 与工作树来源不带该键。
    """
    rel = normalize_rel(root, rel)
    p = root / rel
    status = (status_map or {}).get(rel, "clean")
    if hash_source not in ("worktree", "index", "commit"):
        raise ScopeError(f"未知 hash_source：{hash_source}")
    if schema_version not in (1, 2):
        raise ScopeError(f"未知 scope schema_version：{schema_version}")
    with_git_mode = schema_version == 2 and (
        hash_source in GIT_SOURCES
        or (hash_source == "worktree" and bool(head) and head != INDEX_HEAD))

    def _deleted() -> dict:
        item = {"path": rel, "status": "D", "sha256": HASH_ABSENT,
                "size": 0, "hash_mode": HASH_ABSENT}
        if schema_version == 2:
            base_sha256 = base_blob_sha256(root, base or "", rel)
            if base_sha256 is None:
                raise ScopePathError(f"基线中不存在删除路径：{rel}（base={base or '<empty>'}）")
            item["base_sha256"] = base_sha256
        if with_git_mode:
            item[GIT_MODE_KEY] = GIT_MODE_ABSENT
        return item

    if hash_source == "worktree":
        if not p.exists():
            if status.startswith("D") or (len(status) > 1 and status[1] == "D"):
                return _deleted()
            if base:
                blob = _base_blob(root, base, rel)
                if blob is not None:
                    return _deleted()
            raise ScopePathError(f"文件不存在：{rel}")
        if p.is_symlink():
            raise ScopePathError(f"不接受符号链接：{rel}")
        if p.is_dir():
            raise ScopePathError(f"不接受目录：{rel}")
        st = p.stat()
        if st.st_size > MAX_HASH_BYTES:
            item = {"path": rel, "status": status,
                    "sha256": f"{HASH_SIZE_MTIME}:{st.st_size}:{st.st_mtime_ns}",
                    "size": st.st_size, "hash_mode": HASH_SIZE_MTIME}
        else:
            item = {"path": rel, "status": status, "sha256": sha256_file(p),
                    "size": st.st_size, "hash_mode": HASH_SHA256}
        if with_git_mode:
            try:
                git_mode = _worktree_head_git_mode(root, head or "", rel)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ScopeError(f"读取提交树条目模式失败：{rel}（{exc}）") from exc
            if git_mode is not None:
                item[GIT_MODE_KEY] = git_mode
        return item
    if hash_source == "index":
        spec = f":{rel}"
    else:
        if not head:
            raise ScopeError(f"commit 模式缺 head：{rel}")
        spec = f"{head}:{rel}"
    try:
        result = _show_blob(root, spec)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ScopeError(f"读取 {hash_source} blob 失败：{rel}（{exc}）") from exc
    if result.returncode != 0:
        if schema_version == 1:
            if status.startswith("D") or (len(status) > 1 and status[1] == "D"):
                return _deleted()
            raise ScopeError(f"{hash_source} 中文件不存在：{rel}")
        if hash_source == "index":
            listing = _git(root, "ls-files", "--stage", "-z", "--", f":(literal){rel}")
            if listing.returncode != 0 or listing.stdout:
                raise ScopeError(f"索引对象不可读：{rel}")
            if status.startswith("D") or (len(status) > 1 and status[1] == "D"):
                return _deleted()
            # 状态干净但索引无该路径：可能是审后已提交的删除（index 报告复算）
            blob = _base_blob(root, base, rel) if base else None
            if blob is not None:
                return _deleted()
            raise ScopePathError(f"文件在索引与基线均不存在：{rel}")
        if hash_source == "commit":
            blob = _base_blob(root, base or "", rel)
            if blob is not None:
                return _deleted()
            raise ScopeError(f"{hash_source} 中文件不存在：{rel}")
        raise ScopeError(f"{hash_source} 中文件不存在：{rel}")
    item = {"path": rel, "status": status,
            "sha256": hashlib.sha256(result.stdout).hexdigest(),
            "size": len(result.stdout), "hash_mode": HASH_SHA256}
    if with_git_mode:
        try:
            item[GIT_MODE_KEY] = _entry_git_mode(root, hash_source, head, rel)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ScopeError(f"读取 {hash_source} 条目模式失败：{rel}（{exc}）") from exc
    return item


def scope_digest(files: list[dict]) -> str:
    """内容摘要：只哈希 `path + sha256 + hash_mode`，不掺 git 状态与 size（防状态噪声抖动）。

    大文件 `size_mtime` 模式的 `sha256` 字段已含 size + mtime_ns，仍参与哈希，
    但报告里 `hash_mode=size_mtime` 会显式标注「不可逐字节复算」。
    """
    lines: list[str] = []
    for item in sorted(files, key=lambda x: x["path"]):
        lines.append(f"{item['path']}\0{item['sha256']}\0{item.get('hash_mode', HASH_SHA256)}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def build_manifest(root: Path, paths: list[str], *, base: str | None = None,
                   head: str | None = None, hash_source: str | None = None,
                   trees: list | None = None, pin_refs: bool = True,
                   schema_version: int | None = None,
                   review_rounds: dict[str, int] | None = None,
                   round_no: int | None = None) -> dict:
    """构建内容清单。`trees=None` 走 v1；给出 `trees` 走 scope 契约 v2。"""
    root = root.resolve()
    if trees is None:
        hs = hash_source or "worktree"
        normalized = sorted({normalize_rel(root, p) for p in paths})
        if not normalized:
            raise ScopeError("实审集为空：至少给一个 reviewed file")
        if hs not in ("worktree", "index", "commit"):
            raise ScopeError(f"未知 hash_source：{hs}")
        status_map = git_status_map(root)
        files = [entry_for(root, p, status_map, hash_source=hs, head=head, base=base)
                 for p in normalized]
        return {
            "schema_version": SCHEMA_VERSION,
            "generated_at": now_iso(),
            "root": str(root),
            "base": (base or "").strip(),
            "head": (head or "").strip(),
            "hash_source": hs,
            "files": files,
            "scope_sha256": scope_digest(files),
        }

    if schema_version not in (None, 2):
        raise ScopeError(f"带 trees 只支持 scope 契约 v2，不支持 schema_version={schema_version}")
    if pin_refs:
        pinned = pin_trees(root, trees, base=base, head=head, hash_source=hash_source)
    else:
        if not isinstance(trees, list) or not trees:
            raise ScopeError("pin_refs=False 需要非空、已钉住的 trees")
        pinned = [dict(t) for t in trees if isinstance(t, dict)]
        if len(pinned) != len(trees):
            raise ScopeError("trees 元素必须为对象")
        for t in pinned:
            for key in ("root", "hash_source", "base", "base_ref", "head", "head_ref"):
                if key not in t or not isinstance(t[key], str):
                    raise ScopeError(f"已钉住树缺字符串键 {key}：{t!r}")
    hs_set = {t["hash_source"] for t in pinned}
    if len(hs_set) != 1:
        raise ScopeError(f"同一清单的树 hash_source 不一致：{sorted(hs_set)}")
    hs = next(iter(hs_set))
    if hs not in ("worktree", "index", "commit"):
        raise ScopeError(f"未知 hash_source：{hs}")
    normalized = sorted({normalize_rel(root, p) for p in paths})
    if not normalized:
        raise ScopeError("实审集为空：至少给一个 reviewed file")
    status_maps: dict[str, dict[str, str]] = {}
    files: list[dict] = []
    for path in normalized:
        tr, rel = split_tree_path(path, pinned)
        tree = next(t for t in pinned if t["root"] == tr)
        if tr not in status_maps:
            status_maps[tr] = git_status_map(tree_abs(root, tr))
        item = entry_for(
            tree_abs(root, tr), rel, status_maps[tr], hash_source=hs,
            head=tree.get("head") or None, base=tree.get("base") or None,
            schema_version=2,
        )
        item["path"] = path
        item["tree"] = tr
        files.append(item)
    files.sort(key=lambda x: x["path"])
    rr_map = review_rounds or {}
    for item in files:
        if item["path"] in rr_map:
            item["review_round"] = rr_map[item["path"]]
        elif round_no is not None:
            item["review_round"] = round_no
    from _support import review_policy
    errs = review_policy.validate_scope_trees_shape(pinned, files)
    if errs:
        raise ScopeError("scope v2 形态非法：" + "；".join(errs[:5]))
    first = pinned[0]
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "generated_at": now_iso(),
        "root": str(root),
        "base": first.get("base", ""),
        "base_ref": first.get("base_ref", ""),
        "head": first.get("head", ""),
        "head_ref": first.get("head_ref", ""),
        "hash_source": hs,
        "trees": pinned,
        "files": files,
        "scope_sha256": review_policy.manifest_digest(pinned, files),
    }


def load_manifest(path: Path, *, root: Path | None = None) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScopeError(f"读 scope manifest {path} 失败：{exc}")
    if not isinstance(data, dict):
        raise ScopeError(f"{path} 顶层不是 JSON 对象")
    schema = data.get("schema_version", 1)
    if type(schema) is not int or schema not in (1, 2):
        raise ScopeError(f"{path} schema_version 非法：{schema!r}")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ScopeError(f"{path} 缺非空 files[]")
    if schema == 2:
        trees = data.get("trees")
        if not isinstance(trees, list) or not trees:
            raise ScopeError(f"{path} scope v2 缺非空 trees[]")
        if not isinstance(data.get("scope_sha256"), str) or not data["scope_sha256"].strip():
            raise ScopeError(f"{path} 缺 scope_sha256")
        from _support import review_policy
        errs = review_policy.validate_scope_trees_shape(trees, files)
        if errs:
            raise ScopeError(f"{path} scope v2 形态非法：" + "；".join(errs[:5]))
        digest = review_policy.manifest_digest(trees, files)
        if digest != data["scope_sha256"]:
            raise ScopeError(f"{path} scope v2 内部摘要不一致（scope_sha256 与 trees/files 不匹配）")
        first = trees[0]
        for key in ("base", "base_ref", "head", "head_ref", "hash_source"):
            if key in data and data.get(key) != first.get(key):
                raise ScopeError(f"{path} 顶层 {key} 与 trees[0] 不一致")
        if root is not None:
            if str(Path(str(data.get("root") or "")).resolve()) != str(Path(root).resolve()):
                raise ScopeError(f"{path} root 与实参不一致：{data.get('root')} vs {root}")
            validate_scope_trees(Path(root), trees)
        return data
    for i, item in enumerate(files):
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not item["path"].strip():
            raise ScopeError(f"{path} files[{i}] 缺 path")
        if not isinstance(item.get("sha256"), str) or not item["sha256"].strip():
            raise ScopeError(f"{path} files[{i}] 缺 sha256")
    if not isinstance(data.get("scope_sha256"), str) or not data["scope_sha256"].strip():
        raise ScopeError(f"{path} 缺 scope_sha256")
    return data


def verify_manifest(root: Path, manifest: dict) -> tuple[bool, dict, list[str]]:
    """按 manifest 重算当前内容，返回 (ok, current_manifest, diffs)。"""
    schema = manifest.get("schema_version", 1)
    root = root.resolve()
    if schema == 1:
        paths = [item["path"] for item in manifest["files"]]
        current = build_manifest(root, paths, base=manifest.get("base"), head=manifest.get("head"),
                                 hash_source=manifest.get("hash_source", "worktree"))
        diffs: list[str] = []
        before = {item["path"]: item for item in manifest["files"]}
        after = {item["path"]: item for item in current["files"]}
        for path in sorted(set(before) | set(after)):
            if path not in after:
                diffs.append(f"{path}：当前不可读/不存在")
            elif path not in before:
                diffs.append(f"{path}：不在原清单")
            elif before[path].get("sha256") != after[path].get("sha256"):
                diffs.append(f"{path}：内容已变化")
        ok = current["scope_sha256"] == manifest["scope_sha256"] and not diffs
        return ok, current, diffs

    if schema != 2:
        raise ScopeError(f"未知 scope schema_version：{schema!r}")
    trees = manifest.get("trees")
    if not isinstance(trees, list) or not trees:
        raise ScopeError("scope v2 manifest 缺 trees")
    validate_scope_trees(root, trees)
    paths = [item["path"] for item in manifest["files"]]
    rounds = {item["path"]: item["review_round"] for item in manifest["files"]
              if isinstance(item.get("review_round"), int) and not isinstance(item.get("review_round"), bool)}
    current = build_manifest(root, paths, trees=trees, pin_refs=False,
                             hash_source=manifest.get("hash_source", "worktree"),
                             review_rounds=rounds, round_no=None)
    recorded_items = {item["path"]: item for item in manifest["files"]}
    if any(GIT_MODE_KEY not in b for b in recorded_items.values()):
        # 旧清单按原投影读：记录条目没锚文件模式 ⇒ 当前条目去掉该键再比、再取摘要
        # （不把当前模式补成旧记录的证明；是否有模式审查锚归收口封口门判）。
        aligned = [
            {k: v for k, v in a.items() if k != GIT_MODE_KEY}
            if isinstance(recorded_items.get(a["path"]), dict)
            and GIT_MODE_KEY not in recorded_items[a["path"]] else a
            for a in current["files"]]
        current["files"] = aligned
        from _support import review_policy
        current["scope_sha256"] = review_policy.manifest_digest(trees, aligned)
    diffs = []
    before = {item["path"]: item for item in manifest["files"]}
    after = {item["path"]: item for item in current["files"]}
    for path in sorted(set(before) | set(after)):
        if path not in after:
            diffs.append(f"{path}：当前不可读/不存在")
        elif path not in before:
            diffs.append(f"{path}：不在原清单")
        else:
            b, a = before[path], after[path]
            if (b.get("sha256") == a.get("sha256") and b.get(GIT_MODE_KEY) is not None
                    and b.get(GIT_MODE_KEY) != a.get(GIT_MODE_KEY)):
                diffs.append(f"{path}：文件模式已变（{b[GIT_MODE_KEY]} → {a.get(GIT_MODE_KEY)}）")
                continue
            changed = [k for k in ("sha256", "hash_mode", "tree", "base_sha256", GIT_MODE_KEY)
                       if b.get(k) != a.get(k)]
            if changed:
                diffs.append(f"{path}：内容或锚已变化（{','.join(changed)}）")
    if current.get("scope_sha256") != manifest.get("scope_sha256") and not diffs:
        diffs.append("scope_sha256 不一致")
    ok = current.get("scope_sha256") == manifest.get("scope_sha256") and not diffs
    return ok, current, diffs


def prior_round_scopes(report_dir: Path, unit: str, below_round: int) -> dict[int, dict[str, dict]]:
    """round < below_round 各轮 findings 的 review_scope 锚（issue #112 继承读面）。

    每项返回 `{"sha256", "base_sha256", "tree"}`，条目带文件模式时另含 `git_mode`；
    v1 条目 `base_sha256=None, tree="."`。
    """
    findings = Path(report_dir) / "findings"
    if not findings.is_dir():
        return {}
    pat = re.compile(rf"{re.escape(unit)}\.r(\d+)\.json")
    result: dict[int, dict[str, dict]] = {}
    for path in findings.iterdir():
        m = pat.fullmatch(path.name)
        if not m:
            continue
        rnd = int(m.group(1))
        if rnd >= below_round:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        if isinstance(data.get("round"), int) and data["round"] != rnd:
            continue
        scope = data.get("review_scope")
        files = scope.get("files") if isinstance(scope, dict) else None
        if not isinstance(files, list):
            continue
        entries: dict[str, dict] = {}
        for item in files:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str) \
                    or not isinstance(item.get("sha256"), str):
                continue
            entries[item["path"]] = {
                "sha256": item["sha256"],
                "base_sha256": item.get("base_sha256"),
                "tree": item.get("tree", "."),
                **({GIT_MODE_KEY: item[GIT_MODE_KEY]} if GIT_MODE_KEY in item else {}),
            }
        if entries:
            result[rnd] = entries
    return dict(sorted(result.items()))


def atomic_write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _unit(unit: str) -> str:
    if not re.fullmatch(UNIT_RE_STR, unit or ""):
        raise ScopeError(f"unit「{unit}」含文件名不安全字符")
    return unit


def baseline_path(root: Path, unit: str) -> Path:
    return root / ".atlas" / "runs" / _unit(unit) / "apply-baseline.json"


def baseline_begin(root: Path, unit: str) -> dict:
    root = root.resolve()
    unit = _unit(unit)
    status_map = git_status_map(root)
    files = [entry_for(root, p, status_map) for p in sorted(status_map)]
    data = {"schema_version": SCHEMA_VERSION, "unit": unit, "created_at": now_iso(),
            "root": str(root), "files": files,
            "scope_sha256": scope_digest(files) if files else ""}
    atomic_write_json(baseline_path(root, unit), data)
    return data


def baseline_check(root: Path, unit: str, changed_files: list[str] | None = None) -> dict:
    root = root.resolve()
    unit = _unit(unit)
    path = baseline_path(root, unit)
    changed = {normalize_rel(root, p) for p in (changed_files or [])}
    if not path.is_file():
        return {"status": "WARN", "unit": unit, "detail": "基线缺失（未 begin）",
                "baseline": str(path), "overlap": [], "new_dirty": [],
                "changed_existing": [], "cleared_baseline": [], "unchanged": []}
    try:
        before = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "WARN", "unit": unit, "detail": f"基线不可读：{exc}",
                "baseline": str(path), "overlap": [], "new_dirty": [],
                "changed_existing": [], "cleared_baseline": [], "unchanged": []}
    before_map = {item["path"]: item for item in before.get("files", [])
                  if isinstance(item, dict) and isinstance(item.get("path"), str)}
    status_map = git_status_map(root)
    current_map: dict[str, dict] = {}
    for p in sorted(status_map):
        try:
            current_map[p] = entry_for(root, p, status_map)
        except ScopeError:
            continue
    unchanged = {p for p in set(before_map) & set(current_map)
                 if before_map[p].get("sha256") == current_map[p].get("sha256")}
    new_dirty = sorted(set(current_map) - set(before_map))
    changed_existing = sorted(p for p in set(before_map) & set(current_map)
                              if before_map[p].get("sha256") != current_map[p].get("sha256"))
    # 基线内既有脏改动「从 status 消失」（被提交/还原）且又出现在本次改动里：
    # 无法区分是「本次把它提交了」还是「本次改了同路径」，仍算重叠（只 WARN）。
    cleared = sorted((set(before_map) - set(current_map)) & changed)
    overlap = sorted((set(new_dirty) | set(changed_existing) | set(cleared)) & changed)
    status = "WARN" if overlap else "PASS"
    return {"status": status, "unit": unit,
            "detail": ("与本次改动重叠，无法区分本次改动与既有脏改动" if overlap
                       else f"未变化基线 {len(unchanged)} 个；新增/变化 {len(new_dirty) + len(changed_existing)} 个"),
            "baseline": str(path), "overlap": overlap,
            "new_dirty": new_dirty, "changed_existing": changed_existing,
            "cleared_baseline": cleared, "unchanged": sorted(unchanged)}
