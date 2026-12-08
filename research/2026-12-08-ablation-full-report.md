# 全量消融测试报告（源包形态 · 层 1 + §2.5 + §2.6）

> 生成时间：2026-12-08（**数据截至 2026-12-08**）
> 代际：`DeepSeek-V4.1-Flash`（维护者声明日 2026-12-02，`research/2026-11-21-ablation-outcome-campaign-runbook.md` §12）
> 宿主形态：source（源包根，未装配 `.atlas` 产物面）
> 执行面：`python3 scripts/ablate_all.py --root .`（基线 3 轮，34 机制全量摘除观测）+ §2.5 双键扫描与试摘 + §2.6 画像
> 证据目录（仓外）：`~/.atlas-ablation/full/<仓库指纹>/20261208-121351/`（`catalog.json` / `baseline-fast.json` / `baseline-full.json` / `runs/` / `matrix.json` / `summary.md`）
> 结论状态：**层 1 测量面无效（源仓只跑层 1）；§2.5 本代不立案；§2.6 单链路有实测、其余为数据缺口；层 2 / 层 3 已在采纳仓宿主补跑（§0 末两行、§2、`2026-12-08-layer3-ab-report.md`）**

---

## 0. 结论先行

| 面 | 读数 |
|---|---|
| 机制目录 | **34**（23 校验器 + 11 内联行） |
| 全量摘除观测 | 已摘除 **32**、未覆盖 **1**（`check_layout`）、不可归因 **1**（`check_e2e`）、还原失败 **0** |
| 基线稳定性 | 3 轮行耗时Σ=[57, 43, 43] ms，中位 43 ms，噪声带 14 ms |
| 校验器在岗状态 | 23/23 行恒 `SKIP`（源仓未装配，前置不满足） |
| 可归因差异 | 0。两个 `attributable=true` 标记（`check_repo_surface` Δ−26 ms、`check_deferred_registration` Δ+16 ms）均落在 ±120 ms 噪声读法内，不作机制结论 |
| 观测窗触发 | 本代 141 次运行：`SKIP` 3690 / `N/A` 282 / `ok` 239 / `WARN` 1 / `FAIL` 3 |
| 新内联门触发实证 | `仓库面治理` ok 74 / WARN 1 / FAIL 2；`后置登记` ok 24 / FAIL 1（均 2026-12-04 至 12-07，脏工作树） |
| §2.5 源码面 | 74 个目标文件**零引用 0 个**；顶层符号零引用 **4 个**；试摘后 **未达全绿**（3 红 = docs/map 行数锚漂移）⇒ 双证据缺一，**本代不立案** |
| §2.6 链路画像 | 仅「全量验证环」有实测 wall time（基线 205.28 s / 试摘 207.16 s）；其余三链为数据缺口，不跨链排序 |
| 报告三块 | 自动减法清单 **空**；人工拍板候选 **空**；观察名单仅 G1（老化不可判） |
| 层 2 守卫语料（采纳仓宿主补跑） | 25 条覆盖 / **25 命中 / 0 偏差**；声明独占 23 条、实测独占 **23/23**；未覆盖 5 条（`validate_apply_record`、`validate_incident`、`消融残留`、`E2E 真跑`、`证据列`）；装配 `fadc4309` |
| 层 3 产出面 A/B（采纳仓宿主补跑） | 3 任务 × 2 臂 + 1 次复跑 = **7 跑，后置全门册 33 行、0 FAIL**；盲评 T3「B 不差于 A」，T1/T2 判负且差异只在 V5 文档面（未归因）；**不构成退役证据**；装配 `f427b888` |

**收益面证据的宿主边界**：层 2 / 层 3 只在采纳仓宿主（playground 工作树 + `.atlas` 装配副本）有效；源仓层 1 的行耗时数据**不得**用于形成短名单或退役结论。

---

## 1. 层 1 在岗矩阵

| 机制 | 类型 | 面 | 基线 → 摘除后 | 其他行变化 | Δ行耗时 ms | 可归因 | 判定 |
|---|---|---|---|---|---|---|---|
| `validate_stack_profile` | validator | fast | SKIP→SKIP | — | -2 | 否 | 无可观测差异 |
| `validate_structure` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_e2e_index` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_testids` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_e2e_mocks` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_backend_abi_v2` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_prd` | validator | fast | SKIP→SKIP | — | -2 | 否 | 无可观测差异 |
| `validate_design_exemptions` | validator | fast | SKIP→SKIP | — | -2 | 否 | 无可观测差异 |
| `validate_adr` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_walkthrough` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_task_card` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_apply_record` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_adopt_facts` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_migration` | validator | fast | SKIP→SKIP | — | 1 | 否 | 无可观测差异 |
| `validate_incident` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_docs_governance` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_runtime_topology` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_contracts` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_receipt` | validator | fast | SKIP→SKIP | — | 0 | 否 | 无可观测差异 |
| `validate_calibration` | validator | fast | SKIP→SKIP | — | 1 | 否 | 无可观测差异 |
| `validate_bug_ledger` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_increment_lineage` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `validate_deferred` | validator | fast | SKIP→SKIP | — | -1 | 否 | 无可观测差异 |
| `check_layout` | inline | none | — | — | — | 否 | 未覆盖：基线无该行（前置未满足或条件行未出现） |
| `check_serial_execution` | inline | fast | 执行串行: SKIP→ABSENT | — | 0 | 否 | 目标行摘除/降级 |
| `check_generated` | inline | fast | 生成物最新: SKIP→ABSENT | — | -1 | 否 | 目标行摘除/降级 |
| `check_review_report` | inline | fast | 审查报告形态: SKIP→ABSENT | — | 0 | 否 | 目标行摘除/降级 |
| `check_drift` | inline | fast | 结构漂移: SKIP→ABSENT | — | 2 | 否 | 目标行摘除/降级 |
| `check_version` | inline | fast | 装配版本: SKIP→ABSENT | — | -2 | 否 | 目标行摘除/降级 |
| `check_write_claims` | inline | fast | 写面残留: ok→ABSENT | — | -1 | 否 | 目标行摘除/降级 |
| `check_ablation_residue` | inline | fast | 消融残留: N/A→ABSENT | — | -2 | 否 | 目标行摘除/降级 |
| `check_repo_surface` | inline | fast | 仓库面治理: ok→ABSENT | — | -26 | 是（噪声内） | 目标行摘除/降级 |
| `check_deferred_registration` | inline | fast | 后置登记: SKIP→ABSENT | — | 16 | 是（噪声内） | 目标行摘除/降级 |
| `check_e2e` | inline | slow | —（未摘除） | — | — | 否 | 不可归因：非 fast 基线为 E2E 真跑=SKIP |

> Δ 字段实义 = `delta_row_sum_ms`（摘除后那一轮**整轮合计差**），不是「该门省下的耗时」；±120 ms 内一律按噪声读（SKILL §7）。只出观测矩阵：不宣称净收益、不建议删除。

---

## 2. 证据覆盖面

- **覆盖率**：fast 面 32/34 机制成功摘除观测；`check_layout` 未覆盖（基线无该行）；`check_e2e` 不可归因（非 fast 基线 = E2E 真跑 SKIP）。非 fast 面 1 个机制（`check_e2e`）标记**未纳入**，不当作 ok。
- **耗时份额不可计算**：源仓形态下 23 个校验器行与多数内联行无 `duration_ms`；仅 `仓库面治理`（n=77，中位 38 ms）、`后置登记`（n=25，中位 76 ms）、`消融残留`（n=189，中位 6 ms）有耗时记录。
- **触发面**：本代观测窗 2026-11-22 至 2026-12-08，141 次运行、13 个运行日。`仓库面治理` 与 `后置登记` 各触发过 FAIL（2026-12-04 / 2026-12-07，均为脏工作树），说明两门在源仓确有咬合面；其余门行零触发同样源于源仓自影，不当作「零破损」。
- **声明**：层 2 / 层 3 已在采纳仓宿主补跑（见 §0 末两行与 `research/2026-12-08-layer3-ab-report.md`）；本报告主体仍是源仓层 1 / §2.5 / §2.6 观测。

---

## 3. 源码面死重清单（§2.5）

### 3.1 零引用实证

- **扫描口径**：`scripts/*.py`（56）+ `adapters/**/*.py`（18）= 74 个目标；全仓全文件类型双键扫描（文件名 stem + 模块顶层符号名），排除 `.git` / `__pycache__` / `node_modules` / `.pytest_cache` / 构建派生镜像 / `.vitepress`；命中清单已落 `/tmp/atlas_deadscan.json`（一次性分析产物，不进仓）。
- **文件级结果**：**74/74 目标文件至少 1 处命中**（装配面 / 调用串面 / 入口面 / 契约面 / 文档面 / tests 任一），**零引用文件 0 个**。
  - 最低命中件为 `run_playground_benchmark.py`、`run_playground_full_workflow.py`（仅 `pkg_digest` 摘要清单 + 历史提案/交接文档）。二者属 RFC-20261207-05 认定的**源仓专属人工运行工具**（消费 = 人工运行），不立案。
- **符号级结果**：4 个顶层符号全仓仅命中定义处（其余全部零命中）：

| # | 符号 | 所在文件 | 五查命中 | 消费 | 不变量承载（三问） |
|---|---|---|---|---|---|
| 1 | `port_free` | `scripts/atlas_check.py` | 0 | 零调用方 | 无（无字符串拼 import、无聚合 re-export、非共享模块末位消费者） |
| 2 | `PROTO_DEFAULT` | `scripts/e2e_console.py` | 0 | 零读取 | 无（同上） |
| 3 | `FORCE_SWITCH_VERBS` | `scripts/gen_e2e_scripts.py` | 0 | 零读取（`step_force_arg` 只用 `FORCE_SWITCH`） | 无（同上） |
| 4 | `parse_seed_line` | `scripts/gen_e2e_scripts.py` | 0 | 零调用方（seed 行行为由生成物端到端测试覆盖） | 无（同上；`tests/test_gen_e2e_scripts.py::test_seed_lines_warn_without_channel_and_mode_split` 经生成物验证，不引用该符号） |

### 3.2 试摘验证

- **载体**：`git worktree add --detach` 于 HEAD `bfebf4f`（工作树干净，基线 = 当前工作树）。
- **摘除量**：3 文件共 **−23 行**（`atlas_check.py` 1536→1531、`e2e_console.py` 2389→2386、`gen_e2e_scripts.py` 3465→3450），带锚点断言与 AST 语法检查。
- **基线轮**（同 HEAD 未摘）：`tests/run_parallel.py` → **2977 passed / 9 skipped / 14 subtests passed / 0 failed**，wall **205.28 s**。
- **试摘轮**（摘 4 符号）：**2974 passed / 9 skipped / 14 subtests passed / 3 failed**，wall **207.16 s**；`tests/test_install_selfcheck.py` 10 passed。
- **3 红逐条**（全部为 docs/map 行数锚漂移，非逻辑回归）：
  1. `tests/test_map_anchors.py::test_map_claims_fresh`：`gen_e2e_scripts.py` 声明 3465 ≠ 实况 3450；`e2e_console.py` 2389 ≠ 2386；`atlas_check.py` 1536 ≠ 1531（`docs/map/e2egen.md`、`docs/map/atlas-map.html` 等多处）。
  2. `tests/test_canonical_consistency.py::test_ledger_tokens_match_source`：`docs/map/index.md`〔数:最大单件行数〕写 3465 ≠ 源 3450。
  3. 同上锚漂移的重复断言行。
- **判定**：双证据第 2 条要求「摘除后全量绿」，本批**未达成**（3 红可机械同步但需同批刷新 `docs/map` 行数锚并复跑）。本代全量试摘预算 2 轮（基线 + 试摘）已用尽 ⇒ **本代不立案**，不进入人工拍板候选。源码面的清点节奏为每代随报告一次，下一代际主清点会重新取证。
- **边界**：`tests/` 与契约文本不在 §2.5 对象内；本面未做机制面退役，也不改动任何校验器。

---

## 4. 链路成本画像（§2.6）

> **数据截至 2026-12-08**。嵌套子链只记增量，防双计；「最热」排序只在同环境链路内做；token 列不设（§5 交织不可分论据逐字适用于链路粒度）。

| 链路 | 环境 | 触发频次/代（来源） | wall time | 近一次结构性改进（D 行 / RFC 锚） | 证据源指针 |
|---|---|---|---|---|---|
| review 管道（⊂ workflow 四步） | 采纳仓 | 本代层 3 首批 3 任务 × 2 臂 + 1 复跑（runbook §12 账本） | 未采集（无逐轮审查墙钟记录；T3 整任务 209 s / 898 s 含审查与实现，不可拆分） | T3 预算约束提示词 **−48%**（2026-11-21）；「不采用减少 AI Review」负向决策（2026-12-03） | runbook §11 R3 / §12；`research/2026-12-03-review-cost-decision.md` |
| workflow 四步（plan→dispatch→verify→finish） | 采纳仓 | 本代 7 跑（runbook §12） | L3-T1 初跑 549 s + 补齐 175 s / B 463 s；T2 233 s / 278 s / 381 s；T3 209 s / 898 s（整任务含四步，不拆分） | 执行层改由 `scripts/atlas_workflow.py` + `_support/workflow_{plan,dispatch,finish}.py` 承载（2026-11-19） | runbook §12 账本；`scripts/atlas_workflow.py` |
| 全量验证环（`npm test` → `tests/run_parallel.py`） | 源仓 | 本代实测 2 轮（本次基线 + 试摘）；发版前置各 1 次（`release.py::run_test_suite`） | 串行基线 848.30 s → 并行 323.06 / 332.41 s；本代实测 **205.28 s / 207.16 s**（6 workers，130 任务） | `RFC-20261207-03` 纯标准库并行执行器，约 **2.6x** 提速 | `RFC-20261207-03:159`；本报告 §3.2 两轮记录 |
| 发版链路（prep→CI→npm 传播） | 源仓 | 本代 1 次（v0.5.0-beta.2，2026-12-08） | 未采集（CI job 时长无本地留存；npm 传播轮询上限 180 s 为代码契约，非实测） | 全量环提速缩短 prep（`RFC-20261207-03`）；版本七处落点同步为既有结构 | `scripts/release.py:363/390/473`；`.github/workflows/tests.yml`；`package.json` |

**读数纪律**：

- 同环境内唯一有可比值的是「全量验证环」（205–332 s 量级）；review / workflow 的墙钟为**整任务**数据，含四步与审查，**不拆分、不与全量环对拍**。
- 发版链路包含全量验证环：全量环的 205 s 是子链增量，不得与发版链路总时长相加。
- 跨环境不排序（源仓 / 采纳仓绝对 ms 不可比）；本代不做「哪条链路最贵」的跨链结论——数据缺口见 §6。

---

## 5. 报告三块

### A. 观察名单（老化可见）

| 门 / 机制 | 入选路径 | 已挂 N 代 / N 月 | 历史接住 | 处置方向 |
|---|---|---|---|---|
| `validate_e2e_mocks` + `生成物最新`（G1） | 层 1 短名单 → 层 2 守卫豁免后剩余非独占对 → 层 3 两批无红集增加但样本不足 | 0 代 / <1 月（同代复跑，老化不可判） | `e2e_mocks`：11-04 LOGO 批 1 条语料独占接住；`生成物最新`：无独占语料证据；层 3 第二批 7 跑 0 FAIL、盲评 V1–V4 两任务全部判真、判负集中在 V5 文档面（未归因） | 保留观察 |
| 首代 W1（审查分级）/ W3（版本字面量一致性小门） | 首代 campaign 观察名单（runbook §11 指向外部台账） | 1 代 / <1 月 | 由 campaign 台账维护，本报告不复制第二真相源 | 保留观察 |

- 代际公式：当前代际序号（2，`DeepSeek-V4.1-Flash`）− 首次入榜序号；月数按自然月向下取整，不足 1 月写 `<1 月`。
- 本代层 1 未产生新候选（源仓测量面无效），观察名单无新增行。

### B. 人工拍板候选

> 未满足四护栏，仅供维护者拍板，不进自动减法清单。

| 候选 | 结论强度 | 成本占比 | 守卫语料覆盖/独占 | 层 3 A/B | 证据缺口 | 建议动作 |
|---|---|---|---|---|---|---|
| （空） | — | — | — | — | 本代无新增候选；G1 已在观察名单，未满 2 代 | — |

### C. 自动减法清单

| 候选 | 证据 | 已挂 N 代 / N 月 | 建议动作 |
|---|---|---|---|
| （空） | 四护栏无全满足项 | — | — |

---

## 6. 数据缺口

1. **层 2 / 层 3 的残余缺口**：层 2 有 5 条未覆盖（见 §0）；层 3 为 3 任务单样本、盲评是 AI 非人、L0 未跑、E2E 真跑未纳入、token 与墙钟未采集（详见 `research/2026-12-08-layer3-ab-report.md` 的「数据缺口」节）。
2. **`check_e2e`**：非 fast 面，基线 SKIP，未纳入；E2E 真跑是质量面主要缺口，不能写成「E2E 无损失」。
3. **`check_layout`**：基线无该行（前置未满足），未覆盖。
4. **源码面试摘复跑**：全量预算 2 轮已用尽；行数锚同步后的复跑未在本代完成（双证据缺一，故不立案）。
5. **链路墙钟**：review 管道、workflow 四步、发版链路的 CI job 时长无本地留存；本代只有全量验证环有实测。
6. **token**：按 §5 纪律不采集、不归因（宿主无关 + 同会话交织）。

---

## 7. 登记与指针

- 跨代账本登记行：代际 `DeepSeek-V4.1-Flash`｜源仓层 1 + 采纳仓层 2 / 层 3 补跑｜报告文件指针 = 本文件 + `research/2026-12-08-layer3-ab-report.md`。
- 三指纹：模型 = `DeepSeek-V4.1-Flash`；Atlas 装配 = 源仓形态 `bfebf4f`（层 1）+ 采纳仓 `fadc4309`（层 2）/ `f427b888`（层 3）；任务快照 = `atlas-playground` `7f36d01`（层 3）。
- 机制目录与全量摘除证据：`~/.atlas-ablation/full/<仓库指纹>/20261208-121351/`；层 2 证据：`~/.atlas-ablation/layer2-20261208/`；层 3 证据：`~/.atlas-ablation/layer3-20261208/`。
- 措辞边界：本报告只记录「当前系统 vs 当前系统减 X」的观测与缺口，不宣称净收益，不从单代源仓数据推导退役结论。
