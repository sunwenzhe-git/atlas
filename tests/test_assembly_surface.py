#!/usr/bin/env python3
"""出厂测试 —— 装配面四表同批守恒与出厂残留清理（`RFC-20261114-01`）。

装配面有四张清单表（评审 M1）：`install.py pkg_dirs`（装配拷贝）/ `pkg_digest.ASSEMBLY_COVER_DIRS`
（VERSION+MANIFEST 摘要口径）/ `package.json.files`（npm 分发面）/ `backflow.BACKFLOW_DIRS`
（回灌清单）。`RFC-20261114-01` 起四表同批不含出厂测试目录 `tests/`；本文件钉死
「任一表单方面把 `tests` 加回 ⇒ 红」，防装配面/摘要口径/分发面/回灌清单重新劈叉。
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import tempfile
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pd = load("pkg_digest", "scripts/pkg_digest.py")
bf = load("backflow", "scripts/backflow.py")


def _install_pkg_dirs() -> set[str]:
    install_py = PKG_ROOT / "install.py"
    if not install_py.is_file():
        import pytest
        pytest.skip("包内无 install.py（副本态）——同步钉要求源包态执行")
    m = re.search(r"pkg_dirs = \[(.*?)\]", install_py.read_text(encoding="utf-8"), re.S)
    assert m, "install.py 的 pkg_dirs 清单没找到"
    return set(re.findall(r'"([^"]+)"', m.group(1)))


def test_rfc20261114_01_factory_tests_absent_from_all_four_tables() -> None:
    """四表同批守恒：`tests` 不得出现在装配拷贝 / 摘要口径 / npm 分发 / 回灌清单任一表。

    变异：任一表加回 `"tests"` ⇒ 本钉红（四表同批的 M 系列钉——单表回流即劈叉）。
    """
    tables = {
        "install.py pkg_dirs": _install_pkg_dirs(),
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
        ["npm", "pack", "--dry-run", "--json"], cwd=PKG_ROOT,
        capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    paths = [item["path"] for item in payload[0]["files"]]
    cached = [path for path in paths if "__pycache__" in path or path.endswith((".pyc", ".pyo"))]
    assert not cached, f"npm 包夹带 Python 字节码：{cached}"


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
    (src / "scripts" / "a.py").write_text("a\n", encoding="utf-8")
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
    (src / "package.json").write_text('{"version": "1.0.0"}\n', encoding="utf-8")

    ck = load("atlas_check", "scripts/atlas_check.py")
    rows = ck.Row()
    ck.check_version(proj, rows)          # 旧基线缺该键 ⇒ 不得抛错
    row = {r["name"]: r for r in rows.rows}["装配版本"]
    assert row["status"] == "WARN", row   # 既有 WARN，不是新门/不置红
    assert "增=package.json" in row["detail"], row
    assert "改 0 / 增 1 / 删 0" in row["detail"], row
    assert manifest_file.read_bytes() == before, "核对不得回写/伪造旧基线"

