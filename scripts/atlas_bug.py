#!/usr/bin/env python3
"""atlas change — canonical requirement-change/defect intake, backflow, and audit queries."""
# ATLAS_CHANGE_AUTO_V1
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from _support.bug_backflow import (
    BackflowError, _apply_transaction, _run, analyze_impact, artifact_paths, bootstrap_defect,
    dedupe_findings, fingerprint_excludes, lineage_base_doc_excludes, merge_conflicts,
    other_increment_doc_excludes, owned_source_snapshot, pin_backflow_trees,
    resolve_backflow_trees, resolve_defect_root, run_validators, source_equivalent, staged_paths,
    strict_requirement_fields, validate_backflow,
)
from _support.bug_record import (
    BugRecordError, RECORD_FILE, REPORT_PATH_CHOICES, append_history, dedupe_key_for,
    is_federated_solution_root, new_record, read_record, refresh_hashes, resolve_report_path,
    sha256_bytes, utc_now, validate_record, write_record,
)
from _support.layout import LayoutError, load_layout
from _support.review_scope_core import ScopeError
from _support.workflow_causes import exit_code_for
from _support.workflow_plan import (
    INCREMENT_CONTAINERS, NODE_ID_PATTERNS, REQUIREMENT_RELATED_RE, PlanError,
    iter_increment_nodes, iter_requirement_bases, lineage_status, load_tasks,
    read_requirement_fields, requirement_lineage_nodes,
    requirement_type, resolve_requirement_root, resolve_requirement_root_by_slug,
    strip_fences,
)


def _emit(payload: dict, as_json: bool) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
          if as_json else json.dumps(payload, ensure_ascii=False, sort_keys=True))


def _error(exc: Exception, as_json: bool) -> int:
    cause = getattr(exc, "cause", "bug_backflow_invalid")
    if as_json:
        _emit({"status": "error", "cause": cause, "message": str(exc)}, True)
    else:
        print(f"ERROR: {exc}", file=sys.stderr)
    return exit_code_for(cause)


def _warn_out_of_scope(paths: list[str], as_json: bool) -> None:
    """其它活跃卡独占声明的暂存路径已出本节点视野（RFC-20261229-01 子案 B）。"""
    if paths and not as_json:
        print("警告：以下暂存文件由其它活跃任务卡声明、未命中本卡 paths，"
              "已排除出本节点回推视野：" + "、".join(paths), file=sys.stderr)


def _mode_and_base(root: Path, value: str | None, *,
                   trees: list[str] | None = None) -> tuple[str, str | None]:
    if value == "staged":
        return "staged", None
    if value:
        if ".." not in value:
            return "range", f"{value}..HEAD"
        return "range", value
    if staged_paths(root, trees=trees):
        return "staged", None
    from _support.bug_backflow import default_base
    return "range", f"{default_base(root)}...HEAD"


def _resolve_prior_scope(root: Path, inherited_task: dict | None,
                         req_root: Path) -> dict | None:
    """从唯一关联任务卡的最新 `review.json` 读取 `prior_scope`（多拆卡返回 None）。"""
    task_id = str(inherited_task.get("id")) if isinstance(inherited_task, dict) and inherited_task.get("id") else None
    if not task_id:
        tasks_root = root / ".atlas" / "tasks"
        if not tasks_root.is_dir():
            return None
        try:
            target = req_root.resolve()
            hits = []
            for item in load_tasks(tasks_root, include_archived=True):
                ref = item.get("requirement_root")
                if not ref:
                    continue
                resolved = resolve_defect_root(root, str(ref))
                if resolved is not None and resolved.resolve() == target:
                    hits.append(item)
            if len(hits) != 1:
                return None
            task_id = str(hits[0].get("id") or "")
        except (LayoutError, PlanError, OSError, ValueError):
            return None
    if not task_id:
        return None
    from _support.workflow_finish import latest_review_dir
    latest = latest_review_dir(root, task_id)
    if latest is None or not (latest / "review.json").is_file():
        return None
    try:
        data = json.loads((latest / "review.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _report_field(req_root: Path, report_rel: str, keys: tuple[str, ...]) -> str:
    path = Path(req_root) / report_rel
    try:
        text = strip_fences(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise BackflowError(f"报告不可读：{exc}", cause="bug_backflow_missing")
    values = []
    for key in keys:
        values.extend(re.findall(rf"^\*\*{re.escape(key)}\*\*[：:]\s*(.*?)\s*$", text, re.M))
    unique = list(dict.fromkeys(value.strip() for value in values if value.strip()))
    if len(unique) > 1:
        raise BackflowError(f"报告字段 {keys[0]} 重复或冲突", cause="bug_backflow_pending")
    return unique[0] if unique else ""


def _stage_artifacts(root: Path, req_root: Path, record: dict) -> None:
    paths = sorted(artifact_paths(root, req_root, record))
    # git add 遇到忽略路径时可能先暂存其它路径，再以非零状态退出。
    _run(root, ["git", "add", "--dry-run", "--", *paths])
    _run(root, ["git", "add", "--", *paths])


def _append_links(record: dict, args: argparse.Namespace) -> bool:
    changed = False
    for key, value in (("commits", args.commit), ("pull_requests", args.pr)):
        if value and value not in record["links"][key]:
            record["links"][key].append(value)
            changed = True
    if changed:
        append_history(record, "linked", source_sha256=record["source"]["sha256"],
                       document_sha256={item["path"]: item["after_sha256"]
                                        for item in record["documents"]})
    return changed


def _increment_lineage_failures(root: Path, req_root: Path) -> list[dict]:
    """落盘后即时跑增量谱系门（RFC §7.1 触发面），只看本节点 FAIL。

    只校验 req_root 自身，不扫全仓：同 base 的其它历史坏节点不连坐本卡。
    """
    from validators import validate_increment_lineage as lineage
    result = lineage.validate_node(Path(root).resolve(), Path(req_root))
    return [item for item in result.checks if item["status"] == "FAIL"]


def _assert_increment_lineage(root: Path, req_root: Path) -> None:
    failures = _increment_lineage_failures(root, req_root)
    if failures:
        raise BackflowError(
            "增量谱系门 FAIL：" + "；".join(item["detail"] for item in failures),
            cause="increment_lineage_invalid")


def _decision_replacements(root: Path, req_root: Path, record: dict,
                           source_sha256: str, path: Path) -> list[dict]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BackflowError(f"决策文件不可读：{exc}", cause="bug_backflow_pending")
    if (not isinstance(payload, dict) or payload.get("unit", payload.get("bug")) != record["id"]
            or payload.get("bug", record["id"]) != record["id"]):
        raise BackflowError("决策文件 unit 与当前变更/缺陷不一致", cause="bug_backflow_pending")
    if payload.get("source_sha256") != source_sha256:
        raise BackflowError("决策文件 source_sha256 与当前实现 diff 不一致", cause="bug_backflow_pending")
    decisions = payload.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        raise BackflowError("决策文件 decisions 必须为非空 array", cause="bug_backflow_pending")
    required = {"id", "conflict_id", "path", "old_sha256", "old", "new", "by", "at", "conclusion"}
    replacements: list[dict] = []
    seen: set[str] = set()
    conflict_items = {item["id"]: item for item in record.get("conflicts", [])}
    for index, item in enumerate(decisions):
        if not isinstance(item, dict) or set(item) != required:
            raise BackflowError(f"决策文件 decisions[{index}] 键集不符", cause="bug_backflow_pending")
        if not isinstance(item["id"], str) or not isinstance(item["conflict_id"], str):
            raise BackflowError("决策 id/conflict_id 必须为 string", cause="bug_backflow_pending")
        if item["id"] in seen:
            raise BackflowError(f"决策 id 重复：{item['id']}", cause="bug_backflow_pending")
        seen.add(item["id"])
        conflict = conflict_items.get(item["conflict_id"])
        if conflict is None:
            raise BackflowError(f"决策 conflict_id 不存在：{item['conflict_id']}",
                                cause="bug_backflow_pending")
        if item["path"] != conflict["path"]:
            raise BackflowError("决策 path 与 conflict.path 不一致", cause="bug_backflow_pending")
        no_text = not conflict.get("old") and not conflict.get("new")
        if no_text:
            if item["old"] or item["new"]:
                raise BackflowError("无文本冲突只允许空 old/new 签字", cause="bug_backflow_pending")
        else:
            if not item["old"]:
                raise BackflowError("决策 old 必须为非空 string", cause="bug_backflow_pending")
            if conflict.get("old") and item["old"] != conflict["old"]:
                raise BackflowError("决策 old 与 conflict.old 不一致", cause="bug_backflow_pending")
            if conflict.get("new") and conflict["new"] not in item["new"]:
                raise BackflowError("决策 new 必须包含新增标识符", cause="bug_backflow_pending")
        for key in ("id", "conflict_id", "path", "old_sha256", "by", "at", "conclusion"):
            if not isinstance(item[key], str) or not item[key]:
                raise BackflowError(f"决策 {key} 必须为非空 string", cause="bug_backflow_pending")
        if not isinstance(item["old"], str):
            raise BackflowError("决策 old 必须为 string", cause="bug_backflow_pending")
        if not isinstance(item["new"], str):
            raise BackflowError("决策 new 必须为 string", cause="bug_backflow_pending")
        replacements.append(item)
    covered = {item["conflict_id"] for item in replacements}
    open_ids = {key for key, item in conflict_items.items() if item.get("status") == "open"}
    missing = sorted(open_ids - covered)
    if missing:
        raise BackflowError(
            "决策未覆盖全部 conflict：" + "、".join(missing)
            + "；若其中有本轮已不再产生的旧冲突，先不带 --decision-file 重跑一次分析"
            "（verify 自动回推固定使用 --from staged，手动预跑请传 --from staged）",
            cause="bug_backflow_pending")
    return replacements


def _confirmed_documents(record: dict) -> list[str]:
    paths: set[str] = set()
    for impact in record.get("impact", []):
        if impact.get("conflict_id"):
            continue
        target = str(impact.get("target") or "")
        path = target.split("#", 1)[0]
        if path and path != "diff":
            paths.add(path)
    return sorted(paths)


def _scan_records(root: Path) -> list[tuple[Path, dict, list[str]]]:
    base = load_layout(root).assets_root / "requirements"
    paths = sorted(base.glob("*/record.json")) if base.is_dir() else []
    for container in INCREMENT_CONTAINERS:
        if base.is_dir():
            paths.extend(sorted(base.glob(f"*/{container}/*/record.json")))
    archive = base / "archive"
    if archive.is_dir():
        paths.extend(sorted(archive.glob("*/*/record.json")))
        for container in INCREMENT_CONTAINERS:
            paths.extend(sorted(archive.glob(f"*/*/{container}/*/record.json")))
    rows = []
    for path in paths:
        req_root = path.parent
        record = read_record(req_root)
        if record is None:
            rows.append((req_root, {}, ["record.json 不可解析"]))
            continue
        findings = validate_record(record, requirement_root=req_root, root=root)
        findings.extend(dedupe_findings(root, record, req_root))
        rows.append((req_root, record, findings))
    return rows


def _inventory(root: Path) -> dict:
    """只读存量清单（RFC-20261202-01 §10.2）：不搬、不删、不改落点。"""
    result = {
        "status": "ok",
        "top_level_changes": [],
        "top_level_bugs": [],
        "legacy_changes_dirs": [],
        "legacy_bugs_dirs": [],
        "orphan_links": [],
    }
    requirements = load_layout(root).assets_root / "requirements"
    if not requirements.is_dir() or requirements.is_symlink():
        return result
    for base in iter_requirement_bases(root):
        base_rel = base.relative_to(root).as_posix()
        kind = requirement_type(base)
        if kind == "需求变更":
            result["top_level_changes"].append({"path": base_rel, "type": kind})
        elif kind == "缺陷":
            result["top_level_bugs"].append({"path": base_rel, "type": kind})
        for container in INCREMENT_CONTAINERS:
            container_dir = base / container
            if not container_dir.is_dir() or container_dir.is_symlink():
                continue
            key = ("legacy_changes_dirs" if container == "changes"
                   else "legacy_bugs_dirs")
            for child in sorted(container_dir.iterdir()):
                if child.is_symlink():
                    continue
                # RFC §4.4：直接放文件或放无 requirement.md 的子目录都算旧来源材料。
                if child.is_file() or (child.is_dir()
                                       and not (child / "requirement.md").is_file()):
                    result[key].append({
                        "path": child.relative_to(root).as_posix(),
                        "type": "unknown",
                    })
        candidates = requirement_lineage_nodes(base)[1:]
        if kind in ("需求变更", "缺陷"):
            candidates = [base] + candidates
        for node in candidates:
            related = read_requirement_fields(node).get("关联需求")
            match = REQUIREMENT_RELATED_RE.fullmatch(related or "")
            orphan = match is None
            if match is not None:
                try:
                    target = resolve_requirement_root_by_slug(root, match.group("slug"))
                except (LayoutError, OSError):
                    target = None
                orphan = target is None
            if orphan:
                result["orphan_links"].append({
                    "path": node.relative_to(root).as_posix(),
                    "type": requirement_type(node),
                    "related": related or "",
                })
    return result


def run(args: argparse.Namespace, root: Path) -> int:
    root = root.resolve()
    action = args.action or "run"
    if not args.unit and args.slug:
        args.unit = args.slug
    if action == "list":
        target = args.target
        # `--target` 既可是产品影响面子串，也可是需求落点（RFC §6.2 谱系读面）。
        lineage_root = None
        if target:
            try:
                lineage_root = resolve_requirement_root(root, target)
            except (LayoutError, OSError):
                lineage_root = None
        changes: list[dict] = []
        bugs: list[dict] = []
        for req_root, record, findings in _scan_records(root):
            if not record:
                continue
            impacts = record.get("impact") or []
            if (target and lineage_root is None
                    and not any(target in str(item.get("target")) for item in impacts)):
                continue
            row = {
                "id": record.get("id"), "status": record.get("backflow_status"),
                "stage": record.get("stage"), "requirement_root": req_root.relative_to(root).as_posix(),
                "targets": [item.get("target") for item in impacts], "findings": findings,
            }
            kind = requirement_type(req_root)
            container = ("changes" if kind == "需求变更" else
                         "bugs" if kind == "缺陷" else req_root.parent.name)
            (changes if container == "changes" else bugs).append(row)
        payload: dict = {"status": "ok", "changes": changes, "bugs": bugs}
        # RFC §6.2 机器读面：`--target <base>` 输出谱系收口派生量。
        if lineage_root is not None:
            try:
                payload["lineage"] = lineage_status(lineage_root)
            except (LayoutError, OSError):
                pass
        _emit(payload, args.json)
        return 0

    if action == "inventory":
        _emit(_inventory(root), args.json)
        return 0

    if not args.unit:
        raise BackflowError(
            "必须提供 --unit（回推既有变更/缺陷节点：节点编号 / 落点 slug / 路径；"
            "新建增量节点：新节点编号 BUG-YYYYMMDD-NN 或 CHG-YYYYMMDD-NN，父落点由 --requirement 推导）",
            cause="bug_backflow_missing")
    req_root = resolve_defect_root(root, args.unit)
    if (req_root is None
            and any(pattern.fullmatch(args.unit) for pattern in NODE_ID_PATTERNS.values())):
        hits = iter_increment_nodes(root, node_id=args.unit)
        if len(hits) > 1:
            raise BackflowError(
                "裸节点 ID 多命中：" + "、".join(hit.relative_to(root).as_posix() for hit in hits)
                + "；请用 <base>/changes/<CHG-id> 或 <base>/bugs/<BUG-id>",
                cause="bug_backflow_missing")
    inherited_task = None
    if req_root is None:
        tasks_root = root / ".atlas" / "tasks"
        if tasks_root.is_dir():
            inherited_task = next((item for item in load_tasks(tasks_root, include_archived=True)
                                   if item.get("id") == args.unit), None)
        if inherited_task and inherited_task.get("requirement_root"):
            req_root = resolve_defect_root(root, str(inherited_task["requirement_root"]))
    if req_root is None:
        kind = getattr(args, "kind", None) or "缺陷"
        if action != "run" or not args.requirement or not args.report or not args.stage:
            raise BackflowError(
                "落点不存在；新建增量节点：--unit 传新节点编号（缺陷 BUG-YYYYMMDD-NN / "
                "需求变更 CHG-YYYYMMDD-NN）+ --requirement <slug#R-NN> --report <path> "
                "--stage <prod|integration|test>，父落点由 --requirement 推导；"
                "回推既有变更/缺陷节点：--unit 传其节点编号或路径；"
                "无父级需求的历史遗留缺陷不建变更/缺陷落点、不建 record.json（台账必须锚定需求）："
                "先运行 `atlas workflow requirement --slug <slug> --text <缺陷应有行为；报告原文可进正文>` "
                "建自身初始需求落点并置 **状态**：已确认，再 `atlas workflow plan --unit <任务卡ID> "
                "--requirement <落点>`（走同一条 verify/finish 门；RFC-20261222-01）",
                cause="bug_backflow_missing")
        try:
            report_text = Path(args.report).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise BackflowError(f"报告不可读：{exc}", cause="bug_backflow_missing")
        req_root = bootstrap_defect(root, args.unit, args.requirement, report_text,
                                    args.stage, kind=kind, dry_run=args.dry_run)
        if args.dry_run:
            _emit({"status": "preview", "unit": args.unit, "bug": args.unit,
                   "requirement_root": req_root.relative_to(root).as_posix(),
                   "would_create": True}, args.json)
            return 0
        try:
            record = read_record(req_root)
            assert record is not None
            _assert_increment_lineage(root, req_root)
            if getattr(args, "auto_stage", False):
                _stage_artifacts(root, req_root, record)
        except Exception:
            # --auto-stage 失败可重入：回滚刚创建的节点，避免“落点已存在”死锁。
            shutil.rmtree(req_root, ignore_errors=True)
            raise
        _emit({"status": "created", "unit": args.unit, "bug": args.unit,
               "requirement_root": req_root.relative_to(root).as_posix(),
               "next": "确认 requirement.md 后运行 atlas workflow plan --requirement <root>"}, args.json)
        return 0

    fields, field_findings = strict_requirement_fields(req_root)
    declared = fields.get("类型")
    if field_findings or declared not in REPORT_PATH_CHOICES:
        if (not field_findings and args.requirement and action == "run"):
            # 新建意图（带了 --requirement）却把 --unit 指到 base：读新节点编号，不给绕圈指引
            # （RFC-20261229-01 子案 E）。旧顶层变更/缺陷节点类型合法，不进此分支。
            kind_label = declared or "初始需求"
            kind_note = "；非增量根需求 base 身份" if kind_label == "初始需求" else ""
            raise BackflowError(
                f"--unit 指向既有需求 {req_root.resolve().relative_to(root.resolve()).as_posix()}"
                f"（类型 = {kind_label}{kind_note}），不是可回推的变更/缺陷节点；"
                "新建增量节点请把 --unit 改为新节点编号（缺陷 BUG-YYYYMMDD-NN / "
                "需求变更 CHG-YYYYMMDD-NN），父落点由 --requirement 推导；"
                "回推既有变更/缺陷节点请传其节点编号或路径",
                cause="bug_backflow_invalid")
        raise BackflowError("；".join(field_findings or ["requirement.md 类型必须为需求变更或缺陷"]),
                            cause="bug_backflow_invalid")
    if args.requirement and fields.get("关联需求") != args.requirement:
        raise BackflowError("--requirement 与 requirement.md 关联需求不一致",
                            cause="bug_backflow_invalid")
    try:
        report_rel = resolve_report_path(req_root, declared)
    except BugRecordError as exc:
        raise BackflowError(str(exc), cause="bug_backflow_invalid") from exc
    report_path = req_root / report_rel
    if not report_path.is_file() or report_path.is_symlink():
        raise BackflowError(f"{report_rel} 缺失或为 symlink", cause="bug_backflow_missing")
    related = fields.get("关联需求")
    if not related:
        raise BackflowError(f"{declared}未关联既有需求", cause="bug_backflow_invalid")
    record_path = req_root / RECORD_FILE
    record = read_record(req_root)
    stage_source = "record"
    metadata_changed = False
    if action == "show" and record is not None:
        findings = validate_record(record, requirement_root=req_root, root=root)
        findings.extend(dedupe_findings(root, record, req_root))
        _emit({"status": "invalid" if findings else "ok",
               "record": record, "findings": findings}, args.json)
        return exit_code_for("bug_backflow_invalid") if findings else 0
    if record is None:
        if record_path.exists() or action != "run":
            raise BackflowError("record.json 缺失或不可解析", cause="bug_backflow_missing")
        report_sha = sha256_bytes(report_path.read_bytes())
        if args.stage:
            stage, stage_source = args.stage, "cli"
        else:
            stage = _report_field(req_root, report_rel, ("阶段",)) or "prod"
            stage_source = "report" if stage != "prod" else "default"
        record = new_record(req_root.name, related, stage, report_sha, report_path=report_rel)
        keys = ("根因",) if declared == "缺陷" else ("变更原因", "原因")
        record["root_cause"] = _report_field(req_root, report_rel, keys)
        refresh_hashes(record)
        metadata_changed = True
    elif action == "run":
        if record.get("report", {}).get("path") != report_rel:
            raise BackflowError("record.report.path 与 requirement.md 类型不一致",
                                cause="bug_backflow_invalid")
        report_sha = sha256_bytes(report_path.read_bytes())
        if record["report"]["sha256"] != report_sha:
            record["report"]["sha256"] = report_sha
            record["dedupe_key"] = dedupe_key_for(declared, report_rel, related, report_sha)
            append_history(record, "analysis", source_sha256=record["source"]["sha256"],
                           document_sha256={report_path.relative_to(root).as_posix(): report_sha})
            metadata_changed = True
        if args.stage and record["stage"] != args.stage:
            record["stage"] = args.stage
            stage_source = "cli"
            refresh_hashes(record)
            metadata_changed = True
        if args.root_cause is not None and record.get("root_cause") != args.root_cause:
            record["root_cause"] = args.root_cause
            refresh_hashes(record)
            metadata_changed = True
        elif not str(record.get("root_cause") or "").strip():
            keys = ("根因",) if declared == "缺陷" else ("变更原因", "原因")
            record["root_cause"] = _report_field(req_root, report_rel, keys)
            if record["root_cause"]:
                refresh_hashes(record)
                metadata_changed = True
    findings = validate_record(record, requirement_root=req_root, root=root)
    findings.extend(dedupe_findings(root, record, req_root))
    if findings:
        raise BackflowError("；".join(findings), cause="bug_backflow_invalid")

    if action == "link":
        if not args.commit and not args.pr:
            raise BackflowError("link 至少需要 --commit 或 --pr", cause="bug_backflow_missing")
        changed = _append_links(record, args)
        if changed and not args.dry_run:
            write_record(req_root, record, root=root)
        _emit({"status": "ok", "unchanged": not changed, "unit": args.unit, "bug": args.unit,
               "links": record["links"]}, args.json)
        return 0

    is_solution_node = (
        is_federated_solution_root(root) and req_root.parent.name in INCREMENT_CONTAINERS
    )
    if is_solution_node:
        explicit_trees = getattr(args, "tree", None)
        if explicit_trees:
            for raw in explicit_trees:
                if str(raw).strip().replace("\\", "/").rstrip("/") not in ("", "."):
                    raise BackflowError(
                        "solution 方案层回推只核对父仓方案层文档，请勿传成员 --tree",
                        cause="bug_backflow_invalid")
        tree_roots = ["."]
        mode, base = _mode_and_base(root, args.from_)
        head_override: str | None = "WORKTREE" if mode == "staged" else (base or "HEAD")
        base = "HEAD" if mode == "staged" else (base or "HEAD")
        mode = "solution"
        active_trees: list[dict] | None = None
    else:
        prior_scope = _resolve_prior_scope(root, inherited_task, req_root)
        tree_roots = resolve_backflow_trees(
            root, getattr(args, "tree", None), prior_scope=prior_scope, record=record)
        mode, base = _mode_and_base(root, args.from_, trees=tree_roots)
        head_override = None
        active_trees = pin_backflow_trees(root, tree_roots, mode=mode, base=base)
    excludes = fingerprint_excludes(root, req_root)
    base_doc_excl = lineage_base_doc_excludes(root, req_root, mode=mode)
    existing_artifacts = artifact_paths(root, req_root, record)
    source, ownership_excluded = owned_source_snapshot(
        root, req_root, mode, base, existing_artifacts,
        trees=active_trees, exclude_prefixes=excludes,
        head=head_override, base_doc_excludes=base_doc_excl)
    out_of_scope = sorted(ownership_excluded)
    _warn_out_of_scope(out_of_scope, args.json)
    recorded_paths = [str(item.get("path", "")) for item in record["source"].get("implementation_files", [])
                      if isinstance(item, dict)]
    structural_excl = other_increment_doc_excludes(root, req_root, recorded_paths)

    def _same_source(snapshot: dict, owned_out: set[str]) -> bool:
        return (snapshot["sha256"] == record["source"]["sha256"]
                or source_equivalent(record["source"], snapshot, excludes,
                                     ownership_excluded=owned_out,
                                     base_doc_excludes=base_doc_excl,
                                     structural_excluded=structural_excl))

    fresh = validate_backflow(
        root, {"requirement_root": req_root.relative_to(root).as_posix()},
        trees=active_trees if mode == "staged" else None)
    if (record.get("backflow_status") == "applied"
            and _same_source(source, ownership_excluded) and not fresh["findings"]):
        if args.decision_file:
            replacements = _decision_replacements(
                root, req_root, record, record["source"]["sha256"], Path(args.decision_file))
            # 每轮按 path/id 顺序追加，文档 change_ref 指向本轮该路径的首份签字。
            refs = {doc["change_ref"] for doc in record["documents"] if doc["change_ref"]}
            decisions = record["decisions"]
            start = next((i for i, item in enumerate(decisions) if item["id"] in refs), len(decisions))
            if sorted(replacements, key=lambda item: (item["path"], item["id"])) != decisions[start:]:
                raise BackflowError("重放决策与本轮已应用签字不一致", cause="bug_backflow_pending")
        changed = _append_links(record, args) or metadata_changed
        if changed and not args.dry_run:
            write_record(req_root, record, root=root)
        payload = {"status": "ok", "unchanged": not changed, "unit": args.unit,
                   "bug": args.unit, "source_sha256": record["source"]["sha256"],
                   "out_of_scope_staged": out_of_scope}
        if args.commit or args.pr:
            payload["links"] = record["links"]
        _emit(payload, args.json)
        return 0
    previous_status = record.get("backflow_status")
    previous_source = record.get("source", {}).get("sha256")
    previous_impacts = record.get("impact")
    previous_conflicts = record.get("conflicts")
    previous_root_cause = record.get("root_cause")
    decision_paths: set[str] = set()
    if args.decision_file:
        try:
            decision_payload = json.loads(Path(args.decision_file).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise BackflowError(f"决策文件不可读：{exc}", cause="bug_backflow_pending")
        decisions_value = decision_payload.get("decisions") if isinstance(decision_payload, dict) else None
        if not isinstance(decisions_value, list) or not decisions_value:
            raise BackflowError("决策文件 decisions 必须为非空 array", cause="bug_backflow_pending")
        for item in decisions_value:
            if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not item["path"]:
                raise BackflowError("决策文件 path 必须为非空 string", cause="bug_backflow_pending")
            decision_paths.add(item["path"])
    # 分析与签字校验基线不排除 decision_paths（避免隐藏目标文档上的 confirmed 影响导致
    # 同一暂存区纯分析与决策重跑 source_sha256 漂移，RFC-20261230-02 子案 B / #164）；
    # 落盘的 record["source"] 仍继续排除 decision_paths（含 no_text，因其仍会追加变更记录并
    # 改变 index oid，守 M394 / validate_backflow）；allow_obsolete 保守维持不变（守 M427/M431）。
    analysis_source, _ = owned_source_snapshot(
        root, req_root, mode, base, existing_artifacts,
        trees=active_trees, exclude_prefixes=excludes,
        head=head_override, base_doc_excludes=base_doc_excl)
    impacts, conflicts = analyze_impact(root, req_root, analysis_source, existing_artifacts)
    record["impact"] = impacts
    confirmed = _confirmed_documents(record)
    baseline_artifacts = existing_artifacts | set(confirmed)
    final_artifacts = baseline_artifacts | decision_paths
    source, ownership_excluded = owned_source_snapshot(
        root, req_root, mode, base, final_artifacts,
        trees=active_trees, exclude_prefixes=excludes,
        head=head_override, base_doc_excludes=base_doc_excl)
    same = _same_source(source, ownership_excluded)
    record["conflicts"] = merge_conflicts(
        record.get("conflicts") or [], conflicts, same=same,
        allow_obsolete=not args.decision_file)
    if same:
        status_by_id = {item.get("id"): item.get("status") for item in record["conflicts"]}
        for item in impacts:
            conflict_id = item.get("conflict_id")
            if (item.get("action") == "pending" and conflict_id
                    and status_by_id.get(conflict_id) == "resolved"):
                item["action"] = "update"
    if args.root_cause is not None:
        record["root_cause"] = args.root_cause
    record["source"] = source
    refresh_hashes(record)
    replacements = []
    if args.decision_file:
        decision_baseline, _ = owned_source_snapshot(
            root, req_root, mode, base, baseline_artifacts,
            trees=active_trees, exclude_prefixes=excludes,
            head=head_override, base_doc_excludes=base_doc_excl)
        replacements = _decision_replacements(root, req_root, record,
                                              decision_baseline["sha256"],
                                              Path(args.decision_file))
    open_conflicts = [item for item in record["conflicts"] if item.get("status") == "open"]

    if args.dry_run:
        _emit({"status": "conflict" if open_conflicts and not replacements else "ok",
               "unit": args.unit, "bug": args.unit, "source": source, "impacts": impacts,
               "conflicts": open_conflicts, "would_update": sorted(final_artifacts),
               "out_of_scope_staged": out_of_scope}, args.json)
        return 2 if open_conflicts and not replacements else 0

    if open_conflicts and not replacements:
        unchanged = (previous_status == "needs_decision"
                     and not metadata_changed and same
                     and previous_impacts == impacts
                     and previous_conflicts == record["conflicts"]
                     and previous_root_cause == record.get("root_cause"))
        if unchanged:
            _emit({"status": "ok", "unchanged": True, "unit": args.unit, "bug": args.unit,
                   "source_sha256": source["sha256"], "out_of_scope_staged": out_of_scope}, args.json)
            return 0
        record["backflow_status"] = "needs_decision"
        append_history(record, "analysis", source_sha256=source["sha256"],
                       document_sha256={})
        write_record(req_root, record, root=root)
        _emit({"status": "conflict", "cause": "bug_backflow_pending",
               "unit": args.unit, "bug": args.unit, "conflicts": open_conflicts,
               "out_of_scope_staged": out_of_scope,
               "record": (req_root / RECORD_FILE).relative_to(root).as_posix()}, args.json)
        return 2
    if not str(record.get("root_cause") or "").strip():
        raise BackflowError("进入 ready/applied 前必须在报告填写根因/变更原因或传 --root-cause",
                            cause="bug_backflow_pending")
    if not confirmed and not replacements:
        raise BackflowError("没有可确认的回推文档", cause="bug_backflow_pending")

    include_structure = any(item.get("kind") == "spec" for item in impacts)

    def finalize() -> None:
        _assert_increment_lineage(root, req_root)
        if _append_links(record, args):
            write_record(req_root, record, root=root)
        if args.auto_stage:
            _stage_artifacts(root, req_root, record)

    results, _after_hashes = _apply_transaction(
        root, req_root, record, replacements, confirmed,
        include_structure=include_structure, finalize=finalize)
    _emit({"status": "ok", "unit": args.unit, "bug": args.unit,
           "backflow_status": record["backflow_status"], "stage": record["stage"],
           "stage_source": stage_source, "source_sha256": record["source"]["sha256"],
           "changed_documents": [item["path"] for item in record["documents"]],
           "out_of_scope_staged": out_of_scope,
           "validators": results}, args.json)
    return 0


def main(default_kind: str = "缺陷") -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?",
                        choices=("run", "show", "list", "link", "inventory"), default="run")
    parser.add_argument("slug", nargs="?", help="show/link 的变更或缺陷 slug")
    parser.add_argument("--root", default=".")
    parser.add_argument("--unit")
    parser.add_argument("--kind", choices=("需求变更", "缺陷"))
    parser.add_argument("--requirement")
    parser.add_argument("--report")
    parser.add_argument("--stage", choices=("prod", "integration", "test"))
    parser.add_argument("--from", dest="from_",
                        help="diff 来源（staged 或 base..head）；verify 自动回推固定使用 staged")
    parser.add_argument("--tree", action="append", default=None,
                        help="多仓回推树根（可重复；与 atlas workflow verify --tree 同源）")
    parser.add_argument("--root-cause")
    parser.add_argument("--decision-file")
    parser.add_argument("--commit")
    parser.add_argument("--pr")
    parser.add_argument("--target")
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument("--auto-stage", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.kind is None:
        args.kind = default_kind
    try:
        return run(args, Path(args.root))
    except (BackflowError, PlanError, LayoutError, ScopeError, OSError, ValueError) as exc:
        if isinstance(exc, ScopeError):
            exc = BackflowError(str(exc), cause="environment")
        return _error(exc, args.json)


if __name__ == "__main__":
    sys.exit(main())
