#!/usr/bin/env python3
"""`cli_review_convert.py` 的假绿测试（`gates.md` 假绿测试义务）。

每条用例 = 一个「喂坏输入必红 / 喂好输入必绿」的证明：
未知严重度 / 缺实审数 / 缺应审口径 / 覆盖旧轮 ⇒ 各自 exit 2（响亮，不静默）；
Critical ⇒ exit 1 + FAIL；M<N ⇒ WARN；other 不计门禁；产物三件形态；
delta v3（head_sha / reviewed_files / selected / target 成员）；
`--resolves` 两形态与坏形状（拒绝且不留半截产物）；README 渲染升级复议与跨轮声明条数；
`ocr scan` 的 `success` 完成态；无 coverage ⇒ 点名「实审数取自评」。
变异证明（编号属本文件）：**M42** 摘 `resolves` 落键 / **M43** 无 coverage 不点名 / **M46** N/M 下限退回 `M<N` 单边（多报静默通过）/
**M44** README 不渲染 ⇒ 各自红；**M45**（`_support/review_policy.py` 摘 `success` 词表，编号属本文件）⇒ 本文件与 `test_review_report.py` 各红一条；
**M49** 形状层摘掉 `by`/`evidence` 的字符串判据 ⇒ `test_resolves_numeric_signer_refused` 红；
**M51** 批级缺省签字人退回 `str()` 洗白 ⇒ `test_resolves_default_signer_must_be_string` 红
（`{"by": 123}` 变 `"123"` 后继承进每一条声明 ⇒ Critical 被数字签名关掉；合法缺省继承的正例对照
= `test_resolves_object_form_inherits_default_signer`）；**M358**（issue #112）撤掉转换器
继承来源核验 ⇒ 伪造继承（无前轮 findings 记录）钉红。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "cli_review_convert.py"


def run(tmp_path: Path, payload: dict | None, *, unit: str = "B1", extra: list[str] | None = None,
        infile: str = "ocr.json") -> subprocess.CompletedProcess:
    d = tmp_path / "report"
    inp = tmp_path / infile
    if payload is not None:
        inp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    cmd = [sys.executable, str(SCRIPT), "--root", str(tmp_path), "--input", str(inp),
           "--out", "report", "--unit", unit, "--round", "1"]
    return subprocess.run(cmd + (extra or []), capture_output=True, text=True)


def ok_payload(comments: list[dict] | None = None, files_reviewed: int = 2, *,
               status: str = "completed", coverage: dict | None = None) -> dict:
    payload = {"status": status, "summary": {"files_reviewed": files_reviewed, "comments":
               len(comments or [])}, "comments": comments or [], "warnings": []}
    if coverage is not None:
        payload["manifest"] = {"coverage": coverage}
    return payload


def coverage(completed=(), failed=(), waived=(), reused=(), selected=None) -> dict:
    def paths(items):
        return [{"path": p} for p in items]

    if selected is None:
        selected = list(dict.fromkeys([*completed, *reused, *failed, *waived]))
    return {"completed": paths(completed), "failed": paths(failed),
            "waived": paths(waived), "reused": paths(reused),
            "selected": paths(selected)}


C = {"path": "src/a.ts", "content": "覆盖了原文件", "start_line": 88, "end_line": 88,
     "category": "bug", "severity": "critical", "suggestion_code": "先查重再写"}


def test_unknown_severity_refused(tmp_path: Path) -> None:
    bad = ok_payload([dict(C, severity="catastrophic")])
    r = run(tmp_path, bad, extra=["--expected-files", "2"])
    assert r.returncode == 2 and "严重度" in r.stderr


def test_missing_summary_refused(tmp_path: Path) -> None:
    r = run(tmp_path, {"status": "completed", "comments": []}, extra=["--expected-files", "2"])
    assert r.returncode == 2 and "files_reviewed" in r.stderr


def test_missing_expected_scope_refused(tmp_path: Path) -> None:
    r = run(tmp_path, ok_payload())  # 无 --from/--to 也无 --expected-files
    assert r.returncode == 2 and "应审" in r.stderr


def test_critical_fails(tmp_path: Path) -> None:
    r = run(tmp_path, ok_payload([C]), extra=["--expected-files", "1"])
    assert r.returncode == 1
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["status"] == "FAIL" and review["ok"] is False
    assert review["checks"][0]["level"] == "Critical" and review["checks"][0]["rollback"] == "implement"


def test_partial_coverage_warns(tmp_path: Path) -> None:
    r = run(tmp_path, ok_payload([], files_reviewed=1), extra=["--expected-files", "3"])
    assert r.returncode == 0
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["status"] == "WARN"


def test_same_unit_round_refuses_overwrite(tmp_path: Path) -> None:
    run(tmp_path, ok_payload(), extra=["--expected-files", "2"])
    r = run(tmp_path, ok_payload(), extra=["--expected-files", "2"])
    assert r.returncode == 2 and "不得覆盖" in r.stderr


def test_other_category_not_gated(tmp_path: Path) -> None:
    # files_reviewed 必须与 --expected-files 相等：M>N 现在同样抬下限（见 test_reviewed_exceeds_expected）
    r = run(tmp_path, ok_payload([dict(C, severity="low", category="other")], files_reviewed=1),
            extra=["--expected-files", "1"])
    assert r.returncode == 0
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["checks"] == [] and len(review["other"]) == 1 and review["status"] == "PASS"


def test_outputs_three_artifacts(tmp_path: Path) -> None:
    r = run(tmp_path, ok_payload([dict(C, severity="medium")], files_reviewed=1),
            extra=["--expected-files", "1"])
    assert r.returncode == 0
    rep = tmp_path / "report"
    f1 = rep / "findings" / "B1.r1.json"
    assert json.loads(f1.read_text())["status"] == "WARN"  # medium → Major ⇒ WARN
    readme = (rep / "README.md").read_text()
    assert "## 1. 审查总结" in readme and "应审 1 / 实审 1" in readme and "优化建议" in readme


def test_high_maps_to_major(tmp_path: Path) -> None:
    r = run(tmp_path, ok_payload([dict(C, severity="high")]), extra=["--expected-files", "1"])
    assert r.returncode == 0
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["checks"][0]["level"] == "Major" and review["status"] == "WARN"


# ── 2026-10-21 D129：fingerprint 生成与 round 4 升级复议约束 ──────────────────────
def test_converts_checks_with_fingerprint_and_v2_schema(tmp_path: Path) -> None:
    """D129：转换器产出的 checks 带有去重 fingerprint，默认 schema_version 为 2。"""
    r = run(tmp_path, ok_payload([dict(C, severity="high")]), extra=["--expected-files", "1"])
    assert r.returncode == 0
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["schema_version"] == 2
    c = review["checks"][0]
    assert "fingerprint" in c and len(c["fingerprint"]) == 16
    assert c["pre_existing"] is False
    assert c["disposition"] == "open"


def test_round_4_refuses_without_escalation(tmp_path: Path) -> None:
    """D129：round >= 4 必须显式声明 --escalate-to、--escalate-reason 与 --escalate-approved-by。"""
    # 无 escalation ⇒ 拒绝
    r = run(tmp_path, ok_payload(), extra=["--expected-files", "1", "--round", "4"])
    assert r.returncode == 2 and "4 轮收敛上限" in r.stderr

    # 降版不得开后门（评审 Minor：轮次上限属过程收敛纪律，与报告形态版本无关）
    r1 = run(tmp_path, ok_payload(), extra=["--expected-files", "1", "--round", "5",
                                            "--schema-version", "1"])
    assert r1.returncode == 2 and "4 轮收敛上限" in r1.stderr, r1.stderr

    # 缺批准人 ⇒ 拒绝（issue #124：契约把 approved_by 列为必填，转换器须同判）
    r_no = run(tmp_path, ok_payload(), extra=[
        "--expected-files", "1", "--round", "4",
        "--escalate-to", "arch-lead", "--escalate-reason", "收敛争议复议",
    ])
    assert r_no.returncode == 2 and "escalate-approved-by" in r_no.stderr, r_no.stderr

    # 三项齐全 ⇒ 放行并记入报告
    r2 = run(tmp_path, ok_payload(), extra=[
        "--expected-files", "1", "--round", "4",
        "--escalate-to", "arch-lead", "--escalate-reason", "收敛争议复议",
        "--escalate-approved-by", "arch-owner",
    ])
    assert r2.returncode == 0
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["escalation"] == {"to": "arch-lead", "reason": "收敛争议复议",
                                    "approved_by": "arch-owner"}


def test_fingerprint_stable_across_line_numbers(tmp_path: Path) -> None:
    """D129 评审 Major 修正：target 的行号区间（`src/a.ts:12-15`）不得进入指纹。

    CLI 恒产 `path:start-end` 形态；若指纹含行号，同一问题在下一轮因行号漂移得到新指纹
    ⇒ 去重门永不命中，「不重复已贴出的发现」落空。本钉两侧：行号不同 ⇒ 指纹同；
    内容不同 ⇒ 指纹不同（防「一律常量化」把去重做成恒同）。
    """
    r_a = run(tmp_path, ok_payload([dict(C, severity="high", start_line=12, end_line=15)]),
              unit="FP-A", extra=["--expected-files", "3"])
    assert r_a.returncode == 0
    r_b = run(tmp_path, ok_payload([dict(C, severity="high", start_line=34, end_line=34)]),
              unit="FP-B", extra=["--expected-files", "3"])
    assert r_b.returncode == 0
    fp_a = json.loads((tmp_path / "report" / "findings" / "FP-A.r1.json").read_text())
    fp_b = json.loads((tmp_path / "report" / "findings" / "FP-B.r1.json").read_text())
    assert fp_a["checks"][0]["fingerprint"] == fp_b["checks"][0]["fingerprint"], (
        "行号漂移后指纹变化 ⇒ 去重门永不命中")

    r_c = run(tmp_path, ok_payload([dict(C, severity="high", content="另一类空引用")]),
              unit="FP-C", extra=["--expected-files", "3"])
    assert r_c.returncode == 0
    fp_c = json.loads((tmp_path / "report" / "findings" / "FP-C.r1.json").read_text())
    assert fp_c["checks"][0]["fingerprint"] != fp_a["checks"][0]["fingerprint"], (
        "不同内容指纹相同 ⇒ 去重门误杀真问题")


# ── 2026-10-31 RFC-20261031-01 Batch A：coverage 权威 + CLI 失败面 ──────────────
def _review(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "report" / "review.json").read_text())


def test_coverage_completed_is_reviewed_not_summary(tmp_path: Path) -> None:
    """M37：coverage.completed 是实审权威，summary 只作自报。

    变异证明 M37：摘掉 coverage 读取（退回 summary）⇒ 本用例红。
    """
    payload = ok_payload(
        [], files_reviewed=6, status="partial",
        coverage=coverage(
            completed=("src/a.ts", "src/b.ts", "src/c.ts"),
            failed=("src/e.ts",), waived=("src/f.ts",),
            selected=("src/a.ts", "src/b.ts", "src/c.ts", "src/e.ts", "src/f.ts"),
        ),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "5"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["reviewed"] == 3
    assert review["expected"] == 5
    assert review["cli_status"] == "partial"
    assert review["failed_files"] == ["src/e.ts"]
    assert review["waived_files"] == ["src/f.ts"]
    assert review["status"] == "WARN"
    assert any("summary.files_reviewed=6" in w for w in review["cli_warnings"])


def test_coverage_partial_with_critical_still_fails(tmp_path: Path) -> None:
    """CLI partial 只抬 WARN，不得把 Critical 降级。"""
    payload = ok_payload(
        [dict(C, severity="critical")], files_reviewed=3, status="partial",
        coverage=coverage(completed=("src/a.ts", "src/b.ts"), failed=("src/c.ts",)),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "3"])
    assert r.returncode == 1
    assert _review(tmp_path)["status"] == "FAIL"


def test_coverage_empty_completed_refused(tmp_path: Path) -> None:
    """有 coverage 但 completed 为空且无 findings ⇒ 没有发生审查，拒绝产出。"""
    payload = ok_payload(
        [], files_reviewed=3, status="failed",
        coverage=coverage(completed=(), failed=("src/a.ts", "src/b.ts", "src/c.ts")),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "3"])
    assert r.returncode == 2 and "没有发生审查" in r.stderr


def test_coverage_missing_completed_refused(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=3, status="partial")
    payload["manifest"] = {"coverage": {"selected": [{"path": "src/a.ts"}]}}
    r = run(tmp_path, payload, extra=["--expected-files", "3"])
    assert r.returncode == 2 and "completed" in r.stderr


def test_summary_coverage_mismatch_uses_coverage(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=6, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts", "src/c.ts", "src/d.ts")),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "4"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["reviewed"] == 4 and review["status"] == "PASS"
    assert any("summary.files_reviewed=6" in w for w in review["cli_warnings"])


def test_reused_not_counted_as_reviewed(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts"), reused=("src/c.ts",)),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "3"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["reviewed"] == 2 and review["status"] == "WARN"
    assert review["reused_files"] == ["src/c.ts"]


def test_failed_files_with_complete_status_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts"), failed=("src/c.ts",)),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "3"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["reviewed"] == 2 and review["status"] == "WARN"
    assert review["failed_files"] == ["src/c.ts"]


def test_unknown_cli_status_recorded_not_floor(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=2, status="weird",
        coverage=coverage(completed=("src/a.ts", "src/b.ts")),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "2"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["cli_status"] == "unknown" and review["status"] == "PASS"
    assert any("未知 CLI status" in w for w in review["cli_warnings"])


def test_skipped_cli_status_recorded_not_floor(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=2, status="skipped",
        coverage=coverage(completed=("src/a.ts", "src/b.ts")),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "2"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["cli_status"] == "skipped" and review["status"] == "PASS"


def test_no_completed_with_findings_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [dict(C, severity="high")], files_reviewed=1, status="failed",
        coverage=coverage(completed=(), failed=("src/a.ts",)),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "1"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["reviewed"] == 0 and review["status"] == "WARN"
    assert review["failed_files"] == ["src/a.ts"]


def test_coverage_path_normalization_dedup(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=2, status="complete",
        coverage=coverage(completed=("src\\a.ts", "src/a.ts"),
                          selected=("src\\a.ts", "src/a.ts")),
    )
    r = run(tmp_path, payload, extra=["--expected-files", "1"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["reviewed"] == 1 and review["status"] == "PASS"


def test_comments_null_refused(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=2)
    payload["comments"] = None
    r = run(tmp_path, payload, extra=["--expected-files", "2"])
    assert r.returncode == 2 and "comments" in r.stderr


def test_no_coverage_falls_back_to_summary(tmp_path: Path) -> None:
    r = run(tmp_path, ok_payload([], files_reviewed=2, status="complete"),
            extra=["--expected-files", "2"])
    assert r.returncode == 0
    review = _review(tmp_path)
    assert review["reviewed"] == 2 and review["status"] == "PASS"
    assert "failed_files" not in review


# ── 2026-10-31 RFC-20261031-01 Batch B：delta v3 ───────────────────────────────
def test_delta_v3_clean_uses_completed_and_head_sha(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=3, status="complete",
                         coverage=coverage(completed=("src/a.ts", "src/b.ts", "src/c.ts")))
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--base-sha", "111", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["schema_version"] == 3
    assert review["head_sha"] == "222"
    assert review["reviewed_files"] == ["src/a.ts", "src/b.ts", "src/c.ts"]
    assert review["status"] == "PASS" and "delta_warnings" not in review


def test_delta_v3_missing_head_sha_refused(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=3, status="complete",
                         coverage=coverage(completed=("src/a.ts", "src/b.ts", "src/c.ts")))
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--base-sha", "111"])
    assert r.returncode == 2 and "head_sha" in r.stderr


def test_delta_v3_without_coverage_or_reviewed_files_refused(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=3, status="complete")
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 2 and "reviewed_files" in r.stderr


def test_delta_v3_explicit_reviewed_files_without_coverage(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=3, status="complete")
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222",
                                       "--reviewed-files", "src/a.ts,src/b.ts,src/c.ts"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["schema_version"] == 3
    assert review["reviewed_files"] == ["src/a.ts", "src/b.ts", "src/c.ts"]
    assert review["status"] == "PASS"


def test_delta_v3_reviewed_files_from_completed_not_findings(tmp_path: Path) -> None:
    payload = ok_payload([dict(C, severity="high")], files_reviewed=3, status="complete",
                         coverage=coverage(completed=("src/a.ts", "src/b.ts", "src/c.ts")))
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["reviewed_files"] == ["src/a.ts", "src/b.ts", "src/c.ts"]
    assert review["status"] == "WARN"  # high → Major；不是 reviewed_files 1/3
    assert "delta_warnings" not in review


def test_delta_v3_clean_reused_warns_m_le(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts"), reused=("src/c.ts",)),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222",
                                       "--reviewed-files", "src/a.ts,src/b.ts"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["reviewed"] == 2 and review["reviewed_files"] == ["src/a.ts", "src/b.ts"]
    assert review["reused_files"] == ["src/c.ts"]
    assert review["status"] == "WARN" and "delta_warnings" not in review


def test_delta_v3_count_mismatch_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts")),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222",
                                       "--reviewed-files", "src/a.ts,src/b.ts,src/c.ts"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["reviewed"] == 2 and len(review["reviewed_files"]) == 3
    assert any("reviewed_files" in w and "reviewed" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"


def test_delta_v3_selected_mismatch_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts", "src/c.ts"),
                          selected=("src/a.ts", "src/b.ts", "src/c.ts", "src/d.ts")),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("selected_files" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"


def test_delta_v3_target_outside_reviewed_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [dict(C, severity="low", path="src/c.ts")], files_reviewed=2, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts")),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "2",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("src/c.ts" in w and "reviewed_files" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"


def test_delta_v3_target_on_failed_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [dict(C, severity="low", path="src/c.ts")], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts"), failed=("src/c.ts",)),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("failed_files" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"


def test_delta_v2_missing_head_sha_warns(tmp_path: Path) -> None:
    payload = ok_payload([dict(C, severity="low")], files_reviewed=2, status="complete",
                         coverage=coverage(completed=("src/a.ts", "src/b.ts")))
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "2",
                                       "--delta-only", "--schema-version", "2", "--base-sha", "111"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["schema_version"] == 2
    assert review["reviewed_files"] == ["src/a.ts"]  # v2 legacy：findings 反推
    assert any("v2 delta 缺 head_sha" in w for w in review["delta_warnings"])
    assert review["status"] == "PASS"  # v2 兼容：提示不改变 report status


def test_delta_v3_empty_reviewed_files_refused(tmp_path: Path) -> None:
    payload = ok_payload([dict(C, severity="low")], files_reviewed=1, status="complete",
                         coverage=coverage(completed=(), failed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "1",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 2 and "reviewed_files" in r.stderr


def test_delta_v3_missing_target_skips_membership(tmp_path: Path) -> None:
    payload = ok_payload(
        [{"content": "定位失败", "category": "bug", "severity": "low"}],
        files_reviewed=2, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts")),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "2",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert "delta_warnings" not in review and review["status"] == "PASS"


def test_delta_v3_reviewed_failed_overlap_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=1, status="complete",
        coverage=coverage(completed=("src/a.ts",), failed=("src/a.ts",),
                          selected=("src/a.ts",)),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "1",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("交集" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"


def test_delta_v3_explicit_conflicts_with_coverage_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=3, status="complete",
        coverage=coverage(completed=("src/a.ts", "src/b.ts", "src/c.ts")),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "3",
                                       "--delta-only", "--head-sha", "222",
                                       "--reviewed-files", "src/x.ts,src/y.ts,src/z.ts"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("coverage.completed" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"


def test_delta_v3_selected_empty_warns(tmp_path: Path) -> None:
    payload = ok_payload(
        [], files_reviewed=1, status="complete",
        coverage=coverage(completed=("src/a.ts",), selected=()),
    )
    r = run(tmp_path, payload, extra=["--round", "2", "--expected-files", "1",
                                       "--delta-only", "--head-sha", "222"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("selected_files" in w for w in review["delta_warnings"])
    assert review["status"] == "WARN"



# ── 2026-11-01 RFC-20261101-02：--resolves 输入、scan 词表、无 coverage 点名、README ─────
def _write(tmp_path: Path, name: str, content) -> str:
    p = tmp_path / name
    p.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    return str(p)


def test_resolves_array_form(tmp_path: Path) -> None:
    """M42：`--resolves` 数组形态原样落 `review.json.resolves`（语义留给 review_closure）。"""
    src = _write(tmp_path, "resolves.json",
                 [{"fingerprint": "A", "status": "fixed", "by": "lead", "evidence": "green"}])
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["resolves"] == [{"fingerprint": "A", "status": "fixed", "by": "lead",
                                   "evidence": "green"}]
    assert review["status"] == "PASS"  # 声明不改变本报告状态（非门）


def test_resolves_object_form_inherits_default_signer(tmp_path: Path) -> None:
    src = _write(tmp_path, "resolves.json", {
        "by": "lead",
        "resolves": [{"fingerprint": "A", "status": "fixed", "evidence": "green"},
                     {"fingerprint": "B", "status": "false_positive", "by": "other",
                      "evidence": "e"}],
    })
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src])
    assert r.returncode == 0, r.stderr
    entries = _review(tmp_path)["resolves"]
    assert entries[0]["by"] == "lead" and entries[1]["by"] == "other"


def test_resolves_bad_shape_refused(tmp_path: Path) -> None:
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    for name, content, needle in (
        ("r1.json", "x", "--resolves"),
        ("r2.json", [], "没有任何声明"),
        ("r3.json", [{"fingerprint": "A", "status": "done"}], "status"),
        ("r4.json", [{"fingerprint": "", "status": "fixed"}], "fingerprint"),
        ("r5.json", [{"fingerprint": "A", "status": "fixed", "by": "l", "evidence": "e"},
                     {"fingerprint": "A", "status": "fixed", "by": "l", "evidence": "e"}], "重复"),
    ):
        src = _write(tmp_path, name, content)
        r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src])
        assert r.returncode != 0 and needle in r.stderr, (name, r.stderr)


def test_resolves_bad_shape_writes_nothing(tmp_path: Path) -> None:
    """坏声明必须在落盘前拒绝 —— 不留半截产物（同 (unit, round) 不得覆盖会挡住重跑）。"""
    src = _write(tmp_path, "resolves.json", [{"fingerprint": "A", "status": "nope"}])
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src])
    assert r.returncode != 0, r.stderr
    assert not (tmp_path / "report" / "review.json").exists()


def test_scan_success_status_recorded_faithfully(tmp_path: Path) -> None:
    """D5-c：`ocr scan` 的 `status="success"` 是完成态，不再假记 unknown、也不抬下限。"""
    payload = ok_payload([], files_reviewed=1, status="success",
                         coverage=coverage(completed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--expected-files", "1"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["cli_status"] == "success" and review["status"] == "PASS"
    assert not any("未知 CLI status" in w for w in review["cli_warnings"])


def test_missing_coverage_names_self_reported_m(tmp_path: Path) -> None:
    """M43：无 coverage ⇒ 点名「M 取自评、可被高估」，但只点名不改状态。"""
    r = run(tmp_path, ok_payload([], files_reviewed=1), extra=["--expected-files", "1"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert any("无 manifest.coverage" in w and "自评" in w for w in review["cli_warnings"])
    assert review["status"] == "PASS"
    readme = (tmp_path / "report" / "README.md").read_text(encoding="utf-8")
    assert "无 manifest.coverage" in readme


def test_reviewed_exceeds_expected_warns(tmp_path: Path) -> None:
    """M46：无 coverage 时 CLI 自评可把 M 报大 —— M>N 同样抬 WARN 下限，不静默通过。"""
    payload = ok_payload([], files_reviewed=999)
    r = run(tmp_path, payload, extra=["--expected-files", "2"])
    assert r.returncode == 0, r.stderr
    review = _review(tmp_path)
    assert review["reviewed"] == 999 and review["expected"] == 2
    assert review["status"] == "WARN" and review["ok"] is True
    readme = (tmp_path / "report" / "README.md").read_text(encoding="utf-8")
    assert "应审 2 / 实审 999" in readme and "多报" in readme


def test_readme_renders_escalation_and_resolves(tmp_path: Path) -> None:
    """M44：4 轮上限升级复议与跨轮声明必须在人读的 README 里可见。"""
    src = _write(tmp_path, "resolves.json",
                 [{"fingerprint": "A", "status": "fixed", "by": "lead", "evidence": "green"}])
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src,
                                      "--escalate-to", "human-owner",
                                      "--escalate-reason", "达到收敛上限需拍板",
                                      "--escalate-approved-by", "lead-signer"])
    assert r.returncode == 0, r.stderr
    readme = (tmp_path / "report" / "README.md").read_text(encoding="utf-8")
    assert "升级复议" in readme and "human-owner" in readme and "达到收敛上限需拍板" in readme
    assert "lead-signer" in readme
    assert "跨轮关闭声明：1 条" in readme


def test_resolves_numeric_signer_refused(tmp_path: Path) -> None:
    """M49：`--resolves` 的 `by` / `evidence` 给了数字或数组 ⇒ 形状错，拒绝产出。"""
    src = _write(tmp_path, "bad.json", {"resolves": [{"fingerprint": "A", "status": "fixed",
                                                     "by": 123, "evidence": "e"}]})
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src])
    assert r.returncode != 0 and "字符串" in r.stderr, r.stderr


def test_resolves_default_signer_must_be_string(tmp_path: Path) -> None:
    """M51：**顶层缺省签字人**也要过非空字符串判据（只读评审的 blocker）。

    `{"by": 123}` 经 `str()` 变成 `"123"` 后被**继承进每一条声明** ⇒ 数字签名在批级路径复活：
    实测 r1 的 Critical 由 `by:"123"` + `status:"fixed"` 关掉、台账 `PASS resolved 1`。
    M49 只钉了条目级，顶层当时无任何钉。合法缺省的继承由
    `test_resolves_object_form_inherits_default_signer` 反向保证。
    """
    payload = ok_payload([], files_reviewed=1, coverage=coverage(completed=("src/a.ts",)))
    entry = {"fingerprint": "A", "status": "fixed", "evidence": "已修 + 回归测试"}
    for name, content in (("n1.json", {"by": 123, "resolves": [entry]}),
                          ("n2.json", {"by": ["lead"], "resolves": [entry]}),
                          ("n3.json", {"by": "   ", "resolves": [entry]}),
                          ("n4.json", {"by": True, "resolves": [entry]})):
        src = _write(tmp_path, name, content)
        r = run(tmp_path, payload, extra=["--expected-files", "1", "--resolves", src])
        assert r.returncode != 0 and "顶层" in r.stderr, (name, r.stderr)
        assert not (tmp_path / "report" / "review.json").exists(), f"{name} 留了半截产物"


# ---- v4 内容封口（RFC-20261103-01；M166 属本文件）-------------------------------

SCOPE = Path(__file__).resolve().parents[1] / "scripts" / "review_scope.py"


def make_manifest(tmp_path: Path, files: list[str], out: str = "scope.json") -> tuple[Path, dict]:
    fp = tmp_path / "scope-files.txt"
    fp.write_text("\n".join(files) + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCOPE), "manifest", "--root", str(tmp_path),
                        "--reviewed-files-file", str(fp), "--out", str(tmp_path / out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return tmp_path / out, json.loads((tmp_path / out).read_text(encoding="utf-8"))


def test_v4_requires_scope_manifest(tmp_path: Path) -> None:
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    r = run(tmp_path, ok_payload(), extra=["--expected-files", "1", "--schema-version", "4"])
    assert r.returncode == 2 and "scope-manifest" in r.stderr


def test_v4_writes_review_scope_and_copies_manifest(tmp_path: Path) -> None:
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    _mp, manifest = make_manifest(tmp_path, ["a.ts"])
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts",
        "--scope-manifest", str(tmp_path / "scope.json")])
    assert r.returncode == 0, r.stderr
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["schema_version"] == 4
    assert review["review_scope"]["sha256"] == manifest["scope_sha256"]
    assert review["review_scope"]["files"][0]["path"] == "a.ts"
    assert (tmp_path / "report" / "scope-manifest.json").is_file()


def test_v4_manifest_set_mismatch_refused(tmp_path: Path) -> None:
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    (tmp_path / "b.ts").write_text("y\n", encoding="utf-8")
    _mp, _manifest = make_manifest(tmp_path, ["a.ts"])
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "b.ts",
        "--scope-manifest", str(tmp_path / "scope.json")])
    assert r.returncode == 2 and "文件集" in r.stderr
    assert not (tmp_path / "report" / "review.json").exists()


def test_v4_manifest_internal_digest_mismatch_refused(tmp_path: Path) -> None:
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    mp, manifest = make_manifest(tmp_path, ["a.ts"])
    manifest["scope_sha256"] = "0" * 64
    mp.write_text(json.dumps(manifest), encoding="utf-8")
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts",
        "--scope-manifest", str(mp)])
    assert r.returncode == 2 and "内部摘要" in r.stderr


def test_v4_stale_manifest_refused(tmp_path: Path) -> None:
    f = tmp_path / "a.ts"
    f.write_text("x\n", encoding="utf-8")
    mp, _manifest = make_manifest(tmp_path, ["a.ts"])
    f.write_text("y\n", encoding="utf-8")
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts",
        "--scope-manifest", str(mp)])
    assert r.returncode == 2 and "当前文件内容不一致" in r.stderr


def test_accept_scope_drift_requires_user_confirmation(tmp_path: Path) -> None:
    f = tmp_path / "a.ts"
    f.write_text("one\n", encoding="utf-8")
    mp1, m1 = make_manifest(tmp_path, ["a.ts"], "s1.json")
    run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts", "--scope-manifest", str(mp1)])
    f.write_text("two\n", encoding="utf-8")
    mp2, m2 = make_manifest(tmp_path, ["a.ts"], "s2.json")
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts", "--round", "2",
        "--scope-manifest", str(mp2), "--accept-scope-drift", m2["scope_sha256"],
        "--accept-by", "alice", "--accept-reason", "人工确认"])
    assert r.returncode == 2 and "user-confirmed" in r.stderr


def test_accept_scope_drift_records_reviewed_false(tmp_path: Path) -> None:
    f = tmp_path / "a.ts"
    f.write_text("one\n", encoding="utf-8")
    mp1, _m1 = make_manifest(tmp_path, ["a.ts"], "s1.json")
    run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts", "--scope-manifest", str(mp1)])
    f.write_text("two\n", encoding="utf-8")
    mp2, m2 = make_manifest(tmp_path, ["a.ts"], "s2.json")
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts", "--round", "2",
        "--scope-manifest", str(mp2), "--accept-scope-drift", m2["scope_sha256"],
        "--accept-by", "alice", "--accept-reason", "人工确认", "--user-confirmed"])
    assert r.returncode == 0, r.stderr
    review = json.loads((tmp_path / "report" / "review.json").read_text())
    assert review["review_scope_drift"]["reviewed"] is False
    assert review["review_scope_drift"]["accepted_by"] == "alice"


def test_v4_scope_count_mismatch_refused(tmp_path: Path) -> None:
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    mp, _manifest = make_manifest(tmp_path, ["a.ts"])
    r = run(tmp_path, ok_payload(files_reviewed=2), extra=[
        "--expected-files", "2", "--reviewed-files", "a.ts",
        "--scope-manifest", str(mp)])
    assert r.returncode == 2 and "实审集" in r.stderr


# ---- v4 增量继承（issue #112）----------------------------------------------------

INHERITED_R1 = {"b.ts": 1}


def marked_manifest(tmp_path: Path, current: list[str], inherited: dict[str, int],
                    out: str = "scope.json") -> Path:
    """带 review_round 来源轮标记的 manifest：current = 本轮（round 2），inherited = {path: 轮}。

    v2 下 `review_round` 进入 `manifest_digest`，补写后同步重算摘要。
    """
    mp, manifest = make_manifest(tmp_path, sorted(set(current) | set(inherited)), out)
    for item in manifest["files"]:
        item["review_round"] = inherited.get(item["path"], 2)
    if manifest.get("schema_version") == 2:
        from _support.review_policy import manifest_digest
        manifest["scope_sha256"] = manifest_digest(manifest["trees"], manifest["files"])
    mp.write_text(json.dumps(manifest), encoding="utf-8")
    return mp


def test_v4_inherited_marker_without_prior_findings_refused(tmp_path: Path) -> None:
    """M358：继承条目无前轮 findings 同内容记录 ⇒ 拒绝产出（issue #112）。

    反洗钱：未审路径不得借「继承」混进封口；撤掉来源核验 ⇒ 本用例红（伪造继承被放行）。
    """
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    (tmp_path / "b.ts").write_text("y\n", encoding="utf-8")
    mp = marked_manifest(tmp_path, ["a.ts"], INHERITED_R1)
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts",
        "--round", "2", "--scope-manifest", str(mp)])
    assert r.returncode == 2 and "r1" in r.stderr and "同内容记录" in r.stderr
    assert not (tmp_path / "report" / "review.json").exists()


def test_v4_inherited_marker_accepts_prior_round_record(tmp_path: Path) -> None:
    """来源轮 findings 有同内容记录 ⇒ 继承条目入封口；报告保留来源轮标记，实审数不虚高。"""
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    (tmp_path / "b.ts").write_text("y\n", encoding="utf-8")
    mp = marked_manifest(tmp_path, ["a.ts"], INHERITED_R1)
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    b_sha = next(e["sha256"] for e in manifest["files"] if e["path"] == "b.ts")
    findings = tmp_path / "report" / "findings"
    findings.mkdir(parents=True)
    (findings / "B1.r1.json").write_text(json.dumps({
        "round": 1, "review_scope": {"sha256": "0" * 64, "hash_source": "worktree",
                                     "files": [{"path": "b.ts", "sha256": b_sha}]}
    }), encoding="utf-8")
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts",
        "--round", "2", "--scope-manifest", str(mp)])
    assert r.returncode == 0, r.stderr
    review = json.loads((tmp_path / "report" / "review.json").read_text(encoding="utf-8"))
    marks = {f["path"]: f.get("review_round") for f in review["review_scope"]["files"]}
    assert marks == {"a.ts": 2, "b.ts": 1}  # 继承条目保留来源轮次
    assert review["reviewed"] == 1          # 本轮实审数不因继承虚高
    readme = (tmp_path / "report" / "README.md").read_text(encoding="utf-8")
    assert "继承 1 个" in readme


def test_v4_inherited_marker_beyond_current_round_refused(tmp_path: Path) -> None:
    """review_round 越界（≥ 本轮）⇒ 形态红：未来轮不是合法来源，不当继承放行。"""
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    (tmp_path / "b.ts").write_text("y\n", encoding="utf-8")
    mp = marked_manifest(tmp_path, ["a.ts"], {"b.ts": 5})
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=[
        "--expected-files", "1", "--reviewed-files", "a.ts",
        "--round", "2", "--scope-manifest", str(mp)])
    assert r.returncode == 2 and "review_round 非法" in r.stderr
    assert not (tmp_path / "report" / "review.json").exists()


def _index_marked_manifest(tmp_path: Path, files: list[str], inherited: dict[str, int],
                           out: str) -> tuple[Path, list[dict]]:
    """索引来源（带 Git 文件模式）的带来源轮标记 manifest；未标记者为本轮（round 2）。"""
    from _support.review_policy import manifest_digest

    fp = tmp_path / f"{out}.files.txt"
    fp.write_text("\n".join(files) + "\n", encoding="utf-8")
    mp = tmp_path / out
    r = subprocess.run([sys.executable, str(SCOPE), "manifest", "--root", str(tmp_path),
                        "--reviewed-files-file", str(fp), "--hash-source", "index",
                        "--base", "HEAD", "--head", "INDEX", "--out", str(mp)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    manifest = json.loads(mp.read_text(encoding="utf-8"))
    for item in manifest["files"]:
        item["review_round"] = inherited.get(item["path"], 2)
    manifest["scope_sha256"] = manifest_digest(manifest["trees"], manifest["files"])
    mp.write_text(json.dumps(manifest), encoding="utf-8")
    return mp, manifest["files"]


def test_v4_inherited_marker_requires_same_git_mode(tmp_path: Path) -> None:
    """继承来源核验含 Git 文件模式（M413 组）——前轮记录与当前索引条目 blob 相同但模式不同 ⇒ 拒绝产出
    （模式变了就是未复审的新候选）；模式相同 ⇒ 照常继承。"""
    from _platform import disable_git_autocrlf

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    disable_git_autocrlf(tmp_path)
    (tmp_path / "b.ts").write_text("y\n", encoding="utf-8")
    (tmp_path / "a.ts").write_text("x\n", encoding="utf-8")
    g = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(g + ["add", "b.ts"], check=True)
    subprocess.run(g + ["commit", "-qm", "base"], check=True, capture_output=True)
    subprocess.run(g + ["add", "a.ts"], check=True)

    mp, files = _index_marked_manifest(tmp_path, ["a.ts", "b.ts"], {"b.ts": 1}, "scope.json")
    prior_b = next(e for e in files if e["path"] == "b.ts")
    assert prior_b.get("git_mode") == "100644" and prior_b["review_round"] == 1
    findings = tmp_path / "report" / "findings"
    findings.mkdir(parents=True)
    (findings / "B1.r1.json").write_text(json.dumps({
        "round": 1, "review_scope": {"sha256": "0" * 64, "hash_source": "index", "files": [prior_b]}
    }), encoding="utf-8")
    extra = ["--expected-files", "1", "--reviewed-files", "a.ts", "--round", "2"]
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=extra + ["--scope-manifest", str(mp)])
    assert r.returncode == 0, r.stderr
    for stale in ("review.json", "README.md", "scope-manifest.json", "findings/B1.r2.json"):
        (tmp_path / "report" / stale).unlink()  # 只留 r1 记录，供下一轮复验

    subprocess.run(g + ["update-index", "--chmod=+x", "b.ts"], check=True)  # blob 不变，模式变
    mp2, files2 = _index_marked_manifest(tmp_path, ["a.ts", "b.ts"], {"b.ts": 1}, "scope2.json")
    assert next(e for e in files2 if e["path"] == "b.ts").get("git_mode") == "100755"
    r = run(tmp_path, ok_payload(files_reviewed=1), extra=extra + ["--scope-manifest", str(mp2)])
    assert r.returncode == 2 and "b.ts" in r.stderr and "同内容记录" in r.stderr, r.stderr
    assert not (tmp_path / "report" / "review.json").exists()


# ---- 极简三问锚（RFC-20261225-01 / issue #121）-----------------------------------

def test_focus_questions_required_rejects_missing_before_writing(tmp_path: Path) -> None:
    """M401：--require-focus-questions 或 session-subagent 缺 focus_questions ⇒ exit 2，零半截产物。"""
    r1 = run(tmp_path, ok_payload(), extra=["--expected-files", "1", "--require-focus-questions"])
    assert r1.returncode == 2 and "focus_questions" in r1.stderr
    assert not (tmp_path / "report").exists()

    p2 = ok_payload()
    p2["executor"] = "session-subagent"
    r2 = run(tmp_path, p2, extra=["--expected-files", "1"])
    assert r2.returncode == 2 and "focus_questions" in r2.stderr
    assert not (tmp_path / "report").exists()


def test_focus_questions_finding_requires_checks_and_accepts_valid(tmp_path: Path) -> None:
    """M402：标 finding 却无 checks[] ⇒ exit 2；带 finding 且键集合法 ⇒ 落盘并写 README 摘要。"""
    bad = ok_payload()
    bad["focus_questions"] = {
        "impact_radius": "finding",
        "responsibility": "none",
        "special_cases_legacy": "none",
    }
    r1 = run(tmp_path, bad, extra=["--expected-files", "1"])
    assert r1.returncode == 2 and "checks[]" in r1.stderr
    assert not (tmp_path / "report").exists()

    bad_keys = ok_payload()
    bad_keys["focus_questions"] = {"impact_radius": "none"}
    assert run(tmp_path, bad_keys, extra=["--expected-files", "1"]).returncode == 2

    bad_null = ok_payload()
    bad_null["focus_questions"] = None
    assert run(tmp_path, bad_null, extra=["--expected-files", "1"]).returncode == 2

    good = ok_payload(comments=[{
        "severity": "medium", "category": "maintainability", "path": "a.ts",
        "start_line": 1, "end_line": 2, "content": "需求外改动共享查询",
    }])
    good["focus_questions"] = {
        "impact_radius": "finding",
        "responsibility": "none",
        "special_cases_legacy": "none",
    }
    r2 = run(tmp_path, good, extra=["--expected-files", "1", "--require-focus-questions"])
    assert r2.returncode == 0, r2.stderr
    review = json.loads((tmp_path / "report" / "review.json").read_text(encoding="utf-8"))
    assert review["status"] == "WARN"  # Major 阻断 finish
    assert review["focus_questions_required"] is True
    assert review["focus_questions"]["impact_radius"] == "finding"
    readme = (tmp_path / "report" / "README.md").read_text(encoding="utf-8")
    assert "impact_radius=finding" in readme
