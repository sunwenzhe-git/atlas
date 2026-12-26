#!/usr/bin/env python3
"""atlas 事实抽取适配器 —— api（D 类：接口清单）。

契约见 `.atlas/shared/stack-profile.md` §3（调用方式 / 输出 JSON / items 字段）
与 §3.5（D 类条件形态）。本文件是**框架知识的合法落点**。

两种形态（按 app 自动判定，不得混写）：
- **有机器可读描述**（自带描述文件，或框架运行时自动生成 schema）→ 只给
  `spec_entry`（真相源入口）+ `source_files`，**不产 items**；
- **无描述** → 从源码抽取端点（`@action` 类 RPC、装饰器路由、**TS 的点分方法名调用**）。

**Java/Spring 形态**（Batch D1）：`@RestController` / `@Controller` 类上的
`@RequestMapping` 作 base path，方法级 `@GetMapping` / `@PostMapping` / … 组合；
`@RequestMapping` 未声明动词时记 `ANY`（不猜）。

**TS 的 RPC / action 形态**（2026-10-15 补）：首参是**点分方法名**字符串字面量，形如
`request('zeldaEasy.platform-console.provider.addProvider', {...})` 或
`mcpFetch<In, Out>('zeldaEasy.platform-infrastructure.mcp.create', params)`——正是 §3.5
「无描述（如 action / RPC 形态）」那一支（原文见 `rings/structure/reference.md` §4 D）。
`path` 记**方法名本身**（不合成 URL——合成即编事实），`method` 记 `RPC`（调用点不带动词，
传输动词不可取证）。**为何要它**：缺它时前端项目的 `api` 产出恒为 **0 条**（既不认装饰器
也不认 `app.get(`），而 `api` 判定为「接」（§6.2），⇒ agent 只能手写端点清单（实测手写会产
类型解析瑕疵，如泛型尾部多 `>`）。**与 D42 的关系**：D42 的「不收前端 client 调用」以
「存在后端 / 描述侧真相源」为前提，纯前端无描述态下调用点即 D 类唯一机械可抽源（见 DESIGN.md D42）。

用法：
    python3 api.py --root <代码根> [--app <name>] --out <json 路径>
"""
from __future__ import annotations

import argparse
import ast
import bisect
import os
import re
import sys
from itertools import chain
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (  # noqa: E402
    IGNORE_DIRS, die, iter_scope_files, load_apps, read_source, resolve_app, scan_scope,
    strip_js_comments, write_json,
)

ADAPTER = "api"
VERSION = "0.5.1"

DESCRIPTOR_FILES = {"openapi.json", "openapi.yaml", "openapi.yml", "swagger.json", "swagger.yaml"}
# 运行时自动生成 schema 的框架信号（框架知识仅允许在适配器出现）。**只认代码里的
# 构造调用**（AST `Call`）：注释 / 文档字符串 / 正则源码 / 测试夹具里的同名字面量
# 都不是框架事实（2026-10-29 issue #46：适配器把自己的注释与测试夹具认成了描述源）。
RUNTIME_SCHEMA_CALLS = ("FastAPI",)
RUNTIME_SCHEMA_MODULE = "fastapi"
# 测试文件不是产品接口面：夹具里真起一个 app 也不构成「有描述」
TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__)/|(?:^|/)test_[^/]*\.py$|(?:^|/)[^/]*_test\.py$|(?:^|/)conftest\.py$"
)
DECO_RE = re.compile(r"@(\w+)\.(get|post|put|delete|patch|options|head)\(\s*['\"]([^'\"]*)['\"]")
PREFIX_RE = re.compile(r"(\w+)\s*=\s*\w+\([^)]*prefix\s*=\s*['\"]([^'\"]+)['\"]")
JS_RE = re.compile(r"\b(?:app|router)\.(get|post|put|delete|patch)\(\s*['\"]([^'\"]+)['\"]")
ACTION_DEF_RE = re.compile(r"\b(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(")

# TS 的 RPC / action 调用：`callee<泛型…>('点分方法名', …)`。
# 判据 = **调用名 request/fetch/rpc/invoke 系** + 首参是 ≥3 段的点分标识串。两条缺一不可：
# 只看字符串形态会把无关的点分串收进来（实测：OTel 属性键 `attributes.gen_ai.input.messages`）。
_RPC_CALL_RE = re.compile(
    r"(?<![\w$.])(?P<callee>[A-Za-z_$][\w$]*)\s*"
    r"(?:<[^(){};\n]*>\s*)?"
    r"\(\s*['\"](?P<name>[A-Za-z_][\w-]*(?:\.[\w-]+){2,})['\"]"
)
_RPC_CALLEE_RE = re.compile(r"(?i)(request|fetch|rpc|invoke)")


def join_path(prefix: str, path: str) -> str:
    if prefix:
        p = prefix.rstrip("/") + "/" + path.lstrip("/")
    else:
        p = path
    if not p.startswith("/"):
        p = "/" + p
    return p


def extract_actions(root: Path, f: Path, text: str) -> list[dict]:
    """`@action` 之后定义的函数 → POST /api/__actions/{page}/{name}。"""
    rel = f.relative_to(root).as_posix()
    if f.parent.name != "pages":
        return []
    page = "/".join(f.relative_to(f.parent).with_suffix("").parts)
    lines = text.splitlines()
    items: list[dict] = []
    for i, ln in enumerate(lines):
        if not re.match(r"^\s*@action\b", ln):
            continue
        for j in range(i + 1, min(i + 4, len(lines))):
            m = ACTION_DEF_RE.search(lines[j])
            if m:
                items.append({
                    "method": "POST",
                    "path": f"/api/__actions/{page}/{m.group(1)}",
                    "summary": None,
                    "source_module": rel,
                    "source_file": f"{rel}:{i + 1}",
                })
                break
    return items


def extract_py_routes(root: Path, f: Path, text: str) -> list[dict]:
    rel = f.relative_to(root).as_posix()
    prefixes = {m.group(1): m.group(2) for m in PREFIX_RE.finditer(text)}
    items: list[dict] = []
    for i, ln in enumerate(text.splitlines(), 1):
        if ln.lstrip().startswith("#"):
            continue
        m = DECO_RE.search(ln)
        if not m:
            continue
        obj, method, path = m.group(1), m.group(2).upper(), m.group(3)
        items.append({
            "method": method,
            "path": join_path(prefixes.get(obj, ""), path),
            "summary": None,
            "source_module": rel,
            "source_file": f"{rel}:{i}",
        })
    return items


def extract_js_routes(root: Path, f: Path, raw: str) -> list[dict]:
    rel = f.relative_to(root).as_posix()
    text = strip_js_comments(raw)
    items: list[dict] = []
    for i, ln in enumerate(text.splitlines(), 1):
        for m in JS_RE.finditer(ln):
            items.append({
                "method": m.group(1).upper(),
                "path": join_path("", m.group(2)),
                "summary": None,
                "source_module": rel,
                "source_file": f"{rel}:{i}",
            })
    return items


def extract_ts_rpc(root: Path, f: Path, raw: str) -> list[dict]:
    """TS/TSX 里的 RPC / action 调用 → 端点清单（D 类「无描述」形态）。

    `path` = 方法名本身（`a.b.c` 形态的端点标识），**不合成 URL**；`method` = **`RPC`**
    ——调用点看不出传输动词，写 `POST` 就是不可取证的猜测（契约 §3.2 备注；同文件里
    `.pyxl` 的 `@action` 分支写 `POST` 是因为那是**框架事实**，不是这里的先例）；
    `summary` 留空（JSDoc 到调用点之间隔着函数声明，硬挂会错配 ⇒ 宁缺，用途列由 agent 补）。
    """
    rel = f.relative_to(root).as_posix()
    text = strip_js_comments(raw)
    items: list[dict] = []
    for m in _RPC_CALL_RE.finditer(text):
        if not _RPC_CALLEE_RE.search(m.group("callee")):
            continue
        line = text.count("\n", 0, m.start()) + 1
        items.append({
            "method": "RPC",
            "path": m.group("name"),
            "summary": None,
            "source_module": rel,
            "source_file": f"{rel}:{line}",
        })
    return items


SPRING_VERB_ANN = {
    "GetMapping": "GET",
    "PostMapping": "POST",
    "PutMapping": "PUT",
    "DeleteMapping": "DELETE",
    "PatchMapping": "PATCH",
}
SPRING_MAPPING_RE = re.compile(
    r"@(GetMapping|PostMapping|PutMapping|DeleteMapping|PatchMapping|RequestMapping)\b"
)
SPRING_CLASS_RE = re.compile(r"\b(?:class|interface|record|enum)\s+([A-Za-z_]\w*)")


def _strip_java_comments(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    quote = ""
    in_line = False
    in_block = False
    while i < n:
        if in_line:
            if text[i] == "\n":
                in_line = False
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if in_block:
            if text.startswith("*/", i):
                in_block = False
                out.append("  ")
                i += 2
            else:
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            continue
        if quote:
            out.append(text[i])
            if text[i] == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if text[i] == quote:
                quote = ""
            i += 1
            continue
        if text.startswith("//", i):
            in_line = True
            out.append("  ")
            i += 2
            continue
        if text.startswith("/*", i):
            in_block = True
            out.append("  ")
            i += 2
            continue
        if text[i] in "'\"":
            quote = text[i]
        out.append(text[i])
        i += 1
    return "".join(out)


def _quoted(raw: str) -> list[str]:
    return [m.group(1) for m in re.finditer(r"[\"']([^\"']*)[\"']", raw)]


def _spring_paths(args: str) -> list[str]:
    m = re.search(r"(?:value|path)\s*=\s*(\{[^}]*\}|[\"'][^\"']*[\"'])", args)
    if m:
        return _quoted(m.group(1)) or [""]
    s = args.lstrip()
    if s.startswith(("\"", "'", "{")):
        return _quoted(s) or [""]
    return [""]


def _spring_verbs(name: str, args: str) -> list[str]:
    if name in SPRING_VERB_ANN:
        return [SPRING_VERB_ANN[name]]
    verbs = re.findall(r"RequestMethod\.([A-Z]+)", args)
    return verbs or ["ANY"]


def _spring_join(base: str, path: str) -> str:
    b, p = base.strip(), path.strip()
    if not b:
        out = p or "/"
    elif not p:
        out = b
    else:
        out = b.rstrip("/") + "/" + p.lstrip("/")
    return out if out.startswith("/") else "/" + out


def _spring_mappings(anno: str) -> list[tuple[str, str]]:
    """annotation 文本 → [(path, verb)]；支持 @@GetMapping 与 @RequestMapping。"""
    out: list[tuple[str, str]] = []
    for m in SPRING_MAPPING_RE.finditer(anno):
        name = m.group(1)
        start = m.end()
        # 取该注解的括号参数（不处理嵌套，Spring 映射参数没有嵌套括号）
        p = anno.find("(", start)
        if p < 0:
            args = ""
        else:
            q = anno.find(")", p + 1)
            args = anno[p + 1:q] if q >= 0 else anno[p + 1:]
        for path in _spring_paths(args):
            for verb in _spring_verbs(name, args):
                out.append((path, verb))
    return out


def extract_java_routes(root: Path, f: Path, raw: str) -> list[dict]:
    """Spring `@RestController` + `@*Mapping` → api items（框架知识合法落点）。

    类级 `@RequestMapping` 作为 base path；方法级注解组合。`@RequestMapping` 未声明
    动词时记 `ANY`（不猜成 GET/POST）。只有 `@RestController` / `@Controller` 类才收。
    """
    rel = f.relative_to(root).as_posix()
    text = _strip_java_comments(raw)
    lines = text.splitlines()
    pending: list[tuple[str, int]] = []
    class_base = [""]
    is_controller = False
    items: list[dict] = []

    for lineno, line in enumerate(lines, 1):
        s = line.strip()
        if not s:
            continue
        if s.startswith("@"):
            pending.append((s, lineno))
            continue
        if SPRING_CLASS_RE.search(s):
            ann = "\n".join(a for a, _ in pending)
            is_controller = bool(re.search(r"@(RestController|Controller)\b", ann))
            # 类级只取 @RequestMapping 的路径；@GetMapping 出现在类上不合法，忽略
            class_base = [p for p, _ in _spring_mappings(ann)] or [""]
            pending = []
            continue
        if pending and "(" in s:
            ann = "\n".join(a for a, _ in pending)
            if is_controller:
                for path, verb in _spring_mappings(ann):
                    for base in class_base:
                        items.append({
                            "method": verb,
                            "path": _spring_join(base, path),
                            "summary": None,
                            "source_module": rel,
                            "source_file": f"{rel}:{pending[0][1]}",
                        })
            pending = []
            continue
        if pending and (";" in s or "}" in s):
            pending = []
    return items



GO_METHOD_RE = re.compile(
    r"\b(?P<recv>[\w.]+)\.(?P<verb>GET|POST|PUT|DELETE|PATCH|OPTIONS|HEAD|Any|Get|Post|Put|Delete|Patch|Options|Head)"
    r"\s*\(\s*\"(?P<path>[^\"]*)\""
)
GO_HANDLE_RE = re.compile(
    r"\b(?:http|mux|router|r)\.(?:HandleFunc|Handle)\s*\(\s*\""
    r"((?:(?:GET|POST|PUT|DELETE|PATCH|OPTIONS|HEAD)\s+)?[^\"]+)\""
)
# 组声明：`x := base.Group("字面量"[, ...])`。参数可能是多行 / 复合字面量，
# 所以不在这里吃参数——先只认「哪个名字由哪个 base 建出来」，参数另用配对扫描取。
GO_GROUP_ASSIGN_RE = re.compile(
    r"(?P<lhs>[\w.]+)\s*:?=\s*(?P<base>[\w.]+)\.Group\s*\(")
GO_GROUP_ANY_RE = re.compile(r"(?P<recv>[\w.]+)\.Group\s*\(")
GO_FUNC_START_RE = re.compile(r"^func\b")


def _balanced_paren(text: str, open_idx: int) -> int:
    """从 `(` 位置起找配对的 `)`，跳过字符串 / 反引号 / 行注释。

    返回 `)` 的下标；找不到返回 -1。跨行是常态（Go 里 Group 参数换行很常见）。
    """
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif ch == "`":
            i += 1
            while i < n and text[i] != "`":
                i += 1
        elif text.startswith("//", i):
            nl = text.find("\n", i)
            i = n if nl < 0 else nl
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _first_arg_literal(args: str) -> str | None:
    """取 Group(...) 参数里的首个字面量；不是纯字面量返回 None（定不了就不猜）。"""
    first = args.split(",", 1)[0].strip()
    m = re.fullmatch(r'"([^"\\]*)"', first)
    return m.group(1) if m else None


def _join_route(prefix: str, path: str) -> str:
    parts = [p.strip("/") for p in (prefix, path) if p and p.strip("/")]
    return "/" + "/".join(parts) if parts else "/"


def _go_scopes(text: str) -> list[tuple[int, int]]:
    """粗分函数作用域：顶格 `func` 到下一个顶格 `func`（或文末）。

    只用来**隔离同名组变量**——不追求精确的 AST 边界。副作用是「花括号数错位」
    也不会跨函数传染（每个作用域独立结算）。
    """
    starts = [m.start() for m in re.finditer(r"(?m)^func\b", text)]
    if not starts:
        return [(0, len(text))]
    bounds = [(starts[i], starts[i + 1] if i + 1 < len(starts) else len(text))
              for i in range(len(starts))]
    return bounds


# 只锚定「接收者 + 函数名 + 参数表起点」，参数表内容由 `_balanced_paren` 配对扫描取——
# 用 `[^)]*` 会在形参含函数类型（`mw func(int) error`）时于首个 `)` 处截断，
# 后面的组参数认不出来，半截路径就被当完整路径发出去（评审 A-2 实测）。
# 接收者与泛型参数一并吃下：漏掉任何一个，这个函数就进不了定义表，它作用域里的组参数
# 就不被认识，组内相对路径同样会被当完整路径发出。
GO_FUNC_DEF_RE = re.compile(
    r"(?m)^func\s+(?:\((?P<recv>[^)]*)\)\s*)?(?P<name>\w+)\s*(?:\[[^\]\n]*\])?\s*\(")


def _blank_go_strings(text: str) -> str:
    """把 Go 字符串 / 反引号字面量的内容替换成空格（长度不变，偏移不变）。"""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    out[i] = " "
                    i += 1
                    if i < n:
                        out[i] = " "
                        i += 1
                    continue
                out[i] = " "
                i += 1
            i += 1
        elif ch == "`":
            i += 1
            while i < n and text[i] != "`":
                if text[i] != "\n":
                    out[i] = " "
                i += 1
            i += 1
        elif ch == "'":
            # Go rune 字面量（如 `'"'` / `` '`' `` / `'\''`）：内容一并抹空（长度/偏移不变），
            # 否则其中的引号会被 `_balanced_paren` 误当字符串起点（评审 R1 / Minor-5）。
            i += 1
            while i < n and text[i] != "'" and text[i] != "\n":
                if text[i] == "\\":
                    out[i] = " "
                    i += 1
                    if i < n and text[i] != "\n":
                        out[i] = " "
                        i += 1
                    continue
                out[i] = " "
                i += 1
            if i < n and text[i] == "'":
                i += 1
        else:
            i += 1
    return "".join(out)


def _split_go_args(src: str) -> list[str]:
    """按顶层逗号切实参 / 形参，括号里的逗号不切。

    形参位与实参位必须用同一把尺子量：`f(mw func(int, int) error, g *gin.RouterGroup)` 的
    `g` 在第 1 段，朴素按逗号切会把它顶到第 2 段，调用点的实参就对不上位。
    """
    out: list[str] = []
    depth = 0
    cur: list[str] = []
    for ch in src:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        out.append(tail)
    return [seg for seg in out if seg]


def _go_group_params(params: str) -> list[tuple[int, str]]:
    """函数签名里类型像路由组的参数 → `[(段位置, 名字)]`。

    **位置必须保留**（评审 A-1）：`func mount(parent, api *gin.RouterGroup)` 里两个名字
    共享一个类型，只按出现顺序枚举会让实参错位（实测把 `v2` 的前缀当成 `parent` 的）。
    这类「多名字共享一个类型」由 `_shared_group_params` 标出，一律不参与继承。
    """
    out: list[tuple[int, str]] = []
    for idx, seg in enumerate(_split_go_args(params)):
        if not (_GO_GROUP_TYPE_RE.search(seg)):
            continue
        head = seg.split("*")[0].strip()
        if re.fullmatch(r"\w+", head):
            out.append((idx, head))
    return out


_GO_GROUP_TYPE_RE = re.compile(r"\*?\w*\.?(?:RouterGroup|IRouter|Group)\b")


def _shared_group_params(params: str) -> set[str]:
    """同一类型声明里出现多个名字（`a, b *gin.RouterGroup`）⇒ 这些名字不参与继承。

    判定：某段带组类型，且它前面紧邻若干「裸名字」段（`a, b *T` 被逗号切开后
    `a` 与 `b *T` 分属两段）。
    """
    parts = _split_go_args(params)
    out: set[str] = set()
    for i, seg in enumerate(parts):
        if not _GO_GROUP_TYPE_RE.search(seg):
            continue
        names: list[str] = []
        j = i - 1
        while j >= 0 and re.fullmatch(r"\w+", parts[j]):
            names.insert(0, parts[j])
            j -= 1
        head = seg.split("*")[0].strip()
        if re.fullmatch(r"\w+", head):
            names.append(head)
        if len(names) > 1:
            out.update(names)
    return out


def _derive_scope(text: str, start: int, end: int, seed: dict[str, str],
                  group_params: set[str] | None = None,
                  shared_params: set[str] | None = None,
                  excluded_params: set[str] | None = None) -> tuple[dict[str, str], set[str], set[str]]:
    """在给定作用域内推「组变量 → 前缀」。

    `seed` = 入口组参数已知的前缀；`group_params` = 本函数签名里的组类型参数名
    （它们解析不出前缀时**不可知**，不能当成「无前缀」）；`shared_params` =
    多名字共享一个类型的参数（位置不可靠，一律不可知）；`excluded_params` =
    可证明零调用点的组类型参数名（按未挂载排除，及其派生变量一并排除；
    `unknown` 优先级严格高于 `excluded`）。
    """
    group_params = group_params or set()
    shared_params = shared_params or set()
    known: dict[str, str] = dict(seed)
    excluded_candidates = set(excluded_params or ())
    # 零调用点的函数里，共享类型参数的「位置不可靠」不再有意义 ⇒ 随其他组参数一并排除；
    # 有调用点时 shared_params 仍一律不可知（位置不可靠，不猜）。
    unknown: set[str] = set(shared_params) - excluded_candidates
    excluded: set[str] = excluded_candidates - unknown - set(known)
    excluded_lhs: set[str] = set(excluded)
    non_excluded_lhs: set[str] = set()
    local: dict[str, set[str]] = {}
    # 纯别名 `alias := g`（含本地组变量别名）：在抹空字符串/注释的副本上识别，
    # 防止 raw string 里伪造一行 `x := g` 影响真实前缀（复审 F-05）。
    alias_re = re.compile(r"(?m)(?P<lhs>\w+)\s*:?=\s*(?P<rhs>\w+)\s*(?=;|$)")
    alias_map: dict[str, str] = {}
    for m in alias_re.finditer(_blank_go_strings(text[start:end])):
        lhs, rhs = m.group("lhs"), m.group("rhs")
        if lhs != rhs and "." not in lhs and lhs not in alias_map:
            alias_map[lhs] = rhs

    def _canon(name: str) -> str:
        seen: set[str] = set()
        cur = name
        while cur in alias_map and cur not in seen:
            seen.add(cur)
            cur = alias_map[cur]
        return cur

    for m in GO_GROUP_ASSIGN_RE.finditer(text, start, end):
        lhs, base = m.group("lhs"), m.group("base")
        base = _canon(base)
        open_idx = m.end() - 1
        close_idx = _balanced_paren(text, open_idx)
        if close_idx < 0:
            unknown.add(lhs)
            non_excluded_lhs.add(lhs)
            continue
        literal = _first_arg_literal(text[open_idx + 1:close_idx])
        if "." in lhs:
            # `s.g = r.Group("/api")`：字段不是本地别名，任何 `s.g.GET` 都定不了
            unknown.add(lhs.rsplit(".", 1)[-1])
            unknown.add(lhs)
            non_excluded_lhs.add(lhs)
            continue
        if base in excluded and base not in unknown and base not in non_excluded_lhs:
            # 零调用点组参数的派生组一并排除，绝不产出半截路径；若同一变量名之前
            # 已有非排除来源，则混源不可定，提升为 unknown（skipped）。
            if lhs in non_excluded_lhs:
                unknown.add(lhs)
            else:
                excluded.add(lhs)
                excluded_lhs.add(lhs)
            continue
        non_excluded_lhs.add(lhs)
        # 无论赋值先后顺序，同一变量同时沾染排除与非排除来源 ⇒ 提升为 unknown（评审 R2 / REV-95-01）
        if lhs in excluded_lhs:
            unknown.add(lhs)
        base_values = local.get(base)
        base_prefix = (next(iter(base_values)) if base_values and len(base_values) == 1
                       else known.get(base))
        # base 不可知（含「组类型参数但解析不出前缀」）⇒ 派生变量也不可知。
        # 不传染的话 `addon := g.Group("/addon")` 会拿到裸 `/addon`，把半截路径当完整路径发出去。
        # 注意：`r` 这类引擎根**不在** group_params 里，`base_prefix` 为 None 是合法的「无前缀」。
        if base in unknown or (base in group_params and base_prefix is None):
            literal = None
        if literal is None:
            local.setdefault(lhs, set())
            unknown.add(lhs)
            continue
        value = _join_route(base_prefix or "", literal)
        local.setdefault(lhs, set()).add(value)
    for name, values in local.items():
        if len(values) == 1 and name not in unknown:
            known[name] = next(iter(values))
        else:
            known.pop(name, None)
            unknown.add(name)
    # 纯别名沿用被别名变量的归属（排除 / 不可知 / 已知前缀），防止死函数别名漏出路径
    # 或本地组别名漏掉前缀（复审 F-01 / F-03）。迭代到不动点覆盖链式别名。
    aliases = list(alias_map.items())
    for _ in range(len(aliases) + 1):
        changed = False
        for lhs, rhs in aliases:
            if rhs in excluded and rhs not in unknown and rhs not in non_excluded_lhs:
                if lhs in non_excluded_lhs or lhs in known:
                    if lhs not in unknown:
                        unknown.add(lhs)
                        changed = True
                elif lhs not in excluded:
                    excluded.add(lhs)
                    excluded_lhs.add(lhs)
                    changed = True
            elif rhs in unknown or (rhs in group_params and rhs not in known):
                if lhs not in unknown:
                    unknown.add(lhs)
                    non_excluded_lhs.add(lhs)
                    changed = True
            elif rhs in known:
                if lhs in excluded_lhs:
                    if lhs not in unknown:
                        unknown.add(lhs)
                        non_excluded_lhs.add(lhs)
                        changed = True
                elif lhs not in unknown:
                    val = known[rhs]
                    if lhs in known:
                        if known[lhs] != val:
                            known.pop(lhs, None)
                            unknown.add(lhs)
                            non_excluded_lhs.add(lhs)
                            changed = True
                    else:
                        known[lhs] = val
                        changed = True
        if not changed:
            break
    excluded -= (unknown | non_excluded_lhs | set(known))
    for name in excluded:
        known.pop(name, None)
    return known, unknown, excluded


class _GoDef(NamedTuple):
    """一个顶层函数定义。`recv` = 接收者基类型（普通函数为空串）。"""
    start: int
    name: str
    recv: str
    params: list[tuple[int, str]]    # 组类型参数 (段位置, 名字)
    shared: set[str]                 # 多名字共享一个类型的参数名（位置不可靠）
    param_types: dict[str, str]      # 本地简单类型的形参名 → 基类型


def _go_base_type(token: str) -> str:
    """`*pkg.T[P]` → `T`：接收者只比对基类型（值 / 指针接收者的方法可互调，泛型实参不改变它）。"""
    return token.strip().lstrip("*").rsplit(".", 1)[-1].split("[", 1)[0]


def _go_param_types(params: str) -> dict[str, str]:
    """形参里「单个名字 + 本地简单类型」的参数 → `{名字: 基类型}`（`h *Handler`、`h Handler`）。

    限定名（`ext.Handler`）、复合类型、多名字共享一个类型的段不收——读不出就不参与推断。
    """
    out: dict[str, str] = {}
    for seg in _split_go_args(params):
        m = re.fullmatch(r"(\w+)\s+\*?(\w+)", seg)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def _go_return_types(text: str, close_idx: int) -> list[str | None]:
    """返回类型里各返回值的本地基类型；读不出（限定名 / 复合类型 / 没有同行函数体）记 `None`。"""
    if close_idx < 0:
        return []
    brace = text.find("{", close_idx + 1)
    newline = text.find("\n", close_idx + 1)
    if brace < 0 or 0 <= newline < brace:
        return []
    raw = text[close_idx + 1:brace].strip()
    toks = raw[1:raw.rfind(")")].split(",") if raw.startswith("(") else [raw]
    out: list = []
    for tok in toks:
        m = re.fullmatch(r"\*?(\w+)", tok.split()[-1] if tok.split() else "")
        out.append(m.group(1) if m else None)
    return out


# 变量声明里能静态读出基类型的写法（接收者类型推断只认这些）：
#   `h := &Handler{…}` / `h := Handler{…}` / `h := new(Handler)` / `h := NewHandler(…)`
# 其余一切赋值（`h := x.Method(…)` / range 变量 / 类型断言 …）只登记「此名字在本作用域被赋过值」。
_GO_VAR_DECL_RE = re.compile(
    r"(?<![\w.])(?P<names>\w+(?:\s*,\s*\w+)*)\s*(?::=|=(?!=))"
    r"(?:\s*&\s*(?P<addr>\w+)\s*(?:\[[^\]\n]*\])?\s*\{"
    r"|\s*(?P<value>\w+)\s*(?:\[[^\]\n]*\])?\s*\{"
    r"|\s*new\s*\(\s*(?P<new>\w+)\s*\)"
    r"|\s*(?P<call>\w+)\s*(?:\[[^\]\n]*\])?\s*\()?")
# `var h *Handler` / `var h Handler = …`：类型写在名字后面
_GO_VAR_TYPED_RE = re.compile(r"(?m)^[ \t]*var[ \t]+(?P<name>\w+)[ \t]+\*?(?P<type>\w+)")
# 包级 `var ( … )` 块里不带 `var` 关键字的条目：`h *Handler`
_GO_VAR_BLOCK_OPEN_RE = re.compile(r"(?m)^var[ \t]*\(")
_GO_VAR_BLOCK_CLOSE_RE = re.compile(r"(?m)^\)")
_GO_VAR_BLOCK_ENTRY_RE = re.compile(r"(?m)^[ \t]+(?P<name>\w+)[ \t]+\*?(?P<type>\w+)[ \t]*$")


def _go_receiver_types(call_text: str, bounds: list[tuple[int, int]], scope_def: dict[int, _GoDef],
                       ctor_ret: dict[str, list[str | None]]):
    """返回 `resolve(变量名, 作用域起点) → 接收者基类型 | None`（None = 读不出，不猜）。

    查找顺序：本函数的形参类型 → 本作用域内的声明 → 包级 `var`。本作用域内被赋过值但
    读不出类型的名字**不落回包级**（它遮蔽了同名的包级变量）；同一名字读出多个类型 ⇒ None。
    """
    scope_end = dict(bounds)
    scope_cache: dict = {}
    package: list = []

    def _decls(start: int, end: int):
        types: dict = {}
        unreadable: set = set()

        def add(name: str, typ) -> None:
            if typ:
                types.setdefault(name, set()).add(typ)
            else:
                unreadable.add(name)

        for m in _GO_VAR_TYPED_RE.finditer(call_text, start, end):
            add(m.group("name"), m.group("type"))
        for m in _GO_VAR_DECL_RE.finditer(call_text, start, end):
            names = [n.strip() for n in m.group("names").split(",")]
            literal = m.group("addr") or m.group("value") or m.group("new")
            if literal:
                if len(names) == 1:
                    add(names[0], literal)
                else:
                    unreadable.update(names)
            elif m.group("call"):
                rets = ctor_ret.get(m.group("call"))
                if rets and len(rets) == len(names):
                    for name, typ in zip(names, rets):
                        add(name, typ)
                else:
                    unreadable.update(names)
            else:
                unreadable.update(names)
        return types, unreadable

    def _package():
        """包级声明。证据面是多文件拼起来的，所以**每个文件**都只扫「它自己第一个顶层
        `func` 之前」——只扫拼包后的第一个 `func` 之前，等于只有字母序第一个文件的包级
        变量可见，其余文件里声明的接收者变量全被读成不可知。"""
        if not package:
            types: dict = {}
            unreadable: set = set()
            file_starts = [m.start() for m in _GO_FILE_HEAD_RE.finditer(call_text)]
            file_starts = sorted({0, *file_starts})
            for idx, fstart in enumerate(file_starts):
                head_end = next(
                    (s for s, _e in bounds if s > fstart), len(call_text))
                f_types, f_unreadable = _decls(fstart, head_end)
                for name, vals in f_types.items():
                    types.setdefault(name, set()).update(vals)
                unreadable |= f_unreadable
                for opener in _GO_VAR_BLOCK_OPEN_RE.finditer(call_text, fstart, head_end):
                    closer = _GO_VAR_BLOCK_CLOSE_RE.search(call_text, opener.end(), head_end)
                    block_end = closer.start() if closer else head_end
                    for m in _GO_VAR_BLOCK_ENTRY_RE.finditer(call_text, opener.end(), block_end):
                        types.setdefault(m.group("name"), set()).add(m.group("type"))
            package.append((types, unreadable))
        return package[0]

    def resolve(name: str, scope_start: int):
        if scope_start < 0 or scope_start not in scope_end:
            hit = _package()[0].get(name)
            return (next(iter(hit)) if len(hit) == 1 else None) if hit else None
        d = scope_def.get(scope_start)
        if d and name in d.param_types:
            return d.param_types[name]
        if scope_start not in scope_cache:
            scope_cache[scope_start] = _decls(scope_start, scope_end[scope_start])
        types, unreadable = scope_cache[scope_start]
        # 读不出优先于读得出：`u := &A{}` 之后再 `u = x.Pick()`，`u` 可能已经是别的类型，
        # 沿用先前那个类型就会给 `u` 的调用点套上错的前缀，产出运行期根本不存在的完整路径。
        if name in unreadable:
            return None
        hit = types.get(name)
        if hit:
            return next(iter(hit)) if len(hit) == 1 else None
        hit = _package()[0].get(name)
        return (next(iter(hit)) if len(hit) == 1 else None) if hit else None

    return resolve


_GO_INTERFACE_OPEN_RE = re.compile(r"\binterface\s*(?:\[[^\]\n]*\]\s*)?\{")


def _blank_go_interfaces(text: str) -> str:
    """把 `interface { ... }` 花括号体内容替换为空格（保留长度与偏移），
    防止接口方法签名 `RegisterRoutes(*gin.RouterGroup)` 被误认成调用点。"""
    out = list(text)
    n = len(text)
    for m in _GO_INTERFACE_OPEN_RE.finditer(text):
        i = m.end() - 1
        depth = 0
        while i < n:
            ch = text[i]
            if ch == "{":
                depth += 1
                if depth > 1:
                    out[i] = " "
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    break
                out[i] = " "
            elif ch != "\n" and depth >= 1:
                out[i] = " "
            i += 1
    return "".join(out)


def _go_group_prefixes(text: str) -> tuple[list[tuple[int, int, dict[str, str], set[str], dict[str, tuple[str, str]]]], set[str]]:
    """按函数作用域扫出「组变量 → 前缀」，并追一层跨函数传参。

    返回 `(scopes, unknowable_global)`，每个 scope =
    `(start, end, known, unknowable, excluded_map)`，其中 `excluded_map` 映射
    「同包无任何调用点且无函数/方法值引用的组变量 → (接收者类型, 函数名)」。
    **必须按作用域分开**（评审 A-2 实测）：同名组变量在两个函数里各指不同前缀时，
    一张文件级表会让后者覆盖前者，两处注册都被套成同一个前缀（实测 `/b/x` 出现两次）。

    **跨函数传参**（2026-12-15 残留 ③）：`api := r.Group("/api/v1"); RegisterRoutes(api)`
    之后，`RegisterRoutes` 的组参数 `g` 继承调用点的前缀。追一层：
    - 全部调用点给出**同一个**已知前缀 ⇒ 参数取该前缀；
    - 调用点前缀不一致 / 有任何一个调用点定不出来 / 点分或表达式接收者调用 / 嵌入结构体
      调用 / 函数值引用 ⇒ 参数不可知（留 `skipped`）；
    - 同包全文本无任何调用点或引用 ⇒ 标入 `excluded_map`（后续还须过 B3/B4 外包与遮蔽检查）。

    **定义按 `(接收者类型, 函数名)` 登记，调用点按接收者类型归因**（issue #94）：Go 里每个
    handler 类型都可以有一个同名的 `RegisterRoutes`，它们是不同的函数，各自把组参数认进
    自己的作用域。方法调用 `h.RegisterRoutes(api)` 只归给「`h` 的类型 + 同名」那一个定义；
    `h` 的类型只认能静态读出的写法（见 `_go_receiver_types`），读不出或命中未定义该方法的
    接收者类型（嵌入/别名）⇒ 同名方法组参数一律不可知。普通调用 `f(api)` 只归普通函数，
    方法调用只归方法。

    其余规则：
    - 接收者含 `.`（`s.g`）一律不记别名、一律不可知；
    - 同一作用域内同一名字对应过多个不同前缀 ⇒ 不可知；
    - 参数不是纯字面量（跨行 / 复合字面量 / 变量）⇒ 不可知，**不得回退成原样产出**。
    """
    bounds = _go_scopes(text)
    # 调用点扫描用「字符串抹空副本」（评审 A-6）：`msg := "remember: f(api)"` 里的
    # `f(api)` 不是调用点，不抹空会凭空继承出一个前缀。
    call_text = _blank_go_strings(text)
    scan_text = _blank_go_interfaces(call_text)
    # 包证据面文件分隔行（`// atlas:go-package-file <rel>`）不是源码：在扫描副本里抹空，
    # 防止文件名与函数名同名时被 B2 值引用扫描误当引用（评审 Minor-4）；call_text 保留
    # 分隔行供 `_package()` 定位各文件包级声明起点。
    scan_text = _GO_FILE_HEAD_LINE_RE.sub(
        lambda m: " " * (m.end() - m.start()), scan_text)
    # 函数定义按 (接收者类型, 函数名) 登记：同名方法是不同函数，谁也不覆盖谁。
    # 形参表用配对扫描取（A-2），组参数带**段位置**（A-1）。
    scope_def: dict[int, _GoDef] = {}
    group_defs: dict[tuple[str, str], _GoDef] = {}
    ctor_ret: dict[str, list] = {}
    def_headers: list[tuple[int, int]] = []
    for m in GO_FUNC_DEF_RE.finditer(text):
        recv_raw = (m.group("recv") or "").strip()
        recv = _go_base_type(recv_raw.split()[-1]) if recv_raw else ""
        open_idx = m.end() - 1
        close_idx = _balanced_paren(text, open_idx)
        # 形参表都取不出来 ⇒ 这个函数整段不可信，不参与继承
        params_raw = text[open_idx + 1:close_idx] if close_idx >= 0 else ""
        d = _GoDef(start=m.start(), name=m.group("name"), recv=recv,
                   params=_go_group_params(params_raw),
                   shared=_shared_group_params(params_raw),
                   param_types=_go_param_types(params_raw))
        scope_def[d.start] = d
        group_defs.setdefault((recv, d.name), d)
        if not recv:
            rets = _go_return_types(text, close_idx)
            if rets:
                ctor_ret[d.name] = rets
        def_headers.append((m.start(), close_idx + 1 if close_idx >= 0 else m.end()))

    def _gparams_at(offset: int) -> tuple[set[str], set[str]]:
        """该作用域里的组参数名（含共享类型那些）。"""
        d = scope_def.get(offset)
        return ({n for _i, n in d.params}, set(d.shared)) if d else (set(), set())

    # 第一轮：入口参数为空
    first: dict[int, tuple[dict[str, str], set[str], set[str]]] = {}
    for s, e in bounds:
        gnames, gshared = _gparams_at(s)
        first[s] = _derive_scope(text, s, e, {}, gnames, gshared)

    # 收集调用点 → 每个定义、每个 (段位置) 的前缀候选。
    # 只找「带组类型参数的函数」的调用点：其余调用对前缀没有贡献，逐个匹配只是白烧时间
    # （生成的 SDK client 一个文件就有上万个调用点，issue #94）。
    wanted = sorted({d.name for d in group_defs.values() if d.params}, key=len, reverse=True)
    candidates: dict[tuple, set[str]] = {}
    unresolved: set = set()
    seen_defs: set[tuple[str, str]] = set()
    if wanted:
        fn_alt = "|".join(re.escape(n) for n in wanted)
        call_re = re.compile(
            r"(?:(?P<prefix_dot>\.)\s*(?P<recv1>\w+)\s*\.\s*"
            r"|(?P<expr_dot>\.)\s*"
            r"|(?<![\w.])(?:(?P<recv2>\w+)\s*\.\s*)?)"
            r"(?P<fn>%s)\s*(?:\[[^\]\n]*\])?\s*\(" % fn_alt)
        val_ref_re = re.compile(
            r"(?:(?P<prefix_dot>\.)\s*(?P<recv1>\w+)\s*\.\s*"
            r"|(?P<expr_dot>\.)\s*"
            r"|(?<![\w.])(?:(?P<recv2>\w+)\s*\.\s*)?)"
            r"(?P<fn>%s)\b(?!\s*(?:\[[^\]\n]*\])?\s*\()" % fn_alt)
        recv_type = _go_receiver_types(call_text, bounds, scope_def, ctor_ret)
        # 定义区间按起点排序 + 二分：逐个 `any(...)` 是 O(定义数 × 调用点数)，生成的 SDK
        # 一个包就有上万定义与调用点，二次方会把整次导出拖到分钟级。
        header_starts = sorted(a for a, _b in def_headers)
        header_spans = sorted(def_headers)
        bounds_starts = [s for s, _e in bounds]

        def _in_header(pos: int) -> bool:
            idx = bisect.bisect_right(header_starts, pos) - 1
            return idx >= 0 and header_spans[idx][0] <= pos < header_spans[idx][1]

        def _scope_for_pos(pos: int) -> tuple[int, dict[str, str], set[str]]:
            idx = bisect.bisect_right(bounds_starts, pos) - 1
            if idx >= 0 and bounds[idx][0] <= pos < bounds[idx][1]:
                st = bounds[idx][0]
                k, u, _ex = first[st]
                return st, k, u
            return -1, {}, set()

        def _mark_fn_unresolved(fn_name: str, *, include_plain: bool) -> None:
            for (d_recv, d_name), other in group_defs.items():
                if d_name == fn_name and (d_recv or include_plain) and other.params:
                    seen_defs.add((d_recv, d_name))
                    for seg_idx, _pname in other.params:
                        unresolved.add(((d_recv, d_name), seg_idx))

        # 扫整份 scan_text（含首个 `^func` 之前的包级初始化区，F-02）
        for m in call_re.finditer(scan_text):
            fn_pos = m.start("fn")
            if _in_header(fn_pos):
                continue
            fn = m.group("fn")
            is_dotted = bool(m.group("prefix_dot") or m.group("expr_dot"))
            if is_dotted:
                _mark_fn_unresolved(fn, include_plain=True)
                continue
            recv = m.group("recv2")
            scope_start, known, unknown = _scope_for_pos(fn_pos)
            if recv is None:
                d = group_defs.get(("", fn))
            else:
                # 方法调用只归给「接收者的类型 + 同名」那一个定义。类型读不出或命中未定义
                # 该方法的接收者类型（嵌入 / 别名，F-01）⇒ 这个调用点可能落在任何同名方法上，
                # 同名定义的组参数一律不可知。
                typ = recv_type(recv, scope_start)
                d = group_defs.get((typ, fn)) if typ else None
                if d is None:
                    _mark_fn_unresolved(fn, include_plain=False)
                    continue
            if d is None or not d.params:
                continue
            seen_defs.add((d.recv, d.name))
            open_idx = m.end() - 1
            close_idx = _balanced_paren(scan_text, open_idx)
            if close_idx < 0:
                for seg_idx, _pname in d.params:
                    unresolved.add(((d.recv, d.name), seg_idx))
                continue
            args = _split_go_args(scan_text[open_idx + 1:close_idx])
            for seg_idx, pname in d.params:
                key = ((d.recv, d.name), seg_idx)
                if pname in d.shared:
                    # 共享类型（`a, b *gin.RouterGroup`）：位置不可靠，一律不可知
                    unresolved.add(key)
                    continue
                if seg_idx >= len(args):
                    unresolved.add(key)
                    continue
                arg = args[seg_idx]
                if not re.fullmatch(r"\w+", arg):
                    unresolved.add(key)
                    continue
                pre = known.get(arg)
                if pre is None or arg in unknown:
                    unresolved.add(key)
                else:
                    candidates.setdefault(key, set()).add(pre)

        # B2：同包全文本函数/方法值引用（如 `mount(h.RegisterRoutes)` / `var _ = mount(RegisterRoutes)`）
        for m in val_ref_re.finditer(scan_text):
            fn_pos = m.start("fn")
            if _in_header(fn_pos):
                continue
            fn = m.group("fn")
            if m.group("prefix_dot") or m.group("expr_dot"):
                _mark_fn_unresolved(fn, include_plain=True)
                continue
            recv = m.group("recv2")
            if recv is None:
                d = group_defs.get(("", fn))
                if d and d.params:
                    seen_defs.add(("", fn))
                    for seg_idx, _pname in d.params:
                        unresolved.add((("", fn), seg_idx))
            else:
                scope_start, _, _ = _scope_for_pos(fn_pos)
                typ = recv_type(recv, scope_start)
                d = group_defs.get((typ, fn)) if typ else None
                if d is None:
                    _mark_fn_unresolved(fn, include_plain=False)
                elif d.params:
                    seen_defs.add((d.recv, d.name))
                    for seg_idx, _pname in d.params:
                        unresolved.add(((d.recv, d.name), seg_idx))

    # 第二轮：把可确定的前缀注入对应函数作用域；同包零调用点且零引用的组参数进 excluded_params
    seeds: dict[int, dict[str, str]] = {}
    for ((recv, fname), seg_idx), values in candidates.items():
        if len(values) != 1 or ((recv, fname), seg_idx) in unresolved:
            continue
        d = group_defs[(recv, fname)]
        pname = next((n for i, n in d.params if i == seg_idx), None)
        if pname is not None:
            seeds.setdefault(d.start, {})[pname] = next(iter(values))
    scope_excluded: dict[int, tuple[set[str], tuple[str, str]]] = {}
    for d in group_defs.values():
        if d.params and (d.recv, d.name) not in seen_defs:
            scope_excluded[d.start] = (
                {pname for _i, pname in d.params} | d.shared, (d.recv, d.name))
    scopes: list[tuple[int, int, dict[str, str], set[str], dict[str, tuple[str, str]]]] = []
    for start, end in bounds:
        seed = seeds.get(start, {})
        gnames, gshared = _gparams_at(start)
        ex_names, ex_origin = scope_excluded.get(start, (set(), None))
        if seed or ex_names:
            known, unknown, excluded_set = _derive_scope(
                text, start, end, seed, gnames, gshared, ex_names)
        else:
            known, unknown, excluded_set = first[start]
        # 组类型参数：既未解析出来也不在 excluded ⇒ 必须算不可知（否则会被当成无前缀）
        for pname in gnames:
            if pname not in known and pname not in excluded_set:
                unknown.add(pname)
        unknown |= (gshared - excluded_set)
        excluded_map = {v: ex_origin for v in excluded_set} if ex_origin is not None else {}
        scopes.append((start, end, known, unknown, excluded_map))
    pkg_unknown = set().union(*(u for _s, _e, _k, u, _ex in scopes)) if scopes else set()
    return scopes, pkg_unknown


def _scope_span_at(scopes, offset: int):
    for start, end, known, unknown, excluded_map in scopes:
        if start <= offset < end:
            return start, end, known, unknown, excluded_map
    return 0, 0, {}, set(), {}


def _scope_has_group_call(text: str, start: int, end: int, recv: str, scopes) -> bool:
    """检查当前作用域内是否存在 `<recv>.Group(...)` 调用，用于区分组根 `""` 与非路由 `.Get("")`。"""
    if end <= start:
        span_end = scopes[0][0] if scopes else len(text)
        snippet = _blank_go_strings(text[:span_end])
    else:
        snippet = _blank_go_strings(text[start:end])
    return bool(re.search(rf"(?<![\w.]){re.escape(recv)}\.Group\s*\(", snippet))


def _local_group_recv_in_text(text: str, offset: int, recv: str, key: str) -> bool:
    """超限文件未并入包级证据面时，只在当前函数局部判断 `recv` 是否为路由组接收者。"""
    bounds = _go_scopes(text)
    ls, le = next(((s, e) for s, e in bounds if s <= offset < e), (0, len(text)))
    snippet = _blank_go_strings(text[ls:le])
    if re.search(rf"(?<![\w.]){re.escape(recv)}\.Group\s*\(", snippet):
        return True
    if re.search(rf"\b{re.escape(key)}\s*:?=\s*[\w.]+\.Group\s*\(", snippet):
        return True
    m_def = GO_FUNC_DEF_RE.match(text, ls)
    if m_def:
        close_idx = _balanced_paren(text, m_def.end() - 1)
        params_raw = text[m_def.end():close_idx] if close_idx >= 0 else ""
        if any(pname == key for _i, pname in _go_group_params(params_raw)) or key in _shared_group_params(params_raw):
            return True
    return False


# 证据面是多文件拼起来的；每条分隔行标出一个文件的起点，包级声明要按文件各扫一遍
# （只认拼包后第一个 `func` 之前，等于只有字母序第一个文件的包级变量可见）。
_GO_FILE_HEAD_RE = re.compile(r"(?m)^// atlas:go-package-file ")
_GO_FILE_HEAD_LINE_RE = re.compile(r"(?m)^// atlas:go-package-file [^\n]*")

# 整包前缀证据面的单文件体积上限：超过它的文件不并入整包文本。
# 生成代码（SDK client 之类）常是 MB 级，并进来就让整包分析的成本由最大的那个文件决定
# （实测 4MB 级文件单次分析 15 秒不返回、整次导出 7 分钟被人工终止）；这类文件里的注册点
# 照常报，只是前缀无从解析 ⇒ 进 skipped。
_GO_PACKAGE_FILE_MAX_BYTES = 1024 * 1024


class _GoPackageEvidence(NamedTuple):
    """一个 Go package（= 一个目录）的前缀证据面。"""
    text: str
    scopes: list
    excluded: frozenset[str]    # 体积超限、未并入 `text` 的文件（项目相对路径）


# 目录 → 证据面。一次导出里每个 (root, 目录) 只算一遍：此前每个 `.go` 文件都重读整包、
# 重算一遍，124 个文件的目录 = 整包分析 ×124（issue #94）；带 `root` 键防同进程多根串用（评审 R3）。
_GO_PACKAGE_CACHE: dict[tuple[str, str], _GoPackageEvidence] = {}
# B4 跨包索引缓存：键 = (--root, 构建单元目录元组)，按单元惰性建表，仅当存在同包零调用点导出候选时触发。
_GO_ROOT_INDEX_CACHE: dict[tuple, dict] = {}
# 构建单元发现缓存（按 root）：`go.mod` / `go.work` 的位置与内容，只读这两类文件。
_GO_BUILD_DISCOVERY_CACHE: dict[str, dict] = {}
_GO_IMPORT_SINGLE_RE = re.compile(r'(?m)^\s*import\s+(?:(?:\w+|\.)\s+)?"([^"]+)"')
_GO_IMPORT_BLOCK_RE = re.compile(r'(?m)^\s*import\s*\((.*?)\)', re.S)
_GO_IMPORT_STR_RE = re.compile(r'"([^"]+)"')
_GO_PACKAGE_DECL_RE = re.compile(r'(?m)^\s*package\s+(\w+)')


def _extract_go_imports(text: str) -> set[str]:
    """提取 Go 文件头部 `import` 声明里的所有导入路径字面量。"""
    imports: set[str] = set(_GO_IMPORT_SINGLE_RE.findall(text))
    for blk in _GO_IMPORT_BLOCK_RE.findall(text):
        imports.update(_GO_IMPORT_STR_RE.findall(blk))
    return imports


def _has_unreadable_go_sibling(f: Path) -> bool:
    """静默检查同目录非测试 `.go` 文件是否存在非 UTF-8 / I/O 不可读项（B3/F-06，不重复打 WARN）。"""
    for sib in sorted(f.parent.glob("*.go")):
        if sib.name.endswith("_test.go"):
            continue
        try:
            size = sib.stat().st_size
        except OSError:
            return True
        if size > _GO_PACKAGE_FILE_MAX_BYTES:
            continue
        try:
            sib.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return True
    return False


def _go_mod_replace_is_local(new: str) -> bool:
    """判断 `replace ... => new` 的右侧是否是本地路径（相对 / 绝对 / Windows 盘符或 UNC）。"""
    return (new.startswith((".", "/", "\\"))
            or bool(re.match(r"^[A-Za-z]:[\\/]", new)))


def _parse_go_mod(text: str) -> tuple[str, list[tuple[str, str]]]:
    """从 `go.mod` 文本提取 module 路径与 replace 条目 `(old, new)`。"""
    module = ""
    replaces: list[tuple[str, str]] = []
    in_replace_block = False
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if not line:
            continue
        if in_replace_block:
            if line == ")":
                in_replace_block = False
                continue
            parts = line.split()
            if "=>" in parts:
                idx = parts.index("=>")
                if idx >= 1 and idx + 1 < len(parts):
                    replaces.append((parts[0].strip('"'), parts[idx + 1].strip('"')))
            continue
        if line.startswith("module "):
            parts = line.split()
            if len(parts) >= 2:
                module = parts[1].strip('"')
        elif line.startswith("replace "):
            rest = line[len("replace "):].strip()
            if rest.startswith("("):
                in_replace_block = True
                continue
            parts = rest.split()
            if "=>" in parts:
                idx = parts.index("=>")
                if idx >= 1 and idx + 1 < len(parts):
                    replaces.append((parts[0].strip('"'), parts[idx + 1].strip('"')))
    return module, replaces


def _prune_go_walk(dirnames: list[str]) -> None:
    """原地剪掉不参与 Go 取证的子目录（依赖目录 / vendor / 虚拟环境）。"""
    dirnames[:] = sorted(
        d for d in dirnames
        if d not in IGNORE_DIRS and d != "vendor"
        and not d.startswith(".venv") and not d.endswith(".venv")
    )


def _read_go_mod(d: Path) -> tuple[str, list[tuple[str, str]]]:
    """读目录下的 `go.mod` ⇒ (module 路径, replace 条目)；读不出按空处理。"""
    try:
        return _parse_go_mod((d / "go.mod").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return "", []


def _local_replaces(d: Path, replaces: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """`replace old => <本地路径>` 条目，目标目录相对 `d` 解析成绝对路径；非本地 replace 不在内。"""
    out: list[tuple[str, str]] = []
    for old, new in replaces:
        if _go_mod_replace_is_local(new):
            try:
                out.append((old, str((d / new).resolve())))
            except OSError:
                out.append((old, str(d / new)))
    return out


def _parse_go_work_uses(text: str) -> list[str]:
    """从 `go.work` 文本提取 `use` 目录（单行与括号块两种写法）。"""
    uses: list[str] = []
    in_use_block = False
    for raw in text.splitlines():
        line = raw.split("//", 1)[0].strip()
        if in_use_block:
            if line == ")":
                in_use_block = False
            elif line:
                uses.append(line.strip('"'))
            continue
        if line.startswith("use "):
            rest = line[len("use "):].strip()
            if rest.startswith("("):
                in_use_block = True
            elif rest:
                uses.append(rest.strip('"'))
    return uses


def _discover_go_build_files(root: Path) -> dict:
    """按 `--root` 发现 `go.mod` / `go.work`（只读这两类文件，不读源码）：
    `modules` = 各 module 的目录与本地 replace 目标；`workspaces` = 各 `go.work` 的 `use` 成员
    与本地 replace 目标。"""
    key = str(root)
    hit = _GO_BUILD_DISCOVERY_CACHE.get(key)
    if hit is not None:
        return hit
    modules: list[dict] = []
    workspaces: list[dict] = []
    for dirpath, dirnames, filenames in os.walk(root):
        _prune_go_walk(dirnames)
        d = Path(dirpath)
        if "go.mod" in filenames:
            local = _local_replaces(d, _read_go_mod(d)[1])
            modules.append({"dir": d, "local_targets": [t for _old, t in local]})
        if "go.work" in filenames:
            try:
                ws_text = (d / "go.work").read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                ws_text = ""
            uses: list[str] = []
            for u in _parse_go_work_uses(ws_text):
                try:
                    uses.append(str((d / u).resolve()))
                except OSError:
                    uses.append(str(d / u))
            local = _local_replaces(d, _parse_go_mod(ws_text)[1])
            workspaces.append({"uses": uses, "local_targets": [t for _old, t in local]})
    disc = {"modules": modules, "workspaces": workspaces}
    _GO_BUILD_DISCOVERY_CACHE[key] = disc
    return disc


def _nearest_ancestor_with(pkg_dir: Path, root: Path, names: tuple[str, ...]) -> Path | None:
    """从 `pkg_dir` 逐级向上（到 `root` 为止）找第一个含 `names` 任一文件的目录；没有 ⇒ None。"""
    try:
        depth = len(pkg_dir.relative_to(root).parts)
    except ValueError:
        return None
    cur = pkg_dir
    for _ in range(depth + 1):
        if any((cur / n).exists() for n in names):
            return cur
        cur = cur.parent
    return None


def _dir_key(d: Path | str) -> str:
    """目录的归一键（realpath + normcase：容忍符号链接与大小写）。"""
    return os.path.normcase(os.path.realpath(str(d)))


def _dir_related(a: Path | str, b: Path | str) -> bool:
    """两个目录是否相等或存在祖先关系。"""
    pa, pb = _dir_key(a), _dir_key(b)
    return pa == pb or pa.startswith(pb + os.sep) or pb.startswith(pa + os.sep)


def _lexically_under_root(root: Path, d: Path | str) -> Path | None:
    """把目录折算成 `--root` 词法前缀下的路径；不在 `--root` 内 ⇒ None（证据面不越出 `--root`）。"""
    rr, rd = _dir_key(root), _dir_key(d)
    if rd == rr:
        return root
    if not rd.startswith(rr + os.sep):
        return None
    return root / os.path.relpath(rd, rr)


def _drop_nested_dirs(dirs: list[Path]) -> tuple[Path, ...]:
    """去掉被其他目录包含的目录（祖先在前，保持确定性）。"""
    seen: list[str] = []
    out: list[Path] = []
    for d in sorted(dirs, key=lambda p: len(str(p))):
        rd = _dir_key(d)
        if any(rd == s or rd.startswith(s + os.sep) for s in seen):
            continue
        seen.append(rd)
        out.append(d)
    return tuple(out)


def _go_build_unit(root: Path, pkg_dir: Path) -> tuple[Path, ...]:
    """B4 的证据面 = **构建单元**（能编译到本包的目录集合，issue #96）。

    - 有 `go.mod`：本 module 根 + 经本地 `replace` / `go.work` 可到达本 module 的其他 module 根
      （同仓多 app 的跨包导入也在此列）；
    - 无 `go.mod`：最近的 git 仓根；仓根之下再无边界时退回整个 `--root`。

    独立仓 / 独立 module 之间不是同一编译单元，互不构成证据：别的仓的大生成文件、尾段同名的
    包导入不得撤销本包的零调用点判定。
    """
    mod_root = _nearest_ancestor_with(pkg_dir, root, ("go.mod",))
    if mod_root is None:
        return (_nearest_ancestor_with(pkg_dir, root, (".git",)) or root,)
    disc = _discover_go_build_files(root)
    dirs: list[Path | str] = [mod_root]
    for m in disc["modules"]:
        if _dir_key(m["dir"]) != _dir_key(mod_root) and any(_dir_related(t, mod_root) for t in m["local_targets"]):
            dirs.append(m["dir"])
    for ws in disc["workspaces"]:
        if any(_dir_related(t, mod_root) for t in ws["uses"] + ws["local_targets"]):
            dirs.extend(ws["uses"])
    return _drop_nested_dirs([p for d in dirs if (p := _lexically_under_root(root, d)) is not None and p.is_dir()])


def _build_go_root_index(root: Path, walk_roots: tuple[Path, ...]) -> dict:
    """在构建单元的各目录内聚合 Go 跨包引用索引（B4）：记录各目录的导入路径、
    剔除定义头与接口体后的导出标识符引用，以及超限/不可读文件保守标记。"""
    key = (str(root), tuple(sorted(str(d) for d in walk_roots)))
    hit = _GO_ROOT_INDEX_CACHE.get(key)
    if hit is not None:
        return hit
    dir_imports: dict[str, set[str]] = {}
    dir_refs: dict[str, set[str]] = {}
    dir_occluded_imports: dict[str, set[str]] = {}
    dir_occluded_unparsed: set[str] = set()
    unreadable_any = False
    modules: list[tuple[str, str]] = []
    replace_local: list[tuple[str, str]] = []
    replace_mod: list[tuple[str, str]] = []
    for dirpath, dirnames, filenames in chain.from_iterable(os.walk(base) for base in walk_roots):
        _prune_go_walk(dirnames)
        if "go.mod" in filenames:
            mod_path, replaces = _read_go_mod(Path(dirpath))
            if mod_path:
                modules.append((mod_path, dirpath))
            replace_local.extend(_local_replaces(Path(dirpath), replaces))
            replace_mod.extend((old, new) for old, new in replaces if not _go_mod_replace_is_local(new))
        for name in sorted(filenames):
            if not name.endswith(".go") or name.endswith("_test.go"):
                continue
            p = Path(dirpath) / name
            dkey = str(p.parent)
            try:
                size = p.stat().st_size
            except OSError:
                unreadable_any = True
                continue
            if size > _GO_PACKAGE_FILE_MAX_BYTES:
                try:
                    # 文本流式读前 16K 字符，避免按字节截断把合法多字节 UTF-8 注释劈成解码错误（REV-95-02）
                    with p.open("r", encoding="utf-8") as fh:
                        head = fh.read(16384)
                except (OSError, UnicodeDecodeError):
                    unreadable_any = True
                    continue
                clean_head = strip_js_comments(head)
                dir_occluded_imports.setdefault(dkey, set()).update(_extract_go_imports(clean_head))
                # 头部已过导入区进入声明/函数体时导入表完整；否则视为未解析完导入块
                if not re.search(r"(?m)^(?:func|var|type|const)\b", clean_head):
                    dir_occluded_unparsed.add(dkey)
                continue
            rel = p.relative_to(root).as_posix()
            raw = read_source(p, rel, ADAPTER)
            if raw is None:
                unreadable_any = True
                continue
            clean = strip_js_comments(raw)
            dir_imports.setdefault(dkey, set()).update(_extract_go_imports(clean))
            # 从引用的标识符集合里剔除包声明、import 段、接口声明体及本文件顶层 func 定义头
            body = _blank_go_interfaces(_blank_go_strings(clean))
            body_chars = list(body)
            for m in GO_FUNC_DEF_RE.finditer(clean):
                close_idx = _balanced_paren(clean, m.end() - 1)
                hdr_end = close_idx + 1 if close_idx >= 0 else m.end()
                for idx in range(m.start(), hdr_end):
                    if body_chars[idx] != "\n":
                        body_chars[idx] = " "
            for m in _GO_IMPORT_SINGLE_RE.finditer(clean):
                for idx in range(m.start(), m.end()):
                    if body_chars[idx] != "\n":
                        body_chars[idx] = " "
            for m in _GO_IMPORT_BLOCK_RE.finditer(clean):
                for idx in range(m.start(), m.end()):
                    if body_chars[idx] != "\n":
                        body_chars[idx] = " "
            dir_refs.setdefault(dkey, set()).update(
                re.findall(r"\b[A-Z]\w*", "".join(body_chars)))
    idx_data = {
        "dir_imports": dir_imports,
        "dir_refs": dir_refs,
        "dir_occluded_imports": dir_occluded_imports,
        "dir_occluded_unparsed": dir_occluded_unparsed,
        "unreadable_any": unreadable_any,
        "modules": modules,
        "replace_local": replace_local,
        "replace_mod": replace_mod,
    }
    _GO_ROOT_INDEX_CACHE[key] = idx_data
    return idx_data


def _go_import_dirs(imp: str, idx: dict) -> list[str]:
    """按仓内 `go.mod` 的 module 与 replace 列出导入路径可能解析到的本地目录（全部候选）。"""
    out: list[str] = []
    for old, local in idx.get("replace_local", ()):
        if imp == old or imp.startswith(old + "/"):
            rest = imp[len(old):].lstrip("/")
            out.append(os.path.normpath(os.path.join(local, rest)) if rest else os.path.normpath(local))
    remapped = [imp]
    for old, new in idx.get("replace_mod", ()):
        if imp == old or imp.startswith(old + "/"):
            remapped.append(new + imp[len(old):])
    for cand in remapped:
        for mod_path, mod_dir in idx.get("modules", ()):
            if cand == mod_path or cand.startswith(mod_path + "/"):
                rest = cand[len(mod_path):].lstrip("/")
                out.append(os.path.normpath(os.path.join(mod_dir, rest)) if rest else os.path.normpath(mod_dir))
    return out


def _import_matches_pkg(imp: str, tokens: set[str],
                        pkg_dir: Path | None = None,
                        idx: dict | None = None) -> bool:
    """判断一条 Go import 路径是否可能指向目标包目录或包名。

    精确解析（含多 module / replace 候选）命中即 True；解析不成立时**继续回退尾段匹配**
    （宁可保守判「可能导入」留 `skipped`，绝不因某个 replace 把路径指到别处就误判零调用点，
    复审 F-01）。
    """
    if pkg_dir is not None and idx is not None:
        target = os.path.normpath(str(pkg_dir))
        for resolved in _go_import_dirs(imp, idx):
            if os.path.normpath(resolved) == target:
                return True
    tail = imp.rsplit("/", 1)[-1]
    if tail in tokens:
        return True
    stripped = re.sub(r"/v\d+$", "", imp).rsplit("/", 1)[-1]
    return stripped in tokens


def _go_cross_pkg_suspect_fns(root: Path, pkg_dir: Path, pkg_text: str,
                                candidate_fns: set[str]) -> set[str]:
    """返回可能存在跨包调用/引用的导出符号集合（B4）。证据面 = 本包的构建单元（`_go_build_unit`）。"""
    exported = {fn for fn in candidate_fns if fn and fn[0].isupper()}
    if not exported:
        return set()
    m_pkg = _GO_PACKAGE_DECL_RE.search(pkg_text)
    pkg_name = m_pkg.group(1) if m_pkg else ""
    if pkg_name == "main":
        return set()
    tokens = {t for t in (pkg_dir.name, pkg_name) if t and t != "."}
    if not tokens:
        return exported
    idx = _build_go_root_index(root, _go_build_unit(root, pkg_dir))
    if idx["unreadable_any"]:
        return exported
    cur_dir = str(pkg_dir)
    all_ext_dirs = (set(idx["dir_imports"]) | set(idx["dir_refs"])
                    | set(idx["dir_occluded_imports"]) | idx["dir_occluded_unparsed"]) - {cur_dir}
    pkg_imported = bool(idx["dir_occluded_unparsed"] - {cur_dir})
    occluded_importer = False
    for dkey in all_ext_dirs:
        if any(_import_matches_pkg(imp, tokens, pkg_dir, idx)
               for imp in idx["dir_imports"].get(dkey, ())):
            pkg_imported = True
        if any(_import_matches_pkg(imp, tokens, pkg_dir, idx)
               for imp in idx["dir_occluded_imports"].get(dkey, ())):
            pkg_imported = True
            occluded_importer = True
    if not pkg_imported:
        return set()
    # 本包已被外包导入时，只要其他目录有未全量扫描的 >1 MiB 文件（可能藏着三包 DI 接口调用，
    # REV-95-03）或未解析完的导入块，保守返回全部导出符号。
    has_other_occluded = bool(
        (set(idx["dir_occluded_imports"]) - {cur_dir})
        or (idx["dir_occluded_unparsed"] - {cur_dir})
    )
    if occluded_importer or has_other_occluded:
        return exported
    ext_refs: set[str] = set()
    for dkey in all_ext_dirs:
        ext_refs.update(idx["dir_refs"].get(dkey, ()))
    return exported & ext_refs


def _go_package_sources(root: Path, f: Path) -> tuple[list[str], list[str]]:
    """同目录（= 同一个 Go package）参与前缀分析的文件文本，与被排除的文件（项目相对路径）。

    Go 的 package 是**目录级**的：`router.go` 里 `api := r.Group("/api/v1")` 后调
    `RegisterRoutes(api)`、函数体在 `handler.go`——这是最主流的分文件布局。
    只扫单文件文本时，handler 文件里找不到同文件调用点 ⇒ 组参数一律不可知 ⇒
    整批进 skipped（采纳方实测：beta.8 的 129 条半截路径变成 1 条 + 128 条 skipped）。
    """
    parts: list[str] = []
    excluded: list[str] = []
    for sib in sorted(f.parent.glob("*.go")):
        if sib.name.endswith("_test.go"):
            continue
        sib_rel = sib.relative_to(root).as_posix()
        try:
            size = sib.stat().st_size
        except OSError:
            size = 0
        if size > _GO_PACKAGE_FILE_MAX_BYTES:
            excluded.append(sib_rel)
            continue
        raw = read_source(sib, sib_rel, ADAPTER)
        if raw is not None:
            parts.append(f"// atlas:go-package-file {sib_rel}\n" + strip_js_comments(raw))
    return parts, excluded


def _go_package_evidence(root: Path, f: Path) -> _GoPackageEvidence:
    """取该目录的证据面（首次调用时构建并缓存，同一导出里后续文件直接复用）。"""
    key = (str(root), str(f.parent))
    hit = _GO_PACKAGE_CACHE.get(key)
    if hit is None:
        parts, excluded = _go_package_sources(root, f)
        pkg_text = "\n".join(parts)
        # 保持单参调用 _go_group_prefixes(pkg_text) 以兼容既有单测桩（F-05）
        scopes, _pkg_unknown = _go_group_prefixes(pkg_text)
        has_excluded_vars = any(ex_map for _s, _e, _k, _u, ex_map in scopes)
        if has_excluded_vars:
            occluded = bool(excluded) or _has_unreadable_go_sibling(f)
            suspect_fns: set[str] = set()
            if not occluded:
                cand_fns = {fn for _s, _e, _k, _u, ex_map in scopes for _r, fn in ex_map.values()}
                suspect_fns = _go_cross_pkg_suspect_fns(root, f.parent, pkg_text, cand_fns)
            if occluded or suspect_fns:
                for _s, _e, _k, unknown, ex_map in scopes:
                    for var, (_recv, fn) in list(ex_map.items()):
                        if occluded or fn in suspect_fns:
                            unknown.add(var)
                            ex_map.pop(var, None)
        hit = _GoPackageEvidence(pkg_text, scopes, frozenset(excluded))
        _GO_PACKAGE_CACHE[key] = hit
    return hit


def extract_go_routes(root: Path, f: Path) -> tuple[list[dict], dict]:
    """Go 常见路由注册（net/http、gin/echo/chi/fiber 风格）→ (items, coverage)。

    `r.GET("/x")` 等记动词；`http.HandleFunc("GET /x")` 取前缀动词；无动词记 `ANY`
    （ServeMux 的旧写法不承载动词，不猜）。`_test.go` 不扫。

    路由组前缀合成（RFC-20261214-02 R7）：`g := r.Group("/api/v1")` 之后 `g.GET("/users")`
    产出 `/api/v1/users`；**定不了前缀的一律不产出**，逐文件记进 `coverage.skipped`
    ——把组内相对路径当完整路径发出去比少报更糟。

    前缀解析的**证据面 = 同目录全部 `.go` 文件**（`_go_package_evidence`），与 Go 的
    package 语义一致；本文件只负责从自己的文本里挑注册点。证据面按目录只算一次，且
    **本文件没有注册点就不算**——生成的 SDK client 这类文件一个就有上万个调用点，
    为它跑整包前缀分析是纯白烧（issue #94）。
    """
    rel = f.relative_to(root).as_posix()
    empty_cov = {"skipped_items": 0, "skipped": [], "excluded_items": 0, "excluded": []}
    if f.name.endswith("_test.go"):
        return [], empty_cov
    raw = read_source(f, rel, ADAPTER)
    if raw is None:
        # 读不出的源文件是工具缺口：必须进 skipped（否则其中的路由静默丢失、事实表假完整）。
        return [], {
            "skipped_items": 1,
            "skipped": [{
                "file": rel,
                "reason": "源文件读不出（非 UTF-8 或 I/O 错误），其中的路由未产出",
                "items": 1,
            }],
            "excluded_items": 0,
            "excluded": [],
        }
    text = strip_js_comments(raw)
    method_hits = [
        m for m in GO_METHOD_RE.finditer(text)
        if m.group("path").startswith("/") or m.group("path") == ""
    ]
    handle_hits = list(GO_HANDLE_RE.finditer(text))
    if not method_hits and not handle_hits:
        return [], empty_cov
    has_possible_route = (
        any(m.group("path").startswith("/") for m in method_hits)
        or bool(handle_hits)
        or bool(GO_GROUP_ANY_RE.search(text))
        or bool(_GO_GROUP_TYPE_RE.search(text))
        or any(m.group("verb").isupper() for m in method_hits)
    )
    if not has_possible_route:
        return [], empty_cov
    evidence = _go_package_evidence(root, f)
    # 本文件在包文本里的偏移：注册点按该偏移取作用域。取不到（体积超限被排除）⇒ 前缀无从
    # 解析，一律不猜——不得退回 0 偏移去套别的文件的作用域。
    base = -1 if rel in evidence.excluded else evidence.text.find(text)
    items: list[dict] = []
    skipped_rows: list[tuple[int, str, str]] = []  # (行号, 方法, 原因)
    excluded_rows: list[tuple[int, str, str, str]] = []  # (行号, 方法, 所属函数, 路径)

    for m in method_hits:
        line_no = text.count("\n", 0, m.start()) + 1
        path = m.group("path")
        recv = m.group("recv")
        method = m.group("verb").upper()
        key = recv.rsplit(".", 1)[-1] if "." in recv else recv
        path_label = path or '""'
        if base < 0:
            if path == "" and not _local_group_recv_in_text(text, m.start(), recv, key):
                continue
            skipped_rows.append((line_no, method,
                                 f"文件超过 {_GO_PACKAGE_FILE_MAX_BYTES // 1024}KB，"
                                 f"不参与整包前缀分析，路由组 {recv} 的前缀无法静态确定（{path_label}）"))
            continue
        start, end, known, unknown, excluded_map = _scope_span_at(evidence.scopes, base + m.start())
        if path == "" and not (
            key in known
            or key in unknown
            or key in excluded_map
            or _scope_has_group_call(evidence.text, start, end, recv, evidence.scopes)
        ):
            continue
        if "." in recv or key in unknown:
            skipped_rows.append((line_no, method, f"路由组 {recv} 的前缀无法静态确定（{path_label}）"))
            continue
        if key in excluded_map:
            d_recv, d_name = excluded_map[key]
            fn_label = f"(*{d_recv}).{d_name}" if d_recv else d_name
            excluded_rows.append((line_no, method, fn_label, path))
            continue
        items.append({
            "method": method,
            "path": _join_route(known.get(key) or "", path),
            "summary": None,
            "source_module": rel,
            "source_file": f"{rel}:{line_no}",
        })
    for m in handle_hits:
        line_no = text.count("\n", 0, m.start()) + 1
        raw_path = m.group(1).strip()
        parts = raw_path.split(None, 1)
        if len(parts) == 2 and parts[0] in (
            "GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"
        ):
            method, path = parts[0], parts[1]
        else:
            method, path = "ANY", raw_path
        if not path.startswith("/"):
            continue
        items.append({
            "method": method,
            "path": path,
            "summary": None,
            "source_module": rel,
            "source_file": f"{rel}:{line_no}",
        })
    coverage = {"skipped_items": 0, "skipped": [], "excluded_items": 0, "excluded": []}
    if skipped_rows:
        coverage["skipped_items"] = len(skipped_rows)
        coverage["skipped"].append({
            "file": rel,
            "reason": "；".join(sorted({reason for _, _, reason in skipped_rows})),
            "items": len(skipped_rows),
        })
    if excluded_rows:
        coverage["excluded_items"] = len(excluded_rows)
        coverage["excluded"].append({
            "file": rel,
            "reason": "组类型参数方法/函数无调用点（未挂载路由，按契约排除）",
            "items": len(excluded_rows),
            "funcs": sorted({fn_label for _, _, fn_label, _ in excluded_rows})[:10],
        })
    return items, coverage



NEST_CONTROLLER_RE = re.compile(r"@Controller\s*\(\s*(?:['\"]([^'\"]*)['\"])?\s*\)")
NEST_METHOD_RE = re.compile(
    r"@(Get|Post|Put|Delete|Patch|Options|Head|All)\s*"
    r"\(\s*(?:['\"]([^'\"]*)['\"])?\s*\)"
)


def join_nest(prefix: str, path: str) -> str:
    p, q = prefix.strip(), path.strip()
    if not p and not q:
        return "/"
    if not p:
        return q if q.startswith("/") else "/" + q
    if not q:
        return p if p.startswith("/") else "/" + p
    out = p.rstrip("/") + "/" + q.lstrip("/")
    return out if out.startswith("/") else "/" + out


def extract_nest_routes(root: Path, f: Path, raw: str) -> list[dict]:
    """NestJS / Midway `@Controller` + `@Get/@Post/...` → api items。

    类级 `@Controller('prefix')` 作 base path；方法级 `@All` 记 ANY；无路径参数记空串。
    只处理含 `@Controller` 的 TS/JS 文件，避免把任意装饰器当路由。
    """
    rel = f.relative_to(root).as_posix()
    text = strip_js_comments(raw)
    if "@Controller" not in text:
        return []
    items: list[dict] = []
    prefix: str | None = None
    for i, line in enumerate(text.splitlines(), 1):
        cm = NEST_CONTROLLER_RE.search(line)
        if cm:
            prefix = cm.group(1) or ""
            continue
        if prefix is None:
            continue
        m = NEST_METHOD_RE.search(line)
        if not m:
            continue
        method = m.group(1).upper()
        if method == "ALL":
            method = "ANY"
        items.append({
            "method": method,
            "path": join_nest(prefix, m.group(2) or ""),
            "summary": None,
            "source_module": rel,
            "source_file": f"{rel}:{i}",
        })
    return items


def runtime_schema_urls(text: str) -> list[str | None]:
    """每个应用的静态 schema 路径。禁用、动态配置或不同应用有歧义时保留端点。"""
    urls: list[str | None] = []
    tree = ast.parse(text)
    names = set(RUNTIME_SCHEMA_CALLS)
    for node in ast.walk(tree):
        if (isinstance(node, ast.ImportFrom)
                and (node.module or "").split(".")[0] == RUNTIME_SCHEMA_MODULE):
            for a in node.names:
                if a.name in RUNTIME_SCHEMA_CALLS and a.asname:
                    names.add(a.asname)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if not ((isinstance(fn, ast.Name) and fn.id in names)
                or (isinstance(fn, ast.Attribute) and fn.attr in names)):
            continue
        arg = next((k.value for k in node.keywords if k.arg == "openapi_url"), None)
        if arg is None and all(k.arg for k in node.keywords):
            urls.append("/openapi.json")
        elif (isinstance(arg, ast.Constant) and isinstance(arg.value, str)
              and arg.value.startswith("/")):
            urls.append(arg.value)
        else:
            urls.append(None)
    return urls


def find_descriptors(root: Path, scope=None) -> list[str]:
    """按**文件名**找机器可读描述文件（§3.5 的「有描述」探测）。

    为何不能搭源码那圈遍历：`iter_files` 只枚举源码后缀（`.py` / `.ts` …），
    `openapi.json` / `swagger.yaml` 永远不会被 yield ⇒ 该分支曾是不可达的死代码
    （2026-10-15 实测：项目根放 `openapi.json` 仍返回 `spec_entry=null` + `items=[]`，
    即 §6.2 的「把缺口伪装成配门」——接上线后事实表空着，对账却给绿灯）。

    为何**整项目**找而不按 `--app` 收窄：描述文件通常就在仓库根（`spec_entry` 是
    项目级真相源入口），按 app 收窄会让 `--app` 调用整支探测失明。
    默认模式（无 `--app`）仍遵守 apps[] 扫描面（issue #64）：未登记顶层目录里的
    第三方 `openapi.json` 不得被当成项目真相源；根目录描述文件始终可见。
    """
    if not root.exists():
        return []
    out: list[str] = []

    def walk(base: Path) -> None:
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in IGNORE_DIRS and not d.startswith(".venv")
                and not d.endswith(".venv")
            )
            for name in sorted(filenames):
                if name in DESCRIPTOR_FILES:
                    out.append((Path(dirpath) / name).relative_to(root).as_posix())

    if scope is None or scope.mode == "explicit-app":
        walk(root)
    else:
        if scope.include_root_files and "." not in scope.roots:
            for p in sorted(root.iterdir()):
                if p.is_file() and p.name in DESCRIPTOR_FILES:
                    out.append(p.name)
        for r in scope.roots:
            walk(root if r == "." else root / r)
    return sorted(set(out))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--app", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        die(ADAPTER, f"--root 不是目录: {root}")
    apps = load_apps(root, ADAPTER)
    app_path = resolve_app(root, apps, args.app, ADAPTER)
    suffixes = (".py", ".pyxl", ".js", ".jsx", ".ts", ".tsx", ".java", ".go")
    scope = scan_scope(root, apps, app_path, suffixes, ADAPTER)

    desc_files: list[str] = find_descriptors(root, scope)
    schema_sources: list[str] = []
    schema_urls: set[str | None] = set()
    items: list[dict] = []
    # 覆盖缺口（RFC-20261214-02 R7；issue #95 分档）：`skipped` = 覆盖缺口（阻断接线），
    # `excluded` = 可证明零调用点的组类型参数方法/函数（未挂载路由，不计缺口）。
    api_coverage: dict = {"skipped_items": 0, "skipped": [], "excluded_items": 0, "excluded": []}
    for f in iter_scope_files(root, suffixes, scope):
        rel = f.relative_to(root).as_posix()
        if f.suffix == ".go":
            go_items, go_cov = extract_go_routes(root, f)
            items.extend(go_items)
            if go_cov["skipped"]:
                api_coverage["skipped_items"] += go_cov["skipped_items"]
                api_coverage["skipped"].extend(go_cov["skipped"])
            if go_cov.get("excluded"):
                api_coverage["excluded_items"] += go_cov["excluded_items"]
                api_coverage["excluded"].extend(go_cov["excluded"])
            continue
        text = read_source(f, rel, ADAPTER)
        if text is None:
            api_coverage["skipped"].append(
                {"file": rel, "reason": "源文件不可读，无法确认端点数量", "items": 0})
            continue
        if f.suffix == ".py":
            if not TEST_PATH_RE.search(rel) and any(n in text for n in RUNTIME_SCHEMA_CALLS):
                try:
                    urls = runtime_schema_urls(text)
                    if urls:
                        schema_sources.append(rel)
                        schema_urls.update(urls)
                except (SyntaxError, ValueError) as e:
                    print(f"WARN[{ADAPTER}]: 跳过无法解析的文件 {rel}（运行时 schema 探测）: {e}",
                          file=sys.stderr)
            items.extend(extract_py_routes(root, f, text))
        elif f.suffix == ".pyxl":
            items.extend(extract_actions(root, f, text))
        elif f.suffix == ".java":
            items.extend(extract_java_routes(root, f, text))
        else:
            items.extend(extract_js_routes(root, f, text))
            items.extend(extract_ts_rpc(root, f, text))
            items.extend(extract_nest_routes(root, f, text))

    runtime_entry = next(iter(schema_urls)) if len(schema_urls) == 1 else None
    if desc_files or runtime_entry:
        # 转指针形态 = 整体丢弃已抽到的 items ⇒ 必须出声，绝不静默清空
        # （2026-10-15 补：探测到运行时 schema 信号也会走到这里；2026-10-29 起信号只认
        # AST 构造调用，注释/字符串/正则源码不再触发——issue #46。不出声的话用户看到的是
        # 「接口清单是空的」而无从查因）。
        entry = desc_files[0] if desc_files else runtime_entry
        if items:
            print(f"WARN[{ADAPTER}]: 探测到机器可读描述（{entry}）⇒ 按 D 类指针形态只记"
                  f"真相源入口，已丢弃源码抽到的 {len(items)} 条端点（契约 §3.5：两种形态"
                  f"不得都写）", file=sys.stderr)
        payload = {
            "category": "api",
            "spec_entry": entry,
            "source_files": sorted(set(desc_files + schema_sources)),
            "adapter_version": VERSION,
            "scan_scope": scope.payload(),
            "api_coverage": api_coverage,
        }
    else:
        # **适配器不去重**（2026-10-15 复核改判）：items 的粒度 = 代码里的事实，同一端点被
        # 两个域各调一次是**两条合法事实**——渲染期按 `source_file` 分域，它们各自进自己的
        # `apis.md`（实测真项目 25 个重复键**全部跨域**，零个落进同一张表）。在适配器里按
        # (方法, 路径) 全局去重会把另一个域唯一的那条抹掉。**重复行键的折叠是渲染层的事**
        # （D69：行键级合并；`refresh_structure.py` 按目标文件折叠）。
        items.sort(key=lambda i: (i["source_file"], i["path"], i["method"]))
        payload = {
            "category": "api",
            "items": items,
            "source_files": sorted({i["source_module"] for i in items}),
            "adapter_version": VERSION,
            "scan_scope": scope.payload(),
            "api_coverage": api_coverage,
        }
        if api_coverage["skipped"]:
            print(f"WARN[{ADAPTER}]: 覆盖不完整（{len(api_coverage['skipped'])} 个文件 / "
                  f"{api_coverage['skipped_items']} 条端点未产出）——接线前置未满足时不得接线，"
                  "登记 _meta.json.adapter_gaps", file=sys.stderr)
            for s in api_coverage["skipped"][:5]:
                print(f"  ↳ {s['file']}：{s['reason']}（{s['items']} 条）", file=sys.stderr)
        if api_coverage["excluded"]:
            print(f"[{ADAPTER}] 按契约排除（未挂载路由，不计缺口）{api_coverage['excluded_items']} 条端点 / "
                  f"{len(api_coverage['excluded'])} 个文件", file=sys.stderr)
            for s in api_coverage["excluded"][:5]:
                funcs = "、".join(s.get("funcs") or ())
                suffix = f"：{funcs}" if funcs else ""
                print(f"  ↳ {s['file']}：{s['reason']}（{s['items']} 条{suffix}）", file=sys.stderr)
    print(f"[{ADAPTER}] 扫描面：{scope.describe()}")
    write_json(ADAPTER, args.out, payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
