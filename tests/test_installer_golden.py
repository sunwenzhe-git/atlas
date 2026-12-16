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
