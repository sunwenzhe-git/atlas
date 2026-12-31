#!/usr/bin/env python3
"""Atlas 一键推送与发版自动化工具（Atlas Release & Publish Automation）。

封装并固化《推送与发版机械规范》（release-publish-conventions）：
1. 代理检查：默认检测并应用 7897 本地代理，保证 GitHub 联通；
2. 真实版本推导：以 npm registry dist-tags + git tag 为唯一真相源，杜绝跳号事故；
3. 测试门禁：默认与 CI 同判据按批次改动挑测试（`preflight.py --base <上个发布 tag>`），
   `--full-tests` 强制全量 pytest；
4. 多处版本落点同步：package.json, README.md(双连字符), docs config, CHANGELOG；
   guide changelog 由根 CHANGELOG 生成镜像（不再手写第二份）；
   发版提交白名单：chore(release) 提交只准含版本落点，夹带即拒（含手工预制提交旁路）；
5. Git 提交、打 Tag、推送；默认由 tag 触发 GitHub Actions「Publish to npm」用 npm
   Trusted Publishing（OIDC）发布并补建 Release——无需 npm token；--local-publish
   保留旧的本机直接发布通道（需要 npm 登录/令牌）。NPM 发布带 --tag beta + latest dist-tag；
6. 轮询并验证 npm registry 异步生效状态。

用法：
  python3 scripts/release.py --status      # 只读诊断当前本地与远端/npm 状态
  python3 scripts/release.py --check       # 运行测试并验证版本计算（不写盘、不发布）
  python3 scripts/release.py               # 交互式执行完整发布流程
  python3 scripts/release.py --auto        # 全自动执行发布
  python3 scripts/release.py --auto --full-tests  # 全自动发布 + 强制全量回归
  python3 scripts/release.py --version 0.2.0-beta.2  # 指定目标版本号发布
  python3 scripts/release.py --publish-only 0.5.0-beta.1  # CI 红后修复续跑：跳到打 tag/发布
"""

from __future__ import annotations

import argparse
import datetime
import difflib
import email.utils
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

PKG_NAME = "atlas-project-harness"
DEFAULT_PROXY_PORT = 7897
PROXY_URL = f"http://127.0.0.1:{DEFAULT_PROXY_PORT}"
DEFAULT_REPO_SLUG = "sunwenzhe-git/atlas"
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from _support.win_compat import ensure_utf8_stdio  # noqa: E402

# 发版提交白名单（2026-11-21 复盘 R5：`787dd42` 经「手工预制发版提交 → 复用现有提交」
# 旁路夹带 install.py / golden 重录 / specs 共 20 文件；10-25 的杂改动守卫只查工作树，
# 查不到已提交内容）。判据 = 发版 chore 提交的文件集 ⊆ 版本落点；**不带逃生口**——
# 真要夹带的改动先单独提交，永远可行；逃生口会被常态化（复盘 P2 失效条件）。
VERSION_TARGETS = frozenset({
    "package.json",
    "README.md",
    "docs/.vitepress/config.mts",
    "docs/map/index.md",
    "docs/map/atlas-map.html",
    "CHANGELOG.md",
    "docs/guide/changelog.md",
})
RELEASE_COMMIT_PREFIX = "chore(release):"

# 版本同步后必须复检的版本敏感集：这些用例的断言或夹具随 package.json 版本跨门槛而变
# （2026-12-07 v0.5.0-beta.1 事故：本地测试跑在旧版本上假绿，升版后 CI 才红）。
VERSION_SENSITIVE_TESTS = (
    "tests/test_canonical_consistency.py",
    "tests/test_cli_commands.py",
    "tests/test_atlas_solution.py",
    "tests/test_release_gate.py",
)
CI_POLL_INTERVAL_SEC = 15
CI_POLL_TIMEOUT_SEC = 900
# 90min job + queue_budget + buffer = 10800s，可用 ATLAS_CI_TIMEOUT_SEC 覆盖
CI_FULL_POLL_TIMEOUT_SEC = 10800
CI_DISPATCH_FIND_TIMEOUT_SEC = 180

# 发版必须真实出现并通过的测试 job（与 .github/workflows/tests.yml 的 name: 逐字一致；
# test_release_gate 解析该文件交叉校验，改名时提交即红）。
# 2026-12-24 去 macOS 轨（D238）：GitHub 托管 macos-15 排队常取消 + 维护者本机即 macOS
# （本地 ATLAS_TEST_ENV=macos 全量覆盖）⇒ CI 三轨（POSIX + Windows ×2）。
REQUIRED_CI_JOBS = (
    "POSIX batch preflight",
    "Windows smoke (Git Bash / CLI)",
    "Windows native (PowerShell, no bash)",
)
CI_BAD_CONCLUSIONS = {
    "failure",
    "cancelled",
    "timed_out",
    "action_required",
    "startup_failure",
}
EXPECTED_FULL_ARTIFACTS: dict[str, tuple[str, str]] = {
    "posix": ("POSIX batch preflight", "ubuntu-posix"),
    "windows": ("Windows smoke (Git Bash / CLI)", "windows-git-bash"),
    "windows-native": ("Windows native (PowerShell, no bash)", "windows-native"),
}
REQUIRED_WORKFLOW_PUSH_RUNS: tuple[tuple[str, str], ...] = (
    (".github/workflows/tests.yml", "push"),
    (".github/workflows/deploy.yml", "push"),
)

# RFC-20261231-03 G/P8：发版前只读检查装配快照候选（隔离 detached worktree 录制）。
GOLDEN_SNAPSHOT_DIR_REL = Path("proposals") / "RFC-20261103-04-installer-golden"
GOLDEN_HARNESS_REL = GOLDEN_SNAPSHOT_DIR_REL / "harness.py"
GOLDEN_SCENARIO_NAMES = ("fresh", "update", "dry-run-fresh", "guard-dirty",
                         "guard-untracked", "ablation-active", "invalid-config", "missing-layout")


class GoldenPreflightError(RuntimeError):
    """发版前装配快照只读前置失败（基线缺失/不一致/录制或清理异常）。"""


def get_ci_poll_timeout_sec() -> int:
    """读取发版全量 CI 等待超时（秒），默认 10800s，可用 ATLAS_CI_TIMEOUT_SEC 覆盖。"""
    raw = os.environ.get("ATLAS_CI_TIMEOUT_SEC", "").strip()
    if not raw:
        return CI_FULL_POLL_TIMEOUT_SEC
    val = int(raw)
    if val <= 0:
        raise ValueError(f"ATLAS_CI_TIMEOUT_SEC 必须为正整数，收到：{raw!r}")
    return val


def ci_gate_verdict(
    runs: list[dict],
    required_jobs: tuple[str, ...] = REQUIRED_CI_JOBS,
) -> tuple[str, str]:
    """CI 闸三值：`bad` / `waiting` / `green`（`runs` = jobs 或 check-runs 列表）。

    - 任一 job 结论落在 `CI_BAD_CONCLUSIONS` ⇒ bad（含非必需 job：Deploy 红仍拦）；
    - 必需 job 重名（>1 条）⇒ bad；
    - 必需 job 缺失 ⇒ waiting（点名缺失项，首轮即出声）；
    - 必需 job 未完成或结论非 success（含 skipped/neutral）⇒ waiting / bad；
    - 非必需 job 进行中 ⇒ waiting；已完成 neutral/skipped ⇒ 放行；
    - 其余 ⇒ green。
    """
    counts = Counter(str(r.get("name") or "") for r in runs)
    dups = sorted(name for name in required_jobs if counts[name] > 1)
    if dups:
        return "bad", "必需检查重名：" + ", ".join(dups)

    names = {str(r.get("name") or ""): r for r in runs}
    bad = [
        str(r.get("name") or "<unnamed>")
        for r in runs
        if r.get("status") == "completed" and r.get("conclusion") in CI_BAD_CONCLUSIONS
    ]
    if bad:
        return "bad", "结论失败：" + ", ".join(sorted(bad))
    missing = [name for name in required_jobs if name not in names]
    if missing:
        return "waiting", "缺少必需检查：" + ", ".join(missing)
    unfinished = [
        name for name in required_jobs if names[name].get("status") != "completed"
    ]
    if unfinished:
        return "waiting", "必需检查进行中：" + ", ".join(unfinished)
    not_green = [
        name for name in required_jobs if names[name].get("conclusion") != "success"
    ]
    if not_green:
        return "bad", "必需检查未通过：" + ", ".join(not_green)
    in_progress_other = [
        str(r.get("name") or "<unnamed>")
        for r in runs
        if r.get("status") != "completed" and str(r.get("name") or "") not in set(required_jobs)
    ]
    if in_progress_other:
        return "waiting", "非必需检查进行中：" + ", ".join(sorted(in_progress_other))
    return "green", ""


def check_release_commit_scope(root: Path = ROOT_DIR, commit: str = "HEAD") -> None:
    """被 tag 的发版提交不得夹带版本落点之外的文件（bisect / 单点回滚能力）。

    只对 subject 以 `chore(release):` 开头的提交生效：维护者手工预制发版提交再复用
    发版（G1 的实际旁路）时，这里的检查在烧 535s 全量测试**之前**就把它拒掉；
    复用普通功能提交发版是既有路径，不在此判据内。
    """
    subject = run_cmd(["git", "log", "-1", "--format=%s", commit],
                      cwd=root, use_proxy=False).stdout.strip()
    if not subject.startswith(RELEASE_COMMIT_PREFIX):
        return
    files = [ln for ln in run_cmd(
        ["git", "show", "--name-only", "--format=", commit],
        cwd=root, use_proxy=False).stdout.splitlines() if ln.strip()]
    strays = [f for f in files if f not in VERSION_TARGETS]
    if strays:
        raise RuntimeError(
            f"发版提交 {commit} 夹带版本落点之外的文件（回滚/bisect 失效，复盘 R5）"
            "——请先拆成独立提交再发版:\n  " + "\n  ".join(strays[:10])
            + ("\n  …" if len(strays) > 10 else ""))


def is_proxy_alive(port: int = DEFAULT_PROXY_PORT) -> bool:
    """探测指定端口是否有本地代理服务在监听。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def get_proxy_env() -> dict[str, str]:
    """返回配置好网络代理的环境变量字典。"""
    env = os.environ.copy()
    if is_proxy_alive(DEFAULT_PROXY_PORT):
        env["http_proxy"] = PROXY_URL
        env["https_proxy"] = PROXY_URL
        env["ALL_PROXY"] = PROXY_URL
    return env


def run_cmd(
    cmd: list[str] | str,
    cwd: Path = ROOT_DIR,
    use_proxy: bool = False,
    check: bool = True,
    capture_output: bool = True,
) -> subprocess.CompletedProcess[str]:
    """运行命令行指令。"""
    env = get_proxy_env() if use_proxy else os.environ.copy()
    shell = isinstance(cmd, str)
    res = subprocess.run(
        cmd,
        cwd=str(cwd),
        env=env,
        shell=shell,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture_output,
    )
    if check and res.returncode != 0:
        cmd_str = cmd if isinstance(cmd, str) else " ".join(cmd)
        err_msg = res.stderr.strip() if res.stderr else res.stdout.strip()
        raise RuntimeError(f"命令执行失败 (code {res.returncode}):\n$ {cmd_str}\n{err_msg}")
    return res


def get_git_state() -> dict[str, any]:
    """获取 Git 分支、工作区及提交状态。"""
    # 尝试同步 fetch
    try:
        run_cmd("git fetch origin", use_proxy=True, check=False)
    except Exception:
        pass

    branch_res = run_cmd("git branch --show-current", check=False).stdout.strip()
    status_sb = run_cmd("git status -sb", check=False).stdout.strip()
    status_s = run_cmd("git status -s", check=False).stdout.strip()
    unpushed_commits = run_cmd(
        "git log origin/main..HEAD --oneline", check=False
    ).stdout.strip().splitlines()
    unpushed = [c for c in unpushed_commits if c.strip()]

    recent_tags = run_cmd(
        "git tag -l --sort=-v:refname", check=False
    ).stdout.strip().splitlines()
    latest_git_tag = recent_tags[0].strip() if recent_tags else ""

    return {
        "branch": branch_res or "main",
        "status_sb": status_sb,
        "dirty": bool(status_s),
        "unpushed": unpushed,
        "latest_git_tag": latest_git_tag,
    }


def get_npm_dist_tags() -> dict[str, str]:
    """从 npm 获取当前发布的 dist-tags。"""
    res = run_cmd(
        f"npm view {PKG_NAME} dist-tags --json", check=False, use_proxy=False
    )
    if res.returncode == 0 and res.stdout.strip():
        try:
            data = json.loads(res.stdout)
            if isinstance(data, list) and data:
                return data[0]
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    return {}


def parse_semver(ver: str) -> tuple[int, int, int, str, int]:
    """解析如 0.2.0-beta.1 形式的版本号。"""
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([a-zA-Z]+)\.(\d+))?$", ver.strip())
    if not m:
        return (0, 0, 0, "", 0)
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    prerelease = m.group(4) or ""
    pre_num = int(m.group(5)) if m.group(5) is not None else 0
    return (major, minor, patch, prerelease, pre_num)


def compute_next_beta_version(explicit_version: str | None = None) -> str:
    """严格以 npm 和 git tag 为基准计算顺延的下一个 beta 版本号。"""
    if explicit_version:
        clean = explicit_version.lstrip("v")
        if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-zA-Z]+\.\d+)?", clean):
            raise SystemExit(f"非法版本号：{explicit_version}（期望 vX.Y.Z 或 vX.Y.Z-beta.N）")
        return clean

    dist_tags = get_npm_dist_tags()
    npm_ver = dist_tags.get("latest") or dist_tags.get("beta") or ""

    # 2026-10-25 加固(beta.9 空号教训:三源瞬时不一致 ⇒ 顺延跳号,npm 不可补):
    # 真相源升级 = registry versions **全集**语义最大,再对 next 做防撞兜底。
    registry_versions: list[str] = []
    try:
        res = run_cmd(
            f"npm view {PKG_NAME} versions --json", check=False, use_proxy=False
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, list):
                registry_versions = [v for v in data if isinstance(v, str)]
    except Exception:
        pass

    pkg_json_path = ROOT_DIR / "package.json"
    pkg_ver = ""
    if pkg_json_path.exists():
        try:
            pkg_data = json.loads(pkg_json_path.read_text(encoding="utf-8"))
            pkg_ver = pkg_data.get("version", "")
        except Exception:
            pass

    git_state = get_git_state()
    git_tag_ver = git_state["latest_git_tag"].lstrip("v")

    # 取三者的最大版本作为当前真实版本
    versions = [v for v in [npm_ver, pkg_ver, git_tag_ver] if v]
    if not versions:
        return "0.1.0-beta.1"

    parsed_versions = [(parse_semver(v), v) for v in versions]
    parsed_versions.sort(key=lambda x: x[0])
    highest_ver_str = parsed_versions[-1][1]

    major, minor, patch, pre, pre_num = parse_semver(highest_ver_str)
    if pre:
        next_pre_num = pre_num + 1
        candidate = f"{major}.{minor}.{patch}-{pre}.{next_pre_num}"
    else:
        # 如果当前是非 prerelease，默认进入下一个 minor beta
        candidate = f"{major}.{minor + 1}.0-beta.1"

    # 防撞兜底:候选若已在 registry versions 全集里 ⇒ 顺延直至空位(跳号不可逆,撞号即 E409)
    existing = set(registry_versions)
    guard = 0
    while candidate in existing and guard < 100:
        major_, minor_, patch_, pre_, num_ = parse_semver(candidate)
        if pre_:
            candidate = f"{major_}.{minor_}.{patch_}-{pre_}.{num_ + 1}"
        else:
            candidate = f"{major_}.{minor_ + 1}.0-beta.1"
        guard += 1
    return candidate


def sync_version_files(new_version: str, dry_run: bool = False) -> list[str]:
    """同步全部多处版本号落点。"""
    modified = []
    today_str = datetime.date.today().isoformat()

    # 1. package.json
    pkg_path = ROOT_DIR / "package.json"
    pkg_text = pkg_path.read_text(encoding="utf-8")
    new_pkg_text = re.sub(
        r'("version"\s*:\s*")[^"]+(")',
        rf'\g<1>{new_version}\g<2>',
        pkg_text,
        count=1,
    )
    if new_pkg_text != pkg_text:
        modified.append("package.json")
        if not dry_run:
            pkg_path.write_text(new_pkg_text, encoding="utf-8")

    # 2. README.md (注意：双连字符 0.1.0--beta.N)
    readme_path = ROOT_DIR / "README.md"
    readme_text = readme_path.read_text(encoding="utf-8")
    # 把 version 串里的单连字符转换成 shields.io 规范的双连字符
    badge_ver = new_version.replace("-", "--")
    new_readme_text = re.sub(
        r'(https://img\.shields\.io/badge/version-)[^-\s]+(?:--[a-zA-Z0-9.]+)?(-blue\.svg)',
        rf"\g<1>{badge_ver}\g<2>",
        readme_text,
    )
    if new_readme_text != readme_text:
        modified.append("README.md")
        if not dry_run:
            readme_path.write_text(new_readme_text, encoding="utf-8")

    # 3. docs/.vitepress/config.mts
    vite_path = ROOT_DIR / "docs" / ".vitepress" / "config.mts"
    vite_text = vite_path.read_text(encoding="utf-8")
    new_vite_text = re.sub(
        r"(\{ text:\s*'v)[^']+(',\s*link:\s*'https://github\.com/[^']+/releases'\s*\})",
        rf"\g<1>{new_version}\g<2>",
        vite_text,
    )
    if new_vite_text != vite_text:
        modified.append("docs/.vitepress/config.mts")
        if not dry_run:
            vite_path.write_text(new_vite_text, encoding="utf-8")

    # 5. docs/map/index.md 锚定版本 + atlas-map.html 版本串（2026-10-25 补，beta.8 漏刷教训：
    #    map 锚门「始终最新」会咬发版——版本同步面必须含 docs/map 两个落点）
    map_idx = ROOT_DIR / "docs" / "map" / "index.md"
    if map_idx.is_file():
        t = map_idx.read_text(encoding="utf-8")
        nt = re.sub(r"(v\d+\.\d+\.\d+-beta\.\d+)", f"v{new_version}", t, count=0) if False else re.sub(
            r"v\d+\.\d+\.\d+-beta\.\d+", f"v{new_version}", t)
        if nt != t:
            modified.append("docs/map/index.md")
            if not dry_run:
                map_idx.write_text(nt, encoding="utf-8")
    map_html = ROOT_DIR / "docs" / "map" / "atlas-map.html"
    if map_html.is_file():
        t = map_html.read_text(encoding="utf-8")
        nt = re.sub(r"v\d+\.\d+\.\d+-beta\.\d+", f"v{new_version}", t)
        if nt != t:
            modified.append("docs/map/atlas-map.html")
            if not dry_run:
                map_html.write_text(nt, encoding="utf-8")

    # 4. CHANGELOG.md (收拢 [Unreleased] 为 [vX.Y.Z])
    changelog_path = ROOT_DIR / "CHANGELOG.md"
    changelog_text = changelog_path.read_text(encoding="utf-8")
    if "## [Unreleased]" in changelog_text:
        new_cl_text = changelog_text.replace(
            "## [Unreleased]",
            f"## [v{new_version}] - {today_str}",
            1,
        )
        modified.append("CHANGELOG.md")
        if not dry_run:
            changelog_path.write_text(new_cl_text, encoding="utf-8")

    # 5. docs/guide/changelog.md = 根 CHANGELOG 的生成镜像（2026-11-21 复盘 L2/R1-C3：
    #    「权威收敛」声明后两天仍要手补 guide 的 [Unreleased]——双写没死。改为发版时
    #    整体生成，guide 不再有人工写入口；镜像 = 根文减 [Unreleased] 段，等式由
    #    tests/test_sync_automation.py 对账。此时根已收拢，镜像 == 根文）
    guide_cl_path = ROOT_DIR / "docs" / "guide" / "changelog.md"
    root_cl_path = ROOT_DIR / "CHANGELOG.md"
    if guide_cl_path.exists() and root_cl_path.exists():
        import sys as _sys
        _scripts = str(ROOT_DIR / "scripts")
        if _scripts not in _sys.path:
            _sys.path.insert(0, _scripts)
        from changelog_guard import guide_mirror_text

        mirrored = guide_mirror_text(root_cl_path.read_text(encoding="utf-8"))
        if guide_cl_path.read_text(encoding="utf-8") != mirrored:
            modified.append("docs/guide/changelog.md")
            if not dry_run:
                guide_cl_path.write_text(mirrored, encoding="utf-8")

    return modified


def _last_release_tag() -> str:
    """上一个发布 tag（缺省退回空串）。"""
    return run_cmd("git describe --tags --abbrev=0", check=False).stdout.strip()


def _run_full_suite() -> None:
    print("⏳ 正在运行全量回归测试套件 (tests/run_parallel.py)...")
    res_full = run_cmd([sys.executable, str(ROOT_DIR / "tests" / "run_parallel.py")], check=False)
    if res_full.returncode != 0:
        lines = (res_full.stdout or "").strip().splitlines()
        tail = "\n".join(lines[-15:])
        raise RuntimeError(f"全量测试未全部通过：\n{tail}\n{res_full.stderr}")
    print("  ✅ 全量测试套件通过")


def run_test_suite(full: bool = False, skip_preflight: bool = False) -> None:
    """执行发版前严苛门禁测试。

    默认与 CI 同判据：`preflight.py --base <上一个发布 tag>` 按本批改动挑测试；
    `full=True`（CLI `--full-tests`）才跑全量并行套件；`skip_preflight=True`
    （CLI `--skip-local-preflight`）仅跳过本地重复 preflight，保留规范一致性测试、
    版本敏感复检与远端三轨全量 CI 发版闸。批次为空或预检无法界定改动时退回全量，
    不静默跳过。
    """
    if full and skip_preflight:
        raise ValueError("--full-tests 与 --skip-local-preflight 互斥")

    print("⏳ 正在运行规范一致性测试 (test_canonical_consistency.py)...")
    res_canon = run_cmd([sys.executable, "-m", "pytest", "tests/test_canonical_consistency.py", "-q"], check=False)
    if res_canon.returncode != 0:
        raise RuntimeError(f"规范一致性测试失败：\n{res_canon.stdout}\n{res_canon.stderr}")
    print("  ✅ 规范一致性测试通过")

    if skip_preflight:
        print("  ⏭️ 已按 --skip-local-preflight 跳过本地 preflight（保留规范一致性测试、版本敏感复检与远端全量 CI 闸）。")
        return

    base = _last_release_tag()
    if full or not base:
        if not base:
            print("  ⚠️ 无发布 tag，无法界定批次改动，退回全量套件。")
        _run_full_suite()
        return

    print(f"⏳ 正在运行批次预检（base={base}，按改动挑测试；--full-tests 可强制全量）...")
    res = run_cmd(
        [sys.executable, str(ROOT_DIR / "scripts" / "preflight.py"), "--base", base,
         "--require-tests"],
        check=False,
    )
    for line in (res.stdout or "").strip().splitlines()[-6:]:
        print(f"  {line}")
    if res.returncode == 2:
        print("  ⚠️ 批次预检无法界定改动（可能批次为空），退回全量套件。")
        _run_full_suite()
        return
    if res.returncode != 0:
        raise RuntimeError(f"批次预检未通过：\n{(res.stdout or '').strip()[-2000:]}\n{res.stderr}")
    print("  ✅ 批次预检通过")



def run_version_sensitive_tests() -> None:
    """版本落点同步后复检：防止「本地跑在旧版本上假绿、CI 升版后才红」。"""
    print("⏳ 版本同步后复检版本敏感测试...")
    res = run_cmd([sys.executable, "-m", "pytest", *VERSION_SENSITIVE_TESTS, "-q"], check=False)
    if res.returncode != 0:
        lines = (res.stdout or "").strip().splitlines()
        raise RuntimeError("版本同步后复检失败：\n" + "\n".join(lines[-15:]))
    print("  ✅ 版本敏感测试通过")


def _parse_iso_ts(raw: str | None) -> float:
    if not raw:
        return 0.0
    try:
        return datetime.datetime.fromisoformat(str(raw).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def verify_remote_branch_tip(branch: str, expected_sha: str, cwd: Path = ROOT_DIR) -> str:
    """用 git ls-remote 校验远端分支 tip == expected_sha，不一致 fail closed。"""
    res = run_cmd(
        ["git", "ls-remote", "origin", f"refs/heads/{branch}"],
        cwd=cwd,
        use_proxy=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"无法查询远端分支 origin/{branch} tip（code {res.returncode}）：{res.stderr.strip() or res.stdout.strip()}"
        )
    actual_sha = ""
    for line in (res.stdout or "").splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] == f"refs/heads/{branch}":
            actual_sha = parts[0].lower()
            break
    if not actual_sha:
        raise RuntimeError(f"远端未找到分支 refs/heads/{branch}")
    if actual_sha != expected_sha.lower():
        raise RuntimeError(
            f"远端分支 origin/{branch} tip 已变化：远端 {actual_sha} != 目标 {expected_sha.lower()}——已中止以防打错 tag"
        )
    return actual_sha


def _build_dispatch_inputs(head_sha: str, nonce: str) -> dict[str, str]:
    """构造 tests.yml workflow_dispatch 全字符串输入。"""
    return {
        "windows_track": "both",
        "windows_pytest": "",
        "posix_pytest": "",
        "full_suite": "true",
        "expected_head_sha": head_sha,
        "dispatch_nonce": nonce,
        "baseline_mode": "normal",
    }


def _compute_search_window_iso(server_date_hdr: str | None) -> str:
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    anchor = now_utc - datetime.timedelta(minutes=5)
    if server_date_hdr:
        try:
            srv_dt = email.utils.parsedate_to_datetime(server_date_hdr)
            if srv_dt.tzinfo is None:
                srv_dt = srv_dt.replace(tzinfo=datetime.timezone.utc)
            anchor = min(anchor, srv_dt.astimezone(datetime.timezone.utc) - datetime.timedelta(minutes=5))
        except Exception:
            pass
    return anchor.strftime("%Y-%m-%dT%H:%M:%SZ")


def evaluate_workflow_run_and_jobs(
    run: dict,
    jobs: list[dict],
    required_jobs: tuple[str, ...] = (),
) -> tuple[str, str]:
    """同时校验 workflow run 级结论、run_attempt、非空 jobs 与 job 级结论。"""
    if run.get("status") != "completed":
        return "waiting", f"run {run.get('id')} 状态为 {run.get('status')}"

    run_conc = run.get("conclusion")
    if run_conc != "success":
        return "bad", f"run {run.get('path') or run.get('name') or run.get('id')} 结论为 {run_conc}"

    target_attempt = run.get("run_attempt")
    attempt_jobs = [
        j for j in jobs
        if target_attempt is None or j.get("run_attempt") is None or j.get("run_attempt") == target_attempt
    ]
    if not attempt_jobs:
        return "bad", f"run {run.get('id')} 已完成但 jobs 为空（attempt={target_attempt}）"

    verdict, detail = ci_gate_verdict(attempt_jobs, required_jobs=required_jobs)
    if verdict == "waiting" and required_jobs:
        missing = [
            name for name in required_jobs
            if name not in {str(j.get("name") or "") for j in attempt_jobs}
        ]
        if missing:
            return "bad", "run 已完成但缺少必需检查：" + ", ".join(missing)
    return verdict, detail


class DispatchQueueCancelledError(RuntimeError):
    """dispatch 全量 run 只因 GitHub 托管 runner 排队超时被取消（可安全重 dispatch）。"""

    def __init__(self, run_id: int | str, detail: str = "") -> None:
        super().__init__(f"dispatch run {run_id} 仅排队取消：{detail}")
        self.run_id = run_id
        self.detail = detail


def is_runner_queue_cancellation(job: dict) -> bool:
    """GitHub 托管 runner 排队超时形态：conclusion=cancelled ∧ 无 runner_name ∧ 零 steps。

    2026-12-24 实测：macOS 全量 job 两度排队 ~15 分钟未分到机器，被 GitHub 自动取消
    （jobs API：`runner_name=""` / `steps=[]` / `conclusion="cancelled"`）。
    跑了步骤之后才取消/失败的不算（那是真红，照旧拦）。
    """
    return (
        job.get("conclusion") == "cancelled"
        and not str(job.get("runner_name") or "").strip()
        and not job.get("steps")
    )


def dispatch_queue_only_cancellation(
    run: dict,
    jobs: list[dict],
    required_jobs: tuple[str, ...] = REQUIRED_CI_JOBS,
) -> bool:
    """dispatch 全量 run 是否**仅**由「排队取消」失败（可安全重 dispatch）。

    条件：run 已完成；必需 job 无缺失；至少一个 job 是排队取消；其余 job 全 success。
    任一真失败（failure / 跑了步骤才 cancelled / timed_out …）或必需 job 缺失 ⇒ False。
    """
    if run.get("status") != "completed":
        return False
    target_attempt = run.get("run_attempt")
    attempt_jobs = [
        j for j in jobs
        if target_attempt is None or j.get("run_attempt") is None
        or j.get("run_attempt") == target_attempt
    ]
    names = {str(j.get("name") or "") for j in attempt_jobs}
    if not set(required_jobs) <= names:
        return False
    queued = [j for j in attempt_jobs if is_runner_queue_cancellation(j)]
    if not queued:
        return False
    return all(
        (j in queued) or (j.get("status") == "completed" and j.get("conclusion") == "success")
        for j in attempt_jobs
    )


def _full_gate_dispatch_attempts() -> int:
    """全量闸门 dispatch 尝试次数（默认 2 = 首次 + 1 次重 dispatch；ATLAS_CI_DISPATCH_ATTEMPTS 可覆盖）。"""
    raw = os.environ.get("ATLAS_CI_DISPATCH_ATTEMPTS", "").strip()
    if not raw:
        return 2
    val = int(raw)
    if val <= 0:
        raise ValueError(f"ATLAS_CI_DISPATCH_ATTEMPTS 必须为正整数，收到：{raw!r}")
    return val


def _full_gate_with_retries(attempt_fn, max_attempts: int, *, on_retry=None) -> str:
    """外层重试：仅 `DispatchQueueCancelledError` 可重试；真失败/超时/其它异常直抛不重试。"""
    attempts = max(1, int(max_attempts))
    last: DispatchQueueCancelledError | None = None
    for n in range(1, attempts + 1):
        try:
            return attempt_fn()
        except DispatchQueueCancelledError as exc:
            last = exc
            if n >= attempts:
                break
            if on_retry is not None:
                on_retry(n, exc)
    detail = last.detail if last is not None else ""
    raise RuntimeError(
        f"全量 CI 闸门 dispatch {attempts} 次均仅排队取消（{detail or '未分到 runner'}）——"
        "未打 tag / 未发布 npm；稍后可用 `--publish-only <版本>` 续跑。"
    )


def _parse_junit_counts_xml(raw_xml: bytes) -> dict[str, int]:
    root_el = ET.fromstring(raw_xml.decode("utf-8", errors="replace"))
    suites = [root_el] if root_el.tag == "testsuite" else list(root_el.findall("testsuite"))
    return {
        "tests": sum(int(s.attrib.get("tests", 0)) for s in suites),
        "failures": sum(int(s.attrib.get("failures", 0)) for s in suites),
        "errors": sum(int(s.attrib.get("errors", 0)) for s in suites),
        "skipped": sum(int(s.attrib.get("skipped", 0)) for s in suites),
    }


def _load_manifest_baselines(root: Path | None) -> dict[str, int]:
    if root is None:
        return {}
    manifest_path = root / "tests" / "platform_skips.json"
    if not manifest_path.is_file():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, int] = {}
    for env_label, info in (data.get("baselines") or {}).items():
        if isinstance(info, dict) and isinstance(info.get("collected"), int):
            out[env_label] = info["collected"]
    return out


def verify_dispatch_artifacts(
    slug: str,
    run_id: int | str,
    head_sha: str,
    token: str,
    root: Path | None = ROOT_DIR,
) -> dict[str, dict]:
    """下载并逐项校验三轨 full-suite artifact（marker + junit + skip_audit_passed + 互异覆盖）。

    三轨 = POSIX + Windows ×2；macOS 轨已删（2026-12-24 D238），由本地 ATLAS_TEST_ENV=macos 覆盖。"""
    code, artifacts, _ = github_paginate(
        f"/repos/{slug}/actions/runs/{run_id}/artifacts?per_page=100",
        token,
        item_key="artifacts",
    )
    if code != 200 or not isinstance(artifacts, list):
        raise RuntimeError(f"无法枚举 run {run_id} 的 artifacts (HTTP {code})")

    by_name: dict[str, dict] = {}
    for art in artifacts:
        if not isinstance(art, dict):
            continue
        name = str(art.get("name") or "")
        if not name:
            continue
        prev = by_name.get(name)
        if prev is None or int(art.get("id") or 0) > int(prev.get("id") or 0):
            by_name[name] = art

    manifest_baselines = _load_manifest_baselines(root)
    verified: dict[str, dict] = {}
    seen_pairs: set[tuple[str, str]] = set()
    head_low = head_sha.lower()

    for slug_key, (expected_job, expected_env) in EXPECTED_FULL_ARTIFACTS.items():
        art_name = f"full-suite-{slug_key}-{head_sha}"
        art = by_name.get(art_name)
        if not art:
            sel_name = f"selected-{slug_key}-{head_sha}"
            if sel_name in by_name:
                raise RuntimeError(f"检测到 selected artifact 冒充全量：{sel_name}")
            raise RuntimeError(f"缺少全量 artifact：{art_name}")
        if art.get("expired"):
            raise RuntimeError(f"artifact 已过期：{art_name}")
        dl_url = str(art.get("archive_download_url") or "")
        if not dl_url:
            raise RuntimeError(f"artifact 缺少下载地址：{art_name}")

        raw_zip = github_download_artifact(dl_url, token)
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw_zip))
        except zipfile.BadZipFile as exc:
            raise RuntimeError(f"artifact 不是合法 zip：{art_name} ({exc})") from exc

        with zf:
            names_map = {Path(n).name: n for n in zf.namelist() if not n.endswith("/")}
            marker_name = f"full-suite-ok-{head_low}.json"
            marker_member = names_map.get(marker_name) or next(
                (
                    v for k, v in names_map.items()
                    if k.startswith("full-suite-ok-") and k.lower() == marker_name
                ),
                None,
            )
            if not marker_member:
                raise RuntimeError(f"artifact {art_name} 缺少 {marker_name}（或含 selected marker）")
            marker = json.loads(zf.read(marker_member).decode("utf-8"))
            if marker.get("mode") != "full":
                raise RuntimeError(f"artifact {art_name} marker.mode={marker.get('mode')!r} != 'full'")
            if str(marker.get("head_sha") or "").lower() != head_low:
                raise RuntimeError(f"artifact {art_name} head_sha 不匹配：{marker.get('head_sha')!r}")
            if marker.get("skip_audit_passed") is not True:
                raise RuntimeError(
                    f"artifact {art_name} skip_audit_passed 未通过：{marker.get('audit_errors')}"
                )
            if marker.get("job") != expected_job or marker.get("env_label") != expected_env:
                raise RuntimeError(
                    f"artifact {art_name} job/env 不匹配：收到 ({marker.get('job')!r}, {marker.get('env_label')!r})"
                )

            collected = marker.get("collected")
            baseline_collected = marker.get("baseline_collected")
            if not isinstance(collected, int) or collected <= 0:
                raise RuntimeError(f"artifact {art_name} collected 非法：{collected!r}")
            if not isinstance(baseline_collected, int) or baseline_collected <= 0:
                raise RuntimeError(f"artifact {art_name} 缺少 baseline_collected（禁止无基线全量放行）")
            if collected != baseline_collected:
                raise RuntimeError(
                    f"artifact {art_name} collected={collected} != baseline_collected={baseline_collected}"
                )
            if expected_env in manifest_baselines and collected != manifest_baselines[expected_env]:
                raise RuntimeError(
                    f"artifact {art_name} collected={collected} != manifest基线 {manifest_baselines[expected_env]}"
                )

            junit_member = names_map.get("junit.xml")
            if not junit_member:
                raise RuntimeError(f"artifact {art_name} 缺少 junit.xml")
            junit = _parse_junit_counts_xml(zf.read(junit_member))
            if junit["tests"] <= 0 or junit["failures"] != 0 or junit["errors"] != 0:
                raise RuntimeError(f"artifact {art_name} junit 结果异常：{junit}")

            pair = (str(marker["job"]), str(marker["env_label"]))
            seen_pairs.add(pair)
            verified[slug_key] = {"marker": marker, "junit": junit}

    if seen_pairs != set(EXPECTED_FULL_ARTIFACTS.values()):
        raise RuntimeError(f"三轨 artifact 覆盖集合不完整：{seen_pairs}")
    return verified


def verify_head_push_workflows(
    slug: str,
    head_sha: str,
    token: str,
    deadline: float,
) -> dict[tuple[str, str], dict]:
    """按 (workflow_path, event) 分组取 head_sha 的 push 最新 run，校验 run 级 conclusion 与 jobs。

    Deploy / non-required job 红仍拦（保留 M328 语义）；workflow_dispatch 不遮蔽 push run。
    """
    head_low = head_sha.lower()
    last_detail = ""
    while True:
        code, runs, _ = github_paginate(
            f"/repos/{slug}/actions/runs?head_sha={head_sha}&per_page=100",
            token,
            item_key="workflow_runs",
        )
        if code != 200 or not isinstance(runs, list):
            last_detail = f"查询 workflow runs 失败（HTTP {code}）"
        else:
            grouped: dict[tuple[str, str], list[dict]] = {}
            for r in runs:
                if not isinstance(r, dict):
                    continue
                r_sha = str(r.get("head_sha") or "").lower()
                if r_sha and r_sha != head_low:
                    continue
                wf_path = str(r.get("path") or "").lstrip("/")
                ev = str(r.get("event") or "")
                grouped.setdefault((wf_path, ev), []).append(r)

            waiting_reasons: list[str] = []
            latest_runs: dict[tuple[str, str], dict] = {}
            for key in REQUIRED_WORKFLOW_PUSH_RUNS:
                candidates = grouped.get(key) or []
                if not candidates:
                    waiting_reasons.append(f"缺少 ({key[0]}, {key[1]}) run")
                    continue
                latest = max(
                    candidates,
                    key=lambda r: (
                        _parse_iso_ts(r.get("created_at")),
                        int(r.get("id") or 0),
                        int(r.get("run_attempt") or 1),
                    ),
                )
                latest_runs[key] = latest
                j_code, jobs, _ = github_paginate(
                    f"/repos/{slug}/actions/runs/{latest['id']}/jobs?per_page=100",
                    token,
                    item_key="jobs",
                )
                if j_code != 200 or not isinstance(jobs, list):
                    waiting_reasons.append(f"查询 run {latest['id']} jobs 失败（HTTP {j_code}）")
                    continue
                verdict, detail = evaluate_workflow_run_and_jobs(latest, jobs, required_jobs=())
                if verdict == "bad":
                    raise RuntimeError(
                        f"push workflow ({key[0]}, {key[1]}) 未通过（{detail}）——拒绝发版"
                    )
                if verdict == "waiting":
                    waiting_reasons.append(f"{key[0]}: {detail}")

            if not waiting_reasons and len(latest_runs) == len(REQUIRED_WORKFLOW_PUSH_RUNS):
                return latest_runs
            last_detail = "; ".join(waiting_reasons) or "等待 push runs"

        if time.time() >= deadline:
            raise RuntimeError(
                f"等待 head {head_sha[:7]} push workflows 超时：{last_detail}"
            )
        time.sleep(CI_POLL_INTERVAL_SEC)


def _dispatch_full_gate_once(
    slug: str,
    branch: str,
    head_sha: str,
    version: str,
    token: str,
    root: Path | None,
) -> str:
    """单次 dispatch 三环境全量闸门：找 run → 等 jobs 结论 → 校验 artifacts / push runs / tip。

    仅当 run 的失败全由「排队取消」（cancelled ∧ 无 runner ∧ 零 step）构成时抛
    `DispatchQueueCancelledError`（由外层重 dispatch）；真失败给既有硬拦 RuntimeError。
    """
    nonce = uuid.uuid4().hex[:12]
    expected_title = f"tests-{nonce}"
    dispatch_payload = {
        "ref": branch,
        "inputs": _build_dispatch_inputs(head_sha, nonce),
    }
    d_code, d_body, d_headers = github_api_ex(
        "POST",
        f"/repos/{slug}/actions/workflows/tests.yml/dispatches",
        token,
        dispatch_payload,
    )
    if d_code not in (200, 201, 204):
        msg = d_body.get("message", "") if isinstance(d_body, dict) else ""
        raise RuntimeError(f"触发全量 CI workflow_dispatch 失败 (HTTP {d_code})：{msg}")

    created_filter = _compute_search_window_iso(d_headers.get("date"))
    timeout_sec = get_ci_poll_timeout_sec()
    poll_deadline = time.time() + timeout_sec
    find_timeout = int(os.environ.get("ATLAS_CI_FIND_TIMEOUT_SEC") or CI_DISPATCH_FIND_TIMEOUT_SEC)
    find_deadline = min(poll_deadline, time.time() + find_timeout)

    print(
        f"⏳ 已触发三环境全量 CI (nonce={nonce}, head={head_sha[:7]}, 超时 {timeout_sec}s)..."
    )
    matched_run: dict | None = None
    while time.time() < find_deadline:
        r_code, runs, r_headers = github_paginate(
            f"/repos/{slug}/actions/workflows/tests.yml/runs"
            f"?event=workflow_dispatch&created=%3E%3D{created_filter}&per_page=100",
            token,
            item_key="workflow_runs",
        )
        if not d_headers.get("date") and r_headers.get("date"):
            created_filter = _compute_search_window_iso(r_headers.get("date"))
        if r_code == 200 and isinstance(runs, list):
            for r in runs:
                if isinstance(r, dict) and r.get("display_title") == expected_title:
                    matched_run = r
                    break
            if matched_run is not None:
                break
        time.sleep(min(CI_POLL_INTERVAL_SEC, 5))

    if matched_run is None:
        raise RuntimeError(
            f"在 {find_timeout}s 内未发现 display_title={expected_title!r} 的 dispatch run——"
            f"未打 tag / 未发布 npm；可用 `--publish-only {version}` 续跑。"
        )
    run_sha = str(matched_run.get("head_sha") or "").lower()
    if run_sha != head_sha.lower():
        raise RuntimeError(
            f"dispatch run {matched_run.get('id')} head_sha={run_sha} != 预期 {head_sha.lower()}"
        )

    run_id = matched_run["id"]
    last_state = ""
    last_detail = ""
    while True:
        rc_code, run_obj, _ = github_api_ex("GET", f"/repos/{slug}/actions/runs/{run_id}", token)
        jc_code, jobs, _ = github_paginate(
            f"/repos/{slug}/actions/runs/{run_id}/jobs?per_page=100",
            token,
            item_key="jobs",
        )
        if rc_code == 200 and isinstance(run_obj, dict) and jc_code == 200 and isinstance(jobs, list):
            verdict, detail = evaluate_workflow_run_and_jobs(
                run_obj, jobs, required_jobs=REQUIRED_CI_JOBS
            )
            if verdict == "bad":
                if dispatch_queue_only_cancellation(run_obj, jobs):
                    raise DispatchQueueCancelledError(run_id, detail)
                raise RuntimeError(
                    f"全量 CI 未通过（{detail}）——未打 tag / 未发布 npm；"
                    f"修复并 push 后可用 `--publish-only {version}` 续跑。"
                )
            if verdict == "green":
                matched_run = run_obj
                print(f"  ✅ dispatch 全量 CI 三轨全绿 (run_id={run_id})")
                break
            state = ", ".join(f"{j.get('name')}:{j.get('status')}" for j in jobs)
            if state != last_state or detail != last_detail:
                print(f"  … 进行中：{state}（{detail}）")
                last_state, last_detail = state, detail
        else:
            print(f"  ⚠️ 查询 run {run_id} 状态失败（run HTTP {rc_code}, jobs HTTP {jc_code}）")

        if time.time() >= poll_deadline:
            raise RuntimeError(
                f"等待全量 CI 超时（{timeout_sec}s，{last_detail or '进行中'}）——"
                f"未打 tag / 未发布 npm；可用 `--publish-only {version}` 续跑。"
            )
        time.sleep(CI_POLL_INTERVAL_SEC)

    verify_dispatch_artifacts(slug, run_id, head_sha, token, root=root)
    print("  ✅ 三环境 full-suite artifact & junit 校验通过")
    verify_head_push_workflows(slug, head_sha, token, deadline=poll_deadline)
    print("  ✅ push workflows（tests.yml / deploy.yml）校验通过")
    verify_remote_branch_tip(branch, head_sha, cwd=root or ROOT_DIR)
    return str(run_id)




def run_release_full_ci_and_wait(
    head_sha: str,
    version: str,
    branch: str = "main",
    root: Path | None = None,
) -> str:
    """发版前唯一 CI 闸门：校验 tip → dispatch 三环境全量 → 校验 jobs & artifacts → 校验 push runs → 复检 tip。

    队列容错（2026-12-24 维护者拍板）：GitHub 托管 runner 排队超时自动取消（cancelled ∧
    无 runner ∧ 零 step）可重 dispatch（默认 2 次尝试 = 首次 + 1 次重试；
    `ATLAS_CI_DISPATCH_ATTEMPTS` 可调）；真失败 / 超时 / 其它异常不重试（照旧中止在 tag 前）。
    """
    token = get_github_token()
    if not token:
        raise RuntimeError(
            "无法获取 GitHub token，不能触发/等待 CI 结果——已中止（未打 tag / 未发布 npm）。"
            "请配置 GITHUB_TOKEN/gh/git 凭据后重试。"
        )
    slug = get_repo_slug()
    verify_remote_branch_tip(branch, head_sha, cwd=root or ROOT_DIR)
    attempts = _full_gate_dispatch_attempts()

    def _once() -> str:
        return _dispatch_full_gate_once(slug, branch, head_sha, version, token, root)

    def _on_retry(n: int, exc: DispatchQueueCancelledError) -> None:
        print(f"↻ 全量 dispatch run {exc.run_id} 仅排队取消（{exc.detail}）"
              f"——重新 dispatch（第 {n + 1}/{attempts} 次）")

    return _full_gate_with_retries(_once, attempts, on_retry=_on_retry)


def wait_for_ci_green(sha: str, version: str) -> None:
    """兼容旧调用名的薄包装：统一委派给 run_release_full_ci_and_wait。"""
    run_release_full_ci_and_wait(sha, version)


def sync_guide_mirror(root: Path = ROOT_DIR) -> bool:
    """把根 CHANGELOG 重生成到 `docs/guide/changelog.md`；镜像已一致返回 False。"""
    guide = root / "docs" / "guide" / "changelog.md"
    changelog = root / "CHANGELOG.md"
    if not guide.is_file() or not changelog.is_file():
        return False
    scripts = str(root / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from changelog_guard import guide_mirror_text  # noqa: PLC0415 —— 镜像函数单源

    mirrored = guide_mirror_text(changelog.read_text(encoding="utf-8"))
    if guide.read_text(encoding="utf-8") == mirrored:
        return False
    guide.write_text(mirrored, encoding="utf-8")
    return True


def _git_bytes(root: Path, *args: str) -> bytes:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败（code {p.returncode}）："
                           + (p.stderr or p.stdout).decode("utf-8", "replace").strip())
    return p.stdout


def _repo_state(root: Path) -> tuple[str, bytes, bytes]:
    """(HEAD, 索引, 工作区) 快照；前置前后不等即并发变化。"""
    return (
        _git_bytes(root, "rev-parse", "--verify", "HEAD").decode().strip(),
        _git_bytes(root, "ls-files", "-s", "-z"),
        _git_bytes(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
    )


def _resolve_sha(root: Path, ref: str | None) -> str:
    if ref is not None and not re.fullmatch(r"[0-9a-f]{40,64}", ref):
        raise RuntimeError(f"--golden-base 必须是完整小写十六进制提交 SHA：{ref!r}")
    spec = ref if ref is not None else "HEAD"
    return _git_bytes(root, "rev-parse", "--verify", "--end-of-options",
                      f"{spec}^{{commit}}").decode().strip()


def _golden_from_git(root: Path, sha: str) -> dict[str, dict]:
    base = f"{sha}:{GOLDEN_SNAPSHOT_DIR_REL.as_posix()}"
    out: dict[str, dict] = {}
    for name in GOLDEN_SCENARIO_NAMES:
        try:
            out[name] = json.loads(_git_bytes(root, "show", f"{base}/{name}.json"))
        except Exception as exc:  # noqa: BLE001
            raise GoldenPreflightError(f"基线快照 {name}.json 不可读：{exc}") from exc
    return out


def _golden_from_dir(candidate_dir: Path) -> dict[str, dict]:
    candidate_dir = Path(candidate_dir)
    expected = {f"{name}.json" for name in GOLDEN_SCENARIO_NAMES}
    entries = {p.name for p in candidate_dir.iterdir()} if candidate_dir.is_dir() else set()
    if entries != expected:
        raise GoldenPreflightError(
            f"候选快照文件集合不符：缺 {sorted(expected - entries)} 多 {sorted(entries - expected)}")
    return {n: json.loads((candidate_dir / f"{n}.json").read_bytes()) for n in GOLDEN_SCENARIO_NAMES}


def _reconcile_golden(candidate: dict[str, dict], baseline: dict[str, dict], harness_mod) -> list[str]:
    """完整结构等式判据；compare_split 只提供分类，不充当放行白名单。"""
    problems: list[str] = []
    for name in GOLDEN_SCENARIO_NAMES:
        expected, actual = baseline[name], candidate[name]
        expected_text = json.dumps(expected, ensure_ascii=False, sort_keys=True, indent=1)
        actual_text = json.dumps(actual, ensure_ascii=False, sort_keys=True, indent=1)
        if expected_text == actual_text:
            continue
        split = harness_mod.compare_split(expected, actual)
        behavior, payload = split.get("behavior") or [], split.get("payload") or []
        kind = ("混合差异（行为+载荷）" if behavior and payload else "行为面差异" if behavior
                else "载荷面差异" if payload else "其他结构差异")
        diff = "\n".join(difflib.unified_diff(
            expected_text.splitlines(), actual_text.splitlines(), "基线", "候选", lineterm=""))
        rel = f"{GOLDEN_SNAPSHOT_DIR_REL.as_posix()}/{name}.json"
        problems.append(f"场景 {name}（{rel}）compare_split 分类：{kind}\n完整结构差异（未截断）：\n{diff}")
    return problems


def _golden_failure(sha: str, problems: list[str]) -> str:
    return (f"装配快照与基线不一致（基线 SHA {sha}；拒绝继续，不写工作区、不自动重录）：\n"
            + "\n".join(problems)
            + "\n可重跑的隔离录制与比对命令：\n"
            + f"  python3 scripts/release.py --export-golden-candidate <全新空目录> --golden-base {sha}\n"
            + f"  diff -ru --exclude=harness.py --exclude=__pycache__ {GOLDEN_SNAPSHOT_DIR_REL.as_posix()} <该目录>\n"
            + f"基线快照路径：{GOLDEN_SNAPSHOT_DIR_REL.as_posix()}/")


def _load_golden_harness(path: Path):
    if not path.is_file():
        raise GoldenPreflightError(f"装配快照前置环境错误：缺 {path}")
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("_atlas_release_golden_harness", path)
        if spec is None or spec.loader is None:
            raise RuntimeError("importlib spec 加载失败")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as exc:  # noqa: BLE001
        raise GoldenPreflightError(f"装配快照前置环境错误：无法加载 {path}：{exc}") from exc
    finally:
        sys.dont_write_bytecode = old


def _record_golden_candidate(worktree: Path, candidate_dir: Path) -> None:
    harness = worktree / GOLDEN_HARNESS_REL
    if not harness.is_file() or sys.version_info < (3, 10):
        raise GoldenPreflightError("装配快照前置环境错误：缺 harness 或需要受支持的 Python ≥ 3.10 解释器")
    p = subprocess.run(
        [sys.executable, str(harness), "--record", "--golden-dir", str(candidate_dir)],
        cwd=worktree, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        tail = "\n".join((p.stdout + p.stderr).strip().splitlines()[-20:])
        raise GoldenPreflightError(f"装配快照隔离录制失败（exit {p.returncode}）：\n{tail}")


def _remove_golden_worktree(root: Path, worktree: Path) -> str | None:
    st = subprocess.run(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "-z",
         "--untracked-files=all", "--ignored=matching"], capture_output=True)
    if st.returncode or st.stdout:
        return f"worktree {worktree} 非干净或状态异常，拒绝强删：{st.stdout.decode('utf-8', 'replace')!r}"
    p = subprocess.run(["git", "-C", str(root), "worktree", "remove", str(worktree)], capture_output=True)
    return None if not p.returncode else f"worktree remove 失败：{p.stderr.decode('utf-8', 'replace').strip()}"


def _with_isolated_golden(root: Path, base_sha: str | None, inspect):
    root = Path(root)
    state0 = _repo_state(root)
    if state0[2]:
        raise GoldenPreflightError("装配快照前置要求干净工作区（固定提交 SHA）")
    sha = state0[0] if base_sha is None else _resolve_sha(root, base_sha)
    tmp = Path(tempfile.mkdtemp(prefix="atlas-release-golden-"))
    tree, cand = tmp / "worktree", tmp / "candidate"
    created, err, result, cleanup = False, None, None, None
    try:
        _git_bytes(root, "worktree", "add", "--detach", str(tree), sha)
        created = True
        _record_golden_candidate(tree, cand)
        result = inspect(tree, cand, sha)
    except BaseException as exc:  # noqa: BLE001
        err = exc
    finally:
        cleanup = _remove_golden_worktree(root, tree) if created else None
        if cleanup is None:
            shutil.rmtree(tmp, ignore_errors=True)
    extras: list[str] = []
    if _repo_state(root) != state0:
        extras.append("装配快照前置期间检测到并发变化（HEAD/索引/工作区）")
    if cleanup is not None:
        extras.append(f"装配快照 worktree 清理失败：{cleanup}（现场保留：{tmp}）")
    if extras:
        raise RuntimeError("\n".join(([str(err)] if err is not None else []) + extras)) from err
    if err is not None:
        raise err
    return result


def run_golden_preflight(root: Path = ROOT_DIR) -> None:
    """发版只读前置：隔离 detached worktree 录制全部 8 场景并与基线严格对账。"""
    root = Path(root)

    def inspect(_tree: Path, candidate: Path, sha: str) -> None:
        baseline = _golden_from_git(root, sha)
        harness_mod = _load_golden_harness(_tree / GOLDEN_HARNESS_REL)
        try:
            problems = _reconcile_golden(_golden_from_dir(candidate), baseline, harness_mod)
        except Exception as exc:  # noqa: BLE001
            problems = [f"候选快照不可用：{exc}"]
        if problems:
            raise GoldenPreflightError(_golden_failure(sha, problems))

    _with_isolated_golden(root, None, inspect)


def _check_golden_export_dest(dest: Path, root: Path) -> None:
    if dest.resolve() == root.resolve() or root.resolve() in dest.resolve().parents:
        raise RuntimeError(f"候选导出目标不得位于工作区：{dest}")
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise RuntimeError(f"候选导出目标必须是全新空目录：{dest}")


def export_golden_candidate(dest: str | Path, root: Path = ROOT_DIR,
                            base_sha: str | None = None) -> Path:
    """显式把隔离录制的 8 个候选快照导出到全新空目录（不写工作区）。"""
    root, dest = Path(root), Path(dest)
    _check_golden_export_dest(dest, root)

    def inspect(_tree: Path, cand: Path, _sha: str) -> dict[str, bytes]:
        _golden_from_dir(cand)
        return {n: (cand / f"{n}.json").read_bytes() for n in GOLDEN_SCENARIO_NAMES}

    files = _with_isolated_golden(root, base_sha, inspect)
    _check_golden_export_dest(dest, root)
    dest.mkdir(parents=True, exist_ok=True)
    try:
        for name, raw in files.items():
            with open(dest / f"{name}.json", "xb") as fh:
                fh.write(raw)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"候选导出失败（已创建部分保留在 {dest}）：{exc}") from exc
    return dest


def cmd_publish_only(raw_version: str) -> None:
    """CI 红后修复的续跑入口：校验版本与工作树 → 等 CI 全绿 → 打 tag / Release / npm。"""
    version = raw_version.lstrip("v")
    pkg_version = json.loads((ROOT_DIR / "package.json").read_text(encoding="utf-8"))["version"]
    if pkg_version != version:
        raise RuntimeError(f"package.json 版本 {pkg_version} ≠ 目标 {version}，拒绝续跑。")
    if run_cmd("git status --porcelain", check=False).stdout.strip():
        raise RuntimeError("工作树不干净，先提交/清理后再续跑。")
    # 装配快照只读前置：写镜像与 push 之前，固定干净提交 SHA 在隔离 worktree 对账。
    print("⏳ 正在检查装配快照基线（隔离 worktree 只读前置）...")
    run_golden_preflight()
    print("  ✅ 装配快照基线一致（8/8）")
    # 发版后若又补了根 CHANGELOG（常见于 CI 红修复），镜像会漂移并让 CI 红；
    # 这里自动重生成并单独提交，避免同一类失败再阻断一次发布。
    if sync_guide_mirror():
        print("🔧 guide CHANGELOG 镜像漂移，已重生成并提交")
        run_cmd(["git", "add", "docs/guide/changelog.md"], use_proxy=False)
        run_cmd(["git", "commit", "-m", "chore(release): sync guide changelog mirror"],
                use_proxy=False)
        run_cmd("git push origin main", use_proxy=True)
    head = run_cmd("git rev-parse HEAD", check=False).stdout.strip()
    if not head:
        raise RuntimeError("无法解析 HEAD。")
    run_cmd("git fetch origin main", use_proxy=True, check=False)
    behind = run_cmd("git rev-list --count origin/main..HEAD", check=False).stdout.strip()
    if behind not in ("0", ""):
        raise RuntimeError(f"本地领先 origin/main {behind} 个提交，先 push 后再续跑。")

    run_release_full_ci_and_wait(head, version)

    tag_name = f"v{version}"
    print(f"🏷️  创建标签: {tag_name} -> {head[:7]}")
    run_cmd(["git", "tag", "-f", tag_name, head])
    run_cmd(f"git push -f origin {tag_name}", use_proxy=True)
    print("  ✅ Tag 推送成功！")
    try:
        create_github_release(tag_name, version)
    except Exception as e:  # noqa: BLE001 —— 与主流程一致：Release 失败不阻断 npm
        print(f"  ⚠️ GitHub Release 创建异常（不阻断发版）：{e}")

    already = run_cmd(["npm", "view", f"{PKG_NAME}@{version}", "version"], check=False)
    if already.returncode == 0 and version in already.stdout:
        print(f"  ℹ️ NPM 上已存在 {PKG_NAME}@{version}，跳过 publish（仅补齐 tag/Release）。")
        return
    print("\n⏳ 由 GitHub Actions「Publish to npm」用 OIDC 发布（无需 npm token）。")
    verify_npm_live(version, max_wait_sec=600)


def verify_npm_live(version: str, max_wait_sec: int = 180) -> bool:
    """轮询 npm registry 确认新版本生效。"""
    print(f"⏳ 正在轮询 NPM Registry 确认 v{version} 生效...")
    start_time = time.time()
    while time.time() - start_time < max_wait_sec:
        cache_buster = int(time.time())
        url = f"https://registry.npmjs.org/{PKG_NAME}?t={cache_buster}"
        curl_res = run_cmd(
            f'curl -s "{url}"', check=False, use_proxy=False
        )
        if curl_res.returncode == 0 and curl_res.stdout:
            try:
                data = json.loads(curl_res.stdout)
                dist_tags = data.get("dist-tags", {})
                versions = data.get("versions", {})
                if dist_tags.get("latest") == version and version in versions:
                    return True
            except Exception:
                pass
        time.sleep(10)
    return False


def get_repo_slug() -> str:
    """从 origin 远端解析 owner/repo，失败时回落到本仓常量。"""
    res = run_cmd("git remote get-url origin", check=False)
    m = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?$", res.stdout.strip()) if res.returncode == 0 else None
    return f"{m.group(1)}/{m.group(2)}" if m else DEFAULT_REPO_SLUG


def get_github_token() -> str:
    """三级取 token：环境变量 → gh CLI → git 凭据（HTTPS 推送用的 PAT）。"""
    for key in ("GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    if shutil.which("gh"):
        res = run_cmd("gh auth token", check=False)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    try:
        res = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=15,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        )
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if line.startswith("password="):
                    return line[len("password="):].strip()
    except Exception:
        pass
    return ""


def _build_github_opener(follow_redirects: bool = True) -> urllib.request.OpenerDirector:
    handlers: list[urllib.request.BaseHandler] = []
    if is_proxy_alive(DEFAULT_PROXY_PORT):
        handlers.append(urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL}))
    if not follow_redirects:
        class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        handlers.append(_NoRedirectHandler())
    return urllib.request.build_opener(*handlers)


def github_api_ex(
    method: str,
    path: str,
    token: str,
    payload: dict | None = None,
    timeout: int = 30,
) -> tuple[int, dict | list, dict[str, str]]:
    """调 GitHub REST API；返回 (HTTP 状态码, 响应体, 小写响应头)；网络错误返回 (0, {...}, {})。"""
    url = path if path.startswith(("http://", "https://")) else f"https://api.github.com{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "atlas-release")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    opener = _build_github_opener(follow_redirects=True)
    try:
        with opener.open(req, timeout=timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, (json.loads(raw) if raw.strip() else {}), headers
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in e.headers.items()} if e.headers else {}
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw), headers
        except Exception:
            return e.code, {"message": raw[:300]}, headers
    except Exception as e:
        return 0, {"message": str(e)}, {}


def github_paginate(
    path: str,
    token: str,
    item_key: str,
    timeout: int = 30,
    max_pages: int = 20,
) -> tuple[int, list[dict], dict[str, str]]:
    """按 Link rel='next' 或 total_count 自动翻页聚合列表型 GitHub Actions API 响应。"""
    items: list[dict] = []
    first_headers: dict[str, str] = {}
    next_url: str | None = path
    page = 1
    while next_url and page <= max_pages:
        res = github_api_ex("GET", next_url, token, timeout=timeout)
        if len(res) == 2:
            code, body = res
            headers: dict[str, str] = {}
        else:
            code, body, headers = res
        if page == 1:
            first_headers = headers
        if code != 200:
            return code, [], headers
        if isinstance(body, list):
            items.extend(body)
            break
        if not isinstance(body, dict):
            break
        chunk = body.get(item_key) or []
        if not isinstance(chunk, list):
            break
        items.extend(chunk)
        total_count = body.get("total_count")
        link_hdr = headers.get("link", "")
        m = re.search(r'<([^>]+)>;\s*rel="next"', link_hdr)
        if m:
            next_url = m.group(1)
            page += 1
        elif isinstance(total_count, int) and len(items) < total_count and chunk:
            page += 1
            base_no_page = re.sub(r"([?&])page=\d+&?", r"\1", path).rstrip("?&")
            sep = "&" if "?" in base_no_page else "?"
            next_url = f"{base_no_page}{sep}page={page}"
        else:
            next_url = None
    return 200, items, first_headers


def github_download_artifact(archive_url: str, token: str, timeout: int = 60) -> bytes:
    """下载 GitHub Actions artifact zip；302 重定向时显式剥离 Authorization，410/空包/非 zip fail closed。"""
    url = archive_url if archive_url.startswith(("http://", "https://")) else f"https://api.github.com{archive_url}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "atlas-release")

    opener = _build_github_opener(follow_redirects=False)
    redirect_url: str | None = None
    try:
        with opener.open(req, timeout=timeout) as resp:
            if resp.status in (301, 302, 303, 307, 308):
                redirect_url = resp.headers.get("Location") or resp.headers.get("location")
            elif resp.status == 200:
                raw = resp.read()
                if not raw:
                    raise RuntimeError(f"artifact 下载返回空包：{archive_url}")
                return raw
            else:
                raise RuntimeError(f"artifact 下载返回非预期状态 HTTP {resp.status}：{archive_url}")
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            redirect_url = e.headers.get("Location") or e.headers.get("location") if e.headers else None
        elif e.code == 410:
            raise RuntimeError(f"artifact 已过期不可下载 (HTTP 410)：{archive_url}") from e
        else:
            raise RuntimeError(f"artifact 下载失败 (HTTP {e.code})：{archive_url}") from e

    if not redirect_url:
        raise RuntimeError(f"artifact 302 重定向缺少 Location 头：{archive_url}")

    # 跨主机重定向绝不携带 GitHub Authorization 头
    req2 = urllib.request.Request(redirect_url, method="GET")
    req2.add_header("User-Agent", "atlas-release")
    opener2 = _build_github_opener(follow_redirects=True)
    try:
        with opener2.open(req2, timeout=timeout) as resp2:
            if resp2.status != 200:
                raise RuntimeError(f"artifact 重定向下载返回 HTTP {resp2.status}")
            raw2 = resp2.read()
    except urllib.error.HTTPError as e2:
        if e2.code == 410:
            raise RuntimeError(f"artifact 已过期不可下载 (HTTP 410)：{redirect_url}") from e2
        raise RuntimeError(f"artifact 重定向下载失败 (HTTP {e2.code})") from e2
    if not raw2:
        raise RuntimeError("artifact 重定向下载返回空字节")
    return raw2


def github_api(
    method: str,
    path: str,
    token: str,
    payload: dict | None = None,
    timeout: int = 30,
) -> tuple[int, dict | list]:
    """调 GitHub REST API；返回 (HTTP 状态码, 响应体)；网络错误返回 (0, {...})。"""
    code, body, _ = github_api_ex(method, path, token, payload=payload, timeout=timeout)
    return code, body


def extract_changelog_section(text: str, version: str) -> str:
    """取出 CHANGELOG 中 `## [vX]` 段正文（到下一个 `## [` 为止）。"""
    m = re.search(
        rf"^## \[v{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)",
        text,
        re.M | re.S,
    )
    return m.group(1).strip() if m else ""


def changelog_section(version: str) -> str:
    p = ROOT_DIR / "CHANGELOG.md"
    if not p.is_file():
        return ""
    return extract_changelog_section(p.read_text(encoding="utf-8"), version)


def get_previous_tag(tag_name: str) -> str:
    """沿提交图取目标 tag 之前最近的 tag（自动 notes 的对比基线）。"""
    res = run_cmd(["git", "describe", "--tags", "--abbrev=0", f"{tag_name}^"], check=False)
    return res.stdout.strip() if res.returncode == 0 else ""


def get_github_latest_release() -> tuple[bool, str]:
    """返回 (查询是否可用, 最新非草稿 Release 的 tag)。

    不用 `/releases/latest`：它只认最新非 prerelease，存在稳定版时会对后续 beta 误报落后。
    """
    token = get_github_token()
    if not token:
        return False, ""
    code, data = github_api("GET", f"/repos/{get_repo_slug()}/releases?per_page=5", token, timeout=10)
    if code == 200:
        releases = [r for r in data if isinstance(r, dict) and not r.get("draft")] if isinstance(data, list) else []
        return True, (releases[0].get("tag_name", "") if releases else "")
    return False, ""


def create_github_release(tag_name: str, version: str) -> bool:
    """按已推送的 tag 补建 GitHub Release：beta ⇒ prerelease，正文取 CHANGELOG 段。

    幂等：同 tag 的 Release 已存在则跳过。失败只告警不抛错——调用点已推 tag 并即将发 npm，
    此处阻断只会留下「tag 已占号但未发布」的半态。
    """
    token = get_github_token()
    if not token:
        print("  ⚠️ 未取得 GitHub token（GITHUB_TOKEN / GH_TOKEN / git 凭据），跳过 Release 创建")
        return False
    slug = get_repo_slug()
    code, data = github_api("GET", f"/repos/{slug}/releases/tags/{tag_name}", token)
    if code == 200:
        print(f"  ℹ️ GitHub Release {tag_name} 已存在，跳过创建")
        return True
    if code != 404:
        print(f"  ⚠️ 查询 GitHub Release 失败 (HTTP {code})：{data.get('message', '')}")
        return False
    body = changelog_section(version)
    payload: dict[str, object] = {
        "tag_name": tag_name,
        "name": tag_name,
        "draft": False,
        "prerelease": bool(parse_semver(version)[3]),
        "generate_release_notes": not body,
    }
    if body:
        payload["body"] = body
    else:
        # 不传则以「上一个 Release」为基线——Release 缺席时基线会跨过多个 tag
        previous_tag = get_previous_tag(tag_name)
        if previous_tag:
            payload["previous_tag_name"] = previous_tag
    code, data = github_api("POST", f"/repos/{slug}/releases", token, payload)
    if code == 201:
        print(f"  ✅ GitHub Release 已创建：{data.get('html_url', tag_name)}")
        return True
    print(f"  ⚠️ GitHub Release 创建失败 (HTTP {code})：{data.get('message', '')}")
    return False


def cmd_status() -> None:
    """只读状态诊断。"""
    print("=" * 60)
    print("📋 Atlas 仓库发版状态诊断")
    print("=" * 60)

    git_state = get_git_state()
    proxy_ok = is_proxy_alive(DEFAULT_PROXY_PORT)
    dist_tags = get_npm_dist_tags()
    next_ver = compute_next_beta_version()

    pkg_ver = ""
    try:
        pkg_ver = json.loads((ROOT_DIR / "package.json").read_text(encoding="utf-8")).get("version", "")
    except Exception:
        pass

    print(f"🌐 本地 7897 代理状态 : {'🟢 监听中 (可用)' if proxy_ok else '🔴 未启动 (git push 可能超时)'}")
    print(f"🌿 当前 Git 分支      : {git_state['branch']}")
    print(f"📦 package.json 版本   : {pkg_ver}")
    print(f"🏷️  最新 Git Tag       : {git_state['latest_git_tag']}")
    print(f"🚀 NPM 当前发布版本   : latest={dist_tags.get('latest', 'none')}, beta={dist_tags.get('beta', 'none')}")
    rel_ok, rel_tag = get_github_latest_release()
    if not rel_ok:
        rel_line = "查询不可用（无 token / 网络受阻）"
    elif not rel_tag:
        rel_line = "无（下次发版自动创建）"
    elif rel_tag != git_state["latest_git_tag"]:
        rel_line = f"{rel_tag} ⚠️ 落后最新 tag（下次发版自动补建）"
    else:
        rel_line = rel_tag
    print(f"🐙 GitHub 最新 Release : {rel_line}")
    print(f"⏭️  推导下一个发版版本 : v{next_ver}")

    if git_state["dirty"]:
        print("\n⚠️ 工作区存在未提交的改动：")
        print(run_cmd("git status -s", check=False).stdout.strip())
    else:
        print("\n✨ 工作区干净，无未暂存改动")

    if git_state["unpushed"]:
        print(f"\n📌 本地领先远端 {len(git_state['unpushed'])} 个未推送提交：")
        for c in git_state["unpushed"]:
            print(f"  • {c}")
    else:
        print("📌 本地提交已全部同步至远端 (ahead 0)")
    print("=" * 60)


def _check_clean_worktree_for_release(
    allowed_paths: frozenset[str] = frozenset(),
) -> list[str]:
    """用 `git status --porcelain -z` 列出 `allowed_paths` 之外的未提交改动（含未跟踪与 R/C 原路径）。

    禁止对 `-z` stdout 做 `.strip()`，否则首条 `" M foo.py\\0"` 会丢前导空格导致截断路径首字母。
    """
    dirty_out = run_cmd(["git", "status", "--porcelain", "-z"], use_proxy=False).stdout
    tokens = dirty_out.split("\0")
    strays: list[str] = []
    seen: set[str] = set()
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        i += 1
        if not entry:
            continue
        xy = entry[:2]
        new_path = entry[3:]
        orig_path = ""
        if (xy[0] in "RC" or xy[1] in "RC") and i < len(tokens):
            orig_path = tokens[i]
            i += 1
        for path in (new_path, orig_path):
            if path and path not in allowed_paths and path not in seen:
                seen.add(path)
                strays.append(path)
    return strays


def cmd_release(target_version: str | None = None, auto: bool = False, dry_run: bool = False,
                full_tests: bool = False, local_publish: bool = False,
                skip_local_preflight: bool = False) -> None:
    """执行发布流程。"""
    next_ver = compute_next_beta_version(target_version)
    tag_name = f"v{next_ver}"

    print(f"\n🚀 准备执行发布流程：目标版本 = {tag_name}")
    if dry_run:
        print("🔍 [DRY RUN 模式]：只做检查与模拟，不实际提交、打标签、推送与发布 NPM\n")

    # 0.5 脏树前置校验（在代理交互提示、测试与版本同步之前拦截，防白跑与留脏版本文件）
    pre_strays = _check_clean_worktree_for_release(frozenset())
    if pre_strays:
        msg = (
            "工作树存在未提交改动(会在测试/版本同步前拒发以防白跑或卷入发版 chore)——请先分流:\n  "
            + "\n  ".join(pre_strays[:10])
            + ("\n  …" if len(pre_strays) > 10 else "")
        )
        if not dry_run:
            raise RuntimeError(msg)
        print(f"⚠️ [DRY RUN 警告] {msg}")

    # 1. 代理检查
    if not is_proxy_alive(DEFAULT_PROXY_PORT):
        print(f"⚠️ 警告：本地端口 {DEFAULT_PROXY_PORT} 未监听，Git 推送可能因网络受阻。")
        if not auto and not dry_run:
            ans = input("是否继续尝试推送？[y/N]: ").strip().lower()
            if ans != "y":
                print("已取消发布。")
                return

    # 1.5 发版提交白名单（复盘 R5）：HEAD 若是预制发版 chore，先于测试门禁查夹带
    check_release_commit_scope()

    # 1.6 装配快照只读前置（RFC-20261231-03 G/P8）：正式发版（含 --auto）在预制提交
    #     核查后、版本写入前运行；--check/--dry-run 不录制、不写。
    if not dry_run:
        print("\n⏳ 正在检查装配快照基线（隔离 worktree 只读前置）...")
        run_golden_preflight()
        print("  ✅ 装配快照基线一致（8/8）")

    # 2. 测试门禁（默认按上一个发布 tag 的批次改动挑测试；--full-tests 强制全量）
    run_test_suite(full=full_tests, skip_preflight=skip_local_preflight)

    # 3. 版本同步（先快照，供版本敏感复检失败时回滚）
    print(f"\n📝 正在同步版本号到 {next_ver}...")
    version_snapshot = {
        p: (ROOT_DIR / p).read_bytes()
        for p in sorted(VERSION_TARGETS) if (ROOT_DIR / p).is_file()
    }
    mod_files = sync_version_files(next_ver, dry_run=dry_run)
    # 2026-10-25 加固(beta.8 教训:并行会话在途改动被 chore 卷入发布):版本落点同步后,
    # 工作树里若还有「版本落点之外」的未提交改动 ⇒ 拒绝发版(等维护者分流)。
    if not dry_run:
        mod_set = frozenset(m.split(" → ")[-1].strip() for m in mod_files)
        strays = _check_clean_worktree_for_release(mod_set)
        if strays:
            raise RuntimeError(
                "工作树存在版本落点之外的未提交改动(会被卷入发版 chore)——请先分流:\n  "
                + "\n  ".join(strays[:10])
                + ("\n  …" if len(strays) > 10 else ""))

    # 3.5 版本同步后复检（2026-12-07 事故防线：旧版本上跑测试会漏掉跨门槛断言）
    if not dry_run:
        try:
            run_version_sensitive_tests()
        except Exception:
            for rel, data in version_snapshot.items():
                (ROOT_DIR / rel).write_bytes(data)
            print("  ↩️ 已回滚版本落点，工作树恢复同步前状态。")
            raise

    if mod_files:
        print(f"  已更新版本落点文件: {', '.join(mod_files)}")
    else:
        print("  所有版本落点已是目标版本。")

    if dry_run:
        print("\n✅ DRY RUN 检查全部通过！")
        return

    # 4. 提交发版 chore (若有改动)
    git_st = run_cmd("git status -s", check=False).stdout.strip()
    if git_st:
        print(f"\n📦 正在提交发版 commit: chore(release): {tag_name}")
        run_cmd("git add -A")
        run_cmd(f'git commit -m "chore(release): {tag_name}"')
    else:
        print("\n📦 无新增改动，复用现有提交发版。")

    # 4.5 发版提交白名单复查（复盘 R5）：`git add -A` 建出的 chore 提交必须只含版本落点
    check_release_commit_scope()

    # 5. 先推 main；tag 与 npm 等 CI 全绿后再产生（坏包不进 npm，版本号不被占用）
    print("📤 正在通过代理推送 main 到 GitHub origin...")
    run_cmd("git push origin main", use_proxy=True)
    head_sha = run_cmd("git rev-parse HEAD", check=False).stdout.strip()
    run_release_full_ci_and_wait(head_sha, next_ver)

    # 6. 打 Tag 并推送
    print(f"🏷️  创建标签: {tag_name} -> {head_sha[:7]}")
    run_cmd(["git", "tag", "-f", tag_name, head_sha])
    run_cmd(f"git push -f origin {tag_name}", use_proxy=True)
    print("  ✅ Git 提交与 Tag 推送成功！")

    # 7. 发布通道：默认交给 tag 触发的 publish.yml（npm Trusted Publishing / OIDC，
    #    无长期 token；同时补建 GitHub Release）。--local-publish 保留旧的本机发布兜底。
    if local_publish:
        print("\n🐙 正在创建 GitHub Release...")
        try:
            create_github_release(tag_name, next_ver)
        except Exception as e:
            print(f"  ⚠️ GitHub Release 创建异常（不阻断发版）：{e}")
        print(f"\n📦 正在发布 NPM 包 {PKG_NAME}@{next_ver} (--tag beta)...")
        run_cmd("npm publish --tag beta")
        print(f"🔖 更新 NPM dist-tag latest -> {next_ver}...")
        run_cmd(f"npm dist-tag add {PKG_NAME}@{next_ver} latest")
    else:
        print("\n⏳ 已推送 tag；由 GitHub Actions「Publish to npm」用 OIDC 发布并补建 Release"
              "（无需 npm token）。")

    # 8. 轮询验证（OIDC 通道需等工作流启动，给足窗口）
    ok = verify_npm_live(next_ver, max_wait_sec=180 if local_publish else 600)
    if ok:
        print(f"\n🎉 恭喜！{PKG_NAME}@{next_ver} 已正式在 NPM 生效！")
    else:
        print(f"\n⚠️ 提示：NPM 后台处理仍在队列中，稍后运行 `npm view {PKG_NAME} dist-tags` 即可查看。")


def main() -> None:
    parser = argparse.ArgumentParser(description="Atlas 项目一键发版自动化工具")
    parser.add_argument("--status", action="store_true", help="只读诊断当前状态")
    parser.add_argument("--check", action="store_true", help="运行测试与校验，模拟发版")
    parser.add_argument("--dry-run", action="store_true", help="模拟发版，不执行写盘和发布")
    parser.add_argument("--auto", "-y", action="store_true", help="全自动执行，无需二次确认")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--full-tests", action="store_true",
                            help="强制跑全量回归套件（默认按上一个发布 tag 的批次改动挑测试）")
    mode_group.add_argument("--skip-local-preflight", action="store_true",
                            help="仅跳过本地 preflight（保留规范一致性测试、版本敏感复检与远端全量 CI 闸；"
                                 "搭配 --check 时因干跑跳过后两者，实际只跑 test_canonical_consistency.py）")
    parser.add_argument("--version", "-v", type=str, default=None, help="显式指定目标版本号")
    parser.add_argument("--publish-only", type=str, default=None,
                        help="CI 红后修复续跑：按已提交版本等 CI 全绿后打 tag/Release/publish")
    parser.add_argument("--local-publish", action="store_true",
                        help="旧通道：本机直接 npm publish（需 npm 登录/令牌）；缺省走 tag 触发的 OIDC 工作流")
    parser.add_argument("--export-golden-candidate", metavar="DIR", default=None,
                        help="显式导出隔离录制的装配快照候选到全新空目录（不写工作区）")
    parser.add_argument("--golden-base", default=None,
                        help="候选导出绑定的基线提交（完整小写 SHA；默认 HEAD）")
    args = parser.parse_args()

    if args.golden_base is not None and not args.export_golden_candidate:
        parser.error("--golden-base 仅与 --export-golden-candidate 搭配")
    if args.export_golden_candidate:
        out_dir = export_golden_candidate(args.export_golden_candidate, base_sha=args.golden_base)
        print(f"✅ 已导出装配快照候选：{out_dir}")
        return

    if args.status:
        cmd_status()
    elif args.publish_only:
        cmd_publish_only(args.publish_only)
    elif args.check or args.dry_run:
        cmd_release(target_version=args.version, auto=True, dry_run=True,
                    full_tests=args.full_tests, local_publish=args.local_publish,
                    skip_local_preflight=args.skip_local_preflight)
    else:
        cmd_release(target_version=args.version, auto=args.auto, dry_run=False,
                    full_tests=args.full_tests, local_publish=args.local_publish,
                    skip_local_preflight=args.skip_local_preflight)


if __name__ == "__main__":
    ensure_utf8_stdio()
    main()
