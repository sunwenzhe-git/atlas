#!/usr/bin/env python3
"""atlas 共享内核 —— 独立审查报告策略与状态判定（D129）。

用于 `scripts/validate_review_report.py`（对账校验门）、
`scripts/cli_review_convert.py`（CLI 转换器）以及
`scripts/gen_e2e_scripts.py::review_report_status`（生成器阻断判断）。
纯标准库，无外部依赖。
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

LEVELS = ("Critical", "Major", "Minor")
ROUND_CAP = 4  # D129 过程收敛上限（转换器 / 形态门 / 台账共用同一个数）
FOCUS_QUESTION_KEYS = ("impact_radius", "responsibility", "special_cases_legacy")
FOCUS_QUESTION_VALUES = ("none", "finding")


def validate_focus_questions(raw: object, checks: object = None,
                             *, required: bool = False) -> list[str]:
    """极简三问锚校验（RFC-20261225-01）：3 键闭集，值 ∈ {none, finding}。

    - 缺失且 required=False ⇒ 返回空（历史 v4 / 外部 CLI 零追溯）；
    - required=True 或字段存在（含 null / 非 dict）⇒ 强制校验键集严格相等与值闭集；
    - 任一题标 `finding` 时，`checks` 必须含至少 1 条 finding（不得静默放行）。
    """
    if raw is None and not required:
        return []
    if not isinstance(raw, dict):
        return ["`focus_questions` 必须为对象（含 impact_radius / responsibility / special_cases_legacy）"]
    expected = set(FOCUS_QUESTION_KEYS)
    actual = set(raw.keys())
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        parts: list[str] = []
        if missing:
            parts.append(f"缺键 {missing}")
        if extra:
            parts.append(f"含未知键 {extra}")
        return [f"`focus_questions` 键集必须严格等于 {list(FOCUS_QUESTION_KEYS)}（{'；'.join(parts)}）"]
    errs: list[str] = []
    has_finding = False
    for key in FOCUS_QUESTION_KEYS:
        val = raw.get(key)
        if val not in FOCUS_QUESTION_VALUES:
            errs.append(f"`focus_questions.{key}`={val!r} 不在闭集 {list(FOCUS_QUESTION_VALUES)}")
        elif val == "finding":
            has_finding = True
    if has_finding:
        if not isinstance(checks, list) or not any(isinstance(c, dict) for c in checks):
            errs.append("`focus_questions` 存在 `finding` 但 `checks[]` 为空"
                        "（命中三问问题必须写入 checks[]，不得静默放行）")
    return errs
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
# scope 契约 v2（RFC-20261223-04）：逐树内容封口
SCOPE_TREE_OID_RE = re.compile(r"^[0-9a-f]{40}$")
SCOPE_TREE_ROOT_RE = re.compile(r"^(?:\.|[^/\\]+(?:/[^/\\]+)*)$")
SCOPE_TREE_KEYS = ("root", "hash_source", "base", "base_ref", "head", "head_ref")
SCOPE_FILE_KEYS = {"path", "tree", "status", "sha256", "size", "hash_mode",
                   "base_sha256", "review_round", "git_mode"}
SCOPE_HASH_MODES = ("sha256", "size_mtime", "absent")
# Git 文件模式锚：取自索引或提交树（含已钉住 head 的工作树源），删除侧固定 000000
SCOPE_GIT_MODE_RE = re.compile(r"^(?:000000|100644|100755|120000|160000)$")
SCOPE_GIT_MODE_ABSENT = "000000"


def _scope_path_under(path: str, tree_root: str) -> bool:
    return tree_root == "." or path == tree_root or path.startswith(tree_root + "/")


def scope_tree_for_path(path: str, trees: list[dict]) -> str | None:
    """最长路径段前缀归属（`web` 不匹配 `web2/...`）；`. `兜底。"""
    best: tuple[int, str] | None = None
    for tree in trees:
        if not isinstance(tree, dict):
            continue
        root = str(tree.get("root") or "")
        if _scope_path_under(path, root):
            rank = 0 if root == "." else len(root)
            if best is None or rank > best[0]:
                best = (rank, root)
    return best[1] if best else None


def manifest_digest(trees: list[dict], files: list[dict]) -> str:
    """scope 契约 v2 的唯一摘要：规范投影的 UTF-8 字节 sha256。

    只签内容与树钉：`trees` 取 `hash_source/root/base/head`，`files` 取
    `path/tree/sha256/hash_mode` + 有则 `base_sha256` + 有则 `review_round` + 有则
    `git_mode`；`status/size/base_ref/head_ref` 是**不签名元数据**（人读/展示，不参与摘要）。
    旧条目没有 `git_mode` 键 ⇒ 摘要仍是原投影（旧 scope 按原摘要读）。
    """
    tree_proj = [
        {"hash_source": t.get("hash_source"), "root": t.get("root"),
         "base": t.get("base"), "head": t.get("head")}
        for t in sorted(trees, key=lambda x: str(x.get("root") or ""))
    ]
    file_proj = []
    for item in sorted(files, key=lambda x: str(x.get("path") or "")):
        proj = {"path": item.get("path"), "tree": item.get("tree"),
                "sha256": item.get("sha256"), "hash_mode": item.get("hash_mode")}
        if item.get("base_sha256") is not None:
            proj["base_sha256"] = item["base_sha256"]
        if item.get("review_round") is not None:
            proj["review_round"] = item["review_round"]
        if item.get("git_mode") is not None:
            proj["git_mode"] = item["git_mode"]
        file_proj.append(proj)
    payload = json.dumps({"trees": tree_proj, "files": file_proj},
                         sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_scope_trees_shape(trees: object, files: object) -> list[str]:
    """scope 契约 v2 的纯结构校验（不读盘、不 import 封口内核）。

    树集合、树钉形态、文件条目白名单、路径段归属、删除条 `base_sha256` 约束都由
    这里单源判；现场层（目录/git 根）由 `review_scope_core.validate_scope_trees` 判。
    """
    errs: list[str] = []
    if not isinstance(trees, list) or not trees:
        return ["`trees` 必须为非空数组"]
    roots: set[str] = set()
    hash_sources: set[str] = set()
    for i, tree in enumerate(trees):
        if not isinstance(tree, dict):
            errs.append(f"`trees[{i}]` 必须为对象")
            continue
        missing = [k for k in SCOPE_TREE_KEYS if k not in tree]
        if missing:
            errs.append(f"`trees[{i}]` 缺键：{missing}")
        for key in SCOPE_TREE_KEYS:
            if key in tree and not isinstance(tree[key], str):
                errs.append(f"`trees[{i}].{key}` 必须为字符串")
        root = tree.get("root")
        if isinstance(root, str):
            bad_seg = root != "." and any(part in ("", ".", "..") for part in root.split("/"))
            if not SCOPE_TREE_ROOT_RE.fullmatch(root) or bad_seg:
                errs.append(f"`trees[{i}].root` 非法：{root!r}")
            elif root in roots:
                errs.append(f"`trees` 出现重复 root：{root}")
            else:
                roots.add(root)
        hs = tree.get("hash_source")
        if isinstance(hs, str):
            if hs not in ("worktree", "index", "commit"):
                errs.append(f"`trees[{i}].hash_source` 不在闭集：{hs!r}")
            else:
                hash_sources.add(hs)
        base = tree.get("base")
        if isinstance(base, str) and not (base == "" or SCOPE_TREE_OID_RE.fullmatch(base)):
            errs.append(f"`trees[{i}].base` 必须为 40 位小写 hex 或空串")
        head = tree.get("head")
        if isinstance(hs, str) and isinstance(head, str):
            if hs == "index" and head != "INDEX":
                errs.append(f"`trees[{i}].head` index 必须为 'INDEX'")
            elif hs == "commit" and not SCOPE_TREE_OID_RE.fullmatch(head):
                errs.append(f"`trees[{i}].head` commit 必须为 40 位小写 hex")
            elif hs == "worktree" and not (head == "" or SCOPE_TREE_OID_RE.fullmatch(head)):
                errs.append(f"`trees[{i}].head` worktree 必须为 40 位小写 hex 或空串")
    if trees and isinstance(trees[0], dict) and trees[0].get("root") != ".":
        errs.append("`trees[0].root` 必须为 '.'")
    if len(hash_sources) > 1:
        errs.append(f"同一 manifest 所有树 hash_source 必须相同：{sorted(hash_sources)}")

    if not isinstance(files, list) or not files:
        errs.append("`files` 必须为非空数组")
        return errs
    seen: set[str] = set()
    for i, item in enumerate(files):
        if not isinstance(item, dict):
            errs.append(f"`files[{i}]` 必须为对象")
            continue
        extra = sorted(set(item) - SCOPE_FILE_KEYS)
        if extra:
            errs.append(f"`files[{i}]` 含未知键：{extra}")
        path = item.get("path")
        if not isinstance(path, str) or not path.strip():
            errs.append(f"`files[{i}].path` 必须为非空字符串")
            path = None
        else:
            if path.startswith("/") or "\\" in path or ".." in path.split("/") \
                    or path.endswith("/"):
                errs.append(f"`files[{i}].path` 非法：{path!r}")
            elif path in seen:
                errs.append(f"`files` 出现重复 path：{path}")
            else:
                seen.add(path)
        tree = item.get("tree")
        if not isinstance(tree, str) or tree not in roots:
            errs.append(f"`files[{i}].tree` 不在 trees 中：{tree!r}")
        elif path is not None and scope_tree_for_path(path, trees) != tree:
            errs.append(f"`files[{i}].tree` 与最长路径段前缀不符：path={path!r} tree={tree!r}")
        sha = item.get("sha256")
        if not isinstance(sha, str) or not SCOPE_ENTRY_HASH_RE.fullmatch(sha):
            errs.append(f"`files[{i}].sha256` 形状非法")
        mode = item.get("hash_mode")
        if mode not in SCOPE_HASH_MODES:
            errs.append(f"`files[{i}].hash_mode` 不在闭集：{mode!r}")
        elif isinstance(sha, str):
            if sha == "absent" and mode != "absent":
                errs.append(f"`files[{i}]` sha256=absent 时 hash_mode 必须为 absent")
            elif sha.startswith("size_mtime:") and mode != "size_mtime":
                errs.append(f"`files[{i}]` size_mtime 条目 hash_mode 必须为 size_mtime")
            elif sha != "absent" and not sha.startswith("size_mtime:") and mode != "sha256":
                errs.append(f"`files[{i}]` 内容条目 hash_mode 必须为 sha256")
        deletion = sha == "absent" and mode == "absent"
        base_sha = item.get("base_sha256")
        if deletion:
            if not isinstance(base_sha, str) or not SCOPE_HASH_RE.fullmatch(base_sha):
                errs.append(f"`files[{i}].base_sha256` 删除条必须为 64 位小写 hex")
        elif "base_sha256" in item:
            errs.append(f"`files[{i}].base_sha256` 只允许出现在删除条")
        if "status" in item and not isinstance(item["status"], str):
            errs.append(f"`files[{i}].status` 必须为字符串")
        if "size" in item and (not isinstance(item["size"], int)
                               or isinstance(item["size"], bool) or item["size"] < 0):
            errs.append(f"`files[{i}].size` 必须为非负整数")
        if "git_mode" in item:
            git_mode = item["git_mode"]
            if not isinstance(git_mode, str) or not SCOPE_GIT_MODE_RE.fullmatch(git_mode):
                errs.append(f"`files[{i}].git_mode` 形状非法"
                            f"（须为 000000/100644/100755/120000/160000）：{git_mode!r}")
            elif deletion and git_mode != SCOPE_GIT_MODE_ABSENT:
                errs.append(f"`files[{i}]` 删除条 git_mode 必须为 000000")
            elif not deletion and git_mode == SCOPE_GIT_MODE_ABSENT:
                errs.append(f"`files[{i}]` 非删除条 git_mode 不得为 000000")
            elif hash_sources and hash_sources == {"worktree"}:
                tree_obj = next((t for t in trees if isinstance(t, dict) and t.get("root") == tree), None)
                if not (isinstance(tree_obj, dict)
                        and SCOPE_TREE_OID_RE.fullmatch(str(tree_obj.get("head") or ""))):
                    errs.append(f"`files[{i}]` 未钉住提交的 worktree 源不得携带 git_mode"
                                "（文件模式只取索引 / 提交树，不从工作树推断）")
        rr = item.get("review_round")
        if rr is not None and (not isinstance(rr, int) or isinstance(rr, bool) or rr < 1):
            errs.append(f"`files[{i}].review_round` 必须为正整数")
    return errs


def anchor_compatible(current: dict, prior: dict) -> bool:
    """继承判据：内容摘要 + 删除基线锚 + 树归属 + Git 文件模式四对齐。

    v1 prior（无 `tree`/`base_sha256`）只允许非删除条目、且当前条目仍在根树；
    v1 删除条没有基线锚 ⇒ 不可继承，必须重审。文件模式任一侧有锚即须相等：前轮记录
    没有模式锚（旧版产出）而当前条目带锚 ⇒ 不可继承（无法证明模式经审查，须显式重审）。
    """
    if not isinstance(current, dict) or not isinstance(prior, dict):
        return False
    if current.get("sha256") != prior.get("sha256"):
        return False
    if prior.get("sha256") == "absent" and "base_sha256" not in prior:
        return False
    if "base_sha256" in prior or "base_sha256" in current:
        if current.get("base_sha256") != prior.get("base_sha256"):
            return False
    if "git_mode" in prior or "git_mode" in current:
        if current.get("git_mode") != prior.get("git_mode"):
            return False
    return current.get("tree", ".") == prior.get("tree", ".")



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
        if (not isinstance(esc, dict) or not str(esc.get("to") or "").strip()
                or not str(esc.get("reason") or "").strip()
                or not signed_str(esc, "approved_by")):
            errs.append(f"round={r} 达到或超过 {ROUND_CAP} 轮收敛上限，必须登记有效 escalation（需含 to、reason 与非空字符串 approved_by）")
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
    """v4 报告：`review_scope`（内容封口）+ 可选 `review_scope_drift` / `worktree_staleness`。

    scope 契约 v1（无 `schema_version`）逐字兼容；v2 走 `validate_scope_trees_shape`
    与 `manifest_digest` 自检，并把 `review_round` 的来源轮约束抬到 report 层。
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
    reviewed_files = data.get("reviewed_files")
    scope_version = scope.get("schema_version", 1)
    if type(scope_version) is not int or scope_version not in (1, 2):
        errs.append(f"`review_scope.schema_version` 非法：{scope_version!r}")
        return errs

    if scope_version == 2:
        trees = scope.get("trees")
        if not isinstance(trees, list) or not trees:
            errs.append("scope v2 报告必须提供非空 `review_scope.trees`")
            return errs
        shape_errors = validate_scope_trees_shape(trees, files)
        if shape_errors:
            return errs + shape_errors
        if isinstance(sha, str):
            if manifest_digest(trees, files) != sha:
                errs.append("`review_scope.sha256` 与 trees/files 的 manifest_digest 不一致")
        if scope.get("hash_source") != trees[0]["hash_source"]:
            errs.append("`review_scope.hash_source` 必须等于 trees[].hash_source")
        round_no = data.get("round")
        current_paths: set[str] = set()
        if isinstance(files, list):
            for i, item in enumerate(files):
                if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                    continue
                rr = item.get("review_round")
                if rr is None or (isinstance(round_no, int) and not isinstance(round_no, bool)
                                  and rr == round_no):
                    current_paths.add(item["path"])
                elif not (isinstance(round_no, int) and not isinstance(round_no, bool)
                          and isinstance(rr, int) and not isinstance(rr, bool)
                          and 1 <= rr <= round_no):
                    errs.append(f"`review_scope.files[{i}].review_round` 非法：{rr!r}"
                                "（须 1 ≤ 来源轮 ≤ 本报告 round）")
            if isinstance(data.get("reviewed"), int) and len(current_paths) != data["reviewed"]:
                errs.append(f"`review_scope.files` 本轮 {len(current_paths)} 个 ≠ reviewed {data['reviewed']}"
                            "（scope 必须覆盖实审集；继承条目按 review_round 来源轮另计）")
            if data.get("delta_only") is True and isinstance(reviewed_files, list):
                if (not all(isinstance(path, str) for path in reviewed_files)
                        or current_paths != set(reviewed_files)):
                    errs.append("`review_scope.files` 本轮文件集与 `reviewed_files` 集合不一致"
                                "（继承条目不参与本轮对账）")
    else:
        if isinstance(scope, dict) and "trees" in scope:
            errs.append("scope v1 报告不得出现 `trees`（v2 字段）")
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
                if "tree" in item or "base_sha256" in item or "git_mode" in item:
                    errs.append(f"`review_scope.files[{i}]` v1 不得出现 `tree`/`base_sha256`/`git_mode`（v2 字段）")
                entry_sha = item.get("sha256")
                if not isinstance(entry_sha, str) or not SCOPE_ENTRY_HASH_RE.fullmatch(entry_sha):
                    errs.append(f"`review_scope.files[{i}].sha256` 形状非法"
                                "（64 hex / size_mtime:<size>:<mtime_ns> / absent）")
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
            if data.get("delta_only") is True and isinstance(reviewed_files, list):
                if (not all(isinstance(path, str) for path in reviewed_files)
                        or current_paths != set(reviewed_files)):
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


# §3 必备键 → 期望类型（bool 必须先于 int 判——Python 里 bool 是 int 子类）
REQUIRED_KEYS: list[tuple[str, type]] = [
    ("ok", bool), ("status", str), ("root", str), ("scope", str),
    ("unit", str), ("round", int), ("checks", list), ("other", list),
]


class ReportResult:
    def __init__(self) -> None:
        self.checks: list[dict] = []

    def add(self, check: str, level: str, detail: str = "") -> None:
        self.checks.append({"check": check, "level": level, "detail": detail})

    @property
    def status(self) -> str:
        levels = {c["level"] for c in self.checks}
        if "FAIL" in levels:
            return "FAIL"
        return "WARN" if "WARN" in levels else "PASS"


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def validate_report_data(d: Path, data: dict) -> ReportResult:
    """转换校验与工作流复用同一份已读取的报告。"""
    res = ReportResult()
    rj = d / "review.json"
    if not isinstance(data, dict):
        res.add("review.json 可读", "FAIL", "顶层不是 JSON 对象")
        return res
    res.add("review.json 可读", "PASS", str(rj))

    has_readme = (d / "README.md").is_file()
    res.add("双份留痕（骨架 §2.5）", "PASS" if has_readme else "FAIL",
            "README.md 与 review.json 双份" if has_readme else "缺 README.md（人读侧）")

    bad: list[str] = []
    for k, t in REQUIRED_KEYS:
        v = data.get(k)
        if v is None or not isinstance(v, t) or (t is int and isinstance(v, bool)):
            bad.append(f"`{k}` 缺失或类型非 {t.__name__}")
        elif t is str and not str(v).strip():
            bad.append(f"`{k}` 为空")
    r = data.get("round")
    if _is_int(r) and r < 1:
        bad.append("`round` 必须 ≥ 1")
    exec_val = data.get("executed")
    if exec_val is not None and not isinstance(exec_val, bool):
        bad.append("`executed` 若存在必须为 bool")
    res.add("契约形态（§3 必备键）", "FAIL" if bad else "PASS",
            "；".join(bad) if bad else f"{len(REQUIRED_KEYS)} 键齐且类型对")

    checks = data.get("checks") if isinstance(data.get("checks"), list) else []
    other = data.get("other") if isinstance(data.get("other"), list) else []
    bad_lv: list[str] = []
    schema_version = data.get("schema_version", 1)
    if not _is_int(schema_version) or schema_version < 1:
        bad_lv.append("`schema_version` 若存在必须为 ≥ 1 的整数")
        schema_version = 0
    for i, c in enumerate(checks):
        if not isinstance(c, dict):
            bad_lv.append(f"checks[{i}] 不是对象")
            continue
        if c.get("level") not in LEVELS:
            bad_lv.append(f"checks[{i}].level={c.get('level')!r} 不在闭集")
        rb = c.get("rollback")
        if not (isinstance(rb, str) and rb.strip()):
            bad_lv.append(f"checks[{i}] 缺非空 rollback（骨架 §2.4）")
        if schema_version >= 2:
            bad_lv.extend(validate_v2_finding(c, i))

    if schema_version >= 2:
        bad_lv.extend(validate_v2_report_fields(data))
        if schema_version >= 3:
            bad_lv.extend(validate_v3_report_fields(data))
        if schema_version >= 4:
            bad_lv.extend(validate_v4_report_fields(data))
        # v2 去重指纹校验：未 fixed 的 finding 不得有重复 fingerprint
        fps: dict[str, int] = {}
        for c in checks:
            if isinstance(c, dict) and c.get("fingerprint") and c.get("disposition") != "fixed":
                fp = str(c["fingerprint"])
                fps[fp] = fps.get(fp, 0) + 1
        dup_fps = [fp for fp, cnt in fps.items() if cnt > 1]
        if dup_fps:
            bad_lv.append(f"存在重复 finding 指纹（D129 去重）：{dup_fps}")

    res.add("分级闭集 + 回退环", "FAIL" if bad_lv else "PASS",
            ("；".join(bad_lv))[:200] if bad_lv else f"{len(checks)} 条 finding 闭集与回退环齐")

    # 极简三问锚（RFC-20261225-01）：独立于 schema_version（防 --schema-version 1 绕过），
    # 只对携带 focus_questions 或 focus_questions_required=true 的报告生效（历史 v4 / 外部 CLI 零追溯）。
    fq_req_present = "focus_questions_required" in data
    fq_req = data.get("focus_questions_required")
    fq_bad: list[str] = []
    if fq_req_present and not isinstance(fq_req, bool):
        fq_bad.append("`focus_questions_required` 若存在必须为 bool")
    if "focus_questions" in data or fq_req is True:
        fq_bad.extend(validate_focus_questions(
            data.get("focus_questions"), checks, required=True))
        res.add("审查焦点三问（focus_questions）", "FAIL" if fq_bad else "PASS",
                "；".join(fq_bad) if fq_bad else "3 键闭集与 checks 自洽齐")
    elif fq_bad:
        res.add("审查焦点三问（focus_questions）", "FAIL", "；".join(fq_bad))

    # 应审/实审先解析（映射复算要把 §6 第 8 条的 WARN 下限算进去 —— cli_review_convert 同规则：
    # Critical ⇒ FAIL；否则 Major 或 M≠N 或预算击穿 ⇒ WARN；否则 PASS）
    exp, rev = data.get("expected"), data.get("reviewed")
    exec_val = data.get("executed")
    delta_issues = delta_warnings(data, checks, other)
    warn_floor = (data.get("budget_exceeded") is True) or count_floor(rev, exp) or (
        exec_val is False) or cli_warn_floor(data) or bool(delta_issues)
    expect = calculate_status(checks, warn_floor=warn_floor,
                                            schema_version=schema_version)
    st, ok = data.get("status"), data.get("ok")
    map_bad: list[str] = []
    if st != expect:
        map_bad.append(f"status={st!r} ≠ 映射复算 {expect}（§3 写死 + §6 第 8 条下限 + D129）")
    if ok is not (expect != "FAIL"):
        map_bad.append(f"ok={ok!r} ≠ (status != FAIL)")
    res.add("状态映射复算（§3 写死 + §6 下限）", "FAIL" if map_bad else "PASS",
            "；".join(map_bad) if map_bad else f"status={expect} 与分级 / 对账下限一致")

    cli_status = data.get("cli_status")
    failed_files = data.get("failed_files")
    if cli_status is not None or isinstance(failed_files, list):
        cli_floor = cli_warn_floor(data)
        res.add("CLI 审查状态（coverage）", "WARN" if cli_floor else "PASS",
                f"cli_status={cli_status or '<absent>'}；"
                f"failed_files={len(failed_files) if isinstance(failed_files, list) else 0}")

    if data.get("delta_only") is True:
        all_delta = delta_issues + delta_notes(data)
        res.add("delta 对账（v3）" if schema_version >= 3 else "delta 对账（v2 兼容）",
                "WARN" if all_delta else "PASS",
                "；".join(all_delta) or "head_sha / reviewed_files 齐全")

    if exp is None and rev is None:
        res.add("应审/实审对账（§6 第 8 条）", "FAIL",
                "缺 `expected` / `reviewed` —— 缺权威输入不得给「通过」（单审查者实例记 1/1）")
    elif (exp is None) != (rev is None):
        res.add("应审/实审对账（§6 第 8 条）", "FAIL",
                f"expected={exp!r} / reviewed={rev!r} 只有一半 —— 对账不可判")
    elif not (_is_int(exp) and _is_int(rev)):
        res.add("应审/实审对账（§6 第 8 条）", "FAIL",
                f"expected={exp!r} / reviewed={rev!r} 必须是整数")
    elif rev < exp:
        res.add("应审/实审对账（§6 第 8 条）", "WARN",
                f"应审 {exp} / 实审 {rev} —— 少审 M<N，查静默跳过（§6 第 8 条）")
    elif rev > exp:
        res.add("应审/实审对账（§6 第 8 条）", "WARN",
                f"应审 {exp} / 实审 {rev} —— 多报 M>N，无 coverage 时实审数只剩 CLI 自评")
    elif data.get("budget_exceeded"):
        res.add("应审/实审对账（§6 第 8 条）", "WARN",
                "budget_exceeded —— 预算击穿（§6 第 6 条熔断），结论覆盖面受限")
    else:
        res.add("应审/实审对账（§6 第 8 条）", "PASS", f"应审 {exp} / 实审 {rev}")
    return res
