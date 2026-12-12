"""atlas-ablate 全量执行面：目录枚举、行摘除、逐字节还原与矩阵、成本面。

变异钉（`RFC-20261212-01`；四段协议 = 注入 diff + 钉红 + 还原逐字节一致）：
- `M323`：份额改取整轮差 Δ（摘「基线行自身耗时」口径）⇒ 份额用例红；
- `M324`：成本门槛退回固定 5%（摘实测极差份额支）⇒ 门槛用例红。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
ABLATE_ALL = PKG_ROOT / "scripts" / "ablate_all.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


FAKE_CHECK = '''\
import argparse
import json
import sys
from pathlib import Path

VALIDATORS = ("validate_demo",)


def check_validators(root, rows):
    validator = Path(root) / "validators" / "validate_demo.py"
    if validator.is_file():
        rows.add("validate_demo", "ok", "演示校验器", duration_ms=10)
    else:
        rows.add("validate_demo", "SKIP", "校验器不存在")


def check_other(root, rows):
    rows.add("旁路门", "ok", "内联门", duration_ms=5)


def check_slow(root, rows):
    rows.add("慢门", "SKIP", "靶场未起")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rows = []

    class RowSink:
        def add(self, name, status, detail="", duration_ms=None):
            rows.append({"name": name, "status": status, "detail": detail,
                         "duration_ms": duration_ms})

    check_validators(args.root, RowSink())
    check_other(args.root, RowSink())
    if not args.fast:
        check_slow(args.root, RowSink())
    print(json.dumps({"ok": not any(r["status"] == "FAIL" for r in rows),
                      "rows": rows}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def _fixture(root: Path) -> None:
    (root / "scripts").mkdir(parents=True)
    (root / "validators").mkdir()
    (root / "scripts" / "atlas_check.py").write_text(FAKE_CHECK, encoding="utf-8")
    (root / "validators" / "validate_demo.py").write_text(
        "print('demo')\n", encoding="utf-8")


def test_catalog_enumerates_full_surface_and_excludes_dispatcher():
    mod = _load(ABLATE_ALL, "ablate_all_catalog")
    catalog = mod.build_catalog(PKG_ROOT)
    ids = {entry["id"] for entry in catalog["entries"]}
    assert "validate_adopt_facts" in ids
    assert "validate_migration" in ids
    assert "check_validators" not in ids
    assert "check_repo_surface" in ids
    assert catalog["counts"]["validators"] == 21
    assert catalog["counts"]["inline"] == 10
    assert catalog["counts"]["total"] == 31


def test_strip_rows_only_touches_target_function():
    mod = _load(ABLATE_ALL, "ablate_all_strip")
    source = '''\
def check_a(rows):
    if True:
        rows.add("A", "ok", "x")

def check_b(rows):
    rows.add("B", "ok", "y")
'''
    text, removed = mod._strip_rows(source, "check_b")
    assert removed == 1
    assert 'rows.add("A"' in text
    assert 'rows.add("B"' not in text
    compile(text, "<stripped>", "exec")


def test_full_run_restores_bytes_and_reports_matrix():
    mod = _load(ABLATE_ALL, "ablate_all_run")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        out = Path(tmp) / "evidence"
        root.mkdir()
        _fixture(root)
        before_check = _sha(root / "scripts" / "atlas_check.py")
        before_validator = _sha(root / "validators" / "validate_demo.py")

        result = mod.run_full(root, out, rounds=2, timeout=30,
                              slow_timeout=30, keep_workdir=False)
        entries = {entry["id"]: entry for entry in result["entries"]}

        assert entries["validate_demo"]["surface"] == "fast"
        assert entries["validate_demo"]["after_status"]["validate_demo"] == "SKIP"
        assert entries["check_other"]["surface"] == "fast"
        assert entries["check_other"]["after_status"]["旁路门"] == "ABSENT"
        assert entries["check_slow"]["verdict"].startswith("不可归因")
        assert all(entry.get("restore_ok", True) for entry in result["entries"])

        assert _sha(root / "scripts" / "atlas_check.py") == before_check
        assert _sha(root / "validators" / "validate_demo.py") == before_validator
        matrix = json.loads((out / "matrix.json").read_text(encoding="utf-8"))
        assert matrix["counts"]["total"] == 3
        assert matrix["counts"]["ablated"] == 2
        assert matrix["counts"]["restore_failed"] == 0
        assert matrix["schema_version"] == 2
        assert entries["validate_demo"]["share"] == round(10 / 15, 4)
        assert entries["check_slow"]["share"] is None
        assert matrix["cost"]["insurance_excluded"] is False
        assert matrix["cost"]["threshold"] == {
            "floor": 0.05, "noise_share": 0.0, "value": 0.05}
        assert "candidates" not in matrix["cost"]
        assert [c["id"] for c in matrix["cost_candidates"]] == [
            "validate_demo", "check_other"]
        baseline = json.loads(
            (out / "baseline-fast.json").read_text(encoding="utf-8"))
        assert baseline["row_ms"] == {"validate_demo": 10, "旁路门": 5}
        summary = (out / "summary.md").read_text(encoding="utf-8")
        assert ("- 成本候选（未剔除保险型，不是短名单）："
                "`validate_demo` 66.7%、`check_other` 33.3%") in summary
        assert "实测极差份额 0.0%" in summary
        assert "（≤ 1：未检出漂移，不等于 Δ 可信）" in summary
        assert "| 其他行变化 | 份额 | Δ行耗时 ms | 可归因 | 判定 |" in summary
        assert "不是该门自身耗时" in summary


def test_cli_has_no_single_mechanism_mode():
    proc = subprocess.run([sys.executable, str(ABLATE_ALL), "--help"],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0
    for forbidden in ("--only", "--mechanism", "--single"):
        assert forbidden not in proc.stdout


def test_cost_share_uses_baseline_row_ms_not_round_delta():
    """M323：份额改取整轮差 Δ（摘「基线行自身耗时」口径）⇒ 本用例红。

    份额取基线行自身耗时，不取整轮差 Δ。夹具复刻轮间漂移形态：单摘轮的 |Δ|
    大于该行自身耗时，按 Δ 读会把份额读高。"""
    mod = _load(ABLATE_ALL, "ablate_all_cost_share")
    baseline = {"rounds": 3, "median_row_sum": 844, "noise": 83,
                "signature": {"甲行": "ok", "乙行": "ok", "其余": "ok"},
                "row_ms": {"甲行": 64, "乙行": 77, "其余": 703}}
    entries = [{"id": "validate_jia", "rows": ["甲行"], "delta_row_sum_ms": -103},
               {"id": "check_yi", "rows": ["乙行"], "delta_row_sum_ms": -107}]
    for entry in entries:
        entry["share"] = round(mod._entry_share(entry, baseline), 4)
    assert entries[0]["share"] == round(64 / 844, 4)
    assert entries[1]["share"] == round(77 / 844, 4)


def test_cost_threshold_takes_the_larger_of_floor_and_noise_share():
    """M324：成本门槛退回固定 5%（摘实测极差份额支）⇒ 本用例红。

    门槛 = max(5%, 实测极差 ÷ 中位行耗时Σ)。基线实测极差占整轮近一成时，份额
    7.6% 的机制低于门槛，不得进成本候选。"""
    mod = _load(ABLATE_ALL, "ablate_all_threshold")
    baseline = {"rounds": 3, "median_row_sum": 844, "noise": 83,
                "signature": {"甲行": "ok", "乙行": "ok", "其余": "ok"},
                "row_ms": {"甲行": 64, "乙行": 120, "其余": 660}}
    threshold = mod._cost_threshold(baseline)
    assert threshold["value"] == threshold["noise_share"] > mod.COST_FLOOR
    entries = [{"id": "a", "rows": ["甲行"]}, {"id": "b", "rows": ["乙行"]}]
    for entry in entries:
        entry["share"] = round(mod._entry_share(entry, baseline), 4)
    cost = mod._cost_block(baseline, entries)
    assert [c["id"] for c in cost["candidates"]] == ["b"]
    assert cost["insurance_excluded"] is False

    quiet = {"rounds": 3, "median_row_sum": 1000, "noise": 10,
             "signature": {"甲行": "ok"}, "row_ms": {"甲行": 60}}
    assert mod._cost_threshold(quiet)["value"] == mod.COST_FLOOR


def test_cost_block_reports_drift_and_leaves_missing_rows_uncomputed():
    """漂移自检 = 单摘轮负 Δ 之和 ÷ 行耗时Σ；基线无该行 ⇒ 份额 None（不折算成 0）。"""
    mod = _load(ABLATE_ALL, "ablate_all_drift")
    baseline = {"rounds": 3, "median_row_sum": 100, "noise": 4,
                "signature": {"甲行": "ok", "乙行": "ok"},
                "row_ms": {"甲行": 60, "乙行": 40}}
    entries = [{"id": "a", "rows": ["甲行"], "delta_row_sum_ms": -70},
               {"id": "b", "rows": ["乙行"], "delta_row_sum_ms": -50},
               {"id": "slow", "rows": ["丙行"], "delta_row_sum_ms": None}]
    for entry in entries:
        entry["share"] = mod._entry_share(entry, baseline)
    cost = mod._cost_block(baseline, entries)
    assert cost["drift_check"] == {
        "neg_delta_sum_ms": 120, "median_row_sum_ms": 100, "ratio": 1.2}
    assert entries[2]["share"] is None


def test_row_ms_takes_median_across_unequal_rounds():
    """`row_ms` 取各轮同一行的中位数；逐轮耗时不等时既不是首轮、末轮，也不是最小值。"""
    mod = _load(ABLATE_ALL, "ablate_all_row_ms")
    runs = [{"rows": [{"name": "甲行", "status": "ok", "duration_ms": d},
                      {"name": "乙行", "status": "ok", "duration_ms": 5}]}
            for d in (90, 40, 10, 60)]
    row_ms = mod._row_ms(runs)
    assert row_ms == {"甲行": 60, "乙行": 5}  # [10, 40, 60, 90] 取上中位
    assert row_ms["甲行"] not in (90, 10)


def test_cost_candidates_are_strict_and_skip_zero_median():
    """份额等于门槛不进候选（严格大于）；中位为 0 不计算；前缀匹配到同一行只计一次。"""
    mod = _load(ABLATE_ALL, "ablate_all_strict")
    baseline = {"rounds": 3, "median_row_sum": 200, "noise": 0,
                "signature": {"甲行": "ok", "其余": "ok"},
                "row_ms": {"甲行": 10, "其余": 190}}
    at_threshold = {"id": "a", "rows": ["甲行"]}
    at_threshold["share"] = round(mod._entry_share(at_threshold, baseline), 4)
    assert at_threshold["share"] == mod._cost_threshold(baseline)["value"]
    assert mod._cost_block(baseline, [at_threshold])["candidates"] == []

    zero = {"rounds": 3, "median_row_sum": 0, "noise": 0,
            "signature": {"甲行": "ok"}, "row_ms": {"甲行": 0}}
    assert mod._entry_share({"id": "a", "rows": ["甲行"]}, zero) is None

    twice = {"id": "b", "rows": ["甲行", "甲"]}
    assert mod._entry_share(twice, baseline) == round(10 / 200, 4)


def test_cost_threshold_is_unestimated_with_a_single_round():
    """基线只有 1 轮时实测极差不是估计值：noise_share 记 None，门槛退到下限。"""
    mod = _load(ABLATE_ALL, "ablate_all_single_round")
    threshold = mod._cost_threshold({"rounds": 1, "median_row_sum": 100, "noise": 0})
    assert threshold == {"floor": 0.05, "noise_share": None, "value": 0.05}


def test_summary_marks_attributable_column_when_drift_dominates(tmp_path):
    """漂移自检比值 > 1 时，摘要里超出噪声带的「可归因」同轮标「漂移」。"""
    mod = _load(ABLATE_ALL, "ablate_all_summary_drift")
    baseline = {"rounds": 3, "row_sums": [844], "median_row_sum": 844, "noise": 83,
                "signature": {"甲行": "ok", "乙行": "ok", "丙行": "ok"},
                "row_ms": {"甲行": 64, "乙行": 77, "丙行": 703}}

    def _entry(entry_id: str, row: str, delta: int, attributable: bool) -> dict:
        return {"id": entry_id, "kind": "validator", "rows": [row], "surface": "fast",
                "baseline_status": {row: "ok"}, "after_status": {row: "SKIP"},
                "changed_other": [], "delta_row_sum_ms": delta,
                "attributable": attributable, "verdict": "目标行摘除/降级",
                "restore_ok": True}

    entries = [_entry("a", "甲行", -600, True), _entry("b", "乙行", -300, True),
               _entry("c", "丙行", 0, False)]
    mod._write_matrix(tmp_path, {"counts": {"total": 3}}, baseline, entries, None)
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "| -600 | 是（漂移） |" in summary
    assert "| -300 | 是（漂移） |" in summary
    assert "| 0 | 否 |" in summary
    assert "（> 1：Δ 由轮间漂移主导，不作成本证据）" in summary
