#!/usr/bin/env python3
"""进程组清理执行器（`_support/proc_group.py`，RFC-20261220-02 评审 P2-5/M12）。

**病**：`subprocess.run(timeout=)` 超时只杀直接子进程。`npx` / `npm test` / `pytest-xdist`
/ `gradle` 起的孤儿会在门返回后继续跑并继续写工作树——对阻断门尤其有害（收口侧的
新鲜度门/陈旧锚会在「无测试结论」的情况下变红）。

覆盖：
1. 正常路径：returncode / stdout 与 `subprocess.run` 一致；
2. 非零退出码原样返回（不吞）；
3. 超时抛 `TimeoutExpired`；
4. **孤儿真的被杀**（派生一个会写标记文件的孙进程，超时后标记不得出现）；
5. 变异钉：把 `start_new_session=True` 摘掉 ⇒ 孤儿存活 ⇒ T4 红。
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support.proc_group import run_with_group_kill  # noqa: E402
from _platform import is_windows  # noqa: E402


def test_normal_run_matches_subprocess_semantics() -> None:
    """正常路径：退出码与 stdout 与 `subprocess.run` 同语义。"""
    r = run_with_group_kill([sys.executable, "-c", "print('hello')"])
    assert r.returncode == 0
    assert r.stdout.strip() == "hello"


def test_nonzero_exit_is_preserved() -> None:
    """非零退出码原样返回（门要靠它判红，不能吞）。"""
    r = run_with_group_kill([sys.executable, "-c", "import sys; sys.exit(7)"])
    assert r.returncode == 7


def test_stderr_captured() -> None:
    r = run_with_group_kill(
        [sys.executable, "-c", "import sys; sys.stderr.write('boom')"])
    assert "boom" in (r.stderr or "")


def test_timeout_raises(tmp_path: Path) -> None:
    """超时抛 TimeoutExpired（调用方据此决定 FAIL 还是未就绪）。"""
    with pytest.raises(subprocess.TimeoutExpired):
        run_with_group_kill(
            [sys.executable, "-c", "import time; time.sleep(30)"], timeout=1)


@pytest.mark.skipif(is_windows(),
                    reason="POSIX 进程组语义（Windows 走 taskkill /T，行为等价但断言方式不同）")
def test_orphan_grandchild_is_killed(tmp_path: Path) -> None:
    """**核心断言**：孙进程（孤儿）必须在超时后被杀，不得继续写工作树。

    变异钉：把 `proc_group.py` 的 `start_new_session=True` 摘掉 ⇒ 孙进程不在
    本进程组里 ⇒ `os.killpg` 打不到它 ⇒ 标记文件被写出 ⇒ 本测试红。
    """
    marker = tmp_path / "orphan-wrote-this"
    # 父进程派生一个 3 秒后写标记的孙进程，然后自己睡 30 秒（等超时杀掉父）
    code = (
        "import subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, '-c', "
        f"\"import time; time.sleep(3); open({str(marker)!r}, 'w').write('x')\"])\n"
        "time.sleep(30)\n"
    )
    with pytest.raises(subprocess.TimeoutExpired):
        run_with_group_kill([sys.executable, "-c", code], timeout=1)
    # 等到孙进程原本该写标记的时刻之后，确认它没写出来
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        assert not marker.exists(), (
            "孤儿孙进程存活并写了工作树——进程组清理失效"
            "（检查 start_new_session / killpg 是否被摘掉）")
        time.sleep(0.5)


def test_shell_mode_still_works() -> None:
    """`shell=True` 路径（`--check-cmd` 用）也要能跑。"""
    r = run_with_group_kill("exit 0", shell=True)
    assert r.returncode == 0


def test_text_false_returns_bytes() -> None:
    """`text=False` 必须真的回 bytes（M353）：`encoding` / `errors` 不得无条件传给 Popen。

    病灶：`Popen` 见到 `encoding=` 就把文本模式打开（即使 `text=False`），于是
    `atlas_check.run()` 这类走 bytes + `_decode_output`（issue #63 的多编码回退）的
    调用方拿到 str ⇒ `_decode_output` 里 `raw.decode` 抛 `AttributeError`。

    变异 M353：把 `encoding` / `errors` 移出 `if text:` 分支（无条件传给 Popen）⇒
    `text=False` 也回 str ⇒ 本钉红。
    """
    r = run_with_group_kill([sys.executable, "-c", "print('x')"], text=False)
    assert isinstance(r.stdout, bytes), f"text=False 却回 {type(r.stdout).__name__}"
    assert r.stdout.strip() == b"x"
    r2 = run_with_group_kill([sys.executable, "-c", "print('y')"])
    assert isinstance(r2.stdout, str), f"text=True 却回 {type(r2.stdout).__name__}"
    assert r2.stdout.strip() == "y"
