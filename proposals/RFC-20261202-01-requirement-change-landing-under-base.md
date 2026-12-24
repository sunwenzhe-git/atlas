# RFC-20261202-01：需求变更落点下沉到所属需求目录

> 版本：v0.3 · 2026-12-02（五条口径定稿版；v0.1 底稿保持不动）
> 状态：草案（五条口径已定稿；批 0 契约文档执行中；待并行双评；属 `global-rules.md` §7 第四条「跨项目通用契约变更」，落刀前须人工确认）
> 关联 issue：[#83 需求变更落点应归属 base 需求的 changes/](https://github.com/sunwenzhe-git/atlas/issues/83)（2026-12-02 拉取正文，comments = 0）
> 关联：`RFC-20261128-01`（需求变更包）、`RFC-20261124-01`（三类需求增量）、`RFC-20261122-03`（需求落点）
> 范围：需求变更与缺陷两类增量节点都下沉到 base 需求目录；`changes/<CHG-id>/` 与 `bugs/<BUG-id>/` 并列，共用同一套台账白名单、解析、谱系与状态机判据。
> 后注（2026-12-24，issue #119）：落点归属（`changes/` / `bugs/` 下沉）仍有效；本文「base 不可变 / `increment_never_mutates_base` / 谱系并集充当当前需求」口径已被维护者底线取代——base 的 `requirement.md`+`items.md` 是需求唯一最新事实，需求变更收口时并入 base（见 `shared/gates.md` 的 `merge_change_into_base` 行；M282 改归该门）。
> 底稿：`/Users/sunwenzhe/Desktop/百炼/v3/docs/design/20261202-atlas需求变更落点模型-RFC.md`（v0.1，未修改、未删除）

## 0. 校准备注（接稿记录）

### 0.1 复制边界

- 本文件由上述 v0.1 底稿接稿而来；底稿原文件保持只读，未修改、未删除。
- 底稿中所有 `file:///Users/sunwenzhe/Desktop/百炼/v3/.atlas/...` 链接已逐条改为 atlas 源包路径 `file:///Users/sunwenzhe/Desktop/atlas/...`，行号按源包重新核对。
- 底稿的决策、取舍、四批实施、回滚方案、5 个口径在 v0.2 保留，v0.3 全部定稿；v0.2 只做路径/行号/机制校准，并补齐字段级 schema、M 编号与缺失工具链落点。
- v0.3 按用户五条定稿重写：①CHG-id 定形；②缺陷同步下沉（范围扩大，原「缺陷不动」表述全部废止）；③存量永久 WARN、不搬迁、不设截止期；④`_index.md` 新增「父需求」列；⑤候选态 base 不允许挂变更/缺陷。受影响章节见文末变更记录。

### 0.2 副本与源包差异核对

核对对象：底稿引用的 14 个文件（`shared/layout.md`、`shared/single-source.md`、`shared/gates.md`、`rings/prd/reference.md`、`_support/bug_backflow.py`、`_support/bug_record.py`、`_support/workflow_plan.py`、`_support/workflow_verify.py`、`_support/workflow_finish.py`、`_support/fact_writeback.py`、`validators/validate_bug_ledger.py`、`scripts/atlas_bug.py`、`scripts/atlas_check.py`、`templates/bug/record.schema.json`）。

核对结果：

- 两侧 `package.json` 版本均为 `0.4.0-beta.23`。
- `diff -q` 逐文件比对：**14/14 完全相同，diff_files = 0**。
- 结论：**副本与源包不存在实现差异**；底稿里「对不上」的部分是底稿自身的行号区间偏差或把「拟新增机制」写成了既有机制，不是安装副本漂移。逐条列在 §0.3 / §0.4。

### 0.3 行号/路径更正表（底稿 → 源包）

| # | 底稿引用 | 源包实际 | 更正说明 |
|---|---|---|---|
| P1 | `bug_record.py#L27-L43`（`REPORT_PATH_CHOICES`） | [`bug_record.py#L27-L37`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_record.py#L27-L37) | `L27-L37` 是 `REPORT_PATH_CHOICES`；`L39-L55` 是 `TOP_KEYS`。拆开引用。 |
| P2 | `workflow_plan.py#L424-L492`（`write_requirements_index`） | [`workflow_plan.py#L424-L521`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L424-L521) | 函数延伸到 `L521`，底稿少了尾部。 |
| P3 | `workflow_verify.py#L199-L330`（`requirement_root_findings`） | [`workflow_verify.py#L194-L381`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_verify.py#L194-L381) | 函数从 `L194` 开始、到 `L381` 结束。 |
| P4 | `shared/single-source.md#L57-L60` | [`single-source.md#L56-L61`](file:///Users/sunwenzhe/Desktop/atlas/shared/single-source.md#L56-L61) | 约束区完整段落边界。 |
| P5 | `rings/prd/reference.md#L506-L519` | [`reference.md#L506-L521`](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L506-L521) | §12.1 表格结束在 `L521`。 |
| P6 | `_support/fact_writeback.py#L359-L360` | [`fact_writeback.py#L359-L360`](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L359-L360) | 正确；`L359-L385` 是 attempt 函数组，二处都保留。 |
| P7 | `scripts/atlas_bug.py#L154-L210` | [`atlas_bug.py#L154-L210`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L154-L210) | 正确。 |

其余底稿行号（`layout.md#L38/L73`、`single-source.md#L11/L12`、`reference.md#L513/L517/L519/L526/L553/L538-L543/L576-L586/L596/L531-L536`、`gates.md#L64`、`bug_backflow.py#L130-L179/L111-L127/L80-L85`、`bug_record.py#L237-L249`、`validate_bug_ledger.py#L109-L137/L140-L252`、`workflow_plan.py#L546-L575/L641-L663/L666-L675`、`workflow_finish.py#L943-L986`）逐条核对**一致**，无需改。

### 0.4 机制存在性与替代落点

| 底稿提到的机制 | 源包状态 | 校准结论 / 替代落点 |
|---|---|---|
| `bootstrap_defect` | **存在**，[`bug_backflow.py#L130-L179`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L130-L179)，签名 `(root, slug, related, report_text, stage, kind="缺陷")` | 语义改为「按 kind 下沉」：需求变更建 `<base>/changes/<CHG-id>/`，缺陷建 `<base>/bugs/<BUG-id>/`；不再新建同级。可保留函数名以减小调用面，或拆出 `bootstrap_increment(root, node_id, related, ...)`；两种都属新增/改签名，落点同文件。 |
| `resolve_defect_root` | **存在**，[`bug_backflow.py#L80-L85`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L80-L85)，只收 slug | 需扩为「限定节点路径（`changes/` 或 `bugs/`）→ 顶层 legacy slug → 裸 CHG-id/BUG-id 全仓唯一搜索」；调用点 [`atlas_bug.py#L178`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L178)、[`atlas_bug.py#L186`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L186)、[`bug_backflow.py#L791`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L791)。后两处当前用 `Path(...).name`，嵌套路径会丢 base，必须一起改。 |
| `REPORT_PATH_CHOICES` | **存在**，[`bug_record.py#L27-L37`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_record.py#L27-L37) | 报告相对节点根解析即可：变更节点仍是 `work/变更请求.md` / `变更请求.md`，缺陷节点仍是 `work/缺陷报告.md` / `缺陷报告.md`；**取值与相对路径都不变**，只改 `req_root` 解析。 |
| `validate_bug_ledger` 嵌套判据 | **存在**，[`validate_bug_ledger.py#L109-L137`](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L109-L137)（`_nested_ledgers`）、[`L140-L252`](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L140-L252)（`validate`） | 改为节点根白名单：`<base>/record.json`、`<base>/changes/<CHG-id>/record.json`、`<base>/bugs/<BUG-id>/record.json`；`record_paths`（[`L182-L186`](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L182-L186)）增加 `changes/` 与 `bugs/` 的 active/archive 两级 glob。 |
| `workflow_plan` 解析/索引 | **存在**，[`_valid_requirement_dir` L546-L575](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L546-L575)、[`resolve_requirement_root` L641-L663](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L641-L663)、[`logical_requirement_root_ref` L666-L675](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L666-L675)、[`write_requirements_index` L424-L521](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L424-L521) | 底稿已列；补一行 `REQUIREMENT_RELATED_RE`（[`L185-L186`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L185-L186)）与 `_requirement_item_exists`（[`L524`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L524)）需支持节点路径与谱系并集。 |
| `workflow_verify.requirement_root_findings` | **存在**，[`L194-L381`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_verify.py#L194-L381) | 底稿已列；补 `read_requirement_status`（[`L77`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_verify.py#L77)）对嵌套节点无额外假设，解析层改完即可。 |
| `workflow_finish` 变更硬门 | **存在**，[`L943-L986`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L943-L986) | 底稿已列；真正的 `.name` 丢 base 点在 `bug_backflow.validate_backflow` [`L786-L810`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L786-L810)（`L791`），补进 §9。 |
| `fact_writeback` attempt 台账 | **存在**，[`_attempts_path` L359-L360](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L359-L360)、attempt 函数组 [`L359-L385`](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L359-L385)；archive 判定 [`L1014-L1040`](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L1014-L1040) | 底稿已列；补 archive 判定函数 `_requirements_base_safe` 的准确行号。 |
| `templates/bug/record.schema.json` | **存在**，`schema_version` const 1（[`L25`](file:///Users/sunwenzhe/Desktop/atlas/templates/bug/record.schema.json#L25)），`id` pattern [`L26`](file:///Users/sunwenzhe/Desktop/atlas/templates/bug/record.schema.json#L26)，`report.path` enum [`L38-L41`](file:///Users/sunwenzhe/Desktop/atlas/templates/bug/record.schema.json#L38-L41) | 底稿「schema 不变」成立：`validate_record` [`L237-L249`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_record.py#L237-L249) 的 `id == requirement_root.name`、报告路径枚举、`dedupe_key` 均可沿用。 |
| `validate_change_lineage.py`（v0.2 命名） | **不存在**，属新增校验器 | v0.3 定稿改名为 **`validators/validate_increment_lineage.py`**：它同时校验 `changes/<CHG-id>/` 与 `bugs/<BUG-id>/`，保留 `change` 名会持续误导。因尚未实现，改名零迁移成本；取舍见 §7.1。注册 [`atlas_check.py#L54-L77`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L54-L77) 的 `VALIDATORS`（当前 21 项 → 22）。 |
| `atlas change inventory --legacy` | **不存在**，属新增只读命令 | 落点：`scripts/atlas_bug.py` `main()` 的 `choices`（[`L443`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L443)）加 `"inventory"`；`run()` 的 `action == "list"` 分支（[`L159-L174`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L159-L174)）旁加 `inventory` 分支；清单同时覆盖旧顶层需求变更与旧顶层缺陷；`scripts/atlas_change.py` 已复用 `bug_main(default_kind="需求变更")`，无需另建入口。 |
| `atlas change list --target` | **部分存在**：`--target` 在 [`L456`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L456)，`list` 分支在 [`L159-L174`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L159-L174) | 但 `_scan_records`（[`L136-L151`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L136-L151)）只扫顶层/归档两级，`changes/` 与 `bugs/` 下的嵌套节点都不会出现在 `list` 与 dedupe 扫描里；必须补两套 glob。 |
| `change_never_mutates_base` | **不存在**，底稿定义的是流程门（写集断言） | v0.3 扩为 **`increment_never_mutates_base`**：bootstrap / change / finish 三个写入口对 `changes/` 与 `bugs/` 节点的写集都不含 base 路径；落点 `tests/test_bug_workflow_integration.py` 的写集断言 + §7.1 流程门登记。 |

### 0.5 M 编号对齐

- 全仓现有最高 M 编号 = **M275**（`shared/gates.md` 现有行内引用，`M252`、`M254` 是该行已用的旧钉）。
- v0.2 已把底稿的 `M-new-1…7` 重编号为 **M276…M282**（变更单侧）。
- v0.3 缺陷同步下沉后，M276-M282 的判据同时适用于 `changes/` 与 `bugs/`；新增缺陷专属取证 **M283…M289**，接在 M276 之后，登记位置与测试落点见 §7.2。

---

## 1. 一句话

需求变更与缺陷都不再新建同级需求节点，而是落在所属需求目录内：变更进 `changes/<CHG-id>/`，缺陷进 `bugs/<BUG-id>/`；base 节点保持唯一且不被改写，两类增量共用同一套台账、解析、谱系与状态机判据。

## 2. 背景与不变量（冲突已由上一轮评审确认，本文不重新论证）

用户目标只有一条：**事实文档只能有一份**。增量如果另起一个同级 `<slug>/`，同一个需求就出现两份可被当作「当前事实」的确认稿，读者必须自己判断哪份有效。因此变更与缺陷都必须挂在所属需求之下。

本 RFC 不改变的既有约束（作为设计边界）：

- 需求条目落点保持扁平、不按域嵌套（`RFC-20261128-01`）。
- `items.md` 的原文逐字转录、限定语保留、行数 = 声明总数（#71 口径，[reference.md#L513](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L513)）。
- 需求变更与缺陷都必须用 `**关联需求**：<slug>#R-NN` 指向既有需求，基线状态须为已确认/已拆/已收口（[reference.md#L526-L527](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L526-L527)）。
- 机器台账的 schema 只有一处 = [templates/bug/record.schema.json](file:///Users/sunwenzhe/Desktop/atlas/templates/bug/record.schema.json)。

## 3. 决策摘要

> 以下「增量节点」= 需求变更节点 + 缺陷节点；两类的落点、台账、解析、谱系、状态机判据同构。

| # | 硬冲突 | 决策 | 一句话代价 |
|---|---|---|---|
| 1 | 落点模型写死「新建同级落点」 | 增量节点改为 `<base>/changes/<CHG-id>/` 与 `<base>/bugs/<BUG-id>/`；base 不可变 | 解析器从一层变两层；归档要按整谱系搬 |
| 2 | `items.md` 逐字转录、行数=总数、不可改写旧行 | 不引入 append/旧行哈希；**每个节点一份 `items.md`**（base 冻结、增量节点写自己的 delta） | 条目索引要按谱系并集；ID 必须全谱系唯一 |
| 3 | `record.json` 判据「落点根一份、嵌套即 FAIL」 | 选**每增量节点一份台账**，把判据改成路径白名单（不改 schema、不升版本） | 校验器要认三种合法台账位置；`changes/`、`bugs/` 下各多一层遍历 |
| 4 | `changes/` 与 `bugs/` 同时是「来源材料子目录」和「节点容器」 | 保留两个名字，**只给节点用**；来源材料统一 `work/` | 旧来源目录降级为 WARN 存量，需人工搬 |
| 5 | 已收口后再加增量，状态机「说谎」 | base 状态只表达 base 自身；谱系收口=派生量；增量节点自带状态 | 所有收口/验收提示必须按谱系计算，不能再只看 base 状态行 |
| 6 | 工具链固定同级新建、按 slug 解析、只认固定报告路径、finish 硬门 | 逐点列改动与兼容策略（§9） | 两层解析与兼容分支需要新增正反测试 |
| 7 | **缺陷同级落点未纳入**（v0.3 范围扩大） | 缺陷与变更同步下沉：`bugs/<BUG-id>/`，共用台账/解析/谱系/状态机 | 回滚范围变大；旧顶层缺陷与旧顶层变更混在同一张 WARN 清单里，需要类型区分 |

## 4. 目标落点模型

### 4.1 目录树

```text
<assets_root>/requirements/
├── _index.md                              # 派生导航视图（非真相源）
├── <base-slug>/                           # 初始需求：唯一权威节点
│   ├── requirement.md                     # **类型**：初始需求；状态行
│   ├── items.md                           # 原文逐字转录（行数 = 声明总数）
│   ├── work/                              # 来源材料（原需求 PDF 全文等）
│   ├── changes/                           # 只放需求变更节点
│   │   ├── CHG-20261202-01/
│   │   │   ├── requirement.md             # **类型**：需求变更；**关联需求**：<base>#R-NN
│   │   │   ├── items.md                   # 本次新增条目的逐字 delta（行数 = 声明总数）
│   │   │   ├── work/变更请求.md
│   │   │   ├── record.json                # 该变更的回推台账（schema v1 不变）
│   │   │   └── apply-attempts.jsonl       # 该变更的事实写回 attempt 台账
│   │   └── CHG-20261202-02/
│   └── bugs/                              # 只放缺陷节点
│       ├── BUG-20261202-01/
│       │   ├── requirement.md             # **类型**：缺陷；**关联需求**：<base>#R-NN
│       │   ├── items.md                   # 缺陷引用的行为条款（逐字，行数 = 声明总数）
│       │   ├── work/缺陷报告.md
│       │   ├── record.json                # 该缺陷的回推台账（schema v1 不变）
│       │   └── apply-attempts.jsonl
│       └── BUG-20261202-02/
└── archive/<YYYY-MM>/<base-slug>/         # 整谱系归档（含 changes/ 与 bugs/）
```

### 4.2 节点种类与身份

| 节点 | 物理位置 | 类型 | 台账 |
|---|---|---|---|
| 初始需求 | `requirements/<base-slug>/` | 初始需求（缺省） | 无（除非 base 自身是旧顶层变更/缺陷） |
| 需求变更 | `requirements/<base-slug>/changes/<CHG-id>/` | 需求变更 | 必须有 `record.json` |
| 缺陷 | `requirements/<base-slug>/bugs/<BUG-id>/` | 缺陷 | 必须有 `record.json` |

- **CHG-id 形态**：`CHG-<YYYYMMDD>-<NN>`，满足现有 slug 正则 `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`（[`workflow_plan.py#L550`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L550)）；`NN` 在**同一 base 内、同一天**从 `01` 递增，永不复用（同一 base 归档后整目录搬走，不会与活跃重名）。
- **BUG-id 形态**：`BUG-<YYYYMMDD>-<NN>`，同样满足 slug 正则；`NN` 在同一 base 内、同一天从 `01` 递增，永不复用。`CHG-*` 与 `BUG-*` 是两个独立命名空间，同日序号互不占用。
- **`record.id` = 目录名 = CHG-id 或 BUG-id**，沿用 [`validate_record`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_record.py#L237-L249) 的 `id == requirement_root.name` 判据，无需改 schema（`schema_version` 仍为 1，[`record.schema.json#L25`](file:///Users/sunwenzhe/Desktop/atlas/templates/bug/record.schema.json#L25)）。
- **逻辑引用**：`<assets_root>/requirements/<base-slug>/changes/<CHG-id>` 或 `<assets_root>/requirements/<base-slug>/bugs/<BUG-id>`；任务卡 `task.json.requirement_root` 存这一形态，base 归档后仍可按同一形态唯一回落。
- **限定引用**：`<base-slug>/changes/<CHG-id>` 或 `<base-slug>/bugs/<BUG-id>`；命令行 `--unit` 也接受裸 `<CHG-id>` / `<BUG-id>`，但只在全仓唯一时才解析成功，多命中直接报错并提示限定写法。默认文档与帮助文案要求限定写法，裸 ID 只作为兼容捷径。

### 4.3 schema 定义

**A. 增量节点 `requirement.md`**（首部字段与 base 同族；变更/缺陷同构，仅 `**类型**` 与节点编号不同）

```markdown
# 需求变更 CHG-20261202-01 / 缺陷 BUG-20261202-01 — <标题>

**类型**：需求变更 | 缺陷
**状态**：候选
**关联需求**：<base-slug>#R-07
**基线需求状态**：已收口        # 创建时快照，之后只读
**primary_domain**：<域 slug>
**affected_domains**：<域 slug>、<域 slug>
**affects_global_fact**：否
**fact_snapshot**：<域> → <事实路径> / <commit 或快照位置> / <sha256>

<!-- 正文沿用 §12.6 九节结构，必须含「按域变更 delta」表 -->
```

- 缺陷节点复用同一首部字段；`**类型**：缺陷`，`**关联需求**` 指向既有行为条款；`work/缺陷报告.md` 是证据面，`items.md` 引用权威行为条款（[reference.md#L527](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L527)）。
- `**基线需求状态**` 必须 ∈ {已确认, 已拆, 已收口}；候选态 base 不得挂变更或缺陷（§13 定稿第 5 条）。

**B. 增量节点 `items.md`**（本次新增/引用条目的逐字 delta）

```markdown
# 落点条目表 — CHG-20261202-01 / BUG-20261202-01

| ID | 页码 | 章节 | 原文（逐字） |
|---|---|---|---|
| R-11 | 变更请求 §2 / 缺陷报告 §2 | 目标行为 | <原文逐字，限定语保留> |

条目总数：1
页码分布：变更请求 §2（1）
条目来源：CHG-20261202-01（基线 <base-slug>）
```

- 行数必须等于 `条目总数`；本次增量不新增条目时写 `条目总数：0（本条变更/缺陷不新增条目）`，表格保留表头。
- `ID` 必须在**谱系内**唯一（base + 全部变更节点 + 全部缺陷节点的并集）；建议沿 base 编号续排（base 到 `R-10` 则从 `R-11` 起）。
- 缺陷节点通常不新增原文条目，而是引用既有行为条款；`items.md` 仍保留逐字转录，`条目总数：0（缺陷复用既有行为条款）` 合法。
- 不写旧行、不写旧行哈希（本方案从不 append 到 base 的 `items.md`）。

**C. `record.json`**（schema **不变**，仍为 v1；变更/缺陷共用）

- 位置：`<base>/changes/<CHG-id>/record.json` 或 `<base>/bugs/<BUG-id>/record.json`；`record.id` = 目录名（CHG-id / BUG-id）。
- `report.path` 相对**节点根**解析：变更节点仍是 `work/变更请求.md` / `变更请求.md`；缺陷节点仍是 `work/缺陷报告.md` / `缺陷报告.md`。
- `dedupe_key` 形态不变：变更 `需求变更:work/变更请求.md:<base>#R-NN:<报告 sha256>`；缺陷 `缺陷:work/缺陷报告.md:<base>#R-NN:<报告 sha256>`。同一 base 下逐字相同的报告会被判重复，这是期望行为。
- 不新增 `base_requirement` 等字段：base 由物理路径派生，避免 schema 升版与回滚成本。
- `history` 事件集（`bootstrap / analysis / decision_applied / validated / linked`）不变。
- 字段级定义（v1，沿用 [record.schema.json](file:///Users/sunwenzhe/Desktop/atlas/templates/bug/record.schema.json)，**不新增字段**）：

| 字段 | 类型 | 必填 | 语义 / 约束 |
|---|---|---|---|
| `schema_version` | integer | 是 | 固定 `1`（v1 不升版） |
| `id` | string | 是 | `CHG-id` 或 `BUG-id`；`^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`；必须等于节点目录名 |
| `dedupe_key` | string | 是 | 变更 `需求变更:<report_path>:<base>#R-NN:<sha>`；缺陷 `缺陷:<report_path>:<base>#R-NN:<sha>`；全局唯一 |
| `backflow_status` | enum | 是 | `pending / needs_decision / ready / applied / not_applicable` |
| `stage` | enum | 是 | `prod / integration / test` |
| `report` | object | 是 | `{path, sha256}`；变更 `work/变更请求.md` / `变更请求.md`；缺陷 `work/缺陷报告.md` / `缺陷报告.md`；相对节点根 |
| `root_cause` | string | 是（ready/applied） | 变更原因 / 缺陷根因；非空 |
| `impact` | array | 是 | 元素 `{id, conflict_id, kind, target, evidence, action}`；`kind ∈ prd/ac/e2e/spec` |
| `conflicts` | array | 是 | 元素 `{id, path, old, new, reason, status}`；`ready/applied` 时全部 `resolved` |
| `documents` | array | 是 | 回推文档前后哈希；`ready/applied` 时非空 |
| `decisions` | array | 是 | 签字决策；绑定节点 |
| `history` | array | 是 | append-only；`seq` 从 1 起；事件闭集 `bootstrap/analysis/decision_applied/validated/linked` |
| `source` | object | 是 | `{mode, base, head, implementation_files[], sha256}`；实现 diff 快照 |
| `links` | object | 是 | `{commits[], pull_requests[]}` |
| `content_sha256` | string | 是 | 记录自身内容 sha256 |

**D. `apply-attempts.jsonl`**

- 位置：增量节点根（变更或缺陷）；行 schema 沿用 [`fact_writeback`](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L359-L385) 现有字段（`attempt_id`、`requirement`、`domain`、`target_fact_hash`、`delta_hash` 等），**不改字段、不升版本**，只改落点根。

**E. `_index.md`**（派生视图）

- 每个节点一行；新增「父需求」列：base 行填 `—`，需求变更行与缺陷行都填 base slug。
- 变更节点与缺陷节点各占一行，`类型` 列区分 `需求变更 / 缺陷`；谱系收口只在派生区展示（`base_status` / `open_changes` / `open_bugs` / `lineage_status`），不写回任何 `requirement.md`。
- **下游按列解析这张表的地方**（改契约时一并处理）：
  - 生成器本身：[`workflow_plan.write_requirements_index` L424-L521](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L424-L521)（表头、列宽、行模板）。
  - 标记对完整性检查：同文件 [`L512`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L512)（不按列解析，但依赖表形与标记对；加列后需同步断言）。
  - 契约描述：[reference.md#L521](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L521)（`_index.md` 列语义）、[single-source.md#L11](file:///Users/sunwenzhe/Desktop/atlas/shared/single-source.md#L11)。
  - 人工/外部消费者：`docs/map/cli.md:19`、`DESIGN.md:679` 及任何按 `|` 切列的浏览脚本；源包内**无机器读者**（`RFC-20261129-02` m3 已判「零机器读者」），但外部脚本可能按列解析，改列须在 CHANGELOG 写明并保持旧列顺序前移、新列追加在末尾。
- **兼容策略**：新列追加在表格末尾，不移动已有列；旧消费者按列序号读取的保持可用；同步更新 `workflow_plan.py` docstring 与生成产物头部说明。

**F. 按域变更 delta 表**（增量节点 `requirement.md` 正文，沿用 §12.6，字段级定义；变更/缺陷共用）

| 列 | 类型 | 必填 | 语义 / 约束 |
|---|---|---|---|
| `操作` | enum | 是 | `add / modify / retire` |
| `目标类型` | enum | 是 | `FN / RULE / AC / COPY` |
| `目标 ID` | string | 是 | 产品内唯一；`add` 不得已存在；`modify/retire` 必须已存在 |
| `变更前` | string | 条件 | `add` 为空；`modify/retire` 非空，须与当前事实文本（规范化后）匹配 |
| `变更后` | string | 条件 | `retire` 为空；`add/modify` 非空 |

- 同一增量节点内 `(目标类型, 目标 ID)` 不得重复；跨节点可对同一目标按时间顺序 `modify`。
- `归属` 仍由 §12.6 的 `owner_requirement` 表达；`add` 的 owner 必须是本增量节点，`modify/retire` 必须等于既有 owner（不静默转移）。
- 缺陷节点通常只使用 `modify`（修复既有行为）；若缺陷暴露新增行为，才允许 `add`，并在 `work/缺陷报告.md` 说明为什么不是需求变更。
- 本表只登记**本次增量**的 delta；base 的 delta 不回填、不改写。

### 4.4 `changes/` 与 `bugs/` 的双义消歧

`changes/` 只承担「需求变更节点容器」一个语义，`bugs/` 只承担「缺陷节点容器」一个语义：

- `changes/<项>/requirement.md` 存在且类型=需求变更 ⇒ 变更节点（不是来源材料）。
- `bugs/<项>/requirement.md` 存在且类型=缺陷 ⇒ 缺陷节点（不是来源材料）。
- `changes/` 或 `bugs/` 下直接放文件、或放没有 `requirement.md` 的子目录 ⇒ **旧语义**（来源材料）⇒ WARN，提示搬进 `work/变更材料/`（变更）或 `work/缺陷材料/`（缺陷）。
- `requirements/<slug>/changes` 或 `requirements/<slug>/bugs` 是指向其它位置的 symlink ⇒ FAIL。
- 目录名必须分别匹配 `CHG-YYYYMMDD-NN` / `BUG-YYYYMMDD-NN`；类型与目录名不匹配 ⇒ FAIL（防止把变更塞进 `bugs/` 或反之）。

## 5. 契约条文逐条改法

> 下面是「现状原文 → 建议条文」。行号按 atlas 源包当前文件（2026-12-02 工作树）。

### 5.1 [layout.md](file:///Users/sunwenzhe/Desktop/atlas/shared/layout.md)

**现状**（§1 需求条目段，[L38](file:///Users/sunwenzhe/Desktop/atlas/shared/layout.md#L38)）：

> …机器台账只允许落点根一份 `record.json`（任意嵌套 FAIL），`bugs/`、`changes/` 可作来源材料子目录、不按目录名判落点…

**改为**：

> …初始需求节点 = `<base-slug>/`；需求变更节点 = `<base-slug>/changes/<CHG-id>/`，缺陷节点 = `<base-slug>/bugs/<BUG-id>/`（各自有自己的 `requirement.md`、`items.md`、`work/`、`record.json`）。机器台账只允许三种位置：①`<base-slug>/record.json`（仅当 base 自身类型为旧顶层变更/缺陷）；②`<base-slug>/changes/<CHG-id>/record.json`；③`<base-slug>/bugs/<BUG-id>/record.json`；其它任意嵌套一律 FAIL。`changes/`、`bugs/` **专用于节点，不再作为来源材料子目录**；来源材料一律进 `work/`。两类节点的 `iter/queries` 见 [reference.md](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md) §12.10。

**同时改**（§2 布局树，[L73](file:///Users/sunwenzhe/Desktop/atlas/shared/layout.md#L73)）把 `requirements/` 一行展开为：

```text
├── requirements/                 # 扁平 <base-slug>/；变更下沉 changes/<CHG-id>/，缺陷下沉 bugs/<BUG-id>/
```

### 5.2 [single-source.md](file:///Users/sunwenzhe/Desktop/atlas/shared/single-source.md)

**现状**（§1 需求条目行，[L11](file:///Users/sunwenzhe/Desktop/atlas/shared/single-source.md#L11)）：`<assets_root>/requirements/<需求slug>/` 同时承载三类节点，`changes/` 可作来源材料。

**改为**（要点，保留原有 RFC 标注）：

> 需求增量权威落点两段式：**初始需求节点** 在 `<assets_root>/requirements/<slug>/`；**需求变更节点** 在 `<assets_root>/requirements/<base-slug>/changes/<CHG-id>/`，**缺陷节点** 在 `<assets_root>/requirements/<base-slug>/bugs/<BUG-id>/`。每个节点四件套：`requirement.md` + `items.md`（该节点自己的逐字转录，行数 = 声明总数）+ 可选 `work/` + 台账（变更/缺陷节点必有 `record.json`）。台账白名单与 `changes/`、`bugs/` 保留语义见 [layout.md](file:///Users/sunwenzhe/Desktop/atlas/shared/layout.md) §1。**状态行只表达单节点生命周期，不表达谱系收口**；谱系收口 = base 与全部变更节点、缺陷节点均「已收口」，为派生量，不落文件。

**同时改**（§1 回推/审计行，[L12](file:///Users/sunwenzhe/Desktop/atlas/shared/single-source.md#L12)）：

> canonical 根 = **节点根**：初始节点为 `requirements/<slug>/record.json`（仅旧顶层变更/缺陷），需求变更为 `requirements/<base>/changes/<CHG-id>/record.json`，缺陷为 `requirements/<base>/bugs/<BUG-id>/record.json`。

**同时改**（§2 落点模式，[L56-L61](file:///Users/sunwenzhe/Desktop/atlas/shared/single-source.md#L56-L61)）：把「条目正文只此一份 = 落点 `items.md`」限定为**该节点自己的 `items.md`**；跨卡领取与覆盖对账按**谱系条目并集**计算（base + 该 base 下全部变更节点 + 全部缺陷节点）。

### 5.3 [reference.md](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md)

1. **§12.1 落点与四件套**（[L506-L521](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L506-L521)）
   - 在表格中新增两行：「`changes/<CHG-id>/`」= 变更节点四件套；「`bugs/<BUG-id>/`」= 缺陷节点四件套；两条语义都是确认门产物，`**关联需求**` 必填。
   - `items.md` 行（[L513](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L513)）的作用域从「一个需求」收窄为「一个节点」：**每个节点一份自己的 `items.md`**，行数仍 = 该文件声明总数；base 的 `items.md` 冻结后不追加、不改写。跨节点条目检索按谱系并集。
   - `record.json` 行（[L517](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L517)）改为：**每个增量节点根一份**（`changes/<CHG-id>/` 或 `bugs/<BUG-id>/`）；base 根仅当 base 自身是旧顶层变更/缺陷时存在；其它嵌套 FAIL。
   - 删除 L519「`bugs/`、`changes/` 可作来源材料子目录」的旧表述，改为：`bugs/` 与 `changes/` 都已保留给节点；旧来源材料只作 WARN 存量，不搬迁。

2. **§12.2 第 2 条**（[L526](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L526)）
   - 原文「新建落点，不改写旧需求（旧需求不可变）」→「在基线需求目录内新建 `changes/<CHG-id>/` 节点，不改写 base 的任何内容（base 不可变）」。
   - 增补：「变更节点可以引用由更早变更节点引入的条目；`#R-NN` 的条目存在性按谱系并集校验」。

3. **§12.2 第 3 条（缺陷）**（[L527](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L527)）
   - 原文只写「必须关联既有需求落点中的行为条款」，未写物理落点；改为：「缺陷节点必须落在 `<base>/bugs/<BUG-id>/`，`**关联需求**` 指向既有行为条款；`work/缺陷报告.md` 是证据面，`items.md` 引用权威行为条款；候选态 base 不得挂缺陷」。

4. **§12.5 第 7 条**（[L553](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L553)）
   - 原文「`requirements/<slug>/bugs/`、`changes/` 作来源材料放行，但落点内嵌套 `record.json` FAIL」→「台账白名单见 §12.1；`changes/<CHG-id>/record.json` 与 `bugs/<BUG-id>/record.json` 是仅有的两种嵌套台账，其余嵌套 FAIL」。

5. **§12.4 收口**（[L538-L543](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L538-L543)）
   - 增补：「`finish` 的 `requirement_status_target` 指向**被解析的那个节点**；变更/缺陷节点的收口**不改写 base 的状态行**。base 已收口时，增量节点收口只更新谱系派生视图」。

6. **§12.6 生效矩阵**（[L576-L586](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L576-L586)）
   - 增补两行：「需求变更节点 | 字段可缺省 | 必填并引用 base | 同已确认 | 只读」「缺陷节点 | 字段可缺省 | 必填并引用 base | 同已确认 | 只读」。

7. **§12.7 三分**（[L596](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L596)）
   - 末句「新建需求变更节点」→「在 base 的 `changes/` 或 `bugs/` 下新建对应节点」；缺陷修复走同一三分法，不再新建同级。

8. **§12.3 领取引用**（[L531-L536](file:///Users/sunwenzhe/Desktop/atlas/rings/prd/reference.md#L531-L536)）
   - 卡侧 `来源` 允许指向变更节点或缺陷节点逻辑路径；条目存在性与覆盖对账按谱系并集，禁止把「base 的 `items.md` 没有这条」当作幽灵引用。

9. **新增 §12.10「增量节点（变更 + 缺陷）谱系与状态」**（正文见本 RFC §6）。

### 5.4 [gates.md](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md)

- 更新 [`validate_bug_ledger` 行（L64）](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L64)：查什么改为「三种节点根台账白名单 + schema」；不查什么保留；假绿测试追加 **M276/M277/M283**。
- 新增一行 `validators/validate_increment_lineage.py`（见 §7；假绿测试 **M278-M281、M284-M289**）。
- 新增 `increment_never_mutates_base` 流程门行（假绿测试 **M282**）。
- 同步 `scripts/atlas_check.py` 的 `VALIDATORS`（当前 21 项 → 22）与 `shared/gates.md` §2.2 的 `〔数:校验器=22〕` 占位。

## 6. 状态机

### 6.1 单节点生命周期（变更与缺陷同四态）

`候选 → 已确认 → 已拆 → 已收口`。状态行语义收窄为：**只表达这一个节点的生命周期**。

- base（初始需求）：创建增量**不改变** base 的状态；base 已收口则内容与状态永久只读。
- 需求变更节点：独立走同一四态；创建即 `候选`；收口后只读。
- 缺陷节点：**同四态**；创建即 `候选`；可走任务卡收口，也可走无卡分诊收口（`record.backflow_status = not_applicable`），两者都算 `已收口`，都必须有 `record.json`。
- 增量节点进入 `已拆` 后，其 `requirement.md` 正文与 `items.md` 冻结（状态行仍可推进）。

### 6.2 谱系收口是派生量

定义（不落文件，由解析器计算）：

```text
lineage(base) = [base]
              + [n for n in base/changes/* if n 是合法变更节点]
              + [n for n in base/bugs/*    if n 是合法缺陷节点]
lineage_closed(base) = 所有节点 status == 已收口
rollup(base) = lineage_closed ? "已收口" : "有增量在途"
```

- 提供机器读面：`atlas change list --target <base>` 与 `atlas workflow verify` 的 JSON 输出带 `lineage: {base_status, open_changes, open_bugs, lineage_status}`。
- 提供人读面：`requirements/_index.md`（派生）为每个节点一行，并在「父需求」列标出 base；变更节点与缺陷节点各占一行；谱系收口只在此派生视图展示。
- **禁止**：任何门、提示或文档不得用「base 状态 = 已收口」直接断言「这个需求的谱系已收口」。

### 6.3 「已收口后再加增量」状态表

| 事件 | base 状态行 | 增量节点状态 | rollup |
|---|---|---|---|
| 在已收口 base 下创建变更 | 保持 `已收口`（不写） | 新建 `候选` | 有增量在途 |
| 在已收口 base 下创建缺陷 | 保持 `已收口`（不写） | 新建 `候选` | 有增量在途 |
| 增量确认 | 保持 | `候选 → 已确认` | 有增量在途 |
| 增量 plan | 保持 | `已确认 → 已拆` | 有增量在途 |
| 变更全部任务归档 + finish | 保持 | `已拆 → 已收口` | 若还有缺陷在途则仍未收口 |
| 缺陷修复 + finish / 无卡分诊关闭 | 保持 | `已拆 → 已收口` 或 `候选/已拆 → 已收口（not_applicable）` | 若还有变更在途则仍未收口 |
| 再开一条变更或缺陷 | 保持 | 新建 `候选` | 有增量在途 |

**为什么这不是说谎**：base 的 `已收口` 断言的是「base 这一确认范围已完成且冻结」，该断言在增量出现后依然为真；变化的只是谱系多了在途节点。把「谱系是否收口」从状态行中剥离成派生量，两个事实各说各的，不再互相冒充。

**收口条件与「重新收口」的准确口径**：

- **增量节点什么时候算收口**：节点 `**状态**` = `已拆`（分诊关闭可为 `候选/已拆` → `已收口`）；指向该节点的关联卡全部 `archived ∧ completed`（无卡分诊除外）；`record.json` 存在且 `backflow_status = applied`（分诊关闭为 `not_applicable`）；delta 已按域写回产品事实（分诊关闭无 delta）；随后节点 `**状态**` 才置 `已收口`。
- **base 已收口时**：base 不写、不回退、不重开；不存在对 base 文件的「重新收口」写操作。所谓「base 重新收口」= 派生 `rollup` 从 `有增量在途` 回到 `已收口`，同时产品事实按域追加修订记录（vN+1）。
- **base 未收口时**：所有增量节点必须先收口，base 才能收口；base 收口时以增量节点已应用的 delta 后的当前事实为基线，不覆盖增量的写回。
- **缺陷分诊关闭计入谱系**：无卡分诊关闭的缺陷节点仍是 `已收口`，`open_bugs` 不计它；但它的 `record.json` 必须存在且 `backflow_status = not_applicable`。
- **禁止**：用 base 状态行「已收口」直接断言谱系已收口；用 `--force` 跳过增量节点收口条件；把 base 状态从 `已收口` 改回 `已拆`。

### 6.4 不变量（机器可判的写进 §7）

- **I1** 增量节点的物理父目录必须是其 `**关联需求**` 指向的 base；不一致 FAIL。
- **I2** 工具链不得写入已收口 base 的任何文件（含状态行）；由写路径单点约束 + 测试取证。
- **I3** 增量节点的 `record.json` 必须存在；缺失 FAIL（变更/缺陷都没有分诊关闭）。
- **I4** 条目 ID 在谱系内唯一；每个 `items.md` 行数 = 文件内声明总数。
- **I5** 增量基线状态 ∈ {已确认, 已拆, 已收口}；候选态 base 不允许挂变更或缺陷。
- **I6** 一个增量节点恰一份台账；一个 base 可有 N 个变更节点与 M 个缺陷节点。
- **I7** 节点类型与容器必须匹配：`changes/` 只能放类型=需求变更的节点，`bugs/` 只能放类型=缺陷的节点；交叉即 FAIL。

## 7. 机器门与取证

### 7.1 门清单（登记到 `gates.md`）

| 门 | 对账平面 | 查什么 | 不查什么 | 触发 | 取证 |
|---|---|---|---|---|---|
| `validate_bug_ledger`（扩展） | 台账物理位置 ⇄ 节点种类 | 台账白名单：`<base>/record.json`、`<base>/changes/<CHG>/record.json`、`<base>/bugs/<BUG>/record.json`；增量节点缺台账 FAIL；symlink `changes/`、`bugs/` FAIL | 台账语义正确性（归 finish）、文档新鲜度 | `atlas_check`、`atlas change` 落盘后 | 出厂级 + **M276/M277/M283** |
| `validate_increment_lineage`（新增，v0.2 名 `validate_change_lineage`） | 节点类型 ⇄ 物理路径 ⇄ 关联关系 ⇄ 条目谱系 | 变更必须在 `changes/<CHG>/` 且类型=需求变更；缺陷必须在 `bugs/<BUG>/` 且类型=缺陷；`**关联需求**` 必须指向物理父 base 且条目存在（谱系并集）；`items.md` 行数=声明总数；谱系内 ID 唯一；`changes/`、`bugs/` 下非节点残留 WARN；候选态 base 挂增量 FAIL | 内容业务正确性、状态推进是否该发生 | `atlas_check`、`atlas change`、`atlas workflow verify` | 出厂级 + **M278/M279/M280/M281/M284/M285/M286/M287/M288/M289** |
| `increment_never_mutates_base`（流程门） | 写路径 ⇄ base 只读 | 工具链三个写入口（bootstrap / change / finish）对 `changes/` 与 `bugs/` 节点的写集都不含 base 路径 | 人工手工编辑（无机器作者信息） | 代码路径测试 | 出厂级（写集断言）+ **M282** |

**校验器命名取舍**：

- **选项 A（选中）改名 `validate_increment_lineage.py`**：它同时校验变更与缺陷，`change` 名会持续误导；该文件尚未实现，改名零迁移成本，只需 gates/atlas_check/tests 三处同步。
- **选项 B 保留 `validate_change_lineage.py` 但按节点级实现**：改动面最小，但名字与「缺陷也归它管」长期不一致，后续读者容易漏看 `bugs/` 分支。
- 结论：选 A；若评审坚持最小 diff，可保留旧文件名并在 gates.md 行内注明「名为 change、实为 increment」，但不建议。

**登记位置**：

- 三条门都登记到 [`shared/gates.md`](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md) **§2.1 机器门**：`validate_bug_ledger` 改现有行（[L64](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L64)）；`validate_increment_lineage` 新增一行；`increment_never_mutates_base` 作为流程门新增一行（若判定无法机判，移入 §4 显式盲区，不假装是门）。
- `validate_increment_lineage.py` 同时注册到 [`scripts/atlas_check.py#L54-L77`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L54-L77) 的 `VALIDATORS`（21 → 22），并同步 `shared/gates.md` §2.2 的 `〔数:校验器=22〕` 占位与 `tests/test_canonical_consistency.py` 判据⑥。
- `increment_never_mutates_base` 不新增独立脚本；落点为 `tests/test_bug_workflow_integration.py` 的写集断言。

### 7.2 「喂坏输入必红」取证计划

全仓现有最高 M 编号 = **M275**；本 RFC 接续 **M276-M282（v0.2 已列，v0.3 扩为变更/缺陷双侧）** 与新增 **M283-M289（缺陷专属）**。每个变异必须有明确的测试落点：

| 编号 | 坏输入 / 变异 | 期望 | 测试落点 |
|---|---|---|---|
| **M276** | 把 `record.json` 放进 `changes/<CHG>/work/` **或** `bugs/<BUG>/work/`（比节点根更深一层） | `validate_bug_ledger` 报「嵌套台账」FAIL | `tests/test_validate_bug_ledger.py` 新增 `test_deeper_than_increment_node_ledger_fails`（变更/缺陷两 fixture） |
| **M277** | 摘掉白名单谓词、恢复「任意嵌套 FAIL」 | 合法 `changes/<CHG>/record.json` 与 `bugs/<BUG>/record.json` 被误判红（证明白名单必要） | `tests/test_validate_bug_ledger.py` 新增 `test_allows_nested_record_at_valid_increment_node`（变异后转红） |
| **M278** | 把 `changes/<CHG>/requirement.md` 的 `**关联需求**` 改成另一个 base | `validate_increment_lineage` 报「物理父 ≠ 关联 base」FAIL | `tests/test_validate_increment_lineage.py` 新增 `test_change_related_must_match_physical_parent` |
| **M279** | 在变更 `items.md` 复用 base 已有的 `R-07` | 谱系 ID 唯一性 FAIL | `tests/test_validate_increment_lineage.py` 新增 `test_lineage_item_id_reuse_fails` |
| **M280** | 变更 `items.md` 声明总数 3、实际 2 行 | 行数=声明总数 FAIL | `tests/test_validate_increment_lineage.py` 新增 `test_lineage_items_total_mismatch_fails` |
| **M281** | `changes/` 下放一个无 `requirement.md` 的来源目录 | WARN（不得静默通过） | `tests/test_validate_increment_lineage.py` 新增 `test_legacy_changes_material_warns` |
| **M282** | 让 finish 写 base 的状态行 | `increment_never_mutates_base` 测试红 | `tests/test_bug_workflow_integration.py` 新增 `test_increment_finish_never_writes_base_status`（写集断言） |
| **M283** | 合法 `bugs/<BUG>/record.json` 正控 + 把台账放进 `bugs/<BUG>/work/`（更深一层） | 正控 PASS；更深嵌套 FAIL | `tests/test_validate_bug_ledger.py` 新增 `test_nested_defect_record_scope` |
| **M284** | 把 `bugs/<BUG>/requirement.md` 的 `**关联需求**` 改成另一个 base | `validate_increment_lineage` 报「物理父 ≠ 关联 base」FAIL | `tests/test_validate_increment_lineage.py` 新增 `test_defect_related_must_match_physical_parent` |
| **M285** | 缺陷节点删除 `record.json`（假装分诊关闭） | 缺台账 FAIL | `tests/test_validate_increment_lineage.py` 新增 `test_defect_node_missing_record_fails` |
| **M286** | 旧顶层缺陷节点（`requirements/<slug>/` 类型=缺陷）未进豁免表 | WARN + 清单（不阻断收口） | `tests/test_validate_increment_lineage.py` 新增 `test_legacy_top_level_defect_warns` |
| **M287** | `bugs/` 下放一个无 `requirement.md` 的来源目录 | WARN（不得静默通过） | `tests/test_validate_increment_lineage.py` 新增 `test_legacy_bugs_material_warns` |
| **M288** | 已收口 base + 活跃缺陷节点 | `lineage.open_bugs` 计入、rollup 为 `有增量在途`；base 状态行不变 | `tests/test_bug_workflow_integration.py` 新增 `test_closed_base_with_defect_rollup` |
| **M289** | 候选态 base 挂缺陷节点 | 基线状态 FAIL（候选不允许） | `tests/test_validate_increment_lineage.py` 新增 `test_candidate_base_rejects_defect` |

- 每个变异须附注入 diff；还原后逐字节一致；由独立评审重放，不由作者自证（沿 `gates.md` §2.5 变异证明纪律）。
- 现有 [`tests/test_validate_bug_ledger.py#L111-L132`](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L111-L132) 的 `changes/CHG-01/record.json` 钉子保留：`CHG-01` 不是合法节点（缺 `requirement.md`），仍应 FAIL；M277 的正例是 `changes/CHG-20261202-01/record.json` / `bugs/BUG-20261202-01/record.json` + 合法 child `requirement.md`。

### 7.3 显式盲区

- 无法机器判断「人工是否手工改了已收口 base」——git 历史归仓库审计，atlas 不设第二套作者信息。
- 不判断变更/缺陷内容与业务意图是否一致（归确认门与独立审查）。
- 旧 top-level 需求变更节点与旧 top-level 缺陷节点都只给 WARN，不自动搬迁（沿「历史文件不自动删除或搬迁」）。
- 存量清单里「旧顶层变更」与「旧顶层缺陷」靠 `requirement.md` 的 `**类型**` 区分；类型缺失或非法时只能归入 `unknown`，需人工判读，机器不猜。

## 8. 方案取舍（#2、#3、#4 的备选与代价）

### 8.1 台账：一需求一台账 vs 每增量节点一台账

| 方案 | 做法 | 代价 |
|---|---|---|
| A 一需求一台账（`changes[]` / `bugs[]` 数组） | base 根一份 `record.json`，增量条目内嵌 | 必须升 schema；并行变更/缺陷同一文件冲突；单个增量的 diff/commit/签字决策与其它增量缠在一起，append-only 审计链不再以增量为单位；历史事件交错 |
| **B 每增量节点一台账（选中）** | 每个 `changes/<CHG>/record.json` 或 `bugs/<BUG>/record.json`，判据改白名单 | 校验器要认三种合法位置；扫描多两层；每个节点必须齐备台账 |

选 **B**。决定性理由是它**不改 `record.json` schema**：`record.id == 目录名`、`report.path` 相对节点根、`dedupe_key` 仍为 `类型:报告路径:关联需求:报告哈希`，全部沿用。唯一行为变化是「合法位置多了两个」，回滚数据成本最低。若同一 base 下两条变更（或两条缺陷）提交了逐字相同的报告，`dedupe_key` 会判重复——这是期望行为（同一请求被登记两次），不视为缺陷。

### 8.2 items：append-only delta vs 每节点一份

| 方案 | 做法 | 代价 |
|---|---|---|
| 甲 append-only + 旧行哈希 | 继续只维护 base 的 `items.md`，新行带 `来源 CHG/BUG` 与旧行 sha256 | 必须改写 base 文件，与「base 不可变」直接冲突；声明总数要随追加重写；行级哈希与并发写入复杂 |
| **乙 每节点一份 `items.md`（选中）** | base 冻结；每个增量节点写自己的 delta 条目表，自带声明总数 | 条目索引要按谱系并集；ID 需全谱系唯一；读者可能只打开 base 而漏看增量 |

选 **乙**。逐字转录契约完全不用动：每个文件仍然「逐字、限定语保留、行数 = 声明总数」，只是作用域从「一个需求」变成「一个节点」。不引入旧行哈希，因为本方案从不 append 到旧文件。

### 8.3 `changes/` 与 `bugs/` 同名两义

保留两个目录名，清除旧语义（来源材料容器）。理由：改名（如 `variants/`）会让所有既有文档、口头约定和用户预期再次迁移；而旧语义本身只是「放报告也行」的宽容，收敛到 `work/` 成本更低。旧目录按 §10.3 出 WARN 清单。

## 9. 工具链改动点与兼容策略

| 位置 | 现状 | 改动 | 兼容 |
|---|---|---|---|
| [`bug_backflow.bootstrap_defect`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L130-L179) | 固定 `requirements/<slug>/` 同级新建 | **两类都下沉**：`kind=需求变更` 建 `<base>/changes/<CHG-id>/`；`kind=缺陷` 建 `<base>/bugs/<BUG-id>/`；不再新建同级。可保留函数名改语义，或拆 `bootstrap_increment(root, node_id, related, ...)` | 旧顶层节点只读兼容；新路径写清错误文案 |
| [`bug_backflow._related_target`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L111-L127) | 只查 base 的 `items.md` | 条目存在性改为**谱系并集**（base + 全部变更 + 全部缺陷） | `#R-NN` 形态与基线状态判据不变 |
| [`bug_backflow.resolve_defect_root`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L80-L85) | 按 slug 解析 | 增加限定路径（`changes/` / `bugs/`）与裸 CHG-id/BUG-id 的全仓唯一搜索 | 多命中报错，提示 `<base>/changes/<CHG>` 或 `<base>/bugs/<BUG>` |
| [`bug_backflow.validate_backflow`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L786-L810) | `L791` 用 `Path(str(req_ref)).name`，嵌套路径丢 base | 改为完整节点引用解析；`record.json` 从变更或缺陷节点根读取 | 旧顶层 `requirement_root` 仍可解析 |
| [`atlas_bug.run`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L154-L210) | `--unit` = 落点 slug；不存在才 bootstrap | 解析顺序：①含 `/changes/` 或 `/bugs/` 的限定路径 ②顶层 legacy slug ③裸 CHG-id/BUG-id 全仓唯一；两类 `kind` 都必须给 `--requirement <base#R-NN>` 才 bootstrap | 旧顶层节点仍可 `show/list/link`；默认文案要求限定写法 |
| [`atlas_bug.run` 继承任务](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L183-L186) | `L186` 用 `Path(...).name` 丢 base | 改为完整 `requirement_root` 解析（变更/缺陷节点均可） | 旧任务卡路径不变 |
| [`atlas_bug._scan_records`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L136-L151) | 只 glob `*/record.json` 与 archive `*/*/record.json` | 增加 `requirements/*/changes/*/record.json`、`requirements/*/bugs/*/record.json` 及 archive 同构 | `list` / `dedupe_findings` 才能看到两类嵌套节点 |
| [`atlas_bug.main`](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L443) | `choices = ("run","show","list","link")` | 新增 `inventory`；`run()` 在 `L159` 旁加分支 | `atlas change inventory --legacy --json` 只读，清单含变更与缺陷 |
| [`bug_record`](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_record.py#L27-L37) | `REPORT_PATH_CHOICES` = 变更 `work/变更请求.md` / 缺陷 `work/缺陷报告.md`，相对落点根 | **取值不改**：相对变更节点根或缺陷节点根解析即成立；`SCHEMA_VERSION`/`TOP_KEYS`/`dedupe_key_for` **不改** | 完整兼容 |
| [`validate_bug_ledger._nested_ledgers`](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L109-L137) | 除根外任意 `record.json` 即 FAIL | 白名单谓词：相对路径恰为 `changes/<一段>/record.json` 或 `bugs/<一段>/record.json` 才放行；`record_paths`（[`L182-L186`](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L182-L186)）增加两类 active/archive glob | 旧结构照常判 FAIL |
| [`validate_bug_ledger.validate`](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L140-L252) | 只扫 `requirements/*/record.json` | 增加 `requirements/*/changes/*/record.json`、`requirements/*/bugs/*/record.json` 与 archive 同构 | 旧台账零变化 |
| [`workflow_plan._valid_requirement_dir`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L546-L575) / [`resolve_requirement_root`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L641-L663) | 只接受 `requirements/<slug>` 与 `archive/<YYYY-MM>/<slug>` | 增加 `requirements/<base>/changes/<CHG>` 与 `requirements/<base>/bugs/<BUG>` 及归档同构；校验父目录名 ∈ {`changes`, `bugs`} | 旧两级路径分支保留 |
| [`logical_requirement_root_ref`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L666-L675) | 归档回落 base slug | 增量节点回落为「活跃 base 逻辑路径 + `/changes/<CHG>` 或 `/bugs/<BUG>`」 | 任务卡逻辑引用稳定 |
| [`REQUIREMENT_RELATED_RE`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L185-L186) | 只接受 `<slug>#R-NN` | 扩展可选 `/changes/<CHG>` 或 `/bugs/<BUG>` 段；按节点引用解析 | 旧 `<slug>#R-NN` 不变 |
| [`_requirement_item_exists`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L524) | 只查单节点 `items.md` | 改为谱系并集（base + 全部变更 + 全部缺陷） | 旧单节点行为等价 |
| [`write_requirements_index`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L424-L521) | 只列 base | 列全部节点（变更与缺陷各一行），新增「父需求」列；新列追加在末尾；保持派生、非判据输入 | 标记对三态与原子写不变；下游按列解析见 §4.3.E |
| [`workflow_verify.requirement_root_findings`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_verify.py#L194-L381) | 以单落点 `items.md` 判漏领/幽灵引用 | 条目索引改谱系并集；冒领归一化认 `changes/` 与 `bugs/` 路径 | WARN 纪律面不变 |
| [`workflow_finish`](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L943-L986) | 硬门按 `task.requirement_root` | 解析到变更/缺陷节点即可，门判据不变；closeout 目标改为增量节点，**不写 base** | 旧顶层节点只读兼容 |
| [`fact_writeback`](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L359-L360) | attempt 台账在 `req_root` 根 | `req_root` = 增量节点根，路径自然落到 `changes/<CHG>/apply-attempts.jsonl` 或 `bugs/<BUG>/apply-attempts.jsonl`；`_requirements_base_safe`（[`L1014-L1040`](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L1014-L1040)）的 archive 判定需认多两层 | 无 schema 变化 |
| `atlas_check.py` | 未调用新校验器 | 注册 `validate_increment_lineage.py`（`VALIDATORS` 21 → 22） | 未开户/无 requirements ⇒ SKIP |
| `templates/bug/record.schema.json` | v1 | **不改**（本方案不新增字段；缺陷报告路径枚举已存在） | 零迁移 |

### 9.1 兼容策略汇总

1. **读写分层**：旧 v1 台账、旧顶层需求变更节点、旧顶层缺陷节点全部只读兼容；新增量只写 `changes/` 或 `bugs/`。
2. **解析唯一性**：裸 CHG-id / BUG-id 多命中即报错，不猜测；限定写法永远可用且为默认推荐。
3. **工具不搬历史**：`atlas change inventory --legacy` 只出清单，不移动文件。
4. **无数据迁移**：不改 schema、不改状态行、不动旧文件，回滚只回代码。

## 10. 存量处理

### 10.1 已收口需求不重开

- 已收口 base 的 `requirement.md`、`items.md` 一律不改；新增工作只建 `changes/<CHG>/` 或 `bugs/<BUG>/`。
- 不允许把 base 状态回退到「已拆」来表示「又有变更/缺陷了」；在途信息只进派生 rollup。

### 10.2 历史孤立落点清单（变更 + 缺陷同一套）

- 新增只读命令：`atlas change inventory --legacy --json`，输出：
  - `top_level_changes[]`：顶层 `<slug>/requirement.md` 类型 = 需求变更的节点（旧模型遗留）；
  - `top_level_bugs[]`：顶层 `<slug>/requirement.md` 类型 = 缺陷的节点（旧模型遗留）；
  - `legacy_changes_dirs[]`：`<base>/changes/` 下不含 `requirement.md` 的残留（旧来源材料语义）；
  - `legacy_bugs_dirs[]`：`<base>/bugs/` 下不含 `requirement.md` 的残留（旧来源材料语义）；
  - `orphan_links[]`：`**关联需求**` 指向的 base 已不存在或不可解析的变更/缺陷节点；
  - 每条都带 `type` 字段（`需求变更 / 缺陷 / unknown`），避免旧顶层变更与旧顶层缺陷混在清单里无法区分。
- 处置：全部清单统一 WARN；**永久 WARN、不设迁移截止期、不自动搬迁**（§13 定稿第 3 条）。人工迁移由维护者主动发起：把顶层节点整体移入 `<base>/changes/` 或 `<base>/bugs/`，同步更新引用该路径的任务卡 `task.json.requirement_root`，再跑 `atlas check`。
- **口径提示**：issue #83 正文称「当前可见需求 3 条；此前提到的 19 条未核实；全仓目前没有任何 `record.json`」。本 RFC 不把这组数字当契约；实施第 1 批先跑 `inventory`，以实际输出为准，并把这组前提的复核结果写进实施 PR。

**10.2.1 豁免留证（不搬迁）**

清单只出 WARN，但每一条都要能追溯到证据；豁免表落 `<assets_root>/reviews/legacy-increment-landing.md`（Atlas 源包无 `requirements/` ⇒ N/A，采纳仓生成）：

| 列 | 类型 | 必填 | 语义 |
|---|---|---|---|
| `path` | string | 是 | 旧落点的项目根相对路径 |
| `type` | enum | 是 | `需求变更` / `缺陷` / `unknown`；与 `requirement.md` 的 `**类型**` 对照 |
| `判定` | enum | 是 | `top_level_change` / `top_level_bug` / `legacy_changes_dir` / `legacy_bugs_dir` / `orphan_link` |
| `证据` | string | 是 | 非空：`task.json#requirement_root=...`、`git grep -n ...` 或 commit sha；不得只写「已知悉」 |
| `处置` | enum | 是 | `保留只读` / `人工归并` / `废弃` |
| `责任人` | string | 是 | 维护者 |
| `复核期限` | date | 是 | `YYYY-MM-DD`；过期 ⇒ WARN 并继续列清单；**永久 WARN 不设全局截止期** |

- validator 只读该表做 WARN 标注，不改文件、不搬文件；未列入的存量项也仍是 WARN（不阻断验证与收口）。
- 豁免表属于人工修订批次，在 `product/reviews/` 体系内登记；不新增机器门。

### 10.3 legacy `changes/` 与 `bugs/` 来源材料

- `changes/` 下的旧来源材料搬进 `<base>/work/变更材料/`；`bugs/` 下的旧来源材料搬进 `<base>/work/缺陷材料/`。
- 搬迁前两类残留都只报 WARN，不阻断验证与收口，避免存量仓库一夜变红。
- 旧顶层变更/缺陷节点不在此列：它们只进 §10.2 清单，不做物理搬迁。

### 10.4 生效边界

- 规则对**新创建**的变更节点与缺陷节点生效；历史顶层节点按旧模型只读兼容。
- 冻结窗口：本 RFC 合入前已存在的顶层需求变更节点与顶层缺陷节点**永久按 legacy 处理**，不设迁移截止期；维护者可主动发起迁移，机器只出清单与豁免证据。

## 11. 实施顺序与回滚

### 11.1 五批（缺陷下沉独立一批）

| 批 | 内容 | 产出 | 独立验证 | 回滚 |
|---|---|---|---|---|
| 0 契约 | 改 §5 四个文件 + `gates.md` 登记 + 本 RFC 关联标注 | 纯文档 | 文档引用可达、计数占位派生 | 直接 revert |
| 1 只读机器面 | 解析器两层化（`changes/` + `bugs/`）、谱系条目并集、`inventory` 命令、新校验器 **WARN-only** | 能看不能写 | 旧顶层变更/缺陷仍可读；新嵌套 fixture 可扫描；`inventory` 出两类清单 | 旧路径分支仍在，直接 revert |
| 2 变更写入路径 | `bootstrap_defect` 的 `kind=需求变更` 分支、`atlas change` 解析、变更台账白名单、verify/finish/fact_writeback 接入、变更测试 | 新变更写入 `changes/` | 变更节点走完 `bootstrap → plan → verify → finish`；缺陷路径逐字节不变 | 见 §11.2 批 2 前置 |
| 3 缺陷写入路径 | `bootstrap_defect` 的 `kind=缺陷` 分支改为 `<base>/bugs/<BUG-id>/`、缺陷台账白名单、`atlas bug` 解析、缺陷测试 | 新缺陷写入 `bugs/` | 缺陷节点走完 `bootstrap → plan/分诊 → verify → finish`；变更路径不回归 | 见 §11.2 批 3 前置 |
| 4 收紧 | 新校验器 WARN → FAIL、`atlas_check` 接入、存量清单签认、源包 CHANGELOG | 门口闭合 | `atlas_check --fast`；坏输入 M276-M289 全红；合法节点全绿 | 退回 WARN |

### 11.2 回滚

- 批 0/1/4 直接 `git revert`，无数据影响。
- 批 2 回滚前置：**不允许存在活跃的嵌套变更节点**。旧校验器会把 `changes/<CHG>/record.json` 当作「任意嵌套台账」判 FAIL。处置：先把在途变更收口并随 base 归档，或推迟回滚到在途变更清零。
- 批 3 回滚前置：**不允许存在活跃的嵌套缺陷节点**。同理，旧校验器会把 `bugs/<BUG>/record.json` 判 FAIL。处置：先把在途缺陷收口并随 base 归档，或推迟回滚到在途缺陷清零。
- 批 2 与批 3 可分别回滚：变更回滚不影响已下沉的缺陷，反之亦然；但若两类节点共享同一解析函数，回滚时必须保留另一类的分支，不允许整函数退回旧版。
- 全程无 schema 版本变更，无文件搬迁，无状态行改写，因此没有「数据回滚」这一步。

## 12. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 两层路径打破「恰一层目录」假设 | 解析器、glob、任务卡引用同时漏改 | 批 1 先把解析器与 glob 全部改完并加正反例，再开写路径 |
| 裸 CHG-id / BUG-id 歧义 | 误操作到别的 base 的增量 | 多命中直接报错；文档默认教限定写法 |
| 谱系并集条目索引漏算 | 覆盖对账假绿 | `lineage_items` 门 + 并集单函数（不允许各处自拼 glob） |
| 读者只打开 base 漏看增量 | 决策基于过期事实 | `_index.md` 列全部节点；base 的 `requirement.md` 不改，但 `changes/`、`bugs/` 命名自解释；findings 输出常态带 `open_changes` / `open_bugs` |
| 旧 `changes/` / `bugs/` 残留与新节点混居 | 误把来源材料当节点 | 目录内有 `requirement.md` 且类型匹配才是节点；否则 WARN；symlink / 类型交叉 FAIL |
| 归档搬整谱系 | 归档工具若只搬 base 会丢增量 | 归档单位 = base 目录整体；解析器支持 `archive/<月>/<base>/changes/<CHG>` 与 `/bugs/<BUG>` |
| **缺陷一起改导致回滚范围变大** | 批 3 回滚受在途缺陷约束；解析函数共享，回滚易误伤变更 | 缺陷独立一批；解析函数按容器分支保留；回滚清单分别列「变更在途 / 缺陷在途」前置 |
| **历史顶层缺陷与顶层变更混在清单里难以区分** | 维护者无法判断该迁到 `changes/` 还是 `bugs/` | 清单强制 `type` 字段；`unknown` 单列并要求人工判读；豁免表同列 `type` |
| 候选态 base 挂增量 | 确认范围未冻结，增量基线不稳 | `validate_increment_lineage` 硬门：基线状态 ∈ {已确认, 已拆, 已收口} |

## 13. 定稿（五条口径；已拍板，不再回问）

> 以下不是待办，是已定稿口径；实现按此执行，不再回问。

1. **CHG-id / BUG-id 形态**：定稿 `CHG-YYYYMMDD-NN` 与 `BUG-YYYYMMDD-NN`（日期 + 同一 base 内当日序号），序号永不复用；`CHG-*` 与 `BUG-*` 是两个独立命名空间。命令行**默认要求限定写法**（`<base>/changes/<CHG-id>` 或 `<base>/bugs/<BUG-id>`）；裸 CHG-id/BUG-id 仅在全仓唯一时可用，多命中直接报错。
2. **缺陷同步下沉**：需求变更与缺陷都挂到 base 需求目录下，`<base>/changes/<CHG-id>/` 与 `<base>/bugs/<BUG-id>/` 并列；两者共用同一套台账白名单、解析、谱系与状态机判据。原「缺陷不动」的范围声明废止。
3. **存量旧模型**：顶层同级需求变更与顶层同级缺陷都不搬迁、不设截止期；**永久 WARN + 只出清单 + 豁免证据**，由维护者主动发起迁移。清单与豁免表按 `type` 区分变更/缺陷/unknown。
4. **`_index.md` 父需求列**：新增「父需求」列；变更节点与缺陷节点各占一行；下游按列解析的地方（生成器、标记对检查、契约描述、外部浏览脚本）在改契约时一并处理，见 §4.3.E；新列追加在末尾，不移动旧列。
5. **候选态 base**：候选态 base **不允许**挂变更或缺陷；基线状态必须 ∈ {已确认, 已拆, 已收口}。

## 变更记录

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-02 | v0.1 | 初稿：落点模型下沉、台账/条目取舍、状态机、机器门取证、存量处理、实施与回滚方案 |
| 2026-12-02 | v0.2 | 接稿校准：链接/行号改为 atlas 源包；核对副本与源包 0 差异；补齐字段级 schema、M276-M282、缺失工具链落点（`validate_backflow` / `_scan_records` / `REQUIREMENT_RELATED_RE` / `_requirement_item_exists` / `inventory`）；5 个口径保留并标注源包可推出的建议 |
| 2026-12-02 | v0.3 | 五条口径定稿：CHG/BUG-id 定形；缺陷同步下沉到 `bugs/<BUG-id>/`（原「缺陷不动」废止）；存量永久 WARN 不设截止期；`_index.md` 加父需求列并列出下游解析点；候选 base 拒绝增量。同步重写 §3/§4/§5/§6/§7/§9/§10/§11/§12；新增缺陷取证 M283-M289 |
