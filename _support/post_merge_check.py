#!/usr/bin/env python3
"""合并后快检（RFC-20261227-01 件 1，2026-12-27）。

**病**：`finish` / `verify` 审的是**本 worktree** 的暂存面。两张卡在各自 worktree 里都绿，
合回主干后是新的内容组合，那个点上没有门——原 `worktree merge` 成功路径只打印一句
「合并后请跑 atlas_check --fast」，靠人记得；没人跑就只能等发版闸才发现主干坏了。

**做法**：

- **检查器定位**：先装配副本 `<root>/.atlas/scripts/atlas_check.py`；缺失则回落**运行脚本
  同目录**的 `atlas_check.py`（采纳仓与源仓态通吃——装配态下两者是同一文件）；两处都没有 ⇒
  `unavailable`，不装模作样。
- **调用** `--root <root> --fast --json`，读结构化 `rows[]`（不靠文本行切分）；**带超时与进程组
  清理**（`worktree` 属 mutating，子进程卡住不得阻塞写链）。
- **撤销提示分档**（判定顺序即优先级；**快进判定 = 合并后 HEAD 等于合并前分支末端，不按父
  提交数判**——分支先合过主干再合回时，主干会快进到一个本身是合并提交的 HEAD）：
  ⓪ `HEAD == pre` ⇒ 本次没有改动主干（对已并入的分支重跑 merge，git 报 Already up to date
     仍退出 0）⇒ 不给命令；
  ⓪′ 合并前已有未完成合并且 `MERGE_HEAD != tip` ⇒ 那是别的分支的半截合并 ⇒ 不给命令；
  ①  `HEAD != tip` ⇒ 本次产生的真合并 ⇒ `git revert -m 1 <HEAD>`；
  ②  快进、且区间 `pre..HEAD` 内不含合并提交 ⇒ `git revert <pre>..<HEAD>`；
  ③  快进、且区间内含合并提交 ⇒ 不给自动命令——临时仓实测（git 2.50.1）：区间 revert 会
     **先撤掉合并提交之前的提交、再报错中止**（撤一半）；`-m 1` 会撤错方向。
- **退出码零新增**：红 ⇒ `EXIT_GATE_FAIL`；「没合上」与「合上了、主干红」靠输出区分（文本行 /
  JSON 的 `status: "merged"` + `post_merge_check`）。

**不做**：不回滚合并、不扣预算、不写门册、不改 `finish` / `verify` 语义、不改合并方式。

纯标准库。
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from _support import proc_group
from _support.workflow_causes import EXIT_GATE_FAIL  # noqa: F401  — 调用方从这里取，单源不破

# 快检超时（秒）。与 `verify --check-cmd` 的工具链检查同值；快检只跑校验器与生成物，
# 实测量级远小于此，落刀后可按实测下调。
POST_MERGE_CHECK_TIMEOUT = 1800


def _git(root: Path, *args: str) -> str:
    p = subprocess.run(["git", *args], cwd=str(root), text=True, capture_output=True)
    return (p.stdout or "").strip() if p.returncode == 0 else ""


def _rev(root: Path, rev: str) -> str:
    out = _git(root, "rev-parse", "--verify", "--quiet", rev)
    return out.splitlines()[0].strip() if out else ""


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def pre_merge_state(root: Path, branch: str) -> dict:
    """合并前记三样：主干 HEAD（`pre`）、分支末端（`tip`）、是否已有未完成合并（`MERGE_HEAD`）。"""
    merge_head = _rev(root, "MERGE_HEAD")
    return {"pre": _rev(root, "HEAD"), "tip": _rev(root, branch), "merge_head": merge_head or None}


def locate_check(root: Path, here: Path) -> Path | None:
    """装配副本优先；缺失回落运行脚本同目录；都没有 ⇒ None。"""
    assembled = root / ".atlas" / "scripts" / "atlas_check.py"
    if assembled.is_file():
        return assembled
    source = here / "atlas_check.py"
    return source if source.is_file() else None


def _rows(stdout: str) -> list[dict] | None:
    """`atlas_check --json` 的 `rows[]`；读不出结构化结果 ⇒ None（调用方按退出码报）。"""
    try:
        payload = json.loads(stdout or "")
    except ValueError:
        return None
    if isinstance(payload, dict) and isinstance(payload.get("rows"), list):
        return [r for r in payload["rows"] if isinstance(r, dict)]
    return None


def run_check(root: Path, here: Path, py: str | None = None,
              timeout: float = POST_MERGE_CHECK_TIMEOUT) -> dict:
    """跑一次 `atlas_check --fast --json`，返回 `{status, fails[], rows_parsed, duration_ms, detail}`。

    `status ∈ ok | FAIL | unavailable`：检查器缺失是 `unavailable`（不装模作样），
    超时是 `FAIL`（进程组已清理）。`rows_parsed` 标明 `rows[]` 是否成功解析（基线可信判据）。
    """
    check = locate_check(root, here)
    if check is None:
        return {"status": "unavailable", "fails": [], "rows_parsed": False, "duration_ms": 0,
                "detail": "未找到 atlas_check.py（装配副本与运行脚本同目录都没有）"}
    started = time.perf_counter()
    try:
        pr = proc_group.run_with_group_kill(
            [py or sys.executable, str(check), "--root", str(root), "--fast", "--json"],
            cwd=str(root), timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "FAIL", "fails": [], "rows_parsed": False, "duration_ms": _ms(started),
                "detail": f"timeout={int(timeout)}s（进程组已清理）"}
    duration = _ms(started)
    rows = _rows(pr.stdout)
    fails = [{"name": str(r.get("name") or ""), "detail": str(r.get("detail") or "")}
             for r in (rows or []) if str(r.get("status") or "").upper() == "FAIL"]
    if rows is None:
        ok = pr.returncode == 0
        detail = f"exit={pr.returncode}" + ("" if ok else "（输出不是 JSON，按退出码判）")
        return {"status": "ok" if ok else "FAIL", "fails": fails, "rows_parsed": False,
                "duration_ms": duration, "detail": detail}
    return {"status": "FAIL" if (fails or pr.returncode != 0) else "ok", "fails": fails,
            "rows_parsed": True, "duration_ms": duration, "detail": f"exit={pr.returncode}"}


def attribute_baseline(post: dict, pre: dict | None) -> dict:
    """按合并前基线归因：仅「合并前已存在且签名未变化」的纯存量失败不算本次合并引入。

    返回键：`status` / `fails` / `duration_ms` / `detail` / `introduced_fails` / `pre_existing_fails`。
    基线不可信（未跑 / unavailable / 超时 / 非 JSON）时 fail-closed 按原 FAIL 处理。
    """
    res = dict(post)
    res["fails"] = list(post.get("fails") or [])
    res.setdefault("duration_ms", 0)
    res.setdefault("detail", "")
    if post.get("status") != "FAIL":
        res["status"] = post.get("status")
        res["introduced_fails"] = []
        res["pre_existing_fails"] = []
        return res
    post_fails = [f for f in res["fails"] if isinstance(f, dict)]
    baseline_ok = (isinstance(pre, dict) and pre.get("status") in ("ok", "FAIL")
                   and pre.get("rows_parsed") is True and post.get("rows_parsed") is True)
    if not baseline_ok:
        res["status"] = "FAIL"
        res["introduced_fails"] = list(post_fails)
        res["pre_existing_fails"] = []
        return res
    pre_sigs = {(str(f.get("name") or ""), str(f.get("detail") or ""))
                for f in (pre.get("fails") or []) if isinstance(f, dict)}
    introduced = [f for f in post_fails
                  if (str(f.get("name") or ""), str(f.get("detail") or "")) not in pre_sigs]
    pre_ex = [f for f in post_fails
              if (str(f.get("name") or ""), str(f.get("detail") or "")) in pre_sigs]
    if post_fails and not introduced and post.get("detail") == pre.get("detail"):
        res["status"] = "ok"
        res["introduced_fails"] = []
        res["pre_existing_fails"] = pre_ex
        return res
    res["status"] = "FAIL"
    res["introduced_fails"] = list(introduced)
    res["pre_existing_fails"] = pre_ex
    return res


def revert_hint(root: Path, state: dict) -> dict:
    """按五档给出撤销提示：`{case, hint, message}`；`hint` 为 None 表示不给自动命令。"""
    head = _rev(root, "HEAD")
    pre = state.get("pre") or ""
    tip = state.get("tip") or ""
    merge_head = state.get("merge_head")
    if head and head == pre:
        return {"case": "noop", "hint": None, "message": "主干未变化，无需撤销。"}
    if merge_head and tip and merge_head != tip:
        return {"case": "foreign_merge", "hint": None,
                "message": "主干上有一个别的未完成合并，先处理那个合并再谈撤销。"}
    if not (head and pre and tip):
        return {"case": "unknown", "hint": None, "message": "取不到合并前后的提交号，请人工确认回滚范围。"}
    if head != tip:
        return {"case": "merge", "hint": f"git revert -m 1 {head}", "message": ""}
    merges = _git(root, "rev-list", "--merges", "--count", f"{pre}..{head}")
    if merges.isdigit() and int(merges) == 0:
        return {"case": "ff", "hint": f"git revert {pre}..{head}", "message": ""}
    return {"case": "manual", "hint": None,
            "message": "主干快进后的区间含合并提交，无法一步 revert，请人工确认回滚范围。"}


def render_text(result: dict) -> list[str]:
    """文本模式的出声行（调用方逐行打印）。"""
    pre_ex = result.get("pre_existing_fails") or []
    if result.get("status") == "FAIL":
        fail_rows = (result["introduced_fails"] if "introduced_fails" in result
                     else (result.get("fails") or []))
        lines = ["合并后快检：FAIL"]
        for f in fail_rows:
            lines.append(f"  FAIL {f.get('name', '')} {f.get('detail', '')}".rstrip())
        if pre_ex:
            lines.append("  以下为合并前已存在的存量失败（非本次合并新增/加重，供对照）：")
            for f in pre_ex:
                lines.append(f"  存量 FAIL {f.get('name', '')} {f.get('detail', '')}".rstrip())
        lines.append("  注：--fast 不含项目测试（verify 亦不跑项目测试）。")
        detail = str(result.get("detail") or "")
        if detail and (not fail_rows or "timeout" in detail):
            lines.append(f"  快检详情：{detail}")
        hint = result.get("revert_hint") or {}
        if hint.get("hint"):
            lines.append(f"  撤销本次合并：{hint['hint']}")
        elif hint.get("message"):
            lines.append(f"  {hint['message']}")
        return lines
    if result.get("status") == "ok" and pre_ex:
        lines = [f"合并后快检：ok（本次合并未新增/加重失败；以下 {len(pre_ex)} 条为合并前已存在的存量失败，签名未变化）"]
        for f in pre_ex:
            lines.append(f"  存量 FAIL {f.get('name', '')} {f.get('detail', '')}".rstrip())
        lines.append("  不给撤销本次合并建议：上述失败在合并前已存在，撤销本次合并不能消除它们（请单独处理）。")
        return lines
    if result.get("status") == "unavailable":
        return [f"合并后快检：{result.get('status')}",
                f"  {result.get('detail')}，已跳过合并后快检"]
    return [f"合并后快检：{result.get('status')}"]
