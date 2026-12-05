# ANALYSIS-20261205-05：OpenWorker 审批阶梯治理机制评估

> 状态：**已双评（2026-12-05 tech-proposal-reviewer 一轮对抗评审，修后通过）· 判不立项**
> 来源：[andrewyng/openworker](https://github.com/andrewyng/openworker)；取证 = README（GitHub 页预读）+ `docs/approval-guidance.md`（经 7897 代理抓取后本地读，全文 42 行）
> 口径：README + approval-guidance.md 文档口径已读（main 分支；抓取时点 HEAD ≈ `83dc779`，2026-12-04——近似锚，非逐字节固定）；20,560★ 为榜单快照未独立复核；README 口径 MIT，LICENSE 文件未逐字核；**审批阶梯的代码实现未读**——机制结论全部为文档口径；**外部原件未归档（本轮可写面限定），升室复核须按上述 HEAD 重抓**
> 初判一句话（v2，按可抄件编号重述）：**判不立项**——B1/B2/B4 三件已有等价（评审实核加固：B3 现状是带标注截断而非静默截断、B5 出口面与 `RFC-20261122-07` 预算门同构）；B3 改挂「超限不可检」观察（真盲区 = PRD 注入无上限）；B5 真增量只在触发面（属尚不存在的审批面）。价值 = 执行迁出〔`RFC-20261103-10`〕实施期对照锚。

## 口径与复核声明

| 外部口径 | 核验程度 |
|---|---|
| hard floors / 审批四级阶梯 / 否决熔断 / 审计出处 / unattended 不自批 | README 口径，代码未核 |
| `approval_guidance` ≤ 2,400 字符 | `docs/approval-guidance.md:13` 文档口径 |
| 上下文超限 64,000 字符 → 升人、变更作废悬置审批 | `docs/approval-guidance.md:33-35` 文档口径 |
| agent 无自助更新审批面；lead 推荐 ≠ 权限 | `docs/approval-guidance.md:20-28` 文档口径 |
| 取证提交锚 | main @ `83dc779`（2026-12-04，近似锚：抓取与取 SHA 同日，未逐字节固定）；原件未归档，升室须重抓 |
| 星数 | 榜单快照，未独立复核 |

## ① 病灶与 Atlas 对应面对照

### 1.1 外部病灶假设

两条：① 自动批准模式会漫延到不可逆操作 ⇒ hard floors（不可逆/危险操作恒人审）在任何自动批准模式下不可覆盖；② 上游转述（lead 推荐、历史 agent steering）会被当成授权 ⇒ 委派批准必须解析到原始工具与参数，输入按出处分类。

### 1.2 Atlas 对应面（评审实核后修订）

- **问人经济已立法，双锚拆清**：「三类才问人」立法于 **`RFC-20261114-07` 机制二**（`proposals/RFC-20261114-07-requirement-kickoff-and-dual-review.md:49-55`；正本 = `proposals/KICKOFF-requirement-protocol.md` §2 + `skills/atlas-onegate/SKILL.md`）；`RFC-20261122-07` 交付的是**执行侧预算门**（charged ≥ 上限 ⇒ 退出码 3 + `paused_reason` + 留痕 + 人读指引，§3.1.1；verify 预算门 rc3 见 §3.1.2/§7）。初稿曾把「三类才问人」错锚到 `RFC-20261122-07`，评审实核更正（Major-1）。
- **派工包正本语义校准**：dispatch 派工包为**任务上下文正本**（PRD/AC/规范注入，`_support/workflow_dispatch.py:57-136` `assemble_curated_context`）；Atlas **无工具审批面**，工具调用级「授权解析」无对应物；「引用须复算」哲学等价由 `RFC-20261122-08`（LLM 引号永不采信、锚须复算）承载。
- **审查输入现状（评审实核补齐，Major-2）**：spec 注入为**带标注截断**（`_support/workflow_context.py:25-28` 上限 3 份/80 行/4000 字符；`:343-351` 截断附「…（已截断，全文请按需 Read）」）；「超大 diff 静默跳过文件」已有**应审 N / 实审 M 对账**机器承载（`shared/independent-review.md:206-210`「静默少审族」）；审查输入指针化不复制（`shared/independent-review.md:183-187`）；**真盲区 = PRD 全文注入无任何上限（`_support/workflow_dispatch.py:83-87`）且注入体积只计量不设门（`_support/recall.py:491-495`）⇒ 病灶是「超限不可检」，不是「静默截断」**。
- **unattended / 异步回收形态不存在**：plannotator 拍板「并行派工/多会话消费形态出现才重开」（QUEUE plannotator 行 2026-11-22 拍板记录）。
- **执行迁出已定界未启动**：`proposals/RFC-20261103-10-execution-layer-delimitation.md` §2.1 四块裁定（①双轨/②迁出/③迁出调度面/④保留）+ §5.1「执行层尚未自建」（评审实核）。
- 判面：Atlas 审批语境的真实缺口在**执行器侧**（迁出后才有审批面），Atlas 本体侧已有等价或无消费面——病灶不在 Atlas 现役面上。

## ② 机制拆解（文件与行为证据）

### 2.1 审批四级阶梯（README 口径）

默认人审 → 一次性批准可升**常驻规则** → 配置白名单，全部显式可撤销；hard floors 在任何自动批准模式下不可覆盖。审批出处入审计链：每次工具调用记 auto-approved / user-approved / denied + reviewer reasoning，随会话持久化。auto-approve reviewer 模型：批常规、不确定即升级，repeated denials trip a circuit breaker（熔断暂停审查者）。unattended 运行恒不自批——请求进收件箱排队。

### 2.2 审批指引的权限语义（approval-guidance.md 证据）

- `approval_guidance` ≤ 2,400 字符、per coworker（:13-14）；lead 可提案团队级文本，但「**Omitting it from the human decision does not grant the lead's suggestion**」（:20-23）；「**Later steering cannot change this text; this version does not expose an agent-side update operation**」（:23）——**agent 无自助更新审批指引的通道**，保存的是人返回的逐字文本。
- 「**Delegated approvals resolve the original worker tool and arguments. They do not treat the lead's recommendation as permission**」（:27-28）——委派批准解析到原始工具与参数，lead 推荐 ≠ 权限。
- 输入出处分类（:30-33）：owner 直发消息原样传递不做语义抽取；来源不明的工作器输入单独标注；「historical agent steering is **not certified as** human authorization」。
- **上下文超限 fail-closed**（:33-35）：序列化请求/历史/上下文超 64,000 字符 ⇒ 「the result is uncertainty requiring a human, **not silent truncation**」；「Changes to context invalidate pending review results」——超限升人不截断，上下文一变悬置审批即作废。
- 「Guidance informs a model judgment. It grants no connector or tool access, bypasses no hard permission floor」（:37-39）——指引只影响判断，不构成权限。
- 诚实边界（:39-41）：审查者不读引用脚本体与环境文件，「an opaque script may still require human confirmation」——对不透明对象保持人审。

## ③ 可抄件清单（逐件给迁移形态；v2 按评审实核修订）

| # | 可抄件 | 外部证据 | 迁移形态 | 处置 |
|---|---|---|---|---|
| B1 | 「agent 无自助更新审批面」条款 | approval-guidance.md:23 | Confluent 行④「禁 Agent 自改主提示词」的审批面同构（`proposals/ANALYSIS-20261201-01` 口径）；Atlas 判据/指引文本修改权在人 | 已有等价纪律；执行迁出落地后作 hard floor 清单第一件。挂本行 |
| B2 | 「lead 推荐 ≠ 权限；委派批准解析到原始工具与参数」 | approval-guidance.md:27-28 | 派工包为**任务正本**；**工具调用面无对应物**；哲学等价 = `RFC-20261122-08`「引用须复算」 | 已有等价（哲学层） |
| B3 | 「上下文超限 → 升人，不静默截断」 | approval-guidance.md:33-35 | **现状核对（评审实核）**：spec 注入带标注截断（`workflow_context.py:343-351`）+ 静默少审已有 N/M 对账（`independent-review.md:206-210`）+ 审查输入指针化（:183-187）；**真盲区 = PRD 注入无上限（`workflow_dispatch.py:83-87`）+ 计量不设门（`recall.py:491-495`）⇒「超限不可检」** | 挂观察——观察项改写为「超限不可检」面（何时升「注入总量门」按 DR2 议）；64,000 字符阈值属审批面，迁出后再议 |
| B4 | 「上下文变更 → 悬置审批作废」 | approval-guidance.md:35 | agent-browser 行①「引用随导航作废」同哲学（QUEUE 2026-11-27 行）；Atlas 新鲜度门/指纹 stale 已承载 | 已有等价 |
| B5 | 审批四级阶梯 + 否决熔断器 | README 口径 | **出口面与 `RFC-20261122-07` 预算门同构**（反复失败 ⇒ 暂停升人，§3.1.1 rc3 + `paused_reason` 同型——plannotator 行对 Stopped 面用的正是同一「实质同物」判定逻辑）；真增量只在**触发面**（审批否决计数），属尚不存在的审批面 | 挂本行；迁出立项时**勿以「熔断」新名把预算门再实现一遍**（同锚别动两次） |

## ④ 不抄件及理由

- **沙盒三选**（NVIDIA OpenShell 容器 / macOS sandbox / Windows 隐账户）：执行环境域，迁出未启动；容器沙盒同族口径 LoopForge 行已判「不采」（本件本地沙盒不撞「托管云」防复读机裁决本身，但无消费面）。
- **团队 / roster / staffing card / connector 面**：多人协作域，Atlas 单人仓。
- **桌面 App 本体 / Slack 委派**：产品面。

## ⑤ RFC 起案建议

**不立**（适用门 = G1：五件无一在 Atlas 现役面有消费缺口，评审实核确认）。升室判据已在 QUEUE 行（执行器迁出选型/实施启动时按 DR2 对照起决策行）。前置问题：① 迁出落地后审批四级阶梯是否进 RFC——届时本行 + plannotator 行 + LoopForge 行同批复核（同锚别动两次）；② **熔断器出口面勿以新名双实现**（`RFC-20261122-07` 预算门已承载同一出口语义）；③ 证据链：外部原件未归档（本轮可写面限定），升室时按抓取时点 HEAD（`83dc779`，2026-12-04）重抓复核；本行归档后对照锚由本备忘正文承载。

## §评审记录

- **轮次**：2026-12-05 tech-proposal-reviewer 一轮对抗评审（只读；对 Atlas 侧全部锚点逐条实核，25 次工具调用）。
- **总评**：需修改后通过；无 Critical；「判不立项」经实核成立（评审原话：五件中无一在 Atlas 现役面有消费缺口，且 B3/B4 的「已有等价」经代码实核反而比备忘初稿更扎实）。
- **意见四分法处置**：
  - Major-1（「三类才问人」锚错配到 `RFC-20261122-07`）→ **必修，已改**：§1.2 拆双锚（`RFC-20261114-07` 机制二 / `RFC-20261122-07` 预算门），QUEUE 行回写一律用全号。
  - Major-2（B3 事实底座缺失，「无机器门候选」被仓内证据反证）→ **必修，已改**：按评审实核证据重写（带标注截断 + N/M 对账 + PRD 无上限真盲区），删「无机器门候选」，观察项改「超限不可检」。
  - Major-3（B5 熔断器「新颖件」判宽，有双实现风险）→ **必修，已改**：B5 拆出口面（与预算门同构）/ 触发面（真增量），§⑤ 补「勿双实现」。
  - Major-4（证据链不满足「对照锚」用途：未钉提交、原件未归档）→ **采纳（范围内收窄）**：补抓取时点 HEAD 近似锚（`83dc779`）；**原件入 `archive/` 超出本轮可写面**（硬规则限定可写 QUEUE/ANALYSIS/RFC 三面），把「升室须重抓 + 行归档后锚由备忘承载」写进 §⑤ 与 QUEUE 行；archive 落盘留待有可写面的批次或维护者收口时补。
  - Minor-1（初判与 §③ 表不对账）→ 采纳：初判按 B1–B5 重述，QUEUE 行回写补编号映射。
  - Minor-2（B2 措辞失准 + 锚借用）→ 采纳：改「任务正本 + 工具面无对应物 + 哲学等价 `RFC-20261122-08`」。
  - Minor-3（QUEUE 行升室臂缺 plannotator 排除声明）→ 采纳：QUEUE 行回写补「⑤ 的重开仍以 plannotator 行判据为准，本行升室臂不含异步回收面」。
- **修后结论**：判不立项成立。评审实核净效果 = 两件等价判定被加固（B3 带标注截断、B5 出口面同构）、一处核心锚被更正（三类才问人 → `RFC-20261114-07`）、一条真盲区被显名（PRD 注入超限不可检）。

## §拍板记录

- **拍板（2026-12-05，维护者原话「都按你推荐的来」）**：判不立项成立；观察行维持（升室判据见 QUEUE 行）；无 RFC、零改动。与 §评审记录修后结论一致，本备忘闭环。
