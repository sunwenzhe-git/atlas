# RFC-20261127-03：单仓召回增强与沙箱评测闭环（P1/P2 已落，P3 待条件）

> 提案编号：`RFC-20261127-03`
> 提案作者：Atlas RFC 合并会话
> 关联状态：**P0 已冻结 · P1/P2 已落刀（`e01377c`，2026-11-30）· P3 未落（按设计等条件）**——原状态行「草案（Draft，待独立双评审与维护者拍板）」为落刀前记录，已过期（2026-12-20 更正）。
> - **拍板**：§10 两个拍板点均已于 2026-11-27 拍定（问 1 选 A：总 `miss` 只观察、仅 `miss_known` 可升 FAIL；问 2 选 B：达预注册阈值后进 L，默认不启用）——见 §10 内两处「维护者已拍板」。
> - **落地实况（2026-12-20 实核）**：P1 = `_support/recall.py` 的 `freeze_prediction_snapshot` + `_support/workflow_finish.py:1365` 的 `_run_impact_reconcile` + `scripts/impact_reconcile.py` 的 `reconcile`；P2 = `impact_reconcile.py` 的 `miss_known/miss_cold/miss_stale/miss_invalid` + `cross_domain_leak` 分类与 `recall_report` 消费面。**P3 未落**：`miss_known` 目前只作分类字段，无「升 FAIL」的代码路径——这与 P3 定义一致（P3 = 条件升档，需 `N>30` 且预注册判别力足够，属未触发而非欠账）。
> 合并来源：`RFC-20261127-02-domain-scoped-recall-gap.md`（下称 A）｜`RFC-20261126-03-cross-repo-sandbox-eval-and-patrol-alignment.md`（下称 B）
> 影响范围：核心契约（shared）｜执行层工作流（`_support/`）｜脚本工具（scripts）｜适配器只读面（adapters）｜评测与巡检（atlas eval / duty signals）｜测试防线（tests）｜文档宣称面（docs）
> 关联决策：D202（两级 FRAS）｜D79④（impact 观察窗）｜D156（系统性修复留出验证）｜D207（L0 双快照）｜D216（跨仓宿主沙箱评测）

---

## 0. 一句话结论、范围与非目标

**在不建全仓索引、不引入图数据库、不扩大跨仓召回范围的前提下，把 A 的单仓召回增强建立在 B 已实现的 host 沙箱装配与只读运行态观测之上：先做确定性接线和只读度量，再做 shadow 分类，最后按独立证据决定是否升档；Atlas off / base / candidate 三臂只用于验证召回增强，不替代目标项目自身的测试与验收。**

### 0.1 范围

| 范围内 | 具体边界 |
|---|---|
| 单仓召回 | 单个采纳仓内的域、路径、FRAS 边、冷门文件与漂移代理 |
| 单仓收口 | `impact_report` / `impact_reconcile` 的预测时点、实际 diff、miss/over 分类与豁免 |
| Atlas 自身回归 | 源包 base/candidate 在外部自养宿主中的隔离装配与 Tier A 确定性回归 |
| 效果验证 | 固定当前模型，Atlas off / base / candidate 三臂重放真实归档任务 |
| 观测 | `check-events.jsonl`、`dispatch-manifest.json`、评测 ledger 与只读巡检 |

### 0.2 非目标

| 非目标 | 原因 |
|---|---|
| 跨仓召回、跨成员影响图 | `shared/solution.md` 仍为 Phase 1 federated，跨仓影响面属 Phase 4，须另立 RFC |
| 全仓平铺索引、图数据库、常驻 BFS 索引 | D202 已退役外部 AST 图谱；本方案只在单仓进程内读取现有 FRAS |
| 保证不漏 | FRAS 边由人/Agent 维护，缺边、错边、冷门与退役代码不可完全机器发现 |
| 比较不同模型 | 效果评测固定当前会话模型，只改变 Atlas 装配变量 |
| Atlas 生产 FRAS 语义 | 语义作者仍是人/宿主 Agent；Atlas 只读、只做结构/哈希校验 |
| 把 Tier B 随机重放变成确定性硬门 | B 已明确 Tier B 为 advisory；本稿不翻案 |
| 新增采纳仓运行时 LLM 遥测 | token 从宿主会话 usage 转录，Atlas 不采集模型调用内容 |

### 0.3 硬约束

1. 任何“已注入”不等于“已读”；召回效果只以实际 diff、任务自带测试和独立盲评为真值。
2. 预测时点与收口时点分离：`known/cold/stale` 必须取预测时 FRAS，不能回看收口补行。
3. 旧 v1 产物只读兼容，不追溯判红；缺基准、缺报告、坏样本必须显式 SKIP/WARN。
4. 20–30 个归档任务只做方向筛查，不宣称统计显著收益。
5. 重复机制只保留一个实现：`impact_reconcile` 同时服务 finish、CLI 与 `recall_report`；`atlas_eval` 不重写业务对账。

---

## 1. 现状取证与提案/实装不一致

### 1.1 当前真实调用链

```text
atlas workflow plan
  └─ _infer_domains(AC ID) → task.json{paths?, affected_domains}
atlas workflow dispatch
  └─ --paths > task.paths > None
       ├─ paths 非空：select_specs 只按路径命中，域不参与文件召回
       └─ paths 为空：域指针兜底，仍不注入代码文件清单
impact_report.py（独立 CLI，当前无运行时自动调用方）
  └─ 读取两级 FRAS → 反向 1-hop → aoci_candidates + layers[].files
impact_reconcile.py（独立 CLI/人侧收口步骤）
  └─ predicted = touched ∪ inputs.paths ∪ layers[].files
     actual = git diff --name-only <base>（不含 untracked）
atlas workflow finish
  └─ review / E2E / 结构新鲜度等门 → completed → 归档
     全程不调用 impact_report / impact_reconcile
atlas eval host（B 已实装）
  └─ Atlas 源包 base/candidate → 外部宿主两份 worktree → 安装 → case → ledger/gate
```

### 1.2 事实表

| # | 当前事实 | 证据 | 判定 |
|---|---|---|---|
| F1 | 域由 AC 第二段机械推导；没有域 id 与 `_meta.json.domains` 的校验 | [workflow_plan.py:124-131](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L124-L131)、[workflow_plan.py:602-624](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L602-L624) | A 成立 |
| F2 | `select_specs` 路径分支先返回；显式空 paths 也不回落域 | [workflow_context.py:299-338](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_context.py#L299-L338)、[test_workflow_context.py:173-176](file:///Users/sunwenzhe/Desktop/atlas/tests/test_workflow_context.py#L173-L176) | A 成立 |
| F3 | FRAS 只做反向 1-hop，且不校验候选源文件存在 | [impact_report.py:187-211](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_report.py#L187-L211)、[_graph.py:302-324](file:///Users/sunwenzhe/Desktop/atlas/adapters/_graph.py#L302-L324) | A 成立 |
| F4 | `aoci_candidates` 同时写入 `layers[].files`，因此实际进入 predicted | [impact_report.py:205-211](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_report.py#L205-L211)、[impact_reconcile.py:111-118](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_reconcile.py#L111-L118) | 与旧提案/文档相反 |
| F5 | `impact_report` 当前只有独立 CLI 与测试调用，没有 apply/dispatch/finish 自动调用方 | [impact_report.py:54-68](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_report.py#L54-L68) | A 的链路图需纠正 |
| F6 | 冷门不可见：只判仓内是否有任意 FRAS，不逐文件判有无行；坏行静默 `continue` | [impact_report.py:189-192](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_report.py#L189-L192)、[_graph.py:267-299](file:///Users/sunwenzhe/Desktop/atlas/adapters/_graph.py#L267-L299) | A 成立 |
| F7 | FRAS 行级 sha/漂移检查未实装；`freshness_key` 只服务旧索引 marker | [_graph.py:151-162](file:///Users/sunwenzhe/Desktop/atlas/adapters/_graph.py#L151-L162)、[_graph.py:267-299](file:///Users/sunwenzhe/Desktop/atlas/adapters/_graph.py#L267-L299) | A 成立 |
| F8 | `impact_reconcile` actual 不含 untracked；finish 不自动跑对账 | [impact_reconcile.py:32-33](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_reconcile.py#L32-L33)、[impact_reconcile.py:111](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_reconcile.py#L111)、[workflow_finish.py:1158-1173](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L1158-L1173) | A 成立 |
| F9 | 门册写了“连续 3 单 zero-miss 升 FAIL”，脚本却无跨单状态读取，始终 WARN/rc0 | [gates.md:57](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L57)、[impact_reconcile.py:117-145](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_reconcile.py#L117-L145) | 契约未兑现 |
| F10 | B 的 `host` 已实装：双仓 worktree、默认 skills/wiring、同态拒绝、事件增量、统一清理 | [atlas_eval.py:492-595](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_eval.py#L492-L595)、[atlas.js:599-611](file:///Users/sunwenzhe/Desktop/atlas/bin/atlas.js#L599-L611) | B 成立 |
| F11 | Tier B 只有政策文字，没有 headless Agent 运行器；`--retries` 只复跑 candidate 的 pass→fail | [proposals/README.md:58](file:///Users/sunwenzhe/Desktop/atlas/proposals/README.md#L58)、[atlas_eval.py:247-255](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_eval.py#L247-L255) | B 部分未实装 |
| F12 | `gate_green` 只数 stdout 的 `ok/PASS` 行，不看退出码；`new_red` 已存在但门册仍写“三条” | [atlas_eval.py:204-229](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_eval.py#L204-L229)、[atlas_eval.py:612-667](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_eval.py#L612-L667)、[gates.md:56](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L56) | B 实现存在假绿/文档漂移 |
| F13 | `check_events_delta` 已采集但不参与 gate；`duty_signals` 只读，但事件源 `atlas_check` 会写事件/错误日志 | [atlas_eval.py:354-396](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_eval.py#L354-L396)、[atlas_check.py:1169-1198](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L1169-L1198)、[duty_signals.sh:35-146](file:///Users/sunwenzhe/Desktop/atlas/scripts/duty_signals.sh#L35-L146) | 观测与判定分立 |
| F14 | 分层车道是规范，不是 CI/release 实装：CI 只跑 preflight，release 不跑 host Tier A | [tests.yml:32-47](file:///Users/sunwenzhe/Desktop/atlas/.github/workflows/tests.yml#L32-L47)、[release.py:351-365](file:///Users/sunwenzhe/Desktop/atlas/scripts/release.py#L351-L365) | 规范与执行面不同 |
| F15 | 自养宿主当前只有 5 张 HOME 域归档卡（一张 `affected_domains` 为空），缺 impact/reconcile/base_commit/dispatch-manifest，不足以做 N≥20 或整域留出 | [playground task archive](file:///Users/sunwenzhe/Desktop/atlas-playground/.atlas/tasks/archive/2026-11/HOME-FEEDBACK/task.json#L1-L23) | 样本不足 |

### 1.3 必须纠正的提案/文档口径

| 来源 | 原口径 | 当前实装 | 合并稿处理 |
|---|---|---|---|
| RFC-20261119-01 §2.1 | 1-hop 候选独立，不进 predicted | 同时进 `layers[].files` 与 predicted | 以实装为基线；Phase 1 冻结，Phase 2 用离线变体比较两种口径 |
| A §1.1 链路图 | `apply/实现前` 自动跑 impact | 只有独立 CLI，无运行时调用方 | 不把“已跑”当事实；Phase 1 先补 finish 对账接线，impact 自动生成另评 |
| A/B 相关门册 | impact 连续 3 单升 FAIL 已存在 | 脚本无跨单状态 | 先实现既有 D79④，再谈新分类升档 |
| B 门册 | eval 只判三条 | 已有 `new_red` 第四类 | 同步门册；不新增语义 |
| B Tier B | `--retries` 支持端到端重放 | 只是 candidate 侧防抖 | 明确 Tier B 尚未实装；三臂 campaign 属新增 |
| [code-graph.md:17-21](file:///Users/sunwenzhe/Desktop/atlas/docs/innovations/code-graph.md#L17-L21)、[apply/reference.md:123-131](file:///Users/sunwenzhe/Desktop/atlas/apply/reference.md#L123-L131) | aoci 独立、不入对账 | 实装进入 predicted | 同批修正文档，避免指标口径分裂 |
| [token-engineering.md:247](file:///Users/sunwenzhe/Desktop/atlas/docs/guide/token-engineering.md#L247) | AST 依赖图谱 | D202 已退役 | 同批改为两级 FRAS 语义透镜 |

---

## 2. 统一后的问题模型与漏点分类

### 2.1 四个集合

| 集合 | 定义 | 真相源 |
|---|---|---|
| `P_t` 预测集 | 预测时点认为可能受影响的任务文件 | `impact.json` |
| `E_t` 暴露集 | Agent 实际被注入的规范、FRAS 候选、冷门清单路径 | `dispatch-manifest.json` |
| `A_t` 实际集 | 任务从 base 到收口的真实文件差集，含 untracked，排除明确生成/评审产物 | v2 `impact-reconcile.json.actual_files` |
| `K_t` 账状态 | 预测时每个文件的有账/无账/过期/坏行状态 | 预测时 FRAS 快照 |

`E_t` 只说明“摆到面前”，不说明“读过”；`P_t` 只说明“预测”，不说明“语义正确”。

### 2.2 统一漏点分类

| ID | 漏点 | 表现 | 主要机制 |
|---|---|---|---|
| L0 输入覆盖 | 域或路径声明不全 | 无路径任务只注域指针；路径集漏文件 | R1 |
| L1 图可达性 | R 边缺失或传递链超过一跳 | 1-hop 后仍有依赖方未召回 | R4/R5 |
| L2 账覆盖 | 文件无 FRAS 行 | 冷门模块不可解释 | R2/L1 |
| L3 账新鲜度 | 行过期、死路径、坏格式 | 过期边被信任，坏行静默消失 | R3/L2 |
| L4 编排执行 | 报告/对账未跑、基准错、untracked 漏算 | 收口假绿或 miss/over 失真 | F1/F2 |
| L5 范围/需求 | 越域改动、需求条目漏领 | 改到未声明域或需求无人承接 | F3 |
| L6 度量效度 | 后置预测、弱基准、样本偏差、gate 假绿 | 指标不可复算或方向错误 | E1/E3 |

---

## 3. 两份 RFC 的差异矩阵

| 维度 | A：域召回补齐 | B：跨仓沙箱 eval/巡检 | 合并口径 |
|---|---|---|---|
| 问题定义 | 单仓召回漏点：域/路径、一跳/缺边、冷门、过期 | Atlas 自身变更缺跨宿主回归、轨迹噪声、车道不清 | A 治召回质量，B 治 Atlas 自身回归；互不替代 |
| 适用范围 | 单采纳仓 | Atlas 源包 → 外部宿主的测试装配 | host 不是跨成员召回；Phase 4 边界不动 |
| 机制 | 三源域校准、2-hop、冷门/漂移、finish 对账、分类/waiver、FRAS 生命周期 | 双 worktree 安装、case ledger、Tier A/B、check-events、duty signals | 召回、收口、评测、观测四层分开 |
| 契约/门禁 | 改 impact/closeout/gates/schema | eval 独立 CLI，不进 atlas_check/业务收口 | 一个 reconcile 实现，两个调度层；不合成总门 |
| 成本 | 注入字符、2-hop 误报、FRAS 维护 | worktree 清理、dirty/SKIP 噪声、模型随机性 | 分别计量、分别设护栏 |
| 度量 | recall/hard_miss/cold_share/over/injected_chars/domain_leak | pass2pass/pass2fail/gate_green/check_events | 业务召回指标与源包回归指标不互换 |
| 验证 | 归档回放、D156 留出、变异 | host Tier A、Tier B advisory | 三臂 campaign 复用 host 隔离，新增 off 臂与盲评 |
| 实施顺序 | A+B0 → shadow → 升档 → C 按度量 | host/巡检已实装；Tier B 等未完成 | B 作回归基底，A 增量落地 |
| 独有贡献 | 域/路径交叉、冷门/漂移、预测时点 known | 宿主真实装配、运行态事件、快慢车道 | 全部保留；重复判据合并 |

---

## 4. 实质冲突、选项与推荐

### 4.1 1-hop 候选是否继续进入 predicted

- **选项 A：保持当前实装。** 1-hop 继续进 `layers[].files` 与 predicted。
  代价：沿用文档/提案最初否认的口径，over_rate 可能偏高；好处是零行为变化，可直接建立基线。
- **选项 B：恢复独立 advisory。** 1-hop 只进 `aoci_candidates`，不进 predicted。
  代价：改变现有 miss/over 与门册基线，旧归档不可直接横比；好处是预测集更窄，误报更低。
- **推荐：Phase 1 冻结 A；v2 给 layer 增加 `source` 标记，Phase 2 在离线报告中同时计算 `predicted_current` 与 `predicted_advisory`。没有留出证据前不切生产口径。**

### 4.2 B0 finish 接线与 Tier A eval gate 是否重复

- **判断：不重复。** B0 是采纳仓每个任务的业务收口；Tier A 是 Atlas 源包变更在外部宿主上的回归。
- **合并规则：** `impact_reconcile` 只实现一次；finish 调用同一实现，`atlas_eval` 只把该行为登记为 case，不重写判据。

### 4.3 `recall_report` 与 eval/events 是否重复

- **判断：不重复。**
  `recall_report` = 离线业务指标分析器；`atlas_eval` = 版本回归执行器；`check-events` = 门态/耗时观测面。
- **合并规则：** 通过 `task_id / prediction_digest / run_id` 关联，不共享 PASS/FAIL 判据。

### 4.4 B2/B3/B4 升 FAIL 与 Tier B advisory 是否冲突

- **判断：不冲突。** B2/B3/B4 是目标项目业务收口门；Tier B 是 Atlas PR 的研究输入。
- **合并规则：** Tier B 可提供辅助行为证据，但不能替代 D79④ 观察窗、误报预算和 waiver 验收。

### 4.5 FRAS 生产边界

- **选项 A：维持只读。** Atlas 不写语义，只用 2-hop 与漂移代理。维护低，但冷门/过期无法自愈。
- **选项 B：度量后开放 C1/C2。** 人/Agent 补行，Atlas 只验结构；可选 blob sha。能改善源头质量，但增加语义审查与 waiver 成本。
- **选项 C：强制 sha 或无行不得收口。** 新鲜度最强，但琐碎文件会被迫写废话，误报与维护成本最高。
- **推荐：A 起步；B 作为条件阶段；C 不进入本稿默认范围。**

### 4.6 跨仓边界

B 的 host 是“Atlas 源包装配到一个宿主仓”，不是 solution 成员间的影响图。合并稿不新增父仓跨成员 R 边、不扫描任意采纳仓、不改变 Phase 1 federated。

---

## 5. 合并后的机制设计

### 5.1 召回与派工层

| ID | 机制 | 设计 | 来源 | 阶段 |
|---|---|---|---|---|
| R0 | 每卡实现前预测快照 | plan 只建卡不共享 base；每卡首次 dispatch、且依赖任务完成后冻结 per-task `base_commit/tree`，调用唯一预测实现并保存 `prediction_id/prediction_digest/prediction_head/fras_snapshot/fras_snapshot_digest/business_tree_digest/clean_proof`；FRAS 未就绪也落快照；finish 禁止补造预测 | A B0 前置 + 新增 | 1 |
| R1 | 域/路径三源交叉 | AC 前缀 ∪ 路径经 `_meta.domains[].globs` 最长命中 ∪ FRAS 路径归属；未知 id、源冲突、声明域零命中出 WARN；只补指针/路径清单，不塞规范正文 | A1/A2 | 1 |
| R2 | 无路径与冷门显式化 | 无 paths 明说“代码召回不成立”；逐文件区分 `known/cold/stale/invalid`；坏行不得记成 cold | A2/A4 + 新增 invalid | 1 |
| R3 | 漂移代理 | 只检查本次相关行：死路径 `dead_row`；`git log -1 --format=%H:%ct <prediction_head> -- <path>` 的目标文件最后变更晚于预测时 FRAS 文件则 `possibly_stale`；不写盘、不冒充真 sha | A5 + 时点修正 | 1 |
| R4 | 2-hop advisory | 单仓内存反向邻接的共享 helper 同时供 impact 与 dispatch 消费；输出 `aoci_candidates_2hop` + `via`，上限 20；独立字段，不进生产 `P_t`，只进暴露集 `E_t` | A3 + 接线修正 | 2 |
| R5 | 定向符号扫描 | 对改动文件顶层符号做 reactive grep，上限 20；默认关闭，误报最高 | A6 | 2 可选 |
| R6 | dispatch manifest | 落 `dispatch-manifest.json`：规范/候选/冷门/漂移、字符数、域信号、上限命中、`prediction_id` 与预测时点 | A7 | 1 |

**R0 硬约束：**

- 每卡 `base_commit/tree` 在首次 dispatch、依赖完成后写入并不可变；禁止整条 DAG 共用一个 plan 时 base，避免前序提交污染后续任务 actual；
- eligible = 有 git 基准且有 paths 或 AC 的任务；不符合条件必须记 `prediction_status=not_eligible` 与原因；
- 快照必须保存预测时 FRAS 字节或不可变 tree 引用，digest 只作校验；`prediction_head` 必须入 schema，供 R3 限定历史查询；
- dispatch 前业务树必须干净：`clean_proof` 记录 `head/porcelain_sha/excluded_paths/status/checked_at`，仅排除任务自有 `.atlas/tasks/<ID>` 与已申报本地面；存在其他 staged/unstaged/untracked 改动 ⇒ `SKIP/prediction_blocked_dirty`，不冻结预测、不进入 v2 样本；
- dispatch 只消费实现前快照，finish 缺快照记 `SKIP/prediction_missing`，禁止用收口 diff 反推预测；
- 2-hop helper 只实现一份，dispatch 与 `impact_report` 不得各写一套邻接逻辑。

**R0/R3 可重建快照：**

- `fras_snapshot` 是路径表：每个 FRAS 路径记录 `blob_sha/bytes_ref/last_change_commit/last_change_ts`；字节或不可变 tree 引用必须实际保存，digest 只作校验；
- FRAS 路径与 blob 用 `git ls-tree -r <prediction_head> -- <fras_paths>` 取；每个 FRAS 路径和被测目标路径的最后变更分别用 `git log -1 --format=%H:%ct <prediction_head> -- <path>` 取；
- 目标路径在 `prediction_head` 不存在 ⇒ `dead_row`；任一路径历史不可得 ⇒ `stale_unknown`，不得计入 `known`；
- 禁止用工作区 mtime 或裸 `git log <prediction_head> -1` 代替文件历史。

**R1/R2 兼容约束：**

- 不改变 `MAX_SPECS=3` 的规范预算；
- 不把显式空 `paths` 偷偷改成域兜底；
- 旧有 `dispatch.md` 段落保持顺序，新增段带显式标记；
- 域冲突先 WARN，不新增 FAIL。

### 5.2 收口与反馈层

| ID | 机制 | 设计 | 来源 | 阶段 |
|---|---|---|---|---|
| F1 | finish 自动 reconcile | finish 入口、状态写入/归档前调用唯一 reconcile 实现；base 取每卡 `prediction.base_commit` → 旧 `impact.inputs.diff_base` → 旧 `task.base_commit` → HEAD（仅 legacy weak）；actual 含 untracked；无实现前快照只记 `SKIP/prediction_missing`，不造预测 | B0 + R0 | 1 |
| F2 | reconcile v2 分类 | 输出 `prediction_id/actual_files/predicted_digest/miss_known/miss_cold/miss_stale/miss_invalid/cross_domain_leak/waiver/skip_reason` | B1/B5 + 新增 stale/invalid | 2 |
| F3 | 单一硬漏判据与条件升档 | 总 `miss` 只作聚合观察，不独立升档；唯一硬漏升档判据 = `miss_known`。`cross_domain_leak` 与需求漏领各自预注册窗口；cold/stale/invalid 永远 WARN；从归档 v2 报告只读派生，不新建状态账；waiver 必须理由+审查人 | B2/B3/B4 + 消重 | 3 |
| L1 | FRAS 生命周期（条件） | C1 人/Agent 补行；C2 可选 `sha:<git blob>`；C3 人工 `[RETIRED]`；Atlas 只验结构/哈希 | C | 独立 L 阶段 |

**F1 actual 范围：**

```text
A_t = (git diff --name-only <base> ∪ git ls-files --others --exclude-standard)
      - explicit_generated_or_review_paths
```

- 被排除路径写入 `excluded_files`，不得静默消失；
- 排除规则必须版本化并随报告落 `exclusion_policy_sha256`；未分类文件默认保留在 actual，只有显式规则与审查人可排除；
- legacy base 缺失退 HEAD 时标 `weak_base`，只 WARN，不得把空 diff 当 PASS；
- 实现已提交、半暂存、纯未跟踪三种形态都必须有用例；
- closeout 步骤读取同摘要新报告，不重复跑第二次。

**F3 观察窗：**

- 总 `miss`：沿用 D79④ 作聚合观察与逃逸归因，**不单独升 FAIL**，避免与 `miss_known` 重复计罚；
- `miss_known`：唯一硬漏升档判据，沿用“连续 3 单为零且窗内无同文件重复”的形态，另加误报预算；
- `miss_cold/miss_stale/miss_invalid`：永远 WARN，进入补账/修复队列；
- `cross_domain_leak`：独立窗口，global/shared/无域豁免；
- 需求漏领：独立窗口，卡侧“不承接”或落点侧放弃决定可 waiver；
- 旧 v1 无 `closed_at/task_id/predicted_digest`，不参与升档计算。

### 5.3 评测与观测层

| ID | 机制 | 设计 | 来源 | 阶段 |
|---|---|---|---|---|
| E1 | host Tier A 硬化 | 保留双仓隔离；新增 `gate --strict`：退出码/FAIL/inconclusive 不得默认 PASS；两臂对称重试；补 `new_red` 门册；anti-noop 摘要覆盖实际安装面 | B + 修缺陷 | 1 |
| E2 | 运行态关联 | check-events 增加可选 `run_id/unit/case_id/prediction_digest/skip_reason/rc`；duty_signals 继续只读清洗，不把事件当 actual 真值 | B + 新增关联 | 1 |
| E3 | 三臂 campaign | 新增 `atlas eval campaign` 与源包路由；宿主侧 session adapter 负责中立提示送达、fresh session、工具边界、产物/转录采集与盲化标签；同一当前模型、随机/交错顺序；只复用 D207/runbook 的任务卫生与噪声带，不沿用其 ≤6 跑预算 | B + D207/runbook + 新增 off/adapter | 2 |
| E4 | recall report | 新增 `recall_report.py`：只读归档与 ledger，分生产 `P_t` 与暴露 `E_t` 算 recall/advisory_recall/hard_miss/cold/over/chars/leak，不跑 Agent、不写任务目录 | A + B 数据底座 | 2 |

**E1 前置修正：**

1. 既有 `atlas eval gate` 默认兼容旧 ledger；新增 `--strict`：明确 case/gate 失败 ⇒ FAIL/exit 1；缺报告、损坏、无法稳定判定 ⇒ `inconclusive`/exit 2；两者都不得默认 PASS；
2. `--retries` 对两臂对称，逐臂保存每次 attempt、状态重置证明与原始输出摘要；legacy 模式的 candidate-only 防抖只保留为旧行为，不用于 campaign/发布结论；
3. `pkg_digest` 若用于 anti-noop，必须覆盖 `agents/`、`package.json` 等实际安装面，或显式声明不覆盖；
4. Tier A 仍是确定性 registry；Tier B 没有运行器前不得在文档写成已支持；
5. `bin/atlas.js` 的 `host` 与 `campaign` 都强制走源包脚本，补路由测试，避免命中采纳仓旧脚本。

**strict attempt 聚合：**

- 全部 attempt 通过 ⇒ `pass`；
- 任一 attempt 出现明确测试/门失败，即使后续通过 ⇒ `flaky_fail`/FAIL；只有能出具基础设施证据的 timeout/IO 失败才可豁免并保留 WARN；
- 两臂使用同一聚合规则，逐次记录状态重置与原始输出；缺任一臂证据 ⇒ `inconclusive`/exit 2；
- campaign 的任务结果红与证据不完整分开：前者可 exit 0 并计入效果指标，后者必须 exit 2。

**E3 执行契约：**

- Atlas 不实现宿主 Agent runtime；campaign 通过宿主侧 adapter 创建 fresh session，adapter 未就绪时 E3 记 `NOT_READY`，不得降级成普通 shell case；
- adapter 必须证明中立提示逐字送达、会话独立、产物/转录可回收；盲化标签在评分前不可逆映射；
- 工具面分两个哈希：`host_toolset_sha` 三臂必须一致；`atlas_exposure_sha` 是处理变量，off 为明确空集；
- 每任务每臂落 `campaign-result.json`：`run_id/task_id/prediction_digest/arm/session_id/prompt_sha/host_toolset_sha/atlas_exposure_sha/attempt/status/artifacts/transcript_sha/usage`；
- adapter 在 manifest 中声明命令、版本与能力；Atlas 依次调用 `probe`、`run --task --arm --prompt --out`、`collect`，协议不匹配记 `NOT_READY`；
- campaign 退出码：0 = 三臂执行完且证据完整（任务本身可红）；1 = 预注册候选回归门失败；2 = 证据不完整/基础设施失败；3 = adapter/预算未就绪；
- 原始输出只存受控评测目录，不进入业务仓；零业务上下文规则不变。

**E2 边界：**

- 观测字段不含业务正文、token 内容、模型提示；
- 写事件失败不改变门禁结论的既有语义保留；
- `check_events_delta` 只用于诊断/成本，不参与 `atlas eval gate` 的 PASS/FAIL。

---

## 6. 契约、门册、schema 与兼容性影响

### 6.1 schema/产物

| 产物 | 变更 | 兼容策略 |
|---|---|---|
| `task.json` | 每卡首次 dispatch 写不可变 `base_commit/tree`；可选 `impact_waiver`；重放必须保留未知治理键 | 旧卡不迁移；缺 base 走 legacy weak/SKIP |
| `prediction-snapshot.json` | 新 schema 1：`prediction_id/base_commit/tree/prediction_head/paths/fras_snapshot{path,blob_sha,bytes_ref,last_change_commit,last_change_ts}/fras_snapshot_digest/business_tree_digest/clean_proof/status/created_at` | 实现前只写一次；FRAS 字节/tree 与文件历史可重建；finish 禁止补造 |
| `impact.json` | v2 增加 `prediction_id/prediction_digest/layers[].source/fras_snapshot_digest` | v1 只读；不追溯判红 |
| `impact-reconcile.json` | v2 增加 `schema_version/task_id/closed_at/prediction_id/actual_files/excluded_files/exclusion_policy_sha256/predicted_digest/miss_known/miss_cold/miss_stale/miss_invalid/cross_domain_leak/waiver/skip_reason` | v1 继续输出旧格式；v2 才参与升档 |
| `dispatch-manifest.json` | 新 schema 1，随任务归档 | 旧任务无此文件标 `manifest_missing` |
| `check-events.jsonl` | 增加可选关联字段 | 旧行仍可读；缺字段不红 |
| eval `ledger.json` | 保持 v1 必填语义；strict 模式增加可选 `gate_command_rc/fail_lines/raw_output_sha/attempts[]` 证据字段 | 旧 ledger 可走 legacy gate；strict 缺证据记 inconclusive |
| `campaign-result.json` | 新 schema 1：`run_id/task_id/prediction_digest/arm/session_id/prompt_sha/host_toolset_sha/atlas_exposure_sha/attempt/status/artifacts/transcript_sha/usage` | 只用于效果评测；不进业务收口 |
| `eval-manifest.json` | sidecar 绑定模型配置、任务快照、rubric、Atlas 摘要、预算与盲化映射 | 旧 ledger 缺 sidecar 不得用于三臂效果结论 |
| `cognition.fras` | Phase 1–3 不改文法；L 阶段才允许可选 `sha:` 与 `[RETIRED]` | 旧行继续可读；未知字段不得静默吞掉 |

### 6.2 门册与收口契约

- `shared/gates.md` 的 `impact_reconcile` 行更新为“finish 自动调度 + 人读报告”，仍只有**一行门**；分类字段不拆成多个重复门。
- 既有 D79④ 先在脚本实现为总 `miss` 的聚合观察；唯一硬漏升档判据是 `miss_known`，cold/stale/invalid 保持 WARN，避免子集重复计罚。
- `cross_domain_leak` 与需求漏领各用独立观察窗；需求漏领更新现有 `requirement_root` WARN 行，不新增同义门。
- `atlas_eval` 仍是独立 CLI，不进 `atlas_check`、不挂业务收口。
- `duty_signals` 仍是观测面，不自动计 DR4、不自动改门。
- `shared/closeout.md`：finish 负责跑唯一 reconcile；人侧只消费同摘要报告并处置 waiver，不重复执行。
- `proposals/README.md`：保留 Tier A/B 分层；补充“规范要求不等于 CI 已执行”的说明。
- 文档宣称面同批修正 `code-graph.md`、`apply/reference.md`、`token-engineering.md` 的 aoci/AST 旧口径。

### 6.3 零新 FAIL 兼容承诺

Phase 1–2：

- 既有 WARN/SKIP/N/A 语义不变；
- 新分类只记录，不阻断；
- 旧 v1 报告可读；
- 无实现前快照、无 base、坏 FRAS 均显式降级；
- 既有 `dispatch.md` 消费者不因新增 manifest 失效；
- `atlas eval gate` 旧默认行为不变；严格判定只在 `--strict`/campaign/发布门启用，启用前先 shadow；
- 全量测试与 `atlas_check --fast` 必须绿。

---

## 7. 分阶段实施计划与依赖

| 阶段 | 内容 | 依赖 | 独立退出条件 |
|---|---|---|---|
| **P0 冻结与基线** | 修正文档口径；实现只读 `recall_report` v0；建立三臂 manifest；盘点真实归档样本；预注册指标/阈值/留出；申请独立 campaign 预算 | 无 | 同一输入双跑字节一致；输出 covered/skipped/weak_base；样本清单与缺口如实；预算未批准只做离线回放；未达 N≥20 不得进入效果宣称 |
| **P1 确定性接线与可见性** | R0/R1/R2/R3/R6；F1；E1 `--strict` shadow 与路由；E2 关联字段；实现既有 D79④ 聚合观察但不升 FAIL | P0 基线冻结 | eligible task 在 dispatch 前必产不可变预测快照；finish 必产新报告或显式 SKIP；actual 覆盖 committed/staged/untracked；零新业务 FAIL；全量测试与 fast 自检绿 |
| **P2 shadow 召回与分类** | R4；R5 默认关；F2 v2 分类；E3 三臂 campaign；E4 完整 recall report；Tier B advisory | P1；有效 v2 样本开始积累 | 20–30 单只出方向筛查；盲评完成；生产 `P_t` 与暴露 `E_t` 指标分列；known/cold/stale/invalid 可解释；over/误报/人审/token/时间护栏不破 |
| **P3 条件升档** | F3 单一硬漏判据 + 越域/漏领独立窗口；waiver；同步 gates/closeout/docs | P2；N>30 且预注册判别力足够；维护者决策 1；D156 留出通过 | `miss_known` 观察窗满足；cold/stale/invalid 不升档；误报/绕过/人审预算达标；反面包绿；升档当日配 M 系列变异钉 |
| **L 条件 FRAS 生命周期** | C1 补行、C2 可选 sha、C3 人工退役 | P2 度量；维护者决策 2；另批实施设计 | cold/stale 指标证明源头值得改；语义审查成本可接受；无强制废话门 |

**当前样本现实：** 自养宿主只有 5 张 HOME 域归档卡（其中一张 `affected_domains` 为空）且缺 impact/reconcile，不能直接支撑 P2。P0 必须从真实采纳仓补充归档任务，或按预注册规则生成新任务；不得把 5 张卡包装成 N≥20。

---

## 8. 消融与效果验证方案

### 8.1 三臂定义

| 臂 | Atlas 状态 | 保持不变 | 变化变量 |
|---|---|---|---|
| **off** | 不装配 Atlas skills/pointers/dispatch/impact/门 | 同一任务、同一父 commit、同一宿主 Agent/模型/工具、项目自带测试 | 无 Atlas 注入与治理 |
| **base** | 上一已接受 Atlas tag/装配摘要 | 同上 | 基线 Atlas |
| **candidate** | 本候选 SHA 或 WORKTREE 装配摘要 | 同上 | 候选 Atlas |

- 不比较不同模型；模型配置指纹在 manifest 中记录，但不披露或改变模型身份。
- off 臂必须从预装前快照或确定性净化快照生成：按安装触点所有权清单移除 Atlas `.atlas/` 中的包件、Atlas 注入的 AGENTS 指针块、Atlas 安装的 skills/patches/agents/extractor 测试配置/`.gitignore` 条目/`.pi` 触点；项目自有配置、任务资产与测试必须保留。净化清单、所有权判定与树摘要落 manifest，并跑残留探针；探针失败则 off 样本作废。
- 三臂接收同一份中立任务/AC 提示；base/candidate 只额外获得各自 Atlas 注入。off 臂不要求产出 Atlas 工件；公平尺是任务自带测试、AC 与盲评，不能用 Atlas 门罚 off 臂。
- 每臂独立全新会话，禁止继承另一臂探索；任务从父 commit 重建，后验产物不进上下文。

### 8.2 真实归档留出集

1. **时间切分：** 最早 70% 用于开发/校准，最近 30% 只用于验证。
2. **整域留出：** 至少一个完整域不参与规则、阈值、上限选择。
3. **任务卫生：** worktree 重置到任务前父 commit；每臂 fresh session；臂序随机/交错；同一时间盒；跑前探针。
4. **预注册案例：** 实现前按规则登记“存在生产 hard_miss 且 2-hop 可覆盖”的案例；R4 只以 `advisory_hard_miss`/`advisory_recall` 翻转判定，禁止看结果后挑案例。
5. **样本门槛：** N=20–30 只做方向筛查；N 不足只报趋势，不宣称显著收益。

### 8.3 预注册指标

| 指标 | off | base | candidate | 公式/口径与用途 |
|---|---|---|---|---|
| `task_success` | ✅ | ✅ | ✅ | 任务自带测试 + AC 满足；三臂共同结果指标 |
| `escaped_defect_t` | ✅ | ✅ | ✅ | 独立盲评确认的逃逸缺陷数；三臂共同质量真值 |
| `recall_t` | N/A | ✅ | ✅ | `|P_t ∩ A_t| / |A_t|`；生产预测召回，median/p10 |
| `advisory_recall_t` | N/A | ✅ | ✅ | `|E_t ∩ A_t| / |A_t|`；注入/候选暴露命中 |
| `hard_miss_t` | N/A | ✅ | ✅ | `|miss_known|`；生产预测有新鲜有效账却未召回 |
| `advisory_hard_miss_t` | N/A | ✅ | ✅ | `|(A_t ∩ known_t) \ E_t|`；R4 的主判据，不冒充生产 hard_miss 下降 |
| `cold_share_t` | N/A | ✅ | ✅ | `|A_t ∩ cold| / |A_t|`；决定 L 阶段是否值得 |
| `stale_row_rate` | N/A | ✅ | ✅ | 相关 stale 行 / 相关有账行；漂移代理质量 |
| `invalid_row_rate` | N/A | ✅ | ✅ | 坏行 / 相关 FRAS 行；解析容错缺口 |
| `over_rate_t` | N/A | ✅ | ✅ | `|P_t \ A_t| / |P_t|`；生产预测偏宽 |
| `advisory_over_rate_t` | N/A | ✅ | ✅ | `|E_t \ A_t| / |E_t|`；暴露集偏宽，与生产 over 分列 |
| `domain_leak_t` | N/A | ✅ | ✅ | 实际域不在声明域的文件数 |
| `injected_chars_t` | 0 | ✅ | ✅ | dispatch manifest 注入字符；token 成本代理 |
| `false_positive_rate` | N/A | ✅ | ✅ | 独立复核认定误报的告警 / 可判定告警；waiver 不计入误报 |
| `waiver_rate` | N/A | ✅ | ✅ | 合法 waiver / eligible 任务；与误报分列 |
| `skip_bypass_rate` | N/A | ✅ | ✅ | SKIP/无报告/人工绕过任务 / eligible 任务 |
| `human_review_minutes` | ✅ | ✅ | ✅ | 人工审查/处置实测分钟 |
| `token/time` | ✅ | ✅ | ✅ | 宿主 usage 与墙钟时间；禁 Atlas 侧模型遥测 |
| `measurement_validity` | N/A | ✅ | ✅ | covered / skipped / weak_base / inconsistent |

### 8.4 建议首版预注册护栏

> 下列值是 P0 的**建议起点**，可在 P0 调整一次；调整后冻结，P2 不得事后改。

- 生产 `hard_miss` 相对 base 不升；R4 另看预注册三段链案例的 `advisory_hard_miss` 下降；
- 生产 `over_rate` 与 `advisory_over_rate` 分别报，相对增幅均 ≤20%，且对应召回指标同时改善；
- `false_positive_rate` ≤5%，`waiver_rate` 单独设预算；
- `skip_bypass_rate` ≤10%；
- 人审中位数增量 ≤1 分钟/任务，p90 增量 ≤3 分钟；
- `injected_chars` p90 ≤3000；
- token p90 增幅 ≤10%，墙钟 p90 增幅 ≤10%；
- 有效样本覆盖率 ≥80%，`weak_base` ≤20%；
- 整域留出不得出现回归。

### 8.5 统计口径

- 零分母（告警为 0、P/E/A 为空、usage 缺失）一律记 `N/A`，不得记 0 或 100%；
- 二值配对结果：报 discordant pairs；样本足够时用 McNemar/精确检验；
- 连续指标：paired bootstrap 或 Wilcoxon，报效应量与 CI，不只报 p 值；
- 主 campaign 每任务每臂一次；可靠性子集固定 `k=3`，每轮 fresh session，独立样本单元 = 任务×臂×轮次；未预注册 k 不得计算 pass@k/pass^k；
- 同配置重复建立噪声带；差异落在噪声带内只写 `indistinguishable`；
- N=20–30 只作方向筛查；升档要求 N>30、预注册判别力足够且 D79④ 窗口满足，N 不足不升档；
- D207 的 L0 每代 ≤6 跑预算不扩大；本 recall campaign 是独立实验 profile，P0 必须单独冻结并获维护者批准的跑数/费用预算，否则只做离线回放，不开三臂 Agent 跑。

### 8.6 独立盲评

- 复用 [D207/runbook:23-88](file:///Users/sunwenzhe/Desktop/atlas/research/2026-11-21-ablation-outcome-campaign-runbook.md#L23-L88) 的任务卫生、随机臂序、同配置噪声带与 L0 边界，不另造实验协议；
- 至少 2 名互不可见评审；臂标签随机化；
- 使用既有 [rubric v0:7-29](file:///Users/sunwenzhe/Desktop/atlas/research/2026-11-21-ablation-rubric-v0.md#L7-L29) 的 V1–V5；off 臂只评 V1–V4，V5 不进入合取；base/candidate 评 V1–V5；
- 共同质量 = V1–V4，三臂可比；Atlas 文档一致性 = V5，仅 base↔candidate；禁止把 off 的 V5=N/A 当真假值或 0 分；
- 三臂汇总：任务成功/逃逸缺陷做 off↔base↔candidate 描述与配对比较；recall/over/误报只做 base↔candidate；off 的 N/A 不得进入分母；
- 只统计可复现逃逸缺陷；偏好性意见单独记录，不计硬指标；
- 分歧按严重度从高，仍不一致则 adjudicate；
- 评审不知道 off/base/candidate 身份，只看任务、diff、测试输出与工件。

### 8.7 执行接口（拟）

```bash
# Tier A：Atlas 自身确定性回归，保留现有 run/host/gate
atlas eval host --cases <registry.json> \
  --harness-base <tag> --harness-cand <sha|WORKTREE> \
  --host-root <host> --out <dir>
atlas eval gate --ledger <dir>/ledger.json

# 三臂效果实验：新增 campaign，强制 strict；不改变旧 gate 默认兼容语义
atlas eval campaign --manifest <recall-eval-manifest.json> \
  --arms off,base,candidate --strict --out <dir>

# 只读指标分析：新增 recall_report
python3 scripts/recall_report.py --root <host> \
  --ledger <dir>/ledger.json --holdout last30 --json
```

`recall-eval-manifest.json` 至少绑定：host ref、任务父 commit、模型配置摘要、Atlas 装配摘要、registry 哈希、rubric 版本、留出切分、阈值、排除规则。

---

## 9. 风险、显式盲区与证伪条件

### 9.1 风险与盲区

| 风险 | 说明 | 控制 |
|---|---|---|
| 注入 ≠ 读 | Agent 可无视 dispatch | 只测暴露集；结果以 actual/测试/盲评为准 |
| 缺边/错边 | 2-hop 救不了未登记 R 边 | cold/invalid 显式；R5 默认关 |
| 过期/幻觉行 | known 只证明有账，不证明账对 | 预测时快照 + stale/invalid 分类 + 盲评 |
| 后置预测 | 报告在实现后生成会令 miss 恒零 | prediction_digest + 预测时点；weak 样本剔除 |
| 误报/waiver 淹没 | 顺带重构、输入不全、域别名冲突 | shadow、独立窗口、waiver 留痕 |
| 跨仓扩大 | host 被误解为跨成员召回 | 明确单仓；Phase 4 另 RFC |
| 样本偏差 | 5 张 HOME 卡不足 | P0 扩样；N 不足只报趋势 |
| gate 假绿 | 退出码/重试/摘要缺口 | E1 前置硬化，否则三臂结论无效 |
| 维护成本 | FRAS 补行变成正确废话 | L 阶段条件触发，语义审查单列 |

### 9.2 证伪条件

```text
discriminating_check_1:
command: 在预注册留出集运行 recall_report，分生产 P_t 与暴露 E_t 比较 base/candidate
expected_if_false:
  生产 hard_miss 上升；或 R4 的 advisory_hard_miss 不降；
  或生产/暴露 over 相对增幅 >20% 且对应召回不改善；
  或整域留出出现 escaped_defect 增加

discriminating_check_2:
command: 用 committed / staged / untracked 三种合法实现形态跑 finish reconcile
expected_if_false:
  空 diff 被判 PASS；untracked 漏算；无 impact 被造出 miss；合法 waiver 仍 FAIL

discriminating_check_3:
command: gate_command 输出 ok 行但 exit 1，并注入 candidate-only 抖动
expected_if_false:
  gate_green 仍计 green；两臂重试不对称；inconclusive 被当 PASS

discriminating_check_4:
command: 域 id 与 AC 前缀不一致、路径跨域、FRAS 坏行三类夹具
expected_if_false:
  不产生 WARN；坏行被记成 cold；domain_leak 静默

discriminating_check_5:
command: 统计 covered/skipped/weak_base/inconsistent
expected_if_false:
  有效覆盖率 <80% 或 weak_base >20% 仍产出“显著收益”结论
```

### 9.3 子方案否决条件

| 子方案 | 否决条件 |
|---|---|
| R1 域交叉 | 预注册命名冲突/跨域夹具的 `domain_leak` 检出率不提升 |
| R4 2-hop | 三段链案例 `advisory_hard_miss` 不降，或 `advisory_over_rate` 增幅 >20% |
| R3 漂移代理 | stale 分类精度不足，导致 known 误判率超过预算 |
| F1 finish 接线 | 合法 committed/untracked/waiver 场景出现假红，或仍可不跑 |
| F3 升档 | 观察窗、误报、绕过、人审任一护栏不达标 |
| L FRAS 生命周期 | cold/stale 指标不足以覆盖语义审查成本，或废话行率超标 |

### 9.4 变异与负向证据矩阵

| 钉 | 摘除/注入 | 期望变红 |
|---|---|---|
| M-REC-1 | 摘 R4 的 2-hop 扩展 | 预注册三段链案例 `advisory_hard_miss` 回升 |
| M-REC-2 | 摘 R1 三源并集 | 域命名冲突夹具的域冲突 WARN 消失；声明域集合退回 AC 单源 |
| M-REC-3 | 摘 R2 冷门清单 | 无 FRAS 文件不再出现，`cold_share` 假归零 |
| M-REC-4 | 摘 `known` 判定 | `miss_known` 恒 0，升档永不触发 |
| M-REC-5 | 摘 F1 finish 接线 | 不产生 reconcile，finish 仍放行 |
| M-REC-6 | 摘 R3 死路径检查 | 死行仍被当候选源 |
| M-EVAL-1 | gate 只数 ok/PASS、忽略退出码 | exit 1 + FAIL 仍被判 PASS |
| M-EVAL-2 | 只复跑 candidate | base 抖动样本被误判为非回归 |

每颗负断言钉必须先摘守卫实跑确认红，再逐字节还原复绿；D156 留出还须满足判据输出翻转、增量变异杀伤、结构不可达三条。

---

## 10. 待维护者拍板（最多 2 个）

### 决策 1：硬漏与范围门的升档边界

> **维护者已拍板（2026-11-27）：选 A。** 总 `miss` 只观察；只有 `miss_known` 可升 FAIL；`miss_cold/miss_stale/miss_invalid` 永远 WARN；`cross_domain_leak` 与需求漏领使用独立观察窗。

- **选项 A：单一硬漏 + 独立范围门。** 总 `miss` 只观察；`miss_known` 是唯一硬漏升档判据；`cross_domain_leak` 与需求漏领各自预注册窗口；cold/stale/invalid 永远 WARN。代价是证据链分叉，但不会重复计罚；**推荐**。
- **选项 B：总 `miss` 统一升档。** 口径简单，但 cold/stale/invalid 会被一起硬拦，推翻 A 的“冷门只告警”承诺。
- **选项 C：Tier B 绿灯作为升档前置。** 行为证据更丰富，但模型波动与成本会破坏确定性分层；不推荐。

### 决策 2：是否授权条件式 FRAS 生命周期 L

> **维护者已拍板（2026-11-27）：选 B。** 授权达到预注册 cold/stale 阈值后进入 L；默认不启用。语义仍由人/Agent 写，Atlas 只验结构、路径与可选哈希；预算、负责人、waiver 上限与回滚条件必须在进入 L 前冻结。

- **选项 A：本 RFC 永久维持只读。** Atlas 不写语义、不加 sha；冷门/过期继续靠 WARN 与人/Agent 维护。成本最低，但源头不会自愈；未来要做须另立 RFC。
- **选项 B：授权达到预注册 cold/stale 阈值后进入 L。** C1 由人/Agent 补行，Atlas 只验结构；C2 可选 sha；必须同时冻结语义审查预算、负责人、waiver 上限与回滚条件。代价是新增长期维护面；**推荐**，因为 L 不是默认启用，而是由 P2 数据触发。

---

## 11. 来源映射表

| 合并稿章节/机制 | 来自 A | 来自 B | 共同新增/修正 |
|---|---|---|---|
| §0 范围/非目标 | 单仓、不建索引、不保证不漏 | 跨宿主隔离、Tier B advisory、无运行时遥测 | 明确 host ≠ 跨仓召回 |
| §1 现状取证 | 四漏点、链路、FRAS/impact 事实 | host/duty/车道实装 | 代码复核、gate 假绿、观察窗未实装、样本不足 |
| §2 问题模型 | 域/路径、一跳、冷门、过期 | 评测/轨迹/车道缺口 | L0–L6 统一分类、P/E/A/K 四集合 |
| §3 差异矩阵 | 召回机制 | 沙箱评测/巡检 | 分层不合并 |
| §4 冲突裁决 | 1-hop/predicted、B0/B2、C | Tier A/B、只读轨迹 | predicted 变体冻结、FRAS 决策收敛 |
| R0 | B0 的 base/预测前置 | — | 不可变 base_commit、实现前快照、禁止后置预测 |
| R1/R2/R3/R6 | A1/A2/A4/A5/A7 | — | invalid 状态、预测时点限定、旧段落兼容 |
| R4/R5 | A3/A6 | — | 单仓共享 helper、暴露集指标、默认关 |
| F1/F2/F3 | B0/B1/B2/B3/B4/B5 | — | 单一实现、v2 actual、总 miss 只观察、miss_known 唯一硬漏 |
| L1 | C1/C2/C3 | 无遥测红线 | Atlas 只验结构/哈希；条件授权 |
| E1 | — | host/gate/Tier A | strict 模式、对称重试、摘要覆盖、campaign 路由 |
| E2 | — | check-events/duty signals | run_id/task_id 关联、观测≠判定 |
| E3/E4 | recall_report/变体对照 | host 隔离/ledger | 复用 runbook 卫生/rubric/噪声带；D207 ≤6 预算不扩；新增 off 净化、三臂、指标×臂矩阵 |
| §6 契约/schema | impact/dispatch/FRAS | eval ledger/check-events | prediction snapshot、sidecar manifest、旧 v1 兼容、零新业务 FAIL |
| §7 阶段 | A+B0 → shadow → 升档 → C | host/巡检已实装；Tier B/车道强制未完成 | P0 基线前置、R0 预测生产者、L 条件阶段 |
| §8 验证 | recall 指标/D156/留出 | Tier A/B、宿主装配 | off/base/candidate、护栏、零分母/k/噪声口径 |
| §9 证伪 | A 的 M-R1～M-R6、2-hop/域/冷门/漂移 | gate/轨迹伪绿 | M-REC/M-EVAL 矩阵、五条 discriminating checks |
| §10 决策 | C 与升档 | Tier B 边界 | 收敛为两个维护者拍板点 |
| §12 状态 | 未闭族 | B 部分实装 | 草案不定案、不授权实现 |

---

## 12. 本草案的明确状态

- 本文件只合并设计与验证协议，不修改代码、不提交、不覆盖 A/B 原文。
- A 的新机制均未实装；B 的 host/巡检/车道文档已实装，但 Tier B 运行器、车道强制执行、impact 观察窗与若干 gate 硬化仍未完成。
- 当前证据等级：**草案 / 未闭族**。进入实现前须完成 P0 样本盘点与预注册；实现后按 D156 记录 `闭族 / 未闭族 / 单案修复`。
