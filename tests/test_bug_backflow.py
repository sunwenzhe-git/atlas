#!/usr/bin/env python3
"""Standard-library regression tests for canonical defect backflow."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

from _support import bug_backflow as backflow
from _support import bug_record as records
from scripts import atlas_bug

BUG_ID = "bug-login"
RELATED = "baseline#R-01"
RECORD_REL = f"product/requirements/{BUG_ID}/record.json"
REQUIREMENT_REL = f"product/requirements/{BUG_ID}/requirement.md"
REPORT_REL = f"product/requirements/{BUG_ID}/work/缺陷报告.md"
FIXED_AT = "2026-01-02T03:04:05+00:00"


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "user.name=Atlas Test", "-c", "user.email=atlas-test@example.invalid", *args],
        cwd=root, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, (args, result.stdout, result.stderr)
    return result.stdout


def file_state(root: Path) -> dict[str, tuple[str, bytes | str]]:
    state: dict[str, tuple[str, bytes | str]] = {}
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(name for name in dirs if name != ".git")
        base = Path(current)
        for name in sorted(files):
            path = base / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                state[rel] = ("symlink", os.readlink(path))
            else:
                state[rel] = ("file", path.read_bytes())
    return state


class BugBackflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="atlas-bug-backflow-")
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "repo").resolve()
        self.root.mkdir()
        git(self.root, "init", "-q")
        git(self.root, "config", "core.autocrlf", "false")
        self._write("src/service.py", "def calculate():\n    return 1\n")
        self._write("src/record.json", '{"implementation": 1}\n')
        self._write("baseline.txt", "symlink target\n")
        self._write("product/stack-profile.yaml", "origin: adopt\n")
        self._write(
            "product/requirements/baseline/requirement.md",
            "# 基线需求\n\n**类型**：初始需求\n**状态**：已确认\n",
        )
        self._write(
            "product/requirements/baseline/items.md",
            "# 条目\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | baseline#R-01 | 行为 | 登录失败不得继续 |\n",
        )
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "baseline")

    def _write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def _prepare_bug(self, *, code: str | None = None,
                     requirement_prefix: str = "", requirement_extra: str = "") -> Path:
        # Keep downstream cases independent from bootstrap's own coverage below.
        req_root = self.root / "product" / "requirements" / BUG_ID
        (req_root / "work").mkdir(parents=True)
        report = "现象：登录失败\n期望：可重试\n"
        requirement = (
            f"# 缺陷 {BUG_ID}\n\n**类型**：缺陷\n**关联需求**：{RELATED}\n**状态**：候选\n"
        )
        (req_root / "requirement.md").write_text(
            requirement_prefix + requirement + requirement_extra, encoding="utf-8", newline="\n",
        )
        (req_root / "items.md").write_text(
            "# 落点条目表\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | baseline#R-01 | 关联需求 | 引用既有行为条款 |\n",
            encoding="utf-8", newline="\n",
        )
        (req_root / "work" / "缺陷报告.md").write_text(report, encoding="utf-8", newline="\n")
        record = records.new_record(BUG_ID, RELATED, "test", hashlib.sha256(report.encode()).hexdigest())
        records.write_record(req_root, record)
        if code is not None:
            self._write("src/service.py", code)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "bug intake")
        return req_root

    def _artifact_paths(self, req_root: Path) -> set[str]:
        return backflow.artifact_paths(self.root, req_root, records.read_record(req_root))

    def _stage_full_oids(self, *paths: str) -> None:
        # Isolate git's default abbreviation; the fingerprint test asserts full OIDs.
        git(self.root, "config", "core.abbrev", "40")
        git(self.root, "add", *paths)

    def _run_bug(self, *args: str) -> tuple[subprocess.CompletedProcess, dict]:
        result = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / "atlas_bug.py"),
             "--root", str(self.root), "--json", *args],
            capture_output=True, text=True, timeout=120,
        )
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            self.fail(f"atlas_bug did not return JSON: rc={result.returncode}\n{result.stdout}\n{result.stderr}")
        return result, payload

    def _assert_unsupported(self, rel: str) -> None:
        req_root = self.root / "product" / "requirements" / BUG_ID
        with self.assertRaises(backflow.BackflowError) as raised:
            backflow.source_snapshot(self.root, "staged", None, self._artifact_paths(req_root))
        self.assertEqual(raised.exception.cause, "bug_backflow_unsupported_object_type")
        self.assertIn(rel, str(raised.exception))

    def _decision_fixture(self, tokens: tuple[str, ...] = ("E_LOGIN",)) -> tuple[Path, dict, Path]:
        code = "".join(f'VALUE_{index} = "{token}"\n' for index, token in enumerate(tokens))
        replacement_code = "".join(
            f'VALUE_{index} = "changed-{index}"\n' for index in range(len(tokens))
        )
        requirement_prefix = "---\nversion: 1.2.3\ndate: 2026-01-01\n---\n\n"
        requirement_extra = "\n" + "\n".join(f"文档引用 {token}" for token in tokens)
        requirement_extra += (
            "\n\n## 变更记录\n\n"
            "| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n"
            "|---|---|---|---|---|\n"
            "| 1.2.3 | 2026-01-01 | 初稿 | 无 | 已校验 |\n"
        )
        req_root = self._prepare_bug(
            code=code, requirement_prefix=requirement_prefix,
            requirement_extra=requirement_extra,
        )
        self._write("src/service.py", replacement_code)
        self._stage_full_oids("src/service.py")
        result, payload = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "conflict")
        record = records.read_record(req_root)
        self.assertEqual(record["backflow_status"], "needs_decision")
        # Every executable hunk also has an adapter-proof conflict.  Keep the
        # fixture focused on the identifier conflicts that carry exact old text.
        identifier_conflicts = [
            conflict for conflict in record["conflicts"]
            if conflict["old"] in tokens
        ]
        self.assertEqual(len(identifier_conflicts), len(tokens))
        requirement_bytes = (req_root / "requirement.md").read_bytes()
        decisions = []
        for index, conflict in enumerate(identifier_conflicts):
            decisions.append({
                "id": f"decision-{index + 1}", "conflict_id": conflict["id"],
                "path": REQUIREMENT_REL,
                "old_sha256": hashlib.sha256(requirement_bytes).hexdigest(),
                "old": conflict["old"], "new": "已确认移除",
                "by": "reviewer", "at": FIXED_AT, "conclusion": "文档与实现一致",
            })
        adapter_conflict = next(
            conflict for conflict in record["conflicts"]
            if "adapter" in conflict["reason"]
        )
        decisions.append({
            "id": f"decision-{len(tokens) + 1}",
            "conflict_id": adapter_conflict["id"], "path": REQUIREMENT_REL,
            "old_sha256": hashlib.sha256(requirement_bytes).hexdigest(),
            "old": "", "new": "",
            "by": "reviewer", "at": FIXED_AT, "conclusion": "行为语义已人工确认",
        })
        decision_payload = {
            "bug": BUG_ID, "source_sha256": record["source"]["sha256"],
            "decisions": decisions,
        }
        decision_path = Path(self.temp.name) / "decisions.json"
        decision_path.write_text(json.dumps(decision_payload, ensure_ascii=False), encoding="utf-8")
        return req_root, decision_payload, decision_path

    def _assert_rejected_decision_writes_nothing(self, mutate, expected_message: str) -> None:
        req_root, payload, decision_path = self._decision_fixture(("E_LOGIN", "E_TIMEOUT"))
        mutate(payload)
        decision_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        before = file_state(self.root)
        result, output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
            "--decision-file", str(decision_path),
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output["cause"], "bug_backflow_pending")
        self.assertIn(expected_message, output["message"])
        self.assertEqual(file_state(self.root), before, "rejected decision changed repository files")
        self.assertEqual(records.read_record(req_root)["backflow_status"], "needs_decision")

    def test_record_schema_roundtrip_and_history_genesis(self) -> None:
        req_root = self.root / "product" / "requirements" / "roundtrip-bug"
        (req_root / "work").mkdir(parents=True)
        report = b"roundtrip evidence\n"
        (req_root / "work" / "缺陷报告.md").write_bytes(report)
        (req_root / "requirement.md").write_text(
            "# Roundtrip\n\n**类型**：缺陷\n**关联需求**：baseline#R-01\n**状态**：候选\n",
            encoding="utf-8",
        )
        with patch.object(records, "utc_now", return_value=FIXED_AT):
            record = records.new_record(
                "roundtrip-bug", RELATED, "test", hashlib.sha256(report).hexdigest())
            genesis_hash = record["content_sha256"]
            records.append_history(
                record, "analysis", source_sha256=record["source"]["sha256"],
                document_sha256={"product/facts/demo-facts.md": "b" * 64},
            )
        records.write_record(req_root, record)
        loaded = records.read_record(req_root)
        self.assertEqual(loaded, record)
        self.assertEqual(records.validate_record(loaded, requirement_root=req_root), [])
        self.assertEqual(loaded["content_sha256"], records.record_content_hash(loaded))
        self.assertEqual(loaded["history"][0]["seq"], 1)
        self.assertEqual(loaded["history"][0]["event"], "bootstrap")
        self.assertIsNone(loaded["history"][0]["prev_content_sha256"])
        self.assertEqual(loaded["history"][1]["seq"], 2)
        self.assertEqual(loaded["history"][1]["prev_content_sha256"], genesis_hash)
        self.assertEqual(loaded["history"][1]["document_sha256"], {"product/facts/demo-facts.md": "b" * 64})

    def test_bootstrap_with_valid_related_requirement(self) -> None:
        defect_id = "BUG-20261202-01"
        req_root = backflow.bootstrap_defect(self.root, defect_id, RELATED, "现象\n", "prod")
        self.assertEqual(
            req_root,
            self.root / "product" / "requirements" / "baseline" / "bugs" / defect_id)
        fields, findings = backflow.strict_requirement_fields(req_root)
        self.assertEqual(findings, [])
        self.assertEqual(fields["类型"], "缺陷")
        self.assertEqual(fields["关联需求"], RELATED)
        report = (req_root / "work" / "缺陷报告.md").read_bytes()
        record = records.read_record(req_root)
        self.assertEqual(record["report"]["sha256"], hashlib.sha256(report).hexdigest())
        self.assertEqual(record["dedupe_key"],
                         f"缺陷:work/缺陷报告.md:{RELATED}:{record['report']['sha256']}")
        self.assertEqual(records.validate_record(record, requirement_root=req_root), [])
        from validators import validate_increment_lineage as lineage
        self.assertEqual(lineage.validate(self.root).status, "PASS")

    def test_bootstrap_change_lands_under_changes(self) -> None:
        """批 2：需求变更落 `<base>/changes/<CHG-id>/`，base 不改写。"""
        change_id = "CHG-20261202-01"
        base_doc = self.root / "product" / "requirements" / "baseline" / "requirement.md"
        before = base_doc.read_bytes()
        req_root = backflow.bootstrap_defect(
            self.root, change_id, RELATED, "变更请求\n", "prod", kind="需求变更")
        self.assertEqual(
            req_root,
            self.root / "product" / "requirements" / "baseline" / "changes" / change_id)
        fields, findings = backflow.strict_requirement_fields(req_root)
        self.assertEqual(findings, [])
        self.assertEqual(fields["类型"], "需求变更")
        self.assertEqual(fields["关联需求"], RELATED)
        self.assertIn("**基线需求状态**：已确认",
                      (req_root / "requirement.md").read_text(encoding="utf-8"))
        from validators import validate_increment_lineage as lineage
        self.assertEqual(lineage.validate(self.root).status, "PASS")
        record = records.read_record(req_root)
        self.assertEqual(record["id"], change_id)
        self.assertEqual(record["report"]["path"], "work/变更请求.md")
        self.assertEqual(base_doc.read_bytes(), before, "base requirement.md 不得被改写")

    def test_increment_lineage_gate_after_write(self) -> None:
        """S7：atlas change 落盘后即时跑增量谱系门；缺基线节点必红。"""
        req_root = backflow.bootstrap_defect(
            self.root, "CHG-20261202-05", RELATED, "变更\n", "prod",
            kind="需求变更")
        atlas_bug._assert_increment_lineage(self.root, req_root)  # 正控：合法不抛
        doc = req_root / "requirement.md"
        doc.write_text(doc.read_text(encoding="utf-8").replace(
            "**基线需求状态**：已确认\n", ""), encoding="utf-8")
        failures = atlas_bug._increment_lineage_failures(self.root, req_root)
        self.assertTrue(failures)
        with self.assertRaises(backflow.BackflowError) as raised:
            atlas_bug._assert_increment_lineage(self.root, req_root)
        self.assertEqual(raised.exception.cause, "increment_lineage_invalid")

    def test_increment_lineage_gate_scoped_to_node_not_siblings(self) -> None:
        """S7 收窄：同 base 其它历史坏节点不得连坐本节点的即时门。"""
        good = backflow.bootstrap_defect(
            self.root, "CHG-20261202-06", RELATED, "变更\n", "prod",
            kind="需求变更")
        bad = backflow.bootstrap_defect(
            self.root, "CHG-20261202-07", RELATED, "变更二\n", "prod",
            kind="需求变更")
        bad_doc = bad / "requirement.md"
        bad_doc.write_text(bad_doc.read_text(encoding="utf-8").replace(
            "**基线需求状态**：已确认\n", ""), encoding="utf-8")
        # 同 base 下 bad 节点已坏，但 good 节点的即时门只校验自身 ⇒ 无 FAIL。
        self.assertEqual(atlas_bug._increment_lineage_failures(self.root, good), [])
        self.assertTrue(atlas_bug._increment_lineage_failures(self.root, bad))

    def test_bootstrap_change_accepts_qualified_unit(self) -> None:
        change_id = "CHG-20261202-02"
        req_root = backflow.bootstrap_defect(
            self.root, f"baseline/changes/{change_id}", RELATED,
            "变更请求\n", "prod", kind="需求变更")
        self.assertEqual(req_root.name, change_id)
        self.assertEqual(req_root.parent.name, "changes")
        self.assertEqual(req_root.parent.parent.name, "baseline")

    def test_version_bump_is_atomic_not_in_place(self) -> None:
        """M390a / M390b：版本推进 tmp+os.replace；无版本/非 semver 文档追加变更记录；围栏示例不误插。"""
        path = self.root / "doc.md"
        path.write_text(
            "---\ntitle: x\nversion: 1.0.0\ndate: 2026-01-01\n---\n\n"
            "## 变更记录\n\n| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |\n"
            "|---|---|---|---|---|\n",
            encoding="utf-8")
        real = Path.write_text

        def broken(self, data, *args, **kwargs):
            if self == path:
                real(self, "PARTIAL", *args, **kwargs)
                raise OSError("disk full")
            return real(self, data, *args, **kwargs)

        with patch.object(Path, "write_text", broken):
            supported, _before, after = backflow._bump_version_and_change(
                path, "bug-x", "CHG-20261202-01")
        self.assertTrue(supported)
        self.assertEqual(after, "1.0.1")
        text = path.read_text(encoding="utf-8")
        self.assertNotIn("PARTIAL", text)
        self.assertIn("version: 1.0.1", text)
        raw = self.root / "doc-raw.md"
        raw.write_text("---\nversion: vNext\ndate: 2026-01-01\n---\n\n# X\n", encoding="utf-8")
        supported, before, after = backflow._bump_version_and_change(raw, "bug-y", "CHG-1")
        self.assertFalse(supported)
        self.assertIsNone(before)
        self.assertIsNone(after)
        raw_text = raw.read_text(encoding="utf-8")
        self.assertIn("| vNext |", raw_text)
        self.assertIn("## 变更记录", raw_text)
        fenced = self.root / "doc-fence.md"
        fenced.write_text("# Y\n\n```md\n## 变更记录\n```\n", encoding="utf-8")
        supported, _before, _after = backflow._bump_version_and_change(fenced, "bug-z", "CHG-2")
        self.assertFalse(supported)
        fenced_text = fenced.read_text(encoding="utf-8")
        self.assertEqual(fenced_text.count("## 变更记录"), 2)
        self.assertTrue(fenced_text.rstrip().endswith("| 已校验 |"))

    def test_auto_stage_failure_rolls_back_new_node(self) -> None:
        """N2：--auto-stage 失败回滚刚建节点，重跑不会撞「落点已存在」。"""
        report = self.root / "defect-report.md"
        report.write_text("现象\n", encoding="utf-8")
        args = argparse.Namespace(
            action="run", slug=None, target=None,
            unit="baseline/bugs/BUG-20261202-07", kind="缺陷",
            requirement=RELATED, report=str(report), stage="prod",
            auto_stage=True, json=True, from_=None, root_cause=None,
            decision_file=None, commit=None, pr=None, legacy=False, dry_run=False)
        with patch.object(atlas_bug, "_stage_artifacts",
                          side_effect=RuntimeError("git add failed")):
            with self.assertRaises(RuntimeError):
                atlas_bug.run(args, self.root)
        self.assertFalse(
            (self.root / "product" / "requirements" / "baseline" / "bugs"
             / "BUG-20261202-07").exists())

    def test_bootstrap_rejects_archived_base_write(self) -> None:
        """S2：归档 base 只读，拒绝在 archive/<月>/<base>/ 下新建增量节点。"""
        archive = self.root / "product" / "requirements" / "archive" / "2026-12"
        archive.mkdir(parents=True)
        shutil.move(str(self.root / "product" / "requirements" / "baseline"),
                    str(archive / "baseline"))
        with self.assertRaises(backflow.BackflowError) as raised:
            backflow.bootstrap_defect(
                self.root, "CHG-20261202-09", RELATED, "变更\n", "prod",
                kind="需求变更")
        self.assertEqual(raised.exception.cause, "bug_backflow_invalid")
        self.assertFalse((archive / "baseline" / "changes").exists())

    def test_bootstrap_rejects_missing_related_baseline(self) -> None:
        defect_id = "BUG-20261202-02"
        shutil.rmtree(self.root / "product" / "requirements" / "baseline")
        with self.assertRaises(backflow.BackflowError) as raised:
            backflow.bootstrap_defect(self.root, defect_id, RELATED, "现象\n", "test")
        self.assertEqual(raised.exception.cause, "bug_backflow_missing")
        self.assertFalse(
            (self.root / "product" / "requirements" / "baseline" / "bugs" / defect_id).exists())
        self.assertEqual(
            list((self.root / "product" / "requirements" / "baseline" / "bugs")
                 .glob(f".{defect_id}.*")), [])

    def test_bootstrap_rejects_cross_container_unit(self) -> None:
        """坏输入：变更节点落 bugs/、缺陷节点用 CHG id 都必须红。"""
        with self.assertRaises(backflow.BackflowError):
            backflow.bootstrap_defect(
                self.root, "baseline/bugs/CHG-20261202-09", RELATED,
                "变更\n", "prod", kind="需求变更")
        with self.assertRaises(backflow.BackflowError):
            backflow.bootstrap_defect(
                self.root, "CHG-20261202-09", RELATED, "现象\n", "prod", kind="缺陷")

    def test_staged_fingerprint_excludes_exact_artifacts_but_not_src_record(self) -> None:
        """M388a / M388b：指纹排除流程产物与落点子树；前缀按路径段匹配且先于 unsupported。"""
        req_root = self._prepare_bug()
        self._write(REQUIREMENT_REL, (self.root / REQUIREMENT_REL).read_text(encoding="utf-8") + "\n文档产物\n")
        self._write(REPORT_REL, (self.root / REPORT_REL).read_text(encoding="utf-8") + "补充证据\n")
        self._write("product/facts/demo-facts.md", "# Demo PRD\n")
        self._write(".atlas/tasks/bug-login/attempts.jsonl", '{"attempt": 1}\n')
        self._write("product/requirements/bug-login/work/notes.md", "notes\n")
        sibling = self._write("product/requirements/bug-login-2/work/notes.md", "sibling\n")
        link = self.root / ".atlas/tasks/bug-login/link"
        link.symlink_to("../src/service.py")
        record = records.read_record(req_root)
        record["root_cause"] = "文档产物不得进入实现指纹"
        record["report"]["sha256"] = hashlib.sha256((self.root / REPORT_REL).read_bytes()).hexdigest()
        record["dedupe_key"] = f"{RELATED}:{record['report']['sha256']}"
        records.refresh_hashes(record)
        records.write_record(req_root, record)
        self._write("src/record.json", '{"implementation": 2}\n')
        git(self.root, "add", REQUIREMENT_REL, REPORT_REL, "product/facts/demo-facts.md", RECORD_REL,
            "src/record.json", ".atlas/tasks/bug-login/attempts.jsonl",
            "product/requirements/bug-login/work/notes.md",
            "product/requirements/bug-login-2/work/notes.md", ".atlas/tasks/bug-login/link")
        artifacts = {RECORD_REL, REQUIREMENT_REL, REPORT_REL, "product/facts/demo-facts.md"}
        excludes = backflow.fingerprint_excludes(self.root, req_root)
        snapshot = backflow.source_snapshot(self.root, "staged", None, artifacts,
                                            exclude_prefixes=excludes)
        sibling_rel = sibling.relative_to(self.root).as_posix()
        self.assertEqual([item["path"] for item in snapshot["implementation_files"]],
                         sorted([sibling_rel, "src/record.json"]))
        self.assertFalse(backflow._excluded_implementation(
            "product/requirements/bug-login-2/work/notes.md", excludes))
        implementation = next(item for item in snapshot["implementation_files"]
                              if item["path"] == "src/record.json")
        self.assertRegex(implementation["old_oid"], r"^[0-9a-f]{40}$")
        self.assertRegex(implementation["new_oid"], r"^[0-9a-f]{40}$")
        payload = {key: value for key, value in snapshot.items() if key != "sha256"}
        self.assertEqual(snapshot["sha256"], hashlib.sha256(records.canonical_bytes(payload)).hexdigest())

    def test_index_worktree_divergence_is_reported(self) -> None:
        req_root = self._prepare_bug()
        self._write("src/service.py", "def calculate():\n    return 2\n")
        git(self.root, "add", "src/service.py")
        snapshot = backflow.source_snapshot(self.root, "staged", None, self._artifact_paths(req_root))
        self._write("src/service.py", "def calculate():\n    return 3\n")
        findings = backflow.index_worktree_findings(self.root, snapshot, self._artifact_paths(req_root))
        self.assertIn("index/worktree 不一致：src/service.py", findings)

    def test_artifact_index_worktree_divergence_is_reported(self) -> None:
        req_root = self._prepare_bug()
        record = records.read_record(req_root)
        record["root_cause"] = "staged root cause"
        records.refresh_hashes(record)
        records.write_record(req_root, record)
        git(self.root, "add", RECORD_REL)
        snapshot = backflow.source_snapshot(self.root, "staged", None, self._artifact_paths(req_root))
        record["root_cause"] = "unstaged root cause"
        records.refresh_hashes(record)
        records.write_record(req_root, record)
        findings = backflow.index_worktree_findings(self.root, snapshot, self._artifact_paths(req_root))
        self.assertIn(f"回推产物 index/worktree 不一致：{RECORD_REL}", findings)

    def test_new_symlink_is_unsupported(self) -> None:
        self._prepare_bug()
        (self.root / "src" / "link").symlink_to("../baseline.txt")
        git(self.root, "add", "src/link")
        self._assert_unsupported("src/link")

    def test_gitlink_is_unsupported(self) -> None:
        self._prepare_bug()
        nested = self.root / "src" / "vendor"
        nested.mkdir()
        git(nested, "init", "-q")
        (nested / "module.txt").write_text("nested module\n", encoding="utf-8")
        git(nested, "add", "module.txt")
        git(nested, "commit", "-qm", "nested module")
        git(self.root, "add", "src/vendor")
        self._assert_unsupported("src/vendor")

    def test_regular_file_to_symlink_type_change_is_unsupported(self) -> None:
        self._prepare_bug()
        path = self.root / "src" / "service.py"
        path.unlink()
        path.symlink_to("../baseline.txt")
        git(self.root, "add", "src/service.py")
        entries = backflow._raw_entries(self.root, "staged", None)
        self.assertEqual(entries[0]["status"], "T")
        self._assert_unsupported("src/service.py")

    def test_paths_only_spec_change_needs_decision(self) -> None:
        self._prepare_bug()
        self._write(
            ".atlas/spec/structure/domains/demo.md",
            "---\npaths:\n  - src/**\n---\n\n# Demo\n\nOnly path scope is known.\n",
        )
        git(self.root, "add", ".atlas/spec/structure/domains/demo.md")
        git(self.root, "commit", "-qm", "path scope")
        self._write("src/service.py", "def calculate():\n    return 2\n")
        self._stage_full_oids("src/service.py")
        result, payload = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "conflict")
        record = records.read_record(self.root / "product" / "requirements" / BUG_ID)
        self.assertEqual(record["backflow_status"], "needs_decision")
        self.assertTrue(any(item["action"] == "pending" for item in record["impact"]))
        self.assertTrue(any("adapter" in item["reason"] for item in record["conflicts"]))

    def test_same_identifier_executable_change_still_needs_decision(self) -> None:
        """M387a / M387b：弱 token 新增不阻断、error 收窄；新增强锚仍可签。"""
        code = '<button data-testid="login-button">Old</button>\n'
        self._prepare_bug(requirement_extra="\n页面标识符 login-button。\n")
        self._write("src/page.html", code)
        git(self.root, "add", "src/page.html")
        git(self.root, "commit", "-qm", "page baseline")
        entries = [(f"k{index:02d}", f"v{index:02d}") for index in range(39)] + [
            ("justifyContent", "flex-end"), ("color", "#34d399"),
            ("value", "NewSecretValue0000"), ("MAX_RETRY", "retry"),
            ("ENOENT", "missing"), ("mode", "auto"),
            ("margins", "12px"), ("fontSize", "14px"),
        ]
        self.assertEqual(len(entries), 47)
        changed = code.replace("Old", "New") + "<script>\nconst styles = {\n" + "\n".join(
            f'{key}: "{value}",' for key, value in entries) + "\n};\n</script>\n"
        self._write("src/page.html", changed)
        self._stage_full_oids("src/page.html")
        result, payload = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "conflict")
        record = records.read_record(self.root / "product" / "requirements" / BUG_ID)
        self.assertEqual(record["backflow_status"], "needs_decision")
        self.assertEqual(len(record["conflicts"]), 1)
        self.assertIn("adapter", record["conflicts"][0]["reason"])
        soft = {token for pair in entries for token in pair}
        leaked = [item for item in record["conflicts"]
                  if item["old"] in soft or item["new"] in soft]
        self.assertEqual(leaked, [])

        strong = changed + '<div data-testid="new-anchor"></div>\n'
        self._write("src/page.html", strong)
        self._stage_full_oids("src/page.html")
        result, _payload = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        record = records.read_record(self.root / "product" / "requirements" / BUG_ID)
        anchor_conflict = next(item for item in record["conflicts"]
                               if item["new"] == "new-anchor")
        adapter_conflict = next(item for item in record["conflicts"]
                                if "adapter" in item["reason"])
        requirement_bytes = (self.root / REQUIREMENT_REL).read_bytes()
        base_sha = hashlib.sha256(requirement_bytes).hexdigest()
        anchor = f"# 缺陷 {BUG_ID}"
        decisions = [{
            "id": "decision-2", "conflict_id": anchor_conflict["id"],
            "path": REQUIREMENT_REL, "old_sha256": base_sha,
            "old": anchor, "new": anchor + "\n\n标识符 new-anchor",
            "by": "reviewer", "at": FIXED_AT, "conclusion": "新增锚已进文档",
        }, {
            "id": "decision-1", "conflict_id": adapter_conflict["id"],
            "path": REQUIREMENT_REL, "old_sha256": base_sha,
            "old": "", "new": "",
            "by": "reviewer", "at": FIXED_AT, "conclusion": "行为语义已人工确认",
        }]
        decision_payload = {
            "bug": BUG_ID, "source_sha256": record["source"]["sha256"],
            "decisions": decisions,
        }
        decision_path = Path(self.temp.name) / "anchor-decisions.json"
        decision_path.write_text(json.dumps(decision_payload, ensure_ascii=False),
                                 encoding="utf-8")
        result, output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "行为确认",
            "--decision-file", str(decision_path))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        record = records.read_record(self.root / "product" / "requirements" / BUG_ID)
        self.assertEqual(record["backflow_status"], "applied")
        self.assertEqual(record["decisions"][0]["id"], "decision-1")
        requirement = (self.root / REQUIREMENT_REL).read_text(encoding="utf-8")
        self.assertIn("## 变更记录", requirement)
        self.assertIn("decision-1", requirement)
        self.assertIn("new-anchor", requirement)
        git(self.root, "add", "--", RECORD_REL, REQUIREMENT_REL)
        checked = backflow.validate_backflow(
            self.root, {"requirement_root": f"product/requirements/{BUG_ID}"})
        self.assertEqual(checked["findings"], [])

    def test_decision_with_wrong_bug_writes_nothing(self) -> None:
        self._assert_rejected_decision_writes_nothing(
            lambda payload: payload.update(bug="other-bug"), "unit 与当前变更/缺陷不一致",
        )

    def test_decision_with_wrong_source_writes_nothing(self) -> None:
        self._assert_rejected_decision_writes_nothing(
            lambda payload: payload.update(source_sha256="0" * 64), "source_sha256",
        )

    def test_decision_with_wrong_old_hash_writes_nothing(self) -> None:
        def mutate(payload: dict) -> None:
            payload["decisions"][0]["old_sha256"] = "0" * 64
        self._assert_rejected_decision_writes_nothing(mutate, "摘要不匹配")

    def test_decision_that_leaves_conflict_old_value_writes_nothing(self) -> None:
        def mutate(payload: dict) -> None:
            target = next(item for item in payload["decisions"] if item["old"] == "E_LOGIN")
            target["new"] = "E_LOGIN 仍保留"
            text = (self.root / REQUIREMENT_REL).read_text(encoding="utf-8")
            for decision in payload["decisions"]:
                decision["old_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
                text = text.replace(decision["old"], decision["new"], 1)
        self._assert_rejected_decision_writes_nothing(mutate, "冲突旧值仍存在")

    def test_decision_with_partial_conflict_coverage_writes_nothing(self) -> None:
        def mutate(payload: dict) -> None:
            payload["decisions"].pop()
        self._assert_rejected_decision_writes_nothing(mutate, "未覆盖全部 conflict")

    def test_successful_decision_updates_document_version_change_and_record(self) -> None:
        """M389 / M391a / M391b / M391c：adapter 常量 ID、基线哈希、确定性排序与空 old/new 批量签字。"""
        req_root, payload, decision_path = self._decision_fixture()
        payload["decisions"].reverse()
        decision_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result, output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
            "--decision-file", str(decision_path),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(output["status"], "ok")
        requirement = (req_root / "requirement.md").read_text(encoding="utf-8")
        self.assertIn("version: 1.2.4", requirement)
        self.assertIn("decision-1", requirement)
        self.assertIn(f"{BUG_ID} 缺陷回推", requirement)
        record = records.read_record(req_root)
        self.assertEqual(record["backflow_status"], "applied")
        self.assertEqual(records.validate_record(record, requirement_root=req_root), [])
        self.assertEqual(
            [item["id"] for item in record["decisions"]],
            ["decision-1", "decision-2"],
        )
        self.assertTrue(all(item["status"] == "resolved" for item in record["conflicts"]))
        document = record["documents"][0]
        self.assertEqual(document["path"], REQUIREMENT_REL)
        self.assertEqual(document["action"], "update")
        self.assertEqual(document["version"], {"supported": True, "before": "1.2.3", "after": "1.2.4"})
        self.assertEqual(document["change_ref"], "decision-1")
        self.assertEqual(
            document["after_sha256"], hashlib.sha256((req_root / "requirement.md").read_bytes()).hexdigest(),
        )
        self.assertEqual(
            [event["event"] for event in record["history"]],
            ["bootstrap", "analysis", "decision_applied", "validated"],
        )
        self.assertTrue(all(item["returncode"] == 0 for item in output["validators"]))

    def test_preview_and_show_preserve_worktree_and_index(self) -> None:
        report = Path(self.temp.name) / "report.md"
        report.write_text("# 报告\n\n**根因**：规则分支错误\n", encoding="utf-8")
        unit = "BUG-20261202-01"
        args = ("run", "--unit", unit, "--requirement", RELATED,
                "--report", str(report), "--stage", "test", "--auto-stage")
        before = file_state(self.root), git(self.root, "ls-files", "--stage")
        result, preview = self._run_bug(*args, "--dry-run")
        self.assertEqual(result.returncode, 0, preview)
        self.assertEqual((file_state(self.root), git(self.root, "ls-files", "--stage")), before)
        req = self.root / preview["requirement_root"]
        self.assertFalse(req.exists())
        result, created = self._run_bug(*args)
        self.assertEqual(result.returncode, 0, created)
        self.assertEqual(created["requirement_root"], preview["requirement_root"])
        before = file_state(self.root), git(self.root, "ls-files", "--stage")
        self._run_bug("run", "--unit", unit, "--from", "staged", "--dry-run")
        self.assertEqual((file_state(self.root), git(self.root, "ls-files", "--stage")), before)
        record = records.read_record(req)
        (req / record["report"]["path"]).write_text("报告补充内容\n", encoding="utf-8")
        before = file_state(self.root), git(self.root, "ls-files", "--stage")
        result, shown = self._run_bug("show", unit)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(shown["record"], record)
        self.assertIn("report.sha256", str(shown["findings"]))
        self.assertEqual((file_state(self.root), git(self.root, "ls-files", "--stage")), before)

    def test_locked_index_rolls_back_and_same_decision_can_retry(self) -> None:
        req, payload, path = self._decision_fixture()
        args = ("run", "--unit", BUG_ID, "--from", "staged", "--auto-stage",
                "--decision-file", str(path), "--pr", "42")
        before = file_state(self.root), git(self.root, "ls-files", "--stage")
        lock = self.root / ".git/index.lock"
        lock.touch()
        try:
            result, output = self._run_bug(*args)
            self.assertNotEqual(result.returncode, 0, output)
            self.assertIn("index.lock", str(output))
        finally:
            lock.unlink()
        self.assertEqual((file_state(self.root), git(self.root, "ls-files", "--stage")), before)
        result, output = self._run_bug(*args)
        self.assertEqual(result.returncode, 0, output)
        record = records.read_record(req)
        self.assertEqual(record["documents"][0]["version"]["after"], "1.2.4")
        self.assertEqual(record["decisions"], payload["decisions"])
        self.assertEqual(record["links"]["pull_requests"], ["42"])
        self.assertFalse(git(self.root, "diff", "--name-only"))

    def test_applied_replay_rejects_wrong_identity_source_or_signature(self) -> None:
        req, payload, path = self._decision_fixture()
        args = ("run", "--unit", BUG_ID, "--from", "staged", "--auto-stage",
                "--decision-file", str(path))
        result, output = self._run_bug(*args)
        self.assertEqual(result.returncode, 0, output)
        before = file_state(self.root)
        signed = payload["decisions"]
        for patch in ({"bug": "other"}, {"source_sha256": "0" * 64},
                      {"decisions": [{**signed[0], "by": "other"}, *signed[1:]]},
                      {"decisions": signed[:1]}):
            path.write_text(json.dumps({**payload, **patch}), encoding="utf-8")
            result, output = self._run_bug(*args)
            self.assertNotEqual(result.returncode, 0, output)
            self.assertEqual(file_state(self.root), before)

    def test_reopened_candidate_requires_new_decision_id(self) -> None:
        req, payload, path = self._decision_fixture()
        run = ("run", "--unit", BUG_ID, "--from", "staged")
        args = (*run, "--decision-file", str(path), "--auto-stage")
        result, output = self._run_bug(*args)
        self.assertEqual(result.returncode, 0, output)
        self._write("src/service.py", 'VALUE_0 = "another-candidate"\n')
        self._stage_full_oids("src/service.py")
        result, output = self._run_bug(*run)
        self.assertEqual(result.returncode, 2, output)
        pending = records.read_record(req)
        conflict = next(c for c in pending["conflicts"] if c["status"] == "open")
        old = next(d for d in payload["decisions"] if d["conflict_id"] == conflict["id"])
        decision = {**old, "by": "second-reviewer", "conclusion": "新候选已确认",
                    "old_sha256": hashlib.sha256((self.root / old["path"]).read_bytes()).hexdigest()}
        next_payload = {"bug": BUG_ID, "source_sha256": pending["source"]["sha256"],
                        "decisions": [decision]}
        path.write_text(json.dumps(next_payload), encoding="utf-8")
        before = file_state(self.root)
        result, output = self._run_bug(*args)
        self.assertNotEqual(result.returncode, 0, output)
        self.assertEqual(file_state(self.root), before)
        decision["id"] = "decision-next"
        path.write_text(json.dumps(next_payload), encoding="utf-8")
        result, output = self._run_bug(*args)
        self.assertEqual(result.returncode, 0, output)
        self.assertEqual(records.read_record(req)["decisions"], [*payload["decisions"], decision])

    def test_successful_decision_is_idempotent(self) -> None:
        req_root, _payload, decision_path = self._decision_fixture()
        args = (
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
            "--decision-file", str(decision_path),
        )
        first, _first_output = self._run_bug(*args)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        record = records.read_record(req_root)
        git(self.root, "add", "--", *sorted(backflow.artifact_paths(self.root, req_root, record)))
        before = file_state(self.root)
        second, second_output = self._run_bug(*args)
        self.assertEqual(file_state(self.root), before, "rerun changed document or record")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertTrue(second_output.get("unchanged") is True)
        record = records.read_record(req_root)
        self.assertEqual(record["documents"][0]["version"]["after"], "1.2.4")
        self.assertEqual(len(record["history"]), 4)
        self.assertEqual(len(record["decisions"]), 2)


    def test_required_staged_excludes_unchanged_confirmed_and_existing_stub(self) -> None:
        req_root = self._prepare_bug()
        prd = self._write("product/facts/demo-facts.md", "# Demo\n")
        digest = hashlib.sha256(prd.read_bytes()).hexdigest()
        record = records.read_record(req_root)
        record["documents"] = [{
            "path": "product/facts/demo-facts.md", "action": "confirmed",
            "version": {"supported": False, "before": None, "after": None},
            "change_ref": None, "before_sha256": digest, "after_sha256": digest,
        }]
        records.refresh_hashes(record)
        records.write_record(req_root, record)
        self._write(".atlas/spec/conventions/testid.md", "# existing stub\n")
        self.assertEqual(
            backflow.required_staged_paths(self.root, req_root, record), {RECORD_REL})
        self.assertNotIn(".atlas/spec/conventions/testid.md",
                         backflow.artifact_paths(self.root, req_root, record))

    def test_decision_path_mismatch_writes_nothing(self) -> None:
        self._assert_rejected_decision_writes_nothing(
            lambda payload: payload["decisions"][0].update(path="product/facts/other.md"),
            "path 与 conflict.path 不一致",
        )

    def test_executable_change_with_identifier_conflict_has_generic_pending(self) -> None:
        """M394：decision baseline 不含 decision_paths；代码变化后旧决策零写入；无 frontmatter 自动变更记录。"""
        prd_rel = "product/facts/demo-facts.md"
        self._write(prd_rel, "# Demo\n\nE_OLD\n")
        self._prepare_bug(code='E_OLD = "old"\nreturn 1\n')
        self._write(prd_rel, "# Demo\n\nE_OLD\n\n人工备注\n")
        self._write("src/service.py", 'return 2\n')
        self._stage_full_oids("src/service.py", prd_rel)
        result, payload = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        req_root = self.root / "product" / "requirements" / BUG_ID
        record = records.read_record(req_root)
        prd_conflict = next(item for item in record["conflicts"] if item["old"] == "E_OLD")
        adapter_conflict = next(item for item in record["conflicts"]
                                if "adapter" in item["reason"])
        self.assertEqual(prd_conflict["path"], prd_rel)
        self.assertEqual(adapter_conflict["old"], "")
        self.assertEqual(adapter_conflict["new"], "")
        prd_sha = hashlib.sha256((self.root / prd_rel).read_bytes()).hexdigest()
        req_sha = hashlib.sha256((self.root / REQUIREMENT_REL).read_bytes()).hexdigest()
        decisions = [{
            "id": "decision-2", "conflict_id": adapter_conflict["id"],
            "path": REQUIREMENT_REL, "old_sha256": req_sha,
            "old": "", "new": "",
            "by": "reviewer", "at": FIXED_AT, "conclusion": "行为语义已人工确认",
        }, {
            "id": "decision-1", "conflict_id": prd_conflict["id"],
            "path": prd_rel, "old_sha256": prd_sha,
            "old": "E_OLD", "new": "已确认移除",
            "by": "reviewer", "at": FIXED_AT, "conclusion": "文档与实现一致",
        }]
        good_payload = {
            "bug": BUG_ID, "source_sha256": record["source"]["sha256"],
            "decisions": decisions,
        }
        good_path = Path(self.temp.name) / "good-decisions.json"
        good_path.write_text(json.dumps(good_payload, ensure_ascii=False), encoding="utf-8")

        self._write("src/service.py", "return 3\n")
        self._stage_full_oids("src/service.py", prd_rel)
        stale, stale_output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "修复",
            "--decision-file", str(good_path))
        self.assertNotEqual(stale.returncode, 0, stale.stdout + stale.stderr)
        self.assertEqual(stale_output["cause"], "bug_backflow_pending")
        self.assertIn("source_sha256", stale_output["message"])
        self.assertEqual(records.read_record(req_root)["backflow_status"], "needs_decision")

        self._write("src/service.py", 'return 2\n')
        self._stage_full_oids("src/service.py", prd_rel)
        bad_payload = json.loads(json.dumps(good_payload))
        for item in bad_payload["decisions"]:
            if item["conflict_id"] == prd_conflict["id"]:
                item["old"] = ""
        bad_path = Path(self.temp.name) / "bad-decisions.json"
        bad_path.write_text(json.dumps(bad_payload, ensure_ascii=False), encoding="utf-8")
        rejected, rejected_output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "修复",
            "--decision-file", str(bad_path))
        self.assertNotEqual(rejected.returncode, 0, rejected.stdout + rejected.stderr)
        self.assertEqual(rejected_output["cause"], "bug_backflow_pending")
        self.assertIn("决策 old 必须为非空", rejected_output["message"])

        applied, output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "修复",
            "--decision-file", str(good_path))
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertEqual(output["status"], "ok")
        record = records.read_record(req_root)
        self.assertEqual(record["backflow_status"], "applied")
        self.assertEqual([item["id"] for item in record["decisions"]],
                         ["decision-1", "decision-2"])
        self.assertEqual([item["path"] for item in record["decisions"]],
                         [prd_rel, REQUIREMENT_REL])
        prd_text = (self.root / prd_rel).read_text(encoding="utf-8")
        req_text = (self.root / REQUIREMENT_REL).read_text(encoding="utf-8")
        self.assertIn("## 变更记录", prd_text)
        self.assertIn("decision-1", prd_text)
        self.assertIn("## 变更记录", req_text)
        self.assertIn("decision-2", req_text)
        git(self.root, "add", "--", RECORD_REL, prd_rel, REQUIREMENT_REL)
        checked = backflow.validate_backflow(
            self.root, {"requirement_root": f"product/requirements/{BUG_ID}"})
        self.assertEqual(checked["findings"], [])

    def test_link_after_applied_is_idempotent(self) -> None:
        req_root, _payload, _decision_path = self._decision_fixture()
        first, _ = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "修复",
            "--decision-file", str(_decision_path), "--commit", "abc123",
        )
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        before = file_state(self.root)
        second, output = self._run_bug("link", BUG_ID, "--commit", "abc123")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertTrue(output["unchanged"])
        self.assertEqual(file_state(self.root), before)
        self.assertEqual(records.read_record(req_root)["links"]["commits"], ["abc123"])

    def test_report_tamper_is_detected(self) -> None:
        req_root = self._prepare_bug()
        self._write(REPORT_REL, (self.root / REPORT_REL).read_text(encoding="utf-8") + "篡改\n")
        record = records.read_record(req_root)
        findings = records.validate_record(record, requirement_root=req_root, root=self.root)
        self.assertTrue(any("report.sha256" in item for item in findings))

    def test_applied_requires_implementation_files(self) -> None:
        req_root, _payload, decision_path = self._decision_fixture()
        result, _ = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "修复",
            "--decision-file", str(decision_path),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        record = records.read_record(req_root)
        record["source"]["implementation_files"] = []
        records.refresh_hashes(record)
        findings = records.validate_record(record, requirement_root=req_root, root=self.root)
        self.assertTrue(any("至少有一个实现文件" in item for item in findings))

    def test_corrupt_array_items_return_findings(self) -> None:
        req_root = self._prepare_bug()
        record = records.read_record(req_root)
        record["documents"] = ["not-an-object"]
        records.refresh_hashes(record)
        findings = records.validate_record(record, requirement_root=req_root, root=self.root)
        self.assertTrue(any("documents[0] 必须为 object" in item for item in findings))

    def test_document_path_whitelist_rejects_implementation(self) -> None:
        req_root = self._prepare_bug()
        record = records.read_record(req_root)
        record["documents"] = [{
            "path": "src/service.py", "action": "confirmed",
            "version": {"supported": False, "before": None, "after": None},
            "change_ref": None, "before_sha256": "a" * 64, "after_sha256": "a" * 64,
        }]
        records.refresh_hashes(record)
        findings = records.validate_record(record, requirement_root=req_root, root=self.root)
        self.assertTrue(any("不在合法资产/spec 面" in item for item in findings))

    def test_spec_impact_is_classified_for_structure_validation(self) -> None:
        self._prepare_bug(code='E_SPEC = "old"\n')
        self._write(".atlas/spec/structure/domains/demo.md",
                    "---\npaths:\n  - src/service.py\n---\n\nE_SPEC\n")
        git(self.root, "add", ".atlas/spec/structure/domains/demo.md")
        git(self.root, "commit", "-qm", "spec baseline")
        self._write("src/service.py", "return 1\n")
        self._stage_full_oids("src/service.py")
        req_root = self.root / "product" / "requirements" / BUG_ID
        source = backflow.source_snapshot(self.root, "staged", None, self._artifact_paths(req_root))
        impacts, _conflicts = backflow.analyze_impact(self.root, req_root, source, self._artifact_paths(req_root))
        self.assertTrue(any(item["kind"] == "spec" for item in impacts))
        git(self.root, "checkout", "HEAD", "--", "src/service.py")
        self._write("src/comment.py", "# comment only\n")
        git(self.root, "add", "src/comment.py")
        source2 = backflow.source_snapshot(
            self.root, "staged", None, self._artifact_paths(req_root),
            exclude_prefixes=backflow.fingerprint_excludes(self.root, req_root))
        _impacts2, conflicts2 = backflow.analyze_impact(
            self.root, req_root, source2, self._artifact_paths(req_root))
        self.assertTrue(any(item["old"] == "" and item["new"] == "" and "未命中" in item["reason"]
                            for item in conflicts2))

    def test_repeated_needs_decision_is_byte_idempotent(self) -> None:
        self._prepare_bug()
        self._write("src/service.py", "def calculate():\n    return 2\n")
        self._stage_full_oids("src/service.py")
        first, _ = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(first.returncode, 2, first.stdout + first.stderr)
        self._write(".atlas/tasks/bug-login/attempts.jsonl", '{"attempt": 1}\n')
        git(self.root, "add", ".atlas/tasks/bug-login/attempts.jsonl")
        before = file_state(self.root)
        second, output = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertTrue(output["unchanged"])
        self.assertEqual(file_state(self.root), before)

    def test_run_bootstraps_defect_under_bugs(self) -> None:
        """批 3：CLI 以限定 unit 创建缺陷，落 bugs/。"""
        report = self.root / "defect-report.md"
        report.write_text("现象\n", encoding="utf-8")
        result, payload = self._run_bug(
            "run", "--unit", "baseline/bugs/BUG-20261202-04",
            "--requirement", RELATED, "--report", str(report), "--stage", "prod")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "created")
        self.assertEqual(
            payload["requirement_root"],
            "product/requirements/baseline/bugs/BUG-20261202-04")

    def test_run_bootstraps_change_under_changes(self) -> None:
        """批 2：CLI 以限定 unit 创建需求变更，落 changes/。"""
        report = self.root / "change-report.md"
        report.write_text("变更原因\n", encoding="utf-8")
        result, payload = self._run_bug(
            "run", "--unit", "baseline/changes/CHG-20261202-03",
            "--requirement", RELATED, "--report", str(report),
            "--stage", "prod", "--kind", "需求变更")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "created")
        self.assertEqual(
            payload["requirement_root"],
            "product/requirements/baseline/changes/CHG-20261202-03")
        self.assertTrue((self.root / payload["requirement_root"] / "record.json").is_file())

    def test_existing_root_rejects_requirement_mismatch(self) -> None:
        self._prepare_bug()
        result, output = self._run_bug(
            "run", "--unit", BUG_ID, "--requirement", "other#R-01")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(output["cause"], "bug_backflow_invalid")
        self.assertIn("关联需求不一致", output["message"])


    def test_task_id_inherits_requirement_root(self) -> None:
        self._prepare_bug()
        self._write(".atlas/tasks/T-INHERIT/task.json", json.dumps({
            "id": "T-INHERIT", "title": "inherit", "status": "todo", "depends_on": [],
            "affected_domains": [], "acs": [], "created_at": "2026-01-01",
            "requirement_root": f"product/requirements/{BUG_ID}",
        }, ensure_ascii=False))
        self._write("src/service.py", "def calculate():\n    return 2\n")
        self._stage_full_oids("src/service.py")
        result, payload = self._run_bug("run", "--unit", "T-INHERIT", "--from", "staged")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(payload["status"], "conflict")
        self.assertEqual(payload["bug"], "T-INHERIT")


    def test_reanalysis_preserves_resolved_conflicts_and_decisions(self) -> None:
        """M393：同源元数据重跑不降级；实现变化仍重开。"""
        req_root, _payload, decision_path = self._decision_fixture()
        first, _ = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "修复",
            "--decision-file", str(decision_path),
        )
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        applied = records.read_record(req_root)
        git(self.root, "add", "--", *sorted(backflow.artifact_paths(self.root, req_root, applied)))
        meta, meta_output = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "元数据刷新")
        self.assertEqual(meta.returncode, 0, meta.stdout + meta.stderr)
        meta_record = records.read_record(req_root)
        self.assertEqual(meta_record["backflow_status"], "applied")
        self.assertEqual(meta_record["root_cause"], "元数据刷新")
        self.assertTrue(all(item["status"] == "resolved" for item in meta_record["conflicts"]))
        old_decision_ids = [item["id"] for item in meta_record["decisions"]]
        self._write("src/service.py", "return 3\n")
        self._stage_full_oids("src/service.py")
        second, output = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(second.returncode, 2, second.stdout + second.stderr)
        record = records.read_record(req_root)
        self.assertEqual(record["backflow_status"], "needs_decision")
        self.assertTrue(any(item["status"] == "open" for item in record["conflicts"]))
        self.assertEqual([item["id"] for item in record["decisions"]], old_decision_ids)
        self.assertEqual(records.validate_record(record, requirement_root=req_root, root=self.root), [])


    def test_quoted_non_ascii_path_still_requires_executable_decision(self) -> None:
        self._prepare_bug()
        self._write("src/实现.py", "def calculate():\n    return 1\n")
        git(self.root, "add", "src/实现.py")
        git(self.root, "commit", "-qm", "quoted path baseline")
        self._write("src/实现.py", "def calculate():\n    return 2\n")
        self._stage_full_oids("src/实现.py")
        result, payload = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        record = records.read_record(self.root / "product" / "requirements" / BUG_ID)
        self.assertTrue(any("adapter" in item["reason"] for item in record["conflicts"]))
        self.assertFalse(any(item["action"] == "confirmed" for item in record["impact"]))

    def test_existing_standalone_defect_is_rejected(self) -> None:
        req_root = self._prepare_bug()
        requirement = req_root / "requirement.md"
        requirement.write_text(requirement.read_text(encoding="utf-8").replace(
            f"**关联需求**：{RELATED}\n", ""), encoding="utf-8")
        record = records.read_record(req_root)
        findings = records.validate_record(record, requirement_root=req_root, root=self.root)
        self.assertTrue(any("未关联既有需求" in item for item in findings), findings)
        result, output = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(output["cause"], "bug_backflow_invalid")
        self.assertIn("未关联既有需求", output["message"])


if __name__ == "__main__":
    unittest.main()
