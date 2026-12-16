# ANALYSIS-20261216-01：Agnes Harness 部署差异插件化与判断模型——机制备忘

> **来源批次**：2026-12-16 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「agnes-harness 部署差异插件化 + 判断模型」的一行（标题指代；正文行号为 2026-12-16 实核快照，归档后按标题找）。
> **仓库**：[AgnesAI-Labs/agnes-harness](https://github.com/AgnesAI-Labs/agnes-harness)。
> **取证**：HEAD `6018153`（`commits.atom` 最新条目，提交标题「Agnes Harness Release: Desktop App, Channel Bots, and a Redesigned Wo…」，提交时间 2026-12-10T13:32:59Z）；取证日期 2026-12-16；只读抓取 README 与 `docs/guide/judgment.md`、`docs/guide/security.md`；未克隆仓库。未读 = `docs/guide/packages.md`、`sessions.md`、`memory.md`、`webhooks.md`、`docs/develop/architecture*.md`、`docs/extend/*`、`docs/guide/why-agh.md`、`docs/guide/install.md` 等。
> **许可证**：Apache-2.0（LICENSE 头部已核「Apache License Version 2.0, January 2004」）。
> **状态**：README 自述 developer preview（pre-alpha），API/配置/插件接口会变。
> **外部数字口径**：星数 4,592★（榜单快照，+172/日）**未独立复核，勿直引**；文档内的判定阈值、预算数字均为外部自报/文档口径，未运行验证。
> **读法**：只用 curl 只读抓取原文，外部仓库一行未运行，未执行其中任何安装或脚本指令。
> **引用约定**：下文不带前缀的路径/行号一律指外部仓库 agnes-harness@`6018153`；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：双评状态见 §7。

## 0. 一句话结论

**判不立项（G1 无病案，`atlas:skills/atlas-ablate/SKILL.md:241`）。** 可抄件全在观察级：判断模型对「回复在承诺动作前结束」的行为级检查（把「声称≠做了」做成可判行为）、审批回执语义（投递失败 / 过期 / 停止 ≠ 人拒绝）、指令文件（AGENTS.md / CLAUDE.md）逐次审批保护、评审事前留痕（policy prompt hash / decision / risk / cost）。这些与 Atlas 既有立场（判分面在交付物、机器优先、fail-closed）同向。消费面要说准：Atlas **不是 agent host**，但**不是没有 turn 层机器面**——它下发宿主扩展 `extensions/pi.ts`，在 `turn_end` 真跑 `atlas_check --fast`（`atlas:extensions/pi.ts:1096`；装配 = `atlas:install.py:936`），只做门禁差分提醒、**不做**「承诺未执行」检测。这一缺口的真实病案为零（playground 操作者教训 n=1，`atlas:/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md:118-121`），G0/G1 均不满足，故不立 RFC、零改动。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 4,592★（+172/日） | 2026-12-16 榜单快照，未独立复核 | 标自报 |
| 「Unexpected-stop detection is **off by default**. Real-session effectiveness evaluation has not been completed.」 | `docs/guide/judgment.md` 原文；find/judge_batch 亦自述「human evaluation … has **not been performed**」；标题刷新自述「Real-session title quality has not been evaluated」 | 全部标自述：功能存在≠有效；不得当「已证有效」引 |
| 判定阈值 0.5 / 0.7、缓存 2000 条 30 天、5s/15s 时限、预算 20 次/会话等 | `docs/guide/judgment.md` / `docs/guide/security.md` 文档口径，未运行验证 | 只作设计形态引，不作性能/效果证据 |
| 许可证 Apache-2.0 | README badge + README 内 `LICENSE` 链接（徽章文本）；LICENSE 全文未逐字读 | 标「README 口径」 |
| 状态 developer preview (pre-alpha) | README 顶部徽章与正文 | 标自述；成熟度不可假设 |
| 「Public benchmark」段 | README 有小标题，本备忘未读其内容与数字 | 未读，不引 |

## 2. ① 病灶与 Atlas 对应面对照

| Agnes 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **判断模型查「回复在承诺动作前结束」**（`docs/guide/judgment.md`：最新用户请求 + 最终助手回复〔无工具调用时〕，native 是概率 ≥0.5 或 chat 解析 yes ⇒ 同一轮提示续跑一次；每条请求至多一次；会话标记跨重启保持；**不是完成验证器，从不授权动作**） | 「声称≠做了」的操作者税（`atlas:/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md:117-121`：无断言的 replace 静默失败，打印成功实未匹配）；收口报告须指明「关闭依据在哪」（`atlas:shared/closeout.md:103`）；「判据可被形态满足」族（`atlas:duty-review/bugs.md:65` + `atlas:shared/gates.md:142` 可执行性判据本体） | 同题不同层：Agnes 在**会话 turn 层**，Atlas 在**交付物/收口层**；Atlas 的 turn 层机器面已有宿主扩展 `pi.ts`（`turn_end` 真跑 `atlas_check --fast`，`atlas:extensions/pi.ts:1096`；下发 = `atlas:install.py:936`），但只做门禁差分提醒、不做「承诺未执行」检测。无病案（操作者教训 n=1）；不预立 |
| **审批回执语义**（`docs/guide/security.md` §Approvals：投递失败 `transport` / 脱离面 `detached` / 过期 `deadline` / 无处理器 `no-handler` / 停止 `stopped` 都不算人拒绝 `user-rejected`；迟到答复不能派发；`answeredBy` 与请求者分开记；拒绝附言被转义限制在标签内，不当指令通道） | plannotator 行（`atlas:duty-review/QUEUE.md:61`：回程路由三态纪律 / 死 session 不自动转投 / 送达一次 + 显式 NACK——拍板不立 RFC）；OpenWorker 行（`atlas:duty-review/QUEUE.md:19`：审批阶梯 / 硬底线）；「三类才问人」（`atlas:proposals/RFC-20261114-07-requirement-kickoff-and-dual-review.md:49`；`atlas:skills/atlas-onegate/SKILL.md:48`） | 同域外部样本 +1；Atlas 侧审批面在宿主/skill 层，不在 Atlas 仓机器面；作观察 |
| **指令文件逐次审批保护**（`docs/guide/security.md` §Approvals：路径参数解析到 Agnes home / `.agh` / `AGENTS.md` / `CLAUDE.md` / `AGENTS.local.md` / `CLAUDE.local.md` 的文件 ⇒ 仅一次性批准 + 拒绝，会话/常驻授权不覆盖；symlink 先解析，解不开即按受保护处理） | AGENTS.md 指针段与手写区纪律（`atlas:apply/reference.md:31` 手写区填实；改指针段/装配接线须先取确认 = `atlas:shared/global-rules.md:54`、`:165`；触点 = `atlas:shared/gates.md:121` apply-wiring 行；升级同步观察行 = `atlas:duty-review/QUEUE.md:74`） | 外部先例：Agnes 自身把「指令文件不可被 agent 常规授权改写」做成 host 层门（`docs/guide/security.md` §Approvals protected path）；Atlas 无「agent 改坏指令文件」实证病案 |
| **评审事前留痕 + 非法输出回升人审**（`docs/guide/security.md` §Auto review：reviewer 返回 decision / risk / reason；默认只低风险自动放行；非法 JSON、矛盾输出、错误、超时、不可信上下文、不合格工具 ⇒ 回人审；默认 20 次/会话预算、10s 超时；每次评审**执行前**记录 model / policy prompt hash / decision / risk / reason / latency / cost / cost source；高风险评审不能建自动放行规则；已保存规则遇污染上下文仍须人审） | 评审证据链（`atlas:shared/independent-review.md:227` Critical 须附证据链）；收口关闭依据（`atlas:shared/closeout.md:103`）；「判据可被形态满足」族（`atlas:duty-review/bugs.md:65`）；立项判定决策记录（`atlas:proposals/RFC-20261204-04-decision-intake-protocol.md`） | 同向：结构化判定 + 不可信/非法输出一律回升人审 = Atlas fail-closed 姿态的外部同向证据 |
| **无人值守审批**（`docs/guide/security.md` §Unattended approvals：`waiting_approval` / Needs attention；过期记 **Failed / Needs attention，绝不记 Ran**；默认 Hand off and notify，可选 Refuse；无处理器、断开连接不构成授权） | 预算门退出码 rc3 + `paused_reason`（`atlas:proposals/RFC-20261122-07-executor-recovery-and-test-discipline-absorption.md`；`atlas:duty-review/QUEUE.md:19` 引）；plannotator 行 Inbox 语义（`atlas:duty-review/QUEUE.md:61`） | 同域外部样本 +1（与上一行同一域） |
| **插件按会话钉版 + 热升级**（README §2：新会话用已评审的新插件代码；已存会话跨重启保持旧后端代码；未定外部效果须先对账才允许再次派发） | 装配版本戳 / MANIFEST 摘要；install 侧前置漂移门（`atlas:proposals/RFC-20261205-03-assembly-upgrade-safety.md`；`atlas:install.py:572-600` 逐文件列举 `~`/`+`/`-` + `--force` 越；另有 `--update` 触点守卫 `:33-34`）；新鲜度 banner（`atlas:proposals/RFC-20261129-01-assembly-freshness-banner-and-skip-escalation.md`） | 同题不同层：Atlas 在源包/装配面、Agnes 在插件运行时；只作参照 |
| **诚实边界声明**（README「What AGH is, and it is not」：不是任意插件代码的沙箱，普通 backend 插件是进程内可信代码；判断插件「is not a completion verifier and never grants permission」） | Atlas 纪律：没有机器判据的就如实登记为纪律与盲区面，不假装是门（`atlas:duty-review/README.md:62`） | 同向方法论（如实声明能力边界） |

**病案判断**：对照下来没有新增的 Atlas 真实病案。判断模型、审批回执语义、指令文件保护、评审留痕四件，在 Atlas 分别落在「无此层 / 已有同向立场、无消费面 / 无实证病案 / 评审证据链已有」的位置，G1 双证据（真实任务 n≥3 或成本份额 >5%，`atlas:skills/atlas-ablate/SKILL.md:241`）不满足。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 判断插件（`docs/guide/judgment.md`）

- **做什么**：可选 Judgment 插件（`@agnes/judgment`）检查助手最终文本是否「承诺下一步却没做就结束」；若是，当前轮给**一次**续跑提示（「one reminder to continue in the same turn」）。
- **默认与门槛**：unexpected-stop detection **默认关**，需显式开 `uses.stop.enabled`；真实会话有效性评估未完成（自述）。native 概率 ≥0.5 或显式 chat 模型解析 yes 才触发；最多等 5 秒，hook 上限 15 秒；同一请求只提示一次（会话历史标记跨重启保留）；缓存 ≤2000 条、30 天过期、LRU 淘汰。
- **不跑的时机**：子代理会话、宿主标记 unattended 的轮次、有工具调用的最终回复、已提示过同一请求、插件隔离模式无 sideCall、goal 驱动工作且已被 `/goal` 抑制。
- **边界**：插件自述「can miss unfinished work or misread a promise. It is **not a completion verifier** and **never grants permission**」；主模型在既有权限/审批/步数/预算下决定下一步。
- **语义检索与批判断**（同文档 `find_relevant` / `judge_batch`）：读文件前 stat 祖先（拒绝链接/非目录祖先）、限制目录条目/字节数/范围数、redact 后再选窗口；失败明确标部分结果并提示「Failed judgment is not evidence that no source exists: use grep」；批判断先整体校验再派发、凭据形 id/键拒整批、超限拒绝而非截断。其中「失败明确标部分结果 + 不把失败当『无来源』」与 `atlas:shared/gates.md:142` ③「失败时原因不得被吞」同义（已有等价物）。
- **规则提醒 + 同步否决**（`uses.rules.enforceOnToolCall`）：小模型拿遮罩后的参数/结果片段判分；`denyThreshold` 默认 0.7；**证据不完整、回放无法在预算内重建完整未遮罩证据、判定失败 ⇒ 拒绝派发**；预算 3500ms。「Delegated agent instructions carry no human authorization」——授权必须来自同一个人、同一会话。

### 3.2 信任与审批（`docs/guide/security.md`）

- **三类信任**：包信任（按内容哈希 + 能力声明接受代码，不授权未来版本）/ 工具审批（一次性、会话、常驻、拒绝四档作用域不同）/ 沙箱与执行约束（按实际平台探针与策略限制）；明示「Ordinary third-party Cordis plugins are trusted in-process code」——插件面约束注册，不约束任意 Node 代码。
- **审批语义**：后端用当前凭据与策略作最终决定；答复绑定已认证连接或后端核验的源凭据；`answeredBy` 与请求者分开；只接受它出过的选项；**投递失败/脱离面/过期/缺处理器/停止都不算人拒绝**；迟到答案不能派发工作；受保护路径（指令文件）仅一次性批准；计划退出（plan exit）须对激活计划修订逐次人答，`compare-and-swap` 防旧答清新计划。
- **自动评审**：见 §2 表；另有「规则不从回答自动学习」「Past review facts remain unchanged」「缺 reviewer profile 绝不静默复用主模型」；失败流保留成本估算。
- **平台与进程**：默认 `workspace-write` / `read-only` 下 macOS/Linux 需真实 Seatbelt/bubblewrap 探针成功才开会话，缺二进制/禁命名空间/拒策略一律 `E_SANDBOX_WORKSPACE` 拒启（**不降级成 unimplemented**）；`sandbox.required: true` 在隔离不可用时一律拒绝；Windows 明示部分限制（命令写入限工作区，读与网络不设限）。
- **模式与预设**：permission（能做啥）与 preset（怎么做）两轴独立；退役别名拒绝并提示用 `--preset standard --permission read-only`。

### 3.3 部署与插件（README §1–§5）

- 业务循环 / 工具 / 模型适配器 / persona / Skills 打成一个可安装插件；安装前展示版本、来源、完整性摘要、能力、许可证；每会话只拿选中的能力；webhook 触发器开普通会话走常规策略。
- 热升级按会话钉版；Web/CLI/SDK 共用同一后端会话（`/resume <id>`）；Trace view 保留模型调用、工具、审批时间线；agent 起草 Skill/插件 → 跑测试 → 人读文件与权限后发布，带 provenance；学习型文件记忆默认关闭 agent 访问；MHS 设备协议属产品面。
- 未读：插件生命周期（`docs/guide/packages.md`）、会话恢复（`sessions.md`）、记忆（`memory.md`）、架构（`docs/develop/architecture*.md`）。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **行为级「承诺未执行」检查**的形态（判断模型 + 一次续跑 + 不授权、不冒充完成验证器） | `docs/guide/judgment.md`（unexpected-stop 段、What happens at the end of a reply 段） | 不落机器面；挂既有观察线索：playground W3 操作者税（`atlas:/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md:117-121`）。若将来 Atlas 侧要碰，先答「turn 层检查属宿主责任还是 Atlas 判分面」 | 无改动（观察） | 观察（无病案） |
| B | **审批回执的失败分类**（投递失败/过期/停止 ≠ 人拒绝；迟到答复不派发；`answeredBy` 与请求者分列；拒绝附言转义不当指令通道） | `docs/guide/security.md` §Approvals | 并注 OpenWorker 行（`atlas:duty-review/QUEUE.md:19`）与 plannotator 行（`:61`）的同域样本；Atlas 侧对应已落 = RFC-20261122-07 退出码封闭 / paused_reason | 并注一行，零改动 | 并注，不升 |
| C | **指令文件（AGENTS.md / CLAUDE.md）逐次审批保护** | `docs/guide/security.md` §Approvals（protected path 段） | 只记录形态：若 Atlas 采纳仓出现「agent 写坏 AGENTS.md 手写区」实证，或装配器做宿主侧保护改造时作参照；现有手写区纪律见 `atlas:apply/reference.md:31`、确认门 `atlas:shared/global-rules.md:54`/`:165`、升级同步观察行 `atlas:duty-review/QUEUE.md:74` | 无改动（观察） | 观察 |
| D | **评审事前留痕字段集**（model / policy prompt hash / decision / risk / reason / latency / cost / cost source；非法/矛盾/超时 ⇒ 回升人审；缺 reviewer 不静默复用主模型） | `docs/guide/security.md` §Auto review | 只作旁证：Atlas 评审证据链（`atlas:shared/independent-review.md:227`）与「判据可被形态满足」族（`atlas:duty-review/bugs.md:65`）已有更严口径；不新增字段（无消费面、无病案） | 无改动（观察） | 外部同向 |
| E | **插件按会话钉版 + 未定外部效果先对账** | README §2 | 只作参照：Atlas 装配摘要 / 前置漂移门（`atlas:proposals/RFC-20261205-03-assembly-upgrade-safety.md`）已是更硬载体 | 无改动（观察） | 外部同向 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| 判断插件本体 / Sys1 判断模型 | 私有判断模型能力与效果评估均未证（`docs/guide/judgment.md` 自述 real-session 未完成）；Atlas 不是 host，判分面机器优先、不在 turn 层 |
| 审批 UI、权限预设、Cordis 插件运行时段 | 宿主/产品面；Atlas 机器面在门与退出码，不在宿主 tool 层（同 gstack 行判定，`ANALYSIS-20261212-01` §5） |
| MHS 设备协议 / Web 面板 / 语音 / 插件市场 | 产品面，非机制 |
| 「未定外部效果需对账」做成新门 | Atlas 已有装配前置漂移门 + 新鲜度门；无病案不重开 |
| 把「判断模型」引入 Atlas 判分面 | 与 D206 的消融判分口径（后置未参战门册机器主判 + 人盲评，ablation 专用，`atlas:DESIGN.md` D206 行 ③）不是同一层，不构成通用「判分面定案」；且外部自述「不是完成验证器」 |

## 6. ⑤ RFC 起案建议

**不立 RFC。** G1 双证据（`atlas:skills/atlas-ablate/SKILL.md:241`）不满足：Atlas 仓内无「承诺未执行/审批误拒/指令文件被改坏/评审未留痕」病案；可抄件全部在同向/旁证/观察级。

**前置问题清单**（呈维护者，不代判）：
- 抄件 A 若要有动作，应扩 `extensions/pi.ts`（`turn_end` 面）还是另立面？——按 D210 机器面三分，pi.ts 是 Atlas 自有宿主扩展（非第三方插件接入面）；在答清「turn 层检测属宿主职责还是 Atlas 判分面」前不动。
- 抄件 C 是否要挂到「会话侧是否允许改 AGENTS.md 手写区」的既有纪律面？（现无机器门，也无病案；改指针段已有确认门 `atlas:shared/global-rules.md:54`）
- 抄件 B 的并注是否随 OpenWorker/plannotator 行升室一并复核（同域同向，不单开）？

注（评审 m4 实核）：本备忘的「若将来 / 若未来」类推迟表述不在 `.atlas/deferred.json` 的登记正则覆盖内（`atlas:_support/deferred.py:28`：`后续|暂时|阶段\s*2|等条件成熟|以后再`），`atlas_check --fast` 报「后置登记 ok」属未覆盖而非合规；本批以 QUEUE 观察行 `:207` 作登记面，门本身盲区另记。

## 7. 评审记录

**已评审（2026-12-16 tech-proposal-reviewer 单评审人一轮对抗评审）：需修改后通过（修后通过）。** 1 Critical + 5 Major + 6 Minor，全部处置，无发布级阻断。Critical = 「Atlas 不是 host / 无 turn 层机器面」与仓内已下发的 `extensions/pi.ts`（`turn_end` 真跑 `atlas_check --fast`，`:1096`；装配 `install.py:936`）矛盾——已按「有 turn 层但无承诺检测」重写 §0/§2/§6；Major = M1 手写区锚点错（`single-source.md:81` → `apply/reference.md:31` + `global-rules.md:54/165` + `gates.md:121`）、M2 RFC 文件名错（补齐 `-and-test-discipline-absorption`）、M3 实体错配（Hermes → Agnes 自身）、M4 过度推断（「判分面定案」→ D206 消融口径同向）、M5 `install.py:33-34` 锚与描述不符（改 `:572-600` + 触点守卫 `:33-34`）；Minor = 行号快照口径、`EXPERIMENTS.md` 118-121、许可证口径（台账「已核」以备忘「未逐字」为准）、deferred 正则盲区注记、`gates.md:142` ③ 已有等价物补注、外部锚未核如实标注。**第二路双评未跑（如实标注）**：本批 4 份 × 两路成本过高（单路评审已消耗约 134 万子代理 token），如需第二路可另会话贴「补评 ANALYSIS-20261216-01」。
