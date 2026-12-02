# ANALYSIS-20261202-01：四款多 Agent 工作台横评（Rex / Herdr / T3 Code / Orca）机制评估

> 状态：**已单评·修后通过·待拍板**（判不立 RFC；单评审人一轮，意见处置见 §评审记录）
> 来源：公众号「老丁888」《Rex、Herdr、T3 Code、Orca：四款多 Agent 工作台横评》（2026-12-01 06:30 CST 发布；对 YouTuber lustoykov 评测视频的**二手转述**）
> 入口：https://mp.weixin.qq.com/s/RlGqTXuz4FQ1QTXKkoMoRg
> 原始素材：Don't Waste Time, Here's Which One You Should Choose (Herdr, Orca, Rex, T3 Code)（视频，**未看**）
> 取证底稿：`archive/2026-12-02/article-eval-multi-agent-workbench/work/`（正文抽取、4 张截图实物、provenance）
> 初判：**判不立 RFC**。文章是体验层产品横评（会话 / 终端 / 机器 / UI），机制面 6 族逐一对照：3 族 Atlas 已有等价物（进度探针 / 仓库内账本 / 派工退出码），2 族落在已判「不预立」的同一域（人机异步回收面 = plannotator 行 + LoopForge 行；并行隔离 = 无 Atlas 侧消费实证），1 族属宿主层不可达（token 用量）。定位面一句话（**本备忘判断，非事实断言**）：本篇可证的只是这四款都把「一人同时管多个 Agent」当默认假设；若该形态成立，判分面的需求随之放大——工作台管的是线程存活，不是产出对错。

## 核错摘要

| 文章口径 | 核验结果 | 采信方式 |
|---|---|---|
| 四款都能开多个 Agent、连远程机器、手机接管 | 正文确认；属评测者归纳 | **未独立复核**（四款产品官网 / 仓库 / 许可证均未核到，文中无链接） |
| Orca 新建 Agent 时自动创建新 worktree，分支名明确标着 | 截图 #36 实物：「Create worktree」对话框（Project / Run on / Create From `origin/main` / 名称栏提示 `Type a name, #1234, branch, GitHub, GitLab, or Jira URL` / Agent 可选） | 截图实物已读 |
| 「kanban 风格的 Agent 仪表盘」 | 截图 #31 实物：三列 **NEEDS YOU / WORKING / DONE**（正文未提 NEEDS YOU 列） | 截图实物已读（正文缺帧，截图补） |
| DONE 卡片内容 | 截图 #31：每张 DONE 卡正文是 Agent 的总结句（「Claude: …」）+「⏸ 12m」类时间标记 | 截图实物已读 |
| DONE 卡附带标签 | 截图 #31：每张 DONE 卡下方有分支 / 运行标签（读作 `main` / `extension` / `Run gpt 6 2` 等） | 截图实物已读；**标签语义未核** |
| Orca 会话条目存内部数据库 | 截图 #34 画面内 Agent 自述：`entries are stored in Orca's internal database (agent-session-domain.db)`、`editing it could corrupt sessions`、CLI 无移除聊天条目的命令 | 截图实物已读；**属 Agent 自述非官方文档，未独立复核** |
| 截图 #34 其余信息 | 左栏每行即一个 worktree（其下挂已停聊天）；Agent 自述清停用聊天需「control Orca's window」并要 macOS Accessibility + Screen Recording 权限 | 截图实物已读 |
| T3 Code「ADHD 侧栏」活动流 | 正文确认；截图 #27 实物为 Labs 开关「Boring sidebar (group by project)」，说明文字含 `Snoozed and Settled stay below the folders` | 截图实物已读；Snoozed / Settled **词义未核** |
| T3 Code 侧栏其余条目 | 截图 #27 左侧导航：Browser / Devices / Scheduled tasks / Projects / Source control & issues / **Worktrees** / Environments / Sharing & access / Archive；Labs 含 **Guest links**（`Share a thread with a guest who watches it live in a browser and sends messages you approve`） | 截图实物已读 |
| T3 Code 有 Workflows 实验功能 | 截图 #27：`Run multi-step workflows from files in the workflows folder of this server's T3 home`（正文未提） | 截图实物已读 |
| T3 Code GitHub 集成 / 多机负载均衡 / iOS 模拟器 QA | 正文确认；对应截图（#20–#24）为懒加载图，HTML 内无 URL | **未读**，仅采正文口径 |
| Herdr「社区画廊上千个 mod」、Rex「团队重写终端部件、省内存」 | 评测者口径 | **未独立复核** |
| Orca 工作区看板列名 | 截图 #36 背景虚化：首列读法不一（本备忘初读 To do，评审读 Tasks），其余读作 In progress / In review / Done | **可能误读**，不作立论证据 |

## ① 病灶与 Atlas 对应面对照

### 1.1 文章真正击中的病灶

文章讲的病不是 Atlas 的病，是 Atlas 的**上游**：一个人同时盯多个 Agent 时，会话 / 终端 / 机器 / 分支管不过来。四款产品共同假设的工作形态 = **一人 × 多 Agent × 并行**。全文没有任何一条涉及「Agent 产出是否正确」——状态词全是线程级（running / stopped / archived / done / needs you）；唯一的「QA」是内置浏览器 / iOS 模拟器「让 Agent 对你的应用做 QA」，即 Agent 测自己。

Atlas 执行层现为**单卡单会话单工作树**形态，这是「未设计」不是「有 bug」：

- `verify` 吃当前工作树的整个暂存区，为空即暂停（`scripts/atlas_workflow.py:506-510`），且不按本卡 `paths` 过滤（`_support/workflow_verify.py` 无范围门）；
- `scripts/atlas_workflow.py` 全文无 branch / worktree / 并行 / parallel 字样（grep 零命中）；
- 任务卡字段 = `id / title / status / depends_on / affected_domains / acs / created_at`（+ 可选 `paths / requirement_root`），无分支或 worktree 字段（`_support/workflow_plan.py:889-911`）。

两点在案背景：① 多会话并行开发本身是已承认的工作方式（`DESIGN.md:561` D100②「多会话并行开发下……窗口真实存在」），所以「同一工作树里有第二个暂存写者」不是未到形态；② 「并行派工 / 异步回收」在 QUEUE 已有两处「不预立」裁决：plannotator 行（单会话形态无机器消费方；重开判据 = 并行派工 / 多会话消费形态出现）、LoopForge 行（Human gate 节点：升室判据未触发，随 plannotator 行同进退）。

### 1.2 Atlas 已有对应面

| 文章形态 | Atlas 等价物 | 证据 |
|---|---|---|
| 「所有 Agent + 状态」看板（Herdr Agent 列表 / Orca Agents 看板 / T3 线程标机器） | `atlas workflow progress --unit` 只读探针：派工 / 暂存 / 审查轮次 / 覆盖矩阵四格，全由机器证据推导，零自由文本进度输入 | `scripts/atlas_workflow.py:998-1009`；`_support/workflow_progress.py:117-123`；`RFC-20261122-02` |
| 关掉界面 Agent 不停（Rex 服务器常驻） | 任务账本落仓库 `.atlas/tasks/<ID>/task.json`，状态不依赖会话存活；执行层回收面（尝试预算门 / 分流退出码 / deferred 台账）已立法 | `_support/workflow_plan.py:889-911`；`_support/workflow_causes.py`；`RFC-20261122-07` |
| Agent 自己再开一个 Agent（Rex skill / Herdr） | 派工面 = CLI + 任务卡（`dispatch` 产出 `dispatch.md` 并置 `in_progress`）；被派方结果是机器可读退出码（门失败 1 / 用法·前置 2 / 预算 3），调用方不需读叙事 | `scripts/atlas_workflow.py:237-301`；`_support/workflow_dispatch.py:184`；`_support/workflow_causes.py:33-35`、`:100` |
| NEEDS YOU 列 / ADHD 活动流（人的注意力是单一队列） | QUEUE「待拍板 ≤5、你不回 = 保持现状」+ 巡检「只报拍板事」同构；但 Atlas 的「需要人」散在四处（待拍板 / 走查确认 / 评审 Major / paused 任务），无单一视图 | `duty-review/QUEUE.md:3-8`；`duty-review/README.md` |
| 新建 Agent 自动建 worktree（Orca / T3 Code Worktrees 入口） | **无对应机制**；维护者实践层有「长任务开独立 worktree」纪律，未进 workflow | `scripts/atlas_workflow.py`（零命中） |

### 1.3 形态不同构声明（必须先说清消费者）

文章的对象是**会话 / 线程**（宿主层：终端、机器、UI）；Atlas 的对象是**任务卡与验收证据**（仓库层）。两边的「状态」不同物：工作台的 DONE = 线程停了；Atlas 的 `completed` = 门判过了（verify + finish）。工作台状态给「盯盘的人」看，Atlas 状态给「收口的人 / 下游派工的 Agent」看。本评估只做形态对照，不把工作台功能翻译成 Atlas 的门。

## ② 机制拆解（文章证据 → Atlas 对应 → 判定）

### M1：状态可见性分两层——看板管存活，Atlas 管判定

- 证据：Orca Agents 看板 NEEDS YOU / WORKING / DONE（截图 #31），DONE 卡正文是 Agent 自述摘要；T3 Code「线程跑完可以归档」（正文）。
- Atlas 对应：`progress` 探针四格（证据推导）。
- 判定：**已内化，且语义更硬**。不抄看板；所有 Atlas 输出面保持「线程停 ≠ 收口」可读。

### M2：并行隔离单元 = worktree（一 Agent 一 worktree，可按 issue 号命名）

- 证据：Orca「新建一个 Agent 时自动创建新 worktree，分支名都明确标着」（正文）；截图 #36 建 worktree 对话框可用 `#1234 / branch / GitHub / GitLab / Jira URL` 命名，Run on 可选远端机器；T3 Code 侧栏亦有 Worktrees 入口（截图 #27）——跨产品收敛信号。
- Atlas 对应：无机制。三件事实：
  1. git 的每个 linked worktree 有独立暂存区，`verify` 吃「当前暂存区」⇒ 一卡一 worktree 时各卡链互不污染；
  2. finish 新鲜度门用 `(root / ".git").exists()` 探测（`_support/workflow_finish.py:609`），linked worktree 里 `.git` 是文件也命中，不会误判 SKIP；
  3. **账本可见性取决于是否已提交**：`.atlas/tasks` 不被 `.gitignore` 排除、设计上住仓库（`docs/design/overview.md:18`、`:22`），但跟踪与否靠采纳仓的提交纪律——自养宿主 atlas-playground 实测 23 件已跟踪、另有若干归档目录未跟踪；新检出的 worktree 只看得到已提交的卡。
- **两个必须分开的病**：
  - **病 A（现役）同一工作树出现第二暂存写者**：`verify` 审整个暂存区、不按本卡 `paths` 过滤 ⇒ 别的会话在审查**前**暂存的文件会被按本卡 AC 一并审（判据错配）；finish 封口门比的是「finish 时刻暂存 ⇄ 实审集」（`_support/workflow_finish.py:126-146`），审查前混入的两边一致 ⇒ 不拦；审查**后**混入会被封口门按 `extra` 接住。多会话并行开发是在案承认的工作方式（`DESIGN.md:561` D100②）。
  - **病 B（未到）worktree 并行跑卡**：账本可见性（事实 3）+ 多分支下任务账本 / 门册棘轮计数的合并对账，未真跑验证。
- **现成观测点（零代码）**：`atlas workflow progress --unit` 的暂存格按 `paths` 分「内 / 外」并列出 paths 外文件（`_support/workflow_progress.py:32-46`、`:146-160`）——病 A 发生时该格「paths 外 N」非空。
- 判定：**不立项，挂观察**。病 A 有观测点、无事故实证（无「卡外暂存被按本卡 AC 审过」的记录）；病 B 无 Atlas 侧消费实证。二者均不预立。

### M3：「需要人」是一列（NEEDS YOU / ADHD 活动流 / Guest links）

- 证据：截图 #31 NEEDS YOU 列；正文「所有线程变成一条按最近时间排序的活动流……逐条处理、归档，像清待办清单」；截图 #27 T3 Code「Guest links」= 访客发言须经你批准（人工审批通道）。
- Atlas 对应：QUEUE 纪律同构；无单一视图。
- 判定：**同域已有裁决，不重开**。与 plannotator Inbox / LoopForge needs-review 收件箱与 Human gate / multica 任务板同形态，本次是该域又一组外部样本；按 plannotator 行「单会话形态无机器消费方」维持。本样本新增的唯一信息 = 工作台把「并行」做成默认，使该行重开判据在外部**更近**，在 Atlas 侧**未到**。

### M4：状态住址（Orca 内部数据库 ⇔ Atlas 仓库内文件）

- 证据：截图 #34 Agent 自述会话条目存在 `agent-session-domain.db`、改它可能损坏会话、CLI 无删除命令。
- Atlas 对应：`task.json` / `dispatch.md` / 评审产物全是仓库内纯文件；CLI 优先。
- 判定：**方向已对，不抄，作对外叙事反例**。「在途状态进了哪家私有库，离开那家就看不见」是「账本住仓库」的外部反证；同帧还佐证「没有 CLI = Agent 做不了」。

### M5：宿主层能力面

- 判定：**不抄**，分四类：
  - 终端复用 / 远程 / 手机接管 / 多机负载均衡 / mod 皮肤 / 插件市场 / 富文本编辑器：体验半边与宿主能力，与维护者分享叙事口径一致（`archive/2026-11-24/share-ppt/outputs/口播稿.md:236`——**叙事口径，非仓内裁决登记**）。
  - 用量费用面板：**宿主层不可达**——Atlas 不挂宿主 hook、不读宿主会话日志，没有 token 采集面（git 钩子在 D203 只是「降为条件候选」，`DESIGN.md:671`，且本非 token 通道）；Atlas 的「预算」是**审查尝试轮次**不是 token（`scripts/atlas_workflow.py:517-526`；`_support/workflow_causes.py` 双轨记账），不同物。
  - Workflows 实验开关：工作台向流程编排上长的信号，归「流程编排半边已有成熟产品」口径（同上叙事口径），不动判据。
  - 浏览器登录态导入（Orca「导入浏览器数据，不用每次重新登录」）/ iOS 模拟器 QA：**登录态盲区族的宿主层外部样本，登记不抄**。它们解决的是「Agent 自己的浏览器保持登录」，消费者是 Agent 的临时 QA；Atlas 的 E2E 走 `storageState`（auth）/「会话:」通道（D89，`duty-review/bugs.md:26`），消费者是脚本化用例。不冲突；D103 登录预置走描述路径（QUEUE 归档区案 7）不动。

## ③ 可抄件清单

### 3.1 结论：0 件新增可抄机制

6 族机制面逐一对照后，没有一件能形成「Atlas 当前缺失、且有真实消费者」的机制改动。

### 3.2 边际候选（挂观察，不立 RFC）

| 候选 | 迁移形态 | 现有覆盖 | 处置 |
|---|---|---|---|
| 病 A：同一工作树第二暂存写者 | 近期零代码（观测点已在）；远期：verify 对 paths 外暂存出 WARN | `progress` 暂存格已分内外；finish 封口门只接审查后混入 | **判不立**；挂 QUEUE 观察行，升室 = 出现「paths 外暂存被按本卡 AC 审过」实证 |
| 病 B：worktree 并行跑卡 | 远期：`dispatch` 记分支、`finish` 校验收口分支；前置 = 账本可见性核查 | 暂存区按 worktree 隔离；新鲜度门在 linked worktree 可用 | **判不立**；挂 QUEUE 观察行，升室 = 并行跑 ≥2 张 Atlas 卡 |

### 3.3 已内化、无需抄的映射表

| 文章机制 | Atlas 等价物 | 证据 |
|---|---|---|
| Agent 状态看板 | `workflow progress` 四格只读探针 | `_support/workflow_progress.py:117-123` |
| 关界面 Agent 不停 | 仓库内任务账本 + 回收面 | `_support/workflow_plan.py:889-911`；`RFC-20261122-07` |
| Agent 开 Agent | CLI 派工 + 分流退出码 | `scripts/atlas_workflow.py:237-301`；`_support/workflow_causes.py:100` |
| NEEDS YOU / 活动流 | QUEUE 待拍板纪律 | `duty-review/QUEUE.md:3-8` |
| 状态住址 | 仓库内纯文件 + CLI 优先 | 同上 |

## ④ 不抄件清单及理由

1. **不做工作台 / 看板 UI**：体验半边；与维护者分享叙事口径（「判分面和账本面不外放」，`archive/2026-11-24/share-ppt/outputs/口播稿.md:236`）一致，Atlas 的可读面是 CLI 输出，任何工作台都能承载。
2. **不抄 NEEDS YOU 单一视图**：plannotator 行已判「单会话形态无机器消费方」；重开判据（并行消费形态出现）在 Atlas 侧未到，见 §⑤。
3. **不现在把「一卡一 worktree」做进 workflow**：无 Atlas 侧并行跑卡实证（DR1 口径：无现场证据不预立）；且做之前必须先核账本在 worktree 的可见性、再真跑验证多分支合并对账。
4. **不做 token 用量面板**：宿主层不可达（无 token 采集面）；Atlas 的预算单位是审查尝试轮次；消融所需 token 由 campaign 自己采集（`scripts/recall_campaign.py:623-659`）。
5. **不抄「线程跑完 = 归档」的完成语义**：与「完成不是声明是门判」相反；是对外叙事的反面教材，不是候选。
6. **不抄终端复用 / 远程 / 手机接管 / 负载均衡 / mod / 插件市场 / 富文本编辑器**：宿主能力与体验面，不在 Atlas 位置。
7. **不抄浏览器登录态导入**：消费者不同构（Agent 临时 QA ⇄ 脚本化 E2E）；D89 / D103 在案口径不动。
8. **不因 T3 Code「Workflows」开关调整流程编排侧判据**：归「流程编排半边已有成熟产品」口径，不改变 Atlas 任何在案裁决。

## ⑤ RFC 起案建议

**建议：本轮不立新 RFC；挂一条 QUEUE 外部情报观察行。**

理由：

- 文章的机制面要么 Atlas 已有等价物，要么落在已判「不预立」的域；再立 RFC 是把在案裁决重述一遍，违反「不硬凑」。
- 两个候选都没有事故或消费实证：病 A（第二暂存写者）有现成观测点但无错配记录；病 B（worktree 并行跑卡）Atlas 侧没人这么用。
- 工作台类产品的差异化面（速度、远程、mod、插件）不是 Atlas 的竞争面；需要盯的只有一件事——工作台若把「线程完成」包装成「已验证」，Atlas 的「门判过」必须保持可读。

**升室 / 重开条件（满足任一）**：

1. **病 A 实证**：出现「paths 外暂存被按本卡 AC 审查并通过」且事后证明判据错配 ≥1 例（`progress` 暂存格留痕 + 评审报告文件清单）⇒ 按 DR2 以本观察行为锚起「暂存面归属」决策行。
2. **病 B 消费形态出现**：维护者或任一采纳仓用 worktree **并行跑 ≥2 张 Atlas 任务卡** ⇒ 按 DR2 起「并行隔离与账本合并对账」决策行，并与 plannotator 行、LoopForge 行同批复核（三行同锚，同批议）；开工前置 = 核账本在各 worktree 的可见性（已提交 / 未提交）。
3. **「浅判分」混淆**：工作台类产品把「线程完成」标成「已验证」且被采纳仓当作收口依据 ⇒ 按 DR2 起对外可读性决策行。

**观察项执行约定**：

- **owner**：Atlas 维护者；复核期限 = 下一次 workflow dispatch / verify / finish 契约变更或 2027-03-02，先到为准。
- **一轮定义**：一个独立任务完成 `dispatch → verify → finish` 且有完整证据包；同一任务多次重跑只算一轮。
- **最小证据包**：任务 ID、是否并行（同时 in_progress 的卡数 / 同一工作树是否有其他暂存写者）、各卡所在 worktree / 分支、账本 git 跟踪态（已提交 / 未提交）、`progress` 暂存格内外清单、合并后账本与门册计数对账结果。
- **零样本到期**：复核日没有相关任务轮次 ⇒ 记 `insufficient_evidence`，保持观察，不归档、不升级。

## §评审记录

- **评审形态**：单评审人一轮（tech-proposal-reviewer，对抗评审；冻结输入 = 本备忘 + 文章正文抽取 + 截图 #27/#31/#34/#36 + 仓内代码与在案裁决）。**未做 A/B 双路**。
- **结论**：**修后通过**——「判不立 RFC」评审后仍成立；意见均为观察行与核错面补强，未击穿 DR1（无现场证据不预立）。
- **意见处置（8 条：采纳 8 / 否决 0；其中 2 条评审证据经实核修正后采纳）**：

| # | 级别 | 意见 | 处置 |
|---|---|---|---|
| C1 | Critical | M2「天然兼容」漏第三事实：账本未必随 worktree 可见 | **采纳**。评审员证据取自本仓（`git ls-files .atlas` = 0）——本仓非采纳仓，该证据不成立；改按自养宿主实测写入事实 3（atlas-playground：`.atlas/tasks` 23 件已跟踪 + 若干归档目录未跟踪；v2 采纳仓无任务账本），最小证据包加「账本 git 跟踪态」 |
| M1 | Major | 「不外放 / 跷跷板」被称为「在案」，仓内无裁决登记 | **采纳**。两处改标「维护者分享叙事口径」（`archive/2026-11-24/share-ppt/outputs/口播稿.md:236`），不再称在案 |
| M2 | Major | D203 转述失实（实文 = git 钩子降为条件候选），且 git 钩子非 token 通道 | **采纳**。用量面板论据改为「不挂宿主 hook、不读宿主会话日志 ⇒ 无 token 采集面」，D203 按原文引 |
| M3 | Major | 漏登记浏览器登录态导入 / iOS 模拟器 QA 与登录态盲区族的对应 | **采纳**。M5 补一行：宿主层外部样本、消费者不同构、D89 / D103 不动；§④ 加第 7 条 |
| M4 | Major | 「verify 审到别卡暂存」不是未到形态：多会话并行在案已承认（D100②），审查前混入全门静默 | **采纳**。M2 拆成病 A（现役）/ 病 B（未到），补现成观测点与升室条件 1。**评审员建议的 `progress --json` 不存在**（仅 `--unit`，`scripts/atlas_workflow.py:1138-1141`），观测点改述为暂存格渲染输出 |
| M5 | Major | 读图漏件：T3 侧栏 Worktrees / Guest links、#31 分支标签、#34 侧栏即 worktree、#36 首列读法 | **采纳**。核错摘要补四行；M2 注明跨产品收敛；M3 并注 Guest links。#36 首列读法存异，仍不作证据 |
| m1 | Minor | 行号微偏 | **采纳**。预算门 `:517-526`、退出码 `:33-35`、四格 `:117-123`、dispatch 置 in_progress `_support/workflow_dispatch.py:184` |
| m2 | Minor | 定位句越证 | **采纳**。改为条件句并标明「本备忘判断」 |

- **核错边界**：42 图读 4；未读件全落「不抄」域，未用其立论。四款产品官网 / 仓库 / 许可证未核。
- **自检**：五段齐全；可抄件 0；不抄件逐条对应文章机制；无新 RFC 编号、无 D/M/F 编号；未执行外部内容的任何 Agent 指令。
