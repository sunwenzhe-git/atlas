#!/usr/bin/env python3
"""产品事实落点迁移：`<资产根>/prd/` → `<资产根>/facts/`（#103）。

默认**只预览**；显式 `--apply` 才写盘。迁移只搬运**当前仓**的产品事实资产并更新
可确定的现行引用；历史审查证据（reviews / archive / atlas-reports）、任务卡正文
与提交绑定的旧证据不重写。嵌套 Git 仓与 `atlas.solution.yaml` 声明的成员仓
不读取、不改写——成员仓迁移需逐仓单独执行；父仓 ac-crosswalk 的成员路径只随
成员仓实际落点同步，未迁移成员的行保持原路径。

用法：
    python3 scripts/atlas_facts_migrate.py --root <项目根>            # 预览
    python3 scripts/atlas_facts_migrate.py --root <项目根> --apply    # 执行
    python3 scripts/atlas_facts_migrate.py --root <项目根> --json     # 机读预览
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _support.layout import (  # noqa: E402
    FACTS_DIRNAME, FACTS_GLOBAL, FACTS_SUFFIX, LEGACY_PRD_DIRNAME,
    LEGACY_PRD_GLOBAL, LEGACY_PRD_SUFFIX, LayoutError, load_layout,
)


class MigrationError(ValueError):
    """迁移前置不满足（冲突 / 路径越界 / 目标非空）。"""


# 任意层级的这些目录 = 历史证据 / 任务卡正文 / 运行产物 / 历史报告，不属「现行引用」。
_REF_SKIP_MARKERS = (
    "/.git/", "/node_modules/", "/.atlas/", "/.atlas-evidence/",
    "/reviews/", "/archive/", "/atlas-reports/",
)
_REF_EXTENSIONS = {".md", ".yaml", ".yml", ".json", ".txt"}
_CROSSWALK_FILENAME = "ac-crosswalk.md"


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_skipped_ref(path: Path, root: Path) -> bool:
    slashed = f"/{_rel(root, path)}/"
    for marker in _REF_SKIP_MARKERS:
        if marker in slashed:
            return True
    return slashed == "/atlas.solution.lock.json/"


def _member_roots(root: Path) -> dict[str, Path] | None:
    """`atlas.solution.yaml` 的成员根（name → 路径）；无清单 ⇒ None（单仓迁移）。"""
    manifest = root / "atlas.solution.yaml"
    if not manifest.is_file():
        return None
    from _support.solution import SolutionError, parse_manifest_text

    # 旧仓也能迁移：只读成员边界，不要求清单已满足当前版本的全部校验。
    try:
        data = parse_manifest_text(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SolutionError) as exc:
        raise MigrationError(f"无法从 {manifest.name} 确定成员仓边界：{exc}") from exc
    members: dict[str, Path] = {}
    for member in data["members"]:
        path = Path(str(member.get("path") or "").strip())
        if not path.parts or path.is_absolute() or ".." in path.parts:
            raise MigrationError(f"{manifest.name} 的成员仓路径无效：{path}")
        members[str(member.get("name") or "").strip()] = root / path
    return members


def _check_move_boundary(root: Path, old: Path, new: Path, members: set[Path]) -> None:
    # 整目录搬迁也不能穿过成员边界，包括不参与引用扫描的历史目录。
    for member in members:
        if any(p.is_relative_to(member) or member.is_relative_to(p) for p in (old, new)):
            raise MigrationError(f"迁移目录与成员仓重叠：{_rel(root, member)}")
    for parent in old.parents:
        if parent == root:
            break
        if parent.is_symlink() or (parent / ".git").exists():
            raise MigrationError(f"资产根穿过 symlink 或嵌套仓：{_rel(root, parent)}")
    for directory in (old, new):
        nested = _nested_repo_at(directory)
        if nested is not None:
            raise MigrationError(f"迁移目录包含嵌套仓：{_rel(root, nested)}")


def _nested_repo_at(directory: Path) -> Path | None:
    """目录树里第一个嵌套 Git 仓的根（`.git` 目录，或 worktree/子模块的 `.git` 文件）。"""
    for base, dirs, files in os.walk(directory):
        if ".git" in dirs or ".git" in files:
            return Path(base)
        dirs[:] = [d for d in dirs if not (Path(base) / d).is_symlink()]
    return None


def _ref_candidates(root: Path, members: set[Path]) -> list[Path]:
    out: list[Path] = []
    for base, dirs, files in os.walk(root):
        # 成员仓与嵌套 Git 仓（.git 目录，或 worktree/子模块的 .git 文件）整棵不进
        # 候选；根仓自身的 .git 不算越界。
        if Path(base) != root and (Path(base) in members or ".git" in dirs or ".git" in files):
            dirs.clear()
            continue
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
        for name in files:
            path = Path(base) / name
            if path.suffix.lower() not in _REF_EXTENSIONS:
                continue
            if _is_skipped_ref(path, root):
                continue
            out.append(path)
    return sorted(out)


def _rewrite_refs(text: str, assets: str) -> tuple[str, list[str]]:
    """把现行引用里的旧产品事实路径替换为新路径。返回 (新文本, 变动说明)。"""
    old_dir = f"{assets}/{LEGACY_PRD_DIRNAME}"
    new_dir = f"{assets}/{FACTS_DIRNAME}"
    changes: list[str] = []
    patterns = [
        (re.compile(rf"(?P<base>{re.escape(old_dir)})/prd\.md"), new_dir + "/" + FACTS_GLOBAL),
        (re.compile(rf"(?P<base>{re.escape(old_dir)})/(?P<name>[A-Za-z0-9_.-]+)-prd\.md"),
         lambda m: f"{new_dir}/{m.group('name')}{FACTS_SUFFIX}"),
        (re.compile(rf"(?P<base>{re.escape(old_dir)})/"), new_dir + "/"),
        # 占位符形态（文档里的通用路径示例）
        (re.compile(r"(?P<base><(?:资产根|assets_root)>)/prd/"), r"\g<base>/facts/"),
        # 裸文件名（追溯总表 `auth-prd.md`）——`prd.md` 不在此列：任务卡正文不改。
        (re.compile(r"(?<![\w/.-])([A-Za-z0-9_.-]+)-prd\.md"),
         lambda m: f"{m.group(1)}{FACTS_SUFFIX}"),
    ]
    new = text
    for pat, repl in patterns:
        def sub(m):
            changes.append(m.group(0))
            return repl(m) if callable(repl) else repl
        new = pat.sub(sub, new)
    # 兜底：裸 `product/prd/<domain>-prd.md` 已在上面处理；只再处理明确的
    # `<assets>/prd/prd.md` 形态，避免误伤任务卡 `prd.md`。
    if new != text and not changes:
        changes.append("产品事实路径")
    return new, changes


_GLOBAL_MEMBER_PRD_RE = re.compile(
    rf"(?P<base>.*/|){re.escape(LEGACY_PRD_DIRNAME)}/{re.escape(LEGACY_PRD_GLOBAL)}")
_DOMAIN_MEMBER_PRD_RE = re.compile(
    rf"(?P<base>.*/|){re.escape(LEGACY_PRD_DIRNAME)}/(?P<name>.+?){re.escape(LEGACY_PRD_SUFFIX)}")


def _member_fact_candidate(prd: str) -> str | None:
    """旧落点的成员产品事实路径 → 新落点路径；非旧落点形态返回 None。"""
    m = _GLOBAL_MEMBER_PRD_RE.fullmatch(prd)
    if m:
        return f"{m.group('base')}{FACTS_DIRNAME}/{FACTS_GLOBAL}"
    m = _DOMAIN_MEMBER_PRD_RE.fullmatch(prd)
    if m:
        return f"{m.group('base')}{FACTS_DIRNAME}/{m.group('name')}{FACTS_SUFFIX}"
    return None


def _crosswalk_row(line: str) -> list[str] | None:
    """六列 crosswalk 表行；表头 / 分隔行的「成员」列查无此仓，自然放行不改。"""
    s = line.strip()
    if not (s.startswith("|") and s.endswith("|")):
        return None
    cells = [c.strip() for c in s[1:-1].split("|")]
    return cells if len(cells) == 6 else None


def _sync_crosswalk_row(line: str, cells: list[str],
                        member_roots: dict[str, Path]) -> tuple[str, bool]:
    """「成员产品事实」列是成员仓内相对路径：成员仓还在旧落点（或两落点都不在）
    时行保持原样；已迁到新落点才把该行同步过去。"""
    member_root = member_roots.get(cells[1].strip().strip("`").strip())
    if member_root is None:
        return line, False
    prd = cells[2].strip().strip("`").strip()
    candidate = _member_fact_candidate(prd)
    if candidate is None or (member_root / prd).is_file():
        return line, False
    if not (member_root / candidate).is_file() or prd not in line:
        return line, False
    return line.replace(prd, candidate, 1), True


def _rewrite_crosswalk(text: str, member_roots: dict[str, Path],
                       assets: str) -> tuple[str, list[str]]:
    """ac-crosswalk.md 专用：表行按成员仓现状逐行定改，其余文本按普通引用改写。"""
    changes: list[str] = []
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        eol = line[len(body):]
        cells = _crosswalk_row(body)
        if cells is None:
            new_body, line_changes = _rewrite_refs(body, assets)
            changes.extend(line_changes)
            out.append(new_body + eol)
            continue
        new_body, synced = _sync_crosswalk_row(body, cells, member_roots)
        if synced:
            changes.append(cells[2].strip("`").strip())
        out.append(new_body + eol)
    return "".join(out), changes


def _rewrite_for(path: Path, text: str, assets: str,
                 member_roots: dict[str, Path] | None) -> tuple[str, list[str]]:
    if member_roots and path.name == _CROSSWALK_FILENAME:
        return _rewrite_crosswalk(text, member_roots, assets)
    return _rewrite_refs(text, assets)


def _scan_refs(root: Path, assets: str,
               member_roots: dict[str, Path] | None) -> list[tuple[Path, list[str]]]:
    members = set(member_roots.values()) if member_roots else set()
    found: list[tuple[Path, list[str]]] = []
    for path in _ref_candidates(root, members):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        # 已收口需求的 fact_snapshot 是提交绑定证据：保留原路径，不做改写。
        if path.name == "requirement.md" and "**状态**：已收口" in text:
            continue
        new, changes = _rewrite_for(path, text, assets, member_roots)
        if changes and new != text:
            found.append((path, changes))
    return found


def _scan_crosswalk_sync(root: Path, member_roots: dict[str, Path],
                         assets: str) -> list[tuple[Path, list[str]]]:
    """已是新落点的仓：只为 crosswalk 成员行补同步（成员仓后迁移的场景）。"""
    found: list[tuple[Path, list[str]]] = []
    for path in _ref_candidates(root, set(member_roots.values())):
        if path.name != _CROSSWALK_FILENAME:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        new, changes = _rewrite_crosswalk(text, member_roots, assets)
        if changes and new != text:
            found.append((path, changes))
    return found


def _kept_notes(root: Path, member_roots: dict[str, Path] | None,
                old: Path, assets_rel: str) -> list[str]:
    kept: list[str] = []
    if (root / "atlas.solution.yaml").is_file() or (root / "atlas.solution.lock.json").is_file():
        kept.append("solution 锁不自动改写；迁移后运行 `atlas solution lock --update` 重锁")
    if member_roots:
        kept.append(
            f"成员仓 {len(member_roots)} 个（{', '.join(sorted(member_roots))}）"
            "不读取不改写；成员仓迁移需逐仓单独执行 `atlas migrate facts`")
        kept.append("ac-crosswalk 成员路径按成员仓实际落点同步；未迁移成员的行保持原路径")
    if (old / "reviews").is_dir():
        kept.append(f"{assets_rel}/{LEGACY_PRD_DIRNAME}/reviews/ 将整体迁移，内容不改写")
    return kept


def _plan(root: Path) -> dict:
    try:
        lay = load_layout(root)
    except LayoutError as exc:
        raise MigrationError(f"布局配置不可读：{exc}") from exc
    assets_rel = lay.assets_root.relative_to(root).as_posix()
    old = lay.assets_root / LEGACY_PRD_DIRNAME
    new = lay.assets_root / FACTS_DIRNAME
    if old.is_symlink() or new.is_symlink():
        raise MigrationError(
            f"{assets_rel}/{LEGACY_PRD_DIRNAME} 或 {assets_rel}/{FACTS_DIRNAME} 是 symlink；"
            "迁移拒绝穿透 symlink（请先人工处理）")
    if not old.is_dir():
        if new.is_dir() and (new / FACTS_GLOBAL).is_file():
            member_roots = _member_roots(root)
            if member_roots:
                sync = _scan_crosswalk_sync(root, member_roots, assets_rel)
                if sync:
                    return {"state": "ready", "assets_root": assets_rel, "renames": [],
                            "refs": [(p.relative_to(root).as_posix(), c) for p, c in sync],
                            "kept": _kept_notes(root, member_roots, old, assets_rel)}
            return {"state": "already", "assets_root": assets_rel, "renames": [],
                    "refs": [], "kept": []}
        return {"state": "nothing", "assets_root": assets_rel, "renames": [],
                "refs": [], "kept": []}
    if new.exists():
        leftovers = [p for p in new.rglob("*") if p.is_file()]
        if leftovers:
            raise MigrationError(
                f"目标 {assets_rel}/{FACTS_DIRNAME}/ 已有内容；拒绝覆盖（先合并或清空再做迁移）")
    if (old / "prd.md").is_file() and (old / "facts.md").is_file():
        raise MigrationError(
            f"{assets_rel}/{LEGACY_PRD_DIRNAME}/ 同时存在 prd.md 与 facts.md；"
            "改名目标冲突，请先人工合并")
    if (old / "prd.md").is_file():
        renames = [(old / "prd.md", new / FACTS_GLOBAL)]
    else:
        renames = []
    for path in sorted(old.iterdir()):
        if path.is_file() and path.name.endswith(LEGACY_PRD_SUFFIX):
            target = new / (path.name[: -len(LEGACY_PRD_SUFFIX)] + FACTS_SUFFIX)
            if target.exists():
                raise MigrationError(
                    f"改名目标已存在：{target.relative_to(root).as_posix()}；请先人工合并")
            renames.append((path, target))
    member_roots = _member_roots(root)
    _check_move_boundary(root, old, new,
                         set(member_roots.values()) if member_roots else set())
    refs = _scan_refs(root, assets_rel, member_roots)
    return {
        "state": "ready",
        "assets_root": assets_rel,
        "renames": [(a.relative_to(root).as_posix(), b.relative_to(root).as_posix())
                    for a, b in renames],
        "refs": [(p.relative_to(root).as_posix(), changes) for p, changes in refs],
        "kept": _kept_notes(root, member_roots, old, assets_rel),
    }


def _apply(root: Path, plan: dict) -> None:
    if plan["state"] != "ready":
        return
    assets_rel = plan["assets_root"]
    old = root / assets_rel / LEGACY_PRD_DIRNAME
    new = root / assets_rel / FACTS_DIRNAME
    if old.is_dir():
        # 已是新落点、只补 crosswalk 同步时 old 不存在：跳过搬运段。
        new.parent.mkdir(parents=True, exist_ok=True)
        if not new.exists():
            # 保留 reviews/ 与其它非产品事实文件：整体搬目录，再改文件名。
            shutil.move(str(old), str(new))
        else:
            for item in sorted(old.iterdir()):
                dest = new / item.name
                if dest.exists():
                    raise MigrationError(f"迁移冲突：{dest.relative_to(root).as_posix()} 已存在")
                shutil.move(str(item), str(dest))
        # 目录已迁移；按计划改顶层文件名（reviews/ 内不改）。
        for rel_src, rel_dst in plan["renames"]:
            src = root / rel_src
            dst = root / rel_dst
            if not src.is_file():
                src = new / Path(rel_src).name
            if src == dst or not src.is_file():
                continue
            if dst.exists():
                raise MigrationError(f"迁移冲突：{dst.relative_to(root).as_posix()} 已存在")
            src.replace(dst)
        # 复查：renames 的目标必须存在。
        missing = [rel_dst for _rel_src, rel_dst in plan["renames"]
                   if not (root / rel_dst).is_file()]
        if missing:
            raise MigrationError("迁移后文件缺失：" + "、".join(missing))
    # 更新现行引用（读取的是迁移后的文件；被搬移树内的路径映射到新落点）。
    member_roots = _member_roots(root)
    old_prefix = f"{assets_rel}/{LEGACY_PRD_DIRNAME}/"
    new_prefix = f"{assets_rel}/{FACTS_DIRNAME}/"
    for rel, _changes in plan["refs"]:
        if rel.startswith(old_prefix):
            tail = rel[len(old_prefix):]
            if tail == "prd.md":
                tail = FACTS_GLOBAL
            elif tail.endswith(LEGACY_PRD_SUFFIX):
                tail = tail[: -len(LEGACY_PRD_SUFFIX)] + FACTS_SUFFIX
            cur_rel = new_prefix + tail
        else:
            cur_rel = rel
        path = root / cur_rel
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        new_text, _ = _rewrite_for(path, text, assets_rel, member_roots)
        if new_text != text:
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(new_text, encoding="utf-8")
            tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--apply", action="store_true", help="执行写入（默认只预览）")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        plan = _plan(root)
        if args.apply:
            _apply(root, plan)
    except MigrationError as exc:
        payload = {"ok": False, "state": "conflict", "error": str(exc)}
        if args.as_json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
            print("未写入任何文件。", file=sys.stderr)
        return 2
    payload = {"ok": True, "applied": args.apply, **plan}
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    state = plan["state"]
    if state == "already":
        print("[OK] 已是产品事实新落点（facts/），无需迁移。")
        return 0
    if state == "nothing":
        print("[OK] 未发现旧产品事实目录（prd/），无需迁移。")
        return 0
    print(f"[{'APPLY' if args.apply else 'PREVIEW'}] 资产根 = {plan['assets_root']}；"
          f"{'已执行写入。' if args.apply else '默认只读，加 --apply 才写入。'}")
    for src, dst in plan["renames"]:
        print(f"  改名 {src} -> {dst}")
    if plan["refs"]:
        print("  现行引用：")
        for rel, changes in plan["refs"]:
            print(f"    {rel}（{len(changes)} 处）")
    for line in plan["kept"]:
        print(f"  保留 {line}")
    if not args.apply:
        print("未写入任何文件。")
    elif not plan["renames"] and plan["refs"]:
        print("[OK] crosswalk 成员路径已按成员仓现状同步；请运行 atlas solution check 复核。")
    else:
        print("[OK] 迁移完成；请运行 atlas check --fast 复核。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
