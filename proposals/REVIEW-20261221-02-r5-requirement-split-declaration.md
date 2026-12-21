# REVIEW-20261221-02-r5 · RFC-20261221-02 独立复核（r5）

> 轮次：**r5** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r5，230 行）+ r1 双评 + `-r2-`..`-r4-` + 仓内参考文件 + 用户六条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动）

---

## 0. 结论摘要

r5 把 R4-M1/M2/M3 三条 Major 落到可执行文本，9 条 Minor 中 6 条实质修复、3 条部分修复；取证锚值逐条实测无虚报。但新引入/未闭合三处 Major：① base 卡处置路径 `finish --unit <ID> --force` 在变更/缺陷节点不可执行（`--force` 不绕 backflow 与审查锚），人工归档路径未列副作用；②「已归档组卡跳过」×「组序位置派生卡号」会让某组静默无卡；③ 工作树保留的撤回记录（CHANGELOG [Unreleased] / QUEUE 归档区 / 指针段一句前馈）与本 RFC 机制正面冲突，RFC 只声明不重新回写而未做对账。**结论：需修订**（必须修 R5-M1/M2/M3；建议 R5-m1..m9）。

---

## 1. r4 findings 核对

| r4 编号 | 判定 | 说明 |
|---|---|---|
| R4-M1 | 已修（实质），残留 R5-m4 | 形态守卫写法与破坏性写清单；残留 split_entries 缺失/直填 4 列表判据 |
| R4-M2 | 已修（实质），残留 R5-M2/M5/M6 | 已归档跳过 + archived_skipped + 推进路径；与位置派生交互见 R5-M2 |
| R4-M3 | 部分修 → R5-M1 | §12.3④/§12.4① 与 dispatch 优先级已补；base 卡 `finish --force` 对变更/缺陷节点不可执行 |
| R4-m1 | 已修 | 护栏扩到 split_group（含 N==1） |
| R4-m2 | 已修 | §4 落刀轮两卡交错实跑 |
| R4-m3 | 部分修 → R5-m3 | AC 词形/存在性 WARN；根集不一致与失败码未分列 |
| R4-m4 | 已修 | 候选集来源写明 |
| R4-m5 | 已修 | solution_task 第二调用方影响声明 |
| R4-m6 | 已修 | `--fix` 范围与计数行人读 |
| R4-m7 | 部分修 → R5-m1 | sweep 清单落盘但漏 4 文件 |
| R4-m8 | 已修 | validate_task_card 适用面限定 |
| R4-m9 | 已修 | 越界序号改未知组 id |

---

## 2. r5 新增缺陷与风险

### Major

#### R5-M1 · base 卡处置路径 `finish --unit <ID> --force` 在变更/缺陷节点不可执行；人工归档未列副作用

- **现象**：`cmd_finish` 先跑 `_finish_change_backflow`（`scripts/atlas_workflow.py:939-941`，对 `_change_kind` 非空卡无 force 分支 `:897-923`）；`_validate_finish_gates` 对变更/缺陷节点 `bug_check applicable=True` 后走 `check_task_review_passed` 分支不受 `force` 门控（`workflow_finish.py:1094-1118`）；残留 base 卡从未 verify ⇒ `no_review_report` exit 2。`--force` 无效。手工 mv + 改 status 跳过 archive_task 的 symlink/越界/已存在/fsync 保护与 `_reindex_archived_card`（`workflow_finish.py:813-866`），可能造同 ID 双份卡进树。
- **修改建议**：按节点类型分流——初始需求 `finish --unit <ID> --force`（仍过 E2E/新鲜度/写链禁 force 等既有门）；变更/缺陷节点不得 `finish --force`，改为「原地把 task.json.status 置 completed → 跑 `atlas workflow archive --unit <ID>`」（走真 archive_task 保护）；写明必须 `mv` 不得 `cp`（否则 load_tasks 重复 ID PlanError）；列明手工处置跳过 e2e_precondition/freshness/governance/deferred 提取/impact_reconcile 的已知代价。

#### R5-M2 · 「已归档组卡跳过」×「组序位置派生卡号」⇒ 某组静默无卡

- **现象**：轮1 [A,B] → X-01(A)、X-02(B)；X-01 归档。轮2 重排 [B,A] → 本轮 id X-01(B)、X-02(A)；X-01 命中归档 ⇒ 跳过 ⇒ 组 B 永远无卡，组 A 反而新 todo 卡 X-02 与归档 X-01(A) 重复；plan 漏领按 split.md 组不 WARN；verify 漏领仅 WARN。旧行为 exit 2 虽阻塞但响亮。
- **修改建议**：plan 跳过前比对归档卡 `task.json.split_group` 与本轮该位置组 id：相等 ⇒ 跳过；不等/缺 ⇒ `PlanError` exit 2 点名；同时改写 RFC 组序漂移后果模型（位置 id 复用是**就地覆写**，在途卡被改派，状态/派工单/覆盖矩阵留存）。

#### R5-M3 · 工作树保留的撤回记录与本 RFC 机制正面冲突，未对账

- **现象**：
  - `CHANGELOG.md:9,11`（[Unreleased]）：「要的不是一个需求拆多张平级卡…不要机制、不要反馈」；
  - `duty-review/QUEUE.md:106-107`（归档区）：「一个需求只能有一张卡…不要机制、不要反馈」；
  - `patches/project-wiring/agent-pointer.md:15-16`：「拆开并行做（子 agent / 多会话都行）」，`split.md` 入口（`--requirement <落点>`）不可见。
- **修改建议**（纯追加，不回退未提交改动）：① RFC 头部/§2.4 补带日期对账：撤回判定针对 `--tasks` 旁路；`split.md` 为维护者后续改判（2026-12-21 本任务指令），撤回记录按拍板⑤原样保留；② sweep 清单增列 `CHANGELOG.md:9,11`、`QUEUE.md:106-107`、`agent-pointer.md:15-16` 逐条判历史锚/活语境；③ 需留痕走 `atlas_ledger.py append` 不整文件覆盖；④ 指针段可达性缺口写进 §4.5 残留风险。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R5-m1 | sweep 清单漏 `proposals/REVIEW-20261221-01-{a,b,merge,r2}-*`（4 文件 34 处） | RFC:136 | 补进清单或改规则式「proposals/** 除本 RFC 外一律历史锚」 |
| R5-m2 | 组序漂移后果模型与实际不符：位置 id 复用是在途卡被就地覆写（prd/task.json 重写、status/created_at/paths 继承、dispatch/work/attempts/coverage-matrix 原地留存），WARN 只点名不拦停 | RFC:77；`workflow_plan.py:1373-1376,1424-1460` | 改写后果模型，定稿后再 plan/在途不插不重排为硬纪律 |
| R5-m3 | AC 存在性根集不一致（scan_known_acs rglob 无深度限 vs validator 深度≤2）；WARN 不覆盖词形；失败码混写 absent | RFC:70,167；`workflow_plan.py:48-73`；`validate_task_card.py:30,116-131,330-347` | 补根集差异说明；WARN 扩到「不在 known_acs 或不匹配 DOMAIN_AC_TOKEN_RE」；分列 invalid/absent/out_of_scope |
| R5-m4 | 形态守卫欠定：`split_entries` 缺失时行 ID 集判据取什么值未写；只扫数据行/表头是否计入未写；直填模式 4 列表 | RFC:80；`workflow_plan.py:1311-1370` | 缺 split_entries ⇒ 任何数据行算人工（保守）；只扫分隔行后数据行，表头/注释/表外不参与；直填 4 列按数据行保守保护 |
| R5-m5 | 自动派发（dispatch 无 --unit）依赖归档卡停摆：get_next_runnable_task 用 load_tasks（不含归档），completed_ids 缺归档卡 | RFC:79；`workflow_dispatch.py:30-46` | 补说明「带依赖组必须 dispatch --unit」，或更彻底把 completed_ids 含归档 |
| R5-m6 | 测试清单缺 4 项：archived_skipped JSON 断言；归档后 run --unit X --requirement 可执行；归档需求节点 split.md 只读回归；coverage-matrix 数据行保护 prune | RFC:51,79,80,140 | 四项补进测试清单 |
| R5-m7 | 锚值小偏：`validate_task_card.py:32` 实为 `:30`；`shared/single-source.md §1/§45/§76` 应为 `:45`/`:76`（该文件只有 §1/§3/§4） | RFC:17,70 | 改正 |
| R5-m8 | 直填模式仍输出指向 split.md 的排版提示（无节点不适用） | RFC:83,86；`atlas_workflow.py:288-294` | 直填模式提示改「如需拆卡，请改用 --requirement <需求落点> 并在该节点写 split.md」 |
| R5-m9 | N==1 split 撞归档 ⇒ 静默跳过产出 0 卡 exit 0；全部组卡归档后无 --requirement 跑 plan 护栏只看活跃卡 ⇒ 静默新建单卡复活已收口节点 | RFC:78,79；`atlas_workflow.py:298-317` | N==1 撞归档保持 exit 2；全组已归档/本轮产出 0 卡返回非 0 并明确说明；无 --requirement 遇同 unit 已归档组卡也应拦 |

---

## 3. r5 事实断言核验

r5 取证与连带面锚值逐条实测成立；不精确项见 R5-m3/m7 与 R5-M1/M2/M3 对应项。

---

## 4. 与用户六条拍板 / 单源符合性

六条拍板符合；单源方向成立；弱点 = R5-M2 / R5-M3。

---

## 5. 可行性、可逆性、验收

核心机制可复用；不可逆面未登记：split `requirement-items.md` 机器行替换对 in_progress 卡同样执行；R5-M2 某组无卡需人工补。验收缺三组测试：run 串/archived_skipped/归档节点只读；§2.2 次序负判据落 §4 实跑需贴输出。

---

## 6. 最终结论

**需修订（不可直接落刀）**。必须修 R5-M1、R5-M2、R5-M3；建议同批 R5-m1..m9。方向与主体设计成立。
