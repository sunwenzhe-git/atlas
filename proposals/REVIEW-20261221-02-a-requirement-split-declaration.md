# REVIEW-20261221-02-a · RFC-20261221-02 独立评审（A 路，r1）

> 轮次：**r1** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md` 引用的仓内文件 + 用户确认的三条决定
> 事实基线：`HEAD = 04a347c` + 当前工作树（含未提交的撤回改动）

---

## 独立复述

### 这份方案提议做什么
把「需求如何拆成多张任务卡」的唯一真相源，从命令行旁路 `--tasks`（与需求落点无关的自由勾选清单）改为需求落点内的声明文件 `requirements/<slug>/split.md`（4 列表：组 / 条目 / 依赖 / 标题，条目列只写 `items.md` 的条目 ID 引用、不复制正文）。`plan --unit <ID> --requirement <落点>` 读 `items.md` + `split.md`：≥2 组 ⇒ 每组一张卡 `<ID>-01..NN`，1 组或无 `split.md` ⇒ 单卡 `<ID>`；校验条目 ID 真实存在（幽灵 ID ⇒ `PlanError`）、依赖组存在且不自依赖、成环（`_check_group_acyclic`）；未被任何组引用的条目 WARN；每组卡 `acs` = 组标题 + 条目原文提到的 AC、`affected_domains` 由 AC 反推，卡侧 `requirement-items.md` 预填该组条目与 `来源 = <落点>#<条目ID>`。同时**真删** `--tasks`（`plan`/`run` 参数、`scan_task_items`、`_parse_dep_tokens`、`_resolve_depends_on`、`_load_tasks_file`），单卡模式遇「依赖：」行的报错改指 `split.md`；多卡 DAG 骨架与「一张卡一次 verify/finish」复用不动。

### 按这份文档，现有系统如何工作
按文档描述：`plan --requirement <落点>` 恒定只出单卡（`workflow_plan.py:239`），不消费落点 `items.md`；`plan --tasks <清单>` 走另一通道（`:264-294`），由 `scan_task_items`（`:192`）认行首 `- [ ]`/`- [x]` 拆平级卡，清单与需求落点零对账、可写任意文本。于是同一需求两个通道语义割裂，`items.md` 被架空，违反 `single-source.md` §1/§45/§76。多卡骨架（`<unit>-NN`、`depends_on`、环检测 `:150`、dispatch 依赖门、孤儿报告与 `--prune-orphans`）与按卡 verify/finish 是已有能力，方案只换输入源。

---

## 1. 事实断言核验

| 文档断言 | 实况 | 判定 |
|---|---|---|
| `_support/workflow_plan.py:239` 「`--requirement` ⇒ 恒单卡」 | `:239` 是 docstring 行；真实分支在 `:265`、`:272`、`:307-321` | 事实成立，引用精度差（m1） |
| `:264-294` tasks_text 非空 ⇒ `scan_task_items` 拆平级卡 | `:265-294` 覆盖 scan → 多卡建卡 → `_resolve_depends_on` → `_check_group_acyclic` → `_warn_unclaimed_acs` | ✅ |
| `:192` `scan_task_items` 只认行首 `- [ ]` / `- [x]` | `def scan_task_items` @ `:192`，`TASK_ITEM_RE` @ `:36` | ✅ |
| `scripts/atlas_workflow.py:1346` / `:1402` = `--tasks` 参数 | 逐字命中 | ✅ |
| `shared/single-source.md:45` 旧源不得同时被消费 | `:45` 逐字命中 | ✅ |
| `shared/single-source.md:76` 落点模式条目正文只此一份 | `:76` 逐字命中（且写明「该节点自己的」`items.md`） | ✅ |
| `_requirement_item_exists` @ `:777`（谱系并集） | `:777-789`，遍历 `requirement_lineage_nodes` | ✅（判据弱于 verify，见 M9） |
| `_check_group_acyclic` @ `:150` | `:150-179` | ✅ 可复用 |
| `rings/facts/reference.md:538` §12.3 第 5 条 | 逐字命中 | ✅ |
| `docs/guide/quick-start.md:145` / `RUNBOOK.md:53` | 逐字命中 `--tasks` 指引 | ✅ |
| 「`tests/test_atlas_workflow.py` 中 26 个用 `--tasks` 的用例」 | 实测 26 个 `def test_*` 引用 `--tasks` | ✅ |
| 「删 `scan_task_items`/`_parse_dep_tokens`/`_resolve_depends_on`/`_load_tasks_file`」 | `_parse_dep_tokens` 同时是单卡守卫（`:299`、`:309`）；`_resolve_depends_on` 的 token 语义是组内序号 / `<unit>-NN`，与 split 组 id 不同构 | ⚠️ 与实现冲突（m2 / M4） |
| 隐含 `split_source` 字段 | 文档未提；实况 `scripts/atlas_workflow.py:352` 闭集 `tasks_file\|requirement\|unit`，测试 `:1420` 断言 `== "tasks_file"` | ❌ 遗漏（M6） |

---

## 2. 缺陷与风险清单

### Critical

#### C1 · 「能独立验证」在现有门禁下不成立；§2.4 的「靠现有 `verify --staged` 语义成立」是与 #110 相反的方向性错判

- **问题描述**：verify / finish 的作用域不是卡，是整个暂存区 / 全仓：
  - `scripts/atlas_review.py:326-347` `staged_candidate()` = `git diff --cached --raw`，无按卡 paths 收窄；
  - `scripts/atlas_workflow.py:727-731` 机制文档申报判决门吃 `_staged_files(root)`（全暂存面）；
  - `scripts/atlas_workflow.py:694-701` 工作树漂移门作用域 = 暂存区 ∪ 任务 paths；
  - `_support/workflow_finish.py:705 / 722-801` 新鲜度门 = 全仓非豁免未暂存/未跟踪 ⇒ `freshness_fail`；
  - `scripts/atlas_workflow.py:1445-1452` mutating 命令持仓库级 `WriteLock`。
- **RFC 原文**（§2.4）：「多卡共用暂存区一起审」靠现有 `verify --staged` 语义成立——而 `CHANGELOG.md:11` 记录维护者判定：两卡都暂存后再 verify 会跨卡污染验收范围且门不拦。
- **触发条件**：G1/G2 并行实现完 → 统一 `git add` → `verify --unit <ID>-01`：读到 `-02` 改动（范围污染）；`-02` 触及机制文档而 `-01` 未申报 ⇒ `mechanism_undeclared` FAIL rc1 扣预算；`-02` 暂存后又改 ⇒ `worktree_dirty` 暂停；任一卡未暂存完 ⇒ 其它卡 `freshness_fail`。
- **修改建议**：§2.4 显式约束「并行 = 实现期并行；verify/finish 必须暂存面只含本卡（逐卡 `git add` → verify → finish → 下一卡）」；删除「靠现有 `verify --staged` 语义成立」断言；跨卡暂存面隔离登记后置或按既有观察行升室判据处置。

#### C2 · `split.md` 条目来源与 verify 的「同节点领取」判据冲突（增量节点 / 归档落点未定义）

- **问题描述**：
  - RFC §2.1 幽灵 ID 校验走谱系并集（`_requirement_item_exists`，`:777-789` = base + 全部 changes + bugs）；
  - verify 的领取对账要求 `来源` 与 `requirement_root` 同节点：`workflow_verify.py:301-321`——`source_ref != card_node_ref` ⇒ 「拒绝同谱系跨节点冒领」，该条目不进 `claimed`；
  - 契约 `rings/facts/reference.md:530` §12.2 第 5 条「卡内 `来源` 必须与 `requirement_root` 指向同一节点，跨节点同 ID 不得冒领；条目存在性按谱系并集校验」；`shared/single-source.md:76`「条目正文只此一份 = **该节点自己的** `items.md`」。
- **RFC 缺口**：`split.md` 未定义增量节点（`changes/<CHG>` / `bugs/<BUG>`）与归档落点行为；而 `--requirement` 支持两者（`workflow_plan.py:1133-1178`、`:990-1044`）。
- **触发条件**：`plan --unit X --requirement <slug>/changes/CHG-...`，`split.md` 引用 base 的 `R-01` ⇒ plan 判存在、放行、预填来源与 requirement_root 不一致 ⇒ verify 吃「拒绝同谱系跨节点冒领」+「漏领条目」双 WARN，plan 不自愈。
- **修改建议**：二选一并写进契约（§12.2 第 5 条 + §12.3 第 5 条）：(a) `split.md` 只允许引用同一节点 `items.md` 的条目，幽灵 ID 判据改为同节点，跨节点引用 ⇒ `PlanError`；(b) 只允许 base 有 `split.md`，增量节点落点遇 `split.md` ⇒ fail-closed。归档落点读 `split.md` 口径写明。

### Major

#### M1 · 预填领取引用表与「已存在则跳过」冲突 ⇒ split.md 与卡侧真相分叉且永不自愈

- **证据**：`workflow_plan.py:1314-1339` `write_claim_items` 首行 `if path.exists(): return path`；`:1342-1349` 同款；`scripts/atlas_workflow.py:335` 调用面。
- **问题**：改 `split.md` 分组后重跑 plan：卡侧表保持旧组，verify 按卡侧表对账，plan 的漏领 WARN 按新 split.md 算 ⇒ 两侧永久分叉。
- **建议**：预填时把「组 id + 条目 ID 集合」指纹写进 `task.json`；重跑时指纹不符 ⇒ 覆盖机器预填行（保留人工追加行）或 fail-closed 要求显式刷新；RFC 写明重跑语义。

#### M2 · 档位（tier）在 split 模式无声明通道 = 能力失义未处置

- **证据**：`_parse_tier_token` 只从条目正文取值（`:97-125`，多卡 `:288-291`、单卡 `:331-333`）；`split.md` 只有 4 列、无正文列；预算门取值链 `_support/workflow_causes.py:253-263`（task 档位 → config 映射 → 全局缺省）。
- **问题**：`--tasks` 废除后「多卡按卡判档」失去宿主；`shared/global-rules.md` §11「退役三件套」要求失义项只有归位或明确作废两种处置。RFC §2.4/§3 未列 tier ⇒ 第四态。
- **建议**：加第 5 列「档位」（闭集 `小修/常规/大特性`，值域外 PlanError）或「明确不做」+ 后置账本登记/`DEF-` 引用。

#### M3 · `acs` 口径大概率得空，`none` 的合法性未评估

- **证据**：`_mentioned_acs`（`:344-345`）只在 `scan_known_acs`（`:48-73`）已知 AC 中筛；`items.md` 原文列是需求 PDF 逐字转录，通常不含 AC token。空 ⇒ `render_prd_markdown:373` 写 `atlas-acceptance: none`；`validators/validate_task_card.py:313-325` 裸 `none` ⇒ `card_none_fields_missing` / 需求有 AC 时 `card_none_illegal`；`atlas_check.py:107-109` 调度该器。
- **自相矛盾**：§2.4 写「条目↔域/AC 的映射要等执行器填完 `coverage-matrix.md` 才有」，却把 acs 交给「原文里提到的 AC」。
- **建议**：明确 acs 允许为空的后果与补齐路径，说明 `_warn_unclaimed_acs` 在 split 模式下的去留。

#### M4 · `split.md` 解析口径未定义（fail-closed 闭集缺失）

未定义项：表头按列名还是固定列序；缺列/多列/列名变体；条目列分隔符闭集；依赖列空标记闭集；重复组 id；条目列空的组；空表/只有表头/畸形表/围栏示例。建议全部钉成 `PlanError` 并写进 `rings/facts/reference.md` §12.3 第 5 条。

#### M5 · 组 id → 卡号映射靠行序，插入/重排会静默改靶

- **证据**：`write_task_card:1454-1459` 只对非 todo 卡的 `depends_on`/`title` 变化打 WARN，todo 卡静默改靶；叠加 M1。
- **建议**：split.md 显式写卡序号列，或按组 id 稳定排序并把映射持久化到 `task.json`，重跑映射漂移 ⇒ fail-closed 或响亮 WARN。

#### M6 · `split_source` JSON 契约未处置

- **证据**：`scripts/atlas_workflow.py:352` 闭集 `tasks_file|requirement|unit`；`tests/test_atlas_workflow.py:1420` 断言 `== "tasks_file"`。
- **建议**：定义新值（如 `split_file`），同步测试与消费方，CHANGELOG 记 JSON 契约变更。

#### M7 · 契约 / 文档 / 提示面遗漏清单（§3 只列 3 个文件）

| 遗漏面 | 证据 | 必须做什么 |
|---|---|---|
| 单源登记表 | `shared/single-source.md:7-39`、`:41-48` | 新增「需求拆解声明 = 落点 `split.md`（只持条目 ID 引用）」登记；`:76` 补 split.md 语义 |
| 契约条款 | `rings/facts/reference.md:530`、`:536` | 预填改变「谁写领取引用表」语义；同节点约束与 C2 一起改 |
| 决策行 + 宣称 sweep | `shared/closeout.md` 触发表 | `DESIGN.md` 新增决策行（含「被否：」）；按否决词全仓 grep 判宣称或历史锚 |
| 判据⑦ 否决词 | `tests/test_canonical_consistency.py:340-351` | 不要登记 `--tasks` 为否决词（历史 changelog/地图会立刻红）；走 closeout sweep |
| CHANGELOG | `shared/closeout.md` 步骤 5 | `[Unreleased]` 行 + 破坏性变更升级须知；`docs/guide/changelog.md` 由 release.py 生成 |
| 实现地图 | `docs/map/cli.md:19`（行数锚 1461 + 文案）、`docs/map/atlas-map.html:527/572`（行数 1528 + 文案）、`:570` | 行数锚由门判；文案人侧 sweep |
| CLI 文案 / 提示 | `scripts/atlas_workflow.py:5/8/9`、`:1345/1401`、`:288-293`、`:1311-1312`；`_support/workflow_plan.py:35/240/250/312` | 全量删除/改写 |
| 测试断言 | `tests/test_atlas_workflow.py:1390`、`:1562-1565` | 迁移同批改 |

#### M8 · 破坏性变更无迁移判据

`--tasks` 清单是采纳仓用户文件，删参数不删它；无自动迁移、无机器检测；RFC 需写升级须知 + 改写对照（清单条目 → split.md 行；「依赖：01」→ 依赖列组 id）。

#### M9 · 幽灵 ID / 漏领判据与 verify 索引口径未对齐

- **证据**：plan 侧 `_requirement_item_exists`（`:777-789`）= 正则 `^\|\s*ID\s*\|`（任意表）；verify 侧 `first_table(items.md, ("原文",))` 首列（`workflow_verify.py:57-75`、`:399-412`）；`validators/validate_increment_lineage.py:210-224` 另有总数声明门。
- **建议**：plan 复用 verify 的 `first_table` 同 needle，或把 items.md 形态契约写进 §12.3。

#### M10 · 落刀轮连带面未列具体锚值

- `tests/platform_skips.json` baselines 四轨 `collected=3486`、`accepted_skips=12`；
- `tests/fixtures/platform_collected/<四轨>.json` 必须按实时 `--collect-only` 整体重写（`ATLAS_TEST_ENV` 才跑）；
- `shared/gates.md` `〔数:用例数.test_atlas_workflow.py=236〕`；
- `tests/test_map_anchors.py` 行数声明 + 符号锚；
- golden `tree.files` 逐文件 sha256 含这两个 py ⇒ 必重录全部 scenario；
- `scripts/atlas_eval.py` 无 `--tasks`/`plan` 引用（0 命中）。

#### M11 · 发版面缺核销

RFC 无版本号 / 发版步骤 / 核销行；补发版核销节（`[Unreleased]` → 版本段、guide 镜像、golden 全量重录、`release.py` 凭据/等待逃生口、未提交改动同批边界）。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| m1 | `:239` 是 docstring 行，判据在 `:265/:272/:307` | `workflow_plan.py:239` | 改引判据行或加符号锚 |
| m2 | 「删 `_parse_dep_tokens`」与单卡守卫自相矛盾 | `:299`、`:309` | 保留检测器（可改名），只删清单解析 |
| m3 | 1 组 + 依赖列非空未定义 | §2.1 | 1 组时依赖列非空 ⇒ PlanError |
| m4 | 空条目列的组 | `workflow_verify.py:109-112` | PlanError，不产零领取卡 |
| m5 | items.md 缺失/零条目行为未写 | `_requirement_item_exists` 恒 False | 明确 plan 报错文案 |
| m6 | symlink / 目录 / 不可读判据缺失 | `_load_tasks_file`、`_valid_requirement_dir` 不识 split.md | 补同款判据 |
| m7 | 预填来源写法约束未写 | `SOURCE_REF_RE`、`logical_requirement_root_ref`、`领取条目数：待填` | 用逻辑活跃路径、计数写实际值 |
| m8 | 预填 claim 后 coverage-matrix 仍空骨架 | `write_coverage_matrix`、verify 双向差集 | 说明执行器仍须补矩阵行 |
| m9 | items.md 单元格含 `\|` 时 `first_table` 切分错列 | `workflow_verify.py:70` | plan 复用时同款限制写明 |
| m10 | `plan --paths` 对全组生效 | quick-start:145 | 明确按卡在 dispatch 传 |
| m11 | 落点状态=候选仍拆卡（只 WARN） | `atlas_workflow.py:224-231` | 保持 WARN，不加新门 |
| m12 | §4.5 留出验证三态留空 | `shared/closeout.md` 步骤 3 | 落刀前定三态并附原始命令输出 |
| m13 | RFC 未列用户确认门 | `shared/global-rules.md` §7 | 写明本轮触发人工确认门 |

---

## 3. 落地可行性与可逆性

- **可行性**：核心机制可复用，`--tasks` 调用点收敛；主要成本在领取引用表预填（M1）、同节点约束（C2）、解析闭集（M4）。
- **可逆性**：代码面可逆；`--prune-orphans` 会真删 todo 子卡，RFC 需显式写「孤儿默认只报告」；预填不可逆风险 ⇒ 先定重跑语义再落刀。
- **验收闭环**：补同节点约束、重跑漂移、畸形表/重复组 id/空条目列/symlink/不可读 fail-closed、tier 声明（若采纳 M2）用例；落刀四段对拍 + 全量 pytest + atlas_check + golden。

---

## 4. 结论

**需修订**（不可直接落刀）。先修 Critical C1、C2 与 Major M1–M11；方向本身（拆解唯一来源回到需求落点、`--tasks` 真删）成立。
