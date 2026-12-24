"""决策记录检查器：材料齐套与阈值（`atlas-ablate` §3.5）。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "decision_record_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("decision_record_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _record(**overrides) -> str:
    fields = {
        "decision": "暂不立项",
        "consumer": "维护者",
        "evidence_problem": "问题证据",
        "evidence_benefit": "收益证据",
        "sample_n": "1",
        "cost_share_pct": "0",
        "budget_cap": "每代最多 30 次任务跑",
        "falsification": "读取率 >=80% 则不立项",
        "deadline": "2027-03-31",
        "stop_loss": "n>=3 无证据即停",
        "insurance_exemption": "否",
        "rollback": "git revert",
        "min_generations": "2",
        "reopen_condition": "n>=3 且读取率 <80%",
        "owner": "maintainer",
    }
    fields.update(overrides)
    body = "\n".join(f"{k}: {v}" for k, v in fields.items())
    return f"# 决策\n\n```yaml\n{body}\n```\n"


def test_real_decision_record_passes():
    mod = _load()
    path = PKG_ROOT / "research" / "decisions" / "2026-12-04-RFC-20261204-01-p2-p3.md"
    assert mod.check_record(path.read_text(encoding="utf-8")) == []


def test_missing_block():
    mod = _load()
    assert mod.check_record("# 决策\n\n无块\n") == ["E_NO_BLOCK"]


def test_missing_field_is_named():
    mod = _load()
    text = _record().replace("consumer: 维护者\n", "")
    assert "E_FIELD_MISSING:consumer" in mod.check_record(text)


def test_start_without_sample_or_cost_passes():
    """2026-12-24 改判：立项不再要求真实病案/成本阈值（原 G1/G4 门槛撤销）。"""
    mod = _load()
    assert mod.check_record(_record(decision="立项", sample_n="0", cost_share_pct="0")) == []


def test_optional_numbers_still_validated():
    """可选数值字段出现时仍校验形态（非法即违规，但不设门槛）。"""
    mod = _load()
    codes = mod.check_record(_record(sample_n="abc"))
    assert "E_BAD_NUMBER:sample_n" in codes


def test_defer_requires_reopen_condition():
    mod = _load()
    assert "E_REOPEN" in mod.check_record(_record(reopen_condition=""))


def test_reopen_condition_rejects_placeholders():
    mod = _load()
    assert "E_REOPEN" in mod.check_record(_record(reopen_condition="<未来再说>"))


def test_retire_is_not_a_supported_value():
    mod = _load()
    assert "E_DECISION_ENUM" in mod.check_record(_record(decision="退役"))


def test_placeholder_values_are_rejected():
    mod = _load()
    codes = mod.check_record(_record(consumer="<谁读>", owner="TODO"))
    assert "E_PLACEHOLDER:consumer" in codes
    assert "E_PLACEHOLDER:owner" in codes


def test_negative_numbers_are_rejected():
    mod = _load()
    codes = mod.check_record(_record(sample_n="-5", cost_share_pct="-3"))
    assert "E_NEGATIVE:sample_n" in codes
    assert "E_NEGATIVE:cost_share_pct" in codes


def test_bad_insurance_enum():
    mod = _load()
    assert "E_INSURANCE_ENUM" in mod.check_record(_record(insurance_exemption="可能"))


def test_main_json_and_missing_dir(tmp_path, capsys):
    mod = _load()
    path = tmp_path / "r.md"
    path.write_text(_record(), encoding="utf-8")
    assert mod.main(["--root", str(tmp_path), "--path", "r.md", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True

    assert mod.main(["--root", str(tmp_path / "nope")]) == 2


def test_missing_explicit_path_is_input_error(tmp_path, capsys):
    mod = _load()
    assert mod.main(["--root", str(tmp_path), "--path", "nope.md"]) == 2
