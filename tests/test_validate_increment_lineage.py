"""Tests for validate_increment_lineage (RFC-20261202-01 批 4，FAIL 闭合）。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support.bug_record import new_record, write_record
from validators import validate_increment_lineage as lineage


class IncrementLineageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="atlas-increment-lineage-")
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "repo").resolve()
        self.root.mkdir()
        self._write("product/stack-profile.yaml", "origin: adopt\n")
        self._base("base", items=("R-01", "R-02"))

    def _write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def _base(self, slug: str, *, kind: str = "初始需求", status: str = "已确认",
              related: str = "", items: tuple[str, ...] = ("R-01",)) -> Path:
        base = self.root / "product" / "requirements" / slug
        base.mkdir(parents=True, exist_ok=True)
        related_line = f"**关联需求**：{related}\n" if related else ""
        (base / "requirement.md").write_text(
            f"# {slug}\n\n**类型**：{kind}\n{related_line}**状态**：{status}\n",
            encoding="utf-8")
        rows = "\n".join(f"| {item} | p1 | behavior | {slug} {item} |" for item in items)
        (base / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{rows}\n\n条目总数：{len(items)}\n", encoding="utf-8")
        return base

    def _node(self, container: str, node_id: str, kind: str, *,
              base: str = "base", related: str = "base#R-01",
              status: str = "已确认", record: bool = True,
              items: tuple[str, ...] = ("R-09",), declared: int | None = None) -> Path:
        node = self.root / "product" / "requirements" / base / container / node_id
        node.mkdir(parents=True, exist_ok=True)
        (node / "requirement.md").write_text(
            f"# {node_id}\n\n**类型**：{kind}\n**关联需求**：{related}\n"
            f"**基线需求状态**：已确认\n"
            f"**状态**：{status}\n", encoding="utf-8")
        report_rel = "work/变更请求.md" if kind == "需求变更" else "work/缺陷报告.md"
        report = f"report for {node_id}\n".encode()
        (node / report_rel).parent.mkdir(parents=True, exist_ok=True)
        (node / report_rel).write_bytes(report)
        rows = "\n".join(f"| {item} | p1 | behavior | {node_id} {item} |" for item in items)
        total = len(items) if declared is None else declared
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{rows}\n\n条目总数：{total}\n", encoding="utf-8")
        if record:
            write_record(node, new_record(
                node_id, related, "test", hashlib.sha256(report).hexdigest(),
                report_path=report_rel))
        return node

    def _warns(self, needle: str) -> list[dict]:
        result = lineage.validate(self.root)
        return [item for item in result.checks
                if item["status"] == "WARN" and needle in item["detail"]]

    def _fails(self, needle: str) -> list[dict]:
        result = lineage.validate(self.root)
        return [item for item in result.checks
                if item["status"] == "FAIL" and needle in item["detail"]]

    def test_m278_change_related_to_other_base_fails(self) -> None:
        """M278：变更关联需求指向非物理父 base ⇒ FAIL。"""
        self._base("other")
        self._node("changes", "CHG-20261202-01", "需求变更", related="other#R-01")
        self.assertTrue(self._fails("物理父"), lineage.validate(self.root).checks)

    def test_m279_lineage_item_id_reuse_fails(self) -> None:
        """M279：谱系内条目 ID 复用 ⇒ FAIL。"""
        self._base("base", items=("R-07",))
        self._node("changes", "CHG-20261202-01", "需求变更", items=("R-07",))
        self.assertTrue(self._fails("ID 复用"), lineage.validate(self.root).checks)

    def test_merged_duplicate_item_allowed_only_with_marker_and_equal_row(self) -> None:
        """并入 base 的已收口变更同 ID 条目：带 marker 且逐格相等才放行，否则仍 FAIL。"""
        self._base("base", items=("R-01",))
        node = self._node("changes", "CHG-20261202-01", "需求变更", items=("R-01",),
                          status="已收口")
        row = "| R-01 | p1 | behavior | base R-01 |"
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{row}\n\n条目总数：1\n", encoding="utf-8")
        # 无 marker ⇒ 仍按谱系条目 ID 复用 FAIL
        self.assertTrue(self._fails("ID 复用"), lineage.validate(self.root).checks)
        # 带 marker 且行逐格相等 ⇒ 视为已并入 base，放行
        base_doc = self.root / "product" / "requirements" / "base" / "requirement.md"
        base_doc.write_text(
            base_doc.read_text(encoding="utf-8")
            + "\n## 变更 CHG-20261202-01\n\n"
            + "<!-- atlas:merged-change:CHG-20261202-01 -->\n",
            encoding="utf-8")
        self.assertFalse(self._fails("ID 复用"), lineage.validate(self.root).checks)
        # 同一变更节点内重复同 ID 行（即使两行都与 base 相等）⇒ 节点内重复 FAIL
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{row}\n{row}\n\n条目总数：2\n", encoding="utf-8")
        self.assertTrue(self._fails("节点内条目 ID 重复"), lineage.validate(self.root).checks)
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{row}\n\n条目总数：1\n", encoding="utf-8")
        # marker 不是免死金牌：行不等 ⇒ 仍 FAIL
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | p1 | behavior | 改过但 base 没改 |\n\n条目总数：1\n", encoding="utf-8")
        self.assertTrue(self._fails("ID 复用"), lineage.validate(self.root).checks)
        # 行相等但节点未收口 ⇒ 仍 FAIL
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{row}\n\n条目总数：1\n", encoding="utf-8")
        req_doc = node / "requirement.md"
        req_doc.write_text(req_doc.read_text(encoding="utf-8").replace(
            "**状态**：已收口", "**状态**：已确认"), encoding="utf-8")
        self.assertTrue(self._fails("ID 复用"), lineage.validate(self.root).checks)

    def test_merged_marker_does_not_allow_defect_same_item_id(self) -> None:
        """缺陷节点即便带 marker、行相等也不得共用 base 条目 ID。"""
        self._base("base", items=("R-01",))
        node = self._node("bugs", "BUG-20261202-01", "缺陷", items=("R-01",),
                          status="已收口")
        row = "| R-01 | p1 | behavior | base R-01 |"
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{row}\n\n条目总数：1\n", encoding="utf-8")
        base_doc = self.root / "product" / "requirements" / "base" / "requirement.md"
        base_doc.write_text(
            base_doc.read_text(encoding="utf-8")
            + "\n<!-- atlas:merged-change:BUG-20261202-01 -->\n", encoding="utf-8")
        self.assertTrue(self._fails("ID 复用"), lineage.validate(self.root).checks)

    def test_m280_declared_total_mismatch_fails(self) -> None:
        """M280：items.md 行数 ≠ 声明总数 ⇒ FAIL。"""
        self._node("changes", "CHG-20261202-01", "需求变更",
                   items=("R-09", "R-10"), declared=3)
        self.assertTrue(self._fails("声明总数"), lineage.validate(self.root).checks)

    def test_m281_changes_material_dir_warns(self) -> None:
        """M281：changes/ 下无 requirement.md 的旧来源目录 ⇒ WARN。"""
        self._write("product/requirements/base/changes/materials/note.md", "old\n")
        hits = self._warns("旧来源材料")
        self.assertTrue(hits, lineage.validate(self.root).checks)
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "WARN", result.checks)
        self.assertNotEqual(result.status, "FAIL", result.checks)

    def test_m284_defect_related_to_other_base_fails(self) -> None:
        """M284：缺陷关联需求指向非物理父 base ⇒ FAIL。"""
        self._base("other")
        self._node("bugs", "BUG-20261202-01", "缺陷", related="other#R-01")
        self.assertTrue(self._fails("物理父"), lineage.validate(self.root).checks)

    def test_m285_defect_missing_record_fails(self) -> None:
        """M285：缺陷节点缺 record.json ⇒ FAIL（I3）。"""
        self._node("bugs", "BUG-20261202-01", "缺陷", record=False)
        self.assertTrue(self._fails("缺 record.json"), lineage.validate(self.root).checks)

    def test_m286_legacy_top_level_defect_warns(self) -> None:
        """M286：旧顶层缺陷节点 ⇒ 永久 WARN。"""
        self._base("legacy-bug", kind="缺陷", status="已收口", related="base#R-01")
        hits = self._warns("旧顶层缺陷")
        self.assertTrue(hits, lineage.validate(self.root).checks)
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "WARN", result.checks)
        self.assertNotEqual(result.status, "FAIL", result.checks)

    def test_m287_bugs_material_dir_warns(self) -> None:
        """M287：bugs/ 下无 requirement.md 的旧来源目录 ⇒ WARN。"""
        self._write("product/requirements/base/bugs/materials/note.md", "old\n")
        hits = self._warns("旧来源材料")
        self.assertTrue(hits, lineage.validate(self.root).checks)
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "WARN", result.checks)
        self.assertNotEqual(result.status, "FAIL", result.checks)

    def test_related_item_must_exist_in_lineage(self) -> None:
        """I1：关联条目必须在谱系并集内（可引用变更节点引入的条目）。"""
        self._node("changes", "CHG-20261202-01", "需求变更", items=("R-09",))
        self._node("bugs", "BUG-20261202-01", "缺陷",
                   related="base/changes/CHG-20261202-01#R-09")
        self._node("bugs", "BUG-20261202-02", "缺陷", related="base#R-99")
        self.assertTrue(self._fails("关联条目不存在"), lineage.validate(self.root).checks)

    def test_type_container_cross_fails(self) -> None:
        """I7：changes/ 放缺陷、bugs/ 放变更 ⇒ FAIL。"""
        self._node("changes", "CHG-20261202-01", "缺陷")
        self._node("bugs", "BUG-20261202-01", "需求变更")
        details = [item["detail"] for item in self._fails("不匹配")]
        self.assertEqual(len(details), 2, lineage.validate(self.root).checks)

    def test_node_name_shape_fails(self) -> None:
        """落点编号形态：CHG-01 不得作为新节点目录名。"""
        self._node("changes", "CHG-01", "需求变更")
        self.assertTrue(self._fails("编号形态"), lineage.validate(self.root).checks)

    def test_missing_items_fails(self) -> None:
        """I4：节点缺 items.md ⇒ FAIL。"""
        node = self._node("changes", "CHG-20261202-01", "需求变更")
        (node / "items.md").unlink()
        self.assertTrue(self._fails("缺 items.md"), lineage.validate(self.root).checks)

    def test_missing_items_total_fails(self) -> None:
        """I4：items.md 缺「条目总数」声明 ⇒ FAIL。"""
        node = self._node("changes", "CHG-20261202-01", "需求变更")
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-09 | p1 | behavior | x |\n", encoding="utf-8")
        self.assertTrue(self._fails("条目总数"), lineage.validate(self.root).checks)

    def test_missing_related_fails(self) -> None:
        """I1：节点缺关联需求 ⇒ FAIL。"""
        node = self._node("changes", "CHG-20261202-01", "需求变更")
        doc = node / "requirement.md"
        doc.write_text(
            doc.read_text(encoding="utf-8").replace("**关联需求**：base#R-01\n", ""),
            encoding="utf-8")
        self.assertTrue(self._fails("缺关联需求"), lineage.validate(self.root).checks)

    def test_node_requirement_symlink_fails(self) -> None:
        """RFC §7.1：节点目录名合法但 requirement.md 是 symlink ⇒ FAIL（非 legacy WARN）。"""
        node = self._node("changes", "CHG-20261202-01", "需求变更")
        outside = self.root / "outside.md"
        outside.write_text("# outside\n", encoding="utf-8")
        (node / "requirement.md").unlink()
        (node / "requirement.md").symlink_to(outside)
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "FAIL", result.checks)
        self.assertTrue(any(
            item["status"] == "FAIL" and "symlink" in item["detail"]
            for item in result.checks), result.checks)
        self.assertFalse(any(
            item["status"] == "WARN" and "旧来源材料" in item["detail"]
            for item in result.checks), result.checks)

    def test_container_symlink_fails(self) -> None:
        """symlink changes/ ⇒ FAIL（拒绝目录逃逸）。"""
        outside = self.root / "outside"
        outside.mkdir()
        (self.root / "product" / "requirements" / "base" / "changes").symlink_to(
            outside, target_is_directory=True)
        self.assertTrue(self._fails("symlink"), lineage.validate(self.root).checks)

    def test_nested_node_container_fails(self) -> None:
        """I6：增量节点内再嵌 changes/ 或 bugs/ ⇒ FAIL。"""
        node = self._node("changes", "CHG-20261202-01", "需求变更")
        (node / "bugs" / "BUG-20261202-09").mkdir(parents=True)
        self.assertTrue(self._fails("再嵌节点容器"), lineage.validate(self.root).checks)

    def _exemption_table(self, deadline: str, evidence: str = "commit abc123") -> None:
        self._write(
            "product/reviews/legacy-increment-landing.md",
            "| path | type | 判定 | 证据 | 处置 | 责任人 | 复核期限 |\n"
            "|---|---|---|---|---|---|---|\n"
            "| product/requirements/legacy-bug | 缺陷 | top_level_bug | "
            f"{evidence} | 保留只读 | 维护者 | {deadline} |\n")

    def test_legacy_item_signed_exemption_warns(self) -> None:
        """§10.2.1：豁免表签认 ⇒ 仍 WARN，detail 标注已签认。"""
        self._base("legacy-bug", kind="缺陷", status="已收口", related="base#R-01")
        deadline = (date.today() + timedelta(days=30)).isoformat()
        self._exemption_table(deadline)
        details = [item["detail"] for item in self._warns("旧顶层缺陷")]
        self.assertTrue(any("已签认" in detail for detail in details), details)
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "WARN", result.checks)
        self.assertNotEqual(result.status, "FAIL", result.checks)

    def test_legacy_item_expired_exemption_warns(self) -> None:
        """§10.2.1：复核期限过期 ⇒ WARN 标注已过期，不升级 FAIL。"""
        self._base("legacy-bug", kind="缺陷", status="已收口", related="base#R-01")
        self._exemption_table("2000-01-01")
        details = [item["detail"] for item in self._warns("旧顶层缺陷")]
        self.assertTrue(any("已过期" in detail for detail in details), details)
        self.assertEqual(lineage.validate(self.root).status, "WARN")

    def test_exemption_bad_row_warns(self) -> None:
        """§10.2.1：豁免行缺证据 ⇒ WARN（不阻断）。"""
        self._base("legacy-bug", kind="缺陷", status="已收口", related="base#R-01")
        self._exemption_table("2099-01-01", evidence="")
        self.assertTrue(self._warns("缺证据"), lineage.validate(self.root).checks)
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "WARN", result.checks)
        self.assertNotEqual(result.status, "FAIL", result.checks)

    def test_m289_candidate_base_with_increment_fails(self) -> None:
        """M289：候选态 base 挂缺陷 ⇒ FAIL。"""
        self._base("base", status="候选")
        self._node("bugs", "BUG-20261202-01", "缺陷")
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "FAIL", result.checks)
        self.assertTrue(any(
            item["status"] == "FAIL" and "候选态" in item["detail"]
            for item in result.checks), result.checks)

    def test_valid_change_and_defect_nodes_pass(self) -> None:
        """正控：合法变更/缺陷节点（含缺陷引用变更节点条目）⇒ PASS。"""
        self._node("changes", "CHG-20261202-01", "需求变更", items=("R-09",))
        self._node("bugs", "BUG-20261202-01", "缺陷",
                   related="base/changes/CHG-20261202-01#R-09", items=("R-10",))
        result = lineage.validate(self.root)
        self.assertEqual(result.status, "PASS", result.checks)

    def test_change_list_target_emits_lineage_and_splits_rows(self) -> None:
        """S6：`list --target <base>` 输出 lineage 机器面，changes/bugs 按节点类型分流。"""
        self._node("changes", "CHG-20261202-01", "需求变更", items=("R-09",))
        self._node("bugs", "BUG-20261202-01", "缺陷", items=("R-10",))
        proc = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / "atlas_bug.py"),
             "list", "--target", "product/requirements/base", "--json",
             "--root", str(self.root)],
            cwd=PKG_ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual([row["id"] for row in payload["changes"]], ["CHG-20261202-01"])
        self.assertEqual([row["id"] for row in payload["bugs"]], ["BUG-20261202-01"])
        self.assertEqual(payload["lineage"]["base_status"], "已确认")
        self.assertEqual(payload["lineage"]["open_changes"], ["CHG-20261202-01"])
        self.assertEqual(payload["lineage"]["open_bugs"], ["BUG-20261202-01"])
        self.assertEqual(payload["lineage"]["lineage_status"], "有增量在途")

    def test_inventory_lists_direct_files_under_containers(self) -> None:
        """N4：`changes/`、`bugs/` 下直接放文件也进旧来源材料清单。"""
        self._write("product/requirements/base/changes/note.md", "old\n")
        self._write("product/requirements/base/bugs/trace.md", "old\n")
        proc = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / "atlas_bug.py"),
             "inventory", "--legacy", "--json", "--root", str(self.root)],
            cwd=PKG_ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertTrue(any(str(item["path"]).endswith("changes/note.md")
                            for item in payload["legacy_changes_dirs"]), payload)
        self.assertTrue(any(str(item["path"]).endswith("bugs/trace.md")
                            for item in payload["legacy_bugs_dirs"]), payload)

    def test_gates_doc_scope_matches_validator(self) -> None:
        """N5：gates.md ④/⑥ 不得比机器判据写宽（跨归档复用/冻结改写归人工与 git 审计）。"""
        text = (PKG_ROOT / "shared" / "gates.md").read_text(encoding="utf-8")
        self.assertIn("跨归档复用靠人工", text)
        self.assertIn("RFC §7.3 显式盲区", text)

    def test_inventory_lists_legacy_paths_read_only(self) -> None:
        """inventory：只读列出旧顶层节点、旧来源目录与孤儿关联。"""
        self._base("legacy-change", kind="需求变更", status="已收口",
                   related="base#R-01")
        self._base("legacy-bug", kind="缺陷", status="已收口",
                   related="base#R-01")
        self._write("product/requirements/base/changes/materials/note.md", "old\n")
        self._write("product/requirements/base/bugs/materials/note.md", "old\n")
        orphan = self._node("changes", "CHG-20261202-01", "需求变更",
                            related="missing#R-01")
        proc = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / "atlas_bug.py"),
             "inventory", "--legacy", "--json", "--root", str(self.root)],
            cwd=PKG_ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual([item["type"] for item in payload["top_level_changes"]],
                         ["需求变更"])
        self.assertEqual([item["type"] for item in payload["top_level_bugs"]], ["缺陷"])
        self.assertEqual(len(payload["legacy_changes_dirs"]), 1)
        self.assertEqual(len(payload["legacy_bugs_dirs"]), 1)
        self.assertEqual(payload["legacy_changes_dirs"][0]["type"], "unknown")
        self.assertTrue(any(item["path"].endswith("CHG-20261202-01")
                            for item in payload["orphan_links"]), payload)
        self.assertTrue(orphan.is_dir(), "inventory 不得搬移/删除节点")

    def test_merged_duplicate_accepts_sha256_marker_and_rejects_fenced_or_conflict(self) -> None:
        """RFC-20261228-01：sha256 marker 放行已并入重复条目；围栏/双 marker/畸形 marker 拒绝放行。"""
        sha = "a" * 64
        self._base("base", items=("R-01",))
        node = self._node("changes", "CHG-20261228-01", "需求变更",
                          status="已收口", items=("R-02",))
        row = "| R-02 | p2 | 变更 | 同步条目 |"
        (node / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            f"{row}\n\n条目总数：1\n", encoding="utf-8")
        self._write(
            "product/requirements/base/items.md",
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | p1 | 正文 | 初始条目 |\n"
            f"{row}\n\n条目总数：2\n",
        )
        base_doc = self.root / "product/requirements/base/requirement.md"
        orig = base_doc.read_text(encoding="utf-8")

        base_doc.write_text(
            orig + f"\n<!-- atlas:merged-change:CHG-20261228-01 sha256:{sha} -->\n",
            encoding="utf-8")
        self.assertTrue(lineage.validate(self.root).ok)

        base_doc.write_text(
            orig + f"\n```\n<!-- atlas:merged-change:CHG-20261228-01 sha256:{sha} -->\n```\n",
            encoding="utf-8")
        self.assertFalse(lineage.validate(self.root).ok)

        base_doc.write_text(
            orig + "\n<!-- atlas:merged-change:CHG-20261228-01 -->\n"
            f"<!-- atlas:merged-change:CHG-20261228-01 sha256:{sha} -->\n",
            encoding="utf-8")
        self.assertFalse(lineage.validate(self.root).ok)

        base_doc.write_text(
            orig + "\n<!-- atlas:merged-change:CHG-20261228-01 sha256:bad -->\n",
            encoding="utf-8")
        self.assertFalse(lineage.validate(self.root).ok)


if __name__ == "__main__":
    unittest.main()
