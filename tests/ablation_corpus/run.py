#!/usr/bin/env python3
"""atlas-ablate 层 2 守卫语料固定回归入口（源包内）。

把「每个门只被自己的坏输入打红」做成可重复执行的固定测试集：fixture 不是临时脚本，
而是 `tests/ablation_corpus/cases.json` 里受版本管理的 mutation 清单；宿主（采纳仓
工作树）只提供基线资产，不承载语料。

用法：
    python3 tests/ablation_corpus/run.py --host <采纳仓根> [--out <证据目录>]
    python3 tests/ablation_corpus/run.py --host <采纳仓根> --only validate_task_card
    python3 tests/ablation_corpus/run.py --list

判定口径：
  * 基线先跑一轮（--fast 全门册），fixture 后逐门对比行状态。
  * `expect=FAIL`：目标行必须从非 FAIL 变为 FAIL；`expect=WARN`：必须从非 WARN 变为 WARN。
  * `exclusive=true`：除目标行外不得有其它行的 FAIL/WARN 状态变化。
  * `expect=UNCOVERED`：不投放，报告里写明原因；未覆盖 ≠ 通过。

退出码：0 = 全部覆盖用例命中且独占性符合预期；1 = 有偏差；2 = 输入/宿主错误。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES_PATH = HERE / "cases.json"
CHECK_REL = Path(".atlas") / "scripts" / "atlas_check.py"
COPY_IGNORE = ("__pycache__", ".git", "node_modules", ".pytest_cache", "experiments")
CHECK_TIMEOUT_S = 900
STATUS_ORDER = {"FAIL": 0, "WARN": 1, "ok": 2, "N/A": 3, "SKIP": 4, "ABSENT": 5}


def load_cases() -> dict:
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


MODE_ENV = ("ATLAS_TOPOLOGY_MODE", "ATLAS_SEMANTIC_MODE", "ATLAS_RECEIPT_MODE",
            "ATLAS_INCIDENT_MODE", "ATLAS_DOCS_MODE")


def _run_check(root: Path, git_dir: Path | None, index_file: Path | None,
               env_overrides: dict[str, str] | None = None) -> dict:
    env = dict(os.environ)
    if git_dir is not None:
        env["GIT_DIR"] = str(git_dir)
        env["GIT_WORK_TREE"] = str(root)
    if index_file is not None:
        env["GIT_INDEX_FILE"] = str(index_file)
    env.update(env_overrides or {})
    proc = subprocess.run(
        [sys.executable, str(CHECK_REL), "--root", ".", "--fast", "--json"],
        cwd=str(root), capture_output=True, text=True, timeout=CHECK_TIMEOUT_S, env=env,
    )
    text = proc.stdout
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        if start >= 0:
            try:
                return json.loads(text[start:])
            except json.JSONDecodeError:
                pass
    raise RuntimeError(
        f"atlas_check 输出不是 JSON（rc={proc.returncode}）："
        f"{(text or proc.stderr).strip()[:500]}"
    )


def _status_map(payload: dict) -> dict[str, str]:
    return {row["name"]: row["status"] for row in payload.get("rows") or []}


def _apply_mutations(case: dict, root: Path) -> None:
    for op in case.get("mutations") or []:
        rel = op["path"]
        path = root / rel
        kind = op["op"]
        if kind == "write":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(op["content"], encoding="utf-8")
        elif kind == "delete":
            if path.is_file():
                path.unlink()
        elif kind == "replace":
            if not path.is_file():
                raise RuntimeError(f"{case['gate']}: 目标文件不存在 {rel}")
            text = path.read_text(encoding="utf-8")
            find = op["find"]
            count = text.count(find)
            want = int(op.get("count", 1))
            if count != want:
                raise RuntimeError(
                    f"{case['gate']}: {rel} 锚点命中 {count} 次，期望 {want} 次"
                    f"（宿主基线漂移；请同步 cases.json）"
                )
            path.write_text(text.replace(find, op["replace"], want), encoding="utf-8")
        else:
            raise RuntimeError(f"{case['gate']}: 未知 mutation op {kind!r}")


def _row_changes(baseline: dict[str, str], after: dict[str, str]) -> tuple[list[str], list[str], list[str]]:
    names = sorted(set(baseline) | set(after))
    changed = [n for n in names if baseline.get(n) != after.get(n)]
    red = [n for n in changed if after.get(n) == "FAIL" and baseline.get(n) != "FAIL"]
    warn = [n for n in changed if after.get(n) == "WARN" and baseline.get(n) != "WARN"]
    return changed, red, warn


def run_corpus(host: Path, *, only: set[str] | None = None, keep: bool = False) -> dict:
    manifest = load_cases()
    if not (host / CHECK_REL).is_file():
        raise RuntimeError(f"宿主缺少 {CHECK_REL.as_posix()}：{host}")
    tmp = Path(tempfile.mkdtemp(prefix="atlas-ablation-corpus-"))
    try:
        pristine = tmp / "pristine"
        shutil.copytree(host, pristine, ignore=shutil.ignore_patterns(*COPY_IGNORE))

        git_dir = None
        index_base = None
        host_git = host / ".git"
        if host_git.is_dir():
            git_dir = tmp / "gitdir"
            shutil.copytree(host_git, git_dir)
            if (git_dir / "index").is_file():
                index_base = git_dir / "index"

        baseline_modes = {name: "shadow" for name in MODE_ENV}
        baseline_payload = _run_check(
            pristine, git_dir, index_base if index_base else None, baseline_modes)
        baseline = _status_map(baseline_payload)

        rows = []
        for case in manifest["cases"]:
            gate = case["gate"]
            if only and gate not in only and manifest.get("row_to_mechanism", {}).get(gate) not in only:
                continue
            item = {
                "gate": gate,
                "mechanism": manifest.get("row_to_mechanism", {}).get(gate, gate),
                "expect": case["expect"],
                "construction": case.get("construction", ""),
                "proves": case.get("proves", ""),
                "exclusive_expected": bool(case.get("exclusive", False)),
            }
            if case["expect"] == "UNCOVERED":
                item.update({
                    "target_status": None, "hit": None, "exclusive": None,
                    "changed": [], "red": [], "warn": [], "reason": case.get("reason", ""),
                })
                rows.append(item)
                continue

            case_root = tmp / ("case-" + gate.replace("/", "_").replace(".", "_"))
            shutil.copytree(pristine, case_root)
            _apply_mutations(case, case_root)
            case_index = tmp / (case_root.name + "-index")
            if index_base is not None:
                shutil.copy2(index_base, case_index)
                payload = _run_check(case_root, git_dir, case_index, case.get("env"))
            else:
                payload = _run_check(case_root, None, None, case.get("env"))
            after = _status_map(payload)
            changed, red, warn = _row_changes(baseline, after)
            target_status = after.get(gate)
            hit = target_status == case["expect"]
            exclusive = bool(hit and (set(red) | set(warn)) == {gate})
            item.update({
                "target_status": target_status, "hit": hit, "exclusive": exclusive,
                "changed": changed, "red": red, "warn": warn,
            })
            rows.append(item)

        return {
            "schema_version": 1,
            "baseline": baseline,
            "cases": rows,
            "summary": _summary(rows),
        }
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            print(f"[keep] {tmp}")


def _summary(rows: list[dict]) -> dict:
    covered = [r for r in rows if r["expect"] != "UNCOVERED"]
    uncovered = [r for r in rows if r["expect"] == "UNCOVERED"]
    misses = [r for r in covered if not r["hit"]]
    exclusive_misses = [
        r for r in covered if r["exclusive_expected"] and r["exclusive"] is not True
    ]
    return {
        "total": len(rows),
        "covered": len(covered),
        "uncovered": len(uncovered),
        "hit": len(covered) - len(misses),
        "miss": len(misses),
        "exclusive_expected": sum(1 for r in covered if r["exclusive_expected"]),
        "exclusive_observed": sum(1 for r in covered if r["exclusive"]),
        "misses": [r["gate"] for r in misses],
        "exclusive_misses": [r["gate"] for r in exclusive_misses],
    }


def _write_report(result: dict, out: Path, manifest: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "matrix.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    s = result["summary"]
    lines = [
        "# 消融测试报告 · 层 2（守卫语料矩阵）",
        "",
        f"> 装配摘要：`{_assembly_digest(result)}`",
        "> 语料入口：`python3 tests/ablation_corpus/run.py --host <采纳仓根>`",
        "> 口径：`--fast` 全门册；基线逐行对比；SKIP ≠ ok；未覆盖 = 未覆盖。",
        "",
        "## 结论",
        "",
        f"- 覆盖 {s['covered']} 条 / 未覆盖 {s['uncovered']} 条；命中 {s['hit']}、偏差 {s['miss']}。",
        f"- 声明独占 {s['exclusive_expected']} 条，实测独占 {s['exclusive_observed']} 条。",
        "- 本批只给守卫收益面证据，不构成本身的生产面 A/B 结论；**本批无产出面证据**（未跑层 3）。",
        "",
        "## 基线",
        "",
        "| 行 | 状态 |",
        "|---|---|",
    ]
    for name, status in sorted(result["baseline"].items(), key=lambda kv: (STATUS_ORDER.get(kv[1], 9), kv[0])):
        lines.append(f"| `{name}` | {status} |")
    lines += [
        "",
        "## 语料矩阵",
        "",
        "| 机制 | 门行 | 期望 | 实测 | 命中 | 独占 | 红集（新 FAIL） | 新 WARN | 构造 | 证明什么 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in result["cases"]:
        if r["expect"] == "UNCOVERED":
            continue
        red = "、".join(r["red"]) or "—"
        warn = "、".join(r["warn"]) or "—"
        exclusive = "是" if r["exclusive"] else ("否" if r["exclusive"] is not None else "—")
        lines.append(
            f"| `{r['mechanism']}` | `{r['gate']}` | {r['expect']} | {r['target_status']} | "
            f"{'是' if r['hit'] else '否'} | {exclusive} | {red} | {warn} | "
            f"{r['construction']} | {r['proves']} |"
        )
    lines += [
        "",
        "## 层 1 短名单回写",
        "",
    ]
    by_mech = {r["mechanism"]: r for r in result["cases"]}
    exempt = {r["mechanism"] for r in result["cases"] if r["exclusive"] is True}
    for bucket, key in (("成本面候选", "cost"), ("零触发候选", "zero_trigger")):
        lines.append(f"### {bucket}")
        lines.append("")
        lines.append("| 机制 | 守卫结论 | 处置 |")
        lines.append("|---|---|---|")
        for mech in manifest.get("layer1_shortlist", {}).get(key, []):
            r = by_mech.get(mech)
            if r is None:
                verdict, action = "未登记", "保留"
            elif mech in exempt:
                verdict, action = f"独占接住（{r['target_status']}）", "移出短名单（守卫豁免）"
            elif r["expect"] == "UNCOVERED":
                verdict, action = "未覆盖", "保留（证据缺口）"
            else:
                verdict = f"命中但非独占（red={r['red']}）"
                action = "保留（按规则非独占不豁免）"
            lines.append(f"| `{mech}` | {verdict} | {action} |")
        lines.append("")
    lines += [
        "- `validate_e2e_mocks` 与 `check_generated` 被同一坏输入双红，互为冗余候选，但都不独占；"
        "按四护栏①「另一门接住同一坏输入」只构成冗余实证，退役仍需维护者拍板，故本批不移出短名单。",
        "- 修订后短名单（仅证据缺口/非独占）：`validate_e2e_mocks`、`生成物最新`、"
        "`validate_apply_record`、`消融残留`；其余短名单机制由本批守卫语料独占接住。",
        "- 首代按四护栏③只进观察名单；本批不产出减法清单。",
        "",
        "## 守卫豁免（独占接住，移出层 1 短名单）",
        "",
    ]
    exempt = [r for r in result["cases"] if r["exclusive"] is True]
    if exempt:
        for r in exempt:
            lines.append(f"- `{r['mechanism']}`（{r['gate']}，{r['target_status']}）：独占接住。")
    else:
        lines.append("- 本批无独占接住证据；不得据此移出任何门。")
    lines += [
        "",
        "## 未覆盖（未覆盖 ≠ 通过）",
        "",
        "| 机制 | 原因 |",
        "|---|---|",
    ]
    for r in result["cases"]:
        if r["expect"] == "UNCOVERED":
            lines.append(f"| `{r['mechanism']}` | {r['reason']} |")
    lines += [
        "",
        "## 偏差",
        "",
    ]
    if not s["misses"] and not s["exclusive_misses"]:
        lines.append("- 无。所有覆盖用例命中期望判定，独占性与声明一致。")
    else:
        for name in s["misses"]:
            lines.append(f"- 未命中：`{name}`")
        for name in s["exclusive_misses"]:
            lines.append(f"- 独占性不符：`{name}`")
    lines += [
        "",
        "## 复跑",
        "",
        "```bash",
        "python3 tests/ablation_corpus/run.py --host <采纳仓根> --out <证据目录>",
        "ATLAS_CORPUS_HOST=<采纳仓根> pytest tests/test_ablation_guard_corpus.py -q",
        "```",
        "",
        "## 说明",
        "",
        "- 语料 = `tests/ablation_corpus/cases.json` 的 mutation 清单，随源包版本管理；宿主只提供基线资产。",
        "- 锚点命中次数不符会直接报错（宿主基线漂移可见），不会静默 no-op。",
        "- `validate_apply_record` / `validate_incident` / `消融残留` / `E2E 真跑` / "
        "`对齐测试` / `证据列` 未覆盖，原因见上表；不得写成「无价值」。",
    ]
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _assembly_digest(result: dict) -> str:
    base = result.get("assembly_digest")
    return base or "unknown"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", help="采纳仓工作树根（playground），只作运行宿主")
    ap.add_argument("--out", help="证据目录（写 matrix.json / report.md）")
    ap.add_argument("--only", action="append", default=[], help="只跑指定机制/门行，可重复")
    ap.add_argument("--list", action="store_true", help="列出语料与期望后退出")
    ap.add_argument("--json", action="store_true", help="stdout 输出 JSON")
    ap.add_argument("--keep", action="store_true", help="保留临时隔离副本")
    args = ap.parse_args(argv)

    manifest = load_cases()
    if args.list:
        for case in manifest["cases"]:
            mech = manifest.get("row_to_mechanism", {}).get(case["gate"], case["gate"])
            print(f"{mech:<34} {case['gate']:<28} {case['expect']}")
        return 0
    if not args.host:
        ap.error("--host 必填")

    host = Path(args.host).resolve()
    only = set(args.only) or None
    try:
        result = run_corpus(host, only=only, keep=args.keep)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    version = host / ".atlas" / "VERSION"
    result["assembly_digest"] = (
        version.read_text(encoding="utf-8").splitlines()[0].strip()
        if version.is_file() else "unknown")

    if args.out:
        _write_report(result, Path(args.out), manifest)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        s = result["summary"]
        print(f"baseline rows: {len(result['baseline'])}")
        for r in result["cases"]:
            if r["expect"] == "UNCOVERED":
                print(f"  SKIP  {r['mechanism']:<32} UNCOVERED  {r['reason'][:60]}")
            else:
                flag = "ok  " if r["hit"] else "MISS"
                excl = "exclusive" if r["exclusive"] else "not-exclusive"
                print(f"  {flag}  {r['mechanism']:<32} {r['expect']:<4} -> "
                      f"{r['target_status']:<5} {excl}  red={r['red']} warn={r['warn']}")
        print(f"summary: covered={s['covered']} hit={s['hit']} miss={s['miss']} "
              f"exclusive={s['exclusive_observed']}/{s['exclusive_expected']} "
              f"uncovered={s['uncovered']}")
    return 0 if not result["summary"]["misses"] and not result["summary"]["exclusive_misses"] else 1


if __name__ == "__main__":
    sys.exit(main())
