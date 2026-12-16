# ANALYSIS-20261216-04：hindsight 会学习的 agent 记忆（observations 精化、常驻页面、判断模型）——机制备忘

> **来源批次**：2026-12-16 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「hindsight 会学习的 agent 记忆」的一行（用标题指代，不用行号）。
> **仓库**：[hindsightai/hindsight](https://github.com/hindsightai/hindsight)。与本工作区已装的 Hindsight 记忆层**仓级同源可证**（README「The project … now at github.com/hindsightai」+ 本地 `~/.hindsight/coding-agents/package.json` 的 `repository` = `github.com/vectorize-io/hindsight.git`）；**版本实核**：服务端 `hindsight-api` = **1.3.2**（`~/.hindsight/venv` 与 `GET /version` 一致，= 上游 `hindsight-all-npm` 1.3.2，不落后）；旧的是 **coding-agents 集成壳 0.9.1**（hooks/MCP wrapper，`devDependencies` 指 `hindsight-all ^0.10.2`，不承载判断模型）；服务端 env **无 `HINDSIGHT_API_DECISION_MODEL_*` 键** ⇒ 判断模型未启用（回退普通 LLM 路径），属**配置未用**而非版本旧。
> **取证**：HEAD `39803fb`（提交「feat(dev): isolate local checkouts — own databases and ports per work…」，2026-12-15T18:06:27Z）；取证日期 2026-12-16；只读抓取 README、`hindsight-docs/docs/developer/{observations,decision-models,pages,mental-models}.mdx`；已核存在：`retrieval.md`/`retain.md`（`.md` 非 `.mdx`）、论文 arXiv 2512.12818（标题「Hindsight is 20/20: Building Agent Memory that Retains, Recalls, and Reflects」）、LICENSE（MIT / Copyright 2025 Vectorize AI, Inc.）；benchmarks 站、源码、论文正文未读；未克隆。
> **许可证**：MIT（LICENSE 头部已核「MIT License」/「Copyright (c) 2025 Vectorize AI, Inc.」）。
> **外部数字口径**：星数 73,710★（周榜快照，+8,856/周）**未独立复核，勿直引**；「LongMemEval SOTA」「独立复现（Virginia Tech / Washington Post）」「约 40% LLM 调用削减」「20 条记忆刷新 3→1 次调用、输入 token −70%」「45 模式 Memory Defense」均为项目自报/文档口径，**未独立复核**。
> **读法**：只用 curl 只读抓取原文，外部仓库一行未运行。
> **引用约定**：下文不带前缀的路径/行号指外部仓库 hindsight@`39803fb`（文档路径相对仓根）；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：已评审（tech-proposal-reviewer 一轮），记录见 §7。

## 0. 一句话结论

**判不立项（G1 无病案，`atlas:skills/atlas-ablate/SKILL.md:241`）。** Hindsight 是三件与 Atlas 观察行同题的机制的外部实现：**observations 证据化归纳**（引文 + proof count + 精化不覆盖 + 新鲜度意识 + 失效重建）、**常驻页面/心智模型**（DB 读取零 LLM、后台增量刷新、不读其他页防反馈环）、**判断模型分诊**（typed answer，只判不写），另有零 LLM 的 Observation Tree。它们分别挂「自维护事实的时效锚」行、`docs/map` 常驻知识面与「错题本」行弹药③（两级结构）。消费面要说准：Atlas **无跨会话记忆服务**（无 bank / observations / facts 存储），仓内只有**单任务召回快照面**（`atlas:_support/recall.py` 经 `dispatch_task` 消费，预测/manifest advisory），不构成 Hindsight 式记忆检索面；仓内无真实病案。本工作区已装同名记忆层——observations/pages 同形态在役；**服务端 1.3.2 与上游一致**，判断模型未启用（服务端 env 无 `DECISION_MODEL_*`，回退普通 LLM 路径），属配置未用而非版本旧。不立 RFC、零改动。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 73,710★（+8,856/周） | 2026-12-16 周榜快照，未独立复核 | 标自报 |
| 「most accurate agent memory system ever tested」「state-of-the-art performance on LongMemEval」 | README 自述；同段称「independently reproduced by research collaborators at the Virginia Tech … and The Washington Post. Other scores are self-reported by software vendors.」——**本备忘未核复现** | 全部标自述，勿直引 |
| 「cut LLM calls by about 40% at the same pass rate」（consolidation eval） | `observations.mdx` §Decision-Model Triage 自报 eval 口径，未跑 | 标自报 |
| 「20-memory refresh from 3 LLM calls to 1 and cut its input tokens by about 70%」（refresh cost eval） | `pages.mdx` §Cheaper Refreshes 自报，未跑 | 标自报 |
| Memory Defense「45 patterns」「redact or block」 | README 正文自述；实现未读 | 标自述 |
| 与本工作区 Hindsight 同源/版本 | 仓级同源可证（README「now at github.com/hindsightai」+ 本地 package.json repository = `github.com/vectorize-io/hindsight.git`）；**服务端 `hindsight-api` = 1.3.2**（`~/.hindsight/venv` + `GET /version`），与上游 `hindsight-all-npm` 1.3.2 一致；集成壳 coding-agents = 0.9.1（不承载判断模型）；服务端 env 无 `HINDSIGHT_API_DECISION_MODEL_*` | 已核；判断模型未启用=配置未用，非版本旧 |
| 许可证 MIT | LICENSE 头部逐字核「MIT License」/「Copyright (c) 2025 Vectorize AI, Inc.」 | 已核 |
| 论文 arXiv 2512.12818 | 存在，标题「Hindsight is 20/20: Building Agent Memory that Retains, Recalls, and Reflects」；正文未读 | 已核存在，不引内容 |

## 2. ① 病灶与 Atlas 对应面对照

| Hindsight 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **observations 证据化归纳**：合并后的信念，带**精确引文 + proof count**，新证据抵达时「refined rather than overwritten」（支持 / 弱化 / 矛盾都留史）；「Freshness awareness: when newer memories haven't been consolidated yet, `reflect` treats the affected observations as stale and verifies them against raw facts」（`observations.mdx` §What Are Observations? / §How Consolidation Works） | 「自维护事实的时效锚」观察行（`atlas:duty-review/QUEUE.md:22`：旧数字当现证）；「错题本」行（`atlas:duty-review/QUEUE.md:71`：证据簇 / 验证 / 回流） | 同题外部实现：把「信念随证据演化 + 新鲜度信号」做成数据结构；Atlas 行处观察期（至 2027-01-05，零实例归档），无病案 |
| **新鲜度信号与陈旧判定**：心智模型带「其范围内上次写入后是否有新记忆」信号——**落后仍可见，但不再短路检索，须对照下层核验**；「A mental model is not a cached answer that goes stale silently」（`mental-models.mdx`） | `docs/map/index.md:4`「锚定版本 …（2026-11-19 复核）」；env-reds「最近复验」；时效锚行 `atlas:duty-review/QUEUE.md:22` 候选形态「引用处写（YYYY-MM-DD 复核）」 | 同向：Atlas 的「复核日期」是静态标注，Hindsight 的 freshness 是运行时信号；无可抄的 Atlas 消费面 |
| **常驻页面 / 心智模型**：一个问题一个常驻答案，后台重写；**读取是数据库读，零检索零 LLM**；增量刷新「physically untouched」避免 LLM 改写漂移；**不读其他页**（防互相引用成反馈环）；可投影为磁盘 markdown（`hindsight fs mount`）；文档级搜索由 agent 主动调用而非每轮注入（`pages.mdx`、`mental-models.mdx`） | 常驻知识面：`docs/map/index.md:4` 锚定版本与复核日期；QUEUE 观察室的归纳行 | 同形不同层：Atlas 用文件 + 复核日期；Hindsight 用后台增量刷新 + freshness 信号。作为「常驻派工知识面」参考（无消费面） |
| **判断模型分诊**：`hs-decide-1-flash`（0.8B，Apache-2.0）回答 short, typed questions（yes/no、选一、概率）；consolidation 中「restates an observation」→ 当证据，「chatter」→ 跳过，「changes / new」→ 仍交 LLM；**判断模型从不写观察文本**；召回排序、reflect、页面增量刷新同用；模型失败只损失节省（回退 LLM）；「typed answer … nothing to parse and nothing to go off-script」（`decision-models.mdx`） | 「判据可被形态满足」族（`atlas:duty-review/bugs.md:65`）；「错题本」行弹药③「两级结构：规则初筛 + 语义复核」（`atlas:duty-review/QUEUE.md:71`，挂起观察）；ablate 目标函数（`atlas:skills/atlas-ablate/SKILL.md:6`：产出质量 × 速度） | 同向：structured/typed 输出减少解析与「可被措辞满足」；两级结构有实物样本 +1；Atlas 无对应检索/记忆消费面，不立项 |
| **Memory Defense**：每 bank 可选策略，每次 retain 扫 secret/PII（45 模式），命中 redact（`[REDACTED:github_token]`）或 block；多语言默认（原语言保留、实体原字保留）（README §Core Concepts） | 「零业务上下文」硬约束（`atlas:shared/global-rules.md:136`）；出站上报边界 | 外部同向：入向记忆脱敏 vs Atlas 出向规则缺陷上报；无冲突 |
| **retain / recall / reflect 三操作 + 检索阶梯**：retain 用 LLM 抽事实/时间/实体/关系并归一；recall 四路并行（语义 / BM25 / 图 / 时序）→ 倒数排名融合 → 交叉编码重排 → token 截断；reflect 深推理；检索阶梯 = 心智模型 → observations → raw facts（每层更贵更不确定）；bank 隔离严格（`no cross-bank leakage`）（README §The Three Operations、`mental-models.mdx`） | Atlas 无跨会话记忆服务；仓内有单任务召回快照面（`atlas:_support/recall.py` 的 `freeze_prediction_snapshot:146` / `build_dispatch_manifest:404` / `render_manifest_section:500`，经 `dispatch_task`（`atlas:_support/workflow_dispatch.py:140-196`）消费），属预测/manifest advisory（`atlas:duty-review/QUEUE.md:93` 引） | 参照：上下文分层组装的工程形态；无 Hindsight 式记忆检索面 |

**病案判断**：Atlas 仓内没有「旧事实当现证」「信念无证据演化」「常驻知识面漂移」「判断被措辞满足」的真实病案（**仓内 n=0**；时效锚行 `QUEUE.md:22` 的 n=1 为外部文章案例，勿并读）；G1 不满足。Hindsight 在本工作区在役的是 observations/pages 同形态（服务端 1.3.2 与上游一致；集成壳 0.9.1 不影响引擎能力），**判断模型未启用（服务端 env 无 `DECISION_MODEL_*`）**——本批价值主要在「判断模型分诊」与「Observation Tree」两件尚未启用的机制对照。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 记忆分型与三操作（README §Core Concepts）

- 四种形态：**World facts**（关于世界的事实）/ **Experiences**（agent 自身经历）/ **Observations**（合并后的证据支撑信念）/ **Mental models**（由 observations 与 facts 综合的常驻理解）；记忆住 **bank**（一个用户/agent/项目的「脑」，隔离严格，无跨 bank 泄漏；bank 可带 **disposition traits** 如 skepticism / literalism / empathy 影响 reflect）。
- **Retain**：`client.retain(bank_id, content, context, timestamp)`；LLM 抽取关键事实、时间数据、实体、关系，归一为 canonical entities、时间序列、检索索引。
- **Recall**：四路并行（语义向量 / BM25 关键词 / 实体-时间-因果图 / 时序过滤）→ 倒数排名融合 → 交叉编码重排 → 截 token。
- **Reflect**：对既有记忆做更深分析（例：项目管理找风险、销售反思有效外联、支持反思未答问题）。

### 3.2 observations（`observations.mdx`）

- 自动后台合并：新事实与既有 observations 比对 → 模式识别 → 创建/精化；每条带支持记忆引用（含引文）与 proof count；**refined rather than overwritten**（历史保留）。
- **决策模型分诊**（§Decision-Model Triage）：consolidation 前小模型先判 easy facts —— restates → 附为证据；chatter → 跳过；changes/new → 交 LLM；答案分歧或请求失败也交 LLM（停电只丢节省）；「decision model never writes an observation's text」。
- **近重对账**（§Near-Duplicate Reconciliation）：默认阈值 0.97；同类比较后做 focused check 决定 **merge**（证据集合并）或 **keep**；读全文比对，数字 / 否定 / 实体 / 语言差异会被保住；只比较同 tag scope；`observation_scopes: "shared"` 可跨易变 tag 归并。
- **Observation 失效与重建**（`observations.mdx` §Observation Lifecycle & Invalidation，`:311-340`）：observations 派生自源记忆——源记忆被删 ⇒ 派生 observations 删除，剩余源记忆的 consolidation 状态重置后重建；`DELETE .../observations` 可强制重合成。**这是「旧证据失效」的核心件**：只抄「引文 + proof count」不抄失效路径，等于抄了证据不抄纠错。
- **dedup 部署边界**：近重对账只在 PostgreSQL 部署运行，Oracle 上按阈值跳过（`observations.mdx:76` 段）。
- **mission 覆盖边界**：bank 配置自己的 observations mission 时，chatter 不再被小模型跳过、交 LLM 按 mission 处理（`observations.mdx:66` 段）。
- **可关闭**：`HINDSIGHT_API_ENABLE_AUTO_CONSOLIDATION=false` 或每 bank 配置；可 targeted consolidate。

### 3.3 心智模型与页面（`mental-models.mdx`、`pages.mdx`）

- **心智模型** = 对 bank 的常驻答案：定义一次问题，后台写入与重写；读取是 DB 读（零检索/零综合/零 LLM）；后台跟踪「范围内是否有新记忆」决定重建（即时或计划）；声称增量重建「physically untouched」避免 LLM 重写漂移；给 reflect 时带 freshness signal——落后模型仍显示但不再短路检索；scope（tag）决定读哪些记忆、谁能看。
- **Pages** = 默认化的 mental models：由 observations 构建、增量刷新、**从不读其他页**（防反馈环）、更大内容预算；文件夹树（任意嵌套，页名同夹唯一）；`hindsight fs mount --bank <id>` 投影为带 YAML frontmatter 的真 markdown；文档级搜索（全文 + 语义融合，无重排），「Search is a tool an agent *chooses* to call … rather than content pushed into its context on every turn」。
- 页面刷新配决策模型：只对「上次刷新后新增记忆」逐个问小模型「是否可能改变该页」；都不行则零 LLM；>200 条新记忆或决策模型失败回退 reflect；自报 20 条记忆刷新 3→1 调用、输入 token −70%（自述 eval）。
- **Observation Tree**（`observations.mdx:363`、`pages.mdx:53`）：把 bank 的 observations 按主题分组成文件、**不花模型调用**——比 pages（需 LLM + 后台刷新）便宜一个量级；形态最接近 `docs/map` 与 QUEUE 观察室的「归纳行」。

### 3.4 决策模型（`decision-models.mdx`）

- 回答短小 typed 问题（yes/no、which、probability），亚秒级；覆盖 recall 排序、consolidation 分诊、reflect「证据够不够」、pages delta 刷新；三种模型：`hs-decide-1-flash`（0.8B，Apache-2.0）、`hs-rerank-1`（114M，MIT）、`hs-embed-1`（112M，MIT），八语言；可自托管或 Hindsight Inference（$0.02/M input tokens 自报）。
- 「Judging is not writing」原则：判断类调用不该是整段生成 + 解析（文档原话「Judging Is Not Writing」节；不引未核意译）。
- 模型失败/不可用：回退到既有的 LLM 路径（只损失节省）。

### 3.5 安全与合规面（README）

- Memory Defense：opt-in per-bank，扫每次 retain 的 secret/PII（45 模式），redact 或 block。
- Multilingual、bank 模板、PostgreSQL/Oracle 部署、K8s Helm、Cloud 托管等属产品面（未读）。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **证据化归纳**：引文 + proof count + 精化不覆盖 + 新鲜度意识 + 近重 merge/keep 检查 + **失效重建**（源记忆删除 ⇒ 派生 observations 删除并重置重建，`observations.mdx:311-340`） | `observations.mdx` | 并注「自维护事实的时效锚」行（`atlas:duty-review/QUEUE.md:22`）与「错题本」行（`:71`）作外部形态；Atlas 行处观察期，不提前立项 | 无改动（观察） | 观察 |
| B | **常驻答案页**：后台增量刷新、读取零 LLM、freshness 信号、不读他页防反馈环、主动搜索不推送 | `pages.mdx`、`mental-models.mdx` | 仅作 `docs/map/index.md:4`「复核日期」/常驻知识面形态参照；若该观察行升室做「常驻派工知识面」缓存，这是外部先例 | 无改动（观察） | 观察 |
| C | **判断模型分诊（typed answer，只判不写）** | `decision-models.mdx`、`observations.mdx` §Decision-Model Triage | 并注「错题本」行弹药③「两级结构：规则初筛 + 语义复核」（`atlas:duty-review/QUEUE.md:71`）与 ablate 降本目标（`atlas:skills/atlas-ablate/SKILL.md:6`）；数字自报，不作证据 | 无改动（并注） | 外部同向 |
| D | **Memory Defense 模式**（每 bank 扫 secret/PII，redact/block） | README §Core Concepts | 外部同向（入向脱敏）；Atlas 已有出向「零业务上下文」（`atlas:shared/global-rules.md:136`）；无新增 | 零改动 | 外部同向 |
| E | **检索阶梯（心智模型 → observations → raw facts）+ 四路检索融合** | `mental-models.mdx`、README §The Three Operations | 参照；Atlas 无 Hindsight 式检索面（单任务召回快照 = `_support/recall.py` 经 `dispatch_task` 消费） | 零改动 | 参照 |
| F | **Observation Tree 确定性分组**（observations 按主题分组成文件，零模型调用） | `observations.mdx:363`、`pages.mdx:53` | 比 pages 更贴 `docs/map` / QUEUE 归纳面的零成本形态；若该观察行升室做「常驻知识面」，先抄这件再考虑 pages | 无改动（观察） | 观察 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| Hindsight 服务端 / bank 架构 / LLM 抽取管线 / Cloud | 产品与基础设施面；Atlas 不提供记忆服务；本工作区已装同名记忆层 |
| disposition traits（skepticism / literalism / empathy） | 提示调参，不是可迁移机制 |
| LongMemEval / 复现声明 / 40% / 70% 等自报数字 | 未独立复核，勿直引 |
| 把「判断模型」搬进 Atlas 判分面 | 与 D206 消融判分口径（ablation 专用）不是同一层；且「判断模型从不写观察文本」只是分诊形态，不是判分面 |
| **抄件 C 被错题本弹药③引用前** | 须先过 **`atlas:skills/atlas-ablate/SKILL.md:257` 硬禁令「不建分类器（RFC-20261101-04 永不做 LLM 分类）」**；且 ablate 侧 token 未测（`:261-263` 手工转录 / 禁遥测、放弃逐机制 token 归因），「降本」只能作方向不作证据 |
| 多语言 / 部署 / Helm / 多 provider 集成 | 产品面 |

## 6. ⑤ RFC 起案建议

**不立 RFC。** G1 不满足（Atlas 仓内零病案、无跨会话记忆服务消费者）；本工作区在役的是 observations/pages 同形态，判断模型面本地未核、落后上游——本批价值主要在「判断模型分诊」与「Observation Tree」的外部机制对照（供既有观察行升室时引用）。

**前置问题清单**（呈维护者，不代判）：
- 抄件 A/B/C 是否只在既有观察行升室判据触发时（时效锚 ≥3 实例；错题本弹药③被引用）才对照本备忘？
- 「常驻派工知识面缓存」（抄件 B）若立项，是否属于慢车道契约面，且需先有 `docs/map` 复核面之外的消费实证？
- 本工作区 Hindsight 实核 = 服务端 `hindsight-api` 1.3.2（与上游一致）/ 集成壳 coding-agents 0.9.1（可择机升级）；判断模型未启用（服务端 env 无 `DECISION_MODEL_*`）——是否要在服务端 env 配 `HINDSIGHT_API_DECISION_MODEL_PROVIDER` 试跑判断模型分诊？

## 7. 评审记录

**已评审（2026-12-16 tech-proposal-reviewer 单评审人一轮对抗评审）：需修改后通过（修后通过）。** 0 Critical + 5 Major + 9 Minor，全部处置。Major = M1「Atlas 无检索消费面」不实——收窄为「无跨会话记忆服务」，并补单任务召回快照面（`_support/recall.py` 经 `dispatch_task`，改锚 `workflow_dispatch.py:140-196`）；M2「已在役」拆开（observations/pages 在役；判断模型面本地未核、0.10.x vs 上游 1.3.2）；M3 补 `SKILL.md:257` 分类器硬禁令与 token 未测边界；M4 补 Observation 失效重建（`observations.mdx:311-340`）与 dedup 仅 PostgreSQL 边界（`:76`）；M5 补 Observation Tree 零 LLM 确定性分组（`:363`、`pages.mdx:53`）为可抄件 F。Minor = 仓内 n=0 vs 时效锚 n=1 分列、mission 覆盖边界（`:66`）、`single-source.md:74` 跨域借锚删除、LICENSE/论文/retrieval 收敛为已核、仓级同源可证、意译删除、`env-reds.md:50` 与 `:57-137` 行号、typo、后置措辞改条件句。**第二路双评未跑（如实标注）**：成本考虑；如需可另会话贴「补评 ANALYSIS-20261216-04」。（2026-12-16 主会话复核更正：评审 M2 引用的本地版本差来自 coding-agents 集成壳 0.9.1 与其 devDependency `^0.10.2`；实际服务端 `hindsight-api` = 1.3.2 且与上游一致，判断模型未启用是服务端 env 未配置，不是版本旧——§0/§1/§2/§6 已按实核更正。）
