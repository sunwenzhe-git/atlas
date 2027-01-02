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

from _platform import is_posix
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

    # ── RFC-20261229-01 子案 C：旧 open 冲突清账（issue #153 第 2 处）──

    def _stale_conflict_fixture(self) -> tuple[Path, dict, dict, dict]:
        """两标识符冲突 + adapter；撤出 E_TIMEOUT 的触发改动（代码恢复引用）。"""
        req_root, _payload, decision_path = self._decision_fixture(("E_LOGIN", "E_TIMEOUT"))
        record = records.read_record(req_root)
        stale = next(c for c in record["conflicts"] if c["old"] == "E_TIMEOUT")
        kept = next(c for c in record["conflicts"] if c["old"] == "E_LOGIN")
        adapter = next(c for c in record["conflicts"] if "adapter" in c["reason"])
        self._write("src/service.py", 'VALUE_0 = "changed-0"\nVALUE_1 = "E_TIMEOUT"\n')
        self._stage_full_oids("src/service.py")
        return req_root, decision_path, record, {"stale": stale, "kept": kept, "adapter": adapter}

    def _decisions_for(self, req_root: Path, record: dict, *conflicts: dict) -> dict:
        requirement_bytes = (req_root / "requirement.md").read_bytes()
        decisions = []
        for index, conflict in enumerate(conflicts, 1):
            no_text = not conflict["old"] and not conflict["new"]
            decisions.append({
                "id": f"decision-{index}", "conflict_id": conflict["id"], "path": REQUIREMENT_REL,
                "old_sha256": hashlib.sha256(requirement_bytes).hexdigest(),
                "old": "" if no_text else conflict["old"],
                "new": "" if no_text else "已确认移除",
                "by": "reviewer", "at": FIXED_AT, "conclusion": "行为语义已人工确认",
            })
        return {"bug": BUG_ID, "source_sha256": record["source"]["sha256"], "decisions": decisions}

    def test_stale_open_conflict_becomes_obsolete_on_analysis_rerun(self) -> None:
        """M426（RFC-20261229-01 子案 C 事务层）：注入 = 恢复 `_apply_transaction` 全量刷
        `resolved` ⇒ 本用例红（obsolete 条目被刷成 resolved 缺 decision，事务回滚）。"""
        req_root, decision_path, _record, ids = self._stale_conflict_fixture()
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        by_id = {c["id"]: c["status"] for c in records.read_record(req_root)["conflicts"]}
        self.assertEqual(by_id[ids["stale"]["id"]], "obsolete", by_id)
        self.assertEqual(by_id[ids["kept"]["id"]], "open", by_id)
        self.assertEqual(by_id[ids["adapter"]["id"]], "open", by_id)
        self.assertNotIn(ids["stale"]["id"], {c["id"] for c in out["conflicts"]})
        record = records.read_record(req_root)
        decision_path.write_text(json.dumps(
            self._decisions_for(req_root, record, ids["kept"], ids["adapter"]), ensure_ascii=False),
            encoding="utf-8")
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
                                    "--decision-file", str(decision_path), "--auto-stage")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(out["backflow_status"], "applied")
        by_id = {c["id"]: c["status"] for c in records.read_record(req_root)["conflicts"]}
        self.assertEqual(by_id[ids["stale"]["id"]], "obsolete", by_id)
        self.assertEqual(by_id[ids["kept"]["id"]], "resolved", by_id)
        self.assertEqual(by_id[ids["adapter"]["id"]], "resolved", by_id)
        check = backflow.validate_backflow(self.root, {"requirement_root": f"product/requirements/{BUG_ID}"})
        self.assertEqual(check["findings"], [], check)

    def test_withdrawing_all_triggers_persists_obsolete_on_empty_staging(self) -> None:
        """回归钉（C 落刀后的真实形态变体，非 Red First）：触发改动全部撤出、暂存面清空 ⇒
        旧 open 转 obsolete 并随 needs_decision 落盘；暂存面为空自身产一条新的 open
        （改动未命中 spec paths）——「零 open ∧ 无可确认文档」按 `analyze_impact` 结构不可达。"""
        req_root, _payload, _decision_path = self._decision_fixture(("E_LOGIN",))
        before = records.read_record(req_root)
        self.assertEqual(before["backflow_status"], "needs_decision")
        git(self.root, "restore", "--staged", "src/service.py")
        git(self.root, "checkout", "--", "src/service.py")
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        after = records.read_record(req_root)
        self.assertEqual(after["backflow_status"], "needs_decision")
        by_id = {c["id"]: c for c in after["conflicts"]}
        for conflict in before["conflicts"]:
            self.assertEqual(by_id[conflict["id"]]["status"], "obsolete", conflict["id"])
        still_open = [c for c in after["conflicts"] if c["status"] == "open"]
        self.assertEqual(len(still_open), 1, after["conflicts"])
        self.assertIn("未命中 spec paths", still_open[0]["reason"])
        self.assertEqual({c["id"] for c in out["conflicts"]}, {still_open[0]["id"]})

    def test_uncovered_conflict_error_points_to_analysis_rerun(self) -> None:
        req_root, decision_path, _record, ids = self._stale_conflict_fixture()
        self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        record = records.read_record(req_root)
        decision_path.write_text(json.dumps(
            self._decisions_for(req_root, record, ids["kept"]), ensure_ascii=False), encoding="utf-8")
        before = file_state(self.root)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
                                    "--decision-file", str(decision_path))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(ids["adapter"]["id"], out["message"])
        self.assertNotIn(ids["stale"]["id"], out["message"])
        self.assertIn("先不带 --decision-file", out["message"])
        self.assertEqual(file_state(self.root), before, "rejected decision changed repository files")

    def test_decision_run_with_stale_baseline_writes_nothing_and_keeps_open(self) -> None:
        """带决策文件的跑不转 obsolete、不落盘：撤出触发文件后直接用旧基线的决策文件 ⇒ 零写入，盘上旧 open 原样。"""
        req_root, decision_path, record, ids = self._stale_conflict_fixture()
        decision_path.write_text(json.dumps(
            self._decisions_for(req_root, record, ids["kept"], ids["adapter"]), ensure_ascii=False),
            encoding="utf-8")
        before = file_state(self.root)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
                                    "--decision-file", str(decision_path))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(out["cause"], "bug_backflow_pending")
        self.assertEqual(file_state(self.root), before, "rejected decision changed repository files")
        by_id = {c["id"]: c["status"] for c in records.read_record(req_root)["conflicts"]}
        self.assertEqual(by_id[ids["stale"]["id"]], "open", by_id)

    def test_reappearing_conflict_returns_to_open(self) -> None:
        req_root, _decision_path, _record, ids = self._stale_conflict_fixture()
        self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        by_id = {c["id"]: c["status"] for c in records.read_record(req_root)["conflicts"]}
        self.assertEqual(by_id[ids["stale"]["id"]], "obsolete", by_id)
        self._write("src/service.py", 'VALUE_0 = "changed-0"\nVALUE_1 = "changed-1"\n')
        self._stage_full_oids("src/service.py")
        self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        by_id = {c["id"]: c["status"] for c in records.read_record(req_root)["conflicts"]}
        self.assertEqual(by_id[ids["stale"]["id"]], "open", by_id)

    def test_merge_conflicts_marks_obsolete_only_on_analysis_run(self) -> None:
        """M427（RFC-20261229-01 子案 C 合并层）：注入 = 合并层去掉 `allow_obsolete`
        守卫（带决策文件也转 obsolete）⇒ 本用例红（签字目标文档被排除出分析快照时真冲突被误清）。"""
        previous = [
            {"id": "conflict-a", "status": "open", "old": "A"},
            {"id": "conflict-b", "status": "open", "old": "B"},
            {"id": "conflict-c", "status": "resolved", "old": "C"},
        ]
        current = [{"id": "conflict-a", "status": "open", "old": "A"}]
        analysis = backflow.merge_conflicts(previous, current, same=False, allow_obsolete=True)
        self.assertEqual({c["id"]: c["status"] for c in analysis},
                         {"conflict-a": "open", "conflict-b": "obsolete", "conflict-c": "resolved"})
        decision = backflow.merge_conflicts(previous, current, same=False, allow_obsolete=False)
        self.assertEqual({c["id"]: c["status"] for c in decision},
                         {"conflict-a": "open", "conflict-b": "open", "conflict-c": "resolved"})
        self.assertEqual(backflow.merge_conflicts([], [], same=True, allow_obsolete=True), [])

    def test_decision_run_never_waives_opens_raised_by_signing_target_document(self) -> None:
        """M431（RFC-20261229-01 子案 C 的决策守卫；独立审查留出案 C(c)）：签字目标文档自身在
        暂存 diff 里、引发多条 open，决策只覆盖其中一条且 `path` 指向该文档 ⇒ 直接带决策文件
        重跑必须拒绝：其余 open 保持 open（不转 obsolete）、不落 applied、文件零改动。
        注入 = CLI 接线改成恒转 obsolete（`allow_obsolete=True`）⇒ 本用例红（落到 applied）。"""
        doc = "product/facts/auth-facts.md"
        self._write(doc, "# auth-facts\n\n| AC ID | 断言 |\n|---|---|\n| AC-AUTH-001 | x |\n\n"
                          "引用 E_DUP1 与 E_DUP2\n# 删除行 E_DUP1\n# 删除行 E_DUP2\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "auth facts")
        req_root = self._prepare_bug(requirement_extra="\n文档引用 E_CONFIRM\n")
        self._write(doc, "# auth-facts\n\n| AC ID | 断言 |\n|---|---|\n| AC-AUTH-001 | x |\n\n引用 E_DUP1 与 E_DUP2\n")
        self._write("src/notes.md", "# E_CONFIRM\n")
        git(self.root, "add", "--", doc, "src/notes.md")
        result, _out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        record = records.read_record(req_root)
        opens = {c["old"]: c for c in record["conflicts"] if c["status"] == "open" and c["path"] == doc}
        self.assertEqual(set(opens), {"E_DUP1", "E_DUP2"}, record["conflicts"])
        decision_path = Path(self.temp.name) / "decisions-cc.json"
        decision_path.write_text(json.dumps({
            "bug": BUG_ID, "source_sha256": record["source"]["sha256"],
            "decisions": [{
                "id": "decision-1", "conflict_id": opens["E_DUP1"]["id"], "path": doc,
                "old_sha256": hashlib.sha256((self.root / doc).read_bytes()).hexdigest(),
                "old": "E_DUP1", "new": "已确认移除", "by": "reviewer", "at": FIXED_AT,
                "conclusion": "行为语义已人工确认"}]}, ensure_ascii=False), encoding="utf-8")
        before = file_state(self.root)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "标识符已移除",
                                    "--decision-file", str(decision_path))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(out["status"], "error", out)
        self.assertIn("决策未覆盖全部 conflict", out["message"])
        self.assertIn("先不带 --decision-file 重跑一次分析", out["message"])
        self.assertEqual(file_state(self.root), before, "rejected decision changed repository files")
        after = records.read_record(req_root)
        self.assertEqual(after["backflow_status"], "needs_decision")
        self.assertEqual({c["id"]: c["status"] for c in after["conflicts"]},
                         {c["id"]: c["status"] for c in record["conflicts"]})
        self.assertNotIn("obsolete", {c["status"] for c in after["conflicts"]})

    def test_withdrawing_document_trigger_marks_obsolete_and_applies(self) -> None:
        """独立审查留出案 C_H1：触发源是 facts 文档 diff 的两条 open，撤出该文档后只剩确认型
        diff ⇒ 重跑落 `applied`，两条旧 open 均 `obsolete`（修复前：rc1「needs_decision 必须至少有
        一个 pending impact」且两条仍 open）。"""
        doc = "product/facts/auth-facts.md"
        self._write(doc, "# auth-facts\n\n| AC ID | 断言 |\n|---|---|\n| AC-AUTH-001 | x |\n\n"
                          "引用 E_DUP1 与 E_DUP2\n# 删除行 E_DUP1\n# 删除行 E_DUP2\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "auth facts")
        req_root = self._prepare_bug(requirement_extra="\n文档引用 E_CONFIRM\n")
        self._write(doc, "# auth-facts\n\n| AC ID | 断言 |\n|---|---|\n| AC-AUTH-001 | x |\n\n引用 E_DUP1 与 E_DUP2\n")
        self._write("src/notes.md", "# E_CONFIRM\n")
        git(self.root, "add", "--", doc, "src/notes.md")
        result, _out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        stale_ids = {c["id"] for c in records.read_record(req_root)["conflicts"] if c["status"] == "open"}
        self.assertEqual(len(stale_ids), 2)
        git(self.root, "restore", "--staged", doc)
        git(self.root, "checkout", "--", doc)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "标识符已移除",
                                    "--auto-stage")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(out["backflow_status"], "applied", out)
        after = records.read_record(req_root)
        self.assertEqual({c["id"] for c in after["conflicts"] if c["status"] == "obsolete"}, stale_ids)
        self.assertFalse(any(c["status"] == "open" for c in after["conflicts"]), after["conflicts"])
        self.assertEqual([item["path"] for item in after["source"]["implementation_files"]], ["src/notes.md"])

    def test_resolved_conflict_survives_same_source_rerun(self) -> None:
        previous = [
            {"id": "conflict-a", "status": "resolved", "old": "A"},
            {"id": "conflict-b", "status": "obsolete", "old": "B"},
        ]
        current = [
            {"id": "conflict-a", "status": "open", "old": "A"},
            {"id": "conflict-b", "status": "open", "old": "B"},
        ]
        merged = backflow.merge_conflicts(previous, current, same=True, allow_obsolete=True)
        self.assertEqual({c["id"]: c["status"] for c in merged},
                         {"conflict-a": "resolved", "conflict-b": "open"})

    # ── RFC-20261229-01 子案 E：`--unit` 口径对齐（issue #155 第 1 处）──

    def _run_cli(self, script: str, *args: str) -> tuple[subprocess.CompletedProcess, dict]:
        result = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / script),
             "--root", str(self.root), "--json", *args],
            capture_output=True, text=True, timeout=120,
        )
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            self.fail(f"{script} did not return JSON: rc={result.returncode}\n{result.stdout}\n{result.stderr}")
        return result, payload

    def _new_node_args(self) -> tuple[str, ...]:
        report = self.root / "work" / "报告.md"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("现象：新建节点\n", encoding="utf-8")
        return ("--requirement", RELATED, "--report", str(report), "--stage", "prod", "--dry-run")

    def test_unit_pointing_at_base_with_requirement_gets_new_node_guidance(self) -> None:
        """`--unit` 传既有 base（类型 = 初始需求）且带新建参数 ⇒ 引导读新节点编号，不是类型错。"""
        result, out = self._run_bug("run", "--unit", "baseline", *self._new_node_args())
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(out["cause"], "bug_backflow_invalid")
        self.assertIn("不是可回推的变更/缺陷节点", out["message"])
        self.assertIn("新节点编号", out["message"])
        self.assertIn("BUG-YYYYMMDD-NN", out["message"])
        self.assertIn("初始需求", out["message"])

    def test_unit_pointing_at_base_without_type_shows_initial_requirement(self) -> None:
        self._write("product/requirements/notype/requirement.md", "# 无类型字段的需求\n\n**状态**：已确认\n")
        result, out = self._run_bug("run", "--unit", "notype", *self._new_node_args())
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("类型 = 初始需求", out["message"])

    def test_base_without_new_node_arguments_keeps_type_error(self) -> None:
        """守恒：不带 `--requirement` 时类型门报错原文不变（不是新建意图）。"""
        result, out = self._run_bug("run", "--unit", "baseline", "--dry-run")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("requirement.md 类型必须为需求变更或缺陷", out["message"])
        self.assertNotIn("新节点编号", out["message"])

    def test_legacy_top_level_change_node_backflows_with_requirement_and_stage(self) -> None:
        """守恒：旧顶层变更节点带 `--requirement` / `--stage` 是合法回推，不受防呆影响。"""
        req_root = self.root / "product" / "requirements" / "legacy-chg"
        (req_root / "work").mkdir(parents=True)
        report = "现象：变更请求\n"
        (req_root / records.REPORT_PATHS["需求变更"]).write_text(report, encoding="utf-8", newline="\n")
        (req_root / "requirement.md").write_text(
            f"# 变更 legacy-chg\n\n**类型**：需求变更\n**关联需求**：{RELATED}\n**状态**：候选\n",
            encoding="utf-8", newline="\n")
        records.write_record(req_root, records.new_record(
            "legacy-chg", RELATED, "prod", hashlib.sha256(report.encode()).hexdigest(),
            records.REPORT_PATHS["需求变更"]))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "legacy change node")
        self._write("src/service.py", "def calculate():\n    return 2\n")
        self._stage_full_oids("src/service.py")
        result, out = self._run_bug(
            "run", "--unit", "legacy-chg", "--requirement", RELATED, "--stage", "integration",
            "--from", "staged", "--dry-run")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(out["status"], "conflict")
        self.assertNotIn("新节点编号", json.dumps(out, ensure_ascii=False))

    def test_kind_prefix_mismatch_hint_is_directional(self) -> None:
        """编号前缀与入口默认 kind 不匹配 ⇒ 提示指向正确入口，两个方向各一句。"""
        args = self._new_node_args()
        result, out = self._run_cli("atlas_change.py", "run", "--unit", "BUG-20260103-01", *args)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("须为 CHG-YYYYMMDD-NN", out["message"])
        self.assertIn("`BUG-` 对应缺陷", out["message"])
        self.assertIn("atlas bug", out["message"])
        result, out = self._run_bug("run", "--unit", "CHG-20260103-01", *args)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("须为 BUG-YYYYMMDD-NN", out["message"])
        self.assertIn("`CHG-` 对应需求变更", out["message"])
        self.assertIn("atlas change", out["message"])

    def test_matching_kind_prefix_previews_new_node(self) -> None:
        """守恒：编号与 kind 匹配时照常 preview。"""
        result, out = self._run_cli("atlas_change.py", "run", "--unit", "CHG-20260103-01", *self._new_node_args())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(out["status"], "preview")
        self.assertTrue(out["would_create"])

    # ── RFC-20261229-01 子案 B：回推快照按卡归属（issue #153 第 1 处）──

    def _write_card(self, unit: str, requirement_root: str | None, paths: list[str] | None,
                    *, archived: bool = False) -> None:
        card = (self.root / ".atlas" / "tasks" / "archive" / "2026-12" / unit) if archived \
            else (self.root / ".atlas" / "tasks" / unit)
        card.mkdir(parents=True, exist_ok=True)
        data = {"id": unit, "title": unit, "status": "completed" if archived else "in_progress",
                "depends_on": []}
        if requirement_root is not None:
            data["requirement_root"] = requirement_root
        if paths is not None:
            data["paths"] = paths
        (card / "task.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _multi_card_fixture(self, *, self_paths: list[str] | None = None,
                            other_paths: tuple[str, ...] = ("server/",),
                            self_card: bool = True, archived_old: bool = False,
                            orphan: bool = False) -> tuple[Path, Path]:
        """本节点缺陷 + 另一卡文件 server/other.py（新路由）；可选无主文件与归档卡。"""
        req_root, _payload, decision_path = self._decision_fixture(("E_LOGIN",))
        self._write("server/other.py", 'ROUTE = "/api/other-thing"\n')
        staged = ["server/other.py"]
        if orphan:
            self._write("lib/orphan.py", 'ROUTE = "/api/orphan"\n')
            staged.append("lib/orphan.py")
        self._stage_full_oids(*staged)
        if self_card:
            self._write_card("T-SELF", f"product/requirements/{BUG_ID}", self_paths)
        self._write_card("T-OTHER", "product/requirements/other-req", list(other_paths))
        if archived_old:
            self._write_card("T-OLD", "product/requirements/old-req", ["lib/"], archived=True)
        return req_root, decision_path

    def _impl_paths(self, req_root: Path) -> list[str]:
        return [item["path"] for item in records.read_record(req_root)["source"]["implementation_files"]]

    def test_backflow_excludes_paths_claimed_by_other_active_cards(self) -> None:
        """M430（RFC-20261229-01 子案 B）：注入 = 摘掉归属过滤 ⇒ 本用例红（另一卡文件
        回到本节点视野，其路由标识符再次生成本节点确认稿的 open 冲突）。无主文件留视野。"""
        req_root, _decision_path = self._multi_card_fixture(self_paths=["src/"], orphan=True)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"])
        news = {c["new"] for c in out["conflicts"]}
        self.assertNotIn("/api/other-thing", news)
        self.assertIn("/api/orphan", news)
        self.assertEqual(self._impl_paths(req_root), ["lib/orphan.py", "src/service.py"])

    def test_backflow_keeps_paths_claimed_only_by_archived_cards(self) -> None:
        req_root, _decision_path = self._multi_card_fixture(
            self_paths=["src/"], archived_old=True, orphan=True)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"])
        self.assertIn("/api/orphan", {c["new"] for c in out["conflicts"]})

    def test_backflow_keeps_overlapping_claimed_paths_in_own_view(self) -> None:
        req_root, _decision_path = self._multi_card_fixture(
            self_paths=["src/"], other_paths=("server/", "src/service.py"))
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"])
        self.assertIn("src/service.py", self._impl_paths(req_root))

    def _assert_full_view(self, **fixture: object) -> None:
        req_root, _decision_path = self._multi_card_fixture(**fixture)  # type: ignore[arg-type]
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(out.get("out_of_scope_staged"), [], out)
        self.assertIn("/api/other-thing", {c["new"] for c in out["conflicts"]})

    def test_backflow_without_own_card_paths_keeps_full_view(self) -> None:
        self._assert_full_view(self_paths=None)

    def test_backflow_with_empty_own_card_paths_keeps_full_view(self) -> None:
        self._assert_full_view(self_paths=[])

    def test_backflow_without_own_card_keeps_full_view(self) -> None:
        self._assert_full_view(self_card=False)

    def test_backflow_filtered_record_passes_validate_and_rerun_is_idempotent(self) -> None:
        req_root, decision_path = self._multi_card_fixture(self_paths=["src/"])
        self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        record = records.read_record(req_root)
        decision_path.write_text(json.dumps(
            self._decisions_for(req_root, record, *record["conflicts"]), ensure_ascii=False),
            encoding="utf-8")
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除",
                                    "--decision-file", str(decision_path), "--auto-stage")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(out["backflow_status"], "applied")
        check = backflow.validate_backflow(self.root, {"requirement_root": f"product/requirements/{BUG_ID}"})
        self.assertEqual(check["findings"], [], check)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(out.get("unchanged"), out)
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"])

    def test_source_equivalent_applies_ownership_filter_to_record_side(self) -> None:
        other = {"path": "server/other.py", "old_oid": "a", "new_oid": "b",
                 "old_mode": "100644", "new_mode": "100644", "obj_type": "blob"}
        own = {"path": "src/service.py", "old_oid": "c", "new_oid": "d",
               "old_mode": "100644", "new_mode": "100644", "obj_type": "blob"}
        record_source = {"mode": "staged", "base": "HEAD", "head": "WORKTREE",
                         "implementation_files": [other, own]}
        snapshot = {"mode": "staged", "base": "HEAD", "head": "WORKTREE",
                    "implementation_files": [own]}
        self.assertFalse(backflow.source_equivalent(record_source, snapshot, ()))
        self.assertTrue(backflow.source_equivalent(record_source, snapshot, (),
                                                  ownership_excluded={"server/other.py"}))
        self.assertFalse(backflow.source_equivalent(record_source, snapshot, (),
                                                   ownership_excluded={"lib/x.py"}))

    def test_backflow_ignores_other_card_symlink_in_staging(self) -> None:
        """其它卡暂存的 symlink 不炸本节点回推：排除集在非 blob 拒绝之前生效。

        夹具首轮分析已置 needs_decision；本轮视野与首轮一致 ⇒ 走 unchanged（rc 0）。
        """
        req_root, _decision_path = self._multi_card_fixture(self_paths=["src/"])
        link = self.root / "server" / "other.py"
        link.unlink()
        link.symlink_to("../baseline.txt")
        git(self.root, "add", "server/other.py")
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertIn(out["status"], ("ok", "conflict"), result.stdout + result.stderr)
        self.assertNotIn("非 blob", result.stdout + result.stderr)
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"])

    # ── 独立审查留出案回填（RFC-20261229-01 §4.5 · B 闭族三案）──

    def test_backflow_other_card_wildcard_claims_every_unowned_path(self) -> None:
        """其它卡 `paths: ["**"]`：无主文件也被它认领 ⇒ 全部出视野（无主路径留视野的安全阀只在
        「没有卡认领」时成立）。"""
        req_root, _decision_path = self._multi_card_fixture(self_paths=["src/"], other_paths=("**",), orphan=True)
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        # 夹具首轮分析只暂存了 src/；全排除后视野与首轮一致 ⇒ 可能走 unchanged 幂等分支（rc 0）
        self.assertIn(result.returncode, (0, 2), result.stdout + result.stderr)
        self.assertEqual(out.get("out_of_scope_staged"), ["lib/orphan.py", "server/other.py"], out)
        self.assertNotIn("/api/other-thing", {c["new"] for c in out.get("conflicts", [])})
        self.assertEqual(self._impl_paths(req_root), ["src/service.py"])

    def test_backflow_multiple_own_cards_union_their_paths(self) -> None:
        """同一节点两张关联卡：`paths` 取并集作本卡视野（lib/ 归 T-SELF-2，留视野）。"""
        req_root, _decision_path = self._multi_card_fixture(self_card=False, orphan=True)
        self._write_card("T-SELF-1", f"product/requirements/{BUG_ID}", ["src/"])
        self._write_card("T-SELF-2", f"product/requirements/{BUG_ID}", ["lib/"])
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"], out)
        self.assertEqual(self._impl_paths(req_root), ["lib/orphan.py", "src/service.py"])

    def test_backflow_archived_node_with_logical_card_root(self) -> None:
        """需求节点本身归档（`archive/2026-12/<node>`）、活跃卡 `requirement_root` 仍写活跃逻辑
        形态 ⇒ 经归档回落与逻辑根归一仍认作本卡，归属过滤照常生效。"""
        req_root, _decision_path = self._multi_card_fixture(self_card=False, orphan=True)
        self._write_card("T-SELF", f"product/requirements/{BUG_ID}", ["src/"])
        arch = self.root / "product" / "requirements" / "archive" / "2026-12"
        arch.mkdir(parents=True)
        # 归档提交只含需求节点：代码文件先退出暂存面，归档后再重新暂存（否则被一并提交 ⇒ 暂存面变空）
        git(self.root, "restore", "--staged", "--", "server/other.py", "lib/orphan.py", "src/service.py")
        shutil.move(str(req_root), str(arch / BUG_ID))
        git(self.root, "add", "product/requirements")
        git(self.root, "commit", "-qm", "archive node")
        git(self.root, "add", "--", "server/other.py", "lib/orphan.py", "src/service.py")
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "错误标识符已移除")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(out.get("out_of_scope_staged"), ["server/other.py"], out)
        self.assertNotIn("/api/other-thing", {c["new"] for c in out["conflicts"]})
        record = records.read_record(arch / BUG_ID)
        self.assertEqual([item["path"] for item in record["source"]["implementation_files"]],
                         ["lib/orphan.py", "src/service.py"])

    def test_weak_removed_tokens_denoised_and_word_boundary_closure(self) -> None:
        """M439（RFC-20261230-02 子案 A / #163）：
        1) removed 弱 token（纯数字/反引号截断/反引号 tag）不产逐字替换冲突，同行正常字段不被误伤；
        2) removed 弱 token 在无可执行 hunk 时按文档聚合为 1 条 no_text，有可执行 hunk 时并入 adapter-proof；
        3) _apply_transaction 对 conflict.old 非空用词边界校验，自由锚（conflict.old==''）保持逐字匹配，
           conflict.new 同步词边界；注入退回 text.count / in text ⇒ 本用例红。"""
        diff_text = (
            "diff --git a/src/service.go b/src/service.go\n"
            "--- a/src/service.go\n"
            "+++ b/src/service.go\n"
            "-CPULimit: \"1\",\n"
            "-Params: `{\"k\":\"v\"}`\n"
            "-Meta: `{k:\"v\"}`\n"
            "-type X struct { F string `json:\"region\"` }\n"
            "-mode: \"strict\" `json:\"mode\"`\n"
            "-E_OLD = \"x\"\n"
        )
        found = backflow._identifiers(diff_text, added=False)
        self.assertNotIn("1", found["field_value"])
        self.assertNotIn("{", found["field_value"])
        self.assertNotIn("{k:", found["field_value"])
        self.assertNotIn("region", found["field_value"])
        self.assertNotIn("json", found["field"])
        # 同行反引号外的正常字段不被误伤
        self.assertIn("strict", found["field_value"])
        self.assertIn("E_OLD", found["error"])

        # 无可执行 hunk 时，removed 弱 token 按目标文档聚合为 1 条 no_text
        prd_rel = "product/facts/weak-facts.md"
        self._write(prd_rel, "# Weak\n\nstrict 与 anotherWeak\n")
        req_root = self._prepare_bug(code="# placeholder\n")
        self._write("src/data.txt", "# mode: \"strict\"\n# alt: \"anotherWeak\"\n")
        git(self.root, "add", "--", "src/data.txt", prd_rel)
        git(self.root, "commit", "-qm", "weak data")
        self._write("src/data.txt", "# removed\n")
        git(self.root, "add", "--", "src/data.txt")
        snap = backflow.source_snapshot(self.root, "staged", None, set())
        _impacts, conflicts = backflow.analyze_impact(self.root, req_root, snap, set())
        weak_conflicts = [c for c in conflicts if c["path"] == prd_rel]
        self.assertEqual(len(weak_conflicts), 1, conflicts)
        self.assertEqual((weak_conflicts[0]["old"], weak_conflicts[0]["new"]), ("", ""))
        self.assertIn("strict", weak_conflicts[0]["reason"])
        self.assertIn("anotherWeak", weak_conflicts[0]["reason"])

        # 独立构造 old="1" 冲突测词边界闭合（文档含 1001、2026-12-29 与独立 token 1）
        # 以及自由锚（conflict.old==""）逐字匹配与 conflict.new 词边界防绕过
        def _prep_rec(conflicts_list: list[dict], impact_list: list[dict]) -> dict:
            rec = records.read_record(req_root)
            rec["root_cause"] = "测试闭合"
            rec["source"] = snap
            rec["decisions"] = []
            rec["documents"] = []
            rec["conflicts"] = conflicts_list
            rec["impact"] = impact_list
            return rec

        doc_rel = "product/facts/boundary-facts.md"
        self._write(doc_rel, "# Boundary\n\n编号 1001 日期 2026-12-29 等级 1\n")
        doc_sha = hashlib.sha256((self.root / doc_rel).read_bytes()).hexdigest()
        record = _prep_rec(
            [{"id": "conflict-one", "path": doc_rel, "old": "1", "new": "",
              "reason": "test", "status": "open"}],
            [{"id": "impact-one", "conflict_id": "conflict-one",
              "kind": "prd", "target": f"{doc_rel}#L3", "evidence": "e",
              "action": "pending"}],
        )
        d_one = [{"id": "dec-one", "conflict_id": "conflict-one", "path": doc_rel,
                  "old_sha256": doc_sha, "old": "1", "new": "2",
                  "by": "reviewer", "at": FIXED_AT, "conclusion": "已更新"}]
        backflow._apply_transaction(self.root, req_root, record, d_one, [], include_structure=False)
        after_text = (self.root / doc_rel).read_text(encoding="utf-8")
        self.assertIn("1001", after_text)
        self.assertIn("2026-12-29", after_text)
        self.assertIn("等级 2", after_text)

        # conflict.new="E_FOO" 不得靠 "E_FOO_BAR" 子串蒙混闭合
        doc2_rel = "product/facts/new-boundary.md"
        self._write(doc2_rel, "# New\n\n占位符\n")
        doc2_sha = hashlib.sha256((self.root / doc2_rel).read_bytes()).hexdigest()
        record2 = _prep_rec(
            [{"id": "conflict-new", "path": doc2_rel, "old": "", "new": "E_FOO",
              "reason": "test", "status": "open"}],
            [{"id": "impact-new", "conflict_id": "conflict-new",
              "kind": "prd", "target": f"{doc2_rel}#L3", "evidence": "e",
              "action": "pending"}],
        )
        d_new = [{"id": "dec-new", "conflict_id": "conflict-new", "path": doc2_rel,
                  "old_sha256": doc2_sha, "old": "占位符", "new": "E_FOO_BAR",
                  "by": "reviewer", "at": FIXED_AT, "conclusion": "bad"}]
        with self.assertRaises(backflow.BackflowError) as ctx:
            backflow._apply_transaction(self.root, req_root, record2, d_new, [], include_structure=False)
        self.assertIn("新值未落入", str(ctx.exception))

        # 自由锚（conflict.old==""）仍支持相邻字母数字逐字匹配
        doc3_rel = "product/facts/free-anchor.md"
        self._write(doc3_rel, "# Free\n\n新增字段foo\n")
        doc3_sha = hashlib.sha256((self.root / doc3_rel).read_bytes()).hexdigest()
        record3 = _prep_rec(
            [{"id": "conflict-free", "path": doc3_rel, "old": "", "new": "E_OK",
              "reason": "test", "status": "open"}],
            [{"id": "impact-free", "conflict_id": "conflict-free",
              "kind": "prd", "target": f"{doc3_rel}#L3", "evidence": "e",
              "action": "pending"}],
        )
        d_free = [{"id": "dec-free", "conflict_id": "conflict-free", "path": doc3_rel,
                   "old_sha256": doc3_sha, "old": "新增字段", "new": "E_OK 新增字段",
                   "by": "reviewer", "at": FIXED_AT, "conclusion": "ok"}]
        backflow._apply_transaction(self.root, req_root, record3, d_free, [], include_structure=False)
        self.assertIn("E_OK 新增字段foo", (self.root / doc3_rel).read_text(encoding="utf-8"))

        # 两次独立 E_OLD 仍拒绝
        doc4_rel = "product/facts/dup-old.md"
        self._write(doc4_rel, "# Dup\n\nE_OLD 和 E_OLD\n")
        doc4_sha = hashlib.sha256((self.root / doc4_rel).read_bytes()).hexdigest()
        record4 = _prep_rec(
            [{"id": "conflict-dup", "path": doc4_rel, "old": "E_OLD",
              "new": "", "reason": "test", "status": "open"}],
            [{"id": "impact-dup", "conflict_id": "conflict-dup",
              "kind": "prd", "target": f"{doc4_rel}#L3", "evidence": "e",
              "action": "pending"}],
        )
        d_dup = [{"id": "dec-dup", "conflict_id": "conflict-dup", "path": doc4_rel,
                  "old_sha256": doc4_sha, "old": "E_OLD", "new": "已删",
                  "by": "reviewer", "at": FIXED_AT, "conclusion": "dup"}]
        with self.assertRaises(backflow.BackflowError) as ctx2:
            backflow._apply_transaction(self.root, req_root, record4, d_dup, [], include_structure=False)
        self.assertIn("不是唯一出现", str(ctx2.exception))

    def test_decision_baseline_stable_when_doc_has_confirmed_and_pending(self) -> None:
        """M440（RFC-20261230-02 子案 B / #164）：暂存文档同时含 confirmed 标识符与 pending
        移除冲突时，纯分析 source_sha256 与带 --decision-file 重跑的 decision_baseline 恒等；
        恢复 analysis_artifacts = existing_artifacts | decision_paths ⇒ 本用例红。"""
        doc_rel = "product/facts/dual-facts.md"
        self._write(doc_rel, "# Dual\n\nE_KEEP E_DROP\n# E_DROP\n")
        self._write("src/notes.md", "# baseline\n")
        git(self.root, "add", "--", doc_rel, "src/notes.md")
        git(self.root, "commit", "-qm", "dual baseline")
        req_root = self._prepare_bug(code="# placeholder\n")
        # 仅非可执行改动（comment）：新增 # E_KEEP（命中文档 ⇒ confirmed）、删除 # E_DROP（⇒ pending）
        # src/notes.md 保留一个非可执行变更，使排除 doc_rel 后 implementation_files 仍非空。
        self._write(doc_rel, "# Dual\n\nE_KEEP E_DROP\n# E_KEEP\n")
        self._write("src/notes.md", "# updated comment\n")
        git(self.root, "add", "--", doc_rel, "src/notes.md")
        result, out = self._run_bug("run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "注释清理")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        record = records.read_record(req_root)
        self.assertTrue(any(i.get("action") == "confirmed" and i["target"].startswith(doc_rel)
                            for i in record["impact"]), record["impact"])
        drop_conflict = next(c for c in record["conflicts"] if c["old"] == "E_DROP" and c["path"] == doc_rel)
        doc_sha = hashlib.sha256((self.root / doc_rel).read_bytes()).hexdigest()
        decision_path = Path(self.temp.name) / "dual-decision.json"
        decision_path.write_text(json.dumps({
            "bug": BUG_ID,
            "source_sha256": record["source"]["sha256"],
            "decisions": [{
                "id": "decision-dual-1", "conflict_id": drop_conflict["id"], "path": doc_rel,
                "old_sha256": doc_sha, "old": "E_DROP", "new": "已确认移除",
                "by": "reviewer", "at": FIXED_AT, "conclusion": "文档与实现一致",
            }],
        }, ensure_ascii=False), encoding="utf-8")
        applied, applied_out = self._run_bug(
            "run", "--unit", BUG_ID, "--from", "staged", "--root-cause", "注释清理",
            "--decision-file", str(decision_path))
        self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
        self.assertEqual(applied_out["backflow_status"], "applied", applied_out)
        # 落盘后的 record["source"] 排除了 doc_rel，与 validate_backflow 一致
        git(self.root, "add", "--", doc_rel, str((req_root / "record.json").relative_to(self.root)))
        task = {"id": BUG_ID, "requirement_root": f"product/requirements/{BUG_ID}"}
        check = backflow.validate_backflow(self.root, task)
        self.assertEqual(check["findings"], [], check)

    def test_other_increment_docs_excluded_and_markdown_api_skipped(self) -> None:
        """M444（RFC-20261231-01 子案 A / #168 + #172②）：
        1) 其它未入 task.paths 的 changes/<OTHER>/work/*.md 被结构性排除（即使本卡 paths 为空），
           不误报「由其它活跃任务卡声明」，且不碰同级顶层目录（守 M388a）；
        2) Markdown 正文改写路径散文 `/p/` -> `/p/<id>` 不产 api 删除伪冲突、不入 executable_files。
        """
        base_dir = self.root / "product" / "requirements" / "demo"
        self._write("product/requirements/demo/requirement.md",
                    "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n")
        self._write("product/requirements/demo/items.md",
                    "| ID | 原文 |\n|---|---|\n| R-01 | 初始 |\n")
        node_a = base_dir / "changes" / "CHG-20261231-01"
        node_b = base_dir / "changes" / "CHG-20261231-02"
        self._write("product/requirements/demo/changes/CHG-20261231-01/requirement.md",
                    "# A\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已确认\n")
        self._write("product/requirements/demo/changes/CHG-20261231-01/items.md", "# items\n")
        self._write("product/requirements/demo/changes/CHG-20261231-02/requirement.md",
                    "# B\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已确认\n")
        self._write("product/requirements/demo/changes/CHG-20261231-02/items.md", "# items\n")
        self._write("docs/guide.md", "# Guide\n\n参见 `/p/` 接口。\n")
        self._write("product/facts/api-facts.md", "# API\n\n路径 `/p/` 与 `/p/`。\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "inc base")

        # 暂存节点 B 的 work 报告 + 文档散文改写 + 同级顶层目录
        self._write("product/requirements/demo/changes/CHG-20261231-02/work/report.md",
                    "| `/secret/` | AC-FAKE-999 |\n")
        self._write("docs/guide.md", "# Guide\n\n参见 `/p/<id>` 接口。\n")
        self._write("product/requirements/bug-login-2/work/notes.md", "# sibling\n")
        git(self.root, "add", "--",
            "product/requirements/demo/changes/CHG-20261231-02/work/report.md",
            "docs/guide.md",
            "product/requirements/bug-login-2/work/notes.md")
        snap, owned_out = backflow.owned_source_snapshot(
            self.root, node_a, "staged", None, set(),
            exclude_prefixes=backflow.fingerprint_excludes(self.root, node_a))
        paths = [item["path"] for item in snap["implementation_files"]]
        self.assertNotIn("product/requirements/demo/changes/CHG-20261231-02/work/report.md", paths)
        self.assertNotIn("product/requirements/demo/changes/CHG-20261231-02/work/report.md", owned_out)
        self.assertIn("product/requirements/bug-login-2/work/notes.md", paths)
        self.assertIn("docs/guide.md", paths)

        impacts, conflicts = backflow.analyze_impact(self.root, node_a, snap, set())
        self.assertFalse(any(c["old"] == "/p/" for c in conflicts), conflicts)
        self.assertFalse(any("无语言 adapter 等价证明" in c["reason"] for c in conflicts), conflicts)
        self.assertFalse(any("AC-FAKE-999" in str(i) for i in impacts), impacts)
        # 代码文件改动仍正常提取 api 与 executable_files
        self._write("src/api.py", 'ROUTE = "/p/old"\n')
        git(self.root, "add", "--", "src/api.py")
        git(self.root, "commit", "-qm", "api py")
        self._write("src/api.py", 'ROUTE = "/p/new"\n')
        git(self.root, "add", "--", "src/api.py")
        snap_py, _ = backflow.owned_source_snapshot(
            self.root, node_a, "staged", None, set(),
            exclude_prefixes=backflow.fingerprint_excludes(self.root, node_a))
        _, conflicts_py = backflow.analyze_impact(self.root, node_a, snap_py, set())
        self.assertTrue(any("无语言 adapter 等价证明" in c["reason"] for c in conflicts_py), conflicts_py)

    def test_lineage_base_docs_excluded_from_backflow_and_review_anchor(self) -> None:
        """M445a（RFC-20261231-01 子案 B / #169 + #172①）：子节点暂存 base/requirement.md
        与 base/items.md 不改变 source.sha256，validate_review_anchor 也不报存量旧记录未审。"""
        base_dir = self.root / "product" / "requirements" / "demo"
        self._write("product/requirements/demo/requirement.md",
                    "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n")
        self._write("product/requirements/demo/items.md",
                    "| ID | 原文 |\n|---|---|\n| R-01 | 初始 |\n")
        node = base_dir / "changes" / "CHG-20261231-03"
        self._write("product/requirements/demo/changes/CHG-20261231-03/requirement.md",
                    "# C\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已确认\n")
        self._write("product/requirements/demo/changes/CHG-20261231-03/items.md", "# items\n")
        self._write("src/app.py", "x = 1\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base chg")
        self._write("src/app.py", "x = 2\n")
        git(self.root, "add", "--", "src/app.py")
        excl = backflow.fingerprint_excludes(self.root, node)
        snap1, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)
        # 暂存 base 稿与 items
        self._write("product/requirements/demo/requirement.md",
                    "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n\n改写说明。\n")
        self._write("product/requirements/demo/items.md",
                    "| ID | 原文 |\n|---|---|\n| R-01 | 初始 |\n| R-02 | 新增 |\n")
        git(self.root, "add", "--",
            "product/requirements/demo/requirement.md",
            "product/requirements/demo/items.md")
        snap2, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)
        self.assertEqual(snap1["sha256"], snap2["sha256"])
        # 存量旧记录 implementation_files 仍含 base/requirement.md 时，validate_review_anchor 不误报
        self._write("product/requirements/demo/changes/CHG-20261231-03/work/变更请求.md", "# req\n")
        legacy_record = records.new_record(
            "CHG-20261231-03", "demo#R-01", "test",
            hashlib.sha256(b"# req\n").hexdigest(),
            report_path="work/变更请求.md", source_mode="staged",
        )
        legacy_record["source"] = {
            "mode": "staged", "base": "HEAD", "head": "INDEX", "sha256": "d" * 64,
            "implementation_files": [
                {"path": "src/app.py", "new_oid": "a" * 40, "old_oid": "0" * 40},
                {"path": "product/requirements/demo/requirement.md", "new_oid": "b" * 40, "old_oid": "0" * 40},
            ],
        }
        records.refresh_hashes(legacy_record)
        (node / "record.json").write_text(json.dumps(legacy_record, ensure_ascii=False), encoding="utf-8")
        review_data = {
            "schema_version": 4,
            "change_backflow": backflow.review_anchor(self.root, node, legacy_record),
            "review_scope": {"sha256": "c" * 64, "files": [{"path": "src/app.py"}]},
        }
        self.assertEqual(backflow.validate_review_anchor(review_data, self.root, node, legacy_record), [])

    def test_decision_error_and_help_mention_from_staged(self) -> None:
        """M448（RFC-20261231-01 子案 E-1 / #173）：决策覆盖报错保留完整连续子串并补
        --from staged 口径；`atlas change run --help` 注明 verify 固定使用 staged。"""
        help_res = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / "atlas_change.py"), "run", "--help"],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("--from", help_res.stdout)
        self.assertIn("staged", help_res.stdout)
        self.assertIn("verify 自动回推固定使用 staged", help_res.stdout)
        req_root, decision_path, record, ids = self._stale_conflict_fixture()
        payload = json.loads(decision_path.read_text(encoding="utf-8"))
        # 仅保留一条 decision，触发未覆盖全部 open conflict 的报错
        keep_id = ids["stale"]["id"]
        payload["decisions"] = [d for d in payload["decisions"] if d["conflict_id"] == keep_id]
        decision_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        with self.assertRaises(backflow.BackflowError) as ctx:
            self._run_bug_inproc_decision_missing(req_root, record, decision_path)
        msg = str(ctx.exception)
        self.assertIn("先不带 --decision-file 重跑一次分析", msg)
        self.assertIn("--from staged", msg)

    def _run_bug_inproc_decision_missing(self, req_root: Path, record: dict, decision_path: Path) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("atlas_bug_mod", PKG_ROOT / "scripts" / "atlas_bug.py")
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod._decision_replacements(self.root, req_root, record, record["source"]["sha256"], decision_path)

    def test_markdown_prose_skips_ac_error_added_and_own_base_work(self) -> None:
        """M452（RFC-20261231-02 子案 C / #177）：
        1) 子节点暂存自身 `<base>/work/notes.md` 被结构性排除（顶层 base 自身不受新分支影响）；
        2) Markdown diff 在 `_identifiers` 跳过 `ac`，且 `analyze_impact` 对全 Markdown 来源的
           `error`/`ac` 不产「代码新增行为标识符」冲突；代码文件新增 `ERR_DEMO_999` 仍阻断。"""
        base_dir = self.root / "product" / "requirements" / "demo"
        self._write("product/requirements/demo/requirement.md",
                    "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n")
        self._write("product/requirements/demo/items.md",
                    "| ID | 原文 |\n|---|---|\n| R-01 | 初始 |\n")
        node = base_dir / "changes" / "CHG-20261231-10"
        self._write("product/requirements/demo/changes/CHG-20261231-10/requirement.md",
                    "# C\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已确认\n")
        self._write("product/requirements/demo/changes/CHG-20261231-10/items.md", "# items\n")
        self._write("docs/notes.md", "# notes\n")
        self._write("src/app.py", "x = 1\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "m452 base")

        # _identifiers 对 Markdown 跳过 ac（保留 error 供 removed/confirmed）
        md_diff = (
            "diff --git a/docs/notes.md b/docs/notes.md\n"
            "+++ b/docs/notes.md\n"
            "+AC-DEMO-999 ERR_DEMO_999\n"
        )
        found = backflow._identifiers(md_diff, added=True)
        self.assertNotIn("AC-DEMO-999", found["ac"])
        self.assertIn("ERR_DEMO_999", found["error"])

        # 子节点暂存自身 <base>/work/notes.md + docs/notes.md + src/app.py
        self._write("product/requirements/demo/work/notes.md", "AC-DEMO-999 ERR_DEMO_999 `/api/demo/list`\n")
        self._write("docs/notes.md", "# notes\n\nAC-DEMO-999 ERR_DEMO_999\n")
        self._write("src/app.py", "x = 2\n")
        git(self.root, "add", "--",
            "product/requirements/demo/work/notes.md", "docs/notes.md", "src/app.py")
        excl = backflow.fingerprint_excludes(self.root, node)
        snap, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)
        paths = [item["path"] for item in snap["implementation_files"]]
        self.assertNotIn("product/requirements/demo/work/notes.md", paths)
        self.assertIn("docs/notes.md", paths)
        _impacts, conflicts = backflow.analyze_impact(self.root, node, snap, set())
        self.assertFalse(any("代码新增行为标识符 AC-DEMO-999" in c["reason"] for c in conflicts), conflicts)
        self.assertFalse(any("代码新增行为标识符 ERR_DEMO_999" in c["reason"] for c in conflicts), conflicts)

        # 顶层 base 自身调 other_increment_doc_excludes 不误排自身 <base>/work/
        self.assertEqual(
            backflow.other_increment_doc_excludes(
                self.root, base_dir, ["product/requirements/demo/work/notes.md"]),
            set(),
        )

        # 代码文件新增 ERR_DEMO_999 仍阻断
        self._write("src/app.py", 'ERR = "ERR_DEMO_999"\n')
        git(self.root, "add", "--", "src/app.py")
        snap_py, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)
        _, conflicts_py = backflow.analyze_impact(self.root, node, snap_py, set())
        self.assertTrue(any("代码新增行为标识符 ERR_DEMO_999" in c["reason"] for c in conflicts_py), conflicts_py)

    def test_other_top_level_base_meta_excluded_from_backflow(self) -> None:
        """M453（RFC-20261231-02 子案 D / #178）：暂存无关顶层 base 的 requirement.md / items.md /
        record.json 与 legacy base/record.json 不改变节点 A 的 source.sha256，已签 resolved 冲突保持；
        顶层 base 自身不误排自身文件；`product/facts/*.md` 与 `bug-login-2/work/notes.md` 仍计入。"""
        base_dir = self.root / "product" / "requirements" / "demo"
        self._write("product/requirements/demo/requirement.md",
                    "# Demo\n\n**类型**：初始需求\n**状态**：已确认\n")
        self._write("product/requirements/demo/items.md",
                    "| ID | 原文 |\n|---|---|\n| R-01 | 初始 |\n")
        node = base_dir / "changes" / "CHG-20261231-11"
        self._write("product/requirements/demo/changes/CHG-20261231-11/requirement.md",
                    "# C\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n**状态**：已确认\n")
        self._write("product/requirements/demo/changes/CHG-20261231-11/items.md", "# items\n")
        self._write("product/requirements/other/requirement.md",
                    "# Other\n\n**类型**：初始需求\n**状态**：已确认\n")
        self._write("product/requirements/other/items.md", "# items\n")
        self._write("product/facts/demo-facts.md", "# Demo facts\n")
        self._write("src/app.py", "x = 1\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "m453 base")

        self._write("src/app.py", "x = 2\n")
        git(self.root, "add", "--", "src/app.py")
        excl = backflow.fingerprint_excludes(self.root, node)
        snap1, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)

        self._write("product/requirements/other/requirement.md",
                    "# Other\n\n**类型**：初始需求\n**状态**：已确认\n\n变更。\n")
        self._write("product/requirements/other/items.md", "# items\n\n| R-01 | x |\n")
        self._write("product/requirements/other/record.json", "{}\n")
        self._write("product/requirements/demo/record.json", "{}\n")
        git(self.root, "add", "--",
            "product/requirements/other/requirement.md",
            "product/requirements/other/items.md",
            "product/requirements/other/record.json",
            "product/requirements/demo/record.json")
        snap2, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)
        self.assertEqual(snap1["sha256"], snap2["sha256"])
        merged = backflow.merge_conflicts(
            [{"id": "c1", "status": "resolved"}], [{"id": "c1", "status": "open"}],
            same=True, allow_obsolete=False,
        )
        self.assertEqual(merged[0]["status"], "resolved")

        # 顶层 base 自身不误排自身权威文件
        self.assertEqual(
            backflow.other_increment_doc_excludes(
                self.root, base_dir, [
                    "product/requirements/demo/requirement.md",
                    "product/requirements/demo/items.md",
                    "product/requirements/demo/record.json",
                ]),
            set(),
        )
        # 守住 product/facts/*.md 与其它顶层 base work/notes.md
        self._write("product/facts/demo-facts.md", "# Demo facts\n\nupdated\n")
        self._write("product/requirements/bug-login-2/work/notes.md", "# sibling\n")
        git(self.root, "add", "--",
            "product/facts/demo-facts.md", "product/requirements/bug-login-2/work/notes.md")
        snap3, _ = backflow.owned_source_snapshot(self.root, node, "staged", None, set(), exclude_prefixes=excl)
        self.assertNotEqual(snap1["sha256"], snap3["sha256"])
        paths3 = [item["path"] for item in snap3["implementation_files"]]
        self.assertIn("product/facts/demo-facts.md", paths3)
        self.assertIn("product/requirements/bug-login-2/work/notes.md", paths3)


class MultiTreeBugBackflowTests(unittest.TestCase):
    """RFC-20270101-02（issue #190）：多树变更回推、派生导航排除、逐树核验与安全边界。"""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="atlas-multi-tree-backflow-")
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "repo").resolve()
        self.root.mkdir()
        git(self.root, "init", "-q")
        git(self.root, "config", "core.autocrlf", "false")
        self._write(self.root, "product/stack-profile.yaml", "origin: adopt\n")
        self._write(
            self.root, "product/requirements/demo/requirement.md",
            "# 演示需求\n\n**类型**：初始需求\n**状态**：已确认\n",
        )
        self._write(
            self.root, "product/requirements/demo/items.md",
            "# 条目\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | demo#R-01 | 行为 | 界面展示确认文案 |\n",
        )
        self._write(self.root, "product/requirements/_index.md", "# 需求索引\n\nold\n")
        self._write(self.root, ".atlas/spec/structure/domains/demo.md",
                    "---\npaths:\n  - web/src/**\n---\n\n# Demo\n\n界面规范。\n")
        self._write(self.root, "product/facts/demo-facts.md",
                    "---\nversion: 1.0.0\ndate: 2027-01-01\n---\n\n# Demo\n\n页面按钮 data-testid=\"demo-ok\"。\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "parent baseline")

        self.web = self.root / "web"
        self.web.mkdir()
        git(self.web, "init", "-q")
        git(self.web, "config", "core.autocrlf", "false")
        self._write(self.web, "src/App.tsx", 'export const App = () => <button data-testid="demo-ok">OK</button>;\n')
        self._write(self.web, "src/App.css", ".ok { color: green; }\n")
        git(self.web, "add", "-A")
        git(self.web, "commit", "-qm", "web baseline")

        self.node_id = "CHG-20270101-01"
        self.node = self.root / "product/requirements/demo/changes" / self.node_id
        self._write(
            self.root, f"product/requirements/demo/changes/{self.node_id}/requirement.md",
            f"# 需求变更 {self.node_id}\n\n**类型**：需求变更\n**关联需求**：demo#R-01\n"
            "**基线需求状态**：已确认\n**状态**：已确认\n",
        )
        self._write(
            self.root, f"product/requirements/demo/changes/{self.node_id}/items.md",
            "# 条目\n\n| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-02 | work/变更请求.md §2 | 关联需求 | 引用 demo#R-01 |\n\n条目总数：1\n",
        )
        report_text = "# 变更请求\n\n**变更原因**：子仓界面与样式调整\n\n## 2. 详情\n按钮改为蓝色。\n"
        self._write(
            self.root, f"product/requirements/demo/changes/{self.node_id}/work/变更请求.md",
            report_text,
        )
        rec = records.new_record(
            self.node_id, "demo#R-01", "test",
            hashlib.sha256(report_text.encode("utf-8")).hexdigest(),
            report_path="work/变更请求.md",
        )
        records.write_record(self.node, rec, root=self.root)

    def _write(self, base: Path, rel: str, text: str) -> Path:
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        return path

    def _run_cli(self, script: str, *args: str) -> tuple[subprocess.CompletedProcess, dict]:
        result = subprocess.run(
            [sys.executable, str(PKG_ROOT / "scripts" / script), "--root", str(self.root), *args],
            capture_output=True, text=True, timeout=60,
        )
        payload = json.loads(result.stdout) if result.stdout.strip().startswith("{") else {}
        return result, payload

    def test_m481_nested_only_staged_and_auto_mode_and_decision_rerun(self) -> None:
        """M481：仅子仓暂存实现 + 父仓仅改派生导航 `_index.md` 与规范 ⇒ 省略 `--from` 自动识别
        `staged`、采集 `web/`、忽略 `_index.md`、`--decision-file` 三处基线一致，无 `--tree` 复跑恢复多树。"""
        self._write(self.root, "product/requirements/_index.md", "# 需求索引\n\nrefreshed\n")
        git(self.root, "add", "--", "product/requirements/_index.md")
        self._write(self.web, "src/App.tsx", 'export const App = () => <button data-testid="demo-ok">Submit</button>;\n')
        self._write(self.web, "src/App.css", ".ok { color: blue; }\n")
        git(self.web, "add", "-A")

        res, payload = self._run_cli(
            "atlas_change.py", "run", "--unit", self.node_id,
            "--tree", ".", "--tree", "./web/", "--json",
        )
        self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
        self.assertEqual(payload["status"], "conflict")
        rec = records.read_record(self.node)
        assert rec is not None
        self.assertEqual(rec["source"]["mode"], "staged")
        self.assertEqual([t["root"] for t in rec["source"]["trees"]], [".", "web"])
        self.assertEqual(
            [f["path"] for f in rec["source"]["implementation_files"]],
            ["web/src/App.css", "web/src/App.tsx"],
        )
        self.assertEqual([f["tree"] for f in rec["source"]["implementation_files"]], ["web", "web"])
        self.assertEqual(records.validate_record(rec, requirement_root=self.node, root=self.root), [])
        self.assertTrue(any("web/src/App.tsx" in imp["evidence"] for imp in rec["impact"]))

        # 无 --tree 复跑应从 record.source.trees 恢复多树并幂等返回 unchanged
        res_idemp, payload_idemp = self._run_cli(
            "atlas_change.py", "run", "--unit", self.node_id, "--from", "staged", "--json",
        )
        self.assertEqual(res_idemp.returncode, 0, res_idemp.stdout + res_idemp.stderr)
        self.assertTrue(payload_idemp.get("unchanged"))

        # 使用 atlas_bug.py 别名入口签字重跑（覆盖 analysis_source/source/decision_baseline 三处基线）
        conflict = next(c for c in rec["conflicts"] if c["status"] == "open")
        doc_path = self.root / conflict["path"]
        decision_file = self.root / "decision.json"
        decision_file.write_text(json.dumps({
            "unit": self.node_id,
            "bug": self.node_id,
            "source_sha256": rec["source"]["sha256"],
            "decisions": [{
                "id": "DEC-190-01",
                "conflict_id": conflict["id"],
                "path": conflict["path"],
                "old_sha256": hashlib.sha256(doc_path.read_bytes()).hexdigest(),
                "old": "",
                "new": "",
                "by": "maintainer",
                "at": FIXED_AT,
                "conclusion": "确认子仓界面与样式变更语义一致",
            }],
        }, ensure_ascii=False), encoding="utf-8")
        res_apply, payload_apply = self._run_cli(
            "atlas_bug.py", "run", "--unit", self.node_id, "--from", "staged",
            "--tree", ".", "--tree", "web", "--decision-file", str(decision_file),
            "--auto-stage", "--json",
        )
        self.assertEqual(res_apply.returncode, 0, res_apply.stdout + res_apply.stderr)
        self.assertEqual(payload_apply["backflow_status"], "applied")

        # 省略 --from 且父仓无任何暂存、仅子仓有暂存 ⇒ 仍识别为 staged（不误退 range）
        git(self.root, "commit", "-qm", "commit artifacts")
        git(self.web, "commit", "-qm", "commit previous web changes")
        self._write(self.web, "src/App.css", ".ok { color: navy; }\n")
        git(self.web, "add", "src/App.css")
        res_only_web, payload_only_web = self._run_cli(
            "atlas_change.py", "run", "--unit", self.node_id,
            "--tree", ".", "--tree", "web", "--dry-run", "--json",
        )
        self.assertIn(res_only_web.returncode, (0, 2), res_only_web.stdout + res_only_web.stderr)
        self.assertEqual(payload_only_web["source"]["mode"], "staged")
        self.assertEqual([f["path"] for f in payload_only_web["source"]["implementation_files"]],
                         ["web/src/App.css"])

    def test_m482_index_excluded_only_for_blob_and_legacy_record_compatible(self) -> None:
        """M482：自定义 `assets_root` 下的 `requirements/_index.md` 仅在 `obj_type == "blob"` 时排除，
        symlink 仍被拒；存量旧记录含 `_index.md` 仍可通过 `source_equivalent` 与 `validate_review_anchor`。"""
        self._write(self.root, "product/requirements/_index.md", "# 索引\n\nnew\n")
        git(self.root, "add", "--", "product/requirements/_index.md")
        self._write(self.web, "src/App.css", ".ok { color: red; }\n")
        git(self.web, "add", "src/App.css")
        trees = backflow.pin_backflow_trees(self.root, [".", "web"], mode="staged", base=None)
        excl = backflow.fingerprint_excludes(self.root, self.node)
        snap, _ = backflow.owned_source_snapshot(
            self.root, self.node, "staged", None, set(), trees=trees, exclude_prefixes=excl,
        )
        self.assertEqual([f["path"] for f in snap["implementation_files"]], ["web/src/App.css"])

        # 旧记录含 _index.md 时等价放行
        old_source = json.loads(json.dumps(snap))
        old_source["implementation_files"].append({
            "path": "product/requirements/_index.md", "tree": ".",
            "old_oid": "1" * 40, "new_oid": "2" * 40,
            "old_mode": "100644", "new_mode": "100644", "obj_type": "blob",
        })
        old_source["implementation_files"].sort(key=lambda item: item["path"])
        struct_excl = backflow.other_increment_doc_excludes(
            self.root, self.node, [item["path"] for item in old_source["implementation_files"]],
        )
        self.assertIn("product/requirements/_index.md", struct_excl)
        self.assertTrue(backflow.source_equivalent(
            old_source, snap, excl, structural_excluded=struct_excl,
        ))

        # 替换 _index.md 为 symlink ⇒ 不得被静默吞掉
        idx = self.root / "product/requirements/_index.md"
        idx.unlink()
        idx.symlink_to("../stack-profile.yaml")
        git(self.root, "add", "--", "product/requirements/_index.md")
        with self.assertRaises(backflow.BackflowError) as ctx:
            backflow.owned_source_snapshot(
                self.root, self.node, "staged", None, set(), trees=trees, exclude_prefixes=excl,
            )
        self.assertEqual(ctx.exception.cause, "bug_backflow_unsupported_object_type")

    def test_m483_diff_chunks_quotepath_special_chars_and_escape_guards(self) -> None:
        """M483：`_diff_chunks` 正确处理中文/空格/引号/`--- ` 内容行；`_diff_text` 不误改 hunk 内容行；
        `index_worktree_findings` 正确核验子仓并拦截 `..` 逃逸、中间目录 symlink 与非法 `trees`。"""
        weird = 'src/界面 "b/c.tsx' if is_posix() else "src/界面 'b/c.tsx"
        self._write(self.web, weird, 'export const v = "-- old";\n')
        git(self.web, "add", "--", weird)
        git(self.web, "commit", "-qm", "add weird")
        self._write(self.web, weird, 'export const v = "++ new";\n')
        self._write(self.web, "src/App.css", "-- removed\n++ added\n")
        git(self.web, "add", "--", weird, "src/App.css")
        trees = backflow.pin_backflow_trees(self.root, [".", "web"], mode="staged", base=None)
        snap, _ = backflow.owned_source_snapshot(
            self.root, self.node, "staged", None, set(), trees=trees,
        )
        self.assertEqual(backflow.index_worktree_findings(self.root, snap, set()), [])

        chunks = backflow._diff_chunks(
            self.root, "staged", None, [f"web/{weird}", "web/src/App.css"], trees=trees,
        )
        self.assertEqual([rel for rel, _ in chunks], [f"web/{weird}", "web/src/App.css"])
        diff_text = backflow._diff_text(
            self.root, "staged", None, ["web/src/App.css"], trees=trees,
        )
        self.assertIn("diff --git a/web/src/App.css b/web/src/App.css", diff_text)
        self.assertIn("--- a/web/src/App.css\n+++ b/web/src/App.css\n", diff_text)
        self.assertIn("+-- removed\n+++ added\n", diff_text)
        impacts, _conflicts = backflow.analyze_impact(self.root, self.node, snap, set())
        self.assertTrue(any(f"web/{weird}" in i["evidence"] for i in impacts))

        # 路径穿越与非法 tree_root 必须报错
        bad_escape = json.loads(json.dumps(snap))
        bad_escape["implementation_files"] = [{
            "path": "web/../../etc/passwd", "tree": "web",
            "old_oid": "1" * 40, "new_oid": "2" * 40,
            "old_mode": "100644", "new_mode": "100644", "obj_type": "blob",
        }]
        with self.assertRaises(backflow.BackflowError):
            backflow.index_worktree_findings(self.root, bad_escape, set())

        # 中间目录 symlink 逃逸必须报错
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (outside / "secret.ts").write_text("secret\n", encoding="utf-8")
        symdir = self.web / "symdir"
        symdir.symlink_to(outside)
        bad_sym = json.loads(json.dumps(snap))
        bad_sym["implementation_files"] = [{
            "path": "web/symdir/secret.ts", "tree": "web",
            "old_oid": "1" * 40, "new_oid": "2" * 40,
            "old_mode": "100644", "new_mode": "100644", "obj_type": "blob",
        }]
        with self.assertRaises(backflow.BackflowError):
            backflow.index_worktree_findings(self.root, bad_sym, set())

        # 伪造仓库外 tree_root 必须报错
        bad_trees = json.loads(json.dumps(snap))
        bad_trees["trees"][1]["root"] = "../outside"
        with self.assertRaises(backflow.BackflowError):
            backflow.index_worktree_findings(self.root, bad_trees, set())

    def test_m484_validate_backflow_repins_with_and_without_review_data(self) -> None:
        """M484：无论是否传入 `review_data`，`validate_backflow` 均重钉 `record.source.trees`；
        子仓无关提交导致 `HEAD` 前移时必须判 `bug_backflow_stale`；多树配 v1 报告判 `bug_backflow_stale`。"""
        self._write(self.web, "src/App.css", ".ok { color: blue; }\n")
        git(self.web, "add", "src/App.css")
        trees = backflow.pin_backflow_trees(self.root, [".", "web"], mode="staged", base=None)
        excl = backflow.fingerprint_excludes(self.root, self.node)
        rec = records.read_record(self.node)
        assert rec is not None
        artifacts = backflow.artifact_paths(self.root, self.node, rec)
        snap, _ = backflow.owned_source_snapshot(
            self.root, self.node, "staged", None, artifacts, trees=trees, exclude_prefixes=excl,
        )
        doc_rel = "product/facts/demo-facts.md"
        doc_sha = hashlib.sha256((self.root / doc_rel).read_bytes()).hexdigest()
        rec["root_cause"] = "子仓样式调整"
        rec["backflow_status"] = "applied"
        rec["source"] = snap
        rec["impact"] = [{
            "id": "impact-1", "conflict_id": None, "kind": "prd",
            "target": f"{doc_rel}#L1", "evidence": "ok", "action": "confirmed",
        }]
        rec["documents"] = [{
            "path": doc_rel, "action": "confirmed",
            "version": {"supported": True, "before": "1.0.0", "after": "1.0.0"},
            "change_ref": None, "before_sha256": doc_sha, "after_sha256": doc_sha,
        }]
        records.refresh_hashes(rec)
        records.write_record(self.node, rec, root=self.root)
        git(self.root, "add", "--",
            f"product/requirements/demo/changes/{self.node_id}/record.json",
            f"product/requirements/demo/changes/{self.node_id}/requirement.md",
            f"product/requirements/demo/changes/{self.node_id}/items.md",
            f"product/requirements/demo/changes/{self.node_id}/work/变更请求.md",
            doc_rel)
        task = {"requirement_root": f"product/requirements/demo/changes/{self.node_id}"}
        # 无 review_data 正常重钉通过
        res_ok = backflow.validate_backflow(self.root, task)
        self.assertEqual(res_ok["findings"], [], res_ok)

        # 构造带陈旧 v2 review_scope.trees 的 review_data
        v2_review = {
            "schema_version": 4,
            "change_backflow": backflow.review_anchor(self.root, self.node, rec),
            "review_scope": {
                "schema_version": 2, "sha256": "c" * 64,
                "trees": json.loads(json.dumps(trees)),
                "files": [{"path": "web/src/App.css", "tree": "web"}],
            },
        }
        self.assertEqual(backflow.validate_backflow(self.root, task, v2_review)["findings"], [])

        # 多树记录配 v1 报告（缺 trees）⇒ 判 stale（A-r2-m1）
        v1_review = {
            "schema_version": 4,
            "change_backflow": backflow.review_anchor(self.root, self.node, rec),
            "review_scope": {"schema_version": 1, "sha256": "c" * 64, "files": []},
        }
        self.assertEqual(backflow.validate_backflow(self.root, task, v1_review)["cause"],
                         "bug_backflow_stale")

        # 子仓提交一个无关文件令 HEAD 前移（暂存的 App.css old_oid/new_oid 均未变）
        self._write(self.web, "README.md", "unrelated commit\n")
        git(self.web, "add", "README.md")
        git(self.web, "commit", "-qm", "unrelated web commit", "--", "README.md")
        res_no_review = backflow.validate_backflow(self.root, task)
        self.assertEqual(res_no_review["cause"], "bug_backflow_stale")
        res_with_review = backflow.validate_backflow(self.root, task, v2_review)
        self.assertEqual(res_with_review["cause"], "bug_backflow_stale")

    def test_single_tree_output_omits_trees_and_range_rejects_dash_base(self) -> None:
        self._write(self.root, "src/one.py", "x = 1\n")
        git(self.root, "add", "src/one.py")
        self.assertIsNone(backflow.pin_backflow_trees(self.root, ["./"], mode="staged", base=None))
        snap = backflow.source_snapshot(
            self.root, "staged", None, set(), trees=[{"root": "."}],
        )
        self.assertNotIn("trees", snap)
        for item in snap["implementation_files"]:
            self.assertNotIn("tree", item)

        # 单元素非 "." 树补齐 "." 而非返回 None
        pinned = backflow.pin_backflow_trees(self.root, ["web"], mode="staged", base=None)
        assert pinned is not None
        self.assertEqual([t["root"] for t in pinned], [".", "web"])

        # range 拒绝前导 '-' 与 ScopeError 转译为 BackflowError
        with self.assertRaises(backflow.BackflowError):
            backflow.pin_backflow_trees(self.root, [".", "web"], mode="range", base="--evil")
        res_bad, payload_bad = self._run_cli(
            "atlas_change.py", "run", "--unit", self.node_id, "--from", "staged",
            "--tree", ".", "--tree", "missing-member", "--json",
        )
        self.assertEqual(res_bad.returncode, 2, res_bad.stdout + res_bad.stderr)
        self.assertEqual(payload_bad["cause"], "environment")

        # range 态不把 commit trees 误喂给 validate_backflow
        res_range, payload_range = self._run_cli(
            "atlas_change.py", "run", "--unit", self.node_id, "--from", "HEAD..HEAD",
            "--tree", ".", "--tree", "web", "--dry-run", "--json",
        )
        self.assertIn(res_range.returncode, (0, 2), res_range.stdout + res_range.stderr)
        self.assertEqual(payload_range["source"]["mode"], "range")
        self.assertEqual([t["hash_source"] for t in payload_range["source"]["trees"]],
                         ["commit", "commit"])

    def test_solution_mode_rejects_member_tree(self) -> None:
        self._write(
            self.root, "atlas.solution.yaml",
            "version: 2\nsolution: demo\nmode: federated\n"
            "members:\n  - name: web\n    path: web\n    assets: member\n",
        )
        res, payload = self._run_cli(
            "atlas_change.py", "run", "--unit", self.node_id, "--from", "staged",
            "--tree", ".", "--tree", "web", "--json",
        )
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertEqual(payload["cause"], "bug_backflow_invalid")

    def test_custom_assets_root_index_excluded_and_sha256_fails_loudly(self) -> None:
        # 自定义 assets_root 下 requirements/_index.md 同样排除
        custom = Path(self.temp.name) / "custom-repo"
        custom.mkdir()
        git(custom, "init", "-q")
        git(custom, "config", "core.autocrlf", "false")
        self._write(custom, "atlas.config.yaml", "version: 1\nlayout:\n  assets_root: specs\n")
        self._write(custom, "specs/requirements/demo/requirement.md",
                    "# D\n\n**类型**：初始需求\n**状态**：已确认\n")
        self._write(custom, "specs/requirements/demo/items.md",
                    "| ID | 原文 |\n|---|---|\n| R-01 | init |\n\n条目总数：1\n")
        self._write(custom, "specs/requirements/demo/bugs/BUG-20270101-01/requirement.md",
                    "# B\n\n**类型**：缺陷\n**关联需求**：demo#R-01\n**状态**：已确认\n")
        self._write(custom, "specs/requirements/_index.md", "# idx\n")
        git(custom, "add", "-A")
        git(custom, "commit", "-qm", "init")
        node = custom / "specs/requirements/demo/bugs/BUG-20270101-01"
        self._write(custom, "specs/requirements/_index.md", "# idx\nupdated\n")
        git(custom, "add", "--", "specs/requirements/_index.md")
        excl = backflow.fingerprint_excludes(custom, node)
        snap, _ = backflow.owned_source_snapshot(
            custom, node, "staged", None, set(), exclude_prefixes=excl,
        )
        self.assertEqual(snap["implementation_files"], [])

        # SHA-256 对象格式仓多树 staged 响亮失败（exit 2 / environment）
        sha256_root = Path(self.temp.name) / "sha256-repo"
        sha256_root.mkdir()
        probe = subprocess.run(
            ["git", "init", "--object-format=sha256", "-q"],
            cwd=sha256_root, capture_output=True, text=True,
        )
        if probe.returncode == 0:
            git(sha256_root, "config", "core.autocrlf", "false")
            self._write(sha256_root, "a.txt", "1\n")
            git(sha256_root, "add", "a.txt")
            git(sha256_root, "commit", "-qm", "init")
            sub = sha256_root / "sub"
            sub.mkdir()
            subprocess.run(["git", "init", "--object-format=sha256", "-q"], cwd=sub, check=True)
            git(sub, "config", "core.autocrlf", "false")
            self._write(sub, "b.txt", "1\n")
            git(sub, "add", "b.txt")
            git(sub, "commit", "-qm", "sub init")
            with self.assertRaises(backflow.BackflowError) as ctx:
                backflow.pin_backflow_trees(sha256_root, [".", "sub"], mode="staged", base=None)
            self.assertEqual(ctx.exception.cause, "environment")


if __name__ == "__main__":
    unittest.main()
