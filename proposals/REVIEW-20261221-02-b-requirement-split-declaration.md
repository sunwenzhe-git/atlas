# REVIEW-20261221-02-b · RFC-20261221-02 独立评审（B 路，r1）

> 轮次：**r1** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md` 引用的仓内文件 + 用户确认的三条决定
> 事实基线：`HEAD = 04a347c` + 当前工作树（含未提交的撤回改动）

---

## 独立复述

### 这份方案提议做什么

在需求落点新增第四个文件 `requirements/<slug>/split.md`，用一张 4 列表（组 / 条目 / 依赖 / 标题）声明拆分组，条目列**只写 `items.md` 的条目 ID（引用，不复制正文）**；`plan --unit <ID> --requirement <落点>` 改为同时读 `items.md` + `split.md`，有 ≥2 组时按 `<ID>-01..NN` 每组一张卡、1 组仍单卡 `<ID>`（沿用「不造单元素组」），并做校验：条目 ID 必须真实存在于 `items.md`（用谱系并集的 `_requirement_item_exists`，`:777`）否则 `PlanError`、依赖组 id 必须存在且不可自依赖、成环走 `_check_group_acyclic`（`:150`）、条目未被任何组引用只打 WARN；每组卡的 `acs` = 组标题 + 该组条目原文提到的 AC，`affected_domains` 由 AC 反推，卡侧 `requirement-items.md` 由 plan **预填**领取引用行（`ID` + `来源 = <落点>#<条目ID>`），不再让执行器手填。同时**彻底删除** `plan --tasks` / `run --tasks` 及 `scan_task_items` / `_parse_dep_tokens` / `_resolve_depends_on` / `_load_tasks_file`，单卡模式遇「依赖：」行的报错改指 `split.md`；多卡 DAG 骨架（命名、`depends_on`、环检测、dispatch 依赖门、孤儿报告与 `--prune-orphans`）、「一张卡一次 verify/finish」、需求落点状态机原样复用。明确不做：按域自动拆（`items.md` 无域列，机器不猜）、不改 verify/finish 的按卡闸门、不处理 finish 的并发写阻塞（本轮约定「全部写完 → 统一暂存 → 逐卡 verify/finish」）。

### 按这份文档，现有系统如何工作

现在 `atlas workflow plan` 有两条互不相通的拆卡通道：`--requirement <落点>` **恒单卡**（`_support/workflow_plan.py:239`），且不消费落点 `items.md` 的条目；`--tasks <清单文件>` 另收一份与需求落点无关的自由勾选清单（`:264-294`，只认行首 `- [ ]` / `- [x]`，`:192`），据此拆出平级多卡，`scripts/atlas_workflow.py:1346` / `:1402` 分别给 `plan` 与 `run` 挂了该参数。结果是同一需求走 `--requirement` 得单卡、走 `--tasks` 得另一套多卡结构，拆解在 `items.md` 之外另立第二份真相源，`items.md` 被架空，与 `shared/single-source.md` §1 / §45（旧源不得同时被消费）/ §76（落点模式条目正文只此一份）相悖。文档同时声明：多卡 DAG 骨架、孤儿报告与 `--prune-orphans`、「一张卡一次 verify/finish」与需求状态机已经存在且本轮不动；`verify` 审整个暂存区、`finish` 要求全仓无未暂存改动，所以并行只在实现阶段成立。

---

## 审查范围

- scope_mode: proposal
- 实施就绪度：不在本次范围
- 刻度：`shared/independent-review.md` §2.7

---

## 一、事实断言核验

| RFC 断言 | 实测 | 判定 |
|---|---|---|
| `_support/workflow_plan.py:239` 「tasks_text is None（--requirement）⇒ 恒单卡」 | `:239` 逐字命中 | ✅ 准确 |
| `:264-294` tasks_text 非空 ⇒ 拆平级卡 | `:265`/`:272`/`:275`/`:292`/`:294` | ✅ 准确 |
| `:192` `scan_task_items` 只认行首 `- [ ]` / `- [x]` | `:192`，`TASK_ITEM_RE` 在 `:36` | ✅ 准确 |
| `scripts/atlas_workflow.py:1346` / `:1402` `--tasks` 参数 | 逐字命中 | ✅ 准确 |
| `shared/single-source.md:45` / `:76` | 逐字命中 | ✅ 准确 |
| `_requirement_item_exists` 在 `:777`、谱系并集 | `:777-789` | ✅ 准确 |
| `_check_group_acyclic` 在 `:150` | 命中 | ✅ 准确 |
| `rings/facts/reference.md:538` §12.3 第 5 条「拆卡边界」 | 命中 | ✅ 准确 |
| `docs/guide/quick-start.md:145` / `RUNBOOK.md:53` | 命中 | ✅ 准确 |
| 「`plan --requirement` 不消费落点 `items.md` 的条目」 | `scripts/atlas_workflow.py:222` 只读 `requirement.md` | ✅ 准确 |
| 「26 个用 `--tasks` 的用例」 | 实测 26 个 `def test_*` / 32 处 `--tasks` | ✅ 准确 |

**结论：RFC 的取证部分逐条可核、无虚报。** 问题全部落在设计面与连带面。

---

## 二、缺陷与风险清单

### Critical

#### C1 · `split.md` 落点位置（base 唯一）+ 幽灵 ID 用谱系并集 ⇒ 与 verify/finish 的「来源必须与 `requirement_root` 同一节点」判据直接冲突；plan 会放行下游必拒的领用（假绿通道）

- **问题描述**：RFC §2.1 把 `split.md` 钉在 `requirements/<slug>/split.md`（base 唯一），并规定条目存在性用 `_requirement_item_exists`（`:777`，谱系并集）。下游「卡领了哪一条」判据是**同节点**：`rings/facts/reference.md:530` §12.2 第 5 条「卡内 `来源` 必须与 `requirement_root` 指向同一节点，跨节点同 ID 不得冒领；条目存在性按谱系并集校验」。
- **证据链**：`workflow_plan.py:777-789`；`:1133-1178`（`resolve_requirement_root` 接受 `changes/<CHG>` / `bugs/<BUG>`）；`workflow_verify.py:301-321`（`source_ref not in lineage_refs` ⇒ 拒绝跨落点冒领；`source_ref != card_node_ref` ⇒ 拒绝同谱系跨节点冒领；都不进 `claimed`）；`workflow_verify.py:360-364`（`all_done` 要求 `not cross`）+ `rings/facts/reference.md:545`（finish 对跨落点冒领同样拒绝推进）；RFC §2.2 证伪条件 #1 检测不到本失败。
- **触发条件**：需求落点下存在任一 `changes/<CHG>/items.md` 或 `bugs/<BUG>/items.md`，且 `split.md` 条目列引用该节点 ID；或 `--requirement` 指向增量节点而 `split.md` 在 base。
- **影响**：plan 校验通过并预填领用表落盘 → verify 逐卡报「拒绝同谱系跨节点冒领」+「漏领条目」，`claimed` 缺项 ⇒ `all_done` 恒假 ⇒ finish 拒绝推进收口。
- **修改建议**：① `split.md` 改为每节点一份（`<base>/split.md`、`<base>/changes/<CHG>/split.md`、`<base>/bugs/<BUG>/split.md`），条目存在性改用本节点自己的 `items.md`（新增 `_node_item_exists(node, id)`），跨节点 ID 直接 `PlanError`；或 ② base 一份 + plan 期把跨节点 ID 判 `PlanError`，并在 §2.2 补证伪条件「预填来源节点 == requirement_root 节点」。§2.1「谱系并集 `_requirement_item_exists`」必须改写。

### Major

#### M1 · `split.md` 读取面没有 fail-closed 语义，而 `--tasks` 的等价守卫正在被删除 ⇒「声明被静默忽略 ⇒ 整组塌成单卡」降级面

- **证据**：`scripts/atlas_workflow.py:182-194`（拒目录/symlink，读失败 exit 2）、`:272-279`；`workflow_plan.py:803`、`:688-690`、`:781`；`strip_fences` `:452-472`。
- **触发条件**：`split.md` 被 symlink 改道；围栏示例；表头列名漂移；只有表头无数据行。
- **影响**：静默降级单卡；既有 `-NN` 子卡变孤儿，`--prune-orphans` 下 todo 无人工产物卡会被 `shutil.rmtree` 不可逆删除。
- **修改建议**：写死四态——symlink / 目录 / 不可读（`OSError|UnicodeError`）/ 解析出 0 组（空表、缺表头、缺分隔行、列数≠4、多张候选表）⇒ 一律 `PlanError` exit 2；解析基面统一 `strip_fences`；只有「文件不存在」才走单卡。

#### M2 · 组 id → 卡号绑定规则未定义，叠加 `write_claim_items` 的「已存在即跳过」⇒ 重跑 plan 会静默产出错领 / 改靶的卡

- **证据**：`workflow_plan.py:275`（按声明顺序派生）、`:1314-1339`（`if path.exists(): return path`）、`scripts/atlas_workflow.py:1454-1459`（只对 `depends_on`/`title` 变化 WARN）。
- **触发条件**：split.md 中间插一行新组；或只改某组条目列。
- **影响**：依赖改靶；条目归属漂移完全静默；组 id 与卡号语义脱钩。
- **修改建议**：钉「组 id 是稳定身份、卡号是位置派生」；卡号按组 id 排序或组 id 形如 `G\d+`；预填策略覆盖写 / 比对后 PlanError / 显式不覆盖但出声；组条目变化对已推进卡出 WARN。

#### M3 · 「并行 + 能独立验证」核心承诺未闭合：审查面 = 整个暂存区、封口门要求暂存集 ≡ 实审集、陈旧锚作用域含暂存区、finish 要求无非豁免脏路径，且变更类子命令共用仓级写锁

- **证据**：`scripts/atlas_review.py:326-347`（`staged_candidate` 不按 unit 收窄）；`workflow_finish.py:148-239`（`_scope_matches` 不一致 ⇒ `scope_stale`）、`:341-372`（`worktree_staleness` ⇒ `review_worktree_stale` 扣预算）、`:703-801`（新鲜度）、`:813-860`（`archive_task` 移动目录）；`change_set.py:176-204, 266-279`；`scripts/atlas_workflow.py:1445-1453` + `guarded_continuation.py:187-218`（仓级 flock，冲突 exit 2）。
- **触发条件**：按 §2.4 约定执行（全部暂存 → 逐卡 verify/finish）；或两会话同时跑 verify/finish。
- **影响**：本卡独立审查审到其它卡改动；其它卡的阻断性 finding 使本卡 verify 转红并扣本卡预算；逐卡 finish 时 archive 移动目录使后续卡 `review_worktree_stale`/`scope_stale`；并发撞写锁 exit 2。交付的是「并行拆卡 + 串行且互相污染的验收」。
- **修改建议**：明确「并行只发生在实现阶段；verify/finish 仍串行且每卡审查面 = 全部已暂存改动，因此本轮不承诺逐卡独立验证」并补可复跑 `discriminating_check`（两卡改动同时暂存后 `verify --unit A`，查 `review.json.review_scope.files` 是否含 B 的路径）。

#### M4 · 表结构词法未钉（组 id 词法 / 多值分隔符 / 列数与表头 / 重复组 id / 重复条目引用 / 空条目组 / `|` 转义 / 解析器复用）

- **证据**：`_parse_dep_tokens` `:76-125` 先例；`workflow_verify.py:57`、`workflow_finish.py:597`、`validate_structure.py:86` 三份表解析器。
- **修改建议**：钉词法表——组 id `^[A-Za-z0-9][A-Za-z0-9._-]{0,15}$` 且不得含分隔符；多值分隔符沿用 `，,、;；\s`；空标记闭集 `{"", "—", "-"}`，其余非法 ⇒ `PlanError`；重复组 id ⇒ `PlanError`；重复条目引用允许；空条目组处理明确；解析器复用 `workflow_verify.first_table`，第一张表头含 组/条目/依赖/标题 的表；多表 ⇒ `PlanError`。

#### M5 · 同一落点被多次 `plan`（不同 `--unit`）时预填会把同一批条目复制到多组卡，机器层无守卫

- **证据**：`scripts/atlas_workflow.py:197-367`（plan 不检查同 `requirement_root` 是否已有活跃卡组）；`workflow_verify.py:283-321, 399-427`（共担合法）；`:360-364`（全节点卡 archived+completed 才收口）。
- **触发条件**：两个会话/两个 `--unit` 对同一落点各跑一次 `plan --requirement <slug>`。
- **影响**：条目被两套卡各领一遍；收口要求两组卡全部归档 completed；`split.md` 唯一拆解来源被 `--unit` 绕过。
- **修改建议**：`split.md` 首部声明 `**unit**：<ID>`（不一致 fail-closed），或 plan 检查同落点已有活跃卡组 ⇒ WARN/拒绝；或明确允许多 unit 并给出组↔unit 绑定列。

#### M6 · 破坏性迁移路径缺失：删 `--tasks` 后，存量多卡仓重跑 `plan --requirement <落点>`（无 `split.md`）会整组塌成单卡

- **证据**：`scripts/atlas_workflow.py:266-293`；`:129-179`（孤儿默认只报告，`--prune-orphans` 才删）；`CHANGELOG.md:214`、`:22` 先例。
- **触发条件**：采纳仓升级后按习惯重跑 `plan` / `run`。
- **影响**：多卡组塌成单卡；在途子卡变孤儿；`--prune-orphans` 下不可逆删除。
- **修改建议**：§2.3 补迁移三步 + 机器护栏：落点已有 `<unit>-NN` 活跃卡但本次 plan 只产出单卡 ⇒ WARN 指名。

### Minor

- **m1 · `split_source` 机器字段未定义**：`scripts/atlas_workflow.py:352-353`；`tests/test_atlas_workflow.py:1420`。建议闭集改 `unit|requirement|split_md`，写进 §2.1 与 CHANGELOG。
- **m2 · `档位：`（tier）在 split 模式去向未定义**：`workflow_plan.py:100-125`、`:289-291`、`:342-344`、`task.json:1439-1440`、`workflow_causes.py:253-263`。建议写死不承接 + 理由，或加列/保留行。
- **m3 · `details` / 卡正文口径未定义**：`scripts/atlas_workflow.py:323-330` 落点模式无条件覆写 `details`，仅 `--tasks` 追加 `> 任务清单条目：{title}`；需定义 split 模式追加内容。
- **m4 · 提示面 / 文档面残留未列入范围**：`scripts/atlas_workflow.py:5,8-10,19,57,288-293,1311-1312`；`workflow_plan.py:35,240,312`；`docs/map/cli.md:19`；`docs/map/atlas-map.html:527,570,572`；`DESIGN.md:688/692`；`tests/test_canonical_consistency.py:348`。
- **m5 · 验证 / 发版面**：golden 逐文件 sha256 含 `.atlas/_support/workflow_plan.py`、`.atlas/scripts/atlas_workflow.py`、`.atlas/rings/facts/reference.md` ⇒ 必须**重录**四份 golden；CHANGELOG `[Unreleased]` 破坏性变更 + 升级须知；版本号与四轨 CI。
- **m6 · §4.5 留出验证三态未闭合**：需附 `git diff --name-only` + `closeout_derive.py` 原始输出与路径族映射。
- **m7 · §2.2 证伪条件 #1 与既有契约冲突**：把「卡间条目重复」列失败信号，但 `rings/facts/reference.md:536` / `shared/single-source.md:76` 明确 at-least-once 共担合法。改写为「每组条目 ID ∈ 同节点 items.md ∧ 条目并集被覆盖（漏领 WARN）」。
- **m8 · 归档落点未定义**：`resolve_requirement_argument`（`:990-1044`）、`logical_requirement_root_ref`（`:1181-1204`）、`rings/facts/reference.md:516`。
- **m9 · 预填与豁免路径交互未定义**：`workflow_plan.py:1331`、`workflow_verify.py:109-112`。
- **m10 · 预填 ≠ verify 干净**：`workflow_verify.py:184-191` 在预填后会立刻报「缺条目行（漏覆盖）」。
- **m11 · 既有 AC 漏领 WARN 去向未说明**：`workflow_plan.py:346-358` `_warn_unclaimed_acs` 在 split 模式的去留。
- **m12 · 漏领 WARN 的条目集合未定义**：本节点还是谱系并集；若取并集则新增 CHG 节点条目会让 base 的 split.md 报漏领（base items.md 冻结）。

---

## 三、结论

**需修订。** 必须修完 C1、M1–M6；Minor m1–m12 建议同批处理，其中 m1 / m4 / m5 / m6 属收口面硬要求。方向本身（拆解唯一来源回到需求落点、`--tasks` 真删）成立。
