#!/usr/bin/env python3
"""实例 ⑤「实现代码审查」的输出转换器：CLI 审查器 JSON ⇔ `review.json` 契约。

**问题**（`3509 §B100` 静默少审同族）：CLI 式审查器读 git diff 出结构化 findings，
但 (a) 严重度是四档（critical/high/medium/low），不是本契约的三档；
(b) 没有回退环 / unit / round / 应审实审对账；(c) **会对超大 diff 静默跳过文件**——
门若直接读它的输出，等于在门口信任模型结论 + 放走静默少审。

**解决方式**：转换器是唯一桥——CLI 的 JSON 是**输入侧证据**（原样留报告目录），
`review.json` 是**契约侧产物**（门禁只读它）。四档→三档映射**写死**；
应审 N（diff 文件数）/ 实审 M（coverage completed；无 coverage 才回退 summary）对账，
M < N ⇒ `WARN` 起步；CLI 不报实审数 / coverage 缺 completed ⇒ **拒绝产出**
（缺权威输入不得给「通过」，骨架 §2.6）。

用法：
    python3 .atlas/scripts/cli_review_convert.py \
        --input ocr.json --out product/impl/reviews/<日期>-<范围> \
        --unit <需求ID> --round 1 --scope "<一句话>" \
        --from main --to <task分支>          # 二选一：或 --expected-files N

- 输出三件：`findings/<unit>.r<round>.json`（不得覆盖，round 必须递增）、
  `review.json`、`README.md`（三段式）。纯标准库。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from _support.siblings import load_module  # noqa: E402

review_policy = load_module("review_policy")
from _support import review_scope_core as scope_core  # noqa: E402

# 严重度四档 → 三档，写死（骨架 §3 映射锁死；未知档位 = 输入侧契约违约，显式失败不猜）
SEVERITY_MAP = {"critical": "Critical", "high": "Major", "medium": "Major", "low": "Minor"}

# CLI category 闭集（骨架 §2.7：闭集外归 other，不计门禁，只作人工参考）
KNOWN_CATEGORIES = {"bug", "security", "performance", "maintainability",
                    "test", "style", "documentation"}

ROUND_CAP = review_policy.ROUND_CAP  # 收敛上限单源在内核
UNIT_RE = re.compile(r"^[\w.-]+$")

STATUS_SUMMARY = {"PASS": "通过", "WARN": "需修改", "FAIL": "需重大调整"}


def die(msg: str) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return 2


def count_diff_files(root: Path, ref_from: str, ref_to: str) -> int:
    """应审 N = diff 文件数（转换器自算，不信任调用方口报）。"""
    try:
        out = subprocess.run(["git", "-C", str(root), "diff", "--name-only", ref_from, ref_to],
                             capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as e:
        raise SystemExit(die(f"git diff {ref_from}..{ref_to} 失败：{e.stderr.strip()}"))
    return len([l for l in out.stdout.splitlines() if l.strip()])


def _coverage_info(payload: dict) -> dict:
    """CLI coverage：completed 为实审权威；缺 completed / 形态错 ⇒ 拒绝产出。"""
    manifest = payload.get("manifest")
    coverage = manifest.get("coverage") if isinstance(manifest, dict) else None
    if not isinstance(coverage, dict):
        return {"present": False, "completed": [], "failed": [], "waived": [],
                "reused": [], "selected": [], "cli_status": "unknown"}
    if "completed" not in coverage or not isinstance(coverage["completed"], list):
        raise SystemExit(die("CLI coverage 缺 completed[] —— 无法判定实审文件，拒绝产出"))
    for key in ("failed", "waived", "reused", "selected"):
        if key in coverage and not isinstance(coverage[key], list):
            raise SystemExit(die(f"CLI coverage.{key} 必须为列表"))
    return {"present": True,
            "completed": review_policy.normalize_paths(coverage["completed"]),
            "failed": review_policy.normalize_paths(coverage.get("failed")),
            "waived": review_policy.normalize_paths(coverage.get("waived")),
            "reused": review_policy.normalize_paths(coverage.get("reused")),
            "selected": review_policy.normalize_paths(coverage.get("selected")),
            "cli_status": "unknown"}


def _parse_paths(value: str | None) -> list[str]:
    if not value:
        return []
    return review_policy.normalize_paths([p for p in value.split(",") if p.strip()])


def load_resolves(path_str: str) -> list[dict]:
    """读 `--resolves` 文件：`[...]` 或 `{"by": 缺省签字人, "resolves": [...]}`。

    形状判据单源在 `review_policy.resolves_shape_errors`（与 `review_closure.py` 同一套）；
    语义（能不能算关闭、对上哪条义务）归 `review_closure.py`，本器不判。
    """
    src = Path(path_str)
    try:
        raw = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(die(f"读 --resolves {src} 失败：{e}"))
    default_by = ""
    if isinstance(raw, dict):
        # 顶层缺省签字人**同样**要过非空字符串判据：`str(123)`→`"123"` 会把数字洗成
        # 合法签名，而缺省值会被继承进每一条声明 ⇒  laundering 面上移到入口。
        if raw.get("by") is not None:
            if not review_policy.signed_str(raw, "by"):
                raise SystemExit(die("--resolves 顶层 `by` 必须是非空字符串"
                                     "（数字 / 数组 / 纯空白都不算签字，缺省就不给该键）"))
            default_by = raw["by"].strip()
        entries = raw.get("resolves")
    elif isinstance(raw, list):
        entries = raw
    else:
        raise SystemExit(die("--resolves 文件必须是数组或 {by, resolves} 对象"))
    if not entries:
        raise SystemExit(die("--resolves 文件里没有任何声明（不给就不写该键）"))
    errs = review_policy.resolves_shape_errors(entries, "resolves")
    if errs:
        raise SystemExit(die(errs[0]))
    out: list[dict] = []
    for item in entries:
        entry = dict(item)
        if not review_policy.signed_str(entry, "by") and default_by:
            entry["by"] = default_by          # 整批缺省签字人继承（真实手写实测逐条重复 13 次）
        out.append(entry)
    return out


def convert(payload: dict) -> tuple[list[dict], list[dict], int, bool, list[dict], dict]:
    """returns (checks, other, reviewed, budget_exceeded, warnings, coverage)"""
    summary = payload.get("summary")
    if not isinstance(summary, dict) or not isinstance(summary.get("files_reviewed"), int):
        raise SystemExit(die("CLI 输出缺 summary.files_reviewed —— 无法判定实审数，"
                             "缺权威输入不得给「通过」（骨架 §2.6）"))
    comments = payload.get("comments")
    if not isinstance(comments, list):
        raise SystemExit(die("CLI 输出缺 comments[]（可为空列表，不可缺键）"))
    checks: list[dict] = []
    other: list[dict] = []
    for i, c in enumerate(comments):
        sev = (c.get("severity") or "").strip().lower()
        if sev not in SEVERITY_MAP:
            raise SystemExit(die(f"comments[{i}] 严重度「{sev or '缺失'}」不在四档闭集 —— 不猜，显式失败"))
        cat = (c.get("category") or "").strip().lower()
        path = c.get("path") or "?"
        start, end = c.get("start_line") or 0, c.get("end_line") or 0
        target = f"{path}:{start}-{end}" if start or end else f"{path}:?（定位失败，人工定位）"
        detail = (c.get("content") or "").strip()
        if c.get("suggestion_code"):
            detail = f"{detail}｜建议：{c['suggestion_code'].strip()}"
        item = {"check": cat if cat in KNOWN_CATEGORIES else "other",
                "target": target, "detail": detail}
        if item["check"] == "other":
            other.append(item)
        else:
            fp = review_policy.compute_fingerprint(target, cat, detail)
            checks.append({"id": f"D{len(checks) + 1}", "level": SEVERITY_MAP[sev], **item,
                           "fingerprint": fp, "pre_existing": False, "disposition": "open",
                           "rollback": "implement"})  # 默认回退环；triage 可改判 prd/e2e 入 backfill
    warnings = [w for w in (payload.get("warnings") or []) if isinstance(w, dict)]
    raw_status = str(payload.get("status") or "").strip().lower()
    cli_status = raw_status if raw_status in review_policy.CLI_STATUSES else "unknown"
    if raw_status and raw_status not in review_policy.CLI_STATUSES:
        warnings.append({"file": "<cli>", "type": "status",
                         "message": f"未知 CLI status={raw_status!r}，按 unknown 记录"})
    cov = _coverage_info(payload)
    cov["cli_status"] = cli_status
    if cov["present"]:
        reviewed = len(cov["completed"])
        summary_count = summary["files_reviewed"]
        if summary_count != reviewed:
            warnings.append({"file": "<coverage>", "type": "coverage",
                             "message": f"summary.files_reviewed={summary_count} != "
                                        f"coverage.completed={reviewed}；以 coverage 为准"})
        if not cov["completed"] and not checks and not other:
            raise SystemExit(die("CLI coverage.completed 为空且无 findings —— 没有发生审查，拒绝产出"))
    else:
        reviewed = summary["files_reviewed"]
        # 无 coverage ⇒ M 只剩自评（`ocr scan` 通道就不产 coverage），点名而不静默
        warnings.append({"file": "<coverage>", "type": "coverage",
                         "message": "无 manifest.coverage ⇒ 实审数取 CLI 自评 "
                                    "summary.files_reviewed（无权威，M 可被高估）"})
        if cli_status == "failed" and not checks and not other:
            raise SystemExit(die("CLI status=failed 且无 findings —— 没有发生审查，拒绝产出"))
    return checks, other, reviewed, bool(summary.get("budget_exceeded")), warnings, cov


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--input", required=True, help="CLI 审查器的 --format json 输出文件")
    ap.add_argument("--out", required=True, help="报告目录（写 review.json / README.md / findings/）")
    ap.add_argument("--unit", required=True, help="扇出单元键（如需求 ID；文件名安全字符）")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--scope", default="")
    ap.add_argument("--from", dest="ref_from", help="git 起 ref（与 --to 同用，自算应审 N）")
    ap.add_argument("--to", dest="ref_to", help="git 止 ref")
    ap.add_argument("--expected-files", type=int, help="应审 N 显式传入（无 git ref 时）")
    ap.add_argument("--schema-version", type=int, default=None,
                    help="报告契约版本（缺省：delta=v3，非 delta=v2）")
    ap.add_argument("--escalate-to", help="round >= 4 轮次上限升级复议人/团队")
    ap.add_argument("--escalate-reason", help="round >= 4 轮次上限升级复议理由")
    ap.add_argument("--escalate-approved-by", help="round >= 4 轮次上限升级复议批准人（签字类字段，非空字符串）")
    ap.add_argument("--delta-only", action="store_true", help="是否为差量评审（首轮之后）")
    ap.add_argument("--base-sha", help="差量评审对比基线 HEAD SHA")
    ap.add_argument("--head-sha", help="差量评审的止点 SHA（v3 delta 必填；不得用 --to 兼取）")
    ap.add_argument("--reviewed-files", help="逗号分隔的实际审阅文件列表（v3 delta 无 coverage 时必填）")
    ap.add_argument("--resolves", help="跨轮关闭声明文件（[...] 或 {by, resolves}）；语义归 review_closure")
    ap.add_argument("--scope-manifest", help="review_scope.py manifest 产物；提供即升 v4（内容封口）")
    ap.add_argument("--accept-scope-drift", help="用户确认接受内容漂移：当前 scope_sha256")
    ap.add_argument("--accept-by", help="确认人（--accept-scope-drift 时必填）")
    ap.add_argument("--accept-reason", help="确认理由（--accept-scope-drift 时必填）")
    ap.add_argument("--user-confirmed", action="store_true", help="确认内容漂移由用户显式作出")
    ap.add_argument("--require-focus-questions", action="store_true",
                    help="强制要求输入含极简 3 键 focus_questions（session 执行器启用）")
    ap.add_argument("--_workflow-result", dest="workflow_result", type=Path,
                    help=argparse.SUPPRESS)
    args = ap.parse_args()
    root = Path(args.root).resolve()
    schema_version = args.schema_version if args.schema_version is not None else (
        4 if args.scope_manifest else (3 if args.delta_only else 2))

    if schema_version < 1:
        return die("schema_version 必须 ≥ 1")
    if schema_version >= 4 and not args.scope_manifest:
        return die("v4 报告必须提供 --scope-manifest（内容封口）")
    if args.scope_manifest and schema_version < 4:
        return die("--scope-manifest 要求 schema_version ≥ 4")
    if args.accept_scope_drift and not (args.user_confirmed and args.accept_by and args.accept_reason):
        return die("--accept-scope-drift 需要 --user-confirmed、--accept-by、--accept-reason")
    if args.round < 1:
        return die("round 必须 ≥ 1")
    # 轮次上限属**过程收敛纪律**（D129），与报告形态版本无关 ⇒ 不因 --schema-version 1 而放行
    # （校验器侧仍只对新落盘的 v2 报告判 escalation，避免回扫历史 v1 报告造成永久红门）。
    escalation_args = (args.escalate_to, args.escalate_reason, args.escalate_approved_by)
    if args.round >= ROUND_CAP:
        if not all(value and str(value).strip() for value in escalation_args):
            return die(f"round={args.round} 达到 {ROUND_CAP} 轮收敛上限：必须提供 --escalate-to、--escalate-reason 与 --escalate-approved-by 登记升级复议")
    elif any(escalation_args) and not all(value and str(value).strip() for value in escalation_args):
        return die("升级复议必须同时提供 --escalate-to、--escalate-reason 与 --escalate-approved-by")
    if not UNIT_RE.fullmatch(args.unit):
        return die(f"unit「{args.unit}」含文件名不安全字符")
    if bool(args.ref_from) != bool(args.ref_to):
        return die("--from 与 --to 必须同用")
    if args.ref_from and args.ref_to:
        expected = count_diff_files(root, args.ref_from, args.ref_to)
    elif args.expected_files is not None:
        expected = args.expected_files
    else:
        return die("应审 N 不可得：给 --from/--to（自算 diff 文件数）或 --expected-files")

    src = Path(args.input)
    try:
        payload = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        return die(f"读输入 {src} 失败：{e}")
    try:
        checks, other, reviewed, budget, warnings, cov = convert(payload)
    except (AttributeError, TypeError) as exc:
        return die(f"CLI 输出结构无效：{exc}")
    # 先判「同 (unit, round) 不得覆盖」再读 --resolves：坏声明不该盖住重复轮次这条报错
    dup_unit_file = root / args.out / "findings" / f"{args.unit}.r{args.round}.json"
    if dup_unit_file.is_file():
        return die(f"{dup_unit_file} 已存在 —— 同 (unit, round) 不得覆盖，round 必须递增（骨架 §4）")
    # 声明在落盘前读完：形状错就不留半截产物
    resolves_entries = load_resolves(args.resolves) if args.resolves else []
    fq_required = bool(args.require_focus_questions) or (
        isinstance(payload, dict) and payload.get("executor") in ("session-subagent", "session"))
    fq_present = isinstance(payload, dict) and "focus_questions" in payload
    fq_value: dict[str, str] | None = None
    if fq_required or fq_present:
        fq_raw = payload.get("focus_questions") if fq_present else None
        fq_errs = review_policy.validate_focus_questions(fq_raw, checks, required=True)
        if fq_errs:
            return die("；".join(fq_errs))
        fq_value = {k: fq_raw[k] for k in review_policy.FOCUS_QUESTION_KEYS}
    cli_status = cov["cli_status"]
    selected_files = cov["selected"]
    failed_files = cov["failed"]
    waived_files = cov["waived"]
    reused_files = cov["reused"]

    head_sha = (args.head_sha or "").strip()
    reviewed_files: list[str] = []
    if args.delta_only:
        if schema_version >= 3:
            explicit = _parse_paths(args.reviewed_files)
            reviewed_files = explicit or cov["completed"]
            if not reviewed_files:
                return die("v3 delta 缺 reviewed_files：给 coverage.completed 或 --reviewed-files")
            if not head_sha:
                return die("v3 delta 缺 head_sha：给 --head-sha（不得用 --to 兼取）")
        else:
            reviewed_files = sorted({c["target"].split(":")[0] for c in checks
                                     if "target" in c and c["target"] != "?"})

    scope_paths: list[str] = []
    scope_manifest: dict | None = None
    inherited_files: dict[str, int] = {}
    if args.scope_manifest:
        # 内容封口 = 本轮实审集 ∪ 继承条目（issue #112：round ≥ 2 增量复审时，前轮已审
        # 且当前内容未变化的暂存文件由 `atlas review` 按 review_round 来源轮并入 manifest，
        # 否则全暂存区封口会把未变化文件当新增范围判 scope_stale）。全工作区会把并行
        # WIP 卷进来（评审 B-1），这里仍明确不收。
        scope_paths = list(reviewed_files) if args.delta_only else (
            _parse_paths(args.reviewed_files) or list(cov["completed"]))
        if not scope_paths:
            return die("v4 需要实审文件列表：给 coverage.completed 或 --reviewed-files")
        try:
            scope_manifest = scope_core.load_manifest(Path(args.scope_manifest), root=root)
            if Path(str(scope_manifest.get("root") or "")).resolve() != root:
                return die(f"scope manifest 的 root 与 --root 不一致：{scope_manifest.get('root')}")
            current_set: set[str] = set()
            inherited_files = {}
            for i, item in enumerate(scope_manifest["files"]):
                rr = item.get("review_round")
                if rr is None:
                    rr = args.round  # 未标来源轮 = 本轮条目（旧 manifest 兼容）
                elif not isinstance(rr, int) or isinstance(rr, bool) \
                        or not 1 <= rr <= args.round:
                    return die(f"scope manifest files[{i}].review_round 非法：{rr!r}"
                              f"（来源轮必须是不超过本轮 round={args.round} 的整数）")
                if rr == args.round:
                    current_set.add(str(item["path"]))
                else:
                    inherited_files[str(item["path"])] = rr
            if current_set != set(scope_paths):
                return die("scope manifest 本轮文件集与实审集不一致："
                           f"manifest={sorted(current_set)} / reviewed={sorted(set(scope_paths))}")
            if inherited_files:
                # 继承来源核验（反洗钱）：标记条目必须在该来源轮 findings 里有同一身份的记录
                # （内容摘要 / 删除基线锚 / 树 / Git 文件模式，判据单源 `anchor_compatible`），
                # 未审过的路径或已变化的候选不得借「继承」混进封口。
                prior = scope_core.prior_round_scopes(root / args.out, args.unit, args.round)
                for path, rr in sorted(inherited_files.items()):
                    recorded = (prior.get(rr) or {}).get(path)
                    entry = next((e for e in scope_manifest["files"]
                                  if str(e.get("path")) == path), {})
                    if not isinstance(recorded, dict) or not review_policy.anchor_compatible(entry, recorded):
                        return die(f"继承条目 `{path}` 在 r{rr} findings 无同内容记录"
                                   "（前轮未审该路径，或内容 / 文件模式已变 ⇒ 须列入本轮实审集）")
            scope_version = scope_manifest.get("schema_version", 1)
            if scope_version == 2:
                digest = review_policy.manifest_digest(scope_manifest["trees"], scope_manifest["files"])
            else:
                digest = scope_core.scope_digest(scope_manifest["files"])
            if digest != scope_manifest["scope_sha256"]:
                return die("scope manifest 内部摘要不一致（scope_sha256 与 files 不匹配）")
            ok, _current, diffs = scope_core.verify_manifest(root, scope_manifest)
            if not ok:
                return die("scope manifest 与当前文件内容不一致：" + "；".join(diffs[:3]))
            if len(scope_paths) != reviewed:
                return die(f"v4 实审集 {len(scope_paths)} 个 ≠ reviewed {reviewed}"
                           "（scope 必须覆盖实审集）")
        except scope_core.ScopeError as exc:
            return die(str(exc))

    # 上一轮报告的 scope（用于「受控降级」：用户确认内容漂移后，本轮标记 reviewed=false）
    previous_scope: str | None = None
    prev_review = root / args.out / "review.json"
    if prev_review.is_file():
        try:
            prev = json.loads(prev_review.read_text(encoding="utf-8"))
            prev_scope = prev.get("review_scope") if isinstance(prev, dict) else None
            if isinstance(prev_scope, dict) and isinstance(prev_scope.get("sha256"), str):
                previous_scope = prev_scope["sha256"].strip() or None
        except (OSError, json.JSONDecodeError):
            previous_scope = None
    drift_record: dict | None = None
    if args.accept_scope_drift:
        if scope_manifest is None:
            return die("--accept-scope-drift 需要 --scope-manifest")
        if previous_scope is None:
            return die("--accept-scope-drift 需要上一轮 review.json 的 review_scope.sha256")
        if args.accept_scope_drift != scope_manifest["scope_sha256"]:
            return die("--accept-scope-drift 与当前 manifest 的 scope_sha256 不一致")
        if previous_scope == scope_manifest["scope_sha256"]:
            return die("内容未变化，无需接受漂移")
        drift_record = {"previous_sha256": previous_scope,
                        "current_sha256": scope_manifest["scope_sha256"],
                        "accepted_by": args.accept_by,
                        "accepted_at": scope_core.now_iso(),
                        "reason": args.accept_reason,
                        "reviewed": False}

    delta_view = {"schema_version": schema_version, "delta_only": args.delta_only,
                  "head_sha": head_sha, "reviewed_files": reviewed_files,
                  "reviewed": reviewed, "expected": expected,
                  "failed_files": failed_files, "waived_files": waived_files,
                  "reused_files": reused_files}
    if cov["present"]:
        delta_view["completed_files"] = cov["completed"]
        delta_view["selected_files"] = selected_files
    delta_issues = review_policy.delta_warnings(delta_view, checks, other) if args.delta_only else []
    delta_notes = review_policy.delta_notes(delta_view) if args.delta_only else []

    # 状态映射（D129 统一策略内核 + Batch A：CLI partial/failed 只抬 WARN，不降级 Critical
    # + Batch B：delta 数量/成员/selected 对账只抬 WARN）
    warn_floor = review_policy.count_floor(reviewed, expected) or budget or review_policy.cli_warn_floor(
        {"cli_status": cli_status, "failed_files": failed_files}) or bool(delta_issues)
    status = review_policy.calculate_status(checks, warn_floor=warn_floor,
                                            schema_version=schema_version)

    outdir = root / args.out
    findings = outdir / "findings"
    findings.mkdir(parents=True, exist_ok=True)
    unit_file = findings / f"{args.unit}.r{args.round}.json"
    if scope_manifest is not None:
        try:
            scope_core.atomic_write_json(outdir / "scope-manifest.json", scope_manifest)
        except OSError as exc:
            return die(f"写 scope-manifest.json 失败：{exc}")

    review = {"schema_version": schema_version, "ok": status != "FAIL", "status": status,
              "root": str(root), "scope": args.scope, "unit": args.unit, "round": args.round,
              "expected": expected, "reviewed": reviewed, "budget_exceeded": budget,
              "cli_status": cli_status,
              "cli_warnings": [f"{w.get('file', '?')} [{w.get('type', '?')}] {w.get('message', '')}"
                               for w in warnings],
              "checks": checks, "other": other}
    if scope_manifest is not None:
        review_scope = {"manifest": "scope-manifest.json",
                        "sha256": scope_manifest["scope_sha256"],
                        "hash_source": scope_manifest.get("hash_source", "worktree"),
                        "files": scope_manifest["files"]}
        if scope_manifest.get("schema_version", 1) == 2:
            review_scope["schema_version"] = 2
            review_scope["trees"] = scope_manifest["trees"]
        review["review_scope"] = review_scope
    if drift_record:
        review["review_scope_drift"] = drift_record
    if cov["present"]:
        review["completed_files"] = cov["completed"]
        review["selected_files"] = selected_files
        review["failed_files"] = failed_files
        review["waived_files"] = waived_files
        review["reused_files"] = reused_files
    if args.escalate_to:
        review["escalation"] = {"to": args.escalate_to, "reason": args.escalate_reason,
                                "approved_by": args.escalate_approved_by}
    if resolves_entries:
        review["resolves"] = resolves_entries
    if fq_value is not None:
        review["focus_questions"] = fq_value
    if fq_required:
        review["focus_questions_required"] = True
    if args.delta_only:
        review["delta_only"] = True
        if args.base_sha:
            review["base_sha"] = args.base_sha
        if head_sha:
            review["head_sha"] = head_sha
        review["reviewed_files"] = reviewed_files
        if delta_issues or delta_notes:
            review["delta_warnings"] = delta_issues + delta_notes

    unit_file.write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (outdir / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8")

    if reviewed < expected:
        nm_note = "（少审！见问题清单末尾）"
    elif reviewed > expected:
        nm_note = "（多报！无 coverage 时实审数只剩 CLI 自评，见 CLI warnings）"
    else:
        nm_note = ""
    lines = [f"# 实现代码独立审查 —— {args.scope or args.unit}",
             "", "## 1. 审查总结", "",
             f"- 结论：**{STATUS_SUMMARY[status]}**（`{status}`；round {args.round}）",
             f"- **应审 {expected} / 实审 {reviewed}**" + nm_note,
             f"- CLI 状态：`{cli_status}`；失败文件：{len(failed_files)} 个；"
             f"预算击穿：{'是' if budget else '否'}；CLI warnings：{len(warnings)} 条"]
    lines += [f"  - 失败文件：`{p}`" for p in failed_files]
    lines += [f"  - 豁免文件：`{p}`" for p in waived_files]
    lines += [f"  - 复用文件：`{p}`" for p in reused_files]
    lines += [f"  - `{w.get('file', '?')}` [{w.get('type', '?')}] {w.get('message', '')}"
              for w in warnings]
    if args.escalate_to:
        lines += [f"- **升级复议（{ROUND_CAP} 轮收敛上限，本轮 round {args.round}）**："
                  f"→ `{args.escalate_to}`：{args.escalate_reason}（批准：`{args.escalate_approved_by}`）"]
    if resolves_entries:
        lines += [f"- 跨轮关闭声明：{len(resolves_entries)} 条（`resolves`，由 "
                  f"`review_closure.py` 对账；非门，不改变本报告状态）"]
    if fq_value is not None:
        fq_summary = " / ".join(f"{k}={fq_value[k]}" for k in review_policy.FOCUS_QUESTION_KEYS)
        lines += [f"- 审查焦点三问：{fq_summary}"]
    if args.delta_only:
        all_delta = delta_issues + delta_notes
        lines += [f"- delta：base `{args.base_sha or '—'}` → head `{head_sha or '—'}`；"
                  f"reviewed_files {len(reviewed_files)} 个；对账 WARN {len(all_delta)} 条"]
        lines += [f"  - {issue}" for issue in all_delta]
    if scope_manifest is not None:
        seal_note = f"- 内容封口：`scope-manifest.json`，{len(scope_manifest['files'])} 个实审文件"
        if inherited_files:
            seal_note += f"（含继承 {len(inherited_files)} 个：上轮已审且未变化，来源轮标记 `review_round`）"
        lines += [seal_note + f"，scope_sha256 `{scope_manifest['scope_sha256'][:16]}…`"]
    if drift_record:
        lines += [f"- **内容漂移已由用户确认**：`{drift_record['previous_sha256'][:16]}…` → "
                  f"`{drift_record['current_sha256'][:16]}…`，确认人 `{drift_record['accepted_by']}`，"
                  f"理由：{drift_record['reason']}（本轮标记 reviewed=false）"]
    lines.append("")
    for level in ("Critical", "Major", "Minor"):
        group = [c for c in checks if c["level"] == level]
        if not group and level != "Minor":
            continue
        lines += ["", f"## 2.{'①②③'[('Critical', 'Major', 'Minor').index(level)]} {level}", ""]
        lines += [f"- **{c['id']}** `{c['target']}` [{c['check']}] {c['detail']}（回退环：{c['rollback']}）"
                  for c in group] or ["- （无）"]
    lines += ["", "## 3. 优化建议（other，不计门禁）", ""]
    lines += [f"- `{o['target']}` {o['detail']}" for o in other] or ["- （无）"]
    lines += ["", f"- triage 提示：AC / 断言本身的缺陷应把回退环改判 `prd` / `e2e` 并登记 backfill"
                  f"（`apply/reference.md` §5.2）；本转换器默认全部 `implement`。", ""]
    (outdir / "README.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"cli_review_convert @ {outdir}   {status}   应审 {expected} / 实审 {reviewed}"
          f"   CLI {cli_status} failed {len(failed_files)}   checks {len(checks)} + other {len(other)}")
    if args.workflow_result is not None:
        scope_core.atomic_write_json(args.workflow_result, {"status": status})
    return 1 if status == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
