"""E3 三臂 campaign：fake adapter + tmp git 仓，不启动 Agent/浏览器。"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_ROOT / "scripts"))
import recall_campaign as campaign  # noqa: E402


def git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(root), *args], check=True,
                            capture_output=True, text=True)
    return result.stdout.strip()


def init_repo(root: Path) -> None:
    root.mkdir(parents=True)
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test")


INSTALLER = r'''import argparse, json, pathlib, shutil
p = argparse.ArgumentParser()
p.add_argument("--target", required=True)
p.add_argument("--update", action="store_true")
p.add_argument("--force", action="store_true")
p.add_argument("--no-skill", action="store_true")
p.add_argument("--no-wiring", action="store_true")
a = p.parse_args()
src = pathlib.Path(__file__).resolve().parent
t = pathlib.Path(a.target)
flavor = (src / "flavor").read_text()
for rel in ("scripts", "shared"):
    (t / ".atlas" / rel).mkdir(parents=True, exist_ok=True)
(t / ".atlas/scripts/tool.py").write_text("VERSION = " + repr(flavor) + "\n")
for rel in ("LICENSE", "NOTICE", "package.json", "MANIFEST.json", "VERSION"):
    (t / ".atlas" / rel).write_text(flavor)
if not a.no_skill:
    d = t / ".agents/skills/demo"
    shutil.copytree(src / "skills/demo", d, dirs_exist_ok=True)
    agent = t / ".agents/atlas-reviewer.md"
    agent.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / "agents/atlas-reviewer.md", agent)
if not a.no_wiring:
    agents = t / "AGENTS.md"
    agents.write_text(agents.read_text() + "<!-- ATLAS:START -->\natlas pointer\n<!-- ATLAS:END -->\n")
    gi = t / ".gitignore"
    gi.write_text(gi.read_text() + ".adapter-out/\n# atlas：装配包不入库；规范与任务账本入库（install.py 幂等维护）\n.atlas/*\n!.atlas/tasks/\n!.atlas/spec/\n")
    ini = t / "pytest.ini"
    ini.write_text(ini.read_text().rstrip("\n") + "\nmarkers =\n    ac: mark test with AC ID for traceability\n")
    pi = t / ".pi/extensions/atlas"
    pi.mkdir(parents=True, exist_ok=True)
    (pi / "index.ts").write_text("atlas extension")
    settings = t / ".pi/settings.json"
    data = json.loads(settings.read_text())
    data["extensions"].append("./extensions/atlas/index.ts")
    settings.write_text(json.dumps(data))
'''

ADAPTER = r'''import hashlib, json, os, pathlib, sys, uuid
args = sys.argv[1:]
mode = args[0]
cfg = json.loads(pathlib.Path(os.environ["FAKE_CAMPAIGN_CONFIG"]).read_text())
log = pathlib.Path(os.environ["FAKE_CAMPAIGN_LOG"])
def opt(name, default=None):
    return args[args.index(name) + 1] if name in args else default
def event(**kw):
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(kw, ensure_ascii=False) + "\n")
if mode == "probe":
    event(kind="probe", argv=args)
    if cfg.get("probe_fail"):
        sys.exit(9)
    if "--arm" in args:
        touches = []
        checks = [".atlas/scripts", ".atlas/LICENSE", ".atlas/MANIFEST.json",
                  ".agents/skills/demo", ".agents/atlas-reviewer.md", ".pi/extensions/atlas"]
        touches += [p for p in checks if pathlib.Path(p).exists()]
        for p, needles in {"AGENTS.md": ["<!-- ATLAS:START -->", "<!-- ATLAS:END -->"],
                           ".gitignore": ["# atlas：装配包不入库"],
                           "pytest.ini": ["ac: mark test with AC ID"],
                           ".pi/settings.json": ["./extensions/atlas/index.ts"]}.items():
            f = pathlib.Path(p)
            if f.is_file() and any(n in f.read_text() for n in needles):
                touches.append(p)
        if cfg.get("force_residual"):
            f = pathlib.Path(".atlas/foreign-atlas-touch")
            f.parent.mkdir(exist_ok=True)
            f.write_text("residual")
            touches.append(str(f))
        if cfg.get("bad_probe_json"):
            print("not-json")
            sys.exit(0)
        print(json.dumps({"atlas_touchpoints": touches}))
    sys.exit(0)
if mode == "run":
    task, arm = opt("--task"), opt("--arm")
    out = pathlib.Path(opt("--out"))
    out.mkdir(parents=True, exist_ok=True)
    prompt = opt("--prompt")
    session = "duplicate-session" if cfg.get("duplicate_session") else uuid.uuid4().hex
    state = {"task_id": task, "arm": arm, "run_id": opt("--run-id"),
             "attempt": int(opt("--attempt")), "prompt": prompt, "session_id": session}
    (out / "state.json").write_text(json.dumps(state, ensure_ascii=False))
    event(kind="run", **state)
    if arm == "off":
        keep = ["README.md", ".atlas/config.yaml", ".atlas/tasks/T1.json",
                ".atlas/spec/structure/domains/d.json", ".agents/skills/project/SKILL.md",
                ".pi/settings.json", "pytest.ini", ".gitignore", "AGENTS.md"]
        snap = {p: pathlib.Path(p).read_text(encoding="utf-8") for p in keep if pathlib.Path(p).is_file()}
        (out / "off-snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
    print(json.dumps({"session_id": session}))
    sys.exit(0)
if mode == "collect":
    out = pathlib.Path(opt("--out"))
    state = json.loads((out / "state.json").read_text())
    (out / "transcript").write_text("transcript " + state["prompt"], encoding="utf-8")
    (out / "answer.txt").write_text("答案：中文", encoding="utf-8")
    arm = state["arm"]
    measurements = {"escaped_defects": 0, "false_positives": 0, "alerts": 1,
                    "human_review_minutes": 0, "waiver": False, "skipped": 0}
    measurements.update(cfg.get("measurements", {}).get(arm, {}))
    success = cfg.get("success", {}).get(arm, True)
    artifacts = {"transcript": hashlib.sha256((out / "transcript").read_bytes()).hexdigest(),
                 "answer.txt": hashlib.sha256((out / "answer.txt").read_bytes()).hexdigest()}
    if cfg.get("bad_artifact_hash"):
        artifacts["answer.txt"] = "0" * 64
    prediction = cfg.get("prediction_digests", {}).get(arm, cfg.get("prediction_digest"))
    if arm == "off" and prediction is None:
        prediction = hashlib.sha256(b"[]").hexdigest()
    result = {"schema_version": 1, **state, "prediction_digest": prediction,
              "domain": "HOME",
              "prompt_sha": hashlib.sha256(state["prompt"].encode("utf-8")).hexdigest(),
              "host_toolset_sha": cfg["host_toolset_sha"],
              "atlas_exposure_sha": hashlib.sha256(b"[]").hexdigest() if arm == "off" else cfg["exposures"][arm],
              "status": "pass" if success else "fail", "artifacts": artifacts,
              "transcript_sha": artifacts["transcript"],
              "usage": {"cost_usd": 0.01, "tokens": cfg.get("usage", {}).get(arm, 10)},
              "measurements": measurements, "task_success": success}
    if cfg.get("omit_cost"):
        result["usage"].pop("cost_usd")
    if cfg.get("missing_field"):
        result.pop(cfg["missing_field"])
    print(json.dumps(result, ensure_ascii=False))
    sys.exit(0)
sys.exit(8)
'''


@pytest.fixture
def env(tmp_path: Path) -> SimpleNamespace:
    harness = tmp_path / "harness"
    init_repo(harness)
    (harness / "scripts").mkdir()
    (harness / "scripts/tool.py").write_text("VALUE = 'base'\n")
    (harness / "skills/demo").mkdir(parents=True)
    (harness / "skills/demo/SKILL.md").write_text("base skill")
    (harness / "agents").mkdir()
    (harness / "agents/atlas-reviewer.md").write_text("reviewer")
    (harness / "LICENSE").write_text("license")
    (harness / "flavor").write_text("base")
    (harness / "install.py").write_text(INSTALLER)
    git(harness, "add", "-A")
    git(harness, "commit", "-qm", "base")
    (harness / "scripts/tool.py").write_text("VALUE = 'candidate'\n")
    (harness / "flavor").write_text("candidate")
    git(harness, "add", "-A")
    git(harness, "commit", "-qm", "candidate")

    host = tmp_path / "host"
    init_repo(host)
    (host / "README.md").write_text("项目说明\n")
    (host / "AGENTS.md").write_text("项目规则\n")
    (host / ".gitignore").write_text("project-cache/\n")
    (host / "pytest.ini").write_text("[pytest]\naddopts = -q\n")
    (host / ".atlas/tasks").mkdir(parents=True)
    (host / ".atlas/tasks/T1.json").write_text('{"project": true}')
    (host / ".atlas/config.yaml").write_text("project: true\n")
    (host / ".atlas/spec/structure/domains").mkdir(parents=True)
    (host / ".atlas/spec/structure/domains/d.json").write_text('{"domain":"HOME"}')
    (host / ".agents/skills/project").mkdir(parents=True)
    (host / ".agents/skills/project/SKILL.md").write_text("project skill")
    (host / ".pi").mkdir()
    (host / ".pi/settings.json").write_text('{"extensions":["./project.ts"],"theme":"dark"}')
    subprocess.run([sys.executable, str(harness / "install.py"), "--target", str(host)], check=True)
    git(host, "add", "-A")
    git(host, "add", "-f", ".atlas")
    git(host, "commit", "-qm", "preinstalled parent")
    parent = git(host, "rev-parse", "HEAD")
    host_ref = parent

    adapter = tmp_path / "fake_adapter.py"
    adapter.write_text(ADAPTER)
    config = tmp_path / "adapter-config.json"
    log = tmp_path / "adapter.jsonl"
    prompt = "请修复中文问题\n保留 exact  spaces 与换行"
    data = {
        "schema_version": 1, "host_ref": host_ref,
        "tasks": [{"task_id": "T1", "parent_commit": parent, "prompt": prompt,
                   "prediction_digest": "a" * 64, "domain": "HOME"}],
        "model_config_sha": "b" * 64,
        "harness": {"root": str(harness), "base": git(harness, "rev-parse", "HEAD~1"),
                    "candidate": "HEAD"},
        "host_toolset_sha": "c" * 64, "registry_sha256": "d" * 64,
        "blinding_mapping_sha256": "e" * 64,
        "rubric_version": "rubric-v0",
        "split": {"method": "closed_at_chronological", "development_fraction": 0.7,
                  "holdout": "last30", "domain_holdout": "UNUSED", "reliability_k": 3,
                  "reliability_subset": []},
        "thresholds": {"escaped_defect_max_increase": 0,
                       "task_success_min_decrease": 0,
                       "production_hard_miss_non_increasing": True,
                       "production_over_relative_increase_max": 0.2,
                       "advisory_over_relative_increase_max": 0.2,
                       "over_growth_requires_recall_improvement": True,
                       "false_positive_rate_max": 0.05,
                       "waiver_rate_budget": 0.1,
                       "skip_bypass_rate_max": 0.1,
                       "human_review_median_increase_minutes_max": 1,
                       "human_review_p90_increase_minutes_max": 3,
                       "injected_chars_p90_max": 3000,
                       "token_p90_relative_increase_max": 0.1,
                       "wall_time_p90_relative_increase_max": 1,
                       "measurement_coverage_min": 0.8,
                       "weak_base_rate_max": 0.2,
                       "domain_holdout_regression_allowed": True},
        "exclusions": {"policy_version": "v1", "rules": ["generated/**"],
                       "default": "retain_actual_unclassified_files"}, "arms": ["off", "base", "candidate"],
        "budget": {"approved": True, "approved_by": "maintainer", "max_runs": 3, "max_cost": 1},
        "adapter": {"version": "fake-1", "probe": [sys.executable, str(adapter), "probe"],
                    "run": [sys.executable, str(adapter), "run"],
                    "collect": [sys.executable, str(adapter), "collect"],
                    "capabilities": sorted(campaign.REQUIRED_CAPABILITIES)},
    }
    exposures = {arm: campaign._exposure_signature(source)
                 for arm, source in (("base", harness), ("candidate", harness))}
    # 两份 source 的 base/candidate 摘要必须不同；用 git worktree 取得真实基线。
    base_wt = tmp_path / "base-source"
    git(harness, "worktree", "add", "--detach", str(base_wt), "HEAD~1")
    exposures["base"] = campaign._exposure_signature(base_wt)
    behavior = {"host_toolset_sha": "c" * 64, "exposures": exposures}
    config.write_text(json.dumps(behavior))
    def write_archive(month: str, predicted: list[str], actual: list[str], states: dict,
                      closed_at: str, injected: int) -> str:
        task_dir = host / f".atlas/tasks/archive/{month}/T1"
        task_dir.mkdir(parents=True)
        impact = {"category": "impact", "touched_files": predicted, "inputs": {"paths": []}, "layers": []}
        digest = hashlib.sha256(json.dumps(sorted(predicted), ensure_ascii=False).encode()).hexdigest()
        reconcile = {"schema_version": 2, "task_id": "T1", "closed_at": closed_at,
                     "prediction_id": "p-" + month, "predicted_digest": digest, "actual_files": actual,
                     "miss_known": [], "cross_domain_leak": [], "file_states": states, "waiver": None,
                     "skip_reason": [], "warns": [], "weak_base": False,
                     "fras_row_stats": {"valid_rows": len(states), "invalid_rows": 0}}
        manifest = {"scope_paths": predicted, "aoci_candidates_2hop": [], "cold_files": [],
                    "injected": {"spec_chars": injected, "advisory_chars": 0}}
        (task_dir / "task.json").write_text(json.dumps({"id": "T1", "affected_domains": ["HOME"]}), encoding="utf-8")
        (task_dir / "impact.json").write_text(json.dumps(impact), encoding="utf-8")
        (task_dir / "dispatch-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (task_dir / "impact-reconcile.json").write_text(json.dumps(reconcile), encoding="utf-8")
        return digest

    base_digest = write_archive("2026-11", ["a"], ["a"], {"a": "known"},
                                "2026-11-01T00:00:00+00:00", 100)
    candidate_digest = write_archive("2026-10", ["a", "b"], ["a", "b"],
                                     {"a": "known", "b": "known"},
                                     "2026-10-01T00:00:00+00:00", 100)
    git(host, "add", "-A")
    git(host, "commit", "-qm", "archived prediction fixtures")
    parent = git(host, "rev-parse", "HEAD")
    host_ref = parent
    data["host_ref"] = host_ref
    data["tasks"][0]["parent_commit"] = parent
    data["tasks"][0].pop("prediction_digest", None)
    data["tasks"][0]["prediction_digests"] = {"base": base_digest, "candidate": candidate_digest}
    behavior["prediction_digests"] = {"base": base_digest, "candidate": candidate_digest}
    config.write_text(json.dumps(behavior))
    return SimpleNamespace(tmp=tmp_path, harness=harness, host=host, parent=parent,
                           host_ref=host_ref, manifest=data, config=config, log=log,
                           adapter=adapter, prompt=prompt, exposures=exposures)


def write_manifest(env: SimpleNamespace) -> Path:
    path = env.tmp / "manifest.json"
    path.write_text(json.dumps(env.manifest, ensure_ascii=False), encoding="utf-8")
    return path


def run(env: SimpleNamespace, *, manifest: Path | None = None, arms="off,base,candidate",
        extra=()) -> subprocess.CompletedProcess[str]:
    manifest = manifest or write_manifest(env)
    out = env.tmp / "out"
    cmd = [sys.executable, str(PKG_ROOT / "scripts/atlas_eval.py"), "--root", str(env.host),
           "campaign", "--manifest", str(manifest), "--arms", arms, "--out", str(out),
           "--worktree-root", str(env.tmp / "worktrees"), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "FAKE_CAMPAIGN_CONFIG": str(env.config),
                               "FAKE_CAMPAIGN_LOG": str(env.log)})


def ledger(env: SimpleNamespace) -> dict:
    return json.loads((env.tmp / "out/ledger.json").read_text(encoding="utf-8"))


def events(env: SimpleNamespace) -> list[dict]:
    return [json.loads(line) for line in env.log.read_text(encoding="utf-8").splitlines()] if env.log.exists() else []


def set_behavior(env: SimpleNamespace, **changes) -> None:
    data = json.loads(env.config.read_text())
    data.update(changes)
    env.config.write_text(json.dumps(data))


def test_unapproved_budget_rc3_without_probe_or_agent(env):
    env.manifest["budget"]["approved"] = False
    result = run(env)
    assert result.returncode == 3, result.stderr
    assert ledger(env)["exit_code"] == 3
    assert events(env) == []


def test_probe_failure_rc3_without_agent(env):
    set_behavior(env, probe_fail=True)
    result = run(env)
    assert result.returncode == 3, result.stderr
    assert [event["kind"] for event in events(env)] == ["probe"]


def test_off_sanitizes_and_preserves_project_files(env):
    result = run(env)
    assert result.returncode == 0, (result.stderr, ledger(env).get("gate_failures"), ledger(env).get("errors"))
    data = ledger(env)
    snapshot = json.loads((env.tmp / "out/results/T1/off/attempt-1/off-snapshot.json").read_text())
    assert snapshot["README.md"] == "项目说明\n"
    assert snapshot[".atlas/config.yaml"] == "project: true\n"
    assert snapshot[".atlas/tasks/T1.json"] == '{"project": true}'
    assert snapshot[".atlas/spec/structure/domains/d.json"] == '{"domain":"HOME"}'
    assert snapshot[".agents/skills/project/SKILL.md"] == "project skill"
    assert "项目规则" in snapshot["AGENTS.md"] and "ATLAS" not in snapshot["AGENTS.md"]
    assert "project-cache/" in snapshot[".gitignore"] and "atlas" not in snapshot[".gitignore"]
    assert ".adapter-out/" in snapshot[".gitignore"], "项目自有忽略规则不得被误删"
    assert "addopts = -q" in snapshot["pytest.ini"] and "ac: mark" not in snapshot["pytest.ini"]
    settings = json.loads(snapshot[".pi/settings.json"])
    assert settings == {"extensions": ["./project.ts"], "theme": "dark"}
    assert data["off_sanitization"][0]["tree"]["files"] > 0
    assert data["off_sanitization"][0]["off_commit"]["parent"] == env.parent
    assert data["off_sanitization"][0]["off_commit"]["commit"]
    assert git(env.host, "branch", "--list", "evaluation-baseline-*") == ""
    assert len(data["off_sanitization"][0]["actions"]) >= 10


def test_unapproved_budget_with_null_signer_is_rc3(env):
    env.manifest["budget"] = {"approved": False, "approved_by": None,
                              "max_runs": 0, "max_cost": 0}
    result = run(env)
    assert result.returncode == 3, result.stderr
    assert not events(env)


def test_preregistration_template_returns_budget_rc3(env):
    result = subprocess.run([
        sys.executable, str(PKG_ROOT / "scripts/atlas_eval.py"), "--root", str(env.host),
        "campaign", "--manifest", str(PKG_ROOT / "tests/fixtures/rfc-20261127-03/eval-manifest.json"),
        "--out", str(env.tmp / "template-out")], capture_output=True, text=True, timeout=30)
    assert result.returncode == 3, result.stderr
    assert "预算未批准" in result.stderr


def test_off_ownership_conflict_preserves_project_skill(env):
    conflict = env.tmp / "conflict-host"
    shutil.copytree(env.host, conflict)
    skill = conflict / ".agents/skills/demo/SKILL.md"
    skill.write_text("project-owned skill", encoding="utf-8")
    with pytest.raises(campaign.CampaignError, match="所有权冲突"):
        campaign._sanitize_off(conflict, env.host, env.parent, [env.harness])
    assert skill.read_text(encoding="utf-8") == "project-owned skill"


def test_off_ownership_conflict_preserves_project_agent_file(env):
    conflict = env.tmp / "agent-conflict-host"
    shutil.copytree(env.host, conflict)
    agent = conflict / ".agents/atlas-reviewer.md"
    agent.write_text("project-owned agent", encoding="utf-8")
    with pytest.raises(campaign.CampaignError, match="所有权冲突"):
        campaign._sanitize_off(conflict, env.host, env.parent, [env.harness])
    assert agent.read_text(encoding="utf-8") == "project-owned agent"


def test_off_ownership_accepts_host_manifest_for_historical_skill(env):
    conflict = env.tmp / "historical-host"
    shutil.copytree(env.host, conflict)
    skill = conflict / ".agents/skills/demo/SKILL.md"
    skill.write_text("historical atlas skill", encoding="utf-8")
    (conflict / ".atlas/MANIFEST.json").write_text(json.dumps({
        "files": {"skills/demo/SKILL.md": hashlib.sha256(skill.read_bytes()).hexdigest()}}), encoding="utf-8")
    campaign._sanitize_off(conflict, env.host, env.parent, [env.harness])
    assert not skill.exists()


def test_pi_settings_removal_preserves_project_formatting(tmp_path):
    settings = tmp_path / ".pi/settings.json"
    settings.parent.mkdir()
    settings.write_text('{\n  "theme": "dark",\n  "extensions": ["./project.ts", "./extensions/atlas/index.ts"]\n}\n', encoding="utf-8")
    actions = []
    campaign._strip_pi(tmp_path, actions)
    assert settings.read_text(encoding="utf-8") == '{\n  "theme": "dark",\n  "extensions": ["./project.ts"]\n}\n'
    assert actions


def test_pi_settings_single_atlas_extension_becomes_empty_array(tmp_path):
    settings = tmp_path / ".pi/settings.json"
    settings.parent.mkdir()
    settings.write_text('{"extensions": ["./extensions/atlas/index.ts"]}\n', encoding="utf-8")
    campaign._strip_pi(tmp_path, [])
    assert json.loads(settings.read_text(encoding="utf-8")) == {"extensions": []}


def test_off_residual_probe_invalidates_sample_rc2(env):
    set_behavior(env, force_residual=True)
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "残留" in result.stderr
    assert ledger(env)["exit_code"] == 2


def test_malformed_off_probe_is_not_ready_rc3(env):
    set_behavior(env, bad_probe_json=True)
    result = run(env)
    assert result.returncode == 3, result.stderr
    assert not any(event["kind"] == "run" for event in events(env))


def test_missing_cost_evidence_with_cost_budget_rc2(env):
    set_behavior(env, omit_cost=True)
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "cost_usd" in result.stderr


def test_worktree_root_preserves_user_files_on_failure(env):
    workroot = env.tmp / "user-worktrees"
    workroot.mkdir()
    sentinel = workroot / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    env.manifest["adapter"]["probe"] = ["/definitely/missing/probe"]
    result = subprocess.run([
        sys.executable, str(PKG_ROOT / "scripts/atlas_eval.py"), "--root", str(env.host),
        "campaign", "--manifest", str(write_manifest(env)), "--out", str(env.tmp / "out"),
        "--worktree-root", str(workroot)], capture_output=True, text=True, timeout=30)
    assert result.returncode == 3
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_output_inside_business_repo_is_refused_without_writes(env):
    out = env.host / "campaign-out"
    result = subprocess.run([
        sys.executable, str(PKG_ROOT / "scripts/atlas_eval.py"), "--root", str(env.host),
        "campaign", "--manifest", str(write_manifest(env)), "--out", str(out)],
        capture_output=True, text=True, timeout=30)
    assert result.returncode == 2
    assert not out.exists()


def test_three_arms_same_nonascii_prompt_and_toolset_fresh_sessions(env):
    result = run(env)
    assert result.returncode == 0, (result.stderr, ledger(env).get("gate_failures"), ledger(env).get("errors"))
    runs = [event for event in events(env) if event["kind"] == "run"]
    assert len(runs) == 3
    assert {event["prompt"] for event in runs} == {env.prompt}
    assert {event["prompt"] and hashlib.sha256(event["prompt"].encode()).hexdigest() for event in runs} == {
        hashlib.sha256(env.prompt.encode()).hexdigest()}
    assert len({event["session_id"] for event in runs}) == 3
    rows = ledger(env)["results"]
    assert ledger(env)["manifest_sha"] == hashlib.sha256(write_manifest(env).read_bytes()).hexdigest()
    result_file = env.tmp / "out/results/T1/off/attempt-1/campaign-result.json"
    assert json.loads(result_file.read_text())["schema_version"] == 1
    assert {row["host_toolset_sha"] for row in rows} == {"c" * 64}
    off = next(row for row in rows if row["arm"] == "off")
    assert off["atlas_exposure_sha"] == hashlib.sha256(b"[]").hexdigest()
    assert len({row["atlas_exposure_sha"] for row in rows}) == 3
    assert not list((env.tmp / "worktrees").glob("*")) if (env.tmp / "worktrees").exists() else True


def test_collect_missing_field_rc2(env):
    set_behavior(env, missing_field="transcript_sha")
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "缺字段" in result.stderr


def test_complete_evidence_red_task_rc0(env):
    set_behavior(env, success={"off": False, "base": False, "candidate": False})
    result = run(env)
    assert result.returncode == 0, (result.stderr, ledger(env).get("gate_failures"), ledger(env).get("errors"))
    assert all(row["status"] == "fail" for row in ledger(env)["results"])


@pytest.mark.parametrize("key,value", [("escaped_defects", 1), ("false_positives", 1)])
def test_preregistered_candidate_regression_rc1(env, key, value):
    set_behavior(env, measurements={"candidate": {key: value}})
    result = run(env)
    assert result.returncode == 1, result.stderr
    assert ledger(env)["gate_failures"]


def test_token_p90_regression_rc1(env):
    set_behavior(env, usage={"base": 100, "candidate": 1000})
    result = run(env)
    assert result.returncode == 1, result.stderr
    assert "guardrail:token" in ledger(env)["gate_failures"]


def test_missing_archive_makes_arm_evidence_incomplete_rc2(env):
    (env.host / ".atlas/tasks/archive/2026-11/T1/impact-reconcile.json").unlink()
    result = run(env)
    assert result.returncode == 2, (result.stderr, ledger(env).get("errors"))
    assert "缺逐臂归档 reconcile" in result.stderr


def test_same_assembly_is_refused_rc2(env):
    env.manifest["harness"]["candidate"] = env.manifest["harness"]["base"]
    assert run(env).returncode == 2


def test_null_waiver_budget_is_not_preregistered_rc2(env):
    env.manifest["thresholds"]["waiver_rate_budget"] = None
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "未完成预注册" in result.stderr


def test_incomplete_preregistration_is_rc2(env):
    env.manifest["split"]["domain_holdout"] = "REQUIRED_DOMAIN"
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "未完成预注册" in result.stderr


def test_missing_domain_holdout_is_incomplete_rc2(env):
    env.manifest["thresholds"]["domain_holdout_regression_allowed"] = False
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "整域留出" in result.stderr


def test_missing_adapter_executable_is_not_ready_rc3(env):
    env.manifest["adapter"]["run"] = ["/definitely/missing/adapter"]
    assert run(env).returncode == 3


def test_zero_alerts_is_na_not_incomplete(env):
    set_behavior(env, measurements={arm: {"alerts": 0, "false_positives": 0}
                                    for arm in ("off", "base", "candidate")})
    result = run(env)
    assert result.returncode == 0, (result.stderr, ledger(env).get("errors"))
    guard = next(c for c in ledger(env)["measurement_summary"]["guardrails"]
                 if c["metric"] == "false_positive_rate")
    assert guard["value"] is None and guard["pass"] is True and guard["note"] == "no_alerts"


def test_task_success_drop_rc1(env):
    set_behavior(env, success={"candidate": False})
    assert run(env).returncode == 1


def test_missing_measurement_is_incomplete_not_pass(env):
    set_behavior(env, missing_field="measurements")
    result = run(env)
    assert result.returncode == 2, result.stderr


def test_duplicate_session_rejected_rc2(env):
    set_behavior(env, duplicate_session=True)
    result = run(env)
    assert result.returncode == 2, result.stderr
    assert "重复 session_id" in result.stderr


def test_artifact_hash_mismatch_rc2(env):
    set_behavior(env, bad_artifact_hash=True)
    assert run(env).returncode == 2


def test_reliability_k3_requires_explicit_manifest_and_budget(env):
    env.manifest["tasks"][0]["reliability_k"] = 3
    env.manifest["split"]["reliability_subset"] = ["T1"]
    result = run(env)
    assert result.returncode == 3
    assert "max_runs" in result.stderr
    env.manifest["budget"]["max_runs"] = 9
    result = run(env)
    assert result.returncode == 0, (result.stderr, ledger(env).get("gate_failures"), ledger(env).get("errors"))
    assert len(ledger(env)["results"]) == 9
    assert {row["attempt"] for row in ledger(env)["results"]} == {1, 2, 3}


def test_manifest_rejects_escaping_exclusion(env):
    env.manifest["exclusions"]["rules"] = ["../outside/**"]
    path = write_manifest(env)
    with pytest.raises(campaign.CampaignError, match="逃逸"):
        campaign.load_manifest(path)


def test_manifest_rejects_duplicate_task_and_bool_threshold(env):
    env.manifest["tasks"].append(dict(env.manifest["tasks"][0]))
    with pytest.raises(campaign.CampaignError, match="重复 task_id"):
        campaign.load_manifest(write_manifest(env))
    env.manifest["tasks"].pop()
    env.manifest["thresholds"]["escaped_defect_max_increase"] = True
    with pytest.raises(campaign.CampaignError, match="数字"):
        campaign.load_manifest(write_manifest(env))


def test_artifact_path_escape_rejected(env, tmp_path):
    set_behavior(env, missing_field="artifacts")
    # 缺字段路径已覆盖；这里直接钉安全路径校验的正反例。
    assert campaign._safe_rel("generated/file.json", "x") == "generated/file.json"
    for value in ("../x", "/tmp/x", "C:/x", "a/../../x", "a\\x"):
        with pytest.raises(campaign.CampaignError):
            campaign._safe_rel(value, "x")


def test_campaign_and_host_cli_force_source_package_script(tmp_path):
    local = tmp_path / ".atlas/scripts"
    local.mkdir(parents=True)
    (local / "atlas_eval.py").write_text("print('LOCAL_OLD_SCRIPT'); raise SystemExit(42)\n")
    for subcommand in ("campaign", "host"):
        result = subprocess.run(["node", str(PKG_ROOT / "bin/atlas.js"), "eval", subcommand, "--help"],
                                cwd=tmp_path, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        assert "LOCAL_OLD_SCRIPT" not in result.stdout
        assert subcommand in result.stdout
