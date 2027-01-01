#!/usr/bin/env python3
"""solution task：父/成员需求落点、成员 AC 推导、旧卡迁移、dry-run/幂等/status 回归测试。"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = load("_solution_task_test_core", "_support/solution.py")
task_core = load("_solution_task_test_tasks", "_support/solution_task.py")


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)


def make_member(root: Path, name: str, *, acs: tuple[str, ...] = (),
                onboarding: bool = True, custom_assets: str | None = None) -> Path:
    member = root / name
    member.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=member, check=True)
    assets = custom_assets or "product"
    (member / "atlas.config.yaml").write_text(
        f"version: 1\nlayout:\n  assets_root: {assets}\n", encoding="utf-8")
    (member / ".atlas").mkdir(parents=True, exist_ok=True)
    (member / ".atlas" / ".developer").write_text(
        "name=agent_learning\ninitialized_at=2026-11-05T00:00:00\n", encoding="utf-8")
    if onboarding:
        facts = member / assets / "facts"
        facts.mkdir(parents=True)
        (facts / "facts.md").write_text("# facts\n", encoding="utf-8")
        (member / ".atlas" / "spec" / "structure").mkdir(parents=True)
        (member / ".atlas" / "spec" / "structure" / "_meta.json").write_text("{}", encoding="utf-8")
        if acs:
            rows = "\n".join(f"| {ac} | Given / When / Then | R-001 |" for ac in acs)
            (facts / f"{name}-facts.md").write_text(
                f"# {name}\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n{rows}\n",
                encoding="utf-8")
    (member / ".atlas" / ".developer").parent.mkdir(parents=True, exist_ok=True)
    _git(member, "add", "-A")
    _git(member, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "init")
    return member


def write_req_dir(base: Path, slug: str, *, kind: str, status: str = "已确认",
                  source: str | None = None, item_text: str = "条目",
                  metadata: dict | None = None) -> Path:
    req = base / slug
    req.mkdir(parents=True, exist_ok=True)
    lines = [f"# 需求 {slug}", "", f"**类型**：{kind}", f"**状态**：{status}"]
    for k, v in (metadata or {}).items():
        lines.append(f"**{k}**：{v}")
    if source:
        lines.append(f"**跨仓来源**：{source}")
    lines += ["", "## 1. 背景与目标", "", item_text]
    (req / "requirement.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (req / "items.md").write_text(
        "# 需求条目表\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
        f"| R-01 | — | — | {item_text} |\n\n条目总数：1\n", encoding="utf-8")
    return req


def make_solution(root: Path, members=("a", "b"), requirements=None,
                  *, member_acs: dict[str, tuple[str, ...]] | None = None) -> dict:
    for name in members:
        acs = (member_acs or {"a": ("AC-WEB-001",), "b": ("AC-API-001",)}).get(name, ())
        make_member(root, name, acs=acs)
    reqs = requirements if requirements is not None else [
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api",
         "cross_repo_e2e": "none"},
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "b",
         "task_slug": "req-001-ui", "requirement_root": "product/requirements/req-001-ui"},
    ]
    core.init_solution(root, "demo", [(n, n, "fullstack") for n in members],
                       install=False, requirements=reqs)
    prd = root / "product" / "facts" / "solution-facts.md"
    prd.write_text(
        "# solution\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
        "| AC-SOLUTION-001 | Given / When / Then | SOLUTION-R-001 |\n",
        encoding="utf-8",
    )
    write_req_dir(root / "product" / "requirements", "REQ-001",
                  kind="初始需求", status="已确认")
    for req in reqs:
        member_dir = root / req["member"]
        assets = req["requirement_root"].split("/", 1)[0]
        write_req_dir(member_dir / assets / "requirements", req["task_slug"],
                      kind="跨仓子需求", status="已确认",
                      source=f"demo#{req['id']}",
                      item_text=f"实现 { (member_acs or {'a':('AC-WEB-001',), 'b':('AC-API-001',)}).get(req['member'], ('AC-WEB-001',))[0] }")
    return core.load_manifest(root)


def test_dry_run_zero_write(tmp_path: Path) -> None:
    data = make_solution(tmp_path)
    result = task_core.create_tasks(tmp_path, data, "REQ-001", apply=False)
    assert result["apply"] is False
    assert len(result["plans"]) == 2
    assert all(p["action"] == "create" for p in result["plans"])
    assert not list((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json"))


def test_apply_creates_requirement_mode_tasks_without_start(tmp_path: Path) -> None:
    """**M363**：摘 `solution task create` 成员 AC 过滤/状态门/来源校验/旧卡 migrate 守卫 ⇒ 本钉红。"""
    data = make_solution(tmp_path)
    result = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    assert len(result["done"]) == 2
    expected_acs = {"a": ["AC-WEB-001"], "b": ["AC-API-001"]}
    for name in ("a", "b"):
        task_dirs = [p for p in (tmp_path / name / ".atlas" / "tasks").iterdir()
                     if (p / "task.json").is_file()]
        assert len(task_dirs) == 1
        task = task_dirs[0]
        payload = json.loads((task / "task.json").read_text(encoding="utf-8"))
        assert payload["meta"]["solution"] == "demo"
        assert payload["meta"]["requirement"] == "REQ-001"
        assert payload["meta"]["member"] == name
        assert payload["assignee"] == "agent_learning"
        assert payload["requirement_root"] == f"product/requirements/req-001-{'api' if name == 'a' else 'ui'}"
        assert payload["acs"] == expected_acs[name]
        assert "AC-SOLUTION-001" not in payload["acs"]
        assert (task / "solution.md").is_file()
        pointer = (task / "solution.md").read_text(encoding="utf-8")
        assert f"- requirement_root: {payload['requirement_root']}" in pointer
        assert f"- acs: {','.join(expected_acs[name])}" in pointer
        assert "scope:" not in pointer
        assert (task / "implement.jsonl").read_text(encoding="utf-8").strip()
        assert (task / "check.jsonl").read_text(encoding="utf-8").strip()
        assert "唯一住址" in (task / "prd.md").read_text(encoding="utf-8")
        assert "| ID | 来源 |" in (task / "requirement-items.md").read_text(encoding="utf-8")
        # RFC-20270101-01 子案 A：成员仓单卡同样预填本节点条目（与根仓同形）
        import re
        member_items = re.findall(r"^\| (R-\d+) \|", (task / "requirement-items.md").read_text(
            encoding="utf-8"), re.M)
        assert member_items, (task / "requirement-items.md").read_text(encoding="utf-8")
        member_cov = (task / "coverage-matrix.md").read_text(encoding="utf-8")
        assert all(f"| {eid} | UNRESOLVED |" in member_cov for eid in member_items)
        assert "coverage-matrix.md" in [p.name for p in task.iterdir()]
        assert not (tmp_path / name / ".atlas" / "active").exists()


def test_missing_parent_ac_preflight(tmp_path: Path) -> None:
    data = make_solution(tmp_path, requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-999"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], members=("a",))
    with pytest.raises(task_core.TaskError, match="AC 定义行"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)


def test_missing_member_ac_fails_closed(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    # 覆盖成员落点正文，去掉 AC 提及
    req = tmp_path / "a" / "product" / "requirements" / "req-001-api"
    (req / "requirement.md").write_text(
        "# r\n\n**类型**：跨仓子需求\n**状态**：已确认\n**跨仓来源**：demo#REQ-001\n",
        encoding="utf-8")
    (req / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | — | — | 无 AC 条目 |\n\n条目总数：1\n",
        encoding="utf-8")
    with pytest.raises(task_core.TaskError, match="成员 AC"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)


def test_parent_and_member_status_gate(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    parent = tmp_path / "product" / "requirements" / "REQ-001" / "requirement.md"
    parent.write_text(parent.read_text(encoding="utf-8").replace("**状态**：已确认", "**状态**：候选"),
                      encoding="utf-8")
    with pytest.raises(task_core.TaskError, match="候选"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    parent.write_text(parent.read_text(encoding="utf-8").replace("**状态**：候选", "**状态**：已确认"),
                      encoding="utf-8")
    member_req = tmp_path / "a" / "product" / "requirements" / "req-001-api" / "requirement.md"
    member_req.write_text(
        member_req.read_text(encoding="utf-8").replace("**状态**：已确认", "**状态**：已收口"),
        encoding="utf-8")
    with pytest.raises(task_core.TaskError, match="已收口"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)


def test_member_onboarding_required(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    (tmp_path / "a" / ".atlas" / "spec" / "structure" / "_meta.json").unlink()
    with pytest.raises(task_core.TaskError, match="开户|adopt"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)


def test_custom_assets_root_member_is_supported(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "docs/product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    # 改成员布局为自定义资产根（facts/结构事实同根迁移，保持已开户）
    (tmp_path / "a" / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs/product\n", encoding="utf-8")
    (tmp_path / "a" / "docs" / "product" / "facts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "a" / "docs" / "product" / "facts" / "facts.md").write_text(
        "# facts\n", encoding="utf-8")
    (tmp_path / "a" / "docs" / "product" / "facts" / "a-facts.md").write_text(
        "# a\n| AC ID | x |\n|---|---|\n| AC-WEB-001 | x |\n", encoding="utf-8")
    write_req_dir(tmp_path / "a" / "docs" / "product" / "requirements", "req-001-api",
                  kind="跨仓子需求", status="已确认", source="demo#REQ-001",
                  item_text="实现 AC-WEB-001")
    result = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    assert result["done"][0]["action"] == "create"
    task = next((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json"))
    payload = json.loads(task.read_text(encoding="utf-8"))
    assert payload["requirement_root"] == "docs/product/requirements/req-001-api"
    assert payload["acs"] == ["AC-WEB-001"]


def test_resume_and_update(tmp_path: Path) -> None:
    data = make_solution(tmp_path)
    task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    with pytest.raises(task_core.TaskError, match="已存在"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    resumed = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, resume=True)
    assert all(p["action"] == "skip" for p in resumed["done"])
    before = [p.read_text(encoding="utf-8") for p in
              (tmp_path / "a" / ".atlas" / "tasks").glob("*/prd.md")]
    updated = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, update=True)
    assert all(p["action"] == "update" for p in updated["done"])
    after = [p.read_text(encoding="utf-8") for p in
             (tmp_path / "a" / ".atlas" / "tasks").glob("*/prd.md")]
    assert before == after


def test_status_live_and_check_warns(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    task = next((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json")).parent
    status = task_core.task_status(tmp_path, data, "REQ-001")
    row = status["requirements"][0]
    assert row["member_acs"] == ["AC-WEB-001"]
    assert row["requirement_root"] == "product/requirements/req-001-api"
    assert row["legacy_missing_root"] is False
    assert row["member_onboarding"] == "done"
    import shutil
    shutil.rmtree(task)
    status = task_core.task_status(tmp_path, data, "REQ-001")
    assert not status["ok"]
    assert any("缺失" in w for w in status["warnings"])
    checked = core.check_solution(tmp_path)
    assert any("跨仓任务" in c["check"] for c in checked["checks"])


def test_legacy_card_migrate_action_preserves_non_section1_bytes(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    task = tmp_path / "a" / ".atlas" / "tasks" / "11-11-req-001-api"
    task.mkdir(parents=True)
    old_task = {
        "id": "11-11-req-001-api", "title": "旧卡", "status": "in_progress",
        "depends_on": [], "affected_domains": ["solution"], "acs": ["AC-SOLUTION-001"],
        "created_at": "2026-11-11", "verify_attempts_tier": "常规",
        "meta": {"solution": "demo", "requirement": "REQ-001", "member": "a"},
        "assignee": "alice", "custom_governance_key": {"keep": True},
    }
    (task / "task.json").write_text(json.dumps(old_task, ensure_ascii=False, indent=2), encoding="utf-8")
    old_prd = (
        "# 任务需求卡 — 旧卡\n\n"
        "**任务编号**：`11-11-req-001-api`  \n"
        "**前置依赖**：`无`  \n"
        "**影响业务域**：`solution`\n\n"
        "<!-- ATLAS:START -->\n"
        "atlas-acceptance: AC-SOLUTION-001\n"
        "<!-- ATLAS:END -->\n\n"
        "## 1. 任务背景与目标\n旧正文\n\n"
        "## 2. 确认口径与证据台账 (Confirmed)\n\n"
        "| 确认项 | 确认口径 | 证据状态 | 证据指针 |\n|---|---|---|---|\n"
        "| 验收基准 AC-SOLUTION-001 | 满足 | pending | N/A |\n\n"
        "## 3. 变更范围与完成定义\n人工保留行\n"
    )
    (task / "prd.md").write_text(old_prd, encoding="utf-8")
    (task / "solution.md").write_text(
        "# 跨仓任务指针\n- requirement: REQ-001\n- scope: 旧 scope\n", encoding="utf-8")

    plan = task_core.create_tasks(tmp_path, data, "REQ-001", apply=False)
    assert plan["plans"][0]["action"] == "migrate"

    result = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    assert result["done"][0]["action"] == "migrate"
    new_task = json.loads((task / "task.json").read_text(encoding="utf-8"))
    assert new_task["requirement_root"] == "product/requirements/req-001-api"
    assert new_task["acs"] == ["AC-WEB-001"]
    assert new_task["status"] == "in_progress"
    assert new_task["verify_attempts_tier"] == "常规"
    assert new_task["meta"] == old_task["meta"]
    assert new_task["assignee"] == "alice"
    assert new_task["custom_governance_key"] == {"keep": True}
    prd = (task / "prd.md").read_text(encoding="utf-8")
    assert "需求正文唯一住址" in prd
    assert "人工保留行" in prd
    assert "atlas-acceptance: AC-WEB-001" in prd
    assert "验收基准 AC-WEB-001" in prd
    assert "AC-SOLUTION-001" not in prd
    items = (task / "requirement-items.md").read_text(encoding="utf-8")
    assert "| ID | 来源 |" in items
    pointer = (task / "solution.md").read_text(encoding="utf-8")
    assert "- requirement_root: product/requirements/req-001-api" in pointer
    assert "scope:" not in pointer


def test_legacy_migrate_blocked_by_parent_seal(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    task = tmp_path / "a" / ".atlas" / "tasks" / "11-11-req-001-api"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({
        "id": task.name, "title": "旧卡", "status": "todo", "depends_on": [],
        "affected_domains": [], "acs": ["AC-SOLUTION-001"], "created_at": "2026-11-11",
        "meta": {"solution": "demo", "requirement": "REQ-001", "member": "a"},
    }), encoding="utf-8")
    (task / "prd.md").write_text(
        "# x\n## 1. 任务背景与目标\n旧\n## 2. 确认口径与证据台账 (Confirmed)\n"
        "| 确认项 | 确认口径 | 证据状态 | 证据指针 |\n|---|---|---|---|\n",
        encoding="utf-8")
    seal = tmp_path / "product" / "reviews" / "apply" / "a" / f"{task.name}.seal.json"
    seal.parent.mkdir(parents=True)
    seal.write_text("{}", encoding="utf-8")
    for apply in (False, True):
        with pytest.raises(task_core.TaskError, match="已有封条.*不支持自动迁移") as err:
            task_core.create_tasks(tmp_path, data, "REQ-001", apply=apply)
        assert "seal reanchor" not in str(err.value)
    assert "requirement_root" not in json.loads((task / "task.json").read_text(encoding="utf-8"))


def test_archive_layout_is_found_and_idempotent(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    task = next((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json")).parent
    archive = tmp_path / "a" / ".atlas" / "tasks" / "archive" / "2026-11"
    archive.mkdir(parents=True)
    archived = archive / task.name
    task.rename(archived)  # 旧版归档留下 active 路径
    status = task_core.task_status(tmp_path, data, "REQ-001")
    assert not status["ok"] and not status["requirements"][0]["context"]
    with pytest.raises(task_core.TaskError, match="已存在"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    resumed = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, resume=True)
    assert resumed["done"][0]["action"] == "repair"
    for kind in ("check", "implement"):
        entry = json.loads((archived / f"{kind}.jsonl").read_text(encoding="utf-8"))
        assert tmp_path / "a" / entry["file"] == archived / "solution.md"
    assert task_core.task_status(tmp_path, data, "REQ-001")["ok"]
    updated = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, update=True)
    assert any(item["action"] == "update" for item in updated["done"])


def test_resume_repairs_missing_context(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    task = next((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json")).parent
    path = task / "check.jsonl"
    manual = (json.dumps({"file": "docs/solution.md", "reason": "跨仓任务父级指针"}).encode()
              + b'\r\n{"path":"other.md"}')
    path.write_bytes(manual)
    assert any("context" in w for w in task_core.task_status(tmp_path, data)["warnings"])
    task_core.create_tasks(tmp_path, data, "REQ-001", resume=True)
    assert path.read_bytes() == manual
    task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, resume=True)
    repaired = path.read_bytes()
    assert repaired.startswith(manual + b"\n")
    assert len(repaired.splitlines()) == 3
    again = task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, resume=True)
    assert again["done"][0]["action"] == "skip" and path.read_bytes() == repaired


def test_cross_day_slug_collision(tmp_path: Path) -> None:
    data = make_solution(tmp_path)
    d = tmp_path / "a" / ".atlas" / "tasks" / "01-01-req-001-api"
    d.mkdir(parents=True)
    (d / "task.json").write_text(
        json.dumps({"meta": {"solution": "other", "requirement": "X", "member": "a"}}),
        encoding="utf-8",
    )
    with pytest.raises(task_core.TaskError, match="task_slug 冲突"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)


def test_cli_dry_run_flag(tmp_path: Path) -> None:
    make_solution(tmp_path)
    script = PKG_ROOT / "scripts" / "atlas_solution.py"
    res = subprocess.run(
        [sys.executable, str(script), "--root", str(tmp_path),
         "task", "create", "--requirement", "REQ-001", "--dry-run"],
        capture_output=True, text=True,
    )
    assert res.returncode == 0, res.stderr
    assert "DRY-RUN" in res.stdout
    assert not list((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json"))


def test_assignee_env_overrides_developer(tmp_path: Path, monkeypatch) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api"},
    ], member_acs={"a": ("AC-WEB-001",)})
    monkeypatch.setenv("ATLAS_DEVELOPER", "alice")
    task_core.create_tasks(tmp_path, data, "REQ-001", apply=True)
    task = next((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json")).parent
    payload = json.loads((task / "task.json").read_text(encoding="utf-8"))
    assert payload["assignee"] == "alice"


def test_update_without_existing_errors(tmp_path: Path) -> None:
    data = make_solution(tmp_path)
    with pytest.raises(task_core.TaskError, match="--update"):
        task_core.create_tasks(tmp_path, data, "REQ-001", apply=True, update=True)


def test_status_unknown_requirement(tmp_path: Path) -> None:
    data = make_solution(tmp_path)
    result = task_core.task_status(tmp_path, data, "REQ-999")
    assert result["ok"] is False
    assert any("requirement 不存在" in w for w in result["warnings"])


def test_cli_task_dry_run_json(tmp_path: Path) -> None:
    make_solution(tmp_path)
    script = PKG_ROOT / "scripts" / "atlas_solution.py"
    res = subprocess.run(
        [sys.executable, str(script), "--root", str(tmp_path),
         "task", "create", "--requirement", "REQ-001", "--json"],
        capture_output=True, text=True,
    )
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["apply"] is False
    assert len(payload["plans"]) == 2
    assert all(p["requirement_root"] for p in payload["plans"])


def test_requirement_root_round_tripped(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": "REQ-001", "acs": ["AC-SOLUTION-001"], "member": "a",
         "task_slug": "req-001-api", "requirement_root": "product/requirements/req-001-api",
         "assignee": "dev"},
    ], member_acs={"a": ("AC-WEB-001",)})
    loaded = core.load_manifest(tmp_path)
    row = loaded["requirements"][0]
    assert row["requirement_root"] == "product/requirements/req-001-api"
    assert row["scope_present"] is False
    assert "scope:" not in (tmp_path / "atlas.solution.yaml").read_text(encoding="utf-8")


def test_contract_ac_reference_skips_ac_missing(tmp_path: Path) -> None:
    """§1.5 ⑦：`AC-CONTRACT-*` 不进 `ac_missing`；只有契约 AC 引用时无需方案 PRD 定义行。"""
    (tmp_path / "product" / "facts").mkdir(parents=True)
    (tmp_path / "product" / "facts" / "solution-facts.md").write_text(
        "| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
        "| `AC-SOLUTION-001` | Given | SOL-R-001 |\n", encoding="utf-8")
    data = {"requirements": [{"id": "REQ-001", "member": "web",
                              "acs": ["AC-CONTRACT-001"]}]}
    status = task_core.ac_source_status(tmp_path, data)
    assert status["state"] == "ok"
    assert status["findings"] == []
    data["requirements"][0]["acs"] = ["AC-SOLUTION-002"]
    assert [f["code"] for f in task_core.ac_source_status(
        tmp_path, data)["findings"]] == ["ac_missing"]


def test_cli_apply_creates_task_cards_from_the_real_entrypoint(tmp_path: Path) -> None:
    """R9：从真实命令行入口跑 `task create --apply`，任务卡必须落盘（#86 附三）。
    **M350**：摘掉 `scripts/atlas_solution.py` 入口包根自引导 ⇒ `-I` + cwd 非包根时
    `ModuleNotFoundError`、任务卡不落盘 ⇒ 本钉红。"""
    make_solution(tmp_path)
    script = PKG_ROOT / "scripts" / "atlas_solution.py"
    res = subprocess.run(
        [sys.executable, "-I", str(script), "--root", str(tmp_path),
         "task", "create", "--requirement", "REQ-001", "--apply"],
        capture_output=True, text=True, cwd=str(tmp_path),
    )
    assert res.returncode == 0, f"stdout={res.stdout}\nstderr={res.stderr}"
    assert "ModuleNotFoundError" not in res.stderr, res.stderr
    cards = sorted(p.name for p in (tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json"))
    assert cards, "任务卡未落盘（--apply 没生效）"
    payload = json.loads((next((tmp_path / "a" / ".atlas" / "tasks").glob("*/task.json"))).read_text(
        encoding="utf-8"))
    assert payload["meta"]["solution"] == "demo"
    assert payload["acs"] == ["AC-WEB-001"]


def test_distinct_slug_suffixes_can_be_created_long_first(tmp_path: Path) -> None:
    data = make_solution(tmp_path, members=("a",), requirements=[
        {"id": rid, "acs": ["AC-SOLUTION-001"], "member": "a", "task_slug": slug,
         "requirement_root": f"product/requirements/{slug}", "cross_repo_e2e": "none"}
        for rid, slug in [("REQ-001", "ship-api"), ("REQ-002", "api")]
    ])
    write_req_dir(tmp_path / "product/requirements", "REQ-002", kind="初始需求")
    for rid in ("REQ-001", "REQ-002"):
        result = task_core.create_tasks(tmp_path, data, rid, apply=True)
        assert result["done"][0]["action"] == "create"
