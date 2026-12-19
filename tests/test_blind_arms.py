#!/usr/bin/env python3
"""`scripts/blind_arms.py` 的验收测试（`RFC-20261210-02` 小件 1/2）。

覆盖 RFC §2.4 表格全部项目：同随机串复用、跨随机串两种分配、只入包相对基线的改动
与未跟踪文件、装配体逐路径留痕、`.webm` 默认挡 / `--keep` 放回、被忽略文件不入包、
修改时间归零、`.atlas/` 外基线不同即拒、映射文件位置、路径绊线、内容绊线 + 剔除留痕、
`asymmetric_exclusion`、非空包目录拒绝、`check` 四态与多判者统一方向。

四枚变异钉 M319–M322（取号按 `tests/` 当前最大 M318 顺延）：
摘掉绊线 / 洗牌改排序直配 / 合取核对恒通过 / 装配体默认剔除改放行——各自让对应的
正断言实跑变红；负断言先摘守卫，再恢复。
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "blind_arms", PKG_ROOT / "scripts" / "blind_arms.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ba = _load()


# --------------------------------------------------------------------------- 夹具


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)
    assert proc.returncode == 0, f"git {' '.join(args)} 失败：{proc.stderr}"
    return proc.stdout.strip()


def _make_origin(root: Path) -> str:
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    (root / "README.md").write_text("# base\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "app.py").write_text("v1\n", encoding="utf-8")
    (root / ".gitignore").write_text("*.log\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return _git(root, "rev-parse", "HEAD")


def _clone(origin: Path, dest: Path) -> Path:
    _git(dest.parent, "clone", "-q", str(origin), str(dest))
    _git(dest, "config", "user.email", "test@example.com")
    _git(dest, "config", "user.name", "Test")
    return dest


def _two_arms(tmp_path: Path) -> tuple[Path, str, Path, Path]:
    origin = tmp_path / "origin"
    base = _make_origin(origin)
    work1 = _clone(origin, tmp_path / "work1")
    work2 = _clone(origin, tmp_path / "work2")
    return origin, base, work1, work2


def _pack(work1: Path, work2: Path, base: str, out: Path, mapping: Path,
          extra: list[str] | None = None) -> int:
    argv = ["pack", "--task", "L3-T1",
            "--arm", f"alpha={work1}@{base}", "--arm", f"beta={work2}@{base}",
            "--out", str(out), "--mapping", str(mapping)]
    return ba.main(argv + list(extra or []))


def _mapping(mapping: Path) -> dict:
    return json.loads(mapping.read_text(encoding="utf-8"))


def _anon_of(payload: dict, arm: str) -> str:
    return next(a for a, label in payload["arm_labels"].items() if label == arm)


def _package_files(out: Path) -> list[str]:
    return sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())


# --------------------------------------------------------------------------- pack


def test_pack_only_changes_and_untracked_and_ignored(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "src" / "app.py").write_text("v2\n", encoding="utf-8")
    (work1 / "notes.md").write_text("hello\n", encoding="utf-8")
    (work1 / "secret.log").write_text("ignored\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 0
    files = _package_files(out)
    assert any(f.endswith("src/app.py") for f in files)
    assert any(f.endswith("notes.md") for f in files)
    assert not any(f.endswith("secret.log") for f in files), "被忽略文件不得入包"
    assert not any(f.endswith("README.md") for f in files), "未改动文件不得入包"


from _platform import platform_skip


@platform_skip(
    expected_on=["windows-git-bash", "windows-native"],
    kind="platform_exclusive",
    reason="Windows NTFS 无 POSIX 0600 文件模式位",
)
def test_pack_sets_posix_private_mode(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "src" / "app.py").write_text("v2\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 0
    assert (mapping.stat().st_mode & 0o777) == 0o600


def test_pack_blocks_assembly_and_traces(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / ".atlas" / "scripts").mkdir(parents=True)
    (work1 / ".atlas" / "scripts" / "x.py").write_text("print(1)\n", encoding="utf-8")
    (work1 / ".atlas" / "spec").mkdir(parents=True)
    (work1 / ".atlas" / "spec" / "keep.md").write_text("spec\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 0
    files = _package_files(out)
    assert any(f.endswith(".atlas/spec/keep.md") for f in files)
    assert not any(f.endswith(".atlas/scripts/x.py") for f in files)
    payload = _mapping(mapping)
    blocked = payload["blocked"][_anon_of(payload, "alpha")]
    assert any(item["path"] == ".atlas/scripts/x.py" for item in blocked), "装配体须逐路径留痕"


def test_pack_archive_default_blocked_then_keep_with_reason(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "evidence.webm").write_bytes(b"fake-record")
    out1, map1 = tmp_path / "pkg1", tmp_path / "evidence" / "map1.json"
    assert _pack(work1, work2, base, out1, map1) == 0
    assert not any(f.endswith("evidence.webm") for f in _package_files(out1))
    payload = _mapping(map1)
    blocked = payload["blocked"][_anon_of(payload, "alpha")]
    assert any(item["path"] == "evidence.webm" for item in blocked)

    out2, map2 = tmp_path / "pkg2", tmp_path / "evidence" / "map2.json"
    assert _pack(work1, work2, base, out2, map2,
                 ["--keep", "*.webm", "--keep-reason", "确属证据"]) == 0
    assert any(f.endswith("evidence.webm") for f in _package_files(out2))


def test_pack_noise_note_lands_at_root_and_is_scanned(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "src" / "app.py").write_text("v2\n", encoding="utf-8")
    noise = tmp_path / "noise.md"
    noise.write_text("同配置复跑差 ±2ms\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping, ["--noise", str(noise)]) == 0
    assert "NOISE.md" in _package_files(out), "噪声带说明须落包根"

    leaky = tmp_path / "leaky-noise.md"
    leaky.write_text("数据来自 work1\n", encoding="utf-8")
    out2, map2 = tmp_path / "pkg2", tmp_path / "evidence" / "map2.json"
    assert _pack(work1, work2, base, out2, map2, ["--noise", str(leaky)]) == 1
    assert not out2.exists()


def test_pack_zeroes_mtime(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "src" / "app.py").write_text("v2\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 0
    for p in [out, *out.rglob("*")]:
        assert int(p.stat().st_mtime) == ba.FIXED_MTIME, f"修改时间未归零：{p}"


def test_pack_same_seed_reproduces_mapping_and_fingerprint(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "src" / "app.py").write_text("v2\n", encoding="utf-8")
    out1, map1 = tmp_path / "pkg1", tmp_path / "evidence" / "map1.json"
    out2, map2 = tmp_path / "pkg2", tmp_path / "evidence" / "map2.json"
    assert _pack(work1, work2, base, out1, map1, ["--seed", "same-seed"]) == 0
    assert _pack(work1, work2, base, out2, map2, ["--seed", "same-seed"]) == 0
    assert _mapping(map1) == _mapping(map2)
    assert _mapping(map1)["package_fingerprint"] == _mapping(map2)["package_fingerprint"]


def test_pack_baseline_diff_outside_atlas_rejected(tmp_path: Path) -> None:
    origin = tmp_path / "origin"
    base1 = _make_origin(origin)
    (origin / "docs").mkdir()
    (origin / "docs" / "x.md").write_text("changed\n", encoding="utf-8")
    _git(origin, "add", "-A")
    _git(origin, "commit", "-qm", "docs")
    base2 = _git(origin, "rev-parse", "HEAD")
    work1 = _clone(origin, tmp_path / "work1")
    work2 = _clone(origin, tmp_path / "work2")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    argv = ["pack", "--task", "L3-T1",
            "--arm", f"alpha={work1}@{base1}", "--arm", f"beta={work2}@{base2}",
            "--out", str(out), "--mapping", str(mapping)]
    assert ba.main(argv) == 1
    assert not out.exists(), "被拒时不得留下包目录"


def test_pack_baseline_diff_only_in_atlas_is_confounder(tmp_path: Path) -> None:
    origin = tmp_path / "origin"
    base1 = _make_origin(origin)
    (origin / ".atlas" / "spec").mkdir(parents=True)
    (origin / ".atlas" / "spec" / "note.md").write_text("spec\n", encoding="utf-8")
    _git(origin, "add", "-A")
    _git(origin, "commit", "-qm", "atlas")
    base2 = _git(origin, "rev-parse", "HEAD")
    work1 = _clone(origin, tmp_path / "work1")
    work2 = _clone(origin, tmp_path / "work2")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    argv = ["pack", "--task", "L3-T1",
            "--arm", f"alpha={work1}@{base1}", "--arm", f"beta={work2}@{base2}",
            "--out", str(out), "--mapping", str(mapping)]
    assert ba.main(argv) == 0
    assert _mapping(mapping)["baseline_diff_in_atlas"] == [".atlas/spec/note.md"]


def test_pack_rejects_existing_out_dir(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    out = tmp_path / "pkg"
    out.mkdir()
    (out / "stale.txt").write_text("x\n", encoding="utf-8")
    assert _pack(work1, work2, base, out, tmp_path / "evidence" / "map.json") == 1


def test_pack_rejects_mapping_inside_out_or_same_parent(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    out = tmp_path / "pkg"
    assert _pack(work1, work2, base, out, out / "map.json") == 1
    assert _pack(work1, work2, base, tmp_path / "pkg2", tmp_path / "map.json") == 1
    assert _pack(work1, work2, base, tmp_path / "pkg3",
                 tmp_path / "evidence" / "map.json") == 0


def test_pack_rejects_arm_name_in_path(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "notes-alpha.md").write_text("neutral\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 1
    assert not out.exists()


def test_pack_rejects_source_dir_name_in_content_then_exclude(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "notes.md").write_text("created in work1\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 1
    assert not out.exists()

    out2, map2 = tmp_path / "pkg2", tmp_path / "evidence" / "map2.json"
    assert _pack(work1, work2, base, out2, map2,
                 ["--exclude", "notes.md", "--exclude-reason", "内容含来源目录名"]) == 0
    payload = _mapping(map2)
    excluded = payload["excluded"][_anon_of(payload, "alpha")]
    assert any(item["path"] == "notes.md" for item in excluded), "剔除清单须留痕"
    # 随机串只进映射文件，不进标准输出
    assert payload["seed"]


def test_pack_seed_not_in_stdout(tmp_path: Path, capsys) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "src" / "app.py").write_text("v2\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping, ["--seed", "do-not-print-me"]) == 0
    assert "do-not-print-me" not in capsys.readouterr().out
    assert _mapping(mapping)["seed"] == "do-not-print-me"


def test_pack_marks_asymmetric_exclusion(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "same.txt").write_text("neutral\n", encoding="utf-8")
    (work2 / "same.txt").write_text("neutral\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping,
                 ["--exclude", "alpha:same.txt", "--exclude-reason", "单臂剔除"]) == 0
    payload = _mapping(mapping)
    assert any(item["path"] == "same.txt" for item in payload["asymmetric_exclusion"])


# --------------------------------------------------------------------------- order


def test_order_requires_identical_baseline_and_prints_order(tmp_path: Path, capsys) -> None:
    origin = tmp_path / "origin"
    base = _make_origin(origin)
    work1 = _clone(origin, tmp_path / "work1")
    work2 = _clone(origin, tmp_path / "work2")
    argv = ["order", "--task", "L3-T1",
            "--arm", f"alpha={work1}@{base}", "--arm", f"beta={work2}@{base}"]
    assert ba.main(argv) == 0
    out = capsys.readouterr().out
    assert "执行顺序：" in out
    assert "随机串" in out, "未给 --seed 时须自产并打印"

    argv_seed = argv + ["--seed", "fixed"]
    assert ba.main(argv_seed) == 0
    first = capsys.readouterr().out
    assert ba.main(argv_seed) == 0
    assert capsys.readouterr().out == first, "同一随机串重跑顺序须相同"


def test_order_rejects_baseline_diff_outside_atlas(tmp_path: Path) -> None:
    origin = tmp_path / "origin"
    base1 = _make_origin(origin)
    (origin / "README.md").write_text("# changed\n", encoding="utf-8")
    _git(origin, "commit", "-qam", "readme")
    base2 = _git(origin, "rev-parse", "HEAD")
    work1 = _clone(origin, tmp_path / "work1")
    work2 = _clone(origin, tmp_path / "work2")
    argv = ["order", "--task", "L3-T1",
            "--arm", f"alpha={work1}@{base1}", "--arm", f"beta={work2}@{base2}"]
    assert ba.main(argv) == 1


def test_order_rejects_short_or_substring_scan_words(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    argv = ["order", "--task", "L3-T1",
            "--arm", f"A={work1}@{base}", "--arm", f"beta={work2}@{base}"]
    assert ba.main(argv) == 2, "臂标签不足 3 字符须按用法错误拒绝"


# --------------------------------------------------------------------------- 标签分配


def _assert_two_assignments_appear() -> None:
    seen = set()
    for i in range(200):
        mapping = ba._assign_labels(["alpha", "beta"], f"seed-{i}")
        seen.add((mapping["P"], mapping["Q"]))
    assert seen == {("alpha", "beta"), ("beta", "alpha")}, f"跨随机串两种分配未都出现：{seen}"


def test_label_assignment_reproducible_and_varied() -> None:
    assert ba._assign_labels(["alpha", "beta"], "s") == ba._assign_labels(["alpha", "beta"], "s")
    _assert_two_assignments_appear()


# --------------------------------------------------------------------------- check


_OK_REPLY = """方向：P 相对 Q
V1 功能完整：真
V2 正确性证据：真
V3 测试与验收产物：真
V4 可维护性：真
V5 文档一致性：真
总判定：不差于
理由：六格一致
"""


def _check(tmp_path: Path, texts: list[str]) -> int:
    paths = []
    for idx, text in enumerate(texts):
        p = tmp_path / f"reply{idx}.txt"
        p.write_text(text, encoding="utf-8")
        paths.append(str(p))
    argv = ["check", "--labels", "P,Q"]
    for p in paths:
        argv += ["--reply", p]
    return ba.main(argv)


def test_check_ok_and_normalization(tmp_path: Path) -> None:
    assert _check(tmp_path, [_OK_REPLY]) == 0
    normalized = """**方向：P 相对 Q**
**V1 功能完整：true**
**V2 正确性证据：是**
**V3 测试与验收产物：真。**
**V4 可维护性：真**
**V5 文档一致性：真**
**总判定：不差于**
**理由：格式规整。**
"""
    assert _check(tmp_path, [normalized]) == 0


def test_check_malformed_missing_cell(tmp_path: Path) -> None:
    text = _OK_REPLY.replace("V5 文档一致性：真\n", "")
    assert _check(tmp_path, [text]) == 1


def test_check_inconsistent_conjunction(tmp_path: Path) -> None:
    text = _OK_REPLY.replace("总判定：不差于", "总判定：差于")
    assert _check(tmp_path, [text]) == 1


def test_check_indistinguishable_requires_noise_band(tmp_path: Path) -> None:
    text = _OK_REPLY.replace("总判定：不差于", "总判定：indistinguishable")
    assert _check(tmp_path, [text]) == 1
    with_noise = text.replace("理由：", "噪声带：同配置复跑差 3ms，见 NOISE.md\n理由：")
    assert _check(tmp_path, [with_noise]) == 0


def test_check_unjudgeable_allows_blank_cells(tmp_path: Path) -> None:
    text = "方向：P 相对 Q\n总判定：不可判\n理由：无法从 diff 区分\n"
    assert _check(tmp_path, [text]) == 0


def test_check_multi_reply_unifies_direction(tmp_path: Path) -> None:
    flipped = """方向：Q 相对 P
V1 功能完整：假
V2 正确性证据：假
V3 测试与验收产物：假
V4 可维护性：假
V5 文档一致性：假
总判定：差于
理由：统一方向后与 P 相对 Q 一致
"""
    assert _check(tmp_path, [_OK_REPLY, flipped]) == 0


def test_check_multi_reply_opposite_is_judge_conflict(tmp_path: Path) -> None:
    opposite = """方向：Q 相对 P
V1 功能完整：真
V2 正确性证据：真
V3 测试与验收产物：真
V4 可维护性：真
V5 文档一致性：真
总判定：不差于
理由：与另一判者相反
"""
    assert _check(tmp_path, [_OK_REPLY, opposite]) == 1


# --------------------------------------------------------------------------- 变异钉 M319–M322


def _assert_content_hit_rejected(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / "notes.md").write_text("created in work1\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 1


def _assert_assembly_blocked(tmp_path: Path) -> None:
    _, base, work1, work2 = _two_arms(tmp_path)
    (work1 / ".atlas" / "scripts").mkdir(parents=True)
    (work1 / ".atlas" / "scripts" / "x.py").write_text("print(1)\n", encoding="utf-8")
    out, mapping = tmp_path / "pkg", tmp_path / "evidence" / "map.json"
    assert _pack(work1, work2, base, out, mapping) == 0
    assert not any(f.endswith(".atlas/scripts/x.py") for f in _package_files(out)), "装配体被挡"


def _assert_inconsistent_detected() -> None:
    result = ba._classify_reply(_OK_REPLY.replace("总判定：不差于", "总判定：差于"), {"P", "Q"})
    assert result["state"] == "inconsistent"


def test_m319_tripwire_removal_turns_content_guard_red(tmp_path: Path, monkeypatch) -> None:
    """M319：摘掉内容绊线 ⇒「内容含来源目录名被拒」必红。"""
    monkeypatch.setattr(ba, "_scan_package", lambda *args, **kwargs: [])
    with pytest.raises(AssertionError, match="== 1"):
        _assert_content_hit_rejected(tmp_path)


def test_m320_sorted_assignment_turns_variation_guard_red(monkeypatch) -> None:
    """M320：洗牌改成按排序直配 ⇒「跨随机串两种分配都出现」必红。"""
    monkeypatch.setattr(
        ba, "_assign_labels",
        lambda labels, seed: dict(zip(ba.ANON_LABELS, sorted(labels))))
    with pytest.raises(AssertionError, match="两种分配"):
        _assert_two_assignments_appear()


def test_m321_always_ok_turns_conjunction_guard_red(monkeypatch) -> None:
    """M321：合取核对改成恒通过 ⇒「不一致判词」必红。"""
    monkeypatch.setattr(
        ba, "_classify_reply",
        lambda text, labels: {"state": "ok", "direction": ("P", "Q"), "verdict": "不差于",
                              "cells": {}, "noise": "", "errors": [], "reason": ""})
    with pytest.raises(AssertionError, match="inconsistent"):
        _assert_inconsistent_detected()


def test_m322_assembly_allowed_turns_block_guard_red(tmp_path: Path, monkeypatch) -> None:
    """M322：装配体默认剔除改成放行 ⇒「装配体被挡」必红。"""
    monkeypatch.setattr(ba, "_is_assembly_blocked", lambda rel: False)
    with pytest.raises(AssertionError, match="装配体被挡"):
        _assert_assembly_blocked(tmp_path)
