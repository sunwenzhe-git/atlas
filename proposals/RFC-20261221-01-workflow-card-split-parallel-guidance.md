# RFC-20261221-01 · 执行层并行边界：把 `--tasks` 拆卡能力接到提示面（**r3**）

- **状态**：**已定案（Accepted）· A1 已落刀（未提交）**——r1 双评「需重大调整」→ r2 按合流单全量修订 → r2 单评复核「需小修」→ r3 按 r2 复核全量修订 → 维护者放行后落刀（落刀记录见 §8；核销行与提交 sha 待提交时补，不写在本批）
- **日期**：2026-12-21 · **owner**：@sunwenzhe
- **关联 issue**：`sunwenzhe-git/atlas#110`（§15 流水线自感知上报，类别 4 = 用户显式要求上报）
- **档位声明**：**全档**（`proposals/KICKOFF-requirement-protocol.md` §5）——命中「跨 ≥2 个契约面」：提示面（指针段 / 人类文档）⇄ 观察室账本（`duty-review/QUEUE.md`）⇄ 装配契约（golden 载荷）；且需裁决是否重开已判不立项的 B 档
- **演进车道**：**快车道（行为引导与提示面）**（`proposals/README.md` §2.1）——落刀触 `patches/project-wiring/agent-pointer.md`、`docs/guide/quick-start.md`、`duty-review/QUEUE.md`（均在该节白名单内）
- **评审留痕（r1 双评）**：`proposals/REVIEW-20261221-01-a-workflow-card-split-parallel-guidance.md` · `proposals/REVIEW-20261221-01-b-workflow-card-split-parallel-guidance.md` · 合流单 `proposals/REVIEW-20261221-01-merge-workflow-card-split-parallel-guidance.md`——**2 Critical + 10 Major + 11 Minor**，提案方全部采纳
- **评审留痕（r2 单评复核，未双评）**：`proposals/REVIEW-20261221-01-r2-workflow-card-split-parallel-guidance.md`——**1 Critical + 6 Major + 8 Minor**，提案方全部采纳
- **修订范围**：r1→r2 修 5 条正文事实错误（worktree 处方 / 审查前混入全绿方向 / `<ID>-NN` 绝对化 / 域两处断言 / golden 漏记）+ 补 D2 D3 D4 D5 D6 D7 D8 S2 S3 S4 与 D9 D10 S5–S13；r2→r3 修 1 条方向错误（升室判据①接反）+ 1 条 r2 新引入的事实错误（派工单 §4）+ 5 条 Major（证伪条件不可执行 / 留痕落点会被重写 / 缩组重编号 / 后置三态第四态 / 单评降级前提）+ 8 条 Minor

---

## 1. 现象与取证

### 1.1 触发形态（抽象）

* **规则 / 环节**：执行层 `atlas workflow` 的**提示面**（宿主项目 `AGENTS.md` 指针段）与**门禁作用域语义**（verify 审暂存区全集 / finish 要求全仓无未暂存脏路径）
* **触发时机**：一条需求在单仓内可分解为「共享先行底座 + 多个彼此独立子模块 + 收口接线」时，执行器按指针段指引建卡并实现
* **具体行为**：执行器只走单卡路径（本可拆平级卡并行），串行实现；即使拆卡，同一工作树内并行推进会**跨卡污染验收范围且门不拦**，或互相判红并扣 verify 预算

### 1.2 客观证据

**A. 能力已存在，但提示面未把它交给执行器；默认模式还禁止声明依赖**

```text
patches/project-wiring/agent-pointer.md:15
  开工：`atlas workflow plan --unit <ID> [--paths <glob...>]` → `atlas workflow dispatch [--paths <file...>]`

_support/workflow_plan.py:309-313（单卡模式遇「依赖：」）
  raise PlanError("单卡模式不支持「依赖：」声明（无组内序号可指）："
                  "如需先后关系请把任务写成 `- [ ]` 清单并传 `--tasks`…")
```

拆卡能力本身齐备：`_support/workflow_plan.py:272-294`（`--tasks` 每条 `- [ ]` 一张 `<unit>-NN` 平级卡，`depends_on` 由条目正文「依赖：」行解析，`_check_group_acyclic` 做环检测），`scripts/atlas_workflow.py:382-385`（dispatch 依赖门）。该能力由 `DESIGN.md:688` D221（2026-12-09）把「多小项默认顺序链」改为「各卡独立、可并行派发」而来。

`--tasks` 至少出现在：`docs/guide/quick-start.md:145`、`RUNBOOK.md:53`、`rings/facts/reference.md:538`、`docs/guide/changelog.md:190,193`、`DESIGN.md:688,692`；**执行器常驻上下文（指针段 + `skills/`）零命中**。

**B. 同一工作树内多卡并行有两个方向的风险，方向二更重且门不拦**

* **B-1 审查后混入 ⇒ 判红且扣预算**

```text
scripts/atlas_workflow.py:641-647    build_verify_review_cmd 恒传 "--staged"
_support/workflow_finish.py:357-359  _scope_matches 不匹配 ⇒ cause "scope_stale"
                                     （判据含 set(staged) - set(recorded)，:184-201）
_support/workflow_finish.py:364-370  worktree_staleness 摘要不一致 ⇒ "review_worktree_stale"
_support/workflow_finish.py:703-720  _worktree_dirty_paths：脏面 = git diff --name-only
                                     ∪ ls-files --others（非豁免前缀）
_support/workflow_finish.py:722-723  check_structure_freshness：baseline ≡ HEAD ∧ 无未暂存脏路径
_support/workflow_causes.py:47-49    scope_stale / review_worktree_stale / freshness_fail
                                     三条 charged 均为 True
```

第二张卡一旦 `git add`，第一张卡的封口门即 `scope_stale`；第二张卡只要有未暂存脏路径，第一张卡的 finish 即 `freshness_fail`（豁免面 = `clean_exempt_prefixes`（`_support/workflow_finish.py:759`）+ `structure.local_dirty_paths` 申报面（`:780-786`））。

* **B-2 审查前混入 ⇒ 跨卡污染验收范围，门不拦、全绿收口**（r1 A-C1）

```text
scripts/atlas_review.py:326-348       staged_candidate = git diff --cached --raw 全暂存区，
                                      只排除审查产物前缀，无卡级 paths 过滤
_support/workflow_finish.py:148-177   _scope_matches「整体摘要一致即放行（快速路径）」
_support/workflow_finish.py:705-709   新鲜度门 docstring：「暂存面（索引侧）不入判据」
_support/workflow_progress.py:44-48   _classify_staged 自述「中性计数」，paths 内/外不设门
```

两卡改动都已暂存后再 verify ⇒ 卡 A 的独立审查候选**包含卡 B 的改动**；finish 侧封口门在 `recorded == staged` 时直接放行、新鲜度门不看暂存面 ⇒ **三条 cause 一条不出、全绿收口**，卡 A 的独立审查实际审了卡 B 的代码。该形态正是 `duty-review/QUEUE.md:47` 在案观察行的升室判据①（「出现『paths 外暂存被按本卡 AC 审过』实证」）。

* **B-3 写链互斥**：`scripts/atlas_workflow.py:1424-1429`（plan / dispatch / verify / finish / archive / run / fact-snapshot 走 `WriteLock`，冲突 exit 2）。

**结论：Atlas 当前没有已验证的并行单位。** 同一工作树内并行会撞 B-1（判红扣预算）或 B-2（全绿污染）；worktree 只解决暂存面隔离，其账本合并对账在案为**未验证 / 未决**（`proposals/ANALYSIS-20261212-03-…md:78`「在案状态是『未真跑验证』，不是『已出病案』」；`:81`「账本是『一卡一份、按 git 合并』还是『共享一份、走 append 通道』——两路矛盾，需病案出现才能定」；`duty-review/QUEUE.md:64` 同记「多分支下账本合并对账未真跑验证」）。**本 RFC 不给 worktree 处方。**

**C. 卡 id 是位置序号，重跑 plan 会覆写在途卡内容**

```text
_support/workflow_plan.py:275-282    id = f"{unit}-{idx:02d}"（按清单条目顺序）
_support/workflow_plan.py:1425-1426  prd_path.write_text(render_prd_markdown(task))   # 全量重写
_support/workflow_plan.py:1420-1422  另保留 requirement_root（r1 B-M5 补记）
_support/workflow_plan.py:1452-1459  非 todo 卡的 title / depends_on 被改写 ⇒ stderr WARN
                                     （D221 ②④已钉）；WARN 在 prd.md 已写盘之后才打
_support/workflow_dispatch.py:84-86  派工单 §1 内嵌 prd.md 全文
```

`acs` / `affected_domains` / 卡正文被改写**无任何提示**；缩组（删条目）只报告不删（`scripts/atlas_workflow.py:100-161`，在途或含 `dispatch.md` / `attempts.jsonl` / `deferred.md` / `work/` 的卡始终保留）；**`dispatch.md` 与卡的分叉无门核对**。

**缩组不等于安全（r2 M3）**：卡 id 是位置序号，删**中间**条目会让后续卡重编号——清单 `[A,B,C]` 删 B ⇒ C 的 id 从 `-03` 变 `-02` ⇒ 新建 `.atlas/tasks/<ID>-02/`（`write_task_card` 读不到 prev ⇒ `status="todo"`、无 `dispatch.md`），旧 `-03`（在途、含派工单与 `attempts.jsonl`）落入孤儿集被保护、只报告；`:1454-1459` 的 WARN 只在**同 id** 的 prev 非 todo 且 title/`depends_on` 变化时打，新 id 无 prev ⇒ 静默。依赖 token 是组内序号，重编号同时让「依赖：01」改靶。**孤儿保护保的是目录不被删，不是状态不丢。**

**D. 卡号形态：单卡 id 就是 `<ID>`；verify / finish 精确匹配**

```text
_support/workflow_plan.py:296-298   清单只声明一张卡：卡身份仍是 <unit>（不造单元素组）
_support/workflow_plan.py:323-325   single_task = {"id": unit, …}
scripts/atlas_workflow.py:756-758   verify：id 精确匹配，找不到 ⇒ die（no_task_card）
scripts/atlas_workflow.py:911-913   finish：同样精确匹配，找不到 ⇒ exit 2
scripts/atlas_workflow.py:361-376   dispatch --unit <组号> 会回落到组内首个可执行卡
scripts/atlas_workflow.py:1194-1200 status 逐卡打印「下一步: <cmd>（<summary>）」
```

**E. `atlas workflow run` 会隐式重跑 plan**（r1 A-M4 / B-M4）

```text
scripts/atlas_workflow.py:1259-1272  cmd_run 第一步 rc = cmd_plan(sub_args, root)
scripts/atlas_workflow.py:1378-1381  run 自带 --requirement / --tasks / --prune-orphans
```

多卡组上跑 `run --unit <ID>`（不带 `--tasks`）⇒ `tasks_text=None` ⇒ 恒单卡（`_support/workflow_plan.py:238-241`），新建/覆写 `.atlas/tasks/<ID>/`，原 `<ID>-NN` 落入孤儿集（只报告不删），组号语义与依赖全部失效。

### 1.3 对 issue #110 诊断的逐条纠正（r1 双评后收窄）

| issue #110 主张 | 核实结果 | 证据 |
|---|---|---|
| 契约没有「卡内子步骤 + 依赖声明 + 可并行派工」 | **部分成立** | 卡**间**依赖声明 + 可并行派发已有（`_support/workflow_plan.py:272-294`、`scripts/atlas_workflow.py:382-385`、`DESIGN.md:688` D221）；**卡内子步骤表达确无**（plan 只有平级卡与单卡两种形态），且在当前门禁语义下不能安全落地（见 §2.4 B） |
| 拆分粒度是「需求 × 仓」 | **部分成立** | 「plan 产一张任务卡」在默认路径成立（`--requirement` 恒单卡）；「× 仓」这个机制轴不成立——plan 无仓概念，`--paths` 只写卡 `paths` 与派工最小注入（`scripts/atlas_workflow.py:300-304`、`_support/workflow_dispatch.py:162-164`）。跨仓层的仓轴另在 `atlas solution task create`（`docs/guide/quick-start.md:186-193`） |
| 应把拆分单位正名为「需求 × 域」 | **前提缺口在别处**（处置见 §2.4） | `domains[].globs` 是声明式**正向**映射（`_meta.json` 域条目必带非空 globs，`scripts/refresh_structure.py:110-111` die；`render_domain` 用它写 `domains/<id>.md` 的 `paths:` front-matter，`:252-256`），但 **plan 侧不消费、无文件级枚举**；卡侧 `affected_domains` 由 AC 中段反推（`_support/workflow_plan.py:361-368`），与 `apply/reference.md:116`（取自 `_meta.json.domains`）是两套来源，**仅有 dispatch 侧 WARN 级对账**（`_support/recall.py:437-441` `domain_path_conflict` / `declared_domain_unmapped`，落派工单 §6），无门、不与 `_meta.json.domains` 交叉核 |
| 执行器未被指引并行 | **成立** | 证据 A |
| 并行只能靠即兴子 agent、Atlas 不留痕 | **成立，且根因不止提示面** | 证据 B-1 / B-2 |

**真根因两层**：① 提示面把执行器导向唯一无法表达依赖的模式（证据 A / D / E）；② 单工作树内多卡并行在门禁语义上要么互相判红扣预算（证据 B-1）、要么跨卡污染验收范围且全绿放行（证据 B-2）——只补第 ① 层会把执行器推进一组与实现质量无关的门。

---

## 2. 决策与权衡

### 2.1 核心定案

**A1：在三个提示面文件里把拆卡能力与并行边界写清楚，零代码改动。**

* **方案总结**：`patches/project-wiring/agent-pointer.md` 开工行补 `[--requirement <落点>] [--tasks <清单文件>]`，并写进三条硬边界 + 一条留痕指引 + 一条反向提醒 + 一条查状态的指引；`docs/guide/quick-start.md:145` 人类面补同一句并行边界；`duty-review/QUEUE.md` 并注 #110 为第 2 个信号。
* **为何这是正解**：能力已存在（D221），缺的是执行器常驻上下文里的入口与边界；把「能拆」与「什么时候不能并行」写在同一处，治的正是「执行器按说明书办事」这个真因，且不新增任何机器面——与 `rings/facts/reference.md:610` §12.9 对本类场景的既有定案同向（「只是开发工作量大 ⇒ 继续拆任务卡，不拆需求」）。

**三条硬边界（缺一即是把执行器推进一组门）**

1. **同一工作树一次只推进一张卡。** Atlas 当前没有已验证的并行单位（证据 B-1 / B-2；worktree 的账本合并对账在案未验证，`ANALYSIS-20261212-03:78,81`）——本 RFC 不给 worktree 处方。
2. **verify / finish 的 `--unit` 用 `atlas workflow status` 打印的那张卡 id**（多卡形如 `<ID>-NN`；单条目清单或 `--requirement` 单卡就是 `<ID>`）；`dispatch` / `run` 可用组号，机器会落到组内可执行卡（证据 D）。
3. **清单定稿后再 `plan`；在途不插条目、不重排；重跑 `plan` / `run` 必须仍带同一份 `--tasks`**（不带 = 清单清零，组塌成单卡 `<ID>`，`-NN` 变孤儿；证据 C / E）。**缩组只允许删末尾条目**——删中间条目＝重编号，在途卡的状态与派工单会与组脱钩（旧目录变孤儿、新目录以 `todo` 重建、WARN 不响），在途一律不做（证据 C 末段）。

**一条留痕指引**（r1 B-M6 承接 #110 的「Atlas 资产不留痕」诉求；落点经 r2 M2 修正）：并行子步骤与依赖**记进任务卡 `work/`（或卡内 `deferred.md`）**——这两面不被 `plan` / `dispatch` 重写。**不要写进 `prd.md` 或 `dispatch.md`**：两者都是机器全量重写面（`_support/workflow_plan.py:1425-1426` `prd_path.write_text`；`_support/workflow_dispatch.py:174-176` `dispatch_file.write_text`），写进去的内容在下一次 `plan` / `dispatch` 时消失且无 WARN。`shared/global-rules.md:163` §18 的「落任务卡 Plan / `dispatch.md`」是纪律面的落点声明，本 RFC 按「不被重写」这一硬约束收窄到 `work/` / `deferred.md`。

**一条反向提醒**：小需求不硬拆——拆 N 卡 = N 份独立审查预算 + N 次 finish，且每次提交后需再刷一次结构事实（`_support/workflow_causes.py` 逐卡预算；`_support/workflow_finish.py:763-769` 只在 baseline 落后 HEAD 时 FAIL）。与 `skills/atlas-structure/references/spec-task-planning.md:13` 既有立场同向（「不要为了『看起来完整』硬拆。小库一次跑完胜过五张任务卡。」）。

**一条范围提醒**（r1 A-m7；作用域经 r2 m5 限定）：`plan --paths` 对**全组每张卡**写同一份 paths（`scripts/atlas_workflow.py:300-304`）；按卡给范围只能在 dispatch 侧传 `--paths`。**该 `--paths` 只影响派工最小注入**（`_support/workflow_dispatch.py:153-162` 的 `scopes` → `select_specs` / manifest），**不影响 verify / finish 的暂存面全集**（证据 B-2）——它不是卡级验收范围。

**一条查状态的指引**：`atlas workflow status` 逐卡给下一步命令（`scripts/atlas_workflow.py:1194-1200`）。

### 2.2 最强反方与证伪条件

* **最强反方**：提示面加字不构成机制保证——模型仍可能不读、读漏或自行其是；`proposals/README.md:45` 明写措辞钉「只证改动已落位、不会悄悄被改回，不证模型遵守」。它否决的是「把 A1 当行为保证」这种读法，不否决 A1 本身：A1 治的是「说明书没写」这一确定缺口；行为面收益须落 `research/` 台账（Tier B），本 RFC 不宣称收益。
* **证伪条件**（形态复用 `shared/independent-review.md` §11 `discriminating_check{command, expected_if_false}`）：
  * **① 机制确证（不判措辞）**：`command` = 落刀后在自养宿主跑一次两卡场景——**两张卡都带 `plan --paths`**，且**两张卡的改动都 `git add` 后再 verify**（`atlas workflow progress --unit <ID>-01`，须用精确卡 id：组号只回「请指定具体子任务卡」，不展开四格，`_support/workflow_progress.py:357-362`），再读 `review.json.review_scope.files` 是否含卡外路径；`expected_if_false` = **paths 外计数 > 0 且 `review_scope.files` 含卡外路径且 finish 全绿** ⇒ 机制确证（与 §1.2 B-2 一致），**不构成对硬边界 1 措辞的判据**——该场景由测试者强制违反硬边界 1，结果由机制决定，与措辞无关（r2 M1）。前置必须带 `--paths`：卡未声明 paths 时 `_classify_staged` 把全部暂存计入 `outside`（`_support/workflow_progress.py:53-55`），判据恒真。
  * **② 措辞有效性**：`command` = 同场景检查执行器**是否自发改用 `--tasks` 建出 `<ID>-NN` 多卡**（不预先提示拆卡）；`expected_if_false` = 仍只建单卡 ⇒ 判「提示面缺指引」不是根因，须回到 B 档重新立项。
  * **③ 撞门与升室的路由**（r2 C1 修正方向）：`command` = 真跑后读 `.atlas/tasks/<ID>-*/attempts.jsonl`；`expected_if_false` = 出现 `scope_stale` / `review_worktree_stale` / `freshness_fail` 任一条 ⇒ **只说明硬边界 1 被违反（B-1 方向），不构成 `duty-review/QUEUE.md:64` 升室判据首支**——判据①要的是「paths 外暂存被按本卡 AC 审过」实证，而出 `scope_stale` 时那些路径恰恰**不在**本卡实审记录里（`extra = set(staged) - set(recorded)`，`_support/workflow_finish.py:186`）。判据①的命中条件是本节 ① 观测到的「paths 外暂存进了本卡 `review_scope.files` 且 finish 全绿」——命中才按该行升室（DR2）走决策行，而非仅补字。
* **其他备选**：A2（改派工单模板）与 B（plan 声明子步骤依赖图）——处置见 §2.4。

### 2.3 刺痛代价与兼容性

* **兼容性**：指针段是 `<!-- ATLAS:START/END -->` 标记幂等注入（`patches/project-wiring/apply-wiring.py:55-64`），采纳仓重跑 `atlas init` / `install.py --update` 即刷新；`docs/map` 无该文件的行数锚。
* **执行耗时**：零（纯文本）。
* **存量项目是否需重新装配**：需要——指针段变更须在采纳仓重跑装配才咬合（与 D110 / D111 同类）。
* **新增必填前置的旧资产兼容**（`RFC-20261204-02` §6，T3）：不适用——不在 `validators/` 或 `atlas_check.py::_gate_preconditions` 新增必填字段 / 必填前置。
* **长期维护成本**：三处文本需与门禁语义同进退；若门禁作用域改为按卡（`--staged` → 卡级范围），硬边界 1 与 §2.2 第一条证伪条件同时失效，须同步删改。生命周期锚 = 门禁作用域语义变更时。

### 2.4 明确不做与依据（r1 双评后逐条收窄）

| 项 | 处置 | 依据 |
|---|---|---|
| **A2**：改 `_support/workflow_dispatch.py` 派工单 §5（去「进入下一任务」+ 加并行子步骤留痕位） | **明确不做** | ① 该句不是序列化根因（证据 B 才是）；② 并行子步骤留痕**已由 A1 承接**（§2.1 留痕指引，落点 = 任务卡 `work/` / `deferred.md` 这两个不被 `plan` / `dispatch` 重写的面；`shared/global-rules.md:163` §18 只给纪律面落点、不给触发，A1 补触发）；③ 真改触慢车道 + 地图行数锚 `docs/map/atlas-map.html:529`（199 行）+ `tests/test_atlas_workflow.py:302-306` 已钉 §5 标题与 verify 指令 |
| **B**：plan 显式声明卡内子步骤 + 依赖图，dispatch 按图发可并行派工单 | **维持不立项**（既有裁决在案） | ① 它要的能力在当前门禁语义下无法安全落地——`ANALYSIS-20261212-03` §6 把「worktree 并行跑 ≥2 卡的账本合并对账」列为**未决前置**（一卡一份按 git 合并 vs 共享一份走 append 通道，两路矛盾，需病案才能定），B 不答这个问题；② `rings/facts/reference.md:614`（需求级切片契约：「机器切片提案归执行层后续批次」「机器只能提案，不能自动决定验收边界」）——**作用域是需求级切片**，与 B 的卡内表达不同轴，仅作背景（`RFC-20261128-01-batch3:7` 同为「本批不可越」的批次边界，不作 B 的立项判据）；③ `ANALYSIS-20261212-03:14,78` 判不立项（G1 = 真实病案 n≥3 或成本份额 >5%，`skills/atlas-ablate/SKILL.md:243`）。**#110 不构成 G1 重开判据**：只 1 例、串行实现的成本份额未估、且形态是单卡内子模块并行而非 G1 点名缺的「worktree 并行跑 ≥2 卡」。#110 属 §15 类别 4，是**漏认证据**（自动路径未工作，`shared/global-rules.md:141,146`），不因来源是用户而减分，但也不因来源而加分；它作为 `ANALYSIS-20261212-03:89` §7 留待补评第②项的补证材料 |
| **域切点正名**（拆分单位改为「需求 × 域」） | **明确不做** | ① `domains[].globs` 是声明式正向映射（`scripts/refresh_structure.py:110-111,252-256`），但 plan 侧不消费、无文件级枚举，不能直接当拆卡轴；② 卡侧域两套来源，仅有 dispatch 侧 WARN 级对账（`_support/recall.py:437-441`），无门、不与 `_meta.json.domains` 交叉核；③ 把域升级成拆卡轴线 = 新增域→paths 推导 + 对齐两套来源 = 新机器面，属 B 档同批，不单飞；④ 「按域物理嵌套需求」已判否决（`proposals/RFC-20261128-01-requirement-as-change-package.md:199`），需求↔域已定为多对多、base 扁平（`rings/facts/reference.md:559`） |
| 在 `skills/atlas-apply/SKILL.md` 加拆卡指引 | **明确不做** | 职责面：atlas-apply 是实现前更新应然资产的编排环，不含拆卡派工。`apply/reference.md:98-103` 四条粒度纪律禁的是**子任务树**（对 B 档有效），对 A1 的平级卡不构成禁令——不写该文件的理由是职责面，不是该纪律 |

---

## 3. 改动面清单

- [x] **契约/文档（快车道）**：`patches/project-wiring/agent-pointer.md`（开工行 + 三条硬边界 + 留痕指引 + 反向提醒 + 范围提醒 + status 指引）；`docs/guide/quick-start.md`（:145 人类面同句，**文本须避开后置措辞**——该文件在后置登记门扫描面内，`_support/deferred.py:33-41,421-426`）；`duty-review/QUEUE.md`（并注 #110 为第 2 个信号）
- [ ] **代码逻辑**：无（本 RFC 零代码）
- [ ] **测试防线**：无——**落刀不得新增 `def test_`**（否则连带平台夹具 / 地图锚 / 门册用例计数三层）；指针段既有内容断言在 `tests/test_project_wiring.py:50-57`（要求含 `atlas workflow plan` / `stack-profile.yaml` / `atlas report` + `§15`），只增不改即不破
- [ ] **留出验证（§4.5）**：不适用（触发面核对见 §4.5）
- [x] **版本装配 · golden 重录**（r1 B-M9）：`proposals/RFC-20261103-04-installer-golden/{fresh,guard-dirty,guard-untracked,update}.json` 各 2 条钉住 `patches/project-wiring/agent-pointer.md` 与其装配副本的 sha256（现值 `b3bc8830…`）；`tests/test_installer_golden.py:4` 明写不跑 8 个装配场景，故落刀后 pytest 全绿而 golden 已漂移——须同批重录并跑 `harness.py --check`
- [x] **CHANGELOG**：`[Unreleased]` 一行（`shared/closeout.md:40`；触装配面的 feat/fix 批在步骤 7 前须确认已写）
- [x] **QUEUE 写通道**（r1 B-M7；r2 m4 补一步）：并注走 `python3 scripts/atlas_ledger.py append --file duty-review/QUEUE.md --line "…"`——append 的物理落点是**文件尾**（机器状态行之后），而机器状态行须住文件尾，故 append 后须按 `duty-review/README.md` §3「归纳 = 移动 + 标日期」把行移入观察室区；不改 `QUEUE.md:64-65` 原文；并注不推动变更，**沿用该行既有车道标注**【慢车道：门禁/契约面（执行层 workflow + 账本）】，不新增车道标签（r1 B-m8）
- [x] **落刀前置 · 用户确认门**：改指针段属 `shared/gates.md:137`（`global-rules.md` §7）登记的用户确认门签名（「改 `AGENTS.md` 指针段或装配接线 ⇒ 先取确认」，该门**不设机器判据**），落刀前须取用户确认（r1 A-M6）

**后置三态归属（r2 M5 修正：`AGENTS.md` 明写「没有第四态」）**：`AGENTS.md`「后置三态（硬）」要求「现在不做、以后再做」只能三选一，且**明确不做 = `status=dropped` + `reason`，条目保留在账本中**。因此三态落账是**落刀前置硬条件**，唯一入口 `scripts/atlas_defer.py add`：

| 项 | 三态 | 落账形态 |
|---|---|---|
| B（卡内子步骤依赖图） | 登记后置 | `open` + `trigger.event` = 「真实病案 n≥3 或成本份额 >5%」（G1，`skills/atlas-ablate/SKILL.md:243`） |
| A2（派工单 §5） | 明确不做 | `dropped` + `reason`（§2.4 依据 ①②③） |
| 域切点正名 | 明确不做 | `dropped` + `reason`（§2.4 依据 ①–④） |
| atlas-apply 拆卡指引 | 明确不做 | `dropped` + `reason`（§2.4 职责面） |
| §5 两处文档失真 | 明确不做 | `dropped` + `reason`（§5 各自依据） |

**本 RFC 轮未落账**（写 `.atlas/deferred.json` 超出本轮「只写提案」的批准范围，需维护者放行）⇒ **在落账完成前，本提案不得作为「不做」的依据被引用**；收口按 `shared/closeout.md` 步骤 13「清账」时上述五项无账可清。

---

## 4. 验证与测试结果

落刀轮（快车道，`proposals/README.md` §2.1）：

```bash
# 1. 触 agent-pointer.md 须附：自养宿主 atlas-playground 的 Tier A 回归绿灯
atlas eval host --cases <registry.json> --harness-base <ref> --harness-cand WORKTREE \
                --harness-root . --host-root <atlas-playground> --out <dir>

# 2. 安装器 golden 载荷对账（r1 B-M9：pytest 不覆盖 8 个装配场景）
python3 proposals/RFC-20261103-04-installer-golden/harness.py --check

# 3. 指针段与一致性单测
pytest tests/test_project_wiring.py tests/test_canonical_consistency.py tests/test_map_anchors.py -q

# 4. 出厂全量 + 快速自检
pytest tests/ -q
python3 scripts/atlas_check.py --fast
```

* **本 RFC 稿（未落刀）**：`python3 scripts/atlas_check.py --fast` → **OK**（含「后置登记：新增文本无未登记后置措辞」）；`tests/test_project_wiring.py` + `tests/test_canonical_consistency.py` + `tests/test_map_anchors.py` → **47 passed**。
* **行为面证据**：落刀后一次真跑（两卡串行 + 一次两卡同暂存的 B-2 场景）落 `research/` 台账；未跑行标「未纳入」，不得当 ok。

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**（r2 m1：两版权威文本口径不同，如实两判）：`shared/gates.md:144` 把触发 (a) 写成「RFC §1 引子族锚 **或** ≥3 条独立审查重复 finding」——按此 (a) **命中**（r1 双评独立命中 10 条，D1–D10）；`proposals/README.md:47` 写成「改门 / 校验器 / 契约判据、**且**（族锚 或 ≥3 重复 finding 或 diff 落在路径族）」——按此 (a) **不命中**（本 RFC 不改门 / 校验器 / 契约判据）。(b) 改门 / 校验器 / 契约判据且 diff 落在 DR4 段级锚路径族 —— 两版口径下都**不命中**（落刀只改提示面文本，`git diff --name-only` 不落 `validators/` / `shared/` / `rings/`）。⇒ 结论按最严口径执行：三态仍取「单案修复（无留出集）」+ 评审确认 + 观察行 + 残留风险（本节已满足）；落刀轮须补 `git diff --name-only` 与 `scripts/closeout_derive.py` 路径族表的原始输出（命令 + 输出，可复算），不得只写「无命中」。
* **三态结论**：**单案修复（无留出集）**——本 RFC 不改判据，无 pre-fix 红 / post-fix 绿可留。须评审确认「确无可行留出集」；观察行 = `duty-review/QUEUE.md:64-65` 并注行（owner = 维护者；补验期限与升室 / 出室判据按 `duty-review/README.md` 观察室协议随并注一并声明）；残留风险 = 提示面措辞不构成行为保证，模型仍可能不读或读漏。

**升室判据评估**（r1 A-M5 / B-M7；方向经 r2 C1 修正）：`duty-review/QUEUE.md:47` 与 `:64` 的升室判据首支 = 「出现『paths 外暂存被按本卡 AC 审过』**实证**」。本 RFC §1.2 B-2 是**机制级（代码）证明**，不是事故实证——#110 未提供任何一次真跑的验收污染现场，故**不满足**升室判据首支。命中条件是 §2.2 证伪条件 ① 观测到的「paths 外暂存进了本卡 `review_scope.files` 且 finish 全绿」；出现 `scope_stale` / `review_worktree_stale` / `freshness_fail` **不构成**该判据（那些路径恰恰不在本卡实审记录里）。车道口径：并注行是【慢车道】（门禁/契约面），A1 是快车道提示面，**二者不互相替代**——A1 不解决该行的账本合并对账问题。

**「第 2 个信号」计数口径**（r2 m6）：本 RFC 用两个互不相同的计数器——**病案数** = 真实撞到「该并行却串行 / 拆卡后撞门」的需求条数（#110 = 1，G1 要求 n≥3，**未达**）；**信号数** = 观察室该行收到的同类外部情报 + 仓内上报次数（`proposals/ANALYSIS-20261212-03-…md:89` §7 留待补评第②项问的正是「多 Agent 工作台行是否已有 ≥2 次同类信号」）。#110 使**信号数**成为第 2 个（该行已有 2026-12-02 / 2026-12-12 两批外部情报），但**病案数仍是 1**——两者不可混用。

---

## 5. 顺带发现的两处文档失真（不在本 RFC 改动面内）

1. `RUNBOOK.md:53` 写「派工单包含 `atlas-apply` 的 `apply <需求ID>` 指令」——`_support/workflow_dispatch.py` 全文（199 行）无 `apply` 指令。派工单实为 **§1–§6**：模板内写 §1 / §2 / §3 / §5（`workflow_dispatch.py:81,92,105,127`），**§4「最小结构上下文」由 `_support/workflow_context.py:365` `render_specs` 产出并经 `workflow_dispatch.py:122` 插入**，§6「召回校准（advisory）」由 `_support/recall.py:508` 经 `workflow_dispatch.py:174` 追加。（r2 曾据 r1 B-m1 写成「无 §4」，r2 M4 指出该说法只 grep 了 `workflow_dispatch.py` 内的字面标题——r3 改回 r1 A-m3 口径并补 `render_specs` 出处。）
2. `DESIGN.md:692` D225 的改动面列了 `rings/prd/reference.md` §12.3——仓内已无 `rings/prd/`（现为 `rings/{e2e,facts,structure}/`），该契约条款实际落在 `rings/facts/reference.md:538`。

处置：两处均**本 RFC 不做**（依据：`RUNBOOK.md` 属人类文档、修正不阻塞 A1；`DESIGN.md` D225 是已落刀决策行，改动面注记按原样保留或加注，避免改决策行）。

---

## 6. r1 → r2 修订对照

| r1 问题 | 级别 | r2 处置 |
|---|---|---|
| A-C1 漏「审查前混入 ⇒ 全绿污染」+ 证伪条件 #1 恒真 | Critical | §1.2 新增 B-2 方向；§2.2 第一条证伪条件换为 progress paths 内/外计数 + `review_scope.files` |
| B-C1 worktree 被写成已验证安全并行单位 | Critical | §1.2 B 结论改为「Atlas 当前没有已验证的并行单位」；§2.1 硬边界 1 删处方；§2.4 B① 改「未决前置」 |
| D2 `<ID>-NN` 绝对化 / 「不用组号」过宽 | Major | §2.1 硬边界 2 改「用 status 打印的卡 id」+ dispatch/run 可用组号 |
| D3 漏 `run` 隐式重跑 plan | Major | §1.2 新增证据 E；§2.1 硬边界 3 补「重跑必须仍带同一份 `--tasks`」 |
| D4 域两处断言与代码不符 | Major | §1.3 行 3 与 §2.4 域切点行改写（globs 正向映射 + recall.py WARN 对账） |
| D5 §1.3 行 1 删词判「不成立」 | Major | §1.3 行 1 改「部分成立」（卡内子步骤确无） |
| D6 证据 C「静默分叉」措辞过宽 | Major | §1.2 证据 C 补 WARN 覆盖面 + `requirement_root` + 缩组保护 |
| D7 QUEUE 升室判据未判 + 车道冲突 + 写通道 | Major | §4.5 新增「升室判据评估」；§3 补写通道与车道口径 |
| D8 四条「不做」缺后置三态 | Major | §3 新增「后置三态归属」段（账本登记列为待拍板） |
| S2 改指针段属用户确认门 | Major | §3 新增「落刀前置 · 用户确认门」 |
| S3 A2 依据②说并入 A1 但 §2.1 没接 | Major | §2.1 新增「一条留痕指引」；§2.4 A2 依据 ② 改为已承接 |
| S4 golden 漏记 | Major | §3 新增 golden 重录项；§4 新增 `harness.py --check` |
| D9 证据 B 行号偏移（`:703-720` 实为 `_worktree_dirty_paths`） | Minor | §1.2 B-1 标签已正（`:703` = `_worktree_dirty_paths`、`:722` = `check_structure_freshness`）；豁免面行号 r3 再校为 `:759` / `:780-786` |
| D10 派工单小节数不准 | Minor | §5 第 1 条——r2 曾据 r1 B-m1 写成「无 §4」（**r2 新引入的事实错误**），r3 依 r2 M4 改回 r1 A-m3 口径：派工单实为 §1–§6，§4 由 `_support/workflow_context.py:365` `render_specs` 产出 |
| S5–S13 | Minor | `--tasks` 列举补全（§1.2 A）；batch3:7 降为背景（§2.4 B②）；「N 次结构刷新」改「每提交一次后」（§2.1）；`--paths` 全组生效（§2.1 范围提醒）；README 引文改 `proposals/README.md:45`（§2.2，r3 再校：`:48` 属 §2 而非 §2.1）；档位声明（头部）；quick-start 避后置措辞（§3）；§1.3 行 2 改「部分成立」；并注行车道标注（§3） |

### 6.1 r2 → r3 修订对照（r2 单评复核：1 Critical + 6 Major + 8 Minor，全部采纳）

| r2 项 | 级别 | r3 处置 |
|---|---|---|
| C1 §2.2 第三条把「三条红 cause」当成升室判据①命中条件——方向接反 | Critical | §2.2 ③ 重写：红 cause 只说明硬边界 1 被违反（B-1），**不构成**判据①（出 `scope_stale` 时那些路径不在本卡实审记录里，`_support/workflow_finish.py:186`）；判据①命中条件改指 §2.2 ① |
| M1 §2.2 第一条观测命令拿不到判据（组号不展开四格 / 无 paths 时恒真 / 场景本身强制违反硬边界 1） | Major | §2.2 ① 改用精确卡 id `--unit <ID>-01` + 前置「两卡都带 `plan --paths`」+ `expected_if_false` 改为**只判机制不判措辞** |
| M2 留痕指引指向 `prd.md` / `dispatch.md` 两个全量重写面 | Major | §2.1 留痕指引落点改 `work/` / `deferred.md`，并明写两个重写面的行号与后果；§2.4 A2 依据 ② 随之改写 |
| M3 「缩组有孤儿保护」写宽（删中间条目会重编号，在途卡状态与派工单脱钩、WARN 不响） | Major | §1.2 C 新增「缩组不等于安全」段；§2.1 硬边界 3 收窄为「只允许删末尾条目」 |
| M4 §5 第 1 条「无 §4」是 r2 新引入的事实错误 | Major | §5 第 1 条改回 §1–§6 并补 `render_specs` 出处；§6 表补 D10 行并标注错因 |
| M5 §3 后置三态「待拍板」= `AGENTS.md` 明写不存在的第四态，且漏 §5 两处 | Major | §3 改为「落账是落刀前置硬条件」+ 五项三态表（B = open + `trigger.event`；其余四项 = `dropped` + `reason`）+ 明写「落账完成前本提案不得作为『不做』的依据被引用」 |
| M6 §7 单评缺降级前提与 U1 拍板留痕；§4.1 独立复述在单评下不启用 | Major | §7 补 U1 选择依据与「独立复述属自选加固、不援引 §4.1」 |
| m1–m8 | Minor | §4.5 触发面两版口径两判（m1）；豁免面行号（m2）；README 引文（m3）；写通道 append 后须再移动（m4，§3）；范围提醒限定作用域（m5，§2.1）；「第 2 个信号」计数口径定义（m6，§4.5）；头部计数改 2C + 10M + 11m（m7）；`apply/reference.md:98-103`（m8） |

---

## 7. 评审轮次与降级依据（r2 M6 补记）

**r1** 按 `proposals/KICKOFF-requirement-protocol.md` §4 走**并行双评**（两份逐字相同指令、互不可见、先独立复述），合流按同节四条规则；两份原始意见与复述原样保留。

**r2** 走**单评复核**（**未双评**，如实标注，不伪装双评）。选择依据（对应合流单 §5 的 U1 裁决项，**维护者未就此拍板，此为提案方自选，可随时改回全量重派**）：r1 双评已完成并落盘，r2 的修订面是「r1 findings 的处置 + r2 新增文本」，用一路复核足以覆盖，且成本减半（协议默认是「作者补充文档后进入 rN+1，生成新哈希并重新派工」，`KICKOFF:57`；`KICKOFF:82` 的降级路径前提是「无并行子 agent 环境」，本仓该环境存在，故此处**不是**该降级路径，而是提案方主动降档）。

**独立复述**：r2 复核仍要求审查者先写独立复述——但这是**自选加固，不援引 `KICKOFF` §4.1**（该节明写只在「仓内完整设计文档 + 已判全档 + 实际并行双评」三条同时满足时启用；轻档单评与降级单评均不启用，`KICKOFF:52`）。

**r3**：r2 复核判「需小修」（1 Critical + 6 Major + 8 Minor），提案方全部采纳并修订为 r3。r3 未再派评审——若维护者要求，可按 §4 重新派双评（r3 头部已记 r1 / r2 两轮留痕编号）。

---

## 8. 落刀记录（2026-12-21，维护者放行后）

**提交与发版**：落刀批 `9bdfbfd`；发版 `01b73a9 chore(release): v0.6.0-beta.2`（tag `v0.6.0-beta.2`）。发版闸四轨全量 CI 全绿（run `50813131048`）+ push workflows 校验通过；npm `atlas-project-harness@0.6.0-beta.2` 已生效（dist-tag `latest` + `beta`）。本核销行写在落刀批提交之后，不写在批内（避免 sha 自指）。

**A1 三个提示面文件**

- `patches/project-wiring/agent-pointer.md`：开工行补 `[--requirement <需求落点>] [--tasks <清单文件>]` + 三条硬边界 + 留痕指引（落点 `work/` / `deferred.md`）+ 反向提醒 + 范围提醒 + `atlas workflow status` / `progress` 指引
- `docs/guide/quick-start.md`：人类面补同一句并行边界与三条配套
- `duty-review/QUEUE.md`：观察室并注 #110（走 `scripts/atlas_ledger.py append` 写通道，再按 `duty-review/README.md` §3 移入观察室区；机器状态行仍住文件尾）

**§5 两处文档事实错误（本批顺手修，不入 dropped 账本——「该改没改」不能塞进不动项）**

- `RUNBOOK.md`：更正假陈述（派工单**不含** `atlas-apply` 的 `apply` 指令）
- `DESIGN.md` D225：`rings/prd/reference.md` §12.3 加更正注（已随 #103 迁至 `rings/facts/reference.md`，条款实际落在 `:538`）

**后置三态落账**（`scripts/atlas_defer.py add` + `drop`）

| ID | 项 | 三态 |
|---|---|---|
| `DEF-20261221-01` | B 档卡内子步骤依赖图 | open，触发器 2027-06-30（G1 未达） |
| `DEF-20261221-02` | A2 派工单 §5 | dropped |
| `DEF-20261221-03` | 域切点正名 | dropped |
| `DEF-20261221-04` | atlas-apply 拆卡指引 | dropped |

**golden 重录**：`proposals/RFC-20261103-04-installer-golden/` 4 夹具 `--record` → `--check` **8/8 全绿**；diff 仅 4 个键（`MANIFEST.json` 摘要、指针段源副本与装配副本、`AGENTS.md` 注入段），全部可归因于指针段改动。

**验证**

| 项 | 结果 |
|---|---|
| `python3 scripts/atlas_check.py --fast` | **OK**（含后置登记门「新增文本无未登记后置措辞」） |
| `pytest tests/`（带 `ATLAS_TEST_ENV=macos`） | **3475 passed, 10 skipped, 14 subtests passed**（536.82s） |
| `proposals/RFC-20261103-04-installer-golden/harness.py --check` | **8/8 全绿** |
| `atlas eval host`（自养宿主 `atlas-playground`，`--harness-cand WORKTREE`） | `atlas eval gate` **PASS**：regressions 0 / anchor_missing 0 / new_red 0 / gate_green 12→12（`fail2fail` 1 条 `PG-CHECK-FAST` 在基线本来就红，不计回归） |
| `tests/test_project_wiring.py` / `tests/test_deferred_ledger.py` | 12 passed / 38 passed |

**未做**：行为面收益（Tier B）未跑，如实不宣称。

### 8.1 后续批：把指针段的规则搬回工具侧（2026-12-21，维护者质疑后）

维护者质疑「评审来评审去，最后把改动都放在 agent.md」。复盘后确认批评成立：**A1 的落点里有一条规则本该由工具 carry**，按「能用工具 carry 就修工具，不铺流程文档」应搬走而不是加在提示面。

**A（已落）**：`verify` / `finish` 收到**任务组标识**（如 `T-15`）时，不再只报「任务卡不存在」，改为点名组内卡号并指向 `atlas workflow status`——`_group_hint`（`scripts/atlas_workflow.py`）。退出码不变（`no_task_card` / 2），**不新增判据**；组确实存在，旧文案误导执行器以为卡没了。

**指针段瘦身（已落）**：「verify / finish 用具体卡号」那条**删除**（已由 A 完全 carry）；「重跑必须带同一份 `--tasks`、缩组只删末尾」压成半句（工具已对孤儿出 WARN）。指针段现在只留工具 carry 不了的：同树一次一张卡（B-2 全绿污染无机器信号）、留痕落点（没有工具会提醒写）、小需求别硬拆 / 范围提醒 / status 导航。

**B（撤回）**：原计划给「重跑会让在途子卡不复现」加 fail-closed。自查发现**缺口被我夸大了**——`_prune_orphan_cards`（`scripts/atlas_workflow.py:154-160`）本来就对「孤儿卡在途或含人工产物，保留未删」与「子卡本轮不再生成，未删除」两条出 WARN；且 fail-closed 会撞已测契约（`test_plan_prune_orphans_keeps_cards_with_user_content` 期望 `--prune-orphans` 下 rc=0 且含 `work/` 的卡保留）。增量价值只剩措辞，不值得走完整慢车道批，**不做**。

**棘轮**：新增 1 条 `def test_`（`test_verify_and_finish_point_group_id_at_member_cards`）→ 平台夹具 3485→3486（四轨各插一节点）、`tests/platform_skips.json` baselines 3486、`shared/gates.md` 用例数 235→236、`docs/map/cli.md` 行数锚 1440→1461；golden 因指针段再变重录（8/8 复校全绿）。
