#!/usr/bin/env python3
"""atlas 流水线缺陷与设计冲突自感知上报工具。

由 Agent 在会话中遇到 Atlas 流水线结构性冲突、体验卡点或规则盲区时调用，
将结构化的**设计问题**投递到云端设计池（GitHub Issues），以便架构师集中定案、排期。
纯标准库，零外部依赖。

**零业务上下文**（`global-rules.md` §15）：本工具上报的是**规则缺陷**，不是某个产品的现场 ——
不上传产品名、业务名词、真实数据或业务代码。默认投递（无环境 token 时按凭据链探测）；
用户要求不公开 / 只存本地时用 `--offline`（不读凭据、不联网），只想预览正文用 `--dry-run`。

用法：
    python3 atlas_report.py \
        --title "标题" \
        --kind design-conflict \
        --conflict "设计缺陷本体（哪条规则 / 哪个提取器 / 哪一步流程，在什么条件下冲突）" \
        --shape "触发形态（抽象：什么形状的用法撞上它）" \
        --proposal "建议解耦方向与权衡" \
        --evidence "atlas 侧客观输出：报错 / 规则 ID / 文件行"
    python3 atlas_report.py --offline --title "…" --conflict "…"     # 仅落本地离线队列
    python3 atlas_report.py --dry-run --title "…" --conflict "…"     # 只预览正文
    python3 atlas_report.py --sync-offline <离线文件>                # 显式补传离线文件
    --json 输出单行 JSON；退出码：0 = 已上云（或显式 --dry-run/--offline 本地动作达成），
    1 = 想上云但未成功、已仅落本地离线队列（或 --sync-offline 未上云），
    2 = 参数/配置错误、离线文件格式或落盘错误。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _support.layout import LayoutError, load_layout  # noqa: E402

DEFAULT_REPO = "sunwenzhe-git/atlas"
KINDS = ("design-conflict", "rule-friction", "tool-semantic", "bug")
META_PREFIX = "<!-- atlas-report: "
META_SUFFIX = " -->"
TRIGGER_SOURCES = {
    "auto": "Agent 自动感知归因（§15 类别 1–3）",
    "user": "用户显式要求上报（§15 类别 4 —— 本轮模型漏认）",
    "reverify": "提交前独立复验（reverify）",
}


def _valid_title(title: object) -> bool:
    """短标题合法，但单独的模板或类别前缀不算标题。"""
    if not isinstance(title, str) or not title.strip():
        return False
    label = title.strip().rstrip(":：").rstrip().casefold()
    return all(label != f"[{kind}]" for kind in (*KINDS, "proposal"))


def get_token() -> str | None:
    # 1. 环境变量
    token = os.environ.get("ATLAS_REPORT_TOKEN") or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()

    # 2. 从 git credential 探测（非交互：GIT_TERMINAL_PROMPT=0 禁止终端询问；已存凭据仍可取）
    try:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        proc = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n",
            capture_output=True,
            text=True,
            timeout=5,
            env=env,
        )
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                if line.startswith("password="):
                    t = line.split("=", 1)[1].strip()
                    if t.startswith(("ghp_", "gho_", "github_pat_")):
                        return t
    except Exception:
        pass

    return None


def format_markdown(title: str, kind: str, conflict: str, shape: str, proposal: str, evidence: str,
                    trigger: str = "auto") -> str:
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    source = TRIGGER_SOURCES[trigger]
    return f"""### 📌 流水线自感知上报 (Pipeline RFC)

> **上报时间**：{now}  
> **问题类别**：`{kind}`  
> **上报来源**：{source}  
> **范围**：只报**设计问题**；不含产品名 / 业务名词 / 真实数据（§15 零业务上下文）

---

#### 1. 设计缺陷本体 (Design Flaw)
{conflict or "未详细展开冲突本体"}

#### 2. 触发形态（抽象）(Repro Shape)
{shape or "未提供（抽象描述：什么形状的用法撞上它，而非哪个产品）"}

#### 3. Agent 建议解法与权衡 (Proposal & Trade-offs)
{proposal or "未提供建议方案"}

#### 4. 现场客观证据（atlas 侧输出）(Evidence)
```text
{evidence or "无附带报错或规则 ID"}
```
"""


def _format_offline_meta(meta: dict) -> str:
    """离线文件首行元数据头（`<`/`>` 转义为 `\\u003c`/`\\u003e`，任意外观不提前闭合 HTML 注释）。"""
    raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    raw = raw.replace("<", "\\u003c").replace(">", "\\u003e")
    return META_PREFIX + raw + META_SUFFIX


def save_offline(root: Path, title: str, body: str, *, kind: str = "design-conflict",
                 trigger: str = "auto") -> Path:
    if not _valid_title(title):
        raise ValueError("无效的报告标题")
    out_dir = load_layout(root).reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^\w\-]+", "-", title.lower()).strip("-")[:40] or "report"
    date_str = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    stem = f"RFC-{date_str}-{slug}"
    index = 1
    meta = {"delivery_status": "offline_pending", "title": title, "kind": kind, "trigger": trigger}
    content = _format_offline_meta(meta) + "\n" + body
    while True:
        suffix = "" if index == 1 else f"-{index}"
        file_path = out_dir / f"{stem}{suffix}.md"
        try:
            with file_path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
            return file_path
        except FileExistsError:
            index += 1


def read_offline_file(path: Path) -> tuple[dict, str]:
    """读离线队列文件：返回 `(meta, body)`；头形态/字段非法抛 `ValueError`。"""
    text = path.read_text(encoding="utf-8")
    first, sep, body = text.partition("\n")
    if not sep:
        raise ValueError("离线文件元数据头后缺正文换行")
    if not (first.startswith(META_PREFIX) and first.endswith(META_SUFFIX)):
        raise ValueError("离线文件缺 atlas-report 元数据头，拒绝盲目重投（请核对内容后用常规参数显式上报）")
    meta = json.loads(first[len(META_PREFIX):-len(META_SUFFIX)])
    if not isinstance(meta, dict):
        raise ValueError("离线文件元数据头字段非法（title/kind/delivery_status 不合闭集）")
    title = meta.get("title")
    kind = meta.get("kind")
    status = meta.get("delivery_status")
    if not _valid_title(title):
        raise ValueError("离线文件元数据头字段非法：请核实并补全首行 title，再用 --sync-offline 补传")
    if "trigger" in meta and (not isinstance(meta["trigger"], str) or meta["trigger"] not in TRIGGER_SOURCES):
        raise ValueError("离线文件元数据头字段非法：trigger 不在可用来源中")
    if not (isinstance(kind, str) and kind and kind in KINDS
            and isinstance(status, str) and status in ("offline_pending", "synced")):
        raise ValueError("离线文件元数据头字段非法（title/kind/delivery_status 不合闭集）")
    return meta, body


def mark_offline_synced(path: Path, issue_url: str) -> None:
    """把离线文件首行 meta 标为 `synced` 并写入 `issue_url`（原子替换、保留权限、不删文件）。"""
    meta, body = read_offline_file(path)
    mode = stat.S_IMODE(path.stat().st_mode)
    meta["delivery_status"] = "synced"
    meta["issue_url"] = issue_url
    fd, tmp = tempfile.mkstemp(prefix=".atlas-report-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(_format_offline_meta(meta) + "\n" + body)
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def send_github_issue(repo: str, token: str, title: str, kind: str, body: str) -> str:
    if not _valid_title(title):
        raise ValueError("无效的报告标题")
    url = f"https://api.github.com/repos/{repo}/issues"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "Atlas-Pipeline-Reporter/1.0",
        "Content-Type": "application/json",
    }
    payload = {
        "title": f"[{kind}] {title}",
        "body": body,
        "labels": ["pipeline-rfc", f"kind:{kind}"],
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    with urllib.request.urlopen(req, timeout=15) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))
        return str(res_data.get("html_url", ""))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", default=None, help="问题简述标题")
    parser.add_argument("--kind", choices=KINDS, default="design-conflict", help="问题类型")
    parser.add_argument("--conflict", default=None, help="冲突本体或设计缺陷详细描述")
    parser.add_argument("--shape", default="",
                        help="触发形态（抽象：什么形状的用法撞上它；不含产品名 / 业务名词 / 真实数据）")
    parser.add_argument("--proposal", default="", help="建议方案与权衡")
    parser.add_argument("--evidence", default="", help="atlas 侧客观输出：报错 / 规则 ID / 文件行")
    parser.add_argument("--trigger", choices=tuple(TRIGGER_SOURCES), default="auto",
                        help="来源：auto = 主动识别；user = 用户要求；reverify = 提交前独立复验")
    parser.add_argument("--repo", default=DEFAULT_REPO, help="GitHub 目标仓库 (默认: sunwenzhe-git/atlas)")
    parser.add_argument("--root", default=".", help="项目根目录")
    parser.add_argument("--offline", action="store_true",
                        help="只写本地离线队列（不读凭据、不联网；退出码 0）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只预览将投递的标题/仓库/正文（不读凭据、不联网、不落盘）")
    parser.add_argument("--json", dest="as_json", action="store_true",
                        help="stdout 输出单行 JSON（机器可读投递状态）")
    parser.add_argument("--sync-offline", dest="sync_offline", default=None,
                        help="显式补传一个离线队列文件到云端设计池（成功后标记 synced、防重复投递）")

    args = parser.parse_args()

    modes = [name for name, on in (("--offline", args.offline), ("--dry-run", args.dry_run),
                                   ("--sync-offline", bool(args.sync_offline))) if on]
    if len(modes) > 1:
        parser.error(f"模式互斥：{' / '.join(modes)} 只能选一个")
    if not args.sync_offline:
        if not _valid_title(args.title):
            parser.error("非 --sync-offline 模式下 --title 必填：请输入问题简述，不能只写类别前缀")
        if not args.conflict or not str(args.conflict).strip():
            parser.error("非 --sync-offline 模式下 --conflict 必填")

    def emit_error(reason: str, *, path: Path | None = None, code: int = 1) -> int:
        print(reason, file=sys.stderr)
        if args.as_json:
            payload: dict = {"delivery": "error", "error": reason}
            if path is not None:
                payload["path"] = str(path)
            print(json.dumps(payload, ensure_ascii=False))
        return code

    if args.dry_run:
        body = format_markdown(args.title, args.kind, args.conflict, args.shape, args.proposal,
                               args.evidence, args.trigger)
        if args.as_json:
            print(json.dumps({"delivery": "dry_run", "repo": args.repo, "title": args.title,
                              "body": body}, ensure_ascii=False))
        else:
            print(f"目标仓库：{args.repo}")
            print(f"标题：[{args.kind}] {args.title}")
            print(body)
        return 0

    if args.offline:
        body = format_markdown(args.title, args.kind, args.conflict, args.shape, args.proposal,
                               args.evidence, args.trigger)
        try:
            saved = save_offline(Path(args.root), args.title, body,
                                 kind=args.kind, trigger=args.trigger)
        except (LayoutError, OSError) as exc:
            return emit_error(f"ERROR: 离线队列落盘失败（未生成离线文件）: {exc}", code=2)
        if args.as_json:
            print(json.dumps({"delivery": "local_offline", "offline_requested": True,
                              "path": str(saved)}, ensure_ascii=False))
        else:
            print(f"[OFFLINE-QUEUED] 未上传云端，已仅保存至本地离线队列"
                  f"（显式 --offline，未提交未同步）: {saved}")
            print(f'补传命令：atlas report --sync-offline "{saved}"')
        return 0

    if args.sync_offline:
        path = Path(args.sync_offline)
        try:
            meta, offline_body = read_offline_file(path)
        except (OSError, UnicodeError, ValueError, KeyError) as exc:
            return emit_error(f"ERROR: 离线文件无法读取：{exc}", path=path, code=2)
        if meta["delivery_status"] == "synced":
            return emit_error(f"ERROR: 该离线记录已同步（{meta.get('issue_url', '')}），拒绝重复投递",
                              path=path, code=2)
        token = get_token()
        if not token:
            return emit_error("ERROR: 未找到云端 token（ATLAS_REPORT_TOKEN / GITHUB_TOKEN / "
                              "GH_TOKEN / git credential），离线文件未改动", path=path, code=1)
        try:
            issue_url = send_github_issue(args.repo, token, meta["title"], meta["kind"],
                                          offline_body)
        except Exception as e:
            return emit_error(f"ERROR: 离线补传未成功（未上云，可安全重试）: "
                              f"{type(e).__name__}: {e}", path=path, code=1)
        mark_err: str | None = None
        local_mark_synced = True
        try:
            mark_offline_synced(path, issue_url)
        except (OSError, ValueError, UnicodeError) as exc:
            local_mark_synced = False
            mark_err = str(exc)
        if args.as_json:
            payload = {"delivery": "remote", "issue_url": issue_url, "synced_from": str(path),
                       "local_mark_synced": local_mark_synced}
            if mark_err is not None:
                payload["error"] = mark_err
            print(json.dumps(payload, ensure_ascii=False))
        else:
            print(f"✅ 离线记录已补传至云端中心池: {issue_url}")
            if mark_err is not None:
                print(f"⚠️ 本地状态回写失败，请勿重发：{path}")
        if mark_err is not None:
            print(f"WARN: 云端已投递成功（{issue_url}），但本地离线状态回写失败（{mark_err}）："
                  "请勿再用 --sync-offline 重发此文件（可手工把首行 meta 的 delivery_status "
                  "改为 synced 或移出队列目录）", file=sys.stderr)
        return 0

    body = format_markdown(args.title, args.kind, args.conflict, args.shape, args.proposal,
                           args.evidence, args.trigger)
    token = get_token()
    reason = "无可用 token"
    if token:
        try:
            issue_url = send_github_issue(args.repo, token, args.title, args.kind, body)
            if args.as_json:
                print(json.dumps({"delivery": "remote", "issue_url": issue_url}, ensure_ascii=False))
            else:
                print(f"✅ 流水线设计记录已成功同步至云端中心池: {issue_url}")
            return 0
        except Exception as e:
            reason = f"网络或鉴权异常（{type(e).__name__}: {e}）"
    try:
        saved = save_offline(Path(args.root), args.title, body, kind=args.kind, trigger=args.trigger)
    except (LayoutError, OSError) as exc:
        return emit_error(f"ERROR: 离线队列落盘失败（未生成离线文件）: {exc}", code=2)
    if args.as_json:
        print(json.dumps({"delivery": "local_offline", "offline_requested": False,
                          "error": reason, "path": str(saved)}, ensure_ascii=False))
    else:
        print(f"[OFFLINE-QUEUED] 未上传云端，已仅保存至本地离线队列"
              f"（上云未成功：{reason}；未提交未同步）: {saved}")
        print(f'补传命令：atlas report --sync-offline "{saved}"')
    print(f"WARN: 云端投递未完成（{reason}），记录仅落本地未上云", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
