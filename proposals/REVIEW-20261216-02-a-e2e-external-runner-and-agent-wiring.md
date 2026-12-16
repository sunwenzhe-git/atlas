# REVIEW-20261216-02-a：独立评审 A（RFC-20261216-02 v1）

> 对象：`proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md`（草案 v1 冻结稿）
> 评审方式：只读独立评审，先只读提案写复述，再核对仓库代码与只读实验
> 裁决：**修后通过**

## 独立复述

（本节仅依据 `proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md` 正文复述，不掺入仓内代码。）

1. **按该提案描述的现有系统工作方式**：
   - E2E 环与 `node-playwright` + 浏览器单轨强耦合：`validate_stack_profile.py` 仅允许 `e2e.runner` 为 `None` 或 `"node-playwright"`；`gen_e2e_scripts.py` 强制 `app_base_url`、`app_login`、页面路由和 Playwright 动词表并生成 `.spec.ts`；`validate_e2e_index.py` 强制页面表路由以 `/` 开头并套用 Playwright 动词校验；`validate_testids.py` 对 0 前端 testid 报 `WARN`；`atlas_check.py` 硬查 `.spec.ts`、HTTP 可达、`pw_runner` 与 Chromium；`atlas_verify.py` 仅解析 `.atlas-run/results.json`；`e2e_console.py` 仅按 `playwright.config.ts`/`.spec.ts:<line>` 点跑；`_support/workflow_finish.py` 的 `check_e2e_precondition` 只读 `e2e-index.md`。
   - 仓内虽有 `backend_abi_v2`（提供 `result`/`result_command`/JUnit XML 解析），但无 `E2E-ID` 安定索引与人工复核链、未接 `workflow finish`、无靶场就绪前置（服务未起会判 `[TEST] 执行失败`）、`backend_exec_v2.py` 会先 `unlink(report_path)` 再用 `mtime` 判新鲜度导致无法直接消费 CI 先行产出的静态报告，且 `execution` 记录无版本/环境标识。
2. **该提案提议做什么**：
   - 保持 `e2e-index.md` 主表列结构不变（使 `workflow_finish` 自动生效），将 `e2e.runner` 扩展为闭集 `node-playwright`（缺省）|`external`|`hybrid`。
   - 在 `stack-profile.yaml` 新增 `e2e.external.targets[]` 槽位（`name`、`target_env`、`probe_tcp`、`probe_command`、`command`、`result`/`result_command`），不内置各语言/协议适配器，而是通过契约与技能指引宿主 AI 在项目内编写薄适配脚本。
   - 索引页面表 `路由` 允许 `external:<target>`；`atlas-case` 块新增标量 `exec_ref`（活跃外部用例一对一绑定，禁复用）和可选 `runner: external`，归属 `external:` 或声明 `runner: external` 的用例必填 `id`/`pages`/`precondition`/`intent`/`exec_ref`，豁免 `testid:` 与 Playwright 动词/`R3`/`R11` 检查。
   - `gen_e2e_scripts.py` 对 `external:` 分片不发射 `.spec.ts`，改为写出 `.atlas-external-manifest.json`；`external` 模式下跳过 Playwright 配置/setup/hold/teardown 生成及 `app_base_url`/`app_login` 阻断检查。
   - 复用 `_support/backend_exec_v2.py` 的逐用例执行结构，补充批级信封（`schema_version: 2`、`source`、`target_revision`、`target_env`、`executions[]`）及四条防假绿硬门：① 探针先于执行/采信（失败记 `SKIP` + `env_not_ready`）；② 活跃 manifest 100% 覆盖核对（缺 `exec_ref`/重复 `test_id` 判 `FAIL`，`skipped`/`blocked` 不判 `green`）；③ 版本与环境新鲜度门（纯读取静态 `result` 须带非空 `target_revision`、前缀匹配 `HEAD` 且非豁免工作区无未提交业务改动、`target_env` 匹配、本地跑 `command` 须 `mtime >= run_started_at`）；④ `source == "manual"` 拒绝判 `ok`。
   - 更新 `atlas_verify._draft_from_results` 合并外部结果回填、`e2e_console` 适配无 `app_base_url`/无浏览器展示与徽标，以及 `shared/gates.md`（严守 `E2E 真跑` ≤ 1600 字符上限）、`DESIGN.md`、`CHANGELOG.md`、`docs/map/` 与安装包 golden。

---

## Critical

### C1. 外部报告格式与「复用 `_support/backend_exec_v2.py`」声明及冻结契约 `backend-abi-v2.json` 硬冲突，且 `result_command` 缺新鲜度封口

- **事实依据**：
  - 提案 §0（`RFC-20261216-02:26`）、§2.1(4)（`:111-132`）、§3（`:199`）提出直接复用 `_support/backend_exec_v2.py` 的结构与解析原语（「不造第三套不兼容格式」），并在批信封中要求 `outcome` 闭集为 `passed | failed | skipped | error | blocked`（`failed`/`error` 带失败原因；`skipped`/`blocked` 带 `reason`）。
  - 仓内现行契约 `shared/schemas/backend-abi-v2.json:73-84` 对 `execution` 定义了 `"additionalProperties": false`，`outcome` 枚举仅为 `["passed", "failed", "skipped", "error"]`（**无 `"blocked"`**），允许属性仅为 `kind, schema_version, test_id, outcome, skip_reason, duration_ms`（**无 `reason`，也无失败原因字段**）。`_support/backend_abi_v2.py:33,237-250` 与 `_support/backend_exec_v2.py:290` 直接对该 schema 强校验（`_schema_errors(rec)`）。若新模块经 `backend_exec_v2` / `abi.parse_execution` 解析，所有 `outcome: "blocked"` 或携带 `reason`/失败原因字段的记录都会在 schema 层直接报错崩溃。
  - 同时，`_support/backend_exec_v2.py:109-126`（`_records_from_payload`）和 `:224-296`（`_produce_into`）会丢弃 JSON 顶层对象，只返回 `records` 列表（`ProduceResult.execution`），无法读出批信封字段 `schema_version`、`source`、`target_revision`、`target_env`；其支持直读的 `.ndjson`/`.jsonl`/JUnit `.xml`（`_support/backend_exec_v2.py:212-221`）亦无批级信封载体。
  - **新鲜度假绿漏洞**：提案 `:142,145` 仅对「未配 `command` 且非 `result_command` 实时产出的 CI 报告」强制要求 `target_revision`，且仅在「配置了 `command`」时校验 `mtime >= run_started_at`。当项目仅配置 `result_command`（省略 `command`）且该适配脚本读取的是磁盘上陈旧的 CI XML/JSON 报告时，**既免除了 `target_revision` 校验，又无 `mtime` 检查**，陈旧报告可静默判绿。
- **修改要求**：明确在契约与实现层将「外部 E2E 报告信封」从冻结的 `backend-abi-v2` schema 解耦（新增独立 schema 如 `shared/schemas/e2e-external-report.json` 或明确仅复用 `_support/backend_exec_v2.py` 的文件/命令 IO 原语而绕过 `abi.parse_execution`），统一 `skip_reason`/`reason` 字段名；并规定仅当配置了本地实时执行的 `command` 时才豁免 `target_revision` 必填（纯 `result_command` 读取已有制品时同样强制要求 `target_revision` 校验）。

### C2. `atlas_verify` 将 `E2E 真跑 = SKIP (env_not_ready)` 判为 `ok`，导致陈旧快照回填 `green` 假绿及当日整批短路

- **事实依据**：
  - `scripts/atlas_check.py:1491` 仅在 `rows.failed`（即存在 `status == "FAIL"`）时返回退出码 `1`；当靶场探针失败、`E2E 真跑` 返回 `SKIP`（`skip_reason: env_not_ready`，`scripts/atlas_check.py:1071-1074`）时，`atlas_check.py` **退出码为 `0`**。
  - `scripts/atlas_verify.py:120`（`step_run`）仅以 `pr.returncode == 0` 判 `"status": "ok"`，随后无条件进入 `step_backfill(root)`（`:247,403`）与 `write_archive(root, report)`（`:411`）。
  - 提案 §2.1(5)（`:151`）把外部结果落盘到 `.atlas/runs/e2e-external-results.json` 供 `atlas_verify._draft_from_results` 读取，却**未规定**：① `check_e2e` 走 `SKIP`/`FAIL` 时必须清理或作废上一次残留的 `.atlas/runs/e2e-external-results.json`；② `atlas_verify` 在 `E2E 真跑` 为 `SKIP` 时不得执行回填、也不得写出 `<日期>-verify/` 留档。
  - **连锁假绿路径**：
    1. 若之前跑过一次生成了 `.atlas/runs/e2e-external-results.json`，随后停掉靶场再跑 `atlas_verify` → `check_e2e` 报 `SKIP env_not_ready` 并退出 `0` → `step_backfill` 读取**上一轮残留快照**把 `e2e-index.md` 回填为 `green` 并落档 PASS；
    2. 即便无残留快照，停掉靶场跑一次 `atlas_verify` 后，`:411` 仍创建 `product/e2e/reviews/<YYYY-MM-DD>-verify/`；当日随后拉起靶场重跑 `atlas_verify` 时，命中 `:375`（`if archive_dir(root).is_dir():`）整批**零执行短路通过**，与提案 §4.5 留出夹具 1 声称的「停掉 socket 判 `env_not_ready` → 补全后 `atlas_verify` 回填 `green`」流程直接冲突。
  - 此外，`scripts/atlas_verify.py:263` 传给 `_draft_from_results` 的参数是 `lay.e2e_run_dir`（`_support/layout.py:119-120` 固定为 `e2e_scripts_dir / ".atlas-run"`），而非 `root`；且 `hybrid` 模式下 Playwright 自 D194（`scripts/gen_e2e_scripts.py:3074`）默认输出到 `/tmp/atlas-e2e/<repo>/current/results.json`，提案未说明 `_draft_from_results` 如何在 `hybrid` 下同时兼容 D194 路径与外部快照并校验两轨均未处于 `SKIP`/`FAIL`。
- **修改要求**：补齐三处硬约束：① `check_e2e` 任何 `SKIP`/`FAIL` 入口均须先清除旧 `.atlas/runs/e2e-external-results.json`（或快照携带 `run_id` / 由 `atlas_verify` 校对本轮 `rows` 中 `E2E 真跑` 状态）；② `atlas_verify` 在 `E2E 真跑` 为 `SKIP` 时，**禁止执行 `step_backfill` 且禁止写 `<日期>-verify/` 留档**（至少在无任何真实通过结果时不得短路后续复跑）；③ 明确 `_draft_from_results` 接口变更及 `hybrid` 双源合并/缺一处理口径（与 `tests/test_atlas_verify.py` 现有调用对齐）。

### C3. 用例级 `runner: external` 与页面级 `external:<target>` 边界冲突，造成 `node-playwright` 绕过守卫及 `validate_e2e_index` 必红门矛盾

- **事实依据**：
  - 提案 §2.1(3)（`:97`）只写了「`e2e.runner == "node-playwright"` 时出现 `external:` 路由直接 `FAIL`」，却未禁止在 `atlas-case` 块内写 `runner: external`；同时 `:100-102` 允许「归属 `external:` 路由 **或** 声明 `runner: external`」的用例豁免 `testid:`、`step:`/`expected:` 动词表与 `R3/R11` DOM 检查。
  - **假绿/崩溃触发面**：
    1. **守卫绕过**：在 `e2e.runner == "node-playwright"` 项目（或 `hybrid` 项目的普通 UI `/` 页面）中，用例只要在 `atlas-case` 块内写 `runner: external`，即可绕过 `validate_e2e_index` 的 `testid:`、`step`/`expected` 动词、`R3`/`R11` 检查；而 `gen_e2e_scripts.py`（按 `:106` 仅对 `external:` 分片跳过 `.spec.ts`）仍会尝试把该分片编进 `.spec.ts` 导致崩溃或遗漏执行。
    2. **混合分片分裂**：若允许 UI `/` 路由页面内混入 `runner: external` 用例，则 `validate_testids.py`（提案 `:98`「跳过所有 `external:` 归属的分片」）与 `gen_e2e_scripts.py`（按页面分片生成 `.spec.ts` vs `.atlas-external-manifest.json`）在分片粒度上互相打架；跨页用例 `pages:` 同时包含 `/` 页与 `external:` 页时，`validate_e2e_index.py:1782-1813`（`R10 跨页终态断言落首列页`）与 `:1041-1064`（`反向视图一致`）行为未定义。
    3. **校验器门禁自相矛盾**：提案 `:101-102` 规定外部用例必填 `id/pages/precondition/intent/exec_ref`，`step`/`expected` 为**选填**可读说明；但现行 `validators/validate_e2e_index.py:1814,1816,1889,1944` 对 `not exp`（`expected 非空且无占位`）与 `len(exp) < 1`（`断言数 ≥ 1`）一律判 `FAIL`，且 `:1646,1655`（`goto` 路径门）、`:1836-1846`（`持久化写复断言` 扫 `WRITE_TID_WORDS`）、`:1850`（`步骤非二选一`）、`:1852`（`I18N_HINTS` 会误咬 gRPC/CLI 大写错误码如 `ERR_INVALID`）会误伤选填自然语言说明的外部用例，提案未给出这些门的分流清单。
- **修改要求**：收口为「严格按页面表 `路由: external:<target>` 分轨」（或在 `node-playwright` 下连带禁写 `runner: external` 且禁止 UI 页与 external 用例混片），并逐条列出 `validators/validate_e2e_index.py` 中对外部用例豁免 vs 保留的精确 check 行清单（含 `expected` 选填时对 `expected 非空` / `断言数 ≥ 1` / `goto` / `R3` / `R10` / `R11` / `I18N_HINTS` / `WRITE_TID_WORDS` 的处置）。

---

## Major

### M1. `_support/stack_profile.py::parse_profile` 无法解析 `e2e.external.targets[]` 嵌套对象列表

- **触发条件**：在 `product/stack-profile.yaml` 写入提案 §2.1(2)（`:76-86`）格式的 `e2e.external.targets[]`（`- name: ...` 后跟多行缩进字段 `target_env` / `probe_tcp` / `command` / `result`）并经 `parse_profile()` 解析。
- **已检查的上游守卫**：
  - `_support/stack_profile.py:34`：`_E2E_SUBBLOCK_KEYS` 仅包含 `("app_login", "seed", "mock", "review", "session_preset", "query_preset", "targets")`，不含 `"external"`。
  - `_support/stack_profile.py:134-161`：仅对 `section == "backend_test"` 特判了 `- name:` 开头的对象块列表；在 `section == "e2e"` 分支下，`- name: grpc-service` 会命中 `m_item`（`:153-161`）被当成纯字符串 `"name: grpc-service"` 追加进列表，其后的 `probe_tcp:`/`result:` 等字段会落入 `indent > 2` 的通用映射分支（`:183-203`）挂到上层字典而非该 target 对象内。
  - `tests/test_shared_kernel.py:114-131` 仅测试了 `backend_test.targets[]`，未覆盖 `e2e.external.targets[]`。
- **修改要求**：提案 §3 虽已列出 `_support/stack_profile.py`，需明确将 `parse_profile` 的 `e2e.external.targets[]` 对象块列表解析能力（及 `tests/test_shared_kernel.py` 黄金期望扩展）纳入改动设计，并约束未知键拒收口径。

### M2. `e2e.runner` 扩三态及 `external`/`hybrid` 下游消费面存在多处未列入提案的硬编码守卫与功能断裂

- **触发条件**：在 `external` / `hybrid` 模式下运行 `validate_testids`、`gen_e2e_scripts`、`atlas_check`、`e2e_console`（含 Web UI）或跑源仓既有出厂测试 `test_validators.py` / `test_canonical_consistency.py` / `test_install_selfcheck.py`。
- **已检查的上游守卫与具体缺口**：
  1. `tests/test_validators.py:2977-3025`（`test_stack_profile_runner_single_track_gate`）：硬断言 `set(gen.RUNNERS) == {"node-playwright"}`（`:2989`）及检查项名 `"e2e.runner 枚举（单轨）"`（`:3017-3024`），提案 §3/§4 未说明同步改写该守卫。
  2. `validators/validate_testids.py:172,606,640-727`：在 `external` 模式下，当无 `frontend`/`fullstack` app 时 `has_src`（`:606`）已早退 `N/A`；但**在 `hybrid` 模式下** `has_src` 为 `True`，`PAGE_ROW`（`:172`）不认 `external:` 路由而 `attr_pages`（`:642-643`）仍把 `{p.stem for p in cases.glob("*.md")}` 全部并入 `attr_pages`，导致 `external:` 分片被拉入 `shard_ids` 并在 `:703`（`unimplemented`）和 `:724`（`已实现` 无前端 testid ⇒ `WARN`）误报。
  3. `scripts/gen_e2e_scripts.py:606-613,2633-2641,3029-3045,3251-3255,3442-3448`：`page_urls`（`:610`）正则仅匹配 `/` 开头路由，会导致 `miss_route`（`:2637`）对 `external:` 页面报错 `exit 2`；`退役页清扫`（`:3029`）在 `runner == "external"` 时若未扫旧 `.spec.ts`（或切回 `node-playwright` 时未扫旧 `.atlas-external-manifest.json`），会残留陈旧产物；且 `external` 纯外部模式下 `:3251`（`.atlas-trace-policy.json`）与 `:3442`（`_support/hooks.ts`）仍会无条件落盘，提案均未说明是否豁免/清理。
  4. `scripts/atlas_check.py:453-480`（`check_serial_execution`）与 `:1005-1217`（`check_e2e`）：`external` 模式下不生成 `playwright.config.ts`，`check_serial_execution` 会报告 `SKIP（无 playwright.config.ts（E2E 资产未建））` 而非适用态说明；`check_e2e` 未说明 `--page <slug>` 传入外部页/UI 页在 `hybrid` 下的路由，也未说明 `hybrid` 下两轨状态合并与 `e2e-summary.json`（`:1177`）格式。
  5. `scripts/e2e_console.py` 与 **`templates/e2e/console/app.js`**（后者完全未进提案 §3）：
     - `templates/e2e/console/app.js:38,112,260,330-336` 以 `canRun()`（依赖 `sources.app.configured`，即 `app_base_url`）与 `S.nodeids[c.id]` 控制执行按钮及 `⚠ 无 node id` 告警；
     - `scripts/e2e_console.py:247-295`（`_script_inventory`/`scripts_hash`）包含 `.json` 后缀，会把 `.atlas-external-manifest.json` 算进 `scripts_hash`，而 `case_fingerprints`（`:330`）只扫 `*.spec.ts`；`Handler._run`（`:2237-2263`）与 `Runner.start`（`:1582-1601`）硬依赖 `app_base_url`、`nodeids`、`auth_state.preflight`、`resolve_pw` 和 `pw_runner.probe_browser`；`page_routes`（`:739-756`）只收 `/` 开头路由；`snapshot()`（`:872-894`）未输出 `runner` / `exec_ref`。
  6. `templates/stack-profile.yaml`（`:39,47`）与 `_support/solution.py:2151` 仍写死单轨 `runner: node-playwright`；`tests/test_canonical_consistency.py:144-206` 强制检查模板键与契约正文字段引用均须在 `shared/stack-profile.md` §2 声明。

### M3. 多靶场（`e2e.external.targets[]` > 1）的 `test_id` 作用域隔离与部分就绪/部分失败聚合规则缺失

- **触发条件**：同一项目在 `e2e.external.targets[]` 声明 ≥2 个靶场（如提案 §4.5 留出夹具 2 的 `grpc-service` + `cli-tool`），两靶场分别执行并各自输出报告，或其中一靶场探针失败/测试失败、另一靶场通过。
- **已检查的上游守卫**：`scripts/atlas_check.py:1005-1217`（当前无多外部靶场执行循环与聚合逻辑）、`validators/validate_e2e_index.py:1391-1404`（当前 `e2e.targets` 仅服务 UI 路由映射，不覆盖外部靶场）。
- **具体缺口**：
  1. **跨靶场 `test_id` 碰撞与串门**：若不按 `target` 维度隔离比对（即仅用全局 `executions[].test_id == exec_ref`），`target A` 报告中恰好同名（或误包含）的 `test_id` 可能顶替 `target B` 未跑出的用例；重复 `test_id` 判定也应说明是「同靶场内重复」还是跨靶场隔离。
  2. **部分就绪 / 部分失败优先级**：若 `target A` 失败（`FAIL`）而 `target B` 探针未就绪（`env_not_ready`），`E2E 真跑` 门行必须 `FAIL`（不得被 `target B` 的 `SKIP` 掩盖）；若 `target A` 通过而 `target B` 停机，是整门记 `SKIP` 还是允许回填 `target A`、并在汇总中分别呈现？提案需给出确定性合取/优先级规则。
  3. **纯离线 CI 模式与探针的关系**：当 omitted `command`（纯 CI 离线报告）时，若该 target 同时未写 `probe_tcp`/`probe_command`，提案需明文允许跳过探针；而若配置了本地 `command` 却未配置任何 `probe_*`，应说明是否允许或视为配置缺口（否则重演 `env_not_ready` 误判 `FAIL`）。

### M4. 版本新鲜度门（`sha_matches_prefix` 短前缀漏洞 + `product/` 整目录豁免）存在防假绿绕过口

- **触发条件**：① 外部报告携带单字符或过短 `target_revision`（如 `"c"` 匹配 `HEAD` 的 `"c73c3d6..."`）；② 目标项目使用自定义 `atlas.config.yaml` 资产根（非 `product/`）或仅修改了 `product/e2e/cases/*.md`、`product/stack-profile.yaml`、`product/e2e/scripts/` 适配脚本而未提交。
- **已检查的上游守卫**：
  - `scripts/refresh_structure.py:909-911`：`sha_matches_prefix(cur, old)` 实现为 `bool(old) and (cur == old or cur.startswith(old) or old.startswith(cur))`，既无最小长度校验（1 字符即命中 ~1/16），也允许反向 `old.startswith(cur)`。
  - `_support/layout.py:62-172`：项目资产根由 `atlas.config.yaml` 解析，不一定叫 `product/`。
- **修改要求**：① 外部报告 `target_revision` 校验不得裸用无长度约束的 `sha_matches_prefix`，须强制 `^[0-9a-fA-F]{7,40}$` 且仅允许 `cur_head.startswith(target_revision.lower())`（或 `cur_head == target_revision`）；② 脏树豁免面应按 `load_layout(root)` 精确收窄到只读/运行/输出产物（如 `.atlas/`、`.adapter-out/`、`<e2e_reviews_dir>/`、`<e2e_index>` 若由回填改动等），**不得整目录豁免 `product/`**（至少 `cases/*.md`、`stack-profile.yaml` 与适配器/执行脚本改动必须触发过期拦截）；③ 非 git 仓库下消费静态 `result` 文件无法核对 `HEAD`，至少应 `WARN` 披露「非 git 仓无法验证版本新鲜度」。

### M5. `shared/gates.md` `E2E 真跑` 行只剩 2 字符余量且引用了不存在的 `e2e_console` 行，同时漏列装配自检同步面

- **触发条件**：按提案 §2.1(5)（`:155`）与 §3（`:195`）更新 `shared/gates.md`，或新增 `_support/e2e_external.py` 后未同步更新 `install.py`。
- **已检查的上游守卫**：
  - `tests/test_gate_registry.py:18,42-45`：`E2E_CAP = 1600`。实测当前 `shared/gates.md:103` 的 `| \`E2E 真跑\` | ... |` 行总长已达 **1,598 字符**（仅余 **2 字符**）。提案未给出该行压缩/迁移策略（按 `shared/global-rules.md:124` §13 须把历史叙事移出到 `DESIGN.md`）。
  - `shared/gates.md:41-215`：全表**不存在 `e2e_console` 登记行**（`e2e_console` 相关内容仅作为指针附在 `E2E 真跑` 行内）。
  - `tests/test_install_selfcheck.py:99-183` 与 `install.py:925-955` + `scripts/ledger_snapshot.py:151-156` + `tests/test_canonical_consistency.py:293-330`：新增 `_support/e2e_external.py` 必须在 `install.py` 补 `c(...)` 自检条目，并随批重算 `shared/gates.md` / `DESIGN.md` / `docs/map/` 中的 `〔数:自检声明=...〕` 与 `〔数:共享内核=...〕`（及调整 `docs/map/` 行数/锚）。

---

## Minor

1. **框架名零出现纪律提醒（`shared/global-rules.md:8` §1）**：提案正文 `:90` 举例了 `Go/Ginkgo/gRPC`、`Rust`、`Playwright`；落刀修改 `rings/e2e/reference.md`、`validators/`、`shared/`、`templates/` 时，严禁把 `Ginkgo` / `Go` / `Rust` 等具体语言/框架名写入正文或错误提示（仅 `e2e.runner` 枚举值 `node-playwright` 属既定例外）。
2. **`_support/case_block.py` 对 `exec_ref` 的行内注释与字符边界**：`_support/case_block.py:95` 对标量键自动调用 `strip_inline_comment(v)`（`_support/stack_profile.py:57` 仅在 `#` 前有空白或行首时才视为注释）。这意味着类似 `pkg/file.go#TestFoo` 或 `suite#case` 的 `exec_ref` 不会被截断，而 `exec_ref: foo # note` 会被正常剥注释——建议在契约中明写此特性并补单测覆盖（含空白禁止检查）。
3. **安全与边界细节补齐**：
   - `result` 路径必须复用项目根相对 POSIX 路径检查（禁绝对路径、`..`、反斜杠及越界 symlink）并保留 `10MB` 上限（参考 `_support/backend_exec_v2.py:70-76,213`）；
   - `probe_tcp` 解析 `host:port` 时需用 `rsplit(":", 1)` 并支持 IPv6 `[::1]:port`，端口号限定 `1..65535`；
   - `source` 字段在提案 `:147` 写了「缺省在契约层面拒收或明确要求写明 `auto`」，建议二选一写死为**必填且缺失即 `FAIL`**（避免默认补齐造成隐式宽容）。
4. **`gen_e2e_scripts.py` 跨模式切换残留清理**：从 `node-playwright` 切到 `external` 时应清理旧自动生成的 `*.spec.ts`/`playwright.config.ts`；从 `external` 切回 `node-playwright` 时应清理旧 `.atlas-external-manifest.json`。
5. **未登记「后置措辞」检查**：已对照 `_support/deferred.py`（`GATE_RE` / `UNREGISTERED_RE`）逐行扫描 `proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md`，**0 处命中**。

---

## 核对通过项

以下提案引用的仓内位置、行为描述与约束均经逐行核对确认准确：

1. `validators/validate_stack_profile.py:228-236`：`e2e.runner` 现行仅接受 `None` 或 `"node-playwright"`（单轨）。
2. `scripts/gen_e2e_scripts.py:86,2186-2201,2280-2296,2637-2687`：`RUNNERS = {"node-playwright": ".spec.ts"}`，且强制 `app_base_url`、`app_login`（退出码 `NOT_READY = 3`）、页面路由及 `ACTION_VERBS`/`ASSERT_VERBS`。
3. `validators/validate_e2e_index.py:994-1006,1426-1430`：页面表强检 `route.startswith("/")`，且对所有 `step`/`expected` 校验 Playwright 动词表。
4. `validators/validate_testids.py:704-727`：扫描 0 个 testid 报 `WARN`，`已实现` 页无 frontend testid 报 `WARN`。
5. `scripts/atlas_check.py:982-1136`：`e2e_readiness` 与 `check_e2e` 强查 `.spec.ts`、HTTP `_url_reachable`、`pw_runner.resolve` 与 `pw_runner.probe_browser`。
6. `scripts/atlas_verify.py:155-191`：`_draft_from_results` 仅解析 `run_dir / "results.json"`（Playwright JSON）。
7. `scripts/e2e_console.py:739-798,1348-1396,1582-1601`：`page_routes`、`read_sources`、`node_ids`、`resolve_pw`、`Runner.start` 耦合 `app_base_url` / `.spec.ts:<line>` / `pw_runner`。
8. `_support/workflow_finish.py:575-622`：`check_e2e_precondition` 只读 `e2e-index.md` 主表 `E2E_MAIN_COLUMNS`（`用例ID | 页面 | 中文标题 | 类型 | 关联AC | 需求 | 状态 | 状态原因 | 分片`），与提案保持主表列不变的设计兼容（`red`→`FAIL`、`skipped`→`SKIP`、`green`/`blocked`→`PASS`）。
9. `_support/backend_exec_v2.py:246-252,268-285` 与 `shared/schemas/backend-abi-v2.json:73-84`：现状确实存在 `report_path` 先 `unlink()` 与无靶场就绪探针、无版本/环境信封的缺口。
10. 提案 §2.2 否决备选合理：不把 `E2E-ID` 强塞进 `backend_abi_v2`、不在核心内置语言框架生成器（符合 `shared/global-rules.md` §1）、不单纯靠放宽 `#100` `api` 掩盖非浏览器验收需求。

---

## 路径交叉检查与 §4.5 复核

按 `shared/independent-review.md` §9 触发 (b) 口径，重跑两条只读命令（注意：本仓工作树当前未提交修改属于同日另一批 `RFC-20261216-01`，`RFC-20261216-02` 为尚未落刀的未跟踪草案 `proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md`）：

### 原始命令与输出

```text
$ git diff --name-only
.atlas/deferred.json
CHANGELOG.md
_support/workflow_finish.py
_support/workflow_plan.py
_support/workflow_receipt.py
docs/map/adapters.md
docs/map/atlas-map.html
docs/map/cli.md
docs/map/gates.md
docs/map/index.md
duty-review/QUEUE.md
duty-review/WATCHLIST.md
duty-review/bugs.md
install.py
proposals/RFC-20261103-04-installer-golden/ablation-active.json
proposals/RFC-20261103-04-installer-golden/dry-run-fresh.json
proposals/RFC-20261103-04-installer-golden/fresh.json
proposals/RFC-20261103-04-installer-golden/guard-dirty.json
proposals/RFC-20261103-04-installer-golden/guard-untracked.json
proposals/RFC-20261103-04-installer-golden/harness.py
proposals/RFC-20261103-04-installer-golden/invalid-config.json
proposals/RFC-20261103-04-installer-golden/missing-layout.json
proposals/RFC-20261103-04-installer-golden/update.json
scripts/atlas_workflow.py
scripts/preflight.py
scripts/refresh_structure.py
scripts/release.py
shared/gates.md
tests/test_atlas_workflow.py
tests/test_bug_workflow_integration.py
tests/test_day0_ux.py
tests/test_preflight.py
tests/test_refresh_facts.py
tests/test_release_gate.py
tests/test_workflow_receipt.py
```

```text
$ python3 scripts/closeout_derive.py --diff-base HEAD
本清单不含语义触发行，正文自查
本轮改动 44 个文件（atlas 自有对账面 16 个；业务面 28 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

### 「锚 → 路径族」交叉映射（对照 `duty-review/bugs.md`）

1. **当前工作树 `git diff`（非本 RFC 落刀，属并行/前序批 `RFC-20261216-01`）**：
   - 触及 `install.py` / `proposals/RFC-20261103-04-installer-golden/*` / `scripts/release.py` → 命中 `## 安装与装配`；
   - 触及 `scripts/refresh_structure.py` → 命中 `## structure 事实抽取`；
   - 触及 `_support/workflow_*` / `scripts/preflight.py` / `shared/gates.md` → 命中 `## 自感知上报`。
   - 误报说明：上述 diff 均不代表本 RFC 实现改动。
2. **本 RFC §3 规划改动面（`validators/validate_{stack_profile,e2e_index,testids}.py`、`scripts/{gen_e2e_scripts,atlas_check,atlas_verify,e2e_console}.py`、`_support/{case_block,stack_profile,e2e_external}.py`、`shared/gates.md`、`install.py`）**：
   - → 命中 `## E2E（契约用例 / 生成器 / 校验器）`：
     - **同根归纳①**（`#19/#20/#23/#R2`「契约新增字段或守卫面与生成器实现不同步」）：正是本评审 **C3 + M1 + M2** 暴露的核心风险（`runner: external` 用例级与 `external:` 页面级未对齐、`e2e.external.targets[]` 解析缺位、`validate_testids`/`gen_e2e_scripts`/`e2e_console` 各自绕路）。
     - **同根归纳③**（`#24/#25/#28/#29/#30`「生成链的默认值与判据不足以代表真实运行条件」）：正是 **C2 + M2 + M3 + M4** 的根因（`atlas_verify` 仅看 `atlas_check` exit 0、`sha_matches_prefix` 单字符匹配、`result_command` 缺新鲜度、多靶场部分失败未判）。
     - **同根归纳②**（节拍类，600ms 落定/连发吞击）与 `bugs.md:46`「栈起没起探针盲区」：纯外部执行器节拍与深度就绪探针由项目侧 `probe_command` 与薄适配承担，须在 `skills/atlas-e2e/SKILL.md` 中提示 AI 勿用 TCP 通断替代业务接口就绪。
   - → 命中 `## 安装与装配`（新增 `_support/e2e_external.py` + `golden` 重录）：须同步 `install.py` 自检。
   - → 命中 `## 自感知上报`（「判据可被形态/措辞/配置满足」）：如单字符 `target_revision` 与空/旧快照假绿（见 C1/C2/M4）。

### §4.5 留出验证评价

1. **缺三态正式结论**：本 RFC 尚未落刀，§4.5（`:218-225`）设计了两例「独立留出端到端夹具」，但未按 `shared/gates.md` §2.5 / `shared/independent-review.md` §9 明确声明预期三态归属（`闭族` / `未闭族` / `单案修复（无留出集）`）。
2. **留出集覆盖缺口（未能覆盖 `hybrid` 与多靶场失败面）**：
   - 留出 1（模拟 Go/gRPC socket 夹具）只覆盖了单一 `external` 靶场；
   - 留出 2（`cli-tool` 与之共存）只覆盖了双靶场正例共存，**未覆盖**「`hybrid`（UI + external 同索引）」、「多靶场一挂一通/跨靶场 `test_id` 碰撞」、「`atlas_verify` 在 `env_not_ready` 后同日重跑不得被留档短路」三条高危场景（见 C2/C3/M3）。
3. **落刀期复放要求**：待实现落刀后，留出验证必须补全 `hybrid` 夹具与多靶场部分失败夹具，并现场重放给出三条独立性证据（pre-fix 红 / post-fix 绿的**判据输出翻转**、注入 M336–M340 之外的退化变异证明**增量杀伤**、夹具构造与 `tests/test_*.py` **结构不可达**）。

---

## 建设性替代

1. **外部执行报告与 `backend_abi_v2` 解耦（对应 C1）**：
   - 方案：不强行复用 `abi.parse_execution()` 与 `shared/schemas/backend-abi-v2.json`（已冻结 P0 且 `additionalProperties: false`），而是新增独立的 `shared/schemas/e2e-external-report.json`（含批级信封 `schema_version`、`source`、`target_revision`、`target_env` 与含 `blocked`/`reason` 的 `executions[]`），`_support/e2e_external.py` 只抽取或共用 `_support/backend_exec_v2.py` 的低层命令/文件读取辅助，不走 `abi.parse_execution()`。
   - **代价**：新增产物 1 份 schema 文件（`shared/schemas/e2e-external-report.json`）及 `install.py` 自检登记 1 条；不新增运行期调用与人工操作，避免破坏冻结的 ABI v2.1 契约。
2. **收敛为纯页面级 `external:<target>` 分轨，取消用例级 `runner: external` 覆盖（对应 C3）**：
   - 方案：规定外部用例**只能**归属到页面表 `路由` 列为 `external:<target>` 的分片页，取消 `atlas-case` 块内的 `runner: external` 标量覆盖；`node-playwright` 下出现 `external:` 路由或 `exec_ref` 一律 `FAIL`。
   - **代价**：当项目同一逻辑页面既有 UI 又有原生 CLI/gRPC 验收时，需在 `e2e-index.md` 页面表多建一个 `external:<target>` 逻辑页名（如 `orders-grpc`）承载外部用例，增加约 1 个索引页行与分片文件；换取 `validate_testids`、`gen_e2e_scripts`、`e2e_console` 与 `R10` 的完全正交分流，彻底堵死借用例级字段绕过 UI 守卫的通道。

---

# REVIEW-20261216-02（第二轮定向复核）：RFC-20261216-02 v2

> 复核对象：[RFC-20261216-02-e2e-external-runner-and-agent-wiring.md](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md)（草案 v2）  
> 对照基线：[REVIEW-20261216-02-a-e2e-external-runner-and-agent-wiring.md](file:///Users/sunwenzhe/Desktop/atlas/proposals/REVIEW-20261216-02-a-e2e-external-runner-and-agent-wiring.md)、[REVIEW-20261216-02-b-e2e-external-runner-and-agent-wiring.md](file:///Users/sunwenzhe/Desktop/atlas/proposals/REVIEW-20261216-02-b-e2e-external-runner-and-agent-wiring.md)  
> 复核方式：只读核对提案正文与仓库源码（零文件写入、零变更命令）

---

## 复核摘要

v2 提案（[RFC-20261216-02-e2e-external-runner-and-agent-wiring.md](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L1-L295)）已实质性吸收并闭环首轮双评的全部 **Critical** 与 **Major** 阻塞项：

1. 通过新增独立 `shared/schemas/e2e-external-report.json` 解耦了已冻结的 `shared/schemas/backend-abi-v2.json`（`additionalProperties: false` 且无 `blocked`），并堵死了纯 `result_command` 省略 `target_revision` 的新鲜度假绿漏洞；
2. 取消用例级 `runner: external` 覆盖，收敛为页面表 `external:<target>` 单轨分流，同步补全了 `validate_e2e_index.py`（`page_rows` 正则、`needed`、豁免清单、同靶场 `exec_ref` 唯一性与禁混页）、`validate_testids.py`、`gen_e2e_scripts.py` 与 `check_serial_execution`；
3. 补齐了 `_support/stack_profile.py` 嵌套对象列表解析、多靶场按 `target` 隔离与 `FAIL > SKIP > PASS` 聚合、7–40 位 SHA 前向匹配及不豁免 `product/` 的脏树判定、`atlas_verify.py` 遇 `E2E 真跑` `SKIP/FAIL` 立即停环禁回填/禁留档、`payload_violations` 安全载荷策略、`shared/gates.md` 1,600 字符上限拆压方案以及 `install.py` / `tests/test_validators.py` / `e2e_console.py` + `templates/e2e/console/app.js` / §4.5 第三例 `hybrid` 夹具。

本轮复核**未发现新的 Critical 或 Major 级阻塞问题**；仅在 v2 新增细节中核出 **5 项 Minor 实现/口径边界**（JUnit 直读缺信封来源、`atlas_verify._parse_rows` 空格分词陷阱、`_support/stack_profile.py` 内联列表 `adapter_paths: [...]` 解析、`e2e_console.case_review_state` D198 早退与 `Runner.start` 预检、分批 `M###` 登记与 `atlas_defer` 提示措辞），可在落刀前或各批实现中直接消化。

---

## 首轮意见逐条核验

| 首轮条目 | 来源 | v2 修订落点 | 核验结论 |
|---|---|---|---|
| **报告契约冲突 + `result_command` 新鲜度缺口** | A-C1 / B-M3, B-C2.2 | [RFC-20261216-02 §1.2, §2.1(4)](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L48-L56) 与 [L128-L163](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L128-L163) | **已关闭**（附 1 项 Minor：JUnit 直读分支缺信封字段来源）。新建 `shared/schemas/e2e-external-report.json`，不改 [backend-abi-v2.json](file:///Users/sunwenzhe/Desktop/atlas/shared/schemas/backend-abi-v2.json#L73-L84)；统一使用 `executions[].reason` 与五态 `outcome`；明确仅本地执行 `command` 可免 `target_revision`，纯 `result_command` 同样强制校验 `target_revision`。 |
| **`atlas_verify` 在 `SKIP` 时读旧快照假回填并当日短路 + D194** | A-C2 / B-C2.3 | [RFC-20261216-02 L153, L165, L176-L177](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L153-L177) | **已关闭**（附 1 项 Minor：`_parse_rows` 分词实现注意点）。`check_e2e` 起跑先清 `.atlas/runs/e2e-external-results.json` 且失败/`SKIP` 不写；`atlas_verify` 见 `E2E 真跑` 为 `SKIP`/`FAIL` 停环（不走 [step_backfill](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L247-L339) 与 [write_archive](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L341-L345)）；[_draft_from_results](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L155-L191) 改传 `root` 并兼容 D194、fallback `lay.e2e_run_dir`（保 [test_atlas_verify.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_atlas_verify.py#L60-L78) 兼容）与外部快照。 |
| **用例级 `runner: external` 与页面级 `external:<target>` 冲突 + `validate_e2e_index` 豁免边界** | A-C3 / B-C3.2, B-M1, B-M2 | [RFC-20261216-02 §2.1(3)](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L104-L119) | **已关闭**。取消用例级 `runner: external` 覆盖，严格按页面表 `external:<target>` 分轨；禁 `/` 与 `external:` 混用；补齐 `page_rows` 正则、必填五字段、`exec_ref` 同靶场唯一性及精确保留/豁免子门清单。 |
| **`_support/stack_profile.py::parse_profile` 不解析 `e2e.external.targets[]`** | A-M1 / B-C1 | [RFC-20261216-02 L76-L79, L226](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L76-L79) | **已关闭**（附 1 项 Minor：`adapter_paths` 行内列表解析细节）。明确扩 `_E2E_SUBBLOCK_KEYS`（[stack_profile.py](file:///Users/sunwenzhe/Desktop/atlas/_support/stack_profile.py#L34)）并在 `e2e.external` 下支持 `- name:` 嵌套字典列表与双侧键白名单。 |
| **下游硬编码与同步面遗漏（`validate_testids` / `gen_e2e_scripts` / `atlas_check` / `test_validators` / `templates` / `solution.py`）** | A-M2 / B-C3.2, B-M5 | [RFC-20261216-02 L120-L126, L169-L174, L209, L224, L229, L241](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L120-L174) | **已关闭**。对照 [validate_testids.py](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_testids.py#L172-L195)、[atlas_check.py `check_serial_execution`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L453-L481)、[atlas_check.py `payload_violations`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L149-L209)、[test_validators.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validators.py#L2977-L3025) 与 [solution.py](file:///Users/sunwenzhe/Desktop/atlas/_support/solution.py#L2150-L2158)，全部纳入清单。尤其外部行 `command` 置空而命令/输出进 `detail`/`output`（且过滤 `FORBIDDEN_PAYLOAD_PATTERNS`）完全符合 [payload_violations](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L185-L209) 校验口径。 |
| **多靶场 `test_id` 隔离、部分就绪/失败聚合与无探针离线模式** | A-M3 / B-C2.1 | [RFC-20261216-02 L135, L150, L153-L165](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L150-L165) | **已关闭**。信封增必填 `target` 并匹配归属靶场；按靶场独立核对 manifest；聚合定死 `FAIL > SKIP > PASS`；仅「离线 `result` 且未配 `command` 与 `probe_*`」允许跳过探针；活跃用例报告为 `skipped` 定死为 `FAIL`。 |
| **短 SHA 绕过与硬编码 `product/` 脏树豁免** | A-M4 / B-C2.2 | [RFC-20261216-02 L162](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L162) | **已关闭**。强校 `^[0-9a-fA-F]{7,40}$` + 前向匹配 `cur_head.startswith(...)`；非 git 仓无 `command` 离线报告直接 `FAIL`；复用 [load_local_dirty_paths / declared_dirty_hit](file:///Users/sunwenzhe/Desktop/atlas/scripts/refresh_structure.py#L955-L978) 与 [半暂存判定](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L733-L745)，且**不复用**含 `assets_root` 的整目录豁免，只豁免 `.atlas/`、`.adapter-out/` 与 `<e2e_reviews_dir>/`。 |
| **`shared/gates.md` 1,600 字符上限、不存在的 `e2e_console` 行与 `install.py` 自检** | A-M5 / B-C3.1, B-M5 | [RFC-20261216-02 L182-L183, L209, L223, L240](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L182-L183) | **已关闭**（附 1 项 Minor：分批 `M###` 登记顺序）。明确把 [shared/gates.md:103](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L103)（当前 1,598 / 1,600 字符，[test_gate_registry.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_gate_registry.py#L18)）的旧叙事下沉至 `DESIGN.md`，保全部 `M###`（通过 [check_pin_registration](file:///Users/sunwenzhe/Desktop/atlas/tests/test_canonical_consistency.py#L430-L455)）与 `≤1,600`；移除不存在的 `e2e_console` 门行；将 `_support/e2e_external.py` 与 `shared/schemas/e2e-external-report.json` 纳入 [install.py](file:///Users/sunwenzhe/Desktop/atlas/install.py#L840-L954) `c(...)` 自检与 `ledger_snapshot.py --write`。 |
| **`e2e_console` 指纹、单条控制、`source: manual` 定级与 `_fail` 摘要** | B-M4 / A-Min3 | [RFC-20261216-02 L92, L95, L164, L177-L181](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L177-L181) | **已关闭**（附 1 项 Minor：D198 早退与 `Runner.start` 细节）。新增 `adapter_paths[]` 与配置命令摘要入 `case_review_state`；`run_case_command` 走 `ATLAS_EXTERNAL_EXEC_REF` 环境变量、未配时禁用伪单条按钮；`source: "manual"` 定死 `FAIL`；[atlas_verify._fail](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L423-L438) 补读外部失败明细。 |
| **Minor 项与 §4.5 三态 / `hybrid` 留出夹具 + 零框架名 + 后置扫描** | A-Min1–5, §4.5 / B-Min1–7, §4.5 | [RFC-20261216-02 L89-L102, L112, L258-L268](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L258-L268) | **已关闭**。已声明 `未闭族` 并补全第 3 例 `hybrid` + 4 类负向留出夹具；`probe_tcp` / 路径安全 / 超时 / `source` 必填 / 模式切换清理 / 零框架名原则均已明确。 |

---

## 新发现问题（Critical / Major / Minor，若无明确写无）

### Critical
无。

### Major
无。

### Minor

1. **`result` 直指 JUnit XML 时的信封必填字段与 `reason` 来源未闭合（[RFC-20261216-02 L150-L151](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L150-L151)）**：
   - v2 L150 要求报告满足 `e2e-external-report.json`（含必填 `schema_version`、`target`、`source`，且 `failed`/`error`/`skipped`/`blocked` 必须带非空 `reason`）；L151 仍保留「`result` 指向 JUnit XML 文件，仅借助 `_support/backend_exec_v2` 的 `_parse_junit` 读取逐条记录并要求显式声明 `target_revision`」。
   - 核对 [_support/backend_exec_v2.py:163-209](file:///Users/sunwenzhe/Desktop/atlas/_support/backend_exec_v2.py#L163-L209)：`_parse_junit()` 只产出 `list[dict]`（无 `target`/`source`/`target_revision` 信封），且仅在 `skipped` 时写入 `skip_reason`（**不会**在 `failed`/`error` 时提取 `reason`）；同时 `targets[]`（L87-L96）也没有 `target_revision` 配置键。
   - **建议**：落刀时二选一收口——要么规定 `result` 与 `result_command` **统一只接收 `e2e-external-report.json` 信封 JSON**（AI 编写的薄 `result_command` 仍可内部调用 `_parse_junit` 并补齐信封与失败 `reason`），要么明文约定 JUnit XML `<testsuite><properties>` 承载体及失败文本到 `reason` 的映射。

2. **`scripts/atlas_verify.py` 的 `_parse_rows` 空格分词陷阱（[RFC-20261216-02 L176](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L176)）**：
   - 核对 [scripts/atlas_verify.py:94-123](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L94-L123) 与 [scripts/atlas_check.py:1464-1467](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L1464-L1467)：`step_run` 默认无 `--json` 跑 `atlas_check.py`，文本输出行形如 `  SKIP E2E 真跑（六页） ...`；而 `_parse_rows` 按 `line.split(None, 2)` 切分，会把该行的 `name` 切为 `"E2E"`、`summary` 切为 `"真跑（六页） ..."`（源码注释已点出该局限），同时 [tests/test_atlas_verify.py:76](file:///Users/sunwenzhe/Desktop/atlas/tests/test_atlas_verify.py#L76) 中的伪输出门名为 `e2e_real_run`。
   - **建议**：批 B 实现时不能仅凭 `r["name"] == "E2E 真跑"` 判断，须按 `(r["name"] == "E2E" and r["summary"].startswith("真跑")) or r["name"].startswith(("E2E 真跑", "e2e_real_run"))` 匹配（或让 `step_run` 读取 `atlas_check --json` 结构化门行）。

3. **`_support/stack_profile.py` 手写 YAML 子集解析器对行内列表 `adapter_paths: [...]` 与未知键保留的边界（[RFC-20261216-02 L76-L95](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L76-L95)）**：
   - 核对 [_support/stack_profile.py:69-81, 134-166](file:///Users/sunwenzhe/Desktop/atlas/_support/stack_profile.py#L69-L166)：`yaml_scalar()` 不解析 YAML 流式方括号列表（`adapter_paths: ["scripts/e2e_ext.py"]` 会被读成单个字符串 `'["scripts/e2e_ext.py"]'`）；而现有的 `backend_test.targets[]` 状态机用键白名单正则过滤字段，若直接照搬会吞掉未知键导致 `validate_stack_profile` 漏报，且不支持 target 内的多行 `- ...` 块列表。
   - **建议**：批 A 实现 `e2e.external.targets[]` 解析时，保留 target 内任意 `key: value` 以便校验器拒收未知键，并显式兼容 `adapter_paths` 的单行 `[...]` 与多行 `- ...` 两种 YAML 写法。

4. **`e2e_console` 的 D198 早退分支与 `Runner.start` 预检/前端告警细节（[RFC-20261216-02 L180-L181](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L180-L181)）**：
   - 核对 [scripts/e2e_console.py:634-645](file:///Users/sunwenzhe/Desktop/atlas/scripts/e2e_console.py#L634-L645)：D198 起只要 `fp.get("case")` 存在，`case_review_state` 在 L645 就会提前 `return "fresh"`，根本不会往下比较 `scripts_hash`。因此 L180 必须按后半句把 `adapter_paths[]` 哈希与 `targets[]` 命令摘要显式加入外部用例的 `case_review_state`（或内容指纹）比对，若只扩 `_SCRIPT_SUFFIXES` 会被 D198 旁路。
   - 同时在配了 `run_case_command` 的外部单条点跑分支中，[Handler._run](file:///Users/sunwenzhe/Desktop/atlas/scripts/e2e_console.py#L2229-L2263) 与 [Runner.start](file:///Users/sunwenzhe/Desktop/atlas/scripts/e2e_console.py#L1582-L1601) 须跳过 `nodeid`、`auth_state.preflight`、`resolve_pw` 与 `pw_runner.probe_browser`，[app.js:336](file:///Users/sunwenzhe/Desktop/atlas/templates/e2e/console/app.js#L336) 需对 `external` 用例免除 `⚠ 无 node id` 提示；`shared/schemas/e2e-external-report.json` 也须仅使用 [_support/governance_schema.py:11-15](file:///Users/sunwenzhe/Desktop/atlas/_support/governance_schema.py#L11-L15) 的 `_ALLOWED` 关键字子集。

5. **分批实施的变异钉对称性与四处微小措辞（[RFC-20261216-02 L113, L170, L176, L275-L277](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L275-L277)）**：
   - **分批顺序**：[test_canonical_consistency.py:430-501](file:///Users/sunwenzhe/Desktop/atlas/tests/test_canonical_consistency.py#L430-L501) 的 `check_pin_registration` 与 `check_pin_implementation` 在每批跑全量 `pytest` 时双向卡关；若 §5 批 A 写入 `M336`、批 B 写入 `M337–M339` 而批 C 才改 `shared/gates.md`，批 A/B 收口会红。批 A 应先行压缩 [shared/gates.md:103](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L103) 并逐批增量登记对应钉号（A 登 `M336`、B 登 `M337–M339`、C 登 `M340`）。
   - **小边界与措辞**：① 建议明确同一外部用例的 `pages[]` 是否允许跨两个不同的 `external:<target>` 靶场（建议禁跨靶场或锁定单一靶场归属）；② L170 所写 `check_serial_execution` 记 `PASS` 在 [atlas_check.py:479](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L479) 实际状态令牌为 `"ok"`；③ 只读运行 `python3 scripts/atlas_defer.py report --unregistered` 检出 v2 [L176](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md#L176) 的 `后续重跑` 触发了 `_support/deferred.py:28` `UNREGISTERED_RE` 警告（非阻塞 `GATE_RE`），可顺手改为 `同日再跑` 消静噪。

---

## 最终裁决

**`通过`**

v2 已彻底闭环首轮双评的所有 Critical 与 Major 阻塞项，外部报告 schema 隔离、页面级单轨边界、多靶场防假绿、`atlas_verify` 防 `SKIP` 短路回填、1,600 字符上限处理与全仓下游接线均具备直接分批落刀条件；上述 5 项 Minor 随批 A/B/C 实现一并收口即可。
</SYSTEM_MESSAGE>
