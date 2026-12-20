#!/usr/bin/env python3
"""编排器常驻演练（`RFC-20261204-02`）。

在最小采纳仓上跑**非 fast** 的 `atlas_check`，补上「编排器在真实装配态被持续演练」
的常驻面（F7 残留）。不依赖 Playwright / 浏览器：fixture 的 `app_base_url` 不可达，
E2E 门按既有语义 SKIP（未就绪 ≠ 通过）。

断言：
1. 退出码 0；
2. 具名校验器非 SKIP（白名单 = P0 实测钉死的 5 门；`validate_facts` 必须 ok）；
3. `E2E 真跑` 行必须出现，且只能是 ok 或带已知原因的 SKIP —— 整行缺失即失败；
4. 打印 SKIP 计数：跳过不等于通过。

变异钉 **M290**（编号属本文件）：删 `home-facts.md` 的「五、验收标准」整节 ⇒
`validate_facts` 必红。正控 = `test_full_chain_green_on_minimal_adopter`，
负控 = `test_mutation_removing_acceptance_section_turns_prd_red`。

前置：只在源包态运行（有 `install.sh`）；装配副本态如实 skip，不假装通过。
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from _platform import VALID_ENV_LABELS, platform_skip

PKG_ROOT = Path(__file__).resolve().parents[1]
ASSETS = PKG_ROOT / "tests" / "fixtures" / "verify_playground"
INSTALL = PKG_ROOT / "install.py"

pytestmark = platform_skip(
    expected_on=VALID_ENV_LABELS,
    kind="runtime_guard",
    reason="装配副本态（无 install.py）= 采纳仓内，编排器演练只在源包态运行",
    condition=not INSTALL.is_file(),
)

# P0 实测（2026-12-04）：这五门在最小采纳仓上真实执行。
GREEN_WHITELIST = {
    "validate_facts": {"ok"},
    "validate_bug_ledger": {"ok", "WARN"},
    "validate_stack_profile": {"ok", "WARN"},
    "validate_e2e_index": {"ok", "WARN"},
    "validate_testids": {"ok", "WARN"},
}
E2E_SKIP_REASONS = ("env_not_ready", "not_declared", "gate_off", "not_generated", "ENV_ISSUE")

_ROW_RE = re.compile(r"^\s{2}(ok|FAIL|WARN|SKIP|N/A)\s+(.+?)\s{2,}(.*)$")


def _rows(out: str) -> dict[str, tuple[str, str]]:
    rows: dict[str, tuple[str, str]] = {}
    for line in out.splitlines():
        m = _ROW_RE.match(line)
        if m:
            rows[m.group(2).strip()] = (m.group(1), m.group(3).strip())
    return rows


def _build(tmp: Path) -> Path:
    root = tmp / "fx"
    shutil.copytree(ASSETS, root)
    tpl = root / "product" / "stack-profile.yaml.tpl"
    (root / "product" / "stack-profile.yaml").write_text(
        tpl.read_text(encoding="utf-8").replace("{PORT}", "65500"), encoding="utf-8")
    r = subprocess.run(
        [sys.executable, str(INSTALL), "--target", str(root), "--force",
         "--no-skill", "--no-wiring"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert r.returncode == 0, r.stderr[-800:]
    # 先重生成，保证装配态产物与用例一致（与既有 playground 同一手法）。
    g = subprocess.run(
        [sys.executable, str(root / ".atlas" / "scripts" / "gen_e2e_scripts.py"),
         "--root", str(root), "--apply"],
        capture_output=True, text=True, timeout=300)
    assert g.returncode == 0, g.stderr[-800:]
    return root


def _check(root: Path) -> tuple[int, str]:
    r = subprocess.run(
        [sys.executable, str(root / ".atlas" / "scripts" / "atlas_check.py"),
         "--root", str(root)],
        capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def test_full_chain_green_on_minimal_adopter() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = _build(Path(td))
        rc, out = _check(root)
        rows = _rows(out)

        assert rc == 0, out[-2000:]

        missing = [name for name in GREEN_WHITELIST if name not in rows]
        assert not missing, f"白名单门整行缺失：{missing}\n{out[-2000:]}"

        bad = {name: rows[name][0] for name in GREEN_WHITELIST
               if rows[name][0] not in GREEN_WHITELIST[name]}
        assert not bad, f"白名单门状态不符：{bad}\n{out[-2000:]}"

        e2e = rows.get("E2E 真跑")
        assert e2e is not None, f"`E2E 真跑` 行缺失（跳过不得静默）\n{out[-2000:]}"
        status, detail = e2e
        if status == "SKIP":
            assert any(k in detail for k in E2E_SKIP_REASONS), \
                f"E2E SKIP 原因不可识别：{detail}"
        else:
            assert status == "ok", f"E2E 真跑非 ok/SKIP：{status} {detail}"

        skip_n = sum(1 for s, _ in rows.values() if s == "SKIP")
        print(f"[rehearsal] 总行数={len(rows)} SKIP={skip_n}")


def test_mutation_removing_acceptance_section_turns_prd_red() -> None:
    """M290：删「五、验收标准」整节 ⇒ validate_facts 必红（负控）。"""
    with tempfile.TemporaryDirectory() as td:
        root = _build(Path(td))
        prd = root / "product" / "facts" / "home-facts.md"
        text = prd.read_text(encoding="utf-8")
        cut = text.find("## 五、验收标准")
        assert cut > 0, "fixture 结构变了：未找到「五、验收标准」节"
        prd.write_text(text[:cut], encoding="utf-8")

        rc, out = _check(root)
        rows = _rows(out)
        assert rc != 0, f"删必填节后仍然全绿（演练面没咬住）\n{out[-2000:]}"
        assert rows.get("validate_facts", ("", ""))[0] == "FAIL", \
            f"validate_facts 未报红\n{out[-2000:]}"
