#!/usr/bin/env python3
"""仓库面治理（`RFC-20261204-06` / `RFC-20261204-07`）：顶层白名单与重复正文扫描的行为钉。

`atlas_check` 行已由 shadow 升级为 **FAIL 门**（`RFC-20261204-07`），因此本文件挂 M 系列钉：
M291 摘掉 FAIL 分支 / M292 摘掉 `--strict` ⇒ 各自红；注入未登记条目 / 重复正文 ⇒ 必须被报出；
登记齐全 ⇒ 必须绿。删掉对应守卫代码，本文件相应用例即红（变异证明），避免「有检查器但从不咬」。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))
from scripts import repo_surface  # noqa: E402

LONG = "这是一段用于测试重复正文检测的稳定文本，长度足够越过阈值。" * 6


def _registry(top_level: dict[str, str], *, scan: dict | None = None,
              allow: list[dict] | None = None) -> dict:
    entries = {"docs": "dir", **top_level}  # _mk_repo 总会建 docs/ 放登记表
    return {
        "version": 1,
        "top_level": {name: {"kind": kind, "purpose": "fixture"}
                      for name, kind in entries.items()},
        "scan": scan or {"dirs": ["notes"], "exclude_names": [], "min_block_chars": 120},
        "duplicate_allow": allow or [],
    }


def _mk_repo(tmp_path: Path, registry: dict) -> Path:
    (tmp_path / "docs" / "governance").mkdir(parents=True)
    (tmp_path / "docs" / "governance" / "repo-surface.json").write_text(
        json.dumps(registry, ensure_ascii=False), encoding="utf-8")
    return tmp_path


def test_source_repo_surface_is_registered() -> None:
    """源仓实况：顶层条目与登记表一致，且没有未登记的重复正文。"""
    result = repo_surface.check(PKG_ROOT)
    top = result["top_level"]
    assert top == {"unregistered": [], "missing": [], "kind_mismatch": []}, top
    assert result["duplicates"] == [], result["duplicates"]


def test_unregistered_top_level_entry_is_reported(tmp_path) -> None:
    repo = _mk_repo(tmp_path, _registry({"scripts": "dir"}))
    (repo / "scripts").mkdir()
    (repo / "rogue").mkdir()
    result = repo_surface.check(repo)
    assert result["top_level"]["unregistered"] == ["rogue"]
    assert not result["ok"]


def test_missing_registered_entry_is_reported(tmp_path) -> None:
    repo = _mk_repo(tmp_path, _registry({"scripts": "dir", "ghost": "dir"}))
    (repo / "scripts").mkdir()
    result = repo_surface.check(repo)
    assert result["top_level"]["missing"] == ["ghost"]
    assert not result["ok"]


def test_local_only_entry_may_be_absent(tmp_path) -> None:
    """local_only（如 handoff/）：仅维护者本机存在，干净检出缺席不算违规。"""
    registry = _registry({"scripts": "dir"})
    registry["top_level"]["handoff"] = {"kind": "dir", "purpose": "fixture",
                                        "local_only": True}
    repo = _mk_repo(tmp_path, registry)
    (repo / "scripts").mkdir()
    result = repo_surface.check(repo)
    assert result["top_level"]["missing"] == []
    assert result["ok"]


def test_local_only_entry_kind_still_checked(tmp_path) -> None:
    """local_only 只豁免缺席，不豁免 kind：本机若变成文件仍要报。"""
    registry = _registry({"scripts": "dir"})
    registry["top_level"]["handoff"] = {"kind": "dir", "purpose": "fixture",
                                        "local_only": True}
    repo = _mk_repo(tmp_path, registry)
    (repo / "scripts").mkdir()
    (repo / "handoff").write_text("x", encoding="utf-8")
    result = repo_surface.check(repo)
    assert result["top_level"]["kind_mismatch"], result["top_level"]
    assert not result["ok"]


def test_kind_mismatch_is_reported(tmp_path) -> None:
    repo = _mk_repo(tmp_path, _registry({"scripts": "file"}))
    (repo / "scripts").mkdir()
    result = repo_surface.check(repo)
    assert result["top_level"]["kind_mismatch"], result["top_level"]
    assert not result["ok"]


def test_duplicate_prose_across_files_is_reported(tmp_path) -> None:
    repo = _mk_repo(tmp_path, _registry({"notes": "dir"}))
    (repo / "notes").mkdir()
    (repo / "notes" / "a.md").write_text(LONG + "\n", encoding="utf-8")
    (repo / "notes" / "b.md").write_text(LONG + "\n", encoding="utf-8")
    result = repo_surface.check(repo)
    assert len(result["duplicates"]) == 1, result["duplicates"]
    assert result["duplicates"][0]["files"] == ["notes/a.md", "notes/b.md"]


def test_short_blocks_are_not_flagged(tmp_path) -> None:
    """低于阈值的重复（如短句）不算漂移——否则噪声会把门淹掉。"""
    repo = _mk_repo(tmp_path, _registry({"notes": "dir"}))
    (repo / "notes").mkdir()
    (repo / "notes" / "a.md").write_text("短句\n", encoding="utf-8")
    (repo / "notes" / "b.md").write_text("短句\n", encoding="utf-8")
    assert repo_surface.check(repo)["duplicates"] == []


def test_duplicate_allow_suppresses_registered_pair(tmp_path) -> None:
    repo = _mk_repo(tmp_path, _registry(
        {"notes": "dir"},
        allow=[{"files": ["notes/a.md", "notes/b.md"], "reason": "已判定保留"}]))
    (repo / "notes").mkdir()
    (repo / "notes" / "a.md").write_text(LONG + "\n", encoding="utf-8")
    (repo / "notes" / "b.md").write_text(LONG + "\n", encoding="utf-8")
    result = repo_surface.check(repo)
    assert result["duplicates"] == []
    assert result["ok"]


def test_allow_fingerprint_rejects_changed_body(tmp_path) -> None:
    """登记了对但正文换了 ⇒ 不再被吞：指纹不符必须重新报出。"""
    repo = _mk_repo(tmp_path, _registry(
        {"notes": "dir"},
        allow=[{"files": ["notes/a.md", "notes/b.md"], "sha256": "0" * 16}]))
    (repo / "notes").mkdir()
    (repo / "notes" / "a.md").write_text(LONG + "\n", encoding="utf-8")
    (repo / "notes" / "b.md").write_text(LONG + "\n", encoding="utf-8")
    assert len(repo_surface.check(repo)["duplicates"]) == 1


def test_default_threshold_is_120(tmp_path) -> None:
    """scan 不给 min_block_chars ⇒ 默认 120：100 字不报、130 字报（钉死默认值）。"""
    scan = {"dirs": ["notes"], "exclude_names": []}
    repo = _mk_repo(tmp_path, _registry({"notes": "dir"}, scan=scan))
    (repo / "notes").mkdir()
    short = "短" * 100
    (repo / "notes" / "a.md").write_text(short + "\n", encoding="utf-8")
    (repo / "notes" / "b.md").write_text(short + "\n", encoding="utf-8")
    assert repo_surface.check(repo)["duplicates"] == []
    long = "长" * 130
    (repo / "notes" / "c.md").write_text(long + "\n", encoding="utf-8")
    (repo / "notes" / "d.md").write_text(long + "\n", encoding="utf-8")
    assert len(repo_surface.check(repo)["duplicates"]) == 1


def test_fenced_code_with_blank_lines_is_not_prose(tmp_path) -> None:
    """含空行的代码块必须先整篇剥除，不能切成两段当正文比对（评审 P1 回归钉）。"""
    repo = _mk_repo(tmp_path, _registry({"notes": "dir"}))
    (repo / "notes").mkdir()
    code = "```text\n" + ("x = 1\n" * 40) + "\n" + ("y = 2\n" * 40) + "```\n"
    (repo / "notes" / "a.md").write_text(code + "\n", encoding="utf-8")
    (repo / "notes" / "b.md").write_text(code + "\n", encoding="utf-8")
    assert repo_surface.check(repo)["duplicates"] == []


def test_malformed_registry_entry_raises(tmp_path) -> None:
    repo = _mk_repo(tmp_path, {"version": 1, "top_level": {"scripts": "dir"}})
    with pytest.raises(repo_surface.RegistryError):
        repo_surface.check(repo)


def test_atlas_check_wiring_emits_row(tmp_path) -> None:
    """`atlas_check` 的接线必须有钉：删掉调用/改成恒 SKIP 必须被本用例接住。"""
    from scripts import atlas_check

    repo = _mk_repo(tmp_path, _registry({"scripts": "dir"}))
    (repo / "scripts").mkdir()
    rows = atlas_check.Row()
    atlas_check.check_repo_surface(repo, rows)
    assert [r["name"] for r in rows.rows] == ["仓库面治理"]
    assert rows.rows[0]["status"] == "ok"

    bare = tmp_path / "bare"
    bare.mkdir()
    rows2 = atlas_check.Row()
    atlas_check.check_repo_surface(bare, rows2)
    assert rows2.rows[0]["status"] == "SKIP"


def test_violation_is_fail_not_warn(tmp_path) -> None:
    """M291：未登记顶层条目 ⇒ `atlas_check` 行必须 FAIL（不是 WARN/ok）并置 `rows.failed`；
    变异：删掉 FAIL 分支（改回 WARN）⇒ 本用例红。"""
    from scripts import atlas_check

    repo = _mk_repo(tmp_path, _registry({"scripts": "dir"}))
    (repo / "scripts").mkdir()
    (repo / "rogue").mkdir()
    rows = atlas_check.Row()
    atlas_check.check_repo_surface(repo, rows)
    assert rows.rows[0]["status"] == "FAIL", rows.rows[0]
    assert rows.failed is True
    assert "rogue" in rows.rows[0]["detail"]


def test_shadow_exits_zero_and_strict_exits_one(tmp_path, capsys) -> None:
    """M292：`repo_surface.py` 默认 shadow exit 0、`--strict` 遇违规 exit 1；
    变异：删掉 `--strict` 分支（恒 exit 0）⇒ 本用例红。"""
    repo = _mk_repo(tmp_path, _registry({"scripts": "dir"}))
    (repo / "scripts").mkdir()
    (repo / "rogue").mkdir()
    assert repo_surface.main(["--root", str(repo)]) == 0
    assert "未登记" in capsys.readouterr().out
    assert repo_surface.main(["--root", str(repo), "--strict"]) == 1


def test_missing_registry_is_skip_not_pass(tmp_path, capsys) -> None:
    """非源仓（无登记表）⇒ SKIP 且 exit 0；check() 不得静默返回绿。"""
    with pytest.raises(repo_surface.RegistryError):
        repo_surface.check(tmp_path)
    assert repo_surface.main(["--root", str(tmp_path)]) == 0
    assert "SKIP" in capsys.readouterr().out
