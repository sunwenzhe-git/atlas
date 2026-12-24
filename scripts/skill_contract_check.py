#!/usr/bin/env python3
"""skill 契约产物核对（WARN 试点，2026-12-24；gstack 抄件 B）。

只读；**只提醒不阻断**（exit 0 恒定，除非输入错误）——核对「skill 声称会产出的
必备产物」在项目根是否真的存在，防「说了没做」：skill 走完了流程，但产物没产出
就收口了。

试点范围（2026-12-24 先挑 2 个 skill；试点期只观测定形态，跑一段时间再决定是否
升成硬门）：`atlas-structure` → `.atlas/spec/structure/_meta.json` + `tour.md`；
`atlas-facts` → `product/facts/facts.md`（路径取自 `shared/layout.md` 平铺契约）。

用法（收口前可跑）：`python3 scripts/skill_contract_check.py [--root <项目根>]`
（路径按默认资产根 `product/` 硬编码——布局可配置的采纳仓可能误报 WARN，试点期接受。）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SKILL_ARTIFACTS: dict[str, tuple[str, ...]] = {
    "atlas-structure": (
        ".atlas/spec/structure/_meta.json",
        ".atlas/spec/structure/tour.md",
    ),
    "atlas-facts": ("product/facts/facts.md",),
}


def check(root: Path) -> list[dict]:
    """逐件核对产物存在性；返回行（skill / pattern / present）。只读。"""
    rows: list[dict] = []
    for skill, patterns in SKILL_ARTIFACTS.items():
        for pattern in patterns:
            rows.append({
                "skill": skill,
                "pattern": pattern,
                "present": bool(sorted(root.glob(pattern))),
            })
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="skill 契约产物核对（只读；只提醒不阻断）")
    ap.add_argument("--root", default=".", help="项目根（默认当前目录）")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"[FAIL] 根目录不存在：{root}", file=sys.stderr)
        return 2
    rows = check(root)
    missing = [r for r in rows if not r["present"]]
    for row in missing:
        print(f"[WARN] skill 产物缺失：{row['skill']} → {row['pattern']}")
    if not missing:
        print(f"[ok] {len(rows)} 件 skill 契约产物齐备")
    return 0


if __name__ == "__main__":
    sys.exit(main())
