# REVIEW-20261223-01-a-r2 · RFC-20261223-01 r2 独立复核（A 路）

> 轮次：r2 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-01-process-footprint-and-self-cert-gates.md`（139 行，HEAD 6618f6e）+ 其引用的仓内文件与 `~/.atlas-ablation/*20261223*.json` 证据产物
> 事实基线：`HEAD = 6618f6e`（工作树中 `docs/map/*`、`install.py`、`tests/fixtures/platform_collected/*`、`tests/platform_skips.json`、`tests/test_install_selfcheck.py` 的未提交 WIP 不纳入；涉及路径按 `git show HEAD:<path>` 核验）
> 结论：**修后通过**（0 Critical + 8 Major + 7 Minor）。r1 两路 Critical 的主要缺陷已在正文闭合，量尺方向仍成立；但 r2 正文仍是 `5f8a8fa` 时点快照，未随同日 `eadb794` / `5385644` / `ba5aa8d` / `6e4f1ed` / `558026e` 回填，且「四护栏」与现行两护栏契约直接冲突。清完 Major 后可送维护者拍板。

## 独立复述

- **(A) 流程足迹量尺**：不改门、不删门、零新遥测、零 token 采集、零 LLM 判官；从任务目录既有产物派生 2 个量——`artifacts`（任务目录产物文件种类数）与 `vf_fail`（`attempts.jsonl` 行数，排除 `budget_exceeded`）。只在层 3 同题 A/B 两臂内对照出表；代际只作方向性读数；不设硬阈值门。载体为 SKILL §2 新增「流程足迹」段 + runbook §8.1 附属节 + `tests/test_skill_atlas_ablate.py` 措辞钉；脚本化（`scripts/flow_footprint.py`）可选、走慢车道。
- **(B) 流程面观察清单**：明示不是删除提案；每行处置只许 `观察 / 人工例外（runbook §8.2 留痕）/ 补证据`；7 域门与 `validate_deferred` / `validate_backend_abi_v2` 指向 `RFC-20261223-02`；机制申报门、verify 预算门已随 2026-12-23 退役批（`558026e`）退役；impact 预测/对账保留；coverage/requirement、审查仪器、requirement 状态机列观察。
- **(C) 证伪与边界**：最强反方承认样本 n=7、单机、跨装配版本混算与足迹代理量局限；三条证伪条件分别针对足迹与返工/耗时无相关、删除后 closeout 步骤 11 复归命中回滚、维护者要用 RFC-02 某域则退出退役面；明确本尺不解决流程门到达率/耗时缺口，事件行另案拍板。

## 事实核验（要点）

| 断言 | 核验 | 证据 / 备注 |
|---|---|---|
| 消融目录 = 21 校验器 + 10 内联 = 31 机制（RFC:17,30） | ❌ | HEAD：`scripts/atlas_check.py:60` `VALIDATORS` = **14**（`eadb794` 退役 7 域）；`shared/gates.md:96` 写 `〔数:校验器=14〕`；`scripts/ablate_all.py:141-187` 按 `VALIDATORS` + `check_*` 内联构建目录，内联仍 **10**（实测 `check_layout` 等 10 个函数）⇒ **24 机制**，非 31。源仓「21 校验器恒 SKIP」也应为 14 |
| `gates.md` 非 `validate_*`/`test_*` 22 行 + §2.5 18 行 = 40（RFC:19-20） | ❌ | HEAD 实测 `shared/gates.md:40-90` §2.1 非 `validate_*`/`test_*`（排除 `atlas_check.py` 编排 1 行）= **20** 行；`:123-147` §2.5 = **18** 行 ⇒ **38** 行。`558026e` 删了 anchoring-stats 行与 verify 预算门行各 1 行 |
| 规则文本字节数（RFC:22-23） | ❌ 3/5 过期 | HEAD：`shared/gates.md` **180,950**（RFC 194,140）、`shared/independent-review.md` **47,442**（47,662）、`skills/atlas-ablate/SKILL.md` **24,492**（24,210）；`shared/closeout.md` 27,011 ✅、`shared/global-rules.md` 19,328 ✅ |
| 到达率 905 次 / 8 份 / 源仓 626 / 采纳仓 279；7 域门每门 49 SKIP；deferred 14 SKIP；abi 14 N/A（RFC:29-36） | ✅（口径） | 按 `reach-rate-20261223.json` 的 `files` 剔除源仓文件重算：采纳仓 279 跑；7 域门各 `SKIP 49`；`validate_deferred` `SKIP 14`；`validate_backend_abi_v2` `N/A 14`；`adopt_facts ok 79` / `increment_lineage ok 17` / `facts ok 3` / `执行串行 ok 144` / `消融残留 ok 9` 均对。注意这是退役前快照 |
| attempts 7 任务 / 30 条；charged 11 / uncharged 19；`budget_exceeded` 0（RFC:44-46） | ✅（历史快照） | `flow-gate-observations-20261223.json` 的 `attempts.causes` 合计 30，charged = freshness_fail 7 + mechanism_undeclared 2 + scope_stale 2 = 11；无 `budget_exceeded`。HEAD 的 `_support/workflow_causes.py:36-81` 已无 `budget_exceeded` / `mechanism_undeclared` 词条（`558026e` 退役） |
| 产物面计数 37=29+8、41=18+15+8、40/38/40/7/7/2/7/15（RFC:48-50） | ✅ | `flow-gate-observations-20261223.json` 逐项一致；`anchoring-stats.json` / `mech-declares.md` 为已退役产物（历史文件） |
| R6 单任务 n=1、读 2 份装配文本（RFC:24-25） | ✅ | 兄弟仓 `/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md:157-163` 实读 2 份（`AGENTS.md` + `independent-review.md` 片段）；RFC 已补「不作摘除授权」 |
| `validate_deferred` 域在源仓在用（RFC:34-35） | ✅ | `.atlas/deferred.json` 在场；`research/2026-12-22-ablation-full-report.md:220` 已加口径更正；但报告 `:263` 仍留旧假陈述（见 M4） |
| `D79 ④ 观察窗至 2027-01-31`（RFC:88,93） | ❌ | `DESIGN.md:534` D79 ④ 与 `shared/gates.md:57` 均只写事件触发（裁决日起连续 3 单 miss=0 且无同文件重复漏报），**无日期**；全仓唯一 `2027-01-31` 属 `.atlas/deferred.json:52-59` 的 `DEF-20261209-01`（frontend-design 收缩），不是 impact 观察窗 |
| RFC-02 / RFC-03 已落刀；deferred 接线已落刀（RFC:7,84-85） | ⚠ 状态未回填 | `RFC-20261223-02` 状态「已落刀 eadb794」（`proposals/RFC-20261223-02...:3`；报告 §9.5 `:283-286`）；`validate_deferred` 接线 = `5385644`；`RFC-20261223-03` 已落刀 `c26aa43`；RFC 正文仍用「由 RFC-02 退役批承接」「已拍」等未落刀时态 |
| 证伪条件 1 可判（RFC:102-105） | ⚠ 功效/定义不足 | 见 M5 |
| §4.5 触发面核对（RFC:128） | ⚠ 未完整 | `proposals/TEMPLATE.md:66,91` 要求 (a)/(b) 核对与原始命令输出；RFC 只写 (b) 式理由，原始输出仅在「若脚本化」才附 |
| 后置登记门措辞 | ✅ 未命中 | 按 `_support/deferred.py` `GATE_RE` 扫描 RFC 全文，无「后续再/暂时不/阶段 2/等条件成熟」等触发词（「另案拍板」「下代」不在正则内） |

## r1 两路 Critical / Major 闭环核验

| r1 编号 | 要点 | r2 状态 | 证据 / 残留 |
|---|---|---|---|
| A-C1 | B/C 候选把价值判断当消融证据、反转报告结论、未按护栏分档 | **部分闭环** | RFC:78-80 已降格为观察清单、处置三值、非删除提案；但表头与理由仍写「四护栏 / 缺双证据」（M2），且两行已退役（M3） |
| A-C2 | `validate_deferred` 误归「未启用域」，与事实/同日拍板冲突 | **闭环（正文）** | RFC:34-36,85 已改为 14 SKIP + 域在用 + 指向 RFC-02；报告 `:263` 旧假注未清（M4） |
| A-M1 | `rework` 定义与 attempts 数据源不符 | **闭环** | RFC:69 删 `rework`，`vf_fail` 定义为 verify/finish 失败行 + 台账上线/旧卡零回填；排除 `budget_exceeded` 已失效（M8/m6） |
| A-M2 | 证伪条件 1 不可判且方向倒置 | **部分闭环** | RFC:102-105 已改为同层 3 A/B 臂 + Spearman，删 `steps`；统计功效与量纲问题仍在（M5） |
| A-M3 | 绕过 SKILL §5 手工转录 token 通道 | **闭环** | RFC:107-108 明确列为被否备选并说明成本理由 |
| A-M4 | 「每代必出」无契约载体 | **闭环** | RFC:75-76,120 补 SKILL §2 + runbook §8.1 + 措辞钉；连带改动面漏列（M7） |
| A-M5 | A 组爆炸半径与保险型字面冲突 | **闭环** | RFC:84-85 指向 RFC-02，不列删除；状态时态待回填（M3） |
| A-M6 | 预算门候选证据失真 | **闭环** | RFC:46,87 已改 `budget_exceeded` 0 条、charged 11 为扣账面；已退役 |
| A-M7 | coverage/requirement 样本与 beta.1 断层、降级选项失准 | **闭环** | RFC:89,91 改为观察，并注明 verify 侧已是 WARN 面；「同上」列不准确（m3） |
| A-M8 | D 行缺登记载体 | **闭环（计划）** | RFC:122 列入 QUEUE；具体升/出室判据待补（m5） |
| A-M9 | 证据列违反到达率口径 | **闭环** | RFC:41-42 增读法限制；`:220` 报告有更正段 |
| A-M10 | 流程门采集面口径偏差未声明 | **闭环** | RFC:74 明确本尺不解决到达率/耗时，事件行另案 |
| B-C1 | A 组计数污染 + deferred 误堆 + 保险豁免相撞 | **部分闭环** | RFC:29-36 计数已改为采纳仓 279 / 49 / 14 / 14；但证据 JSON 未重出、报告 §9.1 表旧（M4），状态未回填（M3） |
| B-M1 | B/C 行动作「删」越过判据 | **部分闭环** | RFC:78-80 撤删动词；护栏术语仍过期（M2） |
| B-M2 | 量尺四量中两个算不出 | **闭环** | RFC:64-69 收敛为 `artifacts` / `vf_fail`，补归档路径与台账起点；`artifacts` 定义仍不闭合（M8） |
| B-M3 | 四量不正交、比较面未钉 | **闭环（结构）** | RFC:71,102-105 钉到层 3 同题 A/B 臂；统计判据仍不足（M5） |
| B-M4 | 候选卡缺依赖面/保险型/仓龄 | **部分闭环** | 已不执行删除，但观察表仍无保险型/仓龄/依赖面列；若仍作拍板面材料需补或降格声明（m4） |
| B-M5 | 数字与引文失真（impact 38 / R6 / 385ms） | **部分闭环** | RFC:48,24-25,18 已修；新出现字节/机制数/行数过期（M1）与 2027-01-31 无源（M6） |

r1 Minor 摘要：A m1（41→40）在 r2 修正但现又因 `558026e` 变为 38（并入 M1）；A m2/m3/m5/m6/m7 已修；A m4 已改但排除项已失效（m6）。B m1 仅部分修（m1）；B m2 未修（m2）；B m3/m4/m5 已修；B m6 部分修（m5）。

## 问题清单

### Critical

- 无。r1 的两路 Critical 的主要缺陷已在 r2 正文闭合；下列 Major 主要是同日落刀后的快照漂移与契约术语冲突，不需推翻方案骨架。

### Major

- **M1 事实计数与字节数仍是 `5f8a8fa` 旧快照，且将被同步进 SKILL/runbook**。
  - **现象与证据**：RFC:17,30 写 21 校验器/31 机制，HEAD 为 14 校验器/24 机制（`scripts/atlas_check.py:60`；`shared/gates.md:96`；`scripts/ablate_all.py:141-187`；内联 10 个 `check_*`）。RFC:19-20 写 22+18=40，HEAD 为 20+18=38（`shared/gates.md:40-90`、`:123-147`；`558026e` 删 anchoring-stats 与预算门两行）。RFC:22-23 的 `gates.md` 194,140、`independent-review.md` 47,662、`SKILL.md` 24,210 与 HEAD 的 180,950 / 47,442 / 24,492 不符（`closeout.md`、`global-rules.md` 仍对）。`research/2026-12-22-ablation-full-report.md:293-294` 仍写 22+18=40。
  - **影响**：本 RFC §3 明确要把这些口径写进 SKILL/runbook；写错会同时污染 `test_skill_atlas_ablate.py` 措辞钉与下代报告清点，且与 `shared/gates.md:96` 的 `〔数:校验器=14〕` 冲突。
  - **修改建议**：以 HEAD 重算并改正文为 14+10=24、20+18=38；字节数改为 HEAD 值或明确「测量时点 2026-12-23 早批，HEAD 已漂移」双列；同批修报告 §10 头部计数。

- **M2 「四护栏 / 缺双证据」与现行两护栏契约冲突（同日 `ba5aa8d` 已改）**。
  - **现象与证据**：RFC:8,78,84,86-88,136 使用「§3 四护栏」「四护栏缺双证据」「缺双证据（无产出面 delta / 成本份额）」。HEAD `skills/atlas-ablate/SKILL.md:203-237` 标题为「## 3. 减法判据（两护栏，缺一不立案）」，只有保险型豁免 + 复归触发器；`research/2026-11-21-ablation-outcome-campaign-runbook.md:215-225,246-248` 同；`tests/test_skill_atlas_ablate.py:171` 钉死「两护栏」。
  - **影响**：RFC 作为拍板材料引用已废止的护栏模型，若按 §3 同步进 SKILL/runbook 会与现行契约及措辞钉冲突；观察清单的「缺双证据」理由也不再是合法判据名称。
  - **修改建议**：全文改「两护栏」；表列改为「两护栏现状（保险型 / 复归触发）」；「缺双证据」改为「证据缺口（无产出面 delta / 成本份额 / 守卫语料）」；若引旧案（如 mechanism_undeclared）说明按 2026-12-23 维护者拍板退役，不套旧四护栏。

- **M3 同日已落刀事项未回填，观察表把已退役对象仍写成现役/待承接**。
  - **现象与证据**：RFC:7,84 写 7 域门「由 RFC-20261223-02 退役批承接」「已承接」，但 RFC-02 状态已为「已落刀 `eadb794`」（`proposals/RFC-20261223-02-governance-domain-retirement.md:3`；报告 §9.5 `:283-286`）；`validate_deferred` 接线已落 `5385644`。RFC:44-46 仍把 `mechanism_undeclared 2` 当流程门红证据，但 `_support/workflow_causes.py:36-81` 已无该词条；RFC:50 仍把 `anchoring-stats.json` 列入产物面，`:90` 自己又说已退役 `6e4f1ed`；`mech-declares.md` 已随 `558026e` 整删申报面（报告 §11 `:338`）。
  - **影响**：维护者会误以为 7 域退役仍待执行、`mechanism_undeclared`/`budget_exceeded` 仍是现役流程门；观察表失去「哪些已处理、哪些还活着」的可判状态。
  - **修改建议**：统一标「测量时点 2026-12-23 早批 / HEAD 6618f6e」；7 域行改「已随 RFC-02 `eadb794` 退役」；deferred 行补「接线已落 `5385644`，不删」；机制申报门/预算门/anchoring/mech-declares 标「已退役（`558026e` / `6e4f1ed`）」，§1.2 的 attempts 与产物面计数注明「历史快照，含已退役 cause/产物」。

- **M4 证据产物未按新口径重出，「同输入同输出复算」不成立，报告 §9 仍留已证伪陈述**。
  - **现象与证据**：RFC:127 声称「同输入同输出复算（905 为 check 次数；产物面按 §1.2 计数）」。但 `~/.atlas-ablation/reach-rate-20261223.json` 仍是原始 905 次聚合：`validate_incident` `SKIP 589`、`validate_deferred` `SKIP 453`、`validate_backend_abi_v2` `SKIP 445 / N/A 14`，没有采纳仓 279 / 49 / 14 / 14 字段；RFC 的修正数字必须手工剔除源仓文件后才能得到。`research/2026-12-22-ablation-full-report.md:215` 的三态表仍是 589/453/445，仅 `:220` 加了更正段；`:263` 仍写「本机无对应前置（`.atlas/deferred.json`）」，与 RFC:34 和事实相反。
  - **影响**：复算者从冻结证据 JSON 得不到 RFC 数字；报告作为 RFC 引用依据仍含已知假陈述，下一轮评审/下代报告会再次踩口径污染。
  - **修改建议**：重出 `reach-rate-20261223.json`（加 `adopter_only` 计数或单独新文件），或把 RFC §4 改成可执行命令（排除 `/Users/sunwenzhe/Desktop/atlas/.atlas/runs/check-events.jsonl` 后 279 跑）并给期望输出；同批修报告 `:215` 表与 `:263` 注。

- **M5 证伪条件 1 仍不可判（功效不足 + 变量未定义），条件 2 覆盖窄于现行复归触发器**。
  - **现象与证据**：RFC:102-105 预登记「连续两代、同一层 3 同题 A/B 臂… Spearman ρ < 0.3，n ≥ 6 臂对 ⇒ 停用本尺」。n=6 的 Spearman 置信区间极宽，ρ<0.3 在零假设附近也常因抽样噪声触发；未定义 `artifacts` / `vf_fail` 哪一个进入相关、`耗时` 并非本尺两个量之一、`vf_fail` 全 0 或大量并列时 Spearman 无定义/被 ties 主导。条件 2 只写「任何未来人工例外删门后」，而 `skills/atlas-ablate/SKILL.md:210-211` 的复归触发器覆盖「退役后」（含正常两护栏退役）。
  - **影响**：下代拿到 6 对臂后无法按预登记判「停用」还是「继续」，容易把噪声读成结论；条件 2 漏掉正常退役路径。
  - **修改建议**：预登记改为可执行的臂对差值判据（如每对 B−A 的 `vf_fail` / `artifacts` 与人工返工轮次/耗时的方向一致率 + 明确 ties/全 0 记为「不可判」）；给出 n 与阈值的功效依据（提高 n 或改成符号检验/置信区间）；条件 2 改为「任何退役（含两护栏退役与人工例外）后 closeout 步骤 11 归因命中」，并注明步骤 11 的触发按 `shared/closeout.md:161-185` 实际条文。

- **M6 impact 观察窗「至 2027-01-31」无出处（引文失真）**。
  - **现象与证据**：RFC:88,93 与 `research/2026-12-22-ablation-full-report.md:340` 写「D79 ④ 观察窗至 2027-01-31 未到期」。`DESIGN.md:534` D79 ④ 与 `shared/gates.md:57` 的观察窗判据是「裁决日起连续 3 单漏报 0 且无同文件重复漏报」，没有到期日；全仓 `2027-01-31` 只在 `.atlas/deferred.json:52-59` 的 `DEF-20261209-01`（frontend-design 收缩）出现。
  - **影响**：保留 impact 的理由被绑到一个不存在的期限；若维护者据此排期会误判「到期日」。
  - **修改建议**：改为引用 D79 ④ 的事件触发判据（连续 3 单 miss=0），删除日期；若确有维护者另设日期，给出决策记录锚；同批修报告 `:340`。

- **M7 遗漏连带改动面与快车道硬验收项**。
  - **现象与证据**：RFC:9,75,120,128 只列 SKILL/runbook/措辞钉（+ 可选脚本 docs/map），漏：
    1. 触 `skills/` 的快车道必附 `atlas eval host` 在 `atlas-playground` 的 Tier A 绿灯（`proposals/README.md:57`）；
    2. skill 契约测试须「每个改动点正断言 + 删关键句必红且命中预期违规码」的定向变异（`proposals/README.md:48`），RFC 只写「措辞钉」；
    3. 新增 `def test_` 必须同批更新 `tests/fixtures/platform_collected/<四轨>.json` 与 `tests/platform_skips.json` 的 `baselines.collected`（`AGENTS.md:73-81`；`c26aa43` 即为此更新 3201→3210）；
    4. 改 `skills/atlas-ablate/SKILL.md` 会改装配摘要，须重录 `proposals/RFC-20261103-04-installer-golden/*.json` 8 场景（`c26aa43` 先例；`558026e` 也改 golden）；
    5. 可选 `scripts/flow_footprint.py` 属慢车道，须 M 系列变异钉 + 触发时 D156 留出验证（`proposals/README.md:58`），并同步装配面/`pkg_digest`/自检与测试夹具，RFC 只写「测试 + 地图锚」；
    6. QUEUE 写入须走 `scripts/atlas_ledger.py append`（`duty-review/README.md` §1）。
  - **影响**：按 §3 落刀会红全量测试（平台夹具/collected、golden）并缺快车道 Tier A 证据，需返工。
  - **修改建议**：在 §3 改动面清单与 §4 验证中逐项列出上述载体与命令；`research/` 不在三车道闭集内，按 RFC-03 先例写「随同批」；补 `atlas eval host` Tier A 证据要求。

- **M8 `artifacts` 定义未闭合且含已退役产物，`vf_fail` 的排除项已成死条文**。
  - **现象与证据**：RFC:68 列 `mech-declares.md`（`558026e` 已整删申报面，报告 §11 `:338`）并以「…」省略其余种类；「种类数」无固定清单/计数单位，跨任务不可稳定复算。RFC:69 排除 `budget_exceeded` 留痕行，但 `_support/workflow_causes.py:36-81` 已无该 cause（`558026e` 退役），历史 30 条也为 0；`attempts.jsonl` 归档路径（`.atlas/tasks/archive/YYYY-MM/<id>/`）未在 `vf_fail` 数据源列出；`load_attempts` 对坏行有跳过语义（`:129-151`）。
  - **影响**：第一代唯一两个量之一定义不闭合，`artifacts` 会因新文书上线或退役产物缺失而漂移；`vf_fail` 实现者可能漏读归档卡或把坏行计入。
  - **修改建议**：钉一份封闭清单（建议排除 `mech-declares.md` / `anchoring-stats.json`，列出 `task.json`、`dispatch.md`、`dispatch-manifest.json`、`impact.json`、`impact-reconcile.json`、`prediction-snapshot.json`、`coverage-matrix.md`、`requirement-items.md`、`attempts.jsonl` 等本代产物；或按「本代装配清单」版本化）；`vf_fail` 写明归档路径与「可解析行数 / cause 计数」口径；删除已失效的 `budget_exceeded` 排除或标「历史台账」。

### Minor

- **m1 §4.5 触发面核对仍不完整**：RFC:128 只给 (b) 理由，未写 (a)（`bugs.md` 同根归纳 / ≥3 条重复 finding）核对，且原始命令输出只在「若脚本化」才附；`proposals/TEMPLATE.md:66,91` 要求 (a)/(b) + 原始输出。建议补两句核对依据；若落可选脚本，按慢车道补 M 钉/留出验证。
- **m2 R6 路径仍写成仓内相对路径**：RFC:24 写 `atlas-playground/EXPERIMENTS.md`，实际在兄弟仓 `/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md`（r1 B m2 未闭环）。建议注明「兄弟仓」或绝对路径。
- **m3 观察表「同上」列语义错位**：RFC:89（coverage/requirement）、:90（审查仪器）的「同上」继承了 impact 行的「非自证 / D79 ④ 观察窗」，但 D79 ④ 只属 impact；建议每行写各自的证据缺口/护栏状态。
- **m4 r1 B-M4 残留：观察表仍缺保险型 / 仓龄 / 依赖面**：RFC:82-91 表只有「线索 / 证据 / 护栏现状 / 处置」。若表仍作为维护者拍板材料，建议补一行粗粒度保险型/仓龄/依赖面；若明确只是观察清单、不作拍板材料，请在表头写明。
- **m5 QUEUE 观察行缺具体升/出室判据**：RFC:91,122 只列「owner / 期限 / 升室 / 出室」无值；`duty-review/README.md:50-52` 要求升室/出室判据可观测、期限写固定日期或明确事件。建议给出示例：期限 `2027-01-31` 或「连续两代有数据」；升室 =「新制 requirement-items.md 出现 / 状态门红」；出室 =「连续两代零使用且无升室信号」。纯观测行可不标车道（README:51）。
- **m6 历史快照标注与「30 条均非产品缺陷」**：RFC:44-46 的 attempts 分布是退役前快照，建议标「历史」；「30 条均非产品缺陷」在报告 §10.1 `:302-311` 只给存在性/红记录，未给该结论（r1 B 引语不在报告正文），建议改为「cause 均为流程/文书类」或补证据锚。另 RFC:69 的 `budget_exceeded` 排除已无对应 cause（并入 M8）。
- **m7 车道声明漏 `research/` 路径归属**：RFC:9 写「报告层 / 快车道（SKILL + runbook 口径同步）」，但 `research/` 不在 `proposals/README.md:57-58` 三车道闭集；RFC-03 先例写明「`research/` 不在三车道闭集内，随同批」。建议照此注明。

## 处置建议

1. **先重算再改文**：以 HEAD 6618f6e 重算 14+10=24、20+18=38、三份字节数；在 §1.1/§1.2 用「测量时点 / HEAD」双列或直接改 HEAD 值；同步修报告 §9.1 表、§9.4 注、§10 头部计数与 §11 的 2027-01-31。
2. **统一契约术语与状态**：全文「四护栏 / 缺双证据」→「两护栏 / 证据缺口」；7 域标已随 `eadb794` 退役，deferred 接线 `5385644`，机制/预算/anchoring/mech-declares 标 `558026e`/`6e4f1ed`；历史 attempts/产物面明确「历史快照」。
3. **重出证据并钉复算命令**：`reach-rate-20261223.json` 加 `adopter_only` 或新文件；RFC §4 写「排除源仓文件后 279 跑 → 7 域门各 49 / deferred 14 / abi N/A 14」的复算命令与期望值。
4. **修证伪条件与量尺定义**：预登记可执行的臂对差值/一致率判据并处理 ties/全 0；`artifacts` 钉封闭清单并排除已退役产物；`vf_fail` 删死排除项、补归档路径与坏行口径。
5. **补全改动面**：§3 增加 `atlas eval host` Tier A、skill 契约测试正断言+变异、四轨平台夹具/`platform_skips`、installer golden 8 场景、可选脚本慢车道 M 钉/装配面、QUEUE 经 `atlas_ledger.py` 追加；§4.5 补 (a)/(b) 与原始输出。
6. **修完再送评**：本轮不需推翻「只量不删、极简两量、层 3 A/B 对照」的骨架；清完 M1–M8 后即可进入维护者拍板面。

## 总体判断

**修后通过**。r2 对 r1 两路 Critical 的核心修正（剔除源仓污染、`validate_deferred` 出堆、撤「删」动词降格观察、量尺收敛为 2 量、补 SKILL/runbook 载体与 QUEUE 行）真实落到了正文，方向与「只量不删」保守取向正确、可逆性无虞。但评审基线 HEAD 6618f6e 已经跨过 `eadb794`（7 域退役）、`ba5aa8d`（两护栏）、`6e4f1ed`/`558026e`（anchoring/机制/预算退役），r2 正文仍停留在 `5f8a8fa` 快照：机制数/行数/字节数过期、四护栏与现行契约冲突、已退役对象未标状态、证据 JSON 无法复算 RFC 数字、2027-01-31 无出处、连带改动面漏列。以上均为文本与清单级修补（重算 + 回填 + 补载体），不动「只量不删」骨架；修完 M1–M8 后建议进入拍板。
