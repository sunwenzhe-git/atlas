# REVIEW-20261223-06-b · atlas-issue-fix skill 草案（B 路）

- **评审对象**：`proposals/RFC-20261223-06-atlas-issue-fix-skill.md` r1/r2
- **评审日期**：2026-12-23
- **视角**：B 路 = 最小性 / 可落地 / 契约一致
- **结论**：r1 **修后通过**（2 Critical + 3 Major + 7 Minor）→ r2 **通过**（无阻塞项）

## r1 findings

### Critical

| 编号 | 问题 | r2 处置 |
|---|---|---|
| C1 | 改动面漏 `docs/map/index.md:114` 的 `〔数:skills=9〕`（`test_map_anchors.py` 机器门必红） | §2.2 补该行 9→10，并补 `atlas-map.html:600` 手工计数 8→10 |
| C2 | §1.2「产品缺陷=快车道」与 §1.3「慢车道含 `_support/`/`validators/`」自相矛盾，#118 同族缺陷会按类型被误路由到直改 | §1 改为「改动面车道优先于问题类型」+ §1.4 硬规则：凡触慢车道，无论类型一律 §2；§3 只做不触慢车道面的小修 |

### Major

| 编号 | 问题 | r2 处置 |
|---|---|---|
| M1 | 慢车道缺「维护者拍板」步骤（与 QUEUE 已拍待落刀 / §7 用户确认门脱节） | §2.4 新增维护者拍板；原话经 `atlas_ledger.py append` 入 QUEUE；双评+拍板前禁落实现 |
| M2 | §4 复述 `AGENTS.md` 三层联动与命令，制造无门覆盖漂移面 | §4 改单源指针；只保留命令入口 |
| M3 | 快车道提案缺 `atlas eval host` 对照或明确不做理由 | §3.7 明确不做+理由（纯新增 skill、无 treatment 臂） |

### Minor（已处置）

探针前置命令补全；CHANGELOG 口径按 closeout 原文收窄；`G1` 行话改白话；问题类型/车道标签写准（主改 `skills/`，伴随白名单/地图计数不改判据）；description 负边界前置 + `Use when` 正负触发；`gh issue view` 带 comments；验收引用改可指认条款；golden 仅 `fresh.json`/`update.json`/`dry-run-fresh.json` 变（后者仅行为面）；白名单存量幽灵项 `release`/`bug` 与 `docs/ecosystem/skills.md` 等存量漂移明确不做。

## r2 复核

技术面 2 Critical + 3 Major + 7 Minor 全部闭合，无新引入阻塞项。附加实测：`scan_added('.')` 后置登记门 0 命中；`docs/ecosystem/skills.md`/`guide/quick-start.md` 路径实存；closeout 派生表述与触发表一致。

收口提示：RFC 引用的 A/B REVIEW 留痕文件须在提交前真实落盘（已在落刀批补齐）；临时 worktree `--record` 默认写回 worktree 自身，需复制回主树或用 `--golden-dir`。
