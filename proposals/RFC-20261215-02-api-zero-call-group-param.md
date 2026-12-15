# 提案标题：区分 Go 零调用点组参数注册方法与前缀不可知缺口（`api_coverage.excluded`）

> 提案编号：RFC-20261215-02（r3，已按双评 + 终态复审修订）  
> 关联 Issue：https://github.com/sunwenzhe-git/atlas/issues/95  
> 关联状态：已定案 (Accepted · 维护者已拍板并完成实现、双评与全量验证)  
> 档位：**全档**（命中 `KICKOFF-requirement-protocol.md` §5：触及 `shared/stack-profile.md`、`rings/structure/reference.md` 契约判据与接线前置）  
> 影响范围：核心契约 (`shared/stack-profile.md`) | 环契约 (`rings/structure/reference.md`) | 适配器 (`adapters/api.py`) | 测试 (`tests/test_adapter_api.py`, `tests/test_refresh_facts.py`) | 门册/地图 (`shared/gates.md`, `docs/map/adapters.md`)  
> 评审留痕：`proposals/REVIEW-20261215-03-api-zero-call-group-param.md`（并行双评 + 独立复述 + 病案注入）

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`adapters/api.py`（`_go_group_prefixes` / `extract_go_routes`）、`shared/stack-profile.md` §3.2 `api_coverage` 语义、`rings/structure/reference.md` §6.2 接线前置、`scripts/refresh_structure.py` `artifact_blocked`。
* **触发时机**：Go 服务同包或单仓内存在**零调用点**的路由组参数注册方法/函数（典型两类：① 与主路由直注册重复的遗留 `RegisterRoutes` 方法；② 整个 handler 文件未装配或仅在 `_test.go` 中被调用），执行 `api.py` 与 `refresh_structure.py` 时触发。
* **具体行为**：
  1. `adapters/api.py:875-877` 在 `_go_group_prefixes` 第二轮收尾时，将所有未进入 `known` 的组类型参数统一放入 `unknown`；
  2. `extract_go_routes` (`adapters/api.py:997-1001`) 将 `unknown` 组参数（及其派生的子组）上注册的端点全部记入 `api_coverage.skipped`；
  3. `rings/structure/reference.md:263` 与 `scripts/refresh_structure.py:534-538` 规定 `api_coverage.skipped` 非空 ⇒ **不得接线**且 `--apply` 整类拦写，导致一两条死代码使整类 API 事实永久无法接线。
* **与既有先例的断裂**：`models_coverage` 已在 `v0.5.0-beta.11`（issue #92②）完成两档分离——`skipped`（工具没覆盖到，阻断接线）与 `excluded`（按契约判定不是表，审计留痕但不阻断接线）；`api_coverage` 尚无对应分档。

### 1.2 客观证据与源码锚点

1. **源码当前行为**（`adapters/api.py:875-881`）：
   ```python
   # 组类型参数：没解析出来就必须算不可知（否则会被当成无前缀、产出半截路径）
   for pname in gnames:
       if pname not in known:
           unknown.add(pname)
   unknown |= gshared
   ```
   上述循环未区分「有调用点但前缀/接收者/参数定不出来」与「可证明没有任何调用点」。
2. **契约与接线阻断链**：
   - `shared/stack-profile.md:154-156`：定义 `api_coverage` 为 `{skipped_items, skipped:[{file, reason, items}]}`，且明文「组类型参数没有任何调用点 ⇒ 不可知」。
   - `rings/structure/reference.md:263`：`api_coverage.skipped` 或 `models_coverage.skipped` 非空 ⇒ 同样不得接线。
   - `scripts/refresh_structure.py:534-538, 1063-1069`：`artifact_blocked` 只读 `cov.get("skipped")`，不读 `excluded`。
3. **Issue #95 实测现场（v0.5.0-beta.11）**：
   某 Go 服务产出 127 条完整路径（零重复、零半截路径），但 `api_coverage.skipped = 2`，两条均来自零调用点的 `RegisterRoutes`（一条是主路由已直注册过的重复死方法 `/health`，一条是未装配 handler），导致整类 `api` 被判不可接线。
4. **现存测试钉锚点**：
   - `tests/test_adapter_api.py:643-664` (`test_go_group_param_without_any_call_site_is_skipped_not_half_path`)：同时校验「零调用点不产出半截路径」与 B-6 消融点「派生组 `addon := g.Group("/addon")` 不得泄出 `/addon/query`」，当前因缺少 `excluded` 档而断言 `skipped_items == 2`。
   - `tests/test_adapter_api.py:713-731` (`test_go_string_literal_is_not_a_call_site`)：校验字符串内 `"f(api)"` 不被认作调用点，当前断言 `skipped_items == 1`。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

* **方案总结（方案 A — 推荐）**：
  1. **`api_coverage` 对齐 `models_coverage` 拆成两档**：输出 JSON（仅 `items` 形态）采用：
     ```json
     {
       "skipped_items": 0,
       "skipped": [{ "file": "...", "reason": "...", "items": 0 }],
       "excluded_items": 0,
       "excluded": [{ "file": "...", "reason": "...", "items": 0, "funcs": ["..."] }]
     }
     ```
     `excluded` 记录「可证明零调用点的组类型参数方法/函数（未挂载路由）」，**不产出 `items`、不计入 `skipped`、不阻断接线与 `refresh_structure --apply`**，并在 stderr 以 `[api] 按契约排除（未挂载路由，不计缺口）...` 输出可审计摘要。
  2. **严格守住 `excluded` 准入四重边界与两条实施不变式（保守侧，宁可落回 `skipped` 绝不假绿）**：
     只有同时满足以下全部条件，某定义 `(recv, fn)` 的组参数 `pname`（以及在 `_derive_scope` 中由它派生的子组变量）才进 `excluded_vars`，否则全部维持 `skipped`：
     - **B1 同包全文本无任何调用点（含直接 / 间接 / 嵌入接收者）**：在**整份 `call_text`（`0..len(call_text)`，覆盖首文件第一个 `func` 之前的包级初始化语句，仅按 `_in_header` 排除函数定义头）**内：
       - 显式维护 `seen_calls`（记录匹配到的所有调用点，即使遇到 `_balanced_paren` 失败 `close_idx < 0` 或 `seg_idx >= len(args)` 也不得静默跳过而不计入 `seen_calls` / `unresolved`）；
       - 方法调用若 `recv is not None` 且 `d is None`（**无论 `typ is None` 还是解析出类型 `typ` 但未命中 `group_defs`**——如结构体嵌入 `type Server struct { *UserHandler }` 或类型别名），均对同包所有同名方法 `(d_recv, fn)` 标入 `unresolved` ⇒ `skipped`；
       - 显式补扫点分 / 链式 / 表达式接收者调用（如 `s.h.RegisterRoutes(api)`、`NewH().RegisterRoutes(api)`、`arr[0].RegisterRoutes(api)`），命中则对同包所有 `(d_recv, fn)`（或同名函数）标入 `unresolved` ⇒ `skipped`。
     - **B2 同包全文本无函数值 / 方法值引用**：在**整份 `call_text`**（剔除字符串、注释与 `_in_header` 函数定义头；包证据面文件分隔行在扫描副本中抹空，防止文件名与函数名同名时被误当引用）内，不存在不带 `(` 的引用（如 `mount(h.RegisterRoutes)`、`var routes = []func(...){RegisterRoutes}`），命中则对应定义（或同名方法）归入 `unresolved` ⇒ `skipped`。
     - **B3 同包无遮蔽文件（超限或不可读）**：`_go_package_sources` 未因 `_GO_PACKAGE_FILE_MAX_BYTES`（1 MiB）跳过兄弟 `.go` 文件，**且未因 `read_source` 返回 `None`（非 UTF-8 / I/O 失败）跳过兄弟 `.go` 文件**；若同包存在任一「超限或不可读」的非测试 `.go` 文件，则同包零匹配定义保守留 `skipped`。读不出的源文件自身作为工具缺口记入 `api_coverage.skipped`（不静默丢路由）。
     - **B4 无跨包导出调用或外包遮蔽**：从**`root`** 出发（跳过 `IGNORE_DIRS`，**不受 `--app` `scan_scope` 收窄**）扫描同仓其他目录下的非测试 `.go` 文件，按外部目录级聚合判断，若存在任一条件成立则对当前包内导出定义（或全部同名导出 `fn`）保守留 `skipped`：
       1. 仓内存在其他目录**导入本包**（导入路径按仓内 `go.mod` 的 `module` 与 `replace` 解析到本地目录——支持多 module 与本地 `replace` 布局；精确解析不命中时回退导入路径尾段匹配（保守优先）；含经超限 `> 1 MiB` 文件头部的 `import` 块导入本包，或存在不可读的非测试 `.go` 文件导致无法排除导入），**且**仓内其他目录下出现过 `fn(` 或 `fn` 引用（包含三包 DI / 接口分派与跨包结构体嵌入场景：`app/` 导入 `handler/` 返回接口、`router/` 调 `reg.RegisterRoutes(api)`，以及 `facade/` 嵌入 `base/`、`router/` 调 `facade.RegisterRoutes(api)`）；
       2. **本包已被任意外部目录导入**（或仓内存在导入块未解析完的 `.go` 文件，无法排除其导入本包）后，仓内其他目录存在任一 `> 1 MiB`、不可读或导入块未解析完的 `.go` 文件（接口分派下大文件即使头部未导入本包也可能藏着对导出方法的调用，无法排除）⇒ 对当前包导出定义保守留 `skipped`；仓内存在不可读 `.go` 文件时同样保守回落。
  3. **作用域隔离与状态优先级不变式**：
     - **按作用域存储 `excluded_vars`**：`scopes` 每个元素独立携带本作用域的 `(start, end, known, unknown, excluded)`，不作包级并集（防止把一个函数的死参数 `g` 传染给同包另一函数的同名活参数 `g`）；
     - **纯别名传染**：死函数内 `alias := g` 的纯别名沿用被别名变量的归属（排除 / 不可知 / 已知前缀），不泄漏完整路径；
     - **零调用点共享参数**：零调用点函数的共享类型组参数（`parent, api *gin.RouterGroup`）一并进 `excluded`（位置不可靠只在有调用点时才需要保守不可知）；
     - **`_go_group_prefixes(pkg_text)` 单参兼容**：`_go_package_evidence(root, f)` 仍只传单一位置参数调用 `_go_group_prefixes(pkg_text)`（兼容 `tests/test_adapter_api.py:1016` 的 `lambda text:` 桩）；B3 与 B4 降级过滤在 `_go_package_evidence(root, f)` / `extract_go_routes` 外层完成；
     - **优先级 `unknown` > `excluded_vars`**：在 `_derive_scope` 与作用域结算中，若组变量同时沾染过非 `excluded` 来源（前缀冲突 / 未知变量 / 动态表达式 / `unknown`），必须保留在 `unknown`（`skipped`）并从 `excluded_vars` 剔除；
     - **双传染守卫**：`addon := g.Group("/addon")` 随 `base` 传染——`base in unknown` ⇒ `addon in unknown`（进 `skipped`）；`base in excluded_vars`（且未入 `unknown`）⇒ `addon in excluded_vars`（进 `excluded`，绝不产出 `/addon/...` 半截路径）。

* **为何这是正解**：
  - 与 `models_coverage`（beta.11）保持契约、数据结构与接线语义完全一致，避免 `api` / `models` 两套覆盖词表分裂。
  - 在 `refresh_structure --chain` 吞掉成功态 stderr 的现实约束下，将排除清单写入 `api_coverage.excluded` 使「哪些未挂载端点被跳过」持久可审。
  - 结合双评补强的 B1–B4 防线与 `seen_calls` / `unknown > excluded` 不变式，封堵结构体嵌入、包级初始化引用、点分接收者、跨包 DI / 嵌入、超限与不可读文件五类假绿通路。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：
  静态文本分析无法建立完整的 Go 类型与调用图（接口隐式实现、匿名函数字段赋值、跨多跳包装）。在多包 Go 项目中，若一个死 `DeadHandler.RegisterRoutes` 与一个活 `UserHandler.RegisterRoutes` 恰好**同名且同在 `package handler`**，而 `router/` 导入了 `handler` 并调用 `userHandler.RegisterRoutes(api)`，按 B4 保守规则，同包的 `DeadHandler.RegisterRoutes` 仍会被保守留在 `skipped`，导致该死方法依然卡住接线。
  - **对备选方案的否决**：
    - **否定备选 B（仅 stderr 告警、不加 `api_coverage.excluded`）**：`refresh_structure --chain` 在 exit 0 时捕获并丢弃适配器 stderr，导致排除结果无持久化落点，无法事后核对误排；且破坏与 `models_coverage` 的对称性。
    - **否定备选 C（不做 B1–B4 守卫，凡同包 `pkg_text` 未匹配即进 `excluded`）**：只要存在 `s.userHandler.RegisterRoutes(api)`（点分接收者）、`type Server struct { *UserHandler }`（结构体嵌入）或 `handler/` → `router/` 分包结构，所有在线端点都会被误归 `excluded` 且 `skipped` 为空，直接放行残缺事实表。
  - **对剩余边界的回应**：跨包同名冲突与跨包接口分派留 `skipped` 是刻意的保守防线；跨包前缀解析本身仍沿用 `RFC-20261215-01` §5 范围外边界，不在本提案内突破。

* **证伪条件**：
  ```yaml
  discriminating_checks:
    - name: dotted_receiver_must_stay_skipped
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k dotted_receiver_call_stays_skipped"
      expected_if_false: "s.userHandler.RegisterRoutes(api) 或 NewH().RegisterRoutes(api) 被误归 excluded 且 skipped_items == 0"
    - name: embedded_receiver_must_stay_skipped
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k embedded_receiver_call_stays_skipped"
      expected_if_false: "type Server struct { *UserHandler } 下 s.RegisterRoutes(api) 被误归 excluded"
    - name: pkg_init_func_value_must_stay_skipped
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k func_value_or_pkg_init_stays_skipped"
      expected_if_false: "包级 var 初始化或 mount(h.RegisterRoutes) 函数值引用被误归 excluded"
    - name: occluded_huge_or_unreadable_sibling_must_stay_skipped
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k occluded_sibling_stays_skipped"
      expected_if_false: "同包存在 >1 MiB 或不可读兄弟 .go 文件时，零匹配方法被误归 excluded"
    - name: cross_package_call_and_di_must_stay_skipped
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k cross_package"
      expected_if_false: "router/ 或三包 DI 接口调用 handler/ 的 RegisterRoutes 被误归 excluded"
    - name: replace_module_cross_package_must_stay_skipped
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k replace_module"
      expected_if_false: "多 module + replace 布局下（module path 尾段与目录名/包名不一致）跨包调用被误归 excluded"
    - name: unreadable_go_file_must_be_coverage_gap
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py -k unreadable_file_is_recorded"
      expected_if_false: "读不出的 .go 文件路由静默丢失且 skipped 为空"
    - name: dead_method_excluded_and_b6_preserved
      command: "uv run --with pytest --no-project pytest tests/test_adapter_api.py tests/test_refresh_facts.py -k 'dead_register_routes or b6_derived'"
      expected_if_false: "死方法污染 skipped / 泄漏半截路径，或已知调用但前缀不可知时的派生组未进 skipped，或 refresh_structure --apply/--chain 阻断放行"
  ```

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **接口/契约兼容**：
  - `api_coverage` 在 `items` 形态下新增 `excluded_items`（int）与 `excluded`（list），指针形态仍不带 `api_coverage`。
  - 既有消费者 `scripts/refresh_structure.py` (`artifact_blocked`) 与 `validators/` 只检查 `skipped`，不因新增 `excluded` 破坏向后兼容。
  - **契约编写纪律（`shared/global-rules.md` §1、§13、§14）**：写入 `shared/stack-profile.md` §3.2 与 `rings/structure/reference.md` §6.2 时，严禁出现任何具体框架名（如 `gin.RouterGroup`），且只写当前正向判据与规则原理，不带历史病例流水或被否备选。
* **性能影响**：
  - **常规仓（无零调用点组参数方法）**：B4 跨包扫描为**惰性按需触发**——仅当某目录确有「同包无调用点、无同包遮蔽文件、可被外部引用」的组参数定义时才执行跨目录检索，热路径零额外耗时；B1/B2 仅复用当前包 `call_text` 的单遍正则扫描，复杂度仍为 O(包文本长度)。
  - **有候选时**：触发 B4 后是一次全仓 `.go` 扫描（线性于仓内 Go 体量，实测 3.5 MB / 1401 文件约 +0.7s）；`refresh_structure --chain` 下每个 app 起独立适配器子进程，进程级索引缓存不跨进程复用 ⇒ 多 app 时按 app 重复全仓扫描（已知代价，留待性能实测决定是否共享缓存）。
* **新增必填前置兼容（`RFC-20261204-02` §6，T3）**：
  - **不适用**：本改动在 `validators/` 或 `atlas_check.py` 的 `_gate_preconditions` **不新增**任何必填字段或必填前置；旧版 `.adapter-out/api/*.json` 若无 `excluded` 键，`refresh_structure.py` 仅读 `skipped`，完全兼容。
* **既有测试调整说明**：
  - `tests/test_adapter_api.py:643` (`test_go_group_param_without_any_call_site_is_skipped_not_half_path`) 原断言「无调用点进 `skipped`」，因契约分档变更更新为断言「不产出 `items`、`skipped == []`、进 `excluded`」，同时**新增**「有不可知前缀调用点（`RegisterRoutes(dyn)`）+ 派生子组 `addon` ⇒ `skipped_items == 2`」测试以保住 B-6 消融守卫。
  - `tests/test_adapter_api.py:713` (`test_go_string_literal_is_not_a_call_site`) 更新夹具（含 `api := r.Group("/api")` 诱饵组）以锁定字符串字面量不被误当调用点（`items == []`、`skipped == []`、`excluded_items == 1`）。
* **长期维护成本**：
  - 新增逻辑全部内聚在 `adapters/api.py` 的 Go 路由抽取路径内，无新配置文件、无新 CLI 参数、无新状态文件。

---

## 3. 改动面清单 (Affected Surface)

> 均已完成落地并通过代码实现双评：

- [x] **契约/文档**：
  - `shared/stack-profile.md` §3.2：`api_coverage` 增补 `excluded` / `excluded_items`（`[{file, reason, items, funcs}]`）两档语义与「零调用点（未挂载）vs 前缀不可知」四重边界（遵守 §1 无框架名）；
  - `rings/structure/reference.md` §6.2：「接口与数据模型覆盖」同步点名 `api_coverage.excluded`（与 `models_coverage.excluded` 同理，不进接线前置）；
  - `shared/gates.md`：更新 `structure ⇔ 代码` 行对 `api_coverage.excluded` 的描述与新增回归钉；
  - `docs/map/adapters.md` & `docs/map/atlas-map.html`：同步 `adapters/api.py` 行数/锚点与 `api_coverage` 分档说明；
  - `CHANGELOG.md`：`[Unreleased]` 记录本次修复；
  - `proposals/RFC-20261103-04-installer-golden/*.json`：装配集文件变更后用 `--installer install.py` 重录 8 场景基线（与上一批 `efedd70` 同口径）。
- [x] **代码逻辑**：
  - `adapters/api.py`：
    1. 保持 `_go_package_evidence(root, f)` 对 `_go_group_prefixes(pkg_text)` 的**单位置参数**调用（不破坏 `test_adapter_api.py:1016` 单测桩）；`_go_group_prefixes` 在整份 `call_text`（剔除字符串、注释与 `_in_header` 定义头；扫描副本抹空文件分隔行，rune 字面量内容抹空）上执行 `call_re`、B1 点分/表达式/未命中接收者（`recv is not None and d is None`）与 B2 函数/方法值引用扫描，并维护 `seen_calls`（覆盖 `close_idx < 0` 与 `seg_idx >= len(args)`）；
    2. `scopes` 按作用域独立携带 `(start, end, known, unknown, excluded)`；`_derive_scope` 对 `base in excluded_vars` 传递 `excluded_vars` 且严格保证 `unknown` 优先级高于 `excluded_vars`；纯别名 `alias := g` 沿用归属，零调用点共享参数随其他组参数排除；
    3. `_go_package_sources` / `_GoPackageEvidence` 同时记录「超限（>1 MiB）」与「不可读（`read_source` 返回 `None`）」两类同包遮蔽文件（B3）；
    4. `_go_package_evidence(root, f)` 从 `root` 出发（跳过 `IGNORE_DIRS`，不受 `--app` 收窄）执行 B4 跨包导出检查（包级/目录级聚合导入 + 仓内调用/引用，导入路径按仓内 `go.mod` 的 `module` / `replace` 解析本地目录，含外包超限/不可读文件头部兜底），命中则将对应 `excluded` 降回 `unknown` ⇒ `skipped`；
    5. `extract_go_routes` 与 `main()` 汇总 `api_coverage["excluded_items"]` / `api_coverage["excluded"]`（`{file, reason, items, funcs}`）并向 stderr 打印 `[api] 按契约排除...`；读不出的源文件记入 `api_coverage.skipped`。
  - `scripts/refresh_structure.py`：核对 `artifact_blocked` 与 `coverage_gaps`（已只判 `skipped`，确认无阻塞）。
- [x] **测试防线**（`tests/test_adapter_api.py` + `tests/test_refresh_facts.py`）：
  1. 死 `RegisterRoutes`（同包未调、与主路由重复、仅在 `_test.go` 调用）⇒ `items == []`、`skipped == []`、`excluded_items > 0`，不污染同仓有效路由（通过 `run_backend` 子进程端到端验证）；
  2. 死方法内含派生子组（`addon := r.Group("/addon")`）⇒ 全部进 `excluded`，零半截路径泄漏；
  3. **端到端产销联调（`run_backend` + `refresh_structure.py --apply` & `--chain`）**：真实 `adapters/api.py` CLI 产出的 `api_coverage.excluded` 非空且 `skipped` 为空时，`refresh_structure` 不触发 `artifact_blocked`，正确写盘、不阻止正常刷新；
  4. **B1 边界钉**：`s.userHandler.RegisterRoutes(api)`、`NewH().RegisterRoutes(api)`、结构体嵌入 `type Server struct { *UserHandler }` 下 `s.RegisterRoutes(api)` ⇒ 全部留 `skipped`，绝不进 `excluded`；
  5. **B2 + 首文件包级 `var` 边界钉**：`mount(h.RegisterRoutes)`、首个 `^func` 之前的 `var _ = mount(RegisterRoutes)` 与包级调用 ⇒ 留 `skipped`；
  6. **B3 边界钉**：同目录有 `> 1 MiB` 或不可读兄弟 `.go` 文件时，零匹配方法保守留 `skipped`；读不出的源文件自身记入 `skipped`；
  7. **B4 边界钉**：跨包 `router/` 导入 `handler/` 并调用 `RegisterRoutes(api)`、跨文件同包装配（`wire.go` 导入 + `mount.go` 调用）、三包 DI 接口调用 ⇒ 均留 `skipped`；多 module + `replace` 布局下导入路径解析到本地目录后同样留 `skipped`；本包被导入 + 外部无关 `>1 MiB` 文件 ⇒ 保守留 `skipped`；同仓另一不导入 `handler/` 的包调用了同名 `RegisterRoutes` ⇒ 不误阻塞无外包导入的死方法；
  8. **B-6 边界保留钉**：有调用点但前缀不可知（`RegisterRoutes(dyn)`）+ 派生组 `addon` ⇒ 两者仍进 `skipped`（`skipped_items == 2`）；同作用域内变量先源自 `excluded` 再被赋动态前缀 `sub = r.Group(dyn)` ⇒ `unknown` 覆盖 `excluded` 进 `skipped`；
  9. **复审回归钉**：文件名与函数名同名（marker 分隔行不参与扫描）、调用实参含 rune 引号（`mount('"', api)` 配对扫描不破）、零调用点共享类型参数进 `excluded`、死函数纯别名 `alias := g` 进 `excluded`、本地组别名 `v1 := api` 保留前缀、raw string 内伪造别名不改前缀、多 module `replace` 指到别处仍保守留 `skipped`、Windows 盘符/UNC 本地 `replace` 路径分类。
- [x] **留出验证（§4.5）**：`单案修复（无留出集）`（详见 §4.5：已补 `git diff --name-only` / `closeout_derive.py` 原始输出与 QUEUE 观察行）。

---

## 4. 验证与测试结果 (Verification)

> 实施落刀后必跑（当前基线实跑：`tests/test_adapter_api.py` + `tests/test_refresh_facts.py` 104 passed、全量 `tests/` 3257 passed / 9 skipped、`python3 scripts/atlas_check.py --fast` OK）：

```bash
uv run --with pytest --no-project pytest tests/test_adapter_api.py tests/test_refresh_facts.py -q
uv run --with pytest --no-project pytest tests/ -q
python3 scripts/atlas_check.py --fast
python3 tests/test_install_selfcheck.py
```

### 4.5 留出验证（`shared/gates.md` §2.5 三态）

> 触发判定：本批改门 / 校验器 / 契约判据且 `git diff --name-only` 落在 `duty-review/bugs.md` structure 段同根归纳①「形态缺口系统性骗过既有闸」路径族（`adapters/api.py`、`shared/stack-profile.md`、`rings/structure/reference.md`、`shared/gates.md`、`tests/test_adapter_api.py`、`tests/test_refresh_facts.py`）。

**原始输出：**

```text
$ git diff --name-only
CHANGELOG.md
adapters/api.py
docs/map/adapters.md
docs/map/atlas-map.html
duty-review/QUEUE.md
proposals/RFC-20261103-04-installer-golden/fresh.json
proposals/RFC-20261103-04-installer-golden/guard-dirty.json
proposals/RFC-20261103-04-installer-golden/guard-untracked.json
proposals/RFC-20261103-04-installer-golden/update.json
rings/structure/reference.md
shared/gates.md
shared/stack-profile.md
tests/test_adapter_api.py
tests/test_refresh_facts.py
```

```text
$ python3 scripts/closeout_derive.py --diff-base HEAD
本清单不含语义触发行，正文自查
本轮改动 16 个文件（atlas 自有对账面 5 个；业务面 11 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

**锚 → 路径族映射**：

| DR4 锚（`duty-review/bugs.md`） | 锚路径族 | 本 diff 命中 | 判定 |
|---|---|---|---|
| structure 段同根归纳①「形态缺口系统性骗过既有闸」（`bugs.md:9`） | `adapters/*.py` + `scripts/refresh_structure.py` + `shared/stack-profile.md` §3.2 + `rings/structure/reference.md` §6.2 + `shared/gates.md` 登记行 + `tests/test_adapter_*.py` / `tests/test_refresh_facts.py` | `adapters/api.py`、`shared/stack-profile.md`、`rings/structure/reference.md`、`shared/gates.md`、`tests/test_adapter_api.py`、`tests/test_refresh_facts.py`、`CHANGELOG.md`、`docs/map/*` | **命中**：同族新形态（`excluded` 分档判据）；误报面 = `docs/map/*`、`CHANGELOG.md`、`proposals/RFC-20261103-04-installer-golden/*`（登记/地图/基线重录面，不属该族） |
| structure 段同根归纳②「测试替身掩盖真实形态」（`bugs.md:10`） | 进程内直调 / monkeypatch 整函数替代真实入口的测试 | `tests/test_adapter_api.py` 的 `_go_group_prefixes` 单参桩（委托真实现，F-05 签名钉） | **不构成该病**：核心场景与 `--apply/--chain` 走 `run_backend` 子进程与真实 `refresh_structure` |

**三态结论**：`单案修复（无留出集）`（两路独立复审均确认：本批夹具不能由既有钉夹具只改日期串/通道/增删行得到，但同族「形态缺口」未闭合，残留风险见下）。

- **独立评审确认**：`proposals/REVIEW-20261215-03-api-zero-call-group-param.md`（A/B 两路，含终态复审）。
- **QUEUE 观察行**：`duty-review/QUEUE.md` 观察室「Go 路由组零调用点分档（issue #95）残留观察」行（owner / 补验期限 / 升室 / 出室）。
- **残留风险**：
  1. 死函数内注册在**非参数组变量**（如 `other := r.Group("/live")`）或引擎根上的路由仍可能产出完整路径（pre-existing，需函数花括号边界 + 全函数死判定，见 `DEF-20261215-02` 扩条与 QUEUE 观察行）；
  2. 死方法委托同接收者 helper（`h.userRoutes(g)`）时仍留 `skipped`（pre-existing，接收者名未入类型表）；
  3. 反射/跨多跳包装等静态文本不可达调用点仍是刻意盲区（保守留 `skipped` 或无法发现）。
