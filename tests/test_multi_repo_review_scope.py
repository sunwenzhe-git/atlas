#!/usr/bin/env python3
"""多仓逐树内容封口（RFC-20261223-04）回归。

覆盖：显式 `--tree` 解析、v2 manifest 逐树文件归属、成员删除的 `base_sha256`
基线锚、篡改可检出、单树/普通仓回落。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from _platform import write_py_cli_shim

PKG_ROOT = Path(__file__).resolve().parents[1]
REVIEW = PKG_ROOT / "scripts" / "atlas_review.py"
SCOPE = PKG_ROOT / "scripts" / "review_scope.py"

FAKE_CLI = '''#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv[1:]
if "--preview" in args:
    print("Will review 2")
    sys.exit(0)
out = Path(args[args.index("--output") + 1])
out.write_text(json.dumps({
    "status": "completed",
    "summary": {"files_reviewed": 2, "comments": 0},
    "comments": [], "warnings": [],
    "manifest": {"coverage": {
        "completed": [{"path": "src/a.ts"}, {"path": "web/x.ts"}],
        "selected": [{"path": "src/a.ts"}, {"path": "web/x.ts"}],
        "failed": [], "waived": [], "reused": [],
    }},
}), encoding="utf-8")
'''


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(root), check=True, capture_output=True, text=True)


def make_root(tmp_path: Path, *, executor: str | None = None) -> Path:
    (tmp_path / "src").mkdir(parents=True)
    (tmp_path / "src" / "a.ts").write_text("export const a = 1\n", encoding="utf-8")
    (tmp_path / "product").mkdir()
    cli = write_py_cli_shim(tmp_path, "fake_cli", FAKE_CLI)
    (tmp_path / "product" / "stack-profile.yaml").write_text(
        "product: Demo\norigin: greenfield\n"
        "apps:\n  - name: web\n    path: src\n    kind: frontend\n    role: landing\n"
        "    stack: React\n"
        "adapters:\n  routes: null\n  api: null\n  models: null\n  tests: null\n"
        "e2e:\n  runner: node-playwright\n"
        "impl_review:\n" + (f"  executor: {executor}\n" if executor else "")
        + "  cli: " + str(cli) + "\n  llm: fake-model\n",
        encoding="utf-8")
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "atlas@example.invalid")
    git(tmp_path, "config", "user.name", "Atlas Test")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "root")
    return tmp_path


def add_member(root: Path) -> Path:
    web = root / "web"
    web.mkdir()
    (web / "x.ts").write_text("export const x = 1\n", encoding="utf-8")
    git(web, "init", "-q")
    git(web, "config", "user.email", "atlas@example.invalid")
    git(web, "config", "user.name", "Atlas Test")
    git(web, "add", "-A")
    git(web, "commit", "-qm", "member")
    return web


def run_review(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(REVIEW), "--root", str(root), *args],
                          capture_output=True, text=True, timeout=180)


def test_multi_tree_staged_review_seals_member(tmp_path: Path) -> None:
    root = make_root(tmp_path, executor="session")
    web = add_member(root)
    (web / "x.ts").write_text("export const x = 2\n", encoding="utf-8")
    git(web, "add", "-A")

    report = _review_member(root)
    review = json.loads((report / "review.json").read_text(encoding="utf-8"))
    assert review["review_scope"]["schema_version"] == 2
    assert [t["root"] for t in review["review_scope"]["trees"]] == [".", "web"]
    by_path = {f["path"]: f for f in review["review_scope"]["files"]}
    assert by_path["web/x.ts"]["tree"] == "web"


def _review_member(root: Path) -> Path:
    p = run_review(root, "--unit", "U", "--staged", "--tree", ".", "--tree", "web",
                   "--expected-files", "2")
    assert p.returncode == 2 and "PENDING" in p.stdout, p.stdout + p.stderr
    report = sorted((root / "product" / "reviews").glob("*-impl-review-U"))[-1]
    (report / "cli.json").write_text(json.dumps({
        "status": "completed", "executor": "session-subagent",
        "summary": {"files_reviewed": 2, "comments": 0},
        "focus_questions": {
            "impact_radius": "none",
            "responsibility": "none",
            "special_cases_legacy": "none",
        },
        "comments": [], "warnings": [],
        "manifest": {"coverage": {
            "selected": [{"path": "src/a.ts"}, {"path": "web/x.ts"}],
            "completed": [{"path": "src/a.ts"}, {"path": "web/x.ts"}],
            "failed": [], "waived": [], "reused": [],
        }},
    }), encoding="utf-8")
    p = run_review(root, "--unit", "U", "--staged", "--tree", ".", "--tree", "web",
                   "--expected-files", "2")
    assert p.returncode == 0, p.stdout + p.stderr
    return report


def test_multi_tree_status_checks_only_current_candidate(tmp_path: Path) -> None:
    from _support import change_set, workflow_progress as wp, workflow_verify as wv

    root = make_root(tmp_path, executor="session")
    web = add_member(root)
    (web / "x.ts").write_bytes(b"export const x = 2\n")
    git(web, "add", "x.ts")
    task_dir = root / ".atlas/tasks/U"
    task_dir.mkdir(parents=True)
    task = {"id": "U", "status": "in_progress", "_dir": str(task_dir)}
    wv.ExplicitCheck(root, task_dir, "U", [".", "web"], command="lint").record("failed")
    (root / "src/a.ts").write_bytes(b"export const a = 2\n")
    git(root, "add", "src/a.ts")
    _review_member(root)

    def actions():
        return [wp.task_next_action(root, task, has_dispatch=True, staged_loader=loader)["stage"]
                for loader in (None, lambda: change_set.staged_files(root))]

    assert wv.check_state_blocker(root, task_dir) is None
    assert actions() == ["finish", "finish"]
    wv.ExplicitCheck(root, task_dir, "U", [".", "web"], command="lint").record("failed")
    assert actions() == ["verify", "verify"]


def test_multi_tree_deletion_has_base_anchor_and_verify_detects_tamper(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    web = add_member(root)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=web, check=True,
                              capture_output=True, text=True).stdout.strip()
    git(web, "rm", "-q", "x.ts")

    out = root / "scope.json"
    p = subprocess.run([sys.executable, str(SCOPE), "manifest", "--root", str(root),
                        "--tree", ".", "--tree", "web", "--reviewed-files", "web/x.ts",
                        "--hash-source", "index", "--base", "HEAD", "--head", "INDEX",
                        "--out", str(out)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    manifest = json.loads(out.read_text(encoding="utf-8"))
    entry = next(f for f in manifest["files"] if f["path"] == "web/x.ts")
    assert entry["sha256"] == "absent" and len(entry["base_sha256"]) == 64

    v = subprocess.run([sys.executable, str(SCOPE), "verify", "--root", str(root),
                        "--manifest", str(out)], capture_output=True, text=True)
    assert v.returncode == 0, v.stdout

    entry["base_sha256"] = "0" * 64
    bad = root / "bad.json"
    bad.write_text(json.dumps(manifest), encoding="utf-8")
    v = subprocess.run([sys.executable, str(SCOPE), "verify", "--root", str(root),
                        "--manifest", str(bad)], capture_output=True, text=True)
    assert v.returncode != 0


def test_resolve_review_trees_without_solution_is_root(tmp_path: Path) -> None:
    from _support import review_scope_core as core
    root = make_root(tmp_path)
    assert core.resolve_review_trees(root, None) == ["."]


def test_tree_root_must_be_independent_git_checkout(tmp_path: Path) -> None:
    from _support import review_scope_core as core
    root = make_root(tmp_path)
    (root / "plain").mkdir()
    (root / "plain" / "x.ts").write_text("x\n", encoding="utf-8")
    with pytest.raises(core.ScopeError):
        core.pin_trees(root, [".", "plain"], base="HEAD", head="INDEX", hash_source="index")


def test_finish_scope_matches_multi_tree_and_detects_member_change(tmp_path: Path) -> None:
    from _support import review_scope_core as core
    from _support import workflow_finish
    root = make_root(tmp_path)
    web = add_member(root)
    (web / "x.ts").write_text("export const x = 2\n", encoding="utf-8")
    git(web, "add", "-A")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    manifest = core.build_manifest(root, ["web/x.ts"], trees=trees, pin_refs=False,
                                   hash_source="index", round_no=1)
    data = {"schema_version": 4, "review_scope": {
        "schema_version": 2, "manifest": "scope-manifest.json",
        "sha256": manifest["scope_sha256"], "hash_source": "index",
        "trees": manifest["trees"], "files": manifest["files"]}}
    ok, why = workflow_finish._scope_matches(root, data)
    assert ok, why
    (web / "x.ts").write_text("export const x = 3\n", encoding="utf-8")
    git(web, "add", "-A")
    ok, why = workflow_finish._scope_matches(root, data)
    assert not ok and "内容已变" in why


def test_worktree_staleness_is_tree_aware(tmp_path: Path) -> None:
    from _support import change_set
    from _support import review_scope_core as core
    root = make_root(tmp_path)
    web = add_member(root)
    (web / "x.ts").write_text("export const x = 2\n", encoding="utf-8")
    git(web, "add", "-A")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    stale = change_set.worktree_staleness(root, "U", trees=trees)
    assert any(f["path"] == "web/x.ts" for f in stale["files"])


def test_workflow_verify_helpers_include_member_tree(tmp_path: Path) -> None:
    import argparse
    from scripts import atlas_workflow as wf
    from _support import change_set
    from _support import review_scope_core as core
    root = make_root(tmp_path)
    web = add_member(root)
    (web / "x.ts").write_text("export const x = 2\n", encoding="utf-8")
    git(web, "add", "-A")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    assert wf._has_staged_changes(root, [".", "web"])
    scope = change_set.scope_paths(root, "U", trees=trees)
    assert "web/x.ts" in scope
    assert wf._worktree_drift(root, scope, trees=trees) == []
    args = argparse.Namespace(unit="U", tree=[".", "web"])
    assert wf._resolve_verify_trees(root, args, {"paths": ["web/x.ts"]}) == [".", "web"]


def test_replaced_member_deletion_requires_new_review(tmp_path: Path) -> None:
    from _support import change_set, review_scope_core as core, workflow_progress as wp
    from _support.workflow_finish import _scope_matches

    root = make_root(tmp_path)
    web = add_member(root)
    git(web, "rm", "-q", "x.ts")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    manifest = core.build_manifest(root, ["web/x.ts"], trees=trees, pin_refs=False,
                                   hash_source="index", round_no=1)
    scope = {**manifest, "sha256": manifest["scope_sha256"]}
    report = {"review_scope": scope}
    assert _scope_matches(root, report) == (True, "")
    (web / "x.ts").write_text("export const x = 99\n", encoding="utf-8")
    git(web, "add", "x.ts")
    git(web, "commit", "-qm", "new deletion baseline")
    git(web, "rm", "-q", "x.ts")
    staged = change_set.staged_files(root, trees)
    ok, why = _scope_matches(root, report)
    assert not ok and "web/x.ts" in why
    drift, why = wp._scope_drift(root, scope, staged, set())
    assert drift and "web/x.ts" in why


def test_progress_scope_drift_is_tree_aware(tmp_path: Path) -> None:
    from _support import change_set, workflow_progress as wp
    from _support import review_scope_core as core
    root = make_root(tmp_path)
    web = add_member(root)
    (web / "x.ts").write_text("export const x = 2\n", encoding="utf-8")
    git(web, "add", "-A")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    manifest = core.build_manifest(root, ["web/x.ts"], trees=trees, pin_refs=False,
                                   hash_source="index", round_no=1)
    scope = {"schema_version": 2, "sha256": manifest["scope_sha256"],
             "hash_source": "index", "trees": manifest["trees"], "files": manifest["files"]}
    staged = change_set.staged_files(root, trees)
    assert wp._scope_drift(root, scope, staged, set()) == (False, "")

    (web / "x.ts").write_text("export const x = 3\n", encoding="utf-8")
    git(web, "add", "-A")
    staged = change_set.staged_files(root, trees)
    drift, why = wp._scope_drift(root, scope, staged, set())
    assert drift and "内容已变" in why


def test_solution_members_resolve_trees(tmp_path: Path) -> None:
    from _support import review_scope_core as core
    root = make_root(tmp_path)
    add_member(root)
    (root / "atlas.solution.yaml").write_text(
        "version: 2\nsolution: demo\nmode: federated\n"
        "members:\n  - name: web\n    path: web\n    assets: member\n",
        encoding="utf-8")
    assert core.resolve_review_trees(root, None) == [".", "web"]


def test_finish_scope_matches_multi_tree_detects_member_mode_change(tmp_path: Path) -> None:
    """文件模式入身份逐树生效（M414 组）——成员树 blob 不变、索引模式 100644 → 100755 ⇒ 封口红并点名
    成员树路径；摘掉封口对模式的比对 ⇒ 本钉红。"""
    from _support import review_scope_core as core
    from _support import workflow_finish

    root = make_root(tmp_path)
    web = add_member(root)
    (web / "x.ts").write_text("export const x = 2\n", encoding="utf-8")
    git(web, "add", "-A")
    trees = core.pin_trees(root, [".", "web"], base="HEAD", head="INDEX", hash_source="index")
    manifest = core.build_manifest(root, ["web/x.ts"], trees=trees, pin_refs=False,
                                   hash_source="index", round_no=1)
    entry = manifest["files"][0]
    assert entry["tree"] == "web" and entry["git_mode"] == "100644"
    data = {"schema_version": 4, "review_scope": {
        "schema_version": 2, "manifest": "scope-manifest.json",
        "sha256": manifest["scope_sha256"], "hash_source": "index",
        "trees": manifest["trees"], "files": manifest["files"]}}
    assert workflow_finish._scope_matches(root, data) == (True, "")

    git(web, "update-index", "--chmod=+x", "x.ts")  # 成员树：blob 不变，只有模式变
    ok, why = workflow_finish._scope_matches(root, data)
    assert not ok and "web/x.ts" in why and "文件模式" in why, why


def test_resolve_commit_rejects_sha256_repo_instead_of_unborn_head(tmp_path: Path) -> None:
    """SHA-256 仓已有真实提交时，_resolve_commit 不得落入 allow_unborn_head 返回空串。"""
    from _support import review_scope_core as core

    sha256_repo = tmp_path / "sha256_repo"
    sha256_repo.mkdir()
    git(sha256_repo, "init", "--object-format=sha256", "-q")
    git(sha256_repo, "config", "user.email", "atlas@example.invalid")
    git(sha256_repo, "config", "user.name", "Atlas Test")
    (sha256_repo / "a.txt").write_text("hello\n", encoding="utf-8")
    git(sha256_repo, "add", "a.txt")
    git(sha256_repo, "commit", "-qm", "init sha256")
    oid = git(sha256_repo, "rev-parse", "HEAD").stdout.strip()
    assert len(oid) == 64

    with pytest.raises(core.ScopeError, match="40 位"):
        core._resolve_commit(sha256_repo, "HEAD", allow_unborn_head=True)
    with pytest.raises(core.ScopeError, match="40 位"):
        core.pin_trees(sha256_repo, ["."], base="HEAD", head="INDEX", hash_source="index")

    unborn_repo = tmp_path / "unborn_repo"
    unborn_repo.mkdir()
    git(unborn_repo, "init", "-q")
    assert core._resolve_commit(unborn_repo, "HEAD", allow_unborn_head=True) == ""
    with pytest.raises(core.ScopeError):
        core._resolve_commit(unborn_repo, "HEAD", allow_unborn_head=False)