#!/usr/bin/env python3
"""通用后置项到期门（RFC-20261207-04）。

判据只有一条：**当前状态已满足即变红**，不设“登记即命中”例外。

  账本缺失                        ⇒ N/A（exit 0；项目未启用该能力不阻断）
  非法 JSON / schema / 重复 id    ⇒ exit 2
  open 且触发器已满足             ⇒ exit 1
  done 但 delete_paths 仍在       ⇒ exit 1
  done 但 forbid_contains 仍命中  ⇒ exit 1
  done 但 closeout.ref 不可解析   ⇒ exit 1
  dropped 缺 reason               ⇒ exit 2（schema 层已拦）
  expires 在 30 天内              ⇒ WARN（exit 0）

退出码：0 通过/告警、1 真实缺口、2 契约错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _support import deferred  # noqa: E402


def _due_detail(item: dict) -> str:
    trigger = item.get("trigger") or {}
    if trigger.get("type") == "date":
        return f"expires={item.get('expires')} 已到期"
    return (f"event={trigger.get('file')} 已满足"
            f"（contains={trigger.get('contains')!r} / "
            f"exists={trigger.get('exists')} / absent={trigger.get('absent')}）")


def validate(root: Path) -> tuple[int, dict]:
    checks: list[dict] = []

    def add(status: str, name: str, detail: str = "") -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    ledger = deferred.ledger_path(root)
    if not ledger.is_file():
        add("N/A", "后置账本", f"未登记任何后置项（{deferred.LEDGER_REL} 不存在）")
        return 0, {"status": "N/A", "exit_code": 0, "checks": checks}

    try:
        data = deferred.load_ledger(root)
    except deferred.DeferredError as exc:
        add("FAIL", "账本解析", str(exc))
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    errors = deferred.validate_ledger(data)
    if errors:
        for error in errors:
            add("FAIL", "账本契约", error)
        return 2, {"status": "FAIL", "exit_code": 2, "checks": checks}

    items = [item for item in data.get("items") or [] if isinstance(item, dict)]
    gaps = 0
    warns = 0
    open_count = 0
    due_ids: list[str] = []
    near_ids: list[str] = []

    for item in items:
        iid = str(item.get("id"))
        status = item.get("status")
        if status == "open":
            open_count += 1
            if deferred.trigger_due(item, root):
                gaps += 1
                due_ids.append(iid)
                add("FAIL", f"到期未清：{iid}", _due_detail(item))
                continue
            left = deferred.days_until(item.get("expires"))
            if left is not None and 0 <= left <= 30:
                warns += 1
                near_ids.append(iid)
                add("WARN", f"临期：{iid}", f"{left} 天后到期（{item.get('expires')}）")
        elif status == "done":
            still = deferred.existing_delete_paths(root, item)
            if still:
                gaps += 1
                add("FAIL", f"标记 done 但未删净：{iid}",
                    "delete_paths 仍存在：" + "、".join(still))
            hits = deferred.forbidden_hits(root, item)
            if hits:
                gaps += 1
                add("FAIL", f"标记 done 但仍命中：{iid}", "；".join(hits))
            ref = (item.get("closeout") or {}).get("ref", "")
            if not deferred.resolve_ref(root, ref, iid):
                gaps += 1
                add("FAIL", f"closeout.ref 不可解析：{iid}",
                    f"ref={ref!r}（须为 commit / REVIEW|RFC|ANALYSIS 文件或相对路径，且不得为占位词）")

    summary = {
        "total": len(items),
        "open": open_count,
        "due": len(due_ids),
        "near": len(near_ids),
        "done": len([item for item in items if item.get("status") == "done"]),
        "dropped": len([item for item in items if item.get("status") == "dropped"]),
    }
    if gaps:
        status, code = "FAIL", 1
    elif warns:
        status, code = "WARN", 0
    else:
        status, code = "PASS", 0
    add(status, "后置项到期门",
        f"open {summary['open']}｜到期 {summary['due']}｜临期 {summary['near']}｜"
        f"done {summary['done']}｜dropped {summary['dropped']}")
    return code, {"status": status, "exit_code": code, "summary": summary,
                  "due_ids": due_ids, "near_ids": near_ids, "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="项目根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    root = args.root.resolve()
    code, payload = validate(root)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"validate_deferred @ {root}")
        for check in payload["checks"]:
            detail = f" —— {check['detail']}" if check["detail"] else ""
            print(f"  [{check['status']:<4}] {check['check']}{detail}")
        print(payload["status"])
    return code


if __name__ == "__main__":
    sys.exit(main())
