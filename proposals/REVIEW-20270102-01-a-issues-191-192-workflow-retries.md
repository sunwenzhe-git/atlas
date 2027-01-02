# RFC-20270102-01 · A 路正确性、边界与安全

基线 `1be2ce2e16f8be11062bc4d37304b0de0c1e17cc`，独立只读评审 r1：**通过**，无 P0。以下为评审摘要与处置。

- P1-1：`_support/workflow_finish.py:1464-1480` 和 `scripts/atlas_continue.py:664`：blocked 必须接有效 cause，不能只改标签。采纳映射断言；已有 `fact_writeback_conflict`、`state_transition`、`environment` 可用（`_support/workflow_causes.py:38,79,83`），不增加同义原因。
- P1-2：`scripts/atlas_workflow.py:1743-1747` 与 `_support/workflow_finish.py:243-249`：verify、finish 和交付摘要同批验证，覆盖存量 manual、pending、缺记录及陈旧内容。采纳。
- P2-1：`rings/facts/reference.md` 领取与重跑两处区分非 split 首建和显式拆分刷新，保留零领取。采纳。
- P2-2：非 split 新增条目不自动追加，verify 仍对账。接受此取舍。

r2 复评：**通过**。基线至评审 HEAD 无提交差异，已核对 §6 的处置及三个现存原因，M477 原有测试 1 passed。门本体识别缺键，预检位于写状态之前，force 无旁路；续跑已用同一摘要，不需新存储或迁移。

## 实现独立复验（#191）

实现基线 `ed198019`，独立评审在临时 Git 仓重放。首轮发现地图行数漂移、已关闭与非 Git 仍提示复审、等待时指引不完整、异常链接记账回活跃区、进度探针注释不准。修订后原探针复跑，结论：**通过**。

| 输入 / 失败点 | 预期与实测 | 证据 |
|---|---|---|
| 旧确认稿缺域与快照，末卡 finish，含 force | plan 0 + WARN；末卡 1，卡原字节保留，未写入写回台账；补齐后 0、closed | M485、独立探针 A |
| 已归档 manual、blocked、pending 或无交付记录，修稿后暂存 | verify 2、finish 1 均指第 2 轮暂存复审；复审后 finish 0，已收口 | M477/M487、探针 B/G |
| 已审工作树改稿未暂存 | review_worktree_stale，指暂存复审；归档卡内记一次失败，不建同名活跃目录 | 探针 C |
| 两卡或合法人工、已关闭 | 首卡 0 pending，末卡缺字段 1；非 Git 人工核对、已关闭提示增量，未指向不适用的复审命令 | M417/M450、探针 E/F/H |
| 归档 attempts 是链接 | 跳过并 WARN；不写目标、不造同名目录 | M487、探针 D |
| 续跑动作缺字段 | 非零、known_failure，真实动作日志保留，不报告成功 | test_writeback_incomplete_returns_known_failure |

地图、平台、门册联检 44 passed；复审仍需真实审查者，自动化测试仅模拟审查回执。
