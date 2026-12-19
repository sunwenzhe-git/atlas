# atlas 共享契约 — stack-profile 与适配器

> atlas 核心只读 `<资产根>/stack-profile.yaml`（默认 `product/stack-profile.yaml`，由项目根 `atlas.config.yaml` 解析）来认识项目；本文件是它的**字段契约**与**适配器契约**的唯一正文。
> 各环按路径引用 `.atlas/shared/stack-profile.md`。

## 1. 位置与生成

- 路径：`<项目根>/<资产根>/stack-profile.yaml`（默认 `product/stack-profile.yaml`；资产根由 `atlas.config.yaml` 的 `layout.assets_root` 解析）。
- 由 atlas 与用户确认后生成；**生成或改写必须过用户确认门**（见 `global-rules.md` §7）。
- 字段缺失会让对应能力降级，降级行为见各环契约。

## 2. 字段契约

### `product`

产品名。项目级资产的归属维度：**一个产品一份 atlas 资产**。

### `origin`

项目的**来源形态**（2026-09-26 补）。它决定各环的**默认形态**，是 atlas 认识项目时最先读的一格。

| 取值 | 含义 | 各环默认 |
|---|---|---|
| `greenfield`（**缺省值**） | atlas 从 0 建这个产品 | testid 应然 = 用例分片、实然 = 前端源码（E1，与 adopt 同源） |
| `adopt` | 既有项目接入（接手 / 维护既有实现） | testid 实然 = 真实 UI（与 greenfield 同源）；产品事实走「增量起步」 |

- **缺省 = `greenfield`**：未声明时按既有行为处理（向后兼容，不会静默切形态），校验器记 **WARN** 提示补齐。
- **只定默认，不剥夺能力**：`origin` 只定**默认形态**；`apply` 的三问门（`apply/reference.md` §3.1）按需求逐条决定拉起哪些环（E1：原型环已移除）。
- 非法取值 = **FAIL**（`validate_stack_profile.py` 的枚举门）。
- **各环的分支正文不在本文件**：testid 真相源与抽取源见 `rings/e2e/reference.md` §4 与 `single-source.md` §1；接入动作见 `apply/reference.md`。本文件只定义这一格的取值与语义。

### `apps[]`

| 字段 | 必填 | 取值 / 含义 |
|---|---|---|
| `name` | 是 | app 标识 |
| `path` | 是 | 相对项目根的路径 |
| `kind` | 是 | `frontend` \| `backend` \| `fullstack` \| `mobile` |
| `role` | 是 | `landing` \| `legacy`（决定结构事实去向，见 `layout.md`） |
| `stack` | 是 | 自由文本，**仅供展示**；atlas 不据此做任何判断 |

### `adapters`

五个可枚举事实类别，各声明一个适配器名或 `null`（`topology` 自 RFC-20261125-01 起登记为全局类别；缺失时对应能力显式 UNVERIFIED，不冒充通过）：

| 键 | 对应结构事实类别 |
|---|---|
| `routes` | C 路由 / 页面清单 |
| `api` | D 接口清单 |
| `models` | E 数据模型清单 |
| `tests` | H 测试现状 |
| `topology` | 全局 Runtime Topology（Compose/Helm/Kong 静态节点与边） |

- 值为 `null` → 该类别降级为 agent 撰写，结构基线 `README.md` 标 `maintained_by: agent`。
- 值为非空 → 必须能被解析到 `adapters/` 下的可执行脚本（解析规则见 §3.3）。

### `graph`（已移除）

> **【引擎 2026-11-19 退役（RFC-20261119-01 / D202）；2026-12-08 段面随 cgc 兼容 shim 一并删除】**：本段不再属于契约——解析器不收该段内容，校验器检测到顶层 `graph:` 段（含 `graph: null`）即 FAIL 并提示删除。代码定位改走两级轻量语义透镜（`global/cognition.fras` 与 `current/<domain>/cognition.fras`，接触面见 §3.6）。

### `e2e`（含已退役的 `prototype`）

| 段 | 字段 | 说明 |
|---|---|---|
| `prototype` | （已退役，E1） | **atlas 不再消费任何字段**；存量项目可保留（历史）或删除。原型环移除见 `3508 §92` |
| `e2e` | `runner`（`node-playwright`（缺省）\| `external` \| `hybrid`（`node-playwright` 与 `external` 同仓共存，按索引页面表 `路由` 的 `/` vs `external:<target>` 分流）；`python-playwright` 已退役，B201-4/3507 BO）/ `cases_dir` / `index` / `scripts_dir` / `app_base_url`（`node-playwright` / `hybrid` 使用，**可含 query = 宿主注入型前提**，如 tenant；生成物负责带到每一跳，见 `rings/e2e/reference.md` §5.5；`ATLAS_BASE_URL` 只覆盖 host；纯 `external` 时可空）/ `node_modules`（node 运行器的依赖目录：据此定位可执行文件，**并校验 `@playwright/test` 从 `e2e.scripts_dir` 出发可解析**——判据 = 依赖可导入性，不按路径存在；ESM 项目下 `NODE_PATH` 无效、不再作判据（issue #24 / `DESIGN.md` D101）；纯 `external` 时不检查）/ `reset`（可选：真跑前执行的靶场重置 shell 命令串，项目相对 cwd；null = 无重置，合法降级）/ `viewport`（可选：形如 `1440x900`，生成 `use.viewport = { width, height }`；缺失不写该键）/ `color_scheme`（可选：`light` \| `dark` \| `no-preference`，生成 `use.colorScheme`；缺失不写该键） / `route_style`（可选：`hash`——HashRouter + 子路径壳前缀靶场：壳前缀与 hash 形态由 `app_base_url` 一处承载，用例侧只写业务段路由，生成期统一重组（`RFC-20261122-01`，见 `rings/e2e/reference.md` §5.5 ⑥）；缺失 = 未声明，全链逐字节零变化；词表外值生成器中止） | 用例组织与**单段执行**（真实应用；E1 起原型靶场已退役） |
| `e2e` | `external`（子段：`targets[]`，每项含 `name` / `target_env` / `probe_tcp` / `probe_command` / `command` / `run_case_command` / `result` / `result_command` / `adapter_paths` / `timeout_s`） | **外部执行器目标登记表**（2026-12-16 补，`RFC-20261216-02`）：`e2e.runner` ∈ `{external, hybrid}` 时**必填**且 `targets[]` 非空（`runner=node-playwright` 下禁止声明）。每个 target 映射索引页面表的一条 `external:<name>` 路由。字段契约：① `name`（必填，匹配 `^[a-z0-9-]+$`，全表唯一）；② 探针：`probe_tcp`（`<host>:<port>`）或 `probe_command`（无 shell 的 argv 串）；均在 `command` / `result` 之前执行，不可达 ⇒ `SKIP env_not_ready`（仅纯离线 `result` 且未配 `command` 与探针时允许跳过探针）；③ 报告通道（**`result` 与 `result_command` 必须且只能声明其一**）：`result`（项目相对 POSIX JSON 路径）、`result_command`（stdout 输出合法 `e2e-external-report` JSON）；④ 本地执行（可选）：`command`（全量真跑命令，cwd=项目根；只有本地实时 `command` 豁免 `target_revision`，省略 `command` 时强要求 `target_revision` 7–40 位 hex SHA 与 `HEAD` 前缀匹配且工作树干净）；⑤ `run_case_command`（可选，单条调测命令，经 `ATLAS_EXTERNAL_EXEC_REF` 注入当前用例 `exec_ref`，供 `e2e_console` 复用）；⑥ `target_env`（可选环境标识：声明时外部报告 `target_env` 须精确匹配，不符 ⇒ **`FAIL`**）；⑦ `adapter_paths`（可选，项目相对路径列表，供控制台指纹检测适配器变更触发 stale）；⑧ `timeout_s`（可选正整数，上限 `1800`，缺省 `120`）。报告信封 schema 见 `shared/schemas/e2e-external-report.json`。 |
| `e2e` | `app_login`（子段：`mode` / `endpoint` / `username_field` / `password_field` / `token_key` / `storage_key` / `body_format` / `probe`） | **应用靶场登录形态与取证值**（2026-09-28 补，`3509 §B101`；2026-10-16 语义改判：段是**形态声明 + 取证值**两件事，`RFC-20261015-02`）：`real` 下为 OAuth2 表单或 JSON 端点（相对 base_url 的路径）、表单字段名、响应令牌键（支持点号路径解构）、前端读取的 localStorage 键、提交体格式 `body_format`（`form` \| `json`，缺省 `form`）。生成时烘进运行器配置；**凭据仍只来自运行期环境变量**（`rings/e2e/reference.md` §7.1）。**段缺失 = 未声明**（2026-10-16 语义改判，`RFC-20261015-02` / issue #11 —— 不再是「合法降级」；第一阶段 `validate_stack_profile` WARN 指名：`app_base_url` 已声明而本段未声明；**升档 = 下一次真跑准备日**推生成器 `not_ready`（退出码 3 + 机读键 `not_ready: "app_login"`，与 `app_base_url` 同一通道；升档与现场咬合记录见 `shared/gates.md` 2.2「E2E 真跑」行）；空段（`app_login:` 后无值）= 未声明同判）。段存在但字段不齐 ⇒ 生成报错。`mode`（2026-10-12 补，`rings/e2e/reference.md` §5.8；2026-10-16 增 `none`）= `real`（**缺省** = 上述真实登录语义）\| `fabricated`（**纯前端桩项目**：不发真实登录请求，setup 直写固定假令牌进 storageState；必填字段收窄为 `storage_key`）\| **`none`（靶场无访问门：显式声明，不生成登录预置设施、不打警告——声明形态，不是降级；段内取证字段一律不得残留（含 `storage_key`）⇒ 残留 = 校验器 FAIL + 生成器报错——与 `fabricated` 的「收窄」相反是「全弃」）**； **三态之外不设第四态**（2026-10-17 D103）：靶场有门但三态都装不下（图形验证码 / cookie 会话 / 响应体无令牌）⇒ 保持未声明 + 走人工会话入口（`atlas e2e login`；`rings/e2e/reference.md` §7.1，描述路径、非机器门、明示不可复现）。**`probe`（2026-11-12，RFC-20261112-01 §4.2）= 会话可用性探针，`real` 下必填、不可选**：`path`（相对 `app_base_url`，以 `/` 开头）；`method`（`GET` \| `POST`，缺省 `GET`）；`expect_status`（缺省 `200`）；`expect_content_type`（缺省 `application/json`，必须拒绝 HTML 200 登录页）；`expect_json`（`JSON Pointer → 期望值` 映射）；`timeout_ms`（缺省 `3000`，上限 `10000`）。**字段矩阵（硬）**：`real` = 上述全部字段 + `probe`；`fabricated` = 只允许 `mode` + `storage_key`（`endpoint` / `username_field` / `password_field` / `token_key` / `body_format` / `probe` 禁写）；`none` = 只允许 `mode`（其余全弃）。**矩阵外字段一律 FAIL，含 `storage_state`**——state 路径固定为 `<e2e.scripts_dir>/.atlas-auth/state.json`，不接受 profile 覆盖。 |
| `e2e` | `review`（子段：`mode` / `model`） | 独立审查执行器（语义见 `rings/e2e/reference.md` §12）；`mode`: `gate`（**缺省** = 严格审查门）\| `auto-baseline`（v0.1.0-beta.14：无报告时自动生成基线，免阻断）\| `off`（免审） |
| `e2e` | `session_preset`（子段：`keys`） | **会话预设键白名单**（2026-10-16 补，`rings/e2e/reference.md` §5.5；issue #13）：本靶场允许用例预设的**宿主注入型会话类**键（如身份 / 租户 / 管控 / 灰度类标记）。它是**项目级声明**——用例 `会话:` 行声明的键必须 ⊆ 本表，否则文本期 FAIL + 生成器中止（双保险）；以此守住 §5.7「不得用调试 / 演示参数直达某个数据态」的禁令不破：**会话 / 身份 / 权限类注入键**是合法前提（与 `app_login` 预置会话同类），**数据实体状态**仍禁。取值**不进本段**：由用例 `会话:` 行声明，运行期环境变量优先覆盖（`ATLAS_SESSION_<规范化键>`），两者皆空 ⇒ 报错中止（不静默跑成默认态 = 假绿）。**段缺失 / `keys` 为空 = 该靶场不允许任何会话预设**（用例出现 `会话:` 行即 FAIL + 中止）；`keys` 每项须匹配 `^[A-Za-z][A-Za-z0-9_.\-]*$`；键空间外 ⇒ FAIL |
| `e2e` | `query_preset`（子段：`keys` / `hash_keys`） | **宿主注入型 URL 参数白名单**（2026-10-18 补，`rings/e2e/reference.md` §5.5；`DESIGN.md` D109）：本靶场允许用例以**载入地址的常规查询串**（`window.location.search`）注入的**前提类**键（身份 / 租户 / 管控 / 灰度 / 预览壳类）。它是**项目级声明**——用例 `参数:` 行声明的键、以及 `goto` 查询串里出现的键必须 ⊆ 本表，否则文本期 FAIL + 生成器中止（双保险）；以此守住 §5.7「不得用调试 / 演示参数直达某个数据态」：**前提类注入键**合法，**数据实体状态**仍须真实界面动作。它是 `session_preset` 的**姊妹段**（同一「前提面」族，不同载体）。**取值不进本段**：值内联在 `step` 的 `goto` 查询串里；与 `e2e.app_base_url` 的 query **求并集**、**同键 ⇒ 用例胜**。**段缺失 / 对应键表为空 = 该靶场不允许该载体的 URL 参数前提**（用例出现 `参数:` / `hash参数:` 行即 FAIL + 中止）；`keys` / `hash_keys` 每项须匹配 `^[A-Za-z][A-Za-z0-9_.\-]*$`；键空间外 ⇒ FAIL。`hash_keys`（2026-10-22，D132）= **`#` 之后 hash 查询串**的白名单（HashRouter 场景，`window.location.hash` 的查询段），与 `keys` 分载体：`hash参数:` 声明的键、以及 `goto` hash 查询里的键必须 ⊆ 本表 |
| `e2e` | `targets`（子段：`<名>: <路由>`） | **具名靶场登记表**（可选；2026-10-27 补，`rings/e2e/reference.md` §5.4/§5.5；`DESIGN.md` D157）：同一页用例子集需要目标的**结构性前提**（不同文档 / 不同发布态）时，用例以 `靶场: <名>`（分片字段）钉到此处登记的具名靶场；地址仍单源于本表（自由路径 / 临时靶场仍禁）。名字 `[a-z0-9-]+`（进生成测试名 `__<名>` 后缀）；路由形态同页面表 `路由` 列（`/` 开头，可含 hash 段）。**段缺失 = 单靶场**（现行为，逐字节不变）；用例钉了未登记的名字 ⇒ 文本期 FAIL + 生成器中止（双保险）。零步基线按靶场分组：default 组保持现名，具名组加 `__<名>` 后缀且只收该组用例探针（R9 每靶场各验各的初始态） |
| `e2e` | `seed`（子段：`hook` / `mode`） | **数据播种通道**（2026-09-28 补，`3509 §98 ⑪`）：`hook` = 项目自定实现的脚本路径（相对项目根），接口语义 = 「输入实体清单 ⇒ 保证存在」（幂等 upsert），生成时烘进 `_SEED`。`mode`（2026-10-07 补，B197-1）= **声明 / 发射解耦开关**：`enforce`（**缺省** = 现行为）= 每用例运行期播种；`declare` = `seed:` 行只参与静态对账（`rings/e2e/reference.md` §5.7 的 seed×models 门）、**不发射**运行期播种——累加链项目（运行期重播会撤销链上破坏性动作）的合法形态；取值白名单外 ⇒ 校验器 FAIL + 生成器报错。**段缺失 = 合法降级**（mode 按 enforce + hook 未声明 ⇒ 生成期 WARN + 运行期明确警告）。用例侧 `seed:` 块见 `rings/e2e/reference.md` §5.7 |
| `e2e` | `mock`（子段：`mode` / `api_prefix` / `fixtures_dir`） | **网络边界打桩通道**（2026-10-12 补，`rings/e2e/reference.md` §5.8）：`mode` = `off`（**缺省** = 现行为：分片出现 `mock:` 行 ⇒ 校验器 FAIL + 生成器中止，防全后端项目静默屏蔽真 API 回归）\| `on`（放行——纯前端 / 无后端项目的确定性 UI 验收）\| `auto`（混合穿透——未命中桩表自动穿透访问真实后端）。`on` 时 `api_prefix` 可写**字符串或字符串列表**（每项以 `/` 开头、无空白；列表 = 多个锚定/拦截前缀，生成物 `ATLAS_MOCK_PREFIXES`）；缺省兜底为 `/`；`fixtures_dir` 可选（自定义打桩数据目录）。白名单外取值 ⇒ 校验器 FAIL + 生成器报错。用例侧 `mock:` 块见 `rings/e2e/reference.md` §5.8 |

### `backend_test`（后端测试调度与 AC 对账）

纯后端与全栈后端项目的自动化测试调度与验收标准对账契约（2026-10-12 补，`3507 BT` / B209-1）。**可选能力**：段缺失 = 合法降级（项目自行执行原生测试；**后端维度子项 N/A**；既有 AC 对账仍按缺省 `test_dir` 扫描）。

> **2026-12-07 起由 ABI v2.1 接管**：`backend_test` 必须声明 `targets[]`；`command` / `test_dir` / `extractor` / `result` / `result_command` / `report_path` 现在位于每个 target 项内。flat 字段不再被读取，只写 flat 字段 ⇒ 门记未就绪（`3`）。契约正文见 `docs/guide/backend-abi-v2.md`。

| 字段 | 必填 | 说明 |
|---|---|---|
| `command` | 否 | 测试执行命令（收口核验命令保管；具体命令由项目声明） |
| `test_dir` | 否 | 测试代码根目录（相对路径，用于提取器扫描 AC 挂载点，缺省 `backend/tests`） |
| `extractor` | 否 | 提取器注册表名（内置/外部由 `adapters/ac/` 注册）；缺省 = 注册表默认值；不支持的名字 ⇒ AC 门未验证（`WARN`/`enforce` 下 `FAIL`），不得伪装 PASS |
| `framework` | 否 | `extractor` 的兼容别名；两者同时声明且不一致 ⇒ FAIL |
| `extractor_command` | 否 | 外部 extractor 的 argv 字符串（`shlex.split`、禁止 shell）；与 `extractor`/`framework` 互斥；stdout 必须输出归一化 JSON（schema 见 `docs/guide/backend-test.md`）；非 0 / 超时 / 非法 JSON ⇒ `[EXTRACTOR]` FAIL |
| `mode` | 否 | AC 对账门禁模式，枚举：`advisory`（**缺省** = 报告覆盖缺口与对账清单，不阻断）\| `enforce`（**AC 挂载**缺口硬阻断；**维度缺口恒 WARN**，不随 mode 升 FAIL） |
| `ac_marker` | 否 | 由 extractor 解释的标记形态（可选）；具体语法见 `docs/guide/backend-test.md` |

**维度声明（D153）**：产品事实 §五 第五列 `后端适用覆盖维度` ⇔ 归一化测试记录的 `dims`；具体标记语法由 extractor 定义（示例见 `docs/guide/backend-test.md`）。`dims` 只作用于单 AC marker，精确 C01-C14。后端门只对「有 `backend/fullstack` app + `backend_test` + 可解析 extractor + `test_dir`」的项目启用；缺维度 / 仅弱证据 / 零测试 / 未知 / 孤儿 ⇒ WARN；未注册 extractor ⇒ 未验证（advisory `WARN` / enforce `FAIL`）；外部命令失败 ⇒ `[EXTRACTOR]` FAIL。第 4 列仍归 E2E 门（D130），两列各查各的。`mode` **不覆盖维度**。多 backend app 不整门 N/A：`test_dir` 指向覆盖所有后端测试的统一根（建议 `.`），门按全局 AC 对账，app 级归属由 structure 事实/agent 表达。

**`review` 字段的两条口径（写死）**：

1. **只定 `null` 的语义** —— `null` = 用会话环境的默认子代理机制；**非空取值的解析规则由执行器定义**（目前只有一个执行器，为不存在的第二个造机制 = 空头契约）。
2. 契约**不写任何具体工具名 / 模型名**（`global-rules.md` §1）；两条硬要求（审查者 **fresh context** / **档位不得低于生成者**）在 `shared/independent-review.md` §5。

### `impl_review`（实现代码独立审查执行器，可选）

实例⑤（`shared/independent-review.md` §10）的审查执行器声明。**段缺失 = 会话执行器**（`atlas review` 产派工包、由当前会话派 fresh-context 子代理审查，issue #68）；不再把未配置当 `SKIP` 空洞。

| 字段 | 必填 | 说明 |
|---|---|---|
| `executor` | 否 | `cli`（外部 CLI 审查进程）\| `session`（当前会话派 fresh-context 子代理）。缺省：`cli` + `llm` 齐备走 CLI，否则回落 `session`。 |
| `cli` | 否 | 外部 CLI 审查器名（如 `ocr`）；`executor: cli` 时必填。`atlas review` 可用 `--cli` 覆盖。 |
| `llm` | 否 | 审查模型标识；`null` / 缺失 ⇒ 未显式声明 `executor: cli` 时回落 `session`；显式 `cli` 时以执行器默认模型运行（WARN）。CLI 执行器与审查模型解耦，契约不写死具体模型。 |

- `atlas review` 执行器判定：`--cli` 显式覆盖 ⇒ `cli`；否则按 `executor` 声明；未声明时 `cli` + `llm` 齐备 ⇒ `cli`，其余 ⇒ `session`。显式 `executor: cli` 但 `llm` 缺失 ⇒ 以 CLI 默认模型运行（WARN，不再 `SKIP`）。
- `impl_review.cli` 固定为**单一可执行入口路径**（不扩展为命令串；Windows 下 `.cmd` / `.bat` 包装器由运行期统一经 `COMSPEC /c` 调用）；`atlas review` 的 `--check-cmd` 与 `--fix-cmd` 属「平台 shell 字符串」契约（分别按宿主 POSIX sh / Windows cmd 语义执行，不承诺跨平台 shell 语法等价）。
- `session` 模式：`atlas review` 只产 `review-request.md` 派工包（`cli.json` 骨架含 `manifest.coverage.selected[]`），以「待审」退出（exit 2，**不是通过**）；子代理产物落 `<报告目录>/cli.json` 后复跑即走完转换/校验。
- 字段值暂不参与 `validate_stack_profile` 的枚举门（目前无稳定词表）；`executor` 的 `cli|session` 由 `atlas review` 运行时校验。

## 3. 适配器契约

适配器是独立可执行脚本，只做「代码 → 结构化事实」，**输出结构化数据、不写文档**。

### 3.1 调用

```
<adapter> --root <代码根> [--app <name>] --out <json 路径>
```

- `--root` 传**项目根**（`source_file` 用项目根相对路径）；`--app` 传 `apps[].name` 时只扫该 app。
- **域级类别**（`api` / `models` / `tests`）的 `items` 需归属到 app（契约字段无 app 列）⇒ 由调用方**按 app 各调一次**再合并；**全局类别**（`routes` / `topology`）可整项目调一次。`topology` 固定输出 `.adapter-out/topology.json`，由 `refresh_structure --chain` 渲染到 `.atlas/spec/structure/global/runtime-topology.md`。
- **产物落点约定**：`--out` 写 `<项目根>/.adapter-out/<category>[/<app>].json`（全局类别写 `routes.json`，按 app 类别写 `models/<app>.json`）。该目录是 **atlas 全部中间产物的单一位点**（适配器产物 / 漂移标记 `_drift.json` **同址**；2026-10-15 统一，issue #8）。它是**中间产物、非真相源**，不进注入、可覆盖重生成；**该目录必须被 git 忽略**——接线脚本在项目已有 `.gitignore` 时自动追加一行 `.adapter-out/`（2026-10-15 起，issue #8 之后对所有项目成立，不只图谱用户）；无 `.gitignore` 的项目由接线报告显式提示手动添加。

### 3.2 输出 JSON

```json
{
  "category": "routes",
  "items": [ { "...": "见下表的类别字段" } ],
  "source_files": ["相对路径", "..."],
  "adapter_version": "0.1.0",
  "route_coverage": { "...": "仅 routes：识别与挂载合成的覆盖计数，见下" }
}
```

**每类 `items[]` 字段**（`?` = 可空）。适配器只出**机械可抽**字段；用途 / 交互 / 语义等由 agent 补（见 `rings/structure/reference.md` §4）：

| category | `items[]` 字段 | 备注 |
|---|---|---|
| `routes` | `path` · `name?` · `component?` · `auth?` · `params?` · `source_file` · `status?` | `status` 仅 landing（`current/`）需要 |
| `api` | `method` · `path` · `summary?` · `source_module` · `source_file` | 有机器可读描述时**不产 `items`**，改产 `{category:"api", spec_entry:"…", source_files:[…]}`（见 §3.5） |
| `models` | 每字段一行：`table` · `field` · `type` · `constraints?` · `default?` · `relation?` · `enum?` · `source_file`；另加顶层 `enums[]`：`{table, field, values:[{value, meaning}]}` | 对应 `data-models.md` 表；`source_file` 供「表→域」归属（C7） |
| `tests` | `type`(unit/integration/e2e/other) · `location` · `run_command?` · `status?` | `status` 属运行事实，适配器留空由 agent 补 |
| `topology` | 复用全局 adapter 契约：`items[]` 为 node/edge；node 含 `id/kind/name/namespace/app/image/ports/source_file/line/sha256`，edge 含 `id/kind/from/to/relation/port?/source_file/line/sha256`；顶层 `coverage{parsed,unverified_fields,parse_errors}` 与 `inputs{project,environment,cluster,release,scan_globs}` | 动态模板只记字段名并标 UNVERIFIED；不输出 secret 值；节点 ID = `project:environment:cluster:release:namespace:name` |

- **`route_coverage`（仅 `routes`；2026-10-16 补，issue #15，D83/D84）**：识别与挂载合成的**覆盖计数**，形如 `{declared, site_level, mounted, skipped_items, skipped:[{file, reason, items}]}`。语义 = 「声明路由表的文件数 → 站点级 / 已挂载 / 未解析（逐文件原因）」。
  - **为何要它**：候选闸与挂载前缀都会丢弃条目（命名不匹配、前缀求不出），而丢弃**必须可见**——不完整的事实表冒充「structure ⇔ 代码」配门比诚实缺口更糟（`global-rules.md` §15 同族）。同理须在 stderr 逐文件列出未解析原因。
  - **未解析的条目一律不产出**（宁缺不产假路径）：回退成模块相对路径会与其它模块的同名路径撞行键，被 `dedup_by_row_key` 折叠成**假事实**，比缺口更糟。
  - **嵌套 `children` 的展开口径**（2026-12-14 补，issue #85）：内联 `children` 递归展开——相对子路径接父前缀；绝对子路径重置**本地**父路径（跨文件挂载前缀仍叠加）；无路径 layout 继承祖先前缀；`index: true` 与 `path: ''` 落父路径。条目只读**本对象**顶层字段（name / titleKey / component / element），行号取对象自身起始行。同文件本地数组按子树内联；跨文件 `children: <标识符>` **不做内联**——能定位到声明表时**整表跳过**（不猜、不泄漏裸子路径），定位不到按动态缺口记录。
  - **`skipped`** 逐文件记录无挂载前缀可用、含动态路径或无法展开的子树、声明表零产出等缺口。`items` 只累计可确定的未产出条数，未知记 `0`，以 `reason` 为准。`site_level` / `mounted` 只计实际产出文件；部分产出的文件也可出现在 `skipped`。

- **`api_coverage`（仅 `api`；2026-12-14 补，`RFC-20261214-02` R7；2026-12-15 issue #95 分档）**：与 `models_coverage` 同形分两档（`{skipped_items, skipped:[{file, reason, items}], excluded_items, excluded:[{file, reason, items, funcs}]}`），只出现在 items 形态（指针形态不带）。`skipped` 记录「有调用点但路由组前缀/接收者/参数定不出来」、源文件读不出或 B3/B4 保守回落而**未产出**的端点/文件（阻断接线）；`excluded` 记录被按契约排除的端点及其归属的零调用点组参数方法/函数（未挂载路由，不阻断接线——宁缺不产假路径，也不让死代码阻塞接线）。
  - **Go 路由组前缀合成口径**（同 R7）：`g := r.Group("字面量")` ⇒ `g` 的前缀 = base 前缀接字面量，嵌套组逐层累加；按**函数作用域**隔离（同名组变量在两个函数里不得互相覆盖）；接收者含 `.`（`s.g`）一律不合成；同一作用域内同一名字对应多个不同前缀、或 `Group(` 首参不是纯字面量（跨行 / 复合字面量 / 变量）⇒ 不可知，**不产出**并进 `skipped`，不得回退成原样产出。
  - **跨函数传参追一层与零调用点归档**（2026-12-15 补，残留 ③ / issue #95；跨包证据面按构建单元，issue #96）：`api := r.Group("/api/v1"); RegisterRoutes(api)` 之后，`RegisterRoutes` 的组类型参数继承调用点前缀；**全部调用点前缀一致才继承**，不一致或有任一调用点定不出来（含点分/表达式接收者、结构体嵌入未命中定义、函数/方法值引用、同包存在超限或不可读文件、跨包导入且存在外包调用/引用）⇒ 不可知进 `skipped`；跨包证据面 = 本包的**构建单元**（有 `go.mod`：本 module 根 + 经本地 `replace` / `go.work` 可到达它的其他 module 根；无 `go.mod`：最近的 git 仓根，再无边界则整个 `--root`），独立仓 / 独立 module 之间互不构成证据；跨包导入路径按构建单元内 `go.mod` 的 `module` / `replace` 解析到本地目录，精确解析不命中时回退路径尾段匹配（保守优先），且本包被任一外部目录导入后（或构建单元内存在导入块未解析完的 `.go` 文件，无法排除其导入本包）构建单元内其他目录存在任一超限、不可读或导入块未解析完的 `.go` 文件时保守回落 `skipped`（接口分派下无法排除其中藏着导出方法调用）；构建单元内存在不可读 `.go` 文件时同样保守回落；读不出的源文件自身记入 `skipped` 工具缺口；**全部边界均排除后仍为零调用点**的组类型参数（含其派生子组、纯别名与共享类型参数）⇒ 不产出并记 `api_coverage.excluded`，不进 `skipped`。**函数定义与接口声明不是调用点**（否则形参名或接口签名会把已知前缀或零调用点结论覆盖）。
  - 与既有的「RPC 形态不合成 URL」不冲突：那条禁的是无中生有地编 URL，这里合成的是同一文件里明写的字面量前缀，与 Python / Spring / Nest 已有的前缀合成同一性质。
- **TS 侧的持久化证据**（2026-12-15 补，残留 ④）：interface 名带**最明确的**载荷后缀（`*Request` / `*Response` / `*Payload` / `*Dto` / `*DTO` / `*Command`）⇒ 排除并进 `models_coverage.excluded`（**不是** `skipped`：排除是契约结论，不是覆盖缺口，issue #92②）；带明确模型后缀（`*Entity` / `*Model` / `*Record` / `*Row` / `*Document` / `*Schema`）⇒ 收；其余普通 interface 照收（不误伤存量）。
  - **刻意不收进载荷清单的后缀**（会误伤真实模型，误伤比漏收更糟）：`Query`（`PageQuery` 是真查询模型）、`View` / `State` / `Config`、`Params`（`SysParams` 是真配置表）、`Body` / `Input` / `Output` / `Resp` / `Cmd` / `Args` / `Props` / `Event` / `Message` / `Result` / `Filter` / `Form` / `Settings`。这些名字既可能是载荷也可能是真表，等真实样本再定。
  - **代码单源**：`adapters/models.py::_TS_DTO_NAME_RE` 与 `_TS_MODEL_NAME_RE`。改任一侧必须同批改本节（本节曾多写 4 个后缀、与代码不一致）。
- **`models_coverage`（仅 `models`；2026-12-14 补，`RFC-20261214-02` R8；2026-12-15 issue #92② 分档）**：同形，但**两档分开记**——`skipped` = 工具没覆盖到（读不出 / 解析失败），`excluded` = 按契约判定「它不是表」。**纳入证据 = 至少一个字段带 `gorm:` / `db:` / `bson:` / `xorm:` tag，或结构体有 `TableName()` 方法**；只带 `json` / `protobuf` / `validate` 的请求 DTO 与生成件不是表。**被排除的进 `excluded[]`（`excluded_items` 计数），不进 `skipped[]`**：排除是契约结论，不是覆盖缺口，接线前置只对 `skipped` 判非空。`*.pb.go` 整体排除且**两档都不记**（生成件里没有数据模型）。
- **`routes` 的测试夹具**（2026-12-15 补，issue #92①）：`__tests__/` 目录与 `*.test.*` / `*.spec.*` 是测试夹具，不参与路由识别——里面内联的样例路由表既不得进 `items`，也不得进 `route_coverage.skipped`。判据单源：`adapters/routes.py::TEST_PATH_RE`（`__tests__/` `tests?/` `__mocks__/` `__snapshots__/` 目录 + `*.test.*` / `*.spec.*` / `*.cy.*` / `*.stories.*`）。

- **`tests` 的 `run_command` 由测试文件的后缀族与配置族推定，配置只在同族内细化命令**（2026-10-15 补，issue #4）：具体框架/命令识别在 `adapters/tests.py`（框架知识合法落点）；`shared/` 只约定「按后缀族推定、配置族冲突不产矛盾条目」的规则。**配置探测扫整项目**，不随 `--app` 收窄——配置是项目级的、落在项目根；只有测试文件盘点按 app 收窄（否则逐 app 调用拿不到根级配置，命令被静默降级成 `null`）。
- **后缀族与配置族冲突时不产矛盾条目**（2026-10-15 补）：item 仍出（测试文件存在是事实），`run_command` 置 `null`（**不作主张**），并在 stderr 报 `WARN[tests]` 点名该文件与冲突的配置，**退出码恒 0**——非零会被 `refresh_structure --chain` 当成适配器失败而中止整条链。反例即 issue #4：根有测试框架配置，全仓唯一测试文件属于另一文件族，旧实现给出错误命令这条**错误事实**，且「非空且形态合法」骗过接线前置（`§B118` 只识别「产出为空」）。

- `items` 与渲染出的 markdown 表**逐行对应**；适配器不产表格外的语义列。
- **行键变更 ⇒ 语义列不继承**（2026-12-15 补）：渲染按行键取旧值填语义列（`用途` / `请求要点` / `响应要点`）。当适配器口径变化导致行键改变（如 Go 路由组前缀开始合成完整路径）时，旧键匹配不上，语义列会被清空——这是「删旧行 + 加新行」的正常形态，不是缺陷。升级后需按 diff 重新填写语义列。
- **`items` 的粒度 = 渲染行键**（2026-10-15 补）：适配器按**代码里的事实**出行、**不做行键去重**
  （同一端点被两个域各调一次是两条合法事实，各进各的域文件）；同一事实文件内的**重复行键**
  由 `refresh_structure.py` 折叠（D69，行键级合并以「行键唯一」为前提）。
- **`api` 的 `method` 取值**（2026-10-15 补）：HTTP 形态记动词（`GET`/`POST`/…）；
  声明了 HTTP 路由但源码未写动词的（契约未声明映射动词）记 **`ANY`**，不猜成具体动词；
  **RPC / action 形态**（调用点看不出传输动词、也没有 URL）记 **`RPC`**，`path` 记**方法名本身**
  ——**不合成 URL、不猜动词**（合成即编事实；`@action` 这类合成路径的形态是**框架事实**，不是通则）。
- **`routes` 的 `auth`**（2026-10-15 记实）：只记**可静态取证的认证门**；授权门（如
  `needRight: isSuperAdmin`）**不是** `auth`，交 agent 在「关键交互」语义列补。注意渲染表当前
  **没有 `auth` 列**——该字段只对读 `.adapter-out/routes.json` 的 agent 可见。
- 目录地图（B）**无适配器键**，恒由 agent 撰写。
- **域级类别**（`api` / `models` / `tests`）的 `items` 按**代码键**（模块 / 表 / 页面）给出；**按域分组由 structure 环依 `_meta.json.domains` 的域→`globs` 映射完成**（`api` 类别在 `globs` 未命中时可按 `method + path` 回退匹配域的 `api_paths`）——适配器不认产品域。

### 3.3 名字 → 脚本解析

- `stack-profile.adapters` 的值是**适配器名**，解析顺序：
  1. `<项目根>/.atlas/adapters/<名字>`（包内首批）；
  2. `<项目根>/.atlas/adapters/<名字>.py`（Python 入口）；
  3. 目标项目根下同名可执行文件（项目自带）。
- 解析失败 → 视为未提供，该类别降级为 agent 撰写，并在结构基线 README 记为「适配器缺失」风险。

### 3.4 约束

- **只读**代码；**幂等**（同输入同输出）。
- 失败时非零退出，且不产出半成品。
- 不写文档；渲染进标记区块由 agent 完成（见 `global-rules.md` §4）。

### 3.5 D 类（接口）的条件形态

**判定顺序（2026-10-15 补，用户实测驱动）——先问人，再问代码**：

1. **先问用户**：后端有没有**机器可读接口描述**（OpenAPI / Swagger / GraphQL SDL / proto…），地址在哪？
   这一问不可省——描述**常常不在本仓库**：网关、独立文档站、运行时端点都算。实测有接入项目的
   `categories.D` 记着「后端经网关暴露 RPC action；网关文档地址不随仓库分发」：**仓内探测不到，
   但描述确实存在**。**判定权在用户，不在适配器探测结果。**
   - **有**（地址可在仓外）⇒ **指针形态**：`*/apis.md` 只记**真相源入口 + 访问方式**，**不逐条复制
     端点**；`_meta.json.categories.D` 记形态 + 地址取证；**该类别不接源码枚举适配器**
     （`adapters.api` 置 `null`，整类交给 agent 记指针）——清单与指针同时存在即混写（§7 判 FAIL）。
   - **无**（用户确认）⇒ 落源码枚举，见下。
   - **未答** ⇒ **不得默认按「无」处理**：按「有描述但地址未取证」记进 `categories.D`，并在结构环
     §9 报告里点名（同域清单确认门的口径）。
2. **仓库内探测不到描述文件 ≠ 无描述**：那只是「仓内没有」。旧口径让「适配器探测结果」直接决定形态，
   会把「有网关描述的前端项目」误判成「无描述」⇒ 去枚举调用点，产出一张本不该存在的清单。

**有描述时用什么适配器**：声明一个读取该描述的适配器——**包内暂无出厂实现**（需仓内文件形态时，
项目可自带，见 §3.3 第 3 条）；**仓外的地址形态无需适配器**，指针由 agent 记。

- **转指针形态必须出声**（2026-10-15 补）：探测到描述而**丢弃**源码抽到的端点时，适配器须在
  stderr 报出丢弃条数——静默切换形态会让用户只看到「接口清单是空的」而无从查因
  （同族：`gates.md` 的「看起来在跑」）。
- **「运行时自动生成 schema」只认代码里的真实构造调用**（2026-10-29 补，issue #46）：
  注释、文档字符串、正则源码、测试夹具（含测试文件整类）里的同名字面量都**不是证据**——
  字面量命中就把整个类别降成悬空指针，比缺口更糟。无法解析的源码文件跳过并 WARN，不回退文本匹配。
- **纯前端项目也是合法形态**：**仅当用户确认「无描述」**时，前端调用点（如点分方法名的 RPC 调用）
  才是 D 类唯一的机械可抽源；D42 的「不收前端 client 调用」以「存在后端 / 描述侧真相源」为前提
  （见 `DESIGN.md` D42 的窄化声明）。

### 3.6 语义透镜接触面（`adapters/_graph.py`）

> **【2026-11-19 引擎退役（RFC-20261119-01 / D202），2026-12-08 cgc 兼容 shim 删除】**：
> `adapters/_graph.py` 收敛为纯 FRAS 辅助层——两级 cognition.fras（全局 +
> `current/<域>/`，另兼容仓根 `aoci.code.txt`）紧凑行解析 + 反向 1-hop 单跳反查。
> 消费者 = `scripts/impact_report.py` 的 `aoci_candidates` 候选面与
> `_support/recall.py` 召回。无透镜 ⇒ exit 3 `not_ready`（预测集退化需求卡声明集）。

- **语法单源**：FRAS 紧凑行（`路径[TAG]: F:… | R:code:x.py,… | A:… | S:…`）的解析只在
  `_graph.read_cognition_fras_line`；透镜行由 AOCI 管线 / 人工增量维护，atlas 只读不产。
- **反查口径**：path 级、单跳、R 边交集命中、排序去重——多跳传递面归 agent 语义判断，
  机器只给证据不替人拍板。impact 报告是 **advisory 基准**（apply §4 结构证据之一），
  **无边 ≠ 无人用**（框架入口 / 反射 / 渲染引用不在 R 边内），收口对账以实际 diff 为准。
- **产物**：`impact_report.py --root . --task <需求ID>` 落
  `.atlas/tasks/<ID>/impact.json + impact.md`（`--out` 可指定任意目录）；输入为空 ⇒
  exit 1；成功 ⇒ 字节可复现的双文件。
