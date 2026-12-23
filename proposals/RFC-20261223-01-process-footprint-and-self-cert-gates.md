# RFC-20261223-01 · 流程面消融一期：流程足迹量尺 + 流程面观察清单（r2）

- **状态**：草案 r2（按 A/B 双评修订；未再送评）——待维护者拍板
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **依据**：`research/2026-12-22-ablation-full-report.md` §9（到达率，含 2026-12-23 口径更正）/ §10（流程门清点）；`skills/atlas-ablate/SKILL.md` v3.2
- **双评留痕**：r1 A 路 `proposals/REVIEW-20261223-01-a-process-footprint-and-self-cert-gates.md`（修后通过，2 Critical + 10 Major + 7 Minor）／B 路 `proposals/REVIEW-20261223-01-b-process-footprint-and-self-cert-gates.md`（修后通过，1 Critical + 5 Major + 6 Minor）
- **同日关联**：`RFC-20261223-02`（治理能力 7 域退役）已承接 §9 的 7 个未启用域门；`validate_deferred`（不删、改接线）与 `validate_backend_abi_v2`（留一代观察）按 RFC-02 已拍板结论，**本 RFC 不重开**
- **档位声明**：只提「流程足迹量尺（极简版）」与「流程面观察清单」；**不含任何删除动作**；观察项不满足 §3 四护栏，不进自动减法清单
- **拟走车道**：报告层 / 快车道（SKILL + runbook 口径同步）；脚本化可选走慢车道

---

## 1. 现象与取证

### 1.1 病灶：消融测试测不到流程面

1. **目录只覆盖 `atlas_check` 行**：`scripts/ablate_all.py` 的目录 = 21 校验器 + 10 内联行 = **31 机制**；
   层 1 的「成本」= 每行 `duration_ms`（本代采纳仓整轮 Σ 中位 **385 ms**，playground 单宿主读数，不跨环境比）。
2. **流程门不在目录**：`shared/gates.md` 非 `atlas_check` 行——§2.1 非 `validate_*`/`test_*` 的 **22** 行
   （`scripts/atlas_check.py` 编排行不计）+ §2.5 流程门 **18** 行 = **40** 行；既不进消融目录，也不写
   `check-events.jsonl`——没有到达率、没有耗时。
3. **规则文本**（字节）：`shared/gates.md` 194,140、`shared/independent-review.md` 47,662、
   `shared/closeout.md` 27,011、`shared/global-rules.md` 19,328、`skills/atlas-ablate/SKILL.md` 24,210。
   注：`atlas-playground/EXPERIMENTS.md` R6 是**单任务 n=1** 实测（读了 2 份装配文本），且该决策的原文写明
   「读取率只作需求证据，不作摘除授权」——只作旁证，不据此推结论。

### 1.2 客观证据（**口径已按 2026-12-23 SKILL §2 修正：源仓不装 validators 的 SKIP 不计入**）

**到达率**：去重 8 份 `check-events.jsonl` 共 905 次 check（2026-10-23 → 12-23）；其中源仓 626 次
（源仓无 `.atlas/validators/`，21 校验器恒 SKIP，**不计入**）→ **采纳仓 7 仓 279 次**。

- **7 个域门**（incident / docs_governance / runtime_topology / contracts / receipt / calibration / migration）：
  **每门 49 次 SKIP**（仅 playground 32 + 百炼/v3 17 带这些 validator；其余 5 个采纳仓装配旧、无此门）。
- `validate_deferred`：**14 次 SKIP**（该域在源仓**在用**：`.atlas/deferred.json` 在场、后置三态是 AGENTS.md
  硬规则、`check_deferred_registration` 窗内 FAIL 16——**不属「未启用域」**，见 RFC-02）。
- `validate_backend_abi_v2`：**14 次 N/A**（真跑过、自报无前置；非恒 SKIP），仓龄 <1 月（2026-12-07）。
- **5 门走到未触发**：`validate_adopt_facts` ok 79、`validate_increment_lineage` ok 17、`validate_facts` ok 3
  （改名 #103 后短窗）、`执行串行` ok 144、`消融残留` ok 9。
- **16 门触发过**：`validate_structure` WARN 217 / FAIL 3、`validate_task_card` WARN 23 / FAIL 37、
  `validate_e2e_index` WARN 99 / FAIL 6、`validate_testids` WARN 44 / FAIL 15 等。
- **读法限制（照抄 SKILL §2）**：到达率只作读法与假设、不作判据；「从未走到」多为该能力域前置从未启用
  （或装配未带此门），不等于模型不犯错了；「走到未触发」才挂 §4 过时拦截假设。

**流程门红**（`attempts.jsonl` 7 任务 / 30 条）：`no_review_report` 11、`freshness_fail` 7、
`bug_backflow_pending` 6、`mechanism_undeclared` 2、`scope_stale` 2、`staged_empty` 2；
charged 11 / uncharged 19；**`budget_exceeded` 0 条**（预算门样本内从未拦停）。30 条均非产品缺陷。

**产物面**：`impact-reconcile.json` 37（ok 29 / warn 8）、`review.json` 41 去重（PASS 18 / WARN 15 / FAIL 8）、
`dispatch-manifest.json` 40、`impact.json` 38、`prediction-snapshot.json` 40、`coverage-matrix.md` 7、
`requirement-items.md` 7、`mech-declares.md` 2、`anchoring-stats.json` 7、`atlas.solution.yaml` 15。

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
| `artifacts` | 任务目录里的产物文件**种类数**（task.json / dispatch.md / dispatch-manifest.json / impact.json / impact-reconcile.json / prediction-snapshot.json / coverage-matrix.md / requirement-items.md / mech-declares.md / attempts.jsonl …） | `.atlas/tasks/<id>/**` 与归档 `.atlas/tasks/archive/YYYY-MM/<id>/**` | 由**流程版本**决定（新文书上线会抬）；跨代只读方向，不与任务规模强行相关 |
| `vf_fail` | `attempts.jsonl` 行数（verify/finish 失败路径，**排除** `budget_exceeded` 留痕行） | `attempts.jsonl` | 只覆盖 verify/finish 失败；**不含 plan/dispatch/其它流程门**；台账 2026-11-22 上线、旧卡零回填；**≠ 返工轮次**（返工轮次仍按 SKILL 层 3 人工转录口径） |

- **用法**：只在**层 3 同题 A/B 两臂**（同题、同装配、同宿主）对照出表；代际只作方向性读数
  （同代同宿主/同装配分层，不跨环境比绝对）。不造 `rework`/`steps` 等无源量；不设硬阈值门。
- **先量不删**：观察清单（2.2）不作为删除提案。
- **明确边界**：本尺**不解决**「流程门到达率 / 耗时」缺口——那需要给 workflow 命令加统一事件行（另案拍板）。
- **载体**：`skills/atlas-ablate/SKILL.md` §2 增「流程足迹」段 + `research/...runbook.md` §8.1 附属节列表 +
  措辞钉 `tests/test_skill_atlas_ablate.py`；脚本化可选（`scripts/flow_footprint.py` 纯读，慢车道）。

### 2.2 流程面观察清单（**不是删除提案**；四护栏缺双证据，不进自动减法清单）

> 每行处置只许三值：`观察` / `人工例外（runbook §8.2 留痕）` / `补证据`。**本 RFC 不执行任何删除。**

| 线索（现象） | 证据（本机） | 四护栏现状 | 处置 |
|---|---|---|---|
| 7 域门（incident / docs_governance / runtime_topology / contracts / receipt / calibration / migration） | 每门 49 SKIP（采纳仓 279 次） | 由 `RFC-20261223-02` 退役批承接 | 指向 RFC-02，不重复 |
| `validate_deferred` / `validate_backend_abi_v2` | deferred 14 SKIP / abi 14 N/A | RFC-02 已拍：deferred 不删改接线、abi 留一代观察 | 依 RFC-02 |
| 机制申报门 `mechanism_undeclared` | attempts 2 条（charged） | 缺双证据（无产出面 delta / 成本份额） | **已退役**（2026-12-23 退役批：整删机制文档机器面） |
| verify 预算门 | `budget_exceeded` 0 条（样本内从未拦停）；charged 11 条是扣账面 | 同上；对象是 RFC-20261122-07 刚建机制 | **已退役**（2026-12-23 退役批：删阻断/档位，`attempts.jsonl` 记账保留） |
| impact 预测 / 对账 | reconcile 37：ok 29 / warn 8 | 非自证（输入是机器事实、有 warn 实证）；D79 ④ 观察窗在案 | **保留**（观察窗至 2027-01-31） |
| coverage / requirement 对账 | coverage-matrix 7 / requirement-items 7；verify 侧对账现状已是 WARN 面 | 同上 | 观察 |
| 审查仪器（review.json 形态 / 审查封口 / 派工绑定） | review.json 41：PASS 18 / WARN 15 / FAIL 8 | 同上；`review_scope` 封口是独立审查完整性前提（**不属「外围」**）；anchoring-stats 已退役（`6e4f1ed`） | 观察（anchoring 残留 2026-12-23 已清） |
| requirement 四列表 + 状态机（0.7.0-beta.1 新上） | 无使用数据（items 7 份来自旧制） | — | 观察（按观察室口径登记 QUEUE） |

> **2026-12-23 更新**：子 agent 只读评估 4 个自证型流程门 → 3 删 1 留——删 verify 尝试预算门（阻断/档位；`attempts.jsonl` 记账保留）、整删机制文档机器面（触及申报判决门 + WARN 族 + `mech-declares.md` 申报面）、清 anchoring-stats 残留；**保留 impact 预测/对账**（非自证，观察窗至 2027-01-31 未到期）。落刀提交 `558026e`（2026-12-23 退役批）。


### 2.3 最强反方与证伪条件

- **最强反方**：样本 n=7 任务、单机、跨装配版本混算；「未走到」多为未启用 / 装配未带门，不是模型变强；
  流程足迹同样是人为代理量、没有外部效度；证据不齐就动流程门违反保守原则。
- **回应**：本 RFC 只落尺、列观察，不删；删除只能走人工例外或补证据。
- **证伪条件（可判）**：
  1. 连续两代、**同一层 3 同题 A/B 臂**上的足迹读数与人工转录的返工轮次 / 耗时无相关
     （预登记：Spearman ρ < 0.3，n ≥ 6 臂对）⇒ 停用本尺；
  2. 任何未来人工例外删门后，closeout 步骤 11 归因命中「本该由已删除的门接住」⇒ 该次删除回滚并记失败
     （复归触发器无时限，与 SKILL §3 对齐）；
  3. 维护者确认要用 RFC-02 的某域 ⇒ 该域退出退役面（RFC-02 内部处置）。
- **被否备选**：只出观察清单不立尺（无法比较）；用 SKILL §5 手工转录 token 直测（可并行，但成本高样本少，
  本尺作低成本代理）；立即删门（证据不齐，四护栏不可立案）。

### 2.4 代价与兼容

- 本 RFC 不动任何门、不改判据、不动 `validators/` `_support/` `shared/`；无资产兼容影响。
- 落 SKILL/runbook 文本（快车道）须同批维护措辞钉 + 全套测试；脚本化（慢车道，可选）须测试 + 地图锚。

---

## 3. 改动面清单（若拍板落）

- [ ] 报告层：每代报告新增「流程足迹」表（极简 2 列 `artifacts` / `vf_fail`，只层 3 A/B 臂内）
- [ ] `skills/atlas-ablate/SKILL.md` §2 增「流程足迹」段 + runbook §8.1 附属节列表 + `tests/test_skill_atlas_ablate.py` 措辞钉
- [ ] （可选）`scripts/flow_footprint.py` 纯读脚本 + 测试 + `docs/map` 行数锚同步
- [ ] `duty-review/QUEUE.md`：requirement 状态机观察行（owner / 期限 / 升室 / 出室）
- [ ] **不列**：任何门 / 校验器 / 契约的删除

## 4. 验证与测试

- 足迹：同输入同输出复算（905 为 check 次数；产物面按 §1.2 计数）；若脚本化加空目录 / 缺文件 fail-soft 单测。
- 4.5 留出验证：**不适用**——非门 / 非校验器判据改动，无 DR4 路径族；若脚本化按先例附 `git diff --name-only` 原始输出。
- 自动门：不新增门、不改判据。

## 5. 评审记录（r1 → r2 处置）

- 双评均判「修后通过」。已修：
  - 到达率剔除源仓 626 次污染（7 域门 49 SKIP / deferred 14 / abi N/A 14）；§9 报告同批加更正段；
  - A 组 7 域退役指向 RFC-20261223-02；`validate_deferred` / `validate_backend_abi_v2` 按 RFC-02 拍板不重开；
  - B/C 候选的「删」动词全部撤销 → 降格为「观察清单」（四护栏缺双证据，无成本份额，不进减法清单）；
  - 量尺收敛为 2 个可算量（删 `rework`/`steps`），`gate_red` 改名 `vf_fail` 并排除 `budget_exceeded`；
  - 计数修正 22+18=40；`impact.json` 38；R6 注 n=1 / 2 份；`review_scope` 非「外围」；
  - 补载体（SKILL + runbook + 措辞钉）与 QUEUE 观察行；证伪条件对齐 closeout 步骤 11 无时限。
