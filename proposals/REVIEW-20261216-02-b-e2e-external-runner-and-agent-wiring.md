# REVIEW-20261216-02-b：独立评审 B（RFC-20261216-02 v1）

> 对象：`proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md`（草案 v1 冻结稿）
> 评审方式：只读独立评审，先只读提案写复述，再核对仓库代码与只读实验
> 裁决：**修后通过**

---

## 独立复述

### 1. 这份方案提议做什么
该草案提议在不破坏现有前端/UI Playwright 单轨的前提下，把 Atlas 的 E2E 能力扩展为支持非前端或无 DOM 外部系统（如 gRPC、CLI、纯后端/消息队列服务等）及前后端混合场景：
1. **扩展配置契约与校验面**：将 `stack-profile.yaml` 的 `e2e.runner` 从单值 `node-playwright` 扩为闭集三值 `node-playwright | external | hybrid`；新增 `e2e.external.targets[]`（含 `name`、`kind`、`probe_tcp` / `probe_command`、`command`、`result` / `result_command`、`target_env` 等字段）；在 `shared/stack-profile.md`、`rings/e2e/reference.md`、`templates/stack-profile.yaml`、`_support/stack_profile.py` 与 `validators/validate_stack_profile.py` 同步放开并校验字段合法性与拓扑互斥条件（`external` 模式禁用 `app_base_url` / `app_login`，改要求非空 `targets[]`；`hybrid` 要求两者兼备）。
2. **扩展 E2E 索引与用例块路由模型**：在 `e2e-index.md` 页面表允许以 `external:<target>` 为路由（或用例块显式声明 `runner: external`），配合 `exec_ref` 作为外部用例唯一外部定位符；对外部用例豁免 `testid:` 与 Playwright DOM 动作/断言动词校验，并按 `runner == "external"` 整包跳过（N/A）或按 `external:` 分片部分跳过 `validate_testids`；生成器 `gen_e2e_scripts.py` 对 `external` 用例跳过 `.spec.ts` 生成并清理已退出/切换的旧自动化生成脚本。
3. **建立统一外部执行、报告归一化与五条防假绿契约（新增 `_support/e2e_external.py`）**：复用 `_support/backend_exec_v2.py` 的格式解析与 freshness 能力，把外部 runner 输出归一化并落盘至 `.atlas/runs/e2e-external-results.json`，同时强制执行五条防假绿规则：① 非空覆盖 manifest 全集校验；② 禁止跳过与静默空跑（索引 `active`/`implemented` 用例必须命中并有明确 `passed`/`failed`）；③ 时鲜度门禁（实时执行查 `mtime >= run_started_at` 并先清旧文件；离线只读查 `target_revision` 匹配 `HEAD` 且非豁免工作区干净）；④ 禁止人工伪造 `source: "manual"` 放行；⑤ 至少一处非空环境就绪探针且运行期不通判 `env_not_ready`（`SKIP`）。
4. **打通下游验收与 AI 自主接线闭环**：`atlas_check`、`atlas_verify`、`e2e_console`、`workflow_finish` 与 `shared/gates.md`（`E2E 真跑` 行）统一消费外部 runner 结果及 `e2e-external-results.json`；同时在 `rings/e2e/reference.md` 与 `skills/atlas-e2e/SKILL.md` 建立 AI 自主接线边界（先探测靶场结构再补全适配脚本与 `stack-profile.yaml` 声明，但禁止在测试脚本内硬编码 mock 数据或跳过真实被测链路）。

### 2. 按这份文档，现有系统如何工作
按 RFC §1 的描述，现有 E2E 体系围绕「浏览器 + DOM」单轨设计：
1. `validators/validate_stack_profile.py:228-236` 与 `scripts/gen_e2e_scripts.py:86` 将 `e2e.runner` 硬锁定为唯一的 `"node-playwright"`；`gen_e2e_scripts.py` 与 `atlas_check.py` 强依赖 `e2e.app_base_url`、`e2e.app_login` 和已生成的 `.spec.ts` 文件。
2. `validators/validate_e2e_index.py:994-1006, 1426-1430` 要求页面表路由必须以 `/` 开头，每个 `atlas-case` 块必具非空 `testid:` 与 Playwright 动作/断言动词；`validators/validate_testids.py:704-727` 对 `frontend`/`fullstack` 项目中 0 testid 行为给 WARN。
3. `scripts/atlas_check.py:982-1136`、`scripts/atlas_verify.py:155-192`、`scripts/e2e_console.py:740-796, 1348-1396, 1582-1601` 以及 `_support/workflow_finish.py:575-622` 全部假定通过 Playwright 生成脚本与 `results.json` 完成真跑、控制台单条执行与收口放行（`workflow_finish` 通过解析 `e2e-index.md` 表格判断实跑回填结果）。
4. 现有 `_support/backend_exec_v2.py` 已为 `backend_test` 提供多 `targets[]`、命令拆分、超时保护、`unlink() + mtime >= run_started_at` 新鲜度检查与 junit/ndjson/json 格式解析原语，但尚未被 E2E 链路复用。

---

## Critical

### C1. `_support/stack_profile.py` YAML 子集解析器不支持 `e2e.external.targets[]` 嵌套对象列表，单源解析层会直接错解配置
- **事实依据**：
  - `_support/stack_profile.py:34` 定义 `_E2E_SUBBLOCK_KEYS = ("app_login", "seed", "mock", "review", "session_preset", "query_preset", "targets")`，不包含 `"external"`。
  - `_support/stack_profile.py:134-150` 只在 `if section == "backend_test":` 分支下实现了 `- name:` 字典列表解析（`_backend_target` 状态机）。
  - 在 `section == "e2e"` 分支下，`_support/stack_profile.py:153-161` 遇到缩进列表项 `^\s*-\s*(.+?)\s*$` 且存在 `pending` 时，会把它作为**纯字符串标量**追加入列表（即 `- name: grpc-service` 会被解析成 `"name: grpc-service"` 字符串，其下缩进的 `kind:` / `probe_tcp:` / `command:` / `result:` 等字段会丢失归属或污染上层字典）。
- **影响**：`validators/validate_stack_profile.py`、`scripts/gen_e2e_scripts.py`、`validators/validate_e2e_index.py`、`scripts/e2e_console.py` 均通过 `_support/stack_profile.py` 读取配置。RFC §3 在改动清单中只写 `_support/stack_profile.py` 新增「`e2e.runner` 三值词表与 `e2e.external` 规范化校验单源」，遗漏了 `parse_profile()` 本身的缩进块 + `- name:` 字典列表解析扩展，若按 RFC 落地将导致所有 `e2e.external.targets[]` 配置在读取阶段即失真或崩毁。

### C2. 防假绿「多靶场覆盖对齐」「版本与环境新鲜度」及「`hybrid` 混合回填」存在多处结构性绕过口
1. **多靶场报告与 `target` 归属断裂（张冠李戴 / 部分靶场静默漏测）**：
   - RFC §2.1(2) 支持 `targets[]` 声明多个靶场（如 `grpc-service`、`cli-tool`），§2.1(3) 用 `external:<target>` 把页面绑定到具体 `<target>`。然而 §2.1(4) 归一化报告格式（L113-130）**没有 `target` 字段**，规则 2 只检查「所有 `active`/`implemented` 外部用例在 `executions` 中都有对应 `test_id == exec_ref`」。
   - 若每个 target 各自输出 `result` 再汇总至 `.atlas/runs/e2e-external-results.json`：RFC 未定义是按每个 target 单独做 `manifest(target) ⊆ executions(target)` 还是合并后比对；若合并后比对，target A 伪造输出 target B 的 `exec_ref` 即可掩盖 target B 未真跑的事实；若 target A 已就绪跑通而 target B `probe` 失败（`env_not_ready`），汇总状态与单 target `SKIP` 语义均未定义。
2. **`result_command` 豁免 `target_revision` 与硬编码 `product/` 脏树路径的假绿/假红缺口**：
   - RFC §2.1(4) 规则 3 规定：「纯读取已有 `result` 文件（未配 `command` 且非 `result_command` 实时产出）时，信封**必须**带非空 `target_revision`……须前缀匹配当前仓 `HEAD`，且非豁免工作区（排除 `.atlas/`、`.adapter-out/`、`product/`）不得有未提交业务代码改动」。
   - **绕过口**：只要用户在靶场里把 `command` 留空，改配 `result_command: "cat ci-artifact.json"`，按 RFC 字面条件即被视为「`result_command` 实时产出」，从而**跳过 `target_revision` 与脏工作区检查**——静态过期 CI 文件即可伪装实时输出永久放行。
   - **硬编码路径缺陷**：规则 3 硬编码排除 `product/`，但仓内结构基线与配置支持自定义 `assets_root`（见 `scripts/refresh_structure.py:61-72` 与 `_support/layout.py`），且未纳入 `.atlas/config.yaml` 的 `structure.local_dirty_paths` 及 `workflow_finish` 已确立的「半暂存 index vs worktree 分歧」判定（参见 `DESIGN.md:680` D214），会导致自定义资产根目录的仓库恒假红，或半暂存未提交代码绕过离线新鲜度检查。
3. **`hybrid` 模式下 `env_not_ready` 与残留 `.atlas/runs/e2e-external-results.json` 导致 `atlas_verify` 误回填假绿**：
   - `scripts/atlas_verify.py:155-192, 263` 在 `step_run` 中运行 `atlas_check.py --root <root>`，若 `atlas_check` 返回码为 `0`（注意：`SKIP` 不使 `atlas_check` 返回非 0），`atlas_verify` 会直接进入 `step_backfill()` 从结果文件回填 `e2e-index.md` 为 `green`。
   - 在 `hybrid` 模式下，若 UI Playwright 用例全绿，而外部靶场 `probe` 失败返回 `SKIP (env_not_ready)`，如果上一次绿跑留下的 `.atlas/runs/e2e-external-results.json` 仍留在磁盘上且 `check_e2e` 未在外部目标 `SKIP` / 失败时清理或失活该运行态文件，则 `atlas_verify` 会读入旧外部结果并把外部用例误回填为 `green`（`atlas_verify.py:24-26` 历史同类缺陷复演）。

### C3. `shared/gates.md` `E2E 真跑` 行只剩 2 字符余量（1598 / 1600），且多处下游校验器、生成器与门禁策略未纳入同步清单
1. **`shared/gates.md` 1600 字符上限必然击穿**：
   - `tests/test_gate_registry.py:18` 硬锁 `E2E_CAP = 1600`。实测当前 `shared/gates.md:103` `E2E 真跑` 行长度已达 **1598 字符**（仅剩 2 字符余量）。RFC §2.1(5) / §3 提出重写该行判据指针并追加 `M338`/`M339` 等钉，但未给出任何超限拆解或旧锚精简方案，直接改写必导致 `test_gate_registry.py::test_e2e_row_is_unique_and_within_cap` 失败。
2. **多处下游硬编码 `/` 路由与 `node-playwright` 假设会静默漏扫或假失败（对照病案同根归纳①）**：
   - `validators/validate_e2e_index.py:965-966`：`page_rows = [ln for ln in idx_text.splitlines() if re.match(r"^\|\s*[a-z0-9][a-z0-9-]*\s*\|\s*/", ln)]`。RFC §1.1 只点了 L994-1006 路由合法性检查，遗漏了 L965-966 的行提取正则；不改 L965-966，所有 `external:` 页面行将根本进不了 `page_rows`，导致 `known`、`page_ready`、反向覆盖等检查静默跳过或误报缺失！
   - `validators/validate_testids.py:172, 606-610`：`PAGE_ROW = re.compile(r"^\|\s*([a-z0-9][a-z0-9-]*)\s*\|\s*(/\S*)\s*\|")` 同样硬编码 `/`；在 `hybrid` 模式下 `has_src == True`（L606），`shard_testids` 会照常扫描全部 `cases/*.md`（含 `external` 分片）却找不到对应 `/` 索引页，从而产生误报或漏报，RFC 未给出分片级排除规则。
   - `scripts/gen_e2e_scripts.py:606-613` (`page_urls`) 与 `scripts/e2e_console.py:739-756` (`page_routes`) 均用正则/前缀 `.startswith("/")` 过滤页面表；`hybrid` 下 `gen_e2e_scripts.py:2633-2641` 会因 `cases` 与 `urls` 差集报 `miss_route`，或错把 `external:` 送入 URL 拼接。
   - `scripts/atlas_check.py:453-481` (`check_serial_execution`)：`runner == "external"` 时无 `playwright.config.ts`，现行代码会在 L462 产出 `SKIP 无 product/e2e/scripts/playwright.config.ts（E2E 资产未建）`，给出完全误导的未建状态（已建外部 E2E 却报未建），且未校验外部执行是否禁用并发或由配置显式声明串行保障。
   - `scripts/atlas_check.py:1023-1027` 与 `1079-1088`：在 `hybrid` 下传 `--page <external_page>` 会在 L1024 检查 `(scripts / f"{page}.spec.ts").is_file()` 直接 `SKIP not_generated`；同时 `e2e.reset` 当前挂在 `app_base_url` 检查之后，若 `external` 分支早退会静默跳过 `e2e.reset`。
   - `scripts/atlas_check.py:150-209` (`payload_violations` 与 `READONLY_COMMAND_HEADS = {"python", "pytest", "node", "npx", "bash", "sh", "pwsh"}`)：若 `e2e.external.targets[].command` 是 `go test ./...` / `cargo test` / `./bin/e2e` 等非白名单命令头，或测试命令带 `--force` / `--apply` 等业务旗标，一旦 `check_e2e` 失败并在结果 payload `command` 字段回填该命令，将直接触发 `test_gate_payload_policy.py` / `payload_violations` 违例！

---

## Major

### M1. 页面级 `external:<target>` 路由与用例块级 `runner: external` 双入口冲突，且多靶场下 `runner: external` 归属悬空
- **触发条件**：`e2e-index.md` 某页路由是 UI 路径 `/orders`，但该分片内某条 `atlas-case` 块单独写了 `runner: external` + `exec_ref: ...`（RFC §2.1(3) L99-100 明确允许「归属 `external:` 路由 **或** 声明 `runner: external`」）；或者项目在 `e2e.external.targets[]` 配了 2 个以上靶场（如 `grpc-service` 与 `cli-tool`），用例只写 `runner: external` 而未写 `external:<target>` 路由。
- **已检查的上游守卫**：
  - `_support/case_block.py:55, 67-99`：`parse_block()` 会把未知键 `runner`、`exec_ref` 当成普通标量读取，没有任何 `runner` ↔ 页面路由一致性校验。
  - `validators/validate_e2e_index.py:817-835, 990-1039`：只检 `pages`、`page_rows` 和 `needed` 键名，不检查分片路由与块级 `runner` 冲突，也不校验多个 `targets[]` 下用例如何绑定 target。
  - `scripts/gen_e2e_scripts.py:2671-2723, 2997-3004`：按页面分片全量迭代用例渲染到 `{page}.spec.ts`；若同一分片内混写 UI 用例与 `runner: external` 用例，既无「禁止同分片混用」的报错，也无「逐用例过滤且按用例剔除 `validate_testids`」的精确边界，极易导致 UI 生成器把外部用例编进 `.spec.ts` 或跳过失败。

### M2. `validate_e2e_index.py` 对 `external` 用例省略或选填 `step`/`expected` 的门禁豁免边界未闭合
- **触发条件**：按 RFC §2.1(3) L102，外部用例必填仅 `id`、`pages`、`precondition`、`intent`、`exec_ref`，`testid`、`step`、`expected` 均可省略；或作者在 `step`/`expected` 中选填人类可读说明（如 `"调用 CreateOrder RPC"` / `"waitFor 状态变更为 PAID"` / `"或返回错误码"`）。
- **已检查的上游守卫**：
  - `validators/validate_e2e_index.py:818-835`：`needed` 检查把 `step`、`expected`、`testid` 列为必填（非空），与外部用例可省略 `testid`/`step`/`expected` 冲突；RFC 未交代如何在 `external` 用例上放行空/缺省 `step` 与 `expected` 而不退化 `node-playwright` 的 D95 守卫。
  - `validators/validate_e2e_index.py:1425-1983`：L1816 对 `len(exp) < 1` 直接判 `断言数 >= 1` FAIL（若外部用例省略 `expected` 必红）；若选填自然语言 `step`/`expected`，则会触发 `read`/`echo_bad`/`same_src_bad`（L1452-1531）、`R7`（L1725-1736）、`waitFor`/`delta`/`request` 词首检查（L1743-1779）、`R10`（L1782-1813）、`R2 persist_unverified`（L1836-1846）、`or_step`/`i18n`/`after_bad`（L1850-1866）以及 `copy_coverage_check` / `seed_models_check` / `upload_fixture_check`（L1975-1981）。RFC 仅提豁免「Playwright 动词校验与 `R3/R11` DOM 检查」，远远不足以覆盖上述 10 余条子检查。

### M3. 归一化报告契约与冻结的 `_support/backend_abi_v2.py` / `shared/schemas/backend-abi-v2.json` 发生结构与枚举分裂
- **触发条件**：外部脚本或转换器按 RFC §2.1(4) L113-132 输出包含 `source`、`target_revision`、`target_env` 的 JSON 信封及 `outcome: "blocked"` / `reason` 的明细，并交由复用 `_support/backend_exec_v2.py` / `_support/backend_abi_v2.py` 的解析函数校验。
- **已检查的上游守卫**：
  - `shared/schemas/backend-abi-v2.json:73-85` 与 `_support/backend_abi_v2.py:33`：`OUTCOMES = ("passed", "failed", "skipped", "error")` 为四值闭集（**不含 `blocked`**），且 `execution` 对象显式声明 `"additionalProperties": false`（L74）！
  - RFC §2.1(4) 示例 JSON（L125）用 `"skip_reason": ""`，正文 L132 却写 `skipped`/`blocked` 带 `reason` 字段（自身键名漂移），且 `backend-abi-v2.json` 根本不允许任意新增 `reason` 字段；同时 `backend_exec_v2._records_from_payload`（`_support/backend_exec_v2.py:109-126`）会直接丢弃外层批级字段（`source`、`target_revision`、`target_env`），仅返回 `records` 列表。直接复用 `backend_abi_v2.parse_execution` 必然破坏已冻结的 P0 契约（`docs/guide/backend-abi-v2.md:8`）或被 schema 拒收。

### M4. `e2e_console.py` 的新鲜度指纹、单条触发、`source: "manual"` 退出判定与 `atlas_verify` 失败摘要未闭环
- **触发条件**：
  1. 项目在 `external`/`hybrid` 下只修改了外部适配脚本（如 `scripts/probe_grpc.py` / `run_e2e.sh`）或 `stack-profile.yaml` 中的 `e2e.external.targets[].command`；
  2. 用户在 `hybrid` 模式下通过 `e2e_console` 列表点击一条 `external` 用例的「执行」按钮；
  3. 外部结果信封携带 `source: "manual"`。
- **已检查的上游守卫**：
  - `scripts/e2e_console.py:247`：`_SCRIPT_SUFFIXES = (".ts", ".js", ".mjs", ".json", ".yaml", ".yml")`，不包含 `.py`、`.sh`、`.go` 等脚本后缀，且只扫描 `e2e_scripts_dir`；L634-645 的 `case_review_state` 只比较 `fp.case` 哈希，且 `gen_e2e_scripts.py:1866-1921` 也只哈希 `cases/*.md`——导致外部适配脚本或 `command` 变更后无法触发 `stale`。
  - `scripts/e2e_console.py:769-798, 1348-1365, 1582-1601` 与 `templates/e2e/console/app.js:37-38`：在 `hybrid` 模式下 `applicable !== false && configured` 为真，但 `nodeids()` 只扫描 `.spec.ts`，且 `Runner.start` 强行校验 `auth_state.preflight` 与 `pw_runner`——点击 `external` 用例会直接报错 409；若改用靶场整包 `command` 去跑单条点击（RFC 未定义单条参数传入如 `ATLAS_EXTERNAL_EXEC_REF`），则「跑整包却标单条状态」会造成误导性归因。
  - `scripts/atlas_verify.py:427-432`：FAIL 时只从 `load_layout(root).e2e_run_dir` 提取 `failed_case_ids`，无法提取 `.atlas/runs/e2e-external-results.json` 的外部失败摘要。
  - RFC §2.1(4) 规则 4 对 `source: "manual"` 只写「**拒绝判 `ok`**」，未明确是判 **`FAIL`** 还是 `SKIP`；若落成 `SKIP`，`atlas_check` 与 `atlas_verify` 会以退出码 0 放行，形成实质性假绿通道。

### M5. 仓库全局契约一致性、装配自检与禁框架名硬约束未纳入变更清单与防线
- **触发条件**：向 `shared/stack-profile.md`、`rings/e2e/reference.md`、`skills/atlas-e2e/SKILL.md`、`templates/stack-profile.yaml`、`validators/` 新增 `e2e.external` / `hybrid` 及示例适配内容，或新增 `_support/e2e_external.py`。
- **已检查的上游守卫**：
  - `tests/test_canonical_consistency.py:163-206`（`check_contract_field_refs`）与 `144-160`（`check_template_keys`）：扫描全仓 tracked 文件里所有 `` `(e2e|adapters|apps|prototype)\.([a-z_]+)` `` 引用，若 `shared/stack-profile.md` §2 未逐一声明对应子键即红；且 `templates/stack-profile.yaml` 当前活键 `runner: node-playwright` 被 `tests/test_validators.py:2995` 硬断言相等。
  - `tests/test_validators.py:2977-3025`（`test_stack_profile_runner_single_track_gate`）：硬编码断言 check 名 `"e2e.runner 枚举（单轨）"` 与 `set(gen.RUNNERS) == {"node-playwright"}`（RFC §3 未列出同步更新 `tests/test_validators.py` 中的既有单轨锁）。
  - `install.py:926-955` 与 `tests/test_install_selfcheck.py:168-183`：新增 `_support/e2e_external.py` 必须在 `install.py` 的 `c(...)` 自检列表登记，否则安装自检与 golden 校验不对称（RFC §3 列了 `proposals/RFC-20261103-04-installer-golden/`，却漏列 `install.py` 本身！）。
  - `tests/test_shared_kernel.py:322-350`：棘轮锁定 `_support/*.py` 不得通过 `load_module` 反向依赖 `validate_*`，新增 `_support/e2e_external.py` 若调校验器将直接破坏棘轮门。
  - `shared/global-rules.md:6-10`（§1 零框架前提）：硬性规定 `shared/`、`rings/*/reference.md`、`templates/`、`validators/` 与核心内核**不得出现任何具体框架名**。RFC §2.1(2) 拟在 `rings/e2e/reference.md` 写入外部测试接线指引与示例，若带入 `gRPC` / `Go` / `Playwright` / `Node` 等框架/语言专有名词，将直接违背 §1 硬规则。

---

## Minor

1. **RFC §1.2(4) 对 `_support/backend_exec_v2.py:246-252` 的机制复述小偏差**：实际 `unlink()` 与 `mtime >= run_started_at` 检查仅作用于可选的 `report_path`（限定于 `.adapter-out/` 下），而非 `result` 输出文件本身（`_support/backend_abi_v2.py:242` 且禁止 `result == report_path`）。
2. **RFC §2.1(4) 规则 2 对报告中 `outcome == "skipped"` 的判定未收口**：正文写了「`FAIL` 或 `SKIP`，不得回填 `green`」，与 `_support/workflow_finish.py:618-619` 不放行语义尚可兼容，但若全量跑在 `atlas_check` 返回 `SKIP`（退出码 0）则会绕过 `atlas_verify` 阻断；应明确 manifest 中活跃用例在报告里呈 `skipped` 时判 **`FAIL`**。
3. **RFC §2.1(4) 规则 4 对 `source` 字段缺失写法二义**：写了「缺省在契约层面拒收或明确要求写明 `auto`」，建议二选一定死为「`source` 为必填闭集 `("auto", "manual")`，缺省即契约失败（`FAIL`）」。
4. **`targets[]` 安全性与超时参数未补全**：缺少 `command` / `probe_command` / `result_command` 的超时上限约定（对比 `_support/backend_exec_v2.py:30` `TIMEOUT_SECONDS = 120`）、`result` 相对 POSIX 路径校验（禁 `..` / 反斜杠 / 绝对路径）以及 `result` 与 `result_command` 互斥检查。
5. **`_support/solution.py:2151` 与父仓 `成员依赖:` 模式范围未声明**：`_support/solution.py` 初始化配置仍硬写入 `runner: node-playwright`，且 `validate_e2e_index.py` 的父仓汇总模式（`成员依赖:`）是否纳入一期需显式说明。
6. **M336–M340 变异钉需满足双检查**：落刀时须满足 `tests/test_canonical_consistency.py:430-501`（`check_pin_registration` + `check_pin_implementation`：测试 docstring 首段须含 `M336`..`M340`，且必须同步登记进 `shared/gates.md` 的 1600 字符上限内），并配合 `scripts/mutation_proof.py:13-16` 的 `__pycache__` 清理与 `PYTHONDONTWRITEBYTECODE=1` 口径。
7. **未登记后置措辞核对**：已对照 `_support/deferred.py` 的正则扫描 RFC 全文，无未登记后置措辞；§2.3「明确不做」表述清晰。

---

## 核对通过项

1. **RFC §1 绝大部分代码事实与行号定位准确**：
   - `validators/validate_stack_profile.py:228-236`（`e2e.runner` 锁死 `node-playwright`）、`scripts/gen_e2e_scripts.py:86, 2186-2201, 2280-2296, 2637-2687`（`RUNNERS`、`app_base_url`、`app_login`、`miss_route`、动词检查）核对一致。
   - `validators/validate_e2e_index.py:994-1006, 1426-1430`、`validators/validate_testids.py:704-727`、`scripts/atlas_check.py:982-1136`、`scripts/atlas_verify.py:155-192`、`scripts/e2e_console.py:740-796, 1348-1396, 1582-1601`、`_support/workflow_finish.py:575-622` 行为定位准确。
2. **`backend_test` 已有契约判断准确**：`_support/stack_profile.py:134-150` 与 `_support/backend_exec_v2.py` 已完整支撑 `backend_test` 多 target 机制，RFC §4.4 判断无需改动 `backend_test` 成立。
3. **`scripts/gen_layout_spec.py:139-157` (`page_routes`) 不受 `/` 硬编码阻断**：该函数按 Markdown 表头列名（`页面`/`路由`）索引提取，不要求 `/` 前缀。
4. **后置三态合规**：RFC 文本经 `_support/deferred.py` 正则（`GATE_RE` / `UNREGISTERED_RE`）检验未命中任何未登记后置措辞（`exit 0`，无输出）。

---

## 路径交叉检查与 §4.5 复核

### 1. 只读命令证据（按 `shared/independent-review.md` §9 触发 (b) 口径）
- **命令 1**：`git diff --name-only`（当前工作区已有 35 个未提交 WIP 修改文件，涉及 `install.py`、`shared/gates.md`、`_support/workflow_*.py`、`docs/map/*.md`、`duty-review/*.md`、`proposals/RFC-20261103-04-installer-golden/*`、`scripts/{atlas_workflow,preflight,refresh_structure,release}.py`、`tests/*`；其中 `install.py` 与 `shared/gates.md` 与本提案改动面直接重叠，落刀前需先厘清/合并工作区基线）。
- **命令 2**：`python3 scripts/closeout_derive.py --diff-base HEAD`（`exit 0`）
  原始输出摘要：
  ```
  本清单不含语义触发行，正文自查
  本轮改动 44 个文件（atlas 自有对账面 16 个；业务面 28 个，只计条数）
  [自动] 步骤 1 —— 触发：任一工作单元收尾；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
  [自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
  [人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
  [人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
  [人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
  [人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
  ```
- **附加测量命令**：
  - `shared/gates.md` 实测行长：`E2E 真跑` = **1598** 字符（上限 `E2E_CAP = 1600`，`tests/test_gate_registry.py:18`），`validate_stack_profile` 行 = 1282 字符，`validate_e2e_index` 行 = 5177 字符。
  - `_support/deferred.py` 扫描 RFC 草案：`exit 0`（0 命中）。

### 2. 对照 `duty-review/bugs.md` `## E2E` 同根归纳的交叉检查
- **同根归纳①（#19/#20/#23/#R2 契约新增字段或守卫面与生成器不同步）**：
  - 命中 RFC §3 的 `stack_profile` / `validate_e2e_index` / `gen_e2e_scripts`。本次核查证实该病灶在提案里再次重演（见 Critical C1 与 C3.2）：提案只改 `validate_e2e_index` 路由校验 L998 却漏掉同文件 L965 `page_rows` 提取正则、漏掉 `_support/stack_profile.py` 的 `e2e` 嵌套列表解析、漏掉 `validate_testids.py:172` 与 `gen_e2e_scripts.py:610` / `e2e_console.py:754` 的 `/` 路由硬编码。
- **同根归纳②（节拍类失败首跑不坐实，复跑复现才改判 / `≥600ms` 落定时间）**：
  - 虽不涉及 UI 合成点击，但在外部 `probe_tcp` / `probe_command` 与 `mtime >= run_started_at` 上有同构风险：对应 `duty-review/bugs.md:46`「栈起没起探针盲区」（仅 TCP 端口通不代表服务已就绪可接收请求），且低精度文件系统时间戳同秒写入与服务启动抖动容易触发伪就绪或伪陈旧。
- **同根归纳③（#24/#25/#28/#29/#30 生成链默认值与判据不代表真实运行条件 & 两入口各说各话）**：
  - RFC §4.5 注意到了 `atlas_check` 与 `e2e_console` 需共用 `_support/e2e_external.py`，但遗漏了第 3 个入口 `atlas_verify`（`step_backfill` 读 `.atlas/runs/e2e-external-results.json` 时遇 `hybrid` + 外部 `SKIP` 残留文件会假绿回填）、遗漏了 `atlas_check.payload_violations` 对非 `python`/`node` 测试命令头的拦阻、也遗漏了 `e2e_console.scripts_hash` 对非 `.ts/.js` 适配脚本的无感。

### 3. §4.5 留出验证评价
- RFC §4.5 设计了 2 个留出测试夹具（① 模拟 Go/gRPC TCP 靶场测冒烟缺例失败 / 停端口 `env_not_ready` / 全量绿跑接 `atlas_verify` + `workflow_finish`；② 双靶场共存 + `probe_command` + `result_command`），目前处于**设计态（尚未落刀与执行）**。
- **缺口**：缺少第 3 个关键留出场景——**`hybrid` 混合模式夹具**（同一仓库与同一 `e2e-index.md` 下 `/` UI 页与 `external:` 外部靶场共存，验证 `validate_testids` 只排除外部切片、`--page` 过滤、`atlas_check` 两路汇总以及「UI 全绿但外部靶场 `env_not_ready` 时不读残留 `e2e-external-results.json` 误回填」）；此外建议在留出验证中显式覆盖 `source: "manual"`、`result_command` 静态伪造与脏工作区负例。

---

## 建设性替代

1. **针对 `shared/gates.md` `E2E 真跑` 行 1600 字符上限（解决 C3.1）**：
   - **替代方案**：不要在已 1598 字符的 `E2E 真跑` 行继续拼接 `external`/`hybrid` 与 M338-M339 描述，而是把该行现有的历史解释性细节（如部分 D 行因果展开）下沉到 `DESIGN.md` 与 `rings/e2e/reference.md`，`shared/gates.md` 仅保留核心硬约束句、关键路径名与必需的 `M<id>` 编号列表。
   - **代价**：压缩措辞时必须逐一对照 `tests/test_canonical_consistency.py::check_pin_registration` 校验，确保所有仍在测试 docstring 声明的 `M<id>` 编号继续保留在该行或 `shared/gates.md` 中，否则会红在引脚登记门。
2. **针对归一化报告契约与冻结 `backend_abi_v2` 冲突（解决 M3）**：
   - **替代方案**：不直接修改已冻结的 `shared/schemas/backend-abi-v2.json`（保持 `additionalProperties: false` 与四值 `OUTCOMES` 不动），而是新增独立 schema `shared/schemas/e2e-external-result.json`（明确定义信封级 `target`、`source`、`target_revision`、`target_env`、`outcomes` 含 `blocked` 及 `reason`），并在 `_support/e2e_external.py` 中仅复用 `_support/backend_exec_v2.py` 的无状态解析与进程原语（如 `_parse_junit`、`_tail`、`split_command`）。
   - **代价**：多维护一份 schema 文件、须在 `install.py` 自检 `c(...)` 登记并重录 installer golden；但可实现 P0 后端 ABI 零回归风险。
3. **针对 `e2e_console` 混合模式单条执行混淆粒度（解决 M4）**：
   - **替代方案**：在 `e2e.external.targets[]` 中若未声明支持单条过滤的命令（例如可选 `run_case_command` 通过环境变量 `ATLAS_EXTERNAL_EXEC_REF` 传入单条 `exec_ref`，禁止字符串插值注入），则在 `e2e_console` UI 对 `external` 用例**只允许「整靶场重跑 / 仅展示与人工审阅」**，不开放「伪单条执行」触发。
   - **代价**：增加一条可选 target 字段或轻微收窄控制台内外部用例的点跑交互，但彻底杜绝了「跑整包却被标记为单条通过」的误归因与 shell 注入风险。

---

## 裁决

**`修后通过`**

**修订前置条件**：必须先在提案中补齐以下改动后方可进入落刀实施：
1. 明确扩展 `_support/stack_profile.py` `parse_profile()` 以真正解析 `e2e.external.targets[]` 嵌套对象列表（C1）；
2. 收口防假绿规则：`e2e-external-results.json` 按 `target` 分域归属校验覆盖全集、`result_command` 在无 `command` 时仍强制校验 `target_revision` + 复用 `refresh_structure` 动态豁免/半暂存脏树逻辑、`source: "manual"` 定死判 `FAIL`、`hybrid` 外部未就绪或失败时清理/失活旧外部结果防止 `atlas_verify` 误回填（C2、M4）；
3. 解决 `shared/gates.md` `E2E 真跑` 行 1600 字符上限拆压，补全 `validate_e2e_index`（L965 `page_rows`、L818 `needed`、L1816 `expected` 及自然语言豁免边界）、`validate_testids`（分片级过滤）、`gen_e2e_scripts.page_urls`、`e2e_console.page_routes`、`atlas_check`（`check_serial_execution`、`e2e.reset`、`--page`、`payload_violations` 白名单）及 `install.py` 自检 / `tests/test_validators.py:2977` / `global-rules.md` §1 约束同步（C3、M1、M2、M5）；
4. 通过独立 schema 或明确扩展契约解决与 `backend-abi-v2.json` 的枚举/字段分裂（M3），并在 §4.5 增加 `hybrid` 混合模式留出验证夹具。

---

# REVIEW-20261216-02-b（第二轮定向复核）：RFC-20261216-02 v2

## 复核摘要

已完成对 [RFC-20261216-02 v2](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261216-02-e2e-external-runner-and-agent-wiring.md) 的只读定向复核，并逐条对照首轮双评（[REVIEW-a](file:///Users/sunwenzhe/Desktop/atlas/proposals/REVIEW-20261216-02-a-e2e-external-runner-and-agent-wiring.md) 与 [REVIEW-b](file:///Users/sunwenzhe/Desktop/atlas/proposals/REVIEW-20261216-02-b-e2e-external-runner-and-agent-wiring.md)）及仓内实际源码。

**总体结论**：v2 大幅收敛，已实质性关闭首轮双评中绝大部分 Critical/Major 问题（解耦冻结 `backend-abi-v2.json`、取消用例级 `runner: external` 覆盖改为纯页面级分轨、扩展 `_support/stack_profile.py` 列表解析、封堵 `result_command` 与短 SHA/脏树豁免漏洞、补齐 `validate_e2e_index` / `validate_testids` / `gen_e2e_scripts` / `atlas_check.check_serial_execution` / `payload_violations` / `shared/gates.md` 字符压缩 / `install.py` 自检与第 3 例 `hybrid` 留出夹具）。

但对照仓内真实调用链复核后，**发现 1 个 Critical 级实装断裂与 3 个 Major 级新引入/遗漏冲突**（集中发生在 `atlas_verify._parse_rows` 对含空格行名的真实解析错配、`e2e_readiness` 与 `e2e_trigger.py` 漏改、v2 对 JUnit XML 直读 `target_revision` 的自相矛盾、以及 `e2e_console` 适配脚本指纹粒度）：因此裁定 **`修后通过`**，补齐以下四点即可无障碍进入落刀。

---

## 首轮意见逐条核验

| 首轮问题（来源） | v2 处置方式与对应行 | 仓内代码复核结论 |
|---|---|---|
| 报告契约与冻结 `backend-abi-v2.json` 冲突 + `result_command` 新鲜度绕过（A-C1 / B-M3 / B-C2.2） | §2.1(4) L128-163 + §3 L221：新建独立 `shared/schemas/e2e-external-report.json`，仅复用 `backend_exec_v2` 无状态原语；只有本地执行 `command` 可免 `target_revision`，纯 `result_command` 同样强制 SHA 校验 | **Schema 解耦与 `result_command` 新鲜度已闭合**；但 L151 顺带保留的「`result` 直指 JUnit XML 时要求声明 `target_revision`」与实际 `_parse_junit` 能力冲突（见新发现 M2） |
| `atlas_verify` 在 `E2E 真跑 = SKIP` 时回填残留快照并当日短路 + D194（A-C2 / B-C2.3） | §2.1(4) 规则 5 L165 + §2.1(5) L175-177：`check_e2e` 入口与失败/`SKIP` 清理快照；`atlas_verify` 见 `E2E 真跑 = SKIP/FAIL` 立即停环不 backfill 不留档；`_draft_from_results` 扩 `root` 兼容 D194 与外部快照 | **设计方向正确，但落到当前代码存在隐性断裂**：`atlas_verify.py:102-105` 的 `_parse_rows` 把含空格行名 `"E2E 真跑..."` 截断成 `"E2E"`，导致停环条件在真实运行期恒不命中（见新发现 C1） |
| 用例级 `runner: external` 与页面级冲突 + `validate_e2e_index` `page_rows` L965 与豁免清单缺失（A-C3 / B-M1 / B-M2） | §2.1(3) L104-118：取消用例级 `runner: external`；严禁 `pages[]` 混用 `/` 与 `external:`；`node-playwright` 下禁 `external:` 与 `exec_ref`；补齐 L965 `page_rows`、同靶场 `exec_ref` 唯一性及精确保留/豁免门清单 | **已关闭** |
| `_support/stack_profile.py` 不支持 `e2e.external.targets[]` 解析（A-M1 / B-C1） | §2.1(2) L76-79 + §3 L226：`_E2E_SUBBLOCK_KEYS` 加 `"external"`，在 `e2e.external.targets:` 下复用 `backend_test` 同构 `- name:` 对象列表解析与键白名单 | **已关闭** |
| 下游硬编码 `/` 与缺失项：`validate_testids` / `gen_e2e_scripts` / `check_serial_execution` / `e2e.reset` / `--page` / `payload_violations` / `e2e_console` + `app.js` / `test_validators.py:2977`（A-M2 / B-C3.2 / B-M4 / B-M5） | §2.1(3)(5) L119-126, L169-181 + §3 L233-241：逐项覆盖；`command` 载荷置空防撞 `READONLY_COMMAND_HEADS`；禁假单条按钮（无 `run_case_command` 时禁用，有则经 `ATLAS_EXTERNAL_EXEC_REF` 传参）；`adapter_paths[]` 入指纹 | **主体已关闭**；核对 `atlas_check.py:198-204` 与 `test_gate_payload_policy.py:70-78`，`command=""` + `detail/output` 过滤 `FORBIDDEN_PAYLOAD_PATTERNS` 可过载荷门。**但遗漏** `atlas_check.py:982-1020` `e2e_readiness()` 与 `scripts/e2e_trigger.py`（见新发现 M1），且 `e2e_console` 指纹粒度需按 `target` 隔离（见新发现 M3） |
| 多靶场 `test_id` 隔离与聚合优先级（A-M3 / B-C2.1） | §2.1(4) L135, L150, L154-165：信封强制 `target`，按靶场隔离比对，聚合优先级 `FAIL > SKIP > PASS` | **已关闭** |
| 版本新鲜度短 SHA 与硬编码 `product/` 脏树豁免（A-M4 / B-C2.2） | §2.1(4) 规则 3 L161-162：强校 `^[0-9a-fA-F]{7,40}$` + 前向匹配 `HEAD`；非 git 仓离线报告直判 `FAIL`；复用 `load_layout` 与 `refresh_structure`（含半暂存与 `local_dirty_paths`），不整目录豁免 `product/` | **已关闭** |
| `shared/gates.md` 1,598/1,600 上限 + 不存在的 `e2e_console` 行 + `install.py` + `global-rules.md` §1（A-M5 / B-C3.1 / B-M5） | §2.1(5) L182-183 + §2.3 L209 + §3 L219-242：历史叙事下沉 `DESIGN.md` 以保 `E2E 真跑` 行 ≤1,600 且保留全部 `M###`；删虚构 `e2e_console` 行；补全 `install.py`、`ledger_snapshot`、`_support/solution.py:2151` 与零框架名约束 | **已关闭**（注意 `install.py:840-852` 确实按 `c("...", f"{atlas_dest}/shared/schemas/...")` 逐个登记 schema，`install.py` 登记 `e2e-external-report.json` 与仓库现行模式完全一致） |
| `source: "manual"` / `skipped` 定级、路径与端口安全、`§4.5` 三态与 `hybrid` 夹具（A-m2~m4 / A-§4.5 / B-m2~m7 / B-§4.5） | §2.1(2)(4) L89, L98, L150, L158, L164 + §4.5 L258-268：`source: "manual"` 与活跃 `skipped` 定死 `FAIL`；相对 POSIX 路径 + 10MB 上限 + `rsplit(":", 1)`；声明 `未闭族` 并补第 3 例 `hybrid` + 4 类负向留出夹具 | **已关闭** |

---

## 新发现问题

### Critical

#### C1. `scripts/atlas_verify.py` 的 `_parse_rows()` 会把 `"E2E 真跑..."` 截断成 `"E2E"`，导致 v2 核心防线「`E2E 真跑 = SKIP` 停环」在真实运行期失效
- **事实依据**：
  - [atlas_check.py:1213, 1463-1467](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L1213-L1467) 输出纯文本行时，行名固定含空格：`"E2E 真跑"`（L1018、1025）、`"E2E 真跑（六页）"` 或 `"E2E 真跑[<page>]"`（L1213），打印格式为 `f"  {r['status']:<4} {r['name']:<26} {r['detail']}"`（例如 `  SKIP E2E 真跑                   ...`）。
  - [atlas_verify.py:117](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L117) 调用 `atlas_check.py --root <root>` 时**未传 `--json`**，随后由 `_parse_rows`（[atlas_verify.py:100-106](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_verify.py#L100-L106)）用 `toks = line.split(None, 2)` 按空白切 3 段：面对 `"  SKIP E2E 真跑 ..."`，`toks[0] == "SKIP"`，**`toks[1]` (`name`) 只拿到 `"E2E"`**，`"真跑..."` 被切进 `toks[2]` (`summary`)！
  - 而现有单元测试 [test_atlas_verify.py:76](file:///Users/sunwenzhe/Desktop/atlas/tests/test_atlas_verify.py#L76) 里的 `FAKE_CHECK` 写的是单 token 行名 `e2e_real_run`。
- **破坏性后果**：v2 §2.1(5) L176 规定「`step_run` 后检查 `rows` 中 `E2E 真跑` 行状态：若为 `SKIP` 或 `FAIL`，立即停环（不跑 `step_backfill`、不写 `<日期>-verify/` 留档），返回失败 `exit 1`」。在单测夹具里如果只测 `"E2E 真跑"` 或 `"e2e_real_run"`，或者在真实实现中按 `r["name"].startswith("E2E 真跑")` 匹配，**真实对接 `atlas_check.py` 时由于 `r["name"]` 仅为 `"E2E"`，该停环条件会静默一次都不命中**，重新放行 `step_backfill` 与当日留档短路。
- **修改要求**：`atlas_verify.py` 的 `step_run` 改用 `atlas_check.py --root <root> --json` 消费结构化 `rows[]`（纯文本 `_parse_rows` 仅保留作测试/兼容回退，或明确同时匹配 `"E2E 真跑"` 与 `_parse_rows` 切分出的 `name == "E2E" and summary.startswith("真跑")` 以及既有夹具 `"e2e_real_run"`），并建议在 §4.5 或 `test_atlas_verify.py` 增补真实多空格 `"  SKIP E2E 真跑 ..."` 输出行回归钉。

---

### Major

#### M1. `scripts/atlas_check.py` 的 `e2e_readiness()` / `scripts/` 早退分支，以及调用方 `scripts/e2e_trigger.py` 与 `tests/test_atlas_check_e2e_skip.py` 完全遗漏
- **触发条件**：在 `e2e.runner == "external"`（无 `app_base_url`、无 `app_login`、无 `*.spec.ts`）或 `hybrid` 模式下运行 `atlas_check.py` 或 `scripts/e2e_trigger.py --root . --run`。
- **已检查的上游守卫**：
  - [atlas_check.py:982-1002](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L982-L1002)（`e2e_readiness`）：硬编码检测 `any(scripts_dir.glob("*.spec.ts"))` → `not _profile_scalar(text, "app_base_url")` 返 `"not_declared"` → `has_cases and not has_scripts` 返 `"not_generated"` → `not app_login_declared(text)` 返 `"app_login_undeclared"`；
  - [atlas_check.py:1016-1020](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L1016-L1020)（`check_e2e` 入口）：一进入函数即调用 `e2e_readiness(...)`，并在 `if not scripts.is_dir():` 直接早退返回 `SKIP`（若 `external` 项目尚未跑 `gen_e2e_scripts.py --apply` 建 `scripts/` 目录，根本走不到外部靶场检查；即便建了目录无 `.spec.ts`，`_reason` 仍错归因为 `"not_declared"` / `"not_generated"`）；
  - [e2e_trigger.py:71-76, 93](file:///Users/sunwenzhe/Desktop/atlas/scripts/e2e_trigger.py#L71-L76) 直接调用 `ac._profile_scalar(text, "app_base_url")`、`ac._url_reachable` 与 `ac.e2e_readiness(...)`，并在 `reason not in (None, "app_login_undeclared")` 时**拒绝触发 `--run`** 并提示 `"在 stack-profile 的 e2e.app_base_url 填入真实应用地址"`（`HINTS["not_declared"]`）；
  - [test_atlas_check_e2e_skip.py:26-96](file:///Users/sunwenzhe/Desktop/atlas/tests/test_atlas_check_e2e_skip.py#L26-L96) 钉死了 `e2e_readiness` 五态语义。
- **修改要求**：将 `e2e_readiness()`、`check_e2e` L1017 `scripts` 目录早退条件、`scripts/e2e_trigger.py` 与 `tests/test_atlas_check_e2e_skip.py` 纳入 v2 方案与 §3 改动清单，明确 `external` / `hybrid` 在无 `app_base_url` / 无 `.spec.ts` 时的 `e2e_readiness` 判定口径（检查 `e2e.external.targets[]` 与 `.atlas-external-manifest.json` 就绪）。

#### M2. v2 §2.1(4) 允许 `result` 直指 JUnit XML 时无法提供 `target` / `source` / `target_revision` 信封元字段，与独立 schema 契约自相矛盾
- **触发条件**：配置 `e2e.external.targets[]` 时按 v2 L151 写 `result: ".adapter-out/junit.xml"`（无 `result_command`），且省略 `command`（消费 CI 已有报告）或启用 `target_env`。
- **已检查的上游守卫**：
  - [backend_exec_v2.py:163-209](file:///Users/sunwenzhe/Desktop/atlas/_support/backend_exec_v2.py#L163-L209)（`_parse_junit`）：只从 `<testcase>` 的 `<properties><property name="atlas.test_id" .../></properties>` 提取单条记录 `{kind, schema_version, test_id, outcome, skip_reason, duration_ms}`，**没有任何信封级属性解析**（不读 `target`、`source`、`target_revision`、`target_env`）。
  - v2 §2.1(4) L150 要求新 schema 强制具备 `schema_version == 2`、`target`、`source`（闭集 `auto|manual`），且 L161 在省略 `command` 时强检 `target_revision`。
- **问题**：原生 JUnit XML 文件并无内置 JSON 信封载体，v2 L151 一方面说「通过 `result` 指向 JUnit XML 文件，仅借助 `_parse_junit` 读取并要求显式声明 `target_revision`」，另一方面并未定义 XML 里从哪读取 `target` / `source` / `target_revision` / `target_env`。
- **修改要求**：收口二选一——**推荐方案**：定死 `result` 与 `result_command` stdout **必须输出符合 `e2e-external-report.json` 的 JSON 信封**（若原始工具产 JUnit XML，统一由项目薄 `result_command` 调用 `_parse_junit` 或自行包装为完整信封 JSON，v2 L151 本身也已推荐此路）；若仍保留直指 `.xml`，则须明确定义 `<testsuite><properties>` 的强制属性名及缺省即 `FAIL` 口径。

#### M3. `e2e_console.py` 的 `adapter_paths` 指纹接入粒度与 `shared_script_hashes` 入口假设未闭环
- **触发条件**：`hybrid` 模式下修改了外部靶场 `svc-a` 的 `adapter_paths` 脚本（如 `scripts/e2e_ext.py`）或 `command`；或在纯 `external` 模式下，点击/刷新控制台页。
- **已检查的上游守卫**：
  - [e2e_console.py:247-310](file:///Users/sunwenzhe/Desktop/atlas/scripts/e2e_console.py#L247-L310)（`script_file_map` / `script_file_hashes`）：仅扫描 `lay.e2e_scripts_dir` 目录（不扫描项目根或 `scripts/` 下的 `adapter_paths[]`）；
  - [e2e_console.py:368-390](file:///Users/sunwenzhe/Desktop/atlas/scripts/e2e_console.py#L368-L390)（`shared_script_hashes`）：只以 `.spec.ts`、`playwright.config.ts`、`*.setup.ts`、`atlas-prepare.mjs` 为根节点收集依赖；`external` 模式下 `roots` 为空，`shared_hash` 为 `None`；
  - 若直接把所有 `adapter_paths[]` 与所有靶场 `command` 混入全局 `scripts_hash`，在 `hybrid` 模式下改一条外部脚本会导致**前端 UI Playwright 已审用例全部连带翻 `stale`**；同时 [app.js:38, 112, 260, 330-336](file:///Users/sunwenzhe/Desktop/atlas/templates/e2e/console/app.js#L38-L336) 与 `e2e_console.py:1582-1601` 在 `external` 模式下若未同步屏蔽 `auth_state` / `pw_runner` 预检，点击任何带 `run_case_command` 的外部用例仍会触发 Playwright 前置检查失败。
- **修改要求**：明确在 `case_review_state` 为 `external` 用例按其所属 `target` 独立叠加 `adapter_paths[] + target 配置摘要`（不污染 UI 用例指纹），并在 `e2e_console.py` 的 `Runner.start` / `Handler._run` 按 `case_runner == "external"` 走独立执行路径（绕开 `nodeids` / `auth_state` / `pw_runner`）。

---

### Minor

1. **`e2e.reset` 在 `hybrid` + 部分就绪时的执行时序自相矛盾**：v2 L172 写「`e2e.reset` 放在 UI / `external` 两轨分流**之前**（只要至少有一轨就绪即执行 reset）」，但各轨的就绪探针（Playwright `probe_browser` / `_url_reachable` 与外部 `probe_tcp` / `probe_command`）原本在分流之后运行，前置到探测前无法得知「是否至少有一轨就绪」。建议精确表述为：**先运行两轨静态校验与环境探针 → 均未就绪则早退 `SKIP`（不跑 reset）→ 至少一轨就绪时执行一次 `e2e.reset` → 再执行各就绪轨的测试**。
2. **`atlas_verify` 在纯无 E2E 仓库的边界说明**：v2 L176 将 `atlas_verify` 见 `E2E 真跑 = SKIP` 定死返回 `exit 1`，这符合防止未就绪假通过留档的要求；建议在 §2.1(5) 补一句边界说明：`atlas check` 在无 E2E 仓仍维持 `SKIP (exit 0)`，仅专门的 E2E 验收入口 `atlas_verify` 对 `SKIP` 停环判 `1`。
3. **脱敏 `detail` / `full_output` 保持可读性**：按 [atlas_check.py:198-200](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L198-L200) 的 `_text_violations`，外部命令行或报错日志若含 `--apply`/`--force` 等词会被判 `forbidden_text`；建议明确脱敏替换为固定占位（如 `[redacted-flag]`）并只回退查看原日志路径说明，同时不得在 `check_e2e` 新增 `self.failures.append` 非白名单键（受 [test_gate_payload_policy.py:128-144](file:///Users/sunwenzhe/Desktop/atlas/tests/test_gate_payload_policy.py#L128-L144) AST 检查约束）。

---

## 最终裁决

**`修后通过`**

**需修订关闭的 4 项硬点（可小修后直接定稿开批）**：
1. **C1**：修正 `atlas_verify.py` `step_run` / `_parse_rows` 与 `atlas_check.py` `"E2E 真跑..."` 含空格行名的错配（建议消费 `--json`），确保 `E2E 真跑 = SKIP` 停环防线真实可达；
2. **M1**：将 `atlas_check.e2e_readiness()`、`scripts` 目录早退条件、`scripts/e2e_trigger.py` 与 `tests/test_atlas_check_e2e_skip.py` 纳入改动清单，支持无 `app_base_url` / 无 `.spec.ts` 的 `external` / `hybrid` 就绪判断；
3. **M2**：收口 `result` 仅接受完整信封 JSON（JUnit XML 统一经 `result_command` 包装，或明确 XML 属性映射），消除与独立 schema 必填字段的矛盾；
4. **M3**：明确 `e2e_console` 中 `adapter_paths[]` 与靶场配置摘要按 `target` 独立计入 `external` 用例指纹（不牵连 `hybrid` 下 UI 用例），并在 `Runner` / `Handler._run` 按 `case_runner` 分流绕开 Playwright `nodeids` / `auth_state` / `pw_runner` 前置检查。
</SYSTEM_MESSAGE>
