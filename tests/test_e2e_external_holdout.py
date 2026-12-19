#!/usr/bin/env python3
"""RFC-20261216-02 §4.5 三例真实无 Mock 端到端留出夹具。

每例都在独立临时 git 仓中通过真实 `bash install.sh` 装配 `.atlas/`，并启动真实子进程与本地 TCP socket
执行全链路（`validate_*` → `gen_e2e_scripts.py --apply` → `atlas_check.py` → `atlas_verify.py` →
`workflow_finish.check_e2e_precondition`），禁止任何 monkeypatch / test double。
"""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support import workflow_finish  # noqa: E402


def _install_project(root: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(PKG_ROOT / "install.py"), "--target", str(root), "--force"],
        cwd=str(PKG_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.email", "holdout@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "holdout"], cwd=str(root), check=True)


def _write_passing_review(root: Path, dirname: str = "2026-12-16-holdout") -> None:
    rdir = root / "product" / "e2e" / "reviews" / dirname
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "review.json").write_text(
        json.dumps({"ok": True, "status": "PASS", "root": str(root), "scope": "holdout",
                    "unit": "holdout", "round": 1, "expected": 1, "reviewed": 1, "checks": [], "other": []}),
        encoding="utf-8",
    )
    (rdir / "README.md").write_text("# 独立审查通过\n\n无阻塞。\n", encoding="utf-8")
    files = []
    for base in (root / "product" / "e2e" / "cases", root / "product" / "facts"):
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            data = p.read_bytes()
            files.append({
                "path": p.relative_to(root).as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "lines": len(data.decode("utf-8").splitlines()),
            })
    (rdir / "inputs").mkdir(parents=True, exist_ok=True)
    (rdir / "inputs" / "MANIFEST.json").write_text(
        json.dumps({"kind": "atlas-review-input-manifest", "root": str(root), "files": files}),
        encoding="utf-8",
    )


def _write_minimal_prd(root: Path, domain: str, ac_ids: list[str]) -> None:
    from test_validators import FM_DOMAIN, FM_GLOBAL, PRD_DEMO, PRD_GLOBAL

    prd_dir = root / "product/facts"
    prd_dir.mkdir(parents=True, exist_ok=True)
    global_prd = (FM_GLOBAL + PRD_GLOBAL).replace("demo", domain)
    domain_prd = (FM_DOMAIN + PRD_DEMO.format(ac=ac_ids[0], rows="")).replace("AC-HOME-999", ac_ids[1])
    domain_prd = domain_prd.replace("demo", domain).replace("DEMO", ac_ids[0].split("-")[1])
    (prd_dir / "facts.md").write_text(global_prd, encoding="utf-8")
    (prd_dir / f"{domain}-facts.md").write_text(domain_prd, encoding="utf-8")


def _commit(root: Path, message: str) -> str:
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", message], cwd=root, check=True)
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()


def _start_tcp_echo_server() -> tuple[socket.socket, int, threading.Event]:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    srv.settimeout(0.2)
    stop_ev = threading.Event()

    def _loop() -> None:
        while not stop_ev.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.sendall(b"PONG\n")

    threading.Thread(target=_loop, daemon=True).start()
    return srv, int(srv.getsockname()[1]), stop_ev


def _run_py(script: Path, *args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_holdout_1_service_tcp_skip_anti_shortcircuit_and_finish() -> None:
    """留出 1：真实本地 TCP 服务 + 缺用例 exit 0 判红 + 停服 SKIP 不回填不留档 + 重起后回填 green + finish PASS。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _install_project(root)
        _write_minimal_prd(root, "orders", ["AC-ORD-001", "AC-ORD-002"])

        srv, port, stop_ev = _start_tcp_echo_server()
        try:
            (root / "scripts").mkdir(parents=True, exist_ok=True)
            (root / ".adapter-out").mkdir(parents=True, exist_ok=True)
            # 真实 TCP 客户端适配脚本：实际连接本地 socket 收包后再按 mode 输出报告
            (root / "scripts" / "svc_runner.py").write_text(f"""import json, socket, subprocess
from pathlib import Path

mode = Path("runner-mode.txt").read_text(encoding="utf-8").strip()
with socket.create_connection(("127.0.0.1", {port}), timeout=2) as conn:
    banner = conn.recv(64).decode("utf-8", "replace").strip()
assert banner == "PONG", f"unexpected banner: {{banner!r}}"
execs = [{{"test_id": "orders#TestCreate", "outcome": "passed", "duration_ms": 12}}]
if mode == "full":
    execs.append({{"test_id": "orders#TestCancel", "outcome": "passed", "duration_ms": 15}})
Path(".adapter-out/orders.json").write_text(json.dumps({{
    "schema_version": 2,
    "target": "orders-svc",
    "target_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    "source": "auto",
    "executions": execs,
}}, ensure_ascii=False), encoding="utf-8")
""", encoding="utf-8")
            (root / "runner-mode.txt").write_text("partial", encoding="utf-8")
            (root / "product" / "stack-profile.yaml").write_text(f"""product: demo-svc
apps:
  - name: orders
    path: scripts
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
      - name: orders-svc
        probe_tcp: 127.0.0.1:{port}
        command: {sys.executable} scripts/svc_runner.py
        result: .adapter-out/orders.json
        adapter_paths: [scripts/svc_runner.py]
""", encoding="utf-8")
            (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
            (root / "product" / "e2e" / "cases" / "orders.md").write_text("""# orders

## E2E-ORD-001 创建订单后查询返回最新记录

```atlas-case
id: E2E-ORD-001
intent: 发起创建订单请求后查询接口应返回新订单记录
pages:
  - orders
precondition:
  - 订单服务已启动
exec_ref: orders#TestCreate
```

## E2E-ORD-002 取消订单后状态转为已取消

```atlas-case
id: E2E-ORD-002
intent: 对已创建订单调用取消接口后状态应更新为已取消
pages:
  - orders
precondition:
  - 存在可取消订单
exec_ref: orders#TestCancel
```
""", encoding="utf-8")
            (root / "product" / "e2e" / "e2e-index.md").write_text("""# E2E 索引

## 主表
| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |
|---|---|---|---|---|---|---|---|---|
| E2E-ORD-001 | orders | 创建订单后查询返回最新记录 | acceptance | AC-ORD-001 | | red | | [cases/orders.md#e2e-ord-001](cases/orders.md#e2e-ord-001) |
| E2E-ORD-002 | orders | 取消订单后状态转为已取消 | acceptance | AC-ORD-002 | | red | | [cases/orders.md#e2e-ord-002](cases/orders.md#e2e-ord-002) |

## 页面表
| 页面 | 路由 | 域 | 实现状态 |
|---|---|---|---|
| orders | external:orders-svc | orders | 已实现 |

## 页面 ↔ 用例
| 页面 | 断言落点用例 | 链路经过用例 |
|---|---|---|
| orders | E2E-ORD-001 E2E-ORD-002 | |
""", encoding="utf-8")
            _write_passing_review(root)

            # 生成 manifest（跳过浏览器配置）
            gen_proc = _run_py(root / ".atlas/scripts/gen_e2e_scripts.py", "--root", str(root), "--apply", cwd=root)
            assert gen_proc.returncode == 0, gen_proc.stdout + gen_proc.stderr
            assert (root / "product/e2e/scripts/.atlas-external-manifest.json").is_file()

            # 1. partial（适配器 exit 0 但缺 E2E-ORD-002）⇒ atlas_check 与 atlas_verify 必红
            _commit(root, "partial")
            chk_partial = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--json", cwd=root)
            assert chk_partial.returncode == 1, chk_partial.stdout + chk_partial.stderr
            e2e_partial = next(r for r in json.loads(chk_partial.stdout)["rows"] if r["name"].startswith("E2E 真跑"))
            assert e2e_partial["status"] == "FAIL" and "E2E-ORD-002" in e2e_partial["detail"]

            # 2. 停掉 TCP socket，跑 atlas_verify ⇒ 判 env_not_ready，exit 1，不回填也不留 verify 档
            stop_ev.set()
            srv.close()
            index = root / "product/e2e/e2e-index.md"
            before = index.read_bytes()
            v_skip = _run_py(root / ".atlas/scripts/atlas_verify.py", "--root", str(root), "--json", cwd=root)
            assert v_skip.returncode == 1, v_skip.stdout + v_skip.stderr
            report = json.loads(v_skip.stdout)
            row = next(r for r in report["rows"] if r["name"].startswith("E2E 真跑"))
            assert row["status"] == "SKIP" and row["skip_reason"] == "env_not_ready", row
            assert not any(r["status"] == "FAIL" for r in report["rows"]), report
            assert [st["name"] for st in report["steps"]] == ["pre", "run"]
            assert index.read_bytes() == before
            assert not list((root / "product/e2e/reviews").glob("*-verify"))
            assert not (root / ".atlas/runs/e2e-external-results.json").exists()
        finally:
            stop_ev.set()
            try:
                srv.close()
            except OSError:
                pass

        # 3. 当日重起新 TCP socket（更新端口）+ full 模式，重生成并跑 atlas_verify ⇒ 不被短路，回填 green + finish PASS
        srv2, port2, stop_ev2 = _start_tcp_echo_server()
        try:
            (root / "scripts" / "svc_runner.py").write_text(
                (root / "scripts" / "svc_runner.py").read_text(encoding="utf-8").replace(f'("127.0.0.1", {port})', f'("127.0.0.1", {port2})'),
                encoding="utf-8",
            )
            (root / "product" / "stack-profile.yaml").write_text(
                (root / "product" / "stack-profile.yaml").read_text(encoding="utf-8").replace(f"127.0.0.1:{port}", f"127.0.0.1:{port2}"),
                encoding="utf-8",
            )
            (root / "runner-mode.txt").write_text("full", encoding="utf-8")
            assert _run_py(root / ".atlas/scripts/gen_e2e_scripts.py", "--root", str(root), "--apply", cwd=root).returncode == 0
            _commit(root, "full")
            v_ok = _run_py(root / ".atlas/scripts/atlas_verify.py", "--root", str(root), "--json", cwd=root)
            assert v_ok.returncode == 0, v_ok.stdout + v_ok.stderr
            v_data = json.loads(v_ok.stdout)
            assert v_data["ok"] is True and v_data["short_circuit"] is False and v_data["archive"], v_data

            pre = workflow_finish.check_e2e_precondition(root, {"acs": ["AC-ORD-001", "AC-ORD-002"]})
            assert (root / v_data["archive"] / "report.json").is_file()
            assert pre["status"] == "PASS" and pre["counts"] == {"green": 2}, pre
        finally:
            stop_ev2.set()
            try:
                srv2.close()
            except OSError:
                pass


def test_holdout_2_multi_target_isolation() -> None:
    """留出 2：多靶场共存（TCP target + result_command target），互不顶替缺失且一失败不被另一通过掩盖。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _install_project(root)
        _write_minimal_prd(root, "multi", ["AC-MUL-001", "AC-MUL-002"])
        srv, port, stop_ev = _start_tcp_echo_server()
        try:
            (root / "scripts").mkdir(parents=True, exist_ok=True)
            (root / ".adapter-out").mkdir(parents=True, exist_ok=True)
            (root / "scripts" / "svc_a.py").write_text(f"""import json, socket
from pathlib import Path
with socket.create_connection(("127.0.0.1", {port}), timeout=2) as conn:
    assert conn.recv(64).strip() == b"PONG"
# 故意把 target-b 的 test_id 也塞进来，测试按 target 严格隔离（不能顶替 cli-tool）
out = Path(".adapter-out/svc-a.json")
outcome_a = Path("a-outcome.txt").read_text(encoding="utf-8").strip()
payload = {{
    "schema_version": 2,
    "target": "svc-a",
    "source": "auto",
    "executions": [
        {{"test_id": "a#TestAlpha", "outcome": outcome_a, **({{"reason": "a failed"}} if outcome_a == "failed" else {{}})}},
        {{"test_id": "cli#TestCli", "outcome": "passed"}},
    ],
}}
out.write_text(json.dumps(payload), encoding="utf-8")
""", encoding="utf-8")
            (root / "scripts" / "probe_cli.py").write_text("import sys; sys.exit(0)\n", encoding="utf-8")
            (root / "scripts" / "cli_res.py").write_text("""import json
from pathlib import Path
print(Path(".adapter-out/cli.json").read_text(encoding="utf-8"))
""", encoding="utf-8")
            (root / "a-outcome.txt").write_text("passed", encoding="utf-8")
            (root / "product" / "stack-profile.yaml").write_text(f"""product: multi-demo
apps:
  - name: api
    path: scripts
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
        probe_tcp: 127.0.0.1:{port}
        command: {sys.executable} scripts/svc_a.py
        result: .adapter-out/svc-a.json
      - name: cli-tool
        probe_command: {sys.executable} scripts/probe_cli.py
        result_command: {sys.executable} scripts/cli_res.py
""", encoding="utf-8")
            (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
            (root / "product" / "e2e" / "cases" / "svca.md").write_text("""# svca

## E2E-MUL-001 服务A核心调用

```atlas-case
id: E2E-MUL-001
intent: 校验服务A核心接口成功落库并返回
pages:
  - svca
precondition:
  - svc-a TCP 服务就绪
exec_ref: a#TestAlpha
```
""", encoding="utf-8")
            (root / "product" / "e2e" / "cases" / "clitool.md").write_text("""# clitool

## E2E-MUL-002 CLI工具返回正确状态码

```atlas-case
id: E2E-MUL-002
intent: 运行 CLI 命令后输出符合预期结构并返回 0
pages:
  - clitool
precondition:
  - CLI 环境就绪
exec_ref: cli#TestCli
```
""", encoding="utf-8")
            (root / "product" / "e2e" / "e2e-index.md").write_text("""# E2E 索引

## 主表
| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |
|---|---|---|---|---|---|---|---|---|
| E2E-MUL-001 | svca | 服务A核心调用 | acceptance | AC-MUL-001 | | red | | [cases/svca.md#e2e-mul-001](cases/svca.md#e2e-mul-001) |
| E2E-MUL-002 | clitool | CLI工具返回正确状态码 | acceptance | AC-MUL-002 | | red | | [cases/clitool.md#e2e-mul-002](cases/clitool.md#e2e-mul-002) |

## 页面表
| 页面 | 路由 | 域 | 实现状态 |
|---|---|---|---|
| svca | external:svc-a | multi | 已实现 |
| clitool | external:cli-tool | multi | 已实现 |

## 页面 ↔ 用例
| 页面 | 断言落点用例 | 链路经过用例 |
|---|---|---|
| svca | E2E-MUL-001 | |
| clitool | E2E-MUL-002 | |
""", encoding="utf-8")
            _write_passing_review(root)
            assert _run_py(root / ".atlas/scripts/gen_e2e_scripts.py", "--root", str(root), "--apply", cwd=root).returncode == 0
            (root / ".adapter-out" / "cli.json").write_text("{}", encoding="utf-8")
            head = _commit(root, "baseline")

            # Case 1: cli.json 空 executions（svc-a 报告里虽含 cli#TestCli 但属另一个 target）⇒ 必判缺失 cli#TestCli FAIL
            (root / ".adapter-out" / "cli.json").write_text(json.dumps({
                "schema_version": 2, "target": "cli-tool", "source": "auto",
                "target_revision": head, "executions": [],
            }), encoding="utf-8")
            c1 = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--json", cwd=root)
            assert c1.returncode == 1
            r1 = next(r for r in json.loads(c1.stdout)["rows"] if r["name"].startswith("E2E 真跑"))
            assert r1["status"] == "FAIL" and "cli#TestCli" in r1["detail"], r1

            # Case 2: cli-tool 全过，但 svc-a failed ⇒ 整体仍 FAIL（不被另一 target 通过掩盖）
            (root / ".adapter-out" / "cli.json").write_text(json.dumps({
                "schema_version": 2, "target": "cli-tool", "source": "auto",
                "target_revision": head, "executions": [{"test_id": "cli#TestCli", "outcome": "passed"}],
            }), encoding="utf-8")
            (root / "a-outcome.txt").write_text("failed", encoding="utf-8")
            # 注意 a-outcome.txt 被改会触发 result_command 的 git clean 检查，先把 a-outcome.txt 提交或用 local_dirty_paths 声明后测纯 FAIL 掩盖
            head2 = _commit(root, "fail-a")
            (root / ".adapter-out" / "cli.json").write_text(json.dumps({
                "schema_version": 2, "target": "cli-tool", "source": "auto",
                "target_revision": head2, "executions": [{"test_id": "cli#TestCli", "outcome": "passed"}],
            }), encoding="utf-8")
            c2 = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--json", cwd=root)
            assert c2.returncode == 1
            r2 = next(r for r in json.loads(c2.stdout)["rows"] if r["name"].startswith("E2E 真跑"))
            assert r2["status"] == "FAIL" and "E2E-MUL-001" in r2["detail"], r2

            # Case 3: 两者均真实通过 ⇒ 全绿
            (root / "a-outcome.txt").write_text("passed", encoding="utf-8")
            head3 = _commit(root, "pass-both")
            (root / ".adapter-out" / "cli.json").write_text(json.dumps({
                "schema_version": 2, "target": "cli-tool", "source": "auto",
                "target_revision": head3, "executions": [{"test_id": "cli#TestCli", "outcome": "passed"}],
            }), encoding="utf-8")
            c3 = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--json", cwd=root)
            assert c3.returncode == 0, c3.stdout + c3.stderr
        finally:
            stop_ev.set()
            try:
                srv.close()
            except OSError:
                pass


def test_holdout_3_hybrid_and_four_anti_false_green_negatives() -> None:
    """留出 3：hybrid 混合模式（UI + external）下 testids 零误报 + 外部 env_not_ready 优先清场 + 四大离线负向齐拦截。"""
    class _StubHTTP(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StubHTTP)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ui_port = srv.server_address[1]

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _install_project(root)
        _write_minimal_prd(root, "hyb", ["AC-HYB-001", "AC-HYB-002"])
        (root / "app" / "src").mkdir(parents=True, exist_ok=True)
        (root / "app" / "src" / "Home.tsx").write_text(
            '<button data-testid="home-btn">Go</button><div data-testid="home-panel">Ok</div>', encoding="utf-8")
        (root / ".adapter-out").mkdir(parents=True, exist_ok=True)
        (root / "scripts").mkdir(parents=True, exist_ok=True)
        (root / "scripts" / "read_ci.py").write_text(
            "from pathlib import Path\nprint(Path('.adapter-out/ci.json').read_text(encoding='utf-8'))\n",
            encoding="utf-8",
        )
        (root / "scripts" / "probe_hyb.py").write_text(
            "import sys\nfrom pathlib import Path\nsys.exit(1 if Path('ext-down.flag').is_file() else 0)\n",
            encoding="utf-8",
        )
        (root / "product" / "stack-profile.yaml").write_text(f"""product: hybrid-demo
apps:
  - name: web
    path: app
    kind: frontend
    role: landing
    stack: ui
e2e:
  runner: hybrid
  cases_dir: product/e2e/cases
  index: product/e2e/e2e-index.md
  scripts_dir: product/e2e/scripts
  app_base_url: http://127.0.0.1:{ui_port}
  app_login:
    mode: none
  external:
    targets:
      - name: ext-svc
        probe_command: {sys.executable} scripts/probe_hyb.py
        result_command: {sys.executable} scripts/read_ci.py
""", encoding="utf-8")
        (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
        (root / "product" / "e2e" / "cases" / "home.md").write_text("""# home

## E2E-HYB-001 点击首页按钮展示面板

```atlas-case
id: E2E-HYB-001
intent: 点击首页入口按钮后结果面板应展示出来
pages:
  - home
precondition:
  - 已进入首页
step:
  - click home-btn
expected:
  - visible home-panel
testid:
  - home-btn
  - home-panel
```
""", encoding="utf-8")
        (root / "product" / "e2e" / "cases" / "ext.md").write_text("""# ext

## E2E-HYB-002 外部作业异步校验

```atlas-case
id: E2E-HYB-002
intent: 触发异步外部作业后可在索引对账结果中查到通过状态
pages:
  - ext
precondition:
  - 外部服务在线
exec_ref: jobs#TestAsync
```
""", encoding="utf-8")
        (root / "product" / "e2e" / "e2e-index.md").write_text("""# E2E 索引

## 主表
| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |
|---|---|---|---|---|---|---|---|---|
| E2E-HYB-001 | home | 点击首页按钮展示面板 | smoke | AC-HYB-001 | | red | | [cases/home.md#e2e-hyb-001](cases/home.md#e2e-hyb-001) |
| E2E-HYB-002 | ext | 外部作业异步校验 | acceptance | AC-HYB-002 | | red | | [cases/ext.md#e2e-hyb-002](cases/ext.md#e2e-hyb-002) |

## 页面表
| 页面 | 路由 | 域 | 实现状态 |
|---|---|---|---|
| home | / | hyb | 已实现 |
| ext | external:ext-svc | hyb | 已实现 |

## 页面 ↔ 用例
| 页面 | 断言落点用例 | 链路经过用例 |
|---|---|---|
| home | E2E-HYB-001 | |
| ext | E2E-HYB-002 | |
""", encoding="utf-8")
        _write_passing_review(root)
        assert _run_py(root / ".atlas/scripts/gen_e2e_scripts.py", "--root", str(root), "--apply", cwd=root).returncode == 0
        # 1. validate_testids 在 hybrid 下零误报、validate_e2e_index PASS
        assert _run_py(root / ".atlas/validators/validate_testids.py", "--root", str(root), cwd=root).returncode == 0
        assert _run_py(root / ".atlas/validators/validate_e2e_index.py", "--root", str(root), cwd=root).returncode == 0

        # 2. hybrid 下 --page ext 当 external env_not_ready 时先清场并报 SKIP env_not_ready
        (root / ".adapter-out" / "ci.json").write_text("{}", encoding="utf-8")
        head = _commit(root, "hyb")

        stale = root / ".atlas" / "runs" / "e2e-external-results.json"
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_text('{"schema_version":2,"draft":{"E2E-HYB-002":{"ok":true}}}', encoding="utf-8")
        (root / "ext-down.flag").write_text("down", encoding="utf-8")
        c_down = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--page", "ext", "--json", cwd=root)
        assert c_down.returncode == 0, c_down.stdout + c_down.stderr
        r_down = next(r for r in json.loads(c_down.stdout)["rows"] if r["name"].startswith("E2E 真跑"))
        assert r_down["status"] == "SKIP" and r_down["skip_reason"] == "env_not_ready"
        assert not stale.exists()
        (root / "ext-down.flag").unlink()

        # 3. 四类负向（source=manual / result_command无SHA / 1字符短SHA / 未提交cases/*.md脏改动）全部硬红 FAIL
        negatives = [
            {"schema_version": 2, "target": "ext-svc", "source": "manual", "target_revision": head,
             "executions": [{"test_id": "jobs#TestAsync", "outcome": "passed"}]},
            {"schema_version": 2, "target": "ext-svc", "source": "auto",
             "executions": [{"test_id": "jobs#TestAsync", "outcome": "passed"}]},
            {"schema_version": 2, "target": "ext-svc", "source": "auto", "target_revision": head[:1],
             "executions": [{"test_id": "jobs#TestAsync", "outcome": "passed"}]},
        ]
        for rep, reason in zip(negatives, ("manual", "必须提供 target_revision", "7-40 位"), strict=True):
            (root / ".adapter-out" / "ci.json").write_text(json.dumps(rep), encoding="utf-8")
            c_neg = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--page", "ext", "--json", cwd=root)
            assert c_neg.returncode == 1, rep
            row = next(r for r in json.loads(c_neg.stdout)["rows"] if r["name"].startswith("E2E 真跑"))
            assert row["status"] == "FAIL" and reason in row["detail"], (rep, row)

        # 第 4 类负向：有效 HEAD SHA 但 cases/ext.md 有未提交改动 ⇒ FAIL
        (root / ".adapter-out" / "ci.json").write_text(json.dumps({
            "schema_version": 2, "target": "ext-svc", "source": "auto", "target_revision": head,
            "executions": [{"test_id": "jobs#TestAsync", "outcome": "passed"}],
        }), encoding="utf-8")
        c_ok = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--page", "ext", "--json", cwd=root)
        assert c_ok.returncode == 0, c_ok.stdout + c_ok.stderr
        (root / "product" / "e2e" / "cases" / "ext.md").write_text(
            (root / "product" / "e2e" / "cases" / "ext.md").read_text(encoding="utf-8") + "\n",
            encoding="utf-8",
        )
        c_dirty = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--page", "ext", "--json", cwd=root)
        assert c_dirty.returncode == 1
        row_d = next(r for r in json.loads(c_dirty.stdout)["rows"] if r["name"].startswith("E2E 真跑"))
        assert row_d["status"] == "FAIL" and "cases/ext.md" in row_d["detail"], row_d

        # 4. hybrid 全量：UI 轨 FAIL 时，外部轨已写下的快照必须被撤掉（否则跨批残留成回填面）
        subprocess.run(["git", "add", "-A", "product/e2e/cases"], cwd=str(root), check=True)
        subprocess.run(["git", "-c", "user.email=h@e.com", "-c", "user.name=h",
                        "commit", "-q", "--allow-empty", "-m", "clean-ext"], cwd=str(root), check=True)
        head4 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(root), text=True).strip()
        (root / ".adapter-out" / "ci.json").write_text(json.dumps({
            "schema_version": 2, "target": "ext-svc", "source": "auto", "target_revision": head4,
            "executions": [{"test_id": "jobs#TestAsync", "outcome": "passed"}],
        }), encoding="utf-8")
        stale.write_text('{"schema_version":2,"draft":{"E2E-HYB-002":{"ok":true}}}', encoding="utf-8")
        srv.shutdown()
        c_ui_fail = _run_py(root / ".atlas/scripts/atlas_check.py", "--root", str(root), "--json", cwd=root)
        rows_ui = json.loads(c_ui_fail.stdout)["rows"]
        hyb = next(r for r in rows_ui if r["name"].startswith("E2E 真跑"))
        assert hyb["status"] == "FAIL", hyb
        assert not stale.exists(), "UI 轨失败后不得留下外部回填快照"

    srv.shutdown()
