# REVIEW-20261223-01-b · RFC-20261223-01 r1 独立评审（B 路）

> 轮次：r1 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-01-process-footprint-and-self-cert-gates.md`（135 行，未跟踪）+ 其引用的仓内文件与本机证据产物（`~/.atlas-ablation/reach-rate-20261223.json` / `flow-gate-observations-20261223.json` / `flow-gate-inventory-20261223.json`）
> 事实基线：`HEAD = 0ebc93f`
> 结论：**修后通过**（1 Critical + 5 Major + 6 Minor；量尺方向成立可落报告层，候选清单 A 组须重做、B/C 动作列须降格）

## 独立复述

方案只落一件事：「流程足迹」量尺——零遥测、零 token 采集、零 LLM 判官，从既有任务产物派生每任务 4 个量（`artifacts` 必产文书种类数、`gate_red` 流程门拦截次数、`rework` 返工轮次、`steps` 实走步数），作为每代消融报告新增一节；不改任何门、不动 `validators/`/`_support/`/`shared/`，脚本化可选走慢车道。同时附首批「自证门」候选清单分四组（A 9 个从未走到的域门、B 机制申报/预算门/impact 预测对账/覆盖对账、C 审查外围仪器、D requirement 四列观察），本 RFC 不执行删除；删除另批逐条维护者拍板，走四护栏 + `git revert` + 负断言测试（`RFC-20261122-07` §3.2.1），保险面与全量测试/E2E/最小验收/独立审查声明保留。

证据底座：905 次 check 的到达率三态（9 门从未走到 / 5 走到未触发 / 16 触发过）、7 份 attempts 台账 30 条失败归因（charged 11 / uncharged 19，「没有一条是代码写错」）、产物面清点（reconcile 37 / review 41 / dispatch-manifest 40 / prediction-snapshot 40 等）；由此立两条假设：H1 成本大头（模型 token/注意力）不在任何度量里，H2 流程门红只证「文书/前置没走完」不证质量缺陷；三条证伪条件可判。

## 事实核验（要点）

- §2.1 非 `validate_*`/`test_*` 行重数恰 **23**、§2.5 恰 **18**（=41）✅；31 机制 = 21 校验器 + 10 内联 ✅（`atlas_check.py` `VALIDATORS` 21；`check_*` 11 − 调度器 1；与 `ablate_all.py:161/:184-185` 构造一致）
- 五份规则文本字节数全对 ✅（194,140 / 47,662 / 27,011 / 19,328 / 24,210）；采纳仓层 1 中位 385 ms ✅（报告 :18/:49）
- attempts 30 条、cause 分布与 charged 双轨全对 ✅（`flow-gate-observations-20261223.json` ⇄ `_support/workflow_causes.py:42-90`）；但其中 `budget_exceeded` 行 = **0** ⚠️
- reach-rate 905 次 / 8 份文件 / 三态分桶 ✅；**8 份含源仓（627 次，占 69%）**，源仓无 `.atlas/validators/` ⇒ 21 校验器行全部「校验器不存在」恒 SKIP（`atlas_check.py:387-390`，实测源仓 events 627 行里 `validate_structure` 全 SKIP）❌；runbook §8.1②「源仓不装 validators 的 SKIP 不计入」（runbook:265）与 SKILL §2（SKILL.md:77）同日钉了该口径，证据产物未执行
- 剔除源仓重算：7 个旧门每门仅 **49** 次 SKIP；`validate_deferred` **14**；`validate_backend_abi_v2` **14 次 N/A**（实测聚合 5 个采纳仓文件）❌ RFC :85「905 次 check 全程 SKIP/N/A」量级失真约 12 倍
- `validate_deferred` 域在用：源仓自身有 `.atlas/deferred.json`（`DEF-20261207-01` 等实条）、AGENTS.md「后置三态」硬规则、同链姊妹门 `check_deferred_registration` 本代 **FAIL 16**（报告 :217）❌ 归堆「域不用」不成立
- 报告 §7:90 本代灾难面保险单含 A 组 9 门中的 **8 门**（contracts/receipt/calibration/topology/migration/incident/docs_governance/backend_abi_v2）⚠️ RFC 未提、与 :96「保险型不动」同文相撞
- §10.4（报告 :318）「有红过实证 8 类不进减法候选（在干活）」与 RFC B/C 行成员直接冲突 ⚠️
- 需求条目关联/覆盖对账现状**已是 WARN**（`shared/gates.md:63`）⚠️ B 行「降级为 WARN」前提错
- impact.json 证据 JSON 记 **38** 份，RFC :49 / 报告 :307 写 36 ❌；review.json PASS 18/WARN 15/FAIL 8、reconcile 37=29/8、其余产物计数 ✅
- `review.json` 每轮**原位覆盖**（`cli_review_convert.py:344` 读上一轮即 `:433` 写回同路径）⇒ 「review 产物轮次」不可从产物复原 ⚠️
- attempts 只记失败（`workflow_causes.py:12-14`；plan/dispatch/archive 显式排除），台账 2026-11-22 上线、旧卡零回填（`:143`）⚠️；归档任务在 `.atlas/tasks/archive/YYYY-MM/<id>/`（实测 playground `archive/2026-12/HOME-CLEAR`）⚠️ 量尺路径未含
- R6 实测 = **单任务读 2 份**（`atlas-playground/EXPERIMENTS.md:157-163`，注意该文件在兄弟仓 `/Users/sunwenzhe/Desktop/atlas-playground/`）；SKILL 层 3 已钉「返工轮次……人工转录，不取预算扣账次数」（SKILL.md:130-132）⚠️ 与量尺 `rework` 口径冲突；档位「数值不经拍板不生效」按设计零效（`workflow_causes.py:207-238`）⚠️

## Critical

- **C1 A 组候选的证据底座与归堆不成立（拍板材料失真）**。
  - **计数污染**：RFC :85 证据「905 次 check 全程 SKIP/N/A」——reach-rate 聚合把源仓 627 次 check 计入，而源仓没有 `.atlas/validators/`（`atlas_check.py:387-390` ⇒ 「校验器不存在」恒 SKIP）；runbook §8.1②（:265）与 SKILL §2（:77）已钉「源仓不装 validators 的 SKIP 不计入」，§9.1 的计数（incident SKIP 589 / deferred 453 / backend_abi_v2 445+14）违反该口径。剔除后：7 个旧门每门 49 SKIP、`validate_deferred` 14、`validate_backend_abi_v2` 14 N/A。方向（采纳仓未启用）幸存，量级失真 ~12 倍。
  - **`validate_deferred` 误归堆**：源仓自己有 `.atlas/deferred.json`、后置三态是硬规则、`check_deferred_registration` 本代 FAIL 16（报告 :217）——域是「采纳仓未启用」，不是「不用」，不该出现在「整链删（门+契约+模板+文档+测试）」堆里。
  - **保险豁免相撞**：报告 §7（:90）本代已把 9 门中 8 门列为灾难面保险型（永不进减法清单，唯一出路 = 守卫语料证冗余，SKILL.md:200-204）；RFC :96 自己声明「保险型不动」，:85 却对同 8 门给「整链删」条件动作，且未区分「域退役」与「门消融」两条通道的判据差异。
  - **影响**：维护者按此表拍板会拿到错误量级 + 一个在用域 + 8 个保险豁免门。
  - **修复**：A 表拆三档——(a) 真未启用 7 门：按 runbook 口径重出计数（49 SKIP），动作列改「域退役另立判据（§2.5 五查零命中级证据 + 维护者签字），不走门消融四护栏」；(b) `validate_deferred` 移出 A，标「域在用，等采纳仓启用」；(c) `validate_backend_abi_v2` 标仓龄 <1 月（2026-12-07 出生、样本窗 10-23 起，多数装配版本根本没有它；N/A ≠ 从未走到）。§9.1 数字同批重算。

## Major

- **M1 B/C 行「建议动作=删」越过本仓自己的判据**：B/C 成员（机制申报门、impact 对账、review 形态三件套）全部在报告 §10.1「有红过实证 8 类」内，而 §10.4（:318）当天结论是这 8 类「按四护栏不进减法候选（在干活）」；四护栏②双证据（SKILL.md:205-207）要求产出面 delta≤0 ∧（成本超阈 ∨ 过时拦截 ∨ 冗余实证），而流程门成本份额按 §10 口径（:287）结构性算不出——双证据当前凑不齐，H2 只是假设。review.json 的 FAIL 8 更是审查仪器有信号的直接反证。若维护者确要提前动，正道是 SKILL §3「人工例外记录」（:225-236，单代证据+签字+回滚+复核期限）。**修复**：B/C 动作列改「观察 / 走人工例外通道」，表头按 SKILL §3 报告三块之 2 的强制措辞声明「未满足四护栏，仅供拍板」。
- **M2 量尺四量中两个按当前定义算不出来**：
  - `gate_red`＝attempts 行数：attempts 单写者 = verify/finish 失败 + 预算拒绝（`workflow_causes.py:12-14`），plan/dispatch 失败显式排除；§10.1 八类红实证中 impact-reconcile warn 8、review 形态 WARN 15/FAIL 8 均不在 attempts 里——该量覆盖不了它名字所指的「流程门」，budget_exceeded 行（本机 0 条）也不是门红。须改名「verify/finish 失败次数」并声明覆盖边界；要真量全部流程门得先定采集面（§10.4 结论），那是新遥测，与 RFC :69「零新遥测」冲突，须显式取舍。
  - `rework`：attempts 只记失败轮（成功轮零留痕）；review.json 每轮原位覆盖（`cli_review_convert.py:344/:433`）⇒「review 产物轮次」不可复原；且 SKILL 层 3 已钉返工轮次「人工转录、不取预算扣账次数」（SKILL.md:130-132）——口径与既有测量纪律正面冲突，两套 rework 数并存会污染层 3 主判。
  - 数据面：`.atlas/tasks/<id>/**` 漏归档位 `.atlas/tasks/archive/YYYY-MM/<id>/`；attempts 台账 2026-11-22 上线、旧卡零回填（`workflow_causes.py:143`）⇒ 跨代 gate_red/rework 机械偏低，是偏差不是噪声，须在量尺口径里显式声明。
- **M3 四量不正交、比较面没钉**：gate_red 与 rework 同源 attempts，artifacts 与 steps 机械相关，证伪条件 1「与返工无相关」（RFC :107）近套套逻辑（rework 是四量之一）；样本 n=7 任务、跨宿主跨装配版本（最强反方自认 :102-104）。「同代内比较」（:78）未定义比较面——跨任务比 artifacts 会被任务复杂度淹没。**修复**：足迹表钉在层 3 同题 A/B 两臂（同题同装配，唯一干净比较面），代际只读臂内差；四量合并为主度量+副读数，证伪条件改成针对臂对的可判形式。
- **M4 候选卡缺「依赖面 / 保险型 / 仓龄」列**：impact 链非叶——`impact_reconcile` 已接 finish 自动调度 + v2 快照对账（`gates.md:56`），消费面含 `shared/closeout.md`、`_support/workflow_finish.py`、`_support/change_set.py`、`_support/recall.py`、`scripts/recall_report.py`；coverage/需求条目对账写读面在 `workflow_plan.py`/`workflow_verify.py`/`workflow_progress.py` + `shared/single-source.md`，且该门现状已是 WARN（`gates.md:63`），「降级为 WARN 或删」半句前提错；B 行还把 requirement-items（D 行刚声明本代不动的新机制产物）混进同一动作。预算门行：「budget_exceeded + 档位」零效是构造性的（budget_exceeded 行 = 0；档位按设计数值未拍板不生效，`workflow_causes.py:207-238`），rc3 停人是自治循环唯一硬停、设计原则「宁可误拦不可误放」（`:7`）——「删阻断」带保险性质，而 RFC 没对任何候选做保险型判定。C 行把 review_scope 封口/scope_stale 划为「外围」是概念错位：它保证实审面=出货面，是 RFC 自己要保留的「独立审查一次」的完整性前提，删封口即审查核心失效面放开。**修复**：候选表加三列（依赖面一句话 / 保险型判定 / 仓龄与样本窗覆盖），每行给粗粒度规模（牵几个模块几份测试）。
- **M5 数字与引文失真**：impact.json 证据 JSON 记 38 份、RFC :49 与报告 :307 写 36——「同输入同输出可复算」（:133）在现有转写上不成立；R6 是单任务实测 2 份（EXPERIMENTS.md:157-163），:22 写「1–2 份」把 n=1 泛化成区间；:17 的 385 ms 是 playground 单宿主整轮 Σ 中位（报告 :49），未带「源仓测量面无效」的同源限制（正是 C1 污染的根源）。**修复**：对证据 JSON 逐项重转录并落钉数。

## Minor

- m1 §4.5「不适用」缺 `proposals/TEMPLATE.md:64` 要求的触发面核对（a/b）与原始输出；若脚本化，落刀轮按先例（`RFC-20261122-07:329`）附 `git diff --name-only` 原始输出。
- m2 `atlas-playground/EXPERIMENTS.md` 是兄弟仓路径（`/Users/sunwenzhe/Desktop/atlas-playground/`），RFC 用仓内相对写法易误导（atlas 仓内无此文件），建议注明「兄弟仓」或给绝对路径。
- m3 证伪条件 2 的「30 天」窗是自设上限：closeout 步骤 11 复归触发器（SKILL.md:209-210）无时限——第 31 天的同因缺陷按框架该复活、按 RFC 证伪条件不算；两者对齐或给理由。
- m4 artifacts「种类数」会被机制上线机械推高（dispatch-manifest/attempts/requirement-items 均为新近上线，实测两个代际任务目录产物集已不同），须钉「本代装配清单」为应然基线，跨代只读增量。
- m5 「从未走到」桶把 N/A 与 SKIP 并桶（backend_abi_v2 的 N/A 14 = validator 真跑过自报无前置，语义 ≠ 恒 SKIP）；RFC :85 继承了报告 §9.1 的并桶。
- m6 D 行「无使用数据」未给升室判据（requirement-items.md 已有 7 份产物；看什么指标算有数据、几代起看）；落刀时按观察室口径（duty-review/QUEUE.md：owner/补验期限/升室/出室）登记，别悬空。

## 可逆性 / 验收

- 量尺：报告层（零代码）可行，但 `gate_red`/`rework` 两量当前定义下算不出（M2），先修定义与口径再落表；脚本化纯读、走慢车道（测试+地图锚+装配合规，RFC :118 已列）成本可控；报告层无回滚问题，脚本可删。
- 候选删除：本 RFC 无不可逆动作，`git revert` + 重装回滚路径成立；但 C1 的保险豁免冲突不解决，执行批会被四护栏卡回，白跑一轮。
- 验收：证伪条件 1/3 可判；条件 2 依赖执行批；量尺验收 = 「同输入同输出可复算」——须先修 M5 转写，否则复算即红。

## 建议与总体判断

1. **拆两件事分别判**：量尺（报告层先行，M2/M3/M5 修补后可落）与候选清单（C1/M1/M4 重做后再呈维护者）；不要让候选表的缺陷拖住量尺。
2. 极简替代：第一代只出 2 列可计算量（每任务 artifacts 种类数、verify/finish 失败行数），只对层 3 同题 A/B 臂对出表；rework/steps 等采集面与归档路径定了再加。A 组证据重算零成本（改聚合口径重跑，分钟级）。
3. 姿态面予以保留：只量不删、候选另批逐条拍板、四护栏+回滚+负断言、证伪条件可判、备选显式否决——与仓内纪律一致；「先立尺、不动门」是对的方向。

**总体判断**：修后通过。量尺可按极简版先行；候选清单在 A 组计数重算、validate_deferred 出堆、B/C 动作降格为「观察/人工例外」之前，不宜呈维护者拍板。
