# 提案标题：Day-0 上手引导收敛、退役 `graph` 模板清理与生态文档对齐

> 提案编号：RFC-20261207-01  
> 提案作者：@sunwenzhe（Agent 协作起案）  
> 关联状态：已定案·已验证 (Accepted & Verified)  
> 影响范围：CLI 入口 (`bin/atlas.js`) | 装配器 (`install.py`) | 模板 (`templates/stack-profile.yaml`) | 只读检查引导 (`scripts/atlas_check.py`) | 门册与实现地图 (`shared/gates.md`, `docs/map/*`) | 文档 (`docs/guide/comparison.md`, `docs/index.md`, `docs/guide/quick-start.md`) | 测试 (`tests/test_day0_ux.py`)  
> 演进车道：慢车道（`proposals/README.md` §2.1，触及 `bin/` / `install.py` / `templates/` / `scripts/`）
>
> 评审留痕：`proposals/REVIEW-20261207-01-day0-ux-and-narrative-sync.md`（并行双评 `PASS_WITH_CHANGES`，Critical×2 / Major×4 / Minor×1 全部合流修订）

---

## 1. 现象与取证 (The Problem & Evidence)

在与 OpenSpec、Superpowers 等主流高 Star 开源方案对比时，Atlas 的核心壁垒（退出码级机器门禁、AST 级 AC 对账、变异自证、独立只读审查）并不输于同类，但在 **Day-0 首次使用体验与对外叙事** 上存在四处可直接核实的高摩擦与漂移：

### 1.1 触发形态（抽象）
* **规则 / 环节**：CLI 帮助面（`bin/atlas.js`）、`atlas init` 装配模板与收尾提示（`install.py` + `templates/stack-profile.yaml`）、`atlas check` 只读引导（`scripts/atlas_check.py`）、对外选型与入门文档（`docs/guide/comparison.md`、`docs/index.md`、`docs/guide/quick-start.md`）。
* **触发时机**：新用户首次 `npm install -g atlas-project-harness && atlas init` 后查看 `atlas --help`、运行 `atlas check --fast` 或阅读官方文档选型时。
* **具体行为**：
  1. `atlas --help` 平铺 24 个命令（含 `classify` / `calibrate` / `receipt` / `contracts` 等高阶/维护者工具），新用户难以一眼识别日常主流程；
  2. `install.py` 与 `templates/stack-profile.yaml` 仍保留已于 2026-11-19 退役（D202）的 `graph: backend: cgc` 注释引导与 `cgc` 安装期探测（甚至硬编码代理示例 `127.0.0.1:7897`），新用户按模板开启会直接命中 `validate_stack_profile` 的退役 `WARN`；
  3. 新装项目内 `stack-profile.yaml` 含 `<产品名>` 占位符，`atlas check --fast` 虽按预期 `fail-closed` 判 `FAIL`，但终端尾部只打印失败列表与 `FAIL (详细错误堆栈已落盘至: ...)`，未清晰告知当前处于「已装配 · 待开户」阶段及唯一建议下一步（运行 `/atlas-apply adopt` 或 `/atlas-apply all`）；
  4. `docs/guide/comparison.md` 版本停留 `0.4.0-beta.9`（当前 `package.json` 为 `0.4.0-beta.28`），未吸收 `ANALYSIS-20261129-03` §3 A 已裁定的「机器可判吸引子」对比叙事；`docs/index.md` 与 `docs/guide/quick-start.md` 仍残留机械替换遗留病句（`"像使用 执行层 一样"`、`"类似 执行层"`、`"在 执行层 中提需求"`、`"在 执行层 中创建任务"`、`"写完代码自动刷新事实"`）。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
1. bin/atlas.js:17-77
   printHelp() 平铺 24 个子命令，未区分日常核心流与进阶治理/评测命令。

2. templates/stack-profile.yaml:37-46 & install.py:777-809
   模板与装配器仍展示/探测 `graph.backend: cgc`（含 `https_proxy=http://127.0.0.1:7897`），
   而 validators/validate_stack_profile.py:220-221 已明确：
   "graph 代码图谱后端已于 2026-11-19 退役（RFC-20261119-01 / D202），请从 stack-profile.yaml 中移除本段"

3. scripts/atlas_check.py:1397-1424
   atlas check 输出结尾仅打印 "FAIL (详细错误堆栈已落盘至: ...)"（:1421）或 "OK"（:1423），
   缺少基于已有 rows 与真实开户产物的「当前阶段 + 建议下一步」收敛提示。

4. docs/guide/comparison.md:147,159 & docs/index.md:78 & docs/guide/quick-start.md:3,50,141
   - comparison.md 两处写 `0.4.0-beta.9`（package.json:3 实为 `0.4.0-beta.28`）
   - comparison.md 尚未并入 ANALYSIS-20261129-03 §3 A「机器可判吸引子」对比口径
   - quick-start.md:3,50,141 写 "像使用 执行层 一样" / "类似 执行层" / "在 执行层 中创建任务"
   - docs/index.md:78 写 "在 执行层 中提需求... 写完代码自动刷新事实"（与 D205 显式刷新矛盾）
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

在不弱化任何现有门禁判据、不破坏向后兼容、不违背框架无关硬约束（`shared/global-rules.md` §1）与零反刍纪律（§14）的前提下，分四块同步收敛 Day-0 体验与对外文档：

1. **CLI 帮助分层与装配收尾引导（`bin/atlas.js`、`install.py`）**：
   - 将 `bin/atlas.js::printHelp()` 重组为三组展示：**日常核心**（`init` / `check` / `workflow` / `change` / `bug` / `review` / `console` / `update` / `upgrade`）、**多仓与迁移**（`solution` / `migrate` / `e2e`）、**高阶治理与评测**（`incident` / `docs` / `topology` / `contracts` / `receipt` / `classify` / `calibrate` / `metrics` / `eval` / `report`）及基础命令（`version` / `help`）。保留全部现有 24 个命令名与既有测试断言关键字（`--profile=audit`、`update`、`upgrade`、`solution`、`缺陷`、`incident`、`docs`、`topology`、`migrate`）。
   - `install.py` 将收尾提示块（原 `:991-1018`）收进 `if not DRY_RUN:`，继续使用单行双引号 `say(...)`（满足 `tests/test_install_selfcheck.py` `SAY_PY_RE` 静态检查），保留 `atlas-apply adopt` 与 `atlas-apply all` 两条开户入口且不含退役环词，并明示 `atlas check --fast` 验证动作。
2. **`atlas check` 阶段感知与下一步只读导航（`scripts/atlas_check.py`）**：
   - 新增纯只读函数 `_onboarding_guidance(root, rows)`（捕获 `LayoutError` / `OSError`，不写盘、不改变任何门禁状态与退出码；**不依赖 `(root / ".atlas").is_dir()`**，因 `_write_check_event` 在输出前已创建 `.atlas/runs/`）：
     - `layout_error`：`项目布局配置` 为 `FAIL` → 引导修复项目根 `atlas.config.yaml` 后重跑 `atlas check --fast`；
     - `uninstalled`：未见装配标志件（`not (root / ".atlas" / "validators").is_dir()` 且 `not (root / ".atlas" / "VERSION").is_file()`）且 `validate_stack_profile` 为 `SKIP` → 通过 `(root / "docs" / "governance" / "repo-surface.json").is_file()` 与 `(root / "install.py").is_file()` 区分「Atlas 源包开发态（全量验证跑 `pytest tests/`）」与「未装配项目（运行 `atlas init`）」；
     - `assembled_unonboarded`：尚无任何开户资产（`prd.md` / `*-prd.md`、`.atlas/spec/structure/_meta.json`、`e2e-index.md` 均不存在），且满足「缺 `stack-profile.yaml` / `validate_stack_profile` 为 `FAIL` 或 `SKIP` / 经 `stack_profile.parse_profile` 解析标量值存在 `<产品名>`、`<app 标识>`、`<相对项目根路径>` 出厂占位符之一（绝不扫 `#` 注释）」→ 依据 `validate_stack_profile` 是否 `FAIL` 分别提示预期 `fail-closed` 阻断或待完成开户核对，引导运行 `/atlas-apply adopt` 或 `/atlas-apply all` 后复跑 `atlas check --fast`；
     - `profile_ready_light`：尚无上述开户资产且 `validate_stack_profile` 为 `ok`/`WARN`（且无出厂占位符）→ 针对 `validate_prd == "FAIL"`（`greenfield` 缺首版 PRD）提示运行 `/atlas-apply all`，否则提示轻档起步可运行 `/atlas-apply` 或 `atlas workflow plan --unit <ID>`；
     - `active`：已有开户资产或其余运行态 → 有 `FAIL` 时引导按上方 `Failures Breakdown` 与诊断日志逐项排查（不改宽断言），全绿时简洁提示收口流程。
   - 文本输出在保留既有 `OK` / `FAIL (详细错误堆栈已落盘至: ...)` 的基础上，**于第 0 列顶格（禁止前导空格，守住 `tests/test_atlas_check.py:222-223`）**输出 `当前阶段:` 与 `建议下一步:` 两行；`--json` 增加可选顶层 `guidance: {"stage", "label", "next_step"}`，确保不命中 `payload_violations`。
3. **清理退役 `graph`（D202）模板与装配探测残留（`templates/stack-profile.yaml`、`install.py`）**：
   - 直接删除 `templates/stack-profile.yaml:37-46` 已退役的 `# graph:` 示例块与 `install.py:777-809` 已退役的 `graph_backend == "cgc"` 探测段（遵守 §14 零反刍，不留历史回声注释）；保留 `validators/validate_stack_profile.py` 对旧项目残留 `graph:` 段的向后兼容 `WARN` 门（保证 `tests/test_stack_profile_graph.py` 全绿）。
4. **文档版本与叙事修订 + 实现地图同步（`docs/`、`shared/gates.md`、`docs/map/*`）**：
   - 更新 `docs/guide/comparison.md` 版本号为当前 `0.4.0-beta.28`（与 `package.json` 一致并注明以 `package.json` 为准），并按 `ANALYSIS-20261129-03` §3 A 并入「散文吸引子 vs 机器可判吸引子」对比视角；
   - 修正 `docs/index.md:78` 与 `docs/guide/quick-start.md:3,50,141` 的机械替换残留与事实偏差（注意不触犯 `VETO_WORDS` 与裸数字 lint）；
   - 同步更新 `shared/gates.md`（登记 **M296 / M297** 与计数占位）与 `docs/map/{index.md,cli.md,gates.md,atlas-map.html}` 的行数/符号锚/测试数/退役 `图谱探测` 描述。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)
* **最强反方论证**：如果追求极致降低 Day-0 摩擦，备选方案是在 `install.py` 中直接扫描 `package.json` / `pyproject.toml` / `pom.xml` 自动生成无占位符的 `stack-profile.yaml`，让首次 `atlas check --fast` 直接返回 `OK`（exit 0）。但该备选被否决，原因有二：① 违反 `shared/global-rules.md` §1（「核心与 `install.py` 不得硬编码具体语言/框架探测逻辑」，框架知识仅归 `adapters/` 与用户确认后的 `stack-profile.yaml`）；② 违反 `shared/global-rules.md` §7 与 `fail-closed` 原则——未经人确认自动猜测 `kind`/`role`/`app_base_url` 会制造「看似绿灯、实则画像失真」的假绿。因此，保持 `fail-closed` 并在 `atlas check` 给出清晰的「未开户预期阻断 + 一句话下一步」才是正解。
* **证伪条件**：
  - `discriminating_check`:
    1. `python3 -m pytest tests/ -q`
    2. `python3 scripts/atlas_check.py --fast`
    3. `python3 scripts/mutation_proof.py`（针对 **M296 / M297** 四段协议：注入 → 红 → 逐字节还原 → 复绿）
    4. `atlas eval host` Tier A（`atlas-playground` 跨仓宿主回归，或若无干净基线/外仓权限则在 §4 如实记录实跑状态）
  - `expected_if_false`: 若任一测试（含 `test_atlas_check.py`、`test_canonical_consistency.py`、`test_map_anchors.py`、`test_install_selfcheck.py`、`test_gate_payload_policy.py`、`test_repo_surface.py`）变红，或占位符模板下 `atlas check` 误报 `OK`，或 M296/M297 注入后不能打红对应断言，即判本方案实现有误。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)
* **兼容性**：`bin/atlas.js` 保留全部现有 24 个子命令与参数；`atlas_check.py` 不改变任何门禁 verdict 与退出码，`--json` 仅增量增加 `guidance` 键；`validate_stack_profile.py` 不动，旧项目含 `graph:` 段仍只报退役 `WARN`。
* **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：本改动**未**在 `validators/` 或 `atlas_check.py::_gate_preconditions` 新增任何必填字段或必填前置，旧资产 100% 兼容。
* **长期维护成本**：`atlas_check.py::_onboarding_guidance` 仅读取既有 `rows` 与布局/profile 解析内核，无新外部依赖或新配置文件；`docs/map/` 随 `ledger_snapshot.py` / `refresh_count_anchors.py` / `test_map_anchors.py --fix` 自动校验。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **契约/文档**：`docs/guide/comparison.md`、`docs/index.md`、`docs/guide/quick-start.md`、`shared/gates.md`、`docs/map/{index.md,cli.md,gates.md,atlas-map.html}`、`proposals/RFC-20261207-01-day0-ux-and-narrative-sync.md`、`proposals/REVIEW-20261207-01-day0-ux-and-narrative-sync.md`
- [ ] **代码逻辑**：`bin/atlas.js`、`install.py`、`templates/stack-profile.yaml`、`scripts/atlas_check.py`
- [ ] **测试防线**：`tests/test_day0_ux.py`（覆盖 CLI 分层帮助、`atlas check` 五态阶段引导输出、第 0 列顶格约束、`--json` `guidance` 与载荷洁净性、退役 `graph` 模板清理 + **M296 / M297** 变异钉）
- [ ] **慢车道验收**：全量 `pytest tests/` + `python3 scripts/atlas_check.py --fast` + M296/M297 变异四段协议 + `atlas eval host` Tier A
- [ ] **留出验证（§4.5）**：不适用（触发面核对：本方案不修改 `validators/` 判据、`shared/` 门禁契约或 `bugs.md` 子族，不涉及门禁放宽/收紧）

---

## 4. 验证与测试结果 (Verification)

```bash
# 1. 定向测试与 Day-0 / 守卫回归
python3 -m pytest tests/test_day0_ux.py tests/test_install_selfcheck.py tests/test_cli_commands.py tests/test_install_profile.py tests/test_stack_profile_graph.py tests/test_canonical_consistency.py tests/test_atlas_check.py tests/test_map_anchors.py tests/test_gate_payload_policy.py tests/test_repo_surface.py tests/test_no_framework_names.py tests/test_bug_workflow_integration.py tests/test_governance_wiring.py tests/test_legacy_migration.py tests/test_apply_wiring.py -q
# => 318 passed in 128.60s

# 2. 全量出厂测试套件
python3 -m pytest tests/ -q
# => 2929 passed, 10 skipped, 14 subtests passed in 845.29s (0:14:05)

# 3. Atlas 快速自检、账本派生与计数锚核对
python3 scripts/atlas_check.py --fast
python3 scripts/ledger_snapshot.py
python3 tests/refresh_count_anchors.py

# 4. 变异证明四段协议（M296 / M297）
# ✅ M296: 注入 rc=1（期望非 0） · 还原 rc=0（期望 0） · 字节一致=True
# ✅ M297: 注入 rc=1（期望非 0） · 还原 rc=0（期望 0） · 字节一致=True

# 5. 跨仓宿主 Tier A 回归（atlas-playground）
python3 scripts/atlas_eval.py host --cases /Users/sunwenzhe/Desktop/atlas-playground/eval-cases.json --harness-base HEAD --harness-cand WORKTREE --harness-root /Users/sunwenzhe/Desktop/atlas --host-root /Users/sunwenzhe/Desktop/atlas-playground --out /Users/sunwenzhe/.gemini/antigravity/brain/d6faf120-6928-4cf1-b1dc-cfe13a7e6b85/scratch/eval-host
# => cases 5   pass2pass=5 pass2fail=0 fail2pass=0 fail2fail=0 anchor_missing=0 new_red=0 new_ok=0   gate_green 14→14
```

* **全量测试结果**：`2929 passed, 10 skipped, 14 subtests passed`
* **自检结论**：`OK`（`当前阶段: Atlas 源包开发态（未在当前仓装配 .atlas/）`）；`派生数字：全对齐`；`计数锚：0 处待写（已对齐）`
* **跨仓宿主回归**：`atlas eval host` Tier A 5/5 `pass2pass`，`gate_green 14→14`

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

不适用（触发面核对：本方案未修改 `validators/` 判据、`shared/` 门禁契约或 `bugs.md` 同根归纳族）。
