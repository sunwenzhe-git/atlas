#!/usr/bin/env python3
"""`adapters/_graph.py`（轻量语义透镜辅助层）的「喂坏输入必红」判据。

为什么要它：impact 候选面与结构召回都以 FRAS 行解析为单源语法——解析静默漂移，
上层对账与召回全数失明。三侧：
  1. 行解析：合法行 / 注释空行 / 坏行 / `code:` 前缀剥离 / `-` 占位跳过；
  2. 反向 1-hop：两级透镜落点（global + current/<域>）+ 仓根 aoci.code.txt 兼容、
     R 边交集命中、排序去重、路径归一（反斜杠 / `./` 前缀）；
  3. 退役钉（RFC-20261119-01 / D202）：routes 适配器的 `--backend` 图谱通道已移除
     ——旗标不复存在（argparse 响亮拒绝），输出 JSON `backend` 恒为 `regex`。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_ROOT / "adapters"))
import _graph  # noqa: E402

ROUTES = PKG_ROOT / "adapters" / "routes.py"


# ---------------------------------------------------------------- 1. 行解析

def test_parse_full_line_with_code_deps() -> None:
    e = _graph.read_cognition_fras_line(
        "backend/app/api/routes/login.py[DU5T]: F:登录路由 | R:code:backend/app/utils.py, aoci:auth | A:login | S:-")
    assert e == {"path": "backend/app/api/routes/login.py", "tag": "DU5T",
                 "f": "登录路由", "r": ["backend/app/utils.py", "aoci:auth"],
                 "a": "login", "s": "-"}


def test_parse_comment_and_blank_and_bad_lines() -> None:
    assert _graph.read_cognition_fras_line("") is None
    assert _graph.read_cognition_fras_line("   ") is None
    assert _graph.read_cognition_fras_line("# 说明行") is None
    assert _graph.read_cognition_fras_line("这不是一行 FRAS") is None


def test_parse_minimal_line_f_r_s_absent() -> None:
    e = _graph.read_cognition_fras_line("a.py[X1]: F:仅功能 | R:-")
    assert e is not None and e["r"] == [] and e["a"] == "" and e["s"] == ""


def test_read_cognition_fras_missing_file_returns_empty(tmp_path) -> None:
    assert _graph.read_cognition_fras(tmp_path / "nope.fras") == []


# ---------------------------------------------------------------- 2. 反向 1-hop

def _mk_root(tmp_path: Path) -> Path:
    sd = tmp_path / ".atlas" / "spec" / "structure"
    (sd / "global").mkdir(parents=True)
    (sd / "current" / "auth").mkdir(parents=True)
    (sd / "global" / "cognition.fras").write_text(
        "shared/http.py[INFRA]: F:HTTP 封装 | R:- | A:- | S:-\n", encoding="utf-8")
    (sd / "current" / "auth" / "cognition.fras").write_text(
        "auth/login.py[AUTH]: F:登录 | R:code:shared/http.py,code:auth/token.py | A:- | S:-\n"
        "auth/token.py[AUTH]: F:令牌 | R:- | A:- | S:-\n", encoding="utf-8")
    return tmp_path


def test_reverse_1hop_hits_both_lens_levels(tmp_path) -> None:
    root = _mk_root(tmp_path)
    out = _graph.reverse_1hop_callers(root, ["shared/http.py"])
    assert out == ["auth/login.py"]


def test_reverse_1hop_multi_target_sorted_dedup(tmp_path) -> None:
    root = _mk_root(tmp_path)
    (root / ".atlas" / "spec" / "structure" / "global" / "cognition.fras").write_text(
        "shared/http.py[INFRA]: F:HTTP 封装 | R:- | A:- | S:-\n"
        "b_caller.py[INFRA]: F:b | R:code:shared/http.py | A:- | S:-\n"
        "a_caller.py[INFRA]: F:a | R:code:shared/http.py | A:- | S:-\n"
        "dup_caller.py[INFRA]: F:dup | R:code:shared/http.py | A:- | S:-\n",
        encoding="utf-8")
    (root / ".atlas" / "spec" / "structure" / "current" / "auth" / "cognition.fras").write_text(
        "dup_caller.py[AUTH]: F:dup | R:code:auth/token.py | A:- | S:-\n",
        encoding="utf-8")
    out = _graph.reverse_1hop_callers(root, ["shared/http.py", "auth/token.py"])
    # 排序 + 去重：dup_caller 同时出现在两级透镜只记一次
    assert out == ["a_caller.py", "b_caller.py", "dup_caller.py"]


def test_reverse_1hop_normalizes_backslash_and_dot(tmp_path) -> None:
    root = _mk_root(tmp_path)
    (root / ".atlas" / "spec" / "structure" / "global" / "cognition.fras").write_text(
        r"win\caller.py[INFRA]: F:w | R:code:.\shared\http.py | A:- | S:-" + "\n",
        encoding="utf-8")
    out = _graph.reverse_1hop_callers(root, ["shared/http.py"])
    assert out == ["auth/login.py", "win/caller.py"]


def test_reverse_1hop_reads_aoci_code_txt_fallback(tmp_path) -> None:
    root = _mk_root(tmp_path)
    (root / "aoci.code.txt").write_text(
        "legacy/caller.py[LEGACY]: F:旧 | R:code:shared/http.py | A:- | S:-\n", encoding="utf-8")
    out = _graph.reverse_1hop_callers(root, ["shared/http.py"])
    assert out == ["auth/login.py", "legacy/caller.py"]


def test_symbols_in_files_maps_path_level(tmp_path) -> None:
    out = _graph.symbols_in_files(tmp_path, ["a.py", "src/b.ts"])
    assert out == [{"name": "a.py", "path": "a.py"},
                   {"name": "src/b.ts", "path": "src/b.ts"}]


# ---------------------------------------------------------------- 3. 退役钉（routes 单通道）

PROFILE = """product: 夹具
apps:
  - name: frontend
    path: frontend
    kind: frontend
    role: landing
    stack: 夹具
"""


def run_routes(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROUTES), "--root", str(root),
                           "--out", str(root / ".adapter-out" / "routes.json"), *extra],
                          capture_output=True, text=True, timeout=60)


def test_routes_graph_backend_flag_is_retired(tmp_path: Path) -> None:
    """D202 退役钉：`--backend` 旗标随图谱通道移除——传入即被 argparse 响亮拒绝。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(PROFILE, encoding="utf-8")
        (root / "frontend").mkdir()
        (root / "frontend" / "page.tsx").write_text("export default () => null\n", encoding="utf-8")
        p = run_routes(root, "--backend", "graph")
        assert p.returncode != 0, (p.stdout, p.stderr)
        assert "unrecognized arguments: --backend" in p.stderr, p.stderr


def test_routes_output_backend_is_always_regex(tmp_path: Path) -> None:
    """单通道现状钉：输出 JSON `backend` 恒为 `regex`（下游消费面 schema 稳定）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(PROFILE, encoding="utf-8")
        (root / "frontend").mkdir()
        (root / "frontend" / "page.tsx").write_text("export default () => null\n", encoding="utf-8")
        p = run_routes(root)
        assert p.returncode == 0, p.stderr
        payload = json.loads((root / ".adapter-out" / "routes.json").read_text(encoding="utf-8"))
        assert payload["backend"] == "regex"
        assert "backend_fallback" not in payload


def test_retired_graph_symbols_are_gone() -> None:
    """防复活钉：cgc 接触面符号不得再出现在 `_graph` 模块命名空间。"""
    for name in ("GRAPH_BACKENDS", "INDEX_MARKER", "load_graph_config", "detect",
                 "freshness_key", "ensure_index", "query", "callers", "file_paths",
                 "die", "warn"):
        assert not hasattr(_graph, name), name
