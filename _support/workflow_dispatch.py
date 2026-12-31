#!/usr/bin/env python3
"""Atlas Workflow Dispatch —— 最小上下文装配与分发派单引擎 (Phase Implement)。

职责：
1. 选取就绪的下一个子任务（前置依赖已全部 completed）；
2. 进行最小上下文提取（Curated Context）：只提取当前任务卡、受影响域的 AC 指针、测试用例分片，
   坚决不注入全仓无关 spec 噪音；
3. 生成派工单指令文件（`dispatch.md`），供执行子代理或开发者查阅；
4. 将任务状态原子流转至 `in_progress`。

纯标准库实现。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from _support.layout import load_layout
from _support.workflow_plan import load_tasks, PlanError, atomic_write_json
from _support.workflow_context import render_specs, select_specs
from _support.recall import (
    MANIFEST_FILE, build_dispatch_manifest, freeze_prediction_snapshot, render_manifest_section,
)


class DispatchError(ValueError):
    """派单调度异常。"""


def get_next_runnable_task(tasks_root: Path) -> dict | None:
    """寻找下一个可执行的任务（在途或待办，且依赖均已 completed）。

    completed 集含归档任务（归档卡依赖可满足）；候选只取活跃卡。
    归档区账本损坏时回落仅活跃集 + stderr WARN（不令自动派发从可用变 die）。
    """
    try:
        all_tasks = load_tasks(tasks_root, include_archived=True)
    except PlanError as exc:
        print(f"WARN: 归档/任务账本损坏或存在重复 ID，自动派发回落仅活跃集"
              f"（{exc}）；`dispatch --unit` 同样受归档坏账影响，请先修归档区"
              "（`atlas workflow status --all` 可复现）", file=sys.stderr)
        all_tasks = load_tasks(tasks_root)
    completed_ids = {t["id"] for t in all_tasks if t.get("status") == "completed"}
    return first_runnable([t for t in all_tasks if not t.get("_archived")], completed_ids)


def first_runnable(active: list[dict], completed_ids: set[str]) -> dict | None:
    """重排后的在途卡也要满足当前依赖，再按传入顺序选待办卡。"""
    for status in ("in_progress", "todo"):
        for t in active:
            if t.get("status") == status and all(d in completed_ids for d in (t.get("depends_on") or [])):
                return t
    return None


def _as_list(value) -> list[str]:
    """路径 / 域字段既可能是 list 也可能是单个字符串；空值归一为空列表。"""
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [str(v) for v in value if str(v).strip()]


def assemble_curated_context(root: Path, task: dict,
                             scope_paths: list[str] | None = None) -> str:
    """组装当前任务的最小上下文注入包。

    `scope_paths` = 本次改动文件/目录；缺省回落到任务卡的 `paths` 字段。
    只注入命中 `paths:` 的规范（最多 3 份），不注入全仓无关 spec。
    """
    root = root.resolve()
    t_id = task["id"]
    t_dir = Path(task.get("_dir") or (root / ".atlas" / "tasks" / t_id))
    # 显式 `--paths`（含空串）与「任务卡没有路径」要区分：前者不回落兜底，
    # 后者才允许走 `**` 导航兜底。
    if scope_paths is not None:
        scopes: list[str] | None = _as_list(scope_paths)
    else:
        scopes = _as_list(task.get("paths")) or None

    lines = [
        f"# 任务派发执行单 (Task Dispatch) — {task.get('title')}",
        "",
        f"**任务编号**：`{t_id}`",
        f"**状态**：`in_progress`",
        "",
        "## 1. 任务需求 (Task Card)",
    ]

    prd_file = t_dir / "prd.md"
    if prd_file.is_file():
        lines.append(prd_file.read_text(encoding="utf-8").strip())
    else:
        lines.append(f"需求卡路径：`{prd_file.relative_to(root)}`（文件未找到）")

    lines.extend([
        "",
        "## 2. 权威验收标准 (AC Scope)",
    ])
    acs = task.get("acs") or []
    if acs:
        lines.append("请逐项对照以下验收标准实现业务逻辑：")
        lines.extend(f"- **`{ac}`**" for ac in acs)
    else:
        lines.append("- （无直接关联的业务 AC，遵循常规代码规范及单元测试）")

    # 关联受影响域 PRD 指针
    domains = _as_list(task.get("affected_domains"))
    lines.extend([
        "",
        "## 3. 受影响域架构透镜 (Domain Focus)",
    ])
    if domains:
        lay = load_layout(root)
        for d in domains:
            domain_fact = lay.domain_fact(d)
            if domain_fact.is_file():
                lines.append(f"- 业务域 `{d}` 产品事实索引：`{domain_fact.relative_to(root)}`")
            else:
                lines.append(f"- 业务域 `{d}`")
    else:
        lines.append("- 通用基础设施 / 跨域")

    # 最小结构上下文：按改动路径 / 受影响域自动注入
    spec_set = select_specs(root, paths=scopes, domains=domains)
    lines.extend([
        "",
        render_specs(spec_set, scope_paths=scopes, domains=domains),
    ])

    lines.extend([
        "",
        "## 5. 执行规范与完成定义 (Instructions for Agent)",
        "1. 请依据上述需求卡与 AC 断言完成代码修改；严格受限于本卡 `paths` / AC 范围，不改需求未要求的共享模型、公共查询语义与对外接口契约；",
        "2. 若实现中出现同类技术踩坑/反复纠偏（≥2 次）或明确盲区，可在暂存前按 `.atlas/shared/layout.md` §4.1 增量沉淀至 `.atlas/spec/conventions/<topic>.md`（禁改 `testid.md`、禁通用代码风格、禁 `**`）；",
        "3. 修改完成后，请执行 `git add <改动文件>` 暂存修改；",
        "4. 运行核验（`verify` = 暂存区独立审查，**不要再单独跑一次 review**；"
        "它不跑项目测试——按结论面提示行自行传 `--check-cmd`，或交给项目 CI）：",
        f"   ```bash",
        f"   atlas workflow verify --unit {t_id}",
        f"   ```",
        "5. 核验通过并生成 `review.json` 证明后，方可进行提交或进入下一任务；",
        "   核验不通过时按输出的 cause 修复后重跑，不得用 `--force` 跳过。",
        "",
    ])
    return "\n".join(lines)


def dispatch_task(root: Path, task: dict, scope_paths: list[str] | None = None) -> Path:
    """执行派单流转：冻结预测快照 + 写 dispatch-manifest + 生成 dispatch.md 并置 in_progress。

    RFC-20261127-03 R0/R6：预测必须在实现前冻结且只写一次；脏树/非 git 等前置不满足时
    快照记 `not_ready`（零新 FAIL，dispatch 照常），finish 侧据此显式 SKIP，禁止后置补造。
    """
    root = root.resolve()
    t_id = task["id"]
    t_dir = Path(task.get("_dir") or (root / ".atlas" / "tasks" / t_id))
    t_dir.mkdir(parents=True, exist_ok=True)
    scopes = (_as_list(scope_paths) if scope_paths is not None
              else _as_list(task.get("paths")))

    try:
        snapshot = freeze_prediction_snapshot(root, task, t_dir, scopes)
    except PlanError as exc:
        raise DispatchError(str(exc)) from exc

    # 写入上下文派单包（冻结先于任何写盘动作）
    ctx_text = assemble_curated_context(root, task, scope_paths=scope_paths)
    try:
        manifest = build_dispatch_manifest(root, task, scopes, snapshot, ctx_text)
    except Exception as exc:  # noqa: BLE001 —— advisory 面故障不得阻断派工（零新 FAIL）
        manifest = {
            "schema_version": 1,
            "task_id": task.get("id"),
            "prediction_id": snapshot.get("prediction_id"),
            "scope_paths": scopes,
            "warnings": [f"manifest_build_error:{exc}"],
        }
    atomic_write_json(t_dir / MANIFEST_FILE, manifest)
    ctx_text += render_manifest_section(manifest)
    dispatch_file = t_dir / "dispatch.md"
    dispatch_file.write_text(ctx_text, encoding="utf-8")

    # 更新 task.json 状态
    task_json_file = t_dir / "task.json"
    if task_json_file.is_file():
        try:
            meta = json.loads(task_json_file.read_text(encoding="utf-8"))
        except Exception:
            meta = task
    else:
        meta = task

    meta["status"] = "in_progress"
    paths = [str(p) for p in (scope_paths or []) if str(p).strip()]
    if paths:
        meta["paths"] = paths
    meta["prediction_status"] = snapshot.get("status")
    if snapshot.get("status") == "ready":
        meta["prediction_id"] = snapshot["prediction_id"]
        meta["base_commit"] = snapshot["base_commit"]
        meta["tree"] = snapshot["tree"]
    atomic_write_json(task_json_file, meta)

    return dispatch_file
