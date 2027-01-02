#!/usr/bin/env python3
"""Atlas Workflow —— 自建全流程执行层调度总入口 (RFC-20261119-02 / D204)。

整合完整生命周期：
  Plan（写卡：无 split.md 时单卡 / 需求节点 split.md 拆分声明拆组卡，RFC-20261221-02）→ Dispatch（最小上下文分发）→ Verify（暂存区独立审查；不跑项目测试，命令见结论面提示）→ Finish（收口归档）

用法：
  atlas workflow requirement --slug <slug> (--text <文本> | --from-file <文件>) [--title <标题>] [--dry-run] [--json]
  atlas workflow plan --unit <ID> --requirement <需求落点|slug> [--paths <glob...>]
  （单卡可在确认稿元数据区显式写 `**认领 AC**：AC-AAA-001, ...`（零认领写 `无`）与
   `**参照 AC**：AC-CCC-003`；无这两行保留旧启发式。split.md 仍用组标题与条目原文，
   单组也走 split；新字段与 split 并用在写卡前报冲突。显式声明正文须全部覆盖、重跑
   减少已认领项拒绝覆盖。）
  atlas workflow migrate-legacy [--unit <ID> | --all] [--slug <slug>] [--text <文本> | --from-file <文件>] [--apply] [--json]
  （无 split.md 时单卡默认；需求节点 split.md 表 `| 组 | 条目 | 依赖 | 标题 |` 拆组卡：
   ≥2 组 `<ID>-01..NN`、1 组 `<ID>`，条目只引用本节点 items.md 的 ID；孤儿卡默认只报告，
   `--prune-orphans` 才删纯机器骨架 todo 卡）
  atlas workflow dispatch [--unit <ID>]
  atlas workflow verify --unit <ID> [--staged] [--check-cmd <CMD>]
                        [--round N] [--resolves <FILE>]
                        [--escalate-to <人/团队> --escalate-reason <理由> --escalate-approved-by <批准人>]
  atlas workflow finish --unit <ID>
  atlas workflow status [--unit <ID>] [--all]
  atlas workflow progress --unit <ID>   # 只读进度探针（RFC-20261122-02，不写盘不改状态）
  atlas workflow archive [--unit <ID>]
  atlas workflow run --unit <ID> --requirement <需求落点> [--check-cmd <CMD>]
  atlas workflow worktree init|merge --name <name> [--path DIR] [--no-check]  # 并行 worktree 辅助（2026-12-24）
    merge 前采基线快检、合完按差集归因（RFC-20261230-01）：本次合并新引入/加重失败 ⇒ 退出 1 并给撤销命令；纯存量未变失败 ⇒ 退出 0 不给撤销建议；JSON 输出为对象即「已合上」

退出码（封闭分配，RFC-20261122-07，单源 `_support/workflow_causes.py`）：
  0 成功；1 判定失败·门红（charged 类）；2 用法错误/前置不满足/环境异常/流程顺序；
  130=中断（SIGINT 信号死亡天然产生，无 die() 路径发出）。4–129 与 131+ 不分配。
  同一位点不同 cause 不同码：
  finish 的门红（review 未过/封口红/新鲜度/E2E red）⇒ 1，其 no_review_report/
  environment 类 ⇒ 2。纯标准库。
"""
# ATLAS_CHANGE_AUTO_V1
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from urllib.parse import quote, unquote

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from _support import change_set  # noqa: E402
from _support.layout import LayoutError, load_layout  # noqa: E402
from _support.bug_backflow import (  # noqa: E402
    BackflowError, CHANGE_TYPES, pin_backflow_trees, resolve_defect_root,
    strict_requirement_fields, validate_backflow,
)
from _support.bug_record import is_federated_solution_root, read_record  # noqa: E402
from _support.workflow_plan import (  # noqa: E402
    decompose_requirement, write_task_card, load_tasks, PlanError,
    ARCHIVE_DIR, INCREMENT_CONTAINERS, REQUIREMENT_ITEMS_FILE, REQUIREMENT_DOC_FILE, detect_requirement_root,
    requirement_pointer_text, requirement_relation_findings,
    logical_requirement_root_ref, resolve_requirement_root, resolve_requirement_argument,
    load_requirement_split, normalize_requirement_ref,
    count_layout_markers,
    lineage_status, requirement_lineage_base,
    requirement_change_package_findings, requirement_change_package_summary,
    format_requirement_change_package_summary, write_requirements_index,
    create_requirement_root, requirement_card_gate, write_requirement_root_files,
    render_requirement_doc, render_requirement_items_md, strip_fences, update_prd_markdown,
    render_prd_markdown, write_coverage_matrix, atomic_write_json,
    CLAIM_NONE_MARKER, _valid_requirement_dir, _archived_slug_collisions,
    read_requirement_fields, _requirements_base, UNIT_RE, COVERAGE_MATRIX_FILE,
    requirement_item_ids, render_claim_items_text, render_coverage_matrix_text,
    claim_table_item_ids,
)
from _support.workflow_verify import (  # noqa: E402
    coverage_matrix_findings, requirement_root_findings, read_requirement_status,
    project_tests_hint, check_report_blocked, check_state_blocker, ExplicitCheck, add_rebind_argument,
    run_toolchain_check, VERIFY_CHECK_FILE, worktree_drift as _worktree_drift,
)
from _support.workflow_dispatch import (  # noqa: E402
    first_runnable, get_next_runnable_task, dispatch_task, DispatchError
)
from _support.workflow_finish import (  # noqa: E402
    finish_task, check_task_review_passed, FinishError, archive_task, archive_month, delivery_summary, record_delivery,
    archive_context, _archive_index_edits, read_delivery,
    scan_review_rounds, deferred_open_count, staged_files, review_allowed_extras,
    _attempt_written_hashes,
    _reindex_archived_card, archive_index_reminder, latest_review_dir, review_report_state
)
from _support import review_scope_core  # noqa: E402
from _support import post_merge_check  # noqa: E402
from _support.workflow_causes import (  # noqa: E402
    CAUSES, EXIT_GATE_FAIL, EXIT_USAGE, FALLBACK_CAUSE, exit_code_for, load_attempts, record_attempt
)
from _support.workflow_context import select_specs, render_specs  # noqa: E402
from _support.workflow_progress import progress_snapshot, render_progress, task_next_action  # noqa: E402
from _support.guarded_continuation import WriteLock, WriteLockError  # noqa: E402


def die(msg: str, code: int = 2) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return code


def _group_hint(all_tasks: list[dict], unit: str) -> str:
    """`--unit` 传的是任务组标识而非卡 id 时的补充说明（无子卡则返回空串）。

    verify / finish 只按卡 id 精确匹配，传组号会撞「任务卡不存在」——但组是存在的，
    那句报错会误导执行器以为卡没了。这里点名组内卡号，让它知道该用哪张。
    """
    prefix = f"{unit}-"
    members = sorted(t["id"] for t in all_tasks
                     if t["id"].startswith(prefix)
                     and t["id"][len(prefix):].isdigit()
                     and not t.get("_archived"))
    if not members:
        return ""
    return ("该 id 是任务组标识而非卡 id，本步骤只认具体卡号；"
            f"组内卡：{'、'.join(members)}"
            "（`atlas workflow status` 逐卡给下一步命令）。")


def _tasks_root(root: Path) -> Path:
    """Atlas 自有任务账本（`.atlas/tasks`）。"""
    return root / ".atlas" / "tasks"


def _read_tasks_root(root: Path) -> Path:
    """任务账本读取面 = `.atlas/tasks`（唯一落点）。"""
    return _tasks_root(root)


_ORPHAN_GUARD_NAMES = ("dispatch.md", "deferred.md", "attempts.jsonl", VERIFY_CHECK_FILE)


def _expected_claim_items_text(root: Path, meta: dict) -> str | None:
    """按当前 meta 重生成领取表骨架全文（RFC-20270101-01 子案 A）。

    split 卡用 `split_entries`，单卡用落点 `items.md` 的全部条目 ID；输入无法确定
    （缺 `requirement_root` / 落点不可解析 / 条目表不可读）⇒ None，调用方按人工内容保护。
    """
    root_ref = meta.get("requirement_root")
    if not isinstance(root_ref, str) or not root_ref.strip():
        return None
    task = {"title": meta.get("title") or ""}
    split_entries = meta.get("split_entries")
    if isinstance(split_entries, list):
        entries: list[str] | None = [str(x) for x in split_entries]
    else:
        resolved = resolve_requirement_root(root, root_ref)
        if resolved is None:
            return None
        entries = requirement_item_ids(resolved)
        if entries is None:
            return None
    return render_claim_items_text(task, root_ref, entries)


def _orphan_guards(card_dir: Path, root: Path | None = None) -> list[str]:
    """孤儿卡删除守卫（#87 评审 B1 + RFC-20261221-02 + RFC-20270101-01 子案 A）。

    既有保全物之外按形态保护人工内容：`requirement-items.md` 与 `coverage-matrix.md`
    **整文件等于生成器输出**才算纯机器骨架——按当前 meta 重生成两份骨架逐字节比对，
    任一不等（人工行 / 改格值 / 删行 / `CLAIM_NONE_MARKER` / 表外文本 / 落点条目已变）
    ⇒ 保护。只采样数据行不够：三步出口做到一半、表外备注都会被误判成骨架。
    """
    guards = [name for name in _ORPHAN_GUARD_NAMES if (card_dir / name).exists()]
    if (card_dir / "work").is_dir():
        guards.append("work/")
    meta: dict = {}
    task_json = card_dir / "task.json"
    if task_json.is_file():
        try:
            loaded = json.loads(task_json.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        except (OSError, json.JSONDecodeError):
            meta = {}
    try:
        expected = _expected_claim_items_text(root, meta) if root is not None else None
    except (LayoutError, OSError, ValueError, RuntimeError):
        expected = None
    if expected is None:
        return guards + ["无法核对领取表骨架"]
    matrix = render_coverage_matrix_text(meta, claim_table_item_ids(expected)) if meta.get("title") else None
    for name, text, why in ((REQUIREMENT_ITEMS_FILE, expected, "人工改动"),
                            (COVERAGE_MATRIX_FILE, matrix, "人工覆盖")):
        path = card_dir / name
        try:
            if (text is None or path.is_symlink() or not path.is_file()
                    or path.read_bytes() != text.replace("\n", os.linesep).encode("utf-8")):
                guards.append(f"{name} {why}")
        except OSError:
            guards.append(f"{name} 不可读")
    return guards


def _prune_orphan_cards(tasks_dir: Path, unit: str, keep: set[str], *,
                        enabled: bool = False,
                        requirement_root: str | None = None) -> list[str]:
    """重跑 plan 后处理本轮不再生成的卡；默认只报告，显式 `--prune-orphans` 才删。

    扫描面 = `^<unit>$` 与 `^<unit>-\\d+$`；删除守卫：`dispatch.md`/`deferred.md`/
    `attempts.jsonl`/`work/`/坏 `task.json` + 形态守卫（人工领取行 / 覆盖矩阵数据）+ 
    跨需求保护（requirement_root 归一后与本轮不同 → 保护不删）。
    """
    pat = re.compile(rf"^(?:{re.escape(unit)}|{re.escape(unit)}-\d+)$")
    if not tasks_dir.is_dir():
        return []
    norm_current = (normalize_requirement_ref(Path(tasks_dir).parents[1], requirement_root)
                    if requirement_root else None)
    orphans: list[Path] = []
    for d in sorted(tasks_dir.iterdir()):
        if not (d.is_dir() and pat.match(d.name) and d.name not in keep):
            continue
        orphans.append(d)
    kept: list[str] = []
    deletable: list[Path] = []
    protected: list[str] = []
    for d in orphans:
        status = "todo"
        task_json = d / "task.json"
        guards = _orphan_guards(d, Path(tasks_dir).parents[1])
        meta: dict = {}
        if not task_json.is_file():
            guards.append("task.json")
        else:
            try:
                loaded = json.loads(task_json.read_text(encoding="utf-8"))
                meta = loaded if isinstance(loaded, dict) else {}
                status = str(meta.get("status") or "todo")
            except (OSError, json.JSONDecodeError):
                guards.append("task.json")
        card_root = meta.get("requirement_root")
        if not (isinstance(card_root, str) and card_root.strip()):
            guards.append("缺 requirement_root")
        elif norm_current is not None:
            try:
                norm_card = normalize_requirement_ref(Path(tasks_dir).parents[1], card_root)
            except Exception:  # noqa: BLE001
                norm_card = card_root
            if norm_card and norm_card != norm_current:
                guards.append("requirement_root 不匹配")
        if status != "todo" or guards:
            kept.append(d.name)
            protected.append(f"{d.name}（{'/'.join(guards) or status}）")
            continue
        deletable.append(d)
    for d in deletable:
        if not enabled:
            kept.append(d.name)
            continue
        shutil.rmtree(d)
        print(f"  清理孤儿任务卡：{d.name}（本轮拆解已不再生成）")
    if protected:
        print("WARN: 以下孤儿卡在途或含人工产物，保留未删：" + "、".join(protected),
              file=sys.stderr)
    pending = [d.name for d in deletable] if not enabled else []
    if pending:
        print("WARN: 以下子卡本轮不再生成，未删除：" + "、".join(pending)
              + "；确认后可加 --prune-orphans 清理", file=sys.stderr)
    return kept


def cmd_requirement(args: argparse.Namespace, root: Path) -> int:
    """创建需求落点 `<assets_root>/requirements/<slug>/`（RFC-20261222-01）。"""
    text: str
    if getattr(args, "from_file", None) is not None:
        fpath = Path(args.from_file)
        if not fpath.is_absolute():
            fpath = root / fpath
        try:
            text = fpath.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            return die(f"需求文件不可读：{args.from_file}（{exc}）")
    else:
        text = args.text or ""
    try:
        result = create_requirement_root(
            root, args.slug, text=text, title=getattr(args, "title", None),
            dry_run=bool(getattr(args, "dry_run", False)),
            refresh_index=not bool(getattr(args, "dry_run", False)))
    except PlanError as exc:
        return die(str(exc))
    if result.get("stripped_header"):
        detail = "；".join(f"{k}={raw!r}" for k, raw in result["stripped_header"])
        print(f"INFO（首部归一化）: 已剥离正文前导重复行：{detail}", file=sys.stderr)
    if result.get("index_warn"):
        print(f"WARN（需求落点）: {result['index_warn']}", file=sys.stderr)
    if args.json:
        payload = {key: result.get(key) for key in
                   ("status", "slug", "requirement_root", "items", "written")}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        action = "预演（未写盘）" if getattr(args, "dry_run", False) else "已创建"
        print(f"atlas workflow requirement @ {result['slug']}  {action}："
              f"{result['requirement_root']}（条目 {result['items']} 条）")
        if not getattr(args, "dry_run", False):
            print("  下一步：补全确认稿并把 **状态** 置为「已确认」，再运行 "
                  f"`atlas workflow plan --unit <ID> --requirement {result['requirement_root']}`")
            print("  （确认稿须区分来源：写明需求方确认证据；实现方自拟的接口/共享层/范围假设"
                  "列「实现方补充假设」表并标「待确认」，先向需求方拍板）")
    return 0


def _solution_root_reject(root: Path, cmd: str) -> int | None:
    if (root / "atlas.solution.yaml").is_file():
        return die(
            f"检测到 solution 根（atlas.solution.yaml）：父仓不执行执行层 `{cmd}`，"
            "不创建父仓 .atlas/tasks；请在成员仓由父级派工："
            "`atlas solution task create --requirement <REQ> --apply`", code=2)
    return None


def _resolve_plan_requirement(root: Path, raw_req: str) -> tuple[Path | None, str | None]:
    """`plan`/`run` 的 `--requirement` 解析：只接受需求落点（RFC-20261222-01）。"""
    req_root, ref_state, ref_candidates = resolve_requirement_argument(root, raw_req)
    if ref_state == "ambiguous":
        return None, ("需求落点引用有歧义（多个候选）："
                      + "、".join(c.as_posix() for c in ref_candidates)
                      + "（请改传完整路径）")
    if req_root is None:
        p = Path(str(raw_req))
        candidate = p if p.is_absolute() else root / p
        if (candidate.is_file() and not candidate.is_symlink()
                and candidate.name != REQUIREMENT_DOC_FILE):
            return None, (
                f"普通文件不再作为需求直填（直填模式已退役）：{raw_req}；"
                f"先用 `atlas workflow requirement --slug <slug> --from-file {raw_req}` "
                "建需求落点并置 **状态**：已确认，再 plan --requirement <落点>")
        ref_text = str(raw_req).strip()
        try:
            assets_rel = load_layout(root).assets_root.resolve().relative_to(
                root.resolve()).as_posix()
            requirement_prefix = f"{assets_rel}/requirements/"
        except (LayoutError, ValueError):
            requirement_prefix = "product/requirements/"
        # 含分隔符 / 路径前缀的引用：解析已试过实体路径与 requirements 根相对形态，
        # 不再挂「直填文本已退役」归因，但保留建落点指引（RFC-20261229-01 子案 F）。
        path_like = (Path(ref_text).is_absolute()
                     or "/" in ref_text or "\\" in ref_text
                     or ref_text.startswith("requirements/")
                     or ref_text.startswith(requirement_prefix))
        if path_like:
            return None, (
                f"需求落点引用无法解析：{raw_req}"
                "（已查：实体路径 / requirements 根相对路径 / 裸 slug / 裸节点 ID）；"
                "先运行 `atlas workflow requirement --slug <slug> --text <文本>` 建需求落点，"
                "置 **状态**：已确认 后再运行 plan --requirement <落点>")
        return None, (
            f"需求落点引用无法解析：{raw_req}（需求直填文本/普通文件通道已退役）；"
            "先运行 `atlas workflow requirement --slug <slug> --text <文本>` 建需求落点，"
            "置 **状态**：已确认 后再运行 plan --requirement <落点>")
    try:
        if resolve_requirement_root(root, req_root) is None:
            return None, (
                f"需求落点路径非法：{req_root}（须位于配置资产根的 requirements/<slug>/）")
    except (LayoutError, OSError) as exc:
        return None, f"需求落点不可读或布局非法：{exc}"
    return req_root, None


_COVERAGE_HINT = "实现后、verify 前补全 coverage-matrix.md 四列证据（空格/UNRESOLVED ⇒ WARN）"


def cmd_plan(args: argparse.Namespace, root: Path) -> int:
    result = _plan(args, root)
    return result if isinstance(result, int) else 0


def _plan(args: argparse.Namespace, root: Path) -> set[str] | int:
    """仅返回本轮实际生成或更新的卡，不把保留的孤儿卡交给 run。"""
    sol_rc = _solution_root_reject(root, "plan")
    if sol_rc is not None:
        return sol_rc
    raw_req = getattr(args, "requirement", None)
    if raw_req is None or not str(raw_req).strip():
        return die(
            "缺少 --requirement <需求落点>：每张任务卡必须从需求落点领取（requirement 模式）；"
            "先运行 `atlas workflow requirement --slug <slug> --text <文本>` 建落点并置 "
            "**状态**：已确认，再 `atlas workflow plan --unit <ID> --requirement <落点>`",
            code=2)
    req_root, req_err = _resolve_plan_requirement(root, str(raw_req))
    if req_err:
        return die(req_err)
    assert req_root is not None
    if "/" not in str(raw_req) and "\\" not in str(raw_req):
        try:
            print(f"需求引用：{raw_req} → "
                  f"{logical_requirement_root_ref(root, req_root)}"
                  "（逻辑 slug 解析，D211）", file=sys.stderr)
        except (LayoutError, OSError):
            pass
    try:
        req_rel = logical_requirement_root_ref(root, req_root)
        req_text = (req_root / REQUIREMENT_DOC_FILE).read_text(encoding="utf-8")
        relation_findings = requirement_relation_findings(root, req_root)
    except (LayoutError, OSError, UnicodeError) as exc:
        return die(f"需求落点不可读或布局非法：{exc}")
    gate = requirement_card_gate(
        root, {"id": args.unit, "requirement_root": req_rel}, phase="plan")
    if not gate["ok"]:
        return die(gate["message"], code=2)
    for finding in relation_findings:
        print(f"WARN（需求落点）: {finding}", file=sys.stderr)
    for finding in requirement_change_package_findings(root, req_root, "plan"):
        print(f"WARN（需求落点）: {finding}", file=sys.stderr)
    # 旧稿未声明域时沿用字段 WARN；已声明空域也要核对零事实声明。
    fields = read_requirement_fields(req_root)
    if (fields.get("状态") in ("已确认", "已拆")
            and fields.get("类型") not in ("缺陷", "跨仓子需求")
            and "affected_domains" in fields and not args.dry_run):
        from _support.fact_writeback import precheck_writeback
        error = precheck_writeback(root, req_rel, _lock_held=getattr(args, "_lock_held", False))
        if error:
            return die(f"{error}。请补齐确认稿后重跑 plan", code=2)

    try:
        split = load_requirement_split(req_root)
    except PlanError as exc:
        return die(str(exc))
    if split is not None and req_rel and re.search(r"[\s#]", req_rel):
        return die(f"拆分声明预填需要无空白且不含 `#` 的逻辑落点路径：{req_rel!r}")

    tasks_dir = _tasks_root(root)
    try:
        existing_tasks = load_tasks(tasks_dir, include_archived=True)
        reserved_archive_ids = {
            t["id"] for t in existing_tasks
            if ARCHIVE_DIR in Path(t["_dir"]).relative_to(tasks_dir).parts
        }
    except PlanError as exc:
        return die(str(exc))
    archive_dir = tasks_dir / ARCHIVE_DIR
    if archive_dir.is_dir():
        for child in archive_dir.iterdir():
            if not child.is_dir():
                continue
            if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", child.name):
                reserved_archive_ids.update(
                    grandchild.name for grandchild in child.iterdir()
                    if grandchild.is_dir())
            else:
                reserved_archive_ids.add(child.name)

    active_children = sorted(
        t["id"] for t in existing_tasks
        if not t.get("_archived")
        and re.fullmatch(rf"{re.escape(args.unit)}-\d+", t["id"]))
    unit_pat = re.compile(rf"^(?:{re.escape(args.unit)}|{re.escape(args.unit)}-\d+)$")
    legacy_blocking = sorted(
        t["id"] for t in existing_tasks
        if not t.get("_archived")
        and Path(t.get("_dir") or "").parent == tasks_dir
        and unit_pat.fullmatch(t["id"])
        and not (isinstance(t.get("requirement_root"), str)
                 and t.get("requirement_root").strip()))
    if legacy_blocking:
        return die(
            "检测到活跃旧直填卡（缺 requirement_root）：" + "、".join(legacy_blocking)
            + "；0.7.0 只保留 requirement 模式，请先运行 "
            "`atlas workflow migrate-legacy --unit <ID> [--apply]` 原地迁移"
            "（solution 成员卡运行 `atlas solution task create --requirement <REQ> --apply`）",
            code=2)

    skipped_acs: list[dict] = []
    explicit_ac_out: list[bool] = []
    try:
        tasks = decompose_requirement(root, req_text, args.unit, split=split,
                                      root_mode=True, skipped_acs=skipped_acs,
                                      explicit_ac_out=explicit_ac_out)
    except PlanError as exc:
        return die(str(exc))

    # 按整批预检，在首次写卡之前拒绝跨需求复用（包括跳过的归档组卡）。
    norm_req = normalize_requirement_ref(root, req_rel)
    new_ids = {t["id"] for t in tasks}
    for existing in existing_tasks:
        if existing["id"] not in new_ids:
            continue
        if existing["id"] in reserved_archive_ids and (split is None or not existing.get("split_group")):
            continue  # 下方给出更具体的归档命名空间 / 旧卡诊断
        owner = normalize_requirement_ref(root, existing.get("requirement_root"))
        if owner != norm_req:
            return die(f"任务 {existing['id']} 的 requirement_root 与本次需求不一致"
                       f"（原为 {owner or '空'}，本次 {norm_req}），请更换 --unit")

    if split is None:
        markers = count_layout_markers(req_text)
        if markers:
            print(f"提示: 需求文本含 {markers} 处排版标记（### / 编号 / 勾选框）；"
                  "如需拆卡，请在本节点写 split.md（表：组 | 条目 | 依赖 | 标题；"
                  "条目只引用本节点 items.md 的 ID）。", file=sys.stderr)
        else:
            print("提示: 如需拆卡，请在本节点写 split.md（表：组 | 条目 | 依赖 | 标题；"
                  "条目只引用本节点 items.md 的 ID）。", file=sys.stderr)
        if active_children:
            print(f"WARN（拆分声明）: 本轮只生成单卡 {args.unit}，既有子卡 "
                  f"{'、'.join(active_children)} 将列为孤儿（默认保留）", file=sys.stderr)
    else:
        others: list[str] = []
        for t in existing_tasks:
            if t.get("_archived"):
                continue
            tid = t["id"]
            if tid in new_ids:
                continue
            if tid == args.unit or re.fullmatch(rf"{re.escape(args.unit)}-\d+", tid):
                continue
            rr = t.get("requirement_root")
            if (isinstance(rr, str) and rr.strip()
                    and normalize_requirement_ref(root, rr) == norm_req):
                others.append(tid)
        if others:
            print("WARN（拆分声明）: 同一需求落点已有其他活跃任务卡："
                  + "、".join(sorted(others)) + "（同一落点请沿用同一 --unit 重跑）",
                  file=sys.stderr)

    archived_by_id = {t["id"]: t for t in existing_tasks if t.get("_archived")}
    archived_skipped: list[str] = []
    if split is not None:
        to_create: list[dict] = []
        for t in tasks:
            tid = t["id"]
            if tid not in reserved_archive_ids:
                to_create.append(t)
                continue
            if tid == args.unit:
                return die(f"任务 ID {tid} 已存在于归档命名空间，禁止重建同 ID 活跃卡")
            arch = archived_by_id.get(tid)
            if arch is None:
                hits: list[str] = []
                if archive_dir.is_dir():
                    for child in sorted(archive_dir.iterdir()):
                        if not child.is_dir():
                            continue
                        if child.name == tid:
                            hits.append(str(child.relative_to(root)))
                        elif re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", child.name) and (child / tid).is_dir():
                            hits.append(str((child / tid).relative_to(root)))
                if len(hits) == 1:
                    return die(f"归档卡 {tid} 缺 task.json（{hits[0]}）："
                               "status --all 看不到该目录；请先修归档区或换 --unit")
                if len(hits) > 1:
                    return die(f"归档卡 {tid} 在归档区多命中：{'、'.join(hits)}；请先清理重复目录")
                return die(f"归档卡 {tid} 缺失/不可读；请先修归档区或换 --unit")
            arch_group = arch.get("split_group")
            if not arch_group:
                return die(f"归档卡 {tid} 缺 split_group（已废清单通道归档产物）；"
                           "请换 --unit 或该 unit 不再拆卡")
            if arch_group != t.get("split_group"):
                return die(f"归档卡 {tid} 属组 {arch_group!r}，本轮该位置是组 "
                           f"{t.get('split_group')!r}；split.md 发生重排/插组，请恢复组序")
            if arch.get("split_entries") != t.get("split_entries"):
                print(f"WARN（拆分声明）: 归档卡 {tid} 的 split_entries 与本轮不同，"
                      "保持跳过（归档卡不可改，条目变更不重投）", file=sys.stderr)
            else:
                print(f"WARN（拆分声明）: {tid} 已归档，跳过重建", file=sys.stderr)
            archived_skipped.append(tid)
        if tasks and not to_create:
            return die("本轮产出 0 卡（全部组已归档）")
    else:
        for t in tasks:
            if t["id"] in reserved_archive_ids:
                return die(f"任务 ID {t['id']} 已存在于归档命名空间，禁止重建同 ID 活跃卡")
        to_create = tasks

    if explicit_ac_out and explicit_ac_out[0]:
        # 显式 AC 声明重跑保护（RFC-20261231-03 子案 H）：比现有同卡少任何已认领项
        # 即拒绝覆盖并保留原卡（防止声明缩水缩小 finish 的 E2E 红门范围）。
        # 边界：声明行缺失/被删除时按「无字段走旧行为」处理（旧启发式路径不触发本保护；
        # 既有卡不自动迁移，声明丢失须人工核对）。
        active_by_id = {t["id"]: t for t in existing_tasks if not t.get("_archived")}
        for t in to_create:
            prev = active_by_id.get(t["id"])
            if prev is None or not isinstance(prev.get("acs"), list):
                continue
            old_acs = [str(a) for a in prev["acs"]]
            new_acs = [str(a) for a in (t.get("acs") or [])]
            new_set = set(new_acs)
            missing = [ac for ac in old_acs if ac not in new_set]
            if missing:
                return die(
                    f"任务卡 {t['id']} 重跑将减少已认领 AC（既有："
                    f"{'、'.join(old_acs)}；本次：{'、'.join(new_acs) or '无'}；"
                    f"缺少：{'、'.join(missing)}）：拒绝覆盖并保留原卡；"
                    "请核对显式声明，按既有变更流程处理后再重跑", code=2)

    item_ids = requirement_item_ids(req_root) if not args.dry_run and split is None else None
    created: list[dict] = []
    for t in to_create:
        paths = [str(p) for p in (getattr(args, "paths", None) or []) if str(p).strip()]
        if paths:
            t["paths"] = paths
        details = requirement_pointer_text(req_rel)
        if t.get("split_group"):
            details += f"\n> 拆分声明组：{t['split_group']}（{t['title']}）"
        t["details"] = details
        t_dir = tasks_dir / t["id"]
        if not args.dry_run:
            write_task_card(t_dir, t, requirement_root_rel=req_rel,
                            requirement_item_ids=item_ids)
        created.append({"id": t["id"], "title": t["title"],
                        "dir": str(t_dir.relative_to(root))})

    orphans: list[str] = []
    if not args.dry_run:
        orphans = _prune_orphan_cards(
            tasks_dir, args.unit, {t["id"] for t in created},
            enabled=bool(getattr(args, "prune_orphans", False)),
            requirement_root=req_rel)
        index_warn = write_requirements_index(root)
        if index_warn:
            print(f"WARN（需求落点）: {index_warn}", file=sys.stderr)

    if args.json:
        payload: dict = {"status": "ok", "unit": args.unit, "tasks": created,
                         "split_source": ("split_file" if split is not None
                                          else "requirement"),
                         "orphans": orphans, "archived_skipped": archived_skipped,
                         # 被判为不变声明、未认领的 AC 提及（RFC-20261229-01 子案 D-2）
                         "skipped_acs": skipped_acs,
                         "requirement": requirement_change_package_summary(root, req_root)}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"atlas workflow plan @ {args.unit}   生成 {len(created)} 个工作单元：")
        for item in created:
            print(f"  - [{item['id']}] {item['title']} -> {item['dir']}")
        if split is not None:
            print(f"  落点模式（拆分声明）：已按 {req_rel}/split.md 生成/更新组卡；"
                  "requirement-items.md 已预填领取引用表，开工前确认本卡分工")
        else:
            print(f"  落点模式：本节点条目在 {req_rel}/items.md"
                  "（需求变更节点收口时并入所属 base items.md；base 是该需求唯一最新事实）；"
                  "单卡首次默认全领，重跑保留已有领取表。部分领取或新增条目时，"
                  "请同步核对 requirement-items.md 和 coverage-matrix.md")
        print(f"  {_COVERAGE_HINT}")
        print(f"  {format_requirement_change_package_summary(requirement_change_package_summary(root, req_root))}")
    return {item["id"] for item in created}


_REQ_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_RESERVED_REQ_SLUGS = {"archive", "changes", "bugs"}


def _prd_section1_body(text: str) -> tuple[str | None, str | None]:
    lines = text.splitlines()
    try:
        prose = strip_fences(text, require_closed=True).split("\n")
    except ValueError as exc:
        return None, str(exc)
    hits = [i for i, line in enumerate(prose)
            if re.match(r"^ {0,3}##\s+1\.\s*任务背景与目标\s*$", line)]
    if len(hits) != 1:
        return None, f"prd.md §1 定位失败（`## 1. 任务背景与目标` 命中 {len(hits)} 次）"
    start = hits[0] + 1
    end = len(lines)
    for i in range(start, len(lines)):
        if re.match(r"^ {0,3}##\s", prose[i]):
            end = i
            break
    return "\n".join(lines[start:end]), None


_LINK_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_LINK_START_RE = re.compile(
    r"(?P<ref>^ {0,3}\[(?:\\.|[^\]\\])+\]:[ \t]*)|(?<!\\)\[(?:\\.|[^\]\\])*\]\([ \t]*")
_INLINE_CODE_RE = re.compile(r"(?<![\\`])(`+)(?!`).+?(?<!`)\1(?!`)", re.S)


def _migration_prose(body: str) -> list[str]:
    """按段落遮蔽配对的行内代码；保留行号与列偏移，实际改写仍切原文。"""
    lines = strip_fences(body).split("\n")
    prose = "\n".join(line if line.strip() else "" for line in lines)

    def mask(match: re.Match[str]) -> str:
        return re.sub(r"[^\n]", "`", match[0])

    masked = "\n\n".join(_INLINE_CODE_RE.sub(mask, p) for p in prose.split("\n\n"))
    return ["" if line.startswith(("    ", "\t")) else line for line in masked.split("\n")]


def _link_destination(line: str, start: int, reference: bool) -> tuple[int, int] | None:
    """只定位目的地址，保留尖括号、标题和原有空白。裸地址允许成对或转义括号。"""
    angle = line.startswith("<", start)
    start += int(angle)
    pos, depth = start, 0
    while pos < len(line):
        ch = line[pos]
        if ch == "\\":
            pos += 2
            continue
        if angle:
            if ch == ">":
                break
        elif ch.isspace() or (ch == ")" and not depth):
            break
        elif ch in "()":
            depth += 1 if ch == "(" else -1
        pos += 1
    if depth or (angle and not line.startswith(">", pos)):
        return None
    rest = line[pos + int(angle):].lstrip()
    if not reference and not rest.startswith((")", '"', "'", "(")):
        return None
    return start, pos


def _rewrite_migration_body(body: str, *, card_dir: Path, target_dir: Path, root: Path,
                            work_files: dict[str, bytes], report: dict,
                            document: str = "prd.md") -> str:
    """按每份文档各自的旧、新目录重定位仓内链接，复制的 work/ 文件优先指向副本。"""
    source = (card_dir / document).parent
    dest = (target_dir / document).parent
    card_res, target_res, root_res = card_dir.resolve(), target_dir.resolve(), root.resolve()

    def warn(link: str, reason: str) -> None:
        report["warn"].append({"link": link, "reason": reason, "source": document, "line": line_no})

    def transform(raw: str) -> str:
        if not raw or raw.startswith(("#", "?", "/")) or _LINK_SCHEME_RE.match(raw):
            return raw
        path_part = re.split(r"(?<!\\)[?#]", raw, maxsplit=1)[0]
        try:
            decoded = unquote(re.sub(r"\\([\\() #?<>])", r"\1", path_part), errors="strict")
            candidate = (source / decoded).resolve()
            if not candidate.is_relative_to(root_res):
                warn(raw, "指向项目根外")
                return raw
            if not candidate.exists():
                warn(raw, "目标不存在")
                return raw
            if candidate.is_relative_to(card_res):
                rel = candidate.relative_to(card_res).as_posix()
                if rel in work_files or (candidate.is_dir() and any(k.startswith(rel + "/") for k in work_files)):
                    report["copied"].append(rel)
                    candidate = target_res / rel
                else:
                    warn(raw, "目标未复制，仍依赖旧卡文件，归档后请复核")
            if (dest / decoded).resolve() == candidate:
                return raw
            path = Path(os.path.relpath(candidate, dest.resolve())).as_posix()
        except (OSError, RuntimeError, ValueError) as exc:
            warn(raw, f"目标无法解析：{exc}")
            return raw
        rewritten = quote(path, safe="/-._~") + raw[len(path_part):]
        report["rewritten"].append({"source": document, "line": line_no, "from": raw, "to": rewritten})
        return rewritten

    out = []
    visible = _migration_prose(body)
    continuation = False
    for line_no, line in enumerate(body.splitlines(keepends=True), 1):
        if continuation:
            continuation = False
            start = len(line) - len(line.lstrip(" \t"))
            if visible[line_no - 1].strip():
                span = _link_destination(line, start, True)
                if span and span[0] < span[1]:
                    lo, hi = span
                    out.append(line[:lo] + transform(line[lo:hi]) + line[hi:])
                    continue
            warn(line.strip(), "无法安全识别引用式链接的续行，请人工核对")
        cursor = 0
        for match in _LINK_START_RE.finditer(visible[line_no - 1]):
            if match.start() < cursor:
                continue
            if match.group("ref") and not line[match.end():].strip():
                continuation = True
                continue
            span = _link_destination(line, match.end(), match.group("ref") is not None)
            if span is None:
                warn(line[match.start():].strip(), "无法安全识别链接目标，请人工核对")
                continue
            start, end = span
            out.extend((line[cursor:start], transform(line[start:end])))
            cursor = end
        out.append(line[cursor:])
    return "".join(out)


def _migration_work_files(card_dir: Path) -> tuple[dict[str, bytes], list[dict]]:
    """旧卡 work/ 下随正文复制到新落点的文件（键 = 相对新落点路径 `work/...`）。"""
    work = card_dir / "work"
    files: dict[str, bytes] = {}
    warn: list[dict] = []
    if not work.exists() and not work.is_symlink():
        return files, warn
    if work.is_symlink() or not work.is_dir():
        return files, [{"link": "work/", "reason": "不是普通目录，未随正文复制"}]
    for path in sorted(work.rglob("*")):
        rel = path.relative_to(card_dir).as_posix()
        if path.is_symlink():
            warn.append({"link": rel, "reason": "符号链接，未复制"})
            continue
        if path.is_dir():
            continue
        try:
            files[rel] = path.read_bytes()
        except OSError as exc:
            warn.append({"link": rel, "reason": f"读取失败：{exc}"})
    return files, warn


def _legacy_items_for_card(card_dir: Path, body: str, title: str) -> tuple[list[dict] | None, bool, bool, str | None]:
    """读旧卡 `requirement-items.md` 直填四列表；返回 (items, exempt, generated, error)。"""
    old_path = card_dir / REQUIREMENT_ITEMS_FILE
    raw = None
    if old_path.is_file() and not old_path.is_symlink():
        try:
            raw = old_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return None, False, False, f"旧 {REQUIREMENT_ITEMS_FILE} 不可读：{exc}"
    if raw is not None:
        for line in raw.splitlines():
            s = line.strip()
            if s.startswith(">"):
                continue
            if s in ("无外部需求原件", "`无外部需求原件`"):
                return [], True, False, None
            if "条目总数" in s and "0" in s and "无外部需求原件" in s:
                return [], True, False, None
        lines = raw.splitlines()
        header_idx = None
        for idx, line in enumerate(lines):
            s = line.strip()
            if not s.startswith("|"):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if any("原文" in c for c in cells):
                header_idx = idx
                break
        if header_idx is not None:
            j = header_idx + 1
            if j < len(lines):
                sep = ([c.strip() for c in lines[j].strip().strip("|").split("|")]
                       if lines[j].strip().startswith("|") else [])
                if sep and all(re.fullmatch(r":?-{1,}:?", c or "") and "-" in (c or "") for c in sep):
                    j += 1
            rows: list[dict] = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if len(cells) != 4:
                    return None, False, False, (
                        f"旧 {REQUIREMENT_ITEMS_FILE} 第 {j + 1} 行列数≠4"
                        "（原文含未转义 `|` 或畸形表）；不猜改")
                if all(re.fullmatch(r":?-{1,}:?", c or "") and "-" in (c or "") for c in cells):
                    j += 1
                    continue
                rid = cells[0].strip()
                if re.fullmatch(r"R-\d{2,3}", rid) is None:
                    return None, False, False, (
                        f"旧 {REQUIREMENT_ITEMS_FILE} 第 {j + 1} 行条目 ID 非法：{rid!r}"
                        "（须匹配 R-\\d{2,3}）；不猜改")
                orig = cells[3].strip()
                if "|" in orig:
                    return None, False, False, (
                        f"旧 {REQUIREMENT_ITEMS_FILE} 第 {j + 1} 行原文含未转义 `|`")
                rows.append({"id": rid, "page": cells[1].strip() or "—",
                             "section": cells[2].strip() or "—", "text": orig})
                j += 1
            if rows:
                m = re.search(r"^条目总数[：:]\s*(\d+)", raw, re.M)
                if m and int(m.group(1)) != len(rows):
                    return None, False, False, (
                        f"旧 {REQUIREMENT_ITEMS_FILE} 条目总数 {m.group(1)} 与数据行 {len(rows)} 不一致")
                return rows, False, False, None
    source = (body or "").strip() or (title or "").strip()
    if not source:
        return None, False, False, "无外部需求表且正文/标题为空，无法生成 R-01"
    source = " ".join(source.splitlines()).strip()
    if "|" in source:
        return None, False, False, "生成的 R-01 原文含未转义 `|`（拒绝写表）"
    return ([{"id": "R-01", "page": "—", "section": "—", "text": source}],
            False, True, None)


def _render_claim_table_migrated(title: str, req_rel: str, items: list[dict], exempt: bool) -> str:
    lines = [
        f"# 需求条目领取表 — {title}",
        "",
        f"> 落点模式（RFC-20261122-03）：本节点条目在 `{req_rel}/items.md`（需求变更节点收口时并入所属 base 的 items.md；base 是该需求唯一最新事实）；"
        "本卡**不复制正文**，只写领取引用行。",
        "> `ID` = 落点条目 ID（如 `R-01`）；`来源` = `<落点路径>#<落点ID>`（项目根相对 POSIX 路径）。",
        "> 条目↔卡允许共担（同一条目跨卡实现合法），覆盖性由 `atlas workflow verify` 跨卡对账。",
        "> 本卡确不承接需求条目时：① 把计数行改为 `领取条目数：0（本卡不承接需求条目）`；"
        "② 删掉全部领取行；③ 同步删掉 coverage-matrix.md 对应行。",
        "",
        "| ID | 来源 |",
        "|---|---|",
    ]
    for item in items:
        lines.append(f"| {item['id']} | {req_rel}#{item['id']} |")
    lines.append("")
    if exempt or not items:
        lines.append(f"领取条目数：0（本卡{CLAIM_NONE_MARKER}）")
    else:
        lines.append(f"领取条目数：{len(items)}")
    lines.append("")
    return "\n".join(lines)


def _write_migrated_card_files(card_dir: Path, meta: dict, req_rel: str,
                               items: list[dict], exempt: bool, generated: bool,
                               title: str) -> None:
    task_json = card_dir / "task.json"
    prd_path = card_dir / "prd.md"
    items_path = card_dir / REQUIREMENT_ITEMS_FILE
    legacy_path = card_dir / "requirement-items.legacy.md"
    matrix_path = card_dir / COVERAGE_MATRIX_FILE
    backups = {
        task_json: task_json.read_bytes() if task_json.is_file() else None,
        prd_path: prd_path.read_bytes() if prd_path.is_file() else None,
        items_path: items_path.read_bytes() if items_path.is_file() else None,
        matrix_path: matrix_path.read_bytes() if matrix_path.is_file() else None,
        legacy_path: legacy_path.read_bytes() if legacy_path.is_file() else None,
    }
    try:
        new_meta = dict(meta)
        new_meta["requirement_root"] = req_rel
        atomic_write_json(task_json, new_meta)
        task_view = {
            "id": meta.get("id") or card_dir.name,
            "title": title,
            "depends_on": meta.get("depends_on") or [],
            "affected_domains": meta.get("affected_domains") or [],
            "acs": meta.get("acs") or [],
            "details": requirement_pointer_text(req_rel),
        }
        if prd_path.is_file():
            existing_prd = prd_path.read_bytes().decode("utf-8")
            prd_path.write_bytes(update_prd_markdown(existing_prd, task_view).encode("utf-8"))
        else:
            prd_path.write_text(render_prd_markdown(task_view), encoding="utf-8")
        old_items_text = None
        if items_path.is_file() and not items_path.is_symlink():
            try:
                old_items_text = items_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                old_items_text = None
        is_claim_old = bool(old_items_text and re.search(
            r"^\s*\|\s*ID\s*\|\s*来源\s*\|", old_items_text, re.M))
        if old_items_text is not None and not is_claim_old and not legacy_path.exists():
            legacy_path.write_text(old_items_text, encoding="utf-8")
        items_path.write_text(
            _render_claim_table_migrated(title, req_rel, items, exempt), encoding="utf-8")
        if not matrix_path.exists():
            write_coverage_matrix(card_dir, task_view)
        if generated:
            text = matrix_path.read_text(encoding="utf-8", errors="replace")
            for item in items:
                iid = item["id"]
                if re.search(rf"^\|\s*{re.escape(iid)}\s*\|", text, re.M):
                    continue
                if not text.endswith("\n"):
                    text += "\n"
                text += f"| {iid} |  |  |  |  |\n"
            matrix_path.write_text(text, encoding="utf-8")
    except Exception:
        for path, data in backups.items():
            try:
                if data is None:
                    if path.exists():
                        path.unlink()
                else:
                    path.write_bytes(data)
            except OSError:
                pass
        raise


def _migrate_one_card(root: Path, card_dir: Path, meta: dict, *,
                      slug: str, override_text: str | None, apply: bool) -> dict:
    unit = card_dir.name
    base_result = {"unit": unit, "slug": slug, "requirement_root": None}

    def result(status: str, message: str = "", *, req_rel: str | None = None,
               items: int = 0, exempt: bool = False,
               generated: bool = False, links: dict | None = None) -> dict:
        out = dict(base_result)
        out.update({"status": status, "message": message,
                    "requirement_root": req_rel, "items": items,
                    "exempt": exempt, "generated": generated,
                    "links": links or {"rewritten": [], "copied": [], "warn": []}})
        return out

    raw_root = meta.get("requirement_root")
    if isinstance(raw_root, str) and raw_root.strip():
        try:
            resolved = resolve_requirement_root(root, raw_root)
        except (LayoutError, OSError):
            resolved = None
        if resolved is not None:
            return result("skipped", "已有合法 requirement_root，跳过",
                          req_rel=str(raw_root).strip())
        return result("error",
                      f"卡已有 requirement_root 但不可解析：{raw_root!r}；拒绝覆盖，请人工处理")
    nested = meta.get("meta") if isinstance(meta.get("meta"), dict) else {}
    if nested.get("solution"):
        return result(
            "error",
            "该卡是旧跨仓成员卡，请运行 `atlas solution task create --requirement "
            f"{nested.get('requirement') or '<REQ>'} --apply` 迁移")
    if _REQ_SLUG_RE.fullmatch(slug) is None or slug in _RESERVED_REQ_SLUGS:
        return result("error", f"落点 slug 非法或为保留名：{slug!r}")
    title = str(meta.get("title") or unit).strip() or unit
    prd_path = card_dir / "prd.md"
    if prd_path.is_symlink():
        return result("error", "prd.md 为符号链接，拒绝改写")
    if override_text is not None:
        if prd_path.is_file():
            try:
                strip_fences(prd_path.read_text(encoding="utf-8"), require_closed=True)
            except (OSError, ValueError) as exc:
                return result("error", f"无法安全更新 prd.md：{exc}")
        body = override_text
    else:
        if not prd_path.is_file():
            return result("error", "缺 prd.md，无法取 §1 正文（可用 --text/--from-file 覆盖）")
        try:
            prd_text = prd_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return result("error", f"prd.md 不可读：{exc}")
        section, err = _prd_section1_body(prd_text)
        if err:
            return result("error", err if "围栏" in err else err + "（可用 --text/--from-file 覆盖）")
        body = section or ""
    # 首行缩进决定 Markdown 代码块语义，只移除正文外围空行。
    body = body.strip("\r\n")
    if not body.strip():
        body = title
    if not body:
        return result("error", "正文为空且 title 为空")
    items, exempt, generated, item_err = _legacy_items_for_card(card_dir, body, title)
    if item_err:
        return result("error", item_err)
    assert items is not None
    try:
        base = _requirements_base(root)
    except (LayoutError, OSError) as exc:
        return result("error", f"需求落点布局不可读：{exc}")
    target = base / slug
    req_rel = target.relative_to(root).as_posix()
    link_report: dict = {"rewritten": [], "copied": [], "warn": []}
    work_files: dict[str, bytes] = {}
    body_for_doc = body
    if override_text is None:
        work_files, work_warn = _migration_work_files(card_dir)
        link_report["warn"].extend(work_warn)
        body_for_doc = _rewrite_migration_body(
            body, card_dir=card_dir, target_dir=target, root=root,
            work_files=work_files, report=link_report)
        for rel, raw in work_files.items():
            if Path(rel).suffix.lower() not in (".md", ".markdown"):
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                link_report["warn"].append({"link": rel, "reason": "非 UTF-8 文档，原样复制，链接需人工复核"})
                continue
            work_files[rel] = _rewrite_migration_body(
                text, card_dir=card_dir, target_dir=target, root=root,
                work_files=work_files, report=link_report, document=rel).encode("utf-8")
        link_report["copied"] = sorted(set(link_report["copied"]))
    doc_text = render_requirement_doc(kind="初始需求", status="候选", title=title, body=body_for_doc)
    items_text = render_requirement_items_md(items)
    root_action = "create"
    if target.is_symlink():
        return result("error", f"目标落点 {req_rel} 是 symlink；拒绝写入")
    try:
        collisions = _archived_slug_collisions(base, slug)
    except (LayoutError, OSError) as exc:
        return result("error", f"归档区不可读：{exc}")
    if collisions:
        return result("error", "落点 slug 与归档同名（slug 不复用）："
                      + "、".join(c.relative_to(root).as_posix() for c in collisions))
    if target.exists():
        if not target.is_dir():
            return result("error", f"目标落点 {req_rel} 已存在但不是目录；拒绝覆写")
        fields = read_requirement_fields(target)
        kind = fields.get("类型") or "初始需求"
        doc_ok = ((target / REQUIREMENT_DOC_FILE).is_file()
                  and not (target / REQUIREMENT_DOC_FILE).is_symlink()
                  and (target / REQUIREMENT_DOC_FILE).read_bytes() == doc_text.encode("utf-8"))
        items_ok = ((target / "items.md").is_file()
                    and not (target / "items.md").is_symlink()
                    and (target / "items.md").read_bytes() == items_text.encode("utf-8"))
        work_conflict = [
            rel for rel, data in work_files.items()
            if (target / rel).exists() and (
                (target / rel).is_symlink() or not (target / rel).is_file()
                or (target / rel).read_bytes() != data)]
        if (not _valid_requirement_dir(target, base, slug) or kind != "初始需求"
                or not doc_ok or not items_ok or work_conflict):
            return result("error",
                          f"目标落点 {req_rel} 已存在且内容不一致或非法；拒绝覆写，请手工处理",
                          links=link_report)
        root_action = "repair"
    if not apply:
        status = "repaired" if root_action == "repair" else "created"
        return result(status, f"可迁移（dry-run：条目 {len(items)} 条"
                      + ("，豁免" if exempt else "") + ("，生成 R-01" if generated else "") + "）",
                      req_rel=req_rel, items=len(items), exempt=exempt, generated=generated,
                      links=link_report)
    try:
        if root_action == "create":
            write_requirement_root_files(root, slug, doc_text, items_text, extra_files=work_files)
        else:
            for rel, data in work_files.items():
                dest = target / rel
                if dest.exists():
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
    except PlanError as exc:
        return result("error", f"落点创建失败：{exc}", links=link_report)
    try:
        _write_migrated_card_files(card_dir, meta, req_rel, items, exempt, generated, title)
    except Exception as exc:  # noqa: BLE001
        return result("partial",
                      f"落点已就绪但卡写失败（已回滚卡文件）：{exc}；重跑本命令按 repair 收敛",
                      req_rel=req_rel, items=len(items), exempt=exempt, generated=generated,
                      links=link_report)
    status = "repaired" if root_action == "repair" else "created"
    return result(status, "迁移完成（落点状态=候选：补确认稿并置 已确认 后 plan/verify/finish 生效）",
                  req_rel=req_rel, items=len(items), exempt=exempt, generated=generated,
                  links=link_report)


def cmd_migrate_legacy(args: argparse.Namespace, root: Path) -> int:
    """一次性迁移旧活跃直填卡（RFC-20261222-01 §2.1.2）：默认 dry-run，--apply 才写。"""
    if getattr(args, "apply", False) and getattr(args, "dry_run", False):
        return die("--apply 与 --dry-run 不能同时使用", code=2)
    unit = getattr(args, "unit", None)
    migrate_all = bool(getattr(args, "all", False))
    slug = getattr(args, "slug", None)
    text = getattr(args, "text", None)
    from_file = getattr(args, "from_file", None)
    if bool(unit) == migrate_all:
        return die("--unit 与 --all 必须二选一", code=2)
    if migrate_all and (slug or text is not None or from_file is not None):
        return die("--all 禁止与 --slug / --text / --from-file / --unit 同用", code=2)
    if slug and not unit:
        return die("--slug 只能与 --unit 同用", code=2)
    if text is not None and from_file is not None:
        return die("--text 与 --from-file 互斥", code=2)
    if unit and not UNIT_RE.fullmatch(unit):
        return die(f"非法 --unit 形态：{unit!r}", code=2)
    override_text: str | None = None
    if from_file is not None:
        fpath = Path(from_file)
        if not fpath.is_absolute():
            fpath = root / fpath
        try:
            override_text = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return die(f"需求文件不可读：{from_file}（{exc}）")
    elif text is not None:
        override_text = text
    apply = bool(getattr(args, "apply", False)) and not bool(getattr(args, "dry_run", False))
    tasks_dir = _tasks_root(root)
    if unit:
        active = tasks_dir / unit
        task_file = active / "task.json"
        if not task_file.is_file():
            archived = sorted(tasks_dir.glob(f"archive/*/{unit}/task.json"))
            if archived:
                payload = {"status": "skipped", "unit": unit,
                           "slug": slug or unit, "requirement_root": None,
                           "message": "已归档旧卡跳过（历史证据不参与判据）",
                           "items": 0, "exempt": False, "generated": False}
                if args.json:
                    print(json.dumps(payload, ensure_ascii=False, indent=2))
                else:
                    print(f"atlas workflow migrate-legacy @ {unit}  SKIP（已归档旧卡跳过）")
                return 0
            return die(f"未找到活跃任务卡 {unit}", code=2)
        try:
            meta = json.loads(task_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            return die(f"任务卡损坏或不可读：{task_file}（{exc}）", code=2)
        if not isinstance(meta, dict):
            return die(f"任务卡格式非法：{task_file}", code=2)
        res = _migrate_one_card(root, active, meta,
                                slug=slug or unit, override_text=override_text,
                                apply=apply)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"atlas workflow migrate-legacy @ {unit}  [{res['status']}] {res['message']}")
            if res.get("requirement_root"):
                print(f"  落点：{res['requirement_root']}（条目 {res['items']} 条）")
            if apply and res["status"] in ("created", "repaired"):
                print("  下一步：补全确认稿并把 **状态** 置为「已确认」，再运行 plan/verify/finish")
                print("  （确认稿须区分来源：写明需求方确认证据；实现方自拟的接口/共享层/范围假设"
                      "列「实现方补充假设」表并标「待确认」，先向需求方拍板）")
        return 0 if res["status"] in ("created", "repaired", "skipped") else 2
    results: list[dict] = []
    if tasks_dir.is_dir():
        for child in sorted(tasks_dir.iterdir()):
            if not child.is_dir() or child.name == ARCHIVE_DIR:
                continue
            task_file = child / "task.json"
            if not task_file.is_file():
                continue
            try:
                meta = json.loads(task_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                results.append({"unit": child.name, "slug": child.name,
                                "requirement_root": None, "status": "error",
                                "message": f"任务卡损坏或不可读：{exc}",
                                "items": 0, "exempt": False, "generated": False})
                continue
            if not isinstance(meta, dict):
                results.append({"unit": child.name, "slug": child.name,
                                "requirement_root": None, "status": "error",
                                "message": "任务卡格式非法",
                                "items": 0, "exempt": False, "generated": False})
                continue
            try:
                res = _migrate_one_card(root, child, meta, slug=child.name,
                                        override_text=None, apply=apply)
            except Exception as exc:  # noqa: BLE001 - 逐卡独立，单卡失败继续
                res = {"unit": child.name, "slug": child.name,
                       "requirement_root": None, "status": "error",
                       "message": f"{type(exc).__name__}: {exc}",
                       "items": 0, "exempt": False, "generated": False}
            results.append(res)
    bad = [r for r in results if r["status"] in ("error", "partial")]
    overall = "error" if bad else "ok"
    if args.json:
        print(json.dumps({"status": overall, "apply": apply, "results": results},
                         ensure_ascii=False, indent=2))
    else:
        print(f"atlas workflow migrate-legacy --all（{'apply' if apply else 'dry-run'}）："
              f"{len(results)} 张卡，{len(bad)} 张失败")
        for r in results:
            print(f"  [{r['status']}] {r['unit']} -> {r.get('requirement_root') or '—'}"
                  f"：{r['message']}")
    return 2 if bad else 0


def cmd_dispatch(args: argparse.Namespace, root: Path) -> int:
    result = _dispatch(args, root)
    return 0 if isinstance(result, str) else result


def _dispatch(args: argparse.Namespace, root: Path, *,
              planned_ids: set[str] | None = None) -> str | int:
    """派工成功时返回实际卡号；没有派工时返回 CLI 退出码。"""
    tasks_dir = _read_tasks_root(root)
    # 显式 --unit 时连归档一起查：已 completed 的任务要给出「已完成」而不是「未找到」。
    all_tasks = load_tasks(tasks_dir, include_archived=bool(args.unit))
    if not all_tasks:
        return die(f"未找到任何任务卡（可在 {tasks_dir} 先运行 atlas workflow plan）")

    target_task = None
    if args.unit:
        candidates = [t for t in all_tasks if planned_ids is None or t["id"] in planned_ids]
        base_task = next((t for t in candidates if t["id"] == args.unit), None)
        group = sorted(
            (t for t in candidates
             if not t.get("_archived")
             and re.fullmatch(rf"{re.escape(args.unit)}-\d+", t["id"])),
            key=lambda t: t["id"])
        if group:
            group_roots = {normalize_requirement_ref(root, t.get("requirement_root") or "")
                           for t in group}
            if len(group_roots) > 1:
                return die(f"unit {args.unit} 的活跃组卡属于不同 requirement_root，请指定具体卡号")
            if base_task is not None and not base_task.get("_archived"):
                base_root = normalize_requirement_ref(
                    root, base_task.get("requirement_root") or "")
                if len(group_roots | {base_root}) > 1:
                    return die(
                        f"unit {args.unit} 同时存在活跃组卡与 base 卡且 requirement_root 不同"
                        f"（base={base_root or '空'}；组={'、'.join(sorted(r or '空' for r in group_roots))}）")
            completed_ids = {t["id"] for t in all_tasks if t.get("status") == "completed"}
            target_task = first_runnable(group, completed_ids)
        else:
            target_task = base_task
        if not target_task:
            return die(f"未找到指定任务 {args.unit}（或其可执行子任务）")
        status = target_task.get("status", "todo")
        if status == "completed":
            return die(f"任务 {target_task['id']} 已 completed，不能重复派发")
        if status not in ("todo", "in_progress"):
            return die(f"任务 {target_task['id']} 状态为 {status}，不可派发")
        completed_ids = {t["id"] for t in all_tasks if t.get("status") == "completed"}
        missing = [d for d in (target_task.get("depends_on") or []) if d not in completed_ids]
        if missing:
            return die(f"任务 {target_task['id']} 的前置依赖未完成：{', '.join(missing)}")
    else:
        target_task = get_next_runnable_task(tasks_dir)
        if not target_task:
            print("所有任务已完成或前置依赖未满足，无可分发任务。")
            return 0

    if args.dry_run:
        print(f"$ # 将为任务 {target_task['id']} 组装最小上下文并生成 dispatch.md (dry-run)")
        return 0

    try:
        disp_file = dispatch_task(root, target_task, scope_paths=getattr(args, "paths", None))
    except DispatchError as exc:
        return die(str(exc))

    snapshot: dict = {}
    snap_path = Path(disp_file).parent / "prediction-snapshot.json"
    if snap_path.is_file():
        try:
            snapshot = json.loads(snap_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            snapshot = {}
    if args.json:
        payload = {"status": "ok", "unit": target_task["id"], "dispatch": str(disp_file)}
        if snapshot:
            payload["prediction_status"] = snapshot.get("status")
            payload["prediction_id"] = snapshot.get("prediction_id")
            payload["prediction_reason"] = snapshot.get("reason")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"atlas workflow dispatch @ {target_task['id']} [in_progress]")
        print(f"  派工单就绪：{disp_file.relative_to(root)}")
        if snapshot.get("status") == "ready":
            print(f"  预测快照：ready（prediction {snapshot.get('prediction_id')}"
                  f" @ {str(snapshot.get('base_commit'))[:12]}）")
        elif snapshot:
            print(f"  预测快照：{snapshot.get('status')}（{snapshot.get('reason', '')}）"
                  "——本次不冻结预测，finish 将记 SKIP")
        print(f"  请依据派工单实现代码，完成后暂存并运行 `atlas workflow verify --unit {target_task['id']}`")
        if (Path(disp_file).parent / REQUIREMENT_ITEMS_FILE).is_file():
            if target_task.get("split_group"):
                print(f"  开工前确认分工：卡 requirement-items.md 已按 split.md 预填；{_COVERAGE_HINT}")
            elif target_task.get("requirement_root"):
                print(f"  开工前：核对卡上 requirement-items.md 的领取引用行"
                      f"（来源 = {target_task['requirement_root']}#<ID>，RFC-20261122-03）；"
                      f"{_COVERAGE_HINT}")
            else:
                print("  开工前：本卡缺 requirement_root（旧直填卡）——先运行 "
                      f"`atlas workflow migrate-legacy --unit {target_task['id']} --apply` 迁移，"
                      f"再按 requirement 模式领取条目；{_COVERAGE_HINT}")
    return target_task["id"]


def cmd_context(args: argparse.Namespace, root: Path) -> int:
    """只读查询：按文件路径打印命中的结构规范，不写盘、不改状态。"""
    scope = [str(p) for p in (args.paths or []) if str(p).strip()]
    domains: list[str] = []

    if not scope:
        if not args.unit:
            return die("至少提供 --paths 或 --unit")
        tasks_dir = _read_tasks_root(root)
        task = next((t for t in load_tasks(tasks_dir) if t["id"] == args.unit), None)
        if not task:
            return die(f"未找到任务卡 {args.unit}")
        if isinstance(task.get("paths"), list):
            scope = [str(p) for p in task["paths"] if str(p).strip()]
        raw_domains = task.get("affected_domains")
        if isinstance(raw_domains, str):
            raw_domains = [raw_domains]
        domains = [str(d) for d in (raw_domains or []) if str(d).strip()]

    specs = select_specs(root, paths=scope or None, domains=domains)

    if args.json:
        print(json.dumps({
            "paths": scope,
            "specs": [{"rel": s["rel"], "paths": s["paths"]} for s in specs],
        }, ensure_ascii=False, indent=2))
        return 0

    print("只读预览：未写盘、未改状态；正式开工请用 `atlas workflow dispatch`。")
    print()
    print(render_specs(specs, scope_paths=scope, domains=domains))
    return 0


def _next_review_round(root: Path, unit: str) -> int:
    """同 (unit, round) 的 findings 不得覆盖（骨架 §4）：按已有轮次自动递增。

    轮号按日重置（只扫当日目录）；RFC-20261122-02 起走 `_support` 公共构造
    `scan_review_rounds`，命名契约单源（探针跨日扫描共用同一构造）。
    """
    rounds = [r for (_d, r, _p) in
              scan_review_rounds(root, unit, day=date.today().isoformat())]
    return max(rounds) + 1 if rounds else 1


def _change_task(root: Path, unit: str) -> dict | None:
    try:
        tasks = load_tasks(_read_tasks_root(root), include_archived=True)
    except PlanError:
        return None
    return next((item for item in tasks if item.get("id") == unit), None)


def _verify_target_requirement_root(root: Path, unit: str) -> Path | None:
    """verify 本卡落点解析（门后调用：活跃 requirement 模式卡必有 root 且已通过解析门）。"""
    task = _change_task(root, unit)
    if not task or not task.get("requirement_root"):
        return None
    try:
        return resolve_requirement_root(root, str(task["requirement_root"]))
    except (LayoutError, OSError):
        return None


def _change_kind(root: Path, task: dict | None) -> str | None:
    if not task or not task.get("requirement_root"):
        return None
    req_root = resolve_defect_root(root, str(task["requirement_root"]))
    if req_root is None:
        return None
    fields, findings = strict_requirement_fields(req_root)
    if findings:
        return None
    kind = fields.get("类型")
    return kind if kind in CHANGE_TYPES else None


def _is_solution_change_node(root: Path, task: dict | None) -> bool:
    if not task or not task.get("requirement_root"):
        return False
    if not is_federated_solution_root(root):
        return False
    req_root = resolve_defect_root(root, str(task["requirement_root"]))
    return req_root is not None and req_root.parent.name in INCREMENT_CONTAINERS


def _record_trees_prior(root: Path, task: dict | None) -> dict | None:
    if not task or not task.get("requirement_root"):
        return None
    req_root = resolve_defect_root(root, str(task["requirement_root"]))
    if req_root is None:
        return None
    record = read_record(req_root)
    rec_trees = (record.get("source") or {}).get("trees") if isinstance(record, dict) else None
    if isinstance(rec_trees, list) and rec_trees:
        return {"trees": rec_trees}
    return None


def _run_change_backflow(root: Path, task: dict, *,
                         trees: list[str] | None = None) -> tuple[int, dict, str]:
    cmd = [sys.executable, str(HERE / "atlas_change.py"), "--root", str(root),
           "run", "--unit", str(task["requirement_root"]), "--from", "staged", "--auto-stage", "--json"]
    if not _is_solution_change_node(root, task):
        for tree in trees or []:
            cmd.extend(["--tree", tree])
    try:
        result = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                                errors="replace", timeout=180)
    except (OSError, subprocess.SubprocessError) as exc:
        return 2, {"status": "error", "cause": "environment",
                   "message": f"自动回推无法启动：{exc}"}, ""
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        payload = {"status": "error", "cause": "environment",
                   "message": (result.stderr or result.stdout or "自动回推无 JSON 输出").strip()}
    if not isinstance(payload, dict):
        payload = {"status": "error", "cause": "environment",
                   "message": "自动回推输出不是 object"}
    return result.returncode, payload, (result.stderr or "").strip()


def _change_pause(args: argparse.Namespace, tasks_root: Path | None, unit: str, *,
                  cmd: str, cause: str, message: str, code: int | None = None) -> int:
    if tasks_root is not None:
        record_attempt(tasks_root, unit, cmd=cmd, cause=cause)
    if args.json:
        print(json.dumps({"unit": unit, "status": "paused", "paused_reason": cause,
                          "message": message}, ensure_ascii=False, indent=2))
    rc = exit_code_for(cause) if code is None else code
    return die(message, code=rc)


def _increment_lineage_failures(root: Path, req_root: Path) -> list[dict]:
    """verify 前置即时跑增量谱系门（RFC §7.1 触发面），只看本节点 FAIL。

    只校验 req_root 自身，不扫全仓：同 base 的其它历史坏节点不连坐本卡。
    """
    from validators import validate_increment_lineage as lineage
    result = lineage.validate_node(Path(root).resolve(), Path(req_root))
    return [item for item in result.checks if item["status"] == "FAIL"]


def _print_defect_intent_warnings(checked: dict) -> None:
    for warning in checked.get("warnings") or []:
        print(f"WARN（缺陷意图）: {warning}", file=sys.stderr)


def _verify_change_backflow(args: argparse.Namespace, root: Path, task: dict | None, *,
                            trees: list[str] | None = None) -> int | None:
    if args.dry_run:
        return None
    if task and task.get("requirement_root"):
        req_root = resolve_defect_root(root, str(task["requirement_root"]))
        if req_root is not None:
            failures = _increment_lineage_failures(root, req_root)
            if failures:
                return _change_pause(
                    args, _read_tasks_root(root), args.unit, cmd="verify",
                    cause="increment_lineage_invalid",
                    message="增量谱系门 FAIL：" + "；".join(
                        item["detail"] for item in failures),
                    code=1)
    if _change_kind(root, task) is None:
        if task is not None:
            _print_defect_intent_warnings(validate_backflow(root, task))
        return None
    assert task is not None
    eff_trees = None if _is_solution_change_node(root, task) else trees
    if not args.json:
        print(f"atlas workflow verify @ {args.unit} 自动执行变更/缺陷回推...")
    rc, payload, stderr = (
        _run_change_backflow(root, task, trees=eff_trees)
        if eff_trees is not None else _run_change_backflow(root, task)
    )
    if rc != 0:
        cause = str(payload.get("cause") or "bug_backflow_invalid")
        conflicts = payload.get("conflicts") if isinstance(payload.get("conflicts"), list) else []
        message = str(payload.get("message") or stderr or "自动回推失败")
        if conflicts:
            message = "回推存在未签字冲突：" + "、".join(
                str(item.get("id") or item.get("path") or "?")
                for item in conflicts if isinstance(item, dict))
        return _change_pause(args, _read_tasks_root(root), args.unit, cmd="verify",
                             cause=cause, message=message, code=rc if rc in (1, 2) else None)
    try:
        pinned = pin_backflow_trees(root, eff_trees, mode="staged", base=None) if eff_trees else None
    except BackflowError as exc:
        return _change_pause(args, _read_tasks_root(root), args.unit, cmd="verify",
                             cause=exc.cause, message=str(exc))
    checked = validate_backflow(root, task, trees=pinned)
    _print_defect_intent_warnings(checked)
    if checked["findings"]:
        cause = checked["cause"] or "bug_backflow_pending"
        message = "；".join(checked["findings"])
        return _change_pause(args, _read_tasks_root(root), args.unit, cmd="verify",
                             cause=cause, message=message)
    if not args.json:
        print(f"  自动回推通过：stage={payload.get('stage', '?')}，"
              f"source={payload.get('source_sha256', '-')}")
    return None


def build_verify_review_cmd(args: argparse.Namespace, root: Path, round_no: int,
                            review_script: Path,
                            trees: list[str] | None = None) -> list[str]:
    """组装 verify → review 的子进程命令（升级登记等参数一律透传）。"""
    cmd = [
        sys.executable, str(review_script),
        "--root", str(root),
        "--unit", args.unit,
        "--staged",
        "--round", str(round_no),
    ]
    for tree in trees or []:
        cmd.extend(["--tree", tree])
    if args.check_cmd and args.dry_run:
        cmd.extend(["--check-cmd", args.check_cmd])
    if getattr(args, "resolves", None):
        cmd.extend(["--resolves", args.resolves])
    # round ≥ 4 的升级登记由 review 强制要求（shared/independent-review.md）；verify 是
    # 常规闭环入口，须原样透传，否则多轮修复只能 finish --force 绕过（T7 dogfood 实测）。
    if getattr(args, "escalate_to", None):
        cmd.extend(["--escalate-to", args.escalate_to])
    if getattr(args, "escalate_reason", None):
        cmd.extend(["--escalate-reason", args.escalate_reason])
    if getattr(args, "escalate_approved_by", None):
        cmd.extend(["--escalate-approved-by", args.escalate_approved_by])
    if args.dry_run:
        cmd.append("--dry-run")
    return cmd


def _group_hint_direct(tasks_root: Path, unit: str) -> str:
    prefix = f"{unit}-"
    members: list[str] = []
    if tasks_root.is_dir():
        for child in sorted(tasks_root.iterdir()):
            if not child.is_dir() or not child.name.startswith(prefix):
                continue
            suffix = child.name[len(prefix):]
            if suffix.isdigit() and (child / "task.json").is_file():
                members.append(child.name)
    if not members:
        return ""
    return ("该 id 是任务组标识而非卡 id，本步骤只认具体卡号；"
            f"组内卡：{'、'.join(members)}"
            "（`atlas workflow status` 逐卡给下一步命令）。")


def _archived_safe_requirement(root: Path, raw: object) -> Path | None:
    """逐级拒绝链接，返回卡实际指向的节点；增量指引才回溯根需求。"""
    if not isinstance(raw, str) or not raw or raw != raw.strip():
        return None
    if (raw.startswith(("/", "\\", "-")) or "\\" in raw
            or (len(raw) >= 2 and raw[1] == ":")
            or any(ch.isspace() or ord(ch) < 32 or ch in ";|&$`<>\"'()[]" for ch in raw)):
        return None
    parts = raw.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    try:
        root_res = Path(root).resolve()
        cur = root_res
        for part in parts:
            cur = cur / part
            if cur.is_symlink():
                return None
        cand = cur.resolve()
        cand.relative_to(root_res)
        return resolve_requirement_root(root_res, cand)
    except (OSError, RuntimeError, ValueError, LayoutError, PlanError):
        return None


def _archived_increment_hint(root: Path, task: object) -> str:
    """归档 completed 卡的增量指路：跨仓只指父仓，单仓合格活跃根指裸 slug 命令（#183/#184）。"""
    fallback = "；请核对所属仓与根需求状态、类型后从对应仓增量入口处理"
    if not isinstance(task, dict):
        return fallback
    solution_meta = task.get("meta")
    ptr_flag = False
    ptr_broken = False
    if isinstance(solution_meta, dict):
        if "solution" in solution_meta:
            sv = solution_meta.get("solution")
            if isinstance(sv, str) and sv.strip():
                ptr_flag = True
            else:
                ptr_broken = True
    elif "meta" in task:
        ptr_broken = True

    base_dir: Path | None = None
    fields: dict[str, str] = {}
    try:
        cand = _archived_safe_requirement(root, task.get("requirement_root"))
        if cand is not None:
            base_dir = requirement_lineage_base(cand).resolve()
            base_dir.relative_to(_requirements_base(root))
            fields = read_requirement_fields(base_dir)
    except (OSError, RuntimeError, ValueError, LayoutError, PlanError):
        base_dir, fields = None, {}

    kind = fields.get("类型", "")
    if ptr_flag or kind == "跨仓子需求":
        return (
            "；若需变更既有父需求，请在父仓根目录核对 `atlas.solution.yaml` 与父需求 `items.md` "
            "并在父仓根目录执行（或显式传 `--root <父仓路径>`）："
            "`atlas solution requirement change --requirement <父REQ-id> --id CHG-YYYYMMDD-NN "
            '--related <父REQ-id>#R-NN --from-file "<path>" --dry-run` 或缺陷用 '
            '`atlas solution requirement bug --requirement <父REQ-id> --id BUG-YYYYMMDD-NN '
            '--related <父REQ-id>#R-NN --from-file "<path>" --dry-run`'
            "（两处 `<父REQ-id>` 取同一父需求，`#R-NN` 取父需求实际条目 ID；`<path>` 填父仓根相对路径"
            "或绝对路径；`--stage` 省略默认 `prod`，非生产阶段补 `--stage integration` 或 `--stage test`；"
            "预览核实后将 `--dry-run` 换成 `--apply`，收口用 `atlas solution requirement close`）"
        )
    if ptr_broken or base_dir is None:
        return fallback
    try:
        rel = base_dir.relative_to(_requirements_base(root)).parts
        root_res = Path(root).resolve()
        base_rel = base_dir.relative_to(root_res).as_posix()
    except (OSError, ValueError, LayoutError):
        return fallback
    status = fields.get("状态", "")
    if "archive" in rel:
        return "；根需求实体已归档只读，请勿在其下新建增量，如需继续请先核对所属仓与根需求"
    if len(rel) != 1 or kind not in ("", "初始需求") or status not in ("已确认", "已拆", "已收口"):
        return fallback
    slug = base_dir.name
    return (
        f"；若本需求已收口且需追加变更，请勿用 `atlas workflow requirement` "
        f"新建平级初始需求，改用 `atlas change --unit CHG-YYYYMMDD-NN "
        f'--requirement {slug}#R-NN --report "<path>" '
        f'--stage <prod|integration|test> --dry-run`；追加缺陷用 '
        f'`atlas bug --unit BUG-YYYYMMDD-NN --requirement {slug}#R-NN --report "<path>" '
        f"--stage <prod|integration|test> --dry-run`"
        f"（将 `#R-NN` 换为根 `items.md` 实际条目 ID、`<path>` 换为真实报告路径，"
        f"预览核实后去掉 `--dry-run` 正式执行）在 `{base_rel}/changes/`（或 `bugs/`）下建增量节点后再走 "
        f"plan/dispatch/verify"
    )


def _archive_writeback_hint(root: Path, card: Path, task: dict) -> str:
    """两条归档入口共用。旧卡可能缺交付记录，或仍记着其他卡收口前的 pending。"""
    from _support.review_policy import ROUND_CAP

    if (card / "delivery.json").is_symlink():
        return ""
    state = read_delivery(card).get("requirement")
    if state in ("closed", "not_applicable"):
        return ""
    if state != "blocked":
        req = _archived_safe_requirement(root, task.get("requirement_root"))
        if req is None:
            return ""
        try:
            fields = read_requirement_fields(req)
        except OSError:
            return ""
        if ((fields.get("类型") or "初始需求") not in ("初始需求", "需求变更")
                or fields.get("状态") not in ("已确认", "已拆")):
            return ""
    lead = ("请先核对关联任务、子需求和在途增量是否完成" if state == "pending" else "需求写回未完成")
    if not (root / ".git").exists():
        return f"{lead}；非 Git 仓无法暂存，请人工核对需求状态与事实写回义务"
    unit = task["id"]
    report, _, _ = review_report_state(root, unit)
    n = (report or {}).get("round")
    if type(n) is not int or n < 1:
        review = "请核对该卡最新 review.json 的有效 round，再按下一轮次做 --staged 审查"
    elif n + 1 >= ROUND_CAP:
        review = (f"下一轮达到 {ROUND_CAP} 轮上限，请先申请升级复议，取得批准后在暂存审查中登记 "
                  "--escalate-to、--escalate-reason 和 --escalate-approved-by")
    else:
        review = f"请先暂存修订，再运行 `atlas review --unit {unit} --staged --round {n + 1}`，完成独立审查"
    return (f"{lead}；若改动了确认稿等实审内容，{review}。"
            f"审查通过或仅排除环境故障且内容未变时，运行 `atlas workflow finish --unit {unit}`。"
            "切勿手工移动归档目录")


def _archived_finish_hint(root: Path, task: dict) -> str:
    hint = _archive_writeback_hint(root, Path(task["_dir"]), task)
    return hint or ("任务已归档" + _archived_increment_hint(root, task))


def _verify_requirement_gate(args: argparse.Namespace, root: Path,
                             tasks_root: Path) -> int | None:
    """verify 顶部只读卡解析 + requirement 门（RFC-20261222-01）。

    卡不存在 ⇒ 既有 no_task_card rc2（不记账，不建 attempts/）；账本损坏 ⇒ environment；
    活跃无根卡 ⇒ requirement_mode_required；状态门/不可解析 ⇒ 对应 uncharged cause。
    `--dry-run` 只读判不记账并给同一 rc2/JSON。
    """
    path = tasks_root / args.unit / "task.json"
    if not path.is_file():
        if args.unit and "/" not in args.unit and "\\" not in args.unit and ".." not in args.unit:
            archive_root = tasks_root / "archive"
            if archive_root.is_dir():
                for cand in sorted(archive_root.glob(f"*/{args.unit}/task.json")):
                    if cand.is_file() and not cand.is_symlink():
                        meta: object = None
                        try:
                            meta = json.loads(cand.read_text(encoding="utf-8"))
                            st = meta.get("status", "?") if isinstance(meta, dict) else "?"
                        except (OSError, UnicodeError, json.JSONDecodeError):
                            st = "unreadable"
                        rel = cand.parent.relative_to(root).as_posix()
                        if (st == "completed" and meta.get("id") == args.unit
                                and not cand.parent.is_symlink() and not cand.parent.parent.is_symlink()
                                and not archive_root.is_symlink()
                                and archive_month(cand.parent, tasks_root, args.unit) is not None
                                and (hint := _archive_writeback_hint(root, cand.parent, meta))):
                            msg = f"任务卡 {args.unit} 已归档于 {rel}；" + hint
                            return _verify_paused(args, args.unit, "no_task_card", msg)
                        msg = (
                            f"任务卡 {args.unit} 已归档于 {rel}（status={st}），"
                            f"verify 仅面向活跃卡；若因事实写回未完成需重试，"
                            f"请直接重跑 atlas workflow finish --unit {args.unit}"
                            "（切勿手工 mv 覆盖已存在目录）"
                        )
                        if st == "completed":
                            msg += _archived_increment_hint(root, meta)
                        return _verify_paused(args, args.unit, "no_task_card", msg + "。")
        return _verify_paused(
            args, args.unit, "no_task_card",
            f"任务卡不存在：{args.unit}。{_group_hint_direct(tasks_root, args.unit)}")
    try:
        task = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        if not args.dry_run:
            record_attempt(tasks_root, args.unit, cmd="verify", cause="environment")
        return _verify_paused(args, args.unit, "environment",
                              f"任务卡损坏或不可读：{path}（{exc}）")
    if not (isinstance(task, dict) and isinstance(task.get("id"), str)
            and task["id"].strip()):
        if not args.dry_run:
            record_attempt(tasks_root, args.unit, cmd="verify", cause="environment")
        return _verify_paused(args, args.unit, "environment",
                              f"任务卡缺少合法字符串 id：{path}")
    if task.get("_archived"):
        return None
    gate = requirement_card_gate(root, task, phase="verify")
    if gate["ok"]:
        return None
    if not args.dry_run:
        record_attempt(tasks_root, args.unit, cmd="verify", cause=gate["cause"])
    return _verify_paused(args, args.unit, gate["cause"], gate["message"])


def _resolve_verify_trees(root: Path, args: argparse.Namespace,
                          task: dict | None) -> list[str]:
    """verify 的树集合：显式 --tree ＞ solution 声明 ＞ 最近报告快照 ＞ `record.source.trees` ＞ `.`。"""
    prior = None
    latest = latest_review_dir(root, args.unit)
    if latest is not None and (latest / "review.json").is_file():
        try:
            prior = json.loads((latest / "review.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            prior = None
    if not review_scope_core._infer_prior_roots(prior):
        rec_prior = _record_trees_prior(root, task)
        if rec_prior is not None:
            prior = rec_prior
    paths = [str(p) for p in ((task or {}).get("paths") or []) if str(p).strip()]
    return review_scope_core.resolve_review_trees(
        root, getattr(args, "tree", None), prior_scope=prior, paths=paths)


def _run_verify_review(args: argparse.Namespace, cmd: list[str]) -> str:
    """审查子进程写结构化原因；退出码仅表示子进程是否成功。"""
    try:
        with tempfile.TemporaryDirectory(prefix="atlas-verify-") as scratch:
            result = Path(scratch) / "result.json"
            pr = subprocess.run([*cmd, "--_workflow-result", str(result)], text=True,
                                stdout=sys.stderr if args.json else None,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            if pr.returncode == 0:
                return ""
            if not result.is_file():
                return "environment"
            cause = json.loads(result.read_text(encoding="utf-8")).get("cause")
            return cause if cause in CAUSES else "environment"
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        print(f"ERROR: 无法取得审查流水线结果：{exc}", file=sys.stderr)
        return "environment"


def _verify_ok(args: argparse.Namespace, root: Path, *, reused: bool = False,
               check: dict | None = None) -> int:
    if args.json:
        payload: dict = {"unit": args.unit, "status": "ok"}
        if reused and not args.check_cmd:
            payload["idempotent"] = True
        if check is not None:
            payload["check"] = check
        json_req_root = _verify_target_requirement_root(root, args.unit)
        if json_req_root is not None:
            payload["requirement"] = requirement_change_package_summary(root, json_req_root)
            try:
                payload["lineage"] = lineage_status(requirement_lineage_base(json_req_root))
            except (LayoutError, OSError):
                pass
        print(json.dumps(payload, ensure_ascii=False))
    return 0


def _verify_drift(root: Path, unit: str, trees: list[str]) -> list[str]:
    specs = [{"root": tree} for tree in trees]
    return _worktree_drift(root, change_set.scope_paths(root, unit, trees=specs), trees=specs)


def cmd_verify(args: argparse.Namespace, root: Path) -> int:
    if not args.unit:
        return _verify_paused(args, args.unit, "no_task_card", "verify 步骤必须指定 --unit <ID>")
    if not UNIT_RE.fullmatch(args.unit):
        return _verify_paused(args, args.unit, "no_task_card", f"非法任务标识：{args.unit!r}")

    review_script = HERE / "atlas_review.py"
    tasks_root = _read_tasks_root(root)
    task_dir = tasks_root / args.unit
    check_step = None

    def pause(cause: str, message: str) -> int:
        if not args.dry_run:
            record_attempt(tasks_root, args.unit, cmd="verify", cause=cause)
        return _verify_paused(args, args.unit, cause, message, check=check_step)

    gate_rc = _verify_requirement_gate(args, root, tasks_root)
    if gate_rc is not None:
        return gate_rc
    change_task = _change_task(root, args.unit)
    try:
        trees = _resolve_verify_trees(root, args, change_task)
    except review_scope_core.ScopeError as exc:
        return pause("environment", str(exc))
    explicit_round = getattr(args, "round", None)
    if explicit_round is not None and explicit_round < 1:
        return _verify_paused(args, args.unit, "environment", "round 必须 ≥ 1")
    round_no = explicit_round or _next_review_round(root, args.unit)
    if args.dry_run:
        cmd = build_verify_review_cmd(args, root, round_no, review_script, trees=trees)
        cause = _run_verify_review(args, cmd)
        return pause(cause, "审查流水线预演失败") if cause else _verify_ok(args, root)
    if not _has_staged_changes(root, trees):
        return pause("staged_empty", "暂存区为空：请先实现并 `git add`，再运行 verify")
    # A1 工作树漂移前置门：作用域 = 暂存区 ∪ 任务 paths。
    drift = _verify_drift(root, args.unit, trees)
    if drift:
        return pause(
            "worktree_dirty",
            "工作树存在未暂存改动（审了什么就核什么）：请先 `git add` 以下路径后重跑 "
            "verify：\n  - " + "\n  - ".join(drift))
    change_rc = _verify_change_backflow(args, root, change_task, trees=trees)
    if change_rc is not None:
        return change_rc

    explicit_check = None
    rebind = getattr(args, "rebind_check", None)
    if rebind and not args.check_cmd:
        return pause("environment", "--rebind-check 需要 --check-cmd")
    check_rc = 0
    if args.check_cmd:
        try:
            # 命令运行前落盘；中断或结果落盘失败也不能经由旧审查放行。
            explicit_check = ExplicitCheck(root, task_dir, args.unit, trees, command=args.check_cmd, rebind=rebind)
            check_step, check_rc = run_toolchain_check(
                root, args.check_cmd, 1800, output=sys.stderr if args.json else None)
            if check_rc:
                explicit_check.record("failed")
                print(f"WARN: 确定性检查失败（{check_step['detail']}）", file=sys.stderr)
            if explicit_check.changed():
                check_step.update(status="FAIL", detail="candidate_changed")
                return pause("verify_command_failed", "检查期间候选发生变化，请核对改动后重跑 verify --check-cmd")
            if not check_rc:
                # 还欠其他命令，不新开审查轮。
                conflict = explicit_check.binding_conflict()
                if conflict:
                    explicit_check.reject()
                    return pause("verify_command_failed", conflict)
        except (OSError, ValueError, review_scope_core.ScopeError) as exc:
            return pause("environment", f"无法完成显式检查：{exc}")
    else:
        blocker = check_state_blocker(root, task_dir, include_report=False)
        if blocker:
            return pause(*blocker)

    # F5 幂等（2026-12-24，并行 worktree 试点）：当前候选已有合规 PASS 审查 ⇒ 直接
    # 返回 0，不再开新 round——旧行为 `_next_review_round` 恒取 max+1，PASS 后复跑
    # 会归档旧 cli.json 并要求重审。显式 `--round` 仍按用户指定走新轮。
    extras = review_allowed_extras(root, change_task) if change_task else set()
    post_writes = _attempt_written_hashes(root, change_task) if change_task else {}
    reused = False
    if explicit_round is None:
        passed, review_dir, _ = check_task_review_passed(
            root, args.unit, bug_artifacts=extras or None,
            allowed_post_writes=post_writes or None)
        # 仅当真有落盘的 review.json 才认幂等（`check_task_review_passed` 在测试里可能被
        # 替身恒 True——没有报告的「通过」不是已经审过的候选）。
        if passed and review_dir and (Path(review_dir) / "review.json").is_file():
            report, _, _ = review_report_state(root, args.unit)
            report_trees = review_scope_core._infer_prior_roots(report) or ["."]
            reused = report_trees == trees and not check_report_blocked(root, task_dir)
    cause = ""
    if not reused:
        cmd = build_verify_review_cmd(args, root, round_no, review_script, trees=trees)
        if not args.json:
            print(f"atlas workflow verify @ {args.unit} 启动独立质检管线（round {round_no}）...")
        cause = _run_verify_review(args, cmd)

    if explicit_check is not None:
        try:
            if explicit_check.changed():
                check_step.update(status="FAIL", detail="candidate_changed")
                return pause("verify_command_failed", "核验期间候选发生变化，请重跑 verify --check-cmd")
            if not check_rc:
                rejected = explicit_check.record("passed")
                if rejected:
                    return pause("verify_command_failed", rejected)
        except (OSError, ValueError, review_scope_core.ScopeError) as exc:
            return pause("environment", f"无法保存显式检查结果：{exc}")
    # 项目测试提示（RFC-20261220-02 收窄版）：只读告知「项目声明了哪些测试命令、
    # 怎么跑」，不替用户执行——执行面的连带（e2e/快照写盘、进程孤儿、采纳仓
    # .gitignore 不可控）经两轮对抗评审判爆炸半径超收益。传了 --check-cmd 即用户
    # 已显式接管，不再提示。
    # **一律走 stderr**：`--json` 的 stdout 必须只含 JSON（契约面，既有钉子
    # 用 json.loads 直接解析），人读提示不能混进去。
    hint = project_tests_hint(root, args.check_cmd)
    if hint:
        print(f"  {hint}", file=sys.stderr)
    if cause:
        return pause(cause, "独立审查暂未通过，请查看审查流水线输出")
    blocker = check_state_blocker(root, task_dir)
    if blocker:
        return pause(*blocker)
    if reused:
        if not args.json:
            print(f"atlas workflow verify @ {args.unit} 当前候选已有 PASS 审查"
                  f"（{review_dir}）：verify 幂等复用审查，不开新轮次（显式 --round 可强制新轮）")
        return _verify_ok(args, root, reused=True, check=check_step)
    # 需求条目覆盖对账（#71/#72/#73，纪律面 WARN 起步）：独立审查通过后对账，
    # 缺口打到 stderr、不改退出码（升格 FAIL 另案）。
    # 落点模式（RFC-20261122-03）：逐卡对账之外再跑跨卡落点覆盖性与状态机对账。
    passed, review_dir, review_cause = check_task_review_passed(
        root, args.unit, bug_artifacts=extras or None,
        allowed_post_writes=post_writes or None)
    if not passed:
        return pause(review_cause, review_dir)
    for finding in coverage_matrix_findings(task_dir):
        print(f"WARN（需求条目覆盖）: {finding}", file=sys.stderr)
    for finding in requirement_root_findings(root):
        print(f"WARN（需求落点）: {finding}", file=sys.stderr)
    verify_req_root = _verify_target_requirement_root(root, args.unit)
    if verify_req_root is not None:
        for finding in requirement_change_package_findings(root, verify_req_root, "verify"):
            print(f"WARN（需求落点）: {finding}", file=sys.stderr)
    return _verify_ok(args, root, check=check_step)


def _verify_paused(args: argparse.Namespace, unit: str, cause: str, msg: str, *,
                   check: dict | None = None) -> int:
    """verify 前置/暂停出口：人读文案不变；--json 追加机器可读 paused_reason。"""
    if args.json:
        payload = {"unit": unit, "status": "paused", "paused_reason": cause}
        if check is not None:
            payload["check"] = check
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    return die(msg, code=exit_code_for(cause))


def _attempt_root(tasks_dir: Path, task: dict) -> Path | None:
    """归档卡只在原卡记账；路径异常时跳过，不在活跃区创建同名目录。"""
    if not task.get("_archived"):
        return tasks_dir
    card = Path(task["_dir"])
    if (archive_month(card, tasks_dir, task["id"]) is None
            or any(p.is_symlink() for p in (card, card.parent, card.parent.parent, card / "attempts.jsonl"))):
        print(f"WARN: 归档卡记账路径异常，跳过 attempts.jsonl：{card}", file=sys.stderr)
        return None
    return card.parent


def _task_attempts(tasks_dir: Path, task: dict) -> tuple[list[dict], int]:
    parent = _attempt_root(tasks_dir, task)
    return load_attempts(parent, task["id"]) if parent is not None else ([], 0)


def _finish_change_backflow(args: argparse.Namespace, root: Path,
                            task: dict) -> int | None:
    if _change_kind(root, task) is None:
        return None
    attempts = _attempt_root(_read_tasks_root(root), task)
    eff_trees: list[str] | None = None
    pinned: list[dict] | None = None
    if not _is_solution_change_node(root, task):
        try:
            eff_trees = _resolve_verify_trees(root, args, task)
            pinned = pin_backflow_trees(root, eff_trees, mode="staged", base=None)
        except (review_scope_core.ScopeError, BackflowError) as exc:
            cause = exc.cause if isinstance(exc, BackflowError) else "environment"
            return _change_pause(args, attempts, args.unit, cmd="finish",
                                 cause=cause, message=str(exc))
    checked = validate_backflow(root, task, trees=pinned)
    _print_defect_intent_warnings(checked)
    if not checked["findings"]:
        return None
    if not args.json:
        print(f"atlas workflow finish @ {args.unit} 检测到回推缺失/过期，自动补跑...")
    rc, payload, stderr = (
        _run_change_backflow(root, task, trees=eff_trees)
        if eff_trees is not None else _run_change_backflow(root, task)
    )
    if rc != 0:
        cause = str(payload.get("cause") or "bug_backflow_invalid")
        conflicts = payload.get("conflicts") if isinstance(payload.get("conflicts"), list) else []
        message = str(payload.get("message") or stderr or "自动回推失败")
        if conflicts:
            message = "回推存在未签字冲突：" + "、".join(
                str(item.get("id") or item.get("path") or "?")
                for item in conflicts if isinstance(item, dict))
        return _change_pause(args, attempts, args.unit, cmd="finish",
                             cause=cause, message=message, code=rc if rc in (1, 2) else None)
    try:
        pinned = pin_backflow_trees(root, eff_trees, mode="staged", base=None) if eff_trees else None
    except BackflowError as exc:
        return _change_pause(args, attempts, args.unit, cmd="finish",
                             cause=exc.cause, message=str(exc))
    checked = validate_backflow(root, task, trees=pinned)
    _print_defect_intent_warnings(checked)
    if checked["findings"]:
        cause = checked["cause"] or "bug_backflow_pending"
        return _change_pause(args, attempts, args.unit, cmd="finish",
                             cause=cause, message="；".join(checked["findings"]))
    hint = (_archived_finish_hint(root, task) if task.get("_archived")
            else "请重跑 verify 生成新鲜审查锚后再 finish")
    return _change_pause(
        args, attempts, args.unit, cmd="finish",
        cause="change_backflow_reverify_required",
        message="自动回推已生成或更新产物；" + hint)


def cmd_finish(args: argparse.Namespace, root: Path) -> int:
    if not args.unit:
        return die("finish 步骤必须指定 --unit <ID>")

    tasks_dir = _read_tasks_root(root)
    all_tasks = load_tasks(tasks_dir, include_archived=True)
    target_task = next((t for t in all_tasks if t["id"] == args.unit), None)
    if not target_task:
        return die(f"未找到任务卡 {args.unit}（不能对账本外任务收口）。"
                   f"{_group_hint(all_tasks, args.unit)}", code=2)

    if not target_task.get("_archived"):
        req_gate = requirement_card_gate(root, target_task, phase="finish")
        if not req_gate["ok"]:
            if not args.dry_run:
                record_attempt(tasks_dir, args.unit, cmd="finish", cause=req_gate["cause"])
            if args.json:
                print(json.dumps({"unit": args.unit, "status": "paused",
                                  "paused_reason": req_gate["cause"],
                                  "message": req_gate["message"]},
                                 ensure_ascii=False, indent=2))
            return die(req_gate["message"], code=2)

    if args.dry_run:
        print(f"$ # 校验 {args.unit} 的 review.json + E2E 前置 + 结构事实新鲜度，流转 completed 并归档 (dry-run)")
        return 0

    change_rc = _finish_change_backflow(args, root, target_task)
    if change_rc is not None:
        return change_rc

    lock_held = getattr(args, "_lock_held", False)
    try:
        res = finish_task(root, target_task, force=args.force, _lock_held=lock_held)
    except FinishError as exc:
        # 失败按 cause 双轨记账 + 分流退出码（RFC-20261122-07 §3.1.2：同一位点
        # 不同 cause 不同码——门红/charged ⇒ 1；前置/顺序/环境 ⇒ 2）。
        cause = getattr(exc, "cause", None) or FALLBACK_CAUSE
        attempts = _attempt_root(tasks_dir, target_task)
        if attempts is not None:
            record_attempt(attempts, args.unit, cmd="finish", cause=cause)
        rc = exit_code_for(cause)
        message = str(exc)
        if cause in ("scope_stale", "review_worktree_stale"):
            if target_task.get("_archived"):
                message += "。" + _archived_finish_hint(root, target_task)
            else:
                message += "。若实审内容有变，请重跑 verify，再 finish"
        elif target_task.get("_archived") and cause == "no_review_report":
            message = f"任务 {args.unit} 已归档，未找到审查报告。" + _archived_finish_hint(root, target_task)
        if args.json:
            print(json.dumps({"unit": args.unit, "status": "paused",
                              "paused_reason": cause, "message": message}, ensure_ascii=False, indent=2))
        return die(message, code=rc)

    res["change_backflow"] = res.get("bug_backflow")
    # B3 收口门（RFC-20261128-01-B3 D6 宽车道）：finish_task 成功返回后过门——
    # 主路径与 already 重跑路径都到这里（幂等补域；NB1：attempt written_files
    # 已在 finish_task 侧并入新鲜度门 allowed_extra，重跑过得了 scope 门）。
    # 2026-12-24：门必须同时对 --json 与文本模式生效（否则 JSON 调用路径绕过
    # 产品事实写回与「需求变更收口并入 base」的收集）。
    gate_req_root = target_task.get("requirement_root")
    gate_closeout = res.get("requirement_closeout")
    if gate_req_root and gate_closeout and \
            gate_closeout.get("product_fact_writeback") == "required":
        try:
            from _support.fact_writeback import run_closeout_gate
            gate_result = run_closeout_gate(root, str(gate_req_root), _lock_held=lock_held)
        except Exception as exc:  # noqa: BLE001 —— 门本体异常不吞 finish 成果
            gate_result = {"status": "error", "findings": [f"收口门异常：{exc}"]}
        res["writeback_gate"] = gate_result
    delivery = delivery_summary(args.unit, res.get("e2e_precondition") or {}, gate_closeout or {},
                                res.get("writeback_gate") or {})
    res["delivery"] = delivery
    archive_dir = (res.get("archived") or {}).get("path")
    archive_reminder = None
    if archive_dir:
        archive_path = root / str(archive_dir)
        if archive_path.is_dir():
            try:
                record_delivery(archive_path, delivery)
            except OSError as exc:
                delivery.update(cause="environment",
                                next_step=f"交付结论保存失败：{exc}；核对归档后重试")
        archive_reminder = archive_index_reminder(root, str(archive_dir))
        if archive_reminder is not None:
            res["archived"]["git_add_reminder"] = archive_reminder
    if delivery["cause"]:
        res["paused_reason"] = delivery["cause"]
    if args.json:
        if archive_reminder is not None:
            print(f"WARN: 归档账本有未暂存/未跟踪文件，提交前请执行：{archive_reminder['command']}",
                  file=sys.stderr)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"atlas workflow finish @ {args.unit}   status: completed")
        e2e = res.get("e2e_precondition") or {}
        print(f"  E2E 索引前置：{delivery['index_permission']} —— {e2e.get('reason', '')}")
        print("  本次 E2E 执行：未证实（请另核对当前代码对应的逐用例运行结果）")
        st = res.get("structure_freshness") or {}
        print(f"  结构事实：{st.get('status', '?')} —— {st.get('reason', '')}")
        acceptance = e2e.get("acceptance") or {}
        if acceptance:
            print(f"  验收走查：{acceptance.get('status', '?')} —— {acceptance.get('reason', '')}")
        rec = res.get("impact_reconcile") or {}
        if rec.get("status") == "skip":
            print(f"  影响面对账：SKIP —— {'、'.join(rec.get('skip_reason') or [])}")
        elif rec.get("status") == "error":
            print(f"  影响面对账：ERROR —— {rec.get('reason')}")
        elif rec:
            pred_id = rec.get("prediction_id") or "legacy"
            print(f"  影响面对账：{rec.get('status')}（prediction {pred_id}"
                  f" · predicted {rec.get('predicted_count')} / actual {rec.get('actual_count')}"
                  f" · 漏报 {len(rec.get('miss') or [])} · 多报 {len(rec.get('over') or [])}）")
        arch = res.get("archived") or {}
        if arch:
            print(f"  归档：{arch.get('status')} -> {arch.get('path')}")
            if archive_reminder is not None:
                print(f"  账本暂存提醒：归档目录含 {len(archive_reminder['files'])} 个未暂存/未跟踪文件，"
                      f"提交前请执行：{archive_reminder['command']}"
                      "（随代码一并 git add 后再 commit；否则 validate_task_card 报 card_untracked）")
        change = res.get("change_backflow") or {}
        if change.get("applicable"):
            print(f"  变更/缺陷回推：{len(change.get('artifacts') or [])} 个封印产物；审查锚 {change.get('review')}")
        req_root = target_task.get("requirement_root")
        closeout = res.get("requirement_closeout")
        if req_root and closeout:
            if closeout["product_fact_writeback"] == "conditional":
                print(f"  回写提醒：缺陷 {req_root} 先比对既有产品事实；"
                      "仅当事实缺失或错误时回写，否则只关闭缺陷。")
            elif closeout["product_fact_writeback"] == "required" and delivery["requirement"] == "manual":
                if (closeout.get("change_package") or {}).get("affected_domains") == []:
                    print(f"  回写提醒：需求落点 {req_root} 未声明受影响域——零产品事实 delta"
                          "时请在「按域变更 delta」节体内单独写一行「无」；收口门据此机器收口。")
                else:
                    print(f"  回写提醒：① 需求落点 {req_root} 的条目按域沉淀回产品事实"
                          "（FN/R/AC/文案规范表 + 变更记录）；② 落点状态行推进为「已收口」。")
            elif closeout["product_fact_writeback"] == "pending":
                for finding in closeout.get("findings", []):
                    print(f"  回写阻断：{finding}")
                if not closeout.get("findings"):
                    print(f"  回写提醒：需求落点 {req_root} 仍有未归档或未 completed 关联卡，"
                          "暂不推进落点状态。")
            writeback_plan = closeout.get("writeback_plan") or {}
            if writeback_plan.get("domains") and delivery["requirement"] != "closed":
                print("  待写回计划（RFC-20261128-01-B2，仅输出不执行；"
                      "按域应用与幂等写回归第三批）：")
                for row in writeback_plan["domains"]:
                    print(f"    - 域 {row['domain']} / 全局={row['affects_global_fact']}"
                          f" / 切片={row['slice_disposition']}")
                print(f"    fact_snapshot：{writeback_plan.get('fact_snapshot', '未声明')}")
        if gate_req_root and gate_closeout and \
                gate_closeout.get("product_fact_writeback") == "required":
            gate = res.get("writeback_gate") or {}
            reason = gate.get("skipped_reason")
            if reason:
                print(f"  收口门（B3 宽车道）：跳过——{reason}")
                for finding in gate.get("findings") or []:
                    print(f"    - {finding}")
                for warn in delivery.get("warnings") or []:
                    print(f"  WARN（历史存量同步）: {warn}")
            else:
                print(f"  收口门（RFC-20261128-01-B3）：attempt {gate.get('attempt_id', '-')}")
                for slug, r in (gate.get("domains") or {}).items():
                    line = f"    - 域 {slug}：{r['status']}"
                    if r.get("skipped_reason") or r.get("reason"):
                        line += f"（{r.get('skipped_reason') or r.get('reason')}）"
                    if r.get("conflicts"):
                        line += "；冲突：" + "；".join(r["conflicts"][:2])
                    print(line)
                if gate.get("status_advanced"):
                    if gate.get("no_fact_delta"):
                        print("  ★ 无产品事实 delta（delta 节已显式声明「无」）："
                              "落点状态行已推进为「已收口」"
                              + ("；已核验并入 base" if gate.get("merged_files") else ""))
                    else:
                        print("  ★ 全部域应用成功，落点状态行已推进为「已收口」")
                elif gate.get("status") == "blocked_env":
                    print("  收口门未跑成（环境前置不满足）：机器未见证任何域，"
                          "保持已拆——按下面的人工义务清单处理后再重跑 finish")
                elif any(r.get("status") == "applied"
                         for r in (gate.get("domains") or {}).values()):
                    print("  部分域未成功：保持已拆，重跑 finish 只补未完成域（attempt 复用）")
                for finding in gate.get("findings") or []:
                    print(f"    - {finding}")
                for warn in delivery.get("warnings") or []:
                    print(f"  WARN（历史存量同步）: {warn}")
        print(f"  进度：{res['completed_tasks']}/{res['total_tasks']} 已完成")
        if res.get("all_done"):
            print("  全部任务卡已完成。")
        print(f"  需求收口：{delivery['requirement']} · 事实写回：{delivery['writeback']}")
        if delivery["next_step"]:
            print(f"  下一步：{delivery['next_step']}")
    return exit_code_for(delivery["cause"]) if delivery["cause"] else 0


def cmd_fact_snapshot(args: argparse.Namespace, root: Path) -> int:
    """B3 D1：登记/刷新 fact_snapshot（状态门 + 脏树前置校验 + 块替换幂等）。"""
    from _support.fact_writeback import register_fact_snapshot
    from _support.workflow_plan import (
        resolve_requirement_argument, resolve_requirement_root)
    req_root, ref_state, candidates = resolve_requirement_argument(root, args.requirement)
    if ref_state == "ambiguous":
        return die("需求落点引用有歧义（多个候选）："
                   + "、".join(c.as_posix() for c in candidates) + "（请改传完整路径）")
    if req_root is None or resolve_requirement_root(root, req_root) is None:
        return die(f"需求落点引用无法解析：{args.requirement}")
    result = register_fact_snapshot(root, req_root, force=bool(args.force),
                                    check_only=bool(args.check))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("status") in ("registered", "check") else 1
    for finding in result.get("findings") or []:
        print(f"WARN（需求落点）: {finding}", file=sys.stderr)
    status = result.get("status")
    if status == "registered":
        print(f"fact_snapshot 已登记（{result.get('diff') or '原地刷新'}）")
        return 0
    if status == "check":
        print(f"fact_snapshot 预演（{result.get('diff')}）")
        return 0
    return die(f"fact_snapshot 未登记（{status}）", code=1)


def cmd_sync_changes(args: argparse.Namespace, root: Path) -> int:
    """存量已收口未并入 base 的变更节点补并（RFC-20261224-01 §2.6）。

    默认只读预览三态（待并入 / 已并入 / 在途）；`--apply` 走既有
    sync_closed_changes_into_base + git add + base 台账记账（持写锁由 main 接线）。
    """
    from _support.fact_writeback import (
        apply_closed_changes_merge, closed_changes_merge_status)
    from _support.workflow_plan import (
        requirement_lineage_base, resolve_requirement_argument,
        resolve_requirement_root)
    req_root, ref_state, candidates = resolve_requirement_argument(root, args.requirement)
    if ref_state == "ambiguous":
        return die("需求落点引用有歧义（多个候选）："
                   + "、".join(c.as_posix() for c in candidates) + "（请改传完整路径）")
    if req_root is None:
        return die(f"需求落点引用无法解析：{args.requirement}")
    node = resolve_requirement_root(root, req_root)
    if node is None:
        return die(f"需求落点无法解析为唯一合法目录：{args.requirement}")
    base = Path(requirement_lineage_base(node)).resolve()
    try:
        rel_parts = base.relative_to(Path(root).resolve()).parts
    except ValueError:
        rel_parts = base.parts
    if "archive" in rel_parts:
        return die("归档 base 只读：拒绝补并（归档不可改写）")
    do_apply = bool(args.apply) and not bool(getattr(args, "dry_run", False))
    if do_apply:
        result = apply_closed_changes_merge(root, base)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"sync-changes @ {base.name}  --apply：并入 "
                  f"{len(result.get('merged') or [])} 个变更节点")
            for change_id in result.get("merged") or []:
                print(f"  - 并入 {change_id}")
            print(f"  写盘文件 {len(result.get('files') or [])}；"
                  f"新增条目 {len(result.get('added_items') or [])}")
            for warn in result.get("warnings") or []:
                print(f"  ! WARN: {warn}")
            for err in result.get("errors") or []:
                print(f"  ! {err}")
        return 1 if result.get("errors") else 0
    rows = closed_changes_merge_status(root, base)
    counts = {state: sum(1 for r in rows if r["state"] == state)
              for state in ("pending", "merged", "open")}
    if args.json:
        print(json.dumps({"base": base.name, "changes": rows,
                          "pending": counts["pending"], "merged": counts["merged"],
                          "open": counts["open"]}, ensure_ascii=False, indent=2))
    else:
        print(f"sync-changes @ {base.name}（只读预览；--apply 才写盘）")
        print(f"  待并入 {counts['pending']} / 已并入 {counts['merged']}"
              f" / 在途 {counts['open']}")
        label = {"pending": "待并入", "merged": "已并入", "open": "在途"}
        for row in rows:
            suffix = f"；原因：{row['reason']}" if row.get("reason") else ""
            print(f"  - {row['change_id']}：{label[row['state']]}"
                  f"（状态 {row['status'] or '缺失'}{suffix}）")
    return 0


def cmd_preview(args: argparse.Namespace, root: Path) -> int:
    """B3 D7：目标态预览（只读；先对账漂移警示；--out 落落点来源材料区）。"""
    from _support.fact_writeback import render_preview
    from _support.workflow_plan import resolve_requirement_argument
    req_root, ref_state, candidates = resolve_requirement_argument(root, args.requirement)
    if ref_state == "ambiguous":
        return die("需求落点引用有歧义（多个候选）："
                   + "、".join(c.as_posix() for c in candidates) + "（请改传完整路径）")
    if req_root is None or resolve_requirement_root(root, req_root) is None:
        return die(f"需求落点引用无法解析：{args.requirement}")
    text, findings = render_preview(root, req_root)
    for finding in findings:
        print(f"WARN（需求落点）: {finding}", file=sys.stderr)
    if not text:
        return die("预览不可用（见上方 WARN）", code=1)
    if args.out:
        out_path = req_root / args.out
        if out_path.resolve().parent != req_root.resolve():
            return die(f"--out 必须落在落点内（来源材料区）：{args.out}")
        out_path.write_text(text + "\n", encoding="utf-8")
        print(f"预览已落盘：{out_path.relative_to(root).as_posix()}")
        return 0
    print(text)
    return 0


def cmd_archive(args: argparse.Namespace, root: Path) -> int:
    """把已 completed 的任务迁入 `.atlas/tasks/archive/<YYYY-MM>/`（幂等，issue #70）。

    除活跃任务外，历史扁平存档（`archive/<id>/`）或缺/错月份层的目录也视为待归档，
    迁入当月以恢复判据与封条的扫描面。
    """
    tasks_dir = _read_tasks_root(root)
    all_tasks = load_tasks(tasks_dir, include_archived=True)
    if args.unit:
        targets = [t for t in all_tasks if t["id"] == args.unit]
        if not targets:
            return die(f"未找到任务卡 {args.unit}", code=2)
    else:
        targets = all_tasks
    pending = [t for t in targets
               if archive_month(Path(t["_dir"]), tasks_dir, t["id"]) is None]
    if args.dry_run:
        print(f"$ # 归档 {len(pending)} 项到 {tasks_dir / 'archive'}/{date.today():%Y-%m}"
              "（dry-run 不移动）")
        if args.unit and not pending:
            for t in targets:
                dest = Path(t["_dir"])
                try:
                    if archive_context(root, dest, dest):
                        print(f"  - [{t['id']}] 修复归档上下文并核对 Git 索引")
                    elif _archive_index_edits(root, dest, dry_run=True):
                        print(f"  - [{t['id']}] 补登归档 Git 索引")
                except (FinishError, OSError, ValueError, subprocess.SubprocessError) as exc:
                    return die(f"无法预览归档上下文：{exc}", code=2)
        return 0
    if args.unit and pending and pending[0].get("status") != "completed":
        # 顺序错归「前置不满足」（RFC-20261122-07 退出码语义修正：非门红）
        return die(f"任务 {args.unit} 尚未 completed，不能归档", code=2)
    moved: list[dict] = []
    for t in (targets if args.unit else pending):
        if t.get("status") != "completed":
            print(f"跳过 {t['id']}：status={t.get('status')}（只归档 completed）")
            continue
        try:
            info = archive_task(root, tasks_dir, Path(t["_dir"]), t["id"],
                                _lock_held=getattr(args, "_lock_held", False))
        except FinishError as exc:
            # 归档类异常全为 uncharged 类（state_transition/environment/no_task_card）⇒ 2
            return die(str(exc),
                       code=exit_code_for(getattr(exc, "cause", None) or FALLBACK_CAUSE))
        _reindex_archived_card(root, Path(t["_dir"]), info)
        rem = archive_index_reminder(root, str(info.get("path") or ""))
        if rem is not None:
            info["git_add_reminder"] = rem
        if info["status"] == "moved" or any(info.get(k) for k in ("context_updated", "index_updated", "index_warning")):
            moved.append({"id": t["id"], **info})
    if not moved:
        print("无待归档项（目标任务已归档或无可归档任务）")
        return 0
    if args.json:
        print(json.dumps({"archived": moved}, ensure_ascii=False, indent=2))
    else:
        print(f"atlas workflow archive   归档 {len(moved)} 项：")
        for item in moved:
            print(f"  - [{item['id']}] {item['status']} -> {item['path']}")
            if item.get("git_add_reminder"):
                print(f"    提交前请先暂存账本：{item['git_add_reminder']['command']}")
    return 0


def cmd_status(args: argparse.Namespace, root: Path) -> int:
    tasks_dir = _read_tasks_root(root)
    universe = load_tasks(tasks_dir, include_archived=True)
    completed_ids = {str(t.get("id") or "") for t in universe if t.get("status") == "completed"}
    all_tasks = universe if getattr(args, "all", False) else [t for t in universe if not t.get("_archived")]
    if args.unit:
        all_tasks = [t for t in all_tasks
                     if t["id"] == args.unit or t["id"].startswith(f"{args.unit}-")]
    if not all_tasks:
        print(f"当前无工作流任务卡（目录：{tasks_dir}）")
        return 0

    staged_cache: dict[str, object] = {"loaded": False, "value": None}

    def _lazy_staged() -> list[str] | None:
        if not staged_cache["loaded"]:
            staged_cache["value"] = staged_files(root)
            staged_cache["loaded"] = True
        return staged_cache["value"]  # type: ignore[return-value]

    if args.json:
        # 尝试记账与 deferred 聚合（RFC-20261122-07 §3.1.1/§3.1.3）：逐卡附加，不改既有键。
        for t in all_tasks:
            rows, bad = _task_attempts(tasks_dir, t)
            charged = sum(1 for r in rows if r.get("charged") is True)
            t["attempts"] = {"charged": charged, "uncharged": max(len(rows) - charged, 0),
                             "bad_lines": bad}
            t["deferred_open"] = deferred_open_count(Path(t["_dir"]))
            t["next_action"] = task_next_action(
                root, t, completed_ids=completed_ids, staged_loader=_lazy_staged)
        print(json.dumps({"tasks": all_tasks}, ensure_ascii=False, indent=2))
        return 0

    print(f"atlas workflow 任务台账（共 {len(all_tasks)} 项）：")
    for t in all_tasks:
        stat = t.get("status", "unknown")
        icon = "✓" if stat == "completed" else ("▶" if stat == "in_progress" else "○")
        suffix = " [archived]" if t.get("_archived") else ""
        print(f"  {icon} [{t['id']}] {t.get('title')} ({stat}){suffix}")
        if t.get("acs"):
            print(f"      ACs: {', '.join(t['acs'])}")
        # 尝试记账 + deferred 聚合（含归档卡：归档路径已知可读）
        rows, bad = _task_attempts(tasks_dir, t)
        charged = sum(1 for r in rows if r.get("charged") is True)
        notes: list[str] = []
        if rows or bad:
            notes.append(f"attempts: charged {charged}，"
                         f"uncharged {max(len(rows) - charged, 0)}"
                         + (f"，坏行 {bad}" if bad else ""))
        open_def = deferred_open_count(Path(t["_dir"]))
        if open_def:
            notes.append(f"deferred 开放 {open_def}")
        if notes:
            print(f"      {'；'.join(notes)}")
        if not t.get("_archived"):
            na = task_next_action(root, t, completed_ids=completed_ids, staged_loader=_lazy_staged)
            cmd = na.get("command") or ""
            summary = na.get("summary") or ""
            if cmd and summary:
                print(f"      下一步: {cmd}（{summary}）")
            elif summary:
                print(f"      下一步: {summary}")
    return 0


def cmd_progress(args: argparse.Namespace, root: Path) -> int:
    """只读进度探针（RFC-20261122-02）：聚合四格既有证据，不写盘、不改状态、不做 AC 级判定。"""
    if not args.unit:
        return die("progress 步骤必须指定 --unit <ID>")
    if getattr(args, "dry_run", False):
        print(f"$ # progress dry-run：只读探针，不写盘、不改状态（探针本身即只读）")
        return 0
    snap = progress_snapshot(root, args.unit)
    if args.json:
        print(json.dumps(snap, ensure_ascii=False, indent=2))
        return 0
    print(render_progress(snap))
    return 0


def _has_staged_changes(root: Path, trees: list[str] | None = None) -> bool:
    if trees and len(trees) > 1:
        return bool(change_set.staged_files(root, [{"root": t} for t in trees]))
    try:
        pr = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=str(root),
                            capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return False
    return pr.returncode == 0 and bool(pr.stdout.strip())


def _staged_files(root: Path) -> list[str]:
    """暂存区改动清单（--no-renames：改名两侧都算改动，防丢旧路径的机制篇命中）。"""
    return change_set.staged_files(root)


def _with_unit(args: argparse.Namespace, unit: str, *, lock_held: bool | None = None) -> argparse.Namespace:
    ns = argparse.Namespace(**vars(args))
    ns.unit = unit
    if lock_held is not None:
        ns._lock_held = lock_held
    return ns


def cmd_run(args: argparse.Namespace, root: Path) -> int:
    """跑通闭环：Plan -> Dispatch -> Verify -> Finish。

    前置：实现已按派工单完成并 `git add` 暂存（Atlas 不写业务实现）。
    暂存区为空时停在 Dispatch 之后，给出下一步指令并返回 2。
    """
    sol_rc = _solution_root_reject(root, "run")
    if sol_rc is not None:
        return sol_rc
    raw_req = getattr(args, "requirement", None)
    if raw_req is None or not str(raw_req).strip():
        return die(
            "缺少 --requirement <需求落点>：每张任务卡必须从需求落点领取（requirement 模式）；"
            "先运行 `atlas workflow requirement --slug <slug> --text <文本>` 建落点并置 "
            "**状态**：已确认，再 `atlas workflow run --unit <ID> --requirement <落点>`",
            code=2)
    req_root, req_err = _resolve_plan_requirement(root, str(raw_req))
    if req_err:
        return die(req_err)
    assert req_root is not None
    try:
        req_rel = logical_requirement_root_ref(root, req_root)
    except (LayoutError, OSError) as exc:
        return die(f"需求落点不可读或布局非法：{exc}")
    gate = requirement_card_gate(
        root, {"id": args.unit, "requirement_root": req_rel}, phase="plan")
    if not gate["ok"]:
        return die(gate["message"], code=2)
    if args.dry_run:
        print("$ # run dry-run：plan → dispatch → verify → finish（不写盘、不改状态）")
        return 0
    sub_args = _with_unit(args, args.unit, lock_held=True)
    print(f"=== [1/4] 执行 Plan 规划阶段 ===")
    planned = _plan(sub_args, root)
    if isinstance(planned, int):
        return planned

    print(f"\n=== [2/4] 执行 Dispatch 分发派单 ===")
    run_unit = _dispatch(sub_args, root, planned_ids=planned)
    if isinstance(run_unit, int):
        return run_unit

    if not _has_staged_changes(root):
        rerun = f"--unit {args.unit}"
        if getattr(args, "requirement", None):
            rerun += f' --requirement "{args.requirement}"'
        print(f"\n=== [3/4] Verify 暂不执行：暂存区为空 ===")
        print(f"  派工单：.atlas/tasks/{run_unit}/dispatch.md")
        print(f"  请实现并 `git add` 后重跑 `atlas workflow run {rerun}`"
              f"（或 `atlas workflow verify --unit {run_unit}`）")
        return 2

    print(f"\n=== [3/4] 执行 Verify 独立审查验收 ===")
    rc = cmd_verify(_with_unit(sub_args, run_unit, lock_held=True), root)
    if rc != 0:
        print(f"Verify 未通过，工作流终止在当前单元。修复后可重试 verify。")
        return rc

    print(f"\n=== [4/4] 执行 Finish 确认收口 ===")
    return cmd_finish(_with_unit(sub_args, run_unit, lock_held=True), root)


WORKTREE_ASM_SKIP = ("tasks", "spec", "runs")  # tracked / 运行态，不随装配拷贝

REQUIREMENTS_INDEX_REL = "product/requirements/_index.md"


def _run_git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(root), text=True, capture_output=True)


def _copy_worktree_assembly(root: Path, dest: Path) -> list[str]:
    """把当前工作树 `.atlas` 的装配件（除 tasks/spec/runs）拷到新 worktree。

    新 worktree 出来是未装配态（`.atlas/*` 未入库，只 tasks/spec 跟踪）⇒ 并行
    worktree 试点 F1 的解法（原来要手工跑源包 install.sh --update）。"""
    src_atlas = root / ".atlas"
    copied: list[str] = []
    if not src_atlas.is_dir():
        return copied
    dst_atlas = dest / ".atlas"
    dst_atlas.mkdir(parents=True, exist_ok=True)
    for entry in sorted(src_atlas.iterdir()):
        if entry.name in WORKTREE_ASM_SKIP or entry.is_symlink():
            continue
        target = dst_atlas / entry.name
        if entry.is_dir():
            shutil.copytree(entry, target, dirs_exist_ok=True)
        else:
            shutil.copy2(entry, target)
        copied.append(entry.name)
    return copied


def cmd_worktree(args: argparse.Namespace, root: Path) -> int:
    """并行 worktree 辅助（2026-12-24，试点 F1/F2/F3 打包）。

    `action=init`：建分支 `wt-<name>` 的 worktree → 拷 `.atlas` 装配件（除
    tasks/spec/runs）→ 新树跑 `refresh_structure --chain --advance-baseline`
    （重锚工作树的结构事实）。
    `action=merge`：`git merge wt-<name>`；若冲突只在派生索引
    `product/requirements/_index.md` ⇒ 取 ours + 重生成该索引解冲突并自动
    commit（其它冲突留给人工，不自动 abort）。
    """
    name = str(getattr(args, "name", "") or "").strip()
    if not name or "/" in name or "\\" in name or name.startswith("-"):
        return die("worktree 需要合法 --name（分支名 = wt-<name>）")
    branch = f"wt-{name}"
    action = args.action
    if action == "init":
        dest = (Path(args.path).expanduser() if args.path
                else root.parent / f"{root.name}-wt-{name}")
        dest = dest.resolve()
        if bool(getattr(args, "dry_run", False)):
            print(f"[dry-run] 将建 worktree {dest}（分支 {branch}）+ 拷 .atlas 装配件 + "
                  "refresh baseline")
            return 0
        if dest.exists():
            return die(f"目标路径已存在：{dest}")
        g = _run_git(root, "worktree", "add", "-b", branch, str(dest), "HEAD")
        if g.returncode != 0:
            return die(f"git worktree add 失败：{(g.stderr or g.stdout).strip()}")
        copied = _copy_worktree_assembly(root, dest)
        refreshed = None
        rs = dest / ".atlas" / "scripts" / "refresh_structure.py"
        if rs.is_file():
            r = subprocess.run([sys.executable, str(rs), "--root", str(dest),
                                "--chain", "--advance-baseline"],
                               text=True, capture_output=True)
            refreshed = r.returncode
        if args.json:
            print(json.dumps({"action": "init", "worktree": str(dest), "branch": branch,
                              "copied": copied, "refresh_rc": refreshed},
                             ensure_ascii=False))
        else:
            print(f"worktree 就绪：{dest}（分支 {branch}；装配拷贝 {len(copied)} 项；"
                  f"refresh rc={refreshed}）")
            print("下一步：cd 进该 worktree → atlas workflow requirement/plan/dispatch → "
                  "实现 + git add → verify → finish → git commit")
        return 0
    if action == "merge":
        if bool(getattr(args, "dry_run", False)):
            print(f"[dry-run] 将合并 {branch}（仅冲突在 {REQUIREMENTS_INDEX_REL} 时自动并集）")
            return 0
        state = post_merge_check.pre_merge_state(root, branch)
        pre_check = (None if getattr(args, "no_check", False)
                     else post_merge_check.run_check(root, HERE))

        def _merged(auto_resolved: list[str] | None = None) -> int:
            """合并成功后的收尾：按合并前基线归因的合并后快检 + 出声 + 退出码。"""
            payload = {"action": "merge", "branch": branch, "status": "merged"}
            if auto_resolved:
                payload["auto_resolved"] = auto_resolved
            if getattr(args, "no_check", False):
                pmc = {"status": "skipped", "fails": [], "introduced_fails": [],
                       "pre_existing_fails": [], "duration_ms": 0, "detail": "--no-check"}
            else:
                pmc = post_merge_check.attribute_baseline(
                    post_merge_check.run_check(root, HERE), pre_check)
            if pmc["status"] == "FAIL":
                pmc["revert_hint"] = post_merge_check.revert_hint(root, state)
            elif pmc.get("pre_existing_fails"):
                pmc["revert_hint"] = {
                    "case": "pre_existing_only", "hint": None,
                    "message": "合并后失败均为合并前已存在的存量失败，不给撤销本次合并建议。"}
            else:
                pmc["revert_hint"] = {"case": str(pmc.get("status") or "ok"),
                                      "hint": None, "message": ""}
            payload["post_merge_check"] = pmc
            if args.json:
                print(json.dumps(payload, ensure_ascii=False))
            else:
                said = f"已合并 {branch}"
                if auto_resolved:
                    said += f"；自动并集了 {REQUIREMENTS_INDEX_REL}（重生成）"
                if pmc["status"] == "skipped":
                    print(f"{said}（--no-check：已跳过合并后快检）")
                else:
                    print(said)
                    for ln in post_merge_check.render_text(pmc):
                        print(ln)
            return EXIT_GATE_FAIL if pmc["status"] == "FAIL" else 0

        g = _run_git(root, "merge", branch, "--no-edit")
        if g.returncode == 0:
            return _merged()
        u = _run_git(root, "diff", "--name-only", "--diff-filter=U")
        conflicted = [ln.strip() for ln in (u.stdout or "").splitlines() if ln.strip()]
        if conflicted and set(conflicted) <= {REQUIREMENTS_INDEX_REL}:
            _run_git(root, "checkout", "--ours", "--", REQUIREMENTS_INDEX_REL)
            try:
                from _support.workflow_plan import write_requirements_index
                warn = write_requirements_index(root)
            except Exception as exc:  # noqa: BLE001 — 解冲突失败按文本报告
                warn = f"{type(exc).__name__}: {exc}"
            if warn:
                return die(f"索引重生成失败（{warn}）；冲突原样保留，请手工处理：{conflicted}")
            _run_git(root, "add", REQUIREMENTS_INDEX_REL)
            c = _run_git(root, "commit", "--no-edit")
            if c.returncode != 0:
                return die(f"merge 提交失败：{(c.stderr or c.stdout).strip()}")
            return _merged([REQUIREMENTS_INDEX_REL])
        if not args.json:
            if conflicted:
                print(f"合并 {branch} 有冲突未自动解：{conflicted}；解决后 git add + "
                      "git commit，再 atlas_check --fast")
            else:
                print(f"合并 {branch} 失败（无冲突标记）："
                      f"{(g.stderr or g.stdout).strip()}")
        return 1
    return die(f"未知 worktree action：{action}")


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=argparse.SUPPRESS, help="项目根目录（缺省当前目录）")
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="输出 JSON 格式结果")
    common.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS, help="干跑演练，不写真实产物")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".", help="项目根目录（缺省当前目录）")
    ap.add_argument("--json", action="store_true", default=False, help="输出 JSON 格式结果")
    ap.add_argument("--dry-run", action="store_true", default=False, help="干跑演练，不写真实产物")

    sub = ap.add_subparsers(dest="subcommand", required=True)

    # plan
    p_plan = sub.add_parser("plan", help="根据需求分解任务并生成任务卡 (Task Cards)", parents=[common])
    p_plan.add_argument("--unit", required=True, help="大任务标识")
    p_plan.add_argument("--requirement",
                        help="需求落点（必填；实体目录 / requirement.md / 逻辑 slug / 裸 CHG-id/BUG-id / requirements 根相对形态 <base>/bugs|changes/<ID> / 唯一归档回落；普通文本或普通文件 exit 2；单卡可在确认稿元数据区用 **认领 AC**/**参照 AC** 显式声明）")
    p_plan.add_argument("--prune-orphans", action="store_true",
                        help="删除本轮不再生成的纯机器骨架 todo 孤儿卡（默认只报告；在途/含人工产物/跨需求卡始终保留）")
    p_plan.add_argument("--paths", nargs="+", default=None,
                        help="本次需求涉及的改动路径 glob（写入任务卡，派发时用于最小上下文注入）")

    # requirement（RFC-20261222-01：创建需求落点）
    p_req = sub.add_parser("requirement", help="创建需求落点（requirements/<slug>/，默认写盘）",
                           parents=[common])
    p_req.add_argument("--slug", required=True, help="需求落点 slug")
    src = p_req.add_mutually_exclusive_group(required=True)
    src.add_argument("--text", help="需求正文文本")
    src.add_argument("--from-file", help="从文件读取需求正文")
    p_req.add_argument("--title", help="确认稿标题（缺省取正文首个标题或 slug）")

    # migrate-legacy（RFC-20261222-01：旧活跃直填卡一次性迁移，默认 dry-run）
    p_mig = sub.add_parser("migrate-legacy",
                           help="旧活跃直填卡一次性迁移到 requirement 模式（默认 dry-run；--apply 才写）",
                           parents=[common])
    p_mig.add_argument("--unit", help="单张旧卡 ID")
    p_mig.add_argument("--all", action="store_true", help="迁移全部活跃旧卡（逐卡独立）")
    p_mig.add_argument("--slug", help="落点 slug（仅 --unit；缺省由 --unit 派生）")
    src_m = p_mig.add_mutually_exclusive_group()
    src_m.add_argument("--text", help="覆盖正文源（仅 --unit）")
    src_m.add_argument("--from-file", help="从文件覆盖正文源（仅 --unit）")
    p_mig.add_argument("--apply", action="store_true", help="真正写落点并改写卡文件")

    # dispatch
    p_disp = sub.add_parser("dispatch", help="提取最小上下文并向执行侧分发任务", parents=[common])
    p_disp.add_argument("--unit", help="指定分发的任务标识（默认自动调度就绪任务）")
    p_disp.add_argument("--paths", nargs="+", default=None,
                        help="改动路径/目录（按 paths: 索引只注入命中的规范；缺省读任务卡）")

    # context
    p_ctx = sub.add_parser("context", parents=[common],
                           help="只读查询：按文件路径查看命中的结构规范（不写盘、不改状态）")
    p_ctx.add_argument("--paths", nargs="+", default=None, help="改动文件/目录（可多个）")
    p_ctx.add_argument("--unit", help="从任务卡取改动路径/受影响域（无 --paths 时生效）")

    p_ver = sub.add_parser("verify", help="对当前暂存区运行独立审查", parents=[common])
    p_ver.add_argument("--unit", required=True, help="被检验的任务标识")
    p_ver.add_argument("--staged", action="store_true", default=True, help="审查暂存区（默认开启）")
    add_rebind_argument(p_ver)
    p_ver.add_argument("--check-cmd",
                       help="执行确定性检查（工具链，如 lint / typecheck）；"
                            "verify 默认不跑项目测试，命令见结论面的提示行")
    p_ver.add_argument("--round", type=int, help="审查轮次（缺省按已有 findings 自动递增）")
    p_ver.add_argument("--resolves", help="跨轮关闭声明文件（上一轮 findings 的处置）")
    p_ver.add_argument("--escalate-to", help="round ≥ 4 升级复议人/团队（透传 review）")
    p_ver.add_argument("--escalate-reason", help="round ≥ 4 升级复议理由（透传 review）")
    p_ver.add_argument("--escalate-approved-by", help="round ≥ 4 升级复议批准人（透传 review）")
    p_ver.add_argument("--tree", action="append", default=None,
                       help="可重复：声明树根（相对清单根；缺省按 solution 声明或最近报告）")

    # finish
    p_fin = sub.add_parser("finish", help="检验审查证明并收口任务", parents=[common])
    p_fin.add_argument("--unit", required=True, help="收口的任务标识")
    p_fin.add_argument("--force", action="store_true", help="强制收口（跳过 review.json 存在性检查）")

    # status
    p_stat = sub.add_parser("status", help="查看当前所有任务流转状态", parents=[common])
    p_stat.add_argument("--unit", help="查看指定任务")
    p_stat.add_argument("--all", action="store_true",
                        help="包含 .atlas/tasks/archive/<YYYY-MM>/ 中已归档的任务")

    # progress（RFC-20261122-02 只读探针）
    p_prog = sub.add_parser("progress", parents=[common],
                            help="只读进度探针：聚合派工/暂存/审查轮次/覆盖矩阵四格"
                                 "（不写盘、不改状态、不做 AC 级判定）")
    p_prog.add_argument("--unit", required=True, help="进度查询的任务标识（须精确 ID，组标识会列成员）")

    # archive
    p_arc = sub.add_parser("archive", parents=[common],
                           help="把已 completed 的活跃任务迁入 .atlas/tasks/archive/<YYYY-MM>/"
                                "（幂等一次性迁移）")
    p_arc.add_argument("--unit", help="只归档指定任务（缺省归档全部 completed）")

    # run (一键全流程)
    p_run = sub.add_parser("run", help="串联闭环（Plan -> Dispatch -> Verify -> Finish；需先按派工单实现并暂存）", parents=[common])
    p_run.add_argument("--unit", required=True, help="大任务标识")
    p_run.add_argument("--requirement",
                       help="需求落点（必填；只收需求落点；普通文本/普通文件 exit 2；落点含 split.md 时按声明拆组卡；单卡可在确认稿元数据区用 **认领 AC**/**参照 AC** 显式声明）")
    p_run.add_argument("--prune-orphans", action="store_true",
                       help="删除本轮不再生成的纯机器骨架 todo 孤儿卡（默认只报告；在途/含人工产物/跨需求卡始终保留）")
    p_run.add_argument("--paths", nargs="+", default=None,
                       help="改动路径/目录（plan 写入任务卡，dispatch 时用于最小注入）")
    p_run.add_argument("--check-cmd", help="确定性检查命令")
    p_run.add_argument("--round", type=int, help="审查轮次（缺省自动递增）")
    p_run.add_argument("--resolves", help="跨轮关闭声明文件")
    p_run.add_argument("--escalate-to", help="round ≥ 4 升级复议人/团队（透传 review）")
    p_run.add_argument("--escalate-reason", help="round ≥ 4 升级复议理由（透传 review）")
    p_run.add_argument("--escalate-approved-by", help="round ≥ 4 升级复议批准人（透传 review）")
    p_run.add_argument("--force", action="store_true", help="允许无报告强制收口（测试用）")

    # fact-snapshot（RFC-20261128-01-B3 D1：变更包事实快照登记，mutating 写落点元数据块）
    p_snap = sub.add_parser("fact-snapshot", help="登记/刷新需求变更包 fact_snapshot（要求工作树已提交）", parents=[common])
    p_snap.add_argument("--requirement", required=True, help="需求落点路径或逻辑 slug")
    p_snap.add_argument("--force", action="store_true", help="已拆态刷新须显式（防静默再基线化漂移内容）")
    p_snap.add_argument("--check", action="store_true", help="预演：只重算报告差异，不写")

    # preview（B3 D7：目标态预览，只读）
    p_prev = sub.add_parser("preview", help="目标态预览：快照基线 + delta 投影（只读，先对账）", parents=[common])
    p_prev.add_argument("--requirement", required=True, help="需求落点路径或逻辑 slug")
    p_prev.add_argument("--out", help="落盘到落点来源材料区（缺省 stdout）")

    # worktree（2026-12-24，并行 worktree 试点 F1/F2/F3 打包）
    p_wt = sub.add_parser("worktree",
                          help="并行 worktree 辅助：init（建树+拷装配+refresh baseline）/ "
                               "merge（合回+并集 requirements/_index.md）",
                          parents=[common])
    p_wt.add_argument("action", choices=("init", "merge"))
    p_wt.add_argument("--name", required=True, help="worktree 短名（分支 = wt-<name>）")
    p_wt.add_argument("--path", help="init 目标路径（缺省 ../<仓名>-wt-<name>）")
    p_wt.add_argument("--no-check", action="store_true", default=argparse.SUPPRESS,
                      help="merge：跳过合并前基线与合并后快检（缺省先跑基线快检再跑合后快检，"
                           "仅本次合并新引入/加重失败判退出 1 并给撤销命令）")

    # sync-changes（RFC-20261224-01：存量已收口未并入 base 的变更节点预览 / 补并）
    p_sync = sub.add_parser("sync-changes",
                            help="存量已收口未并入 base 的变更节点：只读预览三态 / --apply 并入",
                            parents=[common])
    p_sync.add_argument("--requirement", required=True,
                        help="需求落点（base 或其下任一节点；实体路径 / 逻辑 slug）")
    p_sync.add_argument("--apply", action="store_true",
                        help="执行并入（缺省只读预览；--dry-run 叠加时仍按预览处理）")

    args = ap.parse_args()
    root = Path(args.root).resolve()

    dispatch_map = {
        "plan": cmd_plan,
        "requirement": cmd_requirement,
        "migrate-legacy": cmd_migrate_legacy,
        "dispatch": cmd_dispatch,
        "context": cmd_context,
        "verify": cmd_verify,
        "finish": cmd_finish,
        "status": cmd_status,
        "progress": cmd_progress,
        "archive": cmd_archive,
        "run": cmd_run,
        "fact-snapshot": cmd_fact_snapshot,
        "preview": cmd_preview,
        "worktree": cmd_worktree,
        "sync-changes": cmd_sync_changes,
    }
    handler = dispatch_map.get(args.subcommand)
    if not handler:
        return die(f"未知子命令：{args.subcommand}")
    try:
        if args.subcommand in ("migrate-legacy", "sync-changes"):
            # sync-changes 同 migrate-legacy 口径：只有显式 --apply 才 mutating
            # （merge_change_into_base 是非原子读改写，--apply 必须持写锁，A-M1）
            mutating = bool(getattr(args, "apply", False)) and not bool(
                getattr(args, "dry_run", False))
        else:
            mutating = args.subcommand in ("plan", "requirement", "dispatch", "verify", "finish",
                                           "archive", "run", "fact-snapshot", "worktree")
        if mutating and not getattr(args, "dry_run", False):
            with WriteLock(root, holder=f"workflow-{args.subcommand}", unit=getattr(args, "unit", None) or ""):
                args._lock_held = True
                return handler(args, root)
        return handler(args, root)
    except WriteLockError as exc:
        if args.subcommand == "verify":
            return _verify_paused(args, args.unit, "environment", f"写链互斥锁冲突：{exc}")
        return die(f"写链互斥锁冲突：{exc}", code=2)
    except (PlanError, LayoutError) as exc:
        return die(str(exc))


if __name__ == "__main__":
    from _support.win_compat import ensure_utf8_stdio
    ensure_utf8_stdio()
    sys.exit(main())
