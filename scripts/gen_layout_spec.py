#!/usr/bin/env python3
"""atlas 生成器 —— 版面骨架 → layout.spec.ts（`RFC-20261209-02`，D223）。

读 `product/layout/*.md`（页面骨架）+ `product/layout/_layouts/*.md`（版式），确定性编译为
`<e2e>/scripts/layout.spec.ts`：真跑时量每个区块的真实 boundingBox，验声明的关系成立（视觉面
结构断言通道；**不往 E2E 断言动词表加方位动词**——独立生成物，与用例分片 spec 并列）。

词表（四行型，封闭；`rings/e2e/reference.md` §13）：
  页面骨架：`layout: <page>` / `区块: <名> = <testid>` / `A 在 B 上方|下方|左边|右边|内` /
            `版式: <名>`（继承；页内关系仅限版式未声明的新区块对，重声明 = 中止）
  版式文件：`layout-version: <名>` / `槽位: <名>` / 关系行引用槽位名
  陌生词 / 未绑定引用 / 槽位未全绑 / 多绑 / 同名冲突 = 解析中止（exit 2），不静默吸收（D98 纪律）。

锚点只用 testid（D144）；只消费既有 testid，零账本增量（试点立场，RFC §2.1.4）。
路由真相源 = `e2e-index.md` 页面表（§3.2）。

用法：
    python3 gen_layout_spec.py --root <项目根> [--apply] [--json]
退出码：0 干净或已写盘；2 解析/路由错（响亮失败）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))
from _support.layout import load_layout  # noqa: E402

LAYOUT_DIR = "product/layout"
VERSIONS_DIR = "_layouts"
STUB_HEADER = "// atlas:layout:begin 生成物，勿手改；由 `python3 .atlas/scripts/gen_layout_spec.py --apply` 再生成"

BLOCK_RE = re.compile(r"^区块:[^\S\n]*(\S+)[^\S\n]*=[^\S\n]*([A-Za-z0-9_-]+)[^\S\n]*$")
REL_RE = re.compile(r"^(\S+)[^\S\n]+在[^\S\n]+(\S+)[^\S\n]+(上方|下方|左边|右边|内)[^\S\n]*$")
PAGE_RE = re.compile(r"^layout:[^\S\n]*(\S+)[^\S\n]*$")
VERSION_RE = re.compile(r"^layout-version:[^\S\n]*(\S+)[^\S\n]*$")
SLOT_RE = re.compile(r"^槽位:[^\S\n]*(\S+)[^\S\n]*$")
REL_WORDS = {"上方": "above", "下方": "below", "左边": "left-of", "右边": "right-of", "内": "inside"}


def _fence(md_path: Path) -> list[str]:
    """取首个 ``` 围栏内行。"""
    lines: list[str] = []
    inside = False
    for raw in md_path.read_text(encoding="utf-8").splitlines():
        if raw.strip().startswith("```"):
            inside = not inside
            continue
        if inside and raw.strip():
            lines.append(raw.strip())
    return lines


def parse_relation(line: str) -> tuple[str, str, str] | None:
    m = REL_RE.match(line)
    return (m.group(1), m.group(2), m.group(3)) if m else None


def parse_page_skeleton(md_path: Path) -> dict:
    """页面骨架 → {page, blocks, relations, extends, errors}。词表外行 = error（中止）。"""
    page, blocks, relations, extends, errors = "", {}, [], None, []
    declared_order: list[str] = []
    for line in _fence(md_path):
        if m := PAGE_RE.match(line):
            page = m.group(1)
        elif m := BLOCK_RE.match(line):
            name = m.group(1)
            if name in blocks:
                errors.append(f"{md_path.name}: 区块重复绑定 `{name}`")
            blocks[name] = m.group(2)
            declared_order.append(name)
        elif rel := parse_relation(line):
            relations.append(rel)
        elif m := re.match(r"^版式:[^\S\n]*(\S+)[^\S\n]*$", line):
            if extends is not None:
                errors.append(f"{md_path.name}: `版式:` 行重复")
            extends = m.group(1)
        else:
            errors.append(f"{md_path.name}: 词表外行（中止不静默吸收）: {line!r}")
    return {"page": page or md_path.stem, "blocks": blocks, "relations": relations,
            "extends": extends, "errors": errors, "order": declared_order}


def parse_version_skeleton(md_path: Path) -> dict:
    """版式文件 → {name, slots, relations, errors}。`区块:` 行在版式文件不合法（版式只声明槽位）。"""
    name, slots, relations, errors = "", [], [], []
    for line in _fence(md_path):
        if m := VERSION_RE.match(line):
            name = m.group(1)
        elif m := SLOT_RE.match(line):
            if m.group(1) in slots:
                errors.append(f"{md_path.name}: 槽位重复 `{m.group(1)}`")
            slots.append(m.group(1))
        elif rel := parse_relation(line):
            relations.append(rel)
        elif BLOCK_RE.match(line):
            errors.append(f"{md_path.name}: 版式文件不收 `区块:` 绑定行（只声明 `槽位:`），绑定量在页面")
        else:
            errors.append(f"{md_path.name}: 词表外行（中止不静默吸收）: {line!r}")
    return {"name": name or md_path.stem, "slots": slots, "relations": relations, "errors": errors}


def expand(page: dict, versions: dict[str, dict]) -> tuple[list[str], list[tuple[str, str, str]], list[str]]:
    """版式展开：槽位关系实例化 + 页面绑定替换。返回 (blocks, relations, errors)。

    版式未声明的绑定名 = 页面**自有区块**，合法（只参与页面差异关系，不进版式关系）；
    拼错槽位名的手滑仍会被「槽位未全绑」咬住，防错性闭合。自有区块名与槽位同名即槽位绑定。
    """
    errors: list[str] = []
    blocks = dict(page["blocks"])
    relations: list[tuple[str, str, str]] = []
    ver = versions.get(page["extends"]) if page["extends"] is not None else None
    if page["extends"] is not None and ver is None:
        return [], [], [f"{page['page']}: 版式 `{page['extends']}` 不存在于 {LAYOUT_DIR}/{VERSIONS_DIR}/"]
    if ver is not None:
        missing = [s for s in ver["slots"] if s not in blocks]
        if missing:
            errors.append(f"{page['page']}: 版式 `{ver['name']}` 槽位未全绑，缺 {missing}")
        relations.extend(ver["relations"])
    # 关系引用检查（版式页与全量页共用）：页面差异关系的两端必须已绑定
    for a, b, w in page["relations"]:
        for nm in (a, b):
            if nm not in blocks:
                errors.append(f"{page['page']}: 关系引用未绑定区块 `{nm}`")
        if ver is not None and any(x == a and y == b for x, y, _ in ver["relations"]):
            errors.append(f"{page['page']}: 对版式已声明的区块对 `{a} 在 {b}` 重声明（差异关系仅限版式未声明的新区块对）")
        relations.append((a, b, w))
    if errors:
        return [], [], errors
    return blocks, relations, errors


def page_routes(index_md: Path) -> dict[str, str]:
    """e2e-index.md 页面表（§3.2 唯一真相源）→ {页slug: 路由}。容表头差异：认「页面」「路由」列名。"""
    if not index_md.is_file():
        return {}
    routes: dict[str, str] = {}
    for line in index_md.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] in ("页面", "页 slug", "slug"):
            header = cells
            continue
        try:
            pi, ri = header.index("页面"), header.index("路由")
        except (NameError, ValueError):
            continue
        if len(cells) > max(pi, ri) and cells[pi] and cells[ri] and cells[pi] != "---":
            routes[cells[pi]] = cells[ri]
    return routes


def _ts_lit(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def read_base_query(root: Path) -> str:
    """读 `e2e.app_base_url` 的 query 段（宿主注入型租户前提，如 `?switchAgent=7202`）。

    骨架导航是**生成物**（非人写用例），故取「自动补齐」而非「断言失败」口径：
    goto 前把 base query 键值补到目标 URL（契约 rings/e2e/reference.md §5.5 /
    RFC-20261112-01 §5 同族语义；缺键 ⇒ 落错租户，v2 实测：丢 `switchAgent` 会停在
    「请选择业务空间」）。未声明或空 query ⇒ 返回空串（生成物逐字节零变化）。
    """
    lay = load_layout(root)
    prof = lay.stack_profile
    if not prof.is_file():
        return ""
    m = re.search(r"^[^\S\n]*app_base_url:[^\S\n]*(\S+)", prof.read_text(encoding="utf-8"), re.M)
    if not m:
        return ""
    raw = m.group(1).strip()
    if raw in ("null", "~", '""', "''"):
        return ""
    q = urlsplit(raw).query
    return f"?{q}" if q else ""


def compile_spec(units: list[dict], routes: dict[str, str],
                 viewport: tuple[int, int] | None = None, base_query: str = "") -> str:
    """展开后的页面单元 → layout.spec.ts 全文。

    `viewport` 来自 `e2e.viewport`（契约 shared/stack-profile.md §2）；声明了就烘进本文件
    自己的 `test.use`，保证**独立跑**（不经用例 spec 的 config 接线）时溢出判据有正确基准；
    未声明则不写该键（走运行器原生默认），溢出判据改用 `page.viewportSize()` 实测值。
    """
    out: list[str] = [STUB_HEADER, "",
      "// 版面骨架结构断言（视觉面独立通道；词表/判据见 .atlas/rings/e2e/reference.md §13）。",
      "// 三类红口径：①判据缺陷（编译期中止，不会出现在此文件）②锚点缺席/溢出 ③几何关系不成立。",
      "import { test, expect } from '@playwright/test';", ""]
    if viewport:
        out += [f"test.use({{ viewport: {{ width: {viewport[0]}, height: {viewport[1]} }} }});", ""]
    out += ["const TOL = 1;",
      "type Box = { x: number; y: number; width: number; height: number };",
      "function judge(a: Box, b: Box, kind: string): boolean {",
      "  if (kind === 'above') return a.y + a.height <= b.y + TOL;",
      "  if (kind === 'below') return a.y >= b.y + b.height - TOL;",
      "  if (kind === 'left-of') return a.x + a.width <= b.x + TOL;",
      "  if (kind === 'right-of') return a.x >= b.x + b.width - TOL;",
      "  if (kind === 'inside') return a.x >= b.x - TOL && a.y >= b.y - TOL",
      "    && a.x + a.width <= b.x + b.width + TOL && a.y + a.height <= b.y + b.height + TOL;",
      "  return false;",
      "}",
      "async function snapshot(page: import('@playwright/test').Page, tids: string[]): Promise<Record<string, Box | null>> {",
      "  return page.evaluate((tids) => Object.fromEntries(tids.map((t) => {",
      "    const el = document.querySelector(`[data-testid=\"${t}\"]`);",
      "    if (!el) return [t, null] as const;",
      "    const r = el.getBoundingClientRect();",
      "    return [t, { x: r.x, y: r.y, width: r.width, height: r.height }] as const;",
      "  })), tids) as Promise<Record<string, Box | null>>;",
      "}",
      ""]
    for u in units:
        slug, blocks, relations = u["page"], u["blocks"], u["relations"]
        # 用例名带合规 ID（`E2E-<PAGE>-9NN`，避开业务用例号段）：控制台按 ID 文法
        # （`_support/case_id.GRAMMAR`）归组，无 ID 的 test 会被静默忽略（2026-12-10 实测）。
        # 序号 900 起 = 版面通道专用段，与业务用例（通常 001-0xx）天然不撞。
        page_id = re.sub(r"[^A-Za-z0-9]+", "-", slug).upper().strip("-")
        out.append(f"test.describe('版面[{slug}]', () => {{")
        out.append(f"  test('E2E-{page_id}-900 版面骨架关系成立（{len(blocks)} 区块 / {len(relations)} 关系）', async ({{ page }}) => {{")
        route = routes.get(slug, "/")
        if base_query and "#" in route and "?" not in route.split("#")[0]:
            # hash 路由：query 必须落在 hash **之前**（`/console/?tenant=x#/app`），否则应用读不到
            head, _, tail = route.partition("#")
            route = f"{head}{base_query}#{tail}"
        out.append(f"    await page.goto({_ts_lit(route)}, {{ waitUntil: 'domcontentloaded' }});")
        out.append("    const tids = " + json.dumps(list(blocks.values()), ensure_ascii=False) + ";")
        # 就绪等待（M311 钉）：SPA 渲染晚于 domcontentloaded，直接采样会拿到白屏 ⇒ 全部②假红。
        # 轮询到**任一**锚点出现（或超时）再进入稳定采样；超时不算判据缺陷，交给下面的②锚点缺席
        # 逐条指名（这样「页面真没渲染」与「锚点真缺失」都能正确归因）。
        out.append("    for (let i = 0; i < 40; i++) {  // 至多 40×500ms = 20s 就绪窗")
        out.append("      const any = await page.evaluate((tids) => tids.some((t) => !!document.querySelector(`[data-testid=\"${t}\"]`)), tids);")
        out.append("      if (any) break;")
        out.append("      await page.waitForTimeout(500);")
        out.append("    }")
        out.append("    let boxes = await snapshot(page, tids);")
        out.append("    let stable = false;")
        out.append("    for (let i = 0; i < 10; i++) {")
        out.append("      await page.waitForTimeout(300);")
        out.append("      const next = await snapshot(page, tids);")
        out.append("      if (JSON.stringify(next) === JSON.stringify(boxes)) { stable = true; break; }")
        out.append("      boxes = next;")
        out.append("    }")
        out.append("    if (!stable) throw new Error('①判据缺陷：连续 10 轮采样几何不稳定（动画/懒加载未停）；版本面骨架全部未判');")
        names = {tid: nm for nm, tid in blocks.items()}
        out.append("    const byName: Record<string, string> = " + json.dumps(names, ensure_ascii=False) + ";")
        out.append("    const vp = page.viewportSize();")
        out.append("    if (!vp) throw new Error('①判据缺陷：无法取得视口尺寸（运行器未声明 viewport）');")
        out.append("    for (const [tid, box] of Object.entries(boxes)) {")
        out.append("      const nm = byName[tid] ?? tid;")
        out.append("      if (!box || box.width <= 0 || box.height <= 0)")
        out.append(f"        throw new Error(`②锚点缺席：[{slug}] 区块 ${{nm}}=${{tid}} 定位不到或零尺寸（隐藏/未渲染）`);")
        out.append("      if (box.x + box.width > vp.width + TOL)")
        out.append(f"        throw new Error(`②锚点溢出：[{slug}] 区块 ${{nm}}=${{tid}} 水平溢出视口 right=${{Math.round(box.x + box.width)}} > ${{vp.width}}`);")
        out.append("    }")
        for a, b, w in relations:
            out.append(f"    {{ const a = boxes[{_ts_lit(blocks[a])}]; const b = boxes[{_ts_lit(blocks[b])}];")
            out.append(f"      const ok = judge(a!, b!, {_ts_lit(REL_WORDS[w])});")
            out.append(f"      expect(ok, `③几何不成立：[{slug}] {a} 在 {b} {w}；a=${{JSON.stringify(a)}} b=${{JSON.stringify(b)}}`).toBe(true); }}")
        out.append("  });")
        out.append("});")
        out.append("")
    return "\n".join(out) + "\n"


def collect(root: Path) -> tuple[list[dict], list[str]]:
    """解析 + 展开 + 路由接线。返回 (units, errors)。"""
    lay = load_layout(root)
    ldir = root / LAYOUT_DIR
    errors: list[str] = []
    if not ldir.is_dir():
        return [], errors
    versions: dict[str, dict] = {}
    vdir = ldir / VERSIONS_DIR
    if vdir.is_dir():
        for md in sorted(vdir.glob("*.md")):
            v = parse_version_skeleton(md)
            versions[v["name"]] = v
            errors.extend(v["errors"])
    units: list[dict] = []
    routes = page_routes(lay.e2e_index)
    for md in sorted(ldir.glob("*.md")):
        if md.name == "README.md":  # 协议文档显式豁免（非静默）
            continue
        p = parse_page_skeleton(md)
        errors.extend(p["errors"])
        blocks, relations, ex = expand(p, versions)
        errors.extend(ex)
        if p["page"] not in routes:
            errors.append(f"{md.name}: 页面 `{p['page']}` 不在 e2e-index 页面表（路由真相源，§3.2）")
            continue
        if blocks:
            units.append({"page": p["page"], "blocks": blocks, "relations": relations})
    return units, errors


def read_viewport(root: Path) -> tuple[int, int] | None:
    """读 `e2e.viewport`（契约 shared/stack-profile.md §2；形如 `1440x900`）。

    未声明 ⇒ None（不写 `test.use`，溢出判据走 `page.viewportSize()` 实测）。
    非法值 ⇒ 抛 ValueError（与 `gen_e2e_scripts.py` 同口径：值域封闭、不猜默认）。
    """
    lay = load_layout(root)
    prof = lay.stack_profile
    if not prof.is_file():
        return None
    m = re.search(r"^[^\S\n]*viewport:[^\S\n]*(\S+)", prof.read_text(encoding="utf-8"), re.M)
    if not m:
        return None
    raw = m.group(1).strip()
    if raw in ("null", "~", '""', "''"):
        return None
    mv = re.fullmatch(r"(\d+)\s*[xX]\s*(\d+)", raw)
    if not mv or int(mv.group(1)) <= 0 or int(mv.group(2)) <= 0:
        raise ValueError(
            f"e2e.viewport 非法: {raw!r}（应形如 1440x900，宽高为正整数；"
            "契约 shared/stack-profile.md §2 + rings/e2e/reference.md §5.4）")
    return int(mv.group(1)), int(mv.group(2))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    try:
        lay = load_layout(root)
    except Exception as exc:  # LayoutError 装配缺件
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    units, errors = collect(root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 2
    out_path = lay.e2e_scripts_dir / "layout.spec.ts"
    try:
        vp = read_viewport(root)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    content = compile_spec(units, page_routes(lay.e2e_index), viewport=vp,
                           base_query=read_base_query(root))
    current = out_path.read_text(encoding="utf-8") if out_path.is_file() else ""
    changed = content != current
    if args.json:
        print(json.dumps({"changed": changed, "pages": [u["page"] for u in units],
                          "out": str(out_path)}, ensure_ascii=False))
        return 0
    if not units:
        print("骨架声明目录空/无有效页（门控态，零输出）")
        return 0
    if args.apply:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")
        print(f"生成 {out_path}（{len(units)} 页）")
    else:
        print(f"{'changed' if changed else 'unchanged'}"
              f"（{len(units)} 页；dry-run，加 --apply 写盘 {out_path}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
