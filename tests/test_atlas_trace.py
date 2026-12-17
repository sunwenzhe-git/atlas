#!/usr/bin/env python3
"""`scripts/atlas_trace.py` 最小只读聚合查询回归（Atlas 源仓自管理，v0.2）。"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("atlas_trace", PKG_ROOT / "scripts" / "atlas_trace.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


at = _load()


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], check=True,
                          capture_output=True, text=True)
    return proc.stdout.strip()


def _init_repo(root: Path) -> str:
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    (root / "proposals").mkdir(parents=True, exist_ok=True)
    (root / ".atlas" / "runs").mkdir(parents=True, exist_ok=True)
    (root / "proposals" / "RFC-20261215-03-demo.md").write_text(
        "# RFC-20261215-03 demo\n\n关联 #95；决策 D12；不是 D123。\n", encoding="utf-8")
    (root / "proposals" / "REVIEW-2026-10-17-Bprime.md").write_text(
        "旧式评审文件名。\n", encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "fix(api): #95 demo")
    return _git(root, "rev-parse", "HEAD")


def test_ref_boundaries_do_not_substring_match() -> None:
    """M325：摘掉 ref 边界锚（lookaround）⇒ `#9` 命中 `#95`、`D12` 命中 `D123`、`M1` 命中 `M10`；本用例红。

    同族钉：M 文法必须保留字母/`MB` 后缀边界，RFC 文件前缀不得命中更长编号。
    """
    issue = at.ref_pattern("issue", "#9")
    assert issue.search("关联 #9 的提交")
    assert not issue.search("关联 #95 的提交")

    decision = at.ref_pattern("decision", "D12")
    assert decision.search("决策 D12。")
    assert not decision.search("决策 D123。")

    mutation = at.ref_pattern("mutation", "M1")
    assert mutation.search("M1 钉")
    assert not mutation.search("M10 钉")

    exact_m = at.ref_pattern("mutation", "M156")
    assert exact_m.search("M156.txt")
    assert not exact_m.search("M156a-dims.txt")
    assert at.ref_pattern("mutation", "M156a").search("M156a-dims.txt")
    assert at.ref_pattern("mutation", "MB24").search("MB24.txt")

    doc = at.ref_pattern("document", "RFC-20261215-03")
    assert doc.search("proposals/RFC-20261215-03-demo.md")
    assert not doc.search("proposals/RFC-20261215-031-demo.md")

    unit = at.ref_pattern("unit", "TC-06")
    assert unit.search(".atlas/tasks/TC-06/attempts.jsonl")
    assert not unit.search(".atlas/tasks/TC-061/attempts.jsonl")


def test_run_trace_aggregates_three_sources(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    head = _init_repo(root)
    events = [
        {"timestamp": "2026-12-15T10:00:00", "git_head": head, "git_dirty": False,
         "ok": False, "fast": True, "rc": 1, "unit": "TC-06",
         "trace_refs": ["RFC-20261215-03"],
         "rows": [{"name": "validate_facts", "status": "FAIL", "duration_ms": 12}]},
        {"timestamp": "2026-12-15T11:00:00", "git_head": "0" * 40, "git_dirty": False,
         "ok": True, "fast": True, "rc": 0, "unit": None, "rows": []},
    ]
    (root / ".atlas" / "runs" / "check-events.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n", encoding="utf-8")

    result = at.run_trace(root, "#95")
    assert result["kind"] == "issue"
    assert any(hit["path"].endswith("RFC-20261215-03-demo.md") for hit in result["proposals"])
    assert any(c["sha"] == head for c in result["commits"])
    assert len(result["check_events"]) == 1
    assert result["check_events"][0]["timestamp"] == "2026-12-15T10:00:00"

    rfc = at.run_trace(root, "RFC-20261215-03")
    assert any(hit["line"] == 0 and hit["path"].endswith("RFC-20261215-03-demo.md")
               for hit in rfc["proposals"])
    assert len(rfc["check_events"]) == 1

    unit = at.run_trace(root, "TC-06")
    assert len(unit["check_events"]) == 1
    assert unit["commits"] == [] and unit["proposals"] == []

    old_review = at.run_trace(root, "REVIEW-2026-10-17-Bprime")
    assert any(hit["path"].endswith("REVIEW-2026-10-17-Bprime.md")
               for hit in old_review["proposals"])

    d12 = at.run_trace(root, "D12")
    assert len(d12["proposals"]) == 1
    assert "D12" in d12["proposals"][0]["text"]

    miss = at.run_trace(root, "D999")
    assert miss["counts"] == {"proposals": 0, "commits": 0, "check_events": 0}


def test_short_sha_ambiguous_does_not_guess(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "proposals").mkdir()
    (root / "proposals" / "x.md").write_text("abcdef1\n", encoding="utf-8")

    class Proc:
        def __init__(self, rc: int, out: str):
            self.returncode = rc
            self.stdout = out

    def fake_git(_root, args, *, timeout=30):
        if args[:2] == ["rev-parse", "--disambiguate=abcdef1"]:
            return Proc(0, "a" * 40 + "\n" + "b" * 40 + "\n")
        if args[:2] == ["cat-file", "-t"]:
            return Proc(0, "commit\n")
        return Proc(0, "")

    monkeypatch.setattr(at, "_git", fake_git)
    result = at.run_trace(root, "abcdef1")
    assert result["commit_error"] == "ambiguous"
    assert result["ambiguous"] == ["a" * 40, "b" * 40]
    assert result["proposals"] == [] and result["commits"] == [] and result["check_events"] == []


def test_missing_sources_and_human_output(tmp_path: Path) -> None:
    result = at.run_trace(tmp_path, "D1")
    assert result["sources"]["proposals"]["present"] is False
    assert result["sources"]["check_events"]["present"] is False
    text = at.format_human(result)
    assert "来源缺失: proposals/" in text
    assert "来源缺失: .atlas/runs/check-events.jsonl" in text


def test_cli_json_is_readonly(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "repo"
    head = _init_repo(root)
    (root / ".atlas" / "runs" / "check-events.jsonl").write_text(
        json.dumps({"timestamp": "t", "git_head": head, "ok": True, "rc": 0, "rows": []}) + "\n",
        encoding="utf-8")
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    rc = at.main(["#95", "--root", str(root), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ref"] == "#95" and payload["counts"]["commits"] >= 1
    after = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert after == before


def test_empty_ref_is_usage_error() -> None:
    with pytest.raises(ValueError):
        at.run_trace(Path("."), "  ")
