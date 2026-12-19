#!/usr/bin/env python3
"""Four-track CI/local platform label and skip-declaration helpers."""
from __future__ import annotations

import os
import sys
from collections.abc import Iterable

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
