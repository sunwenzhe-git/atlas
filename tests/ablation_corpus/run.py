#!/usr/bin/env python3
"""atlas-ablate 层 2 守卫语料固定回归入口（源包内）。

把「每个门只被自己的坏输入打红」做成可重复执行的固定测试集：fixture 不是临时脚本，
而是 `tests/ablation_corpus/cases.json` 里受版本管理的 mutation 清单；宿主（采纳仓
工作树，或 `host=source` 用例的 atlas 源仓自身）只提供基线资产，不承载语料。

用法：
    python3 tests/ablation_corpus/run.py --host <采纳仓根> [--out <证据目录>]
    python3 tests/ablation_corpus/run.py --host <采纳仓根> --only validate_task_card
    python3 tests/ablation_corpus/run.py --list

判定口径：
  * 基线先跑一轮（--fast 全门册），fixture 后逐门对比行状态。
  * `expect=FAIL`：目标行必须从非 FAIL 变为 FAIL；`expect=WARN`：必须从非 WARN 变为 WARN。
  * **正交前提**：P 臂只允许目标行状态变化；否则判 `incomparable`（非正交语料，不得豁免）。
  * **摘除臂**：在已摘除目标机制的隔离副本上投放同一坏输入，看其他门是否接住。
  * 判定五值：`guard_needed` / `redundant` / `no_hit` / `uncovered` / `incomparable`。
    `redundant` 需三重证据：P 红 → 摘目标后 M 红 → 再摘 M 后无门再红且坏输入仍物化。
  * `expect=UNCOVERED`：不投放，报告里写明原因；未覆盖 ≠ 通过。

退出码：0 = 无未命中；1 = 有未命中；2 = 输入/宿主错误。非正交/不可判只作诊断，不置红。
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
TARGET_CHECK_REL = Path(".atlas") / "scripts" / "atlas_check.py"
SOURCE_CHECK_REL = Path("scripts") / "atlas_check.py"
COPY_IGNORE = ("__pycache__", ".git", "node_modules", ".pytest_cache", "experiments")
CHECK_TIMEOUT_S = 900
STATUS_ORDER = {"FAIL": 0, "WARN": 1, "ok": 2, "N/A": 3, "SKIP": 4, "ABSENT": 5}


def load_cases() -> dict:
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


MODE_ENV = ("ATLAS_TOPOLOGY_MODE", "ATLAS_SEMANTIC_MODE", "ATLAS_RECEIPT_MODE",
            "ATLAS_INCIDENT_MODE", "ATLAS_DOCS_MODE")


def _host_mode(host: Path) -> str:
    """源仓（有登记表 + install.py）与采纳仓（装配态）共用一份语料，按宿主动机分流。"""
    if ((host / "docs" / "governance" / "repo-surface.json").is_file()
            and (host / "install.py").is_file()):
        return "source"
    return "target"


def _run_check(root: Path, check_rel: Path, git_dir: Path | None, index_file: Path | None,
               env_overrides: dict[str, str] | None = None) -> dict:
    env = dict(os.environ)
    if git_dir is not None:
        env["GIT_DIR"] = str(git_dir)
        env["GIT_WORK_TREE"] = str(root)
    if index_file is not None:
        env["GIT_INDEX_FILE"] = str(index_file)
    env.update(env_overrides or {})
    proc = subprocess.run(
        [sys.executable, str(check_rel), "--root", ".", "--fast", "--json"],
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
        elif kind == "replace_line":
            if not path.is_file():
                raise RuntimeError(f"{case['gate']}: 目标文件不存在 {rel}")
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
            index = int(op.get("line", 1)) - 1
            if index < 0 or index >= len(lines):
                raise RuntimeError(
                    f"{case['gate']}: {rel} 行号越界（{index + 1} / {len(lines)}）"
                    f"（宿主基线漂移；请同步 cases.json）"
                )
            newline = "\n" if lines[index].endswith("\n") else ""
            lines[index] = op["replace"] + newline
            path.write_text("".join(lines), encoding="utf-8")
        else:
            raise RuntimeError(f"{case['gate']}: 未知 mutation op {kind!r}")


def _row_changes(baseline: dict[str, str], after: dict[str, str]) -> tuple[list[str], list[str], list[str]]:
    names = sorted(set(baseline) | set(after))
    changed = [n for n in names if baseline.get(n) != after.get(n)]
    red = [n for n in changed if after.get(n) == "FAIL" and baseline.get(n) != "FAIL"]
    warn = [n for n in changed if after.get(n) == "WARN" and baseline.get(n) != "WARN"]
    return changed, red, warn


def _load_ablate_all():
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import ablate_all  # noqa: PLC0415 —— 只在跑 R 臂时加载

    return ablate_all


def _post_state_ok(case: dict, root: Path) -> bool:
    """坏输入是否仍物化在副本里（replace/write/delete 的落点复核）。"""
    for op in case.get("mutations") or []:
        path = root / op["path"]
        kind = op["op"]
        if kind == "delete":
            if path.exists():
                return False
        elif kind == "write":
            if not path.is_file() or path.read_text(encoding="utf-8") != op["content"]:
                return False
        elif kind == "replace":
            if not path.is_file() or op["replace"] not in path.read_text(encoding="utf-8"):
                return False
        elif kind == "replace_line":
            if not path.is_file():
                return False
            lines = path.read_text(encoding="utf-8").splitlines()
            index = int(op.get("line", 1)) - 1
            if index < 0 or index >= len(lines) or lines[index] != op["replace"]:
                return False
    return True


def _classify(*, hit: bool, changed: list[str], gate: str,
              r1_other: list[str] | None, triple: str) -> tuple[str, str]:
    if not hit:
        return "no_hit", "P 臂未命中期望状态"
    if set(changed) != {gate}:
        extra = sorted(set(changed) - {gate})
        return "incomparable", "P 臂非正交：同时变动 " + ("、".join(extra) or "目标缺席")
    if r1_other is None:
        return "incomparable", "R 臂未执行（机制不可消融或运行失败）"
    if not r1_other:
        return "guard_needed", "摘除目标后无其他门接住"
    if triple == "confirmed":
        return "redundant", "摘除目标后由 " + "、".join(r1_other) + " 接住，双摘后无门再红"
    return "incomparable", {
        "not_materialized": "双摘后坏输入未物化，无法归因",
        "other_catchers": "双摘后仍有其他门接住，无法归因",
        "no_entry": "接住门不在可消融目录，无法做三重证据",
        "run_error": "R 臂运行失败",
    }.get(triple, "三重证据不足")


def _catchers(baseline: dict[str, str], after: dict[str, str],
              excluded: set[str]) -> list[str]:
    _, red, warn = _row_changes(baseline, after)
    return sorted((set(red) | set(warn)) - set(excluded))


def _triple_state(*, after2: dict[str, str], baseline: dict[str, str],
                  target_rows: set[str], other_rows: set[str], post_ok: bool) -> str:
    if not post_ok:
        return "not_materialized"
    remain = _catchers(baseline, after2, target_rows | other_rows)
    return "other_catchers" if remain else "confirmed"


def _prepared_status(pristine: Path, tmp: Path, name: str, case: dict,
                     ablate_entries: list[dict], abmod, git_dir: Path | None,
                     index_base: Path | None, check_rel: Path) -> tuple[Path, dict[str, str]]:
    root = tmp / name
    shutil.copytree(pristine, root)
    for entry in ablate_entries:
        abmod._mutate(root, entry)  # type: ignore[attr-defined]
    _apply_mutations(case, root)
    index = None
    if index_base is not None:
        index = tmp / f"{name}-index"
        shutil.copy2(index_base, index)
    return root, _status_map(_run_check(root, check_rel, git_dir, index, case.get("env")))


def run_corpus(host: Path, *, only: set[str] | None = None, keep: bool = False) -> dict:
    manifest = load_cases()
    mode = _host_mode(host)
    check_rel = SOURCE_CHECK_REL if mode == "source" else TARGET_CHECK_REL
    if not (host / check_rel).is_file():
        raise RuntimeError(f"宿主缺少 {check_rel.as_posix()}：{host}")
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
            pristine, check_rel, git_dir, index_base if index_base else None, baseline_modes)
        baseline = _status_map(baseline_payload)

        row_to_mech = manifest.get("row_to_mechanism", {})
        try:
            abmod = _load_ablate_all()
            entries = {e["id"]: e for e in abmod.build_catalog(pristine)["entries"]}
        except Exception:  # noqa: BLE001 —— 宿主/目录不可用时 R 臂如实记不可判
            abmod = None
            entries = {}

        rows = []
        for case in manifest["cases"]:
            gate = case["gate"]
            if only and gate not in only and row_to_mech.get(gate) not in only:
                continue
            mechanism = row_to_mech.get(gate, gate)
            item = {
                "gate": gate,
                "mechanism": mechanism,
                "expect": case["expect"],
                "construction": case.get("construction", ""),
                "proves": case.get("proves", ""),
            }
            if case.get("host", "target") != mode:
                print(f"  SKIP  {gate:<32} 需 {case.get('host') or 'target'} 宿主"
                      f"（本次宿主模式={mode}）")
                continue
            if case["expect"] == "UNCOVERED":
                item.update({
                    "target_status": None, "hit": None, "exclusive": None,
                    "changed": [], "red": [], "warn": [], "verdict": "uncovered",
                    "r1_other": [], "triple": "not_run", "reason": case.get("reason", ""),
                })
                rows.append(item)
                continue

            case_name = "case-" + gate.replace("/", "_").replace(".", "_")
            _, after = _prepared_status(
                pristine, tmp, case_name, case, [], None, git_dir, index_base, check_rel)
            changed, red, warn = _row_changes(baseline, after)
            target_status = after.get(gate)
            hit = target_status == case["expect"]
            orthogonal = bool(hit and set(changed) == {gate})

            r1_other: list[str] | None = None
            triple = "not_run"
            target_entry = entries.get(mechanism)
            if hit and orthogonal and target_entry is not None and abmod is not None:
                try:
                    _, after1 = _prepared_status(
                        pristine, tmp, case_name + "-r1", case, [target_entry],
                        abmod, git_dir, index_base, check_rel)
                    target_rows = set(target_entry["rows"])
                    r1_other = _catchers(baseline, after1, target_rows)
                    if r1_other:
                        other_mech = row_to_mech.get(r1_other[0], r1_other[0])
                        other_entry = entries.get(other_mech)
                        if other_entry is None or other_mech == mechanism:
                            triple = "no_entry"
                        else:
                            r2_root, after2 = _prepared_status(
                                pristine, tmp, case_name + "-r2", case,
                                [target_entry, other_entry], abmod, git_dir, index_base,
                                check_rel)
                            triple = _triple_state(
                                after2=after2, baseline=baseline,
                                target_rows=target_rows,
                                other_rows=set(other_entry["rows"]),
                                post_ok=_post_state_ok(case, r2_root))
                except Exception:  # noqa: BLE001 —— R 臂失败不掩盖 P 臂证据
                    r1_other = None
                    triple = "run_error"

            verdict, reason = _classify(
                hit=hit, changed=changed, gate=gate, r1_other=r1_other, triple=triple)
            item.update({
                "target_status": target_status, "hit": hit,
                "exclusive": orthogonal, "orthogonal": orthogonal,
                "changed": changed, "red": red, "warn": warn,
                "verdict": verdict, "r1_other": r1_other, "triple": triple,
                "reason": reason,
            })
            rows.append(item)

        return {
            "schema_version": 2,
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
    non_orthogonal = [
        r for r in covered if r["verdict"] == "incomparable" and "非正交" in r.get("reason", "")
    ]
    counts = {k: sum(1 for r in covered if r["verdict"] == k)
              for k in ("guard_needed", "redundant", "incomparable", "no_hit")}
    return {
        "total": len(rows),
        "covered": len(covered),
        "uncovered": len(uncovered),
        "hit": len(covered) - len(misses),
        "miss": len(misses),
        "misses": [r["gate"] for r in misses],
        "non_orthogonal": [r["gate"] for r in non_orthogonal],
        **counts,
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
        "> 语料入口：`python3 tests/ablation_corpus/run.py --host <采纳仓根>`"
        "（`host=source` 用例改用 `<atlas 源仓根>`）",
        "> 口径：`--fast` 全门册；基线逐行对比；SKIP ≠ ok；未覆盖 = 未覆盖；正交前提 + 摘除臂。",
        "",
        "## 结论",
        "",
        f"- 覆盖 {s['covered']} 条 / 未覆盖 {s['uncovered']} 条；命中 {s['hit']}、偏差 {s['miss']}。",
        f"- 判定：guard_needed {s['guard_needed']}、redundant {s['redundant']}、"
        f"incomparable {s['incomparable']}、no_hit {s['no_hit']}。",
        "- 本批只给守卫收益面证据；冗余候选仍需维护者拍板，不自动退役。",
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
        "| 机制 | 门行 | 期望 | 实测 | 判定 | R 臂接住 | 构造 | 证明什么 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in result["cases"]:
        if r["expect"] == "UNCOVERED":
            continue
        other = "、".join(r.get("r1_other") or []) or "—"
        lines.append(
            f"| `{r['mechanism']}` | `{r['gate']}` | {r['expect']} | {r['target_status']} | "
            f"{r['verdict']} | {other} | {r['construction']} | {r['proves']} |"
        )
    lines += [
        "",
        "## 层 1 短名单回写",
        "",
    ]
    by_mech = {r["mechanism"]: r for r in result["cases"]}

    def _label(r: dict) -> str:
        verdict = r["verdict"]
        if verdict == "guard_needed":
            return f"守卫必要（{r['target_status']}）"
        if verdict == "redundant":
            return f"冗余：{r['reason']}"
        if verdict == "incomparable":
            return f"不可判：{r['reason']}"
        if verdict == "no_hit":
            return f"语料未命中（实测 {r['target_status']}）"
        return "未覆盖"

    for bucket, key in (("成本面候选", "cost"), ("零触发候选", "zero_trigger")):
        lines.append(f"### {bucket}")
        lines.append("")
        lines.append("| 机制 | 守卫结论 | 处置 |")
        lines.append("|---|---|---|")
        for mech in manifest.get("layer1_shortlist", {}).get(key, []):
            r = by_mech.get(mech)
            if r is None:
                verdict, action = "未登记", "保留"
            elif r["verdict"] == "guard_needed":
                verdict, action = _label(r), "移出短名单（守卫豁免）"
            elif r["verdict"] == "redundant":
                verdict, action = _label(r), "保留短名单（冗余候选，退役需维护者拍板）"
            elif r["expect"] == "UNCOVERED":
                verdict, action = "未覆盖", "保留（证据缺口）"
            else:
                verdict, action = _label(r), "保留（不豁免）"
            lines.append(f"| `{mech}` | {verdict} | {action} |")
        lines.append("")
    lines += [
        "- 判定五值：`guard_needed` / `redundant` / `no_hit` / `uncovered` / `incomparable`；"
        "只有 `guard_needed` 可移出短名单。",
        "- `redundant` 需三重证据（P 红 → 摘目标后 M 红 → 双摘后无门再红）；"
        "`incomparable` 不得折算成冗余或守卫。",
        "- 退役仍由维护者拍板；本批不自动删门。",
        "",
        "## 守卫豁免（guard_needed，移出层 1 短名单）",
        "",
    ]
    exempt = [r for r in result["cases"] if r["verdict"] == "guard_needed"]
    if exempt:
        for r in exempt:
            lines.append(f"- `{r['mechanism']}`（{r['gate']}，{r['target_status']}）：摘除后无其他门接住。")
    else:
        lines.append("- 本批无 `guard_needed` 证据；不得据此移出任何门。")
    lines += [
        "",
        "## 冗余候选（redundant，留短名单供层 3 复核）",
        "",
    ]
    redundant = [r for r in result["cases"] if r["verdict"] == "redundant"]
    if redundant:
        for r in redundant:
            lines.append(f"- `{r['mechanism']}`（{r['gate']}）：{r['reason']}。")
    else:
        lines.append("- 无。")
    lines += [
        "",
        "## 不可判（incomparable，不得绕过）",
        "",
    ]
    incomparable = [r for r in result["cases"] if r["verdict"] == "incomparable"]
    if incomparable:
        for r in incomparable:
            lines.append(f"- `{r['mechanism']}`（{r['gate']}）：{r['reason']}。")
    else:
        lines.append("- 无。")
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
    if not s["misses"] and not s["non_orthogonal"]:
        lines.append("- 无。所有覆盖用例命中期望判定，且 P 臂正交。")
    else:
        for name in s["misses"]:
            lines.append(f"- 未命中：`{name}`")
        for name in s["non_orthogonal"]:
            lines.append(f"- 非正交：`{name}`（P 臂同时变动多个行，语料需拆分）")
    lines += [
        "",
        "## 复跑",
        "",
        "```bash",
        "python3 tests/ablation_corpus/run.py --host <采纳仓根> --out <证据目录>",
        "python3 tests/ablation_corpus/run.py --host <atlas 源仓根> --out <证据目录>  # 源仓专用门",
        "ATLAS_CORPUS_HOST=<采纳仓根> pytest tests/test_ablation_guard_corpus.py -q",
        "```",
        "",
        "## 说明",
        "",
        "- 语料 = `tests/ablation_corpus/cases.json` 的 mutation 清单，随源包版本管理；宿主只提供基线资产。",
        "- `host=source` 用例（源仓专用门）只在 atlas 源仓宿主运行，不在采纳仓报告里计数。",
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
                print(f"  {r['verdict']:<13} {r['mechanism']:<32} {r['expect']:<4} -> "
                      f"{r['target_status']:<5} r1={r.get('r1_other') or []}")
        print(f"summary: covered={s['covered']} hit={s['hit']} miss={s['miss']} "
              f"guard_needed={s['guard_needed']} redundant={s['redundant']} "
              f"incomparable={s['incomparable']} uncovered={s['uncovered']}")
    return 0 if not result["summary"]["misses"] else 1


if __name__ == "__main__":
    sys.exit(main())
