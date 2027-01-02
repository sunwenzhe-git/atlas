#!/usr/bin/env python3
"""实例⑤实现代码独立审查 —— 一键编排（RFC-20261103-05）。

把 `shared/closeout.md` 步骤 10 的 6 步手工命令收成一个入口，**只编排不重写判据**：

    inputs（可选）→ background（指针化）→ preview 取 N → CLI review 出 cli.json
    → scope manifest（coverage.completed / --reviewed-files）→ cli_review_convert
    → validate_review_report --scope-manifest → review_closure

无可用 CLI（impl_review 未配置 / llm 为 null / executor: session）时走**会话执行器**
（issue #68）：只产 `review-request.md` 派工包并以「待审」退出（exit 2，不是通过）；
当前会话派 fresh-context 子代理写 `<报告目录>/cli.json` 后复跑，从 scope manifest 继续。
派工时把 (unit, round, 候选内容) 登记到 `<报告目录>/review-dispatch.json`（issue #105）：
子代理产物只对这一组有效，复跑时三者任一不符即不消费——旧产物归档 `cli.stale/` 后按
当前候选重新派工；同一候选同一轮可断点续跑。

用法：

    atlas review --unit <需求ID> --from main --to HEAD
    atlas review --unit <需求ID> --from main --to HEAD --delta-only \
        --base-sha <r1-head> --head-sha <修复后 head> --round 2
    atlas review ... --dry-run          # 只跑 preview（只读）+ 打印将执行命令，不写盘
    atlas review ... --cli <name>       # 覆盖 stack-profile 的 impl_review.cli

退出码：0 全步通过（WARN 不置红）；1 有 FAIL（converter/validator）；2 输入/前置错误
（含会话执行器的「待审」）；子步非 0/1/2 的原退出码透传（如外部 CLI 的 7）。纯标准库。
"""
# ATLAS_CHANGE_AUTO_V1
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from _support.layout import (  # noqa: E402
    LayoutError, TASK_CARD_PREFIX, load_layout, review_artifact_prefixes,
)
from _support.win_compat import subprocess_target  # noqa: E402
from _support import proc_group  # noqa: E402
from _support import change_set  # noqa: E402
from _support import review_policy  # noqa: E402
from _support import review_scope_core as scope_core  # noqa: E402
from _support.siblings import load_module  # noqa: E402
from _support.bug_backflow import (  # noqa: E402
    BackflowError, resolve_defect_root, review_anchor, validate_backflow,
)
from _support.bug_record import atomic_write_bytes, read_record  # noqa: E402
from _support.guarded_continuation import (  # noqa: E402
    PlanError as TaskPathError, WriteLock, WriteLockError, resolve_task_dir,
)
from _support.workflow_causes import exit_code_for  # noqa: E402
from _support.workflow_verify import (  # noqa: E402
    ExplicitCheck, add_rebind_argument, check_command_digest, range_resume_blocked, run_toolchain_check, worktree_drift,
)
from _support.workflow_plan import (  # noqa: E402
    load_tasks, requirement_card_gate, resolve_requirement_root,
)
from _support.workflow_progress import _classify_staged  # noqa: E402

stack_profile = load_module("stack_profile")

UNIT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
# 真 CLI flag 形态锁（测试与 shared/closeout.md 步骤 10 双向比对；改契约必须同步这里）
PREVIEW_FLAGS = ("--preview", "--from", "--to")
REVIEW_FLAGS = ("--audience", "--format", "--output", "--background-file", "--from", "--to")
# 会话执行器派工登记与过期产物归档位（issue #105）
DISPATCH_FILE = "review-dispatch.json"
STALE_DIR = "cli.stale"


def die(msg: str, code: int = 2) -> int:
    print(f"ERROR: {msg}", file=sys.stderr)
    return code


def info(msg: str) -> None:
    print(msg)


def load_impl_review(root: Path) -> dict:
    """读 stack-profile 的 impl_review；缺段/缺文件 = 全 None（调用方按会话执行器处理）。"""
    try:
        lay = load_layout(root)
    except LayoutError as exc:
        return {"cli": None, "llm": None, "executor": None, "error": str(exc)}
    p = lay.stack_profile
    if not p.is_file():
        return {"cli": None, "llm": None, "executor": None}
    try:
        data = stack_profile.parse_profile(p.read_text(encoding="utf-8"))
    except Exception as exc:  # 解析失败不裸崩；按未配处理并保留原因
        return {"cli": None, "llm": None, "executor": None, "error": str(exc)}
    impl = data.get("impl_review")
    if not isinstance(impl, dict):
        return {"cli": None, "llm": None, "executor": None}
    return {"cli": impl.get("cli"), "llm": impl.get("llm"),
            "executor": impl.get("executor")}


def resolve_executor(impl: dict, cli_override: str | None) -> tuple[str, str | None, str]:
    """执行器判定：cli（外部进程）/ session（当前会话派 fresh-context 子代理）。

    返回 (executor, cli, 说明)。未声明 executor 时：cli + llm 齐备才走 CLI，
    否则回落 session —— 不再用 SKIP 把「未配置」伪装成已走完（issue #68）。
    """
    if cli_override:
        return "cli", cli_override, "显式 --cli 覆盖"
    declared = str(impl.get("executor") or "").strip().lower()
    cli, llm = impl.get("cli"), impl.get("llm")
    if declared not in ("", "cli", "session"):
        raise SystemExit(die(f"impl_review.executor 只支持 cli|session，当前为 {declared!r}"))
    if declared == "cli":
        if not cli:
            raise SystemExit(die("impl_review.executor=cli 但 impl_review.cli 未配置"
                                 "（改 executor: session，或配置 cli + llm）"))
        return "cli", cli, ""
    if declared == "session":
        return "session", None, ""
    if cli and llm is not None:
        return "cli", cli, ""
    return "session", None, (
        "impl_review.llm 未配置，CLI 不可执行" if cli else "impl_review.cli 未配置")


def preview_argv(cli: str, ref_from: str | None = None, ref_to: str | None = None,
                 *, staged: bool = False) -> list[str]:
    if staged:
        return [cli, "review", "--preview"]
    return [cli, "review", "--preview", "--from", ref_from or "", "--to", ref_to or ""]


def review_argv(cli: str, ref_from: str | None = None, ref_to: str | None = None,
                out_json: Path = Path("cli.json"), background: Path = Path("background.md"),
                *, staged: bool = False) -> list[str]:
    base = [cli, "review", "--audience", "agent", "--format", "json",
            "--output", str(out_json), "--background-file", str(background)]
    if staged:
        return base
    return base + ["--from", ref_from or "", "--to", ref_to or ""]


def parse_preview_n(output: str) -> int | None:
    m = re.search(r"Will review\s*:?\s*(\d+)", output or "", re.I)
    return int(m.group(1)) if m else None


def _run(argv: list[str], root: Path, *, capture: bool = False):
    cmd = subprocess_target(argv[0], argv[1:])
    return subprocess.run(cmd, cwd=str(root), capture_output=capture,
                          text=True, encoding="utf-8", errors="replace")


def _show(pr, *, capture: bool) -> None:
    if capture:
        if pr.stdout:
            print(pr.stdout.rstrip())
        if pr.stderr:
            print(pr.stderr.rstrip(), file=sys.stderr)


def _asset_root(root: Path) -> tuple[str, str, str]:
    """返回 (prd 目录, 用例目录, 索引路径) 的布局值；布局失败回退 product/ 默认。"""
    try:
        lay = load_layout(root)
        return (lay.print_value("facts"), lay.print_value("e2e_cases"),
                lay.print_value("e2e_index"))
    except LayoutError:
        return "product/facts", "product/e2e/cases", "product/e2e/e2e-index.md"


_FALLBACK_FOCUS_QUESTIONS = [
    "1. **影响辐射面**：本次 diff 是否改变了本需求范围之外的模块所依赖的行为（接口契约、共享数据、公共语义）？",
    "2. **职责归属**：复杂逻辑是否堆积在不该承载它的层？是否存在单调用者的抽象层、无人设置的配置项或复制散落？",
    "3. **特例与退役模式**：是否存在只为通过验收用例而写的特例路径？是否把已标记退役的旧实现模式复制进了新代码？",
]


def _load_focus_questions_text(root: Path) -> list[str]:
    """运行时从 single-source `shared/independent-review.md` §10.4 抽取三问正文。"""
    candidates = (
        root / ".atlas" / "shared" / "independent-review.md",
        root / "shared" / "independent-review.md",
        HERE.parent / "shared" / "independent-review.md",
    )
    for path in candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^###\s+10\.4\b.*$", text, re.MULTILINE)
        if not m:
            continue
        items: list[str] = []
        for line in text[m.end():].splitlines():
            s = line.strip()
            if s.startswith("### "):
                break
            if re.match(r"^[123]\.\s+\*\*", s):
                items.append(s)
                if len(items) == 3:
                    return items
    return list(_FALLBACK_FOCUS_QUESTIONS)


_CONVENTION_RULES_FALLBACK = [
    '1. 实现代码偏离某条约定 ⇒ 可写 finding（`category: maintainability`，证据链指到 `conventions/<topic>.md:<行>`）；'
    '**约定只是证据源、不是判级器**——级别仍按 §10.4 三问与既有 Critical / Major / Minor 口径定，'
    '仅因偏离约定、无实质影响的应定为 Minor（定为 Minor 时不阻断收口）。',
    '2. 本次改动让某条约定过时 ⇒ 在 `cli.json.warnings` 追加 '
    '`{"file": "<约定文件>", "type": "convention_stale", "message": "<一句话>"}`（转换器只收 dict）；'
    '**不改约定文件**（改已有约定走 `.atlas/shared/layout.md` §4.1 的确认门）。',
]


def _load_convention_rules_text(root: Path) -> list[str]:
    """运行时从 single-source `shared/independent-review.md` §10.1「约定对照」抽取义务两条（RFC-20261227-01 件 2）。"""
    candidates = (
        root / ".atlas" / "shared" / "independent-review.md",
        root / "shared" / "independent-review.md",
        HERE.parent / "shared" / "independent-review.md",
    )
    for path in candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^###\s+10\.1\b.*$", text, re.MULTILINE)
        if not m:
            continue
        m2 = re.search(r"^\s*-\s+\*\*约定对照", text[m.end():], re.MULTILINE)
        if not m2:
            continue
        items: list[str] = []
        for line in text[m.end() + m2.end():].splitlines():
            s = line.strip()
            if re.match(r"^[12]\.\s+", s):
                items.append(s)
                if len(items) == 2:
                    return items
            elif items and s and not s.startswith("-"):
                break
    return list(_CONVENTION_RULES_FALLBACK)


_STAGED_SCOPE_RULE_FALLBACK = (
    "`--staged` 审查的应审集 = 暂存面的全部候选文件（非豁免口径：剔除审查产物目录、`.atlas/tasks/` 卡面"
    "与回推登记豁免产物（`declared_review_extras`），含其他卡 `paths` 内的暂存文件）：round 1 将候选全部列入 "
    "`manifest.coverage.selected[]` 与 `completed[]`；round ≥ 2 按派工「本轮必审」清单列入 `selected[]` 与 "
    "`completed[]`，自动继承条目交由审查编排并入封口、不重复写入本轮 `selected[]`/`completed[]`。"
    "任务卡 `paths` 外的暂存文件提示只用于审查焦点三问与 `checks[]` 核对归属/越界，不是免审清单；"
    "`session` 执行器在消费 `cli.json` 前校验派工登记的 `required_files ⊆ completed[]`，缺失即退回（exit 2），"
    "旧派工缺快照时仍由 verify/finish 的 `scope_stale` fail-closed 兜底。派工单（session）按上述分轮口径"
    "给出候选/清单指引，自动背景（cli）附本口径原文并在「范围边界」节列出 `paths` 外暂存候选"
    "（CLI 实审面仍以其 `--staged` diff 全集为准）。"
)


def _load_staged_scope_rule_text(root: Path) -> str:
    """运行时从 single-source `shared/independent-review.md` §10.1「--staged 应审口径」抽正文句。"""
    candidates = (
        root / ".atlas" / "shared" / "independent-review.md",
        root / "shared" / "independent-review.md",
        HERE.parent / "shared" / "independent-review.md",
    )
    for path in candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^###\s+10\.1\b.*$", text, re.MULTILINE)
        if not m:
            continue
        seg = text[m.end():]
        nxt = re.search(r"^###\s+", seg, re.MULTILINE)
        if nxt:
            seg = seg[:nxt.start()]
        m2 = re.search(r"^[ \t]*-[ \t]+\*\*--staged 应审口径\*\*[^\n]*$", seg, re.MULTILINE)
        if not m2:
            continue
        line = m2.group(0).strip()
        body_text = re.sub(r"^-\s+\*\*--staged 应审口径\*\*[^：\n]*：\s*", "", line, count=1).strip()
        if body_text:
            return body_text
    return _STAGED_SCOPE_RULE_FALLBACK


def _conventions_pointers(root: Path, scope_candidates: list[str] | None,
                          task_paths: list[str] | None) -> tuple[list[dict], str]:
    """件 2：按范围文件列出命中的 `.atlas/spec/conventions/*.md` 指针（至多 3 份）。

    返回 `(specs, state)`；`state ∈ hit | miss | unavailable`（候选不可得与未命中小分开写）。
    选法复用 `_support.workflow_context`（glob 与具体度排序不另写引擎）；排除派生件 `testid.md`。
    """
    if not scope_candidates:
        return [], "unavailable"
    files = list(scope_candidates)
    globs = [str(p).strip() for p in (task_paths or []) if str(p).strip()]
    if globs:
        cls = _classify_staged(files, globs)
        if cls["kind"] != "unavailable":
            files = list(cls.get("inside") or [])
    if not files:
        return [], "miss"
    from _support.workflow_context import (  # 单源：glob 与排序引擎不另写
        _is_conventions, _is_wildcard_only, _specificity, hit_path, load_specs,
    )
    hits = [s for s in load_specs(root)
            if _is_conventions(s) and not s["rel"].endswith("/testid.md")
            and not _is_wildcard_only(s)
            and any(hit_path(p, g) for p in files for g in s["paths"])]
    hits.sort(key=lambda s: (-_specificity(s, files), s["rel"]))
    if not hits:
        return [], "miss"
    return hits[:3], "hit"


def _convention_section_lines(root: Path, specs: list[dict], state: str) -> list[str]:
    """派工单 / 自动 background 共用的「本仓约定（对照审查）」节（件 2）。"""
    lines = ["## 本仓约定（对照审查）"]
    if state == "unavailable":
        lines += ["- 候选不可得，未列约定（拿不到待审文件集）。", ""]
        return lines
    if state == "miss":
        lines += ["- 本仓约定：未命中（待审文件路径未匹配任何 `.atlas/spec/conventions/*.md` 的 `paths:`）。", ""]
        return lines
    lines.append(f"- 命中 {len(specs)} 份（指针；义务两条单源见 `.atlas/shared/independent-review.md` §10.1）：")
    for s in specs:
        ps = "、".join(f"`{g}`" for g in s["paths"])
        lines.append(f"  - `{s['rel']}`（`paths:` {ps}）")
    lines.append("- 审查义务（自 §10.1 抽取）：")
    for rule in _load_convention_rules_text(root):
        lines.append(f"  - {rule}")
    lines.append("")
    return lines


def _domain_review_guidance_pointers(root: Path) -> list[str]:
    """§10.5 按域审查指引（REVIEW 模板）：资产根 `reviews/` 下 `REVIEW-*.md` 的指针（按文件名排序）。

    `<域>` 只作命名约定，不做路径匹配——文件少，全部列出；只给路径，不复制正文。
    """
    reviews_prefix, _ = review_artifact_prefixes(root)
    base = root / reviews_prefix
    if not base.is_dir():
        return []
    return [f"{reviews_prefix}{p.name}" for p in sorted(base.glob("REVIEW-*.md")) if p.is_file()]


def _domain_guidance_section_lines(root: Path) -> list[str]:
    """自动 background 的「按域审查指引」节（§10.5；缺文件 = 合法降级，显式写「无」）。"""
    pointers = _domain_review_guidance_pointers(root)
    lines = ["## 按域审查指引（§10.5，可选）"]
    if pointers:
        lines.append("- 本仓提供了按域审查指引（业主写「这个域什么算失败」的短指引；**按指针读**，本文不复制正文）：")
        lines.extend(f"  - `{p}`" for p in pointers)
    else:
        lines.append("- 无（缺文件 = 合法降级：按 §10.4 三问审即可）。")
    lines.append("")
    return lines


def _resolve_req_root_for_background(root: Path, active_task: dict | None,
                                     req_arg: str | None) -> Path | None:
    """解析真实需求落点目录（优先 task.json.requirement_root，兼容显式 --requirement）。"""
    raw = None
    if isinstance(active_task, dict):
        rr = active_task.get("requirement_root")
        if isinstance(rr, str) and rr.strip():
            raw = rr.strip()
    if raw is None and isinstance(req_arg, str) and req_arg.strip():
        cand = req_arg.strip()
        p = Path(cand)
        if p.name == "requirement.md":
            raw = str(p.parent)
        elif p.name != "prd.md":
            raw = cand
    if not raw:
        return None
    try:
        return resolve_requirement_root(root, raw)
    except (LayoutError, OSError):
        return None


def _req_source_pointers(root: Path, req_root: Path) -> list[str]:
    """返回需求落点内并排对照指针（确认稿 + 原始来源材料）。"""
    def rel(p: Path) -> str:
        try:
            return p.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return str(p)

    lines: list[str] = []
    req_doc = req_root / "requirement.md"
    if req_doc.is_file():
        lines.append(f"- 确认稿：`{rel(req_doc)}`")
    items_md = req_root / "items.md"
    if items_md.is_file():
        lines.append(f"- 原始需求条目：`{rel(items_md)}`")
    work_dir = req_root / "work"
    if work_dir.is_dir():
        lines.append(f"- 原始来源材料：`{rel(work_dir)}/`")
    for flat in ("变更请求.md", "缺陷报告.md"):
        fp = req_root / flat
        if fp.is_file():
            lines.append(f"- 原始报告：`{rel(fp)}`")
    return lines


_ASSUMPTION_HEADING_RE = re.compile(r"^##\s+.*(确认来源|实现方(补充)?假设).*$")


def _requirement_provenance_lines(req_doc: Path) -> list[str]:
    """抽取确认稿「确认来源与实现方假设」节原文（按需节；无该节或为空 ⇒ []）。"""
    try:
        text = req_doc.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return []
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines)
                  if _ASSUMPTION_HEADING_RE.match(ln.strip())), None)
    if start is None:
        return []
    body: list[str] = []
    for ln in lines[start + 1:]:
        if ln.startswith("## "):
            break
        body.append(ln.rstrip())
    while body and not body[-1].strip():
        body.pop()
    return body if any(b.strip() for b in body) else []


def _range_changed_files(root: Path, ref_from: str, ref_to: str) -> list[str] | None:
    """范围模式下的变更文件清单（供 _classify_staged 算范围外提示）。"""
    try:
        out = _git_bytes(root, "diff", "--name-only", ref_from, ref_to)
    except CandidateError:
        return None
    return sorted({ln.strip().replace("\\", "/")
                   for ln in out.decode("utf-8", "replace").splitlines() if ln.strip()})


def _scope_check_lines(candidates: list[str] | None, task_paths: list[str] | None,
                       *, staged: bool = False) -> list[str]:
    """复用 workflow_progress._classify_staged 生成客观范围边界提示（只提示，不盲目 FAIL）。"""
    globs = [str(p).strip() for p in (task_paths or []) if str(p).strip()]
    if not globs:
        return [
            "- 本卡未声明 `paths`，无法机判范围边界，须重点核对三问与原始需求来源。",
        ]
    cls = _classify_staged(candidates, globs)
    if cls["kind"] == "unavailable":
        return ["- 无法读取变更文件集，未能机判 `paths` 边界。"]
    if cls["kind"] == "empty":
        return ["- 待审变更文件集为空。"]
    outside = cls["outside"]
    paths_txt = ", ".join(f"`{g}`" for g in globs)
    if staged:
        if not outside:
            return [f"- 待审 {len(cls['inside'])} 个暂存候选文件全部落在任务卡 `paths`（{paths_txt}）内（同属本次 --staged 实审范围）。"]
        return [
            f"- 本卡 paths（{paths_txt}）外的暂存候选文件共 {len(outside)} 个"
            "（多卡统一暂存时可能含其它在途卡改动，同属本次 --staged 实审范围）：",
            *[f"  - `{p}`" for p in outside],
            "- 归属核对：上述 paths 外文件仍须按「审查范围」节口径纳入实审（round ≥ 2 见上文必审/继承划分）；"
            "paths 外提示仅用于审查焦点三问与 checks[] 核对本卡改动是否越界，不是免审清单。",
        ]
    if not outside:
        return [f"- 待审 {len(cls['inside'])} 个文件全部落在任务卡 `paths`（{paths_txt}）内。"]
    return [
        f"- **疑似超出任务卡 `paths`（{paths_txt}）的文件共 {len(outside)} 个**"
        "（多卡统一暂存时可能含其他在途卡改动，请逐一核实归属与是否需求外变更）：",
        *[f"  - `{p}`" for p in outside],
    ]


def scope_section_lines(root: Path, args: argparse.Namespace, mode: str,
                        scope_candidates: list[str] | None) -> list[str]:
    """派工单「审查范围」节：`--staged` 按 round 分口径；区间审查保持原两行。"""
    lines = ["## 审查范围", f"- 模式：{mode}",
             "- 应审文件：在产物 `manifest.coverage.selected[]` 中逐项列出本次实审范围"
             "（缺该项 ⇒ 应审 N 不可得，转换器拒绝产出）"]
    if not getattr(args, "staged", False):
        lines.append("")
        return lines
    lines.append(f"- 应审口径：{_load_staged_scope_rule_text(root)}")
    round_no = int(getattr(args, "round", 1) or 1)
    if round_no < 2:
        if scope_candidates is None:
            lines.append("- 本次暂存候选文件：候选不可得")
        elif not scope_candidates:
            lines.append("- 本次暂存候选文件（共 0 个，须全部同时列入 coverage.selected[] 与 coverage.completed[]）：")
            lines.append("  - （本次暂存候选为空）")
        else:
            lines.append(f"- 本次暂存候选文件（共 {len(scope_candidates)} 个，"
                         "须全部同时列入 coverage.selected[] 与 coverage.completed[]）：")
            lines.extend(f"  - `{p}`" for p in scope_candidates)
    else:
        lines.append("- 本轮实审清单：以上文「增量复审覆盖」节的「本轮必审」清单为准，"
                     "把其中每个文件同时列入 coverage.selected[] 与 coverage.completed[]；"
                     "自动继承条目不要写入 selected[] 或 completed[]，"
                     "由 atlas review 自动并入 scope-manifest 完成全暂存封口。")
    lines.append("")
    return lines


def build_background(root: Path, outdir: Path, unit: str, args: argparse.Namespace,
                     inputs_dir: Path | None, *,
                     active_task: dict | None = None,
                     scope_candidates: list[str] | None = None,
                     task_paths: list[str] | None = None) -> Path:
    """背景文件：显式 --background 原样收编；否则生成**指针化** Markdown（单源内联三问 + 范围与原始口径对照）。"""
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / "background.md"
    if args.background:
        src = Path(args.background)
        if not src.is_absolute():
            src = root / src
        if not src.is_file():
            raise SystemExit(die(f"--background 文件不存在：{src}"))
        text = src.read_text(encoding="utf-8")
        if not text.strip():
            raise SystemExit(die(f"--background 文件为空：{src}"))
        target.write_text(text, encoding="utf-8")
        return target
    default_prd, default_cases, _index = _asset_root(root)
    prd = args.prd or default_prd
    cases = args.cases or default_cases
    requirement = args.requirement or f".atlas/tasks/{unit}/prd.md"
    lines = [f"# 实现代码独立审查 — {unit}", "",
             "> 由 `atlas review` 组装（指针化，不复制正文；三问自 `.atlas/shared/independent-review.md` §10.4 动态抽取内联）。", "",
             "## 范围边界（机器核对）",
             *_scope_check_lines(scope_candidates, task_paths,
                                 staged=bool(getattr(args, "staged", False))),
             *([f"- 应审口径：{_load_staged_scope_rule_text(root)}"]
               if getattr(args, "staged", False) else []),
             "",
             "## 需求卡", f"- `{requirement}`"
             + ("" if (root / requirement).is_file() else "（未找到，按当前代码事实调查）"),
             ""]
    req_root = _resolve_req_root_for_background(root, active_task, args.requirement)
    if req_root is not None:
        src_lines = _req_source_pointers(root, req_root)
        if src_lines:
            provenance = _requirement_provenance_lines(req_root / "requirement.md")
            lines += [
                "## 需求落点与原始口径对照",
                *src_lines,
                *(["", "### 确认稿：确认来源与实现方假设（原文摘录）", *provenance]
                  if provenance else []),
                "- 核对要求：若确认稿相对原始口径多出接口参数、返回包装或共享层改动且无需求方依据，按需求外改动写入 `checks[]`（至少 `Major`）；确认稿「实现方补充假设」为「待确认」却已进入实现且无需求方确认证据 ⇒ 同判。",
                "",
            ]
    lines += ["## 受影响域 AC", f"- `{prd if prd.endswith('/') else prd + '/'}`", "",
              "## 相关用例断言", f"- `{cases if cases.endswith('/') else cases + '/'}`", ""]
    if inputs_dir is not None:
        lines += ["## 审查输入清单", f"- `{inputs_dir}/MANIFEST.json`", ""]
    lines += ["## 审查焦点三问",
              *_load_focus_questions_text(root),
              "（全文判据见 `.atlas/shared/independent-review.md` §10.4）", ""]
    lines += _domain_guidance_section_lines(root)
    conv_specs, conv_state = _conventions_pointers(root, scope_candidates, task_paths)
    lines += _convention_section_lines(root, conv_specs, conv_state)
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def run_inputs(root: Path, outdir: Path, enabled: bool) -> Path | None:
    if not enabled:
        return None
    inputs = outdir / "inputs"
    pr = _run([sys.executable, HERE / "make_review_inputs.py", "--root", root,
               "--out", str(inputs)], root, capture=True)
    _show(pr, capture=True)
    if pr.returncode != 0:
        print("WARN: make_review_inputs 失败（继续审查；background 不含 MANIFEST 指针）",
              file=sys.stderr)
        return None
    return inputs


def _coverage_paths(cli_json: Path, key: str = "completed") -> list[str]:
    try:
        data = json.loads(cli_json.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(die(f"读 {cli_json} 失败：{exc}"))
    if not isinstance(data, dict):
        raise SystemExit(die(f"审查产物必须是 JSON 对象：{cli_json}"))
    manifest = data.get("manifest")
    if manifest is not None and not isinstance(manifest, dict):
        raise SystemExit(die(f"manifest 必须是对象：{cli_json}"))
    coverage = (manifest or {}).get("coverage")
    if coverage is not None and not isinstance(coverage, dict):
        raise SystemExit(die(f"manifest.coverage 必须是对象：{cli_json}"))
    completed = coverage.get(key) if isinstance(coverage, dict) else None
    if completed is not None and not isinstance(completed, list):
        raise SystemExit(die(f"manifest.coverage.{key} 必须是列表：{cli_json}"))
    paths: list[str] = []
    for item in completed or []:
        p = item.get("path") if isinstance(item, dict) else item
        if isinstance(p, str) and p.strip():
            paths.append(p.strip().replace("\\", "/"))
    return sorted(set(paths))


def write_review_request(unit: str, args: argparse.Namespace, background: Path,
                         inputs_dir: Path | None, cli_json: Path, agent_dir: Path,
                         root: Path, trees: list[dict] | None = None, *,
                         scope_candidates: list[str] | None = None,
                         task_paths: list[str] | None = None,
                         active_task: dict | None = None,
                         incremental_plan: dict | None = None) -> Path:
    """会话执行器派工包：给 fresh-context 子代理的指针清单 + 产出骨架（单源内联三问与越界清单）。"""
    mode = "暂存区（HEAD..INDEX）" if args.staged else f"{args.ref_from}..{args.ref_to}"
    reviews_prefix, _ = review_artifact_prefixes(root)
    manifest_ptr = (f"- 输入清单：`{inputs_dir / 'MANIFEST.json'}`（按清单读当前文件，不拷贝）"
                    if inputs_dir is not None else "- 输入清单：未生成（缺资产，按当前代码事实调查）")
    skeleton = {
        "status": "completed",
        "executor": "session-subagent",
        "summary": {"files_reviewed": 0, "comments": 0},
        "focus_questions": {
            "impact_radius": "none|finding",
            "responsibility": "none|finding",
            "special_cases_legacy": "none|finding",
        },
        "comments": [{
            "severity": "critical|high|medium|low",
            "category": "bug|security|performance|maintainability|test|style|documentation",
            "path": "src/a.ts", "start_line": 1, "end_line": 2,
            "existing_code": "<finding 指向代码的逐字摘录，1-5 行>",
            "content": "<问题描述 + 证据链（file:line）>", "suggestion_code": "",
        }],
        "warnings": [],
        "manifest": {"coverage": {
            "selected": [{"path": "src/a.ts"}],
            "completed": [{"path": "src/a.ts"}],
            "failed": [], "waived": [], "reused": [],
        }},
    }
    conv_specs, conv_state = _conventions_pointers(root, scope_candidates, task_paths)
    conv_lines = _convention_section_lines(root, conv_specs, conv_state)
    incremental: list[str] = []
    if getattr(args, "round", 1) >= 2:
        head_ref = "INDEX" if args.staged else args.ref_to
        hash_source = "index" if args.staged else "worktree"
        plan_ = incremental_plan if incremental_plan is not None else _incremental_breakdown(
            root, agent_dir, unit, args.round,
            hash_source=hash_source, head_ref=head_ref, trees=trees,
            active_task=active_task)
        must = "、".join(f"`{p}`" for p in plan_["must_review"]) or "（无——暂存面全部可继承）"
        inh = "、".join(f"`{p}`（round {r}）"
                        for p, r in sorted(plan_["inheritable"].items())) or "（无）"
        focus = "、".join(f"`{p}`" for p in plan_["focus"]) or "（无 findings）"
        incremental = [
            "## 增量复审覆盖（round ≥ 2；issue #112）",
            f"- 上轮问题涉及文件（复审焦点，本单已点名，无需翻历史产物）：{focus}",
            f"- 本轮必审（暂存面较上轮新增或已变化（内容 / Git 文件模式）；**须全部列入 coverage.selected[]**）：{must}",
            f"- 自动继承（上轮已审且当前内容与 Git 文件模式均未变化；转换时自动并入本轮内容封口，无需重审）：{inh}",
            "",
        ]
    lines = [
        f"# 实现代码独立审查派工单 — {unit}", "",
        "> 由 `atlas review` 生成（`impl_review.executor: session`）。本文件是**指针**，不复制正文。", "",
        "## 独立性要求（硬）",
        "- 派一个 **fresh-context 子代理** 执行审查：**不得**继承实现/生成时的上下文。",
        "- 子代理只读下面的指针，不读整仓；**只写产物**，不得改业务代码、不得改暂存区。", "",
        "## 范围边界（机器核对）",
        *_scope_check_lines(scope_candidates, task_paths,
                            staged=bool(getattr(args, "staged", False))), "",
        "## 权威输入", f"- 背景：`{background}`", manifest_ptr,
        "- 审查焦点三问（全文见 `.atlas/shared/independent-review.md` §10.4）：",
        *[f"  {ln}" for ln in _load_focus_questions_text(root)],
        "- 越界与原始口径核对：若确认稿相对 `items.md`/原始报告多出接口参数、返回包装或共享层改动，且无需求方依据，须在 `focus_questions` 标 `finding` 并写入 `comments[]`（至少 `high`/`medium`）；确认稿「实现方补充假设」中「待确认」项已进入实现且无需求方确认证据 ⇒ 同判。", "",
        *conv_lines,
        "## 探索预算（硬）",
        "- 只读本单指针与实审集（你产物 `manifest.coverage.selected[]` 的 N 个文件）；"
        "工具调用上界 **≤ N + 8 + k 次**（N = 实审文件数；k = 「本仓约定」列入的份数（0–3），自行计数）。",
        f"- 禁入 `{reviews_prefix}`（含 findings/）与 `.atlas/tasks/` 的历史轮产物；"
        "round ≥ 2 的复审只审「增量复审覆盖」点名的上轮问题文件、其直接引用、"
        "以及「本轮必审」清单；上轮已审且未变化的暂存文件自动继承封口，不占本轮实审。",
        "- 逃生门：发现流程异常（脏工作区 / 轮次产物矛盾）允许扩面，"
        "但必须在 cli.json `warnings` 登记扩面理由。",
        "",
        *incremental,
        *scope_section_lines(root, args, mode, scope_candidates),
        "## 产物", f"- 写到：`{cli_json}`",
        "- 每条 finding 宜带 `existing_code`：finding 指向代码的**逐字摘录**"
        "（1-5 行，从 diff 或相关文件原样复制，禁止改写/重排/缩进调整）。",
        "- 审查顺序：先审变更核心（heart），再审其后果（consequences），"
        "最后审胶水（glue：配置/注册/样板）。",
        "- 形态（CLI 同构 JSON，供 `cli_review_convert.py` 转换）：", "",
        "```json", json.dumps(skeleton, ensure_ascii=False, indent=2), "```", "",
        "## 完成后",
        "- 复跑 `atlas workflow verify --unit <ID>`（或 `atlas review --unit <ID> --staged`）："
        "读取本轮 `cli.json`，继续 scope manifest → 转换 → 校验 → 闭环。",
        "- `finish` 仍只认 `review.json` 为 PASS；本派工包本身**不是通过**。", "",
    ]
    target = agent_dir / "review-request.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


class CandidateError(Exception):
    """候选指纹不可得（非 git 仓 / 坏 ref / git 失败）；调用方按 exit 2 处理。"""


def _git_bytes(root: Path, *argv: str) -> bytes:
    """git 原始字节输出（不做换行翻译：二进制内容与 CRLF 平台都要逐字节稳定）。"""
    try:
        pr = subprocess.run(["git", *argv], cwd=str(root), capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CandidateError(f"git {argv[0]} 无法执行：{exc}") from exc
    if pr.returncode != 0:
        why = (pr.stderr or b"").decode("utf-8", "replace").strip()
        raise CandidateError(why or f"git {' '.join(argv)} exit={pr.returncode}")
    return pr.stdout


def _candidate_digest(base: str, head: str, files: list[dict],
                      trees: list[dict] | None = None) -> str:
    """候选摘要 = (base, head, 树钉) 与路径序逐条规范化 JSON 的 sha256。"""
    lines = [f"{base}\0{head}"]
    if trees:
        lines.extend(json.dumps({"root": t.get("root"), "hash_source": t.get("hash_source"),
                                 "base": t.get("base"), "head": t.get("head")},
                                sort_keys=True, ensure_ascii=True) for t in trees)
    lines.extend(json.dumps(f, sort_keys=True, ensure_ascii=True)
                 for f in sorted(files, key=lambda f: f["path"]))
    return hashlib.sha256("\n".join(lines).encode("ascii")).hexdigest()


def _tree_artifact_prefixes(root: Path, tr: str) -> tuple[str, ...]:
    exempt = review_artifact_prefixes(root)
    if tr == ".":
        return exempt
    prefix = tr + "/"
    return tuple(p[len(prefix):] for p in exempt if p.startswith(prefix))


def staged_candidate(root: Path, trees: list[dict] | None = None, *,
                     active_task: dict | None = None) -> dict:
    """暂存候选：`git diff --cached --raw` 每条改动的旧/新 mode、旧/新 blob、状态与路径。

    传入 `active_task` 时共用 `declared_review_extras` 精确豁免集（RFC-20261231-01 子案 C / #170）。
    """
    extra_exempt: set[str] = set()
    if active_task is not None:
        from _support.workflow_finish import declared_review_extras
        extra_exempt = {p.replace("\\", "/") for p in declared_review_extras(root, active_task)}
    if not trees or len(trees) <= 1:
        raw = _git_bytes(root, "diff", "--cached", "--raw", "--no-abbrev", "--no-renames", "-z")
        records = [item for item in raw.split(b"\0") if item]
        exempt = review_artifact_prefixes(root)
        files: list[dict] = []
        for i in range(0, len(records) - 1, 2):
            meta, path = records[i], records[i + 1]
            fields = meta[1:].decode("ascii", "replace").split(" ")
            if len(fields) != 5:
                raise CandidateError(f"git diff --raw 记录形态不可识别：{meta[:60]!r}")
            rel = path.decode("utf-8", "replace").replace("\\", "/")
            if rel.startswith(exempt) or rel in extra_exempt:
                continue
            old_mode, new_mode, old_blob, new_blob, status = fields
            files.append({"path": rel, "status": status, "mode": new_mode,
                          "blob": new_blob, "base_blob": old_blob, "base_mode": old_mode})
        return {"mode": "staged", "base": "HEAD", "head": "INDEX", "files": files,
                "sha256": _candidate_digest("HEAD", "INDEX", files)}
    excl = scope_core.tree_excluded_prefixes(trees)
    files: list[dict] = []
    for tree in trees:
        tr = str(tree.get("root") or ".")
        tree_root = scope_core.tree_abs(root, tr)
        raw = _git_bytes(tree_root, "diff", "--cached", "--raw", "--no-abbrev", "--no-renames", "-z")
        records = [item for item in raw.split(b"\0") if item]
        exempt = _tree_artifact_prefixes(root, tr)
        nested = excl.get(tr, [])
        for i in range(0, len(records) - 1, 2):
            meta, path = records[i], records[i + 1]
            fields = meta[1:].decode("ascii", "replace").split(" ")
            if len(fields) != 5:
                raise CandidateError(f"git diff --raw 记录形态不可识别：{meta[:60]!r}")
            rel = path.decode("utf-8", "replace").replace("\\", "/")
            old_mode, new_mode, old_blob, new_blob, status = fields
            if old_mode == "160000" or new_mode == "160000":
                continue
            if any(rel == p.rstrip("/") or rel.startswith(p) for p in nested):
                continue
            if rel.startswith(exempt):
                continue
            full_rel = f"{tr}/{rel}" if tr != "." else rel
            if full_rel in extra_exempt:
                continue
            files.append({"path": full_rel, "tree": tr,
                          "status": status, "mode": new_mode, "blob": new_blob,
                          "base_blob": old_blob, "base_mode": old_mode})
    files.sort(key=lambda f: f["path"])
    return {"mode": "staged", "base": "HEAD", "head": "INDEX", "trees": trees,
            "files": files, "sha256": _candidate_digest("HEAD", "INDEX", files, trees)}


def range_candidate(root: Path, ref_from: str, ref_to: str,
                    trees: list[dict] | None = None) -> dict:
    """范围候选 = `from..to` 解析后的提交对 + 范围内各文件的工作树内容摘要与 Git 文件模式。

    `mode` 保持内容读取模式（`hash_mode`），`git_mode` / `base_git_mode` 取自
    `git diff --raw --no-abbrev --no-renames -z`，不从工作树权限位推断。
    """
    if not trees or len(trees) <= 1:
        def _commit(ref: str) -> str:
            try:
                return _git_bytes(root, "rev-parse", "--verify",
                                  f"{ref}^{{commit}}").decode("ascii").strip()
            except CandidateError as exc:
                raise CandidateError(f"审查范围 {ref} 无法解析为提交：{exc}") from exc
        base, head = _commit(ref_from), _commit(ref_to)
        raw = _git_bytes(root, "diff", "--raw", "--no-abbrev", "--no-renames", "-z", base, head)
        records = [item for item in raw.split(b"\0") if item]
        exempt = review_artifact_prefixes(root)
        diff_modes: dict[str, tuple[str, str]] = {}
        for i in range(0, len(records) - 1, 2):
            meta, path = records[i], records[i + 1]
            fields = meta[1:].decode("ascii", "replace").split(" ")
            if len(fields) != 5:
                raise CandidateError(f"git diff --raw 记录形态不可识别：{meta[:60]!r}")
            old_mode, new_mode = fields[0], fields[1]
            rel = path.decode("utf-8", "replace").replace("\\", "/")
            if rel.startswith(exempt):
                continue
            diff_modes[rel] = (old_mode, new_mode)
        entries, _skipped = change_set.digest(
            root, sorted(diff_modes),
            status_map={path: xy for xy, path in change_set.status_entries(root)})
        files = []
        for f in entries:
            item = {"path": f["path"], "blob": f.get("sha256"), "mode": f.get("hash_mode")}
            if f["path"] in diff_modes:
                old_mode, new_mode = diff_modes[f["path"]]
                item["git_mode"] = new_mode
                item["base_git_mode"] = old_mode
            files.append(item)
        return {"mode": "range", "base": base, "head": head, "files": files,
                "sha256": _candidate_digest(base, head, files)}
    excl = scope_core.tree_excluded_prefixes(trees)
    files: list[dict] = []
    for tree in trees:
        tr = str(tree.get("root") or ".")
        tree_root = scope_core.tree_abs(root, tr)
        base, head = str(tree.get("base") or ""), str(tree.get("head") or "")
        if not base or not head:
            continue
        raw = _git_bytes(tree_root, "diff", "--raw", "--no-abbrev", "--no-renames", "-z", base, head)
        records = [item for item in raw.split(b"\0") if item]
        diff_modes: dict[str, tuple[str, str]] = {}
        nested = excl.get(tr, [])
        exempt = _tree_artifact_prefixes(root, tr)
        for i in range(0, len(records) - 1, 2):
            meta, raw_path = records[i], records[i + 1]
            fields = meta[1:].decode("ascii", "replace").split(" ")
            if len(fields) != 5:
                continue
            old_mode, new_mode = fields[0], fields[1]
            rel = raw_path.decode("utf-8", "replace").replace("\\", "/")
            if old_mode == "160000" or new_mode == "160000":
                continue
            if any(rel == p.rstrip("/") or rel.startswith(p) for p in nested):
                continue
            if rel.startswith(exempt):
                continue
            diff_modes[rel] = (old_mode, new_mode)
        entries, _skipped = change_set.digest(
            tree_root, sorted(diff_modes),
            status_map={path: xy for xy, path in change_set.status_entries(tree_root)})
        for f in entries:
            item = {"path": f"{tr}/{f['path']}" if tr != "." else f["path"],
                    "tree": tr, "blob": f.get("sha256"), "mode": f.get("hash_mode")}
            if f["path"] in diff_modes:
                old_mode, new_mode = diff_modes[f["path"]]
                item["git_mode"] = new_mode
                item["base_git_mode"] = old_mode
            files.append(item)
    files.sort(key=lambda f: f["path"])
    top = trees[0] if trees else {}
    return {"mode": "range", "base": str(top.get("base") or ""),
            "head": str(top.get("head") or ""), "trees": trees,
            "files": files,
            "sha256": _candidate_digest(str(top.get("base") or ""),
                                        str(top.get("head") or ""), files, trees)}


def candidate_fingerprint(root: Path, args: argparse.Namespace,
                          trees: list[dict] | None = None, *,
                          active_task: dict | None = None) -> dict:
    """本次审查的候选身份：`--staged` 取暂存区，否则取 `--from..--to` 提交对与工作树摘要。"""
    if args.staged:
        return staged_candidate(root, trees, active_task=active_task)
    return range_candidate(root, args.ref_from, args.ref_to, trees)


def write_dispatch(outdir: Path, unit: str, round_no: int, candidate: dict, *,
                   required_files: list[str] | None = None,
                   required_kind: str | None = None) -> Path:
    """落派工登记：子代理产物只对这一组 (unit, round, 候选) 有效。"""
    target = outdir / DISPATCH_FILE
    payload = {
        "schema_version": 1, "unit": unit, "round": round_no,
        "dispatched_at": scope_core.now_iso(), "packet": "review-request.md",
        "candidate": candidate}
    if required_files is not None:
        payload["required_files"] = sorted(
            p.replace("\\", "/") for p in required_files if isinstance(p, str) and p.strip())
    if required_kind is not None:
        payload["required_kind"] = required_kind
    scope_core.atomic_write_json(target, payload)
    return target


def load_dispatch(outdir: Path) -> dict | None:
    """读派工登记；缺失 / 不可解析 / 形状不合 ⇒ None（调用方按「未绑定」处理）。"""
    try:
        data = json.loads((outdir / DISPATCH_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    candidate = data.get("candidate") if isinstance(data, dict) else None
    if (not isinstance(candidate, dict) or not isinstance(candidate.get("sha256"), str)
            or not isinstance(data.get("unit"), str) or type(data.get("round")) is not int):
        return None
    if "required_files" in data:
        req = data["required_files"]
        if not isinstance(req, list) or any(not isinstance(p, str) or not p.strip() for p in req):
            return None
        data["required_files"] = sorted(p.strip().replace("\\", "/") for p in req)
    return data


def _candidate_drift(bound: dict, current: dict) -> str:
    """候选不同的人读原因（逐路径点名，每类最多 5 个）。"""
    key = lambda f: tuple(sorted((k, v) for k, v in f.items() if k != "path"))  # noqa: E731
    before = {f["path"]: f for f in bound.get("files") or []}
    after = {f["path"]: f for f in current.get("files") or []}
    mode_keys = {"git_mode", "base_git_mode"} if bound.get("mode") == "range" else {"mode", "base_mode"}
    changed = {p for p in before.keys() & after.keys() if key(before[p]) != key(after[p])}
    mode_only = {
        p for p in changed
        if {k: v for k, v in before[p].items() if k not in mode_keys}
        == {k: v for k, v in after[p].items() if k not in mode_keys}
    }
    content_changed = changed - mode_only
    added, removed = after.keys() - before.keys(), before.keys() - after.keys()
    names = lambda paths: " ".join(sorted(paths)[:5]) + (f" 等 {len(paths)} 个" if len(paths) > 5 else "")  # noqa: E731
    span = lambda c: f"{str(c.get('base'))[:12]}..{str(c.get('head'))[:12]}"  # noqa: E731
    staged = bound.get("mode") == "staged"
    parts = []
    if (bound.get("base"), bound.get("head")) != (current.get("base"), current.get("head")):
        parts.append(f"审查范围已变（派工 {span(bound)}，本次 {span(current)}）")
    if content_changed:
        parts.append("内容已变：" + names(content_changed))
    if mode_only:
        parts.append("文件模式已变：" + names(mode_only))
    if added:
        parts.append(("新暂存：" if staged else "新增：") + names(added))
    if removed:
        parts.append(("已移出暂存区：" if staged else "已移除：") + names(removed))
    return "候选内容已变化（" + "；".join(parts or ["候选摘要不一致"]) + "）"


def binding_mismatch(binding: dict | None, unit: str, round_no: int,
                     current: dict) -> str | None:
    """派工登记 ⇔ 本次 (unit, round, 候选) 三对齐；返回不符原因，None = 可消费。"""
    if binding is None:
        return f"缺派工登记（{DISPATCH_FILE} 缺失或不可解析），无法证明它审的是哪一版内容"
    bound = binding["candidate"]
    parts: list[str] = []
    if binding["unit"] != unit:
        parts.append(f"任务不符（派工 {binding['unit']}）")
    if binding["round"] != round_no:
        parts.append(f"轮次不符（派工 round {binding['round']}）")
    if bound.get("mode") != current["mode"]:
        parts.append(f"模式不符（派工 {bound.get('mode')}）")
    elif bound["sha256"] != current["sha256"]:
        parts.append(_candidate_drift(bound, current))
    return "；".join(parts) or None


def archive_stale_cli(outdir: Path, unit: str, binding: dict | None) -> Path:
    """过期 cli.json 归档到 `cli.stale/`，文件名带它所属的轮次与候选（留档不丢、不再原地待消费）。"""
    if binding is not None:
        tag = f"r{binding['round']}-{binding['candidate']['sha256'][:12]}"
    else:
        tag = f"unbound-{datetime.now():%Y%m%d-%H%M%S-%f}"
    target = outdir / STALE_DIR / f"{unit}-{tag}.json"
    if target.exists():  # 同名已存在（旧产物被手工放回）⇒ 不覆盖
        target = target.with_name(f"{unit}-{tag}-{datetime.now():%Y%m%d%H%M%S%f}.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    (outdir / "cli.json").replace(target)
    return target


def _split_paths(value: str | None) -> list[str]:
    return sorted({p.strip().replace("\\", "/") for p in (value or "").split(",") if p.strip()})


def _staged_paths(root: Path, trees: list[dict] | None = None) -> list[str]:
    """`git diff --cached --name-only --no-renames` 获取暂存区路径；非 git 仓或失败返回空。

    `--no-renames`：改名折叠只给新路径，旧路径会从候选/兜底/继承面消失（与
    `staged_candidate` / `change_set.staged_files` 同口径：改名两侧都算改动）。
    """
    if trees and len(trees) > 1:
        return sorted(change_set.staged_files(root, trees))
    try:
        pr = subprocess.run(["git", "diff", "--cached", "--name-only", "-z", "--no-renames"],
                            cwd=str(root), capture_output=True, timeout=15)
        if pr.returncode == 0:
            return sorted({p.decode("utf-8", errors="surrogateescape").replace("\\", "/")
                           for p in pr.stdout.split(b"\0") if p})
    except (OSError, subprocess.SubprocessError):
        pass
    return []


def _prior_findings_focus(outdir: Path, unit: str, round_no: int) -> list[str]:
    """最新一轮 findings 的 checks/other 涉及文件（round ≥ 2 复审焦点点名）。

    探索预算禁读历史轮产物，上轮问题涉及哪些文件由派工单点名，子代理不需要
    （也不得）翻 findings 自行归因。坏文件 / 无更早轮 ⇒ 空清单（缺口仍由封口门兜底）。
    """
    findings = outdir / "findings"
    if round_no < 2 or not findings.is_dir():
        return []
    best: tuple[int, Path] | None = None
    for path in findings.glob(f"{unit}.r*.json"):
        m = re.fullmatch(rf"{re.escape(unit)}\.r(\d+)\.json", path.name)
        if not m or int(m.group(1)) >= round_no:
            continue
        if best is None or int(m.group(1)) > best[0]:
            best = (int(m.group(1)), path)
    if best is None:
        return []
    try:
        data = json.loads(best[1].read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    if not isinstance(data, dict):
        return []
    paths: set[str] = set()
    for group_key in ("checks", "other"):
        for item in data.get(group_key) or []:
            if isinstance(item, dict) and isinstance(item.get("target"), str):
                p = item["target"].split(":", 1)[0].strip().replace("\\", "/")
                if p and p != "?":
                    paths.add(p)
    return sorted(paths)


def _staged_candidates(root: Path, trees: list[dict] | None = None, *,
                       active_task: dict | None = None) -> list[str]:
    """增量继承 / 派工候选口径：暂存面剔除审查产物目录、根相对 `.atlas/tasks/` 与回推豁免产物。"""
    exempt = (*review_artifact_prefixes(root), TASK_CARD_PREFIX)
    extra_exempt: set[str] = set()
    if active_task is not None:
        from _support.workflow_finish import declared_review_extras
        extra_exempt = declared_review_extras(root, active_task)
    return [p for p in _staged_paths(root, trees)
            if not p.startswith(exempt) and p not in extra_exempt]


def _latest_prior_entries(outdir: Path, unit: str, round_no: int) -> dict[str, tuple[int, dict]]:
    """前轮各轮 review_scope 按路径取最新轮的 `(来源轮, 锚)`。"""
    latest: dict[str, tuple[int, dict]] = {}
    for prior_round, files in scope_core.prior_round_scopes(outdir, unit, round_no).items():
        for path, anchor in files.items():
            latest[path] = (prior_round, anchor)
    return latest


def _inherit_prior_scope(root: Path, outdir: Path, unit: str, round_no: int,
                         reviewed: list[str], *, hash_source: str,
                         head_ref: str | None,
                         trees: list[dict] | None = None,
                         staged: list[str] | None = None,
                         active_task: dict | None = None) -> dict[str, int]:
    """round ≥ 2 继承「前轮已审且当前未变化」的暂存条目（issue #112）。

    增量复审只审上轮问题文件 ⇒ 本轮 v4 封口若只记实审集，未变化的暂存文件会在
    verify 的全暂存区封口被当新增范围判 `scope_stale`。继承判据 = 路径当前仍暂存
    + 不在本轮实审集 + 当前条目与前轮记录同一身份（内容摘要 / 删除基线锚 / 树 /
    Git 文件模式，`review_policy.anchor_compatible`；同路径取最新轮）；返回
    `{path: 来源轮}`。已变化 / 未变化但未暂存 / 无前轮记录 / 前轮记录缺文件模式锚
    （旧版产出）⇒ 不继承，缺口 fail-closed 留给封口门点名。
    """
    if round_no < 2:
        return {}
    candidates = set(staged if staged is not None
                     else _staged_candidates(root, trees, active_task=active_task))
    if not candidates:
        return {}
    inherited: dict[str, int] = {}
    reviewed_set = set(reviewed)
    tree_specs = trees or [{"root": ".", "hash_source": hash_source,
                            "head": head_ref or "", "base": ""}]
    status_cache: dict[str, dict[str, str]] = {}
    for path, (prior_round, prior) in _latest_prior_entries(outdir, unit, round_no).items():
        if path in reviewed_set or path not in candidates:
            continue
        try:
            tr, tree_rel = scope_core.split_tree_path(path, tree_specs)
        except scope_core.ScopeError:
            continue
        node = next((t for t in tree_specs if t.get("root") == tr), tree_specs[0])
        if tr not in status_cache:
            status_cache[tr] = scope_core.git_status_map(scope_core.tree_abs(root, tr))
        try:
            current = scope_core.entry_for(
                scope_core.tree_abs(root, tr), tree_rel, status_cache[tr],
                hash_source=str(node.get("hash_source") or hash_source),
                head=node.get("head") or head_ref,
                base=node.get("base") or None, schema_version=2)
        except scope_core.ScopeError:
            continue
        current["path"] = path
        current["tree"] = tr
        if review_policy.anchor_compatible(current, prior):
            inherited[path] = prior_round
    return inherited


def _incremental_breakdown(root: Path, outdir: Path, unit: str, round_no: int, *,
                           hash_source: str, head_ref: str | None,
                           trees: list[dict] | None = None,
                           active_task: dict | None = None) -> dict:
    """round ≥ 2 派工时的增量覆盖清单（issue #112）：必审缺口 / 可继承 / 上轮焦点。

    必审 = 当前暂存面中「无前轮未变化记录」的路径（新增或轮间已变化）——这些
    是本轮 coverage.selected[] 的底线覆盖；可继承 = 前轮已审且内容未变化，转换时
    自动并入本轮内容封口。上轮焦点 = 最新前轮 findings 涉及文件（增量复审的
    探索预算参考，由派工单点名，子代理不读历史轮产物）。
    """
    breakdown = {"must_review": [], "inheritable": {}, "focus": []}
    if round_no < 2:
        return breakdown
    candidates = _staged_candidates(root, trees, active_task=active_task)
    inheritable = _inherit_prior_scope(root, outdir, unit, round_no, [],
                                       hash_source=hash_source, head_ref=head_ref,
                                       trees=trees, staged=candidates,
                                       active_task=active_task)
    breakdown["must_review"] = sorted(set(candidates) - set(inheritable))
    breakdown["inheritable"] = inheritable
    breakdown["focus"] = _prior_findings_focus(outdir, unit, round_no)
    return breakdown


def _write_worktree_staleness(root: Path, unit: str, outdir: Path,
                              trees: list[dict] | None = None) -> dict | None:
    """把审查时的工作树陈旧摘要写入 `review.json` 顶层（不参与内容锚 / receipt）。

    先算陈旧锚、再写 review.json；`seal_bug_anchor` 只改 `change_backflow`，不覆盖本字段。
    """
    review_file = outdir / "review.json"
    if not review_file.is_file():
        return None
    try:
        data = json.loads(review_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    payload = change_set.worktree_staleness(root, unit, trees=trees)
    data["worktree_staleness"] = payload
    atomic_write_bytes(review_file, json.dumps(data, ensure_ascii=False, indent=2,
                                               sort_keys=True).encode("utf-8") + b"\n")
    return payload


def seal_bug_anchor(root: Path, unit: str, outdir: Path,
                    trees: list[dict] | None = None) -> None:
    tasks_root = root / ".atlas" / "tasks"
    if not tasks_root.is_dir():
        return
    task = next((item for item in load_tasks(tasks_root, include_archived=True)
                 if item.get("id") == unit), None)
    if not task or not task.get("requirement_root"):
        return
    req_root = resolve_defect_root(root, str(task["requirement_root"]))
    record = read_record(req_root) if req_root is not None else None
    source = record.get("source") if isinstance(record, dict) else None
    source_trees = source.get("trees") if isinstance(source, dict) else None
    if (isinstance(source, dict) and source.get("mode") == "staged"
            and isinstance(source_trees, list) and len(source_trees) > 1
            and (not trees or len(trees) <= 1)):
        raise BackflowError(
            "多树变更/缺陷台账不得用单树审查封口；请传与 record.source.trees 一致的 --tree",
            cause="bug_backflow_stale")
    # 仅当记录本身是按多树生成的才按多树复算；单树记录保持旧 payload 字节不变。
    anchor_trees = trees if (trees and len(trees) > 1 and isinstance(source, dict)
                             and source_trees) else None
    checked = validate_backflow(root, task, trees=anchor_trees)
    for warning in checked.get("warnings") or []:
        print(f"WARN（缺陷意图）: {warning}", file=sys.stderr)
    if not checked["applicable"]:
        return
    if checked["findings"]:
        raise BackflowError("；".join(checked["findings"]), cause=checked["cause"])
    if req_root is None or record is None:
        raise BackflowError("变更/缺陷台账缺失", cause="bug_backflow_missing")
    review_file = outdir / "review.json"
    data = json.loads(review_file.read_text(encoding="utf-8"))
    data.pop("bug_backflow", None)
    data["change_backflow"] = review_anchor(root, req_root, record, trees=anchor_trees)
    atomic_write_bytes(review_file, json.dumps(data, ensure_ascii=False, indent=2,
                                               sort_keys=True).encode("utf-8") + b"\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--unit", required=True, help="需求 ID（执行层任务卡 id）")
    ap.add_argument("--staged", action="store_true", help="审暂存区改动（与 --from/--to 互斥）")
    ap.add_argument("--from", dest="ref_from", default=None, help="git 起 ref（preview 用）")
    ap.add_argument("--to", dest="ref_to", default=None, help="git 止 ref")
    add_rebind_argument(ap)
    ap.add_argument("--check-cmd", help="执行确定性检查命令（如 npm test 或 pytest），并入审查报告")
    ap.add_argument("--check-timeout", type=int, default=1800,
                    help="--check-cmd / --fix-cmd 的超时秒数（缺省 1800）；超时杀整个进程组")
    ap.add_argument("--auto-fix", action="store_true", help="尝试自动修复机械类问题并复验一轮")
    ap.add_argument("--fix-cmd", help="显式自动修复命令（例如 npm run lint -- --fix）")
    ap.add_argument("--expected-files", type=int, help="应审 N（缺省 = preview 的 Will review）")
    ap.add_argument("--scope", default="", help="报告的一句话范围描述")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--delta-only", action="store_true")
    ap.add_argument("--base-sha", help="delta 基线 HEAD")
    ap.add_argument("--head-sha", help="delta 止点 HEAD")
    ap.add_argument("--reviewed-files", help="逗号分隔实审集（无 coverage 时必填）")
    ap.add_argument("--resolves", help="跨轮关闭声明文件")
    ap.add_argument("--escalate-to", help="round ≥ 4 升级复议人/团队")
    ap.add_argument("--escalate-reason", help="round ≥ 4 升级复议理由")
    ap.add_argument("--escalate-approved-by", help="round ≥ 4 升级复议批准人（签字类字段，非空字符串）")
    ap.add_argument("--accept-scope-drift", help="用户确认接受内容漂移：当前 scope_sha256")
    ap.add_argument("--accept-by", help="确认人（--accept-scope-drift 时必填）")
    ap.add_argument("--accept-reason", help="确认理由（--accept-scope-drift 时必填）")
    ap.add_argument("--user-confirmed", action="store_true", help="确认内容漂移由用户显式作出")
    ap.add_argument("--cli", help="覆盖 stack-profile 的 impl_review.cli")
    ap.add_argument("--background", help="显式 background Markdown；缺省生成指针化文件")
    ap.add_argument("--requirement", help="需求卡路径（background 指针）")
    ap.add_argument("--prd", help="域级产品事实目录/文件（background 指针）")
    ap.add_argument("--cases", help="用例分片目录（background 指针）")
    ap.add_argument("--out", help="报告目录（默认 <assets_root>/reviews/<日期>-impl-review-<unit>）")
    ap.add_argument("--inputs", dest="inputs", action="store_true", default=True,
                    help="运行 make_review_inputs 生成指针清单（默认开）")
    ap.add_argument("--no-inputs", dest="inputs", action="store_false")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--_workflow-result", dest="workflow_result", type=Path,
                    help=argparse.SUPPRESS)
    ap.add_argument("--tree", action="append", default=None,
                    help="可重复：声明树根（相对清单根；缺省按 solution 声明或最近报告）")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not UNIT_RE.fullmatch(args.unit):
        return die(f"unit「{args.unit}」含文件名不安全字符")
    if args.staged:
        if args.ref_from or args.ref_to:
            return die("--staged 与 --from/--to 互斥")
    else:
        if not (args.ref_from and args.ref_to):
            return die("--from 与 --to 必填（或传 --staged）")
    if args.round < 1:
        return die("round 必须 ≥ 1")
    if not args.dry_run and (args.check_cmd or not args.staged):
        try:
            task_dir, archived = resolve_task_dir(root, args.unit)
            if not archived and (task_dir / "task.json").is_file():
                with WriteLock(root, holder="review-check", unit=args.unit):
                    task_dir, archived = resolve_task_dir(root, args.unit)
                    if archived or not (task_dir / "task.json").is_file():
                        return die(f"任务卡已离开活跃区：{args.unit}")
                    return _run_review(args, root, check_task_dir=task_dir)
        except (OSError, TaskPathError, WriteLockError) as exc:
            return die(f"无法开始任务审查检查：{exc}")
    return _run_review(args, root)


def _run_review(args: argparse.Namespace, root: Path, *, check_task_dir: Path | None = None) -> int:
    def typed_failure(cause: str, code: int) -> int:
        if args.workflow_result is not None:
            scope_core.atomic_write_json(args.workflow_result, {"cause": cause})
        return code

    def receipt_paths(key: str) -> list[str]:
        try:
            return _coverage_paths(cli_json, key)
        except SystemExit as exc:
            raise SystemExit(typed_failure("review_artifact_incomplete", exc.code)) from None

    task_file = (check_task_dir or (root / ".atlas" / "tasks" / args.unit)) / "task.json"
    active_task: dict | None = None
    if task_file.is_file():
        try:
            active_task = json.loads(task_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            return die(f"任务卡损坏或不可读：{task_file}（{exc}）", code=2)
        if not (isinstance(active_task, dict) and isinstance(active_task.get("id"), str)):
            return die(f"任务卡缺少合法字符串 id：{task_file}", code=2)
        if check_task_dir is not None and active_task["id"] != args.unit:
            return die(f"任务卡 id 与审查单元不一致：{task_file}")
        gate = requirement_card_gate(root, active_task, phase="verify")
        if not gate["ok"]:
            return die(gate["message"], code=2)
    impl = load_impl_review(root)
    try:
        executor, cli, why = resolve_executor(impl, args.cli)
    except SystemExit as exc:
        return typed_failure("review_executor_error", exc.code)
    if executor == "cli" and impl.get("llm") is None:
        print("WARN: impl_review.llm 未配置，CLI 模型由执行器默认", file=sys.stderr)
    if executor == "cli" and not (shutil.which(cli) or Path(cli).expanduser().is_file()):
        return typed_failure("review_executor_error",
                             die(f"impl_review.cli 不存在/不可执行：{cli}"))

    try:
        reviews_root = load_layout(root).reviews_dir
    except LayoutError as exc:
        return die(str(exc), code=2)
    outdir = Path(args.out) if args.out else (
        reviews_root / f"{datetime.now().date().isoformat()}-impl-review-{args.unit}")
    if not outdir.is_absolute():
        outdir = root / outdir
    # 树集合只来自显式 --tree / solution 声明 / 最近同 unit 报告的延续回退；不扫 .gitmodules。
    prior_scope = None
    candidate_reports = [outdir / "review.json"]
    if reviews_root.is_dir():
        candidate_reports.extend(sorted(
            (p / "review.json" for p in reviews_root.iterdir()
             if p.is_dir() and p.name.endswith(f"-impl-review-{args.unit}")),
            reverse=True))
    for report_path in candidate_reports:
        if report_path.is_file():
            try:
                prior_scope = json.loads(report_path.read_text(encoding="utf-8"))
                break
            except (OSError, ValueError):
                continue
    task_paths = [str(p) for p in ((active_task or {}).get("paths") or []) if str(p).strip()]
    pinned_trees: list[dict] = []

    def _pin_tree_set(*, allow_placeholder: bool = False) -> list[dict]:
        nonlocal pinned_trees
        try:
            tree_roots = scope_core.resolve_review_trees(
                root, args.tree, prior_scope=prior_scope, paths=task_paths)
            base_set = "HEAD" if args.staged else args.ref_from
            head_set = "INDEX" if args.staged else args.ref_to
            hash_source_set = "index" if args.staged else "worktree"
            pinned_trees = scope_core.pin_trees(
                root, tree_roots, base=base_set, head=head_set, hash_source=hash_source_set)
        except scope_core.ScopeError:
            if not allow_placeholder:
                raise
            roots = scope_core.resolve_review_trees(root, args.tree, prior_scope=prior_scope, paths=task_paths)
            pinned_trees = [{"root": r} for r in roots]
        if executor == "cli" and len(pinned_trees) > 1:
            raise scope_core.ScopeError(
                "executor=cli 不支持多树审查；改用 executor: session 或 --tree . 收窄到单树")
        return pinned_trees

    cli_json = outdir / "cli.json"
    scope_manifest = outdir / "scope-manifest.json"
    steps: list[dict] = []
    task_check = None
    check_rc = 0

    if check_task_dir is not None and not args.staged and not args.check_cmd:
        try:
            _pin_tree_set()
            if range_resume_blocked(root, check_task_dir, pinned_trees):
                return typed_failure(
                    "verify_command_failed",
                    die("当前范围有未通过或未完成的检查，请按原 --from/--to 带 --check-cmd 重跑",
                        code=1))
        except (OSError, ValueError, scope_core.ScopeError) as exc:
            return typed_failure("environment", die(f"无法核对范围检查：{exc}"))

    def confirm_task_check(*, final: bool = False) -> int | None:
        if task_check is None:
            return None
        try:
            if task_check.changed():
                return typed_failure("verify_command_failed",
                                     die("核验期间候选发生变化，请重跑显式检查", code=1))
            if final and not check_rc:
                rejected = task_check.record("passed")
                if rejected:
                    return typed_failure("verify_command_failed", die(rejected, code=1))
        except (OSError, ValueError, scope_core.ScopeError) as exc:
            return typed_failure("environment", die(f"无法保存显式检查结果：{exc}"))
        return None

    if args.rebind_check and (not args.check_cmd or (not args.dry_run and check_task_dir is None)):
        return die("--rebind-check 需要活跃任务和 --check-cmd")
    # 0) toolchain（确定性检查并轨，若指定 --check-cmd）
    if args.check_cmd:
        if args.dry_run:
            print("确定性工具链检查（dry-run 不跑）")
        else:
            if check_task_dir is not None:
                try:
                    _pin_tree_set()
                    if args.staged:
                        paths = change_set.scope_paths(root, args.unit, trees=pinned_trees)
                        if worktree_drift(root, paths, pinned_trees):
                            return die("工作树存在未暂存改动：请暂存后重跑显式检查")
                    task_check = ExplicitCheck(root, check_task_dir, args.unit,
                                               [tree["root"] for tree in pinned_trees],
                                               range_trees=None if args.staged else pinned_trees,
                                               command=args.check_cmd, rebind=args.rebind_check)
                except (OSError, ValueError, scope_core.ScopeError) as exc:
                    return typed_failure("environment", die(f"无法开始显式检查：{exc}"))
            step, check_rc = run_toolchain_check(root, args.check_cmd, args.check_timeout)
            steps.append(step)
            if check_rc:
                if task_check is not None:
                    task_check.record("failed")
                if args.auto_fix and args.fix_cmd:
                    info(f"toolchain: 尝试自动修复（命令摘要：{check_command_digest(args.fix_cmd)[:12]}）")
                    try:
                        proc_group.run_with_group_kill(
                            args.fix_cmd, shell=True, cwd=str(root),
                            timeout=args.check_timeout)
                    except subprocess.TimeoutExpired:
                        print(f"WARN: 自动修复超时（{args.check_timeout}s），进程组已清理",
                              file=sys.stderr)
                else:
                    print(f"WARN: 确定性检查失败（exit={check_rc}），继续执行审查以便汇总全部问题",
                          file=sys.stderr)
            refusal = confirm_task_check()
            if refusal is not None:
                return refusal
            if not check_rc and task_check is not None:
                conflict = task_check.binding_conflict()
                if conflict:
                    # 还欠其他命令，不新开审查轮。
                    task_check.reject()
                    return typed_failure("verify_command_failed", die(conflict, code=1))

    inputs_dir: Path | None = None
    if executor == "cli":
        # 1) preview（只读；dry-run 也跑，为了报 N）
        preview = preview_argv(cli, args.ref_from, args.ref_to, staged=args.staged)
        if args.dry_run:
            print("$ " + " ".join(preview))
        try:
            pr = _run(preview, root, capture=True)
        except (OSError, subprocess.SubprocessError) as exc:
            return typed_failure("review_executor_error", die(f"审查预览无法执行：{exc}"))
        _show(pr, capture=True)
        if pr.returncode != 0:
            return typed_failure("review_executor_error", pr.returncode)
        n = parse_preview_n(pr.stdout or "")
        if n is None:
            return typed_failure("review_executor_error",
                                 die("preview 输出缺 `Will review N`（缺权威输入，不猜）"))
        expected = args.expected_files if args.expected_files is not None else n
        try:
            if not pinned_trees:
                _pin_tree_set(allow_placeholder=args.dry_run)
        except scope_core.ScopeError as exc:
            return die(str(exc))
        steps.append({"name": "preview", "status": "ok", "detail": f"Will review {n}"})
        info(f"preview: Will review {n}（应审 N = {expected}）")

        # 2) background + inputs
        if args.dry_run:
            print(f"$ # background → {outdir / 'background.md'}（指针化；dry-run 不写）")
            if args.inputs:
                print(f"$ {sys.executable} {HERE / 'make_review_inputs.py'} --root {root} "
                      f"--out {outdir / 'inputs'}")
        else:
            inputs_dir = run_inputs(root, outdir, args.inputs)
            scope_candidates = (
                _staged_candidates(root, pinned_trees, active_task=active_task) if args.staged
                else _range_changed_files(root, args.ref_from, args.ref_to)
            )
            bg = build_background(root, outdir, args.unit, args, inputs_dir,
                                  active_task=active_task,
                                  scope_candidates=scope_candidates,
                                  task_paths=task_paths)
            steps.append({"name": "background", "status": "ok", "detail": str(bg)})
            if inputs_dir:
                steps.append({"name": "inputs", "status": "ok",
                              "detail": str(inputs_dir / "MANIFEST.json")})
            else:
                steps.append({"name": "inputs", "status": "WARN", "detail": "未生成（或缺资产）"})

        # 3) CLI review
        if args.dry_run:
            review = review_argv(cli, args.ref_from, args.ref_to, cli_json,
                                 outdir / "background.md", staged=args.staged)
            print("$ " + " ".join(review))
        else:
            try:
                with tempfile.TemporaryDirectory(prefix=".cli-", dir=outdir) as scratch:
                    fresh_receipt = Path(scratch) / cli_json.name
                    review = review_argv(cli, args.ref_from, args.ref_to, fresh_receipt,
                                         outdir / "background.md", staged=args.staged)
                    pr = _run(review, root, capture=True)
                    _show(pr, capture=True)
                    if pr.returncode == 0:
                        if not fresh_receipt.is_file() or fresh_receipt.is_symlink():
                            return typed_failure(
                                "review_executor_error",
                                die(f"CLI 未产出本轮 {cli_json}（缺权威输入）"))
                        fresh_receipt.replace(cli_json)
            except (OSError, subprocess.SubprocessError) as exc:
                return typed_failure("review_executor_error", die(f"审查无法执行：{exc}"))
            if pr.returncode != 0:
                steps.append({"name": "cli_review", "status": "FAIL",
                              "detail": f"exit={pr.returncode}"})
                if args.json:
                    print(json.dumps({"unit": args.unit, "out": str(outdir), "steps": steps},
                                     ensure_ascii=False, indent=1))
                return typed_failure("review_executor_error", pr.returncode)
            steps.append({"name": "cli_review", "status": "ok", "detail": str(cli_json)})
    else:
        # 会话执行器：本进程拉不起宿主子代理 ⇒ 产出派工包，等当前会话派 fresh-context
        # 子代理写 cli.json 后复跑（issue #68；契约 shared/independent-review.md §10.1）。
        if why:
            info(f"INFO: {why} ⇒ 会话执行器（派 fresh-context 子代理）")
        if args.dry_run:
            print(f"$ # 会话执行器：正式运行将生成 {outdir / 'review-request.md'}，"
                  f"等待会话子代理产出 {cli_json} 后复跑")
            return 0
        try:
            if not pinned_trees:
                _pin_tree_set()
            candidate = candidate_fingerprint(root, args, pinned_trees, active_task=active_task)
        except scope_core.ScopeError as exc:
            return die(f"候选指纹不可得，不派工：{exc}")
        except CandidateError as exc:
            return die(f"候选指纹不可得，不派工：{exc}")  # 落盘前判，不留半截派工产物
        inputs_dir = run_inputs(root, outdir, args.inputs)
        scope_candidates = (
            _staged_candidates(root, pinned_trees, active_task=active_task) if args.staged
            else _range_changed_files(root, args.ref_from, args.ref_to)
        )
        bg = build_background(root, outdir, args.unit, args, inputs_dir,
                              active_task=active_task,
                              scope_candidates=scope_candidates,
                              task_paths=task_paths)
        steps.append({"name": "background", "status": "ok", "detail": str(bg)})
        if inputs_dir:
            steps.append({"name": "inputs", "status": "ok",
                          "detail": str(inputs_dir / "MANIFEST.json")})
        else:
            steps.append({"name": "inputs", "status": "WARN", "detail": "未生成（或缺资产）"})
        superseded: dict | None = None
        if cli_json.is_file():
            # 产物只对派工时的 (unit, round, 候选) 有效（issue #105）：任一不符即不消费，
            # 否则旧结论会按当前内容重算清单，给未复审的新版本盖 PASS。
            binding = load_dispatch(outdir)
            stale = binding_mismatch(binding, args.unit, args.round, candidate)
            if stale is None:
                selected = receipt_paths("selected")
                if not selected and args.expected_files is None:
                    return typed_failure(
                        "review_artifact_incomplete",
                        die("会话审查缺 manifest.coverage.selected[]（应审 N 不可得）；"
                            "请按派工包补全或显式传 --expected-files"))
                req_files = binding.get("required_files") if isinstance(binding, dict) else None
                if args.staged and isinstance(req_files, list):
                    completed_paths = receipt_paths("completed")
                    if req_files:
                        missing = sorted(set(req_files) - set(completed_paths))
                        if missing:
                            return typed_failure(
                                "review_artifact_incomplete",
                                die(f"会话审查未覆盖派工要求的全部应审文件（缺失 {len(missing)} 个）："
                                    + "、".join(missing)
                                    + "；请在同一 round 原地补审并更新 cli.json 的 "
                                    "manifest.coverage.selected[]/completed[] 后复跑"
                                    "（不消耗 round、不归档 cli.json）"))
                    expected = (args.expected_files if args.expected_files is not None
                                else max(len(selected), len(req_files)))
                else:
                    if args.staged:
                        info("INFO: 旧派工登记缺 required_files 快照，仍由封口门 scope_stale 兜底")
                    expected = args.expected_files if args.expected_files is not None else len(selected)
                if not expected:
                    return typed_failure(
                        "review_artifact_incomplete",
                        die("会话审查缺 manifest.coverage.selected[]（应审 N 不可得）；"
                            "请按派工包补全或显式传 --expected-files"))
                steps.append({"name": "session_review", "status": "ok", "detail": str(cli_json)})
                info(f"session: 读取会话子代理产物 {cli_json}（应审 N = {expected}）")
            else:
                archived = archive_stale_cli(outdir, args.unit, binding)
                converted = outdir / "findings" / f"{args.unit}.r{args.round}.json"
                if converted.is_file():
                    return die(f"round {args.round} 已完成审查并转换（{converted} 已存在），"
                               f"同 (unit, round) 不得覆盖；本次与派工登记不符——{stale}；"
                               f"旧 cli.json 已归档 {archived}；请以 --round {args.round + 1} 重新派工审查")
                superseded = {"round": binding["round"] if binding else None,
                              "candidate": binding["candidate"]["sha256"][:12] if binding else None,
                              "archived": str(archived), "reason": stale}
                info(f"INFO: 不消费旧 {cli_json.name}——{stale}；已归档 {archived}，"
                     f"须按当前候选重新审查")
        if not cli_json.is_file():
            incremental_plan = None
            required_files = None
            required_kind = None
            if args.staged:
                if args.round >= 2:
                    incremental_plan = _incremental_breakdown(
                        root, outdir, args.unit, args.round,
                        hash_source="index", head_ref="INDEX", trees=pinned_trees,
                        active_task=active_task)
                    required_files = incremental_plan["must_review"]
                    required_kind = "incremental_must"
                else:
                    required_files = list(scope_candidates)
                    required_kind = "staged_all"
            packet = write_review_request(
                args.unit, args, bg, inputs_dir, cli_json, outdir, root, pinned_trees,
                scope_candidates=scope_candidates, task_paths=task_paths,
                active_task=active_task, incremental_plan=incremental_plan)
            write_dispatch(outdir, args.unit, args.round, candidate,
                           required_files=required_files, required_kind=required_kind)
            steps.append({"name": "session_review", "status": "PENDING", "detail": str(packet)})
            rerun = f"atlas review --unit {args.unit}"
            rerun += " --staged" if args.staged else f" --from {args.ref_from} --to {args.ref_to}"
            rerun += f" --round {args.round}" if args.round != 1 else ""
            if args.json:
                pending = {"unit": args.unit, "out": str(outdir), "steps": steps,
                           "status": "PENDING"}
                if superseded:
                    pending["superseded"] = superseded
                print(json.dumps(pending, ensure_ascii=False, indent=1))
            else:
                info(f"PENDING: 会话执行器待审（不是通过）—— 派工包 {packet}")
                info(f"  1) 派 fresh-context 子代理按派工包审查，写 {cli_json}")
                info(f"  2) 复跑 {rerun}（读取 cli.json 后继续转换/校验/收口）")
            refusal = confirm_task_check(final=True)
            return refusal if refusal is not None else typed_failure("no_review_report", 2)

    # 4) scope manifest（本轮实审集 + round ≥ 2 继承前轮已审未变化条目；不覆盖全工作区）
    reviewed = receipt_paths("completed") if cli_json.is_file() else []
    if not reviewed:
        reviewed = _split_paths(args.reviewed_files)
    if not reviewed and args.staged:
        reviewed = _staged_paths(root, pinned_trees)
    if not reviewed:
        if not args.dry_run:
            return typed_failure(
                "review_artifact_incomplete",
                die("v4 需要实审文件列表：CLI coverage.completed 为空且未给 --reviewed-files"))
        reviewed = ["<coverage.completed>"]
    if args.dry_run:
        hash_source = "index" if args.staged else "worktree"
        tree_args = " ".join(f"--tree {t['root']}" for t in pinned_trees)
        print(f"$ {sys.executable} {HERE / 'review_scope.py'} manifest --root {root} "
              f"{tree_args} --reviewed-files {','.join(reviewed)} --hash-source {hash_source} "
              f"--out {scope_manifest}")
    else:
        try:
            base_ref = "HEAD" if args.staged else args.ref_from
            head_ref = "INDEX" if args.staged else args.ref_to
            hash_source = "index" if args.staged else "worktree"
            inherited = _inherit_prior_scope(root, outdir, args.unit, args.round, reviewed,
                                              hash_source=hash_source, head_ref=head_ref,
                                              trees=pinned_trees, active_task=active_task)
            manifest = scope_core.build_manifest(
                root, sorted(set(reviewed) | set(inherited)),
                trees=pinned_trees, pin_refs=False, hash_source=hash_source,
                review_rounds=inherited, round_no=args.round)
            scope_core.atomic_write_json(scope_manifest, manifest)
            # 转换器落报告前把范围检查与本轮实际实审集绑定；中断时也拒用关联报告。
            if task_check is not None and not args.staged:
                task_check.record("failed" if check_rc else "pending",
                                  report=(outdir, manifest["scope_sha256"]))
        except scope_core.ScopePathError as exc:
            return typed_failure("review_artifact_incomplete", die(str(exc)))
        except scope_core.ScopeError as exc:
            return typed_failure("environment", die(str(exc)))
        except OSError as exc:
            return typed_failure("environment", die(f"范围产物写入失败：{exc}"))
        detail = f"{len(reviewed)} files / {len(pinned_trees)} trees / {manifest['scope_sha256'][:16]}…"
        if inherited:
            detail += f" +{len(inherited)} 继承（round<{args.round} 未变化）"
        steps.append({"name": "scope", "status": "ok", "detail": detail})

    # 5) converter
    scope = args.scope or f"impl-review {args.unit}"
    conv = [sys.executable, HERE / "cli_review_convert.py", "--root", root,
            "--input", cli_json, "--out", outdir, "--unit", args.unit,
            "--round", str(args.round), "--expected-files", str(expected),
            "--reviewed-files", ",".join(reviewed), "--scope-manifest", scope_manifest,
            "--scope", scope]
    if executor == "session":
        conv += ["--require-focus-questions"]
    if args.delta_only:
        conv += ["--delta-only"]
        if args.base_sha:
            conv += ["--base-sha", args.base_sha]
        if args.head_sha:
            conv += ["--head-sha", args.head_sha]
    if args.resolves:
        conv += ["--resolves", args.resolves]
    if args.escalate_to:
        conv += ["--escalate-to", args.escalate_to]
    if args.escalate_reason:
        conv += ["--escalate-reason", args.escalate_reason]
    if args.escalate_approved_by:
        conv += ["--escalate-approved-by", args.escalate_approved_by]
    if args.accept_scope_drift:
        conv += ["--accept-scope-drift", args.accept_scope_drift]
    if args.accept_by:
        conv += ["--accept-by", args.accept_by]
    if args.accept_reason:
        conv += ["--accept-reason", args.accept_reason]
    if args.user_confirmed:
        conv += ["--user-confirmed"]
    conversion_result = None
    if args.workflow_result is not None:
        conversion_result = args.workflow_result.with_name("conversion.json")
        conv += ["--_workflow-result", conversion_result]
    converted_status = None
    if args.dry_run:
        print("$ " + " ".join(str(x) for x in conv))
    else:
        pr = _run(conv, root, capture=True)
        _show(pr, capture=True)
        if pr.returncode == 2:
            return typed_failure("review_artifact_incomplete", pr.returncode)
        if pr.returncode not in (0, 1):
            return pr.returncode
        if conversion_result is not None:
            if not conversion_result.is_file():
                return typed_failure("environment", pr.returncode or 2)
            converted_status = json.loads(conversion_result.read_text(encoding="utf-8"))["status"]
        steps.append({"name": "convert", "status": "ok" if pr.returncode == 0 else "FAIL",
                      "detail": f"exit={pr.returncode}"})

    if not args.dry_run:
        try:
            stale = _write_worktree_staleness(root, args.unit, outdir, pinned_trees)
        except OSError as exc:
            return die(f"审查陈旧锚写入失败：{exc}")
        if stale is not None:
            steps.append({"name": "worktree_staleness", "status": "ok",
                          "detail": f"{stale['sha256'][:16]}…"})
        try:
            seal_bug_anchor(root, args.unit, outdir, pinned_trees)
            steps.append({"name": "change_backflow_anchor", "status": "ok", "detail": "独立锚已封口"})
        except BackflowError as exc:
            return typed_failure(exc.cause, die(str(exc), exit_code_for(exc.cause)))

    # 6) validator（只对本轮新产出报告带 --scope-manifest）
    val = [sys.executable, HERE / "validate_review_report.py", "--dir", outdir,
           "--scope-manifest", scope_manifest]
    if args.dry_run:
        print("$ " + " ".join(str(x) for x in val))
    else:
        pr = _run(val, root, capture=True)
        _show(pr, capture=True)
        if pr.returncode not in (0, 1):
            return pr.returncode
        steps.append({"name": "validate", "status": "ok" if pr.returncode == 0 else "FAIL",
                      "detail": f"exit={pr.returncode}"})
        if pr.returncode == 1 and args.workflow_result is not None:
            return typed_failure("review_artifact_incomplete", pr.returncode)

    # 7) closure（观察面；WARN 不置红）
    clo = [sys.executable, HERE / "review_closure.py", "--dir", outdir]
    if args.dry_run:
        print("$ " + " ".join(str(x) for x in clo))
    else:
        pr = _run(clo, root, capture=True)
        _show(pr, capture=True)
        if pr.returncode != 0:
            return pr.returncode
        steps.append({"name": "closure", "status": "ok", "detail": f"exit={pr.returncode}"})

    refusal = confirm_task_check(final=True)
    if refusal is not None:
        return refusal
    failed = any(s["status"] == "FAIL" for s in steps)
    if args.json:
        print(json.dumps({"unit": args.unit, "out": str(outdir), "steps": steps,
                          "status": "FAIL" if failed else "ok"},
                         ensure_ascii=False, indent=1))
    else:
        print(f"atlas review @ {outdir}   {'FAIL' if failed else 'ok'}   steps {len(steps)}")
    if converted_status == "FAIL":
        return typed_failure("blocking_critical", 1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
