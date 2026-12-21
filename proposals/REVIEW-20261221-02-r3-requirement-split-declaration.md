# REVIEW-20261221-02-r3 · RFC-20261221-02 独立复核（r3）

> 轮次：**r3** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r3）+ r1 双评 + r2 复核 + 仓内参考文件 + 用户五条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动）

---

## 0. 结论摘要

r3 把 r2 的六条必修全部实质修复，r2 的 13 条 Minor 也逐条落位；r3 取证与连带面锚值逐条实测无虚报。但新引入/未闭合三处 Major：① `acs` 作者路径「写进 items.md 原文列」违反 items.md 逐字/冻结契约，且 `none(reason/owner/due)` 无机器通道（`prd.md` 每次 plan 整份重写）⇒ AC-less 组卡在采纳仓恒红且不可自愈；② 孤儿扫描扩到 `^<ID>$` 新增不可逆删除面，与「含人工产物保留」不符；③ §2.2 验收约定缺次序约束（必须逐卡交错 verify→finish），变更/缺陷节点会撞 `scope_stale`。**结论：需修订**——必须修 R3-M1、R3-M2、R3-M3；建议同批 R3-m1..m9。

---

## 1. r2 findings 核对

### 1.1 Critical / Major

| r2 编号 | 判定 | 说明 |
|---|---|---|
| R2-C1 | 已修（实质），残留见 R3-M3/m4/m9 | 可执行性实测成立：staged scope manifest `hash_source="index"`，`archive_task` 不改索引；新鲜度豁免 `.atlas/` 与资产目录；r3 声明污染/不承诺独立/单卡暂存必 freshness_fail/写锁；指针段按拍板不改，但提示面缺口见 R3-m9 |
| R2-M1 | 已修（实质），残留 R3-m6/m7 | 只覆盖机器行保留人工行/豁免；非 split 重跑继承 split_group/split_entries 并保留组行 |
| R2-M2 | 已修（实质），残留 R3-m8/R3-M2 | 无 `--requirement` + 活跃 `<ID>-NN` ⇒ PlanError；孤儿扫描扩面（新增删除面 → R3-M2）；同落点 WARN 按实际产出集合；升级须知补两行 |
| R2-M3 | 部分修 → R3-M1 | 后果表写全；但作者路径「写进 items.md 原文列」违逐字/冻结契约；`none(reason/owner/due)` 无机器通道且 prd.md 重跑覆盖 |
| R2-M4 | 已修（实质） | split.md 独立新解析器；items.md 复用 first_table 不认 `\|`；惰性导入成立 |
| R2-M5 | 已修（实质） | 补 reference §12.1/§12.2⑤/§12.3③/§12.3⑤、CLI 提示 365/443-449、否决词决策、契约不双写、指针按拍板不改 |

### 1.2 r2 Minor

12 条已修，1 条部分修：R2-m10（DEF 必填字段缺 reason/trigger/owner/created_at/closeout.ref → R3-m1）。

---

## 2. r3 新增缺陷与风险

### Major

#### R3-M1 · `acs` 作者路径违反 `items.md` 逐字/冻结契约；`none(reason/owner/due)` 无机器通道且 `prd.md` 每次重跑整份重写 ⇒ AC-less 组卡恒红且不可自愈

- **现象**：
  1. r3 §2.1.2 作者路径「把 AC 写进组标题或 `items.md` 原文列」：但 `rings/facts/reference.md:514` items.md 逐字不改写、base 冻结后不追加不改写（`shared/single-source.md:76` 同）。
  2. 契约 AC 住址是 `requirement.md` 确认稿的 AC 责任列（`rings/facts/reference.md:513`）；r3 提取源 = 组标题 + items.md 原文列，不含 requirement.md（单卡模式现况 `workflow_plan.py:262-263` 是 requirement_text 全文）⇒ 按契约写 AC 的作者 split 卡系统性 `acs=[]`。
  3. `acs=[]` ⇒ `render_prd_markdown:373` 写裸 `none` ⇒ `validate_task_card.py:313-325` 要求 `none(reason=…;owner=…;due=…)`；`prd.md` 每次 plan 整份重写（`workflow_plan.py:1425-1426`）⇒ 手改会被覆盖。
  4. `_warn_unclaimed_acs` 常驻 WARN，文案补齐路径仍指向不可改的 items.md。
- **影响**：split 卡在采纳仓默认 born-red（validate_task_card，`atlas_check.py:107-109`），E2E 关联门 SKIP（`workflow_finish.py:646-648`），域退化（`workflow_dispatch.py:94-102`）。
- **修改建议**：① 作者路径收窄为**组标题**，删 items.md 原文列选项；② 后果表补「确认稿 AC 责任列不参与 split 提取」；③ 给 `acs=[]` 机器侧 `none(reason/owner/due)` 通道或明确「AC-less 组卡在采纳仓不可用，须在组标题写 AC」并进升级须知；④ `_warn_unclaimed_acs` 文案改为「确认稿 AC 未被任何组认领（split 提取源 = 组标题 + items 原文列，确认稿 AC 需在组标题点名）」。

#### R3-M2 · 孤儿扫描扩到 `^<ID>$` 新增不可逆删除面

- **现象**：r3 §2.1.2 把 `_prune_orphan_cards` 扫描面扩到 `^<ID>$` + `^<ID>-\d+$` 并称「含人工产物卡始终保留」；但 `_ORPHAN_GUARD_NAMES = ("dispatch.md","deferred.md","attempts.jsonl")` + `work/` + 可解析 task.json（`scripts/atlas_workflow.py:118-126`），不含 `requirement-items.md` / `coverage-matrix.md`，否则 `--prune-orphans` 直接 `rmtree`（`:166-171`）。
- **触发**：单→多转换后旧 `<ID>` 卡 todo、未 dispatch，但已按 plan 提示填了领取行/覆盖矩阵 ⇒ `--prune-orphans` 不可逆删除。与 §2.3「本轮新增破坏性写仅派生视图重写」不符。
- **修改建议**：① 把 `requirement-items.md` / `coverage-matrix.md` 纳入守卫；② §2.3 补写孤儿扫描扩面新增删除面与守卫集合；③ 或对本轮无 split / N≥2 而旧 `<ID>` 卡存在时 `--prune-orphans` 对 base 卡一律只报告不删。

#### R3-M3 · §2.2 验收约定缺次序约束：必须逐卡交错 verify→finish

- **现象**：r3 写「全部写完 → 统一暂存 → 逐卡 verify/finish」，但 verify/finish 自身会向索引暂存新产物（变更/缺陷回推 `scripts/atlas_workflow.py:615-650`；fact_writeback 收口写回 `shared/gates.md:63`）；封口门 `_scope_matches` 比对整份暂存集（`workflow_finish.py:198-200,224-226`），`review_allowed_extras` 按卡（`:254-260`）。若先全量 verify 再逐个 finish，A finish 期间新暂存产物 ⇒ B finish `scope_stale`。
- **修改建议**：钉成「逐卡交错：verify A → finish A → verify B → finish B；禁止先全量 verify 再逐个 finish」；后果表补「变更/缺陷节点 verify/finish 自行暂存产物，后一张卡必须在其之后 verify」。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R3-m1 | DEF-20261221-06 缺 schema 必填字段（reason/trigger/owner/created_at/closeout.ref） | `shared/schemas/deferred.json`（item.required、dropped→reason、closeout.required=[kind,ref]） | §3 给全 6 字段（trigger={"type":"date"} + expires=null；reason 写拍板；closeout.ref 可空串） |
| R3-m2 | 指示改写 `duty-review/QUEUE.md` 历史并注行 = 定点改写既有账本行，违账本纪律且无必要（QUEUE 不在判据⑦扫面）且该行不得回退 | `duty-review/README.md` §1；`test_canonical_consistency.py:356-370` | 删掉该行改动；要留痕走 `atlas_ledger.py append` 追加一行 |
| R3-m3 | 否决词决策实为偏离 `closeout.md:21` 同批登记要求但未明说 | `shared/closeout.md:21`、`test_canonical_consistency.py:343-353` | 明写偏离与替代（全仓 grep sweep 逐命中判历史锚 CHANGELOG/mirror/DESIGN D221·D225/QUEUE/proposals）；或登记 `--tasks` 并扩 `VETO_EXEMPT_ANCHORS` |
| R3-m4 | 后果表漏「跨卡污染可致本卡 verify 判红并扣本卡预算」（机制文档申报门吃全暂存面） | `atlas_workflow.py:722-736`、`workflow_causes.py:162-170,253-263` | 后果表补一行；提示 `mech-declares.md` 整卡有效 |
| R3-m5 | 组序插入 ⇒ 卡号漂移 ⇒ 旧卡孤儿 + 新卡空骨架（人工领取行/矩阵/派工单不迁移）；旧卡在途阻塞落点收口（all_done） | r3 §2.1.2、`workflow_verify.py:360-364`、`atlas_workflow.py:138,149-171` | §2.1.2 + 升级须知补后果；「定稿后再 plan；在途不插组不重排」 |
| R3-m6 | 机器行识别依赖 prev split_entries；prev 无该字段时全部旧行判人工行 ⇒ 旧领取行永不清理且无 WARN | r3 §2.1.2、`workflow_plan.py:1314-1339`、`workflow_verify.py:83-113` | 补形态判据（2 单元格 + 来源逐字等于 `逻辑落点#ID`），或首次转换 WARN/fail-closed |
| R3-m7 | 「领取条目数：」行有则更新 vs 豁免行原样保留同前缀矛盾；骨架 hint 行含 `不承接需求条目` 抑制 verify 零领取 finding（既有） | r3 §2.1.2、`workflow_plan.py:1331,1336`、`workflow_verify.py:51,109-112` | 钉优先级（豁免行保留，只更新非豁免计数行）；契约点明 hint 既有副作用 |
| R3-m8 | 护栏不对称：无 `--requirement` PlanError；直填 `--requirement` 只 WARN 写伪单卡并把 `<ID>-NN` 打成孤儿；dry-run 行为未说明 | r3 §2.1.2、`atlas_workflow.py:263-264,288-293,332` | 补理由（直填是显式需求内容非伪卡）；钉 dry-run 也拦 |
| R3-m9 | 提示面可达性：采纳仓只装 agent-pointer + shared/ + rings/ + scripts/ + _support/，golden 载荷不含 quick-start/RUNBOOK；「如需拆卡」提示挂在排版标记 >0 条件，无排版标记的确认稿拿不到 split.md 入口 | r3 §2.1.2/§3、`atlas_workflow.py:288-293`、`agent-pointer.md:15-16`、golden fresh.json | 落点模式 plan 收尾在无 split 时无条件提示「在本节点写 split.md（4 列）」；明确不受排版标记门控 |

---

## 3. r3 事实断言核验

r3 取证与连带面锚值逐条实测无虚报（`workflow_plan.py:265-294`、`atlas_workflow.py:1346/1402`、`single-source.md:45/76`、`workflow_verify.py:301-321`、`reference.md:530`、`workflow_plan.py:777-789`、作用域证据、测试迁移 26 = 4 删 + 22 迁、golden 4 夹具、门册 236、四轨 baseline 3486、DEF-05/06 空闲、后置门 0 命中、§4 命令全部存在）。

---

## 4. 与用户五条拍板 / 单源符合性

- ① split.md 位置 ✅；② `--tasks` 真删 ✅；③ 整体发版 ✅；④ 不改 verify/finish/freshness ✅；⑤ 工作树撤回不回退 ✅（但 §3 改写 QUEUE 记录擦边 → R3-m2）。
- 单源方向成立；弱点 R3-m6（卡侧领取面可长期分叉）与 R3-m5（组序漂移）。
- `acs` 提取源 ✅ 未建议推翻；后果处置不完备 → R3-M1。

---

## 5. 可行性、可逆性、验收

- 核心机制可复用；主要新成本 = split 专用解析器 + write_claim_items 重写分支 + 护栏/孤儿扩面。
- 不可逆新增未如实登记：孤儿扫描扩面使 base 卡首次进入 rmtree 删除面（R3-M2）；`prd.md` 每次整份重写（R3-M1）。
- 测试覆盖好；缺 3 组用例：组序插入卡号漂移、prev 无 split_entries 首次转 split、逐卡交错次序负判据。

---

## 6. 最终结论

**需修订（不可直接落刀）。** 必须修 R3-M1、R3-M2、R3-M3；建议同批 R3-m1..m9。方向与主体设计成立，修订集中后果处置完备性与新增不可逆面登记，均为局部改动。
