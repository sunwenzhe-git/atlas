# ANALYSIS-20261129-03 AGE 吸引子引导工程机制吸收评估（entropy-cloud/attractor-guided-engineering-template）

- **日期**：2026-11-29；入口：`atlas-article-to-rfc` 全流程（用户给仓 + org 两个链接，附带假设「吸引子 vs user harness，吸引子更有前景」需对照裁决）
- **来源**：[entropy-cloud/attractor-guided-engineering-template](https://github.com/entropy-cloud/attractor-guided-engineering-template)（AI 辅助开发应用层模板，README 声明 MIT；★数未核到〔通道全超时〕，未独立复核勿直引）+ [entropy-cloud](https://github.com/entropy-cloud)（Nop 平台方 org；canonical-entropy，可逆计算/差量理论提出者——此归属为用户口径 + gitee 链接佐证，本次抓取面未核到理论正文）
- **取证底稿**：`archive/2026-11-29/attractor-age-eval/work/`（README 全文 + 两篇方法论文章全文 + AGENTS.md + project-context.md，raw 经 7897 代理抓取）
- **已读**：模板 README 全文、`docs/articles/attractor-before-harness-*.md` 全文、`docs/articles/from-spec-driven-*.md` 全文、根 AGENTS.md、`docs/context/project-context.md`（后两件仅落底稿未逐行精读）。**未读**：mission-driver 源码与 Flow DSL 明细、nop-chaos-flux / nop-entropy 本体、docs/ 其余文件——涉及处均按文档口径标注。
- **核错**：① 「单人两月全程 AI 开发 nop-chaos-flux、质量随规模反而变好」= 作者自报，未独立复核；② 闭包审计会话 ID / Plan 编号等示例为作者自引；③ license 为 README 文字声明，LICENSE 文件未核；④ org 仓库清单（星数/语言分布）四次通道尝试全败（WebFetch×2 超时、web_reader 500、api.github.com 匿名 403 + PAT Not Found），未核到。

## 1. 病灶与 Atlas 对应面对照

| AGE 主张的病灶 | Atlas 对应面 | 同构度 |
|---|---|---|
| 「harness 式讨论隐含『正确方向已知』前提；先问怎么约束 AI，没人问仓库该收敛向哪里」（attractor-before-harness §1） | Atlas 判分面全部以应然账本为参照：契约/门册/机器对账先于门禁；「判分半边无产品」定位（2026-11-23 叙事定稿）说的正是「帮别人把应然结构建出来并判收敛」 | 高——AGE 的「吸引子」≈ Atlas 的「应然资产账本」 |
| AI 是结构性不同的扰动源：高频/大幅/无跨会话方向感/局部高合理（§2） | Atlas 判据族病「判据可被形态满足」（bugs.md 主族）即「局部高合理」的 Atlas 版 | 高 |
| 自验证陷阱：同一上下文既生成又判完成，所有验证证据同向偏置（§5） | fresh-context 独立评审 / 双评派工（RFC-20261114-07）+ instance⑤ 独立审查——Atlas 已立法 | 高（Atlas 已解决面） |
| Plan 76 案例：状态面逐 commit 全绿、轨迹面测试套已与旧实现时序耦合漂死（§2） | 「判据可被形态满足」族的轨迹版；Atlas finish 新鲜度门（baseline≡HEAD，RFC-20261122-05）治的是同族「拿着旧参照判新状态」 | 中高 |
| SDD 任务向漂移：specs 更新/tasks 勾完/archive 跑完产生完成感，是否更接近长期结构 change 本身证不了（SDD→AGE 文） | Atlas「并存=过渡桥」论据（2026-11-23 定稿三断言）的外部同向表述；且 Atlas 已有对账门治「完成感」 | 高——给 Atlas 既有论据补外部引用 |

**结论方向**：AGE 的病灶清单与 Atlas 已立法面重合度极高；其增量不在发现新病，在**给出一个更高级的概念框架**（状态空间→吸引子→轨迹→控制）把 Atlas 已有的散件（账本/门/新鲜度/改判）统一命名。

## 2. 机制拆解（AGE 模板实际机制，文件与行为证据）

AGE = **Attractor-Guided Engineering**。核心层级：state space → attractor → trajectory → control（逻辑依赖序，非修辞序）。吸引子三层严格化：结构层（少数高层不变式）→ 载体层（owner docs 版本化）→ 实现层（代码瞬时投影）。「吸引子不是文档，文档是吸引子的载体」。权威按问法分：问当前行为→code 权威；问收敛方向→docs 权威；问为何放弃→logs/bugs/analysis 权威。

落地机制面（模板 README + 两篇文章证据）：

1. **owner docs 五目录**（`docs/context|backlog|requirements|design|architecture/`）+ `docs/index.md` 路由与目录所有权基线；plans/tests/audits/logs/bugs 明确「不是吸引子，是线束」。
2. **强制入口上下文**：审查发现「agent 不会可靠读 reference，除非在入口路径」→ 上下文从 `docs/references/` 迁入 `docs/context/`（README「How This Template Was Made」第 5 条）。
3. **plan 闭包契约**：current baseline / goals / non-goals / execution items（Fix|Decision|Proof 三型标签）/ closure gates / **独立 draft review（实现前）+ closure audit（完成前，独立会话回活仓重判）** 强制路径；`- [x]` 只算实现者主张不算证明。
4. **skill 选择显式记录**：每 plan 条目记 `Skill: <name>` 或 `Skill: none`；选择歧义时由独立子代理先选再实现（「skill 是方法选择器，须经路由，否则大 skill 库=结构化 vibe coding」）。
5. **backlog AI 自治档位**：候选工作条目带 AI 自治标签（AI-ready next actions），决定 AI 可否直接动手。
6. **onboarding mission**：装模板后跑一次 30-60 分钟的 AI 任务，读采纳仓自动填 `docs/context/*`、`docs/architecture/*`（装配≠填空，填空被自动化）。
7. **mission-driver 执行器**（仓内 dogfood 自研）：Flow DSL JSON 状态机（script/tool/agent/group/subflow 五步型）驱动 health-check→review→execute→draft→deep-audit，每步 spawn `opencode run`；反思记忆 `--analyze-run` 出复盘、持久教训经 `_index.md` 回注未来 run；roadmap 驱动每周期草拟 1-3 个 plan；Vue3+SSE 监控盘。
8. **known-good-baselines.md**：人读的「最近有效验证基线」文件。
9. **机制化升级梯**：反复出现的错误模式不停在散文，逐级promote 为 audit prompts→checklists→heuristic scripts→lint→CI guards→codemods。
10. **file-in/file-out**：输入先落文件再 @，输出按职责分类落 docs/（聊天窗是临时上下文，文件是仓库记忆）。
11. **install-age.sh**：manifest 清单拷贝 + sed 替换项目名 + 建引擎 shim（引擎单源不拷贝，`MISSION_DRIVER_HOME` 引用）。
12. **stable vs dated 文件分治**：稳定 owner docs 用稳定文件名，时敏过程记录带日期/按年组织。

## 3. 可抄件清单（逐件给迁移形态与判级）

| # | 可抄件 | Atlas 迁移形态 | 判级 |
|---|---|---|---|
| A | **「吸引子 vs 线束」概念框架**（第一问=仓库该收敛向哪里；线束是测量工具不是正确性定义者） | **叙事/定位层吸收**：Atlas 自我表述升格为「给仓库一个**机器可判的吸引子**（应然账本/契约）+ 把仓库拉回吸引子的判分线束（门禁/变异/golden），一体两面」。强化 11-23 叙事（痛点→思路→场景）与 RFC-20261128-01 需求变更包（事实快照/权威改判 = 吸引子精化事件）。落点候选：README 定位段 + comparison.md（已挂「四处过时待修订」账，吸收并进那次修订）+ 分享叙事讲后迭代。**不动 15 页定稿** | **推荐吸收**（快车道 docs 面，随 comparison 修订批走，不单开批） |
| B | backlog/需求条目 **AI 自治档位标签** | requirements/ 条目模板加可选声明行（如 `自治: 执行/提案/人审`，fail-soft 纯提示面零机器门），把 RFC-07「三类才问人」从纪律面落到条目面。⚠ **撞锚**：requirements 模板刚被 RFC-20261128-01 第一批（需求变更包契约）动过——同锚别动两次，须等变更包批收口再议 | 候选（挂观察行升室） |
| C | plan 任务卡 **显式 skill 选择记录**（`Skill: <name>\|none`） | workflow plan 生成的任务卡加可选行，消费方=执行 agent 起手省一次路由猜测。注意与「方法默认生效零口令」裁决（2026-11-14）文案区隔：这是「声明用什么方法」非「口令触发」 | 候选（弱，挂观察行同上） |
| D | mission-driver **反思记忆**（run 后自动复盘→持久教训→回注未来 run） | Atlas 已有 bugs.md 台账 + 每日巡检 + 机制化升档梯（promotions/），但均人/定时触发；「每 run 自动收教训」是执行层增量，与 bmad-loop 评审（2026-11-22）的回收面同域 | 观察件（执行层下一批再议） |
| E | **known-good-baselines.md** 人读基线 | Atlas baseline≡HEAD + golden + closeout 已覆盖机器面；人读面可由 closeout 派生 | 弱候选（不急） |
| F | AGE 对 OpenSpec 的批评（任务向漂移、完成感≠收敛、知识强转 spec 形态丢失上下文） | 给 Atlas「并存=过渡桥、全用 Atlas=从零默认」论据补外部同向表述；comparison.md 修订时可引其「不同知识职责不同住址」段落 | 引用面（随 comparison 批） |

**独立佐证清单**（Atlas 已做对的外部确认，不新做、留作叙事弹药）：强制入口上下文 ↔ AGENTS.md 指针块置顶注入（#77）；权威按问法分 ↔ 权威源五层排序（RFC-20261122-03）；独立 closure audit ↔ 双评/fresh-context；机制化升级梯 ↔ 机制文档机器面 + promotions 升档；file-in/file-out ↔ archive/ 留档纪律；install manifest+sed+shim ↔ install.py（Atlas 更重）；stable/dated 分治 ↔ 账本日期分层。

## 4. 不抄件清单及理由

1. **AGE 文件树整体**——Atlas 已有等价物（requirements/、spec 账本、AGENTS.md、docs/map）；引入=双账本漂移，正是 Atlas 自己治过的「四处散落」病。
2. **mission-driver 引擎本体 + opencode 绑定 + 监控盘/SSE**——Atlas workflow 四步闭环（D203/D204）已自立；传输/展示层一贯不抄（与 ECC/LoopForge/plannotator 三行同口径）。
3. **Flow DSL 新状态机**——Atlas 任务 DAG/unit-NN 已有；引入新 DSL = 双状态机对账负担。
4. **「散文吸引子、不建机器门」路线**——与 Atlas 根本分野，**不动摇**：AGE 自认两大局限——documentation theater 风险（README 独立评审警告条）+「方法论有效性依赖团队里有能定吸引子的人」（article §9）。Atlas 的差异化恰是吸引子带机器牙（可对账/变异自证/golden/新鲜度门把「漂了」变成机器事件）。抄此路线=自砍优势。
5. **可逆计算/差量的平台级实现**（XDSL、App=Base⊕Δ overlay）——Atlas 非低代码平台；差量形态已由装配正副本/手写区的 overlay 结构自然承载，无需引 Nop 机制。差量理论对 Atlas 的价值=**事后命名**已有设计（正本=Base、手写区=Δ、升级=Base 换版 Δ 重放），可入叙事不入代码。〔2026-11-29 勘误：初稿曾把 RFC-20261129-01 写作「薄 stub 方向」——失真，该 RFC 落刀批（35e30c2）实为分发层新鲜度 banner 出声方案，stub 文件形态经 ANALYSIS-20261129-01 v2 明判不抄。〕
6. **roadmap 自动每周期草拟 1-3 plans**——D203 已推翻机械自动触发；「AI 自动开下一批工」与用户「怕 AI 走偏」立场相逆，不采。
7. **本仓 dogfood 的 plan/audit 全量实践**（Plan 编号到 400+）——形态参照可读，机制 Atlas 已有等价物，无需迁移其记录惯例。

## 5. RFC 起案建议（判引结论 + 前置问题）

**判引结论：机制层判不立重 RFC；概念层强吸收（叙事资产）；两小件挂观察行待升室。**

- 本批动作：① 本备忘落盘；② QUEUE 观察室挂行「外部情报·AGE 吸引子引导工程」（升室判据：B/C/D 任一立项时按 DR2 对照起决策行；出室判据：叙事吸收完成且连续两轮扫描无新机制形态）；③ 五块呈拍板。**不立 RFC**（无可同锚落刀的机制改动；叙事吸收应并入 comparison.md 既有待修订批，单开批=同锚动两次）。
- 前置问题（呈拍板，见五块）：
  1. 「机器可判的吸引子」框架话术是否吸收进 Atlas 定位叙事（推荐：吸收，随 comparison 修订批 + 分享讲后迭代，不动 15 页定稿）；
  2. B（自治档位声明行）/ C（任务卡 skill 记录行）是否排期（推荐：均暂不，挂观察行——B 撞 RFC-20261128-01 刚落的 requirements 锚；C 消费面弱）；
  3. D（run 级反思记忆）是否进执行层下一批议程（推荐：暂不，已有巡检+台账+升档梯覆盖，等真实摩擦）。

## 附：用户假设裁决（吸引子 vs user harness，谁更有前景）

**叙事/第一问层面：用户直觉成立。** AGE 把第一问从「怎么约束 AI」换成「仓库该收敛向哪里」，这个排序是对的——且 Atlas 实际架构早就这么做了（应然账本先于门禁；判分必须有应然参照）。「判分半边无产品」的定位换用吸引子语言表达即：「帮别人把吸引子建出来、并机器判收敛」。作为开场叙事，吸引子语言比线束语言更高杠杆。

**架构层面：假两难，不构成二选一。** AGE 自己论证：吸引子存在后，线束升级为必要基础设施（生成/验收分离、独立审计、记忆层五层俱全），并未取消 harness。真正的分野不是「吸引子 vs harness」，而是「**散文吸引子 vs 机器可判吸引子**」——AGE 的吸引子是 markdown（无机器牙，自认文档剧场风险、依赖稀缺的架构判断力），Atlas 的吸引子带牙齿。正确姿势：吸收「吸引子」作为第一叙事词，同时把「机器可判」留作 Atlas 对 AGE 的差异点——「他们给了吸引子一个名字，Atlas 给吸引子装了牙齿」。
