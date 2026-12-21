# REVIEW-20261221-01-b · RFC-20261221-01 独立评审（第二路）

> 轮次：**r1** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：目标设计文档 `proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md` + 该文档引用的仓内文件 + issue #110 原文
> 派工：与第一路逐字相同指令、互不可见；按 `proposals/KICKOFF-requirement-protocol.md` §4.1 先独立复述

---

## 独立复述

### 这份方案提议做什么

该 RFC 的目标是让执行器在常驻提示面上拿到「`--tasks` 拆卡能力」与「并行边界」两条信息，落刀只碰三个提示面文件（`patches/project-wiring/agent-pointer.md`、`docs/guide/quick-start.md`、`duty-review/QUEUE.md`），零代码改动。核心选择是 A1：开工行补 `[--requirement]` `[--tasks]`，同时写三条硬边界（同一工作树一次只推一张卡／verify·finish 用具体卡号／清单定稿后再 plan）、一条「小需求不硬拆」的反向提醒、一条 `atlas workflow status` 查状态指引。明确不做四件事：改派工单模板（A2）、plan 声明卡内子步骤依赖图（B，维持不立项）、把拆分单位正名为「需求 × 域」、在 `skills/atlas-apply` 加拆卡指引。定级为快车道，验证靠 Tier A 回归 + 单测 + 全量 + `atlas_check --fast`，并自认「提示面措辞不构成行为保证」，行为收益留给 `research/` 台账。

### 按这份文档，现有系统如何工作

`atlas workflow plan --unit <ID>` 建卡；单卡模式遇「依赖：」直接报错，`--tasks` 模式按清单条目生成 `<unit>-NN` 平级卡、由条目正文解析 `depends_on` 并做环检测，dispatch 有依赖门——但 `--tasks` 只出现在人类面与契约面，执行器常驻上下文零命中。verify 恒传 `--staged`（审暂存区全集），finish 要求 baseline ≡ HEAD 且无未暂存脏路径，加上写链互斥锁，导致同一工作树内两张卡必然互相判红（`scope_stale` / `review_worktree_stale` / `freshness_fail`），且三条 cause 都扣 verify 预算；文档结论是「当前唯一安全的并行单位是 worktree」。卡 id 是位置序号，重跑 plan 全量重写 prd.md、只保留 status / created_at / paths，标题、依赖、AC、域会被覆盖而状态保留，已发出的 dispatch.md 与卡静默分叉且无门发现。verify / finish 只按精确卡号匹配，找不到即 die / exit 2；逐卡下一步的机器面是 `atlas workflow status`，指针段没提。

## 审查范围

- scope_mode: proposal
- 实施就绪度：不在本次范围

## 结论

**需重大调整**：A1 的对症性与绝大多数取证成立（三条硬边界里两条方向正确），但硬边界 1 把「worktree」写成已验证的安全并行单位、§2.4 B① 把 `ANALYSIS-20261212-03` §6 的**未决**前置问题写成已有答案，这两处会直接进执行器常驻上下文，必须先改；另有 8 条 Major 属依据与代码/原文脱节或连带面漏记。

## Findings

> 回退环取值说明：提案评审实例在 `proposals/KICKOFF-requirement-protocol.md` 与 `proposals/README.md` 未声明闭集，本报告按 `shared/independent-review.md:11-16` 就近取两值——`无资产回退（对象是决策本身）`＝改 RFC 正文；`implement`＝改落刀批（golden / CHANGELOG / QUEUE 写通道 / 账本登记）。

### Critical

**C1. 硬边界 1 的 worktree 处方与 §2.4 B① 的「答案是 worktree / 账本合并」把仓内明记「未真跑验证 / 未决」的问题写成已决，且该文本将进执行器常驻上下文。**

- **问题描述**：§1.2 断言「当前唯一安全的并行单位是 worktree」、§2.1 硬边界 1 写「真要并行就每卡一个 worktree（证据 B）」、§2.4 B① 写「须先答 `ANALYSIS-20261212-03` §6 的账本隔离前置问题（答案是 worktree / 账本合并，不是子步骤依赖图）」。证据 B 只证明**单工作树内**多卡互斥（暂存面 / 新鲜度 / 写锁），它不覆盖 worktree 路径的**账本合并面**。而 `ANALYSIS-20261212-03` §6 的原文是「不立 RFC……唯一没被机器承载的是『worktree 并行跑 ≥2 卡的账本合并对账』，在案状态是『未真跑验证』」，其前置问题清单第①条明写「账本是『一卡一份、按 git 合并』还是『共享一份、走 append 通道』——**两路矛盾，需病案出现才能定**」；`duty-review/QUEUE.md:64` 该行同记「并行隔离单元 = worktree（未到）、多分支下账本合并对账**未真跑验证**」，并把「默认值取舍」列为升室时第一个待答问题。RFC 把「隔离面成立」推成「唯一安全」，又把分析里明确未决的二选一写成「答案是 worktree / 账本合并」。
- **涉及文件与位置**：`proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md:50,100,129`；对照 `proposals/ANALYSIS-20261212-03-parallel-session-isolation-openspec-bmad-loop-mechanism.md:34,78,80-81`；`duty-review/QUEUE.md:64`（行③）；证据 B 实际覆盖面 `_support/workflow_finish.py:357-359,364-370,722-723`、`_support/workflow_causes.py:47-49`、`scripts/atlas_workflow.py:1424-1432`。
- **证据链**：① 权威输入 = `ANALYSIS-20261212-03` §6 与 `QUEUE.md:64`（仓内对该问题的在案结论）；② 两处原文均把 worktree 账本合并标为未验证 / 未决；③ RFC §2.4 B① 把同一问题表述为「答案是 worktree / 账本合并」；④ 该表述经 §2.1 硬边界 1 落到 `agent-pointer.md` 指针段（执行器常驻上下文，`shared/global-rules.md:147` 称其为「会话内常在上下文」）；⑤ ⇒ 下游（执行器 + 后续 RFC）会在一个未验证的并行路径上按「安全」行事，且 B 的不立项理由随之失去支点（B① 是 B 维持不立项的第一条依据）。
- **修改建议**：硬边界 1 改为「同一工作树一次只推进一张卡；Atlas **当前没有已验证的并行单位**——worktree 只解决暂存面隔离，账本合并对账在案为未验证（`QUEUE.md:64`），要用须先按该行升室判据走 DR2」；§2.4 B① 括号改为「§6 把该问题列为**未决前置**（一卡一份按 git 合并 vs 共享一份走 append 通道，两路矛盾，需病案才能定）」。若坚持给 worktree 处方，须同时写合并面（`.atlas/tasks` 在各工作树如何合回）并登记为观察行。
- **回退环**：无资产回退（对象是决策本身）。

### Major

**M1. §1.3 第 3 行与 §2.4「域切点正名」②的「`affected_domains` 两套来源、无校验」与代码不符：dispatch 侧有 WARN 级域对账。**

- **问题描述**：RFC 两处断言卡侧域（AC 中段反推）与 `apply/reference.md:116`（取自 `_meta.json.domains`）两套来源「无校验」。实际 `_support/recall.py:411-441` 的 `build_dispatch_manifest` 在派工时同时算 `declared`（卡 `affected_domains`）/ `ac`（AC 再反推）/ `path`（`domain_of` 路径派生）/ `fras` 四路域，`unknown = declared - path_domains - fras_domains` 非空即 `declared_domain_unmapped`，`declared` 与 `path_domains` 不相交即 `domain_path_conflict`；结果写 `dispatch-manifest.json` 并由 `render_manifest_section` 渲染成派工单 §6「召回校准」的信号行。该对账是 WARN 级、不与 `_meta.json.domains` 交叉核，故「无门」成立、「无校验」不成立。
- **涉及文件与位置**：`proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md:81,130`；对照 `_support/recall.py:415-441,487-497,507-511`、`_support/workflow_dispatch.py:164-176`、`apply/reference.md:116`、`_support/workflow_plan.py:361-368`。
- **触发条件**：读者据 §1.3/§2.4 认为域与路径之间零对账，从而把「域→paths 正向推导不存在」这条结论的证据强度估得过高（结论本身仍成立：plan 侧确无域→paths 消费，`_support/workflow_plan.py` 全文只 `_infer_domains` 与变更包字段）。
- **已检查的上游守卫**：无机器门拦此断言——`tests/` 无任何用例核 RFC 引文；`atlas_check --fast` 的后置登记门只扫措辞（`scripts/atlas_check.py:954-986`）。
- **修改建议**：两处改为「两套来源、**仅有 dispatch 侧 WARN 级对账**（`recall.py:437-441`：`domain_path_conflict` / `declared_domain_unmapped`，落派工单 §6），无门、且不与 `_meta.json.domains` 交叉核」。
- **回退环**：无资产回退（对象是决策本身）。

**M2. §1.3 第 1 行把 #110 的主张删词后再判「不成立」，实际应为「部分成立」。**

- **问题描述**：issue #110 §1 原文是「契约也没有『**卡内子步骤** + 依赖声明 + 可并行派工』这层表达」；RFC 表格引用为「契约没有「依赖声明 + 可并行派工」」并判**不成立**。仓内确有卡**间**依赖与可并行派发（`_support/workflow_plan.py:272-294`、`scripts/atlas_workflow.py:382-385`、`DESIGN.md:688` D221），但「卡内子步骤」这层表达确实不存在，且 RFC 自己在 §2.4 B 行判它「在当前门禁语义下无法安全落地」——即 RFC 同时主张「#110 说的能力已存在」与「该能力无法落地」。
- **涉及文件与位置**：`proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md:79`；issue #110 正文 §1；`DESIGN.md:688`（D221 ②「多小项默认各卡互相独立」）、`proposals/RFC-20261221-01-...:129`。
- **触发条件**：读者据 §1.3 认为 #110 的核心诉求（卡内子步骤表达）已被证伪，从而把 B 档讨论整体关掉；实际只是「卡间粒度已有、卡内粒度没有」。
- **已检查的上游守卫**：无（issue 引文与提案表格之间无机器核对）。
- **修改建议**：判级改「**部分成立**」，并写明「卡间依赖声明 + 可并行派发已有（D221）；卡内子步骤表达确无，且在当前门禁语义下不能安全落地（见 §2.4 B）」。
- **回退环**：无资产回退（对象是决策本身）。

**M3. 硬边界 2 的卡号形态 `<ID>-NN` 与代码不符（单条目清单与单卡模式的卡 id 就是组号），且「不用组号」对 dispatch / run 过宽。**

- **问题描述**：`_support/workflow_plan.py:296-306` 明写「清单只声明一张卡：卡身份仍是 `<unit>`（不造单元素组）」，`--requirement` 单卡模式同理（`:307-320`）。同时 `dispatch --unit <组号>` 会回落到组内首个 in_progress / 依赖已满足的 todo（`scripts/atlas_workflow.py:361-376`），`run --unit <组号>` 自动把 verify/finish 落到实际被派发的卡（`:1279-1284`）。硬边界 2 写「verify / finish 用具体卡号 `<ID>-NN`，不用组号」——方向对（verify `:756-758`、finish `:911-913` 精确匹配），形态错、范围过宽。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:101`；对照 `_support/workflow_plan.py:296-320`、`scripts/atlas_workflow.py:361-376,756-758,911-913,1279-1284`。
- **触发条件**：执行器用单条目 `--tasks` 清单（或 `--requirement`）建卡后照边界写 `<ID>-01` ⇒ `verify` 报「任务卡不存在」（`no_task_card`）、`finish` exit 2；或因「不用组号」而放弃 `dispatch --unit <组号>` 这条可用路径。
- **已检查的上游守卫**：`tests/test_project_wiring.py:50-57` 只断言指针段含 `atlas workflow plan` / `stack-profile.yaml` / `atlas report` / `§15` 子串，新措辞不会被拦；`tests/test_atlas_workflow.py` 钉的是具体 id，不钉指针段措辞。
- **修改建议**：改为「verify / finish 用 `atlas workflow status` 打印的那张卡的 id（多卡为 `<ID>-NN`；单条目清单或 `--requirement` 单卡就是 `<ID>`）；`dispatch` / `run` 可用组号，机器会落到组内可执行卡」。
- **回退环**：无资产回退（对象是决策本身）。

**M4. 硬边界 3 漏掉最常见的破坏形态：重跑 `plan` / `run` 时不带 `--tasks`，多卡组塌成单卡 `<ID>`。**

- **问题描述**：不带 `--tasks` 时 `tasks_text=None` ⇒ `decompose_requirement` 恒单卡（`_support/workflow_plan.py:238-241,307-320`），`write_task_card` 为 `<ID>` 新建目录（`:1407-1426`，只查归档保留名，不查「组已存在」），原 `<ID>-NN` 落入 `_prune_orphan_cards` 的孤儿集、在途或有 `dispatch.md` 的受保护、todo 的仅报告（`scripts/atlas_workflow.py:100-161`）。`run` 同样吃 `--tasks` 且会重跑 plan（`:1378-1381,1270`）。边界 3 只禁「改条目顺序与增删」，没禁「重跑时丢掉 `--tasks`」——后者等于把清单条目清零。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:102`；对照 `_support/workflow_plan.py:238-241,1407-1426`、`scripts/atlas_workflow.py:100-161,249-266,1270,1378-1381`。
- **触发条件**：执行器为补 `--paths` 或走 `run` 闭环，对已建多卡的 unit 重跑 `plan --unit <ID> --paths …` / `run --unit <ID>`（不带 `--tasks`）⇒ 生成单卡 `<ID>`，组内卡变孤儿，组号语义与依赖全部失效。
- **已检查的上游守卫**：`_prune_orphan_cards` 只 WARN（`scripts/atlas_workflow.py:154-160`），不改退出码、不拦新建 `<ID>`；`write_task_card` 无「本 unit 已存在子卡组」检查。
- **修改建议**：边界 3 补一句「重跑 `plan` / `run` 必须仍带同一份 `--tasks`；不带即等于把清单清零，组会塌成单卡 `<ID>`」。
- **回退环**：无资产回退（对象是决策本身）。

**M5. 证据 C 与 D221 及代码不符：把「有 WARN、有钉、有孤儿保护」写成「静默…无门发现」，并漏记 `requirement_root` 也在保留之列。**

- **问题描述**：D221 ②明写「重跑 plan 改写非 todo 卡的依赖或标题 ⇒ stderr WARN（状态单调保留，同文本幂等重跑不触发）」，④ 钉含「replan 改写在途卡 WARN」；代码 `_support/workflow_plan.py:1452-1459` 落该 WARN，`:1420-1422,1441-1442` 另保留 `requirement_root`（RFC 只写「status / created_at / paths」），`:1439-1440` 重算 `verify_attempts_tier`。缩组（删条目）另有孤儿保护与报告（`scripts/atlas_workflow.py:100-161`）。因此「无门发现」对 `dispatch.md`↔卡分叉成立，但「静默」不成立，且「增删」并非同级风险：删有保护、插/重排才是无兜底面（且 `acs` / `affected_domains` / 正文被改写确无任何提示）。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:56-63`；对照 `DESIGN.md:688`（D221 ②④）、`_support/workflow_plan.py:1420-1459`、`scripts/atlas_workflow.py:100-161`。
- **触发条件**：读者据证据 C 认为在途改清单完全无兜底，因而把边界 3 写成「不增删」一刀切（实际可精确到「不插/不重排；缩组只报告不删」），或反过来在插/重排时误以为有 WARN 兜底。
- **已检查的上游守卫**：WARN 非门（stderr、不改退出码），故「无门」成立；无任何守卫核 RFC 对 D221 的转述。
- **修改建议**：证据 C 改为「非 todo 卡的 title / `depends_on` 被改写有 stderr WARN（D221 ②④已钉）；`acs` / `affected_domains` / 卡正文被改写无提示；缩组只报告不删；`dispatch.md` 与卡的分叉无门核对」，边界 3 相应收窄为「不插条目、不重排；缩组可但须知孤儿只报告」。
- **回退环**：无资产回退（对象是决策本身）。

**M6. A2「不做」的依据 ②说「其内容并入 A1 提示面即可零代码达成」，但 §2.1 的 A1 落地文本清单里没有这一项——#110 的「Atlas 资产不留痕」诉求实际无人承接。**

- **问题描述**：§2.4 A2 行依据 ② 引用 `shared/global-rules.md:163`（实现期新假设落任务卡 Plan / dispatch.md，不另建台账）称「并行子步骤留痕位已存在」，并说「其内容并入 A1 提示面即可零代码达成」；而 §2.1 的 A1 文本清单只有开工行参数、三条硬边界、一条反向提醒、一条 status 指引，无任何「并行子步骤记一笔到任务卡 / dispatch.md」的句子。`global-rules.md:163` 只给落点、不给触发，提示面不写就没人写。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:95,128`；对照 `shared/global-rules.md:163`、issue #110 §1（「Atlas 资产不留痕、不可复现」）。
- **触发条件**：按 §2.1 文本清单落刀 ⇒ 指针段无留痕指引 ⇒ #110 诉求的「留痕」面空转，而 §2.4 已经用它当 A2 不做的理由。
- **已检查的上游守卫**：无（提示面无机器门；`global-rules.md:163` 所在 §18 自陈「本条为纪律面，无机器门」）。
- **修改建议**：二选一——在 A1 文本清单里加一条「并行子步骤与依赖记进任务卡 Plan / dispatch.md（`global-rules.md` §18）」；或把 §2.4 A2 依据 ② 改为「留痕落点存在但无触发，本 RFC 不承接，登记为观察项」。
- **回退环**：无资产回退（对象是决策本身）。

**M7. QUEUE 处理与该行升室判据不一致，且未记该账本的写通道纪律。**

- **问题描述**：`duty-review/QUEUE.md:64` 的升室判据首支是「出现『paths 外暂存被按本卡 AC 审过』实证」；RFC 证据 B 描述的正是该形态（verify 恒 `--staged`：`scripts/atlas_workflow.py:638-647`；第二张卡 `git add` 使第一张卡 `scope_stale`：`_support/workflow_finish.py:357-359`）。RFC §2.2 把落刀后真跑的结果导向「判三条硬边界没写清，A1 需补字」，§2.1/§3 只写「并注 #110 为第 2 个信号」，从未问「这是否已命中升室判据（升室 = 进待拍板区、按 DR2 起决策行）」。另：`duty-review/README.md` §1 硬规则「写 QUEUE.md / bugs.md 一律走 `python3 scripts/atlas_ledger.py append …`；直接整文件覆盖写 = 纪律违例」「核销 / 改写 = 追加新行、末行生效」，§3 要求观察室行不删、归纳 = 移动 + 标日期；RFC 未记走哪条写路径。此外该行既有车道是【慢车道：门禁/契约面】，本 RFC 是快车道，§3 却要求并注行「带车道标注」。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:95,112,137,168`；对照 `duty-review/QUEUE.md:10,64,65,78`、`duty-review/README.md`（§1 角色与边界 / §3 观察室必填项分档 / 车道标注 / 期限写法）、`scripts/atlas_workflow.py:638-647`、`_support/workflow_finish.py:357-359`。
- **触发条件**：落刀后按 §2.2 跑两卡真跑，出现三条 cause 任一（RFC 自己预判会出现）⇒ 该行升室判据首支命中，而 RFC 的处置仍是「补字 + 并注」；若落刀时手改 `QUEUE.md:64-65` 或整文件覆盖写 ⇒ 直接踩 README §1 写通道纪律。
- **已检查的上游守卫**：无机器门检测手写踩踏（README §1 自陈「全局免疫依赖条文覆盖度」）；`atlas_check --fast` 不扫 `duty-review/`（后置登记门扫描面 = `proposals` + `docs`，`_support/deferred.py:421-426,494-513`）。
- **修改建议**：§2.2 的证伪条件补一句「真跑若出现 `scope_stale` / `review_worktree_stale` / `freshness_fail`，同时命中 `QUEUE.md:64` 升室判据首支，须按该行升室（DR2）而非仅补字」；§3 写明「并注行走 `scripts/atlas_ledger.py append` 追加新行，不改 `:64-65` 原文，不新增车道标签」。
- **回退环**：无资产回退（对象是决策本身）+ `implement`（落刀批写通道）。

**M8. §2.4 四条「不做」与 §5 两处「交评审定是否同批修」缺后置三态落点，机器门不会拦。**

- **问题描述**：项目规则（`AGENTS.md`「后置三态」：现在做 / 登记后置 / 明确不做，没有第四态；明确不做也要 `status=dropped` + `reason` 留账）与 `shared/closeout.md:195` 步骤 13「清账」要求这些「现在不做、以后再做」的事项有落点。RFC 的四条不做（A2 / B 维持不立项 / 域切点正名 / atlas-apply 指引）与 §5 两处「不在本 RFC 改动面内，交评审定是否同批修」既未进 `.atlas/deferred.json`（open+trigger 或 dropped+reason），也未进 `duty-review/QUEUE.md` 观察室（除 #110 并注）。我用 `_support/deferred.py:33-41` 的 `GATE_RE` + `_gate_hit`（剥代码/引用/注释、跳过围栏、DEF 需账本真实 id，账本现存 22 个 id）逐行实测本 RFC：**0 命中** ⇒ 后置登记门不会红，「预期全绿」成立，但三态纪律缺口也无人拦。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:126-131,172-175`；对照 `_support/deferred.py:29-46,387-401,421-426,494-513`、`scripts/atlas_check.py:954-986,1765-1766`、`shared/closeout.md:195`、`AGENTS.md`（后置三态）。
- **触发条件**：收口按 `shared/closeout.md` 步骤 13 清账时，四条不做与两处待定无账可清；后续会话读 RFC 只看到「不做」而看不到触发器 / 重开判据（B 的 G1 重开判据只写在 §2.4 正文里，不在账本也不在观察室）。
- **已检查的上游守卫**：后置登记门（`scripts/atlas_check.py:954-986`）只咬措辞，已实测未拦；`atlas_defer.py report --unregistered` 只 WARN。
- **修改建议**：B（带 G1 重开判据）登记为 `deferred.json` 的 open 项（`trigger.event` = 「真实病案 n≥3 或成本份额 >5%」），A2 / 域切点正名 / atlas-apply 指引登记为 `status=dropped` + `reason`（引 §2.4 依据），§5 两处改为明确「本 RFC 不做，处置 = dropped / 另案」或当场修。
- **回退环**：`implement`（落刀批账本登记）。

**M9. 落刀连带面漏记：安装器 golden 钉住指针段 sha256，验收命令不含 `harness --check`，落刀后 golden 会静默漂移。**

- **问题描述**：4 个 golden 夹具钉住 `patches/project-wiring/agent-pointer.md` 与其装配副本 `.atlas/patches/project-wiring/agent-pointer.md` 的 sha256，当前值 `b3bc8830e4f05f19dfba81c468a5d72d9038fcfe326b1ad2218778508a0b78e0`＝我实测的现文件摘要；消费面是 `proposals/RFC-20261103-04-installer-golden/harness.py`（`--check`），而 `tests/test_installer_golden.py:4` 明写「不跑 8 个装配场景（那是 harness --check 的事）」；`shared/gates.md:150` 把「golden 载荷变化仍需人重录」记为语义项。RFC §3 写「版本装配：无」、§4 验收命令只含 `atlas eval host` + 三个单测 + 全量 pytest + `atlas_check --fast`——都不碰 golden ⇒ 落刀后 pytest 全绿而 golden 已漂移。
- **涉及文件与位置**：`proposals/RFC-20261221-01-...:118,141,149-160`；对照 `proposals/RFC-20261103-04-installer-golden/fresh.json:354,563`、`guard-dirty.json:330,536`、`guard-untracked.json:312,518`、`update.json:558,767`、`tests/test_installer_golden.py:4`、`shared/gates.md:150`。
- **触发条件**：落刀改 `agent-pointer.md` 任一字节后跑 RFC §4 的验收命令 ⇒ 全绿；随后 `harness.py --check` 报载荷差异，需人工重录 4 个夹具（近期 `31ba424`「安装器 golden 全量重录」即此类批）。
- **已检查的上游守卫**：`tests/test_installer_golden.py` 明确不覆盖 8 场景；`scripts/atlas_check.py` 全文无 golden 判据（grep 0 命中）；故无机器门拦。
- **修改建议**：§3 改动面清单加一行「golden 重录：`proposals/RFC-20261103-04-installer-golden/{fresh,guard-dirty,guard-untracked,update}.json` 的 agent-pointer 摘要（4 文件 × 2 条）」，§4 加 `python3 proposals/RFC-20261103-04-installer-golden/harness.py --check`。
- **回退环**：`implement`。

### Minor

- **m1. §5 第 1 条「派工单只有 §1–§5 五节」不准。** 模板只有 §1 / §2 / §3 / §5（`_support/workflow_dispatch.py:81,92,105,127`），无 §4；另有 §6「召回校准（advisory）」由 `_support/recall.py:507-508` 经 `workflow_dispatch.py:174` 追加。实质主张（199 行内无 `apply` 指令）我已核实成立。修改建议：改为「模板只有 §1/§2/§3/§5 四节 + 派工时追加的 §6，全文无 `apply` 指令」。回退环：无资产回退。
- **m2. §2.2 把「措辞钉只证改动已落位，不证模型遵守」归到 `proposals/README.md` §2.1。** 原句在 §2（`proposals/README.md:45`）；§2.1 内的对应句是 `:48`「该测试集是措辞钉（防漂移），不构成行为证明」。修改建议：引 §2 或改为 §2.1 的原句。回退环：无资产回退。
- **m3. §2.4「域切点正名」①「域→文件只有反向映射」措辞过宽。** 派工 / 召回侧确实消费卡侧 `affected_domains` → 域事实文件（`_support/workflow_dispatch.py:102-113`、`_support/workflow_context.py:12`、`_support/recall.py:415`），只是不构成 域→paths 拆卡轴。修改建议：改为「plan 侧无 域→paths 推导；派工侧只用卡侧域做域事实指针与 WARN 对账」。回退环：无资产回退。
- **m4. RFC 未声明档位却引用 `KICKOFF` §4.1。** §4.1 只在「①仓内完整设计文档 ②已判全档 ③实际并行双评」三条同时满足时启用（`proposals/KICKOFF-requirement-protocol.md:50-52`），而 `KICKOFF:86` 要求「起手声明初档」。本 RFC 头部只写「草案——待并行双评」。修改建议：补一行档位判定（全档命中哪一条：跨 ≥2 契约面 / 不可逆 / 触及机器门）。回退环：无资产回退。
- **m5. `docs/guide/quick-start.md` 落在后置登记门扫描面内，落刀文本须避开后置措辞。** 扫描面 = `git diff <base> -- proposals docs` 新增行 + 未跟踪 `.md` 全文（`_support/deferred.py:421-426,494-513`），阻塞措辞见 `:33-41`（后续再/补/做…、以后再、暂时不、阶段 2-9、等条件成熟、待后续/留待后续），同行须带账本中真实存在的 `DEF-YYYYMMDD-NN` 或 `<!-- defer-exempt -->`。RFC §3 未提示这一点。修改建议：§3 或 §4 补一句「quick-start 文本避开上述措辞，否则 `atlas_check --fast` 的「后置登记」门转红」。回退环：`implement`。
- **m6. §1.2 B 的 `_support/workflow_finish.py:703-720` 标的是 `_worktree_dirty_paths`；「baseline ≡ HEAD ∧ 无未暂存脏路径」在 `:722-723`（判据本体 `:746-801`）。** 结论成立，引用偏移。回退环：无资产回退。
- **m7. §1.3 第 2 行判「不成立」略粗。** #110 的「plan 产一张任务卡」在默认路径成立（`--requirement` 恒单卡，`_support/workflow_plan.py:238-241`），不成立的只是「× 仓」这个机制轴（plan 无仓概念；`--paths` 只进卡 `paths` 与派工最小注入，`scripts/atlas_workflow.py:302-304`、`_support/workflow_dispatch.py:162-164`）。修改建议：判「部分成立（默认单卡成立，『× 仓』轴不成立）」。回退环：无资产回退。
- **m8. §3 要求 QUEUE 并注行「带车道标注」与该行既有车道冲突。** `duty-review/QUEUE.md:64` 已标【慢车道：门禁/契约面（执行层 workflow + 账本）】，本 RFC 是快车道；`duty-review/README.md` §3「车道标注只对建议推动变更的条目必填」且并注不推动变更。修改建议：删掉并注行的车道要求，或写明「沿用该行既有车道，不新增」。回退环：无资产回退。

## 四个问题的逐条回答

### 1. §1.3 对 issue #110 的四条纠正是否逐条站得住

| #110 主张 | RFC 判 | 我的判 | 依据（`路径:行号`） |
|---|---|---|---|
| 契约无「卡内子步骤 + 依赖声明 + 可并行派工」 | 不成立 | **部分成立** | 卡间依赖 + 并行派发确已有：`_support/workflow_plan.py:272-294`、`scripts/atlas_workflow.py:382-385`、`DESIGN.md:688`（D221 ②）；但「卡内子步骤」确无，且 RFC §2.4 B① 自认无法安全落地（`:129`）。RFC 引用时删掉了「卡内子步骤」（issue #110 §1 原文）——见 M2 |
| 拆分粒度是「需求 × 仓」 | 不成立 | **不成立（但可补一句部分成立）** | plan 无仓轴：`_support/workflow_plan.py:238-241,265-294`；`--paths` 只写卡 `paths` 与派工最小注入：`scripts/atlas_workflow.py:302-304`、`_support/workflow_dispatch.py:162-164`；#110 的「plan 产一张任务卡」在默认路径成立——见 m7 |
| 应正名为「需求 × 域」 | 前提缺口在别处 | **部分成立** | 域→文件反向映射成立：`scripts/refresh_structure.py:422-435`；plan 侧不消费成立（`_support/workflow_plan.py` 全文仅 `_infer_domains:361-368` 与变更包字段）；但「两套来源无校验」不成立：`_support/recall.py:437-441` 有 `domain_path_conflict` / `declared_domain_unmapped` WARN，落 `dispatch-manifest.json` 与派工单 §6（`_support/recall.py:507-511`）——见 M1 |
| 执行器未被指引并行 | 成立 | **成立** | 指针段 `patches/project-wiring/agent-pointer.md:15-18` 无 `--tasks`；`skills/` 全量 grep `--tasks` 0 命中；仅 `docs/guide/quick-start.md:145`、`RUNBOOK.md:53`、`rings/facts/reference.md:538`（三处引用逐条核实无误） |
| （RFC 表第 5 行）并行只能靠即兴子 agent、Atlas 不留痕 | 成立，根因不止提示面 | **成立** | 三条 cause 全 charged：`_support/workflow_causes.py:47-49`；verify 恒 `--staged`：`scripts/atlas_workflow.py:638-647`；`scope_stale` / `review_worktree_stale` / `freshness_fail` 判据：`_support/workflow_finish.py:357-359,364-370,722-723`；写锁：`scripts/atlas_workflow.py:1424-1432`（全部核实） |

### 2. §2.1 的 A1 是否对症；三条硬边界是否足够且无多余

- **对症性成立**：证据 A 的现状断言我逐条核实（`--tasks` 在指针段与 `skills/` 零命中；三处人类/契约面引用行号准确）；A1 的三个文件全部落在快车道路径集内（`proposals/README.md:55`），触 `agent-pointer.md` 须附 Tier A 的要求也已列（§4），`atlas eval host` 的六个参数与 `scripts/atlas_eval.py:17-18,1111-1118` 一致。
- **边界 1**：单工作树部分对症且有据；**worktree 部分误导**（C1）。
- **边界 2**：方向对（`scripts/atlas_workflow.py:756-758,911-913` 精确匹配），**形态错 + 范围过宽**（M3）。
- **边界 3**：方向对，**漏了「重跑必须仍带 `--tasks`」**（M4），且证据 C 夸大（M5）。
- **漏掉的边界**：① 重跑 `plan`/`run` 必须仍带同一份 `--tasks`；② 清单文件不得是 `requirement.md` 本身（`scripts/atlas_workflow.py:254-261`，exit 2）；③ 并行子步骤的留痕落点（M6）；④ 缩组只报告不删、`--prune-orphans` 才删且在途/含 `dispatch.md` 的卡始终保留（`scripts/atlas_workflow.py:100-161`）——若保留「不增删」措辞，至少要说明「删」实际有保护。
- **写了反而误导的边界**：worktree 处方（C1）、`<ID>-NN` 绝对化与「不用组号」（M3）。
- **无多余**：三条硬边界没有一条是多余的；反向提醒（`skills/atlas-structure/references/spec-task-planning.md:13` 逐字核实）与 status 指引（`scripts/atlas_workflow.py:1141-1143,1194-1200` 逐字核实）都成立。

### 3. §2.4 四条「不做」的依据是否成立；B 维持不立项是否与原文一致；#110 够不够格构成重开判据

- **A2**：依据 ①（该句不是序列化根因）成立——`进入下一任务` 只是 §5 第 5 条（`_support/workflow_dispatch.py:136`），真根因是暂存面全集 + 新鲜度门；依据 ③ 成立——地图锚 `docs/map/atlas-map.html:529`（`dispatch 199 行`）与测试钉 `tests/test_atlas_workflow.py:302-306`（§5 标题 + verify 指令）我逐字核实；依据 ②**部分成立**——留痕落点存在（`shared/global-rules.md:163`）但无触发，而 A1 文本清单没接（M6）。
- **B 维持不立项**：① 门禁语义无法安全落地——成立（证据 B 全链核实）；但括号里「答案是 worktree / 账本合并」与原文相反（`ANALYSIS-20261212-03:80-81` 明写两路矛盾、需病案才能定）——见 C1。② `rings/facts/reference.md:614`（逐字核实）与 `proposals/RFC-20261128-01-batch3-snapshot-writeback-closeout-gate.md:7`（逐字核实）引文成立，但**作用域错配**：两处讲的都是**需求级切片**（§12.9 大需求切片 / 父提案第三批硬边界「仍不做机器切片提案」），B 是**卡内子步骤**，不在同一轴；§12.9 首条（`rings/facts/reference.md:610`）给「只是开发工作量大」的答案恰恰是「继续拆任务卡」＝A1。③ `ANALYSIS-20261212-03:14,78` 引文成立（逐字核实），但**判的是另一件事**：`:14` 的不立项对象是「用 worktree 并行跑 ≥2 张卡」的真实病案缺位，且其不抄件理由之一是「Atlas 无『多个 worker 并行跑卡』的消费面」（`:72`）——#110 恰提供了这个消费面（单工作树内多卡/子 agent 并行）。⇒ B 维持不立项的**真实**理由只剩 ①（门禁语义），且 ① 的括号必须改。
- **#110 够不够格构成 G1 重开判据**：按 G1 原文（`skills/atlas-ablate/SKILL.md:243`「真实任务 n≥3，或成本份额 >5%」）——**不够格**（1 例；成本份额未测），RFC 结论成立。但 RFC 把「属 §15 类别 4 用户显式纠偏」当减分项，与 §15 原文取向相反：`shared/global-rules.md:141` 定义类别 4＝「等于模型本轮漏认」，`:146` 明写「池子里的来源分布就是本契约的体检表，全 `user` 即自动路径没在工作」。⇒ 该理由应改为「#110 是**漏认证据**（自动路径未工作），但仍只 1 例、且形态与 G1 的 worktree 病案不同轴，故不构成重开」。
- **域切点正名**：① 成立（`scripts/refresh_structure.py:422-435`）；② 不成立（M1）；③ 「属 B 档同批不单飞」判断合理；④ 成立（`proposals/RFC-20261128-01-requirement-as-change-package.md:199` 否决按域物理嵌套；`rings/facts/reference.md:559` 多对多 + base 扁平，均逐字核实）。
- **不写 atlas-apply skill**：职责面成立（apply 的职责是实现前更新应然资产）；但所引「四条粒度纪律」（`apply/reference.md:97-102`）禁的是**子任务树**，与 A1 的平级卡不同物 ⇒ 该引文不构成对「拆卡指引」的禁令，只对 B 档（子步骤/子任务树）有效。

### 4. 该记没记的连带面 / 该问没问的取舍

**该记没记**：① 安装器 golden 4 夹具 × 2 条钉住指针段 sha256，须重录且 `harness --check` 不在验收命令内（M9）；② `CHANGELOG.md` `[Unreleased]` 每批一行（`shared/closeout.md:40`；`:118` 触装配面的 feat/fix 批进步骤 7 前须确认已写）——§3 改动面清单未列；③ QUEUE 写通道（append-only）与该行升室判据（M7）；④ 后置三态落点（M8）；⑤ `docs/guide/quick-start.md` 在后置登记门扫描面内（m5）。

**该问没问**：① 证据 B 若真跑成立，`QUEUE.md:64` 升室判据首支是否已命中（升室 DR2 vs 仅并注）；② worktree 处方要不要连「账本怎么合回」一起给，还是干脆不给（C1）；③ A1 要不要承接 #110 的并行子步骤留痕（§2.4 说并入 A1，§2.1 文本清单没有，M6）；④ 档位声明（全档 / 轻档），否则 §4.1 独立复述的启用前提不自证（m4）。

## 丢弃的候选（不可达原因）

- 「A1 会破 `tests/test_project_wiring.py`」——实测该文件只断言指针段含 `atlas workflow plan` / `stack-profile.yaml` / `atlas report` / `§15` 子串 + 注入幂等 + 旧块迁移（`tests/test_project_wiring.py:50-57,60-99`），只增不改不破。
- 「A1 会破 `docs/map` 行数/符号锚」——`docs/map` 全量对 `agent-pointer` / `quick-start` / `QUEUE.md` 零命中（`docs/map/cli.md:26`、`index.md:47,60,99`、`atlas-map.html:231,463,650,657,660` 只到目录级）；锚扫描面只到 `docs/map`（`tests/test_map_anchors.py:212-216`）。
- 「A1 会破门册用例计数」——落刀不新增 `def test_`，`shared/gates.md` 的 `〔数:用例数.*〕` 不变；`tests/test_canonical_consistency.py::test_ledger_tokens_match_source` 无触发路径。
- 「RFC 稿会触发后置登记门红」——用 `_support/deferred.py:33-41` 的 `GATE_RE` + `_gate_hit:387-401`（剥代码/引用/注释、跳过围栏、同行 DEF 需账本真实 id，账本现存 22 个 id）逐行实测本 RFC：0 命中。
- 「`run` 不吃 `--tasks`，所以组不会塌」——实测 `run` 有 `--tasks`（`scripts/atlas_workflow.py:1381`）且 `cmd_run` 调 `cmd_plan`（`:1270`），该候选被否，改写为 M4 的触发路径。
- 「RFC §2.3 的『采纳仓重跑 `atlas init` / `install.py --update` 即刷新』不成立」——`install.py:807-829` 在装配流程中执行 `apply-wiring.py`，`--no-wiring` 才跳过；无反例。
