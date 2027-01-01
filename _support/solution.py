#!/usr/bin/env python3
"""atlas solution —— 多仓方案层（federated + pinned workspace）。

Phase 1 提供只读整合：清单 / 锁解析、成员 git 状态、ignore / gitlink / 非 git 守卫、
跨仓契约指纹、`status` / `check` / `lock` / `init` / `adopt`。

本次增量（Unreleased）把锁升级为可复现基线：
- 清单可记录 `members[].url`；URL 做 scheme 白名单并拒绝内嵌凭据；
- 锁记录成员 `url / branch / head(commit)`，作为 `check --strict` 的判据；
- `check --strict` 把锁缺失 / 锁未跟踪 / 版本或契约漂移 / dirty / 缺 URL 升为 FAIL；
- `diff` 只读对账：成员相对锁的提交 / diffstat 与工作区改动。

CI 按锁还原由流水线自行 clone + checkout 承担（见 `shared/solution.md` §5.1），本模块不提供自动还原命令。

**不做**：unified 资产搬迁、成员代码提交（solution_commit）、impact / closeout 多根对账。
这些属于 Phase 2/3；遇到 `mode: unified` 必须显式拒绝，不得静默降级。

契约正文见 `shared/solution.md`。

分节地图（2026-11-17 P4/X2，仅索引；分节以 `# ----` 为准，不写行号以免漂）：
  §0  模块头     SolutionError / _load_sibling / 清单·锁常量
  §1  manifest   manifest_path
  §2  reader     load_manifest / reader_version 三级回落 / semver / _assets_root / _valid_task_slug
  §3  git        _git* / _is_git / _head / member_state
  §4  契约锁     contract_states / 锁摘要工具
  §5  definition read_lock / write_lock / definition 链与产品事实 front matter
  §6  init/adopt init_solution / adopt_solution / 安装骨架
  §7  status     status / 锁成员与 acceptance_cutover 检查
  §8  B-0        ⓪ 层错误类型 / path_at / 历史前缀纯函数
  §9  D 批       check_solution / AC crosswalk / 契约检查
  §10 封条写侧   已迁出 `solution_seal_ops.py`（select_seal_path / freeze_seal / render_*，本文件只做注入装配）
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from typing import NamedTuple
from urllib.parse import urlsplit, urlunsplit

MANIFEST_NAME = "atlas.solution.yaml"
LOCK_NAME = "atlas.solution.lock.json"
CONFIG_NAME = "atlas.config.yaml"
SCHEMA_VERSION = 1
# B 批起 v2 清单的首锁升 2（带 definition / acceptance_cutover）；v1 清单的锁仍是 1。
LOCK_SCHEMA_VERSION = 2
# 产品事实 front matter 的结构档位：`PRD_SCHEMA_VERSION` 是唯一受支持档位。声明低于它
# （含未写，按 1）⇒ `prd_schema_too_low` FAIL，高于它 ⇒ `prd_schema_unsupported` FAIL；
# 判据只读 front matter 的声明本身。
PRD_SCHEMA_VERSION = 2
EVIDENCE_COLUMNS = ("证据状态", "证据指针")
# B 批的验收切点与 v2 最低工具版本：`init` 与 `migrate` 共用。
# CLI 覆盖走 `--cutover`（见 `resolve_cutover`），不要手改清单后再 lock：两边值不等
# 会被 `acceptance_cutover_mismatch` 判红。
ACCEPTANCE_CUTOVER_DEFAULT = "2027-03-31"
# `--cutover` 往后推的上限：默认值 + 90 天（按日期算，不写死日期；等于上限算通过）。
ACCEPTANCE_CUTOVER_MAX_DAYS = 90
# D 批首版日期（UTC）；C 批写 `None` = 追溯窗口未开始 ⇒ `seal_upstream_unbound`
# 只进 `warnings[]`。D 批发版时改为首版 tag 的 UTC 日期（§2.5 常量发版门）。
SEAL_UPSTREAM_BIND_FROM: str | None = "2026-11-13"
MIN_ATLAS_FOR_V2 = "0.4.0"
MODES = ("federated", "unified")
ASSET_OWNERS = ("member", "solution")


class SolutionError(ValueError):
    """输入 / 清单错误（CLI exit 2）。"""


def _load_sibling(name: str, key: str):
    if key in sys.modules:
        return sys.modules[key]
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(key, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


_SP = _load_sibling("stack_profile", "_atlas_solution_stack_profile")
strip_inline_comment = _SP.strip_inline_comment
yaml_scalar = _SP.yaml_scalar

# 用例 ID 文法单源（`rings/e2e/reference.md` §5.3）。
# 取用者必须登记进 `_support/case_id.py::CONSUMERS`（`tests/test_tools.py` 普查钉）。
case_id = _load_sibling("case_id", "_atlas_solution_case_id")
# 资产根校验单源（v19/v20）：检查器不得再写第二套字符集。
_LAYOUT = _load_sibling("layout", "_atlas_solution_layout")
# 封条单源（C 批）：路径宇宙 / 续签链 / 状态机 / 写侧。
_SEAL = _load_sibling("solution_seal", "_atlas_solution_seal")
# semver 比较单源（2026-11-17 P1）：与 `scripts/atlas_solution.py` 共用一份实现，
# 不可解析 ⇒ False（fail-closed）。见 `_support/semver.py` 顶部说明。
_SEMVER = _load_sibling("semver", "_atlas_semver")

# AC ID 文法单源（`AC-V2-DP-01`：前缀可含连字符段，序号 2–3 位；`AC-SYNC-006` 等
# 3 位旧号继续可用，4 位及以上仍非法）。`validate_manifest` 的 `requirements[].acs`
# 与 D 批 crosswalk 解析共用本常量——同一文件内不得再写第二份正则副本；跨模块
# （`ac_crosswalk` / `validate_facts` / `solution_e2e`）须同文法，改动一并同步。
_AC_TOKEN_RE = re.compile(r"^AC-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{2,3}$")


# ---------------------------------------------------------------- manifest

def manifest_path(root: Path) -> Path:
    return Path(root) / MANIFEST_NAME


# ------------------------------------------------------- reader_version（§5.2.1）

# 工具包根：开发树里 `_support/` 在包根下；安装副本里是 `<target>/.atlas/`。
# **只用来定位工具自身的版本来源，绝不读被检查仓 `<root>/package.json`**（v11/重要 3）。
_TOOL_PACKAGE_ROOT = Path(__file__).resolve().parents[1]

def parse_semver(raw: str) -> tuple[int, int, int, str] | None:
    """(major, minor, patch, prerelease)；不可解析 ⇒ None（含装配摘要形态）。

    实现单源在 `_support/semver.py`；这里只保留 4 元组形态的历史调用面。
    """
    parsed = _SEMVER.parse(raw)
    if parsed is None:
        return None
    (major, minor, patch), pre = parsed
    return major, minor, patch, ".".join(pre)


def semver_lt(raw: str, bound: tuple[int, int, int]) -> bool:
    """`raw < bound`（同版本时预发布视为更小）；`raw` 不可解析 ⇒ False（fail-closed）。"""
    return _SEMVER.lt(raw, "%d.%d.%d" % tuple(bound[:3]))


def resolve_reader_version(root: Path) -> tuple[str, list[dict]]:
    """三级回落取**工具自身**版本（RFC §5.2.1 / §5.3），返回 `(version, downgrades)`。

    ① `<root>/.atlas/VERSION`：装配副本 semver；旧副本是摘要形态 ⇒ 降级继续；
    ② `<root>/.atlas/package.json`：安装副本随包写入的 `version`；
    ③ `<工具包根>/package.json`：开发树 / 源码包。
    **不读被检查仓 `<root>/package.json`**。三级全缺 ⇒ `version == ""`（unknown）。
    中间级存在但不可解析 ⇒ 记一条 `downgrades[]` 且继续回落，不提前判 unknown。
    """
    root = Path(root)
    atlas = root / ".atlas"
    candidates: list[tuple[str, Path, str]] = [
        ("VERSION", atlas / "VERSION", "text"),
        ("package.json", atlas / "package.json", "json"),
        ("工具包 package.json", _TOOL_PACKAGE_ROOT / "package.json", "json"),
    ]
    downgrades: list[dict] = []
    seen: set[Path] = set()
    for label, path, kind in candidates:
        if path in seen:
            continue
        seen.add(path)
        if not path.is_file():
            continue
        try:
            if kind == "text":
                raw = path.read_text(encoding="utf-8").strip()
            else:
                raw = str(json.loads(path.read_text(encoding="utf-8"))["version"])
        except (OSError, ValueError, KeyError, TypeError):
            downgrades.append({
                "code": "reader_version", "scope": "reader_version",
                "path": str(path),
                "detail": f"{label} 不可解析，已回落下一级",
            })
            continue
        if parse_semver(raw) is None:
            downgrades.append({
                "code": "reader_version", "scope": "reader_version",
                "path": str(path),
                "detail": f"{label} 不是 semver（{raw or '空'}），已回落下一级",
            })
            continue
        return raw.strip(), downgrades
    return "", downgrades


def reader_version(root: Path) -> str:
    """`resolve_reader_version` 的薄封装：`""` 表示 `reader_version_unknown`。"""
    return resolve_reader_version(root)[0]


def reader_version_unknown_hint(root: Path) -> str:
    """固定提示（RFC §5.3）：三个候选路径 + 修复方式。"""
    atlas = Path(root) / ".atlas"
    return (
        "reader_version_unknown: 缺少 .atlas/VERSION、.atlas/package.json 与 "
        "工具包 package.json 的 version\n"
        f"  候选：{atlas / 'VERSION'} / {atlas / 'package.json'} / "
        f"{_TOOL_PACKAGE_ROOT / 'package.json'}")


def lock_path(root: Path) -> Path:
    return Path(root) / LOCK_NAME


_NAME_BAD = re.compile(r"[\x00-\x1f:#\"'\\\\]")
_PATH_BAD = re.compile(r"[\x00-\x1f#\"'\\\\]")


def _validate_name(raw: str, field: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise SolutionError(f"{field} 不能为空")
    if raw != raw.strip() or _NAME_BAD.search(raw):
        raise SolutionError(f"{field} 含非法字符（控制字符 / : / # / 引号 / 反斜杠）: {raw!r}")
    return raw


def _safe_rel(raw: str, field: str) -> str:
    if not raw or not isinstance(raw, str):
        raise SolutionError(f"{field} 不能为空")
    if _PATH_BAD.search(raw):
        raise SolutionError(f"{field} 含非法字符（控制字符 / # / 引号 / 反斜杠）: {raw!r}")
    p = PurePosixPath(raw.strip())
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise SolutionError(f"{field} 必须是 solution 内相对路径（拒绝绝对路径与 ..）: {raw!r}")
    if p.parts[0] in (".atlas", ".git"):
        raise SolutionError(f"{field} 不能指向 Atlas 内部目录: {raw!r}")
    return p.as_posix()


def _scalar(raw: str):
    v = yaml_scalar(raw)
    return v


# 基础路径助手（2026-11-17 P4/X1）：被 §2 自身与后续各节共用。放在 §2 顶部，
# 使 §2 不再反向调用 §6/§9；后续节的调用属于向下依赖，不再是分层倒置。
_REQ_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_TASK_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,57}$")


def _valid_req_id(rid: str) -> bool:
    """父级需求 ID：需求 slug 语法（RFC-20261222-02）。"""
    return isinstance(rid, str) and _REQ_ID_RE.fullmatch(rid) is not None


def _valid_task_slug(slug: str) -> bool:
    """成员任务 slug：同需求 slug 语法但最长 58（MM-DD- + 58 = 64 ≤ UNIT_RE）。"""
    if not isinstance(slug, str):
        return False
    if _TASK_SLUG_RE.fullmatch(slug) is None:
        return False
    if re.match(r"^\d{2}-\d{2}-", slug):
        return False
    return True


def _assets_root(root: Path) -> str:
    """资产根：读 `atlas.config.yaml` 的 `assets_root:`，缺省 `product`。"""
    config = root / CONFIG_NAME
    if config.is_file():
        for line in config.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("assets_root:"):
                v = _scalar(s.split(":", 1)[1])
                if isinstance(v, str) and v:
                    return v
    return "product"


_URL_SCHEMES = ("http", "https", "ssh", "git", "file")
_CREDENTIAL_QUERY = re.compile(
    r"(?:^|[?&])(?:access_token|private_token|token|auth|key|sig|signature|"
    r"x-amz-signature|x-amz-credential|x-amz-security-token)=", re.I)
_SCP_LIKE = re.compile(r"^[A-Za-z0-9._-]+@[A-Za-z0-9._-]+:[^/].*$")


def _redact_url(raw: str) -> str:
    """错误信息里的脱敏展示：只遮蔽 userinfo 与 token 查询参数。"""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return "<redacted>"
    netloc = parts.netloc
    if "@" in netloc:
        user = netloc.rsplit("@", 1)[0]
        masked = "***" if ":" not in user else f"{user.split(':', 1)[0]}:***"
        netloc = f"{masked}@{netloc.rsplit('@', 1)[1]}"
    query = re.sub(
        r"(?i)((?:access_token|private_token|token|auth|key|sig|signature|"
        r"x-amz-signature|x-amz-credential|x-amz-security-token)=)[^&]*",
        r"\1***", parts.query)
    return urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment))


def _validate_url(raw, field: str) -> str | None:
    """成员仓远端地址：scheme 白名单 + 拒绝内嵌凭据 / 参数注入。

    允许 http/https/ssh/git/file、SCP 形式 `user@host:path`、本地绝对或 ./ 路径；
    拒绝 `ext::`（git 可执行命令）、前导 `-`、控制字符 / 空白。
    http(s) 的 userinfo 与常见 token 查询参数一律拒绝，避免凭据落进清单与锁。
    """
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    if s.startswith("-") or re.search(r"[\x00-\x1f\s]", s):
        raise SolutionError(f"{field} 含非法字符（控制字符 / 空白 / 前导 -）: {raw!r}")
    parts = urlsplit(s)
    scheme = parts.scheme.lower()
    if scheme:
        if scheme not in _URL_SCHEMES:
            raise SolutionError(
                f"{field} 的 scheme 不在白名单（{'/'.join(_URL_SCHEMES)}）: {raw!r}")
        if scheme in ("http", "https", "file") and (parts.username or parts.password):
            raise SolutionError(
                f"{field} 含内嵌凭据（userinfo），禁止写入清单/锁；"
                f"请改用 SSH 或凭据管理器: {_redact_url(s)!r}")
        if parts.password:
            raise SolutionError(
                f"{field} 含密码，禁止写入清单/锁；请改用 SSH 或凭据管理器: "
                f"{_redact_url(s)!r}")
        if _CREDENTIAL_QUERY.search(parts.query):
            raise SolutionError(
                f"{field} 查询参数含 token/签名，禁止写入清单/锁: {_redact_url(s)!r}")
        return s
    if _SCP_LIKE.match(s):
        # SCP 形式只允许 user@host:path；出现 user:pass@ 视为密码。
        userinfo = s.split("@", 1)[0]
        if ":" in userinfo:
            raise SolutionError(
                f"{field} 含内嵌密码，禁止写入清单/锁: {_redact_url(s)!r}")
        return s
    if s.startswith("/") or s.startswith("./") or s.startswith("../"):
        return s
    raise SolutionError(
        f"{field} 不是受支持的仓库地址（需要 scheme 白名单、SCP 形式或本地路径）: {raw!r}")


def parse_manifest_text(text: str) -> dict:
    """解析 `atlas.solution.yaml` 的受限 YAML 子集。

    支持：顶层标量；`definition:` 一层嵌套（`domain` / `path`，`definition: null`
    归一为 None）；`members:` / `contracts:` / `requirements:` 的 `- key: value`
    列表（`requirements` 逐行解析 `id / acs / member / task_slug / assignee / scope /
    case_ids / cross_repo_e2e`）。不支持嵌套列表 / 多行标量。未知顶层键与未知
    `definition` 子键均报错，不静默丢弃。
    """
    data: dict = {"members": [], "contracts": [], "requirements": [],
                  "requirements_present": False, "unknown": [],
                  "definition": None, "acceptance_cutover": None,
                  "acceptance_cutover_review": None, "min_atlas": None}
    section = None
    cur: dict | None = None
    for raw in text.splitlines():
        line = strip_inline_comment(raw.rstrip())
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        if indent == 0 and not s.startswith("- "):
            if s.endswith(":"):
                section = s[:-1].strip()
                cur = None
                if section == "definition":
                    data["definition"] = {}
                elif section == "requirements":
                    data["requirements_present"] = True
                elif section not in ("members", "contracts", "requirements"):
                    raise SolutionError(
                        f"manifest_field_unknown: 清单未知顶层键: {section}")
                continue
            if ":" not in s:
                raise SolutionError(f"无法解析清单行: {raw!r}")
            key, val = s.split(":", 1)
            key, val = key.strip(), _scalar(val)
            if key in ("version", "solution", "mode", "acceptance_cutover",
                       "acceptance_cutover_review", "min_atlas"):
                data[key] = val
            elif key == "definition":
                if val is not None:
                    raise SolutionError(
                        "definition 必须是映射（definition:<换行>  domain/path）或 null")
                data["definition"] = None
            elif key == "members":
                if val not in (None, "[]"):
                    raise SolutionError("members 必须是列表（空值写 members: []）")
                data["members"] = []
            elif key == "contracts":
                if val not in (None, "[]"):
                    raise SolutionError("contracts 必须是列表（空值写 contracts: []）")
                data["contracts"] = []
            elif key == "requirements":
                data["requirements_present"] = True
                if val not in (None, "[]"):
                    raise SolutionError("requirements 必须是列表（空值写 requirements: []）")
            else:
                raise SolutionError(f"manifest_field_unknown: 清单未知顶层键: {key}")
            section = None
            cur = None
            continue
        if section == "definition":
            if ":" not in s:
                raise SolutionError(f"无法解析 definition 行: {raw!r}")
            key, val = s.split(":", 1)
            key = key.strip()
            if key not in ("domain", "path"):
                raise SolutionError(
                    f"definition_field_unknown: definition 未知子键: {key}")
            data["definition"][key] = _scalar(val)
            continue
        if section in ("members", "contracts", "requirements"):
            if s.startswith("- "):
                cur = {}
                data[section].append(cur)
                s = s[2:].strip()
                if not s:
                    continue
            if cur is None or ":" not in s:
                raise SolutionError(f"无法解析 {section} 列表行: {raw!r}")
            key, val = s.split(":", 1)
            key = key.strip()
            known = {
                "members": ("name", "path", "url", "assets", "kind", "stack_profile"),
                "contracts": ("id", "producer", "producer_path", "consumer", "consumer_path"),
                "requirements": ("id", "acs", "member", "task_slug", "assignee", "scope",
                                 "requirement_root", "case_ids", "cross_repo_e2e"),
            }[section]
            if key not in known:
                cur.setdefault("unknown", []).append(key)
                continue
            cur[key] = _scalar(val)
            if section == "requirements" and key in ("requirement_root", "scope"):
                cur[key + "_present"] = True
            continue
        # requirements：Phase 1 只登记存在性，不解析。
        if section == "requirements":
            data["requirements_present"] = True
            continue
        raise SolutionError(f"无法解析清单行: {raw!r}")
    return data


def load_manifest(root: Path) -> dict:
    path = manifest_path(root)
    if not path.is_file():
        raise SolutionError(f"未找到 {MANIFEST_NAME}: {path}")
    try:
        data = parse_manifest_text(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SolutionError(f"清单不可读: {exc}") from exc
    return validate_manifest(data, Path(root))


def resolve_cutover(cutover: str | None = None,
                    anchor_review: str | None = None) -> str:
    """`--cutover` 的唯一实现（v19/v20）：`init` 与 `migrate --to 2` 共用。

    - 不给 ⇒ 包级默认 `ACCEPTANCE_CUTOVER_DEFAULT`；
    - 晚于默认 ⇒ 必须同时给 `--anchor-review`，且不得晚于「默认 + 90 天」
      （上限用 `default + timedelta(days=90)` 算，不写死日期；等于上限算通过）；
    - 早于默认 ⇒ 允许（收紧切点只会缩短豁免，不会延长）。
    """
    value = (cutover or "").strip() or ACCEPTANCE_CUTOVER_DEFAULT
    try:
        target = datetime.strptime(value, "%Y-%m-%d").date()
        base = datetime.strptime(ACCEPTANCE_CUTOVER_DEFAULT, "%Y-%m-%d").date()
    except ValueError as exc:
        raise SolutionError(f"acceptance_cutover 必须是 YYYY-MM-DD: {value!r}") from exc
    if target <= base:
        return value
    if not (anchor_review or "").strip():
        raise SolutionError(
            f"--cutover {value} 晚于默认 {ACCEPTANCE_CUTOVER_DEFAULT}；"
            "往后推切点必须同时给 --anchor-review <REVIEW-ID>")
    ceiling = base + timedelta(days=ACCEPTANCE_CUTOVER_MAX_DAYS)
    if target > ceiling:
        raise SolutionError(
            f"--cutover {value} 超过上限 {ceiling.isoformat()}"
            f"（默认 {ACCEPTANCE_CUTOVER_DEFAULT} + {ACCEPTANCE_CUTOVER_MAX_DAYS} 天）")
    return value


# 切点评审号的唯一形态（RFC §5.1 `acceptance_cutover_review` / §3.2 第 10 步 reanchor.review）。
REVIEW_ID_RE = re.compile(r"^REVIEW-\d{8}-\d{2}$")


def validate_anchor_review(value: str | None) -> str | None:
    """写侧（`init` / `migrate` 的 `--anchor-review`）：形态必须是 `REVIEW-\\d{8}-\\d{2}`。

    空值 ⇒ None；不符 ⇒ `SolutionError`（exit 2、调用方保证不落盘）。
    读侧的坏值是另一条路：`check` 报 `acceptance_cutover_review_malformed` FAIL（exit 1），
    不在这里抛——一份坏值不该让整份报告消失。
    """
    s = (value or "").strip()
    if not s:
        return None
    if not REVIEW_ID_RE.fullmatch(s):
        raise SolutionError(
            f"--anchor-review 必须是 REVIEW-YYYYMMDD-NN（正则 REVIEW-\\d{{8}}-\\d{{2}}）: "
            f"{value!r}")
    return s


def _cutover_note(value: str, cutover: str | None) -> str:
    """给 CLI 打印一行来源说明（默认值要显式提示可用 `--cutover` 覆盖）。"""
    if (cutover or "").strip():
        return f"acceptance_cutover={value}"
    return f"acceptance_cutover={value}（可用 --cutover 覆盖）"


# v2 清单的引入线：0.3.0 的**任何预发布**都在线内（`0.3.0-beta.N` / `rc.N` 都读得懂 v2）。
# 不能用正式版号 `0.3.0` 当界——按 semver，`0.3.0-beta.2 < 0.3.0`，会把整条 0.3.x
# 预发布线误判成"旧读者"并拒掉 v2 清单（2026-11-17 跨网传输复验实测）。
_V2_MANIFEST_FLOOR = "0.3.0-0"


def _manifest_version(raw, root: Path | None = None) -> int:
    """清单 schema 版本门（RFC §5.2 / §5.3）。

    判定依据是**读者版本**（工具自身，见 `reader_version`）：
    - 不可判（`""`）：不设门，`{1,2}` 都收——判不出自身版本时不得误拒；
    - `< 0.3.0-0`（即 0.2.x 及更早）：只收 `1`（v2 清单是 0.3.0 引入的，旧读者读不懂 `definition`）；
    - `0.3.0` 线（含 beta / rc 预发布）：`{1,2}`（迁移窗口）；
    - `>= 0.4.0`：只收 `2`，v1 给迁移口令而不是裸拒（0.4.0 不再注册 `migrate`）。
    """
    value = str(raw or "").strip()
    reader = reader_version(Path(root)) if root is not None else ""
    allowed = {"1", "2"}
    if reader and _SEMVER.lt(reader, _V2_MANIFEST_FLOOR):
        allowed = {"1"}
    elif reader and not semver_lt(reader, (0, 4, 0)):
        allowed = {"2"}
    if value not in allowed:
        if value not in ("1", "2"):
            raise SolutionError(
                "manifest_schema_unsupported: 清单 version 必须为 1 或 2"
                f"（当前: {value or '缺失'}）")
        if reader and not semver_lt(reader, (0, 4, 0)):
            raise SolutionError(
                f"manifest_schema_unsupported: 读者 {reader}（≥0.4.0）只接受清单 v2"
                f"（当前 v{value}）；先用 0.3.x 跑 `atlas solution migrate --to 2` "
                "再 `lock --update`（0.4.0 不注册 migrate）")
        raise SolutionError(
            f"manifest_schema_unsupported: 读者 {reader}（<0.3.0）只接受清单 v1"
            f"（当前 v{value}）；请升级 Atlas 后再读 v2 清单")
    return int(value)


def _definition_path(assets: str, raw) -> str:
    """`definition.path` 校验：任意 `<assets_root>/facts/<名>-facts.md`（旧仓 `prd/<名>-prd.md`）。

    路径先走 `_safe_rel`（禁绝对 / `..` / 保留首段），再限目录与后缀；
    不要求文件名是 `solution-facts.md`——域名级产品事实可以叫 `auth-facts.md` 等。
    """
    prefix = f"{assets}/facts/"
    legacy_prefix = f"{assets}/prd/"
    rel = _safe_rel(str(raw or "").strip(), "definition.path")
    rest = rel[len(prefix):] if rel.startswith(prefix) else ""
    legacy = rel[len(legacy_prefix):] if rel.startswith(legacy_prefix) else ""
    ok = (bool(rest) and "/" not in rest and rest.endswith("-facts.md")
          and rest != "-facts.md") or (
          bool(legacy) and "/" not in legacy and legacy.endswith("-prd.md")
          and legacy != "-prd.md")
    if not ok:
        raise SolutionError(
            f"definition_path_unsupported: definition.path 必须是 "
            f"{prefix}<名>-facts.md（旧仓 {legacy_prefix}<名>-prd.md；当前: {rel}）")
    return rel


def _manifest_definition(raw, assets: str) -> dict | None:
    """`definition` 归一：null ⇒ None；否则只收 domain / path。"""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise SolutionError("definition 必须是映射或 null")
    domain = str(raw.get("domain") or "").strip()
    path = str(raw.get("path") or "").strip()
    if not domain or not path:
        raise SolutionError("definition.domain / definition.path 都不能为空")
    return {"domain": domain, "path": _definition_path(assets, path)}


def validate_manifest(data: dict, root: Path, phase1: bool = True, *,
                      init_assets_root: str | None = None) -> dict:
    version = _manifest_version(data.get("version"), root)
    name = _validate_name(data.get("solution"), "solution 名称")
    mode = str(data.get("mode", "")).strip()
    if mode not in MODES:
        raise SolutionError(f"mode 必须是 {'/'.join(MODES)}")
    if phase1 and mode == "unified":
        raise SolutionError("unified 模式尚未交付（Phase 2）；Phase 1 只支持 federated")

    members: list[dict] = []
    seen_names: set[str] = set()
    seen_paths: set[str] = set()
    for item in data.get("members") or []:
        if not isinstance(item, dict):
            raise SolutionError("members 项必须是映射")
        mname = _validate_name(item.get("name"), "members[].name")
        mpath = _safe_rel(str(item.get("path") or ""), "members[].path")
        assets = str(item.get("assets") or "").strip()
        if mname in seen_names:
            raise SolutionError(f"members 名称重复: {mname}")
        if mpath in seen_paths:
            raise SolutionError(f"members 路径重复: {mpath}")
        if assets not in ASSET_OWNERS:
            raise SolutionError(f"members[].assets 必须是 {'/'.join(ASSET_OWNERS)}")
        if phase1 and assets != "member":
            raise SolutionError("Phase 1 只支持 members[].assets: member")
        seen_names.add(mname)
        seen_paths.add(mpath)
        members.append({
            "name": mname,
            "path": mpath,
            "url": _validate_url(item.get("url"), f"members[{mname}].url"),
            "assets": assets,
            "kind": str(item.get("kind") or "fullstack").strip() or "fullstack",
            "stack_profile": str(item.get("stack_profile") or "").strip(),
            "unknown": list(item.get("unknown") or []),
        })
    if not members:
        raise SolutionError("members 至少需要一个成员仓（Phase 1 不接受空方案）")

    contracts: list[dict] = []
    seen_ids: set[str] = set()
    for item in data.get("contracts") or []:
        if not isinstance(item, dict):
            raise SolutionError("contracts 项必须是映射")
        cid = _validate_name(item.get("id"), "contracts[].id")
        if cid in seen_ids:
            raise SolutionError(f"contracts[].id 重复: {cid!r}")
        producer = str(item.get("producer") or "").strip()
        consumer = str(item.get("consumer") or "").strip()
        if producer not in seen_names or consumer not in seen_names:
            raise SolutionError(f"contract {cid} 的 producer/consumer 必须是 members 名称")
        contracts.append({
            "id": cid,
            "producer": producer,
            "producer_path": _safe_rel(str(item.get("producer_path") or ""),
                                       f"contract {cid}.producer_path"),
            "consumer": consumer,
            "consumer_path": _safe_rel(str(item.get("consumer_path") or ""),
                                       f"contract {cid}.consumer_path"),
        })
        seen_ids.add(cid)

    requirements: list[dict] = []
    seen_req_keys: set[tuple[str, str]] = set()
    for item in data.get("requirements") or []:
        if not isinstance(item, dict):
            raise SolutionError("requirements 项必须是映射")
        rid = _validate_name(item.get("id"), "requirements[].id")
        member = str(item.get("member") or "").strip()
        if member not in seen_names:
            raise SolutionError(f"requirement {rid} 的 member 必须是 members 名称")
        acs_raw = item.get("acs")
        if isinstance(acs_raw, list):
            acs = [str(a).strip() for a in acs_raw if str(a).strip()]
        else:
            acs = [a.strip() for a in re.split(r"[、,，]", str(acs_raw or "")) if a.strip()]
        if not acs:
            raise SolutionError(f"requirement {rid} 缺少 acs")
        for ac in acs:
            if not _AC_TOKEN_RE.match(ac):
                raise SolutionError(f"requirement {rid} 的 AC ID 非法: {ac!r}")
        slug = str(item.get("task_slug") or "").strip()
        scope = str(item.get("scope") or "").strip()
        requirement_root = str(item.get("requirement_root") or "").strip() or None
        assignee = str(item.get("assignee") or "").strip()
        if assignee:
            _validate_name(assignee, "requirements[].assignee")
        # 选择器（一期）：`case_ids` 是**需求级**属标量，逗号/顿号分隔；`cross_repo_e2e`
        # 唯一合法值 `none`。文法 / 去重在这里；「多成员必须 case_ids / 单成员二选一」
        # 是跨行语义，归 `solution check`（不在此抛 SolutionError，避免清单加载提前打断）。
        case_ids_present = "case_ids" in item
        raw_case_ids = item.get("case_ids")
        if isinstance(raw_case_ids, list):
            case_ids = [str(c).strip() for c in raw_case_ids if str(c).strip()]
        else:
            case_ids = [c.strip() for c in re.split(r"[、,，]", str(raw_case_ids or ""))
                        if c.strip()]
        seen_case_ids: set[str] = set()
        for cid in case_ids:
            if not re.fullmatch(case_id.GRAMMAR, cid):
                raise SolutionError(f"requirement {rid} 的 case_id 文法非法: {cid!r}")
            if cid in seen_case_ids:
                raise SolutionError(f"requirement {rid} 的 case_ids 重复: {cid!r}")
            seen_case_ids.add(cid)
        cross_present = "cross_repo_e2e" in item
        cross_repo_e2e = str(item.get("cross_repo_e2e") or "").strip() or None
        if cross_repo_e2e is not None and cross_repo_e2e != "none":
            raise SolutionError(
                f"requirement {rid} 的 cross_repo_e2e 只能是 none: {cross_repo_e2e!r}")
        key = (rid, member)
        if key in seen_req_keys:
            raise SolutionError(f"requirements 重复（id+member）: {rid} / {member}")
        seen_req_keys.add(key)
        requirements.append({
            "id": rid,
            "acs": acs,
            "member": member,
            "task_slug": slug,
            "assignee": assignee or None,
            "scope": scope,
            "scope_present": bool(item.get("scope_present") or "scope" in item),
            "requirement_root": requirement_root,
            "requirement_root_present": bool(
                item.get("requirement_root_present") or "requirement_root" in item),
            "case_ids": case_ids,
            "case_ids_present": case_ids_present,
            "cross_repo_e2e": cross_repo_e2e,
            "cross_repo_e2e_present": cross_present,
            "unknown": list(item.get("unknown") or []),
        })

    # 选择器互斥（清单内语义）：同一 `requirement.id` 最多一行携带 `case_ids`、
    # 最多一行携带 `cross_repo_e2e`，且两者不得同时出现。
    by_req: dict[str, list[dict]] = {}
    for req in requirements:
        by_req.setdefault(req["id"], []).append(req)
    for rid, rows in by_req.items():
        case_rows = [r for r in rows if r["case_ids_present"]]
        none_rows = [r for r in rows if r["cross_repo_e2e_present"]]
        if len(case_rows) > 1:
            raise SolutionError(
                f"requirement {rid} 有多行携带 case_ids（选择器歧义）；"
                "同一需求只在其中一行写 case_ids（其余行留空即可，选择器对整条需求生效）")
        if len(none_rows) > 1:
            raise SolutionError(f"requirement {rid} 有多行携带 cross_repo_e2e")
        if case_rows and none_rows:
            raise SolutionError(f"requirement {rid} 同时出现 case_ids 与 cross_repo_e2e")

    cutover = (str(data.get("acceptance_cutover")).strip()
               if data.get("acceptance_cutover") else None)
    # `acceptance_cutover_review`：切点评审号（与 `--anchor-review` 同取值口径）。
    # 只做「非空字符串 / 不留空白」形态校验；`REVIEW-\d{8}-\d{2}` 与台账查询归判据侧。
    cutover_review = (str(data.get("acceptance_cutover_review")).strip()
                      if data.get("acceptance_cutover_review") else None)
    if version == 2:
        # v18：v2 清单**必填** `acceptance_cutover`（`init` 与 `migrate --to 2` 都写）。
        if not cutover:
            raise SolutionError(
                "acceptance_cutover_missing: 清单 v2 必须声明 acceptance_cutover"
                "（YYYY-MM-DD）；用 0.3.x 跑 migrate --to 2 或手补后重跑 lock --update")
        try:
            datetime.strptime(cutover, "%Y-%m-%d")
        except ValueError as exc:
            raise SolutionError(
                f"acceptance_cutover 必须是 YYYY-MM-DD: {cutover!r}") from exc
    return {
        "version": version,
        "definition": _manifest_definition(data.get("definition"), init_assets_root or _assets_root(root)),
        "acceptance_cutover": cutover,
        "acceptance_cutover_review": cutover_review,
        "min_atlas": (str(data.get("min_atlas")).strip()
                      if data.get("min_atlas") else None),
        "solution": name.strip(),
        "mode": mode,
        "members": members,
        "contracts": contracts,
        "requirements": requirements,
        "requirements_present": bool(requirements) or bool(data.get("requirements_present")),
        "unknown": list(data.get("unknown") or []),
    }


# ---------------------------------------------------------------- git

def _git(cwd: Path, *args: str, timeout: int = 15) -> tuple[int, str, str]:
    try:
        p = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                           text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)
    return p.returncode, p.stdout, p.stderr


def _git_lines(cwd: Path, *args: str, timeout: int = 15) -> list[str] | None:
    rc, out, _ = _git(cwd, *args, timeout=timeout)
    return out.splitlines() if rc == 0 else None


def _git_bytes(cwd: Path, *args: str, timeout: int = 15) -> bytes | None:
    """取原始字节（blob 摘要不能被文本解码改写换行）。"""
    try:
        p = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                           timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def _is_git(path: Path) -> bool:
    """成员必须是**自己的仓根**；仅位于 solution 根工作树内不算。"""
    if not path.is_dir():
        return False
    rc, out, _ = _git(path, "rev-parse", "--show-toplevel")
    if rc != 0 or not out.strip():
        return False
    try:
        return Path(out.strip()).resolve() == path.resolve()
    except OSError:
        return False


def _head(path: Path) -> str | None:
    rc, out, _ = _git(path, "rev-parse", "HEAD")
    return out.strip() if rc == 0 and out.strip() else None


def _member_url(path: Path) -> str | None:
    if not _is_git(path):
        return None
    rc, out, _ = _git(path, "remote", "get-url", "origin")
    return out.strip() if rc == 0 and out.strip() else None


def _branch(path: Path) -> str | None:
    rc, out, _ = _git(path, "rev-parse", "--abbrev-ref", "HEAD")
    return out.strip() if rc == 0 and out.strip() else None


def _status_lines(path: Path) -> list[str] | None:
    rc, out, _ = _git(path, "status", "--porcelain", "--untracked-files=all")
    if rc != 0:
        return None
    return [ln for ln in out.splitlines() if ln.strip()]


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _baseline_digest(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) else None


def _atlas_baseline(member: Path) -> tuple[str | None, str | None]:
    """从同一份成员元数据读取提交号与可选的暂存摘要，兼容旧字符串基线。"""
    meta = _read_json(member / ".atlas" / "spec" / "structure" / "_meta.json")
    baseline = meta.get("baseline") if isinstance(meta, dict) else None
    if isinstance(baseline, dict):
        return baseline.get("commit") or None, _baseline_digest(baseline.get("index_digest"))
    return (baseline if isinstance(baseline, str) else None), None


def _member_assets_root(member: Path) -> str:
    """成员仓自己的资产根（单源 = `_support.layout.load_layout`）。

    `atlas.config.yaml` 缺失 ⇒ load_layout 返回默认 `product`；坏 config / 逃逸 /
    非目录 ⇒ LayoutError ⇒ SolutionError 指引 `atlas init`。
    """
    member = Path(member)
    if not (member / CONFIG_NAME).is_file():
        return "product"
    try:
        lay = _LAYOUT.load_layout(member)
    except _LAYOUT.LayoutError as exc:
        raise SolutionError(
            f"成员 {member.name or member} 的 {CONFIG_NAME} 布局非法：{exc}；"
            "先在成员仓运行 atlas init 修复布局配置") from exc
    try:
        return lay.assets_root.resolve().relative_to(member.resolve()).as_posix()
    except ValueError as exc:
        raise SolutionError(
            f"成员 {member.name or member} 的资产根逃出成员仓：{exc}") from exc


def _has_atlas_assets(member: Path) -> bool:
    """成员是否**装了线束**（`atlas init` 过）。不判「开没开户」——那是下一档。"""
    root = _member_assets_root(member)
    return any((member / p).exists() for p in (
        "atlas.config.yaml",
        f"{root}/stack-profile.yaml",
        ".atlas/spec/structure/_meta.json",
    ))


def member_onboarding(member: Path) -> str:
    """成员开户三态（与 `extensions/pi.ts` 的 `Onboarding` 同口径）。

    `none` = 没装线束；`partial` = 装了线束但没开户；`done` = 已开户。
    「开户」的标志 = 成员**自己的资产根**下有产品事实（`facts/facts.md`；旧仓 `prd/prd.md`）与结构事实。
    """
    if not _has_atlas_assets(member):
        return "none"
    root = _member_assets_root(member)
    has_prd = _LAYOUT.facts_paths(member / root).global_file.is_file()
    has_structure = (member / ".atlas" / "spec" / "structure" / "_meta.json").is_file()
    return "done" if has_prd and has_structure else "partial"


def _ignore_patterns(path: Path) -> list[str]:
    if not path.is_file():
        return []
    out: list[str] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = strip_inline_comment(raw).strip()
        if line:
            out.append(line)
    return out


def _glob_regex(pattern: str) -> re.Pattern[str]:
    out: list[str] = ["^"]
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def _pattern_matches(pattern: str, rel: str) -> bool:
    p = pattern.strip()
    if not p:
        return False
    if p.startswith("/"):
        p = p[1:]
    dir_pattern = p.endswith("/")
    if dir_pattern:
        p += "**"
    if p == "**":
        return True
    regex = _glob_regex(p)
    if dir_pattern and rel == p[:-3].rstrip("/"):
        return True
    if "/" not in p:
        return any(regex.match(seg) for seg in rel.split("/"))
    return regex.match(rel) is not None


def _ignore_sources(root: Path, rel: str) -> list[tuple[str, Path]]:
    """成员路径上所有可能生效的 ignore 文件：根级 + 逐级祖先目录。

    `.gitignore` / `.ignore` / `.rgignore` 在子目录同样生效；只查根级会漏掉
    `apps/.ignore` 这类嵌套规则。返回 (相对该 ignore 文件的目录, 文件路径)。
    """
    sources: list[tuple[str, Path]] = []
    for name in (".gitignore", ".ignore", ".rgignore"):
        path = root / name
        if path.is_file():
            sources.append(("", path))
    base = PurePosixPath()
    for part in PurePosixPath(rel).parts[:-1]:
        base = base / part
        for name in (".gitignore", ".ignore", ".rgignore"):
            path = root / base / name
            if path.is_file():
                sources.append((base.as_posix(), path))
    exclude = root / ".git" / "info" / "exclude"
    if exclude.is_file():
        sources.append(("", exclude))
    return sources


def _ignored_by_file(root: Path, rel: str) -> list[str]:
    reasons: list[str] = []
    rel_path = PurePosixPath(rel)
    for base, path in _ignore_sources(root, rel):
        sub = rel if not base else rel_path.relative_to(base).as_posix()
        ignored = False
        for pattern in _ignore_patterns(path):
            neg = pattern.startswith("!")
            body = pattern[1:].strip() if neg else pattern
            if _pattern_matches(body, sub):
                ignored = not neg
        if ignored:
            reasons.append(path.relative_to(root).as_posix())
    return reasons


def _member_ignored(root: Path, rel: str) -> list[str]:
    reasons = _ignored_by_file(root, rel)
    rc, _, _ = _git(root, "check-ignore", "-q", "--", rel)
    if rc == 0 and not reasons:
        reasons.append(".gitignore（git check-ignore）")
    return reasons


def _tracked_member_paths(root: Path, rel: str) -> list[str]:
    rc, out, _ = _git(root, "ls-files", "-s", "--", rel)
    if rc != 0:
        return []
    return [ln for ln in out.splitlines() if ln.strip()]


def _assert_members_untracked(root: Path, entries: list[dict]) -> None:
    """init/adopt 写清单前硬拒绝：成员路径已被父仓跟踪（含 submodule gitlink）。

    只 WARN 会让“父仓 diff 看不到成员内容”的假象被带进新方案；
    这里要求先解除跟踪，工作区文件保留。
    """
    for m in entries:
        tracked = _tracked_member_paths(root, m["path"])
        if not tracked:
            continue
        gitlinks = [ln for ln in tracked if ln.split(maxsplit=1)[0] == "160000"]
        if gitlinks:
            raise SolutionError(
                f"成员 {m['name']} 路径 {m['path']} 已被 solution 仓登记为 submodule/gitlink"
                f"（mode 160000，{len(gitlinks)} 条）。请先执行 `git rm --cached {m['path']}` "
                f"并删除 .gitmodules 中对应条目（保留工作区文件），再重试；"
                "不要把 submodule 与 solution 混用。")
        raise SolutionError(
            f"成员 {m['name']} 路径 {m['path']} 已被 solution 仓跟踪（{len(tracked)} 条）。"
            f"请先执行 `git rm -r --cached {m['path']}`（保留工作区），"
            "确认 .gitignore/.ignore/.rgignore 不命中该路径，再重试。")


def member_state(root: Path, member: dict) -> dict:
    path = (root / member["path"]).resolve()
    state = {
        "name": member["name"],
        "path": member["path"],
        "url": member.get("url") or None,
        "exists": path.is_dir(),
        "git": _is_git(path),
        "branch": None,
        "head": None,
        "dirty": None,
        "atlas_baseline": None,
        "atlas_baseline_digest": None,
        "atlas_assets": False,
        "ignored": [],
        "tracked": [],
        "unknown": list(member.get("unknown") or []),
        "escaped": False,
    }
    if not state["exists"]:
        return state
    try:
        path.relative_to(root.resolve())
    except ValueError:
        state["escaped"] = True
    state["atlas_assets"] = _has_atlas_assets(path)
    state["ignored"] = _member_ignored(root, member["path"])
    state["tracked"] = _tracked_member_paths(root, member["path"])
    if state["git"]:
        state["branch"] = _branch(path)
        state["head"] = _head(path)
        state["dirty"] = _status_lines(path)
        state["atlas_baseline"], state["atlas_baseline_digest"] = _atlas_baseline(path)
        if not state["url"]:
            try:
                # origin 可能内嵌凭据：非法地址不进入状态，避免 status --json 泄露。
                state["url"] = _validate_url(_member_url(path), f"member {member['name']}.url")
            except SolutionError:
                state["url"] = None
    return state


# ---------------------------------------------------------------- contracts / lock

def _sha256_file(path: Path) -> str:
    try:
        h = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return "missing"


def _safe_member_file(root: Path, member_rel: str, file_rel: str) -> Path | None:
    """契约文件必须落在 solution 根内；symlink 指向根外时返回 None，不读外部文件。"""
    root_r = root.resolve()
    member_dir = (root / member_rel).resolve()
    try:
        member_dir.relative_to(root_r)
    except ValueError:
        return None
    target = (member_dir / file_rel).resolve()
    try:
        target.relative_to(root_r)
    except ValueError:
        return None
    return target


def contract_states(root: Path, data: dict) -> list[dict]:
    by_name = {m["name"]: m for m in data["members"]}
    out: list[dict] = []
    for c in data.get("contracts") or []:
        producer = _safe_member_file(root, by_name[c["producer"]]["path"], c["producer_path"])
        consumer = _safe_member_file(root, by_name[c["consumer"]]["path"], c["consumer_path"])
        out.append({
            "id": c["id"],
            "producer": c["producer"],
            "producer_path": c["producer_path"],
            "producer_sha256": _sha256_file(producer) if producer else "missing",
            "consumer": c["consumer"],
            "consumer_path": c["consumer_path"],
            "consumer_sha256": _sha256_file(consumer) if consumer else "missing",
        })
    return out


# ------------------------------------------------------- definition（§1.1 / §5.2）

def _front_matter_of(text: str) -> dict[str, str]:
    """解析文本里的 YAML front matter（只取标量；不引入 YAML 依赖）。"""
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    out: dict[str, str] = {}
    for raw in m.group(1).splitlines():
        line = strip_inline_comment(raw.rstrip())
        if not line.strip() or ":" not in line:
            continue
        key, val = line.split(":", 1)
        out[key.strip()] = str(_scalar(val) if val.strip() else "").strip()
    return out


def _prd_front_matter(path: Path) -> dict[str, str]:
    """读 PRD 的 YAML front matter（只取标量；不引入 YAML 依赖）。"""
    if not path.is_file():
        return {}
    return _front_matter_of(path.read_text(encoding="utf-8"))


def _positive_int(raw: str, field: str) -> int:
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        raise SolutionError(f"{field}_invalid: 必须是整数（当前: {raw!r}）")
    if value < 1:
        raise SolutionError(f"{field}_invalid: 必须 ≥ 1（当前: {value}）")
    return value


_ASSUMPTION_HEADER_CELLS = ("假设内容", "采用的默认值")


def _table_header_at(lines: list[str], index: int) -> list[str] | None:
    """`index` 行是表头（下一行是分隔行）⇒ 返回单元格；否则 None。"""
    line = lines[index].strip()
    if not (line.startswith("|") and line.endswith("|")):
        return None
    nxt = lines[index + 1].strip() if index + 1 < len(lines) else ""
    if not re.fullmatch(r"\|[\s:|-]+\|", nxt):
        return None
    return [c.strip() for c in line.strip("|").split("|")]


def _assumption_table_header(text: str) -> list[str] | None:
    """Assumptions 表头：**先按表头命中**（`假设内容` / `采用的默认值`），再回退标题。

    冻结基线要求按表头定位：标题不叫 `Assumptions` / `假设` / `默认值` 的合法表
    也必须被识别（旧实现只认标题会整表漏判）。回退路径保留旧标题口径。
    """
    lines = text.splitlines()
    for i in range(len(lines)):
        header = _table_header_at(lines, i)
        if header and any(c in _ASSUMPTION_HEADER_CELLS for c in header):
            return header
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^#{2,3}\s.*(Assumptions|假设|默认值)", line):
            start = i + 1
            break
    if start is None:
        return None
    for i in range(start, len(lines)):
        if re.match(r"^#{1,3}\s", lines[i]):
            return None
        header = _table_header_at(lines, i)
        if header:
            return header
    return None


def prd_schema_findings(text: str, rel: str) -> list[tuple[str, str]]:
    """`prd_schema` 档位与 Assumptions 证据列的谓词（`RFC-20261111-03` §1.5）。

    - 只支持 `PRD_SCHEMA_VERSION`（当前 2）一档：声明低于它（含未写，按 1）⇒ FAIL
      `prd_schema_too_low`，高于它 ⇒ FAIL `prd_schema_unsupported`；
    - 2 的 Assumptions 表必须含 `证据状态` / `证据指针` 两列，缺列 ⇒ FAIL
      `evidence_columns_missing`；
    - 无 Assumptions 表（既有惯例写「无」或开户最小集整节缺席）：没有证据行可挂，
      不判缺列（C-05/E-05 的「旧四列」只针对存在表头的表）。
    """
    fm = _front_matter_of(text)
    try:
        schema = _positive_int(fm.get("prd_schema") or 1, "prd_schema")
    except SolutionError as exc:
        return [("FAIL", f"{exc}（{rel}）")]
    if schema > PRD_SCHEMA_VERSION:
        return [("FAIL", f"prd_schema_unsupported: {rel} 的 prd_schema={schema} "
                         f"高于工具支持的 {PRD_SCHEMA_VERSION}")]
    if schema < PRD_SCHEMA_VERSION:
        undeclared = "" if fm.get("prd_schema") else "（未写，按 1）"
        return [("FAIL", f"prd_schema_too_low: {rel} 的 prd_schema={schema}{undeclared}；"
                         f"只支持 {PRD_SCHEMA_VERSION}：把 front matter 改成 "
                         f"prd_schema: {PRD_SCHEMA_VERSION}，并给 Assumptions 表补上 "
                         f"{' / '.join(EVIDENCE_COLUMNS)} 两列")]
    header = _assumption_table_header(text)
    if header is None:
        return [("PASS", f"{rel} 未声明 Assumptions 表（无证据行，跳过证据列判据）")]
    missing = [c for c in EVIDENCE_COLUMNS if c not in header]
    if not missing:
        return [("PASS", f"{rel} 的 Assumptions 表含 {' / '.join(EVIDENCE_COLUMNS)}")]
    columns = " / ".join(missing)
    return [("FAIL", f"evidence_columns_missing: {rel} 的 prd_schema={schema} "
                     f"要求证据两列，缺 {columns}")]


def _definition_lock_fields(root: Path, definition: dict) -> dict:
    """把 `definition` 落成锁字段（§1.1.2 / §1.1.6 / §1.1.7）。

    `sha256` 与 `blob` 绑 **Git blob 字节**（CRLF→LF 归一），不绑工作树；
    `commit` 是该 blob 所在的提交：PRD 尚未入库（`init` 刚写完）时为 `null`，
    这是唯一允许 `commit == null` 的形态（§5.2 第 8 条）。
    """
    rel = str(definition["path"])
    path = root / rel
    # 缺失就是缺失（RFC-20261214-02 R4 / issue #86 缺陷 1 ②）：文件不存在时
    # `_prd_front_matter` 返回空 dict，旧实现会报成「front matter 缺 date」，
    # 把人指向错误的方向。定义源不可缺失，先判存在性。
    if not path.is_file():
        raise SolutionError(
            f"definition_source_missing: {rel} 不存在。定义源不可缺失："
            f"git checkout HEAD -- {rel} 恢复，或回填后重试")
    fm = _prd_front_matter(path)
    prd_date = fm.get("date") or ""
    if not prd_date:
        raise SolutionError(
            f"prd_date_missing: {rel} 的 front matter 缺 date（YYYY-MM-DD）")
    domain = str(definition.get("domain") or fm.get("domain") or "").strip()
    fields = {
        "path": rel,
        "domain": domain,
        "domain_code": (fm.get("domain_code") or domain).strip(),
        "prd_version": _positive_int(fm.get("prd_version") or 1, "prd_version"),
        "prd_schema": _positive_int(fm.get("prd_schema") or 1, "prd_schema"),
        "prd_date": prd_date,
    }
    blob: str | None = None
    commit: str | None = None
    data: bytes | None = None
    if _is_git(root):
        rc, out, _ = _git(root, "rev-parse", f"HEAD:{rel}")
        if rc == 0 and out.strip():
            blob = out.strip()
            data = _git_bytes(root, "cat-file", "blob", blob)
            rc2, out2, _ = _git(root, "log", "-1", "--format=%H", "HEAD", "--", rel)
            commit = out2.strip() if rc2 == 0 and out2.strip() else None
    if data is None:
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise SolutionError(f"definition_source_missing: 无法读取 {rel}: {exc}")
        if _is_git(root):
            rc, out, _ = _git(root, "hash-object", "--", rel)
            blob = out.strip() if rc == 0 and out.strip() else None
    fields["sha256"] = hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()
    fields["blob"] = blob
    fields["commit"] = commit
    return fields


def _lock_history_definition_commit(root: Path) -> str | None:
    """主判据：在锁文件的**完整历史**里找最近一次 `definition.commit != null`。

    必须 `-m --full-history`（RFC §5.2 第 8 条 / 第十三轮 B-2 实测定性）：
    不带 `--full-history` 时 `git log` 会做历史简化，merge 下看不见被合并分支里
    写过非 null 的锁提交（实测：merge 保留 null 锁，`git log` 只给 null 提交，
    `--full-history` 才给出分支的 deadbeef 提交），于是 `commit == null` 会误落
    `definition_commit_pending` WARN，把 `definition_commit_unverifiable` 的 FAIL
    蒙混过去。`-m` 让 merge 提交逐父展开，避免合并提交本身被跳过。

    残余（不得声称「不受历史改写影响」）：force-push / 改写历史抹掉那条提交后，
    主判据同样看不见；此时只剩锁里的 `acceptance_cutover != null` 作快速正向兜底，
    因此本函数不保证能识别所有「已刷新后改回 null」的形态（RFC §8）。
    """
    rc, out, _ = _git(root, "log", "-m", "--full-history", "--format=%H",
                      "HEAD", "--", LOCK_NAME)
    if rc != 0:
        return None
    seen: set[str] = set()
    for commit in out.split():
        if commit in seen:
            continue
        seen.add(commit)
        rc2, text, _ = _git(root, "show", f"{commit}:{LOCK_NAME}")
        if rc2 != 0:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            continue
        definition = payload.get("definition") if isinstance(payload, dict) else None
        if isinstance(definition, dict) and definition.get("commit"):
            return commit
    return None


def validate_assets_root(root: Path, raw, lexical: bool = True) -> str:
    """资产根校验的**单源**：直接调 `_support/layout.py`，不另立字符集（v19/v20）。

    `layout.py` 只禁反斜杠、引号、`#`、换行、绝对路径、`..`、保留首段
    （`.atlas` / `.atlas`）与 symlink 逃逸；**不禁中文、不禁空格**——`install.py
    --assets-root 产品` 走的正是它。检查器若自己写正则，会出现「合法装进去、check
    永久红、append-only 数组又没有出口」。

    写侧默认 `lexical=True`（零 FS 访问）：历史根今天若已成仓外 symlink 或普通文件，
    用今天的工作树去判会永红；FS 逃逸检查只留给 `install.py` 写入与当前根的判据。
    """
    if not isinstance(raw, str) or not raw.strip():
        raise SolutionError("assets_root 不能为空")
    s = raw.strip()
    try:
        _LAYOUT.validate_value(Path(root), "assets_root", s, lexical=lexical)
    except _LAYOUT.LayoutError as exc:
        raise SolutionError(f"assets_root 非法（layout.py 单源口径）: {exc}") from exc
    return s


def _root_history_fields(root: Path, lock: dict | None, assets_root: str | None,
                         anchor_review: str | None) -> tuple[str, list[dict]]:
    """`layout_assets_root` + `assets_root_history` 的**写侧**（RFC §1.1.3 资产根）。

    **只允许「首次写入」或「尾部追加」**：既有元素原样保留——同一个 dict 对象、
    同一顺序、不补键、不排序、不归一化、不重写。

    理由是 C 批的根集 `U` 从锁文件的**全部历史版本**求并集：B 若在这里重排 / 归一化
    既有元素，C 读到的就是被 B 污染过的历史，而且这种污染是 fail-open 的（`U` 缩小后，
    路径级 / 状态机 / 链级三段一起不触发）。因此任何「需要修正既有元素」的形态都
    **不在这里修**，直接拒绝写入，留给判据侧（v17）报 `assets_root_history_rewritten`。

    改根（追加）必须显式给 `assets_root` + `anchor_review`：只改 `atlas.config.yaml`
    不会让本函数追加，避免「改 config ⇒ 锁被改写」这条 v15 攻击在写侧复现。
    历史元素 `{root, review, commit}` 的 `commit` 只作审计、不参与任何断言。
    """
    if lock is None:
        cur = validate_assets_root(root, assets_root if assets_root is not None
                                   else _assets_root(root))
        return cur, [{"root": cur, "review": None, "commit": None}]

    history = lock.get("assets_root_history")
    layout = lock.get("layout_assets_root")
    if history is None and layout is None:
        # B 批之前的 v2 锁（没有这两个字段）：按首写落，形态与 init 首锁一致。
        cur = validate_assets_root(root, assets_root if assets_root is not None
                                   else _assets_root(root))
        return cur, [{"root": cur, "review": None, "commit": None}]
    if (not isinstance(history, list) or not history
            or any(not isinstance(item, dict) for item in history)):
        raise SolutionError(
            f"{LOCK_NAME} 的 assets_root_history 不是非空对象数组；拒绝写入"
            "（写侧只追加、不修既有元素，交判据侧报 assets_root_history_rewritten）")
    last = history[-1].get("root")
    if not isinstance(last, str) or layout != last:
        raise SolutionError(
            f"{LOCK_NAME} 的 layout_assets_root 与 assets_root_history[-1] 不一致；"
            "拒绝写入（写侧不做归一化）")
    if assets_root is None or validate_assets_root(root, assets_root) == last:
        # 当前根未变 ⇒ 幂等：不 append、不碰既有元素，layout 原样返回。
        return layout, list(history)
    review = validate_anchor_review(anchor_review)
    if not review:
        raise SolutionError(
            "改资产根必须同时给评审号：assets_root 变化时需 --anchor-review "
            "<REVIEW-ID>（RFC §1.1.3 资产根 ⑤）；只改 atlas.config.yaml 不会追加历史")
    new = validate_assets_root(root, assets_root)
    return new, list(history) + [
        {"root": new, "review": review, "commit": _head(root)}]


def _existing_lock_for_write(root: Path) -> dict | None:
    """写锁前读旧锁；存在但解析不出结构 ⇒ 拒绝覆盖（否则会丢历史根）。"""
    path = lock_path(root)
    if not path.is_file():
        return None
    lock = read_lock(root)
    if lock is None:
        raise SolutionError(
            f"{LOCK_NAME} 存在但无法解析；拒绝覆盖"
            "（会丢掉 assets_root_history 的全部历史版本）")
    return lock


def _canonical_bytes(value) -> bytes:
    """RFC §1.1 第 8 条：唯一序列化器（NFC 已在调用方做）。"""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _nfc(raw) -> str:
    return unicodedata.normalize("NFC", str(raw or ""))


def requirements_digest(data: dict) -> str:
    """`requirements[]` 的 canonical 摘要（RFC §1.1 第 8 条，golden vector 见 §6）。

    每项只取 `id / member / acs / case_ids / cross_repo_e2e` 五键；字符串 NFC；
    `acs` / `case_ids` 去重后按码位升序；缺失列表 = `[]`、`cross_repo_e2e` 缺失 = null；
    对象按键升序、整体按 `(id, member)` 升序；sha256 小写十六进制。
    """
    items = []
    for req in data.get("requirements") or []:
        cross = req.get("cross_repo_e2e")
        items.append({
            "acs": sorted({_nfc(a) for a in req.get("acs") or []}),
            "case_ids": sorted({_nfc(c) for c in req.get("case_ids") or []}),
            "cross_repo_e2e": _nfc(cross) if cross else None,
            "id": _nfc(req.get("id")),
            "member": _nfc(req.get("member")),
        })
    items.sort(key=lambda item: (item["id"], item["member"]))
    return hashlib.sha256(_canonical_bytes(items)).hexdigest()


def waiver_baseline_digest(requirement_ids) -> str:
    """「可豁免需求 ID 集合」摘要：JSON 字符串数组、NFC、码位升序、sha256。"""
    ids = sorted({_nfc(rid) for rid in requirement_ids if _nfc(rid)})
    return hashlib.sha256(_canonical_bytes(ids)).hexdigest()


def _waiver_requirement_ids(root: Path) -> list[str]:
    """读产品事实目录下 `ac-crosswalk-waivers.md` 的「需求」列（缺席 ⇒ 空集）。

    只做**写侧**取集合：格式 / owner / due 的判据归 D 批 crosswalk，不在此提前判。
    """
    path = _LAYOUT.facts_paths(Path(root) / _assets_root(Path(root))).dir / "ac-crosswalk-waivers.md"
    if not path.is_file():
        return []
    header_seen = False
    ids: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip().startswith("|"):
            if header_seen:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not header_seen:
            if "需求" in cells:
                header_seen = True
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        if cells and cells[0] not in ("需求", ""):
            ids.append(cells[0])
    return ids


def _digest_in_lock_history(root: Path, field: str) -> bool:
    """锁历史任一版本是否含该键的**非 null** 值（老锁升级 vs 换锁的分界）。

    根不是 git 仓 / `git log` 失败 ⇒ 视为无历史（链本身由 `chain_unverifiable` 管），
    不能让写锁在非 git 目录里直接崩。
    """
    try:
        history = list(iter_lock_history(root))
    except ChainUnverifiable:
        return False
    for _commit, text in history:
        try:
            doc = json.loads(text)
        except (TypeError, ValueError):
            continue
        if isinstance(doc, dict) and doc.get(field) is not None:
            return True
    return False


def _definition_identity(lock: dict | None) -> dict:
    """取锁里 `definition` 的输出身份（RFC §2.6 命令承载）。"""
    definition = (lock or {}).get("definition")
    if not isinstance(definition, dict):
        return {}
    return {
        "path": definition.get("path"),
        "prd_version": definition.get("prd_version"),
        "prd_date": definition.get("prd_date"),
        "sha256": str(definition.get("sha256") or "")[:8],
    }


def definition_change_summary(before: dict | None, after: dict | None) -> dict:
    """`lock --update` 的 old→new 输出契约（RFC §2.6）。

    变更字段按 `path / prd_version / prd_date / sha256` 逐个比较；
    `review_required` 只在**路径或版本**变化时为真——CLI 据此多打一行 `[REVIEW]`。
    """
    old = _definition_identity(before)
    new = _definition_identity(after)
    present = bool(old or new)
    keys = ("path", "prd_version", "prd_date", "sha256")
    changed = [key for key in keys if old.get(key) != new.get(key)]
    return {"present": present, "before": old, "after": new, "changed": changed,
            "review_required": bool({"path", "prd_version"} & set(changed))}


def render_definition_change(summary: dict, review_id: str | None = None) -> list[str]:
    """把 `definition_change_summary` 渲染成 CLI 的 old→new 行。"""
    if not summary.get("present"):
        return []
    before, after = summary.get("before") or {}, summary.get("after") or {}
    lines = [f"  definition.{key}: {before.get(key) if before.get(key) is not None else '—'}"
             f" → {after.get(key) if after.get(key) is not None else '—'}"
             for key in ("path", "prd_version", "prd_date", "sha256")]
    if summary.get("review_required"):
        lines.append(f"  [REVIEW] {(review_id or '').strip() or '<REVIEW-ID>'}")
    return lines


def _matches_prd_skeleton(root: Path, name: str, fields: dict) -> bool:
    """旧锁没有骨架指纹时，按开户时的名称和日期复算。"""
    if fields.get("domain") != "solution" or fields.get("domain_code") != "SOLUTION":
        return False
    return any("[必填" in text and hashlib.sha256(text.encode()).hexdigest() == fields.get("sha256")
               for text in _domain_prd_skeleton_variants(root, name, fields.get("prd_date")))


def _locked_skeleton(root: Path, data: dict, lock: dict) -> bool:
    """只认默认落点的原始骨架；提交过骨架与发布过真实定义是两件事。"""
    old = lock.get("definition")
    fp = _LAYOUT.facts_paths(Path(root) / _assets_root(Path(root)))
    rel = fp.domain("solution").relative_to(root).as_posix()
    if (data.get("version") != 2 or lock.get("schema_version") != LOCK_SCHEMA_VERSION
            or data.get("definition") != {"domain": "solution", "path": rel}
            or not isinstance(old, dict) or old.get("path") != rel
            or old.get("domain") != "solution" or old.get("domain_code") != "SOLUTION"
            or not isinstance(lock.get("solution"), str) or not isinstance(old.get("prd_date"), str)
            or not old.get("sha256") or not old.get("prd_date")):
        return False
    sha = old["sha256"]
    if "skeleton_sha256" in old:
        if old["skeleton_sha256"] != sha:
            return False
    elif not _matches_prd_skeleton(root, lock["solution"], old):
        return False
    commit = old.get("commit")
    if commit:
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", commit):
            return False
        raw = _git_bytes(root, "cat-file", "blob", f"{commit}:{rel}")
        if (raw is None or "[必填".encode() not in raw
                or hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() != sha):
            return False
    elif lock.get("acceptance_cutover"):
        return False
    if (root / ".git").exists():
        rc, shallow, _ = _git(root, "rev-parse", "--is-shallow-repository")
        if rc or shallow.strip() != "false":
            return False
        if _head(root):
            try:
                for _, text in iter_lock_history(root):
                    prior = load_lock_strict(root, text, current=False).get("definition")
                    if prior is not None and (not isinstance(prior, dict) or prior.get("sha256") != sha
                                              or prior.get("path") != rel or prior.get("domain") != "solution"
                                              or (prior.get("commit") and not commit)):
                        return False
            except (ChainUnverifiable, LockHistoryUnparsable):
                return False
    return True


def _lock_never_existed(root: Path) -> bool:
    """锁文件在该仓**任何分支**的历史里都没出现过（R3 条件 2）。

    只看当前分支会漏掉别的分支上写过的锁；`--all` 才完整。非 git 仓 / 无 HEAD 视为「从未存在」。
    """
    if not (root / ".git").exists():
        return True
    rc, out, _ = _git(root, "log", "--all", "--format=%H", "--", LOCK_NAME)
    return rc == 0 and not out.strip()


def _matches_domain_skeleton(root: Path, path: Path, data: dict) -> bool:
    """无锁分支的证据：文件与「按文件自身 front matter 重算的骨架」相等（R3 条件 4）。

    **不得用「今天」重算**（评审 A-3）：日期取自文件自身，否则次日必失配。
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    fm = _front_matter_of(text)
    name = str(data.get("solution") or "").strip()
    date = str(fm.get("date") or "").strip()
    if not name or not date or fm.get("domain") != "solution":
        return False
    return any(text == skeleton for skeleton in _domain_prd_skeleton_variants(root, name, date))


def pending_prd_skeleton(root: Path, path: Path, global_text: str) -> tuple[bool, bool]:
    """返回「域级是否原样骨架」「全局是否原样骨架」。

    两个判定**相互独立**（RFC-20261214-02 R1）：域级填掉之后，全局骨架的豁免不能跟着消失
    ——那会让首次填写那一刻 PRD 门转红，报「缺必填章节 一/二/三/…」，而提示语只说
    「同步全局 §五 与追溯总表」。证据不全时一律按普通 PRD 校验（fail-closed）。

    全局判定不依赖锁：`product` / `date` 取自文件自身 front matter。合法流程
    「adopt → 填域级 → 提交 → lock --update」可以不经过「提交骨架锁」这一步。
    """
    try:
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        domain_skeleton = "[必填".encode() in raw
        data = load_manifest(root)
        lock = read_lock(root)
        if lock and _locked_skeleton(root, data, lock):
            old = lock["definition"]
            if path != root / old["path"] or hashlib.sha256(raw).hexdigest() != old["sha256"]:
                domain_skeleton = False
            global_skeleton = _global_prd_is_skeleton(
                global_text, str(lock.get("solution") or ""), str(old.get("prd_date") or ""))
            return domain_skeleton, global_skeleton
        # ---- 锁已存在但**定义源已变成真实 PRD**（首填后 lock --update 的正常结果）。
        # 全局骨架的豁免必须继续成立，否则文档写的下一步（lock --update）正好把门打红
        # ——#86 残留 ② 三态复现：骨架 WARN → 填定义源未重锁仍 WARN → lock --update 后 FAIL。
        if lock and not domain_skeleton:
            # name / date **优先取全局 prd.md 自身 front matter**（评审 A-3 / B-1）：
            # 骨架是按开户当天渲染的，锁里的 `prd_date` 是**定义源**的日期，隔日填写就对不上，
            # 豁免会静默失效（实测：定义源 date 顺延一天 ⇒ global_pending 由 True 变 False，
            # 而全局 prd.md 一个字节没动）。锁值只作兜底。
            fm = _front_matter_of(global_text)
            name = str(fm.get("product") or lock.get("solution")
                       or data.get("solution") or "")
            date = str(fm.get("date") or "")
            if not date:
                old = lock.get("definition") if isinstance(lock.get("definition"), dict) else {}
                date = str(old.get("prd_date") or "")
            return False, _global_prd_is_skeleton(global_text, name, date)
        # ---- 无锁分支（R3）：五条同时成立才算骨架
        if (domain_skeleton
                and not lock_path(root).is_file()
                and _lock_never_existed(root)
                and data.get("version") == 2
                and (data.get("definition") or {}).get("path")
                == str(_LAYOUT.facts_paths(Path(root) / _assets_root(root)).domain("solution")
                       .relative_to(root).as_posix())
                and _matches_domain_skeleton(root, path, data)):
            fm = _front_matter_of(path.read_text(encoding="utf-8", errors="replace"))
            return True, _global_prd_is_skeleton(
                global_text, str(data.get("solution") or ""), str(fm.get("date") or ""))
        return False, False
    except (SolutionError, OSError, UnicodeError):
        return False, False


def _reject_silent_definition_change(root: Path, data: dict, existing: dict | None,
                                     fields: dict | None, anchor_review: str | None) -> None:
    """写侧拒绝三种静默吸收（RFC §2.6 命令承载 / §7 D-03、D-04、D-30 / §8 规则 1）。

    - D-03：版本未升而内容变化（同版本换 blob）⇒ 拒绝；
    - D-05：版本递减 / 日期倒退 ⇒ 拒绝（评审也不能放行）；
    - D-04 / D-30：路径、版本、日期或摘要变化必须带 `--anchor-review` 评审号；
      错误信息写清「补什么」，不自己发明字段。
    """
    if not fields:
        return
    old = (existing or {}).get("definition")
    if not isinstance(old, dict):
        return
    old_version = old.get("prd_version")
    new_version = fields.get("prd_version")
    version_known = (isinstance(old_version, int) and not isinstance(old_version, bool)
                     and isinstance(new_version, int) and not isinstance(new_version, bool))
    if version_known and new_version < old_version:
        raise SolutionError(
            f"manifest_rollback: PRD prd_version 从 {old_version} 回退到 {new_version}；"
            "lock --update 拒绝版本递减（RFC §7 D-05）")
    old_date = str(old.get("prd_date") or "")
    new_date = str(fields.get("prd_date") or "")
    if old_date and new_date and new_date < old_date:
        raise SolutionError(
            f"prd_date_backward: PRD prd_date 从 {old_date} 回退到 {new_date}；"
            "lock --update 拒绝日期倒退（RFC §7 D-05）")
    changed = [key for key in ("path", "prd_version", "prd_date", "sha256")
               if old.get(key) != fields.get(key)]
    if not changed:
        return
    if ("sha256" in changed and "path" not in changed and version_known
            and new_version == old_version and fields["domain_code"] == "SOLUTION"
            and type(old.get("prd_schema")) is int and fields["prd_schema"] >= old["prd_schema"]
            and _locked_skeleton(root, data, existing)):
        text = (root / fields["path"]).read_text(encoding="utf-8")
        if (_front_matter_of(text).get("domain") == "solution"
                and "[必填" not in text and "[条件必填" not in text
                and hashlib.sha256(text.encode()).hexdigest() == fields["sha256"]):
            return
    if "sha256" in changed and version_known and new_version == old_version:
        raise SolutionError(
            f"definition_source_replaced: {fields.get('path')} 的内容已变，但 "
            f"prd_version 仍为 {old_version}；同域副本替换会被静默吸收。"
            "先抬 PRD front matter 的 prd_version 再 lock --update（RFC §7 D-03）")
    review = validate_anchor_review(anchor_review)
    if not review:
        raise SolutionError(
            "定义源变更（" + "/".join(changed) + "）必须带评审号："
            "--anchor-review <REVIEW-ID>；路径变更还须在 PR 描述里单独标记"
            "（RFC §2.6 规则 1/3、§7 D-04/D-30）")


def lock_payload(root: Path, data: dict, assets_root: str | None = None,
                 anchor_review: str | None = None,
                 seal: str | None = None) -> dict:
    members: list[dict] = []
    for m in data["members"]:
        s = member_state(root, m)
        if s["git"] and s.get("branch") == "HEAD":
            raise SolutionError(
                f"成员 {s['name']} 处于 detached HEAD（branch=HEAD）；"
                "请先切回分支再执行 lock --update，避免锁里写入不可复现的分支名")
        entry = {
            "name": s["name"],
            "path": s["path"],
            "url": m.get("url"),
            "branch": s["branch"],
            "head": s["head"],
            # D4 双键：`atlas_baseline` 永远 = commit（旧读者兼容）；摘要键只在
            # 成员 meta 真有合法 `index_digest` 时才写，存量仓的锁保持原样。
            "atlas_baseline": s["atlas_baseline"],
        }
        digest = s.get("atlas_baseline_digest")
        if digest:
            entry["atlas_baseline_digest"] = digest
        members.append(entry)
    definition = data.get("definition")
    definition_fields = _definition_lock_fields(root, definition) if definition else None
    payload = {
        # B 批起以**清单 v2** 决定锁 schema（=2），不再看 reader_version；init 的
        # reader_version 分支（<0.4.0 写 v1 清单）与之在 0.3.x/0.4.0 上等价：
        # 0.3.x 只会产出 v1，0.4.0 只会产出 v2，不存在「清单 v2 却写锁 1」的新路径。
        "schema_version": (LOCK_SCHEMA_VERSION if data.get("version") == 2
                           else SCHEMA_VERSION),
        "solution": data["solution"],
        "mode": data["mode"],
        "locked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "members": members,
        "contracts": contract_states(root, data),
    }
    if data.get("version") == 2:
        existing = _existing_lock_for_write(root)
        # 写侧拒绝静默吸收：路径/版本/日期/摘要变化必须带评审，版本未升而内容变直接拒。
        _reject_silent_definition_change(root, data, existing, definition_fields, anchor_review)
        # 只在开户骨架上保留指纹；模板升级不改变旧骨架身份，首次填写后自动消失。
        if definition_fields:
            old = (existing or {}).get("definition") or {}
            sha = definition_fields["sha256"]
            if ((not existing and _matches_prd_skeleton(root, data["solution"], definition_fields))
                    or (isinstance(old, dict) and old.get("skeleton_sha256") == old.get("sha256") == sha)):
                definition_fields["skeleton_sha256"] = sha
        payload["definition"] = definition_fields
        # `acceptance_cutover` 从**首次** `lock --update`（PRD 已入库）起才进锁。
        # `init` 的首锁 `definition.commit == null`，若同时写非 null cutover，
        # §5.2 的「快速正向」会把刚建好的仓直接判成 unverifiable FAIL（V-16 自拒）。
        payload["acceptance_cutover"] = (
            data.get("acceptance_cutover")
            if definition_fields and definition_fields.get("commit") else None)
        # 切点评审号：非空才写同名键（空不写 `null`，否则等于给「未评审」发键）。
        if data.get("acceptance_cutover_review"):
            payload["acceptance_cutover_review"] = data["acceptance_cutover_review"]
        # §1.1 8-b（v45）：首次判据 = 键不存在**或值为 null**。只有「老锁升级」
        # （锁历史从未含非 null 值）才允许首次写入；历史有非 null 而当前缺失/null
        # 属「换锁」，写侧不重定基线（读侧 `manifest_digest_removed` FAIL）。
        cur_req = existing.get("requirements_digest") if existing else None
        if cur_req is not None:
            payload["requirements_digest"] = cur_req
        elif existing and _digest_in_lock_history(root, "requirements_digest"):
            payload["requirements_digest"] = None
        else:
            payload["requirements_digest"] = requirements_digest(data)
        # `waiver_baseline_digest` 三态：null = 尚未建立基线；[] = 已建立且为空集；
        # 值 = 已建立。首锁写 null（不省略键）；null → 值的唯一合法写入点 =
        # 首次观察到**非空**可豁免集合的那次 `lock --update`。
        waiver_ids = _waiver_requirement_ids(root)
        baseline = existing.get("waiver_baseline_digest") if existing else None
        if existing is None:
            payload["waiver_baseline_digest"] = None
        elif baseline is not None:
            # 已建立基线：不得静默改写；差异交 C 批 `waiver_baseline_drift` 判。
            payload["waiver_baseline_digest"] = baseline
        elif _digest_in_lock_history(root, "waiver_baseline_digest"):
            payload["waiver_baseline_digest"] = None
        elif waiver_ids:
            payload["waiver_baseline_digest"] = waiver_baseline_digest(waiver_ids)
        else:
            payload["waiver_baseline_digest"] = None
        # 根字段的写侧只做「首写」或「尾追加」（见 `_root_history_fields`）：
        # `assets_root_changed` / `assets_root_history_rewritten` 的判据侧随 v17 落地。
        layout_root, root_history = _root_history_fields(
            root, existing, assets_root, anchor_review)
        payload["layout_assets_root"] = layout_root
        payload["assets_root_history"] = root_history
        payload["seal_anchors"] = _seal_anchors_for_write(
            root, data, existing, layout_root, seal)
    return payload


def _seal_anchors_for_write(root: Path, data: dict, existing: dict | None,
                            assets_root: str,
                            selected: str | None) -> dict | None:
    """`lock --update` 写 `seal_anchors`（§1.1.3 第 3 条；C 批起）。

    只刷新被选中的一枚；其余键原样保留（`retired` / `frozen` 不改写、不删除）。
    尚无封条且无存量键 ⇒ `None`。
    """
    prior_raw = (existing or {}).get("seal_anchors")
    prior = {str(k): v for k, v in prior_raw.items()
             if isinstance(v, dict)} if isinstance(prior_raw, dict) else {}
    roots = [assets_root]
    head_paths = _SEAL.head_seals(root, roots)
    candidates = sorted(set(head_paths) | set(prior))
    if selected:
        if selected not in candidates:
            raise SolutionError(
                f"--seal {selected} 不在 HEAD 封条 ∪ 锁内键；不允许按名字新建键")
        targets = [selected]
    elif head_paths:
        try:
            targets = [_SEAL.select_seal(root, prior, None, head_paths)]
        except _SEAL.SealError as exc:
            raise SolutionError(str(exc)) from exc
    else:
        targets = []
    result = {key: dict(value) for key, value in prior.items()}
    for path in targets:
        if not _SEAL.is_seal_path(path):
            raise SolutionError(f"--seal 不是合法封条路径: {path}")
        raw = _SEAL.head_blob(root, path)
        if raw is None:
            continue  # HEAD 无文件：保留旧键（状态机判 mismatch）
        try:
            head_doc = _SEAL.parse_seal(raw)
        except _SEAL.SealError as exc:
            raise SolutionError(f"{path}: {exc}") from exc
        result[path] = _SEAL.compute_anchor(
            root, path, prior.get(path), head_doc, None, all_prior=result)
        moved_from = head_doc.get("moved_from")
        if isinstance(moved_from, dict) and moved_from.get("path"):
            old_path = moved_from["path"]
            old_hist = _SEAL.seal_history(root, old_path)
            # v49/项 1：`moved_to` 与 `reanchor` 互斥。旧路径封条（HEAD 或迁出前最后
            # 一枚）若带 `reanchor`，写侧拒绝、exit 2、不写任何文件。
            old_raw = _SEAL.head_blob(root, old_path)
            if old_raw is None and not old_hist["error"] and old_hist["L_pre"]:
                old_raw = _SEAL.blob_at(root, old_hist["L_pre"][-1], old_path)
            old_doc = None
            if old_raw is not None:
                try:
                    old_doc = _SEAL.parse_seal(old_raw)
                except _SEAL.SealError:
                    old_doc = None
            if isinstance(old_doc, dict) and isinstance(old_doc.get("reanchor"), dict):
                raise SolutionError(
                    "seal_move_reanchor_conflict: 旧路径封条带 reanchor，"
                    f"不得在同一封条上写 moved_to（{old_path}）")
            old_anchor = dict(result.get(old_path)
                              or prior.get(old_path) or {})
            old_anchor["state"] = "retired"
            old_anchor["moved_to"] = path
            if not old_hist["error"]:
                old_anchor["n"] = len(old_hist["L_pre"])
            result[old_path] = old_anchor
    if not result:
        return None
    return {key: result[key] for key in sorted(result)}


def _definition_dirty(root: Path, data: dict) -> str:
    """定义源工作树是否脏（RFC §1.1.6：`git status --porcelain <path>` 非空即脏）。

    只作用于 `lock --update`（`require_clean=True`），不作用于 `init` / `migrate`。
    非 git 仓 / 无 definition 时不可判，按干净处理（不新增阻塞）。
    """
    definition = data.get("definition") or {}
    rel = str(definition.get("path") or "")
    if not rel:
        return ""
    rc, out, _ = _git(root, "status", "--porcelain", "--", rel)
    if rc != 0:
        return ""
    status = out.strip()
    # 已删除的定义源要说「删了」，不能让人去「提交」一个不存在的文件（RFC-20261214-02 R4）。
    if status.startswith("D ") or status.startswith(" D"):
        return (f"D {rel}（定义源被删除；定义源不可缺失，"
                f"用 git checkout -- {rel} 恢复）")
    return status


def write_lock(root: Path, data: dict, require_clean: bool = False,
               assets_root: str | None = None,
               anchor_review: str | None = None,
               seal: str | None = None) -> Path:
    if require_clean:
        dirty = _definition_dirty(root, data)
        if dirty:
            first = dirty.splitlines()[0]
            raise SolutionError(
                f"定义源工作树不干净（{first}）；先提交 {data['definition']['path']} "
                "再执行 atlas solution lock --update")
    payload = lock_payload(root, data, assets_root=assets_root,
                           anchor_review=anchor_review, seal=seal)
    path = lock_path(root)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    tmp.replace(path)
    return path


def read_lock(root: Path) -> dict | None:
    """严格解析锁；**只做两件事，不设跨版本必需字段集**（v18 边界）：

    ① `schema_version` 必须是非 bool 的 `int` 且 ∈ {1,2}——`1.0 in (1,2)` 与
       `True in (1,2)` 都为真，所以先卡 `type(...) is int`；写 3 也不得被当成
       「更新的合法锁」而跳过全部判据；
    ② 字段**存在则**类型 / 结构正确（`members` / `contracts` 是 list-of-dict）。

    历史版本的锁没有 `definition.*`、根字段或 `seal_anchors` 是**合法**的：按当前
    必需集去解旧版本会让所有有历史的仓永久红。当前锁的必需集只由「当前锁」那条
    判据负责，不在这里做。
    """
    data = _read_json(lock_path(root))
    if not isinstance(data, dict):
        return None
    schema = data.get("schema_version")
    if type(schema) is not int or schema not in (SCHEMA_VERSION, LOCK_SCHEMA_VERSION):
        return None
    for key in ("members", "contracts"):
        val = data.get(key, [])
        if not isinstance(val, list) or any(not isinstance(item, dict) for item in val):
            return None
    return data


def lock_tracking(root: Path) -> dict:
    """锁文件是否被父仓跟踪、且与父仓 HEAD 一致（CI 复现的前提）。"""
    if not _is_git(root):
        return {"tracked": False, "consistent": None}
    rc, _, _ = _git(root, "ls-files", "--error-unmatch", "--", LOCK_NAME)
    tracked = rc == 0
    consistent = None
    if tracked:
        rc2, _, _ = _git(root, "diff", "--quiet", "HEAD", "--", LOCK_NAME)
        consistent = rc2 == 0
    return {"tracked": tracked, "consistent": consistent}


# ---------------------------------------------------------------- init / adopt

def _write_if_missing(path: Path, text: str) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_config(root: Path, assets_root: str) -> None:
    path = root / CONFIG_NAME
    if path.exists():
        return
    path.write_text(f"version: 1\nlayout:\n  assets_root: {assets_root.strip()}\n",
                    encoding="utf-8")


def _install_atlas(root: Path, assets_root: str) -> None:
    version = root / ".atlas" / "VERSION"
    contract = root / ".atlas" / "shared" / "solution.md"
    if version.is_file() and contract.is_file():
        return
    pkg = Path(os.environ.get("ATLAS_PKG_ROOT") or Path(__file__).resolve().parents[1])
    install_py = pkg / "install.py"
    if not install_py.is_file():
        raise SolutionError(
            "solution 根尚未装配 .atlas，且找不到包内 install.py；"
            "请先运行 atlas init 或从源包运行 atlas solution init"
        )
    # solution 根只装配 .atlas 线束（--no-skill / --no-wiring），--force 兜底装配器的
    # 其他前置。.atlas 目录存在但缺 VERSION/shared/solution.md = 上次装配中途失败：
    # 允许覆盖重装。
    env = os.environ.copy()
    if (root / ".atlas").exists():
        env["ATLAS_ALLOW_OVERWRITE"] = "1"
    p = subprocess.run(
        [sys.executable, str(install_py), "--target", str(root),
         "--assets-root", assets_root, "--no-skill", "--no-wiring", "--force"],
        capture_output=True, text=True, env=env,
    )
    if p.returncode != 0:
        tail = (p.stderr or p.stdout or "").strip().splitlines()[-1:]
        raise SolutionError(f"装配 .atlas 失败: {tail[0] if tail else 'exit ' + str(p.returncode)}")
    if not (version.is_file() and contract.is_file()):
        raise SolutionError("装配 .atlas 不完整（缺 VERSION 或 shared/solution.md）；请重试")


def _member_entries(members: list[tuple], root: Path | None = None) -> list[dict]:
    out: list[dict] = []
    for item in members:
        name, path, kind = item[0], item[1], item[2]
        explicit_url = item[3] if len(item) > 3 else None
        rel = _safe_rel(path, f"member {name}.path")
        url = explicit_url
        if not url and root is not None:
            url = _member_url(Path(root) / rel)
        out.append({"name": name, "path": rel,
                    "url": _validate_url(url, f"member {name}.url"),
                    "assets": "member", "kind": kind or "fullstack"})
    return out


def _yaml_value(value: str) -> str:
    """清单值：含 `#` / 空白时加引号，避免被行内注释截断或丢空白。"""
    s = str(value)
    if "#" in s or any(ch.isspace() for ch in s):
        return f'"{s}"'
    return s


def _manifest_text(name: str, members: list[dict], contracts: list[dict] | None = None,
                   requirements: list[dict] | None = None,
                   definition: dict | None = None,
                   acceptance_cutover: str | None = None,
                   acceptance_cutover_review: str | None = None,
                   min_atlas: str | None = None) -> str:
    lines = [
        "# atlas solution（多仓方案层；Phase 1 = federated）",
        f"version: {2 if definition else 1}",
        f"solution: {name}",
        "mode: federated",
    ]
    if definition:
        lines += [
            "definition:",
            f"  domain: {_yaml_value(definition['domain'])}",
            f"  path: {definition['path']}",
        ]
    if acceptance_cutover:
        lines.append(f"acceptance_cutover: {acceptance_cutover}")
    if acceptance_cutover_review:
        lines.append(
            f"acceptance_cutover_review: {_yaml_value(acceptance_cutover_review)}")
    if min_atlas:
        lines.append(f"min_atlas: {_yaml_value(min_atlas)}")
    lines.append("members:")
    for m in members:
        lines += [
            f"  - name: {m['name']}",
            f"    path: {m['path']}",
        ]
        if m.get("url"):
            lines.append(f"    url: {_yaml_value(m['url'])}")
        lines += [
            "    assets: member",
            f"    kind: {m.get('kind') or 'fullstack'}",
        ]
    if contracts:
        lines.append("contracts:")
        for c in contracts:
            lines += [
                f"  - id: {c['id']}",
                f"    producer: {c['producer']}",
                f"    producer_path: {c['producer_path']}",
                f"    consumer: {c['consumer']}",
                f"    consumer_path: {c['consumer_path']}",
            ]
    else:
        lines.append("contracts: []")
    if requirements:
        lines.append("requirements:")
        for r in requirements:
            acs = r["acs"] if isinstance(r["acs"], list) else [
                a.strip() for a in re.split(r"[、,，]", str(r["acs"])) if a.strip()]
            lines += [
                f"  - id: {r['id']}",
                f"    acs: {','.join(acs)}",
                f"    member: {r['member']}",
                f"    task_slug: {r['task_slug']}",
            ]
            if r.get("requirement_root"):
                lines.append(f"    requirement_root: {_yaml_value(r['requirement_root'])}")
            if r.get("assignee"):
                lines.append(f"    assignee: {r['assignee']}")
            case_ids = r.get("case_ids") or []
            if isinstance(case_ids, str):
                case_ids = [a.strip() for a in re.split(r"[、,，]", case_ids) if a.strip()]
            if case_ids:
                lines.append(f"    case_ids: {','.join(case_ids)}")
            if r.get("cross_repo_e2e"):
                lines.append(f"    cross_repo_e2e: {r['cross_repo_e2e']}")
    return "\n".join(lines) + "\n"


_PROFILE_PLACEHOLDERS = ("<产品名>", "<app 标识>")


def _write_profile(root: Path, name: str, members: list[dict], assets_root: str) -> None:
    path = root / assets_root / "stack-profile.yaml"
    text = _solution_profile(name, members, assets_root)
    if path.exists():
        if any(p in path.read_text(encoding="utf-8", errors="replace")
               for p in _PROFILE_PLACEHOLDERS):
            path.write_text(text, encoding="utf-8")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _solution_profile(name: str, members: list[dict], assets_root: str) -> str:
    lines = [
        "# atlas solution stack-profile（Phase 1：跨仓 E2E 画像）",
        f"product: {name}",
        "origin: greenfield",
        "apps:",
    ]
    for m in members:
        lines += [
            f"  - name: {m['name']}",
            f"    path: {m['path']}",
            f"    kind: {m.get('kind') or 'fullstack'}",
            "    role: landing",
            "    stack: 由成员仓维护",
        ]
    lines += [
        "adapters:",
        "  routes: null",
        "  api: null",
        "  models: null",
        "  tests: null",
        "e2e:",
        "  runner: node-playwright",
        f"  cases_dir: {assets_root}/e2e/cases",
        f"  index: {assets_root}/e2e/e2e-index.md",
        f"  scripts_dir: {assets_root}/e2e/scripts",
        "  app_base_url: null",
        "  reset: null",
        "  node_modules: null",
    ]
    return "\n".join(lines) + "\n"


def _prd_skeletons(root: Path, name: str, assets_root: str) -> None:
    facts = _LAYOUT.facts_paths(root / assets_root)
    facts.dir.mkdir(parents=True, exist_ok=True)
    (root / assets_root / "e2e" / "cases").mkdir(parents=True, exist_ok=True)
    (root / assets_root / "e2e" / "scripts").mkdir(parents=True, exist_ok=True)
    (root / assets_root / "reviews").mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    domain_name = facts.domain("solution").name
    _write_if_missing(facts.global_file, _global_prd_skeleton(name, today, domain_name))
    _write_if_missing(facts.domain("solution"), _domain_prd_skeleton(root, name, today))
    _write_if_missing(facts.readme, f"""# 产品事实追溯总表

| 域 | 域级文件 | 模块 | 页面 | 功能数 | 规则数 | AC 数 |
|---|---|---|---|---|---|---|
| solution | {domain_name} | — | — | 0 | 0 | 0 |
""")


def _global_prd_skeleton(name: str, today: str,
                         domain_file: str = "solution-facts.md") -> str:
    """全局产品事实骨架（**现行形态**：域 slug 带反引号）。

    反引号是 `validate_facts.DOMAIN_SLUG` 认得出的形态（issue #86 / RFC-20261214-02 R2）。
    改这一行必须与 `validate_facts` 的 `extra` 判据**同批落刀**：反引号会让 `solution` 被
    识别成「已列」，而域级骨架此时已从磁盘域列表移除 ⇒ 不豁免就会报「清单多=['solution']」。
    """
    return f"""---
doc: prd-global
product: "{name}"
version: 0.1.0
date: "{today}"
status: draft
---

# {name} — 产品事实（全局）

范围形态：首建

## 五、功能架构

| 域 slug | 中文名 | 一句话职责 | 域级文件 |
|---|---|---|---|
| `solution` | 跨仓需求 | 跨仓需求与验收 | `{domain_file}` |
"""


def _global_prd_skeleton_legacy(name: str, today: str) -> str:
    """全局产品事实骨架（**旧形态**：域 slug 不带反引号）。

    beta.7 及更早版本生成的存量父仓里就是这个形态——它是真实内容，不认就等于升级即红。
    兼容期到 2027-06-30（`.atlas/deferred.json` 登记），到期连同本函数一起删除。
    """
    return _global_prd_skeleton(name, today).replace(
        "| `solution` |", "| solution |", 1)


def _global_prd_skeleton_before_rename(name: str, today: str) -> str:
    """改名前的全局骨架（`产品需求文档（全局）` + `solution-prd.md`）。"""
    return _global_prd_skeleton_legacy(name, today).replace(
        "产品事实（全局）", "产品需求文档（全局）").replace(
        "`solution-facts.md`", "`solution-prd.md`")


def _global_prd_skeleton_before_rename_bare(name: str, today: str) -> str:
    return _global_prd_skeleton_before_rename(name, today).replace(
        "| `solution` |", "| solution |", 1)


def _normalize_prd_text(text: str) -> str:
    """骨架比较用的归一化：只抹掉**非内容**差异。

    容忍：CRLF、行尾空白、连续空行、纯 HTML 注释行（markdown 里不是内容）。
    不容忍：任何正文增删改 —— 那必须转红（评审 A-6 的证伪条件 #1）。
    """
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.rstrip()
        if line.strip().startswith("<!--") and line.strip().endswith("-->"):
            continue
        lines.append(line)
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return "\n".join(lines)


def _is_prd_skeleton_text(text: str, name: str, today: str) -> bool:
    """「无实质内容」判定（RFC-20261214-02 R1 / 评审 A-6、B-12）。

    判据 = 归一化后等于任一已知骨架形态，且不含任何 FN / R / AC 编号。
    不用「逐字节相等」——那会让改 `status`、去尾空格、CRLF 差异整块失豁免；
    但**正文任何增删改都会转红**，不是「只要没编号就算骨架」的橡皮图章。
    """
    if _FN_RE.search(text) or _AC_RE.search(text) or _RULE_RE.search(text):
        return False
    norm = _normalize_prd_text(text)
    return any(norm == _normalize_prd_text(skeleton)
               for skeleton in (_global_prd_skeleton(name, today),
                                _global_prd_skeleton_legacy(name, today),
                                _global_prd_skeleton_before_rename(name, today),
                                _global_prd_skeleton_before_rename_bare(name, today)))


_FN_RE = re.compile(r"`?FN-[A-Z0-9-]+-\d+`?")
_AC_RE = re.compile(r"`?AC-[A-Z0-9-]+-\d+`?")
_RULE_RE = re.compile(r"`?[A-Z0-9-]+-R-\d+`?")


def _global_prd_is_skeleton(text: str, name: str, today: str) -> bool:
    """全局 `prd.md` 是否仍是无实质内容的开户骨架（现行形态或旧形态都认）。"""
    return _is_prd_skeleton_text(text, name, today)


def _domain_prd_skeleton_from_template(template: Path, name: str, today: str) -> str:
    text = template.read_text(encoding="utf-8") if template.is_file() else ""
    text = text.replace('domain: "[必填：domain-slug，如 dubbing-config]"',
                        'domain: "solution"')
    text = text.replace('domain_name: "[必填：中文名]"',
                        f'domain_name: "{name} 跨仓需求"')
    text = text.replace('domain_code: "[必填：ID 前缀，如 DUBBING-CONFIG，用于 FN-/R-/AC- 编号]"',
                        'domain_code: "SOLUTION"')
    return text.replace('date: "[必填：YYYY-MM-DD]"', f'date: "{today}"')


def _domain_prd_skeleton_variants(root: Path, name: str, today: str) -> list[str]:
    """新模板 + 改名前的存量模板（无 skeleton_sha256 的旧锁复算用）。"""
    paths = [root / ".atlas" / "templates" / "facts" / "domain.md",
             root / ".atlas" / "templates" / "facts" / "domain-legacy.template",
             Path(__file__).resolve().parents[1] / "templates" / "facts" / "domain.md",
             Path(__file__).resolve().parents[1] / "templates" / "facts" / "domain-legacy.template"]
    out: list[str] = []
    for path in paths:
        if path.is_file():
            out.append(_domain_prd_skeleton_from_template(path, name, today))
    return out or [""]


def _domain_prd_skeleton(root: Path, name: str, today: str) -> str:
    template = root / ".atlas" / "templates" / "facts" / "domain.md"
    if not template.is_file():
        template = Path(__file__).resolve().parents[1] / "templates" / "facts" / "domain.md"
    return _domain_prd_skeleton_from_template(template, name, today)


def init_solution(root: Path, name: str, members: list[tuple],
                  assets_root: str = "product", install: bool = True,
                  contracts: list[dict] | None = None,
                  requirements: list[dict] | None = None,
                  cutover: str | None = None,
                  anchor_review: str | None = None) -> Path:
    root = Path(root).resolve()
    if manifest_path(root).exists():
        raise SolutionError(f"{MANIFEST_NAME} 已存在：{manifest_path(root)}")
    # RFC §5.2 第 8 条 / V-18：三级来源全缺时无法判断自己是 0.3.x 还是 0.4.0，
    # init 要写清单且不可回退 ⇒ fail-closed（exit 2），**不得默认写 v1**。
    reader = reader_version(root)
    if not reader:
        raise SolutionError(
            reader_version_unknown_hint(root)
            + "\n  无法判断当前工具是 0.3.x 还是 0.4.0 ⇒ init 不写任何文件（fail-closed）。"
              "\n  修复：重建 .atlas（install.py --update）或重装 Atlas 后重试。")
    # 0.4.0 起新仓直接写 v2 + definition（v9 阻断：写 v1 会被版本门 {2} 立刻自拒，
    # 而 0.4.0 不注册 migrate，新仓无从就地补）。
    manifest_version = SCHEMA_VERSION if semver_lt(reader, (0, 4, 0)) else 2
    name = _validate_name(name, "solution 名称")
    entries = _member_entries(members, root)
    if not entries:
        raise SolutionError("Phase 1 至少需要一个成员仓（--member name=path）")
    # 写清单前硬拒绝：成员已被父仓跟踪（含 gitlink）时不进入 solution 模型。
    _assert_members_untracked(root, entries)
    # atlas.config.yaml 是资产根的单一来源；已存在时不得用 CLI 默认值覆盖。
    effective_assets = validate_assets_root(
        root, _assets_root(root) if (root / CONFIG_NAME).is_file() else assets_root, lexical=False)
    pre_conflicts = _LAYOUT.facts_paths(root / effective_assets).conflicts()
    if pre_conflicts:
        raise SolutionError("产品事实落点冲突：" + "；".join(pre_conflicts))
    definition = None
    min_atlas = None
    # v1 不写 acceptance_cutover（v18：缺省只给 migration_required WARN）；
    # v2 才走 `resolve_cutover`（默认值 / --anchor-review / 上限）。
    if manifest_version != 2:
        # 显式给了就必须有反馈：v1 清单没有 `acceptance_cutover` / `_review` 字段，
        # 静默丢弃会让「超上限会拒、写进去却沉默」两种行为并存。
        if (cutover or "").strip():
            raise SolutionError(
                f"`--cutover` 需要 0.4.0 清单（v2）；当前读者 {reader} 只能写 v1 清单，"
                "acceptance_cutover 无处落盘（拒绝静默忽略）。"
                "请升级到 0.4.0 后重试 init，或升级后用 "
                "`atlas solution migrate --to 2 --cutover <YYYY-MM-DD>` 补写。")
        if (anchor_review or "").strip():
            raise SolutionError(
                f"`--anchor-review` 需要 0.4.0 清单（v2）；当前读者 {reader} 只能写 v1 清单，"
                "acceptance_cutover_review 无处落盘（拒绝静默忽略）。"
                "请升级到 0.4.0 后重试 init。")
        cutover = None
        anchor_review = None
    else:
        # 路径由 init 固定（`_prd_skeletons` 会写出），不接受 --definition-path（D-14）。
        fp = _LAYOUT.facts_paths(root / effective_assets)
        rel = fp.domain("solution").relative_to(root).as_posix()
        definition = {"domain": _prd_domain(root / rel) or "solution", "path": rel}
        # 写侧形态门先于任何落盘：坏 review 值与 v1 下 `--cutover` 同形（exit 2、零文件）。
        anchor_review = validate_anchor_review(anchor_review)
        cutover = resolve_cutover(cutover, anchor_review)
        min_atlas = MIN_ATLAS_FOR_V2
    # `--anchor-review` 给了就必须落盘（v2 才有该字段；v1 上面已经拒绝）。
    cutover_review = (anchor_review or "").strip() or None
    validate_manifest({
        "version": manifest_version,
        "definition": definition,
        "acceptance_cutover": cutover,
        "acceptance_cutover_review": cutover_review,
        "min_atlas": min_atlas,
        "solution": name,
        "mode": "federated",
        "members": entries,
        "contracts": contracts or [],
        "requirements": requirements or [],
        "requirements_present": bool(requirements),
        "unknown": [],
    }, root, phase1=True, init_assets_root=effective_assets)
    if install:
        _install_atlas(root, effective_assets)
    _write_config(root, effective_assets)
    _write_profile(root, name, entries, effective_assets)
    _prd_skeletons(root, name, effective_assets)
    # 清单最后原子落盘：前面的 profile/PRD 中途失败时不留“已初始化”假象，
    # 重跑不会被 manifest 存在检查挡住。
    path = manifest_path(root)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(_manifest_text(name, entries, contracts, requirements,
                                  definition=definition,
                                  acceptance_cutover=cutover,
                                  acceptance_cutover_review=cutover_review,
                                  min_atlas=min_atlas), encoding="utf-8")
    tmp.replace(path)
    # 成员齐全且不在 detached HEAD 时立即写入首版锁：
    # init 即钉住一组可复现版本；成员尚未 clone 时暂不写，避免 head=None 的“假锁”。
    data = load_manifest(root)
    states = [member_state(root, m) for m in data["members"]]
    if all(s["git"] and s.get("head") and s.get("branch") not in (None, "HEAD") for s in states):
        write_lock(root, data)
    return path


def _single_prd_path(root: Path, assets_root: str) -> str:
    facts = _LAYOUT.facts_paths(Path(root) / assets_root)
    cands = [p for p in facts.domains() if p.name != facts.global_file.name]
    if not cands:
        raise SolutionError(
            f"未找到域级产品事实（{assets_root}/{facts.dir.name}/*{facts.suffix}）；无法补 definition")
    if len(cands) > 1:
        raise SolutionError(
            "发现多个域级产品事实，无法确定唯一源：" + "、".join(p.name for p in cands)
            + "；请用 --definition-path 指定其中一个")
    return cands[0].relative_to(root).as_posix()


def _prd_domain(path: Path) -> str:
    path = Path(path)
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SolutionError(f"无法以 UTF-8 读取 {path}: {exc}") from exc
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return ""
    hit = re.search(r"^domain:\s*(.+?)\s*$", m.group(1), re.M)
    return str(_scalar(hit.group(1)) or "").strip() if hit else ""


def _migrated_manifest_text(text: str, definition: dict | None,
                            scalars: dict[str, str]) -> str:
    """行级补缺：只在缺字段时插入，已有内容逐行保留（不改注释 / 顺序）。"""
    block: list[str] = []
    if definition:
        block += ["definition:",
                  f"  domain: {_yaml_value(definition['domain'])}",
                  f"  path: {definition['path']}"]
    block += [f"{k}: {v}" for k, v in scalars.items()]
    out: list[str] = []
    inserted_at_definition = False
    skip_children = False
    for ln in text.splitlines():
        top = bool(ln) and not ln.startswith((" ", "\t"))
        if skip_children and not top:
            continue
        skip_children = False
        if top and ln.strip().startswith("version:"):
            comment = ""
            if "#" in ln:
                comment = "  " + ln[ln.index("#"):].rstrip()
            out.append(f"version: 2{comment}")
            continue
        if definition and top and (
            ln.strip() == "definition:" or ln.strip().startswith("definition: null")
        ):
            out.extend(block)
            inserted_at_definition = True
            skip_children = True
            continue
        out.append(ln)
    if block and not inserted_at_definition:
        idx = next((i for i, ln in enumerate(out)
                    if ln.strip().startswith("mode:")
                    and not ln.startswith((" ", "\t"))), None)
        if idx is None:
            out.extend(block)
        else:
            out[idx + 1:idx + 1] = block
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def _prd_front_matter_patch(path: Path, additions: dict[str, str]) -> tuple[str, list[str]]:
    """算出打了补丁的 PRD 全文（**不落盘**）：供 migrate 先校验、后统一写盘。

    失败（不可读 / 非 UTF-8 / 缺 front matter）一律 `SolutionError`，调用方据此保证
    磁盘零变化——以前的顺序是「先写清单、再读 PRD」，PRD 非 UTF-8 时清单已经被改。
    """
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise SolutionError(f"无法读取 {path}: {exc}") from exc
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SolutionError(f"{path} 不是 UTF-8（{exc}）；未写入任何文件") from exc
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if m is None:
        raise SolutionError(f"{path} 缺 front matter（`---` 包裹的头部）；未写入任何文件")
    fm = _front_matter_of(text)
    todo = {k: v for k, v in additions.items() if not fm.get(k)}
    if not todo:
        return text, []
    block = "\n".join(f"{k}: {v}" for k, v in todo.items())
    return text[:m.end(1)] + "\n" + block + text[m.end(1):], list(todo)


def _patch_prd_front_matter(path: Path, additions: dict[str, str]) -> list[str]:
    """PRD front matter 只补缺（migrate 用）：已有键一律不动，无 front matter 不造。"""
    if not path.is_file() or not additions:
        return []
    new_text, todo = _prd_front_matter_patch(path, additions)
    if todo:
        path.write_text(new_text, encoding="utf-8")
    return todo


def migrate_manifest(root: Path, to: int = 2,
                     definition_path: str | None = None,
                     cutover: str | None = None,
                     anchor_review: str | None = None) -> dict:
    """B-0：清单 v1→v2（只补缺，不覆盖已有字段，不自动 lock）。

    `--cutover` 与 `init` 共用 `resolve_cutover`（默认 `ACCEPTANCE_CUTOVER_DEFAULT`，
    往后推需 `--anchor-review` 且不超过默认 + 90 天）。
    """
    root = Path(root).resolve()
    if to != 2:
        raise SolutionError("B-0 只支持 --to 2")
    # 写侧形态门先于任何落盘（坏值与 `init` 同形：exit 2、磁盘零变化）。
    anchor_review = validate_anchor_review(anchor_review)
    path = manifest_path(root)
    if not path.is_file():
        raise SolutionError(f"缺少 {MANIFEST_NAME}；先执行 atlas solution init/adopt")
    text = path.read_text(encoding="utf-8")
    data = parse_manifest_text(text)
    version = _manifest_version(data.get("version"))
    definition = data.get("definition") or None
    added: list[str] = []
    if definition is None:
        chosen = (definition_path or "").strip() or _single_prd_path(root, _assets_root(root))
        chosen = _definition_path(_assets_root(root), chosen)
        if not (root / chosen).is_file():
            raise SolutionError(
                f"--definition-path 指向的文件不存在: {chosen}；未写入任何文件")
        domain = _prd_domain(root / chosen) or str(data.get("solution") or "").strip()
        definition = {"domain": domain, "path": chosen}
        added.append("definition")
    else:
        if definition_path and definition_path.strip() != (definition.get("path") or ""):
            raise SolutionError("清单已有 definition.path；migrate 只补缺，不覆盖已有字段")
        _manifest_definition(definition, _assets_root(root))
    scalars: dict[str, str] = {}
    resolved_cutover = resolve_cutover(cutover, anchor_review)
    existing_cutover = str(data.get("acceptance_cutover") or "").strip()
    if existing_cutover and (cutover or "").strip() and existing_cutover != resolved_cutover:
        raise SolutionError(
            f"清单已有 acceptance_cutover={existing_cutover}，与 --cutover "
            f"{resolved_cutover} 不同；migrate 只补缺，不覆盖已有字段"
            "（要改切点请手改清单后重跑 lock --update）")
    if not existing_cutover:
        scalars["acceptance_cutover"] = resolved_cutover
        added.append("acceptance_cutover")
    # 切点评审号：显式给了就必须落盘（不许静默丢弃），已有不同值则拒绝覆盖。
    review = (anchor_review or "").strip() or None
    existing_review = str(data.get("acceptance_cutover_review") or "").strip()
    if existing_review and review and existing_review != review:
        raise SolutionError(
            f"清单已有 acceptance_cutover_review={existing_review}，与 --anchor-review "
            f"{review} 不同；migrate 只补缺，不覆盖已有字段"
            "（要改评审号请手改清单后重跑 lock --update）")
    if review and not existing_review:
        scalars["acceptance_cutover_review"] = review
        added.append("acceptance_cutover_review")
    if not data.get("min_atlas"):
        scalars["min_atlas"] = MIN_ATLAS_FOR_V2
        added.append("min_atlas")
    new_text = _migrated_manifest_text(
        text, definition if "definition" in added else None, scalars)
    changed = new_text != text
    # PRD front matter 同步补 prd_version / prd_schema（§5.2 第 6/10 条）：
    # 已有值一律不动；这是 migrate 的第二类「补缺」，与清单分开统计。
    # `prd_schema` 补**受支持档位**（只支持 2，补 1 等于写出一个会被 `prd_schema_too_low`
    # 判红的值）；证据列是否齐全由 check 另判。
    # **先算两份新内容并校验（UTF-8 / front matter 形态），再一起落盘**：
    # 旧实现先 replace 清单再读 PRD，PRD 非 UTF-8 会 exit 2 而清单已被改。
    prd_text: str | None = None
    prd_added: list[str] = []
    if definition:
        prd_path = root / definition["path"]
        prd_text, prd_added = _prd_front_matter_patch(
            prd_path, {"prd_version": "1", "prd_schema": str(PRD_SCHEMA_VERSION)})
    if changed:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(new_text, encoding="utf-8")
        tmp.replace(path)
    if prd_added and definition:
        (root / definition["path"]).write_text(prd_text, encoding="utf-8")
    return {"manifest": str(path), "from": version, "to": 2,
            "acceptance_cutover": resolved_cutover,
            "added": added + prd_added, "changed": changed or bool(prd_added)}


def card_tracking_commands(root: Path, data: dict) -> list[str]:
    """`migrate --check-members`：逐成员按实际路径打印卡片 git add -f 命令。"""
    root = Path(root).resolve()
    out: list[str] = []
    for m in data["members"]:
        base = root / m["path"]
        tasks = base / ".atlas" / "tasks"
        cards: list[Path] = []
        if tasks.is_dir():
            cards += sorted(p for p in tasks.iterdir() if p.is_dir() and p.name != "archive")
            archive = tasks / "archive"
            if archive.is_dir():
                cards += sorted(p for p in archive.glob("*/*") if p.is_dir())
        for card in cards:
            files = [card / n for n in ("prd.md", "solution.md") if (card / n).is_file()]
            if files:
                rels = " ".join(shlex.quote(p.relative_to(base).as_posix()) for p in files)
                out.append(f"git -C {shlex.quote(m['path'])} add -f {rels}")
    return out


def detect_members(root: Path) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for child in sorted(Path(root).iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if not _is_git(child):
            continue
        if _has_atlas_assets(child):
            out.append((child.name, child.name, "fullstack"))
    return out


def adopt_solution(root: Path, name: str, members: list[tuple[str, str, str]] | None = None,
                   assets_root: str = "product", install: bool = True) -> tuple[Path, list[dict]]:
    root = Path(root).resolve()
    entries = _member_entries(members or detect_members(root), root)
    if not entries:
        raise SolutionError(
            "未检测到带 Atlas 资产的成员仓（仅自动识别直属子目录中的 Git 仓）。"
            "推荐在各成员仓运行 atlas init，再回父仓运行 atlas solution adopt。"
            "也可用 --member name=path 显式指定；未初始化的成员会持续 WARN。"
            "当前仅支持成员各自持有资产（federated），不支持父仓统一持有（unified）。")
    path = init_solution(root, name, [(m["name"], m["path"], m.get("kind", "fullstack"))
                                      for m in entries],
                         assets_root=assets_root, install=install)
    return path, load_manifest(root)["members"]


def render_adopt_epilogue(root: Path, name: str, members: list[dict]) -> list[str]:
    """`adopt` / `init` 成功后的交尾（RFC-20261214-02 R6a / issue #86 缺陷 3）。

    与单仓 `atlas init` 的交尾同形：告诉人和 agent「谁持有什么、哪些提醒是预期的、
    下一步敲什么」。文案单源在 `shared/solution.md` §3，这里只渲染。
    """
    fp = _LAYOUT.facts_paths(Path(root) / _assets_root(Path(root)))
    definition_rel = fp.domain("solution").relative_to(root).as_posix()
    lines = [
        "",
        f"多仓玩法（solution「{name}」，Phase 1 = federated）：",
        "  · 父仓持有：atlas.solution.yaml / 锁 / 父级产品事实（定义源 + 全局）/ 跨仓 E2E / 成员清单",
        "  · 各成员持有：自己的产品事实、结构事实、E2E；成员目录保持 untracked",
        "  · 预期提醒：「未装线束」= 成员还没跑 atlas init；"
        "「已装线束·未开户」= 装了但还没开户——两者都不是错误",
        "下一步：",
        "  1) 各成员仓：atlas init（已有 Atlas 资产的仓跳过），再对 Agent 说「接入 Atlas 工作流」完成开户",
        f"  2) 父仓：填写 {definition_rel}（定义源）后运行 atlas solution lock --update",
        "  3) 父仓：atlas solution check 复查；成员 " + "、".join(
            str(m.get("name") or "") for m in members) + " 的提醒应逐条收敛",
        # 路径要给**可解析**的形态（评审 B-2 / A-7）：`docs/` 不进装配面，
        # 采纳仓 cwd 下没有这个文件；指到包内实际位置才读得到。
        f"完整玩法见 {_TOOL_PACKAGE_ROOT / 'docs' / 'guide' / 'solution.md'}"
        "（README 场景 E 与 quick-start 场景 F 均有入口）。",
    ]
    return lines


# ---------------------------------------------------------------- status / check

def status(root: Path) -> dict:
    root = Path(root).resolve()
    data = load_manifest(root)
    states = [member_state(root, m) for m in data["members"]]
    lock = read_lock(root)
    for s in states:
        prev = _lock_member(lock, s["name"])
        s["locked_head"] = (prev or {}).get("head")
        s["head_drift"] = bool(prev and prev.get("head")
                               and prev.get("head") != s.get("head"))
        s["dirty_count"] = len(s["dirty"]) if isinstance(s.get("dirty"), list) else None
    return {
        "solution": data["solution"],
        "mode": data["mode"],
        "members": states,
        "lock": {
            "present": lock is not None,
            "locked_at": (lock or {}).get("locked_at"),
        },
        "contracts": contract_states(root, data),
    }


def _lock_member(lock: dict | None, name: str) -> dict | None:
    for m in (lock or {}).get("members") or []:
        if m.get("name") == name:
            return m
    return None


def _lock_contract(lock: dict | None, cid: str) -> dict | None:
    for c in (lock or {}).get("contracts") or []:
        if c.get("id") == cid:
            return c
    return None


def _check_acceptance_cutover(data: dict, lock: dict | None, add) -> None:
    """清单 / 锁的 `acceptance_cutover` 一致性（RFC v18）。

    刷新标记统一为 `definition.commit != null`（不再引用 `acceptance_cutover.commit`）：
    - `commit == null`：`init` 首锁刻意不写 cutover，两侧皆空是合法 pending 态；
    - `commit != null` 后：任一侧缺失 / 两侧皆空 ⇒ `acceptance_cutover_missing` FAIL；
      两侧有值但不等 ⇒ `acceptance_cutover_mismatch` FAIL；
    - 清单 v1 缺省只给 `migration_required` WARN（v1 本就没有这个字段）。
    """
    manifest_value = data.get("acceptance_cutover")
    lock_value = (lock or {}).get("acceptance_cutover")
    if lock is None:
        if data.get("version") == 1 and not manifest_value:
            add("验收切点", "WARN",
                "migration_required: 清单 v1 未声明 acceptance_cutover；"
                "用 0.3.x 跑 migrate --to 2 时会补默认值")
        return
    locked_def = lock.get("definition")
    refreshed = isinstance(locked_def, dict) and bool(locked_def.get("commit"))
    if not refreshed:
        if data.get("version") == 1 and not manifest_value:
            add("验收切点", "WARN",
                "migration_required: 清单 v1 未声明 acceptance_cutover；"
                "用 0.3.x 跑 migrate --to 2 时会补默认值")
        elif not manifest_value and not lock_value:
            add("验收切点", "PASS",
                "pending：定义源首次刷新前（definition.commit == null），两侧皆空合法")
        return
    if manifest_value and lock_value:
        if manifest_value == lock_value:
            add("验收切点", "PASS",
                f"acceptance_cutover={manifest_value}（清单与锁一致）")
        else:
            add("验收切点", "FAIL",
                f"acceptance_cutover_mismatch: 清单 {manifest_value!r} 与锁 "
                f"{lock_value!r} 不一致；手改清单后需重跑 lock --update 并提交锁")
        return
    sides = []
    if not manifest_value:
        sides.append("清单")
    if not lock_value:
        sides.append("锁")
    if not manifest_value and not lock_value:
        detail = "清单与锁两侧均为空"
    else:
        detail = f"{'/'.join(sides)}侧缺失（清单 {manifest_value!r} / 锁 {lock_value!r}）"
    add("验收切点", "FAIL",
        f"acceptance_cutover_missing: 已首次刷新（definition.commit != null）但{detail}；"
        "补齐后重跑 lock --update 并提交锁")


# ---------------------------------------------------------------- B-0 ⓪ 层 + 纯函数
# RFC-20261111-03 §1.1.3 ⑦ / §3.2 ⓪-0、⓪-1 / §5.2 码表。这三个名字是 B-0 的完成判据
# （§6 第 3 条），也是「两处各写一套即视为未实现」的唯一探针。

LOCK_PATH = LOCK_NAME
ABSENT = "absent"
BLOB = "blob"
NON_BLOB = "non_blob"


class LockParseError(Exception):
    """当前锁解析失败 ⇒ ⓪-0 `lock_unparsable`（exit 1、短路）。"""


class LockHistoryUnparsable(Exception):
    """历史锁版本解析失败 ⇒ ⓪-1 `lock_history_unparsable`（exit 1、短路）。"""

    def __init__(self, commit: str, reason):
        self.commit = commit
        self.reason = reason
        super().__init__(f"{commit}: {reason}")


class ChainUnverifiable(Exception):
    """对象本地不可读 / git 层失败 ⇒ `chain_unverifiable`（exit 1）。"""


class PrefixError(NamedTuple):
    """`check_history_prefix` 的 `Err(code, detail)`。"""

    code: str
    detail: dict


def path_at(root: Path, commit: str, path: str = LOCK_PATH, *,
            current: bool = False) -> tuple[str, str | None]:
    """唯一路径探针（§1.1.3 ⑦ `path_at`）：三态 `absent` / `blob` / `non_blob`。

    判序固定：① `cat-file -e <commit>` 非零 ⇒ 提交对象本地不可读 ⇒ `ChainUnverifiable`
    （与路径判定**不共用 rc**）；② `cat-file -t <commit>:<path>` 非零且 stderr 含
    `does not exist` ⇒ `absent`（**唯一能被 `fetch` 映射成 `None` 的状态**）；
    ③ type 非 `blob` 或 `ls-tree` mode 为 `120000` ⇒ `non_blob`（tree / gitlink / symlink）。

    `non_blob` 一律抛：历史侧 `LockHistoryUnparsable`、当前侧 `LockParseError`——
    不得静默当「无此路径」跳过。`absent` 返回 `(ABSENT, None)`。
    """
    rc, _, _ = _git(root, "cat-file", "-e", commit)
    if rc != 0:
        raise ChainUnverifiable(f"commit object missing: {commit}")
    rc, out, err = _git(root, "cat-file", "-t", f"{commit}:{path}")
    if rc != 0:
        if "does not exist" in (err or ""):
            return ABSENT, None
        return _non_blob(commit, path, f"cat-file -t failed: {(err or '').strip()}",
                         current)
    kind = (out or "").strip()
    if kind != "blob":
        return _non_blob(commit, path, f"type={kind or '?'}", current)
    rc, tree, _ = _git(root, "ls-tree", "-z", commit, "--", path)
    mode = ""
    if rc == 0 and tree:
        mode = tree.split("\0", 1)[0].split(" ", 1)[0]
    if mode == "120000":
        return _non_blob(commit, path, "mode=120000 (symlink)", current)
    rc, text, err = _git(root, "show", f"{commit}:{path}")
    if rc != 0:
        return _non_blob(commit, path, f"show failed: {(err or '').strip()}", current)
    return BLOB, text


def _non_blob(commit: str, path: str, reason: str, current: bool):
    detail = f"non_blob {path} at {commit[:12]}: {reason}"
    if current:
        raise LockParseError(detail)
    raise LockHistoryUnparsable(commit, detail)


def _lock_history_commits(root: Path, path: str = LOCK_PATH) -> list[str]:
    """`git log -m --full-history --reverse` 的提交序列；`git log` 本身失败 ⇒ 链不可验。"""
    rc, out, err = _git(root, "log", "-m", "--full-history", "--reverse",
                        "--format=%H", "HEAD", "--", path)
    if rc != 0:
        raise ChainUnverifiable(f"git log failed: {(err or '').strip()}")
    seen: set[str] = set()
    commits: list[str] = []
    for c in out.split():
        if c not in seen:
            seen.add(c)
            commits.append(c)
    return commits


def _history_fetch(root: Path, path: str = LOCK_PATH):
    """`build_lock_versions` 的真实 `fetch`：只经 `path_at`（与 ⓪-1 同一探针）。"""

    def fetch(commit: str) -> str | None:
        state, text = path_at(root, commit, path)
        return text if state == BLOB else None

    return fetch


def iter_lock_history(root: Path, path: str = LOCK_PATH):
    """⓪-1 / `UH` 根集循环的唯一历史读取入口：逐提交走 `path_at`，`absent` 跳过。"""
    for commit in _lock_history_commits(root, path):
        state, text = path_at(root, commit, path)
        if state == ABSENT:
            continue
        yield commit, text


def historical_roots(root: Path) -> tuple[list[str], bool]:
    """`UH`：锁文件 HEAD 可达历史版本的根并集（§1.1.3 第 2 条 ①）。

    返回 `(roots, had_field)`。**v1 版本一律不贡献根**；`schema_version == 2`
    且该版本有 `assets_root_history` ⇒ 取每个元素 `.root`。解析失败由
    `_layer0_lock` 先行短路（本函数不再捕获，失败即上抛）。
    """
    roots: list[str] = []
    had_field = False
    for _commit, text in iter_lock_history(root):
        doc = load_lock_strict(root, text, current=False)
        if doc.get("schema_version") == 1:
            continue
        history = doc.get("assets_root_history")
        if history is None:
            continue
        had_field = True
        for item in history:
            root_value = item.get("root")
            if isinstance(root_value, str) and root_value not in roots:
                roots.append(root_value)
    return roots, had_field


def _check_roots(root: Path, lock: dict | None, data: dict, add,
                 errors: list[dict]) -> None:
    """⓪-2 / ⓪-3 / ⓪-4（§3.2 前置断言）。

    `lock is None` 时（`lock_missing`）只跳过 ⓪-0 与两条根断言。
    """
    def fail(code: str, message: str, path: str = LOCK_NAME):
        add("资产根", "FAIL", message)
        errors.append({"code": code, "message": message, "path": path})

    try:
        roots, had_field = historical_roots(root)
    except (ChainUnverifiable, LockHistoryUnparsable):
        return  # ⓪-1 已登记并短路
    if lock is None:
        return
    anchors = lock.get("seal_anchors")
    if lock.get("schema_version") == 1 and isinstance(anchors, dict) and anchors:
        fail("lock_v1_with_seals", "lock_v1_with_seals: v1 锁不得有 seal_anchors")
        return
    history = lock.get("assets_root_history")
    layout = lock.get("layout_assets_root")
    if history is None and layout is None:
        if had_field:
            fail("assets_root_history_rewritten",
                 "assets_root_history_rewritten: 历史版本有根字段，当前锁缺失")
        else:
            add("资产根", "WARN",
                "assets_root_history_absent: 锁内没有资产根历史（无历史可判）")
        return
    if not isinstance(history, list) or not history:
        return  # ⓪-0 已吸收
    values = [item.get("root") for item in history if isinstance(item, dict)]
    if layout != values[-1]:
        fail("assets_root_history_rewritten",
             "assets_root_history_rewritten: layout_assets_root != history[-1].root")
        return
    try:
        validate_assets_root(root, values[-1], lexical=False)
    except SolutionError as exc:
        fail("assets_root_history_rewritten",
             f"assets_root_history_rewritten: 当前根不是可用目录（{exc}）")
        return
    if len(set(values)) != len(values):
        fail("assets_root_history_rewritten",
             "assets_root_history_rewritten: history 元素 .root 重复")
        return
    missing_roots = [item for item in roots if item not in values]
    if missing_roots:
        fail("assets_root_history_rewritten",
             "assets_root_history_rewritten: 当前 history 缺历史根 "
             + "、".join(missing_roots))
        return
    # ⓪-4：config 现值必须 ∈ 当前 history
    config = Path(root) / CONFIG_NAME
    if not config.is_file():
        fail("assets_root_changed", "assets_root_changed: atlas.config.yaml 缺失")
        return
    current = _assets_root(root)
    if current not in values:
        fail("assets_root_changed",
             f"assets_root_changed: config assets_root={current} 不在锁历史根集合内")


def _entries_of_lock_text(text: str) -> list[dict]:
    """取 `seal_anchors.exemption_start_history[]`，四边界容错（均不抛异常）。

    缺键 / `seal_anchors` 为 `null` 或非 dict / `exemption_start_history` 为 `null`
    或非 list ⇒ `[]`。
    """
    try:
        doc = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise LockHistoryUnparsable("<worktree>", f"invalid JSON: {exc}")
    if not isinstance(doc, dict):
        return []
    anchors = doc.get("seal_anchors")
    if not isinstance(anchors, dict):
        return []
    hist = anchors.get("exemption_start_history")
    if not isinstance(hist, list):
        return []
    return list(hist)


def build_lock_versions(commits: list[str], fetch, worktree: str | None,
                        head_has_path: bool) -> list[list[dict]]:
    """版本序列构造（§1.1.3 ⑦ 数组 C）：零 git 依赖，`fetch` 注入。

    - `fetch(commit)` 返回该提交的锁原文，`None` ⇒ 该提交**没有该路径**（删除提交 /
      浅边界外）⇒ 跳过、**不记 `[]`**；
    - 工作树层：仅当 `head_has_path` 且 HEAD 确有该路径、工作树原文存在且与 HEAD
      不同 ⇒ 追加最后一版；HEAD 无该路径或被 `rm` ⇒ 不追加（`versions` 保持 `[]`）；
    - `-m` 多父重复按 `%H` 去重是构造层清理，不产生判据。
    """
    versions: list[list[dict]] = []
    seen: set[str] = set()
    for commit in commits:
        if commit in seen:
            continue
        seen.add(commit)
        text = fetch(commit)
        if text is None:
            continue
        versions.append(_entries_of_lock_text(text))
    head_text = fetch(commits[-1]) if commits else None
    if (head_has_path and head_text is not None and worktree is not None
            and worktree != head_text):
        versions.append(_entries_of_lock_text(worktree))
    return versions


def check_history_prefix(versions: list[list[dict]]) -> PrefixError | None:
    """前缀单调判据（§1.1.3 ⑦，T-33）：`Ok` ⇒ `None`。

    只判**紧邻前一版本**：`versions[i-1]` 必须是 `versions[i]` 的前缀，且相邻至多
    新增一项（`[]` 是零项前缀、语义单向：`[] → [x]` 合法，`[x] → []` 判红）。
    """
    for index in range(1, len(versions)):
        prev, cur = versions[index - 1], versions[index]
        if cur[:len(prev)] != prev:
            return PrefixError("exemption_start_history_broken",
                               {"kind": "not_prefix", "index": index})
        if len(cur) - len(prev) > 1:
            return PrefixError("exemption_start_history_broken",
                               {"kind": "multiple_appended", "index": index})
    return None


def _lock_err(current: bool, message: str) -> Exception:
    return LockParseError(message) if current else \
        LockHistoryUnparsable("<history>", message)


def load_lock_strict(root: Path, text: str, *, current: bool) -> dict:
    """当前锁与历史锁共用的唯一解析器（§1.1.3，词法层也只有这一处）。

    `current=True`：`members` / `contracts` 必须齐备，元素 `.root` 过 lexical；
    失败 ⇒ `LockParseError`（⓪-0）。`current=False`：只校验「存在则类型正确」，
    失败 ⇒ `LockHistoryUnparsable`（⓪-1）。`assets_root_history` 出现时必须是
    非空 list-of-dict（`[]` 是解析失败，不是「无历史」）。
    """
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise _lock_err(current, f"invalid JSON: {exc}")
    if not isinstance(doc, dict):
        raise _lock_err(current, "lock is not a JSON object")
    sv = doc.get("schema_version")
    if type(sv) is not int or isinstance(sv, bool) or sv not in (1, 2):
        raise _lock_err(current, f"schema_version={sv!r}")
    for key in ("members", "contracts"):
        if current and key not in doc:
            raise LockParseError(f"{key} missing in current lock")
        val = doc.get(key, [])
        if not isinstance(val, list) or any(not isinstance(x, dict) for x in val):
            raise _lock_err(current, f"{key} is not list-of-dict")
    if "assets_root_history" in doc:
        hist = doc["assets_root_history"]
        if not isinstance(hist, list) or not hist:
            raise _lock_err(current, "assets_root_history is not a non-empty list")
        for i, el in enumerate(hist):
            if not isinstance(el, dict):
                raise _lock_err(current, f"assets_root_history[{i}] is not an object")
            root_value = el.get("root")
            if (not isinstance(root_value, str) or not root_value
                    or root_value != root_value.strip()):
                raise _lock_err(
                    current, f"assets_root_history[{i}].root={root_value!r}")
            try:
                _LAYOUT.validate_value(Path(root), "assets_root", root_value,
                                       lexical=True)
            except Exception:  # noqa: BLE001 - LayoutError 不导出，统一按词法失败
                raise _lock_err(
                    current,
                    f"assets_root_history[{i}].root={root_value!r} rejected by lexical")
    if "layout_assets_root" in doc and not isinstance(doc["layout_assets_root"], str):
        raise _lock_err(current, "layout_assets_root is not a string")
    return doc


def _check_review_reused(data: dict, lock: dict | None, add, errors: list) -> None:
    """S-54-B0：同一 REVIEW-ID 跨两个决策类别复用 ⇒ `review_reused` FAIL。

    类别一：`assets_root_history[].review`（改根决策）；类别二：
    清单 `acceptance_cutover_review`（改切点决策）。同类别内重复不算
    （同一决策链可能追加多项），只有「改根且改切点共用同一个评审号」才拦。
    不依赖 C 批的 `lock --update --assets-root`：只用清单与首锁字段构造。
    """
    review = str(data.get("acceptance_cutover_review") or "").strip()
    if not review:
        return
    history = (lock or {}).get("assets_root_history") or []
    if not isinstance(history, list):
        return
    reused = [f"assets_root_history[{i}]" for i, item in enumerate(history)
              if isinstance(item, dict)
              and str(item.get("review") or "").strip() == review]
    if not reused:
        add("评审号复用", "PASS", "改根评审号与验收切点评审号不重复")
        return
    detail = (f"review_reused: {review} 同时出现在 {', '.join(reused)}（改根决策）与 "
              "清单 acceptance_cutover_review（改切点决策）；两个决策类别不得共用"
              "同一评审号，换一个 REVIEW-ID 后重跑 lock --update")
    add("评审号复用", "FAIL", detail)
    errors.append({"code": "review_reused", "message": detail, "path": MANIFEST_NAME})


_DIGEST_FIELDS = ("requirements_digest", "waiver_baseline_digest")


def _check_manifest_digests(root: Path, lock: dict | None, add, errors: list) -> None:
    """锁摘要单调性（§1.1 8-b / 码表 2124-2126）。

    判序（v43/重要 2）：`manifest_rollback` **优先**，命中后抑制另两码。
    - `manifest_rollback`（B-0）：仅当前 `definition.prd_version` < 锁历史最大值；
    - `manifest_digest_removed`（B-0）：历史含非 null、当前缺失/null；
    - `waiver_baseline_drift`（C）：基线非 null 且与当前集合重算值不等（`null` 不判）。
    """
    if not isinstance(lock, dict):
        return
    history: list[dict] = []
    try:
        raw_history = list(iter_lock_history(root))
    except ChainUnverifiable:
        raw_history = []
    for _commit, text in raw_history:
        try:
            doc = json.loads(text)
        except (TypeError, ValueError):
            continue
        if isinstance(doc, dict):
            history.append(doc)
    current_def = lock.get("definition")
    current_def = current_def if isinstance(current_def, dict) else {}
    current_version = current_def.get("prd_version")
    seen_versions = [d["definition"].get("prd_version") for d in history
                     if isinstance(d.get("definition"), dict)]
    seen_versions = [v for v in seen_versions
                     if isinstance(v, int) and not isinstance(v, bool)]
    if (isinstance(current_version, int) and not isinstance(current_version, bool)
            and seen_versions and current_version < max(seen_versions)):
        top = max(seen_versions)
        detail = (f"manifest_rollback: 当前锁 definition.prd_version={current_version} "
                  f"小于锁历史最大值 {top}；回滚锁提交不能重置单调身份"
                  "（内容回滚不另判）")
        add("锁摘要单调性", "FAIL", detail)
        errors.append({"code": "manifest_rollback", "message": detail,
                       "path": LOCK_NAME,
                       "detail": {"prd_version": {"current": current_version,
                                                  "max": top}}})
        return
    removed = [field for field in _DIGEST_FIELDS
               if lock.get(field) is None
               and any(d.get(field) is not None for d in history)]
    if removed:
        detail = ("manifest_digest_removed: 锁历史曾写入 " + " / ".join(removed)
                  + "，当前锁缺该键或为 null；删键不能重定基线")
        add("锁摘要单调性", "FAIL", detail)
        errors.append({"code": "manifest_digest_removed", "message": detail,
                       "path": LOCK_NAME, "detail": {"field": removed[0]}})
        return
    baseline = lock.get("waiver_baseline_digest")
    if baseline is not None:
        current = waiver_baseline_digest(_waiver_requirement_ids(root))
        if baseline != current:
            detail = ("waiver_baseline_drift: 锁内 waiver_baseline_digest 与当前可豁免"
                      "集合重算值不一致；基线写入后不可变")
            add("锁摘要单调性", "FAIL", detail)
            errors.append({"code": "waiver_baseline_drift", "message": detail,
                           "path": LOCK_NAME,
                           "detail": {"field": "waiver_baseline_digest"}})
            return
    add("锁摘要单调性", "PASS", "摘要键与锁历史 / 当前可豁免集合一致")


def _definition_display(root: Path, definition: dict, locked: dict | None) -> str:
    """`定义源:` 行的输出契约（RFC §2.6）：`<path> @v<prd_version> <prd_date> <sha8>`。

    锁在则用锁内身份；锁不在（或锁里没有摘要）则按当前 PRD 复算。两者不一致
    由 `定义源 commit` / `manifest_rollback` 另判，这里只负责把身份打出来。
    """
    rel = str(definition.get("path") or "")
    info = locked if isinstance(locked, dict) and locked.get("path") == rel else {}
    version = info.get("prd_version")
    prd_date = info.get("prd_date")
    sha = info.get("sha256")
    if not sha:
        fm = _prd_front_matter(root / rel)
        if version is None:
            version = fm.get("prd_version") or 1
        prd_date = prd_date or fm.get("date")
        try:
            raw = (root / rel).read_bytes()
            sha = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
        except OSError:
            sha = ""
    v = f"v{version}" if version not in (None, "") else "v—"
    return f"{rel} @{v} {prd_date or '—'} {str(sha or '')[:8] or '—'}"


def _check_definition_lock(root: Path, data: dict, lock: dict | None, add,
                           allow_unverifiable: bool = False,
                           downgrades: list[dict] | None = None) -> None:
    """定义源与 `definition.commit` 的不可回退判据（RFC §1.1.6 / §5.2 第 8 条）。

    `commit == null` 只在 `init` 首锁（PRD 未入库）合法 ⇒ `definition_commit_pending`
    WARN；一旦「已首次刷新」（锁的完整历史里出现过非 null，或锁里
    `acceptance_cutover != null` 快速正向），当前再为 null ⇒ `definition_commit_unverifiable`
    FAIL，不得落 WARN。

    `definition_unbound`（RFC §5.2 第 5 条）：**锁 schema 2** 时 `definition` 缺失 /
    为 null ⇒ FAIL。前置只看锁版本，不再看清单版本——否则「把清单降成 v1 再把锁改
    成 3」就能整条跳过（清单版本门由 `_manifest_version` 独立把守）。
    """
    definition = data.get("definition")
    if not definition:
        if lock is not None and lock.get("schema_version") == LOCK_SCHEMA_VERSION:
            add("定义源", "FAIL",
                "definition_unbound: 锁 schema_version=2，但清单的 definition 缺失"
                "或为 null；用 0.3.x 跑 migrate --to 2 补齐 definition，再 lock --update")
        return
    rel = definition["path"]
    locked_def = lock.get("definition") if isinstance(lock, dict) else None
    add("定义源", "PASS", _definition_display(root, definition, locked_def))
    # 浅克隆 / partial clone：链与提交对象都不可证 ⇒ `chain_unverifiable` **hard FAIL**。
    # 这一支**不在** `--allow-unverifiable-chain` 的降级清单里（该开关只降「清单
    # `definition.commit` 指向的提交对象本地缺失」一支，见下方 `allow_unverifiable`）。
    # 封条链锚（`epoch_origin` / `previous_seal_commit` / `anchor_review`）缺对象同样
    # 一律 FAIL，不受该开关影响——缺了就是不可证，不接受自述降级。
    rc, shallow, _ = _git(root, "rev-parse", "--is-shallow-repository")
    if rc == 0 and shallow.strip().lower() == "true":
        add("定义源 commit", "FAIL",
            "chain_unverifiable: 仓库是 shallow/partial"
            "（git rev-parse --is-shallow-repository=true），完整历史不可证；"
            "CI 需 fetch-depth: 0")
        return
    if lock is None:
        return
    locked = lock.get("definition")
    if not isinstance(locked, dict):
        add("定义源锁", "WARN",
            "锁中没有 definition 字段；运行 atlas solution lock --update")
        return
    commit = locked.get("commit")
    if not commit:
        if lock.get("acceptance_cutover"):
            add("定义源 commit", "FAIL",
                "definition_commit_unverifiable: 锁内 acceptance_cutover 非 null，"
                "说明已首次刷新，但当前 definition.commit == null")
            return
        hist = _lock_history_definition_commit(root)
        if hist:
            add("定义源 commit", "FAIL",
                f"definition_commit_unverifiable: 当前 definition.commit == null，"
                f"但锁历史 {hist[:12]} 曾写入非 null（完整历史扫描 "
                "--full-history -m）")
        else:
            add("定义源 commit", "WARN",
                "definition_commit_pending: 首次 lock --update 前允许 commit == null；"
                "提交 PRD 后运行 atlas solution lock --update")
        return
    rc, _, _ = _git(root, "cat-file", "-e", f"{commit}^{{commit}}")
    if rc != 0:
        # `--allow-unverifiable-chain` 的**唯一**降级范围：这一支（提交对象本地缺失）。
        # 不是「所有不可证都降级」——见上方 shallow 与封条链锚，那些一律 FAIL。
        status = "WARN" if allow_unverifiable else "FAIL"
        add("定义源 commit", status,
            f"definition_commit_unverifiable: 本机缺少提交 {commit[:12]}"
            "（浅克隆？CI 需 fetch-depth: 0）")
        if allow_unverifiable and downgrades is not None:
            downgrades.append({
                "code": "definition_commit_unverifiable",
                "flag": "--allow-unverifiable-chain",
                "scope": "definition_source",
                "path": rel,
                "note": f"definition_commit_unverifiable 已降级"
                        f"（--allow-unverifiable-chain）：本机缺少提交 {commit[:12]}",
            })
        return
    rc, blob, _ = _git(root, "rev-parse", f"{commit}:{rel}")
    if rc != 0 or not blob.strip():
        add("定义源 commit", "FAIL",
            f"definition_source_mismatch: {commit[:12]}:{rel} 不存在")
        return
    blob = blob.strip()
    raw = _git_bytes(root, "cat-file", "blob", f"{commit}:{rel}")
    if raw is None:
        add("定义源 commit", "FAIL",
            f"definition_source_mismatch: 无法读取 {commit[:12]}:{rel}")
        return
    want_sha = str(locked.get("sha256") or "")
    sha = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
    fm = _front_matter_of(raw.decode("utf-8", errors="replace"))
    fm_version = str(fm.get("prd_version") or "1").strip()
    lock_version = locked.get("prd_version")
    version_diff = (isinstance(lock_version, int) and not isinstance(lock_version, bool)
                    and fm_version != str(lock_version))
    if (locked.get("blob") and locked["blob"] != blob) or (want_sha and want_sha != sha):
        add("定义源 commit", "FAIL",
            f"definition_source_mismatch: {commit[:12]}:{rel} 的 blob/sha256 与锁不一致")
    elif version_diff:
        # D-08：front matter `prd_version` 与锁不符 ⇒ 同一个 mismatch 码（RFC §7）。
        add("定义源 commit", "FAIL",
            f"definition_source_mismatch: {commit[:12]}:{rel} 的 front matter "
            f"prd_version={fm_version} 与锁 prd_version={lock_version} 不符")
    else:
        add("定义源 commit", "PASS", f"{rel} @ {commit[:12]}")
    dirty = _definition_dirty(root, data)
    if dirty:
        add("定义源工作树", "WARN",
            f"definition_worktree_dirty: {rel} 有未提交改动；摘要仍按 blob 复算")


def _sort_report_arrays(errors: list[dict], warnings: list[dict], info: list[dict],
                        downgrades: list[dict]) -> None:
    """RFC §3.2 确定性排序：`(code, path)`；`downgrades[]` 用 `(code, scope, path)`。

    `null` 排最前（取空串）。`not_run[]` 不排序，按固定枚举顺序输出。
    """
    def _code_path(item: dict) -> tuple[str, str]:
        return (item.get("code") or "", item.get("path") or "")

    for arr in (errors, warnings, info):
        arr.sort(key=_code_path)
    downgrades.sort(key=lambda i: (i.get("code") or "", i.get("scope") or "",
                                   i.get("path") or ""))


# ⓪ 层短路时「后面一段都没跑」的固定六段枚举（`not_run[]` 不排序，按此顺序输出）。
NOT_RUN_SEGMENTS = ["root_history_check", "root_v1_check", "root_changed_check",
                    "path_level", "state_level", "chain_level"]


def _head_has_lock(root: Path, path: str = LOCK_PATH) -> bool:
    rc, out, _ = _git(root, "ls-tree", "-z", "HEAD", "--", path)
    return rc == 0 and bool(out.strip())


def _layer0_lock(root: Path):
    """§3.2 ⓪ 层：返回 `(lock, fatal, infos, chain_issue)`。

    - ⓪-0 **当前锁优先**：文件存在但不是普通文件（symlink / 目录）或 `load_lock_strict`
      失败 ⇒ `fatal = lock_unparsable`，**不再读历史**（短路）。
    - 文件不存在：HEAD 跟踪过或历史里有版本 ⇒ `lock_tracked_but_deleted`（INFO）；
      否则 `lock_missing`（INFO）。两种都只跳过 ⓪-0，⓪-1 仍执行。
    - ⓪-1：历史版本 `non_blob` / 字节坏 ⇒ `fatal = lock_history_unparsable`（短路）。
      `git log` 本身失败 ⇒ `chain_issue`（`chain_unverifiable` FAIL，历史按空处理）。
    - INFO 三码互斥：`lock_missing`（从未有过锁）/ `lock_tracked_but_deleted`（曾跟踪过、
      当前 HEAD 无锁）/ `lock_history_empty`（当前锁在，但没有任何已提交版本）。
    """
    path = lock_path(root)
    infos: list[dict] = []
    exists = path.exists() or path.is_symlink()
    hist_reader = _is_git(root)
    commits: list[str] = []
    chain_issue: dict | None = None
    if hist_reader:
        rc_head, _, _ = _git(root, "rev-parse", "--verify", "HEAD")
        if rc_head != 0:
            commits = []          # 空仓：没有 HEAD ⇒ 无历史，不是「历史不可读」
        else:
            try:
                commits = _lock_history_commits(root)
            except ChainUnverifiable as exc:
                chain_issue = {"code": "chain_unverifiable", "path": LOCK_NAME,
                               "message": f"chain_unverifiable: 锁历史不可读（{exc}）"
                                          "；按无历史处理，历史面判据不执行"}
    if not exists:
        if _head_has_lock(root) or commits:
            infos.append({"code": "lock_tracked_but_deleted", "path": LOCK_NAME,
                          "message": "lock_tracked_but_deleted: 锁曾被跟踪，但当前 "
                                     "HEAD 无锁文件；⓪-0 与两条根断言跳过"})
        else:
            infos.append({"code": "lock_missing", "path": LOCK_NAME,
                          "message": "lock_missing: 锁文件不存在（从未生成）；"
                                     "⓪-0 与两条根断言跳过"})
        lock = None
    else:
        if path.is_symlink() or path.is_dir():
            return None, {"code": "lock_unparsable", "path": LOCK_NAME,
                          "message": "lock_unparsable: 当前锁不是普通文件"
                                     "（symlink / 目录 / gitlink 形态）"}, infos, chain_issue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            return None, {"code": "lock_unparsable", "path": LOCK_NAME,
                          "message": f"lock_unparsable: 当前锁不可读（{exc}）"}, infos, chain_issue
        try:
            lock = load_lock_strict(root, text, current=True)
        except LockParseError as exc:
            return None, {"code": "lock_unparsable", "path": LOCK_NAME,
                          "message": f"lock_unparsable: {exc}"}, infos, chain_issue
        if hist_reader and not commits:
            infos.append({"code": "lock_history_empty", "path": LOCK_NAME,
                          "message": "lock_history_empty: 当前锁没有任何已提交版本"
                                     "（未跟踪）；历史面判据跳过"})
    if hist_reader and commits:
        try:
            list(iter_lock_history(root))
        except ChainUnverifiable as exc:
            chain_issue = chain_issue or {
                "code": "chain_unverifiable", "path": LOCK_NAME,
                "message": f"chain_unverifiable: 锁历史不可读（{exc}）"}
        except LockHistoryUnparsable as exc:
            return lock, {"code": "lock_history_unparsable", "path": LOCK_NAME,
                          "message": f"lock_history_unparsable: {exc}"}, infos, chain_issue
    return lock, None, infos, chain_issue


# ---------------------------------------------------------------- D 批：crosswalk + 契约 AC

CROSSWALK_FILE = "ac-crosswalk.md"
CROSSWALK_WAIVERS_FILE = "ac-crosswalk-waivers.md"
_SOLUTION_AC_RE = re.compile(r"^AC-SOLUTION-\d{3}$")


def _md_tables(text: str) -> list[tuple[list[str], list[tuple[int, list[str]]]]]:
    """所有 Markdown 表：`(表头, [(行号, 单元格)])`；表头与单元格去反引号。"""
    lines = text.splitlines()
    out: list[tuple[list[str], list[tuple[int, list[str]]]]] = []
    i = 0
    while i < len(lines):
        header = _table_header_at(lines, i)
        if header is None:
            i += 1
            continue
        header = [c.strip().strip("`").strip() for c in header]
        rows: list[tuple[int, list[str]]] = []
        j = i + 2
        while j < len(lines) and lines[j].strip().startswith("|"):
            cells = [c.strip().strip("`").strip()
                     for c in lines[j].strip().strip("|").split("|")]
            if cells and all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c != ""):
                j += 1
                continue
            rows.append((j + 1, cells))
            j += 1
        out.append((header, rows))
        i = max(j, i + 1)
    return out


def _load_crosswalk_waivers(path: Path) -> list[dict]:
    """`ac-crosswalk-waivers.md` 的 `| 需求 | owner | due | review |` 行；缺失 ⇒ []。"""
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    for header, rows in _md_tables(text):
        if "需求" not in header:
            continue
        out: list[dict] = []
        for _line, cells in rows:
            if len(cells) != len(header):
                continue
            item = dict(zip(header, cells))
            out.append({"requirement": item.get("需求", ""),
                        "owner": item.get("owner", ""),
                        "due": item.get("due", ""),
                        "review": item.get("review", "")})
        return out
    return []


class _SolutionPrdReader:
    """父仓侧 `MemberPrdReader`（§2.1）。

    v47 不变式：`ac_ids(path) == {x.member_ac for x in ac_links(path)}`（同一全集，
    不得两套真源）。`ac_links` 只取成员 AC 表（表头首列 `AC ID`），排除 §五-b 契约 AC 表；
    该行缺 `关联AC` ⇒ `linked_solution_ac = null`（该行仍出现在 `ac_ids` 内）。
    `waivers` 来自 `ac-crosswalk-waivers.md`；C-06 已并入 `waiver_baseline_drift`，本读取面不供数。
    """

    def __init__(self, root: Path, data: dict) -> None:
        self.root = root
        self.assets_root = _assets_root(root)
        self._members = {str(m.get("name")): str(m.get("path") or "")
                         for m in data.get("members") or []}
        self.waivers = _load_crosswalk_waivers(
            _LAYOUT.facts_paths(root / self.assets_root).dir / CROSSWALK_WAIVERS_FILE)

    def paths(self, member: str) -> list[str]:
        base_rel = self._members.get(member)
        if not base_rel:
            return []
        base = self.root / base_rel
        if not base.is_dir():
            return []
        return sorted(p.relative_to(self.root).as_posix()
                      for p in _LAYOUT.facts_paths(base / self.assets_root).domains())

    def exists(self, path: str) -> bool:
        return (self.root / path).is_file()

    def front_matter(self, path: str) -> dict:
        fm = _prd_front_matter(self.root / path)
        return {"domain": fm.get("domain", ""),
                "domain_code": fm.get("domain_code", ""),
                "prd_schema": fm.get("prd_schema", "")}

    def ac_links(self, path: str) -> list[dict]:
        file = self.root / path
        if not file.is_file():
            return []
        out: list[dict] = []
        for header, rows in _md_tables(file.read_text(encoding="utf-8")):
            if not header or header[0] not in ("AC ID", "AC"):
                continue
            link_col = header.index("关联AC") if "关联AC" in header else None
            for _line, cells in rows:
                if not cells or not _AC_TOKEN_RE.match(cells[0]):
                    continue
                linked = None
                if link_col is not None and len(cells) > link_col:
                    tokens = [t for t in re.split(r"[、,，\s]+", cells[link_col])
                              if _AC_TOKEN_RE.match(t)]
                    linked = tokens or None
                out.append({"member_ac": cells[0], "linked_solution_ac": linked})
        return out

    def ac_ids(self, path: str) -> set[str]:
        return {item["member_ac"] for item in self.ac_links(path)}


def _evidence_columns_findings(root: Path, data: dict,
                               table) -> list[dict]:
    """被 `requirements[].acs` 引用到的成员 PRD：缺证据两列 ⇒ `evidence_columns_missing`。"""
    out: list[dict] = []
    member_paths = {str(m.get("name")): str(m.get("path") or "")
                    for m in data.get("members") or []}
    referenced = {(str(ac_id), str(req.get("member") or ""))
                  for req in data.get("requirements") or []
                  for ac_id in req.get("acs") or []}
    seen: set[str] = set()
    for row in table.rows:
        if (row.solution_ac, row.member) not in referenced:
            continue
        base = member_paths.get(row.member)
        if not base:
            continue
        prd_rel = f"{base}/{row.prd}"
        if prd_rel in seen:
            continue
        seen.add(prd_rel)
        prd_file = root / prd_rel
        if not prd_file.is_file():
            continue
        header = _assumption_table_header(prd_file.read_text(encoding="utf-8"))
        if header is None:
            continue
        missing = [c for c in EVIDENCE_COLUMNS if c not in header]
        if missing:
            out.append({"code": "evidence_columns_missing", "severity": "error",
                        "message": f"evidence_columns_missing: 被引用成员 PRD "
                                   f"{prd_rel} 缺 {' / '.join(missing)} 两列之一",
                        "path": prd_rel})
    return out


def _crosswalk_and_contract_checks(root: Path, data: dict) -> list[dict]:
    """D 批父仓半边：§五-b 契约 AC + crosswalk 检查族 + 被引用成员 PRD 的证据列。

    两条短路互斥（§2.1）：文件缺失 / 不可读 ⇒ 只报 `crosswalk_unresolvable`；
    能读但坏行 ⇒ 只报 `crosswalk_parse_error`（`detail.kind` 取五项闭集之一）。
    两者都抑制 C-01…C-11（含 C-09）。
    """
    ac = _load_sibling("ac_crosswalk", "_atlas_ac_crosswalk")
    out: list[dict] = []

    definition = data.get("definition") or {}
    def_rel = str(definition.get("path") or "")
    if def_rel:
        prd_file = root / def_rel
        if prd_file.is_file():
            text = prd_file.read_text(encoding="utf-8")
            out.extend(f.as_dict()
                       for f in ac._contract_ac_findings(text, data, def_rel))

    fp = _LAYOUT.facts_paths(root / _assets_root(root))
    rel = (fp.dir.relative_to(root) / CROSSWALK_FILE).as_posix()
    path = root / rel
    requirements = data.get("requirements") or []
    # §2.1 迁移：**按需求判**——只有出现 `AC-SOLUTION-*` 引用的需求才需要 crosswalk；
    # 零需求 / 只引用契约 AC 的清单不因缺表被红（否则 `init` 刚写出的仓必然 FAIL）。
    needs_crosswalk = any(
        _SOLUTION_AC_RE.match(str(ac))
        for req in requirements for ac in req.get("acs") or [])
    if not needs_crosswalk:
        return out
    text = None
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = None
    if text is None:
        out.append({"code": "crosswalk_unresolvable", "severity": "error",
                    "message": f"crosswalk_unresolvable: {rel} 缺失或不可读；"
                               "C-01…C-11 整表抑制。起点：按 "
                               f"{_assets_root(root)}/ 下 .atlas/templates/facts/ac-crosswalk.md "
                               "的表格形态在 " + str(Path(rel).parent) + "/ 下创建该文件",
                    "path": rel})
        if requirements:
            out.append({"code": "evidence_columns_unbound", "severity": "error",
                        "message": f"evidence_columns_unbound: 无法定位 crosswalk"
                                   f"（{rel}），被引用成员 PRD 的证据列不可判",
                        "path": rel})
        return out
    try:
        table = ac.parse_crosswalk(text)
    except ac.CrosswalkParseError as exc:
        out.append({"code": "crosswalk_parse_error", "severity": "error",
                    "message": f"crosswalk_parse_error: {rel} {exc}；"
                               "C-01…C-11 整表抑制",
                    "path": rel, "detail": {"kind": exc.code, "line": exc.line}})
        if requirements:
            out.append({"code": "evidence_columns_unbound", "severity": "error",
                        "message": f"evidence_columns_unbound: crosswalk 不可解析"
                                   f"（{rel}），被引用成员 PRD 的证据列不可判",
                        "path": rel})
        return out
    reader = _SolutionPrdReader(root, data)
    out.extend(f.as_dict() for f in ac.crosswalk_findings(table, data, reader))
    out.extend(_evidence_columns_findings(root, data, table))
    return out


REQUIREMENT_LAYER_FAIL_CODES = frozenset({
    "requirement_root_missing", "requirement_root_invalid", "scope_deprecated",
    "requirement_id_invalid", "task_slug_invalid", "task_slug_duplicate",
    "requirement_type_invalid", "requirement_source_mismatch",
    "parent_requirement_missing", "parent_requirement_invalid",
    "parent_increment_invalid", "parent_increment_record_invalid",
})


def _load_validator_module(name: str):
    pkg_root = Path(__file__).resolve().parents[1]
    path = pkg_root / "validators" / f"{name}.py"
    if str(pkg_root) not in sys.path:
        sys.path.insert(0, str(pkg_root))
    spec = importlib.util.spec_from_file_location(f"_atlas_validator_{name}", path)
    if spec is None or spec.loader is None:
        raise SolutionError(f"无法加载校验器：{path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _iter_open_parent_increments(parent_resolved: Path, wf) -> list[str]:
    open_nodes: list[str] = []
    for container in ("changes", "bugs"):
        cdir = parent_resolved / container
        if not cdir.is_dir() or cdir.is_symlink():
            continue
        for child in sorted(cdir.iterdir()):
            if not child.is_dir() or child.is_symlink():
                continue
            doc = child / "requirement.md"
            if not doc.is_file() or doc.is_symlink():
                continue
            if wf.read_requirement_fields(child).get("状态") != "已收口":
                open_nodes.append(f"{container}/{child.name}")
    return open_nodes


def _wf_plan_layer():
    return _load_sibling("workflow_plan", "_atlas_solution_workflow_plan_layer")


def load_manifest_lenient(root: Path) -> dict:
    """宽松读（`parse_manifest_text` 直读，跳过 validate_manifest）：迁移/回填入口用。"""
    path = manifest_path(Path(root))
    if not path.is_file():
        raise SolutionError(f"未找到 {MANIFEST_NAME}: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SolutionError(f"清单不可读: {exc}") from exc
    data = parse_manifest_text(text)
    if not isinstance(data.get("solution"), str) or not data["solution"].strip():
        raise SolutionError(f"清单缺 solution: {path}")
    if not data.get("members"):
        raise SolutionError(f"清单 members 缺失或为空: {path}；先运行 atlas solution init/adopt")
    return data


def validate_requirement_layer(root: Path, data: dict) -> list[dict]:
    """清单 `requirements[]` 新语义判据（RFC-20261222-02）：FAIL + WARN。

    返回 `[{code, level, detail, path, requirement, member}]`；FAIL 入 `errors[]`，
    WARN（`awaiting_confirmation`）入 `warnings[]`。parse 层只识别，语义全在 check。
    """
    root = Path(root).resolve()
    wf = _wf_plan_layer()
    try:
        parent_lay = _LAYOUT.load_layout(root)
    except _LAYOUT.LayoutError as exc:
        raise SolutionError(f"solution 根布局非法：{exc}（先运行 atlas init）") from exc
    parent_assets_rel = parent_lay.assets_root.resolve().relative_to(root).as_posix()
    reqs = [r for r in (data.get("requirements") or []) if isinstance(r, dict)]
    members = [m for m in (data.get("members") or []) if isinstance(m, dict)]
    member_paths = {str(m.get("name") or "").strip(): root / str(m.get("path") or "")
                    for m in members}
    findings: list[dict] = []

    def add(code: str, level: str, detail: str, *, path: str = MANIFEST_NAME,
            requirement: str = "", member: str = "") -> None:
        findings.append({"code": code, "level": level, "detail": detail,
                         "path": path, "requirement": requirement, "member": member})

    slug_counts: dict[tuple[str, str], int] = {}
    for req in reqs:
        member = str(req.get("member") or "").strip()
        task_slug = str(req.get("task_slug") or "").strip()
        slug_counts[(member, task_slug)] = slug_counts.get((member, task_slug), 0) + 1

    seen_parents: set[str] = set()
    for req in reqs:
        rid = str(req.get("id") or "").strip()
        member = str(req.get("member") or "").strip()
        task_slug = str(req.get("task_slug") or "").strip()
        if not _valid_req_id(rid):
            add("requirement_id_invalid", "FAIL",
                f"requirement id 非法：{rid!r}（须匹配 [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}）"
                f"；改 id 后同步父落点目录名、meta.requirement、E2E 索引需求列、"
                "ac-crosswalk 需求列，再 lock --update",
                requirement=rid, member=member)
        if not _valid_task_slug(task_slug):
            add("task_slug_invalid", "FAIL",
                f"requirement {rid}/{member} 的 task_slug 非法：{task_slug!r}"
                "（须匹配 [A-Za-z0-9][A-Za-z0-9._-]{0,57}，最长 58 且不得 MM-DD- 前缀）",
                requirement=rid, member=member)
        if slug_counts.get((member, task_slug), 0) > 1:
            add("task_slug_duplicate", "FAIL",
                f"requirement {rid}/{member} 的 (member, task_slug) 不唯一：{member}/{task_slug}"
                "（全局唯一；改 task_slug 并同步成员落点目录/meta.requirement）",
                requirement=rid, member=member)
        if req.get("scope_present"):
            add("scope_deprecated", "FAIL",
                f"requirement {rid}/{member} 残留已废弃字段 scope（含空值行）："
                "改为 requirement_root 引用成员落点；运行 "
                f"`atlas solution requirement create --id {rid} ... --apply` 行级回填",
                requirement=rid, member=member)
        root_rel = req.get("requirement_root")
        root_rel = str(root_rel).strip() if isinstance(root_rel, str) else ""
        if not root_rel:
            add("requirement_root_missing", "FAIL",
                f"requirement {rid}/{member} 缺 requirement_root（必填，引用成员项目根相对路径 "
                f"<成员 assets_root>/requirements/{task_slug or '<task_slug>'}）；运行 "
                f"`atlas solution requirement create --id {rid} ... --apply` 迁移",
                requirement=rid, member=member)
        else:
            member_dir = member_paths.get(member)
            if member_dir is None or not member_dir.is_dir():
                # 缺席成员沿用 member_workspace_absent 口径，不误判落点缺失
                pass
            else:
                try:
                    member_lay = _LAYOUT.load_layout(member_dir)
                    member_assets_rel = member_lay.assets_root.resolve().relative_to(
                        member_dir.resolve()).as_posix()
                except (ValueError, _LAYOUT.LayoutError) as exc:
                    add("requirement_root_invalid", "FAIL",
                        f"requirement {rid}/{member} 成员布局不可解析：{exc}；"
                        "先在成员仓运行 atlas init", requirement=rid, member=member)
                    member_assets_rel = None
                if member_assets_rel is not None:
                    prefix = f"{member_assets_rel}/requirements/"
                    rel_norm = root_rel.replace("\\", "/")
                    parts = PurePosixPath(rel_norm).parts if rel_norm else ()
                    valid_lexical = (
                        not PurePosixPath(rel_norm).is_absolute()
                        and ".." not in parts and rel_norm.startswith(prefix)
                        and len(parts) == len(PurePosixPath(prefix).parts)
                        + (1 if task_slug else 0)
                        and rel_norm == f"{prefix}{task_slug}")
                    if not valid_lexical:
                        add("requirement_root_invalid", "FAIL",
                            f"requirement {rid}/{member} 的 requirement_root 非法：{root_rel!r}"
                            f"（须在成员 `{prefix}` 下且末段 == task_slug {task_slug!r}）",
                            requirement=rid, member=member)
                    else:
                        try:
                            resolved = wf.resolve_requirement_root(member_dir, rel_norm)
                        except (_LAYOUT.LayoutError, OSError):
                            resolved = None
                        if resolved is None:
                            add("requirement_root_invalid", "FAIL",
                                f"requirement {rid}/{member} 的 requirement_root 无法解析为唯一合法落点："
                                f"{rel_norm}（检查目录存在/唯一归档回落/归档歧义）",
                                requirement=rid, member=member)
                        else:
                            fields = wf.read_requirement_fields(resolved)
                            kind = fields.get("类型") or "初始需求"
                            if kind != "跨仓子需求" or kind not in wf.REQUIREMENT_TYPES:
                                add("requirement_type_invalid", "FAIL",
                                    f"requirement {rid}/{member} 成员落点类型须为「跨仓子需求」："
                                    f"实际 {kind!r}（{rel_norm}）",
                                    requirement=rid, member=member)
                            expected_source = f"{data.get('solution')}#{rid}"
                            if fields.get("跨仓来源") != expected_source:
                                add("requirement_source_mismatch", "FAIL",
                                    f"requirement {rid}/{member} 成员落点「跨仓来源」须为 "
                                    f"{expected_source!r}：实际 {fields.get('跨仓来源')!r}",
                                    requirement=rid, member=member)
        if rid and rid not in seen_parents:
            seen_parents.add(rid)
            parent_rel = f"{parent_assets_rel}/requirements/{rid}"
            parent_abs = root / parent_rel
            try:
                parent_resolved = wf.resolve_requirement_root(root, parent_rel)
            except (_LAYOUT.LayoutError, OSError):
                parent_resolved = None
            if parent_resolved is None:
                if parent_abs.exists() or parent_abs.is_symlink():
                    add("parent_requirement_invalid", "FAIL",
                        f"父完整需求落点非法：{parent_rel}（目录在但非合法需求落点）",
                        path=parent_rel, requirement=rid)
                else:
                    add("parent_requirement_missing", "FAIL",
                        f"父完整需求落点缺失：{parent_rel}（运行 "
                        f"`atlas solution requirement create --id {rid} ... --apply`）",
                        path=parent_rel, requirement=rid)
            else:
                pfields = wf.read_requirement_fields(parent_resolved)
                pkind = pfields.get("类型") or "初始需求"
                if pkind != "初始需求" or pkind not in wf.REQUIREMENT_TYPES:
                    add("parent_requirement_invalid", "FAIL",
                        f"父完整需求落点类型须为「初始需求」：{parent_rel} 实际 {pkind!r}",
                        path=parent_rel, requirement=rid)
                pstatus = pfields.get("状态")
                if pstatus == "候选":
                    add("awaiting_confirmation", "WARN",
                        f"父需求落点 {parent_rel} 状态=候选，等待人工确认（置 已确认 后可建卡）",
                        path=parent_rel, requirement=rid)
                elif pstatus not in (None, "已确认", "已拆", "已收口"):
                    add("parent_requirement_invalid", "FAIL",
                        f"父完整需求落点状态非法：{parent_rel} 状态={pstatus!r}",
                        path=parent_rel, requirement=rid)
                has_increment_container = any(
                    (parent_resolved / c).exists() or (parent_resolved / c).is_symlink()
                    for c in ("changes", "bugs")
                )
                if has_increment_container:
                    lineage_mod = _load_validator_module("validate_increment_lineage")
                    bug_rec_mod = _load_sibling("bug_record", "_atlas_solution_bug_record")
                    lin_res = lineage_mod.validate_base(root, parent_resolved)
                    for item in lin_res.checks:
                        if item["status"] == "FAIL":
                            add("parent_increment_invalid", "FAIL",
                                f"父需求 {rid} 增量谱系非法：{item['detail']}",
                                path=parent_rel, requirement=rid)
                        elif item["status"] == "WARN":
                            code = "legacy-material" if str(item["check"]).startswith("legacy-material:") else "parent_increment_warn"
                            add(code, "WARN", item["detail"],
                                path=parent_rel, requirement=rid)
                    for container in ("changes", "bugs"):
                        cdir = parent_resolved / container
                        if not cdir.is_dir() or cdir.is_symlink():
                            continue
                        for child in sorted(cdir.iterdir()):
                            if not child.is_dir() or child.is_symlink():
                                continue
                            doc = child / "requirement.md"
                            if not doc.is_file() or doc.is_symlink():
                                continue
                            rec_path = child / bug_rec_mod.RECORD_FILE
                            # 缺失或 symlink 已由 validate_base 报 parent_increment_invalid，避免双报
                            if not rec_path.is_file() or rec_path.is_symlink():
                                continue
                            rec_data = bug_rec_mod.read_record(child)
                            child_rel = _rel_if_under(root, child)
                            if rec_data is None:
                                add("parent_increment_record_invalid", "FAIL",
                                    f"父需求 {rid} 增量台账不可解析：{child_rel}/{bug_rec_mod.RECORD_FILE}",
                                    path=child_rel, requirement=rid)
                                continue
                            rec_findings = bug_rec_mod.validate_record(
                                rec_data, requirement_root=child, root=root)
                            for rf in rec_findings:
                                add("parent_increment_record_invalid", "FAIL",
                                    f"父需求 {rid} 增量台账非法（{child_rel}）：{rf}",
                                    path=child_rel, requirement=rid)
                    if pstatus == "已收口":
                        open_incs = _iter_open_parent_increments(parent_resolved, wf)
                        if open_incs:
                            add("parent_increment_open", "WARN",
                                f"父需求 {rid} 已收口但存在在途增量：{'、'.join(open_incs)}",
                                path=parent_rel, requirement=rid)
    return findings


def _rel_if_under(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def requirement_layer_errors(root: Path, data: dict) -> list[dict]:
    return [f for f in validate_requirement_layer(root, data) if f.get("level") == "FAIL"]


# ---------------------------------------------------------------- manifest backfill

def _manifest_requirement_blocks(text: str) -> tuple[list[str], list[dict]]:
    """按需求块（`- id:` 项）切分 requirements 段，保留原始行与键位置（行级保字节）。"""
    lines = text.splitlines(keepends=True)
    blocks: list[dict] = []
    in_req = False
    cur: dict | None = None
    for idx, raw in enumerate(lines):
        no_eol = raw.rstrip("\r\n")
        if no_eol and not no_eol[:1].isspace():
            stripped = strip_inline_comment(no_eol).strip()
            if stripped == "requirements:" or stripped.startswith("requirements:"):
                in_req = True
                cur = None
                continue
            if in_req and stripped:
                if cur is not None:
                    blocks.append(cur)
                    cur = None
                in_req = False
                continue
        if not in_req:
            continue
        code = strip_inline_comment(no_eol)
        if not code.strip():
            continue
        indent = len(code) - len(code.lstrip())
        stripped = code.strip()
        if stripped.startswith("- "):
            if cur is not None:
                blocks.append(cur)
            cur = {"indent": indent, "keys": [], "start": idx}
        if cur is None:
            continue
        m = re.match(r"^(\s*)(- )?([A-Za-z0-9_]+)\s*:(.*)$", no_eol)
        if m:
            key = m.group(3)
            rest = m.group(4)
            parsed = _scalar(strip_inline_comment(rest))
            cur["keys"].append({
                "idx": idx, "key": key, "indent": len(m.group(1)),
                "dash": bool(m.group(2)), "raw": raw, "value": parsed,
            })
    if cur is not None:
        blocks.append(cur)
    for block in blocks:
        vals: dict[str, object] = {}
        for item in block["keys"]:
            vals.setdefault(item["key"], item["value"])
        block["id"] = str(vals.get("id") or "").strip()
        block["member"] = str(vals.get("member") or "").strip()
        block["task_slug"] = str(vals.get("task_slug") or "").strip()
    return lines, blocks


def apply_manifest_requirement_roots(text: str, updates: list[tuple[str, str, str]]) -> tuple[str, list[str]]:
    """行级保字节回填 `requirement_root`（RFC-20261222-02）：支持多成员同 id。

    `updates` = `[(id, member, requirement_root)]`。规则：
    - 按 `(id, member)` 唯一块定位；0/多命中 ⇒ 拒写；
    - 已有 `requirement_root` ⇒ 拒写（不得写重复键）；
    - `scope:` 恰 1 条 ⇒ 原位替换（带行内注释/引号 ⇒ 拒写）；≥2 ⇒ 拒写；
    - 无 `scope:` ⇒ 在唯一 `task_slug:` 行后插入同缩进 `requirement_root:`；0/≥2 ⇒ 拒写。
    """
    lines, blocks = _manifest_requirement_blocks(text)
    indexed: dict[tuple[str, str], list[dict]] = {}
    for block in blocks:
        indexed.setdefault((block["id"], block["member"]), []).append(block)
    replacements: dict[int, str] = {}
    insertions: dict[int, list[str]] = {}
    notes: list[str] = []
    seen_targets: set[tuple[str, str]] = set()
    for rid, member, new_root in updates:
        key = (rid, member)
        if key in seen_targets:
            continue
        seen_targets.add(key)
        matches = indexed.get(key, [])
        if len(matches) != 1:
            got = "、".join(f"第 {m['start'] + 1} 行" for m in matches) or "0 条"
            raise SolutionError(
                f"清单 requirements 中 ({rid}, {member}) 块定位不唯一（命中 {got}）；"
                "拒绝回填，请手工核对后重试")
        block = matches[0]
        root_keys = [k for k in block["keys"] if k["key"] == "requirement_root"]
        if root_keys:
            raise SolutionError(
                f"清单 requirement {rid}/{member} 已有 requirement_root 行"
                f"（第 {root_keys[0]['idx'] + 1} 行）：拒绝写重复键，请人工核对清单")
        scope_keys = [k for k in block["keys"] if k["key"] == "scope"]
        if len(scope_keys) >= 2:
            raise SolutionError(
                f"清单 requirement {rid}/{member} 有 {len(scope_keys)} 条 scope 行；"
                "拒绝回填，请手工合并为 requirement_root: " + new_root)
        if len(scope_keys) == 1:
            item = scope_keys[0]
            raw = item["raw"]
            body = raw.rstrip("\r\n")
            eol = raw[len(body):] or "\n"
            rest_after = body.split(":", 1)[1] if ":" in body else ""
            if "#" in rest_after or '"' in rest_after or "'" in rest_after:
                raise SolutionError(
                    f"清单 requirement {rid}/{member} 的 scope 行"
                    f"（第 {item['idx'] + 1} 行）带行内注释或引号：拒绝改写以免丢注释，"
                    f"请手工把该行改为 `requirement_root: {new_root}`")
            m = re.match(r"^(\s*)(- )?scope\s*:", body)
            prefix = (m.group(1) if m else "") + ("- " if (m and m.group(2)) else "")
            replacements[item["idx"]] = f"{prefix}requirement_root: {_yaml_value(new_root)}{eol}"
            notes.append(f"第 {item['idx'] + 1} 行 scope → requirement_root")
        else:
            slug_keys = [k for k in block["keys"] if k["key"] == "task_slug"]
            if len(slug_keys) != 1:
                raise SolutionError(
                    f"清单 requirement {rid}/{member} 的 task_slug 行数={len(slug_keys)}"
                    "（须恰 1 条才可定位插入点）；请手工在 task_slug 后补 "
                    f"`requirement_root: {new_root}`")
            item = slug_keys[0]
            raw = item["raw"]
            body = raw.rstrip("\r\n")
            eol = raw[len(body):] or "\n"
            child_indent = " " * (item["indent"] + (2 if item["dash"] else 0))
            insertions.setdefault(item["idx"], []).append(
                f"{child_indent}requirement_root: {_yaml_value(new_root)}{eol}")
            notes.append(f"第 {item['idx'] + 2} 行插入 requirement_root")
    out: list[str] = []
    for idx, raw in enumerate(lines):
        out.append(replacements.get(idx, raw))
        for extra in insertions.get(idx, []):
            out.append(extra)
    return "".join(out), notes


def verify_manifest_requirement_backfill(
    old_text: str, new_text: str, updates: list[tuple[str, str, str]],
) -> None:
    """写后复解析逐键比对（RFC-20261222-02 R4）：不一致 ⇒ SolutionError 触发回滚。"""
    old = parse_manifest_text(old_text)
    new = parse_manifest_text(new_text)
    for key in ("version", "solution", "mode", "definition", "acceptance_cutover",
                "acceptance_cutover_review", "min_atlas", "members", "contracts",
                "requirements_present", "unknown"):
        if old.get(key) != new.get(key):
            raise SolutionError(f"清单回填后复解析不一致（{key}）；已拒绝写入")
    upd_map = {(rid, member): root for rid, member, root in updates}
    old_rows = old.get("requirements") or []
    new_rows = new.get("requirements") or []
    if len(old_rows) != len(new_rows):
        raise SolutionError("清单回填后 requirements 行数变化；已拒绝写入")
    for old_row, new_row in zip(old_rows, new_rows):
        pair = (str(old_row.get("id") or "").strip(),
                str(old_row.get("member") or "").strip())
        if pair in upd_map:
            if new_row.get("requirement_root") != upd_map[pair]:
                raise SolutionError(
                    f"清单回填后复解析 ({pair[0]}, {pair[1]}) requirement_root 不一致")
            if new_row.get("scope_present"):
                raise SolutionError(
                    f"清单回填后复解析 ({pair[0]}, {pair[1]}) 仍残留 scope")
            oc = {k: v for k, v in old_row.items()
                  if k not in ("scope", "scope_present", "requirement_root",
                               "requirement_root_present")}
            nc = {k: v for k, v in new_row.items()
                  if k not in ("scope", "scope_present", "requirement_root",
                               "requirement_root_present")}
            if oc != nc:
                raise SolutionError(
                    f"清单回填后复解析 ({pair[0]}, {pair[1]}) 其他键被改写；已拒绝写入")
        elif old_row != new_row:
            raise SolutionError(
                f"清单回填误改非目标行 ({pair[0]}, {pair[1]})；已拒绝写入")


def _items_md_legal(path: Path) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    lines = text.splitlines()
    header_idx = None
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells == ["ID", "页码", "章节", "原文"]:
            header_idx = idx
            break
    if header_idx is None:
        return False
    j = header_idx + 1
    if j >= len(lines):
        return False
    sep = [c.strip() for c in lines[j].strip().strip("|").split("|")] if lines[j].strip().startswith("|") else []
    if not (sep and all(re.fullmatch(r":?-{1,}:?", c or "") and "-" in (c or "") for c in sep)):
        return False
    j += 1
    rows = 0
    while j < len(lines) and lines[j].strip().startswith("|"):
        cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
        if len(cells) != 4:
            return False
        rows += 1
        j += 1
    total = None
    for line in lines[j:]:
        m = re.match(r"^条目总数[：:]\s*(\d+)\s*$", line.strip())
        if m:
            total = int(m.group(1))
            break
    return total is not None and total == rows


def _classify_requirement_target(target: Path, base: Path, slug: str,
                                 expected_kind: str, expected_source: str | None,
                                 expected_doc: str, expected_items: str,
                                 wf) -> tuple[str, str | None]:
    """判定目标落点：`create` / `backfill`（合法已存在）或抛错（冲突/非法）。"""
    rel = target.name
    target_symlink = target.is_symlink()
    if target_symlink:
        raise SolutionError(f"需求落点 {target} 是 symlink；拒绝写入")
    try:
        collisions = wf._archived_slug_collisions(base, slug)
    except (wf.LayoutError, OSError) as exc:
        raise SolutionError(f"归档区不可读：{exc}") from exc
    if collisions:
        raise SolutionError(
            f"需求 slug {slug!r} 与归档同名（slug 不复用）："
            + "、".join(str(c) for c in collisions))
    if not target.exists():
        return "create", None
    if not target.is_dir():
        raise SolutionError(f"需求落点已存在但不是目录：{target}")
    if not wf._valid_requirement_dir(target, base, slug):
        raise SolutionError(
            f"需求落点已存在但不合法：{target}（需 requirement.md + 合法 items.md）；"
            "拒绝覆写，请手工核对后重试")
    fields = wf.read_requirement_fields(target)
    kind = fields.get("类型") or "初始需求"
    if kind != expected_kind:
        raise SolutionError(
            f"需求落点 {target} 类型须为「{expected_kind}」：实际 {kind!r}；拒绝覆写")
    if expected_source is not None and fields.get("跨仓来源") != expected_source:
        raise SolutionError(
            f"需求落点 {target} 的「跨仓来源」须为 {expected_source!r}："
            f"实际 {fields.get('跨仓来源')!r}；拒绝覆写")
    if not _items_md_legal(target / "items.md"):
        raise SolutionError(
            f"需求落点 {target} 的 items.md 非法（须为四列表且条目总数==行数）；拒绝覆写")
    doc_bytes = (target / wf.REQUIREMENT_DOC_FILE).read_bytes()
    items_bytes = (target / "items.md").read_bytes()
    if doc_bytes == expected_doc.encode("utf-8") and items_bytes == expected_items.encode("utf-8"):
        return "backfill", None
    return "backfill", (
        f"落点 {target} 已存在且合法但内容与本次源文本不同：不覆写落点，只回填清单")


def create_requirement_layer(root: Path, *, req_id: str, text: str,
                             members: list[tuple[str, str]], title: str | None = None,
                             apply: bool = False) -> dict:
    """`atlas solution requirement create` 内核（RFC-20261222-02）。

    父完整需求落点 + 各成员 `跨仓子需求` 落点 + 清单行级保字节回填；默认 dry-run。
    """
    root = Path(root).resolve()
    wf = _wf_plan_layer()
    if not _valid_req_id(req_id):
        raise SolutionError(
            f"--id 非法：{req_id!r}（须匹配 [A-Za-z0-9][A-Za-z0-9._-]{{0,63}}）")
    manifest_file = manifest_path(root)
    if not manifest_file.is_file():
        raise SolutionError(f"未找到 {MANIFEST_NAME}: {manifest_file}")
    try:
        manifest_text = manifest_file.read_text(encoding="utf-8")
        raw = parse_manifest_text(manifest_text)
    except (OSError, SolutionError) as exc:
        raise SolutionError(f"清单宽松读失败：{exc}") from exc
    solution_name = str(raw.get("solution") or "").strip()
    if not solution_name:
        raise SolutionError("清单缺 solution；无法写跨仓来源")
    raw_members = {}
    for m in raw.get("members") or []:
        if not isinstance(m, dict):
            continue
        name = str(m.get("name") or "").strip()
        path = str(m.get("path") or "").strip()
        if name:
            raw_members[name] = path
    rows_all = [r for r in raw.get("requirements") or [] if isinstance(r, dict)]
    rows = [r for r in rows_all if str(r.get("id") or "").strip() == req_id]
    if not rows:
        raise SolutionError(
            f"清单 requirements[] 未声明 id={req_id!r} 的成员行；先在 "
            f"{MANIFEST_NAME} 写明 id / member / task_slug / acs / case_ids 后再运行")
    expected_names = [str(r.get("member") or "").strip() for r in rows]
    supplied: dict[str, str] = {}
    for name, mtext in members:
        name = str(name or "").strip()
        if not name:
            raise SolutionError("--member 名称不能为空")
        if name in supplied:
            raise SolutionError(f"--member 重复：{name}")
        supplied[name] = mtext
    missing = [n for n in expected_names if n not in supplied]
    extra = [n for n in supplied if n not in expected_names]
    if missing or extra:
        raise SolutionError(
            f"--member 集合须恰好覆盖 id={req_id} 的全部成员行："
            f"缺 {missing or '无'}，多 {extra or '无'}")
    for row in rows:
        member = str(row.get("member") or "").strip()
        slug = str(row.get("task_slug") or "").strip()
        if not _valid_task_slug(slug):
            raise SolutionError(
                f"requirement {req_id}/{member} 的 task_slug 非法：{slug!r}"
                "（须 ≤58、匹配 [A-Za-z0-9][A-Za-z0-9._-]{0,57} 且不得 MM-DD- 前缀）；"
                "先改清单并同步相关落点目录/meta.requirement")
        if sum(1 for r in rows_all
               if str(r.get("member") or "").strip() == member
               and str(r.get("task_slug") or "").strip() == slug) > 1:
            raise SolutionError(
                f"(member, task_slug) 不唯一：{member}/{slug}；先修清单")
        if "requirement_root" in row or row.get("requirement_root_present"):
            raise SolutionError(
                f"清单 requirement {req_id}/{member} 已有 requirement_root；"
                "已合法完成或已迁移（拒绝覆写）；请人工核对")
        if member not in raw_members or not raw_members[member]:
            raise SolutionError(f"成员 {member!r} 不在清单 members 中")
    try:
        parent_lay = _LAYOUT.load_layout(root)
    except _LAYOUT.LayoutError as exc:
        raise SolutionError(f"solution 根布局非法：{exc}（先运行 atlas init）") from exc
    parent_assets_rel = parent_lay.assets_root.resolve().relative_to(root).as_posix()
    parent_base = parent_lay.assets_root.resolve() / "requirements"
    parent_target = parent_base / req_id
    try:
        parent_entries = wf.extract_requirement_entries(text)
        parent_title = (title or "").strip() or wf._heading_title(text) or req_id
        parent_doc = wf.render_requirement_doc(
            kind="初始需求", status="候选", title=parent_title, body=text)
        parent_items = wf.render_requirement_items_md(parent_entries)
    except (wf.PlanError, ValueError) as exc:
        raise SolutionError(f"父完整需求正文/条目提取失败：{exc}") from exc
    parent_action, parent_warn = _classify_requirement_target(
        parent_target, parent_base, req_id, "初始需求", None,
        parent_doc, parent_items, wf)
    warnings: list[str] = []
    if parent_warn:
        warnings.append(parent_warn)
    member_plans: list[dict] = []
    for row in rows:
        member = str(row.get("member") or "").strip()
        slug = str(row.get("task_slug") or "").strip()
        rel_path = raw_members[member]
        member_dir = (root / rel_path).resolve()
        if not member_dir.is_dir():
            raise SolutionError(f"成员 {member} 路径不存在：{rel_path}")
        if not (member_dir / CONFIG_NAME).is_file():
            raise SolutionError(
                f"成员 {member} 缺 {CONFIG_NAME}（未装线束）；先在成员仓运行 atlas init")
        try:
            member_lay = _LAYOUT.load_layout(member_dir)
        except _LAYOUT.LayoutError as exc:
            raise SolutionError(
                f"成员 {member} 布局配置非法：{exc}；先在成员仓运行 atlas init") from exc
        member_assets_rel = member_lay.assets_root.resolve().relative_to(
            member_dir.resolve()).as_posix()
        member_base = member_lay.assets_root.resolve() / "requirements"
        member_target = member_base / slug
        mtext = supplied[member]
        expected_source = f"{solution_name}#{req_id}"
        try:
            entries = wf.extract_requirement_entries(mtext)
            mtitle = (title or "").strip() or wf._heading_title(mtext) or f"{req_id}（{member}）"
            mdoc = wf.render_requirement_doc(
                kind="跨仓子需求", status="候选", title=mtitle, body=mtext,
                extra_fields={"跨仓来源": expected_source})
            mitems = wf.render_requirement_items_md(entries)
        except (wf.PlanError, ValueError) as exc:
            raise SolutionError(f"成员 {member} 切片正文/条目提取失败：{exc}") from exc
        action, warn = _classify_requirement_target(
            member_target, member_base, slug, "跨仓子需求", expected_source,
            mdoc, mitems, wf)
        if warn:
            warnings.append(warn)
        member_root_rel = member_target.relative_to(member_dir).as_posix()
        member_plans.append({
            "member": member, "task_slug": slug,
            "requirement_root": member_root_rel,
            "items": len(entries), "action": action,
            "_member_dir": member_dir, "_member_text": mtext,
            "_member_title": mtitle, "_extra_source": expected_source,
        })
    updates = [(req_id, p["member"], p["requirement_root"]) for p in member_plans]
    try:
        new_manifest_text, manifest_notes = apply_manifest_requirement_roots(
            manifest_text, updates)
        verify_manifest_requirement_backfill(manifest_text, new_manifest_text, updates)
    except SolutionError:
        raise
    result = {
        "status": "ok",
        "id": req_id,
        "parent_root": f"{parent_assets_rel}/requirements/{req_id}",
        "members": [
            {k: p[k] for k in ("member", "task_slug", "requirement_root", "items", "action")}
            for p in member_plans
        ],
        "manifest_changed": new_manifest_text != manifest_text,
        "written": False,
    }
    plan_info = {
        "parent_action": parent_action,
        "parent_items": len(parent_entries),
        "parent_title": parent_title,
        "parent_text": text,
        "warnings": warnings,
        "manifest_notes": manifest_notes,
        "new_manifest_text": new_manifest_text,
        "members": member_plans,
    }
    if not apply:
        result["_plan"] = plan_info
        return result
    # 写盘：先落点（create），再清单原子写；backfill 不覆写落点
    try:
        if parent_action == "create":
            wf.create_requirement_root(
                root, req_id, text=text, title=parent_title,
                kind="初始需求", status="候选", refresh_index=False)
        for plan in member_plans:
            if plan["action"] == "create":
                wf.create_requirement_root(
                    plan["_member_dir"], plan["task_slug"],
                    text=plan["_member_text"], title=plan["_member_title"],
                    kind="跨仓子需求", status="候选",
                    extra_fields={"跨仓来源": plan["_extra_source"]},
                    refresh_index=False)
    except wf.PlanError as exc:
        raise SolutionError(f"落点写入失败：{exc}") from exc
    if new_manifest_text != manifest_text:
        write_manifest_text_atomic(root, new_manifest_text)
    index_warnings: list[str] = []
    for target_root in [root] + [p["_member_dir"] for p in member_plans]:
        try:
            warn = wf.write_requirements_index(target_root)
            if warn:
                index_warnings.append(warn)
        except Exception as exc:  # noqa: BLE001 - 索引非真相源，尽力刷新
            index_warnings.append(f"需求索引刷新失败（{target_root}）：{exc}")
    plan_info["index_warnings"] = index_warnings
    result["written"] = True
    result["_plan"] = plan_info
    return result


def write_manifest_text_atomic(root: Path, text: str) -> Path:
    path = manifest_path(Path(root))
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    except OSError as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise SolutionError(f"清单写入失败：{exc}") from exc
    return path


def _parent_closable_ids(root: Path, data: dict) -> list[str]:
    """父落点关联成员卡全部归档且 completed ⇒ 可人工置已收口（只提示不写）。"""
    wf = _wf_plan_layer()
    try:
        parent_base = _LAYOUT.load_layout(Path(root)).assets_root / "requirements"
    except _LAYOUT.LayoutError:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for req in data.get("requirements") or []:
        rid = str(req.get("id") or "").strip()
        if not rid or rid in seen:
            continue
        seen.add(rid)
        parent_rel = None
        try:
            parent_abs = _LAYOUT.load_layout(Path(root)).assets_root / "requirements" / rid
            parent_rel = parent_abs.relative_to(Path(root).resolve()).as_posix()
            resolved = wf.resolve_requirement_root(Path(root), parent_rel)
        except (ValueError, _LAYOUT.LayoutError, OSError):
            resolved = None
        if resolved is None:
            continue
        fields = wf.read_requirement_fields(resolved)
        if fields.get("状态") == "已收口":
            continue
        cards_expected = [r for r in data.get("requirements") or []
                          if str(r.get("id") or "").strip() == rid]
        all_done = True
        found_any = False
        for row in cards_expected:
            member_name = str(row.get("member") or "").strip()
            member_dir = next((Path(root) / m["path"] for m in data.get("members") or []
                               if m.get("name") == member_name), None)
            if member_dir is None or not member_dir.is_dir():
                all_done = False
                continue
            tasks_root = member_dir / ".atlas" / "tasks"
            matched: list[tuple[Path, dict]] = []
            if tasks_root.is_dir():
                for p in sorted(tasks_root.rglob("task.json")):
                    try:
                        meta = json.loads(p.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        continue
                    if not isinstance(meta, dict):
                        continue
                    nested = meta.get("meta") if isinstance(meta.get("meta"), dict) else {}
                    if (nested.get("solution") == data.get("solution")
                            and nested.get("requirement") == rid
                            and nested.get("member") == member_name):
                        matched.append((p.parent, meta))
            if not matched:
                all_done = False
                continue
            found_any = True
            for card_dir, meta in matched:
                archived = wf.is_archived_task_dir(tasks_root, card_dir)
                if not (archived and meta.get("status") == "completed"):
                    all_done = False
        if found_any and all_done and not _iter_open_parent_increments(resolved, wf):
            out.append(rid)
    return out


def create_requirement_increment(root: Path, *, req_id: str, inc_id: str,
                                 kind: str, text: str, related: str,
                                 stage: str = "prod",
                                 member_refs: list[tuple[str, str]] | None = None,
                                 apply: bool = False) -> dict:
    """`atlas solution requirement change|bug`：薄封装复用 `bootstrap_defect`（RFC-20261228-02）。"""
    root = Path(root).resolve()
    bug_rec = _load_sibling("bug_record", "_atlas_solution_bug_record")
    bug_bf = _load_sibling("bug_backflow", "_atlas_solution_bug_backflow")
    wf = _wf_plan_layer()
    if not bug_rec.is_federated_solution_root(root):
        raise SolutionError("仅允许在合法 federated solution 根下执行")
    if kind not in ("需求变更", "缺陷"):
        raise SolutionError(f"非法增量类型：{kind!r}")
    container = "changes" if kind == "需求变更" else "bugs"
    if not wf.NODE_ID_PATTERNS[container].fullmatch(str(inc_id or "").strip()):
        expected = "CHG-YYYYMMDD-NN" if kind == "需求变更" else "BUG-YYYYMMDD-NN"
        raise SolutionError(f"--id 非法：{inc_id!r}（须匹配 {expected}）")
    if not wf.REQUIREMENT_RELATED_RE.fullmatch(str(related or "").strip()):
        raise SolutionError(f"--related 非法：{related!r}（须匹配 <REQ-id>#R-NN）")
    rel_base, _rel_item = str(related).strip().split("#", 1)
    if rel_base != req_id:
        raise SolutionError(f"--related 必须指向父需求 {req_id}：实际 {related!r}")
    data = load_manifest_lenient(root)
    member_names = {str(m.get("name") or "").strip() for m in data.get("members") or []
                    if isinstance(m, dict) and str(m.get("name") or "").strip()}
    refs_clean: list[tuple[str, str]] = []
    for mname, mref in member_refs or []:
        mname = str(mname or "").strip()
        mref = str(mref or "").strip()
        if mname not in member_names:
            raise SolutionError(f"--member-ref 成员不存在：{mname!r}")
        if not mref:
            raise SolutionError(f"--member-ref 引用不能为空：{mname}")
        refs_clean.append((mname, mref))
    parent_lay = _LAYOUT.load_layout(root)
    parent_rel = f"{parent_lay.assets_root.resolve().relative_to(root).as_posix()}/requirements/{req_id}"
    parent_resolved = wf.resolve_requirement_root(root, parent_rel)
    if parent_resolved is None:
        raise SolutionError(f"父完整需求落点缺失或非法：{parent_rel}")
    pfields = wf.read_requirement_fields(parent_resolved)
    pkind = pfields.get("类型") or "初始需求"
    if pkind != "初始需求":
        raise SolutionError(f"父落点类型须为「初始需求」：{parent_rel} 实际 {pkind!r}")
    pstatus = pfields.get("状态")
    if pstatus not in ("已确认", "已拆", "已收口"):
        raise SolutionError(f"父需求状态须 ∈ {{已确认, 已拆, 已收口}}：实际 {pstatus!r}")
    appendix_lines = ["## 关联成员变更", ""]
    if refs_clean:
        appendix_lines += ["| 成员 | 变更/提交引用 |", "|---|---|"]
        for mname, mref in refs_clean:
            appendix_lines.append(f"| {mname} | {mref} |")
    else:
        appendix_lines.append("无")
    appendix = "\n".join(appendix_lines)
    dest = bug_bf.bootstrap_defect(
        root, inc_id, related, text, stage, kind=kind,
        dry_run=not apply, source_mode="solution", report_appendix=appendix)
    return {
        "status": "ok",
        "requirement": req_id,
        "id": inc_id,
        "kind": kind,
        "related": related,
        "node_root": _rel_if_under(root, dest),
        "written": bool(apply),
    }


def close_requirement_increment(root: Path, *, req_id: str, inc_id: str,
                                apply: bool = False) -> dict:
    """`atlas solution requirement close`：校验回推/重写核验并推进节点为 `已收口`。"""
    root = Path(root).resolve()
    bug_rec = _load_sibling("bug_record", "_atlas_solution_bug_record")
    fw = _load_sibling("fact_writeback", "_atlas_solution_fact_writeback")
    wf = _wf_plan_layer()
    if not bug_rec.is_federated_solution_root(root):
        raise SolutionError("仅允许在合法 federated solution 根下执行")
    parent_lay = _LAYOUT.load_layout(root)
    parent_rel = f"{parent_lay.assets_root.resolve().relative_to(root).as_posix()}/requirements/{req_id}"
    parent_resolved = wf.resolve_requirement_root(root, parent_rel)
    if parent_resolved is None:
        raise SolutionError(f"父完整需求落点缺失或非法：{parent_rel}")
    container = "changes" if inc_id.startswith("CHG-") else ("bugs" if inc_id.startswith("BUG-") else "")
    if not container or not wf.NODE_ID_PATTERNS[container].fullmatch(inc_id):
        raise SolutionError(f"--id 非法：{inc_id!r}（须匹配 CHG-YYYYMMDD-NN 或 BUG-YYYYMMDD-NN）")
    node_dir = parent_resolved / container / inc_id
    if node_dir.is_symlink() or not node_dir.is_dir():
        raise SolutionError(f"增量节点不存在或为 symlink：{_rel_if_under(root, node_dir)}")
    fields = wf.read_requirement_fields(node_dir)
    kind = fields.get("类型") or ""
    status = fields.get("状态") or ""
    if status == "已收口":
        return {"status": "ok", "requirement": req_id, "id": inc_id,
                "kind": kind, "status_advanced": False, "already_closed": True}
    if status not in ("已确认", "已拆"):
        raise SolutionError(f"增量节点状态须 ∈ {{已确认, 已拆}}：实际 {status!r}")
    record = bug_rec.read_record(node_dir)
    if record is None:
        raise SolutionError(f"增量节点缺合法 record.json：{_rel_if_under(root, node_dir)}")
    rec_findings = bug_rec.validate_record(record, requirement_root=node_dir, root=root)
    if rec_findings:
        raise SolutionError("record.json 非法：" + "；".join(rec_findings))
    allowed_backflow = ("applied", "not_applicable") if kind == "缺陷" else ("applied",)
    if record.get("backflow_status") not in allowed_backflow:
        raise SolutionError(
            f"增量节点 backflow_status 须 ∈ {allowed_backflow}：实际 {record.get('backflow_status')!r}")
    merge_diag = None
    if kind == "需求变更":
        merge_diag = fw.verify_change_merged_into_base(
            root, parent_resolved, node_dir, allow_legacy_heading=False)
        if merge_diag["status"] != "ok":
            return {
                "status": "conflict",
                "requirement": req_id,
                "id": inc_id,
                "kind": kind,
                "code": merge_diag["code"],
                "message": fw._format_merge_conflict_message(inc_id, merge_diag),
                "merge_check": merge_diag,
                "status_advanced": False,
            }
    if not apply:
        return {"status": "ok", "requirement": req_id, "id": inc_id,
                "kind": kind, "status_advanced": False, "written": False,
                "merge_check": merge_diag}
    merged_files: list[str] = []
    if kind == "需求变更":
        merge_res = fw.merge_change_into_base(root, node_dir, allow_legacy_heading=False)
        if merge_res.get("status") != "ok":
            return {
                "status": "conflict",
                "requirement": req_id,
                "id": inc_id,
                "kind": kind,
                "code": merge_res.get("code"),
                "message": fw._format_merge_conflict_message(inc_id, merge_res),
                "merge_check": merge_res,
                "status_advanced": False,
            }
        merged_files = list(merge_res.get("files") or [])
    node_doc = node_dir / "requirement.md"
    raw_text = node_doc.read_text(encoding="utf-8")
    advanced = fw._advance_status_line(raw_text)
    if advanced is None:
        raise SolutionError(f"无法推进状态行：{node_doc}")
    node_doc.write_text(advanced, encoding="utf-8", newline="\n")
    return {"status": "ok", "requirement": req_id, "id": inc_id, "kind": kind,
            "status_advanced": True, "written": True, "merged_files": merged_files}


def check_solution(root: Path, strict: bool = False,
                   lenient: bool = False,
                   allow_unverifiable_chain: bool = False) -> dict:
    root = Path(root).resolve()
    data = load_manifest(root)
    results: list[dict] = []
    # 带码的错误面（B-0 只登记形态类 FAIL；完整 v2 报告 schema 随 C 批）。
    errors: list[dict] = []
    warnings: list[dict] = []
    info: list[dict] = []
    downgrades: list[dict] = []
    level = "FAIL" if strict else "WARN"
    add = lambda name, status, detail: results.append(
        {"check": name, "status": status, "detail": detail})
    conflicts = _LAYOUT.facts_paths(root / _assets_root(root)).conflicts()
    if conflicts:
        add("产品事实落点", "FAIL", "；".join(conflicts))
        errors.append({"code": "facts_layout_conflict", "message": "；".join(conflicts),
                       "path": None})

    # §3.2 ⓪：当前锁优先，一红即短路（不读历史、后面五段全进 `not_run[]`）。
    lock, lock_fatal, lock_infos, chain_issue = _layer0_lock(root)
    info.extend(lock_infos)
    if chain_issue:
        add("锁历史", "FAIL", chain_issue["message"])
        errors.append({"code": chain_issue["code"], "message": chain_issue["message"],
                       "path": chain_issue["path"]})
    if lock_fatal:
        add("锁解析", "FAIL", lock_fatal["message"])
        errors.append({"code": lock_fatal["code"], "message": lock_fatal["message"],
                       "path": lock_fatal["path"]})
        _sort_report_arrays(errors, warnings, info, downgrades)
        return {"schema_version": 2, "solution": data["solution"],
                "mode": data["mode"], "overall": "FAIL", "checks": results,
                "errors": errors, "warnings": warnings, "info": info,
                "downgrades": downgrades, "not_run": list(NOT_RUN_SEGMENTS),
                "e2e": None}

    add("清单 schema", "PASS", f"{data['solution']} / {data['mode']} / {len(data['members'])} 成员")
    if data.get("requirements"):
        for item in validate_requirement_layer(root, data):
            add("跨仓需求", item["level"], item["detail"])
            row = {"code": item["code"], "message": item["detail"],
                   "path": item.get("path")}
            if item["level"] == "FAIL":
                errors.append(row)
            elif item["level"] == "WARN":
                warnings.append(row)
        try:
            for rid in _parent_closable_ids(root, data):
                add("父需求", "WARN",
                    f"父需求 {rid} 关联成员卡已全部归档且 completed，可人工置父落点状态为「已收口」")
        except Exception:  # noqa: BLE001 - 提示性检查不咬主判据
            pass
    if not _is_git(root):
        add("solution 根", level, "不是 git 仓；成员 untracked 没有基线，建议先 git init")
    rc, cfg_out, _ = _git(root, "config", "--get", "status.showUntrackedFiles")
    if rc == 0 and cfg_out.strip().lower() == "no":
        add("git 配置", level,
            "status.showUntrackedFiles=no 会盲掉 atlas_check / e2e_console")
    if data.get("unknown"):
        add("清单未知键", "WARN", "；".join(data["unknown"]))
    if data.get("requirements"):
        try:
            task_core = _load_sibling("solution_task", "_atlas_solution_task_check")
            seen: set[tuple[str, str, str, str]] = set()
            for f in task_core.task_findings(root, data):
                key = (f["code"], f["requirement"], f["member"], f["ac"])
                if key in seen:
                    continue
                seen.add(key)
                add("跨仓任务", f["level"], f["detail"])
        except Exception as exc:  # noqa: BLE001 - 对账不可用要显式出声
            add("跨仓任务", "WARN", f"对账不可用: {type(exc).__name__}: {exc}")
        for req in data.get("requirements") or []:
            if req.get("unknown"):
                add("跨仓任务", "WARN",
                    f"{req['id']} 未知键: {'、'.join(req['unknown'])}")

    # 父仓跨仓 E2E（RFC-20261108-02 一期）：索引存在性 / 选择器 / 引用 / 接线 / 需求列一致性。
    e2e_audit = None
    try:
        e2e_core = _load_sibling("solution_e2e", "_atlas_solution_e2e")
        e2e_audit = e2e_core.check(root, data)
        for item in e2e_audit["checks"]:
            add(item["check"], item["status"], item["detail"])
    except Exception as exc:  # noqa: BLE001 - 专门检查不可用必须出声
        add("父仓 E2E", "FAIL", f"检查不可用: {type(exc).__name__}: {exc}")

    contracts_now = contract_states(root, data)
    if lock is not None:
        tracking = lock_tracking(root)
        if not tracking["tracked"]:
            add("契约锁跟踪", level,
                f"{LOCK_NAME} 未被父仓 Git 跟踪；CI 无法从父仓 commit 还原锁定版本")
        elif tracking["consistent"] is False:
            add("契约锁跟踪", level,
                f"{LOCK_NAME} 与父仓 HEAD 不一致；请提交锁文件后再跑 CI")
    if lock is None:
        add("契约锁", level, f"缺少 {LOCK_NAME}；运行 atlas solution lock --update")
    else:
        for s in data["members"]:
            prev = _lock_member(lock, s["name"])
            cur = member_state(root, s)
            if prev is None:
                add(f"锁/{s['name']}", level, "锁中没有该成员")
                continue
            if not prev.get("head"):
                add(f"锁/{s['name']}", level, "锁中没有 commit，无法复现成员版本")
            if prev.get("head") != cur.get("head"):
                add(f"锁/{s['name']}", level,
                    f"HEAD 漂移：锁定 {str(prev.get('head'))[:12]} → 当前 {str(cur.get('head'))[:12]}")
            # CI 可按父仓锁直接检出 commit。写锁时仍要求命名分支。
            pinned = (cur["branch"] == "HEAD" and cur["dirty"] == []
                      and cur["head"] and cur["head"] == prev.get("head"))
            if prev.get("branch") != cur.get("branch") and not pinned:
                add(f"锁/{s['name']}", level,
                    f"分支漂移：锁定 {prev.get('branch')!r} → 当前 {cur.get('branch')!r}")
            # D4：两端都有摘要键才比摘要，否则比 commit；文案打印实际比较的键与值
            # （只比 commit 时两个值可能相同，读者看不出判据）。
            prev_digest = _baseline_digest(prev.get("atlas_baseline_digest"))
            cur_digest = cur.get("atlas_baseline_digest")
            if prev_digest and cur_digest:
                base_key = "atlas_baseline_digest"
                prev_base, cur_base = prev_digest, cur_digest
            else:
                base_key = "atlas_baseline"
                prev_base = prev.get("atlas_baseline")
                cur_base = cur.get("atlas_baseline")
            if prev_base != cur_base:
                add(f"锁/{s['name']}", level,
                    f"成员 Atlas baseline 漂移（{base_key}）：锁定 {str(prev_base)[:12]} → "
                    f"当前 {str(cur_base)[:12]}")
            if prev.get("path") != s["path"]:
                add(f"锁/{s['name']}", level,
                    f"锁中 path={prev.get('path')!r} 与清单 {s['path']!r} 不一致")
            manifest_url = s.get("url") or ""
            lock_url = prev.get("url") or ""
            if not manifest_url and not lock_url:
                if strict:
                    add(f"锁/{s['name']}", "FAIL",
                        "清单与锁都没有 url；新机器 / CI 无法 bootstrap 成员")
            elif lock_url != manifest_url:
                add(f"锁/{s['name']}", level,
                    "锁中 url 与清单不一致；重新执行 lock --update 并提交")
        for c in contracts_now:
            prev = _lock_contract(lock, c["id"])
            if prev is None:
                add(f"锁/契约 {c['id']}", level, "锁中没有该契约")
                continue
            for side in ("producer_sha256", "consumer_sha256"):
                if prev.get(side) != c[side]:
                    add(f"锁/契约 {c['id']}", level, f"{side} 漂移（需人工确认跨仓影响）")
        member_names = {m["name"] for m in data["members"]}
        contract_ids = {c["id"] for c in contracts_now}
        for lm in lock.get("members") or []:
            if lm.get("name") not in member_names:
                add("锁", level, f"锁中成员已不在清单: {lm.get('name')}")
        for lc in lock.get("contracts") or []:
            if lc.get("id") not in contract_ids:
                add("锁", level, f"锁中契约已不在清单: {lc.get('id')}")
    _check_definition_lock(root, data, lock, add,
                           allow_unverifiable=allow_unverifiable_chain,
                           downgrades=downgrades)
    # 锁摘要单调性（B-0：rollback / digest_removed；C：waiver_baseline_drift）。
    _check_manifest_digests(root, lock, add, errors)
    _check_acceptance_cutover(data, lock, add)
    # 切点评审门槛（RFC v19/阻断 2，V-20⑥）：判序**先空后形态**，两码互斥。
    # 空值只对「晚于默认切点」报 `unreviewed`，绝不能落到 `malformed`；
    # 形态坏则只报 `malformed`，不再重复算「缺 review」。
    cutover = data.get("acceptance_cutover")
    review = data.get("acceptance_cutover_review")
    late = False
    if cutover:
        try:
            late = (datetime.strptime(str(cutover), "%Y-%m-%d").date()
                    > datetime.strptime(ACCEPTANCE_CUTOVER_DEFAULT, "%Y-%m-%d").date())
        except ValueError:
            late = False
    if late and not review:
        detail = (f"acceptance_cutover_unreviewed: 清单 cutover={cutover} 晚于包级默认 "
                  f"{ACCEPTANCE_CUTOVER_DEFAULT}，但没有 acceptance_cutover_review；"
                  "用 --anchor-review 重写清单或把切点改回默认")
        add("acceptance_cutover 评审号", "FAIL", detail)
        errors.append({"code": "acceptance_cutover_unreviewed",
                       "message": detail, "path": MANIFEST_NAME})
    elif review and not REVIEW_ID_RE.fullmatch(str(review)):
        detail = (f"acceptance_cutover_review_malformed: 清单 acceptance_cutover_review="
                  f"{review!r} 不符合 REVIEW-YYYYMMDD-NN（REVIEW-\\d{{8}}-\\d{{2}}）；"
                  "改清单后重跑 lock --update")
        add("acceptance_cutover 评审号", "FAIL", detail)
        errors.append({"code": "acceptance_cutover_review_malformed",
                       "message": detail, "path": MANIFEST_NAME})
    # S-54-B0：改根与改切点共用同一 REVIEW-ID ⇒ 两个决策类别串味。
    _check_review_reused(data, lock, add, errors)
    # ⓪-2 / ⓪-3 / ⓪-4 + 封条路径宇宙 / 状态机 / 续签链（C 批）
    _check_roots(root, lock, data, add, errors)
    if lock is not None:
        try:
            seal_roots, _ = historical_roots(root)
            seal_findings = _SEAL.analyze(
                root, data, lock, seal_roots,
                bind_from=SEAL_UPSTREAM_BIND_FROM)
        except (ChainUnverifiable, LockHistoryUnparsable):
            seal_findings = []
        except _SEAL.SealError as exc:
            add("封条", "FAIL", f"seal_unparsable: {exc}")
            errors.append({"code": "seal_unparsable", "message": str(exc),
                           "path": None})
            seal_findings = []
        for item in seal_findings:
            status = "FAIL" if item["severity"] == "error" else "WARN"
            add("封条", status, item["message"])
            target = errors if item["severity"] == "error" else warnings
            row = {"code": item["code"], "message": item["message"],
                   "path": item.get("path")}
            if item.get("detail") is not None:
                row["detail"] = item["detail"]
            target.append(row)
    # 注入点：定义源产品事实的 prd_schema 档位与证据列（§1.5）——只支持 2，低于即 FAIL。
    if data.get("definition"):
        rel = data["definition"]["path"]
        prd_file = root / rel
        if prd_file.is_file():
            prd_text = prd_file.read_text(encoding="utf-8")
            for status, detail in prd_schema_findings(prd_text, rel):
                add("PRD 证据列", status, detail)
    # D 批：crosswalk 检查族 + §五-b 契约 AC + 被引用成员 PRD 的证据列（§1.5 第 7 条、§2.1）。
    for item in _crosswalk_and_contract_checks(root, data):
        status = "FAIL" if item["severity"] == "error" else "WARN"
        add("跨仓 crosswalk", status, item["message"])
        row = {"code": item["code"], "message": item["message"],
               "path": item.get("path")}
        if item.get("detail") is not None:
            row["detail"] = item["detail"]
        (errors if item["severity"] == "error" else warnings).append(row)
    for c in contracts_now:
        missing = [side for side in ("producer_sha256", "consumer_sha256")
                   if c[side] == "missing"]
        if missing:
            add(f"契约 {c['id']}", level,
                "文件缺失：" + "、".join(side.replace("_sha256", "") for side in missing))

    for m in data["members"]:
        s = member_state(root, m)
        prefix = f"成员 {s['name']}"
        if not s["exists"]:
            if lenient:
                add(prefix, "SKIP",
                    f"member_workspace_absent: 路径不存在 {s['path']}（--lenient 跳过）")
            else:
                add(prefix, level, f"member_workspace_absent: 路径不存在: {s['path']}")
            continue
        if s["escaped"]:
            add(prefix, level, "成员路径 resolve 后逃逸出 solution 根（symlink？）")
        if not s["git"]:
            add(prefix, level, "不是 git 仓")
        if not s["atlas_assets"]:
            add(prefix, "WARN", "未装线束：该成员仓还没运行 atlas init（--member 只登记路径，"
                "不代为初始化）。在成员仓运行 atlas init 后回父仓重跑 atlas solution check。")
        elif member_onboarding(root / s["path"]) != "done":
            # 两档分开（RFC-20261214-02 R6b / issue #86 附三 #2）：`atlas init` 之后
            # 「未检测到 Atlas 资产」就消失了，但成员里还是模板——把「装了」和「开了」分开说。
            add(prefix, "WARN", "已装线束·未开户：在成员仓对 Agent 说「接入 Atlas 工作流」"
                "（存量项目 /atlas-apply adopt）完成开户后，回父仓重跑 atlas solution check。")
        if s["ignored"]:
            add(prefix, level, "成员路径命中 ignore：" + "、".join(s["ignored"]))
        if s["tracked"]:
            add(prefix, level, f"成员路径已被 solution 仓跟踪（{len(s['tracked'])} 条，疑似 gitlink）")
        if strict and s["git"]:
            if s["dirty"] is None:
                add(prefix, "FAIL", "无法判断工作区是否 dirty（git status 失败）")
            elif s["dirty"]:
                add(prefix, "FAIL",
                    f"工作区有 {len(s['dirty'])} 处未提交改动；strict 要求成员干净")
        if s.get("unknown"):
            add(prefix, "WARN", "成员未知键：" + "、".join(s["unknown"]))

    # 定义源可以是任意产品事实域文件（B 批 §4.1）；只认清单里的 path。
    fp = _LAYOUT.facts_paths(Path(root) / _assets_root(root))
    prd_rel = str((data.get("definition") or {}).get("path")
                  or fp.domain("solution").relative_to(root).as_posix())
    for rel in (".atlas", f"{_assets_root(root)}/stack-profile.yaml",
                fp.global_file.relative_to(root).as_posix(), prd_rel):
        if not (root / rel).exists():
            add(f"solution 资产 {rel}", "WARN", "缺失")
    prd = root / prd_rel
    if prd.is_file() and "[必填" in prd.read_text(encoding="utf-8", errors="replace"):
        add(Path(prd_rel).name, "WARN", "仍是模板骨架（含 [必填] 占位），需补齐完整域产品事实")
    # 全局 PRD 仍是骨架也要出声（RFC-20261214-02 R1）：它是产品级需求源，域级填完
    # 之后最容易漏掉的一份。
    global_prd = fp.global_file
    if global_prd.is_file():
        try:
            if _global_prd_is_skeleton(global_prd.read_text(encoding="utf-8", errors="replace"),
                                       str(data.get("solution") or ""),
                                       str(_front_matter_of(
                                           global_prd.read_text(encoding="utf-8",
                                                                errors="replace")
                                       ).get("date") or "")):
                add(global_prd.name, "WARN", "全局产品事实仍是开户骨架（只有 §五）；"
                    "按模板写全一～十一章后按完整形态校验")
        except OSError:
            pass
    profile = root / _assets_root(root) / "stack-profile.yaml"
    if profile.is_file():
        profile_text = profile.read_text(encoding="utf-8", errors="replace")
        if any(p in profile_text for p in _PROFILE_PLACEHOLDERS):
            add("stack-profile.yaml", "WARN",
                "仍是通用模板（含 <产品名>/<app 标识>），需换成 solution 画像")
    if any(r["status"] == "FAIL" for r in results):
        overall = "FAIL"
    elif any(r["status"] == "WARN" for r in results):
        overall = "WARN"
    else:
        overall = "PASS"
    # RFC §3.2 报告 schema：固定顶层键；数组排序键 `(code, path)`（`null` 排最前），
    # `downgrades[]` 用 `(code, scope, path)`（冻结基线 §5.2，v40）。正常跑完 `not_run[]` 为空数组。
    _sort_report_arrays(errors, warnings, info, downgrades)
    return {"schema_version": 2, "solution": data["solution"], "mode": data["mode"],
            "overall": overall, "checks": results, "errors": errors,
            "warnings": warnings, "info": info, "downgrades": downgrades,
            "not_run": [], "e2e": e2e_audit}


class FixRefused(ValueError):
    """`--fix-acs` 守卫拒绝 / 写回不安全（CLI exit 1，不是清单 schema 错误）。"""


_ACS_LINE = re.compile(r"^(?P<prefix>\s*acs:)(?P<value>.*)$")
_ACS_SEP = re.compile(r"([,、，])")


def _split_acs_core(core: str) -> tuple[list[str], list[str]]:
    parts = _ACS_SEP.split(core)
    tokens = parts[0::2]
    seps = parts[1::2] + [""]
    return tokens, seps


def _acs_token_set(core: str) -> set[str]:
    return {tok.strip() for tok in _split_acs_core(core)[0] if tok.strip()}


def _rebuild_acs_core(core: str, drop: set[str]) -> str:
    tokens, seps = _split_acs_core(core)
    kept = [i for i, tok in enumerate(tokens)
            if tok.strip() and tok.strip() not in drop]
    out: list[str] = []
    for n, i in enumerate(kept):
        out.append(tokens[i])
        if n < len(kept) - 1:
            out.append(seps[i])
    return "".join(out)


def _acs_blocks(lines: list[str]) -> list[dict]:
    """按 `requirements:` 段扫描 `  - id:` 块；只取定位所需信息，不做 YAML 解析。"""
    blocks: list[dict] = []
    in_req = False
    block: dict | None = None
    for idx, raw in enumerate(lines):
        noeol = raw.rstrip("\r\n")
        if re.match(r"^requirements:\s*$", noeol):
            in_req, block = True, None
            continue
        if not in_req:
            continue
        if re.match(r"^\S", noeol):
            in_req, block = False, None
            continue
        m = re.match(r"^  - id:\s*([^#\s]+)\s*$", noeol)
        if m:
            block = {"id": m.group(1), "acs": [], "member": None}
            blocks.append(block)
            continue
        if block is None:
            continue
        if noeol.startswith("    acs:") and _ACS_LINE.match(noeol):
            block["acs"].append(idx)
        mm = re.match(r"^    member:\s*(\S+)\s*$", noeol)
        if mm:
            block["member"] = mm.group(1)
    return blocks


def _locate_acs_line(block: dict, req: dict, lines: list[str]) -> tuple[int, str, str]:
    """返回 (行号, 去掉前导空白的 core, 前导空白)；无法唯一定位即拒绝。"""
    if len(block["acs"]) != 1:
        raise FixRefused(
            f"requirement={req['id']}：原始文本中 `acs:` 行出现 {len(block['acs'])} 次，"
            "无法唯一定位；不修复、不半写。请手工改成单行 `acs:`")
    idx = block["acs"][0]
    body = strip_inline_comment(lines[idx].rstrip("\r\n"))
    m = _ACS_LINE.match(body)
    if m is None:
        raise FixRefused(f"requirement={req['id']}：`acs:` 行无法解析（第 {idx + 1} 行）")
    core = m.group("value")
    lead = core[:len(core) - len(core.lstrip())]
    core = core[len(lead):]
    tokens = [t.strip() for t in _split_acs_core(core)[0] if t.strip()]
    if tokens != req["acs"]:
        raise FixRefused(
            f"requirement={req['id']}：`acs:` 行与清单解析结果对不上"
            f"（行内 {tokens} ≠ 清单 {req['acs']}）；不猜，请人工核对")
    return idx, core, lead


def fix_acs(root: Path, data: dict, apply: bool = False) -> dict:
    """行级保字节移除悬空 AC（#50）；不重生成清单，不碰其它行。

    守卫顺序：定义源不可用 ⇒ 目标行无法唯一定位 ⇒ 删空某条 requirement。
    定义源判据与 `check_solution` 同源（`solution_task.ac_source_status`）。
    """
    root = Path(root).resolve()
    task_core = _load_sibling("solution_task", "_atlas_solution_task_fix")
    assets_root = _assets_root(root)
    reqs = data.get("requirements") or []
    if not reqs:
        return {"apply": apply, "removals": []}
    source = task_core.ac_source_status(root, data, assets_root)
    if source["state"] == "source_unavailable":
        raise FixRefused(source["findings"][0]["detail"])
    defs = task_core._ac_defs(root, data, assets_root)

    path = manifest_path(root)
    lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    blocks = _acs_blocks(lines)
    by_id: dict[str, list[dict]] = {}
    for req in reqs:
        by_id.setdefault(req["id"], []).append(req)

    edits: list[tuple[int, str]] = []
    removals: list[dict] = []
    for rid, rows in by_id.items():
        matched = [b for b in blocks if b["id"] == rid]
        if len(matched) != 1:
            raise FixRefused(
                f"requirement={rid}：清单原始文本中同 id 块出现 {len(matched)} 次，"
                "无法唯一定位 `acs:` 行；不修复、不半写")
        req, block = rows[0], matched[0]
        if block["member"] not in (None, req["member"]):
            raise FixRefused(
                f"requirement={rid}：`- id:` 块 member={block['member']!r} 与清单 "
                f"{req['member']!r} 不一致；不猜，请人工核对")
        idx, core, lead = _locate_acs_line(block, req, lines)
        drop = {ac for ac in req["acs"] if ac not in defs}
        if not drop:
            continue
        if not (_acs_token_set(core) - drop):
            raise FixRefused(
                f"requirement={rid} 唯一 AC 已悬空；拒绝清空。"
                "请补 PRD 定义行，或手工删除整条 requirement（工具不代删）")
        raw = lines[idx]
        eol = raw[len(raw.rstrip("\r\n")):]
        body = strip_inline_comment(raw.rstrip("\r\n"))
        comment = raw.rstrip("\r\n")[len(body):]
        prefix = _ACS_LINE.match(body).group("prefix")
        edits.append((idx, prefix + lead + _rebuild_acs_core(core, drop) + comment + eol))
        for ac in sorted(drop):
            removals.append({"requirement": rid, "member": req["member"],
                             "ac": ac, "line": idx + 1})

    result = {"apply": apply, "removals": removals}
    if not apply or not edits:
        return result

    new_lines = list(lines)
    for idx, new in edits:
        new_lines[idx] = new
    changed = {idx for idx, _ in edits}
    original = path.read_bytes()
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write("".join(new_lines))
        tmp.replace(path)
        written = path.read_bytes().decode("utf-8").splitlines(keepends=True)
        if len(written) != len(lines) or any(
                a != b for i, (a, b) in enumerate(zip(lines, written))
                if i not in changed):
            raise FixRefused("写回后逐字节比对失败，已回滚（非目标行发生变化）")
    except Exception:
        path.write_bytes(original)
        raise
    finally:
        tmp.unlink(missing_ok=True)
    return result


def diff_solution(root: Path) -> dict:
    """只读对账：每个成员相对锁的提交、diffstat 与工作区改动。"""
    root = Path(root).resolve()
    data = load_manifest(root)
    lock = read_lock(root)
    members: list[dict] = []
    for m in data["members"]:
        path = (root / m["path"]).resolve()
        prev = _lock_member(lock, m["name"]) or {}
        entry = {
            "name": m["name"],
            "path": m["path"],
            "git": _is_git(path),
            "branch": None,
            "head": None,
            "locked_head": prev.get("head"),
            "lock_commit_present": None,
            "commits": [],
            "diffstat": [],
            "staged": [],
            "unstaged": [],
            "worktree": [],
            "worktree_ok": None,
        }
        if entry["git"]:
            entry["branch"] = _branch(path)
            entry["head"] = _head(path)
            locked = prev.get("head")
            if locked:
                rc, _, _ = _git(path, "cat-file", "-e", f"{locked}^{{commit}}")
                entry["lock_commit_present"] = rc == 0
                if rc == 0 and locked != entry["head"]:
                    entry["commits"] = _git_lines(
                        path, "log", "--oneline", "--max-count=50",
                        f"{locked}..HEAD") or []
                    entry["diffstat"] = _git_lines(
                        path, "diff", "--stat", f"{locked}..HEAD") or []
            entry["staged"] = _git_lines(path, "diff", "--cached", "--stat") or []
            entry["unstaged"] = _git_lines(path, "diff", "--stat") or []
            worktree = _status_lines(path)
            entry["worktree_ok"] = worktree is not None
            entry["worktree"] = worktree or []
        members.append(entry)
    return {"solution": data["solution"], "mode": data["mode"], "members": members}


def has_apply_seal(root: Path) -> bool:
    """仓内是否存在封条（`<assets_root>/reviews/apply/**/*.seal.json`，RFC §3.3）。

    有封条 ⇒ 必须严格态；`--lenient` 只允许在尚无封条时使用（只有锁不拒绝，Q-6）。
    """
    root = Path(root)
    base = root / _assets_root(root) / "reviews" / "apply"
    if not base.is_dir():
        return False
    return any(base.rglob("*.seal.json"))


# ---------------------------------------------------------------- 封条写侧装配（§10 已迁出）
# 2026-11-17 P4/§10：`select_seal_path` / `freeze_seal` / `reanchor_seal` / `render_*`
# 无入边，迁到 `solution_seal_ops.py`。它需要的辅助函数仍在本模块，故在本文件定义完成后
# 加载并注入依赖（不反向 import，避免环）。模块名带本实例名，避免同一进程内不同加载器
# （`_atlas_solution_core` / `_atlas_solution_test`）互相覆盖。
def _install_seal_ops():
    name = f"{__name__}__seal_ops"
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).with_name("solution_seal_ops.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    for dep in ("SolutionError", "_assets_root", "_SEAL", "read_lock", "lock_path",
                "LOCK_NAME", "_head"):
        setattr(mod, dep, globals()[dep])
    return mod


_SEAL_OPS = _install_seal_ops()

select_seal_path = _SEAL_OPS.select_seal_path
_write_lock_doc = _SEAL_OPS._write_lock_doc
freeze_seal = _SEAL_OPS.freeze_seal
reanchor_seal = _SEAL_OPS.reanchor_seal
render_status = _SEAL_OPS.render_status
render_check = _SEAL_OPS.render_check
render_diff = _SEAL_OPS.render_diff
