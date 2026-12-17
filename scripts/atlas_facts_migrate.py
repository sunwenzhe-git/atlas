#!/usr/bin/env python3
"""产品事实落点迁移：`<资产根>/prd/` → `<资产根>/facts/`（#103）。

默认**只预览**；显式 `--apply` 才写盘。迁移只搬运产品事实资产并更新可确定的
现行引用；历史审查证据、任务卡正文与提交绑定的旧证据不重写。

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


# 迁移只更新现行引用；这些目录里的内容是历史证据或任务卡正文，不自动改写。
_REF_SKIP_PARTS = {
    ".git", "node_modules", ".atlas/runs", ".atlas-evidence", ".atlas/tasks",
    "reviews", "archive",
}
_REF_EXTENSIONS = {".md", ".yaml", ".yml", ".json", ".txt"}


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_skipped_ref(path: Path, root: Path) -> bool:
    rel = _rel(root, path)
    parts = rel.split("/")
    if any(part in (".git", "node_modules") for part in parts):
        return True
    if rel.startswith((".atlas/runs/", ".atlas-evidence/")):
        return True
    if "/reviews/" in f"/{rel}/" or "/archive/" in f"/{rel}/":
        return True
    if rel.startswith(".atlas/"):
        return True
    if rel == "atlas.solution.lock.json":
        return True
    return False


def _ref_candidates(root: Path) -> list[Path]:
    out: list[Path] = []
    for base, dirs, files in os.walk(root):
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


def _scan_refs(root: Path, assets: str) -> list[tuple[Path, list[str]]]:
    found: list[tuple[Path, list[str]]] = []
    for path in _ref_candidates(root):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        # 已收口需求的 fact_snapshot 是提交绑定证据：保留原路径，不做改写。
        if path.name == "requirement.md" and "**状态**：已收口" in text:
            continue
        new, changes = _rewrite_refs(text, assets)
        if changes and new != text:
            found.append((path, changes))
    return found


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
                    f"改名目标已存在：{target.relative_to(root)}；请先人工合并")
            renames.append((path, target))
    refs = _scan_refs(root, assets_rel)
    kept = []
    if (root / "atlas.solution.yaml").is_file() or (root / "atlas.solution.lock.json").is_file():
        kept.append("solution 锁不自动改写；迁移后运行 `atlas solution lock --update` 重锁")
    if (old / "reviews").is_dir():
        kept.append(f"{assets_rel}/{LEGACY_PRD_DIRNAME}/reviews/ 将整体迁移，内容不改写")
    return {
        "state": "ready",
        "assets_root": assets_rel,
        "renames": [(str(a.relative_to(root)), str(b.relative_to(root)))
                    for a, b in renames],
        "refs": [(str(p.relative_to(root)), changes) for p, changes in refs],
        "kept": kept,
    }


def _apply(root: Path, plan: dict) -> None:
    if plan["state"] != "ready":
        return
    assets_rel = plan["assets_root"]
    old = root / assets_rel / LEGACY_PRD_DIRNAME
    new = root / assets_rel / FACTS_DIRNAME
    new.parent.mkdir(parents=True, exist_ok=True)
    if not new.exists():
        # 保留 reviews/ 与其它非产品事实文件：整体搬目录，再改文件名。
        shutil.move(str(old), str(new))
    else:
        for item in sorted(old.iterdir()):
            dest = new / item.name
            if dest.exists():
                raise MigrationError(f"迁移冲突：{dest.relative_to(root)} 已存在")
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
            raise MigrationError(f"迁移冲突：{dst.relative_to(root)} 已存在")
        src.replace(dst)
    # 复查：renames 的目标必须存在。
    missing = [rel_dst for _rel_src, rel_dst in plan["renames"]
               if not (root / rel_dst).is_file()]
    if missing:
        raise MigrationError("迁移后文件缺失：" + "、".join(missing))
    # 更新现行引用（读取的是迁移后的文件；被搬移树内的路径映射到新落点）。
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
        new_text, _ = _rewrite_refs(text, assets_rel)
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
    else:
        print("[OK] 迁移完成；请运行 atlas check --fast 复核。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
