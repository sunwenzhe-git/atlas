#!/usr/bin/env python3
"""`skills/atlas-onegate/SKILL.md` 的契约测试集（每个改动点一条断言 + 定向变异证明）。

证明力边界（必须明说，防「全绿无信号」）：

- L1 契约断言（本文件）：证明**纪律文本已写进正本且位于预期章节**。它只做字面与
  位置匹配，不解析目标文档是否真有该章节，也不证明模型会遵守。
- **定位：措辞钉（防漂移），不是行为证明。** 本文件只能接住「悄悄改词 / 挪错章节」，
  不能证明模型照做；行为面证据见 `research/2026-12-04-onegate-skill-eval.md`
  （Tier B，未跑行标「未纳入」，不得当 ok）。
- L3 定向变异（本文件 parametrize）：每条变异**必须命中预期违规码**（允许同时命中
  附加码；未命中或全绿都失败）。位置断言另配「移动句子」变异，防只删不移的假绿。
- L2 行为回放（**本文件不覆盖**）：需 headless agent + `atlas-playground`。
  oracle 设计——输入含 ≥3 个领域名词的需求样本，首回复须产出 ≥8 个领域候选词；
  输入可被 grep / 校验器回答的问题，不得出现在对齐门提问。属 Tier B，受模型随机性
  影响，须多次重复取多数，不作确定性阻断门。

这不是 ablate 守卫语料：真进消融须按 `tests/ablation_corpus/cases.json` 的
gate / expect / mutations 结构另立 case（本文件是普通单测，不是门行）。

改 onegate 时先跑本文件；L2 结果另落 research 对照，不得拿来当硬门。
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SKILL = PKG_ROOT / "skills" / "atlas-onegate" / "SKILL.md"
from _platform import VALID_ENV_LABELS, platform_skip

# 装配戳口径与 test_canonical_consistency.check_skill_budget 一致：
# 只有真·装配副本态才允许 skip；源包态缺文件必须 fail-closed。
ASSEMBLED = (PKG_ROOT / "VERSION").is_file() or (PKG_ROOT / "MANIFEST.json").is_file()
pytestmark = platform_skip(
    expected_on=VALID_ENV_LABELS,
    kind="runtime_guard",
    reason="装配副本态：被审对象只在源包",
    condition=bool(ASSEMBLED and not SKILL.is_file()),
)

E_TERM_SOURCE = "E_TERM_SOURCE"
E_TERM_QUANTITY = "E_TERM_QUANTITY"
E_TERM_NOSECTION = "E_TERM_NOSECTION"
E_TERM_POSITION = "E_TERM_POSITION"
E_TERM_ORDER = "E_TERM_ORDER"
E_TERM_SELFCHECK = "E_TERM_SELFCHECK"
E_EXP_TOKENS = "E_EXP_TOKENS"
E_EXP_POSITION = "E_EXP_POSITION"
E_GOAL_BANDS = "E_GOAL_BANDS"
E_GOAL_ACCEPT = "E_GOAL_ACCEPT"
E_GOAL_POSITION = "E_GOAL_POSITION"
E_SKIP_EXAMPLE = "E_SKIP_EXAMPLE"
E_EXT_REVIEW_TRIAGE = "E_EXT_REVIEW_TRIAGE"
E_EXT_REVIEW_POSITION = "E_EXT_REVIEW_POSITION"

_TERM_ORDER = "按其对实现方案、产品行为或验收标准的影响程度从高到低排序"
_TERM_SELFCHECK = "能自行查证的现状或基线不得反问用户"
_TERM_MARKERS = ("术语定稿唯一落点", "8–12", "不另立词表节", _TERM_ORDER, _TERM_SELFCHECK)
_GOAL_MARKERS = ("野心目标", "兜底线", "验收边界")
_EXT_MARKERS = ("外部 / 自动代码评审建议五分拣", "后三类默认不自动落码", "先读仓核实")


def _read_skill() -> str:
    """源包态缺件 fail-closed；仅装配副本态由模块 pytestmark skip。"""
    if SKILL.is_file():
        return SKILL.read_text(encoding="utf-8")
    pytest.fail("源包态缺 skills/atlas-onegate/SKILL.md —— 判据失效，fail-closed")


def _violations(text: str) -> list[str]:
    """返回契约违规码清单；空 = 通过。纯函数，便于在变异样本上复用。"""
    bad: list[str] = []

    # 问题一：术语漂移 —— §1 起手须先做术语对齐，唯一落点=全局产品事实 §九。
    if "术语定稿唯一落点" not in text or "全局产品事实 §九" not in text:
        bad.append(E_TERM_SOURCE)
    if "8–12" not in text:
        bad.append(E_TERM_QUANTITY)
    if "不另立词表节" not in text:
        bad.append(E_TERM_NOSECTION)
    if _TERM_ORDER not in text:
        bad.append(E_TERM_ORDER)
    if _TERM_SELFCHECK not in text:
        bad.append(E_TERM_SELFCHECK)

    # 位置断言：术语纪律必须**同时**落在 §1 标题与「结构化回读」之间。
    sec1 = text.find("## 1. 需求起手")
    readback = text.find("1. **结构化回读**")
    if sec1 == -1 or readback == -1 or not all(
            k in text[sec1:readback] for k in _TERM_MARKERS):
        bad.append(E_TERM_POSITION)

    # 问题二：能自证却问人 —— 缺信息的自证手段须含可逆零成本先跑。
    if "可逆零成本先跑" not in text or "校验器·探针·最小实验" not in text:
        bad.append(E_EXP_TOKENS)

    # 位置断言：必须落在 §2「缺信息」条目内（缺信息 → 缺权限 之间），不许跑别处。
    sec2 = text.find("## 2. 三类才问人")
    sec3 = text.find("## 3.")
    info = text.find("- **缺信息**")
    perm = text.find("- **缺权限**")
    exp = text.find("可逆零成本先跑")
    if not (sec2 != -1 and sec3 != -1 and info != -1 and perm != -1 and exp != -1
            and sec2 < info < exp < perm < sec3):
        bad.append(E_EXP_POSITION)

    # 问题三：目标不可验收 —— 三要素须同时在回读条目块内（找不到下一项也报错，
    # 不许退化成扫全文）。
    if "野心目标 + 兜底线" not in text:
        bad.append(E_GOAL_BANDS)
    if "验收边界" not in text:
        bad.append(E_GOAL_ACCEPT)
    next_item = text.find("\n2. **假设清单**", readback) if readback != -1 else -1
    if next_item == -1 or not all(
            k in text[readback:next_item] for k in _GOAL_MARKERS):
        bad.append(E_GOAL_POSITION)

    # 问题四：负样本对提示敏感 —— §0 须把「单文件单符号改名」写进显式跳过项。
    sec0 = text.find("## 0. 零口令")
    skip = text.find("单文件单符号改名")
    if not (sec0 != -1 and sec1 != -1 and skip != -1 and sec0 < skip < sec1):
        bad.append(E_SKIP_EXAMPLE)

    # 问题五（issue #121 / RFC-20261225-01）：外部/自动评审建议五分拣须落在 §3 内。
    if not all(k in text for k in _EXT_MARKERS):
        bad.append(E_EXT_REVIEW_TRIAGE)
    sec4 = text.find("## 4.")
    if sec3 == -1 or sec4 == -1 or not all(k in text[sec3:sec4] for k in _EXT_MARKERS):
        bad.append(E_EXT_REVIEW_POSITION)

    return bad


def test_onegate_contract_holds() -> None:
    """正断言：源包正本必须零违规。"""
    bad = _violations(_read_skill())
    assert bad == [], "onegate 契约违规：" + "、".join(bad)


def _drop(needle: str) -> Callable[[str], str]:
    return lambda text: text.replace(needle, "", 1)


def _relocate(text: str, needle: str, before: str) -> str:
    """把 needle 从原处摘走，再插到 before 之前：内容仍在，位置必须红。"""
    moved = text.replace(needle, f"MOVED_{abs(hash(needle))}", 1)
    return moved.replace(before, f"{needle}\n{before}", 1)


_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop("术语定稿唯一落点"), E_TERM_SOURCE),
    (_drop("8–12"), E_TERM_QUANTITY),
    (_drop("不另立词表节"), E_TERM_NOSECTION),
    (lambda t: _relocate(t, "术语定稿唯一落点", "## 3. 意见处置"), E_TERM_POSITION),
    (lambda t: _relocate(t, "8–12", "## 3. 意见处置"), E_TERM_POSITION),
    (lambda t: _relocate(t, "不另立词表节", "## 3. 意见处置"), E_TERM_POSITION),
    (_drop("可逆零成本先跑"), E_EXP_TOKENS),
    (lambda t: _relocate(t, "可逆零成本先跑", "## 2. 三类才问人"), E_EXP_POSITION),
    (lambda t: t.replace("可逆零成本先跑", "MOVED_EXP", 1)
        .replace("- **缺权限**：", "- **缺权限**：可逆零成本先跑 ", 1), E_EXP_POSITION),
    (_drop("野心目标 + 兜底线"), E_GOAL_BANDS),
    (_drop("验收边界"), E_GOAL_ACCEPT),
    (lambda t: _relocate(t, "野心目标 + 兜底线", "## 3. 意见处置"), E_GOAL_POSITION),
    (lambda t: _relocate(t, "验收边界", "## 3. 意见处置"), E_GOAL_POSITION),
    (_drop("单文件单符号改名"), E_SKIP_EXAMPLE),
    (lambda t: _relocate(t, "单文件单符号改名", "## 3. 意见处置"), E_SKIP_EXAMPLE),
    (_drop("外部 / 自动代码评审建议五分拣"), E_EXT_REVIEW_TRIAGE),
    (_drop("后三类默认不自动落码"), E_EXT_REVIEW_TRIAGE),
    (_drop("先读仓核实"), E_EXT_REVIEW_TRIAGE),
    (lambda t: _relocate(t, "外部 / 自动代码评审建议五分拣", "## 5. 与既有面的关系"), E_EXT_REVIEW_POSITION),
    (_drop(_TERM_ORDER), E_TERM_ORDER),
    (_drop(_TERM_SELFCHECK), E_TERM_SELFCHECK),
    (lambda t: _relocate(t, _TERM_ORDER, "## 3. 意见处置"), E_TERM_POSITION),
    (lambda t: _relocate(t, _TERM_SELFCHECK, "## 3. 意见处置"), E_TERM_POSITION),
]


@pytest.mark.parametrize("mutate,expected", _MUTATIONS,
                         ids=[f"m{i:02d}->{code}" for i, (_, code) in enumerate(_MUTATIONS)])
def test_onegate_contract_has_signal(mutate: Callable[[str], str], expected: str) -> None:
    """定向变异：每处改动都必须被专属违规码接住，恒绿或命中错码都算无信号。"""
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"
