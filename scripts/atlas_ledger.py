#!/usr/bin/env python3
"""账本 append 通道 CLI（2026-12-09，`RFC-20261209-01` 子方案 A）。

会话侧写共享账本（`duty-review/QUEUE.md`、`duty-review/bugs.md` 等行式账本）
的唯一合法入口：

  python3 scripts/atlas_ledger.py append --file duty-review/QUEUE.md --line "- 新观察行"

原语 = `O_APPEND` 单次 write（内核级原子追加，双进程并发不交叠不丢行）；
原语单源 = `_support/ledger.py`；条文单源 = `duty-review/README.md` §1
（直接整文件覆盖写共享账本 = 纪律违例）。`deferred.json` 等维护命令照旧走
`scripts/atlas_defer.py`。核销 / 改写类需求 v1 = 追加新行、末行生效。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from _support import ledger  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    app = sub.add_parser("append", help="向行式账本追加一行（O_APPEND 单次 write）")
    app.add_argument("--file", required=True, help="账本文件路径（项目根相对或绝对）")
    app.add_argument("--line", required=True, help="要追加的一行（不得含换行）")

    args = parser.parse_args(argv)
    try:
        if args.command == "append":
            written = ledger.append_line(args.file, args.line)
            print(f"已追加 {written} 字节 → {args.file}")
    except ledger.LedgerError as exc:
        print(f"atlas_ledger: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"atlas_ledger: 写入失败（{exc}）：{args.file}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
