# REVIEW-20261221-01-a · RFC-20261221-01 独立评审（第一路）

> 轮次：**r1** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：目标设计文档 `proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md` + 该文档引用的仓内文件 + issue #110 原文
> 派工：与第二路逐字相同指令、互不可见；按 `proposals/KICKOFF-requirement-protocol.md` §4.1 先独立复述

---

## 独立复述

### 这份方案提议做什么

该 RFC 主张：拆卡能力（`plan --tasks` + 「依赖：」声明 + dispatch 依赖门）早已存在，缺的只是执行器常驻上下文里的入口与边界，因此做一次**零代码的快车道改动**——在 `patches/project-wiring/agent-pointer.md` 的开工行补 `[--requirement <落点>] [--tasks <清单文件>]`、写入三条硬边界（同一工作树一次只推进一张卡 / verify·finish 用具体卡号 / 清单定稿后再 plan）、一条反向提醒（小需求不硬拆）与一条 `atlas workflow status` 查状态指引，并在 `docs/guide/quick-start.md:145` 与 `duty-review/QUEUE.md:64-65` 同步。明确不做四件事：改派工单模板（A2）、plan 声明卡内子步骤依赖图（B，维持不立项）、把拆分单位正名为「需求 × 域」、在 `skills/atlas-apply` 加拆卡指引。验收口径是 `atlas_check --fast` + 指针段/一致性/地图锚单测子集全绿，行为面收益不宣称、落 `research/` 台账。文档同时对 issue #110 的诊断逐条纠正，并给出两条证伪条件。

### 按这份文档，现有系统如何工作

按该文档：`atlas workflow plan --unit <ID> [--paths ...]` 只建单卡，单卡模式遇到「依赖：」直接 `PlanError`；`--tasks` 清单每条 `- [ ]` 产一张 `<unit>-NN` 平级卡、依赖由条目正文解析并做环检测，dispatch 有依赖门，但 `--tasks` 只出现在人类面与契约面，执行器常驻上下文零命中。verify 恒传 `--staged`、finish 的 scope / 陈旧锚 / 结构新鲜度三道门使第二张卡一旦 `git add` 或留未暂存改动就让第一张卡判红，且三条 cause 全部扣预算；写链另有互斥锁，因此「当前唯一安全的并行单位是 worktree」。卡 id 是位置序号，重跑 plan 会全量重写 prd.md、只保留 status/created_at/paths，已发出的 dispatch.md 与卡静默分叉。verify / finish 只认精确卡号，按组号调用必然失败，逐卡下一步的机器面是 `atlas workflow status`。

## 审查范围

- scope_mode: proposal
- 实施就绪度：不在本次范围
- 过程披露：第一阶段只读了 `proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md` 一个文件，两段复述写完之后才读其余冻结输入。执行第二阶段时有一次全仓 `grep -- "--tasks" --include="*.md"` 命中了 `.../plans/plan-sess_*.md` 等**非冻结**会话计划文件的若干行；这些行**未被阅读、未作为任何判断的证据**，下文所有引用均来自冻结清单内的文件。
- 未运行 `atlas_check --fast`（可能写盘）；只只读复算了后置登记门（见 Q4）。

## 结论

**需重大调整**：A1 的落点与快车道定级站得住，但 §1.2 B 的现状断言与 §2.2 的证伪条件把「同树多卡」的风险方向判窄了一半（只写了会判红，漏了会**全绿放行**的验收污染），而这恰是仓内已在案观察行的升室判据；三条硬边界另有一处误导措辞、一处未验证出口、一处漏掉的命令。

## Findings

### Critical

**C1 · §1.2 B「同一工作树多卡并行互斥」只覆盖「审查后混入 ⇒ 判红」，漏掉「审查前混入 ⇒ 判据错配仍全绿」；§2.2 证伪条件 #1 因此是恒真/假绿判据**

- **问题描述**：文档断言同树多卡必然互斥（`scope_stale` / `review_worktree_stale` / `freshness_fail` 三条 cause 必出），并据此设计证伪条件 #1「两卡先后 `git add` → 读 attempts.jsonl → 出现任一条即判边界没写清」。实际上这三条只在**审查之后**混入时才出；**两卡改动都已暂存后再 verify** 时，审查候选取的是**整个暂存区**，卡 A 的审查范围会包含卡 B 的改动，而 finish 的封口门在「recorded == staged」时直接放行、新鲜度门明确「暂存面不入判据」——**三条 cause 一条不出，finish 全绿**，卡 A 的独立审查已经审了卡 B 的代码。证伪条件 #1 在这个更危险的路径上会读出「没出现红 cause ⇒ 边界写清了」，构成假绿通道。
- **证据链**（权威输入 → 缺陷结论）：
  1. `scripts/atlas_workflow.py:641-647`：`build_verify_review_cmd` 恒传 `--staged`，无卡级 paths 过滤；
  2. `scripts/atlas_review.py:326-348`：`staged_candidate` 用 `git diff --cached --raw` 取**全暂存区**作审查候选，只排除审查产物前缀；
  3. `_support/workflow_finish.py:148-177`：`_scope_matches` 整体摘要一致即 `True`（recorded == staged 时无 extra/missing/changed）；
  4. `_support/workflow_finish.py:705-709`（docstring 明写「暂存面（索引侧）不入判据」）、`:770-779`：无未暂存脏 + baseline ≡ HEAD ⇒ 新鲜度 PASS；
  5. `_support/workflow_finish.py` 全文无「staged ⊄ 卡 paths」判据（grep `paths` 仅命中脏面 helper）；
  6. `_support/workflow_progress.py:44-48`（docstring 自述「中性计数」）、`:314-328`：paths 内/外只做中性计数，不设门；
  7. `duty-review/QUEUE.md:47`（在案观察行，已于 2026-12-05 拍板「判不立项、观察行保留、零改动」）：已明记「`verify` 审整个暂存区、不按本卡 `paths` 过滤 ⇒ 审查**前**别的会话暂存的文件会被按本卡 AC 一并审（判据错配），审查后混入才被 finish 封口门按 extra 接住」，其升室判据① = 出现「paths 外暂存被按本卡 AC 审过」实证。
  ⇒ RFC 的现状断言与在案记录只对了一半；验收口径对该方向完全盲。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:36-50`（证据 B）、`:112`（证伪条件 #1）、`:100`（硬边界 1 的理由）；对照 `scripts/atlas_workflow.py:641-647`、`scripts/atlas_review.py:326-348`、`_support/workflow_finish.py:148-177,705-709,770-779`、`_support/workflow_progress.py:44-48`、`duty-review/QUEUE.md:47`。
- **修改建议**：① 证据 B 补一段「审查前混入」方向（上述 1–6 步为据），并把硬边界 1 的理由从「会互相判红」改为「会跨卡污染验收范围且门不拦」；② 证伪条件 #1 换成有区分度的观测：落刀后跑两卡场景，读 `atlas workflow progress --unit <ID>` 的「暂存 paths 内 / 外」计数（`_support/workflow_progress.py:44-48,439`）与 `review.json.review_scope.files` 是否含卡外路径，`expected_if_false` = 出现 paths 外计数 > 0 且未触发任何红 cause ⇒ 判「边界没写清」；③ 明确写「本 RFC 的证据是机制级（代码）证明，不是事故实证」，与 `duty-review/QUEUE.md:47`「无事故实证」口径对齐。
- **回退环**：决策本身（无资产回退，`shared/independent-review.md:15` 实例④）；首改 = RFC §1.2 B 与 §2.2。

### Major

**M1 · §1.3 纠正表两行判定过强，各漏一半**

- **问题描述**：行 1 把 #110 的主张改写成「契约没有『依赖声明 + 可并行派工』」并判**不成立**——#110 原文是「卡内子步骤 + 依赖声明 + 可并行派工」三件，RFC 只核了后两件（确实存在），漏掉的「卡内子步骤」在仓内**确实不存在**（plan 只产平级卡，无卡内子步骤表达），正确判定是「部分成立」。行 2 判「拆分粒度是需求 × 仓」**不成立**，只从 plan 侧论证（plan 不自动拆、`--paths` 是派工范围），未提 solution 层确有仓轴。
- **触发条件**：任何读者（评审 B、落刀执行器、后续 RFC）按 §1.3 表认定「契约层已齐备，B 无需立项」；而 §2.4 B 行给的理由是「门禁语义无法安全落地 + G1 不足」，两张表对同一主张口径不一致。
- **已检查的上游守卫**：§2.4 B 行本身不构成守卫（它否的是落地安全性，不是否「契约已有该表达」）；无机器门校验纠正表与 issue 原文的逐字对应。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:79-80`；对照 issue #110 正文 §1、`_support/workflow_plan.py:272-294,296-335`（只有平级卡/单卡）、`docs/guide/quick-start.md:186-193`（`atlas solution task create --requirement REQ-001 --apply` 只写成员 `.atlas/tasks`，成员各自 `atlas workflow plan`）。
- **修改建议**：行 1 改判「部分成立（依赖声明与可并行派工已在；卡内子步骤确无，见 §2.4 B）」；行 2 改判「部分成立（plan 侧不按仓拆；但跨仓层的仓轴在 `atlas solution task create`，见 quick-start:186-193）」。
- **回退环**：决策本身；首改 = RFC §1.3 表。

**M2 · 硬边界 1 把「每卡一个 worktree」写成安全出口，但该路径在案明记「未真跑验证」且是观察行升室判据**

- **问题描述**：文档写「真要并行就每卡一个 worktree」，并在 §1.2 B 断言「当前唯一安全的并行单位是 worktree」。仓内记录相反：worktree 并行跑 ≥2 卡的**账本合并对账未真跑验证**（`proposals/ANALYSIS-20261212-03-…md:78` 原文「在案状态是『未真跑验证』，不是『已出病案』」；`duty-review/QUEUE.md:47` ③同），且 `QUEUE.md:47` / `:64` 的升室判据都把「用 worktree 并行跑 ≥2 张 Atlas 卡」列为起决策行的触发。跨 worktree 时 `WriteLock` 按 root 各自加锁、不互斥（`scripts/atlas_workflow.py:1427`），`.atlas/tasks/` 账本与 `structure/_meta.json` baseline 的合并无机器面。
- **触发条件**：执行器照边界 1 在采纳仓开两个 worktree 各跑一张卡，各自 finish 归档后合并——账本/基线对账无判据可依。
- **已检查的上游守卫**：`ANALYSIS-20261212-03` 只判「不立项」（不构成禁令），`QUEUE.md:47/64` 的升室判据是观察室纪律、无机器门；RFC 未引用任何一条来限定该出口。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:50,100`；对照 `proposals/ANALYSIS-20261212-03-…md:78`、`duty-review/QUEUE.md:47,64`、`scripts/atlas_workflow.py:1424-1429`、`_support/workflow_finish.py:763-769`。
- **修改建议**：边界 1 改为「同树一次一张卡；worktree 并行属在案未验证路径（`ANALYSIS-20261212-03:78`），要用须先登记并按 `QUEUE.md:47/64` 升室判据报备」，并删掉「唯一安全的并行单位」这句断言。
- **回退环**：决策本身；首改 = RFC §1.2 B 末句与 §2.1 边界 1。

**M3 · 硬边界 2 的 `<ID>-NN` 措辞在单卡形态下不成立，照抄会打出 `no_task_card`**

- **问题描述**：边界 2 无条件写「verify / finish 用具体卡号 `<ID>-NN`，不用组号」，但其证据 D 自己限定的是「多卡下」。清单只有 1 项、或不用 `--tasks` 时，卡 id 就是 `<ID>`（不造单元素组），此时按边界字面传 `<ID>-01` 会被 verify / finish 判「任务卡不存在」。
- **触发条件**：单卡需求（`--tasks` 清单 1 项或不用 `--tasks`）+ 执行器照边界 2 字面拼卡号。
- **已检查的上游守卫**：`write_task_card` 不校验 id 形态；verify/finish 的精确匹配只 die（`no_task_card`，不扣预算、exit 2），不纠正写法；指针段无「用 status 打印的卡号」这一强制前置。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:101`；对照 `_support/workflow_plan.py:296-302,323-325`、`scripts/atlas_workflow.py:756-758,911-913`、`_support/workflow_progress.py:236-300`（`task_next_action` 逐卡回显 `--unit {uid}`）。
- **修改建议**：边界 2 改为「verify / finish 的 `--unit` 用 `atlas workflow status` 打印出来的那个卡号（多卡时形如 `<ID>-NN`，单卡时就是 `<ID>`），不要用组号」。
- **回退环**：决策本身；首改 = RFC §2.1 边界 2。

**M4 · 三条硬边界漏掉 `atlas workflow run`：它每次隐式重跑 plan，不带 `--tasks` 时把多卡组重规划成单卡**

- **问题描述**：`run` 的第一步就是 `cmd_plan`（`scripts/atlas_workflow.py:1268-1272`），并自带 `--requirement` / `--tasks` / `--prune-orphans` 参数（`:1378-1391`）。在多卡组上跑 `run --unit <ID>`（不带 `--tasks`）会把该单元重规划成**单卡 `<ID>`**：新建/覆写 `.atlas/tasks/<ID>/`，`<ID>-NN` 变成孤儿且默认只报告不删，随后 dispatch/verify/finish 全部落到新单卡上——已发出的 `<ID>-NN` 派工单与新卡分叉，而硬边界 3 只禁「在途改条目顺序与增删」，管不到「在途换一条命令」。`run` 在 quick-start / RUNBOOK / rings / shared / skills / patches 全无记载，执行器可经 `--help` 发现。
- **触发条件**：多卡组建好后，执行器用 `atlas workflow run --unit <ID>` 续跑（run 的 help 自述「串联闭环」）。
- **已检查的上游守卫**：`_prune_orphan_cards` 只 WARN 不删（`scripts/atlas_workflow.py:142-161`）；`write_task_card` 的 WARN 只覆盖非 todo 卡的 title/depends_on 变化（`_support/workflow_plan.py:1454-1459`），新建单卡不触发任何提示；A1 三条边界未提 `run`。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:100-102`；对照 `scripts/atlas_workflow.py:1259-1305,1378-1391,142-161`、`_support/workflow_plan.py:296-335`。
- **修改建议**：边界 3 补一句「多卡组不要用 `atlas workflow run`（每次隐式重跑 plan；不带 `--tasks` 会把组塌成单卡 `<ID>`，`<ID>-NN` 变孤儿）」，或直接写「逐卡推进只用 dispatch / verify / finish 三条命令」。
- **回退环**：决策本身；首改 = RFC §2.1 边界 3。

**M5 · #110 与观察室升室判据的关系未判；且并注行是慢车道、A1 是快车道，车道冲突未处理**

- **问题描述**：RFC 只判了 `ANALYSIS-20261212-03` 的 G1（不构成重开判据），没有判 `duty-review/QUEUE.md:47` / `:64` 的**升室判据①「出现『paths 外暂存被按本卡 AC 审过』实证」**——而 C1 表明 RFC 自己的证据 B 正是该机制（代码级）。同时 `QUEUE.md:64` 的拟走车道是【慢车道：门禁/契约面（执行层 workflow + 账本）】，A1 是快车道提示面改动，RFC 未处理这一冲突，也未按 `duty-review/README.md:50-51` 说明并注后的车道口径。
- **触发条件**：落刀时把 #110 当「第 2 个信号」并注进 `QUEUE.md:64-65`，而该行的升室判据① 若被认定已由证据 B 满足，正确处置是「按 DR2 起决策行（慢车道）」，不是快车道提示面 RFC。
- **已检查的上游守卫**：`duty-review/README.md:50-51` 只规定必填字段与车道标注规则，不判升室；`QUEUE.md:47` 已于 2026-12-05 拍板「观察行保留、零改动」，不构成对本次并注的自动放行。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:95,129,137`；对照 `duty-review/QUEUE.md:47,64-65`、`duty-review/README.md:50-51`、`proposals/ANALYSIS-20261212-03-…md:78,89`。
- **修改建议**：§2.4 或 §4.5 加一段「升室判据评估」：写明证据 B 是机制级证明、#110 未提供事故实证（`QUEUE.md:47` 现状「无事故实证」），故**不**满足升室判据①；并注明并注行是慢车道、A1 是快车道，二者不互相替代（A1 不解决该行的账本合并对账问题）。
- **回退环**：决策本身；首改 = RFC §2.4 / §4.5 与 `duty-review/QUEUE.md` 并注行。

**M6 · 改指针段落入用户确认门（停手签名），RFC 未登记该义务**

- **问题描述**：`shared/gates.md:137` 登记的用户确认门写明「改 `AGENTS.md` 指针段或装配接线 ⇒ 先取确认」，且「不设机器判据」；`shared/global-rules.md` §18 停手条款同（命中即停并取用户确认，不得自行代签）。RFC 的改动面清单与验证步骤都没有这条义务。
- **触发条件**：落刀轮执行器按 §3 清单直接改 `patches/project-wiring/agent-pointer.md`（源包侧的指针段正本，改动会下发到所有采纳仓的 `AGENTS.md`）。
- **已检查的上游守卫**：`shared/gates.md:137` 自述「不设机器判据」；`proposals/README.md:55` 的快车道白名单只管车道与 Tier A 回归，不含确认门。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:118-122,135-141`；对照 `shared/gates.md:137`、`shared/global-rules.md` §18。
- **修改建议**：§3 改动面清单加一条「落刀前置：指针段属 §7 停手签名面，须先取用户确认（`shared/gates.md:137`）」。
- **回退环**：决策本身；首改 = RFC §3。

**M7 · §2.4「域切点正名不做」依据①与代码不符**

- **问题描述**：文档写「域→文件只有反向映射（`scripts/refresh_structure.py:422-434`），plan 侧不消费，正向推导不存在」。实际 `_meta.json.domains[]` 条目**必带非空 `globs`**（校验即 die），并被落盘成 `.atlas/spec/structure/domains/<id>.md` 的 `paths:` front-matter——这就是声明式的域→路径模式正向映射；缺的只是 plan 侧不消费与无文件级枚举。
- **触发条件**：后续任何「域切点」提案据此认为「正向推导不存在」而不去看 `domains[].globs`。
- **已检查的上游守卫**：无机器门校验提案正文与代码的一致性；RFC 自身其余依据（②③④）不覆盖该断言。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:130`；对照 `scripts/refresh_structure.py:107-116`（`domains[]` 需 id + 非空 globs）、`:254-256` 与 `:278`（globs → `domains/<id>.md` 的 `paths:`）、`:422-437`（`domain_of` 消费 globs/api_paths）、`apply/reference.md:116`。
- **修改建议**：依据①改为「`domains[].globs` 是声明式正向映射（`refresh_structure.py:107-116,254-256`），但 plan 侧不消费、无文件级枚举，故不能直接当拆卡轴」。
- **回退环**：决策本身；首改 = RFC §2.4 域切点行。

### Minor

- **m1 · `--tasks` 出现处列举不全**：「只出现在人类面与契约面」列了三处，漏 `docs/guide/changelog.md:190,193` 与 `DESIGN.md:688,692`。实质结论（指针段 + `skills/` 零命中，已核）成立。位置：`proposals/RFC-20261221-01-…md:34`。建议：改为「至少出现在…，执行器常驻上下文零命中」。回退环：决策本身。
- **m2 · §2.4 B 依据②引文错配**：`RFC-20261128-01-batch3-…md:7` 是「本批不可越」的批次边界（仍不做：机器切片提案），不是 B 的立项判据；「机器切片提案归执行层后续批次」「机器只能提案，不能自动决定验收边界」两句只出自 `rings/facts/reference.md:614`。位置：`proposals/RFC-20261221-01-…md:129`。建议：依据②只留 `rings/facts/reference.md:614`，batch3:7 降为背景。回退环：决策本身。
- **m3 · §5 顺带发现 1 的「五节」不准**：`dispatch.md` 还追加「## 6. 召回校准（advisory）」（`_support/workflow_dispatch.py:174` + `_support/recall.py:507-508`）。其核心断言（全文 199 行无 `apply` 指令）已核成立。位置：`proposals/RFC-20261221-01-…md:174`。建议：改为「§1–§6，无 `apply` 指令」。回退环：决策本身。
- **m4 · 证据 B 行号/口径两处小偏**：`_support/workflow_finish.py:703-720` 标为 `check_structure_freshness`，实为 `_worktree_dirty_paths`（脏面计算），函数在 `:722` 起；「只要有未暂存改动即 `freshness_fail`」未提豁免面（`clean_exempt_prefixes` + `structure.local_dirty_paths`，`:754,770-779`）。位置：`proposals/RFC-20261221-01-…md:43-45`。回退环：决策本身。
- **m5 · 证据 C「静默分叉，无门发现」措辞过宽**：`_support/workflow_plan.py:1454-1459` 对非 todo 卡的 title/depends_on 改写有 stderr WARN；真正静默的是 acs / affected_domains 改写与 todo 卡。位置：`proposals/RFC-20261221-01-…md:63`。建议：限定为「无门；WARN 仅覆盖非 todo 卡的标题与依赖」。回退环：决策本身。
- **m6 · 反向提醒「N 次结构刷新」不必然**：finish 不提交，HEAD 不动时一次刷新即可（`_support/workflow_finish.py:763-769` 只在 baseline 落后 HEAD 时 FAIL）。位置：`proposals/RFC-20261221-01-…md:104`。建议：改为「每提交一次后才需再刷新」。回退环：决策本身。
- **m7 · `plan --paths` 会把同一 paths 写进组内每张卡**：`scripts/atlas_workflow.py:302-304` 对 `tasks` 逐卡赋同一 `paths`；按卡给范围只能在 dispatch 侧传 `--paths`。A1 开工行未提示。位置：`proposals/RFC-20261221-01-…md:95`。建议：开工行加一句「多卡时 `--paths` 对全组生效，按卡范围在 dispatch 传」。回退环：决策本身。
- **m8 · §2.4 四条「不做」未声明账本三态归属**：AGENTS.md 硬规则要求「现在不做 / 登记后置 / 明确不做」三选一；RFC 给了处置与依据但没写 B 属观察（`QUEUE.md:64-65`）、A2/域切点/atlas-apply 属 dropped 还是不入账。后置登记门实测绿（见 Q4），故仅为纪律完整性。位置：`proposals/RFC-20261221-01-…md:126-131`。回退环：决策本身。

## 四个问题的逐条回答

**Q1 · §1.3 对 #110 的纠正是否逐条站得住**（表实为五行）

| # | issue 主张 | RFC 判定 | 我的判定 | 依据 |
|---|---|---|---|---|
| 1 | 契约没有「依赖声明 + 可并行派工」 | 不成立 | **部分成立** | 后两件确在：`_support/workflow_plan.py:272-294`、`scripts/atlas_workflow.py:382-385`、`DESIGN.md:688` D221；但 issue 原文含「卡内子步骤」，该件确实不存在（`workflow_plan.py:272-335` 只有平级卡/单卡两种形态） |
| 2 | 拆分粒度是「需求 × 仓」 | 不成立 | **部分成立** | plan 侧成立（`workflow_plan.py:239-241`；`--paths` 是派工范围，`scripts/atlas_workflow.py:302-304,397`）；但跨仓层有仓轴：`docs/guide/quick-start.md:186-193`（`atlas solution task create … --apply` 只写成员 `.atlas/tasks`，成员各自 plan） |
| 3 | 应正名为「需求 × 域」 | 前提缺口在别处 | **成立（但理由要改）** | plan 侧不消费域 ✓；`affected_domains` 两套来源 ✓（`workflow_plan.py:361-368` vs `apply/reference.md:116`）；但「域→文件只有反向映射」不成立（见 M7，`refresh_structure.py:107-116,254-256`） |
| 4 | 执行器未被指引并行 | 成立 | **成立** | `patches/project-wiring/agent-pointer.md:15` 无 `--tasks`；`skills/` 与 `patches/` 全仓 `--tasks` 零命中（已核） |
| 5 | 并行只能靠即兴子 agent、Atlas 不留痕 | 成立，根因不止提示面 | **成立，且根因比文档写的更重** | 证据 B 的判红方向成立；漏了全绿污染方向（C1） |

**Q2 · A1 是否对症；三条硬边界是否足够且无多余**

- **对症性：成立。** 能力齐备（`--tasks` / 依赖门 / `status` 逐卡 next_action，`scripts/atlas_workflow.py:1136-1201`、`_support/workflow_progress.py:236-300`），缺口确在常驻上下文；三个落点都在快车道白名单内（`proposals/README.md:55`），且 §4 已附该行要求的 Tier A 回归；零代码规避了「平台夹具 / 地图锚 / 门册用例计数」三层连撞（`tests/test_project_wiring.py:50-57` 只增不改不破；`docs/map` 对三个文件无行数锚，已核）。
- **不足**：漏 `atlas workflow run`（M4）；漏单卡 id 形态（M3）；把未验证的 worktree 路径写成安全出口（M2）；边界 1 的理由写窄了（C1）。
- **误导**：边界 2 的 `<ID>-NN` 无条件写法（M3）；边界 1 的「唯一安全的并行单位是 worktree」（M2）。
- **多余**：无。三条都对应一个真实失效模式，删任何一条都会留下缺口。
- **额外提示**：三条边界统一写成「缺一即是把执行器推进扣预算的门」，但 C1 表明最重的后果是「审错范围仍全绿」，措辞应按 C1 改。

**Q3 · §2.4 四条「不做」的依据；B 与 §12.9 / ANALYSIS 的一致性；#110 够不够格重开**

- **A2 不做：成立。** 「进入下一任务」确在 `_support/workflow_dispatch.py:136`，§5 标题与 verify 指令被 `tests/test_atlas_workflow.py:302-306` 钉住，行数锚在 `docs/map/atlas-map.html:529`（199 行，已核）；`shared/global-rules.md:163`（§18 归属：实现期新假设落任务卡 Plan / dispatch.md，不另建台账）支持「留痕位已存在」。
- **域切点正名不做：结论成立，依据①须改**（M7）。依据②③④均核实：`workflow_plan.py:361-368` vs `apply/reference.md:116` 两套来源；`proposals/RFC-20261128-01-requirement-as-change-package.md:199`「按域物理嵌套需求：否决」；`rings/facts/reference.md:559`「多对多非树 + base 扁平」。
- **不写 atlas-apply skill：成立。** `apply/reference.md:98-103` 四条粒度纪律原文核实（含「不得用子任务树——否则评审被任务生命周期重新串行化」）。
- **B 维持不立项：结论成立，但依据②有跨层套用。** `ANALYSIS-20261212-03:14,78` 原文核实（「Atlas 没有『用 worktree 并行跑 ≥2 张卡』的真实病案，按不预立原则不立 RFC」；G1 = 真实任务 n≥3 或成本份额 >5%，`skills/atlas-ablate/SKILL.md:243`）。`rings/facts/reference.md:614` 原文核实，但 §12.9 整节讲的是**需求级切片**（「机器切片提案归执行层后续批次…验收边界仍须人侧确认」），B 是**卡内**表达、且 RFC 自己写「AC 与门禁仍挂整卡」，不触碰需求级验收边界 ⇒ 用 :614 否 B 属跨层套用；同节 `:610`「只是开发工作量大 ⇒ 继续拆任务卡，不拆需求」反而是 B 的**正向同向**依据。
- **#110 够不够格构成重开判据：不够格，RFC 判断成立。** n 一支不过（1 例 < 3）；形态一支不过（#110 是单卡内子模块并行，不是 `:78` 点名缺的「worktree 并行跑 ≥2 卡」）。但 RFC 只驳了 n 一支，未处理 G1 的**成本份额 >5%** 一支（串行实现的时间/ token 份额未估）。作 `ANALYSIS-20261212-03:89` §7 修订面②（「G1 判定是否漏了多 Agent 工作台行已有 ≥2 次同类信号」）的补证材料是恰当定位，建议补一句它与 `QUEUE.md:47`② 在案形态同源（单工作树多执行体共用暂存面）。

**Q4 · 该记没记的连带面 / 该问没问的取舍**

- **该记没记**：
  1. 用户确认门义务（`shared/gates.md:137`、`global-rules.md` §18）——M6；
  2. `QUEUE.md:47` / `:64` 升室判据评估与快/慢车道冲突——M5；
  3. 账本三态归属（AGENTS.md 三态硬规则）——m8；
  4. 「落刀不得新增 `def test_`」应显式写明（否则撞平台夹具 / 地图锚 / 门册计数三层）；RFC 目前只写「无」，建议升为一句禁令。
- **已核不成立的连带担忧（不必写进 RFC）**：后置登记门实测绿——只读复算 `_support/deferred.py:scan_added('.')`（等价于 `scripts/atlas_check.py:954-986` 的判据）返回 `state=ok`、零命中；`docs/map` 对 `agent-pointer.md` / `quick-start.md` / `QUEUE.md` 无行数锚（grep 零命中）；`proposals/` 在 `atlas_check.py` 中只被后置门扫措辞（`:958`），无结构门。
- **该问没问**：
  1. 证据 B 是否已满足 `QUEUE.md:47` 升室判据①（若满足 ⇒ 慢车道决策行，而非快车道 RFC）；
  2. 是否把「审查前混入 ⇒ 判据错配仍全绿」写成边界 1 的主理由（现理由只写「会判红」）；
  3. §5 两处文档失真同批修还是另立——RFC 说「交评审定」但没给判据（建议：与 A1 同批修 `RUNBOOK.md:53`，`DESIGN.md:692` 的 `rings/prd/` 死引用按 D225 决策行原样保留或加注，避免改决策行）；
  4. G1 的「成本份额 >5%」一支是否要估（哪怕记「未估，不构成」）。
- **§5 两条顺带发现的核实**：发现 1 核心断言成立（`RUNBOOK.md:53` 确有该句、`_support/workflow_dispatch.py` 全文无 `apply`），仅「五节」不准（m3）；发现 2 完全成立（`DESIGN.md:692` D225 改动面确写 `rings/prd/reference.md` §12.3，`rings/` 现只有 `e2e/facts/structure`，该条款实际在 `rings/facts/reference.md:538`）。

## 丢弃的候选（不可达原因）

- 「§4.5 留出验证不适用 / §2.3 T3 不适用」判错：已核 `duty-review/README.md:35`（单案修复三态）与 `proposals/RFC-20261204-02-…md:165-189`（T3 触发判据 = `validators/` 或 `_gate_preconditions` 新增必填前置），本 RFC 均不触，无可触发路径。
- 「落刀会撞地图行数锚 / 门册用例计数 / 平台夹具三层」：`docs/map` 对三个目标文件零锚、RFC 声明零新增 `def test_`，三层判据均不可达。
- 「AGENTS.md 后置登记门会红」：只读复算扫描器 `state=ok`、hits 为空，不可达。
- 「§4 的 `atlas eval host` 命令形态可能不对」：属实施就绪度，不在本次范围。
- 「`atlas_workflow.py:1424-1429` 的 WriteLock 覆盖清单漏 `status` / `progress`」：这两个子命令是只读面，不入锁是设计而非缺陷，无影响路径。
