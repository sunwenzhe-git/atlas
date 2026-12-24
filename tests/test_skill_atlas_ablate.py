#!/usr/bin/env python3
"""`skills/atlas-ablate/SKILL.md` §3.5 立项判定的契约测试集。

证明力边界：本文件只做字面与位置匹配，证明「立项判据（受益面/合理性/证伪预登记/护栏）+ 三值 + 检查器入口」写在
预期章节且没被悄悄删改（2026-12-24 改判：合理即可立案，不等真实病案、不设改动大小门槛）；**不证明模型会照做，也不替代维护者拍板**。

每条变异必须命中预期违规码；位置断言另配「移动句子」变异，防只删不移的假绿。
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from _platform import VALID_ENV_LABELS, platform_skip

PKG_ROOT = Path(__file__).resolve().parents[1]
SKILL = PKG_ROOT / "skills" / "atlas-ablate" / "SKILL.md"
ASSEMBLED = (PKG_ROOT / "VERSION").is_file() or (PKG_ROOT / "MANIFEST.json").is_file()
pytestmark = platform_skip(
    expected_on=VALID_ENV_LABELS,
    kind="runtime_guard",
    reason="装配副本态：被审对象只在源包",
    condition=bool(ASSEMBLED and not SKILL.is_file()),
)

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

_MARKERS = ("2026-12-24 改判：合理即可立案", "G0 受益面", "agent 分析论证「比现实现方式更好或更合理」即可",
            "G2 证伪预登记", "直接复用 §3 两护栏", "改动大小不设门槛",
            "三值：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）",
            "scripts/decision_record_check.py")
_BLIND_MARK = "盲评包与判词核对走 `scripts/blind_arms.py`，规则见 runbook §4 与 rubric v1"


def _read_skill() -> str:
    if SKILL.is_file():
        return SKILL.read_text(encoding="utf-8")
    pytest.fail("源包态缺 skills/atlas-ablate/SKILL.md —— 判据失效，fail-closed")


def _violations(text: str) -> list[str]:
    bad: list[str] = []
    if "2026-12-24 改判：合理即可立案" not in text:
        bad.append(E_FIVE)
    if "G0 受益面" not in text:
        bad.append(E_G0)
    if "agent 分析论证「比现实现方式更好或更合理」即可" not in text:
        bad.append(E_G1)
    if "G2 证伪预登记" not in text:
        bad.append(E_G2)
    if "直接复用 §3 两护栏" not in text:
        bad.append(E_G3)
    if "改动大小不设门槛" not in text:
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
    (_drop("2026-12-24 改判：合理即可立案"), E_FIVE),
    (_drop("G0 受益面"), E_G0),
    (_drop("agent 分析论证「比现实现方式更好或更合理」即可"), E_G1),
    (_drop("G2 证伪预登记"), E_G2),
    (_drop("直接复用 §3 两护栏"), E_G3),
    (_drop("改动大小不设门槛"), E_G4),
    (_drop("三值：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）"), E_VALUES),
    (_drop("scripts/decision_record_check.py"), E_CHECKER),
    (_drop(_BLIND_MARK), E_BLIND),
    (lambda t: _relocate(t, "G0 受益面", "## 5. token 与时间面"), E_POSITION),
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
_H3 = "## 3. 减法判据（两护栏，缺一不立案）"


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


# ---------------------------------------- v3.2 口径修正（RFC-20261212-01）

E_SHARE_BASIS = "E_SHARE_BASIS"
E_COST_GATE = "E_COST_GATE"
E_COST_CANDIDATES = "E_COST_CANDIDATES"
E_SHORTLIST_RULE = "E_SHORTLIST_RULE"
E_BUDGET = "E_BUDGET"
E_DESC_BUDGET = "E_DESC_BUDGET"
E_INSURANCE_OPEN = "E_INSURANCE_OPEN"
E_WARMUP_NOTE = "E_WARMUP_NOTE"
E_SUPPLEMENT_TERMS = "E_SUPPLEMENT_TERMS"
E_RERUN_CAP = "E_RERUN_CAP"
E_RERUN_STILL = "E_RERUN_STILL"
E_RERUN_EXHAUSTED = "E_RERUN_EXHAUSTED"
E_EXERCISE_TIME = "E_EXERCISE_TIME"
E_EXERCISE_SOURCES = "E_EXERCISE_SOURCES"
E_SEED_BLIND_CELL = "E_SEED_BLIND_CELL"
E_SEED_TWO_CELLS = "E_SEED_TWO_CELLS"
E_OLD_WORDING = "E_OLD_WORDING"
E_POSITION_DESC = "E_POSITION_DESC"
E_RB_GATE = "E_RB_GATE"
E_RB_BUNDLE = "E_RB_BUNDLE"
E_RB_BASE = "E_RB_BASE"
E_RB_REWORK = "E_RB_REWORK"
E_RB_SEED = "E_RB_SEED"
E_RB_RERUN = "E_RB_RERUN"
E_RB_BLIND = "E_RB_BLIND"
E_RB_SUPPLEMENT = "E_RB_SUPPLEMENT"
E_RB_LEDGER = "E_RB_LEDGER"
E_RB_POSITION_3 = "E_RB_POSITION_3"
E_RB_POSITION_4 = "E_RB_POSITION_4"
E_RB_POSITION_9 = "E_RB_POSITION_9"
E_BUNDLE_PRE = "E_BUNDLE_PRE"
E_EXERCISE_DEF = "E_EXERCISE_DEF"
E_NOT_EXERCISED = "E_NOT_EXERCISED"
E_ZERO_SIGNAL = "E_ZERO_SIGNAL"
E_SUPPLEMENT_CAP = "E_SUPPLEMENT_CAP"
E_SEED_ONE = "E_SEED_ONE"
E_SEED_READING = "E_SEED_READING"
E_B_RERUN = "E_B_RERUN"
E_REWORK_BASIS = "E_REWORK_BASIS"
E_DRIFT_FIELD = "E_DRIFT_FIELD"
E_DRIFT_SUM = "E_DRIFT_SUM"
E_SHARE_FIELD = "E_SHARE_FIELD"
E_LEDGER_EXERCISE = "E_LEDGER_EXERCISE"
E_LEDGER_REWORK = "E_LEDGER_REWORK"
E_INHERIT = "E_INHERIT"
E_POSITION_L1 = "E_POSITION_L1"
E_POSITION_L3 = "E_POSITION_L3"
E_POSITION_LEDGER = "E_POSITION_LEDGER"
E_POSITION_MATRIX = "E_POSITION_MATRIX"

_H_L1 = "### 层 1 —— 成本账本（分钟级，先跑）"
_H_L2 = "### 层 2 —— 守卫收益（语料矩阵，小时级）"
_H_L3 = "### 层 3 —— 产出面 A/B（campaign，走 runbook）"
_H_25 = "## 2.5 源码面减法（死重清单，2026-12-08 扩展）"
_H_6 = "## 6. 跨代账本（落 `research/`，本文件只链接）"
_H_7 = "## 7. 矩阵读法（2026-11-21 实测教训，v2 前端 20 机制全量实证）"
_H_8 = "## 8. 继承纪律（每条对应一次实测教训）"

_V32_L1 = {
    E_SHARE_BASIS: "耗时份额 = 基线中该机制目标行自身耗时 ÷ 中位行耗时Σ",
    E_COST_GATE: "成本门槛 = max(5%, 基线实测极差 ÷ 中位行耗时Σ)",
    E_COST_CANDIDATES: "`cost_candidates`",
    E_SHORTLIST_RULE: "份额 > 成本门槛 ∨ 观测窗内触发 0 次",
    E_INSURANCE_OPEN: "**未剔除保险型**",
    E_WARMUP_NOTE: "首轮疑似预热",
}
_V32_L3 = {
    E_BUNDLE_PRE: "候选组含 ≥2 个机制时，进层 3 前须做完双摘三重证据",
    E_EXERCISE_TIME: "两臂跑完后、揭盲前登记",
    E_EXERCISE_SOURCES: "会话窗内的 `.atlas/runs/check-events.jsonl`",
    E_EXERCISE_DEF: "行使 = 任一处该行出现过 SKIP / N/A / ABSENT 之外的状态",
    E_NOT_EXERCISED: "不进分母，不得读作「摘了没损失」",
    E_ZERO_SIGNAL: "行使了但没触发",
    E_SUPPLEMENT_TERMS: "三题对该组全未考到、份额超阈、且本代拟立案时",
    E_SUPPLEMENT_CAP: "上限 1 道",
    E_SEED_ONE: "每代 1 题且只跑 A 臂",
    E_SEED_READING: "病态仍在而盲评未判负 = 仪器盲",
    E_SEED_TWO_CELLS: "降级只看盲评格",
    E_SEED_BLIND_CELL: "盲评灵敏度（不配对）",
    E_B_RERUN: "先同题同夹具复跑 B 臂一次",
    E_RERUN_STILL: "复跑仍负才",
    E_RERUN_CAP: "每代复跑上限 2 跑",
    E_RERUN_EXHAUSTED: "不可判（复跑预算用尽）",
    E_REWORK_BASIS: "不取预算扣账次数",
}
_V32_LEDGER = {
    E_LEDGER_EXERCISE: "行使（A 臂，是/否/不适用）",
    E_LEDGER_REWORK: "臂盲 AC 判定 | 返工轮次 | 种子探针结果",
}
_V32_MATRIX = {
    E_DRIFT_FIELD: "`drift_check`",
    E_DRIFT_SUM: "把 Δ 相加当成本占比同样不成立",
    E_SHARE_FIELD: "份额只读 `share`",
}
_V32_DESC = {
    E_DESC_BUDGET: "层 3 基数 7 跑",
}
_V32_GLOBAL = {
    E_BUDGET: "层 3 每代基数 7 跑",
    E_INHERIT: "未考到 ≠ 零信号",
}
# 旧口径措辞不得在 SKILL.md 复现（返工计数 / 轮间极差上界 / 旧预算数字等）。
_OLD_WORDING = ("12–30", "返工计数", "轮间极差上界", "2 seeded", "10 跑",
                "2 个种子缺陷任务", "判分（v3.1）")
_H_9 = "## 9. 撞到就停（不要自作主张）"
_RUNBOOK = PKG_ROOT / "research" / "2026-11-21-ablation-outcome-campaign-runbook.md"
_RB_H3 = "## 3. 捆绑摘除 A/B 协议（短名单进层 3 后）"
_RB_H4 = "## 4. 判分协议（质量面仪器）"
_RB_H9 = "## 9. 账本表形（每代一节）"
_RB_H10 = "## 10. 首代启动清单"
_RB_S3 = {
    E_RB_GATE: "成本门槛 ∨ 0 触发假设",
    E_RB_BUNDLE: "进层 3 前须做完",
    E_RB_BASE: "种子探针 1 跑 = 基数 7 跑",
}
_RB_S4 = {
    E_RB_REWORK: "返工轮次 = 审查轮次 + verify 轮次",
    E_RB_SEED: "每代 1 题、只跑 A 臂",
    E_RB_BLIND: "盲评灵敏度（不配对）",
    E_RB_SUPPLEMENT: "补后仍未考到即记 `未考到`，不再补",
    E_RB_RERUN: "每代上限 2 跑",
}
_RB_S9 = {
    E_RB_LEDGER: "| 行使(A臂) | 后置门册红集 | 臂盲AC判定 | 返工轮次 | 种子探针 |",
}


def _v32_violations(text: str) -> list[str]:
    bad: list[str] = []
    for code, mark in _V32_GLOBAL.items():
        if mark not in text:
            bad.append(code)
    for old in _OLD_WORDING:
        if old in text:
            bad.append(E_OLD_WORDING)
    body_start = text.find("# atlas-ablate ——")
    desc = text[:body_start] if body_start != -1 else ""
    for code, mark in _V32_DESC.items():
        if mark not in text:
            bad.append(code)
        elif mark not in desc:
            bad.append(E_POSITION_DESC)
    scoped = (
        (_V32_L1, _H_L1, _H_L2, E_POSITION_L1),
        (_V32_L3, _H_L3, _H_25, E_POSITION_L3),
        (_V32_LEDGER, _H_6, _H_7, E_POSITION_LEDGER),
        (_V32_MATRIX, _H_7, _H_8, E_POSITION_MATRIX),
    )
    for marks, start, end, pos_code in scoped:
        s, e = text.find(start), text.find(end)
        body = text[s:e] if s != -1 and e != -1 and s < e else None
        for code, mark in marks.items():
            if mark not in text:
                bad.append(code)
            elif body is None or mark not in body:
                bad.append(pos_code)
    return bad


def _read_runbook() -> str | None:
    if _RUNBOOK.is_file():
        return _RUNBOOK.read_text(encoding="utf-8")
    if ASSEMBLED:
        return None
    pytest.fail("源包态缺 campaign runbook —— 判据失效，fail-closed")


def _runbook_violations(text: str) -> list[str]:
    bad: list[str] = []
    scoped = (
        (_RB_S3, _RB_H3, _RB_H4, E_RB_POSITION_3),
        (_RB_S4, _RB_H4, _RB_H9, E_RB_POSITION_4),
        (_RB_S9, _RB_H9, _RB_H10, E_RB_POSITION_9),
    )
    for marks, start, end, pos_code in scoped:
        s, e = text.find(start), text.find(end)
        body = text[s:e] if s != -1 and e != -1 and s < e else None
        for code, mark in marks.items():
            if mark not in text:
                bad.append(code)
            elif body is None or mark not in body:
                bad.append(pos_code)
    if _FP_RB_MARK not in text:
        bad.append(E_FP_RB_MARK)
    return bad


# ---------------------------------------- 流程足迹（RFC-20261223-01）

E_FP_HEAD = "E_FP_HEAD"
E_FP_ARTIFACTS = "E_FP_ARTIFACTS"
E_FP_EXCLUDES = "E_FP_EXCLUDES"
E_FP_VFFAIL = "E_FP_VFFAIL"
E_FP_READ = "E_FP_READ"
E_FP_STOP = "E_FP_STOP"
E_FP_GATE = "E_FP_GATE"
E_FP_POSITION = "E_FP_POSITION"
E_FP_RB_MARK = "E_FP_RB_MARK"

_FP_HEAD = "**流程足迹（每代必出，2026-12-23 落刀；`RFC-20261223-01`）**"
_FP_END = "### 层 2 —— 守卫收益（语料矩阵，小时级）"
_FP_MARKS = {
    E_FP_ARTIFACTS: "固定白名单产物文件种类数",
    E_FP_EXCLUDES: "**排除** dotfile、`_probe*`、scratch、`attempts.jsonl`、已退役 `mech-declares.md`",
    E_FP_VFFAIL: "活跃/归档 `attempts.jsonl` 的**可解析行数**",
    E_FP_READ: "只作**描述性读数，不作因果归因**",
    E_FP_STOP: "反向 ≥ 可判臂对的 3/4 ⇒ 停用本尺",
    E_FP_GATE: "**本条不是门、不进 `atlas_check`**",
}
_FP_RB_MARK = "⑦ **流程足迹**（`RFC-20261223-01`）"


def _fp_violations(text: str) -> list[str]:
    bad = [code for code, mark in _FP_MARKS.items() if mark not in text]
    if _FP_HEAD not in text:
        bad.append(E_FP_HEAD)
    start = text.find(_FP_HEAD)
    end = text.find(_FP_END)
    if start == -1 or end == -1 or not start < end or not all(
            mark in text[start:end] for mark in _FP_MARKS.values()):
        bad.append(E_FP_POSITION)
    return bad


_FP_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop(mark), code) for code, mark in _FP_MARKS.items()
] + [
    (_drop(_FP_HEAD), E_FP_HEAD),
    (lambda t: _relocate(t, _FP_HEAD, _H_9), E_FP_POSITION),
]


def _fp_mutations_hold() -> None:
    text = _read_skill()
    for mutate, expected in _FP_MUTATIONS:
        mutated = mutate(text)
        assert mutated != text, "流程足迹变异未改变文本"
        codes = _fp_violations(mutated)
        assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"


def test_ablate_v32_contract_holds() -> None:
    bad = _v32_violations(_read_skill())
    assert bad == [], "atlas-ablate v3.2 口径契约违规：" + "、".join(bad)
    bad_fp = _fp_violations(_read_skill())
    assert bad_fp == [], "atlas-ablate 流程足迹契约违规：" + "、".join(bad_fp)
    _fp_mutations_hold()


def test_ablate_runbook_v32_contract_holds() -> None:
    text = _read_runbook()
    if text is None:
        return
    bad = _runbook_violations(text)
    assert bad == [], "campaign runbook v3.2 口径契约违规：" + "、".join(bad)


_V32_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop(mark), code)
    for marks in (_V32_DESC, _V32_L1, _V32_L3, _V32_LEDGER, _V32_MATRIX, _V32_GLOBAL)
    for code, mark in marks.items()
]
_V32_MUTATIONS += [
    (lambda t: _relocate(t, _V32_DESC[E_DESC_BUDGET], _H_9), E_POSITION_DESC),
    (lambda t: _relocate(t, _V32_L1[E_COST_GATE], _H_9), E_POSITION_L1),
    (lambda t: _relocate(t, _V32_L3[E_EXERCISE_DEF], _H_9), E_POSITION_L3),
    (lambda t: _relocate(t, _V32_LEDGER[E_LEDGER_REWORK], _H_9), E_POSITION_LEDGER),
    (lambda t: _relocate(t, _V32_MATRIX[E_DRIFT_FIELD], _H_9), E_POSITION_MATRIX),
    (lambda t: t.replace("返工轮次", "返工计数", 1), E_OLD_WORDING),
    (lambda t: t.replace("## 2. 漏斗制三层", "旧口径：每代 12–30 次任务跑\n## 2. 漏斗制三层", 1),
     E_OLD_WORDING),
]


@pytest.mark.parametrize("mutate,expected", _V32_MUTATIONS,
                         ids=[f"v32-{i:02d}->{code}"
                              for i, (_, code) in enumerate(_V32_MUTATIONS)])
def test_ablate_v32_contract_has_signal(
        mutate: Callable[[str], str], expected: str) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _v32_violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"


_RB_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop(mark), code)
    for marks in (_RB_S3, _RB_S4, _RB_S9) for code, mark in marks.items()
]
_RB_MUTATIONS += [
    (lambda t: _relocate(t, _RB_S3[E_RB_BASE], _RB_H10), E_RB_POSITION_3),
    (lambda t: _relocate(t, _RB_S4[E_RB_SEED], _RB_H10), E_RB_POSITION_4),
    (lambda t: _relocate(t, _RB_S9[E_RB_LEDGER], _RB_H3), E_RB_POSITION_9),
]


@pytest.mark.parametrize("mutate,expected", _RB_MUTATIONS,
                         ids=[f"rb-{i:02d}->{code}"
                              for i, (_, code) in enumerate(_RB_MUTATIONS)])
def test_ablate_runbook_v32_contract_has_signal(
        mutate: Callable[[str], str], expected: str) -> None:
    text = _read_runbook()
    if text is None:
        return
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _runbook_violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"
    mutated_fp = text.replace(_FP_RB_MARK, "", 1)
    assert mutated_fp != text, "runbook 流程足迹标记变异未改变文本"
    assert E_FP_RB_MARK in _runbook_violations(mutated_fp)


# ---------------------------------------- 到期待复核（RFC-20261223-03）

E_GD_HEAD = "E_GD_HEAD"
E_GD_BASKET1 = "E_GD_BASKET1"
E_GD_BASKET2 = "E_GD_BASKET2"
E_GD_BASKET3 = "E_GD_BASKET3"
E_GD_INDEX = "E_GD_INDEX"
E_GD_CHECK = "E_GD_CHECK"
E_GD_POSITION = "E_GD_POSITION"
E_GD_RB_MARK = "E_GD_RB_MARK"

_GD_MARKS = {
    E_GD_HEAD: "**到期待复核（每代必出，2026-12-23 增补；`RFC-20261223-03`）**",
    E_GD_BASKET1: "① **判据已满足**",
    E_GD_BASKET2: "② **零到达 / 零触发**",
    E_GD_BASKET3: "③ **流程门**",
    E_GD_INDEX: "**本代新增 / 升格门出生证答案索引**",
    E_GD_CHECK: "**纪律体检**",
}
_GD_RB_MARK = "⑥ **到期待复核**（`RFC-20261223-03`）"


def _gd_violations(text: str) -> list[str]:
    bad = [code for code, mark in _GD_MARKS.items() if mark not in text]
    start = text.find(_GD_MARKS[E_GD_HEAD])
    end = text.find("### 层 2 —— 守卫收益")
    if start == -1 or end == -1 or not start < end or not all(
            mark in text[start:end] for mark in _GD_MARKS.values()):
        bad.append(E_GD_POSITION)
    return bad


def test_ablate_gate_discipline_contract_holds() -> None:
    bad = _gd_violations(_read_skill())
    assert bad == [], "atlas-ablate 到期待复核契约违规：" + "、".join(bad)


_GD_MUTATIONS: list[tuple[Callable[[str], str], str]] = [
    (_drop(mark), code) for code, mark in _GD_MARKS.items()
] + [
    (lambda t: _relocate(t, _GD_MARKS[E_GD_BASKET1], "## 9. 撞到就停（不要自作主张）"),
     E_GD_POSITION),
]


@pytest.mark.parametrize("mutate,expected", _GD_MUTATIONS,
                         ids=[f"gd-{i:02d}->{code}"
                              for i, (_, code) in enumerate(_GD_MUTATIONS)])
def test_ablate_gate_discipline_contract_has_signal(
        mutate: Callable[[str], str], expected: str) -> None:
    text = _read_skill()
    mutated = mutate(text)
    assert mutated != text, "变异未改变文本"
    codes = _gd_violations(mutated)
    assert expected in codes, f"未命中预期码 {expected}，实得 {codes}"


def test_ablate_runbook_gate_discipline_mark() -> None:
    text = _read_runbook()
    if text is None:
        return
    assert _GD_RB_MARK in text, "runbook §8.1 缺 ⑥ 到期待复核"
