# 决策记录：不采用「减少 AI Review」路线

> 日期：2026-12-03　状态：已拍板（维护者「写入决策记录」）　性质：负向决策
> 影响面：不改代码、不新增门、不改 `Critical` 判据；本文只作历史与依据。

## 1. 触发

外部方法论主张：

1. AI Review 只有「发现不可逆提交影响」不可替代；
2. bug 类问题可交给线上监控 / 灰度 / 回滚；
3. 需求偏差可把 Review 前移到需求面，用多异构模型对抗。

据此评估了三个候选动作：需求面角色卡、实现面按「运行面 × 可逆性」收窄审查关注面、无运行面产物显式排除。经独立对抗评审，方案整体不成立。

## 2. 决策

Atlas **不引入「按作用分流、减少实现审查」的机制**：

- 不新增 `review_focus` 一类可自声明的审查档位；
- 不把「机器门已覆盖」作为收窄审查的前置（该前提在 Atlas 不可机器判定）；
- 不为需求面另立「角色卡」评审形态。

## 3. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | 前提不成立：Atlas 无线上监控 / 灰度机制；`e2e.app_base_url` 只是 E2E 靶场地址，不是运行面，「bug 交运行时兜底」无从落地 | `shared/stack-profile.md`、`RUNBOOK.md` |
| 2 | 反证：W3 实证 4 次真缺陷全部由审查抓到、零次由门抓到；W1「审查分级」已拍板缓议 | `research/2026-11-21-ablation-outcome-campaign-runbook.md` §11 拍板回执、R4 补记 |
| 3 | 降门风险：审查档位由评审者自声明、无签名核验，等同于重开 `--schema-version 1` 式旁路 | `_support/review_policy.py::is_blocking_critical` |
| 4 | 异构不成立：同一冻结输入 + 同一指令追加角色卡，仍属同一模型同一上下文；「优先派不同模型」与契约「不写模型名」冲突 | `skills/atlas-onegate/SKILL.md` §4、`shared/independent-review.md` §5 |
| 5 | 重复造：需求面已有独立复述，实现面已有审查焦点三问 | `proposals/KICKOFF-requirement-protocol.md` §4.1、`shared/independent-review.md` §10.4 |

附带约束：审查报告的 `schema_version` 被 `_support/workflow_finish.py` 与 `_support/bug_backflow.py` 硬性要求为 `4`，任何升版式扩展都会直接断链。

## 4. 已存在的更小解

成本问题已有同向且更小的机制，不再新增：

- **探索预算纪律**：预算约束下同型轮次方差 0.01%，实测省约 48%（`shared/independent-review.md` §10.4 末条）；
- **审查焦点三问**：实现审查只聚焦架构判断，代码规范交给目标项目机器门（同上 §10.4）；
- **需求面独立复述**：先只读复述再读背景，接住需求理解偏差（`proposals/KICKOFF-requirement-protocol.md` §4.1）。

## 5. 重开条件

沿用 W1 既有判据，不另立：

- 层 3 证得「小任务从未漏缺陷」；
- `complexity` 字段落 plan；
- 且重新起案须走全档 RFC + 并行双评审。

## 6. 非目标

本记录不构成本文所述任何文件的操作契约变更；上表所指文件均维持现状。
