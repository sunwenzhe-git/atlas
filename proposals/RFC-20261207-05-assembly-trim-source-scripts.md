# 提案标题：业务仓 `.atlas/scripts/` 装配减负（源仓运维 / 发版 / 靶场 / 评测脚本回归源包，单源过滤）

> 提案编号：RFC-20261207-05  
> 提案作者：@sunwenzhe（Agent 协作起案）  
> 关联状态：已定案·待验证 (Accepted · Implementing)  
> 影响范围：装配单源 (`install.py`) | 摘要基线 (`scripts/pkg_digest.py`) | 回灌助手 (`scripts/backflow.py`) | CLI 路由 (`bin/atlas.js`) | 门册与实现地图 (`shared/gates.md`, `docs/map/cli.md`, `docs/map/gates.md`, `docs/map/index.md`) | 出厂测试 (`tests/test_assembly_surface.py`, `tests/test_cli_commands.py`)  
> 演进车道：慢车道（`proposals/README.md` §2.1，触及 `scripts/`、`install.py`、`bin/` 与 `tests/`）
>
> 评审留痕：`proposals/REVIEW-20261207-05-assembly-trim-source-scripts.md`（并行双评 `PASS_WITH_CHANGES`，Major×5 / Minor×3 已全数合流）

---

## 1. 现象与取证 (The Problem & Evidence)

`RFC-20261114-01` 已将出厂测试目录 `tests/` 从采纳仓 `.atlas/` 装配集摘除，但 `install.py` 仍对 `scripts/` 执行整目录递归拷贝（`cp_r(SCRIPT_DIR / "scripts", atlas_dest / "scripts")`），`scripts/pkg_digest.py` 仍将 `scripts/` 全量纳入 `.atlas/VERSION` 与 `.atlas/MANIFEST.json` 内容摘要，`scripts/backflow.py` 也全量扫描 `scripts/`。导致所有业务采纳仓每次 `atlas init` / `atlas update` 都被迫装配一批**仅供 Atlas 源仓自己维护、发版、巡检、实验或离线跑分使用的脚本**，既增加副本冗余体积，又在源仓修改这些纯运维/评测脚本时给业务仓制造大量虚假 `装配版本` 漂移噪声。

### 1.1 触发形态（抽象）

* **规则 / 环节**：`install.py` 第 1 步 `pkg_dirs` 装配拷贝（`install.py:584-588`）、`scripts/pkg_digest.py::_assembly_files`（`pkg_digest.py:119-146`）、`scripts/backflow.py::_iter_files`（`backflow.py:45-58`）及 `bin/atlas.js::case 'eval'`（`bin/atlas.js:624-638`）。
* **触发时机**：任意业务采纳仓执行 `atlas init`、`atlas update`、`atlas check`（装配版本对账行）或 `atlas eval` 时。
* **具体行为**：
  1. **13 个零业务仓运行时用途的脚本被无差别拷入 `.atlas/scripts/`（共计 260,250 字节 / 占当前 `scripts/` 57 文件总字节 1,313,074 B 的 19.8%）**：
     - **A 组 · 源仓专属运维 / 发版 / 巡检 / 靶场 / 科研文本取证（10 件，126,310 B）**：
       - `release.py`（28,845 B）：Atlas 自身 npm / GitHub 发版自动化；
       - `changelog_guard.py`（10,477 B）：Atlas 源仓 `CHANGELOG.md` 守卫（仅 `release.py` 调用）；
       - `ledger_snapshot.py`（13,731 B）：Atlas `docs/map/index.md` 与 `shared/gates.md` 派生数字快照生成器；
       - `preflight.py`（9,032 B）：Atlas 源仓 CI / 本地按批测试选择器（依赖 `tests/`、`DESIGN.md`、`docs/map/`）；
       - `duty_signals.sh`（7,721 B）：Atlas 源仓 `duty-review/` 每日巡检只读信号收集器；
       - `promotion_readiness.py`（19,295 B）：Atlas 源仓 `duty-review/` 升室就绪度计算器（仅 `duty_signals.sh` 调用）；
       - `decision_record_check.py`（7,811 B）：Atlas 源仓 `research/decisions/*.md` 齐套检查器（`skills/atlas-ablate/SKILL.md:133` 已明确标注「源仓」）；
       - `text_surface_usage.py`（12,079 B）：Agent 文本面取证脚本（其头部文档注释 `RFC-20261204-01 §2.1` L19 **早已明文声明「本器不装配」**）；
       - `run_playground_benchmark.py`（9,113 B）：源仓合成靶场对照实验，写 `proposals/BENCHMARK-20261119-02-playground.md`；
       - `run_playground_full_workflow.py`（8,206 B）：源仓合成靶场端到端实验，写 `proposals/BENCHMARK-20261119-03-full-workflow.md`。
     - **B 组 · 宿主侧 CLI 评估与召回 campaign 跑分器（3 件，133,940 B）**：
       - `atlas_eval.py`（57,835 B）、`recall_campaign.py`（43,224 B）、`recall_report.py`（32,881 B）。`bin/atlas.js:624-638` 已有回退至 `PKG_ROOT/scripts/atlas_eval.py`；采纳仓运行时链（`atlas_check` / `atlas_workflow` / `atlas_review` / `validators` / `_support` / `skills`）零调用，且旧 `.atlas/scripts/atlas_eval.py` 反而曾多次遮蔽新版 `atlas eval host/campaign`（见 `DESIGN.md:684` 与 `REVIEW-20261126-01`）。
  2. **无效漂移与误报警**：源仓每次改进 `release.py`（如 `RFC-20261207-03`）、`ledger_snapshot.py`、`preflight.py`、`atlas_eval.py` 时，所有业务仓的 `.atlas/VERSION` 即随之变化，`atlas check` 弹出「装配版本过时」WARN，实际 `.atlas/` 所需运行行为零变化。
  3. **全仓扫描与契约一致性**：上述 13 个文件**均不在** `install.py` 的 130 条 `c()` 自检声明中，也**没有任何** `skills/` / `rings/` / `apply/` / `validators/` / `_support/` 通过 `.atlas/scripts/<name>` 或模块导入调用它们。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
# 1. scripts/ 目录 57 文件字节与引用审计（2026-12-07 实测）
All scripts/: 57 files, 1,313,074 bytes
  release.py                       28,845 B | rt=2 (changelog_guard, _support/semver; 源仓发版)
  changelog_guard.py               10,477 B | rt=2 (release.py, _support/line_anchor)
  ledger_snapshot.py               13,731 B | rt=1 (preflight.py)
  preflight.py                      9,032 B | rt=0 (CI/源仓 tests/ 批检)
  duty_signals.sh                   7,721 B | rt=0 (duty-review/)
  promotion_readiness.py           19,295 B | rt=1 (duty_signals.sh)
  decision_record_check.py          7,811 B | rt=0 (SKILL.md:133 明标源仓)
  text_surface_usage.py            12,079 B | rt=0 (自身 docstring L19 明标「本器不装配」)
  run_playground_benchmark.py       9,113 B | rt=0 (写 proposals/BENCHMARK-*.md)
  run_playground_full_workflow.py   8,206 B | rt=0 (写 proposals/BENCHMARK-*.md)
  atlas_eval.py                    57,835 B | rt=2 (bin/atlas.js, recall_campaign.py)
  recall_campaign.py               43,224 B | rt=1 (atlas_eval.py)
  recall_report.py                 32,881 B | rt=1 (recall_campaign.py)
# 小计：13 files, 260,250 B (19.8% of scripts/)

# 2. 对照保留边界（业务采纳仓必需，不动）
# - atlas_apply_seal.py (8,045 B): 成员仓 apply 封条写入口（RFC-20261111-03 §1.3.6）
# - ablate_all.py (26,249 B) / ablation.py (38,129 B): atlas_check 消融残留门 & atlas-ablate 采纳仓实测依赖，且在 install.py c() 自检中
# - repo_surface.py (8,588 B): atlas_check.py::check_repo_surface 编排依赖，仅当 repo-surface.json 在场时加载，否则秒级 SKIP
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

保持 Atlas **单一标准装配口径（不新增分档开关、不拆分新顶层目录破坏既有源仓引用）**，以 `scripts/pkg_digest.py` 为唯一真相源清单，同步收敛拷贝、摘要、回灌与 `atlas eval` 入口：

1. **单源非装配脚本清单（`scripts/pkg_digest.py`）**：
   - 新增常量 `NON_ASSEMBLED_SCRIPTS: tuple[str, ...]`（按字母序排列上述 13 个源仓/宿主专属文件名）及路径判定助手 `is_excluded_assembly_rel(rel: str) -> bool`（内部统一 `rel.replace("\\", "/")` 归一，仅精确匹配 `f"scripts/{name}"`）。
   - `_assembly_files(root)` 过滤掉命中 `is_excluded_assembly_rel` 的文件，使其不进入 `.atlas/VERSION` 与 `.atlas/MANIFEST.json` 摘要口径，从而源仓改动这些运维/评测脚本时不再触发业务仓 `装配版本` 漂移。
2. **存量升级兼容门与直接读盘核对（`scripts/pkg_digest.py::copy_drift`）**：
   - 因 `_assembly_files(root)` 已跳过排除件，若 `copy_drift` 仍直接通过 `manifest(atlas_dest)` 比对就会产生盲区（旧副本本地修改漏检、`baseline_dirs` 缩水、`EmptyAssembly` 退回 `unverifiable`、post-RFC 手工新增被 `rm_rf` 静默删除）。
   - 因此先基于全量 `in_scope` 基线键推导 `baseline_dirs`（再拆分正常基线与排除基线），且对 `NON_ASSEMBLED_SCRIPTS`（当 `"scripts" in expected`）**绕开 `manifest()` 直接读盘核对 SHA-256**：
     - `rel in excluded_baseline`：磁盘缺席或实际 SHA-256 等于旧 `MANIFEST.json` 记录值（未修改的旧残留）⇒ 忽略，不报 `deleted`；若文件（含非普通文件/篡改）哈希不等于记录值 ⇒ 照常记入 `modified` 阻断；
     - `rel not in excluded_baseline` 且 `"scripts" in baseline_dirs`：若磁盘 `.atlas/scripts/<name>` 仍存在（含用户升级后手工放回）⇒ 记入 `added`，防 `rm_rf(.atlas/scripts)` 静默误删；
     - 当旧副本仅含排除基线导致 `manifest(atlas_dest)` 抛 `EmptyAssembly` 时，不退化为 `unverifiable`，改以 `actual = {}` 继续执行上述磁盘核对与常规基线对比。
3. **三端联动同口过滤与路由消影**：
   - **`install.py`**：保留懒加载原则（不在模块顶层导入，避免打断仅拷贝 `install.py`+`_support` 的 `test_atlas_solution.py` 测试）；在 `main()` 步骤 `[1/4]` 拷贝前用 `importlib.util.spec_from_file_location` 加载同源 `scripts/pkg_digest.py` 读取 `NON_ASSEMBLED_SCRIPTS`；`cp_r(src, dst, exclude_root_names=())` 保留 `.DS_Store`/`__pycache__`/`.pytest_cache` 过滤并仅在 `Path(directory).resolve() == src.resolve()` 且 `d == "scripts"` 时跳过这 13 个文件；若升级前 `rows` 命中排除文件，输出额外提示「不走 `backflow` 回灌，确认放弃请手工对比后 `--force`」。
   - **`scripts/backflow.py`**：通过同路径 `pkg_digest.py`（独立模块名或同路径校验复用，免疫跨版本 `sys.modules["pkg_digest"]` 污染及无 `PKG_ROOT/scripts` 入 `sys.path` 场景）获取 `is_excluded_assembly_rel`，在 `_iter_files(base)` 跳过这 13 个 `SOURCE_ONLY` 文件。
   - **`bin/atlas.js` (`case 'eval'`)**：统一直接执行 `path.join(PKG_ROOT, 'scripts', 'atlas_eval.py')`，移除优先命中旧 `.atlas/scripts/atlas_eval.py` 的分支，彻底消除历史 `.atlas/` 副本遮蔽全局 CLI 版本；保留 `package.json.files` 内的 `"scripts"` 并用 `npm pack --dry-run --json` 钉死 `atlas_eval.py`/`recall_campaign.py`/`recall_report.py` 不被否定 glob 排除。
   - **`changelog_guard.DETECT` 口径说明**：B 组 3 件（`atlas_eval.py` 等）仍随 npm `files` 对外分发，故维持 `changelog_guard.DETECT` 对 `scripts/` 的覆盖，修改面向用户的 `atlas eval` 仍按规触发 `[Unreleased]` 检查。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：与其在 `scripts/` 内维护一份黑名单（`NON_ASSEMBLED_SCRIPTS`），不如像 `RFC-20261114-01` 移出 `tests/` 那样，直接把 13 个脚本物理迁出 `scripts/`（如新建顶层 `ops/` 或 `maint/`），彻底避免「目录拷贝却加文件名过滤」的认知负担。
  * *为何本定案胜出*：Atlas 现存大量契约、发布技能（`scripts/release.py`）、巡检文档（`duty_signals.sh`）、CI 配置（`.github/workflows/tests.yml` 调用 `scripts/preflight.py`）、文档锚与数十个测试直接硬编码 `scripts/<name>` 路径；物理搬家需要新增顶层目录到 `repo-surface.json` 并大面积改写既有脚本引用与外部肌肉记忆，纯属高成本搬运。反观在 `pkg_digest.py` 维护单一来源过滤集合（13 行常量 + 三处复用），改动面极小、向后零破坏，同时已有守卫测试钉死「名单内文件必须存在、且不得在运行时/自检面被引用」。
* **备选方案（顺手排除）**：在 `install.py` 引入 `--minimal` / `--full` 装配选项。否定理由：遵守「绝不引入多模式分叉」铁律，只维持唯一标准装配态。
* **证伪条件**：
  - `discriminating_check_1`：`command = "python3 -m pytest tests/test_assembly_surface.py tests/test_install_selfcheck.py tests/test_tools.py tests/test_backflow.py tests/test_cli_commands.py tests/test_governance_wiring.py -q"`，`expected_if_false = 任意既有 CLI/装配/回灌测试或新增边界守卫失败（含 atlas eval 在无 .atlas/scripts/atlas_eval.py 时无法工作，或旧装配含 release.py 时 atlas update 被 copy_drift 误拒）`。
  - `discriminating_check_2`：`command = "分别摘除 pkg_digest/install/backflow 的过滤、或恢复 bin/atlas.js 对 .atlas/scripts/atlas_eval.py 的优先遮蔽后重跑 tests/test_assembly_surface.py 与 tests/test_cli_commands.py"`，`expected_if_false = 对应测试未变红（说明 M300 或 CLI 抗遮蔽回归无效）`。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **兼容性**：
  - 新装配（`atlas init`）：`.atlas/scripts/` 体积减少约 260 KB（13 文件），且全部 `install.py` `c()` 自检与 `skills/*` 引用无损通过；
  - 存量升级（`atlas update`）：`copy_drift` 对未改动过的旧 `NON_ASSEMBLED_SCRIPTS` 放行，`rm_rf(.atlas/scripts)` + 重拷平滑将其清理；若采纳方本地篡改过其中文件，仍显式 WARN + 拒覆；
  - `atlas eval` 边界：CLI 统一走 `PKG_ROOT/scripts/atlas_eval.py`；其中 `atlas eval run` / `gate` 在全局 npm 安装后脱离源仓即可用，`host` / `campaign` 仍须显式 `--harness-root`（或 `manifest.harness.root`）指向含 `.git/` 的 Atlas 源仓；`recall_report.py` 定位为源仓离线分析脚本（不新增 `bin/atlas.js` 入口）。
  - 存量手改排除件摩擦：若旧 `.atlas/scripts/` 曾本地修改过 13 个已退役装配脚本之一，`install.py --update` 会因 `copy_drift` 记 `modified` 而安全阻断，且不再走 `backflow.py` 回灌；已在拦截提示中写明「手工对比后 `--force`」。
  - `changelog_guard.DETECT`：维持覆盖全 `scripts/` 不收窄（原因：`atlas_eval.py` 等仍进 npm 分发面，修改面向用户的 CLI 工具仍应提示补 `[Unreleased]`）。
* **新增必填前置评估（`RFC-20261204-02` §6 T3）**：未在 `validators/` 或 `atlas_check.py::_gate_preconditions` 新增必填字段或前置，不触发 T3 升级兼容问题。
* **长期维护成本**：
  - 后续在 `scripts/` 新增**纯源仓脚本**时，维护者需将其加入 `pkg_digest.NON_ASSEMBLED_SCRIPTS`；若忘记加入，只会多装进 `.atlas/`，**不会导致运行时崩溃**，且可通过 `tests/test_assembly_surface.py` 的启发式/反查边界守卫及时提醒；
  - 若未来将某个原本纯源仓脚本改为采纳仓运行时需要（或反过来从 `NON_ASSEMBLED_SCRIPTS` 移除/删文件），`test_assembly_surface.py` 会直接报错要求同步清单（fail-closed 防死条目）。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **代码逻辑**：`scripts/pkg_digest.py`（新增 `NON_ASSEMBLED_SCRIPTS` / `is_excluded_assembly_rel`；`_assembly_files` 与 `copy_drift` 联动兼容）
- [ ] **代码逻辑**：`install.py`（`cp_r` 对 `scripts/` 接入 `NON_ASSEMBLED_SCRIPTS` 单源过滤）
- [ ] **代码逻辑**：`scripts/backflow.py`（`_iter_files` 跳过 `is_excluded_assembly_rel`，并处理源包/副本同目录加载 `pkg_digest`）
- [ ] **代码逻辑**：`bin/atlas.js`（`case 'eval'` 直接路由至 `PKG_ROOT/scripts/atlas_eval.py`，消除旧 `.atlas/scripts/atlas_eval.py` 遮蔽）
- [ ] **契约与测试防线**：`tests/test_assembly_surface.py`（`NON_ASSEMBLED_SCRIPTS` 存在性、与 `install.py c()` / AST 运行时导入互斥性、fresh 装配排除、改源仓脚本不引起 `VERSION` 漂移、旧基线 `atlas update` 平滑升级与篡改/新增/`EmptyAssembly` 守卫、`backflow` 过滤、`npm pack --dry-run --json` 含 `atlas_eval`/`recall_*` + **M300** 变异钉）
- [ ] **测试防线**：`tests/test_cli_commands.py`（补充 `atlas eval run --help` / `gate --help` 在 `.atlas/scripts/atlas_eval.py` 存在哨兵遮蔽件与缺席两态下均直达 `PKG_ROOT` 的回归断言）
- [ ] **文档与台账同步**：`shared/gates.md`（§2.2 `装配版本` 行登记 **M300**）、`docs/map/cli.md`、`docs/map/gates.md`、`docs/map/index.md`（行号与锚点同步：`ledger_snapshot.py --write`、`refresh_count_anchors.py --write`、`test_map_anchors.py --fix`）
- [ ] **留出验证（§4.5）**：触发——修改 `copy_drift` / `backflow` 拒停门且触达 `duty-review/bugs.md:49`（「装配态残留物与守卫语义未分层」）DR4 同根族；在 §4.5 执行独立升级留出矩阵的 pre-fix 红证与 post-fix 绿证。

---

## 4. 验证与测试结果 (Verification)

* **定向回归**（隔离工作树 `/tmp/atlas-rfc05-work`）：
  `python3 -m pytest tests/test_assembly_surface.py tests/test_backflow.py tests/test_install_selfcheck.py tests/test_cli_commands.py tests/test_atlas_eval.py tests/test_atlas_solution.py tests/test_map_anchors.py tests/test_governance_wiring.py tests/test_tools.py -q` ⇒ **`279 passed in 159.39s`**。
* **M300 四段变异证明**（每项注入 ⇒ 对应钉红 ⇒ 还原逐字节 `cmp` 一致 ⇒ 复绿）：
  - **M300a** 摘 `pkg_digest._assembly_files` 过滤 ⇒ 红：`pkg_digest manifest 泄漏未装配脚本：[13 项]`；
  - **M300b** 摘 `install.py` 的 `exclude_root_names` ⇒ 红：`install.py 仍装配了排除脚本：[13 项]`；
  - **M300c** 摘 `backflow._iter_files` 过滤 ⇒ 红：`backflow 泄漏 SOURCE_ONLY`（13 项）；
  - **M300d** 恢复 `bin/atlas.js` 旧 `.atlas/scripts/atlas_eval.py` 优先分支 ⇒ 红：`旧副本遮蔽了 atlas eval run: rc=42`。
* **快速自检**：`python3 scripts/atlas_check.py --fast` ⇒ **`OK`**（源包开发态：`装配版本` 门 `SKIP` 属旧装配态合法降级；`仓库面治理`/`写面残留` ok）。
* **全量 `npm test`**：本批不重复跑全量（用户已明确「仅跑指定定向测试，全量交由合入后/真实采纳仓验证」）；合入主树后按 `shared/closeout.md` 步骤 2 执行。

### 4.5 留出验证

* **触发面核对**（条件 (b) 触发：改 `copy_drift` / `backflow` 拒停门，路径落入 `duty-review/bugs.md:49`「安装与装配」DR4 同根族）：
  ```text
  $ git diff --name-only
  bin/atlas.js
  docs/map/adapters.md
  docs/map/atlas-map.html
  docs/map/cli.md
  docs/map/gates.md
  docs/map/index.md
  install.py
  scripts/backflow.py
  scripts/pkg_digest.py
  shared/gates.md
  tests/test_assembly_surface.py
  tests/test_cli_commands.py

  $ python3 scripts/closeout_derive.py --diff-base HEAD
  本清单不含语义触发行，正文自查
  本轮改动 14 个文件（atlas 自有对账面 5 个；业务面 9 个，只计条数）
  [自动] 步骤 1 —— 触发：任一工作单元收尾；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
  [自动] 步骤 2 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
  [人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
  [人工] 步骤 5 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
  [人工] 步骤 7 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
  ```
  * **锚 → 路径族映射**：`bugs.md:49`「装配态残留物与守卫语义未分层 / npm 升级链路主场景」→ `install.py`、`scripts/pkg_digest.py`、`scripts/backflow.py`（命中，需留出验证）；`bin/atlas.js`（旧副本遮蔽是同族后果面，计入）；`shared/gates.md`、`docs/map/*`（门册与派生物，不属缺陷族，计外延）；`tests/*`（防线，不属）。
* **留出集**（`/tmp/holdout/`；生产者为**修复前**装配器与源包，未参与本批弱点挖掘，结构与新增测试夹具不可互推）：
  1. 假漂移探针：旧源包仅改 `scripts/release.py` 一行注释；
  2. 旧装配升级：用修复前 `install.py` 生成含 13 件残留的 `.atlas/` 后升级；
  3. 旧残留本地篡改后升级；
  4. post-RFC 精简态手工放回同文件后升级；
  5. 反面包：保留脚本 5 件。
* **pre-fix 红**（修复前代码实跑）：
  ```text
  $ python3 /tmp/holdout/src-pre/scripts/pkg_digest.py /tmp/holdout/src-pre
  before=fc434ef8b0ace81f after=8c9a4d5012eedfae     # 改 release.py 一行 ⇒ 摘要翻转（虚假装配版本漂移）
  $ python3 /tmp/holdout/src-pre/install.py --target /tmp/holdout/proj --update --no-wiring --no-skill
  exit=0
  PRE-FIX: release.py STILL PRESENT                  # 升级后源仓专属脚本仍在 .atlas/scripts/
  ```
* **post-fix 绿**（同一留出集）：
  ```text
  $ python3 /tmp/holdout/src-post/scripts/pkg_digest.py /tmp/holdout/src-post
  before=e1e4c52c95eda1d1 after=e1e4c52c95eda1d1     # 同一改动 ⇒ 摘要不变
  $ python3 /tmp/holdout/src-post/install.py --target /tmp/holdout/proj --update --no-wiring --no-skill
  exit=0
  POST-FIX: release.py removed without --force       # 旧残留平滑清理，未被迫 --force
  ```
  ```text
  # 篡改旧残留 ⇒ 拦截（exit=2）
  ~ .atlas/scripts/release.py
  注：以上含已退役装配的源仓专属脚本，不走 backflow.py；确认放弃后加 --force。
  # post-RFC 手工放回 ⇒ 拦截（exit=2）
  + .atlas/scripts/release.py
  ```
* **反面包**：`atlas_check.py` / `atlas_apply_seal.py` / `ablation.py` / `ablate_all.py` / `repo_surface.py` 5 件在升级后全部在位（无误伤）。
* **三态结论**：**`闭族`**。依据：①判据输出翻转（摘要翻转 ⇒ 不变；升级残留留存 ⇒ 清理）；②变异增量杀伤（M300a–d 四项注入均红、既有钉全绿）；③留出态由修复前装配器生成，结构不可由新增夹具「只改日期串 / 只换通道」得到。残留风险：仅覆盖「带 `MANIFEST.json` 的旧装配」；无 MANIFEST 的极旧装配仍走 `copy_drift` 既有 `unverifiable` 分支，本批未收紧该分支。
* **评审轮次**：并行双路只读评审各 1 轮 + 合流 1 轮（唯一判定记录 = `proposals/REVIEW-20261207-05-assembly-trim-source-scripts.md` + 本节）。
