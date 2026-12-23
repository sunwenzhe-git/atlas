# RFC-20261223-01 · 流程面消融一期：流程足迹量尺 + 流程面观察清单（r3）

- **状态**：**已落刀（2026-12-23，提交 `15e54a3`）**（r3 按 r1 双评 + r2 A/B 双复核修订；两轮复评均「修后通过」）
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **事实基线**：`HEAD = 6618f6e`（r3 修订基线；下文的证据测量时点为 2026-12-23 早批，已注明）
- **依据**：`research/2026-12-22-ablation-full-report.md` §9/§10（含 2026-12-23 口径更正与 r3 同批修订）；`skills/atlas-ablate/SKILL.md` §2/§3；`shared/gates.md`；`proposals/RFC-20261223-03-gate-admission-and-sunset-discipline.md`
- **双评与复核留痕**：r1 A 路 `proposals/REVIEW-20261223-01-a-process-footprint-and-self-cert-gates.md`（修后通过，2 Critical + 10 Major + 7 Minor）／B 路 `proposals/REVIEW-20261223-01-b-process-footprint-and-self-cert-gates.md`（修后通过，1 Critical + 5 Major + 6 Minor）；r2 A 路 `proposals/REVIEW-20261223-01-a-r2-process-footprint-and-self-cert-gates.md`（修后通过，0 Critical + 8 Major + 7 Minor）／B 路 `proposals/REVIEW-20261223-01-b-r2-process-footprint-and-self-cert-gates.md`（修后通过，1 Critical + 5 Major + 6 Minor）
- **同日落刀状态（本 RFC 不重开）**：`RFC-20261223-02` 治理 7 域整链退役已落刀 `eadb794`；`validate_deferred` 并入源仓「后置登记」门接线 `5385644`；`validate_backend_abi_v2` 留一代观察（RFC-02 拍板）；`RFC-20261223-03` 已落刀 `c26aa43`；2026-12-23 退役批 `558026e` 删 verify 尝试预算门与机制文档机器面并清 anchoring 残留（anchoring-stats 测量面已由 `6e4f1ed` 退役）
- **档位声明**：只提「流程足迹量尺（极简版）」与「流程面观察清单」；**不含任何门 / 校验器 / 契约的删除或修改动作**；观察项不满足现行 **两护栏**（`skills/atlas-ablate/SKILL.md` §3：保险型豁免 / 复归触发器），不进自动减法清单。**决议记录：不适用（非门类）**
- **拟走车道**：`快车道：skills/提示面`（`skills/atlas-ablate/SKILL.md` + `research/...runbook.md` 口径 + 措辞钉）；`research/` 报告层不在三车道闭集内，按 `RFC-20261223-03` 先例随同批；**明确不做**：本 RFC 不写 `scripts/flow_footprint.py`，不改任何代码/脚本

---

## 1. 现象与取证

### 1.1 病灶：消融测试测不到流程面（HEAD 6618f6e 口径）

1. **目录只覆盖 `atlas_check` 行**：`scripts/ablate_all.py` 的当前目录 = **14 校验器 + 10 内联行 = 24 机制**
   （`python3 scripts/ablate_all.py --root . --catalog-only` → `{"total": 24, "validators": 14, "inline": 10}`；
   `eadb794` 退役 7 域后；12-22 测量时点为 21+10=31）。层 1 的「成本」= 每行 `duration_ms`
   （本代采纳仓整轮 Σ 中位 **385 ms**，playground 单宿主读数，不跨环境比）。
2. **流程门不在目录**：`shared/gates.md` 非 `atlas_check` 行——当前 §2.1 非 `validate_*`/`test_*` 的 **20 行**
   （`scripts/atlas_check.py` 编排 1 行不计；`6e4f1ed`/`558026e` 删除 anchoring/预算门两行后；早批为 22）
   + §2.5 流程门 **18 行** = **38 行**；既不进消融目录，也不写 `check-events.jsonl`——没有到达率、没有耗时。
3. **规则文本**（HEAD 字节）：`shared/gates.md` 180,950、`shared/independent-review.md` 47,442、
   `shared/closeout.md` 27,011、`shared/global-rules.md` 19,328、`skills/atlas-ablate/SKILL.md` 24,492。
   注：R6 实测在兄弟仓 `/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md:157-163`，是**单任务 n=1**
   （读了 2 份装配文本）；「读取率只作需求证据，不作摘除授权」原句见
   `research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md:18,41`——只作旁证，不据此推结论。

### 1.2 客观证据（测量时点 2026-12-23 早批；口径按 SKILL §2：源仓不装 validators 的 SKIP 不计入）

> **快照口径**：`~/.atlas-ablation/reach-rate-20261223.json` 采集于 2026-12-23T09:13:14（`snapshot_at`；8 份去重文件清单见 `files`）。`check-events.jsonl` 为 append-only，源仓文件在快照后仍追加；**采纳仓 7 文件共 279 行不变**。下列采纳仓读数取该 JSON 的 `adopter_only` 聚合；`9/5/16` 旧全量口径只作对照。

**到达率**：快照 8 份 `check-events.jsonl` 共 905 次 check（2026-10-23 → 12-23）；其中源仓 626 次
（源仓无 `.atlas/validators/`，校验器恒 SKIP，**不计入**）→ **采纳仓 7 仓 279 次**。

- **7 个域门**（incident / docs_governance / runtime_topology / contracts / receipt / calibration / migration）：
  **每门 49 次 SKIP**（历史测量时点；这 7 门已随 RFC-02 `eadb794` 整链退役，本 RFC 不重开）。
- `validate_deferred`：**14 次 SKIP**（该域在源仓**在用**：`.atlas/deferred.json` 在场、后置三态是 AGENTS.md
  硬规则、`check_deferred_registration` 窗内 FAIL 16——**不属「未启用域」**；接线已落 `5385644`，不删）。
- `validate_backend_abi_v2`：**14 次 N/A**（真跑过、自报无前置；非恒 SKIP），仓龄 <1 月（2026-12-07）；RFC-02 拍板留一代观察。
- **5 门走到未触发**：`validate_adopt_facts` ok 79、`validate_increment_lineage` ok 17、`validate_facts` ok 3
  （改名 #103 后短窗）、`执行串行` ok 144、`消融残留` ok 9。
- **14 门触发过**（采纳仓口径，剔除源仓自影 2 门）：`validate_structure` WARN 217 / FAIL 3、`validate_e2e_index`
  WARN 99 / FAIL 6、`validate_task_card` WARN 23 / FAIL 37、`validate_testids` WARN 44 / FAIL 15 等；
  **源仓自影 2 门另列旁证、不计入采纳仓到达率**：`check_repo_surface`（源仓 FAIL 3 / WARN 1）、
  `check_deferred_registration`（源仓 FAIL 16；采纳仓 ok 7 / SKIP 7 无触发，仅作源仓 deferred 域在用旁证）。
- **读法限制（照抄 SKILL §2）**：到达率只作读法与假设、不作判据；「从未走到」多为该能力域前置从未启用
  （或装配未带此门），不等于模型不犯错了；「走到未触发」才挂 §4 过时拦截假设。

**流程门红（历史快照；含源仓 1 条）**：`attempts.jsonl` 7 任务 / 30 条，其中源仓 `TC-06` 1 条 `staged_empty`
（采纳仓口径 **6 任务 / 29 条**）：`no_review_report` 11、`freshness_fail` 7、`bug_backflow_pending` 6、
`mechanism_undeclared` 2（**已随 `558026e` 退役**）、`scope_stale` 2、`staged_empty` 2；
charged 11 / uncharged 19；**`budget_exceeded` 0 条**（**已随 `558026e` 退役**）。30 条 cause 全为流程/前置/文书类（非产品缺陷）。

**产物面（历史快照）**：`impact-reconcile.json` 37（ok 29 / warn 8）、`review.json` 原始 50 份、**按内容 hash 去重 41**
（PASS 18 / WARN 15 / FAIL 8）、`dispatch-manifest.json` 40、`impact.json` 38、`prediction-snapshot.json` 40、
`coverage-matrix.md` 7、`requirement-items.md` 7、`mech-declares.md` 2（历史产物；`558026e` 已删申报面）、
`anchoring-stats.json` 7（历史产物；`6e4f1ed` 已退役）、`atlas.solution.yaml` 15。

### 1.3 两条假设（不作判据）

- **H1（成本误位）**：层 1 量毫秒级门耗时，真正大头（模型读规则 / 填文书 / 反复 verify 的 token 与注意力）
  没被量。
- **H2（自证税）**：部分流程门的红只证明「文书 / 前置没走完」，不等于产品质量缺陷。

---

## 2. 决策与权衡

### 2.1 核心定案：只落「流程足迹」极简量尺（不改门、不删门）

**第一代只出 2 个能从现有产物稳定算出的量**（零新遥测、零 token 采集、零 LLM 判官）：

| 量 | 定义 | 数据源 | 边界（照抄读法） |
|---|---|---|---|
| `artifacts` | 任务目录（含归档位）内**固定白名单**的产物文件**种类数**（每种至多 1；活跃 `.atlas/tasks/<id>/` 与归档 `.atlas/tasks/archive/YYYY-MM/<id>/` 合并计）：`task.json`、`prd.md`、`dispatch.md`、`dispatch-manifest.json`、`impact.json`、`impact-reconcile.json`、`impact-reconcile.skip.json`、`prediction-snapshot.json`、`coverage-matrix.md`、`requirement-items.md`、`solution.md`、`deferred.md`。**排除**：dotfile（`.DS_Store` / `.gitkeep`）、`_probe*`、自由 scratch、`attempts.jsonl`（另由 `vf_fail` 量）、已退役 `mech-declares.md`；白名单之外的新文件不自动计入（改动白名单须改本 RFC 口径） | `.atlas/tasks/<id>/**` 与归档 `.atlas/tasks/archive/YYYY-MM/<id>/**` | 只在显式改白名单时变；跨代只读方向，不与任务规模强行相关 |
| `vf_fail` | `attempts.jsonl` **可解析行数**（`load_attempts` 跳过坏行；缺文件 = 0）：活跃 `.atlas/tasks/<id>/attempts.jsonl` 与归档 `.atlas/tasks/archive/YYYY-MM/<id>/attempts.jsonl` 合并读；只覆盖 verify/finish 失败路径写入行；历史 `budget_exceeded` 0 条（已退役，若出现不计）；历史 `mechanism_undeclared` 2 条仍按行计入（cause 词表随版本变化，跨代只作方向读数） | 活跃/归档 `attempts.jsonl`（`load_attempts` 口径） | 不含 plan/dispatch/archive 等失败；台账 2026-11-22 上线、旧卡零回填；**≠返工轮次**（返工轮次仍按 SKILL §5 人工转录口径） |

- **用法**：只在**层 3 同题 A/B 两臂**（同题、同装配、同宿主）对照出表；代际只作方向性读数
  （同代同宿主/同装配分层，不跨环境比绝对）。**当前层 3 A/B 臂只替换 `atlas_check` 机制，流程门在两臂无处理差**
  ⇒ 足迹表只作描述性流程成本读数，不作因果归因。不造 `rework`/`steps` 等无源量；不设硬阈值门。
- **先量不删**：观察清单（2.2）不作为删除提案。
- **明确边界 / 明确不做**：本尺**不解决**「流程门到达率 / 耗时」缺口；本 RFC **明确不做**流程门统一事件行、**明确不做**脚本化（`scripts/flow_footprint.py` 不在本 RFC；代码/脚本零改动）。
- **载体**：`skills/atlas-ablate/SKILL.md` §2 增「流程足迹」段 + `research/...runbook.md` §8.1 附属节列表 +
  `tests/test_skill_atlas_ablate.py` 措辞钉（正断言 + 定向变异 + 位置断言，见 §3/§4）。

### 2.2 流程面观察清单（**不是删除提案**；两护栏缺一不立案）

> 本清单只作观察登记，**不进自动减法清单、不含任何删除动作**；不满足两护栏（保险型豁免 / 复归触发器），
> 处置只许三值：`观察` / `人工例外（runbook §8.2 留痕）` / `补证据`。本表不作为删减拍板材料；升室时再按两护栏补保险型 / 仓龄 / 依赖面。

**表 A · 已落刀 / 保留（非观察项，仅状态回填；本 RFC 不重开）**

| 线索（现象） | 证据（测量时点） | 现状（HEAD 6618f6e） | 处置 |
|---|---|---|---|
| 7 域门（incident / docs_governance / runtime_topology / contracts / receipt / calibration / migration） | 每门 49 SKIP（采纳仓 279 次 check 内） | **已随 RFC-02 整链退役 `eadb794`** | 已处置，不重开 |
| `validate_deferred` | 采纳仓 14 SKIP；源仓 `.atlas/deferred.json` 在场、`check_deferred_registration` FAIL 16 | **接线已落 `5385644`**（同源 validate 并入源仓「后置登记」门） | 不删改接线（依 RFC-02） |
| `validate_backend_abi_v2` | 14 N/A（真跑过无前置；仓龄 <1 月） | RFC-02 拍板留一代观察 | 依 RFC-02，不另立行 |
| 机制文档机器面（含 `mechanism_undeclared` / `mechanism_paths_invalid` 判决门、WARN 族、`mech-declares.md` 申报面） | attempts 2 条（charged，历史） | **已退役 `558026e`**（整删机器面） | 已处置 |
| verify 尝试预算门（含 `budget_exceeded` / `verify_attempts_tier` 档位链） | `budget_exceeded` 0 条；charged 11 条为扣账面（历史） | **已退役 `558026e`**（阻断/档位删；`attempts.jsonl` 记账保留） | 已处置 |
| anchoring-stats 行级锚定测量面 | 7 份历史产物 | **已退役 `6e4f1ed`**；残留已清 `558026e` | 已处置 |
| impact 预测 / 对账 | reconcile 37：ok 29 / warn 8（历史） | **保留**（非自证：输入是机械事实 `git diff`、有 warn 实证；观察窗判据按 D79 ④「裁决日起连续 3 单漏报 miss=0 且无同文件重复漏报」，无固定到期日） | 保留 |

**表 B · 观察清单（落刀时按行登记 `duty-review/QUEUE.md`，经 `scripts/atlas_ledger.py append`）**

| 线索（现象） | 证据（测量时点） | 两护栏现状 | owner | 补验期限 | 升室判据 | 出室判据 | 车道 |
|---|---|---|---|---|---|---|---|
| coverage / requirement 对账（verify 侧 WARN） | `coverage-matrix.md` 7 / `requirement-items.md` 7（旧制产物；verify 侧对账现为 WARN 面） | 不满足（无成本份额 / A/B 证据） | 维护者 | 2027-06-30 | 出现真实漏报导致放行，或出现 ≥1 起「覆盖缺口应拦未拦」实例 ⇒ 按 DR2 起决策行 | 连续两代无新证据且对账保持 WARN ⇒ 归档 | `【慢车道：契约/门禁面】` |
| 审查仪器（`review.json` 形态 / 审查封口 / 派工绑定） | `review.json` 41 去重（PASS 18 / WARN 15 / FAIL 8；原始 50 份）；`review_scope` 封口是独立审查完整性前提（不属「外围」） | 不满足（无成本份额 / A/B 证据） | 维护者 | 2027-06-30 | 出现 ≥1 起「少审 / 改稿后未审 / 派工绑定失效」漏单实例 ⇒ 按 DR2 议升档或加固 | 连续两代无该类实例且既有封口 / 派工绑定无回归 ⇒ 归档 | `【慢车道：契约/门禁面】` |
| requirement 四列表 + 状态机（0.7.0-beta.1 新上） | 无使用数据（items 7 份来自旧制） | 不满足（无成本份额 / A/B 证据） | 维护者 | 2027-06-30 | 新制 `requirement-items.md` 出现真实使用数据，或状态门红 / 漏单 ⇒ 按 DR2 起决策行 | 连续两代零使用且无升室信号 ⇒ 归档 | `【慢车道：契约/门禁面】` |

> **2026-12-23 状态注记**：子 agent 只读评估 4 个自证型流程门 → 3 删 1 留——删 verify 尝试预算门（阻断/档位；`attempts.jsonl` 记账保留）、整删机制文档机器面（触及申报判决门 + WARN 族 + `mech-declares.md` 申报面）、清 anchoring-stats 残留；**保留 impact 预测/对账**（非自证）。落刀 `558026e`（2026-12-23 退役批）。

### 2.3 最强反方与证伪条件

- **最强反方**：样本 n=7 任务、单机、跨装配版本混算；「未走到」多为未启用 / 装配未带门，不是模型变强；
  流程足迹同样是人为代理量、没有外部效度；证据不齐就动流程门违反保守原则。
- **回应**：本 RFC 只落尺、列观察，不删；删除只能走人工例外或补证据；两护栏缺一不立案。
- **证伪条件（可判）**：
  1. **本尺代理效度（描述性非因果）**：取连续两代层 3 同题 A/B 臂（当前臂只换 `atlas_check` 机制、流程门无处理差 ⇒ 只作同题同装配两臂的描述性对照，不作因果归因）。预登记主量 = `vf_fail`（每臂可解析行数）；参照量 = 同臂 SKILL §5 人工转录返工轮次（报告表落盘；`耗时` 无稳定采集源，不作判据）。两代合计 **≥6 个臂对**且其中 **≥4 个方向可判**时：若反向臂对 ≥ 可判臂对的 **3/4** ⇒ **停用本尺**（回退 SKILL §2 流程足迹段并记 D 行）；不足 6 臂对或可判 <4 ⇒ 记「不可判」（下代累计，不触发停尺、不宣称有效）；`vf_fail` 全 0 或并列一律记不可判（不计入可判臂对）。
  2. **复归触发**：任何门退役后（含两护栏退役与人工例外），closeout 步骤 11 归因命中「本该由已退役的门接住」⇒ 按 SKILL §3 复归触发器自动触发复活评估并记 D 行（无时限；不预设回滚，复活与否由评估结论决定）。
  3. 维护者确认要用 RFC-02 的某域 ⇒ 该域退出退役面（RFC-02 内部处置）。
- **被否备选**：只出观察清单不立尺（无法比较）；用 SKILL §5 手工转录 token 直测（可并行，但成本高样本少，
  本尺作低成本代理）；立即删门（证据不齐，两护栏不可立案）。

### 2.4 代价与兼容

- 本 RFC 不动任何门、不改判据、不动 `validators/` `_support/` `shared/` 与 `scripts/`；代码零改动（明确不做脚本化）。
- 落 SKILL/runbook 文本（`快车道：skills/提示面`）须同批：
  - `atlas eval host`（`atlas-playground`，`--host-ref HEAD`）Tier A 回归绿灯；
  - `tests/test_skill_atlas_ablate.py` 每个改动点正断言 + 定向变异（删关键句必红并命中预期违规码）+ 位置断言；若新增 `def test_` 节点，同批更新 `tests/fixtures/platform_collected/<四轨>.json`、`tests/platform_skips.json`（collected + accepted_skips + baselines）与 `shared/gates.md` 用例数占位；
  - 安装器 golden 8 场景重录（`proposals/RFC-20261103-04-installer-golden/`；改 SKILL 即改装配载荷）；
  - 全量 `pytest tests/` + `python3 scripts/atlas_check.py --fast`；`research/` 报告与 runbook 随同批；QUEUE 行经 `scripts/atlas_ledger.py append` 写。

---

## 3. 改动面清单（若拍板落）

- [ ] `skills/atlas-ablate/SKILL.md` §2 增「流程足迹」段（两量定义 + 白名单 + 排除面 + 读法边界）+ `research/...runbook.md` §8.1 附属节列表
- [ ] `tests/test_skill_atlas_ablate.py` 措辞钉：每个改动点正断言 + 定向变异（删关键句必红、命中预期违规码）+ 位置断言；若新增 `def test_` 节点，同步四轨 `platform_collected` / `platform_skips.json` baselines / `shared/gates.md` 用例数占位
- [ ] `atlas eval host`（`atlas-playground`）Tier A 绿灯；安装器 golden 重录 8/8；全量测试 + `atlas_check --fast`
- [ ] `duty-review/QUEUE.md`：表 B 三条观察行（owner / 补验期限 / 升室判据 / 出室判据 / 车道齐，经 `scripts/atlas_ledger.py append`）
- [ ] 报告层：每代报告新增「流程足迹」表（2 列 `artifacts` / `vf_fail`，只在层 3 同题 A/B 臂内；无层 3 跑则显式记 N/A）
- [ ] 同批更正（本轮已做，落刀时随同批提交）：`research/2026-12-22-ablation-full-report.md` 口径更正；`reach-rate-20261223.json` 补 `adopter_only` / `snapshot_at`；`flow-gate-inventory-20261223.json` 更新至 HEAD 6618f6e（旧快照另存 `...-e905496.json`）；`DESIGN.md` D234 去掉无出处的 `2027-01-31`
- [ ] **不列**：门 / 校验器 / 契约的删除或修改；脚本 `scripts/flow_footprint.py`（明确不做）

## 4. 验证与测试

- **复算命令（事实基线 HEAD 6618f6e）**：
  - `python3 scripts/ablate_all.py --root . --catalog-only` → `{"total": 24, "validators": 14, "inline": 10}`；
  - `shared/gates.md`：§2.1 非 `validate_*`/`test_*` **20 行**（编排 1 行不计）+ §2.5 **18 行** = **38 行**（与 `~/.atlas-ablation/flow-gate-inventory-20261223.json` 同源）；
  - 到达率：`~/.atlas-ablation/reach-rate-20261223.json` 的 `adopter_only`（279 runs；7 文件；`buckets_excl_source_only` = 9 never / 5 reached-no-fire / 14 fired；`counts` 含 per-mechanism 计数；`snapshot_at = 2026-12-23T09:13:14`）。快照为 append-only 文件的时点读数；采纳仓 7 文件可独立复算，源仓文件快照后追加不影响；
  - 产物面 / attempts：`~/.atlas-ablation/flow-gate-observations-20261223.json`；`review.json` 50 原始 → 41 去重（内容 hash 去重）。
- 文本改动：`pytest tests/test_skill_atlas_ablate.py` + 全量 `pytest tests/` + `python3 scripts/atlas_check.py --fast`；`atlas eval host`（`atlas-playground`）Tier A 绿灯；安装器 golden `--check` 8/8。
- 4.5 留出验证：**不适用**——非门 / 非校验器判据改动、无 DR4 路径族；触发面核对：(a) 无 `bugs.md` 同根归纳 / 无 ≥3 条独立审查重复 finding；(b) 不改门 / 校验器 / 契约判据。落刀时附 `git diff --name-only` 原始输出。
- 决议记录：不适用（非门类）。

## 5. 评审记录（r1 → r2 → r3 处置）

- **r1 双评**均判「修后通过」；r2 已修：到达率剔除源仓 626 次污染；7 域门指向 RFC-02、`validate_deferred`/`validate_backend_abi_v2` 按 RFC-02 不重开；B/C 删除候选撤销降为观察清单；量尺收敛 2 量（删 `rework`/`steps`，`gate_red` 改名 `vf_fail`）；补载体与证伪条件；R6 注 n=1/2 份；`review_scope` 非「外围」。
- **r2 双复核**均判「修后通过」（A：0 Critical + 8 Major + 7 Minor；B：1 Critical + 5 Major + 6 Minor）；r3 处置：
  - **计数/字节重算（A M1 / B C1）**：基线固定 `HEAD 6618f6e`；目录 14+10=24（原 31）、流程门 20+18=38（原 40）、五份文本字节改 HEAD 值；报告加口径更正框并修 §0/§9/§10/§11；`flow-gate-inventory` 更新至 HEAD（旧快照另存）；清点清单同步。
  - **两护栏术语（A M2 / B C1）**：全文「四护栏 / 缺双证据」改「两护栏 / 证据缺口」；观察表列改为两护栏现状。
  - **落刀状态回填（A M3 / B C1）**：7 域 `eadb794`、deferred 接线 `5385644`、机制/预算 `558026e`、anchoring `6e4f1ed` 逐项标已退役/已落刀；表 A/表 B 拆开，消除处置三值矛盾。
  - **证据可复算（A M4 / B M1/B M2）**：`reach-rate-20261223.json` 补 `snapshot_at` + `adopter_only` + `buckets_excl_source_only`；达率改采纳仓口径（14 门触发；源仓自影 2 门单列旁证；attempts 注明源仓 `TC-06` 1 条）；报告 §9 表与 §9.1 更正段重写、修 §9.4「无 `.atlas/deferred.json`」假陈述；`review.json` 注明内容 hash 去重（50→41）；§4 给复算命令与期望输出。
  - **两量定义（A M8 / B M1）**：`artifacts` 改固定白名单 + 显式排除 dotfile/`_probe*`/scratch/`attempts.jsonl`/退役 `mech-declares.md`；`vf_fail` 明确缺文件=0、可解析行数、活跃+归档路径、历史 `budget_exceeded` 不计、`mechanism_undeclared` 历史行按行计、cause 词表随版本变只读方向。
  - **证伪条件（A M5 / B M3）**：条件 1 改臂对方向一致率（≥6 臂对且 ≥4 可判；反向 ≥3/4 停尺；不足/tie/全 0 记不可判），删除「耗时」判据并写明当前 A/B 臂无流程门处理差；条件 2 改为覆盖所有退役并对齐 SKILL §3「复活评估 + D 行登记」；条件 3 保留。
  - **日期/引文（A M6 / B m3/m4）**：impact 观察窗改引 D79 ④ 判据（无日期）；同批修 `DESIGN.md` D234、报告 §11、runbook §13；R6 标兄弟仓路径并引决策记录；移除「同上」交叉误指；观察表新增 owner/补验期限/升室/出室/车道；明确「本表不作删减拍板材料；升室再补保险型/仓龄/依赖面」。
  - **后置三态与登记（A M7 / B M4）**：`scripts/flow_footprint.py` 与流程门统一事件行改**明确不做**（不是延期承诺）；表 B 三条观察行给全五项 + 车道，落刀时经 `atlas_ledger.py append` 写 QUEUE。
  - **连带验收面（A M7 / B M5）**：§2.4/§3/§4 补 `atlas eval host` Tier A、skill 契约测试正断言+定向变异+位置断言、若新增节点三层夹具同步、安装器 golden 8/8、`research/` 车道归属；补「决议记录：不适用（非门类）」；§4.5 补 (a)/(b) 与落刀原始输出。

**落刀记录（2026-12-23）**：提交 `15e54a3`（8 文件 +77/−9）：`skills/atlas-ablate/SKILL.md` §2「流程足迹」段 + runbook §8.1 ⑦ + `tests/test_skill_atlas_ablate.py` 正断言/定向变异/位置断言 + QUEUE 观察室三条观察行（经 `atlas_ledger.py append`）+ installer golden 重录 8/8。验收：全量 `3149 passed / 10 skipped / 0 failed`；`atlas_check --fast` OK；`atlas eval host`（atlas-playground，`--host-ref HEAD`）`pass2pass=3 pass2fail=0 new_red=0 gate_green 12→12`（既有 playground 两条 eval-case 漂移 `PG-WORKFLOW-PLAN` / `PG-METRICS-CLI` 未变）。回滚：`git revert 15e54a3`。
