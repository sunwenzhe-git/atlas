# 2027-01-01 · plan 阶段写回同源预检（RFC-20270101-01 子案 B2）出生证

> 依据 `RFC-20261223-03` (a)：新增门 / WARN→FAIL 升格必附本记录。机器只判材料齐套（`scripts/decision_record_check.py`），不代拍板。

## 1. 触发

`atlas workflow plan` 对已确认的初始需求落点缺写回必填字段只打 WARN（`_support/workflow_plan.py:1274-1279` → `scripts/atlas_workflow.py:430-431`，docstring `:1250`「WARN 不入记账、不改退出码」），而同一组字段在 finish 的写回门 fail-closed（`_support/fact_writeback.py:2180-2208`）。结果：按 WARN 补了字段但 delta 节形态不对的确认稿能通过 plan / dispatch / verify，在最后一步 finish 必败。issue #186 的实测：`writeback_gate.status = skipped, skipped_reason = delta_parse_failed`，此前各步 rc 0。

## 2. 决策

实际建卡时对「存在 `affected_domains` 键（含空值）∧ 状态 ∈ {已确认, 已拆} ∧ 类型 ∉ {缺陷, 跨仓子需求}」的落点调用写回门本体的只读预演 `run_closeout_gate(..., dry_report=True)`，`skipped_reason ∈ {change_package_incomplete, delta_parse_failed}` 时 exit 2 不生成任务卡。**不新增判据**——判据单源仍是写回门；旧稿缺域键只 WARN；末卡归档前复用同一形态预检。其他 skip 不由预检阻断。

## 3. 机器可读块

```yaml
decision: 立项
consumer: 更少摩擦返工——在改代码之前拦住 finish 必败的确认稿形态，省掉一轮实现 / 暂存 / 审查
evidence_problem: plan WARN 与 finish fail-closed 对同一组字段口径不一，必败问题走完全程才暴露（issue #186）
evidence_benefit: plan 是用户最后一个「还没投入实现成本」的时点；同源预检让失败发生在该时点
sample_n: 1              # issue #186 一例（记录用，不作门槛）
cost_share_pct: 0
budget_cap: plan 多一次只读预演——每域跑差分校验器两次（临时目录物化 index，无仓内副作用，`_support/fact_writeback.py:1907-1946`）；上限 = 单次 run_closeout_gate(dry_report=True) 耗时
falsification: 新版落刀后 30 天内出现「plan rc 2 且用户按 findings 修后仍需改确认稿形态才能 finish」≥1 例 ⇒ 判据未同源，本门错
deadline: 2027-01-31     # 复评期限
stop_loss: 任一既有合法工作流（先建卡后补确认稿）被本门阻断且该工作流在旧版下 finish 可过 ⇒ 立即摘除 exit 2、回到 WARN
insurance_exemption: 否
rollback: 摘除 scripts/atlas_workflow.py plan 入口的 rc 2 分支，findings 仍打 WARN；单提交 revert
min_generations: 2
reopen_condition: N/A（立项）
owner: @sunwenzhe-git
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | plan 只 WARN、finish fail-closed，同一组字段 | `_support/workflow_plan.py:1250,1274-1279`；`_support/fact_writeback.py:2180-2208` |
| 2 | 持锁预演不写入 | `_support/fact_writeback.py::_run_closeout_gate_locked` 的快照重锚、状态推进、暂存与 attempt 记账由 `not dry_report` 保护；M471 对拍文件和索引，并验证真实写回 |
| 3 | 触发条件口径 | `:1272` 缺陷豁免；`_support/workflow_finish.py:1521-1531` 类型 → `required` |
| 4 | 缺陷现场 | issue #186 证据段 |

## 5. 非目标

不改正式写回的域应用判据与归档后写盘时机；不改 `requirement_change_package_findings` 的 WARN 文案与门控；不对缺陷 / 跨仓子需求 / 候选态加预检；不拦 `already_closed` / `increments_pending` 等非确认稿形态的 skip。
