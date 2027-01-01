#!/usr/bin/env python3
"""atlas 结构事实刷新 —— 从 .atlas/spec/structure/_meta.json 重生成「指针层」（tour.md + domains/*.md）。

- 只重生成 `atlas:facts` 标记内的内容；标记外的语义内容原样保留。
- 事实表（global/*.md、*/<domain>/*.md 的表）由适配器刷新，属下一步（未接适配器时由 AI 维持）。
- **未登记漂移检测**（2026-10-04）：渲染时对既有事实表做键级对比，新增/消失的行键
  打印 ⚠ 并落 `.adapter-out/_drift.json`（下一次无漂移的 `--apply` 刷新清除；
  追加 `_drift-history.jsonl` 供收口对账），由 `atlas_check` 的「结构漂移」门读出。
- 默认 dry-run；`--apply` 写盘。预算按「每域 L1+L2 ≤ max_total_chars」校验。
- **单遍化（F27，2026-10-15）**：事实区先行渲染落盘，指针层（L2 链接表）后拼装
  —— 首建一遍 `--apply` 即得完整 L2 链接表（旧口径首遍空表须跑两遍）。
  已知语义：预算检查后置 ⇒ 预算 die 时事实区已落盘（部分写盘态，测试显式钉住）。
- **链式收口 `--chain`（F25，隐含 --apply）**：先按 `stack-profile.adapters` 自动执行
  非空适配器（全局类别 `routes` 跑一次；域级 `api/models/tests` 按 apps 各跑一次，
  产物落 `.adapter-out/` 既有约定路径），后执行事实/指针刷新。
  **失败语义（拍板）**：任一适配器非零退出 / 声明了适配器名但按契约解析不到脚本
  ⇒ 中止链条、不进 refresh、exit 2；中止前已落盘的产物 = 上一轮一致态，无害残留。
- **基线自进（F26，只跟随 `--chain` 路径）**：`--chain` 完成 refresh 后，四前置
  全满足才更新根仓 `baseline.index_digest`，`commit` 记录推进时的 HEAD——
  ① 推进判定读**本轮刚算出的漂移结果**（drift 标记写盘之后），不读上轮遗留标记；
  ② 无键级漂移；③ 至少一份适配器产物且事实结果非空（空转态不背书；2026-11-22
  `RFC-20261122-05` 起显式通道亦可越过——facts 由 agent 维持、无适配器的仓这是
  唯一可达重锚出路，finish「结构事实新鲜度」前置依赖它）；④ 产品侧无非豁免未暂存或未跟踪改动，纯暂存不阻断。任一不满足 ⇒ SKIP 并说明理由；冻结时可用 `--advance-baseline`
  显式越过（人工终审后通道，兼越 ②③；默认显式 `--apply` **永不**推进，零变化
  承诺保持）。SHA 比较归一化（存量存 7 位短 SHA，前缀匹配即同值，
  `sha_matches_prefix` 单源）。

用法：
    python3 refresh_structure.py --root <项目根> [--max-chars N] [--apply] [--chain] [--advance-baseline]
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _support import change_set  # noqa: E402
from _support.layout import LayoutError, load_layout  # noqa: E402
from _support.governance_io import atomic_write_bytes  # noqa: E402
from _support.workflow_plan import strip_fences  # noqa: E402

BEGIN = "<!-- atlas:facts:begin -->"
END = "<!-- atlas:facts:end -->"
DEFAULT_MAX_TOTAL = 9500
DEFAULT_MAX_SPEC = 9400
# 基线自进的本地写盘豁免前缀（写盘面与装配/元数据自身不算"产品侧脏"）
# 「产品侧干净」判据的豁免前缀（F26 基线自进前置④）：这些是 atlas 自己的产物 / 中间产物，
# 不算「未审定的产品侧改动」。
# `.adapter-out/` 必须在内（2026-10-15，issue #8 移动落点后暴露）：它此前位于 `.atlas/`
# 之下、被 `.atlas/` 顺带豁免；移到项目根后若仍不豁免，atlas 自己写的中间目录就会被读成
# 「产品侧有未提交改动」⇒ **基线自进永久冻结**（比原缺陷更难察觉：门不报错，只是再也不前进）。
def clean_exempt_prefixes(root: Path) -> tuple[str, ...]:
    """「产品侧干净」判据的豁免前缀（F26 基线自进前置④）。

    随配置资产根派生：``.atlas/`` / ``.atlas/`` / ``.adapter-out/`` + 所有资产目录；
    默认布局下与旧常量（含 ``product/``）逐字等价。
    """
    lay = load_layout(root)
    prefixes = {".atlas/", ".atlas/", ".adapter-out/"}
    for p in (lay.assets_root, lay.adr_dir, lay.prd_dir, lay.e2e_dir,
              lay.reviews_dir, lay.reports_dir):
        prefixes.add(p.relative_to(root).as_posix() + "/")
    return tuple(sorted(prefixes))
# 适配器四类目（shared/stack-profile.md §3.3）：routes 全局跑一次，域级按 app 各跑一次
ADAPTER_CATEGORIES = ("routes", "api", "models", "tests")
GLOBAL_ADAPTER_CATEGORIES = frozenset({"routes"})
# `.adapter-out/` 的**单一位点 = 项目根**（2026-10-15 统一，issue #8）。
# 适配器产物 / 漂移标记同址——设计档案 `docs/design/structure-ring.md` 的目录树
# 从一开始写的就是项目根，实现却漂到了 `.atlas/spec/structure/` 下 ⇒ 同名两处，现场
# 于是出现「`git status` 里有 `.adapter-out/`，漂移门却说『无 .adapter-out 产物目录』」
# 的自相矛盾（排查者会先怀疑门坏）。统一后该矛盾**构造性消失**。
# 同址由 `tests/test_refresh_facts.py::test_f41_adapter_out_single_location` 钉住。
ADAPTER_OUT_DIRNAME = ".adapter-out"


def adapter_out_dir(root: Path) -> Path:
    """适配器产物 / 漂移标记 / 图谱标记的**共同**落点（项目根，非 spec 目录）。"""
    return root / ADAPTER_OUT_DIRNAME


def log(m: str) -> None:
    print(m)


def die(m: str) -> None:
    print(f"ERROR: {m}", file=sys.stderr)
    sys.exit(1)


def load_meta(root: Path) -> dict | None:
    p = root / ".atlas" / "spec" / "structure" / "_meta.json"
    if not p.is_file():
        return None
    try:
        meta = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        die(f"无法解析 {p}: {e}")
    if not isinstance(meta.get("domains"), list):
        die(f"{p} 缺 domains[]")
    for d in meta["domains"]:
        if not (isinstance(d, dict) and d.get("id") and d.get("globs")):
            die(f"域条目非法（需 id + 非空 globs）: {d!r}")
        ap = d.get("api_paths")
        if ap is not None and (
            not isinstance(ap, list) or any(not isinstance(x, str) or not x.strip() for x in ap)
        ):
            die(f"域条目 api_paths 非法（须为非空字符串列表）: {d!r}")
    return meta


def read_cfg_int(root: Path, key: str, default: int) -> int:
    cfg = root / ".atlas" / "config.yaml"
    if cfg.is_file():
        try:
            m = re.search(rf"^\s*{key}:\s*(\d+)", cfg.read_text(encoding="utf-8"), re.M)
            if m:
                return int(m.group(1))
        except OSError:
            pass
    return default


_LOCAL_DIRTY_SECTION_RE = re.compile(r"^structure:\s*$", re.M)
_LOCAL_DIRTY_KEY_RE = re.compile(r"^[ \t]+local_dirty_paths:\s*$", re.M)
_LOCAL_DIRTY_ITEM_RE = re.compile(r"^[ \t]+-[ \t]*(.*?)[ \t]*$", re.M)


def load_local_dirty_paths(root: Path) -> tuple[str, ...]:
    """`structure.local_dirty_paths` 申报清单 loader（RFC-20261126-01，判据单源）。

    只认 `.atlas/config.yaml`（与 workflow 参数同文件；install 建模板，--update 保留
    已有编辑）。形状：顶层 `structure:` 段下的 `local_dirty_paths:` 块列表
    （`- 条目` 行；`m3`：只在本段内找键，不跨段命中同名缩进键）。语义：条目以
    `/` 结尾 ⇒ 目录前缀匹配；否则全路径精确匹配（`notes.md` 不豁免 `notes.md.bak`，
    评审 M1 负例）。fail-soft：无文件/无键/坏形状 ⇒ 空表（= 现状严格语义，缺省安全）；
    非法条目（空串 / 绝对路径 / 含 `..` 段 / 含反斜杠）⇒ 跳过并 stderr WARN 不反噬。
    """
    cfg = root / ".atlas" / "config.yaml"
    try:
        text = cfg.read_text(encoding="utf-8")
    except OSError:
        return ()
    sec = _LOCAL_DIRTY_SECTION_RE.search(text)
    if not sec:
        return ()
    block_end = re.compile(r"^\S", re.M).search(text, sec.end())
    block = text[sec.end():block_end.start() if block_end else len(text)]
    key = _LOCAL_DIRTY_KEY_RE.search(block)
    if not key:
        return ()
    tail = block[key.end():]
    # 列表体到第一个同段新键（缩进 ≤ 键的非列表行）为止
    stop = re.compile(r"^[ \t]*[^\s\-\[#]", re.M).search(tail.lstrip("\n"))
    if stop:
        tail = tail.lstrip("\n")[:stop.start()]
    entries: list[str] = []
    for raw in _LOCAL_DIRTY_ITEM_RE.findall(tail):
        item = raw.strip()
        if len(item) >= 2 and item[0] == item[-1] and item[0] in "\"'":
            item = item[1:-1].strip()
        if (not item or item.startswith("/") or ".." in item.split("/")
                or "\\" in item):
            print(f"WARN（structure.local_dirty_paths）: 非法条目已忽略：{raw!r}",
                  file=sys.stderr)
            continue
        entries.append(item)
    return tuple(dict.fromkeys(entries))


def declared_dirty_hit(path: str, declared: tuple[str, ...]) -> bool:
    """申报匹配语义单源（RFC-20261126-01 评审 M1）：`/` 结尾=前缀，否则精确。"""
    for entry in declared:
        if entry.endswith("/"):
            if path.startswith(entry):
                return True
        elif path == entry:
            return True
    return False


def body_block(body: str) -> str:
    return f"{BEGIN}\n{body.rstrip()}\n{END}"


def _fact_borders(path: Path, old: str) -> tuple[str, str]:
    """只允许一对有序标记。首次接入的无标记文档整段保留在事实区后。"""
    if BEGIN not in old and END not in old:
        return "", old
    visible = strip_fences(old).splitlines()
    if (old.count(BEGIN) != 1 or old.count(END) != 1 or old.index(BEGIN) > old.index(END)
            or BEGIN not in visible or END not in visible):
        die(f"{path}: 事实区标记必须独占正文行、成对、唯一且顺序正确，拒绝覆盖")
    return old.split(BEGIN, 1)[0], old.split(END, 1)[1]


def merge_preserve(path: Path, fm: str, body: str, *, old: str | None = None) -> str:
    """仅更新生成的 paths 前言和事实块。两侧人工内容逐字节保留。"""
    if old is None:
        old = path.read_bytes().decode("utf-8") if path.is_file() else ""
    prefix, tail = _fact_borders(path, old)
    if fm:
        generated = re.match(r"\A---\r?\npaths:\r?\n(?:  - '[^\r\n]*'\r?\n)*---\r?\n", prefix)
        if generated:
            if generated.group().replace("\r\n", "\n") != fm.rstrip("\n") + "\n":
                prefix = fm.rstrip("\n") + "\n" + prefix[generated.end():]
        elif not prefix.startswith("---"):
            prefix = fm + prefix
    if BEGIN not in old:
        tail = ("\n" if fm else "\n\n") + tail
    return prefix + body_block(body) + tail


def render_tour(root: Path, meta: dict) -> tuple[str, str]:
    product = meta.get("product") or "项目"
    apps = meta.get("apps") or []
    domains = meta.get("domains") or []
    fm = "---\npaths:\n  - '**'\n---\n\n"
    # F29（2026-10-15）：tests 适配器产物的消费落点 = tour.md「项目概况」行
    # （tour 全量重渲不进漂移机制，"告诉 agent 去哪读"的门面文件即天然读者）。
    test_cmds: list[str] = []
    out_dir = adapter_out_dir(root)
    for a in apps:
        name = a.get("name")
        if not name:
            continue
        d = load_adapter(out_dir / "tests" / f"{name}.json")
        if d is None:
            continue
        for it in d.get("items") or []:
            rc = (it.get("run_command") or "").strip()
            if rc and rc not in test_cmds:
                test_cmds.append(rc)
    test_line = (f"\n- 测试运行方式：{'；'.join(f'`{c}`' for c in test_cmds)}"
                 f"（来源：结构适配器 tests.json）\n" if test_cmds else "")
    out = [f"# {product} · 代码导航（codebase tour）", "",
           "> atlas 结构基线蒸馏的**入口索引**——告诉 agent **去哪读**，不复制结构事实正文。刷新基线见 `_meta.json` 的 `baseline`。", "",
           "## 项目概况", "",
           f"- 应用：{'、'.join('`%s`（%s）' % (a.get('name'), a.get('role')) for a in apps) or '—'}",
           f"- 候选域：{len(domains)}",
           test_line.rstrip("\n"), "",
           "## 全局事实（跨域）", "",
           "| 事实 | 出处 |", "|---|---|",
           "| 目录与模块地图 | `.atlas/spec/structure/global/directory-map.md` |",
           "| 全站路由总表 | `.atlas/spec/structure/global/routes.md` |"]
    out += ["",
           "## 域速查表", "",
           "| 域 | 中文名 | 涉及 app | 状态 |", "|---|---|---|---|"]
    for d in domains:
        out.append(f"| `{d['id']}` | {d.get('name', '')} | {'、'.join(d.get('apps') or []) or '—'} | {d.get('status', '')} |")
    out += ["", "> 碰某域代码时，对应 `.atlas/spec/structure/domains/<domain>.md` 会自动注入，含该域结构文档链接。", "",
            "## 维护约定", "",
            "- **事实区**：标记内由 `refresh_structure.py`（显式 `--chain`）刷新。",
            "- **语义区**：标记外内容由结构环语义维护（AI / 人工）。",
            "- 技术栈 / 启动、测试 / 运行见 `_meta.json` 的 `truth_carriers`（缺省为项目根 `README.md`）。"]
    return fm, "".join(l + "\n" for l in out)


def render_domain(root: Path, d: dict) -> tuple[Path, str, str]:
    did = d["id"]
    globs = list(d.get("globs") or [])
    apps = d.get("apps") or []
    fm = "---\npaths:\n" + "".join(f"  - '{g}'\n" for g in globs) + "---\n\n"
    out = [f"# {did} 域 · 结构导航", "", f"> {d.get('name', '')}（{d.get('status', '')}）"]
    if apps:
        out.append(f"- 涉及应用：{'、'.join(apps)}")
    out += ["", "## 改动本域前按需 Read", ""]
    linked = False
    for role in ("current", "legacy"):
        base = root / ".atlas" / "spec" / "structure" / role / did
        files = sorted(base.glob("*.md")) if base.is_dir() else []
        if not files:
            continue
        linked = True
        out += [f"**{role}**", "", "| 文件 | 路径 |", "|---|---|"]
        for f in files:
            out.append(f"| {f.stem} | `.atlas/spec/structure/{role}/{did}/{f.name}` |")
        out.append("")
    if not linked:
        out.append("（本域暂无结构文档）")
    out += ["", "## 使用口径", "",
            "- 结构事实给**现状与契约**；方法签名 / 字段名等细节以**源码为最终真值**。",
            "- 改公共契约（API / 表结构）前，先看跨域影响。",
            "- 任务级深挖：把上表相关的 1–3 份由 `atlas workflow dispatch` 注入派工单。"]
    dst = root / ".atlas" / "spec" / "structure" / "domains" / f"{did}.md"
    return dst, fm, "".join(l + "\n" for l in out)


# ---------------- 事实区自动渲染（C7 / H1 / H2 / D69） ----------------
#
# 合并语义：**按行键的单元格级合并**——适配器只更新「可枚举列」，既有行的「语义列」保留；
# 新增行语义列留空（校验器 WARN 提示补）；消失的行从事实表移除。
# 归属：条目 source_file → 所属 app（最长 path 前缀）→ role；→ 域（最长 glob 命中）；
# 无域命中 → 落 global/<cat>-shared.md。

ROUTES_HEADER = ["应用", "页面/路由", "域", "用途", "关键交互", "实现状态", "来源文件"]
API_HEADER = ["方法", "路径", "用途", "请求要点", "响应要点", "来源模块"]
MODEL_HEADER = ["表/模型", "字段", "类型", "约束/默认", "关系", "枚举"]


# ---- 单元格「写出 ⇒ 读回」不变式（2026-10-16，issue #16；RFC-20261016-01 D85）----
#
# 病根：render_table 只转义裸 `|`，假定单元格单行；适配器给多行取值（类型字面量等）时该
# 行在盘面断成多行 ⇒ parse_rows 丢掉首行（列数不符）、跳过续行（不以竖线开头）⇒① 事实
# 丢行；② old_rows_by_key 读不回该键 ⇒ 每轮刷新都判「新增」⇒ 漂移标记常驻、baseline
# 棘轮永不释放（一个永不收敛的假告警）。
# 定案：写侧单行化（换行 → `<br>`，保留行结构而不是用空格把成员粘起来）+ 渲染即自校。
CELL_NEWLINE_RE = re.compile(r"\r\n|\r|\n")
CELL_BREAK = "<br>"


def cell_text(v) -> str:
    """单元格取值 → 单行文本（换行 → `<br>`）。「写出 ⇒ 读回」不变式的定义式一侧。"""
    return CELL_NEWLINE_RE.sub(CELL_BREAK, str(v if v is not None else ""))


def _norm(s) -> str:
    """行键归一化：`<br>` 与换行**等价**（D85；2026-10-16，issue #16）。

    缺了这条时：适配器原值（真换行）与盘面读回值（`<br>`）归一化后不等 ⇒ 键列含换行时
    `old_rows_by_key` 读不回 ⇒ 与写侧单行化要治的是同一族幻影漂移。
    """
    return " ".join(str(s).replace(CELL_BREAK, " ").split())


def _lit(glob: str) -> int:
    return len(glob.replace("*", "").replace("?", ""))


def _app_prefix(a: dict) -> str | None:
    """`apps[].path` → 项目根相对的路径前缀；`None` = 该 app 不参与归属。

    只有**显式** `"."` / `"./"` 才算「项目根本身」（空前缀认领全部）；`path` 缺失 / `None`
    返回 `None` —— 缺键不是「根」的声明，当成根会让多 app 仓里它认领全部 source_file，
    事实整体错归属（评审 M6）。
    """
    raw = a.get("path")
    if not isinstance(raw, str):
        return None
    p = raw.replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    p = p.strip("/")
    if p in ("", "."):
        return ""
    return p


def app_of(source_file: str, apps: list[dict]) -> dict | None:
    """source_file（项目根相对路径）→ 所属 app：最长路径前缀命中；根路径 app 认领全部。"""
    best, best_len = None, -1
    for a in apps:
        p = _app_prefix(a)
        if p is None:
            continue
        hit = (source_file == p or source_file.startswith(p + "/")) if p else True
        if hit and len(p) > best_len:
            best, best_len = a, len(p)
    return best


# 适配器（api / routes）产出的 `source_file` 常带 `:行号` / `:起-止行号` 后缀，
# 而 domain globs 是纯路径模式；匹配前剥除行号后缀（与 validate_structure 同正则）。
_LINE_SUFFIX_RE = re.compile(r":\d+(?:-\d+)?$")


def _strip_line_suffix(source_file: str) -> str:
    return _LINE_SUFFIX_RE.sub("", (source_file or "").strip())


def _parse_api_path_pattern(raw: str) -> tuple[str | None, str] | None:
    """解析 `domains[].api_paths` 单条模式：`'<METHOD> <glob>'` 或 `'<glob>'`。"""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    parts = s.split(None, 1)
    if len(parts) == 2 and re.fullmatch(r"[A-Za-z]+|\*", parts[0]):
        pat_method = None if parts[0] == "*" else parts[0].upper()
        pat_path = parts[1].strip()
        return (pat_method, pat_path) if pat_path else None
    return None, s


def _domain_of_api_paths(domains: list[dict], *, method: str | None, path: str | None) -> str | None:
    """二级 api 归属（issue #98）：`globs` 未命中时按 `(method, path)` 匹配 `domains[].api_paths`。

    最长字面量优先（同 `_lit`）；含动词前缀优先于同路径无动词；多域最高分打平 ⇒ stderr WARN 并退回 None。
    """
    item_path = (path or "").strip()
    if not item_path:
        return None
    item_method = (method or "").strip().upper()
    matched: list[tuple[str, tuple[int, int]]] = []
    for d in domains:
        did = d.get("id")
        ap = d.get("api_paths")
        if not did or not isinstance(ap, list):
            continue
        dom_best = (-1, -1)
        for raw_pat in ap:
            parsed = _parse_api_path_pattern(raw_pat)
            if parsed is None:
                continue
            pat_method, pat_path = parsed
            if pat_method is not None and item_method != pat_method:
                continue
            if fnmatch.fnmatchcase(item_path, pat_path):
                score = (_lit(pat_path), 1 if pat_method is not None else 0)
                if score > dom_best:
                    dom_best = score
        if dom_best != (-1, -1):
            matched.append((did, dom_best))
    if not matched:
        return None
    top = max(sc for _, sc in matched)
    winners = [did for did, sc in matched if sc == top]
    if len(winners) == 1:
        return winners[0]
    print(
        f"WARN: api {item_method or 'ANY'} {item_path} 命中多个域且 api_paths 优先级打平"
        f"（{', '.join(winners)}）⇒ 落入 shared",
        file=sys.stderr,
    )
    return None


def domain_of(source_file: str, domains: list[dict], *,
              method: str | None = None, path: str | None = None) -> str | None:
    sf = _strip_line_suffix(source_file)
    if sf:
        best, score = None, -1
        for d in domains:
            for g in d.get("globs") or []:
                if fnmatch.fnmatch(sf, g) and _lit(g) > score:
                    score, best = _lit(g), d["id"]
        if best is not None:
            return best
    if path is not None:
        return _domain_of_api_paths(domains, method=method, path=path)
    return None


def load_adapter(p: Path) -> dict | None:
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def parse_rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        body = s[1:-1] if s.endswith("|") else s[1:]
        # 单元格内的 `|` 由 render_table 转义为 `\|`（2026-10-04：字段类型 `datetime | None`
        # 一类含竖线的值曾把行撑成 7 列，被本函数静默丢弃 ⇒ 语义列合并失效 + 漂移误报）
        cells = [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", body)]
        if cells and all(set(c) <= set("-: ") for c in cells):
            continue
        rows.append(cells)
    return rows


def old_rows_by_key(path: Path, header: list[str], keys: list[str]) -> dict:
    if not path.is_file():
        return {}
    m = re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), path.read_text(encoding="utf-8"), re.S)
    if not m:
        return {}
    rows = parse_rows(m.group(1))
    out: dict = {}
    if rows and rows[0] == header:
        for r in rows[1:]:
            if len(r) == len(header):
                k = tuple(_norm(r[header.index(n)]) for n in keys)
                out[k] = dict(zip(header, r))
    return out


def render_table(header: list[str], rows: list[list[str]], *, where: str = "") -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    want: list[list[str]] = []
    for cells in rows:
        # 单行化（D85）：多行取值不得把一行撑成多行——盘面断行就是丢行 + 幻影漂移
        c = [cell_text(x) for x in (list(cells) + [""] * len(header))[: len(header)]]
        want.append([x.strip() for x in c])
        # 单元格内的裸 `|` 转义，保证「写出 ⇒ parse_rows 读回」往返一致（见 parse_rows 注）
        lines.append("| " + " | ".join(x.replace("|", "\\|") for x in c) + " |")
    _selfcheck_round_trip(header, want, lines, where)
    return lines


def _selfcheck_round_trip(header: list[str], want: list[list[str]], lines: list[str], where: str) -> None:
    """渲染即自校（D85 条 3）：对**渲染出的字符串**逐单元格比对，与是否写盘解耦

    （dry-run 同样出品）。取 WARN 不取硬错：本脚本是显式命令，契约规定
    hook 失败只告警、不阻塞任务（`rings/structure/reference.md` §8）。真正会咬的门是
    同名单测——`tests/test_refresh_facts.py` 的往返用例。
    """
    got = parse_rows("\n".join(lines))[1:]          # 去掉表头行
    bad = ""
    if len(got) != len(want):
        bad = f"行数 读回={len(got)} ≠ 渲染前={len(want)}"
    else:
        for i, (g, w) in enumerate(zip(got, want), 1):
            if len(g) != len(header):
                bad = f"第 {i} 行列数 读回={len(g)} ≠ {len(header)}"
                break
            for j, (gc, wc) in enumerate(zip(g, w), 1):
                if gc != wc:
                    bad = f"第 {i} 行第 {j} 列 读回={gc!r} ≠ 期望={wc!r}"
                    break
            if bad:
                break
    if bad:
        print(f"WARN[render_table] 「写出 ⇒ 读回」不变式不成立（{where or '未命名表'}）：{bad}"
              " —— 事实区可能已损坏（丢行 / 幻影漂移）；见 RFC-20261016-01 D85", file=sys.stderr)


def write_facts(path: Path, body_lines: list[str], apply: bool, results: list[dict]) -> None:
    old = path.read_bytes().decode("utf-8") if path.is_file() else ""
    content = merge_preserve(path, "", "\n".join(body_lines), old=old)
    changed = content != old
    results.append({"file": str(path), "changed": changed})
    if apply and changed:
        atomic_write_bytes(path, content.encode("utf-8"))


def merge_cells(old: dict, header: list[str], keys: list[str], enum_cols: set[str], cells: dict) -> list[str]:
    k = tuple(_norm(cells.get(n, "")) for n in keys)
    prev = old.get(k, {})
    return [cells.get(h, "") if h in enum_cols else (prev.get(h) or cells.get(h, "")) for h in header]


def diff_keys(old: dict, new_keys: list[tuple]) -> dict | None:
    """键级漂移：适配器产物相对既有事实表**新增 / 消失**的行键。无增删 ⇒ None。"""
    oldk, newk = set(old), set(new_keys)
    added, removed = sorted(newk - oldk), sorted(oldk - newk)
    if not added and not removed:
        return None
    return {"added": [" ".join(k) for k in added], "removed": [" ".join(k) for k in removed]}


def record_drift(path: Path, old: dict, new_keys: list[tuple], kind: str,
                 results: list[dict], existed: bool) -> None:
    """未登记漂移检测（gates.md §2.2「结构漂移」门，2026-10-04）。

    适配器产物与既有事实表的键级增删 = 源码结构变更未经 apply 登记的信号。
    事实文件此前不存在 = 结构环首建，全量新增是常态，不算漂移。
    只记录不阻断（变更也可能合法——登记语义归收口对账人终审）；
    标记 `.adapter-out/_drift.json` 由 `atlas_check` 的「结构漂移」门行读出。
    """
    if not existed:
        return
    d = diff_keys(old, new_keys)
    if d:
        results.append({"file": str(path), "changed": True, "drift": {"kind": kind, **d}})


def dedup_by_row_key(cell_rows: list[dict], key_cols: list[str]) -> tuple[list[dict], list[tuple]]:
    """**按渲染行键折叠重复行**（2026-10-15 补；D69 的行键级合并以「行键唯一」为前提）。

    为何在渲染层而不是适配器里（同日复核改判，有实测依据）：适配器 `items` 的粒度 =
    **代码里的事实**——同一端点被两个域各调一次是**两条合法事实**，渲染期按 `source_file`
    分域后各自进自己的 `apis.md`（真项目实测：25 个重复（方法,路径）键**全部跨域**，
    零个落进同一张表）。在适配器里按行键全局去重，会把另一个域**唯一**的那条抹掉。
    同一个目标文件内才会出现同键（同域两个模块调同一端点；两个文件声明了同名同字段的
    模型），那里才是折叠点。保留**首个**出现（输入序 = 适配器的确定性排序）。
    """
    out: list[dict] = []
    keys: list[tuple] = []
    seen: set[tuple] = set()
    for cells in cell_rows:
        k = tuple(_norm(cells.get(n, "")) for n in key_cols)
        if k in seen:
            continue
        seen.add(k)
        out.append(cells)
        keys.append(k)
    return out, keys


def _category_facts_exist(base: Path, domains: list[dict], filename: str) -> bool:
    """该类别是否已有事实文件（半成品保护的「首建不拦」判据）：任一 role/域 或 shared 文件存在。"""
    if (base / "global" / ("apis-shared.md" if filename == "apis.md"
                           else "data-models-shared.md")).is_file():
        return True
    for d in domains:
        did = d.get("id")
        if did and any((base / role / did / filename).is_file()
                       for role in ("current", "legacy")):
            return True
    return False


def _confirmed(data: dict | None, coverage_key: str) -> bool:
    """空数组必须有完整扫描声明。缺文件或临时手写的空产物不能授权清空旧表。"""
    return bool(data and data.get("adapter_version")
                and (data.get(coverage_key) or {}).get("skipped") == []
                and (isinstance(data.get("items"), list) or data.get("spec_entry")))


def _include_empty_groups(base: Path, groups: dict, domains: list[dict], filename: str) -> None:
    for domain in domains:
        for role in ("current", "legacy"):
            dom = domain.get("id")
            if dom and (base / role / dom / filename).is_file():
                groups.setdefault((dom, role), [])


def artifact_blocked(data: dict, *, coverage_key: str, profile_key: str, existed: bool,
                     accept_incomplete: bool, declared: bool) -> str | None:
    """半成品保护（issue #92③）：产物不完整 / 类别未声明接线 ⇒ 返回拦截原因，调用方保留既有事实。

    为何要它：`--apply` 只看 `.adapter-out/` 里有没有文件就重写事实区，把对账用的临时产物
    （或 profile 已声明「这类别不接线」时残留的旧产物）放进去，手工精编的语义列会被整表冲掉，
    stderr 只有一句 WARN。判据（任一命中即拦）：
    - `<coverage_key>.skipped` 非空 = 工具覆盖不完整（接线前置未满足）；
    - 产物带 `adapter_version`（真由适配器产出）而 profile 未声明该类别接线 = 接线态与产物矛盾。
    首建（事实文件还不存在）不拦——无可保护，宁可给不完整但可见的表（缺口由 WARN 承载）。
    `--accept-incomplete` = 人工确认「就用这份」，越过拦截并响亮留痕。
    """
    if not existed:
        return None
    cov = data.get(coverage_key) or {}
    skipped = cov.get("skipped") or []
    reason = None
    if skipped:
        reason = (f"{coverage_key}.skipped 非空（{len(skipped)} 个文件 / "
                  f"{cov.get('skipped_items', 0)} 条未产出）")
    elif data.get("adapter_version") and not declared:
        reason = f"stack-profile.adapters 未声明 {profile_key} 接线，但产物由适配器产出"
    elif not (data.get("items") or data.get("spec_entry") or _confirmed(data, coverage_key)):
        reason = "适配器产物为空，保留既有手工事实"
    if reason is None:
        return None
    if accept_incomplete:
        print(f"WARN: {profile_key} 产物不完整（{reason}）——已按 --accept-incomplete 显式接受，"
              "照写事实区", file=sys.stderr)
        return None
    return reason


def render_routes(base: Path, data: dict, apps: list[dict], domains: list[dict], apply: bool,
                  results: list[dict], *, accept_incomplete: bool = False) -> None:
    path = base / "global" / "routes.md"
    enum = {"应用", "页面/路由", "实现状态", "来源文件"}
    existed = path.is_file()
    old = old_rows_by_key(path, ROUTES_HEADER, ["应用", "页面/路由"])
    items = data.get("items") or []
    cov = data.get("route_coverage") or {}
    skipped = cov.get("skipped") or []
    if skipped:
        # 链条模式下适配器 stderr 被 run_chain 收走；缺口在刷新面再响一次（只 WARN，不改行为）。
        print(f"WARN: routes 适配器覆盖不完整（{len(skipped)} 个文件 / "
              f"{cov.get('skipped_items', 0)} 条未产出）——接线前置未满足时不得接线，"
              "登记 _meta.json.adapter_gaps", file=sys.stderr)
        for s in skipped[:5]:
            print(f"  ↳ {s.get('file')}：{s.get('reason')}（{s.get('items', 0)} 条）",
                  file=sys.stderr)
    cell_rows: list[dict] = []
    for it in items:
        sf = it.get("source_file") or ""
        app = app_of(sf, apps)
        cell_rows.append({"应用": (app or {}).get("name") or "—", "页面/路由": it.get("path", ""),
                          "域": domain_of(sf, domains) or "—", "用途": "", "关键交互": "",
                          "实现状态": it.get("status") or "—", "来源文件": sf})
    cds, new_keys = dedup_by_row_key(cell_rows, ["应用", "页面/路由"])
    rows = [merge_cells(old, ROUTES_HEADER, ["应用", "页面/路由"], enum, c) for c in cds]
    write_facts(path, ["# 全站路由总表", "",
                       "> 事实区由 `refresh_structure.py` 从适配器产物刷新；语义列（域/用途/关键交互）保留既有。",
                       "> `实现状态` 仅 landing（`current/`）需要，legacy 用「—」。", ""]
                + render_table(ROUTES_HEADER, rows, where="global/routes.md"), apply, results)
    record_drift(path, old, new_keys, "routes", results, existed)


def role_dir(role: str) -> str:
    return "legacy" if role == "legacy" else "current"


def group_by_domain_role(items: list[dict], apps: list[dict], domains: list[dict],
                         *, use_api_paths: bool = False):
    groups: dict[tuple, list[dict]] = {}
    shared: list[dict] = []
    for it in items:
        sf = it.get("source_file") or ""
        app = app_of(sf, apps)
        dom = (domain_of(sf, domains, method=it.get("method"), path=it.get("path"))
               if use_api_paths else domain_of(sf, domains))
        if dom and app and app.get("role"):
            groups.setdefault((dom, role_dir(app["role"])), []).append(it)
        else:
            shared.append(it)
    return groups, shared


def render_apis(base: Path, items: list[dict], pointers: list[dict], apps: list[dict], domains: list[dict],
                apply: bool, results: list[dict], *, complete: bool = False) -> None:
    enum = {"方法", "路径", "来源模块"}

    def cells(it: dict) -> dict:
        return {"方法": it.get("method", ""), "路径": it.get("path", ""),
                "来源模块": it.get("source_module", ""), "用途": it.get("summary") or "",
                "请求要点": "", "响应要点": ""}

    groups, shared = group_by_domain_role(items, apps, domains, use_api_paths=True)
    if complete:
        _include_empty_groups(base, groups, domains, "apis.md")
    spath = base / "global" / "apis-shared.md"
    sold = old_rows_by_key(spath, API_HEADER, ["方法", "路径"])

    def _merged_prev(domain_old: dict) -> dict:
        """共享旧行作兜底、域文件非空值优先（M331：迁移瞬间也要继承手写语义列）。"""
        merged = {k: dict(v) for k, v in sold.items()}
        for key, row in domain_old.items():
            target = merged.setdefault(key, {})
            for header, value in row.items():
                if value:
                    target[header] = value
        return merged

    for (dom, role), its in sorted(groups.items()):
        path = base / role / dom / "apis.md"
        existed = path.is_file()
        old = old_rows_by_key(path, API_HEADER, ["方法", "路径"])
        cds, new_keys = dedup_by_row_key([cells(it) for it in its], ["方法", "路径"])
        rows = [merge_cells(_merged_prev(old), API_HEADER, ["方法", "路径"], enum, c) for c in cds]
        write_facts(path, [f"# {dom} · 接口清单（{role}）", "",
                           "> 事实区自动渲染；语义列（用途/请求要点/响应要点）保留既有。", ""]
                    + render_table(API_HEADER, rows, where=f"{role}/{dom}/apis.md"), apply, results)
        record_drift(path, old, new_keys, "apis", results, existed)
    pointer_rows = [{"方法": "—", "路径": p.get("spec_entry", ""), "来源模块": p.get("app", ""),
                     "用途": "真相源入口", "请求要点": "", "响应要点": ""} for p in pointers]
    pointer_old = old_rows_by_key(spath, API_HEADER, ["方法", "路径", "来源模块"])
    pcds, pkeys = dedup_by_row_key(pointer_rows, ["方法", "路径", "来源模块"])
    scds0, skeys0 = dedup_by_row_key([cells(it) for it in shared], ["方法", "路径"])
    srows = [merge_cells(pointer_old, API_HEADER, ["方法", "路径", "来源模块"], enum, c)
             for c in pcds]
    srows += [merge_cells(sold, API_HEADER, ["方法", "路径"], enum, c) for c in scds0]
    # 漂移键仍用两列（旧表也是两列）：三列只用于判等/合并，避免假“新增+消失”。
    skeys = [(k[0], k[1]) for k in pkeys] + skeys0
    if srows:
        sexisted = spath.is_file()
        record_drift(spath, sold, skeys, "apis", results, sexisted)
        write_facts(spath, ["# 跨域共享接口 / 真相源入口", "",
                            "> 无 domain globs / api_paths 命中、或 api 为「机器可读描述」指针形态时落此；请在域内引用或补 globs / api_paths。", ""]
                    + render_table(API_HEADER, srows, where="global/apis-shared.md"), apply, results)
    elif (complete or items or pointers) and spath.is_file():
        old_text = spath.read_bytes().decode("utf-8")
        prefix, tail = _fact_borders(spath, old_text)
        if BEGIN in old_text:
            record_drift(spath, sold, [], "apis", results, True)
            if prefix.strip() or tail.strip() or not (items or pointers):
                write_facts(spath, ["# 跨域共享接口 / 真相源入口", "",
                                    "> 无 domain globs / api_paths 命中、或 api 为「机器可读描述」指针形态时落此；请在域内引用或补 globs / api_paths。", ""]
                            + render_table(API_HEADER, [], where="global/apis-shared.md"), apply, results)
            else:
                results.append({"file": str(spath), "changed": True})
                if apply:
                    spath.unlink()


def render_models(base: Path, items: list[dict], apps: list[dict], domains: list[dict],
                  apply: bool, results: list[dict], *, complete: bool = False) -> None:
    enum = set(MODEL_HEADER)

    def cells(it: dict) -> dict:
        return {"表/模型": it.get("table", ""), "字段": it.get("field", ""), "类型": it.get("type", ""),
                "约束/默认": it.get("constraints") or it.get("default") or "",
                "关系": it.get("relation") or "", "枚举": it.get("enum") or ""}

    groups, shared = group_by_domain_role(items, apps, domains)
    if complete:
        _include_empty_groups(base, groups, domains, "data-models.md")
    for (dom, role), its in sorted(groups.items()):
        path = base / role / dom / "data-models.md"
        existed = path.is_file()
        old = old_rows_by_key(path, MODEL_HEADER, ["表/模型", "字段"])
        cds, new_keys = dedup_by_row_key([cells(it) for it in its], ["表/模型", "字段"])
        rows = [merge_cells(old, MODEL_HEADER, ["表/模型", "字段"], enum, c) for c in cds]
        write_facts(path, [f"# {dom} · 数据模型（{role}）", "", "> 事实区自动渲染。", ""]
                    + render_table(MODEL_HEADER, rows, where=f"{role}/{dom}/data-models.md"), apply, results)
        record_drift(path, old, new_keys, "models", results, existed)
    spath = base / "global" / "data-models-shared.md"
    if shared or (complete and spath.is_file()):
        sexisted = spath.is_file()
        sold = old_rows_by_key(spath, MODEL_HEADER, ["表/模型", "字段"])
        scds, skeys = dedup_by_row_key([cells(it) for it in shared], ["表/模型", "字段"])
        # 六列都是适配器机器事实（MODEL_HEADER 全列在 enum 集内），sold 仅表意、
        # 不改变“适配器值优先”的刷新结果；传 {} 会误导读者以为这里会继承手写。
        rows = [merge_cells(sold, MODEL_HEADER, ["表/模型", "字段"], enum, c) for c in scds]
        write_facts(spath, ["# 跨域共享数据模型（无域归属）", "",
                            "> 无 domain globs 命中时落此；请在域内引用或补 globs。", ""]
                    + render_table(MODEL_HEADER, rows, where="global/data-models-shared.md"), apply, results)
        record_drift(spath, sold, skeys, "models", results, sexisted)


def load_adapters_profile(root: Path) -> dict[str, str | None]:
    """读 stack-profile 顶层 `adapters:` 段（`key: value|null`；契约 shared/stack-profile.md §3）。

    与 `_lib.load_apps` 同一手写行级解析口径（不引第三方 YAML）；键闭集 = ADAPTER_CATEGORIES。
    """
    p = load_layout(root).stack_profile
    out: dict[str, str | None] = {}
    if not p.is_file():
        return out
    in_section = False
    for raw in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = re.sub(r"\s+#.*$", "", raw.rstrip())
        s = line.strip()
        if not s:
            continue
        if not line[:1].isspace():
            in_section = s.rstrip(":") == "adapters" and s.endswith(":") or s == "adapters:"
            if in_section and not s.endswith(":"):
                in_section = False  # `adapters: {…}` 行内形态不在本解析范围内
            continue
        if not in_section:
            continue
        m = re.match(rf"^({'|'.join(ADAPTER_CATEGORIES)})\s*:\s*(.+?)\s*$", s)
        if m:
            v = m.group(2).strip().strip("'\"")
            out[m.group(1)] = None if v in ("null", "~", "") else v
    return out


def run_chain(root: Path, meta: dict) -> int:
    """F25 链式收口：按 `stack-profile.adapters` 执行非空适配器（routes 全局一次，
    api/models/tests 按 app 各跑一次；产物路径按 `.adapter-out/` 既有约定）。

    失败语义（拍板，C3）：适配器非零退出 / 声明了适配器名但按契约 §3.3 三级解析失
    败 ⇒ 中止链条、不进 refresh、exit 2；中止前已落盘产物 = 上一轮一致态，残留无害。
    """
    adapters = load_adapters_profile(root)
    if not any(v is not None for v in adapters.values()):
        log("  chain: profile 未声明非空 adapters ⇒ 跳过适配器执行（事实区由 agent 维持）")
        return 0
    out_dir = adapter_out_dir(root)
    apps = [a["name"] for a in (meta.get("apps") or []) if a.get("name")]
    for cat, name in ((c, adapters.get(c)) for c in ADAPTER_CATEGORIES):
        if not name:
            continue
        # 解析顺序（契约 §3.3）：.atlas/adapters/<名> → .atlas/adapters/<名>.py → 目标项目根同名可执行
        script = root / ".atlas" / "adapters" / name
        script_py = Path(f"{script}.py")
        project_root = root / name
        if script_py.is_file():
            cmd = [sys.executable, str(script_py)]
        elif script.is_file():
            cmd = [str(script)]
        elif project_root.is_file():
            cmd = [str(project_root)]
        else:
            print(f"ERROR: chain: 适配器 {cat}={name!r} 解析失败（.atlas/adapters/<名>(.py) 与项目根皆缺）——"
                  "中止链条不进 refresh（先装配 .atlas/adapters）", file=sys.stderr)
            return 2
        if cat in GLOBAL_ADAPTER_CATEGORIES:
            targets: list[tuple[str | None, Path]] = [(None, out_dir / f"{cat}.json")]
        elif not apps:
            log(f"  chain: {cat} 有适配器但 apps 为空 ⇒ 无执行对象，跳过")
            continue
        else:
            targets = [(a, out_dir / cat / f"{a}.json") for a in apps]
        for app, out_path in targets:
            full = list(cmd) + ["--root", str(root)]
            if app is not None:
                full += ["--app", app]
            full += ["--out", str(out_path)]
            r = subprocess.run(full, capture_output=True, text=True)
            if r.returncode != 0:
                tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["(无输出)"]
                print(f"ERROR: chain: 适配器 {cat}{'@' + app if app else ''} exit {r.returncode}：{tail[0]}——"
                      "中止链条不进 refresh", file=sys.stderr)
                return 2
            log(f"  chain {cat}{'@' + app if app else ''} → {out_path.relative_to(root)}")
    return 0


def _git(root: Path, *argv: str) -> tuple[bool, str]:
    try:
        r = subprocess.run(["git", "-C", str(root), *argv], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False, ""
    if r.returncode != 0:
        return False, ""
    return True, r.stdout.strip()


def sha_matches_prefix(cur: str, old: str) -> bool:
    """SHA 双向前缀归一比较（存量存 7 位短 SHA，前缀匹配即同值；F26 语义单源）。"""
    return bool(old) and (cur == old or cur.startswith(old) or old.startswith(cur))


def product_index_digest(root: Path) -> str | None:
    """根仓暂存树（index）摘要（RFC-20270101-01 §2.D1 / #188）。

    `git ls-files -s -z` 枚举**根仓** index 条目（含 stage 列），剔除
    `clean_exempt_prefixes` 命中项（`_meta.json` 自身在 `.atlas/spec/structure/` 下，
    不豁免即摘要自引；与脏面判据同口径），按路径排序后对
    `mode SP oid SP stage TAB path NUL` 序列取 sha256。

    任一条目 stage ≠ 0（未合并索引）、git 取证失败或记录形状不可解析 ⇒ 返回 `None`：
    推进侧不推进（不写 `index_digest: null`），校验侧 FAIL——两条路都不放行。
    root-only：成员仓的结构事实由成员仓自己的 finish 负责（与脏面判据排除成员树根同口径）。
    """
    try:
        pr = subprocess.run(["git", "-C", str(root), "ls-files", "-s", "-z"],
                            capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    if pr.returncode != 0:
        return None
    try:
        prefixes = clean_exempt_prefixes(root)
    except LayoutError:
        return None
    rows: list[tuple[bytes, bytes]] = []
    for rec in pr.stdout.split(b"\0"):
        if not rec:
            continue
        head, sep, raw_path = rec.partition(b"\t")
        fields = head.split(b" ")
        if not sep or len(fields) != 3:
            return None            # 记录形状不可解析 ⇒ 不放行
        mode, oid, stage = fields
        if stage != b"0":
            return None            # 未合并索引 ⇒ 不放行
        path = raw_path.decode("utf-8", "surrogateescape").replace("\\", "/")
        if path.startswith(prefixes):
            continue
        rows.append((raw_path, mode + b" " + oid + b" " + stage + b"\t" + raw_path + b"\0"))
    h = hashlib.sha256()
    for _, line in sorted(rows, key=lambda item: item[0]):
        h.update(line)
    return h.hexdigest()


def baseline_advance_decision(blocked: list[str], *, override: bool) -> str | None:
    """被拦类别（评审 C1）下的 baseline 推进裁决：返回拒绝原因，None = 可推进。

    被拦类别没参与本轮对账 ⇒ 事实区不是「全部对齐当前代码」，自动通道一律不推进
    （否则 finish 的结构事实新鲜度门假 PASS）；只有 `--advance-baseline` 显式人工背书才越。
    """
    if blocked and not override:
        return (f"类别被拦（{'、'.join(blocked)}）未参与本轮对账 ⇒ 不推进"
                "（确要推进需 --advance-baseline 显式人工背书）")
    return None


def maybe_advance_baseline(root: Path, meta: dict, fact_results: list[dict],
                           drifts: list[dict], override: bool) -> None:
    """F26 基线自进（只由 --chain / 显式 --advance-baseline 通道调用）。

    四前置（docstring 与方案 §1.2）：本轮 drift 已写盘（调用时序由 main 保证）/ 零漂移
    （override 显式越过）/ 事实结果非空（override 亦可显式越过，2026-11-22 `RFC-20261122-05`
    —— facts 由 agent 维持、无适配器的空转态仓原本 baseline 永不可达 HEAD，是 finish
    「结构事实新鲜度」前置下唯一可达的重锚出路）/ 产品侧干净（2026-11-26 `RFC-20261126-01`
    收窄：豁免前缀 + `structure.local_dirty_paths` 申报面不算脏——申报消费 loud log 留痕；
    剩余脏面无 override ⇒ 拒推进，有 override ⇒ loud log 列出被忽略面后推进，facts =
    人工背书的 worktree 态）。与 finish 复用以 NUL 分隔的 Git 路径枚举，逐文件检查未跟踪项。
    """
    if drifts and not override:
        log("  baseline: 存在未终审键级漂移 ⇒ 冻结待终审（诚实 ratchet；--advance-baseline 可显式越过）")
        return
    if not fact_results:
        if not override:
            log("  baseline: 无适配器产物参与渲染（空转态）⇒ 不推进（不给半装配态背书；"
                "facts 由 agent 维持的仓可 --advance-baseline 显式背书，RFC-20261122-05）")
            return
        log("  baseline: 空转态（无适配器产物）经 --advance-baseline 显式人工背书 ⇒ 推进")
    ok, cur = _git(root, "rev-parse", "HEAD")
    if not ok:
        log("  baseline: git HEAD 不可得 ⇒ SKIP 推进")
        return
    try:
        entries = change_set.status_entries(root, strict=True)
    except change_set.ScopeError as exc:
        log(f"  baseline: 无法读取工作树状态 ⇒ 不推进（{exc}）")
        return
    dirty = []
    prefixes = clean_exempt_prefixes(root)
    declared = load_local_dirty_paths(root)
    declared_hits: list[str] = []
    for xy, rest in entries:
        if not rest or rest.startswith(prefixes):
            continue
        if len(xy) >= 2 and xy[1] == " ":
            # D2（RFC-20270101-01 §2.D2）：纯暂存（工作树 ≡ index，Y 列为空）不算脏——
            # 与 finish 侧 `_worktree_dirty_paths`（未暂存 ∪ 未跟踪）同口径；
            # 半暂存（Y != ' '）与未跟踪（`??`）仍拦推进。
            continue
        if declared_dirty_hit(rest, declared):
            declared_hits.append(rest)
            continue
        dirty.append(rest)
    if declared_hits:
        # 申报消费必须响亮留痕（评审 C1：申报载体 .atlas/config.yaml 不入库，
        # 人审点 = 本日志 + finish 归档 task.json 的豁免清单行）
        log("  baseline: 申报本地脏面豁免（structure.local_dirty_paths）"
            f"{len(declared_hits)} 条：{' '.join(declared_hits[:5])}"
            + ("…" if len(declared_hits) > 5 else ""))
    if dirty:
        if override:
            log("  baseline: --advance-baseline 显式人工背书 ⇒ 忽略未申报脏面 "
                f"{len(dirty)} 条：{' '.join(dirty[:3])}"
                + ("…" if len(dirty) > 3 else "")
                + "（facts = 人工背书的 worktree 态，RFC-20261126-01）")
        else:
            log(f"  baseline: 产品侧工作树有未提交改动（{dirty[:3]}…）⇒ 不推进"
                "（不给未审定代码背书；确属常驻不打算提交的本地面先申报 "
                "structure.local_dirty_paths，或 --advance-baseline 显式背书）")
            return
    cur = cur.splitlines()[0] if cur else ""
    digest = product_index_digest(root)
    if digest is None:
        log("  baseline: 暂存面摘要不可得（未合并索引 / git 取证失败）⇒ 不推进"
            "（不给不可证的暂存态背书）")
        return
    baseline = meta.get("baseline")
    if not isinstance(baseline, dict):
        baseline = {}
    old_digest = baseline.get("index_digest")
    if isinstance(old_digest, str) and old_digest and old_digest == digest:
        # D1 早退同步：摘要一致即不再改文件——纯 meta 提交（HEAD 前移而暂存面未变）
        # 不触发重复写盘；摘要不等时继续推进、刷新 index_digest（否则 finish 红 ⇒ 重刷
        # 再次早退，形成死循环）。
        log(f"  baseline: 事实摘要已与当前暂存态对齐（{digest[:12]}）⇒ 不重复推进")
        return
    branch = baseline.get("branch") or ""
    if not branch:
        # 2026-12-24（并行 worktree 试点 F3）：branch 只在首建缺省时填、不再每次覆写当前
        # 分支名——多 worktree 并行时各分支名不同会让这份受跟踪文件必冲突（该字段无判据
        # 消费方，仅是记录）。
        ok3, abbrev = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
        branch = abbrev or branch
    meta["baseline"] = {"branch": branch, "commit": cur, "index_digest": digest}
    meta_path = root / ".atlas" / "spec" / "structure" / "_meta.json"
    atomic_write_bytes(meta_path, (json.dumps(meta, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    log(f"  advanced baseline → {cur[:12]} / digest {digest[:12]}（ {_meta_note()}）")


def _meta_note() -> str:
    return ("语义：index_digest = 事实表所描述的暂存态摘要（根仓 index，剔除豁免前缀）；"
            "commit = 推进时 HEAD（记录用）；_meta.json 落其后。"
            "盲区：override 在工作树分叉时推进 ⇒ 摘要锚的是 index 态，事后 git add "
            "分叉文件会改摘要 ⇒ 需再刷一次；若分叉面事后申报进 "
            "structure.local_dirty_paths，则既不算脏也不动摘要（人审豁免语义）")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--max-chars", type=int, default=None, help="每域 L1+L2 上限（默认读 config max_total_chars，缺省 9500）")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--chain", action="store_true",
                    help="链式收口（F25，隐含 --apply）：先执行非空适配器后刷新；任一失败 ⇒ 中止 exit 2")
    ap.add_argument("--advance-baseline", action="store_true",
                    help="显式越过漂移冻结推进 baseline（F26 人工通道；默认仅 --chain 自动推进）")
    ap.add_argument("--accept-incomplete", action="store_true",
                    help="产物覆盖不完整 / 类别未声明接线时仍写事实区（人工确认，留痕）")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    try:
        load_layout(root)
    except LayoutError as exc:
        log(f"FAIL: {exc}")
        return 2
    meta = load_meta(root)
    if meta is None:
        log("SKIP: 缺少 .atlas/spec/structure/_meta.json（结构环尚未首建，跳过结构事实刷新）")
        return 0
    max_total = args.max_chars or read_cfg_int(root, "max_total_chars", DEFAULT_MAX_TOTAL)
    apply = args.apply or args.chain

    # F25 链式先行：适配器产物齐了，本轮事实才拿得到最新代码结构
    if args.chain:
        rc = run_chain(root, meta)
        if rc != 0:
            return rc

    # 标记缺损时整轮停止，不能在发现后一个坏表之前已覆盖前面的事实。
    base = root / ".atlas/spec/structure"
    for pattern in ("tour.md", "domains/*.md", "global/routes.md", "global/apis-shared.md",
                    "global/data-models-shared.md", "*/*/apis.md", "*/*/data-models.md"):
        for path in base.glob(pattern):
            if path.is_file():
                _fact_borders(path, path.read_text(encoding="utf-8"))

    # F27 单遍化：事实区先渲染落盘（apply 时），指针层（L2 链接表）后拼装
    # ⇒ 首建一遍即得完整 L2 链接表。已知语义：预算 die 时事实区已落盘（部分写盘态）。
    fact_results, blocked_categories = refresh_facts(root, meta, apply,
                                                    accept_incomplete=args.accept_incomplete)
    if blocked_categories:
        # 评审 C1：被拦类别没参与本轮对账 ⇒ 事实区不是「全部对齐当前代码」，
        # 不得推进 baseline（否则 finish 的结构事实新鲜度门会假 PASS）。
        log(f"  facts: {len(blocked_categories)} 类被半成品保护拦下（{'、'.join(blocked_categories)}）"
            "——旧事实保留，本轮不对账")
    if fact_results:
        drifts = [r["drift"] for r in fact_results if r.get("drift")]
        for r in fact_results:
            if r.get("drift"):
                continue
            log(f"  facts {'~' if r['changed'] else '='} {r['file']}")
        if drifts:
            log("  ⚠ 结构漂移（未登记键级变更；变更若已走 apply 登记可忽略，否则先补登记）：")
            for d in drifts:
                log(f"    {d['kind']}  +{d['added'][:3]}{'…' if len(d['added']) > 3 else ''}"
                    f"  -{d['removed'][:3]}{'…' if len(d['removed']) > 3 else ''}  ←（键级变更）")
        else:
            log("  facts: 无键级漂移（本轮巧取无漂移态；--chain 会在此后推进 baseline）")
    else:
        drifts = []
        log("  facts: 无 .adapter-out 产物，跳过事实表（由 agent / 适配器维持）")

    outputs: list[tuple[Path, str]] = []
    tour_dst = root / ".atlas" / "spec" / "structure" / "tour.md"
    tour_fm, tour_body = render_tour(root, meta)
    tour = merge_preserve(tour_dst, tour_fm, tour_body)
    outputs.append((tour_dst, tour))

    over = 0
    per_spec_over = 0
    for d in meta["domains"]:
        dst, fm, body = render_domain(root, d)
        merged = merge_preserve(dst, fm, body)
        outputs.append((dst, merged))
        combined = len(tour) + len(merged)
        flag = ""
        if len(merged) > DEFAULT_MAX_SPEC:
            per_spec_over += 1
            flag = "  <-- 超单文件上限"
        if combined > max_total:
            over += 1
            flag += "  <-- L1+L2 超 budget"
        log(f"  {d['id']:<22} L2={len(merged):>5}  L1+L2={combined:>5}{flag}")

    log(f"tour.md L1 = {len(tour)} 字符 ｜ 每域上限 {max_total}")
    if per_spec_over or over:
        die(f"{per_spec_over} 个域超单文件 / {over} 个域 L1+L2 超 budget")

    if apply:
        for path, content in outputs:
            atomic_write_bytes(path, content.encode("utf-8"))
        log(f"[written] {len(outputs)} 个指精准文件")
    else:
        log("(dry-run；加 --apply 写盘)")

    # F26：基线自进只在 --chain（或显式 --advance-baseline）通道且本轮 apply 时发生；
    # 显式 `--apply` 默认永不推进（零变化承诺）。dry-run 不推进。
    # 被拦类别（评审 C1）：自动通道一律不推进；只有 `--advance-baseline` 显式人工背书才越，
    # 且必须点名被拦类别（facts = 人工背书的 worktree 态）。
    _refuse = baseline_advance_decision(blocked_categories, override=args.advance_baseline)
    if _refuse:
        log(f"baseline: {_refuse}")
    elif apply and (args.chain or args.advance_baseline):
        if blocked_categories:
            log(f"baseline: --advance-baseline 显式人工背书 ⇒ 越过被拦类别 "
                f"{'、'.join(blocked_categories)} 推进（facts = 人工背书的 worktree 态）")
        maybe_advance_baseline(root, meta, fact_results, drifts, args.advance_baseline)
    elif not apply and args.advance_baseline:
        log("baseline: dry-run 不推进（--apply 后重跑生效）")
    return 0


def refresh_facts(root: Path, meta: dict, apply: bool, *,
                  accept_incomplete: bool = False) -> tuple[list[dict], list[str]]:
    """事实区自动渲染（适配器产物 → atlas:facts 区；产物路径见 render_* 家族）。

    返回 `(results, blocked)`；调用方由 results 派生 drifts（本轮最新判定，绝不读上轮遗留
    标记——F26 前置①）。`blocked` = 被半成品保护拦下、本轮**未参与对账**的类别名
    （评审 C1/M1）：这些类别的旧事实仍在盘上，不能拿「本轮没算出漂移」当成「没有漂移」。
    半成品保护（issue #92③）在**类别入口**统一判：任一产物不完整 / 该类别未声明接线 ⇒
    整类不写盘、保留既有事实（同一类别的域文件来自同一批产物，逐域判会写出半张表）。
    """
    base = root / ".atlas" / "spec" / "structure"
    out_dir = adapter_out_dir(root)
    if not out_dir.is_dir():
        return [], []
    apps = meta.get("apps") or []
    domains = meta.get("domains") or []
    results: list[dict] = []
    adapters_declared = load_adapters_profile(root)

    def declared(cat: str) -> bool:
        return bool(adapters_declared.get(cat))

    routes = load_adapter(out_dir / "routes.json")
    blocked: list[str] = []
    if routes is None and declared("routes"):
        blocked.append("routes")
        print("WARN: routes 产物缺失或不可读", file=sys.stderr)
    if routes is not None:
        why = artifact_blocked(routes, coverage_key="route_coverage", profile_key="routes",
                               existed=(base / "global" / "routes.md").is_file(),
                               accept_incomplete=accept_incomplete, declared=declared("routes"))
        if why:
            blocked.append("routes")
            if not routes.get("items"):
                log(f"WARN: {why}")
            print(f"WARN: routes 产物不可用（{why}）⇒ 保留既有事实不写盘；"
                  "确认要用这份产物加 --accept-incomplete", file=sys.stderr)
        else:
            render_routes(base, routes, apps, domains, apply, results,
                          accept_incomplete=accept_incomplete)
            if not accept_incomplete and (routes.get("route_coverage") or {}).get("skipped"):
                blocked.append("routes")

    api_items: list[dict] = []
    api_pointers: list[dict] = []
    model_items: list[dict] = []
    # 覆盖缺口（RFC-20261214-02 R7/R8）：链条模式用 capture_output 收走适配器 stderr，
    # 缺口在这里再响一次（与 render_routes 同款；只 WARN，不改行为）。
    coverage_gaps: list[tuple[str, dict]] = []
    api_blocked: list[str] = []
    model_blocked: list[str] = []
    api_complete = model_complete = bool(apps)
    for a in apps:
        name = a.get("name")
        if not name:
            continue
        d = load_adapter(out_dir / "api" / f"{name}.json")
        api_complete = api_complete and _confirmed(d, "api_coverage")
        if d is None and declared("api"):
            api_blocked.append(f"api/{name}：产物缺失或不可读")
        if d is not None:
            if d.get("items"):
                api_items.extend(d["items"])
            elif d.get("spec_entry"):
                api_pointers.append({"app": name, "spec_entry": d["spec_entry"]})
            if (d.get("api_coverage") or {}).get("skipped"):
                coverage_gaps.append((f"api/{name}", d["api_coverage"]))
            why = artifact_blocked(d, coverage_key="api_coverage", profile_key="api",
                                  existed=_category_facts_exist(base, domains, "apis.md"),
                                  accept_incomplete=accept_incomplete, declared=declared("api"))
            if why:
                api_blocked.append(f"api/{name}：{why}")
        m = load_adapter(out_dir / "models" / f"{name}.json")
        model_complete = model_complete and _confirmed(m, "models_coverage")
        if m is None and declared("models"):
            model_blocked.append(f"models/{name}：产物缺失或不可读")
        if m is not None:
            if m.get("items"):
                model_items.extend(m["items"])
            if (m.get("models_coverage") or {}).get("skipped"):
                coverage_gaps.append((f"models/{name}", m["models_coverage"]))
            why = artifact_blocked(m, coverage_key="models_coverage", profile_key="models",
                                  existed=_category_facts_exist(base, domains, "data-models.md"),
                                  accept_incomplete=accept_incomplete, declared=declared("models"))
            if why:
                model_blocked.append(f"models/{name}：{why}")
    for label, cov in coverage_gaps:
        print(f"WARN: {label} 适配器覆盖不完整（{len(cov['skipped'])} 个文件 / "
              f"{cov.get('skipped_items', 0)} 条未产出）——接线前置未满足时不得接线，"
              "登记 _meta.json.adapter_gaps", file=sys.stderr)
        for s in cov["skipped"][:5]:
            print(f"  ↳ {s.get('file')}：{s.get('reason')}（{s.get('items', 0)} 条）",
                  file=sys.stderr)
    if api_blocked:
        blocked.append("api")
        print("WARN: api 产物不可用（" + "；".join(api_blocked) + "）⇒ 保留既有接口事实不写盘；"
              "确认要用这份产物加 --accept-incomplete", file=sys.stderr)
    else:
        render_apis(base, api_items, api_pointers, apps, domains, apply, results,
                    complete=api_complete)
    if model_blocked:
        blocked.append("models")
        print("WARN: models 产物不可用（" + "；".join(model_blocked) + "）⇒ 保留既有数据模型事实"
              "不写盘；确认要用这份产物加 --accept-incomplete", file=sys.stderr)
    else:
        render_models(base, model_items, apps, domains, apply, results, complete=model_complete)
    # 首建允许展示部分成果，但有缺口时同样不能自动推进基线。
    if not accept_incomplete:
        for label, _ in coverage_gaps:
            category = label.split("/", 1)[0]
            if category not in blocked:
                blocked.append(category)

    # 漂移标记（gates.md §2.2「结构漂移」门）：只反映**最近一次 --apply 刷新**——
    # 有键级增删 ⇒ 写标记（并追加 history 供收口对账）；无 ⇒ 清除。dry-run 只打印不写盘。
    # **有类别被拦时不得清标记**（评审 M1）：被拦类别没参与本轮对账，「本轮没算出漂移」
    # 不等于「没有漂移」，清了就是结构漂移门假绿。
    drifts = [r["drift"] for r in results if r.get("drift")]
    marker = out_dir / "_drift.json"
    if apply:
        out_dir.mkdir(parents=True, exist_ok=True)
        if drifts:
            payload = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "drifts": drifts,
                       "blocked": blocked}
            marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            with open(out_dir / "_drift-history.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
        elif blocked:
            # 无新漂移但类别被拦：保留旧标记并记下本轮被拦类别（旧标记不存在则不必造）
            if marker.exists():
                try:
                    old = json.loads(marker.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    old = {"drifts": []}
                old["blocked"] = blocked
                old["blocked_note"] = "本轮这些类别被拦、未参与对账 ⇒ 既有漂移不予清除"
                marker.write_text(json.dumps(old, ensure_ascii=False, indent=2), encoding="utf-8")
        elif marker.exists():
            marker.unlink()
    return results, blocked


if __name__ == "__main__":
    sys.exit(main())
