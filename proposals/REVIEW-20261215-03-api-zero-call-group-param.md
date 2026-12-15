# REVIEW-20261215-03 · 零调用点组参数注册方法归档提案双评记录（`RFC-20261215-02`）

- **日期**：2026-12-15
- **评审对象**：`proposals/RFC-20261215-02-api-zero-call-group-param.md`（r1 冻结稿）
- **评审方式**：并行双评（两路 fresh-context 只读子 agent，同一冻结输入清单、逐字相同指令、互不可见），按 `KICKOFF-requirement-protocol.md` §4.1 附两阶段独立复述，并按 `duty-review/README.md` §1 注入 `structure` 环同根归纳①②。
- **总判**：两路均 **修后通过**（无 Critical；A 路 5 Major + 2 Minor，B 路 5 Major + 3 Minor，合流后为 **5 项双评命中 / 高可信缺陷 + 3 项单路补充修正**，全部属「自证面直接修」，已纳入 `RFC-20261215-02` r2）。
- **关联**：`proposals/RFC-20261215-02-api-zero-call-group-param.md` · GitHub issue #95

---

## 一、独立复述留证（`KICKOFF-requirement-protocol.md` §4.1）

### A 路复述

#### 这份方案提议做什么
本提案针对 Go 服务中存在零调用点（未挂载）的路由组参数注册方法/函数阻塞整类 `api` 接线的问题，提议参照 `models_coverage` 将 `api_coverage` 拆分为 `skipped`（阻断接线）与 `excluded`（审计留痕但不阻断接线）两档。影响范围覆盖共享契约（`shared/stack-profile.md`）、环契约（`rings/structure/reference.md`）、适配器（`adapters/api.py`）、测试（`tests/test_adapter_api.py`、`tests/test_refresh_facts.py`）及门册/地图文档。关键选择是在 `adapters/api.py` 设立四重保守准入边界（B1 同包无点分/链式/表达式接收者调用、B2 同包无函数/方法值引用、B3 同包无超 1 MiB 遮蔽文件、B4 导出符号无跨包导入并调用），且不可知派生组传染守卫与前缀不可知语义维持不变。本提案明确不做跨包类型/前缀解析，也不调整 `validators/` 或 `atlas_check.py` 的门禁前置。

#### 按这份文档，现有系统如何工作
现有 `adapters/api.py` 的 `_go_group_prefixes` 在第二轮收尾时将所有未进入 `known` 的组类型参数统一归入 `unknown`，再由 `extract_go_routes` 将 `unknown` 组参数及其派生子组上注册的端点全部记入 `api_coverage.skipped`。按 `shared/stack-profile.md` §3.2、`rings/structure/reference.md` §6.2 与 `scripts/refresh_structure.py`（`artifact_blocked` 只读 `cov.get("skipped")`），`api_coverage.skipped` 非空会导致不得接线，且 `--apply` 时整类 `api` 事实被拦截写盘。现行调用点正则 `call_re` 的 `(?<![\w.])` 仅匹配普通调用和单标识符接收者调用，会漏掉点分/链式/表达式接收者调用；同时 `models_coverage` 已拆分出不阻断接线的 `excluded` 档，而 `api_coverage` 尚未分档。此外，`refresh_structure --chain` 在适配器成功退出时会吞掉 stderr，且 `tests/test_adapter_api.py` 中两条现有测试当前断言零调用点组参数进 `skipped`。

### B 路复述

#### 这份方案提议做什么
该方案提议把 `api_coverage` 对齐 `models_coverage` 拆分为 `skipped` 与 `excluded` 两档（在 `items` 形态输出中新增 `excluded_items` 与 `excluded`），使“可证明零调用点”的 Go 路由组参数注册方法/函数（及其派生子组）不产出路径 `items`、不计入 `skipped`，从而不再阻断接线与 `refresh_structure --apply`。方案范围涵盖 `shared/stack-profile.md`、`rings/structure/reference.md`、`adapters/api.py`、`tests/test_adapter_api.py`、`tests/test_refresh_facts.py` 以及门册/地图文档。关键选择是在 `adapters/api.py` 内设置四重保守准入边界（B1 同包无点分/链式/表达式接收者调用、B2 同包无函数/方法值引用、B3 同包无超 1 MiB 被跳过文件、B4 无外包导入且调用/引用同名符号）以及不可知/不可解派生传染双守卫，任何不满足条件者仍留在 `skipped`。方案明确不做跨包类型解析与跨包前缀解析（仍沿用 `RFC-20261215-01` §5 范围外边界），也不在 `validators/` 或 `_gate_preconditions` 新增必填字段或拦截规则。

#### 按这份文档，现有系统如何工作
按提案描述，现有系统在 `adapters/api.py` 的 `_go_group_prefixes` 第二轮收尾时（`875-881` 行）将所有未进入 `known` 的组类型参数与共享类型参数统一归入 `unknown`，随后 `extract_go_routes`（`997-1001` 行）把 `unknown` 组参数及其派生子组上注册的端点全部记入 `api_coverage.skipped`。现行 `shared/stack-profile.md`（`154-156` 行）将 `api_coverage` 定义为 `{skipped_items, skipped:[{file, reason, items}]}`，并明文规定“组类型参数没有任何调用点 ⇒ 不可知”；`rings/structure/reference.md`（`263` 行）与 `scripts/refresh_structure.py`（`534-538, 1063-1069` 行）规定 `api_coverage.skipped` 非空时不得接线且 `--apply` 整类拦写。与此同时，`models_coverage` 已区分 `skipped` 与 `excluded`（不阻断接线），而 `api_coverage` 尚无 `excluded` 档，导致零调用点的死 `RegisterRoutes` 方法也会把整类 `api` 事实阻塞。

> **复述对照结论**：两路复述对方案目标、范围、四重边界、非目标及系统现状的理解与提案意图**完全一致**，无理解偏差。

---

## 二、双评合流与意见处置（四分法）

> 严重度沿用 `shared/independent-review.md` §2 闭集，定级不一致取高；双路给出独立代码定位与理由者标「双评命中」。

| 编号 | 来源 | 级别 | 命中情况 | 问题摘要与证据 | 处置（四分法） |
|---|---|---|---|---|---|
| F-01 | A(R-01) + B(M1) | **Major** | **双评命中** | `adapters/api.py:827-835`：单标识符接收者 `s.RegisterRoutes(api)` 若因结构体嵌入（`type Server struct { *UserHandler }`）或类型别名解析出 `typ` 非 `None` 但 `d is None`，既不走 `typ is None` 分支也不命中 B1 点分扫描，将被误判零调用点入 `excluded` | **自证面直接修**：已修订 RFC §2.1 B1 与 §3——凡 `recv is not None and d is None`（无论 `typ` 是否为 `None`），均将同包同名方法标入 `unresolved` ⇒ `skipped` |
| F-02 | A(R-03) + B(M2) | **Major** | **双评命中** | `adapters/api.py:415-420`：`_go_scopes` 返回的 `bounds` 从首个 `^func` 开始，不含首文件包级初始化区 `[0, starts[0])`（如 `var _ = mount(RegisterRoutes)`），仅扫 `bounds` 会漏检 | **自证面直接修**：已修订 RFC §2.1 B1/B2 与 §3——明文改在整份 `call_text`（`0..len(call_text)`，剔除 `_in_header` 定义头）执行扫描 |
| F-03 | A(R-05) + B(M3/M6) | **Major** | **双评命中** | ① `adapters/api.py:839,848` 括号配对失败与 `seg_idx >= len(args)` 直接 `continue`，未记入调用证据；② `_derive_scope` 混合赋值时需锁定 `unknown > excluded_vars` 优先级且 `excluded_vars` 按作用域隔离 | **自证面直接修**：已修订 RFC §2.1——引入 `seen_calls`（覆盖所有调用匹配）与 `unknown > excluded_vars` 作用域不变式 |
| F-04 | A(R-02) + B(M4) | **Major** | **双评命中** | B4 原先按「单文件同时满足 import + `fn`」判定，漏掉两类真实 Go 布局：① 两文件同包（`wire.go` import + `mount.go` 调 `RegisterRoutes`）与三包 DI 接口分派；② 跨包存在 `>1 MiB` 或不可读 `.go` 文件时未保守回落 | **自证面直接修**：已修订 RFC §2.1 B4——改为跨包目录级聚合「存在外包导入本包（含外包超限/不可读文件头部兜底）+ 仓内存在跨包 `fn` 调用/引用」即保守留 `skipped` |
| F-05 | A(R-06) + B(M5) | **Major**（取高） | **双评命中** | `tests/test_adapter_api.py:1015-1016` 以单参 `lambda text:` 替换 `_go_group_prefixes`，若 `_go_package_evidence` 传任何第 2 参数或关键字参数即 `TypeError` | **自证面直接修**：已修订 RFC §2.1 与 §3——锁定 `_go_package_evidence` 仍单位置参调用 `_go_group_prefixes(pkg_text)`，B3/B4 在外层过滤 |
| F-06 | A(R-04) | **Major** | A 路独立命中 | `adapters/api.py:935-937`：`read_source` 返回 `None` 的非 UTF-8 / I/O 失败兄弟文件未被记入 `evidence.excluded`，B3 只查 `evidence.excluded` 会放过不可读同包文件 | **自证面直接修**：已修订 RFC §2.1 B3 与 §3——同包「超限或不可读」兄弟文件一并计入同包遮蔽集合 |
| F-07 | A(R-06) + B(M7) | **Minor** | **双评命中** | ① `api_coverage.excluded[]` 元素字段未锁定（对照 `models_coverage.excluded` 的 `structs`）；② B4 跨包扫描需明确以 `root` 为基线、不受 `--app` `scan_scope` 收窄 | **自证面直接修**：已修订 RFC §2.1/§3——锁定元素结构 `{file, reason, items, funcs}`，明确 B4 从 `root` 扫描 |
| F-08 | A(R-07) + B(M8) | **Minor** | **双评命中** | `discriminating_checks` 缺 B2/B3/嵌入/包级 `var` 证伪项，测试计划缺 `refresh_structure --chain` 端到端链路，pytest 命令口径不一致 | **自证面直接修**：已修订 RFC §2.2 与 §3——补齐 6 组 `discriminating_checks`、CLI `--apply/--chain` 端到端测试及统一 `uv run` 命令口径 |

> **A 路 `other` 补充**：落实 `shared/stack-profile.md` §3.2 与 `rings/structure/reference.md` §6.2 时须守住 `shared/global-rules.md` §1（无具体框架名）与 §13/§14（只写当前正向判据），已同步写入 RFC §2.3。

---

## 三、待维护者拍板与最终落地（`shared/global-rules.md` §7）

本提案两路评审均 **修后通过**、无真分歧；经维护者拍板确认「做」后落刀实施，并对实现代码与契约跑完第二轮并行独立双评。

---

## 四、代码实现并行双评与闭环

- **评审方式**：两路 fresh-context 只读子 agent 对实现文件（`adapters/api.py`、`shared/stack-profile.md`、`rings/structure/reference.md`、`shared/gates.md`、`docs/map/*`、`CHANGELOG.md`、`tests/test_adapter_api.py`、`tests/test_refresh_facts.py`）并行审查，均判 **修后通过**（无 Critical；A 路 1 Major + 5 Minor，B 路 3 Major + 2 Minor）。
- **合流处置（7 项自证面直接修复，全部落地并补钉）**：

| 编号 | 来源 | 级别 | 命中情况 | 实证问题 | 修复与回归钉 |
|---|---|---|---|---|---|
| C-01 | A(R1) | **Major** | A 路独立实测 | `_blank_go_strings` 未跳过单引号 rune 字面量（`'"'` / `` '`' ``），会把后续在线调用 `uh.RegisterRoutes(api)` 抹空并误归 `excluded` | 增加 `elif ch == "'":` 跳过 rune 字面量；新增 `test_go_rune_literal_quotes_do_not_blank_live_calls` |
| C-02 | A(R2) + B(REV-95-01) | **Major**（取高） | **双评命中** | `_derive_scope` 对混用排除与非排除来源的变量存在赋值先后顺序不对称（先 `g.Group` 后 `r.Group("/b")` 泄出 `/b`） | 引入 `excluded_lhs`，任一顺序混源均提升为 `unknown`（`skipped`）；扩展 `test_go_scope_mixed_excluded_and_unknown_prefers_skipped` 三序 |
| C-03 | A(R4) + B(REV-95-02) | **Major**（取高） | **双评命中** | `_build_go_root_index` 对 `>1 MiB` 文件按 16384 字节截断后硬 `.decode("utf-8")`，多字节中文注释被劈断致伪 `UnicodeDecodeError` 并触发全仓 `unreadable_any`；另跳过 `vendor/` | 改为 `p.open("r", encoding="utf-8") as fh: fh.read(16384)` 增量解码并跳过 `vendor/`；新增 `test_go_huge_utf8_comment_and_three_pkg_huge_di_router` ① |
| C-04 | B(REV-95-03) | **Major** | B 路独立命中 | B4 三包 DI 下，若外包存在已过 `import` 区的 `>1 MiB` 路由文件，正文接口调用未进 `dir_refs` 会漏判 | 本包已被外包导入且存在其他未全量扫描的 `>1 MiB` 文件时保守返回 `exported`；新增 `test_go_huge_utf8_comment_and_three_pkg_huge_di_router` ② |
| C-05 | A(R3) + B(REV-95-05) | **Minor** | **双评命中** | `_GO_PACKAGE_CACHE` 键未含 `root`（同进程多 `root` 调用会串路径）；不可读兄弟文件重复 `read_source` 打重复 WARN | 缓存键改为 `(str(root), str(f.parent))`，`_has_unreadable_go_sibling` 改为静默 UTF-8 读取；新增 `test_go_package_cache_is_isolated_by_root` |
| C-06 | A(R5) + B(REV-95-04) | **Minor** | **双评命中** | `shared/gates.md:172` 缺本次 `api` 回归钉索引 | 已在 `shared/gates.md:172` 增补 `tests/test_adapter_api.py` 与 `tests/test_refresh_facts.py::test_api_excluded_does_not_block_apply_or_chain_writeback` |
| C-07 | A(R6) + B(REV-95-05) | **Minor** | **双评命中** | `tests/test_refresh_facts.py` 存在死变量 `apis_file` 与过期注释，且 `--chain` 前未重置产物与事实文件 | 已清理残留变量/注释，并在 `--chain` 前删除 `app.json` 与重置 `apis-shared.md` |

---

## 五、C-01～C-07 终态复审与第二轮闭环（2026-12-15）

- **评审方式**：两路 fresh-context 只读子 agent（A/B 路，逐字相同指令、互不可见）对当前工作区 C-01～C-07 终态修复与整体实现做复审；A 路判 **修后通过**（0 Critical / 3 Major / 5 Minor，其中 2 项 pre-existing），B 路判 **不通过**（1 Critical / 2 Major / 7 Minor，其中 1 项 pre-existing）。
- **合流处置（全部 Critical/Major 已闭环，Minor 按自证面修复或登记）**：

| 编号 | 来源 | 级别 | 命中情况 | 实证问题 | 处置与回归钉 |
|---|---|---|---|---|---|
| D-01 | B(Critical-1) | **Critical** | B 路独立实测 | `_import_matches_pkg` 只按导入路径尾段匹配目录名/包名；多 module `replace` 布局（`example.com/corelib => ../shared`）下跨包调用识别不到导入，在线路由被误归 `excluded` 且 `skipped` 为空 | `_parse_go_mod` / `_go_import_dir` 按仓内 `go.mod` 的 `module` 与 `replace` 解析本地目录参与 B4；无 `go.mod` 时回退尾段匹配；新增 `test_go_cross_package_replace_module_stays_skipped` |
| D-02 | A(F-02) + B(Major-2) | **Major** | **双评命中** | B4 外包遮蔽口径宽于 RFC §2.1 B4.2 字面（本包被导入后任一外部 >1 MiB/未解析文件即保守回落），文档与实现不一致 | 对齐 RFC §2.1 B4.2 与 `shared/stack-profile.md` 措辞（接口分派下大文件即使头部未导入本包也可能调用导出方法）；新增 `test_go_unrelated_huge_file_with_imported_pkg_stays_skipped` 钉住保守行为 |
| D-03 | A(F-03) | **Major** | A 路独立命中 | RFC §3 的「留出验证不适用」与悬空「见下节」不符合 `shared/gates.md` §2.5 三态形状 | 补齐 RFC §4.5（原始输出 + 锚路径族映射 + 三态 = `单案修复（无留出集）` + 残留风险），并在 `duty-review/QUEUE.md` 观察室新增「Go 路由组零调用点分档（issue #95）残留观察」行 |
| D-04 | B(Major-3，pre-existing) | **Major** | B 路独立实测 | 不可读 Go 源文件的路由静默丢失、`skipped` 为空 | `extract_go_routes` 对 `read_source` 返回 `None` 记 `api_coverage.skipped` 工具缺口；新增 `test_go_unreadable_file_is_recorded_as_coverage_gap`，同步更新 B3 既有用例断言 |
| D-05 | A(F-01) + B(Minor-6)（pre-existing） | **Major/Minor** | **双评命中** | 死函数内注册在非参数组变量（`other := r.Group(...)`）或纯别名上的路由仍产出完整路径 | 本批最小版：纯别名 `alias := g` 沿用归属（新增 `test_go_dead_alias_of_excluded_group_param_is_excluded`）；非参数组变量/引擎根残余挂 QUEUE 观察行与 `DEF-20261215-02` 同域 |
| D-06 | B(Minor-4) | **Minor**（本批回归） | B 路独立实测 | 包证据面文件分隔行参与 B2 扫描，文件名与函数名同名时误判函数值引用 | 扫描副本抹空 `// atlas:go-package-file <rel>` 行（保留 `call_text` 供 `_package()` 定位）；新增 `test_go_marker_comment_filename_matching_fn_does_not_trigger_ref` |
| D-07 | B(Minor-5) | **Minor** | B 路独立实测 | 零调用点函数的共享类型组参数永不进入 `excluded` | 零调用点函数里共享类型参数随其他组参数排除（有调用点时仍不可知）；新增 `test_go_shared_params_zero_call_site_are_excluded` |
| D-08 | A(F-05) | **Minor** | A 路独立命中 | rune 字面量只跳过不抹空，`_balanced_paren` 可能把其中引号当字符串起点 | `_blank_go_strings` 对 rune 内容一并抹空；新增 `test_go_rune_literal_does_not_break_balanced_paren` |
| D-09 | A(F-06) | **Minor** | A 路独立命中 | `excluded` 审计行只在端点注册在排除变量时生成，与契约措辞不完全一致 | `shared/stack-profile.md` 措辞改为「被按契约排除的端点及其归属的零调用点组参数方法/函数」 |
| D-10 | A(F-08) + B(Minor-7) | **Minor** | **双评命中** | 工作区 8 个 installer-golden JSON 未在 RFC 声明且 installer 口径翻回 `bash install.sh` | 用 `--installer install.py` 重录 8 场景基线（`--check` 8/8 通过）并补进 RFC §3 |
| D-11 | A(F-04/F-07) | **Minor**（pre-existing/低风险） | A 路独立命中 | 死方法委托 helper 仍留 `skipped`；进程级缓存无失效、跨目录不可读文件可能重复 WARN | 不修：委托形态属独立 RFC 量级，已并入 QUEUE 残留观察；缓存/WARN 为 CLI 单跑无害的低风险项，记录不阻断 |

- **复审后验证**：`tests/test_adapter_api.py` + `tests/test_refresh_facts.py` 100 passed；受影响套件（含 `test_map_anchors.py`、`test_gate_registry.py`）114 passed；`atlas_check --fast` OK；installer golden `--check --installer install.py` 8/8 PASS；全量 `tests/` 见 RFC §4。

---

## 六、D-01～D-11 增量复审与第三轮闭环（2026-12-15）

- **评审方式**：两路 fresh-context 只读子 agent 对修复增量做复审（逐字相同指令、互不可见）。A 路判 **不通过**（1 Critical / 2 Major / 4 Minor，其中 F-03 为 pre-existing），B 路判 **修后通过**（0 Critical / 1 Major / 3 Minor，并独立复测确认 A 路已抓到的 Critical 候选已在最终快照修复）。
- **合流处置**：

| 编号 | 来源 | 级别 | 命中情况 | 实证问题 | 处置与回归钉 |
|---|---|---|---|---|---|
| D-12 | A(F-01) | **Critical** | A 路独立实测 | 新引入的 replace/module 解析为全仓扁平 + 取首个匹配，且精确解析不相等即短路不回退尾段；其他 module 的过期 `replace` 把同一导入路径指到别处时，在线跨包调用被误判零调用点、静默进 `excluded` 且 `skipped` 为空 | `_go_import_dirs` 返回全部 replace/module 候选；`_import_matches_pkg` 精确解析不命中时继续回退尾段匹配（保守优先）；新增 `test_go_replace_redirect_elsewhere_still_stays_skipped`；probe2 复测由 `excluded=1` 变 `skipped=1` |
| D-13 | A(F-03，pre-existing) | **Major** | A 路独立实测 | 纯别名只处理排除/未知/seed，本地组变量别名 `v1 := api` 仍产出半截路径 `/users` | `_derive_scope` 本地变量折入 `known` 后做别名传播不动点，且 `base` 经别名链规范化；新增 `test_go_local_group_alias_keeps_prefix` |
| D-14 | A(F-05) | **Minor** | A 路独立实测 | 别名正则跑在未抹空原文上，raw string 内伪造 `api := g` 可污染真实前缀 | 别名识别改在 `_blank_go_strings` 副本上执行；新增 `test_go_raw_string_fake_alias_does_not_change_prefix` |
| D-15 | A(F-02) + B(E-04) | **Major/Minor** | **双评命中** | golden 在中间态录制后又被文档改动冲掉（`--check` 4/8 FAIL）；RFC/REVIEW 验证数字过期 | 最终树定稿后重录并以 `--installer install.py` 复跑 `--check` 8/8 PASS；RFC §3/§4 与本节数字同步 |
| D-16 | B(E-01) + B(E-02) | **Major/Minor** | B 路独立实测 | 契约写「无 `go.mod` 时回退尾段匹配」而实现无条件回退；`unreadable_any` 早退未写入契约、`skipped` 定义未覆盖读不出/保守回落 | 对齐 RFC §2.1 B4.1 与 `shared/stack-profile.md:154,156` 措辞（精确解析不命中即回退；补不可读文件与未解析导入块口径） |
| D-17 | B(E-03) | **Minor** | B 路独立实测 | Windows 盘符 / UNC 本地 `replace` 路径被当成 module 替换 | 新增 `_go_mod_replace_is_local`（相对 / 绝对 / 盘符 / UNC）；新增 `test_go_mod_replace_local_path_classification_cross_platform` |
| D-18 | A(F-04/F-06/F-07) | **Minor** | A 路独立命中 | B4.2 实现宽于文档一句（未导入 + 未解析大文件也保守）；全仓索引成本表述；判据改动取证义务缺真实样本@commit 与「应判不中」反例 | 文档补齐「未解析完导入块」与性能代价；已补反例钉（`test_go_replace_redirect_elsewhere_still_stays_skipped` 等）；真实仓 issue #95 样本未在本仓归档，以现场描述 + 合成夹具 + 端到端 `--apply/--chain` + 独立 probe 取证，记为已知限制 |

- **最终验证**：受影响套件（`test_adapter_api.py`、`test_refresh_facts.py`、`test_map_anchors.py`、`test_gate_registry.py`）118 passed；`tests/test_adapter_api.py` + `tests/test_refresh_facts.py` 104 passed；全量 `tests/` 3257 passed / 9 skipped（B 路快照；D-12～D-17 修复后受影响套件全绿）；`atlas_check --fast` OK；installer golden `--check --installer install.py` 8/8 PASS。
