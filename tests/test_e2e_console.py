#!/usr/bin/env python3
"""E2E 用例评审控制台（随包工具）的回归测试。

守护三件事（`3509 §B16` → `rings/e2e/reference.md` §10.1）：
  ① 控制台**在包内可启动**（不再是项目私有产物）；
  ② 静态资源能**从包内模板目录**取出——这是「随包分发」最容易漏的一环；
  ③ `/api/cases` 在用例真相源缺失时**如实报 problem**，不得静默空表。

    python3 tests/test_e2e_console.py
    pytest tests/test_e2e_console.py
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
import urllib.error
import urllib.request
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = PKG_ROOT / "scripts" / "e2e_console.py"
ASSETS = PKG_ROOT / "templates" / "e2e" / "console"


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_project(td: Path) -> Path:
    """迷你项目：`.atlas/{validators,scripts}` + `product/stack-profile.yaml`。

    与 `install.sh` 的落点一致——控制台按 `<root>/.atlas/...` 找解析器。
    """
    (td / ".atlas" / "validators").mkdir(parents=True)
    (td / ".atlas" / "scripts").mkdir(parents=True)
    shutil.copy(PKG_ROOT / "validators" / "validate_e2e_index.py", td / ".atlas" / "validators")
    shutil.copy(PKG_ROOT / "scripts" / "gen_e2e_scripts.py", td / ".atlas" / "scripts")
    (td / "product" / "e2e").mkdir(parents=True)
    # 最小合法索引（列头取契约常量，不手抄）——snapshot 靠列头对齐就会大声报错
    v = load("validate_e2e_index", "validators/validate_e2e_index.py")
    cols = list(v.MAIN_COLUMNS)
    (td / "product" / "e2e" / "e2e-index.md").write_text(
        "# E2E 索引\n\n| " + " | ".join(cols) + " |\n| " + " | ".join(["---"] * len(cols)) + " |\n",
        encoding="utf-8",
    )
    (td / "product" / "stack-profile.yaml").write_text(
        "product: demo\napps: []\ne2e:\n  app_base_url: http://127.0.0.1:9000\n",
        encoding="utf-8",
    )
    (td / "product" / "e2e" / "manual.md").write_text(
        "# 手工走查项\n\n- M-DEMO-001 | home | 演示手工项 | 自己点一遍\n",
        encoding="utf-8",
    )
    return td


def free_port() -> int:
    """**不要**用固定端口：4190 上可能已經跑着另一个控制台（实测踩到——本用例会去
    读别人的项目数据，断言看似“控制台能跑”实则测的不是本 fixture）。"""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def opener():
    """回环地址必须**直连**：环境里若设了 `HTTP_PROXY`，`urlopen` 会把 127.0.0.1 的请求
    也送去代理（本机实测 `HTTP Error 502` ⇒ 断言实际测的是代理而不是被测服务器）。
    显式绕代理，本用例才在测它声称测的东西。"""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


# ── RFC-20261104-01 S1：超时软杀 + 证据归档（P13 / S1-20） ─────────────────────

def _run_with_proc(cons, root: Path, proc, grace: float = 1.0):
    """直接驱动 `_run`（假 Popen），绕开真 Playwright。"""
    ledger = cons.Ledger(root, "tester")
    runner = cons.Runner(root, ledger, timeout=0, head=True, keep_open=False,
                         kill_grace_secs=grace)
    orig = cons.subprocess.Popen
    cons.subprocess.Popen = lambda *a, **k: proc  # type: ignore[assignment]
    try:
        runner._run({"id": "E2E-DEMO-001"}, "demo.spec.ts:3", 0, "app",
                    "http://127.0.0.1:8000", Path("/nonexistent/pw"), Path("/nonexistent/nm"))
    finally:
        cons.subprocess.Popen = orig
    return runner


def test_timeout_soft_kill_lets_trace_flush(monkeypatch) -> None:
    """P13/S1-20a：SIGTERM 后在 grace 内退出 ⇒ trace 完整归档、判定仍超时。

    变异 M180（退回硬杀）⇒ 进程没机会 flush ⇒ 本钉红。
    D194：运行目录在仓库外（`ATLAS_RUN_ROOT` 指向临时缓存），假进程按本次 run 目录写 trace。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        monkeypatch.setenv("ATLAS_RUN_ROOT", str(root / "_cache"))
        build_project(root)
        scripts = cons.load_layout(root).e2e_scripts_dir
        scripts.mkdir(parents=True, exist_ok=True)
        (scripts / ".atlas-trace-policy.json").write_text(
            '{"E2E-DEMO-001": {"request_assertion": false}}\n', encoding="utf-8")

        class SoftProc:
            stdout = iter(())

            def __init__(self) -> None:
                self.terminated = False
                self.killed = False

            def poll(self):
                return 0 if self.terminated else None

            def terminate(self) -> None:
                self.terminated = True
                rd = cons.run_workspace.latest_run_dir(root)
                assert rd is not None, "起跑必须先分配仓库外运行目录"
                (rd / "trace.zip").write_bytes(b"flushed-on-sigterm")

            def kill(self) -> None:
                self.killed = True

        proc = SoftProc()
        runner = _run_with_proc(cons, root, proc, grace=5.0)
        assert proc.terminated and not proc.killed
        assert runner.done["timeout"] is True and runner.done["ok"] is False
        ev = runner.done["evidence_archive"]
        assert ev and ev["status"] == "PASS", ev
        assert any(Path(f["path"]).name == "trace.zip" for f in ev["files"]), ev


def test_sigterm_ignored_escalates_to_sigkill_warn_partial(monkeypatch) -> None:
    """P13/S1-20b：忽略 SIGTERM ⇒ grace 到期 SIGKILL ⇒ WARN + partial。

    变异 M186（摘掉 grace 后 SIGKILL 回退）⇒ 进程永不退出、测试挂死/本钉红。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        monkeypatch.setenv("ATLAS_RUN_ROOT", str(root / "_cache"))
        build_project(root)

        class StubbornProc:
            stdout = iter(())

            def __init__(self) -> None:
                self.terminated = False
                self.killed = False

            def poll(self):
                return None

            def terminate(self) -> None:
                self.terminated = True

            def kill(self) -> None:
                self.killed = True

        proc = StubbornProc()
        runner = _run_with_proc(cons, root, proc, grace=0.5)
        assert proc.terminated and proc.killed, "grace 到期必须回退 SIGKILL"
        assert runner.done["timeout"] is True and runner.done["ok"] is False
        ev = runner.done["evidence_archive"]
        assert ev and ev["status"] == "WARN" and ev["partial"] is True, ev


def test_evidence_archive_outside_scripts_hash() -> None:
    """S1 钉：根 `.atlas-evidence/` 不进 `scripts_hash`（运行产物不造成指纹漂移）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        scripts = cons.load_layout(root).e2e_scripts_dir
        scripts.mkdir(parents=True)
        (scripts / "a.ts").write_text("export {};\n", encoding="utf-8")
        before = cons.scripts_hash(root)
        (root / ".atlas-evidence" / "x").mkdir(parents=True)
        (root / ".atlas-evidence" / "x" / "trace.zip").write_bytes(b"t")
        assert cons.scripts_hash(root) == before


def test_console_serves_from_package() -> None:
    assert CONSOLE.is_file(), "控制台脚本必须随包（.atlas/scripts/e2e_console.py）"
    assert (ASSETS / "index.html").is_file(), "控制台静态资源必须随包（.atlas/templates/e2e/console/）"

    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, str(CONSOLE), "--root", str(root), "--port", str(port)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            op = opener()
            page = None
            for _ in range(60):  # 有界等待启动（最多 ~6s）
                try:
                    page = op.open(base + "/", timeout=2).read()
                    break
                except (urllib.error.URLError, ConnectionError):
                    time.sleep(0.1)
            assert page is not None, "控制台未能在 6s 内启动"
            assert b"<html" in page.lower(), "根路径没有返回控制台页面"

            cases = json.loads(op.open(base + "/api/cases?source=app", timeout=5).read())
            assert "sources" in cases, cases
            assert cases.get("problem") is None, f"最小合法索引不应报 problem：{cases.get('problem')}"
            assert cases.get("cases") == [], cases.get("cases")
            assert cases["sources"]["app"]["base_url"] == "http://127.0.0.1:9000", cases
            # 手工项（用户 2026-10-01 设计）：payload 携带 manual.md 条目
            assert cases["manual"] == [
                {"id": "M-DEMO-001", "page": "home", "title": "演示手工项", "note": "自己点一遍"},
            ], cases.get("manual")
            # 存在性披露（RFC-20261015-01）：文件在 ⇒ created
            assert cases["manual_state"] == "created", cases.get("manual_state")
            assert "prototype" not in cases["sources"], cases["sources"]

            for asset in ("/app.js", "/console.css"):
                body = op.open(base + asset, timeout=5).read()
                assert body, f"{asset} 取不到（静态资源没随包）"
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:  # pragma: no cover
                proc.kill()


def test_manual_absence_is_disclosed_not_silent() -> None:
    """`manual.md` 不存在 ⇒ payload 带 `manual_state: "missing"`（前端据此在 meta 行显式披露
    「未创建」）。`RFC-20261015-01` / issue #10：文件缺失 = 空清单不阻塞不变，但「没有」
    与「忘了」不得同形——明确级别的暴露载体。变异证明 **M73**：摘掉 `manual_state` 通道
    ⇒ 本用例红（回落静默空栏）。
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        (root / "product" / "e2e" / "manual.md").unlink()      # 夹具前提：清单未创建
        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, str(CONSOLE), "--root", str(root), "--port", str(port)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            op = opener()
            page = None
            for _ in range(60):
                try:
                    page = op.open(base + "/", timeout=2).read()
                    break
                except (urllib.error.URLError, ConnectionError):
                    time.sleep(0.1)
            assert page is not None
            cases = json.loads(op.open(base + "/api/cases?source=app", timeout=5).read())
            assert cases["manual"] == [], cases.get("manual")
            assert cases["manual_state"] == "missing", cases.get("manual_state")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:  # pragma: no cover
                proc.kill()


def main() -> int:
    tests = [test_console_serves_from_package, test_manual_absence_is_disclosed_not_silent]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ✓ {t.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"  ✗ {t.__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  ✗ {t.__name__}: {type(exc).__name__}: {exc}")
    print(f"{'FAIL' if failed else 'PASS'} ({len(tests) - failed}/{len(tests)})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())


def test_snapshot_carries_mock_lines_for_badge() -> None:
    """契约 §5.8 桩披露（2026-10-12）：snapshot 把分片 `mock:` 行随用例带给前端——
    MOCKED 徽标的数据面（静态事实 = 用例声明了桩；运行时命中由 `[atlas-mock]` 日志行承载）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        v = load("validate_e2e_index", "validators/validate_e2e_index.py")
        cols = list(v.MAIN_COLUMNS)
        (root / "product" / "e2e" / "e2e-index.md").write_text(
            "# E2E 索引\n\n| " + " | ".join(cols) + " |\n| " + " | ".join(["---"] * len(cols)) + " |\n"
            "| E2E-USERS-001 | users | 空态缺省页 | acceptance | AC-U-001 | | red | | "
            "[cases/users.md#e2e-users-001](cases/users.md#e2e-users-001) |\n", encoding="utf-8")
        (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
        (root / "product" / "e2e" / "cases" / "users.md").write_text(
            "# users 页面用例\n\n## E2E-USERS-001 空态缺省页\n\n```atlas-case\n"
            "id: E2E-USERS-001\nintent: 列表为空时渲染缺省占位\npages:\n  - users\n"
            "mock:\n  - GET /api/v1/users -> fixtures/users/empty.json\n"
            "step:\n  - goto /users\nexpected:\n  - visible users-empty-placeholder\n"
            "testid:\n  - users-empty-placeholder\n```\n", encoding="utf-8")
        snap = cons.snapshot(root)
        case = next(c for c in snap["cases"] if c["id"] == "E2E-USERS-001")
        assert case["mock"] == ["GET /api/v1/users -> fixtures/users/empty.json"], case["mock"]


def _users_case_md(expected: str = "visible users-empty-placeholder",
                   step: str = "goto /users") -> str:
    return (
        "# users 页面用例\n\n## E2E-USERS-001 空态缺省页\n\n```atlas-case\n"
        "id: E2E-USERS-001\nintent: 列表为空时渲染缺省占位\npages:\n  - users\n"
        "mock:\n  - GET /api/v1/users -> fixtures/users/empty.json\n"
        f"step:\n  - {step}\nexpected:\n  - {expected}\n"
        "testid:\n  - users-empty-placeholder\n```\n")


def test_case_content_hash_ignores_comments_and_blank_lines() -> None:
    """D198：内容指纹只认断言/步骤内容；注释与排版空行不触发重审。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        cases = root / "product" / "e2e" / "cases"
        cases.mkdir(parents=True, exist_ok=True)
        f = cases / "users.md"
        f.write_text(_users_case_md(), encoding="utf-8")
        base = cons.case_content_hashes(root)["E2E-USERS-001"]
        # 注释 + 空行 + 行内多余空格 ⇒ 不改变指纹
        f.write_text(_users_case_md(step="goto /users   # 入口页").replace(
            "expected:\n", "\n\nexpected:\n"), encoding="utf-8")
        assert cons.case_content_hashes(root)["E2E-USERS-001"] == base
        # 只改 expected ⇒ 内容变，需重审
        f.write_text(_users_case_md(expected="visible users-empty-illustration"), encoding="utf-8")
        assert cons.case_content_hashes(root)["E2E-USERS-001"] != base


def test_case_review_state_content_hash_beats_regenerated_spec() -> None:
    """D198：spec 块 / 共享脚本 / 应用代码全变，但用例内容没变 ⇒ 仍「已审」。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    snap = {"reviewed": {"pass": True},
            "prov": {"head_sha": "h1", "git_dirty": False,
                     "fp": {"script": "users.spec.ts:3", "block": "b1", "rest": "r1",
                            "shared": "s1", "app": "a1", "case": "c1"}}}
    current = {"head_sha": "h2", "scripts_hash": "x",
               "case": {"E2E-USERS-001": "c1"},
               "cases": {"E2E-USERS-001": {"script": "users.spec.ts:3", "block": "b2", "rest": "r2"}},
               "shared_hash": "s2", "app_hash": "a2"}
    got = cons.case_review_state("E2E-USERS-001", snap, current)
    assert got["state"] == "fresh", got
    assert "warning" not in got, got


def test_case_review_state_content_hash_change_needs_review() -> None:
    """D198：`expected` / `testid` 等真实内容变化 ⇒ stale（只作废这条）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    snap = {"reviewed": {"pass": True},
            "prov": {"head_sha": "h1", "fp": {"script": "users.spec.ts:3", "block": "b1",
                                              "rest": "r1", "case": "c1"}}}
    current = {"head_sha": "h1", "scripts_hash": "x", "case": {"E2E-USERS-001": "c2"},
               "cases": {}, "shared_hash": "s1"}
    got = cons.case_review_state("E2E-USERS-001", snap, current)
    assert got["state"] == "stale" and "内容变动" in got["reason"], got


def test_case_review_state_legacy_fp_adopts_current_content() -> None:
    """D198 迁移：旧账本无内容指纹 ⇒ 按当前 md 内容沿用已审（生成器升级致块变不算重审）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    snap = {"reviewed": {"pass": True},
            "prov": {"head_sha": "h1", "fp": {"script": "users.spec.ts:3", "block": "b1",
                                              "rest": "r1", "shared": "s1", "app": "a1"}}}
    current = {"head_sha": "h2", "scripts_hash": "x2",
               "case": {"E2E-USERS-001": "c1"},
               "cases": {"E2E-USERS-001": {"script": "users.spec.ts:3", "block": "b9", "rest": "r9"}},
               "shared_hash": "s2", "app_hash": "a2"}
    got = cons.case_review_state("E2E-USERS-001", snap, current)
    assert got["state"] == "fresh", got
    # 解析不到该用例（无 case map）时退回块比较，真换脚本仍会 stale
    current.pop("case")
    got = cons.case_review_state("E2E-USERS-001", snap, current)
    assert got["state"] == "stale" and "用例脚本变动" in got["reason"], got


def test_snapshot_splits_multi_value_ac_for_display() -> None:
    """RFC-20261111-03 §1.6（控制台消费点）：多值 `关联AC` 拆成 token 列表，页面不回显原始分隔串。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        v = load("validate_e2e_index", "validators/validate_e2e_index.py")
        cols = list(v.MAIN_COLUMNS)
        (root / "product" / "e2e" / "e2e-index.md").write_text(
            "# E2E 索引\n\n| " + " | ".join(cols) + " |\n| "
            + " | ".join(["---"] * len(cols)) + " |\n"
            "| E2E-USERS-001 | users | 空态缺省页 | acceptance | AC-U-001、AC-U-002 | | red | | "
            "[cases/users.md#e2e-users-001](cases/users.md#e2e-users-001) |\n", encoding="utf-8")
        (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
        (root / "product" / "e2e" / "cases" / "users.md").write_text(
            "# users 页面用例\n\n## E2E-USERS-001 空态缺省页\n\n```atlas-case\n"
            "id: E2E-USERS-001\nintent: 列表为空时渲染缺省占位\npages:\n  - users\n"
            "step:\n  - goto /users\nexpected:\n  - visible users-empty-placeholder\n"
            "testid:\n  - users-empty-placeholder\n```\n", encoding="utf-8")
        snap = cons.snapshot(root)
        case = next(c for c in snap["cases"] if c["id"] == "E2E-USERS-001")
        assert case["ac"] == "AC-U-001", case
        assert case["acs"] == ["AC-U-001", "AC-U-002"], case


def _case_row(need: str) -> str:
    """一行带 `需求` 列值的索引行（其余列与夹具口径一致）。"""
    v = load("validate_e2e_index", "validators/validate_e2e_index.py")
    cols = list(v.MAIN_COLUMNS)
    return ("# E2E 索引\n\n| " + " | ".join(cols) + " |\n| "
            + " | ".join(["---"] * len(cols)) + " |\n"
            f"| E2E-USERS-001 | users | 空态缺省页 | acceptance | AC-U-001 | {need} | red | | "
            "[cases/users.md#e2e-users-001](cases/users.md#e2e-users-001) |\n")


def _single_case_project(root: Path, need: str) -> None:
    (root / "product" / "e2e" / "e2e-index.md").write_text(_case_row(need), encoding="utf-8")
    (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
    (root / "product" / "e2e" / "cases" / "users.md").write_text(
        "# users 页面用例\n\n## E2E-USERS-001 空态缺省页\n\n```atlas-case\n"
        "id: E2E-USERS-001\nintent: 列表为空时渲染缺省占位\npages:\n  - users\n"
        "step:\n  - goto /users\nexpected:\n  - visible users-empty-placeholder\n"
        "testid:\n  - users-empty-placeholder\n```\n", encoding="utf-8")


def test_snapshot_resolves_need_title_from_task_prd() -> None:
    """需求名主行（2026-11-22 用户指认）：索引 `需求` 列 = 日期前缀 slug，需求名从
    `.atlas/tasks/<剥日期前缀>/prd.md` 的 H1 解析——控制台「需求」主行展示人读名，
    搜索面（app.js haystack）必须能被需求名/ slug 命中。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        _single_case_project(root, "11-16-kb-personal")
        task = root / ".atlas" / "tasks" / "kb-personal"
        task.mkdir(parents=True)
        (task / "prd.md").write_text(
            "# 企业知识库个人空间检索\n\natlas-acceptance: none(reason=demo)\n\n## Goal\n\n目标正文。\n",
            encoding="utf-8")
        snap = cons.snapshot(root)
        case = next(c for c in snap["cases"] if c["id"] == "E2E-USERS-001")
        assert case["need"] == "11-16-kb-personal", case
        assert case["need_title"] == "企业知识库个人空间检索", case


def test_need_title_reads_archive_layout_and_falls_back_to_none() -> None:
    """需求名解析三候选（原样 → 剥日期前缀 → 归档）+ fail-soft：任务卡缺失 = None，
    快照不得因此响（需求名是展示增强，不是判据）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        _single_case_project(root, "11-16-kb-personal")
        snap = cons.snapshot(root)  # 无任务卡：None，快照照常出
        case = next(c for c in snap["cases"] if c["id"] == "E2E-USERS-001")
        assert case["need_title"] is None, case
        arch = root / ".atlas" / "tasks" / "archive" / "2026-11" / "kb-personal"
        arch.mkdir(parents=True)
        (arch / "prd.md").write_text("# 归档需求标题\n", encoding="utf-8")
        snap = cons.snapshot(root)
        case = next(c for c in snap["cases"] if c["id"] == "E2E-USERS-001")
        assert case["need_title"] == "归档需求标题", case


def test_node_ids_extracts_ts_lines_and_skips_blocked() -> None:
    """契约 §10.1（2026-10-12 迁移批）：node_ids() 解析 .spec.ts 中的行号，
    作为 Playwright 原生单用例过滤标记（file:line）；且 test.skip（blocked 用例）
    与零步基线不被匹配。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        scripts = Path(td)
        (scripts / "demo.spec.ts").write_text(
            "import { test } from './atlas-hold';\n"
            "test('test_demo__zero_step_baseline', async ({ page }) => {});\n"
            "test('E2E-DEMO-001 正常用例', async ({ page }) => {\n"
            "  await page.goto('/');\n"
            "});\n"
            "test.skip('E2E-DEMO-002 blocked用例', async ({ page }) => {\n"
            "});\n",
            encoding="utf-8"
        )
        mapping = cons.node_ids(scripts)
        assert mapping == {"E2E-DEMO-001": "demo.spec.ts:3"}, mapping


def test_resolve_pw_and_runner_fail_loud_on_missing_executable(monkeypatch) -> None:
    """契约 §10.1：Runner 解析不到可执行文件时诚实拒绝，不起盲目失败的子进程。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    monkeypatch.setattr(cons.shutil, "which", lambda cmd: None)
    monkeypatch.delenv("NODE_PATH", raising=False)
    monkeypatch.setattr(cons.subprocess, "run", lambda *args, **kwargs: type("Proc", (), {"returncode": 1, "stdout": "", "stderr": ""})())
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        # 无 profile
        pw, nm, why, _note = cons.resolve_pw(root)
        assert pw is None and "stack-profile.yaml" in why

        # profile 未声明 e2e.node_modules
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e: { runner: node-playwright }\n", encoding="utf-8"
        )
        pw, nm, why, _note = cons.resolve_pw(root)
        assert pw is None and "node_modules" in why

        # runner.start 必须直接返回 False 并告知原因
        ledger = cons.Ledger(root, "tester")
        runner = cons.Runner(root, ledger, timeout=60, head=True)
        ok, reason = runner.start({"id": "E2E-DEMO-001"}, "demo.spec.ts:3", 500, "app", "http://127.0.0.1:8000")
        assert not ok
        assert "node-playwright 不可用" in reason


def test_runner_injects_slowmo_via_env_not_cli_flag() -> None:
    """F11（2026-10-14）：Playwright `test` 子命令**没有** `--slowmo` 旗标
    （1.64 实测 `unknown option '--slowmo=…'`，回放直接 exit 1）——慢动作经
    `ATLAS_SLOWMO` 环境变量注入生成配置的 `launchOptions.slowMo`。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    captured: dict = {}

    class FakeProc:
        stdout = iter(())
        returncode = 0

        def poll(self) -> int:
            return 0

        def kill(self) -> None:
            pass

    def fake_popen(cmd, cwd=None, stdout=None, stderr=None, text=None, bufsize=None, env=None, **kwargs):
        captured["cmd"] = list(cmd)
        captured["env"] = dict(env or {})
        return FakeProc()

    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        ledger = cons.Ledger(root, "tester")
        runner = cons.Runner(root, ledger, timeout=60, head=True, keep_open=False)
        orig = cons.subprocess.Popen
        cons.subprocess.Popen = fake_popen
        try:
            runner._run({"id": "E2E-DEMO-001"}, "demo.spec.ts:3", 700, "app",
                        "http://127.0.0.1:8000",
                        Path("/nonexistent/playwright"), Path("/nonexistent/nm"))
        finally:
            cons.subprocess.Popen = orig

    assert not any(str(a).startswith("--slowmo") for a in captured["cmd"]), captured["cmd"]
    assert "--headed" in captured["cmd"], captured["cmd"]
    assert captured["env"].get("ATLAS_SLOWMO") == "700", captured["env"]
    assert captured["env"].get("ATLAS_BASE_URL") == "http://127.0.0.1:8000"


def test_runner_disables_playwright_test_timeout_only_in_hold_mode() -> None:
    """D126（2026-10-21）：Playwright 默认 test timeout（30s）**覆盖 fixture teardown**——
    `atlas-hold.ts` 的留窗等待会在约 30s 处被判超时并强制关窗（实测：
    `Tearing down "atlasHold" exceeded the test timeout of 30000ms`）⇒ 用户看到「跑完仍自动
    关闭」。持窗模式必须传 `--timeout=0`，让控制台的 wall-clock `--timeout` 成为唯一超时
    真相源；自动关窗模式不传，保留运行器原生 30s 兜底（防孤儿进程）。

    变异 **M127**：摘掉持窗分支的 `--timeout=0` ⇒ 本钉红，还原逐字节一致。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")

    class FakeProc:
        stdout = iter(())
        returncode = 0

        def poll(self) -> int:
            return 0

        def kill(self) -> None:
            pass

    def run_with(keep_open: bool) -> tuple[list[str], dict]:
        captured: dict = {}

        def fake_popen(cmd, cwd=None, stdout=None, stderr=None, text=None, bufsize=None, env=None, **kwargs):
            captured["cmd"] = list(cmd)
            captured["env"] = dict(env or {})
            return FakeProc()

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ledger = cons.Ledger(root, "tester")
            runner = cons.Runner(root, ledger, timeout=60, head=True, keep_open=keep_open)
            orig = cons.subprocess.Popen
            cons.subprocess.Popen = fake_popen
            try:
                runner._run({"id": "E2E-DEMO-001"}, "demo.spec.ts:3", 0, "app",
                            "http://127.0.0.1:8000",
                            Path("/nonexistent/playwright"), Path("/nonexistent/nm"))
            finally:
                cons.subprocess.Popen = orig
        return captured["cmd"], captured["env"]

    hold_cmd, hold_env = run_with(True)
    assert "--timeout=0" in hold_cmd, hold_cmd
    assert hold_env.get("ATLAS_KEEP_OPEN") == "1", hold_env

    auto_cmd, auto_env = run_with(False)
    assert "--timeout=0" not in auto_cmd, auto_cmd
    assert "ATLAS_KEEP_OPEN" not in auto_env, auto_env


# ── 2026-10-18 v3 现场实证移植批（D110）：执行前的项目数据准备钩子 ──────────────────────
def test_prepare_hook_runs_before_case_and_refuses_on_failure() -> None:
    """契约 §10「执行」（D110，v3 现场实证移植）：项目自带 `product/e2e/scripts/atlas-prepare.mjs`
    ⇒ 控制台**每条用例先跑它**（`node`，cwd = 项目根，180s 上限，且不占用例超时窗——在计时
    起点之前）；失败（非零）/ 起不动 ⇒ **拒绝执行该用例**并按 `done` 完整形状如实上报（带
    `prep_failed` 标记），真跑子进程**不得被启动**。共享状态型靶场的残留实体会让 count 类
    断言系统性偏移，拒跑优于静默跑偏。

    变异证明 **M94**：摘掉 prepare 钩子段（`if prep.is_file():` 恒假）⇒ 本钉红（真跑被起、
    无 `prep_failed`），还原逐字节一致。

    D121（2026-10-20）：prepare 子进程 env 必带 `ATLAS_CASE_ID` = 当前用例 ID——项目脚本据此
    只准备该用例依赖的数据，避免一组用例的前置缺失把无关用例挡在 prepare 阶段。变异 **M121**：
    摘掉 env 传参 ⇒ 本钉红（case 上下文丢失），还原逐字节一致。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    seen: dict = {"rc": 0}

    def fake_run(cmd, cwd=None, timeout=None, **kw):
        seen["calls"] = seen.get("calls", [])
        seen["calls"].append(("prepare", cmd[0], cwd, timeout,
                              (kw.get("env") or {}).get("ATLAS_CASE_ID"),
                              (kw.get("env") or {}).get("NODE_PATH")))
        if seen.get("explode"):
            raise subprocess.TimeoutExpired("node", 180)
        return type("Proc", (), {"returncode": seen["rc"], "stdout": "prep ok\n", "stderr": "err"})()

    class FakeProc:
        stdout = iter(())
        returncode = 0

        def poll(self) -> int:
            return 0

        def kill(self) -> None:
            pass

    def fake_popen(cmd, cwd=None, **kw):
        seen["calls"].append(("真跑", cmd[0]))
        return FakeProc()

    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        scripts = root / "product" / "e2e" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "atlas-prepare.mjs").write_text("// prep\n", encoding="utf-8")
        ledger = cons.Ledger(root, "tester")
        runner = cons.Runner(root, ledger, timeout=60, head=True, keep_open=False)

        seen["calls"] = []
        seen["explode"], seen["rc"] = False, 0
        orig_run, orig_popen = cons.subprocess.run, cons.subprocess.Popen
        cons.subprocess.run, cons.subprocess.Popen = fake_run, fake_popen
        try:
            runner._run({"id": "E2E-PREP-001"}, "p.spec.ts:1", 500, "app",
                        "http://127.0.0.1:8000", Path("/pw"), Path("/nm"))
            # ① 钩子在真跑之前；参数形态钉死（node / cwd=项目根 / 180s / 用例 ID 经 env 传入 / NODE_PATH 注入）
            assert seen["calls"] == [
                ("prepare", "node", str(root), 180, "E2E-PREP-001", str(Path("/nm"))),
                ("真跑", str(Path("/pw"))),
            ], seen["calls"]
            assert runner.done["ok"] is True, runner.done
            assert "prep_failed" not in runner.done, runner.done

            # ② prepare 非零 ⇒ 拒绝执行：真跑不被起，done 完整形状 + prep_failed
            seen["calls"], seen["rc"] = [], 3
            runner._run({"id": "E2E-PREP-002"}, "p.spec.ts:1", 500, "app",
                        "http://127.0.0.1:8000", Path("/pw"), Path("/nm"))
            assert [c for c in seen["calls"] if c[0] == "prepare"] == [
                ("prepare", "node", str(root), 180, "E2E-PREP-002", str(Path("/nm")))]
            assert not any(c[0] == "真跑" for c in seen["calls"]), seen["calls"]
            ev = runner.done
            assert ev["ok"] is False and ev["exit"] == 3 and ev["prep_failed"] is True, ev
            assert ev["timeout"] is False and ev["held"] is False, ev
            assert ev["case"] == "E2E-PREP-002" and ev["source"] == "app", ev
            assert "atlas-prepare 失败" in ev["tail"], ev["tail"]

            # ③ 起不动（node 缺失 / 超时抛出）⇒ 同样拒绝，exit 如实（−2）
            seen["calls"], seen["explode"] = [], True
            runner._run({"id": "E2E-PREP-003"}, "p.spec.ts:1", 500, "app",
                        "http://127.0.0.1:8000", Path("/pw"), Path("/nm"))
            assert runner.done["ok"] is False and runner.done["exit"] == -2, runner.done
            assert runner.done["prep_failed"] is True, runner.done
            assert not any(c[0] == "真跑" for c in seen["calls"]), seen["calls"]
        finally:
            cons.subprocess.run, cons.subprocess.Popen = orig_run, orig_popen


def test_resolve_pw_global_playwright(monkeypatch) -> None:
    """F19: 支持全局 Playwright（npm i -g @playwright/test）执行与 PATH 探测。

    当 stack-profile 未声明 node_modules 时，通过 shutil.which("playwright") 探测系统全局命令，
    并经 NODE_PATH 解析全局路径赋值给 NODE_PATH。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product").mkdir(parents=True)
        # 纯 Python 或存量项目：未声明 e2e.node_modules
        (root / "product" / "stack-profile.yaml").write_text(
            "product: legacy-python\napps: []\ne2e:\n  runner: node-playwright\n", encoding="utf-8"
        )
        fake_pw = root / "fake-global-bin" / "playwright"
        fake_pw.parent.mkdir(parents=True)
        fake_pw.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_pw.chmod(0o755)

        fake_global_nm = root / "fake-global-node-modules"
        fake_global_nm.mkdir(parents=True)
        (fake_global_nm / "@playwright" / "test").mkdir(parents=True)

        monkeypatch.setattr(cons.shutil, "which", lambda cmd: str(fake_pw) if cmd == "playwright" else None)
        monkeypatch.setenv("NODE_PATH", str(fake_global_nm))

        pw, nm, why, _note = cons.resolve_pw(root)
        assert why == "", why
        assert pw == fake_pw, pw
        assert nm == fake_global_nm, nm
        assert _note == "", _note


def test_resolve_pw_ignores_python_playwright_without_node_module(monkeypatch) -> None:
    """F19 加固：当系统命中 Python Playwright CLI 时，若无 Node 全局模块，不得采信该 global_pw。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: legacy-python\napps: []\ne2e:\n  runner: node-playwright\n", encoding="utf-8"
        )
        fake_py_pw = root / "fake-python-bin" / "playwright"
        fake_py_pw.parent.mkdir(parents=True)
        fake_py_pw.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_py_pw.chmod(0o755)

        monkeypatch.setattr(cons.shutil, "which", lambda cmd: str(fake_py_pw) if cmd == "playwright" else None)
        monkeypatch.delenv("NODE_PATH", raising=False)
        monkeypatch.setattr(cons.subprocess, "run", lambda *args, **kwargs: type("Proc", (), {"returncode": 1, "stdout": "", "stderr": ""})())

        pw, nm, why, _note = cons.resolve_pw(root)
        assert pw is None, f"不应采信 Python Playwright: {pw}"
        assert "stack-profile 未声明 e2e.node_modules" in why, why



def _mk_resolvable_pw_module(nm: Path, version: str = "9.9.9") -> Path:
    """在 `nm` 下造一个**真能被 Node 解析**的 `@playwright/test`（issue #24 夹具）。

    判据本体 = 「从 scripts 出发 `@playwright/test` 可解析」⇒ 空目录糊弄不过去。
    """
    pkg = nm / "@playwright" / "test"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "package.json").write_text(
        json.dumps({"name": "@playwright/test", "version": version,
                    "main": "index.js", "exports": "./index.js"}),
        encoding="utf-8")
    (pkg / "index.js").write_text("module.exports = {};\n", encoding="utf-8")
    return pkg


def _global_pw_fixture(root: Path, cons, monkeypatch):
    """全局兜底夹具：伪全局 bin + **真包**的全局 `@playwright/test`。

    `shutil.which` 只接管 `playwright`（其余透传原实现）——探针自己要找 `node`，
    整包置 None 会把「模块不可解析」换成「探针跑不起来」（两种红不同因）。
    """
    fake_pw = root / "fake-global-bin" / "playwright"
    fake_pw.parent.mkdir(parents=True, exist_ok=True)
    fake_pw.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_pw.chmod(0o755)
    g_nm = root / "fake-global-node-modules"
    pkg = _mk_resolvable_pw_module(g_nm)
    real_which = shutil.which
    monkeypatch.setattr(cons.shutil, "which",
                        lambda cmd: str(fake_pw) if cmd == "playwright" else real_which(cmd))
    monkeypatch.setenv("NODE_PATH", str(g_nm))
    return fake_pw, g_nm, pkg


def test_resolve_pw_repairs_unresolvable_module_from_global(monkeypatch) -> None:
    """issue #24（**执行器侧**）：判据本体 = 「生成物能不能 import 到 `@playwright/test`」。

    现场（百炼/v2前端，`package.json` 有 `"type": "module"`）：全局兜底（F19）找得到 binary，
    但 Node 的 ESM 解析器**不读 `NODE_PATH`** ⇒ 模块解析不到，错误落到运行期。本钉子锁三件：
    ① `repair=False`（纯解析口径）不写盘、不给 note；
    ② `repair=True` 在 **Node 的搜索路径**上补软链 + 复检通过 ⇒ note 点名全局与补链位置；
    ③ 第二次调用幂等（同物不动且 note 不变）。

    变异证明：摘掉 `_support/pw_runner.py` 的软链步 ⇒ ② 红（仍报不可解析，且 note 为空）。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n  runner: node-playwright\n", encoding="utf-8")
        (root / "product" / "e2e" / "scripts").mkdir(parents=True)
        fake_pw, _g_nm, pkg = _global_pw_fixture(root, cons, monkeypatch)
        if not shutil.which("node"):
            # 无 node ⇒ 探针无法运行：此时必须走「如实拒绝」，不得当成修好了
            _p, _n, why, _note = cons.resolve_pw(root, repair=True)
            assert _p is None and "node" in why, why
            return

        # ① 纯解析：不写盘、无 note
        pw, _nm, why, note = cons.resolve_pw(root)
        assert pw == fake_pw and why == "" and note == "", (pw, why, note)
        assert not (root / "node_modules").exists(), "纯解析不得写盘"

        # ② 修复 + 复检
        pw, _nm, why, note = cons.resolve_pw(root, repair=True)
        assert pw == fake_pw and why == "", (pw, why)
        assert "@playwright/test" in note and "软链" in note, note
        link = root / "node_modules" / "@playwright" / "test"
        assert link.is_symlink(), f"应在解析搜索路径上补软链：{link}"
        assert os.path.realpath(link) == os.path.realpath(pkg)

        # ③ 幂等：第二次不再动手（同物不动），而「用了机器全局状态」这个**前提事实**照样读得回
        before = os.path.realpath(link)
        pw2, _nm2, _why2, note2 = cons.resolve_pw(root, repair=True)
        assert pw2 == fake_pw, pw2
        assert os.path.realpath(link) == before, "幂等：软链不得被重建/改动"
        assert "@playwright/test" in note2 and "全局" in note2, (
            f"第二次调用必须仍能读回「用了机器全局状态」这一前提事实（实际 note={note2!r}）")


def test_resolve_pw_refuses_when_module_unresolvable_without_global(monkeypatch) -> None:
    """issue #24：本地 binary 在、模块不在，且无全局兜底 ⇒ **不得**默默开跑（旧行为 = 放行）。

    这是把「运行期跑失败 / 无结果」提前成「起跑前如实拒绝」的那一半。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product" / "e2e" / "scripts").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n  runner: node-playwright\n"
            "  node_modules: node_modules\n", encoding="utf-8")
        pw = root / "node_modules" / ".bin" / "playwright"
        pw.parent.mkdir(parents=True)
        pw.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        pw.chmod(0o755)
        real_which = shutil.which
        monkeypatch.setattr(cons.shutil, "which",
                            lambda cmd: None if cmd == "playwright" else real_which(cmd))
        monkeypatch.delenv("NODE_PATH", raising=False)
        monkeypatch.setattr(cons.subprocess, "run",
                            lambda *a, **k: type("Proc", (), {"returncode": 1, "stdout": "", "stderr": ""})())
        p, _nm, why, note = cons.resolve_pw(root, repair=True)
        assert p is None, (p, why)
        assert "不可解析" in why or "node" in why, why
        assert note == "", note


def test_resolve_pw_refuses_to_clobber_foreign_path(monkeypatch) -> None:
    """坏输入：解析路径上已有**非本工具所建**的 `@playwright/test` ⇒ 拒绝，不覆盖。

    （修复手段是软链；链接位被人占着时静默覆盖 = 替人删文件。）
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product" / "e2e" / "scripts").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n  runner: node-playwright\n", encoding="utf-8")
        foreign = root / "node_modules" / "@playwright" / "test"
        foreign.parent.mkdir(parents=True)
        foreign.symlink_to(root / "nowhere-else")   # 悬空符号链接：探针不过、修复也不得覆盖
        _fake_pw, _g_nm, _pkg = _global_pw_fixture(root, cons, monkeypatch)
        if not shutil.which("node"):
            return
        p, _nm, why, note = cons.resolve_pw(root, repair=True)
        assert p is None, (p, why)
        assert "占用" in why, why
        assert note == "", note
        assert os.path.realpath(str(foreign)) == os.path.realpath(str(root / "nowhere-else"))


# ── 2026-10-20 issue #38（D124）：浏览器就绪判据（真跑依赖的第二件事）───────────────────
def test_probe_browser_three_states(monkeypatch) -> None:
    """`_support/pw_runner.py::probe_browser` 三态 + 旁路不 spawn：

    （变异钉 **M12a/M12b**——门册 E2E 真跑行「M12a/M12b 探针两态」的实现证据，
    本测覆盖各态的判定面。）

    ① playwright 自算路径**存在** ⇒ ok；② 给出不存在的路径 ⇒ 不成立且出路文案点名
    `npx playwright install chromium`；③ 探针自身报错（如模块未导出 chromium）⇒ 如实给尾行原因；
    ④ `ATLAS_PLAYWRIGHT_CHANNEL` 已设 ⇒ 旁路（launch 走系统通道浏览器，缓存判据不适用）——
    **不得起探针子进程**。路径由 playwright 自算（吃 `PLAYWRIGHT_BROWSERS_PATH`），Python 只判存在。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    kr = cons.pw_runner
    # 密闭化（2026-11-14 发版门实证）：①②③ 钉的是「缓存判据」分支，前提 = 通道环境**缺席**；
    # 环境里已设 `ATLAS_PLAYWRIGHT_CHANNEL`（如发版跑给真跑回归配的系统通道）会让 ② 的
    # 「路径不存在 ⇒ 拒」被 ④ 的旁路分支提前吃掉 ⇒ 钉子随机器环境变色。delenv 固定缺席态
    # （monkeypatch 自动还原，④ 的 setenv 不受影响）。
    monkeypatch.delenv(kr.CHANNEL_ENV, raising=False)
    with tempfile.TemporaryDirectory() as td:
        scripts = Path(td)
        marker = scripts / "chromium-marker"
        marker.write_text("x", encoding="utf-8")

        # ① 路径存在 ⇒ ok
        monkeypatch.setattr(kr.subprocess, "run",
                            lambda *a, **k: type("Proc", (), {
                                "returncode": 0, "stdout": f"{marker}\n", "stderr": ""})())
        ok, detail = kr.probe_browser(scripts, node="/fake/node")
        assert ok is True and detail == "", (ok, detail)

        # ② 路径不存在 ⇒ 拒 + 指名安装命令
        monkeypatch.setattr(kr.subprocess, "run",
                            lambda *a, **k: type("Proc", (), {
                                "returncode": 0, "stdout": "/no/such/Chrome for Testing\n", "stderr": ""})())
        ok, detail = kr.probe_browser(scripts, node="/fake/node")
        assert ok is False, (ok, detail)
        assert "install chromium" in detail and "/no/such/Chrome for Testing" in detail, detail

        # ③ 探针自身报错 ⇒ 尾行原因（不把「判据不成立」变成「工具坏了」）
        monkeypatch.setattr(kr.subprocess, "run",
                            lambda *a, **k: type("Proc", (), {
                                "returncode": 1, "stdout": "", "stderr": "ERR no chromium export\n"})())
        ok, detail = kr.probe_browser(scripts, node="/fake/node")
        assert ok is False and "no chromium export" in detail, (ok, detail)

        # ④ channel 旁路：不起子进程
        monkeypatch.setenv(kr.CHANNEL_ENV, "chrome")

        def _no_spawn(*a, **k):
            raise AssertionError("channel 已设 ⇒ 缓存判据旁路，不得起探针子进程")
        monkeypatch.setattr(kr.subprocess, "run", _no_spawn)
        ok, detail = kr.probe_browser(scripts, node="/fake/node")
        assert ok is True and detail == "", (ok, detail)


def test_start_refuses_when_browser_missing(monkeypatch) -> None:
    """issue #38（D124）：模块可解析但浏览器未装 ⇒ `Runner.start` 起跑前诚实拒绝，真跑线程
    不被起；拒绝文案点名安装出路。变异 **M125**：摘 start 的浏览器判据段 ⇒ 本钉红（照常起跑）。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        ledger = cons.Ledger(root, "tester")
        runner = cons.Runner(root, ledger, timeout=60, head=True, keep_open=False)
        monkeypatch.setattr(cons, "resolve_pw",
                            lambda r, repair=False: (Path("/pw"), Path("/nm"), "", ""))
        monkeypatch.setattr(cons.pw_runner, "probe_browser",
                            lambda *a, **k: (False, "chromium 浏览器未安装：/no/such"
                                                   "（npx playwright install chromium）"))
        ok, msg = runner.start({"id": "E2E-BR-001"}, "p.spec.ts:1", 0, "app",
                               "http://127.0.0.1:8000")
        assert ok is False, (ok, msg)
        assert "浏览器未就绪" in msg and "install chromium" in msg, msg


def test_manual_block_steps_parsed_and_legacy_compatible() -> None:
    """D143：`## ID 标题` + `atlas-manual` 块（扁平行式）与旧单行格式共存；
    id/title 只从标题行取，块内重复声明 ⇒ 响亮失败。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    text = """- MANUAL-OLD-001 | home | 旧项 | 自己点一遍

## MANUAL-NEW-001 结构化项

```atlas-manual
page: home
precondition:
  - 已登录
step:
  - 打开页面 | 页面出现 |
  - 保存 | payload 不含字段 | const p = 1
evidence:
  - 截图
```
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product" / "e2e").mkdir(parents=True)
        (root / "product" / "e2e" / "manual.md").write_text(text, encoding="utf-8")
        items = cons.read_manual(root)
    assert items[0] == {"id": "MANUAL-OLD-001", "page": "home", "title": "旧项",
                        "note": "自己点一遍"}, items[0]
    assert items[1]["id"] == "MANUAL-NEW-001", items[1]
    assert items[1]["title"] == "结构化项", items[1]
    assert items[1]["page"] == "home" and items[1]["precondition"] == ["已登录"], items[1]
    assert items[1]["steps"] == [
        {"action": "打开页面", "expect": "页面出现", "command": ""},
        {"action": "保存", "expect": "payload 不含字段", "command": "const p = 1"},
    ], items[1]
    assert items[1]["evidence"] == ["截图"], items[1]

    # 块内再写 id/title ⇒ 解析错误（两处真相）
    bad = text.replace("page: home\n", "id: MANUAL-NEW-001\npage: home\n")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product" / "e2e").mkdir(parents=True)
        (root / "product" / "e2e" / "manual.md").write_text(bad, encoding="utf-8")
        try:
            cons.read_manual(root)
        except ValueError as exc:
            assert "id/title" in str(exc), exc
        else:
            raise AssertionError("块内重复 id/title 未被拒绝")


def test_manual_open_url_keeps_base_query_and_path_prefix() -> None:
    """issue #27 / D104（评审 SHOULD：**第五消费者**）：控制台手工项「打开」的地址构造。

    旧实现 `base.rstrip("/") + route` 在 base 带 query 时必产畸形 URL
    （`…?switchAgent=7202/console/#/…`）；路径形态路由（`/console/#/…`）也会被拼成双前缀。
    本钉两侧：① base 带 query ⇒ origin + 合并后的路径（query 在 path 与 hash 之间）；
    ② base 不带 query ⇒ 行为与旧实现等价（`origin + route`）。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n  runner: node-playwright\n"
            "  app_base_url: http://localhost:2000/console/?switchAgent=7202\n", encoding="utf-8")
        url = cons.manual_open_url(root, "/console/#/app/agent/detail")
        assert url == "http://localhost:2000/console/?switchAgent=7202#/app/agent/detail", url

        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n  runner: node-playwright\n"
            "  app_base_url: http://localhost:2000/console/\n", encoding="utf-8")
        url2 = cons.manual_open_url(root, "/console/#/app/agent/detail")
        assert url2 == "http://localhost:2000/console/#/app/agent/detail", url2


def test_node_ids_maps_multi_segment_case_id() -> None:
    """契约 §5.3：`PAGE` 段 = 页面 slug 的大写原文（多段 slug 连字符原样保留）。

    ⇒ `node_ids()` 必须能把多段 ID 的生成行映射回用例 ID —— 否则控制台取不到 node id，
    该用例在控制台上不可单条执行（`file:line` 是 Playwright 的原生过滤形态）。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        scripts = Path(td)
        (scripts / "app-agent-detail.spec.ts").write_text(
            "import { test } from './atlas-hold';\n"
            "test('E2E-APP-AGENT-DETAIL-001 多段 slug 页用例', async ({ page }) => {\n"
            "  await page.goto('/');\n"
            "});\n",
            encoding="utf-8"
        )
        mapping = cons.node_ids(scripts)
    assert mapping == {"E2E-APP-AGENT-DETAIL-001": "app-agent-detail.spec.ts:2"}, mapping


def test_snapshot_missing_index_fails_loud_not_empty_list() -> None:
    """契约 §10：索引不存在时大声报错 SnapshotError，不得静默穿透为裸 FileNotFoundError。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = build_project(Path(td))
        index = root / "product" / "e2e" / "e2e-index.md"
        if index.exists():
            index.unlink()
        try:
            cons.snapshot(root)
            raise AssertionError("应抛 SnapshotError")
        except cons.SnapshotError as err:
            assert "索引文件缺失" in str(err), str(err)


def test_console_app_js_handles_prep_failed_distinctly() -> None:
    """前端 UI（D125）：`prep_failed` 显式分流，badge 为「前置失败」（warn 级），
    通告指明「与用例脚本本身无关」，消除「改用例」误导。
    """
    app_js = (Path(__file__).parent.parent / "templates" / "e2e" / "console" / "app.js").read_text(encoding="utf-8")
    assert "prep_failed ? '<span class=\"pill warn\">前置失败</span>'" in app_js
    assert "与用例脚本本身无关" in app_js
    assert "prep_failed: Boolean(d.prep_failed)" in app_js



def test_committed_snapshot_merges_partial_submits() -> None:
    """D127：单次提交只携带页面草稿（部分用例），「已提交」必须按事件流累积合并；
    否则后一次部分提交会把之前提交过的用例从 committed 视图抹掉，控制台表现为
    已执行/已评审的用例变回「未跑」。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        ledger = cons.Ledger(root, "tester")
        ledger.append({"kind": "submit", "source": "app",
                       "cases": {"A": {"ok": True, "reviewed": {"pass": True}}}})
        ledger.append({"kind": "submit", "source": "app",
                       "cases": {"B": {"ok": True, "reviewed": {"pass": False}}}})
        snap = ledger.committed_snapshot("app")
        assert set(snap["cases"]) == {"A", "B"}, snap
        assert snap["cases"]["A"]["reviewed"]["pass"] is True, snap

        # 后提交覆盖同名用例，其余用例保留
        ledger.append({"kind": "submit", "source": "app", "cases": {"A": {"ok": False}}})
        snap = ledger.committed_snapshot("app")
        assert set(snap["cases"]) == {"A", "B"}, snap
        assert snap["cases"]["A"]["ok"] is False, snap

        # 其他 source 不混入；legacy list 形态不污染累积视图
        ledger.append({"kind": "submit", "source": "prototype", "cases": {"C": {"ok": True}}})
        ledger.append({"kind": "submit", "source": "app", "cases": [{"id": "legacy"}]})
        app_snap = ledger.committed_snapshot("app")
        assert set(app_snap["cases"]) == {"A", "B"}, app_snap
        assert set(ledger.committed_snapshot("prototype")["cases"]) == {"C"}


def test_event_source_missing_key_uses_e1_cutoff() -> None:
    """F8：缺 `source` 不等于 prototype —— 只有早于 E1（2026-09-27）的旧账才归退役来源。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    src = cons.Ledger.event_source
    assert src({"source": "app"}) == "app"
    assert src({"ts": "2026-09-01T10:00:00+08:00"}) == "prototype"
    assert src({"ts": "2026-09-27T10:00:00+08:00"}) == "unknown"
    assert src({"ts": "2026-11-17T10:00:00+08:00"}) == "unknown"
    # 无 ts ⇒ 无法证明是旧账，不得倒向退役来源
    assert src({}) == "unknown"


def test_ledger_read_side_keeps_legacy_prototype_and_isolates_new_missing_source() -> None:
    """读侧三处（last_submit / committed_snapshot / 汇总）共用同一归因，旧账可读、新漏写不冒充。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        ledger = cons.Ledger(Path(td), "tester")
        ledger.append({"kind": "submit", "ts": "2026-09-01T10:00:00+08:00",
                       "cases": {"OLD": {"ok": True}}})
        ledger.append({"kind": "submit", "ts": "2026-11-17T10:00:00+08:00",
                       "cases": {"NEW": {"ok": True}}})
        ledger.append({"kind": "submit", "source": "app", "cases": {"APP": {"ok": True}}})

        assert set(ledger.committed_snapshot("prototype")["cases"]) == {"OLD"}
        assert set(ledger.committed_snapshot("app")["cases"]) == {"APP"}
        assert set(ledger.committed_snapshot("unknown")["cases"]) == {"NEW"}
        assert set(ledger.last_submit("prototype")["cases"]) == {"OLD"}
        assert set(ledger.last_submit("unknown")["cases"]) == {"NEW"}
        assert set(ledger.last_submit("app")["cases"]) == {"APP"}


# ── 2026-10-21 D128：评审绑定提交指纹与陈旧度（stale）判定 ────────────────────────
def test_scripts_hash_excludes_runtime_artifacts_and_whitelists_scripts() -> None:
    """D128：scripts_hash 必须对源码脚本敏感、对运行期产物免疫（变异 M175）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        s_dir = root / "product" / "e2e" / "scripts"
        s_dir.mkdir(parents=True)
        # 空目录 => None
        assert cons.scripts_hash(root) is None

        # 写入源码脚本 => 产生 hash
        spec = s_dir / "demo.spec.ts"
        spec.write_text("test('a', async () => {});\n", encoding="utf-8")
        h1 = cons.scripts_hash(root)
        assert h1 is not None and len(h1) == 16, h1

        # 写入运行期产物（trace、png、test-results）=> hash 严格不变
        results = s_dir / "test-results" / "run-1"
        results.mkdir(parents=True)
        (results / "trace.zip").write_bytes(b"trace-bytes")
        (s_dir / "failure.png").write_bytes(b"png-bytes")
        (s_dir / ".last-run.json").write_text("{}", encoding="utf-8")
        # #31：真实运行目录 `.atlas-run/` 整体是运行产物（results.json / .last-run.json / trace）
        run_dir = s_dir / ".atlas-run"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "results.json").write_text('{"cases": []}\n', encoding="utf-8")
        (run_dir / "nested").mkdir()
        (run_dir / "nested" / "case.last-run.json").write_text("{}", encoding="utf-8")
        (run_dir / "trace.zip").write_bytes(b"run-trace")
        h2 = cons.scripts_hash(root)
        assert h2 == h1, (h1, h2)

        # 逐文件清单与哈希同源：`.atlas-run/` 不得进入 script_file_map
        files = cons.script_file_map(root)
        assert "scripts/demo.spec.ts" in files, files
        assert not any(".atlas-run" in k for k in files), files
        inv = cons._script_inventory(root)
        assert set(files) == {k for k, _ in inv}, (files, inv)

        # 运行产物内容变化 => hash 仍不变（不是「只在首次创建时免疫」）
        (run_dir / "results.json").write_text('{"cases": [{"id": "x"}]}\n', encoding="utf-8")
        assert cons.scripts_hash(root) == h1

        # 修改源码脚本 => hash 变化
        spec.write_text("test('a-modified', async () => {});\n", encoding="utf-8")
        h3 = cons.scripts_hash(root)
        assert h3 != h1, (h1, h3)

        # 增加 atlas-prepare.mjs 钩子 => hash 包含钩子
        (root / "atlas-prepare.mjs").write_text("// prep\n", encoding="utf-8")
        h4 = cons.scripts_hash(root)
        assert h4 != h3, (h3, h4)


def test_script_inventory_prepare_key_forms() -> None:
    """⑥ 单源化（`49689f3`）的 key 归一：`atlas-prepare.mjs` 按位置落 key（`REVIEW-20261104-02` C4）。

    `product/e2e/scripts/` 内 ⇒ `scripts/atlas-prepare.mjs`（重构前为裸 `atlas-prepare.mjs`，
    该位置上的 `scripts_hash` 值因此一次性变化）；项目根 ⇒ `atlas-prepare.mjs`。两处并存时 scripts/ 优先。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        s_dir = root / "product" / "e2e" / "scripts"
        s_dir.mkdir(parents=True)

        # scripts/ 内 => 带 scripts/ 前缀的 key
        (s_dir / "atlas-prepare.mjs").write_text("// prep\n", encoding="utf-8")
        files = cons.script_file_map(root)
        assert set(files) == {"scripts/atlas-prepare.mjs"}, files
        h_in_scripts = cons.scripts_hash(root)

        # 项目根 => 裸 key（同一内容也因 key 不同而得到不同哈希）
        (s_dir / "atlas-prepare.mjs").unlink()
        (root / "atlas-prepare.mjs").write_text("// prep\n", encoding="utf-8")
        files = cons.script_file_map(root)
        assert set(files) == {"atlas-prepare.mjs"}, files
        h_at_root = cons.scripts_hash(root)
        assert h_at_root != h_in_scripts, (h_in_scripts, h_at_root)

        # 两处并存 => scripts/ 优先，不重复计入
        (s_dir / "atlas-prepare.mjs").write_text("// prep\n", encoding="utf-8")
        inv = cons._script_inventory(root)
        keys = [k for k, _ in inv]
        assert keys == ["scripts/atlas-prepare.mjs"], keys
        assert cons.scripts_hash(root) == h_in_scripts


def test_case_review_state_lifecycle() -> None:
    """D128 + D174：四态闭集不变；新指纹按**内容**复算，逐条作废而不是整目录。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    snap = {"ok": True, "reviewed": {"pass": True}}
    fp = {"script": "scripts/demo.spec.ts", "block": "b1", "rest": "r1", "shared": "s1", "app": "a1"}
    prov = {"head_sha": "abc1234567890", "scripts_hash": "hash1234", "git_dirty": False,
            "actor_type": "human", "fp": fp}
    cur_case = {"script": "scripts/demo.spec.ts", "block": "b1", "rest": "r1"}

    def current(case=None, shared="s1", app="a1", head="def9999999999", scripts="hash9999"):
        return {"head_sha": head, "scripts_hash": scripts,
                "cases": {"E2E-DEMO-001": case if case is not None else dict(cur_case)},
                "shared_hash": shared, "app_hash": app}

    # ① 未评审
    st1 = cons.case_review_state("E2E-DEMO-001", {"ok": True, "reviewed": {"pass": False}}, None)
    assert st1["state"] == "unreviewed", st1

    # ② 历史账本无指纹 => legacy
    st2 = cons.case_review_state("E2E-DEMO-001", snap, {"head_sha": "abc", "scripts_hash": "123"})
    assert st2["state"] == "legacy", st2

    # ③ 内容一致 => fresh——HEAD/全局脚本散列变了也不影响（D174 的核心）
    st3 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov), current())
    assert st3["state"] == "fresh", st3
    assert "warning" not in st3, st3

    # ④ 提交时工作区 dirty => fresh 但带警告
    st4 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=dict(prov, git_dirty=True)), current())
    assert st4["state"] == "fresh" and "dirty" in st4.get("warning", ""), st4

    # ⑤ 只改这一条的 test 块 => 只有它 stale
    st5 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov),
                                 current(case=dict(cur_case, block="b2")))
    assert st5["state"] == "stale" and "用例脚本变动" in st5["reason"], st5

    # ⑥ 同文件块外代码变动 => stale
    st6 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov),
                                 current(case=dict(cur_case, rest="r2")))
    assert st6["state"] == "stale" and "同文件共享代码变动" in st6["reason"], st6

    # ⑦ D198：共享脚本 / 应用代码变动不再作废（用例内容未变；重放与生成器升级属此类）
    assert cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov),
                                  current(shared="s2"))["state"] == "fresh"
    assert cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov),
                                  current(app="a2"))["state"] == "fresh"

    # ⑧ 用例换脚本 / 脚本里找不到 => stale
    st8 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov),
                                 current(case=dict(cur_case, script="scripts/other.spec.ts")))
    assert st8["state"] == "stale" and "脚本位置变动" in st8["reason"], st8
    st9 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=prov),
                                 {"cases": {}, "shared_hash": "s1", "app_hash": "a1"})
    assert st9["state"] == "stale" and "找不到" in st9["reason"], st9

    # ⑨ 旧条目（无 fp）沿用 D128 口径：HEAD/脚本变了 => stale
    legacy_prov = {k: v for k, v in prov.items() if k != "fp"}
    st10 = cons.case_review_state("E2E-DEMO-001", dict(snap, prov=legacy_prov), current())
    assert st10["state"] == "stale" and "HEAD变动" in st10["reason"], st10


def test_case_fingerprints_slice_per_case_and_share_rest() -> None:
    """D174：逐用例块哈希——改一条 test 只动该条；改块外 helper 动整文件的 rest。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        s_dir = root / "product" / "e2e" / "scripts"
        s_dir.mkdir(parents=True)
        spec = s_dir / "demo.spec.ts"
        spec.write_text(
            "import { test } from './atlas-hold';\n"
            "const helper = 1;\n"
            "test(\"E2E-DEMO-001 a\", async ({ page }) => {\n"
            "  console.log(helper);\n"
            "});\n"
            "test(\"E2E-DEMO-002 b\", async ({ page }) => {\n"
            "  console.log(helper);\n"
            "});\n",
            encoding="utf-8",
        )
        fp1 = cons.case_fingerprints(s_dir)
        assert fp1["E2E-DEMO-001"]["script"] == "scripts/demo.spec.ts"
        assert fp1["E2E-DEMO-001"]["rest"] == fp1["E2E-DEMO-002"]["rest"]

        # 只改 001 的块：001.block 变，002.block 与 rest 不变
        spec.write_text(spec.read_text(encoding="utf-8").replace("console.log(helper);\n});\ntest(\"E2E-DEMO-002",
                                                                  "console.log(helper + 1);\n});\ntest(\"E2E-DEMO-002"),
                        encoding="utf-8")
        fp2 = cons.case_fingerprints(s_dir)
        assert fp2["E2E-DEMO-001"]["block"] != fp1["E2E-DEMO-001"]["block"]
        assert fp2["E2E-DEMO-002"]["block"] == fp1["E2E-DEMO-002"]["block"]
        assert fp2["E2E-DEMO-002"]["rest"] == fp1["E2E-DEMO-002"]["rest"]

        # 改块外 helper：两条的 rest 一起变
        spec.write_text(spec.read_text(encoding="utf-8").replace("const helper = 1;", "const helper = 2;"),
                        encoding="utf-8")
        fp3 = cons.case_fingerprints(s_dir)
        assert fp3["E2E-DEMO-001"]["rest"] != fp2["E2E-DEMO-001"]["rest"]
        assert fp3["E2E-DEMO-001"]["rest"] == fp3["E2E-DEMO-002"]["rest"]


def test_shared_scripts_import_closure_ignores_unreferenced_probes() -> None:
    """D174：共享面 = spec/config/setup/prepare 的静态 import 闭包；一次性探针不参与。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        s_dir = root / "product" / "e2e" / "scripts"
        s_dir.mkdir(parents=True)
        (s_dir / "atlas-hold.ts").write_text("export const test = 1;\n", encoding="utf-8")
        (s_dir / "demo.spec.ts").write_text(
            "import { test } from './atlas-hold';\n"
            "test(\"E2E-DEMO-001 a\", async () => {});\n", encoding="utf-8")
        (s_dir / "playwright.config.ts").write_text("export default {};\n", encoding="utf-8")
        (s_dir / "probe.mjs").write_text("console.log('probe');\n", encoding="utf-8")

        shared, agg, fallback = cons.shared_script_hashes(root)
        assert fallback is False, (shared, fallback)
        assert "scripts/atlas-hold.ts" in shared, shared
        assert "scripts/playwright.config.ts" in shared, shared
        assert "scripts/probe.mjs" not in shared, shared

        # 改未被引用的探针 => 共享聚合不变
        (s_dir / "probe.mjs").write_text("console.log('probe2');\n", encoding="utf-8")
        assert cons.shared_script_hashes(root)[1] == agg

        # 改被 spec 引用的 helper => 共享聚合变化
        (s_dir / "atlas-hold.ts").write_text("export const test = 2;\n", encoding="utf-8")
        assert cons.shared_script_hashes(root)[1] != agg

        # 相对 import 解析不出 => 保守回退（所有非 spec 都算共享）
        (s_dir / "demo.spec.ts").write_text(
            "import { test } from './missing';\n"
            "test(\"E2E-DEMO-001 a\", async () => {});\n", encoding="utf-8")
        shared2, _agg2, fallback2 = cons.shared_script_hashes(root)
        assert fallback2 is True and "scripts/probe.mjs" in shared2, (shared2, fallback2)


def test_app_fingerprint_content_not_commits(tmp_path: Path) -> None:
    """D174：应用指纹绑内容，不绑提交——commit 本身不失效，src 内容变才失效。"""
    if not shutil.which("git"):
        import pytest
        pytest.skip("无 git")
    cons = load("e2e_console", "scripts/e2e_console.py")
    root = tmp_path
    s_dir = root / "product" / "e2e" / "scripts"
    s_dir.mkdir(parents=True)
    (root / "src").mkdir()
    (root / "src" / "app.ts").write_text("v1\n", encoding="utf-8")
    (root / "README.md").write_text("doc\n", encoding="utf-8")
    (s_dir / "demo.spec.ts").write_text("test(\"E2E-DEMO-001 a\", async () => {});\n", encoding="utf-8")

    def git(*args):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    git("init", "-q")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    h1 = cons.app_fingerprint(root)
    assert h1, "git 仓库内必须产出应用指纹"

    # 文档 / E2E 脚本 / 提交指针变化都不影响
    (root / "README.md").write_text("doc2\n", encoding="utf-8")
    (s_dir / "demo.spec.ts").write_text("test(\"E2E-DEMO-001 b\", async () => {});\n", encoding="utf-8")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "docs+spec")
    assert cons.app_fingerprint(root) == h1

    # 应用源码内容变化（未提交）=> 变；提交后内容没变 => 值不变
    (root / "src" / "app.ts").write_text("v2\n", encoding="utf-8")
    h2 = cons.app_fingerprint(root)
    assert h2 != h1
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "src")
    assert cons.app_fingerprint(root) == h2


def test_submit_attaches_provenance_and_committed_computes_stale() -> None:
    """D128 + D174：_compact 落逐用例 fp；committed_snapshot 按内容复算新鲜度。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    prov_v1 = {"head_sha": "11111112222222", "scripts_hash": "aaaa1111", "git_dirty": False,
               "actor_type": "human", "app_hash": "app111", "shared_hash": "sh111",
               "cases": {"E2E-001": {"script": "scripts/demo.spec.ts", "block": "b1", "rest": "r1"}}}
    compacted = cons._compact({"ok": True, "prov": prov_v1,
                               "reviewed": {"pass": True, "checked_at": "12:00"}},
                              prov={"app_hash": "app222", "shared_hash": "sh222", "cases": {}},
                              cid="E2E-001")
    assert compacted["prov"]["head_sha"] == "11111112222222"
    assert compacted["prov"]["fp"]["block"] == "b1"
    # RFC-20261108-02：fp.app 来自运行期 prov，不是提交时当前值。
    assert compacted["prov"]["fp"]["app"] == "app111"
    assert compacted["reviewed"]["pass"] is True

    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        ledger = cons.Ledger(root, "tester")
        ledger.append({
            "kind": "submit",
            "source": "app",
            "prov": {k: v for k, v in prov_v1.items() if k not in ("cases", "shared_hash", "app_hash")},
            "reviewed_scope": ["E2E-001"],
            "cases": {"E2E-001": compacted},
        })
        # 内容一致 => fresh
        snap_fresh = ledger.committed_snapshot("app", current=prov_v1)
        assert snap_fresh["cases"]["E2E-001"]["review_state"]["state"] == "fresh"

        # 只改这条用例的块 => stale；同文件另一条不受影响（此处只验这一条）
        cur = dict(prov_v1, cases={"E2E-001": {"script": "scripts/demo.spec.ts", "block": "b2", "rest": "r1"}})
        snap_stale = ledger.committed_snapshot("app", current=cur)
        assert snap_stale["cases"]["E2E-001"]["review_state"]["state"] == "stale"
        assert "用例脚本变动" in snap_stale["cases"]["E2E-001"]["review_state"]["reason"]

        # reviewed_scope 必须有消费者（否则是死字段）：committed 视图 + 人读账本都要暴露
        assert snap_fresh["reviewed_scope"] == ["E2E-001"] and snap_fresh["reviewed_count"] == 1, snap_fresh
        ledger_md = (root / "product" / "e2e" / "reviews" / "console" / "ledger.md").read_text(encoding="utf-8")
        assert "本次评审范围：**1 条**" in ledger_md, ledger_md
        # 旧事件（无 reviewed_scope）⇒ 空范围，不谎报条数
        assert ledger.committed_snapshot("prototype")["reviewed_count"] == 0


def test_console_app_js_handles_stale_and_legacy_and_provenance() -> None:
    """前端 UI（D128）：stale 与 legacy 同等「需重审」，meta 行暴露当前提交/脚本指纹。

    **Blocker 回归防护**：`rowHTML` 里 `const canCheck` 曾出现两次声明（同作用域重复 `const`
    = JS SyntaxError ⇒ 控制台整页白屏），而字符串 grep 拦不住 ⇒ 本钉按**出现次数**判，
    杜绝「关键字读得到、语法其实炸」的假绿。
    """
    app_js = (Path(__file__).parent.parent / "templates" / "e2e" / "console" / "app.js").read_text(encoding="utf-8")
    assert app_js.count("const canCheck") == 1, "同作用域重复 const canCheck ⇒ app.js 语法错，控制台全灭"
    assert "STALE 需重审" in app_js
    assert "LEGACY" in app_js
    assert "HEAD=" in app_js
    assert "评审范围" in app_js          # reviewed_scope 的前端消费者（死字段防护）
    assert "needsRecheck" in app_js
    # legacy 不得冒充有效评审（旧账本可被重勾洗白 = 审查逃逸）
    assert "st.state === 'stale' || st.state === 'legacy'" in app_js
    assert "statList.push(['需重审', k.stale])" in app_js


def test_console_app_js_member_block_renders_header_only() -> None:
    """父仓控制台的成员仓分组只渲染头部摘要，不逐条渲染用例行。

    保留：成员名 + counts/review 计数、控制台状态徽标与入口链接、启动命令、日志路径；
    删除：复合键 / 用例 / 状态 / 评审 / 分片这些逐条用例行（含表格）。
    父仓自身用例行由主表 `rowHTML` 渲染，不受本改动影响。
    """
    app_js = (Path(__file__).parent.parent / "templates" / "e2e" / "console" / "app.js").read_text(encoding="utf-8")
    block = app_js.split("function memberBlock")[1].split("function rowHTML")[0]
    # 头部摘要与入口：数量/评审计数、控制台入口、启动命令、日志
    for kept in ("mcount", "counts.total", "counts.green", "counts.red",
                 "counts.blocked", "counts.skipped",
                 "review.fresh", "review.stale", "review.unreviewed", "review.legacy",
                 "打开成员控制台", "m.console_url", "m.console_cmd", "m.console_log", "日志："):
        assert kept in block, f"成员分组头部应保留 {kept}"
    # 逐条用例行不再渲染
    for gone in ("m.cases", "mgrid", "<table", "<thead", "复合键", "分片", "c.shard", "c.uid"):
        assert gone not in block, f"成员分组不得再渲染用例行：{gone}"
    # 父仓用例行与执行控件不受影响
    assert "function rowHTML" in app_js and "data-run=" in app_js


def test_hold_mode_collects_held_window_on_next_start() -> None:
    """硬性要求（2026-11-12，取代 2026-11-11「只手动关」）：**持窗到下一条起跑**。

    * 跑完 / 超时都**不得** kill 持窗进程（`_reap_finished()` 语义不变：只清已退出的）；
    * **起跑下一条前**必须收掉之前保留的全部窗口（`_collect_held_windows()`：kill 活着的
      持窗进程、清 `held_case`、返回收掉数）——这是唯一允许自动结束持窗进程的时点；
    * 用户手动途径不变：`close_window()`（点「关闭浏览器窗口」）必须真正结束持窗进程。

    变异 **M-HOLD**：把 `start()` 里的 `_collect_held_windows()` 删掉 / 让 collect 不 kill
    / 让 `close_window()` 不 kill ⇒ 本钉红，还原逐字节一致。
    """
    cons = load("e2e_console", "scripts/e2e_console.py")
    killed: list[object] = []

    class HeldProc:
        returncode = 0
        stdout = iter(())

        def __init__(self, alive: bool = True) -> None:
            self._alive = alive

        def poll(self):  # None = 进程活着 = 窗口仍开着；0 = 已退出（人手动关过窗）
            return None if self._alive else 0

        def kill(self) -> None:
            killed.append(self)

    with tempfile.TemporaryDirectory() as td:
        runner = cons.Runner(Path(td), cons.Ledger(Path(td), "tester"),
                             timeout=60, head=True, keep_open=True)
        exited, alive = HeldProc(alive=False), HeldProc(alive=True)
        runner._held_procs = [exited, alive]
        runner.held_case = "E2E-DEMO-001"
        # reap 语义不变：只丢弃已退出的，绝不 kill 仍开着的窗口
        runner._reap_finished()
        assert killed == [], "reap 不得 kill 仍开着的浏览器窗口"
        assert runner._held_procs == [alive] and runner.held_case == "E2E-DEMO-001"
        # 起跑下一条前置收窗：必须 kill 全部仍开着的旧窗口并清 held_case
        n = runner._collect_held_windows()
        assert killed == [alive], "起跑下一条必须收掉之前保留的浏览器窗口"
        assert n == 1 and runner._held_procs == [] and runner.held_case is None
        # 无旧窗时静默：不 kill、返回 0
        assert runner._collect_held_windows() == 0 and killed == [alive]
        # 用户显式点「关闭浏览器窗口」= 手动收窗途径保持可用
        runner._held_procs.append(HeldProc())
        runner.held_case = "E2E-DEMO-002"
        out = runner.close_window()
        assert len(killed) == 2, "close_window() 必须真正结束持窗进程"
        assert out["ok"] is True and out["closed"] == "E2E-DEMO-002"
        assert runner._held_procs == [] and runner.held_case is None


# ── 真实应用来源适用性（2026-11-12，D193）──────────────────────────────────────────
def _min_profile(root: Path, app_base_url: str | None = None) -> None:
    path = root / "product" / "stack-profile.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    line = f"  app_base_url: {app_base_url}\n" if app_base_url else ""
    path.write_text("product: demo\ne2e:\n  runner: node-playwright\n" + line, encoding="utf-8")


def test_read_sources_solution_root_does_not_ask_for_base_url() -> None:
    """solution 根 / 父仓无实体页面 ⇒ 不索取 app_base_url、不参与执行判定。"""
    con = load("atlas_console_solution_src", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        (root / "members" / "web").mkdir(parents=True)
        (root / "atlas.solution.yaml").write_text(
            "version: 2\nsolution: demo\nmode: federated\n"
            "acceptance_cutover: 2026-01-01\n"
            "members:\n  - name: web\n    path: members/web\n    assets: member\n",
            encoding="utf-8",
        )
        _min_profile(root)
        src = con.read_sources(root)["app"]
        assert src["applicable"] is False and src["configured"] is True
        assert "索取" not in src["why"]
        assert src["why"].startswith("本源无实体页面")


def test_console_app_gates_base_url_notice_by_applicable() -> None:
    """前端同样以 `applicable` 为门：无实体页面既不弹索取、也不显示「暂不可执行」。"""
    js = (PKG_ROOT / "templates" / "e2e" / "console" / "app.js").read_text(encoding="utf-8")
    assert "cfg.applicable !== false && !cfg.configured" in js
    assert "cfg.applicable === false ? '本源无实体页面'" in js
    assert "srcCfg().applicable === false ? '本源无实体页面，不参与执行'" in js


def test_read_sources_member_missing_base_url_still_asks() -> None:
    """成员仓（非 solution 根）缺 app_base_url ⇒ 仍如实提示「不猜默认」并禁用执行。"""
    con = load("atlas_console_member_src", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        _min_profile(root)
        src = con.read_sources(root)["app"]
        assert src["applicable"] is True and src["configured"] is False
        assert "向用户索取" in src["why"] and "不猜默认" in src["why"]


def test_manual_open_url_unifies_shell_prefix_under_hash_style() -> None:
    """RFC-20261122-01：style=hash 时手工项「打开」= origin + 壳路径 + query + hash 一次成型；
    未声明键字面委托 merge_base_query，逐字节旧口径（第四发射面，评审 B3 面）。"""
    cons = load("e2e_console", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        # 未声明：旧口径（origin + query 合并，无壳路径）
        url = cons.manual_open_url(root, "/users")
        assert url == "http://127.0.0.1:9000/users", url
    with tempfile.TemporaryDirectory() as tmp:
        root = build_project(Path(tmp))
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n"
            "  app_base_url: http://127.0.0.1:3000/shell/?tenant=9\n"
            "  route_style: hash\n", encoding="utf-8")
        url = cons.manual_open_url(root, "/users")
        assert url == "http://127.0.0.1:3000/shell/?tenant=9#/users", url
        # 词表坏值 fail-soft 回落旧口径（= 未声明语义；壳丢失是现状行为，
        # 词表执法点在生成器 fail-loud 中止——控制台不为配置错误陪葬）
        (root / "product" / "stack-profile.yaml").write_text(
            "product: demo\napps: []\ne2e:\n"
            "  app_base_url: http://127.0.0.1:3000/shell/?tenant=9\n"
            "  route_style: path\n", encoding="utf-8")
        url = cons.manual_open_url(root, "/users")
        assert url == "http://127.0.0.1:3000/users?tenant=9", url


def test_console_external_run_and_per_target_adapter_stale() -> None:
    """RFC-20261216-02：控制台单条外部用例触发（ATLAS_EXTERNAL_EXEC_REF）与按靶场隔离的 adapter stale 判定。

    变异证明 M341：撤掉 e2e_console 的 `ext_target`/`ext_digest` 校验或 `Handler._run` external 分支
    ⇒ 改动 target-a 的 adapter_paths 不使 svc-a 用例 stale（或误把 svc-b 也变 stale），且 `/api/run` 误报缺 node id。
    """
    cons = load("e2e_console_ext", "scripts/e2e_console.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "product" / "e2e" / "cases").mkdir(parents=True)
        (root / "product" / "e2e" / "scripts").mkdir(parents=True)
        (root / "scripts").mkdir(parents=True)
        (root / ".adapter-out").mkdir(parents=True)

        (root / "scripts" / "ext_a.py").write_text("# a v1\n", encoding="utf-8")
        (root / "scripts" / "ext_b.py").write_text("# b v1\n", encoding="utf-8")
        (root / "scripts" / "run_one.py").write_text(
            "import os, sys\nfrom pathlib import Path\n"
            "Path('ran-env.txt').write_text(f\"{os.environ.get('ATLAS_EXTERNAL_TARGET')}|{os.environ.get('ATLAS_EXTERNAL_EXEC_REF')}\", encoding='utf-8')\n"
            "print('SINGLE_EXT_OK')\n",
            encoding="utf-8",
        )
        (root / "product" / "stack-profile.yaml").write_text(f"""product: demo
apps:
  - name: api
    path: api
    kind: backend
    role: landing
    stack: svc
e2e:
  runner: external
  cases_dir: product/e2e/cases
  index: product/e2e/e2e-index.md
  scripts_dir: product/e2e/scripts
  external:
    targets:
      - name: svc-a
        run_case_command: {sys.executable} scripts/run_one.py
        result: .adapter-out/a.json
        adapter_paths: [scripts/ext_a.py]
      - name: svc-b
        result: .adapter-out/b.json
        adapter_paths: [scripts/ext_b.py]
""", encoding="utf-8")
        (root / "product" / "e2e" / "e2e-index.md").write_text("""# E2E 索引

## 主表
| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |
|---|---|---|---|---|---|---|---|---|
| E2E-SVCA-001 | svca | 服务A创建测试 | acceptance | AC-CORE-001 | | red | | [cases/svca.md#e2e-svca-001](cases/svca.md#e2e-svca-001) |
| E2E-SVCB-001 | svcb | 服务B只读测试 | acceptance | AC-CORE-002 | | red | | [cases/svcb.md#e2e-svcb-001](cases/svcb.md#e2e-svcb-001) |

## 页面表
| 页面 | 路由 | 域 | 实现状态 |
|---|---|---|---|
| svca | external:svc-a | core | 已实现 |
| svcb | external:svc-b | core | 已实现 |

## 页面 ↔ 用例
| 页面 | 断言落点用例 | 链路经过用例 |
|---|---|---|
| svca | E2E-SVCA-001 | |
| svcb | E2E-SVCB-001 | |
""", encoding="utf-8")
        (root / "product" / "e2e" / "cases" / "svca.md").write_text("""# svca

## E2E-SVCA-001 服务A创建测试

```atlas-case
id: E2E-SVCA-001
intent: 验证外部服务A单条调测可执行并返回成功
pages:
  - svca
precondition:
  - 无
exec_ref: pkg/a#TestCreate
```
""", encoding="utf-8")
        (root / "product" / "e2e" / "cases" / "svcb.md").write_text("""# svcb

## E2E-SVCB-001 服务B只读测试

```atlas-case
id: E2E-SVCB-001
intent: 验证未配置单条命令的外部靶场B在控制台禁用执行按钮
pages:
  - svcb
precondition:
  - 无
exec_ref: pkg/b#TestReadonly
```
""", encoding="utf-8")

        port = free_port()
        proc = subprocess.Popen(
            [sys.executable, str(CONSOLE), "--root", str(root), "--port", str(port)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            op = opener()
            data = None
            for _ in range(60):
                try:
                    data = json.loads(op.open(base + "/api/cases?source=app", timeout=2).read())
                    break
                except (urllib.error.URLError, ConnectionError):
                    time.sleep(0.1)
            assert data is not None, "控制台未能在 6s 内启动"
            assert data["sources"]["app"]["configured"] is True
            by_id = {c["id"]: c for c in data["cases"]}
            assert by_id["E2E-SVCA-001"]["case_runner"] == "external"
            assert by_id["E2E-SVCA-001"]["external_can_run"] is True
            assert by_id["E2E-SVCB-001"]["external_can_run"] is False

            # app.js 包含 external 按钮禁用与免 `⚠ 无 node id` 分支
            app_js = op.open(base + "/app.js", timeout=5).read().decode("utf-8")
            assert "case_runner === 'external'" in app_js
            assert "external_can_run" in app_js

            # 1. svc-b 未配置 run_case_command ⇒ 409 拒绝
            req_b = urllib.request.Request(
                base + "/api/run",
                data=json.dumps({"id": "E2E-SVCB-001"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                op.open(req_b, timeout=5)
                raise AssertionError("未声明 run_case_command 应返回 409")
            except urllib.error.HTTPError as err:
                assert err.code == 409

            # 2. svc-a 触发单条执行 + SSE 等待 done + 提交写入账本
            req_a = urllib.request.Request(
                base + "/api/run",
                data=json.dumps({"id": "E2E-SVCA-001"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            res_a = json.loads(op.open(req_a, timeout=5).read())
            assert res_a["ok"] is True and res_a["nodeid"] == "pkg/a#TestCreate", res_a
            done_ev = None
            with op.open(base + "/api/stream", timeout=15) as resp:
                for raw_ln in resp:
                    s_ln = raw_ln.decode("utf-8", "replace").strip()
                    if s_ln.startswith("data: "):
                        ev = json.loads(s_ln[6:])
                        if ev.get("kind") == "done":
                            done_ev = ev
                            break
            assert done_ev and done_ev["ok"] is True, done_ev
            assert (root / "ran-env.txt").read_text(encoding="utf-8") == "svc-a|pkg/a#TestCreate"

            # 提交 E2E-SVCA-001 与 E2E-SVCB-001 均通过评审
            run_prov_b = cons.run_provenance(root)
            submit_req = urllib.request.Request(
                base + "/api/submit",
                data=json.dumps({
                    "apply": True,
                    "draft": {
                        "E2E-SVCA-001": {
                            "ok": True, "exit": 0, "duration_ms": 10,
                            "reviewed": {"pass": True, "checked_at": "2026-12-16T10:00:00"},
                            "prov": done_ev["prov"],
                        },
                        "E2E-SVCB-001": {
                            "ok": True, "exit": 0, "duration_ms": 10,
                            "reviewed": {"pass": True, "checked_at": "2026-12-16T10:00:00"},
                            "prov": run_prov_b,
                        },
                    },
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            sub_res = json.loads(op.open(submit_req, timeout=5).read())
            assert sub_res["changed"] == 2, sub_res

            # 初态均 fresh
            snap1 = json.loads(op.open(base + "/api/cases?source=app", timeout=5).read())["committed"]["cases"]
            assert snap1["E2E-SVCA-001"]["review_state"]["state"] == "fresh", snap1
            assert snap1["E2E-SVCB-001"]["review_state"]["state"] == "fresh", snap1

            # 修改 svc-a 的 adapter_paths ⇒ 仅 E2E-SVCA-001 变 stale，svc-b 保持 fresh
            (root / "scripts" / "ext_a.py").write_text("# a v2 changed\n", encoding="utf-8")
            snap2 = json.loads(op.open(base + "/api/cases?source=app", timeout=5).read())["committed"]["cases"]
            assert snap2["E2E-SVCA-001"]["review_state"]["state"] == "stale", snap2
            assert snap2["E2E-SVCB-001"]["review_state"]["state"] == "fresh", snap2
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:  # pragma: no cover
                proc.kill()
