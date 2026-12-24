#!/usr/bin/env python3
"""联动税一键同步：把源仓「改一处要连带对齐」的机械项一条命令做完（幂等；源仓自用）。

维护者 2026-12-24 拍板「把联动税做成一个命令」。覆盖四类机械对齐：

1. 平台夹具：`tests/fixtures/platform_collected/<4 轨>.json` 的 `nodes` 按实时
   `pytest --collect-only` 整体重录 + `tests/platform_skips.json` 四轨
   `baselines.collected` 同步（与 `check_live_collect` / CI 同口径，先单源）。
2. 派生数字占位：`shared/gates.md` / `DESIGN.md` / `docs/map/*.md` 的
   `〔数:key=value〕` 按 `scripts/ledger_snapshot.derive` 唯一源重写。
3. 地图行锚：`tests/test_map_anchors.py::fix_drifts`（symbol_drift 就地重写新行号）。
4. 地图行数/计数声明：`tests/test_map_anchors.py::fix_linecounts`（md 的
   `path`(N 行) / 表格 `| path | N |`、html 文件条目「N 行」与「出厂测试 ×N」等计数串）。

用法（collect 依赖 pytest，须用带 pytest 的解释器）：
  uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py
  … --check   # 只报告漂移、不写盘；有漂移 exit 1
退出码：0 干净 / 已同步；1 仅 --check 有漂移；2 前置失败（不可收集 / 夹具缺件）。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENVS = ("macos", "ubuntu-posix", "windows-git-bash", "windows-native")


def _load(module_path: Path, name: str):
    """按文件路径载入仓内助手模块（scripts 无 __init__.py；tests 非包）。"""
    spec = importlib.util.spec_from_file_location(name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法载入 {module_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ledger(root: Path):
    scripts = root / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from ledger_snapshot import derive, rewrite  # noqa: PLC0415
    return derive, rewrite


def _pytest_dispatch(root: Path):
    scripts = root / ".github" / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import pytest_dispatch  # noqa: PLC0415
    return pytest_dispatch


def _map_anchors(root: Path):
    return _load(root / "tests" / "test_map_anchors.py", "_atlas_sync_map_anchors")


def _write(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# ── 1. 平台夹具 ──────────────────────────────────────────────────────────────

def plan_platform_fixtures(root: Path, live_nodes: list[str]
                           ) -> tuple[list[str], list[tuple[Path, str]]]:
    """计算 4 轨 platform_collected `nodes` 与 baselines.collected 的待改项。"""
    reports: list[str] = []
    writes: list[tuple[Path, str]] = []
    col_dir = root / "tests" / "fixtures" / "platform_collected"
    for env in ENVS:
        path = col_dir / f"{env}.json"
        if not path.is_file():
            raise FileNotFoundError(f"缺平台夹具：{path.relative_to(root).as_posix()}")
        data = json.loads(path.read_text(encoding="utf-8"))
        old = data.get("nodes") or []
        if old == live_nodes:
            continue
        data["nodes"] = live_nodes
        writes.append((path, json.dumps(data, ensure_ascii=False, indent=2) + "\n"))
        reports.append(f"  - {path.relative_to(root).as_posix()}: nodes {len(old)} → {len(live_nodes)}")
    sp = root / "tests" / "platform_skips.json"
    if not sp.is_file():
        raise FileNotFoundError("缺 tests/platform_skips.json")
    skips = json.loads(sp.read_text(encoding="utf-8"))
    changed = False
    for env, info in (skips.get("baselines") or {}).items():
        if isinstance(info, dict) and info.get("collected") != len(live_nodes):
            reports.append(
                f"  - tests/platform_skips.json: baselines.{env}.collected "
                f"{info.get('collected')} → {len(live_nodes)}")
            info["collected"] = len(live_nodes)
            changed = True
    if changed:
        writes.append((sp, json.dumps(skips, ensure_ascii=False, indent=2) + "\n"))
    return reports, writes


# ── 2. 派生数字占位 ──────────────────────────────────────────────────────────

def plan_ledger_tokens(root: Path) -> tuple[list[str], list[tuple[Path, str]]]:
    """计算 `〔数:key=value〕` 占位的待改项（gates.md / DESIGN.md / docs/map/*.md）。"""
    derive, rewrite = _ledger(root)
    facts = derive(root)
    targets = [root / "shared" / "gates.md", root / "DESIGN.md",
               *sorted((root / "docs" / "map").glob("*.md"))]
    reports: list[str] = []
    writes: list[tuple[Path, str]] = []
    for path in targets:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        try:
            new_text, drifts = rewrite(text, facts)
        except Exception as exc:  # noqa: BLE001 —— 未知键/坏占位响亮失败，不静默跳过
            reports.append(f"  - {path.relative_to(root).as_posix()}: 占位不可对账（{exc}）")
            continue
        if not drifts:
            continue
        writes.append((path, new_text))
        detail = "；".join(f"〔数:{key}〕{old}→{new}" for key, old, new in drifts)
        reports.append(f"  - {path.relative_to(root).as_posix()}: {detail}")
    return reports, writes


# ── 3/4. 地图行锚 + 行数/计数声明 ───────────────────────────────────────────

def plan_map_anchors(root: Path, *, check_only: bool) -> tuple[list[str], list[dict]]:
    """map 符号行锚 / 行数声明 / 计数串 / 数字快照的漂移与修复。返回 (报告行, 当前 issues)。"""
    mod = _map_anchors(root)
    reports: list[str] = []
    if not check_only:
        n_sym = mod.fix_drifts(root)
        n_cnt = mod.fix_linecounts(root)
        if n_sym:
            reports.append(f"  - 地图符号行锚：改写 {n_sym} 处")
        if n_cnt:
            reports.append(f"  - 地图行数/计数声明：改写 {n_cnt} 处")
    issues = mod.collect_docs(root) + mod.check_snapshot(root) + mod.check_freshness(root)
    for v in issues:
        reports.append(f"  - [{v['code']}] {v['where']} {v['msg']}")
    return reports, issues


def main(argv: list[str] | None = None, *, root: Path | None = None) -> int:
    doc = (__doc__ or "").strip().splitlines()[0] if __doc__ else ""
    ap = argparse.ArgumentParser(description=doc)
    ap.add_argument("--check", action="store_true", help="只报告漂移、不写盘（有漂移 exit 1）")
    args = ap.parse_args(argv)
    root = Path(root or ROOT).resolve()

    try:
        pd = _pytest_dispatch(root)
        live = pd.count_collected(["tests/"], root)
    except Exception as exc:  # noqa: BLE001 —— 前置失败响亮
        print(f"FAIL：无法收集实时测试节点（带 pytest 的解释器？/ 收集错误）：{exc}")
        return 2
    if not live:
        print("FAIL：实时 collected 为空（不静默 0）")
        return 2

    try:
        fx_reports, fx_writes = plan_platform_fixtures(root, live)
        tk_reports, tk_writes = plan_ledger_tokens(root)
    except Exception as exc:  # noqa: BLE001 —— 缺件/派生失败响亮
        print(f"FAIL：前置失败（{exc}）")
        return 2

    print(f"联动税同步 @ {root.name}（实时 collected {len(live)} 节点）")
    if args.check:
        anchor_reports, issues = plan_map_anchors(root, check_only=True)
        for title, rows in (("平台夹具", fx_reports), ("数字占位", tk_reports),
                            ("地图锚/声明", anchor_reports)):
            if rows:
                print(f"[{title}]")
                print("\n".join(rows))
        drifted = bool(fx_writes or tk_writes or issues)
        print("检查结果：" + ("有漂移（--check 不写盘）" if drifted else "全绿"))
        return 1 if drifted else 0

    for path, text in fx_writes + tk_writes:
        _write(path, text)
    anchor_reports, issues = plan_map_anchors(root, check_only=False)
    for title, rows in (("平台夹具", fx_reports), ("数字占位", tk_reports),
                        ("地图锚/声明", anchor_reports)):
        if rows:
            print(f"[{title}]")
            print("\n".join(rows))
    if not (fx_writes or tk_writes or anchor_reports):
        print("无需改动（全绿）")
        return 0
    if issues:
        print(f"提醒：地图锚仍有 {len(issues)} 条无法自动改写（§ 锚等，按提示手工对位）")
        return 0
    print("同步完成；建议复跑：pytest tests/test_platform_skips.py tests/test_map_anchors.py "
          "tests/test_canonical_consistency.py -q")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
