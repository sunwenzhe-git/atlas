"""Cross-process locks, process probes, argv parsing, and link checks."""
from __future__ import annotations

import errno
import ntpath
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Sequence

_WINDOWS_LOCK_OFFSET = 1024 * 1024
_WINDOWS_LOCK_RETRY_SEC = 0.05
_IO_REPARSE_TAG_SYMLINK = 0xA000000C
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


class UnsafePathError(ValueError):
    pass


def _fcntl():
    try:
        import fcntl
    except ImportError:
        return None
    return fcntl


def _msvcrt():
    try:
        import msvcrt
    except ImportError:
        return None
    return msvcrt


def _windows_lock_region(fd: int) -> None:
    os.lseek(fd, _WINDOWS_LOCK_OFFSET, os.SEEK_SET)


def _windows_lock_once(fd: int, msvcrt) -> None:
    _windows_lock_region(fd)
    try:
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    except OSError as exc:
        if exc.errno in (errno.EACCES, errno.EDEADLK, errno.EAGAIN):
            raise BlockingIOError(
                errno.EAGAIN, "文件锁已被其它进程占用", getattr(exc, "filename", None)
            ) from exc
        raise


def _lock(fd: int, *, blocking: bool) -> None:
    fcntl = _fcntl()
    if fcntl is not None:
        flags = fcntl.LOCK_EX if blocking else (fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, flags)
        return

    msvcrt = _msvcrt()
    if msvcrt is None:
        raise OSError("当前平台没有可用的跨进程文件锁原语")
    if not blocking:
        _windows_lock_once(fd, msvcrt)
        return
    while True:
        try:
            _windows_lock_once(fd, msvcrt)
            return
        except BlockingIOError:
            time.sleep(_WINDOWS_LOCK_RETRY_SEC)


def lock_exclusive(fd: int) -> None:
    _lock(fd, blocking=True)


def lock_exclusive_nonblocking(fd: int) -> None:
    _lock(fd, blocking=False)


def unlock(fd: int) -> None:
    fcntl = _fcntl()
    if fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_UN)
        return
    msvcrt = _msvcrt()
    if msvcrt is None:
        raise OSError("当前平台没有可用的跨进程文件锁原语")
    _windows_lock_region(fd)
    try:
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    except OSError:
        pass


def bash_executable() -> str:
    if os.name != "nt":
        return shutil.which("bash") or "bash"
    env = os.environ if hasattr(os, "environ") else {}
    if env.get("ATLAS_DISABLE_GIT_BASH") == "1":
        raise OSError("Git Bash disabled by ATLAS_DISABLE_GIT_BASH")
    candidates = [env.get("ATLAS_GIT_BASH"), shutil.which("bash")]
    for key in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
        base = env.get(key)
        if base:
            candidates.append(str(Path(base) / "Git" / "bin" / "bash.exe"))
    for candidate in candidates:
        if not candidate:
            continue
        try:
            result = subprocess.run([candidate, "--version"], capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode == 0 and "GNU bash" in result.stdout:
            return candidate
    raise OSError("Git Bash not found")


def pid_exists(pid: int) -> bool:
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        except OSError:
            return False
        return True

    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        code = ctypes.get_last_error()
        if code == 87:
            return False
        return True
    try:
        exit_code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return True
        return exit_code.value == 259
    finally:
        kernel32.CloseHandle(handle)


def _normalize_single_quotes(command: str) -> str:
    pieces: list[str] = []
    start = 0
    in_double = False
    i = 0
    while i < len(command):
        if command[i] == '"':
            backslashes = 0
            j = i - 1
            while j >= start and command[j] == "\\":
                backslashes += 1
                j -= 1
            if backslashes % 2 == 0:
                in_double = not in_double
        elif command[i] == "'" and not in_double:
            previous = command[i - 1] if i > start else ""
            if not previous or previous.isspace() or previous == "=":
                end = command.find("'", i + 1)
                if end >= 0:
                    pieces.append(command[start:i])
                    pieces.append(subprocess.list2cmdline([command[i + 1:end]]))
                    i = end + 1
                    start = i
                    continue
        i += 1
    return "".join(pieces) + command[start:]


def _split_windows(command: str) -> list[str]:
    if "\0" in command:
        raise ValueError("embedded null character")
    import ctypes
    from ctypes import wintypes

    parse = ctypes.WinDLL("shell32", use_last_error=True).CommandLineToArgvW
    parse.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    parse.restype = ctypes.POINTER(wintypes.LPWSTR)
    free = ctypes.WinDLL("kernel32").LocalFree
    free.argtypes = [wintypes.HLOCAL]
    free.restype = wintypes.HLOCAL

    marker = "atlas-argv-end"
    argc = ctypes.c_int()
    argv = parse(f"atlas {_normalize_single_quotes(command)} {marker}", ctypes.byref(argc))
    if not argv:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if argv[argc.value - 1] != marker:
            raise ValueError("No closing quotation")
        return argv[1:argc.value - 1]
    finally:
        free(argv)


def split_command(command: str) -> list[str]:
    if os.name == "nt":
        return _split_windows(command)
    return shlex.split(command)


def join_command(argv: list[str]) -> str:
    if not argv:
        return ""
    if os.name == "nt":
        return subprocess.list2cmdline(argv)
    return shlex.join(argv)


_BATCH_SUFFIXES = (".cmd", ".bat")
_CMD_META_CHARS = set(" \t&|><()^")


def _comspec() -> str:
    env = os.environ if hasattr(os, "environ") else {}
    return env.get("COMSPEC") or "cmd.exe"


def _is_batch_target(cli: str) -> bool:
    suffix = Path(cli).suffix.lower()
    if suffix in _BATCH_SUFFIXES:
        return True
    if not suffix:
        resolved = shutil.which(cli)
        if resolved and Path(resolved).suffix.lower() in _BATCH_SUFFIXES:
            return True
    return False


def executable_argv(cli: str | Path, args: Sequence[str] = ()) -> list[str]:
    """Assemble subprocess argv; wrap .cmd/.bat shims via COMSPEC /c on Windows."""
    cli_str = str(cli)
    tail = [str(a) for a in args]
    if os.name != "nt":
        return [cli_str, *tail]
    if _is_batch_target(cli_str):
        return [_comspec(), "/c", cli_str, *tail]
    return [cli_str, *tail]


def _quote_cmd_token(token: str) -> str:
    if any(ch in token for ch in ("\0", "\r", "\n")):
        raise ValueError(f"Unsafe control character in cmd token: {token!r}")
    if token == "":
        return '""'
    if any(ch in _CMD_META_CHARS for ch in token) or '"' in token:
        escaped = token.replace('"', '\\"')
        return f'"{escaped}"'
    return token


def subprocess_target(cli: str | Path, args: Sequence[str] = ()) -> list[str] | str:
    """Return list argv normally, or `/d /s /c "..."` string for Windows batch files."""
    argv = executable_argv(cli, args)
    if os.name != "nt" or not _is_batch_target(str(cli)):
        return argv
    comspec = _quote_cmd_token(argv[0])
    inner = " ".join(_quote_cmd_token(part) for part in argv[2:])
    return f'{comspec} /d /s /c "{inner}"'


def is_any_absolute(path: str | Path) -> bool:
    """Return True if path is absolute under either POSIX or Windows rules."""
    text = str(path or "").strip()
    if not text:
        return False
    return (
        posixpath.isabs(text)
        or ntpath.isabs(text)
        or text.startswith(("/", "\\"))
        or bool(re.match(r"^[A-Za-z]:", text))
    )


def ensure_utf8_stdio() -> None:
    """Reconfigure standard streams to UTF-8 so `python -I` / Windows cp1252 won't crash."""
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def is_link_like(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
    except OSError:
        return True
    if os.name != "nt":
        return False
    try:
        stat = os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return getattr(stat, "st_reparse_tag", 0) in (
        _IO_REPARSE_TAG_SYMLINK,
        _IO_REPARSE_TAG_MOUNT_POINT,
    )


def assert_no_link_components(base: Path, target: Path, *, allow_root_link: bool = False) -> None:
    base_abs = base.absolute()
    target_abs = target.absolute()
    if not allow_root_link and is_link_like(base_abs):
        raise UnsafePathError(f"项目根不得为链接：{base_abs}")
    try:
        relative = target_abs.relative_to(base_abs)
    except ValueError as exc:
        raise UnsafePathError(f"路径逃逸项目根：{target_abs}") from exc
    current = base_abs
    for part in relative.parts:
        current = current / part
        if is_link_like(current):
            raise UnsafePathError(f"路径含链接，拒绝：{current}")
    try:
        resolved_base = base_abs.resolve()
        resolved_target = target_abs.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise UnsafePathError(f"路径无法解析：{target_abs}: {exc}") from exc
    if not resolved_target.is_relative_to(resolved_base):
        raise UnsafePathError(f"路径逃逸项目根：{target_abs}")
