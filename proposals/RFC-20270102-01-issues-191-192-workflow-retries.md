# RFC-20270102-01 · 旧稿写回与单卡重跑（#191、#192）

> r2，双评通过，评审基线 `1be2ce2e16f8be11062bc4d37304b0de0c1e17cc`。维护者指向当时仅有的两条开放 issue：「这里面的两个问题修一下」。限本地修复；人工复核与发布独立。

## 1. 现象与取证

- [#191](https://github.com/sunwenzhe-git/atlas/issues/191) 续 #187。`7102ce40` / D250 已挡已声明域的坏稿，但 `_support/workflow_finish.py:1813-1821` 跳过缺域键，`:1459-1480` 将 `change_package_incomplete` 归人工。临时 Git 仓用 `make_requirement_root(metadata={})`、plan、dispatch、PASS 报告实跑：finish 0，归档、manual/skipped、cause 空。`scripts/atlas_workflow.py:1740-1754` 仅 blocked 指复审；`_support/workflow_finish.py:443-445` 内容变动反指 verify。`writeback_stage_pending` 实际同时有 status=error，现已按环境错误处理。
- [#192](https://github.com/sunwenzhe-git/atlas/issues/192) 续 #189。上轮 RFC-20270101-01:47-49 明载非 split 删行复生；`rings/facts/reference.md:539` 允许共担。三条缩到一条后重跑，实测领取/矩阵行数 3/1，报缺 R-02、R-03。`_support/workflow_plan.py:2934-2943` 以默认值反复驱动拆分刷新，`:2738` 矩阵却只建一次。

## 2. 决策与取舍

1. 保留上轮明确拍板的旧稿 plan WARN（`duty-review/QUEUE.md:123`）；**只在活跃末卡 required 归档前**去掉域键条件，复用 `precheck_writeback`，形态错误同现有 `fact_writeback_conflict` exit 1，指补字段及 delta 后 verify/finish；不动卡状态、目录及写回台账，force 不绕。缺键升阻断附 `research/decisions/2027-01-02-finish-writeback.md`。不改 dry-run 或纯只读预览的语义。
2. `delivery_summary` 统一实际写回结果：形态错误复用 `WRITEBACK_PRECHECK_BLOCKING` → 冲突 1；`state_not_ready` / `archived_requirement` → 前置不符 2，归档落点仍零写；`writeback_stage_pending` → 环境 2。已推进/已关闭仍 closed，等其他卡/子需求/增量仍 pending；合法非 Git 零事实 `not_git`、显式全局人工义务、条件写回仍 manual，明确给出下一步（`shared/closeout.md:60`，M417）。required 下其他未知跳过保守阻断，域文件缺失/无 delta 不当作人工成功。保留归档事实，未完成的 blocked 透出 cause、paused_reason 和重试路径。`atlas_continue` 同用映射，不动 WAL 事务。
3. 归档重试：复用 `_archive_writeback_hint`（含有效轮次、升级上限、先暂存再复审、仅环境修复直接 finish）。verify 对合法 completed 同 ID 无链接归档，blocked 保留；manual/pending/缺交付记录且实际节点为未收口初始需求或需求变更，给同一指引，核对当前节点而非谱系 base。已关闭/条件卡/无根/不安全路径保留普通分流。finish 针对已归档卡陈旧审查（scope_stale、review_worktree_stale）改用同源复审指引，保留原因、文件与退出码，不再指向不可用的 verify；自动回推成功须复审的归档分支同改。活跃卡仍用 verify。保持审查范围、升级和归档状态机，不移动旧卡，不放行旧锚。
4. `write_task_card` 仅在 task 与合并 meta 均无 split_entries 且领取文件不存在时采用默认全领。已有表走 entries=None 原样保留；缺矩阵按现有领取行补建，已有矩阵原样保留；显式 split（含空列表）仍刷新。计划提示同步说明两表一起改。无历史标记不推断后来新增条目的归属，漏领仍由 verify 提示。

最强反方：所有旧稿提前在 plan 拦能更早暴露缺口，但会阻断已有先建卡再补稿的工作；末卡拦能保留这个入口。仅改归档提示仍会让脚本误判成功。若合规的等待、全局人工或条件卡被误拦，或指令无法把修订纳入实审，本案不通过。非 split 自动追加无法区分新条目与主动删行，故只首建；若首次预填消失、split 不刷新或重跑动了人工表，亦不通过。

## 3. 改动面与同类入口

|入口/输入|应同或应异、处理|验证|
|---|---|---|
|plan / finish_task / run_closeout_gate|缺键仅建卡允许；末卡用门本体，正式门兜底|旧稿与已声明空键对照；修后真实收口|
|cmd_finish JSON/文本、atlas_continue、progress|同一交付结论；progress 只读 delivery，历史记录不迁移；续跑沿用自身审查前置|状态表、退出码、读盘对照|
|verify / finish / atlas_review|前两者指同一暂存复审；review 已读归档变更锚，不改授权|M477 扩人工/缺记录、真实第二轮派工与 finish；M450 反例|
|根仓 plan / solution_task 成员卡 / 孤儿扫描 / verify|同写卡入口；清理核对整表、verify 仍按实际领取行判断，不修补已有手工错表|三缩一、删矩阵重建、split/零领取/孤儿回归|

同步 `shared/gates.md`、`rings/facts/reference.md`、上手指引、CHANGELOG、测试和派生锚。无新 CLI 参数、持久化字段、数据迁移或依赖。回退本批代码及同批文档即可，既有文件无需逆向转换。

## 4. 验收

按 §2 分行为先红后绿；留存失败与通过输出。四段变异证明、测试联动、macOS 全量、门自检、装配自检及空目录探针；独立复验。共享契约须负责人亲测复核和确认可逆性，独立审查不能代签。

### 4.5 留出验证

(a) 直接来源是两份实报；(b) 命中 `duty-review/bugs.md:52-54` 工作流 / 审查 / 回推 / 写回中同判据多入口、分步失败 → `scripts/atlas_workflow.py`、`_support/workflow_{finish,plan}.py`。按单案修复（无独立留出集），不宣称闭族。独立复验另取缺交付文件、缺矩阵两个变体及已收口增量指引和 split 反例。隔离工作区评审前原始输出：

```text
$ git diff --name-only
$ python3 scripts/closeout_derive.py --diff-base HEAD
本清单不含语义触发行，正文自查
本轮改动 0 个文件（atlas 自有对账面 0 个；业务面 0 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 1）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

## 5. 兼容边界

不强制重建旧卡，不改 plan 缺键兼容、不把真实等待当作执行失败。先前靠缺键完成末卡归档的调用须补齐确认稿再执行，旧归档卡直接依提示复审和重试。

## 6. 评审处置

r2 处置表（详见同号 REVIEW-a/b）：

|发现|处置与验证|
|---|---|
|A-P1-1、B-P1-2、B-P2-2|形态 `fact_writeback_conflict` 1，状态 `state_transition` 2，环境 `environment` 2，`shared/closeout.md:60` 合法人工与等待不误伤。断言 delivery.cause / paused_reason / rc。|
|A-P1-2|存量卡 verify、finish 和 delivery 同批实测，保留诊断及复审上限。|
|B-P1-1|`extensions/pi.ts:72-76,1723-1769` 已将归档排在写回之前，已知失败 COMMIT 如实记账后 break；`scripts/atlas_continue.py:639-672` 返回 known_failure 与非零码。补写回冲突不报成功的负断言，不伪造 ABORT、不改编排顺序。|
|B-P1-3|写回错误提示补齐域、快照和 delta；确无事实变化时明确空域、快照无、delta 节单行「无」。同步门册 D250。|
|A-P2-1、A-P2-2、B-P2-3|契约第 3/5 条区分首建和拆分刷新。提示部分领取同步改矩阵，新增条目由人工核对。|
|B-P2-1|§4.5 按单案，评审确认无独立留出集。非法轮次已有 M477，缺矩阵等只是同夹具变体。观察室登记其他入口的复发信号。|


## 7. 实现与实证

同步并行已提交的修复至 `ed198019`（快进，无本批代码冲突）。在隔离分支验证。工作流归档失败记账落在卡的实际目录，`status --all` 同目录读；路径异常只告警，避免生成活跃同名目录。未关闭需求先辨认等待和非 Git 环境，已关闭卡走增量指引。非拆分表仍做只读格式诊断，不写链接；口径同步 `shared/single-source.md`。成功样本补合法的零域声明，嵌套变更同时验证子节点已收口和根状态不变。

| 回归 | 修复前 → 修复后 | 四段对拍 |
|---|---|---|
| M485 | 缺字段 `completed`/0 → 未归档/1，原卡可补齐 | 恢复缺域键豁免，断言失败 |
| M486 | `manual`/无 cause、续跑 ok → `blocked`/冲突、续跑 known_failure | 去掉缺字段映射，摘要和续跑断言均失败 |
| M487 | 存量归档互指 → 第二轮复审后真实收口 | 分别退回只认 blocked、finish 指回 verify、活跃区记账，三次均断言失败 |
| M488 | 领取 3、矩阵 1 → 各 1，人工证据不变 | 去掉首建条件，字节断言失败 |

`scripts/mutation_proof.py` 在仓外副本对六个切片分别验证：基线退出 0、锚唯一且注入改变字节、断言失败退出 1、还原摘要相同、复跑退出 0。独立复验见同号 REVIEW-a/b。空目录装配后 8 个包内文件逐字节一致；临时 Git 仓执行装配版命令（模拟独立审查回执）：plan 两次保留单条领取与证据，verify 2→0，旧稿 finish 1，补齐后 verify 2→0，finish 0 / closed / applied。安装行为与原八场景一致，仓外候选复跑 8/8；四场景仅八个源文件及其副本和清单摘要改变，正式快照未覆盖。

### 7.1 触发 (b) 实施面核对

`duty-review/bugs.md:52-54` 工作流同判据多入口及归档写回顺序命中，测试与派生地图不作为独立触发，仍按 §4.5 单案；其他环无新增判据。以下为本地实测输出（未跟踪的四份提案/评审/决议仅派生器计入）：

```text
$ git diff --name-only ed198019
CHANGELOG.md
_support/fact_writeback.py
_support/workflow_finish.py
_support/workflow_plan.py
_support/workflow_progress.py
docs/guide/quick-start.md
docs/map/atlas-map.html
docs/map/cli.md
docs/map/gates.md
duty-review/QUEUE.md
duty-review/bugs.md
rings/facts/reference.md
scripts/atlas_workflow.py
shared/gates.md
shared/single-source.md
tests/fixtures/platform_collected/common.json
tests/platform_skips.json
tests/test_atlas_review.py
tests/test_atlas_workflow.py
tests/test_bug_workflow_integration.py
tests/test_guarded_continuation_p2.py
tests/test_recall_wiring.py
$ python3 scripts/closeout_derive.py --diff-base ed198019
本清单不含语义触发行，正文自查
本轮改动 26 个文件（atlas 自有对账面 15 个；业务面 11 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

共享契约人工复核、可逆性确认及提交未代签。无数据迁移，回退代码与同批文档不需要重建历史任务。
