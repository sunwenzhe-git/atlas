"""源仓 issue 修复 Skill 的措辞与位置钉；不据此推断模型已执行。"""
from pathlib import Path
import re

import pytest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "atlas-issue-fix" / "SKILL.md"
# 每处约束只有一个权威段。移动到另一段不能靠全文命中通过。
RULES = {
    "E_TRIAGE": (1, "核对原 issue、修复提交和原 RFC 理由"),
    "E_REPORT": (1, "已有离线记录只用 `atlas report --sync-offline <文件>`"),
    "E_FAMILY": (2, "写入者、读取者、独立计算者"),
    "E_LIST": (2, "新增名单须说明为何不能复用既有判据"),
    "E_REPLAY": (2, "提交前独立复验"),
    "E_COUNTER": (2, "真实样本@commit 和应判不中的反例"),
    "E_RESIDUAL": (2, "残留未清或无法验证不得收口"),
    "E_SCOPE": (3, "同一行为的兄弟实例不算无关重构"),
    "E_GOLDEN": (4, "行为变化不得靠重录掩盖"),
    "E_CLOSE": (5, "核对 §2 的复验结论"),
}


def _violations(text: str) -> set[str]:
    sections = re.split(r"(?m)^## (\d+)\. ", text)
    bodies = dict(zip(sections[1::2], sections[2::2]))
    return {code for code, (section, needle) in RULES.items()
            if needle not in bodies.get(str(section), "") or text.count(needle) != 1}


def test_issue_fix_contract() -> None:
    assert not _violations(SKILL.read_text(encoding="utf-8"))


@pytest.mark.parametrize("code", RULES)
def test_issue_fix_contract_rejects_drop_and_move(code: str) -> None:
    text = SKILL.read_text(encoding="utf-8")
    needle = RULES[code][1]
    assert text.count(needle) == 1
    dropped = text.replace(needle, "")
    assert _violations(dropped) == {code}
    assert _violations(dropped + "\n" + needle) == {code}
