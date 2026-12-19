#!/usr/bin/env python3
"""`skills/atlas-e2e/SKILL.md` 术语消费口径的契约测试集。

背景：`04d4bf1` 把术语落点从「域级 PRD」纠正为「全局产品事实 §九」，但 e2e / apply
两个消费环的「先读」区没有同步，直到事后评审 P1 才补齐。本文件把这条纠错钉住，
防止再次回退成「域级产品事实 §九」这种不存在的落点。

证明力边界：只做字面与位置匹配，证明措辞已落位且不易被悄悄改回，**不证明模型会遵守**。
行为面证据见 `research/2026-12-04-onegate-skill-eval.md`（Tier B）。
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from _platform import VALID_ENV_LABELS, platform_skip

PKG_ROOT = Path(__file__).resolve().parents[1]
SKILL = PKG_ROOT / "skills" / "atlas-e2e" / "SKILL.md"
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

_MARKERS = ("全局产品事实 §九", "域级产品事实无术语表", "域内术语以域级正文的显式声明为准")


def _read_skill() -> str:
    """源包态缺件 fail-closed；仅装配副本态由模块 pytestmark skip。"""
    if SKILL.is_file():
        return SKILL.read_text(encoding="utf-8")
    pytest.fail("源包态缺 skills/atlas-e2e/SKILL.md —— 判据失效，fail-closed")


def _violations(text: str) -> list[str]:
    bad: list[str] = []
    if "全局产品事实 §九" not in text:
        bad.append(E_TERM_SOURCE)
    if "域级产品事实无术语表" not in text:
        bad.append(E_TERM_DOMAIN)
    if "域内术语以域级正文的显式声明为准" not in text:
        bad.append(E_TERM_CARRIER)
    # 旧错误口径：域级 PRD 并没有 §九 术语表章节，写它就是回退。
    if "域级产品事实 §九" in text:
        bad.append(E_TERM_BAD_TARGET)

    sec = text.find("## 先读")
    end = text.find("## 路径")
    if sec == -1 or end == -1 or not all(k in text[sec:end] for k in _MARKERS):
        bad.append(E_TERM_POSITION)
    return bad


def test_e2e_term_contract_holds() -> None:
    bad = _violations(_read_skill())
    assert bad == [], "atlas-e2e 术语契约违规：" + "、".join(bad)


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
]


@pytest.mark.parametrize("mutate,expected", _MUTATIONS,
                         ids=[f"m{i:02d}->{code}" for i, (_, code) in enumerate(_MUTATIONS)])
def test_e2e_term_contract_has_signal(mutate: Callable[[str], str], expected: str) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"
