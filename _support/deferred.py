#!/usr/bin/env python3
"""通用后置项账本 —— 共享解析 / 校验 / 触发器求值。

账本位置：`<项目根>/.atlas/deferred.json`
记录 schema：`shared/schemas/deferred.json`

本模块只做纯逻辑，不打印、不退出；CLI 与 validator 各自决定输出与退出码。
"""
from __future__ import annotations

import json
import re
import subprocess
import tokenize
from datetime import date
from io import StringIO
from pathlib import Path
from typing import Any

from _support.win_compat import is_any_absolute

LEDGER_REL = ".atlas/deferred.json"
SCHEMA_NAME = "deferred"
STATUSES = ("open", "done", "dropped")
TRIGGER_TYPES = ("date", "event")
SURFACES = ("状态标签", "输入链", "门", "校验器", "模板", "装配项", "规则")
CLOSEOUT_KINDS = ("delete", "rehome", "accept")
ID_RE = re.compile(r"^DEF-(\d{8})-(\d{2})$")
PLACEHOLDER_RE = re.compile(r"待补|TBD|TODO|todo|^[-—]+$")
UNREGISTERED_RE = re.compile(r"后续|暂时|阶段\s*2|等条件成熟|以后再")
DEF_REF_RE = re.compile(r"DEF-\d{8}-\d{2}")
# 阻塞门的措辞：比 `UNREGISTERED_RE` 窄，避开「后续维护者 / 后续版本」这类叙述误报。
GATE_RE = re.compile(
    # 「后续会话」是时间背景；「后续会修复」「后续会话再做」仍是承诺。
    r"后续(?:会话[中里]?\s*)?(?:再|补|做|处理|实现|迁移|接上|落地|考虑|可|会(?!话)|需要|跟进|优化|迭代|修复|支持|完善|补齐|统一|复查|回补)"
    r"|以后(?:再|补|做|处理)"
    r"|暂时(?:不|先|搁置|跳过|不做)"
    r"|阶段\s*[2-9]"
    r"|等条件成熟"
    r"|待后续|留待后续"
)
CODE_SPAN_RE = re.compile(r"`[^`\n]*`")
QUOTE_SPAN_RE = re.compile(r"“[^”\n]*”|「[^」\n]*」|『[^』\n]*』|\"[^\"\n]*\"")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->")
EXEMPT_RE = re.compile(r"<!--\s*defer-exempt\b[^>]*-->")
FENCE_LINE_RE = re.compile(r"^\s*(```|~~~)")


class DeferredError(RuntimeError):
    """账本层可读错误（非法 JSON / 字段不合法 / 操作不允许）。"""


def ledger_path(root: str | Path) -> Path:
    return Path(root) / LEDGER_REL


def is_relative_posix(path: str) -> bool:
    text = str(path or "")
    if not text or "\\" in text:
        return False
    p = Path(text)
    return not is_any_absolute(text) and not p.is_absolute() and ".." not in p.parts


def parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def load_ledger(root: str | Path) -> dict:
    path = ledger_path(root)
    if not path.is_file():
        raise FileNotFoundError(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DeferredError(f"非法 JSON：{exc.msg}") from exc
    if not isinstance(data, dict):
        raise DeferredError("账本根必须是 JSON 对象")
    return data


def save_ledger(root: str | Path, data: dict) -> None:
    from _support import ledger  # 写侧收编（2026-12-09，`RFC-20261209-01` A）：JSON 账本写单源到通道原语

    ledger.write_json_atomic(ledger_path(root), data)


def empty_ledger() -> dict:
    return {"schema_version": 1, "items": []}


def _schema_errors(data: dict) -> list[str]:
    from _support.governance_schema import load_schema, validate

    return [f"schema: {err}" for err in validate(data, load_schema(SCHEMA_NAME))]


def _validate_event_trigger(trigger: dict) -> list[str]:
    errors: list[str] = []
    file = trigger.get("file")
    if not isinstance(file, str) or not is_relative_posix(file):
        errors.append(f"event.file 必须是项目根相对 POSIX 路径：{file!r}")
    present = [key for key in ("contains", "exists", "absent") if key in trigger]
    if len(present) != 1:
        errors.append("event 触发器必须且只能声明 contains / exists / absent 之一")
    if trigger.get("exists") is not None and trigger.get("exists") is not True:
        errors.append("event.exists 只能为 true（用 absent 表达不存在）")
    if trigger.get("absent") is not None and trigger.get("absent") is not True:
        errors.append("event.absent 只能为 true")
    return errors


def _validate_item(item: dict) -> list[str]:
    errors: list[str] = []
    iid = item.get("id")
    if not isinstance(iid, str) or not ID_RE.match(iid):
        errors.append(f"id 必须形如 DEF-YYYYMMDD-NN：{iid!r}")
    owner = item.get("owner")
    if not isinstance(owner, str) or not owner.strip() or PLACEHOLDER_RE.search(owner):
        errors.append(f"owner 必须是具体负责人：{owner!r}")

    surfaces = item.get("surfaces")
    if not isinstance(surfaces, list) or not surfaces:
        errors.append("surfaces 必须是非空数组")
    else:
        bad = [s for s in surfaces if s not in SURFACES]
        if bad:
            errors.append(f"surfaces 含未知面：{bad}")

    if parse_date(item.get("created_at")) is None:
        errors.append(f"created_at 必须是 YYYY-MM-DD：{item.get('created_at')!r}")

    trigger = item.get("trigger")
    if not isinstance(trigger, dict):
        errors.append("trigger 必须是对象")
    else:
        ttype = trigger.get("type")
        if ttype not in TRIGGER_TYPES:
            errors.append(f"trigger.type 只接受 date / event：{ttype!r}")
        elif ttype == "date":
            if item.get("status") == "open" and parse_date(item.get("expires")) is None:
                errors.append("date 触发器必须提供合法的 expires（YYYY-MM-DD）")
        else:
            errors.extend(_validate_event_trigger(trigger))

    expires = item.get("expires")
    if expires is not None and parse_date(expires) is None:
        errors.append(f"expires 必须是 YYYY-MM-DD 或 null：{expires!r}")

    closeout = item.get("closeout")
    if not isinstance(closeout, dict):
        errors.append("closeout 必须是对象")
    else:
        kind = closeout.get("kind")
        if kind not in CLOSEOUT_KINDS:
            errors.append(f"closeout.kind 只接受 delete / rehome / accept：{kind!r}")
        delete_paths = closeout.get("delete_paths") or []
        if not isinstance(delete_paths, list):
            errors.append("closeout.delete_paths 必须是数组")
            delete_paths = []
        for path in delete_paths:
            if not is_relative_posix(path):
                errors.append(f"delete_paths 必须是项目根相对 POSIX 路径：{path!r}")
        forbid = closeout.get("forbid_contains") or []
        if not isinstance(forbid, list):
            errors.append("closeout.forbid_contains 必须是数组")
            forbid = []
        for entry in forbid:
            if not isinstance(entry, dict):
                errors.append("forbid_contains 项必须是对象")
                continue
            file = entry.get("file")
            if not isinstance(file, str) or not is_relative_posix(file):
                errors.append(f"forbid_contains.file 必须是项目根相对 POSIX 路径：{file!r}")
            if not isinstance(entry.get("contains"), str) or not entry.get("contains"):
                errors.append("forbid_contains.contains 必须是非空字符串")
            scope = entry.get("scope", "code")
            if scope not in ("code", "text"):
                errors.append(f"forbid_contains.scope 只接受 code / text：{scope!r}")
            elif scope == "code" and not str(file).endswith(".py"):
                errors.append("scope=code 只支持 .py 文件")
        if kind == "delete" and not delete_paths and not forbid:
            errors.append("closeout.kind=delete 必须至少声明 delete_paths 或 forbid_contains")
        ref = closeout.get("ref")
        if not isinstance(ref, str):
            errors.append("closeout.ref 必须是字符串")

    status = item.get("status")
    if status not in STATUSES:
        errors.append(f"status 只接受 open / done / dropped：{status!r}")
    if status == "dropped" and not str(item.get("reason") or "").strip():
        errors.append("status=dropped 必须写 reason")
    return errors


def validate_ledger(data: dict) -> list[str]:
    """schema + 语义校验；返回空列表 = 合法。"""
    errors = _schema_errors(data)
    items = data.get("items")
    if not isinstance(items, list):
        errors.append("items 必须是数组")
        return errors
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(f"items[{index}] 必须是对象")
            continue
        iid = item.get("id")
        if isinstance(iid, str):
            if iid in seen:
                errors.append(f"重复 id：{iid}")
            seen.add(iid)
        errors.extend(_validate_item(item))
    return errors


def trigger_due(item: dict, root: str | Path, today: date | None = None) -> bool:
    trigger = item.get("trigger") or {}
    ttype = trigger.get("type")
    today = today or date.today()
    if ttype == "date":
        expires = parse_date(item.get("expires"))
        return expires is not None and today >= expires
    if ttype == "event":
        file = trigger.get("file")
        if not isinstance(file, str) or not is_relative_posix(file):
            return False
        path = Path(root) / file
        if "contains" in trigger:
            if not path.is_file():
                return False
            return str(trigger["contains"]) in path.read_text(encoding="utf-8", errors="replace")
        if trigger.get("exists") is True:
            return path.exists()
        if trigger.get("absent") is True:
            return not path.exists()
    return False


def days_until(expires: Any, today: date | None = None) -> int | None:
    parsed = parse_date(expires)
    if parsed is None:
        return None
    return (parsed - (today or date.today())).days


def resolve_ref(root: str | Path, ref: str, item_id: str) -> bool:
    text = str(ref or "").strip()
    if not text or PLACEHOLDER_RE.search(text):
        return False
    if re.fullmatch(r"[0-9a-f]{7,40}", text):
        try:
            subprocess.run(
                ["git", "-C", str(root), "cat-file", "-e", f"{text}^{{commit}}"],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return True
        except (OSError, subprocess.CalledProcessError):
            return False
    if re.match(r"^(REVIEW|RFC|ANALYSIS)-\d{8}-\d{2}", text):
        proposals = Path(root) / "proposals"
        for path in sorted(proposals.glob(f"{text}*.md")) if proposals.is_dir() else []:
            if path.is_file() and item_id in path.read_text(encoding="utf-8", errors="replace"):
                return True
        return False
    if is_relative_posix(text):
        path = Path(root) / text
        if path.is_dir():
            return True
        if path.is_file():
            return item_id in path.read_text(encoding="utf-8", errors="replace")
    return False


def _mask_python_literals(source: str) -> str:
    """把注释 / 字符串 / f-string 字面量替换为空格，保留其余原文（含 `.` 邻接）。"""
    drop = {tokenize.COMMENT, tokenize.STRING}
    if hasattr(tokenize, "FSTRING_MIDDLE"):
        drop.add(tokenize.FSTRING_MIDDLE)
    offsets = [0]
    for index, char in enumerate(source):
        if char == "\n":
            offsets.append(index + 1)
    chars = list(source)
    try:
        for token in tokenize.generate_tokens(StringIO(source).readline):
            if token.type not in drop:
                continue
            start = offsets[token.start[0] - 1] + token.start[1]
            end = offsets[token.end[0] - 1] + token.end[1]
            for index in range(start, min(end, len(chars))):
                if chars[index] != "\n":
                    chars[index] = " "
    except (tokenize.TokenError, IndexError):
        return source
    return "".join(chars)


def code_contains(path: Path, needle: str) -> bool:
    if not path.is_file():
        return False
    if path.suffix == ".py":
        try:
            source = path.read_text(encoding="utf-8")
        except OSError:
            return False
        return needle in _mask_python_literals(source)
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    kept = [
        line for line in lines
        if not line.lstrip().startswith(("#", "//", "/*", "*", "<!--", "--"))
    ]
    return needle in "\n".join(kept)


def forbidden_hits(root: str | Path, item: dict) -> list[str]:
    closeout = item.get("closeout") or {}
    hits: list[str] = []
    for entry in closeout.get("forbid_contains") or []:
        file = entry.get("file")
        needle = entry.get("contains")
        if not isinstance(file, str) or not isinstance(needle, str):
            continue
        path = Path(root) / file
        if not path.is_file():
            continue
        scope = entry.get("scope", "code")
        matched = code_contains(path, needle) if scope == "code" else (
            needle in path.read_text(encoding="utf-8", errors="replace"))
        if matched:
            hits.append(f"{file} 仍包含 {needle!r}")
    return hits


def existing_delete_paths(root: str | Path, item: dict) -> list[str]:
    closeout = item.get("closeout") or {}
    return [
        str(path) for path in (closeout.get("delete_paths") or [])
        if (Path(root) / str(path)).exists()
    ]


def summarize(data: dict, root: str | Path, today: date | None = None) -> dict:
    today = today or date.today()
    items = [item for item in (data.get("items") or []) if isinstance(item, dict)]
    open_items = [item for item in items if item.get("status") == "open"]
    due = [item for item in open_items if trigger_due(item, root, today)]
    near = [
        item for item in open_items
        if item not in due and (days_until(item.get("expires"), today) or 10**9) <= 30
    ]
    return {
        "total": len(items),
        "open": len(open_items),
        "due": len(due),
        "near": len(near),
        "done": len([item for item in items if item.get("status") == "done"]),
        "dropped": len([item for item in items if item.get("status") == "dropped"]),
        "due_ids": [item.get("id") for item in due],
        "near_ids": [item.get("id") for item in near],
    }


def scan_unregistered(root: str | Path) -> list[str]:
    hits: list[str] = []
    for base in ("proposals", "docs"):
        directory = Path(root) / base
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*.md")):
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for lineno, line in enumerate(lines, 1):
                if UNREGISTERED_RE.search(line) and not DEF_REF_RE.search(line):
                    hits.append(f"{path.relative_to(root).as_posix()}:{lineno}: {line.strip()[:100]}")
    return hits


def _gate_hit(text: str, valid_ids: set[str] | None = None) -> bool:
    """是否为「未登记的后置承诺」：剥离代码/引用片段后仍命中短语。

    同行 `DEF-` 引用必须**命中账本中真实存在的 id**才算登记；虚构 id 仍算未登记。
    `defer-exempt` 只认 HTML 注释形态，逃生阀不接受裸文本。
    """
    if EXEMPT_RE.search(text):
        return False
    refs = set(DEF_REF_RE.findall(text))
    if refs and (valid_ids is None or refs & valid_ids):
        return False
    cleaned = CODE_SPAN_RE.sub("", text)
    cleaned = QUOTE_SPAN_RE.sub("", cleaned)
    cleaned = HTML_COMMENT_RE.sub("", cleaned)
    return bool(GATE_RE.search(cleaned))


def _fence_state_at(path: Path, line_no: int) -> bool:
    """目标文件在第 `line_no` 行之前的围栏状态（hunk 可能从围栏内部开始）。"""
    if not path.is_file():
        return False
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    state = False
    for index, text in enumerate(lines, 1):
        if index >= line_no:
            break
        if FENCE_LINE_RE.match(text):
            state = not state
    return state


def scan_added(root: str | Path, base: str = "HEAD") -> dict:
    """扫描**本次改动新增**的 `proposals/`、`docs/` 文本里的未登记后置措辞。

    范围 = `git diff <base> -- proposals docs` 的新增行 + 未跟踪的同类 `.md` 全文。
    非 git 仓库 / git 不可用 ⇒ `state=unavailable`（不假装通过，也不误判成违规）。
    返回 `{state, base, hits:[{file,line,text}], detail}`。
    """
    root = Path(root)
    try:
        probe = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True, text=True)
    except OSError as exc:
        return {"state": "unavailable", "base": base, "hits": [], "detail": f"git 不可用：{exc}"}
    if probe.returncode != 0:
        return {"state": "unavailable", "base": base, "hits": [],
                "detail": "不是 git 仓库，无法界定本次改动"}

    hits: list[dict] = []
    valid_ids: set[str] = set()
    try:
        valid_ids = {
            str(item.get("id")) for item in (load_ledger(root).get("items") or [])
            if isinstance(item, dict) and item.get("id")
        }
    except (FileNotFoundError, DeferredError):
        pass

    detail = ""
    diff = subprocess.run(
        ["git", "-C", str(root), "diff", "--unified=0", "--no-color", base,
         "--", "proposals", "docs"],
        capture_output=True, text=True)
    diff_ok = diff.returncode == 0
    if not diff_ok:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
            capture_output=True, text=True)
        if base == "HEAD" and head.returncode != 0:
            detail = "仓库尚无提交，仅扫描未跟踪文件"
        else:
            return {"state": "unavailable", "base": base, "hits": [],
                    "detail": f"git diff {base} 失败：{diff.stderr.strip()[:200]}"}

    if diff_ok:
        current: str | None = None
        new_line = 0
        in_fence = False
        for line in diff.stdout.splitlines():
            if line.startswith("+++ "):
                current = line[4:].strip()
                current = current[2:] if current.startswith("b/") else current
                in_fence = False
                continue
            match = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
            if match:
                new_line = int(match.group(1))
                in_fence = (_fence_state_at(root / current, new_line)
                            if current and not current.startswith("/dev/null") else False)
                continue
            if line.startswith("+") and not line.startswith("+++"):
                text = line[1:]
                if FENCE_LINE_RE.match(text):
                    in_fence = not in_fence
                elif (current and not current.startswith("/dev/null") and not in_fence
                      and _gate_hit(text, valid_ids)):
                    hits.append({"file": current, "line": new_line, "text": text.strip()})
                new_line += 1
            elif line.startswith(" "):
                if FENCE_LINE_RE.match(line[1:]):
                    in_fence = not in_fence
                new_line += 1

    others = subprocess.run(
        ["git", "-C", str(root), "ls-files", "--others", "--exclude-standard",
         "--", "proposals", "docs"],
        capture_output=True, text=True)
    if others.returncode == 0:
        for rel in others.stdout.splitlines():
            path = root / rel
            if path.suffix != ".md" or not path.is_file():
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            in_fence = False
            for lineno, text in enumerate(lines, 1):
                if FENCE_LINE_RE.match(text):
                    in_fence = not in_fence
                    continue
                if not in_fence and _gate_hit(text, valid_ids):
                    hits.append({"file": rel, "line": lineno, "text": text.strip()})

    hits.sort(key=lambda hit: (hit["file"], hit["line"]))
    return {"state": "ok", "base": base, "hits": hits, "detail": detail}
