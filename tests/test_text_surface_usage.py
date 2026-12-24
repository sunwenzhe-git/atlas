"""文本面取证：装配清单、字节账本、读取事件与会话覆盖（`RFC-20261204-01` P0/P1）。"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PKG_ROOT / "scripts" / "text_surface_usage.py"


def _load():
    spec = importlib.util.spec_from_file_location("text_surface_usage", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _fixture(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    _write(root / "install.py", '''\
def wire(atlas_dest):
    c("共享契约", f"{atlas_dest}/shared/global-rules.md")
    c("门登记表", f"{atlas_dest}/shared/gates.md")
    c("模板", f"{atlas_dest}/templates/facts/domain.md")
    c("非文本", f"{atlas_dest}/NOTICE")
''')
    _write(root / "shared/global-rules.md", "# 规则\n\n```text\nkey: value\n```\n")
    _write(root / "shared/gates.md", "# 门册\n\n散文\n")
    _write(root / "templates/facts/domain.md", "# 模板\n")
    _write(root / "skills/demo/SKILL.md",
           "---\nname: demo\ndescription: 演示技能\n---\n\n# 技能\n")
    _write(root / "AGENTS.md", "# 指针\n")
    _write(root / "NOTICE", "许可\n")
    return root


def test_manifest_covers_text_decls_and_skips_non_text(tmp_path):
    mod = _load()
    root = _fixture(tmp_path)
    rows = mod.build_manifest(root)
    paths = [r["path"] for r in rows]
    assert "shared/global-rules.md" in paths
    assert "shared/gates.md" in paths
    assert "templates/facts/domain.md" in paths
    assert "skills/demo/SKILL.md" in paths
    assert "AGENTS.md" in paths
    assert "NOTICE" not in paths
    assert len(paths) == len(set(paths))


def test_inventory_bytes_match_disk_and_mirror_class(tmp_path):
    mod = _load()
    root = _fixture(tmp_path)
    inv = {r["path"]: r for r in mod.build_inventory(root, mod.build_manifest(root))}
    for rel, row in inv.items():
        assert row["bytes"] == (root / rel).stat().st_size
    assert inv["templates/facts/domain.md"]["class"] == "mirror"
    assert inv["shared/gates.md"]["class"] == "judgment"
    # 2026-12-24：被动 token 估（gstack 抄件 C）——仅 skill 行有值，非 skill 行为 None
    assert inv["skills/demo/SKILL.md"]["passive_token_est"] > 0
    assert inv["shared/gates.md"]["passive_token_est"] is None


def test_enforceable_follows_code_block_ratio(tmp_path):
    mod = _load()
    root = tmp_path / "repo"
    _write(root / "install.py", 'c("代码契约", f"{atlas_dest}/shared/global-rules.md")\n')
    _write(root / "shared/global-rules.md",
           "```text\na\nb\nc\n```\n\n```text\nd\ne\nf\n```\n")
    row = mod.build_inventory(root, mod.build_manifest(root))[0]
    assert row["class"] == "enforceable"


def test_usage_counts_reads_sessions_and_zero(tmp_path):
    mod = _load()
    root = _fixture(tmp_path)
    target = (root / "shared/global-rules.md").resolve()
    transcripts = tmp_path / "transcripts"
    s1 = [
        {"type": "user", "message": {"role": "user", "content": "hi"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": str(target)}}]}},
    ]
    s2 = [{"type": "user", "message": {"role": "user", "content": "again"}}]
    _write(transcripts / "s1.jsonl", "\n".join(json.dumps(x) for x in s1) + "\n")
    _write(transcripts / "s2.jsonl", "\n".join(json.dumps(x) for x in s2) + "\n")

    usage = mod.collect_usage(mod.build_manifest(root), [transcripts],
                              re.compile(r"^(Read|read_file)$"))
    hit = usage["shared/global-rules.md"]
    assert hit["read_count"] == 1
    assert hit["sessions_read"] == 1
    assert hit["first_turn"] == 1
    assert hit["session_coverage"] == 0.5
    assert hit["zero_read"] is False
    assert usage["shared/gates.md"]["zero_read"] is True


def test_arguments_as_json_string_is_parsed(tmp_path):
    mod = _load()
    root = _fixture(tmp_path)
    target = str((root / "shared/gates.md").resolve())
    transcripts = tmp_path / "transcripts"
    line = {"type": "function_call", "name": "read_file",
            "arguments": json.dumps({"path": target})}
    _write(transcripts / "s.jsonl", json.dumps(line) + "\n")

    usage = mod.collect_usage(mod.build_manifest(root), [transcripts],
                              re.compile(r"^read_file$"))
    assert usage["shared/gates.md"]["read_count"] == 1


def test_main_json_is_machine_readable(tmp_path, capsys):
    mod = _load()
    root = _fixture(tmp_path)
    assert mod.main(["--root", str(root), "--inventory", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert any(row["path"] == "shared/gates.md" for row in data)
    # 内容保留率派生列（2026-12-24，hermes 抄件 D2）：只读派生、不设门
    baseline = tmp_path / "baseline"
    _write(baseline / "shared" / "gates.md", "```text\n唯一片段 alpha\n```\n")
    assert mod.main(["--root", str(root), "--inventory", "--json",
                     "--retention-baseline", str(baseline)]) == 0
    rows = json.loads(capsys.readouterr().out)
    gates = next(row for row in rows if row["path"] == "shared/gates.md")
    assert gates["retention"] == 0.0, "基线片段在现文本里不存在 ⇒ 0"
    assert mod.retention_ratio("```\nfoo   bar\n```", "见 `foo bar` 一词") == 1.0


def test_main_missing_root_returns_2(tmp_path):
    mod = _load()
    assert mod.main(["--root", str(tmp_path / "nope"), "--inventory"]) == 2


def test_adopter_reads_manifest_instead_of_install(tmp_path):
    mod = _load()
    root = tmp_path / "adopter"
    _write(root / ".atlas/MANIFEST.json", json.dumps({"files": {
        "shared/gates.md": "x",
        "scripts/a.py": "y",
    }}))
    _write(root / ".atlas/shared/gates.md", "# 门册\n\n散文\n")
    _write(root / ".agents/skills/demo/SKILL.md", "# 技能\n")

    rows = mod.build_manifest(root)
    assert {r["path"] for r in rows} == {
        ".atlas/shared/gates.md", ".agents/skills/demo/SKILL.md"}
    assert all(r["inject"] in {"assembly", "skill"} for r in rows)
