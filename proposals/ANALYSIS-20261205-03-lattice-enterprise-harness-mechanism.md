# ANALYSIS-20261205-03：Lattice 企业级 Harness 平台建设实践机制评估

> 状态：**已拍板（2026-12-05，按推荐）· 判不立 RFC**
> 来源：微信公众号「dolphin」《【Harness Engineering 04】面向业务交付的企业级Harness协同平台建设实践》（2026-10-30 12:41 CST 发布）
> 入口：https://mp.weixin.qq.com/s/wKkWCT357c62H364nSpnjw
> 取证底稿：`archive/20261205/wx-lattice-harness/work/`（正文抽取、provenance）
> 初判：**判不立 RFC**。逐族对照后：多数机制 Atlas 已有等价或更严档（任务账本 / 需求变更包事实快照 / 派工交接包 / 回执与原因路由 / 确定性门 / 开放执行 / 消融评测 / 评测决定去留）；少数为部分等价（Handoff 显式决策段 / Skills-Rules 任务级装配 / 权限与执行隔离 / 业务决策确认 / Skill 元数据）；唯一字段级缺口 = **任务卡不记录装配版本**，但仓内无病案，只挂观察；任务 Workspace 平行目录判不抄。文章的主要价值是**外部同向表述**与「装配 vs 原生」评测基线的设计语言，不在新增可落刀机制。

## 核错摘要

| 文章口径 | 核验结果 | 采信方式 |
|---|---|---|
| Lattice 为企业级 Harness 平台，需求澄清、AI Coding、能力装配、原生 Agent Handoff「已进入实际业务使用或试点」 | 正文自述；文章未给组织归属、产品入口、版本或可复现材料 | **未独立复核**，只作设计自述 |
| 工程对象五件套（Task / Artifact / Workflow / Capability / Execution） | 正文 §02 原文确认 | 文字口径已读 |
| 三层职责（组织管控面 / 协作编排层 / 开放执行面） | 正文 §03 原文确认；文中明示「逻辑职责划分，不要求部署成三个独立系统」 | 文字口径已读 |
| Workflow / Rules / Skills / Context 分离；「任务应显式绑定配置版本，切换执行依据时重新核对受影响的产物与验证」 | 正文 §3.2、§05 原文确认。图中「版本号和任务 A、B 为机制示意」只说明图示编号是示意，**不是**对这条要求的限定 | 文字口径已读 |
| Handoff 应携带「当前目标、已有决策、可用上下文、执行约束、待交付成果」 | 正文 §3.2 原文确认 | 文字口径已读 |
| 多 Agent 角色对话 ≠ 工程协作；应以 Artifact 交接（四问） | 正文 §04 原文确认 | 文字口径已读 |
| 评测基线 = 原生 Agent 独立执行 vs 装配企业能力；评测决定能力去留 | 正文 §06 原文确认；**文中明示「没有实测效果数据」** | 文字口径已读；无数据可引 |
| OpenAI 已将 Codex 执行内核通过 SDK、App Server 等接口开放 | 本轮未联网核 | **未独立复核**，不作立论证据 |
| 前作《大厂都在自建 Harness，为什么开发者却不买账？》 | 本轮未核 | 未复核 |
| 正文内嵌示意图（对象关系 / 三层架构 / Workspace / 交接契约 / 评测示意） | 图片未提取 | **未读**，只采文字 |

## ① 病灶与 Atlas 对应面对照

### 1.1 文章击中的病灶

文章诊断对象是**多执行主体、跨阶段的组织交付**：单个 Agent 越强，跨阶段越容易把错误理解快速传播；会话是临时的，交付事实却要长期存在；把系统建成「Agent 中心」会与快速进化的通用 Harness 正面竞争。文章给出的病灶断言是「真正需要重构的不是 Agent，而是它所处的工程协作体系」。

这不是 Atlas 当前的病案。Atlas 的定位与文章结论同向：**只收口约束层**，不拥有 Agent Runtime，审查实现代码归执行层（`DESIGN.md:86-100`，D72）。因此本轮不按「Atlas 病了、找外部药方」立案，而按「外部实践是否提供可迁移的新机制」核对。

### 1.2 Atlas 对应面（逐族）

| # | 文章机制 | Atlas 等价物 | 状态 |
|---|---|---|---|
| 1 | 以交付任务为中心；会话结束 ≠ 任务完成 | 任务卡 `task.json` + `prd.md` 落 `.atlas/tasks/<ID>/`，任务状态与证据不依赖会话存活 | 等价（`DESIGN.md:106-116`、`:279-296`；`_support/workflow_plan.py:1134-1146`） |
| 2 | 对话不是唯一决策记录；Artifact 可引用、验证、追溯 | 需求作为完整变更包：确认稿 + 强制声明 `fact_snapshot` + 按 FN/Rule/AC 锚定的 delta + 域产品事实作为当前应然 | 等价（`RFC-20261128-01` §2.1.5/§2.1.6；`_support/workflow_plan.py:311-405`；快照登记与 rebase `_support/fact_writeback.py:297-347`、漂移预览 `:1039-1071`） |
| 3 | Handoff 传目标/已有决策/上下文/约束/待交付成果 | `dispatch.md` 组装 PRD、AC 范围、受影响域透镜、按 `paths` 命中的最小结构规范、执行与完成定义 | **部分等价**：目标/上下文/约束/待交付齐；「已有决策」经任务卡 `requirement_root` 指针可达，未内联成段（`_support/workflow_dispatch.py:57-136`） |
| 4 | 交接四问：谁交付 / 依据哪版 / 谁确认 / 不符回哪阶段 | 冻结预测快照 + `workflow-receipt`（从 base 重放暂存补丁复算 tree）+ 原因封闭词表与退出码 + 缺陷回流 + 收口复盘/偏差对账 | 等价（`_support/workflow_dispatch.py:139-170`；`_support/workflow_receipt.py:1-8`；`_support/workflow_causes.py:1-17`；`shared/closeout.md:151`、`:175`） |
| 5 | Execution：执行实例（Runtime/工作区/事件/阶段结果） | `.atlas/runs/` 运行产物 + `attempts.jsonl` 尝试记账 + receipt 补丁重放 | 等价（`_support/workflow_causes.py:14-17`；`_support/workflow_receipt.py:24-30`） |
| 6 | Context / Skills / Rules / Workflow 分离，按任务装配 | `rings/`（应然资产）+ `shared/`（规则契约）+ `skills/`（能力单元）+ workflow 三态机；派工只注入命中 `paths` 的规范 | **部分等价**：结构分层与最小上下文注入成立；Skills/Rules 无任务级按需装配（`DESIGN.md:44-70`；`_support/workflow_dispatch.py:117`） |
| 7 | 能力配置包版本化，任务显式绑定版本 | 包版本 `.atlas/VERSION` + 源包摘要对账（含 MANIFEST 配对与逐文件指名）；solution 锁记录成员 commit / 契约 / `min_atlas` / 切点 | **缺口**：`task.json` 无装配版本字段；`check_version` 只对「戳 ⇔ 源包摘要」，不重算副本现状（`scripts/atlas_check.py:720-739`；`QUEUE.md:69` 已登记副本侧缺口）；solution 锁只覆盖多仓清单（`_support/solution.py:9-28`、`:340-380`） |
| 8 | 权限/安全/质量强制约束交给确定性机制，不只靠提示词 | 门总账 §2.1 共 71 门 + 校验器 + 用户确认门 | **部分等价**：确定性门成立；权限控制与执行隔离明确归执行层，不在 Atlas 面（`shared/gates.md`；`shared/global-rules.md:48`；D72） |
| 9 | 不重造 Coding Agent，保留原生执行面 | Atlas 自身不拥有 runtime：以 skill 瘦桩 + CLI 装进任意宿主，执行交给宿主 Agent | 等价（`DESIGN.md:104-135`；`install.sh` / `adapters/`） |
| 10 | 评测基线 = 原生 Agent vs 装配企业能力 | 消融 L0 宏观锚：装配态 vs 未装配态双独立快照、预登记五件套、裸跑组禁用 Atlas 门当尺 | **协议等价，尚未实跑**（`research/2026-11-21-ablation-outcome-campaign-runbook.md:105-112`；runbook 另有 L0 未跑记录） |
| 11 | 评测决定能力去留；Harness 越深越轻、敢删功能 | atlas-ablate 三层漏斗 + 四护栏（保险型豁免 / 双证据 / 连续 2 代 / 复归触发器），退役一律维护者拍板 | 等价且更严（`skills/atlas-ablate/SKILL.md:66-71`、`:73` 起） |
| 12 | 需求澄清：隐含假设 → 可回答问题 → 有业务责任的人确认关键决策 | 确认稿状态 + 冲突不得静默二选一、须重新确认；域产品事实在确认阶段不动 | **部分等价**：业务决策确认由需求变更包承载；`global-rules.md:48` 的用户确认门管产物操作，不等价业务决策（`RFC-20261128-01` §2.1.5） |
| 13 | Skill 应具备适用范围、输入输出、版本与效果验证机制 | ablate 承载「效果验证」；skill 描述面只有 name/description | **部分等价**：无 per-skill 适用范围/输入输出/版本字段（`skills/*/SKILL.md`；`skills/atlas-ablate/SKILL.md`） |
| 14 | 任务 Workspace 平行目录（`AGENTS.md` + `.harness/{context,handoff,artifacts}` + `repository/`） | 无对应；Atlas 直接工作在真实仓库 + 任务卡目录 | **不抄**（理由见 §④） |

结论：#7 为唯一字段级缺口但无病案；#3、#6、#8、#12、#13 为部分等价；其余等价或更严。文章无实测数据，不能作为任何 Atlas 机制有效性证据。

## ② 机制拆解

1. **交付对象模型**：文章把 Model/Prompt/Tools/Memory/Session/Agent Loop 归为「智能执行」，另立 Task / Artifact / Workflow / Capability / Execution 为「组织交付」。Atlas 的两层模型（项目级应然资产 + 需求级增量执行，`DESIGN.md:44-70`）与任务卡账本已覆盖「任务身份、状态、责任、验收」；Execution 由 `.atlas/runs/`、attempts 与 receipt 承载。差异只在文章把 Artifact 提升为一级对象，Atlas 用「需求变更包 + 域产品事实 + AC/E2E 产物」承载，语义等价。
2. **三层架构**：管控面（流程配置/能力供应/治理反馈）、编排层（Workflow/Context Assembly/Workspace+Handoff/Artifact 反馈）、执行面（原生 Agent）。Atlas 的对应切法是「约束层 vs 执行层」（D72），不自建管控面工作台；文章自己也声明三层是逻辑职责、不必独立部署。
3. **版本化装配**：文章强调「统一发布 Workflow 与 Rules、Skills 配置，客户端按任务绑定版本」，并明确「任务应显式绑定配置版本，切换执行依据时重新核对受影响产物与验证」。Atlas 在**产品事实面**已有漂移对账（`fact_snapshot` 登记 / rebase / 收口冲突确认；`workflow_finish.py:921-922` 明示逐域登记核对归第三批），在**装配面**只有全局版本戳与源包摘要对账，任务卡不记版本；solution 锁只覆盖多仓成员与契约切点。
4. **交接契约**：文章要求 Handoff 不止一句「请继续」，而要带目标、已有决策、上下文、约束、待交付成果。Atlas `dispatch.md` 已带目标（PRD）、AC、域透镜、最小规范、完成定义，并冻结预测快照；「已有决策」通过任务卡 `requirement_root` 指针可达，但未内联成独立段落。
5. **多 Agent 批判**：文章反对角色轮聊，主张 Artifact 交接四问。Atlas 不采用角色对话形态；四问分别由 receipt（谁交付/依据何 tree）、需求 lineage 与 `fact_snapshot`（依据哪版）、review/finish 门（谁确认）、cause 路由 + bug 回流 + 收口复盘（回哪阶段）承载。
6. **能力分层**：Context / Skills / Rules / Workflow 四分离与「能力治理统一、执行路径不统一」= Atlas 的 `rings/`、`shared/`、`skills/`、workflow 分工 + 派工最小注入。差异：Atlas 的装配单位是**平台/项目**，不是**单任务**；文章要求按任务绑定配置版本，这一步 Atlas 无机器面。
7. **评测**：文章主张「原生 Agent 独立执行 vs 原生 Agent + 企业能力」为基线，并让评测决定功能去留。Atlas 消融 L0 已定义同形态双快照（装配态 vs 未装配态），层 3 做「全量 vs 全量−候选组」；四护栏比文章口径更严。文章无实测数据，不能作为任何 Atlas 机制有效性证据。

## ③ 可抄件清单

### A. 任务级交付依据版本绑定（挂观察，不立 RFC）

- **迁移形态**：`dispatch` 时把当前装配版本写进任务执行记录（`task.json` 或 dispatch manifest），`review`/receipt 与 `finish` 各自记录消费到的版本；比对不一致只出 WARN 并列「本卡跨版本执行」事实，不阻断、不改判据。仅 plan 记版本、finish 比对不够——真正的风险面是旧门册下产出 review/receipt、新门册下消费。
- **为什么只挂观察**：仓内无「跨装配版本执行导致判据错配 / 返工」病案；现有装配版本对账（源包摘要 + MANIFEST 配对，`scripts/atlas_check.py:720-739`）、`fact_snapshot` 漂移对账、solution 锁分别覆盖「副本⇔源包」「产品事实」与「多仓清单」，任务级版本是较弱的第四追溯面。按投入面五闸，它未过 G0 消费者闸与 G1 双证据。
- **不重复立项**：`QUEUE.md:21` 已挂「装配漂移族出现『漂移导致结论错误』实证 ⇒ 重开 D92③ 门槛需新证据（DR1 口径）」，`QUEUE.md:69` 已挂副本侧篡改复算缺口；本件不另开同域观察行，只作为两行的并注候选，升室时按 DR1/DR2 与既有行一并复核。
- **若未来立 RFC 的改动面预估**：`_support/workflow_plan.py` / `workflow_dispatch.py`（写版本）+ `workflow_finish.py`（比对与 WARN）+ 契约文本两处 + 单测/变异钉一枚；属慢车道。
- **升室判据**：出现「同一任务跨 `atlas update` 且 review/receipt/finish 判据变化导致误判 / 返工」实证 ≥1 例，或需要回答「这张卡按哪版契约验收」只能靠时间戳猜的实证 ≥1 例。
- **出室判据**：该字段被机器承载，或连续两代无上述实证。

### B. Handoff 显式「已有决策 / 剩余风险」段（判不排期）

- **迁移形态**：`dispatch.md` 增两段，从任务卡 `requirement_root` 指向的确认稿与未决项派生。
- **为什么不排期**：没有下游阶段消费方——Atlas 确认稿已可通过 `requirement_root` 指针直达，`prd.md` 也带指针；长任务续跑由 `guarded_continuation` 承载，不存在文章所述的「多 Agent 轮聊式事实损耗」。没有病案时内联成段只会增加派工噪声。重开判据 = 多执行者/跨会话派工形态出现且有信息丢失实证。

## ④ 不抄件清单及理由

| 不抄件 | 理由 |
|---|---|
| 组织管控面 Web 工作台（流程配置 / 任务状态 / 版本关联 / 平台级度量） | Atlas 是装进业务仓的约束层包与 CLI（`DESIGN.md:86-100` D72），不做平台产品；平台级度量会跨层，且与「不拥有 runtime」定位冲突。仓内只读度量（`_support/governance_metrics.py`）不等于平台工作台 |
| 任务 Workspace 平行目录（`AGENTS.md` + `.harness/{context,handoff,artifacts}` + `repository/`） | Atlas 直接工作在真实仓库 + `.atlas/tasks/<ID>/`；平行工作区会制造第二份上下文与落点，违反单一真相源；且无消费方 |
| 角色化多 Agent 编排（Product/Architect/Coding/Testing Agent 顺序对话） | 文章自己判其为反模式；Atlas 用 Artifact + 门 + 原因路由承载交接，不引入角色会话层 |
| 自建 Agent Runtime / 多宿主 Adapter 体系 | 超出单包边界；维护者已明确不做全平台兼容与全平台 hook，只保留最小必要平台兼容 |
| 平台侧能力版本化分发服务 | Atlas 以 git / npm 包版本 + `install.sh --update` 分发；再加服务端版本目录 = 第二套版本真相源。注意：本条不否定 §③-A 的任务级版本记录 |

## ⑤ RFC 起案建议

**不立 RFC。** 理由：绝大多数机制已有等价或更严档；唯一缺口的任务级装配版本绑定无病案，未过 G0 消费者闸与 G1 双证据（`proposals/README.md:91`），只入既有 QUEUE 装配漂移行的并注候选。文章可作为两类**外部同向弹药**留档：① 「装配企业能力 vs 原生 Agent」的评测基线表述（支撑消融 L0 的设计语言，L0 目前记录为未跑）；② 「Harness 应越来越轻、评测决定功能去留」与 atlas-ablate 目标函数同向。两件均不产生新判据。

前置问题（若未来因实证重开 A 件）：跨版本 WARN 是否需要区分「判据面版本」与「提示面版本」？漂移后已产生的 review/receipt 是否要标记为旧版契约产物？——当前均无消费场景，不预设答案。

## 评审记录

**第 1 轮：A/B 两路并行对抗评审（2026-12-05，冻结输入 = 本备忘 v1 + `article.txt`；两路互不可见）**

| 编号 | 意见 | 处置 |
|---|---|---|
| A-M1 | 「check_version 覆盖副本与源包一致」不实，门只重算源包摘要；副本篡改由 `QUEUE.md:69` 另案登记 | **采纳**：§1.2 #7、§③-A 改为「只对戳⇔源包摘要 + MANIFEST 配对」，并引 `QUEUE.md:69` |
| A-M2 | 「只入 QUEUE 观察行」未对账既有行 `QUEUE.md:21` / `:69` | **采纳**：§③-A 改为既有行并注候选，不新开同域观察行 |
| A-M3 | `fact_snapshot` 漂移证据锚错：`workflow_finish.py:824` 只判「已声明/未声明」，真正漂移重锚在 `fact_writeback.py` | **采纳**：改引 `fact_writeback.py:297-347`、`:1039-1071`，并注明逐域登记核对归第三批 |
| A-m1 | 「门总账 127 行」不实 | **采纳**：改为 §2.1 共 71 门（文件 212 行） |
| A-m2 | 「版本绑定处标注机制示意」误读 | **采纳**：核错摘要注明「机制示意」只指图中编号，不是对版本绑定要求的限定 |
| A-m3 | 族数计数不一致 | **采纳**：删全文族数表述，以 §1.2 表为准 |
| A-m4 | `grep VERSION` 只证大写；`DESIGN.md:295` 状态词与代码 `todo` 不一致 | **采纳**：缺口改述为「task.json 无装配版本字段」；状态机改引 task.json 字段与 §7 |
| A-m5 | 漏「业务责任人确认关键决策」与「Skill 适用范围/输入输出/版本/效果验证」 | **采纳**：§1.2 增 #12、#13 两行（部分等价） |
| B-M1 | 「唯一缺口」漏查 solution 锁（成员 commit / 契约 / `min_atlas` / `acceptance_cutover`） | **采纳**：§1.2 #7 补 solution 锁为部分等价；A 件改写为「任务卡未引用 solution 锁或工具版本」 |
| B-M2 | ③-A 与 ④「客户端版本化装配不抄」自相矛盾 | **采纳**：④ 收窄为「自建 Runtime / 多宿主 Adapter 体系」，并加注不否定任务级版本记录 |
| B-M3 | #6/#8 等价过宽；#8 不含权限/执行隔离（D72 边界外） | **采纳**：两行改为部分等价，删「多数全等价」的绝对表述 |
| B-M4 | 引 D92③ 作通用「无病案不预立」属误用（ANALYSIS-20261130-02 A2 已判） | **采纳**：改引 `proposals/README.md:91` 的 G0 消费者 / G1 双证据闸 |
| B-m1 | A 件观察点错位：plan 记录、finish 只 WARN 抓不到旧门册产出的 review/receipt | **采纳**：迁移形态改为 dispatch 记录 + review/receipt/finish 各自记录并比对 |
| B-m2 | L0 只是协议、尚未实跑 | **采纳**：§1.2 #10 写「协议等价，尚未实跑」 |
| B-m3 | 状态机引文失真 | **采纳**：同 A-m4，不再引状态词表 |
| B-m4 | 漏 Execution 映射、Skill 元数据、度量面 | **采纳**：§1.2 增 #5、#13；④ 度量行限定为「平台级工作台」 |
| B-m5 | B 件「单卡单执行者」前提与 `guarded_continuation` 长任务续跑不符 | **采纳**：§③-B 改为「无下游阶段消费方 + 确认稿指针可达」 |

**复核结论**：两路均无 Critical；上述 17 条全部采纳并落入 v2。两路一致确认「判不立 RFC」成立：最接近的任务级版本绑定虽有 finish/receipt 消费面，但仓内零病案，未过 G0/G1；Handoff 风险段无下游消费者。无新增 blocker，无需第三轮。

## 拍板记录（2026-12-05）

维护者原话：「按你推荐来」。处置 = 案 1 A（接受判不立项，观察行保留）/ 案 2 B（任务级版本记录不现在做，先观察，重开锚 = QUEUE 本行升室判据）。无 RFC、无代码与门禁改动。
