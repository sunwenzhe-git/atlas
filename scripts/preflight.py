#!/usr/bin/env python3
"""批次预检：按「本批改了哪些文件」挑测试，只跑命中的那些。

问题定义（2026-11-17 设计缺陷审计 F1 / 账本设计案步 5）：D100 把提交时的门交给
「CI + 全量纪律」，但 CI 只跑 2 个测试文件，本地也没有任何按批入口 —— 改动到发版
之间没有机器反馈。本器补这个入口；判据不新写，命中即跑既有 `tests/`，保持单源。

输入：本批改动文件（缺省 = `origin/main...HEAD` + 工作树 + 未跟踪；可 `--base` / `--files`）
输出：每个改动文件命中了哪些测试；跑不到测试的显式列「无覆盖」；实际运行结果。

映射规则（过近似：宁可多跑，不可漏跑）：
  1. `tests/test_*.py` 改动 ⇒ 跑它自己；
  2. 账本/契约正文（`DESIGN.md`、`shared/**`、`docs/map/**`）⇒ 账本窄集；
  3. 装配面（`install.py` / `install.sh` / `package.json` / `bin/` / `.github/`）⇒ 装配窄集；
  4. 其余按「测试文本里是否出现该文件的路径 / 文件名 / 模块名」反查。

已知盲区（不静默：命中为空时一定打印「无覆盖」）：
  * 测试用动态拼出的模块名、或只经夹具间接覆盖的行为，反查不到；
  * `.github/` 下的 YAML 没有测试，只能映射到装配窄集（CI 行为本身无覆盖）；
  * 过近似会让「改内核 ⇒ 跑很多测试」，这是刻意的取舍，不是缺陷。

退出码：0 全部通过（允许存在无覆盖，但会显式列出）；1 有用例失败；2 输入/环境错误。
带 `--require-tests` 时「没有可运行的测试（全部无覆盖）」按无法界定记 2（release 发版闸
用；CI push/PR 入口不带此旗标，保持 0）。
"""
from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
TESTS_GLOB = "test_*.py"

# 窄集：正文改动的固定落点（只列真实存在的文件；缺失的跳过并在输出里说明）
LEDGER_TESTS = (
    "tests/test_canonical_consistency.py",
    "tests/test_map_anchors.py",
    "tests/test_ledger_snapshot.py",
    "tests/test_gate_registry.py",
    "tests/test_orchestrator_rehearsal.py",
    "tests/test_sync_artifacts.py",
)
# 联动税（2026-12-30 月复盘 C1）：改测试 / 平台夹具 / 账本 / 判据面时，把
# `tests/test_sync_artifacts.py` 并进命中集。它跑 `sync_artifacts --check`（只读），
# 漂移时由普通 pytest 用例报红，不再靠人记得在提交前手动跑对齐命令。
SYNC_ARTIFACTS_TEST = "tests/test_sync_artifacts.py"
ASSEMBLY_TESTS = (
    "tests/test_assembly_surface.py",
    "tests/test_cli_commands.py",
    "tests/test_project_wiring.py",
    "tests/test_orchestrator_rehearsal.py",
    "tests/test_release_gate.py",
    "tests/test_pytest_dispatch.py",
    "tests/test_platform_skips.py",
    "tests/test_cross_platform_smoke.py",
)

EXPLICIT_TEST_MAPPINGS: dict[str, tuple[str, ...]] = {
    "tests/ci_smoke.list": ("tests/test_pytest_dispatch.py",),
    "tests/platform_skips.json": ("tests/test_platform_skips.py", "tests/test_pytest_dispatch.py",
                                  SYNC_ARTIFACTS_TEST),
    "tests/fixtures/fake_review_cli.py": ("tests/test_cross_platform_smoke.py",),
}
EXPLICIT_PREFIX_MAPPINGS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tests/fixtures/platform_collected/", ("tests/test_platform_skips.py", SYNC_ARTIFACTS_TEST)),
    ("tests/fixtures/cross_platform_core/", ("tests/test_cross_platform_smoke.py",)),
)

LEDGER_FILES = {"DESIGN.md", "scripts/atlas_check.py"}
LEDGER_PREFIXES = ("shared/", "docs/map/", "validators/")
# 2026-11-21 复盘 R4/C4/B2：`scripts/atlas_check.py`（校验器数源）与 `validators/`
# （校验器文件数源）是派生键的**源**——改源必改派生值，却不触发账本测试，导致
# 「12 器 vs 13」存活多日（B2）与行数锚发版前 1 分钟才复位（C4）。显式入映射，
# 不再依赖回退的文件名字面量反查。
ASSEMBLY_FILES = {"install.py", "install.sh", "package.json"}
ASSEMBLY_PREFIXES = ("bin/", ".github/")


class PreflightError(RuntimeError):
    """输入/环境错误 —— 不许静默退回「跑全量」或「什么都不跑」。"""


def _git(root: Path, *args: str) -> list[str]:
    r = subprocess.run(["git", "-C", str(root), *args],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise PreflightError(
            f"git {' '.join(args)} 失败：{(r.stderr or r.stdout).strip()}\n"
            "提示：确认 --base 是有效 ref（缺省 origin/main），或显式传 --files")
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def changed_files(root: Path, base: str) -> list[str]:
    """本批改动 = base...HEAD（提交）+ HEAD 工作树（暂存/未暂存）+ 未跟踪。"""
    out: set[str] = set()
    if base:
        out.update(_git(root, "diff", "--name-only", f"{base}...HEAD"))
    out.update(_git(root, "diff", "--name-only", "HEAD"))
    out.update(_git(root, "ls-files", "--others", "--exclude-standard"))
    return sorted(out)


def _tokens(rel: str, *, include_stem: bool = True) -> set[str]:
    """反查用的字面量：整条相对路径、文件名，以及够长的模块名（可按需不含 stem）。"""
    p = Path(rel)
    toks = {rel, p.name}
    if include_stem and p.suffix == ".py" and len(p.stem) >= 3:
        toks.add(p.stem)
    return toks


def _existing(root: Path, rels: tuple[str, ...]) -> list[str]:
    return [r for r in rels if (root / r).is_file()]


def select(root: Path, changed: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """返回 (每个改动文件的命中测试, 无覆盖文件)。

    纯映射，不跑测试：便于测试与 `--list` 复用。
    """
    test_texts = {
        str(p.relative_to(root)).replace("\\", "/"): p.read_text(encoding="utf-8")
        for p in sorted((root / "tests").glob(TESTS_GLOB))
    }
    mapping: dict[str, list[str]] = {}
    uncovered: list[str] = []

    for rel in changed:
        hits: list[str] = []
        if (rel.startswith("tests/") and rel.endswith(".py")
                and Path(rel).name.startswith("test_")
                and (root / rel).is_file()):
            hits = [rel]
            if rel != SYNC_ARTIFACTS_TEST and (root / SYNC_ARTIFACTS_TEST).is_file():
                hits.append(SYNC_ARTIFACTS_TEST)
        elif rel in EXPLICIT_TEST_MAPPINGS:
            hits = _existing(root, EXPLICIT_TEST_MAPPINGS[rel])
        elif any(rel.startswith(pref) for pref, _ in EXPLICIT_PREFIX_MAPPINGS):
            mapped = [t for pref, ts in EXPLICIT_PREFIX_MAPPINGS if rel.startswith(pref) for t in ts]
            hits = _existing(root, tuple(mapped))
        elif rel == "tests/_platform.py":
            base_hits = _existing(root, ("tests/test_platform_skips.py",))
            rev_hits = [name for name, text in test_texts.items() if "_platform" in text]
            hits = sorted(set(base_hits) | set(rev_hits))
        elif rel in LEDGER_FILES or rel.startswith(LEDGER_PREFIXES):
            hits = _existing(root, LEDGER_TESTS)
            # 复盘 R4 + M329：validators 的专测常只以路径或 `validators.<stem>`
            # 点号导入出现；窄集之外并入这两类反查（不加裸 stem，防泛命中）。
            if rel.startswith("validators/"):
                toks = _tokens(rel, include_stem=False)
                if Path(rel).suffix == ".py":
                    toks.add(f"validators.{Path(rel).stem}")
                    toks.add(f"validators import {Path(rel).stem}")
                hits = sorted(set(hits) | {
                    name for name, text in test_texts.items()
                    if any(tok in text for tok in toks)
                })
            elif rel == "scripts/atlas_check.py":
                hits = sorted(set(hits) | set(_existing(root, ("tests/test_atlas_check.py",))))
        elif rel in ASSEMBLY_FILES or rel.startswith(ASSEMBLY_PREFIXES):
            hits = _existing(root, ASSEMBLY_TESTS)

        if not hits:
            toks = _tokens(rel)
            hits = [name for name, text in test_texts.items()
                    if any(tok in text for tok in toks)]

        if hits:
            mapping[rel] = sorted(set(hits))
        else:
            uncovered.append(rel)

    return mapping, uncovered


T3_HINT_FILES = {"scripts/atlas_check.py"}
T3_HINT_PREFIXES = ("validators/",)


def _t3_hint(changed: list[str]) -> str | None:
    """判据面改动 ⇒ 一行非阻断 T3 兼容提示（`RFC-20261204-02` §6）。"""
    hits = [rel for rel in changed
            if rel in T3_HINT_FILES or rel.startswith(T3_HINT_PREFIXES)]
    if not hits:
        return None
    return ("[T3] 本批触及判据面（" + ", ".join(hits)
            + "）：请核对上一发布版资产兼容；不阻断。")


def _print_plan(root: Path, changed: list[str], mapping: dict[str, list[str]],
                uncovered: list[str], selected: list[str]) -> None:
    print(f"批次改动：{len(changed)} 个文件")
    for rel in changed:
        if rel in mapping:
            print(f"  {rel} → {', '.join(mapping[rel])}")
        else:
            print(f"  {rel} → 无覆盖")
    missing = [t for t in (*LEDGER_TESTS, *ASSEMBLY_TESTS)
               if not (root / t).is_file() and t not in selected]
    if missing:
        print(f"  窄集缺件（跳过）：{', '.join(missing)}")
    print(f"将运行 {len(selected)} 个测试文件：{', '.join(selected) or '（无）'}")
    if uncovered:
        print(f"[无覆盖] {len(uncovered)} 个改动文件没有可映射的测试："
              f"{', '.join(uncovered)}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="批次预检：按本批改动文件挑测试（判据单源 = tests/）")
    ap.add_argument("--base", default="origin/main",
                    help="批次基线（缺省 origin/main；传空串表示只看工作树）")
    ap.add_argument("--files", nargs="*", default=None,
                    help="显式指定改动文件（相对仓根），跳过 git 解析")
    ap.add_argument("--root", default=str(PKG_ROOT), help="仓库根")
    ap.add_argument("--list", action="store_true", help="只打印映射，不跑测试")
    ap.add_argument("--require-tests", action="store_true",
                    help="没有可运行的测试（全部无覆盖）⇒ exit 2（release 发版闸用；"
                         "CI 入口不带此旗标，保持 0）")
    ap.add_argument("--serial", action="store_true",
                    help="强制单进程运行 pytest（跳过 tests/run_parallel.py 并行分流；与 --jobs 同传时忽略 --jobs）")
    ap.add_argument("--jobs", type=int, default=None,
                    help="并行执行 worker 数（透传给 tests/run_parallel.py --workers；须 >= 1）")
    args = ap.parse_args(argv)

    if args.jobs is not None and args.jobs < 1:
        print("ERROR：--jobs 必须 >= 1")
        return 2

    root = Path(args.root).resolve()
    if not (root / "tests").is_dir():
        print(f"ERROR：{root} 下没有 tests/ —— 不是包根，拒绝猜测")
        return 2

    try:
        changed = (sorted(set(args.files)) if args.files is not None
                   else changed_files(root, args.base))
    except PreflightError as exc:
        print(f"ERROR：{exc}")
        return 2

    if not changed:
        print(f"ERROR：批次为空（--base {args.base or '∅'} 与工作树都没有改动）——"
              "请显式传 --base 或 --files；本器不静默退回 HEAD~1")
        return 2

    mapping, uncovered = select(root, changed)
    selected = sorted({t for hits in mapping.values() for t in hits})
    _print_plan(root, changed, mapping, uncovered, selected)
    hint = _t3_hint(changed)
    if hint:
        print(hint)

    if args.list:
        return 0
    if not selected:
        if args.require_tests:
            print("结果：没有可运行的测试（全部无覆盖）——未验证，按无法界定处理（exit 2）")
            return 2
        print("结果：没有可运行的测试（全部无覆盖）——未验证，不要当成通过")
        return 0

    runner = root / "tests" / "run_parallel.py"
    use_parallel = (
        not args.serial
        and len(selected) >= 4
        and os.environ.get("ATLAS_RUN_PARALLEL_ACTIVE") != "1"
        and runner.is_file()
    )
    if use_parallel:
        parallel_args = ["--workers", str(args.jobs)] if args.jobs is not None else []
        cmd = [sys.executable, str(runner), "--root", str(root), *parallel_args, *selected]
    else:
        cmd = [sys.executable, "-m", "pytest", *selected, "-q"]
    print("运行：" + " ".join(shlex.quote(c) for c in cmd))
    rc = subprocess.run(cmd, cwd=root).returncode
    if use_parallel and rc == 2:
        print("结果：ERROR（run_parallel exit 2）")
        return 2
    if rc != 0:
        tool = "run_parallel" if use_parallel else "pytest"
        print(f"结果：FAIL（{tool} exit {rc}）")
        return 1
    print(f"结果：PASS（{len(selected)} 个测试文件）")
    if uncovered:
        print(f"[无覆盖] {len(uncovered)} 个改动文件未经验证：{', '.join(uncovered)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
