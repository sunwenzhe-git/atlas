#!/usr/bin/env python3
"""B 批：PRD `prd_version` / `prd_schema` 与 Assumptions 证据列谓词（RFC §1.5）。"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def load_core():
    path = PKG_ROOT / "_support" / "solution.py"
    spec = importlib.util.spec_from_file_location("_atlas_solution_prd_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = load_core()


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True,
                   capture_output=True, text=True)


def make_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    (path / "app.txt").write_text("app\n", encoding="utf-8")
    git(path, "add", "-A")
    git(path, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "init")
    return path


def stub_reader_version(monkeypatch, tmp_path: Path, version: str = "0.4.0") -> None:
    toolroot = tmp_path / "toolroot-prd-reader"
    toolroot.mkdir(exist_ok=True)
    (toolroot / "package.json").write_text(json.dumps({"version": version}),
                                           encoding="utf-8")
    monkeypatch.setattr(core, "_TOOL_PACKAGE_ROOT", toolroot)


PRD_TEMPLATE = """---
doc: prd-domain
domain: demo
domain_code: DEMO
version: 0.1.0
prd_version: 1
prd_schema: {schema}
date: "2026-11-11"
status: draft
---

# demo — 域级 PRD

## 六、Assumptions & Defaults

| {columns} |
|---|---|
| a | b | c | d |
"""

FOUR_COLUMNS = "假设内容 | 采用的默认值 | 影响面 | 何时需要澄清"
SIX_COLUMNS = FOUR_COLUMNS + " | 证据状态 | 证据指针"


def test_template_declares_prd_version_and_schema() -> None:
    """R1：0.4.0 起模板直接写 `prd_schema: 2` 且 Assumptions 表自带证据两列。

    写 1 起手会让每个新仓在 `prd_schema: 2` 立即要求下天天一条 WARN（评审第 4 条）。
    """
    text = (PKG_ROOT / "templates" / "facts" / "domain.md").read_text(encoding="utf-8")
    fm = core._front_matter_of(text)
    assert fm["prd_version"] == "1"
    assert fm["prd_schema"] == "2"
    header = core._assumption_table_header(text)
    assert header is not None
    for col in core.EVIDENCE_COLUMNS:
        assert col in header, header


def test_prd_schema_2_requires_evidence_columns_immediately() -> None:
    """E-08：`prd_schema: 2` 缺两列 ⇒ 立即 FAIL `evidence_columns_missing`。"""
    text = PRD_TEMPLATE.format(schema=2, columns=FOUR_COLUMNS)
    rows = core.prd_schema_findings(text, "product/facts/demo-facts.md")
    assert rows[0][0] == "FAIL", rows
    assert "evidence_columns_missing" in rows[0][1]
    assert "证据状态" in rows[0][1] and "证据指针" in rows[0][1]

    ok = PRD_TEMPLATE.format(schema=2, columns=SIX_COLUMNS)
    assert core.prd_schema_findings(ok, "demo-facts.md")[0][0] == "PASS"


def test_prd_schema_1_fails_immediately() -> None:
    """只支持一档：`prd_schema: 1` ⇒ FAIL `prd_schema_too_low`，没有缓冲期。

    补齐证据两列也不能停在 1：档位本身就是声明，低于支持档一律判。
    """
    four = PRD_TEMPLATE.format(schema=1, columns=FOUR_COLUMNS)
    rows = core.prd_schema_findings(four, "demo-facts.md")
    assert rows == [("FAIL", rows[0][1])] and "prd_schema_too_low" in rows[0][1], rows
    assert "evidence_columns_missing" not in rows[0][1]
    assert "prd_schema: 2" in rows[0][1]

    six = PRD_TEMPLATE.format(schema=1, columns=SIX_COLUMNS)
    rows6 = core.prd_schema_findings(six, "demo-facts.md")
    assert rows6[0][0] == "FAIL" and "prd_schema_too_low" in rows6[0][1], rows6


def test_prd_schema_missing_fails_as_tier_1() -> None:
    """未写 `prd_schema` 按 1 判：FAIL `prd_schema_too_low`，且文案点明「未写」。"""
    text = PRD_TEMPLATE.format(schema=1, columns=SIX_COLUMNS).replace("prd_schema: 1\n", "")
    rows = core.prd_schema_findings(text, "demo-facts.md")
    assert rows[0][0] == "FAIL" and "prd_schema_too_low" in rows[0][1], rows
    assert "未写" in rows[0][1]


def test_prd_schema_higher_than_supported_fails() -> None:
    """D-29 的 B 批子集：高于工具支持档位 ⇒ `prd_schema_unsupported`。"""
    text = PRD_TEMPLATE.format(schema=3, columns=FOUR_COLUMNS)
    rows = core.prd_schema_findings(text, "demo-facts.md")
    assert rows[0][0] == "FAIL" and "prd_schema_unsupported" in rows[0][1]


def test_prd_without_assumptions_table_is_not_gated() -> None:
    """开户最小集 / 写「无」：没有证据行可挂，不判缺列（不制造假红）。"""
    text = "---\nprd_schema: 2\n---\n\n## 一、域概述\n\n无\n"
    rows = core.prd_schema_findings(text, "demo-facts.md")
    assert rows[0][0] == "PASS", rows
    assert "未声明 Assumptions 表" in rows[0][1]


def test_migrate_backfills_prd_front_matter_without_overwriting(tmp_path: Path) -> None:
    """§5.2 第 6 条：migrate 给 PRD 补 prd_version / prd_schema；已有值不动、幂等。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    prd = tmp_path / "product" / "facts" / "solution-facts.md"
    text = prd.read_text(encoding="utf-8")
    prd.write_text(re.sub(r"^prd_(version|schema):.*\n", "", text, flags=re.M),
                   encoding="utf-8")

    result = core.migrate_manifest(tmp_path)
    assert result["added"][-2:] == ["prd_version", "prd_schema"]
    fm = core._prd_front_matter(prd)
    # `prd_version` 补身份初值 1；`prd_schema` 补受支持档位——migrate 不得写出会被判红的值
    assert fm["prd_version"] == "1" and fm["prd_schema"] == "2"

    again = core.migrate_manifest(tmp_path)
    assert again["added"] == [] and again["changed"] is False

    # 已有值不覆盖：人手写的 7 / 2 原样保留
    prd.write_text(prd.read_text(encoding="utf-8").replace(
        "prd_version: 1", "prd_version: 7").replace(
        "prd_schema: 1", "prd_schema: 2"), encoding="utf-8")
    before = prd.read_text(encoding="utf-8")
    core.migrate_manifest(tmp_path)
    assert prd.read_text(encoding="utf-8") == before


def test_init_040_writes_prd_fields_into_prd_and_lock(
        tmp_path: Path, monkeypatch) -> None:
    """V-13 延伸：0.4.0 init 直接写 `prd_schema: 2`，PRD 与锁 definition 同步。"""
    stub_reader_version(monkeypatch, tmp_path)
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)

    prd = tmp_path / "product" / "facts" / "solution-facts.md"
    fm = core._prd_front_matter(prd)
    assert fm["prd_version"] == "1" and fm["prd_schema"] == "2"

    lock = json.loads((tmp_path / core.LOCK_NAME).read_text(encoding="utf-8"))
    assert lock["definition"]["prd_version"] == 1
    assert lock["definition"]["prd_schema"] == 2

    # 模板自带证据两列 ⇒ 新仓首日就 PASS，且这一行只有这一条结论。
    rows = [c for c in core.check_solution(tmp_path)["checks"]
            if c["check"] == "PRD 证据列"]
    pass_rows = [r for r in rows if r["status"] == "PASS"]
    assert len(pass_rows) == 1, rows
    assert "证据状态" in pass_rows[0]["detail"]


def test_assumption_heading_accepts_chinese_synonyms() -> None:
    """评审第 5 条：`## 六、假设与默认值` 不能被当成「未声明」而跳过证据列判据。"""
    for heading in ("## Assumptions", "## 六、假设与默认值", "## 默认值登记"):
        text = (f"---\nprd_schema: 2\n---\n\n{heading}\n\n"
                "| 假设内容 | 采用的默认值 |\n|---|---|\n| a | b |\n")
        rows = core.prd_schema_findings(text, "demo-facts.md")
        assert rows[0][0] == "FAIL", (heading, rows)
        assert "evidence_columns_missing" in rows[0][1]


def test_prd_schema_tier_is_judged_from_front_matter_only(tmp_path: Path) -> None:
    """档位判据只读 front matter：不依赖发布日锚点、缓冲截止日与 git 首次提交时间。

    - 四个退役符号不得存在（存在即说明判据还能被「常量没填 / 日期没到」绕过）；
    - 从未进过 git 的文件同样判得出 `prd_schema_too_low`（改名 / 迁移 / 历史整理不影响）；
    - 写 2 且证据列齐全 ⇒ PASS。
    """
    for gone in ("PRD_SCHEMA_2_FROM", "EVIDENCE_COLUMNS_DEADLINE",
                 "_first_commit_date", "prd_schema_too_low"):
        assert not hasattr(core, gone), gone
    assert core.PRD_SCHEMA_VERSION == 2

    plain = tmp_path / "product" / "facts"     # 无 git、无提交历史的目录
    plain.mkdir(parents=True)
    prd = plain / "demo-facts.md"
    text = PRD_TEMPLATE.format(schema=1, columns=FOUR_COLUMNS)
    prd.write_text(text, encoding="utf-8")

    rows = core.prd_schema_findings(prd.read_text(encoding="utf-8"),
                                    "product/facts/demo-facts.md")
    assert rows[0][0] == "FAIL" and "prd_schema_too_low" in rows[0][1], rows
    assert "首次提交" not in rows[0][1]

    ok = PRD_TEMPLATE.format(schema=2, columns=SIX_COLUMNS)
    assert core.prd_schema_findings(ok, "demo-facts.md")[0][0] == "PASS"


def test_validate_facts_reports_evidence_columns_row(tmp_path: Path) -> None:
    """评审第 5 条：成员侧 `validate_facts` 复用单源谓词，缺列 ⇒ 独立行 FAIL。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_vpr_evidence_test", PKG_ROOT / "validators" / "validate_facts.py")
    vpr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vpr)

    prd_dir = tmp_path / "product" / "facts"
    prd_dir.mkdir(parents=True)
    (prd_dir / "facts.md").write_text(
        "---\ndoc: prd-global\nproduct: demo\nversion: 0.1.0\n"
        "date: \"2026-11-11\"\nstatus: draft\n---\n\n# demo\n", encoding="utf-8")
    (prd_dir / "demo-facts.md").write_text(
        PRD_TEMPLATE.format(schema=2, columns=FOUR_COLUMNS), encoding="utf-8")

    rows = [c for c in vpr.validate(tmp_path).checks if c["check"] == "PRD 证据列"]
    assert len(rows) == 1, vpr.validate(tmp_path).checks
    assert rows[0]["status"] == "FAIL"
    assert "evidence_columns_missing" in rows[0]["detail"]
    assert "demo-facts.md" in rows[0]["detail"]


def test_assumption_table_detected_by_header_without_matching_heading() -> None:
    """表头命中优先：标题不叫 Assumptions/假设/默认值，也要认这张表。"""
    text = (
        "---\nprd_schema: 2\n---\n\n"
        "## 九、边界条件\n\n"
        "| 假设内容 | 采用的默认值 | 证据状态 | 证据指针 |\n"
        "|---|---|---|---|\n"
        "| 时区按 UTC | 是 | 已证 | docs/x.md |\n")
    header = core._assumption_table_header(text)
    assert header is not None
    assert "假设内容" in header
    assert core.prd_schema_findings(text, "demo-facts.md")[0][0] == "PASS"


def test_assumption_table_heading_fallback_still_works() -> None:
    """回退路径：旧标题 + 旧四列表头（无假设内容列）仍被认出。"""
    text = PRD_TEMPLATE.format(schema=2, columns=FOUR_COLUMNS)
    header = core._assumption_table_header(text)
    assert header is not None and "假设内容" in header


def test_validate_facts_reports_prd_schema_too_low_row(tmp_path: Path) -> None:
    """成员侧 `validate_facts` 把 `prd_schema_too_low` 并进「PRD 证据列」行。

    证据两列齐全但档位停在 1 ⇒ 仍 FAIL；不再另出「PRD schema 档位」行，
    也不再出现「判据未武装」的提醒。
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_vpr_too_low_test", PKG_ROOT / "validators" / "validate_facts.py")
    vpr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vpr)

    root = tmp_path / "repo"        # 不建 git：成员侧判据同样不依赖提交历史
    prd_dir = root / "product" / "facts"
    prd_dir.mkdir(parents=True)
    (prd_dir / "facts.md").write_text(
        "---\ndoc: prd-global\nproduct: demo\nversion: 0.1.0\n"
        "date: \"2026-11-11\"\nstatus: draft\n---\n\n# demo\n", encoding="utf-8")
    (prd_dir / "demo-facts.md").write_text(
        PRD_TEMPLATE.format(schema=1, columns=SIX_COLUMNS), encoding="utf-8")

    checks = vpr.validate(root).checks
    rows = [c for c in checks if c["check"] == "PRD 证据列"]
    assert len(rows) == 1, checks
    assert rows[0]["status"] == "FAIL"
    assert "prd_schema_too_low" in rows[0]["detail"]
    assert "demo-facts.md" in rows[0]["detail"]
    assert not [c for c in checks if c["check"] == "PRD schema 档位"], checks
    assert not [c for c in checks if "prd_schema_gate_unarmed" in c["detail"]], checks


# —— 2026-11-21 版本口径一致批（自进化 campaign T5 实测 W3 缩形；见 validators 内注释锚） ——

def _version_repo(tmp_path: Path, *, version: str, changelog_last: str,
                  rule_literal: str | None) -> list[dict]:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_vpr_ver_test", PKG_ROOT / "validators" / "validate_facts.py")
    vpr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vpr)

    prd_dir = tmp_path / "product" / "facts"
    prd_dir.mkdir(parents=True)
    (prd_dir / "facts.md").write_text(
        "---\ndoc: prd-global\nproduct: demo\nversion: 0.1.0\n"
        "date: \"2026-11-21\"\nstatus: draft\n---\n\n# demo\n", encoding="utf-8")
    rule_row = (f"| `HOME-R-001` | 页脚常驻显示「版本 {rule_literal} · 构建 2026-11-21」"
                " | `FN-HOME-003` | 页面加载 | P2 | home |\n") if rule_literal else ""
    (prd_dir / "home-facts.md").write_text(
        "---\ndoc: prd-domain\ndomain: home\nversion: " + version + "\n"
        "date: \"2026-11-21\"\nstatus: draft\n---\n\n"
        "## 四、业务规则（Rule Set）\n\n"
        "| 规则 ID | 规则内容 | 所属功能 | 触发条件 | 优先级 | 影响范围 |\n"
        "|---|---|---|---|---|---|\n"
        + rule_row +
        "## 六、变更记录\n\n"
        "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n"
        "|---|---|---|---|---|\n"
        f"| {changelog_last} | 2026-11-21 | 首建 | 无 | 已收口 |\n", encoding="utf-8")
    return [c for c in vpr.validate(tmp_path).checks if c["check"] == "版本口径一致"]


def test_version_consistency_warns_when_changelog_lags_frontmatter(tmp_path: Path) -> None:
    rows = _version_repo(tmp_path, version="0.1.4", changelog_last="0.1.3",
                         rule_literal="0.1.4")
    assert len(rows) == 1 and rows[0]["status"] == "WARN"
    assert "变更记录最新行 0.1.3 ≠ frontmatter 0.1.4" in rows[0]["detail"]


def test_version_consistency_warns_named_when_rule_literal_stale(tmp_path: Path) -> None:
    rows = _version_repo(tmp_path, version="0.1.4", changelog_last="0.1.4",
                         rule_literal="0.1.3")
    assert rows[0]["status"] == "WARN"
    assert "版本字面量 0.1.3 ≠ frontmatter 0.1.4" in rows[0]["detail"]
    assert "home-facts.md:" in rows[0]["detail"]


def test_version_consistency_passes_when_all_aligned(tmp_path: Path) -> None:
    """反例（应判不中）：全链一致 ⇒ PASS 不报。"""
    rows = _version_repo(tmp_path, version="0.1.4", changelog_last="0.1.4",
                         rule_literal="0.1.4")
    assert rows[0]["status"] == "PASS"
