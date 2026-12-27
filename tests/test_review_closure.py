#!/usr/bin/env python3
"""`scripts/review_closure.py` 回归测试（D5 / RFC-20261031-02）。

夹具 = 报告目录：最新 `review.json` + `findings/<unit>.r<round>.json`。
覆盖：<2 轮 SKIP / carried / unaccounted WARN / resolves 取证 / 缺取证 /
pre_existing / Major intentional / Critical intentional / unknown resolves /
重复与坏形状（重复指纹整组作废）/ 无指纹回退 / 单元文件错位 / 缺根报告 / prior Critical 降级 /
孤儿单元文件 / **中间轮关闭跨轮持久**（resolves@rN、re-reported-closed@rN、
更晚又 open 作废、轮次倒挂不作数、缺取证不作数、Critical intentional 不作数、
冗余声明进 warnings）/ **--emit-skeleton 义务骨架**。

变异证明（编号属本文件）：M1 摘掉 unaccounted 收集 ⇒ `test_unaccounted_warns` 红；
M2 把缺取证的 resolves 当已关闭 ⇒ `test_resolves_without_evidence_warns` 红；
M3 把 Critical 的 intentional/ignored 当关闭 ⇒ `test_critical_intentional_resolve_warns` 红；
M4 关闭判定改回按新一轮级别 ⇒ `test_prior_critical_downgraded_is_not_closed` 红；
M5 孤儿文件重新静默跳过 ⇒ `test_orphan_unit_file_warns` 红；
M6 只认最新轮证据（摘掉中间轮）⇒ `test_intermediate_resolves_persists_to_later_rounds` 等三条红；
M7 去掉「最后一次证据」判据（轮次单调与 open 重置失效）⇒ 重置与倒挂两条红；
M8 骨架不写文件 ⇒ `test_emit_skeleton_lists_unaccounted` 红；
M9 级别退回「义务侧覆盖本轮级别」⇒ `test_escalated_obligation_still_requires_signature` 红
   （`Major` 在中间轮升为 `Critical` + 无签字 `intentional` 不得算已关；正例对照
   `test_escalation_widening_keeps_legitimate_closure` 保证不刷红正常收口）；
M10 中间轮坏形状退回 exit 2 ⇒ `test_intermediate_declare_bad_shape_warns_not_blocks` 等三条红
   （`(unit, round)` 文件不得覆盖 ⇒ 钉死历史就永久跑不动）；
M11 级别加宽只读 `relevant()` 放行的条目 ⇒ 两条 `pre_existing_escalation_*` 红
   （升级那一轮标 `pre_existing` 就跳过加宽 ⇒ 声明侧与重报侧都能免签关掉；第二轮评审的残留方向）；
M12 `worst_level` 不做 `isinstance` 防护 ⇒ `test_broken_level_does_not_crash_the_ledger` 红
   （历史 `level` 为 list/dict 时抛裸 traceback、退出码 1，违背「只有 0 与 2」）；
M13 最新轮同指纹 open+closed 混排按 `any(closed)` 放行 ⇒ `test_open_and_closed_twin_in_latest_round_carries` 红
   （与中间轮口径不一致，且形态门的去重排除了 fixed 条目、不会替它出声）；
M14 轮次后缀改回宽匹配（认全角/带字母）⇒ `test_non_ascii_round_suffix_becomes_orphan_not_crash` 红
   （`r２` 被当成第 2 轮 ⇒ 闭环义务悄悄清零，比崩更糟）；
M17 签字判据退回 `bool(str(...))` 宽松 ⇒ `test_numeric_signature_does_not_close` 红
   （`disposition_by: 123` / `disposition_evidence: ["x"]` 不是可追责签名）；
M98 中间轮一条坏形状退回**整批没收** ⇒ `test_intermediate_bad_entry_does_not_void_valid_siblings` 红
   （同轮合法声明被一起清零 = 假失忆；正例对照
   `test_resolves_entry_with_string_signer_closes` 保证合法签字照常收口）。
M102 中间轮重复指纹退回「只留第一条」⇒ `test_intermediate_duplicate_fingerprint_voids_whole_group`
   与 `test_intermediate_duplicate_with_bad_entry_still_voids_group` 红
   （冲突声明按书写顺序挑赢家 = 重复指纹口径被改松；整组作废只影响该指纹，
   其他指纹的同轮合法声明照常承重 —— 不退回 M98 的整批没收）。
   注：`M15` / `M16` 编号属 `tests/test_validators.py`（`_code(e)` 与 `validate()` 调用面）。
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from _support.review_scope_core import build_manifest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review_closure.py"


def finding(fp: str, *, level: str = "Critical", target: str = "a.py:1",
            with_fingerprint: bool = True, **kw) -> dict:
    item = {"id": "D1", "level": level, "check": "bug", "target": target,
            "detail": "问题", "rollback": "implement"}
    if with_fingerprint:
        item["fingerprint"] = fp
    item.update(kw)
    return item


def write_report(root: Path, rounds: dict[int, list[dict]], resolves=None,
                 unit: str = "U", declares: dict[int, list[dict]] | None = None,
                 scopes: dict[int, dict] | None = None,
                 latest_extra: dict | None = None,
                 report_root: Path | None = None) -> Path:
    d = root / "report"
    (d / "findings").mkdir(parents=True, exist_ok=True)
    latest = max(rounds)
    for rnd, checks in rounds.items():
        data = {"unit": unit, "round": rnd, "checks": checks, "other": []}
        if declares and rnd in declares:
            data["resolves"] = declares[rnd]
        if scopes and rnd in scopes:
            data["review_scope"] = scopes[rnd]
        (d / "findings" / f"{unit}.r{rnd}.json").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8")
    data = {"unit": unit, "round": latest, "checks": rounds[latest], "other": [],
            "root": str((report_root or root).resolve())}
    if resolves is not None:
        data["resolves"] = resolves
    if scopes and latest in scopes:
        data["review_scope"] = scopes[latest]
    if latest_extra:
        data.update(latest_extra)
    (d / "review.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return d


def run(d: Path, extra: list[str] | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT), "--dir", str(d)] + (extra or [])
    return subprocess.run(cmd, capture_output=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def closure(d: Path) -> dict:
    return json.loads((d / "closure.json").read_text(encoding="utf-8"))


def test_less_than_two_rounds_skips() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")]})
        p = run(d)
        assert p.returncode == 0 and "SKIP" in p.stdout, p.stdout
        assert closure(d)["status"] == "SKIP"


def test_carried_same_fingerprint_passes() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [with_premise("A")]})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "PASS" and len(c["carried"]) == 1 and c["unaccounted"] == []


def test_unaccounted_warns() -> None:
    """M1：上一轮 open Critical 在新一轮既未重报也未 resolves ⇒ WARN。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "WARN"
        assert [x["fingerprint"] for x in c["unaccounted"]] == ["A"]


def test_resolves_with_evidence_passes() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "fixed",
                                    "by": "lead", "evidence": "test green"}])
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "PASS" and len(c["resolved"]) == 1


def test_resolves_without_evidence_warns() -> None:
    """M2：fixed/false_positive 缺签字/取证不得算关闭。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "fixed"}])
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert "A" in c["invalid_resolves"] and c["unaccounted"]


def test_pre_existing_skipped() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", pre_existing=True)], 2: [finding("B")]})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert closure(d)["prior_relevant"] == 0


def test_major_intentional_resolves_passes() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "intentional"}])
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert len(closure(d)["resolved"]) == 1


def test_critical_intentional_resolve_warns() -> None:
    """M3：Critical 不能靠 intentional/ignored 关闭。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "intentional"}])
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert "A" in c["invalid_resolves"] and c["unaccounted"]


def test_unknown_resolves_warns() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "X", "status": "fixed",
                                    "by": "lead", "evidence": "green"}])
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        assert closure(d)["unknown_resolves"] == ["X"]


def test_duplicate_resolves_fails() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "fixed", "by": "l",
                                    "evidence": "e"},
                                   {"fingerprint": "A", "status": "fixed", "by": "l",
                                    "evidence": "e"}])
        p = run(d)
        assert p.returncode == 2 and "重复" in p.stderr


def test_malformed_resolves_fails() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]}, resolves="x")
        p = run(d)
        assert p.returncode == 2 and "resolves" in p.stderr

        d2 = write_report(Path(td) / "r2", {1: [finding("A")], 2: [finding("B")]},
                          resolves=[{"fingerprint": "A", "status": "done"}])
        p2 = run(d2)
        assert p2.returncode == 2 and "status" in p2.stderr


def test_latest_reported_closed_with_evidence_resolves() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("A")],
            2: [finding("A", disposition="fixed", disposition_by="lead",
                        disposition_evidence="test green")],
        })
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert len(c["resolved"]) == 1 and c["resolved"][0]["via"] == "re-reported"


def test_finding_without_fingerprint_uses_hash() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("", with_fingerprint=False)],
            2: [with_premise("", with_fingerprint=False)],
        })
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert len(closure(d)["carried"]) == 1


def test_unit_file_mismatch_fails() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("B")]})
        unit_file = d / "findings" / "U.r2.json"
        data = json.loads(unit_file.read_text(encoding="utf-8"))
        data["round"] = 1
        unit_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        p = run(d)
        assert p.returncode == 2 and "round" in p.stderr


def test_no_prior_unit_skips() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {2: [finding("A")]})
        p = run(d)
        assert p.returncode == 0 and "SKIP" in p.stdout, p.stdout


def test_missing_root_fails() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "report"
        (d / "findings").mkdir(parents=True)
        (d / "findings" / "U.r1.json").write_text("{}", encoding="utf-8")
        p = run(d)
        assert p.returncode == 2 and "review.json" in p.stderr


def test_prior_critical_downgraded_is_not_closed() -> None:
    """M4：关闭与否按**上一轮级别**判 ⇒ prior Critical 降级成 Major 挂 intentional（无签字）不算关闭。"""
    with tempfile.TemporaryDirectory() as td:
        # 变体一：降级 + intentional（无 disposition_by / evidence）
        d = write_report(Path(td), {
            1: [finding("A")],
            2: [finding("A", level="Major", disposition="intentional")],
        })
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "WARN" and c["resolved"] == []
        assert len(c["carried"]) == 1 and len(c["level_downgraded"]) == 1
        assert "降级" in "".join(c["warnings"])

        # 变体二：仅降级、仍 open ⇒ 仍按未关闭跟踪并 WARN
        d2 = write_report(Path(td) / "r2", {
            1: [finding("A")],
            2: [finding("A", level="Major")],
        })
        p2 = run(d2)
        assert p2.returncode == 0 and "WARN" in p2.stdout, p2.stdout
        c2 = closure(d2)
        assert c2["status"] == "WARN" and len(c2["carried"]) == 1
        assert c2["level_downgraded"][0]["latest_level"] == "Major"


def test_prior_critical_rereported_as_critical_passes() -> None:
    """正例对照：级别未变且仍 open ⇒ carried、PASS（不得把正常重报刷红）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [with_premise("A")]})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert closure(d)["level_downgraded"] == []


def test_orphan_unit_file_warns() -> None:
    """M5：`findings/` 里的非本 unit 文件不得静默跳过 ⇒ 闭环义务凭空清零要可见。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {2: [finding("B")]})
        (d / "findings" / "OTHER-REQ.r1.json").write_text(
            json.dumps({"unit": "OTHER-REQ", "round": 1, "checks": [finding("A")]},
                       ensure_ascii=False), encoding="utf-8")
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "WARN" and len(c["warnings"]) == 1
        assert "OTHER-REQ.r1.json" in c["warnings"][0]


# ── 2026-11-01 RFC-20261101-02 D5-a：跨轮关闭持久化 ────────────────────────────────
def fixed_decl(fp: str, **kw) -> dict:
    entry = {"fingerprint": fp, "status": "fixed", "by": "lead", "evidence": "test green"}
    entry.update(kw)
    return entry


def test_intermediate_resolves_persists_to_later_rounds() -> None:
    """M6：中间轮正式关闭的项，后续轮不得再要求交代（关闭是历史事实，不靠每轮重贴）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [], 3: [finding("B")]},
                         declares={2: [fixed_decl("A")]})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "PASS" and c["unaccounted"] == []
        assert len(c["resolved"]) == 1
        assert c["resolved"][0]["via"] == "resolves@r2"
        assert c["resolved"][0]["declared_in_round"] == 2


def test_intermediate_rereported_closure_persists() -> None:
    """中间轮同指纹重报并带签字取证关闭 ⇒ 同样算历史事实（via=re-reported-closed@rN）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("A", level="Major")],
            2: [finding("A", level="Major", disposition="fixed", disposition_by="lead",
                        disposition_evidence="green")],
            3: [finding("B")],
        })
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert c["resolved"][0]["via"] == "re-reported-closed@r2"


def test_reopen_after_intermediate_close_is_unaccounted() -> None:
    """M7：关过之后更晚一轮又 open ⇒ 早先关闭不作数（重置回未交代）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("A", level="Major")], 2: [],
            3: [finding("A", level="Major")], 4: [finding("B")],
        }, declares={2: [fixed_decl("A")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert [u["fingerprint"] for u in c["unaccounted"]] == ["A"]


def test_declare_earlier_than_obligation_does_not_count() -> None:
    """M7：轮次单调 —— r1 的声明关不掉 r2 才出现的义务。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [], 2: [finding("A", level="Major")], 3: [finding("B")]},
                         declares={1: [fixed_decl("A")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        assert [u["fingerprint"] for u in closure(d)["unaccounted"]] == ["A"]


def test_intermediate_close_without_evidence_does_not_count() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [], 3: [finding("B")]},
                         declares={2: [{"fingerprint": "A", "status": "fixed"}]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        assert [u["fingerprint"] for u in closure(d)["unaccounted"]] == ["A"]


def test_intermediate_critical_intentional_does_not_count() -> None:
    """Critical 不因中间轮的 intentional/ignored 而关闭（与最新轮同一判据）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [], 3: [finding("B")]},
                         declares={2: [{"fingerprint": "A", "status": "intentional"}]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        assert [u["fingerprint"] for u in closure(d)["unaccounted"]] == ["A"]


def test_stale_intermediate_declare_warns_but_not_loudly() -> None:
    """匹配不到义务的历史声明进 warnings（可见），但不额外抬状态。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [], 3: [finding("B")]},
                         declares={2: [fixed_decl("A"), fixed_decl("GHOST")]})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "PASS" and len(c["warnings"]) == 1
        assert "GHOST" in c["warnings"][0]


def test_intermediate_declare_bad_shape_warns_not_blocks() -> None:
    """S1：中间轮坏形状不 exit 2 —— `(unit, round)` 文件不得覆盖，钉死历史就永久跑不动。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [], 3: [finding("B")]},
                         declares={2: [{"fingerprint": "A", "status": "done"}]})
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        c = closure(d)
        assert c["status"] == "WARN" and any("形状错" in w for w in c["warnings"])
        assert [x["fingerprint"] for x in c["unaccounted"]] == ["A"]


def test_intermediate_bad_entry_does_not_void_valid_siblings() -> None:
    """M98：中间轮一条写歪只作废它自己 —— 同轮合法声明必须继续承重。

    反例（只读评审第 2 轮的 Major）：r2 同时有合法的 `A/by:"lead"` 与坏掉的 `B/by:123`，
    整批没收会让 A 的关闭凭空消失（实测 `unaccounted 2`）⇒「响亮但不阻断」退化成**假失忆**，
    正是本器要治的那一类。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major"), finding("B", level="Major")],
                                    2: [], 3: []},
                         declares={2: [{"fingerprint": "A", "status": "false_positive",
                                        "by": "lead", "evidence": "复核为误报，附对照记录"},
                                       {"fingerprint": "B", "status": "fixed", "by": 123,
                                        "evidence": "e"}]})
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        c = closure(d)
        assert "A" in {x["fingerprint"] for x in c["resolved"]}, c
        assert "B" not in {x["fingerprint"] for x in c["resolved"]}, c
        assert "B" in {x["fingerprint"] for x in c["unaccounted"]}, c
        assert any("resolves[1].by" in w for w in c["warnings"]), c["warnings"]
        assert c["status"] == "WARN", c["warnings"]


def test_intermediate_duplicate_fingerprint_voids_whole_group() -> None:
    """M102：中间轮同一指纹的多条形状合法声明 ⇒ 整组不作关闭证据。

    冲突声明不能按书写顺序挑第一条承重：`fixed` 在前、`intentional` 在后时，
    「只留第一条」会把该义务刷成已关闭；顺序互换又变成未关闭 —— 同一份历史两种结论。
    """
    scenarios = [
        ([fixed_decl("A"), fixed_decl("A")], "两条相同 fixed"),
        ([fixed_decl("A"), {"fingerprint": "A", "status": "intentional"}], "fixed 在前"),
        ([{"fingerprint": "A", "status": "intentional"}, fixed_decl("A")], "intentional 在前"),
    ]
    for declares, label in scenarios:
        with tempfile.TemporaryDirectory() as td:
            d = write_report(Path(td), {1: [finding("A")], 2: [], 3: [finding("B")]},
                             declares={2: declares})
            p = run(d)
            assert p.returncode == 0, f"{label}: {p.stdout}{p.stderr}"
            c = closure(d)
            assert c["status"] == "WARN", f"{label}: {c}"
            assert [x["fingerprint"] for x in c["unaccounted"]] == ["A"], f"{label}: {c}"
            assert c["resolved"] == [], f"{label}: {c}"
            assert any("重复 fingerprint" in w for w in c["warnings"]), (label, c["warnings"])


def test_intermediate_duplicate_with_bad_entry_still_voids_group() -> None:
    """M102：坏条目与合法条目同指纹 ⇒ 整组不作关闭证据，但其他指纹照常承重。

    `wontfix` 不在 status 闭集，是坏条目；它的 fingerprint 仍参与重复检测，与最新轮
    `resolves_shape_errors` 同口径。同轮的另一个指纹 B 不受影响（B2 的逐条取舍保留）。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("A", level="Major"), finding("B", level="Major")],
            2: [], 3: [],
        }, declares={2: [
            {"fingerprint": "A", "status": "wontfix"},
            fixed_decl("A"),
            fixed_decl("B"),
        ]})
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        c = closure(d)
        assert "A" in {x["fingerprint"] for x in c["unaccounted"]}, c
        assert "B" in {x["fingerprint"] for x in c["resolved"]}, c
        assert c["status"] == "WARN", c["warnings"]
        assert any("wontfix" in w for w in c["warnings"]), c["warnings"]
        assert any("重复 fingerprint" in w for w in c["warnings"]), c["warnings"]


def test_emit_skeleton_lists_unaccounted() -> None:
    """M8：义务骨架 —— 指纹/轮次/定位预填，status/by/evidence 待填。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [finding("B")]})
        out = Path(td) / "skeleton.json"
        p = run(d, ["--emit-skeleton", str(out)])
        assert p.returncode == 0 and "骨架" in p.stdout, p.stdout
        sk = json.loads(out.read_text(encoding="utf-8"))
        assert sk["by"] == "" and len(sk["resolves"]) == 1
        entry = sk["resolves"][0]
        assert entry["fingerprint"] == "A" and entry["status"] == ""
        assert entry["prior_round"] == 1 and entry["target"]
        assert entry["by"] == "" and entry["evidence"] == ""


def test_escalated_obligation_still_requires_signature() -> None:
    """M9：义务级别取所有出现里最严的一档 —— Major 升级为 Critical 后不得无签字关闭。

    方向与 M4 相反：M4 挡「Critical 降级成 Major + intentional」，本条挡
    「同指纹在中间轮被升成 Critical，再挂 intentional（无 by / 无取证）」。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("F1", level="Major")],
            2: [finding("F1", level="Critical", pre_existing=True, disposition="intentional")],
            3: [finding("F2")],
        })
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert [x["fingerprint"] for x in c["unaccounted"]] == ["F1"]
        assert c["resolved"] == []


def test_escalation_widening_keeps_legitimate_closure() -> None:
    """正例对照：升级后的 Critical 只要带签字取证，仍然算关闭（不得把正常收口刷红）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("F1", level="Major")],
            2: [finding("F1", level="Critical", disposition="fixed",
                        disposition_by="lead", disposition_evidence="green")],
            3: [finding("F2")],
        })
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert closure(d)["resolved"][0]["via"] == "re-reported-closed@r2"


def test_pre_existing_escalation_still_widens_level() -> None:
    """M11：升级那一轮顺手标 `pre_existing` 也必须把义务级别加宽。

    加宽此前挂在 `relevant()` 之后 ⇒ `pre_existing=True` 直接跳过，义务仍按陈旧 Major 判，
    最新轮一条无签字无取证的 `intentional` 声明就能把它算成已关（评审打出的残留方向）。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("F1", level="Major")],
            2: [finding("F1", level="Critical", pre_existing=True)],
            3: [finding("F2", level="Major")],
        }, resolves=[{"fingerprint": "F1", "status": "intentional"}])
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert [x["fingerprint"] for x in c["unaccounted"]] == ["F1"]
        assert "F1" in c["invalid_resolves"] and c["resolved"] == []


def test_pre_existing_escalation_blocks_rereported_laundering() -> None:
    """同方向的另一条路径：最新轮把升级后的条目降成 Major + `intentional` 重报。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("F1", level="Major")],
            2: [finding("F1", level="Critical", pre_existing=True)],
            3: [finding("F1", level="Major", disposition="intentional")],
        })
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["resolved"] == [] and [x["fingerprint"] for x in c["carried"]] == ["F1"]


def test_broken_level_does_not_crash_the_ledger() -> None:
    """M12：历史里 `level` 是 list / dict（不可哈希）不得抛裸 traceback。

    本族脚本退出码只有 0 与 2；损坏条目按「不认识的一侧不参与加严」处理，
    仍要给出义务判定，而不是把工具打死（与 S1 同族：历史不得钉死工具）。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("F1", level="Major")],
            2: [finding("F1", level=["Critical"])],           # 形态损坏的升级尝试
            3: [finding("F2", level="Major")],
        }, resolves=[{"fingerprint": "F1", "status": "fixed", "by": "lead", "evidence": "e"}])
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        c = closure(d)
        assert c["status"] == "PASS" and c["resolved"][0]["via"] == "resolves"


def test_open_and_closed_twin_in_latest_round_carries() -> None:
    """M13：同一指纹在最新轮同时出现 open 与已关闭条目 ⇒ 按未关闭跟踪并出声。

    否则 `any(closed)` 会把它算成 resolved，而同样形态在中间轮是被拒的（口径不一致）。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("F1", level="Major")],
            2: [finding("F1", level="Major"),
                finding("F1", level="Major", disposition="fixed",
                        disposition_by="lead", disposition_evidence="e")],
        })
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["resolved"] == [] and [x["fingerprint"] for x in c["carried"]] == ["F1"]
        assert any("形态矛盾" in w for w in c["warnings"])


def test_non_ascii_round_suffix_becomes_orphan_not_crash() -> None:
    """M14：轮次后缀只认纯 ASCII 数字。

    `isdigit()` 对上标 `²` 为真但 `int()` 抛 ValueError ⇒ 裸 traceback、退出码 1（本器只允许 0/2）；
    对全角 `２` 为真且 `int()` 成功 ⇒ 会被静默当成 round 2 甚至充当关闭证据。
    两者都必须落到「孤儿文件」这条响亮路径上。
    """
    for suffix, label in (("²", "上标"), ("２", "全角")):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "report"
            (d / "findings").mkdir(parents=True)
            (d / "findings" / "U.r1.json").write_text(json.dumps(
                {"unit": "U", "round": 1, "other": [],
                 "checks": [finding("A", level="Major")]}, ensure_ascii=False), encoding="utf-8")
            (d / "findings" / f"U.r{suffix}.json").write_text(
                json.dumps({"unit": "U", "round": 2, "other": [], "checks": []}), encoding="utf-8")
            (d / "review.json").write_text(json.dumps(
                {"unit": "U", "round": 3, "other": [], "checks": []}, ensure_ascii=False),
                encoding="utf-8")
            p = run(d)
            assert p.returncode == 0, f"{label}: rc={p.returncode} {p.stdout}{p.stderr}"
            c = closure(d)
            assert c["status"] == "WARN", f"{label}: {c}"
            assert f"U.r{suffix}.json" in "".join(c["warnings"]), (label, c["warnings"])
            assert [x["fingerprint"] for x in c["unaccounted"]] == ["A"], (label, c)


def test_unwritable_report_dir_exits_2_not_traceback() -> None:
    """R-2：`closure.json` 写不出去 ⇒ 响亮 exit 2，不抛裸 PermissionError（退出码只有 0 与 2）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [finding("B")]})
        (d / "closure.json").mkdir()          # 与属主无关的确定性写失败
        p = run(d)
        assert p.returncode == 2, p.stdout + p.stderr
        assert "closure.json" in p.stderr, p.stderr


def test_declared_round_mismatch_is_audible() -> None:
    """R-3：`resolves[].round` 不是死字段 —— 与义务所在轮不一致时出声（判定仍按文件轮次）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Major")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "fixed", "by": "lead",
                                    "evidence": "green", "round": 7}])
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        c = closure(d)
        assert c["status"] == "PASS" and len(c["resolved"]) == 1   # 关闭仍成立
        assert any("round=7" in w and "不一致" in w for w in c["warnings"]), c["warnings"]


def test_numeric_signature_does_not_close() -> None:
    """M17：`disposition_by: 123` + `disposition_evidence: ["x"]` 不是签字。

    这两处此前经 `str()` 判「非空」即算带取证关闭 —— 承重件（谁签的、凭什么关）不能给数字/数组面子。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {
            1: [finding("A", level="Critical")],
            2: [finding("A", level="Critical", disposition="false_positive",
                        disposition_by=123, disposition_evidence=["外层网关已校验"])],
        })
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        c = closure(d)
        # 数字签名不算关闭 ⇒ 回到 carried（仍可见，按设计不抬 WARN）；resolved 必须为空
        assert c["resolved"] == [] and [x["fingerprint"] for x in c["carried"]] == ["A"]


def test_resolves_entry_with_string_signer_closes() -> None:
    """反向对照（正例）：**合法字符串签字**的 `resolves` 声明正常关闭 Critical 义务。

    原文件名写的是「数字签字仍需要字符串」，但体内用的是 `by: "lead"` ⇒ 它从来不是拒绝侧
    钉子（只读评审指出）。拒绝侧由 M98（中间轮坏条目不作数）与转换器 M49 / M51（形状层直接
    拒）钉住；本用例只保证「收紧签字判据」不把正常收口刷红。
    """
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Critical")], 2: [finding("B")]},
                         resolves=[{"fingerprint": "A", "status": "false_positive",
                                    "by": "lead", "evidence": "e"}])
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert closure(d)["resolved"][0]["status"] == "false_positive"


# ---- 跨轮内容封口（RFC-20261103-01；M167 属本文件）-------------------------------

def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scope(path: str, file_sha: str, scope_sha: str) -> dict:
    return {"manifest": "scope-manifest.json", "sha256": scope_sha,
            "files": [{"path": path, "sha256": file_sha, "status": "M"}]}


def test_scope_drift_unreviewed_warns() -> None:
    """M167：摘掉漂移检测 ⇒ 本用例红（r1 审过的文件变了，r2 没审当前内容）。"""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "f.txt").write_bytes(b"two\n")
        scopes = {1: scope("f.txt", sha("one\n"), "1" * 64),
                  2: scope("other.txt", sha("other\n"), "2" * 64)}
        d = write_report(root, {1: [], 2: []}, scopes=scopes, report_root=root)
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "WARN" and len(c["scope_drift"]) == 1
        assert c["scope_drift"][0]["path"] == "f.txt"


def test_scope_drift_covered_by_latest_no_warn() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "f.txt").write_bytes(b"two\n")
        scopes = {1: scope("f.txt", sha("one\n"), "1" * 64),
                  2: scope("f.txt", sha("two\n"), "2" * 64)}
        d = write_report(root, {1: [], 2: []}, scopes=scopes, report_root=root)
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        assert closure(d)["scope_drift"] == []


def test_scope_drift_accepted_no_warn() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "f.txt").write_bytes(b"two\n")
        scopes = {1: scope("f.txt", sha("one\n"), "1" * 64),
                  2: scope("f.txt", sha("two\n"), "2" * 64)}
        drift = {"previous_sha256": "1" * 64, "current_sha256": "2" * 64,
                 "accepted_by": "alice", "accepted_at": "2026-11-03T00:00:00+08:00",
                 "reason": "人工确认接受未复审变化", "reviewed": False}
        d = write_report(root, {1: [], 2: []}, scopes=scopes, report_root=root,
                         latest_extra={"review_scope_drift": drift})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert len(c["scope_drift"]) == 0 and len(c["scope_drift_accepted"]) == 1


def test_scope_drift_without_latest_scope_warns() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "f.txt").write_bytes(b"two\n")
        scopes = {1: scope("f.txt", sha("one\n"), "1" * 64)}
        d = write_report(root, {1: [], 2: []}, scopes=scopes, report_root=root)
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        assert "无法做跨轮内容封口比对" in p.stdout


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, check=True).stdout


def init_scope_repo(root: Path, path: str) -> None:
    git(root, "init", "-q")
    git(root, "config", "core.autocrlf", "false")
    git(root, "config", "user.name", "Atlas Test")
    git(root, "config", "user.email", "atlas@example.invalid")
    (root / path).write_bytes(b"original\n")
    git(root, "add", path)
    git(root, "commit", "-qm", "baseline")


def v2_scope(root: Path, paths: list[str], **source) -> dict:
    manifest = build_manifest(root, paths, **source)
    return {"manifest": "scope-manifest.json", "sha256": manifest["scope_sha256"],
            **{key: manifest[key] for key in ("schema_version", "hash_source", "trees", "files")}}


def scope_drifts(root: Path, prior: dict, latest: dict) -> list[dict]:
    d = write_report(root, {1: [], 2: []}, scopes={1: prior, 2: latest})
    p = run(d)
    assert p.returncode == 0, p.stdout + p.stderr
    result = closure(d)
    assert result["status"] == ("WARN" if result["scope_drift"] else "PASS"), result
    return result["scope_drift"]


def test_v2_index_scope_tracks_member_changes_and_unstaged_drift(tmp_path: Path) -> None:
    member = tmp_path / "member"
    member.mkdir()
    init_scope_repo(tmp_path, "root.txt")
    init_scope_repo(member, "file.txt")
    member_file = member / "file.txt"
    paths = ["root.txt", "member/file.txt"]
    source = {"trees": [".", "member"], "hash_source": "index"}
    (tmp_path / "root.txt").write_bytes(b"reviewed root\n")
    member_file.write_bytes(b"reviewed member\n")
    git(tmp_path, "add", "root.txt")
    git(member, "add", "file.txt")
    prior = v2_scope(tmp_path, paths, **source)
    assert [tree["head"] for tree in prior["trees"]] == ["INDEX", "INDEX"]
    assert scope_drifts(tmp_path, prior, v2_scope(tmp_path, paths, **source)) == []

    member_file.write_bytes(b"changed index\n")
    git(member, "add", "file.txt")
    staged_drift = {"round": 1, "path": "member/file.txt",
                    "prior_sha256": sha("reviewed member\n"), "current_sha256": sha("changed index\n")}
    assert scope_drifts(tmp_path, prior, v2_scope(tmp_path, ["root.txt"], **source)) == [staged_drift]

    latest = v2_scope(tmp_path, paths, **source)
    assert scope_drifts(tmp_path, prior, latest) == []
    member_file.write_bytes(b"changed worktree\n")
    assert git(member, "show", ":file.txt") == b"changed index\n"
    assert scope_drifts(tmp_path, prior, latest) == [
        dict(staged_drift, current_sha256=sha("changed worktree\n"))]
    latest_worktree = v2_scope(tmp_path, paths, trees=source["trees"], hash_source="worktree", head="HEAD")
    assert scope_drifts(tmp_path, prior, latest_worktree) == []
    member_file.write_bytes(b"changed index\n")
    assert scope_drifts(tmp_path, prior, latest) == []


def test_malformed_v2_scope_warns_with_round_and_reason(tmp_path: Path) -> None:
    init_scope_repo(tmp_path, "file.txt")
    valid = v2_scope(tmp_path, ["file.txt"], trees=["."], hash_source="index")
    missing_source = {key: value for key, value in valid["trees"][0].items() if key != "hash_source"}
    cases = [
        (1, {"trees": [missing_source]}, "`trees[0]` 缺键：['hash_source']"),
        (2, {"trees": []}, "`trees` 必须为非空数组"),
        (1, {"trees": [*valid["trees"], None]}, "`trees[1]` 必须为对象"),
        (2, {"hash_source": "worktree"}, "`review_scope.hash_source` 必须等于 trees[].hash_source"),
        (1, {"files": 7}, "`files` 必须为非空数组"),
        (2, {"files": 7}, "`files` 必须为非空数组"),
        (2, {"trees": [*valid["trees"], dict(valid["trees"][0], root="member")],
             "files": [dict(valid["files"][0], path="member", tree="member")]},
         "路径是树根目录本身，不是文件：member"),
    ]
    for round_no, replacement, reason in cases:
        scopes = {1: valid, 2: valid}
        scopes[round_no] = {**valid, **replacement}
        d = write_report(tmp_path, {1: [], 2: []}, scopes=scopes)
        p = run(d)
        assert p.returncode == 0, p.stdout + p.stderr
        result = closure(d)
        assert result["status"] == "WARN" and result["scope_drift"] == []
        assert any(f"r{round_no}" in warning and reason in warning for warning in result["warnings"])


def test_v2_index_scope_distinguishes_deletion_from_missing_path(tmp_path: Path) -> None:
    init_scope_repo(tmp_path, "tracked.txt")
    (tmp_path / "new.txt").write_bytes(b"new\n")
    (tmp_path / "other.txt").write_bytes(b"other\n")
    git(tmp_path, "add", "new.txt", "other.txt")
    source = {"trees": ["."], "hash_source": "index"}
    prior = v2_scope(tmp_path, ["tracked.txt", "new.txt"], **source)
    git(tmp_path, "rm", "tracked.txt")
    git(tmp_path, "rm", "-f", "new.txt")
    latest = v2_scope(tmp_path, ["other.txt"], **source)
    drifts = scope_drifts(tmp_path, prior, latest)
    assert [(entry["path"], entry["current_sha256"]) for entry in drifts] == [
        ("new.txt", None), ("tracked.txt", "absent")]

    deletion = v2_scope(tmp_path, ["tracked.txt", "other.txt"], **source)
    assert scope_drifts(tmp_path, prior, deletion) == [drifts[0]]
    legacy_deletion = dict(scope("tracked.txt", "absent", "1" * 64), hash_source="index")
    assert [entry["path"] for entry in scope_drifts(tmp_path, legacy_deletion, latest)] == ["tracked.txt"]
    assert scope_drifts(tmp_path, legacy_deletion, deletion) == []
    git(tmp_path, "commit", "-qm", "delete tracked path")
    assert scope_drifts(tmp_path, deletion, deletion) == []


def test_v2_index_deletion_detects_changed_head_blob(tmp_path: Path) -> None:
    init_scope_repo(tmp_path, "tracked.txt")
    git(tmp_path, "rm", "tracked.txt")
    (tmp_path / "other.txt").write_bytes(b"other\n")
    git(tmp_path, "add", "other.txt")
    source = {"trees": ["."], "hash_source": "index"}
    prior = v2_scope(tmp_path, ["tracked.txt"], **source)
    assert scope_drifts(tmp_path, prior, v2_scope(tmp_path, ["other.txt"], **source)) == []

    git(tmp_path, "restore", "--source=HEAD", "--staged", "--worktree", "--", "tracked.txt")
    (tmp_path / "tracked.txt").write_bytes(b"new base\n")
    git(tmp_path, "add", "tracked.txt")
    git(tmp_path, "commit", "-qm", "new baseline content", "--", "tracked.txt")
    git(tmp_path, "rm", "tracked.txt")
    latest_without_deletion = v2_scope(tmp_path, ["other.txt"], **source)
    assert scope_drifts(tmp_path, prior, latest_without_deletion) == [
        {"round": 1, "path": "tracked.txt", "prior_sha256": "absent", "current_sha256": "absent",
         "recorded_base_sha256": sha("original\n"), "current_base_sha256": sha("new base\n")}]
    latest_with_deletion = v2_scope(tmp_path, ["tracked.txt", "other.txt"], **source)
    assert scope_drifts(tmp_path, prior, latest_with_deletion) == []


def test_v2_commit_scope_reads_pinned_blob(tmp_path: Path) -> None:
    init_scope_repo(tmp_path, "file.txt")
    source = {"trees": ["."], "hash_source": "commit", "head": "HEAD"}
    prior = v2_scope(tmp_path, ["file.txt"], **source)
    prior_index = v2_scope(tmp_path, ["file.txt"], trees=["."], hash_source="index")
    file = tmp_path / "file.txt"
    file.write_bytes(b"staged after pinned commit\n")
    git(tmp_path, "add", "file.txt")
    assert git(tmp_path, "show", ":file.txt") != b"original\n"
    assert scope_drifts(tmp_path, prior_index, prior) == [
        {"round": 1, "path": "file.txt", "prior_sha256": sha("original\n"),
         "current_sha256": sha("staged after pinned commit\n")}]
    git(tmp_path, "commit", "-qm", "move HEAD away from the pinned commit")
    assert scope_drifts(tmp_path, prior_index, v2_scope(tmp_path, ["file.txt"], **source)) == []
    assert scope_drifts(tmp_path, prior, prior) == []

    file.write_bytes(b"changed worktree\n")
    assert scope_drifts(tmp_path, prior, prior) == [
        {"round": 1, "path": "file.txt", "prior_sha256": sha("original\n"),
         "current_sha256": sha("changed worktree\n")}]


def test_v2_index_scope_binds_git_mode_and_reads_old_scope_by_content(tmp_path: Path) -> None:
    """跨轮内容封口含 Git 文件模式（M413 组）——blob 不变、模式 100644→100755 且最新轮未审 ⇒
    `scope_drift` WARN 点名「文件模式」；最新轮重审当前模式 ⇒ 不告警。前轮记录无模式锚
    （旧版产出）且内容未变 ⇒ 按原摘要读，不误报。"""
    from _support.review_policy import manifest_digest

    init_scope_repo(tmp_path, "file.txt")
    (tmp_path / "file.txt").write_bytes(b"staged\n")
    (tmp_path / "other.txt").write_bytes(b"other\n")
    git(tmp_path, "add", "file.txt", "other.txt")
    source = {"trees": ["."], "hash_source": "index"}
    prior = v2_scope(tmp_path, ["file.txt"], **source)
    assert prior["files"][0].get("git_mode") == "100644"
    latest_other = v2_scope(tmp_path, ["other.txt"], **source)
    assert scope_drifts(tmp_path, prior, latest_other) == []  # 内容与模式都未变

    git(tmp_path, "config", "core.fileMode", "false")  # 工作树与索引一致，只看索引候选的模式变化
    git(tmp_path, "update-index", "--chmod=+x", "file.txt")
    d = write_report(tmp_path, {1: [], 2: []}, scopes={1: prior, 2: latest_other})
    assert run(d).returncode == 0
    result = closure(d)
    assert [(e["path"], e["current_sha256"]) for e in result["scope_drift"]] == [
        ("file.txt", sha("staged\n"))]
    assert any("file.txt" in w and "文件模式" in w for w in result["warnings"]), result["warnings"]
    assert scope_drifts(tmp_path, prior, v2_scope(tmp_path, ["file.txt", "other.txt"], **source)) == []

    for item in prior["files"]:
        item.pop("git_mode")
    prior["sha256"] = manifest_digest(prior["trees"], prior["files"])
    assert scope_drifts(tmp_path, prior, latest_other) == []


@pytest.mark.parametrize("hash_source", ["index", "commit"])
def test_git_scope_distinguishes_crlf_from_unstaged_content(tmp_path: Path, hash_source: str) -> None:
    def git(*args: str) -> bytes:
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True).stdout

    git("init", "-q")
    git("config", "core.autocrlf", "true")
    file = tmp_path / "f.txt"
    file.write_bytes(b"reviewed\r\n")
    git("add", "f.txt")
    git("-c", "user.name=Atlas Test", "-c", "user.email=atlas@example.invalid", "commit", "-qm", "baseline")
    assert git("show", ":f.txt") == b"reviewed\n"

    scopes = {n: dict(scope("f.txt", sha("reviewed\n"), str(n) * 64), hash_source=hash_source)
              for n in (1, 2)}
    d = write_report(tmp_path, {1: [], 2: []}, scopes=scopes)
    for content in (b"reviewed\r\n", b"reviewed\n"):
        file.write_bytes(content)
        assert git("diff", "--", "f.txt") == b""
        p = run(d)
        assert p.returncode == 0, p.stderr
        assert closure(d)["status"] == "PASS"

    file.write_bytes(b"unreviewed\r\n")
    p = run(d)
    assert p.returncode == 0, p.stderr
    drift = closure(d)["scope_drift"]
    assert closure(d)["status"] == "WARN"
    assert [item["path"] for item in drift] == ["f.txt"]

    # 批准旧内容到当前索引的漂移，后续工作树内容仍需重新审查。
    scopes[1]["files"][0]["sha256"] = sha("old\n")
    approval = {"previous_sha256": "1" * 64, "current_sha256": "2" * 64,
                "accepted_by": "alice", "reason": "接受已登记索引内容", "reviewed": False}
    write_report(tmp_path, {1: [], 2: []}, scopes=scopes, latest_extra={"review_scope_drift": approval})
    assert run(d).returncode == 0
    assert closure(d)["status"] == "WARN"
    assert closure(d)["scope_drift_accepted"] == []

    file.write_bytes(b"reviewed\r\n")
    assert run(d).returncode == 0
    assert closure(d)["status"] == "PASS"
    assert [item["path"] for item in closure(d)["scope_drift_accepted"]] == ["f.txt"]


def test_scope_drift_without_report_worktree_warns(tmp_path: Path) -> None:
    scopes = {n: scope("f.txt", sha("reviewed\n"), str(n) * 64) for n in (1, 2)}
    d = write_report(tmp_path, {1: [], 2: []}, scopes=scopes, report_root=tmp_path / "removed")
    p = run(d)
    assert p.returncode == 0, p.stderr
    assert closure(d)["status"] == "WARN"
    assert any("无法做跨轮内容封口比对" in warning for warning in closure(d)["warnings"])


# ---- 连续 carried 的前提复核（RFC-20261104-01 S2）--------------------------------------

def with_premise(fp: str, **kw) -> dict:
    return finding(fp,
                   premise="同一前提：OCR 只按 manifest.coverage.completed 计实审数",
                   discriminating_check={
                       "command": "python3 -m pytest tests/test_cli_review_convert.py -q",
                       "expected_if_false": "若 coverage 回退到 summary，reviewed 会变 6/6 假绿"},
                   **kw)


def test_two_round_carried_requires_premise() -> None:
    """S2-2/M176：连续两轮同指纹 open 且最新轮缺前提 ⇒ premise_required 稳定出现。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("A")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "WARN" and len(c["premise_required"]) == 1
        assert c["premise_required"][0]["missing"] == ["premise", "discriminating_check"]
        # 同一夹具连跑两次：条目序与内容逐字节稳定（防把红灯训练成噪声）
        first = json.dumps({"p": c["premise_required"], "w": c["warnings"]}, ensure_ascii=False)
        run(d)
        second = json.dumps({"p": closure(d)["premise_required"],
                             "w": closure(d)["warnings"]}, ensure_ascii=False)
        assert first == second


def test_two_round_carried_with_premise_passes() -> None:
    """S2-1：字段齐全 ⇒ 不产生新 WARN。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [with_premise("A")]})
        p = run(d)
        assert p.returncode == 0 and "PASS" in p.stdout, p.stdout
        c = closure(d)
        assert c["status"] == "PASS" and c["premise_required"] == []


def test_single_round_carried_no_premise() -> None:
    """S2-4：只有最新 1 轮 open ⇒ 首轮不要求前提。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("B")], 2: [finding("A")]},
                         resolves=[{"fingerprint": "B", "status": "fixed",
                                    "by": "lead", "evidence": "test green"}])
        p = run(d)
        assert p.returncode == 0, p.stdout
        assert closure(d)["premise_required"] == []


def test_resolved_round_breaks_streak() -> None:
    """S2-6：上一轮已 resolves 关闭、最新又 open ⇒ 重新开启不算连续。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("A")], 3: [finding("A")]},
                         declares={2: [{"fingerprint": "A", "status": "fixed",
                                        "by": "lead", "evidence": "test green"}]})
        p = run(d)
        assert p.returncode == 0, p.stdout
        assert closure(d)["premise_required"] == []


def test_round_gap_is_not_consecutive() -> None:
    """S2-5：{1,3} 缺 r2 ⇒ 轮差 3-1=2，不构成连续（依据是轮差，不是 events 相邻性）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 3: [finding("A")]})
        p = run(d)
        assert p.returncode == 0, p.stdout
        assert closure(d)["premise_required"] == []


def test_same_round_duplicate_deduped_in_round() -> None:
    """S2-11：同轮重复只在本轮内去重 ⇒ 本轮一次；跨轮 prior_fps 命中不把 streak 归 N/A。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A"), finding("A")], 2: [finding("A")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        assert "prior fingerprint 重复" in p.stdout
        c = closure(d)
        assert len(c["premise_required"]) == 1


def test_same_round_duplicate_keeps_strictest_level() -> None:
    """S2-11：同轮 Major+Critical 重复去重后等级仍取最严档（Critical）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")],
                                    2: [finding("A", level="Major"),
                                        finding("A", level="Critical")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert len(c["premise_required"]) == 1
        assert c["premise_required"][0]["level"] == "Critical"


def test_third_round_missing_premise_warns() -> None:
    """S2-12/M176b：r2 有字段、r3 无 ⇒ 仍触发；旧公式（prior_round=r1）会得 3-1=2 ⇒ N/A ⇒ 红。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [with_premise("A")], 3: [finding("A")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert len(c["premise_required"]) == 1
        assert c["premise_required"][0]["prev_round"] == 2


def test_four_round_streak_still_warns() -> None:
    """S2-13：四轮同指纹均 open、全缺字段 ⇒ 最新轮 r4 仍触发（M176b 下红）。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A")], 2: [finding("A")],
                                    3: [finding("A")], 4: [finding("A")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert len(c["premise_required"]) == 1
        assert c["premise_required"][0]["prev_round"] == 3


def test_level_change_still_requires_premise() -> None:
    """S2-8：Critical → Major 仍 open ⇒ 级别变化不是关闭，照样要求前提。"""
    with tempfile.TemporaryDirectory() as td:
        d = write_report(Path(td), {1: [finding("A", level="Critical")],
                                    2: [finding("A", level="Major")]})
        p = run(d)
        assert p.returncode == 0 and "WARN" in p.stdout, p.stdout
        c = closure(d)
        assert len(c["premise_required"]) == 1
        assert c["premise_required"][0]["level"] == "Major"
