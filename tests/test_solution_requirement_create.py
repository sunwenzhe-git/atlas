#!/usr/bin/env python3
"""RFC-20261222-02：`solution requirement create`、清单行级回填、check 判据与检查面。"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

SCRIPT = PKG_ROOT / "scripts" / "atlas_solution.py"
WF_SCRIPT = PKG_ROOT / "scripts" / "atlas_workflow.py"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load("_sol_req_core", "_support/solution.py")
task_core = _load("_sol_req_task", "_support/solution_task.py")
card_validator = _load("_sol_req_card", "validators/validate_task_card.py")


def run_cli(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=60)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def make_member(root: Path, name: str, *, assets: str = "product",
                config_text: str | None = None) -> Path:
    member = root / name
    member.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=member, check=True)
    (member / "atlas.config.yaml").write_text(
        config_text if config_text is not None else
        f"version: 1\nlayout:\n  assets_root: {assets}\n", encoding="utf-8")
    facts = member / assets / "facts"
    facts.mkdir(parents=True)
    (facts / "facts.md").write_text("# facts\n", encoding="utf-8")
    (member / ".atlas" / "spec" / "structure").mkdir(parents=True)
    (member / ".atlas" / "spec" / "structure" / "_meta.json").write_text("{}", encoding="utf-8")
    return member


def make_root_manifest(root: Path, req_lines: str) -> Path:
    (root / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    text = (
        "version: 2\nsolution: demo\nmode: federated\n"
        "definition:\n  domain: solution\n  path: product/facts/solution-facts.md\n"
        "acceptance_cutover: 2027-03-31\nmin_atlas: 0.4.0\ncontracts: []\n"
        "members:\n"
        "  - name: web\n    path: web\n    assets: member\n    kind: frontend\n"
        "  - name: api\n    path: api\n    assets: member\n    kind: frontend\n"
        "requirements:\n# 注释保留\n" + req_lines
    )
    root.mkdir(parents=True, exist_ok=True)
    (root / "product" / "facts").mkdir(parents=True, exist_ok=True)
    (root / "product" / "facts" / "solution-facts.md").write_text(
        "# solution\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
        "| AC-SOLUTION-001 | G | R-1 |\n", encoding="utf-8")
    path = root / "atlas.solution.yaml"
    path.write_text(text, encoding="utf-8")
    return path


TWO_MEMBER_REQS = (
    "  - member: api\n"
    "    id: REQ-001\n"
    "    task_slug: req-001-api\n"
    "    acs: AC-SOLUTION-001\n"
    "  - acs: AC-SOLUTION-001\n"
    "    id: REQ-001\n"
    "    member: web\n"
    "    task_slug: req-001-web\n"
    "    scope: 旧 scope\n"
)


def test_requirement_create_cli_dry_run_apply_backfill_and_manifest_bytes(tmp_path: Path) -> None:
    """**M362**：摘 `solution requirement create` 清单行级回填（多成员 `(id,member)` 定位）/scope 替换/幂等 backfill ⇒ 本钉红。"""
    make_member(tmp_path, "web")
    make_member(tmp_path, "api")
    manifest = make_root_manifest(tmp_path, TWO_MEMBER_REQS)
    old_text = manifest.read_text(encoding="utf-8")
    slice_web = tmp_path / "slice-web.md"
    slice_web.write_text("- 实现 AC-WEB-001 登录\n", encoding="utf-8")

    dry = run_cli(tmp_path, "requirement", "create", "--id", "REQ-001",
                  "--text", "- 父完整需求一\n- 父完整需求二",
                  "--member", f"web=@{slice_web.name}",
                  "--member", "api=- 实现 AC-API-001 接口",
                  "--json")
    assert dry.returncode == 0, dry.stderr
    dry_payload = json.loads(dry.stdout)
    assert dry_payload["status"] == "ok" and dry_payload["id"] == "REQ-001"
    assert dry_payload["parent_root"] == "product/requirements/REQ-001"
    assert dry_payload["manifest_changed"] is True and dry_payload["written"] is False
    assert [m["action"] for m in dry_payload["members"]] == ["create", "create"]
    assert manifest.read_text(encoding="utf-8") == old_text
    assert not (tmp_path / "product" / "requirements").exists()
    assert not (tmp_path / "web" / "product" / "requirements").exists()

    applied = run_cli(tmp_path, "requirement", "create", "--id", "REQ-001",
                      "--text", "- 父完整需求一\n- 父完整需求二",
                      "--member", f"web=@{slice_web.name}",
                      "--member", "api=- 实现 AC-API-001 接口",
                      "--apply", "--json")
    assert applied.returncode == 0, applied.stdout + applied.stderr
    payload = json.loads(applied.stdout)
    assert payload["written"] is True and payload["manifest_changed"] is True
    assert [m["requirement_root"] for m in payload["members"]] == [
        "product/requirements/req-001-api", "product/requirements/req-001-web"]

    parent = tmp_path / "product" / "requirements" / "REQ-001"
    from _support.workflow_plan import read_requirement_fields
    pfields = read_requirement_fields(parent)
    assert pfields["类型"] == "初始需求" and pfields["状态"] == "候选"
    assert "父完整需求一" in (parent / "requirement.md").read_text(encoding="utf-8")
    pitems = (parent / "items.md").read_text(encoding="utf-8")
    assert "| R-01 | — | — | 父完整需求一 |" in pitems
    assert "条目总数：2" in pitems

    web_root = tmp_path / "web" / "product" / "requirements" / "req-001-web"
    wfields = read_requirement_fields(web_root)
    assert wfields["类型"] == "跨仓子需求" and wfields["状态"] == "候选"
    assert wfields["跨仓来源"] == "demo#REQ-001"
    assert "| R-01 | — | — | 实现 AC-WEB-001 登录 |" in (
        web_root / "items.md").read_text(encoding="utf-8")
    api_root = tmp_path / "api" / "product" / "requirements" / "req-001-api"
    assert read_requirement_fields(api_root)["跨仓来源"] == "demo#REQ-001"

    new_text = manifest.read_text(encoding="utf-8")
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()
    # 目标行：web scope → requirement_root；api task_slug 后插入；其余行逐字节一致
    assert "    requirement_root: product/requirements/req-001-web" in new_lines
    assert "    scope: 旧 scope" not in new_lines
    assert "    requirement_root: product/requirements/req-001-api" in new_lines
    cleaned_old = [ln for ln in old_lines if "scope: 旧 scope" not in ln]
    cleaned_new = [ln for ln in new_lines
                   if "requirement_root:" not in ln]
    assert cleaned_new == cleaned_old
    assert "# 注释保留" in new_text
    parsed = core.parse_manifest_text(new_text)
    rows = parsed["requirements"]
    assert all(not r.get("scope_present") for r in rows)
    assert [r["requirement_root"] for r in rows] == [
        "product/requirements/req-001-api", "product/requirements/req-001-web"]

    # 幂等/已完成：已有 requirement_root ⇒ 拒绝覆写
    again = run_cli(tmp_path, "requirement", "create", "--id", "REQ-001",
                    "--text", "- 父完整需求一\n- 父完整需求二",
                    "--member", f"web=@{slice_web.name}",
                    "--member", "api=- 实现 AC-API-001 接口",
                    "--apply", "--json")
    assert again.returncode == 2 and "已有 requirement_root" in again.stderr


def test_requirement_create_backfill_existing_legal_roots_identical_and_diff(
        tmp_path: Path) -> None:
    make_member(tmp_path, "web")
    make_member(tmp_path, "api")
    manifest = make_root_manifest(tmp_path, TWO_MEMBER_REQS)
    old_text = manifest.read_text(encoding="utf-8")
    args = ["requirement", "create", "--id", "REQ-001", "--text", "- 父需求",
            "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001",
            "--apply", "--json"]
    first = run_cli(tmp_path, *args)
    assert first.returncode == 0, first.stdout + first.stderr
    parent = tmp_path / "product/requirements/REQ-001"
    web_root = tmp_path / "web/product/requirements/req-001-web"
    api_root = tmp_path / "api/product/requirements/req-001-api"
    before = {p: (p / "requirement.md").read_bytes() + (p / "items.md").read_bytes()
              for p in (parent, web_root, api_root)}
    # 恢复旧清单（落点与本次计算逐字节一致）⇒ action=backfill，不覆写落点
    manifest.write_text(old_text, encoding="utf-8")
    second = run_cli(tmp_path, *args)
    assert second.returncode == 0, second.stdout + second.stderr
    payload = json.loads(second.stdout)
    assert [m["action"] for m in payload["members"]] == ["backfill", "backfill"]
    for p in (parent, web_root, api_root):
        assert (p / "requirement.md").read_bytes() + (p / "items.md").read_bytes() == before[p]
    assert "requirement_root: product/requirements/req-001-web" in manifest.read_text(
        encoding="utf-8")
    # 合法但内容不同 ⇒ 仍 backfill + WARN，不覆写落点
    web_doc = web_root / "requirement.md"
    web_doc.write_text(web_doc.read_text(encoding="utf-8") + "\n人工追加\n", encoding="utf-8")
    changed_bytes = (web_doc.read_bytes(), (web_root / "items.md").read_bytes())
    manifest.write_text(old_text, encoding="utf-8")
    third = run_cli(tmp_path, *args)
    assert third.returncode == 0, third.stdout + third.stderr
    assert "内容与本次源文本不同" in third.stderr
    assert (web_doc.read_bytes(), (web_root / "items.md").read_bytes()) == changed_bytes
    # 落点非法/冲突 ⇒ 报错不动
    manifest.write_text(old_text, encoding="utf-8")
    (web_root / "requirement.md").write_text(
        "# x\n**类型**：初始需求\n**状态**：候选\n", encoding="utf-8")
    bad = run_cli(tmp_path, *args)
    assert bad.returncode == 2 and "类型" in bad.stderr
    assert "requirement_root" not in manifest.read_text(encoding="utf-8")


def test_requirement_create_member_option_parsing_and_errors(tmp_path: Path) -> None:
    make_member(tmp_path, "web")
    make_member(tmp_path, "api")
    manifest = make_root_manifest(tmp_path, TWO_MEMBER_REQS)
    # --member 独立解析：只按第一个 = 切；值里的 =/: 不吞
    p = run_cli(tmp_path, "requirement", "create", "--id", "REQ-001",
                "--text", "- 父", "--member", "web=a=b:c", "--member", "api=- 实现 AC-API-001",
                "--dry-run", "--json")
    assert p.returncode == 0, p.stderr
    p_apply = run_cli(tmp_path, "requirement", "create", "--id", "REQ-001",
                      "--text", "- 父", "--member", "web=a=b:c",
                      "--member", "api=- 实现 AC-API-001", "--apply", "--json")
    assert p_apply.returncode == 0, p_apply.stderr
    assert "a=b:c" in (tmp_path / "web/product/requirements/req-001-web/items.md").read_text(
        encoding="utf-8")

    # 失败集合
    root2 = tmp_path / "r2"
    make_member(root2, "web")
    make_member(root2, "api")
    make_root_manifest(root2, TWO_MEMBER_REQS)
    bad_cases = [
        ["--member", "web=- 实现 AC-WEB-001"],  # 缺 api
        ["--member", "web=- x", "--member", "api=- y", "--member", "extra=z"],
        ["--member", "badformat", "--member", "api=- y"],
        ["--member", "web=@missing.md", "--member", "api=- y"],
    ]
    for extra in bad_cases:
        res = run_cli(root2, "requirement", "create", "--id", "REQ-001",
                      "--text", "- 父", *extra, "--json")
        assert res.returncode == 2, (extra, res.stdout, res.stderr)
    assert run_cli(root2, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- x", "--member", "api=- y",
                   "--dry-run", "--apply").returncode == 2
    assert run_cli(root2, "requirement", "create", "--id", "bad/id", "--text", "- 父",
                   "--member", "web=- x", "--member", "api=- y").returncode == 2


def test_requirement_create_manifest_error_matrix_and_guides(tmp_path: Path) -> None:
    cases = [
        ("slug59", "req-" + "a" * 55, "task_slug"),
        ("no_slug", "req-x", "task_slug"),
        ("dup", "req-x", "task_slug"),
    ]
    # 59 字符 task_slug 拒（58 通过另测）
    r = tmp_path / "slug59"
    make_member(r, "web")
    make_member(r, "api")
    make_root_manifest(r, (
        "  - id: REQ-001\n    member: web\n    task_slug: " + "a" * 59 + "\n"
        "    acs: AC-SOLUTION-001\n"
        "  - id: REQ-001\n    member: api\n    task_slug: req-001-api\n"
        "    acs: AC-SOLUTION-001\n"))
    res = run_cli(r, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                  "--member", "web=- x", "--member", "api=- y")
    assert res.returncode == 2 and "task_slug" in res.stderr
    # 重复 (member, task_slug)
    r2 = tmp_path / "dup"
    make_member(r2, "web")
    make_member(r2, "api")
    make_root_manifest(r2, TWO_MEMBER_REQS + (
        "  - id: REQ-002\n    member: web\n    task_slug: req-001-web\n"
        "    acs: AC-SOLUTION-001\n    requirement_root: product/requirements/x\n"))
    res2 = run_cli(r2, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001")
    assert res2.returncode == 2 and "task_slug" in res2.stderr
    # scope 行带行内注释 / 引号 ⇒ 拒写
    r3 = tmp_path / "comment"
    make_member(r3, "web")
    make_member(r3, "api")
    make_root_manifest(r3, TWO_MEMBER_REQS.replace("scope: 旧 scope", "scope: 旧 scope  # 注释"))
    res3 = run_cli(r3, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001")
    assert res3.returncode == 2 and "注释" in res3.stderr
    assert not (r3 / "product/requirements/REQ-001").exists()
    # scope ≥2 行
    r4 = tmp_path / "scope2"
    make_member(r4, "web")
    make_member(r4, "api")
    make_root_manifest(r4, TWO_MEMBER_REQS + "    scope: 第二条\n")
    res4 = run_cli(r4, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001")
    assert res4.returncode == 2 and "scope" in res4.stderr
    # 成员缺 config / 坏 layout ⇒ 指引 atlas init
    r5 = tmp_path / "nocfg"
    make_member(r5, "web")
    make_member(r5, "api")
    (r5 / "api" / "atlas.config.yaml").unlink()
    make_root_manifest(r5, TWO_MEMBER_REQS)
    res5 = run_cli(r5, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001")
    assert res5.returncode == 2 and "atlas init" in res5.stderr
    r6 = tmp_path / "badcfg"
    make_member(r6, "web", config_text="version: 1\n")
    make_member(r6, "api")
    make_root_manifest(r6, TWO_MEMBER_REQS)
    res6 = run_cli(r6, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001")
    assert res6.returncode == 2 and "atlas init" in res6.stderr
    # 目标落点已存在且非法/冲突
    r7 = tmp_path / "exists"
    make_member(r7, "web")
    make_member(r7, "api")
    make_root_manifest(r7, TWO_MEMBER_REQS)
    (r7 / "web/product/requirements/req-001-web").mkdir(parents=True)
    res7 = run_cli(r7, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                   "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001")
    assert res7.returncode == 2 and "非法" in res7.stderr


def test_manifest_backfill_unit_rules_and_crlf(tmp_path: Path) -> None:
    text = (
        "version: 2\nsolution: demo\nmode: federated\ncontracts: []\n"
        "requirements:\n"
        "  - member: web\n    id: REQ-001\n    task_slug: s-web\n"
        "    scope: old\n    acs: AC-SOLUTION-001\n"
        "  - id: REQ-001\n    member: api\n    task_slug: s-api\n"
        "    acs: AC-SOLUTION-001\n"
    )
    new, notes = core.apply_manifest_requirement_roots(
        text, [("REQ-001", "web", "product/requirements/s-web"),
               ("REQ-001", "api", "product/requirements/s-api")])
    assert "requirement_root: product/requirements/s-web" in new
    assert "requirement_root: product/requirements/s-api" in new
    assert "scope: old" not in new
    assert new.splitlines()[0] == "version: 2"
    core.verify_manifest_requirement_backfill(
        text, new, [("REQ-001", "web", "product/requirements/s-web"),
                    ("REQ-001", "api", "product/requirements/s-api")])
    # CRLF 保字节
    crlf = text.replace("\n", "\r\n")
    new_crlf, _ = core.apply_manifest_requirement_roots(
        crlf, [("REQ-001", "web", "product/requirements/s-web")])
    assert "\n" not in new_crlf.replace("\r\n", "")
    # 已有 root 拒写 / scope 注释 / scope≥2 / task_slug 0/2 / 块不唯一
    for mutated, fragment in [
        (text.replace("    task_slug: s-api\n", "    task_slug: s-api\n"
                        "    requirement_root: old\n"), "已有 requirement_root"),
        (text.replace("    task_slug: s-api\n", "    task_slug: s-api\n"
                        "    scope: 'old'\n"), "行内注释或引号"),
        (text.replace("    task_slug: s-api\n", "    task_slug: s-api\n"
                        "    scope: old\n    scope: two\n"), "scope"),
        (text.replace("    task_slug: s-api\n", ""), "task_slug"),
        (text.replace("    task_slug: s-api\n", "    task_slug: s-api\n    task_slug: s-api2\n"),
         "task_slug"),
    ]:
        with pytest.raises(core.SolutionError, match=fragment):
            core.apply_manifest_requirement_roots(
                mutated, [("REQ-001", "api", "product/requirements/s-api")])
    with pytest.raises(core.SolutionError, match="定位不唯一|0 条"):
        core.apply_manifest_requirement_roots(
            text, [("REQ-999", "web", "product/requirements/x")])
    # 写后复解析不一致 ⇒ 拒
    with pytest.raises(core.SolutionError):
        core.verify_manifest_requirement_backfill(
            text, new.replace("solution: demo", "solution: other"),
            [("REQ-001", "web", "product/requirements/s-web"),
             ("REQ-001", "api", "product/requirements/s-api")])


def _layer_fixture(tmp_path: Path) -> tuple[Path, dict]:
    root = tmp_path
    make_member(root, "web")
    make_root_manifest(root, (
        "  - id: REQ-001\n    member: web\n    task_slug: req-001-web\n"
        "    acs: AC-SOLUTION-001\n"
        "    requirement_root: product/requirements/req-001-web\n"))
    parent = root / "product/requirements/REQ-001"
    parent.mkdir(parents=True)
    (parent / "requirement.md").write_text(
        "# p\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    (parent / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | — | — | x |\n\n条目总数：1\n",
        encoding="utf-8")
    mreq = root / "web/product/requirements/req-001-web"
    mreq.mkdir(parents=True)
    (mreq / "requirement.md").write_text(
        "# m\n**类型**：跨仓子需求\n**状态**：已确认\n**跨仓来源**：demo#REQ-001\n",
        encoding="utf-8")
    (mreq / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | — | — | x |\n\n条目总数：1\n",
        encoding="utf-8")
    data = core.load_manifest(root)
    return root, data


def _codes(root: Path, data: dict) -> list[str]:
    return [f["code"] for f in core.validate_requirement_layer(root, data)]


def test_requirement_layer_check_codes(tmp_path: Path) -> None:
    """**M364**：摘 `solution check` 父/成员落点/scope/类型来源/末段/唯一/id·task_slug 语法 FAIL 判据 ⇒ 本钉红。"""
    root, data = _layer_fixture(tmp_path)
    assert _codes(root, data) == []
    import copy
    base = copy.deepcopy(data)

    def with_row(**changes):
        d = copy.deepcopy(base)
        d["requirements"][0].update(changes)
        return _codes(root, d)

    assert "scope_deprecated" in with_row(scope_present=True)
    assert "requirement_root_missing" in with_row(requirement_root=None)
    assert "requirement_id_invalid" in with_row(id="bad/id")
    assert "task_slug_invalid" in with_row(task_slug="a" * 59)
    dup = copy.deepcopy(base)
    dup["requirements"].append(copy.deepcopy(base["requirements"][0]))
    dup["requirements"][1]["id"] = "REQ-002"
    assert "task_slug_duplicate" in _codes(root, dup)
    assert "requirement_root_invalid" in with_row(requirement_root="product/requirements/other")
    assert "requirement_root_invalid" in with_row(requirement_root="/abs/path")
    # 改类型 / 来源
    mdoc = root / "web/product/requirements/req-001-web/requirement.md"
    original = mdoc.read_text(encoding="utf-8")
    mdoc.write_text(original.replace("跨仓子需求", "初始需求"), encoding="utf-8")
    assert "requirement_type_invalid" in _codes(root, base)
    mdoc.write_text(original.replace("demo#REQ-001", "other#REQ-001"), encoding="utf-8")
    assert "requirement_source_mismatch" in _codes(root, base)
    mdoc.write_text(original, encoding="utf-8")
    # 父落点缺失 / 非法 / 候选 WARN / 成员缺席不误判
    parent = root / "product/requirements/REQ-001"
    pdoc = parent / "requirement.md"
    ptext = pdoc.read_text(encoding="utf-8")
    pdoc.write_text(ptext.replace("**状态**：已确认", "**状态**：候选"), encoding="utf-8")
    findings = core.validate_requirement_layer(root, base)
    warn = [f for f in findings if f["level"] == "WARN"]
    assert any(f["code"] == "awaiting_confirmation" for f in warn)
    pdoc.write_text(ptext.replace("初始需求", "缺陷"), encoding="utf-8")
    assert "parent_requirement_invalid" in _codes(root, base)
    import shutil as _shutil
    _shutil.rmtree(parent)
    assert "parent_requirement_missing" in _codes(root, base)
    absent = copy.deepcopy(base)
    (root / "web").rename(root / "web-away")
    try:
        codes = _codes(root, absent)
        assert "requirement_root_invalid" not in codes
    finally:
        (root / "web-away").rename(root / "web")
    # 归档唯一回落接受
    import shutil
    parent.mkdir(parents=True)
    pdoc.write_text(ptext, encoding="utf-8")
    arch_month = root / "product/requirements/archive/2026-11"
    arch_month.mkdir(parents=True)
    shutil.move(str(root / "web/product/requirements/req-001-web"),
                str(root / "web/product/requirements/archive-tmp")) if False else None
    # 成员仓归档回落
    m_month = root / "web/product/requirements/archive/2026-11"
    m_month.mkdir(parents=True)
    original_member = root / "web/product/requirements/req-001-web"
    shutil.move(str(original_member), str(m_month / "req-001-web"))
    assert "requirement_root_invalid" not in _codes(root, base)


def test_check_cli_new_semantics_exit_codes_and_guide(tmp_path: Path) -> None:
    root, data = _layer_fixture(tmp_path)
    # 残留 scope ⇒ check exit1（FAIL）
    manifest = root / "atlas.solution.yaml"
    manifest.write_text(manifest.read_text(encoding="utf-8").replace(
        "    requirement_root: product/requirements/req-001-web\n",
        "    scope: 旧字段\n"), encoding="utf-8")
    res = run_cli(root, "check", "--json")
    assert res.returncode == 1, res.stdout + res.stderr
    report = json.loads(res.stdout)
    assert any(e["code"] == "scope_deprecated" for e in report["errors"])
    assert any(e["code"] == "requirement_root_missing" for e in report["errors"])
    # 残留 scope 清单走 lock --update 前置新语义校验 ⇒ 拒写锁
    lock = run_cli(root, "lock", "--update")
    assert lock.returncode == 2
    assert "前置新语义校验 FAIL" in lock.stderr
    assert not (root / "atlas.solution.lock.json").exists()
    # SolutionError 渲染固定迁移指引块（parse 错误 exit2 不裸栈）
    bad = root / "bad"
    bad.mkdir()
    (bad / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: federated\nunknown_key: x\n", encoding="utf-8")
    res_bad = run_cli(bad, "check")
    assert res_bad.returncode == 2
    err = res_bad.stdout + res_bad.stderr
    assert "迁移指引" in err and "atlas solution requirement create" in err
    # requirement create 捕获 SolutionError 同样渲染指引
    (bad / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: federated\nmembers:\n  - name: web\n"
        "    path: web\n    assets: member\nrequirements:\n  - id: REQ-1\n"
        "    member: web\n    task_slug: s\n    scope: x\n    requirement_root: p\n",
        encoding="utf-8")
    (bad / "web").mkdir()
    res_bad2 = run_cli(bad, "requirement", "create", "--id", "REQ-1", "--text", "- x",
                       "--member", "web=- x")
    assert res_bad2.returncode == 2
    assert "迁移指引" in res_bad2.stdout + res_bad2.stderr


def test_solution_root_workflow_plan_and_run_rejected(tmp_path: Path) -> None:
    (tmp_path / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    for args in (
        ["plan", "--unit", "T-1", "--requirement", "x"],
        ["plan", "--unit", "T-1", "--requirement", "x", "--dry-run"],
        ["run", "--unit", "T-1", "--requirement", "x"],
        ["run", "--unit", "T-1", "--dry-run"],
    ):
        res = subprocess.run([sys.executable, str(WF_SCRIPT), "--root", str(tmp_path), *args],
                             capture_output=True, text=True, timeout=60)
        assert res.returncode == 2, (args, res.stdout, res.stderr)
        assert "solution 根" in res.stderr
        assert "atlas solution task create --requirement" in res.stderr
    assert not (tmp_path / ".atlas/tasks").exists()


def test_validate_task_card_custom_assets_root_subdir_ac(tmp_path: Path) -> None:
    root = tmp_path
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs/product\n", encoding="utf-8")
    facts = root / "docs/product/facts/domains/web-facts.md"
    facts.parent.mkdir(parents=True)
    facts.write_text(
        "# web\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
        "| AC-WEB-001 | Given | R-001 |\n", encoding="utf-8")
    card = root / ".atlas/tasks/01-demo"
    card.mkdir(parents=True)
    (card / "task.json").write_text(json.dumps({
        "id": "01-demo", "title": "demo", "status": "todo",
        "requirement_root": "docs/product/requirements/demo",
    }), encoding="utf-8")
    (card / "solution.md").write_text(
        "# 指针\n- requirement_root: docs/product/requirements/demo\n- acs: AC-WEB-001\n",
        encoding="utf-8")
    (card / "prd.md").write_text(
        "# 任务需求卡 — demo\n\n"
        "**任务编号**：`01-demo`  \n**前置依赖**：`无`  \n**影响业务域**：`web`\n\n"
        "<!-- ATLAS:START -->\natlas-acceptance: AC-WEB-001\n<!-- ATLAS:END -->\n\n"
        "## 1. 任务背景与目标\n指针\n\n"
        "## 2. 确认口径与证据台账 (Confirmed)\n\n"
        "| 确认项 | 确认口径 | 证据状态 | 证据指针 |\n|---|---|---|---|\n"
        "| 验收基准 AC-WEB-001 | 满足 | verified | review.json |\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init")
    errors, _warnings = card_validator.validate(root)
    assert not any(e["code"] == "card_acceptance_absent" for e in errors), errors


def test_requirement_create_human_output_submission_guidance(tmp_path: Path) -> None:
    make_member(tmp_path, "web")
    make_member(tmp_path, "api")
    make_root_manifest(tmp_path, TWO_MEMBER_REQS)
    res = run_cli(tmp_path, "requirement", "create", "--id", "REQ-001", "--text", "- 父",
                  "--member", "web=- 实现 AC-WEB-001", "--member", "api=- 实现 AC-API-001",
                  "--apply")
    assert res.returncode == 0, res.stdout + res.stderr
    out = res.stdout
    assert "提交指引" in out
    assert "git add product/requirements/req-001-web/requirement.md" in out or \
           "git add product/requirements/req-001-web/requirement.md" in out
    assert "atlas solution check" in out
    assert "atlas solution lock --update" in out
    assert "atlas solution check --strict" in out


def test_solution_parent_increment_change_bug_close_and_check(tmp_path: Path, monkeypatch) -> None:
    """RFC-20261228-02：父需求增量 change/bug/close、source.mode=solution 文档回推与 solution check 校验。"""
    import argparse
    from _support import bug_backflow as bf
    from _support import bug_record as br
    from _support import fact_writeback as fw
    from scripts import atlas_bug as ab
    root, data = _layer_fixture(tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    _git(root, "add", "atlas.solution.yaml", "product")
    _git(root, "commit", "-qm", "init")
    # 候选态父需求拒绝挂增量
    parent_doc = root / "product/requirements/REQ-001/requirement.md"
    orig_parent = parent_doc.read_text(encoding="utf-8")
    parent_doc.write_text(orig_parent.replace("**状态**：已确认", "**状态**：候选"), encoding="utf-8")
    bad_cand = run_cli(root, "requirement", "change", "--requirement", "REQ-001",
                       "--id", "CHG-20261228-01", "--related", "REQ-001#R-01",
                       "--text", "变更正文", "--apply")
    assert bad_cand.returncode == 2
    parent_doc.write_text(orig_parent, encoding="utf-8")
    # dry-run 零写盘
    dry = run_cli(root, "requirement", "change", "--requirement", "REQ-001",
                  "--id", "CHG-20261228-01", "--related", "REQ-001#R-01",
                  "--text", "**变更原因**：调整跨仓边界\n\n更新边界说明。",
                  "--member-ref", "web=abc1234", "--dry-run")
    assert dry.returncode == 0, dry.stdout + dry.stderr
    assert not (root / "product/requirements/REQ-001/changes/CHG-20261228-01").exists()
    # apply 创建变更节点（source.mode=solution）
    chg = run_cli(root, "requirement", "change", "--requirement", "REQ-001",
                  "--id", "CHG-20261228-01", "--related", "REQ-001#R-01",
                  "--text", "**变更原因**：调整跨仓边界\n\n更新边界说明。",
                  "--member-ref", "web=abc1234", "--apply")
    assert chg.returncode == 0, chg.stdout + chg.stderr
    node = root / "product/requirements/REQ-001/changes/CHG-20261228-01"
    rec = br.read_record(node)
    assert rec is not None and rec["source"]["mode"] == "solution"
    assert "web | abc1234" in (node / "work/变更请求.md").read_text(encoding="utf-8")
    # 非法 --member-ref 成员拒绝
    bad_ref = run_cli(root, "requirement", "bug", "--requirement", "REQ-001",
                      "--id", "BUG-20261228-01", "--related", "REQ-001#R-01",
                      "--text", "缺陷说明", "--member-ref", "ghost=deadbeef", "--apply")
    assert bad_ref.returncode == 2
    # 创建缺陷节点并检验 solution check 暂无 FAIL
    bug = run_cli(root, "requirement", "bug", "--requirement", "REQ-001",
                  "--id", "BUG-20261228-01", "--related", "REQ-001#R-01",
                  "--text", "缺陷说明", "--apply")
    assert bug.returncode == 0, bug.stdout + bug.stderr
    assert not [f for f in core.validate_requirement_layer(root, data) if f["level"] == "FAIL"]
    # 父需求已收口但有在途增量 ⇒ parent_increment_open WARN
    parent_doc.write_text(orig_parent.replace("**状态**：已确认", "**状态**：已收口"), encoding="utf-8")
    findings = core.validate_requirement_layer(root, data)
    assert any(f["code"] == "parent_increment_open" and f["level"] == "WARN" for f in findings), findings
    # 模拟文档面回推（product/adr/ 变更）进入 applied
    _git(root, "add", "atlas.solution.yaml", "product")
    _git(root, "commit", "-qm", "add increments")
    adr = root / "product/adr/0001-boundary.md"
    adr.parent.mkdir(parents=True, exist_ok=True)
    adr.write_text(
        "---\nstatus: accepted\ndate: 2026-12-28\n---\n\n"
        "# 0001. 跨仓边界\n\n## Context\n\n跨仓。\n\n## Decision\n\n更新边界。\n\n## Consequences\n\n一致。\n",
        encoding="utf-8")
    _git(root, "add", "product/adr/0001-boundary.md")
    monkeypatch.setattr(bf, "run_validators", lambda *a, **k: [])
    monkeypatch.setattr(ab, "run_validators", lambda *a, **k: [])
    rc_bf = ab.run(argparse.Namespace(
        action="run", slug=None, unit="REQ-001/changes/CHG-20261228-01",
        kind="需求变更", requirement=None, report=None, stage=None, from_=None,
        root_cause=None, decision_file=None, commit=None, pr=None, target=None,
        legacy=False, auto_stage=False, dry_run=False, json=True,
    ), root)
    assert rc_bf == 0
    assert br.read_record(node)["backflow_status"] == "applied"
    assert br.read_record(node)["source"]["mode"] == "solution"
    assert br.read_record(node)["source"]["implementation_files"] == []
    # 未重写父 requirement.md 时 close 拦下（复用 RFC-20261228-01）
    ndoc = node / "requirement.md"
    ndoc.write_text(ndoc.read_text(encoding="utf-8").replace("**状态**：候选", "**状态**：已拆"), encoding="utf-8")
    blocked = run_cli(root, "requirement", "close", "--requirement", "REQ-001",
                      "--id", "CHG-20261228-01", "--apply")
    assert blocked.returncode == 1
    assert "base_rewrite_required" in blocked.stderr
    # 重写父 requirement.md 并附 sha256 marker 后 close 成功并入 items.md
    sha = fw.change_doc_sha256(ndoc)
    parent_doc.write_text(
        parent_doc.read_text(encoding="utf-8").rstrip("\n")
        + f"\n\n更新跨仓边界说明。\n\n<!-- atlas:merged-change:CHG-20261228-01 sha256:{sha} -->\n",
        encoding="utf-8")
    closed = run_cli(root, "requirement", "close", "--requirement", "REQ-001",
                     "--id", "CHG-20261228-01", "--apply")
    assert closed.returncode == 0, closed.stdout + closed.stderr
    assert "已收口" in ndoc.read_text(encoding="utf-8")
    assert "R-02" in (root / "product/requirements/REQ-001/items.md").read_text(encoding="utf-8")
    # 损坏节点 record.json ⇒ solution check 与 lock --update 同步阻断
    bug_node = root / "product/requirements/REQ-001/bugs/BUG-20261228-01"
    (bug_node / "record.json").unlink()
    codes = _codes(root, data)
    assert "parent_increment_invalid" in codes
    assert "parent_increment_record_invalid" not in codes  # 缺失不双报
    (bug_node / "record.json").write_text("{bad json", encoding="utf-8")
    assert "parent_increment_record_invalid" in _codes(root, data)
    # 锁更新同步被阻断
    lock_res = run_cli(root, "lock", "--update")
    assert lock_res.returncode == 2


def test_solution_mode_rejects_spoof_and_non_markdown_writeback(tmp_path: Path) -> None:
    """防伪造：空/非 federated atlas.solution.yaml 不可冒充 solution 根；YAML 拒追加变更记录。"""
    from _support import bug_backflow as bf
    from _support import bug_record as br
    # 空文件不可冒充 federated solution 根
    (tmp_path / "atlas.solution.yaml").write_text("", encoding="utf-8")
    assert not br.is_federated_solution_root(tmp_path)
    # 非 federated 模式不可冒充
    (tmp_path / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: unified\nmembers: []\n", encoding="utf-8")
    assert not br.is_federated_solution_root(tmp_path)
    # 拒绝向 YAML 追加 Markdown 变更记录表格
    yaml_path = tmp_path / "atlas.solution.yaml"
    with pytest.raises(bf.BackflowError, match="禁止向非 Markdown 文件追加变更记录表格"):
        bf._bump_version_and_change(yaml_path, "CHG-20261228-01", "dec-1", "需求变更")
    # 静态 validate_record 对历史 solution applied 记录不回溯打红磁盘哈希
    (tmp_path / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    node = tmp_path / "product/requirements/REQ-001/changes/CHG-20261228-01"
    (node / "work").mkdir(parents=True)
    report_bytes = b"# report\n"
    (node / "work/变更请求.md").write_bytes(report_bytes)
    rec = br.new_record("CHG-20261228-01", "REQ-001#R-01", "prod",
                        br.sha256_bytes(report_bytes),
                        report_path="work/变更请求.md", source_mode="solution")
    rec["backflow_status"] = "applied"
    rec["root_cause"] = "历史变更"
    rec["impact"] = [{"id": "i1", "conflict_id": None, "kind": "prd",
                      "target": "atlas.solution.yaml#L1", "evidence": "e", "action": "confirmed"}]
    rec["documents"] = [{"path": "atlas.solution.yaml", "action": "confirmed",
                         "version": {"supported": False, "before": None, "after": None},
                         "change_ref": None, "before_sha256": "b" * 64, "after_sha256": "c" * 64}]
    br.refresh_hashes(rec)
    assert br.validate_record(rec, requirement_root=node, root=tmp_path) == []
    # 但 write_record 在跃迁为 applied 时必须拦截磁盘哈希失配
    with pytest.raises(br.BugRecordError, match="哈希与磁盘不一致"):
        br.write_record(node, rec, root=tmp_path)
