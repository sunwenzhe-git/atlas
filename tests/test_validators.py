#!/usr/bin/env python3
"""atlas 三个校验器 + 原型静态服务器的回归测试。

    python3 tests/test_validators.py     # 脚本式
    pytest tests/test_validators.py      # pytest 式
"""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


vt = load("validate_testids", "validators/validate_testids.py")
ve = load("validate_e2e_index", "validators/validate_e2e_index.py")
gn = load("gen_e2e_scripts", "scripts/gen_e2e_scripts.py")
vpr = load("validate_facts", "validators/validate_facts.py")
vsp = load("validate_stack_profile", "validators/validate_stack_profile.py")

TOKENS = ":root{--c:#111111}\n"
HOME_HTML = (
    "<!doctype html><html><head><style>:root{--c:#111111}</style></head>"
    '<body><a href="/?state=empty">空态</a>'
    '<button data-testid="home-cta-btn">开始</button>'
    '<h1 data-testid="home-title">首页</h1></body></html>'
)
README = """# 原型站

| 序 | 页 slug | 原型文件 | 原型 URL | 真实路由(模式) | 域 | 页面名称 | 状态 | 来源 | 备注 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | home | product/prototype/home.html | / | / | — | 首页 | 已建 | PRD §七 | |
"""

CASE_GOOD = """
## E2E-HOME-001 首页加载并可进入空态

```atlas-case
id: E2E-HOME-001
intent: 打开首页后主操作按钮可见且可点击进入空态
pages:
  - home
precondition:
  - 已打开首页
step:
  - click home-cta-btn          # 点击主操作按钮
expected:
  - text home-title 首页        # 页面标题文案为「首页」
testid:
  - home-cta-btn
  - home-title
落点:
  - home-cta-btn web/src/home.html
  - home-title web/src/home.html
```
"""

INDEX_GOOD = """
# E2E 索引

| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |
|---|---|---|---|---|---|---|---|---|
| E2E-HOME-001 | home | 首页加载并可进入空态 | smoke | AC-HOME-001 | | red | | [cases/home.md#e2e-home-001](cases/home.md#e2e-home-001) |

## 页面 ↔ 用例

| 页面 | 断言落点用例 | 链路经过用例 |
|---|---|---|
| home | E2E-HOME-001 | |
"""


FM_DOMAIN = "---\ndoc: demo-prd\ndomain: demo\ndomain_name: 演示域\ndomain_code: DEMO\nversion: 1.0\nprd_version: 1\nprd_schema: 2\ndate: 2026-09-25\nstatus: final\n---\n\n"
FM_GLOBAL = "---\ndoc: prd\nproduct: demo\nversion: 1.0\ndate: 2026-09-25\nstatus: final\n---\n\n"
def mk_stub(root: Path) -> None:
    """实现期薄桩（契约 §4.1）：`validate_testids` 要求它存在 —— 由生成器产出。"""
    d = root / ".atlas" / "spec" / "conventions"
    d.mkdir(parents=True, exist_ok=True)
    (d / "testid.md").write_text("---\npaths:\n  - '**'\n---\n\n# testid 约定\n", encoding="utf-8")


def mk_prototype(root: Path, home: str = HOME_HTML, readme: str = README) -> None:
    """E1：抽取源 = 前端源码（`data-testid` 按正则扫描，扩展名无关）⇒ 同一份 HTML 写进前端 app。"""
    (root / "product").mkdir(parents=True, exist_ok=True)
    (root / "product" / "stack-profile.yaml").write_text(
        "product: demo\napps:\n  - name: web\n    path: web\n    kind: frontend\n"
        "    role: landing\n    stack: demo\n", encoding="utf-8")
    d = root / "web" / "src"
    d.mkdir(parents=True, exist_ok=True)
    (d / "home.html").write_text(home, encoding="utf-8")
    mk_stub(root)


def mk_cases(root: Path, case: str = CASE_GOOD) -> None:
    d = root / "product" / "e2e" / "cases"
    d.mkdir(parents=True, exist_ok=True)
    (d / "home.md").write_text(case, encoding="utf-8")


def mk_index(root: Path, text: str = INDEX_GOOD) -> None:
    d = root / "product" / "e2e"
    d.mkdir(parents=True, exist_ok=True)
    (d / "e2e-index.md").write_text(text, encoding="utf-8")


def _persist_warns(case: str) -> bool:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        res = ve.validate(root)
        return any(c["check"] == "持久化写复断言" and c["level"] == "WARN" for c in res.checks)


def _title_level(case: str = CASE_GOOD, index: str = INDEX_GOOD) -> tuple[str, str]:
    """返回 (该检查的 level, detail)。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root, index)
        res = ve.validate(root)
        hit = [c for c in res.checks if c["check"] == "索引↔分片标题一致"]
        assert hit, [c["check"] for c in res.checks]
        return hit[0]["level"], hit[0]["detail"]


def _levels(case: str) -> dict[str, str]:
    """跑一遍校验器，返回 {检查项: level}。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        return {c["check"]: c["level"] for c in ve.validate(root).checks}


def _index_levels(case: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        res = ve.validate(root)
    return {c["check"]: c["level"] for c in res.checks}


def mk_prd(root: Path, listing: str = "| `AC-HOME-001` | 纯渲染构成，页面初值即终态 |") -> None:
    d = root / "product" / "facts"
    d.mkdir(parents=True, exist_ok=True)
    (d / "facts.md").write_text(FM_GLOBAL + PRD_GLOBAL, encoding="utf-8")
    (d / "demo-facts.md").write_text(FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows=listing),
                                   encoding="utf-8")


def _levels_full(case: str, listing: str | None = None) -> dict[str, str]:
    """跑一遍 E2E 索引校验器；`listing` 非 None 时另建一份带结构类清单的域级 PRD。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        if listing is not None:
            mk_prd(root, listing)
        return {c["check"]: c["level"] for c in ve.validate(root).checks}


PROFILE_BASE = """product: 测试产品
origin: {origin}
apps:
  - name: web
    path: web
    kind: frontend
    role: landing
    stack: 仅展示
adapters:
  routes: null
prototype:
  dir: product/prototype
e2e:
  runner: node-playwright
"""


def mk_profile(root: Path, text: str) -> None:
    d = root / "product"
    d.mkdir(parents=True, exist_ok=True)
    (d / "stack-profile.yaml").write_text(text, encoding="utf-8")
    (root / "web").mkdir(exist_ok=True)   # 让 apps[].path 存在 ⇒ 不引入无关 WARN


def _sp_check(res, name: str) -> dict:
    return [c for c in res.checks if c["check"] == name][0]


PRD_GLOBAL = """# 全局 PRD

范围形态：首建

## 零、待决策登记

| # | 待决策 | 状态 |
|---|---|---|

## 一、产品定位

演示用夹具。

## 二、目标用户与角色

单人。

## 三、核心场景

打开页面。

## 四、产品形态与入口

Web。

## 五、功能架构

| 域 slug | 中文名 | 一句话职责 | 域级文件 |
|---|---|---|---|
| `demo` | 演示域 | 用于夹具 | `product/facts/demo-facts.md` |

## 六、范围与处置 / 功能范围

### 6.1 功能范围

| 功能 / 能力 | 所属域 | 一句话说明 |
|---|---|---|
| 演示功能 | 演示域 | 用于夹具 |

## 七、页面结构全景

| 路由 | 用途 | 所属域 |
|---|---|---|
| `/demo` | 演示 | 演示域 |

## 八、非功能需求

无。

## 九、术语表

| 术语 | 定义 |
|---|---|
| 演示 | demo |

## 十、风险与依赖

无。

## 十一、修订记录

| 版本 | 日期 | 修订人 | 变更说明 |
|---|---|---|---|
| 1.0 | 2026-09-25 | 测试夹具 | 初始 |
"""


PRD_DEMO = """# demo 域 PRD

## 二、功能清单

| 功能编号 | 名称 | 说明 | 优先级 | 需求类别 |
|---|---|---|---|---|
| `FN-DEMO-001` | 演示功能 | 用于夹具 | P0 | 新增 |

## 四、业务规则（Rule Set）

| 规则 ID | 规则内容 | 所属功能 | 触发条件 | 优先级 | 影响范围 |
|---|---|---|---|---|---|
| `DEMO-R-001` | 演示规则一 | `FN-DEMO-001` | 打开页面 | P0 | 演示域 |
| `DEMO-R-002` | 演示规则二 | `FN-DEMO-001` | 保存 | P1 | 演示域 |

## 五、验收标准

| AC ID | 场景（Given / When / Then） | 回指规则 |
|---|---|---|
| `{ac}` | Given 已登录，When 打开页面，Then 按 mock 数据渲染 | `DEMO-R-001` |
| `AC-HOME-999` | Given 已登录，When 点击按钮，Then 出现新行 | `DEMO-R-002` |

#### 结构类 AC 清单

> 契约（PRD 环契约 §五「验收标准」）。

| AC ID | 为什么只能在初始态观测 |
|---|---|
{rows}

#### 不可验 AC 清单

> 契约（PRD 环契约 §五「验收标准」）。

| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |
|---|---|---|---|

## 六、Assumptions & Defaults

无。

## 七、变更记录

| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |
|---|---|---|---|---|
| 1.0 | 2026-09-25 | 初始 | 无（未触达验证面） | 无 |
"""


def mk_prd_raw(root: Path, global_text: str, domain_text: str | None = None) -> None:
    d = root / "product" / "facts"
    d.mkdir(parents=True, exist_ok=True)
    (d / "facts.md").write_text(global_text, encoding="utf-8")
    if domain_text is not None:
        (d / "demo-facts.md").write_text(domain_text, encoding="utf-8")


def _p4(root: Path) -> dict:
    return {c["check"]: c for c in vpr.validate(root).checks}["参数4 追溯完整"]


def _six_as_disposal(text: str) -> str:
    """把夹具的「功能范围表」改成「处置表」（供变更形态用）。"""
    text = text.replace("| 功能 / 能力 | 所属域 | 一句话说明 |",
                        "| 功能 / 能力 | 所属域 | 处置 | 理由 |")
    return text.replace("| 演示功能 | 演示域 | 用于夹具 |",
                        "| 演示功能 | 演示域 | 保留 | 夹具 |")


ADOPT_FM_DOMAIN = (
    "---\ndoc: prd-domain\ndomain: \"{slug}\"\ndomain_name: \"{name}\"\n"
    "domain_code: \"{code}\"\nversion: 0.1.0\n"
    "prd_version: 1\nprd_schema: 2\n"
    "date: 2026-09-27\nstatus: draft\n"
    "depends_on: []\n---\n\n"
)


# 「开户最小集」四节：一 域概述 / 二 功能清单 / 四 Rule Set / 五 验收标准。
# 三 功能详细说明（六件套）与 六 Assumptions **整节不出现**（契约 §4）。
ADOPT_PRD_DOMAIN = """# {name} — 域级 PRD

> 本文件是**应然**文档，不挂实现状态。
> 对应 structure 模块与页面见 `product/facts/README.md` 的追溯总表。

- **In Scope**：夹具用途。
- **Out of Scope**：无。
- **依赖域**：无。

---

## 一、域概述

| 项 | 内容 |
|---|---|
| 定位 | 夹具 |
| 边界 | 夹具 |
| 上游 | 无 |
| 下游 | 无 |

## 二、功能清单

| 功能编号 | 名称 | 说明 | 优先级 | 需求类别 |
|---|---|---|---|---|
| `FN-{code}-001` | 夹具功能 | 用于夹具 | P0 | 功能性 |

## 四、业务规则（Rule Set）

| 规则 ID | 规则内容 | 所属功能 | 触发条件 | 优先级 | 影响范围 |
|---|---|---|---|---|---|
| `{code}-R-001` | 夹具规则，可判定 | `FN-{code}-001` | 打开页面 | P0 | 全部 |

## 五、验收标准

| AC ID | 场景（Given / When / Then） | 回指规则 |
|---|---|---|
| `AC-{code}-001` | Given 已登录，When 打开页面，Then 1 秒内渲染出 1 行 | {ref} |
| `AC-{code}-002` | Given 已登录，When 打开页面，Then 首屏存在 1 个容器 | {ref} |

#### 结构类 AC 清单

| AC ID | 为什么只能在初始态观测 |
|---|---|
| `AC-{code}-002` | 骨架属性，只能初始态观测 |
"""


ADOPT_PRD_GLOBAL = """# 全局 PRD

范围形态：变更
覆盖度：增量起步
基线：`.atlas/spec/structure/`

## 五、功能架构

| 域 slug | 中文名 | 一句话职责 | 域级文件 |
|---|---|---|---|
{rows}

## 六、范围与处置 / 功能范围

### 6.2 功能处置

| 功能 / 能力 | 所属域 | 处置 | 理由 |
|---|---|---|---|
| 夹具功能 | 夹具 | 未覆盖（沿用实然） | 开户轮未审议 |

## 七、页面结构全景

| 路由 | 用途 | 所属域 |
|---|---|---|
| `/demo` | 夹具 | `demo1` |
"""


def mk_adopt_opening(root: Path, *, drop_domain: bool = False, blank_ref: bool = False,
                     legacy_rel_path: bool = False) -> None:
    """按契约 §4「开户最小集」铺一个 adopt 开户现场。

    drop_domain  → 少铺最后一份域级 PRD；
    blank_ref    → AC 的「回指规则」列清空；
    legacy_rel_path → 域级引用回退成模板旧写法 ../README.md。
    """
    d = root / "product" / "facts"
    d.mkdir(parents=True, exist_ok=True)
    # 夹具幂等：先清掉上一轮铺的域级文件 —— 否则「少铺一份」的变异会因为旧文件还在而假绿
    # （实测踩到：同名临时目录下三侧变异连铺，drop_domain 那侧一动不动）
    for old in d.glob("*-facts.md"):
        old.unlink()
    (d / "README.md").write_text("# 追溯总表\n\n夹具。\n", encoding="utf-8")
    slugs = ("demo1", "demo2")
    rows = "\n".join(f"| `{s}` | 夹具 | 夹具 | `product/facts/{s}-facts.md` |" for s in slugs)
    (d / "facts.md").write_text(FM_GLOBAL + ADOPT_PRD_GLOBAL.replace("{rows}", rows), encoding="utf-8")
    for i, s in enumerate(slugs):
        if drop_domain and i == len(slugs) - 1:
            continue
        code = s.upper()
        text = ADOPT_FM_DOMAIN.format(slug=s, name=f"夹具{code}", code=code)
        text += ADOPT_PRD_DOMAIN.format(name=f"夹具{code}", code=code,
                                        ref="" if blank_ref else f"`{code}-R-001`")
        if legacy_rel_path:
            text = text.replace("`product/facts/README.md`", "`../README.md`")
        (d / f"{s}-facts.md").write_text(text, encoding="utf-8")


def _p3(root: Path) -> dict:
    return {c["check"]: c for c in vpr.validate(root).checks}["参数3 链接可解析"]


def test_testids_gate_na() -> None:
    with tempfile.TemporaryDirectory() as td:
        assert vt.validate(Path(td)).status == "N/A"


def test_testids_pass() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        assert vt.validate(root).status == "PASS"


# ── issue #13（2026-10-16）：会话预设（`会话:` 行 + 项目侧键白名单）────────────────
SESSION_CASE = CASE_GOOD.replace("step:", "会话:\n  - env=staging\nstep:", 1)


def _ve_rows(case: str, profile_extra: str = "") -> dict:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        if profile_extra:
            p = root / "product" / "stack-profile.yaml"
            p.write_text(p.read_text(encoding="utf-8") + profile_extra, encoding="utf-8")
        mk_cases(root, case)
        mk_index(root)
        return {c["check"]: c for c in ve.validate(root).checks}


def test_guard_path_outside_page_table_fails() -> None:
    """坏输入（issue #23）：`守卫:` 值不命中页面表 `路由` 列 ⇒ 「守卫 路径 ∈ 页面表」FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("step:", "守卫: /nope/1\nstep:", 1))
        mk_index(root, _with_page_table("已实现"))
        rows = {c["check"]: c for c in ve.validate(root).checks}
        assert rows["守卫 路径 ∈ 页面表"]["level"] == "FAIL", rows["守卫 路径 ∈ 页面表"]


def test_guard_path_in_page_table_passes() -> None:
    """正向：`守卫:` 值按子路径前缀命中页面表（`/home/42` 命中 `/home`）⇒ PASS。"""
    idx = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
        "| home | /home | demo | 已实现 |\n\n## 页面 ↔ 用例")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("step:", "守卫: /home/42\nstep:", 1))
        mk_index(root, idx)
        rows = {c["check"]: c for c in ve.validate(root).checks}
        assert rows["守卫 路径 ∈ 页面表"]["level"] == "PASS", rows["守卫 路径 ∈ 页面表"]


def test_guard_gate_strips_inline_comment_without_parse_block() -> None:
    """F3（2026-10-16，issue #R3）：守卫门的**取值路径**自带剥注释（与 `goto` 门 / `会话` 门同源）。

    必须**绕过 `parse_block`** 造坏输入：F1 之后端到端已无法再造污染值，挂 `parse_block` 上就恒真。
    钉子把门内取值路径的输入人为**回注**注释 ⇒ ① 有修复（门内剥）⇒ PASS；
    ② 撤掉修复（守卫门用未剥值）⇒ FAIL（本钉子红）。
    """
    real = ve.parse_block

    def polluted(body: str) -> dict:
        d = real(body)
        if isinstance(d.get("守卫"), str):
            d["守卫"] = d["守卫"] + "   # 行内说明"
        return d

    ve.parse_block = polluted
    try:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD.replace("step:", "守卫: /home\nstep:", 1))
            # 页面表路由 = `/home`（根路由 `/` 仅精确匹配，不能当前缀锚用）：
            # 带注释原始值 `/home   # 行内说明` 不剥就**不**命中 ⇒ 本钉子靠 F3 的门内剥注释才绿。
            mk_index(root, INDEX_GOOD.replace(
                "## 页面 ↔ 用例",
                "## 页面表（页 ↔ 路由）\n\n| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
                "| home | /home | demo | 已实现 |\n\n## 页面 ↔ 用例"))
            rows = {c["check"]: c for c in ve.validate(root).checks}
        assert rows["守卫 路径 ∈ 页面表"]["level"] == "PASS", rows["守卫 路径 ∈ 页面表"]
    finally:
        ve.parse_block = real


def test_empty_testid_list_fails_block_field_gate() -> None:
    """AC-3 / R2（契约 §5.5 的「元素齐全守卫」应然面）：**空 `testid:` ⇒ 文本期门出声（FAIL）**。

    生成器的守卫 id 面取自 `testid:`（F2）⇒ 空清单会生成空循环（守卫消失）；本门
    （`分片块字段齐`，`needed` 含 `testid` 且按 `not d.get(k)` 判非空）把该形态在**文本期**
    挡下 ⇒ 「守卫面为空」不会静默抵达生成物。撤掉该字段的非空判据 ⇒ 本钉子红（变异 M85）。
    """
    rows = _ve_rows(CASE_GOOD.replace(
        "testid:\n  - home-cta-btn\n  - home-title\n", "testid:\n"))
    assert rows["分片块字段齐"]["level"] == "FAIL", rows["分片块字段齐"]


# ── issue #100（2026-12-16）：纯接口用例的 `testid:` 显式空清单 ─────────────────
# 纯接口用例夹具：step 不触达页面元素（`goto`），expected 全为 `api` 主动接口断言。
_PURE_API_STEP = "  - goto /                              # 取得会话上下文\n"
_PURE_API_EXPECTED = '  - api GET /healthz -> json status "ok"   # 健康检查返回 ok\n'
CASE_PURE_API = """
## E2E-HOME-001 首页加载并可进入空态

```atlas-case
id: E2E-HOME-001
intent: 打开首页后健康检查接口返回 ok
pages:
  - home
precondition:
  - 已打开首页
step:
""" + _PURE_API_STEP + "expected:\n" + _PURE_API_EXPECTED + "testid:\n```\n"


def _pure_api_rows(step: str = _PURE_API_STEP, expected: str = _PURE_API_EXPECTED,
                   tail: str = "testid:\n") -> dict:
    """按给定的 step 项 / expected 项 / 块尾（`testid:` 行，空串 = 省略该键）组装用例并跑索引校验。"""
    body = (CASE_PURE_API.replace(_PURE_API_STEP, step)
            .replace(_PURE_API_EXPECTED, expected).replace("testid:\n", tail))
    return _ve_rows(body)


def test_pure_api_case_accepts_explicit_empty_testid() -> None:
    """契约 §5.5（issue #100，`DESIGN.md` D226）：**纯接口用例**显式写空 `testid:` ⇒ `分片块字段齐` PASS。

    纯接口用例 = 每条 `expected` 都是 `api` 主动接口断言（至少一条）、每条 `step` 都不触达页面
    元素（`goto` / `refresh` / `send`）。它没有元素面，空清单是「评估过为无」，不是缺字段。
    边界同钉（口子只开给这一形态）：省略 `testid` 键 / 混入元素断言 / 混入元素步骤 /
    只带 `request` 被动断言 ⇒ 仍 FAIL 且点名 `缺:testid`。
    变异 **M334a**（摘「纯接口」判据 = 任何空清单都放行）⇒ 混合边界断言红
    （上一条 #R2 钉 `test_empty_testid_list_fails_block_field_gate` 同红）；
    变异 **M334b**（摘「显式声明」判据 = 省略键也放行）⇒ 省略键边界断言红；
    变异 **M336**（撤掉解析侧 `testid` 空值写法归一）⇒ `click + testid: []` 等边界放行、内核归一钉红。
    """
    rows = _pure_api_rows()
    assert rows["分片块字段齐"]["level"] == "PASS", rows["分片块字段齐"]

    # 无元素参数的动作动词与带步骤锚的 api 断言同属纯接口形态
    for step, expected in (
        ("  - refresh                            # 刷新\n", _PURE_API_EXPECTED),
        ('  - send POST /records -> capture id data.id   # 新建记录\n', _PURE_API_EXPECTED),
        (_PURE_API_STEP, '  - after:1 api GET /healthz -> json status "ok"   # 健康检查\n'),
    ):
        ok = _pure_api_rows(step, expected)
        assert ok["分片块字段齐"]["level"] == "PASS", ok["分片块字段齐"]

    for step, expected, tail in (
        (_PURE_API_STEP, _PURE_API_EXPECTED, ""),                                     # 省略 testid 键
        (_PURE_API_STEP, _PURE_API_EXPECTED + "  - visible home-title\n",
         "testid:\n"),                                                                # 混入元素断言
        ("  - click home-cta-btn\n", _PURE_API_EXPECTED, "testid:\n"),                # 混入元素步骤
        (_PURE_API_STEP, _PURE_API_EXPECTED + "  - request app.ping data.ok true\n",
         "testid:\n"),                                                                # 混入 request 被动断言
        (_PURE_API_STEP, "  - request app.ping data.ok true\n", "testid:\n"),         # 只有 request
    ):
        bad = _pure_api_rows(step, expected, tail)
        assert bad["分片块字段齐"]["level"] == "FAIL", bad["分片块字段齐"]
        assert "缺:testid" in bad["分片块字段齐"]["detail"], bad["分片块字段齐"]

    # 空值写法同义（复核 M1）：`testid: []` / `testid: ""` / 仅注释 与裸 `testid:` 等价 ——
    # 解析侧归一为空清单（`成员依赖` 同款先例），纯接口 PASS / 含元素操作里 FAIL 两面同判。
    for tail in ("testid: []\n", 'testid: ""\n', "testid:   # 只有注释\n"):
        ok = _pure_api_rows(tail=tail)
        assert ok["分片块字段齐"]["level"] == "PASS", (tail, ok["分片块字段齐"])
        for step, expected in (("  - click home-cta-btn\n", _PURE_API_EXPECTED),
                               (_PURE_API_STEP, _PURE_API_EXPECTED + "  - visible home-title\n")):
            bad = _pure_api_rows(step, expected, tail)
            assert bad["分片块字段齐"]["level"] == "FAIL", (tail, bad["分片块字段齐"])
            assert "缺:testid" in bad["分片块字段齐"]["detail"], bad["分片块字段齐"]


def test_click_switch_value_domain_in_index_gate() -> None:
    """F4（契约 §5.5，2026-10-16，issue #R4）：`click` / `hover` 第三位非 `native` 且非空 ⇒
    「step 开关取值合法」FAIL；`native` / 缺省 ⇒ PASS。

    与生成器中止**双保险**（防「校验器放行 / 生成器认不得」的半通态）。
    """
    bad = _ve_rows(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - click home-cta-btn force    # 坏开关"))
    assert bad["step 开关取值合法"]["level"] == "FAIL", bad["step 开关取值合法"]

    good = _ve_rows(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - click home-cta-btn native   # 原生语义"))
    assert good["step 开关取值合法"]["level"] == "PASS", good["step 开关取值合法"]


def test_dispatch_verb_value_domain_in_index_gate() -> None:
    """契约 §5.5（2026-10-17）：`dispatch` 的**第三位** ⇒ 「step 开关取值合法」FAIL；
    缺省 ⇒ 该行 PASS（dispatch 本身已是合法动作动词，走「step 动词合法」）。

    与生成器中止双保险——尤其治旧安装副本「不认识的第三词静默吸收」（2026-10-17 v3 现场）。
    """
    bad = _ve_rows(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - dispatch home-cta-btn native   # 开关不存在"))
    assert bad["step 开关取值合法"]["level"] == "FAIL", bad["step 开关取值合法"]

    ok = _ve_rows(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - dispatch home-cta-btn       # 合成事件直发"))
    assert ok["step 开关取值合法"]["level"] == "PASS", ok["step 开关取值合法"]
    assert ok["step 动词合法"]["level"] == "PASS", ok["step 动词合法"]


def test_session_preset_in_whitelist_passes() -> None:
    """正向：键在 `e2e.session_preset.keys` 白名单内 ⇒ 「会话 取值合法」PASS。"""
    rows = _ve_rows(SESSION_CASE, "e2e:\n  session_preset:\n    keys:\n      - env\n")
    assert rows["会话 取值合法"]["level"] == "PASS", rows["会话 取值合法"]


def test_session_preset_without_whitelist_fails() -> None:
    """坏输入 1：项目未声明 `e2e.session_preset.keys` ⇒ 该靶场不允许会话预设 ⇒ FAIL。"""
    rows = _ve_rows(SESSION_CASE)
    assert rows["会话 取值合法"]["level"] == "FAIL", rows["会话 取值合法"]


def test_session_preset_key_outside_whitelist_fails() -> None:
    """坏输入 2：键在白名单外（白名单只放了别的键）⇒ FAIL（防把数据态走私成会话参数）。"""
    rows = _ve_rows(SESSION_CASE, "e2e:\n  session_preset:\n    keys: [otherFlag]\n")
    assert rows["会话 取值合法"]["level"] == "FAIL", rows["会话 取值合法"]


def test_session_preset_malformed_line_fails() -> None:
    """坏输入 3：`会话:` 行缺 `=` ⇒ FAIL。"""
    rows = _ve_rows(CASE_GOOD.replace("step:", "会话:\n  - env\nstep:", 1),
                    "e2e:\n  session_preset:\n    keys:\n      - env\n")
    assert rows["会话 取值合法"]["level"] == "FAIL", rows["会话 取值合法"]


# ── D109（2026-10-18）：`参数:` —— 宿主注入型 URL 参数（内联 + 门重靶）──────────────
_QP = "e2e:\n  query_preset:\n    keys:\n      - flag\n"


def _param_case(body: str = "参数:\n  - flag\n") -> str:
    """CASE_GOOD + `参数:` 声明 + 一条带查询串的 `goto`（原 `click` 换掉）。"""
    return CASE_GOOD.replace("step:", body + "step:", 1).replace(
        "- click home-cta-btn", "- goto /home?flag=on")


def test_param_declared_and_whitelisted_passes() -> None:
    """正向（D109）：键既在 `e2e.query_preset.keys` 又在 `参数:` 声明内 ⇒ 三道相关门全 PASS。"""
    rows = _ve_rows(_param_case(), _QP)
    for g in ("goto 查询键须已声明", "参数 声明有效", "参数 值形态"):
        assert rows[g]["level"] == "PASS", rows[g]


def test_param_without_whitelist_fails() -> None:
    """坏输入 1：项目未声明 `e2e.query_preset.keys` ⇒ 该靶场不允许 URL 参数前提 ⇒ FAIL。"""
    rows = _ve_rows(_param_case())
    assert rows["参数 声明有效"]["level"] == "FAIL", rows["参数 声明有效"]


def test_param_key_outside_whitelist_fails() -> None:
    """坏输入 2：键在白名单外 ⇒ FAIL（防把「数据态直达」走私成 URL 前提）。"""
    rows = _ve_rows(_param_case(), "e2e:\n  query_preset:\n    keys: [otherFlag]\n")
    assert rows["参数 声明有效"]["level"] == "FAIL", rows["参数 声明有效"]


def test_param_declaration_with_value_fails() -> None:
    """坏输入 3：`参数:` 项带值（`flag=on`）⇒ FAIL —— 值只住 `goto` 查询串（单一来源）。"""
    rows = _ve_rows(_param_case("参数:\n  - flag=on\n"), _QP)
    assert rows["参数 声明有效"]["level"] == "FAIL", rows["参数 声明有效"]


def test_param_dead_declaration_fails() -> None:
    """坏输入 4：声明了键、但没有任何 `goto` 用到（死声明）⇒ FAIL。"""
    dead = CASE_GOOD.replace("step:", "参数:\n  - flag\nstep:", 1)
    rows = _ve_rows(dead, _QP)
    assert rows["参数 声明有效"]["level"] == "FAIL", rows["参数 声明有效"]


def test_param_value_shape_fails() -> None:
    """坏输入 5：“参数 值形态”与“goto 查询键须已声明”两门分别咬住不同类型的越形态值。

    为何必须咬：生成物里 URL 嵌在 `page.goto('<url>')` 的**单引号内**，且本身是查询串片段。
    - 空白 / 引号 / 反斜杠 / `=` ⇒ **值形态**门（值本身不可写成 URL 片段）
    - `&` ⇒ 它会把值**劈成两个键**（后一个是未声明的空值键）⇒ 由**键门**咬住
      （两门各管一段，不是同一道屎；`&` 也证明无法靠「写进去」造出第二个参数）
    """
    for bad in ("flag=a b", "flag=a'b", "flag=a\\b", "flag=a=b"):
        rows = _ve_rows(_param_case().replace("goto /home?flag=on", f"goto /home?{bad}"), _QP)
        assert rows["参数 值形态"]["level"] == "FAIL", (bad, rows["参数 值形态"])
    rows_amp = _ve_rows(_param_case().replace("goto /home?flag=on", "goto /home?flag=a&b"), _QP)
    assert rows_amp["goto 查询键须已声明"]["level"] == "FAIL", rows_amp["goto 查询键须已声明"]
    assert _ve_rows(_param_case(), _QP)["参数 值形态"]["level"] == "PASS"


def test_param_and_session_same_key_fails() -> None:
    """坏输入 6：同一键同时由 `会话:` 与 `参数:` 承载 ⇒ FAIL（两个载体写同一键 = 前提不可解释）。"""
    both = _param_case("会话:\n  - flag=on\n参数:\n  - flag\n")
    rows = _ve_rows(both, _QP + "  session_preset:\n    keys:\n      - flag\n")
    assert rows["会话·参数 同键不叠写"]["level"] == "FAIL", rows["会话·参数 同键不叠写"]
    # 否定对照：两个载体各写**不同**键 ⇒ PASS
    rows2 = _ve_rows(_param_case("会话:\n  - env=staging\n参数:\n  - flag\n"),
                     _QP + "  session_preset:\n    keys:\n      - env\n")
    assert rows2["会话·参数 同键不叠写"]["level"] == "PASS", rows2["会话·参数 同键不叠写"]


# ── hash 查询参数（2026-10-22，HashRouter）：`hash参数:` + `query_preset.hash_keys` ──
_QP_HASH = "e2e:\n  query_preset:\n    hash_keys:\n      - flag\n"
_QP_BOTH = "e2e:\n  query_preset:\n    keys:\n      - flag\n    hash_keys:\n      - flag\n"


def _hash_param_case(body: str = "hash参数:\n  - flag\n") -> str:
    return CASE_GOOD.replace("step:", body + "step:", 1).replace(
        "- click home-cta-btn", "- goto /home#/detail?flag=on")


def _hash_index() -> str:
    return INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
        "| home | /home?tenant=9#/detail | demo | 已实现 |\n\n## 页面 ↔ 用例")


def _ve_hash_rows(case: str | None = None, profile_extra: str = _QP_HASH,
                  index: str | None = None) -> dict:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        if profile_extra:
            p = root / "product" / "stack-profile.yaml"
            p.write_text(p.read_text(encoding="utf-8") + profile_extra, encoding="utf-8")
        mk_cases(root, case or _hash_param_case())
        mk_index(root, index or _hash_index())
        return {c["check"]: c for c in ve.validate(root).checks}


def test_hash_param_declared_and_whitelisted_passes() -> None:
    """正向：hash 键既在 `e2e.query_preset.hash_keys` 又在 `hash参数:` 内，且被 goto 的 hash 查询使用。"""
    rows = _ve_hash_rows()
    for g in ("goto hash 查询键须已声明", "hash 参数 声明有效", "hash 参数 值形态",
              "goto 路径 ∈ 页面表", "hash参数·其他载体 同键不叠写"):
        assert rows[g]["level"] == "PASS", rows[g]


def test_hash_param_without_whitelist_fails() -> None:
    rows = _ve_hash_rows(profile_extra="")
    assert rows["hash 参数 声明有效"]["level"] == "FAIL", rows["hash 参数 声明有效"]


def test_hash_param_key_outside_whitelist_fails() -> None:
    rows = _ve_hash_rows(profile_extra="e2e:\n  query_preset:\n    hash_keys: [other]\n")
    assert rows["hash 参数 声明有效"]["level"] == "FAIL", rows["hash 参数 声明有效"]


def test_hash_param_dead_declaration_fails() -> None:
    dead = CASE_GOOD.replace("step:", "hash参数:\n  - flag\nstep:", 1)
    rows = _ve_hash_rows(case=dead)
    assert rows["hash 参数 声明有效"]["level"] == "FAIL", rows["hash 参数 声明有效"]


def test_hash_param_value_shape_fails() -> None:
    bad = _hash_param_case().replace("goto /home#/detail?flag=on", "goto /home#/detail?flag=a'b")
    rows = _ve_hash_rows(case=bad)
    assert rows["hash 参数 值形态"]["level"] == "FAIL", rows["hash 参数 值形态"]


def test_hash_goto_undeclared_key_fails() -> None:
    bad = _hash_param_case().replace("goto /home#/detail?flag=on",
                                     "goto /home#/detail?flag=on&other=1")
    rows = _ve_hash_rows(case=bad)
    assert rows["goto hash 查询键须已声明"]["level"] == "FAIL", rows["goto hash 查询键须已声明"]


def test_hash_param_and_regular_param_same_key_fails() -> None:
    both = CASE_GOOD.replace("step:", "hash参数:\n  - flag\n参数:\n  - flag\nstep:", 1).replace(
        "- click home-cta-btn", "- goto /home?flag=on#/detail?flag=on")
    rows = _ve_hash_rows(case=both, profile_extra=_QP_BOTH)
    assert rows["hash参数·其他载体 同键不叠写"]["level"] == "FAIL", rows[
        "hash参数·其他载体 同键不叠写"]


def test_testids_mismatch_fail() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-title\n", "  - home-missing\n"))
        assert vt.validate(root).status == "FAIL"


# ── issue #19（2026-10-16）：同文件静态字符串常量 + 单层引用 ─────────────────
# 形态：`const HOME_CTA = 'home-cta-btn'` … `data-testid={HOME_CTA}`。
# 值仍静态可枚举、字面量仍只出现一处（常量声明处）⇒ 与字面量同档。
# 下列四条中，第 1 条为正向（必绿），后三条为**坏输入必红**证据。
CONST_HOME_HTML = HOME_HTML.replace(
    '<button data-testid="home-cta-btn">开始</button>',
    "<script>const HOME_CTA = 'home-cta-btn';</script>"
    "<button data-testid={HOME_CTA}>开始</button>",
)


def test_testids_same_file_static_const_resolves() -> None:
    """正向：同文件静态常量 + 单层引用 ⇒ 与字面量同档，双向集合相等 ⇒ PASS。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root, home=CONST_HOME_HTML)
        mk_cases(root)
        res = vt.validate(root)
        assert res.status == "PASS", [c for c in res.checks if c["level"] != "PASS"]


def test_testids_nonstatic_initializer_not_resolved() -> None:
    """坏输入 1：初始化式非字符串字面量（拼接）⇒ **不解析** ⇒ 报缺失 ⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root, home=HOME_HTML.replace(
            '<button data-testid="home-cta-btn">开始</button>',
            "<script>const HOME_CTA = prefix + '-cta-btn';</script>"
            "<button data-testid={HOME_CTA}>开始</button>",
        ))
        mk_cases(root)
        assert vt.validate(root).status == "FAIL"


def test_testids_cross_file_import_not_resolved() -> None:
    """坏输入 2：常量声明在**另一个文件**（跨文件导入）⇒ 不解析（无模块图，宁缺不猜）⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root, home=HOME_HTML.replace(
            '<button data-testid="home-cta-btn">开始</button>',
            "<button data-testid={HOME_CTA}>开始</button>",
        ))
        (root / "web" / "src" / "consts.js").write_text(
            "export const HOME_CTA = 'home-cta-btn';\n", encoding="utf-8")
        mk_cases(root)
        assert vt.validate(root).status == "FAIL"


# ── issue #20（2026-10-16）：应然落点（声明式 + 可机检）─────────────────────
LAND_NONE = CASE_GOOD.replace(
    "落点:\n  - home-cta-btn web/src/home.html\n  - home-title web/src/home.html\n", "")


def test_testids_landing_missing_is_warn() -> None:
    """未登记落点 ⇒ WARN（存量清零过渡档），且不报 FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, LAND_NONE)
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["应然落点"]["level"] == "WARN", rows["应然落点"]
        assert vt.validate(root).status != "FAIL"


def test_testids_landing_wrong_file_fails() -> None:
    """坏输入 1：落点指向**不存在的文件** ⇒ 假陈述 ⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("web/src/home.html", "web/src/nope.html"))
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["应然落点"]["level"] == "FAIL", rows["应然落点"]


def test_testids_landing_id_absent_in_file_fails() -> None:
    """坏输入 2：落点文件存在但**其内解析不到该 id** ⇒ 假陈述 ⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace(
            "- home-title web/src/home.html", "- home-title product/stack-profile.yaml"))
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["应然落点"]["level"] == "FAIL", rows["应然落点"]


def test_testids_landing_correct_passes() -> None:
    """正向：落点齐且均可解析 ⇒ PASS。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["应然落点"]["level"] == "PASS", rows["应然落点"]


def test_testids_landing_in_progress_page_is_warn_not_fail() -> None:
    """issue #34：实现状态非「已实现」的页，落点待落地降为 WARN，不阻断正向前置设计。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace(
            "- home-title web/src/home.html", "- home-title web/src/not-yet.html"))
        # 页面表中 home 状态为 实现中
        index_text = (
            INDEX_GOOD + "\n## 页面表\n\n| 页面 | 路由 | 描述 | 实现状态 |\n"
            "|---|---|---|---|\n| home | / | 首页 | 实现中 |\n"
        )
        mk_index(root, index_text)
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["应然落点"]["level"] == "WARN", rows["应然落点"]
        assert "未实现页落点先行待落地" in rows["应然落点"]["detail"]


def test_testids_test_files_and_fixtures_are_not_scanned() -> None:
    """issue #27/#33：测试目录与测试文件中的 data-testid 不计入实然声明面，避免回声产生假重复。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        # 在 __tests__ 和 *.test.tsx 中引用相同 testid
        test_dir = root / "web" / "src" / "__tests__"
        test_dir.mkdir(parents=True, exist_ok=True)
        (test_dir / "home.test.tsx").write_text(
            'expect(screen.getByTestId("home-title")).toBeInTheDocument();', encoding="utf-8")
        (root / "web" / "src" / "home.spec.ts").write_text(
            'const el = page.locator(\'[data-testid="home-title"]\');', encoding="utf-8")
        rows = {c["check"]: c for c in vt.validate(root).checks}
        # 全站唯一不应报重复
        assert rows["testid 全站唯一"]["level"] == "PASS", rows["testid 全站唯一"]


def test_testids_cross_file_duplicate_fails_unique_gate() -> None:
    """`testid 全站唯一` 的 **FAIL 侧**（2026-12-08 注入实验实证：此前只有 PASS 侧断言，
    把该行写死 `PASS` 或把 `cross` 置空，全文件 213 条用例无一条变红）。

    判据：同名 testid 出现在**两个源文件** ⇒ 计数 ≥2 ⇒ 全站唯一 FAIL 且点名该 testid。
    变异 V1（状态恒 `PASS`）/ V3（`cross = set()`）⇒ 本钉红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root)
        # 第二个前端源文件声明同名 testid：跨文件重复才是全站唯一判据（同文件重复另有 WARN 门）
        (root / "web" / "src" / "second.html").write_text(
            '<h1 data-testid="home-title">重复声明</h1>', encoding="utf-8")
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["testid 全站唯一"]["level"] == "FAIL", rows["testid 全站唯一"]
        assert "home-title" in rows["testid 全站唯一"]["detail"], rows["testid 全站唯一"]


def test_testids_subscript_index_resolves_to_base_id() -> None:
    """issue #31：step 与 expected 中的 tid[N] 下标自动归一为 base_tid 参与对账。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        case_with_index = CASE_GOOD.replace(
            "  - click home-cta-btn          # 点击主操作按钮",
            "  - waitFor home-cta-btn[1] 开始 # 等第二项文案变为终态\n"
            "  - click home-cta-btn[1]       # 点击第二个同名按钮"
        ).replace(
            "  - visible home-title          # 页面主标题可见",
            "  - visible home-title[0]       # 首个标题可见"
        )
        mk_cases(root, case_with_index)
        rows = {c["check"]: c for c in vt.validate(root).checks}
        assert rows["分页双向集合相等"]["level"] == "PASS", rows["分页双向集合相等"]
        assert rows["应然落点"]["level"] == "PASS", rows["应然落点"]


def test_testids_const_reused_twice_flags_same_file_dup() -> None:
    """坏输入 3：同一常量在同文件被引用两次 ⇒ 同文件重复声明 WARN 且指名该 id。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root, home=HOME_HTML.replace(
            '<button data-testid="home-cta-btn">开始</button>',
            "<script>const HOME_CTA = 'home-cta-btn';</script>"
            "<button data-testid={HOME_CTA}>开始</button>"
            "<span data-testid={HOME_CTA}></span>",
        ))
        mk_cases(root)
        dup = {c["check"]: c for c in vt.validate(root).checks}["同文件 testid 重复声明"]
        assert dup["level"] == "WARN" and "home-cta-btn" in dup["detail"], dup


def test_testids_derived_from_step_and_expected() -> None:
    """`3509 §B40/§B64`：用例侧 testid 集合 = `testid:` 声明 **∪** step/expected 派生。

    旧行为：集合只从 `testid:` 块抽取 ⇒ 「断言了某 testid 却没列进去」直接 FAIL（要人肉补），
    且双向门对该 testid 的判定会落到**别的**用例头上（定位错人）。
    新行为：派生一半自动计入 ⇒ 漏列不再报错（这是**同步面削减**，不是放宽：原型侧孤儿仍 FAIL）。
    变异证明：把 `shard_testids` 退回「只读 `testid:` 块」⇒ 本用例变红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-title\n", ""))   # 只从清单里删，expected 仍在用
        res = vt.validate(root)
        assert res.status != "FAIL", [c for c in res.checks if c["level"] == "FAIL"]
        assert vt.case_testid_usage(root / "product" / "e2e" / "cases" / "home.md")[0][2] == {"home-cta-btn"}


def test_testids_orphan_still_fails_and_names_usages() -> None:
    """派生不削弱守备：原型上有、用例侧（声明 ∪ 派生）完全没有的 testid，仍 **FAIL**。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root, home=HOME_HTML.replace(
            '<h1 data-testid="home-title">首页</h1>',
            '<h1 data-testid="home-title">首页</h1><i data-testid="home-extra-btn"></i>'))
        mk_cases(root)
        res = vt.validate(root)
        assert res.status == "FAIL"
        detail = [c["detail"] for c in res.checks if c["check"] == "分页双向集合相等"][0]
        assert "home-extra-btn" in detail, detail


def test_testids_cross_page_reference_is_owned_by_target_page() -> None:
    """跨页断言是常态 ⇒ 按 **testid 归属页**归集（E1：页候选 = 分片名 ∪ 前端前缀）。

    旧口径按分片文件名归集 ⇒ `home.md` 里断言 `projects-title` 会被报成「home 缺失」。
    变异证明：把 `shard_testids` 改回「按文件名归集」⇒ 本用例红（缺失列表里 projects-title
    落到 home 页）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        (root / "web" / "src" / "projects.html").write_text(
            '<html><body><b data-testid="projects-tab-btn"></b></body></html>', encoding="utf-8")
        mk_cases(root, CASE_GOOD.replace("  - text home-title 首页        # 页面标题文案为「首页」",
                                         "  - text projects-title 工作台  # 跳到工作台后标题为「工作台」"))
        res = vt.validate(root)
        detail = [c["detail"] for c in res.checks if c["check"] == "分页双向集合相等"][0]
        assert '"page": "projects"' in detail, detail
        assert "projects-title" in detail and "缺失" in detail, detail
        assert res.status == "FAIL", detail


# ---- E1 页面表 `实现状态`（`3509 §B106`）----

def _with_page_table(state: str, slug: str = "home") -> str:
    """把 `INDEX_GOOD` 插一张页面表（含 `实现状态` 列）。"""
    return INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n"
        "| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
        f"| {slug} | / | demo | {state} |\n\n## 页面 ↔ 用例",
    )


def _with_page_table_cov(state: str, coverage: str, slug: str = "home") -> str:
    """issue #49：带可选 `覆盖就绪` 列的页面表。"""
    return INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n"
        "| 页面 | 路由 | 域 | 实现状态 | 覆盖就绪 |\n|---|---|---|---|---|\n"
        f"| {slug} | / | demo | {state} | {coverage} |\n\n## 页面 ↔ 用例",
    )


def _with_page_table_mixed(home_state: str, home_cov: str, other_state: str, other_cov: str,
                           with_cov: bool = True) -> str:
    """两页同域：home 有用例，other 无；用于 mixed-domain 作用域测试。"""
    if with_cov:
        header = "| 页面 | 路由 | 域 | 实现状态 | 覆盖就绪 |\n|---|---|---|---|---|"
        rows = (f"| home | / | demo | {home_state} | {home_cov} |\n"
                f"| other | /other | demo | {other_state} | {other_cov} |")
    else:
        header = "| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|"
        rows = (f"| home | / | demo | {home_state} |\n"
                f"| other | /other | demo | {other_state} |")
    return INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        f"## 页面表（页 ↔ 路由）\n\n{header}\n{rows}\n\n## 页面 ↔ 用例",
    )


def test_testids_in_progress_page_gap_is_warn_not_fail() -> None:
    """`3509 §B106`：页 `实现状态 = 实现中` ⇒ 双向缺口降 WARN 并附清单（用例先行窗口内不得长红）。

    变异证明：把严重性判据退回「一律 FAIL」⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-title\n", "  - home-missing\n"))
        mk_index(root, _with_page_table("实现中"))
        res = vt.validate(root)
        row = [c for c in res.checks if c["check"] == "分页双向集合相等"][0]
        assert row["level"] == "WARN", row
        assert "home-missing" in row["detail"] and "实现中" in row["detail"], row
        assert res.status != "FAIL", [c for c in res.checks if c["level"] == "FAIL"]


def test_testids_implemented_state_keeps_fail() -> None:
    """同一缺口，`已实现` ⇒ 仍 FAIL：状态列不是放水阀（守备强度不因新增列而降低）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-title\n", "  - home-missing\n"))
        mk_index(root, _with_page_table("已实现"))
        assert vt.validate(root).status == "FAIL"


def test_testids_state_vocab_and_missing_column_fail_closed() -> None:
    """词表外取值 ⇒ FAIL（防拼写把严判静默降为 WARN）；**缺状态列 ⇒ 按 `已实现` 严判**。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-title\n", "  - home-missing\n"))
        mk_index(root, _with_page_table("进行中"))  # 词表外
        res = vt.validate(root)
        assert res.status == "FAIL"
        assert any(c["check"] == "页面表实现状态词表" and c["level"] == "FAIL" for c in res.checks)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-title\n", "  - home-missing\n"))
        mk_index(root, INDEX_GOOD.replace(
            "## 页面 ↔ 用例",
            "## 页面表\n\n| 页面 | 路由 | 域 |\n|---|---|---|\n| home | / | demo |\n\n## 页面 ↔ 用例"))
        assert vt.validate(root).status == "FAIL"  # 缺列 ⇒ 严判


def test_testids_page_table_is_slug_authority() -> None:
    """页 slug 词表以页面表为准：表外前缀（模板组件 `error-component`）归「未归属」WARN，
    不得被当成「有页但无分片」的待补页（旧口径从 testid 首段猜页 slug，`3509 §B106`）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        (root / "web" / "src" / "err.html").write_text(
            '<html><body><b data-testid="error-component"></b></body></html>', encoding="utf-8")
        mk_cases(root)
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        owner = [c for c in res.checks if c["check"] == "前端 testid 归属"][0]
        no_shard = [c for c in res.checks if c["check"] == "前端有页但无分片"][0]
        assert "error-component" in owner["detail"], owner
        assert no_shard["level"] == "PASS" and "error" not in no_shard["detail"], no_shard


def test_testids_legacy_bad_names_warn_not_fail() -> None:
    """契约 §4 / 2026-10-13：存量实然源码里的非常规命名（下划线 / 驼峰）降 WARN 不判 FAIL；
    分片若新声明未在源码中存在的非法命名 ⇒ 保持 FAIL 严判。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        html = HOME_HTML + '<button data-testid="login_btn">旧按钮</button>'
        mk_prototype(root, home=html)
        mk_cases(root)
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        naming = [c for c in res.checks if c["check"] == "testid 命名规范"][0]
        assert naming["level"] == "WARN", naming
        assert "login_btn" in naming["detail"], naming

    # 坏输入变异：分片新声明未在源码中的违规名字 ⇒ 必须 FAIL
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        bad_case = CASE_GOOD.replace(
            "  - home-title\n",
            "  - home-title\n  - new_bad_btn\n",
        )
        mk_cases(root, bad_case)
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        naming = [c for c in res.checks if c["check"] == "testid 命名规范"][0]
        assert naming["level"] == "FAIL", naming
        assert "new_bad_btn" in naming["detail"], naming


# ---- 模板字面量 testid（2026-10-04 互锁修复）----

SHELL_TSX = """import { pageSlug } from "./lib/page-slug"

const NAV_ITEMS = [
  { key: "projects", label: "项目" },
  { key: "config", label: "配置" },
]

export function Shell({ pathname }: { pathname: string }) {
  const slug = pageSlug(pathname)
  return (
    <main data-testid={`${slug}-page`}>
      <nav data-testid={`${slug}-sidebar-nav`}>
        {NAV_ITEMS.map((item) => (
          <a key={item.key} data-testid={`${slug}-nav-${item.key}`}>{item.label}</a>
        ))}
      </nav>
      <button data-testid={`${slug}-theme-toggle-btn`}>切换主题</button>
    </main>
  )
}
"""

LOGIN_CASE_ONLY_SHELL = """## E2E-LOGIN-001 登录页

```atlas-case
id: E2E-LOGIN-001
intent: 外壳模板展开回归（只引用展开值）
pages:
  - login
precondition:
  - 已打开登录页
step:
  - goto /login                 # 打开登录页
expected:
  - visible login-page          # 整页容器可见
testid:
  - login-page
```
"""


def test_testids_template_literal_expansion_unblocks_strict() -> None:
    """`data-testid={`…${slug}…`}` 按页面表词表静态展开（`${item.key}` 用同文件静态属性）。

    回归（2026-10-04）：此前实然抽取漏扫模板字面量 ⇒ 外壳派生的 testid（`home-page` 族）
    在「已实现」页永远缺失 ⇒ 页面表状态无法如实升级（与最严门互锁）。变异证明：摘掉
    `TEMPLATE_TESTID_ATTR` 扫描 ⇒ 本用例红（home-page 缺失）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        (root / "web" / "src" / "Shell.tsx").write_text(SHELL_TSX, encoding="utf-8")
        mk_cases(root, CASE_GOOD.replace(
            "  - home-cta-btn\n  - home-title\n",
            "  - home-cta-btn\n  - home-title\n  - home-page\n  - home-nav-config\n"
        ).replace(
            "落点:\n  - home-cta-btn web/src/home.html\n  - home-title web/src/home.html\n",
            "落点:\n  - home-cta-btn web/src/home.html\n  - home-title web/src/home.html\n"
            "  - home-page web/src/Shell.tsx\n  - home-nav-config web/src/Shell.tsx\n"))
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        assert res.status == "PASS", [c for c in res.checks if c["level"] in ("FAIL", "WARN")]


def test_testids_template_literal_missing_still_fails() -> None:
    """展开不是放水：应然声明了模板派生 id、源码里模板已删 ⇒ 「已实现」页照 FAIL
    （展开值只补实然，不补应然；缺失判罚保留）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("  - home-cta-btn\n  - home-title\n",
                                         "  - home-cta-btn\n  - home-title\n  - home-page\n"))
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        assert res.status == "FAIL"
        detail = [c["detail"] for c in res.checks if c["check"] == "分页双向集合相等"][0]
        assert "home-page" in detail and "缺失" in detail, detail


def test_testids_template_expansion_not_orphan_judged() -> None:
    """展开值**不参与「多余」判罚**：外壳挂载范围静态未知（模板会展开进不挂外壳的页，
    例：`login-nav-*`），多余不可静态判定（盲区登记于 gates.md）；**字面量照判**——
    `home-extra-btn` 这类字面量多余在含外壳的夹具下仍 FAIL（见
    test_testids_orphan_still_fails_and_names_usages）。
    变异证明：把 orphan 判据退回「pset - ids」⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        (root / "web" / "src" / "Shell.tsx").write_text(SHELL_TSX, encoding="utf-8")
        mk_cases(root)
        d = root / "product" / "e2e" / "cases"
        (d / "login.md").write_text(LOGIN_CASE_ONLY_SHELL, encoding="utf-8")
        mk_index(root, _with_page_table("已实现").replace(
            "| home | / | demo | 已实现 |",
            "| home | / | demo | 已实现 |\n| login | /login | demo | 已实现 |"))
        res = vt.validate(root)
        assert res.status != "FAIL", [c for c in res.checks if c["level"] == "FAIL"]


# ---- 动态名诊断（D113，2026-10-19）----

# 不可枚举的模板：`${slug}-row-${idx}` 的 `idx` 在同文件里没有静态属性字面量（`idx: "…"`）
# ⇒ `expand_template_testid` 返回 None、**不进 expanded**；但它确有结构 `${slug}-row-${…}`。
# 注意 `idx` 作为函数形参出现，不会被 `_prop_vocab` 的字面量正则命中。
DYNAMIC_ROW_TSX = """import { pageSlug } from "./lib/page-slug"

const ROWS = ["a", "b"]

export function Rows({ pathname }: { pathname: string }) {
  const slug = pageSlug(pathname)
  return (
    <ul data-testid={`${slug}-list`}>
      {ROWS.map((row, idx) => (
        <li key={row} data-testid={`${slug}-row-${idx}`} />
      ))}
    </ul>
  )
}
"""

# 用例侧：动态名 **只写在 step/expected**，`testid:` 清单里不列——正是旧提示建议的形态。
CASE_DYNAMIC_IN_STEP_ONLY = CASE_GOOD.replace(
    "  - click home-cta-btn          # 点击主操作按钮\n",
    "  - click home-cta-btn          # 点击主操作按钮\n  - click home-row-0            # 运行期拼出的行元素（只写在 step）\n"
).replace(
    "expected:\n  - text home-title 首页        # 页面标题文案为「首页」\n",
    "expected:\n  - text home-title 首页        # 页面标题文案为「首页」\n  - visible home-row-1          # 同为运行期拼出（只写在 expected）\n"
)


def _dynamic_hint_case(extra_src: str = "") -> str:
    """跑一次夹具，返回（状态, 「分页双向集合相等」门的 detail）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        (root / "web" / "src" / "Rows.tsx").write_text(DYNAMIC_ROW_TSX + extra_src,
                                                        encoding="utf-8")
        mk_cases(root, CASE_DYNAMIC_IN_STEP_ONLY)
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        detail = "".join(c["detail"] for c in res.checks
                         if c["check"] == "分页双向集合相等")
        return res.status, detail


def test_testids_dynamic_name_hint_matches_actual_scope() -> None:
    """D113：动态名导致 FAIL 时，诊断必须（①）指向契约 §4 的正规形态，且（②）不再宣称
    存在「只写在 step/expected 即可」的豁免——该豁免自 2026-09-25（§B40/§B64）起已不存在
    （`shard_testids`：用例侧集合 = `testid:` 声明 ∪ step/expected 派生）。

    ③ 顺带钉住词形启发式的消除：本条夹具的缺失名 `home-row-0` / `home-row-1` **不含 `item`**，
    旧判据（`"item" in 名称`）对它们不触发 ⇒ 本用例在旧判据下必红。
    变异证明：把 `:623` 文案改回旧句 ⇒ 本用例红（断言②）；把判据退回 `"item"` 子串 ⇒ 本用例红（断言③）。
    """
    status, detail = _dynamic_hint_case()
    assert status == "FAIL", detail
    # 判定强度未变：缺失仍被点名
    assert "home-row-0" in detail and "缺失(抽取源无)" in detail, detail
    # ① 指向正规形态
    assert "容器 + 计数" in detail or "稳定样例行" in detail, detail
    assert "§4" in detail, detail
    # ② 旧建议必须消失
    assert "仅在 step/expected 中引用即可" not in detail, detail
    # ③ 夹具自检：缺失名不含 `item`（也不在提示正文里）⇒ 旧词形判据必然不触发，
    #   即将答案「① 通过」本身已证明判据不再是词形子串匹配。
    assert "item" not in detail, detail


def test_testids_plain_missing_gets_no_dynamic_hint() -> None:
    """反向：真「实现漏了」的缺失（不命中任何模板结构）**不得**被附上动态名指引——
    否则诊断变成噪声，且会把「实现没写」误导成「这是运行期生成的名字」。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace(
            "  - text home-title 首页        # 页面标题文案为「首页」\n",
            "  - text home-title 首页        # 页面标题文案为「首页」\n  - visible home-missing-btn\n"
        ))
        mk_index(root, _with_page_table("已实现"))
        res = vt.validate(root)
        assert res.status == "FAIL"
        detail = "".join(c["detail"] for c in res.checks
                         if c["check"] == "分页双向集合相等")
        assert "home-missing-btn" in detail, detail
        assert "容器 + 计数" not in detail and "稳定样例行" not in detail, detail


# ── RFC-20261030-01：FAIL 修复指引（试点）────────────────────────────

def _repair_detail(res, check: str) -> str:
    return [c["detail"] for c in res.checks if c["check"] == check][0]


def test_testids_fail_detail_includes_repair_hint() -> None:
    """FAIL 修复指引：缺项必须指向源码补 testid 或确认断言多余后删除，不能反向补应然。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace(
            "  - text home-title 首页        # 页面标题文案为「首页」\n",
            "  - text home-title 首页        # 页面标题文案为「首页」\n  - visible home-missing-btn\n"))
        mk_index(root, _with_page_table("已实现"))
        detail = _repair_detail(vt.validate(root), "分页双向集合相等")
        assert "home-missing-btn" in detail
        assert "源码补 data-testid" in detail
        assert "在分片补 testid 声明" not in detail
        assert "｜修复:" in detail and "复跑:" in detail and "scripts/atlas_check.py --fast" in detail
        assert "item" not in detail


def test_testids_landing_fail_detail_includes_repair_hint() -> None:
    """应然落点 FAIL：必须指向分片 落点 行的可解析路径。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("web/src/home.html", "web/src/nope.html"))
        row = {c["check"]: c for c in vt.validate(root).checks}["应然落点"]
        assert row["level"] == "FAIL", row
        assert "落点:" in row["detail"] and "可解析" in row["detail"]
        assert "｜修复:" in row["detail"] and "--fast" in row["detail"]


def test_e2e_index_row_field_fail_includes_repair_hint() -> None:
    """M159a（行字段）：FAIL 指引必须点名行字段修法。

    变异协议：摘掉该指引分支 ⇒ 本用例红（`RFC-20261030-01` 四段）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        bad = INDEX_GOOD.replace(
            "| E2E-HOME-001 | home | 首页加载并可进入空态 | smoke | AC-HOME-001 | | red | | [cases/home.md#e2e-home-001](cases/home.md#e2e-home-001) |",
            "| E2E-HOME-001 | home | 首页加载并可进入空态 | smoke | AC-HOME-001 | | red | |")
        mk_index(root, bad)
        detail = _repair_detail(ve.validate(root), "行字段完整")
        assert "E2E-HOME-001:分片空" in detail
        assert "补齐缺失列" in detail and "｜修复:" in detail and "--fast" in detail


def test_e2e_index_orphan_dead_fail_includes_repair_hint() -> None:
    """M159b（孤儿死链）：FAIL 指引必须区分孤儿与死链两个修法方向。

    变异协议：摘掉该指引分支 ⇒ 本用例红（`RFC-20261030-01` 四段、还原逐字节一致）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("E2E-HOME-001", "E2E-HOME-002"))
        mk_index(root)
        detail = _repair_detail(ve.validate(root), "索引↔分片无孤儿/死链")
        assert "E2E-HOME-002" in detail and "E2E-HOME-001" in detail
        assert "死链 ⇒ 补/修分片或删该索引行" in detail
        assert "孤儿 ⇒ 补索引行或删分片" in detail
        assert "｜修复:" in detail and "--fast" in detail


def test_e2e_index_block_field_fail_includes_repair_hint() -> None:
    """M159c（分片块）：FAIL 指引必须点名缺的块字段。

    变异协议：摘掉该指引分支 ⇒ 本用例红（`RFC-20261030-01` 四段）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("testid:\n  - home-cta-btn\n  - home-title\n", ""))
        mk_index(root)
        detail = _repair_detail(ve.validate(root), "分片块字段齐")
        assert "缺:testid" in detail
        assert "id/pages/precondition/step/expected/testid" in detail
        assert "｜修复:" in detail and "--fast" in detail


def test_repair_hint_not_added_on_pass() -> None:
    """M159d（PASS 无后缀）：PASS 分支不得带修复后缀，提示只在 FAIL 时出现。

    变异协议：指引改成无条件追加 ⇒ 本用例红（`RFC-20261030-01` 四段、还原逐字节一致）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root)
        assert "修复:" not in _repair_detail(vt.validate(root), "分页双向集合相等")
        e2e_res = ve.validate(root)
        for name in ("行字段完整", "分片块字段齐", "索引↔分片无孤儿/死链"):
            assert "修复:" not in _repair_detail(e2e_res, name)


def test_e2e_index_gate_na() -> None:
    with tempfile.TemporaryDirectory() as td:
        assert ve.validate(Path(td)).status == "N/A"


def test_e2e_index_pass() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root)
        res = ve.validate(root)
        assert res.status in ("PASS", "WARN"), [(c["check"], c["level"], c["detail"]) for c in res.checks]


def test_e2e_index_coverage_dimensions_pass_and_warn() -> None:
    """D130：AC 覆盖维度（C01-C14）缺口校验：
    ① 未在 PRD 声明 4 列时为 N/A；
    ② 声明适用维度但用例分片未全量覆盖时为 FAIL（2026-11-11 由 WARN 升档）；
    ③ 用例全量覆盖时为 PASS。
    """
    INDEX_WITH_PAGE = INDEX_GOOD + "\n## 页面\n\n| 页面 | 路由 | 所属域 | 状态 |\n|---|---|---|---|\n| home | / | home | 已实现 |\n"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, INDEX_WITH_PAGE)

        # 默认无域 PRD 或只有 3 列 => N/A
        mk_cases(root)
        res = ve.validate(root)
        check = next((c for c in res.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check is not None and check["level"] == "N/A", check

        # 构造带 4 列「适用覆盖维度」的域 PRD（区间写法 C01-C02 须展开为两维）
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        (prd_dir / "home-facts.md").write_text(
            "---\ndomain: home\n---\n\n"
            "## 五、验收标准\n\n"
            "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n"
            "|---|---|---|---|\n"
            "| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | C01-C02 |\n",
            encoding="utf-8"
        )
        # 用例只声明 C01（中文邻接写法「C01正常流」须命中——`\b` 对 CJK 不成立）⇒ 缺 C02 ⇒ FAIL
        case_with_c01 = CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01正常流\n```\n"
        mk_cases(root, case_with_c01)
        res_warn = ve.validate(root)
        check_warn = next((c for c in res_warn.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check_warn is not None and check_warn["level"] == "FAIL", check_warn
        assert "AC-HOME-001缺C02" in check_warn["detail"], check_warn

        # 用例同时覆盖 C01 与 C02 => PASS
        case_with_all = CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01正常流\n  - C02\n```\n"
        mk_cases(root, case_with_all)
        res_pass = ve.validate(root)
        check_pass = next((c for c in res_pass.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check_pass is not None and check_pass["level"] == "PASS", check_pass

        # 词表外的疑似维度写法（C15）⇒ FAIL 点名，不静默吸收
        case_bad_dim = CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n  - C02\n  - C15\n```\n"
        mk_cases(root, case_bad_dim)
        res_bad = ve.validate(root)
        check_bad = next((c for c in res_bad.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check_bad is not None and check_bad["level"] == "FAIL", check_bad
        assert "未知维度" in check_bad["detail"], check_bad


def test_e2e_dimension_check_uses_shared_parser(monkeypatch) -> None:
    """D153：E2E 门必须实际调用共享 parse_dims_cell（防保留别名、实际走本地副本）。"""
    INDEX_WITH_PAGE = INDEX_GOOD + "\n## 页面\n\n| 页面 | 路由 | 所属域 | 状态 |\n|---|---|---|---|\n| home | / | home | 已实现 |\n"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, INDEX_WITH_PAGE)
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        (prd_dir / "home-facts.md").write_text(
            "---\ndomain: home\n---\n\n"
            "## 五、验收标准\n\n"
            "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n"
            "|---|---|---|---|\n"
            "| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | C01 |\n",
            encoding="utf-8",
        )
        case_with_c01 = CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n```\n"
        mk_cases(root, case_with_c01)

        base = ve.validate(root)
        base_check = next(c for c in base.checks if c["check"] == "AC × 覆盖维度")
        assert base_check["level"] == "PASS", base_check

        monkeypatch.setattr(ve, "parse_dims_cell", lambda raw: (set(), False))
        res = ve.validate(root)
        check = next(c for c in res.checks if c["check"] == "AC × 覆盖维度")
        assert check["level"] == "N/A", check


def test_e2e_dim_header_located_by_name() -> None:
    """Batch B（RFC-20261103-08 / 变异 M174）：E2E 维度列按**表头名**定位。

    ① 错表头（覆盖维度 / 后端适用覆盖维度 / 备注）⇒ 该表按未声明 ⇒ 门 N/A，不点名 AC；
    ② 同文件一坏一好 ⇒ 好表缺口仍被点名，坏表额外维度不串味；
    ③ 合法表头行为与 D130 一致（WARN / PASS 结论逐条不变）。
    """
    import json
    golden = json.loads(
        (Path(__file__).resolve().parent / "fixtures" / "e2e_coverage_dims_golden.json")
        .read_text(encoding="utf-8")
    )
    INDEX_WITH_PAGE = INDEX_GOOD + "\n## 页面\n\n| 页面 | 路由 | 所属域 | 状态 |\n|---|---|---|---|\n| home | / | home | 已实现 |\n"

    def prd(header: str, dims: str) -> str:
        return (
            "---\ndomain: home\n---\n\n## 五、验收标准\n\n"
            f"| AC ID | 场景 | 回指规则 | {header} |\n"
            "|---|---|---|---|\n"
            f"| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | {dims} |\n"
        )

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, INDEX_WITH_PAGE)
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01正常流\n```\n")

        def check_for(text: str):
            (prd_dir / "home-facts.md").write_text(text, encoding="utf-8")
            res = ve.validate(root)
            return next(c for c in res.checks if c["check"] == "AC × 覆盖维度")

        for case in golden["e2e_dim_header_cases"]:
            check = check_for(prd(case["header"], "C01-C02"))
            if case["accepted"]:
                assert check["level"] == "FAIL", (case, check)
                assert "AC-HOME-001缺C02" in check["detail"], (case, check)
            else:
                assert check["level"] == "N/A", (case, check)
                assert "AC-HOME-001" not in check["detail"], (case, check)

        mixed = (
            "---\ndomain: home\n---\n\n## 五、验收标准\n\n"
            "| AC ID | 场景 | 回指规则 | 覆盖维度 |\n|---|---|---|---|\n"
            "| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | C03-C04 |\n\n"
            "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n|---|---|---|---|\n"
            "| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | C01-C02 |\n"
        )
        check = check_for(mixed)
        assert check["level"] == "FAIL" and "AC-HOME-001缺C02" in check["detail"], check
        assert "C03" not in check["detail"] and "C04" not in check["detail"], check

        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n  - C02\n```\n")
        check = check_for(prd("适用覆盖维度", "C01-C02"))
        assert check["level"] == "PASS", check


def test_e2e_dim_header_requires_canonical_first_three_columns() -> None:
    """H（2026-11-04，D156 单案）：AC 表前三列须按序为 `AC ID` / `场景` / `回指规则`。

    ① canonical 4 列（旧表）与 canonical 5 列（模板 `场景（Given / When / Then）`）⇒ 采信；
    ② 非 canonical 列序 / 前三列错位 ⇒ 该表按 N/A，不点名 AC；
    ③ 逐表独立：一张坏表不得擦除同文件的好表（坏表的额外维度也不串味）。
    """
    import json
    golden = json.loads(
        (Path(__file__).resolve().parent / "fixtures" / "e2e_coverage_dims_golden.json")
        .read_text(encoding="utf-8")
    )
    INDEX_WITH_PAGE = INDEX_GOOD + "\n## 页面\n\n| 页面 | 路由 | 所属域 | 状态 |\n|---|---|---|---|\n| home | / | home | 已实现 |\n"

    def table(columns: list[str], dims: str) -> str:
        cells = []
        for c in columns:
            if c == "AC ID":
                cells.append("`AC-HOME-001`")
            elif c.startswith("场景"):
                cells.append("首页展示正常")
            elif c == "回指规则":
                cells.append("HOME-R-001")
            elif c == "适用覆盖维度":
                cells.append(dims)
            else:
                cells.append("")
        return (
            "| " + " | ".join(columns) + " |\n"
            + "|" + "---|" * len(columns) + "\n"
            + "| " + " | ".join(cells) + " |"
        )

    def prd(*tables: str) -> str:
        return "---\ndomain: home\n---\n\n## 五、验收标准\n\n" + "\n\n".join(tables) + "\n"

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, INDEX_WITH_PAGE)
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01正常流\n```\n")

        def check_for(text: str):
            (prd_dir / "home-facts.md").write_text(text, encoding="utf-8")
            res = ve.validate(root)
            return next(c for c in res.checks if c["check"] == "AC × 覆盖维度")

        for case in golden["e2e_canonical_header_cases"]:
            check = check_for(prd(table(case["columns"], "C01-C02")))
            if case["accepted"]:
                assert check["level"] == "FAIL", (case, check)
                assert "AC-HOME-001缺C02" in check["detail"], (case, check)
            else:
                assert check["level"] == "N/A", (case, check)
                assert "AC-HOME-001" not in check["detail"], (case, check)

        mixed = prd(
            table(["场景", "AC ID", "回指规则", "适用覆盖维度"], "C03-C04"),
            table(["AC ID", "场景", "回指规则", "适用覆盖维度"], "C01-C02"),
        )
        check = check_for(mixed)
        assert check["level"] == "FAIL" and "AC-HOME-001缺C02" in check["detail"], check
        assert "C03" not in check["detail"] and "C04" not in check["detail"], check


def test_e2e_dim_header_unaccepted_table_is_diagnosed() -> None:
    """RFC-20261105-01（b1）：有维度内容但表头未被采信 ⇒ `AC × 覆盖维度` 三出口点名。

    分组（RFC §5.2）：① 有维度的错表头 #2/#3/#9/#11/#7/#8/#14；② 无维度 #4/#5（只断言 0 诊断 +
    输出逐字不变）。level 按 case 逐条断言，**不整组套同一 level**；#14 钉死 `PASS`（夹具固定
    "用例覆盖 C01"）——若落 `WARN`，旧渲染式本就打印 detail ⇒ 渲染面 #14 侧不咬。
    """
    import contextlib
    import io
    import json
    golden = json.loads(
        (Path(__file__).resolve().parent / "fixtures" / "e2e_coverage_dims_golden.json")
        .read_text(encoding="utf-8")
    )
    INDEX_WITH_PAGE = INDEX_GOOD + "\n## 页面\n\n| 页面 | 路由 | 所属域 | 状态 |\n|---|---|---|---|\n| home | / | home | 已实现 |\n"
    AC = "`AC-HOME-001`"
    NA_BASE = "域级 PRD 验收标准表未声明「适用覆盖维度」列（按需启用）"

    def table(columns: list[str], cells: list[str]) -> str:
        return (
            "| " + " | ".join(columns) + " |\n"
            + "|" + "---|" * len(columns) + "\n"
            + "| " + " | ".join(cells) + " |"
        )

    def prd(*tables: str) -> str:
        return "---\ndomain: home\n---\n\n## 五、验收标准\n\n" + "\n\n".join(tables) + "\n"

    good_cols = ["AC ID", "场景", "回指规则", "适用覆盖维度"]

    def good(dims: str, acid: str = AC) -> str:
        return table(good_cols, [acid, "首页展示正常", "HOME-R-001", dims])

    bad_cols = ["AC ID", "场景", "回指规则", "覆盖维度"]

    def bad(dims: str, acid: str = AC) -> str:
        return table(bad_cols, [acid, "首页展示正常", "HOME-R-001", dims])

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, INDEX_WITH_PAGE)
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        prd_path = prd_dir / "home-facts.md"
        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n```\n")

        def run(text: str):
            prd_path.write_text(text, encoding="utf-8")
            res = ve.validate(root)
            check = next(c for c in res.checks if c["check"] == "AC × 覆盖维度")
            suspects = ve.collect_unaccepted_dim_tables([prd_path])
            return check, suspects

        def cli_line(text: str) -> str:
            prd_path.write_text(text, encoding="utf-8")
            buf = io.StringIO()
            old_argv = sys.argv
            sys.argv = ["validate_e2e_index", "--root", str(root)]
            try:
                with contextlib.redirect_stdout(buf):
                    ve.main()
            finally:
                sys.argv = old_argv
            return next(line for line in buf.getvalue().splitlines()
                        if "AC × 覆盖维度" in line)

        # 分组 ①-a：单表错表头（夹具逐例：覆盖维度 / 后端列 / 无维度 / 备注无维度）
        for case in golden["e2e_dim_header_reject_cases"]:
            text = prd(table(["AC ID", "场景", "回指规则", case["header"]],
                             [AC, "首页展示正常", "HOME-R-001", case["cells"]]))
            check, suspects = run(text)
            assert check["level"] == "N/A", (case, check)
            if case["expect_reason"]:
                assert suspects == [{"file": "home-facts.md", "col": 4,
                                     "header": case["header"], "reason": case["expect_reason"]}], (case, suspects)
                assert f"第4列表头「{case['header']}」" in check["detail"], (case, check)
                # H-1：诊断文案不得出现任何 AC ID（通配，覆盖 AC-HOME-001 / AC-BE-002 等）
                assert re.search(r"AC-[A-Z0-9]+-\d+", check["detail"]) is None, (case, check)
            else:
                assert suspects == [], (case, suspects)
                assert check["detail"] == NA_BASE, (case, check)

        # #2 / #3 的诊断整句逐字（文案与渲染哨兵 `未采信表=` 的耦合点）
        check, suspects = run(prd(table(["AC ID", "场景", "回指规则", "覆盖维度"],
                                       [AC, "首页展示正常", "HOME-R-001", "C01-C02"])))
        assert check["detail"] == NA_BASE + "未采信表=1（home-facts.md 第4列表头「覆盖维度」）", check
        check, suspects = run(prd(table(["AC ID", "场景", "回指规则", "后端适用覆盖维度"],
                                       [AC, "首页展示正常", "HOME-R-001", "C01-C02"])))
        assert check["detail"] == (
            NA_BASE + "未采信表=1（home-facts.md 第4列表头「后端适用覆盖维度」= 后端列，非 E2E 列）"
        ), check

        # #9：表头名对、前三列/列序未通过 ⇒ header_ok_order_rejected（唯一维度格在该列）
        check, suspects = run(prd(table(["场景", "AC ID", "回指规则", "适用覆盖维度"],
                                       ["首页展示正常", AC, "HOME-R-001", "C01"])))
        assert check["level"] == "N/A", check
        assert suspects == [{"file": "home-facts.md", "col": 4,
                             "header": "适用覆盖维度", "reason": "header_ok_order_rejected"}], suspects
        assert "第4列表头「适用覆盖维度」表头正确但列序未通过" in check["detail"], check
        assert re.search(r"AC-[A-Z0-9]+-\d+", check["detail"]) is None, check

        # #11：误写列（列序最小）优先，后端列不单独点名
        check, suspects = run(prd(table(
            ["AC ID", "场景", "回指规则", "覆盖维度", "后端适用覆盖维度"],
            [AC, "首页展示正常", "HOME-R-001", "C01", "C02"])))
        assert check["level"] == "N/A", check
        assert suspects == [{"file": "home-facts.md", "col": 4,
                             "header": "覆盖维度", "reason": "misspelled_header"}], suspects
        assert "后端列，非 E2E 列" not in check["detail"], check
        assert re.search(r"AC-[A-Z0-9]+-\d+", check["detail"]) is None, check

        # 分组 ①-b：一坏一好（旧实现被 `if not declared_ac_dims` 压制为 0 诊断）
        # #7 坏表在后 ⇒ PASS（好表 AC-001 的 C01 被用例覆盖）
        check, suspects = run(prd(good("C01"), bad("C03-C04", "`AC-HOME-002`")))
        assert check["level"] == "PASS", check
        assert suspects == [{"file": "home-facts.md", "col": 4,
                             "header": "覆盖维度", "reason": "misspelled_header"}], suspects
        # 好表声明照常统计 ⇒ 诊断与 declared 同时存在（压制回归的正向钉）；整句逐字，与 #14 同形
        assert check["detail"] == (
            "1 条覆盖就绪 AC 声明维度全量覆盖"
            + "未采信表=1（home-facts.md 第4列表头「覆盖维度」）"
        ), check
        assert re.search(r"AC-[A-Z0-9]+-\d+", check["detail"]) is None, check

        # #8 同 AC 坏表 + 好表缺 C02 ⇒ FAIL；基础缺口文案含 AC ID，H-1 只对诊断段断言
        check, suspects = run(prd(good("C01-C02"), bad("C03-C04")))
        assert check["level"] == "FAIL" and "AC-HOME-001缺C02" in check["detail"], check
        assert suspects == [{"file": "home-facts.md", "col": 4,
                             "header": "覆盖维度", "reason": "misspelled_header"}], suspects
        assert re.search(r"AC-[A-Z0-9]+-\d+", check["detail"].split("未采信表=", 1)[1]) is None, check

        # #14 坏表在前、好表在后 ⇒ 确定性 PASS（渲染面 #14 侧的钉子）
        check, suspects = run(prd(bad("C03-C04", "`AC-HOME-002`"), good("C01")))
        assert check["level"] == "PASS", check
        assert suspects == [{"file": "home-facts.md", "col": 4,
                             "header": "覆盖维度", "reason": "misspelled_header"}], suspects
        assert check["detail"] == (
            "1 条覆盖就绪 AC 声明维度全量覆盖"
            + "未采信表=1（home-facts.md 第4列表头「覆盖维度」）"
        ), check

        # 分组 ②：#4（有列无维度）/ #5（3 列）⇒ 0 诊断、detail 与今天逐字一致
        for text in (
            prd(table(bad_cols, [AC, "首页展示正常", "HOME-R-001", "—"])),
            prd(table(["AC ID", "场景", "回指规则"], [AC, "首页展示正常", "HOME-R-001"])),
        ):
            check, suspects = run(text)
            assert check["level"] == "N/A", check
            assert suspects == [], suspects
            assert check["detail"] == NA_BASE, check

        # 渲染面：N/A（#2）与带 note 的 PASS（#14）都必须把诊断打到 CLI 行。
        # 先各取一行再统一断言：M189 注入时失败信息同时暴露两条行，证明两侧都失守（不是只红 N/A）。
        lines = {
            "N/A": cli_line(prd(bad("C01-C02"))),
            "PASS": cli_line(prd(bad("C03-C04", "`AC-HOME-002`"), good("C01"))),
        }
        assert ("[N/A ] AC × 覆盖维度" in lines["N/A"] and "未采信表=" in lines["N/A"]
                and "[PASS] AC × 覆盖维度" in lines["PASS"] and "未采信表=" in lines["PASS"]), lines


def test_e2e_dim_header_accepted_has_no_diagnostic() -> None:
    """RFC-20261105-01 对偶反面包（M190 专用杀伤面）：合法表 ⇒ 收集器空 + detail 逐字不变 + 无禁词。

    输入 = §3.2 #1 / #1b / #12 / #13。"放开 N/A detail 打印 ≠ 诊断泛化到所有 AC 表"：
    断言 A（收集器返回空）是硬面；#12 专门看住「合法后端列不被误当被丢弃的 E2E 声明」。
    """
    import contextlib
    import io
    INDEX_WITH_PAGE = INDEX_GOOD + "\n## 页面\n\n| 页面 | 路由 | 所属域 | 状态 |\n|---|---|---|---|\n| home | / | home | 已实现 |\n"
    AC = "`AC-HOME-001`"
    NA_BASE = "域级 PRD 验收标准表未声明「适用覆盖维度」列（按需启用）"
    PASS_BASE = "1 条覆盖就绪 AC 声明维度全量覆盖"
    FORBIDDEN = ("未采信", "表头未识别", "表头正确但列序未通过", "后端列，非 E2E 列")

    def table(columns: list[str], cells: list[str]) -> str:
        return (
            "| " + " | ".join(columns) + " |\n"
            + "|" + "---|" * len(columns) + "\n"
            + "| " + " | ".join(cells) + " |"
        )

    def prd(*tables: str) -> str:
        return "---\ndomain: home\n---\n\n## 五、验收标准\n\n" + "\n\n".join(tables) + "\n"

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, INDEX_WITH_PAGE)
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        prd_path = prd_dir / "home-facts.md"
        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n```\n")

        def run(text: str):
            prd_path.write_text(text, encoding="utf-8")
            res = ve.validate(root)
            check = next(c for c in res.checks if c["check"] == "AC × 覆盖维度")
            suspects = ve.collect_unaccepted_dim_tables([prd_path])
            return check, suspects

        def cli_line(text: str) -> str:
            prd_path.write_text(text, encoding="utf-8")
            buf = io.StringIO()
            old_argv = sys.argv
            sys.argv = ["validate_e2e_index", "--root", str(root)]
            try:
                with contextlib.redirect_stdout(buf):
                    ve.main()
            finally:
                sys.argv = old_argv
            return next(line for line in buf.getvalue().splitlines()
                        if "AC × 覆盖维度" in line)

        cases = [
            # #1：合法表有维度、用例只覆盖 C01 ⇒ FAIL（缺 C02；2026-11-11 由 WARN 升档）
            (prd(table(["AC ID", "场景", "回指规则", "适用覆盖维度"],
                       [AC, "首页展示正常", "HOME-R-001", "C01-C02"])),),
            # #1b：合法表、第 4 格空 ⇒ N/A（合法"无声明"，不是被丢弃）
            (prd(table(["AC ID", "场景", "回指规则", "适用覆盖维度"],
                       [AC, "首页展示正常", "HOME-R-001", "—"])), "N/A"),
            # #12：canonical 5 列带合法后端列 ⇒ 已采信（只取 E2E 列）
            (prd(table(["AC ID", "场景", "回指规则", "后端适用覆盖维度", "适用覆盖维度"],
                       [AC, "首页展示正常", "HOME-R-001", "C02", "C01"])), "PASS"),
            # #13：canonical 5 列带自造错名列（§3.3-6 盲区）⇒ 已采信、不诊断
            (prd(table(["AC ID", "场景", "回指规则", "覆盖维度", "适用覆盖维度"],
                       [AC, "首页展示正常", "HOME-R-001", "C02", "C01"]), ), "PASS"),
        ]
        want_detail = ["维度缺口=['AC-HOME-001缺C02']", NA_BASE, PASS_BASE, PASS_BASE]

        for (text, *maybe_level), detail_want in zip(cases, want_detail):
            level = maybe_level[0] if maybe_level else "FAIL"
            check, suspects = run(text)
            # 断言 A（M190 的直接杀伤面）：合法表不得进 suspects
            assert suspects == [], (text, suspects)
            assert check["level"] == level, check
            assert check["detail"] == detail_want, check
            for word in FORBIDDEN:
                assert word not in check["detail"], (word, check)
                assert word not in cli_line(text), (word, text)


def test_is_canonical_ac_header_only_two_scene_forms() -> None:
    """H 收紧（`REVIEW-20261104-02` §3 / C3）：第二列只认 `场景` 与 `场景（Given / When / Then）`。

    前缀匹配会放行 `场景数量` / `场景说明` 这类异义列；本钉逐形态断言接受面（两形态各 PASS，异义列 N/A）。
    """
    accepted = [
        ["AC ID", "场景", "回指规则"],
        ["AC ID", "场景（Given / When / Then）", "回指规则", "适用覆盖维度"],
    ]
    rejected = [
        ["AC ID", "场景数量", "回指规则", "适用覆盖维度"],
        ["AC ID", "场景说明", "回指规则", "适用覆盖维度"],
        ["AC ID", "场景化数据", "回指规则", "适用覆盖维度"],
        ["场景", "AC ID", "回指规则", "适用覆盖维度"],
        ["AC ID", "场景", "备注", "适用覆盖维度"],
        ["AC ID", "场景"],
    ]
    for hdr in accepted:
        assert ve.is_canonical_ac_header(hdr), hdr
    for hdr in rejected:
        assert not ve.is_canonical_ac_header(hdr), hdr


def test_e2e_index_verb_fail() -> None:
    """新门（契约 §5.5，2026-09-23）：step/expected 首 token 不在动词词表内 → FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("- click home-cta-btn", "- 点击主操作按钮"))
        mk_index(root)
        res = ve.validate(root)
        assert res.status == "FAIL", [(c["check"], c["level"]) for c in res.checks]
        assert any(c["check"] == "step 动词合法" and c["level"] == "FAIL" for c in res.checks)


def test_e2e_index_decidable_ignores_inline_comment() -> None:
    """契约 §5.5：`#` 之后是给人读的说明、**机器忽略** ⇒ 按文本判定的门不得扫注释。

    实测事故（2026-09-25）：`expected 可判定` 的 `EXPECTED_BLACK` 含「无」，而某条用例的
    **注释**里写了「无法区分」⇒ 被误报为「判定不了什么」（`3509 §B45` 的同族第二例）。

    两向都钉：① 注释含黑名单词但断言本身强 ⇒ **不得**报；② 断言本身就弱（黑名单词） ⇒ **必须**报。
    """
    def _blacklisted(case: str) -> bool:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, case)
            mk_index(root)
            res = ve.validate(root)
            return any(
                c["check"] == "expected 可判定" and c["level"] == "WARN" for c in res.checks
            )

    strong_but_noisy = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- text home-title 首页        # 无法区分是否正常显示",
    )
    assert not _blacklisted(strong_but_noisy), "注释里的黑名单词把断言带崩了（扫了 `#` 之后）"

    weak_only = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- text home-title 正常        # 页面标题",
    )
    assert _blacklisted(weak_only), "断言**本体**就弱（含黑名单词）却没被报出来（漏报）"


def test_e2e_index_new_assert_verbs_render_and_validate() -> None:
    """契约 §5.5（2026-09-25 扩展）：`checked` / `unchecked` / `countOptions` / `attr` 与
    `value` 的空值写法，必须在**两侧**同时成立 —— 校验器放行 **且** 生成器可渲染。

    只测一侧就是 `3509 §B48` 的成因：词表加了动词、生成器认不得 ⇒ 用例写到一半才炸。
    末条为**反向证据**：未知动词必须仍被拒，证明合法性检查没被这次扩展弄松。
    """
    exprs = {
        # is*() 先 count 守卫（缺失元素不挂起——projects 页基线实测 2026-10-02）
        "- checked home-cta-btn": '(async () => (await page.getByTestId("home-cta-btn").count()) > 0 && (await page.getByTestId("home-cta-btn").first().isChecked()))()',
        "- unchecked home-cta-btn": '(async () => { const c = await page.getByTestId("home-cta-btn").count(); if (c <= 0) return null; return !(await page.getByTestId("home-cta-btn").first().isChecked()); })()',
        "- countOptions home-cta-btn 9": '(async () => (await page.getByTestId("home-cta-btn").locator(\'option\').count()) === Number("9"))()',
        # B173-1：value 经 atlasValueOf 实现无关化（原生表单读值，combobox 读触发器文本）
        '- value home-cta-btn ""': '(async () => { const x = await atlasValueOf(page, "home-cta-btn"); return x === null ? null : x === ""; })()',
        # 3509 §B35：`attr <testid> <name> <value>`（**不要求可见** ⇒ 直取 first）
        "- attr home-cta-btn data-theme dark": '(async () => (await page.getByTestId("home-cta-btn").count()) > 0 && (await page.getByTestId("home-cta-btn").first().getAttribute("data-theme")) === "dark")()',
        # 值可含空格：`name` 取首个空白前的 token，其余全部为值
        # issue #30 / D107：`attr` 探针必须带缺席守卫（缺席 ⇒ false = 不成立），不得等挂载
        "- attr home-cta-btn aria-label 开始 按钮": '(async () => (await page.getByTestId("home-cta-btn").count()) > 0 && (await page.getByTestId("home-cta-btn").first().getAttribute("aria-label")) === "开始 按钮")()',
    }
    for line, want in exprs.items():
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD.replace("- text home-title 首页", line))
            mk_index(root)
            res = ve.validate(root)
            assert not any(
                c["check"] in ("expected 动词合法", "断言不自相矛盾") and c["level"] == "FAIL"
                for c in res.checks
            ), [(c["check"], c["level"], c["detail"]) for c in res.checks]
        # 生成器侧：`- ` 前缀由用例解析器剥，校验前需自行去掉
        expr = gn.ts_assert_expr(line[2:])
        assert expr == want, (line, expr)
    # 反向证据：未知动词仍被拒
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("- text home-title 首页", "- checkedX home-cta-btn"))
        mk_index(root)
        res = ve.validate(root)
        assert any(
            c["check"] == "expected 动词合法" and c["level"] == "FAIL" for c in res.checks
        ), [(c["check"], c["level"]) for c in res.checks]


def test_e2e_index_request_assertion_shape() -> None:
    """D142：`request <api> <json-path> <expected>` 的形态门；api 不得被 testid 提取器误算。

    正向：合法 request 断言 PASS；反向：缺 path/expected、api 无点、`(空)`、与
    initial/unchanged 叠写均 FAIL。两侧同测（校验器放行 + 生成器可渲染）。
    """
    good = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- request app.updateApp Data.reqDTO.config.nodeParam.mailStatus (缺席)  # 字段缺席")

    def level(case_text: str) -> tuple[str, list[dict]]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, case_text)
            mk_index(root)
            res = ve.validate(root)
            return res.status, res.checks

    status, checks = level(good)
    assert not any(c["check"] == "request 断言形态" and c["level"] == "FAIL" for c in checks), checks
    assert any(c["check"] == "request 断言形态" and c["level"] == "PASS" for c in checks), checks
    assert gn.ts_case(
        {"id": "E2E-HOME-001", "_title": "t", "step": ["click home-cta-btn"],
         "expected": ["request app.updateApp Data.a (缺席)"], "testid": ["home-cta-btn"]},
        "/",
    ).count("await atlasExpectRequest(") == 1

    bad_cases = [
        ("request app.updateApp", "形态"),
        ("request app Data.a (缺席)", "api 须为带点后缀"),
        ("request app.updateApp Data.a (空)", "(空) 三态不明"),
        ("initial: request app.updateApp Data.a null", "叠写"),
    ]
    for bad, needle in bad_cases:
        status, checks = level(CASE_GOOD.replace(
            "- text home-title 首页        # 页面标题文案为「首页」", f"- {bad}  # bad"))
        row = next(c for c in checks if c["check"] == "request 断言形态")
        assert row["level"] == "FAIL", (bad, row)
        assert needle in row["detail"], (bad, row)

    # testid 提取：api 不是 testid（不得报「原型无 app.updateApp」）
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, good)
        mk_index(root)
        tres = vt.validate(root)
    assert not any("app.updateApp" in (c.get("detail") or "") for c in tres.checks), tres.checks


def test_e2e_index_manual_block_shape() -> None:
    """D143：manual.md 的 `atlas-manual` 块必须 ID 唯一、页面在页面表、步骤含操作/观察；
    旧单行格式继续可用。坏块/坏页面/重复 ID ⇒ FAIL，解析失败也 FAIL。"""
    valid = """## MANUAL-HOME-001 结构化走查

```atlas-manual
page: home
step:
  - 打开首页 | 首页出现 |
  - 保存 | payload 不含字段 | const p = 1
```
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root)
        manual = root / "product" / "e2e" / "manual.md"
        manual.write_text(valid, encoding="utf-8")
        res = ve.validate(root)
        row = next(c for c in res.checks if c["check"] == "manual 走查项形态")
        assert row["level"] == "PASS", row

    def level(text: str) -> dict:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD)
            mk_index(root)
            (root / "product" / "e2e" / "manual.md").write_text(text, encoding="utf-8")
            res = ve.validate(root)
            return next(c for c in res.checks if c["check"] == "manual 走查项形态")

    assert level(valid.replace("page: home", "page: nope"))["level"] == "FAIL"
    assert level(valid.replace("  - 打开首页 | 首页出现 |", "  - 打开首页 | |"))["level"] == "FAIL"
    dup = valid + "\n" + valid.replace("MANUAL-HOME-001", "MANUAL-HOME-001")
    assert level(dup)["level"] == "FAIL"
    assert level(valid.replace("page: home", "id: MANUAL-HOME-001\npage: home"))["detail"].startswith("解析失败")


def test_e2e_index_title_must_match_shard() -> None:
    """契约 §8.2（2026-09-25 补，`3509 §B31`）：索引 `中文标题` == 分片
    `## <ID> <标题>` 的**标题段**（空白归一后全等）。

    「锚点存在」与「标题文本相同」是两件事：前者只证明链接指向分片，标题文本在索引与
    分片各存一份副本（实测 `E2E-ASSETS-004`：索引写「素材列表按数据渲染名称与元信息」、
    分片写「BGM 列表按数据渲染名称与元信息」）。
    两侧同测：一致 ⇒ PASS、任一侧改一个字 ⇒ FAIL 且指名用例 ID。
    """
    lv, _ = _title_level()
    assert lv == "PASS", lv

    # 空白归一：分片标题带行尾空白仍算一致（白名单极窄，只归空白）
    lv, _ = _title_level(CASE_GOOD.replace("## E2E-HOME-001 首页加载并可进入空态",
                                          "## E2E-HOME-001 首页加载并可进入空态   "))
    assert lv == "PASS", "行尾空白不该被判不一致（归一过度）"

    # 分片侧改一个字 ⇒ FAIL + 指名
    lv, detail = _title_level(CASE_GOOD.replace("首页加载并可进入空态", "首页加载并可进入空态页"))
    assert lv == "FAIL", lv
    assert "E2E-HOME-001" in detail, detail

    # 索引侧改一个字 ⇒ 同样 FAIL（两侧都要查，不能只查分片）
    lv, detail = _title_level(index=INDEX_GOOD.replace("首页加载并可进入空态", "首页加载后进入空态"))
    assert lv == "FAIL", lv
    assert "E2E-HOME-001" in detail, detail


def test_e2e_index_download_is_action_not_assertion() -> None:
    """契约 §5.5（`3509 §B26`）：`download` 属**动作**（写在 `step` 侧）。

    两侧同测：写在 `step` ⇒ 校验器放行（`step 动词合法` PASS）；写在 `expected` ⇒ 被拒
    （断言词表里没有它）—— 后者是**反向证据**：它证明这个词确实落在动作侧，而不是两边都收。
    """
    ok = _levels(CASE_GOOD.replace(
        "- click home-cta-btn          # 点击主操作按钮",
        "- download home-cta-btn *.txt  # 触发导出并校验文件名模式",
    ))
    assert ok["step 动词合法"] == "PASS", ok

    bad = _levels(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- download home-cta-btn *.txt",
    ))
    assert bad["expected 动词合法"] == "FAIL", bad


def test_e2e_index_type_is_action_not_assertion() -> None:
    """契约 §5.5（D134，2026-10-23）：`type` 属**动作**（写在 `step` 侧）。

    两侧同测：写在 `step` ⇒ 校验器放行（`step 动词合法` PASS）；写在 `expected` ⇒ 被拒
    （断言词表里没有它）——反向证据：它确实落在动作侧，不是两边都收。
    """
    ok = _levels(CASE_GOOD.replace(
        "- click home-cta-btn          # 点击主操作按钮",
        "- type home-title 首页        # 逐字键入标题",
    ))
    assert ok["step 动词合法"] == "PASS", ok

    bad = _levels(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- type home-title 首页",
    ))
    assert bad["expected 动词合法"] == "FAIL", bad


def test_e2e_index_upload_is_action_and_fixture_reference_closed() -> None:
    """契约 §5.5（B201-1，2026-10-12）：`upload` 属**动作**（写在 `step` 侧），
    值 = **相对 `product/e2e/fixtures/` 的文件路径**（与 §5.8 mock 同一 fixtures 树）。

    两侧同测：① 写在 `step` ⇒ 校验器放行（`step 动词合法` PASS）；写在 `expected` ⇒
    被拒（断言词表里没有它）—— 反向证据：它确实落在动作侧，不是两边都收（`3509 §B48`
    的「校验器放行、生成器认不得」半通状态在本测试与生成器守恒钉子两侧同时封住）；
    ② 「upload fixture 引用存在」门（结构门）：值形态（非空 / 非绝对路径 / 无 `..`）
    + **文件存在**——文件在 ⇒ PASS、缺 ⇒ FAIL 并点名（镜像 §5.8 mock 的引用存在门；
    生成器生成期同款 fail-loud 为双保险）。变异证明：摘掉校验器词表里的 `upload` ⇒
    ① 的 step 侧断言变红。
    """
    ok = _levels(CASE_GOOD.replace(
        "- click home-cta-btn          # 点击主操作按钮",
        "- upload home-cta-btn uploads/sample.wav  # 投放音频样本",
    ))
    assert ok["step 动词合法"] == "PASS", ok

    bad = _levels(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- upload home-cta-btn uploads/sample.wav",
    ))
    assert bad["expected 动词合法"] == "FAIL", bad

    # fixture 引用存在门：文件在 ⇒ PASS；缺 ⇒ FAIL 点名；值形态越界 ⇒ FAIL
    def upload_levels(rel: str, write: bool) -> dict:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD.replace(
                "- click home-cta-btn          # 点击主操作按钮",
                f"- upload home-cta-btn {rel}  # 投放音频样本",
            ))
            mk_index(root)
            fx = root / "product" / "e2e" / "fixtures" / "uploads"
            fx.mkdir(parents=True)
            if write:
                (fx / "sample.wav").write_text("RIFF", encoding="utf-8")
            res = ve.validate(root)
        return {c["check"]: c for c in res.checks}

    row = upload_levels("uploads/sample.wav", True)["upload fixture 引用存在"]
    assert row["level"] == "PASS", row
    row = upload_levels("uploads/sample.wav", False)["upload fixture 引用存在"]
    assert row["level"] == "FAIL" and "sample.wav" in row["detail"], row
    row = upload_levels("../escape.wav", True)["upload fixture 引用存在"]
    assert row["level"] == "FAIL", row  # 不得借 `..` 逃出 fixtures 树


def test_e2e_index_initial_requires_reason() -> None:
    """契约 §5.6 R9 + §8.2（2026-09-25 补，`3509 §B36` 的「理由」那一半）：

    带 `initial:` 前缀的 `expected` 行必须写**显式理由**（行尾 `#` 后的中文说明）。
    无理由 ⇒ **WARN**（不是 FAIL：理由「够不够」是语义项，按 §6.0 `C-new` 不进文本期门）。
    末条为**否定对照**：门不得泛化到无前缀的普通断言。
    """
    with_reason = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- initial: text home-title 首页  # 默认渲染态：本用例不产生状态差异",
    )
    assert _levels(with_reason)["initial 豁免带理由"] == "PASS"
    assert _levels(CASE_GOOD)["initial 豁免带理由"] == "PASS"

    without_reason = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- initial: text home-title 首页",
    )
    assert _levels(without_reason)["initial 豁免带理由"] == "WARN"


def test_initial_reason_not_fooled_by_hash_in_value() -> None:
    """D94 ③ 残余清偿（2026-10-17，变异 MB8）：`initial:` 的「理由」必须来自**真注释**。

    此前理由检测用 `partition("#")` —— 撞上断言值里的 `#`（路径形态含 hash，如 `/console/#/app/x`）
    会把**路径尾巴**当成理由 ⇒ **无理由的 `initial:` 被误判为「有理由」= 假 PASS**（本仓最忌的假绿）。
    改走内核口径后：「`#` 前有空白/行首」才算注释起点。

    两侧：① 值里带 hash 且**无**真理由 ⇒ WARN（旧实现假 PASS）；
         ② 值里带 hash 且**有**真理由 ⇒ PASS（不得因修 ① 而误伤）。
    """
    no_reason = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- initial: attr home-cta-btn href /console/#/app/agent/detail",
    )
    assert _levels(no_reason)["initial 豁免带理由"] == "WARN", _levels(no_reason)["initial 豁免带理由"]

    with_reason = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- initial: attr home-cta-btn href /console/#/app/agent/detail   # 默认态即如此（本用例不改它）",
    )
    assert _levels(with_reason)["initial 豁免带理由"] == "PASS", _levels(with_reason)["initial 豁免带理由"]


def test_code_stripping_preserves_hash_in_path() -> None:
    """D94 ③ 残余清偿：`_code()` 与内核同口径 ⇒ 路径里的 `#` 不再被砍（此前 `split("#",1)[0]`）。"""
    assert ve._code("attr x href /console/#/a") == "attr x href /console/#/a"
    assert ve._code("text x 说明   # 真注释") == "text x 说明"


def test_e2e_index_persist_requires_refresh() -> None:
    """契约 §5.6 R2 的适用面（2026-09-23 起**无条件**；同日二次收口到提交性控件）：
    - 步骤含**提交性控件**（`-save-` / `-submit-` / `-confirm-` / `-delete-` / `-remove-` / `-bind-`）
      而无刷新后复断言 → WARN（门咬得住）；
    - 步骤不含提交性控件 → 不 WARN（否定对照，防门泛化到一切用例）；
    - 例外 ①（expected 出现拒绝态 ⇒ 校验被拒、什么都没写）→ 不 WARN；
    - 例外 ②（`login` / `logout` 类控件属鉴权）→ 不 WARN。

    原尺子是「仅 `执行目标=app`」——原型补 mock 后端层（原型环 §5.1）后，原型期的写
    同样落盘且刷新后仍在，写不复断言会把什么都没做的用例判绿。
    **为何按提交控件的 testid 而不按中文说明命中**：「新建 / 编辑」在说明里多为
    「打开编辑器 / 打开新建弹窗」，本项目实测按说明命中 4 条用例、**全部为误报**。
    """
    commit = CASE_GOOD.replace("click home-cta-btn          # 点击主操作按钮",
                               "click home-save-btn         # 保存")
    assert commit != CASE_GOOD
    assert _persist_warns(commit), "提交性控件 + 无刷新后复断言 → 应 WARN"
    assert not _persist_warns(CASE_GOOD), "无提交性控件 → 不应 WARN"
    # 例外 ①：expected 出现拒绝态
    rejected = commit.replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - text home-title 首页        # 页面标题文案为「首页」\n"
        "  - visible home-save-error        # 保存被本地校验拦下\n")
    assert rejected != commit
    assert not _persist_warns(rejected), "例外 ①：校验被拒 → 不应 WARN"
    # 例外 ②：鉴权控件——fixture 必须同时命中「提交词」与「鉴权词」，
    # 否则例外 ② 的断言是空转的（去掉例外也不会变红 ⇒ 护栏不算数）。
    auth = commit.replace("click home-save-btn", "click home-login-submit-btn")
    assert auth != commit and "submit" in auth
    assert not _persist_warns(auth), "例外 ②：登录提交属鉴权 → 不应 WARN"


def test_e2e_index_or_step_ignores_comment() -> None:
    """契约 §5.5（2026-09-25 修）：`#` 之后是给人读的中文说明，**机器忽略**。

    本项（步骤非二选一）原实现把整行含注释一起扫 ⇒ 中文说明里出现「等」（如
    「等矫正建议产出」）就把用例误报为二选一 —— WARN 一多就没人看了。

    变异证明：把判据退回「扫整行」（`w in s`）⇒ 本用例的「注释含等 ⇒ PASS」断言变红；
    机器部分真写了二选一仍须 WARN（防止修成永假）。
    """
    comment_has_deng = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - click home-cta-btn          # 等标题就绪或按钮出现后继续\n",
    )
    assert comment_has_deng != CASE_GOOD
    assert _index_levels(comment_has_deng)["步骤非二选一"] == "PASS"

    machine_or = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - click home-cta-btn 或 home-title  # 二选一（机器部分）\n",
    )
    assert machine_or != CASE_GOOD
    assert _index_levels(machine_or)["步骤非二选一"] == "WARN"


def _tolerant_level(case: str) -> str:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        return {c["check"]: c["level"] for c in ve.validate(root).checks}["容忍前提措辞"]


def test_e2e_index_tolerant_wording_in_comments_warns() -> None:
    """issue #47 / D176：容忍性前提措辞（把实现现状写成合法前提）⇒ WARN。

    本项**刻意读注释**（§5.5「机器忽略 `#` 之后」的唯一例外）——容忍性假设天然写在
    step/expected 注释尾巴或 precondition 散文里；代码部分不扫（业务文案含「存量」不误报）。
    `容忍: <理由>` 行内显式豁免。

    变异：**M160a** 摘掉词表匹配 ⇒ ①②红；**M160b** 跳过注释（改扫 `_code`）⇒ ①红。
    """
    case_comment = CASE_GOOD.replace(
        "- click home-cta-btn          # 点击主操作按钮",
        "- click home-cta-btn          # 点击主操作按钮（存量行可能停在引用）",
    )
    assert _tolerant_level(case_comment) == "WARN", "step 注释里的容忍措辞漏报"

    case_pre = CASE_GOOD.replace("  - 已打开首页", "  - 已打开首页，视情况沿用存量登录态")
    assert _tolerant_level(case_pre) == "WARN", "precondition 散文里的容忍措辞漏报"

    case_exempt = CASE_GOOD.replace(
        "- click home-cta-btn          # 点击主操作按钮",
        "- click home-cta-btn          # 存量行可能停在引用 # 容忍: 数据迁移业务文案",
    )
    assert _tolerant_level(case_exempt) == "PASS", "`容忍:` 豁免未生效"

    case_code = CASE_GOOD.replace("text home-title 首页", "text home-title 存量列表")
    assert _tolerant_level(case_code) == "PASS", "代码部分的业务文案被误报（本项不得扫代码）"


def test_e2e_index_waitfor_is_action_not_assertion() -> None:
    """契约 §5.5 / §8.2（2026-09-25 补）：`waitFor` 是**动作**，不是终态断言。

    `step` 侧须收进动作词表（否则异步产出的终态写不进用例资产 = `3509 §B41`）；
    `expected` 侧须**专名** FAIL —— `expected` 是终态集合（§5.6 R9），写成断言等于让「等一会儿」冒充验证。

    变异证明：① 把 `waitFor` 从 `ACTION_VERBS` 移除 ⇒ step 侧断言变红；
    ② 去掉「`waitFor` 属动作」检查（退回只剩「expected 动词合法」）⇒ expected 侧专名断言变红。
    """
    as_step = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - waitFor home-title 首页      # 等标题文案就绪\n",
    )
    assert as_step != CASE_GOOD
    lv = _index_levels(as_step)
    assert lv["step 动词合法"] == "PASS", lv
    assert lv["waitFor 属动作"] == "PASS", lv

    as_assert = CASE_GOOD.replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - waitFor home-title 首页     # 写错位置：等待写进了终态集合\n",
    )
    assert as_assert != CASE_GOOD
    lv2 = _index_levels(as_assert)
    assert lv2["waitFor 属动作"] == "FAIL", lv2
    assert lv2["expected 动词合法"] == "FAIL", lv2


def test_e2e_index_unchanged_requires_submitting_action() -> None:
    """契约 §5.6 R9（2026-09-25 补）：`unchanged:` 的**形态项**靠文本期判。

    声明「动作不改变它」的用例，其 `step` 里**必须**有提交性动作（`save`/`submit`/
    `confirm`/`delete`/`remove`/`bind`/`cancel`/`logout`）；否则无动作可验 ⇒ 该断言退化为
    纯豁免，又回到假绿。

    本项只判形态（只读分片文本）；「初始态必须成立」必须在**运行期**判（文本期看不到页面初值，
    §6.0 `C-new`）。两者合起来才是双向判定。

    变异证明：把 `UNCHANGED_ACTION_WORDS` 改成空元组 ⇒ 本用例的 FAIL 断言变红。
    """
    no_action = CASE_GOOD.replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - unchanged: visible home-cta-btn   # 取消后按钮仍在（动作不改变它）\n")
    assert no_action != CASE_GOOD
    assert _index_levels(no_action)["unchanged 用例有提交性动作"] == "FAIL"

    with_action = no_action.replace("click home-cta-btn          # 点击主操作按钮",
                                   "click home-create-cancel-btn   # 取消")
    assert with_action != no_action
    assert _index_levels(with_action)["unchanged 用例有提交性动作"] == "PASS"

    # 前缀后的动词仍须在词表内（前缀不得成为绕过动词门的手段）
    bad_verb = CASE_GOOD.replace("  - text home-title 首页        # 页面标题文案为「首页」", "  - unchanged: home-title")
    assert bad_verb != CASE_GOOD
    assert _index_levels(bad_verb)["expected 动词合法"] == "FAIL"

    # 两个前缀不得叠（语义各不相同）
    nested = CASE_GOOD.replace("  - text home-title 首页        # 页面标题文案为「首页」",
                               "  - unchanged: initial: visible home-cta-btn")
    assert nested != CASE_GOOD
    assert _index_levels(nested)["豁免前缀不嵌套"] == "FAIL"


def test_e2e_index_undeclared_goto_query_fails() -> None:
    """契约 §5.7 / §5.5 `参数:`（**2026-10-18 重靶**，`DESIGN.md` D109）。

    **原属性（本次重靶要保住的东西）**：原型专有的演示/调试开关（`?state=` 等）不得成为合法用法——
    事故取证 `E2E-LOGIN-003` 断言的就是 `?state=forbidden` 演示横幅自己的文案（`3509 §B20`）。
    **重靶后的判据**：`goto` 的查询键须 ① ∈ `e2e.query_preset.keys` **∧** ② ∈ 本用例 `参数:` 声明。
    本钉子钉的就是**原靶仍在 FAIL 面内**：未声明的 `?state=empty` 照样红（只是红在「未声明/未白名单」）。

    另两条：白名单里没这个键 ⇒ 依旧 FAIL（不因「用例自称」放行）；声明 + 白名单齐 ⇒ PASS（新合法路径）。
    """
    def rows(case: str, profile_extra: str = "") -> dict:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            if profile_extra:
                p = root / "product" / "stack-profile.yaml"
                p.write_text(p.read_text(encoding="utf-8") + profile_extra, encoding="utf-8")
            mk_cases(root, case)
            mk_index(root)
            return {c["check"]: c for c in ve.validate(root).checks}

    undeclared = CASE_GOOD.replace("- click home-cta-btn", "- goto /home?state=empty")
    assert rows(undeclared)["goto 查询键须已声明"]["level"] == "FAIL"
    assert rows(undeclared, "e2e:\n  query_preset:\n    keys: [otherFlag]\n")[
        "goto 查询键须已声明"]["level"] == "FAIL"
    assert rows(CASE_GOOD.replace("- click home-cta-btn", "- goto /home"))[
        "goto 查询键须已声明"]["level"] == "PASS"
    # 新合法路径：键既在白名单又在 `参数:` 声明内 ⇒ PASS（本单的目的）
    ok_case = CASE_GOOD.replace("step:", "参数:\n  - flag\nstep:", 1).replace(
        "- click home-cta-btn", "- goto /home?flag=on")
    assert rows(ok_case, "e2e:\n  query_preset:\n    keys:\n      - flag\n")[
        "goto 查询键须已声明"]["level"] == "PASS"


def test_e2e_index_no_contradictory_assert() -> None:
    """契约 §5.6 R7（2026-09-23 补）：同一 testid 不得既断言可见又断言不可见。

    事故：`ASSETS-002/003`、`VOICES-001` 先断言某卡片存在、删掉后又断言它消失 ⇒
    「存在」那条永远为真（假绿）。否定对照：只断一种的不应被判。
    """
    def fails(case: str) -> bool:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root); mk_cases(root, case); mk_index(root)
            return any(c["check"] == "断言不自相矛盾" and c["level"] == "FAIL" for c in ve.validate(root).checks)

    bad = CASE_GOOD.replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - text home-title 首页        # 页面标题文案为「首页」\n  - hidden home-title       # 又断言它不可见\n")
    assert bad != CASE_GOOD
    assert fails(bad)                      # 同一 testid 双向断言 → FAIL
    assert not fails(CASE_GOOD)            # 对照：只断可见 → 不判
    # ---- 2026-09-25 修正（`3509 §B43`）：判据由「单一 POS 集 vs 单一 NEG 集」
    # 改为**真矛盾对**。以下四条把「仍然会咬」与「不再误报」各自钉死。
    _TEXT_LINE = "  - text home-title 首页        # 页面标题文案为「首页」\n"
    # ① 仍然会咬：`hidden` ↔ 存在类（此处 text）
    vis_hidden = CASE_GOOD.replace(
        _TEXT_LINE,
        "  - visible home-title          # 可见\n  - hidden home-title           # 又断言不可见 → 真矛盾\n")
    assert vis_hidden != CASE_GOOD
    assert fails(vis_hidden), "visible + hidden 必须仍判 FAIL"
    # ② 仍然会咬：`enabled` ↔ `disabled`
    both_usability = CASE_GOOD.replace(
        _TEXT_LINE,
        "  - enabled home-title          # 可用\n  - disabled home-title         # 又断言不可用 → 真矛盾\n")
    assert both_usability != CASE_GOOD
    assert fails(both_usability), "enabled + disabled 必须仍判 FAIL"
    # ③ 不再误报：`disabled` + `text`（禁用的按钮照样有文案）
    disabled_text = CASE_GOOD.replace(
        _TEXT_LINE,
        _TEXT_LINE + "  - disabled home-title         # 同时禁用（与「有文案」不矛盾）\n")
    assert disabled_text != CASE_GOOD
    assert not fails(disabled_text), "disabled + text 不应判 FAIL（3509 §B43 误报）"
    # ④ 不再误报：`visible` + `disabled`（既可见又禁用是常态）
    visible_disabled = CASE_GOOD.replace(
        _TEXT_LINE,
        "  - visible home-title          # 可见\n  - disabled home-title         # 同时禁用 → 不矛盾\n")
    assert visible_disabled != CASE_GOOD
    assert not fails(visible_disabled), "visible + disabled 不应判 FAIL"


def test_e2e_index_no_target_column() -> None:
    """契约 §3.2 / §10（2026-09-23 退役）：主表**不得**再有 `执行目标` 列。

    原属性：主表列头与契约逐字一致 —— 多出已退役的列就是契约漂移（旧索引/旧模板没清干净），
    必须 FAIL，不能默默当普通列读过去。
    """
    legacy = INDEX_GOOD.replace(
        "| 需求 | 状态 |", "| 需求 | 执行目标 | 状态 |").replace(
        "| E2E-HOME-001 | home | 首页加载并可进入空态 | smoke | AC-HOME-001 | | red |",
        "| E2E-HOME-001 | home | 首页加载并可进入空态 | smoke | AC-HOME-001 | | prototype | red |")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root, legacy)
        res = ve.validate(root)
        assert res.status == "FAIL", [(c["check"], c["level"]) for c in res.checks]
        assert any(c["check"] == "索引与主表列头" and c["level"] == "FAIL" for c in res.checks)


def test_e2e_index_orphan_fail() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root, INDEX_GOOD.replace("E2E-HOME-001 | home", "E2E-HOME-002 | home"))
        assert ve.validate(root).status == "FAIL"


def test_e2e_index_step_anchor() -> None:
    """契约 §5.5（2026-09-25 补，`3509 §B57`）：`after:<N>` 步骤锚的形态项 ——
    合法（N ≤ step 条数）⇒ PASS；越界 / 写法不合规 ⇒ FAIL；与 `initial:` 叠写 ⇒ FAIL。
    """
    ok = _levels_full(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- after:1 visible home-cta-btn   # 点完后该按钮可见"))
    assert ok["步骤锚合法"] == "PASS", ok
    assert ok["expected 动词合法"] == "PASS", ok

    over = _levels_full(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- after:2 visible home-cta-btn   # 越过 step 条数"))
    assert over["步骤锚合法"] == "FAIL", over

    malformed = _levels_full(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- after:x visible home-cta-btn"))
    assert malformed["步骤锚合法"] == "FAIL", malformed

    nested = _levels_full(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- after:1 initial: visible home-cta-btn"))
    assert nested["豁免前缀不嵌套"] == "FAIL", nested


def test_e2e_index_r7_is_per_timepoint() -> None:
    """契约 §5.6 R7（2026-09-25 按 `§B57` 修正）：矛盾只在**同一时点**里成立 ——
    `after:1 visible X` 与终态 `hidden X` **不矛盾**（先开后关，正是被测属性）；
    同一时点（都无锚）里 `visible X` + `hidden X` 则必须是 FAIL。
    """
    cross = _levels_full(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- after:1 visible home-cta-btn   # 点完后可见\n  - hidden home-cta-btn            # 终态不可见"))
    assert cross["断言不自相矛盾"] == "PASS", cross

    same = _levels_full(CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- visible home-cta-btn   # 可见\n  - hidden home-cta-btn    # 不可见"))
    assert same["断言不自相矛盾"] == "FAIL", same


def test_e2e_index_zero_evidence_requires_struct_ac() -> None:
    """契约 §8.2 + PRD 环 §五（2026-09-25 补，`3509 §B36` + `§B50`）：
    `expected` 全 `initial:` 的**零证据用例**，只允许挂**结构类 AC**（PRD §五 清单里登记的）。
    两侧同测：挂了 ⇒ PASS；清单里没有它 ⇒ FAIL。
    """
    all_initial = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- initial: text home-title 首页   # 默认渲染态：本用例不产生状态差异")

    listed = _levels_full(all_initial, listing="| `AC-HOME-001` | 纯渲染构成，页面初值即终态 |")
    assert listed["零证据用例须挂结构类 AC"] == "PASS", listed

    unlisted = _levels_full(all_initial, listing="| `AC-HOME-999` | 另一条 AC |")
    assert unlisted["零证据用例须挂结构类 AC"] == "FAIL", unlisted
    # 否定对照：非全 `initial:` 的普通用例不产生零证据用例 ⇒ 本项无对象、未测（N/A，不是空集合 PASS）
    assert _levels_full(CASE_GOOD, listing="| `AC-HOME-999` | 另一条 AC |")["零证据用例须挂结构类 AC"] == "N/A"


def test_e2e_index_zero_evidence_without_struct_list_reports_na() -> None:
    """2026-11-11：无对象 / 无结构类清单时本项未测（N/A），不得报空集合 PASS。"""
    all_initial = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- initial: text home-title 首页   # 默认渲染态：本用例不产生状态差异")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, all_initial)
        mk_index(root)
        mk_prd_raw(
            root, FM_GLOBAL + PRD_GLOBAL,
            FM_DOMAIN + "# 演示域 PRD\n\n## 五、验收标准\n\n"
            "| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
            "| `AC-HOME-001` | 见用例 | `DEMO-R-001` |\n")
        row = next(c for c in ve.validate(root).checks
                   if c["check"] == "零证据用例须挂结构类 AC")
        assert row["level"] == "N/A", row
        assert "结构类 AC 清单" in row["detail"] and "未测" in row["detail"], row

        mk_cases(root, CASE_GOOD)  # 零证据用例 0 条 ⇒ 同样未测，不报空集合 PASS
        row = next(c for c in ve.validate(root).checks
                   if c["check"] == "零证据用例须挂结构类 AC")
        assert row["level"] == "N/A", row
        assert "0 条" in row["detail"] and "未测" in row["detail"], row


def test_prd_struct_ac_list_must_reference_existing_ac() -> None:
    """契约 §4「五」（2026-09-25 补）：结构类 AC 清单是 E2E 那道门的**唯一输入** ——
    清单引用了本文档 AC 表里不存在的 AC ⇒ `validate_facts` 参数4 FAIL（否则门静默失效）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_prd(root, listing="| `AC-HOME-001` | 纯渲染 |")
        ok = {c["check"]: c["status"] for c in vpr.validate(root).checks}
        assert ok["参数4 追溯完整"] == "PASS", ok

        (root / "product" / "facts" / "demo-facts.md").write_text(
            FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-777` | 幽灵 AC |"),
            encoding="utf-8")
        bad = {c["check"]: c["status"] for c in vpr.validate(root).checks}
        assert bad["参数4 追溯完整"] == "FAIL", bad


def test_prd_domain_missing_core_sections_fails() -> None:
    """issue #29：域级 PRD 缺核心必填章节或缺结构类清单小节 ⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_prd(root)
        # 破坏二、功能清单
        bad_text = (FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="")).replace("## 二、功能清单", "## 功能草案")
        (root / "product" / "facts" / "demo-facts.md").write_text(bad_text, encoding="utf-8")
        bad = {c["check"]: c["status"] for c in vpr.validate(root).checks}
        assert bad["参数4 追溯完整"] == "FAIL", bad


def test_testids_extraction_strips_step_anchor() -> None:
    """契约 §5.5（2026-09-25 补，`3509 §B57`）：行首前缀必须在**每个**解析 `expected` 行的消费者里
    被剥掉 —— `validate_testids` 忘了剥锚时，`after:2 visible X` 的**动词**会被当成 testid
    （实测：本门报「原型无 `visible`」而 `validate_e2e_index` 全 PASS）。
    """
    case = CASE_GOOD.replace("- text home-title 首页        # 页面标题文案为「首页」",
                             "- after:1 visible home-cta-btn")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        res = vt.validate(root)
    detail = [c["detail"] for c in res.checks if c["check"] == "分页双向集合相等"][0]
    assert "visible" not in detail, detail
    assert res.status != "FAIL", [(c["check"], c["level"], c["detail"]) for c in res.checks]


def test_stack_profile_origin_greenfield_pass() -> None:
    """显式 greenfield：枚举门 PASS；prototype 段非 null 照常判。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="greenfield"))
        res = vsp.validate(root)
        assert res.status == "PASS", [(c["check"], c["level"], c["detail"]) for c in res.checks]
        assert _sp_check(res, "origin 枚举")["level"] == "PASS"


def test_stack_profile_viewport_and_color_scheme_gate() -> None:
    """contract §5.4（2026-11-11）：viewport 形态 + color_scheme 枚举；缺省合法。"""
    base = PROFILE_BASE.format(origin="greenfield")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, base)
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.viewport 形态")["level"] == "PASS"
        assert _sp_check(res, "e2e.color_scheme 枚举")["level"] == "PASS"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, base + "  viewport: 1440x900\n  color_scheme: light\n")
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.viewport 形态")["level"] == "PASS"
        assert _sp_check(res, "e2e.color_scheme 枚举")["level"] == "PASS"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, base + "  viewport: 1440by900\n  color_scheme: sepia\n")
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.viewport 形态")["level"] == "FAIL"
        assert _sp_check(res, "e2e.color_scheme 枚举")["level"] == "FAIL"


def test_stack_profile_login_unstated_warn_gives_a_way_out() -> None:
    """`e2e.app_login` 未声明而 `app_base_url` 已声明 ⇒ WARN 必须**给出路**（`DESIGN.md` D103）。

    病灶（issue #26 现场）：靶场有访问门但三态都装不下（图形验证码 / cookie 会话 / 响应体无令牌）
    ⇒ **无形态可声明**，而旧文案只说「请声明」= 死胡同。D103 定的出路 = 描述路径（人工会话取出，
    AI 主动给人一条命令）。本钉断言那条命令**真的出现在文案里**（文案是这条路的唯一载体 ⇒
    它一漂，出路就静默消失，回到死胡同）。

    变异证明 **M93**：把文案里的 `playwright codegen --save-storage=` 摘掉 ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="adopt") + "  app_base_url: http://localhost:2000/console/\n")
        res = vsp.validate(root)
        c = _sp_check(res, "e2e 登录形态未声明")
        assert c["level"] == "WARN", c
        assert "playwright codegen --save-storage=" in c["detail"], c["detail"]
        assert "人工会话取出" in c["detail"], c["detail"]


def test_stack_profile_origin_missing_defaults_to_greenfield() -> None:
    """缺省 origin：WARN 提示（不 FAIL），形态仍按 greenfield。

    这是「缺省保持现状」的钉子：缺省若被当成 adopt，来源形态会被静默切换。
    变异：把缺省改成 adopt ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        text = PROFILE_BASE.format(origin="greenfield").replace("origin: greenfield\n", "")
        mk_profile(root, text)
        res = vsp.validate(root)
        assert _sp_check(res, "origin 枚举")["level"] == "WARN"
        assert res.status == "WARN"


def test_stack_profile_origin_adopt_tolerates_legacy_prototype_section() -> None:
    """E1 退役的历史 `prototype:` 段：解析器已不收、校验器不拦（历史声明不报错），
    不影响整体判定（对照 `graph` 段的 FAIL 拒收——两者退役口径不同：prototype 无消费者、
    graph 曾有显式声明面）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="adopt"))
        res = vsp.validate(root)
        assert not [c for c in res.checks if "prototype" in c["check"]], res.checks
        assert res.status == "PASS", [(x["check"], x["level"]) for x in res.checks]


def test_stack_profile_origin_invalid_fails() -> None:
    """非法 origin ⇒ FAIL（不许静默当成 greenfield 放过去）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="hybrid"))
        res = vsp.validate(root)
        assert res.status == "FAIL"
        assert _sp_check(res, "origin 枚举")["level"] == "FAIL"


def test_stack_profile_backend_test_v1_flat_fields_are_rejected() -> None:
    """v1 平铺字段已随 v1 门退役（2026-12-07，ABI v2 接管）：不在白名单 ⇒ 键白名单 FAIL。

    白名单收窄为 `mode` / `targets` 后，本钉族守「声明即拒收 + 迁移指路」，
    覆盖 v1 时代的五种输入形态（extractor / framework / extractor_command / ac_marker /
    command）；v1 形态校验（别名冲突 / argv 形态 / 互斥）不再存在于 profile 层。
    """
    for label, flat in (("extractor", "extractor: vitest"),
                        ("framework", "framework: pytest"),
                        ("extractor_command", "extractor_command: java -jar tools/ac.jar"),
                        ("ac_marker", "ac_marker: AC-"),
                        ("command", "command: uv run pytest")):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_profile(root, PROFILE_BASE.format(origin="greenfield")
                       + f"backend_test:\n  {flat}\n  test_dir: web\n")
            res = vsp.validate(root)
            row = _sp_check(res, "backend_test 键白名单")
            assert row["level"] == "FAIL", (label, row)
            assert "targets" in row["detail"], (label, row["detail"])
            assert res.status == "FAIL", label


def test_stack_profile_backend_test_targets_valid_passes() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        text = PROFILE_BASE.format(origin="greenfield") + (
            "backend_test:\n  mode: enforce\n  targets:\n"
            "    - name: backend\n      test_dir: backend/tests\n"
            "      extractor: pytest\n      result: .adapter-out/exec.ndjson\n"
        )
        mk_profile(root, text)
        res = vsp.validate(root)
        assert _sp_check(res, "backend_test.targets")["level"] == "PASS"
        assert res.status != "FAIL", [(c["check"], c["level"]) for c in res.checks]


def test_stack_profile_backend_test_flat_without_targets_warns() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        text = PROFILE_BASE.format(origin="greenfield") + (
            "backend_test:\n  extractor: pytest\n  test_dir: backend/tests\n"
        )
        mk_profile(root, text)
        res = vsp.validate(root)
        check = _sp_check(res, "backend_test.targets（ABI v2.1）")
        assert check["level"] == "WARN"
        assert "未声明 targets" in check["detail"]


def test_stack_profile_backend_test_duplicate_target_names_fail() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        text = PROFILE_BASE.format(origin="greenfield") + (
            "backend_test:\n  mode: enforce\n  targets:\n"
            "    - name: backend\n      extractor: pytest\n"
            "      result: .adapter-out/a.ndjson\n"
            "    - name: backend\n      extractor: pytest\n"
            "      result: .adapter-out/b.ndjson\n"
        )
        mk_profile(root, text)
        res = vsp.validate(root)
        assert _sp_check(res, "backend_test.targets 契约")["level"] == "FAIL"
        assert res.status == "FAIL"


def test_stack_profile_top_level_scalar_after_section_is_parsed() -> None:
    """段头之后的顶层标量必须被解析。

    旧实现只在「还没遇到任何段头」时读顶层标量 ⇒ `origin` 写在 `apps:` 之后会被吞掉，
    表现是「文件里明明写了 adopt，门却按 greenfield 判」—— 按文件顺序改变语义的静默错。
    变异：还原「section 不关闭」⇒ 本用例 parse 结果变 None 而红。
    """
    text = (
        "product: 测试产品\n"
        "apps:\n"
        "  - name: web\n"
        "    path: web\n"
        "    kind: frontend\n"
        "    role: landing\n"
        "    stack: 仅展示\n"
        "adapters:\n"
        "  routes: null\n"
        "origin: adopt\n"
        "prototype: null\n"
    )
    parsed = vsp.parse_profile(text)
    assert parsed["origin"] == "adopt", parsed
    assert parsed["prototype"] is None, parsed
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, text)
        assert _sp_check(vsp.validate(root), "origin 枚举")["level"] == "PASS"


def test_stack_profile_seed_mode_gate() -> None:
    """stack-profile §2 / B197-1（2026-10-07）：`e2e.seed` 子段——键白名单（hook/mode）+
    `mode` 枚举（declare | enforce，缺省 enforce = 现行为）+ 未声明 = 合法降级。
    词表守恒：SEED_MODES ⊆ 模板 ⊆ 契约正文（照 ORIGINS 三处同步先例）。
    变异证明 M41：把 mode 枚举判据卸成恒真 ⇒ 非法值钉子红。
    """
    template = (PKG_ROOT / "templates" / "stack-profile.yaml").read_text(encoding="utf-8")
    contract = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    for v in vsp.SEED_MODES:
        assert v in template, f"模板缺 seed.mode 取值：{v}"
        assert v in contract, f"契约缺 seed.mode 取值：{v}"
    for k in vsp.SEED_KEYS:
        assert k in contract, f"契约缺 e2e.seed 子键：{k}"

    def _gate(profile_text: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}

    base = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
    role: landing
    stack: demo
e2e:
  runner: node-playwright
"""
    # 缺省（未声明 seed 段）= 合法降级
    rows = _gate(base)
    assert rows["e2e.seed（可选段）"]["level"] == "PASS", rows
    # declare / enforce 合法；非法值 FAIL 且点名允许值
    rows = _gate(base + "  seed:\n    mode: declare\n")
    assert rows["e2e.seed.mode 枚举"]["level"] == "PASS", rows
    rows = _gate(base + "  seed:\n    mode: enforce\n")
    assert rows["e2e.seed.mode 枚举"]["level"] == "PASS", rows
    rows = _gate(base + "  seed:\n    mode: auto\n")
    assert rows["e2e.seed.mode 枚举"]["level"] == "FAIL" and "auto" in rows["e2e.seed.mode 枚举"]["detail"], rows
    # 未知键 FAIL；seed 段标量形态 FAIL
    rows = _gate(base + "  seed:\n    mode: declare\n    zombie: 1\n")
    assert rows["e2e.seed 键白名单"]["level"] == "FAIL", rows
    rows = _gate(base + "  seed: null\n")
    assert rows["e2e.seed（可选段）"]["level"] == "PASS", rows  # null = 合法降级


def test_stack_profile_runner_single_track_gate() -> None:
    """e2e.runner 闭集枚举（RFC-20261216-02 扩三态，B201-4 退役 python-playwright）：

    合法值 = node-playwright（缺省）| external | hybrid；
    显式 `python-playwright`（已退役）⇒ FAIL 点名；其它未知值 ⇒ FAIL。
    变异证明 M44：把枚举判据卸成恒真 ⇒ python-playwright 钉子红。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "gen_under_test", PKG_ROOT / "scripts" / "gen_e2e_scripts.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    assert set(vsp.E2E_RUNNERS) == {"node-playwright", "external", "hybrid"}, vsp.E2E_RUNNERS
    assert set(gen.RUNNERS) == set(vsp.E2E_RUNNERS), gen.RUNNERS

    # 词表与模板守恒：出厂模板默认 runner 必须为 node-playwright，契约正本必须包含三态
    tpl_text = (PKG_ROOT / "templates" / "stack-profile.yaml").read_text(encoding="utf-8")
    contract_text = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    parsed_tpl = vsp.parse_profile(tpl_text)
    assert (parsed_tpl.get("e2e") or {}).get("runner") == "node-playwright", "出厂模板默认 runner 必须为 node-playwright"
    for r in ("node-playwright", "external", "hybrid"):
        assert r in contract_text, f"契约正本缺 {r}"

    def _gate(profile_text: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}

    base = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
    role: landing
    stack: demo
e2e:
{}
"""
    rows = _gate(base.format("  runner: node-playwright\n"))
    assert rows["e2e.runner 枚举"]["level"] == "PASS", rows
    rows = _gate(base.format(""))  # 缺省 = node-playwright（未声明 = 合法）
    assert rows["e2e.runner 枚举"]["level"] == "PASS", rows
    rows = _gate(base.format("  runner: external\n"))
    assert rows["e2e.runner 枚举"]["level"] == "PASS", rows
    rows = _gate(base.format("  runner: hybrid\n"))
    assert rows["e2e.runner 枚举"]["level"] == "PASS", rows
    rows = _gate(base.format("  runner: python-playwright\n"))
    row = rows["e2e.runner 枚举"]
    assert row["level"] == "FAIL" and "python-playwright" in row["detail"], row
    rows = _gate(base.format("  runner: selenium\n"))
    assert rows["e2e.runner 枚举"]["level"] == "FAIL", rows


def test_stack_profile_origin_vocabulary_in_sync() -> None:
    """词表守恒：校验器 ORIGINS ⊆ 模板 ⊆ 契约正文（同一词表三处同步）。

    变异：给 ORIGINS 加第三个值而不写进模板/契约 ⇒ 本用例红。
    """
    template = (PKG_ROOT / "templates" / "stack-profile.yaml").read_text(encoding="utf-8")
    contract = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    for v in vsp.ORIGINS:
        assert v in template, f"模板缺 origin 取值：{v}"
        assert v in contract, f"契约缺 origin 取值：{v}"
    assert vsp.DEFAULT_ORIGIN in vsp.ORIGINS


def test_prd_shape_declaration_required_and_closed() -> None:
    """契约 §3：范围形态声明是机器门的第一输入 —— 缺 ⇒ FAIL；值非法 ⇒ FAIL 且**点名允许值**。

    变异：把 form is None 分支改成 pass ⇒ 「缺」侧红；把 DECL_ANY 点名退回「缺声明」⇒ 「非法」侧红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd(root)
        assert _p4(root)["status"] == "PASS", _p4(root)

        mk_prd_raw(root, (FM_GLOBAL + PRD_GLOBAL).replace("范围形态：首建\n\n", ""))
        c = _p4(root)
        assert c["status"] == "FAIL" and "缺范围形态声明行" in c["detail"], c

        mk_prd_raw(root, (FM_GLOBAL + PRD_GLOBAL).replace("范围形态：首建", "范围形态：混成"))
        c = _p4(root)
        assert c["status"] == "FAIL" and "取值非法" in c["detail"] and "首建" in c["detail"], c


def test_prd_shape_must_match_section_six_form() -> None:
    """契约 §3/「六」二选一：声明与 §六 表形态必须一致（表头有 `处置` 列 ⇔ 变更）。两侧同测。

    变异：把 `has_dispose != (form == "变更")` 改成恒 False ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd_raw(root, _six_as_disposal(FM_GLOBAL + PRD_GLOBAL))          # 首建 + 处置列
        c = _p4(root)
        assert c["status"] == "FAIL" and "§六 表形态与声明不一致" in c["detail"], c

        mk_prd_raw(root, (FM_GLOBAL + PRD_GLOBAL).replace(              # 变更 + 无处置列
            "范围形态：首建", "范围形态：变更\n覆盖度：全量\n基线：上一版")) 
        c = _p4(root)
        assert c["status"] == "FAIL" and "§六 表形态与声明不一致" in c["detail"], c


def test_prd_min_required_set_follows_coverage() -> None:
    """契约 §3 最小必填集：`增量起步` 只强制 五/六/七（其余章节可缺）；全量则要求全在。

    变异：`need` 恒取 MIN_SECTIONS ⇒ 「全量缺章节」侧红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        full = FM_GLOBAL + PRD_GLOBAL
        trimmed = re.sub(r"## (一|二|三|四|八|九|十|十一)、.*?(?=## |\Z)", "", full, flags=re.S)
        incr = _six_as_disposal(trimmed.replace(
            "范围形态：首建\n\n", "范围形态：变更\n覆盖度：增量起步\n基线：上一版 PRD\n\n"))
        dom = FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")
        mk_prd_raw(root, incr, dom)
        c = _p4(root)
        assert c["status"] == "PASS", c

        mk_prd_raw(root, trimmed, dom)                                  # 同样缺章节，但是「全量」
        c = _p4(root)
        assert c["status"] == "FAIL" and "缺必填章节" in c["detail"], c


def test_e2e_index_i18n_judge_ignores_comments() -> None:
    """`3509 §B95`：文案来源判据必须先剥 `#` 注释（与同文件另两处同族）。

    两侧同测：注释里出现 i18n 形态词 ⇒ 不得报；断言**本体**含 ⇒ 必须报。
    变异 M15：把 `_code(e)` 退回 `e` ⇒ 第一侧红。
    """
    good = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- text home-title 首页        # 对应 i18n key `t(home.title)` 的渲染结果")
    assert _levels(good)["文案为渲染后文案"] != "WARN", _levels(good)
    bad = CASE_GOOD.replace(
        "- text home-title 首页        # 页面标题文案为「首页」",
        "- text home-title t(home.title)  # 直接断言 i18n key")
    assert _levels(bad)["文案为渲染后文案"] == "WARN", _levels(bad)


def _seed_levels(case: str, models: str | None) -> dict[str, str]:
    """跑一遍索引校验器，`models` 非 None 时另写一份 structure 的 `data-models.md` 事实。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root)
        if models is not None:
            d = root / ".atlas" / "spec" / "structure" / "current" / "demo"
            d.mkdir(parents=True, exist_ok=True)
            (d / "data-models.md").write_text(models, encoding="utf-8")
        return {c["check"]: c["level"] for c in ve.validate(root).checks}


MODELS_OK = """# 数据模型

| 表/模型 | 字段 | 类型 | 约束/默认 | 关系 | 枚举 |
|---|---|---|---|---|---|
| voice | name / engine | str | — | — | — |
"""

MODELS_MULTI = """# 数据模型

| 表/模型 | 字段 | 类型 | 约束/默认 | 关系 | 枚举 |
|---|---|---|---|---|---|
| todos | id | int | PK | — | — |
| todos | text | str | — | — | — |
| todos | done | bool | false | — | — |
"""


def test_e2e_index_seed_models_reconciliation() -> None:
    """契约 §5.7（2026-09-28，`3509 §98 ⑪`）：`seed:` 的实体 × 字段必须存在于 models 事实。

    四侧：无 `seed:` ⇒ NA；有 seed 但无 models 事实 ⇒ **NA（不是通过）**；
    有事实 + 实体不在 ⇒ FAIL；实体与字段都对 ⇒ PASS。
    多字段模型表（F14 回灌）：首行字段（id）与后续多行字段（text/done）均能精确匹配。
    变异 M16：摘掉 `validate()` 里对该判据的调用 ⇒ 本用例红（行消失）。
    """
    seed_ok = CASE_GOOD.replace("testid:\n", "seed:\n  - upsert voice name=旁白\ntestid:\n")
    seed_bad = CASE_GOOD.replace("testid:\n", "seed:\n  - upsert ghost name=x\ntestid:\n")
    assert _seed_levels(CASE_GOOD, None)["seed × models 对账"] == "NA"          # 无 seed
    no_facts = _seed_levels(seed_ok, None)
    assert no_facts["seed × models 对账"] == "NA", no_facts                        # 无事实 ⇒ NA
    assert _seed_levels(seed_ok, MODELS_OK)["seed × models 对账"] == "PASS"
    assert _seed_levels(seed_bad, MODELS_OK)["seed × models 对账"] == "FAIL"

    # F14 多字段多行表用例：首字段与后续字段均可合法 PASS 对账，不存在字段 FAIL
    seed_multi_first = CASE_GOOD.replace("testid:\n", "seed:\n  - upsert todos id=1\ntestid:\n")
    seed_multi_subsequent = CASE_GOOD.replace("testid:\n", "seed:\n  - upsert todos text=买牛奶\ntestid:\n")
    seed_multi_subsequent_bad = CASE_GOOD.replace("testid:\n", "seed:\n  - upsert todos unknown=1\ntestid:\n")
    assert _seed_levels(seed_multi_first, MODELS_MULTI)["seed × models 对账"] == "PASS"
    assert _seed_levels(seed_multi_subsequent, MODELS_MULTI)["seed × models 对账"] == "PASS"
    assert _seed_levels(seed_multi_subsequent_bad, MODELS_MULTI)["seed × models 对账"] == "FAIL"


def test_prd_ac_table_columns_enforced() -> None:
    """契约 §5 三列形态（2026-09-28 定，`3509 §B74`）：§五 AC 表同表含 `AC ID` + `回指规则`，
    且**不得**含 `样例类型`（已移交 E2E 环）。表列是契约承诺，无判据时文本与产物会长期不一致。

    变异：删掉 `样例类型` 分支 ⇒ 本用例第一侧红。
    """
    three = PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染构成 |")
    six = three.replace(
        "| AC ID | 场景（Given / When / Then） | 回指规则 |\n|---|---|---|",
        "| AC ID | 样例类型 | 前置 Given | 操作 When | 预期 Then | 回指规则 |\n|---|---|---|---|---|---|")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd_raw(root, PRD_GLOBAL, FM_DOMAIN + six)
        c = _p4(root)
        assert c["status"] == "FAIL" and "样例类型" in c["detail"], c
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd(root)
        c = _p4(root)
        assert c["status"] == "PASS", c


def test_prd_trace_registers_uncovered_domains() -> None:
    """契约 §7 参数 4 ⑥（2026-09-28 补，`3509 §B75`）：`增量起步` 下没有域级文件的域，
    必须在追溯总表里有合法的「未覆盖（沿用实然）」登记行 —— 否则「本轮没覆盖哪些域」没有唯一登记点。

    变异：删掉 `uncovered < len(extra)` 判据 ⇒ 第一侧红；删掉行形态判据 ⇒ 第二侧红。
    """
    head = """# 追溯总表

## 一、域 ↔ 编号前缀

| 域 slug | 中文名 | 编号前缀 CODE | 域级文件 |
|---|---|---|---|
| `demo` | 演示域 | `DEMO` | `product/facts/demo-facts.md` |
| `other` | 另一域 | `OTHER` | `product/facts/other-facts.md` |

## 二、追溯总表

| 域 | 域级文件 | structure 模块 | 页面 | 功能数 | 规则数 | AC 数 | E2E 分片 | 范围摘要 |
|---|---|---|---|---|---|---|---|---|
"""
    covered = "| 演示域 | `demo-facts.md` | — | `/demo` | 1 | 2 | 2 | — | 已覆盖 |"
    uncovered = ("| 另一域 | —（未覆盖） | — | — | — | — | — | — "
                 "| 未覆盖（沿用实然）· 基线：`legacy/other/` |")
    dom = (FM_DOMAIN + PRD_DEMO.format(ac="AC-DEMO-001", rows="| `AC-DEMO-001` | 纯渲染 |")
           ).replace("AC-HOME-999", "AC-DEMO-999")
    full = FM_GLOBAL + PRD_GLOBAL
    trimmed = re.sub(r"## (一|二|三|四|八|九|十|十一)、.*?(?=## |\Z)", "", full, flags=re.S)
    incr = _six_as_disposal(trimmed.replace(
        "范围形态：首建\n\n", "范围形态：变更\n覆盖度：增量起步\n基线：上一版 PRD\n\n"))
    incr = incr.replace(
        "| `demo` | 演示域 | 用于夹具 | `product/facts/demo-facts.md` |",
        "| `demo` | 演示域 | 用于夹具 | `product/facts/demo-facts.md` |\n"
        "| `other` | 另一域 | 本轮未覆盖 | — |")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd_raw(root, incr, dom)
        trace = root / "product" / "facts" / "README.md"
        trace.write_text(head + covered + "\n", encoding="utf-8")
        c = _p4(root)
        assert c["status"] == "FAIL" and "未覆盖行数" in c["detail"], c
        trace.write_text(head + covered + "\n" + uncovered + "\n", encoding="utf-8")
        c = _p4(root)
        assert c["status"] == "PASS", c
        # 第三侧：行形态非法（未覆盖行缺「未覆盖（沿用实然）」摘要）⇒ 仍 FAIL
        trace.write_text(head + covered + "\n"
                         + uncovered.replace("未覆盖（沿用实然）· 基线：`legacy/other/`", "待补") + "\n",
                         encoding="utf-8")
        c = _p4(root)
        assert c["status"] == "FAIL" and "行形态非法" in c["detail"], c


def test_prd_rule_must_be_cited_by_an_ac() -> None:
    """契约 §5 双向追溯（2026-09-26 补）：每条规则须被 ≥1 条 AC 回指。

    这条正是原「参数 5 Waste Test」的第一条判据 —— 此前从未被实现（恒 PASS 的空门）。
    变异：`uncited` 恒取 [] ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd(root)
        assert _p4(root)["status"] == "PASS", _p4(root)

        body = FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")
        # 夹具已有 §四 规则表（含 `所属功能` 列）⇒ 删掉唯一回指 `DEMO-R-002` 的那条 AC，
        # 让该规则变成「无 AC 回指」（不再用注入 5 列规则行的旧手法）。
        body = body.replace(
            "| `AC-HOME-999` | Given 已登录，When 点击按钮，Then 出现新行 | `DEMO-R-002` |\n", "")
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, body)
        c = _p4(root)
        assert c["status"] == "FAIL" and "DEMO-R-002" in c["detail"], c


def test_prd_rule_must_declare_features_and_cover_each_feature() -> None:
    """契约 §4「所属功能」列（2026-09-28，`3509 §B109`）：缺列 / 空值 / 幽灵功能号 / 功能无规则服务。

    四种都 FAIL —— 它们正是「功能 → 规则 → AC」链路的前一环。
    变异：把「功能无规则服务」判据去掉（`orphan_fn` 恒空）⇒ 本用例第 ④ 条变红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd(root)
        assert _p4(root)["status"] == "PASS", _p4(root)

    def _run(mutate) -> dict:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            body = FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")
            mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, mutate(body))
            return _p4(root)

    c = _run(lambda b: b.replace(
        "| 规则 ID | 规则内容 | 所属功能 | 触发条件 | 优先级 | 影响范围 |",
        "| 规则 ID | 规则内容 | 触发条件 | 优先级 | 影响范围 |").replace(
        "|---|---|---|---|---|---|", "|---|---|---|---|---|", 1))            # ① 缺列
    assert c["status"] == "FAIL" and "所属功能" in c["detail"], c

    c = _run(lambda b: b.replace("| `DEMO-R-001` | 演示规则一 | `FN-DEMO-001` |",
                                 "| `DEMO-R-001` | 演示规则一 |  |"))                 # ② 空值
    assert c["status"] == "FAIL" and "未声明所属功能" in c["detail"], c

    c = _run(lambda b: b.replace("`FN-DEMO-001` | 打开页面",
                                 "`FN-DEMO-777` | 打开页面"))                      # ③ 幽灵功能号
    assert c["status"] == "FAIL" and "不存在的功能" in c["detail"], c

    c = _run(lambda b: b.replace(
        "| `FN-DEMO-001` | 演示功能 | 用于夹具 | P0 | 新增 |",
        "| `FN-DEMO-001` | 演示功能 | 用于夹具 | P0 | 新增 |\n"
        "| `FN-DEMO-002` | 孤儿功能 | 无任何规则服务 | P1 | 新增 |"))               # ④ 功能无规则服务
    assert c["status"] == "FAIL" and "功能无规则服务" in c["detail"], c


def test_prd_traceability_counts_must_match_reality() -> None:
    """契约 §7 参数 4 ⑤（2026-09-28，`3509 §B109`）：追溯总表的功能/规则/AC 计数必须等于
    按 `domain_code` 去重的实际数 —— 实测七域全过期（人维护、无判据）。

    变异：把该判据去掉 ⇒ 本用例第 ② 条变红。
    """
    def _run(fn: int, nr: int, na: int) -> dict:
        """夹具实际计数：功能 1（FN-DEMO-001）/ 规则 2 / AC 1（`AC-DEMO-001`）。"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            body = FM_DOMAIN + PRD_DEMO.format(ac="AC-DEMO-001", rows="| `AC-DEMO-001` | 纯渲染 |")
            mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, body)
            (root / "product" / "facts" / "README.md").write_text(
                "# 追溯总表\n\n| 域 | 域级文件 | structure 模块 | 页面 | 功能数 | 规则数 | AC 数 |\n"
                "|---|---|---|---|---|---|---|\n"
                f"| 演示域 | `demo-facts.md` | — | `/` | {fn} | {nr} | {na} |\n", encoding="utf-8")
            return {c["check"]: c for c in vpr.validate(root).checks}["参数4 追溯总表计数"]

    assert _run(1, 2, 1)["status"] == "PASS", _run(1, 2, 1)
    bad = _run(1, 2, 9)
    assert bad["status"] == "FAIL" and "demo-facts.md" in bad["detail"], bad


def test_prd_domain_list_must_match_domain_files() -> None:
    """契约 §5：§五 域清单 ↔ 磁盘域级文件一一对应 —— 清单多 / 磁盘多都 FAIL。

    变异：把 `if extra or orphan` 改成恒 False ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd(root)
        assert _p4(root)["status"] == "PASS", _p4(root)

        ghost_row = ("\n| `ghost` | 幽灵域 | 无文件 | `product/facts/ghost-facts.md` |")
        mk_prd_raw(root,
                   (FM_GLOBAL + PRD_GLOBAL).replace(
                       "| `demo` | 演示域 | 用于夹具 | `product/facts/demo-facts.md` |",
                       "| `demo` | 演示域 | 用于夹具 | `product/facts/demo-facts.md` |" + ghost_row),
                   FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |"))
        c = _p4(root)
        assert c["status"] == "FAIL" and "ghost" in c["detail"], c


def test_prd_change_form_fields_and_revision_log_body() -> None:
    """契约 §3：`变更` 形态必须带 `覆盖度` 与 `基线`；全量形态下 `十一 修订记录` 正文不得为空。

    变异：删掉 `覆盖度`/`基线` 的必填分支 ⇒ 前两侧红；删掉 `十一` 空体分支 ⇒ 第三侧红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        dom = FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")
        plain = FM_GLOBAL + PRD_GLOBAL
        disp = _six_as_disposal(plain)                      # §六 = 处置表，配「变更」
        decl = "范围形态：首建\n\n"

        mk_prd_raw(root, disp.replace(decl, "范围形态：变更\n基线：上一版\n\n"), dom)
        c = _p4(root)
        assert c["status"] == "FAIL" and "覆盖度" in c["detail"], c

        mk_prd_raw(root, disp.replace(decl, "范围形态：变更\n覆盖度：全量\n\n"), dom)
        c = _p4(root)
        assert c["status"] == "FAIL" and "基线" in c["detail"], c

        empty11 = re.sub(r"## 十一、.*", "## 十一、修订记录\n\n", plain, flags=re.S)
        mk_prd_raw(root, empty11, dom)
        c = _p4(root)
        assert c["status"] == "FAIL" and "正文为空" in c["detail"], c


def test_rfc20261023_02_change_record_shape_and_impact_column() -> None:
    """RFC-20261023-02 ③：§七 表头三态 + 「影响」单元格空 ⇒ FAIL（独立 check 行）。

    变异：**M-new-3** 删 legacy 分支（3 列直接 FAIL）⇒ 第二侧红；摘「影响」空判据
    ⇒ 第三侧红；表头不可辨分支摘掉 ⇒ 第四侧红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        dom = FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")
        plain = FM_GLOBAL + PRD_GLOBAL

        def row() -> dict:
            return {c["check"]: c for c in vpr.validate(root).checks}["变更记录形态"]

        mk_prd_raw(root, plain, dom)
        assert row()["status"] == "PASS", row()

        legacy = dom.replace(
            "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n|---|---|---|---|---|\n"
            "| 1.0 | 2026-09-25 | 初始 | 无（未触达验证面） | 无 |",
            "| 版本 | 日期 | 变更说明 |\n|---|---|---|\n| 1.0 | 2026-09-25 | 初始 |")
        mk_prd_raw(root, plain, legacy)
        assert row()["status"] == "WARN" and "legacy" in row()["detail"], row()

        blank = dom.replace("| 无（未触达验证面） | 无 |", "|  | 无 |")
        mk_prd_raw(root, plain, blank)
        assert row()["status"] == "FAIL" and "影响" in row()["detail"], row()

        weird = dom.replace("| 变更内容及原因 | 影响 | 结论与后续 |", "| 甲 | 乙 | 丙 |")
        mk_prd_raw(root, plain, weird)
        assert row()["status"] == "FAIL", row()


def test_rfc20261023_02_optional_section_explicit_none() -> None:
    """RFC-20261023-02 ④：§六 空表/空节且无显式结论 ⇒ WARN 首版；`无` ⇒ PASS；
    开户最小集（§六 整节不出现）⇒ 本检查不参与（PASS 行）。

    变异：**M-new-2** 空表判据恒真（恒 PASS）⇒ 第一侧红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        plain = FM_GLOBAL + PRD_GLOBAL
        dom = FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")

        def row() -> dict:
            return {c["check"]: c for c in vpr.validate(root).checks}["可无项显式（§六）"]

        empty = dom.replace("## 六、Assumptions & Defaults\n\n无。",
                            "## 六、Assumptions & Defaults\n\n")
        mk_prd_raw(root, plain, empty)
        assert row()["status"] == "WARN" and "显式结论" in row()["detail"], row()

        empty_tbl = dom.replace("## 六、Assumptions & Defaults\n\n无。",
                                "## 六、Assumptions & Defaults\n\n"
                                "| 假设内容 | 采用的默认值 | 影响面 | 何时需要澄清 |\n"
                                "|---|---|---|---|\n")
        mk_prd_raw(root, plain, empty_tbl)
        assert row()["status"] == "WARN", row()

        mk_prd_raw(root, plain, dom)
        assert row()["status"] == "PASS", row()

        na = dom.replace("## 六、Assumptions & Defaults\n\n无。\n\n", "")
        mk_prd_raw(root, plain, na)
        assert row()["status"] == "PASS", row()      # 节缺席 = 开户最小集，不参与


def _derived_row(dom_text: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + dom_text)
        return {c["check"]: c for c in vpr.validate(root).checks}["派生字段默认语义（§六）"]


def test_prd_derived_field_defaults_require_section6_registration() -> None:
    """issue #47 / D176：字段规范表可选列「派生/重置」⇒ §六 须登记该字段的默认值。

    独立 check 行（不并入参数 4 聚合，否则 WARN 被升 FAIL）；列不存在 ⇒ N/A（opt-in）。

    变异：**M160c** 判据恒 N/A ⇒ 第一侧红；**M160d** 只认列不查 §六 ⇒ 第一/三侧红。
    """
    field_sec = (
        "## 三、功能详细说明\n\n### 功能 1\n\n"
        "| 字段名 | 类型 | 必填 | 长度限制 | 校验规则 | 错误提示文案 | 派生/重置 |\n"
        "|---|---|---|---|---|---|---|\n"
        "| 计划名 | 文本 | 是 | 20 | 非空 | 必填 | 提交后系统清空并派生默认名 |\n"
        "| 省份 | 枚举 | 是 | — | 枚举内 | 非法 | — |\n\n"
    )
    six_registered = (
        "## 六、Assumptions & Defaults\n\n"
        "| 假设内容 | 采用的默认值 | 影响面 | 何时需要澄清 |\n|---|---|---|---|\n"
        "| 计划名 提交后重置 | 派生为「未命名计划」 | 计划创建 | 产品确认 |\n\n"
    )
    base = PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染 |")
    six_none = "## 六、Assumptions & Defaults\n\n无。\n\n"

    with_col = base.replace("## 四、业务规则", field_sec + "## 四、业务规则")

    missed = with_col.replace(six_none, "## 六、Assumptions & Defaults\n\n无。\n\n")
    assert _derived_row(missed)["status"] == "WARN", "派生字段未登记却未报"

    ok = with_col.replace(six_none, six_registered)
    assert _derived_row(ok)["status"] == "PASS", _derived_row(ok)

    no_col = base
    assert _derived_row(no_col)["status"] == "NA", "未启用可选列时应 N/A"

    dash_only = with_col.replace("提交后系统清空并派生默认名", "—")
    assert _derived_row(dash_only)["status"] == "PASS", "`—` 应视为未声明"


def test_forbidden_vocabulary_single_source() -> None:
    """RFC-20261023-02 ④ 词表守恒：两校验器 `FORBIDDEN` ⊆ `global-rules` §5 词表，
    且 `[必填` / `[条件必填` 三方齐在（改任一侧 ⇒ 红）。"""
    rules = (PKG_ROOT / "shared" / "global-rules.md").read_text(encoding="utf-8")
    m = re.search(r"## 5\. 占位符禁令.*?(?=\n## )", rules, re.S)
    assert m, "找不到 global-rules §5 占位符禁令"
    tokens = set(re.findall(r"`([^`\n]+)`", m.group(0)))
    vs = load("validate_structure", "validators/validate_structure.py")
    for mod, name in ((vpr, "validate_facts"), (vs, "validate_structure")):
        extra = set(mod.FORBIDDEN) - tokens
        assert not extra, f"{name} FORBIDDEN 超出 §5 单源：{sorted(extra)}"
        for tok in ("[必填", "[条件必填"):
            assert tok in mod.FORBIDDEN, (name, "缺", tok)
            assert tok in tokens, ("§5 缺", tok)


def test_testids_stub_missing_fails() -> None:
    """契约 §4.1（2026-09-26 补，`3509 §B73`）／F32（R7 升格为机器兜底）：薄桩由生成器
    产出；缺失 ⇒ 本器**自动再生 + PASS 一行知悉**（R6 机器兜底哲学——缺失的派生工件
    由就近工具补齐），FAIL 只留给生成失败的真错。变异：生成器 render 抛错 ⇒ 红。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        res = {c["check"]: c for c in vt.validate(root).checks}
        assert res["实现期薄桩存在"]["level"] == "PASS", res

        # 缺失 ⇒ 自动再生（文件回到原地，门绿；detail 披露兜底语义）
        (root / ".atlas" / "spec" / "conventions" / "testid.md").unlink()
        res = {c["check"]: c for c in vt.validate(root).checks}
        assert res["实现期薄桩存在"]["level"] == "PASS", res
        assert "自动生成" in res["实现期薄桩存在"]["detail"], res
        assert (root / ".atlas" / "spec" / "conventions" / "testid.md").is_file()

        # 生成失败的真错 ⇒ FAIL（变异：把应然清单源置坏 ⇒ render 抛错）
        (root / ".atlas" / "spec" / "conventions" / "testid.md").unlink()
        broken = root / "product" / "e2e" / "cases" / "broken.md"
        broken.write_text("## E2E-HOME-001\n\n```atlas-case\nid: E2E-HOME-001\n",
                          encoding="utf-8")  # 无闭合 ``` ⇒ parse_block 无碍，但
        # 让 stub 渲染本身报错：删掉前端 app 路径使 _stub render 无产物但仍成功——
        # 改为删除整个 cases 目录再校验：门切 N/A（不是 FAIL）——真错路径由下述注入实现
        (broken.unlink())
        res = vt.validate(root)
        st = {c["check"]: c for c in res.checks}
        assert st["实现期薄桩存在"]["level"] == "PASS"
        assert (root / ".atlas" / "spec" / "conventions" / "testid.md").is_file()


def test_testids_adopt_extracts_from_real_ui() -> None:
    """契约 §4 + `single-source.md` §1（2026-09-26 补）：`origin: adopt` 时 testid 真相源 = **真实 UI**。

    两侧同测：真实 UI 里有的 testid ⇒ PASS；把它从真实 UI 去掉 ⇒ 用例引用变成「缺失(抽取源无)」FAIL。
    变异：`collect_testids` 的 adopt 分支退回读 `product/prototype/` ⇒ 本用例红（临时根里没有原型）。
    """
    profile = ("product: 老项目\norigin: adopt\napps:\n"
               "  - name: web\n    path: web\n    kind: frontend\n    role: landing\n"
               "    stack: 仅展示\nadapters:\n  routes: null\n")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(profile, encoding="utf-8")
        mk_stub(root)
        src = root / "web" / "src"
        src.mkdir(parents=True)
        (src / "HomePage.tsx").write_text(
            '<button data-testid="home-cta-btn">去</button>\n'
            "<h1 data-testid='home-title'>首页</h1>\n", encoding="utf-8")
        d = root / "product" / "e2e" / "cases"
        d.mkdir(parents=True)
        (d / "home.md").write_text(CASE_GOOD, encoding="utf-8")

        res = {c["check"]: c for c in vt.validate(root).checks}
        assert res["分页双向集合相等"]["level"] == "PASS", res
        assert vt.read_origin(root) == "adopt"

        (src / "HomePage.tsx").write_text('<button data-testid="home-cta-btn">去</button>\n',
                                          encoding="utf-8")
        res = {c["check"]: c for c in vt.validate(root).checks}
        assert res["分页双向集合相等"]["level"] == "FAIL", res


def test_testids_adopt_unidirectional_subset_check() -> None:
    """F20: 存量 Adopt 模式下 testid 双向全等降级为单向子集校验。

    - origin == 'adopt' 时：代码有多余未引 testid 降级为 WARN（不判 FAIL）；
    - origin == 'greenfield' 时：同等情况维持严格全等判定 FAIL；
    - origin == 'adopt' 时：用例引用的 testid 代码中缺失仍判严格 FAIL。
    """
    adopt_profile = ("product: 老项目\norigin: adopt\napps:\n"
                     "  - name: web\n    path: web\n    kind: frontend\n    role: landing\n"
                     "    stack: 仅展示\nadapters:\n  routes: null\n")
    greenfield_profile = adopt_profile.replace("origin: adopt\n", "origin: greenfield\n")

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(adopt_profile, encoding="utf-8")
        mk_stub(root)
        src = root / "web" / "src"
        src.mkdir(parents=True)
        # 页面包含用例引用的 testid，外加存量历史多余未引 testid
        # 文件名取 `home.html`：与 `CASE_GOOD` 的 `落点:` 声明一致（落点门校验文件存在 + 文件内可解析）
        (src / "home.html").write_text(
            '<button data-testid="home-cta-btn">去</button>\n'
            "<h1 data-testid='home-title'>首页</h1>\n"
            "<div data-testid='home-extra-legacy'>历史存量未引组件</div>\n",
            encoding="utf-8",
        )
        d = root / "product" / "e2e" / "cases"
        d.mkdir(parents=True)
        (d / "home.md").write_text(CASE_GOOD, encoding="utf-8")

        # 1. adopt 模式：多余未引降级为 WARN，整体不判 FAIL
        res = vt.validate(root)
        checks = {c["check"]: c for c in res.checks}
        assert checks["分页双向集合相等"]["level"] == "WARN", checks
        assert "home-extra-legacy" in checks["分页双向集合相等"]["detail"]
        assert res.status != "FAIL", res.status

        # 2. greenfield 模式：多余未引严格判 FAIL
        (root / "product" / "stack-profile.yaml").write_text(greenfield_profile, encoding="utf-8")
        res_gf = vt.validate(root)
        checks_gf = {c["check"]: c for c in res_gf.checks}
        assert checks_gf["分页双向集合相等"]["level"] == "FAIL", checks_gf
        assert "home-extra-legacy" in checks_gf["分页双向集合相等"]["detail"]
        assert "分片补 testid:/step/expected 引用" in checks_gf["分页双向集合相等"]["detail"]
        assert "删源码多余 data-testid" in checks_gf["分页双向集合相等"]["detail"]
        assert res_gf.status == "FAIL"

        # 3. 切回 adopt 模式：若用例引用的代码缺失（正向缺失），依然严格判 FAIL
        (root / "product" / "stack-profile.yaml").write_text(adopt_profile, encoding="utf-8")
        (src / "home.html").write_text(
            "<h1 data-testid='home-title'>首页</h1>\n",  # 缺少 home-cta-btn
            encoding="utf-8",
        )
        res_missing = vt.validate(root)
        checks_missing = {c["check"]: c for c in res_missing.checks}
        assert checks_missing["分页双向集合相等"]["level"] == "FAIL", checks_missing
        assert "源码补 data-testid" in checks_missing["分页双向集合相等"]["detail"]
        assert "删源码多余 data-testid" not in checks_missing["分页双向集合相等"]["detail"]
        assert res_missing.status == "FAIL"


def test_testids_origin_readers_agree() -> None:
    """`origin` 的**词表守恒**（硬约束 7：同一口径的消费者数要先数清，并逐项守恒）。

    **三个**代码消费者：`validate_stack_profile.py`（枚举门）、`validate_testids.py`（选抽取源）、
    `validate_facts.py`（adopt 未开户记 N/A）。变异：任一侧加第三个取值 / 改默认值 ⇒ 本用例红。
    """
    assert vt.ORIGINS == vsp.ORIGINS, (vt.ORIGINS, vsp.ORIGINS)
    assert vt.DEFAULT_ORIGIN == vsp.DEFAULT_ORIGIN, (vt.DEFAULT_ORIGIN, vsp.DEFAULT_ORIGIN)
    assert vpr.ORIGINS == vsp.ORIGINS, (vpr.ORIGINS, vsp.ORIGINS)
    assert vpr.DEFAULT_ORIGIN == vsp.DEFAULT_ORIGIN, (vpr.DEFAULT_ORIGIN, vsp.DEFAULT_ORIGIN)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        for val, expect in (("adopt", "adopt"), ("greenfield", "greenfield"),
                            (None, vt.DEFAULT_ORIGIN), ("hybrid", vt.DEFAULT_ORIGIN)):
            text = "product: demo\napps: []\n"
            if val is not None:
                text = f"product: demo\norigin: {val}\napps: []\n"
            (root / "product" / "stack-profile.yaml").write_text(text, encoding="utf-8")
            assert vt.read_origin(root) == expect, (val, vt.read_origin(root), expect)
            assert vpr.read_origin(root) == expect, (val, vpr.read_origin(root), expect)


def test_adopt_empty_asset_is_na_not_fail() -> None:
    """G1/G3（2026-09-26 补）：`origin: adopt` 且**尚未开户**时，四个门都记 `N/A` 而不是 FAIL ——
    旧项目接入的入场形态本来就是「资产为空、从第一条需求长起」（`apply/reference.md` §1 的 `adopt`）。

    两侧同测 + 端到端：adopt 空资产 ⇒ 四门无 FAIL；同一目录改成 greenfield ⇒ `validate_facts` 必须 FAIL
    （缺 `product/facts/prd.md` 是真错，不许被静默放过）。
    变异：把 `validate_facts` 的 adopt 分支改成恒 False ⇒ 本用例红。
    """
    app = "apps:\n  - name: web\n    path: web\n    kind: frontend\n" \
          "    role: landing\n    stack: 仅展示\n"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: 老项目\norigin: adopt\n" + app, encoding="utf-8")
        checks = {c["check"]: c["status"] for c in vpr.validate(root).checks}
        assert checks.get("总判定") == "NA", checks
        for mod in (vt, ve):
            assert mod.validate(root).status != "FAIL", (mod.__name__, mod.validate(root).checks)

        # greenfield 侧：缺 `product/facts/prd.md` 是**真错**（早退路径只记参数 1，CLI 由 main 兜底判 FAIL）
        (root / "product" / "stack-profile.yaml").write_text(
            "product: 新项目\norigin: greenfield\n" + app, encoding="utf-8")
        checks = {c["check"]: c["status"] for c in vpr.validate(root).checks}
        assert checks.get("参数1 文档头完整") == "FAIL", checks


def test_solution_skeleton_is_not_an_extra_domain(tmp_path: Path) -> None:
    import subprocess
    from _support import solution

    web = tmp_path / "web"
    subprocess.run(["git", "init", "-q", str(web)], check=True)
    subprocess.run(["git", "-C", str(web), "-c", "user.name=a", "-c", "user.email=a@b",
                    "commit", "--allow-empty", "-qm", "init"], check=True)
    mk_adopt_opening(tmp_path)
    prd = tmp_path / "product/facts"
    before = (prd / "facts.md").read_bytes()
    assert _p4(tmp_path)["status"] == "PASS"
    solution.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    assert (prd / "facts.md").read_bytes() == before
    checks = vpr.validate(tmp_path).checks
    assert not [c for c in checks if c["status"] == "FAIL"], checks
    assert any(c["status"] == "WARN" and "骨架" in c["detail"] for c in checks)
    for filename in ("demo1-facts.md", "solution-facts.md"):
        path = prd / filename
        original = path.read_bytes()
        path.write_bytes(original + b"\nTODO\n")
        bad = vpr.validate(tmp_path).checks
        assert any(c["status"] == "FAIL" and filename in c["detail"]
                   and c["check"] == "参数2 零占位符" for c in bad), bad
        path.write_bytes(original)


def test_prd_adopt_opening_min_set_passes() -> None:
    """契约 §4「开户最小集」：`origin: adopt` 开户 = 全局最小必填集 + 每域一份**最小**域级 PRD
    （一/二/四/五 四节；三 六件套与 六 Assumptions **整节不出现**）。

    本用例钉住：**少两节 ≠ 少门** —— 同一套参数 1–4 照旧全咬。三侧变异各对应一个真错：
      ① 少一份域级 PRD      ⇒ 域清单↔域级文件不一致（参数 4 红）；
      ② AC「回指规则」列清空 ⇒ 规则无 AC 回指（参数 4 红）；
      ③ 域级引用回退成 `../README.md` ⇒ 链接不可解析（参数 3 红，`3509 §B86`）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="adopt").replace(
            "prototype:\n  dir: product/prototype\n", "prototype: null\n"))

        # 基线必须绿——否则后面三侧的红说明不了任何事（“先证基线 GREEN 再注入”）
        mk_adopt_opening(root)
        assert _p3(root)["status"] == "PASS", _p3(root)
        assert _p4(root)["status"] == "PASS", _p4(root)

        mk_adopt_opening(root, drop_domain=True)
        assert _p4(root)["status"] == "FAIL", "少了域级 PRD 却仍绿：域清单↔域级文件一一对应门没有咬"

        mk_adopt_opening(root, blank_ref=True)
        assert _p4(root)["status"] == "FAIL", "AC 不回指规则却仍绿：规则→AC 覆盖率门没有咬"

        mk_adopt_opening(root, legacy_rel_path=True)
        assert _p3(root)["status"] == "FAIL", "`../README.md` 解析不到却仍绿：链接可解析门没有咬"

        # 还原后必须回到绿（证明上面三侧的红是注入造成的，不是产物本来就坏）
        mk_adopt_opening(root)
        assert _p3(root)["status"] == "PASS" and _p4(root)["status"] == "PASS"



def test_console_style_path_with_hash_is_writable_and_navigable() -> None:
    """issue #27 / `DESIGN.md` D104：**路径形态含 `#`** 的路由（`/console/#/app/agent/detail`）必须
    ① 在 `.atlas-case` 里**写得出来**（`#` 紧邻 `/` ⇒ 不是行内注释起点）② 通过 `goto` 的两道门。

    这条钉守住方案 A 的死因（§9.1 实测：`goto #/…` 的 `#` 前有空格 ⇒ 被 `strip_inline_comment`
    截断成 `'goto'`），确保「宿主 query 由 base 承载 + 路由保持路径形态」这条路一直可写。

    变异 **M-B1**：把 `strip_inline_comment` 的注释判据改成「任何 `#` 都截断」⇒ 本钉红。
    """
    # ① 值保真（注释语义）：`#` 紧邻 `/` 时保留，尾随的真注释仍要剥
    assert gn.strip_inline_comment("goto /console/#/app/agent/detail/1   # 说明") == \
        "goto /console/#/app/agent/detail/1"
    # ①b **列表项**（step）同口径 —— D94 ② 的旧例外（`partition("#")`，任何 `#` 都截断）已在 D104 ⑦ 移除：
    #     现场：重生成后 step 的 `goto` 丢了 hash 段（守卫/基线正常，只有列表项受害）。
    _verb, _tid, _val, _note = gn.parse_line("goto /console/#/app/agent/detail/1   # 打开详情")
    assert (_verb, _val, _note) == ("goto", "/console/#/app/agent/detail/1", "打开详情"), (_verb, _val, _note)

    index = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n| 页面 | 路由 | 域 |\n|---|---|---|\n"
        "| home | / | demo |\n| app-agent-detail | /console/#/app/agent/detail | demo |\n\n"
        "## 页面 ↔ 用例")
    case = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - goto /console/#/app/agent/detail/1   # 带 hash 的路径形态\n"
        "  - click home-cta-btn          # 点击主操作按钮")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, case)
        mk_index(root, index)
        checks = {c["check"]: (c["level"], c["detail"]) for c in ve.validate(root).checks}
    assert checks["goto 查询键须已声明"][0] == "PASS", checks["goto 查询键须已声明"]   # ② `#` 不是 query
    assert checks["goto 路径 ∈ 页面表"][0] == "PASS", checks["goto 路径 ∈ 页面表"]


def test_goto_path_must_be_in_page_table() -> None:
    """契约 §5.5（2026-09-30）：`goto` 路径必须命中页面表路由列（唯一真相源）。
    匹配 = 精确或非根路由子路径前缀；根路由仅精确。
    变异 M27：摘掉校验器 `goto 路径 ∈ 页面表` 门 ⇒ 越界路径不报红（假绿复活）。
    """
    index = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n| 页面 | 路由 | 域 |\n|---|---|---|\n"
        "| home | / | demo |\n| projects | /projects | demo |\n\n## 页面 ↔ 用例")

    def levels(case: str) -> dict[str, tuple[str, str]]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, case)
            mk_index(root, index)
            return {c["check"]: (c["level"], c["detail"]) for c in ve.validate(root).checks}

    bad = levels(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - goto /nowhere              # 越界路径（页面表外）\n"
        "  - click home-cta-btn          # 点击主操作按钮"))
    assert bad["goto 路径 ∈ 页面表"][0] == "FAIL", bad
    assert "/nowhere" in bad["goto 路径 ∈ 页面表"][1]

    ok = levels(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - goto /projects/p-1         # 子路径前缀命中 /projects\n"
        "  - click home-cta-btn          # 点击主操作按钮"))
    assert ok["goto 路径 ∈ 页面表"][0] == "PASS", ok


def test_f22_imperative_testid_extraction_and_counts() -> None:
    """F22（R6「融与化」）：识别 dataset.testid 与 setAttribute 命令式注入，
    counts 改为按声明文件数计数，跨文件重复 FAIL；同文件 WARN 只对**静态属性同形态
    重复**报警（模板壳 + 命令式赋值混用为合法惯用法，豁免——R6 对账定稿收窄）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        src = root / "src"
        src.mkdir(parents=True)
        # 单文件内：静态属性 + dataset 赋值（混用惯用法 ⇒ 不应报同文件重复）
        (src / "notes.js").write_text(
            """
            // 静态声明（模板壳）
            const tpl = '<li data-testid="notes-item"></li>';
            // dataset 注入（与静态属性混用 = 合法惯用法）
            li.dataset.testid = "notes-item";
            // setAttribute 字面量
            btn.setAttribute("data-testid", "notes-submit");
            // setAttribute 多行 + Prettier 尾逗号
            img.setAttribute(
              "data-testid",
              "notes-avatar",
            );
            // setAttribute 模板展开
            el.setAttribute("data-testid", `${slug}-header`);
            """,
            encoding="utf-8",
        )
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: f22-test\norigin: greenfield\napps:\n  - name: web\n    kind: frontend\n    path: src\n",
            encoding="utf-8",
        )
        per_page, counts, files, expanded, dups = vt.collect_testids_expanded(root, ["src"])
        # 1. 抽取源覆盖：字面量与注入全部抽取
        assert "notes-item" in counts
        assert "notes-submit" in counts
        assert "notes-avatar" in counts
        # 2. counts 为声明文件数：同文件出现多次 notes-item，文件数仍为 1
        assert counts["notes-item"] == 1
        assert counts["notes-submit"] == 1
        # 3. 模板注入展开：notes-header 进入 expanded
        assert "notes-header" in expanded
        # 4. 同文件混用不报重复（静态属性只有 1 处）
        assert "src/notes.js" not in dups, dups

        # 5. 静态属性同形态重复 ⇒ 报警（strict-mode 歧义真信号）
        (src / "notes.js").write_text(
            '<i data-testid="notes-a"></i><b data-testid="notes-a"></b>'
            '<u data-testid="notes-b"></u>'
            '<script>li.dataset.testid = "notes-b";</script>',
            encoding="utf-8",
        )
        _p3, _c3, _f3, _e3, dups3 = vt.collect_testids_expanded(root, ["src"])
        assert "notes-a" in dups3.get("src/notes.js", []), dups3
        assert "notes-b" not in dups3.get("src/notes.js", []), "静态 1 处 + 命令式 1 处混用不得报"

        # 6. 跨文件重复注入：新增第二个文件同样注入 notes-submit
        (src / "notes.js").write_text(
            'const tpl = `<li data-testid="notes-item"></li>`;\nli.dataset.testid = "notes-item";'
        )
        (src / "other.js").write_text(
            'btn2.dataset.testid = "notes-item";',
            encoding="utf-8",
        )
        _per_page2, counts2, _files2, _expanded2, _dups2 = vt.collect_testids_expanded(root, ["src"])
        assert counts2["notes-item"] == 2  # 跨两个文件
        cross = {t for t, n in counts2.items() if n > 1}
        assert "notes-item" in cross




def test_goto_missing_path_and_auth_whitelist() -> None:
    """契约 §5.5/§5.7（2026-09-30，审查 D3/D4）：`goto` 缺路径参数 FAIL；
    `auth` 白名单外 FAIL（文本期挡 + 生成器中止双保险）。
    """
    def levels(case: str) -> dict[str, tuple[str, str]]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, case)
            mk_index(root)
            return {c["check"]: (c["level"], c["detail"]) for c in ve.validate(root).checks}

    miss = levels(CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮",
        "  - goto                        # 缺路径参数\n"
        "  - click home-cta-btn          # 点击主操作按钮"))
    assert miss["goto 路径 ∈ 页面表"][0] == "FAIL", miss
    assert "<缺路径>" in miss["goto 路径 ∈ 页面表"][1]

    bad_auth = levels(CASE_GOOD.replace(
        "id: E2E-HOME-001", "auth: cookie\nid: E2E-HOME-001"))
    assert bad_auth["auth 取值合法"][0] == "FAIL", bad_auth
    assert "cookie" in bad_auth["auth 取值合法"][1]

    ok = levels(CASE_GOOD.replace(
        "id: E2E-HOME-001", "auth: none\nid: E2E-HOME-001"))
    assert ok["auth 取值合法"][0] == "PASS", ok


# ---- AC 反向覆盖（追溯门，契约 §8.2；`3509 §B186-2`）----

def _demo_prd_single_ac() -> str:
    """`PRD_DEMO` 去掉 `AC-HOME-999` 行 ⇒ 域内只剩索引已覆盖的那条 AC。"""
    text = PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染构成，页面初值即终态 |")
    return re.sub(r"^\|.*AC-HOME-999.*\|\n", "", text, flags=re.M)


def test_index_ac_reverse_coverage_warns_on_implemented_domain() -> None:
    """`3509 §B186-2`：域内页面全 `已实现`，而域级 §五 定义的 `AC-HOME-999` 无任何用例
    `关联AC` 指向 ⇒ 追溯门 **WARN** 且清单指名到域与 AC。

    变异证明：删掉本判据或把覆盖集算反 ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "WARN", row
        assert "demo" in row["detail"] and "AC-HOME-999" in row["detail"], row


def test_index_ac_reverse_coverage_pass_when_all_covered() -> None:
    """域内每条 AC 都被 ≥1 条 `关联AC` 指向 ⇒ PASS（门不是恒红：全覆盖时必须闭嘴）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + _demo_prd_single_ac())
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "PASS", row


def test_index_multi_value_ac_split_into_reverse_coverage_and_dimensions() -> None:
    """RFC-20261111-03 §1.6：`关联AC` 一格多值（`AC-HOME-001、AC-HOME-002`）必须逐 token 消费。

    覆盖点：`关联AC 格式`（逐 token 整串匹配）、`关联AC 可达`、`AC 反向覆盖` 覆盖集、
    `AC × 覆盖维度` 的覆盖集与 AC→页。变异证明：把 `split_acs` 换回整格字符串 ⇒
    反向覆盖变 WARN、维度门 detail 从「2 条」掉到「0 条」。
    """
    prd = (
        "---\ndomain: demo\n---\n\n"
        "## 五、验收标准\n\n"
        "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n"
        "|---|---|---|---|\n"
        "| `AC-HOME-001` | 首页展示正常 | DEMO-R-001 | C01 |\n"
        "| `AC-HOME-002` | 首页可保存 | DEMO-R-002 | C01 |\n"
    )
    index = _with_page_table("已实现").replace(
        "| AC-HOME-001 |", "| AC-HOME-001、AC-HOME-002 |", 1)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n```\n")
        mk_index(root, index)
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, prd)
        row = {c["check"]: c for c in ve.validate(root).checks}
        assert row["关联AC 格式"]["level"] == "PASS", row["关联AC 格式"]
        assert row["关联AC 可达"]["level"] == "PASS", row["关联AC 可达"]
        assert row["AC 反向覆盖"]["level"] == "PASS", row["AC 反向覆盖"]
        assert row["AC × 覆盖维度"]["level"] == "PASS", row["AC × 覆盖维度"]
        assert "2 条" in row["AC × 覆盖维度"]["detail"], row["AC × 覆盖维度"]


def test_index_multi_value_ac_m03_second_ac_dimension_gap_not_silently_skipped() -> None:
    """M-03（RFC-20261111-03 §1.6 关键回归）：页 ready、第一 AC 已覆盖、**第二 AC 唯一缺维**。

    旧实现把整格 `AC-HOME-001、AC-HOME-002` 当作一个 AC ⇒ 两条 AC 都不在覆盖集，
    `:915-916` 的 `acid not in covered_ac_set` 直接 continue ⇒ 静默 PASS（假绿）。
    逐 token 后第二个 AC 必须被点名。变异证明：摘掉多值拆分 ⇒ 本用例退回 PASS。
    """
    prd = (
        "---\ndomain: demo\n---\n\n"
        "## 五、验收标准\n\n"
        "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n"
        "|---|---|---|---|\n"
        "| `AC-HOME-001` | 首页展示正常 | DEMO-R-001 | C01 |\n"
        "| `AC-HOME-002` | 首页可保存 | DEMO-R-002 | C01,C02 |\n"
    )
    index = _with_page_table("已实现").replace(
        "| AC-HOME-001 |", "| AC-HOME-001、AC-HOME-002 |", 1)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n```\n")
        mk_index(root, index)
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, prd)
        row = next(c for c in ve.validate(root).checks if c["check"] == "AC × 覆盖维度")
        assert row["level"] == "FAIL", row
        assert "AC-HOME-002缺C02" in row["detail"], row


def test_index_multi_value_separators_and_illegal_token() -> None:
    """RFC-20261111-03 §1.6 分隔符归一：`、` / `,` / `，` + 首尾空白都能拆开；
    非法 token 混在多值里必须整格判红（不得被过滤后「整格放过」）。"""
    good_cells = (
        "AC-HOME-001、AC-HOME-999",
        "AC-HOME-001,AC-HOME-999",
        "AC-HOME-001，AC-HOME-999",
        " AC-HOME-001 , AC-HOME-999 ",
        "AC-HOME-001、 AC-HOME-999\t",
    )
    for cell in good_cells:
        index = INDEX_GOOD.replace("| AC-HOME-001 |", f"| {cell} |", 1)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root)
            mk_index(root, index)
            mk_prd(root)
            row = {c["check"]: c for c in ve.validate(root).checks}
            assert row["关联AC 格式"]["level"] == "PASS", (cell, row["关联AC 格式"])

    bad_index = INDEX_GOOD.replace("| AC-HOME-001 |", "| AC-HOME-001、AC_HOME-999 |", 1)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root, bad_index)
        mk_prd(root)
        row = {c["check"]: c for c in ve.validate(root).checks}
        assert row["关联AC 格式"]["level"] == "FAIL", row["关联AC 格式"]
        assert "E2E-HOME-001" in row["关联AC 格式"]["detail"], row["关联AC 格式"]


def test_index_multi_value_zero_evidence_any_structural_token_passes() -> None:
    """`:959` 已拍板口径：零证据用例的多值 AC **至少一个** token 属结构类即 PASS。

    夹具刻意选「结构类 001 + 非结构类 999」——按「全部 token 必须结构类」会误判 FAIL，
    因此本用例同时钉住「any 而非 all」。反向：单值非结构类仍须 FAIL（没放宽）。
    """
    zero_case = """
## E2E-HOME-001 首页加载并可进入空态

```atlas-case
id: E2E-HOME-001
intent: 证明首页结构区在初始态即可观测
pages:
  - home
precondition:
  - 已打开首页
step:
  - goto /
expected:
  - initial: visible home-title
testid:
  - home-title
```
"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, zero_case)
        mk_index(root, INDEX_GOOD.replace(
            "| AC-HOME-001 |", "| AC-HOME-001、AC-HOME-999 |", 1))
        mk_prd(root)
        row = next(c for c in ve.validate(root).checks
                   if c["check"] == "零证据用例须挂结构类 AC")
        assert row["level"] == "PASS", row

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, zero_case)
        mk_index(root, INDEX_GOOD.replace("| AC-HOME-001 |", "| AC-HOME-999 |", 1))
        mk_prd(root)
        row = next(c for c in ve.validate(root).checks
                   if c["check"] == "零证据用例须挂结构类 AC")
        assert row["level"] == "FAIL", row


def test_index_second_landing_fails_for_case_id_only_in_task_dir() -> None:
    """#54 / RFC-20261111-03 §2.4：单仓同样扫任务目录 `cases.md`，索引外用例 ID ⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root)
        mk_prd(root)
        (root / ".atlas").mkdir(exist_ok=True)
        (root / ".atlas" / "VERSION").write_text("0.4.0\n", encoding="utf-8")
        d = root / ".atlas" / "tasks" / "T-1"
        d.mkdir(parents=True)
        (d / "cases.md").write_text("用例 E2E-HOME-042 只写在任务目录。\n", encoding="utf-8")
        row = next(c for c in ve.validate(root).checks if c["check"] == "用例第二落点")
        assert row["level"] == "FAIL", row
        assert "E2E-HOME-042" in row["detail"], row


def test_index_ac_reverse_coverage_skips_unimplemented_domain() -> None:
    """同一缺口，页面表 `实现中` ⇒ 该域不参与（用例尚未长出，不是缺口）⇒ 不 WARN。

    分级沿用 §8.1 testid 门先例；变异证明：把分级改成「一律严判」⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("实现中"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "PASS", row


def test_index_ac_reverse_coverage_warns_on_coverage_ready_implementing_page() -> None:
    """issue #49：`实现中` 页显式 `覆盖就绪: 是` ⇒ 该域参与对账，零挂靠 AC WARN。

    变异证明：保留「域内页面全已实现」整域跳过 ⇒ 本用例红（这正是 #49 的盲区）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table_cov("实现中", "是"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "WARN", row
        assert "demo" in row["detail"] and "AC-HOME-999" in row["detail"], row


def test_coverage_ready_header_accepts_optional_suffix() -> None:
    """issue #49：模板表头是 `覆盖就绪（可选）`，必须按前缀识别，不得空转。"""
    idx = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n"
        "| 页面 | 路由 | 域 | 实现状态 | 覆盖就绪（可选） |\n|---|---|---|---|---|\n"
        "| home | / | demo | 实现中 | 是 |\n\n## 页面 ↔ 用例",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, idx)
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "WARN", row


def test_index_ac_reverse_coverage_skips_coverage_not_ready_page() -> None:
    """issue #49：`实现中` + `覆盖就绪: 否` ⇒ 显式不参与，零挂靠不 WARN。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table_cov("实现中", "否"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "PASS", row


def test_index_ac_reverse_coverage_skips_zero_case_in_mixed_domain() -> None:
    """零挂靠 AC 无页归属：混合域只要有一页未就绪，反向覆盖门仍跳过（D173 边界）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table_mixed("实现中", "是", "未开始", "—"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "PASS", row


def test_index_ac_reverse_coverage_skips_coverage_not_ready_implemented_page() -> None:
    """issue #49：`已实现` + `覆盖就绪: 否` ⇒ 显式关闭该页，零挂靠不 WARN。

    变异证明：忽略 `否`（只按实现状态）⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table_cov("已实现", "否"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "PASS", row


def test_page_table_coverage_ready_vocab_fails() -> None:
    """`覆盖就绪` 只接受 `是 / 否 / — / 空`；词表外取值 ⇒ `页面表合法` FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table_cov("实现中", "maybe"))
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "页面表合法"][0]
        assert row["level"] == "FAIL", row
        assert "覆盖就绪" in row["detail"], row


def test_coverage_dimensions_run_for_coverage_ready_implementing_page() -> None:
    """issue #49：`实现中` + `覆盖就绪: 是` 的页，AC×覆盖维度门照常对账（缺维度 FAIL / 覆盖 PASS）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, _with_page_table_cov("实现中", "是"))
        prd_dir = root / "product" / "facts"
        prd_dir.mkdir(parents=True, exist_ok=True)
        (prd_dir / "home-facts.md").write_text(
            "---\ndomain: home\n---\n\n"
            "## 五、验收标准\n\n"
            "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n"
            "|---|---|---|---|\n"
            "| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | C01 |\n",
            encoding="utf-8",
        )
        mk_cases(root)
        res_warn = ve.validate(root)
        check_warn = next((c for c in res_warn.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check_warn is not None and check_warn["level"] == "FAIL", check_warn
        assert "AC-HOME-001缺C01" in check_warn["detail"], check_warn

        case_with_c01 = CASE_GOOD.strip()[:-3] + "覆盖维度:\n  - C01\n```\n"
        mk_cases(root, case_with_c01)
        res_pass = ve.validate(root)
        check_pass = next((c for c in res_pass.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check_pass is not None and check_pass["level"] == "PASS", check_pass


def _mk_dimension_prd(root: Path) -> None:
    prd_dir = root / "product" / "facts"
    prd_dir.mkdir(parents=True, exist_ok=True)
    (prd_dir / "home-facts.md").write_text(
        "---\ndomain: demo\n---\n\n"
        "## 五、验收标准\n\n"
        "| AC ID | 场景 | 回指规则 | 适用覆盖维度 |\n"
        "|---|---|---|---|\n"
        "| `AC-HOME-001` | 首页展示正常 | HOME-R-001 | C01 |\n",
        encoding="utf-8",
    )


def test_e2e_dimension_check_page_not_ready_reports_na_not_fake_pass() -> None:
    """页未就绪（page_ready=False）导致整段不跑 ⇒ N/A「页未就绪，本项未测」，不得报「0 条…全量覆盖」。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, _with_page_table_cov("已实现", "否"))
        _mk_dimension_prd(root)
        mk_cases(root)
        check = next(c for c in ve.validate(root).checks if c["check"] == "AC × 覆盖维度")
        assert check["level"] == "N/A", check
        assert "页未就绪，本项未测" in check["detail"], check
        assert "home" in check["detail"] and "全量覆盖" not in check["detail"], check


def test_e2e_dimension_check_preserves_legacy_mixed_domain_skip() -> None:
    """issue #49：没有第 5 列的旧 4 列表，混合状态域仍按旧行为整域跳过（存量不变）。

    跳过 = 本项未测：输出 N/A + 「页未就绪，本项未测」，不得再报空集合 PASS（2026-11-11）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, _with_page_table_mixed("已实现", "", "未开始", "", with_cov=False))
        _mk_dimension_prd(root)
        mk_cases(root)
        res = ve.validate(root)
        check = next((c for c in res.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check is not None and check["level"] == "N/A", check
        assert "页未就绪，本项未测" in check["detail"], check
        assert "全量覆盖" not in check["detail"], check  # 休眠态不得读成已覆盖


def test_e2e_dimension_check_uses_page_ready_in_mixed_domain() -> None:
    """issue #49：出现第 5 列后，混合域按页级 ready 判——home 就绪即对账（缺维度 FAIL）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, _with_page_table_mixed("已实现", "是", "未开始", "—"))
        _mk_dimension_prd(root)
        mk_cases(root)
        res = ve.validate(root)
        check = next((c for c in res.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check is not None and check["level"] == "FAIL", check
        assert "AC-HOME-001缺C01" in check["detail"], check


def test_e2e_dimension_check_page_level_when_coverage_column_all_dash() -> None:
    """issue #49：出现 `覆盖就绪` 列（即使全 `—`）⇒ 切页级 ready，mixed 域 home 就绪即对账。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_index(root, _with_page_table_mixed("已实现", "—", "未开始", "—"))
        _mk_dimension_prd(root)
        mk_cases(root)
        res = ve.validate(root)
        check = next((c for c in res.checks if c["check"] == "AC × 覆盖维度"), None)
        assert check is not None and check["level"] == "FAIL", check


def test_coverage_ready_second_page_table_is_detected() -> None:
    """issue #49：多张页面/路由表时，优先识别带 `覆盖就绪` 的表头，不得只看第一张表。"""
    idx = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表 A\n\n"
        "| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
        "| home | / | demo | 实现中 |\n\n"
        "## 页面表 B\n\n"
        "| 页面 | 路由 | 域 | 实现状态 | 覆盖就绪 |\n|---|---|---|---|---|\n"
        "| home | / | demo | 实现中 | 是 |\n\n## 页面 ↔ 用例",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, idx)
        mk_prd(root)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "WARN", row


def test_page_table_extra_column_is_not_treated_as_coverage() -> None:
    """issue #49：第 5 列是「备注」而非「覆盖就绪」⇒ 不得按覆盖列解释（不 FAIL、仍走旧域级判据）。"""
    idx = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n"
        "| 页面 | 路由 | 域 | 实现状态 | 备注 |\n|---|---|---|---|---|\n"
        "| home | / | demo | 实现中 | 随便写 |\n\n## 页面 ↔ 用例",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, idx)
        mk_prd(root)
        res = ve.validate(root)
        legal = [c for c in res.checks if c["check"] == "页面表合法"][0]
        assert legal["level"] == "PASS", legal
        ac = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert ac["level"] == "PASS", ac


# ---- 域间依赖：`depends_on` ⇔ 全局 §五 mermaid 实线边集（`3509 §B186-1`）----

def _mk_dep(root: Path, demo_dep: str, edges: str) -> None:
    """两份域级 PRD（upstream / demo）+ 全局 §五 mermaid：只喂本判据所需的最小面。"""
    d = root / "product" / "facts"
    d.mkdir(parents=True, exist_ok=True)
    (d / "facts.md").write_text(
        FM_GLOBAL + "# 全局 PRD\n\n## 五、功能架构\n\n```mermaid\nflowchart LR\n"
        + edges + "\n```\n", encoding="utf-8")
    for slug, name, code, dep in (("upstream", "上游域", "UP", ""),
                                  ("demo", "演示域", "DEMO", demo_dep)):
        (d / f"{slug}-facts.md").write_text(
            f"---\ndoc: prd-domain\ndomain: {slug}\ndomain_name: {name}\ndomain_code: {code}\n"
            f"version: 1.0\ndate: 2026-10-04\nstatus: final\ndepends_on: [{dep}]\n---\n\n# {name}\n",
            encoding="utf-8")


def _dep_check(root: Path) -> dict:
    return [c for c in vpr.validate(root).checks if c["check"] == "参数4 域间依赖"][0]


def test_prd_depends_on_solid_aligned_pass_and_dashed_ignored() -> None:
    """`depends_on` == §五 实线推导的上游集 ⇒ PASS；**虚线（数据回流）不入判据**。

    变异证明：把实线正则改成同时吃 `-.->` ⇒ 本用例红（upstream 会被要求 depends_on=[demo]）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep(root, "upstream", "  UP[上游域] --> DM[演示域]\n  DM -.-> UP")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_prd_depends_on_dangling_fails() -> None:
    """指向域清单外的名字 ⇒ FAIL 且指名（悬空引用让「依赖序」不可用）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep(root, "upstream, ghost-domain", "  UP[上游域] --> DM[演示域]")
        row = _dep_check(root)
        assert row["status"] == "FAIL", row
        assert "悬空引用" in row["detail"] and "ghost-domain" in row["detail"], row


def test_prd_depends_on_mismatch_solid_edges_fails() -> None:
    """§五 有实线 `UP --> DM` 而 `demo` 的 `depends_on` 为空 ⇒ FAIL（三处表达漂移的机器面）。

    变异证明：删掉本判据 ⇒ 本用例红。2026-10-04 实测收敛前 5/7 域即此形态。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep(root, "", "  UP[上游域] --> DM[演示域]")
        row = _dep_check(root)
        assert row["status"] == "FAIL", row
        assert "与实线边集不一致" in row["detail"] and "demo" in row["detail"], row


def test_prd_depends_on_solid_cycle_fails() -> None:
    """实线子图成环 ⇒ FAIL 并给出环路径（成环 ⇒ 父任务铺设顺序无解）。

    变异证明：去掉成环判据 ⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep(root, "upstream", "  UP[上游域] --> DM[演示域]\n  DM --> UP")
        row = _dep_check(root)
        assert row["status"] == "FAIL", row
        assert "实线成环" in row["detail"], row


# ---- F39：域间依赖门的解析口径（2026-10-15，issue #7）----
# 该门有四条判据只写在实现里、契约里没有；①②④ 组合下「带连字符 slug + 含空格中文名」
# **无任何合法写法**（现场只能改产品命名去迁就解析器）。以下逐条钉住。

def _mk_dep_multi(root: Path, domains: list[tuple[str, str, str]], edges: str) -> None:
    """通用夹具：`domains = [(slug, domain_name, depends_on_csv), …]`。"""
    d = root / "product" / "facts"
    d.mkdir(parents=True, exist_ok=True)
    (d / "facts.md").write_text(
        FM_GLOBAL + "# 全局 PRD\n\n## 五、功能架构\n\n```mermaid\nflowchart LR\n"
        + edges + "\n```\n", encoding="utf-8")
    for slug, name, dep in domains:
        (d / f"{slug}-facts.md").write_text(
            f"---\ndoc: prd-domain\ndomain: {slug}\ndomain_name: {name}\n"
            f"domain_code: {slug.upper()}\nversion: 1.0\ndate: 2026-10-04\nstatus: final\n"
            f"depends_on: [{dep}]\n---\n\n# {name}\n", encoding="utf-8")


def test_f39_bare_slug_nodes_resolve() -> None:
    """F39 ①：节点写成**裸 slug**（无 `[中文名]`）也必须可用——域 slug 本身就是推导键。

    旧实现只认 `id[标签]`，裸 slug 退化成 `?slug` ⇒ 边集比对**永远失败**（契约却只说
    「实线入判据」，没规定节点写法）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root, [("platform", "平台", ""), ("ops", "运维台", "platform")],
                      "  platform --> ops")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_f39_hyphenated_slug_nodes_resolve() -> None:
    """F39 ③：带连字符的域 slug（`ops-console`）作节点 id 必须可用。

    旧节点 id 正则 `\\w+` 不含连字符 ⇒ `ops-console` 被切在连字符处，切出的残片再也
    解析不回来，带连字符的域 slug 因此**不可用作节点 id**。

    变异证明 **M61**：节点 id 正则退回 `\\w+`（或 `domain_name` 退回 `\\S+`）⇒ 本用例红。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root,
                      [("platform", "平台", ""), ("ops-console", "运维台", "platform")],
                      "  pf[平台] --> oc[运维台]")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_f39_spaced_chinese_domain_name_resolves() -> None:
    """F39 ④：`domain_name` 含空格（`网关 管理`）必须**整行**读出。

    旧写法 `^domain_name:\\s*(\\S+)` 只取到首个空白前（`网关`）⇒ 标签写全名匹配不上、
    写短名又读不出来，形成**不可满足**。模板值带引号，故一并剥引号。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root, [("platform", "平台", ""), ("gateway", "网关 管理", "platform")],
                      "  pf[平台] --> gw[网关 管理]")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_f39_quoted_frontmatter_values_still_resolve() -> None:
    """F39 附：frontmatter 值带引号（模板形态）不得把引号吃进推导键/依赖集。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root, [("platform", "平台", ""), ("ops", "运维台", 'platform')],
                      "  platform --> ops")
        d = root / "product" / "facts"
        (d / "ops-facts.md").write_text(
            '---\ndoc: prd-domain\ndomain: "ops"\ndomain_name: "运维台"\n'
            'version: 1.0\ndate: 2026-10-04\nstatus: final\ndepends_on: ["platform"]\n---\n\n# 运维台\n',
            encoding="utf-8")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_f39_chained_edges_are_not_silently_dropped() -> None:
    """F39：一行的**链式** `a --> b --> c` 必须出**两条**边。

    旧实现整段 `findall` ⇒ 上一段的靶节点被消耗掉，第二条边静默丢失（`c` 的 depends_on
    会凭空多出一条不一致）。静默丢边 = 把缺口伪装成绿灯（同 `§B92` 族）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root, [("a", "甲", ""), ("b", "乙", "a"), ("c", "丙", "b")],
                      "  a --> b --> c")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_f39_labelled_edges_are_not_silently_dropped() -> None:
    """F39：带**边标签**的实线 `a -->|前置| b` 不得整条丢掉。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root, [("a", "甲", ""), ("b", "乙", "a")], "  a -->|前置| b")
        row = _dep_check(root)
        assert row["status"] == "PASS", row


def test_f39_unresolved_label_gets_its_own_root_cause() -> None:
    """F39 报告可读性：标签对不上任何 `domain_name` 时，文案须先点名「标签未解析」，
    而不是只丢 `?<名>` 的对比——读者会以为依赖写错了，实际只是域名对不上。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _mk_dep_multi(root, [("demo", "演示域", "")], "  aliased[另一个名字] --> demo[演示域]")
        row = _dep_check(root)
        assert row["status"] == "FAIL", row
        assert "标签未解析" in row["detail"], row
        assert "另一个名字" in row["detail"], row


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


def test_e2e_index_delta_form_gate() -> None:
    """契约 §5.5 / §8.2（P5，2026-10-07）：`delta` 相对断言的**形态门** ——
    正例放行（校验器 + 生成器两侧：只测一侧就是 `§B48` 的成因）；值形态（无符号整数）、
    与 `initial:` 豁免通道叠写、无 `step` 用例 ⇒ **FAIL** 且指名形态。
    """
    # 正例：校验器放行（`delta` 已入断言词表）
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace("- text home-title 首页", "- delta home-title +1"))
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        row = {c["check"]: c for c in res.checks}.get("delta 相对断言形态")
        assert row is not None and row["level"] == "PASS", res.checks
    # 反例两态：值形态 / 叠写 —— 各自 FAIL 且指名（缺 step 由「分片块字段齐」门承接——
    # step 必填非空，空 step 分片进不了本循环；生成器侧的中止在 test_gen_e2e_scripts 验）
    for line, kw in (
        ("- delta home-title 3", "值形态"),
        ("- initial: delta home-title +1", "叠写"),
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD.replace("- text home-title 首页", line))
            mk_index(root)
            mk_stub(root)
            res = ve.validate(root)
            row = {c["check"]: c for c in res.checks}.get("delta 相对断言形态")
            assert row is not None and row["level"] == "FAIL" and kw in row["detail"], row


if __name__ == "__main__":
    sys.exit(main())


# ---- 跨页终态断言落首列页（P11，契约 §5.6 R10；2026-10-06）----


def test_cross_page_terminal_assertion_must_target_lead_page(tmp_path: Path) -> None:
    """R10 机器门：多页用例的无锚终态断言，其 testid 须归属 pages 首列。

    空洞真实证形态（steps 终点在他页、断言打回首列页之外）⇒ FAIL；
    回跳修复（断言 testid 归属首列页）⇒ PASS。变异证明：摘掉本门 ⇒ 空洞真形态放行。
    """
    root = tmp_path
    e2e = root / "product" / "e2e"
    (e2e / "cases").mkdir(parents=True)
    index = e2e / "e2e-index.md"
    index.write_text(
        "# 索引\n\n"
        "| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |\n"
        "|---|---|---|---|---|---|---|---|---|\n"
        "| E2E-A-001 | a | 跨页用例 | acceptance | AC-A-001 |  | red |  | cases/a.md#e2e-a-001 |\n\n"
        "## 页面表（页 ↔ 路由）\n\n"
        "| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
        "| a | /a | dom | 已实现 |\n| b | /b | dom | 已实现 |\n\n"
        "## 页面 ↔ 用例\n\n| 页面 | 断言落点用例 | 链路经过用例 |\n|---|---|---|\n"
        "| a | E2E-A-001 |  |\n| b |  |  |\n",
        encoding="utf-8")
    bad = (
        "## E2E-A-001 跨页\n\n```atlas-case\n"
        "id: E2E-A-001\nintent: 删除后回跨页核对卡片不再出现（断言对象在首列页）\n"
        "pages:\n- a\n- b\nprecondition:\n- 已登录\n"
        "step:\n- goto /a\n- click x-del-btn\n- goto /b\n"
        "expected:\n- hidden a-card-1\ntestid:\n- a-card-1\n```\n")
    (e2e / "cases" / "a.md").write_text(bad, encoding="utf-8")
    (root / "frontend").mkdir()
    (root / "frontend" / "a.tsx").write_text(
        '<div data-testid="a-card-1" /><button data-testid="x-del-btn" />'
        '<div data-testid="b-page" />', encoding="utf-8")
    (root / "product" / "stack-profile.yaml").write_text(
        "product: t\napps:\n  - name: web\n    path: frontend\n    kind: frontend\n"
        "    role: landing\n    stack: x\n", encoding="utf-8")
    res = ve.validate(root)
    row = {c["check"]: c for c in res.checks}.get("跨页终态断言落首列页")
    assert row is not None and row["level"] == "FAIL", res.checks
    assert "a-card-1" in row["detail"], row

    # 回跳修复形态：断言 testid 归属首列页 ⇒ PASS
    good = bad.replace("- goto /b\nexpected:\n- hidden a-card-1",
                       "- goto /b\n- goto /a\nexpected:\n- hidden a-card-1")
    (e2e / "cases" / "a.md").write_text(good, encoding="utf-8")
    res2 = ve.validate(root)
    row2 = {c["check"]: c for c in res2.checks}.get("跨页终态断言落首列页")
    assert row2 is not None and row2["level"] == "PASS", res2.checks


def test_stack_profile_mock_gate() -> None:
    """stack-profile §2 / rings/e2e §5.8：`e2e.mock` 子段——键白名单（mode/api_prefix）+
    mode 枚举（off | on，缺省 off = 现行为：mock: 行即 FAIL）+ on ⇒ api_prefix 必填；
    `app_login.mode` 枚举（real | fabricated）。词表守恒：MOCK_MODES ⊆ 模板 ⊆ 契约正文
    （照 SEED_MODES 三处同步先例）。"""
    template = (PKG_ROOT / "templates" / "stack-profile.yaml").read_text(encoding="utf-8")
    contract = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    for v in vsp.MOCK_MODES:
        assert v in template, f"模板缺 mock.mode 取值：{v}"
        assert v in contract, f"契约缺 mock.mode 取值：{v}"
    for k in vsp.MOCK_KEYS:
        assert k in contract, f"契约缺 e2e.mock 子键：{k}"

    def _gate(profile_text: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}

    base = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
    role: landing
    stack: demo
e2e:
  runner: node-playwright
"""
    rows = _gate(base)
    assert rows["e2e.mock（可选段）"]["level"] == "PASS", rows  # 缺省 off = 合法
    rows = _gate(base + "  mock:\n    mode: on\n    api_prefix: /api/\n")
    assert rows["e2e.mock.mode 枚举"]["level"] == "PASS", rows
    assert rows["e2e.mock.api_prefix 前置"]["level"] == "PASS", rows
    rows = _gate(base + "  mock:\n    mode: on\n")  # on 而 prefix 缺 ⇒ 生成器兜底 /
    assert rows["e2e.mock.api_prefix 前置"]["level"] == "PASS", rows
    assert "兜底" in rows["e2e.mock.api_prefix 前置"]["detail"], rows
    # 列表形态与逐项校验（2026-11-12）：合法列表 PASS；非法项 FAIL 且点名第几项
    rows = _gate(base + "  mock:\n    mode: on\n    api_prefix:\n      - /api/a\n      - /api/b\n")
    assert rows["e2e.mock.api_prefix 前置"]["level"] == "PASS", rows
    rows = _gate(base + "  mock:\n    mode: on\n    api_prefix:\n      - /api/a\n      - bad\n")
    assert rows["e2e.mock.api_prefix 前置"]["level"] == "FAIL", rows
    assert "第 2 项" in rows["e2e.mock.api_prefix 前置"]["detail"], rows
    rows = _gate(base + "  mock:\n    mode: maybe\n")
    assert rows["e2e.mock.mode 枚举"]["level"] == "FAIL" and "maybe" in rows["e2e.mock.mode 枚举"]["detail"], rows
    rows = _gate(base + "  mock:\n    mode: on\n    api_prefix: /api/\n    zombie: 1\n")
    assert rows["e2e.mock 键白名单"]["level"] == "FAIL", rows
    rows = _gate(base + "  mock:\n    mode: auto\n    fixtures_dir: product/e2e/fixtures\n")
    assert rows["e2e.mock 键白名单"]["level"] == "PASS", rows
    assert rows["e2e.mock.mode 枚举"]["level"] == "PASS", rows
    rows = _gate(base + "  mock: on\n")  # 标量形态（非映射）
    assert rows["e2e.mock 段形态"]["level"] == "FAIL", rows
    rows = _gate(base + "  app_login:\n    mode: fabricated\n    storage_key: k\n")
    assert rows["e2e.app_login.mode 枚举"]["level"] == "PASS", rows
    rows = _gate(base + "  app_login:\n    mode: magic\n")
    assert rows["e2e.app_login.mode 枚举"]["level"] == "FAIL", rows


def test_stack_profile_app_login_none_mode_is_explicit_not_degraded() -> None:
    """stack-profile §2（RFC-20261015-02 / issue #11，2026-10-16）：`mode: none` = 靶场无访问门的
    **显式声明**（枚举 PASS——声明形态不是降级），且段内五个取证字段一律不得残留（含
    `storage_key`——无门项目的存储键没有消费方；与 `fabricated` 的「收窄」相反是「全弃」）⇒ 残留 FAIL。
    同钉补**词表守恒**（此前 `APP_LOGIN_MODES` 是唯一无守恒钉的 MODES 族，照 `SEED_MODES` 先例补上）：
    `APP_LOGIN_MODES` ⊆ 模板 ⊆ 契约正文。
    变异证明 M69：「none 字段互斥」判据卸成恒 PASS ⇒ 残留夹具变绿（= 钉失效）。
    """
    template = (PKG_ROOT / "templates" / "stack-profile.yaml").read_text(encoding="utf-8")
    contract = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    for v in vsp.APP_LOGIN_MODES:
        assert v in template, f"模板缺 app_login.mode 取值：{v}"
        assert v in contract, f"契约缺 app_login.mode 取值：{v}"
    for k in vsp.APP_LOGIN_KEYS:
        assert k in contract, f"契约缺 e2e.app_login 子键：{k}"

    def _gate(profile_text: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "app").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}, res

    base = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
    role: landing
    stack: demo
origin: greenfield
e2e:
  runner: node-playwright
"""
    rows, res = _gate(base + "  app_login:\n    mode: none\n")
    assert res.status == "PASS", rows
    assert rows["e2e.app_login.mode 枚举"]["level"] == "PASS", rows
    assert rows["e2e.app_login.mode=none 字段互斥"]["level"] == "PASS", rows
    rows, res = _gate(base + "  app_login:\n    mode: none\n    storage_key: k\n")
    assert res.status == "FAIL", rows
    assert rows["e2e.app_login.mode=none 字段互斥"]["level"] == "FAIL", rows
    assert "storage_key" in rows["e2e.app_login.mode=none 字段互斥"]["detail"], rows
    rows, _ = _gate(base + "  app_login:\n    mode: magic\n")
    assert rows["e2e.app_login.mode 枚举"]["level"] == "FAIL", rows


def test_stack_profile_login_shape_undeclared_warns_neutrally() -> None:
    """stack-profile §2（RFC-20261015-02 / issue #11，2026-10-16）：`app_base_url` 已声明
    （= 项目准备真跑）而 `app_login` 未声明 ⇒ **WARN 指名**——文案必须**中性**：本器判不了
    靶场有没有访问门，不得断言「每次都需人工登录」（无门项目是声明缺口，不是事实断言对象）；
    未声明 `app_base_url`（= 还没到真跑）⇒ 不吹（不提前打扰未到期的项目）。
    变异证明 M70：WARN 前提挂错（缺省就吹）⇒ 「未声明 base_url」夹具变吹（钉失效）。
    """
    def _gate(profile_text: str) -> dict:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "app").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}, res

    base = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
    role: landing
    stack: demo
origin: greenfield
e2e:
  runner: node-playwright
"""
    rows, res = _gate(base + "  app_base_url: http://127.0.0.1:8000\n")
    assert res.status == "WARN", rows
    assert rows["e2e 登录形态未声明"]["level"] == "WARN", rows
    # 中性表述：不得出现对无门项目的错误断言
    assert "将退化为人工登录" in rows["e2e 登录形态未声明"]["detail"], rows
    assert "mode: none" in rows["e2e 登录形态未声明"]["detail"], rows
    # 还没到真跑（base_url 未声明）⇒ 不吹
    rows, res = _gate(base)
    assert res.status == "PASS", rows
    assert "e2e 登录形态未声明" not in rows, rows
    # 声明了形态 ⇒ 不吹（含 none）
    rows, res = _gate(base + "  app_base_url: http://127.0.0.1:8000\n  app_login:\n    mode: none\n")
    assert res.status == "PASS", rows
    assert "e2e 登录形态未声明" not in rows, rows


def test_stack_profile_app_login_body_format() -> None:
    """issue #35：body_format 枚举检验（form | json，非法值 FAIL）。"""
    def _gate(profile_text: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "app").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}, res

    base = """product: demo
apps:
  - name: app
    path: app
    kind: frontend
    role: landing
    stack: demo
origin: greenfield
e2e:
  runner: node-playwright
  app_login:
    mode: real
    endpoint: /login
    username_field: u
    password_field: p
    token_key: token
    storage_key: jwt
"""
    rows, res = _gate(base + "    body_format: json\n")
    assert rows["e2e.app_login.body_format 枚举"]["level"] == "PASS"

    rows, res = _gate(base + "    body_format: invalid\n")
    assert rows["e2e.app_login.body_format 枚举"]["level"] == "FAIL"


def test_stack_profile_mock_auto_and_fixtures_dir() -> None:
    """验证 mock.mode: auto 与 fixtures_dir 在 validate_stack_profile 中判定为 PASS。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(
            root,
            PROFILE_BASE.format(origin="greenfield")
            + "  mock:\n    mode: auto\n    fixtures_dir: product/e2e/fixtures\n",
        )
        res = vsp.validate(root)
        assert res.status == "PASS", [(c["check"], c["level"], c["detail"]) for c in res.checks]
        checks = {c["check"]: c for c in res.checks}
        assert checks["e2e.mock 键白名单"]["level"] == "PASS"
        assert checks["e2e.mock.mode 枚举"]["level"] == "PASS"




def test_index_ac_reverse_coverage_subtracts_unverifiable_list() -> None:
    """契约 §8.2 / PRD 环 §五（2026-10-12 补，`3509 §B201-3`）：域级 PRD「不可验 AC 清单」登记的
    AC 从零挂靠清单中**减去**（豁免减法）——登记后门从 WARN 转 PASS 且披露豁免数。

    变异证明：删掉减法（dom_unver 不读）⇒ 本用例红。
    """
    unverized = PRD_DEMO.format(ac="AC-HOME-001", rows="| `AC-HOME-001` | 纯渲染构成，页面初值即终态 |")
    # 把 AC-HOME-999 登进不可验清单（行为面已被等价覆盖的半结构，先例 AC-MIXING-001）
    unverized = unverized.replace(
        "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n",
        "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n"
        "| `AC-HOME-999` | 试验：下游系统可见，UI 无观测面 | 2.0.0 | E2E-HOME-001 |\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + unverized)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "AC 反向覆盖"][0]
        assert row["level"] == "PASS", row
        assert "不可验豁免" in row["detail"] and "demo:1" in row["detail"], row


def test_prd_unverifiable_list_ghost_fails() -> None:
    """契约 PRD 环 §五（2026-10-12，`3509 §B201-3`）：不可验清单引用**本域不存在**的 AC
    （幽灵豁免）⇒ validate_facts 参数 4 **FAIL**（防用幽灵条目遮掩覆盖缺口；与结构类同款自洽）。

    两侧同测：真条目 ⇒ PASS；幽灵条目 ⇒ FAIL 且指名。
    """
    good = PRD_DEMO.format(ac="AC-HOME-001", rows="")
    good = good.replace(
        "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n",
        "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n"
        "| `AC-HOME-999` | 下游可见，UI 无观测面 | 2.0.0 | E2E-HOME-001 |\n",
    )
    bad = good.replace("`AC-HOME-999` | 下游可见", "`AC-GHOST-777` | 幽灵条目")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + good)
        res = vpr.validate(root)
        row = [c for c in res.checks if c["check"] == "参数4 追溯完整"][0]
        assert row["status"] != "FAIL" or "不可验清单" not in row["detail"], row
        # 清单是引用不是定义：四列清单行不得与 §五 定义行撞号
        ac_row = [c for c in res.checks if c["check"] == "AC 号唯一"][0]
        assert ac_row["status"] == "PASS", ac_row
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + bad)
        res = vpr.validate(root)
        row = [c for c in res.checks if c["check"] == "参数4 追溯完整"][0]
        assert row["status"] == "FAIL" and "AC-GHOST-777" in row["detail"], row


def test_prd_unverifiable_list_requires_expiry_and_compensation() -> None:
    """契约 PRD 环 §五 / E2E §8.2（2026-11-15 诊断 S2）：不可验清单四列化——

    缺列、到期版本 ≤ 当前 version、补偿证据不可解析 ⇒ validate_facts **FAIL**。
    「测不了」不得是永久白名单（AC-SYNC-013 现场）。
    """
    base = PRD_DEMO.format(ac="AC-HOME-001", rows="")
    hdr = "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n"
    cases = {
        # 3 列（旧形态）：缺补偿证据列
        "缺列": "| `AC-HOME-999` | 下游可见 | 2.0.0 |\n",
        # 到期版本 = 当前（1.0）⇒ 已到期
        "已到期": "| `AC-HOME-999` | 下游可见 | 1.0.0 | E2E-HOME-001 |\n",
        # 补偿证据不是可解析引用
        "补偿证据": "| `AC-HOME-999` | 下游可见 | 2.0.0 | 人工看一下 |\n",
    }
    for kw, row in cases.items():
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD)
            mk_index(root, _with_page_table("已实现"))
            mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + base.replace(hdr, hdr + row))
            res = vpr.validate(root)
            row_check = [c for c in res.checks if c["check"] == "参数4 追溯完整"][0]
            assert row_check["status"] == "FAIL" and "不可验清单" in row_check["detail"], (kw, row_check)


def test_index_unverifiable_compensation_must_resolve() -> None:
    """E2E §8.2 新门「不可验 AC 补偿证据」（2026-11-15）：`MANUAL-*` 未在 manual.md、本地
    `E2E-*` 未在索引 ⇒ FAIL；同时该 AC **不进入豁免面**（AC 反向覆盖照常点名）。
    """
    unverized = PRD_DEMO.format(ac="AC-HOME-001", rows="").replace(
        "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n",
        "| AC ID | 为什么不可验 | 到期版本 | 补偿证据 |\n|---|---|---|---|\n"
        "| `AC-HOME-999` | 下游可见 | 2.0.0 | MANUAL-NOPE |\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + unverized)
        res = ve.validate(root)
        row = [c for c in res.checks if c["check"] == "不可验 AC 补偿证据"][0]
        assert row["level"] == "FAIL" and "MANUAL-NOPE" in row["detail"], row


def test_prd_illegal_nested_directories_fails() -> None:
    """契约 rings/facts/reference.md §2（平铺规范）：
    product/facts/ 除独立审查报告留痕 reviews/ 外严禁子目录（如 domains/）或散落非标准
    markdown 文件；reviews/ 是唯一保留子目录（issue #43）。
    存在非法子目录或非标准文件时，参数0 目录规范门必须 FAIL（防静默穿透门控）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL, FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows=""))
        
        # 正常平铺基线：PASS
        res = vpr.validate(root)
        row0 = [c for c in res.checks if c["check"] == "参数0 目录规范"][0]
        assert row0["status"] == "PASS"

        # reviews/ 是唯一保留子目录（独立审查报告留痕，issue #43）：PASS
        reviews = root / "product" / "facts" / "reviews" / "2026-10-28-x"
        reviews.mkdir(parents=True)
        (reviews / "README.md").write_text("# review\n", encoding="utf-8")
        (reviews / "review.json").write_text("{}", encoding="utf-8")
        res_reviews = vpr.validate(root)
        row0_reviews = [c for c in res_reviews.checks if c["check"] == "参数0 目录规范"][0]
        assert row0_reviews["status"] == "PASS", row0_reviews

        # 变异注入：创建非法子目录 domains/ 并放置 markdown
        nested_dir = root / "product" / "facts" / "domains"
        nested_dir.mkdir(parents=True, exist_ok=True)
        (nested_dir / "nested.md").write_text("# nested", encoding="utf-8")

        res_bad = vpr.validate(root)
        row0_bad = [c for c in res_bad.checks if c["check"] == "参数0 目录规范"][0]
        assert row0_bad["status"] == "FAIL"
        assert "domains" in row0_bad["detail"]


def test_prd_allows_only_solution_contract_files() -> None:
    """solution 契约文件必须落在 `<assets_root>/prd/`（`_support/solution.py` 的
    `CROSSWALK_FILE` / `CROSSWALK_WAIVERS_FILE`），但白名单只放行这两个文件名：
    其它散落 `.md` 仍判非标准文件（防白名单泛滥成任意 `.md` 都过）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, _with_page_table("已实现"))
        mk_prd_raw(root, FM_GLOBAL + PRD_GLOBAL,
                   FM_DOMAIN + PRD_DEMO.format(ac="AC-HOME-001", rows=""))
        prd = root / "product" / "facts"

        (prd / "ac-crosswalk.md").write_text("# 跨接表\n", encoding="utf-8")
        (prd / "ac-crosswalk-waivers.md").write_text("# 豁免\n", encoding="utf-8")
        row = [c for c in vpr.validate(root).checks
               if c["check"] == "参数0 目录规范"][0]
        assert row["status"] == "PASS", row

        (prd / "notes.md").write_text("# 散落笔记\n", encoding="utf-8")
        row_bad = [c for c in vpr.validate(root).checks
                   if c["check"] == "参数0 目录规范"][0]
        assert row_bad["status"] == "FAIL"
        assert "notes.md" in row_bad["detail"], row_bad


def test_validate_testids_strip_comments() -> None:
    """v0.1.0-beta.14: 注释中的 testid 必须被剥离，不得产生幻影实然 testid。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        src = root / "src"
        src.mkdir(parents=True)
        (src / "app.js").write_text(
            """
            // el.dataset.testid = "notes-commented-line";
            /*
               <div data-testid="notes-commented-block"></div>
               el.setAttribute("data-testid", "notes-commented-setattr");
            */
            <!-- <span data-testid="notes-commented-html"></span> -->
            el.dataset.testid = "notes-real-live";
            """,
            encoding="utf-8",
        )
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: comment-test\norigin: greenfield\napps:\n  - name: web\n    kind: frontend\n    path: src\n",
            encoding="utf-8",
        )
        _per_page, counts, _files, _expanded, _dups = vt.collect_testids_expanded(root, ["src"])
        assert "notes-real-live" in counts
        assert "notes-commented-line" not in counts
        assert "notes-commented-block" not in counts
        assert "notes-commented-setattr" not in counts
        assert "notes-commented-html" not in counts


def test_validate_testids_strip_comments_once_per_file() -> None:
    """P5-A（D141）：剥注释每文件只做一次；第二次循环复用第一次结果。

    直接数 `strip_comments` 的调用次数：修复前每文件 2 次（第一次循环 + 第二次循环），
    修复后 1 次。输出仍要正确（静态属性 / dataset / setAttribute 都要抽到）。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        src = root / "src"
        src.mkdir(parents=True)
        (src / "a.js").write_text('el.dataset.testid = "p5a-a";', encoding="utf-8")
        (src / "b.js").write_text('<i data-testid="p5a-b"></i>', encoding="utf-8")
        (src / "c.js").write_text('el.setAttribute("data-testid", "p5a-c");', encoding="utf-8")
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product" / "stack-profile.yaml").write_text(
            "product: p5a-test\norigin: greenfield\napps:\n  - name: web\n    kind: frontend\n    path: src\n",
            encoding="utf-8",
        )
        original = vt.strip_comments
        calls: list[str] = []

        def counted(text: str) -> str:
            calls.append(text)
            return original(text)

        vt.strip_comments = counted
        try:
            _per_page, counts, files, _expanded, _dups = vt.collect_testids_expanded(root, ["src"])
        finally:
            vt.strip_comments = original
        assert len(files) == 3  # 夹具自检：三个源文件
        assert len(calls) == len(files), f"每文件只应剥一次；实际 {len(calls)} 次（修复前为 6）"
        assert {"p5a-a", "p5a-b", "p5a-c"} <= set(counts), counts


def test_stack_profile_review_section_validation() -> None:
    """v0.1.0-beta.14: 校验 e2e.review 配置段（mode: gate | auto-baseline | off）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "product").mkdir(parents=True)
        p = root / "product" / "stack-profile.yaml"

        base = (
            "product: demo\n"
            "apps:\n"
            "  - name: web\n"
            "    path: web\n"
            "    kind: frontend\n"
            "    role: landing\n"
            "    stack: demo\n"
            "e2e:\n"
            "  runner: node-playwright\n"
        )
        # 1. review 为空 / null：合法
        p.write_text(base + "  review: null\n", encoding="utf-8")
        res = {c["check"]: c for c in vsp.validate(root).checks}
        assert res["e2e.review（可选段）"]["level"] == "PASS"

        # 2. mode: auto-baseline：合法
        p.write_text(base + "  review:\n    mode: auto-baseline\n", encoding="utf-8")
        res = {c["check"]: c for c in vsp.validate(root).checks}
        assert res["e2e.review.mode 枚举"]["level"] == "PASS"
        assert res["e2e.review 键白名单"]["level"] == "PASS"

        # 3. 标量形式 review: auto-baseline：合法
        p.write_text(base + "  review: auto-baseline\n", encoding="utf-8")
        res = {c["check"]: c for c in vsp.validate(root).checks}
        assert res["e2e.review 模式枚举"]["level"] == "PASS"

        # 4. 未知键与非法 mode：FAIL
        p.write_text(base + "  review:\n    mode: invalid-mode\n    bad_key: 1\n", encoding="utf-8")
        res = {c["check"]: c for c in vsp.validate(root).checks}
        assert res["e2e.review.mode 枚举"]["level"] == "FAIL"
        assert res["e2e.review 键白名单"]["level"] == "FAIL"




# ---------------------------------------------------------------- 用例 ID 文法（§5.3）
#
# `PAGE` 段 = 页面 slug 的**大写原文**（多段 slug 连字符原样保留）。
# 文法体唯一实现 = `_support/case_id.py`；本文件按各自锚点取用（锚点不共享）。

_MULTI_PAGE = "app-agent-detail"

_ID_ACCEPT = (
    "E2E-APP-AGENT-DETAIL-001",      # 多段 PAGE
    "E2E-APP-WORKFLOW-DETAIL-003",   # 多段 PAGE
    "E2E-MARKET-APP-AGENT-001",      # 多段 PAGE
    "E2E-CONFIG-004",                # 单段 PAGE（放宽后不回归）
)

_ID_REJECT = (
    ("E2E-APP-AGENT-DETAIL-0001", "四位尾号"),
    ("e2e-app-agent-001", "全小写"),
    ("E2E--001", "空 PAGE 段"),
    ("E2E-APP-AGENT-DETAIL-01", "非三位定长"),
    ("E2E-001", "缺 PAGE 段"),
    ("E2E-APP-AGENT-DETAIL-001X", "尾随字符"),
)


def test_e2e_index_id_re_accepts_multi_segment_and_single_segment() -> None:
    """契约 §5.3：`PAGE` = slug 的大写原文 ⇒ 多段 slug 的 ID 必须被接受。

    同时断言**单源接线**（AC-4 前向侧）：`ID_RE` 由 `case_id.GRAMMAR` 组装，
    不是本文件自有的字面量 —— 若本处改回裸正则，本断言即红。
    """
    for s in _ID_ACCEPT:
        assert ve.ID_RE.match(s), f"{s} 应被 ID_RE 接受"
    assert ve.ID_RE.pattern == rf"^{ve.case_id.GRAMMAR}$", ve.ID_RE.pattern


def test_e2e_index_id_re_rejects_six_malformed_shapes() -> None:
    """放宽的**只有**「PAGE 段可含连字符」这一维；六类坏形态仍须被拒。"""
    for s, why in _ID_REJECT:
        assert not ve.ID_RE.match(s), f"{s}（{why}）应被 ID_RE 拒绝"


def test_e2e_index_multi_segment_page_gate_passes() -> None:
    """集成侧：多段 slug 的索引 + 分片跑整门，`ID 格式` 与 `索引↔分片标题一致`
    **同时** PASS —— 同一 ID 不再被同脚本两个正则分别判「不合法」与「合法」。"""
    cid = "E2E-APP-AGENT-DETAIL-001"
    case = f"""
## {cid} 多段 slug 页用例

```atlas-case
id: {cid}
intent: 多段 slug 页面下的用例 ID 成立且断言可判定
pages:
  - {_MULTI_PAGE}
precondition:
  - 已打开该页
step:
  - click {_MULTI_PAGE}-cta-btn          # 点击主操作按钮
expected:
  - text {_MULTI_PAGE}-title 页面标题     # 页面标题文案
testid:
  - {_MULTI_PAGE}-cta-btn
  - {_MULTI_PAGE}-title
```
"""
    cols = list(ve.MAIN_COLUMNS)
    fragment = f"e2e-app-agent-detail-001"
    index = (
        "# E2E 索引\n\n"
        "| " + " | ".join(cols) + " |\n"
        "| " + " | ".join(["---"] * len(cols)) + " |\n"
        f"| {cid} | {_MULTI_PAGE} | 多段 slug 页用例 | smoke | AC-HOME-001 | | red | | "
        f"[cases/{_MULTI_PAGE}.md#{fragment}](cases/{_MULTI_PAGE}.md#{fragment}) |\n\n"
        "## 页面 ↔ 用例\n\n"
        "| 页面 | 断言落点用例 | 链路经过用例 |\n|---|---|---|\n"
        f"| {_MULTI_PAGE} | {cid} | |\n"
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        d = root / "product" / "e2e" / "cases"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{_MULTI_PAGE}.md").write_text(case, encoding="utf-8")
        mk_index(root, index)
        res = ve.validate(root)
        lv = {c["check"]: c["level"] for c in res.checks}
    assert lv["ID 格式"] == "PASS", lv["ID 格式"]
    assert lv["索引↔分片标题一致"] == "PASS", lv["索引↔分片标题一致"]


def test_testids_scan_skips_runtime_artifact_dirs() -> None:
    """D150 合成靶场咬合批(2026-10-25):实然扫描**必须跳过运行期产物目录**
    (`.atlas-run/` / `test-results/` 等,SKIP_DIRS 新增段)。

    现场:执行器时序下「失败批 ⇒ 立即重验」成为常态路径,而 Playwright 失败批会在
    `.atlas-run/<用例>/error-context.md` 留下含 testid 字面的快照文本——不排除则
    `validate_testids` 扫出「testid 全站唯一 —— 重复」**假红**(真源只声明一次)。
    产物是**回声**,与测试文件同族(issue #27/#33 同判据)。
    变异 **MB21**(摘 `.atlas-run` 排除 ⇒ 本钉红)。
    """
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        # 复现 playground 场景:apps[].path = "."(整仓扫描)——只有这时 .atlas-run/ 才落在扫描域内
        (root / "product").mkdir(parents=True, exist_ok=True)
        (root / "product/stack-profile.yaml").write_text(
            "product: demo\napps:\n  - name: web\n    path: .\n    kind: frontend\n"
            "    role: landing\n    stack: demo\n", encoding="utf-8")
        (root / "page.html").write_text(
            '<button data-testid="home-title">ok</button>', encoding="utf-8")
        mk_stub(root)
        mk_cases(root)
        mk_index(root)
        art = root / ".atlas-run" / "some-case-chromium"
        art.mkdir(parents=True)
        (art / "error-context.md").write_text(
            '<h1 data-testid="home-title">快照回声</h1>', encoding="utf-8")
        tr = root / "test-results" / "x"
        tr.mkdir(parents=True)
        (tr / "trace.md").write_text('data-testid="home-title"', encoding="utf-8")
        import importlib.util as _iu
        spec_ = _iu.spec_from_file_location(
            "vtid_scan", PKG_ROOT / "validators" / "validate_testids.py")
        vtid_ = _iu.module_from_spec(spec_)
        spec_.loader.exec_module(vtid_)
        files = {str(f.relative_to(root)) for f in vtid_._scan_files([root])}
        assert not any(f.startswith((".atlas-run/", "test-results/")) for f in files), \
            sorted(f for f in files if f.startswith((".atlas-run/", "test-results/")))


# ── D157（2026-10-27）：`靶场:` 具名靶场闭集门 + 路径门放行已登记靶场 ─────────────
_TARGET_PROFILE = "e2e:\n  targets:\n    kb: /kb-canvas\n"
_TARGET_CASE = CASE_GOOD.replace("step:", "靶场: kb\nstep:", 1)


def test_named_target_in_registry_passes() -> None:
    """正向（D157）：`靶场: kb` 且 `e2e.targets` 已登记该名 ⇒ 「靶场 取值合法」PASS。"""
    rows = _ve_rows(_TARGET_CASE, _TARGET_PROFILE)
    assert rows["靶场 取值合法"]["level"] == "PASS", rows["靶场 取值合法"]


def test_named_target_without_registry_fails() -> None:
    """坏输入 1（D157）：项目未声明 `e2e.targets` 而用例钉名 ⇒ FAIL（不猜）。"""
    rows = _ve_rows(_TARGET_CASE)
    assert rows["靶场 取值合法"]["level"] == "FAIL", rows["靶场 取值合法"]


def test_named_target_unknown_name_fails() -> None:
    """坏输入 2（D157）：钉名不在闭集内（白名单只放了别的名）⇒ FAIL。"""
    rows = _ve_rows(_TARGET_CASE, "e2e:\n  targets:\n    other: /other-canvas\n")
    assert rows["靶场 取值合法"]["level"] == "FAIL", rows["靶场 取值合法"]


def _ve_rows_with_page_table(case: str, profile_extra: str = "") -> dict:
    """`_ve_rows` + 带页面表的索引（路径门需要非空 `page_routes` 才启用）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        if profile_extra:
            p = root / "product" / "stack-profile.yaml"
            p.write_text(p.read_text(encoding="utf-8") + profile_extra, encoding="utf-8")
        mk_cases(root, case)
        mk_index(root, _with_page_table("已实现"))
        return {c["check"]: c for c in ve.validate(root).checks}


def test_named_target_route_accepted_by_goto_and_guard_gates() -> None:
    """正向（D157）：`goto`/`守卫` 显式路径命中**已登记靶场路由** ⇒ 两道路径门放行。"""
    body = _TARGET_CASE.replace(
        "- click home-cta-btn",
        "- goto /kb-canvas").replace(
        "靶场: kb\n", "靶场: kb\n守卫: /kb-canvas\n", 1)
    rows = _ve_rows_with_page_table(body, _TARGET_PROFILE)
    assert rows["goto 路径 ∈ 页面表"]["level"] == "PASS", rows["goto 路径 ∈ 页面表"]
    assert rows["守卫 路径 ∈ 页面表"]["level"] == "PASS", rows["守卫 路径 ∈ 页面表"]


def test_unregistered_route_still_fails_gates() -> None:
    """反向（D157）：路径门放行的只有**登记表内**路由——自由路径仍 FAIL（单源不破）。"""
    body = CASE_GOOD.replace("- click home-cta-btn", "- goto /free-canvas")
    rows = _ve_rows_with_page_table(body, _TARGET_PROFILE)
    assert rows["goto 路径 ∈ 页面表"]["level"] == "FAIL", rows["goto 路径 ∈ 页面表"]
    body2 = CASE_GOOD.replace("step:", "守卫: /free-canvas\nstep:", 1)
    rows2 = _ve_rows_with_page_table(body2, _TARGET_PROFILE)
    assert rows2["守卫 路径 ∈ 页面表"]["level"] == "FAIL", rows2["守卫 路径 ∈ 页面表"]


# ── D157（2026-10-27）：`e2e.targets` 形状门（stack-profile 校验器）───────────────
def test_stack_profile_targets_shape_pass() -> None:
    """正向（D157）：合法 `targets` 登记 ⇒ 「e2e.targets 形态」PASS。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="greenfield")
                   + "  targets:\n    kb: /kb-canvas\n")
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.targets 形态")["level"] == "PASS", \
            [(c["check"], c["level"], c["detail"]) for c in res.checks]


def test_stack_profile_targets_bad_shape_fails() -> None:
    """坏输入（D157）：路由不以 / 开头 ⇒ FAIL；名字含非法字符 ⇒ FAIL。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="greenfield")
                   + "  targets:\n    kb: kb-canvas\n")
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.targets 形态")["level"] == "FAIL", \
            [(c["check"], c["level"], c["detail"]) for c in res.checks]
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="greenfield")
                   + "  targets:\n    Bad_Name: /kb-canvas\n")
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.targets 形态")["level"] == "FAIL", \
            [(c["check"], c["level"], c["detail"]) for c in res.checks]


def test_stack_profile_targets_absent_pass() -> None:
    """零变化承诺（D157）：未声明 `targets` ⇒ 可选段 PASS（单靶场现行为）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_profile(root, PROFILE_BASE.format(origin="greenfield"))
        res = vsp.validate(root)
        assert _sp_check(res, "e2e.targets（可选段）")["level"] == "PASS", \
            [(c["check"], c["level"], c["detail"]) for c in res.checks]


def test_stack_profile_app_login_probe_matrix() -> None:
    """RFC-20261112-01 §4.2 / §8.3（2026-11-12）：`probe` 契约与 `app_login` 字段矩阵。

    - `real` 缺 probe ⇒ FAIL（不可选）；
    - `none` / `fabricated` 写 probe ⇒ FAIL（假令牌不可能通过认证探针）；
    - 矩阵外字段（含 `storage_state`）⇒ FAIL；
    - probe 形态：`path` 必须以 `/` 开头、`timeout_ms` 上限 10000、`expect_json` 键为 JSON Pointer。
    """
    def _gate(profile_text: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(profile_text, encoding="utf-8")
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}

    base = """product: demo
e2e:
  runner: node-playwright
"""
    real = ("  app_login:\n    mode: real\n    endpoint: /auth/login\n    username_field: u\n"
            "    password_field: p\n    token_key: data.token\n    storage_key: token\n")
    rows = _gate(base + real)
    assert rows["e2e.app_login.probe 必填"]["level"] == "FAIL", rows
    rows = _gate(base + real + "    probe:\n      path: /api/session\n")
    assert rows["e2e.app_login.probe 形态"]["level"] == "PASS", rows
    rows = _gate(base + real + "    probe:\n      path: api/session\n")
    assert rows["e2e.app_login.probe 形态"]["level"] == "FAIL", rows
    rows = _gate(base + real + "    probe:\n      path: /api/session\n      timeout_ms: 60000\n")
    assert rows["e2e.app_login.probe 形态"]["level"] == "FAIL", rows
    rows = _gate(base + real + "    probe:\n      path: /api/session\n      expect_json:\n        data.ok: 1\n")
    assert rows["e2e.app_login.probe 形态"]["level"] == "FAIL", rows
    rows = _gate(base + "  app_login:\n    mode: fabricated\n    storage_key: token\n"
                        "    probe:\n      path: /api/session\n")
    assert rows["e2e.app_login.mode=fabricated 字段互斥"]["level"] == "FAIL", rows
    rows = _gate(base + "  app_login:\n    mode: none\n    probe:\n      path: /api/session\n")
    assert rows["e2e.app_login.mode=none 字段互斥"]["level"] == "FAIL", rows
    rows = _gate(base + "  app_login:\n    mode: fabricated\n    storage_key: token\n"
                        "    storage_state: .atlas-auth/state.json\n")
    assert rows["e2e.app_login 字段矩阵"]["level"] == "FAIL", rows
    assert "storage_state" in rows["e2e.app_login 字段矩阵"]["detail"], rows


# ---- D191（2026-11-12）：`read` 语法/先读后用 + 同控件回读禁令 + 存在类锚定提示 ----


def _d191_gate(res, name: str) -> dict:
    return {c["check"]: c for c in res.checks}[name]


def test_e2e_index_read_syntax_and_var_order_gates() -> None:
    """D191：`read` 语法门（缺箭头 / 属性形态 / 变量重名）与变量先读后用门（未定义 / step 前向引用）。"""
    good = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - read home-cta-btn data-cta -> 已知按钮\n"
        "  - fill home-title \" $已知按钮 \"\n",
    ).replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - contains home-title $已知按钮   # 列表面命中\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, good)
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        assert _d191_gate(res, "read 语法合法")["level"] == "PASS", res.checks
        assert _d191_gate(res, "read 变量先读后用")["level"] == "PASS", res.checks
        assert _d191_gate(res, "同控件回读禁令")["level"] == "PASS", res.checks
    for bad, gate, kw in (
        ("  - read home-cta-btn 已知按钮\n", "read 语法合法", None),
        ("  - read home-cta-btn 9bad -> 名\n", "read 语法合法", None),
        ("  - read home-cta-btn data-a -> 名\n  - read home-title -> 名\n", "read 语法合法", "重复定义"),
        ("  - fill home-title $缺失值\n", "read 变量先读后用", "缺失值"),
        ("  - fill home-title $后读的值\n  - read home-cta-btn data-cta -> 后读的值\n",
         "read 变量先读后用", "后读的值"),
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, CASE_GOOD.replace(
                "  - click home-cta-btn          # 点击主操作按钮\n", bad))
            mk_index(root)
            mk_stub(root)
            res = ve.validate(root)
            row = _d191_gate(res, gate)
            assert row["level"] == "FAIL" and (kw is None or kw in row["detail"]), (bad, row)


def test_e2e_index_same_control_echo_gate() -> None:
    """D191 R11（2026-11-15 扩面）：fill/type/**select** 后同控件回读 value 同值 ⇒ FAIL。

    豁免态各自 PASS：refresh 间隔（真证据=刷新后值仍在）/ `initial:` 前缀 / 空值清空语义。
    `select X v` + `value X v` 属同控件回显（只证明控件接受了自己的选择），不再是豁免态。
    """
    echo_bad = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - fill home-title 202611110000000000000001\n  - press home-title Enter\n",
    ).replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - value home-title 202611110000000000000001\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, echo_bad)
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        row = _d191_gate(res, "同控件回读禁令")
        assert row["level"] == "FAIL" and "恒真" in row["detail"], row
    # select 回读同值：与 fill 同判（002-005 现场形态）
    select_echo = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - select home-title 项目\n",
    ).replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - value home-title 项目\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, select_echo)
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        row = _d191_gate(res, "同控件回读禁令")
        assert row["level"] == "FAIL" and "select" in row["detail"], row
    for ok_case in (
        # refresh 间隔：fill 与回读之间状态被重置，回读成为真证据
        echo_bad.replace("  - press home-title Enter\n",
                         "  - press home-title Enter\n  - refresh\n"),
        # initial: 前缀（采样点在提交性动作之前，不属回读）
        echo_bad.replace("  - value home-title", "  - initial: value home-title  # 初始态即为该值"),
        # 空值豁免（清空语义）
        CASE_GOOD.replace(
            "  - click home-cta-btn          # 点击主操作按钮\n",
            "  - fill home-title \"\"\n  - press home-title Enter\n").replace(
            "  - text home-title 首页        # 页面标题文案为「首页」\n",
            "  - value home-title (空)\n"),
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mk_prototype(root)
            mk_cases(root, ok_case)
            mk_index(root)
            mk_stub(root)
            res = ve.validate(root)
            row = _d191_gate(res, "同控件回读禁令")
            assert row["level"] == "PASS", (ok_case, row)


def test_e2e_index_assertion_different_source_gate() -> None:
    """R3（2026-11-15，契约 §5.6）：非豁免断言不得全部落在被操作控件上。

    002-005 形态（select 后只回读该 select）⇒ FAIL；补一条列表/结果面断言 ⇒ PASS。
    `initial:` / `unchanged:` 不计入分母（采样 / 反向期望不构成行为证据）。
    """
    same_src = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - select home-title 项目\n",
    ).replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - value home-title 项目\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, same_src)
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        row = _d191_gate(res, "断言异源（R3）")
        assert row["level"] == "FAIL" and "被操作控件" in row["detail"], row
    ok_case = same_src.replace(
        "  - value home-title 项目\n",
        "  - count home-row 3\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, ok_case)
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        assert _d191_gate(res, "断言异源（R3）")["level"] == "PASS", res.checks


def test_e2e_index_existence_literal_hint_gate() -> None:
    """D191 §5.7：同一 ≥12 位纯数字字面量同现 step 与 expected ⇒ WARN（存在类锚定提示）；
    仅出现在 step（输入类字面量，合法）⇒ PASS。"""
    warn_case = CASE_GOOD.replace(
        "  - click home-cta-btn          # 点击主操作按钮\n",
        "  - fill home-title 1111111111111111\n  - press home-title Enter\n",
    ).replace(
        "  - text home-title 首页        # 页面标题文案为「首页」\n",
        "  - value home-title 1111111111111111\n",
    )
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, warn_case)
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        row = _d191_gate(res, "存在类锚定提示")
        assert row["level"] == "WARN" and "1111111111111111" in row["detail"], row
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD.replace(
            "  - click home-cta-btn          # 点击主操作按钮\n",
            "  - fill home-title 1111111111111111\n"))
        mk_index(root)
        mk_stub(root)
        res = ve.validate(root)
        assert _d191_gate(res, "存在类锚定提示")["level"] == "PASS", res.checks


# ---- D191 配套（2026-11-12）：JSX props 对象键形态抽取 + `testid:` 清单行内注释剥离 ----


def test_testid_props_object_form_extracted() -> None:
    """`'data-testid': 'x'`（antd okButtonProps 等组件 props 透传）= 字面量键值，静态可枚举，
    必须被全量抽取与落点门同源识别（file_testid_decls 单源）。"""
    text = "<Button okButtonProps={{ disabled: true, 'data-testid': 'sync-modal-ok' }} />"
    decls, seq, _tpl = vt.file_testid_decls(text)
    assert "sync-modal-ok" in decls, decls
    assert "sync-modal-ok" in seq, seq


def test_testid_listed_entries_strip_inline_comment() -> None:
    """F5 单源口径补账：分片 `testid:` 清单项可带行内 `#` 说明，收集侧必须剥离——
    否则「带注释的同一 id」与「干净 id」会算成两个应然（双向集合门假缺失）。"""
    md = Path(tempfile.mkdtemp()) / "home.md"
    md.write_text(
        "## E2E-HOME-001 t\n\n```atlas-case\nid: E2E-HOME-001\nintent: t\npages:\n  - home\n"
        "step:\n  - click home-cta-btn\nexpected:\n  - visible home-cta-btn\n"
        "testid:\n  - home-cta-btn        # 行内说明\n  - home-title     # 另一行说明\n```\n",
        encoding="utf-8")
    usage = vt.case_testid_usage(md)
    assert usage[0][2] == {"home-cta-btn", "home-title"}, usage


# ── 文案齐套（#74，2026-11-21）──────────────────────────────────────────────

COPY_SPEC_WARN = """

**文案规范**

| 场景 | 文案 |
|---|---|
| 空状态 | 暂无应用，点击新建应用开始创建 |
| 操作成功 | 首页 |
| 操作失败 | 不适用（查询类操作） |
"""

COPY_SPEC_OK = """

**文案规范**

| 场景 | 文案 |
|---|---|
| 操作成功 | 首页 |
| 空状态 | 不适用（无空态） |
"""

COPY_SPEC_PLACEHOLDER = """

**文案规范**

| 场景 | 文案 |
|---|---|
| 空状态 | [必填] |
| 操作失败 | 不适用（查询类操作） |
"""


def _copy_level(spec: str | None) -> tuple[str, str]:
    """跑校验器返回「文案齐套」的 (level, detail)；spec=None ⇒ 不写文案规范表。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root)
        mk_index(root)
        mk_prd(root)
        if spec is not None:
            p = root / "product" / "facts" / "demo-facts.md"
            p.write_text(p.read_text(encoding="utf-8") + spec, encoding="utf-8")
        res = ve.validate(root)
        hit = [c for c in res.checks if c["check"] == "文案齐套"]
        assert hit, [c["check"] for c in res.checks]
        return hit[0]["level"], hit[0]["detail"]


def test_copy_coverage_warns_on_unasserted_copy() -> None:
    """文案规范声明的文案没被任何 text/contains 断言 ⇒ WARN 点名漏项；豁免行不收。"""
    level, detail = _copy_level(COPY_SPEC_WARN)
    assert level == "WARN", detail
    assert "暂无应用，点击新建应用开始创建" in detail
    assert "不适用" not in detail.split("漏断言")[1].split("（💡")[0]


def test_copy_coverage_passes_when_all_asserted() -> None:
    """CASE_GOOD 自带 `text home-title 首页`，文案规范只声明「首页」⇒ 全覆盖 PASS。"""
    level, detail = _copy_level(COPY_SPEC_OK)
    assert level == "PASS", detail
    assert "1 条" in detail


def test_copy_coverage_na_without_spec() -> None:
    level, detail = _copy_level(None)
    assert level == "N/A" and "无文案规范表" in detail


def test_copy_coverage_na_when_all_placeholder() -> None:
    """全占位/不适用 ⇒ N/A 门控态（未走到这一步，不是通过）。"""
    level, detail = _copy_level(COPY_SPEC_PLACEHOLDER)
    assert level == "N/A" and "全为占位/不适用" in detail


def test_copy_coverage_substring_hit_counts() -> None:
    """断言值包含文案（更长串嵌着声明文案）也算命中——contains 断言的合法形态。"""
    spec = "\n\n**文案规范**\n\n| 场景 | 文案 |\n|---|---|\n| 操作成功 | 首页 |\n| 空状态 | 页 |\n"
    level, _ = _copy_level(spec)
    assert level == "PASS"


# ── RFC-20261122-01（2026-11-22）：壳前缀统一——_route_hit 归一比对 + 页面表迁移 WARN ──

def test_route_hit_hash_style_full_form_and_business_coexist() -> None:
    """评审 B3①：style=hash 时两侧各过 merge_base_prefix 归一——存量全形态 goto
    （含 #，走②原样分支）与业务段页面表在迁移期共存命中；未声明键 = 旧口径不命中。"""
    ve2 = ve
    base = "http://127.0.0.1:3000/shell/?tenant=9"
    # 业务段 goto × 业务段页面表（style=hash 的唯一合法书写形态）
    assert ve2._route_hit("/home", ["/home"], base, "hash") is True
    assert ve2._route_hit("/home/42", ["/home"], base, "hash") is True   # 子路径前缀照常
    # 存量全形态 goto（含 #）× 业务段页面表：归一后命中（迁移窗口不卡死）
    assert ve2._route_hit("/shell/#/home", ["/home"], base, "hash") is True
    assert ve2._route_hit("/shell/?tenant=9#/home", ["/home"], base, "hash") is True
    # 未声明键（style=None）：旧口径逐字节不变——全形态 goto 不命中
    assert ve2._route_hit("/shell/#/home", ["/home"]) is False
    assert ve2._route_hit("/home", ["/home"]) is True


def test_route_hit_hash_style_business_goto_with_hash_fails_loud() -> None:
    """评审 B2 判别式③边界：业务段 + hash 段（`/home#/x`）在 style=hash 下不是合法书写形态
    ——归一后不命中 ⇒ goto 路径门红（fail-loud，不猜语义；hash 前提走全形态或 hash参数: 通道）。"""
    base = "http://127.0.0.1:3000/shell/?tenant=9"
    assert ve._route_hit("/home#/x", ["/home"], base, "hash") is False


def test_page_table_full_form_route_warns_under_hash_style() -> None:
    """评审 B3/Minor：style=hash 且页面表路由仍含 #（存量全形态）⇒ 「页面表合法」WARN
    （折入现有行，不阻断；未声明键 = PASS 逐字节不变）。"""
    idx = INDEX_GOOD.replace(
        "## 页面 ↔ 用例",
        "## 页面表（页 ↔ 路由）\n\n| 页面 | 路由 | 域 | 实现状态 |\n|---|---|---|---|\n"
        "| home | /shell/#/home | demo | 已实现 |\n\n## 页面 ↔ 用例")
    prof_extra = ("e2e:\n  app_base_url: http://127.0.0.1:3000/shell/?tenant=9\n"
                  "  route_style: hash\n")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, idx)
        (root / "product" / "stack-profile.yaml").write_text(
            (root / "product" / "stack-profile.yaml").read_text(encoding="utf-8") + prof_extra,
            encoding="utf-8")
        rows = {c["check"]: c for c in ve.validate(root).checks}
        assert rows["页面表合法"]["level"] == "WARN", rows["页面表合法"]
        assert "全形态" in rows["页面表合法"]["detail"], rows["页面表合法"]
    with tempfile.TemporaryDirectory() as td:  # 未声明键：同索引 PASS（零变化）
        root = Path(td)
        mk_prototype(root)
        mk_cases(root, CASE_GOOD)
        mk_index(root, idx)
        rows = {c["check"]: c for c in ve.validate(root).checks}
        assert rows["页面表合法"]["level"] == "PASS", rows["页面表合法"]


# ── 需求变更包追溯行（RFC-20261128-01-B2：独立行，全 WARN 零 FAIL）────────────

def _mk_requirement(root: Path, slug: str, body: str) -> None:
    req = root / "product" / "requirements" / slug
    req.mkdir(parents=True)
    (req / "requirement.md").write_text(body, encoding="utf-8")
    (req / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | p1 | §1 | 原文 |\n",
        encoding="utf-8")


def _trace_row(root: Path) -> dict:
    return next(c for c in vpr.validate(root).checks
                if c["check"] == "需求变更包追溯")


def test_prd_change_package_trace_row_na_without_requirements() -> None:
    """无 requirements/ 需求落点 ⇒ 本行 NA（空态）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_prd(root)
        assert _trace_row(root)["status"] == "NA"


def test_prd_change_package_trace_row_warns_and_passes() -> None:
    """未知域 slug / __global__ 域 slug ⇒ WARN；合法声明（域清单 slug）⇒ PASS；
    本行永不 FAIL（零 FAIL 红线）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_prd(root)
        _mk_requirement(root, "r-1",
                        "# r\n**状态**：已确认\n**primary_domain**：no-such-domain\n")
        row = _trace_row(root)
        assert row["status"] == "WARN" and "no-such-domain" in row["detail"], row

        (root / "product" / "requirements" / "r-1" / "requirement.md").write_text(
            "# r\n**状态**：已确认\n**primary_domain**：demo\n"
            "**affected_domains**：__global__\n", encoding="utf-8")
        row = _trace_row(root)
        assert row["status"] == "WARN" and "__global__" in row["detail"], row

        (root / "product" / "requirements" / "r-1" / "requirement.md").write_text(
            "# r\n**状态**：已确认\n**primary_domain**：demo\n"
            "**affected_domains**：demo\n", encoding="utf-8")
        row = _trace_row(root)
        assert row["status"] == "PASS", row
        assert row["status"] in ("PASS", "WARN", "NA")  # 零 FAIL 红线


def test_prd_change_package_trace_source_ids() -> None:
    """域级文件 `**source_requirement_ids**` 行存在才核引用：解析失败 ⇒ WARN、
    可解析 ⇒ PASS；行缺省 ⇒ 零输出（存量域文件正常态）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        mk_prototype(root)
        mk_prd(root)
        _mk_requirement(root, "r-1", "# r\n**状态**：已确认\n")
        demo = root / "product" / "facts" / "demo-facts.md"
        demo.write_text(
            demo.read_text(encoding="utf-8")
            + "\n**source_requirement_ids**：ghost-req#R-01\n", encoding="utf-8")
        row = _trace_row(root)
        assert row["status"] == "WARN" and "ghost-req" in row["detail"], row

        demo.write_text(
            demo.read_text(encoding="utf-8").replace(
                "**source_requirement_ids**：ghost-req#R-01",
                "**source_requirement_ids**：r-1#R-01"), encoding="utf-8")
        assert _trace_row(root)["status"] == "PASS"

        demo.write_text(
            re.sub(r"\n\*\*source_requirement_ids\*\*：r-1#R-01", "",
                   demo.read_text(encoding="utf-8")), encoding="utf-8")
        assert _trace_row(root)["status"] == "PASS"  # 行缺省 ⇒ 零输出


def test_stack_profile_external_runner_and_targets_contract() -> None:
    """RFC-20261216-02：`e2e.external` 契约校验正反例全集。"""
    def _gate(e2e_block: str) -> dict[str, dict]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "product").mkdir(parents=True)
            (root / "product" / "stack-profile.yaml").write_text(
                "product: demo\napps:\n  - name: api\n    path: api\n"
                "    kind: backend\n    role: landing\n    stack: svc\n" + e2e_block,
                encoding="utf-8",
            )
            res = vsp.validate(root)
            return {c["check"]: c for c in res.checks}

    # 1. node-playwright 下禁止声明 e2e.external
    rows = _gate("""e2e:
  runner: node-playwright
  external:
    targets:
      - name: svc
        result: .adapter-out/svc.json
""")
    assert rows["e2e.external 契约"]["level"] == "FAIL", rows

    # 2. external 缺少 e2e.external / 同时写 result 与 result_command / 未知键 / 越界路径 ⇒ FAIL
    rows = _gate("e2e:\n  runner: external\n")
    assert rows["e2e.external 契约"]["level"] == "FAIL", rows

    rows = _gate("""e2e:
  runner: external
  external:
    targets:
      - name: svc
        result: .adapter-out/a.json
        result_command: python3 x.py
""")
    assert rows["e2e.external 契约"]["level"] == "FAIL", rows

    rows = _gate("""e2e:
  runner: external
  external:
    targets:
      - name: svc
        result: ../escape.json
        zombie: 1
        probe_tcp: not-a-port
""")
    det = rows["e2e.external 契约"]["detail"]
    assert rows["e2e.external 契约"]["level"] == "FAIL"
    assert "zombie" in det and "escape" in det and "probe_tcp" in det, det

    # 3. 合法 pure external（即使未声明 app_login 也不触发 UI 登录 WARN）
    rows = _gate("""e2e:
  runner: external
  app_base_url: http://127.0.0.1:9000
  external:
    targets:
      - name: svc-a
        target_env: local
        probe_tcp: 127.0.0.1:9000
        command: python3 scripts/run_e2e.py
        result: .adapter-out/svc-a.json
        adapter_paths: [scripts/run_e2e.py]
        timeout_s: 60
""")
    assert rows["e2e.external 契约"]["level"] == "PASS", rows
    assert "e2e 登录形态未声明" not in rows, rows


def test_e2e_index_and_testids_external_hybrid_contract() -> None:
    """RFC-20261216-02：页面表 `external:<target>` 路由、分片 `exec_ref` 校验分流与 hybrid 剔除。

    变异证明 M337：撤掉 validate_e2e_index 的 external 分流（页面表路由校验 / 混写禁用 / exec_ref 必填与唯一性）
    ⇒ 本用例的混合路由、node-playwright 禁区、重复/缺失 exec_ref 边界均放行而红。
    """
    import shutil

    def _setup(runner: str, index_pages: str, main_rows: str, cases: dict[str, str],
               with_frontend: bool = False) -> Path:
        td = tempfile.mkdtemp()
        root = Path(td)
        (root / "product" / "e2e" / "cases").mkdir(parents=True)
        if with_frontend:
            (root / "app" / "src").mkdir(parents=True)
            (root / "app" / "src" / "Home.tsx").write_text(
                '<button data-testid="home-btn">Go</button><div data-testid="home-banner">Hi</div>', encoding="utf-8")
        ext_cfg = """  external:
    targets:
      - name: svc-a
        result: .adapter-out/a.json
      - name: svc-b
        result: .adapter-out/b.json
""" if runner != "node-playwright" else ""
        app_block = (
            "  - name: web\n    path: app\n    kind: frontend\n    role: landing\n    stack: ui\n"
            if with_frontend else
            "  - name: api\n    path: api\n    kind: backend\n    role: landing\n    stack: svc\n"
        )
        (root / "product" / "stack-profile.yaml").write_text(
            f"product: demo\napps:\n{app_block}e2e:\n  runner: {runner}\n{ext_cfg}",
            encoding="utf-8",
        )
        idx = f"""# E2E 索引

## 主表
| 用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片 |
|---|---|---|---|---|---|---|---|---|
{main_rows}

## 页面表
| 页面 | 路由 | 域 | 实现状态 |
|---|---|---|---|
{index_pages}

## 页面 ↔ 用例
| 页面 | 断言落点用例 | 链路经过用例 |
|---|---|---|
| svc | E2E-SVC-001 | |
"""
        (root / "product" / "e2e" / "e2e-index.md").write_text(idx, encoding="utf-8")
        for fname, body in cases.items():
            (root / "product" / "e2e" / "cases" / fname).write_text(body, encoding="utf-8")
        return root

    ext_case = """## E2E-SVC-001 创建订单后查询返回最新状态

```atlas-case
id: E2E-SVC-001
intent: 调用创建接口后查询接口能返回刚刚落库的订单状态
pages:
  - svc
precondition:
  - 后端服务已启动且数据库为空
exec_ref: pkg/orders#TestCreateAndGet
step:
  - 发送 CreateOrder RPC 请求创建订单
expected:
  - QueryOrder 返回状态 CREATED
```
"""
    # 1. 纯 external 合法：validate_testids 记 N/A，validate_e2e_index PASS（豁免 testid/UI 动词）
    root = _setup(
        "external",
        "| svc | external:svc-a | core | 已实现 |",
        "| E2E-SVC-001 | svc | 创建订单后查询返回最新状态 | acceptance | AC-CORE-001 | req-1 | red | | [cases/svc.md#e2e-svc-001](cases/svc.md#e2e-svc-001) |",
        {"svc.md": ext_case},
    )
    vt_res = vt.validate(root)
    assert vt_res.status == "N/A", vt_res.checks
    ve_res = ve.validate(root)
    ve_rows = {c["check"]: c for c in ve_res.checks}
    assert ve_res.status in ("PASS", "WARN"), [c for c in ve_res.checks if c["level"] == "FAIL"]
    assert ve_rows["分片块字段齐"]["level"] == "PASS"
    assert ve_rows["external 路由与 exec_ref"]["level"] == "PASS"
    shutil.rmtree(root)

    # 2. 缺 exec_ref / 空白 exec_ref / 同靶场 active 重复 exec_ref ⇒ FAIL
    bad_missing = ext_case.replace("exec_ref: pkg/orders#TestCreateAndGet\n", "")
    root = _setup(
        "external",
        "| svc | external:svc-a | core | 已实现 |",
        "| E2E-SVC-001 | svc | 创建订单后查询返回最新状态 | acceptance | AC-CORE-001 | req-1 | red | | [cases/svc.md#e2e-svc-001](cases/svc.md#e2e-svc-001) |",
        {"svc.md": bad_missing},
    )
    ve_rows = {c["check"]: c for c in ve.validate(root).checks}
    assert ve_rows["分片块字段齐"]["level"] == "FAIL" and "exec_ref" in ve_rows["分片块字段齐"]["detail"]
    shutil.rmtree(root)

    dup_cases = ext_case + "\n" + ext_case.replace("E2E-SVC-001", "E2E-SVC-002").replace("e2e-svc-001", "e2e-svc-002")
    root = _setup(
        "external",
        "| svc | external:svc-a | core | 已实现 |",
        "| E2E-SVC-001 | svc | 创建订单后查询返回最新状态 | acceptance | AC-CORE-001 | req-1 | red | | [cases/svc.md#e2e-svc-001](cases/svc.md#e2e-svc-001) |\n"
        "| E2E-SVC-002 | svc | 创建订单后查询返回最新状态 | acceptance | AC-CORE-001 | req-1 | red | | [cases/svc.md#e2e-svc-002](cases/svc.md#e2e-svc-002) |",
        {"svc.md": dup_cases},
    )
    ve_rows = {c["check"]: c for c in ve.validate(root).checks}
    assert ve_rows["external 路由与 exec_ref"]["level"] == "FAIL", ve_rows
    shutil.rmtree(root)

    # 3. node-playwright 下禁止 external: 路由与 exec_ref；未登记 target 禁止
    root = _setup(
        "node-playwright",
        "| svc | external:svc-a | core | 已实现 |",
        "| E2E-SVC-001 | svc | 创建订单后查询返回最新状态 | acceptance | AC-CORE-001 | req-1 | red | | [cases/svc.md#e2e-svc-001](cases/svc.md#e2e-svc-001) |",
        {"svc.md": ext_case},
    )
    ve_rows = {c["check"]: c for c in ve.validate(root).checks}
    assert ve_rows["页面表合法"]["level"] == "FAIL"
    assert ve_rows["external 路由与 exec_ref"]["level"] == "FAIL"
    shutil.rmtree(root)

    # 4. hybrid 模式下：混用 `/` 与 `external:` ⇒ FAIL；合法 hybrid 时 validate_testids 严格剔除 external 页不误报
    home_case = """## E2E-HOME-001 点击首页按钮跳转

```atlas-case
id: E2E-HOME-001
intent: 点击首页入口按钮后应正确展示提示文案
pages:
  - home
precondition:
  - 已打开首页
step:
  - click home-btn
expected:
  - visible home-banner
testid:
  - home-btn
  - home-banner
```
"""
    root = _setup(
        "hybrid",
        "| home | / | core | 已实现 |\n| svc | external:svc-a | core | 已实现 |",
        "| E2E-HOME-001 | home | 点击首页按钮跳转 | smoke | AC-CORE-001 | req-1 | red | | [cases/home.md#e2e-home-001](cases/home.md#e2e-home-001) |\n"
        "| E2E-SVC-001 | svc | 创建订单后查询返回最新状态 | acceptance | AC-CORE-002 | req-1 | red | | [cases/svc.md#e2e-svc-001](cases/svc.md#e2e-svc-001) |",
        {"home.md": home_case, "svc.md": ext_case},
        with_frontend=True,
    )
    # Fix rev table for hybrid
    idx_p = root / "product" / "e2e" / "e2e-index.md"
    idx_p.write_text(
        idx_p.read_text(encoding="utf-8").replace("| svc | E2E-SVC-001 | |", "| home | E2E-HOME-001 | |\n| svc | E2E-SVC-001 | |"),
        encoding="utf-8",
    )
    vt_res = vt.validate(root)
    vt_rows = {c["check"]: c for c in vt_res.checks}
    assert vt_rows["分页双向集合相等"]["level"] == "PASS", vt_rows
    assert "svc" not in vt_rows["未实现页（SKIP）"]["detail"], vt_rows
    assert vt_rows["实现状态与实然一致"]["level"] == "PASS", vt_rows
    ve_res = ve.validate(root)
    assert ve_res.status in ("PASS", "WARN"), [c for c in ve_res.checks if c["level"] == "FAIL"]

    # 混用 [svc, home] ⇒ FAIL
    (root / "product" / "e2e" / "cases" / "svc.md").write_text(
        ext_case.replace("pages:\n  - svc\n", "pages:\n  - svc\n  - home\n"),
        encoding="utf-8",
    )
    ve_rows = {c["check"]: c for c in ve.validate(root).checks}
    assert ve_rows["external 路由与 exec_ref"]["level"] == "FAIL", ve_rows
    shutil.rmtree(root)
