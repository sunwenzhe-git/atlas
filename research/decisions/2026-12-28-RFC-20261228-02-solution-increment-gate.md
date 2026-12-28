# 决策记录：RFC-20261228-02 solution 层父需求增量与 `solution check` 谱系校验

## 1. 触发

GitHub issue `sunwenzhe-git/atlas#151`（`tool-semantic`）：solution 根要求父需求类型为 `初始需求` 且 `_solution_root_reject` 拒绝 `plan`/`run`，但无父需求增量创建/回推/收口命令，`_support/bug_record.py:483-490` 与 `templates/bug/record.schema.json:209` 强制 `applied` 必须有 `implementation_files`（方案层通常只有文档/事实/清单 diff），且 `solution check` 未校验父需求下 `changes/` 与 `bugs/`，导致只能手工拼节点与台账。

## 2. 决策

立项（待双评复核与维护者拍板）：保持父 base 类型为 `初始需求` 且 solution 根仍拒绝 `plan`/`run`；新增 `atlas solution requirement change|bug|close`（薄封装复用 `bootstrap_defect` 与 `RFC-20261228-01::verify_change_merged_into_base`）；`record.json` 增 `source.mode="solution"`（由单源 `is_solution_root` 与 `write_record(..., root=root)` 防伪造，允许以非空且哈希核验过的 `documents` 替代 `implementation_files`，`atlas.solution.yaml` 仅 `confirmed` 防写坏 YAML）；`solution check` 复用 `validate_increment_lineage.validate_base` 与 `validate_record` 校验 `requirements[]` 登记父需求的 `changes/` 与 `bugs/`（新增 FAIL 码 `parent_increment_invalid` / `parent_increment_record_invalid` 同步阻断 `lock --update`，以及 WARN 码 `parent_increment_open`）。不放宽单仓 `staged`/`range` 的 `implementation_files` 必填要求。

## 3. 机器可读块

```yaml
decision: 立项
consumer: 多仓方案维护者与宿主 agent（获得父需求增量创建、文档面回推、收口与机械校验闭环，消除手工拼节点与台账）
evidence_problem: solution 根无父需求增量 CLI 与收口入口、record.json 拒绝纯文档 diff 进入 applied、solution check 漏检父需求 changes/ 与 bugs/
evidence_benefit: 复用既有 bootstrap_defect、validate_base、verify_change_merged_into_base 与 record.json 补齐闭环，同时守住单仓代码证据门与 solution 根无 .atlas/tasks 边界
sample_n: 1
budget_cap: 无增量目录的 solution 仓零额外开销；有增量目录时按节点校验（<5ms/节点）
falsification: 若单仓可伪造 mode=solution 绕过 implementation_files、或 atlas.solution.yaml 被追加 Markdown 破坏、或 solution 根不再拒绝 plan/run、或纯文档父变更无法 applied/close、或坏增量节点未被 solution check/lock --update 拦截，则判本方案失败
deadline: 2027-03-31
stop_loss: 若新增 schema mode 与既有外部消费者不兼容，立即回退到独立报告或升 schema_version
insurance_exemption: 否
rollback: 按提交 revert templates/bug/record.schema.json、_support/bug_record.py、_support/bug_backflow.py、validators/validate_increment_lineage.py、_support/solution.py、scripts/atlas_solution.py、scripts/atlas_bug.py 与对应契约/测试
min_generations: 1
reopen_condition: N/A
owner: @sunwenzhe
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | 父需求类型强制 `初始需求` 且不检增量 | `_support/solution.py:3766-3794` |
| 2 | solution 根拒绝 `plan`/`run` | `scripts/atlas_workflow.py:322-329` |
| 3 | `applied` 强制 `implementation_files` | `_support/bug_record.py:483-490`、`templates/bug/record.schema.json:209` |
| 4 | issue #151 上报现场 | `https://github.com/sunwenzhe-git/atlas/issues/151` |

## 5. 非目标

- 不解除 solution 根对 `atlas workflow plan`/`run` 的拒绝（父仓仍不建 `.atlas/tasks`）。
- 不削弱非 solution 单仓 `source.mode in ("staged", "range")` 的 `implementation_files` 非空要求。
- 不在 v1 `record.json` 中新增顶层必填字段（成员变更关联落报告正文「关联成员变更」小节）。
