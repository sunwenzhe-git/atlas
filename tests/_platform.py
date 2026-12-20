#!/usr/bin/env python3
"""Four-track CI/local platform label and skip-declaration helpers."""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

import pytest

VALID_ENV_LABELS: tuple[str, ...] = (
    "ubuntu-posix",
    "macos",
    "windows-git-bash",
    "windows-native",
)

VALID_SKIP_KINDS: tuple[str, ...] = (
    "platform_exclusive",
    "capability_missing",
    "dependency_missing",
    "runtime_guard",
)


def env_label() -> str:
    """Return the canonical four-track environment label.

    Reads ``ATLAS_TEST_ENV`` when set (fail-closed on unknown labels) and falls
    back to platform + Git Bash detection for local runs.
    """
    explicit = os.environ.get("ATLAS_TEST_ENV", "").strip()
    if explicit:
        if explicit not in VALID_ENV_LABELS:
            raise ValueError(
                f"非法 ATLAS_TEST_ENV={explicit!r}，允许值：{', '.join(VALID_ENV_LABELS)}"
            )
        return explicit
    if sys.platform == "darwin":
        return "macos"
    if os.name == "nt":
        if os.environ.get("ATLAS_DISABLE_GIT_BASH") == "1":
            return "windows-native"
        if os.environ.get("MSYSTEM"):
            return "windows-git-bash"
        return "windows-native"
    return "ubuntu-posix"


def is_windows_native() -> bool:
    return env_label() == "windows-native"


def is_windows_git_bash() -> bool:
    return env_label() == "windows-git-bash"


def is_windows() -> bool:
    return env_label() in ("windows-native", "windows-git-bash")


def is_posix() -> bool:
    return env_label() in ("ubuntu-posix", "macos")


def platform_skip(
    *,
    expected_on: Iterable[str],
    kind: str,
    reason: str,
    condition: bool | None = None,
):
    """Build a pytest skipif marker bound to canonical env labels and skip kind."""
    envs = tuple(expected_on)
    if not envs:
        raise ValueError("expected_on 不能为空")
    unknown = [e for e in envs if e not in VALID_ENV_LABELS]
    if unknown:
        raise ValueError(f"未知环境标签：{unknown}")
    if kind not in VALID_SKIP_KINDS:
        raise ValueError(f"未知 skip kind：{kind!r}")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("skip reason 必须为非空字符串")
    if kind == "runtime_guard" and set(envs) != set(VALID_ENV_LABELS):
        raise ValueError("runtime_guard 的 expected_on 必须为四环境全集")
    should_skip = (env_label() in envs) if condition is None else bool(condition)
    return pytest.mark.skipif(should_skip, reason=reason)


def rmtree_force(path: Path) -> None:
    """Remove a directory tree on any OS, clearing read-only bits (e.g. Windows .git/objects)."""
    target = Path(path)
    if not target.exists() and not target.is_symlink():
        return

    def _onexc(func, p, exc_info):
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
            func(p)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(target, onexc=_onexc)
    else:
        shutil.rmtree(target, onerror=lambda f, p, ei: _onexc(f, p, ei))


def disable_git_autocrlf(root: Path) -> None:
    """Force core.autocrlf=false inside a temporary test git repository."""
    subprocess.run(["git", "-C", str(root), "config", "core.autocrlf", "false"],
                   check=True, capture_output=True)


def write_py_cli_shim(directory: Path, stem: str, script_text: str) -> Path:
    """Write a cross-platform Python CLI entrypoint (.cmd shim on Windows, executable .py on POSIX)."""
    directory.mkdir(parents=True, exist_ok=True)
    body_py = script_text if script_text.startswith("#!") else ("#!/usr/bin/env python3\n" + script_text)
    py_path = directory / f"{stem}.py"
    py_path.write_bytes(body_py.encode("utf-8"))
    if os.name == "nt":
        cmd_path = directory / f"{stem}.cmd"
        body = f'@echo off\r\n"{sys.executable}" "%~dp0{stem}.py" %*\r\n'
        cmd_path.write_bytes(body.encode("utf-8"))
        return cmd_path
    py_path.chmod(0o755)
    return py_path


def make_dir_link(dst: Path, target: Path) -> tuple[bool, str]:
    """Create a directory symlink (POSIX) or NTFS junction fallback (Windows)."""
    try:
        dst.symlink_to(target, target_is_directory=True)
        return True, ""
    except OSError as exc:
        if os.name != "nt":
            return False, str(exc)
        comspec = os.environ.get("COMSPEC") or "cmd.exe"
        res = subprocess.run(
            [comspec, "/c", "mklink", "/J", str(dst), str(target)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if res.returncode == 0:
            return True, ""
        return False, (res.stderr or res.stdout or str(exc)).strip()
