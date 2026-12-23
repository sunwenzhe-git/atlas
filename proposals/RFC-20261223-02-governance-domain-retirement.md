# RFC-20261223-02 · 治理能力吸收域退役：7 个从未启用能力域（incident / docs_governance / runtime_topology / contracts / receipt / calibration / migration）

- **状态**：**已落刀（2026-12-23，提交 `eadb794`）**—— 维护者 2026-12-23「按你推荐的来」；草案经执行批同批验证（留出/双评待补）
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **依据**：`research/2026-12-22-ablation-full-report.md` §9（到达率）/ §9.4；`skills/atlas-ablate/SKILL.md` v3.2 三层漏斗
- **维护者约束**：开源项目 ——「我们自己不用不代表别人不用」（2026-12-23）；外部口径见 §1.3
- **档位声明**：**退役执行批**（删除 7 域整链；不含 deferred 接线、不含 backend_abi_v2）
- **拟走车道**：慢车道（`validators/` `_support/` `scripts/` `adapters/` `shared/` `tests/` `docs/`）
- **不做**（同批拍板结论，另批处理）：`validate_deferred` 不删（改接线）；`validate_backend_abi_v2` 留一代观察；5 个「走到未触发」门不删（挂观察）

---

## 1. 现象与取证

### 1.1 触发形态（抽象）

- **规则 / 环节**：2026-11-26 `d9cbb3a`（RFC-20261125-01「治理能力吸收」P0–P5）同批引入 7 个校验器 +
  支撑模块 + schemas + 脚本 + tests：
  `validate_incident` / `validate_docs_governance` / `validate_runtime_topology` /
  `validate_contracts` / `validate_receipt` / `validate_calibration` / `validate_migration`。
- **触发时机**：7 门都是「能力型」门 —— **前置文件不存在 ⇒ SKIP**，不建前置永远不跑。
- **具体行为**：本机 7 个采纳仓 + playground 的 905 次 check 里这 7 门 **0 到达（全 SKIP）**；
  不是「门坏了」，是**这套能力从来没人启用**。

### 1.2 客观证据（本机 HEAD 实测，2026-12-23）

**到达率**（`research/2026-12-22-ablation-full-report.md` §9；8 份去重 `check-events.jsonl`，
905 次 check，2026-10-23 → 2026-12-23）：

- 这 7 门只在新装配里出现 —— 带它们的检查只有 **playground 32 次 + 百炼/v3 17 次 = 49 次**
  （其余 5 个采纳仓 11-17 后没再跑 check、装配停在旧版没有这些 validator；
  `跨网传输` 12-21 升到 22 validator 后还没跑过 check）。
- **49 次里全 SKIP**，原因是 7 个前置从未出现：

| 门 | 前置（缺它即 SKIP） |
|---|---|
| `validate_incident` | `product/incidents/` |
| `validate_docs_governance` | `product/docs/governance.yaml` |
| `validate_runtime_topology` | `.adapter-out/topology.json` |
| `validate_contracts` | `contracts/manifest.json` |
| `validate_receipt` | `.atlas/runs/workflow-receipt.json` |
| `validate_calibration` | `.atlas/runs/governance-calibration.json` |
| `validate_migration` | `.adapter-out/migration/manifest.json` |

- **层 2 守卫语料（2026-12-22，采纳仓宿主）**：`validate_migration` / `validate_docs_governance` /
  `validate_runtime_topology` / `validate_contracts` / `validate_receipt` / `validate_calibration`
  均 `guard_needed`（有坏输入时都会红）；`validate_incident` `uncovered`（宿主无故障素材）。
  ⇒ 门不是坏的，是没人启用。
- **体量**：7 域整链 ≈ **12,081 行**（validator 827 / `_support` 5,154 / `scripts` 800 /
  `adapters/topology_*` 527 / 测试 4,773），另有 9 域合计 15,485 行时含了 deferred/abi 两个保留域。

### 1.3 外部用户口径（开源约束，2026-12-23 实取）

- npm `atlas-project-harness`：近 30 天 **16,098 次下载**（2026-11-22→12-21）、近 7 天 **5,548**
  （12-15→12-21，api.npmjs.org）；GitHub **436 stars / 13 forks**（`gh repo view`，2026-12-23）。
- 这 7 域自 **v0.4.0-beta.12** 起随 **42 个 tag** 发布到 `v0.7.0-beta.1`
  （`git tag --contains d9cbb3a`）——**已公开可得**，不是未发布草稿。
- GitHub issue/PR 搜索 `repo:sunwenzhe-git/atlas` 含 `incident|calibration|receipt|topology|contracts`
  命中 5 条，逐条看全部与该 7 域无关（#81/#82/#106/#32/#80）——**无公开使用迹象**。
- **结论**：无遥测，**无法证明外部没人用**；只能按「破坏性变更公告 + 可 pin 旧版 + 可回滚」处理（§2.3）。

---

## 2. 决策与权衡

### 2.1 核心定案

**把 RFC-20261125-01「治理能力吸收」的 7 个能力域整链退役**（validator + `_support` + `scripts` +
`adapters` + schema + tests + 钩子 + 登记行）。

**不删（同批结论）**：

- `validate_deferred`：`.atlas/deferred.json` 在源仓天天用（AGENTS.md 后置三态），只是源仓 check
  不装 validators ⇒ 该门在源仓永远 SKIP；应改接线（接进源仓自查或并进 `atlas_defer report`），另批。
- `validate_backend_abi_v2`：2026-12-07 才加（两周），留一代观察。
- 5 个「走到未触发」门：按四护栏零触发只是假设；其中 `validate_adopt_facts`（层 1 份额 5.5%）、
  `validate_increment_lineage`（8.6%）列入下轮「摘掉 A/B / 人工例外」立脚点。

#### 2.1.1 删除范围（7 域）

| 域 | validator | `_support` | script | adapter / schema | tests |
|---|---|---|---|---|---|
| incident | `validate_incident.py`（58 行） | `incident.py`（973） | `atlas_incident.py`（197） | `shared/schemas/incident.json`、`incident-timeline-event.json` | `test_incident.py`（635） |
| docs_governance | `validate_docs_governance.py`（62） | `docs_governance.py`（793） | `atlas_docs.py`（97） | `shared/schemas/docs-governance.json`、`docs-governance-event.json` | `test_docs_governance.py`（564） |
| runtime_topology | `validate_runtime_topology.py`（54） | `runtime_topology.py`（616） | `atlas_topology.py`（92） | `adapters/topology_compose.py`（139）/`topology_helm.py`（188）/`topology_kong.py`（200）/`runtime_topology.py`；`shared/schemas/runtime-topology.json` | `test_runtime_topology.py`（807） |
| contracts | `validate_contracts.py`（60） | `semantic_contracts.py`（857） | `atlas_contracts.py`（65） | `shared/schemas/semantic-contracts.json`、`semantic-expected.json`、`semantic-observed.json`、`semantic-graph.json` | `test_semantic_contracts.py`（627） |
| receipt | `validate_receipt.py`（52） | `workflow_receipt.py`（831） | `verify_receipt.py`（39） | `shared/schemas/workflow-receipt.json` | `test_workflow_receipt.py`（723） |
| calibration | `validate_calibration.py`（282） | `classification_contract.py`（369，与 `atlas_classify.py` 共用，另核） | `atlas_calibrate.py`（255） | `shared/schemas/heldout-spec.json` | `test_governance_calibration.py`（492） |
| migration | `validate_migration.py`（259） | `legacy_migration.py`（715） | `atlas_migrate.py`（55） | （代际指针 schema 在 `governance_io` 内） | `test_legacy_migration.py`（925） |

> 共享支撑 `_support/{governance_io,governance_corpus,governance_metrics}.py`、`shared/schemas/governance-common.json`
> 被多域共用（`refresh_structure.py` / `atlas_classify.py` / `atlas_metrics.py` 也有消费者）：
> **不整文件删**，按引用拆除（执行批先 `grep` 复核再动）。
> 混合测试 `tests/test_governance_wiring.py`（P2 接线）、`tests/test_governance_contracts.py`（P0 契约）需删/裁。

### 2.2 最强反方与证伪条件

- **最强反方**：这是开源项目，本机 0 到达不等于外部 0 使用（npm 月下载 1.6 万、436 stars）；
  删掉后外部用了 incident/receipt/contracts 等能力的用户会静默失去保护，且我们无遥测、看不到谁在用。
- **回应**：7 域全部是「前置文件不存在就 SKIP」的 opt-in 能力，没建前置的用户理论上零影响；
  外部确在用的用户可 pin `0.7.0-beta.1` 或更早；删除是 public 的破坏性变更（CHANGELOG 明写 Removed），
  且 `git revert` 一条命令可回滚。若外部有声音，优先照顾真实使用反馈。
- **证伪条件（可判）**：
  1. 发布后 30 天内出现外部 issue/PR/讨论报告依赖这 7 域之一（或本机任一台新采纳仓出现非 SKIP 的
     对应门行）⇒ 立即 `git revert` 恢复该域 + 记 D 行；
  2. 下代到达率表里任一被删域重新出现（有人开始用）⇒ 同上；
  3. 若维护者/外部确认某个域仍要用 ⇒ 该域撤销退役（按域单留）。
- **备选（被否）**：先 deprecate 一版再删（维护成本照付、无信息增量）；
  降级为 WARN（不改“没人启用”事实）；只删部分域（可，但 7 域同批同源，整批更干净）。

### 2.3 兼容性与代价

- **未启用用户**：零影响——无新必填前置、无资产格式变更；`atlas_check` 少 7 个 SKIP 行。
- **已启用用户**：**破坏性变更**。`atlas_check` / `atlas_workflow verify|finish` 里这些钩子消失，
  对应 CLI 子命令消失；需 pin 旧版本或自行 fork 保留。
- **发布口径**（开源义务）：
  - CHANGELOG 新增 `Removed` 段（7 域点名 + 建议 pin `v0.7.0-beta.1` 及之前）；
  - 版本语义：破坏性 ⇒ 走 **0.8.0-beta.1**（按仓内 2026-12-22 约定「只有破坏性大更新才发大版本」）；
  - 回滚：`git revert <退役提交>`（历史在 git，删即退役）；用户侧 = 装旧版。
- **长期维护成本**：−12,081 行；少 7 个 validator + 6 个 `_support` 模块 + 5 张 schema 的维护与
  跨批改动（如 #114 等重构要改它们）的牵连。

---

## 3. 改动面清单（执行批）

### 3.1 删除（7 域专属）

- `validators/validate_{incident,docs_governance,runtime_topology,contracts,receipt,calibration,migration}.py`
- `_support/{incident,docs_governance,runtime_topology,semantic_contracts,workflow_receipt,legacy_migration}.py`
  （`classification_contract.py` 按 `atlas_classify.py` 引用裁剪，不整删）
- `scripts/{atlas_incident,atlas_docs,atlas_topology,atlas_contracts,verify_receipt,atlas_calibrate,atlas_migrate}.py`
- `adapters/{topology_compose,topology_helm,topology_kong,runtime_topology}.py`
- `shared/schemas/{incident,incident-timeline-event,docs-governance,docs-governance-event,runtime-topology,semantic-contracts,semantic-expected,semantic-observed,semantic-graph,workflow-receipt,heldout-spec}.json`
- `tests/{test_incident,test_docs_governance,test_runtime_topology,test_semantic_contracts,test_workflow_receipt,test_governance_calibration,test_legacy_migration}.py`
- `tests/test_governance_wiring.py`、`tests/test_governance_contracts.py`（删或裁到剩余域）

### 3.2 修改（钩子 / 目录 / 登记 / 计数）

- `scripts/atlas_check.py`：`VALIDATORS` 21 → 14（删 7 项）；`_gate_preconditions` 删 7 条；
  特判分支（`:392-445` 一带的 runtime_topology / 治理 7 门专项）；错误码映射删 7 域.
- `_support/workflow_finish.py`：拆掉 governance 消费段（imports L30–41；L1149–1193；L1253–1308；
  L1365；L1423–1451 的 receipt 钩子；L1481；L1528 等 ~150 行）。
- `scripts/atlas_workflow.py`：拆 `runtime_topology`（L1167–1187 等）、`docs_governance` /
  `incident`（L1455–1503 一带）、`workflow_receipt`（L85 `create_workflow_origin`）钩子。
- `scripts/atlas_continue.py`：拆 incident / topology / receipt / semantic 引用。
- `scripts/refresh_structure.py` + `install.py`：topology chain 与装配自检中 7 域引用。
- `shared/gates.md`：删 7 行登记（§2.1 行 + 计数占位 `〔数:校验器=21〕` → 14 由派生器改写）；
  `shared/single-source.md` / `shared/layout.md` / `shared/independent-review.md` 等契约文本引用。
- `tests/test_ablation_guard_corpus.py`：`VALIDATORS` 常量 / `REQUIRED` 删 7 项；
  `tests/ablation_corpus/cases.json`：删 7 门 case（`validate_incident`/`...`）与 `layer1_shortlist` 引用。
- `tests/platform_skips.json` + `tests/fixtures/platform_collected/*.json`：删测试文件后按实时
  `--collect-only` 重写（四轨）与 baselines。
- `docs/map/{index,gates,atlas-map.html,...}`：行数锚 / 符号锚 / `〔数:校验器=14〕`（`ledger_snapshot --write`
  + `test_map_anchors --fix` + 手改行数声明）；`docs/guide/*`、`README*`、`DESIGN.md` 引用。
- `CHANGELOG.md` / `docs/guide/changelog.md`：`Removed` 段 + 建议 pin `v0.7.0-beta.1`。

### 3.3 计数 / 夹具同批

- `scripts/ledger_snapshot.py --write`（校验器数、`最大单件行数` 等）；`tests/test_map_anchors.py --fix`；
  installer golden 重录（`RFC-20261103-04-installer-golden` 8 场景，随装配面变化）；
  `tests/test_canonical_consistency.py` 派生计数。

---

## 4. 验证与测试（执行批）

- 全量：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 tests/run_parallel.py`
  + `tests/test_install_selfcheck.py`。
- 定向：`tests/test_map_anchors.py`、`tests/test_canonical_consistency.py`、`tests/test_ablation_guard_corpus.py`、
  `tests/test_platform_skips.py`、`tests/test_ablate_all.py`。
- 负断言核实：删掉的 7 个门对应的测试/断言同步删；不得留悬空引用（全仓 grep 7 域关键字清零）。
- 留出验证：不适用（非门判据修复，属能力退役；按 §2.2 证伪条件跟踪）。
- 验证命令与结果回填本节（执行后）。

---

## 5. 执行与回滚

- 执行批提交（消息）：`refactor(retire): 治理能力吸收 7 域整链退役（RFC-20261223-02）`；
  同批 docs/计数/夹具更新。
- 回滚：`git revert <该提交>`；用户侧 pin `v0.7.0-beta.1` 或更早。
- 复核期限：发布后 30 天（§2.2 证伪条件 1）；到期无反馈 ⇒ 集合归档。


---

## 6. 执行记录（2026-12-23）

- **落刀提交**：`eadb794`（`refactor(retire): 治理能力吸收 7 域整链退役（RFC-20261223-02）`）。
- **实际执行范围**（比 §3 初稿多出的连带面，均因共用 `validate_calibration` 账本）：
  - 追加删除：`scripts/atlas_classify.py`、`scripts/atlas_metrics.py`、`_support/classification_contract.py`、
    `_support/governance_metrics.py`、`_support/governance_corpus.py`、`shared/schemas/governance-common.json`；
    `_support/governance_schema.py` 删 `validate_receipt` / `validate_topology` 两个死函数。
  - 文档连动：`shared/gates.md` 删 7 门行 + 3 处文本；`shared/stack-profile.md` 删 `topology` 类别（4 处）；
    `templates/stack-profile.yaml` 删 `topology: null`；`shared/single-source.md` 删 2 处死指针；
    `bin/atlas.js` 帮助与 8 个 case（`incident/docs/topology/contracts/receipt/classify/calibrate/metrics`）+
    `migrate` 只保留 `facts`；`docs/map/*` 行数/计数锚与 html 快照同批刷新。
  - 测试/夹具：删除 9 个治理测试文件 + `test_atlas_workflow.py` 8 条治理钩子用例 + `test_refresh_facts.py` 2 条
    topology 用例；`test_bug_workflow_integration.py` 2 条改断言（去 origin/receipt）；`test_day0_ux.py` 帮助
    命令列表；`ci_smoke.list` 去 2 行；`tests/run_parallel.py` 权重去 3 项；`tests/ablation_corpus/cases.json`
    去 7 门 case（32→25），`test_ablation_guard_corpus.py` VALIDATORS 21→14，`test_ablate_all.py` 计数 31→24；
    四轨 `platform_collected` 3539→3200 + `platform_skips.json` 模块清单/`baselines` 同步；安装器 golden 重录 8/8。
- **验收**：
  - `ATLAS_TEST_ENV=macos uv run ... python3 tests/run_parallel.py`：**3190 passed / 10 skipped / 14 subtests / 0 failed（129.41s）**。
  - `python3 scripts/atlas_check.py --fast`：OK；`tests/test_map_anchors.py`、`test_canonical_consistency.py`、
    `test_platform_skips.py`、`test_ablation_guard_corpus.py`、`test_ablate_all.py`、`test_install_selfcheck.py` 全绿；
    install golden `--check --installer install.py` 8/8 PASS。
- **对外公告**：`CHANGELOG.md` 新增 `[Unreleased]` 破坏性变更行（建议 pin `v0.7.0-beta.1` 或更早；`git revert eadb794` 可回滚）。
- **回滚**：`git revert eadb794`。
- **复核期限**：发布后 30 天（§2.2 证伪条件）。
- **后续接线（2026-12-23 同批）**：`validate_deferred` 不删——其 `validate` 同判据并入源仓「后置登记」门（源仓 check 输出 `后置账本 open/到期/临期`）；`validate_backend_abi_v2` 留一代观察。
