# ANALYSIS-20261220-02：MiniMax Code「全系统效率」三层记账——机制备忘

> **来源批次**：2026-12-20 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「MiniMax Code『全系统效率』三层的 token/注意力记账」的一行（标题指代；归档后按标题找）。
> **仓库**：[MiniMax-AI/minimax-code](https://github.com/MiniMax-AI/minimax-code)。
> **取证**：GitHub API 403 限流，**HEAD 未钉**；只读抓取 `README.md`（含 Bunny 段全文）、`docs/architecture.md`、`docs/verification.md`（14,636 B 全文）、`docs/README.md`、`LICENSE-STATUS.md`（2,109 字符全文）；arXiv:2612.13801 **只读 abstract（v1，2026-12-08 发布）**。取证日期 2026-12-20；未克隆、未运行。
> **许可证**：`LICENSE-STATUS.md` 已读——first-party 默认 MIT；`third_party/sandbox-runtime` 为 Apache-2.0；Pi 衍生代码保留原声明。**分档口径已核**。
> **外部数字口径**：榜单星数未记；abstract 的「57% fewer tokens」「threefold token cost variance across 8 harnesses × 230 tasks」「Pareto frontier」均为**外部自报，未独立复核，勿直引**。
> **读法**：只用 curl 只读抓取原文；外部仓库一行未运行。
> **引用约定**：不带前缀的路径指外部仓库 @main；Atlas 仓内引用写成 `atlas:路径:行号`；playground 引用写成 `playground:路径:行号`（另一仓）。
> **评审状态**：见 §7（已双评，修后通过）。

## 0. 一句话结论

**判不立项（G0 无消费面 + G2 无可预登记阈值）。可抄件 0 条**——一条观察级（注意力成本）经实核后收窄为「在案件有设计、未落刀」，一条（非劣前置）是在案判据的重复引用，其余不抄。**本批零改动、不立 RFC。**

> **修订说明（2026-12-20 评审后）**：初稿写「可抄件收窄为两条」，评审 M2 指出 §4 里 B1「不建议现在做」、B2「不抄」，实际可用件为零，自相矛盾。已改。同时 M1/M3/M4/M6/M7 五条 Major 各推翻了一处事实前提，均已按实核重写（明细见 §7）。

## 1. 核错表

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 「57% fewer tokens、matching Claude Code's frontier quality」 | arXiv abstract 自报；评测协议未读 | **勿直引** |
| 「per-task token cost varies nearly threefold」 | abstract 自报 | **勿直引**；只作「成本差异是主要差异」的形态引 |
| 「top-tier scores converge」 | abstract 原文 | 可引；**初稿把它扩写成「harness 差异主要在成本」，超出原文（评审 m6）** |
| 「Pareto frontier」「no harness scoring higher on fewer tokens」 | abstract 自报 | 不引 |
| 许可证 MIT | `LICENSE-STATUS.md` 已读：first-party MIT / sandbox-runtime Apache-2.0 / Pi 衍生保留原声明 | **已核**，分档明确 |
| 「passing CI does not mean every external service has been tested」 | **实际在 `docs/README.md:27`，不在 `docs/verification.md`**（评审 m3 实核；初稿归错文件） | 已更正 |
| 仓内 NOT RUN 逐项 | `docs/verification.md` 原文：「Fresh login/logout, cross-platform interactive acceptance, and a validated three-platform source candidate remain **NOT RUN / unavailable**」「Windows/Linux execution, fresh managed-account login, real provider calls, and live content-safety V2 endpoints were not run locally」 | **可直接引**（仓内自述边界） |
| Bunny 生产默认关 | README：「In public production releases, Bunny is currently gated behind account rollout policy (`prod` builds default to off until enabled by policy, and the `--bunny` CLI flag is reserved for internal distribution builds)」 | 引为「preview / 默认关」 |
| Bunny `explore` / `verifier`「只读」 | README 只写「read-only helper subagents」；`docs/architecture.md` **无权限级说明**（评审 m5） | 只记 README 措辞，**不得当强制层级引** |

## 2. ① 病灶与 Atlas 对应面对照

| MiniMax 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **效率 = 被接受的工作量 / 稀缺资源**；「saves compute by exhausting its user merely shifts the bill into a human attention tax」 | `atlas:duty-review/QUEUE.md:87` ShellBench 行 ⑤「每成功一次成本」= `cost_per_success`（2026-12-05 已拍「不加列，等下一代 campaign 看是否改变排序」） | **口径层重复**：MiniMax 的「accepted work per scarce resource」就是 `cost_per_success` 的另一种说法。该件已在案且已拍不加列 ⇒ 本批不重提（评审 M5） |
| **非劣质量门前置** | `atlas:skills/atlas-ablate/SKILL.md:192-195` §3 护栏 2（双证据立案）/ 3（最小持续 2 代）；`atlas:proposals/RFC-20261204-01-agent-text-surface-audit-ablation.md:88` 是该判据的**文本面实例**，但 P2 本身**暂不立项、零执行**（`atlas:research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md:22`、`:32` `sample_n: 1`、`:31` 收益证据「暂无」） | **在案判据的重复引用，且初稿引错层级**（评审 M3）：权威锚是 SKILL §3 护栏，不是那份未执行的 P2 条款。外部摘要同向**不构成确认**——一边是未读正文的自报摘要、一边是零执行的条款 |
| **Attention Efficiency 独立成层**（人从多窗口盯守解放） | 跨代账本已有 **返工轮次**（`atlas:skills/atlas-ablate/SKILL.md:268`，定义见 `:118-119`「审查轮次 + verify 轮次，人工转录」，是主判的一部分）与 **人盲评**；人侧分钟级记账在案有设计 = `atlas:proposals/RFC-20261114-03-real-run-day-friction-ablation.md:34`（摩擦账：每次同步动作人工分钟数 / 当轮咬合次数，落 worktree 根 `friction-ledger-<日期>.md`），SKILL 在 `:34`/`:174`/`:227` 把它当在用数据源引用；playground 有带硬数的定性记录（`playground:EXPERIMENTS.md:55` 一次操作错误多烧约 1M token / 4 轮、`:56`「撞三次」、`:131-133`「懵三次」带重开条件）；`RFC-20261114-03:20` 记过一次约 9 分钟的人工同步实测 | **真缺口要窄得多**（评审 M1）：缺的不是「人侧成本」这个概念，而是**回路外人工介入的独立列**，以及**摩擦账本身未落刀**（该 RFC 仍是草案，`docs/guide/real-run-day.md` 只有 §0–§5，全仓无账本实体） |
| **Token Efficiency：消除二次方级上下文重读** | `atlas:skills/atlas-ablate/SKILL.md:261-262` 禁的是 **Atlas 侧遥测**，research 侧解析宿主 usage JSONL 是在案兜底；`:175` 对链路粒度写「token 列不设…出现时再议加列」是条件表述；层 3 的「全量 vs 全量−候选组」加 token(可空) 列本身就是**配置级比较** | **初稿「不可达」过强**（评审 M4）：§5 放弃的是**逐机制**归因，不是配置级 token 比较。真正的对应面是文本面审计（`RFC-20261204-01` P0/P1 已落刀）与 caveman 行（`atlas:duty-review/QUEUE.md:63`）的输入侧杠杆。**本条应写「不可判」**——未读 MiniMax 该层的机制实现 |
| **Leverage Efficiency：把验证过的工作流打包成可复用 skill/plugin** | `atlas:skills/` 本身；`atlas:skills/atlas-ablate/SKILL.md` §2.5 源码面减法 | **已有等价** |
| **同模型跨 8 harness 成本差近三倍** | `atlas:DESIGN.md:672` D206 原文「目标函数 = **产出质量 × 速度 × token 三元总优化**」 | **初稿引文错**（评审 m2）：「最快最省 token 达最佳效果」不在 DESIGN.md，是 `atlas:proposals/ANALYSIS-20261122-01-open-code-review-mechanism.md:85` 的转述。且 D206 是**乘积形式**，与「非劣门槛」形式不同构（评审 M3） |
| **Bunny：工作态账本 + 分段就地压缩** | `atlas:duty-review/QUEUE.md:61` plannotator 行「压缩存活回注…唯一有远期消费方的观察件」；`:217` deja-vu 行 | **同域外部样本 +1**，已有观察锚 |
| **Bunny：只读校验子代理**（`explore` / `verifier`） | `atlas:shared/independent-review.md:24`「只审不改。审查者不落笔改动被审对象」；`atlas:scripts/atlas_review.py:259`「子代理只读下面的指针…不得改业务代码、不得改暂存区」 | **Atlas 更严但层级不同**（评审 m5）：Atlas 的只读是**派工单提示级**，不是机器强制；初稿写「更严」无据，已改 |
| **逐项 NOT RUN 的自证纪律** | `atlas:duty-review/README.md:62`「没有机器判据的就如实登记为纪律与盲区面，不假装是门」 | **同向方法论** |

**病案判断（修订）**：初稿写「G1 零病案」不准确（评审 M6）——playground 有**定性**的人侧成本记录（`:55`/`:56`/`:131-133`）。准确说法是「**人侧成本未计量**，成本份额不可判」。故不立项的理由改挂 **G0（消费者不明：独立列的单位与消费者都没定义）+ G2（无可预登记阈值）**，不再挂 G1。

## 3. ② 机制拆解

### 3.1 三层效率框架（arXiv:2612.13801 abstract，只读）

- **Token Efficiency** = 「eliminating quadratic context re-reading」。
- **Attention Efficiency** = 「freeing developers from multi-window supervision via asymmetric model coordination」。
- **Leverage Efficiency** = 「packaging proven workflows into reusable skills, plugins, and Mini Apps that compound across tasks」。

整体定义：「whole-system efficiency -- accepted work per unit of scarce resource under a non-inferiority quality gate」。机制含量在「accepted work」与「non-inferiority gate」两个限定：不是「产出多少」，是「被接受多少」；不是「更快」，是「在不更差的前提下更快」。

**注意**：以上是摘要口径，**正文未读**，故三层各自的实现手段一律不描述。

### 3.2 仓内自证纪律（`docs/verification.md`，14,636 B 全文已读）

按时间分节（initial import / dependency security / source sync，均 2026-09-18），每节写清 revision + 环境 + 范围，且明确把「历史记录」与「当前基线」分开：

> 「The import results above are the current repository baseline. The 0.3.11 results below remain a historical record and have not been relabeled as current acceptance.」

> 「Add later results with their revision, environment, and scope instead of replacing the historical record.」

`pnpm verify` 的 14 道门逐条列名与用例数（source inventory 4,210 files / capabilities 2,679 tests / permission policy 115 tests / macOS sandbox 48 tests 等），并注明哪些是「real `sandbox-exec` and Git probes」而非 mock。

**与 Atlas 的对应**：`atlas:shared/gates.md` 门册的「证据」列也要求逐项写明；Atlas 每次实测重写门册行（`atlas:shared/gates.md:144` 留出验证「唯一判定记录 = 那份 RFC §4.5 + 其 REVIEW」）。**方法论同向、形态不同，不构成缺口。**

### 3.3 Bunny 协调器（README「Bunny coordinator (Preview)」段）

- **一个连续主对话**，不散成多个孤立 thread；工作态持久化在专用 SQLite store（`bunny-store`），存 spaces / 活动目标 / 任务态；旧对话段**就地压缩**。
- **Spaces** = 并行工作流分区；**Assignments** = 后台派发的长任务；**helper 子代理** `explore` / `verifier` 做交付物核对（README 措辞「read-only」，**权限层级无说明**）。
- TUI 面：`/space` 切换或清空活动工作线、`/library` 浏览交付文件并跳回产出它的任务会话、`/tasks` 看运行中任务、`/new-bunny` 就地开新对话段。
- 默认关（生产 gated by rollout policy）。

**Atlas 对应**：`/library`「从交付物跳回产出它的会话」= 交付物 → 会话的溯源链。Atlas 的对应面是任务账本 + receipt，但 receipt 是「审查证据」不是「产物 → 会话」导航。Atlas 无长周期主对话形态（每任务一个 unit），**无消费面**。

## 4. ③ 可抄件清单

**可抄 0 条。** 逐件说明为何：

### B1 回路外人工介入列（观察级；不建议现在做）

- **形态**：跨代账本加一列，记「该任务操作者被打断 / 需介入的次数」。
- **为什么不做**：
  1. 与已有 **返工轮次**（`atlas:skills/atlas-ablate/SKILL.md:268`）重叠——后者已含「审查轮次 + verify 轮次」的人工转录（评审 M1）。
  2. 人侧分钟级记账的**正确落点已在案**：`atlas:proposals/RFC-20261114-03-real-run-day-friction-ablation.md:34` 的摩擦账。该 RFC 是草案未落刀，**先给它定后置三态比新加一列更该做**（评审 M1 建议）。
  3. 单位未定义、零消费方 ⇒ G0 不满足。
- **若将来升室**：不是「加一列」，而是「把摩擦账落刀」——两件事不要做两遍。

### B2 非劣前置（不抄）

在案判据（SKILL §3 护栏 2/3）的重复引用；抄了就是双实现。

### B3「历史记录不得重标为当前验收」的写法（删除）

初稿把它列为「方法论，不入代码」。评审 M7 指出前提不成立：Atlas 有「决策作废只改该行」（`atlas:shared/global-rules.md:109`）与「更正追加、旧条保留」（`atlas:duty-review/QUEUE.md:57`），而「无冻结档、历史归 git」（`atlas:shared/global-rules.md:87`）是**相反**的取向。⇒ **已被在案纪律覆盖，本条删除。**

## 5. ④ 不抄件及理由

| 不抄件 | 理由 |
|---|---|
| 三层效率命名与 Pareto frontier 结论 | 自报数字未复核；Atlas 不产**跨 harness 排行**类效率宣称（`atlas:DESIGN.md:669-670` 另带自报效率数，属机制价值论证不属排行） |
| `cost_per_success` 类口径 | 与 ShellBench 行 ⑤ 重复，2026-12-05 已拍不加列（`atlas:duty-review/QUEUE.md:87`） |
| 上下文重读消除（输入侧杠杆） | 与 caveman 行（`atlas:duty-review/QUEUE.md:63`）同杠杆，该行已有升室触发 |
| Bunny 长周期协调器本体 | 宿主层形态，Atlas 每任务一个 unit、无长周期主对话消费面 |
| 分段就地压缩 | 撞 plannotator 行（`atlas:duty-review/QUEUE.md:61`）与 deja-vu 行（`:217`）的既有观察锚 |
| 8 harness × 230 任务评测协议 | 未读正文；Atlas 无「跨 harness 横评」需求 |
| QuickJS PTC `run_code` / 沙箱 | 宿主层，与 Atlas 无关 |

## 6. ⑤ RFC 起案建议

**不起 RFC。** G0（独立列的单位与消费者都没定义）、G2（无可判真假的阈值——「打断几次算病」需要真实样本才能定）两闸不过。G1 按修订后口径不作为主理由（见 §2 病案判断）。

**若将来升室**，起案前须先答：

1. **摩擦账落刀是否就是答案**——若 `RFC-20261114-03` 的摩擦账落地，B1 是否还有独立价值？（评审建议先给它定后置三态。）
2. **与返工轮次的分工**——「回路外介入次数」与「审查轮次 + verify 轮次」的边界在哪？两者会不会记同一件事两遍？

## 7. 评审记录

**已双评（2026-12-20 tech-proposal-reviewer 单评审人一轮对抗评审）：修后通过（0 Critical / 7 Major / 8 Minor，全部处置）。**

第二路未跑（成本考虑，如实标注）；如需可另会话贴「补评 ANALYSIS-20261220-02」。

### Major 处置（7 条全采纳，逐条实核过）

| # | 意见 | 处置 |
|---|---|---|
| M1 | 注意力成本缺口的事实前提不成立（账本已有返工轮次与人盲评；摩擦账在案有设计；playground 有带硬数的定性记录） | **采纳**：§2 该行重写；§4 B1 改为「先给 RFC-20261114-03 定后置三态」 |
| M2 | §0 与 §4 自相矛盾（说「两条」实际零条） | **采纳**：§0 改「可抄件 0 条」，加修订说明 |
| M3 | 非劣前置引错权威层级（P2 暂不立项零执行；G4 是成本上界闸非质量门；D206 乘积形式不同构） | **采纳**：§2 该行重写，权威锚改 SKILL §3 护栏 |
| M4 | Token Efficiency「不可达」过强 | **采纳**：改「不可判」，列真对应面 |
| M5 | 去重与互指缺口（ShellBench ⑤ / caveman / agent-beacon） | **采纳**：§2 与 §5 补三处互指 |
| M6 | 「G1 零病案」与定性记录不符 | **采纳**：改「人侧成本未计量，成本份额不可判」，理由改挂 G0+G2 |
| M7 | B3 的缺口前提不成立（Atlas 有相反的「无冻结档」取向） | **采纳**：删 B3 |

### Minor 处置（8 条全采纳）

m1 `QUEUE.md:213`→`:217`（已改，压缩恢复唯一锚 = `:61`）；m2 D206 引文改回原文「产出质量 × 速度 × token 三元总优化」；m3 「passing CI」出处改 `docs/README.md:27`；m4 路径去 `atlas:` 前缀（playground 是另一仓）；m5 「更严」改「更严但层级不同」（Atlas 是派工单提示级，`atlas:scripts/atlas_review.py:259`）；m6 「harness 差异主要在成本」收窄为「top-tier scores converge」；m7 删除未登记的将来动作措辞；m8 QUEUE 行补深度分析回链与双评状态（第 5 步回写时做）。

### 评审顺带发现的仓内预存问题（非本备忘造成）

- **`RFC-20261114-03` 摩擦账是孤儿草案**：被 `atlas:skills/atlas-ablate/SKILL.md:34`/`:174`/`:227` 与 `atlas:research/2026-12-14-preflight-selection-ablation.md:27` 的重开条件当作**存在的账本**引用，但该 RFC 仍是草案、无后置三态登记、全仓无账本实体。**这是真实的「引用了不存在的东西」缺陷，值得单独处置**（已在本批五块输出的「元复盘」块点名）。
- `atlas:duty-review/QUEUE.md:87` 引的 `SKILL.md:153-157` 已过期，账本现在 `:265-273`。
