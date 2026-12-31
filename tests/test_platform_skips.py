#!/usr/bin/env python3
"""Static + AST + four-environment skip governance verifier and self-tests (RFC §3.3)."""
from __future__ import annotations

import ast
import datetime
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
PKG_ROOT = TESTS_DIR.parent
DISPATCH_SCRIPTS_DIR = PKG_ROOT / ".github" / "scripts"
for _p in (str(TESTS_DIR), str(DISPATCH_SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _platform import VALID_ENV_LABELS, VALID_SKIP_KINDS, env_label  # noqa: E402
import pytest_dispatch  # noqa: E402


def _norm_nodeid(raw: object) -> str:
    """复用采集侧的只归一化路径段实现（避免两份逻辑漂移）。"""
    return pytest_dispatch._norm_rel(str(raw))

FIXED_KINDS = frozenset({"platform_exclusive", "capability_missing", "dependency_missing"})
ALL_SKIP_KINDS = FIXED_KINDS | frozenset({"runtime_guard"})
MAX_EXPIRES_DAYS = {
    "platform_exclusive": 180,
    "capability_missing": 30,
    "dependency_missing": 30,
    "runtime_guard": 30,
}


@dataclass(frozen=True)
class SkipDecl:
    scope: str  # "module" or "tests/test_x.py::test_fn" or "tests/test_x.py::Class::test_fn"
    source_kind: str  # decorator | pytestmark | call | param_mark | importorskip | collection_skip
    kind: str | None  # explicit kind when declared via platform_skip, else None
    expected_on: tuple[str, ...] | None
    reason_present: bool
    lineno: int


def _eval_string_seq(node: ast.AST) -> tuple[str, ...] | None:
    if isinstance(node, ast.Name) and node.id == "VALID_ENV_LABELS":
        return VALID_ENV_LABELS
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        out: list[str] = []
        for elt in node.elts:
            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                out.append(elt.value)
            else:
                return None
        return tuple(out)
    return None


def _is_nonempty_reason_expr(node: ast.AST | None) -> bool:
    if node is None:
        return False
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str) and bool(node.value.strip())
    return True


def _extract_platform_skip_meta(call: ast.Call) -> tuple[str | None, tuple[str, ...] | None, bool]:
    kw = {k.arg: k.value for k in call.keywords if k.arg}
    kind_node = kw.get("kind")
    kind_val = (
        kind_node.value
        if isinstance(kind_node, ast.Constant) and isinstance(kind_node.value, str)
        else None
    )
    exp_node = kw.get("expected_on")
    exp_val = _eval_string_seq(exp_node) if exp_node is not None else None
    reason_ok = _is_nonempty_reason_expr(kw.get("reason"))
    return kind_val, exp_val, reason_ok


def _classify_marker_expr(expr: ast.AST) -> tuple[str | None, str | None, tuple[str, ...] | None, bool]:
    """Return (decl_type_or_None, kind, expected_on, reason_ok)."""
    if isinstance(expr, ast.Call):
        fn_name = ast.unparse(expr.func)
        if fn_name == "platform_skip":
            k, exp, rok = _extract_platform_skip_meta(expr)
            return ("platform_skip", k, exp, rok)
        if fn_name in ("pytest.mark.skip", "mark.skip", "pytest.mark.skipif", "mark.skipif",
                       "unittest.skip", "unittest.skipIf", "unittest.skipUnless"):
            kw = {k.arg: k.value for k in expr.keywords if k.arg}
            if "reason" in kw:
                rok = _is_nonempty_reason_expr(kw["reason"])
            elif fn_name.endswith(".skip") and expr.args:
                rok = _is_nonempty_reason_expr(expr.args[0])
            elif fn_name.endswith("skipIf") or fn_name.endswith("skipUnless"):
                rok = _is_nonempty_reason_expr(expr.args[1] if len(expr.args) > 1 else None)
            else:
                rok = False
            return ("skip_marker", None, None, rok)
        if fn_name in ("pytest.mark.xfail", "mark.xfail"):
            return ("xfail", None, None, True)
    elif isinstance(expr, ast.Attribute) and expr.attr in ("skip", "skipif"):
        return ("skip_marker", None, None, False)
    return (None, None, None, True)


def _is_fixture_decorator(dec: ast.AST) -> bool:
    s = ast.unparse(dec)
    return "fixture" in s


_REPORT_NEWLINE_MARK = "报告写盘换行"
_NEW_RECORD = "_support.bug_record.new_record"
_SHA = "hashlib.sha256"
_CTRL = (
    ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.If, ast.For, ast.AsyncFor,
    ast.While, ast.With, ast.AsyncWith, ast.Try, ast.Match, getattr(ast, "TryStar", ast.Match),
)

def _utf8(value: object) -> bool:
    if not isinstance(value, str):
        return False
    return value.lower().replace("_", "").replace("-", "") in {"utf8", "u8", "utf"}

def _resolve(expr: ast.AST, aliases: dict[str, str]) -> str | None:
    if not isinstance(expr, (ast.Name, ast.Attribute)):
        return None
    parts = ast.unparse(expr).split(".")
    base = aliases.get(parts[0])
    return ".".join([base, *parts[1:]]) if base else None

def _nested_defs(stmts: list[ast.stmt]):
    stack = list(reversed(stmts))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node
        elif not isinstance(node, ast.Lambda):
            stack.extend(reversed(list(ast.iter_child_nodes(node))))

def _scope_info(stmts: list[ast.stmt], args: ast.arguments | None = None):
    params = []
    if args is not None:
        params = [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]
        params += [a.arg for a in (args.vararg, args.kwarg) if a]
    imports, counts, shadowed = {}, {p: 1 for p in params}, set(params)

    def visit(node: ast.AST) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            shadowed.add(node.name)
            counts[node.name] = counts.get(node.name, 0) + 1
            return
        if isinstance(node, ast.Lambda):
            return
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                if a.name == "*":
                    continue
                if isinstance(node, ast.Import):
                    name = a.asname or a.name.split(".", 1)[0]
                    path = a.name if a.asname else name
                else:
                    name = a.asname or a.name
                    path = f"{node.module}.{a.name}" if node.module else a.name
                counts[name] = counts.get(name, 0) + 1
                imports[name] = path
            return
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            shadowed.add(node.id)
            counts[node.id] = counts.get(node.id, 0) + 1
        for child in ast.iter_child_nodes(node):
            visit(child)

    for stmt in stmts:
        visit(stmt)
    return {k: v for k, v in imports.items() if k not in shadowed}, counts, shadowed

def _literal_str(expr: ast.AST, use_idx: int, counts: dict[str, int],
                 assigns: dict[str, tuple[int, ast.AST]]) -> str | None:
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    if not isinstance(expr, ast.Name) or counts.get(expr.id) != 1:
        return None
    got = assigns.get(expr.id)
    if got and got[0] < use_idx and isinstance(got[1], ast.Constant) and isinstance(got[1].value, str):
        return got[1].value
    return None

def _sha_bytes(expr: ast.AST, use_idx: int, aliases: dict[str, str],
               counts: dict[str, int], assigns: dict[str, tuple[int, ast.AST]]) -> bytes | None:
    if isinstance(expr, ast.Name):
        got = assigns.get(expr.id) if counts.get(expr.id) == 1 else None
        if not got or got[0] >= use_idx:
            return None
        use_idx, expr = got
    if not (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute)
            and expr.func.attr == "hexdigest") or expr.args or expr.keywords:
        return None
    call = expr.func.value
    if not (isinstance(call, ast.Call) and len(call.args) == 1 and not call.keywords
            and not isinstance(call.args[0], ast.Starred) and _resolve(call.func, aliases) == _SHA):
        return None
    arg = call.args[0]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, bytes):
        return arg.value
    if not (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
            and arg.func.attr == "encode" and not arg.keywords and len(arg.args) <= 1):
        return None
    if arg.args and not (isinstance(arg.args[0], ast.Constant) and _utf8(arg.args[0].value)):
        return None
    text = _literal_str(arg.func.value, use_idx, counts, assigns)
    return text.encode() if text is not None else None

def _sha_arg(call: ast.Call) -> ast.AST | None:
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return None
    kw = {k.arg: k.value for k in call.keywords}
    if "report_sha256" in kw:
        return None if len(call.args) >= 4 else kw["report_sha256"]
    return call.args[3] if len(call.args) >= 4 else None

def _write_info(call: ast.Call):
    if not (isinstance(call.func, ast.Attribute) and call.func.attr == "write_text"):
        return None
    if (any(isinstance(a, ast.Starred) for a in call.args) or len(call.args) > 4
            or any(k.arg is None for k in call.keywords)):
        return None
    slots = ("data", "encoding", "errors", "newline")
    vals = {slots[i]: arg for i, arg in enumerate(call.args)}
    for k in call.keywords:
        if k.arg not in slots or k.arg in vals:
            return None
        vals[k.arg] = k.value
    if "data" not in vals:
        return None
    enc = vals.get("encoding")
    nl = vals.get("newline", ast.Constant(value=None))
    return (vals["data"], isinstance(enc, ast.Constant) and _utf8(enc.value),
            isinstance(nl, ast.Constant) and nl.value is None)

def _check_report_newline_hash(tree: ast.AST, rel: str, errors: list[str]) -> None:
    seen: set[int] = set()

    def visit(stmts: list[ast.stmt], inherited: dict[str, str], kind: str = "module",
              args: ast.arguments | None = None) -> None:
        imports, counts, shadowed = _scope_info(stmts, args)
        aliases = {**inherited, **imports}
        for name in shadowed:
            aliases.pop(name, None)
        assigns: dict[str, tuple[int, ast.AST]] = {}
        writes: list[tuple[int, ast.Call]] = []
        records: list[tuple[int, ast.Call]] = []
        for idx, stmt in enumerate(stmts):
            if isinstance(stmt, _CTRL):
                continue
            if (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)):
                assigns.setdefault(stmt.targets[0].id, (idx, stmt.value))
            elif (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name)
                  and stmt.value is not None):
                assigns.setdefault(stmt.target.id, (idx, stmt.value))
            for call in ast.walk(stmt):
                if isinstance(call, ast.Call):
                    if isinstance(call.func, ast.Attribute) and call.func.attr == "write_text":
                        writes.append((idx, call))
                    if _resolve(call.func, aliases) == _NEW_RECORD:
                        records.append((idx, call))
        for idx, call in records:
            if id(call) in seen:
                continue
            seen.add(id(call))
            arg = _sha_arg(call)
            if arg is None:
                continue
            digest = _sha_bytes(arg, idx, aliases, counts, assigns)
            if digest is None or b"\n" not in digest:
                continue
            hits = []
            for widx, wcall in writes:
                info = _write_info(wcall)
                if not info:
                    continue
                text = _literal_str(info[0], widx, counts, assigns)
                if text is not None and text.encode() == digest:
                    hits.append((wcall, info[1], info[2]))
            if len(hits) == 1 and hits[0][1] and hits[0][2]:
                wline = hits[0][0].lineno
                errors.append(
                    f"{rel}:{call.lineno} {_REPORT_NEWLINE_MARK}未固定 LF：new_record 的 report_sha256 "
                    f"基于内存 UTF-8/LF 摘要，但同一直线代码块中唯一对应的 write_text（{rel}:{wline}）"
                    f"使用默认换行；请改用 write_bytes(...) 或 write_text(..., "
                    f"encoding='utf-8', newline='\\n') 配 read_bytes() 计算 sha256")
        child_inherited = inherited if kind == "class" else aliases
        for child in _nested_defs(stmts):
            if isinstance(child, ast.ClassDef):
                visit(child.body, child_inherited, "class")
            else:
                visit(child.body, child_inherited, "function", child.args)

    visit(tree.body, {})

def inspect_test_file_ast(path: Path, root: Path) -> tuple[list[SkipDecl], list[str], list[str]]:
    """Inspect a test file via AST.

    Returns (skip_declarations, hygiene_errors, xfail_markers).
    """
    rel = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    decls: list[SkipDecl] = []
    errors: list[str] = []
    xfails: list[str] = []

    imported_skip_aliases: set[str] = set()
    imported_xfail_aliases: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "pytest":
            for alias in node.names:
                name = alias.asname or alias.name
                if alias.name in ("skip", "importorskip"):
                    imported_skip_aliases.add(name)
                elif alias.name == "xfail":
                    imported_xfail_aliases.add(name)

        # Ban raw os.name / sys.platform / platform.system in tests/test_*.py
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name):
                if node.value.id == "os" and node.attr == "name":
                    errors.append(f"{rel}:{node.lineno} 禁止裸用 os.name，请改用 tests/_platform.py helper")
                elif node.value.id == "sys" and node.attr == "platform":
                    errors.append(f"{rel}:{node.lineno} 禁止裸用 sys.platform，请改用 tests/_platform.py helper")
                elif node.value.id == "platform" and node.attr == "system":
                    errors.append(f"{rel}:{node.lineno} 禁止裸用 platform.system，请改用 tests/_platform.py helper")

    def _handle_marker_list(expr: ast.AST, scope: str, source_kind: str, lineno: int) -> None:
        items = expr.elts if isinstance(expr, (ast.List, ast.Tuple)) else [expr]
        for item in items:
            dtype, kind, exp_on, rok = _classify_marker_expr(item)
            if dtype == "xfail":
                xfails.append(f"{scope}:{lineno}")
                continue
            if dtype is None:
                continue
            if not rok:
                errors.append(f"{rel}:{lineno} skip 声明缺少非空 reason")
            if dtype == "platform_skip":
                if kind not in ALL_SKIP_KINDS:
                    errors.append(f"{rel}:{lineno} platform_skip 未知 kind={kind!r}")
                if exp_on is None or any(e not in VALID_ENV_LABELS for e in exp_on):
                    errors.append(f"{rel}:{lineno} platform_skip 非法 expected_on={exp_on!r}")
                elif kind == "runtime_guard" and set(exp_on) != set(VALID_ENV_LABELS):
                    errors.append(f"{rel}:{lineno} runtime_guard 禁止缩窄 expected_on={exp_on!r}")
            decls.append(SkipDecl(scope, source_kind, kind, exp_on, rok, lineno))

    def _scan_body_calls(stmts: list[ast.stmt], owner_scope: str, *, allow_skip_calls: bool, in_module_top: bool = False) -> None:
        for stmt in stmts:
            # Do not descend into nested functions/classes here; handled by outer walker
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for sub in ast.walk(stmt):
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                if isinstance(sub, ast.Call):
                    fn = ast.unparse(sub.func)
                    if fn in ("pytest.xfail", "xfail") or fn in imported_xfail_aliases:
                        xfails.append(f"{owner_scope}:{sub.lineno}")
                        continue
                    is_col_skip = fn == "pytest.importorskip" or fn == "importorskip"
                    is_skip_call = (
                        fn in ("pytest.skip", *imported_skip_aliases)
                        or fn.endswith(".skipTest")
                    )
                    if is_col_skip or is_skip_call:
                        kw = {k.arg: k.value for k in sub.keywords if k.arg}
                        allow_mod = (
                            isinstance(kw.get("allow_module_level"), ast.Constant)
                            and kw["allow_module_level"].value is True
                        )
                        if in_module_top and (is_col_skip or allow_mod):
                            decls.append(
                                SkipDecl(rel, "collection_skip", None, None, True, sub.lineno)
                            )
                            continue
                        if not allow_skip_calls:
                            errors.append(
                                f"{rel}:{sub.lineno} helper 函数内禁止隐藏 {fn}()，请改用测试装饰器/返回状态"
                            )
                            continue
                        if is_col_skip:
                            decls.append(
                                SkipDecl(owner_scope, "importorskip", None, None, True, sub.lineno)
                            )
                            continue
                        reason_node = kw.get("reason") or (sub.args[0] if sub.args else None)
                        rok = _is_nonempty_reason_expr(reason_node)
                        if not rok:
                            errors.append(f"{rel}:{sub.lineno} {fn}() 缺少非空 reason")
                        decls.append(SkipDecl(owner_scope, "call", None, None, rok, sub.lineno))
                elif isinstance(sub, ast.Raise) and sub.exc is not None:
                    exc_name = ast.unparse(sub.exc.func if isinstance(sub.exc, ast.Call) else sub.exc)
                    if exc_name in ("SkipTest", "unittest.SkipTest"):
                        if not allow_skip_calls:
                            errors.append(f"{rel}:{sub.lineno} helper 内禁止隐藏 SkipTest")
                        else:
                            reason_node = (
                                sub.exc.args[0]
                                if isinstance(sub.exc, ast.Call) and sub.exc.args
                                else None
                            )
                            rok = _is_nonempty_reason_expr(reason_node)
                            if not rok:
                                errors.append(f"{rel}:{sub.lineno} SkipTest 缺少非空 reason")
                            decls.append(SkipDecl(owner_scope, "call", None, None, rok, sub.lineno))

    # Top-level module traversal
    _scan_body_calls(tree.body, rel, allow_skip_calls=False, in_module_top=True)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
                _handle_marker_list(node.value, rel, "pytestmark", node.lineno)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            is_test = node.name.startswith("test_")
            is_fix = any(_is_fixture_decorator(d) for d in node.decorator_list)
            fn_scope = f"{rel}::{node.name}" if is_test else rel
            for dec in node.decorator_list:
                _handle_marker_list(dec, fn_scope, "decorator", dec.lineno)
                if isinstance(dec, ast.Call) and ast.unparse(dec.func) in (
                    "pytest.mark.parametrize", "mark.parametrize"
                ):
                    for sub in ast.walk(dec):
                        if isinstance(sub, ast.Call) and ast.unparse(sub.func) in (
                            "pytest.param", "param"
                        ):
                            pkw = {k.arg: k.value for k in sub.keywords if k.arg}
                            if "marks" in pkw:
                                _handle_marker_list(pkw["marks"], fn_scope, "param_mark", sub.lineno)
            _scan_body_calls(node.body, fn_scope, allow_skip_calls=(is_test or is_fix))
        elif isinstance(node, ast.ClassDef):
            cls_scope = f"{rel}::{node.name}"
            for dec in node.decorator_list:
                _handle_marker_list(dec, rel, "decorator", dec.lineno)
            for c_stmt in node.body:
                if isinstance(c_stmt, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "pytestmark" for t in c_stmt.targets
                ):
                    _handle_marker_list(c_stmt.value, rel, "pytestmark", c_stmt.lineno)
                elif isinstance(c_stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    is_test = c_stmt.name.startswith("test_")
                    is_fix = any(_is_fixture_decorator(d) for d in c_stmt.decorator_list)
                    m_scope = f"{cls_scope}::{c_stmt.name}" if is_test else rel
                    for dec in c_stmt.decorator_list:
                        _handle_marker_list(dec, m_scope, "decorator", dec.lineno)
                    _scan_body_calls(c_stmt.body, m_scope, allow_skip_calls=(is_test or is_fix))

    _check_report_newline_hash(tree, rel, errors)

    return decls, errors, xfails


def load_collected_fixtures(root: Path) -> dict[str, tuple[set[str], set[str]]]:
    """Load and schema-validate tests/fixtures/platform_collected/<env>.json for all 4 envs."""
    from scripts.sync_artifacts import platform_nodes

    col_dir = root / "tests" / "fixtures" / "platform_collected"
    common = json.loads((col_dir / "common.json").read_text(encoding="utf-8"))["nodes"]
    assert isinstance(common, list) and len(common) == len(set(common))
    out: dict[str, tuple[set[str], set[str]]] = {}
    for env in VALID_ENV_LABELS:
        f = col_dir / f"{env}.json"
        if not f.is_file():
            raise AssertionError(f"缺少收集基面 fixture：{f}")
        data = json.loads(f.read_text(encoding="utf-8"))
        if data.get("env") != env:
            raise AssertionError(f"{f} env 字段={data.get('env')!r} != {env!r}")
        nodes = platform_nodes(set(common), data, env)
        col_skips = data.get("collection_skipped_modules")
        if not isinstance(col_skips, list):
            raise AssertionError(f"{f} 缺少列表字段 collection_skipped_modules")
        node_set = {_norm_nodeid(n) for n in nodes}
        if not node_set and not col_skips:
            raise AssertionError(f"{f} nodes 与 collection_skipped_modules 同时为空")
        col_set = {
            _norm_nodeid(item["module"] if isinstance(item, dict) else item)
            for item in col_skips
        }
        out[env] = (node_set, col_set)
    return out


def validate_manifest_and_repo(
    root: Path,
    *,
    today: datetime.date | None = None,
    check_live_collect: bool = False,
) -> dict:
    """Validate partition, manifest entries across all 4 collected fixtures, AST coverage, and baselines."""
    now_day = today or datetime.date.today()
    manifest_path = root / "tests" / "platform_skips.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # 1. Exact disjoint partition over all tests/test_*.py
    actual_files = {p.relative_to(root).as_posix() for p in sorted((root / "tests").glob("test_*.py"))}
    prod_list = list(manifest.get("product_path_modules") or [])
    non_prod_list = list(manifest.get("non_product_modules") or [])
    prod = set(prod_list)
    non_prod = set(non_prod_list)
    if len(prod_list) != len(prod) or len(non_prod_list) != len(non_prod):
        raise AssertionError("分区清单中存在重复模块")
    overlap = prod & non_prod
    if overlap:
        raise AssertionError(f"product_path_modules 与 non_product_modules 存在交集：{sorted(overlap)}")
    union = prod | non_prod
    if union != actual_files:
        missing = sorted(actual_files - union)
        extra = sorted(union - actual_files)
        raise AssertionError(f"模块分区未严格等于全部 tests/test_*.py：missing={missing}, extra={extra}")

    core_mods = list(manifest.get("core_product_modules") or [])
    if not set(core_mods).issubset(prod):
        raise AssertionError("core_product_modules 必须属于 product_path_modules")

    maintainers = set(manifest.get("maintainers") or [])
    if not maintainers:
        raise AssertionError("platform_skips.json 必须声明非空 maintainers 白名单")

    fixtures = load_collected_fixtures(root)
    if check_live_collect and os.environ.get("ATLAS_TEST_ENV"):
        cur_env = env_label()
        live_nodes = set(pytest_dispatch.count_collected(["tests/"], root))
        fix_nodes, _ = fixtures[cur_env]
        if live_nodes != fix_nodes:
            only_live = sorted(live_nodes - fix_nodes)[:10]
            only_fix = sorted(fix_nodes - live_nodes)[:10]
            raise AssertionError(
                f"{cur_env} 实时 collected 与 platform_collected/{cur_env}.json 漂移："
                f"+{only_live} / -{only_fix}"
            )

    all_fixture_nodes = set().union(*(v[0] for v in fixtures.values()))
    all_fixture_col_skips = set().union(*(v[1] for v in fixtures.values()))

    # 2. Entry metadata + four-env mapping validation
    entries = list(manifest.get("entries") or [])
    seen_nodes: set[str] = set()
    entries_by_node: dict[str, dict] = {}
    triage_cache: dict[Path, str] = {}

    for idx, entry in enumerate(entries):
        node = _norm_nodeid(entry.get("node") or "").strip()
        kind = str(entry.get("kind") or "").strip()
        exp_on = list(entry.get("expected_on") or [])
        reason = str(entry.get("reason") or "").strip()
        owner = str(entry.get("owner") or "").strip()
        expires_raw = str(entry.get("expires") or "").strip()
        triage_ref = str(entry.get("triage_ref") or "").strip()

        if not node:
            raise AssertionError(f"entries[{idx}] node 为空")
        if node in seen_nodes:
            raise AssertionError(f"entries 存在重复 node：{node}")
        seen_nodes.add(node)
        entries_by_node[node] = entry

        if kind not in ALL_SKIP_KINDS:
            raise AssertionError(f"{node} 未知 kind={kind!r}")
        if not reason:
            raise AssertionError(f"{node} 缺少 reason")
        if owner not in maintainers:
            raise AssertionError(f"{node} owner={owner!r} 不在 maintainers 白名单 {sorted(maintainers)}")
        if not exp_on or any(e not in VALID_ENV_LABELS for e in exp_on):
            raise AssertionError(f"{node} 非法 expected_on={exp_on!r}")
        if kind == "runtime_guard" and set(exp_on) != set(VALID_ENV_LABELS):
            raise AssertionError(f"{node} runtime_guard 的 expected_on 必须为四环境全集")

        try:
            exp_date = datetime.date.fromisoformat(expires_raw)
        except ValueError as exc:
            raise AssertionError(f"{node} expires 格式错误：{expires_raw!r}") from exc
        if exp_date < now_day:
            raise AssertionError(f"{node} 已过期：expires={exp_date} < {now_day}")
        max_days = MAX_EXPIRES_DAYS[kind]
        if (exp_date - now_day).days > max_days:
            raise AssertionError(f"{node} ({kind}) expires={exp_date} 超过最长允许 {max_days} 天")

        if "#" not in triage_ref:
            raise AssertionError(f"{node} triage_ref 必须含 #anchor：{triage_ref!r}")
        ref_file_str, anchor = triage_ref.split("#", 1)
        ref_path = (root / ref_file_str).resolve()
        if not ref_path.is_file():
            raise AssertionError(f"{node} triage_ref 文件不存在：{ref_file_str}")
        ref_text = triage_cache.setdefault(ref_path, ref_path.read_text(encoding="utf-8"))
        if f'id="{anchor}"' not in ref_text and f"id='{anchor}'" not in ref_text:
            raise AssertionError(f"{node} triage_ref 锚点 #{anchor} 未在 {ref_file_str} 中找到")

        # Validate mapping against each env fixture
        if "::" not in node:
            for e in exp_on:
                nodes_e, cols_e = fixtures[e]
                if not any(n.startswith(f"{node}::") for n in nodes_e) and node not in cols_e:
                    raise AssertionError(f"模块条目 {node} 在 {e} 无 collected 节点也非 collection skip")
        elif node.endswith("::<collection-skip>"):
            mod = node.split("::", 1)[0]
            for e in exp_on:
                if mod not in fixtures[e][1]:
                    raise AssertionError(f"collection skip 条目 {node} 在 {e} 不在 collection_skipped_modules")
        else:
            if kind in FIXED_KINDS:
                for e in exp_on:
                    if node not in fixtures[e][0]:
                        raise AssertionError(f"fixed 条目 {node} 在 {e} 不存在于 collected 节点集")
            else:
                if node not in all_fixture_nodes:
                    raise AssertionError(f"runtime_guard 条目 {node} 在四环境 collected 节点集中均不存在")

    # 3. AST scan across ALL tests/test_*.py
    all_decls: list[tuple[str, SkipDecl]] = []
    hygiene_errors: list[str] = []
    for tf in sorted(actual_files):
        decls, errs, _ = inspect_test_file_ast(root / tf, root)
        hygiene_errors.extend(errs)
        for d in decls:
            all_decls.append((tf, d))
    if hygiene_errors:
        raise AssertionError("测试 skip/平台卫生检查失败：\n  " + "\n  ".join(hygiene_errors))

    # Every core product module must have ZERO skip declarations
    for cmod in core_mods:
        core_decls = [d for tf, d in all_decls if tf == cmod]
        if core_decls:
            raise AssertionError(f"核心产品模块 {cmod} 禁止任何 skip 声明：{core_decls}")

    # Every AST declaration must be accounted for in manifest entries, and platform_skip metadata must match
    for tf, d in all_decls:
        if d.scope == tf:
            # module-level pytestmark or collection_skip
            if d.source_kind == "collection_skip":
                col_key = f"{tf}::<collection-skip>"
                if col_key not in entries_by_node and tf not in entries_by_node:
                    raise AssertionError(f"{tf}:{d.lineno} collection skip 未登记：{col_key}")
            else:
                if tf not in entries_by_node:
                    raise AssertionError(f"{tf}:{d.lineno} 模块级 skip 未登记：{tf}")
                ent = entries_by_node[tf]
                if d.kind and ent["kind"] != d.kind:
                    raise AssertionError(f"{tf} manifest kind={ent['kind']} != AST {d.kind}")
                if d.expected_on and set(ent["expected_on"]) != set(d.expected_on):
                    raise AssertionError(f"{tf} manifest expected_on != AST {d.expected_on}")
        else:
            matched_entries: list[dict] = []
            if tf in entries_by_node:
                matched_entries.append(entries_by_node[tf])
            if d.scope in entries_by_node:
                matched_entries.append(entries_by_node[d.scope])
            param_prefix = f"{d.scope}["
            param_nodes = sorted(n for n in all_fixture_nodes if n.startswith(param_prefix))
            if param_nodes:
                if not all(n in entries_by_node for n in param_nodes) and tf not in entries_by_node:
                    missing_p = [n for n in param_nodes if n not in entries_by_node]
                    raise AssertionError(f"{tf}:{d.lineno} 参数化节点未全部登记：{missing_p}")
                matched_entries.extend(entries_by_node[n] for n in param_nodes if n in entries_by_node)
            if not matched_entries:
                raise AssertionError(f"{tf}:{d.lineno} 未在 platform_skips.json 登记：{d.scope}")
            if d.source_kind == "decorator" and d.kind and d.scope in entries_by_node:
                ent = entries_by_node[d.scope]
                if ent["kind"] != d.kind:
                    raise AssertionError(f"{d.scope} manifest kind={ent['kind']} != AST {d.kind}")
                if d.expected_on and set(ent["expected_on"]) != set(d.expected_on):
                    raise AssertionError(f"{d.scope} manifest expected_on != AST {d.expected_on}")

    # 4. Baselines accounting across all 4 environments
    baselines = manifest.get("baselines") or {}
    if set(baselines) != set(VALID_ENV_LABELS):
        raise AssertionError(f"baselines 环境键不完整：{set(baselines)}")

    summary: dict[str, dict[str, int]] = {}
    for env in VALID_ENV_LABELS:
        b = baselines[env]
        nodes_e, cols_e = fixtures[env]
        if b.get("collected") != len(nodes_e):
            raise AssertionError(f"{env} baseline.collected={b.get('collected')} != fixture {len(nodes_e)}")
        if not isinstance(b.get("raw_01e74c0_collected"), int) or b["raw_01e74c0_collected"] <= 0:
            raise AssertionError(f"{env} 缺少有效的 raw_01e74c0_collected")

        fixed_exp, runtime_guards = pytest_dispatch._expand_fixed_entries(
            manifest, env, nodes_e, cols_e
        )
        # Expand registered runtime_guard modules too for validation
        registered_guard_nodes: set[str] = set()
        for rnode in runtime_guards:
            if "::" in rnode:
                registered_guard_nodes.add(rnode)
            else:
                registered_guard_nodes.update(n for n in nodes_e if n.startswith(f"{rnode}::"))
                if rnode in cols_e:
                    registered_guard_nodes.add(f"{rnode}::<collection-skip>")

        triggered = set(b.get("triggered_runtime_guards") or [])
        unregistered_trig = triggered - registered_guard_nodes
        if unregistered_trig:
            raise AssertionError(f"{env} triggered_runtime_guards 含未登记节点：{sorted(unregistered_trig)}")
        overlap_ft = fixed_exp & triggered
        if overlap_ft:
            raise AssertionError(f"{env} fixed_expected 与 triggered_runtime_guards 重叠：{sorted(overlap_ft)}")

        total_skipped = fixed_exp | triggered
        if b.get("accepted_skips") != len(total_skipped):
            raise AssertionError(
                f"{env} accepted_skips={b.get('accepted_skips')} != "
                f"|fixed_expanded({len(fixed_exp)}) ∪ triggered_runtime_guards({len(triggered)})|={len(total_skipped)}"
            )

        # Product path modules must NEVER have all collected nodes skipped (including triggered runtime_guards!)
        for pmod in prod_list:
            pmod_nodes = {n for n in nodes_e if n.startswith(f"{pmod}::")}
            if f"{pmod}::<collection-skip>" in total_skipped:
                raise AssertionError(f"{env} 产品路径模块 {pmod} 在收集阶段整模块跳过")
            if pmod_nodes and pmod_nodes.issubset(total_skipped):
                raise AssertionError(f"{env} 产品路径模块 {pmod} 全部 collected 节点均被跳过")

        summary[env] = {
            "fixed_expanded": len(fixed_exp),
            "registered_runtime_guards": len(runtime_guards),
            "triggered_runtime_guards": len(triggered),
            "accepted_skips": b["accepted_skips"],
        }
    return {"manifest": manifest, "summary": summary}


def test_real_repo_platform_skips_and_partition() -> None:
    """M458（RFC-20261231-03 §4）：校验真实仓库完整分区、AST 卫生（含报告写盘换行）、四环境 manifest 与 baselines 对账。"""
    res = validate_manifest_and_repo(PKG_ROOT, check_live_collect=True)
    for env in VALID_ENV_LABELS:
        assert res["summary"][env]["accepted_skips"] >= 0


def test_meta_collection_skip_and_runtime_audit(tmp_path: Path) -> None:
    """元测试：pytest.importorskip 收集阶段跳过用 ::<collection-skip> 规范键精确通过审计。"""
    (tmp_path / "tests" / "fixtures" / "platform_collected").mkdir(parents=True)
    tfile = tmp_path / "tests" / "test_col.py"
    tfile.write_text(
        'import pytest\n'
        'pytest.importorskip("definitely_missing_mod_xyz_999")\n\n'
        'def test_never_collected():\n    assert True\n',
        encoding="utf-8",
    )
    (tmp_path / "tests" / "test_ok.py").write_text(
        'def test_ok():\n    assert True\n',
        encoding="utf-8",
    )
    decls, errs, _ = inspect_test_file_ast(tfile, tmp_path)
    assert errs == []
    assert any(d.source_kind == "collection_skip" and d.scope == "tests/test_col.py" for d in decls)

    out_dir = tmp_path / "out"
    manifest = {
        "product_path_modules": [],
        "non_product_modules": ["tests/test_col.py", "tests/test_ok.py"],
        "core_product_modules": [],
        "maintainers": ["@sunwenzhe"],
        "baselines": {e: {"collected": 1, "accepted_skips": 1} for e in VALID_ENV_LABELS},
        "entries": [
            {
                "node": "tests/test_col.py::<collection-skip>",
                "kind": "dependency_missing",
                "expected_on": list(VALID_ENV_LABELS),
                "reason": "missing optional mod",
            }
        ],
    }
    (tmp_path / "tests" / "platform_skips.json").write_text(json.dumps(manifest), encoding="utf-8")
    rc = pytest_dispatch.run_pytest_with_audit(
        root=tmp_path,
        mode="full",
        env_label="macos",
        job_name="macOS",
        out_dir=out_dir,
    )
    assert rc == 0
    audit = json.loads((out_dir / "skip-audit.json").read_text(encoding="utf-8"))
    assert "tests/test_col.py::<collection-skip>" in audit["skipped_nodes"]


def test_meta_untriggered_runtime_guard_module_expansion_and_multi_env(tmp_path: Path) -> None:
    """元测试：未触发 runtime_guard 不报错、模块条目展开多节点、多环境 expected_on、统计口径拆分。"""
    manifest = {
        "product_path_modules": ["tests/test_prod.py"],
        "non_product_modules": ["tests/test_mod.py"],
        "core_product_modules": [],
        "baselines": {e: {"collected": 4, "accepted_skips": 0} for e in VALID_ENV_LABELS},
        "entries": [
            {
                "node": "tests/test_mod.py",
                "kind": "platform_exclusive",
                "expected_on": ["windows-git-bash", "windows-native"],
                "reason": "POSIX module",
            },
            {
                "node": "tests/test_prod.py::test_guard",
                "kind": "runtime_guard",
                "expected_on": list(VALID_ENV_LABELS),
                "reason": "optional condition",
            },
        ],
    }
    nodes = [
        "tests/test_mod.py::test_1",
        "tests/test_mod.py::test_2",
        "tests/test_prod.py::test_guard",
        "tests/test_prod.py::test_main",
    ]
    # On windows-native + windows-git-bash, module expands to 2 nodes; untriggered guard not required
    for win_env in ("windows-git-bash", "windows-native"):
        ok, errs = pytest_dispatch.audit_check(
            env_label=win_env,
            audit_data={
                "collected_nodes": nodes,
                "collection_skips": [],
                "skipped_nodes": ["tests/test_mod.py::test_1", "tests/test_mod.py::test_2"],
                "empty_reasons": [],
            },
            manifest=manifest,
            mode="full",
        )
        assert ok, errs
        # Missing one expanded node must fail
        ok_bad, _ = pytest_dispatch.audit_check(
            env_label=win_env,
            audit_data={
                "collected_nodes": nodes,
                "collection_skips": [],
                "skipped_nodes": ["tests/test_mod.py::test_1"],
                "empty_reasons": [],
            },
            manifest=manifest,
            mode="full",
        )
        assert not ok_bad

    # On macos, fixed expected is empty and untriggered runtime_guard is allowed
    ok_mac, errs_mac = pytest_dispatch.audit_check(
        env_label="macos",
        audit_data={
            "collected_nodes": nodes,
            "collection_skips": [],
            "skipped_nodes": [],
            "empty_reasons": [],
        },
        manifest=manifest,
        mode="full",
    )
    assert ok_mac, errs_mac


def test_meta_product_module_all_skipped_via_runtime_guard_fails_red() -> None:
    """元测试：产品路径模块即使通过已登记且触发的 runtime_guard 全部跳过，仍必须判红。"""
    manifest = {
        "product_path_modules": ["tests/test_prod.py"],
        "non_product_modules": [],
        "core_product_modules": [],
        "entries": [
            {
                "node": "tests/test_prod.py::test_a",
                "kind": "runtime_guard",
                "expected_on": list(VALID_ENV_LABELS),
                "reason": "guard a",
            },
            {
                "node": "tests/test_prod.py::test_b",
                "kind": "runtime_guard",
                "expected_on": list(VALID_ENV_LABELS),
                "reason": "guard b",
            },
        ],
    }
    ok, errs = pytest_dispatch.audit_check(
        env_label="windows-native",
        audit_data={
            "collected_nodes": ["tests/test_prod.py::test_a", "tests/test_prod.py::test_b"],
            "collection_skips": [],
            "skipped_nodes": ["tests/test_prod.py::test_a", "tests/test_prod.py::test_b"],
            "empty_reasons": [],
        },
        manifest=manifest,
        mode="full",
    )
    assert not ok
    assert any("全部 collected 节点均被跳过" in e for e in errs)


def test_meta_ast_rejects_helper_skip_bare_platform_and_narrow_guard(tmp_path: Path) -> None:
    """元测试：AST 检查拦截 helper 内 skip、裸 os.name/sys.platform、缩窄 runtime_guard、检测 param marks。"""
    (tmp_path / "tests").mkdir(parents=True)
    bad = tmp_path / "tests" / "test_bad.py"
    bad.write_text(
        "import os, sys, pytest\n"
        "from _platform import platform_skip\n\n"
        "def _helper():\n"
        "    pytest.skip('hidden')\n\n"
        "@platform_skip(expected_on=['windows-native'], kind='runtime_guard', reason='narrow')\n"
        "@pytest.mark.parametrize('x', [pytest.param(1, marks=pytest.mark.skip(reason='p'))])\n"
        "def test_bad(x):\n"
        "    if os.name == 'nt' or sys.platform == 'darwin':\n"
        "        pytest.xfail('known')\n",
        encoding="utf-8",
    )
    decls, errs, xfails = inspect_test_file_ast(bad, tmp_path)
    joined = "\n".join(errs)
    assert "helper 函数内禁止隐藏" in joined
    assert "禁止裸用 os.name" in joined
    assert "禁止裸用 sys.platform" in joined
    assert "runtime_guard 禁止缩窄 expected_on" in joined
    assert any(d.source_kind == "param_mark" for d in decls)
    assert len(xfails) == 1


def _crlf_hash_errors(path: Path, root: Path) -> list[str]:
    return [e for e in inspect_test_file_ast(path, root)[1] if "报告写盘换行" in e]


def _crlf_case(tmp_path: Path, name: str, raw: str, pre: str = "") -> tuple[Path, list[str]]:
    path = tmp_path / f"test_{name}.py"
    path.write_text(pre + raw.strip() + "\n", encoding="utf-8", newline="\n")
    return path, _crlf_hash_errors(path, tmp_path)


def test_crlf_hash_reports_historical_beta_shapes(tmp_path: Path) -> None:
    """M457（RFC-20261231-03 §2.4 / §4）：回放 beta.10/.12/.13 原始报告摘要与写盘形状。"""
    raw = r"""
def f_beta10(req_root):
    report = "现象：变更请求\n"
    (req_root / records.REPORT_PATHS["需求变更"]).write_text(report, encoding="utf-8")
    records.new_record("legacy-chg", "demo#R-01", "prod", hashlib.sha256(report.encode()).hexdigest())
def f_beta12(tmp_path):
    from _support.bug_record import new_record
    report_body = "# report\n"; (tmp_path / "r.md").write_text(report_body, encoding="utf-8")
    report_sha = hashlib.sha256(report_body.encode("utf-8")).hexdigest()
    new_record("BUG-20261230-01", "demo#R-01", "test", report_sha)
def f_beta13(tmp_path):
    from _support.bug_record import new_record
    (tmp_path / "r.md").write_text("# r1\n", encoding="utf-8")
    new_record("BUG-20261231-01", "demo#R-01", "test", hashlib.sha256(b"# r1\n").hexdigest())
"""
    path, errs = _crlf_case(tmp_path, "beta", raw, "import hashlib\nfrom _support import bug_record as records\n")
    lines = {i for i, s in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if "new_record(" in s}
    assert len(errs) == 3 and {int(e.split()[0].split(":")[-1]) for e in errs} == lines, errs
    assert all(k in e for e in errs for k in ("write_bytes", "read_bytes()", "newline='\\n'"))


def test_crlf_hash_boundaries_aliases_order_and_scope(tmp_path):
    positives = r"""
from pathlib import Path
import hashlib
from _support.bug_record import new_record
from _support.bug_record import new_record as nr
import _support.bug_record as br
def test_alias(tmp_path): b = "# a\n"; (tmp_path / "r").write_text(b, encoding="utf-8"); nr("a", "r", "t", hashlib.sha256(b.encode()).hexdigest())
def test_order(tmp_path): r = "# order\n"; d = hashlib.sha256(r.encode()).hexdigest(); (tmp_path / "r").write_text(r, "utf-8", None, None); new_record("a", "r", "t", d)
def test_kw(tmp_path): r = "# kw\n"; (tmp_path / "r").write_text(r, encoding="utf-8", newline=None); br.new_record("a", "r", "t", report_sha256=hashlib.sha256(r.encode("utf-8")).hexdigest())
"""
    assert len(_crlf_case(tmp_path, "pos", positives)[1]) == 3
    negatives = r"""
import hashlib
from pathlib import Path
from _support.bug_record import new_record
def test_lf(tmp_path): r = "# s\n"; (tmp_path / "r").write_text(r, encoding="utf-8", newline="\n"); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_empty(tmp_path): r = "# s\n"; (tmp_path / "r").write_text(r, encoding="utf-8", newline=""); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_pos_lf(tmp_path): r = "# s\n"; (tmp_path / "r").write_text(r, "utf-8", None, "\n"); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_no_lf(tmp_path): r = "# no"; (tmp_path / "r").write_text(r, encoding="utf-8"); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_read_bytes(tmp_path): r = "# b\n"; p = tmp_path / "r"; p.write_text(r, encoding="utf-8"); new_record("a", "r", "t", hashlib.sha256(p.read_bytes()).hexdigest())
def test_nested(tmp_path):
    r = "# n\n"; (tmp_path / "r").write_text(r, encoding="utf-8")
    def inner(): new_record("a", "r", "t", hashlib.sha256(b"# n\n").hexdigest())
    inner()
def test_branch(tmp_path, flag=False):
    r = "# br\n"
    if flag: (tmp_path / "r").write_text(r, encoding="utf-8")
    new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_reassign(tmp_path): r = "# re\n"; r = "# re\n"; (tmp_path / "r").write_text(r, encoding="utf-8"); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_multi(tmp_path): r = "# m\n"; (tmp_path / "a").write_text(r, encoding="utf-8"); (tmp_path / "b").write_text(r, encoding="utf-8"); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
def test_kwargs(tmp_path): r = "# k\n"; (tmp_path / "r").write_text(r, encoding="utf-8"); new_record("a", "r", "t", hashlib.sha256(r.encode()).hexdigest(), **{})
def test_stream(tmp_path): r = "# st\n"; (tmp_path / "r").write_text(r, encoding="utf-8"); h = hashlib.sha256(); h.update(r.encode()); new_record("a", "r", "t", h.hexdigest())
def test_late_digest(tmp_path): r = "# l\n"; (tmp_path / "r").write_text(r, encoding="utf-8"); new_record("a", "r", "t", d); d = hashlib.sha256(r.encode()).hexdigest()
class C:
    from _support.bug_record import new_record as inner
    def test_m(self, tmp_path):
        r = "# c\n"; (tmp_path / "r").write_text(r, encoding="utf-8")
        inner("a", "r", "t", hashlib.sha256(r.encode()).hexdigest())
"""
    assert _crlf_case(tmp_path, "neg", negatives)[1] == []


def test_crlf_hash_current_repo_legal_counterexamples_clean() -> None:
    for rel in ("tests/test_assembly_surface.py", "tests/test_review_scope.py", "tests/test_workflow_progress.py"):
        assert _crlf_hash_errors(PKG_ROOT / rel, PKG_ROOT) == [], rel
