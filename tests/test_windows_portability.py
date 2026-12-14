from __future__ import annotations

import hashlib
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support import guarded_continuation as gc  # noqa: E402
from _support import pw_runner  # noqa: E402
from _support import win_compat as wc  # noqa: E402
from _support.win_compat import (  # noqa: E402
    UnsafePathError,
    assert_no_link_components,
    bash_executable,
    lock_exclusive,
    lock_exclusive_nonblocking,
    pid_exists,
    split_command,
    unlock,
)


def test_bash_executable_skips_wsl_without_distro(monkeypatch) -> None:
    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv[0])
        if argv[0].endswith("System32/bash.exe"):
            return subprocess.CompletedProcess(argv, 1, "", "WSL has no installed distributions")
        return subprocess.CompletedProcess(argv, 0, "GNU bash, version 5.2", "")

    monkeypatch.setattr(wc, "os", SimpleNamespace(name="nt", environ={"ProgramFiles": "C:/Program Files"}))
    monkeypatch.setattr(wc.shutil, "which", lambda name: "C:/Windows/System32/bash.exe")
    monkeypatch.setattr(wc.subprocess, "run", fake_run)
    assert Path(bash_executable()) == Path("C:/Program Files/Git/bin/bash.exe")
    assert [Path(call) for call in calls] == [
        Path("C:/Windows/System32/bash.exe"), Path("C:/Program Files/Git/bin/bash.exe")
    ]


def _wait_for(path: Path, timeout: float = 5.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return
        time.sleep(0.02)
    raise AssertionError(f"timeout waiting for {path}")


def _lock_child(lock_path: Path, ready: Path, hold_seconds: float) -> subprocess.Popen:
    code = """
import os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from _support.win_compat import lock_exclusive_nonblocking
fd = os.open(sys.argv[2], os.O_CREAT | os.O_RDWR, 0o644)
lock_exclusive_nonblocking(fd)
Path(sys.argv[3]).write_text('ready', encoding='utf-8')
time.sleep(float(sys.argv[4]))
os.close(fd)
"""
    return subprocess.Popen(
        [sys.executable, "-c", code, str(PKG_ROOT), str(lock_path), str(ready), str(hold_seconds)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _make_dir_link(link: Path, target: Path) -> None:
    if os.name == "nt":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            pytest.skip(f"cannot create junction: {result.stderr or result.stdout}")
    else:
        link.symlink_to(target, target_is_directory=True)


def test_pid_exists_does_not_kill_child() -> None:
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert pid_exists(child.pid)
        time.sleep(0.05)
        assert child.poll() is None
    finally:
        child.terminate()
        child.wait(timeout=5)
    assert not pid_exists(child.pid)
    assert not pid_exists(0)
    assert not pid_exists(-1)


def test_nonblocking_lock_conflicts_across_processes(tmp_path: Path) -> None:
    lock_path = tmp_path / "write.lock"
    ready = tmp_path / "ready"
    child = _lock_child(lock_path, ready, 30)
    try:
        _wait_for(ready)
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            with pytest.raises(BlockingIOError):
                lock_exclusive_nonblocking(fd)
        finally:
            os.close(fd)
    finally:
        child.terminate()
        child.wait(timeout=5)


@pytest.mark.skipif(os.name != "nt", reason="Windows CRT retry limit is Windows-specific")
def test_windows_blocking_lock_waits_past_crt_limit(tmp_path: Path) -> None:
    lock_path = tmp_path / "write.lock"
    ready = tmp_path / "ready"
    child = _lock_child(lock_path, ready, 11)
    try:
        _wait_for(ready)
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
        started = time.monotonic()
        try:
            lock_exclusive(fd)
            assert time.monotonic() - started >= 10.5
            unlock(fd)
        finally:
            os.close(fd)
    finally:
        child.terminate()
        child.wait(timeout=5)


def test_link_guard_rejects_linked_ancestor(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    link = tmp_path / "link"
    _make_dir_link(link, outside)
    with pytest.raises(UnsafePathError):
        assert_no_link_components(tmp_path, link / "evil")
    with pytest.raises(gc.PlanError):
        gc.safe_mkdir_nofollow(tmp_path, ("link", "evil"))
    with pytest.raises(gc.PlanError):
        gc.write_exclusive(link / "evil.json", "{}\n")
    with pytest.raises(gc.PlanError):
        gc.write_exclusive(link / "nested" / "evil.json", "{}\n", root=tmp_path)


def test_explicit_link_root_is_allowed_when_target_stays_inside(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    root_link = tmp_path / "root-link"
    _make_dir_link(root_link, real)
    gc.write_exclusive(root_link / "ok.json", "{}\n", root=root_link)
    assert (real / "ok.json").is_file()


def test_hashed_writes_keep_lf_bytes(tmp_path: Path) -> None:
    first = tmp_path / "first.json"
    first_sha = gc.write_json_exclusive(first, {"a": 1})
    assert first_sha == hashlib.sha256(first.read_bytes()).hexdigest()
    assert b"\r\n" not in first.read_bytes()

    second = tmp_path / "second.json"
    second_sha = gc.atomic_write_json_durable(second, {"b": 2})
    assert second_sha == hashlib.sha256(second.read_bytes()).hexdigest()
    assert b"\r\n" not in second.read_bytes()

    run = tmp_path / "run"
    run.mkdir()
    gc.append_wal(run, {"phase": "INTENT"})
    assert b"\r\n" not in (run / "wal.jsonl").read_bytes()


@pytest.mark.skipif(os.name == "nt", reason="POSIX shlex compatibility")
def test_posix_argv_split_matches_shlex() -> None:
    commands = [
        r'python "C:\path with spaces\a.py" --flag',
        "python -c 'print(1)'",
        r'node scripts\run.js --root "C:\my project"',
    ]
    for command in commands:
        assert split_command(command) == shlex.split(command)


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell fixture")
def test_probe_replaces_invalid_utf8(tmp_path: Path) -> None:
    node = tmp_path / "node"
    node.write_text("#!/bin/sh\nprintf '\\377\\376'\nexit 1\n", encoding="utf-8")
    node.chmod(0o755)
    ok, detail = pw_runner.probe(tmp_path, node=str(node))
    assert not ok
    assert detail


def test_installer_probe_is_fail_closed() -> None:
    install = (PKG_ROOT / "install.sh").read_text(encoding="utf-8")
    assert "sys.version_info >= (3, 10)" in install
    assert "[Ww]indows[Aa]pps" in install


@pytest.mark.skipif(os.name == "nt", reason="install.sh runs on the Git Bash track")
def test_installer_probes_real_python() -> None:
    install = PKG_ROOT / "install.sh"
    env = dict(os.environ, ATLAS_PYTHON=sys.executable)
    help_run = subprocess.run(["bash", str(install), "--help"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=env)
    assert help_run.returncode == 0, help_run.stdout + help_run.stderr
    bad_env = dict(env, ATLAS_PYTHON="/bin/false")
    bad_run = subprocess.run(["bash", str(install), "--help"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace", env=bad_env)
    assert bad_run.returncode == 2


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell fixture")
def test_installer_auto_probe_uses_python_fallback(tmp_path: Path) -> None:
    bash = shutil.which("bash")
    assert bash
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "python3"
    stub.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    stub.chmod(0o755)
    (bin_dir / "python").symlink_to(sys.executable)
    env = dict(os.environ, PATH=f"{bin_dir}:/usr/bin:/bin", ATLAS_PYTHON="")
    result = subprocess.run([bash, str(PKG_ROOT / "install.sh"), "--help"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", env=env)
    assert result.returncode == 0, result.stdout + result.stderr


def _isolated_installer_path(tmp_path: Path) -> Path:
    """只含 dirname 的最小 PATH：全不可用场景不得捡宿主解释器。"""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    dirname = shutil.which("dirname")
    assert dirname
    (bindir / "dirname").symlink_to(dirname)
    return bindir


def _fail_stub(path: Path) -> None:
    path.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    path.chmod(0o755)


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell fixture")
def test_installer_auto_probe_uses_versioned_python_fallback(tmp_path: Path) -> None:
    bash = shutil.which("bash")
    assert bash
    bin_dir = _isolated_installer_path(tmp_path)
    for name in ("python3", "python"):
        _fail_stub(bin_dir / name)
    (bin_dir / "python3.12").symlink_to(sys.executable)
    env = dict(os.environ, PATH=str(bin_dir), ATLAS_PYTHON="")
    result = subprocess.run([bash, str(PKG_ROOT / "install.sh"), "--help"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", env=env)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(os.name == "nt", reason="POSIX shell fixture")
def test_installer_auto_probe_fails_when_all_candidates_fail(tmp_path: Path) -> None:
    bash = shutil.which("bash")
    assert bash
    bin_dir = _isolated_installer_path(tmp_path)
    names = ("python3", "python", "py", "python3.15", "python3.14", "python3.13",
             "python3.12", "python3.11", "python3.10")
    for name in names:
        _fail_stub(bin_dir / name)
    env = dict(os.environ, PATH=str(bin_dir), ATLAS_PYTHON="")
    result = subprocess.run([bash, str(PKG_ROOT / "install.sh"), "--help"],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", env=env)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "python3.15" in result.stderr


def test_gitattributes_force_expected_line_endings() -> None:
    assert (PKG_ROOT / ".gitattributes").is_file()
    checked = subprocess.run(["git", "check-attr", "eol", "--", "install.sh", "tool.ps1"],
                             cwd=PKG_ROOT, capture_output=True, text=True, check=True)
    assert "install.sh: eol: lf" in checked.stdout, checked.stdout
    assert "tool.ps1: eol: crlf" in checked.stdout, checked.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows batch shim")
def test_windows_cmd_shim_executes_without_shell(tmp_path: Path) -> None:
    shim = tmp_path / "playwright.cmd"
    shim.write_bytes(b"@echo off\r\necho shim-ok\r\n")
    result = subprocess.run([str(shim)], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", shell=False)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "shim-ok" in result.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows native argv grammar")
def test_windows_argv_split_preserves_paths_and_quotes() -> None:
    assert split_command(r'"C:\Program Files\Python\python.exe" "D:\tmp\a.py" --flag') == [
        r"C:\Program Files\Python\python.exe",
        r"D:\tmp\a.py",
        "--flag",
    ]
    assert split_command(r'python --path="C:\Program Files\Atlas" --ok') == [
        "python",
        r"--path=C:\Program Files\Atlas",
        "--ok",
    ]
    assert split_command(r"python 'C:\Program Files\Atlas\a.py' --ok") == [
        "python",
        r"C:\Program Files\Atlas\a.py",
        "--ok",
    ]
    assert split_command(r"python it's --ok") == ["python", "it's", "--ok"]


# ---------------------------------------------------------------- R5：CLI 认 ATLAS_PYTHON

def _run_cli(env_extra: dict) -> subprocess.CompletedProcess[str]:
    """跑真实 CLI 的一条会用到 Python 的命令（`solution status` 恒走 runPython）。"""
    env = dict(os.environ, **env_extra)
    return subprocess.run(
        ["node", str(PKG_ROOT / "bin" / "atlas.js"), "solution", "status"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, cwd=str(PKG_ROOT),
    )


@pytest.mark.skipif(shutil.which("node") is None, reason="需要 node 跑 CLI")
def test_cli_honours_atlas_python_override() -> None:
    """R5：可用的 `ATLAS_PYTHON` 必须被 CLI 采用（#86 缺陷 4 建议 2 的后半）。

    断言方式：给一个**只存在于该变量里**的解释器，命令仍要跑进业务逻辑
    （不是「未找到可用的 Python」）。这里用真实解释器，因此只证「变量被读到」。
    """
    res = _run_cli({"ATLAS_PYTHON": sys.executable})
    assert "未找到可用的 Python" not in (res.stdout + res.stderr), res.stderr
    assert "ATLAS_PYTHON 指向的解释器不可用" not in res.stderr, res.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="需要 node 跑 CLI")
@pytest.mark.skipif(os.name == "nt", reason="POSIX 路径 /bin/false")
def test_cli_rejects_unusable_atlas_python_without_falling_back() -> None:
    """R5 证伪条件：`ATLAS_PYTHON` 不可用 ⇒ 退出码 2 且点名变量，**不回退**到别的解释器。"""
    res = _run_cli({"ATLAS_PYTHON": "/bin/false"})
    assert res.returncode == 2, res.stdout + res.stderr
    assert "ATLAS_PYTHON 指向的解释器不可用" in res.stderr, res.stderr
