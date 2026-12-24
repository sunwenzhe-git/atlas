# ANALYSIS-20261224-03：历史周评审「等真实病案」拦截候选复核（新标准重评版）

> **来源**：维护者 2026-12-24 改判（原话：「不需要等真实病案出现才立项，合理就行，agent 分析过后比我们现在实现方式好或者合理，不用管改动大小，只要最后用户的体验好我们就可以做」「更省 token 也算，流程更顺更快也算」「之前那些原则什么的都要变一变」）。
> **新标准落地面**（本批已改）：`atlas:skills/atlas-ablate/SKILL.md` §3.5（G1「真实任务 n≥3，或成本份额 >5%」门槛撤销、G4 `budget_cap` 上限撤销、G0 改「受益面」、判准 = 用户体验净改善）；`atlas:scripts/decision_record_check.py`（只判材料齐套，不设阈值，可选数值字段可省）；`atlas:research/decisions/TEMPLATE.md`；`atlas:proposals/README.md:93`；`atlas:proposals/RFC-20261204-04-decision-intake-protocol.md` 头注；`atlas:tests/test_skill_atlas_ablate.py` + `atlas:tests/test_decision_record_check.py` 契约测试同步。
> **复核范围**：2026-11-22 ～ 2026-12-24 全部周评审 ANALYSIS（17 份）。筛出原判「判不立项 / 暂不立项 / 观察」且拦截主因含「等真实病案 / G1 双证据 / 无消费缺口」的 15 份（含今日两份）。逐条按新标准「**合理 + 用户体验净改善（更省 token / 流程更顺更快 / 更少摩擦返工 / 更准更可靠 / 更省心）**」重评。
> **不改什么**：原 ANALYSIS 备忘原文一律不改写（历史留痕）；本文件是**重评覆盖层**；原始拦截理由以各原备忘与 QUEUE 行原文为准。

## 0. 一句话结论

新标准下：**从 15 份被「等病案」拦截的周评审里捞出 8 件「现在值得做」的候选**（按价值排序见 §2），其余 7 份仍维持不做/观察（理由是**无消费面 / 已有更硬等价 / 宿主形态不可达**——与「缺病案」不同类，不因改判翻案）。原 15 份里没有一件是因为「改动太大」被挡的；解挡只动「病案门槛」一件。〔二轮再扫（§8）：对 §1 第 9–17 行「仍观察 / 仍不做」件按同一把尺重看——翻案 2 项（parallel worktree 试点 / jcode ③④ 小注），其余维持。〕

## 1. 重评总表

| # | 候选（ANALYSIS） | 原判 / 原拦截主因 | 新标准下重评 | 新结论 |
|---|---|---|---|---|
| 1 | hermes-self-evolution（12-20-01） | 判不立项（G1 不满足）；D1 唯一推荐件观察级 | D1（每任务一次独立顺序抽取）零代码、提实验可信度 → 省返工 | **现在做**（runbook 文字） |
| 2 | hermes 同份 D2（内容保留率） | 观察（三前置未解 + G1 无病案） | 防减法删掉硬获细节，现有只有绝对字符上限 → 更可靠 | **可做**（先解三前置） |
| 3 | gstack（12-12-01）A 三道测量纪律 | 观察（G1 无病案） | 预注册 / 诱饵自检 / 判官线：层 3 判定可信度 | **现在做**（runbook 文字） |
| 4 | gstack 同份 C 被动 token 常驻表 | 观察（P2 暂不立项） | 被动上下文 = 真 token 成本；派生表看得见 → 更省 token | **可做**（派生列） |
| 5 | gstack 同份 B skill 契约产物级核对 | 观察（n=1 操作者教训） | 产物级核对比措辞钉硬 → 更可靠 | 可做候选（稍大） |
| 6 | openworker（12-05-05）B3 上下文超限不可检 | 观察（超限不可检盲区） | PRD 注入无上限 + 计量不设门 → 明暗 token 风险 | **可做**（注入上限/计量） |
| 7 | beads（12-12-04）A 编号唯一性 | 观察（等第二次撞号；M307 一次真撞） | 登记时查已占用集合，防撞号 → 更顺 | **可做**（小校验） |
| 8 | icm-architect（12-12-02）B 引文核对四条 + F 锚自查 | 可抄（待授权）/ 观察信号 | 周扫纪律零代码 → 更可靠 | **可做**（零代码） |
| 9 | parallel-isolation（12-12-03）A 默认值取舍 | 并注不升 | 并行消费面未到（worktree 并行 ≥2 卡未发生） | 仍观察（无消费面） |
| 10 | agent-beacon（12-05-04）A1/A2 措辞 + 采集本体 | 判不立项（G1 零病案；采集=新维护面） | 采集本体撞减法；A1/A2 措辞级无承载 | 仍不做（无消费面） |
| 11 | plannotator（11-22-02）语义四件 | 不立 RFC（评审否决：单会话无消费方） | 形态不可达 / Stopped 面 = 预算门同物 | 仍不做（无消费面） |
| 12 | agnes-harness（12-16-01）A 承诺未执行检测 | 观察（宿主层） | 属宿主责任还是判分面未定 | 仍观察 |
| 13 | google/ax + substrate（12-16-02） | 暂不立项（G0 + G1） | 执行器迁出未启动，选型参照 | 仍观察 |
| 14 | deja-vu（12-16-03）/ hindsight（12-16-04） | 判不立项（G1） | 挂现有观察行（时效锚/错题本/压缩存活），记忆基础设施级 | 仍观察 |
| 15 | minimax-code（12-20-02）/ superplane（12-20-03） | 判不立项（G0+G2 / G1+G0）；可抄 0 条 | 已实核：重叠/撤回/已在案 | 仍不做（无可抄件） |
| 16 | jcode（12-24-01） | 判不立项（G1 无病案） | ①冲突通知（宿主层）②spawn ③bench 弹药 ④token 口径 ⑤self-dev | 仍观察（弹药） |
| 17 | zerolang（12-24-02） | 判不立项（G1 + 无消费面） | ①-⑥ 对照/确认；⑦ 例外审计可做候选 | 仍观察 |

> 说明：表内「现在做 / 可做」是**新标准下的建议**，不是已改代码；具体落点与改动面见 §2。

## 2. 「现在值得做」候选（按价值排序，含落点与改动面）

### 2.1 实验测量纪律二件（零代码，优先）

- **hermes D1 每任务一次独立顺序抽取**：`atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md` §2b/§4 把「顺序随机」一句扩为执行细则（每任务抽一次先手、任务内所有轮次沿用、揭盲前登记）。已有违规登记在案（`2026-12-08-layer3-ab-report.md:33` 偏差 1）。**省返工、提可信**。
- **gstack A 三道测量纪律**：同 runbook 层 3 段补三条文字（预注册先锁后跑 / 规则判分先过诱饵自检 / 判官不一致就不计分）。**提判定可信**。

### 2.2 省 token / 防上下文失控二件

- **gstack C 被动 token 常驻表**：`atlas:scripts/text_surface_usage.py --inventory` 旁派生被动 frontmatter token 表（与 `SKILL_BUDGET_CHARS=20000` 互补）。**看得见才能省**。
- **openworker B3 PRD 注入上限 / 计量**：`_support/workflow_dispatch.py:83-87`（PRD 注入无上限）+ `_support/recall.py:491-495`（计量不设门）——补总量门或计量输出。**防暗 token 与沉默截断**。

### 2.3 账本/契约小件三件

- **beads A 编号唯一性**：M/编号登记时查已占用集合（M307 撞号曾真实发生；QUEUE「变异钉编号唯一性缺口」行）。**防撞号返工**。
- **gstack B skill 契约产物级核对**：skill 声明的必需产物未产出 → 收口前拦一次（现为措辞钉）。**防「说了没做」**。
- **hermes D2 内容保留率 + 增长上限**：`text_surface_usage.py` 派生列（先解三前置：D185 ③ 否决兼容 / P2 reopen_condition 共用还是新开 / 保险型豁免范围）。**防减法删掉硬获细节**。

### 2.4 周扫纪律二件（零代码）

- **icm B 引文核对四条**（引文带 file:line / 省略号不吞否定 / 长引文无出处降转述 / 脚本只证逐字不证公允）→ 周扫 prompt。
- **icm F 锚自查**：周扫备忘提交双评前对 Atlas 侧 `path:line` 锚自查一次（`tests/test_map_anchors.py:124` 有 check_anchor 逻辑，值域只到 docs/map）。

## 3. 仍不做 / 仍观察（不是「缺病案」挡的，不改判）

- **无消费面**：plannotator（单会话）、agent-beacon 采集本体（撞减法）、parallel-isolation（worktree 并行未到）、agnes A（宿主责任未定）、google/ax（执行器迁出未启动）、deja-vu / hindsight（挂现有观察行）。
- **已有更硬等价**：openworker B1/B2/B4/B5、gortex（图谱已退役）、minimax / superplane（已实核 0 条）、zerolang ①-⑥。
- **jcode**：①冲突通知需宿主 daemon（Atlas 非 daemon）、②agent 自主 spawn（无消费面）、③bench 方法学（EXPERIMENTS 弹药）、⑤self-dev（撞隔离墙立场）。

## 4. 与改判的关系（原则怎么变的）

- **旧**：立项要求「G1 双证据——真实任务 n≥3 或成本份额 >5%」，且「无消费者直接不立项」「G4 成本上界」；周评审里长句「判不立项（G1 无病案）」即此产物。
- **新（2026-12-24 起）**：**合理即可立案**——agent 分析论证「比现实现方式更好或更合理」+ 用户体验有净改善（更省 token / 流程更顺更快 / 更少摩擦返工 / 更准更可靠 / 更省心）即可；**不等真实病案、不设改动大小门槛**。保留 G0 受益面（说清谁的体验变好）、G2 证伪预登记、G3 两护栏。
- 已同步文件：SKILL §3.5、`decision_record_check.py`（不再要求 sample_n≥3 / cost>5 / min_generations≥2）、TEMPLATE、proposals/README、RFC-20261204-04 注记、两处测试 + 四轨平台夹具。

## 5. 附：未深读的周扫行

2026-11-19 批（NVIDIA SkillEvaluator/SkillSpector、cursor/plugins、CLI-Anything、ECC、rust-anything）、11-27 批（LoopForge 等）、11-29 批（ffmpeg-skill）只落 QUEUE 行、未起 ANALYSIS——本轮未逐条深读，不纳入重评；其升室判据仍按各行原文。

## 6. 评审状态

（本文件为改判后的重评覆盖层，含原则修改落地记录；未另派子代理评审——原则修改由维护者直接拍板。）

## 7. 落实进展（2026-12-24 续）

**8 件候选全部有结局：6 落 + 1 已在案 + 1 维护者拍「先不做」。**

- **已落**：
  - gstack A（`research/2026-11-21-ablation-outcome-campaign-runbook.md` §4 新增第 12 条「判分器自检三纪律」）
  - icm B/F（`duty-review/TRENDING-WEEKLY-PROMPT.md` 硬规则补「引文纪律」「锚自查」两条）
  - gstack C（`scripts/text_surface_usage.py --inventory` 增「被动 token 估」列：仅 skill 行按 frontmatter 3 字符≈1 token 粗估，其余行为空）
  - beads A（编号查重：`scripts/ledger_snapshot.py` 新增 `declared_pin_sites`；`tests/test_canonical_consistency.py::check_pin_registration` 增「同号多声明除基线即红」——`LEGACY_DUP_PINS` 棘轮基线收纳 11 个历史存量〔只许少不许多〕；m193 用例扩同号双声明必须红）
  - gstack B（WARN 试点：`scripts/skill_contract_check.py` 只读核对 skill 声明产物在不在、只提醒不阻断、exit 0 恒定；试点 2 个 skill = atlas-structure〔`.atlas/spec/structure/_meta.json` / `tour.md`〕、atlas-facts〔`product/facts/facts.md`〕；测试 2 条）
  - hermes D2（`scripts/text_surface_usage.py --inventory --retention-baseline <dir>` 增「基线片段保留率」派生列：围栏代码块行 + 行内反引号片段、空白归一；只读、不设门）
- **已在案**：hermes D1——`RFC-20261220-01`（2026-12-20）落 runbook §3 第 8 条「臂序随机化」（抽签粒度 = 任务、揭盲前登记），与 D1 同形，无需再动。
- **先不做（维护者 2026-12-24 拍）**：openworker B3（PRD 注入上限 / 计量）。

## 8. 二轮再扫：§1 第 9–17 行「仍观察 / 仍不做」件按新标准重看（2026-12-24）

新标准不只解「等病案」一种挡法——本轮把当时以「无消费面 / 已有等价 / 宿主不可达 / 0 条可抄」留下的 9 行也按同一把尺（**比现实现方式更好或更合理 + 用户体验净改善**）重看：**翻案 2 项（1 试点 + 1 小注），其余维持**。依然不因「改动大」挡。

| §1# | 件 | 原留的理由 | 二轮再扫（新标准） | 结论 |
|---|---|---|---|---|
| 9 | **parallel worktree 隔离**（12-12-03） | 「并行消费面未到」 | 多会话并行已是真需求（issue #110/111 一致；#112/#117/#118 已补掉一圈坑）：worktree 天然把暂存区 / HEAD / 门册整份隔开，**一张卡一个 worktree 就能让多张卡真同时跑**（更快 / 少互相踩）。缺的不是需求，是**从没真跑过** | **翻案 · 可做（先试点）**：双卡 × 双 worktree 真跑，记录账本（`.atlas/tasks` / 归档）· 门册计数 · `docs/map` 锚 · merge 回主树冲突；顺→写一页用法，不顺→按摩擦改 |
| 10 | agent-beacon（采集本体 + A1/A2） | 采集=新维护面撞减法；措辞级 | 常驻采集器是持续成本、无当前消费面；A1/A2 是措辞纪律 | 仍不做 |
| 11 | plannotator（异步回收四件） | 宿主控制面不可达 | 不可达不因改判变可达；Stopped 词表 = 预算门同物 | 仍不做 |
| 12 | agnes（承诺未执行检测等） | 宿主责任未定 | Atlas 不控制回复文本；且「说了没做」的确定性一半已被 gstack B（skill 产物核对 WARN 试点）覆盖 | 仍不做 |
| 13 | google/ax + substrate | 执行器迁出未启动 | 整栈声明式编排 / 零信任沙箱是选型题非顺手改善；执行器迁出立项时作参照 | 仍观察 |
| 14 | deja-vu / hindsight（记忆面） | 挂现有观察行 | 逐件过：常驻答案页 ↔ `docs/map` 已有；证据化归纳 ↔ 现有归纳 / 账本；判断模型分诊撞「脚本 0 LLM」；Observation Tree 零 LLM 分组无迫切消费面；检索阶梯 / 会话索引是宿主或服务形态（Atlas 没有） | 仍观察（无落地净改善） |
| 15 | minimax / superplane | 可抄 0 条 | 仍 0 条（重叠 / 已实核撤回）；唯一关联 = minimax 分析点名「摩擦账 `RFC-20261114-03` 草案未落刀」→ 属孤儿草案三态清理，另案 | 仍不做 |
| 16 | jcode（①冲突通知 ②spawn ③bench 方法学 ④token 口径 ⑤self-dev） | ①宿主 daemon ②无消费面 ③弹药 ⑤冒犯隔离墙 | **③④ 小注可做**：EXPERIMENTS 补「方法学三件套（方法文档 / 原始数据 / 口径声明）+ 宿主回执口径注记（回执可能只含最终响应、非全量）」——更准更透明、省误读；①②⑤ 仍不做 | ③④ 可做（小）/ ①②⑤ 仍不做 |
| 17 | zerolang（①-⑥ 对照；⑦ 例外审计） | ①-⑥ 已等价 / 对照；⑦ 可做候选 | ⑦「例外显式登记 + 字节钉 + 定期审计」在 Atlas 找不到具体例外面可挂（豁免已有保险型台账） | 仍观察 |

本轮翻案的两项：**jcode ③④ 小注已落**（`/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md` 头部口径块补「口径注记（2026-12-24，jcode 抄件 ③④）」+ 方法学三件套一句）；**parallel worktree 试点已真跑（2026-12-24）** → `research/2026-12-24-parallel-worktree-pilot.md`——靶场 `atlas-playground` 双 worktree（pw-a/pw-b）各自 requirement→plan→dispatch→verify→finish 成功；**隔离成立、判定顺**；摩擦 5 条（F1 新 worktree 未装配须 `install.sh --update`；F2 baseline≡HEAD 须 `refresh_structure --advance-baseline`；F3 merge 2 处窄冲突 `_meta.json` branch / `requirements/_index.md`；F4 finish 放行后 `atlas_check --fast` 仍报卡形态 3 类；F5 verify 复跑开 round2）；一页用法见该文件 §4。
