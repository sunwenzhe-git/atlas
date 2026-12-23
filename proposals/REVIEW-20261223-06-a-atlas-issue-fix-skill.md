# REVIEW-20261223-06-a · atlas-issue-fix skill 草案（A 路）

- **评审对象**：`proposals/RFC-20261223-06-atlas-issue-fix-skill.md` r1/r2
- **评审日期**：2026-12-23
- **视角**：A 路 = 流程正确性 / 完整性 / 边界
- **结论**：r1 **修后通过**（0 Critical + 6 Major）→ r2 **通过**（6 Major 中 5 项闭合、B 路 Critical 闭合；2 条一行级机械项已在落刀批修复：golden 预期集补 `dry-run-fresh.json`、补齐本 REVIEW 与 B 路留痕）

## r1 findings（Major）

| 编号 | 问题 | r2 处置 |
|---|---|---|
| M1 | 改动面漏 `docs/map/index.md` 的 `〔数:skills=9〕` 计数锚（新增 skill 后 `test_map_anchors.py` 必红） | §2.2 补 `docs/map/index.md:114` 9→10 与 `atlas-map.html:600` 8→10 |
| M2 | skill §5.1 固定步骤串「1→2→5→7」与 `closeout_derive` 实况不符（`shared/` 契约改动会派生步骤 3 人工审批；A 档语义行 4 不派生） | §5.1 改为「以派生输出为准」；写明步骤 3 人工审批不代签、步骤 4 由 §3 承载 |
| M3 | 缺 `closeout.md` §0 病案注入与 `bugs.md` 生命周期（新案按环登记、确认修复后出库） | §1.5 补病案注入 + 写通道；§3.5 补按环登记/出库/存量出库分支 |
| M4 | §4 复述 `AGENTS.md` 三层联动+`ATLAS_TEST_ENV` 操作配方，违反自身「不复制条文」原则 | §4 压成单源指针；只留命令入口 |
| M5 | installer golden 重录时序配方欠规定（在飞 WIP 会烤入；HEAD worktree 没新 skill） | §4/§2.2 改为「先落本批提交 → 该提交临时 worktree `--record` → golden 第二批提交」 |
| M6 | 核心机制残余风险未声明：skill 生效依赖 description 匹配，源仓 `AGENTS.md` 无路由行 | §4 登记残余风险 + 升格触发；description 补负边界前置与 `Use when` 触发词 |

## r1 Minor（已逐条处置）

探针补 `rm -rf /tmp/probe && mkdir -p` 前置；CHANGELOG 口径收窄（docs/test/chore 豁免、guard shadow）；`G1` 行话改白话；`gh issue view` 带 `comments`；验收引用改可指认条款；基线注记补 RFC-20261223-05 在飞；`docs/ecosystem/skills.md` / `guide/quick-start.md` 存量漂移明确不做；`atlas eval host` 明确不做（纯新增 skill、无 treatment 臂）。

## r2 复核

- 6 Major 中 5 项完全闭合；B 路 Critical（问题类型 vs 改动面车道矛盾）改为「改动面优先」硬规则后闭合。
- 2 条机械阻塞：`dry-run-fresh.json` 会因多一个 skill 的 `say` 行而变（预期集须含它，其余场景不变）；`REVIEW-20261223-06-{a,b}` 留痕文件须真实落盘。两者在落刀批修正后通过。
- 后置登记门模拟复跑 r2 全文：0 命中。
