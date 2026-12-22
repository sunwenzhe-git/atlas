# RFC-20261221-02 · 需求拆分声明 `split.md` 与按声明拆卡（废除 `--tasks`）

- **状态**：**已定案（Accepted）· 可落刀**——r1 双评→…→r8 均「需修订」→ r9 复核**通过（无 Critical/Major，可落刀）**；落刀轮按 r9 Minor 建议补口径后实现
- **日期**：2026-12-21 · **owner**：@sunwenzhe
- **关联 issue**：`sunwenzhe-git/atlas#110`（§15 自感知上报）、`#111`（§15 自感知上报）
- **维护者已拍板（本 RFC 不再重开）**：① 拆分声明放 `requirements/<slug>/split.md`；② `--tasks` 废除（真删，非 deprecated）；③ 全部改完连同工作树未提交改动整体发版；④ 不改 verify/finish 按卡闸门与 freshness 作用域；⑤ 工作树上一轮撤回改动不得回退/丢弃；⑥ `acs` = 组标题 + 该组条目原文里提到的 AC（`_mentioned_acs`）——**输出集合收窄声明**：r9 `acs` 只保留过 `DOMAIN_AC_TOKEN_RE` 且 ∈ `known_acs` 的域级 token（方案层/非法词形过滤 + WARN），提取源不变、无新增推断，是对⑥输出集合的收窄而非推翻口径
- **演进车道**：**慢车道**（`_support/workflow_plan.py`、`scripts/atlas_workflow.py`、`rings/facts/reference.md`、`shared/single-source.md`、`DESIGN.md`、`docs/guide/quick-start.md`、`RUNBOOK.md`、`docs/map/*`）
- **评审留痕**：r1 双评 `proposals/REVIEW-20261221-02-a-…`（2C+11M+13m）· `-b-…`（1C+6M+12m）；r2 `-r2-…`（1C+5M+13m）；r3 `-r3-…`（0C+3M+9m）；r4 `-r4-…`（0C+3M+9m）；r5 `-r5-…`（0C+3M+9m）；r6 `-r6-…`（0C+3M+15m）；r7 `-r7-…`（0C+1M+16m）；r8 `-r8-…`（0C+2M+8m）；r9 `-r9-…`（0C+0M+12m，**通过**）
- **修订范围**：…；r8→r9 修 §2.1.2 否决词带进 CHANGELOG 镜像、split.md 入口提示扩全部模式、坏归档文案对齐、归档缺失分支/目录定位、0 卡判定改「先算产出 id 集」、dispatch 组优先同落点约束进规范正文、map `finish N 行` 锚、split 忽略档位行、首建 hint 块、sweep 命令与命中清单订正、同落点比较归一、双源探测次序、DEF add+drop 两步
- **撤回记录对账（r5-M3，2026-12-21）**：维护者上一轮撤回判定针对 **`--tasks` 旁路形态**（一个需求一张卡、不要机制）；本 RFC 的 **`split.md` 为维护者在 2026-12-21 本任务指令中的改判**（拆分声明进需求节点、`--tasks` 真删、不改 verify/finish 作用域）。撤回记录（`CHANGELOG.md` `[Unreleased]` 条、`duty-review/QUEUE.md` 归档区原话、`patches/project-wiring/agent-pointer.md` 一句前馈）按拍板⑤**原样保留、不回退不丢弃**；本 RFC 与 D229 记录现行方向，CHANGELOG 本批新增条目说明现行机制，不与历史撤回条对删。

---

## 1. 现象与取证

### 1.1 触发形态（抽象）

* **规则 / 环节**：`atlas workflow plan` 的拆卡输入通道与需求落点单源契约（`shared/single-source.md:45` / `:76` 与 §1 登记表）
* **触发时机**：一条大需求要拆成「能独立验证」的若干部分并行实现
* **具体行为**：
  1. 需求落点模式 `plan --requirement <落点>` **恒单卡**（`_support/workflow_plan.py:265`、`:272` 条件分支），不消费落点 `items.md`；
  2. `plan --tasks <清单文件>` 另收一份**与需求落点无关的自由勾选清单**（`:265-294`、`scripts/atlas_workflow.py:1346` / `:1402`），在 `items.md` 之外另立第二份拆解真相源；
  3. 同一需求两个通道语义割裂，`items.md` 被架空。

### 1.2 客观证据

```text
_support/workflow_plan.py:265-294   tasks_text 非空 ⇒ scan_task_items 认行首 - [ ] 拆平级卡
_support/workflow_plan.py:192       scan_task_items：只认行首 `- [ ]` / `- [x]`
scripts/atlas_workflow.py:1346/1402 p_plan / p_run 的 --tasks 参数
shared/single-source.md:45          旧源不得同时被消费
shared/single-source.md:76          落点模式：条目正文只此一份 = 该节点自己的 items.md
_support/workflow_verify.py:301-321 来源路径必须与卡 requirement_root 指向同一节点；跨节点拒绝
rings/facts/reference.md:530        §12.2 第 5 条 同节点领取
_support/workflow_plan.py:777-789   _requirement_item_exists = 谱系并集（仅关系/关联检查用）
scripts/atlas_review.py:326-347     staged_candidate = git diff --cached 全暂存区（不按卡收窄）
_support/workflow_finish.py:148-239 封口门：暂存集 ≠ 实审集 ⇒ scope_stale
_support/workflow_finish.py:703-801 新鲜度门：全仓非豁免未暂存/未跟踪
_support/guarded_continuation.py:187-218 + scripts/atlas_workflow.py:1445-1453 仓级写锁
```

---

## 2. 决策与权衡

### 2.1 核心定案

**拆解的唯一来源 = 当前需求节点的拆分声明 `split.md`；`--tasks` 真删。**

#### 2.1.1 `split.md` 位置、形态与校验

- **位置（每节点一份，与 `requirement.md` / `items.md` 同目录）**：base 落 `requirements/<slug>/split.md`（维护者拍板 ①）；增量节点落 `<base>/changes/<CHG-id>/split.md` 或 `<base>/bugs/<BUG-id>/split.md`；归档节点按 `resolve_requirement_argument` 解析到归档实体后读同目录文件（归档不可变，只读）。**不向 base 回退查找**：增量节点无自己的 `split.md` ⇒ 单卡。
- **节点约束**：`split.md` 条目 ID **必须存在于同一节点自己的 `items.md`**（用 `_support/workflow_verify.first_table(..., ("原文",))` 首列 ID，**`rows[1:]` 跳过表头**，与 verify `:405-412` 同款——函数内惰性导入，`first_table` 原样不动，`workflow_finish` / `workflow_progress` 导入面不变）；**跨节点 ID ⇒ `PlanError`**（报错文案只读搜 `requirement_lineage_nodes` 指出来源节点，如「该 ID 位于 `<node>`，本落点卡不得跨节点领取」）；不再用谱系并集 `_requirement_item_exists` 做 split 校验（它只继续服务关系/关联检查）。预填 `来源 = <logical_requirement_root_ref(root, req_root)>#<条目ID>`；逻辑路径含空白或 `#`、**或条目 ID 含空白/`#`** ⇒ `PlanError`（`SOURCE_REF_RE` 要求 `\S+#\S+`，`a#b#c` 会被错切）。
- **`items.md` 解析口径**：与 verify 共用 `first_table`（首张表头含「原文」的表，首列 ID，**不认 `\|` 转义**——既有局限在契约改动面注明），并按表头单元格含「原文」定位原文列索引（与 verify `_parse_claim_rows` 的 `src_idx` 同款）；缺「原文」列 ⇒ `PlanError`；`split.md` 用**独立新解析器**（见下），两者不共享转义口径。
- **表格契约**：Markdown 单表，表头逐字等于 `组 | 条目 | 依赖 | 标题`（4 列固定）；读取用 `utf-8-sig`（BOM 不算内容）；先 `strip_fences` 再解析；候选表 = 表头逐字等于该 4 列的表，**≥2 张候选表 ⇒ `PlanError`**；唯一候选表必须紧跟分隔行（`| --- | --- | --- | --- |` 变体）；数据行 ≥1；每行恰 4 个单元格；split.md 解析支持 `\|` 转义（未转义 pipe 切列后列数≠4 ⇒ `PlanError`）；缺表头 / 缺分隔行 / 0 组 / 空表 / 畸形行 ⇒ 一律 `PlanError` exit 2。文件不存在 ⇒ 单卡（现状）。文件存在但 symlink / 目录 / 不可读 / 非 UTF-8 ⇒ `PlanError` exit 2。
- **组 id**：`^[A-Za-z0-9][A-Za-z0-9._-]{0,15}$`；重复组 id ⇒ `PlanError`。
- **条目列**：空 / `—` / `-` ⇒ `PlanError`；否则按 `[，,、;；\s]+` 切分 → 必须 ≥1 个 ID；组内重复去重保序；同一条目跨组引用允许（at-least-once 共担合法，`rings/facts/reference.md:536`）；不存在的 ID（幽灵）⇒ `PlanError`。
- **依赖列**：空 / `—` / `-` ⇒ 无依赖；其余按同一分隔符切 token，每个 token 必须是已声明组 id、不得自依赖、去重保序；未知组 / 自依赖 ⇒ `PlanError`；成环 ⇒ `PlanError`（复用 `_check_group_acyclic`）；1 组时依赖列非空 ⇒ `PlanError`。
- **标题列**：去首尾空白并 `_plain_title` 归一；空 ⇒ `PlanError`；「不复制其他单元格/条目正文」为人读纪律（机器不判）；标题可含 AC token（该组 AC 声明通道）。
- **漏领 WARN（节点级）**：`split.md` 存在时枚举**同节点** `items.md` 条目 ID；未被任何组引用的 ID ⇒ `WARN（拆分声明）: items.md 条目未被任何组引用：<IDs>`（stderr，不置红）。与 verify 的**谱系级**漏领（`workflow_verify.py:399-423` 跨 base + 增量节点并集对账）口径不同：plan 只保证本节点的声明完整，verify 负责全谱系覆盖对账。`items.md` 缺失且 split 有条目 ⇒ 幽灵校验 `PlanError`。
- **不做**：不猜域/AC 映射、不自动拆组、不读 `--tasks` 清单、不兼容旧清单格式。

#### 2.1.2 建卡、预填与重跑

> **扫面禁词声明**：本节及 §3/§4.5 中一切面向 `CHANGELOG.md`、`docs/**.md`、`shared/*.md`、`README.md` 的措辞一律避开连续串「旧清单通道」（该否决词仅允许出现在 DESIGN D229 与 `VETO_WORDS`；否则发版后 `docs/guide/changelog.md` 镜像进判据⑦扫面必红）。CHANGELOG 用「已废清单通道」等替代。

- 组数 N 与卡号：N≥2 ⇒ 按表格行序 `split.md` 组 → `<ID>-01..NN`（位置派生；组 id 为稳定身份，`split_group` / `split_entries` 写入 `task.json`）；N==1 ⇒ `<ID>`（仍是 split 组卡语义：不写 tier、不跑单卡「依赖：」守卫）；无 `split.md` ⇒ 单卡 `<ID>`（现状）。`depends_on` = 依赖组映射后的卡号。
- **N==1 口径（r2-m2 / r8-m2）**：只要 `split.md` 存在即走组卡路径——`tier` 不写 `verify_attempts_tier`；`requirement.md` 正文的行首 `依赖：` 不触发单卡守卫（split 表是唯一依赖来源）；**split 模式不解析 `requirement.md` 的行首「档位：」行（含空值/值域外也静默忽略，登记为行为变更；单卡模式仍 fail-closed）**。
- 卡字段：
  - `title` = 组标题（`_plain_title` 后）；
  - `acs` = `_mentioned_acs(组标题 + "\n" + 该组引用条目的 `items.md` 原文列文本, candidates=known_acs)`（按维护者给定的提取源）；`affected_domains` = `_infer_domains(acs)`；
  - `details`（落点模式）：`requirement_pointer_text(req_rel)` + `\n> 拆分声明组：<组id>（<标题>）`（不复制条目正文；无 split 时只写指针）；`requirement_root` = `logical_requirement_root_ref(root, req_root)`。
  - **`acs` 空值后果（r3-M1 / r4-m3/m4/m8 修订；按维护者提取源口径，不新增推断）**：提取源固定 = 组标题 + 该组引用条目的 `items.md` 原文列文本；**`requirement.md` 确认稿的 AC 责任列不参与提取**。候选集 = `scan_known_acs(root)`（产品事实/PRD 目录 rglob：`lay.facts_dir` + legacy `assets_root/prd`）；**确认稿新声明、尚未沉淀进产品事实/PRD 的 AC，即使写进组标题也不会命中**。**根集差异（r5-m3 / r6-m7）**：`scan_known_acs` 是 rglob 无深度限、`AC_RE` 无边界/2–3 位/多段；校验器 `_prd_ac_tokens`（`validate_task_card.py:116-131`）只扫 `facts/*.md` / `prd/*.md` / `*/facts/*.md` / `*/prd/*.md`（深度 ≤2）且存在性正则 `\bAC-[A-Z][A-Z0-9_]*-\d{3}\b`（`:129`）——深层文件或正则口径差导致 plan 认的 AC 校验器可能判 `card_acceptance_absent`（例：`AC-HOME-0012` 被 plan 截断风险）。组标题 AC token 词形须为 `AC-<DOMAIN>-NNN`（3 位；`DOMAIN_AC_TOKEN_RE` @ `validate_task_card.py:30`）且已在已知 AC 集合。**双源 WARN（r6-M2/r6-m7/r7-m6/m7/m8）**：对**组标题与 items.md 原文列两个源**，用比 `AC_RE` 更宽的探测正则 `AC_LOOSE_RE = \bAC-[A-Za-z0-9][A-Za-z0-9_-]*-\d+[A-Za-z0-9_-]*\b` 提取 token（首段含数字，覆盖 `AC-2FA-001` 等数字开头域，r9-m4）；任一 token 不匹配校验器合法词形（`DOMAIN_AC_TOKEN_RE` 或 `AC-(?:SOLUTION|CONTRACT)-\d{3}`）或不在 `known_acs` ⇒ `WARN（拆分声明）: AC <token> 词形非法或不在产品事实/PRD 已知 AC（来自 <组标题|items.md 原文列>；不计入 acs）`。**`scan_known_acs` 的 `AC_RE` 加 token 边界**（`(?<![A-Za-z0-9_-])…(?![A-Za-z0-9_-])`）防止 4 位 token 被截成 3 位（`AC-HOME-0012` 不再产出截断 `AC-HOME-001`），双源探测对截断/长 token 直接 WARN。**`acs` 过滤（对用户拍板⑥输出集合的收窄，提取源不变、无新增推断）**：只保留通过 `DOMAIN_AC_TOKEN_RE`（域级 3 位单段）且 ∈ `known_acs` 的 token；**`AC-SOLUTION-NNN`/`AC-CONTRACT-NNN` 方案层 token 不进 `acs` 并 WARN**（需在 `solution.md` 的 `acs:` 投影声明，否则 `card_acceptance_out_of_scope`）；非法词形 token 一律从 `acs` 过滤掉，避免成员仓恒红。**`_warn_unclaimed_acs` 排除已被双源探测标记为非法/未知的 token**（**调用次序写死：双源探测先跑、标记集后传入 `_warn_unclaimed_acs`**，r8-m6；避免对同一 token 给出「在组标题点名」的矛盾建议）。**逃生口（r7-m15 / r9-m12）**：(a) 该条目不入任何组（漏领 WARN 承担）；(b) 先在产品事实把 AC 编号迁到 3 位单段形态（存量迁移另案）；(c) **不写 `split.md` 退回单卡仅规避 split 过滤，不规避校验器词形判据——非法词形 AC 在单卡同样 `card_acceptance_invalid`**；(d) 深层 facts（深度 >2）导致 `card_acceptance_absent` 时把 AC 抄进 `facts/*.md`/`*/facts/*.md`。校验器失败码分列：词形违规 `card_acceptance_invalid`（`:331-334`）、域级 token 不存在 `card_acceptance_absent`（`:343-347`）、方案层投影外 `card_acceptance_out_of_scope`（`:350`）。组标题与引用条目原文均无命中 ⇒ `acs=[]`，`render_prd_markdown` 写 `atlas-acceptance: none`；**普适后果**：finish 的 E2E 关联门对无 AC 卡记 `SKIP`（`workflow_finish.py:646-648`）、`affected_domains` 为空、dispatch 最小注入变窄（`workflow_dispatch.py:94-102`）；**校验器面**：`validate_task_card.py:313-325` 仅在成员仓调度（每卡需 `solution.md` 指针，`:296-310`；`atlas_check.py:107-109` 前置 `.atlas/tasks` 存在）会要求 `none(reason=…;owner=…;due=…)` 或 AC 并判红。**作者路径（唯一）**：把符合词形且已沉淀的 AC token 写进 `split.md` 的**组标题**（新文件可自由写）；**禁止为补 AC 改写 `items.md` 原文列**（逐字转录/base 冻结，`rings/facts/reference.md:514`）。**AC-less 组卡在成员仓不可用**；`prd.md` 每次 plan 整份重写（`workflow_plan.py:1426`），执行器手改 `atlas-acceptance:` 会被下一次重跑覆盖，不得作为补齐通道。`_warn_unclaimed_acs` 保留，文案改为 `WARN（拆分声明）: 确认稿提到的 AC 未被任何组认领：…（split 提取源 = 组标题 + items.md 原文列；确认稿 AC 责任列不参与，请在组标题点名）`。以上写入 §4.5 残留风险与升级须知。
- **`requirement-items.md` 预填/重写（r2-M1 / r3-m6/m7 修订）**：
  - 首次创建（r8-m3）：含既有骨架 hint 块（含 `不承接需求条目` 豁免标记文案，既有 verify 全文含标记副作用同原骨架）+ 表头 + 该组条目行 `| <ID> | <逻辑落点>#<ID> |` + `领取条目数：<N>`；`领取条目数：` 优先级规则同下（豁免标记行保留原样）。
  - **机器行判据（不依赖 prev 字段）**：表格行恰 2 列且 `来源` 逐字等于 `<逻辑落点>#<该行ID>` ⇒ 机器行（可替换/删除）；其余行（自定义来源 / 3 列以上 / 表外文本 / 豁免行）一律视为人工行**原样保留**；同 ID 已有人工行 ⇒ **不再补机器行**（避免同 ID 双行）；新条目行补入；表外层与注释逐行保留。prev 无 `split_entries`（存量卡或非 split 首次转 split）时按此形态判据仍能识别旧机器行，避免分叉。
  - **`领取条目数：` 行优先级**：含 `不承接需求条目` 豁免标记的行原样保留；其余 `领取条目数：` 行更新为当前总行数；无该行则追加。**该行是人读派生值（无机器消费者；verify 只判全文是否含 `不承接需求条目` 标记）**。注：骨架 hint 行含该标记属既有行为（`workflow_verify.py:51,109-112` 按全文含标记判零领取豁免），split 预填行数恒 ≥1 不受影响；契约改动面点明该既有副作用。
  - **读取保真（r7-m14）**：解析失败 / 表结构不符（找不到 `| ID | 来源 |` 表等）⇒ **不覆盖原文件 + stderr WARN**；仅替换机器行与 `领取条目数：` 行，其余行（编码 UTF-8、换行、尾随空行、注释、豁免行）逐行保真。文件不存在或无可解析表且未存在文件 ⇒ 按模板写新文件。非 split 落点模式维持既有「已存在不覆盖」骨架行为。
- **非 split 重跑继承（r2-M1 修订）**：`write_task_card` 在 `prev` 有 `split_group` / `split_entries` 而本轮无 split 时（如 `plan --unit X` 不带 `--requirement` 或落点无 `split.md`）：meta 沿用 prev 的 `split_group` / `split_entries`（与 `paths` 同款继承）并 stderr `WARN` 点名「本轮无 split.md 声明，沿用既有拆分归属」；`details` 在 `effective_root` 来自 prev 时保留 `> 拆分声明组：<prev_group>（<title>）` 行，不覆写丢组行。
- **重跑漂移与组序纪律（r2-M1 / r3-m5 / r5-m2）**：已有卡的 `split_group` 或 `split_entries` 与本轮不同 ⇒ stderr `WARN` 点名卡号与差异（todo 与推进卡都提示；状态单调保留）；`title`/`depends_on` 变化沿用既有非 todo WARN。**组序 = 卡号位置派生**：插组 / 重排会让其余组卡号平移——**位置 id 被复用时 `write_task_card` 就地覆写同 id 卡 `prd.md` / `task.json`（`status`/`created_at`/`paths` 继承），`dispatch.md` / `work/` / `attempts.jsonl` / `coverage-matrix.md` 原地留存 ⇒ 在途卡被静默改派给另一组**（WARN 只点名不拦停）；旧末尾位置成孤儿、新位置成空骨架。作者纪律成立为硬纪律：**`split.md` 定稿后再 plan；在途不插组、不重排**（写入契约与升级须知）。
- **无 `--requirement` 重跑护栏（r2-M2 / r3-m8 / r4-m1 / r5-m9 / r6-m3）**：`plan --unit <ID>` / `run --unit <ID>` 未给 `--requirement` 且账本存在活跃 `<ID>-NN` 子卡 **或** 活跃 `<ID>` 卡的 `task.json.split_group` 非空（含 N==1 split 卡）**或** 同 unit 已归档组卡（`<ID>-NN` 归档卡已存在，防复活已收口节点）⇒ **`PlanError` exit 2**（`plan --dry-run` 同样拦截；**`run --dry-run` 在 `cmd_run` 开头 `return 0` 短路不经 `cmd_plan`，护栏不生效**；文案：「unit 存在 split 组卡/已归档组卡；重跑请带 `--requirement <落点>`（split.md 拆卡）」），防伪单卡/防清空 N==1 组标题 AC。给了 `--requirement`（直填文本/文件，无 `split.md`）是显式需求内容而非伪卡：照常执行，但有活跃 `<ID>-NN` 子卡时写卡前 `WARN`（旧子卡将列孤儿）。
- **组卡推进与已归档子卡（r4-M2 / r5-M2 / r5-m9 / r6-m1 / r6-m2 / r6-m4）**：split 模式重跑 plan 时，本轮组卡 id 若已在归档命名空间 ⇒ **比对归档卡 `task.json.split_group` 与本轮该位置的组 id**：**归档卡 `task.json` 缺失/不可读 ⇒ 第三分支 `PlanError`：坏 JSON ⇒「归档区账本损坏（`atlas workflow status --all` 可复现），请先修账本」；缺 `task.json` ⇒ 直接点名归档卡目录（按 id 在 `archive/**/<ID>/` 唯一解析——含月份层与扁平层 `archive/<ID>/`；**多命中 ⇒ 显式 `PlanError` 点名全部命中目录**，不依赖既有 reserved set 语义，r9-m2）并说明 `status --all` 看不到无 task.json 的目录（r7-m3 / r8-m7）**；JSON 可读但缺 `split_group`（旧清单通道归档产物）或组 id 不一致 ⇒ `PlanError` exit 2，**报错分两支**（缺 `split_group` = 旧清单通道归档产物，请换 `--unit` 或该 unit 不再拆卡；组 id 不一致 = `split.md` 重排/插组，请恢复组序）；相等但 `split_entries` 不等 ⇒ `WARN（拆分声明）` 点名差异并保持跳过（归档卡不可改，条目变更不重投）；全等 ⇒ **跳过不重建**（stderr `WARN（拆分声明）: <id> 已归档，跳过重建`；`--json` 增 `archived_skipped` 列表）。**N==1（卡号 `<ID>`）撞归档 ⇒ 保持既有 exit 2（不静默跳过）**；本轮全部组卡都被跳过（产出 id 集为空）⇒ **exit 2** 并明确「本轮产出 0 卡（全部组已归档）」——**判定在 `write_task_card` 循环与 `_prune_orphan_cards` 之前：先由 `tasks` 减去归档跳过集算出本轮产出 id 集，为空即 exit 2；`created` 仅用于输出（`--dry-run` 0 卡判定照跑）；归档跳过集先算、既有 reserved 检查只对非跳过 id 生效（N==1 与无 split 单卡仍走原 guard；r7-m4 / r9-m7）**；**无 split 的单卡仍保留既有归档命名空间禁止重建 guard（exit 2）**。逐卡推进路径 = `dispatch --unit <ID>`（组前缀取首个可执行子卡）→ `verify --unit <ID>-NN` → `finish --unit <ID>-NN`；子卡归档后仍可带 `--requirement <落点>` 重跑 plan 只更新未归档组卡。`cmd_run` 的 `--requirement` 重跑串因此仍可执行；**`dispatch` 不带 `--unit` 的自动派发看不到归档依赖（`get_next_runnable_task` 用 `load_tasks` 不含归档）——本轮同步修 `get_next_runnable_task`：`completed_ids` 取含归档任务的 completed 集，候选只取活跃卡；`load_tasks` 遇归档区坏账/重复 ID 抛 `PlanError` 时回落仅活跃集并 stderr `WARN`（不令自动派发从可用变 die；**文案按归档区/活跃区分流：仅 `include_archived=True` 失败打归档文案并说明 `dispatch --unit` 同受影响、需先修归档区（`status --all` 可复现）；活跃集失败单独文案（r9-m8）**，r7-m1）**。
- **单↔多卡转换与孤儿（r3-M2 / r4-M1 / r4-M3 / r5-M1 / r5-m4）**：`_prune_orphan_cards` 扫描面扩到 `^<ID>$` 与 `^<ID>-\d+$`。**删除守卫按形态判（不新增「落点卡恒守卫」的死锁）**：既有守卫（`dispatch.md` / `deferred.md` / `attempts.jsonl` / `work/` / 坏 `task.json`）之外，**只扫表格分隔行之后的数据行**（表头/注释/表外文本不参与）：`requirement-items.md` 若 `task.json.split_entries` 缺失 ⇒ **任何数据行都算人工行（保守保护）**；`split_entries` 存在时，含非机器行（非 `2 列且 来源 == <逻辑落点>#<该行ID>`）或行 ID 集 ≠ `split_entries` 即保护；直填模式 4 列 `原文` 表的数据行同样保守保护；`coverage-matrix.md` 若含**任何数据行**即保护；纯骨架 / 仅机器预填行不算人工产物，todo 且无守卫时 `--prune-orphans` 可删（默认仍只报告不删）。**base 卡（`<ID>`）同规则**：单→多转换后旧 `<ID>` 卡进孤儿报告；若为纯机器骨架 todo（无人工行/无守卫）可由 `--prune-orphans` 删除，否则保护并 WARN 点名（不静默删）。**base 卡被保护时的可执行处置路径（按节点类型分流，r6-M1）**：初始需求节点 = `finish --unit <ID> --force`（跳过 review 存在性检查；仍过 E2E / 新鲜度 / P2 写链禁 force 等既有门）；**变更/缺陷节点不得用 `finish --force`**（`_finish_change_backflow` 与 `bug_check applicable` 的 `check_task_review_passed` 不受 force 门控，必 `no_review_report` exit 2）⇒ 改为「原地把 `task.json.status` 置 `completed`（操作留痕）→ 跑 `atlas workflow archive --unit <ID>`」——`archive_task` 提供归档目标链 symlink 拒绝 / 越界 / 目标已存在 / fsync 保护（源卡目录 `t_dir.is_symlink()` 本轮补断言）；**索引跟迁**：本轮给 `cmd_archive` 在 `archive_task` 成功后补调 `_reindex_archived_card(root, t_dir, info)`（与 `finish_task:1474` 同款，旧活跃路径出索引、归档路径入索引；否则 commit 会把同 ID 双份卡写进树 ⇒ `load_tasks` 重复 ID `PlanError`）；人工替代亦须 `git rm -r --cached` 旧路径 + `git add -A -- .atlas/tasks/archive`（**必须 `mv` 不得 `cp`**——否则 `load_tasks` 重复 ID `PlanError`）；**若已存在同 ID 双份卡，先人工清重复再 archive**；手工/越门处置**跳过** `e2e_precondition` / `structure_freshness` / `governance_precondition` 落盘、`extract_deferred_findings` 与 `_run_impact_reconcile`（已知代价，写进 §12.4① 契约与升级须知）。**孤儿跨需求保护（r6-m8 / r7-m2）**：`requirement_root` 用 `normalize_requirement_ref` 归一后比较；孤儿 `requirement_root` 存在且与本轮落点（本轮给了 `--requirement` 落点）不同 ⇒ 一律保护并 `WARN`（不删）；**本轮无落点（`--unit` / 直填）时不做 `requirement_root` 跨需求保护**（只按 id + 形态守卫判）；孤儿无 `requirement_root` ⇒ 不算跨需求。**`dispatch --unit <ID>` 错靶修复（r7-m5 / r9-m6）**：三态写死——base 卡不存在 ⇒ 直接组解析；组卡与 base 卡 `requirement_root` 归一后相同（两侧均空视为相同）⇒ 优先按组前缀解析；单边空或归一后不同 ⇒ `PlanError` 点名两个落点；`cmd_run` 取组内 active 同口径。本轮无 `split.md` 而现有活跃 `<ID>-NN` 子卡存在 ⇒ 写卡前 `WARN（拆分声明）` 点名「本轮只生成单卡 `<ID>`，旧子卡将列为孤儿」。
- **同落点其他活跃卡 WARN（r2-M2 澄清 / r8-m5）**：`requirement_root` 用 `normalize_requirement_ref` 归一后比较；按**本轮实际产出卡 id 集合**判断——同一落点已有活跃卡不在本轮产出集合内且不属于 `<ID>` / `<ID>-NN` 命名（即来自其他 `--unit`）⇒ `WARN（拆分声明）` 点名（不拦停；覆盖对账归 verify）。同 unit 旧卡由孤儿报告负责。
- **`split_source` JSON 闭集（r2-m3）**：`unit | requirement | split_file`——`split_file` = 本轮消费了 `split.md`；`requirement` = 给了 `--requirement`（落点或直填）且未消费 split.md；`unit` = 未给 `--requirement`。删除 `tasks_file`。
- **提示面（r3-m9）**：split 模式 plan 收尾与 dispatch 提示改为「`requirement-items.md` 已按 `split.md` 预填；开工前补全 `coverage-matrix.md` 四列覆盖」。无 split 时：**本轮未消费 `split.md` 的 plan 收尾无条件提示（全部模式，统一 stderr 覆盖 `--json`，不污染 stdout JSON）**——**落点模式**：「如需拆卡，请在本节点写 `split.md`（表：组 | 条目 | 依赖 | 标题；条目只引用本节点 `items.md` 的 ID）」；**直填模式与无 `--requirement` 模式**：「如需拆卡，请改用 `--requirement <需求落点>` 并在该节点写 `split.md`（表：组 | 条目 | 依赖 | 标题；条目只引用本节点 `items.md` 的 ID）」（r8-M2：指针段开工行无 `--requirement`，最常见入口必须拿到入口提示；不受排版标记数门控；采纳仓只装 `shared/ + rings/ + scripts/ + _support//patches`，quick-start 不算可达面）；含排版标记时另保留排版提示：**落点模式**文案指 `split.md`；**直填模式**改为「如需拆卡，请改用 `--requirement <需求落点>` 并在该节点写 `split.md`」；split 已存在时两提示都抑制。
- **`--tasks` 全量删除**：
  - `scripts/atlas_workflow.py`：删除 `--tasks` 参数（`plan` / `run`）、`_load_tasks_file`、`cmd_plan` 的 `tasks_text` 分支与文案、`cmd_run` 重跑串 `--tasks`、模块 docstring / argparse help 的 `--tasks` 与「恒单卡」旧描述、`scan_task_items` 导入；`--requirement` help 改「文本 / 文件 / 需求落点（落点节点含 `split.md` 时按声明拆组卡）」；`split_source` 新闭集；提示同 §2.1.2。
  - `_support/workflow_plan.py`：删除 `scan_task_items`、`TASK_ITEM_RE`、`_parse_dep_tokens` 的 token 解析、`_resolve_depends_on`、`decompose_requirement` 的 `tasks_text` 参数与文档；**保留单卡「依赖：」行守卫**（最小行首检测器 `^\s*依赖[:：]`；无 split 的单卡模式命中 ⇒ `PlanError`，文案改指「需求节点的 `split.md` 拆分声明」）；新增 split 解析/校验、`write_claim_items` 预填/保留人工行、`write_task_card` split 继承/漂移 WARN。
  - **档位（`档位：`）去向（r2-m2/m10 / r6-M3 定案）**：`split.md` 固定 4 列、不设档位列；split 组卡不写 `verify_attempts_tier`，新组卡预算回落全局缺省；单卡正文「档位：」保留。**`write_task_card` 把 `verify_attempts_tier` 加进 prev 继承清单（与 `paths` 同款，`_support/workflow_plan.py:1428-1452` 现码无继承）⇒ 在途旧卡已写 task.json 的 tier 重跑后保留**；新建 split 组卡无 prev 才回落全局缺省（默认 2）；**非 todo 卡 prev tier 与本轮 meta tier 不同（含本轮显式改值）⇒ stderr WARN（r7-m12）**。落 DEF dropped 条目（`surfaces=["规则","输入链"]`、`closeout.kind="accept"`、`reason` 写明维护者固定 4 列与单卡档位保留）。
  - **`--paths`**：仍对全组生效；按卡范围在 dispatch 传 `--paths`。
  - **迁移**：无自动迁移与机器检测；CHANGELOG 升级须知给对照（清单 `- [ ]` → `split.md` 组行；「依赖：01」→ 依赖列组 id；重跑必须带 `--requirement <落点>`；`--tasks` 现为 argparse unrecognized arguments exit 2；**已废清单通道归档的 `<ID>-NN` 卡无 `split_group`：撞归档 id 时 exit 2，处置 = 换 `--unit` 或该 unit 不再拆卡**；新建 split 组卡不写 tier 回落全局缺省 2，**在途旧卡已有 `verify_attempts_tier` 由 write_task_card 继承保留**；非法词形 AC 被过滤出 acs + 双源 WARN，逃生口 = 条目不领或先迁移产品事实 AC 编号）。

### 2.2 最强反方、证伪条件与验收边界

* **最强反方**：`split.md` 仍是人写声明，是否只是把 `--tasks` 换位置？
  - **回应**：条目正文只在同节点 `items.md`；`split.md` 只有 ID 引用、同节点逐 ID 校验、依赖组 id 图校验、漏领 WARN；不是第二份正文。
* **证伪条件**：
  * `discriminating_check{command: "plan --requirement <落点> 后逐卡读 requirement-items.md 与 task.json", expected_if_false: "出现 ID 不在同节点 items.md、来源节点 ≠ requirement_root 节点、或漏领无 WARN ⇒ 拆分声明未对齐单源"}`
  * `discriminating_check{command: "split.md 写幽灵条目 ID R-99 跑 plan", expected_if_false: "返回 0 或产出卡 ⇒ 校验未生效（应 PlanError exit 2）"}`
  * `discriminating_check{command: "split.md 引用另一节点（changes/）条目 ID 跑 plan", expected_if_false: "返回 0 ⇒ 同节点约束未生效（应 PlanError exit 2）"}`
  * `discriminating_check{command: "split.md 改为 symlink / 畸形表 / 空表 / 多候选表跑 plan", expected_if_false: "返回 0 或静默退成单卡 ⇒ fail-closed 未生效"}`
  * `discriminating_check{command: "已有 <unit>-NN 活跃子卡时跑 plan --unit <unit>（无 --requirement）", expected_if_false: "返回 0 并写出伪单卡 ⇒ 护栏未生效（应 exit 2）"}`
  * `discriminating_check{command: "无 --requirement 且无排版标记跑 plan --unit <unit>（或直填文本 plan）", expected_if_false: "stderr 不含 split.md 入口提示（含『改用 --requirement <需求落点>』/落点『在本节点写 split.md』）⇒ 入口提示可达性失效（R8-M2）"}`
* **验收边界（用户拍板不改 verify/finish 作用域；r2-C1 / r3-M3 修订为可执行表述）**：
  - **同一工作树唯一可执行约定 = 「全部写完 → 统一暂存（`git add` 全部业务改动）→ 逐卡交错 `verify A → finish A → verify B → finish B`」**；**禁止先全量 verify 再逐个 finish**——变更/缺陷节点 verify 会自动暂存回推产物、finish 会暂存写回产物，后一张卡在其之后 verify 才能把新暂存集纳入 `review_scope`；先全量 verify 会被后到的暂存产物判 `scope_stale`。
  - 后果如实声明：每张卡 `verify` 的审查候选 = **全暂存区**（`review.json.review_scope.files` 含其他卡路径，不按卡收窄），跨卡污染存在但不新增门；**跨卡污染可致本卡 verify 判红并扣本卡预算**——机制文档申报判决门吃全暂存面（`_staged_files(root)`），他卡触及机制篇未申报 ⇒ 本卡 `mechanism_undeclared` FAIL rc1 + charged，且 `mech-declares.md` 按整卡有效（可能误伤）；若只暂存单卡而其他业务改动未暂存/未跟踪，`finish` 新鲜度门必 `freshness_fail`；同树并行会话还会撞仓级写锁 exit 2。**本轮不承诺逐卡独立验证**。
  - 要「暂存面只含本卡」需其他卡改动不在该工作树（独立工作副本 / 分支），属在案未验证路径、不在本轮（不宣称可用）。
  - 指针段与 quick-start 的并行边界段已按维护者上一轮判定撤回（未提交改动保留，不重新写回）；本约定落本 RFC 与 `rings/facts/reference.md` §12.3 第 5 条。
  - 边界观测（非修复宣称）：两卡改动统一暂存后 `verify --unit A`，读 `review.json.review_scope.files` 是否含 B 路径；含 ⇒ 与上述声明一致。次序负判据：按「先全量 verify 再逐个 finish」跑变更/缺陷节点组应见 `scope_stale`，逐卡交错则无。

### 2.3 刺痛代价与兼容性

* **兼容性**：`--tasks` 废除为破坏性变更（无自动迁移）；`--json` `split_source` 删 `tasks_file`、增 `split_file`；**除 `AC_RE` 加 token 边界收紧（4 位/边界相邻 token 不再进 `known_acs`，跨模式行为变更，r9-m5）与 split 模式忽略 `requirement.md` 行首「档位：」行（含非法值静默；单卡仍 fail-closed；非空/非法档位行 stderr WARN，r8-m2/r9-m3）外，无 `split.md` 的落点单卡行为不变**。`acs` 提取源变化后果见 §2.1.2（写入升级须知与残留风险）。**落点位于 `archive/**` 或状态=已收口时 plan 打 stderr WARN（不拦停，兼顾既有归档回落测试；r9-m9）**。
* **本轮新增破坏性写**：仅 split 模式 `requirement-items.md` 重写（机器行替换、人工行保留；**对 `in_progress` 卡同样执行**）+ `--prune-orphans` 对纯机器骨架 todo 卡（含 base 卡与 `<ID>-NN` 子卡）可删（默认只报告；含人工行/覆盖矩阵数据/既有守卫的卡保护不删）。归档已存在组卡在 split 重跑时按 `split_group` 一致才跳过不重建（非破坏）。
* **长期维护成本**：`split.md` 为需求节点可选文件；解析入口集中 `workflow_plan`，split 专用新解析器，items.md 复用 verify `first_table`；4 列固定，无新门、无新状态机。

### 2.4 明确不做与已知边界

- **不做「按域自动拆 / 自动归域拆卡」**：`items.md` 无域列，条目↔域/AC 映射依赖执行器填写 `coverage-matrix.md`，机器不猜。
- **不改 verify / finish 按卡闸门与 freshness 作用域**（维护者拍板；验收边界见 §2.2）。
- **不设 `split.md` 档位列 / paths 列**（4 列固定；多卡 tier 通道明确作废，落 DEF dropped；`--paths` 按卡在 dispatch 传）。
- **不做 `--tasks` 自动迁移 / 兼容别名**（真删；升级须知人工对照）。
- **不做卡内子步骤依赖图 / 按域 dispatch**（既有 `DEF-20261221-01` 等留档）。
- **不改落点状态机**：状态行缺失/候选/变更包字段 WARN 等既有 plan 软校验照旧（含 split 模式）。
- **不重新回写指针段 / quick-start 的并行边界段**（维护者上一轮判定撤回，未提交改动保留）。

---

## 3. 改动面清单

- [ ] **代码（`_support/workflow_plan.py`）**：`split.md` 新解析器（BOM `utf-8-sig`、围栏、候选表逐字表头、分隔行、4 列、`\|` 转义、组 id、条目/依赖分隔符与空标记、重复组 id、空条目、单组依赖、环检测、幽灵/跨节点 ID、symlink/目录/不可读 fail-closed）；`items.md` 用 `workflow_verify.first_table`（函数内惰性导入，不改 first_table、不动 finish/progress 导入），按表头含「原文」定位原文列（缺列 PlanError）；预填来源逻辑路径/条目 ID 空白与 `#` 校验；`AC_RE` 加 token 边界防截断；AC 双源探测 `AC_LOOSE_RE = \bAC-[A-Za-z][A-Za-z0-9_-]*-\d+[A-Za-z0-9_-]*\b`：非法词形/不在 known_acs/方案层 token ⇒ WARN；**`acs` 只留过 `DOMAIN_AC_TOKEN_RE` 且 ∈ known_acs 的域级 token（方案层 token 过滤并 WARN）**；`_warn_unclaimed_acs` 排除已被双源标记的非法/未知 token；漏领 WARN；`decompose_requirement` 组卡建卡（N≥2 `<unit>-01..NN`、N==1 `<unit>`、`split_source` 辅助）；`write_claim_items` 派生视图保留人工行/豁免/表外内容，机器行判据=2 列且来源逐字等于逻辑落点#ID，同 ID 人工行不再补机器行；`write_task_card` 写/继承 `split_group`/`split_entries`、**继承 `verify_attempts_tier`**、保留组行、漂移 WARN；删除 `scan_task_items` / `TASK_ITEM_RE` / `_parse_dep_tokens` / `_resolve_depends_on` / `tasks_text`；保留单卡 `依赖：` 行守卫（改指 `split.md`）；排版提示仅无 split 时输出。**第二调用方 `_support/solution_task.py:46-60,402-410` 不受影响**（无 `requirement_root_rel` / `with_requirement_items` 缺省 False ⇒ 不进 `write_claim_items`；prev 无 `split_group` ⇒ 不触发继承/漂移 WARN），加回归断言。
- [ ] **代码（`scripts/atlas_workflow.py`）**：删除 `--tasks` 全链（参数/`_load_tasks_file`/`tasks_text`/docstring/help/重跑串/导入）；`split_source` 闭集；无 `--requirement` 且有活跃 `<unit>-NN` **或** 活跃 `<unit>` 卡 `task.json.split_group` 非空 **或** 同 unit 已归档组卡 ⇒ `PlanError` exit 2（`plan --dry-run` 同样拦截；`run --dry-run` 短路不经 plan）；split 模式重跑跳过已归档组卡 id 前**比对归档卡 `split_group` 与 `split_entries`**（group 不等/缺 ⇒ 分两支 PlanError exit 2：缺 split_group=旧清单通道归档产物请换 `--unit`；组 id 不一致=重排/插组请恢复组序；entries 不等 ⇒ WARN 点名并保持跳过；全等跳过 + stderr WARN + JSON `archived_skipped`）；N==1 撞归档保持 exit 2；全部组卡被跳过/`created` 为空 ⇒ exit 2 并明确「本轮产出 0 卡」；无 split 单卡保持 exit 2 guard；孤儿扫描扩到 `^<ID>$` 与 `^<ID>-\d+$`；`_orphan_guards` 增形态守卫（只扫分隔行后数据行；`split_entries` 缺失/直填 4 列表数据行 ⇒ 人工保护；`coverage-matrix.md` 数据行保护；纯骨架/仅机器行不保护）；**孤儿卡 `requirement_root` 与本轮落点不同 ⇒ 保护并 WARN**；`cmd_archive` 在 `archive_task` 成功后补调 `_reindex_archived_card`（索引跟迁）；写前塌组 WARN；同落点其他 `--unit` 活跃卡 WARN；`dispatch --unit <ID>` 存在活跃 `<ID>-NN` 时按「组卡与 base 卡归一 requirement_root 相同」才优先组解析，不同 ⇒ die 点名两个落点；`cmd_run` 组内 active 同口径；`cmd_run` 组内 active 优先 `<ID>-NN`；plan 收尾（`:365` 一带）无条件打印 split.md 入口提示（无 split 时，**统一 stderr 覆盖 `--json`**）与 split 预填提示；直填模式排版提示改「改用 `--requirement <需求落点>` 并在该节点写 `split.md`」，dispatch（`:443-449` 一带）按 `task.json.split_group` 分流提示。
- [ ] **代码（`_support/workflow_finish.py`）**：`archive_task` 补源卡目录 `t_dir.is_symlink()` 断言（r7-m11），与归档目标链 symlink 拒绝同口径。
- [ ] **代码（`_support/workflow_dispatch.py`）**：`get_next_runnable_task` 的 `completed_ids` 取含归档任务的 completed 集（`load_tasks(tasks_root, include_archived=True)` 过滤 `_archived` 后再选候选），修复依赖已归档卡的 todo 卡自动派发停摆；候选只取活跃卡；`load_tasks` 遇归档区坏账/重复 ID 抛 `PlanError` 时回落到仅活跃集 + stderr WARN（**文案说明 `dispatch --unit` 同样受归档坏账影响，需先修归档区（`status --all` 复现）；不令自动派发从可用变 die**，r7-m1）。
- [ ] **契约/文档**：
  - `shared/single-source.md`：§1 需求条目行登记 `split.md`（只持同节点条目 ID 引用）+ §4 落点模式补 split 预填/重写口径（**不与 `rings/facts/reference.md` 写 ≥120 字重复正文**，一处正文 + 另一处按名引用）。
  - `rings/facts/reference.md`：§12.1 节点文件表登记 `split.md`；§12.2 第 5 条补同节点 split 领取与预填；§12.3 第 3 条改「split 模式领取引用表由 plan 生成并按声明刷新（机器行=2 列且来源逐字等于逻辑落点#ID；人工行保留；豁免行保留；`领取条目数` 为人读项）；非 split 保持不覆盖；含 `不承接需求条目` 标记的 hint 行对 verify 零领取豁免的既有副作用注明」；**§12.3 第 4 条（重跑保指针）改「未传 `--requirement` 且存在活跃 `<ID>-NN` 或 split 组卡（含 N==1）或已归档组卡 ⇒ exit 2；其余沿用 requirement_root 指针」**；§12.3 第 5 条重写拆卡边界（含 items.md `first_table` 不认 `\|` 限制与逐字/冻结约束、`split.md` 新解析器、AC 提取源=组标题+引用条目 items.md 原文列与确认稿 AC 责任列不参与、AC 词形 `AC-<DOMAIN>-NNN` 且须已沉淀进产品事实/PRD 且校验器根集深度≤2 差异、组标题是唯一 AC 声明通道、组序定稿后再 plan/位置 id 复用就地覆写模型、已归档组卡按 `split_group` 比对跳过/不匹配 exit 2、N==1 撞归档 exit 2、验收约定=统一暂存后逐卡交错 verify→finish 与跨卡污染/扣本卡预算/写锁、tier 明确作废）；**§12.4 第 1 条补「旧 base 卡残留（非纯骨架无法 prune）对 `all_done` 收口的影响与分节点处置：初始需求 `finish --force`；变更/缺陷 node 原地 `status=completed` 后 `atlas workflow archive --unit <ID>`（禁止 `finish --force`；必须 `mv` 不得 `cp`）；手工处置跳过 e2e/freshness/governance/deferred/impact reconcile 的已知代价」**。
  - `DESIGN.md`：新增决策行 D229（含「被否：」；**不写 `--tasks` 字面**，用「旧清单通道」；D229 补登记「split 依赖列空值合法是对 D221『保留行无值 ⇒ PlanError』的改判；单卡正文『依赖：』仍 fail-closed」；**按 `shared/closeout.md:21` 同批登记决策专属否决词「旧清单通道」入 `tests/test_canonical_consistency.py` `VETO_WORDS`**——**该否决词只允许出现在 DESIGN D229 与 VETO_WORDS（DESIGN 不在扫面）；`docs/**` / `shared/**` / `README.md` / CHANGELOG 及 `docs/guide/changelog.md` 镜像一律使用不含连续串「旧清单通道」的措辞（如「已废清单通道」「旧自由勾选清单」），因发版后 CHANGELOG 会镜像进 `docs/guide/changelog.md` 扫描面（r7-M1）**；落刀轮发版后复跑 `pytest tests/test_canonical_consistency.py -q`；替代 sweep 命中清单仍落 §3）；**D221/D225 保留原文不改写（`DESIGN.md §12` 自声明历史留痕），行尾追加改判注**（D225 行内锚 `rings/facts/reference.md:538` 同步为改写后的实际行号）。
  - `docs/guide/quick-start.md`、`RUNBOOK.md`、`docs/map/cli.md`（含行数锚）、**`docs/map/atlas-map.html` 四处行数锚（`:527` 与 `:572` 两处 `plan N 行` + `:529` 一处 `dispatch N 行` + `:541` 一处 `finish N 行`）+ `docs/map/cli.md:19` 行数**手工更新（`_support/workflow_dispatch.py` / `_support/workflow_finish.py` 行数变化触发；`--fix` 不改行数声明）；`docs/map/index.md` 的 `〔数:最大单件文件/行数〕` 复核（最大件仍是 `gen_e2e_scripts.py`，不受影响；r7-m13）；`--tasks` 全部改写为 `split.md`；`tests/test_canonical_consistency.py:348` 注释同步；`CHANGELOG.md` `[Unreleased]` 破坏性变更 + 升级须知（对照 + unrecognized arguments exit 2 + 新建组卡 tier 回落缺省 2 / 在途旧卡 tier 继承保留 + tier 改判 WARN + split 组卡 AC 须写组标题且 `AC-<DOMAIN>-NNN` 且已沉淀 facts / 非法词形与方案层/截断 AC 处理 + 双源 WARN + 四条逃生口 + AC-less 卡在成员仓不可用 + 组序定稿后再 plan/在途不插组不重排 + 已归档组卡后重跑 plan 跳过 + 已废清单通道归档卡撞 id 换 `--unit` + base 卡分节点处置与索引跟迁 + 先清同 ID 双份卡再 archive）；**CHANGELOG/升级须知不得出现连续串「旧清单通道」**（用「已废清单通道」等替代）。
  - `duty-review/QUEUE.md` **不改动**（历史并注行 `:108` / 撤回原话 `:107` / `:228` 在归档区，账本纪律不做定点改写；且不在判据⑦扫面）；`docs/guide/changelog.md` 为 release 生成的历史镜像，不手改（与根 CHANGELOG 历史条目同列为例外）。
  - **`--tasks` sweep 命中清单（判据⑦已登记「旧清单通道」后仍留全仓 sweep 供复核）**：落刀轮命令用 `git grep --untracked -n -- '--tasks'`（含未跟踪 proposals；r8-m4）；改写/清零活语境 = `docs/guide/quick-start.md:145`、`RUNBOOK.md:53`、`rings/facts/reference.md:538`、`docs/map/cli.md:19`、`docs/map/atlas-map.html:570`、`tests/test_canonical_consistency.py:348`、`scripts/atlas_workflow.py`、`_support/workflow_plan.py`、`tests/test_atlas_workflow.py`、`proposals/RFC-20261221-02-…`（本 RFC 含旧参数名叙述）；相关但非命中：`duty-review/QUEUE.md:107`（撤回原话，无 `--tasks`）、`patches/project-wiring/agent-pointer.md:15-16`（工作树已无 `--tasks`）；历史锚（保留）= `CHANGELOG.md` 历史条目（含 `[Unreleased]` 上一轮撤回条 `:9,11`，按拍板⑤保留）、`docs/guide/changelog.md` 镜像、`proposals/**` 除本 RFC 外一律历史锚（含 `proposals/REVIEW-20261221-01-{a,b,merge,r2}-*` 4 文件、`proposals/RFC-20261221-01-*`、`proposals/reviews/2026-12-15-issue-87-*`）、`proposals/REVIEW-20261221-02-*`、`duty-review/QUEUE.md:108,228`（冻结账本历史行）；`DESIGN.md:688/692`（D221/D225 原文保留 + 追加改判注 = 历史锚+注）。落刀轮 `git grep --untracked -n -- '--tasks'` 原始输出贴 §6。
- [ ] **测试（`tests/test_atlas_workflow.py`）**：
  - **删除 `--tasks` 专有用例**：`test_plan_tasks_file_zero_items_fail_closed`、`test_plan_tasks_file_unreadable_fail_closed`、`test_plan_tasks_file_is_requirement_doc_fail_closed`、`test_plan_rejects_empty_dependency_line` 及 `write_tasks` helper。
  - **迁移到 `split.md` 的语义用例**：`test_plan_decomposes_multiple_tasks`、`test_plan_explicit_dependency_gates_dispatch`、`test_plan_rejects_unresolvable_dependency`、`test_plan_rejects_dependency_cycle`、`test_plan_rejects_self_dependency`、`test_plan_rejects_out_of_range_index`（**改写为未知组 id ⇒ PlanError**，与新增未知组用例合并去重）、`test_plan_rejects_dependency_declaration_in_single_card`（断言改 `split.md`）、`test_plan_parses_multi_value_dependency_line`、`test_plan_forward_dependency_gates_dispatch`、`test_plan_rerun_preserves_status_and_rewrites_deps`、`test_plan_warns_when_replan_rewrites_inflight_card`、`test_dispatch_group_prefix_resolves_first_subtask`、`test_plan_requirement_root_with_tasks_keeps_pointer_and_list_line`（改 `拆分声明组` 行）、`test_plan_prunes_orphan_subcards`、`test_plan_prune_orphans_keeps_cards_with_user_content`、`test_plan_tasks_file_single_item_single_card`（1 组单卡）、`test_plan_tasks_file_splits_with_deps_and_tier`（改 split 组 + 依赖；tier 断言只留单卡）、`test_plan_tasks_file_acs_union_and_unclaimed_warn`、`test_plan_tier_line_writes_card_field`（drop 多卡 tier 支路）、`test_run_forwards_tasks_and_reports_rerun_flags`（改 `--requirement` 重跑串 + 断言无 `--tasks`）、`test_verify_and_finish_point_group_id_at_member_cards`、`test_plan_requirement_root_template_body_single_card`（断言改 `split.md`）。
  - **新增用例**：幽灵 ID；跨节点 ID；重复组 id/空条目列；非空依赖单组；未知组/自依赖/成环；split.md symlink/不可读/畸形表头/空表/多候选表；漏领 WARN；预填行 + `领取条目数` + 重跑改条目 WARN + **保留人工追加行/豁免标记** + **prev 无 `split_entries` 首次转 split 的机器行识别**；`split_source == "split_file"` 与直填 `requirement`；单卡 `依赖：` 报错指 `split.md`；无 split 单卡不变；**无 `--requirement` 且有活跃 `<unit>-NN` 或 split 卡（含 N==1）时 exit 2（含 dry-run）**；**单↔多卡旧 `<ID>` 纯骨架可 prune / 含人工行保护、旧 `<ID>-NN` 进孤儿**；**已归档组卡后带 `--requirement` 重跑 plan 跳过 archived id 并成功**；**`dispatch --unit <ID>` 有活跃 `<unit>-NN` 时优先组解析**；**非 split 重跑继承 split_group/details**；**N==1 split 不写 tier 且不触发依赖行守卫**；**空 acs 渲染 none + AC 漏领 WARN + 组标题未知 AC WARN**；**组序插组导致卡号漂移的 WARN/孤儿行为**；**落点模式 plan 输出无条件含 `split.md` 入口提示 + 无 `--requirement`/直填模式含改用 `--requirement <落点>` 提示（stderr，覆盖 `--json`）**；**split 模式忽略 requirement.md 行首「档位：」行（含非法值静默）；首建 requirement-items.md 含既有 hint 块**；**`archived_skipped` JSON 断言**；**已归档子卡后 `run --unit X --requirement` 串可执行**；**归档需求节点 `requirements/archive/<YYYY-MM>/<slug>/split.md` 只读路径**；**`coverage-matrix.md` 数据行保护 prune**；**归档 skip 组 id 不一致 ⇒ PlanError、缺 split_group 旧归档卡分支、entries 不等 WARN 保持跳过**；**N==1 撞归档 exit 2 / 全部组归档 `created` 空 exit 2**；**`get_next_runnable_task` 识别归档 completed 依赖 + 坏归档回落活跃集 WARN**；**直填模式排版提示改指 `--requirement <落点>`**；**非法词形 AC 从 acs 过滤 + 双源 WARN**；**方案层 token 过滤 + WARN；截断 token（AC-HOME-0012）不产出截断 known_ac**；**tier prev 继承保留 + 非 todo 改 tier WARN**；**跨需求孤儿 `requirement_root` 归一保护（无落点轮不做跨需求保护）**；**`cmd_archive` 索引跟迁 `_reindex_archived_card` + `archive_task` 源目录 symlink 断言**；**坏归档 `dispatch --unit` 行为/坏归档自动派发回落 WARN**；**0 卡 exit2 判定先于写卡与 prune**；**`dispatch --unit` 跨需求同 unit 时 die**；**非法 AC 不漏领 WARN**；**`requirement-items.md` 解析失败不覆盖 + 逐行保真**；**solution_task 调用 write_task_card 回归断言**。
- [ ] **连带面（同批）**：`tests/fixtures/platform_collected/<四轨>.json` 按实时 `--collect-only` 整体重写；`tests/platform_skips.json` 四轨 `baselines.collected` / `accepted_skips` 对齐；`shared/gates.md` `〔数:用例数.test_atlas_workflow.py=N〕` 经 `ledger_snapshot.py --write`；`docs/map` **行数声明**（`docs/map/cli.md` 表列 / `atlas-map.html` `plan N 行`）手工更新、可解析 `path:line` 符号锚经 `tests/test_map_anchors.py --fix`、§ 节锚手工对位，全部后跑测试核对；`.atlas/deferred.json` 增两条 **dropped** 条目（**落账两步：`atlas_defer.py add …` 再 `atlas_defer.py drop <id> --reason "…"`（r8-m8）；id 由 `add` 按落账日自动分配 `DEF-<YYYYMMDD>-NN`，落刀后回填实际 id（预期 `DEF-20261222-01/02` 或当日序号；add/drop 中断会留一条 open，需补 drop；r9-m1）**；字段齐 `title` / `why_not_now` / `created_at=落账日` / `trigger={"type":"date"}` / `expires="2027-06-30"` / `owner="@sunwenzhe"` / `surfaces` / `closeout={"kind":"accept","delete_paths":[],"forbid_contains":[],"ref":""}` / `status="dropped"` / `reason`）：`DEF-20261221-05`（split 档位列 / 多卡按卡判档通道，`surfaces=["规则","输入链"]`，reason 写明固定 4 列拍板与单卡档位保留）与 `DEF-20261221-06`（同树多卡暂存面隔离 / verify 按卡作用域，`surfaces=["门","输入链"]`，reason 写明维护者拍板不改 verify/finish 与 freshness 作用域、约定逐卡交错 verify→finish、不承诺逐卡独立审查）。
- [ ] **golden**：`proposals/RFC-20261103-04-installer-golden/harness.py --record` 重录 4 夹具（载荷含 `.atlas/_support/workflow_plan.py` / `.atlas/scripts/atlas_workflow.py` / 契约文档）→ `--check` 8/8 绿。
- [ ] **留出验证（§4.5）**：三态与原始命令输出见 §4.5。

---

## 4. 验证与测试结果

落刀轮必跑（全绿才收口）：

```bash
python3 scripts/atlas_check.py --fast
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
/opt/homebrew/opt/python@3.12/bin/python3.12 proposals/RFC-20261103-04-installer-golden/harness.py --check
PATH=/opt/homebrew/opt/python@3.12/bin:$PATH python3 scripts/atlas_eval.py host \
  --cases /Users/sunwenzhe/Desktop/atlas-playground/eval-cases.json --harness-base HEAD --harness-cand WORKTREE \
  --harness-root /Users/sunwenzhe/Desktop/atlas --host-root /Users/sunwenzhe/Desktop/atlas-playground \
  --out /tmp/atlas-eval-goal --timeout 300
python3 scripts/atlas_eval.py gate --ledger /tmp/atlas-eval-goal/ledger.json
# 另：落刀轮实跑「逐卡交错 verify→finish vs 先全量 verify 再逐个 finish」两卡序列（变更/缺陷节点场景），贴 review_scope.files 与 finish 输出。
# 发版后复跑（镜像已重生成）：python3 -m pytest tests/test_canonical_consistency.py -q
```

### 4.5 留出验证

* **触发面核对**：改契约判据（`rings/facts/reference.md` §12.1/§12.2/§12.3/§12.4、`shared/single-source.md`）+ 新增拆卡校验（`_support/workflow_plan.py`）；r1/r2/r3/r4 评审重复 finding ≥3 条 ⇒ (a) 命中；diff 路径族在落刀轮用 `git diff --name-only` + `scripts/closeout_derive.py` 原始输出核对并贴本节。
* **三态结论**：**单案修复（无留出集）**——单源契约迁移 + 新拆卡校验，无既有可分离留出病案；验证面由 §3 新增 fail-closed 用例 + 四段对拍承担，落刀轮补原始命令与输出。
* **残留风险**：`acs` 提取源固定 = 组标题 + 引用条目 `items.md` 原文列（确认稿 AC 责任列不参与；候选集 = `scan_known_acs` 即已沉淀到产品事实/PRD 的 AC，且与校验器存在性集（深度≤2、正则 `\bAC-[A-Z][A-Z0-9_]*-\d{3}\b`）不完全一致；确认稿新 AC 未沉淀前不命中）；组标题/items.md 原文列里的 AC 须符合 `AC-<DOMAIN>-NNN` 且已存在域级 PRD/facts；**非法词形（如 2 位/多段域）会被过滤出 `acs` 并双源 WARN；逃生口 = 该条目不领（漏领 WARN）或先迁移产品事实 AC 编号，存量迁移另案**；不写组标题 AC 且原文无 AC 时 `acs=[]`，普适后果 = E2E 关联门 SKIP + 域退化，成员仓另有 `validate_task_card` 红（需 solution.md 指针）——**AC 必须写进组标题**（`prd.md` 每次重跑整份重写，手改会被覆盖）；档位多卡通道明确作废（新建组卡回落全局缺省 2；在途旧卡已写 `verify_attempts_tier` 由 `write_task_card` 继承保留）；同树多卡验收期共用暂存区、逐卡交错 verify→finish、不承诺逐卡独立审查（§2.2 边界）；**指针段可达性缺口**：`patches/project-wiring/agent-pointer.md:15-16` 开工行不含 `--requirement`（`f3d76da^` 起既有形态，按拍板⑤不回写），`split.md` 入口在采纳仓靠 plan 收尾无条件提示（stderr）与 `rings/facts/reference.md` §12.3⑤ discover；记账本撤回原话（CHANGELOG [Unreleased] / QUEUE 归档区 `:107`）与现行 split.md 机制并存，以本 RFC 头部对账说明为准。

---

## 5. 评审意见处置表

### r1（A/B 双评）

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| A-C1 / B-M3 | Critical / Major | 采纳：删错判；r2→r3 把验收约定改为可执行「全部写完→统一暂存→逐卡 verify/finish」并声明全暂存区污染、不承诺逐卡独立审查；指针段按维护者上一轮撤回不改，约定落契约 §12.3⑤ | §2.2 / §2.4 / §3 |
| A-C2 / B-C1 | Critical / Critical | 采纳：每节点一份；同节点 items.md；跨节点 PlanError；逻辑落点来源；归档只读 | §2.1.1 |
| A-M1 / B-M2 | Major / Major | 采纳：派生视图保留人工行/豁免；非 split 重跑沿用 split_group/split_entries 并保留组行；拆卡 / 重跑 WARN | §2.1.2 / §3 |
| A-M2 / B-m2 | Major / Minor | 采纳：档位列明确作废（4 列固定）、单卡 tier 保留、DEF dropped 字段给全 | §2.1.2 / §2.4 / §3 |
| A-M3 / B-m11 | Major / Minor | 采纳：`acs` 源按维护者口径 + 三后果/作者路径/残留风险写全；保留 `_warn_unclaimed_acs` | §2.1.2 / §4.5 |
| A-M4 / B-M1 / B-M4 | Major | 采纳：split.md 新解析器（转义/多表/分隔行/列数 fail-closed）；items.md 用 first_table（不认 `\|` 限制写契约）；BOM/候选表定义补 | §2.1.1 / §3 |
| A-M5 / B-M2 | Major | 采纳：行序派卡号 + split_group 稳定身份 + 漂移 WARN | §2.1.2 |
| A-M6 / B-m1 | Major / Minor | 采纳：`split_source` 闭集含直填定义 | §2.1.2 |
| A-M7 / B-m4 / R2-M5 | Major/Minor | 采纳：补 §12.1/§12.3③、CLI 提示 365/443-449、否决词决策、契约不双写、指针按用户拍板不改 | §3 |
| A-M8 / B-M6 / R2-M2 | Major | 采纳：无迁移 + 升级须知；无 `--requirement` 多卡重跑 PlanError；孤儿扫描扩到 `<ID>`；写前塌组 WARN；同落点其他 unit 按实际产出集合 WARN | §2.1.2 / §2.3 / §3 |
| A-M9 / B-m12 | Major / Minor | 采纳：items 同 first_table；漏领节点级 vs verify 谱系级口径差写明 | §2.1.1 |
| A-M10 / B-m5 | Major / Minor | 采纳：连带面逐项（四轨夹具/baselines/门册/地图锚/golden 重录/eval） | §3 / §4 |
| A-M11 | Major | 采纳：§6 发版核销 | §6 |
| A-m1..m13 · B-m3/m6..m10 | Minor | 采纳（line 锚、依赖守卫、单组依赖、空条目、items 缺失、symlink/不可读、来源/计数、矩阵仍待填、`\|` 限制、`--paths`、状态门、§4.5、拍板记录、details） | §2.1 / §4.5 / 头部 |
| B-M5 / R2-m4 | Major / Minor | 采纳：同落点其他 unit WARN；按本轮实际产出集合定义，覆盖单↔多卡双向 | §2.1.2 |
| B-m7/m8/m9/m11 | Minor | 采纳：证伪条件改写、归档只读、预填与豁免交互（保留标记）、AC WARN 文案例 | §2.1 / §2.2 |

### r2 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R2-C1 | Critical | 采纳：验收约定改为可执行全文（统一暂存 → 逐卡 verify/finish，明写全暂存区污染/不承诺独立审查/单卡暂存必 freshness_fail/同树写锁）；补边界观测；并行边界按维护者拍板落契约 §12.3⑤、不重写指针段 | §2.2 / §2.4 / §3 |
| R2-M1 | Major | 采纳：派生视图只覆盖机器行，人工追加行/豁免/表外注释保留；非 split 重跑继承 split_group/split_entries 与组行；提示面改写 | §2.1.2 / §3 |
| R2-M2 | Major | 采纳：无 `--requirement` 且活跃 `<unit>-NN` ⇒ PlanError；孤儿扫描含 `<ID>`；写前塌组 WARN；同落点 WARN 按实际产出集合；升级须知写重跑必须带 `--requirement` 与 unrecognized arguments exit 2/tier 回落 | §2.1.2 / §2.3 / §3 |
| R2-M3 | Major | 采纳（不推翻维护者提取源口径）：三后果表 + 组标题作者路径 + 保留 AC 漏领 WARN + 残留风险/升级须知 | §2.1.2 / §4.5 / §3 |
| R2-M4 | Major | 采纳：split.md 独立新解析器；items.md 复用 first_table 不改不搬（惰性导入；finish/progress 导入不变）；`\|` 限制写明 | §2.1.1 / §3 |
| R2-M5 | Major | 采纳：补 reference §12.1/§12.2⑤/§12.3③/§12.3⑤、CLI 提示 365/443-449、否决词决策（不登记 `--tasks`，沿用既有登记面，D229 写明理由）、契约不写 ≥120 字重复正文（单源 §1 登记 + reference 按名引用） | §3 |
| R2-m1..m13 | Minor | 采纳：不回退 base、N==1 口径、split_source 直填、候选表定义、BOM utf-8-sig、逻辑路径空白 fail-closed、节点级/谱系级漏领口径差、first_table 导入面、split 抑制排版提示、DEF 必填字段、升级须知两行、test 迁移补单卡依赖测试、跨节点报错定位 | §2.1.1 / §2.1.2 / §3 |

### r3 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R3-M1 | Major | 采纳：作者路径收窄为「组标题」（禁止改 items.md 原文列）；后果表补确认稿 AC 责任列不参与；明确 AC-less 组卡在采纳仓不可用 + `prd.md` 每次重写覆盖手改；`_warn_unclaimed_acs` 文案改「确认稿 AC 需在组标题点名」 | §2.1.2 / §4.5 / §3 |
| R3-M2 | Major | 采纳：孤儿扫描扩面但 base 卡一律只报告不删（报告面，不新增删除面）；§2.3 破坏性写清单如实更新 | §2.1.2 / §2.3 / §3 |
| R3-M3 | Major | 采纳：验收约定钉成逐卡交错 `verify A → finish A → verify B → finish B`，禁止先全量 verify 再逐个 finish；后果表补变更/缺陷节点自行暂存产物与次序负判据 | §2.2 |
| R3-m1..m9 | Minor | 采纳：DEF-05/06 六字段写全；QUEUE 不改（账本纪律+不在判据⑦扫面）；否决词偏离声明与替代 sweep；补跨卡污染扣本卡预算行；组序漂移后果与定稿纪律；机器行按 2 列+来源形态识别；`领取条目数` 豁免行优先+既有 hint 副作用；护栏不对称理由+dry-run 也拦；无 split 落点模式 plan 收尾无条件 split 提示（不依赖排版标记/quick-start 可达性） | §2.1.2 / §2.2 / §3 |

### r4 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R4-M1 | Major | 采纳：`_orphan_guards` 增形态守卫（`requirement-items.md` 非机器行 / `coverage-matrix.md` 数据行保护；纯骨架/仅机器行不保护）；§2.3 破坏性写清单更新为「纯机器骨架 todo 卡可删（含 base 卡与子卡），含人工行/覆盖数据/既有守卫保护」 | §2.1.2 / §2.3 / §3 |
| R4-M2 | Major | 采纳：split 模式重跑 plan 跳过已归档组卡 id（stderr WARN + JSON `archived_skipped`），不 exit 2；无 split 单卡保持 guard；逐卡推进路径 = dispatch --unit <ID> → verify/finish --unit <ID>-NN；run 的 --requirement 重跑串仍可执行 | §2.1.2 / §3 |
| R4-M3 | Major | 采纳：§3 补 reference §12.3④（重跑保指针与护栏冲突改写）与 §12.4①（base 卡残留对 all_done 影响+处置）；base 卡纯骨架可由 --prune-orphans 删、含人工行保护 + `finish --force`/人工归档处置路径；`dispatch --unit <ID>` 存在活跃 `<unit>-NN` 时优先组解析；`cmd_run` 同口径 | §2.1.2 / §3 |
| R4-m1..m9 | Minor | 采纳：无 --requirement 护栏扩到 active `<ID>` 的 split_group（含 N==1）；§4 落刀轮补两卡交错实跑；组标题 AC 词形/存在性约束 + 未知 AC WARN；候选集口径写明；solution_task 第二调用方影响声明 + 回归断言；`--fix` 仅行号锚/§锚与行数手工；`领取条目数` 人读项；sweep 命中清单落 §3；validate_task_card 适用面限定；越界序号用例改未知组 id 去重 | §2.1.2 / §3 / §4 |

### r5 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R5-M1 | Major | 采纳：base 卡处置按节点类型分流——初始需求 `finish --unit <ID> --force`；变更/缺陷节点禁 `finish --force`，改「原地 `task.json.status=completed` → `atlas workflow archive --unit <ID>`」（走真 archive_task 保护）；必须 `mv` 不得 `cp`；列明跳过 e2e/freshness/governance/deferred/impact reconcile 的已知代价 | §2.1.2 / §3 |
| R5-M2 | Major | 采纳：归档跳过前比对归档卡 `split_group` 与本轮该位置组 id；相等跳过、不等/缺 ⇒ PlanError exit 2；组序漂移后果模型改写为「位置 id 复用就地覆写、在途卡改派、WARN 不拦停」+ 定稿纪律 | §2.1.2 / §3 |
| R5-M3 | Major | 采纳（纯追加不回退）：头部新增「撤回记录对账」明确上一轮撤回针对旧清单旁路、split.md 为同任务改判；sweep 清单增列 CHANGELOG [Unreleased]/QUEUE 归档区/agent-pointer 三处判历史锚或活语境；指针可达性缺口入 §4.5 残留风险 | 头部 / §3 / §4.5 |
| R5-m1..m9 | Minor | 采纳：sweep 改规则式 `proposals/**` 除本 RFC 外历史锚（含 REVIEW-20261221-01 四文件）；组序后果模型；AC 根集深度差 + WARN 扩到词形 + 失败码分列（validate_task_card.py:30）；孤儿守卫欠定两条；`get_next_runnable_task` completed_ids 含归档；补 4 项测试 + 归档 mismatch/N==1/全归档/直填提示/dispatch 归档依赖；锚值 §45→:45/:76 与 :32→:30；直填排版提示；N==1 撞归档 exit 2 与全归档非 0 + 无 --requirement 遇归档组卡拦 | §2.1.2 / §3 / §4.5 |

### r6 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R6-M1 | Major | 采纳：`cmd_archive` 在 `archive_task` 成功后补调 `_reindex_archived_card`（索引跟迁，与 finish 同款）；改正保护清单（archive_task 只保 symlink/越界/目标已存在/fsync）；人工替代写明 `git rm -r --cached` + `git add -A`，必须 mv 不得 cp；§12.4① 与升级须知同步 | §2.1.2 / §3 |
| R6-M2 | Major | 采纳：AC 双源探测 `AC_LOOSE_RE`（组标题+items.md 原文列），非法词形/不在 known_acs ⇒ WARN 并**过滤出 acs**（acs 只留过校验器词形且 ∈ known_acs）；明确逃生口（条目不领 / 先迁移产品事实 AC 编号）与代价；进 §4.5/CHANGELOG | §2.1.2 / §4.5 / §3 |
| R6-M3 | Major | 采纳：`write_task_card` 把 `verify_attempts_tier` 加进 prev 继承（与 paths 同款）；在途旧卡 tier 保留；新建 split 组卡无 tier 回落全局缺省 2；删「在途回落缺省」矛盾句，升级须知同口径 | §2.1.2 / §3 |
| R6-m1..m15 | Minor | 采纳：归档 skip 同时比对 split_entries（不等 WARN 保持跳过）；旧清单通道归档卡缺 split_group 单独报错分支 + 换 `--unit` 脱困口；`run --dry-run` 短路不经 plan 写明；0 卡 exit 2 写死；map 补 `dispatch N 行`；锚值 `card_acceptance_out_of_scope:350` / QUEUE `:107,:108,:228`；AC 根集正则口径差 + WIDE probe；跨需求孤儿按 requirement_root 保护；DESIGN §12 原文保留+追加注并同步 D225 锚；D229 登记依赖列空值改判；提示统一 stderr 覆盖 --json；同 ID 人工行不再补机器行；items 原文列按表头定位缺列 PlanError；登记否决词「旧清单通道」入 VETO_WORDS；`get_next_runnable_task` 坏归档回落活跃集+WARN | §2.1.1 / §2.1.2 / §3 / §4.5 |

### r7 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R7-M1 | Major | 采纳：否决词「旧清单通道」仅限 DESIGN D229 与 VETO_WORDS；docs/shared/README/CHANGELOG 及 mirror 一律用不含该连续串的措辞（已废清单通道/旧自由勾选清单）；§3 连带面写明 + 发版后复跑 `test_canonical_consistency.py -q` | §3 / §4 |
| R7-m1..m16 | Minor | 采纳：坏归档 WARN 文案说明 dispatch --unit 同受影响；跨需求孤儿归一比较/无落点不做跨需求/无 root 不算；归档损坏第三分支；0 卡 exit2 先于写卡与 prune；dispatch 组优先仅同落点否则 die 点名；非法 AC 不漏领 WARN；acs 只留域级 token + 方案层 WARN；AC_RE 加边界防截断；条目 ID 空白/# 校验；items rows[1:] 跳表头；archive_task 源 symlink 断言；非 todo 改 tier WARN；map 三处锚具体化 + index 最大件复核；解析失败不覆盖+逐行保真；逃生口四条；首次两步成本显式；§6 closeout 1→13 | §2.1.1 / §2.1.2 / §3 / §4.5 / §6 |

### r8 复核

| 编号 | 级别 | 处置 | 落点 |
|---|---|---|---|
| R8-M1 | Major | 采纳：§2.1.2 开头加扫面禁词声明；迁移条「旧清单通道归档」改「已废清单通道归档」；CHANGELOG/docs/shared/README 禁用连续串 | §2.1.2 / §3 |
| R8-M2 | Major | 采纳：无条件入口提示扩到**全部未消费 split.md 的模式**（落点→本节点写 split.md；直填/无 `--requirement`→改用 `--requirement <需求落点>` 并写 split.md），统一 stderr 覆盖 --json；补 §2.2 证伪条件与测试 | §2.1.2 / §2.2 / §3 |
| R8-m1..m8 | Minor | 采纳：map `finish N 行`（:541）补入四处锚；split 忽略 requirement.md「档位：」行；首建含 hint 块；sweep 用 `git grep --untracked` 并订正 QUEUE:107/agent-pointer 非命中；同落点比较归一；双源探测先于漏领 WARN；归档 id 在 `archive/**/<ID>/` 唯一解析+多命中报错；DEF add+drop 两步 | §2.1.1 / §2.1.2 / §3 |

---

## 6. 落刀与发版（待落刀轮填写）

- **提交**：显式 `git add` 本批路径 + 工作树未提交改动（不 `git add -A`）；push origin main。
- **发版**：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 scripts/release.py --auto`；核对 npm 新版可见（`latest`/`beta`）与 GitHub Release 存在。
- **核销行**：发版后在 RFC 末尾另一次提交补本批 commit sha / tag / npm 版本（不写进 sha 自指提交）。
- **两卡交错实跑/输出留档**：落刀轮按 §4 跑实跑并贴输出。
- **首次 planning 两步成本**：若先跑 `plan --requirement <落点>` 且尚无 `split.md` ⇒ 得单卡（并 stderr 提示写 split.md）；作者补 `split.md` 后带 `--requirement <落点>` 重跑才得组卡（重跑不触发护栏，无 `--requirement` 才会 exit 2）。
- **收口**：按 `shared/closeout.md` 走完步骤 1→13（`atlas_check --fast` / 装配面核对 / 留出三态 / CHANGELOG / 清账 `atlas_defer.py report` 无到期 open）。

### 6.1 落刀轮验证记录（2026-12-22）

| 项 | 结果 |
|---|---|
| `python3 scripts/atlas_check.py --fast` | **OK**（含仓库面治理、后置登记） |
| `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q` | **3487 passed, 10 skipped, 14 subtests passed**（539.56s） |
| golden `--record` → `--check` | **8/8 PASS** |
| `atlas eval host`（atlas-playground，`--harness-base HEAD --harness-cand WORKTREE`） | `gate` **PASS**：cases 5，regressions 0，anchor_missing 0，new_red 0，fail2fail 1（PG-CHECK-FAST 基线本来红） |
| `atlas_defer.py report` | open 10 / 到期 0 / 临期 0 / dropped 8（含本批 `DEF-20261222-01/02` dropped） |
| 连带面 | 四轨夹具 `collected=3497` 重写、`baselines.collected` 对齐、`shared/gates.md` `用例数.test_atlas_workflow.py=247`、地图四处行数锚（plan/dispatch/finish/cli）同步 |
| `--tasks` sweep（`git grep --untracked -n -- '--tasks'`） | 活语境清零；仅历史锚保留：`CHANGELOG.md`（8）、`docs/guide/changelog.md` 镜像（4）、`DESIGN.md`（3 历史决策行）、`duty-review/QUEUE.md`（2 冻结账本行）、`proposals/**`（历史 RFC/评审）；本 RFC 含旧参数名叙述 |
| 两卡交错实跑（§4 追加项） | **PASS**（2026-12-22 补跑；证据见下） |

**两卡交错实跑证据（2026-12-22 补跑，落刀后验证）**：

- 沙箱：`/tmp/atlas-split-e2e-20261222`，真实 git 仓（`main` 基线 + `src/alpha.py`/`src/beta.py`），跑源仓 `scripts/atlas_workflow.py`（`f643bf6` 代码）；沙箱仅用于本轮验证，不入仓。
- `plan --unit T-01 --requirement product/requirements/demo-req` 按 `split.md` 生成两卡：`T-01-01`（G1 / R-01 / AC-HOME-001）、`T-01-02`（G2 / R-02 / AC-HOME-002）；两卡 `depends_on` 均为空，`dispatch` 后同时 `in_progress`（并行实现面成立）。
- 两文件统一 `git add` 后逐卡交错：`verify T-01-01` **PASS**（round 1 / reviewed 2；`review_scope.files` = `src/alpha.py` + `src/beta.py`，含另一卡路径）→ `finish T-01-01` **completed / 归档**（1/2；两文件仍在暂存区）→ `verify T-01-02` **PASS**（round 1 / reviewed 2；scope 同为两文件）→ `finish T-01-02` **completed / 归档**（2/2，`all_done=true`）；`status --all` 两卡均 `completed [archived]`，暂存区仍是两文件（统一提交面未被破坏）。
- 两卡都真实走“会话执行器 → fresh-context 子代理审查 → `cli.json` → `review.json`”链路（不是手写 PASS；子代理为独立上下文）。
- 边界观察：B 卡首轮审查把共用暂存区中 A 卡的文件登记为 medium（越界），并指出 B 卡 `paths`/`coverage-matrix` 未给实现映射；补齐 `paths=["src/beta.py"]` 与 R-02→`src/beta.py:1` 的覆盖矩阵、并在审查范围中声明统一暂存约定后，B 卡复审 `comments=[]` 通过。**共用暂存面会被审查者看见、且卡级映射需要 `paths`/覆盖矩阵自证**——这是 §2.2 已声明“不承诺逐卡独立审查”的可感知边界，不是本轮实现缺陷；严格逐卡隔离仍不在本轮范围（`DEF-20261222-02` 已 dropped，如需要另案重开）。
- 未宣称：变更/缺陷节点“先全量 verify 再逐个 finish ⇒ `scope_stale`”次序负判据未跑（需变更节点自动暂存回推产物，本轮沙箱不是变更/缺陷节点）；沙箱未开户 E2E/结构/worktree 治理，相关门均为 `SKIP`，本轮只验证卡拆分、暂存作用域与交错收口机械。

### 6.2 发版核销（2026-12-22）

- **落刀批**：`ded4198`（feat(workflow): 需求拆分声明 split.md 按组拆卡；废除 --tasks）
- **发版 commit / tag**：`20a89c5` `chore(release): v0.6.0-beta.3` · tag `v0.6.0-beta.3`
- **四轨全量 CI**：run `50859689333` **全绿**（POSIX preflight / Windows native / Windows Git Bash / macOS），full-suite artifact & junit 校验通过，push workflows（tests.yml / deploy.yml）通过
- **npm**：`atlas-project-harness@0.6.0-beta.3` 已生效（dist-tag `latest` + `beta`），GitHub Release `v0.6.0-beta.3`（prerelease）已建
- **发版后复跑**：`pytest tests/test_canonical_consistency.py tests/test_sync_automation.py -q` → **50 passed**（镜像已重生成，判据⑦绿）
- 本核销行写在发版提交之后的另一次提交里（避免 sha 自指）。
