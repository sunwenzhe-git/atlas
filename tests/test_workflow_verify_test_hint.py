#!/usr/bin/env python3
"""verify 的项目测试提示面（RFC-20261220-02 收窄版）。

**只读提示，不执行**：两轮对抗评审均判「自动执行」爆炸半径超收益（e2e/快照写盘、
进程孤儿、采纳仓 .gitignore 不可控、shadow 模式下 finish 无门）。本批只治「名字骗人」
——`--check-cmd` 的 help 曾写「执行确定性测试命令」，而默认不传就不跑。

覆盖：
1. 三态判定（`executed` / `command_undetermined` / `no_tests`）；
2. 去重口径与 `refresh_structure::render_tour` 一致（保序、不重复）；
3. 传了 `--check-cmd` ⇒ 不提示（用户已显式接管）；
4. 只读：调用前后工作树零变化；
5. 变异钉：把 `command_undetermined` 合并进 `no_tests` ⇒ 本测试红。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support.workflow_verify import (  # noqa: E402
    project_test_commands,
    project_tests_hint,
)


def _write_snapshot(root: Path, app: str, items: list[dict]) -> None:
    """写一份适配器快照（形态同 `adapters/tests.py::write_json` 的 payload）。"""
    out = root / ".adapter-out" / "tests"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{app}.json").write_text(
        json.dumps({"category": "tests", "items": items,
                    "source_files": [], "adapter_version": "test"},
                   ensure_ascii=False),
        encoding="utf-8")


def test_executed_state_lists_commands(tmp_path: Path) -> None:
    """有命令 ⇒ executed，提示行给出可直接复制的 --check-cmd。"""
    _write_snapshot(tmp_path, "web", [
        {"location": "src/a.test.ts", "run_command": "npx vitest run"},
        {"location": "src/b.test.ts", "run_command": "npx vitest run"},
    ])
    cmds, state = project_test_commands(tmp_path)
    assert state == "executed"
    assert cmds == ["npx vitest run"], "去重口径：同一命令只出一次且保序"
    hint = project_tests_hint(tmp_path)
    assert hint is not None
    assert '--check-cmd "npx vitest run"' in hint
    assert "未执行" in hint


def test_dedup_across_apps_preserves_order(tmp_path: Path) -> None:
    """跨 app 去重：多份快照的相同命令只出一次，顺序按文件名排序后首次出现。"""
    _write_snapshot(tmp_path, "api", [
        {"location": "tests/test_a.py", "run_command": "python3 -m pytest"},
    ])
    _write_snapshot(tmp_path, "web", [
        {"location": "src/a.test.ts", "run_command": "npx vitest run"},
        {"location": "tests/test_b.py", "run_command": "python3 -m pytest"},
    ])
    cmds, state = project_test_commands(tmp_path)
    assert state == "executed"
    assert cmds == ["python3 -m pytest", "npx vitest run"], cmds


def test_command_undetermined_is_not_no_tests(tmp_path: Path) -> None:
    """有 items 但命令全空 ⇒ command_undetermined，**不得**与 no_tests 合并。

    变异钉：把 return 的 `command_undetermined` 改成 `no_tests` ⇒ 本测试红。
    这正是 RFC 要治的「隐式跳过」——适配器因后缀族/配置族冲突主动不产命令，
    与「项目真没测试」是两件事。
    """
    _write_snapshot(tmp_path, "mixed", [
        {"location": "src/a.test.ts", "run_command": None},
        {"location": "tests/test_b.py", "run_command": ""},
    ])
    cmds, state = project_test_commands(tmp_path)
    assert cmds == []
    assert state == "command_undetermined"
    hint = project_tests_hint(tmp_path)
    assert hint is not None and "未取定运行命令" in hint


def test_no_snapshot_is_no_tests(tmp_path: Path) -> None:
    """无 `.adapter-out/tests/` ⇒ no_tests，提示指向 refresh_structure。"""
    cmds, state = project_test_commands(tmp_path)
    assert cmds == []
    assert state == "no_tests"
    hint = project_tests_hint(tmp_path)
    assert hint is not None and "refresh_structure" in hint


def test_empty_items_is_no_tests(tmp_path: Path) -> None:
    """快照存在但 items 为空 ⇒ no_tests（真没有测试文件，不是命令未取定）。"""
    _write_snapshot(tmp_path, "empty", [])
    cmds, state = project_test_commands(tmp_path)
    assert cmds == []
    assert state == "no_tests"


def test_corrupt_snapshot_does_not_crash(tmp_path: Path) -> None:
    """坏 JSON 不得让 verify 崩（只读提示面 fail-soft）。"""
    out = tmp_path / ".adapter-out" / "tests"
    out.mkdir(parents=True)
    (out / "broken.json").write_text("{not json", encoding="utf-8")
    cmds, state = project_test_commands(tmp_path)
    assert cmds == []
    assert state == "no_tests"


def test_check_cmd_suppresses_hint(tmp_path: Path) -> None:
    """传了 --check-cmd ⇒ 不提示（用户已显式接管，不再啰嗦）。"""
    _write_snapshot(tmp_path, "web", [
        {"location": "src/a.test.ts", "run_command": "npx vitest run"},
    ])
    assert project_tests_hint(tmp_path, check_cmd="pytest") is None


def test_hint_is_read_only(tmp_path: Path) -> None:
    """只读面：调用前后快照目录内容与 mtime 不变。"""
    _write_snapshot(tmp_path, "web", [
        {"location": "src/a.test.ts", "run_command": "npx vitest run"},
    ])
    target = tmp_path / ".adapter-out" / "tests" / "web.json"
    before = (target.read_bytes(), target.stat().st_mtime_ns)
    project_tests_hint(tmp_path)
    after = (target.read_bytes(), target.stat().st_mtime_ns)
    assert before == after, "提示面必须只读：不得改写适配器快照"
