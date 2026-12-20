#!/usr/bin/env python3
"""账本写通道原语（2026-12-09，`RFC-20261209-01` 子方案 A；单源模块）。

两类账本两种原语：
1. **行式账本**（`duty-review/QUEUE.md`、`duty-review/bugs.md`）——append-only：
   `append_line` = `os.open(O_APPEND)` + **单次 `write`**。本地 FS 内核级原子：
   双进程并发追加不交叠、不丢行（各次 write 互相只拼接不覆盖）。核销 / 改写类
   需求 v1 一律「追加新行、末行生效」，不做定点改写（原语挂 QUEUE 观察室，
   出现真实改写冲突病案后另批立项）。行内含换行 ⇒ 拒绝（行的原子性边界，
   fail-closed）。
2. **JSON 账本**（`.atlas/deferred.json`）——单对象文档，读改写不可避免：
   `write_json_atomic` = temp + `os.replace`。并发语义边界（如实声明）：
   双进程同时读-改-写仍是后写覆盖先写；该面 v1 的免疫依赖「唯一写方 =
   `atlas_defer.py` CLI、人在环操作」+ 写路径单源化（全部 JSON 账本写都经
   本原语），不由通道本身承诺。

CLI 面 = `scripts/atlas_ledger.py`（会话侧 append 唯一入口）；
写侧收编 = `_support/deferred.py::save_ledger`（唯一 JSON 账本写方）。
条文单源 = `duty-review/README.md` §1。纯标准库。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from _support.win_compat import lock_exclusive, unlock


class LedgerError(RuntimeError):
    """通道原语拒绝（行形态非法 / 部分写入等 fail-closed 场景）。"""


def _lacks_trailing_newline(p: Path) -> bool:
    """既有文件非空且末字节不是换行。"""
    try:
        size = p.stat().st_size
    except FileNotFoundError:
        return False
    if size == 0:
        return False
    with open(p, "rb") as fh:
        fh.seek(size - 1)
        return fh.read(1) != b"\n"


def append_line(path: str | Path, line: str) -> int:
    """向行式账本追加一行（O_APPEND 单次 write，返回写入字节数）。

    行内不得含换行 / 回车（`LedgerError`）；文件不存在则创建（含父目录）。
    既有文件末尾无换行时，先补一个换行分隔符——分隔符与行数据放在**同一次
    write** 里（不新增写入窗口）；双进程同时判定缺分隔符时至多多出一个空行，
    不粘连、不丢行。
    """
    text = str(line)
    if not text.strip():
        raise LedgerError("append 拒绝空行（行的原子性单元不能为空）")
    if "\n" in text or "\r" in text:
        raise LedgerError(
            f"append 拒绝含换行的行（一次只追加一行，多行请分多次调用）：{text[:40]!r}…")
    data = (text + "\n").encode("utf-8")
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    flags = (os.O_RDWR if os.name == "nt" else os.O_WRONLY) | os.O_CREAT | os.O_APPEND
    fd = os.open(str(p), flags, 0o644)
    locked = False
    try:
        if os.name == "nt":
            lock_exclusive(fd)
            locked = True
            os.lseek(fd, 0, os.SEEK_END)
        if _lacks_trailing_newline(p):
            data = b"\n" + data
        written = os.write(fd, data)
    finally:
        if locked:
            unlock(fd)
        os.close(fd)
    if written != len(data):
        # 常规文件小缓冲不会部分写；真发生时响应亮错误，不静默半行。
        raise LedgerError(
            f"append 部分写入（{written}/{len(data)} 字节）：{p}"
            "——半行已落盘，请人工检查该文件尾部并清理残行后重试")
    return written


def write_json_atomic(path: str | Path, data: dict) -> None:
    """JSON 账本原子整写（temp + `os.replace`；并发边界见模块 docstring）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, p)
