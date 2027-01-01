#!/usr/bin/env python3
"""workflow 失败原因封闭词表 + 退出码分配（RFC-20261122-07，单源模块；2026-12-23 预算门退役）。

2026-12-23 维护者拍板：verify 尝试预算门退役（阻断闸、`budget_exceeded`、`max_verify_attempts`、
`verify_attempts_tier` 档位链全删）；**attempts.jsonl 记账保留**——仍是流程足迹 `vf_fail`
（RFC-20261223-01）与消融报告 §10 的唯一数据源。

1. **cause 封闭词表（双轨）**——`charged`（实现侧需动作才能过）/ `uncharged`（前置态 / 流程顺序 /
   环境 / 留痕）；词表外一律 `unclassified` 保守标 charged。
2. **退出码封闭分配**——0=OK / 1=判定失败·门红（charged 类）/ 2=用法或前置不满足 / 流程顺序 /
   环境（uncharged 类）/ 130=中断（SIGINT 信号死亡天然产生；SIGTERM=143 落不分配区）。
   4–129 与 131+ 不分配。同一位点（如 finish 的 FinishError）不同 cause 不同码。
3. **attempts.jsonl 记账**——单写者 = `workflow verify` / `finish` 失败路径；
   `plan`/`dispatch`/`archive` 失败不入记账、无 paused_reason。读侧 fail-soft：跳过不可解析行
   并返回坏行数。
纯标准库。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# ─────────────────────────────── 退出码封闭分配 ───────────────────────────────

EXIT_OK = 0
EXIT_GATE_FAIL = 1          # 判定失败（门红/charged 失败）
EXIT_USAGE = 2              # 用法错误 / 前置不满足 / 环境异常 / 流程顺序
EXIT_INTERRUPTED = 130      # SIGINT 信号死亡天然产生；无 die() 路径发出本码
# 4–129 与 131+ 不分配（SIGTERM=143 天然落在不分配区）。

# ─────────────────────────────── cause 封闭词表（双轨） ───────────────────────

# cause -> charged。True = 计 charged（实现侧需改代码才能过）；False = 不计（前置/顺序/环境/留痕）。
CAUSES: dict[str, bool] = {
    # charged：门红 / 检查未过
    "fact_writeback_conflict": True,  # 产品事实写回失败或存在内容冲突（归档前预检或写回阶段）
    "blocking_critical": True,       # verify：有效审查报告存在阻断 Critical
    "verify_command_failed": True,   # verify/finish：显式检查未通过或中断
    "review_not_passed": True,       # finish：报告存在但 status ≠ PASS（WARN/FAIL 均阻断）
    "scope_stale": True,             # finish：v4 内容封口红（实审内容已变 / 产物误入暂存面）
    "review_worktree_stale": True,   # finish：审查后工作树又变化（陈旧锚不一致）
    "freshness_fail": True,          # finish：结构事实新鲜度门红（RFC-20261122-05）
    "e2e_red": True,                 # finish：E2E 关联用例 red（agent-pointer 口径）
    "migration_integrity": True,
    "contract_stale": True,
    "incident_evidence_missing": True,
    "incident_not_resolved": True,
    "docs_stale": True,
    "docs_owner_missing": True,
    "topology_stale": True,
    "receipt_stale": True,
    "bug_backflow_stale": True,       # finish：缺陷实现 diff 或回推产物已变化
    "bug_backflow_invalid": True,     # finish：缺陷台账/schema/决策/审查锚非法
    "increment_lineage_invalid": True,  # change/verify：增量谱系门 FAIL（RFC-20261202-01）
    # uncharged：前置态 / 顺序 / 环境 / 留痕
    "migration_unverified": False,
    "contract_unverified": False,
    "incident_unverified": False,
    "docs_unverified": False,
    "topology_unverified": False,
    "receipt_unverified": False,
    "calibration_unverified": False,
    "requirement_mode_required": False,     # verify/finish/plan：活跃旧直填卡缺 requirement_root
    "requirement_unconfirmed": False,       # 状态门 A：候选/缺状态/非法（plan 含已收口）
    "requirement_root_unresolvable": False, # requirement_root 不可解析（越界/多命中/坏归档）
    "staged_empty": False,           # verify：实现未暂存（前置态）
    "worktree_dirty": False,         # verify：工作树存在未暂存改动（前置态）
    "structure_baseline_stale": False,  # finish：结构事实基线落后（摘要不等 / commit 落后；D3）
    "bug_backflow_missing": False,    # finish：缺陷未执行 atlas bug / 缺台账
    "bug_backflow_pending": False,    # finish：回推待完成或待签字
    "bug_backflow_unstaged": False,   # finish：record/回推文档未暂存
    "bug_backflow_worktree_diverged": False,  # finish：index 与工作树分叉
    "bug_backflow_unsupported_object_type": False,  # bug/finish：symlink/gitlink/type-change
    "bug_backflow_mode_not_finish_ready": False,    # finish：range 记录改 staged 重跑
    "change_backflow_reverify_required": False,     # finish：自动回推改写后必须重跑 verify
    "no_task_card": False,           # 对账本外 / 非法 / 越界任务收口或派发
    "state_transition": False,       # 流程顺序错（未 completed 先归档、归档目标已存在等）
    "no_review_report": False,       # 审查报告缺失 / 会话待审 PENDING（流程顺序）
    "review_artifact_incomplete": False,  # 报告半截 / 缺合法 status ⇒ 需重跑审查（不扣）
    "review_executor_error": False,  # 外部审查执行器启动失败、异常退出或未生成产物
    "environment": False,            # 底层异常（git 不可用 / OSError / 报告不可读）
}
FALLBACK_CAUSE = "unclassified"      # 词表外一律保守扣（fallback）
CHARGED_DEFAULT = True

# 闭环性自检（模块加载即断言；防词表手滑写出第三态值）
assert all(isinstance(v, bool) for v in CAUSES.values()), "cause 词表必须双轨布尔"


def is_charged(cause: str) -> bool:
    """cause 是否计 charged；词表外保守计 charged（unclassified 语义）。"""
    return CAUSES.get(cause, CHARGED_DEFAULT)


def exit_code_for(cause: str) -> int:
    """cause → 退出码：charged（含 fallback）⇒ 1；uncharged ⇒ 2。"""
    return EXIT_GATE_FAIL if is_charged(cause) else EXIT_USAGE


# ─────────────────────────────── attempts.jsonl 记账 ──────────────────────────

def attempts_path(tasks_root: Path, unit: str) -> Path:
    """任务卡 attempts 台账落点（随卡归档，历史保留）。"""
    return Path(tasks_root) / unit / "attempts.jsonl"


def record_attempt(tasks_root: Path, unit: str, *, cmd: str, cause: str) -> dict:
    """追加一行 `{ts, unit, cmd, cause, charged}`（单写者 = verify/finish 失败路径）。

    词表外 cause 归 fallback（保守扣）。写失败只 WARN 不反噬主流程（观测面纪律）。
    返回写入的行（供调用方复用）。"""
    cause = cause if cause in CAUSES else FALLBACK_CAUSE
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "unit": unit,
        "cmd": cmd,
        "cause": cause,
        "charged": is_charged(cause),
    }
    path = attempts_path(tasks_root, unit)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"WARN（attempts 记账失败）: {exc}", file=sys.stderr)
    return row


def load_attempts(tasks_root: Path, unit: str) -> tuple[list[dict], int]:
    """fail-soft 读 attempts 台账：跳过不可解析行（半行 JSON 等），返回 `(行列表, 坏行数)`。

    缺文件 ⇒ `([], 0)`（旧卡零回填，RFC-20261122-07 §5.3）。"""
    path = attempts_path(tasks_root, unit)
    if not path.is_file():
        return [], 0
    rows: list[dict] = []
    bad = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(data, dict):
            rows.append(data)
        else:
            bad += 1
    return rows, bad

