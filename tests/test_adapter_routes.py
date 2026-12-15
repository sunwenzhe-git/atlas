#!/usr/bin/env python3
"""`adapters/routes.py` 的「喂坏输入必红」判据（`3509 §B118`，2026-09-28）。

**为什么要它**：`§B118` 的只读探针发现 —— 适配器对真实项目产出 **0 条**，而
`structure↔代码` 那个平面正等着接线 ⇒ 「适配器认不认本栈」必须先有机器判据，
否则接线就是把缺口伪装成配门。

三侧：
  1. **文件式路由**（TanStack/Next 同族）：`routes/` 下文件即路由，`index` → 父路径、
     `$x` → `:x`、`.` 是段分隔、`_`/`__` 前缀段不成路由、`routeTree.gen` 跳过；
  2. **空产出**：目录里只有 layout/生成物 ⇒ `items` 为空（接线前置判据的负例）；
  3. **去重**：同一 `path` + 同一源文件只留一份。

**声明式路由表**（2026-10-15 补，M52）：真实接入项目的路由表是 `src/entry/main/routes.tsx`
里的 `routesList` / `otherRouters` / `adminSubRoutes`——父目录不叫 `router`、后缀 `.tsx`、
绑定名不叫 `routes`。旧判据三闸叠加 ⇒ **0 条**（实测），故第 4/5 侧钉住新判据与两条误报防线：

  4. **声明式路由表**：非 `router/` 目录的 `.tsx` 里多张含 `rout` 的数组绑定（含反引号路径、
     `element: <X />`、无字面量 path 的常量条目跳过）；
  5. **注释行不是路由**：被 `//` 注掉的条目不得进 `items`（同理 `'https://x'` 里的 `//`
     不是注释，不得把数组砍断）。

变异 M52：把 `collect_js_routes` 的候选闸退回「父目录须为 `router`」⇒ 第 4 侧红。
变异 M18：摘掉 `collect_file_based_routes` 的调用 ⇒ 第 1 侧红。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
ADAPTER = PKG_ROOT / "adapters" / "routes.py"

PROFILE = """product: 夹具
apps:
  - name: frontend
    path: frontend
    kind: frontend
    role: landing
    stack: 夹具
"""

FILES = {
    "frontend/src/routes/__root.tsx": "// 根：不成路由\n",
    "frontend/src/routes/_layout.tsx": "// 路径无关布局\n",
    "frontend/src/routes/index.tsx": "// 首页\n",
    "frontend/src/routes/login.tsx": "// 登录\n",
    "frontend/src/routes/_layout/config.tsx": "// 配置\n",
    "frontend/src/routes/_layout/projects.$id.tsx": "// 项目详情\n",
    "frontend/src/routeTree.gen.ts": "// 生成物，必须跳过\n",
}


def mk(root: Path, files: dict | None = None) -> None:
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(PROFILE, encoding="utf-8")
    for rel, body in (files if files is not None else FILES).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")


def run(root: Path) -> dict:
    out = root / "out.json"
    p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root), "--out", str(out)],
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stdout + p.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_file_based_routes_are_recognised() -> None:
    """文件式路由：`index`→父路径、`$x`→`:x`、`.`=段分隔、`_`/`__` 不成路由、生成物跳过。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root)
        items = run(root)["items"]
        paths = sorted(i["path"] for i in items)
        assert paths == ["/", "/config", "/login", "/projects/:id"], paths
        dyn = next(i for i in items if i["path"] == "/projects/:id")
        assert dyn["params"] == ["id"], dyn
        assert not any("_layout" in i["path"] or "__root" in i["path"] for i in items), paths
        assert not any("routeTree" in i["source_file"] for i in items), items


def test_empty_output_when_only_layouts() -> None:
    """接线前置的负例：目录里只有 layout / 生成物 ⇒ 产出为空（这种项目**不得接线**）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/routes/__root.tsx": "// 根\n",
                  "frontend/src/routes/_layout.tsx": "// 布局\n",
                  "frontend/src/routeTree.gen.ts": "// 生成物\n"})
        assert run(root)["items"] == []


def test_duplicate_path_and_source_collapsed() -> None:
    """同一 `path` + 同一源文件只留一份（三种识别方式可能对同一文件各命一次）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root)
        items = run(root)["items"]
        keys = [(i["path"], i["source_file"]) for i in items]
        assert len(keys) == len(set(keys)), keys


ROUTER_TSX = """\
import { lazy } from 'react'
const Market = lazy(() => import('@/modules/market'))
const App = lazy(() => import('@/modules/app'))

interface RouteConfig {
  path: string
  element: unknown
}

export const routesList: RouteConfig[] = [
  { path: `/market`, titleKey: 'main.routes.appMarket', element: <Market /> },
  { path: '/app', titleKey: 'main.routes.app', element: <App /> },
]

export const otherRouters: RouteConfig[] = [
  { path: '/login', element: <Login /> },
  { path: IFRAME_ACCESS_DENIED_PATH, element: <Unauthorized /> },
]

// 管理模块的子菜单路由
export const adminSubRoutes: RouteConfig[] = [
  // { path: '/role-management', element: <RoleManagement /> },
  { path: '/api-key', titleKey: 'main.routes.apiKey', element: <ApiKey /> },
]
"""


def test_declarative_route_table_in_tsx() -> None:
    """声明式路由表：非 `router/` 目录、`.tsx` 后缀、多张含 `rout` 的数组绑定都要收。

    反引号路径要收；`path: SOME_CONST` 静态不可求值 ⇒ 跳过（宁缺，不产假路径）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/entry/main/routes.tsx": ROUTER_TSX})
        out = run(root)
        items = out["items"]
        assert sorted(i["path"] for i in items) == ["/api-key", "/app", "/login", "/market"], items
        market = next(i for i in items if i["path"] == "/market")
        assert market["component"] == "Market", market
        assert market["name"] == "main.routes.appMarket", market
        assert market["source_file"] == "frontend/src/entry/main/routes.tsx:11", market
        # 常量 path 的条目静默跳过（保留其邻居，不是整表丢弃）
        assert not any("IFRAME" in str(i) for i in items), items
        # 正常平铺表 = 站点级；不得因「有 element 引用」被误判成已挂载
        cov = out["route_coverage"]
        assert (cov["site_level"], cov["mounted"]) == (1, 0), cov


def test_commented_out_route_is_not_a_route() -> None:
    """被注掉的条目不得进 `items`；`'https://x'` 里的 `//` 不得把数组砍断。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.ts": """\
const routes: RouteConfig[] = [
  { path: 'https://docs.example.com/help', element: Docs },
  // { path: '/role-management', element: <RoleManagement /> },
  /* { path: '/upload-demo', element: <UploadDemo /> }, */
  { path: '/alive', element: <Alive /> },
]
"""})
        items = run(root)["items"]
        assert sorted(i["path"] for i in items) == [
            "/alive", "https://docs.example.com/help"], items
        assert not any("role-management" in i["path"] or "upload-demo" in i["path"] for i in items)



# ---- D82/D83（2026-10-16，issue #15；RFC-20261016-01）----
#
# 两个病根：① 候选判据是**文件名**（含 `rout` 或父目录 `router`）⇒ 模块入口表（`index.*`）
# 被静默排除；② JSX `<Route>` 形态根本没有解析器。修后还必须做挂载前缀合成，否则模块相对
# 路径会撞行键（`(应用, 页面/路由)`）被 `dedup_by_row_key` 折叠成**假事实**。

_ENTRY = """\
import { lazy } from 'react'
const ModA = lazy(() => import('@/modules/mod-a'))
const ModB = lazy(() => import('@/modules/mod-b'))
export const routesList = [
  { path: '/a', element: <ModA /> },
  { path: '/b', element: <ModB /> },
]
"""

_MOD_TMPL = """\
import {{ HashRouter, Route, Routes }} from 'react-router-dom'
export default () => (
  <HashRouter{_BASE}>
    <Routes>
      <Route path="/" element={{<Home />}} />
      <Route path="/create" element={{<Create />}} />
      <Route path="/detail/:id" element={{<Detail />}} />
    </Routes>
  </HashRouter>
)
"""


def test_module_entry_table_is_scanned_and_prefixed() -> None:
    """D82：模块入口表（文件名 `index.*`，不含 `rout`）必须被扫到；D83：其模块相对路径必须
    用**挂载前缀**合成（站点表的 `(path → 懒加载模块)` 即挂载关系）。

    变异：候选闸还原成「文件名含 `rout`」⇒ 本用例红（只剩站点级 2 条）（M-R3）；
          前缀合成退化为直接产出模块相对路径 ⇒ `/create` 撞键断言红（M-R4）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/entry/main/routes.tsx": _ENTRY,
            "frontend/src/modules/mod-a/index.tsx": _MOD_TMPL.format(_BASE=' basename="/a"'),
            "frontend/src/modules/mod-b/index.tsx": _MOD_TMPL.format(_BASE=' basename="/b"'),
        })
        out = run(root)
        paths = [i["path"] for i in out["items"]]
        # 站点表的 `/a` 与模块自己的 `path="/"`（合成后 `/a`）是**两条合法事实**
        # （不同 source_file）；同一目标文件内的重复行键由渲染层 `dedup_by_row_key` 折叠。
        assert sorted(set(paths)) == ["/a", "/a/create", "/a/detail/:id",
                                      "/b", "/b/create", "/b/detail/:id"], sorted(set(paths))
        # 绝不得有**裸模块相对路径**泄进全站表（那会与另一个模块的同名路径撞键）
        assert "/create" not in paths and "/detail/:id" not in paths, paths
        cov = out["route_coverage"]
        assert (cov["declared"], cov["site_level"], cov["mounted"]) == (3, 1, 2), cov
        assert cov["skipped"] == [], cov
        assert any(i["params"] == ["id"] for i in out["items"] if i["path"] == "/a/detail/:id")


def test_jsx_route_form_with_nesting() -> None:
    """D82：JSX `<Route>` 形态（含**同文件嵌套**）必须被解析；子路径 = 父路径 + 本地路径。

    变异：让 JSX 分支不解析 ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/entry/main/routes.tsx": """\
import { Route, Routes } from 'react-router-dom'
export const AppRoutes = () => (
  <Routes>
    <Route path="user" element={<UserLayout />}>
      <Route path="create" element={<UserCreate />} />
      <Route path="detail/:id" element={<UserDetail />} />
    </Route>
    <Route path="/settings" element={<Settings />} />
    <Route path={ROUTES_DYNAMIC} element={<Dynamic />} />
  </Routes>
)
"""})
        out = run(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/settings", "/user", "/user/create", "/user/detail/:id"], paths
        cov = out["route_coverage"]
        assert (cov["declared"], cov["site_level"]) == (1, 1), cov


def test_unmounted_module_table_is_dropped_and_counted() -> None:
    """D83：模块级表但**挂载前缀求不出**（无入边 + `basename` 非字面量）⇒ 条目全部丢弃并计数
    出声——绝不产出模块相对路径（那会撞行键）。

    变异：让未解析文件照旧产出相对路径 ⇒ 本用例红（M-R5）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/modules/orphan/index.tsx": """\
import { HashRouter, Route, Routes } from 'react-router-dom'
const basename = getBasename('orphan')
export default () => (
  <HashRouter basename={basename}>
    <Routes><Route path="/create" element={<Create />} /></Routes>
  </HashRouter>
)
"""})
        out = run(root)
        assert out["items"] == [], out["items"]
        cov = out["route_coverage"]
        assert cov["declared"] == 1 and cov["skipped_items"] == 1, cov
        assert cov["skipped"][0]["file"].endswith("modules/orphan/index.tsx"), cov
        assert "基名不可求值" in cov["skipped"][0]["reason"], cov


def test_multi_mount_prefix_is_unresolved_and_counted() -> None:
    """D83 条 4（评审 F2）：同一模块被站点表**两条条目**引用 ⇒ 前缀取值不唯一 ⇒ 未解析 + 计数
    （宁缺不产假路径：任取一条都可能与公开 URL 不符）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/entry/main/routes.tsx": """\
import { lazy } from 'react'
const ModA = lazy(() => import('@/modules/mod-a'))
export const routesList = [
  { path: '/a', element: <ModA /> },
  { path: '/alias', element: <ModA /> },
]
""",
            "frontend/src/modules/mod-a/index.tsx": """\
import { HashRouter, Route, Routes } from 'react-router-dom'
export default () => (
  <HashRouter basename="/a"><Routes><Route path="/create" element={<C />} /></Routes></HashRouter>
)
""",
        })
        out = run(root)
        assert sorted(i["path"] for i in out["items"]) == ["/a", "/alias"], out["items"]
        cov = out["route_coverage"]
        assert cov["mounted"] == 0 and len(cov["skipped"]) == 1, cov
        assert "不唯一" in cov["skipped"][0]["reason"] and "/a" in cov["skipped"][0]["reason"], cov


def test_alias_specifier_resolution_narrows_by_table_declaration() -> None:
    """D83 条 2（评审 F1）：别名标识符的解析**不是**拿尾段与 relpath 字面相等（那恒不命中），
    也不只看目录命中（同目录下多个文件会多命中）——而是「目录命中 + 该文件也声明表」过滤。

    变异：退回「尾段唯一相等」的字面实现 ⇒ 别名解析失效 ⇒ 该模块退化为站点级 ⇒
    `/create` 而非 `/m1/create` ⇒ 本用例红（M-R6）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/entry/main/routes.tsx": """\
import { lazy } from 'react'
const ModOne = lazy(() => import('@/modules/mod-one'))
export const routesList = [{ path: '/m1', element: <ModOne /> }]
""",
            # 同目录下**两个**文件：只有一个声明路由表 ⇒ 过滤后唯一（否则多命中 ⇒ 未解析）
            "frontend/src/modules/mod-one/index.tsx": _MOD_TMPL.format(_BASE=""),
            "frontend/src/modules/mod-one/helper.tsx": "export const x = 1\n",
        })
        out = run(root)
        paths = sorted(set(i["path"] for i in out["items"]))
        assert paths == ["/m1", "/m1/create", "/m1/detail/:id"], paths
        assert out["route_coverage"]["mounted"] == 1, out["route_coverage"]


def test_default_scan_is_narrowed_to_registered_apps() -> None:
    """默认扫描面 = apps[] 注册项（issue #64）：未登记顶层目录里的路由不得进 items，且计数可见。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {**FILES, "third_party/src/routes/leak.tsx": "// 第三方路由\n"})
        out = run(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/", "/config", "/login", "/projects/:id"], paths
        scope = out["scan_scope"]
        assert scope["mode"] == "apps" and scope["roots"] == ["frontend"], scope
        assert "third_party" in scope["excluded"] and "product" in scope["excluded"], scope
        assert scope["excluded_count"] == len(scope["excluded"]), scope


def test_sub_router_without_basename_and_without_mount_is_dropped() -> None:
    """D83 条 5（2026-10-16 变异取证补的钉）：子路由（本文件挂载了自己的 router）**既无入边又
    无 basename** 时必须判「未解析 + 计数」，不得因为「没有 basename 声明」就误判成站点级 ——
    那样会把模块相对路径静默泄成全站路径（评审 F2 的同族假事实）。

    变异：把判据退回「只看有没有 basename 声明」⇒ 本用例红（M-R7）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/modules/orphan/index.tsx": """\
import { HashRouter, Route, Routes } from 'react-router-dom'
export default () => (
  <HashRouter><Routes><Route path="/create" element={<Create />} /></Routes></HashRouter>
)
"""})
        out = run(root)
        assert out["items"] == [], out["items"]
        cov = out["route_coverage"]
        assert (cov["declared"], cov["site_level"], cov["skipped_items"]) == (1, 0, 1), cov
        assert "无挂载方" in cov["skipped"][0]["reason"], cov


# ---- 声明式表的嵌套 children（issue #85 缺陷2，2026-12-14）----
#
# 旧解析只取数组的顶层对象、再对整个对象文本跑正则：父对象带 `children` 时，子条目被整段
# 吞掉；无路径 layout 还会让「父偷子字段」——子 `path` 被当成父路径产出。以下用例钉住：
# 内联 children 递归展开（相对 / 绝对 / 无路径 layout / 多层）、字段与行号隔离、动态/零产出
# 进 `route_coverage.skipped` 且 WARN、被 children 引用的表按挂载处理（不得泄漏裸子路径）。

_NESTED_ROUTES = """\
export const routes = [
  {
    path: '/user',
    name: 'user',
    element: <UserLayout />,
    children: [
      {
        path: 'profile',
        name: 'userProfile',
        element: <Profile />,
      },
      {
        path: '/absolute',
        name: 'absoluteChild',
        element: <Absolute />,
      },
      {
        element: <PassThrough />,
        children: [
          {
            path: 'deep/:id',
            name: 'deep',
            element: <Deep />,
          },
        ],
      },
    ],
  },
]
"""


def test_nested_children_are_expanded_with_field_isolation() -> None:
    """内联 children 递归展开：相对 `/user/profile`、绝对 `/absolute`、无路径 layout 继承
    祖先 `/user/deep/:id`；每个条目的 name / component / 行号只取**自己对象**的顶层字段。

    变异：退回「只取顶层对象 + 整对象正则」⇒ 只剩 `/user` 且 `/user` 的子字段可能被父偷走。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": _NESTED_ROUTES})
        out = run(root)
        by_path = {i["path"]: i for i in out["items"]}
        assert sorted(by_path) == ["/absolute", "/user", "/user/deep/:id", "/user/profile"], sorted(by_path)
        assert (by_path["/user"]["name"], by_path["/user"]["component"]) == ("user", "UserLayout")
        assert by_path["/user"]["source_file"].endswith(":2"), by_path["/user"]
        assert (by_path["/user/profile"]["name"],
                by_path["/user/profile"]["component"]) == ("userProfile", "Profile")
        assert by_path["/user/profile"]["source_file"].endswith(":7"), by_path["/user/profile"]
        assert (by_path["/absolute"]["name"],
                by_path["/absolute"]["component"]) == ("absoluteChild", "Absolute")
        assert by_path["/absolute"]["source_file"].endswith(":12"), by_path["/absolute"]
        assert (by_path["/user/deep/:id"]["name"],
                by_path["/user/deep/:id"]["component"]) == ("deep", "Deep")
        assert by_path["/user/deep/:id"]["source_file"].endswith(":20"), by_path["/user/deep/:id"]
        assert by_path["/user/deep/:id"]["params"] == ["id"]
        assert not any(i["path"] in ("/profile", "/deep/:id") for i in out["items"]), out["items"]
        cov = out["route_coverage"]
        assert (cov["declared"], cov["site_level"], cov["mounted"]) == (1, 1, 0), cov
        assert cov["skipped"] == [], cov


def test_children_use_only_static_own_fields() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.ts": """
const routes = [
  { path: 'flat/', name: 'children: dynamic' },
  { meta: { path: '/not-a-page' }, children: [{ path: '/child', component: Child }] },
  { path: '/admin', children: [enabled && { path: 'conditional' }, { path: 'ok' }] },
]
"""})
        out = run(root)
        assert sorted(i["path"] for i in out["items"]) == ["/admin", "/admin/ok", "/child", "flat/"]
        skipped = out["route_coverage"]["skipped"]
        assert len(skipped) == 1 and "dynamic" not in skipped[0]["reason"]


def test_dynamic_children_are_skipped_and_counted() -> None:
    """`children` 是动态表达式（非内联数组）⇒ 父路由照常产出，子树不猜；逐文件写进
    `route_coverage.skipped` 并在 stderr 出声。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": """\
export const routes = [
  {
    path: '/dynamic',
    element: <Shell />,
    children: getDynamicChildren(),
  },
]
"""})
        out = run(root)
        assert [i["path"] for i in out["items"]] == ["/dynamic"], out["items"]
        cov = out["route_coverage"]
        assert len(cov["skipped"]) == 1 and cov["skipped"][0]["file"].endswith("router/index.tsx"), cov
        assert "children" in cov["skipped"][0]["reason"] and "动态" in cov["skipped"][0]["reason"], cov
        p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                            "--out", str(root / "out2.json")], capture_output=True, text=True, timeout=120)
        assert p.returncode == 0
        assert "WARN" in p.stderr and "children" in p.stderr, p.stderr


def test_zero_output_declared_table_is_skipped_and_counted() -> None:
    """声明了路由表但一条都产不出（path 全是非常量）⇒ 逐文件写进 `route_coverage.skipped`
    且 WARN，不得让「有表但零产出」静默通过接线前置。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": """\
export const routes = [
  { path: BASE_PATH, element: <Denied /> },
]
"""})
        out = run(root)
        assert out["items"] == [], out["items"]
        cov = out["route_coverage"]
        assert len(cov["skipped"]) == 1 and cov["skipped"][0]["items"] == 1, cov
        assert "0 条" in cov["skipped"][0]["reason"] and "非常量" in cov["skipped"][0]["reason"], cov
        p = subprocess.run([sys.executable, str(ADAPTER), "--root", str(root),
                            "--out", str(root / "out2.json")], capture_output=True, text=True, timeout=120)
        assert p.returncode == 0
        assert "WARN" in p.stderr, p.stderr


def test_children_referenced_table_is_skipped_not_leaked() -> None:
    """`children: <导入的声明表>` 不做跨文件内联：被引用表整表跳过并计数，
    绝不作为站点级表泄漏裸子路径。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/entry/main/routes.tsx": """\
import adminRoutes from '@/modules/admin'

export const routes = [
  { path: '/admin', element: <AdminShell />, children: adminRoutes },
]
""",
            "frontend/src/modules/admin/index.tsx": """\
export const adminRoutes = [
  { path: 'users', element: <Users /> },
  { path: 'roles', element: <Roles /> },
]
""",
        })
        out = run(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/admin"], paths
        assert "/users" not in paths and "/roles" not in paths, paths
        cov = out["route_coverage"]
        assert (cov["declared"], cov["site_level"], cov["mounted"]) == (2, 1, 0), cov
        assert len(cov["skipped"]) == 1, cov
        assert cov["skipped"][0]["file"].endswith("modules/admin/index.tsx"), cov
        assert "children" in cov["skipped"][0]["reason"] and "整表" in cov["skipped"][0]["reason"], cov


def test_children_referenced_local_table_is_not_also_standalone() -> None:
    """同文件里被 `children: childRoutes` 引用的本地数组只按子树产出（带父前缀），
    不得再当成独立站点级表泄漏 `list`。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": """\
const childRoutes = [
  { path: 'list', element: <List /> },
]

export const routes = [
  { path: '/items', element: <ItemsShell />, children: childRoutes },
]
"""})
        out = run(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/items", "/items/list"], paths
        assert "/list" not in paths, paths
        cov = out["route_coverage"]
        assert (cov["declared"], cov["site_level"], cov["mounted"]) == (1, 1, 0), cov


def test_repeated_run_is_byte_idempotent() -> None:
    """同一输入重复跑两遍 ⇒ 产物逐字段一致（嵌套展开不得引入非确定性顺序）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": _NESTED_ROUTES})
        first = json.dumps(run(root), ensure_ascii=False, sort_keys=True)
        second = json.dumps(run(root), ensure_ascii=False, sort_keys=True)
        assert first == second


def test_absolute_child_keeps_cross_file_mount_prefix() -> None:
    """绝对子路径只重置**本地**父路径；跨文件挂载前缀仍要叠加（`/a` + `/abs` = `/a/abs`）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {
            "frontend/src/entry/main/routes.tsx": """\
import { lazy } from 'react'
const Mod = lazy(() => import('@/modules/mod'))
export const routes = [{ path: '/a', element: <Mod /> }]
""",
            "frontend/src/modules/mod/index.tsx": """\
export const modRoutes = [
  {
    path: '/local',
    element: <LocalShell />,
    children: [
      { path: 'rel', element: <Rel /> },
      { path: '/abs', element: <Abs /> },
    ],
  },
]
""",
        })
        out = run(root)
        paths = sorted(i["path"] for i in out["items"])
        assert paths == ["/a", "/a/abs", "/a/local", "/a/local/rel"], paths
        assert "/abs" not in paths and "/rel" not in paths, paths
        assert out["route_coverage"]["mounted"] == 1, out["route_coverage"]


def test_backtick_interpolation_and_string_concat_are_not_literals() -> None:
    """反引号插值（`${}`）与字符串拼接（`+`）不是静态字面量：不得产出假路径，
    按常量路径计数进 skipped。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": """\
export const routes = [
  { path: `/user/${id}`, element: <A /> },
  { path: '/b' + suffix, element: <B /> },
  { path: '/ok', element: <C /> },
]
"""})
        out = run(root)
        assert [i["path"] for i in out["items"]] == ["/ok"], out["items"]
        cov = out["route_coverage"]
        assert len(cov["skipped"]) == 1 and cov["skipped"][0]["items"] == 2, cov
        assert "非常量" in cov["skipped"][0]["reason"], cov


def test_index_and_empty_path_resolve_to_parent_path() -> None:
    """`index: true` 与 `path: ''` 都落在父路径上；不得掉成 `/` 或裸 `profile`。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": """\
export const routes = [
  {
    path: '/user',
    element: <Shell />,
    children: [
      { index: true, element: <IndexPage /> },
      { path: '', element: <EmptyPage /> },
      { path: 'profile', element: <Profile /> },
    ],
  },
]
"""})
        out = run(root)
        paths = [i["path"] for i in out["items"]]
        assert paths.count("/user") == 3, paths
        assert "/user/profile" in paths, paths
        assert "/" not in paths and "profile" not in paths, paths
        assert out["route_coverage"]["skipped"] == [], out["route_coverage"]


def test_partial_dynamic_entries_counted_without_dropping_table() -> None:
    """部分条目动态（path 非常量）⇒ 同表其它条目照常产出；丢弃条数按已知常量条目计。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/router/index.tsx": """\
export const routes = [
  { path: BASE, element: <A /> },
  { path: '/kept', element: <B /> },
]
"""})
        out = run(root)
        assert [i["path"] for i in out["items"]] == ["/kept"], out["items"]
        cov = out["route_coverage"]
        assert len(cov["skipped"]) == 1 and cov["skipped"][0]["items"] == 1, cov
        assert cov["skipped_items"] == 1, cov


def test_jsx_backtick_interpolation_is_not_literal() -> None:
    """JSX 形态同样不得把反引号插值当字面量产出假路径。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {"frontend/src/entry/main/routes.tsx": """\
import { Route, Routes } from 'react-router-dom'
export const AppRoutes = () => (
  <Routes>
    <Route path={`/user/${id}`} element={<User />} />
    <Route path="/ok" element={<Ok />} />
  </Routes>
)
"""})
        out = run(root)
        assert [i["path"] for i in out["items"]] == ["/ok"], out["items"]
        cov = out["route_coverage"]
        assert len(cov["skipped"]) == 1 and cov["skipped"][0]["items"] == 1, cov
        assert "非常量" in cov["skipped"][0]["reason"], cov


# ---- issue #91：单应用仓 `apps[].path: .` ----

ROOT_PROFILE = """product: 夹具
apps:
  - name: web
    path: .
    kind: frontend
    role: landing
    stack: 夹具
"""


def test_root_path_app_owns_routes_and_marks_landing() -> None:
    """`path: .` = 项目根本身 ⇒ 条目归属该 app；landing 角色的条目带 `status`。

    此前 `.` 既不等于 source_file 也不是它的路径前缀 ⇒ 归属恒为 None ⇒ landing 判定恒假。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True)
        (root / "product" / "stack-profile.yaml").write_text(ROOT_PROFILE, encoding="utf-8")
        (root / "src" / "router").mkdir(parents=True)
        (root / "src" / "router" / "index.ts").write_text(
            "const routes = [\n  { path: '/home', element: Home },\n]\n", encoding="utf-8")
        out = run(root)
        items = out["items"]
        assert [i["path"] for i in items] == ["/home"], items
        assert items[0]["status"] == "已实现", items


# ---- issue #92①：测试夹具不是路由声明 ----

_TEST_FIXTURES = {
    "frontend/src/components/__tests__/Home.test.tsx": """\
import { MemoryRouter, Route, Routes } from 'react-router-dom'
export const renderHome = () => (
  <MemoryRouter>
    <Routes>
      <Route path="/home" element={<Home />} />
    </Routes>
  </MemoryRouter>
)
""",
    "frontend/src/router/__tests__/index.spec.ts": """\
const routes = [{ path: '/spec-only', element: X }]
""",
    "frontend/src/entry/main/routes.test.tsx": """\
export const routesList = [
  { path: '/only-in-test', element: <T /> },
]
""",
}


def test_test_fixtures_are_not_route_declarations() -> None:
    """`__tests__/` 下的文件与 `*.test.*` / `*.spec.*` 是测试夹具，不参与路由识别。

    夹具里常内联一张路由表；此前被当声明表扫进去，又因「无挂载方 / 基名不可求值」整文件进
    `route_coverage.skipped` ⇒ 生产路由覆盖完整也过不了接线前置。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk(root, {**FILES, **_TEST_FIXTURES})
        out = run(root)
        items = out["items"]
        assert sorted(i["path"] for i in items) == ["/", "/config", "/login", "/projects/:id"], items
        assert not any("__tests__" in i["source_file"] or ".test." in i["source_file"]
                       for i in items), items
        assert out["route_coverage"]["skipped"] == [], out["route_coverage"]
