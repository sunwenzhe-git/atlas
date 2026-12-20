#!/usr/bin/env python3
"""`skills/atlas-apply/SKILL.md` 术语消费口径的契约测试集。

与 `tests/test_skill_e2e.py` 同源：`04d4bf1` 纠正术语落点后，apply 环的「先读」
区同样漏改，事后评审 P1 补齐。本文件钉住「消费口径 = 全局产品事实 §九」，并禁止
回退成不存在的「域级产品事实 §九」。

证明力边界：只做字面与位置匹配，不证明模型会遵守；行为面证据见
`research/2026-12-04-onegate-skill-eval.md`（Tier B）。
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from _platform import VALID_ENV_LABELS, platform_skip

PKG_ROOT = Path(__file__).resolve().parents[1]
SKILL = PKG_ROOT / "skills" / "atlas-apply" / "SKILL.md"
ASSEMBLED = (PKG_ROOT / "VERSION").is_file() or (PKG_ROOT / "MANIFEST.json").is_file()
pytestmark = platform_skip(
    expected_on=VALID_ENV_LABELS,
    kind="runtime_guard",
    reason="装配副本态：被审对象只在源包",
    condition=bool(ASSEMBLED and not SKILL.is_file()),
)

E_TERM_SOURCE = "E_TERM_SOURCE"
E_TERM_DOMAIN = "E_TERM_DOMAIN"
E_TERM_CARRIER = "E_TERM_CARRIER"
E_TERM_BAD_TARGET = "E_TERM_BAD_TARGET"
E_TERM_POSITION = "E_TERM_POSITION"
E_STATE_VOCAB = "E_STATE_VOCAB"

_MARKERS = ("全局产品事实 §九", "域级产品事实无术语表", "域内术语以域级正文的显式声明为准")


def _read_skill() -> str:
    """源包态缺件 fail-closed；仅装配副本态由模块 pytestmark skip。"""
    if SKILL.is_file():
        return SKILL.read_text(encoding="utf-8")
    pytest.fail("源包态缺 skills/atlas-apply/SKILL.md —— 判据失效，fail-closed")


def _violations(text: str) -> list[str]:
    bad: list[str] = []
    if "全局产品事实 §九" not in text:
        bad.append(E_TERM_SOURCE)
    if "域级产品事实无术语表" not in text:
        bad.append(E_TERM_DOMAIN)
    if "域内术语以域级正文的显式声明为准" not in text:
        bad.append(E_TERM_CARRIER)
    if "域级产品事实 §九" in text:
        bad.append(E_TERM_BAD_TARGET)
    if "停在 todo（未开工态）" not in text or "停在 planning" in text:
        bad.append(E_STATE_VOCAB)

    sec = text.find("## 先读")
    end = text.find("## 路径")
    if sec == -1 or end == -1 or not all(k in text[sec:end] for k in _MARKERS):
        bad.append(E_TERM_POSITION)
    return bad


def test_apply_term_contract_holds() -> None:
    bad = _violations(_read_skill())
    assert bad == [], "atlas-apply 术语契约违规：" + "、".join(bad)


def _drop(needle: str) -> Callable[[str], str]:
    return lambda text: text.replace(needle, "", 1)


def _relocate(text: str, needle: str, before: str) -> str:
    moved = text.replace(needle, f"MOVED_{abs(hash(needle))}", 1)
    return moved.replace(before, f"{needle}\n{before}", 1)


_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop("全局产品事实 §九"), E_TERM_SOURCE),
    (_drop("域级产品事实无术语表"), E_TERM_DOMAIN),
    (_drop("域内术语以域级正文的显式声明为准"), E_TERM_CARRIER),
    (lambda t: t.replace("域内术语以域级正文的显式声明为准",
                         "域内术语见域级产品事实 §九", 1), E_TERM_BAD_TARGET),
    (lambda t: _relocate(t, "全局产品事实 §九", "## 边界"), E_TERM_POSITION),
    (_drop("停在 todo（未开工态）"), E_STATE_VOCAB),
]


@pytest.mark.parametrize("mutate,expected", _MUTATIONS,
                         ids=[f"m{i:02d}->{code}" for i, (_, code) in enumerate(_MUTATIONS)])
def test_apply_term_contract_has_signal(mutate: Callable[[str], str], expected: str) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"


# ---- 回填闭环钩子三项（2026-12-10，`RFC-20261210-01`）----
# 措辞单源 = `apply/reference.md` §5.2「设计决策 / 未决登记随批收口」。
# 钉住该句三项齐全且位置不变；只做字面与位置匹配，不证明模型会遵守。

E_HOOK_ITEMS = "E_HOOK_ITEMS"
_HOOK_HEAD = "**闭环钩子硬**"
_HOOK_ITEMS = ("下游重跑/重审", "决策 / 未决登记**随批收口**", "各环门照跑")


def _hook_violations(text: str) -> list[str]:
    sec = text.find(_HOOK_HEAD)
    if sec == -1:
        return [E_HOOK_ITEMS]
    line = text[sec:text.find("\n", sec) if text.find("\n", sec) != -1 else len(text)]
    return [] if all(k in line for k in _HOOK_ITEMS) else [E_HOOK_ITEMS]


def test_apply_backfill_hook_items_hold() -> None:
    assert _hook_violations(_read_skill()) == [], "atlas-apply 回填闭环钩子三项缺失或被改回旧措辞"


def _mutate_in_hook(old: str, new: str = "") -> Callable[[str], str]:
    """只改闭环钩子所在行（这些片段在 skill 别处也可能出现，全文替换会删错位置）。"""
    def _m(text: str) -> str:
        sec = text.find(_HOOK_HEAD)
        assert sec != -1, "找不到闭环钩子行"
        end = text.find("\n", sec)
        end = len(text) if end == -1 else end
        line = text[sec:end]
        assert old in line, f"闭环钩子行里没有 {old!r}"
        return text[:sec] + line.replace(old, new, 1) + text[end:]
    return _m


@pytest.mark.parametrize("mutate",
                         [_mutate_in_hook(k) for k in _HOOK_ITEMS]
                         + [_mutate_in_hook("决策 / 未决登记**随批收口**", "台账**随批挪卷**")],
                         ids=["drop-rerun", "drop-settle-per-batch", "drop-gates", "rename-back"])
def test_apply_backfill_hook_items_have_signal(mutate: Callable[[str], str]) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    assert E_HOOK_ITEMS in _hook_violations(mutated), "守卫未咬：闭环钩子三项被改而判据未红"
