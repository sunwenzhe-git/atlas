#!/usr/bin/env python3
"""RFC-20261205-03：升级前副本漂移清单 + 多平台自检遍历；
RFC-20261226-01 §2.1 / §2.6①：平台文件先证归属再落盘。

覆盖三面：
  1. `pkg_digest.copy_drift` 的比对面与兼容口径（健康零漂移 / 改 / 删 / 增 /
     旧基线顶层文件不误报 / 无 MANIFEST / 半态）；
  2. `install.py --update` 的漂移前置门（拒 / `--force` / `--dry-run`）与
     三平台 skill 副本完整性；
  3. 平台写回：MANIFEST.platform 登记、旧装配凭旧值无人值守升级、无主同名（skill 与
     无旧值的 agent 同判）/ 本地已改 / 链接 / 损坏清单的指名停止与零写入（干跑同判）、
     自动清退边界、
     `--no-skill` 与未选平台不丢基线、中途失败与替换前复核。

关键不变式：比的是「副本现状 vs 副本自带 MANIFEST 基线」，不是「副本 vs 源包」；
未手改的旧副本零漂移 ⇒ 照常升级（D93 的「每次升级被逼 --force」不复现）。
平台面同理：归属证据只认清单里的旧值，git 干净不算授权，`--force` 不替代归属。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from _platform import make_dir_link

PKG_ROOT = Path(__file__).resolve().parents[1]
INSTALL = PKG_ROOT / "install.py"
EXPECTED_DIRS = ("shared", "rings", "apply", "scripts", "templates",
                 "adapters", "validators", "patches", "_support", "extensions")


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pd = _load("pkg_digest", "scripts/pkg_digest.py")


def _env() -> dict:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "LANG": "C.UTF-8",
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "ATLAS_PYTHON": sys.executable,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }
    for key in ("SYSTEMROOT", "WINDIR", "PATHEXT", "COMSPEC", "TEMP", "TMP"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _run_pkg(pkg: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(pkg / "install.py"), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=_env(), timeout=240,
    )


def _run_install(*args: str) -> subprocess.CompletedProcess:
    return _run_pkg(PKG_ROOT, *args)


def _fixture(tmp_path: Path, *, manifest: bool = True) -> Path:
    """最小装配态：shared/scripts/validators + LICENSE/NOTICE + VERSION/MANIFEST。"""
    atlas = tmp_path / ".atlas"
    (atlas / "shared").mkdir(parents=True)
    (atlas / "scripts").mkdir()
    (atlas / "validators").mkdir()
    (atlas / "shared" / "a.txt").write_text("A", encoding="utf-8")
    (atlas / "scripts" / "b.py").write_text("B", encoding="utf-8")
    (atlas / "validators" / "c.py").write_text("C", encoding="utf-8")
    (atlas / "LICENSE").write_text("L", encoding="utf-8")
    (atlas / "NOTICE").write_text("N", encoding="utf-8")
    (atlas / "package.json").write_text('{"version": "0.0.0"}', encoding="utf-8")
    (atlas / "VERSION").write_text("d\n2026-12-05\n/tmp\n", encoding="utf-8")
    if manifest:
        files = pd.manifest(atlas)["files"]
        # 源包基线会含 skills/*；旧基线可能含 tests/* —— 都必须被比对面过滤掉。
        files["skills/atlas-x/SKILL.md"] = "deadbeef"
        files["tests/old.py"] = "deadbeef"
        (atlas / "MANIFEST.json").write_text(
            json.dumps({"digest": "d", "files": files}), encoding="utf-8")
    return atlas


def _drift(atlas: Path) -> dict:
    return pd.copy_drift(atlas, atlas / "MANIFEST.json", EXPECTED_DIRS)


def test_copy_drift_healthy_is_empty_and_filters_source_only_keys(tmp_path) -> None:
    """健康副本零漂移；基线里的 skills/tests 键不得判 deleted（双评 Critical）。"""
    d = _drift(_fixture(tmp_path))
    assert d["state"] == "ok", d
    assert d["modified"] == [] and d["added"] == [] and d["deleted"] == [], d


def test_copy_drift_reports_modified_deleted_added(tmp_path) -> None:
    atlas = _fixture(tmp_path)
    (atlas / "shared" / "a.txt").write_text("A2", encoding="utf-8")
    d = _drift(atlas)
    assert d["modified"] == ["shared/a.txt"], d

    (atlas / "scripts" / "b.py").unlink()
    d = _drift(atlas)
    assert d["deleted"] == ["scripts/b.py"], d

    (atlas / "validators" / "extra.py").write_text("X", encoding="utf-8")
    d = _drift(atlas)
    assert d["added"] == ["validators/extra.py"], d


def test_copy_drift_top_level_file_not_falsely_added(tmp_path) -> None:
    """旧基线缺少顶层文件（如 package.json）时，不得报 added（旧基线兼容）。"""
    atlas = _fixture(tmp_path)
    data = json.loads((atlas / "MANIFEST.json").read_text(encoding="utf-8"))
    data["files"].pop("LICENSE")
    data["files"].pop("package.json")
    (atlas / "MANIFEST.json").write_text(json.dumps(data), encoding="utf-8")
    d = _drift(atlas)
    assert d["state"] == "ok", d
    assert d["added"] == [], d


def test_copy_drift_reports_package_json_modified(tmp_path) -> None:
    """package.json 已入摘要白名单：副本手改必须指名（RFC-20261205-03 另批）。"""
    atlas = _fixture(tmp_path)
    (atlas / "package.json").write_text('{"version": "9.9.9"}', encoding="utf-8")
    d = _drift(atlas)
    assert d["modified"] == ["package.json"], d


def test_copy_drift_unverifiable_without_manifest(tmp_path) -> None:
    atlas = _fixture(tmp_path, manifest=False)
    d = _drift(atlas)
    assert d["state"] == "unverifiable", d
    assert "MANIFEST" in d["reason"], d


def test_copy_drift_unverifiable_on_half_state(tmp_path) -> None:
    atlas = _fixture(tmp_path)
    (atlas / "VERSION").write_text("other\n2026-12-05\n/tmp\n", encoding="utf-8")
    d = _drift(atlas)
    assert d["state"] == "unverifiable", d
    assert "半态" in d["reason"], d


def _first_install(root: Path) -> None:
    r = _run_install("--target", str(root), "--no-skill", "--no-wiring")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (root / ".atlas" / "MANIFEST.json").is_file()


def test_update_refuses_copy_drift_and_force_or_dry_run(tmp_path) -> None:
    """升级前漂移门：改 ⇒ 拒并指名；--force ⇒ 放行；--dry-run ⇒ 预测拒绝且零落盘。"""
    root = tmp_path / "proj"
    root.mkdir()
    _first_install(root)

    r = _run_install("--update", "--target", str(root), "--no-skill", "--no-wiring")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "副本相对装配基线有漂移" not in r.stdout, r.stdout

    target = root / ".atlas" / "shared" / "global-rules.md"
    target.write_text(target.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8")
    r = _run_install("--update", "--target", str(root), "--no-skill", "--no-wiring")
    assert r.returncode == 2, r.stdout + r.stderr
    assert ".atlas/shared/global-rules.md" in r.stdout, r.stdout

    r = _run_install("--update", "--target", str(root), "--no-skill", "--no-wiring", "--force")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "放弃漂移保护" in r.stdout, r.stdout

    target.write_text(target.read_text(encoding="utf-8") + "\nlocal edit again\n", encoding="utf-8")
    before = target.read_bytes()
    r = _run_install("--update", "--target", str(root), "--no-skill", "--no-wiring", "--dry-run")
    assert r.returncode == 2, r.stdout + r.stderr
    assert target.read_bytes() == before, "dry-run 真改了副本文件"


def test_update_refuses_deleted_and_added_copy(tmp_path) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    _first_install(root)

    (root / ".atlas" / "shared" / "global-rules.md").unlink()
    r = _run_install("--update", "--target", str(root), "--no-skill", "--no-wiring")
    assert r.returncode == 2, r.stdout + r.stderr
    assert ".atlas/shared/global-rules.md" in r.stdout, r.stdout

    (root / ".atlas" / "validators" / "extra.py").write_text("X", encoding="utf-8")
    r = _run_install("--update", "--target", str(root), "--no-skill", "--no-wiring")
    assert r.returncode == 2, r.stdout + r.stderr
    assert ".atlas/validators/extra.py" in r.stdout, r.stdout


def test_install_copies_skills_to_every_platform(tmp_path) -> None:
    """三平台预建 ⇒ 每个平台都装到全部 atlas-* skill（自检遍历全平台）。"""
    root = tmp_path / "proj"
    platforms = (".agents/skills", ".claude/skills", ".codex/skills")
    for rel in platforms:
        (root / rel).mkdir(parents=True)
    personal = root / ".agents/skills/atlas-apply/SKILL.md.atlas-tmp"
    personal.parent.mkdir()
    personal.write_bytes(b"host note")

    r = _run_install("--target", str(root), "--no-wiring")
    assert r.returncode == 0, r.stdout + r.stderr

    assert personal.read_bytes() == b"host note"
    skills = sorted(p.name for p in (PKG_ROOT / "skills").iterdir() if p.is_dir())
    assert skills, "源包 skills/ 为空，判据失效"
    for rel in platforms:
        for name in skills:
            assert (root / rel / name / "SKILL.md").is_file(), f"{rel}/{name}/SKILL.md 缺失"


def test_install_skips_codex_skills_when_only_bare_codex_dir_exists(tmp_path) -> None:
    """仅存在 `.codex/`（无 `.codex/skills/`）时默认走 `.agents/skills/`，不再多造 `.codex/skills/`。"""
    root = tmp_path / "proj"
    (root / ".codex").mkdir(parents=True)
    (root / ".codex" / "config.toml").write_text("# codex config\n", encoding="utf-8")

    r = _run_install("--target", str(root), "--no-wiring")
    assert r.returncode == 0, r.stdout + r.stderr

    assert (root / ".agents" / "skills" / "atlas-apply" / "SKILL.md").is_file()
    assert not (root / ".codex" / "skills").exists()



# ---------------------------------------------------------------- RFC-20261226-01 §2.1 / §2.6①：平台写回先证归属

# 复制源包做「上一版」夹具时跳过的非装配目录（install.py 只读装配集）。
_PKG_COPY_SKIP = {"node_modules", ".git", ".atlas", ".pytest_cache", "__pycache__", "docs",
                  "research", "proposals", "duty-review", ".github", "archive", "tests", "bin"}
_APPLY_SKILL = ".agents/skills/atlas-apply/SKILL.md"
_AGENT = ".agents/atlas-reviewer.md"


def _copy_pkg(src: Path, dst: Path) -> None:
    top = src.resolve()

    def _ignore(directory: str, names: list[str]) -> list[str]:
        if Path(directory).resolve() == top:
            return [n for n in names if n in _PKG_COPY_SKIP]
        return [n for n in names if n == "__pycache__"]

    shutil.copytree(src, dst, ignore=_ignore)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(root: Path) -> dict:
    return json.loads((root / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))


def _write_manifest(root: Path, data: dict) -> None:
    (root / ".atlas" / "MANIFEST.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _tree(root: Path) -> dict:
    """目标树快照（文件摘要 / 目录 / 链接目标）——「零写入」断言的基面。"""
    out: dict = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            out[rel] = "link:" + os.readlink(p)
        elif p.is_dir():
            out[rel + "/"] = "dir"
        else:
            out[rel] = _sha(p)
    return out


def _full_install(root: Path, *extra: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    r = _run_install("--target", str(root), "--no-wiring", *extra)
    assert r.returncode == 0, r.stdout + r.stderr


def _update(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return _run_install("--update", "--target", str(root), "--no-wiring", *extra)


@pytest.fixture(scope="module")
def pkg_prev(tmp_path_factory) -> Path:
    """上一版包：`atlas-apply` 的 SKILL.md 比来包多一行（有变化的 skill）；
    agent 与来包逐字节相同（无变化的 agent）。"""
    pkg = tmp_path_factory.mktemp("pkg-prev") / "pkg"
    _copy_pkg(PKG_ROOT, pkg)
    skill = pkg / "skills" / "atlas-apply" / "SKILL.md"
    skill.write_text(skill.read_text(encoding="utf-8") + "\nprevious assembly marker\n",
                     encoding="utf-8")
    return pkg


def _legacy_install(pkg: Path, root: Path) -> None:
    """旧版装配态：平台文件由旧安装器整目录拷入，MANIFEST 只有 {digest, files}
    （无平台段，files 不含 agents）。"""
    root.mkdir(parents=True, exist_ok=True)
    r = _run_pkg(pkg, "--target", str(root), "--no-wiring")
    assert r.returncode == 0, r.stdout + r.stderr
    m = _manifest(root)
    m.pop("platform", None)
    m["files"] = {k: v for k, v in m["files"].items() if not k.startswith("agents/")}
    _write_manifest(root, m)


def _load_install():
    spec = importlib.util.spec_from_file_location("install_platform_under_test", INSTALL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_install_registers_platform_paths_and_digests(tmp_path) -> None:
    """首装把平台实际落点与逐文件摘要写进 MANIFEST.platform（与源包 files 分列）；
    agents/ 同时入源包摘要。"""
    root = tmp_path / "proj"
    for rel in (".agents/skills", ".claude/skills", ".claude/agents"):
        (root / rel).mkdir(parents=True)
    _full_install(root)
    m = _manifest(root)
    assert "agents/atlas-reviewer.md" in m["files"], "agents/ 须入源包摘要"
    assert isinstance(m.get("platform"), dict), "MANIFEST 须含平台段 platform"
    plat = m["platform"]
    for rel, src in ((_APPLY_SKILL, "skills/atlas-apply/SKILL.md"),
                     (".claude/skills/atlas-structure/references/spec-writing.md",
                      "skills/atlas-structure/references/spec-writing.md"),
                     (_AGENT, "agents/atlas-reviewer.md"),
                     (".claude/agents/atlas-reviewer.md", "agents/atlas-reviewer.md")):
        assert plat[rel] == _sha(root / rel) == _sha(PKG_ROOT / src), rel
    assert all(v == _sha(root / k) for k, v in plat.items()), "平台段登记值必须等于盘上内容"
    assert not any(rel.startswith((".codex/", ".atlas/")) for rel in plat), sorted(plat)


def test_update_upgrades_unmodified_legacy_assembly_unattended(pkg_prev, tmp_path) -> None:
    """上一版未改动的真实装配（skill 有变化、agent 无变化）⇒ 无人值守升级：
    变化件凭旧文件值替换，无变化 agent 不动，平台落点转为登记；干跑预览同一计划且零落盘。"""
    root = tmp_path / "proj"
    _legacy_install(pkg_prev, root)
    skill, agent = root / _APPLY_SKILL, root / _AGENT
    assert skill.read_bytes() != (PKG_ROOT / "skills/atlas-apply/SKILL.md").read_bytes()
    before = _tree(root)
    dry = _update(root, "--dry-run")
    assert dry.returncode == 0, dry.stdout + dry.stderr
    assert "[dry-run]" in dry.stdout and "替换 1" in dry.stdout, dry.stdout
    assert _tree(root) == before, "干跑真改了目标树"

    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "归属无法证明" not in r.stdout and "备份" not in r.stdout, r.stdout
    assert skill.read_bytes() == (PKG_ROOT / "skills/atlas-apply/SKILL.md").read_bytes()
    assert agent.read_bytes() == (PKG_ROOT / "agents/atlas-reviewer.md").read_bytes()
    plat = _manifest(root)["platform"]
    assert plat[_APPLY_SKILL] == _sha(skill) and plat[_AGENT] == _sha(agent)
    assert ".agents/skills/atlas-e2e/SKILL.md" in plat, "未变化的 skill 也须转为平台登记"


def test_update_refuses_legacy_skill_edited_after_install(pkg_prev, tmp_path) -> None:
    """M407：旧装配里被本地改过的 skill 文件——盘上内容不匹配旧文件值即归属无从证明
    ⇒ 指名停止、零写入；`--force` 不覆盖无主同名文件；干跑与实跑同判。"""
    root = tmp_path / "proj"
    _legacy_install(pkg_prev, root)
    rel = ".agents/skills/atlas-e2e/SKILL.md"  # 上一版与来包相同的 skill，旧值在案
    (root / rel).write_text("local rewrite\n", encoding="utf-8")
    before = _tree(root)
    for extra in ((), ("--force",), ("--dry-run",), ("--dry-run", "--force")):
        r = _update(root, *extra)
        assert r.returncode == 2, (extra, r.stdout + r.stderr)
        assert "归属无法证明" in r.stdout and "无主同名" in r.stdout and rel in r.stdout, (
            extra, r.stdout)
        assert _tree(root) == before, f"{extra} 写入了目标树"


def test_update_overrides_registered_local_edit_only_with_force(tmp_path) -> None:
    """M407：已登记（路径归属可证）但本地改过的平台文件 ⇒ 默认指名停止；
    `--force` 只覆盖这一类普通文件，覆盖后登记值随来包更新。"""
    root = tmp_path / "proj"
    _full_install(root)
    rel = ".agents/skills/atlas-e2e/SKILL.md"
    (root / rel).write_text("local edit\n", encoding="utf-8")
    r = _update(root)
    assert r.returncode == 2 and "本地已改" in r.stdout and rel in r.stdout, r.stdout
    assert (root / rel).read_text(encoding="utf-8") == "local edit\n"
    r = _update(root, "--force")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "本地已改" in r.stdout and rel in r.stdout, r.stdout
    assert (root / rel).read_bytes() == (PKG_ROOT / "skills/atlas-e2e/SKILL.md").read_bytes()
    assert _manifest(root)["platform"][rel] == _sha(root / rel)


def test_fresh_install_refuses_unowned_skill_and_restores_identical(tmp_path) -> None:
    """M407：目标里先有同名 skill 文件、内容不同于来包且无旧值 ⇒ 指名停止（`.atlas` 都不建），
    `--force` 同样不覆盖；内容等于来包 ⇒ 幂等恢复并登记；额外文件与自建目录原样保留。"""
    root = tmp_path / "proj"
    skill = root / _APPLY_SKILL
    skill.parent.mkdir(parents=True)
    skill.write_text("mine\n", encoding="utf-8")
    own = root / ".agents/skills/my-own-skill/SKILL.md"
    own.parent.mkdir(parents=True)
    own.write_text("user skill\n", encoding="utf-8")
    before = _tree(root)
    for extra in ((), ("--force",), ("--dry-run",)):
        r = _run_install("--target", str(root), "--no-wiring", *extra)
        assert r.returncode == 2, (extra, r.stdout + r.stderr)
        assert "无主同名" in r.stdout and _APPLY_SKILL in r.stdout, (extra, r.stdout)
        assert _tree(root) == before, f"{extra} 写入了目标树"

    skill.write_bytes((PKG_ROOT / "skills/atlas-apply/SKILL.md").read_bytes())
    notes = root / ".agents/skills/atlas-apply/notes.md"
    notes.write_text("mine\n", encoding="utf-8")
    _full_install(root)
    plat = _manifest(root)["platform"]
    assert plat[_APPLY_SKILL] == _sha(skill)
    assert ".agents/skills/atlas-apply/notes.md" not in plat
    assert ".agents/skills/my-own-skill/SKILL.md" not in plat
    assert _update(root).returncode == 0
    assert notes.read_text(encoding="utf-8") == "mine\n"
    assert own.read_text(encoding="utf-8") == "user skill\n"


def test_update_retires_registered_files_only_and_prunes_empty_dirs(tmp_path) -> None:
    """自动清退只限「已登记且仍匹配旧值」的文件；清空的自有目录才修剪，平台根目录保留；
    干跑只预览。"""
    root = tmp_path / "proj"
    _full_install(root)
    gone = {".agents/skills/atlas-old/SKILL.md": "old skill\n",
            ".agents/skills/atlas-old/sub/x.md": "x\n",
            ".agents/skills/atlas-apply/references/gone.md": "gone\n"}
    m = _manifest(root)
    assert isinstance(m.get("platform"), dict), "MANIFEST 须含平台段 platform"
    for rel, text in gone.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        m["platform"][rel] = _sha(p)
    _write_manifest(root, m)
    before = _tree(root)
    dry = _update(root, "--dry-run")
    assert dry.returncode == 0, dry.stdout + dry.stderr
    assert "移除" in dry.stdout and all(rel in dry.stdout for rel in gone), dry.stdout
    assert _tree(root) == before, "干跑真清退了文件"

    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    for rel in gone:
        assert not (root / rel).exists(), rel
    assert not (root / ".agents/skills/atlas-old").exists(), "清空的退役目录应修剪"
    assert not (root / ".agents/skills/atlas-apply/references").exists(), "清空的子目录应修剪"
    assert (root / ".agents/skills").is_dir() and (root / _APPLY_SKILL).is_file()
    assert not set(gone) & set(_manifest(root)["platform"])


def test_update_keeps_extra_edited_retired_and_unregistered_files(tmp_path) -> None:
    """额外文件、被本地改过的退役文件、整目录未登记的 `atlas-*` 目录一律保留；
    被改过的退役文件退出登记并在当次指名。"""
    root = tmp_path / "proj"
    _full_install(root)
    files = {".agents/skills/atlas-old/SKILL.md": "old\n",          # 匹配旧值 ⇒ 清退
             ".agents/skills/atlas-old/mine.md": "mine\n",          # 未登记 ⇒ 保留
             ".agents/skills/atlas-old/sub/edited.md": "edited\n",  # 登记旧值不匹配 ⇒ 保留
             ".agents/skills/atlas-legacy/SKILL.md": "legacy\n"}    # 整目录未登记 ⇒ 保留
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    m = _manifest(root)
    assert isinstance(m.get("platform"), dict), "MANIFEST 须含平台段 platform"
    m["platform"][".agents/skills/atlas-old/SKILL.md"] = _sha(root / ".agents/skills/atlas-old/SKILL.md")
    m["platform"][".agents/skills/atlas-old/sub/edited.md"] = "0" * 64
    _write_manifest(root, m)
    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (root / ".agents/skills/atlas-old/SKILL.md").exists()
    for rel in (".agents/skills/atlas-old/mine.md", ".agents/skills/atlas-old/sub/edited.md",
                ".agents/skills/atlas-legacy/SKILL.md"):
        assert (root / rel).is_file(), f"{rel} 被删了"
        assert (root / rel).read_text(encoding="utf-8") == files[rel], rel
    assert "保留" in r.stdout and "edited.md" in r.stdout and "atlas-legacy" in r.stdout, r.stdout
    plat = _manifest(root)["platform"]
    assert "atlas-old" not in "".join(plat), sorted(plat)
    again = _update(root)
    assert again.returncode == 0 and "edited.md" not in again.stdout, again.stdout
    assert (root / ".agents/skills/atlas-old/sub/edited.md").is_file()


def test_update_no_skill_keeps_platform_baseline(tmp_path) -> None:
    """M409：`--no-skill` 不碰平台文件，MANIFEST.platform 原样携带（不丢此前平台基线）；
    以 `--no-skill` 首装的项目平台段为空，转全量升级后才登记。"""
    root = tmp_path / "bare"
    root.mkdir()
    _full_install(root, "--no-skill")
    assert _manifest(root).get("platform") == {}, "--no-skill 首装不得凭空登记平台文件"
    _update(root)
    plat = _manifest(root).get("platform") or {}
    assert plat.get(_APPLY_SKILL) == _sha(root / _APPLY_SKILL), "全量升级后须登记平台落点"
    assert plat.get(_AGENT) == _sha(root / _AGENT)
    plat0 = plat

    before = _tree(root / ".agents")
    r = _update(root, "--no-skill")
    assert r.returncode == 0, r.stdout + r.stderr
    assert _manifest(root).get("platform") == plat0, "--no-skill 丢了此前平台基线"
    assert _tree(root / ".agents") == before


def test_update_keeps_baseline_of_unselected_platform(tmp_path) -> None:
    """平台目录本次未被选中（已不存在）⇒ 其登记项原样携带，不重建、不清退。"""
    root = tmp_path / "proj"
    (root / ".claude/skills").mkdir(parents=True)
    _full_install(root)
    plat0 = _manifest(root).get("platform") or {}
    assert any(rel.startswith(".claude/skills/") for rel in plat0), "须登记 .claude 平台落点"
    shutil.rmtree(root / ".claude")
    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    plat1 = _manifest(root).get("platform") or {}
    assert {k: v for k, v in plat1.items() if k.startswith(".claude/")} == \
        {k: v for k, v in plat0.items() if k.startswith(".claude/")}, "未选平台的登记项须原样携带"
    assert not (root / ".claude").exists()
    assert any(k.startswith(".agents/skills/") for k in plat1), "默认平台目录照常装配并登记"

    # .agents 仍用于 agent 文件，不代表其下的 skills 也被选中。
    (root / ".claude/skills").mkdir(parents=True)
    shutil.rmtree(root / ".agents/skills")
    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    plat2 = _manifest(root)["platform"]
    assert {k: v for k, v in plat2.items() if k.startswith(".agents/skills/")} == \
        {k: v for k, v in plat1.items() if k.startswith(".agents/skills/")}
    assert not (root / ".agents/skills").exists()


def test_update_refuses_linked_platform_dir_with_zero_writes(tmp_path) -> None:
    """M408：平台目录是链接 ⇒ 拒绝经链接写入（越界防护）；干跑与实跑同判且零写入，
    链接与其指向的目录原样。"""
    root = tmp_path / "proj"
    (root / ".claude/skills").mkdir(parents=True)
    _full_install(root)
    outside = tmp_path / "outside"
    (outside / "atlas-apply").mkdir(parents=True)
    (outside / "atlas-apply" / "SKILL.md").write_text("outside\n", encoding="utf-8")
    shutil.rmtree(root / ".claude/skills")
    ok, err = make_dir_link(root / ".claude/skills", outside)
    assert ok, f"无法建立目录链接：{err}"
    before, outside_before = _tree(root), _tree(outside)
    for extra in (("--dry-run",), ("--force", "--dry-run"), ()):
        r = _update(root, *extra)
        assert r.returncode == 2, (extra, r.stdout + r.stderr)
        assert "链接" in r.stdout and ".claude/skills" in r.stdout, (extra, r.stdout)
        assert _tree(root) == before and _tree(outside) == outside_before, extra


def test_update_refuses_damaged_platform_manifest_with_zero_writes(tmp_path) -> None:
    """平台清单形态或路径非法 ⇒ 指名停止、零写入（含 `--no-skill`：不把坏段洗进新清单）；
    干跑与实跑同判。"""
    root = tmp_path / "proj"
    _full_install(root)
    good = _manifest(root)
    for bad in ({"../escape/.agents/skills/atlas-apply/SKILL.md": "a" * 64}, ["not", "a", "mapping"]):
        _write_manifest(root, {**good, "platform": bad})
        before = _tree(root)
        for extra in (("--dry-run",), ("--no-skill", "--dry-run"), ("--no-skill",), ()):
            r = _update(root, *extra)
            assert r.returncode == 2, (bad, extra, r.stdout + r.stderr)
            assert "平台清单" in r.stdout, (bad, extra, r.stdout)
            assert _tree(root) == before, (bad, extra)


def test_update_half_state_carries_platform_section_without_trusting_it(tmp_path) -> None:
    """半态（MANIFEST 与 VERSION 不配套）：平台段不作归属依据、不清退，但原样携带；
    重跑后恢复配套，不丢此前平台基线。半态下已登记文件的本地改动也按无主同名处理
    （旧值不作依据 ⇒ `--force` 不可越过）。"""
    root = tmp_path / "proj"
    _full_install(root)
    plat0 = _manifest(root).get("platform") or {}
    assert plat0, "首装须登记平台段"
    version = root / ".atlas" / "VERSION"

    def break_pairing() -> None:
        lines = version.read_text(encoding="utf-8").splitlines()
        version.write_text("\n".join(["f" * 16, *lines[1:]]) + "\n", encoding="utf-8")

    break_pairing()
    r = _update(root)
    assert r.returncode == 0 and "不配套" in r.stdout, r.stdout + r.stderr
    assert _manifest(root).get("platform") == plat0, "半态下平台段须原样携带"
    break_pairing()
    r = _update(root, "--no-skill")
    assert r.returncode == 0, r.stdout + r.stderr
    m = _manifest(root)
    assert m.get("platform") == plat0
    assert version.read_text(encoding="utf-8").splitlines()[0] == m["digest"]

    edited = root / ".agents/skills/atlas-e2e/SKILL.md"
    edited.write_text("local edit while unpaired\n", encoding="utf-8")
    break_pairing()
    before = _tree(root)
    r = _update(root, "--force")
    assert r.returncode == 2 and "无主同名" in r.stdout, r.stdout + r.stderr
    assert "本地已改" not in r.stdout, "半态下登记旧值不得充当归属依据"
    assert _tree(root) == before


def test_update_refuses_legacy_agent_that_differs_without_old_value(tmp_path) -> None:
    """M407：上一版 agent 与来包不同且无旧值 ⇒ 无主同名：指名停止、零写入，`--force` 不可越过，
    不自动移动或覆盖；维护者自行备份移走后重跑即写入并登记。"""
    pkg = tmp_path / "pkg-prev"
    _copy_pkg(PKG_ROOT, pkg)
    agent_src = pkg / "agents/atlas-reviewer.md"
    agent_src.write_text(agent_src.read_text(encoding="utf-8") + "\nprevious agent\n",
                         encoding="utf-8")
    root = tmp_path / "proj"
    _legacy_install(pkg, root)
    old = (root / _AGENT).read_bytes()
    before = _tree(root)
    for extra in ((), ("--force",), ("--dry-run",)):
        r = _update(root, *extra)
        assert r.returncode == 2, (extra, r.stdout + r.stderr)
        assert "无主同名" in r.stdout and _AGENT in r.stdout, (extra, r.stdout)
        assert "备份" in r.stdout, "报错须指引维护者自行备份后重跑"
        assert _tree(root) == before, f"{extra} 写入了目标树"
    assert not (root / ".atlas/runs/install-conflicts").exists()

    # 人工取舍：备份移走冲突件后重跑
    moved = tmp_path / "atlas-reviewer.md.local"
    shutil.move(str(root / _AGENT), str(moved))
    assert moved.read_bytes() == old
    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (root / _AGENT).read_bytes() == (PKG_ROOT / "agents/atlas-reviewer.md").read_bytes()
    assert _manifest(root)["platform"][_AGENT] == _sha(root / _AGENT)


def test_platform_write_interruption_restamps_actual_state_and_rerun_completes(
        tmp_path, monkeypatch, capsys) -> None:
    """中途失败：已写项按来包登记、未写项保留旧登记，基线按实况重落并给出人工处理指引，
    以 1 退出；重跑同一命令无需 `--force` 即可续装。"""
    root = tmp_path / "proj"
    _full_install(root)
    e2e = root / ".agents/skills/atlas-e2e/SKILL.md"
    grill = root / ".agents/skills/atlas-grill/SKILL.md"
    e2e.unlink()
    grill.unlink()
    m = _manifest(root)
    assert isinstance(m.get("platform"), dict), "MANIFEST 须含平台段 platform"
    for rel in (".agents/skills/atlas-e2e/SKILL.md", ".agents/skills/atlas-grill/SKILL.md"):
        m["platform"][rel] = "0" * 64  # 上一版旧值；盘上文件已不在 ⇒ 计划写入
    _write_manifest(root, m)

    mod = _load_install()
    assert callable(getattr(mod, "platform_plan", None)), "install.py 须提供平台写回计划函数"
    real_replace = os.replace

    def flaky_replace(src, dst, *a, **kw):
        if Path(dst).parent.name == "atlas-grill":
            raise OSError(28, "simulated no space left on device")
        return real_replace(src, dst, *a, **kw)

    monkeypatch.setattr(os, "replace", flaky_replace)
    monkeypatch.setattr(sys, "argv", ["install.py", "--update", "--target", str(root), "--no-wiring"])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    out = capsys.readouterr().out
    assert exc.value.code == 1
    assert "中断" in out and ".agents/skills/atlas-grill/SKILL.md" in out, out
    assert e2e.is_file() and not grill.exists()
    assert not list(grill.parent.glob("*.atlas-tmp")), "失败后遗留临时件"
    m = _manifest(root)
    assert m["platform"][".agents/skills/atlas-e2e/SKILL.md"] == _sha(e2e), "已写项未按实况登记"
    assert m["platform"][".agents/skills/atlas-grill/SKILL.md"] == "0" * 64, "未写项不得登记为来包内容"
    assert (root / ".atlas" / "VERSION").read_text(encoding="utf-8").splitlines()[0] == m["digest"]
    monkeypatch.undo()

    r = _update(root)
    assert r.returncode == 0, r.stdout + r.stderr
    assert grill.read_bytes() == (PKG_ROOT / "skills/atlas-grill/SKILL.md").read_bytes()
    assert _manifest(root)["platform"][".agents/skills/atlas-grill/SKILL.md"] == _sha(grill)


def test_platform_replace_rechecks_disk_state_before_overwriting(tmp_path, monkeypatch, capsys) -> None:
    """替换前复核：计划之后目标文件被改动 ⇒ 不覆盖、不留临时件、不登记为来包内容，
    指名并以 1 退出。"""
    root = tmp_path / "proj"
    _full_install(root)
    rel = ".agents/skills/atlas-e2e/SKILL.md"
    target = root / rel
    target.write_bytes(b"previous version\n")  # write_bytes：落盘 LF，Windows 不翻成 CRLF（否则期望哈希对不上）
    m = _manifest(root)
    assert isinstance(m.get("platform"), dict), "MANIFEST 须含平台段 platform"
    m["platform"][rel] = _sha(target)
    _write_manifest(root, m)

    mod = _load_install()
    assert callable(getattr(mod, "platform_plan", None)), "install.py 须提供平台写回计划函数"
    real_plan = mod.platform_plan

    def plan_then_race(*args, **kwargs):
        plan = real_plan(*args, **kwargs)
        target.write_text("edited after plan\n", encoding="utf-8")
        return plan

    monkeypatch.setattr(mod, "platform_plan", plan_then_race)
    monkeypatch.setattr(sys, "argv", ["install.py", "--update", "--target", str(root), "--no-wiring"])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    out = capsys.readouterr().out
    assert exc.value.code == 1
    assert target.read_text(encoding="utf-8") == "edited after plan\n"
    assert not list(target.parent.glob("*.atlas-tmp"))
    assert _manifest(root)["platform"][rel] == hashlib.sha256(b"previous version\n").hexdigest()
    assert rel in out, out


def test_platform_retire_rechecks_disk_state_before_removing(tmp_path, monkeypatch, capsys) -> None:
    """清退前复核：计划之后待清退文件被改动 ⇒ 不删除、不登记为已清退，指名并以 1 退出。"""
    root = tmp_path / "proj"
    _full_install(root)
    rel = ".agents/skills/atlas-old/SKILL.md"
    target = root / rel
    target.parent.mkdir(parents=True)
    target.write_bytes(b"retired skill\n")  # write_bytes：落盘 LF，Windows 不翻成 CRLF
    m = _manifest(root)
    assert isinstance(m.get("platform"), dict), "MANIFEST 须含平台段 platform"
    m["platform"][rel] = _sha(target)
    _write_manifest(root, m)

    mod = _load_install()
    assert callable(getattr(mod, "platform_plan", None)), "install.py 须提供平台写回计划函数"
    real_plan = mod.platform_plan

    def plan_then_race(*args, **kwargs):
        plan = real_plan(*args, **kwargs)
        target.write_text("edited after plan\n", encoding="utf-8")
        return plan

    monkeypatch.setattr(mod, "platform_plan", plan_then_race)
    monkeypatch.setattr(sys, "argv", ["install.py", "--update", "--target", str(root), "--no-wiring"])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    out = capsys.readouterr().out
    assert exc.value.code == 1
    assert target.read_text(encoding="utf-8") == "edited after plan\n"
    assert _manifest(root)["platform"][rel] == hashlib.sha256(b"retired skill\n").hexdigest()
    assert rel in out, out
