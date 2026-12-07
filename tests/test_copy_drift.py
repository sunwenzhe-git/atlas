#!/usr/bin/env python3
"""RFC-20261205-03：升级前副本漂移清单 + 多平台自检遍历。

覆盖两面：
  1. `pkg_digest.copy_drift` 的比对面与兼容口径（健康零漂移 / 改 / 删 / 增 /
     旧基线顶层文件不误报 / 无 MANIFEST / 半态）；
  2. `install.py --update` 的漂移前置门（拒 / `--force` / `--dry-run`）与
     三平台 skill 副本完整性。

关键不变式：比的是「副本现状 vs 副本自带 MANIFEST 基线」，不是「副本 vs 源包」；
未手改的旧副本零漂移 ⇒ 照常升级（D93 的「每次升级被逼 --force」不复现）。
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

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
        "ATLAS_PYTHON": sys.executable,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
    }
    for key in ("SYSTEMROOT", "WINDIR", "PATHEXT", "COMSPEC", "TEMP", "TMP"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _run_install(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(INSTALL), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=_env(), timeout=240,
    )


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

    r = _run_install("--target", str(root), "--no-wiring")
    assert r.returncode == 0, r.stdout + r.stderr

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
