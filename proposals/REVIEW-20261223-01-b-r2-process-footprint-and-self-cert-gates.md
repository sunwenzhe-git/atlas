# REVIEW-20261223-01-b-r2 · RFC-20261223-01 r2 独立复核（B 路）

> 轮次：r2 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-01-process-footprint-and-self-cert-gates.md`（r2，141 行）+ r1 A/B 两份评审 + `research/2026-12-22-ablation-full-report.md` §9/§10/§11、`skills/atlas-ablate/SKILL.md` §2、`research/2026-11-21-ablation-outcome-campaign-runbook.md` §8.1 + 本机证据产物（`~/.atlas-ablation/reach-rate-20261223.json` / `flow-gate-observations-20261223.json` / `flow-gate-inventory-20261223.json`）
> 事实基线：`HEAD = 6618f6e`（并行会话未提交 WIP 不计；`shared/gates.md` / `skills/` / `research/` 等以 `git show HEAD:<path>` 读取）
> 结论：**修后通过**（1 Critical + 5 Major + 6 Minor；无删除动作、骨架可留；但 r2 写于 `0ebc93f` 后 HEAD 又落 5 个提交，证据底座、护栏口径与两量定义须先按 HEAD 重做，才可上拍板面）

## 独立复述

r2 收敛为两件事，均无删除动作：

1. **流程足迹极简量尺**：不改门、不删门、零新遥测、零 token 采集、零 LLM 判官；从任务目录产物派生 2 个量——`artifacts`（任务目录产物文件种类数，含归档位）与 `vf_fail`（`attempts.jsonl` 行数，verify/finish 失败路径，排除 `budget_exceeded` 留痕行）；只在层 3 同题 A/B 两臂对照出表，代际只读方向；载体 = `SKILL.md` §2 增段 + runbook §8.1 附属节 + `tests/test_skill_atlas_ablate.py` 措辞钉，脚本化可选走慢车道。
2. **流程面观察清单**（不是删除提案）：7 域门指向 `RFC-20261223-02`；`validate_deferred` / `validate_backend_abi_v2` 依 RFC-02 拍板；机制申报门与 verify 预算门标已退役（`558026e`）；impact 预测/对账保留（观察窗至 2027-01-31）；coverage/requirement、审查仪器、requirement 状态机列为观察；处置三值 `观察 / 人工例外 / 补证据`。

证伪条件三条：连续两代层 3 同题 A/B 臂足迹与人工转录返工/耗时无相关（Spearman ρ<0.3，n≥6 臂对）停尺；人工例外删门后 closeout 步骤 11 归因命中即回滚；RFC-02 某域被确认要用即退出退役面。

## 事实核验（要点）

| 断言（RFC 位置） | 核验（HEAD 6618f6e） | 备注 |
|---|---|---|
| 目录 = 21 校验器 + 10 内联 = 31 机制（:17） | **不符**：HEAD = **14 校验器 + 10 内联 = 24 机制** | `scripts/atlas_check.py:60-75` VALIDATORS 14；`python3 scripts/ablate_all.py --root . --catalog-only` 实测 `{"total": 24, "validators": 14, "inline": 10}`；`shared/gates.md:96` 〔数:校验器=14〕；`CHANGELOG.md:24` 记「21→14、31→24」；7 域已由 `eadb794` 退役 |
| §2.1 非 `validate_*`/`test_*` 22 行（编排行不计）+ §2.5 18 = 40（:19-20） | **不符**：HEAD = **20 + 18 = 38** | `shared/gates.md:40-90` 共 42 行 = 11 `validate_*` + 10 `test_*` + 21 非校验/测试，减 `scripts/atlas_check.py` 编排 1 行 = 20；`558026e` 删预算门行、`6e4f1ed` 删 anchoring 行；§2.5 `:123-147` 仍 18；`flow-gate-inventory-20261223.json` 的 `source` 为 `HEAD = e905496`，仍含 anchoring/预算门共 23 条 2.1（含编排） |
| 规则文本字节 194,140 / 47,662 / 27,011 / 19,328 / 24,210（:22-23） | **3/5 不符**：HEAD `shared/gates.md` **180,950**、`shared/independent-review.md` **47,442**、`shared/closeout.md` 27,011、`shared/global-rules.md` 19,328、`SKILL.md` **24,492** | 五数只在 `0ebc93f` 全对；`eadb794`/`558026e`/`ba5aa8d` 已改三份文本 |
| 到达率：8 份去重 905 次 / 源仓 626 / 采纳仓 7 仓 279（:29-30） | **一致（快照口径）** | `reach-rate-20261223.json` runs=905、files=8；实测 8 文件合计 279 采纳仓 + 626 源仓；但 `check-events.jsonl` 为 append-only，现源仓已 643 行、8 文件合计 922 行（比快照多 17 行） |
| 7 域门每门 49 SKIP；`validate_deferred` 14 SKIP；`validate_backend_abi_v2` 14 N/A（:32-36） | **一致（采纳仓口径）** | 逐文件复算 7 域均 49 SKIP；deferred 14 SKIP；abi 14 N/A（采纳仓文件内）；源仓 626 已剔除 |
| 5 门走到未触发：`validate_adopt_facts` 79 / `validate_increment_lineage` 17 / `validate_facts` 3 / `执行串行` 144 / `消融残留` 9（:37-38） | **一致（采纳仓）** | 采纳仓 7 文件复算：79 / 17 / 3 / 144 / 9 |
| 16 门触发过（:39-40） | **不符**：采纳仓口径为 **14 门** | 16 门中 `check_repo_surface`（仓库面治理 FAIL 3 / WARN 1）与 `check_deferred_registration`（后置登记 FAIL 16）**仅源仓有行/触发**；采纳仓前者 0 行、后者 7 ok / 7 SKIP 无 FAIL；`SKILL.md:74-78` 明写数据 = 各采纳仓（含 playground） |
| attempts：7 任务 / 30 条，cause 分布、charged 11 / uncharged 19、`budget_exceeded` 0（:44-46） | **一致** | 7 个 `attempts.jsonl` 聚合 30 条；cause 计数与 charged 双轨逐条对上；但 7 任务含源仓 `TC-06` 1 条 `staged_empty`（若按采纳仓口径应单列 6 任务 / 29 条） |
| 产物面计数：reconcile 37=29/8；review 41=18/15/8；dispatch 40；impact 38；prediction 40；coverage 7；requirement 7；mech 2；anchoring 7；solution 15（:48-50） | **一致** | 本机实测：reconcile 37=29/8；review 原始 50 份、**按内容 hash 去重 41=18/15/8**；其余逐项对上；`mech-declares.md`/`anchoring-stats.json` 为已退役机制历史产物 |
| 「四护栏 / 缺双证据」（:8, :78, :82, :86, :108, :136） | **不符**：HEAD SKILL §3 = **两护栏**（保险型豁免 / 复归触发器） | `ba5aa8d` 已退役「② 双证据立案 / ③ 最小持续 2 代」；`skills/atlas-ablate/SKILL.md:10,203,221,226,232-233,258,261,306` 均为两护栏；「缺双证据」已不是护栏判据 |
| §2.2 状态：7 域门「由 RFC-20261223-02 退役批承接」（:84） | **过期**：已落刀 `eadb794` | `proposals/RFC-20261223-02-governance-domain-retirement.md:3` 状态「已落刀（2026-12-23，提交 eadb794）」；应写「已退役（RFC-02，eadb794）」 |
| §2.2 处置「每行只许三值：观察 / 人工例外 / 补证据」（:80） | **内部矛盾**：表内实际出现 `已退役`、`保留`、`依 RFC-02`、`指向 RFC-02` | 须拆「已落刀记录」与「观察项」两张表，或扩充处置枚举并逐行归一 |
| impact 行「D79 ④ 观察窗在案 / 观察窗至 2027-01-31」（:88） | **部分**：`shared/gates.md:57` D79 ④ 无日期；2027-01-31 写在 `DESIGN.md:702` D234 | 应改引 D234 作为观察窗出处；D79 ④ 只承担升 FAIL 判据 |
| `vf_fail` 定义「attempts 行数，排除 budget_exceeded 留痕行」（:69） | **部分过期**：HEAD `_support/workflow_causes.py:4-6` 已删 `budget_exceeded`/预算门；`CAUSES` 词表 `:36-85` 不含它；历史 30 条中 0 条 | 排除面应改「历史行中 `budget_exceeded` 不计」；同时历史 `mechanism_undeclared` 2 条仍会被计入，跨代 cause 词表已变 |
| `artifacts` 定义「任务目录里的产物文件种类数（… …）」（:68） | **定义未闭合**：无封闭 allowlist / 排除规则 | 实际任务目录有 `.DS_Store`、`_probe.mjs/.png`、`_probe2/3.*`、`prd.md`、`solution.md`、`impact-reconcile.skip.json`（如 `百炼/v3/.atlas/tasks/kb-personal-knowledge-fullpath-filter/`）；列表含已退役 `mech-declares.md`，且含 `attempts.jsonl`（与 `vf_fail` 同源） |
| r1 两路 Critical/Major 闭环 | 见下节 | 多数已闭环；计数/口径/状态与新增两量定义仍有缺口 |

### r1 意见闭环核验（Critical/Major）

- **A C1（B/C 删除反转报告结论）**：闭环——删除动作全部撤销，改为观察清单；但「四护栏/缺双证据」措辞过期（见 Critical）。
- **A C2（`validate_deferred` 误归堆）**：闭环——移出 A 组、按 RFC-02 改接线不删；但 §2.2 状态写「承接」未写「已落刀」。
- **A M1（`rework` 口径）**：闭环——删 `rework`，`vf_fail` 与 `SKILL.md:135-136`「不取预算扣账次数」对齐；新定义另见 M1。
- **A M2（证伪条件 1）**：**未完全闭环**——仍缺变量/单位/数据源/n 处理（见 M3）。
- **A M3（H1 token 通道）**：闭环——§2.3 被否备选给出「SKILL §5 手工转录可并行但成本高样本少」理由。
- **A M4（载体）**：闭环——SKILL §2 + runbook §8.1 + 措辞钉入改动面；但验收面缺 Tier A / 夹具同步（见 M5）。
- **A M5（A 组爆炸半径/保险型）**：闭环——指向 RFC-02。
- **A M6（预算门证据）**：闭环——`budget_exceeded` 0 条、已退役 `558026e`。
- **A M7（coverage/requirement beta.1 断层）**：部分——改为观察且注 verify 侧 WARN；7 份确为旧制（均早于 `e63cd21` 2026-12-22）。
- **A M8（D 行 QUEUE）**：部分——仅 requirement 行计划进 QUEUE；coverage / 审查仪器两行无 owner/期限/升室/出室/车道（见 M4）。
- **A M9（到达率读法）**：部分——读法已抄；但「16 门触发过」混入源仓自影门（见 M2）。
- **A M10（明确边界）**：闭环——§2.1 :74 已写「不解决流程门到达率/耗时缺口」。
- **A m1（23→22 行）**：**未闭环**——r2 写 22+18=40，HEAD 已 20+18=38。
- **A m2（车道措辞）**：部分——「报告层 / 快车道」仍非闭集表述；`research/` 不在 `proposals/README.md:52-58` 车道表；缺 Tier A。
- **A m3（R6 n=1/2 份）**：部分——n=1、2 份已修；`atlas-playground/EXPERIMENTS.md` 仍为兄弟仓相对路径。
- **A m4/m5/m7（gate_red 排除预算、steps、命名）**：闭环。
- **A m6（§4 905 与产物计数）**：部分——905 是 check 次数已写，但复算口径仍缺 cutoff/去重规则（见 M1）。
- **B C1（A 组证据底座/归堆）**：部分——49 SKIP / deferred 14 / abi N/A 已重算；HEAD 的 31/21、22+18=40 与 16 门分桶未随退役批重算。
- **B M1（B/C 动作越护栏）**：闭环——无删除动作，观察/保留/已退役。
- **B M2（`gate_red`/`rework` 不可算）**：闭环——改名 `vf_fail`、排除 `budget_exceeded`、补归档路径与台账上线注；新定义缺口见 M1。
- **B M3（四量不正交/比较面）**：部分——收敛 2 量、比较面钉层 3 A/B；但两量仍共享 `attempts.jsonl` 来源，且层 3 摘的是 `atlas_check` 机制不是流程门，A/B 无流程门处理差（见 M3）。
- **B M4（候选卡缺依赖面/保险型/仓龄）**：闭环——删除候选已撤销；观察行登记缺口见 M4。
- **B M5（数字失真）**：部分——impact 38、R6 n=1、385ms 限定已修；HEAD 字节/31/22+18 出现新漂移（见 Critical）。
- **B m1（§4.5 触发面）**：部分——仅脚本化时补 `git diff --name-only`；缺触发面 (a) 与原始输出（见 m1）。
- **B m2（兄弟仓路径）**：未闭环。
- **B m3（30 天窗）**：闭环——改无时限；但范围/动作与 SKILL §3 不一致（见 M3）。
- **B m4（artifacts 机械抬升）**：部分——注「由流程版本决定」；封闭集合/scratch/attempts 未解（见 M1）。
- **B m5（N/A 与 SKIP 并桶）**：闭环——单列 abi 14 N/A。
- **B m6（D 行无升室判据）**：部分——QUEUE 行有「owner/期限/升室/出室」占位，无具体值/车道；其他观察行未登记。

## Critical

- **C1 r2 未按 HEAD 6618f6e 重新基线，证据底座与护栏口径已过期（拍板材料失真）**。
  - **现象**：§1.1 仍写 21 校验器 / 31 机制（HEAD 14 / 24，`scripts/atlas_check.py:60-75`、`CHANGELOG.md:24`）；§1.1 仍写 22+18=40 流程门（HEAD 20+18=38，`shared/gates.md:40-90`；`558026e` 已删预算门与 anchoring 两行）；规则文本 3/5 字节数过期（gates 194,140→180,950、independent-review 47,662→47,442、SKILL 24,210→24,492）；§2.2 与 §5 仍按「四护栏/缺双证据」写（HEAD `SKILL.md:203` 为两护栏，`ba5aa8d` 已退役双证据与最小持续 2 代）；7 域门写「由 RFC-02 承接」但 RFC-02 已落刀 `eadb794`（`RFC-20261223-02:3`）。同一批过期数字还留在报告 `research/2026-12-22-ablation-full-report.md:16,220,274,293-294` 与 `~/.atlas-ablation/flow-gate-inventory-20261223.json`（`source = e905496`，仍含 anchoring/预算门行）。
  - **影响**：维护者按此拍板会拿到错误目录规模（31 vs 24）、错误流程门清点范围（40 vs 38）、已退役的护栏框架（四护栏 vs 两护栏）与已落刀域的状态；报告/清单作为「同输入同输出」证据也会与 HEAD 对不上。
  - **修改建议**：在 §1 顶部加「基线 commit = 6618f6e」并逐项重出：目录 24（14+10）、流程门 20+18=38、五份文本当前字节；§2.2/§5 全部改「两护栏」并把 7 域门状态改「已退役（RFC-02，eadb794）」；同批更新报告 §0/§9.4/§10 与 `flow-gate-inventory`（或明标「快照截至 0ebc93f，仅作历史」）；若保留旧数，必须逐处注明时点，不得与 HEAD 现状混排。

## Major

- **M1 §2.1 两量定义、数据源与排除面仍不自洽，无法稳定复算**。
  - `artifacts`（:68）：列表是「…」开放式，无封闭 allowlist 与排除规则。实际任务目录混有 `.DS_Store`、`_probe*.mjs/.png`、`prd.md`、`solution.md`、`impact-reconcile.skip.json`（见 `百炼/v3/.atlas/tasks/kb-personal-knowledge-fullpath-filter/`）；按「所有文件种类」会随 scratch 文件漂移，按「已知产物」又漏掉真实文书。且列表含 `attempts.jsonl`（与 `vf_fail` 同源，两量不再独立）与已退役 `mech-declares.md`（`558026e` 整删，仅 2 份历史产物）。
  - `vf_fail`（:69）：HEAD 已删 `budget_exceeded` 与预算门（`_support/workflow_causes.py:4-6`、`:36-85`），「排除 `budget_exceeded`」应改为历史兼容说明；历史 `mechanism_undeclared` 2 条仍在台账中会被计入（cause 词表已随 558026e 变）；未定义缺 `attempts.jsonl` 时是否记 0（`load_attempts` 返回 `([], 0)`，`:129-133`）、未定义按原始行数还是可解析行数（坏行被跳过）；数据源只写 `attempts.jsonl`，未写归档位 `.atlas/tasks/archive/YYYY-MM/<id>/attempts.jsonl`（`artifacts` 行却写了）。
  - §4（:127）「同输入同输出复算（905 为 check 次数；产物面按 §1.2 计数）」当前不成立：`check-events.jsonl` 为 append-only，快照 905 现对应文件已 922 行（源仓 643）；`review.json` 原始 50 份，41 是**按内容 hash 去重**后的结果，RFC 未写去重规则；证据 JSON 只在 `~/.atlas-ablation/`，无截止时间/文件清单入库。
  - **修改建议**：`artifacts` 钉封闭 allowlist（明确 `task.json/dispatch.md/dispatch-manifest.json/impact.json/impact-reconcile.json/impact-reconcile.skip.json/prediction-snapshot.json/coverage-matrix.md/requirement-items.md/prd.md/solution.md` 等是否计入）+ 排除 dotfile/scratch；把 `attempts.jsonl` 从 `artifacts` 移出或明示与 `vf_fail` 同源；删除 `mech-declares.md` 或标历史。`vf_fail` 写「缺文件=0、取可解析行数、含归档路径、历史 `budget_exceeded` 不计、cause 词表随版本变只读方向」。§4 写清快照截止时间 + 8 文件清单 + 去重算法（如内容 hash），或把快照 JSON 随 RFC 入库。

- **M2 到达率口径只剔了源仓 SKIP，未剔源仓 ok/WARN/FAIL，分桶仍混源仓自影门**。
  - RFC :29-30 说源仓 626「不计入」、采纳仓 279；`SKILL.md:74-78` 说数据 = 各采纳仓（含 playground）。但 :39「16 门触发过」中 `check_repo_surface`（仓库面治理 FAIL 3/WARN 1）与 `check_deferred_registration`（后置登记 FAIL 16）**只在源仓有触发**，采纳仓前者 0 行、后者 0 FAIL（7 ok/7 SKIP）；采纳仓口径实际为 **14 门**触发过。`check_deferred_registration` 的 FAIL 16 只能作「源仓 deferred 域在用」的旁证（:34-35），不能同时混进采纳仓到达率。
  - 另：attempts 7 任务含源仓 `TC-06` 1 条 `staged_empty`；若按采纳仓口径应写 6 任务 / 29 条或显式声明含源仓。
  - **修改建议**：二选一并全文一致——(a) 推荐：源仓整仓不计入到达率，分桶改 9/5/14，源仓 `仓库面治理`/`后置登记` 单列「源仓自检旁证」；(b) 若只剔 SKIP，须说明为何源仓 FAIL 可计入且不与 SKILL §1「源仓测量面无效」冲突。attempts 的源仓任务同批注明。

- **M3 证伪条件 1 仍不可操作；比较面与用途未钉清；证伪条件 2 与 SKILL §3 不一致**。
  - 条件 1（:102-103）：「足迹读数」未指定是 `artifacts` 还是 `vf_fail`（或两者多检验）；未定义单位（每任务？每臂？臂对差值？）、`耗时` 的数据源（`SKILL.md` §5 只定义 token 手工转录与既有 duration_ms/wall time，未给本尺口径）、缺失数据与 n 的处理；「连续两代 × 3 题 × 2 臂」正好 6 臂对，缺一题即 n<6 无法触发；n=6 下 ρ<0.3 的检验功效极低。更根本的是：层 3 A/B 摘的是 `atlas_check` 机制，不是流程门；流程足迹在两臂间没有处理差，若作结局量须说明预期方向，若作流程成本读数则当前比较面无处理。
  - 条件 2（:104-105）：「任何未来**人工例外**删门后」窄于 `SKILL.md:210-211`「退役后 closeout 步骤 11 归因命中已退役门 ⇒ 自动触发复活评估 + D 行登记」——正常两护栏退役也应覆盖；动作「回滚并记失败」也应与 SKILL 的「复活评估 + D 行登记」对齐或说明更严的理由。
  - **修改建议**：条件 1 预登记一个主量（如 `vf_fail` 对人工转录返工轮次，按任务/臂对给出定义）、明确 `耗时` 来源与聚合、缺失数据规则（n<6 记不可判并补一代）、把「层 3 A/B 无流程门处理差」写明；条件 2 覆盖所有退役并对齐 SKILL §3 动作（复活评估 + D 行登记；是否回滚由评估决定）。

- **M4 观察清单登记与后置三态不合规**。
  - §2.2 中 coverage/requirement 对账、审查仪器两行处置为「观察」，但无 owner / 补验期限 / 升室判据 / 出室判据 / 车道；按 AGENTS「观察项」与 `duty-review/QUEUE.md:10` 观察室协议，一行一条必须带这五项。§3 只给 requirement 状态机排了 QUEUE 行，且只写「owner / 期限 / 升室 / 出室」，缺具体值与车道；impact 行有 D234 的 2027-01-31 窗口，但引的是无日期的 D79 ④。
  - §2.1 :74「那需要给 workflow 命令加统一事件行（另案拍板）」是「现在不做、以后再做」的第四态；`_support/deferred.py:30-39` 的 `GATE_RE` 不咬「另案拍板」，机器门会静默，但按 AGENTS 后置三态硬规则应登记 `.atlas/deferred.json`（why_not_now / trigger / owner / surfaces / closeout）或改「明确不做」。「脚本化可选」也宜同口径。
  - **修改建议**：§2.2 只保留真正的观察行并逐行进 QUEUE（带五项 + 车道）；已落刀/保留项另列「历史/在案」表；impact 改引 D234；「另案拍板」登记 DEF 或明确不做。

- **M5 落地验收与车道要求缺项**。
  - 改 `skills/atlas-ablate/SKILL.md` 属快车道：`proposals/README.md:57` 要求触及 `skills/` 时附 `atlas eval host` 在 `atlas-playground` 的 Tier A 回归绿灯；§3/§4 只写「措辞钉 + 全套测试」，未列 Tier A。
  - 措辞钉：`proposals/README.md:48` 要求每个改动点正断言 + 定向变异（命中预期违规码）+ 位置断言；`tests/test_skill_atlas_ablate.py` 现有 `_v32_violations` / `_runbook_violations` 结构。若新增 `def test_` 节点，按 AGENTS 须同批更新 `tests/fixtures/platform_collected/<四轨>.json`、`tests/platform_skips.json`（含 baselines），否则四轨 CI 红；RFC 未列这三层。
  - 可选 `scripts/flow_footprint.py`：慢车道要求对应单测 + M 系列变异钉 + D156 留出（触发时）+ Tier A 装配绿灯；新脚本默认随装配，须决定加入 `scripts/pkg_digest.py:65-82` `NON_ASSEMBLED_SCRIPTS` 或补 `install.py` 自检/`golden`/地图锚；RFC 只写「测试 + 地图锚」。另 `research/` 不在 `proposals/README.md:52-58` 车道表，「报告层 / 快车道」不是闭集表述。
  - **修改建议**：§3/§4 补 Tier A、契约测试正断言+变异+位置断言、若加节点则三层夹具同步、脚本的装配/慢车道验收；明确 `research/` 的归属写法。

## Minor

- **m1 §4.5 仍未写全触发面核对**：`proposals/TEMPLATE.md:66,91` 要求非触发写「不适用 + 触发面核对（a/b）」并附原始命令输出；r2 :128 只给了「若脚本化按先例附 `git diff --name-only` 原始输出」，缺 (a)「§1 引子族锚 / ≥3 条独立审查重复 finding」核对与当前报告层路径的原始输出。建议补「(a) 无 `bugs.md` 同根归纳、无 ≥3 重复 finding；(b) 非门/校验器/契约判据改动 ⇒ 不触发」并贴核对输出。
- **m2 缺模板门类附加义务**：`proposals/TEMPLATE.md:10` 要求非门类 RFC 写「决议记录：不适用（非门类）」；RFC 全文无此句。建议在档位声明或 §2.4 补一行。
- **m3 R6 引文仍用兄弟仓相对路径**：:24 `atlas-playground/EXPERIMENTS.md` 在兄弟仓 `/Users/sunwenzhe/Desktop/atlas-playground/`，仓内无此文件；「读取率只作需求证据，不作摘除授权」原句实际在 `research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md:18,41`。建议注明兄弟仓并改引决策记录。
- **m4 §2.2「同上」误指**：coverage 行与审查仪器行的「同上」把 impact 行的「非自证；D79 ④ 观察窗在案」套过去，但 D79 是 impact_reconcile 专属；两行应写各自判据（或「—」）。另 7 域行「每门 49 SKIP（采纳仓 279 次）」中 49×7=343 与总 279 不同（一次 check 含多行），建议写「每门 49 次 SKIP；采纳仓总 279 次 check」。
- **m5 报告/清点清单与 HEAD 脱节**：`research/2026-12-22-ablation-full-report.md:16,220,274,293-294,328` 仍为 31/21/22/40/四护栏；`flow-gate-inventory-20261223.json` 的 `source` 为 `e905496` 且含 anchoring/预算门。C1 修数时同批更新或明确标快照。
- **m6 attempts 源仓任务未声明**：7 任务 / 30 条含源仓 `TC-06`（1 条 `staged_empty`）；建议注明「含源仓 1 条，采纳仓 6 任务 / 29 条」或剔除后重算。

## 可逆性 / 验收

- **回滚与兜底**：本 RFC 无门/校验器/契约删除、无数据写入、无资产兼容变更；SKILL/runbook/报告/测试文本可 `git revert` + 重装回滚；可选 `scripts/flow_footprint.py` 纯读、可删。唯一需防的是脚本默认随装配导致 golden/清单漂移——落刀前先定 `NON_ASSEMBLED_SCRIPTS` 或补 install/golden。
- **验收闭环（当前未闭合）**：§4「同输入同输出复算」目前因快照漂移（905 vs 922）、review 去重（50 vs 41）、artifacts 无 allowlist 而不成立。修后验收建议：`python3 scripts/ablate_all.py --root . --catalog-only` 得 24（14+10）；脚本复算 gates §2.1 非校验/测试 20 + §2.5 18 = 38；按固定截止时间 + 8 文件清单 + 内容 hash 去重复算 905/279/49/14/14；层 3 同题 A/B 各臂出 2 列足迹表（无层 3 跑则显式记「未跑/N/A」，不写空）；文本改动跑 `tests/test_skill_atlas_ablate.py` + 全量 `pytest tests/` + `python3 scripts/atlas_check.py --fast` + `atlas eval host` Tier A（atlas-playground）；脚本化另跑单测/fail-soft/地图锚/装配验收。

## 建议与总体判断

1. **先重基线，再谈拍板**：把 §1.1/§1.2/§2.2/§5 与报告 §0/§9/§10、清点清单统一到 HEAD 6618f6e（24/14、20+18=38、当前字节、两护栏、已落刀状态），并在文首写明基线 commit。
2. **两量可复算化**：`artifacts` 给封闭 allowlist + 排除规则 + 剔除 `attempts.jsonl`/退役产物；`vf_fail` 定义缺文件=0、可解析行、归档路径、历史 `budget_exceeded`/cause 词表变更说明；§4 写清快照截止/去重/文件清单（或入库）。
3. **到达率口径二选一**：源仓整仓不计入（推荐）→ 触发 14 门；源仓自影门单列旁证；attempts 源仓任务声明。
4. **证伪条件可判化**：预登记主量/单位/耗时来源/n 规则；条件 2 覆盖所有退役并改「复活评估 + D 行登记」；说明层 3 A/B 无流程门处理差。
5. **观察项按协议登记**：QUEUE 逐行五项 + 车道；「另案拍板」登记 DEF 或明确不做。
6. **验收面补齐**：Tier A、契约测试正断言+变异+位置断言、三层夹具同步、脚本慢车道/装配要求、§4.5 (a)/(b) 原始输出、非门类决议记录行。

**总体判断**：修后通过。r2 的「只量不删、两量收敛、观察不删除」骨架成立，可逆性无虞；但当前证据底座与护栏口径停留在 `0ebc93f`，两量定义与到达率口径仍有可复算/自洽缺口，须按上述 C1/M1–M5 修补后再呈维护者拍板。0 删除动作，不阻断后续讨论；在 C1 与 M1–M3 修完前，不建议以本稿作为最终拍板材料。
