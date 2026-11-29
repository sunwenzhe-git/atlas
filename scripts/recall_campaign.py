#!/usr/bin/env python3
"""RFC-20261127-03 E3：off/base/candidate 宿主三臂 campaign。

adapter 协议（argv 数组，shell=False）：
  probe                                      # 全局就绪；off 净化后加任务参数做残留探针
  run --task ID --arm ARM --run-id ID --attempt N --prompt TEXT --out DIR
  collect --task ID --arm ARM --run-id ID --attempt N --out DIR  # 输出一个结果对象

collect 的 artifacts 是 {相对路径: sha256}；transcript 必须登记为 artifacts["transcript"]。
可选 task.reliability_k=3 显式登记可靠性子集；其余任务每臂只跑一次。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

SCHEMA_VERSION = 1
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ARMS = ("off", "base", "candidate")
RESULT_FIELDS = {
    "schema_version", "run_id", "task_id", "prediction_digest", "arm", "session_id", "prompt_sha",
    "host_toolset_sha", "atlas_exposure_sha", "attempt", "status", "artifacts",
    "transcript_sha", "usage", "domain",
}
THRESHOLD_KEYS = {
    "escaped_defect_max_increase", "task_success_min_decrease",
    "production_hard_miss_non_increasing", "production_over_relative_increase_max",
    "advisory_over_relative_increase_max", "over_growth_requires_recall_improvement",
    "false_positive_rate_max", "waiver_rate_budget", "skip_bypass_rate_max",
    "human_review_median_increase_minutes_max", "human_review_p90_increase_minutes_max",
    "injected_chars_p90_max", "token_p90_relative_increase_max",
    "wall_time_p90_relative_increase_max", "measurement_coverage_min",
    "weak_base_rate_max", "domain_holdout_regression_allowed",
}
BOOL_THRESHOLDS = {
    "production_hard_miss_non_increasing", "over_growth_requires_recall_improvement",
    "domain_holdout_regression_allowed",
}
REQUIRED_CAPABILITIES = {
    "fresh_session", "neutral_prompt", "artifact_collection", "transcript_collection",
    "tool_boundary", "blinded_labels",
}
# 所有权单源：install.py 的 pkg_dirs + 包级文件；项目自有的 tasks/spec/config/runs 不在此列。
ATLAS_PACKAGE_DIRS = (
    "shared", "rings", "apply", "scripts", "templates", "adapters", "validators",
    "patches", "_support", "extensions",
)
ATLAS_PACKAGE_FILES = ("LICENSE", "NOTICE", "package.json", "MANIFEST.json", "VERSION")
SKILL_ROOTS = (".agents/skills", ".claude/skills", ".codex/skills")
AGENT_ROOTS = (".agents", ".claude/agents", ".codex/agents")
ATLAS_START = "<!-- ATLAS:START -->"
ATLAS_END = "<!-- ATLAS:END -->"
ATLAS_IGNORE_BLOCK = (
    "# atlas：装配包不入库；规范与任务账本入库（install.py 幂等维护）\n"
    ".atlas/*\n!.atlas/tasks/\n!.atlas/spec/\n"
)
PYTEST_MARKERS = (
    "[pytest]\nmarkers =\n    ac: mark test with AC ID for traceability\n"
)
PYTEST_APPEND = "\nmarkers =\n    ac: mark test with AC ID for traceability\n"
EMPTY_EXPOSURE_SHA = hashlib.sha256(b"[]").hexdigest()


class CampaignError(RuntimeError):
    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def _fail(message: str, code: int = 2) -> None:
    raise CampaignError(message, code)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_sha(value: object) -> str:
    return _sha(json.dumps(value, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    out: dict = {}
    for key, value in pairs:
        if key in out:
            _fail(f"JSON 重复键：{key}")
        out[key] = value
    return out


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        _fail(f"读 JSON {path} 失败：{exc}")


def _mapping(value: object, label: str) -> dict:
    if not isinstance(value, dict):
        _fail(f"{label} 必须为对象")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        _fail(f"{label} 必须为非空字符串且不含 NUL")
    return value


def _id(value: object, label: str) -> str:
    value = _text(value, label)
    if not ID_RE.fullmatch(value):
        _fail(f"{label} ID 形状非法：{value!r}")
    return value


def _digest(value: object, label: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        _fail(f"{label} 必须为 sha256")
    return value


def _number(value: object, label: str, *, integer: bool = False) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{label} 必须为数字")
    if not math.isfinite(value) or value < 0 or (integer and not isinstance(value, int)):
        _fail(f"{label} 必须为非负{'整数' if integer else '有限数'}")
    return value


def _safe_rel(value: object, label: str) -> str:
    value = _text(value, label)
    posix, windows = PurePosixPath(value), PureWindowsPath(value)
    if (posix.is_absolute() or windows.is_absolute() or windows.drive or "\\" in value
            or any(part in ("", ".", "..") for part in value.split("/"))):
        _fail(f"{label} 路径非法/逃逸：{value!r}")
    return value


def _argv(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or not value:
        _fail(f"{label} 必须为非空 argv 数组")
    for item in value:
        _text(item, f"{label}[]")
    # 数组是唯一协议；拒绝不可无损 shlex 往返的参数，避免下游二次拆分改变语义。
    if shlex.split(shlex.join(value)) != value:
        _fail(f"{label} 无法无损 shlex 往返")
    return list(value)


def load_manifest(path: Path) -> dict:
    """严格加载 schema 1；预算批准状态保留给 run_campaign 统一返回 exit 3。"""
    try:
        raw = path.read_bytes()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        _fail(f"读 manifest {path} 失败：{exc}")
    data = _mapping(data, "manifest")
    if type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA_VERSION:
        _fail(f"manifest.schema_version 必须为 {SCHEMA_VERSION}")
    _text(data.get("host_ref"), "host_ref")
    if data["host_ref"].startswith("-"):
        _fail("host_ref 不得以 - 开头")
    _digest(data.get("model_config_sha"), "model_config_sha")
    _digest(data.get("host_toolset_sha"), "host_toolset_sha")
    _digest(data.get("registry_sha256"), "registry_sha256")
    _digest(data.get("blinding_mapping_sha256"), "blinding_mapping_sha256")
    _text(data.get("rubric_version"), "rubric_version")
    split = _mapping(data.get("split"), "split")
    if split.get("method") != "closed_at_chronological" or split.get("holdout") != "last30":
        _fail("split 必须为 closed_at_chronological + last30")
    fraction = _number(split.get("development_fraction"), "split.development_fraction")
    if not 0 < fraction < 1:
        _fail("split.development_fraction 必须在 (0,1)")
    _id(split.get("domain_holdout"), "split.domain_holdout")
    if split.get("reliability_k") != 3:
        _fail("split.reliability_k 必须为 3")
    subset = split.get("reliability_subset")
    if not isinstance(subset, list):
        _fail("split.reliability_subset 必须为 task_id 数组")
    for task_id in subset:
        _id(task_id, "split.reliability_subset[]")

    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        _fail("tasks 必须为非空数组")
    seen: set[str] = set()
    for index, task in enumerate(tasks):
        label = f"tasks[{index}]"
        task = _mapping(task, label)
        task_id = _id(task.get("task_id"), f"{label}.task_id")
        if task_id in seen:
            _fail(f"重复 task_id：{task_id}")
        seen.add(task_id)
        parent = task.get("parent_commit")
        if not isinstance(parent, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", parent):
            _fail(f"{label}.parent_commit 必须为完整 commit sha")
        _text(task.get("prompt"), f"{label}.prompt")
        if "prediction_digest" in task:
            _digest(task["prediction_digest"], f"{label}.prediction_digest")
        if "prediction_digests" in task:
            mapping = _mapping(task["prediction_digests"], f"{label}.prediction_digests")
            for arm, digest in mapping.items():
                if arm not in ARMS:
                    _fail(f"{label}.prediction_digests 含未知 arm：{arm}")
                _digest(digest, f"{label}.prediction_digests.{arm}")
            if "prediction_digest" not in task and not {"base", "candidate"} <= set(mapping):
                _fail(f"{label}.prediction_digests 缺 base/candidate 摘要")
        elif "prediction_digest" not in task:
            _fail(f"{label} 缺 prediction_digest")
        _id(task.get("domain"), f"{label}.domain")
        if type(task.get("reliability_k", 1)) is not int or task.get("reliability_k", 1) not in (1, 3):
            _fail(f"{label}.reliability_k 仅支持 1 或显式 3")
        if (task_id in subset) != (task.get("reliability_k", 1) == 3):
            _fail(f"{label}.reliability_k 与 split.reliability_subset 不一致")

    harness = _mapping(data.get("harness"), "harness")
    _text(harness.get("base"), "harness.base")
    _text(harness.get("candidate"), "harness.candidate")
    if harness["base"].startswith("-") or harness["candidate"].startswith("-"):
        _fail("harness ref 不得以 - 开头")
    if "root" in harness:
        _text(harness["root"], "harness.root")

    thresholds = _mapping(data.get("thresholds"), "thresholds")
    if set(thresholds) != THRESHOLD_KEYS:
        _fail(f"thresholds 必须且只能包含 {sorted(THRESHOLD_KEYS)}")
    for key, value in thresholds.items():
        if key in BOOL_THRESHOLDS:
            if type(value) is not bool:
                _fail(f"thresholds.{key} 必须为 bool")
        else:
            if value is None:
                continue
            _number(value, f"thresholds.{key}")
            if (key.endswith("_rate_max") or key.endswith("_rate_budget") or
                    key.endswith("_relative_increase_max") or key == "measurement_coverage_min") and value > 1:
                _fail(f"thresholds.{key} 必须在 [0,1]")

    exclusions = _mapping(data.get("exclusions"), "exclusions")
    _text(exclusions.get("policy_version"), "exclusions.policy_version")
    _text(exclusions.get("default"), "exclusions.default")
    rules = exclusions.get("rules")
    if not isinstance(rules, list):
        _fail("exclusions.rules 必须为数组")
    for index, rule in enumerate(rules):
        _safe_rel(rule, f"exclusions.rules[{index}]")

    arms = data.get("arms")
    if not isinstance(arms, list) or not arms:
        _fail("arms 必须为非空数组")
    for arm in arms:
        _id(arm, "arms[]")
        if arm not in ARMS:
            _fail(f"未知 arm：{arm}")
    if len(set(arms)) != len(arms):
        _fail("arms 不得重复")

    budget = _mapping(data.get("budget"), "budget")
    if type(budget.get("approved")) is not bool:
        _fail("budget.approved 必须为 bool")
    if budget["approved"]:
        _text(budget.get("approved_by"), "budget.approved_by")
    if type(budget.get("max_runs")) is not int or budget["max_runs"] < 0:
        _fail("budget.max_runs 必须为非负整数")
    _number(budget.get("max_cost"), "budget.max_cost")

    adapter = _mapping(data.get("adapter"), "adapter")
    _text(adapter.get("version"), "adapter.version")
    for key in ("probe", "run", "collect"):
        _argv(adapter.get(key), f"adapter.{key}")
    capabilities = adapter.get("capabilities")
    if not isinstance(capabilities, list):
        _fail("adapter.capabilities 必须为数组")
    for capability in capabilities:
        _text(capability, "adapter.capabilities[]")
    if len(set(capabilities)) != len(capabilities) or not REQUIRED_CAPABILITIES <= set(capabilities):
        _fail(f"adapter.capabilities 缺少：{sorted(REQUIRED_CAPABILITIES - set(capabilities))}")
    return data


def _resolve(root: Path, ref: str) -> str:
    import atlas_eval
    result = atlas_eval._git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
    if result.returncode:
        _fail(f"ref 无法解析：{ref}")
    return result.stdout.strip()


def _resolve_path(raw: str, base: Path) -> Path:
    path = Path(raw).expanduser()
    return (path if path.is_absolute() else base / path).resolve()


def _harness_path(harness: dict, args: argparse.Namespace, manifest_dir: Path) -> Path:
    raw = getattr(args, "harness_root", None) or harness.get("root")
    if not raw:
        import atlas_eval
        return atlas_eval.PKG_ROOT.resolve()
    return _resolve_path(raw, manifest_dir)


def _harness_source(harness: dict, key: str, root: Path, workroot: Path,
                    tracked: list[tuple[Path, Path]]) -> Path:
    ref = harness[key]
    if key == "candidate" and ref == "WORKTREE":
        return root
    sha = _resolve(root, ref)
    import atlas_eval
    dest = workroot / f"harness-{key}"
    return atlas_eval._add_worktree(root, sha, dest, tracked)


def _exposure_signature(source: Path) -> str:
    """装配摘要 + install 实际拷贝但 pkg_digest 未覆盖的 agents/package.json。"""
    import atlas_eval
    assembly, installer = atlas_eval._assembly_signature(source)
    agents = {p.relative_to(source).as_posix(): _sha(p.read_bytes())
              for p in sorted((source / "agents").glob("*.md")) if p.is_file()}
    package = source / "package.json"
    return _json_sha({"assembly": assembly, "installer": installer, "agents": agents,
                      "package_json": _sha(package.read_bytes()) if package.is_file() else None})


def _tree_summary(root: Path) -> dict:
    if root.is_file():
        payload = root.read_bytes()
        return {"sha256": _sha(payload), "files": 1, "bytes": len(payload)}
    hasher = hashlib.sha256()
    files = bytes_seen = 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(names + [d for d in dirs if (Path(directory) / d).is_symlink()]):
            path = Path(directory) / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink():
                payload = b"symlink\0" + os.readlink(path).encode("utf-8")
            else:
                payload = path.read_bytes()
            hasher.update(rel.encode("utf-8") + b"\0" + _sha(payload).encode("ascii") + b"\n")
            files += 1
            bytes_seen += len(payload)
    return {"sha256": hasher.hexdigest(), "files": files, "bytes": bytes_seen}


def _remove(root: Path, rel: str, removed: list[dict]) -> None:
    path = root / rel
    if not path.exists() and not path.is_symlink():
        return
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)
    removed.append({"path": rel, "action": "removed"})


def _write_if_changed(path: Path, text: str, rel: str, removed: list[dict]) -> None:
    old = path.read_text(encoding="utf-8")
    if old == text:
        return
    path.write_text(text, encoding="utf-8")
    removed.append({"path": rel, "action": "stripped_atlas_block",
                    "before_sha256": _sha(old.encode("utf-8")),
                    "after_sha256": _sha(text.encode("utf-8"))})


def _strip_agents(root: Path, tracked: bool, removed: list[dict]) -> None:
    path = root / "AGENTS.md"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    if text.count(ATLAS_START) != 1 or text.count(ATLAS_END) != 1:
        return  # 不成对标记留给残留探针判无效，不猜着删项目内容。
    start = text.index(ATLAS_START)
    end = text.index(ATLAS_END) + len(ATLAS_END)
    if text[end:end + 2] == "\r\n":
        end += 2
    elif text[end:end + 1] == "\n":
        end += 1
    new = text[:start] + text[end:]
    if not tracked and not new.strip():
        _remove(root, "AGENTS.md", removed)
    else:
        _write_if_changed(path, new, "AGENTS.md", removed)


def _strip_gitignore(root: Path, removed: list[dict]) -> None:
    path = root / ".gitignore"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    # 单行 .adapter-out/ 可能是项目自有规则；只删可证明由 Atlas 追加的标记块。
    new = text.replace(ATLAS_IGNORE_BLOCK, "")
    _write_if_changed(path, new, ".gitignore", removed)


def _strip_pytest(root: Path, tracked: bool, removed: list[dict]) -> None:
    path = root / "pytest.ini"
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    if text == PYTEST_MARKERS:
        if tracked:
            _write_if_changed(path, "", "pytest.ini", removed)
        else:
            _remove(root, "pytest.ini", removed)
    elif text.endswith(PYTEST_APPEND):
        _write_if_changed(path, text[:-len(PYTEST_APPEND)], "pytest.ini", removed)


def _strip_pi(root: Path, removed: list[dict]) -> None:
    _remove(root, ".pi/extensions/atlas", removed)
    path = root / ".pi/settings.json"
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return  # 探针负责报告无法确认的残留。
    if not isinstance(data, dict) or not isinstance(data.get("extensions"), list):
        return
    entry = "./extensions/atlas/index.ts"
    if entry not in data["extensions"]:
        return
    text = path.read_text(encoding="utf-8")
    token = json.dumps(entry)
    updated = None
    for match in re.finditer(re.escape(token), text):
        before, after = text[:match.start()], text[match.end():]
        comma = re.match(r"\s*,\s*", after)
        if comma:
            updated = before + after[comma.end():]
            break
        comma = re.search(r",\s*$", before)
        if comma:
            updated = before[:comma.start()] + after
            break
        if len(data["extensions"]) == 1:
            updated = before + after
            break
    if updated is None or json.loads(updated) != {**data, "extensions": [v for v in data["extensions"] if v != entry]}:
        _fail(".pi/settings.json 无法外科式移除 Atlas 扩展登记")
    _write_if_changed(path, updated, ".pi/settings.json", removed)


def _manifest_owns(root: Path, rel: str, baseline: dict[str, str]) -> bool:
    if "/skills/" not in rel:
        return False
    key = "skills/" + rel.split("/skills/", 1)[1]
    files = [p for p in (root / rel).rglob("*") if p.is_file()] if (root / rel).is_dir() else [root / rel]
    if not files:
        return False
    for path in files:
        suffix = path.relative_to(root).as_posix().split("/skills/", 1)[1]
        expected = baseline.get("skills/" + suffix)
        if expected is None or _sha(path.read_bytes()) != expected:
            return False
    return True


def _remove_owned(root: Path, rel: str, sources: list[Path], removed: list[dict],
                  baseline: dict[str, str] | None = None) -> None:
    target = root / rel
    if not target.exists() and not target.is_symlink():
        return
    owned = any(source.exists() and _tree_summary(target) == _tree_summary(source) for source in sources)
    if not owned and baseline is not None:
        owned = _manifest_owns(root, rel, baseline)
    if not owned:
        _fail(f"off 所有权冲突，拒绝删除可能属于项目的触点：{rel}")
    _remove(root, rel, removed)


def _sanitize_off(root: Path, host_root: Path, parent: str, harness_dirs: list[Path]) -> dict:
    import atlas_eval
    removed: list[dict] = []
    baseline: dict[str, str] = {}
    manifest_path = root / ".atlas/MANIFEST.json"
    if manifest_path.is_file():
        try:
            loaded = _mapping(_read_json(manifest_path), "MANIFEST")
            baseline = _mapping(loaded.get("files"), "MANIFEST.files")
        except CampaignError:
            baseline = {}
    for rel in ATLAS_PACKAGE_DIRS:
        _remove(root, f".atlas/{rel}", removed)
    for rel in ATLAS_PACKAGE_FILES:
        _remove(root, f".atlas/{rel}", removed)

    def tracked(rel: str) -> bool:
        return atlas_eval._git(host_root, "cat-file", "-e", f"{parent}:{rel}").returncode == 0

    skill_names = sorted({p.name for h in harness_dirs for p in (h / "skills").glob("*") if p.is_dir()} |
                         {key.split("/")[1] for key in baseline
                          if key.startswith("skills/") and len(key.split("/")) > 1})
    agent_names = sorted({p.name for h in harness_dirs for p in (h / "agents").glob("*.md") if p.is_file()})
    parent_agents = atlas_eval._git(host_root, "ls-tree", "-r", "--name-only", parent,
                                    "--", ".agents", ".claude/agents", ".codex/agents")
    agent_names = sorted(set(agent_names) | {Path(line).name for line in parent_agents.stdout.splitlines()
                                             if Path(line).name.startswith("atlas-")})
    for base in SKILL_ROOTS:
        for name in skill_names:
            _remove_owned(root, f"{base}/{name}",
                          [h / "skills" / name for h in harness_dirs], removed, baseline)
    for base in AGENT_ROOTS:
        for name in agent_names:
            _remove_owned(root, f"{base}/{name}",
                          [h / "agents" / name for h in harness_dirs], removed, baseline)
    _strip_agents(root, tracked("AGENTS.md"), removed)
    _strip_gitignore(root, removed)
    _strip_pytest(root, tracked("pytest.ini"), removed)
    _strip_pi(root, removed)
    return {"ownership": {"package_dirs": list(ATLAS_PACKAGE_DIRS),
                          "package_files": list(ATLAS_PACKAGE_FILES),
                          "skills": skill_names, "agents": agent_names},
            "actions": removed, "tree": _tree_summary(root)}


def _commit_off(root: Path, parent: str) -> dict:
    import atlas_eval
    added = atlas_eval._git(root, "add", "-A")
    if added.returncode:
        _fail(f"off 净化树暂存失败：{added.stderr.strip()[-200:]}")
    tree = atlas_eval._git(root, "write-tree")
    if tree.returncode:
        _fail(f"off 净化树写入失败：{tree.stderr.strip()[-200:]}")
    commit = atlas_eval._git(root, "-c", "user.name=Evaluation", "-c",
                             "user.email=evaluation@localhost", "commit-tree", tree.stdout.strip(),
                             "-p", parent, "-m", "evaluation baseline")
    if commit.returncode:
        _fail(f"off 净化树提交失败：{commit.stderr.strip()[-200:]}")
    updated = atlas_eval._git(root, "update-ref", "--no-deref", "HEAD", commit.stdout.strip())
    if updated.returncode:
        _fail(f"off 净化 HEAD 更新失败：{updated.stderr.strip()[-200:]}")
    return {"commit": commit.stdout.strip(), "tree": tree.stdout.strip(), "parent": parent}


def _invoke(argv: list[str], cwd: Path, timeout: int, log: Path,
            *, not_ready: bool = False) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=timeout,
                                shell=False, env={**os.environ, "PYTHONUTF8": "1"})
    except OSError as exc:
        _fail(f"adapter 命令不可执行：{argv[0]}：{exc}", 3)
    except subprocess.SubprocessError as exc:
        _fail(f"adapter 命令失败：{argv[0]}：{exc}", 3 if not_ready else 2)
    log.write_text((result.stdout or "") + (result.stderr or ""), encoding="utf-8")
    return result


def _probe(adapter: dict, cwd: Path, timeout: int, log: Path, task: dict | None = None) -> None:
    argv = list(adapter["probe"])
    if task is not None:
        argv += ["--task", task["task_id"], "--arm", "off", "--prompt", task["prompt"],
                 "--out", str(log.parent)]
    result = _invoke(argv, cwd, timeout, log, not_ready=True)
    if result.returncode:
        _fail(f"adapter probe 未就绪：rc={result.returncode}", 3)
    if task is not None:
        try:
            payload = json.loads(result.stdout, object_pairs_hook=_no_duplicate_keys)
        except json.JSONDecodeError:
            _fail("off 残留 probe 未返回 JSON", 3)
        if not isinstance(payload, dict) or not isinstance(payload.get("atlas_touchpoints"), list):
            _fail("off 残留 probe 缺 atlas_touchpoints[]", 3)
        if not all(isinstance(item, str) for item in payload["atlas_touchpoints"]):
            _fail("off 残留 probe touchpoint 必须为字符串", 3)
        if payload["atlas_touchpoints"]:
            _fail(f"off 净化残留 Atlas 触点：{payload['atlas_touchpoints']}")


def _artifact_path(out: Path, rel: object) -> Path:
    rel = _safe_rel(rel, "artifacts 路径")
    path = out / rel
    try:
        path.resolve().relative_to(out.resolve())
    except ValueError:
        _fail(f"artifact 路径逃逸：{rel}")
    if not path.is_file():
        _fail(f"artifact 不存在：{rel}")
    return path


def _validate_result(payload: object, *, expected: dict, out: Path,
                     sessions: set[str]) -> dict:
    result = _mapping(payload, "campaign-result")
    missing = RESULT_FIELDS - set(result)
    if missing:
        _fail(f"campaign-result 缺字段：{sorted(missing)}")
    if type(result["schema_version"]) is not int or result["schema_version"] != SCHEMA_VERSION:
        _fail(f"campaign-result.schema_version 必须为 {SCHEMA_VERSION}")
    for key in ("run_id", "task_id", "prediction_digest", "arm", "session_id", "prompt_sha",
                "host_toolset_sha", "atlas_exposure_sha", "transcript_sha", "domain"):
        _text(result[key], f"campaign-result.{key}")
    for key in ("run_id", "task_id", "prediction_digest", "arm", "prompt_sha",
                "host_toolset_sha", "atlas_exposure_sha", "domain"):
        if result[key] != expected[key]:
            _fail(f"campaign-result.{key} 与 manifest/本次执行不一致")
    if result["session_id"] in sessions:
        _fail(f"重复 session_id（非 fresh session）：{result['session_id']}")
    sessions.add(result["session_id"])
    if type(result["attempt"]) is not int or result["attempt"] != expected["attempt"]:
        _fail("campaign-result.attempt 与本次执行不一致")
    if result["status"] not in ("pass", "fail"):
        _fail(f"campaign-result.status 非任务终态：{result['status']!r}")
    if type(result.get("task_success")) is not bool:
        _fail("campaign-result 缺 bool task_success")
    if (result["status"] == "pass") != result["task_success"]:
        _fail("campaign-result.status 与 task_success 矛盾")
    usage = _mapping(result["usage"], "campaign-result.usage")
    tokens = usage.get("total_tokens", usage.get("tokens"))
    _number(tokens, "usage.tokens")
    if "cost_usd" in usage:
        _number(usage["cost_usd"], "usage.cost_usd")
    artifacts = _mapping(result["artifacts"], "campaign-result.artifacts")
    for rel, digest in artifacts.items():
        if _sha(_artifact_path(out, rel).read_bytes()) != digest:
            _fail(f"artifact 哈希不符：{rel}")
    if "transcript" not in artifacts:
        _fail("campaign-result.artifacts 缺 transcript")
    if result["transcript_sha"] != artifacts["transcript"]:
        _fail("campaign-result.transcript_sha 与 transcript artifact 不符")
    measurements = _mapping(result.get("measurements"), "campaign-result.measurements")
    _number(measurements.get("escaped_defects"), "measurements.escaped_defects", integer=True)
    _number(measurements.get("false_positives"), "measurements.false_positives", integer=True)
    _number(measurements.get("alerts"), "measurements.alerts", integer=True)
    _number(measurements.get("human_review_minutes"), "measurements.human_review_minutes")
    if type(measurements.get("waiver")) is not bool:
        _fail("measurements.waiver 必须为 bool")
    _number(measurements.get("skipped"), "measurements.skipped", integer=True)
    if measurements["false_positives"] > measurements["alerts"]:
        _fail("measurements.false_positives 不得超过 alerts")
    return result


def _summary(results: list[dict], arms: list[str], expected_runs: int) -> dict:
    by_arm: dict[str, list[dict]] = {arm: [] for arm in arms}
    for result in results:
        by_arm[result["arm"]].append(result)
    summary = {"expected_runs": expected_runs, "completed_runs": len(results), "arms": {}}
    for arm, rows in by_arm.items():
        measurements = [row["measurements"] for row in rows]
        summary["arms"][arm] = {
            "runs": len(rows), "task_success": sum(row["task_success"] for row in rows),
            "escaped_defects": sum(row["escaped_defects"] for row in measurements),
            "cost_usd": sum(row["usage"].get("cost_usd", 0) for row in rows),
        }
        for key in ("production_hard_miss", "recall", "advisory_recall", "over_rate", "advisory_over_rate"):
            values = [row[key] for row in measurements if key in row]
            summary["arms"][arm][key] = (sum(values) / len(values)) if values else None
    return summary


def _report_gate(host_root: Path, ledger: dict, manifest: dict) -> list[str]:
    from recall_report import build_report
    report = build_report(host_root, ledger, manifest)
    if not report["preregistered"]:
        _fail("campaign manifest 未完成预注册（任务/阈值/整域留出）")
    ledger["measurement_summary"] = {
        "conclusion": report["conclusion"], "coverage": report["coverage"],
        "scope": report["measurement_scope"], "not_evaluated": report["not_evaluated"],
        "comparisons": report["comparisons"], "guardrails": report["guardrails"],
        "metrics": report["metrics"],
    }
    if report["measurement_scope"] == "campaign_common_only":
        _fail("缺逐臂归档 reconcile，生产/暴露召回指标不可判定")
    comparisons = report["comparisons"]
    if not comparisons.get("all") or comparisons["all"].get("pass") is None:
        _fail("缺 base/candidate 主 campaign 配对证据")
    if report["split"]["validation"] > 0 and (
            not comparisons.get("holdout") or comparisons["holdout"].get("paired_tasks") == 0):
        _fail("时间留出集缺 base/candidate 配对证据")
    if (not manifest["thresholds"]["domain_holdout_regression_allowed"] and
            not comparisons.get("domain_holdout")):
        _fail("缺整域留出配对证据")
    failures = [f"{name}:{check['metric']}" for name, comparison in comparisons.items()
                for check in comparison.get("checks", []) if check.get("pass") is False]
    failures.extend(f"guardrail:{check['metric']}" for check in report["guardrails"]
                    if check.get("pass") is False)
    incomplete = [check["metric"] for check in report["guardrails"]
                  if check.get("pass") is None and check.get("evaluated", True)]
    incomplete.extend(f"{name}:{check['metric']}" for name, comparison in comparisons.items()
                      for check in comparison.get("checks", [])
                      if check.get("pass") is None and check.get("evaluated", True)
                      and check["metric"] in ("hard_miss", "task_success", "escaped_defect"))
    if incomplete:
        _fail(f"预注册护栏证据不完整：{incomplete}")
    return failures


def _finish_ledger(out: Path, ledger: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n",
                                    encoding="utf-8")


def run_campaign(args: argparse.Namespace) -> int:
    import atlas_eval

    manifest_path = Path(args.manifest).expanduser().resolve()
    host_root = Path(getattr(args, "root", ".") or ".").expanduser().resolve()
    run_id = uuid.uuid4().hex
    out = (Path(args.out).expanduser().resolve() if args.out else
           Path(tempfile.gettempdir()) / "atlas-recall-campaign" / run_id)
    if out == host_root or host_root in out.parents:
        print("ERROR: --out 必须位于业务仓之外", file=sys.stderr)
        return 2
    ledger: dict = {"schema_version": SCHEMA_VERSION, "mode": "campaign", "run_id": run_id,
                    "manifest_sha": _sha(manifest_path.read_bytes()) if manifest_path.is_file() else None,
                    "results": [], "off_sanitization": [], "summary": {}, "errors": []}
    code = 2
    tracked: list[tuple[Path, Path]] = []
    workroot_base = (Path(args.worktree_root).expanduser().resolve() if args.worktree_root else
                     Path(tempfile.mkdtemp(prefix="atlas-campaign-")))
    if workroot_base == host_root or host_root in workroot_base.parents:
        print("ERROR: --worktree-root 必须位于业务仓之外", file=sys.stderr)
        return 2
    workroot = workroot_base / run_id
    try:
        budget_preview = _mapping(_read_json(manifest_path), "manifest")
        if _mapping(budget_preview.get("budget"), "budget").get("approved") is False:
            _fail("campaign 预算未批准", 3)
        manifest = load_manifest(manifest_path)
        ledger["blinding_mapping_sha256"] = manifest["blinding_mapping_sha256"]
        ledger["model_config_sha"] = manifest["model_config_sha"]
        ledger["registry_sha256"] = manifest["registry_sha256"]
        ledger["host_toolset_sha"] = manifest["host_toolset_sha"]
        ledger["d207_l0_max_runs_per_generation"] = 6
        arms = args.arms.split(",") if isinstance(args.arms, str) else list(args.arms)
        if not arms or len(set(arms)) != len(arms) or not set(arms) <= set(manifest["arms"]):
            _fail("--arms 必须为 manifest.arms 的非重子集")
        if set(arms) != set(ARMS):
            _fail("三臂 campaign 必须同时执行 off/base/candidate", 3)
        budget = manifest["budget"]
        jobs = [(task, arm, attempt) for task in manifest["tasks"] for arm in arms
                for attempt in range(1, task.get("reliability_k", 1) + 1)]
        if not budget["approved"] or not budget.get("approved_by"):
            _fail("campaign 预算未批准", 3)
        if budget["max_runs"] <= 0 or budget["max_cost"] <= 0:
            _fail("已批准预算必须声明正数 max_runs 与 max_cost", 3)
        if len(jobs) > budget["max_runs"]:
            _fail(f"需要 {len(jobs)} 跑，超过 budget.max_runs={budget['max_runs']}", 3)
        if args.timeout <= 0:
            _fail("--timeout 必须为正整数")
        if not atlas_eval._git(host_root, "rev-parse", "--git-dir").returncode == 0:
            _fail(f"宿主不是 git 仓：{host_root}")
        _resolve(host_root, manifest["host_ref"])
        for task in manifest["tasks"]:
            _resolve(host_root, task["parent_commit"])

        harness_root = _harness_path(manifest["harness"], args, manifest_path.parent)
        harness_dirs = [_harness_source(manifest["harness"], key, harness_root, workroot, tracked)
                        for key in ("base", "candidate")]
        exposure = {arm: _exposure_signature(source)
                    for arm, source in zip(("base", "candidate"), harness_dirs)}
        if exposure["base"] == exposure["candidate"]:
            _fail("base 与 candidate 装配摘要相同（同态对照，拒绝空跑）")
        exposure["off"] = EMPTY_EXPOSURE_SHA

        out.mkdir(parents=True, exist_ok=True)
        probe_cwd = out / "probe-work"
        probe_cwd.mkdir(parents=True, exist_ok=True)
        host_status_before = atlas_eval._git(host_root, "status", "--porcelain").stdout
        _probe(manifest["adapter"], probe_cwd, args.timeout, out / "probe.log")
        if atlas_eval._git(host_root, "status", "--porcelain").stdout != host_status_before:
            _fail("全局 adapter probe 改动了业务仓")
        # 所有 off 残留探针先就绪，再启动任何 Agent；失败时保持零 Agent 调用。
        if "off" in arms:
            for task in manifest["tasks"]:
                for attempt in range(1, task.get("reliability_k", 1) + 1):
                    dest = workroot / f"preflight-{task['task_id']}-{attempt}"
                    atlas_eval._add_worktree(host_root, task["parent_commit"], dest, tracked)
                    try:
                        _sanitize_off(dest, host_root, task["parent_commit"], harness_dirs)
                        probe_log = out / "probes" / task["task_id"] / f"preflight-{attempt}.log"
                        probe_log.parent.mkdir(parents=True, exist_ok=True)
                        _probe(manifest["adapter"], dest, args.timeout, probe_log, task)
                    finally:
                        removed = atlas_eval._git(host_root, "worktree", "remove", "--force", str(dest))
                        if removed.returncode == 0 and (host_root, dest) in tracked:
                            tracked.remove((host_root, dest))
        random.Random(run_id).shuffle(jobs)
        sessions: set[str] = set()
        cost = 0.0
        for task, arm, attempt in jobs:
            dest = workroot / f"{task['task_id']}-{arm}-{attempt}"
            atlas_eval._add_worktree(host_root, task["parent_commit"], dest, tracked)
            try:
                if arm == "off":
                    sanitized = _sanitize_off(dest, host_root, task["parent_commit"], harness_dirs)
                    sanitized["off_commit"] = _commit_off(dest, task["parent_commit"])
                    ledger["off_sanitization"].append({"task_id": task["task_id"],
                                                       "attempt": attempt, **sanitized})
                    probe_log = out / "probes" / task["task_id"] / f"attempt-{attempt}.log"
                    probe_log.parent.mkdir(parents=True, exist_ok=True)
                    _probe(manifest["adapter"], dest, args.timeout, probe_log, task)
                else:
                    atlas_eval._assemble_host(harness_dirs[0 if arm == "base" else 1], dest,
                                              no_skill=False, no_wiring=False, timeout=args.timeout)
                run_out = out / "results" / task["task_id"] / arm / f"attempt-{attempt}"
                run_out.mkdir(parents=True, exist_ok=True)
                identity = ["--task", task["task_id"], "--arm", arm, "--run-id", run_id,
                            "--attempt", str(attempt)]
                run_argv = list(manifest["adapter"]["run"]) + identity + [
                    "--prompt", task["prompt"], "--out", str(run_out)]
                started = time.monotonic()
                ran = _invoke(run_argv, dest, args.timeout, run_out / "run.log")
                if ran.returncode:
                    _fail(f"adapter run 失败：{task['task_id']}/{arm} rc={ran.returncode}")
                collect = _invoke(list(manifest["adapter"]["collect"]) + identity + [
                    "--out", str(run_out)], dest, args.timeout, run_out / "collect.log")
                if collect.returncode:
                    _fail(f"adapter collect 失败：{task['task_id']}/{arm} rc={collect.returncode}")
                try:
                    payload = json.loads(collect.stdout, object_pairs_hook=_no_duplicate_keys)
                except json.JSONDecodeError as exc:
                    _fail(f"adapter collect 非 JSON：{exc}")
                prediction_digest = (task.get("prediction_digests") or {}).get(arm)
                if prediction_digest is None:
                    prediction_digest = task.get("prediction_digest")
                if arm == "off" and prediction_digest is None:
                    prediction_digest = EMPTY_EXPOSURE_SHA
                expected = {"run_id": run_id, "task_id": task["task_id"], "arm": arm,
                            "prediction_digest": prediction_digest,
                            "prompt_sha": _sha(task["prompt"].encode("utf-8")),
                            "host_toolset_sha": manifest["host_toolset_sha"],
                            "atlas_exposure_sha": exposure[arm], "attempt": attempt,
                            "domain": task["domain"]}
                result = _validate_result(payload, expected=expected, out=run_out, sessions=sessions)
                result["closed_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
                result["wall_seconds"] = round(time.monotonic() - started, 6)
                result["reliability"] = task.get("reliability_k", 1) == 3
                cost += result["usage"].get("cost_usd", 0)
                if budget["max_cost"] > 0 and "cost_usd" not in result["usage"]:
                    _fail("budget.max_cost > 0 但 usage.cost_usd 缺失")
                if cost > budget["max_cost"]:
                    _fail(f"累计成本 {cost} 超过 budget.max_cost={budget['max_cost']}", 3)
                result["result_path"] = str((run_out / "campaign-result.json").relative_to(out))
                (run_out / "campaign-result.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                ledger["results"].append(result)
            finally:
                # 每次尝试后立即拆除，下一次尝试不可能继承本次探索。
                removed = atlas_eval._git(host_root, "worktree", "remove", "--force", str(dest))
                if removed.returncode == 0 and (host_root, dest) in tracked:
                    tracked.remove((host_root, dest))
        if len(ledger["results"]) != len(jobs):
            _fail("结果数量与预注册执行次数不符")
        ledger["summary"] = _summary(ledger["results"], arms, len(jobs))
        failures = _report_gate(host_root, ledger, manifest)
        ledger["gate_failures"] = failures
        code = 1 if failures else 0
    except CampaignError as exc:
        code = exc.code
        ledger["errors"].append(str(exc))
        print(f"ERROR: {exc}", file=sys.stderr)
    except (atlas_eval.EvalSetupError, OSError, ValueError) as exc:
        code = 2
        ledger["errors"].append(str(exc))
        print(f"ERROR: {exc}", file=sys.stderr)
    except Exception as exc:
        code = 2
        ledger["errors"].append(f"unexpected:{type(exc).__name__}:{exc}")
        print(f"ERROR: 未预期 campaign 失败：{type(exc).__name__}:{exc}", file=sys.stderr)
    finally:
        if args.keep_worktrees:
            print(f"KEEP: worktrees 保留在 {workroot}", file=sys.stderr)
        else:
            atlas_eval._cleanup_tracked_worktrees(tracked, workroot)
        ledger["exit_code"] = code
        ledger["summary"] = ledger.get("summary") or {}
        try:
            _finish_ledger(out, ledger)
        except OSError as exc:
            code = 2
            print(f"ERROR: campaign ledger 写入失败：{exc}", file=sys.stderr)
    return code
