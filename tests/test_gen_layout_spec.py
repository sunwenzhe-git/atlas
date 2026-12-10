"""gen_layout_spec 出厂测试（`RFC-20261209-02` / D223）。

词表四行型封闭（陌生即中止，D98）· 版式展开（槽位全绑/多绑/同名冲突中止）· 差异关系仅限
版式未声明对（重声明中止）· 路由真相源 = e2e-index 页面表 · 确定性（同输入同输出）· dry-run 零写盘。

变异钉（编号接 M302 派生；四段协议 = 注入 diff + 钉红 + 还原逐字节一致）：
  **M303**（摘词表封闭中止）：parse_page_skeleton 词表外行不再计 error ⇒ 陌生行静默吸收钉红。
  **M304**（摘槽位全绑校验）：expand 缺槽位 errors 为空 ⇒ 槽位漏绑静默通过钉红。
  **M305**（摘水平溢出检查）：生成 spec 中 `水平溢出` 判据行消失 ⇒ compile_spec 快照断言红。
  **M306**（摘重声明中止）：expand 的 same_pair 分支卸除 ⇒ 差异关系重声明静默通过钉红。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG / "scripts"))
import gen_layout_spec as g  # noqa: E402


def _write(p: Path, text: str) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


MIN_INDEX = """# E2E 总索引

| 页面 | 路由 | 实现状态 |
|---|---|---|
| home | / | 已实现 |
| orders | /orders | 已实现 |
"""

def _mk_root(tmp_path: Path, *, index: str = MIN_INDEX) -> Path:
    (tmp_path / "product" / "e2e").mkdir(parents=True)
    _write(tmp_path / "product" / "e2e" / "e2e-index.md", index)
    (tmp_path / "atlas.config.yaml").write_text("version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    return tmp_path


# ---------- 解析面 ----------

def test_parse_accepts_four_line_types(tmp_path):
    """四行型各一：区块/关系/版式/槽位 各自被认，词表外行报 error（M303 钉所在判据）。"""
    md = _write(tmp_path / "p.md", "```atlas-layout\nlayout: home\n  区块: 标题 = home-title\n"
                "  标题 在 页脚 上方\n  版式: sidebar-main\n```\n")
    p = g.parse_page_skeleton(md)
    assert p["page"] == "home" and p["blocks"] == {"标题": "home-title"}
    assert p["relations"] == [("标题", "页脚", "上方")] and p["extends"] == "sidebar-main"
    md2 = _write(tmp_path / "v.md", "```atlas-layout\nlayout-version: sidebar-main\n  槽位: 侧边栏\n```\n")
    v = g.parse_version_skeleton(md2)
    assert v["slots"] == ["侧边栏"]
    # M303 反例：词表外行必须计 error
    md3 = _write(tmp_path / "bad.md", "```atlas-layout\nlayout: x\n  随便什么行\n```\n")
    assert g.parse_page_skeleton(md3)["errors"], "M303: 词表外行须中止"


def test_version_file_rejects_block_binding(tmp_path):
    """版式文件收 `区块:` 绑定行 ⇒ error（绑定量在页面）。"""
    md = _write(tmp_path / "v.md", "```atlas-layout\nlayout-version: v\n  区块: a = x\n```\n")
    assert any("不收 `区块:`" in e for e in g.parse_version_skeleton(md)["errors"])


# ---------- 版式展开 ----------

def test_expand_inherits_and_instanciates(tmp_path):
    """版式继承：槽位关系实例化 + 页面差异关系追加；槽位全绑通过。"""
    ver = {"name": "v", "slots": ["侧边栏", "表格"], "relations": [("侧边栏", "表格", "左边")], "errors": []}
    page = {"page": "orders", "blocks": {"侧边栏": "orders-nav", "表格": "orders-table",
                                          "分页": "orders-pager"},
            "relations": [("表格", "分页", "上方")], "extends": "v",
            "errors": [], "order": ["侧边栏", "表格"]}
    blocks, relations, errors = g.expand(page, {"v": ver})
    assert not errors
    assert ("侧边栏", "表格", "左边") in relations and ("表格", "分页", "上方") in relations


def test_expand_rejects_missing_slot_and_allows_own_blocks(tmp_path):
    """M304：槽位未全绑 ⇒ error；版式未声明的绑定名 = 自有区块，合法（不触发 error）。"""
    ver = {"name": "v", "slots": ["侧边栏", "表格"], "relations": [], "errors": []}
    page = {"page": "p", "blocks": {"侧边栏": "a"}, "relations": [], "extends": "v",
            "errors": [], "order": ["侧边栏"]}
    _, _, errors = g.expand(page, {"v": ver})
    assert any("槽位未全绑" in e for e in errors), "M304: 槽位漏绑须中止"
    page2 = {"page": "p", "blocks": {"侧边栏": "a", "表格": "b", "工具条": "c"},
             "relations": [], "extends": "v", "errors": [], "order": ["侧边栏", "表格", "工具条"]}
    _, _, errors2 = g.expand(page2, {"v": ver})
    assert not errors2, "自有区块（版式未声明的绑定名）合法"


def test_expand_rejects_unbound_ref_on_plain_page(tmp_path):
    """无版式（全量声明）页的关系引用未绑区块 ⇒ error（extends=None 分支共用检查）。"""
    page = {"page": "p", "blocks": {"标题": "t"}, "relations": [("标题", "页脚", "上方")],
            "extends": None, "errors": [], "order": ["标题"]}
    _, _, errors = g.expand(page, {})
    assert any("未绑定区块 `页脚`" in e for e in errors)


def test_expand_rejects_redeclared_pair(tmp_path):
    """M306：对版式已声明区块对重声明（同词或异词）⇒ 中止。"""
    ver = {"name": "v", "slots": ["a", "b"], "relations": [("a", "b", "左边")], "errors": []}
    base = {"page": "p", "blocks": {"a": "x", "b": "y"}, "extends": "v", "errors": [], "order": ["a", "b"]}
    _, _, e1 = g.expand({**base, "relations": [("a", "b", "左边")]}, {"v": ver})
    _, _, e2 = g.expand({**base, "relations": [("a", "b", "上方")]}, {"v": ver})
    assert e1 and e2, "M306: 重声明须中止"
    _, _, e3 = g.expand({**base, "relations": [("b", "a", "左边")]}, {"v": ver})
    assert not e3, "反向对（b 在 a 左边）是版式未声明的区块对，须放行"


def test_expand_rejects_unknown_version_and_unbound_ref(tmp_path):
    """版式名不存在 / 关系引用未绑定区块 ⇒ error。"""
    page = {"page": "p", "blocks": {}, "relations": [("a", "b", "上方")], "extends": "ghost",
            "errors": [], "order": []}
    _, _, e1 = g.expand(page, {})
    assert any("不存在" in e for e in e1)
    ver = {"name": "v", "slots": [], "relations": [], "errors": []}
    page2 = {"page": "p", "blocks": {}, "relations": [("a", "b", "上方")], "extends": None,
             "errors": [], "order": []}
    _, _, e2 = g.expand(page2, {"v": ver})
    assert any("未绑定区块" in e for e in e2)


# ---------- 路由真相源 ----------

def test_page_routes_reads_index_table(tmp_path):
    md = _write(tmp_path / "i.md", MIN_INDEX + "| orders | /orders | 已实现 |\n")
    r = g.page_routes(md)
    assert r.get("home") == "/" and r.get("orders") == "/orders"


def test_collect_reports_page_missing_from_index(tmp_path):
    root = _mk_root(tmp_path)
    _write(root / "product" / "layout" / "ghost.md",
           "```atlas-layout\nlayout: ghost\n  区块: a = ghost-a\n```\n")
    _, errors = g.collect(root)
    assert any("不在 e2e-index 页面表" in e for e in errors)


# ---------- 编译与确定性 ----------

def test_compile_spec_contains_describe_and_mutation_anchor(tmp_path):
    """M305 钉所在判据：生成的 spec 必须含水平溢出检查与双采样稳定判据。"""
    units = [{"page": "home", "blocks": {"标题": "home-title", "页脚": "home-footer"},
              "relations": [("标题", "页脚", "上方")]}]
    spec = g.compile_spec(units, {"home": "/"})
    assert "版面[home]" in spec and "judge(" in spec
    assert "水平溢出" in spec, "M305: 溢出检查判据行必须在"
    assert "连续 10 轮采样几何不稳定" in spec


def test_compile_is_deterministic(tmp_path):
    units = [{"page": "home", "blocks": {"标题": "t"}, "relations": []}]
    assert g.compile_spec(units, {"home": "/"}) == g.compile_spec(units, {"home": "/"})


# ---------- 视口（M313/M314 钉：硬编码与漏读 e2e.viewport） ----------

def test_spec_has_no_hardcoded_viewport_width(tmp_path):
    """M313：生成的 spec 不得出现硬编码视口宽度（1280 等字面量）。

    溢出判据必须走 `page.viewportSize()` 实测值——硬编码会在不同 viewport 声明的
    项目里把合法内容误判成溢出（2026-12-10 v2 实测发现的真缺陷）。
    """
    units = [{"page": "home", "blocks": {"标题": "t"}, "relations": []}]
    spec = g.compile_spec(units, {"home": "/"})
    assert "1280" not in spec, "M313: 不得硬编码视口宽度"
    assert "page.viewportSize()" in spec, "M313: 溢出判据须用实测视口"


def test_compile_honors_declared_viewport():
    """M314：`e2e.viewport` 声明了就烘进 test.use（独立跑时溢出基准正确）。"""
    units = [{"page": "home", "blocks": {"标题": "t"}, "relations": []}]
    spec = g.compile_spec(units, {"home": "/"}, viewport=(1440, 900))
    assert "test.use({ viewport: { width: 1440, height: 900 } })" in spec, "M314: 声明视口须烘进 test.use"


def test_compile_without_viewport_emits_no_use(tmp_path):
    """未声明 viewport ⇒ 不写 test.use（保持运行器原生默认，零侵入）。"""
    units = [{"page": "home", "blocks": {"标题": "t"}, "relations": []}]
    spec = g.compile_spec(units, {"home": "/"}, viewport=None)
    assert "test.use(" not in spec


def test_read_viewport_parses_and_rejects(tmp_path):
    """read_viewport：合法两形态解析；非法值抛错（值域封闭，不猜默认）。"""
    root = _mk_root(tmp_path)
    prof = root / "product" / "stack-profile.yaml"
    prof.write_text("e2e:\n  viewport: 1440x900\n", encoding="utf-8")
    assert g.read_viewport(root) == (1440, 900)
    prof.write_text("e2e:\n  viewport: 1440X900\n", encoding="utf-8")
    assert g.read_viewport(root) == (1440, 900)
    prof.write_text("e2e:\n  viewport: null\n", encoding="utf-8")
    assert g.read_viewport(root) is None
    prof.write_text("e2e:\n  viewport: wide\n", encoding="utf-8")
    with pytest.raises(ValueError):
        g.read_viewport(root)


# ---------- base query 保真（M315 钉：丢宿主租户参数） ----------

def test_compile_injects_base_query_before_hash():
    """M315：hash 路由下 base query 必须补在 `#` 之前（v2 实测：丢 switchAgent 会落错租户）。"""
    units = [{"page": "app-list", "blocks": {"页面": "root"}, "relations": []}]
    spec = g.compile_spec(units, {"app-list": "/console/#/app/all"},
                          base_query="?switchAgent=7202")
    assert '"/console/?switchAgent=7202#/app/all"' in spec, "M315: query 须在 hash 之前"


def test_compile_without_base_query_is_byte_identical():
    """未声明 base query ⇒ 路由逐字不变（零侵入）。"""
    units = [{"page": "home", "blocks": {"a": "b"}, "relations": []}]
    assert g.compile_spec(units, {"home": "/"}) == g.compile_spec(units, {"home": "/"}, base_query="")


def test_read_base_query_parses_and_ignores_null(tmp_path):
    root = _mk_root(tmp_path)
    prof = root / "product" / "stack-profile.yaml"
    prof.write_text("e2e:\n  app_base_url: http://localhost:2000/console/?switchAgent=7202\n", encoding="utf-8")
    assert g.read_base_query(root) == "?switchAgent=7202"
    prof.write_text("e2e:\n  app_base_url: http://localhost:2000/console/\n", encoding="utf-8")
    assert g.read_base_query(root) == ""
    prof.write_text("e2e:\n  app_base_url: null\n", encoding="utf-8")
    assert g.read_base_query(root) == ""


# ---------- 生成物必须是合法 TS（M316 钉：HTML 注释写进 .ts） ----------

def test_spec_has_no_html_comment():
    """M316：`.ts` 里不得出现 HTML 注释（`<!-- -->`）——TS 语法错误，真跑 Playwright 直接
    No tests found（2026-12-10 真跑实测发现，Python 复刻无法暴露）。"""
    units = [{"page": "home", "blocks": {"a": "b"}, "relations": []}]
    spec = g.compile_spec(units, {"home": "/"})
    assert "<!--" not in spec and "-->" not in spec, "M316: 生成物含 HTML 注释，非合法 TS"


# ---------- SPA 就绪等待（M317 钉：domcontentloaded 后直接采样拿白屏） ----------

def test_spec_waits_for_spa_render():
    """M317：必须在 goto 后轮询锚点出现再采样——SPA 渲染晚于 domcontentloaded，
    直接采样会把「页面还没渲染」误判成「锚点缺失」（2026-12-10 v2 真跑实测）。"""
    units = [{"page": "home", "blocks": {"a": "anchor-a"}, "relations": []}]
    spec = g.compile_spec(units, {"home": "/"})
    assert "就绪窗" in spec and "waitForTimeout(500)" in spec, "M317: 缺少 SPA 就绪等待"


# ---------- 控制台可见性（M318 钉：用例名无合规 ID 会被静默忽略） ----------

def test_spec_test_names_carry_compliant_case_id():
    """M318：版面用例名必须带 `E2E-<PAGE>-9NN` 形态的合规 ID——控制台按
    `_support/case_id.GRAMMAR` 归组，无 ID 的 test 会被静默忽略（2026-12-10 实测）。"""
    sys.path.insert(0, str(PKG / "_support"))
    import case_id
    units = [{"page": "app-list", "blocks": {"a": "b"}, "relations": []}]
    spec = g.compile_spec(units, {"app-list": "/"})
    ids = re.findall(r"E2E-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}", spec)
    assert ids, "M318: 用例名缺少合规 ID"
    for cid in ids:
        assert re.fullmatch(case_id.GRAMMAR, cid), f"M318: {cid} 不符 case_id.GRAMMAR"
    assert ids[0].endswith("-900"), "M318: 版面通道应占 900 号段，避开业务用例"
