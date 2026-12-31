#!/usr/bin/env python3
"""安装器 golden 归一化单测（RFC-20261216-01 #8）。

只钉“版本噪声被消掉、载荷变化仍可见”，不跑 8 个装配场景（那是 harness --check 的事）。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

HARNESS = (Path(__file__).resolve().parents[1]
           / "proposals" / "RFC-20261103-04-installer-golden" / "harness.py")


def _load():
    spec = importlib.util.spec_from_file_location("atlas_installer_golden", HARNESS)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _root(tmp_path: Path, version: str, payload: str = "print('x')\n") -> Path:
    root = tmp_path / f"v-{version}"
    files = {
        ".atlas/VERSION": f"{'a' * 16}\n2026-12-16T00:00:00Z\n/abs/pkg\n",
        ".atlas/MANIFEST.json": json.dumps({
            "digest": "b" * 16,
            "files": {"package.json": "c" * 64, "scripts/a.py": "d" * 64},
        }, ensure_ascii=False, indent=1) + "\n",
        ".atlas/package.json": json.dumps({"name": "atlas", "version": version},
                                          ensure_ascii=False, indent=1) + "\n",
        ".atlas/scripts/a.py": payload,
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _ctx(root: Path):
    return SimpleNamespace(root=root, pkg=root, tmp=root.parent)


def test_version_only_change_normalizes_to_same_snapshot(tmp_path: Path) -> None:
    mod = _load()
    a = mod.snapshot(_ctx(_root(tmp_path, "0.5.0-beta.16")))
    b = mod.snapshot(_ctx(_root(tmp_path, "0.5.0-beta.17")))
    assert a == b


def test_payload_change_still_differs(tmp_path: Path) -> None:
    mod = _load()
    a = mod.snapshot(_ctx(_root(tmp_path, "0.5.0-beta.16", "print('x')\n")))
    b = mod.snapshot(_ctx(_root(tmp_path, "0.5.0-beta.16", "print('y')\n")))
    assert a != b


def test_version_stamp_line_is_normalized() -> None:
    mod = _load()
    text = mod.normalize_text("  [ok] .atlas/VERSION 装配版本戳（0123456789abcdef）",
                              SimpleNamespace(root=Path("/tmp/r"), pkg=Path("/tmp/p"),
                                              tmp=Path("/tmp")))
    assert "0123456789abcdef" not in text
    assert "装配版本戳（<DIGEST>）" in text


# ── DEF-20261216-02：golden 行为面 / 载荷面分离（M355）───────────────────────
#
# 病灶：`compare()` 一直把两面混在一个 diffs 列表里。载荷面变动（装配文件内容变了）
# 与行为面变动（退出码 / 输出行变了）是**两种严重度完全不同**的事——前者常因真实
# 载荷更新而合法重录，后者是安装器行为回归。分开才能按面判定与分别放行。

def _expected(runs=None, files=None):
    return {"runs": runs or [], "tree": {"files": files or {}, "dirs": []}}


def test_compare_splits_behavior_and_payload() -> None:
    """`compare_split()` 把差异按面分开；`compare()` 仍返回合并列表（行为不变）。

    变异 M355：把 compare_split 退回「全部塞进 behavior」（或全部塞进 payload）
    ⇒ 本钉红。
    """
    mod = _load()
    expected = _expected(
        runs=[{"exit": 0, "output": ["ok"]}],
        files={"a.py": "h1", "b.py": "h2"},
    )
    actual = _expected(
        runs=[{"exit": 1, "output": ["boom"]}],       # 行为面变
        files={"a.py": "h1", "b.py": "CHANGED"},      # 载荷面变
    )
    split = mod.compare_split(expected, actual)
    assert set(split) == {"behavior", "payload"}, split
    assert split["behavior"], "退出码/输出变化必须落 behavior"
    assert any("exit" in d for d in split["behavior"]), split["behavior"]
    assert split["payload"], "文件内容变化必须落 payload"
    assert any("b.py" in d for d in split["payload"]), split["payload"]
    # 两面互不污染
    assert not any("b.py" in d for d in split["behavior"]), split["behavior"]
    assert not any("exit" in d for d in split["payload"]), split["payload"]


def test_compare_split_payload_only_is_empty_behavior() -> None:
    """只有载荷变动时 behavior 为空——这是「可合法重录」的判据面。"""
    mod = _load()
    expected = _expected(files={"a.py": "h1"})
    actual = _expected(files={"a.py": "h2"})
    split = mod.compare_split(expected, actual)
    assert split["behavior"] == [], split["behavior"]
    assert split["payload"], split["payload"]


def test_compare_split_behavior_only_is_empty_payload() -> None:
    """只有行为变动时 payload 为空——这是「行为回归」的判据面。"""
    mod = _load()
    expected = _expected(runs=[{"exit": 0, "output": ["ok"]}])
    actual = _expected(runs=[{"exit": 2, "output": ["ok"]}])
    split = mod.compare_split(expected, actual)
    assert split["payload"] == [], split["payload"]
    assert split["behavior"], split["behavior"]


def test_compare_still_returns_merged_list() -> None:
    """`compare()` 契约不变：返回合并后的 diffs 列表（既有调用方零改动）。"""
    mod = _load()
    expected = _expected(runs=[{"exit": 0, "output": ["ok"]}], files={"a.py": "h1"})
    actual = _expected(runs=[{"exit": 1, "output": ["ok"]}], files={"a.py": "h2"})
    merged = mod.compare(expected, actual)
    assert isinstance(merged, list)
    assert len(merged) >= 2, merged


# ── RFC-20261231-03 G/P8：guard-untracked 源包摘要验真与单行归一 ───────────────

def _guard_run(line: str) -> list[dict]:
    return [{"args": ["--update"], "exit": 0, "output": ["前文", line, "后文"]}]


def test_guard_untracked_correct_digest_normalizes_single_line() -> None:
    """恰一行完整提示、摘要与独立复算相等 ⇒ 只把该值换成标记。"""
    mod = _load()
    digest = "0123456789abcdef"
    line = f"         本副本（fixture-stamp）与当前源包（{digest}）不一致——覆盖自负。"
    runs = _guard_run(line)
    mod.normalize_guard_untracked_run(runs, digest)
    assert runs[0]["output"] == [
        "前文",
        "         本副本（fixture-stamp）与当前源包（<SOURCE_DIGEST>）不一致——覆盖自负。",
        "后文",
    ]


def test_guard_untracked_source_digest_recomputed_from_pkg_digest(tmp_path: Path) -> None:
    """摘要必须以 ctx.pkg 的 scripts/pkg_digest.py::digest 独立复算，而非取输出里的值。"""
    mod = _load()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "pkg_digest.py").write_text(
        "def digest(root):\n    return 'fedcba9876543210'\n", encoding="utf-8")
    assert mod.source_digest_for_guard_untracked(tmp_path) == "fedcba9876543210"
    assert not list(tmp_path.rglob("__pycache__"))


def test_guard_untracked_wrong_digest_fails() -> None:
    """M462 变异点：摘掉「捕获值 == 独立复算值」验真分支 ⇒ 错值被静默归一，本钉红。"""
    mod = _load()
    line = "         本副本（fixture-stamp）与当前源包（1111111111111111）不一致——覆盖自负。"
    runs = _guard_run(line)
    with pytest.raises(RuntimeError, match="独立复算"):
        mod.normalize_guard_untracked_run(runs, "2222222222222222")
    assert "1111111111111111" in runs[0]["output"][1]


def test_guard_untracked_duplicate_line_fails() -> None:
    mod = _load()
    line = "         本副本（fixture-stamp）与当前源包（aaaaaaaaaaaaaaaa）不一致——覆盖自负。"
    runs = [{"args": [], "exit": 0, "output": [line, line]}]
    with pytest.raises(RuntimeError, match="重复"):
        mod.normalize_guard_untracked_run(runs, "aaaaaaaaaaaaaaaa")


def test_guard_untracked_missing_line_fails() -> None:
    mod = _load()
    runs = _guard_run("         不相关的输出")
    with pytest.raises(RuntimeError, match="缺少"):
        mod.normalize_guard_untracked_run(runs, "aaaaaaaaaaaaaaaa")


def test_guard_untracked_rewording_or_format_change_fails() -> None:
    mod = _load()
    digest = "aaaaaaaaaaaaaaaa"
    variants = [
        f"         本副本（fixture-stamp）与当前源包（{digest}）不一致——请谨慎覆盖。",
        f"        本副本（fixture-stamp）与当前源包（{digest}）不一致——覆盖自负。",
        f"         本副本(fixture-stamp)与当前源包（{digest}）不一致——覆盖自负。",
        f"         提示：本副本（fixture-stamp）与当前源包（{digest}）不一致——覆盖自负。",
        f"         本副本（fixture-stamp）与当前源包（{digest}）不一致——覆盖自负。多余尾巴",
        f"         本副本（fixture-stamp）与当前源包（{digest.upper()}）不一致——覆盖自负。",
    ]
    for line in variants:
        with pytest.raises(RuntimeError, match="缺少"):
            mod.normalize_guard_untracked_run(_guard_run(line), digest)


def test_guard_untracked_other_scenario_output_is_not_rewritten() -> None:
    """其他场景/普通 normalize_text 不改写摘要值（归一仅限 guard-untracked 验真后单行）。"""
    mod = _load()
    digest = "aaaaaaaaaaaaaaaa"
    line = f"         本副本（fixture-stamp）与当前源包（{digest}）不一致——覆盖自负。"
    text = mod.normalize_text(
        line, SimpleNamespace(root=Path("/tmp/r"), pkg=Path("/tmp/p"), tmp=Path("/tmp")))
    assert digest in text
    assert "<SOURCE_DIGEST>" not in text
