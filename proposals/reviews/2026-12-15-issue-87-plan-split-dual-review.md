# Issue #87 双路独立评审留痕（plan 拆卡口径）

- **对象**：`atlas workflow plan` 拆卡语义修正（issue #87）。决策行 = `DESIGN.md` D225。
- **时点**：2026-12-15。评审形态 = 两位 `tech-proposal-reviewer` 子 agent 并行只读评审（互不可见），
  评审对象为实施计划（非代码 diff）。
- **输入**：#87 原文（落点模式把模板排版当任务标记 ⇒ 单需求拆 9 卡；规避误拆后 B3 回写门
  `change_package_incomplete`）；用户拍板方向（语义拆分交给 agent；`--tasks` 只认勾选框；裸 slug 按 D211 解析）；
  v1 实施计划（`--tasks` 全量标记 + delta 节跳过 + prune 不变 + 单卡 `依赖：` 降 WARN）。

## 总判定

两路均判 **打回（修后重提）**：方向成立，v1 有三处 Blocker——升级即静默删旧子卡、
`--tasks` 输入契约未闭合（AC/正文来源丢了）、`依赖：` 降 WARN 吞掉拆卡信号。
本版（v2）逐条采纳后重提，用户批准落刀。

## 两路意见与处置

| # | 级别 | 意见（要点） | 处置 |
|---|---|---|---|
| B1 | Blocker | 默认单卡 + `_prune_orphan_cards` 不变 ⇒ 升级后重跑一次 plan 即 `rmtree` 旧 `<unit>-NN`（含领取表与 `work/` 原文），不可逆 | **采纳**：默认只报告不删；`--prune-orphans` 显式删除；`dispatch.md`/`deferred.md`/`attempts.jsonl`/`work/`/坏 `task.json` 一律保留并 WARN |
| B2 | Blocker | `--tasks` 只改标记源会丢 AC 与卡正文来源；4 种输入组合只定义 3 种 | **采纳**：AC = 需求正文 ∪ 清单；卡字段逐项解析；`--tasks` 单独给也写条目表骨架；清单指到 requirement.md ⇒ exit 2 |
| B3 | Blocker | 单卡把 `依赖：` 降 WARN = 吞掉「你忘了拆」唯一信号，且卡头写「前置依赖：无」与正文自相矛盾 | **采纳**：保持 PlanError，仅文案指向 `--tasks`；标记数 >1 降为提示 |
| M1 | Major | 从 `fact_writeback` 导入 `DOMAIN_HEADING_RE` 是假单源（死常量 ≠ 现役解析正则） | **采纳**：整段删除——任务标记只认勾选框，不需要 delta 节扫描，`fact_writeback` 零改动 |
| M2 | Major | D221 必须同批修订；测试盘点数错（15–16 条而非 13 条） | **采纳**：D221 行内标注收窄 + D225；按函数名逐条迁移，不报总数 |
| M3 | Major | 「收窄能力宣称」缺 sweep 与否决词登记；QUEUE 观察行前提失真 | **采纳**：`VETO_WORDS` 增两词并 sweep；`duty-review/QUEUE.md` 该行前提句原地更新 |
| M4 | Major | #87 后半（回写门认不出 delta）未闭环；存量稿需恢复 `### 域：` | **采纳**：新增 plan 1 卡 + `parse_domain_deltas` 认域的端到端用例；升级须知写明存量稿恢复口径 |
| M5 | Major | 裸 slug 有候选但不唯一时应 exit 2，不得退成直填 | **采纳**：`resolve_requirement_argument` 返回 `ok/absent/ambiguous`；多命中 exit 2 列候选 |
| M6 | Major | `strip_fences` 与 `parse_domain_deltas` 口径不同，跨契约钉会把不对称写成契约 | **采纳**：删除该钉（不再扫描 delta 节；`fact_writeback` 不碰） |
| M7 | Major | installer golden「必要时重录」是误判，装配集一变即必然重录 | **采纳**：写成必做步骤（提交后 `--record` 并单独提交） |
| M8 | Major | 缺变异钉与 D156 定档/留出结论 | **采纳**：两枚钉（摘 `--tasks` 分支 / 摘 prune 保护）；D225 ⑤ 写「单案修复（无留出集）」 |
| m1–m6 | Minor | 标题归一作用面、`_scan` 返回 body、`bin/atlas.js` 不必改、`zip` 错位、`--tasks` 读取先于落卡、D225 号可用 | **采纳**：`scan_task_items` 返回 `(行号, 标题, 正文)`；标题归一仅用于清单与落点单卡；按索引取值；`--tasks` 读失败 exit 2 在任何写盘之前 |

## 采纳后与 v1 的差异

- 删除「`--tasks` 兼容三种旧标记 + 跳过 delta 节」整链：清单只认 `- [ ]` / `- [x]`，`###`/编号只是正文。
- `_prune_orphan_cards` 从「不变」改为「默认不删 + 显式开关 + 产物守卫」。
- 单卡 `依赖：` 从「降 WARN」改回「PlanError + 指向 `--tasks`」。
- 裸 slug 解析从 `cmd_plan` 局部改为 `resolve_requirement_argument` 单点（plan / fact-snapshot / preview 共用）。
- 文档/账本面补齐：D221 收窄标注、VETO 词、QUEUE 前提、map 行数锚与行为描述、CHANGELOG 升级须知、本留痕。

## 残余

- 两路评审均为 agent 评审，不构成人工审批名额；`rings/prd/reference.md` 属「永远人工路径」，
  人工签字 = 维护者在落刀后复核 diff（closeout 步骤 3 高风险路径）。
- `--tasks` 清单必须由 agent 自写，脚本不代写；落点卡正文仍是指针，不复制需求正文。
