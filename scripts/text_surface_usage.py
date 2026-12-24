#!/usr/bin/env python3
"""智能体文本面取证：装配清单 × 字节 × 打开率（`RFC-20261204-01` P0/P1）。

问题：`ablate_all.py` 只消融门 / 校验器，面向智能体的文本（shared 契约、skill、
AGENTS 指针段）从未被测量「真实会话里被打开过几次」。本器只读取证，不做判断：

* `--inventory`：输出装配面文本账本（路径 / 字节 / 注入方式 / 初审分类 /
  被动 token 估 / 修改时间；被动 token 估 = skill frontmatter 的 token 粗估
  〔3 字符 ≈ 1 token〕，非 skill 行记空——常驻成本可见化，2026-12-24 增补）；
* `--transcripts <dir|file>`：统计每份文本在宿主导出的会话记录里被读取的次数、
  会话覆盖率与首次读取回合；
* `--include <glob>`：追加装配清单之外的候选文本（可多次）。

宿主无关纪律（`skills/atlas-ablate/SKILL.md` §5）：不猜宿主机型、不做遥测上报、
不内置采集逻辑；只消费维护者已导出的 JSON / JSONL，按通用 tool-call 结构
（`name` + `input.file_path`）提取读取事件。读取工具名可用 `--read-tools` 覆盖。

分类是**初审标签，不是删除建议**（`mirror` / `enforceable` / `judgment`）；
`enforceable` 仅表示代码块行占比高，是否转检查器仍由维护者复核。

本器不装配、不登记为门、不改任何退出码（`RFC-20261204-01` §2.1）。
退出码：0 正常；2 输入路径不存在或无法解析。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

C_DECL_RE = re.compile(r'c\(\s*"([^"]+)"\s*,\s*f"\{atlas_dest\}/([^"]+)"')
READ_PATH_KEYS = ("file_path", "path", "file", "filename")
TEXT_SUFFIXES = (".md", ".yaml", ".yml", ".txt")
SKILL_GLOBS = ("skills/*/SKILL.md", ".agents/skills/*/SKILL.md",
               ".claude/skills/*/SKILL.md", ".codex/skills/*/SKILL.md")
MANIFEST_JSON = ".atlas/MANIFEST.json"
MIRROR_PREFIXES = ("docs/.vitepress/dist/", ".atlas/spec/", "templates/")
CODE_RATIO_THRESHOLD = 0.4


class SurfaceError(Exception):
    pass


def _rel(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _iter_assembly_decls(install_py: Path) -> list[tuple[str, str]]:
    if not install_py.is_file():
        raise SurfaceError(f"找不到装配清单：{install_py}")
    pairs: list[tuple[str, str]] = []
    for label, rel in C_DECL_RE.findall(install_py.read_text(encoding="utf-8")):
        pairs.append((label, rel))
    return pairs


def build_manifest(root: Path, includes: list[str] | None = None) -> list[dict]:
    """装配面文本清单：源包读 install.py，采纳仓读 `.atlas/MANIFEST.json`。"""
    root = root.resolve()
    seen: set[str] = set()
    rows: list[dict] = []

    def _add(rel: str, label: str, inject: str) -> None:
        rel = rel.rstrip("/")
        if not rel or rel in seen:
            return
        path = root / rel
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            return
        seen.add(rel)
        rows.append({"path": rel, "label": label, "inject": inject, "file": path})

    install_py = root / "install.py"
    manifest_json = root / MANIFEST_JSON
    if install_py.is_file():
        for label, rel in _iter_assembly_decls(install_py):
            _add(rel, label, "assembly")
    elif manifest_json.is_file():
        data = json.loads(manifest_json.read_text(encoding="utf-8"))
        files = data.get("files") or {}
        for rel in (files if isinstance(files, dict) else []):
            _add(f".atlas/{rel}", "atlas 装配", "assembly")

    for pattern in SKILL_GLOBS:
        for path in sorted(root.glob(pattern)):
            _add(_rel(root, path), path.parent.name, "skill")

    agents = root / "AGENTS.md"
    if agents.is_file():
        _add("AGENTS.md", "AGENTS 指针段", "agents-pointer")

    for pattern in includes or []:
        for path in sorted(root.glob(pattern)):
            if path.is_file():
                _add(_rel(root, path), "显式追加", "include")

    return rows


def _fenced_lines(text: str) -> int:
    count, inside = 0, False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            inside = not inside
            continue
        if inside:
            count += 1
    return count


def _frontmatter(text: str) -> str:
    """取 `---` 包裹的 YAML frontmatter 正文；无则空串。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    for idx, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "\n".join(lines[1:idx])
    return ""


def _passive_token_est(text: str) -> int:
    """skill frontmatter 的 token 粗估（3 字符 ≈ 1 token，中英混排保守口径）。"""
    return round(len(_frontmatter(text)) / 3)


def extract_snippets(text: str) -> set[str]:
    """提取「代码片段」：围栏代码块内的行 + 行内反引号片段（空白归一）。"""
    snippets: set[str] = set()
    in_fence = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            norm = " ".join(line.split())
            if norm:
                snippets.add(norm)
        else:
            for m in re.finditer(r"`([^`\n]+)`", raw):
                norm = " ".join(m.group(1).split())
                if norm:
                    snippets.add(norm)
    return snippets


def retention_ratio(base_text: str, cur_text: str) -> float | None:
    """基线代码片段在当前文本的保留率（0..1）；基线无片段返回 None。

    内容保留率派生列（2026-12-24，hermes 抄件 D2 简化版）：只读、不设门——
    防减法/改写时把硬获细节悄悄删掉却无人看见。
    """
    base = extract_snippets(base_text)
    if not base:
        return None
    return round(len(base & extract_snippets(cur_text)) / len(base), 3)


def classify(root: Path, rel: str) -> tuple[str, float]:
    """初审分类 + 代码块行占比；仅 `mirror` 是确定性判定。"""
    if rel.startswith(MIRROR_PREFIXES) or "/node_modules/" in rel:
        return "mirror", 0.0
    path = root / rel
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "judgment", 0.0
    total = max(1, len(text.splitlines()))
    ratio = _fenced_lines(text) / total
    return ("enforceable" if ratio >= CODE_RATIO_THRESHOLD else "judgment"), ratio


def build_inventory(root: Path, manifest: list[dict]) -> list[dict]:
    root = root.resolve()
    rows = []
    for item in manifest:
        path: Path = item["file"]
        cls, ratio = classify(root, item["path"])
        row = {
            **item,
            "bytes": path.stat().st_size,
            "mtime": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
            "class": cls,
            "code_ratio": round(ratio, 3),
            "passive_token_est": None,
        }
        if item["inject"] == "skill":
            try:
                row["passive_token_est"] = _passive_token_est(
                    path.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                row["passive_token_est"] = 0
        rows.append(row)
    return rows


def _iter_objects(path: Path):
    if path.is_dir():
        files = sorted(list(path.rglob("*.jsonl")) + list(path.rglob("*.json")))
    else:
        files = [path]
    if not files:
        raise SurfaceError(f"transcripts 下无 JSON/JSONL：{path}")
    for file in files:
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise SurfaceError(f"无法读取 {file}: {exc}") from exc
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                yield file, json.loads(line)
            except json.JSONDecodeError:
                continue


def _is_user_turn(obj: object) -> bool:
    if not isinstance(obj, dict):
        return False
    if obj.get("role") == "user" or obj.get("type") == "user":
        return True
    message = obj.get("message")
    return isinstance(message, dict) and message.get("role") == "user"


def _walk_read_paths(obj: object, tool_re: re.Pattern[str]) -> list[str]:
    """从 tool-call 结构里取读取路径；不绑定具体宿主字段布局。"""
    found: list[str] = []

    def _visit(node: object) -> None:
        if isinstance(node, dict):
            name = node.get("name") or node.get("tool_name") or node.get("tool")
            if isinstance(name, str) and tool_re.match(name):
                for key in READ_PATH_KEYS:
                    value = node.get(key)
                    if isinstance(value, str) and value:
                        found.append(value)
                for key in ("input", "arguments", "args"):
                    value = node.get(key)
                    if isinstance(value, str):
                        try:
                            value = json.loads(value)
                        except (json.JSONDecodeError, TypeError):
                            continue
                    if isinstance(value, dict):
                        for path_key in READ_PATH_KEYS:
                            inner = value.get(path_key)
                            if isinstance(inner, str) and inner:
                                found.append(inner)
            for value in node.values():
                _visit(value)
        elif isinstance(node, list):
            for value in node:
                _visit(value)

    _visit(obj)
    return found


def collect_usage(manifest: list[dict], transcripts: list[Path],
                  tool_re: re.Pattern[str]) -> dict[str, dict]:
    stats = {
        item["path"]: {"read_count": 0, "sessions_read": 0, "first_turn": None}
        for item in manifest
    }
    patterns = [(item["path"], re.compile(r"(?:^|/)" + re.escape(item["path"]) + r"$"))
                for item in manifest]
    sessions: set[Path] = set()
    current_file: Path | None = None
    turn = 0
    session_hits: set[str] = set()

    def _flush() -> None:
        for rel in session_hits:
            stats[rel]["sessions_read"] += 1
        session_hits.clear()

    for transcripts_root in transcripts:
        for file, obj in _iter_objects(transcripts_root):
            if file != current_file:
                _flush()
                current_file = file
                sessions.add(file)
                turn = 0
            for path in _walk_read_paths(obj, tool_re):
                normalized = path.replace("\\", "/").rstrip("/")
                for rel, pattern in patterns:
                    if pattern.search(normalized):
                        entry = stats[rel]
                        entry["read_count"] += 1
                        if entry["first_turn"] is None:
                            entry["first_turn"] = turn
                        session_hits.add(rel)
            if _is_user_turn(obj):
                turn += 1
    _flush()

    total = max(1, len(sessions))
    for entry in stats.values():
        entry["session_coverage"] = round(entry["sessions_read"] / total, 3)
        entry["zero_read"] = entry["read_count"] == 0
    return stats


def _fmt_table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    head = "\t".join(title for _, title in columns)
    lines = [head]
    for row in rows:
        lines.append("\t".join(
            "-" if row.get(key) is None else str(row.get(key, "")) for key, _ in columns))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="智能体文本面取证（只读）")
    ap.add_argument("--root", default=".", help="仓库根（默认当前目录）")
    ap.add_argument("--inventory", action="store_true", help="输出文本面账本")
    ap.add_argument("--transcripts", nargs="*", default=[],
                    help="宿主导出的 JSON/JSONL 文件或目录（可多个）")
    ap.add_argument("--include", action="append", default=[],
                    help="追加装配清单之外的文本 glob（可多次）")
    ap.add_argument("--read-tools", default="Read,read_file,read,view,View,cat",
                    help="读取类工具名，逗号分隔")
    ap.add_argument("--read-cmd-pattern", default="",
                    help="读取工具名的正则（优先于 --read-tools）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--retention-baseline", default="",
                    help="基线目录：逐文件算「基线代码片段保留率」派生列（只读；不设门）")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"[FAIL] 根目录不存在：{root}", file=sys.stderr)
        return 2

    tool_re = re.compile(
        args.read_cmd_pattern if args.read_cmd_pattern
        else r"^(?:" + "|".join(re.escape(t) for t in args.read_tools.split(",") if t) + r")$")

    try:
        manifest = build_manifest(root, args.include)
        inventory = build_inventory(root, manifest)
        usage = collect_usage(manifest, [Path(t).resolve() for t in args.transcripts], tool_re) \
            if args.transcripts else {}
    except SurfaceError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    baseline_dir = Path(args.retention_baseline).resolve() if args.retention_baseline else None
    rows = []
    for item in inventory:
        row = dict(item)
        file_path = row.pop("file", None)
        if usage:
            row.update({k: v for k, v in usage[item["path"]].items()})
        if baseline_dir is not None and file_path is not None:
            base = baseline_dir / item["path"]
            if base.is_file():
                try:
                    row["retention"] = retention_ratio(
                        base.read_text(encoding="utf-8", errors="replace"),
                        Path(file_path).read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    row["retention"] = None
            else:
                row["retention"] = None
        rows.append(row)

    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    columns = [("path", "路径"), ("bytes", "字节"), ("inject", "注入方式"),
               ("class", "分类"), ("passive_token_est", "被动 token 估"),
               ("mtime", "修改时间")]
    if usage:
        columns += [("read_count", "读取次数"), ("sessions_read", "覆盖会话"),
                    ("first_turn", "首读回合"), ("zero_read", "零读取")]
    if baseline_dir is not None:
        columns += [("retention", "基线片段保留率")]
    print(_fmt_table(rows, columns))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
