# RFC-20261215-01 · 多仓接入四条残留修复（采纳方实测反馈）

- **状态**：草案（已落刀待评审；评审结论见 §6）——**未发版**
- **来源**：采纳方对 `v0.5.0-beta.8` 的实测反馈四条（2026-12-15），逐条复现后修复
- **前置**：`RFC-20261214-02`（#86 多仓接入批，已随 beta.8 发版）
- **日期**：2026-12-15 · **owner**：维护者
- **车道**：慢车道（`_support/`、`adapters/`、`shared/`）⇒ 强制单测 + 变异钉 + 独立评审 + 维护者拍板
- **需人工确认（`shared/global-rules.md` §7）**：改 `shared/solution.md`、`shared/stack-profile.md` 两份通用契约 ⇒ 维护者拍板后才发版

## §1 四条残留与取证

四条均由采纳方实测报告，作者逐条独立复现后修复。

### ① `docs/guide` 未随 npm 包分发

README 场景 E 与 `adopt` 交尾都指向 `docs/guide/solution.md`，但 `package.json` 的 `files` 白名单不含 `docs/`：

```text
files: [bin, extensions, shared, rings, apply, scripts, templates, adapters,
        validators, patches, agents, skills, _support, …, README.md, CHANGELOG.md, DESIGN.md]
docs 在内: False
```

后果：安装包里全盘找不到该文件，附三 问题 1/4/6 的正文（职责矩阵 / walkthrough / 需求路由）在本地读不到，只有读源仓才能看。

**修**：`files` 加 `docs/guide`（`docs/map` 是拍板私有的，不打包）。实跑 `npm pack --dry-run` 确认 `docs/guide/solution.md`（9.6kB）在内，总 243 文件。

### ② 全局骨架豁免在 `lock --update` 后失效

三态复现：

```text
态 1 骨架态              → WARN「仍是开户骨架」
态 2 填定义源、未重锁     → WARN「全局 prd.md 仍是开户骨架」
态 3 执行 lock --update  → FAIL「缺必填章节：一/二/三/四/六/七/八/九/十/十一」
```

而文档写的下一步**正是** `lock --update`。原因：`pending_prd_skeleton` 只在 `_locked_skeleton` 为真（锁里仍是骨架指纹）时才认全局骨架；首填重锁后指纹消失，豁免整体失效。

**修**：新增「锁已存在但定义源已变真实 PRD」分支，全局骨架独立判定，`name` / `date` 按「锁 → 清单 → 全局 front matter」取值。三态复验全 WARN。

### ③ api 跨函数组前缀不合成

```go
func Setup(r *gin.Engine) {
	api := r.Group("/api/v1")
	RegisterRoutes(api)
}
func RegisterRoutes(g *gin.RouterGroup) {
	g.GET("/tasks", h)
	addon := g.Group("/addon")
	addon.GET("/query", h)
}
```

实测产出 `/tasks`、`/addon/query`（半截路径），`api_coverage.skipped=[]` —— 前缀不可知却没被拦住。采纳方现场：129 条端点、0 条带前缀。

**修**：追一层调用点继承——全部调用点前缀一致才继承，否则不可知；组类型参数无任何调用点 ⇒ 不可知、不产出；base 不可知时派生变量一并不可知；**函数定义本身不再被当成调用点**（否则形参名会盖掉真实调用点的已知前缀）。复验产出 `/api/v1/tasks`、`/api/v1/addon/query`，skipped 清零。

### ④ models TS 侧未过滤请求 DTO

采纳方现场：collector 的 304 行里 123 行、prometheus 的 481 行全部来自 `web/src` 的 TS interface（`CreatePipelineRequest` 等），被当成数据表 ⇒ 两个前端仓混入 DTO、不得接线，而 `models_coverage` 零记录。

**修**：interface 名带明确载荷后缀（`Request` / `Response` / `Payload` / `Params` / `Dto` / `Command` / `Input` / `Output` / `Body`）⇒ 排除并进 `models_coverage.skipped`；带明确模型后缀（`Entity` / `Model` / `Record` / `Row` / `Document` / `Schema`）⇒ 收；其余普通 interface 照收。

**刻意不含 `Query` / `View` / `State` / `Config`**——`PageQuery` 这类既是载荷名也是真查询模型，误伤比漏收更糟。这一条是既有测试 `test_ts_interface_fields_enums_and_inheritance` 咬出来的（首版把 `Query` 写进 DTO 后缀，`PageQuery` 被误排）。

## §2 改动面

| 文件 | 改动 |
|---|---|
| `package.json` | `files` 加 `docs/guide` |
| `_support/solution.py` | `pending_prd_skeleton` 新增「锁在、定义源已真实」分支 |
| `adapters/api.py` | `_go_group_params` / `_derive_scope` / `_go_group_prefixes` 重写 + `GO_CALL_RE` + 定义 span 排除 |
| `adapters/models.py` | `_ts_is_persist_model` + main 的 TS 段过滤与缺口登记 |
| `shared/solution.md` | 补「全局骨架豁免跨越 `lock --update`」 |
| `shared/stack-profile.md` | 补「跨函数传参追一层」与「TS 侧持久化证据」 |
| `docs/map/*` | 行号锚随改动刷新（保活门会先红） |
| `CHANGELOG.md` | `[Unreleased]` 单段记四条 |
| `duty-review/bugs.md` | 本轮处置入账 |
| 测试 | 新增 5 条（见 §3） |

## §3 测试防线

| 测试 | 钉什么 | 修前是否红 |
|---|---|---|
| `test_docs_guide_ships_in_npm_package` | `files` 含 `docs/guide` 且 `solution.md` 存在 | 是（白名单缺项） |
| `test_global_skeleton_exemption_survives_lock_update` | 三态（骨架 / 未重锁 / 重锁后）全 WARN | 是（态 3 转 FAIL） |
| `test_go_cross_function_group_param_inherits_prefix` | `RegisterRoutes(api)` 继承 `/api/v1` | 是（产出半截路径） |
| `test_go_group_param_without_any_call_site_is_skipped_not_half_path` | 无调用点 ⇒ skipped 不产出 | 是（产出半截路径） |
| `test_ts_request_dto_is_excluded_and_reported` | `*Request` 排除并点名；`*Query` 不误伤 | 是（DTO 当表） |

## §4 存量采纳仓影响（升级须知）

| 面 | 会发生什么 | 用户要做什么 |
|---|---|---|
| ① 包内容 | `atlas update` 后多出 `docs/guide/*.md` | 无（新增文件，不覆盖既有内容） |
| ② 骨架豁免 | 原本在 `lock --update` 后转红「缺必填章节」的父仓，转为 WARN | 无；仍需按模板写全全局 PRD |
| ③ 组前缀 | 重跑 `refresh_structure --apply` 后 `apis` 事实表**行键变化**（组内相对路径 → 完整路径），diff 显示为删旧行 + 加新行 | 按 diff 核对；这是修正而非回归 |
| ④ TS DTO | `data-models` 事实表**掉行**（请求载荷不再是表） | 若既有 E2E 的 `seed:` 引用了被排除的实体，会翻红——那实体本来就不是表，需改用真实模型 |

## §5 明确不做

1. **跨文件**的组参数继承。当前只追同文件调用点；跨文件一律落 skipped（安全，不产半截路径）。
2. 递归 / 互调的函数链。追一层即止，不追多层；拿不到就 skipped。
3. TS 的 `*Query` / `*View` / `*State` / `*Config` 归类。歧义后缀一律照收，等真实样本再定。

## §6 评审

见 `REVIEW-20261215-01-residual-fixes.md`（两路独立评审；**发版前置**）。
