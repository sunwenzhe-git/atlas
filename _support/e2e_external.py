#!/usr/bin/env python3
"""atlas 共享内核 —— E2E 外部执行接入（RFC-20261216-02）。

职责边界：
  * 不含任何具体语言 / 框架 / 协议名（遵守 `shared/global-rules.md` §1）；
  * 不反向依赖 `validators/`（遵守 `tests/test_shared_kernel.py` 分层棘轮）；
  * 校验 `e2e.external` 配置、运行靶场探针、校验 `e2e-external-report` 信封、
    执行版本/工作区新鲜度门禁与逐靶场全覆盖比对，并管理 `.atlas/runs/e2e-external-results.json`。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _support.governance_schema import load_schema, validate as validate_schema  # noqa: E402
from _support.layout import LayoutError, load_layout  # noqa: E402
from _support.siblings import load_module  # noqa: E402
from _support.win_compat import split_command  # noqa: E402

_sp = load_module("stack_profile")
E2E_RUNNERS = _sp.E2E_RUNNERS

TARGET_NAME_RE = re.compile(r"^[a-z0-9-]+$")
SHA_HEX_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")

EXTERNAL_KEYS = ("targets",)
TARGET_KEYS = (
    "name",
    "target_env",
    "probe_tcp",
    "probe_command",
    "command",
    "run_case_command",
    "result",
    "result_command",
    "adapter_paths",
    "timeout_s",
)

DEFAULT_PROBE_TIMEOUT_S = 30
DEFAULT_CMD_TIMEOUT_S = 120
MAX_CMD_TIMEOUT_S = 1800
MAX_RESULT_BYTES = 10_000_000
EXTERNAL_MANIFEST_NAME = ".atlas-external-manifest.json"
EXTERNAL_RESULTS_REL = ".atlas/runs/e2e-external-results.json"
EXTERNAL_FAILURE_NAME = "e2e-external-failures.json"

_FORBIDDEN_FLAG_RE = re.compile(r"--(?:write|record|force|apply|bootstrap-review)\b")
_FORBIDDEN_CMD_PATTERNS = (
    _FORBIDDEN_FLAG_RE,
    re.compile(r"\brelease\s+--file\b"),
    re.compile(r"\bgit\s+apply\b"),
    re.compile(r"\brm\s+-rf\b"),
)

_REPORT_SCHEMA: dict | None = None


def _report_schema() -> dict:
    global _REPORT_SCHEMA
    if _REPORT_SCHEMA is None:
        _REPORT_SCHEMA = load_schema("e2e-external-report")
    return _REPORT_SCHEMA


def sanitize_text_for_payload(text: str) -> str:
    """把日志/命令摘要中可能误触发 `atlas_check` 载荷门禁的模式脱敏为固定占位。"""
    out = str(text or "")
    for pat in _FORBIDDEN_CMD_PATTERNS:
        out = pat.sub("[redacted-flag]", out)
    return out


def is_safe_relative_posix(path: Any, root: Path | None = None) -> bool:
    if not isinstance(path, str) or not path.strip():
        return False
    if "\\" in path:
        return False
    p = Path(path.strip())
    if p.is_absolute() or ".." in p.parts:
        return False
    if root is not None:
        try:
            resolved_root = root.resolve()
            cand = (resolved_root / p).resolve()
            if cand != resolved_root and not cand.is_relative_to(resolved_root):
                return False
        except OSError:
            return False
    return True


def parse_tcp_endpoint(raw: Any) -> tuple[str, int] | None:
    """解析 `host:port`（含 IPv6 `[::1]:port`），失败返回 None；端口限定 1..65535。"""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or ":" not in s:
        return None
    host, _, port_str = s.rpartition(":")
    host = host.strip()
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1].strip()
    elif ":" in host:
        return None
    if not host or any(ch.isspace() for ch in host):
        return None
    if not port_str.isdigit():
        return None
    port = int(port_str)
    if not (1 <= port <= 65535):
        return None
    return host, port


def validate_external_config(e2e_cfg: Any, root: Path | None = None) -> tuple[list[dict], list[str]]:
    """校验 `e2e.external` 配置段，返回 `(normalized_targets, errors)`。"""
    errors: list[str] = []
    if e2e_cfg is None or not isinstance(e2e_cfg, dict):
        return [], ["e2e 段必须是映射"]
    ext = e2e_cfg.get("external")
    if ext is None:
        return [], ["e2e.external 未声明"]
    if not isinstance(ext, dict):
        return [], [f"e2e.external 应为映射，得 {ext!r}"]
    unknown_top = [k for k in ext if k not in EXTERNAL_KEYS]
    if unknown_top:
        errors.append(f"e2e.external 含未知键：{unknown_top}（允许 {list(EXTERNAL_KEYS)}）")
    raw_targets = ext.get("targets")
    if not isinstance(raw_targets, list) or not raw_targets:
        errors.append("e2e.external.targets 必须是非空对象列表")
        return [], errors

    targets: list[dict] = []
    seen_names: set[str] = set()
    for idx, t in enumerate(raw_targets):
        label = f"e2e.external.targets[{idx}]"
        if not isinstance(t, dict):
            errors.append(f"{label} 必须是对象")
            continue
        unknown = [k for k in t if k not in TARGET_KEYS]
        if unknown:
            errors.append(f"{label} 含未知键：{unknown}（允许 {list(TARGET_KEYS)}）")
        name = t.get("name")
        if not isinstance(name, str) or not TARGET_NAME_RE.fullmatch(name.strip()):
            errors.append(f"{label}.name 必须匹配 ^[a-z0-9-]+$，得 {name!r}")
        else:
            name = name.strip()
            label = f"e2e.external.targets[{name}]"
            if name in seen_names:
                errors.append(f"e2e.external.targets 重名：{name}")
            seen_names.add(name)

        res_file = t.get("result")
        res_cmd = t.get("result_command")
        if bool(res_file) == bool(res_cmd):
            errors.append(f"{label}: result 与 result_command 必须且只能声明一个")
        if res_file is not None:
            if not is_safe_relative_posix(res_file, root):
                errors.append(f"{label}.result 必须是项目根相对 POSIX 路径：{res_file!r}")
        if res_cmd is not None:
            if not isinstance(res_cmd, str) or not split_command(res_cmd):
                errors.append(f"{label}.result_command 必须是非空有效命令")

        for cmd_key in ("probe_command", "command", "run_case_command"):
            val = t.get(cmd_key)
            if val is not None and (not isinstance(val, str) or not split_command(val)):
                errors.append(f"{label}.{cmd_key} 必须是非空有效命令")

        probe_tcp = t.get("probe_tcp")
        if probe_tcp is not None and parse_tcp_endpoint(probe_tcp) is None:
            errors.append(f"{label}.probe_tcp 非法（应为 host:port 或 [ipv6]:port，端口 1..65535）：{probe_tcp!r}")

        timeout_s = t.get("timeout_s")
        if timeout_s is not None:
            try:
                ti = int(str(timeout_s).strip())
                if not (1 <= ti <= MAX_CMD_TIMEOUT_S):
                    raise ValueError
            except ValueError:
                errors.append(f"{label}.timeout_s 须为 1..{MAX_CMD_TIMEOUT_S} 的整数，得 {timeout_s!r}")

        ap = t.get("adapter_paths")
        norm_ap: list[str] = []
        if ap is not None:
            if not isinstance(ap, list):
                errors.append(f"{label}.adapter_paths 必须是相对路径列表")
            else:
                for p in ap:
                    if not is_safe_relative_posix(p, root):
                        errors.append(f"{label}.adapter_paths 含非法路径：{p!r}")
                    else:
                        norm_ap.append(str(p).strip())

        target_env = t.get("target_env")
        if target_env is not None and (not isinstance(target_env, str) or not target_env.strip()):
            errors.append(f"{label}.target_env 必须是非空字符串")

        norm = dict(t)
        if isinstance(name, str):
            norm["name"] = name
        if ap is not None:
            norm["adapter_paths"] = norm_ap
        targets.append(norm)

    return targets, errors


def target_config_digest(target: dict, root: Path) -> str:
    """计算单个外部靶场配置与其 `adapter_paths` 的内容摘要（供控制台指纹隔离使用）。"""
    h = hashlib.sha256()
    cfg_part = {
        "name": target.get("name"),
        "target_env": target.get("target_env"),
        "probe_tcp": target.get("probe_tcp"),
        "probe_command": target.get("probe_command"),
        "command": target.get("command"),
        "run_case_command": target.get("run_case_command"),
        "result": target.get("result"),
        "result_command": target.get("result_command"),
        "timeout_s": target.get("timeout_s"),
    }
    h.update(json.dumps(cfg_part, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    for rel in sorted(target.get("adapter_paths") or []):
        h.update(b"\0" + rel.encode("utf-8") + b"\0")
        p = root / rel
        if p.is_file():
            try:
                h.update(p.read_bytes())
            except OSError:
                h.update(b"<unreadable>")
        else:
            h.update(b"<missing>")
    return h.hexdigest()


def probe_target(target: dict, root: Path) -> tuple[bool, str]:
    """运行靶场就绪探针。

    跳过探测只有一种合法形态：**纯离线**（`result` / `result_command` 且未配 `command`）。
    声明了 `command` 却没有任何探针 ⇒ 无法区分「靶场没起」与「用例真失败」，此时命令
    未产出报告应归 `SKIP env_not_ready` 而非 `FAIL`（RFC-20261216-02 §1.2 第 3 条）。
    """
    probe_tcp = target.get("probe_tcp")
    probe_cmd = target.get("probe_command")
    if probe_tcp is None and probe_cmd is None:
        if target.get("command"):
            return False, "声明了 command 但未配置 probe_tcp / probe_command，无法判定靶场是否就绪"
        return True, "无探针配置（纯离线报告，跳过探测）"

    if probe_tcp is not None:
        parsed = parse_tcp_endpoint(probe_tcp)
        if parsed is None:
            return False, f"probe_tcp 配置非法：{probe_tcp!r}"
        host, port = parsed
        try:
            with socket.create_connection((host, port), timeout=3):
                pass
        except OSError as exc:
            return False, f"TCP 探针不可达（{probe_tcp}；{exc}）"

    if probe_cmd is not None:
        argv = split_command(probe_cmd)
        if not argv:
            return False, "probe_command 为空"
        try:
            proc = subprocess.run(
                argv, cwd=str(root), capture_output=True, text=True,
                encoding="utf-8", errors="replace",
                timeout=DEFAULT_PROBE_TIMEOUT_S, shell=False,
            )
        except FileNotFoundError:
            return False, f"probe_command 可执行不存在：{argv[0]}"
        except subprocess.TimeoutExpired:
            return False, f"probe_command 超时（>{DEFAULT_PROBE_TIMEOUT_S}s）"
        except OSError as exc:
            return False, f"probe_command 启动失败：{exc}"
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:]
            msg = tail[0][:200] if tail else f"exit={proc.returncode}"
            return False, f"probe_command 失败（exit={proc.returncode}：{msg}）"

    return True, "就绪"


def parse_report_payload(raw_text: str) -> tuple[dict | None, list[str]]:
    """解析并校验 `shared/schemas/e2e-external-report.json` 信封 JSON。"""
    stripped = (raw_text or "").strip()
    if not stripped:
        return None, ["外部执行报告为空"]
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError as exc:
        return None, [f"外部执行报告不是合法 JSON：{exc.msg}"]
    errs = validate_schema(payload, _report_schema())
    if errs:
        return None, [f"外部报告不符合 e2e-external-report schema：{e}" for e in errs[:8]]

    # 额外语义约束：failed / error / skipped / blocked 必须带非空 reason；test_id 不重复
    seen_ids: set[str] = set()
    for idx, item in enumerate(payload.get("executions") or []):
        tid = item.get("test_id", "")
        if tid in seen_ids:
            errs.append(f"executions[{idx}] test_id 重复：{tid}")
        seen_ids.add(tid)
        outcome = item.get("outcome")
        if outcome in ("failed", "error", "skipped", "blocked"):
            if not str(item.get("reason") or "").strip():
                errs.append(f"executions[{idx}] ({tid}) outcome={outcome} 时必须提供非空 reason")
    if errs:
        return None, errs[:8]
    return payload, []


def _git_head_and_dirty(root: Path) -> tuple[str | None, list[str], list[str], str | None]:
    """返回 `(head_sha, half_staged, undeclared_dirty, error)`。

    非 git 仓库返回 `(None, [], [], "非 git 仓库，无法验证报告 target_revision")`。
    """
    if not (root / ".git").exists():
        return None, [], [], "非 git 仓库，无法验证报告 target_revision"
    try:
        p_head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(root),
            capture_output=True, text=True, timeout=10,
        )
        if p_head.returncode != 0 or not p_head.stdout.strip():
            return None, [], [], "git rev-parse HEAD 失败"
        head = p_head.stdout.strip().splitlines()[0].strip()

        p_diff = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "--name-only"],
            cwd=str(root), capture_output=True, text=True, timeout=10,
        )
        p_untracked = subprocess.run(
            ["git", "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard"],
            cwd=str(root), capture_output=True, text=True, timeout=10,
        )
        p_staged = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "--cached", "--name-only"],
            cwd=str(root), capture_output=True, text=True, timeout=10,
        )
        # 与 HEAD 的全量差异 = 暂存面 ∪ 工作树面（只取后者会漏掉 `git add` 未提交的改动）
        p_head_diff = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "HEAD", "--name-only"],
            cwd=str(root), capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, [], [], f"git 状态探测失败：{exc}"

    if (p_diff.returncode != 0 or p_untracked.returncode != 0
            or p_staged.returncode != 0 or p_head_diff.returncode != 0):
        return None, [], [], "git 状态探测返回非零"

    # 精确豁免运行/观测/只读留档路径（绝不整目录豁免 product/ / assets_root）
    try:
        lay = load_layout(root)
        reviews_prefix = lay.e2e_reviews_dir.relative_to(root).as_posix().rstrip("/") + "/"
    except (LayoutError, ValueError):
        reviews_prefix = "product/e2e/reviews/"
    exempt_prefixes = (".atlas/", ".adapter-out/", reviews_prefix)

    # 声明式常驻本地脏面豁免（.atlas/config.yaml structure.local_dirty_paths）
    declared: tuple[str, ...] = ()
    cfg_path = root / ".atlas" / "config.yaml"
    if cfg_path.is_file():
        try:
            lines = cfg_path.read_text(encoding="utf-8").splitlines()
            in_struct = False
            in_ldp = False
            ldp_items: list[str] = []
            for ln in lines:
                s = ln.strip()
                if not s or s.startswith("#"):
                    continue
                if not ln[:1].isspace():
                    in_struct = (s == "structure:")
                    in_ldp = False
                    continue
                if in_struct and s == "local_dirty_paths:":
                    in_ldp = True
                    continue
                if in_struct and in_ldp:
                    if s.startswith("- "):
                        val = s[2:].strip().strip("'\"")
                        if val:
                            ldp_items.append(val)
                    else:
                        in_ldp = False
            declared = tuple(ldp_items)
        except OSError:
            declared = ()

    def _is_declared(path: str) -> bool:
        # 申报面不得把 E2E 判分资产整体豁免（RFC-20261216-02 §2.1(4)③「不整目录豁免 product/」）：
        # 申报条目只要**覆盖**到用例 / 索引 / 脚本 / 画像，该条目对这些路径不生效。
        protected = ("product/e2e/cases/", "product/e2e/e2e-index.md",
                     "product/e2e/scripts/", "product/stack-profile.yaml")

        def _covers(entry: str, target: str) -> bool:
            return target.startswith(entry) if entry.endswith("/") else target == entry

        for d in declared:
            if not _covers(d, path):
                continue
            if any(_covers(d, p) for p in protected):
                continue
            return True
        return False

    staged = {ln.strip() for ln in p_staged.stdout.splitlines() if ln.strip()}
    worktree = {ln.strip() for ln in p_diff.stdout.splitlines() if ln.strip()}
    # 脏面 = 与 HEAD 的全部差异（含暂存面）+ 未跟踪文件。只取 `git diff` 会让
    # `git add` 后未提交的用例 / 适配脚本改动对新鲜度门完全隐形。
    raw_dirty = [
        ln.strip() for ln in (p_head_diff.stdout + "\n" + p_untracked.stdout).splitlines()
        if ln.strip()
    ]
    dirty = sorted(p for p in raw_dirty if not p.startswith(exempt_prefixes))
    half = sorted(p for p in dirty if p in staged)
    undeclared = sorted(p for p in dirty if p not in staged and not _is_declared(p))
    return head, half, undeclared, None


def evaluate_target(
    target: dict,
    cases: list[dict],
    root: Path,
) -> dict:
    """对单个外部靶场执行「探针 → 可选本地命令 → 报告读取 → 防假绿核对」。

    返回：
      {
        "target": str,
        "status": "ok" | "SKIP" | "FAIL",
        "skip_reason": str | None,
        "summary": str,
        "detail": str,
        "draft": {case_id: {"ok": bool}},
        "failed_details": [str],
      }
    """
    tname = str(target["name"])
    # 1. 就绪探针
    ok_probe, why_probe = probe_target(target, root)
    if not ok_probe:
        return {
            "target": tname,
            "status": "SKIP",
            "skip_reason": "env_not_ready",
            "summary": f"{tname}: ENV_ISSUE（{why_probe}）",
            "detail": why_probe,
            "draft": {},
            "failed_details": [],
        }

    # 2. 若配置本地 command：跑前先删旧 result 文件（防止跑崩后误读旧残留），再执行 command
    cmd_str = target.get("command")
    res_file_rel = target.get("result")
    res_cmd_str = target.get("result_command")
    timeout_s = int(str(target.get("timeout_s") or DEFAULT_CMD_TIMEOUT_S))
    ran_live_command = False
    run_started_at = time.time()

    if cmd_str:
        if res_file_rel:
            old_rf = root / res_file_rel
            if old_rf.is_file():
                try:
                    old_rf.unlink()
                except OSError:
                    pass
        argv = split_command(cmd_str)
        if not argv:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: command 为空",
                "detail": f"{tname}: command 为空", "draft": {}, "failed_details": [],
            }
        try:
            subprocess.run(
                argv, cwd=str(root), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout_s, shell=False,
            )  # 非零退出不直接定案，以逐用例报告为事实
        except FileNotFoundError:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: 命令不存在（{argv[0]}）",
                "detail": f"{tname}: command 可执行不存在：{argv[0]}",
                "draft": {}, "failed_details": [],
            }
        except subprocess.TimeoutExpired:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: 命令超时（>{timeout_s}s）",
                "detail": f"{tname}: command 超时（>{timeout_s}s）",
                "draft": {}, "failed_details": [],
            }
        except OSError as exc:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: 启动失败",
                "detail": f"{tname}: command 启动失败：{exc}",
                "draft": {}, "failed_details": [],
            }
        ran_live_command = True

    # 3. 获取报告 JSON（result_command 或 result 文件）
    raw_report = ""
    if res_cmd_str:
        r_argv = split_command(res_cmd_str)
        if not r_argv:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: result_command 为空",
                "detail": f"{tname}: result_command 为空", "draft": {}, "failed_details": [],
            }
        try:
            rp = subprocess.run(
                r_argv, cwd=str(root), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout_s, shell=False,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: result_command 执行失败",
                "detail": f"{tname}: result_command 失败：{exc}",
                "draft": {}, "failed_details": [],
            }
        if rp.returncode != 0:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: result_command exit={rp.returncode}",
                "detail": sanitize_text_for_payload((rp.stderr or rp.stdout or "")[-600:]),
                "draft": {}, "failed_details": [],
            }
        if len(rp.stdout.encode("utf-8", errors="ignore")) > MAX_RESULT_BYTES:
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": f"{tname}: result_command 输出超 10MB",
                "detail": f"{tname}: result_command stdout 超过 {MAX_RESULT_BYTES} 字节",
                "draft": {}, "failed_details": [],
            }
        raw_report = rp.stdout
        # 本次报告新鲜度锚：`result_command` 必须读到本次 `command` 之后写出的产物，
        # 否则「跑过命令」不等于「命令产出了本次报告」——一句 no-op command 就能买断
        # 全部新鲜度豁免（免 target_revision / 免 SHA 匹配 / 免脏树校验）。
        if ran_live_command and res_file_rel:
            _rf = root / res_file_rel
            if not _rf.is_file() or _rf.stat().st_mtime < run_started_at - 1.0:
                msg = (f"{tname}: result_command 读取的 {res_file_rel} 不是本次 command 的产物"
                       "（文件缺失或 mtime 早于本次启动）")
                return {
                    "target": tname, "status": "FAIL", "skip_reason": None,
                    "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
                }
        elif ran_live_command:
            # 声明了 command 却只用 result_command stdout 交付：无法证明与本次执行相关
            msg = (f"{tname}: 声明 command 时 result_command 须读回本次产物（请同时声明 result，"
                   "或去掉 command 并给出 target_revision）")
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
    elif res_file_rel:
        rf = root / res_file_rel
        if not rf.is_file():
            # 无本地 command 时缺报告文件视为未产出；有 command 却未写出文件则是执行未产出报告，均 FAIL
            msg = f"{tname}: 结果文件不存在：{res_file_rel}"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
        st = rf.stat()
        if ran_live_command and st.st_mtime < run_started_at - 1.0:
            msg = f"{tname}: 结果文件 mtime 早于本次启动（疑似陈旧残留）：{res_file_rel}"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
        if st.st_size > MAX_RESULT_BYTES:
            msg = f"{tname}: 结果文件超 10MB：{res_file_rel}"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
        raw_report = rf.read_text(encoding="utf-8", errors="replace")

    payload, parse_errs = parse_report_payload(raw_report)
    if payload is None:
        msg = f"{tname}: 报告校验失败：{'；'.join(parse_errs)}"
        return {
            "target": tname, "status": "FAIL", "skip_reason": None,
            "summary": msg[:120], "detail": msg, "draft": {}, "failed_details": [],
        }

    # 4. 信封 target / source / target_env / target_revision 防假绿门
    if payload.get("target") != tname:
        msg = f"{tname}: 报告 target={payload.get('target')!r} 与配置不匹配"
        return {
            "target": tname, "status": "FAIL", "skip_reason": None,
            "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
        }
    if payload.get("source") == "manual":
        msg = f"{tname}: 报告 source='manual'（人工证据不得冒充自动真跑，请走 manual.md 或控制台）"
        return {
            "target": tname, "status": "FAIL", "skip_reason": None,
            "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
        }
    cfg_env = target.get("target_env")
    if cfg_env is not None and payload.get("target_env") != cfg_env:
        msg = f"{tname}: 环境标识不匹配（期望 {cfg_env!r}，报告 {payload.get('target_env')!r}）"
        return {
            "target": tname, "status": "FAIL", "skip_reason": None,
            "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
        }

    rev = payload.get("target_revision")
    # 唯一免 target_revision 必填条件：Atlas 本轮现场执行了本地 command；
    # 省略 command（含纯 result_command 读取离线产物）必须提供 target_revision。
    if not ran_live_command:
        if not isinstance(rev, str) or not rev.strip():
            msg = f"{tname}: 非本地现跑模式（省略 command）必须提供 target_revision"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
    if rev is not None:
        rev_s = str(rev).strip()
        if not SHA_HEX_RE.fullmatch(rev_s):
            msg = f"{tname}: target_revision 格式非法（须为 7-40 位 hex SHA）：{rev_s!r}"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
        head, half, undeclared, git_err = _git_head_and_dirty(root)
        if git_err is not None or head is None:
            msg = f"{tname}: {git_err or 'git 不可用'}"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
        if not head.lower().startswith(rev_s.lower()):
            msg = f"{tname}: 报告版本与当前 HEAD 不匹配（report={rev_s} vs HEAD={head[:12]}）"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }
        if half or undeclared:
            bad_paths = (half + undeclared)[:4]
            msg = f"{tname}: 工作区存在未提交改动（含 cases/配置/源码），离线报告已过期：{bad_paths}"
            return {
                "target": tname, "status": "FAIL", "skip_reason": None,
                "summary": msg, "detail": msg, "draft": {}, "failed_details": [],
            }

    # 5. 按本靶场活跃用例集逐条比对（绝不因包 exit 0 判绿）
    exec_by_id = {item["test_id"]: item for item in payload.get("executions") or []}
    missing: list[str] = []
    failed: list[str] = []
    skipped: list[str] = []
    blocked: list[str] = []
    passed: list[str] = []
    failed_details: list[str] = []
    draft: dict[str, dict] = {}

    for c in cases:
        cid = c["case_id"]
        xref = c["exec_ref"]
        rec = exec_by_id.get(xref)
        if rec is None:
            missing.append(f"{cid}({xref})")
            continue
        outcome = rec["outcome"]
        reason = str(rec.get("reason") or "").strip()
        if outcome == "passed":
            passed.append(cid)
            draft[cid] = {"ok": True}
        elif outcome in ("failed", "error"):
            failed.append(cid)
            draft[cid] = {"ok": False}
            failed_details.append(f"FAILED: {cid} [{xref}]\n{sanitize_text_for_payload(reason)}")
        elif outcome == "skipped":
            skipped.append(f"{cid}({reason})")
        elif outcome == "blocked":
            blocked.append(f"{cid}({reason})")

    if missing or failed or skipped:
        parts = []
        if missing:
            parts.append(f"缺失={missing[:5]}")
        if failed:
            parts.append(f"失败={failed[:5]}")
        if skipped:
            parts.append(f"跳过={skipped[:5]}")
        if blocked:
            parts.append(f"阻塞={blocked[:5]}")
        summary = f"{tname}: {len(passed)} passed " + " ".join(parts)
        return {
            "target": tname,
            "status": "FAIL",
            "skip_reason": None,
            "summary": summary,
            "detail": summary + ("\n" + "\n".join(failed_details) if failed_details else ""),
            "draft": draft,
            "failed_details": failed_details,
        }

    if blocked:
        summary = f"{tname}: ENV_ISSUE（用例阻塞 {blocked[:5]}）"
        return {
            "target": tname,
            "status": "SKIP",
            "skip_reason": "env_not_ready",
            "summary": summary,
            "detail": summary,
            "draft": {},
            "failed_details": [],
        }

    summary = f"{tname}: {len(passed)} passed"
    return {
        "target": tname,
        "status": "ok",
        "skip_reason": None,
        "summary": summary,
        "detail": summary,
        "draft": draft,
        "failed_details": [],
    }


def external_results_path(root: Path) -> Path:
    return root / EXTERNAL_RESULTS_REL


def clear_external_results(root: Path, *, keep_diagnostics: bool = False) -> None:
    """起跑清上一批全部产物，混合批失败时只撤回可回填结果。"""
    paths = [external_results_path(root)]
    if not keep_diagnostics:
        paths.append(paths[0].with_name(EXTERNAL_FAILURE_NAME))
    for p in paths:
        if p.is_file():
            try:
                p.unlink()
            except OSError:
                pass


def write_external_results(root: Path, results_by_target: dict[str, dict]) -> Path:
    p = external_results_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    draft: dict[str, dict] = {}
    for t_res in results_by_target.values():
        draft.update(t_res.get("draft") or {})
    payload = {
        "schema_version": 2,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "targets": {
            k: {
                "status": v.get("status"),
                "summary": v.get("summary"),
                "draft": v.get("draft") or {},
                "failed_details": v.get("failed_details") or [],
            }
            for k, v in results_by_target.items()
        },
        "draft": draft,
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def write_failed_diagnostics(root: Path, results_by_target: dict[str, dict]) -> Path:
    """失败批只落诊断明细，**不带可回填 draft**（`atlas_verify` 读不到，绝不回填 green）。

    契约口径 = 任一靶场失败即不写外部结果快照；失败现场仍需取证，故单独落一份
    `draft` 恒空的诊断文件，键名与快照不同，回填路径不会命中它。
    """
    p = external_results_path(root).with_name(EXTERNAL_FAILURE_NAME)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 2,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "backfillable": False,
        "targets": {
            k: {
                "status": v.get("status"),
                "summary": v.get("summary"),
                "failed_details": v.get("failed_details") or [],
            }
            for k, v in results_by_target.items()
        },
        "draft": {},
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def load_external_results(root: Path) -> dict | None:
    p = external_results_path(root)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def load_external_failures(root: Path) -> dict | None:
    """读失败批诊断明细（`write_failed_diagnostics` 的产物，**永不用于回填**）。"""
    p = external_results_path(root).with_name(EXTERNAL_FAILURE_NAME)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def load_external_manifest(scripts_dir: Path) -> dict | None:
    p = scripts_dir / EXTERNAL_MANIFEST_NAME
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
