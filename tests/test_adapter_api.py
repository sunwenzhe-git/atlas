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
        p.write_text(body, encoding="utf-8")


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
        p.write_text(body, encoding="utf-8")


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
        p.write_text(body, encoding="utf-8")


def run_backend(root: Path) -> dict:
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                        "--app", "api", "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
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
    """R7 正例：组内注册要合成完整路径，嵌套组逐层累加。"""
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


def test_go_group_param_without_any_call_site_is_skipped_not_half_path() -> None:
    """反面对照：组参数没有任何调用点 ⇒ 不可知，进 skipped，**不得**产出半截路径。

    同时钉住「不可知传染」守卫（评审 B-6 消融点）：派生组 `addon := g.Group("/addon")`
    也必须一并不可知——摘掉该守卫后本条会产出 `/addon/query`。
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
        assert out["api_coverage"]["skipped_items"] == 2
        reasons = out["api_coverage"]["skipped"][0]["reason"]
        assert "g" in reasons and "addon" in reasons, reasons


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
    """评审 A-6：字符串里的 `f(api)` 不是调用点，不得凭空继承出前缀。"""
    src = '''package router

func X(r *gin.Engine) {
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
        assert out["api_coverage"]["skipped_items"] == 1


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
