#!/usr/bin/env python3
"""安装器 golden 归一化单测（RFC-20261216-01 #8）。

只钉“版本噪声被消掉、载荷变化仍可见”，不跑 8 个装配场景（那是 harness --check 的事）。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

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
