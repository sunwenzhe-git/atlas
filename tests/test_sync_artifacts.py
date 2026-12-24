#!/usr/bin/env python3
"""联动税一键同步（`scripts/sync_artifacts.py`）的单元用例 + 源仓集成自检。"""
from __future__ import annotations

import json
from pathlib import Path

from scripts import sync_artifacts as sa

PKG_ROOT = Path(__file__).resolve().parents[1]


def _mini_platform(tmp_path: Path) -> Path:
    root = tmp_path
    col = root / "tests" / "fixtures" / "platform_collected"
    col.mkdir(parents=True)
    for env in sa.ENVS:
        (col / f"{env}.json").write_text(
            json.dumps({"collection_skipped_modules": [], "env": env,
                        "nodes": ["tests/test_a.py::test_x"]},
                       ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "tests" / "platform_skips.json").write_text(
        json.dumps({"baselines": {e: {"accepted_skips": 1, "collected": 1} for e in sa.ENVS},
                    "version": 1}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return root


def test_plan_platform_fixtures_rewrites_nodes_and_baselines(tmp_path: Path) -> None:
    root = _mini_platform(tmp_path)
    live = ["tests/test_a.py::test_x", "tests/test_b.py::test_y"]
    reports, writes = sa.plan_platform_fixtures(root, live)
    assert len(writes) == 4 + 1  # 4 轨 fixture + platform_skips
    assert any("nodes 1 → 2" in r for r in reports), reports
    for path, text in writes:
        path.write_text(text, encoding="utf-8")
    data = json.loads((root / "tests" / "fixtures" / "platform_collected" / "macos.json")
                      .read_text(encoding="utf-8"))
    assert data["nodes"] == live
    skips = json.loads((root / "tests" / "platform_skips.json").read_text(encoding="utf-8"))
    assert all(skips["baselines"][e]["collected"] == 2 for e in sa.ENVS)
    reports2, writes2 = sa.plan_platform_fixtures(root, live)
    assert reports2 == [] and writes2 == []


def test_plan_ledger_tokens_rewrites_drift_only(monkeypatch, tmp_path: Path) -> None:
    import sys

    scripts = PKG_ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from ledger_snapshot import rewrite as real_rewrite

    monkeypatch.setattr(sa, "_ledger", lambda root: (lambda r: {"校验器": "9"}, real_rewrite))
    root = tmp_path
    (root / "shared").mkdir()
    (root / "docs" / "map").mkdir(parents=True)
    (root / "shared" / "gates.md").write_text("共 〔数:校验器=5〕 个校验器\n", encoding="utf-8")
    (root / "docs" / "map" / "index.md").write_text("无占位漂移\n", encoding="utf-8")
    reports, writes = sa.plan_ledger_tokens(root)
    assert len(writes) == 1 and writes[0][0].name == "gates.md"
    assert "〔数:校验器〕5→9" in reports[0], reports
    assert "〔数:校验器=9〕" in writes[0][1]
    (root / "shared" / "gates.md").write_text(writes[0][1], encoding="utf-8")
    reports2, writes2 = sa.plan_ledger_tokens(root)
    assert writes2 == [] and reports2 == []


def test_sync_artifacts_check_green_on_current_repo() -> None:
    """源仓集成自检：`--check` 在当前仓应为全绿（夹具 / 占位 / 地图锚与实况一致）。"""
    assert sa.main(["--check"]) == 0
