#!/usr/bin/env python3
"""仓库面治理（`RFC-20261204-06` / `RFC-20261204-07`）：顶层白名单 + Markdown 重复正文扫描。

**只读；CLI 缺省 shadow**：本器把「未登记的仓库面条目」和「未登记的两处正文」报出来，
供人决定注册 / 合并 / 删除。CLI 缺省 exit 0；要当门用才加 `--strict`。
**`atlas_check` 的 `仓库面治理` 门以 FAIL 语义调用 `check()`**：违规或检查器异常即阻断
（`RFC-20261204-07`）。

登记表 = `docs/governance/repo-surface.json`（机器唯一源，人读职责写在 `purpose`）。
非源仓（无登记表）⇒ SKIP（exit 0），不假装通过；根目录不存在 ⇒ exit 2。

设计边界：
* **L1** 顶层白名单：新增未登记顶层目录/文件、登记项已不存在、kind 不符 ⇒ 报出。
  登记项可标 `local_only: true`（仅维护者本机存在、不入库），干净检出允许缺席。
* **L3** 重复正文：只扫活契约面的 `.md`，**先去 fenced code、再按空行切段**，
  归一后比对 ≥ `min_block_chars` 的段落；`duplicate_allow` 按「文件集合 + 正文指纹」
  登记已判定保留的重复。
* **L2** 人工登记（已判定保留的代码级重复）不在此器，落 `shared/single-source.md` §3.1。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

REGISTRY_REL = Path("docs") / "governance" / "repo-surface.json"
# 点开头的（.git/.github/.atlas/...）、依赖目录与字节码缓存都不是「仓库面」。
IGNORED_TOP = frozenset({"node_modules", "__pycache__"})
# 索引/历史类文件按**文件名精确**排除（不是前缀：README-extra.md 仍应被扫）。
DEFAULT_EXCLUDE_NAMES = ("README.md", "CHANGELOG.md")
VALID_KINDS = ("dir", "file")
# 开/闭 fence 同长度、同字符（``` / ~~~ / 4+ 反引号）；必须**整篇先剥**再切段，
# 否则含空行的代码块会被空行切成两段、``` 不再成对而漏剥（评审 P1 实测假阳性）。
FENCE_RE = re.compile(r"^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", re.S | re.M)


class RegistryError(RuntimeError):
    pass


def _is_ignored(name: str) -> bool:
    return name.startswith(".") or name in IGNORED_TOP


def top_level(root: Path) -> dict[str, str]:
    """仓库根的实际顶层条目 → kind(dir|file)，忽略点条目与依赖目录。"""
    return {p.name: ("dir" if p.is_dir() else "file")
            for p in sorted(root.iterdir()) if not _is_ignored(p.name)}


def load_registry(root: Path) -> dict:
    path = root / REGISTRY_REL
    if not path.is_file():
        raise RegistryError(f"登记表不存在：{path}（本器为源仓专用）")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RegistryError(f"登记表无法解析：{path}（{exc}）") from exc
    if not isinstance(data, dict) or not isinstance(data.get("top_level"), dict):
        raise RegistryError(f"登记表缺少 top_level 映射：{path}")
    for name, meta in data["top_level"].items():
        if not isinstance(meta, dict) or meta.get("kind") not in VALID_KINDS:
            raise RegistryError(f"登记项形状非法（须为 {{kind: dir|file}}）：{name}")
    return data


def check_top_level(root: Path, registry: dict) -> dict[str, list[str]]:
    registered: dict[str, dict] = registry["top_level"]
    actual = top_level(root)
    unregistered = sorted(set(actual) - set(registered))
    # local_only：仅维护者本机存在、不入库的条目（如 handoff/），干净检出允许缺席。
    missing = sorted(name for name in set(registered) - set(actual)
                     if not registered[name].get("local_only"))
    kind_mismatch = [
        f"{name}: 登记 {registered[name].get('kind')} ≠ 实况 {actual[name]}"
        for name in sorted(set(actual) & set(registered))
        if registered[name].get("kind") != actual[name]
    ]
    return {"unregistered": unregistered, "missing": missing, "kind_mismatch": kind_mismatch}


def normalize_text(text: str) -> str:
    """整篇预处理：去 BOM、去 fenced code（含块内空行）；切段与归一由调用方做。"""
    text = text.lstrip("\ufeff")
    return FENCE_RE.sub("", text)


def normalize_block(text: str) -> str:
    return re.sub(r"\s+", "", text)


def markdown_files(root: Path, scan: dict) -> list[Path]:
    dirs = scan.get("dirs") or []
    names = set(scan.get("exclude_names") or DEFAULT_EXCLUDE_NAMES)
    files: list[Path] = []
    for d in dirs:
        base = root / d
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.md")):
            if "__pycache__" in f.parts or f.name in names:
                continue
            files.append(f)
    return files


def find_duplicates(root: Path, scan: dict) -> list[dict]:
    min_chars = int(scan.get("min_block_chars", 120))
    blocks: dict[str, list[str]] = {}
    for f in markdown_files(root, scan):
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        try:
            rel = f.relative_to(root).as_posix()
        except ValueError:
            rel = f.name
        for para in re.split(r"\n\s*\n", normalize_text(text)):
            norm = normalize_block(para)
            if len(norm) >= min_chars:
                blocks.setdefault(norm, []).append(rel)
    dups = []
    for norm, locs in blocks.items():
        files = sorted(set(locs))
        if len(files) > 1:
            dups.append({"files": files, "chars": len(norm),
                         "sha256": hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16],
                         "preview": norm[:80]})
    dups.sort(key=lambda d: (-len(d["files"]), -d["chars"]))
    return dups


def _allowed(dup: dict, allow: list[dict]) -> bool:
    """登记对必须「文件集合相同」且（若登记了指纹）「正文指纹相同」——换正文不再被吞。"""
    for entry in allow:
        if sorted(set(entry.get("files") or [])) != dup["files"]:
            continue
        want = entry.get("sha256")
        if not want or want == dup["sha256"]:
            return True
    return False


def check(root: Path) -> dict:
    registry = load_registry(root)
    top = check_top_level(root, registry)
    allow = registry.get("duplicate_allow") or []
    dups = [d for d in find_duplicates(root, registry.get("scan") or {})
            if not _allowed(d, allow)]
    ok = not any(top.values()) and not dups
    return {"ok": ok, "top_level": top, "duplicates": dups}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="仓库面治理（只读，缺省 shadow）")
    ap.add_argument("--root", default=".", help="仓库根（默认当前目录）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--strict", action="store_true",
                    help="有违规时 exit 1（缺省 shadow：只报 WARN，exit 0）")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"[FAIL] 根目录不存在：{root}", file=sys.stderr)
        return 2
    root = root.resolve()

    try:
        result = check(root)
    except RegistryError as exc:
        if args.json:
            print(json.dumps({"ok": None, "status": "SKIP", "reason": str(exc)},
                             ensure_ascii=False, indent=2))
        else:
            print(f"SKIP：{exc}")
        return 0

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        top = result["top_level"]
        for key, label in (("unregistered", "未登记"),
                           ("missing", "登记未落地"),
                           ("kind_mismatch", "kind 不符")):
            for item in top[key]:
                print(f"[WARN] {label}：{item}")
        for dup in result["duplicates"]:
            print(f"[WARN] 重复正文（{dup['chars']} 字，{dup['sha256']}）："
                  f"{'、'.join(dup['files'])}")
            print(f"       …{dup['preview']}…")
        if result["ok"]:
            print("仓库面治理：顶层白名单与重复正文均无未登记项")
        else:
            print("仓库面治理：发现未登记项（shadow：不阻断；确认后补登记或整改）")

    if args.strict and not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
