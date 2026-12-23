#!/usr/bin/env python3
"""通用后置项协议（RFC-20261207-04）的出厂测试。

覆盖：
  * 源包根账本存在（防删账本绕过）且真实账本过门；
  * 账本缺失 ⇒ N/A；非法 JSON / schema / 枚举 / 重复 id ⇒ exit 2；
  * open 到期（date / event）⇒ exit 1；临期 ⇒ WARN exit 0；
  * done 未删净 / forbid_contains 仍命中 / ref 不可解析 ⇒ exit 1；
  * scope=code 只命中注释/字符串 ⇒ PASS（注释剥离的变异证明）；
  * CLI add / list / close / drop / report 与拒绝路径。
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
CLI = PKG_ROOT / "scripts" / "atlas_defer.py"
sys.path.insert(0, str(PKG_ROOT))

from _support import deferred  # noqa: E402


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


gate = _load("validate_deferred", "validators/validate_deferred.py")
cli = _load("atlas_defer_cli", "scripts/atlas_defer.py")


def _item(**over) -> dict:
    base = {
        "id": "DEF-20261207-01",
        "title": "示例后置项",
        "why_not_now": "本轮不做",
        "created_at": "2026-12-07",
        "trigger": {"type": "date"},
        "expires": "2099-12-31",
        "owner": "@me",
        "surfaces": ["门"],
        "closeout": {"kind": "accept", "delete_paths": [], "forbid_contains": [], "ref": ""},
        "status": "open",
        "reason": "",
    }
    base.update(over)
    return base


def _write(root: Path, items: list[dict]) -> None:
    deferred.save_ledger(root, {"schema_version": 1, "items": items})


def _run(root: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run([sys.executable, str(CLI), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout + proc.stderr


# ---------------------------------------------------------------- 源包门

def test_source_package_ledger_exists_and_passes():
    ledger = PKG_ROOT / deferred.LEDGER_REL
    assert ledger.is_file(), "源包根必须落 .atlas/deferred.json（删账本 = 绕过门）"
    code, payload = gate.validate(PKG_ROOT)
    assert code == 0, payload
    assert payload["status"] in ("PASS", "WARN")


def test_missing_ledger_is_na(tmp_path):
    code, payload = gate.validate(tmp_path)
    assert code == 0
    assert payload["status"] == "N/A"


# ---------------------------------------------------------------- 契约错误（exit 2）

def test_invalid_json_is_contract_error(tmp_path):
    ledger = tmp_path / deferred.LEDGER_REL
    ledger.parent.mkdir(parents=True)
    ledger.write_text("{not json", encoding="utf-8")
    code, payload = gate.validate(tmp_path)
    assert code == 2
    assert payload["status"] == "FAIL"


def test_schema_violations_are_contract_errors(tmp_path):
    cases = {
        "缺 owner": _item(owner=None),
        "缺 why_not_now": _item(why_not_now=""),
        "缺 created_at": _item(created_at="not-a-date"),
        "未知 status": _item(status="later"),
        "未知 trigger.type": _item(trigger={"type": "version"}, expires=None),
        "date 触发器缺 expires": _item(expires=None),
        "未知 surface": _item(surfaces=["界面"]),
        "未知 closeout.kind": _item(closeout={"kind": "move", "ref": ""}),
        "dropped 缺 reason": _item(status="dropped"),
        "delete 无任何动作": _item(closeout={"kind": "delete", "ref": ""}),
        "绝对路径": _item(closeout={"kind": "delete", "delete_paths": ["/tmp/x"], "ref": ""}),
        "上跳路径": _item(closeout={"kind": "delete", "delete_paths": ["../x"], "ref": ""}),
        "event 缺 file": _item(trigger={"type": "event", "contains": "x"}, expires=None),
        "event 多选": _item(
            trigger={"type": "event", "file": "a.txt", "contains": "x", "exists": True},
            expires=None),
        "event exists=false": _item(
            trigger={"type": "event", "file": "a.txt", "exists": False}, expires=None),
    }
    for name, bad in cases.items():
        _write(tmp_path, [bad])
        code, payload = gate.validate(tmp_path)
        assert code == 2, f"{name}: {payload}"
        assert payload["status"] == "FAIL", name


def test_duplicate_id_is_contract_error(tmp_path):
    _write(tmp_path, [_item(), _item(title="重复")])
    code, payload = gate.validate(tmp_path)
    assert code == 2, payload
    assert any("重复 id" in check["detail"] for check in payload["checks"])


# ---------------------------------------------------------------- 到期（exit 1）

def test_open_expired_is_gap(tmp_path):
    expired = (date.today() - timedelta(days=1)).isoformat()
    _write(tmp_path, [_item(expires=expired)])
    code, payload = gate.validate(tmp_path)
    assert code == 1, payload
    assert payload["due_ids"] == ["DEF-20261207-01"]


def test_open_event_hit_is_gap(tmp_path):
    (tmp_path / "flag.txt").write_text("shipped\n", encoding="utf-8")
    _write(tmp_path, [_item(
        trigger={"type": "event", "file": "flag.txt", "contains": "shipped"},
        expires=None)])
    code, payload = gate.validate(tmp_path)
    assert code == 1, payload


def test_event_absent_is_due_only_when_file_absent(tmp_path):
    _write(tmp_path, [_item(
        trigger={"type": "event", "file": "gone.txt", "absent": True}, expires=None)])
    code, _ = gate.validate(tmp_path)
    assert code == 1

    (tmp_path / "gone.txt").write_text("back\n", encoding="utf-8")
    code, _ = gate.validate(tmp_path)
    assert code == 0


def test_near_expiry_warns_exit_zero(tmp_path):
    soon = (date.today() + timedelta(days=10)).isoformat()
    _write(tmp_path, [_item(expires=soon)])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload
    assert payload["status"] == "WARN"
    assert payload["near_ids"] == ["DEF-20261207-01"]


# ---------------------------------------------------------------- done 清偿判据（exit 1）

def test_done_but_delete_paths_exist_is_gap(tmp_path):
    target = tmp_path / "validators" / "old_gate.py"
    target.parent.mkdir(parents=True)
    target.write_text("x = 1\n", encoding="utf-8")
    _write(tmp_path, [_item(
        status="done",
        closeout={"kind": "delete", "delete_paths": ["validators/old_gate.py"],
                  "ref": "evidence.md"})])
    (tmp_path / "evidence.md").write_text("DEF-20261207-01\n", encoding="utf-8")
    code, payload = gate.validate(tmp_path)
    assert code == 1, payload


def test_done_after_delete_passes(tmp_path):
    (tmp_path / "evidence.md").write_text("DEF-20261207-01\n", encoding="utf-8")
    _write(tmp_path, [_item(
        status="done",
        closeout={"kind": "delete", "delete_paths": ["validators/old_gate.py"],
                  "ref": "evidence.md"})])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload


def test_done_forbid_contains_code_vs_comment(tmp_path):
    code_file = tmp_path / "scripts" / "wired.py"
    code_file.parent.mkdir(parents=True)
    (tmp_path / "evidence.md").write_text("DEF-20261207-01\n", encoding="utf-8")
    entry = {"file": "scripts/wired.py", "contains": "old_gate", "scope": "code"}
    _write(tmp_path, [_item(
        status="done",
        closeout={"kind": "delete", "forbid_contains": [entry], "ref": "evidence.md"})])

    code_file.write_text("# 历史：old_gate 已退役\nVALUE = 'old_gate'\n", encoding="utf-8")
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload  # 注释/字符串不算命中（注释剥离的变异证明）

    code_file.write_text("from old_gate import main\n", encoding="utf-8")
    code, payload = gate.validate(tmp_path)
    assert code == 1, payload


def test_forbid_contains_attribute_access_and_fstring(tmp_path):
    (tmp_path / "evidence.md").write_text("DEF-20261207-01\n", encoding="utf-8")
    code_file = tmp_path / "scripts" / "wired.py"
    code_file.parent.mkdir(parents=True)
    entry = {"file": "scripts/wired.py", "contains": "obj.new_api", "scope": "code"}
    _write(tmp_path, [_item(
        status="done",
        closeout={"kind": "delete", "forbid_contains": [entry], "ref": "evidence.md"})])

    code_file.write_text("obj.new_api()\n", encoding="utf-8")
    code, payload = gate.validate(tmp_path)
    assert code == 1, payload  # 属性访问保持邻接，不能因 token join 漏报

    code_file.write_text('text = f"obj.new_api"\n', encoding="utf-8")
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload  # f-string 字面量不算代码命中


def test_done_ref_must_resolve(tmp_path):
    bad_refs = ["待补", "TBD", "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef", "no/such/file.md"]
    for ref in bad_refs:
        _write(tmp_path, [_item(status="done", closeout={"kind": "accept", "ref": ref})])
        code, payload = gate.validate(tmp_path)
        assert code == 1, f"{ref}: {payload}"

    evidence = tmp_path / "evidence.md"
    evidence.write_text("DEF-20261207-01\n", encoding="utf-8")
    _write(tmp_path, [_item(status="done", closeout={"kind": "accept", "ref": "evidence.md"})])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload


def test_done_ref_review_file_and_commit(tmp_path):
    proposals = tmp_path / "proposals"
    proposals.mkdir()
    (proposals / "REVIEW-20261207-01-x.md").write_text(
        "结论涉及 DEF-20261207-01\n", encoding="utf-8")
    _write(tmp_path, [_item(
        status="done", closeout={"kind": "accept", "ref": "REVIEW-20261207-01-x"})])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload

    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@e"]
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-qm", "init"], check=True)
    sha = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True,
                         text=True, check=True).stdout.strip()
    _write(tmp_path, [_item(status="done", closeout={"kind": "accept", "ref": sha})])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload


def test_dropped_with_reason_passes(tmp_path):
    _write(tmp_path, [_item(status="dropped", reason="明确不做")])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload
    assert payload["summary"]["dropped"] == 1


def test_dropped_date_trigger_may_omit_expires(tmp_path):
    _write(tmp_path, [_item(status="dropped", reason="不做", expires=None)])
    code, payload = gate.validate(tmp_path)
    assert code == 0, payload


# ---------------------------------------------------------------- 未登记后置扫描（后置登记门）

def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t",
                    "-c", "user.email=t@e", *args], check=True,
                   capture_output=True, text=True)


def _init_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")


def test_scan_non_git_is_unavailable(tmp_path):
    result = deferred.scan_added(tmp_path)
    assert result["state"] == "unavailable"


def test_scan_flags_unregistered_phrase(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "x.md").write_text("这块后续再做。\n", encoding="utf-8")
    result = deferred.scan_added(tmp_path)
    assert result["state"] == "ok"
    assert len(result["hits"]) == 1
    assert result["hits"][0]["file"] == "proposals/x.md"


def test_scan_distinguishes_session_from_commitment(tmp_path):
    _init_repo(tmp_path)
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "x.md").write_text(
        "工具按需创建工作树并在后续会话复用。\n"
        "后续会修复路径问题。\n"
        "后续会话再做。\n"
        "后续会话复用工作树，迁移后续再做。\n", encoding="utf-8")
    hits = deferred.scan_added(tmp_path)["hits"]
    assert [hit["line"] for hit in hits] == [2, 3, 4]


def test_scan_reference_quote_code_and_exempt_are_not_hits(tmp_path):
    _init_repo(tmp_path)
    _write(tmp_path, [_item(status="dropped", reason="登记过")])
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "x.md").write_text(
        "1. 后续再做（DEF-20261207-01）。\n"
        "2. 作者用“后续再做”举例。\n"
        "3. 规则写成 `后续再做`。\n"
        "4. 后续再做 <!-- defer-exempt: 元文档引用 -->\n", encoding="utf-8")
    assert deferred.scan_added(tmp_path)["hits"] == []


def test_scan_rejects_fake_def_and_plain_exempt(tmp_path):
    _init_repo(tmp_path)
    _write(tmp_path, [_item(status="dropped", reason="登记过")])
    (tmp_path / "proposals").mkdir()
    proposal = tmp_path / "proposals" / "x.md"
    proposal.write_text("1. 后续再做（DEF-19990101-99）。\n", encoding="utf-8")
    assert len(deferred.scan_added(tmp_path)["hits"]) == 1  # id 不在账本

    proposal.write_text("1. 后续再做 defer-exempt\n", encoding="utf-8")
    assert len(deferred.scan_added(tmp_path)["hits"]) == 1  # 裸文本不是逃生阀

    proposal.write_text("1. 后续再做 <!-- defer-exempt: yes -->\n", encoding="utf-8")
    assert deferred.scan_added(tmp_path)["hits"] == []


def test_scan_skips_tracked_fenced_code(tmp_path):
    _init_repo(tmp_path)
    proposal = tmp_path / "proposals" / "x.md"
    proposal.parent.mkdir()
    proposal.write_text("原文\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "base")
    proposal.write_text("原文\n```\n后续再做\n```\n", encoding="utf-8")
    assert deferred.scan_added(tmp_path)["hits"] == []


def test_scan_without_head_still_scans_untracked(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "x.md").write_text("后续再做\n", encoding="utf-8")
    result = deferred.scan_added(tmp_path)
    assert result["state"] == "ok"
    assert len(result["hits"]) == 1


def test_scan_skips_fenced_code_and_old_lines(tmp_path):
    _init_repo(tmp_path)
    proposal = tmp_path / "proposals" / "x.md"
    proposal.parent.mkdir()
    proposal.write_text("历史行：后续再做。\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "old")
    # 旧行不在 diff 新增范围；未跟踪文件里的措辞只在 fenced code 内 ⇒ 都不算
    proposal.write_text("历史行：后续再做。\n新行无措辞。\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "y.md").write_text("```\n后续再做\n```\n", encoding="utf-8")
    assert deferred.scan_added(tmp_path)["hits"] == []


def test_source_tree_has_no_unregistered_deferrals():
    # 本地默认 HEAD（未提交改动 + 未跟踪）；CI 干净树须传 PR/批次的合并基点，
    # 否则 diff 为空 ⇒ 扫描永远绿（假绿）。见 .github/workflows/tests.yml。
    base = os.environ.get("ATLAS_DEFER_DIFF_BASE", "HEAD")
    result = deferred.scan_added(PKG_ROOT, base=base)
    if result["state"] != "ok":
        import pytest
        pytest.skip(result["detail"])
    assert result["hits"] == [], (
        "源包新增文本出现未登记后置措辞（同行补 DEF- 引用或登记账本）："
        + "；".join(f"{h['file']}:{h['line']}" for h in result["hits"]))


def test_cli_scan_exit_codes(tmp_path):
    _init_repo(tmp_path)
    _write(tmp_path, [_item(status="dropped", reason="登记过")])
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "x.md").write_text("后续再做\n", encoding="utf-8")
    code, _ = _run(tmp_path, "scan")
    assert code == 1

    (tmp_path / "proposals" / "x.md").write_text(
        "后续再做（DEF-20261207-01）\n", encoding="utf-8")
    code, out = _run(tmp_path, "scan", "--json")
    assert code == 0, out
    assert json.loads(out)["hits"] == []


def _load_check():
    spec = importlib.util.spec_from_file_location(
        "atlas_check_deferred_gate", PKG_ROOT / "scripts" / "atlas_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_gate_skips_outside_source_repo(tmp_path, monkeypatch):
    """后置登记门是源仓记账纪律：采纳仓/业务仓有同款措辞也判 SKIP，不下发。"""
    monkeypatch.delenv("ATLAS_DEFER_DIFF_BASE", raising=False)
    _init_repo(tmp_path)
    (tmp_path / "proposals").mkdir()
    (tmp_path / "proposals" / "x.md").write_text("这块后续再做。\n", encoding="utf-8")
    mod = _load_check()
    rows = mod.Row()
    mod.check_deferred_registration(tmp_path, rows)
    assert [r["status"] for r in rows.rows] == ["SKIP"], rows.rows
    assert "非源仓" in rows.rows[0]["detail"]


def test_gate_fails_in_source_repo(tmp_path, monkeypatch):
    """源仓标识齐（repo-surface.json + install.py）⇒ 门恢复既有判据。"""
    # CI 会把批次合并基点写进 ATLAS_DEFER_DIFF_BASE；临时仓没有该对象，
    # 不隔离环境会让门退化成「无法扫描」SKIP，测不到 FAIL 判据。
    monkeypatch.delenv("ATLAS_DEFER_DIFF_BASE", raising=False)
    _init_repo(tmp_path)
    (tmp_path / "docs" / "governance").mkdir(parents=True)
    (tmp_path / "docs" / "governance" / "repo-surface.json").write_text(
        "{}\n", encoding="utf-8")
    (tmp_path / "install.py").write_text("", encoding="utf-8")
    (tmp_path / "docs" / "x.md").write_text("这块后续再做。\n", encoding="utf-8")
    mod = _load_check()
    rows = mod.Row()
    mod.check_deferred_registration(tmp_path, rows)
    assert [r["status"] for r in rows.rows] == ["FAIL"], rows.rows


def test_gate_wires_deferred_ledger_due_selfcheck_in_source_repo(tmp_path, monkeypatch):
    """源仓自查接线（2026-12-23）：`validate_deferred` 在源仓不装 validators，
    其到期/清偿判据并进「后置登记」门，源仓 check 能看到账本到期状态。"""
    monkeypatch.delenv("ATLAS_DEFER_DIFF_BASE", raising=False)
    _init_repo(tmp_path)
    (tmp_path / "docs" / "governance").mkdir(parents=True)
    (tmp_path / "docs" / "governance" / "repo-surface.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "install.py").write_text("", encoding="utf-8")
    _write(tmp_path, [_item(expires="2020-01-01")])
    mod = _load_check()
    rows = mod.Row()
    mod.check_deferred_registration(tmp_path, rows)
    assert [r["status"] for r in rows.rows] == ["FAIL"], rows.rows
    assert "到期" in rows.rows[0]["detail"]

    _write(tmp_path, [_item(expires="2099-12-31")])
    rows2 = mod.Row()
    mod.check_deferred_registration(tmp_path, rows2)
    assert [r["status"] for r in rows2.rows] == ["ok"], rows2.rows


def test_cli_add_rejects_invalid_ledger(tmp_path):
    ledger = tmp_path / deferred.LEDGER_REL
    ledger.parent.mkdir(parents=True)
    original = '{"schema_version": 1, "items": [{"id": "bad"}]}'
    ledger.write_text(original, encoding="utf-8")
    code, out = _run(
        tmp_path, "add", "--title", "t", "--why", "w", "--owner", "@me",
        "--surface", "门", "--trigger", "date", "--expires", "2099-01-01",
        "--closeout", "accept")
    assert code == 2, out
    assert ledger.read_text(encoding="utf-8") == original


# ---------------------------------------------------------------- CLI

def test_cli_add_list_report(tmp_path):
    target = tmp_path / "validators" / "old_gate.py"
    target.parent.mkdir(parents=True)
    target.write_text("x = 1\n", encoding="utf-8")

    code, out = _run(
        tmp_path, "add", "--title", "删旧门", "--why", "先接线", "--owner", "@me",
        "--surface", "门", "--trigger", "date", "--expires", "2099-01-01",
        "--closeout", "delete", "--delete-path", "validators/old_gate.py")
    assert code == 0, out
    added = json.loads(out)
    assert added["id"].startswith("DEF-")

    code, out = _run(tmp_path, "list", "--open", "--json")
    assert code == 0, out
    assert [item["id"] for item in json.loads(out)] == [added["id"]]

    code, out = _run(tmp_path, "report", "--json")
    assert code == 0, out
    report = json.loads(out)
    assert report["open"] == 1 and report["due"] == 0
    assert not (tmp_path / deferred.LEDGER_REL).with_name("deferred.json.tmp").exists()


def test_cli_add_rejects_missing_delete_path(tmp_path):
    code, out = _run(
        tmp_path, "add", "--title", "空指针", "--why", "w", "--owner", "@me",
        "--surface", "门", "--trigger", "date", "--expires", "2099-01-01",
        "--closeout", "delete", "--delete-path", "no/such.py")
    assert code == 2, out
    assert not (tmp_path / deferred.LEDGER_REL).exists()


def test_cli_close_requires_resolvable_ref(tmp_path):
    code, out = _run(
        tmp_path, "add", "--title", "t", "--why", "w", "--owner", "@me",
        "--surface", "门", "--trigger", "date", "--expires", "2099-01-01",
        "--closeout", "accept")
    assert code == 0, out
    item_id = json.loads(out)["id"]

    code, out = _run(tmp_path, "close", item_id, "--ref", "待补")
    assert code == 2, out

    (tmp_path / "evidence.md").write_text(f"{item_id}\n", encoding="utf-8")
    code, out = _run(tmp_path, "close", item_id, "--ref", "evidence.md")
    assert code == 0, out
    assert json.loads(out)["status"] == "done"


def test_cli_drop_requires_reason(tmp_path):
    code, out = _run(
        tmp_path, "add", "--title", "t", "--why", "w", "--owner", "@me",
        "--surface", "门", "--trigger", "date", "--expires", "2099-01-01",
        "--closeout", "accept")
    item_id = json.loads(out)["id"]
    code, out = _run(tmp_path, "drop", item_id, "--reason", "")
    assert code == 2, out
    code, out = _run(tmp_path, "drop", item_id, "--reason", "明确不做")
    assert code == 0, out
    assert json.loads(out)["status"] == "dropped"


def test_cli_report_unregistered_warns_only(tmp_path):
    proposals = tmp_path / "proposals"
    proposals.mkdir()
    (proposals / "x.md").write_text("这条后续再做。\n", encoding="utf-8")
    _write(tmp_path, [])
    code, out = _run(tmp_path, "report", "--json", "--unregistered")
    assert code == 0, out
    payload = json.loads(out)
    assert payload["unregistered"] and "x.md" in payload["unregistered"][0]

    (proposals / "x.md").write_text("这条后续再做（DEF-20261207-01）。\n", encoding="utf-8")
    code, out = _run(tmp_path, "report", "--json", "--unregistered")
    assert code == 0, out
    assert json.loads(out)["unregistered"] == []


# ── DEF-20261207-02：与 duty-review/QUEUE.md 观察室互通（M356）────────────────
#
# RFC-20261207-04 §5 阶段 3 原文：「与 `duty-review/QUEUE.md` 观察室互通，单一
# `report` 同时列出两类后置」。**只读**——不改 QUEUE，不改账本；只是让一次 report
# 能看到「已决定要做但推迟」（账本）与「还没决定做不做」（观察室）两类。

QUEUE_FIXTURE = """# 队列

## 待拍板（≤5）

- 案 1 某事

## 观察室（够不上判据但值得盯）

- **观察项甲**：某门是否该收紧。owner = @me；补验期限 = 2027-03-31。
- **观察项乙**：某脚本是否该删。owner = @me；补验期限 = 2027-06-30。

## 归档与废案
"""


def _write_queue(tmp_path, text: str = QUEUE_FIXTURE) -> None:
    duty = tmp_path / "duty-review"
    duty.mkdir(exist_ok=True)
    (duty / "QUEUE.md").write_text(text, encoding="utf-8")


def test_report_queue_observation_lists_observation_room(tmp_path):
    """`report --queue` 列出观察室条目（只读）；账本 open 项仍照常列。

    变异 M356：把观察室解析摘掉（恒返回空）⇒ 本钉红。
    """
    _write(tmp_path, [])
    _write_queue(tmp_path)
    code, out = _run(tmp_path, "report", "--json", "--queue")
    assert code == 0, out
    payload = json.loads(out)
    assert "queue_observations" in payload, payload
    titles = [row["title"] for row in payload["queue_observations"]]
    assert "观察项甲" in titles and "观察项乙" in titles, titles
    # 只取观察室段：待拍板区的「案 1」与归档区内容不得混入
    assert not any("案 1" in t for t in titles), titles


def test_report_queue_absent_is_soft(tmp_path):
    """QUEUE 不存在 ⇒ 该字段为空列表，不报错（账本独立性不受影响）。"""
    _write(tmp_path, [])
    code, out = _run(tmp_path, "report", "--json", "--queue")
    assert code == 0, out
    assert json.loads(out)["queue_observations"] == []


def test_report_without_queue_flag_unchanged(tmp_path):
    """不带 `--queue` ⇒ payload 不含该字段（既有消费者零改动）。"""
    _write(tmp_path, [])
    _write_queue(tmp_path)
    code, out = _run(tmp_path, "report", "--json")
    assert code == 0, out
    assert "queue_observations" not in json.loads(out)
