#!/usr/bin/env python3
"""impact 对账门 —— `impact.json` 预测集 vs 收口时实际 git diff 的**双向差集**（B191-1，2026-10-07）。

**病根**（`3509 §B191-1` / 决策 `3507 BB` 决策 3）：图谱批 1 的 `impact.json` 只是 advisory
附件——「预测失准」与「越界改动」都靠人眼，对账门是图谱线从「省时间」升格为「有牙」的
最后一步。本器在收口时把两集合摆上台面：

  - **漏报（miss）** = 实际 diff 有、预测集没有 —— 改动落在了影响面基准之外（最危险：
    要么影响面预测漏了真波及，要么改了申报范围外的文件）；
  - **多报（over）** = 预测集有、实际 diff 没有 —— 预测偏宽（name 级静态面的已知属性，
    量化「命中率」的分母；观察窗与升档分档判据见 `shared/gates.md` 2.1 本门行）。

**唯一实现**（RFC-20261127-03 §0.3-5）：finish 自动调度、CLI 手动调度与 recall_report
都消费本模块产物，不另写业务对账。

判据（全部可机器判）：

  1. `impact.json` 存在且可解析（**报告不存在 = 未跑影响面，SKIP 不是通过**，exit 3）；
  2. **基准一致性**：报告 `head` ≠ 当前 HEAD ⇒ WARN 指名两个 head（报告生成后有过提交，
     差集解释权归人，不得静默对账）；`--diff-base` ≠ `inputs.diff_base` ⇒ WARN 指名；
  3. predicted 集 = `touched_files` ∪ `inputs.paths` ∪ ⋃`layers[].files`；actual = 
     `git diff --name-only <diff-base>`（与 impact_report 的 `--diff-base` 同语义）；
  4. 双向差集非空 ⇒ **WARN** + 双侧逐文件指名（WARN 不置红——升 FAIL 的观察窗规则见
     `shared/gates.md` 2.1 本门行）。

v2 报告（RFC-20261127-03 F1，存在实现前预测快照 `prediction-snapshot.json` 时）：

  - `prediction_id/prediction_head` 绑定预测时点，base 取快照 `base_commit`；
  - actual = `git diff --name-only <base>` ∪ `git ls-files --others`，去显式排除面
    （任务自有 `.atlas/tasks/<ID>/`、运行时前缀、评审产物、已申报本地面）；
  - `file_states` 逐文件 known/cold/stale/invalid 取**预测时 FRAS 快照**分类
    （R2/R3；不得回看收口补行）；
  - `predicted_digest` = sha256(sorted(predicted))，与 `recall_report` 同构；
  - F2 分类：`miss_known/miss_cold/miss_stale/miss_invalid`（actual 中未预测的文件按
    预测时账状态拆分）、`cross_domain_leak`（声明域外的实际文件）、`waiver`（P3 填，P2 恒 null）。
  - 无快照 / 快照未就绪 / 缺 manifest 时不允许后置补造：finish 通道
    （`require_prediction=True`）写 `impact-reconcile.skip.json` 显式 SKIP；
    手动 CLI 保持 v1 旧格式与旧 actual 语义（不含 untracked）只读兼容。

用法：

    python3 impact_reconcile.py --root <项目根> --task <需求ID> [--diff-base <git ref>]

退出码：0 = ok / WARN（带明细）；3 = SKIP（impact.json 缺失 / 不可解析 / 非 git 仓库）。
纯标准库 + 复用 `scripts/impact_report.py` 的 git 调用形态。

**盲区（显式）**：v1 手动通道 untracked 文件不在 `git diff` 内（与 impact_report 同语义）；
v2 已覆盖 untracked，但排除面之外的解释权仍归人；对账只判**文件级**（符号级归语义审查）；
本器只读业务事实，不替人解释差集。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SCRIPT = "impact-reconcile"
MAIN_FILE = "impact-reconcile.json"
SKIP_FILE = "impact-reconcile.skip.json"
SNAPSHOT_FILE = "prediction-snapshot.json"
MANIFEST_FILE = "dispatch-manifest.json"
EXCLUSION_POLICY_VERSION = 1
RUNTIME_PREFIXES = (".atlas/runs/", ".adapter-out/")

PKG_ROOT = Path(__file__).resolve().parents[1]
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))
from _support import change_set  # noqa: E402
from _support.layout import review_artifact_prefixes  # noqa: E402


class ReconcileError(RuntimeError):
    """对账基础设施错误（git 调用失败 / 参数不足）。"""


def die(msg: str) -> None:
    print(f"[{SCRIPT}] FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def git(root: Path, *args: str) -> str:
    pr = subprocess.run(["git", *args], cwd=str(root), capture_output=True, timeout=30)
    if pr.returncode != 0:
        raise ReconcileError(f"git {' '.join(args)} 失败: {pr.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return pr.stdout.decode("utf-8", "surrogateescape")


def head_of(root: Path) -> str:
    pr = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=str(root),
                        capture_output=True, text=True, timeout=30)
    return pr.stdout.strip() if pr.returncode == 0 else ""


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"不是 JSON 对象：{path}")
    return data


def _predicted(report: dict) -> set[str]:
    out = set(report.get("touched_files") or [])
    out |= set((report.get("inputs") or {}).get("paths") or [])
    for layer in report.get("layers") or []:
        out |= set(layer.get("files") or [])
    return out


def predicted_digest(predicted: set[str]) -> str:
    """与 `recall_report._business_record` 同构的预测集摘要（消费面唯一口径）。"""
    return _sha(json.dumps(sorted(predicted), ensure_ascii=False))


def _declared_dirty(root: Path) -> tuple[str, ...]:
    scripts = Path(__file__).resolve().parent
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        from refresh_structure import load_local_dirty_paths  # noqa: PLC0415
        return tuple(load_local_dirty_paths(root))
    except Exception:  # noqa: BLE001 —— 装配缺脚本时按「未申报」处理（缺省安全）
        return ()


def _exclusion_policy(root: Path, task_dir: Path) -> dict:
    try:
        task_prefix = task_dir.resolve().relative_to(root.resolve()).as_posix().rstrip("/") + "/"
    except ValueError:
        task_prefix = ""
    return {
        "version": EXCLUSION_POLICY_VERSION,
        "task_prefix": task_prefix,
        "runtime_prefixes": list(RUNTIME_PREFIXES),
        "review_prefix": review_artifact_prefixes(root)[0],
        "declared": list(_declared_dirty(root)),
    }


def _excluded(path: str, policy: dict) -> bool:
    task_prefix = policy.get("task_prefix") or ""
    if task_prefix and (path + "/").startswith(task_prefix):
        return True
    if any(path.startswith(prefix) for prefix in policy.get("runtime_prefixes") or []):
        return True
    review_prefix = policy.get("review_prefix") or ""
    if review_prefix and path.startswith(review_prefix):
        return True
    for entry in policy.get("declared") or []:
        if entry.endswith("/"):
            if path.startswith(entry):
                return True
        elif path == entry:
            return True
    return False


def _tracked_diff(root: Path, base: str) -> set[str]:
    return set(filter(None, git(root, "diff", "--name-only", "-z", base, "--").split("\0")))


def _actual_v2(root: Path, base: str, policy: dict) -> tuple[list[str], list[str]]:
    tracked = _tracked_diff(root, base)
    raw = git(root, "ls-files", "--others", "--exclude-standard", "-z")
    untracked = set(filter(None, raw.split("\0")))
    candidates = tracked | untracked
    excluded = sorted(p for p in candidates if _excluded(p, policy))
    actual = sorted(p for p in candidates if not _excluded(p, policy))
    return actual, excluded


def _declared_domains(task_dir: Path) -> set[str]:
    try:
        task = _load(task_dir / "task.json")
    except (ValueError, OSError):
        return set()
    raw = task.get("affected_domains") or []
    if isinstance(raw, str):
        raw = [raw]
    return {str(d) for d in raw if str(d).strip()}


def _cross_domain_leak(root: Path, task_dir: Path, actual: set[str]) -> tuple[list[str], list[str]]:
    """实际文件域（`_meta.domains[].globs` 最长命中）不在声明域 ⇒ 越域。

    不可判定时返回显式 WARN（不得静默为空）：无声明域 / 结构 meta 或 helper 不可用。
    """
    declared = _declared_domains(task_dir)
    if not declared:
        return [], ["cross_domain_leak_unavailable:no_declared_domains"]
    scripts = Path(__file__).resolve().parent
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        from refresh_structure import domain_of  # noqa: PLC0415
    except ImportError:
        return [], ["cross_domain_leak_unavailable:structure_helper"]
    try:
        meta = _load(root / ".atlas" / "spec" / "structure" / "_meta.json")
    except (ValueError, OSError):
        return [], ["cross_domain_leak_unavailable:structure_meta"]
    domains = meta.get("domains") or []
    leak: list[str] = []
    for path in sorted(actual):
        domain = domain_of(path, domains)
        if domain and domain not in declared:
            leak.append(path)
    return leak, []


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def reconcile(root: Path, *, task_id: str | None = None, impact_path: Path | None = None,
              diff_base: str | None = None, out: Path | None = None,
              task_dir: Path | None = None, require_prediction: bool = False,
              closed_at: str | None = None) -> dict:
    """唯一对账实现：v2（有预测快照）/ v1 legacy（无快照的手动通道）/ 显式 SKIP。

    `require_prediction=True` 供 finish 使用：无实现前快照一律写 SKIP，不用收口 diff 反推预测。
    """
    root = Path(root).resolve()
    if not root.is_dir():
        raise ReconcileError(f"--root 不是目录: {root}")
    closed_at = closed_at or datetime.now().astimezone().isoformat(timespec="seconds")
    if impact_path is None and task_dir is None:
        if not task_id:
            raise ReconcileError("--task / --impact / task_dir 至少给一个")
        task_dir = root / ".atlas" / "tasks" / task_id
    if impact_path is None:
        impact_path = Path(task_dir) / "impact.json"
    impact_path = Path(impact_path).resolve()
    task_dir = Path(task_dir).resolve() if task_dir is not None else impact_path.parent

    def skip(reason: str, detail: str, **extra) -> dict:
        payload = {
            "status": "skip",
            "category": "impact-reconcile",
            "task_id": task_id,
            "closed_at": closed_at,
            "skip_reason": [reason],
            "reason_detail": detail,
            **extra,
        }
        if require_prediction:
            path = Path(out) if out else task_dir / SKIP_FILE
            _write_json(path, payload)
            payload["report"] = str(path)
        return payload

    if not (root / ".git").exists():
        return skip("not_git", "非 git 仓库（无 .git）——对账无 diff 可言")
    if not impact_path.is_file():
        return skip("impact_missing", f"impact.json 不存在: {impact_path}（影响面报告未跑——SKIP 不是通过）")
    try:
        report = _load(impact_path)
    except (ValueError, OSError) as exc:
        return skip("impact_unparseable", f"impact.json 不可解析: {exc}")
    if report.get("category") != "impact":
        return skip("not_impact", f"不是 impact 报告（category={report.get('category')!r}）")

    snapshot_path = task_dir / SNAPSHOT_FILE
    manifest_path = task_dir / MANIFEST_FILE
    snapshot: dict | None = None
    snapshot_reason = ""
    snapshot_detail = ""
    if snapshot_path.is_file():
        try:
            snapshot = _load(snapshot_path)
        except (ValueError, OSError) as exc:
            snapshot = None
            snapshot_reason = "prediction_snapshot_invalid"
            snapshot_detail = f"预测快照不可解析: {exc}"
        else:
            if snapshot.get("status") != "ready":
                snapshot_reason = str(snapshot.get("reason") or "prediction_not_ready")
                snapshot_detail = f"预测快照未就绪（{snapshot_reason}）"
                snapshot = None
    if require_prediction:
        if not snapshot_path.is_file():
            return skip("prediction_missing",
                        "实现前预测快照缺失：finish 不得用收口 diff 反推预测（RFC-20261127-03 F1）")
        if snapshot is None:
            return skip(snapshot_reason or "prediction_snapshot_invalid",
                        snapshot_detail or "预测快照不可用")
        if not manifest_path.is_file():
            return skip("manifest_missing", "dispatch-manifest.json 缺失（派工暴露集不可证）")

    v2 = snapshot is not None and manifest_path.is_file()
    warns: list[str] = []
    head_now = head_of(root)
    head_report = report.get("head") or ""
    inputs = report.get("inputs") or {}
    predicted = _predicted(report)
    digest = predicted_digest(predicted)
    weak_base = False

    if v2:
        snapshot_base = str(snapshot.get("base_commit") or "")
        if not snapshot_base:
            return skip("prediction_snapshot_invalid", "预测快照缺 base_commit")
        if diff_base and diff_base != snapshot_base:
            warns.append(f"预测快照 base 不一致：--diff-base={diff_base!r}，快照 base={snapshot_base!r}"
                         "——以快照为准")
        base = snapshot_base
        if head_report and head_report != snapshot_base:
            warns.append(f"impact 报告 head 与预测快照 base 不一致：报告 {head_report[:12]}，"
                         f"快照 {snapshot_base[:12]}——预测集可能生成于不同树")
        try:
            manifest = _load(manifest_path)
        except (ValueError, OSError) as exc:
            return skip("manifest_invalid", f"dispatch-manifest.json 不可解析: {exc}")
        manifest_prediction = manifest.get("prediction_id")
        if manifest_prediction and manifest_prediction != snapshot.get("prediction_id"):
            warns.append(f"prediction_id 不一致：manifest {manifest_prediction!r}，"
                         f"快照 {snapshot.get('prediction_id')!r}")
        policy = _exclusion_policy(root, task_dir)
        actual_list, excluded_files = _actual_v2(root, base, policy)
        actual = set(actual_list)
        sys.path.insert(0, str(PKG_ROOT))
        from _support.recall import classify_prediction_files  # noqa: PLC0415
        try:
            states, classify_warns, row_stats = classify_prediction_files(root, snapshot, actual)
        except (ValueError, OSError) as exc:
            return skip("prediction_snapshot_invalid", f"预测时 FRAS 快照不可用: {exc}")
        warns.extend(classify_warns)
    else:
        base = diff_base or inputs.get("diff_base") or ""
        if not base:
            try:
                base = str((_load(task_dir / "task.json").get("base_commit") or "") if
                           (task_dir / "task.json").is_file() else "")
            except (ValueError, OSError):
                base = ""
        if not base:
            base = head_now
            weak_base = True
        elif not diff_base:
            weak_base = True
        if not base:
            return skip("no_diff_base", "无可用的 diff 基准（无 --diff-base / inputs.diff_base / task.base_commit / HEAD）")
        if base_report := inputs.get("diff_base"):
            if diff_base and base_report != diff_base:
                warns.append(f"diff-base 不一致：报告 inputs.diff_base={base_report!r}，"
                             f"本次 --diff-base={diff_base!r}")
        if head_now and head_report and head_now != head_report:
            warns.append(f"基准 head 漂移：报告生成于 {head_report[:12] or '(空)'}，"
                         f"当前 {head_now[:12] or '(空)'}——报告生成后有过提交，差集解释权归人")
        actual = _tracked_diff(root, base)

    miss = sorted(actual - predicted)
    over = sorted(predicted - actual)
    if miss:
        warns.append("漏报（实际改动在预测集外，逐文件）：\n  - " + "\n  - ".join(miss))
    if over:
        warns.append("多报（预测集未改，命中率分母，逐文件）：\n  - " + "\n  - ".join(over))
    leak: list[str] = []
    if v2:
        leak, leak_warns = _cross_domain_leak(root, task_dir, actual)
        warns.extend(leak_warns)

    status = "warn" if warns else "ok"
    payload: dict = {
        "status": status,
        "impact": str(impact_path),
        "head_report": head_report,
        "head_now": head_now,
        "diff_base": base,
        "predicted_count": len(predicted),
        "actual_count": len(actual),
        "miss": miss,
        "over": over,
        "warns": warns,
    }
    if v2:
        by_state: dict[str, list[str]] = {"known": [], "cold": [], "stale": [], "invalid": []}
        for path in sorted(actual):
            state = states.get(path)
            if state in by_state:
                by_state[state].append(path)
        miss_set = set(miss)
        # additive 键（C）：逐文件内容哈希，供下游复算；schema_version 仍为 2，
        # recall_report 的硬校验与历史报告可比性不受影响（评审 N-3 方案①）。
        content_entries, _content_skipped = change_set.digest(
            root, sorted(actual),
            status_map={path: xy for xy, path in change_set.status_entries(root)})
        content_hashes = {item["path"]: item["sha256"] for item in content_entries}
        payload.update({
            "schema_version": 2,
            "classification_version": 1,
            "category": "impact-reconcile",
            "task_id": task_id,
            "closed_at": closed_at,
            "prediction_id": snapshot.get("prediction_id"),
            "prediction_head": snapshot.get("prediction_head"),
            "base_commit": base,
            "predicted_digest": digest,
            "actual_files": sorted(actual),
            "content_hashes": content_hashes,
            "excluded_files": excluded_files,
            "exclusion_policy_sha256": _sha(json.dumps(policy, ensure_ascii=False, sort_keys=True)),
            "file_states": states,
            "fras_row_stats": row_stats,
            "miss_known": sorted(set(by_state["known"]) & miss_set),
            "miss_cold": sorted(set(by_state["cold"]) & miss_set),
            "miss_stale": sorted(set(by_state["stale"]) & miss_set),
            "miss_invalid": sorted(set(by_state["invalid"]) & miss_set),
            "cross_domain_leak": leak,
            "waiver": None,
            "weak_base": False,
            "skip_reason": [],
            "mode": "v2",
        })
    else:
        payload.update({"schema_version": 1, "mode": "legacy", "weak_base": weak_base,
                        "note": "手动 CLI 兼容通道（v1 语义，不含 untracked）；"
                                "收口请走 finish（强制预测快照，无快照显式 SKIP）——"
                                "本通道仅诊断用，atlas 不提供补造预测命令"})
    out_path = Path(out).resolve() if out else task_dir / MAIN_FILE
    _write_json(out_path, payload)
    payload["report"] = str(out_path)
    return payload


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--task", default=None, help="需求 ID → .atlas/tasks/<ID>/impact.json")
    ap.add_argument("--impact", default=None, help="impact.json 路径（优先于 --task）")
    ap.add_argument("--diff-base", default=None,
                    help="git ref：实际改动 = diff --name-only <ref>（与 impact_report 同语义；"
                         "有预测快照时以其 base_commit 为准）")
    ap.add_argument("--out", default=None, help="对账报告落点（默认 = impact.json 同目录 impact-reconcile.json）")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        die(f"--root 不是目录: {root}")
    try:
        payload = reconcile(
            root,
            task_id=args.task,
            impact_path=Path(args.impact).resolve() if args.impact else None,
            diff_base=args.diff_base,
            out=Path(args.out).resolve() if args.out else None,
        )
    except ReconcileError as exc:
        die(str(exc))
    if payload["status"] == "skip":
        print(json.dumps({"status": "skip", "reason": payload.get("reason_detail"),
                          "skip_reason": payload.get("skip_reason")}, ensure_ascii=False))
        return 3
    head_line = (f"[{SCRIPT}] {payload['status']}: predicted {payload['predicted_count']}"
                 f" / actual {payload['actual_count']}"
                 f"（漏报 {len(payload['miss'])} · 多报 {len(payload['over'])}）"
                 f" → {payload.get('report')}")
    print(head_line)
    for warn in payload["warns"]:
        print(f"  WARN {warn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
