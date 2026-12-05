# ANALYSIS-20261205-04：agent-beacon 跨 harness 轨迹采集与知识回流机制评估

> 状态：**已双评（2026-12-05 tech-proposal-reviewer 一轮对抗评审，修后通过）· 判不立项**
> 来源：[Asymptote-Labs/agent-beacon](https://github.com/Asymptote-Labs/agent-beacon)；取证 = README（GitHub 页预读）+ `docs/concepts/cross-harness-memory.mdx` + `docs/concepts/lenses.mdx` + `docs/telemetry-schema/fields.mdx`（raw 直连 ECONNRESET，经 7897 代理抓取后本地读）
> 口径：文档口径已读（main 分支；抓取时点 HEAD ≈ `88b060d`，2026-12-04——近似锚，非逐字节固定）；3,991★ 为榜单快照未独立复核；README 口径 MIT（评审经同一代理直验 LICENSE=MIT），LICENSE 文件未逐字核；**代码实现未读**，机制结论全部为文档口径；**外部原件未归档（本轮可写面限定），升室复核须按上述 HEAD 重抓**
> 初判一句话（v2，按评审实核修订）：**判不立项**（适用门 = G1：仓内零病案，R6 n=1 自认不足立案）——五件可抄件：A3/A5 与「采集评估分离」域三件已有等价或**无消费面**（A5 初稿判「已有等价」判宽，改判「精神同向、问题结构性不存在」）；A1/A2 为措辞级弹药挂本行（W1 分级重开时引用，A2 与「错题本」行弹药②互指）；A4 挂观察。价值 = R6 手工实测与 W1 成本账本的工业化对照面。

## 口径与复核声明

| 外部口径 | 核验程度 |
|---|---|
| 五通道采集（hooks / 文件轮询 / OTLP / 浏览器扩展 / CI 包装） | README 口径；评审经同一代理直验吻合 |
| 云转发姿态 | README :66-67/:178-183 口径：**交互式安装预选 Beacon Cloud、Local 为显式退出项**；转发需 confirm 显式确认；系统/包管理/CI 路径免账号本地（v1 曾误写「显式 opt-in 非默认」，评审更正） |
| 事件实体模型（fields.mdx 实体表 **28 行**）+ `sequence` 单调计数 | `docs/telemetry-schema/fields.mdx` 全文已读；评审直验吻合 |
| 知识回流晋升门（task_success ≥0.50 前置 + 三问均值 ≥0.60） | `cross-harness-memory.mdx:53-56` 文档口径（precondition 原文评审逐字直验） |
| lenses 沙箱（CSP `connect-src 'none'` / 一次投递 / 10s 渲染超时） | `lenses.mdx:36-48` 文档口径，评审直验吻合 |
| 取证提交锚 | main @ `88b060d`（2026-12-04，近似锚：抓取与取 SHA 同日，未逐字节固定）；原件未归档，升室须重抓 |
| 星数 / 增速 | 榜单快照，未独立复核（API 限流无法复核，标注一致） |

## ① 病灶与 Atlas 对应面对照

### 1.1 外部病灶假设

agent 轨迹散在各 harness 私有格式里（Claude Code / Cursor / Codex / OpenCode 各存各的），人无法跨 harness 复盘，更无法把「修好的错」回流成可复用知识。药方 = 在 harness 层统一采集（不改 agent）→ 归一事件模型 → 本地优先存储 → review-gated 知识回流。

### 1.2 Atlas 对应面（v2 修订）

Atlas 运行态轨迹现状是**三处点状只读面**，全部靠会话手工执行：

- **check-events 只读轨迹**：`duty-review/QUEUE.md` 尾机器状态行（巡检会话逐日手读，「clean=6 / wip_dirty=23 / parse_errors=0」口径，评审实核逐字吻合）；
- **R6 文本面打开率实测**：`/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md` R6 节——记录了工具（`atlas/scripts/text_surface_usage.py --inventory`，只读）与任务期装配面盘点（42 份中仅 2 份被 Read），结论原文「n=1 不足以立案。**P2 暂不立项**，先攒 n≥3 同类真实任务」（评审实核逐字存在）；**「采集成本是攒样本的摩擦源」为备忘推断**（R6 未记跑次与成本归因）；
- **W1 审查成本账本**：EXPERIMENTS.md R1–R4 节——审查子代理 token 硬数手工记账（204k→683k→预算约束下方差 0.01%）；W1 分级的拍板重开条件 =「层 3 积累出『小任务从未漏缺陷』的证据 + complexity 字段落 plan 产物」（EXPERIMENTS 拍板回执口径）。

同构病 = 三处采集都**无归一事件模型、跨会话不可复合、依赖人记得去跑**。agent-beacon 的「多 harness」维度在 **Atlas 运行态单 harness 会话**（v2 措辞，避免与多宿主分发面混淆）不存在（消费面缺），但「运行态证据缺口」靶向需求命中。判：**病灶部分命中（缺归一模型），药方超配（采集器本身是 Atlas 不需要的常驻面）**。

## ② 机制拆解（文件与行为证据）

### 2.1 采集层：harness 层接入而非改 agent

README 口径五通道：harness hooks、文件系统轮询、OTLP 遥测、浏览器扩展（本地 OTLP）、CI 包装（`beacon ci exec` 临时本地收集器）。**云姿态（v2 更正）**：转发需 confirm 显式确认，但交互式安装**预选 Beacon Cloud、Local 为显式退出项**；系统/包管理/CI 路径免账号本地。行为含义：agent 无感，harness 升级不破坏采集。

### 2.2 归一事件模型（fields.mdx 证据）

- 实体模型**28 行实体表**（v2 计数更正；评审直验）：`tool` / `command`（exit_code, duration_ms）/ `file`（diff_hash, diff_bytes）/ `approval`（required, decision, reason）/ `policy` / `handoff`（source_harness, source_session_id）/ `vcs` 等都是一等实体——审批与交接不比工具调用低级；token 计数住 `gen_ai.usage` 子实体（:57）。
- `sequence` = 「emitting writer's monotonic emission counter, used to order events that share a timestamp」（:45）——同时间戳事件的排序有确定性口径，不靠时钟。
- **「内容不保时元数据仍保」语义归属（v2 更正）**：原文「Metadata, so it is kept when content is not」在 `system_context` 实体（:35）；`content` 实体（:36）以 `retention/included/redacted/truncated` 字段承载同类语义——观点成立、引文归属已校准：内容被截断/脱敏时，处理状态仍可复核「这条不是没发生，是被裁了」。
- `branch` 缺席时直接读 `.git/HEAD` 填充、非 git 仓省略（:47）——fail-soft 不造数据。
- `git.hook_budget_exceeded` 事件带 `hook.budget_ms / hook.elapsed_ms`（:41）——钩子超时本身是可查询事件。

### 2.3 知识回流：review-gated 学习环（cross-harness-memory.mdx 证据）

- 「**Nothing in this workflow runs from hooks**」（:17）——采集与评估物理分离，hooks 永不外呼评估器；评估只由显式命令 `beacon memory evaluations run` 触发（:157-159）。
- **晋升门 = 前置条件而非投票**（:53-56）：task_success ≥ 0.50 是 precondition（「The success answer is a precondition rather than one vote in the mean, so a failed task cannot be promoted on the strength of the other two answers」），三问均值另设 ≥ 0.60。
- **评估器只产概率不产文本**（:44-49）：「The candidate therefore says that no lesson text was extracted instead of presenting the scores as a lesson」——分数不得冒充结论。
- 项目域作用域（:76-83）：approved memory 按 repo 作用域，linked worktree 算主 checkout；跨项目/全局记忆不自动。
- 复用双面（:90-97）：只读 MCP 三工具（`search_memory` / `get_memory` / `get_memory_context`）+ 渲染成带 provenance frontmatter 的 Agent Skill 写进当前项目 `.agents/skills/`。
- 隐私边界六条（:154-165）：hooks never call evaluator / dry-run 不外呼 / 显式命令才评估 / 投影有界且先脱敏 / 批准与安装是显式 CLI 动作 / dashboard Memory 页只读。

### 2.4 lenses：人读证据视图 + 诚实边界（lenses.mdx 证据）

- 一镜一 HTML + 沙箱四条（:36-48）：CSP `connect-src 'none'`、opaque origin、数据一次投递（`window.beacon.getTrace()`）、10 秒不渲染即关。
- lint 把 `fetch` / `innerHTML` / CDN 脚本列为会被告警的违规（:99-101）；官方示例注释「never innerHTML: trace content is untrusted」（:132，v2 行号校准）。
- **诚实边界节**（:58-69）：明示沙箱不能保证什么——WebRTC 等不受 CSP 管制、防护是 best-effort、原文「a determined lens may find another」「an installed lens is code you trust with the trace data」。
- Token Usage 镜头三种异常显式出声（:27）：两通道重复上报致计数超、应报未报、从不暴露——「账对不上」本身是可读结论。
- Failures 镜头（:32）：双通道上报去重（hook + OTel 只列一次）+ 每个失败调用标注「下一次同调用：succeeded / failed again / never came」。

## ③ 可抄件清单（逐件给迁移形态；v2 按评审实核修订）

| # | 可抄件 | 外部证据 | 迁移形态 | 处置 |
|---|---|---|---|---|
| A1 | 「前置条件 vs 投票」晋升门 | cross-harness-memory.mdx:53-56 | 凡「多信号合并判候选」的判据写法处，把硬前提从均值/票数里拆出单独设门（零机器改动，纯判据措辞）。**仓内既有先例（评审增益 m7）：四护栏「双证据缺一不立案」与留出验证「三条件缺一按同夹具变体驳回」本就是 precondition 而非投票**——A1 是该纪律的外部同向表述，新增量仅在判据**写法**面（多信号合并场景） | 提示面措辞候选，挂本行；W1 分级按其拍板重开条件重开时随行引用 |
| A2 | 「评估器只产分、不产文本」 | cross-harness-memory.mdx:44-49 | **与「错题本」行弹药②互指**（QUEUE 2026-11-29 行：Google「insight=引用非信心分 + 行号拒收」= `RFC-20261122-08` 产品 schema 层先例）——注意方向差：Google 是「自报信心分不可当证据」，agent-beacon 是「分数不得冒充文本」；本件新增量 = **反向措辞**「无文本证据时记『无文本』，不拿分数当结论」。「行号与文本必须复算」半边 = `RFC-20261122-08` 已有；「分数可采信」半边**仓内无锚，初稿误标 RFC-20261122-08 口径，v2 撤回** | 挂本行（错题本行同域补充，升室时两行互引） |
| A3 | 「诚实边界节」写作范式 | lenses.mdx:58-69 | Atlas 盲区面已有先例（`shared/gates.md` 2.2「纪律与盲区面」= QUEUE 归档案 7 口径；S1 观察行⑥「未确认前不得宣称该路径安全」） | 外部同向 +1，无动作 |
| A4 | 失败调用的「下一次同调用结局」标注 | lenses.mdx:32 | `duty-review/bugs.md` E2E 段「首跑不坐实、复跑复现才改判」的机器化表述——未来 check-events 轨迹面扩容时的派生列候选 | 挂观察（现无消费面） |
| A5 | 采集与评估物理分离 | cross-harness-memory.mdx:17,154-165 | **v2 改判（评审 M2）**：案 1「探测写盘先报备」与上报出站边界属**精神同向**，非机制等价——Atlas 无「自动采集→评估」管线，该问题**结构性不存在** = 无消费面 | 无消费面，挂本行留对照 |

## ④ 不抄件及理由

- **五通道采集 / OTLP 管线本体**：Atlas 运行态单 harness 会话、门禁命令本地 CLI 零 token（EXPERIMENTS.md R1 口径「门禁/流程命令 = 本地 CLI，0 模型 token」）；立常驻采集器 = 新增常驻维护面，与 ablate「最快最省 token 达最佳效果」减法目标相悖（`skills/atlas-ablate/SKILL.md:18-19` 口径，评审实核）。
- **云转发 / lenses 运行时 / marketplace**：宿主层不可达。**云姿态张力（v2 重述）**：交互式安装预选云 + Local 显式退出——与「项目自足」方向的张力比初稿所写更大（初稿误写「本地 opt-in」）；Atlas 无云消费面，**不采结论不变**；真托管沙盒形态仍以 2026-10-18 防复读机裁决（QUEUE 归档区）为径行否决锚。
- **Jev / SubQ 外部评估器**：评估调用 = 外部服务依赖；Atlas 评审评估已有 fresh-context 双评等价（`shared/independent-review.md:105` 口径，评审实核）。

## ⑤ RFC 起案建议

**不立**（适用门 = G1：仓内零病案，n=1 已被 R6 明言不足立案）。五件可抄件：三件已有等价或无消费面、两件措辞级挂本行。若未来升室（W1 分级按拍板重开条件重开，或 R6 攒到 n≥3 后读数支持轨迹常驻化），按 DR2 以本行为锚起决策行，A1/A2 随行引用。前置问题：① 常驻采集的真实需求是否存在（R6 手工脚本已证够用）；② 采集器自身成为新维护面，与减法目标冲突的收益论证；③ 证据链：外部原件未归档（本轮可写面限定），升室时按抓取时点 HEAD（`88b060d`，2026-12-04）重抓复核；本行归档后对照锚由本备忘正文承载。

## §评审记录

- **轮次**：2026-12-05 tech-proposal-reviewer 一轮对抗评审（只读；对 Atlas 侧全部锚点实核 + **经同一 7897 代理对外部四份文档逐行直验**，33 次工具调用）。
- **总评**：需修改后通过；无 Critical；「判不立项」成立、五件处置方向全对、外部行号级引文经受住逐行直验。
- **意见四分法处置**：
  - M1（云转发「非默认」与 README 相抵：实为交互式安装预选云、Local 显式退出）→ **必修，已改**：§2.1 / §④ / QUEUE 行三处按正确姿态重写；边界结论不变（Atlas 无云消费面）。
  - M2（A5 判宽 + 「32 件形态门」假数：实测 3 钉/11 断言，git 自 `a73e291` 未变；「32 件」源头为 QUEUE 2026-10-18 行原始口径未核）→ **必修，已改**：A5 改判「无消费面/精神同向」；备忘删「32 件」；**QUEUE 2026-10-18 行按仓内惯例追加更正注（旧文保留）**。
  - M3（A2 与错题本行弹药②重复收录 + 「分数可采信」半边锚不到 RFC-20261122-08）→ **必修，已改**：A2 改互指 + 方向差注记 + 撤回误标锚。
  - M4（取证未落档且未固定提交）→ **采纳（范围内收窄）**：补抓取时点 HEAD 近似锚（`88b060d`）；原件入 `archive/` 超出本轮可写面（硬规则限定 QUEUE/ANALYSIS/RFC 三面），升室重抓义务写进头部、§⑤ 与 QUEUE 行。
  - M5（QUEUE 行五处缺陷：缺分析指针 / 升室第二臂不可观测 / A1A2 无挂点 / token 非实体 / 云姿态半错）→ **必修，回写时全改**：行补「深度分析已做」指针、升室判据改可观测事件（W1 拍板重开条件 / R6 n≥3）、补「A1/A2 随行引用」挂点、token 改「经 `gen_ai.usage` 入轨」、云姿态随 M1 改写、补「与错题本行同批复核」。
  - m1（实体计数 26→28）→ 采纳已改；m2（「kept when content is not」归属 `system_context`）→ 采纳已改；m3（:133→:132）→ 采纳已改；m4（「前后各跑一次」系推断）→ 采纳已改（标备忘推断）；m5（「采集成本是摩擦源」未论证）→ 采纳已改（标备忘推断）；m6（「单宿主」措辞张力）→ 采纳已改（「运行态单 harness 会话」）；m7（A1 可引四护栏 precondition 先例）→ 采纳已改（评审增益）。
- **修后结论**：判不立项成立。评审净效果 = 一处事实断言被纠正（云姿态）、一条传承假数被显名并回修源头行（32 件）、一处重复收录被并账（错题本行互指）、QUEUE 行判据全部改为可观测事件。

## §拍板记录

- **拍板（2026-12-05，维护者原话「都按你推荐的来」）**：判不立项成立；观察行维持（升室判据见 QUEUE 行）；无 RFC、零改动。与 §评审记录修后结论一致，本备忘闭环。
