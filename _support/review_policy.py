#!/usr/bin/env python3
"""atlas 共享内核 —— 独立审查报告策略与状态判定（D129）。

用于 `scripts/validate_review_report.py`（对账校验门）、
`scripts/cli_review_convert.py`（CLI 转换器）以及
`scripts/gen_e2e_scripts.py::review_report_status`（生成器阻断判断）。
纯标准库，无外部依赖。
"""
from __future__ import annotations

import hashlib
import re

LEVELS = ("Critical", "Major", "Minor")
ROUND_CAP = 4  # D129 过程收敛上限（转换器 / 形态门 / 台账共用同一个数）
DISPOSITIONS = ("open", "fixed", "false_positive", "intentional", "ignored")
# `resolves` 声明只接受「关闭」四类（open 不是关闭）；取证面 = fixed / false_positive
RESOLVES_STATUSES = ("fixed", "false_positive", "intentional", "ignored")
RESOLVES_EVIDENCE_REQUIRED = ("fixed", "false_positive")
VERIFICATION_STATUSES = ("confirmed", "rejected", "inconclusive")
# `success` 是 `ocr scan`（整文件补审通道）的完成态：与 review 通道的 `complete` 同义，两家词表不同源
CLI_STATUSES = ("complete", "completed", "success", "partial", "failed", "skipped", "unknown")
# RFC-20261103-01：review_scope 的 64 位小写 hex 与「大文件/删除」两种非内容摘要形态
SCOPE_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
SCOPE_ENTRY_HASH_RE = re.compile(r"^(?:[0-9a-f]{64}|size_mtime:\d+:\d+|absent)$")
# 陈旧锚（worktree_staleness）额外允许 symlink / 类型变更哨兵（评审 N-4）
SCOPE_STALENESS_HASH_RE = re.compile(
    r"^(?:[0-9a-f]{64}|size_mtime:\d+:\d+|absent|symlink:.+|type:.+)$")


def worst_level(left: object, right: object) -> str | None:
    """取更严的一档（`LEVELS` 序：Critical > Major > Minor）；不认识的一侧让另一侧说话。

    闭环「能否算关闭」必须按同一问题**所有出现里最严的级别**判：只看义务首现级别 ⇒
    `Major 升级为 Critical` 一侧可免签关掉；只看新一轮级别 ⇒ `Critical 降级为 Major`
    一侧可免签关掉（`43dca7f` 修的是后者）。两个方向都要挡住。
    """
    ranks = {lvl: i for i, lvl in enumerate(LEVELS)}
    # 只认字符串档位：损坏历史里的 level 可能是 list / dict（不可哈希），
    # 内核不得因此抛裸 traceback（本族脚本的退出码只有 0 与 2）
    lk = left if isinstance(left, str) else None
    rk = right if isinstance(right, str) else None
    rl, rr = ranks.get(lk), ranks.get(rk)
    if rl is None:
        return rk
    if rr is None:
        return lk
    return left if rl <= rr else right


def signed_str(container: dict, key: str) -> bool:
    """该字段是**非空字符串**才算数。

    `by: 123` / `evidence: ["x"]` 经 `str()` 也「非空」，但那就不是可追责的签名；
    台账与阻断性 Critical 的承重件正是「谁签的、凭什么关」，宽松等于把免签通道换个写法留下。
    """
    value = container.get(key)
    return isinstance(value, str) and bool(value.strip())


def has_signed_disposition(container: dict, by_key: str = "disposition_by",
                           evidence_key: str = "disposition_evidence") -> bool:
    """签字 + 取证齐备且都是非空字符串。"""
    return signed_str(container, by_key) and signed_str(container, evidence_key)


def count_floor(reviewed: object, expected: object) -> bool:
    """N/M 只要不相等就抬 WARN 下限：M<N 是静默少审，M>N 是多报（无 coverage 时只剩自评）。"""
    return isinstance(reviewed, int) and isinstance(expected, int) and reviewed != expected

_LINE_STRIP_RE = re.compile(r":\d+(?:-\d+)?$")


def clean_target_file(target: str) -> str:
    """从目标定位（如 `foo/bar.ts:42` 或 `foo/bar.ts:12-15`）剥除行号/行区间，保留文件路径。"""
    s = str(target or "").strip()
    return _LINE_STRIP_RE.sub("", s)


def normalize_paths(items: object) -> list[str]:
    """coverage / 报告路径列表：取 dict.path 或裸 string，统一 `/`，去重排序。"""
    out: set[str] = set()
    if not isinstance(items, list):
        return []
    for item in items:
        p = item.get("path") if isinstance(item, dict) else item
        if isinstance(p, str) and p.strip():
            out.add(p.strip().replace("\\", "/"))
    return sorted(out)


def target_file(target: object) -> str:
    """从 finding target 提取文件路径；`?` / 空 ⇒ ''（无法归属，跳过成员对账）。"""
    s = str(target or "").strip()
    if not s or s == "?":
        return ""
    s = clean_target_file(s)
    if ":?" in s:
        s = s.split(":?", 1)[0]
    s = s.replace("\\", "/").strip()
    return "" if s == "?" else s


def compute_fingerprint(target: str, check: str, detail: str) -> str:
    """计算 finding 去重指纹（16 字符 hex）。

    基于文件路径（排除易漂移的行号）+ 检查类别 + 核心摘要首行计算哈希。
    """
    clean_tgt = clean_target_file(target)
    first_line = str(detail or "").strip().splitlines()[0] if detail else ""
    key = f"{clean_tgt}|{check.strip()}|{first_line.strip()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def is_blocking_critical(check: dict, schema_version: int = 2) -> bool:
    """判定某条 check 是否构成阻断性 Critical。

    v1 报告（schema_version < 2）：**任一 Critical 即阻断**（旧「写死」语义，
    不接受 pre_existing / disposition 豁免——否则 `--schema-version 1` 会成绕过后门）。

    v2 报告：
      - 非 Critical ⇒ 不阻断
      - pre_existing=True（存量代码问题）⇒ 不阻断（状态下限抬为 WARN，仍可见）
      - disposition 为 fixed 或带签字+取证的 false_positive ⇒ 不阻断
    """
    if not isinstance(check, dict) or check.get("level") != "Critical":
        return False
    if schema_version < 2:
        return True
    if check.get("pre_existing") is True:
        return False
    disp = check.get("disposition")
    if disp in ("fixed", "false_positive"):
        if has_signed_disposition(check):
            return False
    return True


def calculate_status(checks: list[dict], warn_floor: bool = False,
                     schema_version: int = 2) -> str:
    """根据 findings 列表和告警下限标志计算最终 status（FAIL / WARN / PASS）。

    状态映射规则（§3 写死 + §6 下限 + D129 处置）：
      - 存在阻断性 Critical ⇒ FAIL
      - 存在存量 Critical、Major、或 warn_floor 为 True（M≠N（少审或多报）、预算熔断、executed=False 等）⇒ WARN
      - 否则 PASS
    """
    valid_checks = [c for c in checks if isinstance(c, dict)]
    if any(is_blocking_critical(c, schema_version=schema_version) for c in valid_checks):
        return "FAIL"

    has_any_crit = any(c.get("level") == "Critical" for c in valid_checks)
    has_major = any(c.get("level") == "Major" for c in valid_checks)
    if has_any_crit or has_major or warn_floor:
        return "WARN"
    return "PASS"


def cli_warn_floor(data: dict) -> bool:
    """CLI 失败面 ⇒ 状态下限 WARN（工具失败 ≠ 代码 finding，不直接 FAIL）。

    `partial` / `failed` 或 `failed_files` 非空都算「本次审查没跑全」；
    `skipped` / `unknown` 不额外抬升，交给 `count_floor`（M≠N）等既有下限。
    """
    status = str(data.get("cli_status") or "").strip().lower()
    failed = data.get("failed_files")
    return status in ("partial", "failed") or (isinstance(failed, list) and bool(failed))


def delta_warnings(data: dict, checks: list[dict] | None = None,
                   other: list[dict] | None = None) -> list[str]:
    """delta 对账的 WARN 面（只对 v3 生效；不改变 FAIL 优先级）。

    v2 只出提示（`delta_notes`），**不进入 warn_floor**，保证旧 v2 PASS 报告不变。
    v3：reviewed_files 数量/与 completed 一致性/与 failed 交集、selected 对账、target 成员。
    """
    if data.get("delta_only") is not True:
        return []
    schema_version = data.get("schema_version", 1)
    if not isinstance(schema_version, int) or schema_version < 3:
        return []

    issues: list[str] = []
    reviewed_files = normalize_paths(data.get("reviewed_files"))
    completed = normalize_paths(data.get("completed_files"))
    failed = normalize_paths(data.get("failed_files"))
    waived = normalize_paths(data.get("waived_files"))
    reused = normalize_paths(data.get("reused_files"))
    selected = normalize_paths(data.get("selected_files"))
    reviewed = data.get("reviewed")
    expected = data.get("expected")
    if isinstance(reviewed, int) and len(reviewed_files) != reviewed:
        issues.append(f"`reviewed_files` {len(reviewed_files)} 个 ≠ reviewed {reviewed}")
    if completed and reviewed_files and set(reviewed_files) != set(completed):
        issues.append("`reviewed_files` 与 coverage.completed 不一致（显式列表优先）")
    both = set(reviewed_files) & set(failed)
    if both:
        issues.append(f"`reviewed_files` 与 `failed_files` 有交集：{sorted(both)}")
    if "selected_files" in data:
        if isinstance(expected, int) and len(selected) != expected:
            issues.append(f"`selected_files` {len(selected)} 个 ≠ expected {expected}")
        union = set(reviewed_files) | set(failed) | set(waived) | set(reused)
        if set(selected) != union:
            issues.append("`selected_files` 无法被 reviewed/failed/waived/reused 解释："
                          f"missing={sorted(set(selected) - union)} extra={sorted(union - set(selected))}")
    for item in (checks or []) + (other or []):
        if not isinstance(item, dict):
            continue
        p = target_file(item.get("target"))
        if not p:
            continue
        if p in reviewed_files:
            continue
        if p in failed:
            issues.append(f"finding target `{p}` 落在 failed_files")
        elif p in waived:
            issues.append(f"finding target `{p}` 落在 waived_files")
        elif p in reused:
            issues.append(f"finding target `{p}` 落在 reused_files（未计入 reviewed）")
        else:
            issues.append(f"finding target `{p}` 超出 reviewed_files")
    return issues


def delta_notes(data: dict) -> list[str]:
    """v2 delta 的兼容提示：只显示，不进入状态下限（旧 v2 PASS 报告保持 PASS）。"""
    if data.get("delta_only") is not True:
        return []
    schema_version = data.get("schema_version", 1)
    if not isinstance(schema_version, int) or schema_version < 3:
        if not str(data.get("head_sha") or "").strip():
            return ["v2 delta 缺 head_sha（兼容模式，仅提示，不改变 report status）"]
    return []


def resolves_entry_errors(item: object, label: str) -> list[str]:
    """**单条** `resolves` 声明的形状判据（列表级 = 本函数 + 重复指纹，见 `resolves_shape_errors`）。

    拆到逐条是为了跨轮台账：中间轮一条写歪，不该没收同轮其它合法声明的关闭证据 —— 那样
    「响亮但不阻断」就退化成「整轮凭空失忆」。语义判定仍归 `review_closure.py`。
    """
    if not isinstance(item, dict):
        return [f"{label} 必须为对象"]
    errs: list[str] = []
    fp = item.get("fingerprint")
    if not (isinstance(fp, str) and fp.strip()):
        errs.append(f"{label}.fingerprint 必须为非空字符串")
    elif fp != fp.strip():
        errs.append(f"{label}.fingerprint 带首尾空白（先规范化再声明，不猜）")
    if item.get("status") not in RESOLVES_STATUSES:
        errs.append(f"{label}.status={item.get('status')!r} 不在闭集 {RESOLVES_STATUSES}")
    if "round" in item and (not isinstance(item["round"], int) or item["round"] < 1):
        errs.append(f"{label}.round 必须为 ≥1 的整数")
    for key in ("by", "evidence"):
        if key in item and not isinstance(item[key], str):
            errs.append(f"{label}.{key} 必须为字符串（签字与取证要可追责，不给数字/数组面子）")
    return errs


def resolves_shape_errors(raw: object, where: str = "resolves") -> list[str]:
    """`resolves` 声明列表的形状判据（单源）：调用方决定是 exit 2 还是记错。

    语义判定（取证、Critical 是否可豁免、匹配哪条义务）不在此处 —— 归 `review_closure.py`。
    """
    if raw is None:
        return []
    if not isinstance(raw, list):
        return [f"{where} 必须为数组"]
    errs: list[str] = []
    seen: set[str] = set()
    for i, item in enumerate(raw):
        errs.extend(resolves_entry_errors(item, f"{where}[{i}]"))
        fp = item.get("fingerprint") if isinstance(item, dict) else None
        if isinstance(fp, str) and fp.strip() and fp == fp.strip():
            if fp in seen:
                errs.append(f"{where} 出现重复 fingerprint：{fp}")
            else:
                seen.add(fp)
    return errs


def validate_v2_finding(c: dict, idx: int) -> list[str]:
    """校验 v2 单条 finding 字段形态与合法性。"""
    errs: list[str] = []
    if "fingerprint" in c:
        fp = c["fingerprint"]
        if not (isinstance(fp, str) and fp.strip()):
            errs.append(f"checks[{idx}].fingerprint 必须为非空字符串")
    if "pre_existing" in c:
        if not isinstance(c["pre_existing"], bool):
            errs.append(f"checks[{idx}].pre_existing 必须为 bool")
    if "disposition" in c:
        disp = c["disposition"]
        if disp not in DISPOSITIONS:
            errs.append(f"checks[{idx}].disposition={disp!r} 不在闭集 {DISPOSITIONS}")
        elif disp in ("fixed", "false_positive"):
            if not signed_str(c, "disposition_by"):
                errs.append(f"checks[{idx}].disposition={disp} 必须带非空字符串 disposition_by 签名")
            if not signed_str(c, "disposition_evidence"):
                errs.append(f"checks[{idx}].disposition={disp} 必须带非空字符串 disposition_evidence 取证")
    if "premise" in c:
        if not signed_str(c, "premise"):
            errs.append(f"checks[{idx}].premise 必须为非空字符串（连续 carried 的共同前提）")
    if "discriminating_check" in c:
        dc = c["discriminating_check"]
        if not isinstance(dc, dict):
            errs.append(f"checks[{idx}].discriminating_check 必须为对象")
        else:
            for key in ("command", "expected_if_false"):
                if not signed_str(dc, key):
                    errs.append(f"checks[{idx}].discriminating_check.{key} 必须为非空字符串")
            if "observation" in dc and not signed_str(dc, "observation"):
                errs.append(f"checks[{idx}].discriminating_check.observation 若存在必须为非空字符串")
    if "verification" in c:
        v = c["verification"]
        if not isinstance(v, dict):
            errs.append(f"checks[{idx}].verification 必须为对象")
        else:
            st = v.get("status")
            if st not in VERIFICATION_STATUSES:
                errs.append(f"checks[{idx}].verification.status={st!r} 不在闭集 {VERIFICATION_STATUSES}")
            if not signed_str(v, "by"):
                errs.append(f"checks[{idx}].verification 必须带非空 by")
            if not signed_str(v, "evidence"):
                errs.append(f"checks[{idx}].verification 必须带非空 evidence（字符串；数组/数字不算取证）")
    return errs


def validate_v2_report_fields(data: dict) -> list[str]:
    """校验 v2 报告级扩展字段与轮次收敛规则。"""
    errs: list[str] = []
    r = data.get("round")
    if isinstance(r, int) and r >= ROUND_CAP:
        esc = data.get("escalation")
        if not isinstance(esc, dict) or not str(esc.get("to") or "").strip() or not str(esc.get("reason") or "").strip():
            errs.append(f"round={r} 达到或超过 {ROUND_CAP} 轮收敛上限，必须登记有效 escalation（需含 to 与 reason）")
    if "delta_only" in data:
        if not isinstance(data["delta_only"], bool):
            errs.append("`delta_only` 必须为 bool")
        elif data["delta_only"] is True:
            rf = data.get("reviewed_files")
            if not isinstance(rf, list) or not rf:
                errs.append("`delta_only=true` 时必须提供非空 `reviewed_files` 列表")
    if "escalation" in data and data["escalation"] is not None:
        esc = data["escalation"]
        if not isinstance(esc, dict):
            errs.append("`escalation` 若存在必须为对象")
        elif "approved_by" in esc and not signed_str(esc, "approved_by"):
            errs.append("`escalation.approved_by` 若存在必须为非空字符串（拍板人可追责，不给数字面子）")
    if "cli_status" in data:
        cs = data["cli_status"]
        if not isinstance(cs, str) or cs not in CLI_STATUSES:
            errs.append(f"`cli_status`={cs!r} 不在闭集 {CLI_STATUSES}")
    for key in ("completed_files", "failed_files", "waived_files", "reused_files"):
        if key in data:
            v = data[key]
            if not isinstance(v, list) or any(not isinstance(x, str) or not x.strip() for x in v):
                errs.append(f"`{key}` 必须为字符串列表且元素非空")
            elif len(set(v)) != len(v):
                errs.append(f"`{key}` 不得有重复项")
    if "cli_warnings" in data:
        v = data["cli_warnings"]
        if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
            errs.append("`cli_warnings` 必须为字符串列表")
    if "head_sha" in data and (not isinstance(data["head_sha"], str) or not data["head_sha"].strip()):
        errs.append("`head_sha` 若存在必须为非空字符串")
    if "selected_files" in data:
        v = data["selected_files"]
        if not isinstance(v, list) or any(not isinstance(x, str) or not x.strip() for x in v):
            errs.append("`selected_files` 必须为字符串列表且元素非空")
        elif len(set(v)) != len(v):
            errs.append("`selected_files` 不得有重复项")
    return errs


def validate_v3_report_fields(data: dict) -> list[str]:
    """v3 报告：delta 必须有 head_sha + 非空且不重复的 reviewed_files。"""
    errs: list[str] = []
    if data.get("delta_only") is True:
        head = data.get("head_sha")
        if not isinstance(head, str) or not head.strip():
            errs.append("v3 delta 报告必须提供非空 `head_sha`")
        rf = data.get("reviewed_files")
        if not isinstance(rf, list) or not rf:
            errs.append("v3 delta 报告必须提供非空 `reviewed_files` 列表")
        elif any(not isinstance(x, str) or not x.strip() for x in rf):
            errs.append("`reviewed_files` 必须为字符串列表且元素非空")
        elif len(set(rf)) != len(rf):
            errs.append("`reviewed_files` 不得有重复项")
    return errs


def validate_v4_report_fields(data: dict) -> list[str]:
    """v4 报告：必须有 `review_scope`（内容封口）+ 可选的 `review_scope_drift`（受控降级）。

    v4 只由带 `--scope-manifest` 的新落盘报告产生；v3 及以下不要求本字段（存量兼容）。
    """
    errs: list[str] = []
    scope = data.get("review_scope")
    if not isinstance(scope, dict):
        errs.append("v4 报告必须提供 `review_scope` 对象（manifest / sha256 / files）")
        return errs
    manifest = scope.get("manifest")
    if not isinstance(manifest, str) or not manifest.strip():
        errs.append("`review_scope.manifest` 必须为非空字符串（报告目录内文件名）")
    sha = scope.get("sha256")
    if not isinstance(sha, str) or not SCOPE_HASH_RE.fullmatch(sha):
        errs.append("`review_scope.sha256` 必须为 64 位小写 hex")
    files = scope.get("files")
    if not isinstance(files, list) or not files:
        errs.append("`review_scope.files` 必须为非空数组")
    else:
        seen: set[str] = set()
        current_paths: set[str] = set()
        round_no = data.get("round")
        for i, item in enumerate(files):
            if not isinstance(item, dict):
                errs.append(f"`review_scope.files[{i}]` 必须为对象")
                continue
            path = item.get("path")
            if not isinstance(path, str) or not path.strip():
                errs.append(f"`review_scope.files[{i}].path` 必须为非空字符串")
            elif path in seen:
                errs.append(f"`review_scope.files` 出现重复 path：{path}")
            else:
                seen.add(path)
            entry_sha = item.get("sha256")
            if not isinstance(entry_sha, str) or not SCOPE_ENTRY_HASH_RE.fullmatch(entry_sha):
                errs.append(f"`review_scope.files[{i}].sha256` 形状非法"
                            "（64 hex / size_mtime:<size>:<mtime_ns> / absent）")
            # 来源轮标记（issue #112 继承条目）：缺省或 == 本报告 round ⇒ 本轮实审条目；
            # 1 ≤ 来源轮 < round ⇒ 继承条目（前轮已审且未变化）；越界 / 非整数 ⇒ 形态红。
            rr = item.get("review_round")
            if rr is None or (isinstance(round_no, int) and isinstance(rr, int)
                              and not isinstance(rr, bool) and rr == round_no):
                if isinstance(path, str) and path:
                    current_paths.add(path)
            elif not (isinstance(round_no, int) and isinstance(rr, int)
                      and not isinstance(rr, bool) and 1 <= rr < round_no):
                errs.append(f"`review_scope.files[{i}].review_round` 非法：{rr!r}"
                            "（继承条目须 1 ≤ 来源轮 < 本报告 round）")
        if isinstance(data.get("reviewed"), int) and len(current_paths) != data["reviewed"]:
            errs.append(f"`review_scope.files` 本轮 {len(current_paths)} 个 ≠ reviewed {data['reviewed']}"
                        "（scope 必须覆盖实审集；继承条目按 review_round 来源轮另计）")
        if data.get("delta_only") is True and isinstance(data.get("reviewed_files"), list):
            if current_paths != set(data["reviewed_files"]):
                errs.append("`review_scope.files` 本轮文件集与 `reviewed_files` 集合不一致"
                            "（继承条目不参与本轮对账）")
    drift = data.get("review_scope_drift")
    if drift is not None:
        if not isinstance(drift, dict):
            errs.append("`review_scope_drift` 若存在必须为对象")
        else:
            for key in ("previous_sha256", "current_sha256"):
                v = drift.get(key)
                if not isinstance(v, str) or not SCOPE_HASH_RE.fullmatch(v):
                    errs.append(f"`review_scope_drift.{key}` 必须为 64 位小写 hex")
            for key in ("accepted_by", "accepted_at", "reason"):
                if not signed_str(drift, key):
                    errs.append(f"`review_scope_drift.{key}` 必须为非空字符串（可追责）")
            if "reviewed" in drift and not isinstance(drift["reviewed"], bool):
                errs.append("`review_scope_drift.reviewed` 若存在必须为 bool")
    stale = data.get("worktree_staleness")
    if stale is not None:
        if not isinstance(stale, dict):
            errs.append("`worktree_staleness` 若存在必须为对象")
        else:
            stale_sha = stale.get("sha256")
            if not isinstance(stale_sha, str) or not SCOPE_HASH_RE.fullmatch(stale_sha):
                errs.append("`worktree_staleness.sha256` 必须为 64 位小写 hex")
            stale_files = stale.get("files")
            if not isinstance(stale_files, list):
                errs.append("`worktree_staleness.files` 必须为数组")
            else:
                stale_seen: set[str] = set()
                for i, item in enumerate(stale_files):
                    if not isinstance(item, dict):
                        errs.append(f"`worktree_staleness.files[{i}]` 必须为对象")
                        continue
                    path = item.get("path")
                    if not isinstance(path, str) or not path.strip():
                        errs.append(f"`worktree_staleness.files[{i}].path` 必须为非空字符串")
                    elif path in stale_seen:
                        errs.append(f"`worktree_staleness.files` 出现重复 path：{path}")
                    else:
                        stale_seen.add(path)
                    entry_sha = item.get("sha256")
                    if not isinstance(entry_sha, str) or not SCOPE_STALENESS_HASH_RE.fullmatch(entry_sha):
                        errs.append(f"`worktree_staleness.files[{i}].sha256` 形状非法"
                                    "（64 hex / size_mtime / absent / symlink:<target> / type:<...>）")
            for key in ("excluded_prefixes", "skipped_unsupported"):
                value = stale.get(key)
                if not isinstance(value, list) or any(
                        not isinstance(x, str) or not x.strip() for x in value):
                    errs.append(f"`worktree_staleness.{key}` 必须为字符串数组")
            if not signed_str(stale, "computed_at"):
                errs.append("`worktree_staleness.computed_at` 必须为非空字符串")
    return errs
