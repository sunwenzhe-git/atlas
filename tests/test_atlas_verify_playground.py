#!/usr/bin/env python3
"""验收执行器的**常驻真跑回归**(RFC-20261025-02 / `DESIGN.md` D150;固化自 2026-10-25
合成靶场首咬,资产 = `tests/fixtures/verify_playground/`)。

设计:
- 资产 = 一棵最小合法采纳仓(beta.10 装配口径):stack-profile(`mode: none`)+ 单页 2 用例
  (改态语义,防恒真)+ 最小 PRD 组(变更/增量起步)+ 审查报告夹具 + 项目 prepare 钩子 + 静态页。
- 测试内装配:`install.sh --force` 装进 tmp(`--force` = tmp 无 git);`gen_e2e_scripts --apply`
  生成脚本;`http.server` 线程当靶场。**零后端依赖、零 /tmp 残留**——执行器的真跑级回归场。
- 前置判据:模块可解析(`pw_runner.probe`)+ 浏览器在(`probe_browser`)任一不成立 ⇒
  `pytest.skip`(真跑级测试如实跳过,与「E2E 真跑」门 SKIP 同语义,不假装绿)。
- 每测试自清场(`.atlas-run/` + `reviews/*-verify/` + 本测试运行面),互不依赖执行顺序。
- 运行面隔离(issue #66):仓外 run/evidence 落 tmp 根的**本次唯一目录**,经
  `ATLAS_RUN_DIR` / `ATLAS_EVIDENCE_DIR` 注入,配置与断言同源 ⇒ 并行会话不共用
  `/tmp/atlas-e2e/playground`。

断言对齐 D150 出库实录:全链绿批(pre 真跑/run=atlas_check 真跑/report 留档)、短路复跑、
注红批(run FAIL + trace 留证 + 不落档)、恢复复绿。
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import functools
import http.server
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from _platform import VALID_ENV_LABELS, is_windows, make_dir_link, platform_skip

PKG_ROOT = Path(__file__).resolve().parents[1]
ASSETS = PKG_ROOT / "tests" / "fixtures" / "verify_playground"
INSTALL = PKG_ROOT / "install.py"
VERIFY = PKG_ROOT / "scripts" / "atlas_verify.py"


def _load_pw_runner():
    spec = importlib.util.spec_from_file_location(
        "pw_runner_under_test", PKG_ROOT / "_support" / "pw_runner.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pw_skip_reason() -> str | None:
    """真跑前置不满足时返回**可读原因**（缺模块 / 缺浏览器分别说明），满足返回 None。

    2026-11-17：此前 `_pw_ready()` 定义了却从未接进 skipif，缺 Playwright 的机器上
    run 步直接红、docstring 承诺的「不假装绿」没兑现。这里把判据接进 pytestmark，
    且 skip 原因必须写明缺什么。
    """
    try:
        pw = _load_pw_runner()
    except Exception as exc:  # 连支持模块都加载不了时，不许打断 collection
        return (f"Playwright 支持模块不可加载（{exc.__class__.__name__}: {exc}）"
                "——真跑级测试如实跳过，不算通过")
    probe_root = PKG_ROOT if (PKG_ROOT / "node_modules").is_dir() else None
    if probe_root is not None:
        try:
            ok, why = pw.probe(probe_root)
            if not ok:
                return (f"缺少 Playwright 依赖（probe: {why}）"
                        "——真跑级测试如实跳过，不算通过")
            browser_ok, why = pw.probe_browser(probe_root)
            if not browser_ok:
                return (f"缺少 Playwright 浏览器（probe_browser: {why}）"
                        "——真跑级测试如实跳过，不算通过")
        except Exception as exc:
            return (f"Playwright 探测失败（{exc.__class__.__name__}: {exc}）"
                    "——真跑级测试如实跳过，不算通过")
        return None
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "probe-scripts"
        d.mkdir(parents=True, exist_ok=True)
        try:
            ok, why = pw.probe(d)
            if not ok:
                return (f"缺少 Playwright 依赖（probe: {why}）"
                        "——真跑级测试如实跳过，不算通过")
            browser_ok, why = pw.probe_browser(d)
            if not browser_ok:
                return (f"缺少 Playwright 浏览器（probe_browser: {why}）"
                        "——真跑级测试如实跳过，不算通过")
        except Exception as exc:
            return (f"Playwright 探测失败（{exc.__class__.__name__}: {exc}）"
                    "——真跑级测试如实跳过，不算通过")
    return None


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _runtime_dirs(root: Path) -> tuple[Path, Path]:
    """本次运行的仓外运行面(run, evidence)——**与 playground 同生同灭**。

    D194 的默认落点 `/tmp/atlas-e2e/<basename>/current|evidence` 只按仓名区分,本测试的仓名
    恒为 `playground` ⇒ 并行会话与历史批次共用同一目录(issue #66)。这里按 tmp 根分配唯一
    目录并注入 `ATLAS_RUN_DIR` / `ATLAS_EVIDENCE_DIR`:生成配置(gen_e2e_scripts 的
    `outside()` 归一化)与断言读的是同一组值,且与任何别的会话无关。
    """
    return root.parent / "run", root.parent / "evidence"


@pytest.fixture(scope="module")
def playground():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "playground"
        shutil.copytree(ASSETS, root)
        port = _free_port()
        profile_text = (
            (ASSETS / "product" / "stack-profile.yaml.tpl")
            .read_text(encoding="utf-8")
            .replace("{PORT}", str(port))
        )
        nm_src = PKG_ROOT / "node_modules"
        nm_dst = root / "node_modules"
        if (nm_src / "@playwright" / "test").exists() and not nm_dst.exists():
            ok_link, err_link = make_dir_link(nm_dst, nm_src)
            if not ok_link:
                raise RuntimeError(f"无法为 verify_playground 创建 node_modules 链接：{err_link}")
            profile_text = profile_text.replace(
                "  scripts_dir: product/e2e/scripts\n",
                "  scripts_dir: product/e2e/scripts\n  node_modules: node_modules\n",
            )
        profile = root / "product" / "stack-profile.yaml"
        profile.write_text(profile_text, encoding="utf-8", newline="\n")

        r = subprocess.run([sys.executable, str(INSTALL), "--target", str(root), "--force"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        assert r.returncode == 0, r.stderr[-800:]
        assert (root / ".atlas" / "scripts" / "atlas_verify.py").is_file()

        g = subprocess.run([sys.executable, str(root / ".atlas" / "scripts" / "gen_e2e_scripts.py"),
                            "--root", str(root), "--apply"],
                           capture_output=True, text=True, timeout=300)
        assert g.returncode == 0, g.stderr[-800:]
        assert not list((root / "product" / "e2e" / "reviews").glob("*-baseline")), \
            "playground 的审查夹具未被接受（inputs/MANIFEST.json 缺失或过期）"

        # 复用成功档需要可枚举的应用身份；非 Git 项目的重跑另有反例。
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                    directory=str(root / "site"))
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            yield root
        finally:
            srv.shutdown()
            if is_windows() and nm_dst.exists():
                subprocess.run(["cmd", "/c", "rmdir", str(nm_dst)], capture_output=True)


def _clean_batches(root: Path) -> None:
    shutil.rmtree(root / "product/e2e/scripts/.atlas-run", ignore_errors=True)
    for d in (root / "product/e2e/reviews").glob("*-verify"):
        shutil.rmtree(d, ignore_errors=True)
    run_dir, evidence_dir = _runtime_dirs(root)
    shutil.rmtree(run_dir, ignore_errors=True)
    # 只清本测试自己的证据目录下的锁文件：不碰 `/tmp/atlas-e2e` 等机器共享目录。
    # 归档锁是 flock 咨询锁，陈旧空文件本不阻塞；显式清掉 = 不让「锁文件在不在」影响判据。
    (evidence_dir / ".index.lock").unlink(missing_ok=True)


def _run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    # 外层预算（issue #63，2026-11-13 提值，随对齐门预算 900→1800 同批上报；已追认 2026-11-27 维护者拍 A，QUEUE 案 11）：
    # 整链 = pre + check（对齐门 ≤1800s + E2E 真跑）+ backfill。旧外层 900s 曾**小于**
    # 门内预算：负载日对齐门装不进 900s，外层先杀——issue #63「900s 无输出不退出」
    # 的第二层根因（真跑门未触达的直接原因）。外层必须 ≥ 门内上限 + E2E 段，取 2400s。
    # 运行面走 `_runtime_dirs` 注入（issue #66）：atlas_check → Playwright config/teardown
    # 一路继承，断言与配置同源 ⇒ 并行会话互不踩。
    run_dir, evidence_dir = _runtime_dirs(root)
    env = {**os.environ,
           "ATLAS_RUN_DIR": str(run_dir),
           "ATLAS_EVIDENCE_DIR": str(evidence_dir)}
    return subprocess.run([sys.executable, str(VERIFY), "--root", str(root), *extra],
                          capture_output=True, text=True, timeout=2400, env=env)


def _archive(root: Path) -> Path | None:
    ds = list((root / "product/e2e/reviews").glob("*-verify"))
    return ds[0] if ds else None


# 自指守卫:install.sh 把本文件打进装配副本(.atlas/tests/)——副本态再跑会递归装仓
# (2026-10-25 实测:setup ERROR ×2)。真跑回归只在**源包态**运行(有 install.sh);
# 副本态 = 已在被执行的采纳仓内,如实 skip。
# 真跑前置(D124 两件事):Playwright 模块可解析 + 浏览器就位,任一不满足 ⇒ skip 并写明缺什么。
_PW_SKIP_REASON = _pw_skip_reason()
pytestmark = [
    platform_skip(
        expected_on=VALID_ENV_LABELS,
        kind="runtime_guard",
        reason="装配副本态(无 install.py)= 采纳仓内,真跑回归只在源包态运行",
        condition=not INSTALL.is_file(),
    ),
    platform_skip(
        expected_on=VALID_ENV_LABELS,
        kind="runtime_guard",
        reason=_PW_SKIP_REASON or "Playwright 模块与浏览器均已就位",
        condition=_PW_SKIP_REASON is not None,
    ),
]

@platform_skip(
    expected_on=VALID_ENV_LABELS,
    kind="runtime_guard",
    reason="固化资产缺失",
    condition=not ASSETS.is_dir(),
)
def test_playground_full_green_batch_and_short_circuit(playground) -> None:
    """真跑级咬合①②(D150 实录同款):全链绿批(pre 真跑/run=atlas_check 真跑/report 留档)
    + 短路复跑(real_run 0)。"""
    root = playground
    _clean_batches(root)
    r = _run(root)
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-400:])
    arch = _archive(root)
    assert arch is not None, r.stdout[-400:]
    report = json.loads((arch / "report.json").read_text(encoding="utf-8"))
    assert report["ok"] is True and report["real_run_count"] == 1, report
    steps = {s["name"]: s for s in report["steps"]}
    assert steps["pre"]["status"] == "ok"                       # prepare 真跑
    assert (root / ".verify/last-prepare").is_file()          # prepare cwd = 项目根(atlas-prepare.mjs 同款)
    assert any(row["name"].startswith("E2E") and row["status"] in {"ok", "WARN"}
               for row in report["rows"]), report["rows"]        # 真跑门(全局兜底 ⇒ WARN 合法;门名含空格,rows.name 只取首词——_parse_rows 已知局限)

    r2 = _run(root, "--json")
    assert r2.returncode == 0
    data = json.loads(r2.stdout)
    assert data["short_circuit"] is True and data["real_run_count"] == 0


def test_playground_red_batch_keeps_evidence_and_skips_archive(playground) -> None:
    """真跑级咬合③(D150 实录同款):注红(产品态破坏)⇒ run FAIL + trace 留证 + **不落档**;
    恢复后复绿重落档。注红 = 取证动作,red 不计缺陷判据(D148 注红条款)。

    trace 落点 = D194(2026-11-12)后的仓外运行面（本测试由 `_runtime_dirs` 注入
    `ATLAS_EVIDENCE_DIR`，与生成配置同源；config 的 global teardown 把失败构件归档进
    evidence/ 并记 index.json）。旧断言(runs/.atlas-run)是 beta.23 D108 时代的仓内落点,
    D194 后恒空——beta.35 发版全量回归排除 playground ⇒ 本咬合迟到一批(issue #63 复跑咬出)。
    断言带**起跑时间窗**(mtime ≥ 注红前):防同一证据根里更早批次的构件把本断言喂成假绿。
    """
    root = playground
    _clean_batches(root)
    stamp = time.time()                                      # 注红前起算的证据时间窗
    site = root / "site" / "index.html"
    original = site.read_text(encoding="utf-8")
    try:
        site.write_text(original.replace("验收靶场", "验收耙场"), encoding="utf-8")
        r = _run(root)
        assert r.returncode == 1, (r.stdout[-600:], r.stderr[-400:])
        # 与 `_run` 注入的 `ATLAS_EVIDENCE_DIR` 同源（`_runtime_dirs`）——不再按仓名拼
        # `/tmp/atlas-e2e/playground`（issue #66：那是全机器共享、并行会话互踩的固定目录）。
        _, evidence_dir = _runtime_dirs(root)
        traces = [p for p in evidence_dir.rglob("trace.zip")
                  if p.stat().st_mtime >= stamp - 5]
        assert traces, (f"失败批必须留 D108 证据(trace);D194 落点 {evidence_dir} 无本批构件",
                        sorted(p.name for p in evidence_dir.rglob("*"))[:20] if evidence_dir.is_dir() else "目录不存在")
        assert _archive(root) is None                            # 失败批不落档
    finally:
        site.write_text(original, encoding="utf-8")

    r2 = _run(root)
    assert r2.returncode == 0, r2.stdout[-600:]                   # 恢复后复绿重落档
    assert _archive(root) is not None
