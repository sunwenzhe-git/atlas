#!/usr/bin/env python3
"""单仓召回快照与派工信号（RFC-20261127-03 P1）。"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from _support.workflow_plan import PlanError, atomic_write_json, resolve_ac_domains

SNAPSHOT_FILE = "prediction-snapshot.json"
MANIFEST_FILE = "dispatch-manifest.json"
FRAS_SNAPSHOT_DIR = "prediction-fras"
TASK_OWNED_PREFIX = ".atlas/tasks/"
RUNTIME_PREFIXES = (".atlas/runs/", ".adapter-out/")


def _git(root: Path, *args: str) -> tuple[int, str]:
    try:
        pr = subprocess.run(
            ["git", "-c", "core.quotePath=false", *args],
            cwd=str(root), capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return pr.returncode, pr.stdout or ""


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _declared_dirty(root: Path) -> tuple[str, ...]:
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        from refresh_structure import load_local_dirty_paths  # noqa: PLC0415
        return load_local_dirty_paths(root)
    except Exception:
        return ()


def _declared_hit(path: str, declared: tuple[str, ...]) -> bool:
    for entry in declared:
        if entry.endswith("/"):
            if path.startswith(entry):
                return True
        elif path == entry:
            return True
    return False


def _porcelain_path(line: str) -> str:
    i = 0
    while i < len(line) and line[i] == " ":
        i += 1
    i += 2
    while i < len(line) and line[i] == " ":
        i += 1
    return line[i:].strip()


def clean_proof(root: Path) -> dict:
    rc, head = _git(root, "rev-parse", "HEAD")
    if rc != 0:
        return {"status": "not_git", "head": "", "tree": "", "dirty_files": [],
                "excluded_paths": [], "untracked_baseline": [], "porcelain_sha256": _sha("")}
    rc, tree = _git(root, "rev-parse", "HEAD^{tree}")
    if rc != 0:
        tree = ""
    rc, porcelain = _git(root, "status", "--porcelain", "--untracked-files=all")
    if rc != 0:
        return {"status": "git_error", "head": head.strip(), "tree": tree.strip(),
                "dirty_files": [], "excluded_paths": [], "untracked_baseline": [],
                "porcelain_sha256": _sha("")}
    rc_untracked, untracked = _git(root, "ls-files", "--others", "--exclude-standard")
    untracked_baseline = sorted({ln.strip() for ln in untracked.splitlines() if ln.strip()}) if rc_untracked == 0 else []
    declared = _declared_dirty(root)
    dirty: list[str] = []
    excluded: list[str] = []
    for line in porcelain.splitlines():
        path = _porcelain_path(line)
        if not path:
            continue
        if path.startswith((TASK_OWNED_PREFIX, *RUNTIME_PREFIXES)) or _declared_hit(path, declared):
            excluded.append(path)
        else:
            dirty.append(path)
    return {
        "status": "dirty" if dirty else "clean",
        "head": head.strip(),
        "tree": tree.strip(),
        "dirty_files": sorted(dirty),
        "excluded_paths": sorted(excluded),
        "untracked_baseline": untracked_baseline,
        "porcelain_sha256": _sha(porcelain),
    }


def _fras_files(root: Path) -> list[Path]:
    structure = root / ".atlas" / "spec" / "structure"
    files = sorted(structure.glob("**/cognition.fras")) if structure.is_dir() else []
    aoci = root / "aoci.code.txt"
    if aoci.is_file():
        files.append(aoci)
    return files


def _load_graph():
    adapters = Path(__file__).resolve().parents[1] / "adapters"
    if str(adapters) not in sys.path:
        sys.path.insert(0, str(adapters))
    import _graph  # noqa: PLC0415
    return _graph


def _snapshot_fras(root: Path, head: str, task_dir: Path) -> list[dict]:
    entries: list[dict] = []
    for path in _fras_files(root):
        rel = path.relative_to(root).as_posix()
        rc, blob_line = _git(root, "ls-tree", head, "--", rel)
        if rc != 0 or not blob_line.strip():
            continue
        blob = blob_line.split()[2]
        # 用原始字节落盘：文本模式在 Windows 会把 LF 译成 CRLF，快照字节与 git blob 哈希不符
        try:
            shown = subprocess.run(
                ["git", "-c", "core.quotePath=false", "show", f"{head}:{rel}"],
                cwd=str(root), capture_output=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if shown.returncode != 0:
            continue
        dest = task_dir / FRAS_SNAPSHOT_DIR / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(shown.stdout)
        rc, last = _git(root, "log", "-1", "--format=%H:%ct", head, "--", rel)
        last = last.strip() if rc == 0 else ""
        entries.append({
            "path": rel,
            "blob_sha": blob,
            "bytes_ref": dest.relative_to(root).as_posix(),
            "last_change": last,
        })
    return entries


def freeze_prediction_snapshot(root: Path, task: dict, task_dir: Path,
                               scope_paths: list[str] | None) -> dict:
    root = root.resolve()
    task_dir = task_dir.resolve()
    path = task_dir / SNAPSHOT_FILE
    if not path.is_file() and task.get("prediction_id"):
        disk_task: dict = {}
        try:
            disk_task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
        if not disk_task.get("prediction_id"):
            task = {key: value for key, value in task.items() if key != "prediction_id"}
        else:
            raise PlanError(f"预测快照缺失但 task.json 已记录 prediction_id：{task.get('prediction_id')}")
    if path.is_file():
        try:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PlanError(f"预测快照不可解析：{path}（{exc}）") from exc
        if snapshot.get("task_id") != task.get("id"):
            raise PlanError(f"预测快照 task_id 不匹配：{path}")
        if task.get("prediction_id") and snapshot.get("prediction_id") != task.get("prediction_id"):
            raise PlanError(f"预测快照 prediction_id 与 task.json 不一致：{path}")
        if task.get("prediction_id") and snapshot.get("status") != "ready":
            raise PlanError(f"已冻结预测快照被改为非 ready：{path}")
        if snapshot.get("status") == "ready" or snapshot.get("frozen") is True:
            if snapshot.get("status") != "ready":
                raise PlanError(f"已冻结预测快照被改动：{path}")
            expected_paths = sorted({str(p) for p in (scope_paths or []) if str(p).strip()})
            if snapshot.get("paths") != expected_paths:
                raise PlanError(f"预测快照 paths 不可变，dispatch 范围发生变化：{path}")
            rc, current_head = _git(root, "rev-parse", "HEAD")
            if rc != 0 or current_head.strip() != snapshot.get("base_commit"):
                raise PlanError(
                    f"预测快照 base 已变化（{snapshot.get('base_commit')} → {current_head.strip() or '未知'}）："
                    f"{path}；禁止用收口后的代码态重冻预测，请换新任务或人工核验后重置快照")
            return snapshot
        # 非 ready 只是未满足前置（脏树/非 git），清理后允许重新 dispatch 重试。

    proof = clean_proof(root)
    snapshot: dict = {
        "schema_version": 1,
        "task_id": task.get("id"),
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "paths": sorted({str(p) for p in (scope_paths or []) if str(p).strip()}),
        "clean_proof": proof,
        "fras_snapshot": [],
        "fras_snapshot_digest": _sha(""),
        "business_tree_digest": _sha(""),
        "status": "not_ready",
    }
    if proof["status"] == "not_git":
        snapshot["reason"] = "not_git"
        atomic_write_json(path, snapshot)
        return snapshot
    if proof["status"] == "git_error":
        snapshot["reason"] = "prediction_git_error"
        atomic_write_json(path, snapshot)
        return snapshot
    if proof["status"] == "dirty":
        snapshot["reason"] = "prediction_blocked_dirty"
        atomic_write_json(path, snapshot)
        return snapshot
    fras_files = _fras_files(root)
    if fras_files:
        rc, fras_status = _git(root, "status", "--porcelain", "--untracked-files=all",
                               "--", *[p.relative_to(root).as_posix() for p in fras_files])
        if rc == 0 and fras_status.strip():
            snapshot["reason"] = "fras_dirty"
            atomic_write_json(path, snapshot)
            return snapshot

    fras = _snapshot_fras(root, proof["head"], task_dir)
    fras_digest = _sha(json.dumps(fras, ensure_ascii=False, sort_keys=True))
    tree_digest = _sha("\n".join([
        proof["head"], proof["tree"], proof["porcelain_sha256"], fras_digest,
    ]))
    prediction_id = _sha("\n".join([
        str(task.get("id") or ""), proof["head"], json.dumps(snapshot["paths"]), fras_digest,
    ]))[:16]
    snapshot.update({
        "prediction_id": prediction_id,
        "base_commit": proof["head"],
        "tree": proof["tree"],
        "prediction_head": proof["head"],
        "fras_snapshot": fras,
        "fras_snapshot_digest": fras_digest,
        "business_tree_digest": tree_digest,
        "status": "ready",
        "frozen": True,
    })
    atomic_write_json(path, snapshot)
    return snapshot


def _parse_fras_files(files: list[Path]) -> tuple[dict[str, list[dict]], list[dict]]:
    graph = _load_graph()
    by_file: dict[str, list[dict]] = {}
    invalid: list[dict] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        entries = graph.read_cognition_fras(path)
        by_file[path.as_posix()] = entries
        meaningful = [ln.strip() for ln in text.splitlines()
                      if ln.strip() and not ln.lstrip().startswith("#")]
        bad_lines = [line for line in meaningful if graph.read_cognition_fras_line(line) is None]
        if bad_lines:
            invalid.append({"file": path.as_posix(), "count": len(bad_lines), "lines": bad_lines})
    return by_file, invalid


def _read_fras(root: Path) -> tuple[set[str], dict[str, list[dict]], int]:
    parsed, invalid = _parse_fras_files(_fras_files(root))
    by_file = {Path(name).relative_to(root).as_posix(): entries for name, entries in parsed.items()}
    paths: set[str] = set()
    for entries in by_file.values():
        paths.update(entry["path"].replace("\\", "/").removeprefix("./") for entry in entries)
    return paths, by_file, sum(item["count"] for item in invalid)


def two_hop_advisory(root: Path, seed_paths: list[str], *,
                     fras_files: list[Path] | None = None, limit: int = 20) -> dict:
    root = Path(root)
    files = _fras_files(root) if fras_files is None else fras_files
    by_file, _ = _parse_fras_files(files)
    seeds = {p.replace("\\", "/").removeprefix("./") for p in seed_paths if p}
    reverse: dict[str, set[str]] = {}
    for entries in by_file.values():
        for entry in entries:
            src = entry["path"].replace("\\", "/").removeprefix("./")
            for dep in entry.get("r") or []:
                reverse.setdefault(dep.replace("\\", "/").removeprefix("./"), set()).add(src)
    hop1: set[str] = set()
    for seed in seeds:
        hop1.update(reverse.get(seed, set()))
    parents: dict[str, set[str]] = {}
    for parent in hop1:
        for candidate in reverse.get(parent, set()):
            if candidate not in seeds and candidate not in hop1 and (root / candidate).is_file():
                parents.setdefault(candidate, set()).add(parent)
    selected = sorted(parents)[:limit]
    return {
        "candidates": selected,
        "via": {candidate: sorted(parents[candidate]) for candidate in selected},
        "limit_hit": len(parents) > limit,
    }


def snapshot_fras_files(root: Path, snapshot: dict) -> list[Path]:
    root = Path(root).resolve()
    if not snapshot.get("prediction_head"):
        raise ValueError("预测快照缺 prediction_head")
    entries = snapshot.get("fras_snapshot") or []
    expected_digest = _sha(json.dumps(entries, ensure_ascii=False, sort_keys=True))
    if snapshot.get("fras_snapshot_digest") and snapshot["fras_snapshot_digest"] != expected_digest:
        raise ValueError("FRAS 快照摘要不符")
    if snapshot.get("fras_snapshot_digest"):
        expected_id = _sha("\n".join([
            str(snapshot.get("task_id") or ""), str(snapshot["prediction_head"]),
            json.dumps(snapshot.get("paths") or []), expected_digest,
        ]))[:16]
        if snapshot.get("prediction_id") and snapshot["prediction_id"] != expected_id:
            raise ValueError("预测快照 prediction_id 不符")
    files: list[Path] = []
    for entry in entries:
        ref = Path(str(entry.get("bytes_ref") or ""))
        path = (root / ref).resolve()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValueError("FRAS 快照 bytes_ref 越界") from exc
        if not path.is_file():
            raise ValueError(f"FRAS 快照缺失：{ref}")
        content = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        if entry.get("blob_sha") and blob != entry["blob_sha"]:
            raise ValueError(f"FRAS 快照哈希不符：{ref}")
        files.append(path)
    return files


def classify_prediction_files(root: Path, snapshot: dict, actual: set[str]) -> tuple[dict[str, str], list[str], dict]:
    root = Path(root).resolve()
    files = snapshot_fras_files(root, snapshot)
    by_file, invalid = _parse_fras_files(files)
    rows: dict[str, list[tuple[dict, str]]] = {}
    invalid_paths: set[str] = set()
    history = {(root / str(e.get("bytes_ref") or "")).resolve(): e.get("last_change") or ""
               for e in snapshot.get("fras_snapshot") or []}
    for item in invalid:
        for line in item["lines"]:
            token = line.split("[", 1)[0].strip() if "[" in line else line.split(":", 1)[0].strip()
            invalid_paths.add(token.replace("\\", "/").removeprefix("./"))
    for filename, entries in by_file.items():
        for entry in entries:
            rows.setdefault(entry["path"].replace("\\", "/").removeprefix("./"), []).append(
                (entry, history.get(Path(filename).resolve(), "")))
    head = str(snapshot.get("prediction_head") or "")
    states: dict[str, str] = {}
    warns: list[str] = []
    for path in sorted(actual):
        if path in invalid_paths:
            states[path] = "invalid"
            continue
        entries = rows.get(path) or []
        if not entries:
            states[path] = "cold"
            continue
        stale = False
        for entry, fras_last in entries:
            rc, target_last = _git(root, "log", "-1", "--format=%H:%ct", head, "--", path)
            target_last = target_last.strip() if rc == 0 else ""
            if not fras_last or not target_last:
                stale = True
                break
            for related in [path, *(entry.get("r") or [])]:
                rc, _ = _git(root, "cat-file", "-e", f"{head}:{related}")
                if rc != 0:
                    stale = True
                    break
            fras_ts, target_ts = fras_last.rsplit(":", 1)[-1], target_last.rsplit(":", 1)[-1]
            if stale or (fras_ts.isdigit() and target_ts.isdigit() and int(target_ts) > int(fras_ts)):
                stale = True
                break
        states[path] = "stale" if stale else "known"
    if not files and snapshot.get("fras_snapshot"):
        warns.append("fras_snapshot_unavailable")
    stats = {"valid_rows": sum(len(entries) for entries in by_file.values()),
             "invalid_rows": sum(item["count"] for item in invalid),
             "related_valid_rows": sum(len(entries) for path, entries in rows.items() if path in actual),
             "stale_rows": sum(len(entries) for path, entries in rows.items() if states.get(path) == "stale")}
    return states, warns, stats


def _path_domains(root: Path, paths: list[str]) -> tuple[set[str], list[str]]:
    meta_path = root / ".atlas" / "spec" / "structure" / "_meta.json"
    if not meta_path.is_file():
        return set(), []
    try:
        domains = json.loads(meta_path.read_text(encoding="utf-8")).get("domains") or []
    except (OSError, json.JSONDecodeError):
        return set(), ["structure_meta_invalid"]
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    try:
        from refresh_structure import domain_of  # noqa: PLC0415
    except Exception:
        return set(), ["structure_helper_unavailable"]
    found: set[str] = set()
    for path in paths:
        domain = domain_of(path, domains)
        if domain:
            found.add(domain)
    return found, []


def build_dispatch_manifest(root: Path, task: dict, scope_paths: list[str] | None,
                            snapshot: dict, rendered_specs: str) -> dict:
    root = root.resolve()
    paths = sorted({str(p) for p in (scope_paths or []) if str(p).strip()})
    declared = {str(d) for d in (task.get("affected_domains") or []) if str(d).strip()}
    # 与 plan 落卡同源：取 AC 定义所在域文件的真实 slug，不按编号中段猜（RFC-20261229-01 子案 D）。
    ac_domains = set(resolve_ac_domains(root, [str(ac) for ac in (task.get("acs") or [])]))
    path_domains, warnings = _path_domains(root, paths)
    fras_paths, fras_by_file, invalid_rows = _read_fras(root)
    fras_domains: set[str] = set()
    relevant_fras: set[str] = set()
    for rel, entries in fras_by_file.items():
        parts = Path(rel).parts
        domain = None
        if "current" in parts:
            idx = parts.index("current")
            if idx + 1 < len(parts):
                domain = parts[idx + 1]
        for entry in entries:
            candidates = {entry["path"].replace("\\", "/").removeprefix("./")}
            candidates.update(d.replace("\\", "/").removeprefix("./") for d in entry.get("r") or [])
            if candidates.intersection(paths):
                relevant_fras.add(rel)
                if domain:
                    fras_domains.add(domain)
                break
    cold = sorted(p for p in paths if (root / p).is_file() and p not in fras_paths)
    unresolved = sorted(p for p in paths if not (root / p).is_file())
    unknown = sorted(declared - path_domains - fras_domains)
    if declared and path_domains and not declared.intersection(path_domains):
        warnings.append("domain_path_conflict")
    if unknown:
        warnings.append("declared_domain_unmapped")
    if invalid_rows:
        warnings.append("fras_invalid_rows")
    try:
        advisory_files = snapshot_fras_files(root, snapshot) if snapshot.get("status") == "ready" else []
        advisory = two_hop_advisory(root, paths, fras_files=advisory_files, limit=20)
    except (OSError, ValueError) as exc:
        advisory = {"candidates": [], "via": {}, "limit_hit": False}
        warnings.append(f"fras_snapshot_unavailable:{exc}")
    if not paths:
        warnings.append("no_scope_paths")
    if snapshot.get("status") != "ready":
        reason = str(snapshot.get("reason") or snapshot.get("status") or "not_ready")
        warnings.append(reason if reason.startswith("prediction_") else f"prediction_{reason}")

    drift: list[dict] = []
    head = snapshot.get("prediction_head") or ""
    if head:
        snapshot_by_path = {e["path"]: e for e in snapshot.get("fras_snapshot") or []}
        for rel in sorted(relevant_fras):
            fras_last = snapshot_by_path.get(rel, {}).get("last_change", "")
            fras_ts = fras_last.rsplit(":", 1)[-1] if fras_last else ""
            for entry in fras_by_file.get(rel, []):
                src = entry["path"].replace("\\", "/").removeprefix("./")
                rc, _ = _git(root, "cat-file", "-e", f"{head}:{src}")
                if rc != 0:
                    drift.append({"kind": "dead_row", "fras_file": rel, "target_path": src})
            for target in paths:
                rc, last = _git(root, "log", "-1", "--format=%H:%ct", head, "--", target)
                last = last.strip() if rc == 0 else ""
                target_ts = last.rsplit(":", 1)[-1] if last else ""
                if target_ts.isdigit() and fras_ts.isdigit() and int(target_ts) > int(fras_ts):
                    drift.append({"kind": "possibly_stale", "fras_file": rel, "target_path": target})
    if drift:
        warnings.append("fras_possibly_stale")

    return {
        "schema_version": 1,
        "task_id": task.get("id"),
        "prediction_id": snapshot.get("prediction_id"),
        "scope_paths": paths,
        "domains": {
            "declared": sorted(declared),
            "ac": sorted(ac_domains),
            "path": sorted(path_domains),
            "fras": sorted(fras_domains),
            "union": sorted(declared | ac_domains | path_domains | fras_domains),
            "unknown": unknown,
        },
        "cold_files": cold,
        "aoci_candidates_2hop": advisory["candidates"],
        "aoci_2hop_via": advisory["via"],
        "advisory_limit_hit": advisory["limit_hit"],
        "unresolved_scopes": unresolved,
        "drift": drift,
        "invalid_fras_rows": invalid_rows,
        "injected": {
            "spec_chars": len(rendered_specs),
            "advisory_chars": sum(len(p) + sum(len(v) for v in via)
                                  for p, via in advisory["via"].items()),
        },
        "warnings": sorted(set(warnings)),
    }


def render_manifest_section(manifest: dict) -> str:
    lines = ["", "## 6. 召回校准（advisory）", ""]
    warnings = manifest.get("warnings") or []
    if warnings:
        lines.append("- 信号：" + "、".join(f"`{w}`" for w in warnings))
    if not manifest.get("scope_paths"):
        lines.append("- 未提供改动路径（`paths` 为空）：**代码文件召回不成立**，仅域指针兜底；"
                     "请补 `--paths` 或任务卡 `paths` 后重新派工。")
    if manifest.get("cold_files"):
        cold = manifest["cold_files"]
        lines.append("- 无 FRAS 账文件（请直读源码，收口时考虑补账）：" +
                     "、".join(f"`{p}`" for p in cold[:30]) +
                     (f" …另 {len(cold) - 30} 条" if len(cold) > 30 else ""))
    if manifest.get("unresolved_scopes"):
        unresolved = manifest["unresolved_scopes"]
        lines.append("- 目录或不存在路径（未做逐文件冷门判定）：" +
                     "、".join(f"`{p}`" for p in unresolved[:30]) +
                     (f" …另 {len(unresolved) - 30} 条" if len(unresolved) > 30 else ""))
    if manifest.get("aoci_candidates_2hop"):
        lines.append("- 二跳 advisory 候选（仅暴露，不进入生产预测集）：")
        for candidate in manifest["aoci_candidates_2hop"]:
            via = "、".join(manifest.get("aoci_2hop_via", {}).get(candidate) or [])
            lines.append(f"  - `{candidate}`（via `{via}`）")
    if manifest.get("advisory_limit_hit"):
        lines.append("- 二跳候选已达 20 条上限。")
    if manifest.get("drift"):
        drift = manifest["drift"]
        lines.append("- 可能过期的 FRAS 行：" +
                     "、".join(f"`{d['fras_file']}` → `{d['target_path']}`" for d in drift[:20]) +
                     (f" …另 {len(drift) - 20} 条" if len(drift) > 20 else ""))
    if not warnings and not manifest.get("cold_files") and not manifest.get("unresolved_scopes") and not manifest.get("drift"):
        lines.append("- 未发现域/冷门/漂移异常。")
    lines.append("")
    return "\n".join(lines)
