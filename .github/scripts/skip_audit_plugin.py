#!/usr/bin/env python3
"""Pytest plugin recording canonical nodeids, collection skips, and skip reasons."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def _norm_nodeid(nodeid: str) -> str:
    return nodeid.replace("\\", "/")


def _extract_skip_reason(longrepr) -> str:
    if longrepr is None:
        return ""
    if isinstance(longrepr, tuple) and len(longrepr) >= 3:
        msg = str(longrepr[2] or "").strip()
    else:
        msg = str(longrepr).strip()
    if msg.startswith("Skipped:"):
        msg = msg[len("Skipped:"):].strip()
    return msg


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".skip-audit-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


class SkipAuditPlugin:
    """Collect runtime skipped nodeids, collection skips, and non-empty reasons."""

    def __init__(self, env_label: str = "", out_path: Path | None = None) -> None:
        self.env_label = env_label
        self.out_path = out_path
        self.collected_nodes: list[str] = []
        self.skipped: dict[str, dict[str, str]] = {}
        self.collection_skips: list[dict[str, str]] = []
        self.xfailed: list[str] = []
        self.xpassed: list[str] = []
        self.passed: set[str] = set()
        self.failed: set[str] = set()
        self.errors: set[str] = set()

    def pytest_collection_finish(self, session) -> None:
        self.collected_nodes = sorted(
            {_norm_nodeid(item.nodeid) for item in getattr(session, "items", [])}
        )

    def pytest_collectreport(self, report) -> None:
        if not getattr(report, "skipped", False):
            return
        mod = _norm_nodeid(str(getattr(report, "nodeid", "") or ""))
        if not mod:
            return
        key = mod if mod.endswith("::<collection-skip>") else f"{mod}::<collection-skip>"
        reason = _extract_skip_reason(getattr(report, "longrepr", None))
        entry = {"nodeid": key, "module": mod, "reason": reason}
        self.collection_skips.append(entry)
        self.skipped[key] = {"reason": reason, "when": "collect"}

    def pytest_runtest_logreport(self, report) -> None:
        nodeid = _norm_nodeid(str(getattr(report, "nodeid", "") or ""))
        if not nodeid:
            return
        wasxfail = bool(getattr(report, "wasxfail", False))
        when = str(getattr(report, "when", "") or "")
        if wasxfail:
            if report.skipped:
                if nodeid not in self.xfailed:
                    self.xfailed.append(nodeid)
            elif report.passed and when == "call":
                if nodeid not in self.xpassed:
                    self.xpassed.append(nodeid)
            return
        if report.skipped:
            reason = _extract_skip_reason(getattr(report, "longrepr", None))
            self.skipped[nodeid] = {"reason": reason, "when": when}
            return
        if report.failed:
            if when == "call":
                self.failed.add(nodeid)
            else:
                self.errors.add(nodeid)
            return
        if report.passed and when == "call":
            self.passed.add(nodeid)

    def to_dict(self) -> dict:
        empty_reasons = sorted(
            nid for nid, info in self.skipped.items() if not str(info.get("reason") or "").strip()
        )
        return {
            "env_label": self.env_label,
            "collected_count": len(self.collected_nodes),
            "collected_nodes": self.collected_nodes,
            "skipped_nodes": sorted(self.skipped),
            "skipped": {k: self.skipped[k] for k in sorted(self.skipped)},
            "collection_skips": sorted(self.collection_skips, key=lambda x: x["nodeid"]),
            "xfailed": sorted(self.xfailed),
            "xpassed": sorted(self.xpassed),
            "passed_count": len(self.passed),
            "failed_count": len(self.failed),
            "error_count": len(self.errors),
            "empty_reasons": empty_reasons,
        }

    def write(self, path: Path | None = None) -> Path | None:
        target = path or self.out_path
        if target is None:
            return None
        _atomic_write_json(Path(target), self.to_dict())
        return Path(target)

    def pytest_sessionfinish(self, session, exitstatus) -> None:
        self.write()
