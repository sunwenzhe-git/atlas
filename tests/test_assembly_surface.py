#!/usr/bin/env python3
"""出厂测试 —— 装配面四表同批守恒与出厂残留清理（`RFC-20261114-01`）。

装配面有四张清单表（评审 M1）：`install.py pkg_dirs`（装配拷贝）/ `pkg_digest.ASSEMBLY_COVER_DIRS`
（VERSION+MANIFEST 摘要口径）/ `package.json.files`（npm 分发面）/ `backflow.BACKFLOW_DIRS`
（回灌清单）。`RFC-20261114-01` 起四表同批不含出厂测试目录 `tests/`；本文件钉死
「任一表单方面把 `tests` 加回 ⇒ 红」，防装配面/摘要口径/分发面/回灌清单重新劈叉。
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from _platform import VALID_ENV_LABELS, platform_skip
from _support.win_compat import subprocess_target

PKG_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pd = load("pkg_digest", "scripts/pkg_digest.py")
bf = load("backflow", "scripts/backflow.py")


def _install_pkg_dirs() -> set[str] | None:
    install_py = PKG_ROOT / "install.py"
    if not install_py.is_file():
        return None
    m = re.search(r"pkg_dirs = \[(.*?)\]", install_py.read_text(encoding="utf-8"), re.S)
    assert m, "install.py 的 pkg_dirs 清单没找到"
    return set(re.findall(r'"([^"]+)"', m.group(1)))


@platform_skip(
    expected_on=VALID_ENV_LABELS,
    kind="runtime_guard",
    reason="包内无 install.py（副本态）——同步钉要求源包态执行",
    condition=not (PKG_ROOT / "install.py").is_file(),
)
def test_rfc20261114_01_factory_tests_absent_from_all_four_tables() -> None:
    """四表同批守恒：`tests` 不得出现在装配拷贝 / 摘要口径 / npm 分发 / 回灌清单任一表。

    变异：任一表加回 `"tests"` ⇒ 本钉红（四表同批的 M 系列钉——单表回流即劈叉）。
    """
    pkg_dirs = _install_pkg_dirs()
    assert pkg_dirs is not None
    tables = {
        "install.py pkg_dirs": pkg_dirs,
        "pkg_digest.ASSEMBLY_COVER_DIRS": set(pd.ASSEMBLY_COVER_DIRS),
        "package.json.files": set(json.loads(
            (PKG_ROOT / "package.json").read_text(encoding="utf-8")).get("files") or []),
        "backflow.BACKFLOW_DIRS": set(bf.BACKFLOW_DIRS),
    }
    back = {name for name, entries in tables.items() if "tests" in entries}
    assert not back, (
        f"出厂测试目录回流装配面（RFC-20261114-01）：{back} 含 'tests' —— "
        "出厂测试已回归源包验收面，装配集四表同批不含 tests/；"
        "确要恢复装配须走提案（装配面/摘要口径/分发面/回灌清单四处同改）")


def test_cleanup_factory_tests_no_residual_is_noop(tmp_path) -> None:
    """fresh 场（无 .atlas/tests）⇒ residual 空清单 + 清理 no-op 不抛。"""
    atlas = tmp_path / ".atlas"
    atlas.mkdir()
    assert pd.factory_tests_residual(atlas, atlas / "MANIFEST.json") == []
    pd.cleanup_factory_tests(atlas)  # 幂等 no-op


def test_cleanup_factory_tests_pure_factory_residual_removed(tmp_path) -> None:
    """全部命中旧 MANIFEST 基线 ⇒ residual 空（可整删）+ 清理删除目录。

    旧装配基线（含 tests 条目）由 stamp_file 生成——此处直接构造同形状
    `{digest, files: {rel: sha256}}` 验证闸逻辑。
    """
    atlas = tmp_path / ".atlas"
    tests_dir = atlas / "tests"
    tests_dir.mkdir(parents=True)
    files = {}
    for name, content in (("tests/test_a.py", "A"), ("tests/test_b.py", "B")):
        (tests_dir / name.split("/", 1)[1]).write_text(content, encoding="utf-8")
        files[name] = hashlib.sha256(content.encode()).hexdigest()
    (atlas / "MANIFEST.json").write_text(
        json.dumps({"digest": "0" * 16, "files": files}, ensure_ascii=False) + "\n",
        encoding="utf-8")
    assert pd.factory_tests_residual(atlas, atlas / "MANIFEST.json") == []
    pd.cleanup_factory_tests(atlas)
    assert not tests_dir.exists()


def test_npm_pack_excludes_python_bytecode() -> None:
    result = subprocess.run(
        subprocess_target("npm", ["pack", "--dry-run", "--json"]), cwd=PKG_ROOT,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    paths = [item["path"] for item in payload[0]["files"]]
    cached = [path for path in paths if "__pycache__" in path or path.endswith((".pyc", ".pyo"))]
    assert not cached, f"npm 包夹带 Python 字节码：{cached}"
    # B 组宿主 eval CLI 脚本虽不拷进 .atlas/scripts/，但必须随 npm 包分发给 bin/atlas.js 直连。
    for req in ("scripts/atlas_eval.py", "scripts/recall_campaign.py", "scripts/recall_report.py"):
        assert req in paths, f"npm 包缺少宿主 CLI 所需脚本（防否定 glob 误排除）：{req}"


def test_cleanup_factory_tests_foreign_content_blocks(tmp_path) -> None:
    """基线外 / hash 不符 ⇒ residual 指名；缓存类（__pycache__/.pyc/.DS_Store）豁免不算采纳方内容。

    防 rm 不可逆误删：对齐测试门「目录在场即跑」的语义会邀请采纳方往 .atlas/tests
    种自己的集成测试（评审 M3）。
    """
    atlas = tmp_path / ".atlas"
    tests_dir = atlas / "tests"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_ok.py").write_text("OK", encoding="utf-8")
    manifest = {"digest": "0" * 16,
                "files": {"tests/test_ok.py": hashlib.sha256(b"OK").hexdigest()}}
    (atlas / "MANIFEST.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    # 缓存类在场 ⇒ 不进 residual（豁免）
    cache_dir = tests_dir / "__pycache__"
    cache_dir.mkdir()
    (cache_dir / "test_ok.cpython-312.pyc").write_bytes(b"\x00")
    (tests_dir / ".DS_Store").write_bytes(b"\x00")
    assert pd.factory_tests_residual(atlas, atlas / "MANIFEST.json") == []
    # 采纳方自种内容 ⇒ 基线外指名
    (tests_dir / "my_integration_test.py").write_text("MINE", encoding="utf-8")
    residual = pd.factory_tests_residual(atlas, atlas / "MANIFEST.json")
    assert residual == ["tests/my_integration_test.py（基线外）"], residual
    # 改动出厂文件 ⇒ hash 不符指名
    (tests_dir / "my_integration_test.py").unlink()
    (tests_dir / "test_ok.py").write_text("TAMPERED", encoding="utf-8")
    residual = pd.factory_tests_residual(atlas, atlas / "MANIFEST.json")
    assert residual == ["tests/test_ok.py（hash 不符）"], residual


# ---------------------------------------------------------------- .atlas/package.json 进摘要（另批）
#
# install.py [6] 步把源包 package.json 拷成 `.atlas/package.json`（工具版本来源，
# RFC-20261111-03 §5.3）。此件与 LICENSE/NOTICE 同档纳入装配摘要，副本手改才对
# 「装配版本」门可见。


def test_package_json_in_assembly_cover_files() -> None:
    """`package.json` 必须与 LICENSE/NOTICE 同档进装配摘要覆盖集。

    变异：从 `ASSEMBLY_COVER_FILES` 摘掉 `package.json` ⇒ 本用例红。
    """
    assert "package.json" in pd.ASSEMBLY_COVER_FILES, pd.ASSEMBLY_COVER_FILES


def test_stamp_manifest_covers_package_json_and_tracks_edit(tmp_path) -> None:
    """`stamp_file` 生成的 MANIFEST 含 `package.json` 的 sha256；手改后指纹与摘要同时变。"""
    src = tmp_path / "src"
    (src / "scripts").mkdir(parents=True)
    (src / "scripts" / "a.py").write_text("a\n", encoding="utf-8")
    (src / "package.json").write_text('{"version": "1.0.0"}\n', encoding="utf-8")
    proj = tmp_path / "proj"
    proj.mkdir()

    d1 = pd.stamp_file(src, proj / ".atlas" / "VERSION")
    m1 = json.loads((proj / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))
    assert "package.json" in m1["files"], m1["files"]
    assert m1["files"]["package.json"] == hashlib.sha256(
        (src / "package.json").read_bytes()).hexdigest()
    assert m1["digest"] == d1

    (src / "package.json").write_text('{"version": "2.0.0"}\n', encoding="utf-8")
    d2 = pd.stamp_file(src, proj / ".atlas" / "VERSION")
    m2 = json.loads((proj / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))
    assert m2["files"]["package.json"] != m1["files"]["package.json"]
    assert m2["digest"] == d2 != d1, (m1["digest"], m2["digest"])


def test_legacy_manifest_without_package_json_key_is_one_time_added_detail(tmp_path) -> None:
    """旧基线（无 `package.json` 键）+ 新实际 ⇒ 只在既有「源包前进」WARN 的增项里出现一次。

    「旧基线 + 新实际」不得被伪造成基线：核对只读，不回写 MANIFEST；该提示沿用既有
    WARN 语义（不新增门、不置红），下次重跑 install.sh 落戳即消失。
    """
    src = tmp_path / "src"
    (src / "scripts").mkdir(parents=True)
    (src / "scripts" / "a.py").write_bytes(b"a\n")
    proj = tmp_path / "proj"
    (proj / ".atlas").mkdir(parents=True)

    # 旧基线 = 同一算法下「装配集不含 package.json」的状态（模拟历史戳）
    legacy_files = {"scripts/a.py": hashlib.sha256(b"a\n").hexdigest()}
    h = hashlib.sha256()
    for rel, fh in sorted(legacy_files.items()):
        h.update(f"{rel}\0{fh}\n".encode("utf-8"))
    legacy_digest = h.hexdigest()[:16]
    (proj / ".atlas" / "VERSION").write_text(
        f"{legacy_digest}\n2026-12-05T00:00:00+08:00\n{src.resolve()}\n", encoding="utf-8")
    manifest_file = proj / ".atlas" / "MANIFEST.json"
    manifest_file.write_text(
        json.dumps({"digest": legacy_digest, "files": legacy_files}, ensure_ascii=False) + "\n",
        encoding="utf-8")
    before = manifest_file.read_bytes()

    # 新实际：源包多出 package.json
    (src / "package.json").write_bytes(b'{"version": "1.0.0"}\n')

    ck = load("atlas_check", "scripts/atlas_check.py")
    rows = ck.Row()
    ck.check_version(proj, rows)          # 旧基线缺该键 ⇒ 不得抛错
    row = {r["name"]: r for r in rows.rows}["装配版本"]
    assert row["status"] == "WARN", row   # 既有 WARN，不是新门/不置红
    assert "增=package.json" in row["detail"], row
    assert "改 0 / 增 1 / 删 0" in row["detail"], row
    assert manifest_file.read_bytes() == before, "核对不得回写/伪造旧基线"


# ---------------------------------------------------------------- RFC-20261207-05：.atlas/scripts/ 减负


def test_non_assembled_scripts_exist_and_have_no_runtime_dependents() -> None:
    """源仓专属脚本清单每项必须在 PKG_ROOT/scripts/ 真实存在，且与装配/自检/运行时完全互斥。"""
    excluded = tuple(pd.NON_ASSEMBLED_SCRIPTS)
    assert len(excluded) == len(set(excluded)) and excluded == tuple(sorted(excluded))
    assert pd.is_excluded_assembly_rel("scripts\\release.py"), "Windows 反斜杠路径需正确识别"
    assert not pd.is_excluded_assembly_rel("scripts/nested/release.py"), "只匹配 scripts 根层级"

    for name in excluded:
        assert (PKG_ROOT / "scripts" / name).is_file(), f"NON_ASSEMBLED_SCRIPTS 含幽灵项：{name}"

    install_py = PKG_ROOT / "install.py"
    if not install_py.is_file():
        pytest.skip("副本态无 install.py —— 源仓自检与运行时互斥只在源包验证")

    # 1. 不在 install.py c() 自检宣言内
    install_txt = install_py.read_text(encoding="utf-8")
    c_scripts = set(re.findall(r"\{atlas_dest\}/scripts/([A-Za-z0-9_.-]+)", install_txt))
    overlap = set(excluded) & c_scripts
    assert not overlap, f"NON_ASSEMBLED_SCRIPTS 与 install.py c() 自检冲突：{sorted(overlap)}"

    # 2. skills/*.md 的 .atlas/scripts/ 引用不得命中排除清单
    for skill_md in (PKG_ROOT / "skills").glob("*/SKILL.md"):
        txt = skill_md.read_text(encoding="utf-8")
        for name in excluded:
            assert f".atlas/scripts/{name}" not in txt, f"{skill_md} 引用了未装配脚本 {name}"

    # 3. 已装配 Python 代码（AST）不得 import / load_module 任何已排除脚本
    excluded_stems = {Path(name).stem for name in excluded}
    runtime_py_files: list[Path] = []
    for sub in ("_support", "validators", "adapters", "patches", "extensions"):
        d = PKG_ROOT / sub
        if d.is_dir():
            runtime_py_files.extend(p for p in d.rglob("*.py") if "__pycache__" not in p.parts)
    for p in (PKG_ROOT / "scripts").glob("*.py"):
        if p.name not in excluded and p.name not in {"pkg_digest.py", "backflow.py"}:
            runtime_py_files.append(p)

    for py_file in sorted(runtime_py_files):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    assert top not in excluded_stems, f"{py_file} import {alias.name} 违反未装配约定"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".", 1)[0]
                if top in {"scripts", "_support"} and any(a.name in excluded_stems for a in node.names):
                    raise AssertionError(f"{py_file} from {node.module} import 命中未装配脚本")
                assert top not in excluded_stems, f"{py_file} from {node.module} import 违反未装配约定"
            elif isinstance(node, ast.Call):
                fn = node.func
                if ((isinstance(fn, ast.Name) and fn.id == "load_module")
                        or (isinstance(fn, ast.Attribute) and fn.attr == "load_module")):
                    if node.args and isinstance(node.args[0], ast.Constant):
                        assert node.args[0].value not in excluded_stems, (
                            f"{py_file} load_module({node.args[0].value!r}) 命中未装配脚本")


def test_m300_non_assembled_scripts_sync_across_digest_install_and_backflow(tmp_path: Path) -> None:
    """M300：`pkg_digest` / `install.py` / `backflow` 三端同口跳过 `NON_ASSEMBLED_SCRIPTS`（摘任一过滤 ⇒ 本钉红）。"""
    install_py = PKG_ROOT / "install.py"
    if not install_py.is_file():
        pytest.skip("副本态无 install.py —— 三端对齐只在源包验证")

    # ① pkg_digest：真实源包 manifest 零收录排除脚本；改动源仓排除脚本不引起摘要摆动
    real_m = pd.manifest(PKG_ROOT)
    leaked_in_manifest = [f"scripts/{n}" for n in pd.NON_ASSEMBLED_SCRIPTS
                          if f"scripts/{n}" in real_m["files"]]
    assert not leaked_in_manifest, f"pkg_digest manifest 泄漏未装配脚本：{leaked_in_manifest}"

    syn_src = tmp_path / "syn_src"
    (syn_src / "scripts").mkdir(parents=True)
    (syn_src / "scripts" / "atlas_check.py").write_text("# runtime v1\n", encoding="utf-8")
    (syn_src / "scripts" / pd.NON_ASSEMBLED_SCRIPTS[0]).write_text("# maint v1\n", encoding="utf-8")
    d1 = pd.digest(syn_src)
    (syn_src / "scripts" / pd.NON_ASSEMBLED_SCRIPTS[0]).write_text("# maint v2\n", encoding="utf-8")
    d2 = pd.digest(syn_src)
    assert d1 == d2, "改动 NON_ASSEMBLED_SCRIPTS 不得引起采纳仓装配摘要漂移"

    # ② install.py：真实首次装配不包含任何 NON_ASSEMBLED_SCRIPTS，且保留采纳仓运行时必需脚本
    proj = tmp_path / "proj"
    proj.mkdir()
    r = subprocess.run(
        [sys.executable, str(install_py), "--target", str(proj), "--no-wiring", "--no-skill"],
        capture_output=True, text=True, timeout=180,
    )
    assert r.returncode == 0, (r.stdout[-800:], r.stderr[-400:])
    installed_scripts = {p.name for p in (proj / ".atlas" / "scripts").iterdir() if p.is_file()}
    assert not (installed_scripts & set(pd.NON_ASSEMBLED_SCRIPTS)), (
        f"install.py 仍装配了排除脚本：{sorted(installed_scripts & set(pd.NON_ASSEMBLED_SCRIPTS))}")
    for keep in ("atlas_check.py", "atlas_apply_seal.py", "ablation.py", "ablate_all.py", "repo_surface.py"):
        assert keep in installed_scripts, f"install.py 误过滤必需脚本：{keep}"
    installed_manifest = json.loads((proj / ".atlas" / "MANIFEST.json").read_text(encoding="utf-8"))
    for name in pd.NON_ASSEMBLED_SCRIPTS:
        assert f"scripts/{name}" not in installed_manifest["files"]

    # ③ backflow.py：源仓侧有全部 13 个脚本而 .atlas/ 无，不得触发 SOURCE_ONLY
    copy_root = tmp_path / "bf" / ".atlas"
    src_root = tmp_path / "bf" / "atlas"
    (copy_root / "scripts").mkdir(parents=True)
    (src_root / "scripts").mkdir(parents=True)
    (copy_root / "scripts" / "atlas_check.py").write_text("# same\n", encoding="utf-8")
    (src_root / "scripts" / "atlas_check.py").write_text("# same\n", encoding="utf-8")
    for name in pd.NON_ASSEMBLED_SCRIPTS:
        (src_root / "scripts" / name).write_text("# source-only\n", encoding="utf-8")
    diff = bf.diff_trees(copy_root, src_root)
    assert diff == {"new": [], "diff": [], "source_only": []}, f"backflow 泄漏 SOURCE_ONLY：{diff}"


def test_copy_drift_handles_legacy_modified_missing_and_post_rfc_stray(tmp_path: Path) -> None:
    """D156 存量升级兼容矩阵：旧基线未改/缺失放行；旧基线篡改、`EmptyAssembly` 与 post-RFC 放回拦截。"""
    install_py = PKG_ROOT / "install.py"
    if not install_py.is_file():
        pytest.skip("副本态无 install.py —— 升级矩阵只在源包测试")

    proj = tmp_path / "legacy_proj"
    proj.mkdir()
    r0 = subprocess.run(
        [sys.executable, str(install_py), "--target", str(proj), "--no-wiring", "--no-skill"],
        capture_output=True, text=True, timeout=180,
    )
    assert r0.returncode == 0, r0.stdout
    atlas_dir = proj / ".atlas"
    manifest_file = atlas_dir / "MANIFEST.json"
    version_file = atlas_dir / "VERSION"
    m_data = json.loads(manifest_file.read_text(encoding="utf-8"))

    # 构造 pre-RFC 旧基线（MANIFEST 与磁盘同时含 release.py）
    legacy_rel = b"# pre-rfc release.py\n"
    legacy_files = dict(m_data["files"])
    legacy_files["scripts/release.py"] = hashlib.sha256(legacy_rel).hexdigest()
    h = hashlib.sha256()
    for rel, fh in sorted(legacy_files.items()):
        h.update(f"{rel}\0{fh}\n".encode("utf-8"))
    old_digest = h.hexdigest()[:16]
    manifest_file.write_text(json.dumps({"digest": old_digest, "files": legacy_files}, indent=1) + "\n", encoding="utf-8")
    version_file.write_text(f"{old_digest}\n2026-12-06T00:00:00+08:00\n{PKG_ROOT.resolve()}\n", encoding="utf-8")

    # 1) 旧基线中排除脚本已在磁盘缺失 ⇒ 不误报 deleted
    d_missing = pd.copy_drift(atlas_dir, manifest_file, ["scripts", "shared", "validators"])
    assert d_missing["state"] == "ok" and not any(d_missing[k] for k in ("modified", "added", "deleted")), d_missing

    # 2) 旧基线中排除脚本磁盘存在且未修改 ⇒ 无 --force 平滑升级并清理残留
    (atlas_dir / "scripts" / "release.py").write_bytes(legacy_rel)
    r_clean = subprocess.run(
        [sys.executable, str(install_py), "--target", str(proj), "--update", "--no-wiring", "--no-skill"],
        capture_output=True, text=True, timeout=180,
    )
    assert r_clean.returncode == 0, (r_clean.stdout, r_clean.stderr)
    assert not (atlas_dir / "scripts" / "release.py").exists()

    # 3) post-RFC 精简态下手工往 .atlas/scripts/ 放回 release.py ⇒ 拦截报 added，防 rm_rf 静默删除
    (atlas_dir / "scripts" / "release.py").write_bytes(b"# custom stray\n")
    r_stray = subprocess.run(
        [sys.executable, str(install_py), "--target", str(proj), "--update", "--no-wiring", "--no-skill"],
        capture_output=True, text=True, timeout=180,
    )
    assert r_stray.returncode == 2 and "+ .atlas/scripts/release.py" in r_stray.stdout, r_stray.stdout

    # 4) 旧基线中本地篡改 release.py ⇒ copy_drift 报 modified（且 install --update 拒覆并附 backflow 提示）
    manifest_file.write_text(json.dumps({"digest": old_digest, "files": legacy_files}, indent=1) + "\n", encoding="utf-8")
    version_file.write_text(f"{old_digest}\n2026-12-06T00:00:00+08:00\n{PKG_ROOT.resolve()}\n", encoding="utf-8")
    (atlas_dir / "scripts" / "release.py").write_bytes(b"# tampered locally\n")
    r_tamper = subprocess.run(
        [sys.executable, str(install_py), "--target", str(proj), "--update", "--no-wiring", "--no-skill"],
        capture_output=True, text=True, timeout=180,
    )
    assert r_tamper.returncode == 2 and "~ .atlas/scripts/release.py" in r_tamper.stdout
    assert "backflow.py" in r_tamper.stdout, r_tamper.stdout

    # 5) 最小退化边界（EmptyAssembly）：仅含排除脚本的旧基线 + 本地修改 ⇒ 不退化成 unverifiable，照常报 modified
    min_atlas = tmp_path / "min" / ".atlas"
    (min_atlas / "scripts").mkdir(parents=True)
    (min_atlas / "scripts" / "release.py").write_bytes(b"# tampered min\n")
    min_files = {"scripts/release.py": hashlib.sha256(legacy_rel).hexdigest()}
    mh = hashlib.sha256()
    mh.update(f"scripts/release.py\0{min_files['scripts/release.py']}\n".encode("utf-8"))
    mdig = mh.hexdigest()[:16]
    (min_atlas / "MANIFEST.json").write_text(json.dumps({"digest": mdig, "files": min_files}), encoding="utf-8")
    (min_atlas / "VERSION").write_text(f"{mdig}\n2026-12-06T00:00:00+08:00\n{PKG_ROOT.resolve()}\n", encoding="utf-8")
    d_min = pd.copy_drift(min_atlas, min_atlas / "MANIFEST.json", ["scripts"])
    assert d_min["state"] == "ok" and d_min["modified"] == ["scripts/release.py"], d_min




def test_docs_guide_ships_in_npm_package() -> None:
    """残留①（2026-12-15）：README 场景 E / adopt 交尾都指向 `docs/guide/solution.md`，
    该文件必须随 npm 包分发——否则采纳仓里读不到（附三 问题 1/4/6 的正文全在那里）。

    变异：把 `docs/guide` 从 `package.json.files` 删掉 ⇒ 本钉红。
    """
    files = json.loads((PKG_ROOT / "package.json").read_text(encoding="utf-8")).get("files") or []
    assert "docs/guide" in files, (
        "docs/guide 未进 npm 分发白名单：README 场景 E 与 adopt 交尾指向的 "
        "docs/guide/solution.md 在采纳仓里会 404")
    assert (PKG_ROOT / "docs" / "guide" / "solution.md").is_file()
