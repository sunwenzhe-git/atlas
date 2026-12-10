#!/usr/bin/env python3
"""层 3 盲评出包与判词机械核对（`RFC-20261210-02` 小件 1/2 的工具半边）。

**源仓自用**：本脚本只服务 D207 层 3 的手工盲评包，不随 `install.py` 拷入采纳仓
（已登记 `pkg_digest.NON_ASSEMBLED_SCRIPTS`）。三臂 campaign 的盲化仍归宿主侧
adapter（`proposals/RFC-20261127-03`），不在此列。

子命令与行为契约 = `proposals/RFC-20261210-02-…md` §2.1：

- `order`：开跑前核两臂基线，给出本任务各臂执行顺序（不给 `--seed` 时自产并打印）；
- `pack`：按 git 枚举出包（相对各臂基线的改动 + 未跟踪文件），装配体永不入包，
  两臂基线在 `.atlas/` 之外不同即拒，一次性随机串只写映射文件，修改时间归零，
  臂名/来源目录名做路径与内容绊线且无放行开关；
- `check`：按 rubric v1 的固定判词格式先规整再机械核对，四态
  `ok` / `malformed` / `inconsistent` / `unjudgeable`；多判者先统一方向再比。

退出码：`0` 成功；`1` 被拒或判词不可用；`2` 用法或环境错误。
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

# 匿名标签池（P、Q、R…）；进包目录名只用这些，不含臂标签。
ANON_LABELS = "PQRSTUVWXYZ"
# 包内全部文件与目录的固定修改时刻（2020-09-13T12:26:40Z）。
FIXED_MTIME = 1_600_000_000
# 默认不入包的压缩包 / 录像后缀。
ARCHIVE_SUFFIXES = frozenset({".zip", ".tar", ".gz", ".tgz", ".7z", ".webm"})
# `.atlas/` 下允许入包的两类（其余一律按装配体挡掉，且不可 `--keep` 放回）。
ASSEMBLY_KEEP_DIRS = (".atlas/spec/", ".atlas/tasks/")
# 判词总判定四值（不新增值；`不可判` 后可带原因，如「不可判（判词矛盾）」）。
VERDICTS = ("不差于", "差于", "indistinguishable", "不可判")
_TRUE_VALUES = frozenset({"真", "true", "是"})
_FALSE_VALUES = frozenset({"假", "false", "否"})
_WORD_BYTES = rb"A-Za-z0-9_"


class UsageError(Exception):
    """用法或环境错误（退出码 2）。"""


class Rejected(Exception):
    """被拒（退出码 1）——盲评包不符合契约，或无放行口。"""


# --------------------------------------------------------------------------- 通用


def _git(root: Path, *args: str) -> str:
    """在 root 下跑 git，返回 stdout（`-z` 输出的 NUL 分隔字符串）。失败 ⇒ UsageError。"""
    proc = subprocess.run(["git", *args], cwd=str(root), capture_output=True)
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise UsageError(f"git {' '.join(args)} 失败（{root}）：{detail}")
    return proc.stdout.decode("utf-8", "surrogateescape")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_under_atlas(rel: str) -> bool:
    return rel == ".atlas" or rel.startswith(".atlas/")


def _is_assembly_blocked(rel: str) -> bool:
    """`.atlas/` 下除 `spec/`、`tasks/` 之外的一切 = 装配体，永不入包。"""
    if not _is_under_atlas(rel):
        return False
    return not any(rel.startswith(prefix) for prefix in ASSEMBLY_KEEP_DIRS)


class Arm:
    """一臂：标签 + 工作树根 + 基线提交（提交号在核对时归一为完整 sha）。"""

    def __init__(self, label: str, root: Path, base: str):
        self.label = label
        self.root = root
        self.base = base
        self.base_sha = ""


def _parse_arms(specs: list[str]) -> list[Arm]:
    if len(specs) < 2:
        raise UsageError("至少需要两臂（--arm 至少两次）")
    arms: list[Arm] = []
    seen: set[str] = set()
    for spec in specs:
        if "=" not in spec or "@" not in spec:
            raise UsageError(f"--arm 形态应为 <臂标签>=<工作树根>@<基线提交>：{spec!r}")
        label, rest = spec.split("=", 1)
        root_txt, base = rest.rsplit("@", 1)
        label, root_txt, base = label.strip(), root_txt.strip(), base.strip()
        if not label or not root_txt or not base:
            raise UsageError(f"--arm 三段均不可为空：{spec!r}")
        if label in seen:
            raise UsageError(f"臂标签重复：{label}")
        seen.add(label)
        root = Path(root_txt).expanduser().resolve()
        if not root.is_dir():
            raise UsageError(f"工作树根不存在：{root}")
        inside = _git(root, "rev-parse", "--is-inside-work-tree").strip()
        if inside != "true":
            raise UsageError(f"不是 git 工作树：{root}")
        toplevel = Path(_git(root, "rev-parse", "--show-toplevel").strip()).resolve()
        if toplevel != root:
            raise UsageError(f"来源目录须为工作树根（当前 {root}，仓根 {toplevel}）")
        sha = _git(root, "rev-parse", "--verify", f"{base}^{{commit}}").strip()
        arm = Arm(label, root, base)
        arm.base_sha = sha
        arms.append(arm)
    return arms


def _check_baselines(arms: list[Arm]) -> dict:
    """两臂基线核对：`.atlas/` 之外有任何差异 ⇒ 拒绝出包（无放行口）。

    返回 `{"outside": [...], "inside": [...]}`；`inside` 只作混淆项登记。
    """
    ref_root = arms[0].root
    outside: list[str] = []
    inside: list[str] = []
    ref_sha = arms[0].base_sha
    for other in arms[1:]:
        for rel in _git(ref_root, "diff", "--name-only", "-z", ref_sha, other.base_sha).split("\0"):
            if not rel:
                continue
            (inside if _is_under_atlas(rel) else outside).append(rel)
    return {"outside": sorted(set(outside)), "inside": sorted(set(inside))}


def _scan_words(arms: list[Arm]) -> list[str]:
    """扫描词 = 各臂标签 ∪ 各来源目录名；≥3 字符且互不为子串，否则用法拒。"""
    words: list[str] = []
    for arm in arms:
        for word in (arm.label, arm.root.name):
            if word not in words:
                words.append(word)
    for word in words:
        if len(word) < 3:
            raise UsageError(f"扫描词不足 3 字符（无法整词匹配）：{word!r}")
    for i, left in enumerate(words):
        for j, right in enumerate(words):
            if i != j and left in right:
                raise UsageError(f"扫描词互为子串（无法区分）：{left!r} ⊆ {right!r}")
    return words


def _assign_labels(labels: list[str], seed: str) -> dict[str, str]:
    """规范排序后按随机串洗牌，依次对应匿名标签 P、Q、R…（返回 {匿名: 臂标签}）。"""
    shuffled = sorted(labels)
    random.Random(f"{seed}:labels").shuffle(shuffled)
    if len(shuffled) > len(ANON_LABELS):
        raise UsageError(f"臂数超过匿名标签池（最多 {len(ANON_LABELS)}）")
    return dict(zip(ANON_LABELS, shuffled))


def _execution_order(labels: list[str], seed: str) -> list[str]:
    """执行顺序用独立派生随机串，避免与标签分配同序（否则「先跑的必是 P」）。"""
    shuffled = sorted(labels)
    random.Random(f"{seed}:order").shuffle(shuffled)
    return shuffled


def _split_scope(pattern: str, labels: set[str]) -> tuple[str | None, str]:
    """`--exclude`/`--keep` 支持 `<臂标签>:<通配>` 只作用于单臂；无前缀 = 全臂。"""
    if ":" in pattern:
        head, tail = pattern.split(":", 1)
        if head in labels:
            return head, tail
    return None, pattern


def _keep_ok(rel: str, args, labels: set[str], arm_label: str) -> bool:
    """压缩包/录像只有在 `--keep` 命中且带理由时放回。"""
    return _match_pattern(args.keep or [], rel, labels, arm_label) is not None


def _exclude_hit(rel: str, args, labels: set[str], arm_label: str) -> str | None:
    """返回剔除理由；未命中返回 None（理由与通配按位置配对）。"""
    for idx, pattern in enumerate(args.exclude or []):
        scope, glob = _split_scope(pattern, labels)
        if scope is not None and scope != arm_label:
            continue
        if fnmatch.fnmatch(rel, glob):
            return args.exclude_reason[idx]
    return None


def _match_pattern(patterns: list[str], rel: str, labels: set[str],
                   arm_label: str) -> str | None:
    """返回命中的通配（含臂前缀）；未命中返回 None。"""
    for pattern in patterns:
        scope, glob = _split_scope(pattern, labels)
        if scope is not None and scope != arm_label:
            continue
        if fnmatch.fnmatch(rel, glob):
            return pattern
    return None


# --------------------------------------------------------------------------- 文件枚举


def _iter_name_status(raw: str):
    """解析 `git diff --name-status -z`：产出 (status, [path...])。"""
    tokens = raw.split("\0")
    i = 0
    while i < len(tokens):
        status = tokens[i]
        if not status:
            i += 1
            continue
        i += 1
        if status[0] in ("R", "C"):
            yield status, [tokens[i], tokens[i + 1]]
            i += 2
        else:
            yield status, [tokens[i]]
            i += 1


def _arm_candidates(arm: Arm) -> tuple[list[str], list[str]]:
    """相对该臂基线的候选入包文件与删除记录（改名 = 新路径入包、旧路径记删除）。"""
    candidates: list[str] = []
    deletions: list[str] = []
    for status, paths in _iter_name_status(
            _git(arm.root, "diff", "--name-status", "-z", arm.base_sha)):
        if status[0] in ("R", "C"):
            deletions.append(paths[0])
            candidates.append(paths[1])
        elif status[0] == "D":
            deletions.append(paths[0])
        else:
            candidates.append(paths[0])
    untracked = _git(arm.root, "ls-files", "-z", "--others", "--exclude-standard")
    candidates.extend(p for p in untracked.split("\0") if p)
    return sorted(set(candidates)), sorted(set(deletions))


# --------------------------------------------------------------------------- 出包


def _write_mapping(path: Path, payload: dict) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return _sha256_bytes(path.read_bytes())


def _zero_mtime(pkg: Path) -> None:
    for p in sorted(pkg.rglob("*"), key=lambda q: len(q.parts), reverse=True):
        os.utime(p, (FIXED_MTIME, FIXED_MTIME))
    os.utime(pkg, (FIXED_MTIME, FIXED_MTIME))


def _fingerprint(pkg: Path) -> tuple[str, dict[str, tuple[int, str]]]:
    """逐文件 sha256 → 对「相对路径 + 文件 sha256」排序列表算总 sha256。

    返回 `(总指纹, {匿名标签: (文件数, 该标签子树指纹)})`。包根文件（DELETED.txt）
    归入所在标签子树之外的包根，单独计入总指纹、不计入某标签计数。
    """
    per_label: dict[str, list[tuple[str, str]]] = {}
    all_entries: list[tuple[str, str]] = []
    for p in sorted(pkg.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(pkg).as_posix()
        fh = _sha256_bytes(p.read_bytes())
        all_entries.append((rel, fh))
        head = rel.split("/", 1)[0]
        if "/" in rel and head in ANON_LABELS:
            per_label.setdefault(head, []).append((rel, fh))
    total = hashlib.sha256()
    for rel, fh in all_entries:
        total.update(f"{rel}\0{fh}\n".encode("utf-8"))
    stats: dict[str, tuple[int, str]] = {}
    for anon, entries in per_label.items():
        h = hashlib.sha256()
        for rel, fh in entries:
            h.update(f"{rel}\0{fh}\n".encode("utf-8"))
        stats[anon] = (len(entries), h.hexdigest())
    return total.hexdigest(), stats


def _scan_package(pkg: Path, words: list[str]) -> list[tuple[str, str, str]]:
    """绊线：路径或字节内容出现扫描词即命中（整词、区分大小写，`grep -w` 口径）。"""
    compiled = [
        (word, re.compile(rb"(?<![" + _WORD_BYTES + rb"])" + re.escape(word.encode("utf-8"))
                          + rb"(?![" + _WORD_BYTES + rb"])"))
        for word in words
    ]
    hits: list[tuple[str, str, str]] = []
    for p in sorted(pkg.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(pkg).as_posix()
        for word, rx in compiled:
            if rx.search(rel.encode("utf-8")):
                hits.append(("path", rel, word))
            if rx.search(p.read_bytes()):
                hits.append(("content", rel, word))
    return hits


def cmd_order(args) -> int:
    arms = _parse_arms(args.arm)
    _scan_words(arms)
    bases = _check_baselines(arms)
    if bases["outside"]:
        raise Rejected(
            "两臂基线在 `.atlas/` 之外不同，拒绝给执行顺序（无放行口）：\n  "
            + "\n  ".join(bases["outside"][:50]))
    seed = args.seed or secrets.token_hex(16)
    order = _execution_order([a.label for a in arms], seed)
    print(f"任务：{args.task}")
    if bases["inside"]:
        print("混淆项（两臂基线仅在 .atlas/ 内不同，报告须列为混淆项）：")
        for rel in bases["inside"]:
            print(f"  - {rel}")
    print("执行顺序：" + " → ".join(order))
    if not args.seed:
        print(f"随机串（自留，不进报告）：{seed}")
    return 0


def cmd_pack(args) -> int:
    arms = _parse_arms(args.arm)
    words = _scan_words(arms)
    labels = {a.label for a in arms}
    out = Path(args.out).expanduser().resolve()
    mapping = Path(args.mapping).expanduser().resolve()
    if out.exists():
        raise Rejected(f"包目录已存在，拒绝覆盖：{out}")
    if mapping == out or out in mapping.parents:
        raise Rejected("映射文件不得落在包目录内")
    if mapping.parent == out.parent:
        raise Rejected("映射文件不得与包目录同一父目录")
    if len(args.exclude or []) != len(args.exclude_reason or []):
        raise UsageError("--exclude 与 --exclude-reason 必须成对给出")
    if len(args.keep or []) != len(args.keep_reason or []):
        raise UsageError("--keep 与 --keep-reason 必须成对给出")

    bases = _check_baselines(arms)
    if bases["outside"]:
        raise Rejected(
            "两臂基线在 `.atlas/` 之外不同，拒绝出包（两份包会天生不对称，无放行口）：\n  "
            + "\n  ".join(bases["outside"][:50]))

    seed = args.seed or secrets.token_hex(16)
    anon_of_label = _assign_labels([a.label for a in arms], seed)  # {匿名: 臂标签}

    packaged: dict[str, list[str]] = {}
    blocked: dict[str, list[dict]] = {}
    excluded: dict[str, list[dict]] = {}
    deleted: dict[str, list[str]] = {}
    for arm in arms:
        packaged[arm.label], blocked[arm.label] = [], []
        excluded[arm.label], deleted[arm.label] = [], []
        candidates, deletions = _arm_candidates(arm)
        for rel in candidates:
            if _is_assembly_blocked(rel):
                blocked[arm.label].append({"path": rel, "reason": "装配体（永不入包，不可放回）"})
                continue
            if Path(rel).suffix.lower() in ARCHIVE_SUFFIXES and not _keep_ok(
                    rel, args, labels, arm.label):
                blocked[arm.label].append({"path": rel, "reason": "压缩包/录像（默认不入包）"})
                continue
            hit = _exclude_hit(rel, args, labels, arm.label)
            if hit is not None:
                excluded[arm.label].append({"path": rel, "reason": hit})
                continue
            packaged[arm.label].append(rel)
        for rel in deletions:
            if _is_under_atlas(rel):
                continue
            hit = _exclude_hit(rel, args, labels, arm.label)
            if hit is not None:
                excluded[arm.label].append({"path": rel, "reason": hit})
            else:
                deleted[arm.label].append(rel)

    asymmetric: list[dict] = []
    all_rels = set().union(*[set(v) for v in packaged.values()]) | \
        set().union(*[{item["path"] for item in v} for v in excluded.values()])
    for rel in sorted(all_rels):
        packing = sorted(l for l, files in packaged.items() if rel in files)
        excluding = sorted(l for l, items in excluded.items()
                           if any(item["path"] == rel for item in items))
        if packing and excluding:
            asymmetric.append({"path": rel, "packaged_in": packing, "excluded_in": excluding})

    created = False
    try:
        out.mkdir(parents=True, exist_ok=False)
        created = True
        for anon, label in anon_of_label.items():
            arm = next(a for a in arms if a.label == label)
            for rel in packaged[label]:
                dest = out / anon / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes((arm.root / rel).read_bytes())
            if deleted[label]:
                (out / anon).mkdir(parents=True, exist_ok=True)
                (out / anon / "DELETED.txt").write_text(
                    "\n".join(deleted[label]) + "\n", encoding="utf-8")
        if args.noise:
            noise_src = Path(args.noise).expanduser()
            if not noise_src.is_file():
                raise UsageError(f"噪声带说明不存在：{noise_src}")
            (out / "NOISE.md").write_bytes(noise_src.read_bytes())
        _zero_mtime(out)
        hits = _scan_package(out, words)
        if hits:
            detail = "\n  ".join(f"{kind}：{rel}（{word}）" for kind, rel, word in hits[:50])
            raise Rejected("绊线命中，拒绝出包（唯一出路 = --exclude 带理由剔除）：\n  " + detail)
        fingerprint, stats = _fingerprint(out)
    except Exception:
        if created:
            shutil.rmtree(out, ignore_errors=True)
        raise

    payload = {
        "task": args.task,
        "seed": seed,
        "arm_labels": anon_of_label,
        "base_commits": {a.label: a.base_sha for a in arms},
        "package_fingerprint": fingerprint,
        "labels": {anon: {"files": stats.get(anon, (0, ""))[0],
                          "digest": stats.get(anon, (0, ""))[1]}
                   for anon in sorted(anon_of_label)},
        "blocked": {anon: blocked[anon_of_label[anon]] for anon in sorted(anon_of_label)},
        "excluded": {anon: excluded[anon_of_label[anon]] for anon in sorted(anon_of_label)},
        "deletions": {anon: deleted[anon_of_label[anon]] for anon in sorted(anon_of_label)},
        "asymmetric_exclusion": asymmetric,
        "baseline_diff_in_atlas": bases["inside"],
        "scan": {"words": words, "hits": 0},
        "mtime_epoch": FIXED_MTIME,
    }
    mapping_sha = _write_mapping(mapping, payload)

    print(f"任务：{args.task}")
    print("匿名标签：" + " ".join(sorted(anon_of_label)))
    for anon in sorted(anon_of_label):
        label = anon_of_label[anon]
        n, digest = stats.get(anon, (0, hashlib.sha256(b"").hexdigest()))
        atlas_in = [r for r in packaged[label] if _is_under_atlas(r)]
        atlas_blocked = [b for b in blocked[label] if _is_under_atlas(b["path"])]
        print(f"{anon}：{n} 文件，摘要 {digest}；"
              f".atlas/ 入包 {len(atlas_in)} / 被挡 {len(atlas_blocked)}")
        if blocked[label]:
            print(f"  {anon} 默认不入包 {len(blocked[label])} 条：")
            for item in blocked[label]:
                print(f"    - {item['path']}（{item['reason']}）")
        if excluded[label]:
            print(f"  {anon} 显式剔除 {len(excluded[label])} 条：")
            for item in excluded[label]:
                print(f"    - {item['path']}（{item['reason']}）")
        if deleted[label]:
            print(f"  {anon} 删除记录 {len(deleted[label])} 条（DELETED.txt）")
    if bases["inside"]:
        print("混淆项（两臂基线仅在 .atlas/ 内不同）：")
        for rel in bases["inside"]:
            print(f"  - {rel}")
    if asymmetric:
        print("混淆项（asymmetric_exclusion，报告须列）：")
        for item in asymmetric:
            print(f"  - {item['path']}：入包 {item['packaged_in']} / 剔除 {item['excluded_in']}")
    print(f"包指纹：{fingerprint}")
    print(f"映射文件 sha256：{mapping_sha}")
    print(f"扫描统计：0 命中（词：{'、'.join(words)}；压缩包/录像内容不可扫描）")
    return 0


# --------------------------------------------------------------------------- 判词核对


def _normalize_line(line: str) -> str:
    """规整格式：去加粗、全角冒号转半角、去首尾反引号与句末标点。"""
    text = line.replace("\u3000", " ").strip()
    text = text.replace("**", "").replace("__", "")
    text = text.replace("：", ":")
    text = text.strip().strip("`").strip()
    text = re.sub(r"[。.；;]+$", "", text).strip()
    return text


def _normalize_cell(value: str) -> bool | None:
    token = value.strip().strip("`").strip().lower().rstrip("。.")
    if token in _TRUE_VALUES:
        return True
    if token in _FALSE_VALUES:
        return False
    return None


def _normalize_verdict(value: str) -> str | None:
    token = value.strip().strip("`").strip()
    for verdict in VERDICTS:
        if token == verdict:
            return verdict
    return None


def _parse_reply(text: str) -> dict:
    """把一份判词读成字段；格式问题以 errors 列表带走（不算矛盾）。"""
    direction: list[str] = []
    verdicts: list[str] = []
    noise: list[str] = []
    reasons: list[str] = []
    cells: dict[str, list[str]] = {}
    for raw in text.splitlines():
        line = _normalize_line(raw)
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key == "方向":
            direction.append(value)
        elif key == "总判定":
            verdicts.append(value)
        elif key == "噪声带":
            noise.append(value)
        elif key == "理由":
            reasons.append(value)
        elif re.fullmatch(r"V[1-5]", key.split()[0] if key else ""):
            cells.setdefault(key.split()[0], []).append(value)
    return {"direction": direction, "verdicts": verdicts, "noise": noise,
            "reasons": reasons, "cells": cells}


def _classify_reply(text: str, labels: set[str]) -> dict:
    """对一份判词给出四态之一；格式合规后与合取表不符 ⇒ inconsistent。"""
    parsed = _parse_reply(text)
    errors: list[str] = []
    direction: tuple[str, str] | None = None
    if len(parsed["direction"]) != 1:
        errors.append("方向行缺失或重复")
    else:
        parts = re.split(r"\s*相对\s*", parsed["direction"][0])
        if len(parts) != 2:
            errors.append("方向行应写成「<标签甲> 相对 <标签乙>」")
        else:
            left = parts[0].strip().strip("（）()「」“”\"'`")
            right = parts[1].strip().strip("（）()「」“”\"'`")
            if left == right or left not in labels or right not in labels:
                errors.append(f"方向行标签非法：{left!r} / {right!r}（包内 {sorted(labels)}）")
            else:
                direction = (left, right)

    if len(parsed["verdicts"]) != 1:
        errors.append("总判定行缺失或重复")
        verdict = None
    else:
        verdict = _normalize_verdict(parsed["verdicts"][0])
        if verdict is None:
            errors.append(f"总判定取值非法：{parsed['verdicts'][0]!r}（仅 {' / '.join(VERDICTS)}）")

    cells: dict[str, bool] = {}
    for vid in ("V1", "V2", "V3", "V4", "V5"):
        values = parsed["cells"].get(vid, [])
        if len(values) > 1:
            errors.append(f"{vid} 重复")
        elif values:
            value = _normalize_cell(values[0])
            if value is None:
                errors.append(f"{vid} 取值非法：{values[0]!r}")
            else:
                cells[vid] = value
        elif verdict != "不可判":
            errors.append(f"{vid} 缺失")
    extra = set(parsed["cells"]) - {"V1", "V2", "V3", "V4", "V5"}
    if extra:
        errors.append(f"未知维度：{sorted(extra)}")

    noise_value = parsed["noise"][0].strip() if parsed["noise"] else ""
    state = "malformed" if errors else "ok"
    if state == "ok":
        if verdict == "不可判":
            state = "unjudgeable"
        elif verdict == "indistinguishable":
            if not noise_value or noise_value.strip().strip("`") in {"", "-", "—"}:
                state = "inconsistent"
                errors.append("indistinguishable 未给噪声带依据")
        else:
            expected = "不差于" if all(cells.get(v) for v in ("V1", "V2", "V3", "V4", "V5")) else "差于"
            if verdict != expected:
                state = "inconsistent"
                errors.append(f"总判定 {verdict} 与五维合取表不符（应为 {expected}）")
    return {"state": state, "direction": direction, "verdict": verdict,
            "cells": cells, "noise": noise_value, "errors": errors,
            "reason": parsed["reasons"][0] if parsed["reasons"] else ""}


def _flip(result: dict) -> dict:
    """统一方向：写成「Q 相对 P」的翻成「P 相对 Q」，五格与总判定同步翻转。"""
    flipped_verdict = {"不差于": "差于", "差于": "不差于"}.get(result["verdict"], result["verdict"])
    return {**result, "direction": tuple(reversed(result["direction"])),
            "cells": {k: not v for k, v in result["cells"].items()},
            "verdict": flipped_verdict}


def cmd_check(args) -> int:
    labels = [x.strip() for x in args.labels.split(",") if x.strip()]
    if len(labels) < 2:
        raise UsageError("--labels 至少两个匿名标签（逗号分隔）")
    label_set = set(labels)
    results = []
    for path in args.reply:
        reply_file = Path(path)
        if not reply_file.is_file():
            raise UsageError(f"判词文件不存在：{reply_file}")
        results.append(_classify_reply(reply_file.read_text(encoding="utf-8"), label_set))

    for idx, result in enumerate(results, 1):
        detail = f"{result['direction'][0]} 相对 {result['direction'][1]}" \
            if result["direction"] else "方向不可用"
        extra = f"：{'；'.join(result['errors'])}" if result["errors"] else ""
        print(f"判词 {idx}：{result['state']}（{detail} / {result['verdict'] or '无总判定'}）{extra}")

    if len(results) == 1:
        if results[0]["state"] == "ok":
            print(f"结论：{results[0]['verdict']}")
            return 0
        if results[0]["state"] == "unjudgeable":
            print("结论：不可判（判者自己写了不可判，原样接受并计数）")
            return 0
        return 1

    if any(r["state"] != "ok" for r in results):
        print("结论：不给汇总结论（存在非 ok 判词，逐份报态）")
        return 1
    base_direction = results[0]["direction"]
    unified = []
    for result in results:
        if result["direction"] == base_direction:
            unified.append(result)
        elif set(result["direction"]) == set(base_direction):
            unified.append(_flip(result))
        else:
            print("结论：判词方向标签对不一致，无法统一方向（malformed）")
            return 1
    verdicts = {r["verdict"] for r in unified}
    if len(verdicts) == 1:
        print(f"结论：{verdicts.pop()}（{len(results)} 份判词统一方向后一致）")
        return 0
    print(f"结论：不可判（判者矛盾）——统一方向后为 {sorted(verdicts)}，触发 1 次")
    return 1


# --------------------------------------------------------------------------- 入口


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="层 3 盲评出包与判词机械核对（源仓自用，RFC-20261210-02）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    order = sub.add_parser("order", help="开跑前核两臂基线并给出执行顺序")
    order.add_argument("--task", required=True)
    order.add_argument("--seed")
    order.add_argument("--arm", action="append", required=True,
                       help="<臂标签>=<工作树根>@<基线提交>（至少两次）")
    order.set_defaults(func=cmd_order)

    pack = sub.add_parser("pack", help="枚举改动并出盲评包")
    pack.add_argument("--task", required=True)
    pack.add_argument("--arm", action="append", required=True,
                      help="<臂标签>=<工作树根>@<基线提交>（至少两次）")
    pack.add_argument("--out", required=True, help="包目录（必须不存在）")
    pack.add_argument("--mapping", required=True, help="映射文件路径（0600，不得在包内或同父）")
    pack.add_argument("--seed", help="复现同一份包时给上次的随机串")
    pack.add_argument("--exclude", action="append",
                      help="<通配> 或 <臂标签>:<通配>（须配 --exclude-reason）")
    pack.add_argument("--exclude-reason", action="append")
    pack.add_argument("--keep", action="append",
                      help="放回被默认挡住的压缩包/录像（须配 --keep-reason）")
    pack.add_argument("--keep-reason", action="append")
    pack.add_argument("--noise", help="同配置噪声带说明（匿名，落包根 NOISE.md）")
    pack.set_defaults(func=cmd_pack)

    check = sub.add_parser("check", help="按 rubric v1 模板机械核对判词")
    check.add_argument("--labels", required=True, help="包内匿名标签，逗号分隔")
    check.add_argument("--reply", action="append", required=True, help="判者回复文件（可多份）")
    check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"用法或环境错误：{exc}", file=sys.stderr)
        return 2
    except Rejected as exc:
        print(f"拒绝：{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"环境错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
