#!/usr/bin/env python3
"""Cross-platform core workflow smoke test & normalized state snapshot verification."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from _platform import rmtree_force, write_py_cli_shim

PKG_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = PKG_ROOT / "tests" / "fixtures" / "cross_platform_core"
FAKE_REVIEW_SRC = PKG_ROOT / "tests" / "fixtures" / "fake_review_cli.py"
EXPECTED_STATE_PATH = FIXTURE_DIR / "expected_state.json"
ATLAS_JS = PKG_ROOT / "bin" / "atlas.js"


def _cli_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["ATLAS_PYTHON"] = sys.executable
    env.pop("FAKE_FAIL_ONCE", None)
    env.pop("FAKE_FAIL_MARKER", None)
    env.pop("FAKE_REVIEW_FILE", None)
    if extra:
        env.update(extra)
    return env


def _run_atlas(repo: Path, *args: str, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["node", str(ATLAS_JS), *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=_cli_env(env_extra),
        timeout=120,
    )


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def _copy_fixture_lf(src_dir: Path, dst_dir: Path) -> None:
    for item in sorted(src_dir.rglob("*")):
        rel = item.relative_to(src_dir)
        if rel.name == "expected_state.json":
            continue
        target = dst_dir / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif item.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            data = item.read_bytes().replace(b"\r\n", b"\n")
            target.write_bytes(data)


def test_placeholder_init_check_fast_exits_one(tmp_path: Path) -> None:
    """Placeholder scaffold from fresh `atlas init` must fail `check --fast` with exit 1."""
    repo = tmp_path / "新项目 占位符"
    repo.mkdir(parents=True)
    init_res = _run_atlas(repo, "init", "--target", str(repo), "--no-skill", "--no-wiring")
    assert init_res.returncode == 0, init_res.stdout + init_res.stderr
    chk_res = _run_atlas(repo, "check", "--fast", "--root", str(repo))
    assert chk_res.returncode == 1, chk_res.stdout + chk_res.stderr


def test_cross_platform_core_full_lifecycle(tmp_path: Path) -> None:
    """Execute init -> check --fast -> plan -> dispatch -> verify (dirty/fail/pass) -> finish -> update --dry-run."""
    repo = tmp_path / "项目 样例"
    repo.mkdir(parents=True)
    _copy_fixture_lf(FIXTURE_DIR, repo)

    shim_dir = tmp_path / "review shim 目录"
    review_cli = write_py_cli_shim(
        shim_dir,
        "fake_review_cli",
        FAKE_REVIEW_SRC.read_text(encoding="utf-8"),
    )
    stack_path = repo / "product" / "stack-profile.yaml"
    stack_text = stack_path.read_bytes().decode("utf-8").rstrip("\n")
    cli_yaml = str(review_cli).replace("'", "''")
    stack_text += f"\nimpl_review:\n  executor: cli\n  cli: '{cli_yaml}'\n  llm: fake-model\n"
    stack_path.write_bytes(stack_text.encode("utf-8"))

    for args in (
        ("init", "-q"),
        ("config", "core.autocrlf", "false"),
        ("config", "user.name", "Atlas Smoke"),
        ("config", "user.email", "smoke@example.invalid"),
        ("add", "-A"),
        ("commit", "-qm", "initial fixture"),
    ):
        g = _git(repo, *args)
        assert g.returncode == 0, g.stdout + g.stderr

    try:
        # 2. init + check --fast (valid fixture => exit 0)
        init_res = _run_atlas(
            repo, "init", "--target", str(repo), "--assets-root", "product", "--no-skill", "--no-wiring"
        )
        assert init_res.returncode == 0, init_res.stdout + init_res.stderr
        chk_res = _run_atlas(repo, "check", "--fast", "--root", str(repo))
        assert chk_res.returncode == 0, chk_res.stdout + chk_res.stderr

        # 3. workflow plan -> dispatch
        req_file = repo / "product" / "requirements" / "REQ-001" / "requirement.md"
        plan_res = _run_atlas(
            repo, "workflow", "plan", "--root", str(repo), "--unit", "REQ-001",
            "--requirement", str(req_file), "--paths", "src/app.py",
        )
        assert plan_res.returncode == 0, plan_res.stdout + plan_res.stderr
        disp_res = _run_atlas(repo, "workflow", "dispatch", "--root", str(repo), "--unit", "REQ-001")
        assert disp_res.returncode == 0, disp_res.stdout + disp_res.stderr

        # 4. staged + unstaged dirty worktree => verify exits 2 with worktree_dirty, then checkout restores worktree
        app_file = repo / "src" / "app.py"
        app_file.write_bytes(b"VALUE = 2\n")
        assert _git(repo, "add", "src/app.py").returncode == 0
        app_file.write_bytes(b"VALUE = 3  # unstaged dirty\n")

        dirty_res = _run_atlas(repo, "workflow", "verify", "--root", str(repo), "--unit", "REQ-001")
        assert dirty_res.returncode == 2, dirty_res.stdout + dirty_res.stderr
        dirty_msg = dirty_res.stdout + dirty_res.stderr
        assert "未暂存改动" in dirty_msg or "worktree_dirty" in dirty_msg, dirty_msg
        dirty_attempts = [
            json.loads(ln)
            for ln in (repo / ".atlas" / "tasks" / "REQ-001" / "attempts.jsonl").read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        assert dirty_attempts[-1]["cause"] == "worktree_dirty" and dirty_attempts[-1]["charged"] is False

        assert _git(repo, "checkout", "--", "src/app.py").returncode == 0
        assert _git(repo, "diff", "--quiet").returncode == 0
        staged_names = _git(repo, "diff", "--cached", "--name-only").stdout.splitlines()
        assert "src/app.py" in staged_names, staged_names

        # 5. clean staged + FAKE_FAIL_ONCE=1 => non-zero & attempt recorded; then retry => PASS
        marker = tmp_path / "fixture-state" / "fail-once.marker"
        fail_res = _run_atlas(
            repo, "workflow", "verify", "--root", str(repo), "--unit", "REQ-001",
            env_extra={
                "FAKE_FAIL_ONCE": "1",
                "FAKE_FAIL_MARKER": str(marker),
                "FAKE_REVIEW_FILE": "src/app.py",
            },
        )
        assert fail_res.returncode != 0, fail_res.stdout + fail_res.stderr
        assert marker.is_file(), "FAKE_FAIL_ONCE marker was not created"

        marker.unlink(missing_ok=True)
        pass_res = _run_atlas(
            repo, "workflow", "verify", "--root", str(repo), "--unit", "REQ-001",
            env_extra={"FAKE_REVIEW_FILE": "src/app.py"},
        )
        assert pass_res.returncode == 0, pass_res.stdout + pass_res.stderr
        review_files = list((repo / "product" / "reviews").glob("*-impl-review-REQ-001/review.json"))
        assert len(review_files) == 1, review_files
        review_data = json.loads(review_files[0].read_text(encoding="utf-8"))
        assert review_data.get("status") == "PASS", review_data

        # 6. workflow finish => task archived
        finish_res = _run_atlas(repo, "workflow", "finish", "--root", str(repo), "--unit", "REQ-001")
        assert finish_res.returncode == 0, finish_res.stdout + finish_res.stderr

        # 7. update --dry-run preserves .atlas/VERSION and worktree bytes
        version_file = repo / ".atlas" / "VERSION"
        version_before = version_file.read_bytes()
        status_before = _git(repo, "status", "--porcelain").stdout
        dry_res = _run_atlas(
            repo, "update", "--target", str(repo), "--dry-run", "--no-skill", "--no-wiring"
        )
        assert dry_res.returncode == 0, dry_res.stdout + dry_res.stderr
        assert version_file.read_bytes() == version_before
        assert _git(repo, "status", "--porcelain").stdout == status_before

        archived_tasks = list((repo / ".atlas" / "tasks" / "archive").glob("*/REQ-001/task.json"))
        assert len(archived_tasks) == 1, archived_tasks
        task_dir = archived_tasks[0].parent
        task_data = json.loads(archived_tasks[0].read_text(encoding="utf-8"))
        attempts_path = task_dir / "attempts.jsonl"
        attempts = [
            {
                "cmd": row.get("cmd"),
                "cause": row.get("cause"),
                "charged": row.get("charged"),
            }
            for row in (
                json.loads(line)
                for line in attempts_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
        ]

        receipt_path = repo / ".atlas" / "runs" / "workflow-receipt.json"
        if receipt_path.is_file():
            receipt_raw = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt_files = sorted(
                item.get("path", "")
                for item in (receipt_raw.get("reviewed_files") or receipt_raw.get("files") or [])
                if isinstance(item, dict)
            )
            receipt_snap = {
                "has_receipt": True,
                "mode": receipt_raw.get("mode"),
                "files_sorted": receipt_files,
            }
        else:
            receipt_snap = {"has_receipt": False, "mode": "absent", "files_sorted": []}

        snapshot = {
            "unit": "REQ-001",
            "task_status": task_data.get("status"),
            "review_conclusion": review_data.get("status"),
            "verify_status": pass_res.returncode,
            "finish_status": finish_res.returncode,
            "receipt": receipt_snap,
            "attempts": attempts,
        }
        snapshot_out = tmp_path / "state-snapshot.json"
        snapshot_out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        expected = json.loads(EXPECTED_STATE_PATH.read_text(encoding="utf-8"))
        assert snapshot == expected, json.dumps(snapshot, ensure_ascii=False, indent=2)
    finally:
        rmtree_force(repo)
        rmtree_force(shim_dir)
