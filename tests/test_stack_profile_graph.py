#!/usr/bin/env python3
"""`validate_stack_profile.py` 的 graph 段退役判据（RFC-20261119-01 / D202）。

契约现状：graph 段已随外部 AST 图谱退役**从契约移除**——检测到顶层 `graph:` 段
（含 `graph: null` / 标量形态）⇒ FAIL + 一句修法（「请从 stack-profile.yaml 中删除
该段」）；段缺失 ⇒ 无该行、整体不受影响（解析器已不收该段内容）。

变异（喂坏输入必红）：`graph:` 任意形态 ⇒ FAIL；检测判据摘除（顶层键放行）⇒ 红。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = PKG_ROOT / "validators" / "validate_stack_profile.py"

PROFILE_HEAD = """product: 夹具
apps:
  - name: frontend
    path: frontend
    kind: frontend
    role: landing
    stack: 夹具
"""


def run_validator(root: Path) -> tuple[int, str]:
    p = subprocess.run([sys.executable, str(VALIDATOR), "--root", str(root), "--json"],
                       capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout


def mk(root: Path, graph_block: str) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(PROFILE_HEAD + graph_block,
                                                         encoding="utf-8")


def test_any_graph_declaration_fails() -> None:
    """方案 A（显式拒收）：映射 / null / 标量三种存量形态一律 FAIL，文案给删除修法。"""
    for label, block in (("映射", 'graph:\n  backend: cgc   # 历史声明\n  pinned: "0.6.13"\n'),
                         ("null", "graph: null\n"),
                         ("标量", "graph: cgc\n")):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk(root, block)
            code, out = run_validator(root)
            assert code == 1, (label, out)
            data = json.loads(out)
            assert data["status"] == "FAIL", (label, data["status"])
            row = next(c for c in data["checks"] if c["check"] == "graph 段（已移除）")
            assert row["level"] == "FAIL", (label, row)
            assert "删除该段" in row["detail"], (label, row["detail"])


def test_graph_among_other_sections_still_fails_once() -> None:
    """graph 段不是文件末段时同样命中（退役检测不依赖段位置）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, 'graph:\n  backend: cgc\n'
                 'e2e:\n  runner: node-playwright\n')
        code, out = run_validator(root)
        assert code == 1, out
        rows = [c for c in json.loads(out)["checks"] if "graph" in c["check"]]
        assert len(rows) == 1 and rows[0]["level"] == "FAIL", rows


def test_absent_graph_section_has_no_row_and_passes() -> None:
    """段缺失 = 现状正常态：无 graph 相关行，整体 PASS。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, "")
        code, out = run_validator(root)
        assert code == 0, out
        checks = json.loads(out)["checks"]
        assert not [c for c in checks if "graph" in c["check"]], checks
