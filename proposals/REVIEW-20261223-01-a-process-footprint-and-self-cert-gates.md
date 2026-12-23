# REVIEW-20261223-01-a · RFC-20261223-01 r1 独立评审（A 路）

> 轮次：r1 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-01-process-footprint-and-self-cert-gates.md`（135 行，未跟踪）+ 其引用的仓内文件
> 事实基线：`HEAD = 0ebc93f`
> 结论：**修后通过**——量尺部分小修可落；候选清单须重构证据口径、并与同日 RFC-20261223-02 对齐后方可上拍板面（2 Critical + 10 Major + 7 Minor）

## 独立复述

- **(A) 流程足迹量尺**：不改任何门、零新遥测 / 零 token 采集 / 零 LLM 判官，从既有任务目录产物派生每任务 4 个量——`artifacts`（必产文件种类数）、`gate_red`（attempts.jsonl 行数）、`rework`（审查轮 + verify 轮）、`steps`（requirement→plan→dispatch→verify→finish→archive 步数）；产出「流程足迹表」进每代消融报告新节，同代内比较、跨代只作方向性读数；可先报告层手工（零代码），后脚本化（新 `scripts/flow_footprint.py` 纯读，慢车道：脚本 + SKILL + runbook 口径同步 + 测试 + 地图锚）。
- **(B) 首批候选清单（待维护者逐条拍板，不在本 RFC 执行）**：A 组 9 个「从未走到」域门——维护者确认不用 ⇒ 整链删（门 + 契约 + 模板 + 文档 + 测试），要用 ⇒ 保留标「未启用」；B 组自证文书门（机制申报门、verify 预算门阻断、impact 预测/对账、coverage/requirement 对账）建议删或降级；C 组审查仪器保留「独立审查一次」核心、删形态 / 封口 / 绑定 / anchoring 外围；D 组 requirement 状态门本代不动下代再看。删除统一走 SKILL §3 四护栏 + 拍板 + `git revert` + 负断言（RFC-20261122-07 §3.2.1）；保险型不动；证伪条件三条：足迹两代无差异停尺、删后 30 天 closeout 步骤 11 归因命中即回滚、9 域被确认要用则撤 A。

## 事实核验（要点）

| 断言 | 核验 | 备注 |
|---|---|---|
| 目录 = 21 校验器 + 10 内联 = 31 机制（:16-17） | ✅ | `scripts/atlas_check.py:60` VALIDATORS 实数 21；10 内联为运行期目录，与报告 §0/§1 同数 |
| 采纳仓整轮 Σ 中位 385 ms（:17） | ✅ | 报告 §1.2 原数（[426,377,385] 中位 385） |
| gates.md 194,140 B/224 行、independent-review 47,662、closeout 27,011、global-rules 19,328、SKILL 24,210 B（:20-21） | ✅ | `wc -c/-l` 逐字相符 |
| §2.1 非 `validate_*`/`test_*` **23** 行 + §2.5 **18** 行 = 41（:18-19） | ❌ 差一 | 实测 §2.1 = **22**（排除 L72 编排行后；报告 §9.4 C 清单把 gates.md:59 联合行在 `cli_review_convert ×3` 与 `atlas_review ×2` 下各计一次）；22+18=**40**；§2.5=18 本身正确 |
| attempts 30 条 cause×charged 分布表（:37-45） | ✅ | 与 `_support/workflow_causes.py:42-90` 词表逐条对上（`no_review_report`=False、`freshness_fail`/`mechanism_undeclared`/`scope_stale`=True、`staged_empty`/`bug_backflow_pending`=False） |
| attempts.jsonl 可支撑「返工轮次（审查轮+verify 轮）」（:75） | ❌ | `workflow_causes.py:12-14`：单写者 = verify/finish **失败**路径 + 预算拒绝，`plan/dispatch/archive` 不入账、成功轮无痕；SKILL §2 层 3 明言返工轮次「人工转录，**不取预算扣账次数**」 |
| 到达率三态 9/5/16 门与触发计数（:28-33） | ✅ | 报告 §9.1 同数 |
| 产物面计数 37=29+8、41=18+15+8、40/36/40/7/7/2/7/15（:48-51） | ✅ | 报告 §10.1/§10.2 同数 |
| A 组：`validate_deferred` 属「未启用域」（:85） | ❌ | 源仓根 `.atlas/deferred.json` **在场**；后置三态是本仓硬规则（AGENTS.md）；`check_deferred_registration` 窗内 FAIL 16（报告 §9.1）；源仓 21 校验器全 SKIP 是宿主形态伪影（`scripts/atlas_check.py:386-390`：校验器须在 `.atlas/validators/` 才存在），非「域没人用」。报告 §9.4 A 注「本机无对应前置（`.atlas/deferred.json`）」亦与源仓实况不符 |
| A 组「9 域整链删」与同日拍板 | ❌ 冲突 | 未跟踪的 `RFC-20261223-02`（维护者已拍方向）明确：7 域退役、**`validate_deferred` 不删（改接线）**、**`validate_backend_abi_v2` 留一代观察**——与冻结文本相抵触 |
| RFC-20261122-07 §3.2.1 = 负断言测试（:95） | ✅ | `proposals/RFC-20261122-07-executor-recovery-and-test-discipline-absorption.md:169`；注意该 RFC 同为预算门出处 |
| closeout 步骤 11 = harness 复盘 / 步骤 13 清账（:98） | ✅ | `shared/closeout.md:161` / `:195` |
| 维护者 2026-12-23 拍板「流程门纳入消融目录/清点」（:8） | ✅ | 报告 §9.4 C；但报告 §10.4 同时要求「先给 workflow 命令加统一的事件行」，本 RFC 以「零新遥测」绕开且未声明偏差 |
| `atlas-playground/EXPERIMENTS.md` R6「一个任务只读了 1–2 份装配文本」（:22） | ⚠ 仓内不可核 | playground 仓不在本仓树；仓内旁证（`research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md:49`）指 R6 = **n=1**、同一操作者、读取由派工单强制，且「读取率只作需求证据不作摘除授权」 |
| SKILL v3.2 三层漏斗 / §3 降频档位 / §5 token 纪律（:5,79,112） | ✅ | `skills/atlas-ablate/SKILL.md:4` / §3 / §5 |

## Critical

- **C1 B/C 组候选把「价值判断」当「消融证据」，反转所引报告的结论且未按四护栏分档**。B/C 组的主干候选（机制申报门、impact 预测/对账、审查形态/封口/绑定族）正是报告 §10.1 列为有「红过」实证、§10.4 明文判「按四护栏**不进减法候选**（在干活）」的门；RFC 以 §9/§10 为依据，却对同一批门给出「删」，唯一增量论据是未验证的 H2（红=文书没交≠产品缺陷）——对文书门而言这是同义反复，不是可判证据，且 H2 没有任何「删后质量不掉」的验证设计。SKILL §3 报告三块-2 要求拍板候选逐行摊开成本占比 / 语料判定 / 行使登记 / 证据缺口并按结论强度排序，本表只有「证据（本机）」+「建议动作」。还与三个在案决策冲突而未标注：D79 ④ impact 对账门升 FAIL 观察窗（`shared/gates.md:56`）、DR2/D206 anchoring 摘除判据（`shared/gates.md:57`）、RFC-20261122-07 预算门（2026-11-22 刚落）。「删除统一走 §3 四护栏」在当前证据下等于全部不可立案——可走的只剩「先量（观察）」或「人工例外（runbook §8.2 留痕格式）」，RFC 两者都没写。修复：每行加「四护栏现状：缺双证据，不可立案」列，处置列收敛为「观察（先量）/ 人工例外 / 补证据」三值；「证据」列改名「现象」并带 SKILL §2 的限制性读法。
- **C2 A 组把 `validate_deferred` 误归「未启用域」，与仓内事实、同日拍板双重冲突**。deferred 域在本仓活跃在用：`.atlas/deferred.json` 在场、后置三态是 AGENTS.md 硬规则、`check_deferred_registration` 窗内 FAIL 16、closeout 步骤 13 清账、`tests/test_deferred_ledger.py` 是出厂测试面；该门的「905 次全 SKIP」是宿主形态伪影（源仓无 `.atlas/validators/` ⇒ 21 校验器全 SKIP）。同日 `RFC-20261223-02` 已按维护者拍板把 `validate_deferred`（不删，改接线）与 `validate_backend_abi_v2`（留观察）从退役面摘出。冻结文本若按「9 域整链删」进拍板，会引导删掉本仓自己的硬规则面。修复：A 组缩为 RFC-02 的 7 域并显式指向 RFC-02 作为执行载体；deferred/abi 两行改为指针（「已另批处理」）。

## Major

- **M1 量尺 `rework` 定义与数据源不符**：attempts.jsonl 只记 verify/finish 失败与预算拒绝（`_support/workflow_causes.py:12-14`），按现口径算出的是「失败次数 + 审查轮数」，不是「返工轮次」，系统性低估且与 SKILL §2 层 3「不取预算扣账次数」口径冲突（:75）。改定义（attempt 失败数 + findings 轮号）或补人工转录。
- **M2 证伪条件 1 不可判且方向倒置**：H1 主张「token/注意力不在任何度量里」，足迹四量同为代理、同样量不到 token——足迹平掉**支持** H1（大头仍未被量）而非证伪；且 N=7、跨宿主/跨装配版本混算，「连续两代无差异」无统计功效。`artifacts` 在标准化流程下近常量（种类由流程版本决定，非任务成本）、`steps` 是成熟度阶段不是流程成本——四量中两个判别力弱（:73-79, :107）。「同代内比较」还需宿主/装配版本分层规则，否则违反 SKILL §1 不跨环境比较纪律。
- **M3 H1 的既定通道被绕开未说明**：SKILL §5 本就规定 token 走手工转录（research 侧脚本解析 usage JSONL 兜底、字段可空）；RFC 宣称「零 token 采集」（:79）并新造 4 个代理量，未论证为何不用既定通道直测 H1 所指的「大头」。
- **M4 「每代必出」无契约载体**：§2.1.1 说足迹表进每代消融报告（新增一节），但 §3 把 SKILL/runbook 口径同步挂在「若脚本化」条件上——报告层-only 路径下没有任何规范性文本（SKILL §2 / runbook §8.1「每代必含」模板）要求下代报告包含该表，量尺一出生即无载体。若动 SKILL.md 行为面还须同批维护 `tests/test_skill_atlas_ablate.py` 措辞钉（proposals/README.md §2「skill 行为契约测试」），RFC 未列。
- **M5 A 组爆炸半径与保险型字面冲突未消解**：9 门中 8 门是报告 §3 已判保险型（灾难面）；incident/docs_governance/topology/receipt/migration 已接线进 verify/finish 的 cause 词表（`_support/workflow_causes.py:53-62`），「整链删」实为动 workflow 状态机接线面，非 β.1 式模式退役体量；§2.1.3「保险型不动」与 A 组「整链删」字面冲突，RFC 未区分「域退役（产品范围决策，走 global-rules §11 + 用户确认门）」与「门消融（走四护栏）」两条路径。体量与外部使用口径已由同日 RFC-02 §1.2/§1.3 量化，本 RFC 应指过去而非复述半截。
- **M6 预算门候选证据失真**：30 条 attempts 无一 `budget_exceeded`——预算门在样本内从未拦停过任何人；「charged 11 条」是扣账面不是拦停事件，「预算超限 rc3 停人」是机制描述不是证据（:87）。删它零实测节省、失去失控环保护，且对象是 2026-11-22 刚建的机制（RFC-20261122-07）。
- **M7 coverage/requirement 对账候选的样本与 beta.1 断层**：7/7 份样本全部来自 0.7.0-beta.1（`e63cd21`，2026-12-22）之前的旧制，而同表 D 行自认 requirement 面「刚上，无使用数据」——同表对同龄机制双标无解释（:89 vs :91）；「降级为 WARN」选项失准：cmd_verify 侧 coverage 对账现已是 WARN/findings 面（`shared/gates.md:63`），items 计数 FAIL 面在 `validate_increment_lineage`。
- **M8 D 行缺登记载体**：「本代不动，下代再看」（:91）按 AGENTS.md 属观察项，须进 `duty-review/QUEUE.md` 观察室（owner/补验期限/升室/出室判据/车道）；后置登记门 GATE_RE 词表（`_support/deferred.py:33-39`）不含「下代」措辞所以机器不咬，但这是协议面漏登记（REVIEW-20261222-01 M12 同型缺陷）。§3 改动面应补一行。
- **M9 候选表「证据」列违反 SKILL 到达率口径**：SKILL §2（2026-12-23 增补）明言到达率「只作读法与假设…不作判据」「从未走到多为该能力域前置从未启用」；RFC 把「905 次 check 全程 SKIP/N/A」当删/降的证据（:85-90），未带报告 §9.2/§9.3 的限制性读法（跨宿主混算、多数为源仓自检）。
- **M10 对拍板采集面任务的口径偏差未声明**：报告 §10.4 明言流程门进层 1/2/3 消融「需先给 workflow 命令加统一的事件行」；本 RFC 以产物派生足迹替代且未声明这是部分替代——足迹 ≠ 流程门到达率/耗时，「纳入消融目录」承诺只兑现一半（:7, :18-19 vs 报告 §10.4）。应显式写明：「本尺不解决流程门到达率缺口；事件行是否加，另案拍板」。

## Minor

- m1 「23 行」计数差一：实测 22（编排行排除、L59 不重复计），22+18=40 非 41；该数字将随 §3 口径同步进 SKILL/runbook/清点 JSON，须先修（:18-19）。
- m2 车道措辞不规范：「只进报告层则不走代码」（:7）——README §2.1 车道为闭集（快/慢），报告层-only = **快车道**（照跑一致性/体积单测），无「不走代码」第三态。
- m3 R6 引用超载：n=1、同一操作者、读取由派工单强制、决策记录明言「读取率只作需求证据不作摘除授权」；且「只读 1–2 份」与「规则文本成本大」方向相逆，需消解张力（:20-22）。
- m4 `gate_red` 口径含混：attempts.jsonl 还含 `budget_exceeded` 留痕行（`workflow_causes.py:89`，charged=false）——「被流程门拦下的次数」会把足迹系统自身停机计入（自反），应排除或单列（:74）。
- m5 `steps` 步序列未含 beta.1 新增步（`requirement --slug`、候选/已确认/已拆/已收口状态门），量尺一出生落后于现行流程一步（:76 vs :91）。
- m6 §4「905 次产物可复算」措辞失准：905 是 check 次数；产物面是 37/41/40/36/40/7/7/2/7/15（:133）。
- m7 命名与备选结构：标题「首批自证门候选」盖不住 A 组（未启用域门，非自证）与 D 组（观察项）；§2.2 备选「只量不删」与采纳方案是包含关系（采纳方案同样不删），不构成真权衡，建议删除或改为「是否发表候选清单」的真二选一（:111 vs :65）。

## 建议（处置）

1. **拆口径**：RFC-01 收敛为「流程足迹量尺 + 流程门清点观察」；A 组整段改为指向 RFC-20261223-02（执行载体）；B/C 组降格为「观察清单（附四护栏缺口）」，处置列只许「观察 / 人工例外（runbook §8.2 留痕）/ 补证据」。
2. **修量尺口径**：`rework` 改名（attempt 失败数）；`gate_red` 排除 `budget_exceeded`；`steps` 并入 beta.1 状态机；`artifacts` 注明「由流程版本决定、跨代只读方向」；证伪条件 1 重写为可判形态（同代同宿主分层 + 与人工转录返工轮对拍）。
3. **补契约落点**：无论是否脚本化，把「流程足迹表每代必出」写进 SKILL §2 或 runbook §8.1（同批含 `tests/test_skill_atlas_ablate.py` 措辞钉）；D 行补 QUEUE 观察室行；修正 41→40 的行数口径。

## 总体判断

方向与维护者 2026-12-23 拍板一致（流程面要看、清点要做），量尺「零新遥测、纯读、可复算」的保守取向正确、可逆性无虞；但候选清单作为「拍板面材料」目前不合格——证据列违反自家到达率口径、B/C 组反转所引报告的结论、A 组与同日执行 RFC 相抵触、`validate_deferred` 一行是事实错误。以上均为文本级修补（预计重写 §2.1.2 + 校准 2.1.1 四量定义 + 补 §3 改动面三行），不动「只量不删」的骨架。修后可进拍板。
