#!/usr/bin/env python3
"""任务卡 C 批夹具：专用行 / none / AC 右集 / 跟踪前置 / Confirmed 证据状态。"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "_v_card", PKG / "validators" / "validate_task_card.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


card = _load()
PASS_DATE = date(2026, 11, 12)
SCHEMA_2_FACTS = "product/facts/web-facts.md"


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True,
                   capture_output=True, text=True)


CARD = ".atlas/tasks/01-x/prd.md"
POINTER = ".atlas/tasks/01-x/solution.md"


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


MINIMAL_CONFIRMED = (
    "## 六、Confirmed\n\n"
    "| 确认项 | 口径 | 证据状态 | 证据指针 |\n"
    "|---|---|---|---|\n"
    "| 范围 | 本卡 | verified | PRD@1#AC-SOLUTION-001 |\n")


def new_repo(tmp: Path, *, acceptance: str | None = None,
             confirmed: str = MINIMAL_CONFIRMED) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    git(tmp, "init", "-q")
    write(tmp, SCHEMA_2_FACTS,
          "---\nprd_schema: 2\n---\n\n## 五、AC\n\n"
          "| AC | 描述 |\n|---|---|\n| AC-SOLUTION-001 | a |\n")
    write(tmp, POINTER, "# 指针\n\n- acs: AC-SOLUTION-001,AC-SOLUTION-002\n")
    body = "# 任务\n\n" + (acceptance if acceptance is not None
                           else "atlas-acceptance: AC-SOLUTION-001") + "\n"
    write(tmp, CARD, body + "\n" + confirmed)
    git(tmp, "add", "-A")
    git(tmp, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "cards")
    return tmp


def codes(root: Path, **kwargs) -> list[str]:
    errors, _ = card.validate(root, today=PASS_DATE, **kwargs)
    return [e["code"] for e in errors]


def test_k_valid_card_passes(tmp_path: Path) -> None:
    root = new_repo(tmp_path)
    assert codes(root) == []


def test_k_title_description_shell_does_not_count(tmp_path: Path) -> None:
    root = new_repo(tmp_path, acceptance=(
        "[AC-SOLUTION-001] R1\n\ndescription 跨仓任务 AC-SOLUTION-001"))
    assert "card_acceptance_missing" in codes(root)


def test_k_fenced_and_commented_lines_are_ignored(tmp_path: Path) -> None:
    acceptance = ("```text\natlas-acceptance: AC-SOLUTION-001\n```\n\n"
                  "<!--\natlas-acceptance: AC-SOLUTION-001\n-->\n"
                  "````md\n```text\natlas-acceptance: AC-SOLUTION-002\n```\n````")
    root = new_repo(tmp_path, acceptance=acceptance)
    assert "card_acceptance_missing" in codes(root)


def test_card_fences_and_comments_follow_the_outer_block() -> None:
    example = "- 示例\n\n    ~~~text\n    atlas-acceptance: AC-SOLUTION-001\n    ~~~"
    assert card.accepted_acs(example)[0] is None
    real = "<!--\n~~~text\n-->\natlas-acceptance: AC-SOLUTION-002"
    assert card.accepted_acs(real)[1:] == (["AC-SOLUTION-002"], {}, 4)
    for marker in ("- ", "1. ", "2) ", "* ", "+ "):
        indent = " " * len(marker)
        listed = (f"{marker}```md\n{indent}atlas-acceptance: AC-SOLUTION-999\n{indent}```\n"
                  "atlas-acceptance: AC-SOLUTION-002")
        assert card.accepted_acs(listed)[1:] == (["AC-SOLUTION-002"], {}, 4)
        inline = f"{marker}```pip install .```\n\natlas-acceptance: AC-SOLUTION-002"
        assert card.accepted_acs(inline)[1:] == (["AC-SOLUTION-002"], {}, 3)


def test_k_notes_do_not_change_projection(tmp_path: Path) -> None:
    root = new_repo(tmp_path)
    write(root, CARD, (root / CARD).read_text(encoding="utf-8")
          + "\n## Notes\n\n补充说明。\n")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "notes")
    assert card.accepted_acs((root / CARD).read_text(encoding="utf-8"))[1] == \
        ["AC-SOLUTION-001"]


def test_k_ac_out_of_scope(tmp_path: Path) -> None:
    root = new_repo(tmp_path, acceptance="atlas-acceptance: AC-SOLUTION-009")
    assert "card_acceptance_out_of_scope" in codes(root)


def test_k_none_illegal_when_requirement_has_acs(tmp_path: Path) -> None:
    root = new_repo(
        tmp_path, acceptance="atlas-acceptance: none（reason=重构；owner=@a；due=2027-12-31）")
    assert "card_none_illegal" in codes(root)


def test_k_none_requires_three_fields(tmp_path: Path) -> None:
    root = new_repo(
        tmp_path, acceptance="atlas-acceptance: none（reason=重构；owner=@a）")
    write(root, POINTER, "# 指针\n\n- acs: \n")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "empty acs")
    assert "card_none_fields_missing" in codes(root)


def test_k_none_due_expired(tmp_path: Path) -> None:
    root = new_repo(
        tmp_path, acceptance="atlas-acceptance: none（reason=重构；owner=@a；due=2020-01-01）")
    write(root, POINTER, "# 指针\n\n- acs: \n")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "empty acs")
    assert "card_none_due_expired" in codes(root)


def test_k_untracked_card_is_fail(tmp_path: Path) -> None:
    root = new_repo(tmp_path)
    write(root, ".atlas/tasks/02-y/prd.md",
          "atlas-acceptance: AC-SOLUTION-001\n")
    write(root, ".atlas/tasks/02-y/solution.md", "- acs: AC-SOLUTION-001\n")
    assert "card_untracked" in codes(root)


def test_k_archive_card_hit(tmp_path: Path) -> None:
    root = new_repo(tmp_path)
    archived = ".atlas/tasks/archive/2026-11/01-old/prd.md"
    write(root, archived, "atlas-acceptance: AC-SOLUTION-001\n\n"
          + MINIMAL_CONFIRMED)
    write(root, ".atlas/tasks/archive/2026-11/01-old/solution.md",
          "- acs: AC-SOLUTION-001\n")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "archive")
    assert codes(root) == []


def _commit(root: Path, msg: str) -> None:
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", msg)


def test_k_flat_archive_layout_is_fail(tmp_path: Path) -> None:
    """扁平归档（archive/<ID>/）会让卡掉出扫描面：必须显式 FAIL，不得静默忽略。"""
    root = new_repo(tmp_path)
    write(root, ".atlas/tasks/archive/01-old/prd.md",
          "atlas-acceptance: AC-SOLUTION-001\n\n" + MINIMAL_CONFIRMED)
    write(root, ".atlas/tasks/archive/01-old/solution.md", "- acs: AC-SOLUTION-001\n")
    _commit(root, "flat archive")
    assert "archive_layout_invalid" in codes(root)


def test_k_bad_month_archive_layout_is_fail(tmp_path: Path) -> None:
    """月份层非 YYYY-MM（如 2026-13）同样不算合法归档：不静默接受。"""
    root = new_repo(tmp_path)
    write(root, ".atlas/tasks/archive/2026-13/01-old/prd.md",
          "atlas-acceptance: AC-SOLUTION-001\n\n" + MINIMAL_CONFIRMED)
    write(root, ".atlas/tasks/archive/2026-13/01-old/solution.md", "- acs: AC-SOLUTION-001\n")
    _commit(root, "bad month archive")
    assert "archive_layout_invalid" in codes(root)


CONFIRMED_HEAD = ("## 六、Confirmed\n\n"
                  "| 确认项 | 口径 | 证据状态 | 证据指针 |\n"
                  "|---|---|---|---|\n")


def test_k_confirmed_verified_requires_pointer(tmp_path: Path) -> None:
    root = new_repo(tmp_path, confirmed=(
        CONFIRMED_HEAD + "| 超时 | 30s | verified |  |\n"))
    assert "confirmed_evidence_missing" in codes(root)


def test_k_confirmed_verified_with_pointer_passes(tmp_path: Path) -> None:
    root = new_repo(tmp_path, confirmed=(
        CONFIRMED_HEAD + "| 超时 | 30s | verified | 网关@1.2#cfg.timeout |\n"))
    assert codes(root) == []


def test_k_confirmed_assumed_needs_only_pointer(tmp_path: Path) -> None:
    root = new_repo(tmp_path, confirmed=(
        CONFIRMED_HEAD + "| 并发 | 100 | assumed | 默认值@v1#max |\n"))
    assert codes(root) == []


def test_k_confirmed_unverified_requires_review(tmp_path: Path) -> None:
    root = new_repo(tmp_path, confirmed=(
        CONFIRMED_HEAD + "| 灰度 | 10% | unverified |  |\n"))
    t = codes(root)
    assert "confirmed_downgrade_unreviewed" in t
    assert "confirmed_unverified" in _warnings(root)


def test_k_confirmed_unverified_with_review_is_single_report(tmp_path: Path) -> None:
    root = new_repo(tmp_path, confirmed=(
        CONFIRMED_HEAD + "| 灰度 | 10% | unverified |  |\n\n"
        "confirmed_review: REVIEW-20261112-01\n"))
    errors, warnings = card.validate(root, today=PASS_DATE)
    assert errors == []
    assert "confirmed_unverified" not in [w["code"] for w in warnings]


def _warnings(root: Path) -> list[str]:
    _, warnings = card.validate(root, today=PASS_DATE)
    return [w["code"] for w in warnings]


def test_k_confirmed_columns_missing(tmp_path: Path) -> None:
    root = new_repo(tmp_path, confirmed="## 六、Confirmed\n\n无表。\n")
    assert "confirmed_columns_missing" in codes(root)


def test_k_confirmed_columns_missing_ignores_facts_tier(tmp_path: Path) -> None:
    """Confirmed 证据列不分产品事实档位：事实写 `prd_schema: 1` 也不降级成 WARN。"""
    root = new_repo(tmp_path, confirmed="## 六、Confirmed\n\n无表。\n")
    write(root, SCHEMA_2_FACTS, "---\nprd_schema: 1\n---\n")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "schema1")
    errors, warnings = card.validate(root, today=PASS_DATE)
    assert "confirmed_columns_missing" in [e["code"] for e in errors]
    assert "confirmed_columns_missing" not in [w["code"] for w in warnings]


def test_k_task_card_has_no_prd_schema_tier_probe() -> None:
    """档位探测与缓冲截止日随判据一并退役：模块不得再有 `prd_schema` / `SCHEMA_RE`。"""
    assert not hasattr(card, "prd_schema")
    assert not hasattr(card, "SCHEMA_RE")


def test_i6_card_absent_is_warn_on_member_side(tmp_path: Path) -> None:
    """成员侧不读父仓封条 ⇒ 无卡只能 WARN；FAIL 由父仓 `card_absent` 承担。"""
    tmp_path.mkdir(parents=True, exist_ok=True)
    git(tmp_path, "init", "-q")
    (tmp_path / ".atlas" / "tasks").mkdir(parents=True)
    (tmp_path / ".atlas" / "tasks" / "README.md").write_text("x\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "empty tasks")
    errors, warnings = card.validate(tmp_path, today=PASS_DATE)
    assert errors == []
    assert [w["code"] for w in warnings] == ["card_absent"]
    res = subprocess.run([sys.executable, str(PKG / "validators" / "validate_task_card.py"),
                          "--root", str(tmp_path)], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout
    assert "[WARN] card_absent" in res.stdout


def test_i6_no_seal_no_card_is_green(tmp_path: Path) -> None:
    """无封条无卡 ⇒ member 侧全绿（WARN 不改退出码）。"""
    tmp_path.mkdir(parents=True, exist_ok=True)
    git(tmp_path, "init", "-q")
    (tmp_path / ".atlas" / "tasks").mkdir(parents=True)
    (tmp_path / ".atlas" / "tasks" / "README.md").write_text("x\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "empty tasks")
    res = subprocess.run([sys.executable, str(PKG / "validators" / "validate_task_card.py"),
                          "--root", str(tmp_path)], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout
    assert "[FAIL]" not in res.stdout


def test_i6_review_marker_only_counts_inside_confirmed_section(tmp_path: Path) -> None:
    """围栏里 / 注释里 / 无关章节里的 `confirmed_review:` 不得压掉降级未评审。"""
    marker = "confirmed_review: REVIEW-20261112-01\n"
    bodies = ("```text\n" + marker + "```\n",
              "<!--\n" + marker + "-->\n",
              "\n## 七、Notes\n\n" + marker)
    for index, body in enumerate(bodies):
        root = new_repo(tmp_path / f"case{index}", confirmed=(
            CONFIRMED_HEAD + "| 灰度 | 10% | unverified |  |\n\n" + body))
        assert "confirmed_downgrade_unreviewed" in codes(root), body


def test_delivery_gate_cli_exits_1_on_untracked_card(tmp_path: Path) -> None:
    root = new_repo(tmp_path)
    write(root, ".atlas/tasks/02-y/prd.md",
          "atlas-acceptance: AC-SOLUTION-001\n\n" + MINIMAL_CONFIRMED)
    write(root, ".atlas/tasks/02-y/solution.md", "- acs: AC-SOLUTION-001\n")
    res = subprocess.run(
        [sys.executable, str(PKG / "validators" / "validate_task_card.py"),
         "--root", str(root)], capture_output=True, text=True)
    assert res.returncode == 1
    assert "card_untracked" in res.stdout


# —— 2026-11-21 域级 AC 词形批（workflow plan 产物兼容；见 validators 内注释锚） ——

DOMAIN_FACTS = "product/facts/home-facts.md"


def _domain_repo(tmp: Path, *, acceptance: str) -> Path:
    root = new_repo(tmp, acceptance=acceptance)
    write(root, DOMAIN_FACTS,
          "---\nprd_schema: 2\n---\n\n## 五、AC\n\n"
          "| AC | 描述 |\n|---|---|\n| AC-HOME-001 | 页脚版本标识 |\n")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "domain prd")
    return root


def test_domain_ac_accepted_when_present_in_prd(tmp_path: Path) -> None:
    root = _domain_repo(tmp_path, acceptance="atlas-acceptance: AC-HOME-001")
    assert codes(root) == []


def test_domain_ac_absent_in_prd_is_fabrication(tmp_path: Path) -> None:
    root = _domain_repo(tmp_path, acceptance="atlas-acceptance: AC-HOME-999")
    with (root / DOMAIN_FACTS).open("a", encoding="utf-8") as f:
        f.write("\n<!-- AC-HOME-999 已退役 -->\n文字引用 AC-HOME-999\n"
                "\n## 七、变更记录\n\n| 旧编号 | 说明 |\n|---|---|\n| AC-HOME-999 | 已退役 |\n")
    assert "card_acceptance_absent" in codes(root)


def test_reference_lists_do_not_define_acs() -> None:
    for title in ("结构类 AC 清单", "不可验 AC 清单"):
        text = (f"## 五、验收标准\n\n#### {title}\n\n"
                "| AC ID | 场景 |\n|---|---|\n| AC-HOME-999 | 只是引用 |\n")
        assert not card.defined_acs(text)


def test_retired_ac_before_acceptance_section_is_not_a_definition(tmp_path: Path) -> None:
    root = _domain_repo(tmp_path, acceptance="atlas-acceptance: AC-HOME-999")
    facts = root / DOMAIN_FACTS
    retired = "| AC ID | 退役原因 |\n|---|---|\n| AC-HOME-999 | 已删除 |\n\n"
    facts.write_text(facts.read_text(encoding="utf-8").replace("## 五", retired + "## 五"), encoding="utf-8")
    assert "card_acceptance_absent" in codes(root)


def test_defined_acs_excludes_retired_and_reference_sections() -> None:
    """无二级标题的退役表、验收标准下的已退役 / 清单 / 历史引用及子节均不定义 AC。"""
    assert card.defined_acs(
        "| AC ID | 退役原因 |\n|---|---|\n| AC-HOME-999 | 已删除 |\n") == set()
    base = ("## 五、验收标准\n\n"
            "| AC ID | 场景（Given / When / Then） |\n|---|---|\n"
            "| AC-HOME-001 | 有效定义 |\n\n")
    table = "| AC ID | 场景 |\n|---|---|\n| AC-HOME-999 | 引用 |\n\n"
    assert card.defined_acs("# 设备退役管理\n\n" + base) == {"AC-HOME-001"}
    assert card.defined_acs(base + "### 设备退役流程\n\n" + table) == {"AC-HOME-001", "AC-HOME-999"}
    assert card.defined_acs(base + table.replace("场景", "场景（历史引用）")) == {"AC-HOME-001"}
    for title in ("5. 验收标准（已退役）", "五、验收标准 (历史引用)", "验收标准（引用清单）"):
        assert not card.defined_acs(f"## {title}\n\n{table}"), title
    assert card.defined_acs(f"## 5. 验收标准（设备退役管理）\n\n{table}") == {"AC-HOME-999"}
    for title in ("5.1 引用清单", "AC 引用清单", "引用清单（只读）",
                  "已退役", "结构类 AC 清单", "不可验 AC 清单", "不可验",
                  "历史引用", "历史", "引用清单", "变更记录"):
        for level in ("###", "####"):
            block = (f"{level} {title}\n\n{table}{level}# 明细\n\n{table}"
                     f"{level} 当前有效\n\n| AC-HOME-002 | 有效定义 |\n")
            assert card.defined_acs(base + block) == {"AC-HOME-001", "AC-HOME-002"}, block


def test_defined_acs_keeps_legacy_and_arabic_section_shapes() -> None:
    assert card.defined_acs(
        "# a\n| AC ID | x |\n|---|---|\n| AC-WEB-001 | x |\n") == {"AC-WEB-001"}
    assert card.defined_acs(
        "| AC ID | 场景 |\n|---|---|\n| AC-HOME-001 | 旧表 |\n") == {"AC-HOME-001"}
    assert card.defined_acs(
        "| AC | 描述 |\n|---|---|\n| AC-HOME-002 | 旧表 |\n") == {"AC-HOME-002"}
    assert card.defined_acs(
        "| AC-HOME-003 | 无表头旧行 |\n") == {"AC-HOME-003"}
    text = ("## 5. 验收标准\n\n"
            "| AC ID | 场景 |\n|---|---|\n| AC-HOME-004 | 阿拉伯编号 |\n\n"
            "## 六、变更记录\n\n| 旧编号 | 说明 |\n|---|---|\n"
            "| AC-HOME-999 | 已退役 |\n")
    assert card.defined_acs(text) == {"AC-HOME-004"}
    # 旧表可直接位于首个二级标题之前；变更记录内同形的表仍是引用。
    assert card.defined_acs(
        "| AC ID | 场景 |\n|---|---|\n| AC-HOME-005 | 有效 |\n\n"
        "## 六、变更记录\n\n| AC ID | 场景 |\n|---|---|\n| AC-HOME-999 | 引用 |\n"
    ) == {"AC-HOME-005"}


def test_defined_acs_inline_comment_marker_keeps_rows_and_nesting() -> None:
    text = ("说明 `<!--` 不是注释\n\n"
            "## 五、验收标准\n\n"
            "| AC ID | 场景 |\n|---|---|\n| AC-HOME-001 | 有效 |\n\n"
            "<!-- 外层\n<!-- 内层 -->\n"
            "| AC-HOME-997 | 嵌套注释内 |\n-->\n\n"
            "```md\n<!-- 围栏内\n| AC-HOME-998 | 围栏内 |\n```\n")
    assert card.defined_acs(text) == {"AC-HOME-001"}
    assert card.accepted_acs("说明 `` `<!--` ``\natlas-acceptance: AC-HOME-001")[1] == ["AC-HOME-001"]
    # 未配对的行内反引号不应让下一个块的围栏或注释失效。
    assert card.defined_acs(
        "正文中的单个 `\n<!--\n| AC-HOME-997 | 退役 |\n-->\n\n"
        "正文中的单个 `\n\n```md\n| AC-HOME-998 | 围栏内 |\n```\n\n"
        "<!--\n| AC-HOME-999 | 注释内 |\n-->\n| AC-HOME-001 | 有效 |\n"
    ) == {"AC-HOME-001"}


def test_domain_ac_malformed_shape_rejected(tmp_path: Path) -> None:
    root = _domain_repo(tmp_path, acceptance="atlas-acceptance: AC-HOME-12")
    assert "card_acceptance_invalid" in codes(root)


def test_k_non_git_root_card_is_untracked(tmp_path: Path) -> None:
    """非 git 根：一次 `ls-files -z` 失败 ⇒ 空集，等价于逐卡 rc≠0，仍报 card_untracked。"""
    root = tmp_path / "nogit"
    root.mkdir()
    write(root, CARD, "atlas-acceptance: AC-SOLUTION-001\n")
    write(root, POINTER, "- acs: AC-SOLUTION-001\n")
    assert "card_untracked" in codes(root)


def test_k_rename_tracking_follows_index(tmp_path: Path) -> None:
    """重命名：暂存改名新路径在索引里 ⇒ 不算未跟踪；未暂存改名新路径 ⇒ 仍未跟踪。"""
    root = new_repo(tmp_path)
    git(root, "mv", ".atlas/tasks/01-x", ".atlas/tasks/01-y")
    assert "card_untracked" not in codes(root)

    root2 = new_repo(tmp_path / "unstaged")
    (root2 / ".atlas/tasks/01-x").rename(root2 / ".atlas/tasks/01-z")
    assert "card_untracked" in codes(root2)


# —— solution.md 指针收窄批（RFC-20261229-02：指针仅跨仓成员卡必有，本地卡可选） ——


def _local_card_no_pointer(tmp: Path, *,
                           acceptance: str = "atlas-acceptance: AC-HOME-001",
                           meta: dict | None = None,
                           card_rel: str = CARD,
                           confirmed: str | None = None) -> Path:
    root = _domain_repo(tmp, acceptance=acceptance)
    (root / POINTER).unlink()
    target = root / card_rel
    target.parent.mkdir(parents=True, exist_ok=True)
    body_confirmed = MINIMAL_CONFIRMED if confirmed is None else confirmed
    target.write_text(acceptance + "\n\n" + body_confirmed, encoding="utf-8")
    task_doc: dict = {"id": card_rel.split("/")[-2]}
    if meta is not None:
        task_doc["meta"] = meta
    (target.parent / "task.json").write_text(
        json.dumps(task_doc, ensure_ascii=False), encoding="utf-8")
    if card_rel != CARD:
        (root / CARD).unlink()
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "local card without pointer")
    return root


def test_local_card_without_solution_pointer_passes(tmp_path: Path) -> None:
    """M426：本地卡无 solution.md 免查钉——跨仓判别恒真即退回旧一刀切。"""
    root = _local_card_no_pointer(tmp_path, meta={"requirement": "REQ-1"})
    assert not (root / POINTER).exists()
    assert codes(root) == []


def test_local_archived_card_without_solution_pointer_passes(tmp_path: Path) -> None:
    """归档本地卡同样适用指针豁免（active 与 archive 共用判据体）。"""
    archived = ".atlas/tasks/archive/2026-12/01-old/prd.md"
    root = _local_card_no_pointer(
        tmp_path, card_rel=archived, meta={"member": "web"})
    assert codes(root) == []


def test_local_card_without_pointer_rejects_solution_ac(tmp_path: Path) -> None:
    """本地卡无指针时右集为空，方案层 AC 仍按越界拒且只报这一码。"""
    root = _local_card_no_pointer(
        tmp_path, acceptance="atlas-acceptance: AC-SOLUTION-001", meta={})
    errors, _ = card.validate(root, today=PASS_DATE)
    assert [e["code"] for e in errors] == ["card_acceptance_out_of_scope"]


def test_plan_generated_card_passes_validator_without_pointer(tmp_path: Path) -> None:
    """真跑 atlas_workflow.py plan 建本地卡，补确认证据后无指针过任务卡门。"""
    tmp_path.mkdir(parents=True, exist_ok=True)
    git(tmp_path, "init", "-q")
    write(tmp_path, DOMAIN_FACTS,
          "---\nprd_schema: 2\n---\n\n## 五、AC\n\n"
          "| AC | 描述 |\n|---|---|\n| AC-HOME-001 | 页脚版本标识 |\n")
    req_dir = "product/requirements/req-one"
    write(tmp_path, f"{req_dir}/requirement.md",
          "# 页脚版本标识\n\n**类型**：初始需求\n**状态**：已确认\n\n"
          "实现 AC-HOME-001\n")
    write(tmp_path, f"{req_dir}/items.md",
          "# 需求条目表\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
          "| R-01 | — | — | 实现 AC-HOME-001 |\n\n条目总数：1\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "requirement")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    res = subprocess.run(
        [sys.executable, str(PKG / "scripts" / "atlas_workflow.py"), "plan",
         "--root", str(tmp_path), "--unit", "01-plan",
         "--requirement", req_dir],
        capture_output=True, text=True, env=env)
    assert res.returncode == 0, f"{res.stdout}\n{res.stderr}"
    prd_files = list((tmp_path / ".atlas" / "tasks").glob("*/prd.md"))
    assert len(prd_files) == 1
    card_dir = prd_files[0].parent
    assert {p.name for p in card_dir.iterdir()} == {
        "coverage-matrix.md", "prd.md", "requirement-items.md", "task.json"}
    assert not (card_dir / "solution.md").exists()
    prd_path = card_dir / "prd.md"
    prd = prd_path.read_text(encoding="utf-8")
    assert "pending | N/A" in prd
    prd_path.write_text(prd.replace("pending | N/A", "verified | src/a.py"),
                        encoding="utf-8")
    write(tmp_path, "src/a.py", "VALUE = 1\n")
    git(tmp_path, "add", "-A")
    errors, _ = card.validate(tmp_path, today=PASS_DATE)
    assert errors == []


def test_cross_repo_card_missing_pointer_still_fails(tmp_path: Path) -> None:
    """M427：跨仓成员卡缺指针必报钉——跨仓判别恒假即失效。"""
    meta = {"solution": "s1", "requirement": "R1", "member": "web"}
    active_root = _local_card_no_pointer(tmp_path / "active", meta=meta)
    assert "card_pointer_missing" in codes(active_root)
    archived = ".atlas/tasks/archive/2026-12/01-old/prd.md"
    arch_root = _local_card_no_pointer(tmp_path / "arch", card_rel=archived, meta=meta)
    assert "card_pointer_missing" in codes(arch_root)


def test_local_card_present_pointer_must_be_tracked(tmp_path: Path) -> None:
    """本地卡自带指针存在分支不变：指针未 git add 仍单报指针未跟踪。"""
    root = _local_card_no_pointer(tmp_path, meta={})
    write(root, POINTER, "# 指针\n\n- acs: AC-HOME-001\n")
    errors, _ = card.validate(root, today=PASS_DATE)
    assert [e["code"] for e in errors] == ["card_untracked"]
    assert any(e["code"] == "card_untracked" and "指针未被 git 跟踪" in e["message"]
               for e in errors)


def test_local_card_with_pointer_keeps_acs_rules(tmp_path: Path) -> None:
    """本地卡自带已跟踪指针时，方案层 AC 越界与 none 右集判据保持原样。"""
    root = _local_card_no_pointer(tmp_path, meta={})
    write(root, POINTER, "# 指针\n\n- acs: AC-SOLUTION-001\n")
    write(root, CARD, "atlas-acceptance: AC-SOLUTION-002\n\n" + MINIMAL_CONFIRMED)
    _commit(root, "pointer acs rules")
    assert "card_acceptance_out_of_scope" in codes(root)
    write(root, CARD, "atlas-acceptance: none（reason=重构；owner=@a；due=2027-12-31）\n\n"
          + MINIMAL_CONFIRMED)
    _commit(root, "none illegal")
    assert "card_none_illegal" in codes(root)


def test_local_card_without_pointer_keeps_domain_and_confirmed_gates(tmp_path: Path) -> None:
    """本地卡无指针不豁免域级 AC 真实性与 Confirmed 证据表判据。"""
    absent_root = _local_card_no_pointer(
        tmp_path / "absent", acceptance="atlas-acceptance: AC-HOME-987", meta={})
    assert "card_acceptance_absent" in codes(absent_root)
    no_conf_root = _local_card_no_pointer(
        tmp_path / "noconf", meta={}, confirmed="## 六、Confirmed\n\n无表。\n")
    assert "confirmed_columns_missing" in codes(no_conf_root)
