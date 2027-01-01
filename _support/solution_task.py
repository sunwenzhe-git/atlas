#!/usr/bin/env python3
"""atlas solution task —— 父级 requirement → 成员执行层任务卡（Phase 1 增量）。

边界：
- 只在成员仓 `.atlas/tasks/` 创建/迁移任务卡 / `solution.md` 指针 / curated context；
- **不** start、**不** commit、**不**写代码/资产/PRD；
- 不创建父级 `.atlas`；父级 AC 正文仍在方案产品事实文件（`solution-facts.md`；旧仓 `solution-prd.md`）。

RFC-20261222-02：成员卡走 requirement 模式（`requirement_root` 指向成员 `跨仓子需求` 落点），
`acs` 取成员自己的 AC（父 AC-SOLUTION-* 不进成员卡）；旧跨仓卡由本模块 `action=migrate`
原地迁移（task.json merge 写、prd 仅 §1 局部替换 + 机器区/Confirmed AC 行定向同步）。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath

AC_RE = re.compile(r"AC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2,3}")
SLUG_BAD = re.compile(r"[/\\]|\.\.")
TASK_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,57}$")


class TaskError(ValueError):
    """输入 / 预检错误（CLI exit 2）。"""


def _assets_root(root: Path) -> str:
    config = Path(root) / "atlas.config.yaml"
    if config.is_file():
        for line in config.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("assets_root:"):
                v = s.split(":", 1)[1].strip().strip("'\"")
                if v:
                    return v
    return "product"


def _tasks_root(member: Path) -> Path:
    return member / ".atlas" / "tasks"


def _wf_plan():
    """按文件路径加载同仓 workflow_plan 内核（兼容源包态 / 装配态 / 独立加载）。"""
    import importlib.util

    key = "_atlas_solution_workflow_plan"
    mod = sys.modules.get(key)
    if mod is None:
        path = Path(__file__).with_name("workflow_plan.py")
        spec = importlib.util.spec_from_file_location(key, path)
        if spec is None or spec.loader is None:
            raise TaskError(f"无法加载任务卡内核：{path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return mod


def _write_task_card(task_dir: Path, card: dict, *, requirement_root_rel: str,
                     extra_meta: dict | None = None,
                     assignee: str | None = None,
                     member_root: Path | None = None) -> None:
    mod = _wf_plan()
    try:
        resolved = mod.resolve_requirement_root(member_root, requirement_root_rel) if member_root else None
        mod.write_task_card(
            task_dir, card,
            requirement_root_rel=requirement_root_rel,
            extra_meta=extra_meta,
            assignee=assignee,
            requirement_item_ids=mod.requirement_item_ids(resolved) if resolved else None,
        )
    except mod.PlanError as exc:
        raise TaskError(str(exc)) from exc


def _task_json(member: Path) -> list[tuple[Path, dict]]:
    root = _tasks_root(member)
    if not root.is_dir():
        return []
    out: list[tuple[Path, dict]] = []
    for path in sorted(root.rglob("task.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict):
            out.append((path.parent, data))
    return out


def _meta(data: dict) -> dict:
    meta = data.get("meta")
    return meta if isinstance(meta, dict) else {}


def find_task(member: Path, solution: str, requirement: str,
              member_name: str | None = None) -> tuple[Path, dict] | None:
    target = member_name or member.name
    for task_dir, data in _task_json(member):
        meta = _meta(data)
        if (meta.get("solution") == solution
                and meta.get("requirement") == requirement
                and meta.get("member") == target):
            return task_dir, data
    return None


def _slug_ok(slug: str) -> bool:
    if not isinstance(slug, str) or TASK_SLUG_RE.fullmatch(slug) is None:
        return False
    return not re.match(r"^\d{2}-\d{2}-", slug)


def _slug_collision(member: Path, slug: str) -> Path | None:
    tasks = _tasks_root(member)
    if not tasks.is_dir():
        return None
    for path in sorted(tasks.rglob(f"[0-9][0-9]-[0-9][0-9]-{slug}")):
        if path.is_dir():
            return path
    return None


def _context_update(path: Path, expected: str) -> bytes | None:
    old = path.read_bytes() if path.is_file() else b""
    return updated_context_bytes(old, expected)


def updated_context_bytes(old: bytes, expected: str) -> bytes | None:
    """仅替换本工具写入的旧指针，保留手写 JSONL 行及其换行符。"""
    reason = "跨仓任务父级指针"
    rows = []
    found = False
    for line in old.splitlines(keepends=True):
        try:
            item = json.loads(line)
        except ValueError:
            item = None
        if isinstance(item, dict):
            ref = item.get("file") or item.get("path")
            if isinstance(ref, str) and Path(ref) == Path(expected):
                found = True
            elif (item.get("reason") == reason and isinstance(ref, str)
                  and Path(ref).parts[:2] == (".atlas", "tasks")
                  and Path(ref).parts[-2:] == Path(expected).parts[-2:]):
                continue
        rows.append(line)
    content = b"".join(rows)
    if not found:
        if content and not content.endswith(b"\n"):
            content += b"\n"
        entry = {"file": expected, "reason": reason}
        content += (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8")
    return content if content != old else None


def _context_ok(member: Path, task_dir: Path) -> bool:
    pointer = task_dir / "solution.md"
    expected = pointer.relative_to(member).as_posix()
    return pointer.is_file() and all(
        _context_update(task_dir / f"{kind}.jsonl", expected) is None
        for kind in ("implement", "check"))


def context_updates(task_dir: Path, expected: str) -> dict[str, bytes]:
    updates = {}
    for name in ("implement.jsonl", "check.jsonl"):
        path = task_dir / name
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise TaskError(f"上下文不是普通文件，拒绝改写：{path}")
        update = _context_update(path, expected)
        if update is not None:
            updates[name] = update
    return updates


def ensure_context(member: Path, task_dir: Path) -> None:
    from _support.governance_io import atomic_write_bytes

    expected = (task_dir / "solution.md").relative_to(member).as_posix()
    for name, content in context_updates(task_dir, expected).items():
        atomic_write_bytes(task_dir / name, content)


def _layout_mod():
    """按文件路径加载布局内核（真实 CLI 的 sys.path 只有 scripts/，不能包导入）。"""
    import importlib.util

    key = "_atlas_solution_task_layout"
    mod = sys.modules.get(key)
    if mod is None:
        path = Path(__file__).with_name("layout.py")
        spec = importlib.util.spec_from_file_location(key, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"无法加载 {path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return mod


def _facts_paths(assets_root: Path):
    return _layout_mod().facts_paths(assets_root)


def _member_assets_root(member: Path) -> str:
    """成员自己的资产根（单源 = layout.load_layout；缺 config 默认 product）。"""
    lay_mod = _layout_mod()
    try:
        lay = lay_mod.load_layout(Path(member))
    except lay_mod.LayoutError as exc:
        raise TaskError(
            f"成员 {member.name or member} 布局配置非法：{exc}；"
            "先在成员仓运行 atlas init") from exc
    try:
        return lay.assets_root.resolve().relative_to(Path(member).resolve()).as_posix()
    except ValueError as exc:
        raise TaskError(f"成员 {member.name or member} 资产根越界：{exc}") from exc


def _onboarding_status(member: Path) -> str:
    """成员开户三态（与 solution.member_onboarding 同口径，布局走 load_layout）。"""
    lay_mod = _layout_mod()
    try:
        lay = lay_mod.load_layout(Path(member))
    except lay_mod.LayoutError:
        return "partial"
    assets_root_rel = None
    try:
        assets_root_rel = lay.assets_root.resolve().relative_to(Path(member).resolve()).as_posix()
    except ValueError:
        assets_root_rel = None
    has_assets = (
        (Path(member) / "atlas.config.yaml").exists()
        or (Path(member) / _member_assets_root(member) / "stack-profile.yaml").exists()
        or (Path(member) / ".atlas" / "spec" / "structure" / "_meta.json").exists()
    )
    if not has_assets:
        return "none"
    try:
        has_prd = _facts_paths(lay.assets_root).global_file.is_file()
    except Exception:  # noqa: BLE001
        has_prd = False
    has_structure = (Path(member) / ".atlas" / "spec" / "structure" / "_meta.json").is_file()
    return "done" if has_prd and has_structure else "partial"


def _ac_prd(root: Path, data: dict, assets_root: str | None = None) -> Path:
    """AC 定义源：清单 `definition.path` 优先，v1 清单回落默认名。"""
    definition = data.get("definition") or {}
    rel = str(definition.get("path") or "")
    if rel:
        return Path(root) / rel
    assets_root = assets_root if assets_root is not None else _assets_root(root)
    try:
        return _facts_paths(Path(root) / assets_root).domain("solution")
    except (ImportError, OSError, RuntimeError):
        return Path(root) / assets_root / "prd" / "solution-prd.md"


def _ac_defs(root: Path, data: dict, assets_root: str | None = None) -> set[str]:
    prd = _ac_prd(root, data, assets_root)
    if not prd.is_file():
        return set()
    defs: set[str] = set()
    for line in prd.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^\|\s*`?(AC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2,3})`?\s*\|", line)
        if m:
            defs.add(m.group(1))
    return defs


def _finding(code: str, level: str, detail: str, requirement: str = "",
             member: str = "", ac: str = "") -> dict:
    return {"code": code, "level": level, "detail": detail,
            "requirement": requirement, "member": member, "ac": ac}


def ac_source_status(root: Path, data: dict, assets_root: str | None = None) -> dict:
    """AC 定义源 ⇔ requirements[].acs 的共用判据（`task_status` 与 `check_solution` 同源）。

    运行期只有一个空集 guard：`defs` 为空时无法区分「PRD 缺失 / 路径不匹配 /
    零定义 / 写法不是表格」，因此四者共用一个 `ac_source_unavailable` 出口，
    绝不把全部 AC 判悬空。
    """
    root = Path(root).resolve()
    assets_root = assets_root if assets_root is not None else _assets_root(root)
    prd = _ac_prd(root, data, assets_root)
    defs = _ac_defs(root, data, assets_root)
    refs = [(req, ac) for req in data.get("requirements") or []
            for ac in req.get("acs") or []
            if not str(ac).startswith("AC-CONTRACT-")]
    if not refs:
        return {"state": "ok", "prd": str(prd), "findings": []}
    if not defs:
        prd_posix = prd.as_posix()
        return {"state": "source_unavailable", "prd": str(prd), "findings": [
            _finding("ac_source_unavailable", "FAIL",
                     f"AC 定义源不可用：{prd_posix} 缺失、零定义或路径不匹配；"
                     "拒绝按悬空处理，请先修产品事实或 assets_root"),
        ]}
    prd_posix = prd.as_posix()
    findings = [
        _finding("ac_missing", "FAIL",
                 f"{req['id']}/{req['member']}: AC 定义行缺失 {ac}（产品事实={prd_posix}）",
                 req["id"], req["member"], ac)
        for req, ac in refs if ac not in defs
    ]
    return {"state": "dangling" if findings else "ok",
            "prd": str(prd), "findings": findings}


def task_findings(root: Path, data: dict, requirement: str | None = None) -> list[dict]:
    """跨仓任务对账的唯一产出（结构化）；两个入口只做渲染。"""
    root = Path(root).resolve()
    by_name = {m["name"]: m for m in data["members"]}
    reqs = data.get("requirements") or []
    findings: list[dict] = []
    if requirement:
        reqs = [r for r in reqs if r["id"] == requirement]
        if not reqs:
            findings.append(_finding(
                "requirement_missing", "WARN", f"requirement 不存在: {requirement}"))
    source = ac_source_status(root, data)
    by_key: dict[tuple[str, str], list[dict]] = {}
    for f in source["findings"]:
        by_key.setdefault((f["requirement"], f["member"]), []).append(f)
    for req in reqs:
        member = (root / by_name[req["member"]]["path"]).resolve()
        found = find_task(member, data["solution"], req["id"], req["member"]) \
            if member.is_dir() else None
        pointer_ok = bool(found and (found[0] / "solution.md").is_file())
        context_ok = bool(found and _context_ok(member, found[0]))
        if not found:
            findings.append(_finding(
                "task_missing", "WARN", f"{req['id']}/{req['member']}: 成员任务缺失",
                req["id"], req["member"]))
        elif not pointer_ok:
            findings.append(_finding(
                "pointer_missing", "WARN", f"{req['id']}/{req['member']}: solution.md 缺失",
                req["id"], req["member"]))
        elif not context_ok:
            findings.append(_finding(
                "context_missing", "WARN",
                f"{req['id']}/{req['member']}: implement/check context 指针缺失",
                req["id"], req["member"]))
        findings.extend(by_key.get((req["id"], req["member"]), []))
    findings.extend(by_key.get(("", ""), []))
    return findings


def _pointer(root: Path, member: Path, data: dict, req: dict, assets_root: str,
             *, requirement_root: str | None = None,
             acs: list[str] | None = None) -> str:
    member_name = req["member"]
    manifest = Path(os.path.relpath(Path(root) / "atlas.solution.yaml", member)).as_posix()
    prd = Path(os.path.relpath(_ac_prd(root, data, assets_root), member)).as_posix()
    contracts = [
        c["id"] for c in data.get("contracts") or []
        if c.get("producer") == member_name or c.get("consumer") == member_name
    ]
    root_rel = requirement_root or req.get("requirement_root") or ""
    member_acs = acs if acs is not None else list(req.get("acs") or [])
    lines = [
        "# 跨仓任务指针",
        "",
        f"- parent_solution: {data['solution']}",
        f"- parent_manifest: {manifest}",
        f"- parent_prd: {prd}",
        f"- requirement: {req['id']}",
        f"- requirement_root: {root_rel}",
        f"- acs: {','.join(member_acs)}",
        f"- member: {req['member']}",
        f"- contracts: {', '.join(contracts) if contracts else '—'}",
        "",
        "> 父级 AC 正文只在 parent_prd；本文件只放指针与本地需求落点，不复制需求正文。",
        "",
    ]
    return "\n".join(lines)


def _developer_name(path: Path) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip().startswith("name="):
            value = line.split("=", 1)[1].strip()
            if value:
                return value
    return None


def _assignee(member: Path, req: dict) -> str:
    if req.get("assignee"):
        return str(req["assignee"])
    env = os.environ.get("ATLAS_DEVELOPER")
    if env:
        return env
    own = _developer_name(member / ".atlas" / ".developer")
    if own:
        return own
    # worktree 语义：成员本身是 worktree 时，回落到主工作树的 .developer。
    try:
        p = subprocess.run(["git", "-C", str(member), "worktree", "list", "--porcelain"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        p = None
    if p is not None and p.returncode == 0:
        for line in p.stdout.splitlines():
            if line.startswith("worktree "):
                main = Path(line.split(" ", 1)[1]).resolve()
                if main != member.resolve():
                    value = _developer_name(main / ".atlas" / ".developer")
                    if value:
                        return value
                break
    raise TaskError(f"{member.name}: 缺少 assignee 与可解析的 .atlas/.developer")


def _select(data: dict, requirement: str, members: list[str] | None) -> list[dict]:
    reqs = [r for r in data.get("requirements") or [] if r["id"] == requirement]
    if members:
        reqs = [r for r in reqs if r["member"] in members]
    if not reqs:
        raise TaskError(f"没有匹配的 requirement 条目: {requirement}")
    return reqs


# ---------------------------------------------------------------- requirement layer helpers

def member_requirement_text(req_root: Path) -> str:
    """成员需求内容 = `requirement.md` 正文 + `items.md` 原文列（剥离围栏）。"""
    wf = _wf_plan()
    parts: list[str] = []
    req_md = Path(req_root) / wf.REQUIREMENT_DOC_FILE
    if req_md.is_file() and not req_md.is_symlink():
        try:
            parts.append(wf.strip_fences(req_md.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            pass
    items = Path(req_root) / "items.md"
    if items.is_file() and not items.is_symlink():
        try:
            text = wf.strip_fences(items.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            text = ""
        lines = text.splitlines()
        header_idx = None
        header: list[str] = []
        for idx, line in enumerate(lines):
            s = line.strip()
            if not s.startswith("|"):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if any("原文" in c for c in cells):
                header_idx = idx
                header = cells
                break
        if header_idx is not None:
            orig_idx = next((i for i, c in enumerate(header) if "原文" in c), None)
            j = header_idx + 1
            if j < len(lines):
                sep = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if all(re.fullmatch(r":?-{1,}:?", c or "") for c in sep):
                    j += 1
            while j < len(lines) and lines[j].strip().startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if orig_idx is not None and len(cells) > orig_idx:
                    parts.append(cells[orig_idx])
                j += 1
    return "\n".join(parts)


def derive_member_acs(member: Path, req_root: Path) -> list[str]:
    """从成员需求内容推导成员 AC：命中成员 `scan_known_acs` 且过域级词形。"""
    wf = _wf_plan()
    known = wf.scan_known_acs(Path(member))
    text = member_requirement_text(req_root)
    out: list[str] = []
    seen: set[str] = set()
    for tok in wf.AC_LOOSE_RE.findall(text):
        if tok in seen:
            continue
        if wf.AC_DOMAIN_CARD_RE.fullmatch(tok) and tok in known:
            seen.add(tok)
            out.append(tok)
    return out


def member_acs_for_requirement(member: Path, requirement_root_rel: str) -> list[str]:
    """按成员项目根相对落点路径推导成员 AC（供 acceptance backfill 复用）。"""
    wf = _wf_plan()
    try:
        resolved = wf.resolve_requirement_root(Path(member), requirement_root_rel)
    except Exception:  # noqa: BLE001
        return []
    if resolved is None:
        return []
    return derive_member_acs(Path(member), resolved)


def _infer_domains(acs: list[str]) -> list[str]:
    domains: set[str] = set()
    for ac in acs:
        parts = ac.split("-")
        if len(parts) >= 3:
            domains.add(parts[1].lower())
    return sorted(domains)


def _validate_parent_requirement(root: Path, data: dict, req_id: str) -> None:
    wf = _wf_plan()
    lay_mod = _layout_mod()
    try:
        lay = lay_mod.load_layout(root)
    except lay_mod.LayoutError as exc:
        raise TaskError(f"solution 根布局非法：{exc}；先运行 atlas init") from exc
    parent_rel = (lay.assets_root.resolve() / "requirements" / req_id).relative_to(
        Path(root).resolve()).as_posix()
    try:
        resolved = wf.resolve_requirement_root(root, parent_rel)
    except Exception:  # noqa: BLE001
        resolved = None
    if resolved is None:
        raise TaskError(
            f"父完整需求落点缺失/非法：{parent_rel}；先运行 "
            f"`atlas solution requirement create --id {req_id} ... --apply`")
    fields = wf.read_requirement_fields(resolved)
    kind = fields.get("类型") or "初始需求"
    if kind != "初始需求":
        raise TaskError(f"父完整需求落点类型须为「初始需求」：{parent_rel} 实际 {kind!r}")
    status = fields.get("状态")
    if status == "候选":
        raise TaskError(
            f"父需求落点 {parent_rel} 状态=候选；补全确认稿并置 **状态**：已确认 后再建卡")
    if status == "已收口":
        raise TaskError(f"父需求落点 {parent_rel} 已收口；已收口节点不再建新卡")
    if status not in ("已确认", "已拆"):
        raise TaskError(
            f"父需求落点 {parent_rel} 状态非法（{status or '缺失'}）；须为 已确认/已拆")


def _validate_member_requirement(root: Path, data: dict, req: dict,
                                 member: Path) -> tuple[Path, str]:
    wf = _wf_plan()
    root_rel = req.get("requirement_root")
    if not isinstance(root_rel, str) or not root_rel.strip():
        if req.get("scope_present") or "scope" in req:
            raise TaskError(
                f"requirement {req['id']}/{req['member']} 仍是旧 scope 清单字段；先运行 "
                f"`atlas solution requirement create --id {req['id']} ... --apply` 迁移清单")
        raise TaskError(
            f"requirement {req['id']}/{req['member']} 缺 requirement_root；先运行 "
            f"`atlas solution requirement create --id {req['id']} ... --apply`")
    root_rel = root_rel.strip()
    assets_rel = _member_assets_root(member)
    prefix = f"{assets_rel}/requirements/"
    norm = root_rel.replace("\\", "/")
    parts = PurePosixPath(norm).parts if norm else ()
    if (PurePosixPath(norm).is_absolute() or ".." in parts
            or not norm.startswith(prefix)
            or len(parts) != len(PurePosixPath(prefix).parts) + 1
            or norm != f"{prefix}{req.get('task_slug')}"):
        raise TaskError(
            f"成员 {req['member']} 的 requirement_root 非法：{root_rel!r}"
            f"（须为 `{prefix}{req.get('task_slug')}`）；先运行 solution requirement create")
    try:
        resolved = wf.resolve_requirement_root(member, norm)
    except Exception:  # noqa: BLE001
        resolved = None
    if resolved is None:
        raise TaskError(
            f"成员 {req['member']} 需求落点无法解析为唯一合法落点：{norm}")
    fields = wf.read_requirement_fields(resolved)
    kind = fields.get("类型") or "初始需求"
    if kind != "跨仓子需求":
        raise TaskError(
            f"成员 {req['member']} 需求落点类型须为「跨仓子需求」：{norm} 实际 {kind!r}")
    expected_source = f"{data['solution']}#{req['id']}"
    if fields.get("跨仓来源") != expected_source:
        raise TaskError(
            f"成员 {req['member']} 需求落点「跨仓来源」须为 {expected_source!r}："
            f"实际 {fields.get('跨仓来源')!r}")
    status = fields.get("状态")
    if status == "候选":
        raise TaskError(
            f"成员 {req['member']} 需求落点 {norm} 状态=候选；补全确认稿并置 "
            "**状态**：已确认 后再建卡/迁移")
    if status == "已收口":
        raise TaskError(f"成员 {req['member']} 需求落点 {norm} 已收口；不再建新卡")
    if status not in ("已确认", "已拆"):
        raise TaskError(
            f"成员 {req['member']} 需求落点 {norm} 状态非法（{status or '缺失'}）；"
            "须为 已确认/已拆")
    onboarding = _onboarding_status(member)
    if onboarding != "done":
        raise TaskError(
            f"成员 {req['member']} 尚未开户（member_onboarding={onboarding}）；"
            "先在成员仓完成开户（atlas-apply adopt）后重试")
    return resolved, norm


# ---------------------------------------------------------------- migration

def _atomic_write_text(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _sync_confirmed_acceptance_rows(text: str, member_acs: list[str]) -> str:
    if not member_acs:
        return text
    acs_str = ", ".join(member_acs)
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    in_confirmed = False
    for raw in lines:
        stripped = raw.strip()
        if re.match(r"^#{1,6}\s", stripped):
            in_confirmed = ("Confirmed" in stripped or "确认口径" in stripped)
            out.append(raw)
            continue
        if in_confirmed and stripped.startswith("|") and "AC-SOLUTION-" in raw:
            new_raw = re.sub(r"验收基准\s+AC-SOLUTION-\d{3}", f"验收基准 {acs_str}", raw, count=1)
            out.append(new_raw)
        else:
            out.append(raw)
    return "".join(out)


def _migrate_legacy_card(root: Path, data: dict, req: dict, task_dir: Path,
                         existing_data: dict, member: Path, member_root_rel: str,
                         member_acs: list[str], assignee: str,
                         assets_root: str) -> dict:
    wf = _wf_plan()
    member_name = req["member"]
    task_json = task_dir / "task.json"
    prd_path = task_dir / "prd.md"
    pointer_path = task_dir / "solution.md"
    items_path = task_dir / "requirement-items.md"
    old_task_bytes = task_json.read_bytes() if task_json.is_file() else None
    old_prd_bytes = prd_path.read_bytes() if prd_path.is_file() else None
    old_pointer_bytes = pointer_path.read_bytes() if pointer_path.is_file() else None
    old_items_bytes = items_path.read_bytes() if items_path.is_file() else None
    had_items = items_path.is_file()
    meta = dict(existing_data)
    meta["requirement_root"] = member_root_rel
    meta["acs"] = list(member_acs)
    meta["affected_domains"] = _infer_domains(member_acs)
    task_view = {
        "id": meta.get("id") or task_dir.name,
        "title": meta.get("title") or task_dir.name,
        "depends_on": meta.get("depends_on") or [],
        "affected_domains": meta.get("affected_domains") or [],
        "acs": list(member_acs),
        "details": wf.requirement_pointer_text(member_root_rel),
    }
    try:
        if prd_path.is_file():
            existing_prd = prd_path.read_text(encoding="utf-8")
            new_prd = wf.update_prd_markdown(existing_prd, task_view)
            new_prd = _sync_confirmed_acceptance_rows(new_prd, member_acs)
        else:
            new_prd = wf.render_prd_markdown(task_view)
        task_json.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        prd_path.write_text(new_prd, encoding="utf-8")
        if not had_items:
            wf.write_claim_items(task_dir, task_view, member_root_rel, entries=None)
        pointer_path.write_text(
            _pointer(root, member, data, req, assets_root,
                     requirement_root=member_root_rel, acs=member_acs),
            encoding="utf-8")
        ensure_context(member, task_dir)
    except Exception:
        # 写失败回滚已写文件（保留原证据）
        try:
            if old_task_bytes is not None:
                task_json.write_bytes(old_task_bytes)
            if old_prd_bytes is not None:
                prd_path.write_bytes(old_prd_bytes)
            if old_pointer_bytes is not None:
                pointer_path.write_bytes(old_pointer_bytes)
            if had_items and old_items_bytes is not None:
                items_path.write_bytes(old_items_bytes)
            elif not had_items and items_path.exists():
                items_path.unlink()
        except OSError:
            pass
        raise
    return {
        "member": req["member"], "task": str(task_dir), "action": "migrate",
        "git_add": f"git -C {data['_member_rel_for_guidance']} add -f "
                   f".atlas/tasks/{task_dir.name}/",
    }


# ---------------------------------------------------------------- create/update/status

def create_tasks(root: Path, data: dict, requirement: str,
                 members: list[str] | None = None, apply: bool = False,
                 resume: bool = False, update: bool = False) -> dict:
    root = Path(root).resolve()
    assets_root = _assets_root(root)
    reqs = _select(data, requirement, members)
    defs = _ac_defs(root, data, assets_root)
    by_name = {m["name"]: m for m in data["members"]}
    plans: list[dict] = []
    for req in reqs:
        member_rel = str(by_name[req["member"]]["path"])
        member = (root / member_rel).resolve()
        if not member.is_dir():
            raise TaskError(f"{req['member']}: 成员路径不存在")
        if not _slug_ok(req.get("task_slug", "")):
            raise TaskError(
                f"{req['id']}: task_slug 非法: {req.get('task_slug')!r}"
                "（须 ≤58、匹配 [A-Za-z0-9][A-Za-z0-9._-]{0,57} 且不得 MM-DD- 前缀）")
        _validate_parent_requirement(root, data, req["id"])
        member_req_root, member_root_rel = _validate_member_requirement(
            root, data, req, member)
        missing = [ac for ac in req["acs"] if ac not in defs]
        if missing:
            raise TaskError(f"{req['id']}: AC 定义行不存在: {missing}")
        member_acs = derive_member_acs(member, member_req_root)
        if not member_acs:
            raise TaskError(
                f"{req['id']}/{req['member']}: 成员需求正文/条目中未找到合法成员 AC"
                "（须在成员 requirement.md 或 items.md 原文列点名成员仓已知 AC，"
                "如 AC-WEB-001）；父 AC-SOLUTION-* 不参与")
        assignee = _assignee(member, req)
        existing = find_task(member, data["solution"], req["id"], req["member"])
        if update and not existing:
            raise TaskError(f"{req['member']}: --update 需要已存在的同 requirement 任务")
        if existing:
            task_dir, existing_data = existing
            pointer = task_dir / "solution.md"
            old_root = existing_data.get("requirement_root")
            legacy_missing_root = not (isinstance(old_root, str) and old_root.strip())
            if legacy_missing_root:
                parent_assets = _layout_mod().load_layout(root).assets_root
                seal_path = (parent_assets / "reviews" / "apply" / req["member"]
                             / f"{task_dir.name}.seal.json")
                if seal_path.exists() or seal_path.is_symlink():
                    raise TaskError(
                        f"旧卡 {task_dir.name} 已有封条 {seal_path}，不支持自动迁移。"
                        "请保留原卡与封条，交由维护者审查迁移方案；重锚不会解除此限制。")
                if update:
                    raise TaskError(
                        f"{req['member']}: 旧卡 {task_dir.name} 缺 requirement_root；"
                        "先执行 `atlas solution task create --requirement "
                        f"{req['id']} --apply` 迁移")
                plans.append({
                    "member": req["member"], "member_path": str(member),
                    "task": str(task_dir), "action": "migrate",
                    "task_slug": req["task_slug"], "assignee": assignee,
                    "requirement_root": member_root_rel,
                    "member_acs": member_acs, "req": req,
                    "member_rel": member_rel,
                })
                continue
            if update:
                plans.append({"member": req["member"], "member_path": str(member),
                              "task": str(task_dir), "action": "update",
                              "task_slug": req["task_slug"], "assignee": assignee,
                              "requirement_root": member_root_rel,
                              "member_acs": member_acs, "req": req})
                continue
            if resume:
                pointer_ok = (pointer.is_file()
                              and f"- requirement_root: {member_root_rel}" in pointer.read_text(
                                  encoding="utf-8", errors="replace"))
                items_ok = (task_dir / "requirement-items.md").is_file()
                action = ("skip" if pointer_ok and _context_ok(member, task_dir) and items_ok
                          else "repair")
                plans.append({"member": req["member"], "member_path": str(member),
                              "task": str(task_dir), "action": action,
                              "task_slug": req["task_slug"], "assignee": assignee,
                              "requirement_root": member_root_rel,
                              "member_acs": member_acs, "req": req})
                continue
            raise TaskError(f"{req['member']}: 已存在同 requirement 任务: {task_dir}"
                            "（可用 --resume 修复/跳过，或 --update 只更新指针）")
        collision = _slug_collision(member, req["task_slug"])
        if collision:
            raise TaskError(f"{req['member']}: task_slug 冲突: {collision}")
        cards_root = _tasks_root(member) / f"{datetime.now().strftime('%m-%d')}-{req['task_slug']}"
        wf = _wf_plan()
        if not wf.UNIT_RE.fullmatch(cards_root.name):
            raise TaskError(f"{req['member']}: 任务卡 ID 非法（UNIT_RE）：{cards_root.name}")
        plans.append({"member": req["member"], "member_path": str(member),
                      "task_slug": req["task_slug"], "assignee": assignee,
                      "action": "create", "requirement_root": member_root_rel,
                      "member_acs": member_acs, "req": req,
                      "member_rel": member_rel})
    if not apply:
        # 去掉只有 apply 需要的内部字段，保持 dry-run JSON 稳定（req 保留兼容旧测试）
        for plan in plans:
            plan.pop("member_acs", None)
            plan.pop("member_rel", None)
        return {"apply": False, "plans": plans}

    done: list[dict] = []
    for plan in plans:
        req = plan["req"]
        member = Path(plan["member_path"])
        member_root_rel = plan["requirement_root"]
        member_acs = plan["member_acs"]
        data_for_guidance = dict(data)
        data_for_guidance["_member_rel_for_guidance"] = plan.get(
            "member_rel", str(next((m["path"] for m in data["members"]
                                    if m["name"] == req["member"]), req["member"])))
        if plan["action"] in ("update", "repair", "skip"):
            task_dir = Path(plan["task"])
            if plan["action"] == "skip":
                done.append({"member": req["member"], "task": str(task_dir),
                             "action": "skip"})
                continue
            (task_dir / "solution.md").write_text(
                _pointer(root, member, data, req, assets_root,
                         requirement_root=member_root_rel, acs=member_acs),
                encoding="utf-8")
            ensure_context(member, task_dir)
            if plan["action"] == "repair":
                items = task_dir / "requirement-items.md"
                if not items.is_file():
                    wf = _wf_plan()
                    wf.write_claim_items(task_dir, {
                        "id": task_dir.name, "title": task_dir.name,
                    }, member_root_rel, entries=None)
            done.append({"member": req["member"], "task": str(task_dir),
                         "action": plan["action"]})
            continue
        if plan["action"] == "migrate":
            task_dir = Path(plan["task"])
            _, existing_data = next(
                ((d, data_) for d, data_ in _task_json(member)
                 if d == task_dir), (task_dir, {}))
            done.append(_migrate_legacy_card(
                root, data_for_guidance, req, task_dir, existing_data,
                member, member_root_rel, member_acs, plan["assignee"], assets_root))
            continue
        title = f"[{member_acs[0]}] {req['id']}"
        pointer = requirement_pointer_text_safe(member_root_rel)
        task_dir = _tasks_root(member) / f"{datetime.now().strftime('%m-%d')}-{req['task_slug']}"
        try:
            _write_task_card(
                task_dir, {
                    "id": task_dir.name,
                    "title": title,
                    "acs": list(member_acs),
                    "depends_on": [],
                    "affected_domains": _infer_domains(member_acs),
                    "details": pointer,
                },
                requirement_root_rel=member_root_rel,
                extra_meta={"solution": data["solution"], "requirement": req["id"],
                            "member": req["member"]},
                assignee=plan["assignee"],
                member_root=member,
            )
        except TaskError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise TaskError(f"{req['member']}: 任务卡写入失败：{exc}") from exc
        (task_dir / "solution.md").write_text(
            _pointer(root, member, data, req, assets_root,
                     requirement_root=member_root_rel, acs=member_acs),
            encoding="utf-8")
        ensure_context(member, task_dir)
        done.append({"member": req["member"], "task": str(task_dir),
                     "action": "create",
                     "git_add": f"git -C {plan.get('member_rel', req['member'])} "
                                f"add -f .atlas/tasks/{task_dir.name}/"})
    return {"apply": True, "done": done}


def requirement_pointer_text_safe(requirement_root_rel: str) -> str:
    return _wf_plan().requirement_pointer_text(requirement_root_rel)


def task_status(root: Path, data: dict, requirement: str | None = None) -> dict:
    root = Path(root).resolve()
    assets_root = _assets_root(root)
    source = ac_source_status(root, data, assets_root)
    defs = _ac_defs(root, data, assets_root)
    by_name = {m["name"]: m for m in data["members"]}
    reqs = data.get("requirements") or []
    if requirement:
        reqs = [r for r in reqs if r["id"] == requirement]
    rows = []
    for req in reqs:
        member = (root / by_name[req["member"]]["path"]).resolve()
        found = find_task(member, data["solution"], req["id"], req["member"]) \
            if member.is_dir() else None
        ac_missing = [] if source["state"] == "source_unavailable" else \
            [ac for ac in req["acs"] if ac not in defs]
        pointer_ok = bool(found and (found[0] / "solution.md").is_file())
        context_ok = bool(found and _context_ok(member, found[0]))
        req_root_rel = req.get("requirement_root")
        req_root_str = req_root_rel.strip() if isinstance(req_root_rel, str) else None
        member_acs: list[str] = []
        if member.is_dir() and req_root_str:
            try:
                wf = _wf_plan()
                resolved = wf.resolve_requirement_root(member, req_root_str)
                if resolved is not None:
                    member_acs = derive_member_acs(member, resolved)
            except Exception:  # noqa: BLE001
                member_acs = []
        legacy_missing_root = bool(
            found and not (isinstance(found[1].get("requirement_root"), str)
                           and found[1].get("requirement_root", "").strip()))
        onboarding = "none"
        if member.is_dir():
            try:
                onboarding = _onboarding_status(member)
            except Exception:  # noqa: BLE001
                onboarding = "partial"
        rows.append({
            "requirement": req["id"], "member": req["member"],
            "task": str(found[0]) if found else None,
            "acs": req["acs"], "ac_missing": ac_missing,
            "member_acs": member_acs,
            "requirement_root": req_root_str,
            "legacy_missing_root": legacy_missing_root,
            "member_onboarding": onboarding,
            "pointer": pointer_ok, "context": context_ok,
        })
    warnings = [f["detail"] for f in task_findings(root, data, requirement)]
    return {"requirements": rows, "warnings": warnings, "ok": not warnings}


def check_requirements(root: Path, data: dict) -> list[str]:
    return task_status(root, data)["warnings"]
