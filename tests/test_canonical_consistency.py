#!/usr/bin/env python3
"""canonical 内**跨文件自洽**（`3509 §B111`，批 6 第 11 项）。

为什么单独一个文件：批 1（E1 契约面）与批 5 的复核都证明「canonical ↔ canonical」这条线上
**没人看** —— `shared/single-source.md` 的 testid 真相源与 `rings/e2e` 相反、`apply/reference.md`
第 29 行说「可临时启用原型环」而第 9 行说「环已移除」、模板的 `prototype:` 段头被删而两个子键
变成孤儿挂在相邻段下。三类都属「文本之间互相否定」，而 canonical 装配面这条对账面照不到它们。

判据（全部可机器判；`scan()` 现含 ①–⑤、⑦ 与 ⑧）——编号 ⑥ 已给「调度门」单独登记（`check_gates_gates_are_scheduled`，gates.md 2.2 引用为「判据⑥」）：

  1. **环引用自明**：文本里的 `rings/<x>/`，若 `<x>` 不是现存环 ⇒ **该行必须带退役/历史标记**
     （否则就是「活口径引用已删环」——批次 1/5 缺陷的本体）；
  2. **模板键 ⊆ 契约字段**：`templates/stack-profile.yaml` 的段与子键必须是
     `shared/stack-profile.md` §2 声明过的（实测缺陷：孤儿键 `base_url` / `review` 挂在相邻段下）；
  3. **shared 互引可达**：canonical 里引用的 `shared/<x>.md` 必须存在。

**显式盲区**（已写进 `shared/gates.md`）：**契约正文的语义自洽**机器判不了（例：「第 29 行与第 9 行
互相否定」需要读懂句意）⇒ 归人（`shared/closeout.md` 步骤 1 门自检 + 独立复核）。

变异证明：M7 契约里写一个**不带标记**的幽灵环引用 ⇒ 红；M8 模板加一个契约未声明的子键 ⇒ 红；
M9 契约里引用一个不存在的 shared 文件 ⇒ 红；M20′/M23′/M24′ 派生占位写回旧值 ⇒ 红
（M24′ 吸收 M10：逐文件用例数量具按 AST 实收口径，不数字符串里的幽灵 `def test_`）；
M22′ 2.2 校验器数与 `VALIDATORS` 长度不符 ⇒ 红。
"""
from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]

# 判据⑧（D185）：`skills/*/SKILL.md` 字符预算。预算写在测试侧，不读被审文件。
SKILL_BUDGET_CHARS = 20000

# 退役 / 历史标记：出现这些词的行，允许引用已删环（引用的语境本身说明了它是历史）
RETIRE_MARKS = ("已退役", "退役", "已删", "删除", "已作废", "作废", "已移除", "历史", "冻结", "E1")
# 注意：**不得**把「原」「当时」当标记 —— `原型` 一词包含「原」⇒ 会把活口径引用放行（实测踩到）。
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache"}
TEXT_EXT = {".md", ".sh", ".py", ".yaml", ".yml", ".json"}


def _tracked_rel_paths() -> list[str] | None:
    """`git ls-files` 的 index 集合（相对 PKG_ROOT）；非 git 环境返回 None。

    未跟踪目录不进版本库、也不随包分发，不能进 canonical 的扫描面：否则同一份仓在
    「本地有分析产物 / 没有」两种状态下会给出不同的门禁结论（2026-12-01 实测）。
    非 git 环境（副本态 / 最小夹具）沿用全目录扫描（与 `check_pin_implementation` 同口径）。
    """
    if not (PKG_ROOT / ".git").exists():
        return None
    try:
        proc = subprocess.run(["git", "ls-files", "-z"], cwd=PKG_ROOT,
                              capture_output=True, check=False)
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return [rel for rel in proc.stdout.decode("utf-8", "surrogateescape").split("\0") if rel]


def canonical_text_files() -> list[Path]:
    rels = _tracked_rel_paths()
    if rels is None:
        out: list[Path] = []
        for p in PKG_ROOT.rglob("*"):
            if not p.is_file() or p.suffix not in TEXT_EXT:
                continue
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            out.append(p)
        return sorted(out)
    return sorted(PKG_ROOT / rel for rel in rels
                  if (PKG_ROOT / rel).suffix in TEXT_EXT and (PKG_ROOT / rel).is_file())


def actual_rings() -> set[str]:
    d = PKG_ROOT / "rings"
    return {p.parent.name for p in d.glob("*/reference.md")} if d.is_dir() else set()


def ring_refs() -> list[dict]:
    out: list[dict] = []
    for f in canonical_text_files():
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in re.finditer(r"rings/([a-z0-9-]+)/", line):
                out.append({"file": f.relative_to(PKG_ROOT).as_posix(), "line": i,
                            "ring": m.group(1), "text": line})
    return out


def check_ring_refs_self_marking() -> dict:
    rings = actual_rings()
    # #103：产品事实环由 prd 改名为 facts；历史文本里的 rings/prd/ 是旧名（目录已不存在），
    # 只在 facts 环存在时按「已改名」放行，不引入任意幽灵环豁免。
    renamed = {"prd": "facts"} if "facts" in rings else {}
    refs = ring_refs()
    if not rings or not refs:
        return {"check": "环引用自明", "ok": False, "skip": False,
                "detail": "未扫到环目录或环引用 —— 判据失效，fail-closed"}
    bad = [f"{r['file']}:{r['line']} → rings/{r['ring']}/（该行无退役标记）"
           for r in refs
           if r["ring"] not in rings and r["ring"] not in renamed
           and not any(mk in r["text"] for mk in RETIRE_MARKS)]
    return {"check": "环引用自明", "ok": not bad, "skip": False,
            "detail": ("；".join(bad[:5]) + "（引用已删环的行必须写明退役/历史）" if bad
                       else f"{len(refs)} 处环引用全部自明（现存环或带退役标记）")}


def contract_sections() -> dict[str, set[str]]:
    """`shared/stack-profile.md` §2 的「段 → 该段声明过的字段 token」。"""
    text = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    sec = text.split("## 2. 字段契约", 1)[1].split("\n## 3.", 1)[0]
    out: dict[str, set[str]] = {}
    for part in re.split(r"^### ", sec, flags=re.M)[1:]:
        head, _, body = part.partition("\n")
        m = re.search(r"`([A-Za-z0-9_]+)", head)
        if not m:
            continue
        out.setdefault(m.group(1), set()).update(re.findall(r"`([A-Za-z0-9_.-]+)`", head + body))
    return out


def template_structure() -> dict[str, list[str]]:
    """`templates/stack-profile.yaml` 的「顶层段 → 子键」（注释行跳过）。"""
    out: dict[str, list[str]] = {}
    cur: str | None = None
    for raw in (PKG_ROOT / "templates" / "stack-profile.yaml").read_text(encoding="utf-8").splitlines():
        if raw.lstrip().startswith("#"):
            continue
        line = raw.split(" #", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line[:1].isspace():
            m = re.match(r"^([a-z_]+):", line)
            cur = m.group(1) if m else None
            if cur:
                out.setdefault(cur, [])
            continue
        if cur:
            m = re.match(r"^\s+(?:-\s+)?([a-z_]+):", line)
            if m:
                out[cur].append(m.group(1))
    return out


def check_template_keys() -> dict:
    sections = contract_sections()
    tpl = template_structure()
    if not sections or not tpl:
        return {"check": "模板键 ⊆ 契约字段", "ok": False, "skip": False,
                "detail": "未解析出契约段或模板段 —— 判据失效，fail-closed"}
    bad: list[str] = []
    for seg, keys in tpl.items():
        if seg not in sections:
            bad.append(f"模板有契约未声明的段 `{seg}:`")
            continue
        for k in keys:
            if k not in sections[seg]:
                bad.append(f"`{seg}.{k}` 不在契约 §2 的该段字段里")
    return {"check": "模板键 ⊆ 契约字段", "ok": not bad, "skip": False,
            "detail": ("；".join(bad[:5]) if bad
                       else f"{len(tpl)} 段 / {sum(len(v) for v in tpl.values())} 键全部在契约 §2 声明过")}


def check_contract_field_refs() -> dict:
    """**契约引用的 `stack-profile` 字段必须在 §2 声明过**（反向判据，`3509 §129`）。

    判据② 是单向的「模板键 ⊆ 契约字段」，挡不住反向缺口 —— 实测：`rings/e2e/reference.md` §5.7
    引用了 `e2e.seed.hook`，而字段契约 `shared/stack-profile.md` §2 的 `e2e` 表里**没有 `seed`**
    （同轮的兄弟字段 `app_login` 在契约 + 模板 + 产品三处都有）。⇒ 反向也要判。
    """
    contract = (PKG_ROOT / "shared" / "stack-profile.md").read_text(encoding="utf-8")
    sections = contract_sections()
    refs: dict[str, set[str]] = {}
    for f in canonical_text_files():
        if f.name == "stack-profile.md":
            continue
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        # `DESIGN.md` §12（决策记录）**整节自声明为历史**（表头写明「保留原文，供追溯」）⇒ 整节豁免；
        # 其余位置按「退役语境」逐行判（与判据① 同规则）。
        hist = range(0, 0)
        if f.name == "DESIGN.md":
            try:
                a = next(i for i, l in enumerate(lines) if l.startswith("## 12. 决策记录"))
                b = next(i for i, l in enumerate(lines) if l.startswith("## 13."))
                hist = range(a, b)
            except StopIteration:
                hist = range(0, 0)
        for i, line in enumerate(lines, 1):
            if (i - 1) in hist:
                continue
            if any(mk in line for mk in RETIRE_MARKS):
                continue
            for m in re.finditer(r"`(e2e|adapters|apps|prototype)\.([a-z_]+)(?:\.[a-z_]+)?`", line):
                # 排除**文件名**（如 `shared/layout.md` 会被上面的正则读成 段=layout / 字段=md）
                if m.group(2) in ("md", "py", "json", "yaml", "yml", "sh", "ts", "tsx", "js", "txt"):
                    continue
                refs.setdefault(f"{m.group(1)}.{m.group(2)}", set()).add(
                    f"{f.relative_to(PKG_ROOT).as_posix()}:{i}")
    bad: list[str] = []
    for ref, where in sorted(refs.items()):
        seg, _, name = ref.partition(".")
        if seg not in sections or name not in sections[seg]:
            bad.append(f"`{ref}`（{sorted(where)[0]}）被引用但 §2 未声明")
    return {"check": "契约字段引用可达（反向）", "ok": not bad, "skip": False,
            "detail": ("；".join(bad[:5]) + "（契约引用的字段必须在 `shared/stack-profile.md` §2 声明，"
                       "退役语境除外）" if bad
                       else f"{len(refs)} 处字段引用全部在 §2 声明过（退役语境已排除）")}


def check_shared_refs() -> dict:
    files = {p.name for p in (PKG_ROOT / "shared").glob("*.md")}
    if not files:
        return {"check": "shared 互引可达", "ok": False, "skip": False,
                "detail": "shared/ 下无 .md —— 判据失效，fail-closed"}
    refs: dict[str, list[str]] = {}
    for f in canonical_text_files():
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            # 退役 / 历史语境的引用不算活引用（与本文件 check ① 环引用同一口径）：
            # 决策记录里 `~~D71~~ 【已退役】…shared/knowledge.md` 是合法的历史留痕。
            if any(mk in line for mk in RETIRE_MARKS):
                continue
            for m in re.finditer(r"(?:\.atlas/)?shared/([a-z0-9-]+\.md)", line):
                refs.setdefault(m.group(1), []).append(f"{f.relative_to(PKG_ROOT).as_posix()}:{i}")
    bad = [f"{r}（被 {len(w)} 处引用，例：{w[0]}）" for r, w in sorted(refs.items()) if r not in files]
    return {"check": "shared 互引可达", "ok": not bad, "skip": False,
            "detail": ("；".join(bad[:5]) if bad
                       else f"{len(refs)} 个被引用的 shared 文件全部存在（共 {len(files)} 份）")}


def _collected_test_count(pf: Path) -> int:
    """pytest 实收口径的用例数：模块顶层 `test_*` 函数（本套件无 `Test*` 类 / parametrize）。

    不得用 `^def test_` 正则——坏输入 fixture 把被测写法整文件内嵌进三引号字符串
    （`tests/test_backend_abi_v2.py` 即如此），正则会数进永不收集的幽灵用例。
    """
    n = 0
    for node in ast.parse(pf.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            n += sum(1 for m in node.body
                     if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and m.name.startswith("test_"))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            n += 1
    return n


def check_registry_counts() -> dict:
    """**门总账的状态/清单对账**（计数类已改派生占位，判据见 `check_ledger_tokens`）。

    2026-09-28 独立审计的教训是「写死计数无对账」，当时用固定句式白名单兜底；但白名单
    只认写法、不认事实（2026-11-17 实测：同一事实的其它副本 77 vs 80 不被锁、句式漂移后
    「移除后 N/N」与「当前 N)」静默 0 命中）。现分工：计数进 `〔数:key=value〕` 由
    `check_ledger_tokens` 判；本判据只留不可派生的两类——`DESIGN.md §13` 禁状态词、
    校验器清单集合对账。
    """
    # `install.py` 是**源包专属件**（不装配进 `.atlas/`）⇒ 副本态跳过该子项（显式，不静默）。
    # 2026-11-03（RFC-20261103-04 第 4 步）：自检声明随装配单源迁至 install.py（`c(...)`）。
    install_file = PKG_ROOT / "install.py"
    install = install_file.read_text(encoding="utf-8") if install_file.is_file() else ""
    bad: list[str] = []
    # 计数类判据已移交派生占位（`〔数:key=value〕`，判据见 `check_ledger_tokens`）：
    # 固定句式白名单只认写法、不认事实，实测漏掉「同一事实的其它副本」（77 vs 80、
    # 移除后 N/N 句式漂移后静默 0 命中）。本节只留两类不可派生的对账。
    # 状态复述必漂（`3509 §126` 审计教训）：DESIGN.md §13 只准放指针，不得写推进状态。
    # `DESIGN.md` 与 `install.sh` 同为**源包专属件**（不装配进 `.atlas/`）⇒ 副本态显式跳过。
    design_file = PKG_ROOT / "DESIGN.md"
    design = design_file.read_text(encoding="utf-8") if design_file.is_file() else ""
    if design:
        sec13 = design.split("## 13. 待实现事项", 1)[-1].split("\n## 14.", 1)[0]
        for w in ("未落地", "落地未做", "尚无批次号", "已落地"):
            if w in sec13:
                bad.append(f"DESIGN.md §13 出现推进状态词「{w}」（本节只准放指针，状态归 `3509` 批 6 登记）")
    # 同一类：DESIGN.md 的校验器**清单内容**对账（计数已改派生占位，不再按数字判）。
    # 必须 = `validators/validate_*.py` 文件名集合 —— 原判据只数个数，数量对、清单漏列一个
    # 名字照样绿（「数量对、内容错」是计数门唯一能骗过它的形态）。
    vm2 = re.search(r"`validate_\{([^}]*)\}\.py`", design)
    if vm2:
        listed = {x.strip() for x in vm2.group(1).split(",") if x.strip()}
        actual = {p.stem[len("validate_"):] for p in (PKG_ROOT / "validators").glob("validate_*.py")}
        miss, extra = sorted(actual - listed), sorted(listed - actual)
        if miss or extra:
            bad.append(f"DESIGN.md 校验器清单与实况不符：漏列={miss} 多列={extra}")
    skips = []
    if not install:
        skips.append("副本态无 `install.py` ⇒ 自检相关子项跳过")
    if not design:
        skips.append("副本态无 `DESIGN.md` ⇒ §13 状态词与清单子项跳过")
    skipped = ("；" + "；".join(skips) + "（都不是通过）") if skips else ""
    return {"check": "门总账状态/清单对账", "ok": not bad, "skip": False,
            "detail": ("；".join(bad) + "（复述状态/清单必须随实况改，`3509 §125`）" if bad
                       else f"§13 无状态词、校验器清单一致；计数类已改派生占位（见 check_ledger_tokens）{skipped}")}


def check_ledger_tokens() -> dict:
    """**派生数字占位 ⇔ 唯一源**（`shared/gates.md` / `DESIGN.md`）。

    判据从「手抄数字与实况一致」改为「重渲染后逐字节不变」：正文只准出现
    `〔数:key=value〕`，value 必须等于 `scripts/ledger_snapshot.derive` 的输出。
    与句式白名单的差别：机器认 key 不认写法，新增数字只要登记成键就自动被覆盖；
    缺源/未知键由生成器响亮失败（不静默 0、不静默放过）。
    2026-11-21 复盘 R1/L1 增补裸数字 lint（M194）：忘了登记占位的「器/校验器族」
    裸计数也判红——占位门对没登记的散文第二副本原本天然免疫。
    """
    import sys as _sys
    scripts = str(PKG_ROOT / "scripts")
    if scripts not in _sys.path:
        _sys.path.insert(0, scripts)
    from ledger_snapshot import SnapshotError, derive, lint_bare_numbers, rewrite

    bad: list[str] = []
    try:
        facts = derive(PKG_ROOT)
    except SnapshotError as e:
        return {"check": "派生数字占位对账", "ok": False, "skip": False, "detail": str(e)}
    for p in [PKG_ROOT / "shared" / "gates.md", PKG_ROOT / "DESIGN.md",
              *sorted((PKG_ROOT / "docs" / "map").glob("*.md"))]:
        if not p.is_file():
            continue  # 副本态缺件（与本节其它子项同口径，非通过）
        rel = p.relative_to(PKG_ROOT).as_posix()
        try:
            _new, drifts = rewrite(p.read_text(encoding="utf-8"), facts)
        except SnapshotError as e:
            bad.append(f"{rel}：{e}")
            continue
        bad += [f"{rel}〔数:{key}〕写 {old} ≠ 源 {new}" for key, old, new in drifts]
    # 裸数字 lint（2026-11-21 复盘 R1/L1，M194）：占位门只认已登记的 `〔数:〕`，
    # 忘了登记的散文第二副本天然免疫——lint 把那一向补上（器/校验器族）。
    bad += [f"裸计数 {v}" for v in lint_bare_numbers(PKG_ROOT)]
    return {"check": "派生数字占位对账", "ok": not bad, "skip": False,
            "detail": "；".join(bad) if bad
            else "占位全部等于唯一源（`ledger_snapshot.derive`）"}


# ------------------------------------------------------------------ 判据 ⑦（D79 ③）

# **D77 否决面词汇钉 —— 治标面**（2026-10-15）。语义自洽机器判不了（gates 2.6 同行的
# 显式盲区），但「已发生的宣称腐面」可以钉死复现：被否/被收窄的能力词（黑名单）再出现在
# 活语境里即红，倒逼宣称 sweep。**白名单局限**与 `check_registry_counts` 相同
# （本文件 docstring）：换写法就漂 ⇒ sweep 是双闸——新被否裁决必须同批把否决词登记进来。
VETO_WORDS = ("Leiden", "拓扑聚类", "自动归域", "端点到模型", "阻断全仓",
              "三问语义机器判", "确认行自动补写",
              "派生步骤文件", "业务面逐条告警",
              "单 JSON 锁", "claim 入 git",
              "不碰业务实现", "实现过程仍不介入", "不介入实现过程",
              # D225（#87）：拆卡触发行收窄为旧清单后的否决面
              "按排版拆卡", "按标记自动拆卡",
              # D229（RFC-20261221-02）：需求拆分声明 split.md 取代旧自由勾选清单通道
              "旧清单通道",
              # D242（RFC-20261230-01，issue #157/#159/#160）：合并后快检归因与 §15 投递状态宣称收窄
              "红时当场出声并给出撤销提示", "静默上报", "已沉淀现场", "红 ⇒ 退出 1 并给撤销提示")
# 豁免锚**局部自持**：只认否决判据编号（D77/D78——收窄/否决后的行必须回锚它们）。
# **不得并入 `RETIRE_MARKS`**：那个元组被判据 ①/③/⑤ 共享，把「已收窄」一类词塞进去
# 会让活语境行顺带豁免幽灵环引用 / 幽灵 shared 引用（同元组串门）。
VETO_EXEMPT_ANCHORS = ("D77", "D78", "D138", "D139", "D140")


def _veto_scan_files() -> list[Path]:
    """判据⑦ 扫面 = git 跟踪的**源 md**：`docs/**.md`（排除 `.vitepress` 构建产物）、
    `shared/**.md`、顶层 `README.md`。

    收窄到这里有两个理由：① 本文件的 `rglob` **不认 .gitignore**（SKIP_DIRS 只有
    `__pycache__/.git/.pytest_cache`），`docs/.vitepress/dist/` 编译产物含全部正文
    文案 ⇒ 全仓扫会让判据随有无 dist 漂移（不可复现）；② `rings`、`apply`、`patches`
    三个目录不扫 = **显式盲区**（它们是消费契约正文的地方，由 closeout 宣称 sweep
    承担）。"""
    out: list[Path] = []
    docs = PKG_ROOT / "docs"
    if docs.is_dir():
        out += [p for p in docs.rglob("*.md") if ".vitepress" not in p.parts]
    out += sorted((PKG_ROOT / "shared").glob("*.md"))
    readme = PKG_ROOT / "README.md"
    if readme.is_file():
        out.append(readme)
    return sorted(out)


def check_veto_word_pins() -> dict:
    files = _veto_scan_files()
    if not files:
        return {"check": "D77 否决面词汇钉（治标）", "ok": False, "skip": False,
                "detail": "未扫到任何源 md —— 判据失效，fail-closed"}
    bad: list[str] = []
    for f in files:
        try:
            rel = f.relative_to(PKG_ROOT).as_posix()
        except ValueError:  # 包根外路径（喂坏输入测试注入 tmp 文件）⇒ 用全路径报
            rel = str(f)
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if any(a in line for a in VETO_EXEMPT_ANCHORS):
                continue
            hit = [w for w in VETO_WORDS if w in line]
            if hit:
                bad.append(f"{rel}:{i} 含 {'/'.join(hit)}"
                           "（被否/收窄能力词出现在活语境；收窄须回锚 D77/D78 或改写）")
    return {"check": "D77 否决面词汇钉（治标）", "ok": not bad, "skip": False,
            "detail": ("；".join(bad[:6]) + "（被否能力词不得在活语境宣称；换写法会漂，"
                       "钉 = 治标面，语义自洽归人）" if bad
                       else f"D77 否决面词汇钉干净（扫 {len(files)} 个源 md；"
                            "rings、apply、patches 三目录不扫 = 显式盲区，归 closeout sweep）")}


def check_skill_budget() -> dict:
    """判据⑧（D185）：每个 `skills/*/SKILL.md` 的字符数必须 `< SKILL_BUDGET_CHARS`。

    预算常量写在本文件，**不从被审 skill 读取**；只做字符数断言，不建 manifest、
    不算 hash、不校验指针。超限时 detail 并列 `(name, chars)`。
    """
    skill_files = sorted((PKG_ROOT / "skills").glob("*/SKILL.md"))
    if not skill_files:
        # 装配副本态（PKG_ROOT = 采纳仓的 `.atlas/`）不下发根 `skills/`：skill 瘦桩装到
        # 各平台目录，判据⑧的被审对象只在源包存在 ⇒ N/A，不 fail-closed（否则所有采纳仓
        # 的 `pytest .atlas/tests` 恒红，atlas check 的「对齐测试」门恒 FAIL）。
        # 识别用**装配戳**（install.py 写入的 `VERSION` / `MANIFEST.json`），不用包内普通文件：
        # 源包根两者都不存在 ⇒ 删任何文件都藏不住判据（假阴堵死）。
        assembled = (PKG_ROOT / "VERSION").is_file() or (PKG_ROOT / "MANIFEST.json").is_file()
        if assembled:
            return {"check": "SKILL 体积预算（判据⑧）", "ok": True, "skip": True,
                    "detail": "装配副本态（根有 VERSION / MANIFEST.json 装配戳）：判据⑧ N/A —— 被审对象只在源包"}
        return {"check": "SKILL 体积预算（判据⑧）", "ok": False, "skip": False,
                "detail": "未扫到 skills/*/SKILL.md 且无装配戳 —— 判据失效，fail-closed"}
    over: list[str] = []
    measured: list[str] = []
    for f in skill_files:
        name = f.parent.name
        chars = len(f.read_text(encoding="utf-8"))
        measured.append(f"{name}({chars})")
        if chars >= SKILL_BUDGET_CHARS:
            over.append(f"({name}, {chars})")
    return {"check": "SKILL 体积预算（判据⑧）", "ok": not over, "skip": False,
            "detail": ("超限（预算 < %d）：%s" % (SKILL_BUDGET_CHARS, "；".join(over)) if over
                       else "%d 个 SKILL.md 全部 < %d：%s"
                            % (len(skill_files), SKILL_BUDGET_CHARS, "、".join(measured)))}


# 2026-12-24 建立（beads 抄件 A）：同号多声明的**历史存量基线**（同号多测试 = 一颗钉
# 多个用例，或早期撞号遗留）——棘轮：只许少不许多，新增同号声明即红。
LEGACY_DUP_PINS = frozenset({
    "M1", "M2", "M3", "M7", "M48", "M102", "M194", "M219", "M259", "M299", "M330",
    # 2026-12-26 RFC-20261226-01：一钉多入口（M407 归属拒绝/强制/无主同组；M410 解析与收口共用原行核对）。
    "M407", "M410",
})


def check_pin_registration() -> dict:
    """**变异钉登记完整性**：测试里声明的钉必须出现在门册（单向）+ 同号唯一性。

    判定面 = 测试函数 docstring 首段以 `M<id>` 开头的声明；门册侧按字面 + 区间
    （`M1–M14` 展开）合并。单向只治「新增钉忘登记」；反向的幽灵钉（登记了但代码
    没有，如曾经的 M20–M24）机器分不清历史与现实，仍归人。
    2026-12-24 增补**同号查重**（beads 抄件 A；M307 曾被两会话同日各占一颗）：
    同一 id 被多个测试函数声明 ⇒ 除 `LEGACY_DUP_PINS` 基线外一律红（登记时查已占用集合）。
    """
    import sys as _sys
    scripts = str(PKG_ROOT / "scripts")
    if scripts not in _sys.path:
        _sys.path.insert(0, scripts)
    from ledger_snapshot import declared_pin_sites

    gates = PKG_ROOT / "shared" / "gates.md"
    if not gates.is_file():
        return {"check": "变异钉登记", "ok": True, "skip": True, "detail": "副本态无 gates.md"}
    text = gates.read_text(encoding="utf-8")
    registered = set(re.findall(r"(?<![A-Za-z0-9_])M\d+[a-z]?(?![A-Za-z0-9_])", text))
    for a, b in re.findall(
            r"(?<![A-Za-z0-9_])M(\d+)[a-z]?\s*[–\-~]\s*M(\d+)[a-z]?(?![A-Za-z0-9_])", text):
        registered |= {f"M{i}" for i in range(int(a), int(b) + 1)}
    sites = declared_pin_sites(PKG_ROOT)
    key = lambda s: (int(re.sub(r"\D", "", s)), s)  # noqa: E731
    miss = sorted(set(sites) - registered, key=key)
    dup = sorted({pid for pid, where in sites.items() if len(where) > 1} - LEGACY_DUP_PINS,
                 key=key)
    parts = []
    if miss:
        parts.append(f"测试已声明但门册未登记：{miss}")
    if dup:
        parts.append(f"同号多声明（新撞号，除基线）：{dup}——若确属一钉多测试（合法），把 id 并入 LEGACY_DUP_PINS 并写注释")
    return {"check": "变异钉登记", "ok": not parts, "skip": False,
            "detail": "；".join(parts) if parts
            else "测试侧声明的钉全部在门册出现且无新撞号"}


def check_pin_implementation() -> dict:
    """**变异钉实现完整性（反向）**：门册登记的 `M<id>` 必须有线束面实现证据。

    治「门册声称已实现、线束里找不到」的幽灵钉——M20–M24 曾长期虚挂，`0eac771`
    自认单向时明写「幽灵钉仍归人」。2026-11-21 复盘 R3/P3 补上那一向。

    证据面 = git tracked 的**线束文本**（代码 + 环契约 + 模板 + 针线脚本）；显式排除
    `shared/gates.md` 自身（登记声明不算证据）与 `docs/`、`proposals/`、`duty-review/`、
    `2026-*/`（报告/审计/提案目录——报告「提及」会洗白幽灵）。非 git 环境（副本态 /
    最小夹具）退化为全目录文本扫描。区间展开与字面提取与正向 `check_pin_registration`
    同口径。
    """
    gates = PKG_ROOT / "shared" / "gates.md"
    if not gates.is_file():
        return {"check": "变异钉实现", "ok": True, "skip": True, "detail": "副本态无 gates.md"}
    text = gates.read_text(encoding="utf-8")
    registered = set(re.findall(r"(?<![A-Za-z0-9_])M\d+[a-z]?(?![A-Za-z0-9_])", text))
    for a, b in re.findall(
            r"(?<![A-Za-z0-9_])M(\d+)[a-z]?\s*[–\-~]\s*M(\d+)[a-z]?(?![A-Za-z0-9_])", text):
        registered |= {f"M{i}" for i in range(int(a), int(b) + 1)}
    suffix = re.compile(r"\.(py|js|ts|mjs|cjs|sh|yaml|yml|md|html|json|mts)$")
    excluded = ("2026-", "duty-review/", "proposals/", "docs/", ".github/")
    have: set[str] = set()
    if (PKG_ROOT / ".git").exists():
        out = subprocess.run(["git", "ls-files"], capture_output=True, text=True,
                             cwd=PKG_ROOT).stdout.splitlines()
        untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"],
                                   capture_output=True, text=True, cwd=PKG_ROOT).stdout.splitlines()
        rels = [r for r in out + untracked if r.strip()]
    else:
        rels = [q.relative_to(PKG_ROOT).as_posix().replace("\\", "/")
                for q in sorted(PKG_ROOT.rglob("*")) if q.is_file()]
    for rel in rels:
        if rel == "shared/gates.md" or rel.startswith(excluded) or not suffix.search(rel):
            continue
        f = PKG_ROOT / rel
        if not f.is_file():
            continue
        have |= set(re.findall(r"(?<![A-Za-z0-9_])M\d+[a-z]?(?![A-Za-z0-9_])",
                               f.read_text(encoding="utf-8")))
    ghosts = sorted(registered - have, key=lambda s: (int(re.sub(r"\D", "", s)), s))
    return {"check": "变异钉实现", "ok": not ghosts, "skip": False,
            "detail": (f"门册登记但线束面无实现证据（幽灵钉）：{ghosts}" if ghosts
                       else f"{len(registered)} 枚登记钉全部有线束面实现证据")}


def scan() -> list[dict]:
    return [check_ring_refs_self_marking(), check_template_keys(), check_shared_refs(),
            check_registry_counts(), check_ledger_tokens(), check_pin_registration(),
            check_pin_implementation(),
            check_contract_field_refs(), check_veto_word_pins(), check_skill_budget()]


def test_contract_field_references_are_declared() -> None:
    res = check_contract_field_refs()
    assert res["ok"], res["detail"]


def test_ring_refs_are_self_marking() -> None:
    res = check_ring_refs_self_marking()
    assert res["ok"], res["detail"]


def test_ring_ref_scan_uses_tracked_files_only(tmp_path, monkeypatch) -> None:
    """双向钉（2026-12-01）：canonical 扫描面 = git 跟踪文件。

    ① 被跟踪文档里的幽灵环引用仍要红（不能因改成 git 面而放宽）；
    ② 同内容放进未跟踪目录不得进扫描面（未跟踪目录不进版本库、也不随包分发）。
    """
    import sys as _sys
    repo = tmp_path / "repo"
    (repo / "rings" / "structure").mkdir(parents=True)
    (repo / "rings" / "structure" / "reference.md").write_text("", encoding="utf-8")
    (repo / "docs").mkdir()
    ghost_ref = "rings/" + "ghost/"  # 拼接构造，避免夹具字符串自身被本门扫中
    (repo / "docs" / "tracked.md").write_text(f"见 `{ghost_ref}` 的说明。\n", encoding="utf-8")
    untracked = repo / "2026-12-01" / "draft.md"
    untracked.parent.mkdir()
    untracked.write_text(f"见 `{ghost_ref}` 的说明。\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "-C", str(repo), "add",
                    "rings/structure/reference.md", "docs/tracked.md"], check=True)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)

    res = check_ring_refs_self_marking()
    assert not res["ok"], "被跟踪文档里的幽灵环引用必须红"
    assert "docs/tracked.md" in res["detail"]
    assert "draft.md" not in res["detail"], "未跟踪目录不得进入 canonical 扫描面"


def test_template_keys_are_declared_in_contract() -> None:
    res = check_template_keys()
    assert res["ok"], res["detail"]


def test_shared_references_resolve() -> None:
    res = check_shared_refs()
    assert res["ok"], res["detail"]


def test_registry_counts_match_reality() -> None:
    """`DESIGN.md §13` 状态词禁令 + 校验器清单对账必须成立（计数类见 `test_ledger_tokens_match_source`）。

    计数已改派生占位：固定句式白名单判不了「换了写法的计数陈述」，也无法锁住同一事实的
    其它副本——这两点正是 2026-11-17 账本设计案把它们移出本判据的原因。
    """
    res = check_registry_counts()
    assert res["ok"], res["detail"]


def test_ledger_tokens_match_source() -> None:
    """派生数字占位必须等于唯一源（`shared/gates.md` / `DESIGN.md`）。"""
    res = check_ledger_tokens()
    assert res["ok"], res["detail"]


def test_m193_declared_pin_must_be_registered(tmp_path, monkeypatch) -> None:
    """M193：测试 docstring 声明了钉但门册未登记 ⇒ 红（治「加了钉忘写进对应行」）。"""
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    assert check_pin_registration()["ok"], "fixture 起点必须绿"
    (repo / "tests" / "test_y.py").write_text(
        'def test_pin():\n    """M0：示例钉。"""\n    pass\n', encoding="utf-8")
    res = check_pin_registration()
    assert not res["ok"] and "M0" in res["detail"], res["detail"]
    gates = repo / "shared" / "gates.md"
    gates.write_text(gates.read_text(encoding="utf-8") + "| x | M0 |\n", encoding="utf-8")
    assert check_pin_registration()["ok"], "登记后必须复绿"
    # 2026-12-24（beads 抄件 A）：同号多声明（新撞号）⇒ 红；基线外一律不算数
    (repo / "tests" / "test_z.py").write_text(
        'def test_pin2():\n    """M0：第二个声明（同号）。"""\n    pass\n', encoding="utf-8")
    res = check_pin_registration()
    assert not res["ok"] and "M0" in res["detail"], "同号双声明（新撞号）必须红"


def test_pin_registration_real_repo() -> None:
    """真实仓：测试侧声明的钉必须全部在门册出现。"""
    res = check_pin_registration()
    assert res["ok"], res["detail"]


def test_pin_implementation_real_repo() -> None:
    """真实仓：门册登记的钉必须全部有线束面实现证据（反向，`0eac771` 补那一向）。

    M20–M24 曾长期虚挂（登记在门册、线束无实现），当时只能归人——本判据把那一向
    机器化；证据面显式排除报告/提案/审计目录（提及会洗白幽灵）。
    """
    res = check_pin_implementation()
    assert res["ok"], res["detail"]


def test_m195_ghost_pin_must_fail(tmp_path, monkeypatch) -> None:
    """M195：门册登记了线束里不存在的钉（幽灵钉）⇒ 反向判据红；补实现证据后复绿。

    反例取 M20–M24 的形态：登记行存在、全仓无实现痕迹——正是 2026-11-21 复盘
    R3 反向钉盘点之前机器分不清的那一类（本次盘点实测咬出 M21/M25 两个真幽灵）。
    """
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    gates = repo / "shared" / "gates.md"
    gates.write_text(gates.read_text(encoding="utf-8") + "| x | M999 |\n",
                     encoding="utf-8")
    res = check_pin_implementation()
    assert not res["ok"] and "M999" in res["detail"], res
    (repo / "tests" / "test_x.py").write_text(
        'def test_x():\n    """变异钉 M999：注入坏输入 ⇒ 红。"""\n    pass\n',
        encoding="utf-8")
    assert check_pin_implementation()["ok"], "补实现证据后必须复绿"


def _mk_ledger_repo(tmp: Path) -> Path:
    """最小源包：派生键齐备 + gates/DESIGN 各带占位。"""
    (tmp / "scripts").mkdir()
    (tmp / "validators").mkdir()
    (tmp / "tests").mkdir()
    (tmp / "skills" / "s1").mkdir(parents=True)
    (tmp / "rings" / "structure").mkdir(parents=True)
    (tmp / "shared").mkdir()
    (tmp / "_support").mkdir()
    (tmp / "scripts" / "atlas_check.py").write_text(
        'VALIDATORS = (\n    "validate_a",\n    "validate_b",\n)\n', encoding="utf-8")
    (tmp / "validators" / "validate_a.py").write_text("", encoding="utf-8")
    (tmp / "validators" / "validate_b.py").write_text("", encoding="utf-8")
    (tmp / "tests" / "test_x.py").write_text(
        'def test_real():\n    pass\n\n\n_SAMPLE = """\ndef test_phantom():\n    pass\n"""\n',
        encoding="utf-8")
    (tmp / "rings" / "structure" / "reference.md").write_text("", encoding="utf-8")
    (tmp / "shared" / "g.md").write_text("", encoding="utf-8")
    (tmp / "_support" / "k.py").write_text("", encoding="utf-8")
    (tmp / "install.py").write_text('c("a", "b")\n', encoding="utf-8")
    (tmp / "DESIGN.md").write_text(
        "## 12. 决策\n\n〔数:校验器文件=2〕 个校验器\n\n"
        "## 13. 待实现事项\n\n见 `validators/validate_{a,b}.py`。\n\n## 14. 后记\n",
        encoding="utf-8")
    (tmp / "shared" / "gates.md").write_text(
        "| 门 | 取证 |\n|---|---|\n"
        "| `check-all` | **〔数:出厂测试文件=1〕 个**测试文件 |\n"
        "| `x` | `tests/test_x.py` **〔数:用例数.test_x.py=1〕 条** |\n",
        encoding="utf-8")
    return tmp


def _stale(repo: Path, rel: str, old: str, new: str) -> None:
    p = repo / rel
    text = p.read_text(encoding="utf-8")
    assert old in text, f"fixture 缺占位 {old}"
    p.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_m20_count_token_stale_must_fail(tmp_path, monkeypatch) -> None:
    """M20′：计数占位写回旧值必须红（治「门册计数与实况不符仍绿」）。"""
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    assert check_ledger_tokens()["ok"], "fixture 起点必须绿"
    _stale(repo, "shared/gates.md", "〔数:出厂测试文件=1〕", "〔数:出厂测试文件=99〕")
    res = check_ledger_tokens()
    assert not res["ok"] and "出厂测试文件" in res["detail"], res["detail"]


def test_m22_validator_count_drift_must_fail(tmp_path, monkeypatch) -> None:
    """M22′：2.2 的校验器计数与 `VALIDATORS` 长度不符必须红（由 `check_gates_gates_are_scheduled` 判）。"""
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    gates = repo / "shared" / "gates.md"
    gates.write_text("### 2.1 x\n| `validators/validate_a.py` | y |\n"
                     "### 2.2 x\n数量 = `atlas_check.VALIDATORS` 长度，当前 〔数:校验器=1〕；\n",
                     encoding="utf-8")
    res = check_gates_gates_are_scheduled()
    assert not res["ok"] and "当前 1" in res["detail"], res["detail"]
    gates.write_text(gates.read_text(encoding="utf-8").replace("〔数:校验器=1〕", "〔数:校验器=2〕"),
                     encoding="utf-8")
    assert check_gates_gates_are_scheduled()["ok"], "写回正确值必须复绿"


def test_m21_sec13_status_word_must_fail(tmp_path, monkeypatch) -> None:
    """M21：`DESIGN.md §13` 写回推进状态词必须红（治「§13 复述状态必漂」，`3509 §126`）。

    门册 canonical 行 2026-11-17 即登记本钉，实现当时缺席（幽灵）——2026-11-21
    复盘 R3 反向钉盘点补齐：判据 = §13 出现任一禁词 ⇒ `check_registry_counts` 红。
    """
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    assert check_registry_counts()["ok"], "fixture 起点必须绿"
    design = repo / "DESIGN.md"
    design.write_text(
        design.read_text(encoding="utf-8").replace(
            "见 `validators/validate_{a,b}.py`。",
            "已落地：见 `validators/validate_{a,b}.py`。"),
        encoding="utf-8")
    res = check_registry_counts()
    assert not res["ok"] and "推进状态词" in res["detail"], res
    design.write_text(
        design.read_text(encoding="utf-8").replace("已落地：", ""),
        encoding="utf-8")
    assert check_registry_counts()["ok"], "还原后必须复绿"


def test_m25_removing_contract_seed_row_must_fail(tmp_path, monkeypatch) -> None:
    """M25：摘掉契约 §2 的字段声明 ⇒ 模板键判据红（`3509 §125`–`§128`）。

    门册 canonical 行登记本钉（独立审计驱动），实现当时缺席（幽灵）——2026-11-21
    复盘 R3 反向钉盘点补齐。原声明指向 `seed`，但模板的 e2e 段已整体注释化
    （`template_structure` 不再产出 e2e 键，判据② 不会比对它）——登记面与实况
    脱节的又一实证；钉的机制不变（契约侧少声明 ⇒ 模板键越界红），落点改取
    模板活键 `apps.path`（2026-11-21 注记）。
    """
    import shutil
    import sys as _sys
    src_root = PKG_ROOT  # 真仓契约/模板作夹具源（先取，后 monkeypatch）
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    (repo / "shared").mkdir(exist_ok=True)
    (repo / "templates").mkdir(exist_ok=True)
    shutil.copy(src_root / "shared" / "stack-profile.md", repo / "shared" / "stack-profile.md")
    shutil.copy(src_root / "templates" / "stack-profile.yaml",
                repo / "templates" / "stack-profile.yaml")
    assert check_template_keys()["ok"], "真实契约+模板起点必须绿"
    contract = repo / "shared" / "stack-profile.md"
    text = contract.read_text(encoding="utf-8")
    # 契约解析按节内反引号 token 全收：apps 节内所有 `path` token 都要中性化
    # 才算「摘掉 §2 的 apps.path 字段声明」。
    parts = re.split(r"(^### `apps\[\]?`.*\n)", text, maxsplit=1, flags=re.M)
    assert len(parts) == 3 and "`path`" in parts[2], "契约 §2 apps 节缺 path 声明"
    contract.write_text(parts[0] + parts[1] + parts[2].replace("`path`", "path"), encoding="utf-8")
    res = check_template_keys()
    assert not res["ok"] and "`apps.path` 不在契约" in res["detail"], res
    contract.write_text(text, encoding="utf-8")
    assert check_template_keys()["ok"], "还原后必须复绿"


def test_m23_design_validator_token_stale_must_fail(tmp_path, monkeypatch) -> None:
    """M23′：`DESIGN.md` 校验器数占位写回必须红。"""
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    _stale(repo, "DESIGN.md", "〔数:校验器文件=2〕", "〔数:校验器文件=5〕")
    res = check_ledger_tokens()
    assert not res["ok"] and "校验器文件" in res["detail"], res["detail"]


def test_m24_per_file_token_must_match_gauge(tmp_path, monkeypatch) -> None:
    """M24′：逐文件用例数占位写回必须红（吸收 M10：字符串里的幽灵 `def test_` 不得计入）。"""
    import sys as _sys
    repo = _mk_ledger_repo(tmp_path)
    monkeypatch.setattr(_sys.modules[__name__], "PKG_ROOT", repo)
    assert check_ledger_tokens()["ok"], "fixture 起点必须绿（实收 1 条，非字符串里的 2 条）"
    _stale(repo, "shared/gates.md", "〔数:用例数.test_x.py=1〕", "〔数:用例数.test_x.py=2〕")
    res = check_ledger_tokens()
    assert not res["ok"] and "test_x.py" in res["detail"], res["detail"]



def check_gates_gates_are_scheduled() -> dict:
    """判据⑥（`3509 §B120`）：gates.md 2.1 登记的每个 `validators/validate_*.py`
    必须被 `atlas_check.VALIDATORS` 调度 —— 「在册不在跑」= 门失效本体（B120 的根）。
    连带把 2.2 的「数量 = VALIDATORS 长度，当前 N」钉到 len(VALIDATORS)，防计数漂移。

    变异证明 M27：从 `VALIDATORS` 摘掉一项 ⇒ 本判据红；还原 ⇒ 绿。
    """
    gates = (PKG_ROOT / "shared" / "gates.md").read_text(encoding="utf-8")
    parts = re.split(r"^### 2\.1 ", gates, maxsplit=1, flags=re.M)
    sec21 = re.split(r"^### 2\.2 ", parts[1], maxsplit=1, flags=re.M)[0] if len(parts) > 1 else ""
    registered: set[str] = set()
    for line in sec21.splitlines():
        if not line.startswith("| `"):
            continue
        cell = line.split("|")[1].strip().strip("`")
        m = re.fullmatch(r"validators/(validate_[a-z0-9_]+)\.py", cell)
        if m:
            registered.add(m.group(1))
    if not registered:
        return {"ok": False,
                "detail": "gates.md 2.1 未解析出任何 validators/validate_*.py 门 —— 判据失效，fail-closed"}
    ac = (PKG_ROOT / "scripts" / "atlas_check.py").read_text(encoding="utf-8")
    mv = re.search(r"VALIDATORS = \(([^)]*)\)", ac, re.S)
    if not mv:
        return {"ok": False, "detail": "atlas_check.py 未解析出 VALIDATORS —— 判据失效，fail-closed"}
    scheduled = set(re.findall(r'"(validate_[a-z0-9_]+)"', mv.group(1)))
    missing = sorted(registered - scheduled)
    if missing:
        return {"ok": False,
                "detail": f"2.1 登记但未被 atlas_check 调度：{missing}（§B120：在册不在跑 = 门失效）"}
    mc = re.search(r"数量 = `atlas_check\.VALIDATORS` 长度，当前 〔数:校验器=(\d+)〕", gates)
    if not mc:
        return {"ok": False,
                "detail": "gates.md 2.2 无「数量 = VALIDATORS 长度，当前 〔数:校验器=N〕」陈述 —— 判据失效"}
    if int(mc.group(1)) != len(scheduled):
        return {"ok": False,
                "detail": f"2.2 计数陈述「当前 {mc.group(1)}」≠ VALIDATORS 长度 {len(scheduled)}"}
    return {"ok": True,
            "detail": f"2.1 机器门 {len(registered)} 个全部被调度；2.2 计数一致（{len(scheduled)}）"}


def test_gate_registry_gates_are_scheduled_by_atlas_check() -> None:
    """判据⑥（`§B120`）：在册的每道机器门必须有调度者。"""
    res = check_gates_gates_are_scheduled()
    assert res["ok"], res["detail"]


def test_veto_word_pins_clean_over_real_canonical() -> None:
    """判据⑦ **真实扫面**载体（2026-10-15 补）：canonical 全绿必须在 pytest 里可判——
    本测曾缺口，导致 pytest 全绿而脚本报红（docs/guide/changelog.md 转述词表行）
    无人咬。黑名单词表更新语句必须带 D77/D78 锚（或改写避词），否则本测红。"""
    res = check_veto_word_pins()
    assert res["ok"], res["detail"]


def test_veto_word_pins_bad_input_reds_and_anchor_exempts(tmp_path, monkeypatch) -> None:
    """判据⑦（D79 ③）：喂坏输入必红（活语境黑名单词 ⇒ 红），回锚豁免不误伤
    （收窄后的行引 D77/D78 锚合法放行）。缺文件扫面 fail-closed 的正例由 scan() 全绿
    兜住（四判据走同一 fail-closed 口径）。

    变异证明 M67：从 `VETO_WORDS` 摘掉一个词 ⇒ 本用例红（腐面重新不可见）。"""
    import sys
    bad = tmp_path / "bad.md"
    bad.write_text("回到 Leiden 深度赋能候选域时代\n", encoding="utf-8")
    anchored = tmp_path / "ok.md"
    anchored.write_text(
        "域聚类不走图谱（多信号投票，DESIGN.md D77；曾宣称 Leiden 候选域拓扑聚类）\n",
        encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "_veto_scan_files", lambda: [bad, anchored])
    res = check_veto_word_pins()
    assert not res["ok"] and "Leiden" in res["detail"], res["detail"]
    monkeypatch.setattr(sys.modules[__name__], "_veto_scan_files", lambda: [anchored])
    res2 = check_veto_word_pins()
    assert res2["ok"], res2["detail"]
    monkeypatch.setattr(sys.modules[__name__], "_veto_scan_files", lambda: [])
    res3 = check_veto_word_pins()
    assert not res3["ok"], "空扫面必须 fail-closed"


def test_skill_budget_under_limit() -> None:
    """判据⑧（D185）：`skills/*/SKILL.md` 字符数 `< SKILL_BUDGET_CHARS`（单一断言）。"""
    res = check_skill_budget()
    assert res["ok"], res["detail"]


def test_skill_budget_fail_closed_without_skills_or_stamp(tmp_path, monkeypatch) -> None:
    """判据⑧ 假阴回归钉：无 `skills/` 且无装配戳（源包态）⇒ fail-closed。"""
    import sys
    monkeypatch.setattr(sys.modules[__name__], "PKG_ROOT", tmp_path)
    res = check_skill_budget()
    assert not res["ok"] and not res["skip"], res["detail"]


def test_skill_budget_assembled_copy_is_na(tmp_path, monkeypatch) -> None:
    """判据⑧：装配戳（`VERSION` 或 `MANIFEST.json`）⇒ 无 `skills/` 判 N/A。"""
    import sys
    monkeypatch.setattr(sys.modules[__name__], "PKG_ROOT", tmp_path)
    (tmp_path / "VERSION").write_text("0.0.0\n", encoding="utf-8")
    res = check_skill_budget()
    assert res["ok"] and res["skip"], res["detail"]
    (tmp_path / "VERSION").unlink()
    (tmp_path / "MANIFEST.json").write_text("{}", encoding="utf-8")
    res = check_skill_budget()
    assert res["ok"] and res["skip"], res["detail"]


def test_skill_budget_counts_chars_when_skills_present(tmp_path, monkeypatch) -> None:
    """判据⑧：有 `skills/` 即按字符数判（超限 FAIL、不超 PASS），装配戳不改变结论。"""
    import sys
    monkeypatch.setattr(sys.modules[__name__], "PKG_ROOT", tmp_path)
    (tmp_path / "VERSION").write_text("0.0.0\n", encoding="utf-8")
    skill = tmp_path / "skills" / "big" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("x" * SKILL_BUDGET_CHARS, encoding="utf-8")
    res = check_skill_budget()
    assert not res["ok"] and not res["skip"] and "big" in res["detail"], res["detail"]
    skill.write_text("x" * (SKILL_BUDGET_CHARS - 1), encoding="utf-8")
    res = check_skill_budget()
    assert res["ok"] and not res["skip"], res["detail"]


def main() -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    checks = scan()
    ok = all(c["ok"] for c in checks)
    if args.json:
        print(json.dumps({"ok": ok, "checks": checks}, ensure_ascii=False, indent=2))
    else:
        print("test_canonical_consistency @ canonical 内跨文件自洽")
        for c in checks:
            print(f"  [{'ok ' if c['ok'] else 'FAIL'}] {c['check']} —— {c['detail']}")
        print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
