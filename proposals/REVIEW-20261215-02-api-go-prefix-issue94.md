# REVIEW-20261215-02 · issue #94 Go 路由组前缀解析（`adapters/api.py`）

- **评审对象**：GitHub issue #94「beta.10 api 适配器实测回归」的修复实现
- **评审方式**：fresh-context 独立评审者（`tech-proposal-reviewer`），只审不改
- **结论**：**修后通过** —— 上报的两个缺陷修法正确、证据可复现；评审抓出 3 条必修（C1 / M1 / M2）与 1 条应修（M4），已全部落地

## 一、上报缺陷与修法

| 缺陷 | 上报形态 | 修法 |
|---|---|---|
| A · 同名方法撞键 | `funcs.setdefault(name, ...)` 以纯函数名建表，17 个 handler 的同名 `RegisterRoutes` 只留第一个 ⇒ 其余以空 base 合成半截路径（121 条 / 0 条带前缀） | 定义表改按 `(接收者类型, 函数名)`；调用点按接收者类型归因；读不出类型 ⇒ 不猜 |
| B · 大生成包卡死 | 整包文本不排除生成文件、逐文件无缓存重算 ⇒ 4MB 级文件单次分析 15s 不返回、整次导出 7 分钟被人工终止 | 按目录只算一次；单文件 >1 MiB 不并入证据面；无注册点不触发分析；定义区间判定改二分 |

## 二、评审发现的必修项（均已落地）

### C1 [Critical] 可读类型被后续「读不出」的赋值覆盖

`resolve()` 先查 `types` 后查 `unreadable`：`u := &UserHandler{}` 之后再 `u = x.Pick()`（类型读不出），解析结果仍是 `UserHandler` ⇒ 给调用点套上错的前缀，产出**运行期根本不存在的完整路径**。这比漏报更糟，与 issue 批评的「把组内相对路径当完整路径发出去」同类。

**修法**：`unreadable` 判断提到 `types` 之前。

### M1 [Major] 读不出类型的调用点被静默丢弃

方法调用读不出接收者类型时直接 `continue`，既不 seed 也不记 `unresolved`。于是同名定义若还有另一个读得出的调用点，那个调用点单独把前缀定死，另一个挂载点**既不产出也不进 skipped** —— 真实端点无声消失，覆盖报告显示「无缺口」。

**修法**：`typ is None` 时对**所有**同名方法定义的每个组参数位置记 `unresolved`。

> 语义取舍：接口分派形态的包由「部分产出 + 部分 skipped」变为**整批 skipped**。更保守，但不会丢挂载点。

### M2 [Major] 包级 `var` 只扫拼包后第一个 `func` 之前

证据面是多文件 `"\n".join(sorted(...))`，只扫第一个 `func` 之前 ⇒ 只有字母序第一个文件的包级变量可见，其余文件里的包级接收者变量全被读成不可知（假 skipped）。实现宣称支持的「包级 `var` / `var (...)` 块」只在一个文件里偶然生效。

**修法**：`_go_package_sources` 给每个文件加分隔行，`_package()` 按文件各扫「它自己第一个顶层 `func` 之前」。

### M4 [Major] `def_headers` 的 `any()` 是二次方

定义数 × 调用点数。20k 生成定义 + 2000 个可归因调用点实测 5.95s（`any()` 独占约 5.3s）。单文件 1 MiB 上限只堵住了「一个大文件」，生成代码拆成多个 ~0.9 MiB 文件时同一二次方复发。

**修法**：定义区间按起点排序 + `bisect`。

## 三、登记后置（不在本批）

### M3 · 三类半截路径残留（既有问题，非本批引入）

评审实测确认，HEAD 与新代码同病：

1. 包级组变量：`var api = engine.Group("/api/v1")` 后函数内 `api.GET("/users")` ⇒ 产出 `/users`，**无 skipped**
2. 辅助函数造组：`api := mustGroup(r, "/api/v1")`（`GO_GROUP_ASSIGN_RE` 只认 `.Group(`）⇒ 同病
3. 泛型约束含 `]`：`func Register[T []string](g *gin.RouterGroup)` 定义进不了表 ⇒ 同病

**为什么不在本批**：需要「全包被 `.Group` 建出的变量名」与「函数作用域外的注册点」两套判据，与既有 `known`/`unknown` 传播模型不同层。草率兜底会误伤引擎根（`r.GET("/health")` 被误判不可知，已实测复现后回退）。

**登记**：`DEF-20261215-02`（owner `@维护者`，到期 2027-03-31，closeout `rehome`）。

## 四、未处理的小项（明确不做，理由如下）

| 项 | 判断 |
|---|---|
| m1 接收者泛型参数 ≥2 个时基类型取错 | 只影响 `func (h *Handler[K, V]) M(...)`，后果是诚实 skipped（不漏报不猜错）；与 M3 同批处理更省 |
| m2 `_go_return_types` 同行 `{` 启发式 | 后果是构造函数返回值读不出 ⇒ skipped（保守侧）；M3 批一并改 |
| m3 接收者变量不在 `param_types` | 同接收者委派被误杀，HEAD 同病；保守侧 |
| m4 用体积而非生成标记排除 | 体积阈值是兜底，生成标记优先更准；两者都改需先量误伤率 |
| m5 模块级缓存无 reset | 生产链路 `refresh_structure.py` 以子进程跑适配器，不会串味；同进程重复导出是潜在坑 |
| m6 `handle_hits` 不受 `base < 0` 约束 | 对 `http.HandleFunc` / 根 mux 正确；chi 风格组上的 `Handle` 是 pre-existing 问题 |
| m9 三个未使用正则 | `GO_GROUP_ANY_RE` / `GO_FUNC_START_RE` 留给 M3 批用；`GO_GROUP_PARAM_RE` 可删 |

## 五、验收证据

| 项 | 结果 |
|---|---|
| Red First | 8 条新测试在未修代码上全红（6 条断言红 + 2 条因新常量缺失） |
| 卡死复现 | 未修版对「2 MiB 生成文件 + 19 个 .go」20 秒不结束 |
| 修复后同一夹具 | 0.26 秒，34 项全带 `/api/v1`，0 条半截 |
| `tests/test_adapter_api.py` | 41 passed |
| `atlas_check --fast` | OK |
| `tests/test_install_selfcheck.py` | PASS |
| 空目录探针 | exit 0，装配副本与源包逐字节一致 |
| Python 3.9 | 导入与切分正常 |
| `tests/test_deferred_ledger.py` | 35 passed |
