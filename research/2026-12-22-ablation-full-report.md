# 全量消融测试报告（代际 DeepSeek-V4.1-Flash-1214 · 层 1 + §2.5 + §2.6 + 层 2）

> 生成时间：2026-12-22（**数据截至 2026-12-22**）
> 代际：`DeepSeek-V4.1-Flash-1214`（维护者声明日 2026-12-22，`research/2026-11-21-ablation-outcome-campaign-runbook.md` §13）
> 宿主形态：source（源包根 `df28122`，未装配）+ adopter（`atlas-playground`，对齐装配 `231d238643e28ef7`）
> 执行面：`python3 scripts/ablate_all.py --root .`（源仓层 1，3 轮）+ `--root atlas-playground`（采纳仓层 1，3 轮）+ `tests/ablation_corpus/run.py`（层 2：采纳仓 + 源仓）+ §2.5 全仓双键扫描与试摘 + §2.6 画像
> 证据目录（仓外）：`~/.atlas-ablation/full/c60e6869e0c2/20261222-193049/`（源仓层 1）、`~/.atlas-ablation/full/95d564494ec6/20261222-193510/`（采纳仓层 1）、`~/.atlas-ablation/layer2-20261222/`（层 2 采纳仓）、`~/.atlas-ablation/layer2-20261222-source/`（层 2 源仓）
> 结论状态：**层 1 成本候选 0（门槛 12.7% 被首轮预热抬高，照实记不降门槛）→ 零触发支短名单 → 层 2 全量语料 24/24 命中（23 `guard_needed`、1 `incomparable`、6 `uncovered`、0 `redundant`）→ 层 3 未触发（候选组为空）**；§2.5 立案 5 个零引用符号（试摘全绿）；§2.6 有实测与数据缺口。

---

> **2026-12-23 r2 复核后口径更正（事实基线 HEAD 6618f6e）**：本报告测量时点为 2026-12-22（`df28122`，当时 21 校验器 / 31 机制、流程门 22+18=40、四护栏）。同日后续落刀 `eadb794`（治理 7 域退役 → 14 校验器 / 24 机制）、`ba5aa8d`（四护栏→两护栏）、`6e4f1ed` / `558026e`（anchoring-stats、verify 尝试预算门、机制文档机器面退役 → 流程门 20+18=38）。§9 到达率改按采纳仓口径：279 次 check；7 域门每门 49 SKIP；`validate_deferred` 14 SKIP；`validate_backend_abi_v2` 14 N/A；5 门走到未触发；**14 门触发过**（源仓自影 `check_repo_surface` / `check_deferred_registration` 另列旁证，不计入到达率）。正文历史读数为时点快照；流程足迹量尺与当前观察清单见 `proposals/RFC-20261223-01` r3。

## 0. 结论先行

| 面 | 读数 |
|---|---|
| 机制目录 | **31**（21 校验器 + 10 内联行；12-22 测量时点）→ HEAD 6618f6e **24**（14 校验器 + 10 内联行，RFC-02 7 域退役后） |
| 源仓层 1 | 基线 3 轮行耗时Σ=[27, 21, 21] ms，中位 21 ms，噪声带 6 ms，门槛 28.6%；成本候选 `check_repo_surface` 61.9%、`check_deferred_registration` 33.3%；漂移自检 1.048（> 1，Δ 不作成本证据）；校验器全 SKIP（测量时点 21 个；HEAD 14，源仓测量面无效，不得用于短名单） |
| 采纳仓层 1（playground） | 基线行耗时Σ=[426, 377, 385] ms，中位 385 ms，噪声带 49 ms，**门槛 12.7%**；**成本候选 0**（最高份额 `validate_facts` 11.2%）；漂移自检 0.862；首轮预热敏感性见 §1.2 |
| 层 2 守卫语料（playground） | covered 24 / hit 24 / miss 0；`guard_needed` 23、`redundant` 0、`incomparable` 1（`check_layout`）、`uncovered` 6；源仓宿主 2/2 `guard_needed` |
| 短名单 → 层 3 | 层 2 后无 `redundant`、无成本候选；剩余 `uncovered`/`incomparable` 项无双摘三重证据 ⇒ **候选组为空，层 3 campaign 未触发（0 任务跑）** |
| §2.5 源码面 | 80 目标（61 `scripts/` + 19 `adapters/`）：零引用**文件 0**；零引用**符号 5**（4 个上代遗留 + 1 个新）；试摘（−30 行 + 地图锚同步）全量 **3529 passed / 10 skipped / 14 subtests / 0 failed**，`test_install_selfcheck.py` 10 passed ⇒ **双证据齐；维护者 2026-12-23 拍板，已落刀 `9573029`** |
| §2.6 链路画像 | 全量验证环本代实测 186.29 s；CI 窗口数据（Tests 137 跑，中位 259 s）见 §5；workflow 四步 / review 管道本代无新跑（数据缺口） |
| 流程面 · 到达率（2026-12-23 补查） | 8 份去重 check-events / 905 次（10-23→12-23）；采纳仓口径 279 次：**9 门从未走到**、5 门走到未触发、**14 门触发过**（全量 16 含源仓自影 2 门）；流程门（`shared/gates.md` 非 `atlas_check` 行）不在 ablate_all 目录、无到达率数据（§9）；**维护者 2026-12-23 拍板：流程门纳入清点——本代补做见 §10** |
| 报告三块 | 自动减法清单 **空**；人工拍板候选 = §4 的 5 个源码符号（2026-12-23 拍板，落刀 `9573029`）；观察名单无新增（§6） |

---

## 1. 层 1 成本账本

### 1.1 源仓（`python3 scripts/ablate_all.py --root . --rounds 3`）

- 证据目录：`~/.atlas-ablation/full/c60e6869e0c2/20261222-193049/`（catalog / baseline-fast / baseline-full / runs / matrix / summary）。
- 31 机制（测量时点；HEAD 24）：已摘除 29、未覆盖 1（`check_layout`，基线无该行）、不可归因 1（`check_e2e`，非 fast 基线为 E2E 真跑=SKIP）、还原失败 0。
- 基线 3 轮：行耗时Σ=[27, 21, 21] ms，中位 21 ms，噪声带 6 ms；**门槛 28.6%**；成本候选（未剔保险型）：`check_repo_surface` 61.9%、`check_deferred_registration` 33.3%；漂移自检 22 ÷ 21 = **1.048**（> 1，Δ 由轮间漂移主导，不作成本证据）。
- 基线行状态：26 SKIP / 2 N/A / 2 ok（校验器全 SKIP——测量时点 21 个；HEAD 14；源仓未装配，**测量面无效**；只有 `写面残留`、`仓库面治理` 两行 ok）。
- 读法：同 SKILL §7；源仓层 1 只记录，**不用于形成短名单或退役结论**。

### 1.2 采纳仓（`python3 scripts/ablate_all.py --root atlas-playground --rounds 3`）

**宿主对齐（本代新增，记混淆项）**：

- 上代留下「下代开始前先对齐再采集」（`atlas-playground/EXPERIMENTS.md` R7 维护记账）；本代执行：`install.py --update` 把装配从 `cb2962588a7c036a`（2026-12-10）刷新到 `231d238643e28ef7`（214 文件基线齐）；`atlas_facts_migrate.py --apply` 把 `product/prd/` 迁到 `product/facts/`（`prd.md→facts.md`、`home-prd.md→home-facts.md`，现行引用同步）；`product/facts/home-facts.md` front matter 补 `prd_schema: 2`；修结构 spec 里仍指 `product/prd/home-prd.md` 的 2 处引用与 `scripts/sync-footer.py` 的旧路径。对齐后 `atlas_check --fast`：**30 行、0 FAIL、3 WARN（validate_structure 适配器缺口 / validate_e2e_index / validate_testids）**。
- 层 1 运行时**临时移出 `.atlas/tasks/`**（随手移出、跑后原样恢复）：`ablate_all` 的隔离副本不含 `.git`，而 `validate_task_card` 的 `card_untracked` 判据在无 git 副本上会把全部归档卡判未跟踪 ⇒ 基线 FAIL 被 `基线存在 FAIL，无法归因` 闸拦停（本代新遇）。移出后基线通过，`validate_task_card` 行为 SKIP（份额 0），已在数据缺口里记。
- 对齐与上述改动只落在 playground 工作树（未提交）；`.atlas/` 本身在 playground 的 `.gitignore` 内。

**结果**：

- 31 机制：已摘除 29、未覆盖 1（`check_layout`）、不可归因 1（`check_e2e`）、还原失败 0。
- 基线 3 轮行耗时Σ=[426, 377, 385] ms，中位 385 ms，噪声带 49 ms；**门槛 12.7%**；**成本候选 `[]`**。
- 份额 > 5% 的机制（共 11 个，均低于门槛）：`validate_facts` 11.2%、`validate_e2e_index` 10.7%、`validate_stack_profile` 10.1%、`validate_testids` 9.5%、`validate_backend_abi_v2` 9.5%、`validate_bug_ledger` 9.1%、`validate_apply_record` 8.6%、`validate_increment_lineage` 8.6%、`validate_structure` 8.1%、`validate_walkthrough` 7.0%、`validate_adopt_facts` 5.5%；`check_version` 2.3%、`check_ablation_residue` 0.3%；其余 0。
- 漂移自检：负 Δ 之和 332 ÷ 385 = **0.862**（≤ 1：未检出漂移，不等于 Δ 可信）。
- 基线行状态：12 ok / 12 SKIP / 3 WARN / 3 N/A。
- **首轮预热（QUEUE「消融 v3.2 口径修正观察」⑤ 命中）**：行耗时Σ 首轮 426 ms 高于后两轮 377/385（377→385 非单调，首轮疑似预热）；按「去掉首轮」重算：噪声带 = 8 ms（2.1%）、门槛落到下限 5%，**成本候选从 0 → 11 个**（上面 11 个 > 5% 者）。照 SKILL「照实记，不降门槛」，本代成本候选仍记 `[]`，并把该敏感性如实上报。
- 与上代可比性：上代 2026-12-01 采纳仓层 1 中位 844 ms、门槛 9.83%；本代中位 385 ms（装配与宿主动机已变）⇒ 绝对 ms 不跨代比较（SKILL §1），只与本代同环境内读。

### 1.3 观测窗触发面

- 观测窗 = 2026-12-08（上代报告日）→ 2026-12-22（本代声明日）。
- playground `check-events.jsonl`：窗内 15 跑（含 2026-12-22 对齐期 3 条：1 条 `validate_structure` FAIL（对齐未完成时，已修）+ 2 条 ok —— 属本代对齐操作噪声，如实记入）。触发行：`validate_structure` WARN×14 + FAIL×1、`validate_e2e_index` WARN×15、`validate_testids` WARN×9、`装配版本` WARN×7；含已退役的 `生成物最新` WARN×9（不计入当前目录）。**其余 27 个机制窗内 0 触发**（多数是 SKIP/N/A 前置不满足，零触发只当「过时拦截假设」，不当证据）。
- 源仓 `check-events.jsonl`：窗内 417 跑；`后置登记` FAIL 15、`仓库面治理` FAIL 1（source-only 门，源仓自影，不用于采纳仓短名单）。

---

## 2. 层 2 守卫语料矩阵（`tests/ablation_corpus/run.py`）

**采纳仓宿主（playground）**：`~/.atlas-ablation/layer2-20261222/{matrix.json,report.md}`

- 基线 30 行；**covered 24 / hit 24 / miss 0**；判定：**`guard_needed` 23、`redundant` 0、`incomparable` 1、`uncovered` 6**；`no_hit` 0。
- `incomparable`：`check_layout`（P 臂非正交：同时变动 `validate_adopt_facts`、`validate_adr`、`validate_apply_record`、`validate_backend_abi_v2`、`validate_bug_ledger`、`validate_calibration`、`validate_contracts`、`validate_deferred`、`validate_docs_governance` 等多行）。
- `uncovered` 6（未覆盖 ≠ 通过）：
  - `validate_apply_record`（宿主无 `atlas.solution.yaml` 成员清单 / 锁 / 封条链）
  - `validate_incident`（宿主无故障素材）
  - `check_ablation_residue`（读项目外 active 状态，超隔离副本边界）
  - `check_e2e`（需真实前端 + 浏览器；矩阵固定在 `--fast` 面）
  - `evidence_columns_row`（信息行不是门）
  - `validate_backend_abi_v2`（宿主未声明 backend_test.targets，合法 N/A）

**源仓宿主**：`~/.atlas-ablation/layer2-20261222-source/`——covered 2 / hit 2 / `guard_needed` 2（`仓库面治理`、`后置登记`）。

**语料同步修复（本代顺手，源仓工作树未提交）**：`tests/ablation_corpus/cases.json` 的两处 `product/prd/home-prd.md` 锚点（`validate_facts` 用例 mutation 路径、`host_requires`）在 #103 产品事实改名后失效，导致 `validate_facts` 用例报「目标文件不存在」；已改到 `product/facts/home-facts.md` / `product/facts/`（walkthrough 用例的文本引用兼容 `(?:facts|prd)`，无需动）。修复后 `validate_facts` 用例 `guard_needed` 通过。

---

## 3. 短名单 → 层 3 状态

**层 1 短名单（报告层合成）**：

- 成本支：`ablate_all` 的 `cost_candidates` = **空**（门槛 12.7% > 最高份额 11.2%）。
- 零触发支：观测窗内 0 触发的当前机制 27 个（除 `validate_structure`、`validate_e2e_index`、`validate_testids`、`check_version` 外全部）。
  - 报告层按 §3 护栏①做保险型前置剔除（人工判断、无机器可读清单，只缩小可摘面）：灾难面（契约破坏 / CI / 数据丢失 / 鉴权）门不进短名单——`validate_contracts`、`validate_backend_abi_v2`、`validate_receipt`、`validate_calibration`、`validate_runtime_topology`、`validate_migration`、`validate_incident`、`validate_docs_governance`、`check_e2e`、`check_ablation_residue`、`check_write_claims`，以及 source-only 的 `check_repo_surface`、`check_deferred_registration`。
  - 剩余零触发短名单（非保险型）：`validate_stack_profile`、`validate_facts`、`validate_adr`、`validate_walkthrough`、`validate_task_card`、`validate_apply_record`、`validate_adopt_facts`、`validate_bug_ledger`、`validate_increment_lineage`、`validate_deferred`、`check_layout`、`check_serial_execution`、`check_review_report`、`check_drift`。

**层 2 汇合**：

- 上述短名单被层 2 覆盖的条目全部判 `guard_needed` ⇒ **移出短名单**。
- 未被层 2 覆盖/不可判的只有：`validate_apply_record`、`validate_incident`、`check_ablation_residue`、`check_e2e`、`validate_backend_abi_v2`（`uncovered`）与 `check_layout`（`incomparable`）；其中多数已在前一步被保险型剔除。`redundant` = **0**。
- §3.1：候选组含 ≥2 个机制时，进层 3 前须做完双摘三重证据（层 2 `redundant` 判定）；`incomparable` 的组不得以「互为冗余」名义捆绑。本代 **没有 `redundant` 候选，没有成本候选**；`uncovered` 项没有可物化的坏输入、拿不出双摘三重证据。
- **结论：候选组为空 ⇒ 层 3 campaign 本代未触发（0 任务跑，无种子探针）。** 本代没有产出面 A/B 证据；这是漏斗制的正常出口，不是「无差异」证据。

---

## 4. 源码面死重清单（§2.5）

### 4.1 零引用实证（全仓全文件类型双键扫描）

- 扫描口径：目标 = `scripts/**/*.py`（61）+ `adapters/**/*.py`（19）= **80** 个文件；语料 = 全仓 1578 个文本文件（排除 `.git` / `__pycache__` / `node_modules` / `.pytest_cache` / `docs/.vitepress/dist`）。
- **文件级**：80/80 目标文件都有外部命中 ⇒ **零引用文件 0 个**。
- **符号级**（顶层函数 / 类 / 赋值名，双层扫描后按「在定义文件内出现次数 = 1（只命中定义处）」与「外部命中只在上一代报告」筛）：

| # | 符号 | 所在文件 | 出现处 | 五查 | 消费 | 不变量承载（三问） |
|---|---|---|---|---|---|---|
| 1 | `port_free` | `scripts/atlas_check.py` | 仅定义（全仓零调用） | 0 | 零调用方 | 无（无 `__init__` / 无 `__all__` / 无动态加载；`import socket` 另被 `:349` 使用，非末位消费者） |
| 2 | `PROTO_DEFAULT` | `scripts/e2e_console.py` | 仅定义 | 0 | 零读取 | 无（无聚合 re-export、无字符串拼 import） |
| 3 | `FORCE_SWITCH_VERBS` | `scripts/gen_e2e_scripts.py` | 仅定义 | 0 | 零读取（`step_force_arg` 只用 `FORCE_SWITCH`） | 无 |
| 4 | `parse_seed_line` | `scripts/gen_e2e_scripts.py` | 仅定义 | 0 | 零调用方（seed 行行为由生成物端到端测试覆盖） | 无 |
| 5 | `_scope_at` | `adapters/api.py` | 仅定义（**本代新出现**；同文件 `_scope_span_at` 才被调用） | 0 | 零调用方 | 无（adapters 按子进程整脚本执行，非 import 符号面） |

- 注：1–4 是 2026-12-08 报告已列但当时**未立案**的同一批符号（试摘时 3 红 = docs/map 锚漂移、预算用尽）；它们在全仓的唯一外部命中就是上代报告的候选表（非消费面），按 0 外部消费计。`_scope_at` 为本代新扫出。
- 五查：装配面（`install.py` / `pkg_digest` 清单）· 调用串面（`.github/workflows/` / `package.json` / `*.sh` / `skills/` / `duty-review/` / `AGENTS.md` / `RUNBOOK.md`）· 入口面（import 图，含 `importlib` 动态加载边 + CLI 注册）· 契约面（`shared/`）· 文档面（`docs/`、`research/`）——五个符号均 0 命中（仅上代报告提及 1–4；`_scope_at` 全仓零提及）。

### 4.2 试摘验证

- **载体**：`git worktree add --detach /tmp/atlas-ablate-trial-20261222 df28122`（**试摘基线 = HEAD `df28122`**；当时工作树还有一处未提交改动 `tests/ablation_corpus/cases.json`，未纳入 worktree，已声明）。试摘补丁与扫描 JSON 留存：`~/.atlas-ablation/trial-20261222/{removal.patch,deadscan.json}`。
- **摘除量**：4 个源文件共 **−30 行**（`atlas_check.py` 1845→1840、`e2e_console.py` 2611→2608、`gen_e2e_scripts.py` 3641→3626、`adapters/api.py` 1979→1972），带锚点断言（每处 `count==1`）。
- **连带同步（同批，属摘除的机械后果）**：5 个 docs/map 文件的 13 处行数声明 / 快照 / 文件行数锚（`scripts/ledger_snapshot.py --root . --write` 改 `〔数:最大单件行数〕` 3641→3626；手工替换 4 个文件行数声明 1979→1972 / 3641→3626 / 2611→2608 / 1845→1840，含 atlas-map.html 6 处）；symbol 锚（±3 窗口 + 上方 def 兜底）零漂移。
- **全量**：`tests/run_parallel.py` → **3529 passed / 10 skipped / 14 subtests passed / 0 failed，wall 186.29 s（8 workers，144 tasks）**；`tests/test_install_selfcheck.py` → **10 passed**。
- **判定与执行**：**双证据齐**（零引用实证 + 试摘全绿）⇒ 进「人工拍板候选」（§6-B）。维护者 2026-12-23 拍板「删吧，提交吧」后已执行：落刀 `9573029`（同批 docs/map 行数锚同步，−30 行），回滚 `git revert 9573029`；主树复跑全量 3529 passed / 10 skipped / 0 failed（138.84 s）。

---

## 5. 链路成本画像（§2.6）

> **数据截至 2026-12-22**。嵌套子链只记增量，防双计；「最热」排序只在同环境链路内做；token 列不设（§5 交织不可分论据逐字适用于链路粒度）。

| 链路 | 环境 | 触发频次/代（来源） | wall time | 近一次结构性改进（D 行 / RFC 锚） | 证据源指针 |
|---|---|---|---|---|---|
| review 管道（⊂ workflow 四步） | 采纳仓 | 本代 0（层 3 未触发）；上代 7 跑（runbook §12） | 本代未采集（数据缺口）；上代记录为整任务 209–898 s 不可拆分 | T3 预算约束提示词 −48%（2026-11-21）；「不采用减少 AI Review」负向决策（2026-12-03） | runbook §12；`research/2026-12-03-review-cost-decision.md` |
| workflow 四步（plan→dispatch→verify→finish） | 采纳仓 | 本代 0；上代 7 跑（runbook §12） | 本代未采集 | `atlas workflow` 执行面（2026-11-19）；requirement 模式唯一（2026-12-22 `e63cd21`） | runbook §12；`scripts/atlas_workflow.py` |
| 全量验证环（`tests/run_parallel.py`） | 源仓 | 本代实测 1 轮（试摘轮）；发版前置各 1 次（`release.py`） | 本代 **186.29 s**（8 workers / 144 tasks，试摘轮）；上代 205.28 / 207.16 s（6 workers / 130 tasks） | `RFC-20261207-03` 并行执行器约 2.6× 提速 | 本报告 §4.2；`research/2026-12-08-ablation-full-report.md` §3.2 |
| 发版链路（Tests → Publish → Docs） | 源仓 | 窗内 GitHub Actions：Tests 137 跑 / Deploy Docs 111 跑 / Publish npm 27 跑（gh run list 300 条，覆盖 12-05→12-22） | Tests 中位 **259 s**（max 1749 s）、Docs 中位 40 s、Publish 中位 **24 s** | 全量验证环提速缩短 prep；发布并发保护 + 幂等（`fff43ca`） | `gh run list --json`（12-22 抓）；`.github/workflows/` |

- 读数纪律：发版链路（含 Tests）与全量验证环是**嵌套**（只读增量：186 s 是本地环，CI Tests 的 259 s 含 CI 环境与全量）；跨环境不排序；workflow/review 本代无新跑 ⇒ 不写 wall time。

---

## 6. 报告三块

### A. 观察名单（老化可见）

| 门 / 机制 | 入选路径 | 已挂 N 代 / N 月 | 历史接住 | 处置方向 |
|---|---|---|---|---|
| （本代无新增） | 层 1 成本候选空；层 2 无 `redundant` | — | — | — |
| 首代 W1（审查分级）/ W3（版本字面量一致性小门） | 首代 campaign 观察名单（runbook §11） | 由 campaign 台账维护，本报告不复制第二真相源 | — | 保留观察 |

- 上代唯一在名单项 G1（`validate_e2e_mocks` + `生成物最新`）已于 2026-12-08 按 §8.2 人工例外退役，不再在观察名单。
- 代际公式：当前代际序号（3，`DeepSeek-V4.1-Flash-1214`）− 首次入榜序号；本代无新增行。
- 本代未产生新候选（成本候选空 + 层 2 无冗余实证）。

### B. 人工拍板候选

> 未满足四护栏，仅供维护者拍板，不进自动减法清单。

| 候选 | 结论强度 | 成本占比 | 守卫语料覆盖/独占 | 层 3 A/B | 证据缺口 | 建议动作 |
|---|---|---|---|---|---|---|
| §4 的 5 个零引用符号（`port_free` / `PROTO_DEFAULT` / `FORCE_SWITCH_VERBS` / `parse_seed_line` / `_scope_at`，源码面） | **双证据齐**（零引用 + 试摘全绿） | n/a（符号级，非门） | n/a | 未跑（源码面不走层 3） | 无（试摘轮 3529 passed） | **已执行**（维护者 2026-12-23 拍板）；落刀 `9573029`；回滚 `git revert 9573029` |
| （门机制候选） | 无 | — | — | 未跑（候选组空） | 层 3 未触发；层 1 门槛被首轮预热抬高 | — |

### C. 自动减法清单

| 候选 | 证据 | 已挂 N 代 / N 月 | 建议动作 |
|---|---|---|---|
| （空） | 四护栏无全满足项 | — | — |

---

## 7. 数据缺口

1. **层 3 未触发**（候选组为空）⇒ 本代没有产出面 A/B 证据、没有种子探针、没有行使登记/返工轮次数据；不得写成「无差异」。
2. **层 1 门槛被首轮预热抬高**：门槛 12.7% > 最高份额 11.2% ⇒ 成本候选 0；去掉首轮门槛落到 5% 时成本候选 11 个（敏感性见 §1.2）。照实记、不降门槛。
3. **层 1 宿主偏差**：为绕开「无 `.git` 副本上 `validate_task_card` 的 `card_untracked` 必红」，layer 1 时临时移出 `.atlas/tasks/`（跑后原样恢复）；`validate_task_card` 基线为 SKIP、份额 0，非真实在岗读数。
4. **层 2 覆盖缺口**：`uncovered` 6（`validate_apply_record`、`validate_incident`、`check_ablation_residue`、`check_e2e`、`evidence_columns_row`、`validate_backend_abi_v2`）；`check_layout` 为非正交 `incomparable`。
5. **`check_e2e`** 非 fast 面，基线 SKIP，未纳入；E2E 真跑是质量面主要缺口。
6. **链路墙钟**：review 管道 / workflow 四步本代无新跑；CI 数据来自 gh API 最近 300 条（覆盖 12-05→12-22），无本地 CI 留存；摩擦账未落刀（`DEF-20261220-01`）。
7. **token**：按 §5 纪律不采集、不归因；`install.py` 更新、facts 迁移与 spec 修引（playground 工作树未提交）会改变被测系统 ⇒ 与上代的可比性有混淆（三指纹已记）。
8. **流程面**：本报告主体按 `ablate_all` 目录 = `atlas_check` 31 机制；`shared/gates.md` 里非 `atlas_check` 的流程门（workflow verify/finish、fact_writeback、closeout_derive、impact_reconcile、atlas_eval、atlas_solution check…）没有进目录，也没有到达率数据；2026-12-23 到达率补查见 §9。

---

## 8. 登记与指针

- 跨代账本登记行：代际 `DeepSeek-V4.1-Flash-1214`｜源仓层 1 + 采纳仓层 1 + 层 2（含源仓 2 条）｜报告文件指针 = 本文件。
- 三指纹：模型 = `DeepSeek-V4.1-Flash-1214`；Atlas 装配 = 源仓 `df28122`（层 1 源）/ 采纳仓 `231d238643e28ef7`（层 1+层 2，对齐后）；任务快照 = 未圈定（层 3 未触发）；rubric = v1（本代未用盲评）。
- 机制目录与全量摘除证据：`~/.atlas-ablation/full/c60e6869e0c2/20261222-193049/`、`~/.atlas-ablation/full/95d564494ec6/20261222-193510/`；层 2 证据：`~/.atlas-ablation/layer2-20261222/`、`~/.atlas-ablation/layer2-20261222-source/`；§2.5 扫描 JSON：`/tmp/atlas_deadscan_20261222.json`；试摘 worktree：`/tmp/atlas-ablate-trial-20261222`（detached at `df28122`）。
- 措辞边界：本报告只记录「当前系统 vs 当前系统减 X」的观测与缺口，不宣称净收益，不从源仓层 1 或单代数据推导退役结论。
- 落刀：`9573029`（§2.5 五符号退役，−30 行 + docs/map 行数锚同步）；语料锚点修 `e80893a`；本报告 + runbook §13 + QUEUE 复核随下一笔 docs 提交入库。

---

## 9. 流程面 · 到达率（2026-12-23 补查）

> 触发：维护者指出「消融测试也要从流程上看看；模型变强之后，有的门是不是不会走到了」；
> 并给参照 = v0.7.0-beta.1 的流程级消融（`e63cd21`：删直填/无 `--requirement` 建卡、无参重跑保指针、
> `split_source=unit`、旧四列 `requirement-items` 读取——整条模式退役，69 文件 +15500/−10387）。
> 数据 = 本机 8 份去重后的 `.atlas/runs/check-events.jsonl`（源仓 + playground + 百炼 v3 / v2前端 +
> 跨网传输父仓与三成员仓；另 4 份 `跨网传输/2026-11-17/atlas-reverify/work/sign-probe/**` 为逐字节副本，
> 去重剔除），共 **905 次 check**，2026-10-23 → 2026-12-23。按当前 31 机制归并（`E2E 真跑（…）` 等
> 动态行按前缀归并；`check_layout` 在 905 次里从未出现行）。

- 证据产物：`~/.atlas-ablation/reach-rate-20261223.json`（每机制计数 + 三态分桶 + 去重文件清单；已排除非当前机制：`validate_prd`、`validate_ac_alignment`、`validate_design_exemptions`、`validate_e2e_mocks`、`生成物最新`、`对齐测试(.atlas/tests)`、`证据列（被引用域）`）。

### 9.1 三态分布

| 态 | 数量 | 机制（出现次数） |
|---|---|---|
| **从未走到**（该行出现时恒 SKIP / N/A） | **9** | 采纳仓口径：`validate_backend_abi_v2`（N/A 14）、`validate_calibration` / `validate_contracts` / `validate_docs_governance` / `validate_incident` / `validate_migration` / `validate_receipt` / `validate_runtime_topology`（7 域门每门 SKIP 49）、`validate_deferred`（SKIP 14）；源仓 SKIP 合计（不计入）见 `~/.atlas-ablation/reach-rate-20261223.json` |
| **走到但从未触发**（有 ok，从未 FAIL/WARN） | **5** | `validate_adopt_facts`（ok 79）、`validate_increment_lineage`（ok 17）、`validate_facts`（ok 3，改名 #103 后短窗；旧名 `validate_prd` 触发过 FAIL 29 / WARN 82）、`执行串行`（ok 144）、`消融残留`（ok 9） |
| **触发过**（曾 FAIL 或 WARN） | **14** | 采纳仓口径：高频：`validate_structure`（WARN 217 / FAIL 3）、`validate_e2e_index`（WARN 99 / FAIL 6）、`validate_task_card`（WARN 23 / FAIL 37）、`check_drift`（WARN 67）、`审查报告形态`（WARN 57 / FAIL 6）、`validate_testids`（WARN 44 / FAIL 15）、`check_version`（WARN 41）、`validate_stack_profile`（WARN 33 / FAIL 1）、`validate_walkthrough`（WARN 23）、`validate_adr`（WARN 22）、`validate_apply_record`（FAIL 6）、`check_e2e`（FAIL 5 / WARN 4）、`check_write_claims`（WARN 5）、`validate_bug_ledger`（FAIL 1）；**源仓自影 2 门另列旁证（不计入采纳仓到达率）**：`check_repo_surface`（源仓 FAIL 3 / WARN 1）、`check_deferred_registration`（源仓 FAIL 16） |

- 合计 9 + 5 + 16 = 30 个机制有行；`check_layout` 全程无行（与层 1「基线无该行」一致）；`evidence_columns_row` 是信息行不是门，未计。
- **口径更正（2026-12-23 双评后）**：上面 905 次含**源仓 626 次 check**——源仓无 `.atlas/validators/`，21 校验器恒「校验器不存在」SKIP（`scripts/atlas_check.py:386-390`）；按 2026-12-23 增补的 SKILL §2 口径（源仓不装 validators 的 SKIP **不计入**到达）剔除源仓后 = **采纳仓 279 次**。有效计数：7 域门（incident / docs_governance / runtime_topology / contracts / receipt / calibration / migration）**每门 49 次 SKIP**（仅 playground 32 + 百炼/v3 17 带这些 validator）；`validate_deferred` **14 次 SKIP**；`validate_backend_abi_v2` **14 次 N/A**（真跑过、自报无前置，非恒 SKIP）。采纳仓分桶 = **9 / 5 / 14**（全量旧口径 9 / 5 / 16；差 2 门 `check_repo_surface` / `check_deferred_registration` 仅源仓自影，不作采纳仓到达率）；`validate_deferred` 域在源仓**在用**（`.atlas/deferred.json` 在场、后置三态是 AGENTS.md 硬规则、`check_deferred_registration` 窗内 FAIL 16），不属「未启用域」。

### 9.2 时间趋势（同 905 次）

| 周 | 跑数 | FAIL 行次 | WARN 行次 |
|---|---|---|---|
| 11-02 | 124 | 9 | 316 |
| 11-09 | 69 | 31 | 211 |
| 11-16 | 60 | 41 | 105 |
| 11-23 | 48 | 5 | 72 |
| 11-30 | 69 | 26 | 136 |
| 12-07 | 173 | 10 | 52 |
| 12-14 | 268 | 7 | 0 |
| 12-21 | 45 | 1 | 8 |

触发在变少；但**跨宿主 / 跨装配版本混算**（12 月跑数多来自源仓自检、大量行 SKIP），只作方向性读数，不作判据。

### 9.3 读法与限制

- **「从未走到」≠「过时拦截」**：9 门的前置物本机仓从未声明过（incident 台账 / contracts / receipt / calibration / topology / backend ABI / deferred / docs governance / migration manifest）——是这些域**没启用**，不是模型不犯错了。
- **「走到未触发」才是「模型变强 → 过时拦截」的假说面**；按四护栏，零触发只是假设，不定案（要验证须走层 2/层 3 或维护者人工例外）。
- **流程门完全不在画面里**：`ablate_all` 目录 = `atlas_check` 的 21 校验器 + 10 内联行；`shared/gates.md` 里非 `atlas_check` 的行（`atlas_workflow.py::cmd_verify` 预算门/覆盖对账、`finish_task` 结构事实新鲜度、`_support/fact_writeback.py` 写回门、`closeout_derive.py`、`impact_reconcile.py`、`atlas_eval.py`、`atlas_solution.py` check 等）既不在消融目录，也没有 `check-events` 到达率数据——本代之前没被量过。
- 本补查**未改任何门/判据**，只把到达情况摊开。
- **固化（2026-12-23）**：该三态口径已写入 `skills/atlas-ablate/SKILL.md` §2 层 1（到达率）与 `research/2026-11-21-ablation-outcome-campaign-runbook.md` §8.1 必含附属节；流程门纳入下一代（C 已拍板，见 §9.4 / §10）。

### 9.4 给维护者的拍板清单

**A. 从未走到 9 门——这些域还要不要？**

| # | 门 | 守什么（一句话） |
|---|---|---|
| 1 | `validate_incident` | Incident 台账（故障案例 / 时间线 / 行动项） |
| 2 | `validate_docs_governance` | 显式文档 / 来源摘要 ⇄ 机器复核账本 |
| 3 | `validate_runtime_topology` | Runtime Topology（Compose/Helm/Kong 源与渲染） |
| 4 | `validate_contracts` | 语义契约 expected / observed / graph |
| 5 | `validate_receipt` | 窄收据 receipt ⇄ base + patch + tree hash |
| 6 | `validate_calibration` | held-out 冻结指纹 ⇄ 校准门槛 |
| 7 | `validate_migration` | `.adapter-out/migration/manifest.json` 迁移代际指针 |
| 8 | `validate_deferred` | `.atlas/deferred.json` 后置项到期 |
| 9 | `validate_backend_abi_v2` | backend ABI v2.1 门（manifest/execution ⇄ AC） |

> 若这些域**不打算用** → 可像 β.1 删直填模式那样整条链删（门 + 契约 + 模板 + 文档）；
> 若**要用** → 标「未启用」保留，等有仓启用再看。
> 注：`validate_deferred` 与 `validate_backend_abi_v2` 较新（2026-12）；源仓 `.atlas/deferred.json` 在场（源仓自检门在用），采纳仓未见对应前置；`backend_test.targets` 无前置。

**B. 走到未触发 5 门——「过时拦截假设」观察**

`validate_adopt_facts`（ok 79）、`validate_increment_lineage`（ok 17）、`validate_facts`（ok 3；旧名 `validate_prd` 曾 FAIL 29 / WARN 82，不算「从未红」）、`执行串行`（ok 144）、`消融残留`（ok 9）。

> 按 §4 过时拦截：零触发只是假设，不定案；若要动，走人工例外（签字 + 回滚）或补「摘掉后质量不掉」的实证。

**C. 流程门（维护者 2026-12-23 拍板：**要** — 本代补做清点见 §10 + 纳入下一代消融目录）**

- **纳入范围（下代清点起点，`shared/gates.md` 非 `atlas_check` 行）**：
  - §2.1 机器门里非 `validators/validate_*` / 非 `tests/test_*` 的 **20** 行（HEAD 6618f6e；12-23 早批 22 行含已退役 anchoring / 预算门 2 行）（`scripts/atlas_check.py` 编排 1 行不计）：`scripts/gen_e2e_scripts.py`、`scripts/refresh_structure.py`、`scripts/gen_testid_stub.py`、`scripts/cli_review_convert.py`（×3）、`scripts/validate_review_report.py`、`scripts/review_scope.py`、`scripts/atlas_eval.py`、`scripts/impact_reconcile.py`、`scripts/atlas_review.py`（×2）、`scripts/closeout_derive.py`、`scripts/atlas_workflow.py::finish_task`、`::cmd_verify`（×3）、`_support/fact_writeback.py`+`cmd_finish`、`scripts/backflow.py`、`scripts/atlas_ledger.py`、`scripts/atlas_solution.py`、`_support/solution.py::requirements_digest`/`waiver_set_digest`、`increment_never_mutates_base`（`scripts/atlas_check.py` 编排行不计）。
  - §2.5 流程门（人 / agent 纪律，非校验器）表 **18** 行（独立审查、校准环、变异证明、用户确认门、走查单确认门、验收走查门、退役三件套、回流原语、可执行性判据本体、留出验证、实现期假设处置、层 3 盲评、trace 查询、消融成本面 等）。
- **数据缺口（下代要先定）**：流程门不写 `check-events.jsonl` —— 没有到达率、没有耗时。本机唯一零星源 = 各仓 `attempts.jsonl`（7 份 / 30 条）：`verify` `no_review_report` 11、`finish` `freshness_fail` 7、`verify` `bug_backflow_pending` 6、`verify` `mechanism_undeclared` 2、`finish` `scope_stale` 2、`verify` `staged_empty` 2。下代要量「到没到 / 红没红」，得先定采集面（非本报告改工具）。
- **清点起点产物**：`~/.atlas-ablation/flow-gate-inventory-20261223.json`（从 `shared/gates.md` 解析的行号与门名）。

---

### 9.5 处置（2026-12-23 维护者拍板后执行）

- **7 域整链退役**：A 表 #1–#7（`validate_incident` / `validate_docs_governance` / `validate_runtime_topology` / `validate_contracts` / `validate_receipt` / `validate_calibration` / `validate_migration`）→ `RFC-20261223-02`，落刀 `eadb794`。
- **`validate_deferred`（#8）接线不删**：`.atlas/deferred.json` 的到期 / 清偿判据（同源 `validators/validate_deferred.py::validate`）并入源仓「后置登记」门——源仓 check 现在输出 `后置账本 open 10｜到期 0｜临期 0`。
- **`validate_backend_abi_v2`（#9）留一代观察**：下代仍 0 启用再判删。
- **B 5 门不删**（过时拦截观察）。

---

## 10. 流程门清点（本代补做，2026-12-23）

> 维护者 2026-12-23：「这次还没消融完，流程门这次不能看吗」——本节 = 本代立即补做的流程门清点；
> 范围 = §9.4 C 的 `shared/gates.md` 非 `atlas_check` 行（§2.1 非 `validate_*`/`test_*` 的 **20** 行 +
> §2.5 流程门 **18** 行 = **38** 行；HEAD 6618f6e 口径，早批 12-23 快照 22+18=40 含已退役 2 行；清单 `~/.atlas-ablation/flow-gate-inventory-20261223.json`，旧快照 `flow-gate-inventory-20261223-e905496.json`）。

**口径**：流程门不写 `check-events.jsonl`（那只记 `atlas_check` 行）；本代只能拿本机仓已有**产物 / 账本**做
「走到过 / 红过」清点。没有统一调用计数与耗时 ⇒ **算不出到达率 / 成本份额**，不进层 1 短名单或层 3；只记能确证的。
证据产物：`~/.atlas-ablation/flow-gate-observations-20261223.json`（去重计数 + 分布）。

### 10.1 有「红过」实证的流程门

| 流程门 / 来源 | 数据源 | 读数 |
|---|---|---|
| `impact_reconcile.py`（impact 对账门） | 37 份 `impact-reconcile.json` | ok 29 / **warn 8** ⇒ 触发 8 次 |
| 审查报告形态类（`validate_review_report.py` / `review_scope.py` / `cli_review_convert.py`） | 41 份去重 `review.json` | PASS 18 / **WARN 15 / FAIL 8** |
| `atlas_workflow.py::finish_task` 结构事实新鲜度前置 | `attempts.jsonl`（7 任务 / 30 条） | `freshness_fail` **7**（charged） |
| `cmd_verify` 缺独立审查报告 | 同上 | `no_review_report` **11** |
| `cmd_verify` + `finish_task` 需求变更/缺陷回推封印 | 同上 | `bug_backflow_pending` **6** |
| `cmd_verify` 机制文档触及申报门（已退役 `558026e`） | 同上（历史快照） | `mechanism_undeclared` **2**（charged） |
| `finish_task` 暂存面/实审面（scope） | 同上 | `scope_stale` **2**（charged） |
| `cmd_verify` 暂存面空 | 同上（含源仓 `TC-06` 1 条；采纳仓 1 条） | `staged_empty` **2** |

- 注：`attempts.jsonl` 只记**失败**的 attempt（不是全量调用）⇒ 只是「红过」的存在性证据，**不能算到达率 / 触发率**。

### 10.2 只在产物里留下痕迹（走到过，无触发记录）

- `dispatch-manifest.json` 40、`impact.json` 38、`prediction-snapshot.json` 40 → 派工 / 影响面流程在走。
- `coverage-matrix.md` 7、`requirement-items.md` 7、`mech-declares.md` 2 → 覆盖对账 / 需求条款 / 机制申报产物存在。
- `anchoring-stats.json` 7 → 行级锚定测量面走过。
- `atlas.solution.yaml` 15（`atlas.solution.lock.json` 2）→ solution 域存在（`atlas_solution.py check` 的输入面）。

### 10.3 无数据（不可判）

`fact_writeback.py` 写回门、`closeout_derive.py`、`atlas_eval.py`、`backflow.py`、`atlas_ledger.py`、`_support/solution.py` digest、`increment_never_mutates_base` 等：本机没有找到调用或触发记录。

### 10.4 结论

- **有「红过」实证的流程门 8 类**（§10.1 八行）→ 按两护栏**不进减法候选**（在干活）。
- **其余流程门无观测面** → 记数据缺口，不等于「没用」；要进层 1 / 层 2 / 层 3 级消融，需先给 workflow 命令加统一的事件行（本代未改工具）。
- 本节不涉及删除，只做「本代能看的看一遍」。

---

## §11 本代自证型流程门退役（2026-12-23，维护者拍板）

- 维护者 2026-12-23 指示「4 个自证型门跟子 agent 探讨，合理全都删了也行」。子 agent 只读评估结论 = **3 删 1 留**：
  1. **删 verify 尝试预算门**（阻断闸 + `verify_attempts_tier` 档位链；保留 `attempts.jsonl` 双轨失败记账与 0/1/2/130 退出码分配，作观测面与流程足迹 `vf_fail` 数据源）。
  2. **整删机制文档机器面**（`verify` 前置触及申报判决门 `mechanism_undeclared` / `mechanism_paths_invalid` + 审查后 WARN 提示族 + `mech-declares.md` 申报面）。
  3. **清 anchoring-stats 残留**（测量面已由 `6e4f1ed` 退役；补 `independent-review.md` / `atlas_review.py` 死指针与 QUEUE 注记）。
  4. **保留 impact 预测 / 对账**：输入是机械事实（`git diff`）非模型自述，有 warn 8/37 实证；观察窗判据按 D79 ④（裁决日起连续 3 单漏报 miss=0 且无同文件重复漏报），无固定日期。
- 纪律承接：`RFC-20261223-03` 门准入（出生证 + 出院证）与每代「到期待复核」三筐。
- 落刀提交 `558026e`（32 文件 +215/−1420；回滚 `git revert 558026e`）；全量 3148 passed / 10 skipped / 0 failed。
