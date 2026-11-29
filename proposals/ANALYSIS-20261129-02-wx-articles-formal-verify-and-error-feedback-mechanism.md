# ANALYSIS-20261129-02 两篇公众号文章机制吸收评估（pstack 形式化验证 / Agent 错误回流管道）

- **日期**：2026-11-29；入口：用户级 skill `atlas-article-to-rfc` 全流程（用户给两篇文章链接，会话内已确认未评估过；五段格式纪律同源 = `duty-review/TRENDING-WEEKLY-PROMPT.md` 第 3 步——skill 是 2026-11-29 用户拍板固化的全局流程载体，无仓内落点文件）
- **文章**：
  - 篇一《从黎曼猜想到 pstack 的形式化验证，怎么证明 AI 代码每一步都对》（mp.weixin.qq.com/s/2VJve9ReHuEpbV8tnwIYiQ；转述 The Hype Kevin 频道 + Lauren Tan 的 pstack 插件）
  - 篇二《AI Native 平台工程：Agent 犯过的错，别让它白犯》（mp.weixin.qq.com/s/Y4twbEZsVMdM8YEpqe9UVw；赞恩系列，综述 Langfuse / Braintrust / LangChain / Temporal / Google / OpenAI / Arize 七家错误回流管道 + Uber/AWS/Hex/MLflow/美团旁证）
- **深读方式**：curl 浏览器 UA 全文抓取（原文与取证底稿留档 `archive/2026-11-29/article-eval-formal-verify-and-error-feedback/work/`）；pstack 实物经认证 GitHub API 核验（`cursor/plugins@main` 20,263★、`pushed_at` 2026-11-29、`pstack/skills/` 含 55 个技能目录；`create-formal-verification-skill/SKILL.md` 43 行全文已入库 work/）。
- **消费者声明**：两篇均为综述/转述型文章而非可判分产物；本备忘消费者 = 维护者拍板 + 未来升室时的弹药引用（不进入任何机器判分面）。
- **结论先行**：**两篇均判不立项（不立 RFC）**——无新增机器消费面：多数机制收获命中 Atlas 已有等价的机器承载面；另有三件（篇一 Findings stay findings 反走偏条款 / 篇一大白话违规路径图 / 篇二两级结构判分）分别为**立场弹药、弱对应、挂起观察**，均不构成立项理由；产出 = QUEUE 两处回写（cursor/plugins 行并注 + 新观察行）+ 本备忘弹药登记。

---

## 篇一：形式化验证 / pstack

### ① 病灶与 Atlas 对应面对照

| 文章病灶/主张 | Atlas 对应面（出处） | 判定 |
|---|---|---|
| 「测试只走一条路径，真实流量走所有方向」（结账重试双扣款案例） | Atlas E2E 判分锚 = 真跑产物（`shared/gates.md` 2.2「E2E 真跑」行）；对「路径组合爆炸」的 Atlas 答法不是穷举树，而是判据可执行性（零步基线「恒真即 FAIL」，`shared/gates.md:123`）+ 变异钉 | 同病灶异药方，无冲突 |
| 「一个你从未见过失败的检查，什么都证明不了」（SKILL.md L24 逐字核verified：`A check that you have never seen fail proves nothing`） | **负断言消融规则逐字同构**：`proposals/README.md:46`（RFC-20261122-07 §3.2.1，2026-11-22）「任何断言『X 被拒/缺席/不出声』的测试，必须先摘除守卫代码实跑确认变红后才可信」；同认识论先例 = D206 消融口径 + M 系变异钉 | **已有等价，外部先例 +1** |
| 「规则写错，检查照样一路绿灯」（spec 正确性只有人能判；pstack 公开 issue「购买永远无法付款」拼写错误案例） | D 类「先问人再问代码」既定判据；AC 定义行默认 FAIL（#50，`RFC-20261111-01`）；`bugs.md:63` 自感知族同根归纳「判据可被形态满足——门看着绿、东西用不了」 | **已有等价** |
| 「model 落后代码：改了代码 model 一个字不动，检查照样通过」 | 机制文档机器面（`RFC-20261122-04-mechanism-docs-machine-face.md` = WARN 提示与 paths 机器面；**rc1 判决门升格 = `RFC-20261123-01`**，登记 `shared/gates.md:204` C-15，`mechanism_undeclared` 判据落 `_support/workflow_causes.py:50`——触及机制文档未申报 ⇒ rc1 扣预算）；E2E 段同根归纳①「契约新增字段与生成器实现不同步」（`bugs.md:17`） | **已有等价** |
| 「/verify-skill 记录覆盖文件与上次检查 commit；代码变更后下个 agent 可见验证需复查」（SKILL.md L29 逐字核实） | 内容封口（`RFC-20261103-01`：评审后内容篡改检测 / scope-manifest 复算）+ 行级锚定测量面（`RFC-20261122-08`，落刀 `9a8c696`：锚须复算、LLM 引号永不采信） | **已有等价** |

### ② 机制拆解（含实物核验）

- **三件套**：规则（rule，一句话约定）+ model（代码旁的 TLA+ 短文件，列步骤）+ model checker（遍历状态树，每状态只查一次）。「证明」= 归纳法两件（起点成立 + 任意步保持成立），与数学归纳同构。
- **工具选择矩阵**：时序问题 → TLA+（默认）；全输入性质 → 跑真实代码的检查器（Rust Kani）；无现成检查器 → 生成输入测真实代码且**检查器明说自己这么做的**（诚实降级声明）。
- **pstack 四原则（SKILL.md 实物核验，已入 work/）**：L24 **Able to fail**（每个属性须在破坏变体上演示红一次）；L25 **Findings stay findings**（当前代码违约时带反例报告，禁止为通过而弱化属性或模型）；L29 **Kept in step**（记录覆盖文件与 commit）；L39 **「A verify skill that was never run is a draft」**（验收 = 按 next agent 视角真跑一次破坏性变更，必须抓到）。另 L15：挑「最强承诺」而非「最容易验证」的目标。
- **/statechart**：把状态画成图、大白话标出通往违规的最短路径（用户不读 TLA+）——机器判分产物的大白话翻译层。

### ③ 可抄件清单（逐件给迁移形态）

1. **「Able to fail / 从未见红不作数」**——已有等价（`proposals/README.md:46`），无新增机制；**弹药用途**：恒真断言族（R9 语义核 / 「判据可被形态满足」）升室或扩判据面时，引用 pstack 作为产品化先例（它把「先见红」做成技能的强制步骤而非评审纪律）。
2. **「Findings stay findings：不许弱化规则换绿灯」**——Atlas 同立场**散见但无机器承载面**（grep 全仓无「弱化/放宽」禁令条目）：最接近的可复核锚 = D156 留出验证「不得无留出而宣称闭族」（`proposals/README.md:65`）+ 变异证明行（`proposals/TEMPLATE.md:88` / `shared/gates.md` 2.5——报告无注入 diff 即证据止于自述）；pstack 的贡献是把这句话做成**生成技能时的硬约束句**。**升格触发**：Atlas 出现首例「弱化判据换绿灯」病案 ⇒ 按 DR2 起 RFC 在派工包/TEMPLATE.md 加反走偏条款（A 路评审裁定：bugs.md 现无此病案，按 D92③「立门需新证据」不预立）。弹药用途：起案模板/派工包的「反走偏条款」措辞参考。
3. **「Kept in step：commit + 覆盖文件锚」**——已有等价（RFC-20261103-01 / RFC-20261122-08）；无新增。
4. **「大白话违规路径图」**——与 FAIL 修复指引试点观察行（`RFC-20261030-01`，QUEUE 观察室）同域：都是「机器判分产物 → 人可读行动」。弱对应，不单独立案。

### ④ 不抄件清单及理由

- **TLA+/model checker 本体**：Java 环境依赖违「项目自足」；Atlas 判分哲学 = 真跑产物判分，形式化验证测的是设计不是代码（learn-tlaplus 口径，文章亦引）——判分形态不同构。
- **Bend 2 语言级法则**：只能写 Bend 应用查不了 TS；编译器未证明（作者自认「编译器 bug 很多」）；Atlas 无语言级消费面。
- **Microsoft PDD Kit（篇二快讯件，形式化验证的非 Java 路线）**：intent artifact → Verus 形式化规范（仅 Rust 生态）；Atlas 治理面语言无关、E2E 契约是人读产物 + 真跑判分，无「规范进语言」消费面——补此件只为完备性（篇一④「TLA+ Java 依赖」不抄理由不因 Verus 路线翻案）。
- **黎曼猜想 1700 万行 / 123 库不崩溃 / Boris 259 PRs / xAI 11000 PRs**：传闻级数字，未独立复核勿直引（黎曼猜想公开未解，此说出自 YouTube 频道转述，可信度存疑——按核错纪律如实标）。
- **pstack 装进 Atlas 依赖**：Cursor 插件市场形态，非机制。

### ⑤ RFC 起案建议

**不立项。** 理由：五条机制级收获全部命中已有等价机制（上表），无新消费面。QUEUE 处置 = `cursor/plugins` 行并注（pstack = 该仓新机制形态，防复读机规则允许追加）。

---

## 篇二：Agent 错误回流管道（错题本）

### ① 病灶与 Atlas 对应面对照

| 文章病灶/主张 | Atlas 对应面（出处） | 判定 |
|---|---|---|
| 「软失败：日志全绿但事没做对」（Google 3A 座位案例 / Uber 比萨案例） | `bugs.md:63` 自感知族同根归纳「判据可被形态满足——门看着绿、东西用不了」；比对锚 `shared/gates.md` 2.5「可执行性判据本体」（D102） | **同病名异域**：Atlas 的「门绿而不可用」是判据面，文章的「软失败」是运行态轨迹面；Atlas 无轨迹消费面 |
| 「agent 把现有实现的输出编进断言，拿实现当标准答案」→ SpecEngineeringBench：自出测试 91.47% 有效但 Fail-to-Pass 仅 26.36%、67.44% 不分辨（未独立复核） | R9 抗假绿判据（`rings/e2e/reference.md:365`：实测 2026-09-24，57 例中 25 条含恒真断言而官方门全绿）；零步基线「恒真即 FAIL 并指名」（`shared/gates.md:123`）；F44 真相源锚定化；D 类「先问人再问代码」（`shared/stack-profile.md:198`，D 类 §3.5） | **已有等价，外部定量实证 +1（数字未复核）** |
| 「错误三出口：修复 / 考题 / 机会；修完必配回归考题；暂不能修先固化 evaluator；像 bug 其实是需求的转机会条目带证据链」 | bugs.md 出库条件（确认修复后出库带归纳；逃逸缺陷关闭前须补齐 E2E 回归用例或变异钉，D131）；QUEUE 观察室 = 暂不能修的挂行；`requirements/` 需求落点（RFC-20261122-03）= 机会出口 | **形态已齐（三出口三分对应）** |
| 「簇是主张不是事实，验证后才算数」（Google：独立模型抽 3 份完整对话验证，24 候选簇拒 4；「insight 的价值在于它的引用而不是它自报的信心」，schema 无 confidence 字段，指向不存在行号直接拒收） | 巡检机制立法原意 = 切断「AI 提题→AI 评审→AI 拍板」无人在环闭环（原句 `CHANGELOG.md:1343`；四类病表述 `duty-review/README.md:3`）；RFC-20261122-08 锚定测量面（LLM 引号永不采信、锚须复算）——Google 的「行号拒收」是该原则的**产品 schema 层实现** | **已有等价，产品化先例 +1** |
| 「改判定器要在固定校准集上回归（美团白皮书）」 | 变异钉回归（M 系四段协议）+ golden harness；**仓内最贴身对照 = playground 召回 campaign 的预注册门 + 独立盲评 + escaped_defect 清欠链**（`RFC-20261127-03`，QUEUE 召回 P3 行） | **已有等价（含机器辅助实现）** |
| 「oncall 信任：线上阈值比 CI 门松，连续三窗口才 page（AWS）」 | 巡检哨线形态（案 12：`[Unreleased]` ≥2 批记数不立案，防复读机） | **同构已有** |

### ② 机制拆解

- **七家五拍管道**：发现（tracing 部署即开）→ 聚类（Langfuse 四维摘要跨簇归一 / Braintrust 按内容不按预定义指标）→ **验证**（Google：簇=主张，抽完整对话人/独立模型复核后才算数）→ 修复（Arize Signal 直接开 PR）→ 回流（**考题**：AWS「漏进生产的回归立即转 permanent case」/ Uber blocked PR 进 eval 集 / MLflow learning loop；**机会**：软失败簇转 mini-spec）。
- **两坑**：① 轨迹切块分析丢因果（Hex 实测「wasn't worth the squeeze」——错误长在完整轨迹里）；② 纯规则判软失败会误伤同义改写 → 两级结构（规则初筛 + 语义复核）。
- **作者本机 12 轨迹最小复现**与三次返工教训：谎报判定的反面是「没有成功证据」（timeout/5xx/429 都算）而非「空结果」；字面比对冤枉语义一致；探针断言要用管道内部状态。
- **配套纪律**：五分法采样防视野隧道；每周错误分析会先聚类再修；每条 evaluator/考题/runbook 有命名 owner。

### ③ 可抄件清单

1. **「失败当场三选一定去向（修 / evaluator 挡 / 转机会），进『以后再说』就是进坟墓」**——Atlas 三出口形态已齐（见上表），差异只在「当场」的纪律强度；无机器面增量，**弹药用途**：巡检报告/缺陷登记的写作纪律参考。
2. **「错误是有保质期的资产」**——bugs.md 出库条件已有等价；无新增。
3. **「两级结构：规则初筛 + 语义复核」**——Atlas 判分面现为确定性判据 + 人审分层；若未来出现运行态语义判分消费面再对照（挂新观察行）。
4. **「考题锚在生产失败与 spec 两处、与实现保持一臂距离」**——Atlas 判据锚定已立法（F44/D 类）；SpecEngineeringBench 67.44% 作为该方向的**外部定量佐证**引用（未独立复核标注随行）。

### ④ 不抄件清单及理由

- **轨迹平台/LLM 评委/自动开 PR**：Atlas 无运行态 agent 轨迹消费面（Atlas 治理的是工程流程与产物，agent 会话轨迹属宿主域）；「评分器住进考生够不到的世界」（作者上期立场）与 Atlas 判分面/证据面分离（`RFC-20261103-02`）同向，但形态不可达。
- **OpenAI 二层调查 agent「在隔离环境里写代码跑代码」**：属「托管云沙盒会话不采」族（QUEUE 归档区 2026-10-18 防复读机裁决行），再遇径行否决。
- **七家产品形态与全部数字**：转述文，未独立复核，一律不直引。

**快讯划界**（防未来会话另立行撞去重纪律）：篇二「本期快讯」六件经扫描均同域既有面或证据弱于正文，不另登记——PDD Kit 并入篇一④（Verus 非 Java 路线，仍无消费面）；Spec-Driven PBT 并入 SpecEngineeringBench 弹药（「spec 派生与实现派生 bug 集不重叠，169 个 bug 近 60% 单边方法独有、测试函数少写 2.4 倍咬合率 13%→34%」＝抗假绿同向佐证 ×2，数字未独立复核）；Productboard/Amplitude 发现工作流、A2UI 1.0、Kiro bots 无 Atlas 消费面；OpenAI Agent Builder/Evals 关停 = 生态事件非机制。

### ⑤ RFC 起案建议

**不立项。** 理由：六条机制级对照全部命中已有等价（上表），无新消费面。QUEUE 处置 = 新挂一行「Agent 轨迹错误回流管道（错题本）七家收敛」观察行，行文骨架（按 `duty-review/README.md:47/49` 形态契约）：**来源 URL** + **参考点**（五拍管道与三出口）+ **拟走车道 = 【慢车道：契约/门禁面】** + **升室判据** = 三枚弹药（SpecEngineeringBench 定量佐证 / Google insight=引用先例 / 两级结构判分模式）任一被 DR2 立项引用，或运行态语义判分/轨迹类消费面在 Atlas 出现 ⇒ 按 DR2 对照起决策行；**出室判据** = 连续两轮扫描无新机制形态 ⇒ 归档。

---

## §核错记录

- **已核准确**：pstack 机制转述与实物 SKILL.md 逐字相符（L15/L24/L25/L29/L39，全文入库 work/）；`cursor/plugins` 仓实况（底稿 `work/cursor-plugins-repo-meta.json`：20,264★、main、pushed_at 2026-11-29；`work/cursor-plugins-skills-dir.json`：skills 目录 59 项）——**API 响应底稿已补存**（2026-11-29 双评 A7 意见采纳，防「已核无底稿」）。
- **未独立复核、勿直引**：黎曼猜想 1700 万行证明 / 123 库不崩溃（传闻级，公开渠道未见，可信度存疑）；Boris Cherny 259 PRs/月；xAI 11000 PRs bot 自合并；Amazon DynamoDB 35 步缺陷（公开案例大概率真实，本轮未核原文）；seL4 ~20 人年（公开文献量级相符，未核原文）；**pstack 公开 issue「购买永远无法付款」拼写错误案例（未核原文）**；crashlens 案例；Bend 2 Rooms Within 案例；**篇二七家平台及作者 demo 的全部数字与案例**（Langfuse/Braintrust/LangChain/Temporal/Google/OpenAI/Arize/Uber/AWS/Hex/MLflow/美团；含 3A 座位/比萨/Hex「wasn't worth the squeeze」/AWS 三窗口等案例叙事与 12 轨迹最小复现自报结果）；Spec-Driven PBT 全部数字；**SpecEngineeringBench 91.47% / 26.36% / 67.44%**（因直接支持在案抗假绿方向而引用，引用时必须带「未独立复核」标注）。
- **协议/许可证**：`cursor/plugins` 协议本轮未核（弹药只引原则句不涉代码复制，风险低；升室引用前补核）；文中其余仓（bendlang/bend、crashlens 等）未核。
- **通道记录**：公众号 curl 浏览器 UA 直连成；jsdelivr 单文件抓取空（树清单正常）→ 换认证 GitHub API contents（raw Accept）成功——单源超时换通道纪律再次兑现。

## §拍板记录（双评，2026-11-29）

**双路对抗评审**（tech-proposal-reviewer，同一冻结输入互不可见）：A 路主攻「判不立项是否成立」、B 路主攻「出处与核错纪律合规」。**两路均「修后通过」，判不立项结论在对抗审查下成立**——A 路裁定：Findings stay findings 在 Atlas 确无机器承载面但 bugs.md 无此病案，按 D92③「立门需新证据」不预立；错题本真实承载 = D131（`duty-review/README.md:40-42`「将现场事故转化为永久评测集」）+ families.py 字段制式半机器面，比文章建议更严、无真实缺口；未找到足以翻案的可抄面。B 路核对：三十余处锚点抽验全部为真，仅两处失手（见下）。

**意见处置（四分法：双路合计 18 条，其中 3 组重合同指——锚错/恒真锚/观察行骨架；全部采纳，零否决零存疑）**：
- **必修 4 Major 全采纳**：① 结论口径「全部命中等价」改为「无新增机器消费面；三件分别为立场弹药/弱对应/挂起观察」（防未来会话跳过复查）；② 删除「B-0 强口径」死链，换可复核锚（`proposals/README.md:65` + `proposals/TEMPLATE.md:88` + gates 2.5 变异证明行）；③ cursor/plugins 行并注同步改写其出室判据为「四模式 + pstack 并注件」防提前归档陷阱，并注依据锚改 `duty-review/README.md:49`；④ 新观察行补齐升室/出室判据与拟走车道（README.md:47/49 形态契约）。
- **采纳 13 Minor**：立法原意锚改 `CHANGELOG.md:1343`+`duty-review/README.md:3`（A/B 两路同指一处锚错——双评实效实证）；R9 实测补 `rings/e2e/reference.md:365` 锚并沿「官方门全绿」原词；API 响应底稿补存 work/（A7）；篇二快讯六件划界（A8）；美团行补召回 campaign 预注册门锚（A9）；pstack 公开 issue 案例进未复核清单（B2）；机制机器面补 RFC-20261123-01 判决门升格归属（B4）；未复核清单扩为「七家平台及作者 demo 全部数字与案例」封口（B6）；篇二④补「托管云沙盒会话不采」裁决交叉引用（B7）；头部流程名落点注记（B8）；QUEUE 行出室期限（B9）。
- **反向边界**（B 路 C 项裁定，防形态固化）：「判不立项 + 写满备忘」本例不越界（五段实锚 + SKILL.md 逐字核验是 QUEUE 一句话装不下的实质工作量）；但今后判不立项且病灶对照表填不满的文章，回退 QUEUE 一句话路径（同日 ffmpeg-skill 先例），勿使本形态成为默认。

**结论**：判不立项维持。两篇产出 = QUEUE 两处回写 + 本备忘弹药登记；不立 RFC，无落刀批。
