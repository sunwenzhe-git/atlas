#!/usr/bin/env python3
"""`scripts/atlas_facts_migrate.py` 回归测试（#103 旧仓显式迁移）。

覆盖（评审口径）：
  * 预览零写入（默认只读；`--json` 同）；
  * `--apply` 按清单改名/搬移；`README.md`、`ac-crosswalk.md` 等名字保留；
  * 幂等：重复 `--apply` 不再改写；
  * 目标冲突（`facts/` 已有内容）拒绝且零写入（人类输出与 `--json` 信封）；
  * `reviews/`、`archive/` 历史证据内容不改写；任务卡 `.atlas/tasks/` 不扫描；
  * 自定义资产根（`atlas.config.yaml` 的 `layout.assets_root`）；
  * 搬移树之外的现行引用（`atlas.solution.yaml` 方案定义等）被更新。

已修复的边界（回归钉）：
  * 被搬移文件内部的现行引用未更新（`_apply` 按迁移前路径回读，读失败即跳过）；
  * 裸文件名引用（追溯总表的 `` `auth-prd.md` `` 形态）不在改写闭集内；
  * 已收口需求的提交绑定快照（`fact_snapshot`）被改写；
  * 已装 harness 文档（`.atlas/`）被引用扫描改写；
  * `product/prd/` 为 symlink 时未拦下，改名穿透写到项目根外；
  * 旧目录内已有 `facts.md` 时改名目标冲突被静默跳过，产出混用目录；
  * 多仓边界（#104）：嵌套 Git 仓（`.git` 目录 / worktree `.git` 文件）与
    solution 成员仓不读取不改写；整目录搬迁遇嵌套仓 / 成员重叠拒绝写入；
    crosswalk 成员路径随成员仓实际落点逐行同步（父仓已迁移后重跑可补同步）；
    `atlas-reports` 历史归档与任意层级的 `.atlas` / `reviews` / `archive` 不改写。
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


fm = _load("atlas_facts_migrate_under_test", "scripts/atlas_facts_migrate.py")


def _w(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _legacy_project(root: Path) -> None:
    """最小旧仓：全局 + 域 + 索引 + crosswalk + reviews 历史证据。"""
    _w(root, "product/prd/prd.md", "# 全局\n\n索引见 `product/prd/README.md`。\n")
    _w(root, "product/prd/README.md",
       "# 追溯总表\n\n| 域 | 文件 | 模块 |\n|---|---|---|\n"
       "| auth | `auth-prd.md` | m1 |\n\n"
       "跨文档引用：`product/prd/auth-prd.md`。\n")
    _w(root, "product/prd/auth-prd.md", "# auth\n\n见 `product/prd/README.md`。\n")
    _w(root, "product/prd/ac-crosswalk.md",
       "| AC-A-01 | backend | `product/prd/auth-prd.md` |\n")
    _w(root, "product/prd/reviews/2026-12-01-auth/README.md",
       "# 审查\n\n审查对象：`product/prd/auth-prd.md`\n")


# ───────────────────────────── 预览零写入 ─────────────────────────────

def test_preview_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    before = _tree(tmp_path)
    rc = fm.main(["--root", str(tmp_path)])
    assert rc == 0
    assert _tree(tmp_path) == before
    assert not (tmp_path / "product" / "facts").exists()
    out = capsys.readouterr().out
    assert "prd/prd.md" in out and "facts/facts.md" in out
    assert "未写入任何文件" in out


def test_json_preview_writes_nothing(tmp_path: Path,
                                     capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    before = _tree(tmp_path)
    rc = fm.main(["--root", str(tmp_path), "--json"])
    assert rc == 0
    assert _tree(tmp_path) == before
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True and payload["applied"] is False
    assert payload["state"] == "ready"
    assert payload["assets_root"] == "product"
    assert ["product/prd/prd.md", "product/facts/facts.md"] in payload["renames"]
    assert ["product/prd/auth-prd.md", "product/facts/auth-facts.md"] in payload["renames"]


# ───────────────────────────── apply 改名/保留 ─────────────────────────────

def test_apply_moves_renames_and_preserves_reviews(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    review = tmp_path / "product/prd/reviews/2026-12-01-auth/README.md"
    review_bytes = review.read_bytes()

    rc = fm.main(["--root", str(tmp_path), "--apply"])
    assert rc == 0
    facts = tmp_path / "product" / "facts"
    assert (facts / "facts.md").is_file()
    assert (facts / "auth-facts.md").is_file()
    # 名字保留的文件随目录整体搬移
    assert (facts / "README.md").is_file()
    assert (facts / "ac-crosswalk.md").is_file()
    assert not (tmp_path / "product" / "prd").exists()
    # reviews 是历史审查证据：原样搬移、内容不改写
    assert (facts / "reviews/2026-12-01-auth/README.md").read_bytes() == review_bytes


def test_apply_keeps_unmatched_nonstandard_files(tmp_path: Path) -> None:
    """非标准文件不丢：随目录搬移、保持原名（目录规范由校验器另行判）。"""
    _legacy_project(tmp_path)
    _w(tmp_path, "product/prd/notes.txt", "手写备注\n")
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert (tmp_path / "product/facts/notes.txt").read_text(encoding="utf-8") == "手写备注\n"


# ───────────────────────────── 幂等 ─────────────────────────────

def test_reapply_is_idempotent(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    before = _tree(tmp_path)
    capsys.readouterr()
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert _tree(tmp_path) == before
    assert "已是" in capsys.readouterr().out


def test_already_migrated_preview_is_noop(tmp_path: Path,
                                          capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    before = _tree(tmp_path)
    capsys.readouterr()
    assert fm.main(["--root", str(tmp_path)]) == 0
    assert _tree(tmp_path) == before
    assert "已是" in capsys.readouterr().out


def test_nothing_to_migrate(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = fm.main(["--root", str(tmp_path), "--apply"])
    assert rc == 0
    assert not (tmp_path / "product").exists()
    assert "未发现" in capsys.readouterr().out


# ───────────────────────────── 目标冲突拒绝 ─────────────────────────────

def test_target_conflict_refused_zero_writes(tmp_path: Path,
                                             capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    _w(tmp_path, "product/facts/keep.md", "已存在\n")
    before = _tree(tmp_path)

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 2
    assert _tree(tmp_path) == before
    assert "拒绝覆盖" in capsys.readouterr().err

    # 预览同样拒绝，且零写入
    assert fm.main(["--root", str(tmp_path)]) == 2
    assert _tree(tmp_path) == before
    capsys.readouterr()

    # --json 冲突信封
    assert fm.main(["--root", str(tmp_path), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False and payload["state"] == "conflict"
    assert _tree(tmp_path) == before


# ───────────────────────────── 自定义资产根 ─────────────────────────────

def test_custom_assets_root(tmp_path: Path) -> None:
    _w(tmp_path, "atlas.config.yaml", "version: 1\nlayout:\n  assets_root: docs\n")
    _w(tmp_path, "docs/prd/prd.md", "# 全局\n")
    _w(tmp_path, "docs/prd/auth-prd.md", "# auth\n")
    _w(tmp_path, "docs/prd/README.md", "| auth | `auth-prd.md` |\n")

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    facts = tmp_path / "docs" / "facts"
    assert (facts / "facts.md").is_file()
    assert (facts / "auth-facts.md").is_file()
    assert (facts / "README.md").is_file()
    assert not (tmp_path / "docs" / "prd").exists()
    assert not (tmp_path / "product").exists()


# ─────────────────── 历史证据 / 任务卡不误改（当前成立的部分） ───────────────────

def test_task_cards_not_scanned(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    card = _w(tmp_path, ".atlas/tasks/T1/prd.md",
              "# 任务卡\n\n读 `product/prd/README.md`。\n")
    card_bytes = card.read_bytes()
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert card.read_bytes() == card_bytes


def test_archive_snapshot_and_reviews_evidence_not_rewritten(tmp_path: Path) -> None:
    """归档需求快照与 assets 级 reviews 证据不在改写面。"""
    _legacy_project(tmp_path)
    snap = _w(tmp_path, "product/requirements/archive/2026-11/x/requirement.md",
              "**状态**：已拆\n\n**fact_snapshot**：如下\n"
              "auth：product/prd/auth-prd.md @ abc1234 sha256:" + "0" * 64 + "\n")
    review = _w(tmp_path, "product/reviews/impl/README.md",
                "引用 `product/prd/auth-prd.md`\n")
    snap_bytes, review_bytes = snap.read_bytes(), review.read_bytes()

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert snap.read_bytes() == snap_bytes
    assert review.read_bytes() == review_bytes


def test_current_refs_outside_moved_tree_updated(tmp_path: Path) -> None:
    """搬移树之外的现行引用（方案定义、资产根内其它文档）确定更新。"""
    _legacy_project(tmp_path)
    design = _w(tmp_path, "product/design.md",
                "视觉方向见 `product/prd/auth-prd.md`。\n")
    manifest = _w(tmp_path, "atlas.solution.yaml",
                  "version: 1\nsolution: demo\nmode: federated\ndefinition:\n"
                  "  domain: auth\n  path: product/prd/solution-prd.md\nmembers: []\n")
    _w(tmp_path, "product/prd/solution-prd.md", "# 定义源\n")

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert "product/facts/auth-facts.md" in design.read_text(encoding="utf-8")
    manifest_text = manifest.read_text(encoding="utf-8")
    assert "path: product/facts/solution-facts.md" in manifest_text
    assert (tmp_path / "product/facts/solution-facts.md").is_file()


# ───────────────────────────── 多仓迁移边界 ─────────────────────────────

@pytest.mark.parametrize("marker", ["directory", "gitfile", "manifest"])
def test_parent_migration_stops_at_member_root(tmp_path: Path, marker: str,
                                               capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    member = tmp_path / "apps/api"
    _legacy_project(member)
    if marker == "directory":
        (member / ".git").mkdir()
    elif marker == "gitfile":
        _w(member, ".git", "gitdir: ../../.git/modules/api\n")
    else:
        _w(tmp_path, "atlas.solution.yaml", "version: 1\nsolution: demo\nmode: federated\n"
           "members:\n  - name: api\n    path: apps/api\n    assets: member\n")
    _w(member, "AGENTS.md", "见 product/prd/auth-prd.md\n")
    _w(member, ".atlas/tasks/T1/prediction-snapshot.json", '["product/prd/prd.md"]')
    sibling = _w(tmp_path, "apps/api-docs/index.md", "product/prd/prd.md")
    before = _tree(member)
    args = ["--root", str(tmp_path), "--json"]
    assert fm.main(args) == 0
    preview = json.loads(capsys.readouterr().out)
    assert not any(Path(rel).is_relative_to("apps/api") for rel, _ in preview["refs"])
    assert fm.main([*args, "--apply"]) == 0
    assert json.loads(capsys.readouterr().out)["refs"] == preview["refs"]
    assert _tree(member) == before
    assert sibling.read_text(encoding="utf-8") == "product/facts/facts.md"


@pytest.mark.parametrize("repo", ["product", "product/prd", "product/prd/reviews/other"])
def test_refuse_moving_across_repo_boundary(tmp_path: Path, repo: str,
                                             capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    _w(tmp_path, f"{repo}/.git", "gitdir: elsewhere\n")
    before = _tree(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply", "--json"]) == 2
    assert "仓" in json.loads(capsys.readouterr().out)["error"]
    assert _tree(tmp_path) == before


# ───────────────────── solution 成员边界与 crosswalk 同步 ─────────────────────

_SOLUTION_MANIFEST = (
    "version: 1\nsolution: demo\nmode: federated\n"
    "members:\n  - name: api\n    path: apps/api\n    assets: member\n"
)
_CROSSWALK_TABLE = (
    "| 方案AC | 成员 | 成员产品事实 | 成员域 | 成员AC | 依据 |\n"
    "|---|---|---|---|---|---|\n"
    "| `AC-SOLUTION-001` | `api` | `product/prd/auth-prd.md` | `auth` | `AC-AUTH-001` | [契约] |\n"
)


def test_crosswalk_keeps_legacy_rows_until_member_migrates(tmp_path: Path) -> None:
    """成员仓还在旧落点：crosswalk 成员行保持原路径，成员文件一个字节不动。"""
    _legacy_project(tmp_path)
    _w(tmp_path, "atlas.solution.yaml", _SOLUTION_MANIFEST)
    member_file = _w(tmp_path, "apps/api/product/prd/auth-prd.md", "# auth\n")
    _w(tmp_path, "product/prd/ac-crosswalk.md", _CROSSWALK_TABLE)

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    crosswalk = (tmp_path / "product/facts/ac-crosswalk.md").read_text(encoding="utf-8")
    assert "product/prd/auth-prd.md" in crosswalk
    assert member_file.read_text(encoding="utf-8") == "# auth\n"


def test_crosswalk_syncs_rows_after_member_migration(tmp_path: Path) -> None:
    """成员仓已迁到新落点：crosswalk 成员行随实际落点同步；已在新落点的行不动。"""
    _legacy_project(tmp_path)
    _w(tmp_path, "atlas.solution.yaml", _SOLUTION_MANIFEST)
    _w(tmp_path, "apps/api/product/facts/auth-facts.md", "# auth\n")
    _w(tmp_path, "product/prd/ac-crosswalk.md",
       _CROSSWALK_TABLE +
       "| `AC-SOLUTION-002` | `api` | `product/facts/billing-facts.md` | `billing` | `AC-PAY-001` | [契约] |\n")

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    crosswalk = (tmp_path / "product/facts/ac-crosswalk.md").read_text(encoding="utf-8")
    assert "product/facts/auth-facts.md" in crosswalk
    assert crosswalk.count("billing-facts.md") == 1


def test_already_migrated_parent_resyncs_crosswalk(tmp_path: Path) -> None:
    """父仓已迁移、成员仓后迁移：重跑本命令只补同步 crosswalk，且再跑幂等。"""
    _legacy_project(tmp_path)
    _w(tmp_path, "atlas.solution.yaml", _SOLUTION_MANIFEST)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    _w(tmp_path, "apps/api/product/facts/auth-facts.md", "# auth\n")
    crosswalk = _w(tmp_path, "product/facts/ac-crosswalk.md", _CROSSWALK_TABLE)

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert "product/facts/auth-facts.md" in crosswalk.read_text(encoding="utf-8")

    settled = _tree(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert _tree(tmp_path) == settled


def test_crosswalk_without_manifest_keeps_generic_rewrite(tmp_path: Path) -> None:
    """无 solution 清单：crosswalk 里的路径按本仓普通现行引用改写（沿用原口径）。"""
    _legacy_project(tmp_path)
    _w(tmp_path, "product/prd/ac-crosswalk.md", _CROSSWALK_TABLE)

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    crosswalk = (tmp_path / "product/facts/ac-crosswalk.md").read_text(encoding="utf-8")
    assert "product/facts/auth-facts.md" in crosswalk


def test_atlas_reports_history_not_rewritten(tmp_path: Path) -> None:
    """`<assets>/atlas-reports/` 历史归档与 reviews / archive 同罪，不改写。"""
    _legacy_project(tmp_path)
    report = _w(tmp_path, "product/atlas-reports/2026-12-01-auth/README.md",
                "审查对象：`product/prd/auth-prd.md`\n")
    before = report.read_bytes()

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert report.read_bytes() == before


def test_nested_atlas_dirs_skipped_at_any_depth(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    snap = _w(tmp_path, "vendor/pkg/.atlas/tasks/T9/prediction-snapshot.json",
              '["product/prd/prd.md"]')
    before = snap.read_bytes()

    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert snap.read_bytes() == before


def test_member_boundary_visible_in_kept(tmp_path: Path,
                                          capsys: pytest.CaptureFixture[str]) -> None:
    _legacy_project(tmp_path)
    _w(tmp_path, "atlas.solution.yaml", _SOLUTION_MANIFEST)
    _w(tmp_path, "apps/api/product/prd/prd.md", "# api\n")

    assert fm.main(["--root", str(tmp_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert any("成员仓 1 个" in line for line in payload["kept"])
    assert any("ac-crosswalk" in line for line in payload["kept"])


# ───────────────────────────── 边界回归 ─────────────────────────────



def test_refs_inside_moved_files_updated(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    readme = (tmp_path / "product/facts/README.md").read_text(encoding="utf-8")
    assert "product/facts/auth-facts.md" in readme


def test_bare_filename_refs_updated(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    readme = (tmp_path / "product/facts/README.md").read_text(encoding="utf-8")
    assert "`auth-facts.md`" in readme


def test_closed_requirement_snapshot_preserved(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    doc = _w(tmp_path, "product/requirements/2026-12-auth/requirement.md",
             "**状态**：已收口\n\n**fact_snapshot**：如下\n"
             "auth：product/prd/auth-prd.md @ abc1234 sha256:" + "0" * 64 + "\n")
    before = doc.read_bytes()
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert doc.read_bytes() == before


def test_installed_harness_docs_not_rewritten(tmp_path: Path) -> None:
    _legacy_project(tmp_path)
    doc = _w(tmp_path, ".atlas/rings/prd/reference.md", "布局：\n\nproduct/prd/\n")
    before = doc.read_bytes()
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 0
    assert doc.read_bytes() == before


def test_symlinked_old_dir_refused(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "prd.md").write_text("# g\n", encoding="utf-8")
    (tmp_path / "product").mkdir()
    os.symlink(outside, tmp_path / "product" / "prd")

    rc = fm.main(["--root", str(tmp_path), "--apply"])
    assert rc == 2
    assert (outside / "prd.md").is_file()
    assert not (outside / "facts.md").exists()


def test_rename_target_collision_refused(tmp_path: Path) -> None:
    _w(tmp_path, "product/prd/prd.md", "# 旧全局\n")
    _w(tmp_path, "product/prd/facts.md", "# 新全局已在此\n")
    before = _tree(tmp_path)
    assert fm.main(["--root", str(tmp_path), "--apply"]) == 2
    assert _tree(tmp_path) == before
