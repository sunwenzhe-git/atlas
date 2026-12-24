#!/usr/bin/env python3
"""skill 自述卫生钉（`RFC-20261210-02` 小件 3）。

逐个读 `skills/atlas-*/SKILL.md` 开头的自述块，断言 `name` 等于目录名、
`description` 非空。描述解析支持同行写法与折叠写法（`>` / `|` / `>-` 等，
值在下面几行缩进里）。装配侧的名字校验在 `install.py` 已有同判据；本钉把坏在
打包前一步发现，并把「描述为空」这个此前无守的形态钉住。

口径如实：harness² 的校验器报错文案称缺描述时 skill 会被宿主静默丢弃；本钉守的
是自述卫生，不依赖该宿主行为在所有平台成立。
"""
from __future__ import annotations

from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIRS = sorted((PKG_ROOT / "skills").glob("atlas-*"))


def parse_frontmatter(text: str) -> dict[str, str]:
    """读开头 `---` 自述块；折叠/字面块（`>` 或 `|` 及带修饰的写法）收集缩进行。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields: dict[str, str] = {}
    current: str | None = None
    block: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            if current is not None:
                fields[current] = "\n".join(block)
            return fields
        if current is not None:
            if line.strip() == "" or line[:1] in (" ", "\t"):
                block.append(line.strip())
                continue
            fields[current] = "\n".join(block)
            current = None
        if ":" not in line or line[:1] in (" ", "\t"):
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if value in (">", "|", ">-", "|-", ">+", "|+"):
            current, block = key, []
        else:
            fields[key] = value.strip("'\"")
    if current is not None:
        fields[current] = "\n".join(block)
    return fields


def _problems(text: str, dirname: str) -> list[str]:
    fields = parse_frontmatter(text)
    bad: list[str] = []
    if fields.get("name") != dirname:
        bad.append(f"name={fields.get('name')!r} 应等于目录名 {dirname!r}")
    if not fields.get("description", "").strip():
        bad.append("description 为空或缺失")
    return bad


def test_each_skill_has_name_matching_dir_and_nonempty_description() -> None:
    assert SKILL_DIRS, "未找到 skills/atlas-*/ —— 判据失效，fail-closed"
    bad: list[str] = []
    for skill_dir in SKILL_DIRS:
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            bad.append(f"{skill_dir.name}: 缺 SKILL.md")
            continue
        for problem in _problems(skill_md.read_text(encoding="utf-8"), skill_dir.name):
            bad.append(f"{skill_dir.name}: {problem}")
    assert not bad, "skill 自述违规：\n  " + "\n  ".join(bad)


_INLINE = "---\nname: demo\ndescription: 一句话描述\n---\n\n# demo\n"
_FOLDED = "---\nname: demo\ndescription: >\n  折叠写法\n  的第二行\n---\n"
_LITERAL = "---\nname: demo\ndescription: |\n  字面写法\n---\n"
_FOLDED_STRIP = "---\nname: demo\ndescription: >-\n  去尾换行\n---\n"
_FOLDED_EMPTY = "---\nname: demo\ndescription: >\nname: demo\n---\n"
_MISSING = "---\nname: demo\n---\n"


@pytest.mark.parametrize("text", [_INLINE, _FOLDED, _LITERAL, _FOLDED_STRIP])
def test_description_forms_are_recognized(text: str) -> None:
    assert _problems(text, "demo") == []


@pytest.mark.parametrize("text,expected", [
    (_FOLDED_EMPTY, "description 为空或缺失"),
    (_MISSING, "description 为空或缺失"),
    (_INLINE.replace("name: demo", "name: other"), "name='other'"),
])
def test_bad_forms_are_rejected(text: str, expected: str) -> None:
    problems = _problems(text, "demo")
    assert any(expected in problem for problem in problems), problems


# ---- skill 契约产物核对（WARN 试点，2026-12-24，gstack 抄件 B）----

def _load_skill_contract_check():
    import importlib.util

    script = PKG_ROOT / "scripts" / "skill_contract_check.py"
    spec = importlib.util.spec_from_file_location("skill_contract_check", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_skill_contract_check_warns_on_missing_artifacts(tmp_path) -> None:
    """产物缺失 ⇒ 列出缺失项，但退出码仍 0（WARN 试点，只提醒不阻断）。"""
    mod = _load_skill_contract_check()
    root = tmp_path / "proj"
    (root / ".atlas" / "spec" / "structure").mkdir(parents=True)
    rows = mod.check(root)
    missing = {r["pattern"] for r in rows if not r["present"]}
    assert missing == {
        ".atlas/spec/structure/_meta.json",
        ".atlas/spec/structure/tour.md",
        "product/facts/facts.md",
    }
    assert mod.main(["--root", str(root)]) == 0, "WARN 试点不得阻断"


def test_skill_contract_check_clean_when_artifacts_exist(tmp_path) -> None:
    """声明产物齐备 ⇒ 全部 present，请求无 WARN。"""
    mod = _load_skill_contract_check()
    root = tmp_path / "proj"
    for rel in (".atlas/spec/structure/_meta.json", ".atlas/spec/structure/tour.md",
                "product/facts/facts.md"):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
    rows = mod.check(root)
    assert rows and all(r["present"] for r in rows)
    assert mod.main(["--root", str(root)]) == 0
