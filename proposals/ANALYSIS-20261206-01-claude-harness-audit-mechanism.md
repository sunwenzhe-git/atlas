# ANALYSIS-20261206-01：Claude Code `/claude-api harness-audit` 与智能体减法文章机制评估

> 状态：**已双评（2026-12-06 A/B 两路只读对抗评审，修后通过）· 已拍板 A（2026-12-06：判不立项，挂 `QUEUE.md` 观察、零改动）**
> 来源：[微信公众号《给智能体做减法：Claude Code 官方推出 harness-audit，顶级团队正在拆掉自己写的 Harness》](https://mp.weixin.qq.com/s/Utkz1OgOCdaQTOiObd9B1w)（作者：随机比特；抓取归档：`archive/2026-12-06/article-eval-claude-harness-audit/work/wx_article.txt`，共 74 行 / 2,576 字符，不含换行 2,503 字符）
> 口径：原文全文已读；外部事实经公开网络检索交叉核验（Claude Code v2.1.335 `/claude-api harness-audit` 发布事实、UT Austin `ext` 研究、IBM Research CUGA/VAKRA 基准）；**作者本地 15 组重构对比数据无仓库/commit 锚点，标「未独立复核，勿直引」**；本文为评论文章，无开源代码与许可证。
> 初判一句话：**判不立项**（适用门 = `skills/atlas-ablate/SKILL.md` §3.5 G0/G1 + 在案裁决冲突：`research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md` 两日前刚裁定文本面消融 P2/P3「暂不立项」）。文章核心主张与 Atlas `atlas-ablate`（D206）高度同向，但 Atlas 既有「三层漏斗 + 四护栏 + `text_surface_usage.py` P0/P1」在机制严谨度上已高于启发式 diff 审计；唯一可留作参考的「五类旧脚手架审计清单」无仓内病案消费面，且自动 LLM 分类器与 `SKILL.md:143` 硬禁令冲突，拟于拍板后挂 `duty-review/QUEUE.md` 观察（待维护者拍板后落盘）。

---

## 口径与事实核错声明

| 外部口径 | 核验结论 | 说明 |
|---|---|---|
| Claude Code v2.1.335 推出 `/claude-api harness-audit` | **真实存在**（2026-12-03 发布） | 官方定位为**只读模式**扫描直接调用 Claude API 的项目，识别为旧模型编写的冗余脚手架（循环上限、激进上下文压缩、冗余子智能体编排、重复负向提示词、会话初始化样板），以标准 `diff` 形式输出删减建议，不自动改写文件。 |
| 作者实测：删 380 行、15 组重构任务 Token -56.3%（192k→84k）、轮数 26.5→13.8、超时 26.7%→0%、成功率 66.7%→93.3% | **未独立复核，勿直引** | 文中仅称「本地工程」，无仓库链接、无任务集、无模型版本与复现脚本；`claude /claude-api harness-audit` 命令行写法与 `harness_policy:` YAML 均为作者示意拼装，非 Claude Code 官方配置 schema。 |
| UT Austin 研究：「剥离僵硬规则后，200k 窗口事故审计测试从连续零分恢复通过」 | **核对有失真，已更正** | 实为 UT Austin（Ron Yifeng Wang & Aditya Akella）的 `ext` 验证式线束研究：并非单纯「删掉规则」，而是允许智能体编写压缩/预算策略并由 **Z3 SMT 求解器**做数学安全校验后再加载（Mastodon 任务 0/150→147/150、事故审计 199/204）。 |
| IBM 研究院多跳基准：「精简上下文与调用链后成功率从 19% 跃升至 52.8%」 | **数字真实、归因有简化，已更正** | 实为 IBM Research 在 **VAKRA** 企业基准上用 **GPT-OSS-120B** 测 **CUGA** 智能体：提升来自三项工程改造——① 代码优先脚本改为逐步原生函数调用、② 用嵌入/混合检索做**工具预筛选（Tool Shortlister）**、③ 受控终答管线（格式与重试门），并非单纯「做减法」。 |
| 开源许可证 | **不适用（无代码仓）** | 仅评论文章；无第三方代码引入，不触发许可证冲突。 |

---

## ① 病灶与 Atlas 对应面对照

### 1.1 外部病灶假设

早期弱模型需要外层脚手架（硬编码循环上限、激进上下文清退、多层嵌套子智能体、每轮注入恐吓性负向提示词）兜底；当底层模型具备长程规划与自编排能力后，这些防御层反而挤占上下文、诱发自我审查死锁与超时截断。药方 = 用 `/claude-api harness-audit` 做只读审计并输出删除 diff，把软性提示词检查外移为确定性物理门禁（静态类型检查、单测）。

### 1.2 Atlas 对应面

| 维度 | Atlas 现状（带仓库锚点） | 对照结论 |
|---|---|---|
| **减法哲学与触发锚** | `skills/atlas-ablate/SKILL.md:15-28`：明确「Atlas 全部附加物都是成本项，模型能力提升后当年脚手架会变成限制」，以**模型代际**为锚周期性出减法清单。 | **已有更严等价**（Atlas 以代际 + 实测证据驱动，而非随时手动跑一次静态审计）。 |
| **只读审计与不自动删改** | `skills/atlas-ablate/SKILL.md:34`（「只出证据与减法清单，退役执行一律维护者拍板」）；`scripts/ablate_all.py:8-13`（隔离副本只读观测，不改目标工作树）；`scripts/ablation.py:6,10,14-18`（项目外快照、不自动还原）。 | **已有等价且更安全**（隔离副本 + sha256 逐字节还原，比启发式 diff 更防误删）。 |
| **提示词/文本面瘦身与负向约束密度** | `proposals/RFC-20261204-01-agent-text-surface-audit-ablation.md:60-78` 已落刀 P0/P1（`scripts/text_surface_usage.py`），将文本面分为 `mirror` / `enforceable`（「转检查器后删文字」） / `judgment`。全仓实测 42 份 / 798,260 B 装配面文本在真实任务期间 40 份零打开（`research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md:9-12`），`shared/gates.md`、`shared/independent-review.md`、`shared/closeout.md`、`skills/frontend-design/` 等确含高密度硬约束词，但多属领域/契约硬边界而非情绪恐吓；且 P2/P3 于 2026-12-04 刚裁定**暂不立项**（`sample_n=1`，重开需 `>=10` 个真实会话，`RFC-20261204-01-p2-p3.md:22-23,41`）。 | **已有 P0/P1 等价；文本体量与自动删减问题已在案暂缓**。 |
| **确定性物理门禁与循环上限** | `scripts/atlas_check.py` + `validators/` + `shared/gates.md` 构成外置确定性物理门禁主体；`_support/workflow_causes.py:18-19,35,86` 仅设外层 `workflow.max_verify_attempts`（缺省 `2`）触发 `EXIT_BUDGET = 3`（`budget_exceeded` 暂停转人工），无内层 30 轮死循环强截断。 | **Atlas 本身即是「确定性物理门禁外置」架构**，无 30 轮强截断或压缩死锁病案。 |
| **会话启动样板 / 每轮提示注入** | `extensions/pi.ts:8-9`（`before_agent_start` 挂载蓝图指引、`turn_end` 门失败注入提示）+ `shared/global-rules.md:135`（`.atlas/runs/pi-turn-failures.json` 去重防逐轮复读）；`patches/project-wiring/agent-pointer.md:1-23`（目标仓 `AGENTS.md` 23 行常驻指针）。 | **已有去重节流与轻指针控制，无膨胀/复读病案**。 |
| **子智能体编排与工具数量** | `agents/` 下仅定义 `agents/atlas-reviewer.md:1-39`；配合 `shared/independent-review.md:15-16`、`shared/global-rules.md:104`（并发 ≤ 4 扇出）、`skills/atlas-onegate/SKILL.md:72-77`（并行双评审）、`skills/atlas-structure/references/spec-task-planning.md:62`（可选只读并行），属 fresh-context 独立并行审查/只读辅助，非嵌套汇报型微子智能体链；`skills/` 为按需读取（如 `skills/frontend-design/SKILL.md:14`），无百级工具全量塞入提示词的消费面。 | **病灶未命中**（无微子智能体链与工具过载消费面）。 |

---

## ② 机制拆解（文件与行为证据）

文章与 `/claude-api harness-audit` 可剥离出 4 项具体机制：

1. **五类旧脚手架静态/语义扫描 + 只读 Diff 提案**（`/claude-api harness-audit`）：`wx_article.txt:18` 原文列举四类（循环次数上限、过度嵌套的子智能体、粗暴的上下文清退逻辑、侵入式负向提示词），结合外部官方发布说明交叉核验补全第 5 类（会话启动样板代码），以只读 `diff` 形式输出删减建议供人工审阅。
2. **提示词负向束缚外移清单**（文章 §03 第一条）：排查系统提示中的「绝对不能出错」「必须反复自我核对」等诱发自审死锁的软警告，将其转化为外部静态检查脚本。
3. **微子智能体合并准则**（文章 §03 第二条）：识别进程间搬运与上下文复制成本高于收益的嵌套微子智能体，合并回单主模型 + 工具调用。
4. **外层确定性阻断门取代循环计数**（文章 §03 第三条）：用 `early_termination` 型静态检查与单元测试（如 `ty check`、`pytest`）替代外层固定轮数中断。
   - *注*：IBM 基准中真正带来跳升的 `Tool Shortlister`（工具预筛选）属检索选工具机制，Atlas 的 `skills/` 采用按需读取（如 `skills/frontend-design/SKILL.md:14`），无百级工具全量注入提示词的消费面。

---

## ③ 可抄件清单（逐件给迁移形态）

| # | 可抄件 | 外部证据 | Atlas 对应与迁移形态 | 处置 |
|---|---|---|---|---|
| H1 | **「五类旧脚手架」审查清单维度**（循环上限 / 激进压缩 / 冗余子智能体 / 负向提示词〔四类出自 `wx_article.txt:18`〕+ 会话启动样板〔出自官方发布说明〕） | Claude Code v2.1.335 `/claude-api harness-audit` 发布说明；文章 §02–§03 | 可作为 `atlas-ablate` 下一代际（D206）人工审计时的**检查维度补注**（尤其「负向提示词 → `enforceable` 转检查器」与 `RFC-20261204-01` P1 口径同向）。无需代码改动，无需新建检查器。 | **已拍板挂 `duty-review/QUEUE.md` 观察**（零改动） |
| H2 | **只读 Diff 提案输出形态** | `/claude-api harness-audit` 只读不落盘设计 | Atlas 已有 `scripts/ablation.py` 事务工具（隔离快照 + 人工拍板）及 `atlas-ablate` §1「只出清单不自动删」硬边界，且 `RFC-20261204-01` P2/P3 已裁定文本消融暂不立项。 | **已有等价，不抄** |
| H3 | **确定性物理门禁取代外层循环上限** | 文章 §03 第三条 `harness_policy` 示例 | Atlas 自身就是外置确定性门禁体系（`atlas_check.py` / `validators/`），且 `_support/workflow_causes.py:18-19,35,86` 走外层 2 次验证暂停转人工，而非盲目 30 轮强截断。 | **已有等价，不抄** |
| H4 | **合并微型子智能体** | 文章 §03 第二条 | Atlas 仅保留 `agents/atlas-reviewer.md:1-39` 及若干 fresh-context 并行审查/只读辅助，不存在嵌套汇报型微子智能体链。 | **无消费面，不抄** |

---

## ④ 不抄件清单及理由

1. **内置 LLM 自动扫描生成提示词/代码删除 Diff（`/claude-api harness-audit` 自动化形态）**：
   - **首要不适用（宿主代码面差异）**：`/claude-api harness-audit` 面向直接封装 Claude API 的应用代码（如 `agent_supervisor.py`、`context_manager.py`）；Atlas 是宿主无关的项目治理底座，既无此类 API 调度代码面，也不绑定 Claude Code 专属命令。
   - **治理文本面双锁死**：即使考虑将其迁移到 Atlas 治理文本面，也直接撞上两条在案约束——① `skills/atlas-ablate/SKILL.md:143` 明确「永不做 LLM 分类」（`RFC-20261101-04`），`SKILL.md:73-84` 要求减法必须满足四护栏（保险型豁免 / 双证据 / 最小持续 2 代 / 复归触发器）；② `research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md:22-23,41` 刚于 2026-12-04 裁定文本面消融 P2/P3 **暂不立项**（重开条件需 `>=10` 个真实会话）。
2. **文章自报的 15 组基准数字与 `harness_policy:` YAML 示例**：前者无独立复核来源，后者为作者示意配置，不作为立论或接口依据。

---

## ⑤ RFC 起案建议

- **结论：不立 RFC（判不立项）**。
- **判据**：
  - **G0/G1 不足**：仓内无「旧模型脚手架诱发自审死锁 / 30 轮超时」的真实病案，也无微子智能体冗余或工具过载问题。
  - **既有机制已覆盖 + 在案裁决锁死**：`atlas-ablate`（D206）+ `text_surface_usage.py`（P0/P1）已覆盖减法与文本分类，且 P2/P3 刚裁定暂不立项（截止 2027-03-31）。
- **改动面预估**：零代码、零契约、零 skill 正文改动；待维护者拍板后，仅在 `duty-review/QUEUE.md` 观察室记一行外部情报锚（或在 `atlas-ablate` 后续代际 campaign 重开时引用 H1 五类维度）。
- **前置/重开条件**：若未来在真实采纳仓出现「Atlas 提示词或流程规则诱发模型自审死锁 / 上下文挤占导致任务超时」的实证（`n >= 3`），或 `RFC-20261204-01` P2 达到重开条件（`>= 10` 个真实会话），届时再按 DR2 将 H1 五类维度纳入审计清单。

---

## §评审记录

- **轮次**：2026-12-06 两路独立只读对抗评审（A 路 / B 路，互不可见；对照原文底稿与仓内全部 `file:line` 锚点实核）。
- **总评**：两路一致确认「判不立项」成立、事实核错与主要在案锚点精确吻合；A 路 0 Critical / 1 Major / 4 Minor，B 路 0 Critical / 2 Major / 4 Minor；**全部 3 Major + 8 Minor 已在终稿逐条采纳修订**：
  - `A-M1` / `B-m4`：将「已挂 `QUEUE.md`」修正为「拟于拍板后挂 `duty-review/QUEUE.md` 观察（待拍板）」。
  - `B-M1`：撤除单用 `shared/global-rules.md` 代表全仓的做法，改以 `RFC-20261204-01-p2-p3.md:9-12` 的 42 份 / 798,260 B 全量装配面实证及高密度硬约束文件说明「体量问题已在案暂缓」。
  - `B-M2`：补充仓内真实会话启动/每轮注入面（`extensions/pi.ts:8-9`、`shared/global-rules.md:135`、`patches/project-wiring/agent-pointer.md:1-23`）。
  - `A-m1` / `A-m2` / `A-m3` / `A-m4` / `B-m1` / `B-m2` / `B-m3`：修正字符数口径（2,576 vs 不含换行 2,503）、区分「四类原文 vs 第五类官方发布说明」、补齐 `scripts/ablation.py:6,10,14-18` 与 `_support/workflow_causes.py:18-19,35,86` 行号、细化并行审查与 `Tool Shortlister` 闭环、并将「非 API 应用宿主」前置为 §4 首要不抄理由。
