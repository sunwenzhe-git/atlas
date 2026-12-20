# RFC-20261220-03 · v1 评审报告格式退役（先迁移后删）

- **状态**：草案（Draft）·待双评审与维护者拍板
- **日期**：2026-12-20 · **owner**：@sunwenzhe
- **演进车道**：**慢车道**（改校验器判据 + 执行层脚本 + 契约条款）
- **来源**：`duty-review/QUEUE.md` 观察行「旧版本格式兼容面存量」于 2026-12-20 观察室复核升室（维护者口供「v1 兼容可以清理的」）
- **关联存量**：`609a6c9`（2026-12-09 深评判「删兼容」不立项 + 三处处置指引补全）；`RFC-20261205-02`（任务状态词表）；M100（`tests/test_review_report.py:489`）；M294（`LEGACY_STATUSES` 反删除钉）

---

## 0. 一句话结论与范围

**把 v1 评审报告格式从「读取兼容」里退役，但把「v1 = 任一 Critical 即阻断」的防绕过语义单独裁一次，不随格式一起删。** 分三步：先让现役兜底路径写出版本号，再迁移存量报告，最后收窄回落默认值、删读入分支。

### 0.1 范围内 / 范围外

| | 具体边界 |
|---|---|
| **范围内** | ① `scripts/gen_e2e_scripts.py` `auto_heal_review_report()` 补 `schema_version`；② 8 份历史手写 v1 报告的迁移或封存；③ 四处 `data.get("schema_version", 1)` 回落默认值收窄；④ `validate_review_report.py` / `review_policy.py` 的 v1 **读入分支**（按版本分派的形态校验与 delta 对账）删除 |
| **范围外（明确不做）** | ① `_support/review_policy.py:118` 的 **v1 防绕过语义**（`is_blocking_critical` 对 v1 恒阻断）——单独决策，见 §2.4；② `validate_walkthrough` 的 `LEGACY_STATUSES={"planning"}`——撞 M294，且属任务格式非报告格式；③ `validate_prd` 3 列旧表——属需求格式，`RFC-20261205-02` 辖；④ `e2e_console` 无指纹快照 / `impact_reconcile` 手动 v1 通道——属运行产物与对账格式 |

### 0.2 为什么不是翻 2026-12-09 的案

`609a6c9` 那次深评否决的是**一整套**「迁移命令 + 封档机制 + 删兼容」方案，理由列了四条：schema 2/3/4 是现役档位、② 3→5 列迁移已在 finish 门在役、① 删 `LEGACY_STATUSES` 撞 M294、封档机制零消费面。

本次**只取其中一件**：v1 **报告格式**的读入分支。不建迁移命令、不建封档机制、不动 `LEGACY_STATUSES`。新增证据两条（§1.2），这是当时没有的。

---

## 1. 现象与取证（2026-12-20 实测，6 个真实采纳仓）

### 1.1 v1 报告现存量 = 33 份，两类来源

**采纳仓清单**（`find /Users/sunwenzhe -maxdepth 4 -type d -name .atlas`，排除源仓与 playground）：

| 仓 | git | `.atlas` 装配 | check 事件 |
|---|---|---|---|
| `百炼/v3` | ✅ | 2026-12-08 | 35 |
| `百炼/v2前端` | ✅ | 2026-11-21 | 20 |
| `跨网传输`（主仓） | ✅ | 2026-11-17 | 24 |
| `跨网传输/hc-unify-application` | ✅ | 2026-11-17 | 51 |
| `跨网传输/app-management-svc` | ✅ | 2026-11-17 | 82 |
| `跨网传输/devops-track-web` | ✅ | 2026-11-17 | 21 |
| `project/官网` | ❌ 非 git | 2026-10-09（空装配 `e3b0c442…`） | 0 |

**分类统计**（按 `review.json` 的 `schema_version` 缺省=1 与 `basis` 字段）：

| 类别 | 份数 | 特征 |
|---|---|---|
| `auto-baseline` 兜底报告 | **25** | `expected:N / reviewed:0 / checks:[]` / `basis:"auto-baseline"` / `executed:false` |
| 历史手写/旧转换器报告 | **8** | 含真实 findings；`百炼/v2前端` 3 份（2026-10-16~10-19）、`跨网传输` 系 4 份（2026-11-08~11-14）、`百炼/v3` 1 份（`2026-12-02-design-review-index-vs-worktree`，6 条 checks） |

**最新一份 v1 报告日期 = 2026-12-02**，此后不再新增历史手写类。

### 1.2 两条新证据（2026-12-09 深评时没有的）

**证据 A：现役代码自己在产 v1。**
`scripts/gen_e2e_scripts.py:1975` `auto_heal_review_report()` 的 payload（`:1994-2007`）**不含 `schema_version` 键**。采纳仓跑 `gen_e2e_scripts --apply` 时，若缺独立审查报告即自动写这份空基线放行（`:2776` 触发条件 `gate_ok and will_auto_heal and args.apply`）。

于是四处回落生效：

| 位置 | 代码 |
|---|---|
| `scripts/validate_review_report.py:114` | `schema_version = data.get("schema_version", 1)` |
| `_support/review_policy.py:179` | 同上 |
| `_support/review_policy.py:229` | 同上 |
| `scripts/gen_e2e_scripts.py:1951` | `sv = data.get("schema_version", 1)` |

⇒ 当前 Atlas **每次给采纳仓补兜底报告，都在生产一份按 v1 解读的报告**。这不是历史遗留，是现役行为。

**证据 B：主动产 v1 的路径已经不存在。**
`scripts/cli_review_convert.py:226`：

```python
schema_version = args.schema_version if args.schema_version is not None else (
    4 if args.scope_manifest else (3 if args.delta_only else 2))
```

默认产 v2/v3/v4，**从不主动产 v1**；`--schema-version 1` 全仓无调用方（唯一提及在 `:239` 注释，说明「轮次上限纪律不因 v1 而放行」）。

⇒ v1 今天只剩两个来源：兜底路径的缺省回落，与 8 份历史文件。**没有第三方生产者。**

---

## 2. 提案

### 2.1 步骤 (a)：兜底报告补版本号

`auto_heal_review_report()` payload 增 `"schema_version": 2`。

**为什么是 2 不是 4**：该报告 `checks: []`、`reviewed: 0`，没有 delta 对账内容（v3 需要）也没有 scope-manifest（v4 的 `--scope-manifest` 硬要求，`cli_review_convert.py:231` 明写「v4 报告必须提供 `--scope-manifest`」）。v2 是该报告形状的最小合法档位。

**同时改 `scripts/gen_e2e_scripts.py:1951` 的读入侧**：`existing.get("schema_version", 1)` 改为 `existing.get("schema_version", 2)`——因为自愈只覆盖自己的产物（`:1988` 已有 `existing.get("basis") != "auto-baseline"` 的拒覆盖守卫），回落 v1 会把**别人的**老报告误判。

> 注意：这一步会让「重新自愈」时对旧的无版本号兜底报告写出 v2，属预期（`:1987` 注释「每次自愈都重写元数据」）。

### 2.2 步骤 (b)：8 份历史手写报告

两条路，**择一**（评审时定）：

| 方案 | 做法 | 代价 |
|---|---|---|
| **b-1 就地补版本号** | 给 8 份 `review.json` 加 `"schema_version": 2` | 改动采纳仓文件（本仓外）；且这些报告可能有 v1 独有的形态（如无 `pre_existing` 字段），补版本号后按 v2 校验可能变 `bad_shape` |
| **b-2 封存到 `archive/`** | 移到 `product/reviews/archive/`，校验器跳过 archive 目录 | 需确认校验器已有 archive 跳过逻辑；无则要加 |

**倾向 b-1**：8 份里 7 份是 2026-10~11 的旧报告，内容简单（多为设计复核，`checks` 字段形态与 v2 兼容）；`百炼/v3` 那份 6-checks 的真报告同样只用了 `id/level/check/target/detail/disposition` 等 v1 已有字段。**但这是推断，落刀前必须逐份实跑 `validate_review_report --dir` 确认**。

### 2.3 步骤 (c)：收窄回落默认值 + 删读入分支

**收窄**：`validate_review_report.py:114` / `review_policy.py:179,229` 的 `data.get("schema_version", 1)` → 缺失即 `bad_shape`（或回落 2 并 WARN）。

**删读入分支**：`validate_review_report.py` 里 `if schema_version >= 2/3/4` 的分派保留（2/3/4 仍现役），删的是 **v1 专属**的处理路径。需逐处确认哪些分支是「v1 专属」而非「v2 起的下限」。

> ⚠ **这是本案最大的技术风险**：`validate_review_report.py:127` 是 `if schema_version >= 2:`，看起来「v1 走 else」——但 `else` 分支可能同时承载「无版本号的老报告」与「显式 v1」，删掉后要确认没有第三种消费方。落刀前必须 `grep -rn 'schema_version' tests/` 全量核对。

### 2.4 单独决策：v1 防绕过语义

`_support/review_policy.py:118`：

> v1 报告（`schema_version < 2`）：**任一 Critical 即阻断**（旧「写死」语义，不接受 `pre_existing` / `disposition` 豁免——否则 `--schema-version 1` 会成绕过后门）。

`tests/test_review_report.py:489`（M100）钉着 `is_blocking_critical` 的签字判据。

**这条与格式无关，是判据语义。** 三个可能：

| 选项 | 后果 |
|---|---|
| **保留 v1 分支** | `--schema-version 1` 继续是「最严档」，但格式已退役 ⇒ 需保留最小 v1 读入能力 |
| **删 v1 分支 + 删 `--schema-version 1`** | 干净，但失去「最严档」；且若有人拿它做防绕过对照就断了 |
| **删 v1 分支，把「最严档」改成 `--strict-blocking` 之类显式旗标** | 语义保留、格式退役；代价 = 新旗标（新增词表项，慢车道） |

**本 RFC 不裁决这一条**，只把三选项摆出。§2.3 的「删读入分支」须在这一条定了之后才动——否则删完格式又得为语义留半套 v1 读入。

### 2.5 与既有路径的关系

| 既有 | 关系 |
|---|---|
| `cli_review_convert.py` 默认 v2/v3/v4 | **不动**。它已经是本案的目标状态 |
| `validate_review_report` 的 v2/v3/v4 分支 | **不动**。仍现役 |
| `RFC-20261205-02` 的任务状态词表 | **不动**。属任务格式 |
| 2026-12-09 深评的三处处置指引（`609a6c9`） | **不动**。那是消息面指引，与格式读取无关 |

---

## 3. 生效会写到哪

| 改动 | 载体 |
|---|---|
| 兜底报告补版本号 | `scripts/gen_e2e_scripts.py`（`:1994-2007` payload + `:1951` 读入回落） |
| 回落默认值收窄 | `scripts/validate_review_report.py:114`、`_support/review_policy.py:179,229` |
| 删 v1 读入分支 | 同上两文件 |
| 契约条款 | `shared/independent-review.md` §3（报告形态）需补一句「v1 已退役，最低 v2」 |
| 门册 | `shared/gates.md` 若登记了 `validate_review_report` 的版本支持面，同步 |
| 变异钉 | 新增 M 钉：v1 报告在收窄后必须 `bad_shape`（负断言）；兜底报告必须带 `schema_version: 2` |

---

## 4. 风险与反方声音

1. **补版本号会让兜底报告「看起来像真报告」**——它本质是「独立审查未执行」的诚实标注（`other: ["本报告为接入基线报告，机器兜底生成，独立审查未执行（rings/e2e §12.6）"]`）。加版本号后，只看 `schema_version` 的人可能误判它已审过。**缓解**：`basis: "auto-baseline"` 与 `executed: false` 保留，`schema_version` 只是形态声明。
2. **删读入分支会让 33 份存量报告在重新校验时变 `bad_shape`**——若无迁移通道，采纳仓下次跑 check 会红。**缓解**：步骤顺序强制 (a)→(b)→(c)，(b) 未完成不得进 (c)。
3. **半清状态**：`LEGACY_STATUSES` / 3 列旧表同属「第二档」，只清报告格式会留下「部分兼容已删、部分还在」。**接受**：后者撞 M294，不能顺手做；且两者性质不同（任务格式 vs 报告格式）。
4. **§2.3 的 else 分支可能有第三种消费方**——见 §2.3 警告，落刀前必须全量 grep 测试。
5. **本 RFC 可能不该现在做**：v1 兼容的实际成本很低（四个 `get(..., 1)` + 几个分支），删掉带来的收益主要是「概念清爽」。若评审认为收益不足，可只做 (a)——这正是 QUEUE 待拍板区的 B 选项。

---

## 5. 拍板记录

- **2026-12-20**：维护者原话「按你推荐的来」⇒ 选 **A**（起 RFC 按三步走，防绕过闸单独决策）。
- 前置于此的口供（同日）：「v1 兼容可以清理的」——即升室判据「任一采纳仓仍产出老格式产物（用户口供）」的正面回答。

---

## 6. 待评审确认清单

- [ ] §2.2 的 b-1 / b-2 择一，且 b-1 需逐份 `validate_review_report --dir` 实跑确认
- [ ] §2.3 的 else 分支消费方全量 grep（`tests/` 必查）
- [ ] §2.4 的三选项须先定，否则 §2.3 不能动
- [ ] 是否值得做（§4.5）——评审可建议只做 (a)，退回 QUEUE 的 B 选项
