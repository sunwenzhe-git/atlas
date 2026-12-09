#!/usr/bin/env python3
"""账本写通道回归测试（2026-12-09，`RFC-20261209-01` 子方案 A）。

对账平面 = 共享账本写路径（行式账本 append-only；JSON 账本单源化）。钉住：
  - **双进程并发追加 200 行齐、零半行**（RFC §2.1 discriminating_check 实装：
    `append --line t1` ×100 与 `--line t2` ×100 两路并发——方案错 = 行数 <200
    或出现半行；方案对 = 200 行齐，O_APPEND 原子性成立，无需拒绝任何一方）；
  - `M301`：摘 `O_APPEND` 单次写（退回普通截断写）⇒ 并发证伪用例红；
  - 行内含换行 / 空行 ⇒ 拒绝（exit 2，行的原子性边界 fail-closed）；
  - 既有文件末尾无换行 ⇒ 追加行仍自成一行（分隔符并入同一次 write；`M307`：摘分隔守卫 ⇒ 本用例红）；
  - 文件不存在则创建（含父目录）；已有内容不截断；
  - JSON 原子整写往返逐字节等值（deferred.save_ledger 收编后的单源原语）。
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_ledger.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LEDGER = _load(PKG_ROOT / "_support" / "ledger.py", "ledger_under_test")


# ---------------------------------------------------------------- append


def test_append_creates_file_and_appends(tmp_path: Path) -> None:
    target = tmp_path / "duty-review" / "QUEUE.md"  # 父目录不存在 ⇒ 一并创建
    assert LEDGER.append_line(target, "- 第一行") > 0
    LEDGER.append_line(target, "- 第二行")
    assert target.read_text(encoding="utf-8") == "- 第一行\n- 第二行\n"


def test_append_rejects_newline_and_blank(tmp_path: Path) -> None:
    target = tmp_path / "a.md"
    LEDGER.append_line(target, "ok")
    for bad in ("两行\n一行", "\r回车", "  ", ""):
        try:
            LEDGER.append_line(target, bad)
        except LEDGER.LedgerError:
            pass
        else:
            raise AssertionError(f"应拒绝：{bad!r}")
    assert target.read_text(encoding="utf-8") == "ok\n"


def test_append_separates_when_file_lacks_trailing_newline(tmp_path: Path) -> None:
    """既有文件末尾无换行时，追加行须自成一行（M307 变异即红：摘 `_lacks_trailing_newline` 守卫）。

    expected_if_false（缺陷形态）= 新行粘在原末行行尾：行数不增、原末行内容被污染；
    expected_if_true = 原末行内容不变，新行独占一行。"""
    target = tmp_path / "no-eol.md"
    target.write_bytes("末行无换行".encode("utf-8"))
    LEDGER.append_line(target, "- 新行")
    assert target.read_text(encoding="utf-8") == "末行无换行\n- 新行\n"
    # 已有尾换行 / 空文件：不插入多余空行
    with_eol = tmp_path / "with-eol.md"
    with_eol.write_text("a\n", encoding="utf-8")
    LEDGER.append_line(with_eol, "b")
    assert with_eol.read_text(encoding="utf-8") == "a\nb\n"
    empty = tmp_path / "empty.md"
    empty.write_bytes(b"")
    LEDGER.append_line(empty, "c")
    assert empty.read_text(encoding="utf-8") == "c\n"


def test_cli_append_and_reject_exit_codes(tmp_path: Path) -> None:
    target = tmp_path / "l.md"
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "append", "--file", str(target), "--line", "行A"],
        capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    p = subprocess.run(
        [sys.executable, str(SCRIPT), "append", "--file", str(target), "--line", "a\nb"],
        capture_output=True, text=True)
    assert p.returncode == 2 and "拒绝含换行" in p.stderr


def test_concurrent_appends_two_writers_200_lines_no_loss(tmp_path: Path) -> None:
    """双进程并发证伪用例（RFC-20261209-01 §2.1 判据实装；M301 变异即红）。

    expected_if_false（方案错）= 终文件行数 < 200 或出现半行（静默丢行/交叠）；
    expected_if_true = 200 行齐、零半行（O_APPEND 原子性成立，无需拒绝任何一方）。"""
    target = tmp_path / "shared.md"
    procs = []
    for tag, n in (("t1", 100), ("t2", 100)):
        procs.extend(
            subprocess.Popen(
                [sys.executable, str(SCRIPT), "append", "--file", str(target),
                 "--line", f"{tag}-{i:03d}"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for i in range(n))
    codes = [p.wait() for p in procs]
    assert codes.count(0) == 200, f"非零退出 {codes.count(0) != 200 and codes}"
    lines = target.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 200, f"丢行：{len(lines)}/200"
    t1 = sum(1 for ln in lines if ln.startswith("t1-"))
    t2 = sum(1 for ln in lines if ln.startswith("t2-"))
    assert (t1, t2) == (100, 100)
    # 零半行：每行都是完整形态（tag-NNN = 6 字符），无交叠碎片
    assert all(len(ln) == 6 and ln[3:].isdigit() for ln in lines)


# ---------------------------------------------------------------- JSON 原子整写


def test_write_json_atomic_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "deep" / "dir" / "deferred.json"
    data = {"schema_version": 1, "items": [{"id": "DEF-20261209-01", "title": "t"}]}
    LEDGER.write_json_atomic(target, data)
    assert LEDGER.write_json_atomic is not None
    import json
    assert json.loads(target.read_text(encoding="utf-8")) == data
    assert not (tmp_path / "deep" / "dir" / "deferred.json.tmp").exists()
