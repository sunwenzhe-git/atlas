#!/usr/bin/env python3
"""recall 生产接线（RFC-20261127-03 P1：R0/R1/R2/R3/R6 + F1）回归测试。

覆盖面：

  1. dispatch 冻结：快照只写一次；`task.json` 记录 `prediction_id/base_commit/tree`；
     `dispatch-manifest.json` 落盘并进入 `dispatch.md`；任务自有目录不算脏；
     二跳候选只进 manifest（暴露集），不改生产预测集。
  2. 快照不可变：scope paths 变化 / base 前进 ⇒ 拒绝重派（禁止后置补造）。
  3. 脏树 ⇒ 快照 `not_ready`（零新 FAIL），不冻结预测、manifest 带原因。
  4. finish 单一 reconcile：v2 报告含 `prediction_id` / actual（committed/staged/
     untracked）/ 逐文件 `file_states`，且可被 `recall_report` 消费为 covered。
  5. 缺快照 ⇒ finish 显式 SKIP（`prediction_missing`），不造预测。
  6. 快照未就绪（脏树）⇒ finish 显式 SKIP（`prediction_blocked_dirty`）。
  7. F2 分类：未预测文件按预测时账状态拆 `miss_known/miss_cold/...`，声明域外文件进
     `cross_domain_leak`。

变异证明（`shared/gates.md` 2.1 impact 对账门行）：
  **M-REC-5** 摘掉 finish 入口的 reconcile 调度 ⇒ 用例 4/6 红；
  **M-REC-7** 摘掉 dispatch 的预测冻结 ⇒ 用例 1 红；还原后逐字节复绿。
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
for _p in (PKG_ROOT, PKG_ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import impact_reconcile  # noqa: E402
import recall_report  # noqa: E402
from _support.workflow_dispatch import DispatchError, dispatch_task  # noqa: E402
from _support.workflow_finish import finish_task  # noqa: E402
from _support.workflow_plan import load_tasks  # noqa: E402

FRAS = (
    "src/a.py[A1]: F:入口 | R:src/b.py\n"
    "src/app.py[A2]: F:调用 | R:src/a.py\n"
    "src/b.py[B1]: F:纯函数\n"
)


def _git(root: Path, *args: str) -> str:
    p = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       cwd=str(root), capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, (args, p.stderr)
    return p.stdout.strip()


def make_repo(tmp_path: Path, *, with_meta: bool = True) -> tuple[Path, str]:
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "core.autocrlf", "false")
    (root / "src/a.py").write_bytes(b"def a():\n    return 1\n")
    (root / "src/b.py").write_bytes(b"def b():\n    return 2\n")
    (root / "src/app.py").write_bytes(b"from src.a import a\n")
    (root / "src/cold.py").write_bytes(b"COLD = 1\n")
    structure = root / ".atlas" / "spec" / "structure"
    (structure / "current" / "home").mkdir(parents=True)
    (structure / "current" / "home" / "cognition.fras").write_text(FRAS, encoding="utf-8", newline="\n")
    if with_meta:
        (structure / "_meta.json").write_text(
            json.dumps({"domains": [{"id": "home", "globs": ["src/**"]}]}), encoding="utf-8")
    for unit in ("T-01", "T-02"):
        req_dir = root / "product" / "requirements" / f"req-{unit.lower()}"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "requirement.md").write_text(
            f"# {unit}\n\n**类型**：初始需求\n**状态**：已确认\n"
            "**affected_domains**：\n**affects_global_fact**：否\n**fact_snapshot**：无\n"
            "\n## 1. 背景与目标\n\nx\n\n## 按域变更 delta\n\n无\n",
            encoding="utf-8")
        (req_dir / "items.md").write_text(
            "| ID | 页码 | 章节 | 原文 |\n|---|---|---|---|\n"
            "| R-01 | — | — | x |\n\n条目总数：1\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root, _git(root, "rev-parse", "HEAD")


def make_task(root: Path, unit: str = "T-01", *,
              paths: list[str] | None = None) -> dict:
    task = {"id": unit, "title": "召回接线", "acs": [], "affected_domains": ["home"],
            "paths": paths if paths is not None else ["src/b.py", "src/cold.py"],
            "status": "todo", "depends_on": [],
            "requirement_root": f"product/requirements/req-{unit.lower()}"}
    t_dir = root / ".atlas" / "tasks" / unit
    t_dir.mkdir(parents=True)
    (t_dir / "task.json").write_text(json.dumps(task, ensure_ascii=False), encoding="utf-8")
    (t_dir / "prd.md").write_text(f"# {unit}\n", encoding="utf-8")
    return task


def write_review(root: Path, unit: str) -> None:
    r_dir = root / "product" / "reviews" / f"2026-11-19-impl-review-{unit}"
    r_dir.mkdir(parents=True, exist_ok=True)
    (r_dir / "review.json").write_text(json.dumps({
        "schema_version": 3, "ok": True, "status": "PASS", "checks": [],
    }), encoding="utf-8")


def write_impact(root: Path, unit: str, *, touched: list[str], paths: list[str] | None = None,
                 layers: list[dict] | None = None) -> None:
    (root / ".atlas" / "tasks" / unit / "impact.json").write_text(json.dumps({
        "category": "impact",
        "touched_files": touched,
        "inputs": {"symbols": [], "paths": paths or [], "diff_base": None},
        "layers": layers or [],
    }, ensure_ascii=False), encoding="utf-8")


def test_dispatch_freezes_snapshot_and_manifest_once(tmp_path: Path) -> None:
    root, base = make_repo(tmp_path)
    task = make_task(root)
    t_dir = root / ".atlas" / "tasks" / "T-01"

    dispatch_task(root, task)

    snapshot = json.loads((t_dir / "prediction-snapshot.json").read_text(encoding="utf-8"))
    assert snapshot["status"] == "ready" and snapshot["frozen"] is True
    assert snapshot["base_commit"] == base and snapshot["prediction_head"] == base
    assert snapshot["paths"] == ["src/b.py", "src/cold.py"]
    assert snapshot["fras_snapshot"], "预测时 FRAS 字节快照必须实际保存"
    for entry in snapshot["fras_snapshot"]:
        assert (root / entry["bytes_ref"]).is_file()
    assert snapshot["prediction_id"]

    meta = json.loads((t_dir / "task.json").read_text(encoding="utf-8"))
    assert meta["status"] == "in_progress"
    assert meta["prediction_id"] == snapshot["prediction_id"]
    assert meta["base_commit"] == base and meta["tree"] == snapshot["tree"]

    manifest = json.loads((t_dir / "dispatch-manifest.json").read_text(encoding="utf-8"))
    assert manifest["prediction_id"] == snapshot["prediction_id"]
    assert manifest["scope_paths"] == ["src/b.py", "src/cold.py"]
    assert manifest["domains"]["union"] == ["home"]
    assert manifest["cold_files"] == ["src/cold.py"]
    assert manifest["injected"]["spec_chars"] > 0
    # R4：二跳只进暴露集 manifest，生产预测集仍由 impact.json 决定
    assert manifest["aoci_candidates_2hop"] == ["src/app.py"]

    dispatch_md = (t_dir / "dispatch.md").read_text(encoding="utf-8")
    assert "召回校准" in dispatch_md and "src/cold.py" in dispatch_md

    # 快照只写一次：同参数重派返回同一 prediction_id 且字节不变
    before = (t_dir / "prediction-snapshot.json").read_bytes()
    dispatch_task(root, task)
    assert (t_dir / "prediction-snapshot.json").read_bytes() == before

    # R2：无 paths 任务在派工包明说「代码召回不成立」（不静默为空）
    task2 = make_task(root, "T-02", paths=[])
    dispatch_task(root, task2)
    text2 = (root / ".atlas" / "tasks" / "T-02" / "dispatch.md").read_text(encoding="utf-8")
    assert "代码文件召回不成立" in text2


def test_dispatch_rejects_scope_and_base_drift(tmp_path: Path) -> None:
    root, _base = make_repo(tmp_path)
    task = make_task(root)
    dispatch_task(root, task)

    with pytest.raises(DispatchError, match="paths 不可变"):
        dispatch_task(root, task, scope_paths=["src/b.py"])

    (root / "src/b.py").write_text("def b():\n    return 3\n", encoding="utf-8")
    _git(root, "add", "src/b.py")
    _git(root, "commit", "-qm", "advance")
    with pytest.raises(DispatchError, match="base 已变化"):
        dispatch_task(root, task)


def test_dispatch_dirty_tree_records_not_ready_without_prediction(tmp_path: Path) -> None:
    root, _base = make_repo(tmp_path)
    task = make_task(root)
    (root / "src/b.py").write_text("def b():\n    return 9\n", encoding="utf-8")

    dispatch_task(root, task)

    t_dir = root / ".atlas" / "tasks" / "T-01"
    snapshot = json.loads((t_dir / "prediction-snapshot.json").read_text(encoding="utf-8"))
    assert snapshot["status"] == "not_ready"
    assert snapshot["reason"] == "prediction_blocked_dirty"
    assert "prediction_id" not in snapshot

    meta = json.loads((t_dir / "task.json").read_text(encoding="utf-8"))
    assert meta["prediction_status"] == "not_ready"
    assert "prediction_id" not in meta and "base_commit" not in meta

    manifest = json.loads((t_dir / "dispatch-manifest.json").read_text(encoding="utf-8"))
    assert "prediction_blocked_dirty" in manifest["warnings"]


def test_finish_reconcile_v2_covers_committed_staged_untracked(tmp_path: Path) -> None:
    root, base = make_repo(tmp_path, with_meta=False)
    task = make_task(root)
    dispatch_task(root, task)
    t_dir = root / ".atlas" / "tasks" / "T-01"
    snapshot = json.loads((t_dir / "prediction-snapshot.json").read_text(encoding="utf-8"))
    write_impact(root, "T-01", touched=["src/a.py"],
                 layers=[{"symbols": [], "files": ["src/cold.py"]}])

    # committed / staged / untracked 三种实现形态
    (root / "src/a.py").write_text("def a():\n    return 10\n", encoding="utf-8")
    _git(root, "add", "src/a.py")
    _git(root, "commit", "-qm", "impl a")
    (root / "src/b.py").write_text("def b():\n    return 20\n", encoding="utf-8")
    _git(root, "add", "src/b.py")
    (root / "src/new.py").write_text("NEW = 1\n", encoding="utf-8")
    write_review(root, "T-01")

    res = finish_task(root, load_tasks(root / ".atlas" / "tasks")[0])
    assert res["status"] == "completed"
    rec = res["impact_reconcile"]
    assert rec["status"] == "warn", rec  # miss + over 都是 WARN，不得升红
    assert rec["mode"] == "v2"

    report_path = Path(rec["report"])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["schema_version"] == 2
    assert report["prediction_id"] == snapshot["prediction_id"]
    assert report["base_commit"] == base
    assert set(report["actual_files"]) == {"src/a.py", "src/b.py", "src/new.py"}
    # C：additive 逐文件内容哈希，schema_version 仍为 2（recall_report 硬校验不变）
    assert set(report["content_hashes"]) == set(report["actual_files"])
    assert report["content_hashes"]["src/a.py"] == hashlib.sha256(
        (root / "src" / "a.py").read_bytes()).hexdigest()
    assert report["miss"] == ["src/b.py", "src/new.py"]
    assert report["over"] == ["src/cold.py"]
    assert report["file_states"] == {"src/a.py": "known", "src/b.py": "known",
                                     "src/new.py": "cold"}
    assert report["miss_known"] == ["src/b.py"]
    assert report["miss_cold"] == ["src/new.py"]
    assert report["miss_stale"] == [] and report["miss_invalid"] == []
    assert report["cross_domain_leak"] == [] and report["waiver"] is None
    assert "cross_domain_leak_unavailable:structure_meta" in report["warns"]
    assert report["fras_row_stats"]["valid_rows"] > 0
    assert report["predicted_digest"] == impact_reconcile.predicted_digest(
        {"src/a.py", "src/cold.py"})
    # 任务目录 / 评审产物显式排除，不静默消失
    assert any(p.startswith(".atlas/tasks/T-01/") for p in report["excluded_files"])
    assert any(p.startswith("product/reviews/") for p in report["excluded_files"])
    assert not set(report["excluded_files"]) & set(report["actual_files"])

    # 消费面闭环：recall_report 将 v2 报告记为 covered 样本
    record = recall_report._business_record(root, report_path)
    assert record["validity"] == "covered"
    assert record["counts"]["actual"] == 3
    assert record["counts"]["hard_miss"] == 1
    assert record["counts"]["cold"] == 1

    # 已归档任务重跑 finish 不改写历史报告
    before = report_path.read_bytes()
    finish_task(root, load_tasks(root / ".atlas" / "tasks", include_archived=True)[0])
    assert report_path.read_bytes() == before


def test_finish_skips_without_prediction_snapshot(tmp_path: Path) -> None:
    root, _base = make_repo(tmp_path, with_meta=False)
    make_task(root)
    write_impact(root, "T-01", touched=["src/b.py"])

    payload = impact_reconcile.reconcile(
        root, task_id="T-01", task_dir=root / ".atlas" / "tasks" / "T-01",
        require_prediction=True,
    )
    assert payload["status"] == "skip"
    assert payload["skip_reason"] == ["prediction_missing"]
    t_dir = root / ".atlas" / "tasks" / "T-01"
    skip_file = t_dir / "impact-reconcile.skip.json"
    assert skip_file.is_file()
    assert not (t_dir / "impact-reconcile.json").exists()
    skipped = json.loads(skip_file.read_text(encoding="utf-8"))
    assert skipped["skip_reason"] == ["prediction_missing"]
    assert "prediction_id" not in skipped


def test_finish_dirty_prediction_keeps_explicit_skip(tmp_path: Path) -> None:
    root, _base = make_repo(tmp_path, with_meta=False)
    task = make_task(root)
    (root / "src/b.py").write_text("def b():\n    return 9\n", encoding="utf-8")
    dispatch_task(root, task)
    write_impact(root, "T-01", touched=["src/b.py"])
    write_review(root, "T-01")

    res = finish_task(root, load_tasks(root / ".atlas" / "tasks")[0])
    assert res["status"] == "completed"
    assert res["impact_reconcile"]["status"] == "skip"
    assert res["impact_reconcile"]["skip_reason"] == ["prediction_blocked_dirty"]

    archived = root / ".atlas" / "tasks" / "archive"
    skip_files = list(archived.glob("*/T-01/impact-reconcile.skip.json"))
    assert len(skip_files) == 1
    assert not list(archived.glob("*/T-01/impact-reconcile.json"))
    skipped = json.loads(skip_files[0].read_text(encoding="utf-8"))
    assert skipped["skip_reason"] == ["prediction_blocked_dirty"]


def test_v2_cross_domain_leak_classified(tmp_path: Path) -> None:
    """F2：实际文件域不在声明域 ⇒ cross_domain_leak 逐文件；未预测文件按预测时账状态拆分。"""
    root, _base = make_repo(tmp_path)
    meta_path = root / ".atlas" / "spec" / "structure" / "_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["domains"].append({"id": "api", "globs": ["api/**"]})
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    _git(root, "add", ".atlas/spec/structure/_meta.json")
    _git(root, "commit", "-qm", "add api domain")
    task = make_task(root)
    dispatch_task(root, task)
    t_dir = root / ".atlas" / "tasks" / "T-01"
    write_impact(root, "T-01", touched=["src/a.py"])

    (root / "api").mkdir()
    (root / "api/h.py").write_text("H = 1\n", encoding="utf-8")
    (root / "src/b.py").write_text("def b():\n    return 5\n", encoding="utf-8")
    payload = impact_reconcile.reconcile(
        root, task_id="T-01", task_dir=t_dir, require_prediction=True,
    )
    assert payload["mode"] == "v2"
    assert payload["actual_files"] == ["api/h.py", "src/b.py"]
    assert payload["cross_domain_leak"] == ["api/h.py"]
    assert not any(w.startswith("cross_domain_leak_unavailable") for w in payload["warns"])
    assert payload["miss_known"] == ["src/b.py"]
    assert payload["miss_cold"] == ["api/h.py"]


def test_v2_stale_and_invalid_classification(tmp_path: Path) -> None:
    """F2：预测时 FRAS 行旧于目标文件 ⇒ miss_stale；坏 FRAS 行不得记 cold ⇒ miss_invalid。"""
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    _git(root, "init", "-q")
    fras = (
        "src/a.py[A1]: F:a\n"
        "src/b.py[B1]: F:b\n"
        "src/bad.py[BAD TAG]: F:坏行\n"
    )
    structure = root / ".atlas/spec/structure/current/home"
    structure.mkdir(parents=True)
    (structure / "cognition.fras").write_text(fras, encoding="utf-8")
    (root / "src/a.py").write_text("A = 1\n", encoding="utf-8")
    (root / "src/b.py").write_text("B = 1\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fras-first")
    import time as _time
    _time.sleep(1.1)  # 目标文件变更必须晚于 FRAS 行（git 时间戳秒级）
    (root / "src/b.py").write_text("B = 2\n", encoding="utf-8")
    _git(root, "add", "src/b.py")
    _git(root, "commit", "-qm", "target-later")

    task = make_task(root, "T-01", paths=["src/a.py"])
    dispatch_task(root, task)
    t_dir = root / ".atlas" / "tasks" / "T-01"
    write_impact(root, "T-01", touched=["src/a.py"])
    (root / "src/b.py").write_text("B = 3\n", encoding="utf-8")
    (root / "src/bad.py").write_text("BAD = 1\n", encoding="utf-8")

    payload = impact_reconcile.reconcile(
        root, task_id="T-01", task_dir=t_dir, require_prediction=True,
    )
    assert payload["file_states"]["src/b.py"] == "stale"
    assert payload["file_states"]["src/bad.py"] == "invalid"
    assert payload["miss_stale"] == ["src/b.py"]
    assert payload["miss_invalid"] == ["src/bad.py"]
