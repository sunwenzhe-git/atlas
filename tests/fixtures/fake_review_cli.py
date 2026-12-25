#!/usr/bin/env python3
"""Deterministic fake review CLI for cross-platform CI smoke tests."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--preview" in args:
        print("Will review 1")
        return 0

    if os.environ.get("FAKE_FAIL_ONCE") == "1":
        marker = os.environ.get("FAKE_FAIL_MARKER", "").strip()
        if marker:
            marker_path = Path(marker)
            if not marker_path.exists():
                marker_path.parent.mkdir(parents=True, exist_ok=True)
                marker_path.write_text("failed-once\n", encoding="utf-8")
                sys.stderr.write("FAKE_FAIL_ONCE triggered\n")
                return 7

    if "--output" not in args:
        sys.stderr.write("missing --output\n")
        return 2
    if os.environ.get("FAKE_SKIP_REVIEW_OUTPUT") == "1":
        print("fake reviewer omitted output")
        return 0
    out_path = Path(args[args.index("--output") + 1])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    target_file = os.environ.get("FAKE_REVIEW_FILE", "src/app.py")
    payload = {
        "status": "completed",
        "summary": {"files_reviewed": 1, "comments": 0},
        "comments": [],
        "warnings": [],
        "manifest": {
            "coverage": {
                "completed": [{"path": target_file}],
                "failed": [],
                "waived": [],
                "reused": [],
                "selected": [{"path": target_file}],
            }
        },
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
