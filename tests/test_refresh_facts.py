#!/usr/bin/env python3
"""refresh_structure 事实区自动渲染（H1/H2/D69）回归测试。

    python3 atlas/tests/test_refresh_facts.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "refresh_structure.py"

META = {
    "atlas_version": "0.1.0", "product": "demo",
    "baseline": {"branch": "main", "commit": "fixture-baseline"},
    "apps": [{"name": "app", "path": "app", "kind": "frontend", "role": "landing", "stack": "x"}],
    "categories": {}, "domains": [
        {"id": "home", "name": "首页", "apps": ["app"], "status": "候选", "globs": ["app/pages/home*"]}
    ],
}


def test_f41_adapter_out_single_location() -> None:
    """F41（2026-10-15，issue #8）：`.adapter-out/` 是**单一位点 = 项目根**。

    消费者必须同址：适配器产物（`refresh_structure`）与漂移门（`atlas_check`）读写同
    一位点。历史（issue #8）：结构环产物曾漂到 `.atlas/spec/structure/` 下与项目根同名
    两处，现场出现「`git status` 里有 `.adapter-out/`，而漂移门说『无 .adapter-out 产物
    目录』」的自相矛盾——排查者会先怀疑门坏，而不是去比对基准。本钉即 issue #8 ④ 要求
    的「把硬编码字面量钉在一起」：任一消费者改回 spec 目录即红。
    """
    import importlib.util

    def load(name: str, rel: str):
        spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    rs = load("rs_single_loc", "scripts/refresh_structure.py")
    ac = load("ac_single_loc", "scripts/atlas_check.py")

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # ① 写入侧（适配器产物 + 漂移标记）
        assert rs.adapter_out_dir(root) == root / ".adapter-out"
        # ② 读取侧（漂移门）：SKIP 文案必须**带上实际路径**，否则「SKIP 与现场不一致」时
        #    读者看不出问的是哪条路径（issue #8 ③）
        rows = ac.Row()
        ac.check_drift(root, rows)
        skip = [r for r in rows.rows if r["name"] == "结构漂移"][0]
        assert skip["status"] == "SKIP", skip
        assert str(root / ".adapter-out") in skip["detail"], skip


def build(root: Path) -> None:
    sd = root / ".atlas" / "spec" / "structure"
    sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

    (root / ".adapter-out" / "api").mkdir(parents=True, exist_ok=True)
    (root / ".adapter-out" / "models").mkdir(parents=True, exist_ok=True)
    (sd / "_meta.json").write_text(json.dumps(META, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "routes.json").write_text(json.dumps({
        "category": "routes",
        "items": [{"path": "/home", "source_file": "app/pages/home.py", "status": "已实现"}],
    }, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "api" / "app.json").write_text(json.dumps({
        "category": "api",
        "items": [{"method": "GET", "path": "/home", "summary": "首页", "source_module": "home",
                   "source_file": "app/pages/home.py"}],
    }, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "models" / "app.json").write_text(json.dumps({
        "category": "models",
        "items": [
            {"table": "users", "field": "id", "type": "int", "source_file": "app/pages/home.py"},
            {"table": "shared_t", "field": "k", "type": "str", "source_file": "app/lib/other.py"},
        ],
        "enums": [],
    }, ensure_ascii=False), encoding="utf-8")


def run(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *extra],
                          capture_output=True, text=True)


def test_facts_rendered_and_mapped() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        routes = (sd / "global" / "routes.md").read_text(encoding="utf-8")
        assert "| app | /home | home |" in routes, routes
        apis = (sd / "current" / "home" / "apis.md").read_text(encoding="utf-8")
        assert "| GET | /home | 首页 |" in apis
        dm = (sd / "current" / "home" / "data-models.md").read_text(encoding="utf-8")
        assert "| users | id | int |" in dm
        shared = (sd / "global" / "data-models-shared.md").read_text(encoding="utf-8")
        assert "shared_t" in shared                      # 无域命中 → shared
        assert not (sd / "global" / "design-tokens.md").exists()  # F 类已退役（2026-09-30）


def test_semantic_cells_preserved() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        run(root, "--apply")
        routes_path = root / ".atlas" / "spec" / "structure" / "global" / "routes.md"
        # 手动写入语义单元格「用途」，重跑应保留
        text = routes_path.read_text(encoding="utf-8")
        routes_path.write_text(text.replace("| app | /home | home |  |  |", "| app | /home | home | 首页入口 |  |"),
                               encoding="utf-8")
        run(root, "--apply")
        assert "首页入口" in routes_path.read_text(encoding="utf-8")

        # F16 回灌：适配器空产物（items: []）避免意外清空既有手写/已有结构事实 routes.md
        (root / ".adapter-out" / "routes.json").write_text(
            json.dumps({"category": "routes", "items": []}, ensure_ascii=False), encoding="utf-8")
        r = run(root, "--apply")
        assert r.returncode == 0
        assert "WARN: 适配器产物为空，保留既有手工事实" in r.stdout
        assert "首页入口" in routes_path.read_text(encoding="utf-8")


def test_duplicate_row_keys_collapse_within_one_facts_file() -> None:
    """同一事实文件内**重复行键折叠为一行**（D69 的行键级合并以「行键唯一」为前提）。

    2026-10-15 补：RPC 端点常从同域多个模块被调、同名同字段模型常在两个文件各声明一次。
    适配器**不去重**（items 粒度 = 代码里的事实；跨域重复是合法事实，各进各的域文件），
    折叠点在这里 —— 不折叠则表里出现同键同内容的重复行，而 `merge_cells` 的语义列
    在重复键上也没有归属可言。变异 M58：摘掉 `dedup_by_row_key` ⇒ 本侧红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        (root / ".adapter-out" / "api" / "app.json").write_text(
            json.dumps({
                "category": "api",
                "items": [
                    {"method": "RPC", "path": "zeldaEasy.x.doIt", "summary": None,
                     "source_module": "app/pages/home.py", "source_file": "app/pages/home.py"},
                    {"method": "RPC", "path": "zeldaEasy.x.doIt", "summary": None,
                     "source_module": "app/pages/home_detail.py",
                     "source_file": "app/pages/home_detail.py"},
                ],
            }, ensure_ascii=False), encoding="utf-8")
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        apis = (root / ".atlas" / "spec" / "structure" / "current" / "home"
                / "apis.md").read_text(encoding="utf-8")
        assert apis.count("zeldaEasy.x.doIt") == 1, apis


def test_idempotent() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        run(root, "--apply")
        r = run(root, "--apply")
        assert r.returncode == 0
        assert r.stdout.count("facts =") >= 3, r.stdout


def test_dry_run_no_write() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        r = run(root)
        assert r.returncode == 0
        assert not (root / ".atlas" / "spec" / "structure" / "global" / "routes.md").exists()


def test_drift_detected_then_cleared() -> None:
    """未登记漂移（2026-10-04 门禁负向用例 #3）：适配器产物键级增删 ⇒ 响亮输出 +
    落 `.adapter-out/_drift.json`；下一次无键级变更的 `--apply` 刷新 ⇒ 标记清除复绿。
    变异：摘掉 `record_drift` 调用 ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        run(root, "--apply")
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        # 模拟改名：改写适配器产物（路由 /home → /home2，未走 apply 登记）
        (root / ".adapter-out" / "routes.json").write_text(json.dumps({
            "category": "routes",
            "items": [{"path": "/home2", "source_file": "app/pages/home.py", "status": "已实现"}],
        }, ensure_ascii=False), encoding="utf-8")
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        assert "结构漂移" in r.stdout, r.stdout
        marker = root / ".adapter-out" / "_drift.json"
        assert marker.is_file(), r.stdout
        d = json.loads(marker.read_text(encoding="utf-8"))
        dr = d["drifts"][0]
        assert dr["kind"] == "routes", dr
        assert any("/home2" in a for a in dr["added"]) and any("/home" in x for x in dr["removed"]), dr
        assert "/home2" in (sd / "global" / "routes.md").read_text(encoding="utf-8")
        # 第二次刷新（产物与事实表一致）⇒ 标记清除、不再告警；history 留痕供收口对账
        r2 = run(root, "--apply")
        assert r2.returncode == 0
        assert "结构漂移" not in r2.stdout, r2.stdout
        assert not marker.exists()
        hist = root / ".adapter-out" / "_drift-history.jsonl"
        assert hist.is_file() and "/home2" in hist.read_text(encoding="utf-8")


def test_drift_dry_run_prints_without_marker() -> None:
    """dry-run 只打印漂移，不落任何盘面（含标记文件）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        run(root, "--apply")
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        (root / ".adapter-out" / "routes.json").write_text(
            json.dumps({"category": "routes", "items": [
                {"path": "/home2", "source_file": "app/pages/home.py", "status": "已实现"}
            ]}, ensure_ascii=False), encoding="utf-8")
        r = run(root)
        assert r.returncode == 0, r.stderr + r.stdout
        assert "结构漂移" in r.stdout, r.stdout
        assert not (root / ".adapter-out" / "_drift.json").exists()


def test_pipe_in_cell_value_round_trips() -> None:
    """回归（2026-10-04）：单元格值含裸 `|`（例：字段类型 `datetime | None`）曾被裸切分
    撑成 7 列静默丢弃 ⇒ 语义列合并失效 + 漂移误报。render_table 转义后必须往返一致。
    变异：render_table 摘掉转义 ⇒ 本用例红（解析丢行、漂移不收敛）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        (root / ".adapter-out" / "models" / "app.json").write_text(json.dumps({
            "category": "models",
            "items": [
                {"table": "users", "field": "id", "type": "datetime | None",
                 "source_file": "app/pages/home.py"},
            ],
            "enums": [],
        }, ensure_ascii=False), encoding="utf-8")
        run(root, "--apply")
        dm = (sd / "current" / "home" / "data-models.md").read_text(encoding="utf-8")
        assert "datetime \\| None" in dm, dm          # 盘面转义
        # 第二次刷新：转义行被正确读回 ⇒ 无漂移、内容幂等
        before = dm
        r2 = run(root, "--apply")
        assert r2.returncode == 0
        assert "结构漂移" not in r2.stdout, r2.stdout
        assert (sd / "current" / "home" / "data-models.md").read_text(encoding="utf-8") == before


def test_multiline_cell_value_round_trips() -> None:
    """回归（2026-10-16，issue #16；RFC-20261016-01 D85）：适配器给**多行取值**时（对象 /
    函数类型字面量等），原实现原样写进单元格 ⇒ 该行在盘面断成多行 ⇒ `parse_rows` 丢掉首行
    （列数不符）、跳过续行（不以竖线开头）⇒ ① 事实丢行；② 键读不回 ⇒ 每轮刷新都判「新增」
    ⇒ 漂移标记常驻、baseline 棘轮永不释放。写侧单行化（换行 → `<br>`）后必须往返一致。

    变异：摘掉 `render_table` 的单行化 ⇒ 本用例红（丢行 + 漂移不收敛）（M-R1）；
          把换行换成**空格** ⇒ 行结构断言红（防「用空格糊过去也算修好」）（M-R2）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)

        (root / ".adapter-out" / "models" / "app.json").write_text(json.dumps({
            "category": "models",
            "items": [{"table": "users", "field": "payload",
                       "type": "{\n  a: string\n  b: { c: number }\n}",
                       "source_file": "app/pages/home.py"}],
            "enums": [],
        }, ensure_ascii=False), encoding="utf-8")
        r1 = run(root, "--apply")
        assert r1.returncode == 0, r1.stderr + r1.stdout
        # 渲染即自校（D85 条 3）必须在不变式成立时静默
        assert "WARN[render_table]" not in r1.stderr, r1.stderr
        dm = (sd / "current" / "home" / "data-models.md").read_text(encoding="utf-8")
        # ① 行结构保留：换行变 `<br>`，不得被空格把两个成员粘平
        assert "<br>" in dm, dm
        assert "b: { c: number }" in dm, dm
        assert "a: string b: {" not in dm, dm
        # ② 该行能被读回（丢行的直接标志）
        assert "| users | payload |" in dm, dm
        # ③ 第二轮：键读得回 ⇒ 无漂移、内容幂等
        before = dm
        r2 = run(root, "--apply")
        assert r2.returncode == 0, r2.stderr + r2.stdout
        assert "结构漂移" not in r2.stdout, r2.stdout
        assert not (root / ".adapter-out" / "_drift.json").exists()
        assert (sd / "current" / "home" / "data-models.md").read_text(encoding="utf-8") == before


def test_key_column_with_newline_does_not_phantom_drift() -> None:
    """D85 条 2（2026-10-16，评审 F3）：**行键列自身含换行**时，适配器原值（真换行）与
    盘面读回值（`<br>`）必须归一化等价，否则仍是同一族幻影漂移（键读不回 ⇒ 判「新增」）。

    变异：`_norm` 退回 `" ".join(str(s).split())` ⇒ 本用例红（第二轮报漂移）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)

        (root / ".adapter-out" / "models" / "app.json").write_text(json.dumps({
            "category": "models",
            "items": [{"table": "users", "field": "a\nb", "type": "string",
                       "source_file": "app/pages/home.py"}],
            "enums": [],
        }, ensure_ascii=False), encoding="utf-8")
        r1 = run(root, "--apply")
        assert r1.returncode == 0, r1.stderr + r1.stdout
        assert "WARN[render_table]" not in r1.stderr, r1.stderr
        assert "users | a<br>b" in (sd / "current" / "home" / "data-models.md").read_text(encoding="utf-8")
        r2 = run(root, "--apply")
        assert "结构漂移" not in r2.stdout, r2.stdout
        assert not (root / ".adapter-out" / "_drift.json").exists()


def test_render_selfcheck_fires_on_unroundtrippable_row(capsys) -> None:
    """D85 条 3：渲染即自校必须**活着能咬** —— 否则它只是一段没人验证的代码。

    输入形态是**人为构造**的：整行单元格只由 `-` / `:` / 空格组成 ⇒ `parse_rows` 会把它当表头
    分隔行跳过 ⇒ 读回少一行（这是表格格式本身的残留边界，真实适配器数据到不了这里）。本用例钉
    的是机制：不变式真的被检查，且不成立时**当轮出声**。

    变异：摘掉 `_selfcheck_round_trip` 调用 ⇒ 本用例红（M-R10）。
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location("rs_selfcheck", SCRIPT)
    rs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rs)

    rs.render_table(rs.MODEL_HEADER, [["-", "-", "-", "-", "-", "-"],
                                      ["users", "id", "int", "", "", ""]], where="probe")
    err = capsys.readouterr().err
    assert "WARN[render_table]" in err and "probe" in err, err
    # 正常形态不得出声（防「永远在报」的噪声型门）
    rs.render_table(rs.MODEL_HEADER, [["users", "id", "int", "", "", ""]], where="probe")
    assert "WARN[render_table]" not in capsys.readouterr().err


STUB_ADAPTER = '''#!/usr/bin/env python3
"""F25 夹具 stub 适配器：契约形（--root/--app/--out），按 app 写入产品 JSON。"""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
ap.add_argument("--app", default=None)
ap.add_argument("--out", required=True)
a = ap.parse_args()

items_by_cat = {
    "stub_routes": [{"path": {None: "/stub-route-from-adapter"}.get(a.app, f"/stub-route-{a.app}"),
                     "source_file": "app/pages/adapter.py", "status": "已实现"}],
    "stub_models": [{"table": "users", "field": "adapter_field", "type": "int",
                     "source_file": "app/pages/adapter.py"}],
}[Path(__file__).stem]

if a.app == "broken":  # demo 失败面由 --app 名触发
    import sys
    sys.exit(3)

Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps({
    "category": "routes" if "routes" in Path(__file__).stem else "models",
    "items": items_by_cat,
}, ensure_ascii=False), encoding="utf-8")
'''

BROKEN_EXIT_ADAPTER = '''#!/usr/bin/env python3
import sys
sys.exit(3)
'''

ADAPTER_PROFILE = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
adapters:
  routes: stub_routes
  models: stub_models
"""


def write_profile(root: Path, text: str) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(text, encoding="utf-8")


def git_ready(root: Path) -> None:
    r = lambda *a: __import__("subprocess").run(["git", "-C", str(root), *a],
                                                capture_output=True, text=True)
    r("init")
    r("-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    r("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", "init")


def head_sha(root: Path) -> str:
    import subprocess
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def write_stub_adapters(root: Path, broken_exit: str | None = None) -> None:
    ad = root / "product" / "adapters_stub"   # 只写盘不做解析（解析走 .atlas/adapters）
    ad.mkdir(parents=True, exist_ok=True)
    at = root / ".atlas" / "adapters"
    at.mkdir(parents=True, exist_ok=True)
    (at / "stub_routes.py").write_text(STUB_ADAPTER, encoding="utf-8")
    (at / "stub_models.py").write_text(STUB_ADAPTER, encoding="utf-8")
    if broken_exit:
        (at / "stub_models.py").write_text(BROKEN_EXIT_ADAPTER, encoding="utf-8")


def test_chain_runs_adapters_then_refresh_in_one_pass() -> None:
    """F25+F27：--chain 一遍完成「适配器产物 → 事实区 → L2 指针」——
    首建单遍即得完整 L2 链接表（旧口径首遍空表须两遍）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        write_profile(root, ADAPTER_PROFILE)
        write_stub_adapters(root)
        r = run(root, "--chain")
        assert r.returncode == 0, r.stderr + r.stdout
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        # 适配器产物更新（routes.json 由 stub 写入新键）
        assert "stub-route-from-adapter" in (root / ".adapter-out" / "routes.json").read_text(encoding="utf-8")
        # 事实区渲染含新键
        assert "stub-route-from-adapter" in (sd / "global" / "routes.md").read_text(encoding="utf-8")
        # F27：L2 指针一遍即链接到本轮新落的事实文件
        dom = (sd / "domains" / "home.md").read_text(encoding="utf-8")
        assert "current/home/apis.md" in dom, dom


def test_chain_failure_aborts_before_refresh() -> None:
    """F25 失败语义（拍板）：任一适配器非零退出 ⇒ 中止链条不进 refresh，exit 2；
    中止前已落盘产物 = 上一轮一致态，残留无害。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        write_profile(root, ADAPTER_PROFILE)
        write_stub_adapters(root, broken_exit="models")
        r = run(root, "--chain")
        assert r.returncode == 2, r.stdout
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        # routes 适配器（顺序在前）已落盘
        assert "stub-route-from-adapter" in (root / ".adapter-out" / "routes.json").read_text(encoding="utf-8")
        # refresh 未执行 ⇒ 事实表不存在（首建场景事实表本来未落，links 不更新）
        out = (sd / "global" / "routes.md")
        # 这里 build() 的 routes.json 在 stub 前已存在旧内容（build 夹具产物），
        # refresh 未跑 ⇒ global/routes.md 仍未生成（首建）
        assert not out.exists(), "中止后不得进刷新"


def test_chain_undeclared_adapter_script_aborts() -> None:
    """F25 fail-loud：声明了适配器名但按契约解析不到脚本 ⇒ exit 2。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        write_profile(root, ADAPTER_PROFILE)  # 声明了 stub_*，但 .atlas/adapters 缺失
        r = run(root, "--chain")
        assert r.returncode == 2 and "解析失败" in r.stderr, r.stderr


def test_apply_default_never_advances_baseline() -> None:
    """F26（C2 零变化承诺）：显式 --apply 默认永不推进 baseline——git-ready 夹具 + 事实
    非空 + 零漂移，仍不推进。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr
        assert "advanced baseline" not in r.stdout, r.stdout
        meta_now = json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))
        assert meta_now["baseline"]["commit"] == "fixture-baseline"


def test_chain_advances_baseline_when_clean() -> None:
    """F26 四前置全过：--chain 零漂移（首建 existed=False 合法新增）+ 事实非空
    + 产品侧干净 ⇒ baseline 推进到 HEAD。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, ADAPTER_PROFILE)
        write_stub_adapters(root)
        r = run(root, "--chain")
        assert r.returncode == 0, r.stderr
        assert "advanced baseline" in r.stdout, r.stdout
        meta_now = json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))
        assert meta_now["baseline"]["commit"] == head_sha(root)


def test_chain_advance_frozen_by_drift_then_override() -> None:
    """F26 诚实 ratchet：本轮零漂移才推进；有漂移 ⇒ 冻结；--advance-baseline 显式越过。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, ADAPTER_PROFILE)
        write_stub_adapters(root)
        r1 = run(root, "--chain")   # 首建: baseline=HEAD
        assert r1.returncode == 0
        sha1 = head_sha(root)  # _meta.json 此刻未提交，落盘的是 facts 所述代码态 commit（约定口径）
        # 制造漂移：改 routes 适配器产物键级
        (root / ".adapter-out" / "routes.json").write_text(json.dumps({
            "category": "routes", "items": [
                {"path": "/changed", "source_file": "app/pages/home.py", "status": "已实现"}],
        }, ensure_ascii=False), encoding="utf-8")
        r = run(root, "--apply")     # 显式 apply 漂移刷新（零推进承诺不受影响）
        assert "结构漂移" in r.stdout
        assert json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))["baseline"]["commit"] == sha1
        # --chain 因冻结跳过推进
        r2 = run(root, "--chain")
        assert "冻结" in r2.stdout, r2.stdout
        assert json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))["baseline"]["commit"] == sha1
        # 人工终审：提交漂移对应的工作（HEAD 前进）后，--advance-baseline 显式越过仍存的偏移 Freeze
        # D1（RFC-20270101-01 §2.D1）：锚暂存树摘要 ⇒ 需有**非豁免前缀**的暂存面变化才推进；
        # 纯豁免面（.atlas/ .adapter-out/ product/）提交不改摘要 ⇒ 早退不重复改文件。
        (root / "svc").mkdir(parents=True, exist_ok=True)
        (root / "svc" / "impl.py").write_text("VALUE = 2\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(root), "add", "-A"], capture_output=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-m", "drift registered"], capture_output=True)
        sha2 = head_sha(root)
        assert sha2 != sha1
        r3 = run(root, "--chain", "--advance-baseline")
        assert "advanced baseline" in r3.stdout, r3.stdout
        assert json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))["baseline"]["commit"] == sha2


def test_advance_skips_when_product_dirty() -> None:
    """F26 第四前置：产品侧工作树脏 ⇒ SKIP（不给未审定代码背书）；.atlas 自身写盘豁免。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, "product: demo\napps: []\nadapters: {}\n")
        (root / "svc").mkdir(parents=True, exist_ok=True)
        (root / "svc" / "pending.py").write_text("# 未提交代码\n", encoding="utf-8")
        r = run(root, "--chain")
        assert "产品侧" in r.stdout, r.stdout


def test_advance_exempts_declared_local_dirty_paths() -> None:
    """RFC-20261126-01：申报面（structure.local_dirty_paths）不算脏 ⇒ 自动 --chain 也推进，
    消费必须 loud log 逐条留痕（评审 C1 人审点：.atlas/config.yaml 不入库，
    豁免清单只在日志与 finish 归档 task.json 里可见）；中文路径经 quotePath=false
    不转义（评审 M2，与 finish 侧同口径）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, "product: demo\napps: []\nadapters: {}\n")
        (root / ".atlas" / "config.yaml").write_text(
            "structure:\n  local_dirty_paths:\n    - scratch/\n    - 笔记.md\n",
            encoding="utf-8")
        # 已跟踪文件再改 ⇒ porcelain 文件级（scratch/local.txt）；未跟踪文件 ⇒ 裸名
        (root / "scratch").mkdir(parents=True, exist_ok=True)
        (root / "scratch" / "local.txt").write_text("v1\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(root), "add", "scratch/local.txt"], capture_output=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-m", "scratch tracked"], capture_output=True)
        (root / "scratch" / "local.txt").write_text("常驻本地面（未暂存再改）\n", encoding="utf-8")
        (root / "笔记.md").write_text("中文常驻（未跟踪）\n", encoding="utf-8")
        r = run(root, "--chain")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "advanced baseline" in r.stdout, r.stdout
        assert "申报本地脏面豁免" in r.stdout, r.stdout
        assert "scratch/local.txt" in r.stdout and "笔记.md" in r.stdout, r.stdout
        meta_now = json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))
        assert meta_now["baseline"]["commit"] == head_sha(root)


def test_advance_undeclared_dirty_refuses_then_override_backs_loud() -> None:
    """RFC-20261126-01：未申报脏面自动 --chain 仍拒（文案带申报与背书双通道）；
    --advance-baseline 显式背书 ⇒ 忽略未申报面推进并 loud log 列出被忽略路径。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, "product: demo\napps: []\nadapters: {}\n")
        (root / "svc").mkdir(parents=True, exist_ok=True)
        (root / "svc" / "pending.py").write_text("# 未提交代码\n", encoding="utf-8")
        r1 = run(root, "--chain")
        assert r1.returncode == 0, r1.stdout + r1.stderr
        assert "不推进" in r1.stdout, r1.stdout
        assert "structure.local_dirty_paths" in r1.stdout and "--advance-baseline" in r1.stdout, r1.stdout
        r2 = run(root, "--chain", "--advance-baseline")
        assert r2.returncode == 0, r2.stdout + r2.stderr
        # 显式背书时列出实际忽略的未跟踪文件。
        assert "显式人工背书" in r2.stdout and "svc/pending.py" in r2.stdout, r2.stdout
        meta_now = json.loads((root / ".atlas" / "spec" / "structure" / "_meta.json").read_text(encoding="utf-8"))
        assert meta_now["baseline"]["commit"] == head_sha(root)


def test_advance_declared_matching_is_prefix_or_exact() -> None:
    """RFC-20261126-01 评审 M1：条目 `/` 结尾=前缀匹配，否则全路径精确匹配；
    `notes.md` 不得豁免 `notes.md.bak`（负例钉）。引号包裹条目剥引号。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, "product: demo\napps: []\nadapters: {}\n")
        (root / ".atlas" / "config.yaml").write_text(
            "structure:\n  local_dirty_paths:\n    - notes.md\n    - \"scratch/\"\n",
            encoding="utf-8")
        (root / "notes.md").write_text("常驻精确条目\n", encoding="utf-8")
        (root / "notes.md.bak").write_text("不在申报内\n", encoding="utf-8")
        r = run(root, "--chain")
        assert "不推进" in r.stdout and "notes.md.bak" in r.stdout, r.stdout
        (root / "notes.md.bak").unlink()
        (root / "scratch").mkdir(parents=True, exist_ok=True)
        (root / "scratch" / "a.txt").write_text("常驻前缀条目\n", encoding="utf-8")
        r2 = run(root, "--chain")
        assert r2.returncode == 0, r2.stdout + r2.stderr
        assert "advanced baseline" in r2.stdout, r2.stdout


def test_advance_ignores_invalid_declared_entries_fail_soft() -> None:
    """RFC-20261126-01 评审 M1：非法条目（绝对路径 / .. / 空串）跳过 + WARN，不反噬。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        git_ready(root)
        write_profile(root, "product: demo\napps: []\nadapters: {}\n")
        (root / ".atlas" / "config.yaml").write_text(
            "structure:\n  local_dirty_paths:\n    - /etc\n    - ../escape\n    -\n    - ok-dir/\n",
            encoding="utf-8")
        (root / "ok-dir").mkdir(parents=True, exist_ok=True)
        (root / "ok-dir" / "x.txt").write_text("合法申报\n", encoding="utf-8")
        r = run(root, "--chain")
        assert r.returncode == 0, r.stdout + r.stderr
        assert "advanced baseline" in r.stdout, r.stdout
        assert "WARN（structure.local_dirty_paths）" in r.stderr, r.stderr


def test_render_tour_lists_adapter_run_command() -> None:
    """F29：tour.md「项目概况」行含适配器来源的测试运行命令（消费闭环落在门面文件）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        sd = root / ".atlas" / "spec" / "structure"
        sd.mkdir(parents=True, exist_ok=True)   # .adapter-out 已移到项目根 ⇒ 不再顺带建 sd

        (root / ".adapter-out" / "tests").mkdir(parents=True, exist_ok=True)
        (root / ".adapter-out" / "tests" / "app.json").write_text(json.dumps({
            "category": "tests",
            "items": [{"type": "unit", "location": "app/test_x.py",
                       "run_command": ".venv/bin/python -m pytest app/tests", "status": None}],
        }, ensure_ascii=False), encoding="utf-8")
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr
        tour = (sd / "tour.md").read_text(encoding="utf-8")
        assert "- 测试运行方式：`.venv/bin/python -m pytest app/tests`（来源：结构适配器 tests.json）" in tour, tour


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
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


def test_clean_exempt_prefixes_follow_layout(tmp_path) -> None:
    """RFC-20261026-01：自定义资产根下的 Atlas 写盘不得被判成「产品侧脏」。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location("rs_layout_exempt", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    prefixes = mod.clean_exempt_prefixes(tmp_path)
    assert "docs/" in prefixes
    assert "product/" not in prefixes
    assert ".atlas/" in prefixes and ".adapter-out/" in prefixes


def test_write_facts_atomic_replace_failure_keeps_old(tmp_path, monkeypatch) -> None:
    """原子写：替换失败时旧文件必须完整保留，且不残留临时文件。"""
    import importlib.util

    import _support.governance_io as governance_io

    spec = importlib.util.spec_from_file_location("rs_atomic_write", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    target = tmp_path / "facts.md"
    target.write_text("old", encoding="utf-8")
    results: list[dict] = []

    def fail_replace(src, dst):
        raise OSError("replace failed")

    monkeypatch.setattr(governance_io.os, "replace", fail_replace)
    try:
        mod.write_facts(target, ["new"], apply=True, results=results)
    except OSError:
        pass
    assert target.read_text(encoding="utf-8") == "old"
    assert not list(tmp_path.glob(".*.tmp"))
    assert results and results[0]["changed"] is True


# ---- issue #91：单应用仓 `apps[].path: .` 的归属 ----

def _load_rs():
    import importlib.util

    spec = importlib.util.spec_from_file_location("rs_app_of", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_app_of_root_path_owns_every_source_file() -> None:
    """`apps[].path` 写 `.`（或 `./` / 空）= 项目根本身 ⇒ 认领全部 source_file。

    单应用仓常这么写；此前 `.` 既不等于 source_file（项目根相对路径）也不是它的路径前缀
    ⇒ 归属 None ⇒ 路由表「应用」列退化成「—」，与既有手工事实的行键（`<app> `/x``）整表对不上。
    多 app 时最长路径前缀仍然优先，根路径 app 只兜底。
    """
    rs = _load_rs()
    for path in (".", "./", ""):
        apps = [{"name": "web", "path": path, "role": "landing"}]
        assert (rs.app_of("src/routes.tsx", apps) or {}).get("name") == "web", path
        assert (rs.app_of("main.go", apps) or {}).get("name") == "web", path
    # `path` 缺失不是「根」的声明（评审 M6）：当成根会让多 app 仓里它认领全部 source_file
    assert rs.app_of("src/routes.tsx", [{"name": "web", "role": "landing"}]) is None
    assert rs.app_of("src/routes.tsx", [{"name": "web", "path": None}]) is None
    # `./app` 归一（评审 Minor）：leading `./` 不得让前缀恒不命中
    assert (rs.app_of("app/x.py", [{"name": "web", "path": "./app"}]) or {}).get("name") == "web"
    nested = [{"name": "root", "path": ".", "role": "landing"},
              {"name": "admin", "path": "apps/admin", "role": "legacy"}]
    assert rs.app_of("apps/admin/src/x.tsx", nested)["name"] == "admin"
    assert rs.app_of("apps/admin", nested)["name"] == "admin"
    assert rs.app_of("apps/admin-tool/x.ts", nested)["name"] == "root"     # 前缀按路径段，不按字符串
    assert rs.app_of("README.md", nested)["name"] == "root"
    two = [{"name": "a", "path": "apps/a", "role": "landing"},
           {"name": "b", "path": "apps/b", "role": "legacy"}]
    assert rs.app_of("apps/a/x.py", two)["name"] == "a"
    assert rs.app_of("apps/ab/x.py", two) is None                         # 无根路径 app：不命中 = 无归属
    assert rs.app_of("lib/x.py", two) is None


def test_routes_table_keeps_app_name_for_root_path_app() -> None:
    """端到端：`path: .` 的单应用仓，路由表「应用」列写 app 名而不是「—」。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        meta = dict(META)
        meta["apps"] = [{"name": "web", "path": ".", "kind": "fullstack", "role": "landing", "stack": "x"}]
        meta["domains"] = [{"id": "home", "name": "首页", "apps": ["web"], "status": "候选",
                            "globs": ["app/pages/home*"]}]
        (root / ".atlas" / "spec" / "structure" / "_meta.json").write_text(
            json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        routes = (root / ".atlas" / "spec" / "structure" / "global" / "routes.md").read_text(
            encoding="utf-8")
        assert "| web | /home | home |" in routes, routes
        assert "| — | /home |" not in routes, routes


# ---- issue #92③：半成品产物不得无声覆盖手工精编事实 ----

def _routes_artifact(root: Path, *, skipped: int, adapter_version: str | None = "0.3.0") -> None:
    payload = {
        "category": "routes",
        "items": [{"path": "/from-artifact", "source_file": "app/pages/home.py", "status": "已实现"}],
        "route_coverage": {"declared": 1, "site_level": 1, "mounted": 0,
                           "skipped_items": skipped,
                           "skipped": ([{"file": "app/views/__tests__/x.test.tsx",
                                         "reason": "基名不可求值且无挂载方", "items": skipped}]
                                       if skipped else [])},
    }
    if adapter_version is not None:
        payload["adapter_version"] = adapter_version
    (root / ".adapter-out" / "routes.json").write_text(
        json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _facts_with_hand_rows(root: Path) -> Path:
    """既有手工精编事实：一行语义列已填的路由表。"""
    build(root)
    assert run(root, "--apply").returncode == 0
    path = root / ".atlas" / "spec" / "structure" / "global" / "routes.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "| app | /home | home |  |  |", "| app | /home | home | 首页入口 |  |"), encoding="utf-8")
    return path


def test_incomplete_artifact_does_not_overwrite_existing_facts() -> None:
    """`route_coverage.skipped` 非空 ⇒ 产物不完整（接线前置未满足）⇒ 不写盘、保留既有事实。

    此前只看 `.adapter-out/` 存在就重写，对账时临时放进来的半成品会把手工精编的语义列整表冲掉。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = _facts_with_hand_rows(root)
        before = path.read_text(encoding="utf-8")
        _routes_artifact(root, skipped=3)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        assert "保留既有事实" in r.stderr and "skipped" in r.stderr.lower(), r.stderr
        assert path.read_text(encoding="utf-8") == before          # 逐字节未动
        assert "--accept-incomplete" in r.stderr                    # 给出出路


def test_accept_incomplete_writes_anyway() -> None:
    """显式 `--accept-incomplete` = 人工确认「就用这份不完整产物」⇒ 照写并响亮留痕。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = _facts_with_hand_rows(root)
        _routes_artifact(root, skipped=3)
        r = run(root, "--apply", "--accept-incomplete")
        assert r.returncode == 0, r.stderr + r.stdout
        text = path.read_text(encoding="utf-8")
        assert "/from-artifact" in text, text
        assert "--accept-incomplete" in r.stderr                    # 接受了什么必须出声


def test_undeclared_wired_artifact_does_not_overwrite_existing_facts() -> None:
    """产物带 `adapter_version`（真由适配器产出）但该类别未在 `stack-profile.adapters` 接线
    ⇒ 同样保护既有事实：profile 说「这类别不接线」，事实区就不该被它改写。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = _facts_with_hand_rows(root)
        before = path.read_text(encoding="utf-8")
        write_profile(root, "product: demo\napps:\n  - name: app\n    path: app\n"
                            "    kind: frontend\nadapters:\n  routes: null\n")
        _routes_artifact(root, skipped=0)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        assert path.read_text(encoding="utf-8") == before, r.stdout
        assert "未声明 routes 接线" in r.stderr, r.stderr


def test_declared_wired_complete_artifact_writes() -> None:
    """反面对照：已声明接线 + 覆盖完整 ⇒ 正常写盘（保护不得把正常路径一起挡掉）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = _facts_with_hand_rows(root)
        write_profile(root, "product: demo\napps:\n  - name: app\n    path: app\n"
                            "    kind: frontend\nadapters:\n  routes: stub_routes\n")
        _routes_artifact(root, skipped=0)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        assert "/from-artifact" in path.read_text(encoding="utf-8"), r.stdout


def test_first_build_with_incomplete_artifact_still_writes() -> None:
    """首建（事实表还不存在，无可保护）⇒ 照写 + WARN：宁可给不完整但可见的表，
    也不让结构门因缺文件而红；缺口由 WARN 与 `adapter_gaps` 承载。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        build(root)
        for p in (root / ".atlas" / "spec" / "structure").rglob("*.md"):
            p.unlink()
        _routes_artifact(root, skipped=2)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        path = root / ".atlas" / "spec" / "structure" / "global" / "routes.md"
        assert "/from-artifact" in path.read_text(encoding="utf-8"), r.stdout


def test_hand_injected_artifact_without_adapter_version_still_writes() -> None:
    """人工注入、无 `adapter_version` 的产物（无 coverage 声明）保持既有行为：照写。

    这条守住「agent 手工维护事实区」的既有路径不被保护逻辑误伤。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        path = _facts_with_hand_rows(root)
        _routes_artifact(root, skipped=0, adapter_version=None)
        r = run(root, "--apply")
        assert r.returncode == 0, r.stderr + r.stdout
        assert "/from-artifact" in path.read_text(encoding="utf-8"), r.stdout


# ---- 评审 C1/M1：被拦类别不得让 baseline 假推进 / 漂移标记假清 ----

def _chain_ready(root: Path, *, routes_skipped: int) -> None:
    """两条类别都接线：routes 产物可按 skipped 数造，models 走 stub 正常渲染。"""
    build(root)
    write_profile(root, ADAPTER_PROFILE)
    write_stub_adapters(root)
    git_ready(root)


def _blocked_setup(root: Path) -> str:
    """建一份已有事实 + 已接线 profile 的仓，返回 baseline（不经 chain：chain 会用 stub 覆盖产物）。"""
    build(root)
    write_profile(root, ADAPTER_PROFILE)
    write_stub_adapters(root)
    assert run(root, "--apply").returncode == 0
    return json.loads((root / ".atlas/spec/structure/_meta.json")
                      .read_text(encoding="utf-8"))["baseline"]["commit"]


def test_blocked_category_does_not_advance_baseline() -> None:
    """被拦类别未参与本轮对账 ⇒ 自动通道不得推进 baseline（评审 C1：否则新鲜度门假 PASS）。"""
    rs = _load_rs()
    assert rs.baseline_advance_decision([], override=False) is None
    assert rs.baseline_advance_decision([], override=True) is None
    refuse = rs.baseline_advance_decision(["routes"], override=False)
    assert refuse and "routes" in refuse and "--advance-baseline" in refuse
    assert rs.baseline_advance_decision(["routes", "models"], override=True) is None


def test_blocked_category_keeps_drift_marker(tmp_path) -> None:
    """被拦类别没有参与本轮对账 ⇒ 不能把「本轮没算出 drift」当成「没有 drift」而清标记。"""
    root = tmp_path
    _blocked_setup(root)
    marker = root / ".adapter-out" / "_drift.json"
    # 先造出真实漂移（改 routes 产物键）并让它落标记
    (root / ".adapter-out" / "routes.json").write_text(json.dumps({
        "category": "routes",
        "items": [{"path": "/renamed", "source_file": "app/pages/home.py", "status": "已实现"}],
    }, ensure_ascii=False), encoding="utf-8")
    assert run(root, "--apply").returncode == 0
    assert marker.is_file(), "前置：应已记录漂移"
    # 再让 routes 被拦（skipped 非空），事实未动 ⇒ 标记必须保留
    _routes_artifact(root, skipped=3)
    r = run(root, "--apply")
    assert r.returncode == 0, r.stderr + r.stdout
    assert marker.is_file(), "被拦时漂移标记被清 ⇒ 结构漂移门假绿"
    assert "blocked" in json.loads(marker.read_text(encoding="utf-8")), "应记下被拦类别"


def test_models_unreadable_file_is_recorded_as_coverage_gap(tmp_path) -> None:
    """读不出的模型文件是**工具缺口**，必须记 `skipped[]`（否则 models 的半成品保护永远不触发）。"""
    root = tmp_path
    build(root)
    write_profile(root, ADAPTER_PROFILE)
    write_stub_adapters(root)
    bad = root / "app" / "models" / "broken.py"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_bytes(b"\xff\xfe\x00invalid utf-8 \xc3\x28\n")
    out = root / "m.json"
    r = subprocess.run([sys.executable, str(PKG_ROOT / "adapters" / "models.py"),
                        "--root", str(root), "--app", "app", "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    cov = json.loads(out.read_text(encoding="utf-8"))["models_coverage"]
    assert cov["skipped"], f"读不出的文件必须进 skipped：{cov}"
    assert any("broken.py" in s["file"] for s in cov["skipped"]), cov


def test_api_excluded_does_not_block_apply_or_chain_writeback(tmp_path) -> None:
    """issue #95 端到端闭环：真实 `adapters/api.py` 产出的 `api_coverage.excluded` 非空
    且 `skipped` 为空时，`refresh_structure --apply` 与 `--chain` 均不得拦写事实表。
    """
    root = tmp_path
    build(root)
    # 造一组真实 Go 源码（1 条直注册 + 1 条死 RegisterRoutes）
    (root / "app" / "router.go").parent.mkdir(parents=True, exist_ok=True)
    (root / "app" / "router.go").write_text(
        'package app\n\nfunc Setup(r *gin.Engine) {\n\tr.GET("/health", ok)\n}\n',
        encoding="utf-8",
    )
    (root / "app" / "dead.go").write_text(
        'package app\n\ntype DeadHandler struct{}\n\n'
        'func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) {\n'
        '\tr.GET("/dead", h.dead)\n}\n',
        encoding="utf-8",
    )
    write_profile(root, "product: demo\napps:\n  - name: app\n    path: app\n"
                        "    kind: backend\n    role: api\n    stack: go\n"
                        "adapters:\n  api: api\n")
    # 1) 真实调用 adapters/api.py CLI
    api_json = root / ".adapter-out" / "api" / "app.json"
    p_api = subprocess.run(
        [sys.executable, str(PKG_ROOT / "adapters" / "api.py"),
         "--root", str(root), "--app", "app", "--out", str(api_json)],
        capture_output=True, text=True, timeout=120,
    )
    assert p_api.returncode == 0, p_api.stdout + p_api.stderr
    payload = json.loads(api_json.read_text(encoding="utf-8"))
    assert payload["api_coverage"]["skipped"] == [], payload
    assert payload["api_coverage"]["excluded_items"] == 1, payload
    assert [i["path"] for i in payload["items"]] == ["/health"], payload

    # 2) refresh_structure --apply 正常放行（首次写盘 + 已有事实时不被 artifact_blocked 拦截）
    r1 = run(root, "--apply")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    assert "api 产物不可用" not in r1.stderr, r1.stderr
    shared_api = root / ".atlas" / "spec" / "structure" / "global" / "apis-shared.md"
    assert shared_api.is_file(), r1.stdout
    assert "/health" in shared_api.read_text(encoding="utf-8")
    assert "/dead" not in shared_api.read_text(encoding="utf-8")
    r2 = run(root, "--apply")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert "api 产物不可用" not in r2.stderr, r2.stderr

    # 3) --chain 端到端（清掉预置产物并重置事实表，验证链条自跑 .atlas/adapters/api.py 后写盘）
    api_json.unlink()
    shared_api.write_text("# stale\n", encoding="utf-8")
    ad = root / ".atlas" / "adapters"
    ad.mkdir(parents=True, exist_ok=True)
    for mod_name in ("api.py", "_lib.py"):
        (ad / mod_name).write_text((PKG_ROOT / "adapters" / mod_name).read_text(encoding="utf-8"),
                                   encoding="utf-8")
    sup = root / ".atlas" / "_support"
    sup.mkdir(parents=True, exist_ok=True)
    for p in (PKG_ROOT / "_support").glob("*.py"):
        (sup / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    r_chain = run(root, "--chain", "--apply")
    assert r_chain.returncode == 0, r_chain.stdout + r_chain.stderr
    assert "api 产物不可用" not in r_chain.stderr, r_chain.stderr
    assert api_json.is_file(), "chain 应重新生成 api 适配器产物"
    assert "/health" in shared_api.read_text(encoding="utf-8")
    assert "/dead" not in shared_api.read_text(encoding="utf-8")


# ---- issue #97：domain_of() 剥除 source_file 的 `:行号` 后缀 + 清 bug 期冗余 apis-shared.md ----

def test_domain_of_strips_line_suffix() -> None:
    """`domain_of` 必须剥掉 `:行号` / `:起-止行号` 后再按 glob 匹配；`app_of` 行为不变。"""
    rs = _load_rs()
    domains = [
        {"id": "orders", "globs": ["internal/handler/*.go"]},
        {"id": "exact", "globs": ["internal/handler/foo_handler.go"]},
    ]
    assert rs.domain_of("internal/handler/foo_handler.go:32", domains) == "exact"
    assert rs.domain_of("internal/handler/bar_handler.go:10-20", domains) == "orders"
    assert rs.domain_of("internal/handler/bar_handler.go", domains) == "orders"
    assert rs.domain_of("internal/other/x.go:5", domains) is None
    assert rs.domain_of("", domains) is None
    assert rs.domain_of(None, domains) is None
    apps = [{"name": "x", "path": "x", "role": "api"}]
    assert (rs.app_of("x/y.go:1", apps) or {}).get("name") == "x"


def test_render_apis_with_line_suffix_routes_to_domain_and_cleans_stale_shared(tmp_path) -> None:
    """issue #97 端到端：真实 `adapters/api.py` 产出带 `:行号` 的 `source_file` → 命中域落
    `current/<domain>/apis.md`，并清理 bug 期误建的无尾注 `global/apis-shared.md`；未命中域仍落 shared。
    """
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = {
        "atlas_version": "0.1.0", "product": "demo",
        "baseline": {"branch": "main", "commit": "fixture-baseline"},
        "apps": [{"name": "app", "path": ".", "kind": "backend", "role": "api", "stack": "go"}],
        "categories": {},
        "domains": [
            {"id": "orders", "name": "订单", "apps": ["app"], "status": "候选",
             "globs": ["internal/handler/order*.go"]},
        ],
    }
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    write_profile(root, "product: demo\napps:\n  - name: app\n    path: .\n"
                        "    kind: backend\n    role: api\n    stack: go\n"
                        "adapters:\n  api: api\n")
    (root / "internal" / "handler").mkdir(parents=True, exist_ok=True)
    (root / "internal" / "handler" / "order.go").write_text(
        'package handler\n\nfunc Setup(r *gin.Engine) {\n\tr.GET("/orders", listOrders)\n}\n',
        encoding="utf-8",
    )

    api_json = root / ".adapter-out" / "api" / "app.json"
    p_api = subprocess.run(
        [sys.executable, str(PKG_ROOT / "adapters" / "api.py"),
         "--root", str(root), "--app", "app", "--out", str(api_json)],
        capture_output=True, text=True, timeout=120,
    )
    assert p_api.returncode == 0, p_api.stdout + p_api.stderr
    items = json.loads(api_json.read_text(encoding="utf-8"))["items"]
    assert len(items) == 1 and re_has_line(items[0]["source_file"]), items

    # 预置 bug 期误建的 global/apis-shared.md（纯适配器渲染块，无用户尾注）
    shared_api = sd / "global" / "apis-shared.md"
    shared_api.parent.mkdir(parents=True, exist_ok=True)
    shared_api.write_text(
        "<!-- atlas:facts:begin -->\n# 跨域共享接口 / 真相源入口\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| GET | /orders |  |  |  | order |\n"
        "<!-- atlas:facts:end -->\n",
        encoding="utf-8",
    )

    r1 = run(root, "--apply")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    dom_apis = sd / "current" / "orders" / "apis.md"
    assert dom_apis.is_file(), f"应落域级 apis.md；实际 stdout={r1.stdout}"
    assert "| GET | /orders |" in dom_apis.read_text(encoding="utf-8")
    assert not shared_api.exists(), "无 shared 条目且无用户尾注时应清理 bug 期残留的 apis-shared.md"

    # 若同时存在真正无域归属的端点，只该端点落 shared，已归属端点留域级
    (root / "internal" / "sys").mkdir(parents=True, exist_ok=True)
    (root / "internal" / "sys" / "health.go").write_text(
        'package sys\n\nfunc Health(r *gin.Engine) {\n\tr.GET("/health", ok)\n}\n',
        encoding="utf-8",
    )
    p_api2 = subprocess.run(
        [sys.executable, str(PKG_ROOT / "adapters" / "api.py"),
         "--root", str(root), "--app", "app", "--out", str(api_json)],
        capture_output=True, text=True, timeout=120,
    )
    assert p_api2.returncode == 0, p_api2.stdout + p_api2.stderr
    r2 = run(root, "--apply")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert shared_api.is_file()
    shared_txt = shared_api.read_text(encoding="utf-8")
    assert "/health" in shared_txt and "/orders" not in shared_txt


def re_has_line(sf: str) -> bool:
    import re
    return bool(re.search(r":\d+$", sf))


def test_render_routes_new_row_with_line_suffix_sets_domain(tmp_path) -> None:
    """`render_routes`：精确 glob（无尾 `*`）下，带 `:行号` 与 `:起-止行号` 的新路由行「域」列必须命中域。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["domains"] = [
        {"id": "home", "name": "首页", "apps": ["app"], "status": "候选",
         "globs": ["app/pages/home.tsx"]},
    ]
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "routes.json").write_text(json.dumps({
        "category": "routes",
        "items": [{"path": "/home", "source_file": "app/pages/home.tsx:42", "status": "已实现"}],
    }, ensure_ascii=False), encoding="utf-8")

    r1 = run(root, "--apply")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    routes_md = sd / "global" / "routes.md"
    txt1 = routes_md.read_text(encoding="utf-8")
    assert "| app | /home | home |" in txt1, txt1
    assert "| app | /home | — |" not in txt1, txt1

    # 增量新增带行段的新行，域列同样命中
    (root / ".adapter-out" / "routes.json").write_text(json.dumps({
        "category": "routes",
        "items": [
            {"path": "/home", "source_file": "app/pages/home.tsx:42", "status": "已实现"},
            {"path": "/home/detail", "source_file": "app/pages/home.tsx:88-95", "status": "已实现"},
        ],
    }, ensure_ascii=False), encoding="utf-8")
    r2 = run(root, "--apply")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    txt2 = routes_md.read_text(encoding="utf-8")
    assert "| app | /home/detail | home |" in txt2, txt2
    assert "app/pages/home.tsx:88-95" in txt2, txt2


def test_render_apis_empty_shared_preserves_tail_handwritten_and_dry_run(tmp_path) -> None:
    """`apis-shared.md` 清理边界：dry-run 不删；有用户尾注只清事实表保留尾注；纯手写无标记文件不删。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["apps"] = [{"name": "app", "path": "app", "kind": "backend", "role": "api", "stack": "py"}]
    meta["domains"] = [
        {"id": "home", "name": "首页", "apps": ["app"], "status": "候选",
         "globs": ["app/pages/home.py"]},
    ]
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "api" / "app.json").write_text(json.dumps({
        "category": "api",
        "items": [{"method": "GET", "path": "/home", "summary": "首页",
                   "source_module": "home", "source_file": "app/pages/home.py:12"}],
    }, ensure_ascii=False), encoding="utf-8")
    shared_api = sd / "global" / "apis-shared.md"
    shared_api.parent.mkdir(parents=True, exist_ok=True)

    # 1) dry-run 不得删除纯适配器生成的 apis-shared.md
    shared_api.write_text(
        "<!-- atlas:facts:begin -->\n# 跨域共享接口 / 真相源入口\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| GET | /home |  |  |  | home |\n"
        "<!-- atlas:facts:end -->\n",
        encoding="utf-8",
    )
    assert run(root).returncode == 0
    assert shared_api.is_file(), "dry-run 不得删除盘面文件"

    # 2) 有标记后用户尾注时：清掉陈旧行但保留用户尾注
    shared_api.write_text(
        "<!-- atlas:facts:begin -->\n# 跨域共享接口 / 真相源入口\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| GET | /home |  |  |  | home |\n"
        "<!-- atlas:facts:end -->\n\n## 手工补充说明\n\n- 保留我\n",
        encoding="utf-8",
    )
    r_tail = run(root, "--apply")
    assert r_tail.returncode == 0, r_tail.stdout + r_tail.stderr
    assert shared_api.is_file()
    tail_txt = shared_api.read_text(encoding="utf-8")
    assert "| GET | /home |" not in tail_txt
    assert "## 手工补充说明" in tail_txt and "- 保留我" in tail_txt

    # 3) 无标记纯手写文件（如 F33 指针手写页）：不删也不覆盖
    hand = "# 跨域共享接口\n\n| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n|---|---|---|---|---|---|\n| — | OpenAPI | 真相源入口 |  |  | app |\n"
    shared_api.write_text(hand, encoding="utf-8")
    r_hand = run(root, "--apply")
    assert r_hand.returncode == 0, r_hand.stdout + r_hand.stderr
    assert shared_api.read_text(encoding="utf-8") == hand


# ---- issue #98：api 类别按路径前缀（api_paths）二级分域 ----

def test_m331_render_apis_migrates_shared_semantics_to_domain(tmp_path) -> None:
    """M331：shared→domain 迁移只读目标文件、不从 shared 兜底 ⇒ 语义列被清空。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = {
        "atlas_version": "0.1.0", "product": "demo",
        "baseline": {"branch": "main", "commit": "fixture-baseline"},
        "apps": [{"name": "app", "path": ".", "kind": "fullstack", "role": "landing", "stack": "js"}],
        "categories": {},
        "domains": [
            {"id": "orders", "name": "订单", "apps": ["app"], "status": "候选",
             "globs": ["client/orders/**"], "api_paths": ["/api/orders", "/api/orders/*"]},
        ],
    }
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    write_profile(root, "product: demo\napps:\n  - name: app\n    path: .\n"
                        "    kind: fullstack\n    role: landing\n    stack: js\n"
                        "adapters:\n  api: api\n")
    (root / "server").mkdir(parents=True, exist_ok=True)
    (root / "server" / "index.js").write_text(
        "app.get('/api/orders', listOrders);\napp.get('/api/health', health);\n",
        encoding="utf-8")
    api_json = root / ".adapter-out" / "api" / "app.json"
    p_api = subprocess.run(
        [sys.executable, str(PKG_ROOT / "adapters" / "api.py"),
         "--root", str(root), "--app", "app", "--out", str(api_json)],
        capture_output=True, text=True, timeout=120,
    )
    assert p_api.returncode == 0, p_api.stdout + p_api.stderr

    shared = sd / "global" / "apis-shared.md"
    shared.parent.mkdir(parents=True, exist_ok=True)
    shared.write_text(
        "<!-- atlas:facts:begin -->\n# 跨域共享接口\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| GET | /api/orders | 查询订单列表 | page | list | index |\n"
        "<!-- atlas:facts:end -->\n",
        encoding="utf-8",
    )

    r = run(root, "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    orders = sd / "current" / "orders" / "apis.md"
    text = orders.read_text(encoding="utf-8")
    assert "| GET | /api/orders | 查询订单列表 | page | list |" in text, text
    assert "| GET | /api/orders |" not in shared.read_text(encoding="utf-8")


def test_render_apis_single_entry_routes_by_api_paths_and_preserves_semantics(tmp_path) -> None:
    """issue #98 端到端：单入口路由文件经真实 `adapters/api.py` 产出后，按 `api_paths` 分回各域并保留语义列。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = {
        "atlas_version": "0.1.0", "product": "demo",
        "baseline": {"branch": "main", "commit": "fixture-baseline"},
        "apps": [{"name": "app", "path": ".", "kind": "fullstack", "role": "landing", "stack": "js"}],
        "categories": {},
        "domains": [
            {"id": "orders", "name": "订单", "apps": ["app"], "status": "候选",
             "globs": ["client/orders/**"], "api_paths": ["/api/orders", "/api/orders/*"]},
            {"id": "users", "name": "用户", "apps": ["app"], "status": "候选",
             "globs": ["client/users/**"], "api_paths": ["/api/users/*"]},
        ],
    }
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    write_profile(root, "product: demo\napps:\n  - name: app\n    path: .\n"
                        "    kind: fullstack\n    role: landing\n    stack: js\n"
                        "adapters:\n  api: api\n")
    (root / "server").mkdir(parents=True, exist_ok=True)
    (root / "server" / "index.js").write_text(
        "app.get('/api/orders', listOrders);\n"
        "app.post('/api/orders', createOrder);\n"
        "app.get('/api/orders/:id', getOrder);\n"
        "app.get('/api/users/:id', getUser);\n"
        "app.get('/api/health', health);\n",
        encoding="utf-8",
    )

    api_json = root / ".adapter-out" / "api" / "app.json"
    p_api = subprocess.run(
        [sys.executable, str(PKG_ROOT / "adapters" / "api.py"),
         "--root", str(root), "--app", "app", "--out", str(api_json)],
        capture_output=True, text=True, timeout=120,
    )
    assert p_api.returncode == 0, p_api.stdout + p_api.stderr
    assert len(json.loads(api_json.read_text(encoding="utf-8"))["items"]) == 5

    # 预置域级手写语义列（同名行升级后必须继承）
    orders_apis = sd / "current" / "orders" / "apis.md"
    orders_apis.parent.mkdir(parents=True, exist_ok=True)
    orders_apis.write_text(
        "<!-- atlas:facts:begin -->\n# orders · 接口清单（current）\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| GET | /api/orders | 查询订单列表 | page | list | index |\n"
        "<!-- atlas:facts:end -->\n",
        encoding="utf-8",
    )

    r = run(root, "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    orders_txt = orders_apis.read_text(encoding="utf-8")
    assert "| GET | /api/orders | 查询订单列表 | page | list |" in orders_txt, orders_txt
    assert "| POST | /api/orders |" in orders_txt, orders_txt
    assert "| GET | /api/orders/:id |" in orders_txt, orders_txt

    users_apis = sd / "current" / "users" / "apis.md"
    assert users_apis.is_file(), f"users 域应产出 apis.md；stdout={r.stdout}"
    assert "| GET | /api/users/:id |" in users_apis.read_text(encoding="utf-8")

    shared_txt = (sd / "global" / "apis-shared.md").read_text(encoding="utf-8")
    assert "| GET | /api/health |" in shared_txt
    assert "/api/orders" not in shared_txt and "/api/users" not in shared_txt


def test_api_paths_does_not_affect_routes_or_models(tmp_path) -> None:
    """`api_paths` 只作用于 api 类别，不得影响 routes 或 models 的归属。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["apps"] = [{"name": "app", "path": ".", "kind": "fullstack", "role": "landing", "stack": "js"}]
    meta["domains"] = [
        {"id": "orders", "name": "订单", "apps": ["app"], "status": "候选",
         "globs": ["client/orders/**"], "api_paths": ["/orders/*", "/api/orders/*"]},
    ]
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "routes.json").write_text(json.dumps({
        "category": "routes",
        "items": [{"path": "/orders/1", "source_file": "server/index.js:10", "status": "已实现"}],
    }, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "models").mkdir(parents=True, exist_ok=True)
    (root / ".adapter-out" / "models" / "app.json").write_text(json.dumps({
        "category": "models",
        "items": [{"table": "Order", "field": "id", "type": "int", "source_file": "server/index.js:20"}],
    }, ensure_ascii=False), encoding="utf-8")

    r = run(root, "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    routes_txt = (sd / "global" / "routes.md").read_text(encoding="utf-8")
    assert "| app | /orders/1 | — |" in routes_txt, routes_txt
    assert not (sd / "current" / "orders" / "data-models.md").exists()
    assert (sd / "global" / "data-models-shared.md").is_file()


def test_load_meta_rejects_non_list_api_paths(tmp_path) -> None:
    """`api_paths` 写成标量字符串或含空项时 `refresh_structure` 必须拒绝，防止按字符拆串。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["domains"] = [
        {"id": "orders", "name": "订单", "apps": ["app"], "status": "候选",
         "globs": ["client/orders/**"], "api_paths": "/api/orders/*"},
    ]
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    r = run(root)
    assert r.returncode != 0
    assert "api_paths" in r.stderr


def test_domain_of_api_paths_priority_and_tie_warning(capsys) -> None:
    """`domain_of` 二级 api_paths：globs 优先、最长字面量优先、含动词优先、单域多命中不告警、跨城打平 WARN+None。"""
    rs = _load_rs()
    domains = [
        {"id": "orders", "globs": ["server/orders.js"],
         "api_paths": ["/api/orders", "/api/orders/*", "/api/shared/*"]},
        {"id": "order-items", "globs": ["server/order-items.js"],
         "api_paths": ["/api/orders/items/*"]},
        {"id": "catalog-read", "globs": ["server/catalog.js"],
         "api_paths": ["GET /api/items/*", "GET /api/*", "/api/shared/*"]},
        {"id": "catalog-write", "globs": ["server/catalog-w.js"],
         "api_paths": ["/api/items/*"]},
        {"id": "rpc-dom", "globs": ["client/rpc/**"],
         "api_paths": ["RPC zeldaEasy.orders.*"]},
    ]
    # 1) source_file 命中 globs 时优先于 api_paths
    assert rs.domain_of("server/orders.js:12", domains, method="GET", path="/api/items/1") == "orders"
    # 2) 不传 path 时不走 api_paths
    assert rs.domain_of("server/index.js:12", domains) is None
    # 3) 最长字面量优先：/api/orders/items/* 胜过 /api/orders/*；/api/orders/* 胜过 GET /api/*
    assert rs.domain_of("server/index.js:1", domains, method="GET", path="/api/orders/items/9") == "order-items"
    assert rs.domain_of("server/index.js:2", domains, method="GET", path="/api/orders/9") == "orders"
    # 4) 同路径长度时含动词优先于无动词（大小写不敏感）；其他动词仍命中无动词域
    assert rs.domain_of("server/index.js:3", domains, method="get", path="/api/items/1") == "catalog-read"
    assert rs.domain_of("server/index.js:4", domains, method="POST", path="/api/items/1") == "catalog-write"
    # 5) RPC 点分路径
    assert rs.domain_of("client/entry.ts:8", domains, method="RPC", path="zeldaEasy.orders.create") == "rpc-dom"
    # 6) 单域自身多模式同时命中不告警
    assert rs.domain_of("server/index.js:5", domains, method="GET", path="/api/orders") == "orders"
    assert capsys.readouterr().err == ""
    # 7) 多域最高分打平：显式 WARN 并退回 None（不静默取第一个）
    assert rs.domain_of("server/index.js:6", domains, method="DELETE", path="/api/shared/x") is None
    err = capsys.readouterr().err
    assert "WARN:" in err and "/api/shared/x" in err and "orders" in err and "catalog-read" in err, err


def test_render_apis_tie_falls_back_to_shared_with_warning(tmp_path) -> None:
    """`refresh_structure --apply`：多域 api_paths 打平 ⇒ stderr 显式告警且该端点落入 `global/apis-shared.md`。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["apps"] = [{"name": "app", "path": ".", "kind": "backend", "role": "landing", "stack": "js"}]
    meta["domains"] = [
        {"id": "alpha", "name": "甲", "apps": ["app"], "status": "候选",
         "globs": ["src/alpha/**"], "api_paths": ["/api/conflict/*"]},
        {"id": "beta", "name": "乙", "apps": ["app"], "status": "候选",
         "globs": ["src/beta/**"], "api_paths": ["/api/conflict/*"]},
    ]
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (root / ".adapter-out" / "api").mkdir(parents=True, exist_ok=True)
    (root / ".adapter-out" / "api" / "app.json").write_text(json.dumps({
        "category": "api",
        "items": [{"method": "GET", "path": "/api/conflict/1", "summary": "",
                   "source_module": "index", "source_file": "server/index.js:9"}],
    }, ensure_ascii=False), encoding="utf-8")

    r = run(root, "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARN:" in r.stderr and "alpha" in r.stderr and "beta" in r.stderr, r.stderr
    assert not (sd / "current" / "alpha" / "apis.md").exists()
    assert not (sd / "current" / "beta" / "apis.md").exists()
    assert "| GET | /api/conflict/1 |" in (sd / "global" / "apis-shared.md").read_text(encoding="utf-8")


# ---- issue #99：render_apis 重写 global/apis-shared.md 保留旧行语义列 ----

def test_m332_pointer_rows_keep_per_app_semantics_and_no_drift(tmp_path) -> None:
    """M332：指针行按两列去重/合并 ⇒ 两 app 同 spec_entry 折叠或语义互抄；且漂移键不得被污染。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["apps"] = [
        {"name": "app", "path": ".", "kind": "backend", "role": "landing", "stack": "js"},
        {"name": "docs-app", "path": "docs-app", "kind": "backend", "role": "landing", "stack": "js"},
    ]
    meta["domains"] = []
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    shared = sd / "global" / "apis-shared.md"
    shared.parent.mkdir(parents=True, exist_ok=True)
    shared.write_text(
        "<!-- atlas:facts:begin -->\n# 跨域共享接口 / 真相源入口\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| — | /openapi.json | 真相源入口 | token-app | 3.1-app | app |\n"
        "| — | /openapi.json | 真相源入口 | token-docs | 3.1-docs | docs-app |\n"
        "<!-- atlas:facts:end -->\n",
        encoding="utf-8",
    )
    api_dir = root / ".adapter-out" / "api"
    api_dir.mkdir(parents=True, exist_ok=True)
    for name, source in (("app", "server/app.py"), ("docs-app", "docs-app/app.py")):
        (api_dir / f"{name}.json").write_text(json.dumps({
            "category": "api", "spec_entry": "/openapi.json", "source_files": [source],
        }, ensure_ascii=False), encoding="utf-8")

    r = run(root, "--apply")
    assert r.returncode == 0, r.stdout + r.stderr
    text = shared.read_text(encoding="utf-8")
    assert "| — | /openapi.json | 真相源入口 | token-app | 3.1-app | app |" in text, text
    assert "| — | /openapi.json | 真相源入口 | token-docs | 3.1-docs | docs-app |" in text, text
    drift = root / ".adapter-out" / "_drift.json"
    assert not drift.is_file(), drift.read_text(encoding="utf-8")


def test_render_apis_shared_preserves_semantics_and_is_idempotent(tmp_path) -> None:
    """issue #99：`global/apis-shared.md` 同键保留 `用途/请求要点/响应要点`，更新 enum 列，重跑幂等。"""
    root = tmp_path
    build(root)
    sd = root / ".atlas" / "spec" / "structure"
    meta = dict(META)
    meta["apps"] = [
        {"name": "app", "path": ".", "kind": "backend", "role": "landing", "stack": "js"},
        {"name": "docs-app", "path": "docs-app", "kind": "backend", "role": "landing", "stack": "js"},
    ]
    meta["domains"] = [
        {"id": "orders", "name": "订单", "apps": ["app"], "status": "候选",
         "globs": ["src/orders/**"]},
    ]
    (sd / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

    shared_api = sd / "global" / "apis-shared.md"
    shared_api.parent.mkdir(parents=True, exist_ok=True)
    shared_api.write_text(
        "<!-- atlas:facts:begin -->\n# 跨域共享接口 / 真相源入口\n\n"
        "> 无 domain globs / api_paths 命中、或 api 为「机器可读描述」指针形态时落此；请在域内引用或补 globs / api_paths。\n\n"
        "| 方法 | 路径 | 用途 | 请求要点 | 响应要点 | 来源模块 |\n"
        "|---|---|---|---|---|---|\n"
        "| — | /openapi.json | 真相源入口 | Bearer token | OpenAPI 3.1 | docs-app |\n"
        "| GET | /health | 健康检查 | 无参数 | 200 ok | old-mod |\n"
        "| DELETE | /legacy-gone | 将被移除 | old req | old resp | old-mod |\n"
        "<!-- atlas:facts:end -->\n",
        encoding="utf-8",
    )

    api_dir = root / ".adapter-out" / "api"
    api_dir.mkdir(parents=True, exist_ok=True)
    (api_dir / "docs-app.json").write_text(json.dumps({
        "category": "api", "spec_entry": "/openapi.json", "source_files": ["docs-app/app.py"],
    }, ensure_ascii=False), encoding="utf-8")
    (api_dir / "app.json").write_text(json.dumps({
        "category": "api",
        "items": [
            {"method": "GET", "path": "/health", "summary": "",
             "source_module": "new-mod", "source_file": "server/index.js:5"},
            {"method": "POST", "path": "/metrics", "summary": "",
             "source_module": "metrics", "source_file": "server/index.js:9"},
        ],
    }, ensure_ascii=False), encoding="utf-8")

    r1 = run(root, "--apply")
    assert r1.returncode == 0, r1.stdout + r1.stderr
    txt1 = shared_api.read_text(encoding="utf-8")
    assert "| — | /openapi.json | 真相源入口 | Bearer token | OpenAPI 3.1 | docs-app |" in txt1, txt1
    assert "| GET | /health | 健康检查 | 无参数 | 200 ok | new-mod |" in txt1, txt1
    assert "| POST | /metrics |  |  |  | metrics |" in txt1, txt1
    assert "/legacy-gone" not in txt1, txt1

    # 第二遍 dry-run 与 --apply 必须幂等（facts =，不再出现 facts ~）
    r_dry = run(root)
    assert r_dry.returncode == 0, r_dry.stdout + r_dry.stderr
    assert "facts = " in r_dry.stdout and "apis-shared.md" in r_dry.stdout, r_dry.stdout
    assert "facts ~ " not in r_dry.stdout, r_dry.stdout

    r2 = run(root, "--apply")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert shared_api.read_text(encoding="utf-8") == txt1


def test_refresh_preserves_both_sides_and_rejects_ambiguous_markers(tmp_path) -> None:
    build(tmp_path)
    assert run(tmp_path, "--apply").returncode == 0
    base = tmp_path / ".atlas/spec/structure"
    files = [base / rel for rel in ("tour.md", "domains/home.md", "current/home/apis.md",
                                      "current/home/data-models.md")]
    marker = b"<!-- atlas:facts:begin -->"
    for path in files:
        path.write_bytes(path.read_bytes().replace(marker, b"Keep this\r\n\r\n" + marker)
                         + b"\r\nAfter the table\r\n")
    before = {path: path.read_bytes() for path in files}
    assert run(tmp_path, "--apply").returncode == 0
    assert all(p.read_bytes() == data for p, data in before.items())
    broken = files[-1]
    end = b"<!-- atlas:facts:end -->"
    for ambiguous in (before[broken] + marker,
                      b"Use `" + marker + b"` here\nmanual text\nend `" + end + b"`.",
                      b"~~~md\n" + marker + b"\nmanual text\n" + end + b"\n~~~\n"):
        broken.write_bytes(ambiguous)
        result = run(tmp_path, "--apply")
        assert result.returncode and "标记" in result.stderr
        assert broken.read_bytes() == ambiguous


def test_complete_empty_artifacts_record_last_row_removal(tmp_path) -> None:
    build(tmp_path)
    assert run(tmp_path, "--apply").returncode == 0
    write_profile(tmp_path, "adapters:\n  api: api\n  models: models\n  routes: routes\n")
    out = tmp_path / ".adapter-out"
    for rel, coverage in (("api/app.json", "api_coverage"), ("models/app.json", "models_coverage"),
                          ("routes.json", "route_coverage")):
        path = out / rel
        data = json.loads(path.read_text(encoding="utf-8"))
        data.update(items=[], adapter_version="0.5.1")
        data[coverage] = {"skipped": [], "skipped_items": 0}
        path.write_text(json.dumps(data), encoding="utf-8")
    result = run(tmp_path, "--apply")
    assert result.returncode == 0, result.stderr
    drifts = json.loads((out / "_drift.json").read_text(encoding="utf-8"))["drifts"]
    assert {d["kind"] for d in drifts if d["removed"]} == {"routes", "apis", "models"}
    base = tmp_path / ".atlas/spec/structure"
    for rel, key in (("current/home/apis.md", "/home"), ("global/routes.md", "/home"),
                     ("current/home/data-models.md", "users"),
                     ("global/data-models-shared.md", "shared_t")):
        assert key not in (base / rel).read_text(encoding="utf-8")


def test_baseline_uses_all_untracked_paths_independent_of_git_display(tmp_path) -> None:
    build(tmp_path)
    git_ready(tmp_path)
    write_profile(tmp_path, "product: demo\napps: []\nadapters: {}\n")
    (tmp_path / ".atlas/config.yaml").write_text(
        "structure:\n  local_dirty_paths:\n    - scratch/local.txt\n", encoding="utf-8")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (scratch / "local.txt").write_text("allowed", encoding="utf-8")
    subprocess.run(["git", "config", "status.showUntrackedFiles", "normal"], cwd=tmp_path, check=True)
    ok = run(tmp_path, "--chain")
    assert "advanced baseline" in ok.stdout and "scratch/local.txt" in ok.stdout
    (scratch / "local.txt.bak").write_text("not declared", encoding="utf-8")
    subprocess.run(["git", "config", "status.showUntrackedFiles", "no"], cwd=tmp_path, check=True)
    blocked = run(tmp_path, "--chain")
    assert "不推进" in blocked.stdout and "scratch/local.txt.bak" in blocked.stdout


# ─────────────── RFC-20270101-01 §2.D（#188：锚暂存树摘要 / 暂存不计脏 / 计费口径） ───────────────


def _git(root: Path, *argv: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *argv], capture_output=True, text=True, check=True, **kw)


def _commit(root: Path, msg: str) -> None:
    _git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-m", msg)


def _meta_path(root: Path) -> Path:
    return root / ".atlas" / "spec" / "structure" / "_meta.json"


def _meta(root: Path) -> dict:
    return json.loads(_meta_path(root).read_text(encoding="utf-8"))


def _freshness(root: Path) -> dict:
    """只读调 finish 侧 `check_structure_freshness`（refresh + check 往返，真 git 仓）。"""
    if str(PKG_ROOT) not in sys.path:
        sys.path.insert(0, str(PKG_ROOT))
    from _support.workflow_finish import check_structure_freshness
    return check_structure_freshness(root)


def _d_repo(root: Path) -> None:
    """D 案夹具：事实源 + 适配器 + 全量入库（后续脏面只剩本测试自造）。"""
    build(root)
    write_profile(root, ADAPTER_PROFILE)
    write_stub_adapters(root)
    git_ready(root)


def test_chain_anchors_index_digest_and_meta_only_commit_stays_fresh_M478() -> None:
    """M478（§2.D1 / #188）：baseline 锚暂存树摘要——`--chain` 写 `index_digest`、
    `commit` 保留为信息性字段；随后**仅提交** `.atlas/spec/structure/` 不再让结构事实
    新鲜度门变红（commit 等式下必红）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _d_repo(root)
        r = run(root, "--chain")
        assert r.returncode == 0, r.stderr + r.stdout
        meta = _meta(root)
        assert "index_digest" in meta["baseline"], meta["baseline"]
        assert meta["baseline"]["commit"] == head_sha(root)
        res0 = _freshness(root)
        assert res0["status"] == "PASS", res0
        _git(root, "add", ".atlas/spec/structure")
        _commit(root, "meta only")
        res = _freshness(root)
        assert res["status"] == "PASS", res


def test_staged_source_file_breaks_digest_with_stale_cause_M478() -> None:
    """（§2.D1 + §2.D3）：暂存新增源文件 ⇒ 摘要不等 ⇒ FAIL，且 cause =
    `structure_baseline_stale`（刷基线不改业务代码）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _d_repo(root)
        assert run(root, "--chain").returncode == 0, "首轮锚定"
        (root / "app" / "pages").mkdir(parents=True, exist_ok=True)
        (root / "app" / "pages" / "new_route.py").write_text("ROUTE = 1\n", encoding="utf-8")
        _git(root, "add", "app/pages/new_route.py")
        res = _freshness(root)
        assert res["status"] == "FAIL", res
        assert res.get("cause") == "structure_baseline_stale", res
        assert "重刷" in res["reason"], res


def test_legacy_meta_without_digest_keeps_commit_criterion_M478() -> None:
    """（§2.D1 兼容）：存量 `_meta.json` 无 `index_digest` ⇒ 沿用 commit ≡ HEAD 判据
    （纯暂存不算脏 ⇒ PASS）；commit 落后 ⇒ FAIL 且 cause = `structure_baseline_stale`。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _d_repo(root)
        meta = _meta(root)
        meta["baseline"] = {"branch": "main", "commit": head_sha(root)}   # 手写存量 meta
        _meta_path(root).write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        (root / "app" / "pages").mkdir(parents=True, exist_ok=True)
        (root / "app" / "pages" / "new_route.py").write_text("ROUTE = 1\n", encoding="utf-8")
        _git(root, "add", "app/pages/new_route.py")
        res0 = _freshness(root)
        assert res0["status"] == "PASS", res0
        _commit(root, "code only")
        res = _freshness(root)
        assert res["status"] == "FAIL", res
        assert res.get("cause") == "structure_baseline_stale", res


def test_unmerged_index_blocks_freshness_and_advance_M478() -> None:
    """（§2.D1 N-2）：未合并索引 ⇒ 校验侧 FAIL（不放行）且推进侧不推进。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _d_repo(root)
        assert run(root, "--chain").returncode == 0, "首轮锚定"
        before = _meta(root)["baseline"].get("index_digest")
        p = root / "svc" / "conflict.py"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("V = 0\n", encoding="utf-8")
        oid = _git(root, "hash-object", "-w", str(p)).stdout.strip()
        # 用二进制 NUL 分隔，避免 Windows 文本管道把 CR 写进索引路径。
        info = b"".join(f"100644 {oid} {stage}\tsvc/conflict.py\0".encode() for stage in (1, 2, 3))
        subprocess.run(["git", "-C", str(root), "update-index", "-z", "--index-info"],
                       input=info, capture_output=True, check=True)
        assert _git(root, "ls-files", "-u", "-z", "--", "svc/conflict.py").stdout.encode() == info
        res = _freshness(root)
        assert res["status"] == "FAIL", res
        assert "未合并" in res["reason"], res
        r = run(root, "--chain")
        assert "不推进" in r.stdout, r.stdout
        assert _meta(root)["baseline"].get("index_digest") == before


def test_chain_self_advances_on_pure_staged_change_and_refreshes_digest_M479() -> None:
    """M479（§2.D2 + §2.D1 早退同步）：纯暂存（工作树 ≡ index）不再算脏 ⇒ `--chain`
    自动推进；HEAD 未动而暂存面已变时早退不吞摘要，`index_digest` 必须刷新。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _d_repo(root)
        assert run(root, "--chain").returncode == 0, "首轮锚定"
        first = _meta(root)["baseline"].get("index_digest")
        (root / "svc").mkdir(parents=True, exist_ok=True)
        (root / "svc" / "pending.py").write_text("# 已暂存实现\n", encoding="utf-8")
        _git(root, "add", "svc/pending.py")
        r = run(root, "--chain")
        assert "不推进" not in r.stdout, r.stdout
        meta = _meta(root)
        assert meta["baseline"].get("index_digest") not in (None, first), meta["baseline"]
        assert meta["baseline"]["commit"] == head_sha(root)
        res = _freshness(root)
        assert res["status"] == "PASS", res


def test_half_staged_change_still_blocks_advance_and_stays_charged_M479() -> None:
    """（§2.D2 边界）：半暂存（暂存后又改工作树）不算豁免 ⇒ 推进仍拒；校验侧
    半暂存仍 FAIL 且不计 `structure_baseline_stale`（charged `freshness_fail` 不变）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _d_repo(root)
        assert run(root, "--chain").returncode == 0, "首轮锚定"
        assert "index_digest" in _meta(root)["baseline"], _meta(root)["baseline"]
        (root / "svc").mkdir(parents=True, exist_ok=True)
        p = root / "svc" / "pending.py"
        p.write_text("# v1\n", encoding="utf-8")
        _git(root, "add", "svc/pending.py")
        p.write_text("# v2（暂存后又改 ⇒ 半暂存）\n", encoding="utf-8")
        r = run(root, "--chain")
        assert "不推进" in r.stdout, r.stdout
        res = _freshness(root)
        assert res["status"] == "FAIL", res
        assert res.get("cause") != "structure_baseline_stale", res
