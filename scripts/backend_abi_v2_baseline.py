#!/usr/bin/env python3
"""backend ABI v2.1 基线落盘（默认 dry-run）。

基线形态：`{AC: {"covered": bool, "dims": [C01, ...]}}`。
默认只打印；`--write` 才落盘。已有基线时**拒绝净减覆盖**，除非 `--force`。

退出码：0 成功（打印/落盘）、1 拒绝（门 FAIL / 基线净减 / 覆盖为空）、
        2 契约/配置错误、3 未就绪。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from _support import backend_abi_v2 as abi  # noqa: E402

VALIDATOR = _ROOT / "validators" / "validate_backend_abi_v2.py"
DEFAULT_BASELINE = abi.BASELINE_PATH


def plan_baseline(
    current: dict,
    previous: dict,
    *,
    force: bool = False,
) -> tuple[dict[str, dict] | None, list[str]]:
    """返回 (待写基线, 拒绝原因)。拒绝原因非空 ⇒ 不写。"""
    try:
        normalized = abi.normalize_coverage(current)
    except ValueError as exc:
        return None, [str(exc)]
    if not normalized:
        return None, ["覆盖为空，拒绝落盘（没有可棘轮的 AC）"]

    try:
        previous_normalized = abi.normalize_coverage(previous)
    except ValueError as exc:
        return None, [f"已有基线不可读：{exc}"]
    if previous_normalized:
        regressions = abi.compare_baseline(normalized, previous_normalized)
        if regressions and not force:
            return None, [
                "基线净减，拒绝覆盖（确需重置请加 --force）：" + "；".join(regressions)
            ]
    return normalized, []


def _run_validator(root: Path) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(VALIDATOR), "--root", str(root), "--json",
         "--allow-missing-baseline"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False,
    )
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        return 2, {"status": "FAIL", "error": "validator 未输出合法 JSON",
                   "detail": detail[-3:]}
    return proc.returncode, payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="项目根目录")
    parser.add_argument("--path", type=Path, default=None,
                        help=f"基线路径（缺省 {DEFAULT_BASELINE}）")
    parser.add_argument("--write", action="store_true", help="落盘（缺省只打印）")
    parser.add_argument("--force", action="store_true", help="允许覆盖净减基线")
    args = parser.parse_args()

    root = args.root.resolve()
    baseline_path = args.path or (root / DEFAULT_BASELINE)
    if not baseline_path.is_absolute():
        baseline_path = root / baseline_path

    code, payload = _run_validator(root)
    if code == 3:
        print(f"未就绪：{payload.get('status', '')}", file=sys.stderr)
        return 3
    if code == 2:
        print(f"契约/配置错误：{payload}", file=sys.stderr)
        return 2
    if code == 1:
        print("门判定 FAIL，拒绝落盘（先修复缺口，避免冻结坏基线）", file=sys.stderr)
        return 1
    if code != 0:
        print(f"validator 异常退出：{code}", file=sys.stderr)
        return 2

    coverage = payload.get("coverage") or {}
    try:
        previous = abi.load_baseline(baseline_path)
    except (OSError, ValueError) as exc:
        print(f"已有基线不可读：{exc}", file=sys.stderr)
        return 2
    baseline, reasons = plan_baseline(coverage, previous, force=args.force)
    if baseline is None:
        for reason in reasons:
            print(reason, file=sys.stderr)
        return 1

    text = json.dumps(baseline, ensure_ascii=False, indent=2) + "\n"
    if not args.write:
        print(text, end="")
        return 0

    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(text, encoding="utf-8")
    covered = sum(1 for entry in baseline.values() if entry["covered"])
    print(f"基线已写入 {baseline_path}（AC {len(baseline)}，covered {covered}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
