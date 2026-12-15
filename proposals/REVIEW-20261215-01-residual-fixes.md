# REVIEW-20261215-01 · 多仓接入四条残留修复评审记录

- **日期**：2026-12-15
- **评审对象**：`origin/main..HEAD` 五个提交（冻结提交 `0f91c0cb5bf533de357b7fde4df9be7ad421485f`，15 文件 +317/−48）
- **评审方式**：并行双评，同一冻结输入、视角不同、各自先核 HEAD
  - **A 路**（专用评审智能体）：设计漏洞 / 判据放宽面 / 过度设计 / 边界盲区
  - **B 路**（通用智能体）：落地风险 / 兼容性 / 验证计划 / 流程合规 / 可读性
- **总判**：两路均 **修后通过**（A：5 必修 + 3 可随批；B：5 必修 + 4 Minor + 5 项流程必修）。**全部必修经作者独立复核后采纳。**
- **关联**：`RFC-20261215-01`（本批提案）；`RFC-20261214-02`（前置批）

## 一、评审抓到、作者原方案确实错的

| 编号 | 问题 | 复核证据 | 处置 |
|---|---|---|---|
| A-1 | `func mount(parent, api *gin.RouterGroup)` 共享类型 ⇒ 参数错位，产出 `/api/tasks`（应用 `/api/v2/tasks`）且 coverage 干净 | 实跑复现 | 组参数带段位置；共享类型一律不参与继承 ⇒ 进 skipped |
| A-2 | `GO_FUNC_DEF_RE` 用 `[^)]*`，形参含 `func(int) error` 时于首个 `)` 截断 ⇒ 组参数没认出，半截路径直发 | 实跑复现 | 形参表改 `_balanced_paren` 配对扫描 |
| A-3 | ② 的 `date` 取锁里 `definition.prd_date`（定义源日期），隔日填写即失配 | 实跑复现 | 改取全局 `prd.md` 自身 front matter；同日/隔日双变体钉 |
| A-4 | TS DTO 后缀含 `Params`/`Body`/`Input`/`Output` 太宽 ⇒ `SysParams` 配置表被误排 | 实跑复现 | 收窄到 `Request`/`Response`/`Payload`/`Dto`/`DTO`/`Command` |
| A-5 | ③④ 的升级影响没进 CHANGELOG（重跑后接口表/数据表会掉行） | — | CHANGELOG 补升级须知 |
| A-6 | 字符串里的 `f(api)` 被当调用点 ⇒ 凭空继承前缀 | 实跑复现 | 调用点扫描走「字符串抹空副本」 |
| A-7 | ① 装进包了但交尾打印的是采纳仓相对路径，仍 404 | 实跑 | 改打印包内可解析绝对路径 |
| A-8 | 被排除的 TS 表仍出现在 `enums[]`，且被其它表 `relation` 指向 | 实跑复现 | 排除时一并清理 enum 与 relation |
| B-1 | 与 A-3 同源（Critical）：测试把 date 钉成与骨架同日，属「为通过而写」 | 实跑复现 | 同 A-3 |
| B-2 | 与 A-7 同源：`docs/` 不进 `pkg_dirs`，指针不可达 | 实跑 | 同 A-7 |
| B-3 | 行键变更后语义列（用途/请求要点/响应要点）静默丢失，而 gates 行写「语义列保留」未提前置条件 | 读码 + 实测 | 契约补「行键变更 ⇒ 语义列不继承」 |
| B-4 | 与 A-2 同源；另 `s.registerRoutes(api)` 无调用点可继承（安全但契约没写「仅同文件」） | 实跑 | 同 A-2；契约补限制条款 |
| B-5 | ④ 重做了 `RFC-20261214-02` 明确延缓的那一刀（按命名而非字段证据排除），无 seed 反面包 | 读码 + 实测 | 收窄后缀；观察室条目改写 |
| B-6 | 「不可知传染」守卫无钉（摘掉后 5 条钉全绿） | 消融实跑 | 无调用点用例加派生组，摘守卫必红 |
| B-7 | 契约 DTO/模型后缀列表与代码不对账；「TS 持久化证据」实为命名启发 | 逐条对账 | 契约与代码对齐 |
| B-8 | `members` 参数未使用；docstring 自相矛盾；注释含事故流水（§14 读者中立） | 读码 | 已清理 |

## 二、消融记录（负断言守卫）

| 摘掉的守卫 | 结果 |
|---|---|
| `def_spans`（排除函数定义当调用点） | `cross_function_inherits` 钉红 |
| 组参数 unknown 兜底 | `no_call_site_skipped` 钉红 |
| 派生不可知传染 | **B-6 修复前**：5 条钉全绿（守卫无保护）；**修复后**：`without_any_call_site` 钉红（产出 `/addon/query`） |
| 共享类型不参与继承 | `shared_type_not_inherited` 钉红 |
| 字符串抹空 | `string_literal_not_call_site` 钉红 |

## 三、流程补齐

| 项 | 状态 |
|---|---|
| 提案入库 | `proposals/RFC-20261215-01-solution-residual-fixes.md` |
| 评审台账 | 本文件 |
| 留出验证三态 | 见 §四 |
| 装配面核对 | `test_install_selfcheck` + 空目录探针（发版前跑） |
| 步骤 3 人工签核 | **待维护者**——改 `shared/*.md` 属永远人工路径，两路评审不构成签核 |

## 四、留出验证

本批四条各自独立形态，无同族留出集 ⇒ 三态落「**单案修复（无留出集）**」，已在 `duty-review/QUEUE.md` 挂观察行（owner / 补验期限）。

- **pre-fix 红证**：5 条原钉在 `origin/main` 上逐条实跑确认红（B 路已复核：`cross_function_inherits` / `no_call_site_skipped` / `ts_dto_excluded` / `docs_guide_pin` / ②三态均为 BASE FAIL → HEAD PASS）。
- **post-fix 绿**：同一夹具 HEAD 全绿（全量 `3171 passed / 13 skipped`）。
- **反面包**：`PageQuery`（`*Query` 歧义后缀）不误伤、`SysParams`（`*Params`）修复后不误伤、正常路由组用例无回归。

## 五、存量采纳仓影响（已在 CHANGELOG 披露）

| 面 | 升级后 | 用户动作 |
|---|---|---|
| ① | `docs/guide/*` 进包（+12 文件 / +424KB）；不进装配面 | 从包目录读 |
| ② | `lock --update` 后不再转红「缺必填章节」（同日/隔日都成立） | 无；仍需写全全局 PRD |
| ③ | `apis` 行键变为完整路径 ⇒ diff 删旧行+加新行、语义列不继承 | 重跑 `--apply`、按 diff 核对、重填语义列 |
| ④ | `data-models` 掉请求载荷行；悬空 relation/enum 已清理 | 若 `seed:` 引用被排除实体则改用真实模型 |
