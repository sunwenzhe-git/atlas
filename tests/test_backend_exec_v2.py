#!/usr/bin/env python3
"""execution 生产者（路线 A 第一步）出厂测试。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


exec_v2 = _load("backend_exec_v2", "_support/backend_exec_v2.py")
abi = exec_v2.abi


def _script(tmp_path: Path, body: str) -> str:
    path = tmp_path / "producer.py"
    path.write_text(body, encoding="utf-8")
    return f'"{sys.executable}" "{path}"'


def _pairs(result) -> list[tuple[str, str]]:
    return [(rec["test_id"], rec["outcome"]) for rec in result.execution.records]


def test_result_command_ndjson(tmp_path: Path):
    command = _script(tmp_path, (
        "import json\n"
        "for tid in ('t1', 't2'):\n"
        "    print(json.dumps({'test_id': tid, 'outcome': 'passed'}))\n"
    ))
    result = exec_v2.produce(
        {"name": "backend", "result_command": command}, root=tmp_path)
    assert result.exit_code == 0, (result.errors, result.not_ready)
    assert _pairs(result) == [("t1", "passed"), ("t2", "passed")]


def test_result_command_json_array(tmp_path: Path):
    command = _script(tmp_path, (
        "import json\n"
        "print(json.dumps([{'test_id': 't1', 'outcome': 'failed', 'duration_ms': 5}]))\n"
    ))
    result = exec_v2.produce(
        {"name": "backend", "result_command": command}, root=tmp_path)
    assert result.exit_code == 0
    assert _pairs(result) == [("t1", "failed")]
    assert result.execution.records[0]["duration_ms"] == 5


def test_result_file_after_failing_command(tmp_path: Path):
    out = tmp_path / ".adapter-out"
    out.mkdir()
    path = out / "exec.ndjson"
    old = '{"test_id": "t1", "outcome": "passed"}\n'
    path.write_text(old, encoding="utf-8")
    command = _script(tmp_path, (
        "from pathlib import Path\n"
        "Path('.adapter-out/other.json').write_text('{}')\n"
        "raise SystemExit(7)\n"))
    target = {"name": "backend", "command": command, "result": ".adapter-out/exec.ndjson"}
    for extra in ({}, {"report_path": ".adapter-out/other.json"}):
        result = exec_v2.produce({**target, **extra}, root=tmp_path)
        assert result.exit_code == 3 and "exec.ndjson" in str(result.not_ready)
        assert not _pairs(result) and path.read_text(encoding="utf-8") == old
    offline = exec_v2.produce(target, root=tmp_path, run_command=False)
    assert _pairs(offline) == [("t1", "passed")]
    _script(tmp_path, (
        "from pathlib import Path\n"
        "Path('.adapter-out/exec.ndjson').write_text('{\"test_id\":\"t1\",\"outcome\":\"failed\"}')\n"
        "raise SystemExit(1)\n"))
    current = exec_v2.produce(target, root=tmp_path)
    assert current.exit_code == 0 and _pairs(current) == [("t1", "failed")]


def test_command_must_produce_its_own_result(tmp_path: Path):
    path = tmp_path / "junit.xml"
    old = (b'<testsuite><testcase name="x"><properties>'
           b'<property name="atlas.test_id" value="t1"/></properties></testcase></testsuite>')
    path.write_bytes(old)
    command = _script(tmp_path, "from pathlib import Path\nPath('junit.xml').touch()\nraise SystemExit(7)\n")
    target = {"name": "backend", "command": command, "result": path.name}
    result = exec_v2.produce(target, root=tmp_path)
    assert result.exit_code == 3 and not _pairs(result)
    assert path.read_bytes() == old
    # 同一批用例两次都通过，重新生成的报告可以逐字节相同。
    _script(tmp_path, f"from pathlib import Path\nPath('junit.xml').write_bytes({old!r})\n")
    assert _pairs(exec_v2.produce(target, root=tmp_path)) == [("t1", "passed")]


def test_result_survives_producer_cleaning_output_directory(tmp_path: Path):
    path = tmp_path / "out/exec.ndjson"
    path.parent.mkdir()
    old = b'{"test_id":"t1","outcome":"passed"}\n'
    path.write_bytes(old)
    command = _script(tmp_path, "import shutil\nshutil.rmtree('out')\nraise SystemExit(7)\n")
    target = {"command": command, "result": "out/exec.ndjson"}
    result = exec_v2.produce(target, root=tmp_path)
    assert result.exit_code == 3 and not _pairs(result)
    assert path.is_file() and path.read_bytes() == old


def test_result_rewritten_with_same_size_and_mtime(tmp_path: Path):
    path = tmp_path / "exec.ndjson"
    old = b'{"test_id":"t1","outcome":"passed"}\n'
    path.write_bytes(old)
    ns = path.stat().st_mtime_ns
    command = _script(tmp_path, (
        "import os\nfrom pathlib import Path\np = Path('exec.ndjson')\n"
        f"p.write_bytes({old.replace(b'passed', b'failed')!r})\n"
        f"os.utime(p, ns=({ns}, {ns}))\nraise SystemExit(1)\n"))
    result = exec_v2.produce({"command": command, "result": path.name}, root=tmp_path)
    assert _pairs(result) == [("t1", "failed")]


def test_junit_xml_outcomes(tmp_path: Path):
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="pytest">
    <testcase classname="C" name="p" time="0.01">
      <properties><property name="atlas.test_id" value="t-pass"/></properties>
    </testcase>
    <testcase classname="C" name="f" time="0.02">
      <properties><property name="atlas.test_id" value="t-fail"/></properties>
      <failure message="boom"/>
    </testcase>
    <testcase classname="C" name="e">
      <properties><property name="atlas.test_id" value="t-err"/></properties>
      <error message="x"/>
    </testcase>
    <testcase classname="C" name="s">
      <properties><property name="atlas.test_id" value="t-skip"/></properties>
      <skipped message="waiver: 外部沙箱"/>
    </testcase>
  </testsuite>
</testsuites>
"""
    (tmp_path / "junit.xml").write_text(xml, encoding="utf-8")
    result = exec_v2.produce(
        {"name": "backend", "result": "junit.xml"}, root=tmp_path, run_command=False)
    assert result.exit_code == 0, (result.errors, result.not_ready)
    assert _pairs(result) == [
        ("t-pass", "passed"), ("t-fail", "failed"),
        ("t-err", "error"), ("t-skip", "skipped"),
    ]
    records = {rec["test_id"]: rec for rec in result.execution.records}
    assert records["t-pass"]["duration_ms"] == 10
    assert records["t-skip"]["skip_reason"] == "waiver: 外部沙箱"


def test_junit_missing_test_id_is_contract_error(tmp_path: Path):
    xml = "<testsuites><testsuite><testcase classname='C' name='x'/></testsuite></testsuites>"
    (tmp_path / "junit.xml").write_text(xml, encoding="utf-8")
    result = exec_v2.produce(
        {"name": "backend", "result": "junit.xml"}, root=tmp_path, run_command=False)
    assert result.exit_code == 2
    assert any("atlas.test_id" in err for err in result.errors)


def test_missing_result_declaration_is_not_ready(tmp_path: Path):
    result = exec_v2.produce({"name": "backend"}, root=tmp_path)
    assert result.exit_code == 3
    assert any("result" in reason for reason in result.not_ready)


def test_invalid_json_is_contract_error(tmp_path: Path):
    (tmp_path / "exec.json").write_text("not-json", encoding="utf-8")
    result = exec_v2.produce(
        {"name": "backend", "result": "exec.json"}, root=tmp_path, run_command=False)
    assert result.exit_code == 2
    assert any("非法 JSON" in err for err in result.errors)


def test_duplicate_test_id_is_contract_error(tmp_path: Path):
    (tmp_path / "exec.ndjson").write_text(
        '{"test_id": "t1", "outcome": "passed"}\n'
        '{"test_id": "t1", "outcome": "failed"}\n',
        encoding="utf-8")
    result = exec_v2.produce(
        {"name": "backend", "result": "exec.ndjson"}, root=tmp_path, run_command=False)
    assert result.exit_code == 2
    assert any("重复" in err for err in result.errors)


def test_non_execution_kind_is_contract_error(tmp_path: Path):
    (tmp_path / "exec.ndjson").write_text(
        json.dumps({"kind": "header", "schema_version": 2}) + "\n", encoding="utf-8")
    result = exec_v2.produce(
        {"name": "backend", "result": "exec.ndjson"}, root=tmp_path, run_command=False)
    assert result.exit_code == 2
    assert any("kind" in err for err in result.errors)


def test_report_missing_is_not_ready(tmp_path: Path):
    command = _script(tmp_path, (
        "import json\nprint(json.dumps({'test_id': 't1', 'outcome': 'passed'}))\n"
    ))
    result = exec_v2.produce(
        {"name": "backend", "result_command": command,
         "report_path": ".adapter-out/report.json"},
        root=tmp_path)
    assert result.exit_code == 3
    assert any("报告不存在" in reason for reason in result.not_ready)


def test_report_stale_is_not_ready(tmp_path: Path):
    command = _script(tmp_path, (
        "import json, os, pathlib\n"
        "p = pathlib.Path('.adapter-out/report.json')\n"
        "p.parent.mkdir(exist_ok=True)\n"
        "p.write_text('{}')\n"
        "os.utime(p, (0, 0))\n"
        "print(json.dumps({'test_id': 't1', 'outcome': 'passed'}))\n"
    ))
    result = exec_v2.produce(
        {"name": "backend", "result_command": command,
         "report_path": ".adapter-out/report.json"},
        root=tmp_path)
    assert result.exit_code == 3
    assert any("过期" in reason for reason in result.not_ready)


def test_report_fresh_passes(tmp_path: Path):
    command = _script(tmp_path, (
        "import json, pathlib\n"
        "p = pathlib.Path('.adapter-out/report.json')\n"
        "p.parent.mkdir(exist_ok=True)\n"
        "p.write_text('{}')\n"
        "print(json.dumps({'test_id': 't1', 'outcome': 'passed'}))\n"
    ))
    result = exec_v2.produce(
        {"name": "backend", "result_command": command,
         "report_path": ".adapter-out/report.json"},
        root=tmp_path)
    assert result.exit_code == 0, (result.errors, result.not_ready)


def test_command_not_found_is_not_ready(tmp_path: Path):
    result = exec_v2.produce(
        {"name": "backend", "result_command": "definitely-not-a-real-binary-xyz"},
        root=tmp_path)
    assert result.exit_code == 3
    assert any("命令不存在" in reason for reason in result.not_ready)


def test_result_command_nonzero_is_not_ready(tmp_path: Path):
    command = _script(tmp_path, "raise SystemExit(2)\n")
    result = exec_v2.produce(
        {"name": "backend", "result_command": command}, root=tmp_path)
    assert result.exit_code == 3
    assert any("退出码 2" in reason for reason in result.not_ready)


def test_result_absolute_path_is_contract_error(tmp_path: Path):
    result = exec_v2.produce(
        {"name": "backend", "result": "/tmp/exec.ndjson"},
        root=tmp_path, run_command=False)
    assert result.exit_code == 2
    assert any("项目根相对" in err for err in result.errors)
