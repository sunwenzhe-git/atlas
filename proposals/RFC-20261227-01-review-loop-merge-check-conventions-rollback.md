# RFC-20261227-01 · 评审闭环三小件：合并后自动快检 / 审查派工带本仓约定 / 高风险审批确认可逆（r6）

- **状态**：**已落刀（2026-12-27）：实现 `9e6ff12`、golden 重录 `5714957`（8/8 PASS）、回填本批；已拍板原话「那就全部按你推荐的来」**。双路完整走到 r4：r1 A/B 均「修后通过」→ r2 双路复核均「修后通过」→
  r3 增量确认 A「通过」、B「修后通过」→ r4 B「修后通过」。**r5 之后 B 路因用量上限中断**，r5 / r6 的增量修订由主会话在临时仓
  实测后落笔、**未经独立复核**（缺口与补法见 §7.9–7.10，不冒充已评审）。
- **日期**：2026-12-27 · **owner**：@sunwenzhe
- **依据**：`proposals/ANALYSIS-20261227-02-claude-code-team-code-review-mechanism.md`（外部源 = Anthropic《How the Claude Code team does
  code review》，自述、数字未复核）；观察室 L76(b)「可逆性未单列」、L27「评审基准挂观察」；D234（`558026e`，自证型流程门退役）；
  `RFC-20261224-02`（流程减负）
- **分诊**：路径=慢车道方案｜改动面=慢车道（三件均触 `shared/` 或 `scripts/`）｜依据=触 `scripts/atlas_workflow.py`、
  `scripts/atlas_review.py`、`shared/independent-review.md`、`shared/layout.md`、`shared/closeout.md`、
  `patches/project-wiring/agent-pointer.md`、`tests/`
- **决议记录**：不适用（非门类：不新增门、不做 WARN→FAIL 升格、不新增退出码。件 1 是把既有检查挪到合并点执行并出声；
  件 2 只加指针，并写明「约定不是判级器」；件 3 是审批时的一句人读确认）
- **双评留痕**：r1 A 路 `proposals/REVIEW-20261227-01-a-review-loop-merge-check-conventions-rollback.md`（修后通过，2B+10M）；
  r1 B 路 `proposals/REVIEW-20261227-01-b-review-loop-merge-check-conventions-rollback.md`（修后通过，0B+11M）；
  r2 复核两路均「修后通过」、r3 增量确认 A「通过」/ B「修后通过」、r4 B「修后通过」、r5 B 中断（记录在 §7.3 / §7.5 / §7.7 / §7.9）
- **基线**：HEAD `ac36e77`
- **档位 / 车道**：三件均 **慢车道**（件 2、3 触 `shared/`，按定义慢车道，且 `shared/*.md` 属永远人工路径——
  `shared/closeout.md:87`；件 1 触 `scripts/` 运行时）。**零新机器门、零新报告字段、零新流程步、零新退出码**。
- **触发**：维护者 2026-12-27 对 `ANALYSIS-20261227-01` 待拍板 A 回「A 评估」

## 0. 一句话

补评审闭环上的三个漏点：并行分支合回主干后**不自动检查**、独立审查者**看不到本仓约定**、高风险改动审批时**没人确认过能不能撤**。
三件互不依赖、**可单拍**。

## 1. 现象与取证

### 1.1 外部源的三个机制（含与本文的偏离）

- **合并队列**（第 6 层）：落主干**之前**对着主干重跑全部检查，「两份各自通过的 PR 不能合起来把主干搞坏」。
- **`REVIEW.md` + 说明文件约定**（第 1 层）：业主写清这片代码里什么算失败；审查者既标**违反约定**的代码，也标**让某行约定过时**的改动。
  原文另有「We check separately whether the reviewer actually follows it」——**本文刻意不采**（见 §3）。
- **PR 模板「怎么撤」**（第 4 层，适用全部 PR）+「You land it, you own it」节的「Everything is reversible」：agent 可以填，
  **发起改动的人签字**。

### 1.2 Atlas 现状（逐条实核，HEAD `ac36e77`；r1 两路评审已逐行核对）

- **件 1**：`scripts/atlas_workflow.py:2302-2344`——`worktree merge` 的两条成功路径（普通合并 `:2307-2313`、自动并集 `_index`
  后提交 `:2326-2336`）在文本模式下只打印「合并后请跑 `atlas_check --fast`」，JSON 模式下无任何提醒；合并后**没有任何自动检查**
  （`refresh_structure` 只在 `init` 跑，`:2286-2291`）。`patches/project-wiring/agent-pointer.md:21` 与
  `docs/guide/quick-start.md:149` 也只写了「合完跑 `atlas_check --fast`」。
  - 退出码是封闭分配 `0 / 1 / 2 / 130`（`_support/workflow_causes.py:27-31`，「4–129 与 131+ 不分配」；r1 草案建议的 `3` 是刚随预算门
    退役的码——已撤回）。
  - 合并未禁快进（`:2306` 无 `--no-ff`）：主干未动时合并就是快进，**没有合并提交**。
  - 源仓 `.atlas/` 下**没有** `scripts/atlas_check.py`（只有 `deferred.json / runs / tasks`），装配副本只存在于采纳仓。
  - `atlas_check --fast` 在源仓（未装配态）实测 0.2 秒（多数校验器 SKIP）；采纳仓耗时未测。`--fast` **不含项目测试**
    （`scripts/atlas_check.py:17`）；`verify` 也不跑项目测试（`shared/independent-review.md:228`）。
- **件 2**：约定 `.atlas/spec/conventions/<topic>.md` 只在 **dispatch 时注入实现者**（`_support/workflow_dispatch.py:131` 经
  `select_specs`；`:141` 是「沉淀」提示而非注入点；契约 `shared/layout.md:101-116`）。且实现者侧「约定至多补 1 份」——
  结构规范命中满 3 份时实现者拿到 0 份约定（`_support/workflow_context.py:319-327`）。独立审查的派工单只有「独立性 / 范围边界 /
  权威输入 / 探索预算 / 增量复审覆盖」（`scripts/atlas_review.py:461-482`），全文件无约定接线；审查执行器配置只有
  `executor / cli / llm`（`shared/stack-profile.md:102-106`）。
  - 约定文件在真实采纳仓里多数在子目录（兄弟仓只读旁证：18 份非派生约定里 17 份在子目录），`load_specs` 本身是递归的
    （`_support/workflow_context.py:150`）。
  - 机制文档的「触及申报判决面」已随 D234 整删（`DESIGN.md:702`），**不能引作现状**；项目级约定同样没有任何审查侧对应物。
- **件 3**：`shared/closeout.md:71-88` 步骤 3 风险定档只规定「要几个人批」，没有「能不能撤」；`independent-review.md` §10.4 三问里
  也无可逆性。观察室 L76(b) 记的是「**审查维度**没有单列可逆性」。

### 1.3 为什么现有机制接不住

- 件 1：`finish` / `verify` 审的是**本 worktree** 的暂存面；合并后的主干是新的内容组合，那个点上没有门。
- 件 2：独立审查的「三问」是通用问题；约定是「本仓自己的做法」。实现者是否照做没有检查点，约定与代码脱节也没人发现。
- 件 3：能不能撤是判断类内容，工具 carry 不了，只能由负责人确认；而现有审批要求里没有这一问。

## 2. 设计

### 2.1 件 1 — `atlas workflow worktree merge` 合并后自动快检【慢车道】

- **以前**：合完（文本模式）打印一句提醒，靠人记得去跑检查。
- **以后**：两条成功路径合并完成后，自动跑一次快检并把结果出声；`--no-check` 显式跳过。
  - **检查器定位**：优先装配副本 `.atlas/scripts/atlas_check.py`；缺失则回落到**运行脚本同目录**的 `atlas_check.py`
    （`HERE = Path(__file__).resolve().parent`，`scripts/atlas_workflow.py:47`）——采纳仓与源仓态通吃（装配态下两者是同一文件）；
    两处都没有 ⇒ 打印「未找到 `atlas_check.py`，已跳过合并后快检」，退出 0。
  - **调用**：`--root <root> --fast --json`，读结构化 `rows[]`（不靠文本行切分）；**带超时与进程组清理**（复用
    `_support/workflow_verify.py:315-331` 背后的 `proc_group.run_with_group_kill` 原语；`worktree` 属 mutating，子进程卡住不得阻塞写链）。
    超时秒数用**具名常量**，初值与 `verify` 的 `--check-cmd` 同源（现为 1800 秒，`scripts/atlas_workflow.py:1598`），
    落刀时可按快检实测量级下调。
  - **输出**：文本模式在「已合并」之后追加「合并后快检：`<status>`」+ 全部 FAIL 行（门名 + 摘要）+ 一行撤销提示（见下）。
    JSON 模式追加键 `post_merge_check: {status, fails[], duration_ms, revert_hint}`
    （`--no-check` ⇒ `status: "skipped"`；检查器缺失 ⇒ `status: "unavailable"`）。
    用法说明写明：**输出为 JSON 对象即「已合上」**（`--dry-run` 无视 `--json` 直接打印文本，`:2303-2305`；
    合并失败时 JSON 模式无输出——既有行为，`:2337-2344`）。
  - **撤销提示分档**：合并前记下 `pre`（HEAD）、分支末端 `tip`（`git rev-parse <branch>`）与是否已有未完成合并（`MERGE_HEAD`）。
    **快进判定 = 合并后 HEAD 的提交号等于 `tip`——不按父提交数判**（分支先合过主干再合回时，主干会快进到一个本身是
    合并提交的 HEAD，按父数判会给错方向）。按序判：
    ⓪ `HEAD == pre` ⇒ 本次**没有改动主干**（对已并入的分支重跑 merge，git 报「Already up to date」仍退出 0）⇒ **不给撤销命令**，
       提示「主干未变化，无需撤销」（否则主干其后有新提交时会被误判成真合并，提示指向一笔无关提交）；
    ⓪′ 合并前已有未完成合并且 `MERGE_HEAD ≠ tip` ⇒ **不给撤销命令**，提示「主干上有一个别的未完成合并，先处理」
       （重跑 merge 时 git 因未解文件退出 128，现有自动并集路径会把那个合并提交掉——既有行为不改，但提示不能跟着报错分支）；
    ① 真合并（HEAD ≠ `pre` 且 ≠ `tip`，本次产生了合并提交）⇒ `git revert -m 1 <merge-sha>`；
    ② 快进（`HEAD == tip`）**且区间 `pre..HEAD` 内不含任何合并提交**（`git rev-list --merges --count` 为 0）⇒
       `git revert <pre>..HEAD`；
    ③ 快进且区间内含合并提交（含 HEAD 本身是合并提交）⇒ **不给自动命令**，提示「主干快进后的区间含合并提交，无法一步
       revert，请人工确认回滚范围」——**临时仓实测**（git 2.50.1）：区间 revert 会**先撤掉合并提交之前的提交、再在合并提交处
       报错中止**（退出 128，撤一半）；`-m 1` 则会撤错方向。
  - **退出码**：零新码。合并成功且无 FAIL ⇒ `0`；合并成功但快检有 FAIL ⇒ `EXIT_GATE_FAIL`（`1`）；合并失败路径**不变**。
    「没合上」与「合上了、主干红」靠输出区分（文本行 / JSON 的 `status: "merged"` + `post_merge_check`）。
  - **披露**：快检红时同屏写明「`--fast` 不含项目测试」。
  - **不做**：不回滚合并、不扣预算、不写门册、不改 `finish` / `verify` 语义、不改合并方式（不强制 `--no-ff`）。
- **与外部源的偏离**：合并队列是落主干**之前**的闸；本件是落主干**之后**的探测器。理由：Atlas 的 `worktree merge` 是本地
  `git merge`，没有队列设施；能做到的形态是「合并即检出 + 给出一步撤销」。
- **治什么病**：两张卡在各自 worktree 里都绿，合回主干后互相破坏，只能等下次有人手跑检查或发版闸才发现。
- **谁感觉到**：用 worktree 并行的人。合并命令多等一次快检；主干红当场知道，并拿到撤销命令。
- **落点**：`scripts/atlas_workflow.py`（merge 两条成功路径 + `--no-check` + JSON 键 + 撤销提示 + 用法说明）；
  `agent-pointer.md:21`、`docs/guide/quick-start.md:149` 文案同步；golden 重录。

### 2.2 件 2 — 审查派工单带「本仓约定」指针【慢车道】

- **以前**：约定只给实现者看（而且至多 1 份）；审查者不知道本仓有哪些约定。
- **以后**：`atlas review` 产派工单时，按范围内的文件路径列出命中的约定文件**指针**。
  - **范围来源**：`scope_candidates`（`scripts/atlas_review.py:1198-1201`，含其他卡的暂存文件，可空）——给了 `task_paths` 时先取交；
    候选拿不到 ⇒ 写「候选不可得，未列约定」（与「未命中」分开写）。
  - **选法**：复用 `_support/workflow_context.py` 的 `load_specs`（递归）与 `hit_path`，不另写 glob 引擎；只留 `conventions/` 下的约定
    （排除派生件 `testid.md`），**不与结构规范抢位**；排序沿用 `select_specs` 既有的具体度优先键（`:319`）；上界 3 份；
    零命中 ⇒ 写「本仓约定：未命中」。
  - **义务两条**，单源写在契约 §10.1（比照 `_load_focus_questions_text`，`scripts/atlas_review.py:186-200`，由派工单从契约抽取）：
    ① 实现代码偏离某条约定 ⇒ 可写 finding（`category: maintainability`，证据链指到 `conventions/<topic>.md:<行>`）。
       **约定只是证据源，不是判级器**：本件不改判级。仅因偏离约定、无实质影响的，应定为 `Minor`（**定为 Minor 时不阻断收口**；
       `_support/review_policy.py:361-378`：仅 Minor ⇒ PASS）；要升 Major / Critical，须满足 §10.4 既有的可达性义务——
       审查者若仍定 Major，按既有口径阻断，那不是本件加的门。
    ② 本次改动让某条约定过时 ⇒ 在 `cli.json.warnings` 追加一条 `{file, type: "convention_stale", message}`
       （转换器只收 dict，`scripts/cli_review_convert.py:166`，字符串会被静默丢弃）；**不改约定文件**（改已有约定走 `layout.md` §4.1 的
       diff 展示 + 用户确认）。
  - **探索预算**：`≤ N + 8` → `≤ N + 8 + k`（k = 列入的约定份数，k ≤ 3）；`scripts/atlas_review.py:475` 与契约
    `shared/independent-review.md:243`（§10.4）同改。
  - **`cli` 执行器 / 显式 `--background`**：显式传入的 background 原样收编（`scripts/atlas_review.py:327-335`），不注入约定节；
    自动生成的 background 加同一节。
  - **不做**：不新增 `cli.json` / `review.json` 字段；不加「审查者是否遵守」的形态门；**不引导新写 `conventions/review.md`**
    （约定仍受 §4.1 约束：复现 ≥2 次才写、禁通用编码风格——`shared/layout.md:105,108`）。「业主审查指引」的原形态见 §5-Q5。
  - **不是 D234 回潮**：D234 删的是「作者自写申报 + 机器门」；本件的申报方是**独立审查者**，且只是 `warnings` 里的一条信息，
    不产生门、不抬状态。
  - **不越界**：约定面已逐出通用编码风格（D35，`shared/layout.md:108`），指针不会把审查者拖去挑风格。
- **治什么病**：约定写了只约束实现者、没人核对；约定和代码对不上也没人发现。
- **谁感觉到**：审查子代理多读至多 3 份短文件；维护者在 `warnings` 里看到「约定待同步」。
- **落点**：`scripts/atlas_review.py`（派工单「本仓约定」节 + 预算 `+k` + 自动 background 同节）；`shared/independent-review.md`
  §10.1（义务两条单源）与 §10.4（预算）；`shared/layout.md` §4.1 加一句「约定同时是独立审查的输入」。

### 2.3 件 3 — 高风险审批确认可逆【慢车道】

- **以前**：风险定档只规定要几个人批，不问能不能撤。
- **以后**：`shared/closeout.md` 步骤 3 表「审批要求」列，两格各加一句（用词沿用契约既有的「负责人」，`shared/closeout.md:78`）：
  - **中风险**格：「+ 负责人确认可一步 revert」。
  - **高风险**格：「+ 负责人确认可逆性；不能一步 revert 的（如数据迁移、对外契约变更等），由实现方起草撤销步骤、负责人确认，
    **随落主干那笔提交的说明落盘**」。
  - **载体**：能一步撤的，载体就是负责人的那一次审批回复，不新增机读面；不能一步撤的，载体 = **落主干那笔提交的说明**
    （快进时没有合并提交；在盘、可检索）。不进任务卡 schema。
  - **形态**：写进既有表格单元格，不新起 `### 步骤 N`、不加表行（`scripts/closeout_derive.py:146-154` 的派生约束）。
  - **起草与确认分离**：实现方（agent）起草，负责人确认——与原文「agent 填、发起人签」同构。
  - **不做**：不加机器门（可逆性机器判不了真假）。
- **与外部源的偏离**：原文的 PR 模板适用全部 PR；本件收窄到中 / 高风险，且只有高风险里不能一步撤的才要求写步骤。
- **与观察室 L76(b) 的关系**：**部分承接，不核销**——L76(b) 说的是「审查维度未单列」，本件不加审查维度，原句落刀后仍为真。
  是否以本件的「审批确认」形态替代「审查维度增列」= 换形结案，需维护者签字（§5-Q4）；未签字则 L76(b) 原样保留。
- **治什么病**：出问题时才发现没人提前想过怎么撤。
- **谁感觉到**：维护者在中 / 高风险审批时多答一问。
- **落点**：`shared/closeout.md` 步骤 3 表 + 措辞钉。

### 2.4 证伪条件（owner = @sunwenzhe；期限 = 2027-03-31）

| 件 | 反方 | 证伪条件 |
|---|---|---|
| 2 | 约定已注入实现者，审查者再读是重复成本 | playground 实测审查者读约定后 finding 总数上升但「偏离约定」类 finding 为 0 ⇒ 本件无收益，退回 |
| 1 | 合并后总会有人手跑检查，自动快检多余 | 至期采纳仓合并后检查全靠手跑且从未漏过 ⇒ 本件只是省一次手敲，保留不扩 |
| 3 | 流程增重，与 `RFC-20261224-02` 相反 | 至期连续 5 次高风险审批里可逆性确认都是「revert 即可」且从未出现过不能一步撤的改动 ⇒ 判无信息量，撤回 |
| 整体 | 外部源数字全是自述 | 三件不依赖任何自报数字，只借机制形态；且都是 Atlas 已有设计的自然延伸 |

### 2.5 代价与兼容

- 件 1：合并命令多一次快检耗时（源仓实测 0.2 秒；采纳仓未测）；`atlas_check` 会写 `.atlas/runs/check-events.jsonl` 等事件日志——
  采纳仓是否忽略该目录未核（本仓 `.gitignore:9` 已忽略），落刀前核（§5-Q2）。
- 件 2：旧派工单不受影响；无 schema 变更；审查预算上浮至多 3 次读取。
- 件 3：纯增量措辞；存量审批不追溯。

## 3. 不做什么

- 不引入 findings 投票验证 / 反思过滤（在案否决：`ANALYSIS-20261122-01` §7 RFC-B）。
- 不引入审查深度分档（在案不抄：同上 §6.2-5）。
- 不引入「数字变差自动收紧审批」（源头自己未做；与自动化不改契约的硬边界冲突）。
- 不加「审查者是否遵守约定」的形态门（原文有此做法；提一句就能满足的门 = D234 已裁删的自证型流程门）。
- 不加任何新机器门、新报告字段、新流程步、新退出码；不改合并方式。

## 4. 改动面清单（若拍板落）

| 件 | 文件 | 内容 |
|---|---|---|
| 1 | `scripts/atlas_workflow.py` | merge 两条成功路径后加快检；`--no-check`；JSON 键；检查器定位与回落；两种撤销提示；超时常量；用法说明 |
| 1 | `patches/project-wiring/agent-pointer.md:21`、`docs/guide/quick-start.md:149` | 文案同步（「合完跑 atlas_check --fast」→「merge 自动快检，红会出声并给撤销命令」） |
| 1（可选） | `scripts/atlas_verify.py` | 仅当行解析需抽成单源 helper 时连带；否则不动 |
| 2 | `scripts/atlas_review.py` | 派工单「本仓约定」节；范围取交；自动 background 同节；预算 `+k` |
| 2 | `shared/independent-review.md` §10.1 / §10.4、`shared/layout.md` §4.1 | 义务两条单源；预算；「约定同时是独立审查的输入」 |
| 3 | `shared/closeout.md` 步骤 3 表 | 中 / 高风险两格加可逆性确认 |

**联动税**（r1-A M10 补齐）：三件所触文件均在装配 golden 内（`proposals/RFC-20261103-04-installer-golden/fresh.json` 含
`closeout.md` / `layout.md` / `independent-review.md` / `atlas_review.py` 哈希）⇒ **三件都要重录 golden**；行数锚
`docs/map/cli.md:19`（`atlas_workflow.py` 2535）与符号锚；新增测试函数的 `〔数:用例数〕` 与四轨平台夹具
（`scripts/sync_artifacts.py` 一键对齐）；`CHANGELOG.md` 两处；`shared/single-source.md` 登记行（件 2 义务单源在 §10.1）。

## 5. 前置问题

- **Q1**（件 1）检查器回落到源包路径是否可接受——建议是；否则源仓每次合并都是「跳过」。
- **Q2**（件 1）采纳仓若未忽略 `.atlas/runs/`，合并后快检会弄脏工作树——落刀前核 7 个采纳仓的 `.gitignore`；未忽略的仓在快检输出里提示。
- **Q3**（件 2）约定上界 3 份是否合适（实现者侧至多 1 份；审查者侧独立计数）。
- **Q4**（件 3）是否以「审批确认可逆」换形结掉观察室 L76(b)——建议：是（签字后 L76 追加核销行）；否则 L76 原样保留。
- **Q5**（件 2）原文 `REVIEW.md` 的原形态（业主专门写给审查者的指引）：**落刀期更正（2026-12-27）**——初稿误以为它与约定契约的
  触发条件、禁区冲突；实核 `shared/independent-review.md` §10.5（D131，2026-10-21）**早有该形态的契约**：
  `product/reviews/REVIEW-<域>.md`（可选、按指针注入 background；模板 `templates/reviews/README.md` 已随 `install.py:1272` 装配）。
  但**契约有、实现无、使用零**（`scripts/atlas_review.py` 全文无 `reviews/REVIEW` 接线；本机采纳仓 0 份）⇒
  维护者 2026-12-27「缺口你就直接看了呗」⇒ **落刀同批接线修复**（见 §8）；§10.5 补注入规则：
  资产根 `reviews/` 下全部 `REVIEW-*.md` 按文件名排序列为指针（`<域>` 只作命名约定，不做路径匹配）。
- **Q6** 三件是否单拍——建议是（互不依赖；件 1、2 文件级零交集，仅共享联动税）。

## 6. 验证与测试

- 件 1（`tests/test_atlas_workflow.py`）：① 临时仓两分支各自绿、真合并（有合并提交）后红 ⇒ 退出 1、输出含首个 FAIL 行与
  `git revert -m 1`；①b **快进、且区间内无合并提交，后红 ⇒ 提示为 `git revert <pre>..HEAD`**；①c **分支先合过主干再合回
  （主干快进到一个合并提交）后红 ⇒ 不给自动命令、提示人工确认**；①d **对已并入的分支重跑 merge（「Already up to date」）后红 ⇒
  不给撤销命令、提示「主干未变化，无需撤销」**；①e **快进到普通提交、但区间内含更早的合并提交，后红 ⇒ 不给自动命令**
  （临时仓实测：此时区间 revert 会先撤掉合并提交之前的提交、再报错中止）；①f **主干上留着别的分支的半截合并时重跑 ⇒ 不给撤销命令、
  提示先处理那个合并**；② **良性合并 ⇒ 退出 0 且「合并后快检：ok」**
  （防恒红噪声）；③ `--no-check` ⇒ `skipped`、退出 0；④ 检查器两处都缺 ⇒ `unavailable`、退出 0；⑤ 装配副本缺失、源包在 ⇒
  用源包；⑥ 超时 ⇒ FAIL 且进程组已清理。
  **负断言**：摘掉快检调用 ⇒ ① 必红（断言失败，非导入错误）；把快进判定改成按父提交数 ⇒ ①c 必红；
  去掉 `HEAD == pre` 这一档 ⇒ ①d 必红（主干其后有新提交时会给出指向无关提交的撤销命令）；
  去掉「区间不含合并提交」这一条件 ⇒ ①e 必红。
- 件 2（review 测试文件）：① 命中 ⇒ 派工单含指针节且文件存在；② 零命中 ⇒ 「未命中」；③ 无候选 ⇒ 「候选不可得」；④ 命中 >3 ⇒
  截断并注明；⑤ `testid.md` 不入；⑥ 子目录约定可被找到；⑦ `convention_stale` warning 为 dict 且**转换后仍可见**；
  ⑧ 显式 `--background` ⇒ 无该节。**负断言**：删掉指针生成 ⇒ ①⑦ 必红。
- 件 3：措辞钉（契约一致性单测，比照既有 closeout 措辞钉）。
- 批末：四段对拍（基线 GREEN → 注入反事实 RED → 逐字节还原 → GREEN）；三件套
  `pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q`；
  全量 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q`；`atlas_check --fast`。
- **确认门申报**：件 1 改 `patches/project-wiring/agent-pointer.md`、三件均改 `shared/*.md`，属 `shared/global-rules.md` §7
  「必须先获得用户明确确认」的四类——**维护者对本 RFC 的拍板即该确认**，落刀批不再另问。

## 7. 评审记录（r1 → r6）

### 7.1 r1（冻结正文 SHA-256 前缀 `91958e4c9286`，基线 `ac36e77`）

- A 路（证据与设计）：**修后通过**，2 Blocker / 10 Major / Minor 若干 → `REVIEW-20261227-01-a-…`
- B 路（反方）：**修后通过**，0 Blocker / 11 Major / Minor 若干 → `REVIEW-20261227-01-b-…`
- 两路独立收敛于同五处：退出码 `3` 撞闭集；源仓无装配副本；`RFC-20261123-01` 已随 D234 删除；`conventions/review.md`
  撞约定契约；件 3 车道标错且不是 L76(b) 升室。B 路撤回的反方（不翻 D100 / `RFC-20261220-02` / D234 / 防复读机裁决；
  件 1 不属「自动化替人做决定」；三件均无既有等价物）见其报告 §4。

### 7.2 r1 → r2 四分法处置

| 意见 | 处置 | 落点 |
|---|---|---|
| A-B1 / B-M11 引已退役的 `RFC-20261123-01` 当现状 | **必修·采纳** | §1.2 改为「已随 D234 整删，不能引作现状」；§2.2 写明不是 D234 回潮 |
| A-B2 / B-M1 退出码 `3` 撞闭集 | **必修·采纳** | 零新码：快检红 ⇒ `EXIT_GATE_FAIL` |
| A-B2 附带「合并失败改判 `EXIT_USAGE`」 | **否决** | 改既有行为无必要（B 路亦建议用 1、靠 JSON 区分）；合并失败路径不变。A 路复核认可该否决 |
| A-M1 / B-M5 `atlas_verify` 口径三处不符、`warnings` 形态 | 采纳 | `--fast --json` 读 `rows[]`；warning 定为 `{file,type,message}` dict + 转换后可见测试 |
| A-M2 / B-M2 源仓恒跳过 | 采纳 | 回落运行脚本同目录的 `atlas_check.py`；两处都缺才跳过 |
| A-M3 无超时且在写锁内跑 | 采纳 | 复用 `proc_group.run_with_group_kill` 原语（超时 + 进程组清理） |
| B-M3 外部源时序译反、缺撤销提示、未披露 `--fast` 不含测试 | 采纳 | §2.1 写明「合并前闸 → 合并后探测器」的偏离理由；红时给撤销提示；披露 `--fast` |
| A-M5 派工时拿不到实审路径 | 采纳 | `scope_candidates` 与 `task_paths` 取交；「候选不可得」与「未命中」分写 |
| A-M6 / B-M7 `conventions/review.md` 撞 §4.1 | 采纳 | 删去该引导；原形态转 §5-Q5 挂观察 |
| B-M4 义务①会变成隐形阻断门 | **采纳（设计级）** | 写明「约定只是证据源，不是判级器」；纯偏离应定 Minor |
| A-M4 / B-M6 选法措辞与排序 | 采纳 | `load_specs` 递归；排序沿用既有具体度键 |
| A-M7 / B-M11 件 3 车道 | 采纳 | 三件均慢车道；`shared/*.md` 属永远人工路径 |
| A-M8 / B-M9 件 3 不是 L76(b) 升室 | 采纳 | 改「部分承接、不核销」；换形结案需签字（§5-Q4） |
| A-M9 确认门未申报、「需求发起人」是新词 | 采纳 | §6 末申报确认门；改用「负责人」 |
| B-M8「收口报告」无指名载体 | 采纳 | 能一步撤的载体 = 负责人审批回复；不能一步撤的载体 = 合并提交说明 |
| B-M10 件 3 信息密度 | 采纳 | 条件式：只有高风险里不能一步 revert 的才写撤销步骤 |
| A-M10 联动税漏项 | 采纳 | §4 补 golden 三件 / §10.4 / quick-start / `cli.md` / CHANGELOG / single-source |
| B Minor 头部缺「分诊」「决议记录」；§4 漏 `atlas_verify.py`；证伪条件缺 owner 与期限 | 采纳 | 头部补两行；§4 列为可选；§2.4 补 owner 与期限 |
| B Minor 外部源三处失准（「一切可逆」位置 / PR 模板适用面 / 漏「单独核查遵守」） | 采纳 | §1.1 逐处更正并写明刻意不采 |
| A Minor「都只打印」过宽 | 采纳 | §1.2 改为「文本模式只打印；JSON 模式无提醒」 |
| B Minor 件 3「写不出按高风险」对高风险档是空话 | 采纳 | 删去该句 |
| B Minor 件 1 测试补「良性合并应绿」 | 采纳 | §6 ② |
| 存疑 | 无 | — |

### 7.3 r2 复核（冻结正文 SHA-256 前缀 `9ab25e05217e`，基线 `ac36e77`）

- A 路：**修后通过**——r1 的 2 Blocker + 10 Major **全清**；r2 新增 1 Major（快进合并的撤销提示不完整）+ Minor 2（超时秒数未写；
  「审批人」在 `shared/`、`rings/` 零命中，不是既有用词）。
- B 路：**修后通过**——r1 的 11 Major **全清**；新增 1 Major（同上，B 自认该句源自其 r1 建议、当时未想全）+ Minor（封顶措辞的软口 /
  不能一步撤那支应落盘 / 用法应写明「有 JSON 即已合上」/ 件 3 条件式与高风险档定义重叠、未标「如 / 等」、未写谁起草 / 超时值）。
- 其余实核（两路）：装配态下回落路径与首选是同一文件（`bin/atlas.js:497-503`），回落正确；r2 新引行号全部属实；
  三件所触文件均在装配 golden 内；自动快检不与「执行串行」门撞锁。

### 7.4 r2 → r3 处置

| 意见 | 处置 | 落点 |
|---|---|---|
| A / B 新 Major：快进合并时 `git revert -m 1` 只回退末端一个提交 | **必修·采纳** | 合并前记 `pre`；有合并提交给 `-m 1`，快进给 `git revert <pre>..HEAD`；补用例 ①b |
| A Minor 超时秒数未写；B Minor 超时值未定 | 采纳 | 具名常量，初值与 `verify` 的 `--check-cmd` 同源，落刀时可下调 |
| A Minor「审批人」不是既有用词 | 采纳 | 全文改用「负责人」 |
| A / B 封顶措辞的软口（「可维护性」与 category 同名；应说明定为 Minor 时不阻断） | 采纳 | §2.2 ① 改为「本件不改判级；应定 Minor；定为 Minor 时不阻断；升 Major 须满足 §10.4 可达性义务」 |
| B Minor 不能一步撤那支的载体应落盘 | 采纳 | 载体 = 合并提交说明 |
| B Minor 件 3 条件式与高风险档定义重叠、未标「如 / 等」、未写谁起草 | 采纳 | 中风险格只写「确认可一步 revert」；撤销步骤只留高风险格；标「如 / 等」；写明实现方起草、负责人确认 |
| B Minor 用法应写明「有 JSON 即已合上」 | 采纳 | §2.1 输出条 |
| 存疑 | 无 | — |

### 7.5 r3 增量确认（冻结正文 SHA-256 前缀 `4bfdf2169e55`，基线 `ac36e77`）

- A 路：**通过**——§7.4 的四条全清；无新增 Blocker / Major；1 条落刀注记（Minor）：「产生了合并提交」怎么判没写——
  分支先在 worktree 内合过主干再合回，是快进，但 HEAD 父提交数为 2；按父数判并执行 `git revert -m 1` 会退出 0 且撤错方向。
- B 路：**修后通过**——§7.4 的五条全清；把同一边界情形判为 Major（修法相同：钉「合并后 HEAD 等于分支尖端」，写明该情形的提示，
  补一个夹具）；另 2 Minor：「有输出」有反例（`--dry-run` 无视 `--json` 直接打印，`:2303-2305`）；
  「合并提交说明」在快进批里不存在。

### 7.6 r3 → r4 处置

| 意见 | 处置 | 落点 |
|---|---|---|
| A 注记 / B 新 Major：快进判定不能按父提交数 | **必修·采纳** | §2.1 快进判定 = 合并后 HEAD 等于合并前分支末端 `tip`；提示分三种（真合并 / 快进 / 快进到合并提交不给自动命令）；§6 补用例 ①c 与负断言 |
| B Minor「有输出」有反例 | 采纳 | 改为「输出为 JSON 对象即已合上」 |
| B Minor 载体用词 | 采纳 | 「落主干那笔提交的说明」 |
| 存疑 | 无 | — |

### 7.7 r4 增量确认（冻结正文 SHA-256 前缀 `1e73dd4ad0d0`，基线 `ac36e77`）

- B 路：**修后通过**——快进判定与「输出为 JSON 对象」两条已清；载体条已改但高风险格内句漏改（未清）；
  新 Major（与 ① 同族）：对已并入的分支重跑 merge，git 报「Already up to date」仍退出 0、走成功路径——主干其后有新提交时
  `HEAD ≠ tip` 被判真合并，提示指向一笔无关提交（临时仓实测会真的撤掉它）；主干未动时提示空区间、报错。

### 7.8 r4 → r5 处置

| 意见 | 处置 | 落点 |
|---|---|---|
| B 新 Major：重复合并走成功路径，撤销提示会指向无关提交 | **必修·采纳** | §2.1 加第 ⓪ 档：`HEAD == pre` ⇒ 本次未改动主干，不给撤销命令；§6 补用例 ①d 与负断言 |
| B「未清」：高风险格内句仍写「合并提交说明」 | 采纳 | 改「随落主干那笔提交的说明落盘」 |
| 存疑 | 无 | — |

### 7.9 r5 增量确认（冻结正文 SHA-256 前缀 `92aaf2283335`，基线 `ac36e77`）——**B 路中断，未完成**

- B 路核到：§7.8 的两条修订文字已落（四档判定 `:84-92`、用例 ①d 与负断言 `:208/212-213`、高风险格内句 `:141`）。
- B 路在「一次性穷举四档判定漏网形态」时想到三种可能落错或撤不全的形态，其中两种需在临时仓实测；**随后子代理因 5 小时用量上限
  中断，未给出裁决**。A 路在 r3 已声明「注记随落刀带上，不必再开一轮」，r5 之后未再参与。
- **本节如实登记：r5 的修订没有得到 B 路的最终确认。**

### 7.10 r5 → r6 处置（主会话接手实测，**未经独立复核**）

| 意见 / 发现 | 处置 | 依据 |
|---|---|---|
| B 点到的形态 A：快进到普通提交，但区间内含更早的合并提交 | **必修·采纳** | 主会话临时仓实测（git 2.50.1）：`git revert <pre>..HEAD` **先撤掉合并提交之前的提交（已生成 Revert 提交）、再在合并提交处报错中止，退出 128**——撤一半，不是「报错中止、不动树」。⇒ 第 ② 档加条件「区间内不含任何合并提交」；③ 改为「快进且区间内含合并提交」并更正措辞；§6 补用例 ①e 与负断言 |
| B 点到的形态 C：主干留着「只剩 `_index.md` 未解」的半截合并时重跑 merge | **采纳（加第 ⓪′ 档）** | 主会话临时仓实测：重跑 merge 因未解文件退出 128，现有自动并集路径会提交那个合并。半截合并属于本分支时落第 ① 档、提示正确；**属于别的分支时**提示会报错分支 ⇒ 加 ⓪′（`MERGE_HEAD ≠ tip` ⇒ 不给撤销命令）；§6 补用例 ①f。现有合并行为不改 |
| 「Already up to date」返回 0 且 HEAD 不动 | 复核确认 | 主会话临时仓实测：rc=0、`HEAD == pre` ⇒ 第 ⓪ 档成立 |

**独立复核缺口（落刀批须补）**：r5 / r6 的增量修订没有第二双眼睛看过。落刀批把 §6 的 ①–①f 与负断言真跑通过，即视为补齐；
在此之前，件 1 的状态应读作「设计已双评到 r4，撤销提示的边界分档待测试坐实」。
**→ 已由落刀批补齐**：§6 的 ①–①f（含负断言 4 条 + 件 2 的 2 条）已实写并真跑，见 §8。

### 7.11 落刀后独立复核（2026-12-27，补 §7.9 缺口）

- 落刀并发布后（子代理换模型后额度恢复）请 r1 的 A 路评审对**最终落盘代码**复核：`_support/post_merge_check.py`
  （五档判定 / `run_check` / `render_text`）+ `scripts/atlas_workflow.py` 的 `_merged()` 接线 + post_merge 族测试（含 M419–M422）。
- 裁决：**通过**——五档顺序（noop → foreign_merge → unknown → merge `-m 1` → ff 区间 → manual）成立；快进用 `head == tip` 判、
  不按父提交数；`pre_merge_state` 先于 merge 取数；`_merged` 的退出码（FAIL ⇒ `EXIT_GATE_FAIL`；ok / unavailable / skipped ⇒ 0）
  与 JSON 键成立；合并失败路径未动；**无新 Blocker / Major**。
- Minor（3 条，**不修、记为已知**）：非 JSON 失败时文本模式不显示 `detail`；no-op 重跑仍打印「已合并」；
  ⓪′ 档防御性不可达（`MERGE_HEAD` 存在时 git 本就拒绝再 merge）。
- §7.9–7.10 的「r5/r6 增量未经独立复核」缺口至此关闭。

## 8. 落刀记录（2026-12-27）

- **拍板**：维护者 2026-12-27 原话「那就全部按你推荐的来」= 三件全落 + §5 六问全取建议值 + 观察室 Superplane 行 (b) 以件 3 换形结案。
  QUEUE：案 21 拍板行、已拍待落刀行、Superplane 换形结案行均已追加。
- **落地**（基线：并行会话当日两笔 `d376660`、`e79539a` 之上；**未提交**）：
  - 件 1：`_support/post_merge_check.py`（新：检查器定位 / `--fast --json` 读 `rows[]` / 超时 + 进程组清理 / 五档撤销提示 / 文本渲染）；
    `scripts/atlas_workflow.py`（`cmd_worktree` merge 两条成功路径 → `_merged()`；`--no-check`；JSON `post_merge_check`；用法说明）；
    `patches/project-wiring/agent-pointer.md:21`、`docs/guide/quick-start.md:149` 文案同步。
  - 件 2：`scripts/atlas_review.py`（`_conventions_pointers` / `_convention_section_lines` / `_load_convention_rules_text`；
    派工单与自动 background 的「本仓约定」节；预算 `N+8+k`）；`shared/independent-review.md` §10.1「约定对照」与 §10.4 预算；
    `shared/layout.md` §4.1；`shared/single-source.md` 登记行。
  - 件 3：`shared/closeout.md` 步骤 3 表两格。
  - 联带：`CHANGELOG.md` [Unreleased] 三条；`shared/gates.md` 计数、`docs/map/*` 锚、四轨平台夹具（`scripts/sync_artifacts.py` 产出）。
- **测试新增**：`tests/test_atlas_workflow.py` +13（237→250）；`tests/test_atlas_review.py` +11（48→59：约定 8 + 步骤 3 措辞钉 1 +
  §10.5 按域指引接线 2）。
- **四段对拍（负断言）7 条全 OK**（注入 → 断言红 → 逐字节还原（哈希一致）→ 复绿）：
  M-a 摘合并后快检调用；M-b 去「区间不含合并提交」条件；M-c 去 `HEAD==pre` 档；M-d 快进判定改按父提交数；
  M-e 摘派工单「本仓约定」节；M-f 去 `testid.md` 排除；M-g 摘掉 background 按域审查指引节。
  **M 编号未铸**——按 `_support/proc_group.py` 先例（bugs.md `9ebb7fc` 条「变异实测有效但未铸 M 编号」）记编号欠账，待巡检 / 下批补。
- **验证**：`sync_artifacts.py` 两轮（夹具 3332→3354→3356；gates 计数 `test_atlas_review.py` 48→57→59、`test_atlas_workflow.py` 237→250 ×2；
  地图锚 `atlas_workflow.py` 2557→2576、共享内核 45→46）；三件套 41 passed；`test_atlas_workflow.py` + `test_atlas_review.py` 329 passed；
  首轮全量 `ATLAS_TEST_ENV=macos`：**3343 passed / 10 skipped / 1 failed**——唯一红 =
  `tests/test_duty_bug_families.py::test_current_real_file_baseline_frozen`：`bugs.md` 新条目的字段日期 2026-12-27 晚于冻结基准日
  2026-11-14，撞 D155「晚于当日」回退；按 2026-12-20 批先例改**零字段**（不写晚于基准日的日期）后该文件 22 passed；
  接入 §10.5 接线（+2 测试）再 sync（3356）复跑**全量 `ATLAS_TEST_ENV=macos`：3346 passed / 10 skipped / 14 subtests passed /
  0 failed**（11:29）；三件套 + `test_atlas_review.py` 100 passed 复核绿；`atlas_check --fast` OK；
  `release.py --check`（目标 `v0.7.0-beta.7`）：规范一致性 PASS + 批次预检 87 文件 PASS。
- **落刀期发现并同批修复**：`shared/independent-review.md` §10.5「按域审查指引（REVIEW 模板）」（D131）写明
  `product/reviews/REVIEW-<域>.md` 按指针注入 background、模板 `templates/reviews/README.md` 已装配——但
  `scripts/atlas_review.py` 无该接线、本机采纳仓 0 份：**契约有、实现无、使用零**。r1 评审与初稿所称
  「`REVIEW.md` 原形态与约定契约冲突 ⇒ 挂观察」不成立。维护者 2026-12-27「缺口你就直接看了呗」⇒ **同批接线**：
  `atlas_review.py` 新增 `_domain_review_guidance_pointers` / `_domain_guidance_section_lines`，自动 background 加
  「## 按域审查指引（§10.5，可选）」节（资产根 `reviews/` 下全部 `REVIEW-*.md` 按文件名排序列为**指针**、不复制正文；
  无文件显式写「无（缺文件 = 合法降级）」；显式 `--background` 原样收编不注入）；§10.5 契约补注入规则；
  `tests/test_atlas_review.py` +2（`test_background_includes_domain_review_guidance_pointers` /
  `test_background_without_domain_review_guidance_declares_none`）；`bugs.md` 曾记开放条、同批修复后撤条（未提交即删）。
  §5-Q5、`ANALYSIS-20261227-02` 与观察室行同步更正。
- **提交与核销**：实现 `9e6ff12`（19 文件，+813/−34）→ golden 重录 `5714957`（基于 `9e6ff12` 干净树；
  `harness.py --record/--check --installer install.py` 8/8 PASS；`installer` 标签保持 `python3.12`）→ 回填提交
  `d9e6a2d`（proposals + QUEUE 核销行 `RFC-20261227-01｜落刀状态：已落｜落刀提交 9e6ff12 / 5714957`）→ 计数补正 `eb63ee6`。
- **发布（2026-12-27，维护者「提交推送并发布」）**：`release.py --auto` 升版 `60d1bdf chore(release): v0.7.0-beta.7` 并推 main；
  派发全量闸（`workflow_dispatch`）时**两个 Windows job 挂 2 条 `tests/test_copy_drift.py`** —— 并行会话 `d376660` 遗留的
  **Windows CRLF 夹具**（`write_text("...\n")` 写成 `\r\n`，期望值却是 `sha256(b"...\n")`；与本批无关，POSIX 一次过、Windows 其余 1095 条全过）
  → `23406c3` 改 `write_bytes`（落盘 LF）修 → 推 main → `release.py --publish-only 0.7.0-beta.7` → 三轨全绿 →
  tag `v0.7.0-beta.7`（→ `23406c3`）→ npm `beta`/`latest` 均为 `0.7.0-beta.7` → GitHub Release 已建。
