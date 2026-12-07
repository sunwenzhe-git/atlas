#!/usr/bin/env python3
"""atlas 统一检查入口 —— 把「每批收尾要串 6 条命令」收成一条（3509 §B68）。

**只聚合，不改判据**：本脚本逐项**调用**既有校验器 / 生成器 / 测试，一门一行摘要；
判据本身仍在各处实现（它们刚证明过自己会咬，不做二次实现，也不放宽）。

    一门一行：`ok|FAIL|WARN|SKIP|N/A  <名称>  <一句摘要>`

**行的语义（`3509 §B110`）**：`SKIP` = 「未走到这一步 / 前置未声明」，**不是通过、也不是失败**，
必须带原因；`生成物最新` 三态 = 未就绪(SKIP) ≠ 生成物过期(WARN) ≠ 生成失败(FAIL)。

用法：
    python3 .atlas/scripts/atlas_check.py [--root .] [--page <slug>] [--fast] [--json]

  * 默认跑：全部校验器（`VALIDATORS` 全量；数量钉在 `gates.md`，见 `test_canonical_consistency` 判据⑥） → 出厂测试 → 生成物是否最新（干跑） →（有 --page 或六页全量）真跑
  * `--page voices`：只真跑该页（E1 单段：真实应用由业务侧拉起，本器不起任何服务）
  * `--fast`：跳过出厂测试与真跑（只跑校验器 + 生成物）
  * 任一 FAIL ⇒ 退出码 1；WARN 不影响退出码。
  * 每轮向 `.atlas/runs/check-events.jsonl` 追加一行门名/状态/耗时（观测面，不参与判定；P2，2026-10-23）。
  * 真跑前按**依赖可用性**选解释器（候选须能导入运行器依赖，否则降级；全不可用 ⇒ 真跑 FAIL 并列原因）

- 框架无关：本文件不得出现任何具体框架名。纯标准库。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

# 随包内核引导（`_support/`，2026-10-12 单源批）：共享实现一律经本引导取用，不就地复制。
if str(Path(__file__).resolve().parent.parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _support.siblings import load_module  # noqa: E402
from _support.layout import LayoutError, load_layout  # noqa: E402
from _support import deferred as deferred_ledger  # noqa: E402

# node 运行器单源内核（二进制解析 / **可解析性判据** / 全局兜底修复；issue #24，`DESIGN.md` D101）。
# 本文件此前与 `scripts/e2e_console.py` 各存一份解析实现（含 `_is_node_playwright` 两份拷贝）。
pw_runner = load_module("pw_runner")

# 行内 `#` 注释剥除单源（`_support/stack_profile.strip_inline_comment`；D94 口径）。本门四处
# 标量取值曾不过剥注释 ⇒ `reset: null   # 真跑前…` 整段被当成命令执行（2026-10-17 现场
# 百炼/v2前端：`e2e.reset 失败（exit 127）：/bin/sh: null: command not found`——**假红，且在
# 跑到用例之前**）。D94 ③ 把这批「其余文本期门」登记为残余，本处是其中一处的现场实证。
strip_inline_comment = load_module("stack_profile").strip_inline_comment

VALIDATORS = (
    "validate_stack_profile",
    "validate_structure",
    "validate_e2e_index",
    "validate_testids",
    "validate_e2e_mocks",
    "validate_backend_abi_v2",
    "validate_prd",
    "validate_design_exemptions",
    "validate_adr",
    "validate_walkthrough",
    "validate_task_card",
    "validate_apply_record",
    "validate_adopt_facts",
    "validate_migration",
    "validate_incident",
    "validate_docs_governance",
    "validate_runtime_topology",
    "validate_contracts",
    "validate_receipt",
    "validate_calibration",
    "validate_bug_ledger",
    "validate_increment_lineage",
    "validate_deferred",
)  # E1：validate_prototype 随原型环退役；§B120：stack_profile / structure 纳入；#182：design_exemptions 纳入；§5.8：e2e_mocks 纳入；B209-1（3507 BT）：validate_ac_alignment 纳入（2026-12-07 由 validate_backend_abi_v2 接管并退役）；2026-10-13：validate_adr 纳入（架构决策资产门）；2026-10-14：validate_ledger 随知识库/台账子系统退役（AC 号唯一判据归位 validate_prd）；2026-10-23：validate_walkthrough 纳入（M1 走查锁，RFC-20261022-01）；2026-11-12：task_card / apply_record 纳入（RFC-20261111-03 C 批）；2026-11-19：validate_adopt_facts 纳入（RFC-20261119-03 Phase 3a，静态事实 stale 门）；2026-11-25：validate_bug_ledger 纳入（canonical 缺陷台账与双落点守卫）

# 对齐测试门的预算（issue #63，2026-11-13 定标）：装配副本全量出厂测试实测 535s
# （76 文件 / 1750 项，静默机器）、681s（1 个并行会话同机跑同款全量）；发版日 ~3× 负载
# 推算 ~1600s。900s（静默余量仅 1.68×）即 issue #63 撞顶形态——提值 1800（≈3.4× 静默
# 余量，覆盖 3 套件并发）。**判据面变更，已追认（2026-11-27 维护者拍 A，QUEUE 案 11）**；超时依旧 FAIL（判据不变）。
# RFC-20261114-01 摘 tests/ 后新装配态走 F53 SKIP，本预算只在存量装配生效；分片另案。
FACTORY_TIMEOUT_S = 1800

# §B120：三态前置 —— 前置未声明 ⇒ SKIP（不是通过，且必须带原因）；标记存在才真正跑。
# 路径随 `atlas.config.yaml` 的资产根解析；配置缺失 ⇒ 默认 product/。
def _gate_preconditions(root: Path) -> dict[str, tuple[str, str]]:
    lay = load_layout(root)
    return {
        # 项目未接 atlas（无 stack-profile）/ atlas 自身设计场景（工作区无资产根）⇒ 未走到这一步
        "validate_stack_profile": (
            lay.print_value("stack_profile"),
            f"前置未声明（未就绪，非失败）：无 {lay.print_value('stack_profile')}（项目未接 atlas）"),
        # 结构环未跑 ⇒ 结构事实区未生成
        "validate_structure": (
            ".atlas/spec/structure/_meta.json",
            "前置未声明（未就绪，非失败）：结构环未跑（无 .atlas/spec/structure/_meta.json）"),
        # 设计档案未建（frontend-design skill 首次判读时才落盘）⇒ 未走到这一步（#182）
        "validate_design_exemptions": (
            lay.print_value("design"),
            f"前置未声明（未就绪，非失败）：无 {lay.print_value('design')}（设计档案未建）"),
        # E2E 用例资产未建 ⇒ 打桩门无输入面（§5.8，2026-10-12）
        "validate_e2e_mocks": (
            lay.print_value("e2e_index"),
            f"前置未声明（未就绪，非失败）：E2E 用例资产未建（无 {lay.print_value('e2e_index')}）"),
        # PRD 资产未建 ⇒ AC 对账门无输入面（B209-1，2026-10-12）；
        # 2026-10-29：前置改为 PRD 目录，域级 `*-prd.md` 项目不再被 SKIP。
        "validate_backend_abi_v2": (
            lay.print_value("prd"),
            f"前置未声明（未就绪，非失败）：PRD 资产未建（无 {lay.print_value('prd')}/）"),
        # 架构决策资产未建 ⇒ 未走到这一步（2026-10-13）
        "validate_adr": (
            lay.print_value("adr"),
            f"前置未声明（未就绪，非失败）：无 {lay.print_value('adr')}/（尚未创建任何 ADR）"),
        # 任务卡在成员仓；父仓 / 未接入任务卡的项目 ⇒ 未走到这一步（C 批）
        "validate_task_card": (
            ".atlas/tasks",
            "前置未声明（未就绪，非失败）：无 .atlas/tasks/（成员仓未接入任务卡）"),
        "validate_migration": (
            ".adapter-out/migration/manifest.json",
            "前置未声明（未就绪，非失败）：无 .adapter-out/migration/manifest.json（未执行旧工具迁移）"),
        "validate_incident": (
            (lay.assets_root / "incidents").relative_to(root).as_posix(),
            f"前置未声明（未就绪，非失败）：无 {lay.assets_root.relative_to(root).as_posix()}/incidents（未登记故障案例）"),
        "validate_docs_governance": (
            (lay.assets_root / "docs" / "governance.yaml").relative_to(root).as_posix(),
            f"前置未声明（未就绪，非失败）：无 {lay.assets_root.relative_to(root).as_posix()}/docs/governance.yaml（未登记通用文档）"),
        "validate_runtime_topology": (
            ".adapter-out/topology.json",
            "前置未声明（未就绪，非失败）：无 .adapter-out/topology.json（未声明或未刷新 Runtime Topology）"),
        "validate_contracts": (
            "contracts/manifest.json",
            "前置未声明（未就绪，非失败）：无 contracts/manifest.json（未建立语义契约）"),
        "validate_receipt": (
            ".atlas/runs/workflow-receipt.json",
            "前置未声明（未就绪，非失败）：无 workflow receipt（尚未生成完成凭据）"),
        "validate_calibration": (
            ".atlas/runs/governance-calibration.json",
            "前置未声明（未就绪，非失败）：无 governance calibration 账本（尚未校准）"),
        # 账本缺失 = 项目未启用后置项能力（合法降级）；validator 自身也按 N/A 处理。
        "validate_deferred": (
            ".atlas/deferred.json",
            "前置未声明（未登记任何后置项）：无 .atlas/deferred.json"),
        # 封条归父仓：**不设前置**。无锁但有封条必须由 validator 自己报红
        # （`seal_anchor_path_unmapped`），有锁无封条由它自报 N/A——前置 SKIP 会把
        # 「删锁保留封条」整段跳过（B1 假绿）。
    }

GEN_NOT_READY = 3

# 空装配摘要（= sha256('')[:16]）。旧安装器在 npm 全局安装路径下每个文件都被过滤掉，
# 落的就是这个值；两侧同错 ⇒ 本门曾恒等恒 ok。识别它是为了给**根因级**指引（重装），
# 而不是混进「源包已前进/落后」那条对账文案（F37，2026-10-15）。
EMPTY_DIGEST = "e3b0c44298fc1c14"

# E2E 生成物运行器所需的解释器级依赖：候选解释器必须能**导入**它们才算可用。
# 判据是「可导入性」而非「路径存在」——框架名只在这里作为探测目标出现。


# ---- 门禁载荷防自动改写（RFC-20261119-03 Phase 2）---------------------------
# 门禁输出只允许「只读诊断」：禁止 fix/autofix 字段，禁止在 detail/output/hint
# 中出现可直接覆盖真相源或基线的命令。command 字段是**已执行的证据**，只允许
# 只读命令头，不再整类豁免（评审 Critical：detail/output 曾散落 --apply / release）。
SCHEMA_VERSION = 1
FORBIDDEN_PAYLOAD_KEYS = frozenset({"fix", "autofix", "apply_command", "record_command"})
FORBIDDEN_PAYLOAD_PATTERNS = (
    re.compile(r"--(?:write|record|force|apply|bootstrap-review)\b"),
    re.compile(r"\brelease\s+--file\b"),
    re.compile(r"\bgit\s+apply\b"),
    re.compile(r"\brm\s+-rf\b"),
)
READONLY_COMMAND_HEADS = frozenset({"python", "pytest", "node", "npx", "bash", "sh", "pwsh"})


def _command_head(cmd: str) -> str:
    try:
        parts = shlex.split(cmd)
    except ValueError:
        return ""
    if not parts:
        return ""
    head = Path(parts[0]).name.lower()
    return "python" if head.startswith("python") else head


def command_is_readonly(cmd: str) -> bool:
    """command 证据字段是否只读：命令头白名单 + 不含改写类旗标。"""
    if not cmd.strip():
        return True
    if any(p.search(cmd) for p in FORBIDDEN_PAYLOAD_PATTERNS):
        return False
    return _command_head(cmd) in READONLY_COMMAND_HEADS


def _text_violations(text: str, path: str) -> list[dict[str, str]]:
    return [{"code": "forbidden_text", "path": path,
             "message": f"命中可执行改写模式 {p.pattern!r}"}
            for p in FORBIDDEN_PAYLOAD_PATTERNS if p.search(text)]


def payload_violations(payload, path: str = "$") -> list[dict[str, str]]:
    """递归扫描 `atlas check --json` 载荷，返回全部违规（空 = 干净）。

    扫描面覆盖 rows[] 与 failures[] 的 detail/output/remediation_hint，不只扫
    failures[].hint；WARN 行同样在面内（评审 Critical：WARN detail 是绕过通道）。
    """
    out: list[dict[str, str]] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            here = f"{path}.{key}"
            if str(key).lower() in FORBIDDEN_PAYLOAD_KEYS:
                out.append({"code": "forbidden_key", "path": here,
                            "message": f"禁用字段 {key}"})
            if str(key) in ("detail", "output", "remediation_hint", "hint", "text") \
                    and isinstance(value, str):
                out.extend(_text_violations(value, here))
            if str(key) == "command" and isinstance(value, str) \
                    and not command_is_readonly(value):
                out.append({"code": "command_not_readonly", "path": here,
                            "message": "command 不是只读诊断命令"})
            out.extend(payload_violations(value, here))
    elif isinstance(payload, list):
        for i, value in enumerate(payload):
            out.extend(payload_violations(value, f"{path}[{i}]"))
    return out


def _default_remediation_hint(name: str, detail: str) -> dict[str, str]:
    """FAIL 行的只读诊断建议（自然语言；禁止可执行改写命令）。"""
    if "对齐测试" in name:
        return {
            "category": "regression",
            "text": "先判断失败用例是本次改动的预期行为变化，还是真回归。若预期，"
                    "需由人显式更新契约/测试真相源并在提交说明中记录理由；若回归，"
                    "回查最近一次改动。不要批量重写断言或重录基线。",
        }
    if "生成物最新" in name:
        return {
            "category": "truth-source-change",
            "text": "确认生成器源码或输入是否变化。若产物确实过期，由人按生成流程"
                    "重跑并复核 diff；不要把重跑命令当作自动修复。",
        }
    if "装配版本" in name or "写面残留" in name:
        return {
            "category": "environment",
            "text": "先核对装配态与运行态是否与当前源码一致；由人决定重装或释放"
                    " claim，再复跑检查。",
        }
    if "E2E 真跑" in name:
        return {
            "category": "environment",
            "text": "先确认靶场、运行器与浏览器依赖是否就绪；环境未就绪时不要改用例"
                    "或基线来换取绿灯。",
        }
    return {
        "category": "ambiguous",
        "text": "先定位这条门读取的真相源与本次改动范围，判断是回归、预期变化还是"
                "环境问题；改真相源必须由人确认。",
    }


class Row:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.failures: list[dict] = []

    def add(self, name: str, status: str, detail: str = "",
            command: str = "", full_output: str = "", code: int | None = None,
            duration_ms: int | None = None, extra: dict | None = None,
            remediation_hint: dict | str | None = None) -> None:
        # duration_ms 是观测字段，不参与任何判据；None = 该行没有可计时的执行段，或尚未接入计时。
        if remediation_hint is None and status == "FAIL":
            remediation_hint = _default_remediation_hint(name, detail)
        row = {"name": name, "status": status, "detail": detail,
               "duration_ms": duration_ms}
        # extra = 机读附加字段（如 E2E 行的 skip_reason）；人读输出只取 name/status/detail。
        if extra:
            row.update(extra)
        if remediation_hint:
            row["remediation_hint"] = remediation_hint
        self.rows.append(row)
        if status == "FAIL":
            failure = {
                "name": name,
                "detail": detail,
                "command": command,
                "code": code,
                "output": full_output,
            }
            if remediation_hint:
                failure["remediation_hint"] = remediation_hint
            self.failures.append(failure)

    @property
    def failed(self) -> bool:
        return any(r["status"] == "FAIL" for r in self.rows)


def _reset_command(raw: str) -> str:
    """`e2e.reset` 的取值清洗：先剥行内注释，再只剥**成对**引号（D94 ③ 残余清偿 / MB9）。

    **调用点与钉必须走同一函数**：否则把调用点改回 `.strip("\"\'")` 时钉照样绿（本轮实测踩到）。
    """
    return _strip_matching_quotes(strip_inline_comment(raw))


def _strip_matching_quotes(v: str) -> str:
    """去掉**成对**的包裹引号（YAML 标量的引号是语法，不是值的一部分）。

    此前用 `.strip("\"\'")` —— 它从**两端**剥掉集合内任意字符：`sh -c 'echo x'` 这类
    **结尾本身带引号**的合法发令会被吃掉最后一个字符（未报错、静默改义）。
    """
    s = v.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def run(cmd: list[str] | str, cwd: Path, timeout: int = 1800, shell: bool = False) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           timeout=timeout, shell=shell)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as exc:
        # 超时不是静默截断（issue #63：900s 只回 "TIMEOUT" 无诊断面）：带上已捕获的
        # 部分输出（pytest -q 的进度点能看到卡在哪个文件/百分比）与预算值。
        # 判据不变——超时依旧 124 / FAIL，只是 FAIL 行必须可诊断。
        # exc.stdout/stderr 的 str/bytes 形态在 text=True 下也不保证一致（实测混出），
        # 逐段归一化后再拼接。
        parts = []
        for piece in (exc.stdout, exc.stderr):
            if not piece:
                continue
            if isinstance(piece, bytes):
                piece = piece.decode("utf-8", errors="replace")
            parts.append(piece)
        out = "".join(parts)
        return 124, f"TIMEOUT(>{timeout}s) 部分输出：\n{out}" if out.strip() else f"TIMEOUT(>{timeout}s)"
    except FileNotFoundError as e:
        return 127, str(e)


def _url_reachable(url: str, timeout: float = 5.0) -> tuple[bool, str]:
    """靶场地址是否可连（纯标准库；只回答「栈起没起」，不回答「页面对不对」）。

    判据 = **TCP 可连**即算就绪：任何 HTTP 状态码（含 4xx/5xx）都说明服务在跑，
    页面内容是否正确由用例自己断言。地址不可解析 ⇒ 不可达（带原因）。
    """
    m = re.match(r"(https?)://([^/:\s]+)(?::(\d+))?", url.strip().strip("'\""))
    if not m:
        return False, f"地址不可解析为 http(s)://host[:port]（{url!r}）"
    host = m.group(2)
    port = int(m.group(3) or (443 if m.group(1) == "https" else 80))
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, ""
    except OSError as exc:
        return False, f"{host}:{port} 连接失败（{type(exc).__name__}）"


def port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def check_layout(root: Path, rows: Row) -> bool:
    """布局配置是全部资产门的共同前置；非法 ⇒ 单行 FAIL，依赖门不重复报红。"""
    try:
        lay = load_layout(root)
    except LayoutError as exc:
        rows.add("项目布局配置", "FAIL", str(exc))
        return False
    for warning in lay.warnings():
        rows.add(f"布局提示（{warning['code']}）", "WARN", warning["detail"])
    return True


def check_validators(root: Path, rows: Row, py: str) -> None:
    pre_map = _gate_preconditions(root)
    for v in VALIDATORS:
        script = root / ".atlas" / "validators" / f"{v}.py"
        if not script.is_file():
            rows.add(v, "SKIP", "校验器不存在")
            continue
        pre = pre_map.get(v)
        if v == "validate_runtime_topology" and pre is not None and not (root / pre[0]).exists():
            try:
                profile = load_module("stack_profile").parse_profile(load_layout(root).stack_profile.read_text(encoding="utf-8"))
                if (profile.get("adapters") or {}).get("topology"):
                    pre = None
            except (OSError, ValueError, LayoutError):
                pass
        if v == "validate_migration" and pre is not None and not (root / pre[0]).exists():
            if (root / ".adapter-out/migration/generations").exists():
                pre = None
        if v == "validate_contracts" and pre is not None and not (root / pre[0]).exists():
            if (root / "contracts").exists():
                pre = None
        if pre is not None and not (root / pre[0]).exists():
            rows.add(v, "SKIP", pre[1])
            continue
        started = time.perf_counter()
        command = [py, str(script), "--root", "."]
        if v in {"validate_migration", "validate_incident", "validate_docs_governance", "validate_runtime_topology", "validate_contracts", "validate_receipt", "validate_calibration"}:
            command.append("--json")
        code, out = run(command, root)
        duration_ms = _elapsed_ms(started)
        if v == "validate_backend_abi_v2" and code == 3:
            last = [l.strip() for l in out.strip().splitlines() if l.strip()]
            rows.add(v, "SKIP", last[-1] if last else "未就绪",
                     command=f"{py} {script} --root .", full_output=out, code=3,
                     duration_ms=duration_ms)
            continue
        if v in {"validate_migration", "validate_incident", "validate_docs_governance", "validate_runtime_topology", "validate_contracts", "validate_receipt", "validate_calibration"}:
            # Preserve the validator's atomic verdict/cause/rc. UNVERIFIED is
            # FAIL in the overview (in-scope cannot pass) but remains rc2 in JSON.
            try:
                payload = json.loads(out)
                verdict = payload["verdict"]
                cause = payload.get("cause")
                raw_rc = payload["rc"]
                findings = payload.get("findings") or []
                detail = "; ".join(str(item.get("message", "")) for item in findings) or verdict
                if not isinstance(raw_rc, int) or raw_rc != code:
                    raise ValueError("validator JSON rc 与进程退出码不一致")
                status = "ok" if verdict == "PASS" and raw_rc == 0 else "WARN" if raw_rc == 0 else "FAIL"
                rows.add(v, status, detail,
                         command=f"{py} {script} --root . --json", full_output=out,
                         code=raw_rc, duration_ms=duration_ms,
                         extra={"verdict": verdict, "cause": cause, "rc": raw_rc})
            except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
                fallback_cause = {"validate_migration": "migration_unverified",
                                  "validate_incident": "incident_evidence_missing",
                                  "validate_docs_governance": "docs_stale",
                                  "validate_runtime_topology": "topology_unverified",
                                  "validate_contracts": "contract_unverified",
                                  "validate_receipt": "receipt_unverified",
                                  "validate_calibration": "calibration_unverified"}[v]
                rows.add(v, "FAIL", f"governance validator JSON 无效：{exc}",
                         command=f"{py} {script} --root . --json", full_output=out,
                         code=code, duration_ms=duration_ms,
                         extra={"verdict": "UNVERIFIED", "cause": fallback_cause, "rc": 2})
            continue
        last = [l.strip() for l in out.strip().splitlines() if l.strip()]
        status = "ok" if code == 0 else "FAIL"
        tail = last[-1] if last else ""
        detail = ""
        if code != 0:
            bad = [l for l in last if "[FAIL]" in l or "[WARN]" in l]
            detail = "; ".join(bad) if bad else tail
            rows.add(v, status, detail or tail,
                     command=f"{py} {script} --root .", full_output=out, code=code,
                     duration_ms=duration_ms)
        elif any("[WARN]" in l for l in last):
            # WARN = 提示补不置红（退出码 0），但门总览必须可见，不得静默当 ok
            status = "WARN"
            bad = [l for l in last if "[WARN]" in l or "[N/A" in l]
            detail = "; ".join(bad) if bad else tail
            rows.add(v, status, detail or tail, duration_ms=duration_ms)
        elif last and last[-1] == "N/A":
            # 整门不适用 ⇒ 行状态 N/A；子项 N/A 见下一分支
            na = [l for l in last if "[N/A" in l]
            rows.add(v, "N/A", "; ".join(na) or tail, duration_ms=duration_ms)
        elif any("[N/A" in l for l in last):
            # 子项 N/A 只进 detail；行仍是 ok（不得把正常 PASS 轮误标成 N/A）
            na = [l for l in last if "[N/A" in l]
            rows.add(v, status, "; ".join(na) or tail, duration_ms=duration_ms)
        else:
            rows.add(v, status, tail, duration_ms=duration_ms)
    # E-06（#53）：成员侧没有 crosswalk 概念，被引用域证据列只能由父仓判（E-02）。
    # 成员 `atlas check` 给显式 N/A 出口，不静默缺席；父仓根有清单 ⇒ 归父仓，不在此出 N/A。
    if not (root / "atlas.solution.yaml").is_file():
        rows.add("证据列（被引用域）", "N/A",
                 "evidence_columns_parent_only：成员侧无 crosswalk 概念；"
                 "被引用成员 PRD 的证据列由父仓 atlas solution check 判（E-02）")


def check_factory(root: Path, rows: Row, py: str) -> None:
    tests = root / ".atlas" / "tests"
    if not tests.is_dir():
        # F53（2026-10-16，issue #17 残余；RFC-20261016-02 D91）：目录不在场 = 包装配没有可跑对象
        # = 「未走到这一步」，不是测试失败 —— 三态先例：`_GATE_PRECONDITIONS` / `GEN_NOT_READY`。
        # 触发面：新发行版装配态（RFC-20261114-01 起装配集不含出厂测试目录，出厂测试回归源包
        # 验收面——这是本行最常驻的合法态）、旧发行版装配态（npm 旧版不发布 tests/）、源包
        # 开发态（仓根本无 .atlas/）、装配损坏（路径被文件占用，is_dir 同样不成立）。否则
        # pytest 收集失败 exit 4 ⇒ 恒红，而 --fast 一跑就 OK —— 两相反结论并存，红被训练成噪声。
        # 文案两层（评审 M-1/m-2/m-3）：判据面（连实测路径；「或不是目录」覆盖文件形态，
        # 不对在场者谎称「未找到」）+ 出路（可执行的动作词；RFC-20261114-01 评审 M2：摘除后
        # 「重装跑齐」是死路，出路改述为「无跑齐义务 + 历史残留随更新移除」）。
        rows.add("对齐测试(.atlas/tests)", "SKIP",
                 f"前置未声明（未就绪，非失败）：{tests} 不存在或不是目录 —— "
                 "装配集不含包出厂测试目录（新发行版装配态 / 旧发行版装配态 / 源包开发态 / 装配损坏）。"
                 "包自检在源包跑（pytest tests）；项目侧无跑齐义务；历史装配态经 "
                 "atlas upgrade / install.sh 更新后本目录随之移除，本行恒为合法 SKIP")
        return
    started = time.perf_counter()
    code, out = run([py, "-m", "pytest", ".atlas/tests", "-q", "--no-header"], root,
                    timeout=FACTORY_TIMEOUT_S)
    duration_ms = _elapsed_ms(started)
    if code == 124:
        # 超时行专有诊断（issue #63）：预算值 + 最后进度行进 detail；full_output 已带
        # 部分输出（run() 超时分支）。判据不变：超时依旧 FAIL。
        last = out.strip().splitlines()[-1:][0] if out.strip() else ""
        rows.add("对齐测试(.atlas/tests)", "FAIL",
                 f"超时截断（>{FACTORY_TIMEOUT_S}s，实跑 {duration_ms // 1000}s）："
                 f"最后进度 {last[:120] or '(无输出)'}",
                 command=f"{py} -m pytest .atlas/tests -q --no-header",
                 full_output=out, code=code, duration_ms=duration_ms)
        return
    m = re.findall(r"(\d+) (passed|failed)", out)
    summary = " ".join(f"{n} {k}" for n, k in m) or out.strip().splitlines()[-1:][0] if out.strip() else ""
    rows.add("对齐测试(.atlas/tests)", "ok" if code == 0 else "FAIL", summary[:160],
             command=f"{py} -m pytest .atlas/tests -q --no-header", full_output=out, code=code,
             duration_ms=duration_ms)


def check_serial_execution(root: Path, rows: Row) -> None:
    """「执行串行」门（契约 §7.1，`DESIGN.md` D115，2026-10-19）。

    生成的运行器配置**必须** `workers: 1` + `fullyParallel: false`：靶场是共享有状态环境，
    同域用例必须按序串行（零步基线先于改态用例）；并行调度会打乱定义序 ⇒ 恒真误报 / 前提被前序污染。
    手改配置或封装运行方式注入并行 ⇒ **FAIL**（正确性纪律，不是「过期」的新鲜度问题 ⇒ 不降 WARN）。
    """
    cfg = load_layout(root).e2e_scripts_dir / "playwright.config.ts"
    if not cfg.is_file():
        rows.add("执行串行", "SKIP",
                 f"无 {load_layout(root).print_value('e2e_scripts')}/playwright.config.ts（E2E 资产未建）")
        return
    started = time.perf_counter()
    text = cfg.read_text(encoding="utf-8", errors="ignore")
    missing = []
    if not re.search(r"\bworkers\s*:\s*1\b", text):
        missing.append("workers: 1")
    if not re.search(r"\bfullyParallel\s*:\s*false\b", text):
        missing.append("fullyParallel: false")
    duration_ms = _elapsed_ms(started)
    if missing:
        rows.add("执行串行", "FAIL",
                 "运行器配置未串行：缺 " + " / ".join(missing) +
                 "（契约 §7.1：同域用例必须按序串行；共享有状态靶场并行会污染前提）",
                 duration_ms=duration_ms)
    else:
        rows.add("执行串行", "ok", "workers: 1 + fullyParallel: false",
                 duration_ms=duration_ms)


def check_generated(root: Path, rows: Row, py: str) -> None:
    gen = root / ".atlas" / "scripts" / "gen_e2e_scripts.py"
    if not gen.is_file():
        rows.add("生成物最新", "SKIP", "生成器不存在")
        return
    started = time.perf_counter()
    code, out = run([py, str(gen), "--root", ".", "--json"], root)
    duration_ms = _elapsed_ms(started)
    if code == GEN_NOT_READY:
        # 前置未声明（例：e2e.app_base_url 为空）= **未就绪**，不是失败：显式可见跳过 + 说清怎么变成可跑。
        # 三态语义（`3509 §B110`）：未就绪(SKIP) ≠ 生成物过期(WARN) ≠ 生成失败(FAIL)。
        # `run()` 把 stdout+stderr 拼在一起 ⇒ 先直解 JSON，不成再从拼接文本里抽 JSON 块（stderr 无花括号）。
        why = ""
        for blob in (out, (re.search(r"\{.*\}", out, re.S).group(0) if re.search(r"\{.*\}", out, re.S) else "")):
            if not blob:
                continue
            try:
                why = str(json.loads(blob).get("message", ""))
                break
            except Exception:
                continue
        if not why:
            why = out.strip().splitlines()[-1][:160] if out.strip() else ""
        rows.add("生成物最新", "SKIP", f"前置未声明（未就绪，非失败）：{why[:150]}",
                 duration_ms=duration_ms)
        return
    if code != 0:
        rows.add("生成物最新", "FAIL", out.strip().splitlines()[-1][:160] if out.strip() else "",
                 command=f"{py} {gen} --root . --json", full_output=out, code=code,
                 duration_ms=duration_ms)
        return
    info = None
    for blob in (out, (re.search(r"\{.*\}", out, re.S).group(0) if re.search(r"\{.*\}", out, re.S) else "")):
        if not blob:
            continue
        try:
            info = json.loads(blob)
            if isinstance(info, dict):
                break
        except Exception:
            continue
    if info is None or not isinstance(info, dict):
        rows.add("生成物最新", "WARN", "生成器输出非 JSON", duration_ms=duration_ms)
        return
    stale = [r["file"] for r in info.get("results", []) if r.get("changed")]
    if stale:
        rows.add("生成物最新", "WARN", "%d 个产物待重跑（例：%s）"
                 % (len(stale), Path(stale[0]).name), duration_ms=duration_ms,
                 remediation_hint={
                     "category": "truth-source-change",
                     "text": "确认生成器源码或输入是否变化。若产物确实过期，由人按生成"
                             "流程重跑并复核 diff；不要把重跑命令当作自动修复。",
                 })
    elif "基线报告兜底中" in out:
        rows.add("生成物最新", "WARN", "独立审查未执行（基线报告兜底中）",
                 duration_ms=duration_ms,
                 remediation_hint={
                     "category": "truth-source-change",
                     "text": "先确认独立审查流程是否完成；若未完成，由人按审查流程补跑"
                             "并留痕，再重新生成。不要把补跑命令当作自动修复。",
                 })
    else:
        rows.add("生成物最新", "ok", "%d 个页面脚本与索引反向视图均已最新" % info.get("generated", 0),
                 duration_ms=duration_ms)


def check_review_report(root: Path, rows: Row) -> None:
    """「审查报告形态」常驻巡检门（gates.md §2.2；F21，2026-10-15）。
    调 `validate_review_report.validate_report()` 对最新 E2E 审查报告进行形态与状态复算：
    - 缺报告 / 未开户：SKIP
    - 基线兜底报告（N/0）：WARN 随行披露（诚实降级，揭发未审状态）
    - 形态门通过：ok
    - 形态门失败（如手写假桩缺字段、映射自相矛盾）：FAIL 揭发伪造证据

    报告定位走生成器同一个 `latest_review_report()`（单源，issue #44）：验收 / 首跑 /
    执行器留痕不再被误当报告；同日基线消歧口径也随之统一。
    """
    lay = load_layout(root)
    reviews_dir = lay.e2e_reviews_dir
    if not reviews_dir.is_dir():
        rows.add("审查报告形态", "SKIP", f"无 {lay.print_value('e2e_reviews')} 目录")
        return

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from gen_e2e_scripts import latest_review_report  # noqa: E402
    except Exception as exc:  # noqa: BLE001 — 装配缺件可能抛 FileNotFoundError，不得让巡检崩溃
        rows.add("审查报告形态", "SKIP",
                 f"无法加载 scripts/gen_e2e_scripts.py（{type(exc).__name__}）")
        return
    latest = latest_review_report(reviews_dir)
    if latest is None:
        rows.add("审查报告形态", "SKIP", "无符合命名规范的审查报告目录")
        return

    try:
        from validate_review_report import validate_report  # noqa: E402
    except ImportError:
        rows.add("审查报告形态", "SKIP", "无 scripts/validate_review_report.py")
        return

    started = time.perf_counter()
    res = validate_report(latest)
    duration_ms = _elapsed_ms(started)
    if res.status == "FAIL":
        fails = [c["check"] for c in res.checks if c.get("level") == "FAIL"]
        rows.add("审查报告形态", "FAIL", f"{latest.name} 形态不合规（例：{fails[:2]}）",
                 duration_ms=duration_ms)
    elif res.status == "WARN":
        rows.add("审查报告形态", "WARN", f"{latest.name} 处于未审基线或含警告（状态={res.status}）",
                 duration_ms=duration_ms)
    else:
        rows.add("审查报告形态", "ok", f"{latest.name} 形态合规且状态一致",
                 duration_ms=duration_ms)


def check_drift(root: Path, rows: Row) -> None:
    """「结构漂移」门（gates.md §2.2，2026-10-04 登记）：只读 refresh_structure 落的
    漂移标记，**不做二次判定**。标记 = 最近一次 --apply 刷新发现的事实表键级增删
    （源码结构变更未经 apply 登记的信号）；登记语义归收口对账人终审 ⇒ WARN 不置红。

    基准 = **项目根** `.adapter-out/`（2026-10-15 统一，issue #8）。此前本门读
    `.atlas/spec/structure/.adapter-out/`，而图谱层写项目根 ⇒ 同名两处，现场出现
    「`git status` 里有 `.adapter-out/`，本门却说『无 .adapter-out 产物目录』」的矛盾
    （排查者会先怀疑门坏）。统一后 SKIP 文案**带上实际路径**，这类「SKIP 与现场不一致」
    一眼能看出问的是哪条路径。
    """
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from refresh_structure import adapter_out_dir  # noqa: E402  单源：落点只此一处
    except ImportError:
        adapter_out_dir = lambda r: r / ".adapter-out"  # noqa: E731  旧装配缺该模块时的退路
    out_dir = adapter_out_dir(root)
    marker = out_dir / "_drift.json"
    if not out_dir.is_dir():
        rows.add("结构漂移", "SKIP", f"结构环未跑（未找到 {out_dir}）")
        return
    if not marker.is_file():
        rows.add("结构漂移", "ok", "最近一次事实刷新无键级增删")
        return
    started = time.perf_counter()
    try:
        d = json.loads(marker.read_text(encoding="utf-8"))
        drifts = d.get("drifts") or []
    except (OSError, json.JSONDecodeError):
        rows.add("结构漂移", "WARN", "漂移标记不可解析（.adapter-out/_drift.json）",
                 duration_ms=_elapsed_ms(started))
        return
    if not drifts:
        rows.add("结构漂移", "ok", "漂移标记为空", duration_ms=_elapsed_ms(started))
        return
    parts = []
    for x in drifts[:3]:
        add = (x.get("added") or ["—"])[:2]
        rem = (x.get("removed") or ["—"])[:2]
        parts.append(f"{x.get('kind', '?')} +{add} -{rem}")
    more = "" if len(drifts) <= 3 else f"（共 {len(drifts)} 处）"
    rows.add("结构漂移", "WARN",
             f"最近一次事实刷新检测到未登记键级变更（.adapter-out/_drift.json）：{'；'.join(parts)}{more}；"
             "请按偏差三岔口在收口逐条处置（apply/reference.md §5.3）",
             duration_ms=_elapsed_ms(started))


def _parse_manifest(path: Path) -> dict | None:
    """读 `.atlas/MANIFEST.json`：`{digest: str, files: {rel: sha256}}` 两键齐才认。

    形态非法返回 None（调用方据此给「形态非法」WARN，不猜、不静默）。
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (isinstance(data, dict) and isinstance(data.get("digest"), str)
            and isinstance(data.get("files"), dict)
            and all(isinstance(k, str) and isinstance(v, str) for k, v in data["files"].items())):
        return data
    return None


def _name_capped(keys: list[str], cap: int = 10) -> str:
    shown = "、".join(keys[:cap])
    return shown + (f" 等 {len(keys)} 项" if len(keys) > cap else "")


def _copy_drift(root: Path, manifest_file: Path) -> tuple[dict | None, int]:
    """副本侧漂移复算（RFC-20261205-03 check 侧，`QUEUE.md:79` 另一半）。

    只在「manifest 在场 ∧ manifest.digest == 装配戳」配对成立后调用：比的是 `.atlas`
    现状 ⇔ 它自带 MANIFEST 基线，与源包是否前进无关。`unverifiable`（无 MANIFEST /
    坏 JSON / 半态 / 副本装配集不可枚举）⇒ 返回 None，调用方保持既有文案，不新增误报。
    `expected_dirs` 复用 `backflow.BACKFLOW_DIRS`（与 install `pkg_dirs` 四表守恒钉
    同步），不复制目录清单。

    返回 `(漂移结果 | None, 实测毫秒)`；结果只在 `ok` 态返回（`unverifiable` 视为无）。
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from backflow import BACKFLOW_DIRS  # noqa: E402  单源：与 install pkg_dirs 同表
        from pkg_digest import copy_drift  # noqa: E402
    except ImportError:
        return None, 0
    started = time.perf_counter()
    try:
        drift = copy_drift(root / ".atlas", manifest_file, BACKFLOW_DIRS)
    except Exception:  # noqa: BLE001 —— WARN 增强面失败不得把门判红
        return None, _elapsed_ms(started)
    elapsed = _elapsed_ms(started)
    if drift.get("state") != "ok" or not (
            drift["modified"] or drift["added"] or drift["deleted"]):
        return None, elapsed
    return drift, elapsed


def _drift_parts(drift: dict) -> tuple[list[str], int]:
    """漂移逐文件指名（改/增/删各 cap 10 + 计数），返回 (分段文案, 总项数)。"""
    parts = []
    if drift["modified"]:
        parts.append("改=" + _name_capped(drift["modified"]))
    if drift["added"]:
        parts.append("增=" + _name_capped(drift["added"]))
    if drift["deleted"]:
        parts.append("删=" + _name_capped(drift["deleted"]))
    total = len(drift["modified"]) + len(drift["added"]) + len(drift["deleted"])
    return parts, total


def check_version(root: Path, rows: Row, full: bool = True) -> None:
    """「装配版本」对账（gates.md §2.2，P3；2026-10-05）：.atlas/VERSION 记装配时的
    源包内容摘要，与当前源包重算摘要比对——不一致 ⇒ WARN（源包已前进/落后于装配态，
    重跑 install.sh 前先回灌对账）。漂移是常态信号非门禁失败 ⇒ WARN 不置红
    （check_drift 同款语义）。算法单点 = scripts/pkg_digest.py（两侧同文件，防双端漂移）。

    F37（2026-10-15）：历史坏戳 `e3b0c44298fc1c14`（= `sha256('')[:16]`）单列一条
    **根因级** WARN，不走「源包已前进/落后」——那条会把人引向对账，而真正该做的是
    重装。坏戳由旧安装器产出：旧 `digest()` 拿**绝对** parts 判 `SKIP_DIRS`，npm 全局
    安装的源包位于 `<prefix>/lib/node_modules/<pkg>` ⇒ 每个文件都被滤掉 ⇒ 空摘要落戳，
    而副本侧同错重算 ⇒ 两侧恒等 ⇒ 本门恒 ok。修后 `digest()` 对空装配直接抛
    `EmptyAssembly`，故该哨兵只可能对应「修复前落的戳」。

    `RFC-20261023-02` ②（2026-10-23）：`.atlas/MANIFEST.json` 装配基线（逐文件摘要）。
    * **配对校验先行**：manifest.digest ≠ 装配戳 ⇒ 半态，退聚合口径并指名重装
      （写序「先 MANIFEST 后 VERSION」保证 VERSION 在场即 manifest 已齐，B1）；
    * 配对成立且漂移 ⇒ **逐文件指名**（改/增/删，各 cap 10 + 计数）；
    * 旧装配无 manifest ⇒ 聚合口径 + ok 行尾注「正式判据未齐」（status 仍 ok）；
    * 两分支 WARN 文案均保留 M68 三词（`atlas upgrade` / `install.sh` / `backflow`）。

    `RFC-20261205-03`（check 侧，`QUEUE.md:79` 另一半）：配对成立后再对**副本侧**调用
    `pkg_digest.copy_drift`（比 `.atlas` 现状 ⇔ 自带 MANIFEST 基线）——源包健康但副本
    手改 ⇒ WARN 逐文件指名（升级会覆盖，先回灌/提交或 `atlas update --force`）；源包
    已漂移 ⇒ 既有 WARN 尾追加「副本侧另有漂移」；`unverifiable`/零漂移 ⇒ 文案不变。
    副本全量复算只在 `full`（非 `--fast`）路径执行，耗时并入本行 `duration_ms`。
    """
    version_file = root / ".atlas" / "VERSION"
    if not version_file.is_file():
        rows.add("装配版本", "SKIP", "无 .atlas/VERSION（旧装配；install.sh ≥ 2026-10-05 起落戳）")
        return
    lines = [l.strip() for l in version_file.read_text(encoding="utf-8").splitlines() if l.strip()]
    if len(lines) < 3:
        rows.add("装配版本", "WARN", ".atlas/VERSION 形态非法（应为 摘要/时间/源包路径 三行）")
        return
    stamped, _when, source = lines[0], lines[1], lines[2]
    if stamped == EMPTY_DIGEST:
        rows.add("装配版本", "WARN",
                 "历史坏戳（旧安装器把空装配当成合法摘要：摘要 == sha256('')[:16]）"
                 "——重跑 install.sh 重新落戳；此戳不承载任何内容信息，本门此前恒 ok")
        return
    source_dir = Path(source)
    if not source_dir.is_dir():
        # RFC-20261129-01 P2（翻案登记：原裁决 = tests/test_atlas_check.py
        # test_check_version_skips_legacy_or_lost_source 的「SKIP 不误报」，本分支
        # 由 SKIP 升 WARN）——源包不可达时对账面整体失效，武装了但瞎不该无声。
        rows.add("装配版本", "WARN",
                 f"对账面失效：源包路径不可达（{source}）——成因常见 npx 缓存清理 / nvm 切 prefix / 源仓移动；"
                 "装配副本照常运行，但本门已无法核对副本新鲜度。修复：跑 atlas update"
                 "（本地源仓形态重跑 install.sh）重落 VERSION 锚；"
                 "npx 缓存形态此提示会随缓存清理复发，建议改用 npm 全局或本地源仓安装形态",
                 )
        return
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from pkg_digest import EmptyAssembly, manifest  # noqa: E402  延迟导入：旧装配无此文件时走 SKIP
    except ImportError:
        rows.add("装配版本", "SKIP",
                 "无 scripts/pkg_digest.py 或版本过旧（无 EmptyAssembly）——重跑 install.sh 补齐")
        return
    started = time.perf_counter()
    try:
        current = manifest(source_dir)
    except EmptyAssembly as e:
        # 独立子句且**排在 (OSError, ValueError) 之前**：EmptyAssembly 是 ValueError 子类，
        # 并进同一个 tuple 会被当成 SKIP，而「装配集为空」绝不是合法降级。
        rows.add("装配版本", "WARN", f"装配集为空，摘要不可信（{e}）——源包疑似不完整，重跑 install.sh",
                 duration_ms=_elapsed_ms(started))
        return
    except (OSError, ValueError) as e:
        # RFC-20261129-01 P2：同 :756 翻案——摘要算不出来 = 对账面失效，出声而非静默 SKIP。
        rows.add("装配版本", "WARN",
                 f"对账面失效：源包摘要计算失败（{e}）——修复：跑 atlas update"
                 "（本地源仓形态重跑 install.sh）；npx 缓存形态此提示会随缓存清理复发，"
                 "建议改用 npm 全局或本地源仓安装形态",
                 duration_ms=_elapsed_ms(started))
        return
    duration_ms = _elapsed_ms(started)

    manifest_file = root / ".atlas" / "MANIFEST.json"
    recorded = _parse_manifest(manifest_file) if manifest_file.is_file() else None
    if manifest_file.is_file() and recorded is None:
        rows.add("装配版本", "WARN",
                 ".atlas/MANIFEST.json 形态非法（应为 {digest, files} 两键）——"
                 "重跑 install.sh 补齐；源包侧 `atlas upgrade` / `install.sh` 落戳，"
                 "细节走 `backflow.py` 三态对账",
                 duration_ms=duration_ms)
        return
    if recorded is not None:
        if recorded["digest"] != stamped:
            rows.add("装配版本", "WARN",
                     f"manifest 与 VERSION 不配套（manifest {recorded['digest']} ≠ 装配戳 {stamped}）"
                     "——半态装配，重跑 install.sh；`atlas upgrade` / `install.sh` 落戳后 "
                     "`backflow.py` 可对账细节",
                     duration_ms=duration_ms)
            return
        if current["digest"] == stamped:
            drift, drift_ms = _copy_drift(root, manifest_file) if full else (None, 0)
            duration_ms += drift_ms
            if drift:
                parts, total = _drift_parts(drift)
                rows.add("装配版本", "WARN",
                         f"源包与装配态一致（{stamped}），但副本相对自带装配基线有漂移"
                         f"（{total} 项）：" + "；".join(parts)
                         + "——这是副本手改，升级会被整包覆盖；先回灌/提交，或 "
                           "`atlas update` 的强制覆盖档（覆盖自负）",
                         duration_ms=duration_ms)
                return
            rows.add("装配版本", "ok",
                     f"源包与装配态一致（{stamped}，{len(current['files'])} 文件基线齐）",
                     duration_ms=duration_ms)
            return
        old, new = recorded["files"], current["files"]
        changed = sorted(k for k in set(old) & set(new) if old[k] != new[k])
        added = sorted(set(new) - set(old))
        removed = sorted(set(old) - set(new))

        def _name(keys: list[str]) -> str:
            shown = "、".join(keys[:10])
            return shown + (f" 等 {len(keys)} 项" if len(keys) > 10 else "")

        named = []
        if changed:
            named.append("改=" + _name(changed))
        if added:
            named.append("增=" + _name(added))
        if removed:
            named.append("删=" + _name(removed))
        if not named:
            named.append("摘要不一致但逐文件无差异（manifest 与摘要算法不同代）——重跑 install.sh")
        drift, drift_ms = _copy_drift(root, manifest_file) if full else (None, 0)
        duration_ms += drift_ms
        copy_note = ""
        if drift:
            parts, total = _drift_parts(drift)
            copy_note = f"；副本侧另有漂移（相对自带装配基线，{total} 项）：" + "；".join(parts)
        rows.add("装配版本", "WARN",
                 f"源包已前进/落后于装配态（装配 {stamped} → 当前 {current['digest']}）："
                 f"改 {len(changed)} / 增 {len(added)} / 删 {len(removed)}；" + "；".join(named)
                 + "。生效：npm 全局源包态 `atlas upgrade` 后在项目里跑 `atlas update`；"
                 "本地源仓态重跑 `install.sh`；差异明细跑 `backflow.py` 三态对账"
                 "（SOURCE_ONLY 拒绝护栏；D79 ⑤）" + copy_note,
                 duration_ms=duration_ms)
        return

    # 旧装配（VERSION 在场、manifest 缺）：干净的历史语义，不新增红；聚合口径 + 补装提示。
    if current["digest"] == stamped:
        rows.add("装配版本", "ok",
                 f"源包与装配态一致（{stamped}）；旧装配无 manifest——正式判据未齐，重跑 install.sh 补",
                 duration_ms=duration_ms)
        return
    rows.add("装配版本", "WARN",
             f"源包已前进/落后于装配态（装配 {stamped} → 当前 {current['digest']}）；"
             "旧装配无 manifest（无法逐文件指名）——重跑 install.sh 补齐。"
             "生效：npm 全局源包态 `atlas upgrade` 后在项目里跑 `atlas update`；"
             "本地源仓态重跑 `install.sh`；差异明细跑 `backflow.py` 三态对账"
             "（SOURCE_ONLY 拒绝护栏；D79 ⑤）",
             duration_ms=duration_ms)


def check_write_claims(root: Path, rows: Row) -> None:
    """「写面残留」门（M3，`RFC-20261022-01` 批 3；`apply/reference.md` §5.1）。

    只 glob `.atlas/runs/write-claims/*.json`：有未释放的 claim ⇒ WARN 指名
    （任务完成后的收口应 `write_claim.py release`；残留 = 收口漏了一步）。
    这是**提醒面不是门禁**：残留不影响退出码——`validate_e2e_index` 的事后兜底
    保留不撤（D 类不一致仍由它咬）。
    """
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from write_claim import scan_residuals  # noqa: E402  单源：落点/格式只此一处
    except ImportError:
        rows.add("写面残留", "SKIP", "无 scripts/write_claim.py（旧装配；纪律照旧）")
        return
    try:
        residuals = scan_residuals(root)
    except OSError as e:
        rows.add("写面残留", "SKIP", f"claims 目录不可读（{e}）")
        return
    if not residuals:
        rows.add("写面残留", "ok", "无未释放的写面 claim")
        return
    parts = [f"{x['file']}（{x['task']}）" for x in residuals[:3]]
    more = "" if len(residuals) <= 3 else f"…共 {len(residuals)} 个"
    rows.add("写面残留", "WARN",
             f"{len(residuals)} 个未释放的写面 claim：{'；'.join(parts)}{more}"
             "（claims 是运行态，不进 git 历史）",
             remediation_hint={
                 "category": "environment",
                 "text": "确认对应任务是否已完成；若已完成，由人释放对应 claim 后重新"
                         "检查。claims 是运行态，不写入 git 历史。",
             })


def check_ablation_residue(root: Path, rows: Row) -> None:
    """「消融残留」门（P3 首切片；RFC-20261101-04）。

    只读项目外 active 真相源：无 active + 无项目标记 ⇒ N/A；健康 active（未超时、
    marker/manifest/备份/触达文件全一致）⇒ ok + 剩余时间；其余异常 ⇒ WARN。
    **出生 WARN，永不 FAIL**；不自动 restore、不写项目。schema/读取单源在
    `scripts/ablation.py` 的 `inspect_root()`。
    """
    started = time.monotonic()
    try:
        from ablation import inspect_root  # noqa: E402  同目录单源
    except ImportError:
        rows.add("消融残留", "SKIP", "无 scripts/ablation.py（旧装配；纪律照旧）",
                 duration_ms=_elapsed_ms(started))
        return
    try:
        res = inspect_root(root)
    except Exception as exc:  # 坏输入不能把检查判红
        rows.add("消融残留", "WARN", f"状态不可核（{type(exc).__name__}）",
                 duration_ms=_elapsed_ms(started))
        return
    status = {"na": "N/A", "ok": "ok", "warn": "WARN"}.get(res.get("status"), "WARN")
    rows.add("消融残留", status, str(res.get("detail", "")),
             duration_ms=_elapsed_ms(started))


def check_repo_surface(root: Path, rows: Row) -> None:
    """仓库面治理（`RFC-20261204-06` / `RFC-20261204-07`）：顶层白名单 + 重复正文。**FAIL 门**。

    源仓专用（登记表 `docs/governance/repo-surface.json` 在才跑）；采纳仓装配态无此表
    ⇒ SKIP，不假装通过。判据与检查器单源在 `scripts/repo_surface.py`，本处只做编排。
    """
    if not (root / "docs" / "governance" / "repo-surface.json").is_file():
        rows.add("仓库面治理", "SKIP",
                 "前置未声明（未就绪，非失败）：无 docs/governance/repo-surface.json（非源仓）")
        return
    started = time.monotonic()
    try:
        result = load_module("repo_surface").check(root)
    except Exception as exc:  # fail-closed：登记表在而检查器坏掉，不能退化成 WARN 假绿
        rows.add("仓库面治理", "FAIL", f"检查器执行失败：{exc}",
                 duration_ms=_elapsed_ms(started))
        return
    top = result["top_level"]
    issues: list[str] = []
    if top["unregistered"]:
        issues.append("未登记 " + "、".join(top["unregistered"]))
    if top["missing"]:
        issues.append("登记未落地 " + "、".join(top["missing"]))
    issues.extend(top["kind_mismatch"])
    if result["duplicates"]:
        issues.append(f"重复正文 {len(result['duplicates'])} 组")
    if issues:
        rows.add("仓库面治理", "FAIL", "；".join(issues),
                 duration_ms=_elapsed_ms(started))
    else:
        rows.add("仓库面治理", "ok", "顶层白名单与重复正文均无未登记项",
                 duration_ms=_elapsed_ms(started))


def check_deferred_registration(root: Path, rows: Row) -> None:
    """后置登记门（`RFC-20261207-04`）：新增文本里的后置措辞必须带 `DEF-` 引用。

    只扫 `proposals/`、`docs/` 的**本次新增行**（`git diff HEAD`）与未跟踪 `.md`；
    非 git 仓库无法界定改动 ⇒ SKIP（不假装通过，也不误判为违规）。
    与 `validate_deferred` 分工：本门管「说了后置有没有登记」，后者管「登记了有没有还」。
    """
    started = time.monotonic()
    try:
        result = deferred_ledger.scan_added(
            root, os.environ.get("ATLAS_DEFER_DIFF_BASE", "HEAD"))
    except Exception as exc:  # fail-closed：扫描器坏掉不能退化成假绿
        rows.add("后置登记", "FAIL", f"扫描失败：{exc}",
                 duration_ms=_elapsed_ms(started))
        return
    if result["state"] != "ok":
        rows.add("后置登记", "SKIP", f"无法扫描（{result['detail']}）",
                 duration_ms=_elapsed_ms(started))
        return
    hits = result["hits"]
    if hits:
        detail = "；".join(f"{h['file']}:{h['line']} {h['text'][:70]}" for h in hits[:8])
        rows.add("后置登记", "FAIL",
                 f"{len(hits)} 处后置措辞未登记（同行补 DEF-YYYYMMDD-NN 或登记账本）：{detail}",
                 full_output="\n".join(f"{h['file']}:{h['line']}: {h['text']}" for h in hits),
                 duration_ms=_elapsed_ms(started))
        return
    rows.add("后置登记", "ok", f"新增文本无未登记后置措辞（base={result['base']}）",
             duration_ms=_elapsed_ms(started))


# E2E 就绪归因（RFC-20261103-07 D1）：机读分类，用于区分「设计不接 / 缺决策 /
# 缺工作 / 环境未起」——这四者在人读输出里同为 SKIP，读不出归因。
E2E_SKIP_REASONS = (
    "gate_off",              # 无分片且无脚本目录：本环未接入
    "not_declared",          # e2e.app_base_url 为空
    "not_generated",         # 有分片/用例，页面脚本不存在
    "app_login_undeclared",  # 靶场已声明、登录形态未声明（提示，不单独构成跳过）
    "env_not_ready",         # 靶场不可达
)


def _profile_scalar(text: str, key: str) -> str:
    """取 profile 顶层标量值（剥行内注释）；缺失 / 空 / null 返回空串。"""
    m = re.search(rf"^[^\S\n]*{re.escape(key)}:[^\S\n]*(\S*)", text, re.M)
    if not m:
        return ""
    v = strip_inline_comment(m.group(1)).strip()
    return "" if v in ("null", "~", '""', "''") else v


def app_login_declared(text: str) -> bool:
    """`e2e.app_login` 段是否已声明：行内非空值，或其后缩进的 `mode:` 子键。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^([^\S\n]*)app_login:", line)
        if not m:
            continue
        rest = strip_inline_comment(line.split(":", 1)[1]).strip()
        if rest and rest not in ("null", "~", '""', "''"):
            return True
        indent = len(m.group(1))
        for nxt in lines[i + 1:]:
            if not nxt.strip():
                continue
            if len(nxt) - len(nxt.lstrip()) <= indent:
                return False
            if re.match(r"^[^\S\n]*mode:", nxt):
                return True
        return False
    return False


def e2e_readiness(text: str, cases_dir: Path, scripts_dir: Path, page: str | None,
                  reachable: bool | None = None) -> str | None:
    """就绪归因：`None` = 可跑；否则返回 `E2E_SKIP_REASONS` 之一。

    优先级 = 「先看是否接入，再看缺什么」：gate_off → not_declared →
    not_generated → app_login_undeclared → env_not_ready。
    `reachable=None` 表示尚未探测（早退分支用）：此时不产出 env_not_ready。
    """
    has_cases = cases_dir.is_dir() and any(cases_dir.glob("*.md"))
    has_scripts = scripts_dir.is_dir() and any(scripts_dir.glob("*.spec.ts"))
    if not has_cases and not scripts_dir.is_dir():
        return "gate_off"
    if not _profile_scalar(text, "app_base_url"):
        return "not_declared"
    if (page and not (scripts_dir / f"{page}.spec.ts").is_file()) or (has_cases and not has_scripts):
        return "not_generated"
    if not app_login_declared(text):
        return "app_login_undeclared"
    if reachable is False:
        return "env_not_ready"
    return None


def check_e2e(root: Path, rows: Row, page: str | None) -> None:
    # 整门 wall time：含 reset / TCP 探测 / runner / browser probe / 真跑；
    # 早退 SKIP 行没有执行段，duration_ms 保持 None。
    started_gate = time.perf_counter()
    lay = load_layout(root)
    prof = lay.stack_profile
    text = prof.read_text(encoding="utf-8") if prof.is_file() else ""
    # 值抽取正则只用 `[^\S\n]`（同行空白），不得用 `\s`——`\s` 会跨行匹配，把下一行的
    # 键名当成值（2026-10-04 门禁负向用例 #2：`app_base_url:` 空值后跟 `reset:` ⇒ 被误读成已声明）。
    m = re.search(r"^[^\S\n]*cases_dir:[^\S\n]*(\S+)", text, re.M)
    scripts = lay.e2e_scripts_dir
    _reason = e2e_readiness(text, lay.e2e_cases_dir, scripts, page)
    if not scripts.is_dir():
        rows.add("E2E 真跑", "SKIP", "无脚本目录（门控态）",
                 extra={"skip_reason": _reason or "gate_off"})
        return
    # 页面脚本扩展名（单轨 node-playwright，3507 BO 单轨化）
    _ext = ".spec.ts"
    target = scripts if not page else scripts / f"{page}{_ext}"
    if page and not Path(target).is_file():
        rows.add("E2E 真跑", "SKIP", f"无 {page}{_ext}（{strip_inline_comment(m.group(1)) if m else 'cases_dir'} 未建？）",
                 extra={"skip_reason": _reason or "not_generated"})
        return
    # E1 单段：真实栈由业务侧拉起，atlas_check 不再起原型静态服务。
    mbase = re.search(r"^[^\S\n]*app_base_url:[^\S\n]*(\S+)", text, re.M)
    if not mbase or strip_inline_comment(mbase.group(1)) in ("null", "~", '""', "''"):
        rows.add("E2E 真跑", "SKIP",
                 "e2e.app_base_url 为空（单段执行：真实栈地址未声明；业务侧拉起后重跑）",
                 extra={"skip_reason": _reason or "not_declared"})
        return
    # 地址已声明但**靶场不可达** ⇒ 同为「未就绪」，不是失败（`gates.md` 2.2 本行的「不查什么」
    # = 真栈没起来时的任何结论，那时只报 SKIP）：少这一步就会把整批 `goto` 失败记成 FAIL
    # （2026-10-04 实测 79 failed 全因前端未起），真红与假红不可区分 ⇒ 狼来了效应（`3509 §B189-1`）。
    _ok, _why = _url_reachable(strip_inline_comment(mbase.group(1)))
    if not _ok:
        rows.add("E2E 真跑", "SKIP",
                 f"ENV_ISSUE：e2e.app_base_url 不可达（{strip_inline_comment(mbase.group(1))}；{_why}）"
                 "——真实栈未就绪，非用例失败",
                 extra={"skip_reason": "env_not_ready"})
        return
    # 靶场重置（2026-09-30，台账 P4）：零步基线与用例前提假设种子初始态，真栈持久化
    # 跨 run 残留 ⇒ 声明了 `e2e.reset`（shell 命令串）就在真跑前执行；非零 ⇒ FAIL
    # （重置失败时继续跑 = 带着脏状态跑，结论不可信）。
    mreset = re.search(r"^[^\S\n]*reset:[^\S\n]*(\S.*\S)[^\S\n]*$", text, re.M)
    if mreset and strip_inline_comment(mreset.group(1)) not in ("null", "~"):
        reset_cmd = _reset_command(mreset.group(1))
        code_r, out_r = run(reset_cmd, root, timeout=300, shell=True)
        if code_r != 0:
            rows.add("E2E 真跑" + (f"[{page}]" if page else "（六页）"), "FAIL",
                     f"e2e.reset 失败（exit {code_r}）：{out_r.strip()[-200:]}",
                     command=reset_cmd, full_output=out_r, code=code_r,
                     duration_ms=_elapsed_ms(started_gate))
            return
    # node 单轨（3507 BO）：运行器解析 + **可解析性判据**（issue #24，`DESIGN.md` D101）。
    # 判据本体 = 「从 `资产根/e2e/scripts/` 出发 `@playwright/test` 可解析」——
    # 即 `gates.md` 2.2 本行早写明的「按**依赖可导入性**，不按路径存在」；
    # 二进制存在只是必要条件（此前把它当充要条件 ⇒ ESM 项目上「找得到 bin、解析不到模块」半生效，
    # 错误落到运行期并被计成「跑失败 / 无结果」）。解析/探针/修复全走单源内核 `_support/pw_runner.py`。
    nm = re.search(r"^[^\S\n]*node_modules:[^\S\n]*(\S+)", text, re.M)
    nm_rel = Path(strip_inline_comment(nm.group(1))) if nm else None
    pw_bin, node_path, runner_source, why = pw_runner.resolve(root, str(nm_rel) if nm_rel else None)
    if pw_bin is None:
        disp_bin = (nm_rel / ".bin" / pw_runner.PW_BIN_NAME) if nm_rel else "未配置"
        hint = f"（提示：请在 {nm_rel.parent if nm_rel else '.'} 执行 npm i -D {pw_runner.MODULE_SPEC}）"
        rows.add("E2E 真跑", "FAIL",
                 f"node-playwright 可执行文件不存在：{disp_bin}（stack-profile e2e.node_modules）{hint}",
                 command="", full_output=f"pw_bin not found: {pw_bin}\n提示：请先在对应目录安装 {pw_runner.MODULE_SPEC}",
                 duration_ms=_elapsed_ms(started_gate))
        return
    # 判据本体（与执行器同一实现、同一修复）：不成立 ⇒ 先试全局兜底修复，复检仍不过 ⇒ FAIL。
    # 修复成功 ⇒ 真跑能跑，但结论依赖**机器全局状态**（非项目自足）⇒ 降为 WARN 并在行内写明。
    runner_status, runner_detail, runner_note = pw_runner.ensure_resolvable(
        scripts, pw_runner.resolution_root(scripts, root), source=runner_source, nm_dir=node_path)
    if runner_status == "fail":
        rows.add("E2E 真跑", "FAIL",
                 f"node 运行器判据不成立：{runner_detail}（判据 = 依赖可导入性，不按路径存在；gates.md 2.2）",
                 command="", full_output=f"probe failed at {scripts}\n{runner_detail}",
                 duration_ms=_elapsed_ms(started_gate))
        return
    # 浏览器就绪判据（issue #38，`DESIGN.md` D124）：模块可解析 ≠ launch 可成——npm 装包不自动
    # 下载浏览器，缺 ⇒ launch 阶段才炸，门此前已判「就绪」= 谎报（错误落到 Playwright 内部报错、
    # 非门的显式输出）。判据 = playwright 自算的 chromium 可执行路径存在（吃 `PLAYWRIGHT_BROWSERS_PATH`），
    # 或 `ATLAS_PLAYWRIGHT_CHANNEL` 已设（launch 走系统通道浏览器，缓存判据不适用）。
    # 不成立 ⇒ FAIL 指名安装命令——与上分支「运行器可执行不存在 ⇒ FAIL + npm i 提示」同族：
    # E2E 意图已声明、依赖装了一半，不是「前置未声明」的 SKIP。
    br_ok, br_detail = pw_runner.probe_browser(scripts)
    if not br_ok:
        rows.add("E2E 真跑", "FAIL",
                 f"node 浏览器判据不成立：{br_detail}",
                 command="", full_output=f"browser probe at {scripts}\n{br_detail}",
                 duration_ms=_elapsed_ms(started_gate))
        return
    spec_arg = f"{page}.spec.ts" if page else ""
    node_path_env = f"NODE_PATH={node_path} " if node_path else ""
    # **执行 cwd = 生成物所在目录**（issue #29 / `DESIGN.md` D106）：生成物里的相对路径全是
    # cwd 相对的（`storageState: ".atlas-auth/state.json"`、`outputDir: ".atlas-run"`、mock fixture）。
    # 此前本门用 cwd=项目根 + `-c <相对路径>` 跑，Playwright 把 storageState 解析到 `<root>/.atlas-auth/`
    # ⇒ **读不到人的会话**（并在那儿写一个空 state）⇒ 未登录态跑用例 ⇒ 20s 超时假红。
    # 控制台（`e2e_console`）本来就是 `cd scripts` 再跑 —— 本门与它对齐，两个入口一个口径。
    cmd = f"{node_path_env}{pw_bin} test -c playwright.config.ts {spec_arg}".strip()
    code, out = run(cmd, scripts, timeout=1800, shell=True)
    m2 = re.findall(r"(\d+) (passed|failed|error)", out)
    summary = " ".join(f"{n} {k}" for n, k in m2) or "无结果"

    results_json = scripts / ".atlas-run" / "results.json"
    parsed_stats = {}
    if results_json.is_file():
        try:
            rdata = json.loads(results_json.read_text(encoding="utf-8"))
            stats = rdata.get("stats", {})
            parsed_stats = {
                "expected": stats.get("expected", 0),
                "unexpected": stats.get("unexpected", 0),
                "flaky": stats.get("flaky", 0),
                "skipped": stats.get("skipped", 0),
                "duration_ms": stats.get("duration", 0),
            }
        except Exception:
            pass

    full_err_output = out
    if code != 0 and results_json.is_file():
        try:
            rdata = json.loads(results_json.read_text(encoding="utf-8"))
            err_details = []
            for suite in rdata.get("suites", []):
                for spec in suite.get("specs", []):
                    for t in spec.get("tests", []):
                        if t.get("status") == "unexpected":
                            title = " > ".join(t.get("titlePath", [spec.get("title", "")]))
                            res_list = t.get("results", [])
                            err_msg = ""
                            if res_list and "error" in res_list[0]:
                                err_msg = res_list[0]["error"].get("message", "")
                            err_details.append(f"FAILED: {title}\n{err_msg}")
            if err_details:
                full_err_output = "\n".join(err_details) + "\n\n--- Playwright Raw Output ---\n" + out
        except Exception:
            pass

    if code == 0:
        summary_path = root / ".atlas" / "runs" / "e2e-summary.json"
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        git_head, git_dirty = "unknown", False
        try:
            p_head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root),
                                    capture_output=True, text=True, timeout=5)
            if p_head.returncode == 0:
                git_head = p_head.stdout.strip()
            p_st = subprocess.run(["git", "status", "--porcelain"], cwd=str(root),
                                  capture_output=True, text=True, timeout=5)
            if p_st.returncode == 0:
                git_dirty = bool(p_st.stdout.strip())
        except Exception:
            pass

        summary_payload = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "git_head": git_head,
            "git_dirty": git_dirty,
            "page": page,
            "status": "ok",
            "summary": summary,
            "stats": parsed_stats,
            "results_path": str(results_json.relative_to(root)) if results_json.is_file() and results_json.is_relative_to(root) else None,
        }
        try:
            summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    level = "ok" if code == 0 else "FAIL"
    if level == "ok" and runner_note:
        # 运行器来自全局兜底：真跑跑得起来，但结论依赖**机器全局状态**而非项目自足 ⇒ 降档
        # 可见（WARN 不是失败，也不假装「项目自足」）；本次有没有补链写在词尾。
        level = "WARN"
        summary = f"{summary} ｜ {runner_note}" + (f"（{runner_detail}）" if runner_detail else "")
    rows.add("E2E 真跑" + (f"[{page}]" if page else "（六页）"),
             level, summary,
             command=cmd, full_output=full_err_output, code=code,
             duration_ms=_elapsed_ms(started_gate))


def _git_state(root: Path) -> tuple[str, bool | None]:
    head, dirty = "unknown", None
    try:
        p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(root),
                           capture_output=True, text=True, timeout=5)
        if p.returncode == 0:
            head = p.stdout.strip()
        # `.atlas/` 是运行态 / 装配产物，不参与「仓库是否脏」的判定；否则首次运行
        # 写事件行后 git_dirty 会从 false 变 true（采纳项目通常整目录未跟踪 ⇒ 恒 true）。
        p = subprocess.run(["git", "status", "--porcelain", "--", ".", ":(exclude).atlas"],
                           cwd=str(root), capture_output=True, text=True, timeout=5)
        if p.returncode == 0:
            dirty = bool(p.stdout.strip())
    except Exception:
        pass
    return head, dirty


def _write_check_event(root: Path, rows: Row, *, fast: bool, page: str | None) -> None:
    """每轮追加一行运行事件（**观测面，不参与判定**；P2，2026-10-23）。

    字段只有门名 / 状态 / 耗时 / 仓库态，不含业务内容（零业务上下文）。
    RFC-20261127-03 E2：可选关联字段 run_id/unit/case_id/prediction_digest/rc +
    行级 skip_reason 由环境带入；旧行仍可读，缺字段不红。
    写失败不影响门禁结论——观测面坏了不能反过来把检查判红。
    """
    head, dirty = _git_state(root)

    def _event_row(r: dict) -> dict:
        out = {"name": r["name"], "status": r["status"], "duration_ms": r.get("duration_ms")}
        # 行级 rc 是 E2E 原始退出码，与顶层 rc（本轮检查结论）同名异义——事件行只留 skip_reason
        if r.get("skip_reason") is not None:
            out["skip_reason"] = r["skip_reason"]
        return out

    payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "git_head": head,
        "git_dirty": dirty,
        "ok": not rows.failed,
        "fast": fast,
        "page": page,
        "ablation_id": os.environ.get("ATLAS_ABLATION_ID") or None,
        "run_id": os.environ.get("ATLAS_EVAL_RUN_ID") or None,
        "unit": os.environ.get("ATLAS_UNIT") or None,
        "case_id": os.environ.get("ATLAS_EVAL_CASE_ID") or None,
        "prediction_digest": os.environ.get("ATLAS_PREDICTION_DIGEST") or None,
        "rc": 1 if rows.failed else 0,
        "rows": [_event_row(r) for r in rows.rows],
    }
    path = root / ".atlas" / "runs" / "check-events.jsonl"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            # ensure_ascii=True：事件里可能出现非 ASCII 的 page / ablation_id；
            # 不允许它因编码/序列化异常把检查判红。写失败只吞掉（观测面不是门）。
            f.write(json.dumps(payload, ensure_ascii=True) + "\n")
    except Exception:
        pass


_FACTORY_PROFILE_PLACEHOLDERS = frozenset({"<产品名>", "<app 标识>", "<相对项目根路径>"})


def _profile_has_factory_placeholders(profile_path: Path) -> bool:
    """只检查已解析标量字段是否仍为出厂占位符（绝不扫描 `#` 注释行）。"""
    if not profile_path.is_file():
        return False
    try:
        parse_profile = load_module("stack_profile").parse_profile
        prof = parse_profile(profile_path.read_text(encoding="utf-8"))
    except Exception:
        return False
    if str(prof.get("product") or "").strip() in _FACTORY_PROFILE_PLACEHOLDERS:
        return True
    for app in (prof.get("apps") or []):
        if isinstance(app, dict) and (
            str(app.get("name") or "").strip() in _FACTORY_PROFILE_PLACEHOLDERS
            or str(app.get("path") or "").strip() in _FACTORY_PROFILE_PLACEHOLDERS
        ):
            return True
    return False


def _onboarding_guidance(root: Path, rows: Row) -> dict[str, str]:
    """基于既有门行与实际开户产物给出纯只读阶段引导（不改门禁结论或退出码）。"""
    row_map = {r["name"]: r for r in rows.rows}
    if row_map.get("项目布局配置", {}).get("status") == "FAIL":
        return {
            "stage": "layout_error",
            "label": "布局配置异常",
            "next_step": "修复项目根 atlas.config.yaml 的布局声明后，复跑 atlas check --fast。",
        }
    try:
        lay = load_layout(root)
    except (LayoutError, OSError):
        return {
            "stage": "layout_error",
            "label": "布局配置异常",
            "next_step": "修复项目根 atlas.config.yaml 的布局声明后，复跑 atlas check --fast。",
        }

    # `_write_check_event` 已在渲染前创建 `.atlas/runs/`，故只认真实装配标志件
    has_assembled = (root / ".atlas" / "validators").is_dir() or (root / ".atlas" / "VERSION").is_file()
    is_source_repo = (root / "docs" / "governance" / "repo-surface.json").is_file() and (root / "install.py").is_file()

    has_prd = lay.prd_dir.is_dir() and ((lay.prd_dir / "prd.md").is_file() or any(lay.prd_dir.glob("*-prd.md")))
    has_structure = (root / ".atlas" / "spec" / "structure" / "_meta.json").is_file()
    has_e2e_index = lay.e2e_index.is_file()
    has_any_ring_asset = has_prd or has_structure or has_e2e_index

    sp_status = row_map.get("validate_stack_profile", {}).get("status", "")
    has_placeholders = _profile_has_factory_placeholders(lay.stack_profile)

    if not has_assembled and sp_status == "SKIP" and not has_any_ring_asset:
        if is_source_repo:
            return {
                "stage": "uninstalled",
                "label": "Atlas 源包开发态（未在当前仓装配 .atlas/）",
                "next_step": "源包全量验证请运行 pytest tests/；若要在业务仓试用，进入目标项目目录执行 atlas init。",
            }
        return {
            "stage": "uninstalled",
            "label": "未装配（当前目录尚未接入 Atlas）",
            "next_step": "在项目根目录运行 atlas init 完成装配，再按提示完成开户。",
        }

    if not has_any_ring_asset and (not lay.stack_profile.is_file() or has_placeholders or sp_status in ("FAIL", "SKIP")):
        if sp_status == "FAIL":
            return {
                "stage": "assembled_unonboarded",
                "label": "已装配 · 待开户（stack-profile 尚未完成核对）",
                "next_step": "当前 FAIL 属未替换出厂占位符的预期阻断；请在 Coding Agent 中运行 /atlas-apply adopt（存量）或 /atlas-apply all（新项目）完成开户后，复跑 atlas check --fast。",
            }
        if has_placeholders:
            return {
                "stage": "assembled_unonboarded",
                "label": "已装配 · 待开户（画像仍含出厂占位符）",
                "next_step": "请在 Coding Agent 中运行 /atlas-apply adopt（存量）或 /atlas-apply all（新项目）替换画像占位符并建账，随后复跑 atlas check --fast。",
            }
        return {
            "stage": "assembled_unonboarded",
            "label": "已装配 · 待开户（尚未建立技术栈画像）",
            "next_step": "请在 Coding Agent 中运行 /atlas-apply adopt（存量）或 /atlas-apply all（新项目）建立画像与基线，随后复跑 atlas check --fast。",
        }

    if not has_any_ring_asset and sp_status in ("ok", "WARN"):
        if rows.failed and row_map.get("validate_prd", {}).get("status") == "FAIL":
            return {
                "stage": "profile_ready_light",
                "label": "已建画像 · 待建首版 PRD（greenfield 模式）",
                "next_step": "请在 Coding Agent 中运行 /atlas-apply all 完成三环开户并生成首版 PRD，随后复跑 atlas check --fast。",
            }
        if not rows.failed:
            return {
                "stage": "profile_ready_light",
                "label": "已建画像 · 轻档起步（三环资产尚未建账）",
                "next_step": "可运行 /atlas-apply adopt 或 /atlas-apply all 补齐三环基线，或使用 atlas workflow plan --unit <ID> 启动首个需求。",
            }

    if rows.failed:
        return {
            "stage": "active",
            "label": f"治理运行态（{len(rows.failures)} 项门禁未通过）",
            "next_step": "按上方 Failures Breakdown 与诊断日志逐项修复，不要改宽断言或跳过门禁。",
        }
    return {
        "stage": "active",
        "label": "治理运行态（当前检查全部通过）",
        "next_step": "可正常推进研发；需求收口前记得刷新结构事实并跑完独立审查（atlas workflow verify / finish）。",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--page", default=None)
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    rows = Row()
    layout_ok = check_layout(root, rows)
    if layout_ok:
        check_validators(root, rows, sys.executable)
        if not args.fast:
            check_factory(root, rows, sys.executable)
        check_generated(root, rows, sys.executable)
        check_review_report(root, rows)
        check_serial_execution(root, rows)
        check_drift(root, rows)
        check_version(root, rows, full=not args.fast)
        check_write_claims(root, rows)
        if not args.fast:
            check_e2e(root, rows, args.page)

    # 消融残留读项目外状态，不依赖项目布局；布局缺失也要可见。
    check_ablation_residue(root, rows)
    # 仓库面治理是源仓自身的观测面，同样不依赖目标项目布局。
    check_repo_surface(root, rows)
    # 后置登记是文本面门：不依赖账本是否存在，也不依赖目标项目布局。
    check_deferred_registration(root, rows)

    _write_check_event(root, rows, fast=args.fast, page=args.page)

    error_log = root / ".atlas" / "runs" / "last-check-error.log"
    if rows.failed:
        error_log.parent.mkdir(parents=True, exist_ok=True)
        with error_log.open("w", encoding="utf-8") as f:
            now_str = time.strftime("%Y-%m-%d %H:%M:%S")
            f.write("=" * 80 + "\n")
            f.write(f"ATLAS CHECK FAILURE LOG - {now_str}\n")
            f.write(f"Target root: {root}\n")
            f.write(f"Failed count: {len(rows.failures)}\n")
            f.write("=" * 80 + "\n\n")
            for i, fail in enumerate(rows.failures, 1):
                f.write(f"[{i}/{len(rows.failures)}] Gate: {fail['name']}\n")
                if fail.get("command"):
                    f.write(f"Command: {fail['command']}\n")
                if fail.get("code") is not None:
                    f.write(f"Exit Code: {fail['code']}\n")
                if fail.get("detail"):
                    f.write(f"Summary: {fail['detail']}\n")
                f.write("--- Full Output ---\n")
                f.write(fail.get("output", "").strip() + "\n\n")
    else:
        if error_log.is_file():
            try:
                error_log.unlink()
            except OSError:
                pass

    guidance = _onboarding_guidance(root, rows)

    if args.json:
        payload = {
            "schema_version": SCHEMA_VERSION,
            "root": str(root),
            "ok": not rows.failed,
            "rows": rows.rows,
            "failures": rows.failures,
            "error_log": str(error_log.relative_to(root)) if rows.failed and error_log.is_file() else None,
            "guidance": guidance,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"atlas check @ {root}")
        for r in rows.rows:
            line = f"  {r['status']:<4} {r['name']:<26}"
            if r["detail"]:
                line += " " + r["detail"]
            print(line)
        if rows.failed:
            print("\n" + "=" * 60)
            print("❌ 门禁失败详情 (Failures Breakdown):")
            for fail in rows.failures:
                print(f"▶ [{fail['name']}] (Exit Code: {fail.get('code')})")
                if fail.get("command"):
                    print(f" • 命令: {fail['command']}")
                hint = fail.get("remediation_hint")
                hint_text = hint.get("text") if isinstance(hint, dict) else hint
                if hint_text:
                    print(f" • 诊断: {hint_text}")
                out_lines = [l for l in fail.get("output", "").splitlines() if l.strip()]
                key_lines = [l for l in out_lines if "[FAIL]" in l or "Error" in l or "error:" in l.lower()]
                lines_to_show = key_lines[:20] if key_lines else out_lines[-10:]
                for l in lines_to_show:
                    print(f" • {l}")
            print("=" * 60)
            rel = error_log.relative_to(root) if error_log.is_file() else error_log
            print(f"\nFAIL (详细错误堆栈已落盘至: {rel})")
        else:
            print("OK")
        print(f"当前阶段: {guidance['label']}")
        print(f"建议下一步: {guidance['next_step']}")
    return 1 if rows.failed else 0


if __name__ == "__main__":
    sys.exit(main())
