#!/usr/bin/env python3
"""发版门：`SEAL_UPSTREAM_BIND_FROM` ⇔ D 批首个 tag 的 UTC 日期（RFC-20261111-03 D-48）。

skip 语义写死：无 `GITHUB_REF_TYPE` / 不是 `tag`、常量 `None`、找不到写入常量值的提交、
该提交尚未被任何 tag 包含 ⇒ skip；否则取**最早包含该提交的 tag** 并断言 UTC 日期相等。

另含发版提交白名单门（2026-11-21 复盘 R5，`scripts/release.py
check_release_commit_scope`）：`chore(release)` 提交只准含版本落点——治 G1
（`787dd42` 经「手工预制发版提交」旁路夹带 install.py/golden/specs 20 文件，
10-25 守卫只查工作树、查不到已提交内容）。
"""
from __future__ import annotations

import importlib.util
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load_core():
    path = PKG_ROOT / "_support" / "solution.py"
    spec = importlib.util.spec_from_file_location("_atlas_release_gate_core", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = _load_core()


def tag_utc_date(ref: str) -> str:
    """tag 指向提交的 UTC 日期（`%cI` ⇒ UTC）。"""
    out = subprocess.run(
        ["git", "-C", str(PKG_ROOT), "log", "-1", "--format=%cI", ref, "--"],
        check=True, capture_output=True, text=True).stdout.strip()
    return datetime.fromisoformat(out).astimezone(timezone.utc).date().isoformat()


def test_seal_upstream_bind_constant_matches_first_d_tag() -> None:
    """D-48：`SEAL_UPSTREAM_BIND_FROM` == D 批首个 tag 的 UTC 日期。

    与 D-40 同构：非 tag 环境 / 常量未武装 ⇒ skip；武装后只认「引入该常量值
    的提交被最早一个 tag 包含」的日期——后期 tag 不会误判。
    """
    if os.environ.get("GITHUB_REF_TYPE") != "tag":
        pytest.skip("未在发布 tag 上运行（GITHUB_REF_TYPE != tag）")
    if core.SEAL_UPSTREAM_BIND_FROM is None:
        pytest.skip("SEAL_UPSTREAM_BIND_FROM 未武装（D 批发版时必须填首个 tag 的 UTC 日期）")
    log = subprocess.run(
        ["git", "-C", str(PKG_ROOT), "log", "--format=%H", "-S",
         'SEAL_UPSTREAM_BIND_FROM: str | None = "', "--", "_support/solution.py"],
        capture_output=True, text=True)
    commits = [c for c in log.stdout.split() if c] if log.returncode == 0 else []
    if not commits:
        pytest.skip("找不到写入常量值的提交（浅克隆？）")
    introducing = commits[-1]  # newest-first ⇒ 最后一条是最早写入该值的提交
    tags = subprocess.run(
        ["git", "-C", str(PKG_ROOT), "tag", "--contains", introducing,
         "--sort=creatordate"],
        capture_output=True, text=True)
    names = [t for t in tags.stdout.split() if t] if tags.returncode == 0 else []
    if not names:
        pytest.skip(f"引入常量的提交 {introducing[:12]} 尚未被任何 tag 包含")
    first = names[0]
    expected = tag_utc_date(first)
    assert core.SEAL_UPSTREAM_BIND_FROM == expected, (
        f"SEAL_UPSTREAM_BIND_FROM={core.SEAL_UPSTREAM_BIND_FROM!r} 与 D 批首个 tag "
        f"{first} 的 UTC 日期 {expected!r} 不一致")


# ── 发版提交白名单（复盘 R5；判据与反例见模块 docstring）───────────────────────

def _load_release():
    path = PKG_ROOT / "scripts" / "release.py"
    spec = importlib.util.spec_from_file_location("_atlas_release_scope", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


release = _load_release()


def _git(tmp: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(tmp), *args],
                       capture_output=True, text=True, check=True)
    return r.stdout


def _mk_repo(tmp: Path) -> Path:
    """最小 git 仓：已含 package.json / README 两落点的初始提交。"""
    subprocess.run(["git", "init", "-q", str(tmp)], check=True)
    _git(tmp, "config", "user.email", "t@example.com")
    _git(tmp, "config", "user.name", "t")
    (tmp / "package.json").write_text('{"version": "0.0.1"}', encoding="utf-8")
    (tmp / "README.md").write_text("x", encoding="utf-8")
    _git(tmp, "add", "-A")
    _git(tmp, "commit", "-q", "-m", "init")
    return tmp


def test_release_commit_with_targets_only_passes(tmp_path) -> None:
    """发版 chore 只含版本落点 ⇒ 放行（不抛）。"""
    _mk_repo(tmp_path)
    (tmp_path / "CHANGELOG.md").write_text("# 更新日志\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "chore(release): v0.0.2")
    release.check_release_commit_scope(tmp_path)


def test_release_commit_carrying_code_must_fail(tmp_path) -> None:
    """反例（G1 形态）：发版 chore 夹带代码文件 ⇒ 必红；拆出后复绿。

    `787dd42` 实证：预制发版提交 + 复用发版旁路绕过了 10-25 工作树守卫——
    本门查的是提交内容本身，工作树是否干净无关。
    """
    _mk_repo(tmp_path)
    (tmp_path / "install.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "chore(release): v0.0.2")
    with pytest.raises(RuntimeError, match="夹带"):
        release.check_release_commit_scope(tmp_path)
    # 拆成独立提交后必须复绿
    (tmp_path / "install.py").write_text("", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "feat: 拆出的独立提交")
    release.check_release_commit_scope(tmp_path)


def test_non_release_head_is_out_of_scope(tmp_path) -> None:
    """复用普通功能提交发版是既有路径，不在本判据内（不抛）。"""
    _mk_repo(tmp_path)
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "feat: x")
    release.check_release_commit_scope(tmp_path)


REQUIRED_JOBS = (
    "POSIX batch preflight",
    "Windows smoke (Git Bash / CLI)",
    "Windows native (PowerShell, no bash)",
)


def _run(name: str, conclusion: str = "success", status: str = "completed") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion}


def test_m328_ci_gate_requires_all_jobs_and_deploy_red_blocks() -> None:
    """M328：必需 job 缺失/跳过仍放行，或 Deploy 红被放行 ⇒ 本用例红。"""
    verdict = getattr(release, "ci_gate_verdict", None)
    assert verdict is not None, "release.py 缺 ci_gate_verdict"
    # 仅文档构建完成：必需 job 尚未出现 ⇒ waiting，点名缺失项
    state, detail = verdict([_run("build")])
    assert state == "waiting" and "POSIX batch preflight" in detail
    # 必需 job 被 skipped ⇒ bad（跳过不是通过）
    runs = [_run(name) for name in REQUIRED_JOBS]
    by_name = {r["name"]: r for r in runs}
    by_name["Windows smoke (Git Bash / CLI)"]["conclusion"] = "skipped"
    state, detail = verdict(runs)
    assert state == "bad" and "Windows smoke" in detail
    # 三个必需全绿 + Deploy 红 ⇒ 仍必须拦
    state, detail = verdict([_run(name) for name in REQUIRED_JOBS]
                            + [_run("build"), _run("Deploy", "failure")])
    assert state == "bad" and "Deploy" in detail
    # 三个必需全绿 + 非必需 neutral/skipped + Deploy 绿 ⇒ green
    state, detail = verdict([_run(name) for name in REQUIRED_JOBS]
                            + [_run("build"), _run("Deploy"), _run("optional", "skipped")])
    assert state == "green", detail


def test_required_jobs_match_workflow_file() -> None:
    """REQUIRED_CI_JOBS 必须与 tests.yml 的 job 名逐字一致（防改名后发版白等）。"""
    import re
    text = (PKG_ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    names = set(re.findall(r"^    name:\s*(.+?)\s*$", text, re.M))
    assert set(release.REQUIRED_CI_JOBS) == names
    assert len(release.REQUIRED_CI_JOBS) == 3


def _make_artifact_zip(
    marker: dict,
    junit_xml: str | None = None,
    skip_audit: dict | None = None,
    *,
    marker_name: str | None = None,
) -> bytes:
    import io
    import json
    import zipfile

    buf = io.BytesIO()
    head_sha = str(marker.get("head_sha") or "f" * 40).lower()
    m_name = marker_name or f"full-suite-ok-{head_sha}.json"
    xml_body = junit_xml or '<testsuite tests="50" failures="0" errors="0" skipped="2"></testsuite>'
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(m_name, json.dumps(marker))
        zf.writestr("junit.xml", xml_body)
        zf.writestr("skip-audit.json", json.dumps(skip_audit or {"skipped_nodes": []}))
    return buf.getvalue()


def _good_three_artifacts_and_zips(head_sha: str, collected: int = 50) -> tuple[list[dict], dict[str, bytes]]:
    artifacts: list[dict] = []
    zips: dict[str, bytes] = {}
    for idx, (slug_key, (job_name, env_label)) in enumerate(release.EXPECTED_FULL_ARTIFACTS.items(), start=1):
        art_name = f"full-suite-{slug_key}-{head_sha}"
        dl_url = f"https://api.github.com/repos/a/b/actions/artifacts/{100 + idx}/zip"
        artifacts.append({"id": 100 + idx, "name": art_name, "expired": False, "archive_download_url": dl_url})
        zips[dl_url] = _make_artifact_zip({
            "mode": "full",
            "job": job_name,
            "env_label": env_label,
            "head_sha": head_sha,
            "collected": collected,
            "baseline_collected": collected,
            "passed": collected,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "skip_audit_passed": True,
        })
    return artifacts, zips


def test_ci_gate_blocks_red_runs(monkeypatch) -> None:
    """CI 判定与 dispatch 失败、重复、跳过、startup_failure、0 jobs、缺失必需 job 均按规拦截。"""
    assert release.ci_gate_verdict([])[0] == "waiting"
    all_ok = [_run(n) for n in REQUIRED_JOBS]
    assert release.ci_gate_verdict(all_ok) == ("green", "")

    # 必需 job 缺失 / 失败 / startup_failure / skipped / 重名
    assert release.ci_gate_verdict([r for r in all_ok if "Windows native" not in r["name"]])[0] == "waiting"
    assert release.ci_gate_verdict(
        [_run(n, "failure" if "Windows native" in n else "success") for n in REQUIRED_JOBS]
    )[0] == "bad"
    assert release.ci_gate_verdict(
        [_run(n, "startup_failure" if i == 0 else "success") for i, n in enumerate(REQUIRED_JOBS)]
    )[0] == "bad"
    assert release.ci_gate_verdict(all_ok + [_run("POSIX batch preflight")])[0] == "bad"
    assert release.ci_gate_verdict(all_ok + [_run("Deploy", "in_progress", status="in_progress")])[0] == "waiting"

    # evaluate_workflow_run_and_jobs: run 级 conclusion != success / 0 jobs / completed 缺 job 均 bad
    assert release.evaluate_workflow_run_and_jobs(
        {"id": 1, "status": "completed", "conclusion": "startup_failure"}, []
    )[0] == "bad"
    assert release.evaluate_workflow_run_and_jobs(
        {"id": 2, "status": "completed", "conclusion": "success"}, []
    )[0] == "bad"
    assert release.evaluate_workflow_run_and_jobs(
        {"id": 3, "status": "completed", "conclusion": "success"},
        [_run(n) for n in REQUIRED_JOBS if "Windows native" not in n],
        required_jobs=REQUIRED_JOBS,
    )[0] == "bad"

    # run_release_full_ci_and_wait: dispatch 返回非 204 阻断
    monkeypatch.setattr(release, "get_github_token", lambda: "t")
    monkeypatch.setattr(release, "get_repo_slug", lambda: "a/b")
    monkeypatch.setattr(release, "verify_remote_branch_tip", lambda *a, **k: "f" * 40)
    monkeypatch.setattr(release.time, "sleep", lambda *_: None)
    monkeypatch.setattr(release, "github_api_ex", lambda *a, **k: (500, {"message": "dispatch denied"}, {}))
    with pytest.raises(RuntimeError, match="workflow_dispatch 失败"):
        release.run_release_full_ci_and_wait("f" * 40, "0.5.0-beta.1")


def test_release_order_versions_before_commit_and_tag_after_ci() -> None:
    """版本敏感复检必须在发版 commit 前；cmd_release 与 cmd_publish_only 共用全量闸且 tag 显式指向 head_sha。"""
    src_rel = inspect.getsource(release.cmd_release)
    assert src_rel.index("run_version_sensitive_tests()") < src_rel.index('git commit -m "chore(release)')
    assert src_rel.index("run_release_full_ci_and_wait(head_sha") < src_rel.index('["git", "tag", "-f", tag_name, head_sha]')
    src_pub = inspect.getsource(release.cmd_publish_only)
    assert "run_release_full_ci_and_wait(head, version)" in src_pub
    assert '["git", "tag", "-f", tag_name, head]' in src_pub
    assert src_pub.index("run_release_full_ci_and_wait(head, version)") < src_pub.index('["git", "tag", "-f", tag_name, head]')


def test_full_ci_gate_happy_path_pagination_date_and_latest_override(monkeypatch, tmp_path) -> None:
    """验证 nonce dispatch、分页/Date 头窗口、run_attempt 过滤、3 artifact 校验、push 最新 run 覆盖历史 cancelled。"""
    sha = "a" * 40
    dispatched: list[dict] = []
    tip_checks: list[str] = []
    artifacts, zips = _good_three_artifacts_and_zips(sha, collected=50)

    monkeypatch.setattr(release, "get_github_token", lambda: "tok")
    monkeypatch.setattr(release, "get_repo_slug", lambda: "a/b")
    monkeypatch.setattr(release.time, "sleep", lambda *_: None)
    monkeypatch.setattr(release, "verify_remote_branch_tip", lambda b, s, cwd=None: tip_checks.append(s) or s)
    monkeypatch.setattr(release, "github_download_artifact", lambda url, tok: zips[url])

    deploy_calls = {"n": 0}

    def fake_api(method: str, path: str, token: str, payload=None, timeout=30):
        if method == "POST" and path.endswith("/workflows/tests.yml/dispatches"):
            dispatched.append(payload)
            return 204, {}, {"date": "Thu, 19 Dec 2026 10:00:00 GMT"}
        if "/workflows/tests.yml/runs" in path and "page=2" not in path:
            return 200, {
                "total_count": 2,
                "workflow_runs": [{"id": 10, "display_title": "tests-other", "head_sha": sha}],
            }, {"link": '<https://api.github.com/repos/a/b/actions/workflows/tests.yml/runs?page=2>; rel="next"'}
        if "/workflows/tests.yml/runs" in path and "page=2" in path:
            nonce = dispatched[-1]["inputs"]["dispatch_nonce"]
            return 200, {
                "total_count": 2,
                "workflow_runs": [{"id": 999, "display_title": f"tests-{nonce}", "head_sha": sha}],
            }, {}
        if path == "/repos/a/b/actions/runs/999":
            return 200, {"id": 999, "status": "completed", "conclusion": "success", "run_attempt": 2}, {}
        if path.startswith("/repos/a/b/actions/runs/999/jobs"):
            return 200, {
                "total_count": 4,
                "jobs": [
                    {"name": "POSIX batch preflight", "status": "completed", "conclusion": "failure", "run_attempt": 1},
                    *[{**_run(n), "run_attempt": 2} for n in REQUIRED_JOBS],
                ],
            }, {}
        if path.startswith("/repos/a/b/actions/runs/999/artifacts"):
            if "page=2" not in path:
                return 200, {"total_count": 3, "artifacts": artifacts[:2]}, {}
            return 200, {"total_count": 3, "artifacts": artifacts[2:]}, {}
        if path.startswith(f"/repos/a/b/actions/runs?head_sha={sha}"):
            deploy_calls["n"] += 1
            runs_list = [
                # 旧 cancelled 被更新 success 覆盖
                {"id": 201, "path": ".github/workflows/tests.yml", "event": "push",
                 "head_sha": sha, "status": "completed", "conclusion": "cancelled",
                 "created_at": "2026-12-19T09:50:00Z", "run_attempt": 1},
                {"id": 202, "path": ".github/workflows/tests.yml", "event": "push",
                 "head_sha": sha, "status": "completed", "conclusion": "success",
                 "created_at": "2026-12-19T09:55:00Z", "run_attempt": 1},
            ]
            if deploy_calls["n"] >= 2:  # Deploy 延迟出现且首次 in_progress，第三次变 success
                runs_list.append({
                    "id": 301, "path": ".github/workflows/deploy.yml", "event": "push",
                    "head_sha": sha,
                    "status": "completed" if deploy_calls["n"] >= 3 else "in_progress",
                    "conclusion": "success" if deploy_calls["n"] >= 3 else None,
                    "created_at": "2026-12-19T09:56:00Z", "run_attempt": 1,
                })
            return 200, {"total_count": len(runs_list), "workflow_runs": runs_list}, {}
        if path.startswith("/repos/a/b/actions/runs/202/jobs"):
            return 200, {"total_count": 1, "jobs": [_run("POSIX batch preflight")]}, {}
        if path.startswith("/repos/a/b/actions/runs/301/jobs"):
            return 200, {"total_count": 1, "jobs": [_run("build")]}, {}
        raise AssertionError(f"未预期请求：{method} {path}")

    monkeypatch.setattr(release, "github_api_ex", fake_api)
    run_id = release.run_release_full_ci_and_wait(sha, "0.6.0-beta.1", root=tmp_path)
    assert run_id == "999"
    assert len(tip_checks) == 2
    assert dispatched[0]["inputs"]["full_suite"] == "true"
    assert dispatched[0]["inputs"]["windows_track"] == "both"
    assert dispatched[0]["inputs"]["expected_head_sha"] == sha


def test_push_workflow_red_or_head_sha_mismatch_blocks(monkeypatch, tmp_path) -> None:
    """dispatch 绿但 push run 失败必须拦；dispatch run head_sha 不符必须拦；远端 tip 漂移必须拦。"""
    sha = "b" * 40
    monkeypatch.setattr(release, "get_github_token", lambda: "tok")
    monkeypatch.setattr(release, "get_repo_slug", lambda: "a/b")
    monkeypatch.setattr(release.time, "sleep", lambda *_: None)

    # 1. push workflow red blocks
    monkeypatch.setattr(
        release,
        "github_paginate",
        lambda path, tok, item_key, **k: (
            200,
            [{"id": 11, "path": ".github/workflows/tests.yml", "event": "push",
              "head_sha": sha, "status": "completed", "conclusion": "success",
              "created_at": "2026-12-19T10:00:00Z"},
             {"id": 12, "path": ".github/workflows/deploy.yml", "event": "push",
              "head_sha": sha, "status": "completed", "conclusion": "failure",
              "created_at": "2026-12-19T10:00:00Z"}],
            {},
        ) if "head_sha=" in path else (200, [_run("build")], {}),
    )
    with pytest.raises(RuntimeError, match="push workflow.*deploy.yml.*未通过"):
        release.verify_head_push_workflows("a/b", sha, "tok", time_deadline := __import__("time").time() + 10)

    # 2. tip drift pre-check & post-check race
    tips = iter([sha, "c" * 40])
    monkeypatch.setattr(release, "run_cmd", lambda *a, **k: type("R", (), {
        "returncode": 0, "stdout": f"{next(tips)}\trefs/heads/main\n", "stderr": ""
    })())
    assert release.verify_remote_branch_tip("main", sha) == sha
    with pytest.raises(RuntimeError, match="tip 已变化"):
        release.verify_remote_branch_tip("main", sha)


def test_verify_dispatch_artifacts_rejects_forgery_and_small_collected(monkeypatch, tmp_path) -> None:
    """拒绝 selected 冒充、缺 artifact、mode!=full、audit=false、job/env 错配、collected 过小、junit 失败。"""
    sha = "d" * 40

    def run_check(artifacts, zips, root=tmp_path):
        monkeypatch.setattr(release, "github_paginate", lambda *a, **k: (200, artifacts, {}))
        monkeypatch.setattr(release, "github_download_artifact", lambda url, tok: zips[url])
        return release.verify_dispatch_artifacts("a/b", 1, sha, "tok", root=root)

    # 1. selected-* 冒充
    base_arts, base_zips = _good_three_artifacts_and_zips(sha, collected=50)
    forged = [a for a in base_arts if "posix" not in a["name"]] + [{
        "id": 999, "name": f"selected-posix-{sha}", "expired": False, "archive_download_url": "https://x/sel"
    }]
    with pytest.raises(RuntimeError, match="selected artifact 冒充全量"):
        run_check(forged, base_zips)

    # 2. expired
    exp_arts = [dict(a, expired=(i == 0)) for i, a in enumerate(base_arts)]
    with pytest.raises(RuntimeError, match="已过期"):
        run_check(exp_arts, base_zips)

    # 3. mode=selected inside marker
    bad_zips = dict(base_zips)
    bad_url = base_arts[0]["archive_download_url"]
    bad_zips[bad_url] = _make_artifact_zip({
        "mode": "selected", "job": "POSIX batch preflight", "env_label": "ubuntu-posix",
        "head_sha": sha, "collected": 50, "baseline_collected": 50, "skip_audit_passed": True,
    })
    with pytest.raises(RuntimeError, match="marker.mode='selected'"):
        run_check(base_arts, bad_zips)

    # 4. skip_audit_passed=False
    bad_zips[bad_url] = _make_artifact_zip({
        "mode": "full", "job": "POSIX batch preflight", "env_label": "ubuntu-posix",
        "head_sha": sha, "collected": 50, "baseline_collected": 50, "skip_audit_passed": False,
        "audit_errors": ["unexpected skip"],
    })
    with pytest.raises(RuntimeError, match="skip_audit_passed 未通过"):
        run_check(base_arts, bad_zips)

    # 5. collected 过小 vs baseline_collected
    bad_zips[bad_url] = _make_artifact_zip({
        "mode": "full", "job": "POSIX batch preflight", "env_label": "ubuntu-posix",
        "head_sha": sha, "collected": 10, "baseline_collected": 50, "skip_audit_passed": True,
    })
    with pytest.raises(RuntimeError, match="collected=10 != baseline_collected=50"):
        run_check(base_arts, bad_zips)

    # 6. wrong env_label
    bad_zips[bad_url] = _make_artifact_zip({
        "mode": "full", "job": "POSIX batch preflight", "env_label": "macos",
        "head_sha": sha, "collected": 50, "baseline_collected": 50, "skip_audit_passed": True,
    })
    with pytest.raises(RuntimeError, match="job/env 不匹配"):
        run_check(base_arts, bad_zips)

    # 7. junit failures > 0
    bad_zips[bad_url] = _make_artifact_zip(
        {"mode": "full", "job": "POSIX batch preflight", "env_label": "ubuntu-posix",
         "head_sha": sha, "collected": 50, "baseline_collected": 50, "skip_audit_passed": True},
        junit_xml='<testsuite tests="50" failures="1" errors="0" skipped="0"></testsuite>',
    )
    with pytest.raises(RuntimeError, match="junit 结果异常"):
        run_check(base_arts, bad_zips)


def test_github_download_artifact_strips_auth_on_302_and_rejects_410(monkeypatch) -> None:
    """302 重定向不得带 Authorization 头到外部宿主；410 返回明确过期错误。"""
    import io
    import urllib.error
    import urllib.request

    seen_requests: list[tuple[str, dict[str, str]]] = []

    class _FakeResp:
        def __init__(self, status: int, body: bytes = b"", headers: dict[str, str] | None = None):
            self.status = status
            self._body = body
            self.headers = headers or {}

        def read(self) -> bytes:
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_opener(follow_redirects: bool = True):
        class _Opener:
            def open(self, req: urllib.request.Request, timeout: int = 30):
                hdrs = {k.lower(): v for k, v in req.header_items()}
                seen_requests.append((req.full_url, hdrs))
                if req.full_url.startswith("https://api.github.com/") and "expired" in req.full_url:
                    raise urllib.error.HTTPError(req.full_url, 410, "Gone", {}, io.BytesIO(b""))
                if req.full_url.startswith("https://api.github.com/"):
                    return _FakeResp(302, b"", {"Location": "https://pipelines.actions.githubusercontent.com/blob/1"})
                return _FakeResp(200, b"PK\x03\x04zip")

        return _Opener()

    monkeypatch.setattr(release, "_build_github_opener", fake_opener)
    data = release.github_download_artifact("/repos/a/b/actions/artifacts/1/zip", "secret-tok")
    assert data == b"PK\x03\x04zip"
    assert len(seen_requests) == 2
    assert seen_requests[0][1].get("authorization") == "Bearer secret-tok"
    assert "authorization" not in seen_requests[1][1]

    with pytest.raises(RuntimeError, match="410"):
        release.github_download_artifact("/repos/a/b/actions/artifacts/expired/zip", "secret-tok")


def test_ci_timeout_env_override(monkeypatch) -> None:
    monkeypatch.delenv("ATLAS_CI_TIMEOUT_SEC", raising=False)
    assert release.get_ci_poll_timeout_sec() == 10800
    monkeypatch.setenv("ATLAS_CI_TIMEOUT_SEC", "4200")
    assert release.get_ci_poll_timeout_sec() == 4200
    monkeypatch.setenv("ATLAS_CI_TIMEOUT_SEC", "0")
    with pytest.raises(ValueError):
        release.get_ci_poll_timeout_sec()


def test_push_workflow_zero_jobs_or_startup_failure_and_manifest_baseline_mismatch(monkeypatch, tmp_path) -> None:
    """push run 无 jobs 或 startup_failure 判 bad；manifest 基线不匹配必须阻断。"""
    import json

    sha = "e" * 40
    monkeypatch.setattr(release.time, "sleep", lambda *_: None)
    # 1. completed startup_failure + 0 jobs on push workflow
    monkeypatch.setattr(
        release,
        "github_paginate",
        lambda path, tok, item_key, **k: (
            200,
            [{"id": 21, "path": ".github/workflows/tests.yml", "event": "push",
              "head_sha": sha, "status": "completed", "conclusion": "startup_failure",
              "created_at": "2026-12-19T10:00:00Z"}],
            {},
        ) if "head_sha=" in path else (200, [], {}),
    )
    with pytest.raises(RuntimeError, match="startup_failure"):
        release.verify_head_push_workflows("a/b", sha, "tok", __import__("time").time() + 10)

    # 2. manifest baseline mismatch
    (tmp_path / "tests").mkdir(parents=True, exist_ok=True)
    (tmp_path / "tests" / "platform_skips.json").write_text(
        json.dumps({"baselines": {"ubuntu-posix": {"collected": 3445}}}),
        encoding="utf-8",
    )
    arts, zips = _good_three_artifacts_and_zips(sha, collected=50)
    monkeypatch.setattr(release, "github_paginate", lambda *a, **k: (200, arts, {}))
    monkeypatch.setattr(release, "github_download_artifact", lambda url, tok: zips[url])
    with pytest.raises(RuntimeError, match="manifest基线 3445"):
        release.verify_dispatch_artifacts("a/b", 1, sha, "tok", root=tmp_path)


def test_cmd_publish_only_runs_full_ci_gate_and_tags_head_sha(monkeypatch, tmp_path) -> None:
    """cmd_publish_only 复用 run_release_full_ci_and_wait，并把 tag 显式打到 head_sha。"""
    import json

    sha = "9" * 40
    (tmp_path / "package.json").write_text(json.dumps({"version": "0.9.0-beta.1"}), encoding="utf-8")
    monkeypatch.setattr(release, "ROOT_DIR", tmp_path)
    monkeypatch.setattr(release, "sync_guide_mirror", lambda *a, **k: False)
    monkeypatch.setattr(release, "run_golden_preflight", lambda *a, **k: None)
    seen_cmds: list[object] = []
    seen_gate: list[tuple[str, str]] = []

    def fake_run_cmd(cmd, **k):
        seen_cmds.append(cmd)
        if cmd == "git status --porcelain":
            return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
        if cmd == "git rev-parse HEAD":
            return type("R", (), {"returncode": 0, "stdout": sha + "\n", "stderr": ""})()
        if cmd == "git rev-list --count origin/main..HEAD":
            return type("R", (), {"returncode": 0, "stdout": "0\n", "stderr": ""})()
        if isinstance(cmd, list) and cmd[:2] == ["npm", "view"]:
            return type("R", (), {"returncode": 0, "stdout": "0.9.0-beta.1\n", "stderr": ""})()
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(release, "run_cmd", fake_run_cmd)
    monkeypatch.setattr(release, "run_release_full_ci_and_wait", lambda h, v, **k: seen_gate.append((h, v)) or "777")
    monkeypatch.setattr(release, "create_github_release", lambda *a, **k: True)
    release.cmd_publish_only("0.9.0-beta.1")
    assert seen_gate == [(sha, "0.9.0-beta.1")]
    assert ["git", "tag", "-f", "v0.9.0-beta.1", sha] in seen_cmds


def test_version_sensitive_tests_exist() -> None:
    for rel in release.VERSION_SENSITIVE_TESTS:
        assert (PKG_ROOT / rel).is_file(), rel


def _job(name: str, conclusion: str = "success", *, runner: str = "GitHub Actions 1",
         steps: list | None = None, status: str = "completed") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion,
            "runner_name": runner,
            "steps": steps if steps is not None else [{"name": "run"}],
            "run_attempt": 1}


def test_queue_cancelled_dispatch_is_retryable_predicate() -> None:
    """任务4（2026-12-24 维护者拍板）：仅「cancelled ∧ 无 runner ∧ 零 steps」算排队取消可重试。"""
    good = {n: _job(n) for n in REQUIRED_JOBS}
    queued_win = _job("Windows native (PowerShell, no bash)", "cancelled", runner="", steps=[])
    run = {"status": "completed", "conclusion": "failure", "run_attempt": 1}
    others = [good[n] for n in REQUIRED_JOBS if not n.startswith("Windows native")]
    jobs = others + [queued_win]
    assert release.is_runner_queue_cancellation(queued_win) is True
    assert release.dispatch_queue_only_cancellation(run, jobs) is True
    # 已分到 runner / 跑了步骤后才 cancelled ⇒ 真红，不重试
    ran_cancelled = _job("Windows native (PowerShell, no bash)", "cancelled",
                         runner="GitHub Actions 9", steps=[{"name": "run"}])
    assert release.is_runner_queue_cancellation(ran_cancelled) is False
    assert release.dispatch_queue_only_cancellation(run, others + [ran_cancelled]) is False
    # 其它 job 真失败 ⇒ 不重试
    jobs3 = others + [queued_win]
    jobs3[0] = _job("POSIX batch preflight", "failure")
    assert release.dispatch_queue_only_cancellation(run, jobs3) is False
    # 必需 job 缺失 / run 未完成 ⇒ 不重试
    assert release.dispatch_queue_only_cancellation(run, [queued_win]) is False
    assert release.dispatch_queue_only_cancellation(
        {"status": "in_progress", "run_attempt": 1}, jobs) is False


def test_full_gate_retry_policy_only_queue_cancelled(monkeypatch) -> None:
    """任务4：仅 DispatchQueueCancelledError 重 dispatch（默认 2 次尝试）；真异常直抛一次。"""
    calls: list[int] = []

    def flaky() -> str:
        calls.append(1)
        if len(calls) == 1:
            raise release.DispatchQueueCancelledError(123, "run 结论为 failure")
        return "999"

    assert release._full_gate_with_retries(flaky, 2) == "999"
    assert len(calls) == 2
    calls.clear()

    def always_queue() -> str:
        calls.append(1)
        raise release.DispatchQueueCancelledError(123, "queued")

    with pytest.raises(RuntimeError):
        release._full_gate_with_retries(always_queue, 2)
    assert len(calls) == 2
    calls.clear()

    def real_red() -> str:
        calls.append(1)
        raise RuntimeError("全量 CI 未通过")

    with pytest.raises(RuntimeError):
        release._full_gate_with_retries(real_red, 2)
    assert len(calls) == 1
    assert release._full_gate_dispatch_attempts() == 2
    monkeypatch.setenv("ATLAS_CI_DISPATCH_ATTEMPTS", "3")
    assert release._full_gate_dispatch_attempts() == 3


def test_run_test_suite_passes_require_tests_to_preflight(monkeypatch) -> None:
    """RFC-20261224-02：发版闸的批次预检调用必须带 --require-tests
    （「无可运行测试」在发版侧按无法界定处理 ⇒ release.py 自动退全量）。"""
    calls: list[list[str]] = []

    class _Res:
        returncode = 0
        stdout = "将运行 1 个测试文件：tests/test_preflight.py"
        stderr = ""

    def fake_run_cmd(cmd, check=False, **kw):  # noqa: ARG001 —— 形状对齐 release.run_cmd
        calls.append(list(cmd) if isinstance(cmd, list) else [str(cmd)])
        return _Res()

    monkeypatch.setattr(release, "run_cmd", fake_run_cmd)
    monkeypatch.setattr(release, "_last_release_tag", lambda: "v0.7.0-beta.5")
    release.run_test_suite(full=False)
    preflight_calls = [c for c in calls if any("preflight.py" in str(x) for x in c)]
    assert preflight_calls, calls
    assert "--require-tests" in preflight_calls[0], preflight_calls[0]


def test_cmd_release_rejects_dirty_worktree_before_tests_and_sync(monkeypatch, capsys) -> None:
    """M466：脏树前置校验（-z 无 .strip()、R/C 双 token、前置 frozenset() / 同步后 mod_set）。"""
    calls = {"tests": 0, "sync": 0, "proxy": 0}
    dirty_seq: list[str] = []

    def fake_run_cmd(cmd, **kw):  # noqa: ARG001
        if cmd == ["git", "status", "--porcelain", "-z"]:
            out = dirty_seq.pop(0) if dirty_seq else ""
            return type("R", (), {"returncode": 0, "stdout": out, "stderr": ""})()
        raise AssertionError(f"unexpected cmd: {cmd}")

    monkeypatch.setattr(release, "run_cmd", fake_run_cmd)
    monkeypatch.setattr(release, "compute_next_beta_version", lambda *a, **k: "0.9.0-beta.2")
    monkeypatch.setattr(release, "is_proxy_alive", lambda *a, **k: calls.__setitem__("proxy", calls["proxy"] + 1) or True)
    monkeypatch.setattr(release, "check_release_commit_scope", lambda *a, **k: None)
    monkeypatch.setattr(release, "run_golden_preflight", lambda *a, **k: None)
    monkeypatch.setattr(release, "run_test_suite", lambda *a, **k: calls.__setitem__("tests", calls["tests"] + 1))
    monkeypatch.setattr(release, "sync_version_files", lambda *a, **k: (calls.__setitem__("sync", calls["sync"] + 1), ["README.md"])[1])

    # 1. 直接验证 -z 解析：首条前导空格不被截断、R/C 双 token 均入列且下一条普通项不串残留 orig_path
    dirty_seq[:] = [" M foo.py\0R  new.md\0orig.md\0 M ok.md\0"]
    assert release._check_clean_worktree_for_release(frozenset()) == [
        "foo.py", "new.md", "orig.md", "ok.md"
    ]

    # 2. 非 dry_run 未跟踪文件 ⇒ 在代理提示/测试/同步之前抛 RuntimeError
    dirty_seq[:] = ["?? stray.md\0"]
    with pytest.raises(RuntimeError, match="未提交改动"):
        release.cmd_release(auto=True, dry_run=False)
    assert calls == {"tests": 0, "sync": 0, "proxy": 0}

    # 3. 非 dry_run R/C 双 token ⇒ 同理前置阻断
    dirty_seq[:] = ["R  README.md\0stray.py\0"]
    with pytest.raises(RuntimeError, match="stray.py"):
        release.cmd_release(auto=True, dry_run=False)
    assert calls == {"tests": 0, "sync": 0, "proxy": 0}

    # 4. dry_run=True ⇒ 仅 WARN 不阻断
    dirty_seq[:] = ["?? stray.md\0"]
    release.cmd_release(auto=True, dry_run=True)
    assert "DRY RUN 警告" in capsys.readouterr().out
    assert calls == {"tests": 1, "sync": 1, "proxy": 1}

    # 5. 同步后复查：前置干净，同步窗口内出现 `mv stray.py README.md`（mod_set={"README.md"}）仍被拦截
    calls = {"tests": 0, "sync": 0, "proxy": 0}
    dirty_seq[:] = ["", "R  README.md\0stray.py\0"]
    with pytest.raises(RuntimeError, match="stray.py"):
        release.cmd_release(auto=True, dry_run=False)
    assert calls["tests"] == 1 and calls["sync"] == 1


def test_skip_local_preflight_short_circuits_before_last_tag_and_enforces_mutex(
    monkeypatch,
) -> None:
    """M467：--skip-local-preflight 在 _last_release_tag 前早返回、保 canonical/版本敏感/CI、与 --full-tests 互斥。"""
    import sys

    seen: list[object] = []
    full_called = False
    v_called = 0
    ci_called = 0

    class _Res:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run_cmd(cmd, **kw):  # noqa: ARG001
        seen.append(cmd)
        if cmd == ["git", "status", "--porcelain", "-z"]:
            return _Res()
        return _Res()

    monkeypatch.setattr(release, "run_cmd", fake_run_cmd)
    monkeypatch.setattr(release, "_last_release_tag", lambda: "")
    monkeypatch.setattr(
        release, "_run_full_suite", lambda: (_ for _ in ()).throw(AssertionError("不应退回全量"))
    )

    # 1. 无发布 tag（""）时仍仅跑 test_canonical_consistency.py，不调 preflight 也不退回全量
    release.run_test_suite(full=False, skip_preflight=True)
    assert any("test_canonical_consistency.py" in str(x) for c in seen if isinstance(c, list) for x in c)
    assert not any("preflight.py" in str(x) for c in seen if isinstance(c, list) for x in c)

    # 2. 函数级互斥
    with pytest.raises(ValueError, match="互斥"):
        release.run_test_suite(full=True, skip_preflight=True)

    # 3. CLI 级互斥（add_mutually_exclusive_group ⇒ exit 2）
    monkeypatch.setattr(sys, "argv", ["release.py", "--check", "--full-tests", "--skip-local-preflight"])
    with pytest.raises(SystemExit) as exc:
        release.main()
    assert exc.value.code == 2

    # 4. cmd_release(..., skip_local_preflight=True) 仍保留版本敏感复检与远端全量 CI 闸
    monkeypatch.setattr(release, "compute_next_beta_version", lambda *a, **k: "0.9.0-beta.3")
    monkeypatch.setattr(release, "is_proxy_alive", lambda *a, **k: True)
    monkeypatch.setattr(release, "check_release_commit_scope", lambda *a, **k: None)
    monkeypatch.setattr(release, "run_golden_preflight", lambda *a, **k: None)
    monkeypatch.setattr(release, "sync_version_files", lambda *a, **k: [])
    monkeypatch.setattr(
        release, "run_version_sensitive_tests",
        lambda: nonlocal_inc("v"),
    )
    monkeypatch.setattr(
        release, "run_release_full_ci_and_wait",
        lambda *a, **k: nonlocal_inc("ci") or "123",
    )

    def nonlocal_inc(kind: str) -> None:
        nonlocal v_called, ci_called, full_called
        if kind == "v":
            v_called += 1
        elif kind == "ci":
            ci_called += 1

    monkeypatch.setattr(release, "verify_npm_live", lambda *a, **k: True)
    release.cmd_release(auto=True, dry_run=False, skip_local_preflight=True)
    assert v_called == 1 and ci_called == 1


# ── G/P8：发版前装配快照只读前置 ─────────────────────────────────────────────

GOLDEN_REL = "proposals/RFC-20261103-04-installer-golden"
FIXTURE_HARNESS = """#!/usr/bin/env python3
import argparse
import importlib.util
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def _load_real():
    path = Path(__file__).with_name("_real_harness.py")
    spec = importlib.util.spec_from_file_location("_fixture_real_harness", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


compare_split = _load_real().compare_split
SCENARIOS = ("fresh", "update", "dry-run-fresh", "guard-dirty",
             "guard-untracked", "ablation-active", "invalid-config", "missing-layout")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--golden-dir", required=True)
    args = ap.parse_args()
    if not args.record:
        return 2
    out = Path(args.golden_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name in SCENARIOS:
        line = ("         本副本（fixture-stamp）与当前源包（<SOURCE_DIGEST>）不一致——覆盖自负。"
                if name == "guard-untracked" else f"ok {name}")
        data = {
            "scenario": name,
            "installer": ["python", "<PKG>/mini_installer.py"],
            "runs": [{"args": ["--target", "<ROOT>"], "exit": 0, "output": [line]}],
            "tree": {"files": {"a.txt": "a" * 64}, "dirs": ["."]},
        }
        (out / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\\n",
            encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
"""


@pytest.fixture(scope="module")
def golden_repo(tmp_path_factory):
    """跨平台最小确定性 Python 录制器夹具（不调 bash、不依赖 git archive/真仓）。"""
    root = tmp_path_factory.mktemp("golden-fixture-repo")
    rel_dir = root / GOLDEN_REL
    rel_dir.mkdir(parents=True)
    (rel_dir / "harness.py").write_text(FIXTURE_HARNESS, encoding="utf-8")
    # 真实 compare_split 实现来自仓内 harness.py 单源
    shutil.copy2(PKG_ROOT / GOLDEN_REL / "harness.py", rel_dir / "_real_harness.py")
    subprocess.run(
        [sys.executable, str(rel_dir / "harness.py"), "--record",
         "--golden-dir", str(rel_dir)],
        cwd=root, check=True, capture_output=True,
    )
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    _git(root, "config", "core.autocrlf", "false")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init")
    return root


def _clone_golden_repo(src: Path, tmp_path: Path) -> Path:
    dest = tmp_path / "repo"
    subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=false", str(src), str(dest)],
                   check=True, capture_output=True)
    _git(dest, "config", "user.email", "t@example.com")
    _git(dest, "config", "user.name", "t")
    _git(dest, "config", "core.autocrlf", "false")
    return dest


def _worktree_count(repo: Path) -> int:
    out = _git(repo, "worktree", "list", "--porcelain")
    return sum(1 for line in out.splitlines() if line.startswith("worktree "))


def test_clone_golden_repo_clean_under_global_autocrlf_true(
        golden_repo, tmp_path, monkeypatch) -> None:
    """M470（RFC-20261231-06）：Windows runner 全局 `core.autocrlf=true` 时，clone 初始检出
    不得转换行尾——夹具仓混有 LF blob（`_real_harness.py` 经 `copy2` 复制自 checkout 源）与
    CRLF blob（`write_text` 写出），若 clone 未自带 `-c core.autocrlf=false`，LF 文件落盘转
    CRLF，clone 后才设置的 local false 救不回来，`_repo_state` 判脏，全部 golden_preflight
    用例在 Windows 入口即误报「要求干净工作区」。用 `GIT_CONFIG_GLOBAL` 指向 autocrlf=true
    的临时全局配置复刻 runner 环境，POSIX 亦可复现。"""
    cfg = tmp_path / "gitconfig"
    cfg.write_text("[core]\n\tautocrlf = true\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    repo = _clone_golden_repo(golden_repo, tmp_path)
    dirty = _git(repo, "status", "--porcelain")
    assert dirty.strip() == "", dirty


def _mut_candidate(cand: Path, label: str) -> None:
    def edit(name: str, mutate) -> None:
        path = cand / f"{name}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        mutate(data)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    if label == "hash":
        edit("fresh", lambda d: d["tree"]["files"].__setitem__(
            next(iter(d["tree"]["files"])), "0" * 64))
    elif label == "exit":
        edit("fresh", lambda d: d["runs"][0].update(exit=1))
    elif label == "output":
        edit("fresh", lambda d: d["runs"][0]["output"].__setitem__(
            0, d["runs"][0]["output"][0] + " DRIFT"))
    elif label == "guard-digest":
        edit("guard-untracked", lambda d: d["runs"][0].__setitem__(
            "output", [ln.replace("<SOURCE_DIGEST>", "0123456789abcdef")
                       for ln in d["runs"][0]["output"]]))
    elif label == "scenario":
        edit("fresh", lambda d: d.__setitem__("scenario", "drift"))
    elif label == "installer":
        edit("fresh", lambda d: d["installer"].__setitem__(1, "<PKG>/other.py"))
    elif label == "extra-key":
        edit("fresh", lambda d: d.__setitem__("extra", True))
    elif label == "run-keys":
        edit("fresh", lambda d: d["runs"][0].pop("args"))
    elif label == "dirs":
        edit("fresh", lambda d: d["tree"]["dirs"].append("extra-dir"))
    elif label == "mixed":
        edit("fresh", lambda d: (
            d["runs"][0]["output"].__setitem__(0, d["runs"][0]["output"][0] + " X"),
            d["tree"]["files"].__setitem__(next(iter(d["tree"]["files"])), "0" * 64)))
    elif label == "missing":
        (cand / "update.json").unlink()
    else:
        raise AssertionError(label)


def _install_fake_record(monkeypatch, golden_repo: Path, label: str | None = None) -> None:
    src = golden_repo / GOLDEN_REL

    def record(worktree, candidate_dir) -> None:
        candidate_dir.mkdir(parents=True, exist_ok=True)
        for path in src.glob("*.json"):
            shutil.copy2(path, candidate_dir / path.name)
        if label is not None:
            _mut_candidate(candidate_dir, label)

    monkeypatch.setattr(release, "_record_golden_candidate", record)


def test_golden_preflight_clean_passes_and_keeps_other_worktrees(golden_repo, tmp_path) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    other = tmp_path / "other-worktree"
    _git(repo, "worktree", "add", "--detach", str(other), "HEAD")
    release.run_golden_preflight(root=repo)
    assert other.is_dir()
    assert _git(repo, "status", "--porcelain").strip() == ""
    assert _worktree_count(repo) == 2


def test_golden_preflight_aborts_on_recorder_nonzero(golden_repo, tmp_path) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    (repo / GOLDEN_REL / "harness.py").write_text("import sys\nsys.exit(7)\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "broken recorder")
    with pytest.raises(release.GoldenPreflightError, match="exit 7"):
        release.run_golden_preflight(root=repo)
    assert _worktree_count(repo) == 1


def test_golden_preflight_rejects_real_candidate_hash_change(golden_repo, tmp_path, monkeypatch) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    original = release._record_golden_candidate
    changed: dict[str, str] = {}

    def record(worktree, candidate_dir) -> None:
        original(worktree, candidate_dir)
        path = candidate_dir / "fresh.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        rel = sorted(data["tree"]["files"])[0]
        data["tree"]["files"][rel] = "0" * 64
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        changed["rel"] = rel

    monkeypatch.setattr(release, "_record_golden_candidate", record)
    with pytest.raises(release.GoldenPreflightError) as excinfo:
        release.run_golden_preflight(root=repo)
    msg = str(excinfo.value)
    assert "fresh.json" in msg and changed["rel"] in msg
    assert "载荷面差异" in msg
    assert _git(repo, "rev-parse", "HEAD").strip() in msg
    assert "--export-golden-candidate" in msg and "diff -ru" in msg
    assert _worktree_count(repo) == 1


@pytest.mark.parametrize(
    "label,needle",
    [
        ("hash", "载荷面差异"),
        ("output", "行为面差异"),
        ("guard-digest", "guard-untracked.json"),
        ("scenario", "其他结构差异"),
        ("installer", "其他结构差异"),
        ("extra-key", "其他结构差异"),
        ("run-keys", "其他结构差异"),
        ("dirs", "载荷面差异"),
        ("mixed", "混合差异（行为+载荷）"),
        ("missing", "候选快照不可用"),
    ],
)
def test_golden_preflight_rejects_full_structure_differences(
    golden_repo, tmp_path, monkeypatch, label, needle
) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    # 行为面要分别验输出文本和退出码，不让其一的差异掩盖另一项漏判。
    for variant in (("output", "exit") if label == "output" else (label,)):
        _install_fake_record(monkeypatch, golden_repo, variant)
        with pytest.raises(release.GoldenPreflightError) as excinfo:
            release.run_golden_preflight(root=repo)
        msg = str(excinfo.value)
        assert needle in msg, msg[:500]
        assert "完整结构差异（未截断）" in msg or variant == "missing"
        assert _worktree_count(repo) == 1


@pytest.mark.parametrize("kind", ["worktree", "index", "head"])
def test_golden_preflight_detects_concurrent_drift(golden_repo, tmp_path, monkeypatch, kind) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    src = golden_repo / GOLDEN_REL

    def record(worktree, candidate_dir) -> None:
        candidate_dir.mkdir(parents=True, exist_ok=True)
        for path in src.glob("*.json"):
            shutil.copy2(path, candidate_dir / path.name)
        (repo / "drift.txt").write_text("x\n", encoding="utf-8")
        if kind in ("index", "head"):
            _git(repo, "add", "drift.txt")
        if kind == "head":
            _git(repo, "commit", "-qm", "drift")

    monkeypatch.setattr(release, "_record_golden_candidate", record)
    with pytest.raises(RuntimeError, match="并发变化"):
        release.run_golden_preflight(root=repo)
    assert _worktree_count(repo) == 1


def test_golden_preflight_refuses_force_removing_foreign_worktree_changes(
    golden_repo, tmp_path, monkeypatch
) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    other = tmp_path / "other-worktree"
    _git(repo, "worktree", "add", "--detach", str(other), "HEAD")
    src = golden_repo / GOLDEN_REL
    captured: dict[str, Path] = {}

    def record(worktree, candidate_dir) -> None:
        candidate_dir.mkdir(parents=True, exist_ok=True)
        for path in src.glob("*.json"):
            shutil.copy2(path, candidate_dir / path.name)
        captured["tree"] = Path(worktree)
        (Path(worktree) / "foreign.txt").write_text("x\n", encoding="utf-8")

    monkeypatch.setattr(release, "_record_golden_candidate", record)
    with pytest.raises(RuntimeError, match="清理失败|拒绝强删"):
        release.run_golden_preflight(root=repo)
    assert captured["tree"].exists()
    assert other.is_dir()
    shutil.rmtree(captured["tree"].parent, ignore_errors=True)


def test_golden_export_candidate_fresh_empty_and_no_workspace_write(
    golden_repo, tmp_path, monkeypatch
) -> None:
    repo = _clone_golden_repo(golden_repo, tmp_path)
    _install_fake_record(monkeypatch, golden_repo)
    dest = tmp_path / "exported-candidate"
    out = release.export_golden_candidate(dest, root=repo)
    assert out == dest
    assert sorted(p.name for p in dest.iterdir()) == sorted(
        f"{name}.json" for name in release.GOLDEN_SCENARIO_NAMES)
    for name in release.GOLDEN_SCENARIO_NAMES:
        assert (dest / f"{name}.json").read_bytes() == (
            golden_repo / GOLDEN_REL / f"{name}.json").read_bytes()
    assert _git(repo, "status", "--porcelain").strip() == ""
    before = {p.name: p.read_bytes() for p in dest.iterdir()}
    with pytest.raises(RuntimeError, match="全新空目录"):
        release.export_golden_candidate(dest, root=repo)
    assert {p.name: p.read_bytes() for p in dest.iterdir()} == before
    with pytest.raises(RuntimeError, match="工作区"):
        release.export_golden_candidate(repo / "exported", root=repo)
    with pytest.raises(RuntimeError, match="完整小写十六进制"):
        release.export_golden_candidate(tmp_path / "bad", root=repo, base_sha="--help")
    with pytest.raises(release.GoldenPreflightError, match="干净工作区"):
        (repo / "dirty.txt").write_text("x\n", encoding="utf-8")
        release.export_golden_candidate(tmp_path / "dirty", root=repo)


def test_golden_preview_check_and_status_do_not_record(monkeypatch, capsys) -> None:
    calls = {"preflight": 0, "sync": 0}
    monkeypatch.setattr(release, "compute_next_beta_version", lambda *a, **k: "0.9.0-beta.2")
    monkeypatch.setattr(release, "_check_clean_worktree_for_release", lambda *a, **k: [])
    monkeypatch.setattr(release, "is_proxy_alive", lambda *a, **k: True)
    monkeypatch.setattr(release, "check_release_commit_scope", lambda *a, **k: None)
    monkeypatch.setattr(release, "run_golden_preflight",
                        lambda *a, **k: calls.__setitem__("preflight", calls["preflight"] + 1))
    monkeypatch.setattr(release, "run_test_suite", lambda *a, **k: None)
    monkeypatch.setattr(release, "sync_version_files",
                        lambda *a, **k: calls.__setitem__("sync", calls["sync"] + 1) or [])
    release.cmd_release(auto=True, dry_run=True)
    assert calls["preflight"] == 0 and calls["sync"] == 1
    assert "DRY RUN 检查全部通过" in capsys.readouterr().out
    seen: dict = {}
    monkeypatch.setattr(release, "cmd_release", lambda **kw: seen.update(kw))
    monkeypatch.setattr(sys, "argv", ["release.py", "--check"])
    release.main()
    assert seen.get("dry_run") is True
    assert calls["preflight"] == 0
    assert "run_golden_preflight" not in inspect.getsource(release.cmd_status)


def test_golden_preflight_blocks_release_and_publish_only_before_writes(monkeypatch, tmp_path) -> None:
    """M461：正式发版与 --publish-only 共用前置，差异必须在测试/写版本/镜像/push 前拒发。"""
    class _Res:
        returncode = 0
        stderr = ""

        def __init__(self, stdout: str = "") -> None:
            self.stdout = stdout

    calls = {"order": [], "tests": 0, "sync": 0, "sensitive": 0, "ci": 0, "publish": 0}

    def fake_run_cmd(cmd, **kw):  # noqa: ARG001
        if cmd == ["git", "status", "--porcelain", "-z"]:
            return _Res("")
        if cmd == "git status -s":
            return _Res("")
        if cmd == "git rev-parse HEAD":
            return _Res("a" * 40 + "\n")
        return _Res("")

    monkeypatch.setattr(release, "run_cmd", fake_run_cmd)
    monkeypatch.setattr(release, "compute_next_beta_version", lambda *a, **k: "0.9.0-beta.2")
    monkeypatch.setattr(release, "is_proxy_alive", lambda *a, **k: True)
    monkeypatch.setattr(release, "check_release_commit_scope",
                        lambda *a, **k: calls["order"].append("scope"))

    def fake_preflight(*a, **k):
        calls["order"].append("golden")
        raise release.GoldenPreflightError("golden mismatch")

    monkeypatch.setattr(release, "run_golden_preflight", fake_preflight)
    monkeypatch.setattr(release, "run_test_suite",
                        lambda *a, **k: calls.__setitem__("tests", calls["tests"] + 1))
    monkeypatch.setattr(release, "sync_version_files",
                        lambda *a, **k: calls.__setitem__("sync", calls["sync"] + 1) or [])
    monkeypatch.setattr(release, "run_version_sensitive_tests",
                        lambda: calls.__setitem__("sensitive", calls["sensitive"] + 1))
    monkeypatch.setattr(release, "run_release_full_ci_and_wait",
                        lambda *a, **k: calls.__setitem__("ci", calls["ci"] + 1) or "1")
    monkeypatch.setattr(release, "verify_npm_live",
                        lambda *a, **k: calls.__setitem__("publish", calls["publish"] + 1) or True)
    with pytest.raises(release.GoldenPreflightError, match="golden mismatch"):
        release.cmd_release(auto=True, dry_run=False)
    assert calls["order"] == ["scope", "golden"]
    assert all(calls[k] == 0 for k in ("tests", "sync", "sensitive", "ci", "publish"))

    (tmp_path / "package.json").write_text(
        json.dumps({"version": "0.9.0-beta.1"}), encoding="utf-8")
    monkeypatch.setattr(release, "ROOT_DIR", tmp_path)
    pub: dict[str, int] = {"mirror": 0, "gate": 0}

    def fake_pub_cmd(cmd, **kw):  # noqa: ARG001
        if cmd == "git status --porcelain":
            return _Res("")
        if cmd == "git rev-parse HEAD":
            return _Res("b" * 40 + "\n")
        if cmd == "git rev-list --count origin/main..HEAD":
            return _Res("0\n")
        return _Res("")

    monkeypatch.setattr(release, "run_cmd", fake_pub_cmd)
    monkeypatch.setattr(release, "sync_guide_mirror",
                        lambda *a, **k: pub.__setitem__("mirror", pub["mirror"] + 1) or False)
    monkeypatch.setattr(release, "run_release_full_ci_and_wait",
                        lambda *a, **k: pub.__setitem__("gate", pub["gate"] + 1) or "1")
    with pytest.raises(release.GoldenPreflightError, match="golden mismatch"):
        release.cmd_publish_only("0.9.0-beta.1")
    assert pub == {"mirror": 0, "gate": 0}
