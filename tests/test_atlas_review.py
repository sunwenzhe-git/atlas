#!/usr/bin/env python3
"""`scripts/atlas_review.py` 一键编排回归（RFC-20261103-05）。

夹具 = 临时项目：最小 stack-profile（`impl_review` 指向 fixture CLI）+ 最小 PRD/E2E 资产 +
fake CLI（preview 输出 `Will review 1`；review 写 coverage.completed = src/a.ts）。

覆盖：全链 v4 / dry-run 不写盘 / preview 与 review 失败透传 / `impl_review.llm` 缺 ⇒
回落到会话执行器（issue #68）/ 会话执行器派工包 + 子代理产物复跑收口 / `--cli` 覆盖 /
delta flags / inputs 失败只 WARN / **真 CLI flag 形态锁**（对照
`shared/closeout.md` 步骤 10 的两条命令，契约改一处即红）。

变异证明（编号属本文件）：M169 去掉 `--scope-manifest` 传给 validator ⇒ 全链 FAIL；
M170 把 preview 的 `Will review` 解析删掉 ⇒ 全链 exit 2；M357（issue #112）撤掉
round ≥ 2 的前轮继承（`_inherit_prior_scope` 恒空）⇒ 增量复审封口钉红。
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from _platform import is_windows, write_py_cli_shim

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_review.py"
CLOSEOUT = PKG_ROOT / "shared" / "closeout.md"

FAKE_CLI = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
if "--preview" in args:
    if os.environ.get("FAKE_FAIL_PREVIEW"):
        sys.exit(7)
    print("Will review 1")
    sys.exit(0)
if os.environ.get("FAKE_FAIL_REVIEW"):
    sys.exit(7)
out = Path(args[args.index("--output") + 1])
out.write_text(json.dumps({
    "status": "completed",
    "summary": {"files_reviewed": 1, "comments": 0},
    "comments": [], "warnings": [],
    "manifest": {"coverage": {"completed": [{"path": "src/a.ts"}], "failed": [],
                              "waived": [], "reused": [], "selected": [{"path": "src/a.ts"}]}},
}), encoding="utf-8")
'''


def make_project(root: Path, *, llm: str | None = "fake-model", cli: str | None = None,
                  assets: bool = True, executor: str | None = None,
                  impl_review: bool = True) -> Path:
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    f = write_py_cli_shim(root, "fake_cli", FAKE_CLI)
    cli_path = cli or str(f)
    (root / "product").mkdir(parents=True, exist_ok=True)
    head = (
        "product: Demo\n"
        "origin: greenfield\n"
        "apps:\n  - name: web\n    path: src\n    kind: frontend\n    role: landing\n"
        "    stack: React\n"
        "adapters:\n  routes: null\n  api: null\n  models: null\n  tests: null\n"
        "e2e:\n  runner: node-playwright\n"
    )
    if impl_review:
        head += "impl_review:\n"
        if executor:
            head += f"  executor: {executor}\n"
        head += f"  cli: {cli_path}\n  llm: {llm if llm is not None else 'null'}\n"
    (root / "product" / "stack-profile.yaml").write_text(head, encoding="utf-8")
    if assets:
        (root / "product" / "facts").mkdir(parents=True, exist_ok=True)
        (root / "product" / "facts" / "facts.md").write_text("# PRD\n", encoding="utf-8")
        (root / "product" / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
        (root / "product" / "e2e" / "e2e-index.md").write_text("# E2E\n", encoding="utf-8")
        (root / "product" / "e2e" / "cases" / "c1.md").write_text("# case\n", encoding="utf-8")
    return root


def init_git(root: Path) -> None:
    """基线提交 + 分支名固定 `main`（范围模式 `--from main` 的夹具前提）。"""
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Atlas Test", "-c", "user.email=atlas-test@example.invalid",
                    "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Atlas Test", "-c", "user.email=atlas-test@example.invalid",
                    "commit", "-qm", "baseline"], cwd=root, check=True)
    subprocess.run(["git", "branch", "-M", "main"], cwd=root, check=True)


def run(root: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=180, env=e)


def report_dir(root: Path) -> Path:
    dirs = sorted((root / "product" / "reviews").glob("*-impl-review-U"))
    assert dirs, "未生成报告目录"
    return dirs[-1]


BASE = ("--unit", "U", "--from", "main", "--to", "HEAD", "--expected-files", "1")


def test_full_chain_writes_v4_report(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, *BASE, "--scope", "demo")
    assert p.returncode == 0, p.stdout + p.stderr
    d = report_dir(root)
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["schema_version"] == 4
    assert review["review_scope"]["files"][0]["path"] == "src/a.ts"
    for name in ("background.md", "cli.json", "scope-manifest.json", "review.json", "closure.json"):
        assert (d / name).is_file(), name
    assert "[PASS] 评审范围内容封口（v4）" in p.stdout
    assert "atlas review @" in p.stdout and "ok" in p.stdout


def test_dry_run_does_not_write(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, *BASE, "--dry-run")
    assert p.returncode == 0, p.stdout + p.stderr
    assert not (root / "product" / "reviews").exists()
    assert "$ " in p.stdout and "Will review 1" in p.stdout
    for marker in ("--preview", "--audience", "cli_review_convert.py",
                   "validate_review_report.py", "review_closure.py"):
        assert marker in p.stdout, marker


def test_preview_failure_passthrough(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, *BASE, env={"FAKE_FAIL_PREVIEW": "1"})
    assert p.returncode == 7
    assert not (root / "product" / "reviews").exists()


def test_review_failure_passthrough(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, *BASE, env={"FAKE_FAIL_REVIEW": "1"})
    assert p.returncode == 7


SESSION_REVIEW = {
    "status": "completed",
    "executor": "session-subagent",
    "summary": {"files_reviewed": 1, "comments": 0},
    "focus_questions": {
        "impact_radius": "none",
        "responsibility": "none",
        "special_cases_legacy": "none",
    },
    "comments": [], "warnings": [],
    "manifest": {"coverage": {
        "selected": [{"path": "src/a.ts"}],
        "completed": [{"path": "src/a.ts"}],
        "failed": [], "waived": [], "reused": [],
    }},
}


def test_llm_missing_falls_back_to_session(tmp_path: Path) -> None:
    """llm 缺失不再 SKIP 空洞：回落会话执行器并产派工包（issue #68）。"""
    root = make_project(tmp_path, llm=None)
    init_git(root)
    p = run(root, *BASE)
    assert p.returncode == 2, p.stdout + p.stderr
    assert "PENDING" in p.stdout and "会话执行器" in p.stdout
    d = report_dir(root)
    assert (d / "review-request.md").is_file()
    assert not (d / "review.json").exists()


def test_missing_impl_review_uses_session_executor(tmp_path: Path) -> None:
    """整段未配置 = 会话执行器，而不是 die / SKIP。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    p = run(root, *BASE)
    assert p.returncode == 2, p.stdout + p.stderr
    assert "PENDING" in p.stdout
    d = report_dir(root)
    text = (d / "review-request.md").read_text(encoding="utf-8")
    assert "fresh-context" in text and "coverage.selected" in text
    assert "cli.json" in text
    # 探索预算节（2026-11-21，W1 模板化）：预算节存在 + 禁读行 + 逃生门
    assert "## 探索预算（硬）" in text
    assert "N + 8" in text and "禁入 `product/reviews/`" in text
    assert "warnings" in text and "扩面理由" in text


def test_declared_session_executor_ignores_cli(tmp_path: Path) -> None:
    root = make_project(tmp_path, executor="session")
    init_git(root)
    p = run(root, *BASE)
    assert p.returncode == 2, p.stdout + p.stderr
    assert "PENDING" in p.stdout
    assert (report_dir(root) / "review-request.md").is_file()


def test_session_executor_completes_after_cli_json(tmp_path: Path) -> None:
    """子代理产出 cli.json 后复跑：走完转换/校验/闭环，finish 仍只认 PASS。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    p1 = run(root, *BASE)
    assert p1.returncode == 2, p1.stdout + p1.stderr
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    p2 = run(root, *BASE)
    assert p2.returncode == 0, p2.stdout + p2.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["status"] == "PASS" and review["reviewed"] == 1
    assert review["review_scope"]["files"][0]["path"] == "src/a.ts"


def test_review_reads_configured_history_with_explicit_output(tmp_path: Path) -> None:
    root = make_project(tmp_path, impl_review=False)
    (root / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    init_git(root)
    member = root / "member"
    member.mkdir()
    (member / "data").write_text("base", encoding="utf-8")
    init_git(member)
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(member, "data", "new")
    prior = root / "docs/reviews/2000-01-01-impl-review-U"
    prior.mkdir(parents=True)
    (prior / "review.json").write_text(json.dumps(
        {"review_scope": {"trees": [{"root": "."}, {"root": "member"}]}}
    ), encoding="utf-8")
    stale = root / "product/reviews/2001-01-01-impl-review-U"
    stale.mkdir(parents=True)
    (stale / "review.json").write_text(json.dumps(
        {"review_scope": {"trees": [{"root": "."}]}}
    ), encoding="utf-8")

    out = root / "custom-output"
    p = run(root, "--unit", "U", "--staged", "--out", out.name)
    assert p.returncode == 2 and "PENDING" in p.stdout, p.stdout + p.stderr
    binding = json.loads((out / "review-dispatch.json").read_text(encoding="utf-8"))
    assert [tree["root"] for tree in binding["candidate"].get("trees", [])] == [".", "member"]
    assert sorted(file["path"] for file in binding["candidate"]["files"]) == [
        "member/data", "src/a.ts"]
    assert len(list((root / "docs/reviews").iterdir())) == 1
    assert len(list((root / "product/reviews").iterdir())) == 1


def test_session_executor_requires_n(tmp_path: Path) -> None:
    """缺 coverage.selected 且未给 --expected-files ⇒ 应审 N 不可得，拒绝产出。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    run(root, *BASE)
    d = report_dir(root)
    payload = dict(SESSION_REVIEW)
    payload["manifest"] = {"coverage": {"completed": [{"path": "src/a.ts"}]}}
    (d / "cli.json").write_text(json.dumps(payload), encoding="utf-8")
    p = run(root, "--unit", "U", "--from", "main", "--to", "HEAD")
    assert p.returncode == 2, p.stdout + p.stderr
    assert "coverage.selected" in p.stderr
    assert not (d / "review.json").exists()


def stage(root: Path, rel: str, text: str) -> None:
    """改文件并暂存（会话执行器夹具：暂存区 = 待审候选）。"""
    (root / rel).write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", rel], cwd=root, check=True)


def commit(root: Path, msg: str) -> None:
    subprocess.run(["git", "-c", "user.name=Atlas Test", "-c", "user.email=atlas-test@example.invalid",
                    "commit", "-qm", msg], cwd=root, check=True)


def test_session_restaged_content_requires_fresh_review(tmp_path: Path) -> None:
    """M343：暂存内容改版后，上一版的 cli.json 不得给新版产出 PASS（issue #105）。

    撤掉派工绑定校验（退回「cli.json 存在即消费」）⇒ 本用例红：round 2 直接拿
    round 1 的结论给改版后的暂存内容盖章。
    """
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    assert json.loads((d / "review.json").read_text(encoding="utf-8"))["round"] == 1

    stage(root, "src/a.ts", "export const a = 3\n")  # 同路径改版并重新暂存
    reviewed = (d / "cli.json").read_bytes()

    p = run(root, "--unit", "U", "--staged", "--round", "2")

    assert p.returncode == 2, p.stdout + p.stderr  # 待审，不是通过
    assert "PENDING" in p.stdout and "src/a.ts" in p.stdout
    assert not (d / "findings" / "U.r2.json").exists()
    assert json.loads((d / "review.json").read_text(encoding="utf-8"))["round"] == 1
    assert not (d / "cli.json").exists()
    archived = list((d / "cli.stale").glob("*.json"))
    assert len(archived) == 1 and archived[0].read_bytes() == reviewed  # 旧产物留档不丢


def test_session_cli_json_without_dispatch_is_not_consumed(tmp_path: Path) -> None:
    """没有派工登记的 cli.json 无法证明审的是哪一版 ⇒ 不消费，按当前候选重新派工。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    d = root / "product" / "reviews" / f"{date.today().isoformat()}-impl-review-U"
    d.mkdir(parents=True)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 2, p.stdout + p.stderr
    assert "PENDING" in p.stdout and "派工登记" in p.stdout
    assert not (d / "review.json").exists()
    assert (d / "review-request.md").is_file()


def test_session_resume_same_round_same_candidate(tmp_path: Path) -> None:
    """同一候选同一轮断点续跑：上次消费中途被拒，补全产物后同轮复跑照常收口。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    partial = dict(SESSION_REVIEW)
    partial["manifest"] = {"coverage": {"completed": [{"path": "src/a.ts"}]}}  # 缺 selected
    (d / "cli.json").write_text(json.dumps(partial), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 0, p.stdout + p.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["status"] == "PASS" and review["round"] == 1
    assert not (d / "cli.stale").exists()


def test_session_newly_staged_file_requires_fresh_review(tmp_path: Path) -> None:
    """派工后新暂存一个文件：候选已变（新文件未经审），旧产物不消费。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    run(root, "--unit", "U", "--staged", "--round", "1")
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    stage(root, "src/b.ts", "export const b = 1\n")

    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 2, p.stdout + p.stderr
    assert "PENDING" in p.stdout and "新暂存：src/b.ts" in p.stdout
    assert not (d / "review.json").exists()


def test_session_restaged_same_round_directs_to_next_round(tmp_path: Path) -> None:
    """同轮已转换过再改版：本轮不可重派（转换器拒绝覆盖同轮），直接指引递增 round。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    run(root, "--unit", "U", "--staged", "--round", "1")
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    stage(root, "src/a.ts", "export const a = 3\n")

    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 2, p.stdout + p.stderr
    assert "--round 2" in p.stderr and "src/a.ts" in p.stderr
    assert "PENDING" not in p.stdout  # 已转换过的轮次不重新派工（重派只会白烧一轮审查）
    assert not (d / "cli.json").exists()
    assert json.loads((d / "review.json").read_text(encoding="utf-8"))["round"] == 1


def test_session_binding_ignores_staged_review_artifacts(tmp_path: Path) -> None:
    """派工后把审查产物（派工包自身）`git add` 进暂存区：不算候选变化，产物照常消费。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    run(root, "--unit", "U", "--staged", "--round", "1")
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    subprocess.run(["git", "add", "product/reviews"], cwd=root, check=True)

    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 0, p.stdout + p.stderr
    assert not (d / "cli.stale").exists()


def _two_file_session_review() -> dict:
    """round 1 全量实审夹具：两个文件都进 coverage.selected/completed。"""
    return {
        "status": "completed",
        "executor": "session-subagent",
        "summary": {"files_reviewed": 2, "comments": 0},
        "focus_questions": {
            "impact_radius": "none",
            "responsibility": "none",
            "special_cases_legacy": "none",
        },
        "comments": [], "warnings": [],
        "manifest": {"coverage": {
            "selected": [{"path": "src/a.ts"}, {"path": "src/b.ts"}],
            "completed": [{"path": "src/a.ts"}, {"path": "src/b.ts"}],
            "failed": [], "waived": [], "reused": [],
        }},
    }


def test_archived_blocked_card_guides_staged_review(tmp_path: Path) -> None:
    """M477：归档卡写回失败后按 verify 的指引复审，确认改过的确认稿进入必审集。"""
    import shlex
    from _support.workflow_finish import check_task_review_passed

    root = make_project(tmp_path, impl_review=False)
    req = "product/requirements/demo/requirement.md"
    (root / req).parent.mkdir(parents=True)
    card = root / ".atlas/tasks/archive/2026-12/U"
    card.mkdir(parents=True)
    (card / "task.json").write_text(json.dumps({"id": "U", "status": "completed",
        "requirement_root": "product/requirements/demo"}), encoding="utf-8")
    (card / "delivery.json").write_text(json.dumps({"version": 1, "requirement": "blocked",
        "cause": "fact_writeback_conflict"}), encoding="utf-8")
    init_git(root)
    stage(root, req, "**状态**：已确认\n")
    receipt = json.dumps(SESSION_REVIEW).replace("src/a.ts", req)
    first = ("--unit", "U", "--staged", "--round", "1")
    assert run(root, *first).returncode == 2
    out = report_dir(root)
    (out / "cli.json").write_text(receipt, encoding="utf-8")
    assert run(root, *first).returncode == 0
    # M487：已归档的旧稿首次重试仍缺字段，不能误报成功；补稿后两条入口指向同一轮。
    workflow = [sys.executable, str(SCRIPT.with_name("atlas_workflow.py")), "--root", str(root)]
    verify = [*workflow, "verify", "--unit", "U", "--json"]
    finish = [*workflow, "finish", "--unit", "U", "--json"]
    failed = subprocess.run(finish, capture_output=True, text=True, timeout=60)
    data = json.loads(failed.stdout)
    assert failed.returncode == 1 and data["paused_reason"] == "fact_writeback_conflict", data
    assert data["delivery"]["requirement"] == "blocked" and data["archived"]["status"] == "already"
    stage(root, req, "**状态**：已确认\n**affected_domains**：\n**affects_global_fact**：否\n"
                     "**fact_snapshot**：无\n\n## 按域变更 delta\n\n无\n")
    command = "`atlas review --unit U --staged --round 2`"
    for state in ("blocked", "manual", "pending", None):
        delivery = card / "delivery.json"
        if state is None:
            delivery.unlink()
        else:
            delivery.write_text(json.dumps({"version": 1, "requirement": state}), encoding="utf-8")
        p = subprocess.run(verify, capture_output=True, text=True, timeout=60)
        assert p.returncode == 2 and json.loads(p.stdout)["paused_reason"] == "no_task_card"
        assert command in p.stderr and "atlas change" not in p.stderr, (state, p.stderr)
        if state == "pending":
            assert "关联任务" in p.stderr
    stale = subprocess.run(finish, capture_output=True, text=True, timeout=60)
    assert stale.returncode == 1 and json.loads(stale.stdout)["paused_reason"] == "scope_stale"
    assert req in stale.stderr and command in stale.stderr and "重跑 verify" not in stale.stderr, stale.stderr
    assert not (root / ".atlas/tasks/U").exists()
    assert json.loads((card / "attempts.jsonl").read_text(encoding="utf-8"))["cause"] == "scope_stale"
    status = subprocess.run([*workflow, "status", "--all", "--json"], capture_output=True, text=True, timeout=60)
    assert json.loads(status.stdout)["tasks"][0]["attempts"]["charged"] == 1
    args = shlex.split(re.search(r"`atlas review ([^`]+)`", stale.stderr)[1])
    pending = run(root, *args)
    assert pending.returncode == 2 and "PENDING" in pending.stdout, pending.stdout + pending.stderr
    assert req in json.loads((out / "review-dispatch.json").read_bytes())["required_files"]
    (out / "cli.json").write_text(receipt, encoding="utf-8")
    assert run(root, *args).returncode == 0
    assert check_task_review_passed(root, "U")[0]
    assert not (root / ".atlas/tasks/U").exists()
    reviewed = (out / "review.json").read_bytes()
    for n in [3, 4, None, "--bad"]:
        (out / "review.json").write_text(json.dumps({"status": "PASS", "round": n}), encoding="utf-8")
        p = subprocess.run(verify, capture_output=True, text=True, timeout=60)
        assert "--bad" not in p.stderr and "`atlas review " not in p.stderr
        assert ("升级复议" if n in (3, 4) else "核对") in p.stderr
    (out / "review.json").write_bytes(reviewed)
    done = subprocess.run(finish, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and json.loads(done.stdout)["delivery"]["requirement"] == "closed", done.stderr
    assert "**状态**：已收口" in (root / req).read_text(encoding="utf-8")
    assert "`atlas review " not in subprocess.run(verify, capture_output=True, text=True, timeout=60).stderr
    stage(root, req, (root / req).read_text(encoding="utf-8") + "\n追加变更\n")
    closed = subprocess.run(finish, capture_output=True, text=True, timeout=60)
    assert closed.returncode == 1 and "写回受阻" not in closed.stderr and "`atlas review " not in closed.stderr
    assert "atlas change" in closed.stderr
    attempts = card / "attempts.jsonl"
    original = attempts.rename(card / "saved-attempts.jsonl")
    before = original.read_bytes()
    attempts.symlink_to(original)
    unsafe = subprocess.run(finish, capture_output=True, text=True, timeout=60)
    assert unsafe.returncode == 1 and "WARN" in unsafe.stderr
    assert original.read_bytes() == before and not (root / ".atlas/tasks/U").exists()


def test_round2_incremental_review_inherits_unchanged_scope(tmp_path: Path) -> None:
    """M357：round ≥ 2 只审上轮问题文件（探索预算增量限制）时，未变化的
    前轮已审暂存文件按内容继承进本轮 v4 封口——全暂存区封口不再判 scope_stale（issue #112）。

    撤掉继承（`_inherit_prior_scope` 恒空）⇒ 本用例末段 `check_task_review_passed`
    回 scope_stale 而红：首轮已审的 b.ts 被当新增范围。
    """
    from _support.workflow_finish import check_task_review_passed

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(root, "src/b.ts", "export const b = 1\n")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(_two_file_session_review()), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    passed, _why, cause = check_task_review_passed(root.resolve(), "U")
    assert (passed, cause) == (True, "")

    stage(root, "src/a.ts", "export const a = 3\n")  # 修复只动 a.ts；b.ts 留在暂存区未变
    p2 = run(root, "--unit", "U", "--staged", "--round", "2")
    assert p2.returncode == 2, p2.stdout + p2.stderr  # 旧 cli.json 归档、重派 round 2
    req = (d / "review-request.md").read_text(encoding="utf-8")
    assert "本轮必审" in req and "src/a.ts" in req  # 变化项在派工阶段点名为缺口
    assert "自动继承" in req and "src/b.ts" in req  # 未变化项由转换器继承封口，无需重审
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")  # 本轮只审 a.ts

    p3 = run(root, "--unit", "U", "--staged", "--round", "2")

    assert p3.returncode == 0, p3.stdout + p3.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["round"] == 2 and review["reviewed"] == 1  # 本轮实审集确实只有 1 个
    marks = {f["path"]: f.get("review_round") for f in review["review_scope"]["files"]}
    assert set(marks) == {"src/a.ts", "src/b.ts"}
    assert marks["src/a.ts"] == 2 and marks["src/b.ts"] == 1  # 继承条目保留来源轮次
    passed, why, cause = check_task_review_passed(root.resolve(), "U")
    assert (passed, cause) == (True, ""), why  # 全暂存区封口：不再 scope_stale


def test_round2_changed_unreviewed_staged_file_still_stale(tmp_path: Path) -> None:
    """M442（RFC-20261230-02 子案 D / #166）：round ≥ 2 轮间被改且本轮未审的暂存文件
    在消费 `cli.json` 转换前即被 fail-fast 拦截（exit 2 / review_artifact_incomplete），
    不生成 PASS 报告、不归档 `cli.json`、不耗 round；摘除 missing 校验 ⇒ 本用例红。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(root, "src/b.ts", "export const b = 1\n")
    run(root, "--unit", "U", "--staged", "--round", "1")
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(_two_file_session_review()), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    stage(root, "src/a.ts", "export const a = 3\n")
    stage(root, "src/b.ts", "export const b = 2\n")  # b.ts 也变了，但本轮只审 a.ts
    run(root, "--unit", "U", "--staged", "--round", "2")
    dispatch = json.loads((d / "review-dispatch.json").read_text(encoding="utf-8"))
    assert dispatch["required_kind"] == "incremental_must"
    assert dispatch["required_files"] == ["src/a.ts", "src/b.ts"], dispatch
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    wf_res = tmp_path / "wf.json"

    p = run(root, "--unit", "U", "--staged", "--round", "2", "--_workflow-result", str(wf_res))

    assert p.returncode == 2, p.stdout + p.stderr
    assert json.loads(wf_res.read_text(encoding="utf-8"))["cause"] == "review_artifact_incomplete"
    assert "src/b.ts" in (p.stdout + p.stderr)
    assert not (d / "findings" / "U.r2.json").is_file()
    assert (d / "cli.json").is_file()
    assert not list((d / "cli.stale").glob("U-r2-*.json"))

    # 原地补齐后同 round 复跑通过
    (d / "cli.json").write_text(json.dumps(_two_file_session_review()), encoding="utf-8")
    p2 = run(root, "--unit", "U", "--staged", "--round", "2")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    assert json.loads((d / "review.json").read_text(encoding="utf-8"))["status"] == "PASS"


def test_legacy_dispatch_without_required_files_falls_back_to_scope_stale(tmp_path: Path) -> None:
    """兼容旧派工登记：缺 required_files 快照时不崩，仍由封口门 scope_stale 兜底。"""
    from _support.workflow_finish import check_task_review_passed

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(root, "src/b.ts", "export const b = 1\n")
    run(root, "--unit", "U", "--staged", "--round", "1")
    d = report_dir(root)
    dispatch_file = d / "review-dispatch.json"
    dispatch = json.loads(dispatch_file.read_text(encoding="utf-8"))
    dispatch.pop("required_files", None)
    dispatch.pop("required_kind", None)
    dispatch_file.write_text(json.dumps(dispatch), encoding="utf-8")
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 0, p.stdout + p.stderr
    assert "旧派工登记缺 required_files" in (p.stdout + p.stderr)
    passed, why, cause = check_task_review_passed(root.resolve(), "U")
    assert (passed, cause) == (False, "scope_stale"), why
    assert "src/b.ts" in why


def test_session_range_binding_follows_commit_pair(tmp_path: Path) -> None:
    """范围模式候选 = from..to 提交对：派工后 HEAD 前进 ⇒ 旧产物不消费。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    assert run(root, *BASE).returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    stage(root, "src/a.ts", "export const a = 2\n")
    commit(root, "v2")

    p = run(root, *BASE)

    assert p.returncode == 2, p.stdout + p.stderr
    assert "审查范围已变" in p.stdout and "PENDING" in p.stdout
    assert not (d / "review.json").exists()


def test_session_range_binding_covers_worktree_files(tmp_path: Path) -> None:
    """范围模式的封口清单按工作树哈希：派工后改了范围内文件的工作树内容，旧产物同样不消费。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    subprocess.run(["git", "checkout", "-q", "-b", "feature"], cwd=root, check=True)
    stage(root, "src/a.ts", "export const a = 2\n")
    commit(root, "v2")
    rng = ("--unit", "U", "--from", "main", "--to", "feature")
    assert run(root, *rng, "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    (root / "src" / "a.ts").write_text("export const a = 99\n", encoding="utf-8")  # 未提交的工作树改动

    p = run(root, *rng, "--round", "1")

    assert p.returncode == 2, p.stdout + p.stderr
    assert "PENDING" in p.stdout and "内容已变：src/a.ts" in p.stdout
    assert not (d / "review.json").exists()


def test_session_range_unresolvable_ref_refuses_dispatch(tmp_path: Path) -> None:
    """范围模式的 from/to 解析不了（坏 ref / 非 git 仓）⇒ 派工前即拒，不留派工产物。"""
    root = make_project(tmp_path, impl_review=False)

    p = run(root, "--unit", "U", "--from", "main", "--to", "HEAD")

    assert p.returncode == 2, p.stdout + p.stderr
    assert "候选指纹不可得" in p.stderr
    assert not (root / "product" / "reviews").exists()


def test_cli_override_wins(tmp_path: Path) -> None:
    root = make_project(tmp_path, cli="/nonexistent/ocr")
    init_git(root)
    cli_entry = root / ("fake_cli.cmd" if is_windows() else "fake_cli.py")
    p = run(root, *BASE, "--cli", str(cli_entry))
    assert p.returncode == 0, p.stdout + p.stderr


def test_delta_flags_recorded(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, "--unit", "U", "--from", "main", "--to", "HEAD", "--expected-files", "1",
            "--delta-only", "--base-sha", "a" * 40, "--head-sha", "b" * 40, "--round", "2")
    assert p.returncode == 0, p.stdout + p.stderr
    review = json.loads((report_dir(root) / "review.json").read_text(encoding="utf-8"))
    assert review["delta_only"] is True and review["head_sha"] == "b" * 40


def test_inputs_failure_warns_not_blocks(tmp_path: Path) -> None:
    root = make_project(tmp_path, assets=False)
    init_git(root)
    p = run(root, *BASE)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "make_review_inputs 失败" in p.stderr


def test_background_is_pointerized(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, *BASE)
    assert p.returncode == 0, p.stdout + p.stderr
    text = (report_dir(root) / "background.md").read_text(encoding="utf-8")
    assert ".atlas/tasks/U/prd.md" in text
    assert "§10.4" in text and "MANIFEST.json" in text
    assert "Given" not in text  # 不复制 AC 正文


def _load_module():
    spec = importlib.util.spec_from_file_location("atlas_review_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_true_cli_flag_shape_lock() -> None:
    """契约 §步骤 10 的两条命令 flag 集合必须与编排器常量双向一致（改契约即红）。"""
    mod = _load_module()
    text = CLOSEOUT.read_text(encoding="utf-8")
    preview_line = next(ln for ln in text.splitlines() if "<cli> review --preview" in ln)
    review_line = next(ln for ln in text.splitlines() if "<cli> review --audience agent" in ln)
    flags = lambda line: set(re.findall(r"--[a-z-]+", line))
    assert flags(preview_line) == set(mod.PREVIEW_FLAGS), preview_line
    assert flags(review_line) == set(mod.REVIEW_FLAGS), review_line
    # 实际 argv 也必须覆盖常量（防「常量对、命令不对」）
    assert set(mod.preview_argv("x", "a", "b")) >= set(mod.PREVIEW_FLAGS)
    assert set(mod.review_argv("x", "a", "b", Path("o"), Path("g"))) >= set(mod.REVIEW_FLAGS)


def test_closeout_step10_has_no_reuse_bypass() -> None:
    """步骤 10 只声明 verify 不替代本步；不得回退成「verify PASS 即免域审」。"""
    text = CLOSEOUT.read_text(encoding="utf-8")
    # 触发表只指向步骤 10，不另写复用条件。
    triggers = [line for line in text.splitlines() if line.startswith("| 域实现完成（")]
    assert triggers == ["| 域实现完成（E2E 真跑前即可） | **10**（实例 ⑤ 实现代码独立审查） |"]
    assert "任务 verify 不替代本步" in text
    assert "自动第 2–6 步" in text
    assert "步骤10复用" not in text


def test_closeout_step3_reversibility_clause_pinned() -> None:
    """步骤 3 风险表：中 / 高风险两格必须带可逆性确认与撤销步骤落盘（RFC-20261227-01 件 3）。"""
    text = CLOSEOUT.read_text(encoding="utf-8")
    mid = next(ln for ln in text.splitlines() if ln.startswith("| **中风险** |"))
    high = next(ln for ln in text.splitlines() if ln.startswith("| **高风险** |"))
    assert "负责人确认可一步 revert" in mid, mid
    assert "负责人确认可逆性" in high, high
    assert "由实现方起草撤销步骤、负责人确认" in high, high
    assert "随落主干那笔提交的说明落盘" in high, high


def test_cli_missing_clean_error(tmp_path: Path) -> None:
    root = make_project(tmp_path, cli="/nonexistent/ocr")
    p = run(root, *BASE)
    assert p.returncode == 2 and "不存在" in p.stderr
    assert "Traceback" not in p.stderr


def test_parse_preview_n_accepts_colon() -> None:
    mod = _load_module()
    assert mod.parse_preview_n("Will review: 3") == 3
    assert mod.parse_preview_n("will review 4 files") == 4
    assert mod.parse_preview_n("no count") is None


def test_background_respects_overrides(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, *BASE, "--requirement", "custom/req.md",
            "--prd", "custom/prd", "--cases", "custom/cases")
    assert p.returncode == 0, p.stdout + p.stderr
    text = (report_dir(root) / "background.md").read_text(encoding="utf-8")
    assert "custom/req.md" in text and "custom/prd" in text and "custom/cases" in text


def test_staged_mode_runs_successfully(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, "--unit", "U", "--staged", "--expected-files", "1", "--scope", "staged-demo")
    assert p.returncode == 0, p.stdout + p.stderr
    d = report_dir(root)
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["schema_version"] == 4
    manifest = json.loads((d / "scope-manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == 2
    assert len(manifest["base"]) == 40 and manifest["head"] == "INDEX"
    assert manifest["trees"][0]["root"] == "."
    assert "atlas review @" in p.stdout and "ok" in p.stdout


def test_staged_mutex_with_from_to(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, "--unit", "U", "--staged", "--from", "main", "--to", "HEAD")
    assert p.returncode == 2
    assert "--staged 与 --from/--to 互斥" in p.stderr


def test_missing_from_to_without_staged(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    p = run(root, "--unit", "U")
    assert p.returncode == 2
    assert "--from 与 --to 必填" in p.stderr


def test_toolchain_check_cmd_recorded(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    p = run(root, "--unit", "U", "--staged", "--expected-files", "1",
            "--check-cmd", "echo toolchain_ok")
    assert p.returncode == 0, p.stdout + p.stderr
    assert "toolchain: 运行检查 echo toolchain_ok" in p.stdout or "toolchain_ok" in p.stdout


def test_atlas_review_cli_supports_spaces_chinese_and_platform_shell_contract(tmp_path: Path) -> None:
    """CROSS-04: impl_review.cli 支持含空格/中文路径，--check-cmd/--fix-cmd 按平台 shell 串运行。"""
    root = make_project(tmp_path)
    init_git(root)
    cli_dir = root / "审查 工具"
    custom_cli = write_py_cli_shim(cli_dir, "review_tool", FAKE_CLI)
    p = run(root, "--unit", "U2", "--staged", "--expected-files", "1",
            "--cli", str(custom_cli),
            "--check-cmd", f'"{sys.executable}" -c "import sys; sys.exit(1)"',
            "--auto-fix",
            "--fix-cmd", f'"{sys.executable}" -c "from pathlib import Path; Path(\'fixed.ok\').write_text(\'1\')"')
    assert p.returncode == 1, p.stdout + p.stderr
    assert "toolchain: 尝试自动修复" in p.stdout
    assert (root / "fixed.ok").is_file(), "失败后 --auto-fix --fix-cmd 须按平台 shell 串执行"
    p_ok = run(root, "--unit", "U3", "--staged", "--expected-files", "1",
               "--cli", str(custom_cli),
               "--check-cmd", f'"{sys.executable}" -c "pass"')
    assert p_ok.returncode == 0, p_ok.stdout + p_ok.stderr



def test_toolchain_check_cmd_timeout_kills_group(tmp_path: Path) -> None:
    """`--check-cmd` 超时：FAIL + 进程组清理（RFC-20261220-02 评审 P2-5）。

    变异钉：把 `atlas_review.py` 的 `proc_group.run_with_group_kill` 换回
    `subprocess.run`（无 timeout）⇒ 本测试会挂到 pytest 超时 ⇒ 红。
    """
    root = make_project(tmp_path)
    init_git(root)
    marker = tmp_path / "orphan-wrote"
    # 写成脚本文件再执行：避免 shell 引号嵌套（`--check-cmd` 是平台 shell 串）
    script = tmp_path / "hang_with_orphan.py"
    script.write_text(
        "import subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, '-c', "
        f"\"import time; time.sleep(3); open({str(marker)!r}, 'w').write('x')\"])\n"
        "time.sleep(60)\n",
        encoding="utf-8")
    p = run(root, "--unit", "U-T", "--staged", "--expected-files", "1",
            "--check-cmd", f'"{sys.executable}" "{script}"',
            "--check-timeout", "1")
    # 超时 ⇒ toolchain FAIL ⇒ 审查汇总后 rc=1
    assert p.returncode == 1, p.stdout + p.stderr
    assert "超时" in (p.stdout + p.stderr), "须明示超时并说明进程组已清理"
    # 孤儿必须被杀：等过它原本该写标记的时刻
    import time as _t
    deadline = _t.monotonic() + 8
    while _t.monotonic() < deadline:
        assert not marker.exists(), "孤儿孙进程存活并写了工作树——进程组清理失效"
        _t.sleep(0.5)


def test_staged_paths_keeps_both_sides_of_rename(tmp_path: Path) -> None:
    """暂存面改名：`git diff --name-only` 默认折叠只给新路径，候选/继承/兜底必须两侧都含。"""
    mod = _load_module()
    root = make_project(tmp_path)
    (root / "src" / "old.ts").write_text("export const old = 1\n", encoding="utf-8")
    init_git(root)
    subprocess.run(["git", "mv", "src/old.ts", "src/new.ts"], cwd=root, check=True)

    assert mod._staged_paths(root) == ["src/new.ts", "src/old.ts"]


def test_staged_review_records_deleted_side_of_rename(tmp_path: Path) -> None:
    """暂存改名旧路径进 coverage 时，v4 scope manifest 记 absent（不报 index 中文件不存在）。"""
    root = make_project(tmp_path)
    init_git(root)
    subprocess.run(["git", "mv", "src/a.ts", "src/b.ts"], cwd=root, check=True)

    p = run(root, "--unit", "U", "--staged", "--expected-files", "1", "--scope", "rename-demo")

    assert p.returncode == 0, p.stdout + p.stderr
    manifest = json.loads((report_dir(root) / "scope-manifest.json").read_text(encoding="utf-8"))
    entry = manifest["files"][0]
    assert entry["path"] == "src/a.ts"
    assert entry["sha256"] == "absent" and entry["status"] == "D"


def test_inherit_prior_scope_inherits_staged_deletion(tmp_path: Path) -> None:
    """round ≥ 2 继承：前轮记为 absent 的暂存删除当前仍删除 ⇒ 可继承（缺 status_map 时被跳过）。"""
    mod = _load_module()
    root = make_project(tmp_path)
    init_git(root)
    subprocess.run(["git", "rm", "-q", "src/a.ts"], cwd=root, check=True)
    outdir = root / "product" / "reviews" / "2026-12-23-impl-review-U"
    findings = outdir / "findings"
    findings.mkdir(parents=True, exist_ok=True)
    (findings / "U.r1.json").write_text(json.dumps({
        "unit": "U", "round": 1,
        "review_scope": {"files": [{"path": "src/a.ts", "sha256": "absent",
                                    "hash_mode": "absent"}]},
    }), encoding="utf-8")

    inherited = mod._inherit_prior_scope(root, outdir, "U", 2, [],
                                         hash_source="index", head_ref="INDEX")

    # scope 契约 v2：v1 删除条没有 base_sha256 锚，不得继承（必须重审）
    assert inherited == {}


def test_range_review_records_committed_deletion(tmp_path: Path) -> None:
    """范围模式（main..feature）已提交删除的路径：scope manifest 记 absent，不报文件不存在。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    subprocess.run(["git", "checkout", "-q", "-b", "feature"], cwd=root, check=True)
    subprocess.run(["git", "rm", "-q", "src/a.ts"], cwd=root, check=True)
    commit(root, "retire a")
    rng = ("--unit", "U", "--from", "main", "--to", "feature")
    assert run(root, *rng, "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    p = run(root, *rng, "--round", "1")

    assert p.returncode == 0, p.stdout + p.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    entry = review["review_scope"]["files"][0]
    assert entry["path"] == "src/a.ts" and entry["sha256"] == "absent"


def test_round2_incremental_review_inherits_staged_deletion(tmp_path: Path) -> None:
    """round ≥ 2 增量复审：首轮已审的暂存删除（absent）仍可继承，不被当本轮缺口。"""
    from _support.workflow_finish import check_task_review_passed

    root = make_project(tmp_path, impl_review=False)
    (root / "src" / "b.ts").write_text("export const b = 1\n", encoding="utf-8")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    subprocess.run(["git", "rm", "-q", "src/b.ts"], cwd=root, check=True)
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(_two_file_session_review()), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    passed, why, cause = check_task_review_passed(root.resolve(), "U")
    assert (passed, cause) == (True, ""), why

    stage(root, "src/a.ts", "export const a = 3\n")
    p2 = run(root, "--unit", "U", "--staged", "--round", "2")
    assert p2.returncode == 2, p2.stdout + p2.stderr
    req = (d / "review-request.md").read_text(encoding="utf-8")
    assert "自动继承" in req and "src/b.ts" in req
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    p3 = run(root, "--unit", "U", "--staged", "--round", "2")

    assert p3.returncode == 0, p3.stdout + p3.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    marks = {f["path"]: f.get("review_round") for f in review["review_scope"]["files"]}
    assert marks == {"src/a.ts": 2, "src/b.ts": 1}
    passed, why, cause = check_task_review_passed(root.resolve(), "U")
    assert (passed, cause) == (True, ""), why


def test_session_review_inlines_three_questions_outside_paths_and_sources(tmp_path: Path) -> None:
    """M404（issue #121 / RFC-20261225-01）：派工单与背景须内联三问、列出超出 task.paths
    的文件，并从 task.json.requirement_root 解析真实落点并排展示原始来源与确认稿。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    req_dir = root / "product" / "requirements" / "demo-req"
    (req_dir / "work").mkdir(parents=True, exist_ok=True)
    (req_dir / "requirement.md").write_text(
        "# 演示需求\n\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    (req_dir / "items.md").write_text(
        "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n| R-01 | — | — | 只改 src/a.ts |\n",
        encoding="utf-8")
    task_dir = root / ".atlas" / "tasks" / "U"
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "U",
        "status": "in_progress",
        "requirement_root": "product/requirements/demo-req",
        "paths": ["src/a.ts"],
    }), encoding="utf-8")
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(root, "src/shared.ts", "export const s = 9\n")

    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2 and "PENDING" in p.stdout, p.stdout + p.stderr
    d = report_dir(root)
    req_text = (d / "review-request.md").read_text(encoding="utf-8")
    bg_text = (d / "background.md").read_text(encoding="utf-8")

    # M404：超出 task.paths 的 src/shared.ts 必须出现在首屏「范围边界（机器核对）」
    for doc in (req_text, bg_text):
        assert "## 范围边界（机器核对）" in doc
        assert "src/shared.ts" in doc
        assert "影响辐射面" in doc and "职责归属" in doc and "特例与退役模式" in doc
    assert "product/requirements/demo-req/requirement.md" in bg_text
    assert "product/requirements/demo-req/items.md" in bg_text
    assert "product/requirements/demo-req/work/" in bg_text
    assert '"focus_questions"' in req_text
    assert '"executor": "session-subagent"' in req_text


def test_review_background_inlines_confirmation_provenance_and_assumptions(tmp_path: Path) -> None:
    """issue #122：确认稿「确认来源与实现方假设」节内联进审查背景与派工单核对要求；
    「待确认」假设进入实现且无需求方确认证据时同判 finding。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    req_dir = root / "product" / "requirements" / "demo-req"
    req_dir.mkdir(parents=True, exist_ok=True)
    (req_dir / "requirement.md").write_text(
        "# 演示需求\n\n**类型**：初始需求\n**状态**：已确认\n\n## 1. 背景与目标\n\n演示\n\n"
        "## 确认来源与实现方假设\n\n"
        "- **需求方确认证据**：2026-12-25 需求方回复「按此实现」\n"
        "- **实现方补充假设**：\n\n"
        "| 假设 | 影响面 | 状态 | 确认依据 |\n|---|---|---|---|\n"
        "| 返回体包一层 `{code,data}` | 接口契约 | 待确认 | 需求原文未覆盖 |\n",
        encoding="utf-8")
    task_dir = root / ".atlas" / "tasks" / "U"
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "U", "status": "in_progress",
        "requirement_root": "product/requirements/demo-req", "paths": ["src/a.ts"],
    }), encoding="utf-8")
    stage(root, "src/a.ts", "export const a = 2\n")

    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2, p.stdout + p.stderr
    d = report_dir(root)
    bg_text = (d / "background.md").read_text(encoding="utf-8")
    req_text = (d / "review-request.md").read_text(encoding="utf-8")
    assert "### 确认稿：确认来源与实现方假设（原文摘录）" in bg_text
    assert "按此实现" in bg_text
    assert "返回体包一层 `{code,data}`" in bg_text and "待确认" in bg_text
    assert "实现方补充假设" in req_text and "待确认" in req_text


def test_session_review_notes_when_task_has_no_paths(tmp_path: Path) -> None:
    """无 paths 声明时显式提示无法机判范围边界，不静默假装已核对。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    task_dir = root / ".atlas" / "tasks" / "U"
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "task.json").write_text(json.dumps({
        "id": "U",
        "status": "in_progress",
        "requirement_root": "product/requirements/demo-req",
    }), encoding="utf-8")
    req_dir = root / "product" / "requirements" / "demo-req"
    req_dir.mkdir(parents=True, exist_ok=True)
    (req_dir / "requirement.md").write_text(
        "# 演示\n\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2
    req_text = (report_dir(root) / "review-request.md").read_text(encoding="utf-8")
    assert "未声明 `paths`" in req_text


def _must_review_line(packet: str) -> str:
    return packet.split("- 本轮必审", 1)[1].splitlines()[0]


def _inherited_line(packet: str) -> str:
    return packet.split("- 自动继承", 1)[1].splitlines()[0]


def test_round2_does_not_inherit_file_whose_mode_changed(tmp_path: Path) -> None:
    """增量继承按文件模式同判（M414 组）——前轮已审的暂存文件 blob 不变但索引模式变了 ⇒ 不继承，
    进本轮必审；模式未变的文件照常继承（正常继承不受影响）。撤掉继承判据里的模式 ⇒ 本钉红。"""
    from _support.workflow_finish import check_task_review_passed

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(root, "src/b.ts", "export const b = 1\n")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(_two_file_session_review()), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0

    subprocess.run(["git", "update-index", "--chmod=+x", "src/b.ts"], cwd=root, check=True)
    assert run(root, "--unit", "U", "--staged", "--round", "2").returncode == 2
    req = (d / "review-request.md").read_text(encoding="utf-8")
    assert "src/b.ts" in _must_review_line(req) and "src/a.ts" not in _must_review_line(req), req
    assert "src/a.ts" in _inherited_line(req) and "src/b.ts" not in _inherited_line(req), req

    only_b = json.loads(json.dumps(SESSION_REVIEW))  # 本轮只把 b.ts 重审一遍
    only_b["manifest"]["coverage"]["selected"] = only_b["manifest"]["coverage"]["completed"] = [{"path": "src/b.ts"}]
    (d / "cli.json").write_text(json.dumps(only_b), encoding="utf-8")
    p = run(root, "--unit", "U", "--staged", "--round", "2")
    assert p.returncode == 0, p.stdout + p.stderr
    files = {f["path"]: f for f in json.loads((d / "review.json").read_text(encoding="utf-8"))["review_scope"]["files"]}
    assert files["src/b.ts"]["git_mode"] == "100755" and files["src/b.ts"]["review_round"] == 2
    assert files["src/a.ts"]["review_round"] == 1  # 未变（内容与模式）⇒ 正常继承
    passed, why, cause = check_task_review_passed(root.resolve(), "U")
    assert (passed, cause) == (True, ""), why


def test_session_mode_change_after_dispatch_is_candidate_drift(tmp_path: Path) -> None:
    """派工与检查复用现有候选：候选含文件模式，blob 不变只改模式同样算候选变化 ⇒ 旧产物不消费。"""
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    subprocess.run(["git", "update-index", "--chmod=+x", "src/a.ts"], cwd=root, check=True)
    p = run(root, "--unit", "U", "--staged", "--round", "1")

    assert p.returncode == 2 and "PENDING" in p.stdout, p.stdout + p.stderr
    assert not (d / "review.json").exists()


def test_range_candidate_records_git_mode_separately_from_hash_mode(tmp_path: Path) -> None:
    """范围候选：mode 保留内容读取模式（hash_mode），git_mode/base_git_mode 取自 git diff --raw；
    提交只改可执行位时候选摘要变化，正常内容变化与多树成员模式变化同样入锚。"""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "atlas_review_mod", Path(__file__).resolve().parents[1] / "scripts" / "atlas_review.py")
    assert spec and spec.loader
    ar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ar)

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    subprocess.run(["git", "checkout", "-q", "-b", "feature"], cwd=root, check=True)
    subprocess.run(["git", "update-index", "--chmod=+x", "src/a.ts"], cwd=root, check=True)
    commit(root, "chmod only")
    mode_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()

    cand_mode = ar.range_candidate(root, base, mode_head)
    entry = cand_mode["files"][0]
    assert entry["path"] == "src/a.ts"
    assert entry["mode"] == "sha256"  # hash_mode 与 git_mode 分开
    assert entry["base_git_mode"] == "100644" and entry["git_mode"] == "100755"

    # 正常内容变化（保持可执行位）
    stage(root, "src/a.ts", "export const a = 42\n")
    subprocess.run(["git", "update-index", "--chmod=+x", "src/a.ts"], cwd=root, check=True)
    commit(root, "content change")
    content_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    cand_content = ar.range_candidate(root, base, content_head)
    entry2 = cand_content["files"][0]
    assert entry2["mode"] == "sha256" and entry2["git_mode"] == "100755"
    assert entry2["blob"] != entry["blob"] and cand_content["sha256"] != cand_mode["sha256"]

    # 多树：成员仓提交只改可执行位
    web = root / "web"
    web.mkdir()
    (web / "x.ts").write_text("export const x = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=web, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=web, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=web, check=True)
    subprocess.run(["git", "add", "x.ts"], cwd=web, check=True)
    subprocess.run(["git", "commit", "-qm", "init web"], cwd=web, check=True)
    web_base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=web, text=True).strip()
    subprocess.run(["git", "update-index", "--chmod=+x", "x.ts"], cwd=web, check=True)
    subprocess.run(["git", "commit", "-qm", "chmod web"], cwd=web, check=True)
    web_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=web, text=True).strip()
    trees = [
        {"root": ".", "hash_source": "worktree", "base": base, "base_ref": "main",
         "head": mode_head, "head_ref": "feature"},
        {"root": "web", "hash_source": "worktree", "base": web_base, "base_ref": web_base,
         "head": web_head, "head_ref": web_head},
    ]
    multi = ar.range_candidate(root, base, mode_head, trees=trees)
    by_path = {f["path"]: f for f in multi["files"]}
    assert by_path["web/x.ts"]["tree"] == "web"
    assert by_path["web/x.ts"]["mode"] == "sha256"
    assert by_path["web/x.ts"]["base_git_mode"] == "100644"
    assert by_path["web/x.ts"]["git_mode"] == "100755"


def test_session_range_mode_only_commit_changes_candidate_and_scope(tmp_path: Path) -> None:
    """范围模式会话审查：派工后提交只改可执行位 ⇒ 旧产物不消费并提示文件模式已变；
    新审查的 scope 记录 commit tree 的 git_mode；收口前篡改索引模式 ⇒ 封口门拒绝。"""
    from _support.workflow_finish import _scope_matches

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    subprocess.run(["git", "checkout", "-q", "-b", "feature"], cwd=root, check=True)
    stage(root, "src/a.ts", "export const a = 2\n")
    commit(root, "v2")
    rng = ("--unit", "U", "--from", "main", "--to", "feature")
    assert run(root, *rng, "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")

    # 仅改可执行位并提交，blob 不变
    blob_before = subprocess.check_output(["git", "rev-parse", "HEAD:src/a.ts"], cwd=root, text=True).strip()
    subprocess.run(["git", "update-index", "--chmod=+x", "src/a.ts"], cwd=root, check=True)
    commit(root, "chmod only")
    assert subprocess.check_output(["git", "rev-parse", "HEAD:src/a.ts"], cwd=root, text=True).strip() == blob_before

    p = run(root, *rng, "--round", "1")
    assert p.returncode == 2 and "PENDING" in p.stdout and "文件模式已变：src/a.ts" in p.stdout, p.stdout + p.stderr
    assert not (d / "review.json").exists()

    (d / "cli.json").write_text(json.dumps(SESSION_REVIEW), encoding="utf-8")
    p2 = run(root, *rng, "--round", "1")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    scope = review["review_scope"]
    assert scope["hash_source"] == "worktree"
    assert scope["files"][0]["git_mode"] == "100755" and scope["files"][0]["hash_mode"] == "sha256"
    # 切到独立暂存分支（保留 feature 指向 100755 提交）验证收口封口门正负两向
    subprocess.run(["git", "checkout", "-q", "-b", "stage_check"], cwd=root, check=True)
    subprocess.run(["git", "reset", "-q", "--soft", "main"], cwd=root, check=True)
    assert _scope_matches(root.resolve(), review) == (True, "")

    # 审后只改索引模式（内容不变）⇒ 封口门拒绝
    subprocess.run(["git", "update-index", "--chmod=-x", "src/a.ts"], cwd=root, check=True)
    ok, why = _scope_matches(root.resolve(), review)
    assert not ok and "文件模式" in why and "src/a.ts" in why, (ok, why)


# ── 本仓约定指针（RFC-20261227-01 件 2；2026-12-27）─────────────────────────────

def _write_convention(root: Path, name: str, paths: list[str], body: str = "") -> None:
    conv = root / ".atlas" / "spec" / "conventions"
    conv.mkdir(parents=True, exist_ok=True)
    lines = ["---", "paths:"] + [f"  - {g}" for g in paths] + ["---", f"# {name}"]
    if body:
        lines.append(body)
    (conv / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _load_review_module():
    spec = importlib.util.spec_from_file_location("atlas_review_mod", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    if str(PKG_ROOT) not in sys.path:
        sys.path.insert(0, str(PKG_ROOT))
    spec.loader.exec_module(mod)
    return mod


def _review_request_text(root: Path) -> str:
    return (report_dir(root) / "review-request.md").read_text(encoding="utf-8")


def test_session_dispatch_lists_matching_conventions(tmp_path: Path) -> None:
    """M423（RFC-20261227-01 件 2）：摘掉派工单「本仓约定」节 ⇒ 本用例必红。"""
    root = make_project(tmp_path, executor="session")
    _write_convention(root, "errors.md", ["src/*.ts"], "错误处理约定")
    _write_convention(root, "ui.md", ["web/*.tsx"], "界面约定")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2, p.stdout + p.stderr
    req = _review_request_text(root)
    assert "## 本仓约定（对照审查）" in req, req
    assert ".atlas/spec/conventions/errors.md" in req, req
    assert "conventions/ui.md" not in req, req
    assert "约定只是证据源" in req, req
    assert "convention_stale" in req, req
    assert "≤ N + 8 + k" in req, req


def test_session_dispatch_conventions_miss(tmp_path: Path) -> None:
    root = make_project(tmp_path, executor="session")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2, p.stdout + p.stderr
    req = _review_request_text(root)
    assert "本仓约定：未命中" in req, req


def test_session_dispatch_conventions_cap_at_three_and_skip_testid(tmp_path: Path) -> None:
    root = make_project(tmp_path, executor="session")
    for n in ("a", "b", "c", "d"):
        _write_convention(root, f"{n}.md", ["src/*.ts"], "x")
    (root / ".atlas/spec/conventions/testid.md").write_text(
        "---\npaths:\n  - src/*.ts\n---\n# 派生件\n", encoding="utf-8")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2, p.stdout + p.stderr
    req = _review_request_text(root)
    assert "命中 3 份" in req, req
    assert "conventions/a.md" in req and "conventions/c.md" in req, req
    assert "conventions/d.md" not in req, req
    assert "conventions/testid.md" not in req, req


def test_session_dispatch_derived_testid_is_never_listed(tmp_path: Path) -> None:
    """M424（RFC-20261227-01 件 2）：去掉 testid.md 排除 ⇒ 本用例必红。"""
    root = make_project(tmp_path, executor="session")
    conv = root / ".atlas" / "spec" / "conventions"
    conv.mkdir(parents=True, exist_ok=True)
    (conv / "testid.md").write_text(
        "---\npaths:\n  - src/*.ts\n---\n# 派生件\n", encoding="utf-8")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2, p.stdout + p.stderr
    req = _review_request_text(root)
    assert "本仓约定：未命中" in req, req
    assert "testid.md" not in req, req


def test_conventions_pointers_unavailable_vs_miss(tmp_path: Path) -> None:
    mod = _load_review_module()
    root = make_project(tmp_path, executor="session")
    _write_convention(root, "errors.md", ["src/*.ts"], "x")
    specs, state = mod._conventions_pointers(root, None, None)
    assert specs == [] and state == "unavailable"
    specs, state = mod._conventions_pointers(root, [], None)
    assert specs == [] and state == "unavailable"
    specs, state = mod._conventions_pointers(root, ["web/x.tsx"], None)
    assert specs == [] and state == "miss"
    specs, state = mod._conventions_pointers(root, ["src/a.ts"], None)
    assert state == "hit" and [s["rel"] for s in specs] == [".atlas/spec/conventions/errors.md"]
    specs, state = mod._conventions_pointers(root, ["src/a.ts", "docs/x.md"], ["src/*.ts"])
    assert state == "hit"
    specs, state = mod._conventions_pointers(root, ["docs/x.md"], ["src/*.ts"])
    assert state == "miss" and specs == []


def test_background_includes_domain_review_guidance_pointers(tmp_path: Path) -> None:
    """M425（RFC-20261227-01 §10.5 接线）：§10.5 按域审查指引：自动 background 按指针列出 REVIEW-*.md，不复制正文（落刀同批接线）。"""
    root = make_project(tmp_path)
    rd = root / "product" / "reviews"
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "REVIEW-billing.md").write_text("# 计费域审查指引\nSENTINEL-BODY-不应复制\n", encoding="utf-8")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged", "--scope", "demo")
    assert p.returncode == 0, p.stdout + p.stderr
    bg = (report_dir(root) / "background.md").read_text(encoding="utf-8")
    assert "## 按域审查指引（§10.5，可选）" in bg, bg
    assert "product/reviews/REVIEW-billing.md" in bg, bg
    assert "SENTINEL-BODY-不应复制" not in bg, "只给指针，不复制正文"


def test_background_without_domain_review_guidance_declares_none(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged", "--scope", "demo")
    assert p.returncode == 0, p.stdout + p.stderr
    bg = (report_dir(root) / "background.md").read_text(encoding="utf-8")
    assert "## 按域审查指引（§10.5，可选）" in bg and "缺文件 = 合法降级" in bg, bg


def test_auto_background_includes_conventions(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    _write_convention(root, "errors.md", ["src/*.ts"], "错误处理约定")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    p = run(root, "--unit", "U", "--staged", "--scope", "demo")
    assert p.returncode == 0, p.stdout + p.stderr
    bg = (report_dir(root) / "background.md").read_text(encoding="utf-8")
    assert "## 本仓约定（对照审查）" in bg, bg
    assert "conventions/errors.md" in bg, bg
    assert "convention_stale" in bg, bg


def test_explicit_background_is_verbatim_without_conventions(tmp_path: Path) -> None:
    root = make_project(tmp_path)
    _write_convention(root, "errors.md", ["src/*.ts"], "x")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    (root / "custom-bg.md").write_text("# 自定义背景\n", encoding="utf-8")
    p = run(root, "--unit", "U", "--staged", "--background", "custom-bg.md", "--scope", "demo")
    assert p.returncode == 0, p.stdout + p.stderr
    bg = (report_dir(root) / "background.md").read_text(encoding="utf-8")
    assert bg.strip() == "# 自定义背景"
    assert "本仓约定" not in bg


def test_session_convention_stale_warning_survives_convert(tmp_path: Path) -> None:
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    p1 = run(root, *BASE)
    assert p1.returncode == 2, p1.stdout + p1.stderr
    d = report_dir(root)
    payload = dict(SESSION_REVIEW)
    payload["warnings"] = [{"file": ".atlas/spec/conventions/errors.md",
                            "type": "convention_stale", "message": "约定第 3 行说法已被本次改动改掉"}]
    (d / "cli.json").write_text(json.dumps(payload), encoding="utf-8")
    p2 = run(root, *BASE)
    assert p2.returncode == 0, p2.stdout + p2.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert any("convention_stale" in w for w in review.get("cli_warnings", [])), review.get("cli_warnings")


# ── RFC-20261230-01 子案 A（issue #157）：--staged 应审口径 ─────────────────────


def _stage_args(**over):
    base = dict(staged=True, ref_from="main", ref_to="HEAD", round=1,
                background=None, prd=None, cases=None, requirement=None)
    base.update(over)
    return argparse.Namespace(**base)


def test_staged_dispatch_lists_all_staged_candidates_for_selection(tmp_path: Path) -> None:
    """M434（RFC-20261230-01 子案 A，issue #157）：--staged 派工单须列出全部暂存候选，
    并要求 round 1 全部列入 coverage.selected[]/completed[]（落刀变异：候选列表循环置空即红）。"""
    mod = _load_review_module()
    root = make_project(tmp_path, impl_review=False)
    agent_dir = tmp_path / "agent"
    agent_dir.mkdir()
    bg = tmp_path / "bg.md"
    bg.write_text("# bg\n", encoding="utf-8")
    packet = mod.write_review_request(
        "U", _stage_args(round=1), bg, None, agent_dir / "cli.json", agent_dir, root,
        scope_candidates=["server/a.py", "server/b.py"], task_paths=["server/a.py"])
    text = packet.read_text(encoding="utf-8")
    sec = text.split("## 审查范围", 1)[1].split("\n## ", 1)[0]
    assert "`server/b.py`" in sec, sec
    assert "selected[]" in sec and "全部同时列入" in sec, sec
    assert "疑似超出任务卡" not in sec, sec
    assert "- 应审口径：" in sec, sec


def test_staged_dispatch_round2_points_to_must_review_not_full_candidates(tmp_path: Path) -> None:
    """round ≥ 2 的 --staged 派工单不重列含继承条目的候选全集，只指向「本轮必审」。"""
    root = make_project(tmp_path, impl_review=False)
    (root / "src" / "b.ts").write_text("export const b = 1\n", encoding="utf-8")
    init_git(root)
    stage(root, "src/a.ts", "export const a = 2\n")
    stage(root, "src/b.ts", "export const b = 2\n")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 2
    d = report_dir(root)
    (d / "cli.json").write_text(json.dumps(_two_file_session_review()), encoding="utf-8")
    assert run(root, "--unit", "U", "--staged", "--round", "1").returncode == 0
    stage(root, "src/a.ts", "export const a = 3\n")
    assert run(root, "--unit", "U", "--staged", "--round", "2").returncode == 2
    req = _review_request_text(root)
    sec = req.split("## 审查范围", 1)[1].split("\n## ", 1)[0]
    assert "本轮必审" in sec, sec
    assert "不要写入" in sec and "selected[]" in sec, sec
    assert "本次暂存候选文件" not in sec, sec


def test_staged_candidates_exclude_task_cards_and_scope_lines_keep_wording(tmp_path: Path) -> None:
    """`_staged_candidates` 剔审查产物与根相对 `.atlas/tasks/`（同封口豁免面）；
    `_scope_check_lines(..., staged=...)` 的 --staged 文案不把其它暂存文件说成免审。"""
    mod = _load_review_module()
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    for rel in ("server/a.py", "server/b.py", ".atlas/tasks/TA/prd.md"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
    stage(root, "server/a.py", "a = 1\n")
    stage(root, ".atlas/tasks/TA/prd.md", "# card\n")
    cands = mod._staged_candidates(root)
    assert "server/a.py" in cands, cands
    assert ".atlas/tasks/TA/prd.md" not in cands, cands
    try:
        staged_lines = mod._scope_check_lines(
            ["server/a.py", "server/b.py"], ["server/a.py"], staged=True)
    except TypeError as exc:
        raise AssertionError(f"_scope_check_lines 缺 staged 参数：{exc}") from exc
    joined = "\n".join(staged_lines)
    assert "server/b.py" in joined and "同属本次 --staged" in joined, joined
    assert "疑似超出任务卡" not in joined, joined
    plain = "\n".join(mod._scope_check_lines(["server/a.py", "server/b.py"], ["server/a.py"]))
    assert "疑似超出任务卡" in plain, plain
    nog = "\n".join(mod._scope_check_lines(["server/a.py"], []))
    assert "未声明 `paths`" in nog, nog


def test_staged_background_carries_scope_rule_from_contract(tmp_path: Path) -> None:
    """`build_background` 在 --staged 下附 `- 应审口径：` 行（正文运行时自契约 §10.1 抽取）。"""
    from scripts import atlas_review as ar_mod

    root = make_project(tmp_path, impl_review=False)
    outdir = tmp_path / "bgout"
    bg = ar_mod.build_background(
        root, outdir, "U", _stage_args(staged=True), None,
        scope_candidates=["server/a.py", "server/b.py"], task_paths=["server/a.py"])
    text = bg.read_text(encoding="utf-8")
    assert "- 应审口径：" in text, text
    assert "全部候选文件" in text, text
    assert "selected[]" in text, text
    rule_fn = getattr(ar_mod, "_load_staged_scope_rule_text", None)
    assert callable(rule_fn), "缺 _load_staged_scope_rule_text"
    rule = rule_fn(root)
    assert rule and not rule.startswith("- "), rule
    assert f"- 应审口径：{rule}" in text, rule


def test_staged_dispatch_chain_with_full_selection_passes_scope_gate(tmp_path: Path) -> None:
    """集成接缝：派工单列出的候选集 = 暂存的两个代码文件；按清单全选后 verify 链封口通过。"""
    from _support.workflow_finish import _scope_matches

    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    (root / "server").mkdir(parents=True, exist_ok=True)
    stage(root, "server/a.py", "a = 1\n")
    stage(root, "server/b.py", "b = 1\n")
    p = run(root, "--unit", "U", "--staged")
    assert p.returncode == 2, p.stdout + p.stderr
    d = report_dir(root)
    sec = _review_request_text(root).split("## 审查范围", 1)[1].split("\n## ", 1)[0]
    listed = [ln.strip()[3:-1] for ln in sec.splitlines()
              if ln.strip().startswith("- `") and ln.strip().endswith("`")
              and ln.strip()[3:-1] in ("server/a.py", "server/b.py")]
    listed = sorted(set(listed))
    assert listed == ["server/a.py", "server/b.py"], (listed, sec)
    payload = copy.deepcopy(_two_file_session_review())
    payload["manifest"]["coverage"]["selected"] = [{"path": p_} for p_ in listed]
    payload["manifest"]["coverage"]["completed"] = [{"path": p_} for p_ in listed]
    payload["summary"]["files_reviewed"] = len(listed)
    (d / "cli.json").write_text(json.dumps(payload), encoding="utf-8")
    p2 = run(root, "--unit", "U", "--staged")
    assert p2.returncode == 0, p2.stdout + p2.stderr
    review = json.loads((d / "review.json").read_text(encoding="utf-8"))
    assert review["status"] == "PASS", review
    paths = {f["path"] for f in review["review_scope"]["files"]}
    assert {"server/a.py", "server/b.py"} <= paths, paths
    ok, why = _scope_matches(root.resolve(), review)
    assert ok, why


def test_staged_candidates_exempt_declared_review_extras(tmp_path: Path) -> None:
    """M441（RFC-20261230-02 子案 C / #165）：变更/缺陷卡下 `_staged_candidates` 与
    `_inherit_prior_scope` 均剔除 `declared_review_extras`；损坏 record.json 安全回落。"""
    from _support.bug_record import new_record, write_record

    mod = _load_review_module()
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    base_dir = root / "product" / "requirements" / "demo"
    base_dir.mkdir(parents=True, exist_ok=True)
    (base_dir / "requirement.md").write_text(
        "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    (base_dir / "items.md").write_text(
        "| ID | 原文 |\n|---|---|\n| R-01 | 初始条目 |\n", encoding="utf-8")
    req_rel = "product/requirements/demo/bugs/BUG-20261230-01"
    req_dir = root / req_rel
    req_dir.mkdir(parents=True, exist_ok=True)
    report_rel = f"{req_rel}/work/缺陷报告.md"
    (req_dir / "work").mkdir(parents=True, exist_ok=True)
    (req_dir / "requirement.md").write_text(
        "# Bug\n\n**类型**：缺陷\n**关联需求**：demo#R-01\n**状态**：已确认\n", encoding="utf-8")
    (req_dir / "items.md").write_text("# items\n", encoding="utf-8")
    report_body = "# report\n"
    (root / report_rel).write_text(report_body, encoding="utf-8", newline="\n")
    import hashlib
    report_sha = hashlib.sha256((root / report_rel).read_bytes()).hexdigest()
    rec = new_record("BUG-20261230-01", "demo#R-01", "test", report_sha,
                     report_path="work/缺陷报告.md", source_mode="staged")
    write_record(req_dir, rec, root=root)
    extras = [
        f"{req_rel}/requirement.md",
        f"{req_rel}/items.md",
        f"{req_rel}/record.json",
        report_rel,
    ]
    for rel in extras:
        stage(root, rel, (root / rel).read_text(encoding="utf-8"))
    (root / "server").mkdir(parents=True, exist_ok=True)
    (root / "server").mkdir(parents=True, exist_ok=True)
    stage(root, "server/app.py", "x = 1\n")
    task = {"id": "T-BUG", "requirement_root": req_rel}

    # active_task=None ⇒ 保持旧行为（含回推产物）
    assert "server/app.py" in mod._staged_candidates(root)
    assert f"{req_rel}/record.json" in mod._staged_candidates(root)
    # active_task 传入 ⇒ 剔除全部回推登记豁免产物
    cands = mod._staged_candidates(root, active_task=task)
    assert cands == ["server/app.py"], cands

    # 损坏 record.json ⇒ 安全回落为空豁免（fail-closed）
    (req_dir / "record.json").write_text("{broken json", encoding="utf-8")
    cands_broken = mod._staged_candidates(root, active_task=task)
    assert f"{req_rel}/record.json" in cands_broken, cands_broken


def test_load_dispatch_validates_required_files_shape(tmp_path: Path) -> None:
    """load_dispatch 显式校验 required_files 类型并支持空列表（round ≥ 2 全可继承）。"""
    mod = _load_review_module()
    d = tmp_path / "out"
    d.mkdir()
    cand = {"mode": "staged", "sha256": "a" * 64, "base": "HEAD", "head": "INDEX", "files": []}
    mod.write_dispatch(d, "U", 2, cand, required_files=[], required_kind="incremental_must")
    loaded = mod.load_dispatch(d)
    assert loaded is not None and loaded["required_files"] == []
    # 畸形 required_files（字符串 / 空元素）⇒ 视为未绑定 None
    bad = dict(loaded, required_files="src/a.ts")
    (d / "review-dispatch.json").write_text(json.dumps(bad), encoding="utf-8")
    assert mod.load_dispatch(d) is None
    bad2 = dict(loaded, required_files=["src/a.ts", ""])
    (d / "review-dispatch.json").write_text(json.dumps(bad2), encoding="utf-8")
    assert mod.load_dispatch(d) is None


def test_staged_candidate_exempts_declared_review_extras_single_and_multi_tree(tmp_path: Path, monkeypatch) -> None:
    """M446（RFC-20261231-01 子案 C / #170）：单树与多树模式下 `staged_candidate(..., active_task=task)`
    均豁免 `declared_review_extras`（改写 record.json 摘要不变，改写代码文件摘要必变）。"""
    import hashlib
    from _support.bug_record import new_record, write_record

    mod = _load_review_module()
    root = make_project(tmp_path, impl_review=False)
    init_git(root)
    base_dir = root / "product" / "requirements" / "demo"
    base_dir.mkdir(parents=True, exist_ok=True)
    (base_dir / "requirement.md").write_text(
        "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n", encoding="utf-8")
    (base_dir / "items.md").write_text("| ID | 原文 |\n|---|---|\n| R-01 | x |\n", encoding="utf-8")
    req_rel = "product/requirements/demo/bugs/BUG-20261231-01"
    req_dir = root / req_rel
    (req_dir / "work").mkdir(parents=True, exist_ok=True)
    (req_dir / "requirement.md").write_text(
        "# Bug\n\n**类型**：缺陷\n**关联需求**：demo#R-01\n**状态**：已确认\n", encoding="utf-8")
    (req_dir / "items.md").write_text("# items\n", encoding="utf-8")
    report_rel = f"{req_rel}/work/缺陷报告.md"
    (root / report_rel).write_text("# r1\n", encoding="utf-8", newline="\n")
    rec = new_record("BUG-20261231-01", "demo#R-01", "test",
                     hashlib.sha256((root / report_rel).read_bytes()).hexdigest(),
                     report_path="work/缺陷报告.md", source_mode="staged")
    write_record(req_dir, rec, root=root)
    (root / "server").mkdir(parents=True, exist_ok=True)
    stage(root, "server/app.py", "x = 1\n")
    stage(root, f"{req_rel}/record.json", (req_dir / "record.json").read_text(encoding="utf-8"))
    stage(root, f"{req_rel}/requirement.md", (req_dir / "requirement.md").read_text(encoding="utf-8"))
    task = {"id": "T-BUG", "requirement_root": req_rel}

    c1 = mod.staged_candidate(root, active_task=task)
    assert [f["path"] for f in c1["files"]] == ["server/app.py"], c1["files"]
    # 改写豁免产物 record.json 并重新暂存 ⇒ sha256 不变
    stage(root, f"{req_rel}/record.json", (req_dir / "record.json").read_text(encoding="utf-8") + "\n")
    c2 = mod.staged_candidate(root, active_task=task)
    assert c2["sha256"] == c1["sha256"]
    # 多树模式（root + member）同样按 full_rel 豁免 declared_review_extras（防仅比对树内相对路径失效）
    from _support import workflow_finish as wf
    member = root / "member"
    member.mkdir(parents=True, exist_ok=True)
    (member / "base.py").write_text("b = 0\n", encoding="utf-8")
    init_git(member)
    stage(member, "m.py", "m = 1\n")
    (member / "doc").mkdir(parents=True, exist_ok=True)
    stage(member, "doc/exempt.md", "# exempt\n")
    monkeypatch.setattr(
        wf, "declared_review_extras",
        lambda _r, _t: {"member/doc/exempt.md", f"{req_rel}/record.json", f"{req_rel}/requirement.md"},
    )
    trees = [
        {"root": ".", "hash_source": "index", "base": "HEAD", "head": "INDEX"},
        {"root": "member", "hash_source": "index", "base": "HEAD", "head": "INDEX"},
    ]
    mc = mod.staged_candidate(root, trees, active_task=task)
    assert [f["path"] for f in mc["files"]] == ["member/m.py", "server/app.py"], mc["files"]
    # 改写代码文件 ⇒ sha256 必变
    stage(root, "server/app.py", "x = 2\n")
    c3 = mod.staged_candidate(root, active_task=task)
    assert c3["sha256"] != c1["sha256"]
