#!/usr/bin/env python3
"""`skills/atlas-ablate/SKILL.md` §3.5 立项判定的契约测试集。

证明力边界：本文件只做字面与位置匹配，证明「五道闸 + 三值 + 检查器入口」写在
预期章节且没被悄悄删改；**不证明模型会照做，也不替代维护者拍板**。

每条变异必须命中预期违规码；位置断言另配「移动句子」变异，防只删不移的假绿。
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SKILL = PKG_ROOT / "skills" / "atlas-ablate" / "SKILL.md"
ASSEMBLED = (PKG_ROOT / "VERSION").is_file() or (PKG_ROOT / "MANIFEST.json").is_file()

E_G0 = "E_G0_CONSUMER"
E_G1 = "E_G1_EVIDENCE"
E_G2 = "E_G2_FALSIFICATION"
E_G3 = "E_G3_GUARDRAILS"
E_G4 = "E_G4_BUDGET"
E_FIVE = "E_FIVE_GATES"
E_VALUES = "E_VALUES"
E_CHECKER = "E_CHECKER"
E_POSITION = "E_POSITION"

_MARKERS = ("五道闸缺一不立项", "无消费者直接不立项", "真实任务 n≥3，或成本份额 >5%",
            "G2 证伪预登记", "直接复用 §3 四护栏", "budget_cap",
            "三值：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）",
            "scripts/decision_record_check.py")


def _read_skill() -> str:
    if SKILL.is_file():
        return SKILL.read_text(encoding="utf-8")
    if ASSEMBLED:
        pytest.skip("装配副本态：被审对象只在源包")
    pytest.fail("源包态缺 skills/atlas-ablate/SKILL.md —— 判据失效，fail-closed")


def _violations(text: str) -> list[str]:
    bad: list[str] = []
    if "五道闸缺一不立项" not in text:
        bad.append(E_FIVE)
    if "无消费者直接不立项" not in text:
        bad.append(E_G0)
    if "真实任务 n≥3，或成本份额 >5%" not in text:
        bad.append(E_G1)
    if "G2 证伪预登记" not in text:
        bad.append(E_G2)
    if "直接复用 §3 四护栏" not in text:
        bad.append(E_G3)
    if "budget_cap" not in text:
        bad.append(E_G4)
    if "三值：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）" not in text:
        bad.append(E_VALUES)
    if "scripts/decision_record_check.py" not in text:
        bad.append(E_CHECKER)

    start = text.find("## 3.5 立项判定（投入面）")
    end = text.find("## 4. 误拦分类")
    if start == -1 or end == -1 or not all(k in text[start:end] for k in _MARKERS):
        bad.append(E_POSITION)
    return bad


def test_ablate_decision_contract_holds() -> None:
    bad = _violations(_read_skill())
    assert bad == [], "atlas-ablate §3.5 契约违规：" + "、".join(bad)


def _drop(needle: str) -> Callable[[str], str]:
    return lambda text: text.replace(needle, "", 1)


def _relocate(text: str, needle: str, before: str) -> str:
    moved = text.replace(needle, f"MOVED_{abs(hash(needle))}", 1)
    return moved.replace(before, f"{needle}\n{before}", 1)


_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop("五道闸缺一不立项"), E_FIVE),
    (_drop("无消费者直接不立项"), E_G0),
    (_drop("真实任务 n≥3，或成本份额 >5%"), E_G1),
    (_drop("G2 证伪预登记"), E_G2),
    (_drop("直接复用 §3 四护栏"), E_G3),
    (_drop("budget_cap"), E_G4),
    (_drop("三值：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）"), E_VALUES),
    (_drop("scripts/decision_record_check.py"), E_CHECKER),
    (lambda t: _relocate(t, "无消费者直接不立项", "## 5. token 与时间面"), E_POSITION),
    (lambda t: _relocate(t, "scripts/decision_record_check.py", "## 5. token 与时间面"),
     E_POSITION),
]


@pytest.mark.parametrize("mutate,expected", _MUTATIONS,
                         ids=[f"m{i:02d}->{code}" for i, (_, code) in enumerate(_MUTATIONS)])
def test_ablate_decision_contract_has_signal(
        mutate: Callable[[str], str], expected: str) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"
