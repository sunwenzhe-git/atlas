#!/usr/bin/env python3
"""立项决策记录的材料齐套检查（只读；`skills/atlas-ablate/SKILL.md` §3.5）。

判据边界：本器只判「机器可读块是否齐套 + 阈值是否达标」，**不代拍板**。
G3（复用 §3 四护栏）与 G4（三元成本上界）仍由维护者人工签字；退役走 §3，不在本器。

输入：`research/decisions/*.md`（缺省扫描，跳过 `TEMPLATE.md`），文件内须含一个
```yaml 代码块，键集见 `research/decisions/TEMPLATE.md`。

判定：
* 所有决策：`consumer` / `evidence_problem` / `evidence_benefit` / `budget_cap` /
  `falsification` / `deadline` / `stop_loss` / `rollback` / `owner` 非空且非占位符
  （`<...>` / `无` / `TODO` / `N/A` / `-`）；`decision` 在三值内；
  `sample_n` / `cost_share_pct` 为非负数；`min_generations >= 1`；
  `insurance_exemption` ∈ {是, 否}。
* `立项`：`sample_n >= 3` 或 `cost_share_pct > 5`；`min_generations >= 2`；deadline 合法。
* `暂不立项` / `观察`：`reopen_condition` 非空。
* `退役` 不在本器（走 `atlas-ablate` §3 四护栏），出现即判 `E_DECISION_ENUM`。

退出码：0 全通过；1 有违规；2 输入错误（目录/文件不存在 / 无可检查文件）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

BLOCK_RE = re.compile(r"^```yaml[ \t]*\n(.*?)^```", re.S | re.M)
KV_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*?)\s*$")
INLINE_COMMENT_RE = re.compile(r"\s+#\s.*$")
DECISIONS = ("立项", "观察", "暂不立项")
PLACEHOLDERS = {"无", "TODO", "N/A", "NA", "-", "—", "–"}
REQUIRED = ("decision", "consumer", "evidence_problem", "evidence_benefit",
            "sample_n", "cost_share_pct", "budget_cap", "falsification", "deadline",
            "stop_loss", "insurance_exemption", "rollback", "min_generations",
            "reopen_condition", "owner")
DEFAULT_DIR = Path("research") / "decisions"


class RecordError(Exception):
    pass


def parse_yaml_block(text: str) -> dict[str, str]:
    """取首个 ```yaml 块，返回 key -> 去行内注释后的字符串值。"""
    match = BLOCK_RE.search(text)
    if not match:
        raise RecordError("缺 ```yaml 机器可读块")
    fields: dict[str, str] = {}
    for raw in match.group(1).splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = KV_RE.match(line)
        if not item:
            continue
        value = INLINE_COMMENT_RE.sub("", item.group(2)).strip()
        fields[item.group(1)] = value
    return fields


def _as_int(fields: dict[str, str], key: str, violations: list[str]) -> int | None:
    try:
        return int(fields.get(key, ""))
    except (TypeError, ValueError):
        violations.append(f"E_BAD_NUMBER:{key}")
        return None


def _as_float(fields: dict[str, str], key: str, violations: list[str]) -> float | None:
    try:
        return float(fields.get(key, ""))
    except (TypeError, ValueError):
        violations.append(f"E_BAD_NUMBER:{key}")
        return None


def _is_placeholder(value: str) -> bool:
    """空值 / 模板尖括号 / 常见占位词都不算「填了」。"""
    text = value.strip()
    if not text or text in PLACEHOLDERS:
        return True
    return text.startswith("<") and text.endswith(">")


def check_record(text: str) -> list[str]:
    """返回违规码清单；空 = 通过。纯函数，便于变异测试复用。"""
    violations: list[str] = []
    try:
        fields = parse_yaml_block(text)
    except RecordError:
        return ["E_NO_BLOCK"]

    for key in REQUIRED:
        if key not in fields:
            violations.append(f"E_FIELD_MISSING:{key}")

    decision = fields.get("decision", "")
    if decision not in DECISIONS:
        violations.append("E_DECISION_ENUM")

    for key in ("consumer", "evidence_problem", "evidence_benefit", "budget_cap",
                "falsification", "deadline", "stop_loss", "rollback", "owner"):
        if _is_placeholder(fields.get(key, "")):
            violations.append(f"E_PLACEHOLDER:{key}")

    if fields.get("insurance_exemption") not in ("是", "否"):
        violations.append("E_INSURANCE_ENUM")

    sample_n = _as_int(fields, "sample_n", violations)
    cost = _as_float(fields, "cost_share_pct", violations)
    generations = _as_int(fields, "min_generations", violations)

    if sample_n is not None and sample_n < 0:
        violations.append("E_NEGATIVE:sample_n")
    if cost is not None and cost < 0:
        violations.append("E_NEGATIVE:cost_share_pct")
    if generations is not None and generations < 1:
        violations.append("E_MIN_GENERATIONS")

    deadline = fields.get("deadline", "")
    if deadline:
        try:
            date.fromisoformat(deadline)
        except ValueError:
            violations.append("E_DEADLINE")

    if decision == "立项":
        if not ((sample_n is not None and sample_n >= 3)
                or (cost is not None and cost > 5)):
            violations.append("E_SAMPLE_OR_COST")
        if generations is not None and generations < 2:
            violations.append("E_MIN_GENERATIONS")
    elif decision in ("暂不立项", "观察"):
        if _is_placeholder(fields.get("reopen_condition", "")):
            violations.append("E_REOPEN")

    return violations


def discover(root: Path, paths: list[str]) -> list[Path]:
    if paths:
        found = [Path(p) if Path(p).is_absolute() else root / p for p in paths]
        missing = [str(p) for p in found if not p.is_file()]
        if missing:
            raise RecordError("指定的决策记录不存在：" + "、".join(missing))
    else:
        base = root / DEFAULT_DIR
        if not base.is_dir():
            raise RecordError(f"决策目录不存在：{base}")
        found = sorted(base.glob("*.md"))
    return [p for p in found if p.is_file() and p.name != "TEMPLATE.md"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="决策记录材料齐套检查（只读，不代拍板）")
    ap.add_argument("--root", default=".", help="仓库根（默认当前目录）")
    ap.add_argument("--path", nargs="*", default=[], help="指定决策记录文件（可多个）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    try:
        files = discover(root, args.path)
    except RecordError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2
    if not files:
        print("[FAIL] 没有可检查的决策记录", file=sys.stderr)
        return 2

    results = []
    failed = False
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            print(f"[FAIL] 无法读取 {path}: {exc}", file=sys.stderr)
            return 2
        violations = check_record(text)
        try:
            rel = path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = str(path.resolve())
        results.append({"path": rel, "ok": not violations, "violations": violations})
        failed = failed or bool(violations)

    if args.json:
        print(json.dumps({"ok": not failed, "records": results}, ensure_ascii=False, indent=1))
    else:
        for row in results:
            mark = "PASS" if row["ok"] else "FAIL"
            print(f"[{mark}] {row['path']}")
            for code in row["violations"]:
                print(f"  - {code}")
        print(f"{len(results)} 份记录，{sum(not r['ok'] for r in results)} 份有违规")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
