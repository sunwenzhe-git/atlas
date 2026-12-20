#!/usr/bin/env python3
"""通用后置项 CLI：登记 / 查看 / 清偿 / 明确不做 / 报告。

账本：`<项目根>/.atlas/deferred.json`；契约：`shared/schemas/deferred.json`。

示例：
  python3 scripts/atlas_defer.py add --title "..." --why "..." --owner @me \
      --surface 门 --trigger date --expires 2027-01-31 \
      --closeout delete --delete-path validators/old.py
  python3 scripts/atlas_defer.py list --open
  python3 scripts/atlas_defer.py close DEF-20261207-01 --ref REVIEW-20261207-01-x
  python3 scripts/atlas_defer.py drop DEF-20261207-01 --reason "明确不做"
  python3 scripts/atlas_defer.py report --unregistered
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from _support import deferred  # noqa: E402


def _load_or_empty(root: Path) -> dict:
    try:
        return deferred.load_ledger(root)
    except FileNotFoundError:
        return deferred.empty_ledger()


def _load_valid(root: Path) -> dict:
    data = _load_or_empty(root)
    errors = deferred.validate_ledger(data)
    if errors:
        raise deferred.DeferredError("账本不合法：" + "；".join(errors))
    return data


def _next_id(data: dict, today: date) -> str:
    prefix = today.strftime("%Y%m%d")
    used = {
        int(match.group(2))
        for item in (data.get("items") or [])
        if isinstance(item, dict)
        for match in [deferred.ID_RE.match(str(item.get("id", "")))]
        if match and match.group(1) == prefix
    }
    seq = max(used, default=0) + 1
    return f"DEF-{prefix}-{seq:02d}"


def _parse_forbid(values: list[str]) -> list[dict]:
    entries: list[dict] = []
    for value in values:
        file, sep, symbol = value.partition(":")
        if not sep or not file or not symbol:
            raise deferred.DeferredError(
                f"forbid_contains 需为 FILE:SYMBOL：{value!r}")
        entries.append({"file": file, "contains": symbol, "scope": "code"})
    return entries


def add_item(
    root: Path,
    *,
    title: str,
    why: str,
    owner: str,
    surfaces: list[str],
    trigger_type: str,
    expires: str | None = None,
    event_file: str | None = None,
    event_contains: str | None = None,
    event_exists: bool = False,
    event_absent: bool = False,
    closeout_kind: str,
    delete_paths: list[str] | None = None,
    forbid_contains: list[str] | None = None,
) -> dict:
    root = Path(root)
    delete_paths = list(delete_paths or [])
    for path in delete_paths:
        if not deferred.is_relative_posix(path):
            raise deferred.DeferredError(f"delete_path 必须是项目根相对 POSIX 路径：{path!r}")
        if not (root / path).exists():
            raise deferred.DeferredError(f"delete_path 当前不存在，拒绝空指针债务：{path!r}")

    trigger: dict
    if trigger_type == "date":
        if not expires:
            raise deferred.DeferredError("date 触发器必须提供 --expires YYYY-MM-DD")
        trigger = {"type": "date"}
    elif trigger_type == "event":
        if not event_file:
            raise deferred.DeferredError("event 触发器必须提供 --event-file")
        trigger = {"type": "event", "file": event_file}
        if event_contains:
            trigger["contains"] = event_contains
        elif event_exists:
            trigger["exists"] = True
        elif event_absent:
            trigger["absent"] = True
        else:
            raise deferred.DeferredError(
                "event 触发器必须提供 --event-contains / --event-exists / --event-absent 之一")
    else:
        raise deferred.DeferredError(f"未知触发器：{trigger_type!r}")

    data = _load_valid(root)
    item = {
        "id": _next_id(data, date.today()),
        "title": title,
        "why_not_now": why,
        "created_at": date.today().isoformat(),
        "trigger": trigger,
        "expires": expires if expires else None,
        "owner": owner,
        "surfaces": surfaces,
        "closeout": {
            "kind": closeout_kind,
            "delete_paths": delete_paths,
            "forbid_contains": _parse_forbid(list(forbid_contains or [])),
            "ref": "",
        },
        "status": "open",
        "reason": "",
    }
    errors = deferred.validate_ledger({"schema_version": 1, "items": [item]})
    if errors:
        raise deferred.DeferredError("；".join(errors))
    if any(existing.get("id") == item["id"] for existing in data["items"]):
        raise deferred.DeferredError(f"id 已存在：{item['id']}")
    data["items"].append(item)
    deferred.save_ledger(root, data)
    return item


def close_item(root: Path, item_id: str, ref: str) -> dict:
    data = _load_valid(Path(root))
    item = next((x for x in data["items"] if x.get("id") == item_id), None)
    if item is None:
        raise deferred.DeferredError(f"未找到后置项：{item_id}")
    if not deferred.resolve_ref(root, ref, item_id):
        raise deferred.DeferredError(f"ref 不可解析或命中占位词：{ref!r}")
    item["status"] = "done"
    item["closeout"]["ref"] = ref
    errors = deferred.validate_ledger(data)
    if errors:
        raise deferred.DeferredError("；".join(errors))
    deferred.save_ledger(root, data)
    return item


def drop_item(root: Path, item_id: str, reason: str) -> dict:
    if not str(reason or "").strip():
        raise deferred.DeferredError("drop 必须写 --reason")
    data = _load_valid(Path(root))
    item = next((x for x in data["items"] if x.get("id") == item_id), None)
    if item is None:
        raise deferred.DeferredError(f"未找到后置项：{item_id}")
    item["status"] = "dropped"
    item["reason"] = reason
    errors = deferred.validate_ledger(data)
    if errors:
        raise deferred.DeferredError("；".join(errors))
    deferred.save_ledger(root, data)
    return item


def list_items(root: Path, *, only_open: bool = False, only_due: bool = False) -> list[dict]:
    data = _load_valid(Path(root))
    items = [item for item in data["items"] if isinstance(item, dict)]
    if only_open:
        items = [item for item in items if item.get("status") == "open"]
    if only_due:
        items = [item for item in items if item.get("status") == "open"
                 and deferred.trigger_due(item, root)]
    return items


QUEUE_REL = "duty-review/QUEUE.md"
_OBS_HEADER_RE = re.compile(r"^##\s+观察室")
_NEXT_SECTION_RE = re.compile(r"^##\s+")
_OBS_ITEM_RE = re.compile(r"^-\s+\*\*(.+?)\*\*")


def queue_observations(root: Path) -> list[dict]:
    """从 `duty-review/QUEUE.md` 的**观察室段**抽条目（DEF-20261207-02，只读）。

    RFC-20261207-04 §5 阶段 3：「与 QUEUE 观察室互通，单一 `report` 同时列出两类后置」。
    **只读**：不改 QUEUE、不改账本，只让一次 report 能看到两类后置——
    账本 = 「已决定要做但推迟」（有触发器 + 清偿判据），
    观察室 = 「还没决定做不做」（先盯信号）。

    解析面故意窄：只认观察室段内以 `- **标题**` 开头的行；段边界 = 下一个 `## ` 标题。
    取不到标题的条目跳过（散文行不是观察项）。文件不存在 / 无该段 ⇒ 空列表，不报错。
    """
    path = Path(root) / QUEUE_REL
    if not path.is_file():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    rows: list[dict] = []
    in_section = False
    for line in lines:
        if _OBS_HEADER_RE.match(line):
            in_section = True
            continue
        if in_section and _NEXT_SECTION_RE.match(line):
            break
        if not in_section:
            continue
        match = _OBS_ITEM_RE.match(line)
        if match:
            rows.append({"title": match.group(1).strip()})
    return rows


def report(root: Path, *, unregistered: bool = False, queue: bool = False) -> dict:
    data = _load_valid(Path(root))
    payload = deferred.summarize(data, root)
    if unregistered:
        payload["unregistered"] = deferred.scan_unregistered(root)
    if queue:
        payload["queue_observations"] = queue_observations(Path(root))
    return payload


def _print_items(items: list[dict]) -> None:
    if not items:
        print("（无后置项）")
        return
    for item in items:
        expires = item.get("expires") or "-"
        print(f"{item.get('id')}  {item.get('status'):<8}  {expires:<10}  "
              f"{item.get('owner'):<12}  {item.get('title')}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."), help="项目根目录")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="登记后置项")
    add.add_argument("--title", required=True)
    add.add_argument("--why", required=True)
    add.add_argument("--owner", required=True)
    add.add_argument("--surface", action="append", required=True)
    add.add_argument("--trigger", choices=deferred.TRIGGER_TYPES, required=True)
    add.add_argument("--expires")
    add.add_argument("--event-file")
    add.add_argument("--event-contains")
    add.add_argument("--event-exists", action="store_true")
    add.add_argument("--event-absent", action="store_true")
    add.add_argument("--closeout", choices=deferred.CLOSEOUT_KINDS, required=True)
    add.add_argument("--delete-path", action="append", default=[])
    add.add_argument("--forbid-contains", action="append", default=[])

    listing = sub.add_parser("list", help="查看后置项")
    listing.add_argument("--open", action="store_true")
    listing.add_argument("--due", action="store_true")
    listing.add_argument("--json", action="store_true")

    close = sub.add_parser("close", help="清偿后置项")
    close.add_argument("id")
    close.add_argument("--ref", required=True)

    drop = sub.add_parser("drop", help="明确不做")
    drop.add_argument("id")
    drop.add_argument("--reason", required=True)

    rep = sub.add_parser("report", help="报告")
    rep.add_argument("--json", action="store_true")
    rep.add_argument("--unregistered", action="store_true")
    rep.add_argument("--queue", action="store_true",
                     help="同时列出 duty-review/QUEUE.md 观察室条目（只读，DEF-20261207-02）")

    scan = sub.add_parser("scan", help="扫描本次改动里未登记的后置措辞")
    scan.add_argument("--diff-base", default="HEAD")
    scan.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "add":
            item = add_item(
                root, title=args.title, why=args.why, owner=args.owner,
                surfaces=args.surface, trigger_type=args.trigger, expires=args.expires,
                event_file=args.event_file, event_contains=args.event_contains,
                event_exists=args.event_exists, event_absent=args.event_absent,
                closeout_kind=args.closeout, delete_paths=args.delete_path,
                forbid_contains=args.forbid_contains,
            )
            print(json.dumps(item, ensure_ascii=False, indent=2))
        elif args.command == "list":
            items = list_items(root, only_open=args.open, only_due=args.due)
            if args.json:
                print(json.dumps(items, ensure_ascii=False, indent=2))
            else:
                _print_items(items)
        elif args.command == "close":
            item = close_item(root, args.id, args.ref)
            print(json.dumps(item, ensure_ascii=False, indent=2))
        elif args.command == "drop":
            item = drop_item(root, args.id, args.reason)
            print(json.dumps(item, ensure_ascii=False, indent=2))
        elif args.command == "report":
            payload = report(root, unregistered=args.unregistered, queue=args.queue)
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(f"总计 {payload['total']}｜open {payload['open']}｜"
                      f"到期 {payload['due']}｜临期 {payload['near']}｜"
                      f"done {payload['done']}｜dropped {payload['dropped']}")
                if payload.get("due_ids"):
                    print("到期：" + "、".join(str(x) for x in payload["due_ids"]))
                if payload.get("near_ids"):
                    print("临期：" + "、".join(str(x) for x in payload["near_ids"]))
                for line in payload.get("unregistered", []):
                    print(f"[未登记] {line}")
        elif args.command == "scan":
            result = deferred.scan_added(root, args.diff_base)
            if args.json:
                print(json.dumps(result, ensure_ascii=False, indent=2))
            elif result["state"] != "ok":
                print(f"跳过：{result['detail']}")
            elif not result["hits"]:
                print("无未登记后置措辞")
            else:
                for hit in result["hits"]:
                    print(f"{hit['file']}:{hit['line']}: {hit['text']}")
            return 0 if (result["state"] != "ok" or not result["hits"]) else 1
    except (deferred.DeferredError, FileNotFoundError) as exc:
        print(f"atlas_defer: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
