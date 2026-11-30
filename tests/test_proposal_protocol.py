from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KICKOFF = ROOT / "proposals" / "KICKOFF-requirement-protocol.md"
TEMPLATE = ROOT / "proposals" / "TEMPLATE.md"


def section() -> str:
    text = KICKOFF.read_text(encoding="utf-8")
    return text.split("### 4.1 设计提案独立复述", 1)[1].split("**降级路径**", 1)[0]


def test_scope_is_limited_to_atlas_full_tier_design_documents() -> None:
    text = section()
    assert "Atlas 仓内有完整设计文档" in text
    assert "已判为全档" in text
    assert "实际使用并行双评审" in text
    for excluded in ("轻档单评", "降级单评", "逐轮推荐复核", "采纳项目设计决策", "PRD / E2E / 实现代码审查"):
        assert excluded in text


def test_document_only_paraphrase_precedes_background_read() -> None:
    text = section()
    first = text.index("第一阶段只读目标设计文档")
    paraphrase = text.index("先写两段独立复述")
    background = text.index("复述落盘后，才读取其余冻结输入")
    assert first < paraphrase < background


def test_paraphrase_has_fixed_two_part_shape() -> None:
    text = section()
    assert "各 2–5 句" in text
    assert "这份方案提议做什么" in text
    assert "按这份文档，现有系统如何工作" in text
    assert "即使无 finding，也保留复述" in text


def test_scope_mode_is_proposal_only() -> None:
    text = section()
    assert "scope_mode = proposal" in text
    assert "实施就绪度：不在本次范围" in text
    assert "implementation / both" not in text


def test_paraphrase_is_soft_and_does_not_change_machine_gates() -> None:
    text = section()
    assert "软产物" in text
    assert "缺复述" in text and "流程优化建议" in text
    assert "不改 `review.json` schema、校验器、门册或退出码" in text
    assert "复述本身不自动定级" in text


def test_evidence_boundary_requires_new_round_after_supplement() -> None:
    text = section()
    assert "`rN` 的反驳只能引用 `rN` 冻结输入清单" in text
    assert "进入 `rN+1`" in text
    assert "原轮复述与 findings 原样保留" in text


def test_report_skeleton_has_single_source_and_template_pointer() -> None:
    text = section()
    template = TEMPLATE.read_text(encoding="utf-8")
    assert "## 独立复述" in text
    assert "### 这份方案提议做什么" in text
    assert "### 按这份文档，现有系统如何工作" in text
    assert "KICKOFF-requirement-protocol.md` §4.1" in template
    assert "### 这份方案提议做什么" not in template
