#!/usr/bin/env python3
"""solution Phase 1：清单 / CLI / lock / check 的回归测试。"""
from __future__ import annotations

import atexit
import importlib.util
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "atlas_solution.py"


def load_core():
    path = PKG_ROOT / "_support" / "solution.py"
    spec = importlib.util.spec_from_file_location("_atlas_solution_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_e2e_kernel():
    path = PKG_ROOT / "_support" / "solution_e2e.py"
    spec = importlib.util.spec_from_file_location("_atlas_solution_e2e_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


core = load_core()
e2e_kernel = load_e2e_kernel()


def seed_requirement_roots(root: Path, data: dict) -> None:
    """为清单中带 requirement_root 的需求行建父/成员落点（类型/状态/跨仓来源合法）。"""
    solution = data.get("solution") or "demo"
    members = {str(m.get("name")): root / str(m.get("path"))
               for m in (data.get("members") or []) if isinstance(m, dict)}
    seen_parents: set[str] = set()
    for req in data.get("requirements") or []:
        if not isinstance(req, dict):
            continue
        rid = str(req.get("id") or "").strip()
        if not rid:
            continue
        if rid not in seen_parents:
            seen_parents.add(rid)
            pdir = root / "product" / "requirements" / rid
            if not pdir.exists():
                pdir.mkdir(parents=True)
                (pdir / "requirement.md").write_text(
                    f"# {rid}\n\n**类型**：初始需求\n**状态**：已确认\n\n"
                    "## 1. 背景与目标\n\nx\n", encoding="utf-8")
                (pdir / "items.md").write_text(
                    "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
                    "| R-01 | — | — | x |\n\n条目总数：1\n", encoding="utf-8")
        root_rel = req.get("requirement_root")
        member_name = str(req.get("member") or "").strip()
        if not root_rel or member_name not in members:
            continue
        mdir = members[member_name]
        target = mdir / str(root_rel)
        if target.exists():
            continue
        target.mkdir(parents=True)
        (target / "requirement.md").write_text(
            f"# {req.get('task_slug') or rid}\n\n**类型**：跨仓子需求\n"
            f"**状态**：已确认\n**跨仓来源**：{solution}#{rid}\n\n"
            "## 1. 背景与目标\n\nx\n", encoding="utf-8")
        (target / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | — | — | x |\n\n条目总数：1\n", encoding="utf-8")


def _git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    if extra:
        env.update(extra)
    return env


def git(cwd: Path, *args: str) -> None:
    # _git_env 关闭了全局/系统配置，CI 上 merge 等需要身份的命令必须显式给 -c。
    subprocess.run(["git", "-C", str(cwd), "-c", "user.email=a@b",
                    "-c", "user.name=a", *args], check=True,
                   capture_output=True, text=True, env=_git_env())


_DEFAULT_REPO_TEMPLATE: Path | None = None


def _build_default_repo_template(path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=path, check=True, env=_git_env())
    git(path, "config", "core.autocrlf", "false")
    # 关掉后台 maintenance/gc：模板仓会被其它用例 copytree，git 后台写 .git/objects/*.lock
    # 后又删掉，会让复制撞上「文件中途消失」（macOS CI 实测 1 例 flake）。
    git(path, "config", "gc.auto", "0")
    git(path, "config", "maintenance.auto", "false")
    target = path / "app.txt"
    target.write_text("app\n", encoding="utf-8", newline="\n")
    git(path, "add", "-A")
    git(path, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "init")
    return path


def _get_default_repo_template() -> Path:
    global _DEFAULT_REPO_TEMPLATE
    if _DEFAULT_REPO_TEMPLATE is None:
        tpl = Path(tempfile.mkdtemp(prefix="atlas-solution-repo-tpl-"))
        atexit.register(shutil.rmtree, tpl, ignore_errors=True)
        _build_default_repo_template(tpl)
        _DEFAULT_REPO_TEMPLATE = tpl
    return _DEFAULT_REPO_TEMPLATE


def make_repo(path: Path, files: dict[str, str] | None = None) -> Path:
    path.mkdir(parents=True)
    if files is None:
        shutil.copytree(_get_default_repo_template(), path,
                        dirs_exist_ok=True, symlinks=True,
                        # 瞬态锁文件可能在枚举后、复制前被 git 删掉 ⇒ 跳过而不是让整次复制失败
                        ignore=shutil.ignore_patterns("*.lock"))
        return path
    subprocess.run(["git", "init", "-q"], cwd=path, check=True, env=_git_env())
    git(path, "config", "core.autocrlf", "false")
    for rel, text in files.items():
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    git(path, "add", "-A")
    git(path, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "init")
    return path


def test_init_federated_creates_manifest_and_skeleton(tmp_path: Path) -> None:
    make_repo(tmp_path / "web", {"src/a.js": "export const a = 1;\n"})
    make_repo(tmp_path / "api", {"app.py": "print(1)\n"})
    path = core.init_solution(
        tmp_path, "demo",
        [("web", "web", "frontend"), ("api", "api", "backend")],
        install=False,
    )
    text = path.read_text(encoding="utf-8")
    assert "mode: federated" in text
    assert "assets: member" in text
    data = core.load_manifest(tmp_path)
    assert [m["name"] for m in data["members"]] == ["web", "api"]
    assert (tmp_path / "atlas.config.yaml").is_file()
    assert (tmp_path / "product" / "stack-profile.yaml").is_file()
    assert (tmp_path / "product" / "facts" / "solution-facts.md").is_file()
    assert not (tmp_path / ".atlas").exists()


def test_init_rejects_path_escape(tmp_path: Path) -> None:
    with pytest.raises(core.SolutionError):
        core.init_solution(tmp_path, "demo", [("web", "../web", "frontend")],
                           install=False)


def test_b_v18_init_fail_closed_when_reader_version_unknown(
        tmp_path: Path, monkeypatch) -> None:
    """RFC §5.2 第 8 条 / V-18：三级来源全缺 ⇒ init exit 2 且不写任何文件。"""
    import shutil

    toolroot = tmp_path / "toolroot"
    toolroot.mkdir()
    monkeypatch.setattr(core, "_TOOL_PACKAGE_ROOT", toolroot)
    make_repo(tmp_path / "web")
    before = sorted(p.name for p in tmp_path.iterdir())

    with pytest.raises(core.SolutionError, match="reader_version_unknown"):
        core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                           install=False)
    assert sorted(p.name for p in tmp_path.iterdir()) == before

    # CLI 面：真跑一份「工具包根没有 package.json」的副本，确认 exit 2 与固定提示
    pkg = tmp_path / "tool"
    (pkg / "scripts").mkdir(parents=True)
    shutil.copy(PKG_ROOT / "scripts" / "atlas_solution.py",
                pkg / "scripts" / "atlas_solution.py")
    shutil.copytree(PKG_ROOT / "_support", pkg / "_support",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    target = tmp_path / "proj"
    (target / "web").mkdir(parents=True)
    res = subprocess.run(
        [sys.executable, str(pkg / "scripts" / "atlas_solution.py"),
         "--root", str(target), "init", "--name", "demo", "--member", "web=web"],
        capture_output=True, text=True)
    assert res.returncode == 2, (res.returncode, res.stdout, res.stderr)
    assert "reader_version_unknown" in res.stderr
    assert not (target / core.MANIFEST_NAME).exists()
    assert not (target / "atlas.config.yaml").exists()
    assert not (target / "product").exists()


def test_manifest_rejects_unified(tmp_path: Path) -> None:
    (tmp_path / "web").mkdir()
    (tmp_path / core.MANIFEST_NAME).write_text(
        "version: 2\nsolution: demo\nmode: unified\n"
        "definition:\n  domain: solution\n  path: product/facts/solution-facts.md\n"
        "acceptance_cutover: 2027-03-31\nmembers:\n"
        "  - name: web\n    path: web\n    assets: member\n",
        encoding="utf-8",
    )
    with pytest.raises(core.SolutionError, match="Phase 2"):
        core.load_manifest(tmp_path)


def test_check_warns_non_git_member(tmp_path: Path) -> None:
    (tmp_path / "web").mkdir()
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    data = core.check_solution(tmp_path)
    assert data["overall"] == "WARN"
    assert any("不是 git 仓" in c["detail"] for c in data["checks"])


def test_lock_roundtrip_and_head_drift(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    data = core.load_manifest(tmp_path)
    core.write_lock(tmp_path, data)
    lock = core.read_lock(tmp_path)
    assert lock and lock["members"][0]["name"] == "web"
    assert core.check_solution(tmp_path)["overall"] == "WARN"
    (tmp_path / "web" / "new.txt").write_text("new\n", encoding="utf-8")
    git(tmp_path / "web", "add", "new.txt")
    git(tmp_path / "web", "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "new")
    drift = core.check_solution(tmp_path)
    assert any("HEAD 漂移" in c["detail"] for c in drift["checks"])


def test_diff_reports_commits_since_lock(tmp_path: Path) -> None:
    member = make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    (member / "new.txt").write_text("new\n", encoding="utf-8")
    git(member, "add", "new.txt")
    git(member, "-c", "user.email=a@b", "-c", "user.name=a",
        "commit", "-qm", "member change")
    entry = core.diff_solution(tmp_path)["members"][0]
    assert entry["head"] != entry["locked_head"]
    assert any("member change" in c for c in entry["commits"])
    assert "自锁以来提交" in core.render_diff({"solution": "demo",
                                               "mode": "federated",
                                               "members": [entry]})
    res = run_cli(tmp_path, "--root", str(tmp_path), "diff", "--json")
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout)["members"][0]["name"] == "web"


def test_contract_fingerprint_drift(tmp_path: Path) -> None:
    make_repo(tmp_path / "api", {"openapi.yaml": "openapi: 3.0.0\n"})
    make_repo(tmp_path / "web", {"client.ts": "// client\n"})
    core.init_solution(
        tmp_path, "demo",
        [("api", "api", "backend"), ("web", "web", "frontend")],
        install=False,
        contracts=[{"id": "c1", "producer": "api", "producer_path": "openapi.yaml",
                    "consumer": "web", "consumer_path": "client.ts"}],
    )
    data = core.load_manifest(tmp_path)
    core.write_lock(tmp_path, data)
    (tmp_path / "api" / "openapi.yaml").write_text("openapi: 3.1.0\n",
                                                    encoding="utf-8")
    result = core.check_solution(tmp_path)
    assert any("producer_sha256 漂移" in c["detail"] for c in result["checks"])


def test_adopt_detects_members_with_atlas_assets(tmp_path: Path) -> None:
    for name in ("web", "api"):
        path = make_repo(tmp_path / name)
        (path / "atlas.config.yaml").write_text("version: 1\nlayout:\n  assets_root: product\n",
                                                 encoding="utf-8")
    _, members = core.adopt_solution(tmp_path, "demo", install=False)
    assert [m["name"] for m in members] == ["api", "web"]
    assert core.manifest_path(tmp_path).is_file()


def test_adopt_member_guidance(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    with pytest.raises(core.SolutionError) as err:
        core.adopt_solution(tmp_path, "demo", install=False)
    assert all(s in str(err.value) for s in ("atlas init", "solution adopt", "--member", "unified"))
    core.adopt_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    # 两档分开（RFC-20261214-02 R6b）：没装线束 ⇒「未装线束」，且要给出 atlas init 动作。
    warnings = [c["detail"] for c in core.check_solution(tmp_path)["checks"]
                if c["status"] == "WARN" and "未装线束" in c["detail"]]
    assert len(warnings) == 1 and "atlas init" in warnings[0] and "--member" in warnings[0]


def test_installed_but_not_onboarded_member_gets_its_own_warning(tmp_path: Path) -> None:
    """R6b：`atlas init` 过但没开户的成员，要报「已装线束·未开户」而不是沉默。

    反面对照：补齐 `<资产根>/prd/prd.md` + 结构事实之后，这条 WARN 必须消失
    （否则等于给所有成员钉一条永不收敛的提醒）。
    """
    member = make_repo(tmp_path / "web")
    (member / "atlas.config.yaml").write_text("version: 1\nlayout:\n  assets_root: product\n",
                                              encoding="utf-8")
    (member / "product").mkdir()
    (member / "product" / "stack-profile.yaml").write_text("origin: adopt\n", encoding="utf-8")
    core.adopt_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)

    def onboarding_warnings() -> list[str]:
        return [c["detail"] for c in core.check_solution(tmp_path)["checks"]
                if c["status"] == "WARN" and "已装线束·未开户" in c["detail"]]

    assert len(onboarding_warnings()) == 1, "装了线束但没开户 ⇒ 必须出声"
    (member / "product" / "facts").mkdir()
    (member / "product" / "facts" / "facts.md").write_text("# 全局 PRD\n", encoding="utf-8")
    (member / ".atlas" / "spec" / "structure").mkdir(parents=True)
    (member / ".atlas" / "spec" / "structure" / "_meta.json").write_text("{}", encoding="utf-8")
    assert onboarding_warnings() == [], "开户完成后该 WARN 必须消失"


def test_custom_assets_root_member_is_not_misjudged(tmp_path: Path) -> None:
    """R6b 判据必须读成员自己的 assets_root，不得写死 `product/`（评审 A 的发现）。"""
    member = make_repo(tmp_path / "web")
    (member / "atlas.config.yaml").write_text("version: 1\nlayout:\n  assets_root: 产品\n",
                                              encoding="utf-8")
    (member / "产品" / "prd").mkdir(parents=True)
    (member / "产品" / "prd" / "prd.md").write_text("# 全局 PRD\n", encoding="utf-8")
    (member / "产品" / "stack-profile.yaml").write_text("origin: adopt\n", encoding="utf-8")
    (member / ".atlas" / "spec" / "structure").mkdir(parents=True)
    (member / ".atlas" / "spec" / "structure" / "_meta.json").write_text("{}", encoding="utf-8")
    assert core.member_onboarding(member) == "done", "自定义资产根的已开户成员不得被判成未开户"
    core.adopt_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    details = [c["detail"] for c in core.check_solution(tmp_path)["checks"]
               if "未开户" in c["detail"] or "未装线束" in c["detail"]]
    assert details == [], details


def test_adopt_unavailable_member_does_not_create_lock(tmp_path: Path) -> None:
    res = run_cli(tmp_path, "--root", str(tmp_path), "adopt", "--name", "demo",
                  "--member", "web=web", "--no-install")
    assert res.returncode == 0 and "未生成首锁" in res.stdout and "lock --update" in res.stdout, res
    assert core.manifest_path(tmp_path).exists()
    assert not core.lock_path(tmp_path).exists()


@pytest.mark.parametrize("refresh_template", [False, True])
def test_adopt_first_definition_then_replacement(tmp_path: Path, refresh_template: bool) -> None:
    git(tmp_path, "init", "-q")
    make_repo(tmp_path / "web", {"atlas.config.yaml": "version: 1\nlayout:\n  assets_root: product\n"})
    core.adopt_solution(tmp_path, "demo", assets_root="docs", install=False)
    path = tmp_path / "docs/facts/solution-facts.md"
    initial = core.read_lock(tmp_path)
    day = initial["definition"]["prd_date"]
    if not refresh_template:
        # 存量 v2 首锁没有骨架指纹。
        initial["definition"].pop("skeleton_sha256")
        _write_lock_json(tmp_path, initial)
    validate = [sys.executable, str(PKG_ROOT / "validators/validate_facts.py"), "--root", str(tmp_path)]
    res = subprocess.run(validate, capture_output=True, text=True)
    assert res.returncode == 0 and "WARN" in res.stdout and "骨架" in res.stdout, res.stdout
    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME, "atlas.config.yaml", "docs")
    args = ("--root", str(tmp_path), "lock", "--update")
    if refresh_template:
        assert run_cli(tmp_path, *args).returncode == 0
        commit_root(tmp_path, core.LOCK_NAME)
        template = tmp_path / ".atlas/templates/facts/domain.md"
        template.parent.mkdir(parents=True)
        template.write_text("新版模板\n", encoding="utf-8")
        assert subprocess.run(validate, capture_output=True).returncode == 0
    path.write_text(first_definition("2099-01-01" if refresh_template else day), encoding="utf-8")
    commit_root(tmp_path, "docs")
    first = run_cli(tmp_path, *args)
    assert first.returncode == 0 and "[REVIEW]" not in first.stdout, first.stderr
    locked = core.read_lock(tmp_path)
    assert locked["definition"]["commit"] and locked["definition"]["prd_version"] == 1
    path.write_text(path.read_text(encoding="utf-8") + "\n改动\n", encoding="utf-8")
    commit_root(tmp_path, "docs", core.LOCK_NAME)
    again = run_cli(tmp_path, *args)
    assert again.returncode != 0 and "definition_source_replaced" in again.stderr, again.stderr
    assert core.read_lock(tmp_path) == locked


def test_cli_status_json(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    res = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path), "status", "--json"],
        capture_output=True, text=True,
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["solution"] == "demo"
    assert data["members"][0]["name"] == "web"


def run_cli(root: Path, *args: str,
            script: Path = SCRIPT) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args],
                          capture_output=True, text=True)


def tool_copy(tmp_path: Path, version: str = "0.3.0") -> Path:
    """复制一份工具包并写入指定版本号，返回其 CLI 路径。

    子进程里的 `_TOOL_PACKAGE_ROOT` 无法 monkeypatch，而开发树版本 <0.3.0 时新版 reader
    按版本门会硬拒 v2 清单；需要跑「0.3.x 读 v2」的子进程夹具只能换一份工具副本。
    """
    import shutil

    pkg = tmp_path / "toolpkg"
    shutil.copytree(PKG_ROOT / "_support", pkg / "_support",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (pkg / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, pkg / "scripts" / "atlas_solution.py")
    (pkg / "package.json").write_text(json.dumps({"version": version}),
                                      encoding="utf-8")
    return pkg / "scripts" / "atlas_solution.py"


def commit_root(root: Path, *paths: str) -> None:
    git(root, "add", *paths)
    git(root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "root")


def test_init_rejects_duplicate_member_names(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    with pytest.raises(core.SolutionError, match="重复"):
        core.init_solution(tmp_path, "demo",
                           [("web", "web", "frontend"), ("web", "api", "backend")],
                           install=False)


def test_init_rejects_yaml_injection_name(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    with pytest.raises(core.SolutionError, match="非法字符"):
        core.init_solution(tmp_path, "demo\nmode: unified",
                           [("web", "web", "frontend")], install=False)


def test_existing_assets_root_is_honored(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    (tmp_path / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       assets_root="product", install=False)
    assert (tmp_path / "docs" / "stack-profile.yaml").is_file()
    assert (tmp_path / "docs" / "facts" / "facts.md").is_file()
    assert not (tmp_path / "product" / "stack-profile.yaml").exists()


def test_check_pass_positive(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    member = make_repo(tmp_path / "web")
    (member / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    (tmp_path / ".atlas").mkdir()
    # 首次填写沿用开户首锁与当天日期。
    day = core.read_lock(tmp_path)["definition"]["prd_date"]
    (tmp_path / "product" / "facts" / "solution-facts.md").write_text(
        first_definition(day), encoding="utf-8")
    # 干净样本包含已初始化的父仓 E2E 骨架（RFC-20261108-02：未初始化是 WARN）。
    e2e_kernel.init(tmp_path)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    result = core.check_solution(tmp_path)
    # v2 清单的 `definition.commit` 尚未入库 ⇒ 只给 `definition_commit_pending` WARN。
    assert result["overall"] == "WARN", result["checks"]
    assert [c for c in result["checks"] if c["status"] == "FAIL"] == []
    assert any("definition_commit_pending" in c["detail"] for c in result["checks"])


def test_check_strict_fails_when_lock_untracked_or_stale(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    member = make_repo(tmp_path / "web")
    git(member, "remote", "add", "origin", "https://example.com/web.git")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    result = core.check_solution(tmp_path, strict=True)
    assert result["overall"] == "FAIL"
    assert any("未被父仓 Git 跟踪" in c["detail"] for c in result["checks"])

    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    assert core.check_solution(tmp_path, strict=True)["overall"] != "FAIL"

    lock_path = tmp_path / core.LOCK_NAME
    lock_path.write_text(lock_path.read_text(encoding="utf-8") + "\n",
                         encoding="utf-8")
    stale = core.check_solution(tmp_path, strict=True)
    assert stale["overall"] == "FAIL"
    assert any("与父仓 HEAD 不一致" in c["detail"] for c in stale["checks"])


def test_check_strict_fails_on_member_dirty(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    member = make_repo(tmp_path / "web")
    git(member, "remote", "add", "origin", "https://example.com/web.git")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    (member / "dirty.txt").write_text("dirty\n", encoding="utf-8")
    result = core.check_solution(tmp_path, strict=True)
    assert result["overall"] == "FAIL"
    assert any("未提交改动" in c["detail"] for c in result["checks"])


def test_check_strict_fails_without_member_url(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    result = core.check_solution(tmp_path, strict=True)
    assert result["overall"] == "FAIL"
    assert any("都没有 url" in c["detail"] for c in result["checks"])


def test_strict_allows_only_clean_detached_checkout_of_locked_head(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    member = make_repo(tmp_path / "web")
    git(member, "remote", "add", "origin", "https://example.com/web.git")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    git(member, "checkout", "--detach", "HEAD")
    assert core.check_solution(tmp_path, strict=True)["overall"] != "FAIL"
    git(member, "checkout", "-b", "another-branch")
    wrong = core.check_solution(tmp_path, strict=True)
    assert any("分支漂移" in c["detail"] and c["status"] == "FAIL" for c in wrong["checks"])
    git(member, "checkout", "--detach", "HEAD")
    git(member, "commit", "-qm", "advance", "--allow-empty")
    moved = core.check_solution(tmp_path, strict=True)
    assert any("HEAD 漂移" in c["detail"] and c["status"] == "FAIL" for c in moved["checks"])


def test_lock_rejects_detached_head(tmp_path: Path) -> None:
    member = make_repo(tmp_path / "web")
    git(member, "checkout", "--detach", "HEAD")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    with pytest.raises(core.SolutionError, match="detached HEAD"):
        core.write_lock(tmp_path, core.load_manifest(tmp_path))


def test_url_rejects_credentials_and_ext_scheme(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    with pytest.raises(core.SolutionError, match="内嵌凭据"):
        core.init_solution(
            tmp_path, "demo",
            [("web", "web", "frontend", "https://user:token@example.com/a.git")],
            install=False)
    with pytest.raises(core.SolutionError, match="白名单"):
        core.init_solution(
            tmp_path, "demo",
            [("web", "web", "frontend", "ext::sh")],
            install=False)


def test_contract_symlink_escape_is_missing(tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-secret.yaml"
    outside.write_text("secret\n", encoding="utf-8")
    make_repo(tmp_path / "api", {"openapi.yaml": "openapi: 3.0.0\n"})
    web = make_repo(tmp_path / "web", {"client.ts": "// inside\n"})
    (web / "client.ts").unlink()
    (web / "client.ts").symlink_to(outside)
    core.init_solution(
        tmp_path, "demo",
        [("api", "api", "backend"), ("web", "web", "frontend")],
        install=False,
        contracts=[{"id": "c1", "producer": "api", "producer_path": "openapi.yaml",
                    "consumer": "web", "consumer_path": "client.ts"}],
    )
    states = {c["id"]: c for c in core.contract_states(
        tmp_path, core.load_manifest(tmp_path))}
    assert states["c1"]["consumer_sha256"] == "missing"


def test_cli_check_strict_exit_code(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    member = make_repo(tmp_path / "web")
    git(member, "remote", "add", "origin", "https://example.com/web.git")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    res = run_cli(tmp_path, "--root", str(tmp_path), "check", "--strict")
    assert res.returncode == 1, res.stdout
    assert "FAIL" in res.stdout

    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    res = run_cli(tmp_path, "--root", str(tmp_path), "check", "--strict")
    assert res.returncode == 0, res.stdout


@pytest.mark.skipif(not (PKG_ROOT / "install.py").is_file(),
                    reason="副本态（.atlas/）无 install.py；安装器集成只在源包测试")
def test_init_with_install_uses_solution_profile(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=True)
    assert (tmp_path / ".atlas").is_dir()
    profile = (tmp_path / "product" / "stack-profile.yaml").read_text(encoding="utf-8")
    assert "name: web" in profile
    assert "<app 标识>" not in profile


def test_cli_input_errors_exit_2(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    bad_member = run_cli(tmp_path, "--root", str(tmp_path), "init",
                         "--name", "demo", "--member", "bad", "--no-install")
    assert bad_member.returncode == 2
    unified = run_cli(tmp_path, "--root", str(tmp_path), "init",
                      "--name", "demo", "--mode", "unified",
                      "--member", "web=web", "--no-install")
    assert unified.returncode == 2
    assert "Phase 2" in unified.stderr


def test_cli_root_equals_form(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    res = run_cli(tmp_path, f"--root={tmp_path}", "status", "--json")
    assert res.returncode == 0, res.stderr
    assert json.loads(res.stdout)["members"][0]["name"] == "web"


def test_corrupt_lock_is_unparsable_fail(tmp_path: Path) -> None:
    """§3.2 ⓪-0：当前锁字节坏 ⇒ `lock_unparsable` FAIL 短路（不再是 WARN）。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    (tmp_path / core.LOCK_NAME).write_text("[1]\n", encoding="utf-8")
    result = core.check_solution(tmp_path)
    assert result["overall"] == "FAIL"
    assert [e["code"] for e in result["errors"]] == ["lock_unparsable"]
    assert result["not_run"] == core.NOT_RUN_SEGMENTS
    assert any("锁解析" in c["check"] for c in result["checks"])


def test_adopt_does_not_modify_member(tmp_path: Path) -> None:
    member = make_repo(tmp_path / "web")
    (member / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    before = subprocess.run(["git", "-C", str(member), "status", "--porcelain",
                             "--untracked-files=all"],
                            capture_output=True, text=True, check=True).stdout
    core.adopt_solution(tmp_path, "demo", install=False)
    after = subprocess.run(["git", "-C", str(member), "status", "--porcelain",
                            "--untracked-files=all"],
                           capture_output=True, text=True, check=True).stdout
    assert before == after


def test_init_half_write_does_not_publish_manifest(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    (tmp_path / "product").mkdir()
    (tmp_path / "product" / "stack-profile.yaml").mkdir()
    with pytest.raises(OSError):
        core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                           install=False)
    assert not core.manifest_path(tmp_path).exists()
    (tmp_path / "product" / "stack-profile.yaml").rmdir()
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    assert core.manifest_path(tmp_path).is_file()


@pytest.mark.skipif(not (PKG_ROOT / "install.py").is_file(),
                    reason="副本态（.atlas/）无 install.py")
def test_init_repairs_incomplete_atlas(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    (tmp_path / ".atlas" / "shared").mkdir(parents=True)
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=True)
    assert (tmp_path / ".atlas" / "VERSION").is_file()
    assert (tmp_path / ".atlas" / "shared" / "solution.md").is_file()


def test_member_path_hash_rejected(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    with pytest.raises(core.SolutionError, match="非法字符"):
        core.init_solution(tmp_path, "demo", [("web", "#web", "frontend")],
                           install=False)


def test_corrupt_lock_structure_is_unparsable_fail(tmp_path: Path) -> None:
    """§3.2 ⓪-0：当前锁结构坏（`members` 非 list-of-dict）⇒ `lock_unparsable` FAIL。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    (tmp_path / core.LOCK_NAME).write_text(
        '{"schema_version": 1, "members": "web", "contracts": []}\n',
        encoding="utf-8")
    result = core.check_solution(tmp_path)
    assert result["overall"] == "FAIL"
    assert [e["code"] for e in result["errors"]] == ["lock_unparsable"]
    assert result["not_run"] == core.NOT_RUN_SEGMENTS


def test_missing_contract_file_warns(tmp_path: Path) -> None:
    make_repo(tmp_path / "api")
    make_repo(tmp_path / "web")
    core.init_solution(
        tmp_path, "demo",
        [("api", "api", "backend"), ("web", "web", "frontend")],
        install=False,
        contracts=[{"id": "c1", "producer": "api", "producer_path": "missing.yaml",
                    "consumer": "web", "consumer_path": "missing.ts"}],
    )
    result = core.check_solution(tmp_path)
    assert any("文件缺失" in c["detail"] for c in result["checks"])


def test_user_profile_is_preserved(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    (tmp_path / "product").mkdir()
    custom = "# my profile\nproduct: custom\n"
    (tmp_path / "product" / "stack-profile.yaml").write_text(custom, encoding="utf-8")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    assert (tmp_path / "product" / "stack-profile.yaml").read_text(
        encoding="utf-8") == custom


def test_manifest_rejects_contracts_bogus(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    (tmp_path / core.MANIFEST_NAME).write_text(
        "version: 1\nsolution: demo\nmode: federated\ncontracts: bogus\nmembers:\n"
        "  - name: web\n    path: web\n    assets: member\n",
        encoding="utf-8",
    )
    with pytest.raises(core.SolutionError, match="contracts"):
        core.load_manifest(tmp_path)


# ---------------------------------------------------------------- #50 悬空 AC 门禁（批次 1）

def load_task_core():
    path = PKG_ROOT / "_support" / "solution_task.py"
    spec = importlib.util.spec_from_file_location("_atlas_solution_task_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


task_core = load_task_core()

PRD_AC = (
    "---\ndomain: solution\nprd_schema: 2\ndate: 2026-12-07\n---\n\n"
    "# solution\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
    "| AC-DEMO-001 | Given / When / Then | DEMO-R-001 |\n"
    "\n#### §五-b 字段契约 AC\n\n| 契约AC | 字段 | 类型 | 必填 | 异常码 | 关联AC |\n"
    "|---|---|---|---|---|---|\n| AC-CONTRACT-001 | id | string | 是 | 400 | AC-DEMO-001 |\n"
)

def first_definition(day: str) -> str:
    return PRD_AC.replace("date: 2026-12-07", f"domain_code: SOLUTION\ndate: {day}")


AC_REQ = {"id": "REQ-001", "acs": ["AC-DEMO-001"], "member": "web",
          "task_slug": "req-001", "requirement_root": "product/requirements/req-001",
          "cross_repo_e2e": "none"}


def make_ac_solution(tmp_path: Path, acs=("AC-DEMO-001",), prd: str | None = PRD_AC) -> dict:
    """最小合法夹具：单成员、清单合法、E2E 选择器已显式 none。

    坏输入只会被 #50 的 AC 判据接住，不会先被锁 / URL / 选择器拦下。
    """
    make_repo(tmp_path / "web")
    core.init_solution(
        tmp_path, "demo", [("web", "web", "frontend")], install=False,
        requirements=[dict(AC_REQ, acs=list(acs))],
    )
    prd_path = tmp_path / "product" / "facts" / "solution-facts.md"
    if prd is None:
        prd_path.unlink()
    else:
        prd_path.write_text(prd, encoding="utf-8")
    data = core.load_manifest(tmp_path)
    seed_requirement_roots(tmp_path, data)
    return core.load_manifest(tmp_path)


def ac_fails(report: dict) -> list[dict]:
    return [c for c in report["checks"]
            if c["check"] == "跨仓任务" and c["status"] == "FAIL"]


def test_a_dangling_ac_fails_by_default_and_exit_1(tmp_path: Path) -> None:
    make_ac_solution(tmp_path, acs=("AC-DEMO-001", "AC-DEMO-999"))
    report = core.check_solution(tmp_path)
    assert report["overall"] == "FAIL"
    fails = ac_fails(report)
    assert any("AC-DEMO-999" in c["detail"] and "AC 定义行缺失" in c["detail"]
               for c in fails)
    assert not any("AC 定义源不可用" in c["detail"] for c in fails)
    res = run_cli(tmp_path, "--root", str(tmp_path), "check")
    assert res.returncode == 1, res.stdout + res.stderr


def test_b_missing_prd_is_source_unavailable_not_dangling(tmp_path: Path) -> None:
    make_ac_solution(tmp_path, prd=None)
    report = core.check_solution(tmp_path)
    assert report["overall"] == "FAIL"
    detail = "\n".join(c["detail"] for c in ac_fails(report))
    assert "AC 定义源不可用" in detail
    assert "AC 定义行缺失" not in detail
    assert "product/facts/solution-facts.md" in detail


def test_c_assets_root_mismatch_is_source_unavailable(tmp_path: Path) -> None:
    make_ac_solution(tmp_path)
    (tmp_path / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")
    # v2 的 definition.path 是 AC 定义源；资产根改成 docs 后同步改写路径，
    # 让「PRD 不在新资产根下」成为 source unavailable 的直接原因。
    manifest = tmp_path / core.MANIFEST_NAME
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace(
            "path: product/facts/solution-facts.md",
            "path: docs/prd/solution-prd.md"),
        encoding="utf-8")
    report = core.check_solution(tmp_path)
    assert report["overall"] == "FAIL"
    detail = "\n".join(c["detail"] for c in ac_fails(report))
    assert "AC 定义源不可用" in detail
    assert "AC 定义行缺失" not in detail
    assert "docs/prd/solution-prd.md" in detail


def test_d_zero_ac_definitions_is_source_unavailable(tmp_path: Path) -> None:
    make_ac_solution(
        tmp_path,
        prd="---\nprd_schema: 2\n---\n\n# solution\n\n| AC ID | 场景 | 回指规则 |\n|---|---|---|\n")
    report = core.check_solution(tmp_path)
    assert report["overall"] == "FAIL"
    detail = "\n".join(c["detail"] for c in ac_fails(report))
    assert "AC 定义源不可用" in detail
    assert "AC 定义行缺失" not in detail


def test_k_check_and_task_status_share_one_guard(tmp_path: Path) -> None:
    data = make_ac_solution(tmp_path, prd=None)
    report = core.check_solution(tmp_path)
    status = task_core.task_status(tmp_path, data)
    assert any("AC 定义源不可用" in c["detail"] for c in ac_fails(report))
    assert any("AC 定义源不可用" in w for w in status["warnings"])
    assert not any("AC 定义行缺失" in w for w in status["warnings"])


def test_r1_backticked_and_padded_ac_rows_pass(tmp_path: Path) -> None:
    prd = ("---\nprd_schema: 2\n---\n\n# solution\n\n"
           "| AC ID | 场景 | 回指规则 |\n|---|---|---|\n"
           "|  `AC-DEMO-001`  | Given | DEMO-R-001 |\n"
           "\n#### §五-b 字段契约 AC\n\n| 契约AC | 字段 | 类型 | 必填 | 异常码 | 关联AC |\n"
           "|---|---|---|---|---|---|\n| AC-CONTRACT-001 | id | string | 是 | 400 | AC-DEMO-001 |\n")
    make_ac_solution(tmp_path, prd=prd)
    report = core.check_solution(tmp_path)
    assert not ac_fails(report)
    assert run_cli(tmp_path, "--root", str(tmp_path), "check").returncode == 0


def seed_member_task(member: Path, requirement: str = "REQ-001") -> None:
    """造一张与清单对齐的成员任务卡，让 R2 的 PASS 不被既有 task_missing WARN 拉低。"""
    task = member / ".atlas" / "tasks" / "11-11-req-001"
    task.mkdir(parents=True)
    (task / "task.json").write_text(json.dumps({"meta": {
        "solution": "demo", "requirement": requirement, "member": member.name,
    }}), encoding="utf-8")
    (task / "solution.md").write_text("# 跨仓任务指针\n", encoding="utf-8")
    for kind in ("implement", "check"):
        (task / f"{kind}.jsonl").write_text(
            json.dumps({"file": f"{task.name}/solution.md", "reason": "指针"}) + "\n",
            encoding="utf-8")


def test_r2_defined_acs_pass_default_and_strict(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    member = make_repo(tmp_path / "web")
    (member / "atlas.config.yaml").write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    seed_member_task(member)
    git(member, "add", "-A")
    git(member, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "cfg")
    core.init_solution(
        tmp_path, "demo",
        [("web", "web", "frontend", "https://example.com/web.git")],
        install=False, requirements=[AC_REQ],
    )
    seed_requirement_roots(tmp_path, core.load_manifest(tmp_path))
    git(member, "add", "-A")
    git(member, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "roots")
    (tmp_path / ".atlas").mkdir()
    # 首次填写沿用开户首锁与当天日期。
    day = core.read_lock(tmp_path)["definition"]["prd_date"]
    (tmp_path / "product" / "facts" / "solution-facts.md").write_text(
        first_definition(day), encoding="utf-8")
    e2e_kernel.init(tmp_path)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    commit_root(tmp_path, core.MANIFEST_NAME, core.LOCK_NAME)
    # v2 清单的 `definition.commit` 尚未入库 ⇒ 只是 `definition_commit_pending` WARN；
    # strict 的门是「无 FAIL」。
    plain = core.check_solution(tmp_path)
    assert plain["overall"] == "WARN", plain["checks"]
    strict = core.check_solution(tmp_path, strict=True)
    assert strict["overall"] == "WARN", strict["checks"]
    assert [c for c in strict["checks"] if c["status"] == "FAIL"] == []
    assert run_cli(tmp_path, "--root", str(tmp_path), "check", "--strict").returncode == 0


def test_r3_missing_task_stays_warn(tmp_path: Path) -> None:
    make_ac_solution(tmp_path)
    report = core.check_solution(tmp_path)
    assert not ac_fails(report)
    assert report["overall"] != "FAIL"
    assert any(c["check"] == "跨仓任务" and c["status"] == "WARN"
               and "成员任务缺失" in c["detail"] for c in report["checks"])


def test_r4_skeleton_without_requirements_does_not_trigger(tmp_path: Path) -> None:
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")],
                       install=False)
    report = core.check_solution(tmp_path)
    assert not ac_fails(report)
    assert any(c["check"] == "solution-facts.md" and c["status"] == "WARN"
               for c in report["checks"])


def test_r5_task_status_warnings_stay_string_list(tmp_path: Path) -> None:
    data = make_ac_solution(tmp_path, acs=("AC-DEMO-001", "AC-DEMO-999"))
    status = task_core.task_status(tmp_path, data)
    assert all(isinstance(w, str) for w in status["warnings"])
    assert len([w for w in status["warnings"] if "AC-DEMO-999" in w]) == 1
    assert len([w for w in status["warnings"] if "AC-DEMO-001" in w]) == 0


def test_r6_same_finding_appears_once_per_ac(tmp_path: Path) -> None:
    data = make_ac_solution(
        tmp_path, acs=("AC-DEMO-001", "AC-DEMO-998", "AC-DEMO-999"))
    report = core.check_solution(tmp_path)
    for ac in ("AC-DEMO-998", "AC-DEMO-999"):
        rows = [c for c in report["checks"] if "AC 定义行缺失" in c["detail"]
                and ac in c["detail"]]
        assert len(rows) == 1, rows
        assert rows[0]["status"] == "FAIL"
    assert not [c for c in report["checks"]
                if c["status"] == "WARN" and "AC 定义行缺失" in c["detail"]]
    warnings = [w for w in task_core.task_status(tmp_path, data)["warnings"]
                if "AC 定义行缺失" in w]
    assert len(warnings) == 2


# ---------------------------------------------------------------- #50 --fix-acs（批次 2）

def build_raw_solution(tmp_path: Path, req_text: str, members=("web",),
                       prd: str | None = PRD_AC) -> Path:
    for name in members:
        make_repo(tmp_path / name)
    text = (
        "version: 2\nsolution: demo\nmode: federated\n"
        "definition:\n  domain: solution\n  path: product/facts/solution-facts.md\n"
        "acceptance_cutover: 2027-03-31\nmin_atlas: 0.4.0\nmembers:\n"
        + "".join(f"  - name: {n}\n    path: {n}\n    assets: member\n    kind: frontend\n"
                  for n in members)
        + "contracts: []\nrequirements:\n" + req_text
    )
    manifest = tmp_path / core.MANIFEST_NAME
    manifest.write_text(text, encoding="utf-8", newline="\n")
    prd_path = tmp_path / "product" / "facts" / "solution-facts.md"
    prd_path.parent.mkdir(parents=True, exist_ok=True)
    if prd is None:
        prd_path.unlink(missing_ok=True)
    else:
        prd_path.write_text(prd, encoding="utf-8")
    try:
        raw = core.parse_manifest_text(text)
    except core.SolutionError:
        raw = {}
    if raw:
        seed_requirement_roots(tmp_path, raw)
    return manifest


REQ_RAW = (
    "  - id: REQ-001\n"
    "    requirement_root: product/requirements/req-001   # 自定义键序\n"
    "    acs: AC-DEMO-001,AC-DEMO-999  # 说明\n"
    "    member: web\n"
    "    task_slug: req-001\n"
    "    cross_repo_e2e: none\n"
)


def check_cli(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run_cli(tmp_path, "--root", str(tmp_path), "check", *args)


def test_b1_same_requirement_id_across_members_keeps_both_findings(tmp_path: Path) -> None:
    """B1 + 去重真钉：去重键必须含 `member`，`task_findings` 也必须按 `(id, member)` 分组。

    同一 id 分属 web / api（无 E2E 选择器），两行引用同一个未定义 AC。正确实现下
    `check_solution` 与 `task_status` **都恰出 2 条**（web、api 各一条）：
    * 键退回 `(code, requirement, ac)` ⇒ api 那条被 check_solution 吞掉，只剩 1 条；
    * `task_findings` 退回按 requirement 聚合（每行拉该 id 全量 finding）⇒ 2 条变 4 条。
    两者都与这里的 `== 2` 不符，故本条同时是「去重消失即红」的夹具。
    """
    req = (
        "  - id: REQ-001\n"
        "    acs: AC-DEMO-001,AC-DEMO-999\n"
        "    member: web\n"
        "    task_slug: req-001\n"
        "    requirement_root: product/requirements/req-001\n"
        "  - id: REQ-001\n"
        "    acs: AC-DEMO-001,AC-DEMO-999\n"
        "    member: api\n"
        "    task_slug: req-001-api\n"
        "    requirement_root: product/requirements/req-001-api\n"
    )
    build_raw_solution(tmp_path, req, members=("web", "api"))
    report = core.check_solution(tmp_path)
    rows = [c for c in report["checks"] if "AC 定义行缺失" in c["detail"]
            and "AC-DEMO-999" in c["detail"]]
    assert len(rows) == 2, rows
    assert all(r["status"] == "FAIL" for r in rows)
    assert any("REQ-001/web" in r["detail"] for r in rows)
    assert any("REQ-001/api" in r["detail"] for r in rows)
    warnings = [w for w in task_core.task_status(
        tmp_path, core.load_manifest(tmp_path))["warnings"]
        if "AC 定义行缺失" in w and "AC-DEMO-999" in w]
    assert len(warnings) == 2, warnings  # 不得靠 set/前缀把重复掩盖掉
    assert any("REQ-001/web" in w for w in warnings)
    assert any("REQ-001/api" in w for w in warnings)


def test_e1a_duplicate_acs_key_refuses_without_writing(tmp_path: Path) -> None:
    req = (
        "  - id: REQ-001\n"
        "    acs: AC-DEMO-001,AC-DEMO-999\n"
        "    acs: AC-DEMO-001,AC-DEMO-999\n"
        "    member: web\n"
        "    task_slug: req-001\n"
        "    requirement_root: product/requirements/req-001\n"
        "    cross_repo_e2e: none\n"
    )
    manifest = build_raw_solution(tmp_path, req)
    before = manifest.read_bytes()
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 1, res.stdout + res.stderr
    assert "无法唯一定位" in (res.stdout + res.stderr)
    assert manifest.read_bytes() == before


def test_e1b_same_id_on_two_members_refuses_without_writing(tmp_path: Path) -> None:
    req = (
        "  - id: REQ-001\n"
        "    acs: AC-DEMO-001,AC-DEMO-999\n"
        "    member: web\n"
        "    task_slug: req-001\n"
        "    requirement_root: product/requirements/req-001\n"
        "    cross_repo_e2e: none\n"
        "  - id: REQ-001\n"
        "    acs: AC-DEMO-001,AC-DEMO-999\n"
        "    member: api\n"
        "    task_slug: req-001-api\n"
        "    requirement_root: product/requirements/req-001-api\n"
    )
    manifest = build_raw_solution(tmp_path, req, members=("web", "api"))
    before = manifest.read_bytes()
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 1, res.stdout + res.stderr
    assert "无法唯一定位" in (res.stdout + res.stderr)
    assert manifest.read_bytes() == before


def test_f_fix_acs_preserves_other_bytes_and_comment(tmp_path: Path) -> None:
    manifest = build_raw_solution(tmp_path, REQ_RAW)
    before = manifest.read_bytes()
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 0, res.stdout + res.stderr
    after = manifest.read_bytes()
    old_lines = before.splitlines()
    new_lines = after.splitlines()
    changed = [i for i, (a, b) in enumerate(zip(old_lines, new_lines)) if a != b]
    assert len(changed) == 1, changed
    assert "    acs: AC-DEMO-001  # 说明".encode() == new_lines[changed[0]]
    assert after.endswith(b"\n")
    assert "# 说明".encode() in after  # 行尾注释保留
    assert b"AC-DEMO-999" not in after
    # 自定义键序不被重排：scope 仍在 acs 前
    assert after.index(b"requirement_root:") < after.index(b"acs:")


def test_f2_fix_acs_preserves_crlf_line_endings(tmp_path: Path) -> None:
    """F 的 CRLF 变体：行尾保字节必须连 `\\r\\n` 一起保留，不得混入裸 LF。"""
    manifest = build_raw_solution(tmp_path, REQ_RAW)
    manifest.write_bytes(manifest.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    before = manifest.read_bytes()
    crlf_before = before.count(b"\r\n")
    assert crlf_before > 0
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 0, res.stdout + res.stderr
    after = manifest.read_bytes()
    assert after.count(b"\r\n") == crlf_before
    assert b"\n" not in after.replace(b"\r\n", b"")  # 无裸 LF
    old_lines = before.split(b"\r\n")
    new_lines = after.split(b"\r\n")
    changed = [i for i, (a, b) in enumerate(zip(old_lines, new_lines)) if a != b]
    assert len(changed) == 1, changed
    assert new_lines[changed[0]] == "    acs: AC-DEMO-001  # 说明".encode()
    assert b"AC-DEMO-999" not in after


def test_h_ideographic_comma_separator(tmp_path: Path) -> None:
    req = REQ_RAW.replace("AC-DEMO-001,AC-DEMO-999", "AC-DEMO-001、AC-DEMO-999")
    manifest = build_raw_solution(tmp_path, req)
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 0, res.stdout + res.stderr
    text = manifest.read_text(encoding="utf-8")
    assert "acs: AC-DEMO-001  # 说明" in text
    assert "AC-DEMO-999" not in text


def test_h2_fullwidth_comma_separator(tmp_path: Path) -> None:
    req = REQ_RAW.replace("AC-DEMO-001,AC-DEMO-999", "AC-DEMO-001，AC-DEMO-999")
    manifest = build_raw_solution(tmp_path, req)
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 0, res.stdout + res.stderr
    text = manifest.read_text(encoding="utf-8")
    assert "acs: AC-DEMO-001  # 说明" in text
    assert "AC-DEMO-999" not in text


def test_i_last_token_refuses_and_keeps_bytes(tmp_path: Path) -> None:
    req = (
        "  - id: REQ-001\n"
        "    acs: AC-DEMO-999  # 说明\n"
        "    member: web\n"
        "    task_slug: req-001\n"
        "    requirement_root: product/requirements/req-001\n"
        "    cross_repo_e2e: none\n"
    )
    manifest = build_raw_solution(tmp_path, req)
    before = manifest.read_bytes()
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 1, res.stdout + res.stderr
    assert "拒绝清空" in (res.stdout + res.stderr)
    assert "手工删除整条 requirement" in (res.stdout + res.stderr)
    assert manifest.read_bytes() == before


def test_j_write_success_but_gate_still_red_exits_1(tmp_path: Path) -> None:
    """J：写成功 ≠ 门变绿，退出码只由重跑结果决定（M7 的咬点）。

    夹具与旧版的区别：REQ-002 带一个**同样无定义**的 AC（`AC-DEMO-777`）并显式
    `cross_repo_e2e: none` —— 旧版缺该键时 exit 1 来自 E2E「二选一」报错，与 AC 无关。
    现在两条需求的悬空 AC 在同一轮被移除（stdout 留 `[REMOVED] REQ-002/AC-DEMO-777`），
    写成功成立；`--strict` 下重跑仍因基线（根非 git / 缺契约锁）FAIL ⇒ exit 1。
    注：`fix_acs` 一次性移除全部悬空 AC，结构上不存在「写成功但仍有悬空 AC 残留」，
    故 J 只能钉「写成功 + 重跑定退出码」这一层。
    """
    req = REQ_RAW + (
        "  - id: REQ-002\n"
        "    acs: AC-DEMO-001,AC-DEMO-777\n"
        "    member: web\n"
        "    task_slug: req-002\n"
        "    requirement_root: product/requirements/req-002\n"
        "    cross_repo_e2e: none\n"
    )
    manifest = build_raw_solution(tmp_path, req)
    res = check_cli(tmp_path, "--fix-acs", "--apply", "--strict")
    assert res.returncode == 1, res.stdout + res.stderr
    assert "AC-DEMO-777" in res.stdout
    assert "[REMOVED] REQ-002/AC-DEMO-777" in res.stdout
    text = manifest.read_text(encoding="utf-8")
    assert "AC-DEMO-999" not in text
    assert "AC-DEMO-777" not in text
    # 退出码不是 E2E 选择器构造错误带来的：两条需求都显式 N/A 且 PASS
    assert "父仓 E2E 选择器: REQ-002: N/A" in res.stdout
    assert "二选一" not in res.stdout + res.stderr


def test_r7_flow_and_block_lists_exit_2(tmp_path: Path) -> None:
    flow = REQ_RAW.replace("AC-DEMO-001,AC-DEMO-999",
                           "[AC-DEMO-001, AC-DEMO-999]")
    build_raw_solution(tmp_path, flow)
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 2, res.stdout + res.stderr

    other = tmp_path / "block"
    build_raw_solution(other, (
        "  - id: REQ-001\n"
        "    acs:\n"
        "      - AC-DEMO-001\n"
        "      - AC-DEMO-999\n"
        "    member: web\n"
        "    task_slug: req-001\n"
        "    requirement_root: product/requirements/req-001\n"
    ))
    res = check_cli(other, "--fix-acs", "--apply")
    assert res.returncode == 2, res.stdout + res.stderr


def test_fix_acs_dry_run_writes_nothing(tmp_path: Path) -> None:
    manifest = build_raw_solution(tmp_path, REQ_RAW)
    before = manifest.read_bytes()
    res = check_cli(tmp_path, "--fix-acs")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "[DRY-RUN] REQ-001/AC-DEMO-999 @ line" in res.stdout
    assert manifest.read_bytes() == before


def test_fix_acs_source_unavailable_refuses(tmp_path: Path) -> None:
    manifest = build_raw_solution(tmp_path, REQ_RAW, prd=None)
    before = manifest.read_bytes()
    res = check_cli(tmp_path, "--fix-acs", "--apply")
    assert res.returncode == 1, res.stdout + res.stderr
    assert "AC 定义源不可用" in (res.stdout + res.stderr)
    assert manifest.read_bytes() == before


# ---------------------------------------------------------------- #50 宽限与版本门（批次 3）

def load_cli_module():
    path = PKG_ROOT / "scripts" / "atlas_solution.py"
    spec = importlib.util.spec_from_file_location("_atlas_solution_cli_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cli = load_cli_module()


def check_option_strings(version: str) -> set[str]:
    parser = cli.build_parser(version)
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return {opt for a in action.choices["check"]._actions
                    for opt in a.option_strings}
    raise AssertionError("check 子命令不存在")


def test_g_grace_only_covers_class_a(tmp_path: Path) -> None:
    """宽限旗标已移除：传旗标被 argparse 拒绝，A 类悬空 AC 默认即 FAIL（无「只 WARN」出口）。
    """
    a = tmp_path / "a"
    make_ac_solution(a, acs=("AC-DEMO-001", "AC-DEMO-999"))
    res = run_cli(a, "--root", str(a), "check", "--allow-dangling-acs")
    assert res.returncode == 2, res.stdout + res.stderr
    assert "unrecognized arguments: --allow-dangling-acs" in res.stderr
    # 去掉旗标后，A 类悬空 AC 仍是 FAIL。
    res = run_cli(a, "--root", str(a), "check")
    assert res.returncode == 1, res.stdout + res.stderr
    assert "AC-DEMO-999" in res.stdout and "AC 定义行缺失" in res.stdout


def test_semver_lt_kernel_single_source() -> None:
    """2A 钉（M6b）：内核版本比较器对同一组输入必须同结论（含空串 / 非版本串 / 前缀 v / 预发布）。

    统一实现 = `_support/semver.lt`，不可解析 ⇒ False（fail-closed）。

    变异钉 **M6b**（门册 solution 行「M1–M10 + M6b 舱内变异钉」，`RFC-20261111-01` §2.4）：
    比较器退回字符串比较 ⇒ 预发布有序断言（`0.4.0-beta.2 < 0.4.0-beta.10` 必须 True）红。
    """
    core = cli._load_solution()
    cases = [
        # (raw, 内核 bound, 期望)
        ("0.3.0", (0, 4, 0), True),
        ("0.3.9", (0, 4, 0), True),
        ("v0.3.9", (0, 4, 0), True),
        ("0.4.0-beta.1", (0, 4, 0), True),
        ("0.4.0-rc.1", (0, 4, 0), True),
        ("0.4.0", (0, 4, 0), False),
        ("0.4.0+build.5", (0, 4, 0), False),
        ("0.4.1", (0, 4, 0), False),
        ("", (0, 4, 0), False),
        ("0.4", (0, 4, 0), False),
        ("not-a-version", (0, 4, 0), False),
        ("2026-11-17-abc1234", (0, 4, 0), False),  # 装配摘要形态
    ]
    for raw, kernel_bound, expected in cases:
        assert core.semver_lt(raw, kernel_bound) is expected, f"内核路径: {raw!r}"
    # 预发布排序只有单源实现能表达（数字段按数值比较），钉 `_support/semver.lt` 本体
    spec = importlib.util.spec_from_file_location("_semver_pin",
                                                  PKG_ROOT / "_support" / "semver.py")
    semver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(semver)
    assert semver.lt("0.4.0-beta.2", "0.4.0-beta.10") is True
    assert semver.lt("0.4.0-beta.10", "0.4.0-beta.2") is False
    assert semver.lt("0.4.0-beta.2", "0.4.0-beta.2") is False
    assert semver.lt("0.4.0", "0.4.0-beta.10") is False


# ---------------------------------------------------------------- B-0（RFC-20261111-03）

V2_MANIFEST = """\
version: 2
solution: demo
mode: federated
definition:
  domain: solution
  path: product/facts/solution-facts.md
acceptance_cutover: 2027-03-31
min_atlas: 0.4.0

members:
  - name: web
    path: web
    assets: member
    kind: frontend
"""


def write_v1_manifest(root: Path, members=("web",), *, name: str = "demo") -> Path:
    """显式 v1 清单夹具（不依赖 init 产生 v1）：migrate 用例共用。"""
    text = (
        "version: 1\n"
        f"solution: {name}\n"
        "mode: federated\n"
        "members:\n"
        + "".join(f"  - name: {m}\n    path: {m}\n    assets: member\n"
                  "    kind: frontend\n" for m in members)
        + "contracts: []\n"
    )
    path = root / core.MANIFEST_NAME
    path.write_text(text, encoding="utf-8")
    return path


def test_b0_v2_manifest_roundtrip_keeps_definition_and_scalars(
        tmp_path: Path, monkeypatch) -> None:
    """D-32：v2 新键进结构，不落 unknown；load_manifest 版本为 2（0.3.x 读者）。"""
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    data = core.parse_manifest_text(V2_MANIFEST)
    assert data["unknown"] == []
    assert data["definition"] == {"domain": "solution",
                                  "path": "product/facts/solution-facts.md"}
    assert data["acceptance_cutover"] == "2027-03-31"
    assert data["min_atlas"] == "0.4.0"

    (tmp_path / "web").mkdir()
    (tmp_path / core.MANIFEST_NAME).write_text(V2_MANIFEST, encoding="utf-8")
    loaded = core.load_manifest(tmp_path)
    assert loaded["version"] == 2
    assert loaded["definition"]["path"] == "product/facts/solution-facts.md"


def test_b0_definition_null_normalizes_to_none_not_unknown() -> None:
    """D-33：`definition: null` 经 `_scalar` ⇒ None，不进 unknown。"""
    data = core.parse_manifest_text(
        "version: 2\nsolution: demo\nmode: federated\ndefinition: null\nmembers: []\n")
    assert data["definition"] is None
    assert data["unknown"] == []


def test_b0_unknown_manifest_keys_raise_instead_of_silently_dropped() -> None:
    """D-32 反面包：未知顶层键 / 未知 definition 子键都不许静默丢弃。"""
    with pytest.raises(core.SolutionError, match="manifest_field_unknown"):
        core.parse_manifest_text(
            "version: 2\nsolution: demo\nmode: federated\nbogus: 1\nmembers: []\n")
    with pytest.raises(core.SolutionError, match="definition_field_unknown"):
        core.parse_manifest_text(
            "version: 2\nsolution: demo\nmode: federated\n"
            "definition:\n  domain: demo\n  bogus: x\n")


def test_b0_version_gate_accepts_1_and_2_on_03x_rejects_others(
        tmp_path: Path, monkeypatch) -> None:
    """§5.3：0.3.x（B-0 发布带）同时接受 v1 / v2；其他值 `manifest_schema_unsupported`。"""
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    (tmp_path / "web").mkdir()
    for version in (1, 2):
        cutover = "acceptance_cutover: 2027-03-31\n" if version == 2 else ""
        (tmp_path / core.MANIFEST_NAME).write_text(
            f"version: {version}\nsolution: demo\nmode: federated\n{cutover}members:\n"
            "  - name: web\n    path: web\n    assets: member\n",
            encoding="utf-8")
        assert core.load_manifest(tmp_path)["version"] == version
    (tmp_path / core.MANIFEST_NAME).write_text(
        "version: 3\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    with pytest.raises(core.SolutionError, match="manifest_schema_unsupported"):
        core.load_manifest(tmp_path)
    # 0 与缺失同样不在 {1,2} 内：缺失 ⇒ 空值 ⇒ 报错，不算合法清单
    (tmp_path / core.MANIFEST_NAME).write_text(
        "version: 0\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    with pytest.raises(core.SolutionError, match="manifest_schema_unsupported"):
        core.load_manifest(tmp_path)
    (tmp_path / core.MANIFEST_NAME).write_text(
        "solution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    with pytest.raises(core.SolutionError, match="manifest_schema_unsupported"):
        core.load_manifest(tmp_path)


def test_b0_migrate_fills_missing_only_and_is_idempotent(tmp_path: Path) -> None:
    """V-15 / B-0 migrate：只补缺；二次执行零 diff。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    path = write_v1_manifest(tmp_path)
    before = path.read_text(encoding="utf-8")
    assert "version: 1" in before
    assert "definition:" not in before

    result = core.migrate_manifest(tmp_path)
    assert result["from"] == 1 and result["to"] == 2
    assert result["added"] == ["definition", "acceptance_cutover", "min_atlas"]
    after = path.read_text(encoding="utf-8")
    assert re.search(r"^version: 2$", after, re.M)
    assert "domain: solution" in after
    assert "path: product/facts/solution-facts.md" in after
    assert "acceptance_cutover: 2027-03-31" in after
    assert "min_atlas: 0.4.0" in after
    # 已有行逐行保留：members 段与注释都不动
    assert "  - name: web" in after and "    kind: frontend" in after

    again = core.migrate_manifest(tmp_path)
    assert again["changed"] is False and again["added"] == []
    assert path.read_text(encoding="utf-8") == after


def test_b0_migrate_never_overwrites_existing_values(tmp_path: Path) -> None:
    """§5.2.7：只补缺，不改已有（含已填的 acceptance_cutover / definition）。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    path = write_v1_manifest(tmp_path)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "mode: federated\n",
            "mode: federated\nacceptance_cutover: 2099-01-01\n"
            "definition:\n  domain: custom\n  path: product/facts/solution-facts.md\n"),
        encoding="utf-8")
    result = core.migrate_manifest(tmp_path)
    assert result["added"] == ["min_atlas"]
    text = path.read_text(encoding="utf-8")
    assert "acceptance_cutover: 2099-01-01" in text
    assert "domain: custom" in text
    assert "min_atlas: 0.4.0" in text


def test_b0_migrate_heals_v2_without_definition(
        tmp_path: Path, monkeypatch) -> None:
    """V-15：v2 清单缺 definition 时 migrate 自愈，且不动已有标量。"""
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    (tmp_path / "web").mkdir()
    (tmp_path / core.MANIFEST_NAME).write_text(
        "version: 2\nsolution: demo\nmode: federated\n"
        "acceptance_cutover: 2027-03-31\nmin_atlas: 0.4.0\n"
        "members:\n  - name: web\n    path: web\n    assets: member\n",
        encoding="utf-8")
    (tmp_path / "product" / "facts").mkdir(parents=True)
    (tmp_path / "product" / "facts" / "solution-facts.md").write_text(
        "---\ndomain: solution\n---\n\n# solution\n", encoding="utf-8")
    result = core.migrate_manifest(tmp_path)
    assert result["added"] == ["definition", "prd_version", "prd_schema"]
    assert result["changed"] is True
    loaded = core.load_manifest(tmp_path)
    assert loaded["version"] == 2 and loaded["definition"]["domain"] == "solution"


def test_b0_migrate_accepts_single_non_default_prd(tmp_path: Path) -> None:
    """B 批 §4.1：单一非默认 `-facts.md` 自动探测通过（B-0 的 V-12 拒绝已放宽）。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    write_v1_manifest(tmp_path)
    prd_dir = tmp_path / "product" / "facts"
    (prd_dir / "solution-facts.md").rename(prd_dir / "demo-facts.md")
    result = core.migrate_manifest(tmp_path)
    assert "definition" in result["added"]
    (tmp_path / ".atlas").mkdir(exist_ok=True)
    (tmp_path / ".atlas" / "VERSION").write_text("0.3.0\n", encoding="utf-8")
    assert core.load_manifest(tmp_path)["definition"]["path"] == "product/facts/demo-facts.md"


def test_b0_migrate_rejects_missing_definition_path(tmp_path: Path) -> None:
    """评审重要 6：`--definition-path` 指向不存在的文件 ⇒ 拒绝，不写悬空 `definition`。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    write_v1_manifest(tmp_path)
    (tmp_path / "product" / "facts" / "solution-facts.md").unlink()
    path = tmp_path / core.MANIFEST_NAME
    before = path.read_bytes()
    with pytest.raises(core.SolutionError, match="不存在"):
        core.migrate_manifest(tmp_path, definition_path="product/facts/solution-facts.md")
    assert path.read_bytes() == before
    assert "definition:" not in path.read_text(encoding="utf-8")


def test_b0_migrate_replaces_definition_null_in_place(
        tmp_path: Path, monkeypatch) -> None:
    """评审重要 7：`definition: null` 被 `migrate --to 2` 原地替换，不追加第二块。"""
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    path = tmp_path / core.MANIFEST_NAME
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "mode: federated\n", "mode: federated\ndefinition: null\n", 1),
        encoding="utf-8")
    result = core.migrate_manifest(tmp_path)
    assert result["added"][0] == "definition"
    text = path.read_text(encoding="utf-8")
    assert "definition: null" not in text
    assert text.count("definition:") == 1
    loaded = core.load_manifest(tmp_path)
    assert loaded["version"] == 2
    assert loaded["definition"] == {"domain": "solution",
                                    "path": "product/facts/solution-facts.md"}


def test_b0_migrate_keeps_version_inline_comment(tmp_path: Path) -> None:
    """评审次要 9：`version:` 的行尾注释在迁移时保留。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    path = write_v1_manifest(tmp_path)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "version: 1\n", "version: 1  # B-0 迁移前\n", 1),
        encoding="utf-8")
    core.migrate_manifest(tmp_path)
    assert re.search(r"^version: 2  # B-0 迁移前$",
                     path.read_text(encoding="utf-8"), re.M)


def test_b0_migrate_lists_candidates_when_multiple_prd(tmp_path: Path) -> None:
    """§5.2.7：多份 `*-facts.md` 且无 `--definition-path` ⇒ 拒绝并列出候选。"""
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    write_v1_manifest(tmp_path)
    prd_dir = tmp_path / "product" / "facts"
    (prd_dir / "other-facts.md").write_text("---\ndomain: other\n---\n", encoding="utf-8")
    path = tmp_path / core.MANIFEST_NAME
    before = path.read_bytes()
    with pytest.raises(core.SolutionError, match="多个域级产品事实") as exc:
        core.migrate_manifest(tmp_path)
    assert "other-facts.md" in str(exc.value) and "solution-facts.md" in str(exc.value)
    assert path.read_bytes() == before


def test_b0_v07_migrate_keeps_lock_bytes_and_dirty_prd_blocks_lock(tmp_path: Path) -> None:
    """V-07 加强：migrate 不碰锁字节；PRD 工作树脏时 `lock --update` 非零退出。

    本夹具自 B 批起证明的是「清单 v2 ⇒ 锁 schema 2」；V-10 的「0.3.x 仍写 1」
    已由 B 的首锁语义（v1 清单 ⇒ 锁 1）取代。
    """
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True, env=_git_env())
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    lock = tmp_path / core.LOCK_NAME
    assert lock.is_file()
    before = lock.read_bytes()
    core.migrate_manifest(tmp_path)
    assert lock.read_bytes() == before

    tool = tool_copy(tmp_path, "0.3.0")
    res = run_cli(tmp_path, "--root", str(tmp_path), "lock", "--update", script=tool)
    assert res.returncode == 2, res.stdout + res.stderr
    assert "定义源工作树不干净" in (res.stdout + res.stderr)

    # 只提交清单与 PRD 后再 lock：不抛 SolutionError；v2 清单的首锁升到 schema_version 2
    # 并写入 definition（B 批起；B-0 期锁仍是 1）。
    commit_root(tmp_path, core.MANIFEST_NAME, "product/facts/solution-facts.md")
    res = run_cli(tmp_path, "--root", str(tmp_path), "lock", "--update", script=tool)
    assert res.returncode == 0, res.stdout + res.stderr
    written = json.loads(lock.read_text(encoding="utf-8"))
    assert written["schema_version"] == 2
    assert written["definition"]["commit"]


def test_b0_v14_init_writes_v1_then_migrate_reaches_v2(
        tmp_path: Path, monkeypatch) -> None:
    """V-14：0.3.x reader（<0.4.0）的 init 写 v1，migrate 后才出现 v2。

    0.4.0 reader 的 init 写 v2 由 V-13 夹具钉（`test_b_v13_v16_...`）；本夹具只证
    0.3.x 侧的迁移前形态，不再声称「init 一律写 v1」。
    """
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    text = (tmp_path / core.MANIFEST_NAME).read_text(encoding="utf-8")
    assert re.search(r"^version: 1$", text, re.M)
    assert "definition:" not in text
    lock = json.loads((tmp_path / core.LOCK_NAME).read_text(encoding="utf-8"))
    assert lock["schema_version"] == 1

    core.migrate_manifest(tmp_path)
    assert core.load_manifest(tmp_path)["version"] == 2


def test_b0_check_members_prints_active_and_archive_paths(tmp_path: Path) -> None:
    """I3：`migrate --check-members` 打印解析后的实际路径，active 与 archive 各一条。"""
    member = make_repo(tmp_path / "web")
    for rel in (".atlas/tasks/T-001/prd.md", ".atlas/tasks/T-001/solution.md",
                ".atlas/tasks/archive/2026-10/T-000/prd.md"):
        target = member / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("# card\n", encoding="utf-8")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)

    res = run_cli(tmp_path, "--root", str(tmp_path), "migrate", "--check-members")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "git -C web add -f .atlas/tasks/T-001/prd.md .atlas/tasks/T-001/solution.md" \
        in res.stdout
    assert ".atlas/tasks/archive/2026-10/T-000/prd.md" in res.stdout
    assert "git -C web add -f .atlas/tasks/archive/2026-10/T-000/prd.md" in res.stdout
    # 只读：不写清单（当前读者 ≥0.4.0，init 写的是 v2）
    manifest = (tmp_path / core.MANIFEST_NAME).read_text(encoding="utf-8")
    assert re.search(r"^version: 2$", manifest, re.M)


def test_b0_check_members_quotes_paths_with_spaces(tmp_path: Path) -> None:
    """评审次要 10：成员路径含空格时 `git add -f` 命令必须加引号（可复制即跑）。"""
    member = make_repo(tmp_path / "web app")
    card = member / ".atlas" / "tasks" / "T-001"
    card.mkdir(parents=True)
    (card / "prd.md").write_text("# card\n", encoding="utf-8")
    core.init_solution(tmp_path, "demo", [("web", "web app", "frontend")], install=False)

    cmds = core.card_tracking_commands(tmp_path, core.load_manifest(tmp_path))
    assert cmds == ["git -C 'web app' add -f .atlas/tasks/T-001/prd.md"], cmds


def test_b0_u09_lenient_allows_lock_only_clone_and_rejects_seal(tmp_path: Path) -> None:
    """U-09：只有锁、无成员工作区时 `--lenient` 可用；有封条 ⇒ exit 2。"""
    import shutil

    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    from _platform import rmtree_force
    rmtree_force(tmp_path / "web")

    res = run_cli(tmp_path, "--root", str(tmp_path), "check", "--lenient", "--json")
    assert res.returncode == 0, res.stdout + res.stderr
    rows = [c for c in json.loads(res.stdout)["checks"]
            if "member_workspace_absent" in c["detail"]]
    assert rows and rows[0]["status"] == "SKIP"

    default_run = run_cli(tmp_path, "--root", str(tmp_path), "check", "--json")
    rows = [c for c in json.loads(default_run.stdout)["checks"]
            if "member_workspace_absent" in c["detail"]]
    assert rows and rows[0]["status"] == "WARN"

    seal_dir = tmp_path / "product" / "reviews" / "apply" / "2026-11"
    seal_dir.mkdir(parents=True)
    (seal_dir / "K-001.seal.json").write_text("{}\n", encoding="utf-8")
    res = run_cli(tmp_path, "--root", str(tmp_path), "check", "--lenient")
    assert res.returncode == 2
    assert res.stderr.splitlines()[0] == "[FAIL] --lenient 仅限无封条"


@pytest.mark.skipif(not (PKG_ROOT / "install.py").is_file(),
                    reason="副本态（.atlas/）无 install.py；安装器集成只在源包测试")
def test_b0_v06_install_update_refuses_v1_with_040_package(tmp_path: Path) -> None:
    """V-06：仓内 v1 + 来包 ≥0.4.0 ⇒ `install --update` 拒绝刷新并打印迁移命令。"""
    import shutil

    from importlib.util import module_from_spec, spec_from_file_location

    def load_install(version: str):
        pkg = tmp_path / f"pkg-{version}"
        pkg.mkdir(exist_ok=True)
        shutil.copy(PKG_ROOT / "install.py", pkg / "install.py")
        # `_manifest_schema_version` 统一到 `_support/solution.py::parse_manifest_text`
        # （评审次要 8）：装配树里 `_support/` 必须就位，否则解析器加载失败。
        if not (pkg / "_support").is_dir():
            shutil.copytree(PKG_ROOT / "_support", pkg / "_support",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (pkg / "package.json").write_text(json.dumps({"version": version}),
                                          encoding="utf-8")
        spec = spec_from_file_location(f"install_guard_{version.replace('.', '_')}",
                                       pkg / "install.py")
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    target = tmp_path / "target"
    (target / "product").mkdir(parents=True)
    (target / core.MANIFEST_NAME).write_text(
        "version: 1\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")

    refuse, reason = load_install("0.4.0").solution_update_guard(str(target))
    assert refuse is True
    assert "atlas solution migrate --to 2" in reason

    refuse, _ = load_install("0.4.0-beta.1").solution_update_guard(str(target))
    assert refuse is False, "预发布 0.4.0-beta.1 在 semver 下 < 0.4.0，不拦"

    refuse, _ = load_install("0.3.0").solution_update_guard(str(target))
    assert refuse is False

    # 次要 8：引号 + 行尾注释与解析器同口径（旧正则 `^version:\s*(\S+)\s*$` 会误判）
    (target / core.MANIFEST_NAME).write_text(
        'version: "1"  # 迁移前\nsolution: demo\nmode: federated\nmembers: []\n',
        encoding="utf-8")
    refuse, _ = load_install("0.4.0").solution_update_guard(str(target))
    assert refuse is True

    (target / core.MANIFEST_NAME).write_text(
        "version: 2\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    refuse, _ = load_install("0.4.0").solution_update_guard(str(target))
    assert refuse is False

    (target / core.MANIFEST_NAME).write_text(
        "version: 9\nsolution: demo\nmode: federated\nmembers: []\n", encoding="utf-8")
    refuse, reason = load_install("0.4.0").solution_update_guard(str(target))
    assert refuse is True and "无法识别" in reason

    (target / core.MANIFEST_NAME).unlink()
    refuse, _ = load_install("0.4.0").solution_update_guard(str(target))
    assert refuse is False


@pytest.mark.skipif(not (PKG_ROOT / "install.py").is_file(),
                    reason="副本态（.atlas/）无 install.py；安装器集成只在源包测试")
def test_b0_install_update_main_refuses_before_overwriting(tmp_path: Path,
                                                           monkeypatch, capsys) -> None:
    """评审重要 5：`main()` 的接线——`--update` 在覆盖 `.atlas` **之前**就拒绝。

    真跑一次 `install.py --update`（模块级 `main()`），断言 exit 1、迁移口令可见，
    且 `.atlas` 未被覆写（旧版本戳原样、新落点 `.atlas/package.json` 未产生）。
    """
    import shutil

    from importlib.util import module_from_spec, spec_from_file_location

    pkg = tmp_path / "pkg"
    pkg.mkdir()
    shutil.copy(PKG_ROOT / "install.py", pkg / "install.py")
    shutil.copytree(PKG_ROOT / "_support", pkg / "_support",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (pkg / "package.json").write_text(json.dumps({"version": "0.4.0"}),
                                      encoding="utf-8")
    spec = spec_from_file_location("install_main_wiring", pkg / "install.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)

    target = tmp_path / "target"
    (target / ".atlas").mkdir(parents=True)
    (target / ".atlas" / "VERSION").write_text(
        "stamped-by-0.3.x\n2026-11-10T00:00:00+08:00\nnowhere\n", encoding="utf-8")
    (target / core.MANIFEST_NAME).write_text(
        "version: 1\nsolution: demo\nmode: federated\nmembers:\n"
        "  - name: web\n    path: web\n    assets: member\n", encoding="utf-8")

    monkeypatch.setattr(sys, "argv",
                        ["install.py", "--update", "--target", str(target)])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "atlas solution migrate --to 2" in out
    # 写前拒绝：整包拷贝与 `.atlas/package.json` 落点都没发生
    assert (target / ".atlas" / "VERSION").read_text(encoding="utf-8").startswith(
        "stamped-by-0.3.x\n")
    assert not (target / ".atlas" / "package.json").exists()


@pytest.mark.skipif(not (PKG_ROOT / "install.py").is_file(),
                    reason="副本态（.atlas/）无 install.py；安装器集成只在源包测试")
def test_b0_install_assembles_package_json_for_reader_version(
        tmp_path: Path, monkeypatch) -> None:
    """复核 3：成功装配必须真落下 `.atlas/package.json`（`reader_version` 第 2 级来源）。

    生产里 `.atlas/VERSION` 是纯 hex 摘要 ⇒ 第 1 级恒被跳过。为排除「候选 3（工具包根
    `package.json`）恰好同版本」造成的假绿，这里把候选 3 指向仓外 toolroot（9.9.9）：
    取到来包版本才证明走的是候选 2。
    """
    target = tmp_path / "proj"
    target.mkdir()
    res = subprocess.run(
        [sys.executable, str(PKG_ROOT / "install.py"), "--target", str(target),
         "--no-skill", "--no-wiring"],
        capture_output=True, text=True, timeout=300)
    assert res.returncode == 0, (res.stdout[-800:], res.stderr[-400:])

    source = json.loads((PKG_ROOT / "package.json").read_text(encoding="utf-8"))
    copied = json.loads(
        (target / ".atlas" / "package.json").read_text(encoding="utf-8"))
    assert copied["version"] == source["version"]

    stamp = (target / ".atlas" / "VERSION").read_text(encoding="utf-8")
    assert not re.match(r"^v?\d+\.\d+\.\d+", stamp.strip())

    toolroot = tmp_path / "toolroot"
    (toolroot / "validators").mkdir(parents=True)
    (toolroot / "package.json").write_text(json.dumps({"version": "9.9.9"}),
                                           encoding="utf-8")
    v_index = load_module_path(PKG_ROOT / "validators" / "validate_e2e_index.py",
                               "_atlas_validate_reader_version_probe")
    monkeypatch.setattr(v_index, "__file__",
                        str(toolroot / "validators" / "validate_e2e_index.py"))
    assert v_index._reader_version(target) == source["version"]


def load_module_path(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------- B 批：definition

def stub_reader_version(monkeypatch, tmp_path: Path, version: str = "0.4.0") -> Path:
    """把**工具包根** `package.json` 指向仓外目录，模拟 0.4.0 读者（不读被检查仓）。"""
    toolroot = tmp_path / "toolroot-reader"
    toolroot.mkdir(exist_ok=True)
    (toolroot / "package.json").write_text(json.dumps({"version": version}),
                                           encoding="utf-8")
    monkeypatch.setattr(core, "_TOOL_PACKAGE_ROOT", toolroot)
    return toolroot


def _lock_bytes(root: Path) -> dict:
    return json.loads((root / core.LOCK_NAME).read_text(encoding="utf-8"))


def _write_lock_json(root: Path, payload: dict) -> None:
    (root / core.LOCK_NAME).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _lock_commits_with_definition_commit(root: Path, *flags: str) -> list[str]:
    """列出锁历史里 `definition.commit` 非 null 的提交（供 full-history 对照）。"""
    out = subprocess.run(
        ["git", "-C", str(root), "log", *flags, "--format=%H", "HEAD",
         "--", core.LOCK_NAME], check=True, capture_output=True, text=True).stdout
    hits: list[str] = []
    for sha in out.split():
        shown = subprocess.run(
            ["git", "-C", str(root), "show", f"{sha}:{core.LOCK_NAME}"],
            capture_output=True, text=True)
        if shown.returncode != 0:
            continue
        definition = json.loads(shown.stdout).get("definition") or {}
        if definition.get("commit"):
            hits.append(sha)
    return hits


def _definition_rows(report: dict) -> list[dict]:
    return [c for c in report["checks"] if c["check"] == "定义源 commit"]


def test_b_v13_v16_init_040_writes_v2_with_commit_null_then_pending_warn(
        tmp_path: Path, monkeypatch) -> None:
    """V-13 + V-16：0.4.0 `init` 写 v2 + definition；首锁 commit=null，check 只 WARN。

    另：模板 `prd_schema: 2` 且 Assumptions 表自带证据两列 ⇒ 「PRD 证据列」行 PASS，
    与 V-16 的放行口径一致。
    """
    stub_reader_version(monkeypatch, tmp_path)
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)

    text = (tmp_path / core.MANIFEST_NAME).read_text(encoding="utf-8")
    assert re.search(r"^version: 2$", text, re.M)
    assert "definition:" in text
    assert "path: product/facts/solution-facts.md" in text

    lock = _lock_bytes(tmp_path)
    assert lock["schema_version"] == 2
    assert lock["definition"]["path"] == "product/facts/solution-facts.md"
    assert lock["definition"]["domain"] == "solution"
    assert lock["definition"]["commit"] is None
    assert lock["definition"]["sha256"]
    assert lock["acceptance_cutover"] is None

    report = core.check_solution(tmp_path)
    rows = _definition_rows(report)
    assert len(rows) == 1
    assert rows[0]["status"] == "WARN"
    assert "definition_commit_pending" in rows[0]["detail"]
    assert not any(c["status"] == "FAIL" for c in report["checks"])


def test_b_assets_root_history_first_lock_is_object_with_null_audit(
        tmp_path: Path, monkeypatch) -> None:
    """v2 首锁落 `layout_assets_root` + `assets_root_history`（v16 元素形态）。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)

    lock = _lock_bytes(root)
    assert lock["schema_version"] == 2
    assert lock["layout_assets_root"] == "product"
    assert lock["assets_root_history"] == [
        {"root": "product", "review": None, "commit": None}]


def test_b_assets_root_history_append_only_keeps_existing_elements_verbatim(
        tmp_path: Path, monkeypatch) -> None:
    """只允许首写 / 尾追加：既有元素不重排、不补键、不归一化（含未知审计键）。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)

    lock = _lock_bytes(root)
    old = [
        {"root": "product", "review": None, "commit": None, "legacy": 1},
        {"root": "product", "review": "R-2026-001", "commit": "deadbeef"},
    ]
    lock["layout_assets_root"] = "product"
    lock["assets_root_history"] = [dict(item) for item in old]
    _write_lock_json(root, lock)

    data = core.load_manifest(root)
    core.write_lock(root, data)
    after = _lock_bytes(root)
    # 幂等：不 append、元素逐键逐序保留（`legacy` 也不被清掉）。
    assert after["assets_root_history"] == old
    assert after["layout_assets_root"] == "product"
    assert list(after["assets_root_history"][0]) == list(old[0])

    core.write_lock(root, data, assets_root="product/domains",
                    anchor_review="REVIEW-20260303-01")
    appended = _lock_bytes(root)
    assert appended["assets_root_history"][:2] == old
    assert appended["layout_assets_root"] == "product/domains"
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()
    assert appended["assets_root_history"][-1] == {
        "root": "product/domains", "review": "REVIEW-20260303-01", "commit": head}


def test_b_assets_root_change_needs_review_and_config_edit_does_not_append(
        tmp_path: Path, monkeypatch) -> None:
    """只改 config 不会追加历史；显式改根缺评审号 ⇒ 拒绝且磁盘零变化。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    data = core.load_manifest(root)
    (root / core.CONFIG_NAME).write_text(
        "version: 1\nlayout:\n  assets_root: docs\n", encoding="utf-8")

    core.write_lock(root, data)
    after = _lock_bytes(root)
    assert after["layout_assets_root"] == "product"
    assert len(after["assets_root_history"]) == 1

    before = (root / core.LOCK_NAME).read_bytes()
    with pytest.raises(core.SolutionError, match="anchor-review"):
        core.write_lock(root, data, assets_root="docs")
    assert (root / core.LOCK_NAME).read_bytes() == before


def test_b_assets_root_write_side_refuses_inconsistent_or_corrupt_lock(
        tmp_path: Path, monkeypatch) -> None:
    """写侧不修既有元素：布局与历史末元素不一致、或锁不可解析 ⇒ 拒绝覆盖。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    data = core.load_manifest(root)

    lock = _lock_bytes(root)
    lock["layout_assets_root"] = "product"
    lock["assets_root_history"] = [{"root": "legacy", "review": None, "commit": None}]
    _write_lock_json(root, lock)
    before = (root / core.LOCK_NAME).read_bytes()
    with pytest.raises(core.SolutionError, match="不一致"):
        core.write_lock(root, data)
    assert (root / core.LOCK_NAME).read_bytes() == before

    (root / core.LOCK_NAME).write_text("{ broken", encoding="utf-8")
    with pytest.raises(core.SolutionError, match="无法解析"):
        core.write_lock(root, data)
    assert (root / core.LOCK_NAME).read_text(encoding="utf-8") == "{ broken"


def test_b_assets_root_uses_layout_single_source(tmp_path: Path) -> None:
    """根校验单源走 `_support/layout.py`：不禁中文 / 空格（`install.py` 就吃这两个）。"""
    assert core.validate_assets_root(tmp_path, "product") == "product"
    assert core.validate_assets_root(tmp_path, "产品 空间") == "产品 空间"
    assert core.validate_assets_root(tmp_path, "product/domains") == "product/domains"
    for bad in ("../product", "/abs", "a//b", ".", ".atlas/x", "product\\x"):
        with pytest.raises(core.SolutionError):
            core.validate_assets_root(tmp_path, bad)


def test_b_first_lock_update_fills_definition_commit_and_cutover(
        tmp_path: Path, monkeypatch) -> None:
    """首次 `lock --update`（PRD 已入库）补齐真实 commit，并开始写 acceptance_cutover。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    commit_root(root, core.MANIFEST_NAME, core.CONFIG_NAME, "product")

    core.write_lock(root, core.load_manifest(root), require_clean=True)
    lock = _lock_bytes(root)
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                          check=True, capture_output=True, text=True).stdout.strip()
    assert lock["definition"]["commit"] == head
    assert lock["definition"]["blob"]
    assert lock["acceptance_cutover"] == "2027-03-31"

    report = core.check_solution(root)
    rows = _definition_rows(report)
    assert len(rows) == 1 and rows[0]["status"] == "PASS", rows


def test_b_definition_commit_reverted_after_first_refresh_fails(
        tmp_path: Path, monkeypatch) -> None:
    """已首次刷新后把 commit 改回 null（且 cutover 也清空）⇒ FAIL，不得落 WARN。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    commit_root(root, core.MANIFEST_NAME, core.CONFIG_NAME, "product")
    core.write_lock(root, core.load_manifest(root), require_clean=True)
    commit_root(root, core.LOCK_NAME)

    lock = _lock_bytes(root)
    lock["definition"]["commit"] = None
    lock["acceptance_cutover"] = None
    _write_lock_json(root, lock)
    commit_root(root, core.LOCK_NAME)

    rows = _definition_rows(core.check_solution(root))
    assert len(rows) == 1
    assert rows[0]["status"] == "FAIL"
    assert "definition_commit_unverifiable" in rows[0]["detail"]


def test_b_merge_keeps_null_lock_but_branch_wrote_nonnull_fails(
        tmp_path: Path, monkeypatch) -> None:
    """B-2 夹具：merge 保留 null 锁、被合并分支写过非 null ⇒ FAIL。

    回归点：主判据若用 `git log`（不带 `--full-history`），历史简化会看不见分支
    提交，从而误落 `definition_commit_pending` WARN。测试同时钉住两种命令的差异。
    """
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    commit_root(root, core.MANIFEST_NAME, core.CONFIG_NAME, "product", core.LOCK_NAME)
    base = subprocess.run(["git", "-C", str(root), "rev-parse", "--abbrev-ref",
                           "HEAD"], check=True, capture_output=True,
                          text=True).stdout.strip()

    git(root, "checkout", "-b", "feat")
    core.write_lock(root, core.load_manifest(root), require_clean=True)
    branch_commit = _lock_bytes(root)["definition"]["commit"]
    assert branch_commit
    commit_root(root, core.LOCK_NAME)
    branch_lock_commit = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
        capture_output=True, text=True).stdout.strip()

    git(root, "checkout", base)
    null_lock = _lock_bytes(root)
    null_lock["definition"]["commit"] = None
    null_lock["acceptance_cutover"] = None
    # 让 main 侧对锁产生一次真实改动（否则 merge 直接取分支侧）；仍是 init 形态的 null。
    null_lock["locked_at"] = "2026-11-11T00:00:00+00:00"
    _write_lock_json(root, null_lock)
    commit_root(root, core.LOCK_NAME)
    git(root, "merge", "-s", "ours", "--no-ff", "feat", "-m", "merge")
    assert _lock_bytes(root)["definition"]["commit"] is None

    # 差异钉：默认历史简化看不见分支的非 null 提交，完整历史扫描能看见。
    assert _lock_commits_with_definition_commit(root) == []
    assert _lock_commits_with_definition_commit(
        root, "-m", "--full-history") == [branch_lock_commit]

    rows = _definition_rows(core.check_solution(root))
    assert len(rows) == 1
    assert rows[0]["status"] == "FAIL", rows[0]
    assert "definition_commit_unverifiable" in rows[0]["detail"]
    assert "definition_commit_pending" not in rows[0]["detail"]


def _strip_definition(text: str) -> str:
    return re.sub(r"^definition:\n(?:  .*\n)+", "", text, flags=re.M)


def _definition_findings(report: dict) -> list[dict]:
    return [c for c in report["checks"] if c["check"] == "定义源"]


def test_b_definition_missing_with_lock2_fails(tmp_path: Path, monkeypatch) -> None:
    """RFC §5.2 第 5 条：v2 清单 + 锁 schema 2，definition 缺失 / null ⇒ FAIL。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)

    manifest = root / core.MANIFEST_NAME
    stripped = _strip_definition(manifest.read_text(encoding="utf-8"))
    assert "definition:" not in stripped
    manifest.write_text(stripped, encoding="utf-8")
    nulled = stripped.replace("min_atlas: 0.4.0",
                              "definition: null\nmin_atlas: 0.4.0")
    lock = _lock_bytes(root)
    assert lock["schema_version"] == 2

    for text in (stripped, nulled):
        manifest.write_text(text, encoding="utf-8")
        rows = _definition_findings(core.check_solution(root))
        assert len(rows) == 1, rows
        assert rows[0]["status"] == "FAIL"
        assert "definition_unbound" in rows[0]["detail"]


def test_b_definition_missing_with_lock1_is_not_judged(
        tmp_path: Path, monkeypatch) -> None:
    """B-0 兼容：v2 清单 + 锁 schema 1 是合法中间态，不判 `definition_unbound`。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)

    manifest = root / core.MANIFEST_NAME
    manifest.write_text(_strip_definition(manifest.read_text(encoding="utf-8")),
                        encoding="utf-8")
    lock = _lock_bytes(root)
    lock["schema_version"] = 1
    lock["definition"] = None
    _write_lock_json(root, lock)

    report = core.check_solution(root)
    assert not any("definition_unbound" in c["detail"] for c in report["checks"])


def _refreshed_root(tmp_path: Path, monkeypatch) -> Path:
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    commit_root(root, core.MANIFEST_NAME, core.CONFIG_NAME, "product")
    core.write_lock(root, core.load_manifest(root), require_clean=True)
    commit_root(root, core.LOCK_NAME)
    assert _lock_bytes(root)["acceptance_cutover"] == "2027-03-31"
    return root


def _cutover_rows(report: dict) -> list[dict]:
    return [c for c in report["checks"] if c["check"] == "验收切点"]


def test_b_acceptance_cutover_manifest_pushed_fails(
        tmp_path: Path, monkeypatch) -> None:
    """刷新后手改清单把 cutover 往后推、锁没跟上 ⇒ FAIL。"""
    root = _refreshed_root(tmp_path, monkeypatch)
    manifest = root / core.MANIFEST_NAME
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(text.replace("acceptance_cutover: 2027-03-31",
                                     "acceptance_cutover: 2027-12-31"),
                        encoding="utf-8")

    rows = _cutover_rows(core.check_solution(root))
    assert len(rows) == 1, rows
    assert rows[0]["status"] == "FAIL"
    assert "acceptance_cutover_mismatch" in rows[0]["detail"]
    assert "2027-12-31" in rows[0]["detail"]


def test_b_acceptance_cutover_lock_only_changed_fails(
        tmp_path: Path, monkeypatch) -> None:
    """只改锁、不勾清单 ⇒ 同样 FAIL（反向也判）。"""
    root = _refreshed_root(tmp_path, monkeypatch)
    lock = _lock_bytes(root)
    lock["acceptance_cutover"] = "2027-01-01"
    _write_lock_json(root, lock)

    rows = _cutover_rows(core.check_solution(root))
    assert len(rows) == 1, rows
    assert rows[0]["status"] == "FAIL"
    assert "acceptance_cutover_mismatch" in rows[0]["detail"]


# ------------------------------------------- 评审五条：版本门 / 双空切点 / 迁移原子性

def _v1_manifest_root(tmp_path: Path, monkeypatch, reader: str = "0.3.0") -> Path:
    """0.3.x 读者 + v1 清单（无 definition），用于版本门与 definition_unbound 的交叉钉。"""
    stub_reader_version(monkeypatch, tmp_path, reader)
    root = make_repo(tmp_path / "root")
    (root / "web").mkdir()
    (root / core.MANIFEST_NAME).write_text(
        "version: 1\nsolution: demo\nmode: federated\nmembers:\n"
        "  - name: web\n    path: web\n    assets: member\n", encoding="utf-8")
    (root / core.CONFIG_NAME).write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    return root


def test_b_reader_gate_040_rejects_v1_with_migrate_hint(
        tmp_path: Path, monkeypatch) -> None:
    """0.4.0 读者只收 v2：v1 给 `migrate --to 2` 口令，不是裸拒。"""
    root = _v1_manifest_root(tmp_path, monkeypatch, reader="0.4.0")
    with pytest.raises(core.SolutionError) as exc:
        core.load_manifest(root)
    assert "manifest_schema_unsupported" in str(exc.value)
    assert "migrate --to 2" in str(exc.value)


def test_b_reader_gate_pre_030_rejects_v2(tmp_path: Path, monkeypatch) -> None:
    """<0.3.0 读者只收 v1：v2 清单（definition 读不懂）必须硬拒。"""
    stub_reader_version(monkeypatch, tmp_path, "0.2.0-beta.33")
    root = make_repo(tmp_path / "root")
    (root / "web").mkdir()
    (root / core.MANIFEST_NAME).write_text(
        "version: 2\nsolution: demo\nmode: federated\ndefinition:\n"
        "  domain: demo\n  path: product/facts/solution-facts.md\nmembers:\n"
        "  - name: web\n    path: web\n    assets: member\n", encoding="utf-8")
    (root / core.CONFIG_NAME).write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    with pytest.raises(core.SolutionError, match="<0.3.0"):
        core.load_manifest(root)


def test_b_reader_gate_unknown_accepts_both(tmp_path: Path, monkeypatch) -> None:
    """reader_version 不可判 ⇒ 不设门（判不出自身版本时不得误拒）。"""
    toolroot = tmp_path / "toolroot-unknown"
    toolroot.mkdir()
    monkeypatch.setattr(core, "_TOOL_PACKAGE_ROOT", toolroot)
    root = make_repo(tmp_path / "root")
    (root / "web").mkdir()
    (root / core.CONFIG_NAME).write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    for version in (1, 2):
        extra = ("definition:\n  domain: demo\n"
                 "  path: product/facts/solution-facts.md\n" if version == 2 else "")
        cutover = "acceptance_cutover: 2027-03-31\n" if version == 2 else ""
        (root / core.MANIFEST_NAME).write_text(
            f"version: {version}\nsolution: demo\nmode: federated\n{extra}{cutover}"
            "members:\n  - name: web\n    path: web\n    assets: member\n",
            encoding="utf-8")
        assert core.load_manifest(root)["version"] == version


def test_b_reader_gate_prerelease_reads_v2(tmp_path: Path, monkeypatch) -> None:
    """0.3.0 的预发布是 v2 引入线内的读者：`beta.N < 0.3.0` 不得被当成旧读者。

    2026-11-17 跨网复验：全局装 0.3.0-beta.2 在 v2 清单上 `solution check` 直接 exit 2。
    修的是门的边界（`0.3.0-0`），**不是** semver 比较本身。
    """
    root = make_repo(tmp_path / "root")
    (root / "web").mkdir()
    (root / core.CONFIG_NAME).write_text(
        "version: 1\nlayout:\n  assets_root: product\n", encoding="utf-8")
    (root / core.MANIFEST_NAME).write_text(
        "version: 2\nsolution: demo\nmode: federated\n"
        "definition:\n  domain: demo\n  path: product/facts/solution-facts.md\n"
        "acceptance_cutover: 2027-03-31\n"
        "members:\n  - name: web\n    path: web\n    assets: member\n",
        encoding="utf-8")
    # 正例：整条 0.3.0 预发布线 + 正式版都必须读 v2
    for version in ("0.3.0-beta.1", "0.3.0-beta.2", "0.3.0-rc.1", "0.3.0"):
        stub_reader_version(monkeypatch, tmp_path, version)
        assert core.load_manifest(root)["version"] == 2, version
    # 反例：0.2.x 仍只读 v1
    stub_reader_version(monkeypatch, tmp_path, "0.2.9")
    with pytest.raises(core.SolutionError, match="<0.3.0"):
        core.load_manifest(root)
    # 比较器语义不变：beta.2 < 0.3.0 仍为 True；不可解析仍 False（fail-closed）
    assert core.semver_lt("0.3.0-beta.2", (0, 3, 0)) is True
    assert core.semver_lt("garbage", (0, 3, 0)) is False


def test_b_read_lock_rejects_unknown_schema_version(tmp_path: Path) -> None:
    """锁 `schema_version` 只认非 bool 的 int 1 / 2；3、`1.0`、`True`、`"2"` 都不算。

    v18 边界：不设跨版本必需字段集——没有 `definition.*` / 根字段 / `seal_anchors`
    的历史锁仍必须可读，否则所有有历史的仓永久红。
    """
    root = tmp_path / "root"
    root.mkdir()
    for schema, ok in ((1, True), (2, True), (3, False), ("2", False),
                       (1.0, False), (2.0, False), (True, False)):
        (root / core.LOCK_NAME).write_text(json.dumps({
            "schema_version": schema, "locked_at": "2026-11-11T00:00:00+00:00",
            "members": [], "contracts": []}), encoding="utf-8")
        assert (core.read_lock(root) is not None) is ok, schema
    # 历史锁：v1 无 definition、B 之前无根字段 / seal_anchors ⇒ 仍然可读。
    (root / core.LOCK_NAME).write_text(json.dumps({
        "schema_version": 1, "locked_at": "2026-11-11T00:00:00+00:00",
        "members": [], "contracts": []}), encoding="utf-8")
    assert core.read_lock(root) is not None
    # 字段存在则结构必须正确。
    for bad in ({"members": {}}, {"contracts": [1]}):
        payload = {"schema_version": 2, "members": [], "contracts": []}
        payload.update(bad)
        (root / core.LOCK_NAME).write_text(json.dumps(payload), encoding="utf-8")
        assert core.read_lock(root) is None, bad


def test_b_definition_unbound_judges_by_lock2_not_manifest_version(
        tmp_path: Path, monkeypatch) -> None:
    """清单降成 v1 也绕不过：锁 schema 2 + definition 缺失 ⇒ 仍 `definition_unbound`。"""
    root = _v1_manifest_root(tmp_path, monkeypatch)
    (root / core.LOCK_NAME).write_text(json.dumps({
        "schema_version": 2, "locked_at": "2026-11-11T00:00:00+00:00",
        "definition": None, "members": [], "contracts": []}), encoding="utf-8")

    rows = _definition_findings(core.check_solution(root))
    assert len(rows) == 1, rows
    assert rows[0]["status"] == "FAIL"
    assert "definition_unbound" in rows[0]["detail"]


def test_b_acceptance_cutover_both_empty_after_refresh_fails(
        tmp_path: Path, monkeypatch) -> None:
    """刷新后两侧皆空 ⇒ `acceptance_cutover_missing` FAIL（不再整行不输出）。

    v18 起 v2 清单必填 cutover，所以「两侧皆空」的合法构造是 v1 清单（无该字段）
    + 锁 schema 2 且 `definition.commit != null`；v1 的 `migration_required` WARN
    只覆盖未刷新的 pending 态，刷新后必须 FAIL。
    """
    root = _v1_manifest_root(tmp_path, monkeypatch)
    (root / core.LOCK_NAME).write_text(json.dumps({
        "schema_version": 2, "locked_at": "2026-11-11T00:00:00+00:00",
        "definition": {"commit": "deadbeef"}, "acceptance_cutover": None,
        "members": [], "contracts": []}), encoding="utf-8")

    rows = _cutover_rows(core.check_solution(root))
    assert len(rows) == 1, rows
    assert rows[0]["status"] == "FAIL"
    assert "acceptance_cutover_missing" in rows[0]["detail"]
    assert "两侧均为空" in rows[0]["detail"]


def test_b_acceptance_cutover_manifest_side_missing_fails(
        tmp_path: Path, monkeypatch) -> None:
    """刷新后清单侧缺失、锁侧有值 ⇒ 单侧缺失 FAIL（不再豁免）。"""
    root = _v1_manifest_root(tmp_path, monkeypatch)
    (root / core.LOCK_NAME).write_text(json.dumps({
        "schema_version": 2, "locked_at": "2026-11-11T00:00:00+00:00",
        "definition": {"commit": "deadbeef"},
        "acceptance_cutover": "2027-03-31",
        "members": [], "contracts": []}), encoding="utf-8")

    rows = _cutover_rows(core.check_solution(root))
    assert len(rows) == 1, rows
    assert rows[0]["status"] == "FAIL"
    assert "acceptance_cutover_missing" in rows[0]["detail"]
    assert "单侧缺失" in rows[0]["detail"] and "清单" in rows[0]["detail"]


def _review_reused_rows(result) -> list[dict]:
    return [c for c in result["checks"] if c["check"] == "评审号复用"]


def _root_change_lock(review: str) -> str:
    return json.dumps({
        "schema_version": 2, "locked_at": "2026-11-11T00:00:00+00:00",
        "definition": {"commit": "deadbeef"},
        "acceptance_cutover": "2027-03-31",
        "assets_root_history": [{"root": "product", "review": review,
                                 "commit": None}],
        "members": [], "contracts": []})


def test_b_review_reused_across_root_and_cutover_fails(
        tmp_path: Path, monkeypatch) -> None:
    """S-54-B0：同一 REVIEW-ID 既用于改根又用于改切点 ⇒ `review_reused` FAIL。"""
    root = _v1_manifest_root(tmp_path, monkeypatch)
    text = (root / core.MANIFEST_NAME).read_text(encoding="utf-8")
    (root / core.MANIFEST_NAME).write_text(text.replace(
        "mode: federated\n",
        "mode: federated\nacceptance_cutover_review: REVIEW-20261111-01\n", 1),
        encoding="utf-8")
    (root / core.LOCK_NAME).write_text(
        _root_change_lock("REVIEW-20261111-01"), encoding="utf-8")

    report = core.check_solution(root)
    assert "review_reused" in [e["code"] for e in report["errors"]]
    rows = _review_reused_rows(report)
    assert len(rows) == 1 and rows[0]["status"] == "FAIL"
    assert "REVIEW-20261111-01" in rows[0]["detail"]


def test_b_review_ids_differ_is_pass(tmp_path: Path, monkeypatch) -> None:
    """两个决策类别用不同 REVIEW-ID ⇒ 不报 `review_reused`。"""
    root = _v1_manifest_root(tmp_path, monkeypatch)
    text = (root / core.MANIFEST_NAME).read_text(encoding="utf-8")
    (root / core.MANIFEST_NAME).write_text(text.replace(
        "mode: federated\n",
        "mode: federated\nacceptance_cutover_review: REVIEW-20261112-02\n", 1),
        encoding="utf-8")
    (root / core.LOCK_NAME).write_text(
        _root_change_lock("REVIEW-20261111-01"), encoding="utf-8")

    report = core.check_solution(root)
    assert "review_reused" not in [e["code"] for e in report["errors"]]
    rows = _review_reused_rows(report)
    assert len(rows) == 1 and rows[0]["status"] == "PASS"


def test_b_migrate_leaves_disk_untouched_when_prd_not_utf8(
        tmp_path: Path, monkeypatch) -> None:
    """PRD 非 UTF-8 ⇒ 两份新内容都没落盘（旧实现会先改清单再 exit 2）。"""
    root = _v1_manifest_root(tmp_path, monkeypatch)
    prd = root / "product" / "facts" / "solution-facts.md"
    prd.parent.mkdir(parents=True)
    prd.write_bytes("---\ndate: 2026-11-11\n---\n中文\n".encode("gb18030"))
    before_manifest = (root / core.MANIFEST_NAME).read_bytes()
    before_prd = prd.read_bytes()

    with pytest.raises(core.SolutionError, match="UTF-8"):
        core.migrate_manifest(root)
    assert (root / core.MANIFEST_NAME).read_bytes() == before_manifest
    assert prd.read_bytes() == before_prd


# ---------------------------------------- 评审 v19/v20：cutover 边界 / 武装检查 / shallow

def test_b_cutover_boundaries_use_default_plus_90_days() -> None:
    """`--cutover` 边界：默认 2027-03-31；往后推需评审号，上限 = 默认 + 90 天（含）。"""
    from datetime import date, timedelta

    assert core.ACCEPTANCE_CUTOVER_DEFAULT == "2027-03-31"
    assert core.resolve_cutover() == "2027-03-31"
    assert core.resolve_cutover(None, "R-2026-001") == "2027-03-31"
    # 提前收紧不需要评审号。
    assert core.resolve_cutover("2026-06-30") == "2026-06-30"
    # 往后推必须带评审号。
    with pytest.raises(core.SolutionError, match="anchor-review"):
        core.resolve_cutover("2027-05-15")
    assert core.resolve_cutover("2027-05-15", "R-2026-001") == "2027-05-15"
    # 上限按「默认 + 90 天」算：2027-06-29 通过，2027-06-30 超限。
    ceiling = (date(2027, 3, 31) + timedelta(days=core.ACCEPTANCE_CUTOVER_MAX_DAYS))
    assert ceiling.isoformat() == "2027-06-29"
    assert core.resolve_cutover(ceiling.isoformat(), "R-2026-001") == ceiling.isoformat()
    with pytest.raises(core.SolutionError, match="超过上限"):
        core.resolve_cutover("2027-06-30", "R-2026-001")
    with pytest.raises(core.SolutionError, match="YYYY-MM-DD"):
        core.resolve_cutover("2027/05/15", "R-2026-001")


def test_b_init_and_migrate_write_cutover(tmp_path: Path, monkeypatch) -> None:
    """v18：v2 清单必填 cutover，`init` / `migrate --to 2` 都写，且可被 `--cutover` 覆盖。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False,
                       cutover="2027-05-15", anchor_review="REVIEW-20261111-01")
    assert "acceptance_cutover: 2027-05-15" in (
        root / core.MANIFEST_NAME).read_text(encoding="utf-8")

    # 迁移：v1 → v2 写默认值；显式给了更晚的切点却没评审号 ⇒ 拒绝且磁盘零变化。
    mig_dir = tmp_path / "mig"
    mig_dir.mkdir()
    v1 = _v1_manifest_root(mig_dir, monkeypatch)
    (v1 / "product" / "facts").mkdir(parents=True)
    (v1 / "product" / "facts" / "solution-facts.md").write_text(
        "---\ndomain: \"solution\"\n---\n\n# solution\n", encoding="utf-8")
    before = (v1 / core.MANIFEST_NAME).read_bytes()
    with pytest.raises(core.SolutionError, match="anchor-review"):
        core.migrate_manifest(v1, cutover="2027-05-15")
    assert (v1 / core.MANIFEST_NAME).read_bytes() == before

    result = core.migrate_manifest(v1)
    assert result["acceptance_cutover"] == "2027-03-31"
    assert "acceptance_cutover: 2027-03-31" in (
        v1 / core.MANIFEST_NAME).read_text(encoding="utf-8")

    # 已有不同的 cutover 时不许 --cutover 静默覆盖（migrate 只补缺）。
    with pytest.raises(core.SolutionError, match="不覆盖"):
        core.migrate_manifest(v1, cutover="2027-05-15",
                              anchor_review="REVIEW-20261111-01")


def test_b_init_rejects_cutover_when_reader_writes_v1(
        tmp_path: Path, monkeypatch) -> None:
    """评审一：reader <0.4.0 只能写 v1 清单，显式 `--cutover` 必须报错而非静默丢弃。"""
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    with pytest.raises(core.SolutionError, match="需要 0.4.0 清单"):
        core.init_solution(root, "demo", [("web", "web", "frontend")],
                           install=False, cutover="2027-01-31")
    assert not (root / core.MANIFEST_NAME).exists()
    assert not (root / core.CONFIG_NAME).exists()

    # CLI 面：exit 2、stderr 带固定提示、不落任何文件。
    script = tool_copy(tmp_path, "0.3.0")
    cli_root = make_repo(tmp_path / "cli_root")
    make_repo(cli_root / "web")
    res = run_cli(cli_root, "--root", str(cli_root), "init", "--name", "demo",
                  "--member", "web=web", "--cutover", "2027-01-31",
                  script=script)
    assert res.returncode == 2, (res.returncode, res.stdout, res.stderr)
    assert "`--cutover` 需要 0.4.0 清单（v2）" in res.stderr
    assert not (cli_root / core.MANIFEST_NAME).exists()


def test_b_anchor_review_is_persisted_by_init_and_migrate(
        tmp_path: Path, monkeypatch) -> None:
    """B-0 缺口：`--anchor-review` 给了就必须落盘（清单 + 锁），不许静默丢弃。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False,
                       cutover="2027-05-15", anchor_review="REVIEW-20261111-01")
    text = (root / core.MANIFEST_NAME).read_text(encoding="utf-8")
    assert "acceptance_cutover_review: REVIEW-20261111-01" in text
    assert _lock_bytes(root)["acceptance_cutover_review"] == "REVIEW-20261111-01"

    mig = tmp_path / "mig"
    mig.mkdir()
    v1 = _v1_manifest_root(mig, monkeypatch)
    (v1 / "product" / "facts").mkdir(parents=True)
    (v1 / "product" / "facts" / "solution-facts.md").write_text(
        "---\ndomain: \"solution\"\n---\n\n# solution\n", encoding="utf-8")
    result = core.migrate_manifest(v1, cutover="2027-05-15",
                                   anchor_review="REVIEW-20261118-03")
    assert result["acceptance_cutover"] == "2027-05-15"
    assert "acceptance_cutover_review: REVIEW-20261118-03" in (
        v1 / core.MANIFEST_NAME).read_text(encoding="utf-8")


def test_b_cutover_review_absent_when_not_given(
        tmp_path: Path, monkeypatch) -> None:
    """没给 `--anchor-review` ⇒ 清单与锁都不出现该键（不写 `null` 占位）。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    assert "acceptance_cutover_review" not in (
        root / core.MANIFEST_NAME).read_text(encoding="utf-8")
    assert "acceptance_cutover_review" not in _lock_bytes(root)

    mig = tmp_path / "mig"
    mig.mkdir()
    v1 = _v1_manifest_root(mig, monkeypatch)
    (v1 / "product" / "facts").mkdir(parents=True)
    (v1 / "product" / "facts" / "solution-facts.md").write_text(
        "---\ndomain: \"solution\"\n---\n\n# solution\n", encoding="utf-8")
    core.migrate_manifest(v1)
    assert "acceptance_cutover_review" not in (
        v1 / core.MANIFEST_NAME).read_text(encoding="utf-8")


def test_b_handwritten_cutover_review_is_a_known_field(
        tmp_path: Path, monkeypatch) -> None:
    """手写 `acceptance_cutover_review` 不再被判 `manifest_field_unknown`。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    path = root / core.MANIFEST_NAME
    text = path.read_text(encoding="utf-8").replace(
        "acceptance_cutover: 2027-03-31",
        "acceptance_cutover: 2027-03-31\n"
        "acceptance_cutover_review: REVIEW-20261118-03", 1)
    path.write_text(text, encoding="utf-8")
    assert core.load_manifest(root)["acceptance_cutover_review"] == "REVIEW-20261118-03"


def test_b_anchor_review_shape_is_enforced_on_write(
        tmp_path: Path, monkeypatch) -> None:
    """写侧形态门：`--anchor-review` 不符 `REVIEW-\\d{8}-\\d{2}` ⇒ 抛错且零落盘。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    with pytest.raises(core.SolutionError, match="REVIEW-YYYYMMDD-NN"):
        core.init_solution(root, "demo", [("web", "web", "frontend")], install=False,
                           cutover="2027-05-15", anchor_review="R-2026-001")
    assert not (root / core.MANIFEST_NAME).exists()
    assert not (root / core.CONFIG_NAME).exists()

    mig = tmp_path / "mig"
    mig.mkdir()
    v1 = _v1_manifest_root(mig, monkeypatch)
    (v1 / "product" / "facts").mkdir(parents=True)
    (v1 / "product" / "facts" / "solution-facts.md").write_text(
        "---\ndomain: \"solution\"\n---\n\n# solution\n", encoding="utf-8")
    before = (v1 / core.MANIFEST_NAME).read_bytes()
    with pytest.raises(core.SolutionError, match="REVIEW-YYYYMMDD-NN"):
        core.migrate_manifest(v1, anchor_review="RV-20261118-03")
    assert (v1 / core.MANIFEST_NAME).read_bytes() == before

    # V-23d CLI 面：exit 2、stderr 给形态、不写清单（0.4.0 读者才走 v2 写侧）。
    script = tool_copy(tmp_path, "0.4.0")
    cli_root = tmp_path / "cli"
    make_repo(cli_root)
    make_repo(cli_root / "web")
    res = run_cli(cli_root, "--root", str(cli_root), "init", "--name", "demo",
                  "--member", "web=web", "--cutover", "2027-05-15",
                  "--anchor-review", "R-2026-001", script=script)
    assert res.returncode == 2, (res.returncode, res.stdout, res.stderr)
    assert "REVIEW-YYYYMMDD-NN" in res.stderr
    assert not (cli_root / core.MANIFEST_NAME).exists()


def test_b_malformed_review_in_manifest_is_fail_not_exit2(
        tmp_path: Path, monkeypatch) -> None:
    """读侧：清单里的坏 review ⇒ `acceptance_cutover_review_malformed` FAIL（exit 1）。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    path = root / core.MANIFEST_NAME
    path.write_text(path.read_text(encoding="utf-8").replace(
        "acceptance_cutover: 2027-03-31",
        "acceptance_cutover: 2027-03-31\nacceptance_cutover_review: R-2026-001", 1),
        encoding="utf-8")

    report = core.check_solution(root)
    assert report["overall"] == "FAIL"
    assert [e["code"] for e in report["errors"]] == [
        "acceptance_cutover_review_malformed"]
    assert any(c["status"] == "FAIL"
               and "acceptance_cutover_review_malformed" in c["detail"]
               for c in report["checks"])

    # CLI 面：exit 1（不是 exit 2）、stdout 是合法 JSON。
    script = tool_copy(tmp_path, "0.3.0")
    res = run_cli(root, "--root", str(root), "check", "--json", script=script)
    assert res.returncode == 1, (res.returncode, res.stdout, res.stderr)
    payload = json.loads(res.stdout)
    assert payload["errors"][0]["code"] == "acceptance_cutover_review_malformed"


def test_b_late_cutover_without_review_fails_unreviewed(
        tmp_path: Path, monkeypatch) -> None:
    """V-20⑥：晚于默认切点且无 review ⇒ `acceptance_cutover_unreviewed`；两码互斥。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    path = root / core.MANIFEST_NAME
    path.write_text(path.read_text(encoding="utf-8").replace(
        "acceptance_cutover: 2027-03-31", "acceptance_cutover: 2027-04-15", 1),
        encoding="utf-8")

    report = core.check_solution(root)
    assert report["overall"] == "FAIL"
    assert [e["code"] for e in report["errors"]] == ["acceptance_cutover_unreviewed"]

    # 早于/等于默认：即使没有 review 也不报。
    path.write_text(path.read_text(encoding="utf-8").replace(
        "acceptance_cutover: 2027-04-15", "acceptance_cutover: 2027-03-31", 1),
        encoding="utf-8")
    assert "acceptance_cutover_unreviewed" not in [
        e["code"] for e in core.check_solution(root)["errors"]]

    # 晚切点 + 坏形态 ⇒ 只报 malformed（空值不落 malformed，形态坏不再算缺 review）。
    path.write_text(path.read_text(encoding="utf-8").replace(
        "acceptance_cutover: 2027-03-31",
        "acceptance_cutover: 2027-04-15\nacceptance_cutover_review: R-2026-001", 1),
        encoding="utf-8")
    codes = [e["code"] for e in core.check_solution(root)["errors"]]
    assert codes == ["acceptance_cutover_review_malformed"], codes

    # 晚切点 + 合法 review ⇒ 只存档，不报 unreviewed。
    path.write_text(path.read_text(encoding="utf-8").replace(
        "acceptance_cutover_review: R-2026-001",
        "acceptance_cutover_review: REVIEW-20261111-01", 1), encoding="utf-8")
    assert core.check_solution(root)["errors"] == []

    script = tool_copy(tmp_path, "0.3.0")
    path.write_text(path.read_text(encoding="utf-8").replace(
        "\nacceptance_cutover_review: REVIEW-20261111-01", "", 1), encoding="utf-8")
    res = run_cli(root, "--root", str(root), "check", "--json", script=script)
    assert res.returncode == 1, (res.returncode, res.stdout, res.stderr)
    assert json.loads(res.stdout)["errors"][0]["code"] == "acceptance_cutover_unreviewed"


def test_b_check_report_carries_schema_v2_shape(
        tmp_path: Path, monkeypatch) -> None:
    """RFC §5.2：`schema_version: 2` + `warnings` / `info` / `downgrades` / `not_run` 齐备。"""
    stub_reader_version(monkeypatch, tmp_path)
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)

    report = core.check_solution(root)
    assert report["schema_version"] == 2
    for key in ("errors", "warnings", "info", "downgrades", "not_run"):
        assert key in report, key
    assert report["warnings"] == []
    # init 写完锁但未提交 ⇒ ⓪-1 可见 INFO（不进 errors/warnings、不改 exit）。
    assert [i["code"] for i in report["info"]] == ["lock_history_empty"]
    assert report["downgrades"] == [] and report["not_run"] == []

    script = tool_copy(tmp_path, "0.3.0")
    res = run_cli(root, "--root", str(root), "check", "--json", script=script)
    payload = json.loads(res.stdout)
    for key in ("schema_version", "errors", "warnings", "info",
                "downgrades", "not_run"):
        assert key in payload, key
    assert payload["schema_version"] == 2


def test_b_downgrade_entry_uses_note_not_detail(tmp_path: Path) -> None:
    """`downgrades[]` 项字段是 `note`（不是 `detail`）。"""
    root = make_repo(tmp_path / "root")
    data = {"definition": {"domain": "solution",
                           "path": "product/facts/solution-facts.md"}}
    lock = {"schema_version": 2,
            "definition": {"commit": "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef"}}
    rows: list[dict] = []
    downgrades: list[dict] = []
    core._check_definition_lock(
        root, data, lock, lambda n, s, d: rows.append({"status": s}),
        allow_unverifiable=True, downgrades=downgrades)
    assert rows[-1]["status"] == "WARN"
    assert downgrades[0]["code"] == "definition_commit_unverifiable"
    assert downgrades[0]["scope"] == "definition_source"
    assert "note" in downgrades[0] and "detail" not in downgrades[0]


def test_b_downgrade_sort_uses_scope_before_path() -> None:
    """冻结基线 §5.2：`downgrades[]` 排序键是 `(code, scope, path)`，不是 `(code, path, scope)`。"""
    downgrades = [
        {"code": "reader_version", "scope": "reader_version", "path": "a.md"},
        {"code": "reader_version", "scope": "card_absent", "path": "z.md"},
    ]
    core._sort_report_arrays([], [], [], downgrades)
    assert [i["scope"] for i in downgrades] == ["card_absent", "reader_version"]


def test_b_current_lock_non_blob_is_lock_unparsable_and_short_circuits(
        tmp_path: Path, monkeypatch) -> None:
    """V-24 当前侧（独立夹具）：当前锁是 symlink ⇒ `lock_unparsable`，不读历史。"""
    import os

    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    (root / "real.json").write_text('{"schema_version": 2}', encoding="utf-8")
    os.remove(root / core.LOCK_NAME)
    os.symlink("real.json", root / core.LOCK_NAME)

    def _must_not_read_history(*_a, **_kw):
        raise AssertionError("⓪-0 一红必须短路，不得读历史")

    monkeypatch.setattr(core, "iter_lock_history", _must_not_read_history)
    report = core.check_solution(root)
    assert report["overall"] == "FAIL"
    assert [e["code"] for e in report["errors"]] == ["lock_unparsable"]
    assert report["not_run"] == core.NOT_RUN_SEGMENTS


def test_b_history_non_blob_is_lock_history_unparsable(tmp_path: Path) -> None:
    """V-24 历史侧（独立夹具）：历史版本是 symlink ⇒ `lock_history_unparsable`。

    当前锁必须合法，否则会先撞 ⓪-0（两条夹具不写成同一运行双报）。
    """
    import os

    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    good = (root / core.LOCK_NAME).read_text(encoding="utf-8")

    # c1：历史版本是 symlink（non_blob）。
    (root / "real.json").write_text('{"schema_version": 2}', encoding="utf-8")
    os.remove(root / core.LOCK_NAME)
    os.symlink("real.json", root / core.LOCK_NAME)
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "bad")
    # c2：当前锁恢复成普通文件。
    os.remove(root / core.LOCK_NAME)
    (root / core.LOCK_NAME).write_text(good, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "good")

    report = core.check_solution(root)
    assert report["overall"] == "FAIL"
    assert [e["code"] for e in report["errors"]] == ["lock_history_unparsable"]
    assert report["not_run"] == core.NOT_RUN_SEGMENTS


def test_b_lock_info_codes_are_mutually_exclusive(tmp_path: Path) -> None:
    """`lock_missing` / `lock_tracked_but_deleted` / `lock_history_empty` 三码互斥。"""
    def fresh(name: str) -> Path:
        root = make_repo(tmp_path / name)
        make_repo(root / "web")
        core.init_solution(root, "demo", [("web", "web", "frontend")],
                           install=False)
        return root

    # 从未有过锁：删掉 init 产物、且历史里没有锁。
    missing = fresh("missing")
    (missing / core.LOCK_NAME).unlink()
    codes = [i["code"] for i in core.check_solution(missing)["info"]]
    assert codes == ["lock_missing"], codes

    # 提交过锁、又提交删除（HEAD 无锁）⇒ tracked_but_deleted。
    deleted = fresh("deleted")
    git(deleted, "add", "-A")
    git(deleted, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "lock")
    (deleted / core.LOCK_NAME).unlink()
    git(deleted, "add", "-A")
    git(deleted, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "rm")
    codes = [i["code"] for i in core.check_solution(deleted)["info"]]
    assert codes == ["lock_tracked_but_deleted"], codes

    # 锁在但从未提交 ⇒ lock_history_empty（与上面两码互斥）。
    untracked = fresh("untracked")
    codes = [i["code"] for i in core.check_solution(untracked)["info"]]
    assert codes == ["lock_history_empty"], codes


_AUTH_PRD = ('---\ndomain: "auth"\ndate: "2026-11-12"\n---\n\n'
             "# auth\n\n| AC ID | 描述 |\n|---|---|\n| AC-AUTH-001 | 登录 |\n")


def test_b_definition_path_accepts_single_non_default_prd(tmp_path: Path) -> None:
    """B 批 §4.1：单份非默认名 `auth-facts.md` 可被自动探测并写进 definition。"""
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    write_v1_manifest(root)
    (root / "product" / "facts" / "solution-facts.md").unlink()
    (root / "product" / "facts" / "auth-facts.md").write_text(_AUTH_PRD, encoding="utf-8")

    core.migrate_manifest(root, to=2)
    (root / ".atlas").mkdir(exist_ok=True)
    (root / ".atlas" / "VERSION").write_text("0.3.0\n", encoding="utf-8")
    data = core.load_manifest(root)
    assert data["definition"]["path"] == "product/facts/auth-facts.md"
    assert data["definition"]["domain"] == "auth"


def test_b_definition_path_multiple_candidates_need_flag(tmp_path: Path) -> None:
    """多份候选且未给 `--definition-path` ⇒ 拒绝并列出候选；给了才落盘。"""
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    core.init_solution(root, "demo", [("web", "web", "frontend")], install=False)
    write_v1_manifest(root)
    (root / "product" / "facts" / "auth-facts.md").write_text(_AUTH_PRD, encoding="utf-8")
    before = (root / core.MANIFEST_NAME).read_bytes()

    with pytest.raises(core.SolutionError) as exc:
        core.migrate_manifest(root, to=2)
    msg = str(exc.value)
    assert "多个域级产品事实" in msg and "auth-facts.md" in msg
    assert "--definition-path" in msg
    assert (root / core.MANIFEST_NAME).read_bytes() == before

    core.migrate_manifest(root, to=2, definition_path="product/facts/auth-facts.md")
    (root / ".atlas").mkdir(exist_ok=True)
    (root / ".atlas" / "VERSION").write_text("0.3.0\n", encoding="utf-8")
    assert core.load_manifest(root)["definition"]["path"] == \
        "product/facts/auth-facts.md"


def test_b_definition_path_rejects_outside_prd_dir(tmp_path: Path) -> None:
    """definition.path 必须落在 `<assets_root>/prd/` 且以 `-facts.md` 结尾。"""
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    path = root / core.MANIFEST_NAME

    def write_with(bad: str) -> None:
        path.write_text(
            "version: 2\nsolution: demo\nmode: federated\n"
            f"definition:\n  domain: auth\n  path: {bad}\n"
            "acceptance_cutover: 2027-03-31\nmembers:\n"
            "  - name: web\n    path: web\n    assets: member\n",
            encoding="utf-8")

    for bad in ("product/auth-facts.md", "docs/auth-facts.md",
                "product/facts/auth.md"):
        write_with(bad)
        with pytest.raises(core.SolutionError, match="definition_path_unsupported"):
            core.load_manifest(root)

    # `..` 在更早的相对路径层就被拒（不是 definition_path_unsupported）。
    write_with("product/facts/../auth-facts.md")
    with pytest.raises(core.SolutionError, match="拒绝绝对路径与"):
        core.load_manifest(root)


def test_b_internal_error_is_exit2_with_json_and_full_not_run(
        tmp_path: Path, monkeypatch, capsys) -> None:
    """RFC §3.2 第 4 层：未知异常 ⇒ exit 2 + 合法 JSON + `not_run[]` 完整六项。"""
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")

    class _CoreProxy:
        """CLI 内部用 `_load_solution()` 取 core；代理一层以便只替换 `check_solution`。"""

        def __init__(self, real):
            self._real = real

        def __getattr__(self, name):
            return getattr(self._real, name)

    proxy = _CoreProxy(core)
    monkeypatch.setattr(cli, "_load_solution", lambda: proxy)

    def boom(*_a, **_kw):
        raise RuntimeError("boom in check")

    proxy.check_solution = boom
    rc = cli.main(["--root", str(root), "check", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert payload["schema_version"] == 2
    assert payload["ok"] is False
    assert payload["errors"][0]["code"] == "internal_error"
    assert payload["not_run"] == [
        "root_history_check", "root_v1_check", "root_changed_check",
        "path_level", "state_level", "chain_level"]

    # 分层：`SolutionError` 仍 exit 2 且不产 JSON（用法错误同理）。
    def bad(*_a, **_kw):
        raise core.SolutionError("manifest_field_unknown: 清单未知顶层键: x")

    proxy.check_solution = bad
    rc = cli.main(["--root", str(root), "check", "--json"])
    captured = capsys.readouterr()
    assert rc == 2
    assert captured.out.strip() == ""
    assert "manifest_field_unknown" in captured.err


def test_b_migrate_review_conflict_refuses_and_same_value_not_rewritten(
        tmp_path: Path, monkeypatch) -> None:
    """migrate：已有不同 review ⇒ 拒覆盖；已有相同 review ⇒ 不重复写。"""
    mig = tmp_path / "mig"
    mig.mkdir()
    v1 = _v1_manifest_root(mig, monkeypatch)
    (v1 / "product" / "facts").mkdir(parents=True)
    (v1 / "product" / "facts" / "solution-facts.md").write_text(
        "---\ndomain: \"solution\"\n---\n\n# solution\n", encoding="utf-8")
    path = v1 / core.MANIFEST_NAME
    path.write_text(path.read_text(encoding="utf-8")
                    + "acceptance_cutover_review: REVIEW-20261118-03\n",
                    encoding="utf-8")

    before = path.read_bytes()
    with pytest.raises(core.SolutionError, match="不覆盖"):
        core.migrate_manifest(v1, cutover="2027-05-15",
                              anchor_review="REVIEW-20261119-01")
    assert path.read_bytes() == before

    result = core.migrate_manifest(v1, anchor_review="REVIEW-20261118-03")
    text = path.read_text(encoding="utf-8")
    assert text.count("acceptance_cutover_review:") == 1
    assert "acceptance_cutover_review: REVIEW-20261118-03" in text
    assert "acceptance_cutover_review" not in result["added"]


def test_b_v1_init_rejects_anchor_review_without_v2(
        tmp_path: Path, monkeypatch) -> None:
    """v1 路径（reader <0.4.0）显式 `--anchor-review` ⇒ 抛错拒绝、不写文件。"""
    stub_reader_version(monkeypatch, tmp_path, "0.3.0")
    root = make_repo(tmp_path / "root")
    make_repo(root / "web")
    with pytest.raises(core.SolutionError, match="需要 0.4.0 清单"):
        core.init_solution(root, "demo", [("web", "web", "frontend")],
                           install=False, anchor_review="REVIEW-20261111-01")
    assert not (root / core.MANIFEST_NAME).exists()
    assert not (root / core.CONFIG_NAME).exists()


def test_b_prd_schema_too_low_fails_in_check(tmp_path: Path, monkeypatch) -> None:
    """定义源 front matter 的 `prd_schema` 降到 1 ⇒ `solution check` 的「PRD 证据列」行 FAIL。

    基线（档位 2）这一行只有 PASS；判据不依赖发布日锚点，任何运行都不出现
    `prd_schema_gate_unarmed`。
    """
    root = _refreshed_root(tmp_path, monkeypatch)
    prd = root / "product" / "facts" / "solution-facts.md"
    original = prd.read_text(encoding="utf-8")

    def evidence_rows() -> list[dict]:
        return [c for c in core.check_solution(root)["checks"]
                if c["check"] == "PRD 证据列"]

    baseline = evidence_rows()
    assert baseline and all(r["status"] == "PASS" for r in baseline), baseline

    assert original.count("prd_schema: 2\n") == 1
    prd.write_text(original.replace("prd_schema: 2\n", "prd_schema: 1\n"),
                   encoding="utf-8")
    assert prd.read_text(encoding="utf-8") != original
    rows = evidence_rows()
    assert len(rows) == 1 and rows[0]["status"] == "FAIL", rows
    assert "prd_schema_too_low" in rows[0]["detail"]
    assert not [c for c in core.check_solution(root)["checks"]
                if "prd_schema_gate_unarmed" in c["detail"]]

    prd.write_text(original, encoding="utf-8")
    assert prd.read_text(encoding="utf-8") == original
    assert all(r["status"] == "PASS" for r in evidence_rows())


def test_b_shallow_repo_is_chain_unverifiable_hard_fail(
        tmp_path: Path, monkeypatch) -> None:
    """shallow / partial 一律 hard FAIL：`--allow-unverifiable-chain` 不降这一支。"""
    stub_reader_version(monkeypatch, tmp_path)
    src = make_repo(tmp_path / "src")
    make_repo(src / "web")
    core.init_solution(src, "demo", [("web", "web", "frontend")], install=False)
    commit_root(src, core.MANIFEST_NAME, core.CONFIG_NAME, "product")
    core.write_lock(src, core.load_manifest(src), require_clean=True)
    commit_root(src, core.LOCK_NAME)

    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{src}", str(shallow)],
                   check=True, capture_output=True, text=True, env=_git_env())
    for allow in (False, True):
        report = core.check_solution(shallow, allow_unverifiable_chain=allow)
        rows = [c for c in report["checks"] if "chain_unverifiable" in c["detail"]]
        assert len(rows) == 1, report["checks"]
        assert rows[0]["status"] == "FAIL", (allow, rows[0])


def test_b_requirements_digest_matches_golden_vector() -> None:
    """RFC §1.1 第 8 条 golden vector：换序列化器/换排序 ⇒ 必红。"""
    data = {"requirements": [{
        "id": "REQ-001", "member": "backend",
        "acs": ["AC-SOLUTION-001", "AC-AUTH-012"],
        "case_ids": ["E2E-AUTH-001"],
    }]}
    assert core.requirements_digest(data) == (
        "45ef0f9a94ee9f118f5254caf69fdb4b14667483b8f7023cfb90ffe3386afdd1")


def test_b_waiver_baseline_digest_matches_golden_vector() -> None:
    """§1.1 8-b golden vector：输入顺序不影响摘要（码位升序）。"""
    assert core.waiver_baseline_digest(["REQ-002", "REQ-001"]) == (
        "f1da37a34aac137ff962018a1d6295ca20057c682576bad646e06ac950dde527")


def test_b_lock_writes_digests_and_freezes_waiver_baseline(
        tmp_path: Path, monkeypatch) -> None:
    """首锁写实际 requirements 摘要、waiver 写 null；null→值只在首次非空集合。"""
    stub_reader_version(monkeypatch, tmp_path, "0.4.0")
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    data = core.load_manifest(tmp_path)
    core.write_lock(tmp_path, data)

    lock = _lock_bytes(tmp_path)
    assert lock["requirements_digest"] == core.requirements_digest(data)
    # 首锁不拿空集占位（v43/重要 1）：null = 尚未建立基线。
    assert lock["waiver_baseline_digest"] is None
    assert "waiver_baseline_digest" in lock

    # 需求变了：已有 requirements_digest 原样保留（漂移归 `manifest_drift`）。
    data2 = dict(data)
    data2["requirements"] = data["requirements"] + [{
        "id": "REQ-009", "member": "web", "acs": ["AC-SOLUTION-009"],
        "case_ids": [], "cross_repo_e2e": None,
    }]
    assert core.requirements_digest(data2) != lock["requirements_digest"]
    assert core.lock_payload(tmp_path, data2)["requirements_digest"] == \
        lock["requirements_digest"]

    # 首次观察到非空可豁免集合 ⇒ null → 值（唯一合法写入点）。
    waiver = tmp_path / "product" / "facts" / "ac-crosswalk-waivers.md"
    waiver.write_text(
        "| 需求 | owner | due | review |\n|---|---|---|---|\n"
        "| REQ-001 | @a | 2027-01-01 | REVIEW-20261111-01 |\n", encoding="utf-8")
    first = core.lock_payload(tmp_path, data2)
    assert first["waiver_baseline_digest"] == core.waiver_baseline_digest(["REQ-001"])
    core.write_lock(tmp_path, data2)

    # 集合再变：不得静默改写（保留旧基线，差异交 C 批 `waiver_baseline_drift`）。
    waiver.write_text(
        "| 需求 | owner | due | review |\n|---|---|---|---|\n"
        "| REQ-001 | @a | 2027-01-01 | REVIEW-20261111-01 |\n"
        "| REQ-002 | @a | 2027-01-01 | REVIEW-20261112-02 |\n", encoding="utf-8")
    again = core.lock_payload(tmp_path, data2)
    assert again["waiver_baseline_digest"] == core.waiver_baseline_digest(["REQ-001"])


def _commit_lock(root: Path) -> None:
    if not (root / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=_git_env())
    git(root, "add", core.LOCK_NAME)
    git(root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "lock")


def test_b_manifest_digest_removed_when_history_had_value(
        tmp_path: Path, monkeypatch) -> None:
    """B-0：锁历史含非 null 摘要、当前锁改成 null ⇒ `manifest_digest_removed`。"""
    stub_reader_version(monkeypatch, tmp_path, "0.4.0")
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    data = core.load_manifest(tmp_path)
    core.write_lock(tmp_path, data)
    _commit_lock(tmp_path)

    payload = _lock_bytes(tmp_path)
    payload["requirements_digest"] = None
    _write_lock_json(tmp_path, payload)
    report = core.check_solution(tmp_path)
    assert "manifest_digest_removed" in [e["code"] for e in report["errors"]]
    err = next(e for e in report["errors"] if e["code"] == "manifest_digest_removed")
    assert err["detail"]["field"] == "requirements_digest"


def test_b_manifest_rollback_suppresses_digest_removed(
        tmp_path: Path, monkeypatch) -> None:
    """B-0：`prd_version` 递减直判回滚，且抑制另两码（同一运行只报一个）。"""
    stub_reader_version(monkeypatch, tmp_path, "0.4.0")
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    data = core.load_manifest(tmp_path)
    core.write_lock(tmp_path, data)

    payload = _lock_bytes(tmp_path)
    payload["definition"] = dict(payload["definition"], prd_version=5)
    _write_lock_json(tmp_path, payload)
    _commit_lock(tmp_path)

    payload["definition"] = dict(payload["definition"], prd_version=3)
    payload["requirements_digest"] = None
    payload["waiver_baseline_digest"] = None
    _write_lock_json(tmp_path, payload)
    report = core.check_solution(tmp_path)
    codes = [e["code"] for e in report["errors"]]
    assert "manifest_rollback" in codes
    assert "manifest_digest_removed" not in codes
    err = next(e for e in report["errors"] if e["code"] == "manifest_rollback")
    assert err["detail"]["prd_version"] == {"current": 3, "max": 5}


def test_b_waiver_baseline_drift_read_side(tmp_path: Path, monkeypatch) -> None:
    """C 码读侧就位：基线非 null 且集合重算不等 ⇒ `waiver_baseline_drift`；
    `null` 基线不判（尚未建立），缺豁免文件按空集。"""
    stub_reader_version(monkeypatch, tmp_path, "0.4.0")
    make_repo(tmp_path / "web")
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    data = core.load_manifest(tmp_path)
    core.write_lock(tmp_path, data)

    payload = _lock_bytes(tmp_path)
    payload["waiver_baseline_digest"] = core.waiver_baseline_digest(["REQ-001"])
    _write_lock_json(tmp_path, payload)
    report = core.check_solution(tmp_path)
    assert "waiver_baseline_drift" in [e["code"] for e in report["errors"]]

    payload["waiver_baseline_digest"] = None
    _write_lock_json(tmp_path, payload)
    report = core.check_solution(tmp_path)
    assert "waiver_baseline_drift" not in [e["code"] for e in report["errors"]]


def _m480_member_meta(member: Path, baseline: dict) -> Path:
    """成员仓结构事实 `_meta.json`（D4 观测面的唯一来源）。"""
    meta = member / ".atlas" / "spec" / "structure" / "_meta.json"
    meta.parent.mkdir(parents=True, exist_ok=True)
    meta.write_text(json.dumps({"baseline": baseline}), encoding="utf-8")
    return meta


def test_m480_member_baseline_digest_drift_reports_compared_key(tmp_path: Path) -> None:
    """M480（D4 双键）：摘要变、commit 不变 ⇒ 报漂移，且文案打印实际比较的键。"""
    member = make_repo(tmp_path / "web")
    meta = _m480_member_meta(member, {"commit": "a" * 40, "index_digest": "d" * 64})
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    meta.write_text(json.dumps({"baseline": {"commit": "a" * 40,
                                            "index_digest": "e" * 64}}),
                    encoding="utf-8")
    res = core.check_solution(tmp_path)
    hits = [c for c in res["checks"] if "baseline 漂移" in c["detail"]]
    assert hits, [c["detail"] for c in res["checks"]]
    assert "atlas_baseline_digest" in hits[0]["detail"], hits[0]["detail"]


def test_m480_old_lock_without_digest_and_meta_without_digest_stays_quiet(
        tmp_path: Path) -> None:
    """反向①：旧锁（无摘要键）+ meta 无摘要 ⇒ 不报，锁也不新增摘要键。"""
    member = make_repo(tmp_path / "web")
    _m480_member_meta(member, {"commit": "a" * 40})
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    lock = core.read_lock(tmp_path)
    assert lock is not None
    assert lock["members"][0]["atlas_baseline"] == "a" * 40
    assert "atlas_baseline_digest" not in lock["members"][0], lock["members"][0]
    res = core.check_solution(tmp_path)
    assert not [c for c in res["checks"] if "baseline 漂移" in c["detail"]]


def test_m480_new_lock_with_digest_but_meta_digest_gone_stays_quiet(
        tmp_path: Path) -> None:
    """反向②：新锁（有摘要键）+ meta 摘要消失 ⇒ 回退比 commit，不报。"""
    member = make_repo(tmp_path / "web")
    meta = _m480_member_meta(member, {"commit": "a" * 40, "index_digest": "d" * 64})
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    assert core.read_lock(tmp_path)["members"][0]["atlas_baseline_digest"] == "d" * 64
    meta.write_text(json.dumps({"baseline": {"commit": "a" * 40}}), encoding="utf-8")
    res = core.check_solution(tmp_path)
    assert not [c for c in res["checks"] if "baseline 漂移" in c["detail"]]


def test_m480_invalid_digest_is_not_written_to_lock(tmp_path: Path) -> None:
    """摘要非法（空串 / 非字符串）⇒ 不写摘要键，锁保持旧形状。"""
    member = make_repo(tmp_path / "web")
    meta = _m480_member_meta(member, {"commit": "a" * 40, "index_digest": ""})
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    assert "atlas_baseline_digest" not in core.read_lock(tmp_path)["members"][0]
    for invalid in [123, "garbage", "z" * 64]:
        meta.write_text(json.dumps({"baseline": {"commit": "a" * 40,
                                                "index_digest": invalid}}), encoding="utf-8")
        core.write_lock(tmp_path, core.load_manifest(tmp_path))
        assert "atlas_baseline_digest" not in core.read_lock(tmp_path)["members"][0]


def test_m480_lock_with_digest_key_roundtrips_without_unknown_key_fail(
        tmp_path: Path) -> None:
    """回环：写入含摘要键的锁后再跑 check，不因未知键 / 锁解析 FAIL。"""
    member = make_repo(tmp_path / "web")
    _m480_member_meta(member, {"commit": "a" * 40, "index_digest": "d" * 64})
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    lock = core.read_lock(tmp_path)
    assert lock is not None and lock["members"][0]["atlas_baseline_digest"] == "d" * 64
    res = core.check_solution(tmp_path)
    fails = [c["detail"] for c in res["checks"] if c["status"] == "FAIL"]
    assert not any("未知键" in d for d in fails), fails
    assert not any("锁解析" in d for d in fails), fails
    assert not [c for c in res["checks"] if "baseline 漂移" in c["detail"]]


def test_m480_digest_drift_is_fail_under_strict(tmp_path: Path) -> None:
    """strict 下摘要漂移是 FAIL（与 commit 漂移同档）。"""
    member = make_repo(tmp_path / "web")
    meta = _m480_member_meta(member, {"commit": "a" * 40, "index_digest": "d" * 64})
    core.init_solution(tmp_path, "demo", [("web", "web", "frontend")], install=False)
    core.write_lock(tmp_path, core.load_manifest(tmp_path))
    meta.write_text(json.dumps({"baseline": {"commit": "a" * 40,
                                            "index_digest": "e" * 64}}),
                    encoding="utf-8")
    res = core.check_solution(tmp_path, strict=True)
    hits = [c for c in res["checks"] if "baseline 漂移" in c["detail"]]
    assert hits, [c["detail"] for c in res["checks"]]
    assert hits[0]["status"] == "FAIL", hits[0]
