# REVIEW-20261221-01-r2 · RFC-20261221-01 单评复核（r2）

> 轮次：**r2** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> **本轮性质：单评复核（未双评）**——提案方主动降档，见 RFC §7
> 冻结输入：r2 提案 + r1 两份原始意见 + r1 合流单 + 仓内被引用文件 + issue #110 原文
> 派工：按 `KICKOFF-requirement-protocol.md` §4 降级单评；独立复述属自选加固（不援引 §4.1）

---

## 独立复述

### 这份方案提议做什么

本 RFC 的目标是：把执行层**已经存在但提示面没交给执行器**的 `--tasks` 拆卡能力，接到执行器常驻上下文里，并在同一处把「什么时候不能并行」的边界写死。范围是**零代码改动**，只改三个提示面文本（`patches/project-wiring/agent-pointer.md` 开工行 + 三条硬边界 + 留痕指引 / 反向提醒 / 范围提醒 / status 指引；`docs/guide/quick-start.md:145` 人类面同句；`duty-review/QUEUE.md` 并注 #110 为第 2 个信号），附带 golden 重录、CHANGELOG、QUEUE 走 append 写通道、落刀前取用户确认门。关键选择是三条硬边界：同一工作树一次只推进一张卡；verify / finish 的 `--unit` 用 `atlas workflow status` 打印的卡 id（dispatch / run 可用组号）；清单定稿后再 plan 且重跑必须仍带同一份 `--tasks`——并明确**不给 worktree 处方**。明确不做的是：A2（改派工单模板 §5）、B（plan 声明卡内子步骤 + 依赖图）、「需求 × 域」正名、在 `skills/atlas-apply/SKILL.md` 加拆卡指引。

### 按这份文档，现有系统如何工作

按该文档描述：拆卡能力齐备——`plan --tasks` 每条 `- [ ]` 产一张 `<unit>-NN` 平级卡、`depends_on` 由「依赖：」行解析并做环检测、dispatch 有依赖门，但默认单卡模式遇「依赖：」直接 raise，且 `--tasks` 在指针段与 `skills/` 零命中。门禁作用域是**暂存区全集**：`build_verify_review_cmd` 恒传 `--staged`，审查候选取全暂存区、无卡级 paths 过滤；finish 的封口门在 `recorded == staged` 时走快速路径放行，新鲜度门判据不含暂存面。因此同工作树多卡并行有两个方向：审查后混入 ⇒ `scope_stale` / `review_worktree_stale` / `freshness_fail` 三条 charged cause 判红扣预算；审查前混入（两卡都已 `git add` 后再 verify）⇒ 卡 A 的独立审查候选含卡 B 改动，且三条 cause 一条不出、全绿收口。卡 id 是位置序号，重跑 plan 会全量重写 `prd.md`（`acs` / `affected_domains` / 正文改写无提示，缩组只报告不删），而 `atlas workflow run` 第一步就隐式重跑 plan，不带 `--tasks` 时恒塌成单卡 `<ID>`、原 `-NN` 落入孤儿集。域侧 `domains[].globs` 只是声明式正向映射，plan 侧不消费、无文件级枚举，卡侧 `affected_domains` 由 AC 反推，与 `_meta.json.domains` 两套来源，仅有 dispatch 侧 WARN 级对账。worktree 的账本合并对账在案为「未真跑验证 / 未决」（一卡一份按 git 合并 vs 共享一份走 append 通道，两路矛盾）。

## 审查范围

- scope_mode: proposal
- 实施就绪度：不在本次范围
- 本轮性质：r2 单评复核（未双评）
- 过程披露：第一阶段只读 `proposals/RFC-20261221-01-…md` 一个文件，两段复述写完之后才读 r1 两份意见、合流单与仓内文件；未运行 `atlas_check` / `pytest`（可能写盘），仅只读复算了后置登记扫描器（`_support/deferred.py:scan_added('.')` → `state=ok, hits=0`，与 r2 §4 自述一致）与 `shasum`（`agent-pointer.md` = `b3bc8830…`，与 4 个 golden 一致）。

## 结论

**需小修**：A1 的落点、三条硬边界的骨架、r1 两条 Critical 的正文修订都真修好了（逐条核实成立），但 §2.2 第三条把「升室判据①」的触发接到了**反方向**（Critical，一处改写可修），另有 6 条 Major 属依据 / 口径 / 新增文本与代码脱节，须在落刀前补；不动 A1 与三条硬边界本身。

## r1 findings 处置逐条核对

| r1 项 | 处置 | 证据（实核） |
|---|---|---|
| **D1 / B-C1**（worktree 被写成已验证安全单位） | **已修好** | r2:70「Atlas 当前没有已验证的并行单位」；:130 硬边界 1 删处方；:164 B① 改「未决前置」。对照 `proposals/ANALYSIS-20261212-03-…md:78`（未真跑验证）、`:81`（两路矛盾需病案）、`duty-review/QUEUE.md:64` |
| **S1 / A-C1**（漏「审查前混入 ⇒ 全绿污染」+ 证伪条件 #1 恒真） | **正文已修好，替换的证伪条件修出新问题** | B-2 四条代码锚点逐条成立：`scripts/atlas_review.py:326-348`（`staged_candidate` 全暂存区、只排审查产物）、`:760`（`reviewed = _staged_paths(root)` 无卡级过滤）、`:766`（`--staged ⇒ hash_source="index"`）、`_support/workflow_finish.py:148-177`（`hash_source=="index"` 且摘要一致即 `return True`）、`:707`（暂存面不入新鲜度判据）。但 §2.2 第一条的观测命令按字面执行拿不到判据 ⇒ 见 **M1** |
| **D2**（`<ID>-NN` 绝对化 / 「不用组号」过宽） | **已修好** | r2:131 + 证据 D；`_support/workflow_plan.py:297`（单条目清单卡身份仍是 `<unit>`）、`:323`、`scripts/atlas_workflow.py:758`（`no_task_card`）、`:911-913`、`:363-374`（dispatch 组回落）、`:1281-1286`（run 落到实际卡）、`:1198`（status 打「下一步」） |
| **D3**（漏 `run` 隐式重跑 plan） | **已修好** | r2:96-103 证据 E 全链成立：`scripts/atlas_workflow.py:1270`（`rc = cmd_plan(sub_args, root)`）、`:1378-1381`、`_support/workflow_plan.py:238-241`、`:248`（无 `--requirement` 时 `req_text = f"需求工作单元 {args.unit}"` ⇒ 确实新建单卡）、`scripts/atlas_workflow.py:113-160`（孤儿只报告） |
| **D4**（域两处断言与代码不符） | **已修好** | `scripts/refresh_structure.py:110-111`（域条目需 id + 非空 globs）、`:252-256`（`render_domain` 写 `paths:` front-matter）、`_support/recall.py:437-441`（`domain_path_conflict` / `declared_domain_unmapped`）、`:508`（落派工单 §6）——r2:111 / :165 两处改写与代码一致 |
| **D5**（§1.3 行 1 删词判「不成立」） | **已修好** | r2:109 判「部分成立」并明写「卡内子步骤表达确无」；与 issue #110 §1 原文逐字对得上 |
| **D6**（证据 C「静默分叉」过宽） | **已修好，但引出新问题** | `_support/workflow_plan.py:1425-1426`（prd 全量重写）、`:1420-1422`（`requirement_root` 保留）、`:1454-1459`（WARN 仅覆盖非 todo 卡的 title/depends_on，且在 prd 写盘之后）、`scripts/atlas_workflow.py:100-160`（孤儿守卫）——r2:74-83 表述准确；但「缩组有孤儿保护」把保护面写宽了 ⇒ **M3** |
| **D7**（升室判据未判 + 车道冲突 + 写通道） | **部分修好，且修出 Critical** | §4.5「升室判据评估」判断正确（机制级 ≠ 事故实证，`QUEUE.md:47` 现状「无事故实证」）；§3 写通道与车道口径正确。但 §2.2 第三条把升室触发接到反方向 ⇒ **C1** |
| **D8**（四条「不做」缺后置三态） | **未修好** | r2:181 只覆盖 A2 / 域切点 / atlas-apply / B，**漏 §5 两处文档失真**；且「本 RFC 轮不写 `.atlas/deferred.json`…待维护者拍板」= AGENTS.md 硬规则明写不存在的第四态 ⇒ **M5** |
| **S2**（改指针段属用户确认门） | **已修好** | r2:179；`shared/gates.md:137` 逐字核实（末列「不设机器判据」） |
| **S3**（A2 依据②说并入 A1 但 §2.1 没接） | **已修好，但修出新问题** | r2:134 留痕指引已加；`shared/global-rules.md:163` 逐字核实。但落点指向机器全量重写面 ⇒ **M2** |
| **S4**（golden 漏记） | **已修好** | r2:176 / :195；4 夹具 × 2 条 `agent-pointer` sha256 逐条核实 = `b3bc8830…`（与实测文件摘要一致）；`tests/test_installer_golden.py:4` 逐字核实 |
| **D9**（`:703-720` 标签错） | **已修好，但新引用仍偏** | r2:47-49 标签已正（`_worktree_dirty_paths` @:703、`check_structure_freshness` @:722）；但新增的豁免面引用 `:754,770-779` 偏移（实际 `:759` / `:780-786`）⇒ **m2**；且 §6 表漏列 D9 |
| **D10**（派工单小节数不准） | **修出新问题** | r2:219 写「只有 §1 / §2 / §3 / §5 四节（无 §4）」，与 `_support/workflow_context.py:365`（`## 4. 最小结构上下文`，经 `workflow_dispatch.py:122` 插入）冲突 ⇒ **M4**；§6 表漏列 D10 |
| **S5–S13**（9 条 Minor） | **8 条已修好，1 条修出新问题** | S5（r2:36 五处列举逐条核实，含 `docs/guide/changelog.md:190,193` / `DESIGN.md:688,692`；`skills/`+`patches/` 全仓 `--tasks` 实测 0 命中）✓；S6（r2:164 batch3:7 降背景，`RFC-20261128-01-batch3-…md:7` 逐字核实）✓；S7（r2:136 + `_support/workflow_finish.py:763-769`）✓；S8（r2:138 + `scripts/atlas_workflow.py:301-304`）✓〔措辞见 **m5**〕；S9 **修出新问题**（`:48` 归属错 ⇒ **m3**）；S10（r2:6 + `KICKOFF-requirement-protocol.md:86` 全档判据）✓；S11（r2:172 + 只读复算 hits=0）✓；S12（r2:110）✓；S13（r2:178 + `duty-review/README.md` §3「车道标注只对建议推动变更的条目必填」）✓ |

## Findings

### Critical

**C1 · §2.2 第三条证伪条件把「三条红 cause」当成 `QUEUE.md:47/:64` 升室判据①的命中条件——方向接反了，且与本文档 §1.2 B-2 / §4.5 自相矛盾**

- **问题描述**：r2:148 写「`command`：真跑若出现 `scope_stale` / `review_worktree_stale` / `freshness_fail` 任一条；`expected_if_false`：同时命中 `duty-review/QUEUE.md:64` 升室判据首支（「paths 外暂存被按本卡 AC 审过」实证），须按该行升室（DR2）走决策行」。判据①要的是**审查范围被跨卡污染**的实证，而这三条红 cause 恰恰是「审查集**没有**覆盖那些路径」的证据：`scope_stale` 由 `_support/workflow_finish.py:357-359` 在 `_scope_matches` 失败时给出，失败原因之一 `extra = set(staged) - set(recorded)`（`:186`）正表示这些路径**不在**本卡实审记录里；`review_worktree_stale`（`:363-369`）是审查**后**工作树又变；`freshness_fail`（`:722-801`）是 baseline/脏面问题，与审查范围无关。真正满足判据①的形态是 r2 自己 §1.2 B-2 描述的那条：两卡都暂存后再 verify ⇒ `recorded == staged` ⇒ 封口门快速放行、新鲜度门不看暂存面 ⇒ **一条红 cause 都不出**。于是这条规则同时造成两个错误后果：① 一次普通的 B-1 撞门会被判成「升室判据①命中」，据此起 DR2 决策行——下游决策产出建立在一条不存在的实证上；② 真正命中判据①的全绿污染方向，这条条件永远不触发。r2:66 与 r2:213 已正确写明该判据的方向（§1.2 B-2 末句「该形态正是 `QUEUE.md:47` 升室判据①」、§4.5「不满足升室判据首支」），与 §2.2 第三条直接打架。
- **证据链**：① 权威输入 = `duty-review/QUEUE.md:47` 与 `:64` 升室判据首支，原文「出现『paths 外暂存被按本卡 AC 审过』实证」；② r2 §1.2 B-2（r2:56-66）+ 代码链（`scripts/atlas_review.py:326-348,760,766`；`_support/workflow_finish.py:148-177,707`）证明该形态**不出**任何红 cause；③ `_support/workflow_finish.py:186` 的 `extra` 语义证明出 `scope_stale` 时那些路径未被本卡审过；④ r2:148 把 ① 与 ②/③ 相反的两个条件等同；⑤ 该条落在 §2.2「证伪条件」= 落刀后验收与升室路由的依据，r2:148 自己写「须按该行升室（DR2）走决策行，而非仅补字」⇒ 下游决策行会以假实证开立。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:148`（对照 `:66`、`:213`）；`duty-review/QUEUE.md:47,64`；`_support/workflow_finish.py:148-177,186,357-359,363-369,707,722-801`；`scripts/atlas_review.py:326-348,760,766`。
- **修改建议**：删掉「同时命中升室判据首支」这半句，改成方向正确的写法——「真跑若出现三条红 cause 任一条 ⇒ 只说明硬边界 1 被违反（B-1 方向），**不构成**判据①；判据①的命中条件是 §2.2 第一条观测到的『paths 外暂存进了本卡 `review_scope.files` 且 finish 全绿』，命中才按该行升室（DR2）」；同时把这条改成真正的 `{command, expected_if_false}` 形态（现写法 `command` 字段填的是结果不是命令）。
- **回退环**：无资产回退（对象是决策本身）；首改 = RFC §2.2 第三条。

### Major

**M1 · §2.2 第一条证伪条件的观测命令按字面执行拿不到判据，且该场景是测试者强制违反硬边界 1，结论「硬边界 1 没写清」恒真**

- **问题描述**：r2:146 让读者「跑一次两卡场景（两张卡都 `git add` 后再 verify），读 `atlas workflow progress --unit <ID>` 的『暂存 paths 内 / 外』计数」。两处与代码不符：① 两卡场景里 `<ID>` 是组号，`progress_snapshot` 对组号返回 `status="group"` 并只打印「请指定具体子任务卡」，**四格（含暂存 paths 内/外）根本不展开**（`scripts/atlas_workflow.py:1369` 的 argparse help 也自述「须精确 ID，组标识会列成员」）；② 卡未声明 `paths` 时 `_classify_staged` 直接把**全部暂存**计入 `outside`（`inside=[]`，note「任务卡未声明 paths，无法分内外」），而 `plan --paths` 是可选参数（`patches/project-wiring/agent-pointer.md:15` 写作 `[--paths <glob...>]`）⇒ 无 paths 声明时「paths 外计数 > 0」恒成立。叠加第三层：场景本身由测试者手工把两张卡都暂存（= 强制违反硬边界 1），其结果由机制决定（§1.2 B-2 已作代码级证明），因此无论指针段写没写清，判据都会得出同一结论——这是 r1 A-C1 所批「恒真判据」的同型复发，只是极性反了。副作用是它给出一条假绿读法：组号下没有「paths 外」这一行，读者若把「没打印」当「0」即判「边界写清了」。
- **触发条件**：落刀后按 §2.2 第一条执行验收；或两卡场景未给 `plan --paths`。
- **已检查的上游守卫**：`_support/workflow_progress.py:44-58`（`_classify_staged` 自述中性计数，不设门）、`:345-364`（组号分支）、`:433-441`（渲染）、`scripts/atlas_workflow.py:1204-1216`（`cmd_progress` 只收 `--unit`）——无任何一层会让组号展开四格或有 paths 兜底。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:146`；`_support/workflow_progress.py:44-58,345-364,433-441`；`scripts/atlas_workflow.py:1204-1216,1369`。
- **修改建议**：命令改为 `atlas workflow progress --unit <ID>-01`（精确卡 id，与 r2 自己的硬边界 2 一致），并加前置「两卡都带 `plan --paths`（否则 paths 内外无意义）」；把 `expected_if_false` 改成只判机制、不判措辞：「paths 外计数 > 0 且 `review_scope.files` 含卡外路径且 finish 全绿 ⇒ 机制确证（与 §1.2 B-2 一致），**不构成**对硬边界 1 措辞的判据」；措辞是否有效只由 §2.2 第二条（执行器是否改用 `--tasks`）判。
- **回退环**：无资产回退；首改 = RFC §2.2 第一条。

**M2 · §2.1 新增的「留痕指引」把落点指向两个机器全量重写面（任务卡 Plan / `dispatch.md`），而硬边界 3 自己要求重跑 `plan` ⇒ 留痕必被覆盖；§2.4 A2 的「不做」依据②随之失去支点**

- **问题描述**：r2:134 写「并行子步骤与依赖**记进任务卡 Plan / `dispatch.md`**（落点已存在，`shared/global-rules.md:163`）」。实际上：`prd.md` 由 `render_prd_markdown` 按固定模板渲染（只有 §1 背景 / §2 确认口径 / §3 变更范围，**没有 Plan 节**），`write_task_card` 每次 plan 都 `prd_path.write_text(prd_text)` 全量覆盖，只保留 `task.json` 的 status / created_at / paths / requirement_root；`dispatch.md` 每次 dispatch 由 `dispatch_file.write_text(ctx_text)` 全量重写（且 §1 内嵌 prd.md 全文）。r2 自己的 §1.2 C 已经写明「prd.md 全量重写」「`dispatch.md` 与卡的分叉无门核对」，§2.1 硬边界 3 又要求「重跑 `plan` / `run` 必须仍带同一份 `--tasks`」——两条叠加，#110 要的「Atlas 资产留痕、不可复现」这一诉求在落点被覆盖后等于没接。§2.4 A2 依据②（r2:163）正是拿这条指引当「不做 A2」的理由。
- **触发条件**：执行器按指引把并行子步骤写进 prd.md / dispatch.md → 下一次 `plan`（补 paths、改条目后重跑）或再 `dispatch` ⇒ 内容消失，且无 WARN（`:1454-1459` 的 WARN 只覆盖同 id 的 title/depends_on）。
- **已检查的上游守卫**：`write_task_card`（无正文保留分支）、`_orphan_guards`（只保护 dispatch.md / deferred.md / attempts.jsonl / work/ 不被删，不保护内容）、`shared/global-rules.md:163`（纪律面，自陈无机器门）。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:134,132,163`；`_support/workflow_plan.py:371-407`（模板无 Plan 节）、`:1425-1426`；`_support/workflow_dispatch.py:84-88,174-176`；`shared/global-rules.md:163`。
- **修改建议**：落点改到 plan/dispatch 不重写的面——任务卡 `work/` 或任务卡 `deferred.md`（append 面），或写明「记进 dispatch.md 且此后不再重跑 plan / dispatch」这一前提；若两者都不接受，把 §2.4 A2 依据②改回「本 RFC 不承接留痕，登记观察项」（r1 B-M6 给的第二选项）。
- **回退环**：无资产回退；首改 = RFC §2.1 留痕指引 + §2.4 A2 依据②。

**M3 · §1.2 C / §2.1 硬边界 3 把「缩组（删条目）」写成有孤儿保护因而可用，但删中间条目会重编号后续卡：在途卡的状态、`dispatch.md`、`attempts.jsonl` 留在旧目录变孤儿，新目录以 `todo` 重建，且 WARN 不响**

- **问题描述**：卡 id 是位置序号（`_support/workflow_plan.py:275-282` 的 `f"{unit}-{idx:02d}"`），`cmd_plan` 按 `t["id"]` 写目录（`scripts/atlas_workflow.py:313`）。清单 `[A,B,C]` 删掉 B ⇒ 新清单 `[A,C]` ⇒ C 的 id 从 `-03` 变 `-02`：新建 `.atlas/tasks/<ID>-02/`（`write_task_card` 读不到 prev ⇒ `status="todo"`、无 dispatch.md），旧 `-03`（在途、含 dispatch.md / attempts.jsonl）落入孤儿集被保护、只报告。`:1454-1459` 的 WARN 只在**同 id** 的 prev 非 todo 且 title/depends_on 变化时打，新 id 无 prev ⇒ 静默。依赖 token 是组内序号（`_resolve_depends_on:133-134` 把 `01` 解析成 `<unit>-01`），重编号同时让「依赖：01」改靶。r1 B-M5 断言「删有保护、插/重排才是无兜底面」——把「不删目录」误当成「不丢状态」，r2 沿用（r2:83、:132「缩组（删条目）有孤儿保护，只报告不删」）。硬边界 3 前半句「在途不插条目、不重排」其实已覆盖该风险，但紧随其后的这句读起来是许可。
- **触发条件**：多卡组在途时删掉清单中间条目后重跑 `plan`（哪怕带同一份 `--tasks`）。
- **已检查的上游守卫**：`_prune_orphan_cards`（`scripts/atlas_workflow.py:113-160`，只决定删不删，不迁移状态）、`write_task_card` 的 prev 保留逻辑（只按同 id 生效）、`load_tasks` 拓扑兜底（不校验 id 与条目位置的对应）。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:83,132`；`_support/workflow_plan.py:275-282,128-147,1413-1459`；`scripts/atlas_workflow.py:113-160,313`。
- **修改建议**：硬边界 3 收窄为「缩组只允许删**末尾**条目；删中间条目＝重编号，在途卡状态与派工单会与组脱钩（旧目录变孤儿、新目录以 todo 重建），在途一律不做」。
- **回退环**：无资产回退；首改 = RFC §1.2 C 末句 + §2.1 硬边界 3。

**M4 · §5 顺带发现 1 的「派工单模板只有 §1 / §2 / §3 / §5 四节（无 §4）」与代码不符——§4 由 `_support/workflow_context.py:365` 产出**

- **问题描述**：r2:219 断言派工单「无 §4」。实际 `render_specs`（`_support/workflow_context.py:359-365`）第一行就是 `## 4. 最小结构上下文（按改动路径自动注入）`，经 `_support/workflow_dispatch.py:122` 插在 §3 与 §5 之间；派工单实为 §1–§6。r1 A-m3 给的修法（「改为 §1–§6」）是对的，r1 B-m1（「模板只有 §1/§2/§3/§5，无 §4」）只 grep 了 `workflow_dispatch.py` 内的字面标题，r2 采信了后者并把它写进正文，§6 表又声称 D10 已修。这是本轮新引入的事实错误（与 r1 判为「必须改，非措辞问题」的 5 条同类）。
- **触发条件**：任何后续提案按 §5 认定派工单无 §4（例如想改 §4 时以为不存在）。
- **已检查的上游守卫**：`tests/test_atlas_workflow.py:302-306` 只钉 §5 标题与 verify 指令，不钉小节全集；无机器门核 RFC 引文。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:219`；`_support/workflow_context.py:359-365`；`_support/workflow_dispatch.py:81,92,105,122,127,174`；`_support/recall.py:508`。
- **修改建议**：改为「模板 §1 / §2 / §3 / §5 四节 + `render_specs` 产出的 §4 最小结构上下文（`workflow_context.py:365`）+ 派工时 `recall.py:508` 追加的 §6，全文无 `apply` 指令」（核心断言「199 行内无 `apply`」已核实成立）。
- **回退环**：无资产回退；首改 = RFC §5 第 1 条 + §6 补 D10 行。

**M5 · §3「后置三态归属」把账本登记推给「落刀批 + 待维护者拍板」= AGENTS.md 硬规则明写不存在的第四态，且漏掉 §5 两处「本 RFC 不做」**

- **问题描述**：AGENTS.md「后置三态（硬）」写「现在不做、以后再做」只能三选一，**明确不做 = `status=dropped` + `reason`，条目保留在账本中**，并明写「没有第四态」。r2:181 一面判 A2 / 域切点正名 / atlas-apply = **明确不做**，一面写「本 RFC 轮不写 `.atlas/deferred.json`；是否按 r1 B-M8 建议落账…属落刀批动作，待维护者拍板」——「已判明确不做但不入账、且入不入账待定」既不是现在做、也不是登记后置、也不是（账本内的）明确不做。§5 的两处文档失真（r2:222「两处均本 RFC 不做」）连三态归属段都没进，而 r1 B-M8 明确把 §5 两处列在缺口里。机器门不会拦：后置登记门只扫措辞（实测 `state=ok, hits=0`）。
- **触发条件**：收口按 `shared/closeout.md` 步骤 13「清账」时，四条不做 + §5 两处无账可清；后续会话读 RFC 只看到「不做」看不到触发器 / 重开判据。
- **已检查的上游守卫**：`_support/deferred.py:33-41`（`GATE_RE` 只咬措辞）、`scripts/atlas_check.py:954-986`（后置登记门）、`scripts/atlas_defer.py report --unregistered`（只 WARN）；`.atlas/deferred.json` 实存（20 KB），落账通道可用。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:181,222`；`AGENTS.md`（后置三态）；`shared/closeout.md` 步骤 13。
- **修改建议**：二选一并写死：① 本轮就落账（B = open + `trigger.event`；A2 / 域切点 / atlas-apply / §5 两处 = `dropped` + `reason`），或 ② 明确写「本 RFC 轮不落账」并把这一条本身登记为 open 后置项（带 trigger），不留「待拍板」这一档。§5 两处至少给 dropped + reason。
- **回退环**：implement（落刀批账本登记）+ 无资产回退（RFC §3 / §5）。

**M6 · §7 的单评复核缺降级前提与 U1 拍板留痕；并按 §4.1 派了独立复述，而 §4.1 在单评下不启用**

- **问题描述**：r2:3 / :248 走单评复核，理由写「`KICKOFF-requirement-protocol.md` §4 降级路径要求不伪装双评」。但该降级路径的前提是「**无并行子 agent 环境**时」（`KICKOFF:82`），而 r1 实际跑出了两份独立评审（`proposals/REVIEW-20261221-01-{a,b}-…md` 俱在），说明并行环境存在；合流单 §5 已把「r2 是否重新派双评」列为 **U1 维护者裁决项**（附成本估算与三个选项），r2 头部与 §6/§7 均无 U1–U5 的拍板记录（协议默认是「作者补充文档后进入 rN+1，生成新哈希并重新派工」，`KICKOFF:57`）。另：§4.1（独立复述）明写「同时满足以下三条才启用：…③实际使用并行双评审。轻档单评、无并行环境降级单评、逐轮推荐复核…均不启用」（`KICKOFF:52`），r2:248 却写「仍先写独立复述」。
- **触发条件**：任何人按 `KICKOFF` §4 / §4.1 核 r2 的评审安排；或收口时按「原话入档」纪律查 U1–U5。
- **已检查的上游守卫**：`KICKOFF:41-57,82`；合流单 §5（U1–U5 表）；无机器门校验评审轮次与档位声明的一致性。
- **涉及文件与位置**：`proposals/RFC-20261221-01-…md:3,8,248`；`proposals/KICKOFF-requirement-protocol.md:52,57,82`；`proposals/REVIEW-20261221-01-merge-…md:100-106`。
- **修改建议**：§7 补一句 U1 的选择依据（谁拍板 / 原话；若走降级路径，写明本轮为何无并行环境），并把「仍先写独立复述」改述为「按 §4 降级单评；独立复述属自选加固，不援引 §4.1」。
- **回退环**：无资产回退；首改 = RFC §7 与头部评审留痕行。

### Minor

- **m1 · §4.5 触发面核对自相矛盾**：r2:210 自述「独立审查重复 finding = r1 双评命中 10 条（D1–D10）」，随即判「⇒ 不适用」。`shared/gates.md:144`（系统性修复的留出验证）把触发 (a) 写成「RFC §1 引子族锚 **或** ≥3 条独立审查重复 finding」——按此 (a) 已命中；`proposals/README.md:47` 的同条则写成「改门/校验器/契约判据、**且**（族锚 或 ≥3 重复 finding 或 diff 落在路径族）」——按此不命中。两版权威文本口径不同，r2 只按后者判「不适用」，未处理差异。位置：`proposals/RFC-20261221-01-…md:210-211`；`shared/gates.md:144`；`proposals/README.md:47`。建议：写成「按 README §2 的 AND 口径不适用；gates.md §2.5 的 (a) 独立触发口径下 (a) 命中，故仍按三态结论『单案修复（无留出集）』+ 评审确认 + 观察行 + 残留风险执行（本文已满足）」。回退环：无资产回退。
- **m2 · §1.2 B-1 豁免面引用偏移**：r2:54 引 `_support/workflow_finish.py:754,770-779`；实际 `prefixes = clean_exempt_prefixes(root)` 在 `:759`，`declared_hits` / `undeclared` 在 `:780-786`（与 r1 A-m4 的偏移同源，r2 照抄）。位置：`proposals/RFC-20261221-01-…md:54`；`_support/workflow_finish.py:759,780-786`。回退环：无资产回退。
- **m3 · §2.2 引文归属错**：r2:144 写「`proposals/README.md` §2 …（§2.1 对应句见 `:48`）」；`:48` 是 **§2** 内的「skill 行为契约测试」条（`### 2.1` 起于 `:50`），不是 §2.1。位置：`proposals/RFC-20261221-01-…md:144`；`proposals/README.md:43,45,48,50`。回退环：无资产回退。
- **m4 · §3 写通道缺「append 落文件尾 ⇒ 须再移动」一步**：`duty-review/README.md` §3 明写通道 append 的物理落点 = 文件尾（机器状态行之后），而机器状态行须住文件尾 ⇒ append 后须按「归纳 = 移动 + 标日期」把行移入本区。r2:178 只写「并注走 append…不改 `QUEUE.md:64-65` 原文」，易被读成「append 即并注到 :64 行旁」。位置：`proposals/RFC-20261221-01-…md:178`；`duty-review/README.md` §1 / §3。回退环：implement。
- **m5 · §2.1 范围提醒未限定作用域**：r2:138「按卡给范围只能在 dispatch 侧传 `--paths`」——该 `--paths` 只影响派工最小注入（`_support/workflow_dispatch.py:153-162` 的 `scopes` → `select_specs` / manifest），**不影响** verify / finish 的暂存面全集（§1.2 B-2）；与三条硬边界并置易被读成「卡级验收范围可由此给出」。位置：`proposals/RFC-20261221-01-…md:138`；`_support/workflow_dispatch.py:153-162`。回退环：无资产回退。
- **m6 · 「第 2 个信号」计数口径未定义**：r2:172 写「并注 #110 为第 2 个信号」，r2:164 写「#110 … 只 1 例」；两个计数器（信号数 / 病案数）未定义，而 `proposals/ANALYSIS-20261212-03-…md:89` §7 留待补评第②项问的正是「多 Agent 工作台行已有 ≥2 次同类信号」——r2 若主张 #110 是第 2 个同类信号，就应当说明它对②的回答是什么。位置：`proposals/RFC-20261221-01-…md:172,164`；`proposals/ANALYSIS-20261212-03-…md:89`。回退环：无资产回退。
- **m7 · 头部计数与合流单表格、自身 §6 表不符**：合流单 §2/§3 表格实为 2 Critical + 10 Major（D2–D8 + S2–S4）+ 11 Minor（D9、D10 + S5–S13）；r2:8 写「2 Critical + 12 Major」，r2:9 写「补 D2 D3 D4 D6 D7 D8 S2 S3 S4 与 9 条 Minor」（漏 D5，且 Minor 少算 D9/D10），r2 §6 表自身也只列 13 行（2C + 10M + 1 条聚合 Minor），且**漏 D9 / D10 两行**。位置：`proposals/RFC-20261221-01-…md:8,9,226-242`；`proposals/REVIEW-20261221-01-merge-…md:12,28-59`。回退环：无资产回退。
- **m8 · `apply/reference.md` 引用偏移**：r2:166 引 `:97-102`；四条粒度纪律实际起于 `:98`、止于 `:103`（第 4 条在 `:103`）。位置：`proposals/RFC-20261221-01-…md:166`；`apply/reference.md:98-103`。回退环：无资产回退。

## 丢弃的候选（不可达原因）

- 「§2.2 第二条证伪条件（执行器是否改用 `--tasks` 建多卡）不可执行」——`plan --tasks` 全链已核（`scripts/atlas_workflow.py:1325`、`_support/workflow_plan.py:272-294`），无触发路径。
- 「§2.3 的『采纳仓重跑 `atlas init` / `install.py --update` 即刷新』不成立」——`patches/project-wiring/apply-wiring.py:57-64` 的 `ATLAS:START/END` 幂等渲染成立，r1 B 已同向核过，无反例。
- 「A1 会破 `tests/test_project_wiring.py` / 地图锚 / 门册用例计数 / 平台夹具三层」——`tests/test_project_wiring.py:50-57` 只断言 `atlas workflow plan` / `stack-profile.yaml` / `atlas report` / `§15` 子串（只增不改不破）；`docs/map` 对三个目标文件零锚（实测仅目录级提及）；落刀零新增 `def test_`（r2:174 已显式禁止）。
- 「落刀文本会触发后置登记门红」——以只读方式复算 `_support/deferred.py:scan_added('.')`（等价 `scripts/atlas_check.py:954-986` 判据）：4 个新文件均为未跟踪 `.md`、全文扫描 `state=ok, hits=0`，与 r2 §4 自述一致，不可达。
- 「§4.5 的 (b) 触发面（改门/校验器/契约判据 + DR4 路径族）判错」——落刀只改提示面文本，`git diff --name-only` 不落 `validators/` / `shared/` / `rings/`，不可达（与 m1 的 (a) 口径问题不同轴）。
- 「§1.2 B-2 的『finish 全绿』在 B 卡有未暂存残留时不成立」——r2:63 已把场景限定为「两卡改动都已暂存后再 verify」，B-1 方向另段覆盖，不构成缺陷。
- 「`atlas workflow status` 打不出组内卡 id（硬边界 2 落空）」——`cmd_status` 逐卡打印 `[t['id']]` 与「下一步: `atlas workflow verify --unit {uid}`」（`scripts/atlas_workflow.py:1188-1200`），不可达。
- 「§2.4 B② / 域切点④ / A2③ 等其余引文错」——`rings/facts/reference.md:559,610,614`、`proposals/RFC-20261128-01-requirement-as-change-package.md:199`、`proposals/RFC-20261128-01-batch3-…md:7`、`docs/map/atlas-map.html:529`（`dispatch 199 行`）、`tests/test_atlas_workflow.py:302-306`、`skills/atlas-ablate/SKILL.md:243`、`scripts/refresh_structure.py:110-111,252-256`、`_support/recall.py:437-441,508`、`_support/workflow_causes.py:47-49`、`scripts/atlas_workflow.py:1424-1429` 逐条实核一致，无触发路径。
