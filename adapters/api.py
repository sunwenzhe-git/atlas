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
import os
import re
import sys
from pathlib import Path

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
RUNTIME_SCHEMA_CALLS = ("FastAPI", "APIRouter")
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


def extract_actions(root: Path, f: Path) -> list[dict]:
    """`@action` 之后定义的函数 → POST /api/__actions/{page}/{name}。"""
    rel = f.relative_to(root).as_posix()
    if f.parent.name != "pages":
        return []
    page = "/".join(f.relative_to(f.parent).with_suffix("").parts)
    text = read_source(f, rel, ADAPTER)
    if text is None:
        return []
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


def extract_py_routes(root: Path, f: Path) -> list[dict]:
    rel = f.relative_to(root).as_posix()
    text = read_source(f, rel, ADAPTER)
    if text is None:
        return []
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


def extract_js_routes(root: Path, f: Path) -> list[dict]:
    rel = f.relative_to(root).as_posix()
    raw = read_source(f, rel, ADAPTER)
    if raw is None:
        return []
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


def extract_ts_rpc(root: Path, f: Path) -> list[dict]:
    """TS/TSX 里的 RPC / action 调用 → 端点清单（D 类「无描述」形态）。

    `path` = 方法名本身（`a.b.c` 形态的端点标识），**不合成 URL**；`method` = **`RPC`**
    ——调用点看不出传输动词，写 `POST` 就是不可取证的猜测（契约 §3.2 备注；同文件里
    `.pyxl` 的 `@action` 分支写 `POST` 是因为那是**框架事实**，不是这里的先例）；
    `summary` 留空（JSDoc 到调用点之间隔着函数声明，硬挂会错配 ⇒ 宁缺，用途列由 agent 补）。
    """
    rel = f.relative_to(root).as_posix()
    raw = read_source(f, rel, ADAPTER)
    if raw is None:
        return []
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


def extract_java_routes(root: Path, f: Path) -> list[dict]:
    """Spring `@RestController` + `@*Mapping` → api items（框架知识合法落点）。

    类级 `@RequestMapping` 作为 base path；方法级注解组合。`@RequestMapping` 未声明
    动词时记 `ANY`（不猜成 GET/POST）。只有 `@RestController` / `@Controller` 类才收。
    """
    rel = f.relative_to(root).as_posix()
    raw = read_source(f, rel, ADAPTER)
    if raw is None:
        return []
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
    r"\s*\(\s*\"(?P<path>[^\"]+)\""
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


# 只锚定「函数名 + 参数表起点」，参数表内容由 `_balanced_paren` 配对扫描取——
# 用 `[^)]*` 会在形参含函数类型（`mw func(int) error`）时于首个 `)` 处截断，
# 后面的组参数认不出来，半截路径就被当完整路径发出去（评审 A-2 实测）。
GO_FUNC_DEF_RE = re.compile(
    r"(?m)^func\s+(?:\([^)]*\)\s*)?(?P<name>\w+)\s*\(")
GO_GROUP_PARAM_RE = re.compile(r"\b(?P<name>\w+)\s+\*?\w*\.?RouterGroup\b|\b(?P<name2>\w+)\s+\*?\w*\.?Group\b")
GO_CALL_RE = re.compile(r"(?<![\w.])(?P<fn>\w+)\s*\((?P<args>[^()]*)\)")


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
                out[i] = " "
                i += 1
            i += 1
        else:
            i += 1
    return "".join(out)


def _go_group_params(params: str) -> list[tuple[int, str]]:
    """函数签名里类型像路由组的参数 → `[(段位置, 名字)]`。

    **位置必须保留**（评审 A-1）：`func mount(parent, api *gin.RouterGroup)` 里两个名字
    共享一个类型，只按出现顺序枚举会让实参错位（实测把 `v2` 的前缀当成 `parent` 的）。
    这类「多名字共享一个类型」由 `_shared_group_params` 标出，一律不参与继承。
    """
    out: list[tuple[int, str]] = []
    for idx, seg in enumerate(s for s in params.split(",") if s.strip()):
        seg = seg.strip()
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
    parts = [s.strip() for s in params.split(",") if s.strip()]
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
                  shared_params: set[str] | None = None) -> tuple[dict[str, str], set[str]]:
    """在给定作用域内推「组变量 → 前缀」。

    `seed` = 入口组参数已知的前缀；`group_params` = 本函数签名里的组类型参数名
    （它们解析不出前缀时**不可知**，不能当成「无前缀」）；`shared_params` =
    多名字共享一个类型的参数（位置不可靠，一律不可知）。
    """
    group_params = group_params or set()
    shared_params = shared_params or set()
    known: dict[str, str] = dict(seed)
    unknown: set[str] = set(shared_params)
    local: dict[str, set[str]] = {}
    for m in GO_GROUP_ASSIGN_RE.finditer(text, start, end):
        lhs, base = m.group("lhs"), m.group("base")
        open_idx = m.end() - 1
        close_idx = _balanced_paren(text, open_idx)
        if close_idx < 0:
            unknown.add(lhs)
            continue
        literal = _first_arg_literal(text[open_idx + 1:close_idx])
        if "." in lhs:
            # `s.g = r.Group("/api")`：字段不是本地别名，任何 `s.g.GET` 都定不了
            unknown.add(lhs.rsplit(".", 1)[-1])
            unknown.add(lhs)
            continue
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
    return known, unknown


def _go_group_prefixes(text: str) -> tuple[list[tuple[int, int, dict[str, str], set[str]]], set[str]]:
    """按函数作用域扫出「组变量 → 前缀」，并追一层跨函数传参。

    返回 `(scopes, unknowable_global)`，每个 scope = `(start, end, known, unknowable)`。
    **必须按作用域分开**（评审 A-2 实测）：同名组变量在两个函数里各指不同前缀时，
    一张文件级表会让后者覆盖前者，两处注册都被套成同一个前缀（实测 `/b/x` 出现两次）。

    **跨函数传参**（2026-12-15 残留 ③）：`api := r.Group("/api/v1"); RegisterRoutes(api)`
    之后，`RegisterRoutes` 的组参数 `g` 继承调用点的前缀。追一层：
    - 全部调用点给出**同一个**已知前缀 ⇒ 参数取该前缀；
    - 调用点前缀不一致 / 有任何一个调用点定不出来 ⇒ 参数不可知；
    - 参数是组类型但没有任何调用点 ⇒ 不可知（不得当成无前缀产出半截路径）。

    其余规则：
    - 接收者含 `.`（`s.g`）一律不记别名、一律不可知；
    - 同一作用域内同一名字对应过多个不同前缀 ⇒ 不可知；
    - 参数不是纯字面量（跨行 / 复合字面量 / 变量）⇒ 不可知，**不得回退成原样产出**。
    """
    bounds = _go_scopes(text)
    # 调用点扫描用「字符串抹空副本」（评审 A-6）：`msg := "remember: f(api)"` 里的
    # `f(api)` 不是调用点，不抹空会凭空继承出一个前缀。
    call_text = _blank_go_strings(text)
    # 函数定义：形参表用配对扫描取（A-2），组参数带**段位置**（A-1）。
    funcs: dict[str, tuple[int, int, list[tuple[int, str]], set[str]]] = {}
    def_spans: list[tuple[int, int]] = []
    for m in GO_FUNC_DEF_RE.finditer(text):
        name = m.group("name")
        open_idx = m.end() - 1
        close_idx = _balanced_paren(text, open_idx)
        if close_idx < 0:
            # 形参表都取不出来 ⇒ 这个函数整段不可信，不参与继承
            params_raw = ""
        else:
            params_raw = text[open_idx + 1:close_idx]
        params = _go_group_params(params_raw)
        shared = _shared_group_params(params_raw)
        start = m.start()
        end = next((e for s, e in bounds if s == start), len(text))
        funcs.setdefault(name, (start, end, params, shared))
        def_spans.append((m.start(), close_idx + 1 if close_idx >= 0 else m.end()))

    def _gparams_at(offset: int) -> tuple[set[str], set[str]]:
        """该作用域里的组参数名（含共享类型那些）。"""
        names: set[str] = set()
        shared: set[str] = set()
        for fstart, _fe, params, sh in funcs.values():
            if fstart == offset:
                names.update(n for _i, n in params)
                shared.update(sh)
        return names, shared

    # 第一轮：入口参数为空
    first: dict[int, tuple[dict[str, str], set[str]]] = {}
    for s, e in bounds:
        gnames, gshared = _gparams_at(s)
        first[s] = _derive_scope(text, s, e, {}, gnames, gshared)

    # 收集调用点 → 每个 (函数, 段位置) 的前缀候选
    candidates: dict[tuple[str, int], set[str]] = {}
    unresolved: set[tuple[str, int]] = set()
    # 函数定义本身不是调用点（否则形参名会盖掉真实调用点的已知前缀）
    for start, end in bounds:
        known, unknown = first[start]
        for m in GO_CALL_RE.finditer(call_text, start, end):
            if any(a <= m.start() < b for a, b in def_spans):
                continue
            callee = funcs.get(m.group("fn"))
            if callee is None or not callee[2]:
                continue
            args = [a.strip() for a in m.group("args").split(",") if a.strip()]
            for seg_idx, pname in callee[2]:
                if pname in callee[3]:
                    # 共享类型（`a, b *gin.RouterGroup`）：位置不可靠，一律不可知
                    unresolved.add((m.group("fn"), seg_idx))
                    continue
                if seg_idx >= len(args):
                    continue
                arg = args[seg_idx]
                key = (m.group("fn"), seg_idx)
                if not re.fullmatch(r"\w+", arg):
                    unresolved.add(key)
                    continue
                pre = known.get(arg)
                if pre is None or arg in unknown:
                    unresolved.add(key)
                else:
                    candidates.setdefault(key, set()).add(pre)
    # 第二轮：把可确定的前缀注入对应函数作用域
    seeds: dict[int, dict[str, str]] = {}
    for (fname, seg_idx), values in candidates.items():
        if len(values) != 1 or (fname, seg_idx) in unresolved:
            continue
        fstart = funcs[fname][0]
        pname = next((n for i, n in funcs[fname][2] if i == seg_idx), None)
        if pname is None:
            continue
        seeds.setdefault(fstart, {})[pname] = next(iter(values))
    scopes: list[tuple[int, int, dict[str, str], set[str]]] = []
    for start, end in bounds:
        seed = seeds.get(start, {})
        gnames, gshared = _gparams_at(start)
        known, unknown = (_derive_scope(text, start, end, seed, gnames, gshared) if seed
                          else first[start])
        # 组类型参数：没解析出来就必须算不可知（否则会被当成无前缀、产出半截路径）
        for pname in gnames:
            if pname not in known:
                unknown.add(pname)
        unknown |= gshared
        scopes.append((start, end, known, unknown))
    pkg_unknown = set().union(*(u for _s, _e, _k, u in scopes)) if scopes else set()
    return scopes, pkg_unknown


def _scope_at(scopes, offset: int):
    for start, end, known, unknown in scopes:
        if start <= offset < end:
            return known, unknown
    return {}, set()


def _go_package_text(root: Path, f: Path) -> str:
    """同目录（= 同一个 Go package）全部 `.go` 文件的合并文本。

    Go 的 package 是**目录级**的：`router.go` 里 `api := r.Group("/api/v1")` 后调
    `RegisterRoutes(api)`、函数体在 `handler.go`——这是最主流的分文件布局。
    只扫单文件文本时，handler 文件里找不到同文件调用点 ⇒ 组参数一律不可知 ⇒
    整批进 skipped（采纳方实测：beta.8 的 129 条半截路径变成 1 条 + 128 条 skipped）。
    """
    parts: list[str] = []
    for sib in sorted(f.parent.glob("*.go")):
        if sib.name.endswith("_test.go"):
            continue
        sib_rel = sib.relative_to(root).as_posix()
        raw = read_source(sib, sib_rel, ADAPTER)
        if raw is not None:
            parts.append(strip_js_comments(raw))
    return "\n".join(parts)


def extract_go_routes(root: Path, f: Path) -> tuple[list[dict], dict]:
    """Go 常见路由注册（net/http、gin/echo/chi/fiber 风格）→ (items, coverage)。

    `r.GET("/x")` 等记动词；`http.HandleFunc("GET /x")` 取前缀动词；无动词记 `ANY`
    （ServeMux 的旧写法不承载动词，不猜）。`_test.go` 不扫。

    路由组前缀合成（RFC-20261214-02 R7）：`g := r.Group("/api/v1")` 之后 `g.GET("/users")`
    产出 `/api/v1/users`；**定不了前缀的一律不产出**，逐文件记进 `coverage.skipped`
    ——把组内相对路径当完整路径发出去比少报更糟。

    前缀解析的**证据面 = 同目录全部 `.go` 文件**（`_go_package_text`），与 Go 的
    package 语义一致；本文件只负责从自己的文本里挑注册点。
    """
    rel = f.relative_to(root).as_posix()
    if f.name.endswith("_test.go"):
        return [], {"skipped_items": 0, "skipped": []}
    raw = read_source(f, rel, ADAPTER)
    if raw is None:
        return [], {"skipped_items": 0, "skipped": []}
    text = strip_js_comments(raw)
    # 前缀解析用整包文本；注册点仍只取本文件（避免同一条端点被每个文件各报一次）。
    pkg_text = _go_package_text(root, f)
    scopes, _pkg_unknown = _go_group_prefixes(pkg_text)
    # 把本文件在包文本里的偏移换算出来，注册点按该偏移取作用域。
    base = pkg_text.find(text)
    if base < 0:
        base = 0
    items: list[dict] = []
    skipped_rows: list[tuple[int, str, str]] = []  # (行号, 方法, 原因)

    for m in GO_METHOD_RE.finditer(text):
        line_no = text.count("\n", 0, m.start()) + 1
        path = m.group("path")
        # 路由路径必须以 / 开头；q.Get("delay_ms") 这类 query 读取不是路由
        if not path.startswith("/"):
            continue
        recv = m.group("recv")
        method = m.group("verb").upper()
        known, unknown = _scope_at(scopes, base + m.start())
        key = recv.rsplit(".", 1)[-1] if "." in recv else recv
        if "." in recv or key in unknown:
            skipped_rows.append((line_no, method, f"路由组 {recv} 的前缀无法静态确定（{path}）"))
            continue
        items.append({
            "method": method,
            "path": _join_route(known.get(key) or "", path),
            "summary": None,
            "source_module": rel,
            "source_file": f"{rel}:{line_no}",
        })
    for m in GO_HANDLE_RE.finditer(text):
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
    coverage = {"skipped_items": 0, "skipped": []}
    if skipped_rows:
        coverage["skipped_items"] = len(skipped_rows)
        coverage["skipped"].append({
            "file": rel,
            "reason": "；".join(sorted({reason for _, _, reason in skipped_rows})),
            "items": len(skipped_rows),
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


def extract_nest_routes(root: Path, f: Path) -> list[dict]:
    """NestJS / Midway `@Controller` + `@Get/@Post/...` → api items。

    类级 `@Controller('prefix')` 作 base path；方法级 `@All` 记 ANY；无路径参数记空串。
    只处理含 `@Controller` 的 TS/JS 文件，避免把任意装饰器当路由。
    """
    rel = f.relative_to(root).as_posix()
    raw = read_source(f, rel, ADAPTER)
    if raw is None:
        return []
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


def uses_runtime_schema(text: str) -> bool:
    """文件里是否有**真实的**运行时 schema 构造调用（AST `Call` 节点）。

    字符串 / 注释 / 正则源码不是证据；`from fastapi import FastAPI as App` 的别名也算。
    解析失败由调用方 WARN 跳过——注释里的字面量曾把适配器自己认成描述源
    （2026-10-29 issue #46），退回文本匹配会把该缺陷原样带回。
    """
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
        if isinstance(fn, ast.Name) and fn.id in names:
            return True
        if isinstance(fn, ast.Attribute) and fn.attr in names:
            return True
    return False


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
    items: list[dict] = []
    # 覆盖缺口（RFC-20261214-02 R7）：与 routes 的 `route_coverage.skipped` 同形。
    api_coverage: dict = {"skipped_items": 0, "skipped": []}
    for f in iter_scope_files(root, suffixes, scope):
        rel = f.relative_to(root).as_posix()
        if f.suffix == ".py":
            text = read_source(f, rel, ADAPTER)
            if text is None:
                continue
            if not TEST_PATH_RE.search(rel) and any(n in text for n in RUNTIME_SCHEMA_CALLS):
                try:
                    if uses_runtime_schema(text):
                        schema_sources.append(rel)
                except (SyntaxError, ValueError) as e:
                    print(f"WARN[{ADAPTER}]: 跳过无法解析的文件 {rel}（运行时 schema 探测）: {e}",
                          file=sys.stderr)
            items.extend(extract_py_routes(root, f))
        elif f.suffix == ".pyxl":
            items.extend(extract_actions(root, f))
        elif f.suffix == ".java":
            items.extend(extract_java_routes(root, f))
        elif f.suffix == ".go":
            go_items, go_cov = extract_go_routes(root, f)
            items.extend(go_items)
            if go_cov["skipped"]:
                api_coverage["skipped_items"] += go_cov["skipped_items"]
                api_coverage["skipped"].extend(go_cov["skipped"])
        else:
            items.extend(extract_js_routes(root, f))
            items.extend(extract_ts_rpc(root, f))
            items.extend(extract_nest_routes(root, f))

    if desc_files or schema_sources:
        # 转指针形态 = 整体丢弃已抽到的 items ⇒ 必须出声，绝不静默清空
        # （2026-10-15 补：探测到运行时 schema 信号也会走到这里；2026-10-29 起信号只认
        # AST 构造调用，注释/字符串/正则源码不再触发——issue #46。不出声的话用户看到的是
        # 「接口清单是空的」而无从查因）。
        entry = desc_files[0] if desc_files else "/openapi.json"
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
    print(f"[{ADAPTER}] 扫描面：{scope.describe()}")
    write_json(ADAPTER, args.out, payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
