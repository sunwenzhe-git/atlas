#!/usr/bin/env python3
"""带进程组清理的子进程执行（2026-12-20，issue 源自 RFC-20261220-02 评审 P2-5/M12）。

**病**：`subprocess.run(timeout=)` 超时只杀直接子进程。`npx` / `npm test` 会起 node
子进程、`pytest-xdist` 会起 worker、`gradle` 会起 daemon——父进程被杀后这些孤儿
继续跑并继续写工作树。对**阻断门**（verify 的 `--check-cmd`）尤其有害：孤儿在
门返回后写盘，会让收口侧的新鲜度门/陈旧锚在「无测试结论」的情况下变红。

**做法**（POSIX / Windows 分叉，与 `win_compat` 同风格）：

- POSIX：`start_new_session=True` 让子进程成为新会话/进程组 leader，超时后
  `os.killpg(os.getpgid(pid), SIGKILL)` 整组杀掉；
- Windows：`CREATE_NEW_PROCESS_GROUP` 建组，超时后 `taskkill /F /T /PID` 杀整树
  （Windows 无进程组信号语义，`/T` 是官方整树手段）。

**返回值**：`CompletedProcess` 或抛 `subprocess.TimeoutExpired`（调用方自己决定
超时是 FAIL 还是未就绪——两条既有路径语义不同，本模块不替它们选）。

纯标准库。
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys

# 超时后等进程组彻底退出的宽限（秒）。给 SIGKILL 之后的回收留时间，
# 避免调用方紧接着读工作树时撞上正在消亡的进程。
_REAP_GRACE = 1.0


def _kill_group_posix(proc: subprocess.Popen) -> None:
    try:
        pgid = os.getpgid(proc.pid)
    except (ProcessLookupError, OSError):
        return
    # **安全阀**：子进程若没成为独立进程组 leader（start_new_session 失效 /
    # 平台差异 / 被变异摘掉），它的 pgid 会等于**调用方所在组**——此时 killpg
    # 会连自己一起杀掉（实测：摘掉 start_new_session 后 pytest 自己被 SIGKILL，
    # 整个测试进程静默消失，看起来像「测试没输出」）。所以只在自己不是该组
    # 成员时才整组杀；同组时退回只杀直接子进程。
    try:
        own_pgid = os.getpgid(0)
    except OSError:
        own_pgid = None
    if pgid == own_pgid:
        try:
            proc.kill()
        except (ProcessLookupError, OSError):
            pass
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, OSError):
        # 组已不存在 / 权限不足：退回只杀直接子进程（至少不留下本进程）
        try:
            proc.kill()
        except (ProcessLookupError, OSError):
            pass


def _kill_tree_windows(proc: subprocess.Popen) -> None:
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        try:
            proc.kill()
        except (ProcessLookupError, OSError):
            pass


def run_with_group_kill(
    argv,
    *,
    cwd=None,
    timeout: float | None = None,
    shell: bool = False,
    capture_output: bool = True,
    text: bool = True,
    encoding: str = "utf-8",
    errors: str = "replace",
    env=None,
) -> subprocess.CompletedProcess:
    """跑命令；超时则杀**整个进程组/进程树**后再抛 `TimeoutExpired`。

    与 `subprocess.run` 的差异只在超时路径：它保证不留下继续写盘的孤儿。
    其余参数语义与 `subprocess.run` 一致。
    """
    kwargs: dict = dict(cwd=cwd, shell=shell, text=text, env=env)
    # `encoding` / `errors` 只在文本模式有意义——无条件传给 Popen 会**隐式打开文本模式**
    # （Python 的 `Popen` 见到 `encoding` 就把 `text` 当 True），使 `text=False` 的调用方
    # 拿到 str 而不是 bytes（`atlas_check.run()` 依赖 bytes 走 `_decode_output` 的
    # 多编码回退，见 issue #63 的 Windows 代码页处理）。
    if text:
        kwargs["encoding"] = encoding
        kwargs["errors"] = errors
    # Popen 没有 capture_output；等价转成两条管道（与 subprocess.run 的语义一致）。
    if capture_output:
        kwargs["stdout"] = subprocess.PIPE
        kwargs["stderr"] = subprocess.PIPE
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(argv, **kwargs)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if sys.platform == "win32":
            _kill_tree_windows(proc)
        else:
            _kill_group_posix(proc)
        # 组已死，再回收一次拿残留输出（不让 communicate 再等 timeout）
        try:
            out, err = proc.communicate(timeout=_REAP_GRACE)
        except subprocess.TimeoutExpired:
            out, err = b"", b""
        raise subprocess.TimeoutExpired(
            cmd=argv, timeout=timeout or 0,
            output=out if not text else (out or ""),
            stderr=err if not text else (err or ""),
        ) from None
    return subprocess.CompletedProcess(
        args=argv, returncode=proc.returncode, stdout=out, stderr=err)
