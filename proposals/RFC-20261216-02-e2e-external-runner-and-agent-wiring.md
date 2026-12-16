# RFC-20261216-02 E2E 外部执行接入契约与 AI 自主接线

> 提案编号：`RFC-20261216-02`  
> 提案作者：@sunwenzhe-git  
> 关联议题：`sunwenzhe-git/atlas#101`  
> 关联状态：已定案 v3（Accepted，待落刀；两轮独立评审与定向复核处置见 §6）  
> 影响范围：契约与指引（`shared/stack-profile.md`、`shared/schemas/`、`rings/e2e/reference.md`、`skills/atlas-e2e/SKILL.md`、`templates/`、`shared/gates.md`）/ 共享内核（`_support/`）/ 校验器（`validators/`）/ 脚本（`scripts/`）/ 安装器与出厂测试（`install.py`、`tests/`）  
> 评审留痕：`REVIEW-20261216-02-a-*.md`、`REVIEW-20261216-02-b-*.md`

---

## 0. 大白话摘要

**以前**：Atlas 的 E2E 环围绕「页面路由 + Playwright + 浏览器」组织。即便 `#100` 放行了纯 HTTP API 用例的空 `testid:`，整条链路仍假设：

1. `e2e.runner` 只能是 `node-playwright`；
2. 每条用例都必须挂 `/` 路由、走 `.spec.ts` 生成、过 `app_base_url` HTTP 连通与 Chromium 浏览器就绪检查；
3. `atlas_verify` 只解析 Playwright `.atlas-run/results.json`，`workflow finish` 的 `check_e2e_precondition` 只读 `e2e-index.md`。

同时，仓内虽已有后端 ABI v2.1（`docs/guide/backend-abi-v2.md`、`validators/validate_backend_abi_v2.py`），但它只管「代码内 AC 标记对账」，没有 `E2E-ID` 安定用例索引、靶场就绪探针、CI 报告版本新鲜度锚，也未接入 `workflow finish` 与验收控制台；其 schema（`shared/schemas/backend-abi-v2.json`）也处于 P0 冻结且 `additionalProperties: false`。结果是：纯后端（如 gRPC、CLI、异步任务）即使已经跑着真实进程级验收测试，也没有原生通道把 **PRD AC → E2E 用例 ID → 具体外部测试 → 本次报告** 串起来。

**以后**：

1. **统一用例与证据契约，不统一执行器**：`e2e-index.md` 保持作为唯一验收总账（UI 与外部原生测试共用 `E2E-ID`、`关联AC`、`覆盖维度`、状态回填与 `workflow finish` 拦截）；页面表按路由 `external:<target>` 严格分轨（不设用例级绕过覆盖）；
2. **给宿主 AI 自主接线空间**：Atlas 核心**不内置**各语言/协议生成器或解析器（严守 `shared/global-rules.md` §1 零框架名原则），只在 `stack-profile.yaml` 的 `e2e` 段定义外部靶场接入槽位（`runner: external | hybrid`、`probe_tcp` / `probe_command`、`command`、`run_case_command`、`result` / `result_command`），并在契约与 `atlas-e2e` 技能里指引宿主 AI 按当前项目技术栈自行编写薄适配脚本；
3. **独立外部报告 Schema + 四条防假绿硬门**：新增 `shared/schemas/e2e-external-report.json`（仅复用 `_support/backend_exec_v2.py` 的无状态命令/JUnit/JSON 读取原语，不改动已冻结的 `backend-abi-v2.json`），按 `target` 独立校验靶场就绪、`exec_ref` 全覆盖、版本/工作区新鲜度与来源诚实性；并在 `check_e2e` / `atlas_verify` 彻底封死「`env_not_ready` 后残留快照回填假绿与同日短路」。

**谁感觉到变化**：纯后端与混合栈项目（AI 可直接按项目现接外部验收，不用伪造页面和 Playwright 脚本）；现有纯前端/Playwright 项目零配置变化、行为逐字节不变。

---

## 1. 现场取证与现有系统边界

### 1.1 E2E 环与 `/` 路由 / `node-playwright` 强耦合落点

| # | 位置 | 现状 | 对纯后端 / 混合项目的阻断 |
|---|---|---|---|
| 1 | `_support/stack_profile.py:34,134-161` | `_E2E_SUBBLOCK_KEYS` 不含 `"external"`；仅 `backend_test` 分支实现 `- name:` 对象列表解析 | `e2e.external.targets[]` 会在读取阶段错解成字符串列表 |
| 2 | `validators/validate_stack_profile.py:228-236` | `e2e.runner` 只接受 `None` 或 `"node-playwright"` | 声明其他运行器即 `FAIL` |
| 3 | `validators/validate_e2e_index.py:818,965-966,994-1006,1425-1983` | `page_rows` 提取正则硬编码 `\| /`，路由强检 `startswith("/")`；`needed` 强制 `testid`/`step`/`expected`；10 余条正文/动词/DOM 子检查覆盖全表 | 外部路由根本进不了 `page_rows`；省略或自然语言 `step`/`expected` 必撞 FAIL/WARN |
| 4 | `validators/validate_testids.py:172,606,640-727` | `PAGE_ROW` 硬编码 `/`，`hybrid` 下 `has_src=True` 且 `attr_pages` 扫全量分片 | `hybrid` 模式下外部切片被误当未实现 UI 页报 `WARN` |
| 5 | `scripts/gen_e2e_scripts.py:86,606-613,2186-2296,2633-2687,3029-3255,3442` | `RUNNERS` 仅 `node-playwright`；`page_urls` 硬编码 `/`；强制 `app_base_url`/`app_login`/动词检查并无条件写 Playwright 配置/hooks | 无 HTTP 基址/无 `/` 路由即中止或生成残留 |
| 6 | `scripts/atlas_check.py:150-209,453-481,982-1217,1491` | `check_serial_execution` 假定 `playwright.config.ts` 存在；`check_e2e` 强查 `.spec.ts`/HTTP/Chromium；`payload_violations` 限制 `command` 头 ∈ `READONLY_COMMAND_HEADS`；`SKIP` 时整体 exit 0 | 外部命令进 `command` 会撞载荷策略违例；`external` 缺配置会误报未建 |
| 7 | `scripts/atlas_verify.py:120,155-192,263,375,411,427-432` | `step_run` 仅认 exit 0 就进 `step_backfill` 并落当日留档短路；`_draft_from_results` 仅读 `lay.e2e_run_dir / results.json`（与 D194 仓外路径分叉）；`_fail` 只提 Playwright 失败 ID | `SKIP env_not_ready` 会读旧快照假回填 `green` 并短路当日重跑 |
| 8 | `scripts/e2e_console.py:247-336,739-798,872-894,1348-1396,1582-1601` & `templates/e2e/console/app.js:38,112,260,330-336` | `page_routes` 只收 `/`；`scripts_hash` 不含 `.py/.sh` 等外部脚本；前端靠 `app_base_url` 与 `nodeids` 控制运行与报错；`Runner.start` 强检 `auth_state`/`pw_runner` | 无 `app_base_url` 禁用、点跑报 409、改外部适配脚本不触发 `stale` |
| 9 | `templates/stack-profile.yaml:39,47`、`_support/solution.py:2151`、`tests/test_validators.py:2977-3025` | 模板、父仓初始化与单轨守卫测试写死 `runner: node-playwright` | 扩三态须同步守卫与模板 |

### 1.2 仓内已有 `backend_abi_v2` 的能力与缺口（与解耦理由）

仓内已有冻结的后端测试契约（`docs/guide/backend-abi-v2.md`、`_support/backend_abi_v2.py`、`_support/backend_exec_v2.py`、`validators/validate_backend_abi_v2.py`），但不能直接拿来顶替 #101：

1. **P0 schema 冻结冲突**：`shared/schemas/backend-abi-v2.json:73-84` 对 `execution` 定义了 `"additionalProperties": false` 与四值 `outcome` 闭集（`passed/failed/skipped/error`，无 `blocked`），`_support/backend_exec_v2.py:109-126,224-296` 丢弃 JSON 顶层信封字段且其 `report_path` 新鲜度仅针对 `.adapter-out/` 下的独立 `report_path`（先 `unlink()` 再比 `mtime`），不适用 CI 产出的离线静态结果信封；
2. **无 `E2E-ID` 安定用例账本与控制台/收口接入**：`validate_backend_abi_v2.py` 不读写 `e2e-index.md`，`_support/workflow_finish.py:575-622` 只读 `e2e-index.md` 主表；
3. **无靶场就绪探针**：靶场未启动时直接跑测试会判 `[TEST] 执行失败`，无法与 `env_not_ready` 前置阻塞区分。

因此本案只抽取/复用 `_support/backend_exec_v2.py` 的无状态底层原语（命令拆分、超时保护、JUnit XML/JSON 解析逻辑），**新建独立 schema `shared/schemas/e2e-external-report.json`**，不触碰已冻结的 `backend-abi-v2.json`。

---

## 2. 决策与权衡

### 2.1 核心方案：页面级严格分轨 + 独立外部报告契约 + AI 自主接线

#### (1) `e2e.runner` 三态闭集（缺省不变）

在 `shared/stack-profile.md` §2、`_support/stack_profile.py` 与 `validators/validate_stack_profile.py` 将 `e2e.runner` 扩为三值闭集（**缺省仍为 `node-playwright`**）：

| `e2e.runner` | 适用项目 | 配置约束 | 校验与执行行为 |
|---|---|---|---|
| `node-playwright`（缺省） | 纯前端 / 全栈 UI（含 `#100` HTTP API 用例） | 现行必填不变；**禁止出现** `e2e.external`、`external:` 页面路由与分片 `exec_ref`（任一出现 ⇒ `FAIL`） | 100% 保持现行行为与生成物逐字节一致 |
| `external` | 无浏览器项目（纯后端服务、CLI、异步任务等） | 必填 `e2e.external.targets[]`（≥1 项）；**不要求** `app_base_url`、`app_login`、`node_modules`、Chromium | `validate_testids` 记 `N/A`；不生成 Playwright 配置/脚本；走外部靶场探针 + 报告核对 |
| `hybrid` | 同项目既有 UI 又有原生外部验收 | 同时满足 `node-playwright` 必填与 `e2e.external.targets[]`（≥1 项） | 按页面表路由严格分轨执行，结果合并回填同一份 `e2e-index.md` |

#### (2) `e2e.external` 声明模型与解析契约

1. **解析扩展（`_support/stack_profile.py`）**：
   - `_E2E_SUBBLOCK_KEYS` 增加 `"external"`；
   - 在 `section == "e2e"` 的 `external` 子块内支持 `targets:` 下 `- name: <值>` 嵌套对象列表解析（与 `backend_test.targets[]` 状态机同构）；
   - 解析器保留 target 内全部 `key: value` 键值对以便 `validate_stack_profile` 拒收未知键，并兼容 `adapter_paths` 的单行流式 `[...]` 与多行 `- ...` 两种 YAML 写法。
   - `e2e.external` 与每个 target 项均实行**键白名单**：未知键 ⇒ `validate_stack_profile` 与 `_support/e2e_external` 双侧 `FAIL`。
2. **白名单字段与安全/边界契约**：

```yaml
e2e:
  runner: external          # node-playwright（缺省）| external | hybrid
  external:
    targets:
      - name: primary-svc   # 必填，唯一，匹配 ^[a-z0-9-]+$
        target_env: "127.0.0.1:9000"        # 可选环境标识（若声明则须与报告 target_env 一致）
        probe_tcp: "127.0.0.1:9000"         # 可选：TCP 探针（rsplit(":", 1)，支持 IPv6 [::1]:port，端口 1..65535）
        probe_command: "python3 ..."        # 可选：就绪探针命令（argv，shell=False，默认超时 30s）
        command: "..."                      # 可选：本地整包执行命令（省略 = 纯消费 CI/外部已有报告；默认超时 120s，可由 timeout_s 1..1800 覆盖）
        run_case_command: "..."             # 可选：控制台单条触发命令（经 env ATLAS_EXTERNAL_EXEC_REF 传 exec_ref，禁止字符串插值）
        result: ".adapter-out/e2e-ext.json" # 与 result_command 二选一（均缺或同时声明 ⇒ FAIL）
        result_command: "..."               # 与 result 互斥；stdout 输出符合 e2e-external-report.json 的 JSON
        adapter_paths: ["scripts/e2e_ext.py"] # 可选：外部适配脚本相对路径列表（计入控制台 scripts_hash 新鲜度）
```

- **路径安全**：`result` 与 `adapter_paths[]` 必须是项目根相对 POSIX 路径（禁止绝对路径、`..`、反斜杠及越界 symlink），`result` 文件上限 `10MB`（`result_command` stdout 同上限）；
- **命令执行**：`probe_command` / `command` / `run_case_command` / `result_command` 统一用 `split_command` + `shell=False` 执行，不经 shell 拼接；
- **AI 自主接线指引（落 `skills/atlas-e2e/SKILL.md` 与 `rings/e2e/reference.md`）**：
  - 全文遵守 `shared/global-rules.md` §1，**零语言/框架/协议专有名词硬编码**；
  - 明确指引宿主 AI：当当前项目无内置浏览器 UI 或存在非浏览器验收靶场时，先探测项目现有测试入口与服务端口/CLI，经 `stack-profile.yaml` 用户确认门（§7）声明 `e2e.runner` 与 `e2e.external.targets[]`，并在项目侧编写薄适配脚本（挂到 `probe_command` / `result_command`）把原生测试执行与结果映射到统一报告契约；严禁在适配脚本中伪造 `passed` 或绕过真实靶场。

#### (3) 页面级严格分轨（取消用例级 `runner: external` 覆盖）与校验器精确分流

为杜绝同一分片混写及借用例字段绕过 UI 守卫，**取消用例块内的 `runner: external` 覆盖**，完全以索引页面表 `路由` 分轨：

- **页面表提取与路由规则（`validators/validate_e2e_index.py`）**：
  - `page_rows` 提取正则（原 `:965-966`）从 `\| /` 扩展为接受 `/` 或 `external:<target>`；
  - `external:<target>` 中的 `<target>` 必须匹配 `^[a-z0-9-]+$` 且存在于 `e2e.external.targets[]`（否则 `FAIL`）；`e2e.runner == "node-playwright"` 时出现任何 `external:` 路由或 `exec_ref` 字段 ⇒ `FAIL`。
- **用例分片规则（`_support/case_block.py` + `validators/validate_e2e_index.py`）**：
  - `_support/case_block.py` 新增标量键 `exec_ref`（沿用标量 `strip_inline_comment`，保留形如 `pkg/file#TestFoo` 的无空白 `#` 标识符，剥离 ` # 注释`；禁止空白字符）；
  - 同一用例的 `pages[]` **禁止混用** `/` 页面与 `external:` 页面，也**禁止同一外部用例跨多个不同的 `external:<target>` 页面**（`FAIL`，保证 `R10`、反向视图与单靶场归属正交）；
  - **外部用例（归属 `external:<target>` 页）的校验器精确清单**：
    - **必填（`needed` 分流）**：`id`、`pages`、`precondition`、`intent`、`exec_ref`；
    - **唯一性新门**：同靶场内所有非 `blocked`/`skipped` 外部用例的 `exec_ref` **必须互异**（重复绑定同一 `exec_ref` ⇒ `FAIL`，防借绿）；
    - **完全保留的既有门**：`索引与主表列头`、`反向视图一致`、`ID 格式/唯一`、`行字段完整`、`pages 合法性`、`关联AC 格式与可达`、`AC 反向覆盖`、`AC × 覆盖维度`、`容忍前提措辞`、`intent` 非空与黑名单、`skipped` 原因、`空占位`（`TODO`/`TBD` 等，若选填了 `step`/`expected` 也扫占位符）、`seed × models`（若声明 `seed:`）；
    - **明确豁免的 UI/DOM 门**：`testid` 必填、`断言数 ≥ 1`、`expected 非空`、`step`/`expected` Playwright 动词词表（`ACTION_VERBS`/`ASSERT_VERBS`）、`步级开关`、`read`/`var`/`R3`/`R7`/`R10`/`R11`/`after:`/`waitFor`/`delta`/`request`/`goto` 路径与查询参数/`持久化写复断言`（`WRITE_TID_WORDS`）/`步骤非二选一`（若选填说明允许自由文本）/`文案来源`（`I18N_HINTS` 避免误杀大写错误码）/`upload` fixture、`mock` 门、`文案齐套`。
- **testid 门（`validators/validate_testids.py`）**：
  - `e2e.runner == "external"`（无 UI 页）⇒ 整门记 `N/A`；
  - `e2e.runner == "hybrid"` ⇒ `PAGE_ROW` 识别 `external:<target>` 路由并将全部 `external:` 页面 slug 从 `attr_pages` / `shard_ids` / `unimplemented` / `stale` 中**严格剔除**，只对 `/` UI 页执行既有双向集合校验。
- **生成器（`scripts/gen_e2e_scripts.py`）**：
  - `page_urls` 识别 `external:` 路由避免误报 `miss_route`；
  - 对 `external:` 页面不生成 `.spec.ts`，而是在 `scripts_dir` 写出 `.atlas-external-manifest.json`（含 `runner`、按 `target` 分组的活跃用例列表 `[{case_id, page, exec_ref, acs}]`）；
  - `runner == "external"` 时跳过 `app_base_url`/`app_login` 的 `NOT_READY` 检查，也不写 `playwright.config.ts`、`atlas-auth.setup.ts`、`atlas-hold.ts`、`atlas-evidence-teardown.ts`、`.atlas-trace-policy.json` 与 `_support/hooks.ts`；
  - **模式切换残留清理**：`external` 下清理旧 `AUTO-GENERATED` `.spec.ts` 与 `playwright.config.ts`；`node-playwright` 下清理旧 `.atlas-external-manifest.json`。

#### (4) 独立外部报告 Schema（`shared/schemas/e2e-external-report.json`）与五条防假绿硬门

新增独立 schema（不改动 `backend-abi-v2.json`，且仅使用 `_support/governance_schema.py:11-15` `_ALLOWED` 关键字子集），结构如下：

```json
{
  "schema_version": 2,
  "target": "primary-svc",
  "source": "auto",
  "target_revision": "c73c3d6a1b2c3",
  "target_env": "127.0.0.1:9000",
  "executions": [
    {
      "test_id": "acceptance.ListItemsByFilter",
      "outcome": "passed",
      "reason": "",
      "duration_ms": 38
    }
  ]
}
```

- **必填与闭集校验**：`schema_version == 2`；`target` 非空且须匹配所归属靶场 `name`（若与配置不符 ⇒ `FAIL`）；`source` **必填**，闭集 `("auto", "manual")`；`executions[]` 每项 `additionalProperties: false`，`outcome` 闭集 `("passed", "failed", "skipped", "error", "blocked")`，`failed`/`error`/`skipped`/`blocked` 须带非空 `reason`。
- **统一信封入口**：`result` 与 `result_command` stdout **统一只接收符合 `shared/schemas/e2e-external-report.json` 的完整 JSON 信封**（若项目原始工具产出 JUnit XML 或其他原生日志，统一由项目薄 `result_command` 内部调用 `_support/backend_exec_v2._parse_junit` 或自写几行转换并补齐 `target` / `source` / `target_revision` / `reason` 后输出信封 JSON）。
- **逐靶场防假绿门（由 `_support/e2e_external.py` 承载，按 `target` 独立计算再聚合）**：
  1. **靶场就绪先行（先清旧快照）**：`check_e2e` 起跑前先清理 `.atlas/runs/e2e-external-results.json`。对每个靶场，先按声明运行 `probe_tcp` / `probe_command`（仅离线 `result` 且未配 `command` 与 `probe_*` 时允许跳过探针）。任一探针失败 ⇒ 该靶场记 `env_not_ready`（不执行 `command`，不读取旧 `result`）。
  2. **按靶场独立全集核对（禁跨靶场串用）**：从 `.atlas-external-manifest.json` 取出归属当前 `target` 的活跃用例集，逐条匹配本靶场报告的 `executions[].test_id == exec_ref`：
     - 同一 `test_id` 在本靶场报告重复出现 ⇒ **`FAIL`**（契约错）；
     - 活跃用例在本靶场报告**缺失**（哪怕 `command` 退出码为 `0`）⇒ **`FAIL`**（点名缺失 `E2E-ID` 与 `exec_ref`）；
     - 命中结果为 `failed` / `error` ⇒ **`FAIL`**（回填 `red`）；
     - 命中结果为 `skipped`（活跃用例不得跳过）⇒ **`FAIL`**（不得回填 `green`，且不放行 `SKIP exit 0`）；
     - 命中结果为 `blocked` ⇒ 记前置阻塞（归入 `env_not_ready` 同类 `SKIP` 口径，不得回填 `green`，且阻断 `atlas_verify` 留档）。
  3. **版本与环境新鲜度封口（堵死 `result_command` 与短 SHA 绕过）**：
     - **唯一免 `target_revision` 条件**：仅当该靶场声明了 `command` 并在本轮由 Atlas 现场执行（先删旧 `result` 若为 `result` 模式、或记录 `run_started_at` 并验证 `result` 文件 `mtime >= run_started_at`）时允许省略 `target_revision`；**只要省略 `command`（包括纯 `result_command` 读取离线/CI 报告）**，信封**必须**提供 `target_revision`（缺失 ⇒ **`FAIL`**）。
     - **SHA 与脏树校验**：`target_revision` 必须匹配 `^[0-9a-fA-F]{7,40}$` 并前向匹配当前 `HEAD`（`cur_head.startswith(target_revision.lower())`，禁用无长度下限的双向前缀匹配）；非 git 仓库下无 `command` 的离线报告直接 **`FAIL`**（无法验证版本）。工作区脏树检测复用 `load_layout(root)` 与 `refresh_structure` 口径（含半暂存 index≠worktree 必判脏，以及 `structure.local_dirty_paths` 豁免），只豁免 `.atlas/`、`.adapter-out/` 与 `<e2e_reviews_dir>/`（**不整目录豁免 `product/`**，`cases/*.md`、`stack-profile.yaml` 与适配脚本未提交改动均判过期 **`FAIL`**）。
     - **环境标识**：配置了 `target_env` 时，报告中的 `target_env` 必须存在且相等（不匹配 ⇒ **`FAIL`**）。
  4. **来源诚实性**：`source == "manual"` 时，**`atlas_check` 直接判 `FAIL`**（退出码 1，明示「人工证据不得进入自动验收通道，请走 `manual.md` 或 `e2e_console`」），绝不用 `SKIP`（exit 0）静默放行。
  5. **多靶场 & `hybrid` 聚合优先级**：`FAIL > SKIP (env_not_ready) > PASS`。所有靶场（与 `hybrid` 下的 UI 轨）均通过才写 `.atlas/runs/e2e-external-results.json` 并记 `ok`；**任一靶场或 UI 轨失败或 `SKIP` ⇒ 删除/不写外部结果快照**，确保 `atlas_verify` 永不读到半残或陈旧快照。

#### (5) 下游门禁与消费端接线（`atlas_check` / `atlas_verify` / `e2e_console` / `gates.md`）

- **`scripts/atlas_check.py` 与 `scripts/e2e_trigger.py`**：
  - `check_serial_execution`（`:453-481`）：`runner == "external"` 时检查 `e2e.external.targets` 已配置即记 `ok`（注明「外部执行由项目自保串行，不适用 playwright.config.ts」），不再误报 `无 playwright.config.ts（E2E 资产未建）`；`hybrid` 仍核验 `playwright.config.ts`。
  - `e2e_readiness()`（`:982-1002`）与 `scripts/e2e_trigger.py`（`:71-76`）：按 `e2e.runner` 分流就绪判断——`external` 不检查 `app_base_url` / `.spec.ts` / `app_login`，改检查 `e2e.external.targets[]` 与 `.atlas-external-manifest.json` 存在性及外部探针；`hybrid` 合并两轨就绪归因（同步更新 `tests/test_atlas_check_e2e_skip.py`）。
  - `check_e2e`：
    - 时序：**先运行两轨静态校验与环境探针 → 两轨均未就绪则早退 `SKIP`（不跑 `e2e.reset`）→ 至少一轨就绪时先执行一次 `e2e.reset` → 再执行各就绪轨的测试**（`scripts/` 目录早退条件在 `external` / `hybrid` 下同步放宽，不因无 `.spec.ts` 误报未建）；
    - `--page <slug>` 在 `hybrid` 下先查页面表路由：`/` 走 UI 单页，`external:<target>` 只跑对应单 target 并过滤该 `<slug>` 活跃用例；
    - **遵循 `payload_violations`（`:150-209`）**：外部靶场行的 `command` 载荷字段固定置空 `""`，真实执行命令与输出放入 `detail` / `full_output` 并将 `FORBIDDEN_PAYLOAD_PATTERNS` 敏感旗标脱敏为 `[redacted-flag]`（不得在 `self.failures.append` 新增非白名单键）。
- **`scripts/atlas_verify.py`**：
  - `step_run` 改用 `atlas_check.py --root <root> --json` 消费结构化 `rows[]`（并在 `_parse_rows` 兼容回退中同时识别 `name == "E2E" and summary.startswith("真跑")`、`E2E 真跑` 与测试夹具 `e2e_real_run`），解决纯文本分词截断含空格行名导致停环漏命中的陷阱；
  - `step_run` 后检查 `rows` 中 `E2E 真跑` 行状态：**若为 `SKIP` 或 `FAIL`，立即停环（不跑 `step_backfill`、不写 `<日期>-verify/` 留档），返回失败 `exit 1`**（防止停掉靶场时写出当日留档并短路同日再次运行；`atlas check` 在无 E2E 仓库仍保持 `SKIP exit 0`）；
  - `_draft_from_results` 接口扩展为传入 `root`（内部按 D194 `ATLAS_RUN_DIR` / `/tmp/atlas-e2e/<repo>/current/results.json` 兜底 `lay.e2e_run_dir` 读 Playwright 结果，并读 `<root>/.atlas/runs/e2e-external-results.json` 汇总外部结果，同步兼容 `tests/test_atlas_verify.py` 现有调用）；`_fail()`（`:427-432`）补充读取外部失败明细。
- **`scripts/e2e_console.py` & `templates/e2e/console/app.js`**：
  - `page_routes` 与 `read_sources()` 兼容 `external:` 路由与 `runner == "external|hybrid"`（`external` 模式下不再提示「缺 `app_base_url`」）；`snapshot()` 为每条用例输出 `case_runner`（`playwright | external`）、`external_target`、`exec_ref`；
  - **指纹新鲜度（按 `target` 隔离，绕开 D198 提前返回）**：在 `case_review_state` 中针对 `external` 用例独立叠加所属靶场的 `adapter_paths[]` 文件哈希与 `targets[]`（`command`/`probe_command`/`result_command`/`run_case_command`）配置摘要比对，既避免被 D198 的 `fp.case` 早退分支旁路，也不污染 `hybrid` 下 UI 用例的 `fresh` 状态；
  - **控制台执行分流与交互**：`Runner.start` 与 `Handler._run` 按 `case_runner == "external"` 走独立执行路径（跳过 `nodeid`、`auth_state.preflight`、`resolve_pw` 与 `pw_runner.probe_browser`），`app.js` 对 `external` 用例豁免 `⚠ 无 node id` 提示；`external` 用例卡片渲染 `RUNNER: EXTERNAL` + `exec_ref`；若对应 target 配置了 `run_case_command`，经环境变量 `ATLAS_EXTERNAL_EXEC_REF` 安全传入单条运行；**未配置 `run_case_command` 时禁用假单条按钮**，提示走整靶场 `atlas check` / `atlas verify` 回填或仅做人工审阅（`events.jsonl` 账本语义不变）。
- **`shared/gates.md` `E2E 真跑` 行 1,600 字符上限处理**：
  - 当前 `shared/gates.md:103` 已达 `1,598 / 1,600` 字符。按 `shared/global-rules.md` §13 口径，把该行既有历史因果长句与日期流水下沉至 `DESIGN.md` D 行及 `rings/e2e/reference.md`，`shared/gates.md` 只保留「判据 + 不查什么 + 触发物 + `M###` 钉编号清单（必须全部保留以通过 `test_canonical_consistency::check_pin_registration`）」单行指针，确保压缩后包含 `M336–M340` 仍在 ≤ 1,600 字符内。

---

### 2.2 最强反方与否决备选

**最强反方**：既然仓内已有 `backend_abi_v2`，为什么不直接在 `backend_test` 里补齐 `target_revision` 和 `probe` 并接入 `workflow_finish`？且只靠页面级 `external:<target>` 分轨会不会对既有页面想补一条 CLI 用例造成不便？

**逐条否决的备选**：

1. **备选「只在 `backend_abi_v2` 侧补齐，不接 `e2e-index.md`」**：`backend_abi_v2` 无 `E2E-ID` 安定编号与 `e2e_console` 人工签字账本，混合项目会被撕成两张互不相通的验收表，与 #101 要求的「统一验收用例与证据契约」冲突；否决。
2. **备选「允许在 UI `/` 页面分片里用用例级 `runner: external` 混写」**：会直接造成 `validate_testids`、`gen_e2e_scripts`、`R10` 与控制台的分片归属冲突，且给 UI 用例留出一条「写一句 `runner: external` 即可跳过 `testid`/`step`/`expected` 全套守卫」的后门；页面级 `external:<target>` 分轨只需要在页面表多建一个逻辑页名（如 `orders-api`），换取全链完全正交；否决。
3. **备选「直接修改 `shared/schemas/backend-abi-v2.json` 塞入 `blocked` 和信封字段」**：破坏已冻结的 P0 契约；新建独立 `e2e-external-report.json` 仅多一份 schema 文件，实现零回归隔离；否决。

**证伪条件（任一出现即判本方案失败）**：

1. 原有 `node-playwright` 项目（含未改动模板/测试）在改动后判定或生成物发生变化，或 `shared/gates.md` `E2E 真跑` 行超过 1,600 字符。
2. `external` 或 `hybrid` 模式下，停止靶场后 `atlas_verify` 读残留快照回填 `green`，或写出 `<日期>-verify/` 导致当日拉起靶场后重跑被短路。
3. 省略 `command` 改用 `result_command` 读取静态旧报告、或提交 1 字符短 `target_revision`、或工作区未提交 `cases/*.md`/适配脚本改动时，门仍判绿。
4. 在 `e2e.runner == "node-playwright"` 仓内写入 `runner: external` 或 `exec_ref` 能绕过 `testid`/动词检查，或通过多靶场同名 `test_id` 顶替缺失靶场的用例。

---

### 2.3 兼容性与代价

- **向后兼容**：`e2e.runner` 缺省保持 `node-playwright`；`e2e-index.md` 主表列头与 `workflow_finish.check_e2e_precondition` 零改动。
- **不新增 `VALIDATORS` 门数**：复用既有校验器与 `E2E 真跑` 门；同步更新 `install.py`（`c(...)` 自检新增 `_support/e2e_external.py` 与 `shared/schemas/e2e-external-report.json`）、`scripts/ledger_snapshot.py` 计数锚、`templates/stack-profile.yaml`、`_support/solution.py:2151` 与 `tests/test_validators.py:2977-3025`。
- **明确不做（不在本案范围内）**：
  - 不在 Atlas 仓内新增具体语言/协议内置适配器目录；
  - 不修改 `validate_backend_abi_v2.py` 与 `shared/schemas/backend-abi-v2.json` 的现行 P0 契约；
  - 不在父仓 `成员依赖:` 跨仓聚合模式中把成员仓的外部靶场拉进父仓执行（父仓仍只聚合只读摘要）。

---

## 3. 改动面清单

- [ ] **契约、Schema 与技能（严守 `global-rules.md` §1 零框架名）**：
  - `shared/stack-profile.md`（§2 补齐 `e2e.runner` 三值、`e2e.external` 及所有子键，满足 `test_canonical_consistency`）
  - `shared/schemas/e2e-external-report.json`（新增外部报告 schema）
  - `rings/e2e/reference.md`、`skills/atlas-e2e/SKILL.md`（`external:<target>` 分轨、`exec_ref`、AI 自主接线与反假绿纪律）
  - `shared/gates.md`（压旧历史叙事下沉至 `DESIGN.md`，在 ≤1,600 字符内并入外部门判据与 `M337–M341`）
  - `templates/stack-profile.yaml`（同步三态说明，对齐 `test_canonical_consistency`）
- [ ] **共享内核（`_support/`，严守无反向依赖 `validators` 棘轮）**：
  - `_support/stack_profile.py`（`parse_profile` 支持 `e2e.external.targets[]` 嵌套对象列表 + 白名单）
  - `_support/case_block.py`（`exec_ref` 标量解析 + 格式校验 helper）
  - `_support/e2e_external.py`（新增：探针 `probe_tcp`/`probe_command`、独立 schema 校验、按 `target` 对齐 manifest、SHA 7–40 位校验 + layout 脏树检查、`source` 硬门；仅复用 `backend_exec_v2` 底层读取/JUnit 原语）
  - `_support/solution.py:2151`（同步三态初始化说明）
- [ ] **校验器（`validators/`）**：
  - `validators/validate_stack_profile.py`（`e2e.runner` 三态闭集 + `e2e.external` 字段与互斥检验）
  - `validators/validate_e2e_index.py`（`page_rows` 正则与 `external:<target>`、外部用例精确豁免表、同靶场 `exec_ref` 唯一性、禁止混页）
  - `validators/validate_testids.py`（`external` 记 `N/A`、`hybrid` 严格剔除 `external:` 分片）
- [ ] **脚本与控制台前端（`scripts/`、`templates/e2e/console/`）**：
  - `scripts/gen_e2e_scripts.py`（`page_urls` 兼容、写出 `.atlas-external-manifest.json`、模式切换残留清理）
  - `scripts/atlas_check.py`（`check_serial_execution`、`e2e_readiness`、前置清理外部快照、探针→`reset`→执行、`--page`、`payload_violations` 安全载荷、聚合优先级）、`scripts/e2e_trigger.py`（`external`/`hybrid` 就绪判断）
  - `scripts/atlas_verify.py`（`step_run` 改用 `--json` 并容错 `_parse_rows`、`E2E 真跑` 为 `SKIP` 时禁 backfill/禁留档、`_draft_from_results` 兼容 D194 与外部快照、`_fail` 外部摘要）
  - `scripts/e2e_console.py` + `templates/e2e/console/app.js`（`page_routes`、`read_sources`、`snapshot`、按 target 隔离 `adapter_paths` 指纹、`Runner`/`Handler` 分流与 `run_case_command` / 只读展示）
- [ ] **安装自检、测试与台账**：
  - `install.py`（登记 `_support/e2e_external.py` 与 `e2e-external-report.json` 自检）、`scripts/ledger_snapshot.py --write`
  - `tests/test_shared_kernel.py`、`tests/test_validators.py`（含 `:2977-3025` 单轨锁更新）、`tests/test_gen_e2e_scripts.py`、`tests/test_atlas_check.py`、`tests/test_atlas_check_e2e_skip.py`、`tests/test_atlas_verify.py`、`tests/test_e2e_console.py`、`tests/test_gate_registry.py`、`tests/test_canonical_consistency.py`
  - `docs/map/`、`DESIGN.md`、`CHANGELOG.md`、`proposals/RFC-20261103-04-installer-golden/`

---

## 4. 验证与变异钉设计

每条先写「必红断言」，再最小实现到绿；变异钉 docstring 首段以 `M###` 开头，按四段协议留证（跑前清 `__pycache__` + `PYTHONDONTWRITEBYTECODE=1`）。

| 钉 | 位置 | 注入（反事实破坏） | 预期红 |
|---|---|---|---|
| **M337** | `tests/test_validators.py` | `validate_stack_profile` 退回单轨、或 `validate_e2e_index` 允许同靶场两条活跃用例绑定同一 `exec_ref` / 允许 `node-playwright` 下写 `exec_ref` | `external`/`hybrid` 配置用例红；同 `exec_ref` 借绿与绕过夹具放行导致断言红 |
| **M338** | `tests/test_gen_e2e_scripts.py` | `external` 分片仍校验 `app_base_url`/`app_login` 或发射 `.spec.ts`，或 `hybrid` 下 `validate_testids` 未剔除 `external:` 分片 | 无浏览器生成用例与 `hybrid` testid 夹具红 |
| **M339** | `tests/test_atlas_check.py` | `check_e2e` 忽略 `probe_tcp`/`probe_command` 失败继续跑测试，或仅按 `command` exit 0 判绿忽略缺失 `exec_ref` / 跨靶场串名 | 停掉靶场夹具未报 `env_not_ready`；漏用例 exit 0 与跨靶场顶替夹具未拦截红 |
| **M340** | `tests/test_atlas_check.py` | 新鲜度摘掉 `result_command` 必填 `target_revision`、退回 1 字符短前缀匹配、整目录豁免 `product/` 脏树、或允许 `source: "manual"` 不判 `FAIL` | 4 类防假绿负向夹具（`result_command` 无 SHA / 短 SHA / 改 `cases/*.md` 未提交 / `source: manual`）未拦截红 |
| **M341** | `tests/test_atlas_verify.py` / `tests/test_e2e_console.py` | `atlas_verify` 在 `E2E 真跑 = SKIP` 时仍回填旧快照或写当日留档短路，或 `e2e_console` 仍按 `nodeids`/`pw_runner` 拒绝 `external` 列表/审阅 | `SKIP` 防短路夹具红；无浏览器控制台列表与指纹 `stale` 用例红 |

**§4.5 留出验证与同根病案对照**：

- **三态归属（按 `shared/gates.md` §2.5 / `shared/independent-review.md` §9）**：**`闭族`**——留出三例在真装配仓实跑全绿（见「落刀执行记录」），留出独立性三条已由 fresh-context 独立评审当场重放全部通过（① 判据输出翻转 · ② 变异增量杀伤 · ③ 结构不可达），判定记录见 `proposals/REVIEW-20261216-02-c-holdout-independence-replay.md`。
- **同根病案映射**：
  - `duty-review/bugs.md` E2E 段 **同根归纳①**（`#19/#20/#23/#R2` 契约与生成器/校验器不同步）⇒ 收敛到页面级 `external:<target>` 单轨分流 + `_support/{stack_profile,case_block}.py` 单源解析；
  - **同根归纳③**（`#24/#25/#28/#29/#30` 运行链默认值与入口分裂）⇒ `atlas_check`、`atlas_verify`、`e2e_console` 共用 `_support/e2e_external.py` 探针、清场与报告核对；
  - `bugs.md:46`（栈起没起探针盲区）⇒ 技能指引强调 `probe_command` 应做真实业务/健康探针而非仅依赖端口连通。
- **独立留出端到端夹具（3 例，全部在真实无 Node / 无浏览器临时仓运行，严禁 monkeypatch）**：
  1. **模拟 Go/gRPC 验收与 `SKIP` 防短路夹具**：真实起本地 TCP socket 靶场 → 冒烟 exit 0 缺用例判红 → 停掉 socket 跑 `atlas_verify` 判 `env_not_ready` 且**不回填/不落留档** → 当日重起 socket 跑全量报告 + 匹配 `HEAD` 后 `atlas_verify` 不被短路、回填 `green` → `workflow finish` PASS。
  2. **多靶场共存与隔离夹具**：同一仓接入 `svc-a`（TCP 探针）+ `cli-tool`（`probe_command` + `result_command`），验证不改用例/结果核心 schema 即可并存，且 `svc-a` 报告不能顶替 `cli-tool` 缺失用例、`svc-a` 失败不被 `cli-tool` 通过掩盖。
  3. **`hybrid` 混合模式 + 负向防假绿全集夹具**：同一 `e2e-index.md` 混有 `/` UI 页（含 mocked/stub）与 `external:` 页，验证 `validate_testids` 不误报外部切片、外部 `env_not_ready` 时清场不读旧快照；并现场验证 `source: "manual"`、`result_command` 无 SHA、1 字符短 SHA、未提交 `cases/*.md` 脏改动四类负例均硬失败 `FAIL`。

**落刀执行记录（2026-12-16）**：

- **留出三例**：`tests/test_e2e_external_holdout.py` 落地并实跑绿（每例在独立临时 git 仓经 `bash install.sh` 真装配，起真实子进程与本地 TCP socket，零 monkeypatch）。除上述三条主线外，第 1 例另断言「停服时索引逐字节不变 + 不产 `<日期>-verify/` 留档 + 失败步恰为 `run`」，第 3 例四类负例逐条断言**具体拒收原因**（`manual` / `必须提供 target_revision` / `7-40 位` / 点名 `cases/ext.md`），防「因无关门红而误判拦截生效」。
- **变异钉**：M337–M341 共 19 个注入切片全部咬住（基线绿 → 注入 rc=1 → 逐字节还原 → 复绿），脚本与逐切片日志（含注入 diff）在运行态 `.atlas/runs/mutation-proof/`，不入库。
- **落点修正（与上表两处不一致，已按实测补齐）**：① `M340` 的「1 字符短 SHA」负例原表记在 `tests/test_atlas_check.py`，实装只在留出夹具里 ⇒ 已把该负例补进 `test_check_e2e_external_anti_false_green_and_payload_safety`；② `M339` 的「跨靶场串名」负例同缺 ⇒ 已补「`svc-a` 报告塞入 `svc-b` 的 `test_id` 不能顶替」到同一用例。补齐后两处落点与上表一致，重跑全量复绿。
- **`M339` 反事实口径修正**：初版注入「按靶场取用例集退化为全靶场并集」实测**不咬**——并集只会让缺失检查更严，不是假绿形态；已改为真实假绿形态「报告 `executions` 为空即视为该靶场无用例直接判绿」，此时咬住。记录在此以防后人按初版口径复现失败。
- **落刀自检发现并修复的缺口（不在原方案内）**：`_run_external_e2e` 的 `has_fail` 分支原本调用 `write_external_results`，把带 `draft` 的完整快照落在失败批上——与本节 ⑤「任一靶场失败即不写外部结果快照」相反，一旦有人重跑 `atlas_verify` 前的中间态，回填路径就可能读到 `ok: true`。现改为失败批只落 `.atlas/runs/e2e-external-failures.json`（`backfillable: false`、`draft` 恒空、只带诊断明细），`atlas_verify` 的失败取证改读该文件；契约补进 `rings/e2e/reference.md` §5 执行口径第 5 条，`tests/test_atlas_check.py` 补「失败批不得留下可回填快照」断言。
- **同批连带修复**：新增的失败诊断明细同样是**单批证据**，但 `clear_external_results` 起初只清结果快照 ⇒ 上一批的失败明细会跨轮存活、被当成本轮证据读出。现改为两个文件一起清，并补「下一轮起跑必须清掉上一批失败明细」断言。

---

## 5. 批次、风险与回滚

- **建议落刀批次**（待本 RFC 双评定案、且当前工作树 `RFC-20261216-01` 收口后再开批）：
  - **批 A**：独立 schema + `_support/{stack_profile,case_block,e2e_external}.py` + 契约与 `skills/atlas-e2e` + `shared/gates.md` 压缩先行 + `validate_stack_profile` / `validate_e2e_index` / `validate_testids` + `M337`（同批在 `gates.md` 登记 `M337`）；
  - **批 B**：`gen_e2e_scripts` + `atlas_check` / `e2e_trigger` + `atlas_verify` + `M338–M340`（同批在 `gates.md` 登记 `M338–M340`）；
  - **批 C**：`e2e_console` + `templates/e2e/console/app.js` + `M341`（同批在 `gates.md` 登记 `M341`）+ `install.py` / golden / `docs/map` / 3 例留出夹具全量实跑收口。
- **回滚**：按批 `git revert`；因 `node-playwright` 缺省路径零改动，回滚不影响任何既有项目。

---

## 6. 两轮双评处置

### 6.1 第一轮（v1 → v2）

| 意见 | 来源 | 处置 |
|---|---|---|
| C1 / M3 报告 schema 与冻结 `backend-abi-v2.json` 冲突 + `result_command` 缺新鲜度封口 | R1, R2 | **采纳**：新建 `shared/schemas/e2e-external-report.json`，仅复用 `backend_exec_v2` 底层原语；仅本地执行 `command` 可免 `target_revision`，纯 `result_command` 同样强制 `target_revision` |
| C2 / C2.3 `atlas_verify` 在 `SKIP` 时回填残留快照并当日短路 + D194 路径 | R1, R2 | **采纳**：`check_e2e` 入口及失败/`SKIP` 先清外部快照；`atlas_verify` 见 `E2E 真跑 = SKIP/FAIL` 立即停环不 backfill 不留档；`_draft_from_results` 兼容 D194 与外部快照 |
| C3 / M1 用例级 `runner: external` 与页面级 `external:` 冲突造成绕过 | R1, R2 | **采纳**：取消用例级 `runner: external` 覆盖，严格按页面表 `路由: external:<target>` 分轨，`node-playwright` 下禁 `external:` 与 `exec_ref` |
| C3 / M2 `validate_e2e_index` 遗漏 `page_rows` L965 与豁免清单；`validate_testids`/`gen_e2e_scripts`/`atlas_check` 遗漏硬编码 `/`、`check_serial_execution`、`e2e.reset`、`--page`、`payload_violations` | R1, R2 | **采纳**：逐项补齐精准位置与豁免清单；外部行 `command` 载荷置空防撞 `READONLY_COMMAND_HEADS` |
| C1(R2) / M1(R1) `_support/stack_profile.py` `parse_profile` 不支持 `e2e.external.targets[]` | R1, R2 | **采纳**：扩 `_E2E_SUBBLOCK_KEYS` 与嵌套 `- name:` 字典列表解析 |
| M3(R1) / C2.1(R2) 多靶场 `test_id` 隔离与部分就绪/失败聚合 | R1, R2 | **采纳**：信封增加必填 `target`，按靶场隔离比对，聚合优先级 `FAIL > SKIP > PASS` |
| M4(R1) / C2.2(R2) 短 SHA 前缀漏洞与硬编码 `product/` 脏树豁免 | R1, R2 | **采纳**：强校 `^[0-9a-fA-F]{7,40}$` + 前向匹配；复用 `load_layout` 与 `refresh_structure` 半暂存/`local_dirty_paths`，不豁免 `product/` |
| M5(R1) / C3.1(R2) `shared/gates.md` 1,598/1,600 上限 + 不存在的 `e2e_console` 行 + `install.py` / `tests/test_validators.py:2977` / `templates` / `_support/solution.py` / `global-rules.md` §1 | R1, R2 | **采纳**：规划历史叙事下沉 `DESIGN.md` 以保 ≤1,600 且全留 `M###`；修正同步清单；明确零框架名纪律 |
| M4(R2) / M2(R1) `e2e_console` 适配脚本指纹、`run_case_command`、单条禁用与 `source: "manual"` / `skipped` 定级 | R1, R2 | **采纳**：增 `adapter_paths[]` 与命令摘要入指纹；可选 `run_case_command`（env 传参）否则禁假单条按钮；`source: "manual"` 与活跃 `skipped` 定死为 `FAIL` |
| §4.5 三态与 `hybrid` 留出夹具缺失 | R1, R2 | **采纳**：声明 `未闭族`（落刀升级 `闭族`），补第 3 例 `hybrid` + 四类负向留出夹具 |

### 6.2 第二轮定向复核处置（v2 → v3）

- **R1 第二轮结论**：**通过**（0 Critical / 0 Major / 5 Minor 实现边界提示，全部采纳进 v3）。
- **R2 第二轮结论**：**修后通过**（1 Critical / 3 Major / 3 Minor，全部采纳进 v3）。

| 意见 | 来源 | 处置 |
|---|---|---|
| C1(R2) / Min2(R1) `atlas_verify._parse_rows` 截断 `"E2E 真跑"` 致 `SKIP` 停环漏命中 | R1, R2 | **采纳**：`step_run` 改用 `atlas_check.py --json` 消费结构化 `rows[]`（文本回退同步识别 `E2E`+`真跑` 与 `e2e_real_run`） |
| M1(R2) `atlas_check.e2e_readiness()`、`e2e_trigger.py` 与 `test_atlas_check_e2e_skip.py` 漏改 | R2 | **采纳**：纳入 v3 §2.1(5) 与 §3 清单，按 `e2e.runner` 分流就绪判定 |
| M2(R2) / Min1(R1) `result` 直指 JUnit XML 与信封必填字段冲突 | R1, R2 | **采纳**：定死 `result`/`result_command` 统一只收 `e2e-external-report.json` 信封 JSON（JUnit XML 经 `result_command` 包装） |
| M3(R2) / Min4(R1) `e2e_console` 指纹跨靶场污染、D198 早退与 `Runner.start` 预检 | R1, R2 | **采纳**：按 `target` 独立叠加 `adapter_paths` + 配置摘要；`Runner.start`/`Handler._run` 按 `case_runner` 分流绕开 Playwright 预检，并确保新 schema 只用 `governance_schema._ALLOWED` 子集 |
| Min3(R1) `_support/stack_profile.py` 保留未知键与支持行内 `adapter_paths: [...]` | R1 | **采纳**：§2.1(2) 明确保留 target 内任意键值以便校验器拒收未知键，并兼容单行/多行列表 |
| Min5(R1) / Min1–3(R2) 分批 `M###` 登记顺序、`e2e.reset` 探测后执行、`pages[]` 禁跨靶场、`detail` 旗标脱敏与消去触发扫描词 | R1, R2 | **采纳**：批 A 先行压缩 `gates.md` 并逐批同步 `M###`；`reset` 置于探针就绪后、测试前；`pages[]` 禁跨 `external:<target>`；`check_serial_execution` 令牌记 `ok`；替换掉 `atlas_defer` 提示词 |

### 6.3 落刀后独立复核处置（fresh-context，2026-12-16）

落刀完成后另派一名 fresh-context 审查者独立复核**实现**（只读、禁跑全量、只跑定向测试并自行重跑 `git diff --name-only` / `closeout_derive.py`）。结论「修后发布」，提出 2 Critical / 4 Major / 4 Minor，全部逐条核对后处置如下（凡涉代码的均补了必红断言并做撤掉即红、还原即绿的咬合验证）：

| 意见 | 级别 | 处置 |
|---|---|---|
| 活跃用例集只信 `.atlas-external-manifest.json`，manifest 空/过期时「零用例」判 ok 并写回填快照 ⇒ `atlas_verify` 出伪 PASS 留档 | C | **采纳**：`atlas_check` 以索引主表活跃用例集对账 manifest，缺登记即 FAIL 并点名 `case_id`（`_index_active_external_cases`） |
| `command` 只验「跑过」不验「产出了本次报告」，no-op 命令即可买断全部新鲜度豁免 | C | **采纳**：`result` 按 `mtime`、`result_command` 按它读回的文件 `mtime` 判定；声明 `command` 却只用 `result_command` stdout 交付 ⇒ FAIL（无法证明与本次执行相关） |
| 脏面只取 `git diff`，`git add` 后未提交的用例/适配脚本改动对新鲜度门隐形 | M | **采纳**：脏面改取 `git diff HEAD`（暂存面 ∪ 工作树面） |
| `structure.local_dirty_paths` 可申报 `product/` 整目录，把新鲜度门整体关掉 | M | **采纳**：申报条目覆盖到 `product/e2e/cases/`、索引、`scripts/`、`stack-profile.yaml` 时对该路径不生效 |
| `hybrid` 下 UI 轨 FAIL 时，外部轨已写下的回填快照不被清掉 | M | **采纳**：FAIL 分支与 SKIP 分支同样清场 |
| 声明 `command` 但无任何探针时，靶场未起被判 FAIL 而非 `SKIP env_not_ready` | M | **采纳**：探针豁免收窄为「纯离线且未配 `command`」 |
| `M340` 钉 docstring 与实际咬合面不符 | m | **登记**：M337–M341 的分工以 §4 表为准，`test_atlas_verify.py` 的 M340 docstring 描述其真实咬合面（verify 侧 SKIP 停环与外部结果合并），`atlas_check` 侧 4 类负例归 M339；两处不再互相引用错误钉号 |
| `_git_head_and_dirty` 与 `refresh_structure.load_local_dirty_paths` 平行实现 | m | **登记为已知重复判据面**：`_support/` 不能反向依赖 `scripts/`，两处语义已对齐（前缀/精确匹配一致），待出现第三个消费者时再抽单源 |
| `test_canonical_consistency::test_m193_declared_pin_must_be_registered` 在本机红（`ModuleNotFoundError: ledger_snapshot`） | m | **非本案引入**：该用例自带最小夹具仓缺 `scripts/ledger_snapshot.py`；真实仓实测 `check_pin_registration` / `check_pin_implementation` 均 `ok=True`（255 枚登记钉全有实现证据），M337–M341 登记面无缺 |
| `e2e_probe_reachable` 在 `hybrid` + 非 external 页时只探 `app_base_url` | m | **不修**：归因正确（随后全量分支按 `SKIP` 收敛），仅 `e2e_trigger` 提示语先后顺序略绕，不影响判定 |

新增变异钉 **M342**：撤掉「脏面含暂存面」或「申报面不得覆盖判分资产」任一判据 ⇒ `tests/test_shared_kernel.py::test_e2e_external_freshness_dirty_surfaces_and_probe_gate` 红。
