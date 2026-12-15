#!/usr/bin/env python3
"""Atlas 自管理 trace 只读聚合查询（最小版，v0.2）。

只服务 Atlas 源仓自身：按一个 trace 引用（RFC / REVIEW / ANALYSIS / D 决策行 /
M 变异钉 / #issue / commit sha / 任务 unit）聚合三个来源：
  1. `proposals/`（文件名与正文）；
  2. `git log`（提交标题与正文）；
  3. `.atlas/runs/check-events.jsonl`（按 git_head / unit / trace_refs 关联）。

纯只读：不写盘、不改状态、不参与任何门禁。源缺失或未命中明确报告，不猜测；
短 sha 歧义时报告 ambiguous，不静默取第一个。纯标准库。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA_VERSION = 1
PROPOSALS_DIR = "proposals"
CHECK_EVENTS_REL = ".atlas/runs/check-events.jsonl"
MAX_PROPOSAL_MATCHES = 500
MAX_HUMAN_EVENTS = 10


def classify_ref(raw: str) -> str:
    """把输入引用归类；无法识别的按任务 unit 处理。"""
    s = raw.strip()
    if not s:
        raise ValueError("trace 引用不能为空")
    if re.fullmatch(r"#\d+", s):
        return "issue"
    if re.fullmatch(r"D\d+", s):
        return "decision"
    if re.fullmatch(r"M(?:B)?\d+[a-z]?", s):
        return "mutation"
    if re.fullmatch(r"(?:RFC|REVIEW|ANALYSIS)-[A-Za-z0-9._-]+", s):
        return "document"
    if re.fullmatch(r"[0-9a-fA-F]{7,40}", s):
        return "commit"
    return "unit"


def ref_pattern(kind: str, raw: str) -> re.Pattern[str]:
    """按 token 边界构造匹配式，防止 #9→#95、D12→D123、M1→M10 这类子串误报。"""
    if kind == "issue":
        return re.compile(rf"(?<![\w#])#{re.escape(raw[1:])}(?!\d)")
    if kind in ("decision", "mutation"):
        return re.compile(rf"(?<![A-Za-z0-9]){re.escape(raw)}(?![A-Za-z0-9])")
    if kind == "document":
        return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(raw)}(?![A-Za-z0-9])")
    if kind == "commit":
        return re.compile(rf"(?<![0-9a-fA-F]){re.escape(raw)}(?![0-9a-fA-F])")
    return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(raw)}(?![A-Za-z0-9_-])")


def _git(root: Path, args: list[str], *, timeout: int = 30) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True, text=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def resolve_commit(root: Path, ref: str) -> tuple[list[str], str | None]:
    """解析 commit sha（短 sha 用 --disambiguate）；返回 (提交列表, 错误原因)。"""
    if len(ref) == 40:
        proc = _git(root, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
        if proc is not None and proc.returncode == 0 and proc.stdout.strip():
            return [proc.stdout.strip()], None
        return [], "not_found"
    proc = _git(root, ["rev-parse", f"--disambiguate={ref}"])
    if proc is None:
        return [], "git_unavailable"
    if proc.returncode != 0:
        return [], "not_found"
    commits: list[str] = []
    for oid in proc.stdout.splitlines():
        oid = oid.strip()
        if not oid:
            continue
        kind = _git(root, ["cat-file", "-t", oid])
        if kind is not None and kind.returncode == 0 and kind.stdout.strip() == "commit":
            commits.append(oid)
    commits = sorted(set(commits))
    if not commits:
        return [], "not_found"
    if len(commits) > 1:
        return commits, "ambiguous"
    return commits, None


def collect_commits(root: Path, pattern: re.Pattern[str]) -> list[dict]:
    """扫描 git log（全 refs）的标题与正文，返回匹配提交。"""
    proc = _git(root, ["log", "--all", "--date=short", "--format=%H%x1f%ad%x1f%s%x1f%b%x1e"])
    if proc is None or proc.returncode != 0:
        return []
    out: list[dict] = []
    for record in proc.stdout.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f", 3)
        if len(parts) < 3:
            continue
        sha, date, subject = parts[0], parts[1], parts[2]
        body = parts[3] if len(parts) > 3 else ""
        text = subject + "\n" + body
        if pattern.search(text):
            out.append({"sha": sha, "date": date, "subject": subject})
    return out


def collect_proposals(root: Path, pattern: re.Pattern[str]) -> tuple[list[dict], bool]:
    """扫描 proposals/ 文件名与正文；返回 (命中, 是否截断)。"""
    base = root / PROPOSALS_DIR
    if not base.is_dir():
        return [], False
    matches: list[dict] = []
    truncated = False
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(root).as_posix()
        if pattern.search(path.name):
            matches.append({"path": rel, "line": 0, "text": "(文件名)"})
            if len(matches) >= MAX_PROPOSAL_MATCHES:
                return matches, True
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, 1):
            if pattern.search(line):
                matches.append({"path": rel, "line": number, "text": line.strip()[:300]})
                if len(matches) >= MAX_PROPOSAL_MATCHES:
                    return matches, True
    return matches, truncated


def collect_check_events(root: Path, *, kind: str, raw: str,
                         matched_commits: set[str],
                         trace_ref: str) -> list[dict]:
    """扫描 check-events.jsonl；只按 git_head / unit / trace_refs 关联。"""
    path = root / CHECK_EVENTS_REL
    if not path.is_file() or path.is_symlink():
        return []
    events: list[dict] = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        refs = event.get("trace_refs")
        ref_hit = isinstance(refs, list) and trace_ref in refs
        unit_hit = kind == "unit" and event.get("unit") == raw
        head = event.get("git_head")
        head_hit = isinstance(head, str) and head in matched_commits
        if ref_hit or unit_hit or head_hit:
            events.append(event)
    return events


def run_trace(root: Path, raw: str) -> dict:
    raw = raw.strip()
    kind = classify_ref(raw)
    pattern = ref_pattern(kind, raw)
    result: dict = {
        "schema_version": SCHEMA_VERSION,
        "ref": raw,
        "kind": kind,
        "ambiguous": [],
        "commit_error": None,
        "sources": {
            "proposals": {"present": (root / PROPOSALS_DIR).is_dir()},
            "check_events": {"present": (root / CHECK_EVENTS_REL).is_file()},
        },
        "proposals": [],
        "proposals_truncated": False,
        "commits": [],
        "check_events": [],
    }

    if kind == "commit":
        commits, error = resolve_commit(root, raw)
        if error == "ambiguous":
            result["ambiguous"] = commits
            result["commit_error"] = "ambiguous"
            return result
        if error:
            result["commit_error"] = error
            return result
        matched_shas = set(commits)
        proc = _git(root, ["show", "-s", "--date=short", "--format=%H%x1f%ad%x1f%s", commits[0]])
        if proc is not None and proc.returncode == 0 and proc.stdout.strip():
            parts = proc.stdout.strip().split("\x1f", 2)
            if len(parts) == 3:
                result["commits"] = [{"sha": parts[0], "date": parts[1], "subject": parts[2]}]
    else:
        commits = collect_commits(root, pattern)
        result["commits"] = commits
        matched_shas = {c["sha"] for c in commits}
        result["proposals"], result["proposals_truncated"] = collect_proposals(root, pattern)

    result["check_events"] = collect_check_events(
        root, kind=kind, raw=raw, matched_commits=matched_shas, trace_ref=raw)
    result["counts"] = {
        "proposals": len(result["proposals"]),
        "commits": len(result["commits"]),
        "check_events": len(result["check_events"]),
    }
    return result


def _event_summary(event: dict) -> str:
    head = str(event.get("git_head") or "")[:12]
    rows = event.get("rows") if isinstance(event.get("rows"), list) else []
    bad = [r for r in rows if isinstance(r, dict)
           and r.get("status") not in ("ok", "PASS", "SKIP", "N/A", "ABSENT")]
    line = (f"- {event.get('timestamp', '?')} head={head} dirty={event.get('git_dirty')} "
            f"ok={event.get('ok')} rc={event.get('rc')} unit={event.get('unit')}")
    if bad:
        detail = ", ".join(f"{r.get('name')}={r.get('status')}" for r in bad[:8])
        line += f" [{detail}]"
    return line


def format_human(result: dict) -> str:
    lines: list[str] = [f"trace: {result['ref']} (kind={result['kind']})"]
    if result.get("ambiguous"):
        lines.append("ambiguous commit sha: " + ", ".join(result["ambiguous"]))
        return "\n".join(lines)
    if result.get("commit_error"):
        lines.append(f"commit_error: {result['commit_error']}")
        return "\n".join(lines)

    lines.append("")
    lines.append("== 提案/评审文件 (proposals/) ==")
    if not result["sources"]["proposals"]["present"]:
        lines.append("(来源缺失: proposals/ 不存在)")
    elif not result["proposals"]:
        lines.append("(未命中)")
    else:
        for hit in result["proposals"]:
            loc = hit["path"] if not hit["line"] else f"{hit['path']}:{hit['line']}"
            lines.append(f"- {loc}: {hit['text']}")
        if result["proposals_truncated"]:
            lines.append("(命中超过上限，已截断；用 --json 查看已收集项)")

    lines.append("")
    lines.append("== 提交 (git log) ==")
    if not result["commits"]:
        lines.append("(未命中)")
    else:
        for commit in result["commits"]:
            lines.append(f"- {commit['sha'][:12]} {commit['date']} {commit['subject']}")

    lines.append("")
    lines.append("== 运行事件 (check-events.jsonl) ==")
    if not result["sources"]["check_events"]["present"]:
        lines.append(f"(来源缺失: {CHECK_EVENTS_REL} 不存在)")
    elif not result["check_events"]:
        lines.append("(未命中)")
    else:
        events = result["check_events"]
        shown = events[-MAX_HUMAN_EVENTS:]
        for event in shown:
            lines.append(_event_summary(event))
        if len(events) > len(shown):
            lines.append(f"(共 {len(events)} 条，仅显示最近 {len(shown)} 条；完整结果用 --json)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref", help="RFC/REVIEW/ANALYSIS/D/M/#issue/commit sha/任务 unit")
    parser.add_argument("--root", default=".", help="Atlas 源仓根目录（默认当前目录）")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        result = run_trace(root, args.ref)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(format_human(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
