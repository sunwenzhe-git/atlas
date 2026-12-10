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
E_BLIND = "E_BLIND_TOOL"
E_POSITION = "E_POSITION"

_MARKERS = ("五道闸缺一不立项", "无消费者直接不立项", "真实任务 n≥3，或成本份额 >5%",
            "G2 证伪预登记", "直接复用 §3 四护栏", "budget_cap",
            "三值：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）",
            "scripts/decision_record_check.py")
_BLIND_MARK = "盲评包与判词核对走 `scripts/blind_arms.py`，规则见 runbook §4 与 rubric v1"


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
    if _BLIND_MARK not in text:
        bad.append(E_BLIND)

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
    (_drop(_BLIND_MARK), E_BLIND),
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


# ---------------------------------------- §2.5 源码面减法 + §2.6 链路成本画像（RFC-20261208-01）

E_FM_DESC = "E_FM_DESC"
E_PREAMBLE = "E_PREAMBLE"
E_HB_HOST = "E_HB_HOST"
E_HB_TOOL = "E_HB_TOOL"
E_SRC_SCOPE = "E_SRC_SCOPE"
E_SRC_SCAN = "E_SRC_SCAN"
E_SRC_FIVE = "E_SRC_FIVE"
E_SRC_TRIAL = "E_SRC_TRIAL"
E_SRC_QUOTA = "E_SRC_QUOTA"
E_SRC_REGRESS = "E_SRC_REGRESS"
E_INV_ENUM = "E_INV_ENUM"
E_INV_NONE = "E_INV_NONE"
E_INV_COL = "E_INV_COL"
E_INV_NO_PBT = "E_INV_NO_PBT"
E_CHAIN_NONCLOSED = "E_CHAIN_NONCLOSED"
E_CHAIN_SPLIT = "E_CHAIN_SPLIT"
E_CHAIN_ENV = "E_CHAIN_ENV"
E_CHAIN_NOTOKEN = "E_CHAIN_NOTOKEN"
E_CHAIN_STAMP = "E_CHAIN_STAMP"
E_POSITION_25 = "E_POSITION_25"
E_POSITION_26 = "E_POSITION_26"

_FM_MARK = "源码面死重清单与链路成本画像随每代报告同出"
_PREAMBLE_MARK = "与链路端到端成本（§2.6）同账管理"
_HB_HOST_MARK = "§2.5 试摘验证与 §2.6 画像表不依赖任务跑信号"
_HB_TOOL_MARK = "执行批为普通工程批"

_SRC_MARKS = {
    E_SRC_SCOPE: "零引用死代码与退役残留",
    E_SRC_SCAN: "全文件类型双键扫描",
    E_SRC_FIVE: "五查零命中",
    E_SRC_TRIAL: "试摘是验证性动作非执行性摘除",
    E_SRC_QUOTA: "永不作为目标",
    E_SRC_REGRESS: "归因命中被删件",
    E_INV_ENUM: "删前不变量枚举",
    E_INV_NONE: "无隐式不变量承载",
    E_INV_COL: "「不变量承载」列",
    E_INV_NO_PBT: "不引入 property-based testing 框架",
}
_CHAIN_MARKS = {
    E_CHAIN_NONCLOSED: "非闭集",
    E_CHAIN_SPLIT: "不混排",
    E_CHAIN_ENV: "只在同环境链路内做",
    E_CHAIN_NOTOKEN: "token 列不设",
    E_CHAIN_STAMP: "数据截至 YYYY-MM-DD",
}
_H25 = "## 2.5 源码面减法（死重清单，2026-12-08 扩展）"
_H26 = "## 2.6 链路成本画像（2026-12-08 扩展）"
_H3 = "## 3. 减法判据（四护栏，缺一不立案）"


def _surface_violations(text: str) -> list[str]:
    bad: list[str] = []
    body_start = text.find("# atlas-ablate ——")
    if _FM_MARK not in text[:body_start]:
        bad.append(E_FM_DESC)
    for code, mark in ((E_PREAMBLE, _PREAMBLE_MARK), (E_HB_HOST, _HB_HOST_MARK),
                       (E_HB_TOOL, _HB_TOOL_MARK)):
        if mark not in text:
            bad.append(code)
    for code, mark in list(_SRC_MARKS.items()) + list(_CHAIN_MARKS.items()):
        if mark not in text:
            bad.append(code)
    sec25, sec26, sec3 = text.find(_H25), text.find(_H26), text.find(_H3)
    if sec25 == -1 or sec26 == -1 or sec3 == -1 or not sec25 < sec26 < sec3:
        bad.extend((E_POSITION_25, E_POSITION_26))
    else:
        if not all(mark in text[sec25:sec26] for mark in _SRC_MARKS.values()):
            bad.append(E_POSITION_25)
        if not all(mark in text[sec26:sec3] for mark in _CHAIN_MARKS.values()):
            bad.append(E_POSITION_26)
    return bad


def test_ablate_surface_contract_holds() -> None:
    bad = _surface_violations(_read_skill())
    assert bad == [], "atlas-ablate §2.5/§2.6 契约违规：" + "、".join(bad)


_SURFACE_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop(mark), code) for code, mark in _SRC_MARKS.items()
]
_SURFACE_MUTATIONS += [(_drop(mark), code) for code, mark in _CHAIN_MARKS.items()]
_SURFACE_MUTATIONS += [
    (_drop(_FM_MARK), E_FM_DESC),
    (_drop(_PREAMBLE_MARK), E_PREAMBLE),
    (_drop(_HB_HOST_MARK), E_HB_HOST),
    (_drop(_HB_TOOL_MARK), E_HB_TOOL),
    (lambda t: _relocate(t, "零引用死代码与退役残留", "## 9. 撞到就停（不要自作主张）"),
     E_POSITION_25),
    (lambda t: _relocate(t, "删前不变量枚举", "## 9. 撞到就停（不要自作主张）"),
     E_POSITION_25),
    (lambda t: _relocate(t, "数据截至 YYYY-MM-DD", "## 9. 撞到就停（不要自作主张）"),
     E_POSITION_26),
]


@pytest.mark.parametrize("mutate,expected", _SURFACE_MUTATIONS,
                         ids=[f"s{i:02d}->{code}" for i, (_, code) in enumerate(_SURFACE_MUTATIONS)])
def test_ablate_surface_contract_has_signal(
        mutate: Callable[[str], str], expected: str) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _surface_violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"
