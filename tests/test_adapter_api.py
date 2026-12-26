#!/usr/bin/env python3
"""`adapters/api.py` 的「喂坏输入必红」判据（2026-10-15 补）。

**为什么要它**：`api` 在 §6.2 判定为「接」（有聚合价值），但本适配器此前只认
Python 装饰器路由与 `.pyxl` action——对前端 adopt 的主力形态（TS 的 RPC / action
调用）产出恒为 **0 条**，且**机器可读描述那一支根本不可达**。两条都属「把缺口伪装成
配门」：接上线后事实表空着，对账却给绿灯。这里把两处判据钉住。

五侧：
  1. **TS RPC / action**：`request('a.b.c', …)` 与泛型 `mcpFetch<In, Out>('a.b.c', …)`
     都要收（含跨行调用）；`path` 记方法名本身、不合成 URL，`method` 记 `RPC`（不编传输动词）；
  2. **调用名闸**：点分字符串交给**非** request/fetch 系调用时不得收（实测误收族：
     OTel 属性键 `attributes.gen_ai.input.messages`）；
  3. **注释不算调用**：被注掉的调用不得进 `items`；
  4. **D 类「有描述」指针形态**：项目自带 `openapi.json` ⇒ 只给 `spec_entry`、**不产 items**，
     且**出声**（丢弃了多少条端点，不静默清空）；
  5. **适配器不做行键去重**：同一（方法, 路径）从两个域的两个文件被调 ⇒ **两条都在**
     （跨域重复是合法事实，各进各的域文件；同文件内的重复行键由渲染期折叠）。
  6. **运行时 schema 只认构造调用**（issue #46）：注释 / 字符串 / 测试夹具 / 适配器自身源码
     里的标记字面量不得触发指针形态；**真构造调用仍要产指针**（防修成假阴性）。

变异 M54：让 `find_descriptors` 退回「搭源码后缀遍历」（描述文件恒找不到）⇒ 第 4 侧红。
变异 M56：在适配器里加回「按（方法, 路径）全局去重」⇒ 第 5 侧红。
变异 M57：把 RPC 的 `method` 写回 `POST` ⇒ 第 1 侧红。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
ADAPTER = PKG_ROOT / "adapters" / "api.py"

PROFILE = """product: 夹具
apps:
  - name: frontend
    path: frontend
    kind: frontend
    role: landing
    stack: 夹具
"""

RPC_TS = """\
import { request } from '@/common/request'

function mcpFetch<T, R>(api: string, params: T): Promise<R> {
  return request(api, params) as Promise<R>
}

export function listServers(params: ListParams): Promise<IPagingList<Server>> {
  return mcpFetch<ListParams, IPagingList<Server>>(
    'zeldaEasy.platform-infrastructure.mcp.pageList',
    params
  )
}

export function createServer(params: CreateParams): Promise<string> {
  return request('zeldaEasy.platform-console.provider.addProvider', { request: params })
}

// request('zeldaEasy.platform-console.provider.removed', {})
"""

NOISE_TS = """\
const span = tracer.startSpan('attributes.gen_ai.input.messages')
logger.set('otel.scope.name')
format('a.b.c')
"""


def mk(root: Path, files: dict) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(PROFILE, encoding="utf-8")
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8", newline="\n")


def run(root: Path) -> dict:
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                        "--app", "frontend", "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def run_root(root: Path) -> dict:
    """整根扫描（不带 --app）——issue #46 的触发形态就是「源码根 = 项目根」。"""
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root), "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def mk_plain(root: Path, files: dict) -> None:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8", newline="\n")


def test_ts_rpc_calls_are_extracted() -> None:
    """TS 的 RPC / action 调用：泛型调用与跨行调用都要收；`path` 记方法名本身。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/modules/mcp/api/index.ts": RPC_TS})
        items = run(root)["items"]
        assert sorted(i["path"] for i in items) == [
            "zeldaEasy.platform-console.provider.addProvider",
            "zeldaEasy.platform-infrastructure.mcp.pageList",
        ], items
        page = next(i for i in items if i["path"].endswith("pageList"))
        assert page["method"] == "RPC", page
        assert page["source_file"] == "frontend/src/modules/mcp/api/index.ts:8", page


def test_dotted_string_to_other_callee_is_not_an_endpoint() -> None:
    """点分字符串交给非 request/fetch 系调用 ⇒ 不是端点（防 OTel 属性键那类误收）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/tracing.ts": NOISE_TS})
        assert run(root)["items"] == []


def test_commented_out_call_is_not_an_endpoint() -> None:
    """被注掉的调用不得进 `items`（`'https://…'` 里的 `//` 也不是注释）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/modules/mcp/api/index.ts": RPC_TS})
        paths = [i["path"] for i in run(root)["items"]]
        assert not any("removed" in p for p in paths), paths


def test_cross_domain_call_sites_are_both_kept() -> None:
    """适配器**不得**按行键全局去重：items 粒度 = 代码里的事实。

    为何（2026-10-15 复核）：同一端点被两个域各调一次是**两条合法事实**——渲染期按
    `source_file` 分域后各自进自己的 `apis.md`（真项目实测 25 个重复（方法,路径）键
    **全部跨域**、零个落进同一张表）。在适配器里全局去重会把另一个域唯一的那条抹掉。
    同一文件内重复行键的折叠归渲染层（`refresh_structure.dedup_by_row_key`）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        call = "export const f = () => request('zeldaEasy.svc.thing.doIt', {})\n"
        mk(root, {"frontend/src/a/api/index.ts": call,
                  "frontend/src/b/api/index.ts": call})
        items = run(root)["items"]
        assert len(items) == 2, items
        assert {i["source_module"] for i in items} == {
            "frontend/src/a/api/index.ts", "frontend/src/b/api/index.ts"}, items


def run_full(root: Path) -> tuple[dict, subprocess.CompletedProcess]:
    """同 `run`，另把 CompletedProcess 交回（要读 stderr 的用例用）。"""
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                        "--app", "frontend", "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8")), p


def test_descriptor_file_yields_pointer_form() -> None:
    """D 类「有描述」：自带 `openapi.json` ⇒ 只给 `spec_entry`，**不产 items**、但**要出声**。

    描述文件必须**按文件名单独探测**——搭源码后缀遍历永远找不到 `.json`，
    那样这一支就是死代码（事实表空着，对账还报绿）。转指针形态 = 整体丢弃已抽到的
    items ⇒ 静默会让人只看到「清单是空的」而无从查因。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"openapi.json": '{"openapi": "3.0.0"}',
                  "frontend/src/modules/mcp/api/index.ts": RPC_TS})
        data, p = run_full(root)
        assert data.get("spec_entry") == "openapi.json", data
        assert "items" not in data or data["items"] == [], data
        assert "丢弃" in p.stderr and "WARN" in p.stderr, p.stderr


PROFILE_BACKEND = """product: 夹具
apps:
  - name: api
    path: backend
    kind: backend
    role: landing
    stack: java
"""


def mk_backend(root: Path, files: dict) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(PROFILE_BACKEND, encoding="utf-8")
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8", newline="\n")


def run_backend(root: Path, timeout: int = 120) -> dict:
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                        "--app", "api", "--out", str(out)],
                       capture_output=True, text=True, timeout=timeout)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8"))


JAVA_CONTROLLER = """\
package com.x
import org.springframework.web.bind.annotation.*

@RestController
@RequestMapping("/api/refunds")
class RefundController {
  @GetMapping("/{id}")
  public String get(String id) { return id; }

  @PostMapping
  public String create() { return "ok"; }

  @RequestMapping(value = "/search", method = RequestMethod.POST)
  public String search() { return "ok"; }

  @RequestMapping("/any")
  public String any() { return "ok"; }
}
"""


def test_java_spring_endpoints_are_extracted() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/src/main/java/com/x/RefundController.java": JAVA_CONTROLLER})
        items = run_backend(root)["items"]
        triples = sorted((i["method"], i["path"]) for i in items)
        assert triples == [
            ("ANY", "/api/refunds/any"),
            ("GET", "/api/refunds/{id}"),
            ("POST", "/api/refunds"),
            ("POST", "/api/refunds/search"),
        ], triples
        assert all(i["source_module"].endswith("RefundController.java") for i in items)


def test_java_class_level_multiple_base_paths_cartesian() -> None:
    code = """\
@RestController
@RequestMapping({"/v1", "/v2"})
class Api {
  @GetMapping("/x")
  public String x() { return "ok"; }
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/src/main/java/com/x/Api.java": code})
        paths = sorted(i["path"] for i in run_backend(root)["items"])
        assert paths == ["/v1/x", "/v2/x"], paths


def test_java_non_controller_and_commented_mappings_are_ignored() -> None:
    code = """\
class NotAController {
  @GetMapping("/ghost")
  public String ghost() { return "x"; }
}

// @RestController
// class Commented {
//   @GetMapping("/commented")
//   public String c() { return "x"; }
// }
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/src/main/java/com/x/NotAController.java": code})
        assert run_backend(root)["items"] == []


GO_ROUTES = """\
package main
import "net/http"
func main() {
  r := gin.Default()
  r.GET("/api/users/:id", handler)
  r.POST("/api/users", handler)
  r.Any("/anything", handler)
  http.HandleFunc("GET /health", handler)
  mux.HandleFunc("/legacy", handler)
  q.Get("delay_ms")
  // r.GET("/ghost", handler)
}
"""


def test_go_routes_are_extracted_and_comments_ignored() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/main.go": GO_ROUTES})
        items = run_backend(root)["items"]
        triples = sorted((i["method"], i["path"]) for i in items)
        assert triples == [
            ("ANY", "/anything"),
            ("ANY", "/legacy"),
            ("GET", "/api/users/:id"),
            ("GET", "/health"),
            ("POST", "/api/users"),
        ], triples
        assert not any("ghost" in i["path"] for i in items)


def test_nestjs_controller_routes_are_extracted() -> None:
    code = """\
import { Controller, Get, Post, All } from '@nestjs/common';
@Controller('/api/user')
export class UserController {
  @Get('/getUserEnums')
  getEnums() {}
  @Post('/create')
  create() {}
  @All('*')
  any() {}
}
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/user.controller.ts": code})
        items = run(root)["items"]
        triples = sorted((i["method"], i["path"]) for i in items)
        assert triples == [
            ("ANY", "/api/user/*"),
            ("GET", "/api/user/getUserEnums"),
            ("POST", "/api/user/create"),
        ], triples


NON_UTF8_NOTE = "\n# 中文注释（GBK）\n".encode("gbk")


def test_non_utf8_sources_are_skipped_with_warn_and_scan_continues() -> None:
    """非 UTF-8 源文件（issue #65）：逐文件跳过 + WARN，**不中断**整次扫描。

    反例面：坏文件里的 `/dead` 与 `svc.mod.dead` 一条都不许进 items——按 `errors="ignore"`
    硬读会把它们当活事实收走。正例面：同目录的合法文件照常产出。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/good.py": "@app.get('/alive')\ndef handler():\n    pass\n",
            "frontend/src/good.ts": "export const f = () => request('svc.mod.ok', {})\n",
        })
        (root / "frontend" / "src" / "bad.py").write_bytes(
            b"@app.get('/dead')\ndef handler():\n    pass\n" + NON_UTF8_NOTE)
        (root / "frontend" / "src" / "bad.ts").write_bytes(
            b"export const f = () => request('svc.mod.dead', {})\n" + NON_UTF8_NOTE)

        data, p = run_full(root)
        paths = sorted(i["path"] for i in data["items"])
        assert paths == ["/alive", "svc.mod.ok"], data["items"]
        assert {s["file"] for s in data["api_coverage"]["skipped"]} == {
            "frontend/src/bad.py", "frontend/src/bad.ts"}
        assert "WARN[api]" in p.stderr, p.stderr
        assert "bad.py" in p.stderr and "bad.ts" in p.stderr, p.stderr


def test_utf8_sources_with_chinese_text_are_not_skipped() -> None:
    """反例：合法 UTF-8（含中文）不得被跳过，也不得打「无法读取」WARN。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/good.py": (
                "# 中文注释：这条路由是活的\n@app.get('/alive')\n"
                "def handler():\n    pass\n"),
        })
        data, p = run_full(root)
        assert [i["path"] for i in data["items"]] == ["/alive"], data["items"]
        assert "跳过无法读取的文件" not in p.stderr, p.stderr


def test_atlas_dir_is_not_scanned_as_api_source() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir()
        (root / "product" / "stack-profile.yaml").write_text(
            "product: x\napps:\n  - name: api\n    path: .\n    kind: backend\n    role: landing\n    stack: go\n",
            encoding="utf-8")
        (root / "main.go").write_text(
            'package main\nfunc main() { mux.HandleFunc("/healthz", h) }\n', encoding="utf-8")
        fake = root / ".atlas" / "adapters"
        fake.mkdir(parents=True)
        (fake / "fake.py").write_text("from fastapi import FastAPI\napp = FastAPI()\n", encoding="utf-8")
        artifacts = root / ".adapter-out"
        artifacts.mkdir()
        (artifacts / "probe.py").write_text(
            "from fastapi import FastAPI\napp = FastAPI()\n", encoding="utf-8")
        out = root / "out.json"
        p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                            "--app", "api", "--out", str(out)],
                           capture_output=True, text=True, timeout=120)
        assert p.returncode == 0, p.stdout + p.stderr
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data.get("spec_entry") is None, data
        assert [(i["method"], i["path"]) for i in data["items"]] == [("ANY", "/healthz")], data


def test_runtime_schema_constructor_yields_pointer() -> None:
    """真构造调用 ⇒ 仍产运行时 schema 指针（防「修假阳性修成假阴性」）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_plain(root, {"main.py": "from fastapi import FastAPI\napp = FastAPI()\n"})
        data = run_root(root)
        assert data.get("spec_entry") == "/openapi.json", data
        assert not data.get("items"), data
        assert data["source_files"] == ["main.py"], data


def test_runtime_schema_alias_constructor_yields_pointer() -> None:
    """`import FastAPI as App` 的别名构造调用也要认（AST 判定不得窄于文本判定的真实形态）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_plain(root, {"main.py": "from fastapi import FastAPI as App\napp = App()\n"})
        assert run_root(root).get("spec_entry") == "/openapi.json"


def test_default_scan_is_narrowed_to_registered_apps() -> None:
    """默认扫描面 = apps[] 注册项（issue #64）：未登记顶层目录不得产出事实，且计数可见。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/main.go": 'package main\nfunc main() { r.GET("/health", h) }\n',
            "vendor/thirdparty.go": 'package v\nfunc x() { r.GET("/evil", h) }\n',
        })
        data = run_root(root)
        assert [i["path"] for i in data["items"]] == ["/health"], data["items"]
        scope = data["scan_scope"]
        assert scope["mode"] == "apps" and scope["roots"] == ["backend"], scope
        assert "vendor" in scope["excluded"] and "product" in scope["excluded"], scope
        assert scope["excluded_count"] == len(scope["excluded"]), scope


def test_explicit_app_scan_scope_is_unchanged() -> None:
    """显式 `--app` 行为不变：只扫该 app，不产生排除清单。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/main.go": 'package main\nfunc main() { r.GET("/health", h) }\n',
            "vendor/thirdparty.go": 'package v\nfunc x() { r.GET("/evil", h) }\n',
        })
        data = run_backend(root)
        assert [i["path"] for i in data["items"]] == ["/health"], data["items"]
        assert data["scan_scope"] == {
            "mode": "explicit-app", "roots": ["backend"],
            "excluded": [], "excluded_count": 0}, data["scan_scope"]


def test_missing_apps_falls_back_to_source_dirs_and_counts_excluded() -> None:
    """无 apps[] 兜底：只扫含候选源码的顶层目录 + 根目录文件，其余目录排除并计数。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_plain(root, {
            "main.go": 'package main\nfunc main() { r.GET("/root-alive", h) }\n',
            "src/main.go": 'package main\nfunc main() { r.GET("/src-alive", h) }\n',
            "docs/readme.md": "# 文档\n",
        })
        (root / "assets").mkdir()
        (root / "assets" / "logo.png").write_bytes(b"\x89PNG")
        data = run_root(root)
        assert sorted(i["path"] for i in data["items"]) == ["/root-alive", "/src-alive"], data
        scope = data["scan_scope"]
        assert scope["mode"] == "fallback" and scope["roots"] == ["src"], scope
        assert scope["excluded"] == ["assets", "docs"] and scope["excluded_count"] == 2, scope


def test_schema_marker_literals_are_not_descriptor_evidence() -> None:
    """issue #46：注释 / 字符串 / 测试夹具 / 适配器自身源码里的标记字面量不算描述源。

    `tests/test_fixture.py` 里是**真的** `app = FastAPI()`——夹具文件不是产品接口面；
    `vendor/api.py` 是适配器源码原样拷贝（正则源码 + 注释 + 字符串三面齐全）。
    """
    flask_app = (
        "from flask import Flask, jsonify\n"
        "app = Flask(__name__)\n"
        "\n"
        "# 旧写法备忘：APIRouter( 与 FastAPI( 都是运行时 schema，本仓不用\n"
        'SNIPPET = "from fastapi import FastAPI\\napp = FastAPI()\\n"\n'
        "\n"
        "@app.get('/ping')\n"
        "def ping():\n"
        "    return jsonify(ok=True)\n"
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_plain(root, {
            "app/main.py": flask_app,
            "tests/test_fixture.py": (
                "from fastapi import FastAPI\n"
                "app = FastAPI()  # 夹具自起的 app，不是产品接口面\n"
            ),
            "vendor/api.py": ADAPTER.read_text(encoding="utf-8"),
        })
        data = run_root(root)
        assert data.get("spec_entry") is None, data
        assert [(i["method"], i["path"]) for i in data["items"]] == [("GET", "/ping")], data
        assert data["source_files"] == ["app/main.py"], data


# ---------------------------------------- Go 路由组前缀合成（RFC-20261214-02 R7）

GO_GROUPS = '''\
package router

func New(r *gin.Engine) {
	g := r.Group("/api/v1")
	g.GET("/users", listUsers)
	g.POST("/users", createUser)
	v2 := g.Group("/v2")
	v2.GET("/users", listV2)
	r.GET("/health", health)
}
'''


def test_go_router_group_prefix_is_synthesised() -> None:
    """R7 正例：组内注册要合成完整路径，嵌套组逐层累加。

    变异 **M351a**（issue #86 附一 R7 逃逸案，D131 闭环）：让 `_go_group_prefixes`
    退回「不合成组前缀」（组内相对路径当完整路径发出）⇒ 本钉期望的四条完整路径
    变成 `/users`、`/v2/users` 等相对形态 ⇒ 红。这正是「产出非空但错、混过接线前置」
    的那类缺陷；还原后逐字节一致、复绿。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": GO_GROUPS})
        triples = sorted((i["method"], i["path"]) for i in run_backend(root)["items"])
        assert triples == [
            ("GET", "/api/v1/users"),
            ("GET", "/api/v1/v2/users"),
            ("GET", "/health"),
            ("POST", "/api/v1/users"),
        ], triples


def test_go_unresolvable_group_prefix_is_not_emitted() -> None:
    """R7 核心：前缀定不了 ⇒ 不产出 + 逐文件进 `api_coverage.skipped`（不得回退成相对路径）。"""
    src = '''package router

func New(r *gin.Engine) {
	dyn := r.Group(base)
	dyn.GET("/things", listThings)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        assert out["items"] == [], out["items"]
        cov = out["api_coverage"]
        assert cov["skipped_items"] == 1
        assert cov["skipped"][0]["file"] == "backend/router.go"
        assert "dyn" in cov["skipped"][0]["reason"]


def test_go_same_group_name_in_two_functions_keeps_both_prefixes() -> None:
    """R7 反例（评审 A-2 第一类）：同名组变量在两个函数里，不得互相覆盖。"""
    src = '''package router

func A(r *gin.Engine) {
	g := r.Group("/a")
	g.GET("/x", h)
}

func B(r *gin.Engine) {
	g := r.Group("/b")
	g.GET("/x", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        triples = sorted(i["path"] for i in run_backend(root)["items"])
        assert triples == ["/a/x", "/b/x"], triples


def test_go_receiver_field_is_never_synthesised() -> None:
    """R7 反例（评审 A-2 第二类）：`s.g.GET` 不得套用同函数局部 `g` 的前缀。"""
    src = '''package router

func A(s *S, r *gin.Engine) {
	g := r.Group("/b")
	s.g.GET("/x", h)
	g.GET("/y", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/b/y"], paths
        assert out["api_coverage"]["skipped_items"] == 1


def test_go_multiline_group_args_do_not_fall_back_to_relative_path() -> None:
    """R7 反例（评审 A-2 第三类）：`Group(` 参数跨行时不得把组内相对路径当完整路径发出。"""
    src = '''package router

func A(r *gin.Engine) {
	g := r.Group("/api",
		gin.Recovery())
	g.GET("/x", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        paths = [i["path"] for i in run_backend(root)["items"]]
        assert paths == ["/api/x"], paths


def test_go_cross_function_group_param_inherits_prefix() -> None:
    """残留③（2026-12-15）：`api := r.Group("/api/v1"); RegisterRoutes(api)` 的组参数
    必须继承调用点前缀；不继承就会产出 `/tasks` 这类半截路径（实测 129 条 0 条带前缀）。"""
    src = '''package router

func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	RegisterRoutes(api)
}

func RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/tasks", h)
	addon := g.Group("/addon")
	addon.GET("/query", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/api/v1/addon/query", "/api/v1/tasks"], paths
        assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def test_go_group_param_without_any_call_site_is_excluded_not_half_path() -> None:
    """issue #95：可证明零调用点的组参数注册函数 ⇒ 进 `api_coverage.excluded`，不进 `skipped`，
    且**不得**产出半截路径（含派生组 `addon := g.Group("/addon")` 一并排除，零半截泄漏）。
    """
    src = '''package router

func RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/tasks", h)
	addon := g.Group("/addon")
	addon.GET("/query", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        assert out["items"] == [], out["items"]
        cov = out["api_coverage"]
        assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
        assert cov["excluded_items"] == 2, cov
        assert len(cov["excluded"]) == 1, cov
        assert "RegisterRoutes" in cov["excluded"][0]["funcs"], cov


def test_go_group_param_with_unknowable_call_site_and_derived_group_stays_skipped() -> None:
    """B-6 消融守卫：有调用点但前缀不可知时，组参数及其派生组 `addon` 仍必须全进 `skipped`，
    不得因 #95 分档而降级或泄漏 `/addon/query`。
    """
    src = '''package router

func Setup(r *gin.Engine) {
	dyn := r.Group(base)
	RegisterRoutes(dyn)
}

func RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/tasks", h)
	addon := g.Group("/addon")
	addon.GET("/query", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        assert out["items"] == [], out["items"]
        cov = out["api_coverage"]
        assert cov["skipped_items"] == 2, cov
        reasons = cov["skipped"][0]["reason"]
        assert "g" in reasons and "addon" in reasons, reasons
        assert cov["excluded"] == [], cov


def test_go_shared_type_group_params_are_not_inherited() -> None:
    """评审 A-1：`func mount(parent, api *gin.RouterGroup)` 两名字共享一个类型，
    位置不可靠 ⇒ 一律不可知，**不得**用错位的实参前缀（实测曾产出 `/api/tasks`）。"""
    src = '''package router

func Setup(r *gin.Engine) {
	root := r.Group("/api")
	v2 := r.Group("/api/v2")
	mount(root, v2)
}

func mount(parent, api *gin.RouterGroup) {
	api.GET("/tasks", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        assert out["items"] == [], out["items"]
        assert out["api_coverage"]["skipped_items"] >= 1


def test_go_func_type_param_before_group_param_is_parsed() -> None:
    """评审 A-2：形参表含函数类型（`mw func(int) error`）时，组参数仍要认出来。

    用 `[^)]*` 取形参表会在首个 `)` 截断 ⇒ 组参数没认出 ⇒ 半截路径 `/things` 直发。
    """
    src = '''package router

func Register(mw func(int) error, g *gin.RouterGroup) {
	g.GET("/things", h)
}

func Caller(r *gin.Engine) {
	g := r.Group("/api")
	Register(nil, g)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        paths = [i["path"] for i in run_backend(root)["items"]]
        assert paths == ["/api/things"], paths


def test_go_string_literal_is_not_a_call_site() -> None:
    """评审 A-6：字符串里的 `f(api)` 不是调用点，不得凭空继承出 `/api/x`。"""
    src = '''package router

func X(r *gin.Engine) {
	api := r.Group("/api")
	_ = api
	msg := "remember: f(api) later"
	_ = msg
}

func f(g *gin.RouterGroup) {
	g.GET("/x", h)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
        assert out["items"] == [], out["items"]
        cov = out["api_coverage"]
        assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
        assert cov["excluded_items"] == 1, cov


def test_go_cross_file_package_group_prefix_inherits() -> None:
    """采纳方实测（2026-12-15 第二轮）：Go 最常见的「router.go 装配 + handler 分文件」
    布局必须能继承前缀。只扫单文件文本时，handler 文件里找不到同文件调用点 ⇒
    组参数一律不可知 ⇒ 整批进 skipped（实测 129 条里 128 条被 skipped）。"""
    files = {
        "backend/router.go": '''package router

func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	RegisterRoutes(api)
}
''',
        "backend/handler.go": '''package router

func RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/tasks", h)
	addon := g.Group("/addon")
	addon.GET("/query", h)
}
''',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out = run_backend(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/api/v1/addon/query", "/api/v1/tasks"], paths
        assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def _load_api_adapter():
    """进程内加载 `adapters/api.py`：给「量内部函数被调了几次」「直调内部函数」的用例用；
    端到端断言仍走 `run_backend` 子进程。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("atlas_api_adapter_probe", ADAPTER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _go_same_name_method_pack(n: int = 17) -> dict:
    """同包 n 个接收者类型各有一个**同名** `RegisterRoutes`，装配函数逐个调用（issue #94 缺陷 A）。

    接收者变量的来源轮换五种写法：取地址字面量 / 值字面量 / 本包构造函数 /
    带误差返回的本包构造函数 / 形参。
    """
    params: list[str] = []
    body: list[str] = []
    files: dict = {}
    for i in range(1, n + 1):
        var, typ = f"h{i:02d}", f"Handler{i:02d}"
        kind = i % 5
        ctor = {3: f"\nfunc New{typ}() *{typ} {{ return &{typ}{{}} }}\n",
                4: f"\nfunc New{typ}() (*{typ}, error) {{ return &{typ}{{}}, nil }}\n"}.get(kind, "")
        if kind == 0:
            params.append(f"{var} *{typ}")
        elif kind == 1:
            body.append(f"\t{var} := &{typ}{{}}")
        elif kind == 2:
            body.append(f"\t{var} := {typ}{{}}")
        elif kind == 3:
            body.append(f"\t{var} := New{typ}()")
        else:
            body.append(f"\t{var}, _ := New{typ}()")
        body.append(f"\t{var}.RegisterRoutes(api)")
        files[f"backend/handler_{i:02d}.go"] = (
            f"package router\n\ntype {typ} struct{{}}\n{ctor}\n"
            f"func (h *{typ}) RegisterRoutes(r *gin.RouterGroup) {{\n"
            f"\tr.GET(\"/items\", h.list)\n"
            f"\tsub := r.Group(\"/sub\")\n"
            f"\tsub.POST(\"/add\", h.add)\n"
            f"}}\n")
    files["backend/router.go"] = (
        "package router\n\n"
        f"func Setup({', '.join(['r *gin.Engine'] + params)}) *gin.Engine {{\n"
        "\tapi := r.Group(\"/api/v1\")\n" + "\n".join(body) + "\n\treturn r\n}\n")
    return files


def test_go_same_name_methods_on_many_receivers_all_inherit_prefix() -> None:
    """issue #94 缺陷 A：同包多个接收者类型各有一个同名 `RegisterRoutes` 时，每个方法体都要把
    自己的组参数认成组参数，并各自继承调用点的前缀。

    采纳方实测形态：17 个 handler 的同名方法，产出 121 条 / 0 条带 `/api/v1`——只有文本里
    第一个定义进了函数表，其余 16 个作用域不知道 `r` 是组参数，按空前缀合成了半截路径。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, _go_same_name_method_pack())
        out = run_backend(root)
    triples = sorted((i["method"], i["path"]) for i in out["items"])
    assert triples == sorted([("GET", "/api/v1/items"), ("POST", "/api/v1/sub/add")] * 17), triples
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def test_go_same_name_methods_inherit_their_own_call_site_prefix() -> None:
    """同名方法的调用点前缀各归各：归因必须落到「接收者类型 + 方法名」那一个定义上，
    不能按方法名一把撒给所有同名方法。"""
    files = {
        "backend/handler_user.go": '''package router

type UserHandler struct{}

func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/users", h.list)
}
''',
        "backend/handler_admin.go": '''package router

type AdminHandler struct{}

func (h *AdminHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/admins", h.list)
}
''',
        "backend/router.go": '''package router

func Setup(r *gin.Engine) {
	v1 := r.Group("/api/v1")
	v2 := r.Group("/api/v2")
	userHandler := &UserHandler{}
	userHandler.RegisterRoutes(v1)
	adminHandler := &AdminHandler{}
	adminHandler.RegisterRoutes(v2)
}
''',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out = run_backend(root)
    triples = sorted((i["method"], i["path"]) for i in out["items"])
    assert triples == [("GET", "/api/v1/users"), ("GET", "/api/v2/admins")], triples
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def test_go_plain_function_and_same_name_method_do_not_cross_attribute() -> None:
    """普通函数与方法在 Go 里不是一个名字空间：`RegisterRoutes(v1)` 只归普通函数，
    `x.RegisterRoutes(v2)` 只归 `x` 的类型上的方法，两者各继承各的调用点。"""
    src = '''package router

func RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/plain", h)
}

type XHandler struct{}

func (h *XHandler) RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/method", h)
}

func Setup(r *gin.Engine) {
	v1 := r.Group("/v1")
	v2 := r.Group("/v2")
	RegisterRoutes(v1)
	x := &XHandler{}
	x.RegisterRoutes(v2)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    paths = sorted(i["path"] for i in out["items"])
    assert paths == ["/v1/plain", "/v2/method"], paths
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def test_go_method_call_with_unreadable_receiver_type_is_not_guessed() -> None:
    """issue #94 缺陷 A 的另一半：接收者类型读不出（接口分派的 range 变量）⇒ 不猜。

    一个读不出类型的调用点可能落在**任何**同名方法上，所以同名定义一律不可知——
    既不得套别的调用点的前缀，也不得发半截路径，更不能让另一个挂载点无声消失。"""
    files = {
        "backend/handler_order.go": '''package router

type OrderHandler struct{}

func (h *OrderHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/orders", h.list)
}
''',
        "backend/handler_pay.go": '''package router

type PayHandler struct{}

func (h *PayHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/pays", h.list)
}
''',
        "backend/router.go": '''package router

type Registrar interface {
	RegisterRoutes(r *gin.RouterGroup)
}

func Setup(r *gin.Engine, registrars []Registrar) {
	api := r.Group("/api/v1")
	orderHandler := &OrderHandler{}
	orderHandler.RegisterRoutes(api)
	for _, h := range registrars {
		h.RegisterRoutes(api)
	}
}
''',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out = run_backend(root)
    assert out["items"] == [], out["items"]
    files_skipped = sorted(row["file"] for row in out["api_coverage"]["skipped"])
    assert files_skipped == ["backend/handler_order.go", "backend/handler_pay.go"], out["api_coverage"]


def test_go_func_type_param_with_comma_keeps_group_param_position() -> None:
    """形参里的函数类型自带逗号（`mw func(int, int) error`）时，组参数的段位置不能被括号内
    的逗号顶偏——形参位与实参位必须用同一把尺子量，否则组参数永远对不上实参、整条被 skipped。"""
    src = '''package router

func Register(mw func(int, int) error, g *gin.RouterGroup) {
	g.GET("/things", h)
}

func Caller(r *gin.Engine) {
	g := r.Group("/api")
	Register(nil, g)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    paths = [i["path"] for i in out["items"]]
    assert paths == ["/api/things"], paths
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def _go_generated_client(body_bytes: int) -> str:
    """生成代码风格的 client：大量「接收者方法 + 调用点」（生成的 SDK client 的形态），
    正文体积不小于 `body_bytes`。"""
    block = (
        "func (c *Client) Op{i:06d}(ctx context.Context, req *Req{i:06d}) (*Resp{i:06d}, error) {{\n"
        "\tresp := &Resp{{{i:06d}}}{{}}\n"
        "\tif err := c.call(ctx, req, resp); err != nil {{\n\t\treturn nil, err\n\t}}\n"
        "\treturn resp, nil\n}}\n")
    rows = -(-body_bytes // len(block.format(i=0)))
    return "".join(block.format(i=i) for i in range(rows))


def test_go_huge_file_is_excluded_from_package_evidence() -> None:
    """issue #94 缺陷 B：单个 MB 级文件（生成的 SDK client 是典型）不并入整包证据面，
    整包分析的成本不再由最大的那个文件决定；它里面的调用点不算数，它自己的注册点进 skipped。

    采纳方实测形态：同目录有一个 4MB 级生成文件，整包分析 15 秒跑不完、整次导出 7 分钟被人工终止。
    """
    mod = _load_api_adapter()
    files = _go_same_name_method_pack()
    files["backend/sdk_client.go"] = (
        "// Code generated by sdk-gen. DO NOT EDIT.\npackage router\n\ntype Client struct{}\n\n"
        + _go_generated_client(2 * mod._GO_PACKAGE_FILE_MAX_BYTES)
        + "\nfunc Decoy(r *gin.Engine) {\n\tother := r.Group(\"/decoy\")\n"
        "\th := &Handler01{}\n\th.RegisterRoutes(other)\n}\n\n"
        "func Boot(r *gin.Engine) {\n\tg := r.Group(\"/big\")\n\tg.GET(\"/x\", h)\n}\n")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out = run_backend(root, timeout=30)
    triples = sorted((i["method"], i["path"]) for i in out["items"])
    assert triples == sorted([("GET", "/api/v1/items"), ("POST", "/api/v1/sub/add")] * 17), triples
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["skipped"][0]["file"] == "backend/sdk_client.go", cov
    assert "路由组 g" in cov["skipped"][0]["reason"], cov


def test_go_package_analysis_runs_once_per_directory_and_only_where_routes_are() -> None:
    """issue #94 缺陷 B：整包前缀分析按目录只做一次——此前每个 `.go` 文件都重读整包、重算
    一遍（124 个文件的目录 = 整包分析 ×124）；目录里没有任何注册点时一次都不做。"""
    mod = _load_api_adapter()
    analysed: list[int] = []
    real = mod._go_group_prefixes
    mod._go_group_prefixes = lambda text: (analysed.append(len(text)), real(text))[1]
    files = _go_same_name_method_pack()
    files.update({
        "backend/sdk/client.go": "package router\n\nfunc (c *Client) Call() error { return nil }\n",
        "backend/sdk/dto.go": "package router\n\ntype DTO struct{}\n",
    })
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        got = [mod.extract_go_routes(root, f)[0]
               for f in sorted((root / "backend").rglob("*.go"))]
    paths = sorted(i["path"] for items in got for i in items)
    assert paths == sorted(["/api/v1/items", "/api/v1/sub/add"] * 17), paths
    assert len(analysed) == 1, analysed


def test_go_package_evidence_size_threshold_is_exclusive() -> None:
    """体积阈值的边界：恰好等于阈值的文件照常参与前缀分析，多一个字节就不参与。"""
    mod = _load_api_adapter()
    limit = mod._GO_PACKAGE_FILE_MAX_BYTES

    def sized(n: int) -> str:
        head = "package router\n\nvar pad = \""
        return head + "x" * (n - len(head) - 2) + "\"\n"

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/at_limit.go": sized(limit),
            "backend/over_limit.go": sized(limit + 1),
            "backend/router.go": "package router\n",
        })
        _parts, excluded = mod._go_package_sources(root, root / "backend" / "router.go")
    assert sorted(excluded) == ["backend/over_limit.go"], excluded


def test_go_receiver_reassigned_to_unreadable_is_not_guessed() -> None:
    """接收者变量先读得出类型、之后被赋了一个读不出的值 ⇒ 一律不猜。

    `u := &UserHandler{}` 再 `u = x.Pick()`，`u` 可能已经是别的 handler；沿用先前那个类型
    就会给调用点套上错的前缀，产出运行期根本不存在的完整路径——比漏报更糟。
    """
    src = '''package router

type UserHandler struct{}
type PayHandler struct{}
type Factory struct{}

func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }
func (h *PayHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/pays", h.list) }

func Setup(r *gin.Engine, x *Factory) {
	api := r.Group("/api/v1")
	u := &UserHandler{}
	u = x.Pick()
	u.RegisterRoutes(api)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    assert out["items"] == [], out["items"]
    assert out["api_coverage"]["skipped_items"] == 2, out["api_coverage"]


def test_go_unreadable_receiver_blocks_all_same_name_definitions() -> None:
    """一个读不出类型的调用点，足以让**所有**同名定义的组参数不可知。

    否则另一个读得出的调用点会把前缀单独定死，这个挂载点既不产出也不进 skipped——
    真实端点无声消失，且覆盖报告显示「无缺口」。
    """
    src = '''package router

type PayHandler struct{}

func (h *PayHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/pays", h.list) }

type Registrar interface{ RegisterRoutes(r *gin.RouterGroup) }

func Setup(r *gin.Engine, regs []Registrar) {
	api := r.Group("/api/v1")
	for _, reg := range regs { reg.RegisterRoutes(api) }
	admin := r.Group("/admin")
	pay := &PayHandler{}
	pay.RegisterRoutes(admin)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    assert out["items"] == [], out["items"]
    assert out["api_coverage"]["skipped_items"] == 1, out["api_coverage"]


def test_go_package_level_var_in_any_file_is_resolved() -> None:
    """包级 `var app = &App{}` 写在哪个文件都要认出来——证据面是整目录拼起来的，
    只扫拼包后第一个 `func` 之前，等于只有字母序第一个文件的包级变量可见。"""
    files = {
        "backend/a_handler.go": '''package router

type App struct{}

func (a *App) RegisterRoutes(r *gin.RouterGroup) { r.GET("/p", a.list) }
''',
        "backend/z_main.go": '''package router

var app = &App{}

func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	app.RegisterRoutes(api)
}
''',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out = run_backend(root)
    paths = sorted(i["path"] for i in out["items"])
    assert paths == ["/api/v1/p"], paths
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def _run_backend_proc(root: Path, app: str | None = "api") -> tuple[dict, subprocess.CompletedProcess]:
    """`app=None` ⇒ 不带 `--app`，走 apps[] 默认扫描面。"""
    out = root / f"out-{app or 'default'}.json"
    cmd = [sys.executable, str(ADAPTER), "--root", str(root)]
    cmd += ["--app", app] if app is not None else []
    p = subprocess.run(cmd + ["--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8")), p


def test_go_dead_register_routes_does_not_pollute_live_routes() -> None:
    """issue #95 核心场景：同包死 `RegisterRoutes` 与仅测试调用的 handler 进 `excluded`，
    不进 `skipped`，不产出半截路径，也不污染有效路由。
    """
    files = {
        "backend/router.go": '''package router

func Setup(r *gin.Engine) {
	r.GET("/health", healthCheck)
	api := r.Group("/api/v1")
	live := &LiveHandler{}
	live.RegisterRoutes(api)
}
''',
        "backend/live_handler.go": '''package router

type LiveHandler struct{}

func (h *LiveHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/users", h.list)
}
''',
        "backend/dead_handler.go": '''package router

type DeadHandler struct{}

func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/health", h.health)
	sub := r.Group("/dead")
	sub.GET("/item", h.item)
}
''',
        "backend/test_only_handler.go": '''package router

type TestOnlyHandler struct{}

func (h *TestOnlyHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.POST("/mock", h.mock)
}
''',
        "backend/test_only_handler_test.go": '''package router

import "testing"

func TestRoutes(t *testing.T) {
	h := &TestOnlyHandler{}
	h.RegisterRoutes(nil)
}
''',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out, proc = _run_backend_proc(root)
    paths = sorted(i["path"] for i in out["items"])
    assert paths == ["/api/v1/users", "/health"], paths
    cov = out["api_coverage"]
    assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
    assert cov["excluded_items"] == 3, cov
    excluded_files = sorted(row["file"] for row in cov["excluded"])
    assert excluded_files == ["backend/dead_handler.go", "backend/test_only_handler.go"], cov
    assert "按契约排除" in proc.stderr, proc.stderr


def test_go_dotted_and_expression_receiver_call_stays_skipped() -> None:
    """B1 守卫：点分/链式/表达式接收者调用（如 `s.h.RegisterRoutes(api)`、`NewH().RegisterRoutes(api)`）
    绝对不得被误判为零调用点进 `excluded`，必须留在 `skipped`。
    """
    files = {
        "backend/handler.go": '''package router

type UserHandler struct{}
type OrderHandler struct{}

func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }
func (h *OrderHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/orders", h.list) }
func NewOrderHandler() *OrderHandler { return &OrderHandler{} }
''',
        "backend/router.go": '''package router

type Server struct { userHandler *UserHandler }

func Setup(r *gin.Engine, s *Server) {
	api := r.Group("/api/v1")
	s.userHandler.RegisterRoutes(api)
	NewOrderHandler().RegisterRoutes(api)
}
''',
    }
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, files)
        out = run_backend(root)
    assert out["items"] == [], out["items"]
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 2, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_embedded_struct_receiver_call_stays_skipped() -> None:
    """F-01 守卫：结构体嵌入 `type Server struct { *UserHandler }` 下 `s.RegisterRoutes(api)`，
    `recv_type` 解析为 `Server` 但 `group_defs` 无 `(Server, RegisterRoutes)` ⇒ 必须留 `skipped`。
    """
    src = '''package router

type UserHandler struct{}
func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }

type Server struct { *UserHandler }

func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	s := &Server{}
	s.RegisterRoutes(api)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    assert out["items"] == [], out["items"]
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_func_value_and_pkg_init_ref_stays_skipped() -> None:
    """B2 + F-02 守卫：函数/方法值传递（`mount(h.RegisterRoutes)`）以及首个 `^func` 之前的
    包级 `var` 初始化引用（`var _ = mount(RegisterRoutes)`），均不得误归 `excluded`。
    """
    src_pkg_init = '''package router

var _ = mount(RegisterRoutes)

func RegisterRoutes(g *gin.RouterGroup) { g.GET("/init", h) }
'''
    src_method_val = '''package router

type ItemHandler struct{}
func (h *ItemHandler) RegisterRoutes(g *gin.RouterGroup) { g.GET("/items", h.list) }

func Setup() {
	h := &ItemHandler{}
	mount(h.RegisterRoutes)
}
'''
    for label, src in (("pkg_init", src_pkg_init), ("method_val", src_method_val)):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_backend(root, {"backend/router.go": src})
            out = run_backend(root)
            assert out["items"] == [], (label, out["items"])
            cov = out["api_coverage"]
            assert cov["skipped_items"] == 1, (label, cov)
            assert cov["excluded"] == [] and cov["excluded_items"] == 0, (label, cov)


def test_go_interface_decl_does_not_falsely_trigger_call_site() -> None:
    """接口声明 `type Registrar interface { RegisterRoutes(...) }` 不是调用点，
    不得把未被实现的死方法误判为「有调用点进 skipped」。
    """
    src = '''package router

type Registrar interface {
	RegisterRoutes(r *gin.RouterGroup)
}

type DeadHandler struct{}
func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/dead", h.list) }
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    assert out["items"] == [], out["items"]
    cov = out["api_coverage"]
    assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
    assert cov["excluded_items"] == 1, cov


def test_go_occluded_huge_or_unreadable_sibling_keeps_uncalled_in_skipped() -> None:
    """B3 + F-06 守卫：同目录存在 >1 MiB 或不可读（非 UTF-8）兄弟 `.go` 文件时，
    同包零匹配定义无法证明无调用点，必须保守留在 `skipped`。
    """
    mod = _load_api_adapter()
    handler_src = '''package router

type DeadHandler struct{}
func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/maybe", h.list) }
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/handler.go": handler_src,
            "backend/sdk_gen.go": (
                "package router\n\ntype Client struct{}\n\n"
                + _go_generated_client(2 * mod._GO_PACKAGE_FILE_MAX_BYTES)
            ),
        })
        out = run_backend(root, timeout=30)
        assert out["api_coverage"]["skipped_items"] == 1, out["api_coverage"]
        assert out["api_coverage"]["excluded"] == [], out["api_coverage"]

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_backend(root, {"backend/handler.go": handler_src})
            (root / "backend" / "broken.go").write_bytes(b"\xff\xfe\x00invalid utf-8 \xc3\x28\n")
            out = run_backend(root)
            assert out["api_coverage"]["skipped_items"] == 2, out["api_coverage"]
            skipped_files = {row["file"] for row in out["api_coverage"]["skipped"]}
            assert skipped_files == {"backend/handler.go", "backend/broken.go"}, out["api_coverage"]
            assert out["api_coverage"]["excluded"] == [], out["api_coverage"]


def test_go_cross_package_call_and_di_stays_skipped() -> None:
    """B4 + F-04 + F-07 守卫：跨包调用、跨文件同包装配（wire + mount）、三包 DI、
    以及跨 `--app` 边界调用均必须留 `skipped`；不导入该包的无关同仓调用不得误阻断真死方法。
    """
    # 1) 直接跨包 + 2) 同外包拆分 import 与调用（wire.go + mount.go）
    for extra in (
        {"backend/router/router.go": '''package router

import "demo/backend/handler"

func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	uh := &handler.UserHandler{}
	uh.RegisterRoutes(api)
}
'''},
        {
            "backend/server/wire.go": '''package server

import "demo/backend/handler"

func NewReg() interface{} { return &handler.UserHandler{} }
''',
            "backend/server/mount.go": '''package server

type Reg interface { RegisterRoutes(r *gin.RouterGroup) }
func Mount(r *gin.Engine, reg Reg) {
	api := r.Group("/api/v1")
	reg.RegisterRoutes(api)
}
''',
        },
        # 3) 三包 DI：app/ 导入 handler/，router/ 通过接口调用 RegisterRoutes
        {
            "backend/app/di.go": '''package app

import "demo/backend/handler"

func Provide() interface{} { return &handler.UserHandler{} }
''',
            "backend/router/router.go": '''package router

type Reg interface { RegisterRoutes(r *gin.RouterGroup) }
func Setup(r *gin.Engine, reg Reg) {
	api := r.Group("/api/v1")
	reg.RegisterRoutes(api)
}
''',
        },
    ):
        files = {
            "backend/handler/user.go": '''package handler

type UserHandler struct{}
func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }
''',
            **extra,
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_backend(root, files)
            out = run_backend(root)
            assert out["api_coverage"]["skipped_items"] == 1, (extra, out["api_coverage"])
            assert out["api_coverage"]["excluded"] == [], (extra, out["api_coverage"])

    # 4) 跨 --app 边界：--app svc_a 不得收窄掉 svc_b 对 svc_a 的跨包导入调用
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: 夹具\napps:\n"
            "  - name: svc_a\n    path: svc_a\n    kind: backend\n    role: api\n    stack: go\n"
            "  - name: svc_b\n    path: svc_b\n    kind: backend\n    role: api\n    stack: go\n",
            encoding="utf-8",
        )
        mk_plain(root, {
            "svc_a/handler/user.go": '''package handler

type UserHandler struct{}
func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }
''',
            "svc_b/router/router.go": '''package router

import "demo/svc_a/handler"

func Setup(r *gin.Engine) {
	uh := &handler.UserHandler{}
	uh.RegisterRoutes(r.Group("/api"))
}
''',
        })
        out, _ = _run_backend_proc(root, app="svc_a")
        assert out["api_coverage"]["skipped_items"] == 1, out["api_coverage"]
        assert out["api_coverage"]["excluded"] == [], out["api_coverage"]

    # 5) 负对照：pkg_a 有无人导入的死方法，pkg_b 被 router 导入并调同名 RegisterRoutes ⇒ pkg_a 进 excluded
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/dead_pkg/dead.go": '''package dead_pkg

type DeadHandler struct{}
func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/dead", h.list) }
''',
            "backend/live_pkg/live.go": '''package live_pkg

type LiveHandler struct{}
func (h *LiveHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/live", h.list) }
''',
            "backend/router/router.go": '''package router

import "demo/backend/live_pkg"

func Setup(r *gin.Engine) {
	lh := &live_pkg.LiveHandler{}
	lh.RegisterRoutes(r.Group("/api"))
}
''',
        })
        out = run_backend(root)
        skipped_files = [row["file"] for row in out["api_coverage"]["skipped"]]
        excluded_files = [row["file"] for row in out["api_coverage"]["excluded"]]
        assert "backend/dead_pkg/dead.go" in excluded_files, out["api_coverage"]
        assert "backend/dead_pkg/dead.go" not in skipped_files, out["api_coverage"]
        assert "backend/live_pkg/live.go" in skipped_files, out["api_coverage"]


def test_go_scope_mixed_excluded_and_unknown_prefers_skipped() -> None:
    """F-03 / R2 / REV-95-01 守卫：无论先后顺序，同一变量混用排除来源与非排除来源
    （含已知字面量或动态组）⇒ `unknown`（`skipped`）优先级严格高于 `excluded`。
    """
    src_dead_then_dyn = '''package router

func Dead(g *gin.RouterGroup, r *gin.Engine) {
	g.GET("/dead", h)
	sub := g.Group("/a")
	sub = r.Group(dyn)
	sub.GET("/mixed", h)
}
'''
    src_dead_then_live = '''package router

func Dead(g *gin.RouterGroup, r *gin.Engine) {
	g.GET("/dead", h)
	sub := g.Group("/a")
	sub = r.Group("/b")
	sub.GET("/mixed", h)
}
'''
    src_live_then_dead = '''package router

func Dead(g *gin.RouterGroup, r *gin.Engine) {
	g.GET("/dead", h)
	sub := r.Group("/b")
	sub = g.Group("/a")
	sub.GET("/mixed", h)
}
'''
    for label, src in (
        ("dead_then_dyn", src_dead_then_dyn),
        ("dead_then_live", src_dead_then_live),
        ("live_then_dead", src_live_then_dead),
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_backend(root, {"backend/router.go": src})
            out = run_backend(root)
        assert out["items"] == [], (label, out["items"])
        cov = out["api_coverage"]
        assert cov["excluded_items"] == 1, (label, cov)
        assert cov["skipped_items"] == 1, (label, cov)
        assert "sub" in cov["skipped"][0]["reason"], (label, cov)


def test_go_rune_literal_quotes_do_not_blank_live_calls() -> None:
    """评审 R1 守卫：Go 单引号 rune 字面量（`'"'` / `` '`' `` / `'\\''`）不得触发
    字符串抹空，导致后续在线 `uh.RegisterRoutes(api)` 被抹成零调用点而误归 `excluded`。
    """
    src = '''package router

type UserHandler struct{}
func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }

func helper(ch byte) bool {
	return ch == '"' || ch == '`' || ch == '\\''
}

func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	uh := &UserHandler{}
	uh.RegisterRoutes(api)
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    assert [i["path"] for i in out["items"]] == ["/api/v1/users"], out["items"]
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]
    assert out["api_coverage"]["excluded"] == [], out["api_coverage"]


def test_go_huge_utf8_comment_and_three_pkg_huge_di_router() -> None:
    """REV-95-02 + REV-95-03 守卫：
    1) 外包 >1 MiB 文件前 16KB 边界恰好落入合法多字节中文注释时，不得触发伪 `UnicodeDecodeError`
       把无关包死方法退回 `skipped`；
    2) 三包 DI（`app/` 导入 `handler/`、`router/` 为 >1 MiB 大文件且超过 16KB 处才调用接口）
       时，`handler/` 不得误进 `excluded`。
    """
    mod = _load_api_adapter()
    # 1) 构造 16K 边界落入中文注释的大文件（不导入 dead_pkg）
    pad_prefix = "package sdk\n\n// "
    # 约 5500 个中文字符覆盖 ~16500 字节，保证第 16384 字节在中文字符内部
    cn_comment = pad_prefix + ("中" * 6000) + "\n\nfunc Big() {}\n"
    huge_unrelated = cn_comment + _go_generated_client(2 * mod._GO_PACKAGE_FILE_MAX_BYTES)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/dead_pkg/dead.go": '''package dead_pkg

type DeadHandler struct{}
func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/dead", h.list) }
''',
            "backend/sdk/client.go": huge_unrelated,
        })
        out = run_backend(root, timeout=30)
    assert [r["file"] for r in out["api_coverage"]["excluded"]] == ["backend/dead_pkg/dead.go"], out["api_coverage"]
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]

    # 2) 三包 DI 且 router/ 为 >1 MiB 文件（前 16KB 含 import + func，后半段才有接口调用）
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/handler/user.go": '''package handler

type UserHandler struct{}
func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }
''',
            "backend/app/di.go": '''package app

import "demo/backend/handler"

func Provide() interface{} { return &handler.UserHandler{} }
''',
            "backend/router/big_router.go": (
                "package router\n\nimport \"fmt\"\n\nfunc noop() { _ = fmt.Sprint(1) }\n\n"
                + _go_generated_client(2 * mod._GO_PACKAGE_FILE_MAX_BYTES)
                + "\ntype Reg interface { RegisterRoutes(r *gin.RouterGroup) }\n"
                "func Mount(r *gin.Engine, reg Reg) { reg.RegisterRoutes(r.Group(\"/api\")) }\n"
            ),
        })
        out = run_backend(root, timeout=30)
    assert out["api_coverage"]["skipped_items"] == 1, out["api_coverage"]
    assert out["api_coverage"]["excluded"] == [], out["api_coverage"]


def test_go_package_cache_is_isolated_by_root() -> None:
    """评审 R3 / REV-95-05 守卫：同进程以不同 `root`（如子目录 vs 仓根）调 `extract_go_routes`
    不得串用 `_GO_PACKAGE_CACHE` 导致 `excluded` 相对路径错配。
    """
    mod = _load_api_adapter()
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        sub_root = repo / "sub"
        handler = sub_root / "pkg" / "handler.go"
        handler.parent.mkdir(parents=True, exist_ok=True)
        handler.write_text(
            "package pkg\n\ntype H struct{}\n"
            "func (h *H) RegisterRoutes(r *gin.RouterGroup) { r.GET(\"/x\", h.list) }\n",
            encoding="utf-8",
        )
        # 1) 以 sub_root 调用
        _items1, cov1 = mod.extract_go_routes(sub_root, handler)
        assert cov1["excluded"][0]["file"] == "pkg/handler.go", cov1
        # 2) 同进程以 repo 调用，外部包 repo/caller/main.go 导入 pkg 并调用
        caller = repo / "caller" / "main.go"
        caller.parent.mkdir(parents=True, exist_ok=True)
        caller.write_text(
            "package caller\n\nimport \"demo/sub/pkg\"\n\n"
            "func Boot(r *gin.Engine) { (&pkg.H{}).RegisterRoutes(r.Group(\"/api\")) }\n",
            encoding="utf-8",
        )
        _items2, cov2 = mod.extract_go_routes(repo, handler)
        assert cov2["skipped_items"] == 1, cov2
        assert cov2["skipped"][0]["file"] == "sub/pkg/handler.go", cov2
        assert cov2["excluded"] == [], cov2


def test_go_cross_package_replace_module_stays_skipped() -> None:
    """复审 Critical-1 守卫：多 module + `replace` 布局（module path 尾段与本地目录名/包名
    都不一致）下，跨包导入调用点必须被识别，在线路由不得被误归 `excluded`。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/shared/go.mod": "module example.com/corelib\n\ngo 1.22\n",
            "backend/shared/handler.go": '''package handler

type RouterGroup struct{}

func (g *RouterGroup) GET(path string, h func()) {}

type DeadHandler struct{}

func (h *DeadHandler) RegisterRoutes(r *RouterGroup) { r.GET("/dead", func() {}) }
''',
            "backend/app/go.mod": (
                "module example.com/app\n\ngo 1.22\n\n"
                "require example.com/corelib v0.0.0\n\n"
                "replace example.com/corelib => ../shared\n"
            ),
            "backend/app/cmd/main.go": '''package main

import "example.com/corelib"

func main() {
	h := &handler.DeadHandler{}
	h.RegisterRoutes(&handler.RouterGroup{})
}
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_unrelated_huge_file_with_imported_pkg_stays_skipped() -> None:
    """复审 Major-2 口径钉：本包已被外包导入时，任一外部 >1 MiB 文件都可能藏着经接口
    分派的调用（即使其头部未导入本包）⇒ 导出候选保守留 `skipped`（与 RFC §2.1 B4.2 一致）。
    """
    mod = _load_api_adapter()
    huge = "package sdk\n\nimport \"fmt\"\n\nfunc Noop() { _ = fmt.Sprint(1) }\n\n" + (
        _go_generated_client(2 * mod._GO_PACKAGE_FILE_MAX_BYTES))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/handler/dead.go": '''package handler

type DeadHandler struct{}
func (h *DeadHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/dead", h.list) }
''',
            "backend/router/router.go": '''package router

import "demo/backend/handler"

func Setup(r *gin.Engine) {
	h := &handler.DeadHandler{}
	h.RegisterRoutes(r.Group("/api"))
}
''',
            "backend/sdk/client.go": huge,
        })
        out = run_backend(root, timeout=30)
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_other_repo_huge_file_does_not_revoke_excluded() -> None:
    """issue #96 守卫：多仓工作区（solution 根下并置多个独立仓 / module）里，别的仓的
    >1 MiB 生成文件与尾段同名的包导入不得撤销本仓零调用点方法的 `excluded`——B4 的跨包
    保守只在该包的构建单元内成立；`--app` 显式限定与 apps[] 默认扫描面两种调法都如此。
    """
    mod = _load_api_adapter()
    huge = "package sdk\n\nimport \"fmt\"\n\nfunc Noop() { _ = fmt.Sprint(1) }\n\n" + (
        _go_generated_client(mod._GO_PACKAGE_FILE_MAX_BYTES + 65536))
    for has_go_mod in (True, False):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(
                "product: 夹具\napps:\n"
                "  - name: repo_a\n    path: repo_a\n    kind: backend\n    role: api\n    stack: go\n"
                "  - name: repo_b\n    path: repo_b\n    kind: backend\n    role: api\n    stack: go\n",
                encoding="utf-8",
            )
            # 独立仓标记：各带自己的 module 声明，或各带自己的 .git
            if has_go_mod:
                mk_plain(root, {"repo_a/go.mod": "module example.com/repo_a\n\ngo 1.22\n",
                                "repo_b/go.mod": "module example.com/repo_b\n\ngo 1.22\n"})
            else:
                mk_plain(root, {"repo_a/.git/HEAD": "ref: refs/heads/main\n",
                                "repo_b/.git/HEAD": "ref: refs/heads/main\n"})
            mk_plain(root, {
                "repo_a/internal/handler/health.go": '''package handler

type HealthHandler struct{}

func (h *HealthHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/health", h.check)
}
''',
                "repo_a/internal/handler/task.go": '''package handler

type TaskReportHandler struct{}

func (h *TaskReportHandler) RegisterRoutes(r *gin.RouterGroup) {
	r.GET("/tasks", h.list)
}
''',
                # 仓 B：导入自己的同名 handler 包（尾段撞名）+ MB 级生成文件
                "repo_b/internal/server/router.go": '''package server

import "example.com/repo_b/internal/handler"

func Wire(h *handler.Handler) {}
''',
                "repo_b/api/gen_client.go": huge,
            })
            for app in ("repo_a", None):
                out, _proc = _run_backend_proc(root, app=app)
                cov = out["api_coverage"]
                assert cov["skipped"] == [] and cov["skipped_items"] == 0, (has_go_mod, app, cov)
                assert cov["excluded_items"] == 2, (has_go_mod, app, cov)
                assert sorted(row["file"] for row in cov["excluded"]) == [
                    "repo_a/internal/handler/health.go", "repo_a/internal/handler/task.go"], cov
                assert out["items"] == [], out["items"]


def test_go_work_linked_sibling_module_call_stays_skipped() -> None:
    """B4 构建单元守卫：同一 `go.work` 内的兄弟 module 互相可导入，其跨包调用仍须识别——
    证据面按 `go.work` 的 `use` 成员并入构建单元，不因 module 边界收窄而把在线路由误判成 `excluded`。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/go.work": "go 1.22\n\nuse (\n\t./svc_a\n\t./svc_b\n)\n",
            "backend/svc_a/go.mod": "module example.com/svc_a\n\ngo 1.22\n",
            "backend/svc_b/go.mod": "module example.com/svc_b\n\ngo 1.22\n",
            "backend/svc_a/handler/user.go": '''package handler

type UserHandler struct{}
func (h *UserHandler) RegisterRoutes(r *gin.RouterGroup) { r.GET("/users", h.list) }
''',
            "backend/svc_b/router/router.go": '''package router

import "example.com/svc_a/handler"

func Setup(r *gin.Engine) {
	uh := &handler.UserHandler{}
	uh.RegisterRoutes(r.Group("/api"))
}
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_outer_module_replace_into_nested_module_call_stays_skipped() -> None:
    """B4 构建单元守卫（linkage 方向）：外层 module 经本地 `replace` 指进嵌套 module 时，外层
    调用方属于嵌套 module 的构建单元，其调用仍须识别。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/go.mod": (
                "module example.com/app\n\ngo 1.22\n\n"
                "replace example.com/app/examples => ./examples\n"
            ),
            "backend/examples/go.mod": "module example.com/app/examples\n\ngo 1.22\n",
            "backend/examples/handler/h.go": '''package handler

type H struct{}

func (h *H) RegisterRoutes(r *gin.RouterGroup) { r.GET("/live", h.live) }
''',
            "backend/cmd/main.go": '''package main

import "example.com/app/examples/handler"

func main() {
	h := &handler.H{}
	h.RegisterRoutes(nil)
}
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_build_unit_boundary() -> None:
    """B4 证据面 = 构建单元（直测边界规则）：有 `go.mod` ⇒ 本 module 根 + 经本地 `replace` /
    `go.work` 可到达它的 module 根（`require` 不算 linkage）；无 `go.mod` ⇒ 最近 git 仓根；
    仓根也没有 ⇒ 整个 `--root`。
    """
    mod = _load_api_adapter()

    def unit(root: Path, rel: str) -> list[str]:
        return sorted(p.relative_to(root).as_posix() for p in mod._go_build_unit(root, root / rel))

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_plain(root, {
            # tool 经本地 replace 指进 svc；other 只有 require；svc 内嵌 examples module
            "svc/go.mod": "module example.com/svc\n\ngo 1.22\n",
            "svc/examples/go.mod": "module example.com/svc/examples\n\ngo 1.22\n",
            "tool/go.mod": "module example.com/tool\n\ngo 1.22\n\nreplace example.com/svc => ../svc\n",
            "other/go.mod": "module example.com/other\n\ngo 1.22\n\nrequire example.com/svc v0.0.0\n",
            "plain/web/a.go": "package web\n",
            "plain/.git/HEAD": "ref: refs/heads/main\n",
            "solo/pkg/a.go": "package pkg\n",
        })
        assert unit(root, "svc/internal/handler") == ["svc", "tool"]
        assert unit(root, "tool/cmd") == ["tool"]
        assert unit(root, "other/api") == ["other"]
        # replace 目标是本 module 的祖先 ⇒ 调用方保守并入
        assert unit(root, "svc/examples/demo") == ["svc/examples", "tool"]
        assert unit(root, "plain/web") == ["plain"]
        assert unit(root, "solo/pkg") == ["."]
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_plain(root, {
            "go.work": "go 1.22\n\nuse ./a\n\nuse (\n\t./b\n)\n",
            "a/go.mod": "module example.com/a\n\ngo 1.22\n",
            "b/go.mod": "module example.com/b\n\ngo 1.22\n",
            "c/go.mod": "module example.com/c\n\ngo 1.22\n",
        })
        assert unit(root, "a/x") == ["a", "b"]
        assert unit(root, "b/x") == ["a", "b"]
        assert unit(root, "c/x") == ["c"]


def test_go_marker_comment_filename_matching_fn_does_not_trigger_ref() -> None:
    """复审 Minor-4 守卫：包证据面文件分隔行（文件名）与函数名同名时，不得被 B2 值引用
    扫描误当函数值引用（否则死函数会从 `excluded` 退回 `skipped`）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/RegisterRoutes.go": '''package backend

func RegisterRoutes(g *gin.RouterGroup) { g.GET("/dead", h.list) }
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["excluded_items"] == 1, cov
    assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov


def test_go_unreadable_file_is_recorded_as_coverage_gap() -> None:
    """复审 Major-3 守卫：读不出的 Go 源文件是工具缺口，必须记 `skipped[]`（不得静默丢路由）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {})
        bad = root / "backend" / "broken.go"
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_bytes(b"package backend\nfunc Setup(r *gin.Engine) { r.GET(\"/live\", h) }\n\xff\xfe\xc3\x28\n")
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["skipped"], cov
    assert any("broken.go" in row["file"] for row in cov["skipped"]), cov


def test_go_shared_params_zero_call_site_are_excluded() -> None:
    """复审 Minor-5 守卫：零调用点函数里共享类型的组参数（位置不可靠只在有调用点时才有意义）
    随其他组参数一并进 `excluded`，不再卡 `skipped`。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/handler.go": '''package backend

func RegisterRoutes(parent, api *gin.RouterGroup) {
	parent.GET("/p", h.p)
	api.GET("/a", h.a)
}
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
    assert cov["excluded_items"] == 2, cov


def test_go_dead_alias_of_excluded_group_param_is_excluded() -> None:
    """复审 F-01 最小版守卫：死函数内 `alias := g` 的纯别名沿用排除归属，不泄漏完整路径。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/handler.go": '''package backend

func (h *DeadHandler) RegisterRoutes(g *gin.RouterGroup) {
	alias := g
	alias.GET("/aliased", h.x)
	g.GET("/direct", h.y)
}
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert out["items"] == [], out["items"]
    assert cov["excluded_items"] == 2, cov
    assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov


def test_go_rune_literal_does_not_break_balanced_paren() -> None:
    """复审 Minor-5 守卫：调用实参含 rune 字面量引号（`mount('"', api)`）时，rune 内容抹空
    后配对扫描仍能找到右括号，在线调用不得被误降为 `skipped`。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/router.go": '''package backend

func Setup(r *gin.Engine) {
	api := r.Group("/api")
	mount('"', api)
}

func mount(ch rune, g *gin.RouterGroup) {
	g.GET("/users", h.list)
}
''',
        })
        out = run_backend(root)
    assert [i["path"] for i in out["items"]] == ["/api/users"], out["items"]
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def test_go_replace_redirect_elsewhere_still_stays_skipped() -> None:
    """增量复审 F-01 守卫：仓内其他 module 的 replace 把同一导入路径指到别处时，
    `_import_matches_pkg` 不得因「精确解析不相等」就短路回退——尾段命中仍须保守留 `skipped`。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/legacy/go.mod": (
                "module example.com/legacy\n\ngo 1.22\n\n"
                "replace example.com/core => ../../third_party/core\n"
            ),
            "backend/app/go.mod": "module example.com/app\n\ngo 1.22\n",
            "backend/app/main.go": '''package main

import "example.com/core/handler"

func main() {
	h := &handler.H{}
	h.RegisterRoutes(nil)
}
''',
            "backend/core/handler/h.go": '''package handler

type H struct{}

func (h *H) RegisterRoutes(r *gin.RouterGroup) { r.GET("/live", h.live) }
''',
        })
        out = run_backend(root)
    cov = out["api_coverage"]
    assert cov["skipped_items"] == 1, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov
    assert out["items"] == [], out["items"]


def test_go_local_group_alias_keeps_prefix() -> None:
    """增量复审 F-03 守卫：本地组变量纯别名 `v1 := api` 必须继承前缀，不得产出半截路径。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/router.go": '''package router

func Setup(r *gin.Engine) {
	api := r.Group("/api")
	v1 := api
	v1.GET("/users", h)
}
''',
        })
        out = run_backend(root)
    assert [i["path"] for i in out["items"]] == ["/api/users"], out["items"]
    assert out["api_coverage"]["skipped"] == [], out["api_coverage"]


def test_go_raw_string_fake_alias_does_not_change_prefix() -> None:
    """增量复审 F-05 守卫：raw string 内的 `api := g` 不是源码，不得伪造/污染真实组前缀。"""
    mod = _load_api_adapter()
    text = (
        "func f() {\n"
        "  api := r.Group(\"/real\")\n"
        "  _ = `\napi := g\n`\n"
        "  api.GET(\"/p\", h)\n"
        "}\n"
    )
    known, unknown, _excluded = mod._derive_scope(
        text, 0, len(text), {"g": "/seed"}, {"g"})
    assert known.get("api") == "/real", (known, unknown)
    assert "api" not in unknown, (known, unknown)


def test_go_mod_replace_local_path_classification_cross_platform() -> None:
    """增量复审 E-03 守卫：Windows 盘符 / UNC 本地 replace 路径必须按本地路径分类。"""
    mod = _load_api_adapter()
    for local in ("./shared", "../shared", "/abs/shared", "C:/work/shared", "C:\\work\\shared",
                  "\\\\server\\share\\shared"):
        assert mod._go_mod_replace_is_local(local), local
    for remote in ("example.com/corelib", "example.com/corelib/v2"):
        assert not mod._go_mod_replace_is_local(remote), remote


def test_go_group_root_empty_path_routes_and_non_group_exclusion() -> None:
    """组根空路径 `""` 注册必须产出组前缀本身，同时继续排除非路由组接收者的 `""` 调用。"""
    src = '''package router

type Handler struct{}

func RegisterItems(g *gin.RouterGroup, h *Handler) {
	g.GET("", h.List)
	g.POST("", h.Create)
}

func Setup(r *gin.Engine, h *Handler) {
	r.GET("", h.Index)
	x := r.Group("/x")
	x.GET("", h.XList)
	x.POST("", h.XCreate)

	api := r.Group("/api/v1")
	orders := api.Group("/orders")
	orders.GET("", h.ListOrders)
	orders.GET("/:id", h.GetOrder)

	rootGrp := r.Group("")
	rootGrp.GET("", h.Root)

	alias := api
	alias.DELETE("", h.Purge)

	items := api.Group("/items")
	RegisterItems(items, h)

	_ = q.Get("delay_ms")
	_ = q.Get("")
	_ = headers.Get("")
	_ = req.Header.Get("")
	_ = cache.GET("")
}
'''
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {"backend/router.go": src})
        out = run_backend(root)
    triples = sorted((i["method"], i["path"]) for i in out["items"])
    assert triples == [
        ("DELETE", "/api/v1"),
        ("GET", "/"),
        ("GET", "/"),
        ("GET", "/api/v1/items"),
        ("GET", "/api/v1/orders"),
        ("GET", "/api/v1/orders/:id"),
        ("GET", "/x"),
        ("POST", "/api/v1/items"),
        ("POST", "/x"),
    ], triples
    cov = out["api_coverage"]
    assert cov["skipped"] == [] and cov["skipped_items"] == 0, cov
    assert cov["excluded"] == [] and cov["excluded_items"] == 0, cov


def test_go_group_root_empty_path_dead_unknowable_and_huge_file() -> None:
    """组根空路径 `""` 沿用既有死方法排除与不可知/超限 skipped 规则，且超限文件中的 `q.Get(\"\")` 不误入 skipped。"""
    mod = _load_api_adapter()
    # 1) 零调用点死方法归 excluded，不产半截路由、不进 skipped
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/dead.go": '''package router

type DeadHandler struct{}
func (h *DeadHandler) RegisterRoutes(g *gin.RouterGroup) {
	g.GET("", h.list)
	g.POST("", h.create)
}
''',
        })
        out_dead = run_backend(root)
    assert out_dead["items"] == [], out_dead["items"]
    assert out_dead["api_coverage"]["excluded_items"] == 2, out_dead["api_coverage"]
    assert out_dead["api_coverage"]["skipped_items"] == 0, out_dead["api_coverage"]

    # 2) 不可知调用点（接口分派 / 字段接收者）进 skipped
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_backend(root, {
            "backend/unk.go": '''package router

type Reg interface { RegisterRoutes(g *gin.RouterGroup) }
type S struct { g *gin.RouterGroup }

func Mount(r *gin.Engine, reg Reg, s *S) {
	reg.RegisterRoutes(r.Group("/dyn"))
	s.g = r.Group("/field")
	s.g.GET("", h.fieldRoot)
}

type H struct{}
func (h *H) RegisterRoutes(g *gin.RouterGroup) { g.GET("", h.list) }
''',
        })
        out_unk = run_backend(root)
    assert out_unk["items"] == [], out_unk["items"]
    assert out_unk["api_coverage"]["skipped_items"] == 2, out_unk["api_coverage"]

    # 3) 超限文件内的组根进 skipped，但非组接收者 `q.Get("")` 不误入 skipped
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        big = (
            "package router\n\n"
            + _go_generated_client(mod._GO_PACKAGE_FILE_MAX_BYTES + 1024)
            + '\nfunc Boot(r *gin.Engine) {\n\tg := r.Group("/big")\n\tg.GET("", h)\n\t_ = q.Get("")\n}\n'
        )
        mk_backend(root, {"backend/big.go": big})
        out_big = run_backend(root, timeout=30)
    assert out_big["items"] == [], out_big["items"]
    assert out_big["api_coverage"]["skipped_items"] == 1, out_big["api_coverage"]
    assert '路由组 g' in out_big["api_coverage"]["skipped"][0]["reason"], out_big["api_coverage"]


def test_runtime_schema_honors_custom_disabled_and_dynamic_urls(tmp_path) -> None:
    source = ("from fastapi import APIRouter, FastAPI as App\n"
              "app = App(openapi_url={})\nrouter = APIRouter()\n"
              "@app.get('/orders')\ndef orders(): return []\n")
    mk_plain(tmp_path, {"main.py": source.format("'/api/schema.json'")})
    assert run_root(tmp_path)["spec_entry"] == "/api/schema.json"
    for value in ("None", "settings.schema_url"):
        (tmp_path / "main.py").write_text(source.format(value), encoding="utf-8")
        data = run_root(tmp_path)
        assert not data.get("spec_entry")
        assert [item["path"] for item in data["items"]] == ["/orders"]
