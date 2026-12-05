# RFC：任务状态词表单源化（`todo` 权威，`planning` 降为可见遗留态）

> 提案编号：`RFC-20261205-02`（当日 `-01` 已被已撤回的事实时效草案引用，见 `ANALYSIS-20261205-01` §5；本件不复用该号）
> 提案作者：@sunwenzhe-git
> 关联状态：**已落刀（2026-12-05，D218）** · 已并行双评（`REVIEW-20261205-01`，R2–R4 通过）
> 影响范围：校验器（validators）+ 契约/文档（DESIGN / apply / docs）+ 测试
> 评审留痕：`proposals/REVIEW-20261205-01-task-status-vocabulary.md`
> 来源：外部课程图「对抗性审查失效」候选方案双评后保留的唯一可执行件

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`.atlas/tasks/<id>/task.json` 的 `status` 词表，及其在「workflow 运行期」与「走查门 `validate_walkthrough`」之间的读取口径。
* **触发时机**：`atlas workflow plan` 生成任务卡后，运行 `validators/validate_walkthrough.py`（`atlas check` 全量自检亦会调用）。
* **具体行为**：运行期写入 `todo`，走查门只认 `planning / in_progress`，于是**派发前处于 `todo` 且已有 `atlas-apply.md` 的任务**整体落入「未知状态」被 SKIP（`dispatch` 后状态转 `in_progress` 才会被扫）。该盲区只覆盖「已跑 apply、尚未派发」这一窗口，不是所有任务；但恰好是走查确认最该发生的窗口，且 SKIP 可见、容易被当成「已检查」。

三方词表现状：

| 面 | 词表 | 证据 |
| :--- | :--- | :--- |
| 运行期写入 | `todo / in_progress / completed` | `_support/workflow_plan.py:1137`；`scripts/atlas_workflow.py:261-269`；`_support/workflow_dispatch.py:41`；`_support/workflow_progress.py:110,137` |
| 最新裁决 | `todo / in_progress / completed` | `DESIGN.md:672`（D204「状态机锁定三态」）；`proposals/RFC-20261122-07-executor-recovery-and-test-discipline-absorption.md:103`（N1「不得改 D204 任务三态状态机」） |
| 旧契约 / 文档 / 门册 | `planning / in_progress / completed` | `DESIGN.md:254,295,321`、`apply/reference.md:273,275,337`、`docs/map/apply.md:10,57`、`docs/map/atlas-map.html:278,596`、`docs/design/overview.md:77`、`skills/atlas-apply/SKILL.md:35`、`shared/gates.md:69` |
| 校验器 | 只认 `planning / in_progress` | `validators/validate_walkthrough.py:12,49`；未知状态在 `:184-192` 显式 SKIP |

旁证：`ANALYSIS-20261205-03-lattice-enterprise-harness-mechanism.md:107`（A-m4）已记录「`DESIGN.md:295` 状态词与代码 `todo` 不一致」，但当次只改述缺口、未统一。

### 1.2 客观证据与日志 (Minimal Evidence)

同一份 `atlas-apply.md`（三问第 2 问＝是，影响面指向不存在的域级 PRD），只改 `task.json.status` 一个字段：

```bash
python3 validators/validate_walkthrough.py --root /tmp/atlas-repro --json
```

```json
{
  "ok": false,
  "status": "FAIL",
  "checks": [
    {
      "check": "task:T-PLAN / demo",
      "status": "FAIL",
      "detail": "第 2 问＝是，但受影响域级 PRD 不存在：product/prd/demo-prd.md"
    },
    {
      "check": "task:T-TODO",
      "status": "SKIP",
      "detail": "status='todo' 不在已知集 ['completed', 'in_progress', 'planning']——不扫但不静默，请核对任务记录"
    }
  ]
}
```

结论：`planning` 卡被拦，`todo` 卡被跳过。`workflow plan` 默认产出 `todo`，所以该门对「已跑 apply、尚未派发」的任务不生效；`dispatch` 转 `in_progress` 后才重新进入扫描面。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

**以 `todo` 为唯一权威词，`planning` 降为「可见遗留态」。** 只改校验器与文档，不改运行期状态机。

* **校验器**：`ACTIVE_STATUSES = {"todo", "in_progress"}`；新增 `LEGACY_STATUSES = {"planning"}`——遗留 `planning` 任务**仍被扫描**，但每条附 WARN「旧词表，请迁移为 `todo`」；`completed` 仍不扫；其他未知值仍显式 SKIP。
* **文档与门册**：只改「当前时态」的规则 / 地图 / 门册；历史裁决行不改写，只在 `DESIGN.md:295` 加一句「历史裁决行中的 `planning` 均指本态旧名」。逐落点处置：

| 落点 | 性质 | 处置 |
| :--- | :--- | :--- |
| `DESIGN.md:295,321` | 当前状态机规则 | 改 `todo` |
| `DESIGN.md:254` | 当前流程叙述「失败停在 planning」 | 改「停在未开工态 `todo`」 |
| `DESIGN.md:519`（D64）、`DESIGN.md:599`（D138） | 历史裁决（D138 原文即写扫描集 `{planning,in_progress}`） | 不改写历史；由本 RFC 新增 D 行取代，`DESIGN.md:295` 旧名注兜底 |
| `apply/reference.md:273` | 当前状态规则 | 改 `todo` |
| `apply/reference.md:275` | 当前失败处理规则 | 改 `todo` |
| `apply/reference.md:337`（D64 映射） | 历史映射 | 不改 |
| `docs/map/apply.md:10,57` | 当前实现地图 | 改 `todo` |
| `docs/map/atlas-map.html:278,596` | 交互地图工具提示 / 摘要 | 改 `todo` |
| `docs/design/overview.md:77` | 当前总览 | 改 `todo` |
| `skills/atlas-apply/SKILL.md:35` | 当前技能指令 | 改 `todo` |
| `shared/gates.md:69,136` | 门册判据 + 右列钉清单（含用例数锚） | `:69` 整句改为按**判定顺序**写：「主扫集 `{todo, in_progress}`；`planning` 走遗留分支——仍扫 + WARN；`completed` 不扫；记录缺失 / 不可解析 / 其余未知值 ⇒ 显式 SKIP」（不得再写「不在 `{todo,in_progress,completed}` ⇒ SKIP」，否则 `planning` 会被字面判 SKIP、与遗留分支自相矛盾）；`:136` 同格登记 **M293/M294**；两处一起刷新计数锚 |
| `[workflow-state:planning]` 面包屑 | 执行层挂接标记，非 `task.json.status` | 不改 |
* **为何这是正解**：D204 与 `RFC-20261122-07` N1 是晚于 D64 的最新裁决，且运行期全链路（plan / dispatch / progress / finish / tests）都按 `todo` 实现。改文档与校验器是单向对齐；反向改 runtime 要推翻 N1，且改动面跨 `scripts/`、`_support/`、`tests/`，收益为零。

**明确不动**：

1. D204 三态本身，不新增状态、不加旁路状态。
2. 面包屑 `[workflow-state:planning]`（`DESIGN.md:519` D64）——它是任务卡里的执行层挂接标记，不是 `task.json.status`，不在本次词表范围。
3. `_support/workflow_plan.py:1148` 的「重跑不打回」保留集：`planning` 不在集内，重跑会自然归一为 `todo`，这正是迁移预期，不额外加逻辑。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：应该以 `planning` 为权威，改运行期写入与全链路——「rename 运行期词比改一串文档更彻底，且 `planning` 语义更准确（计划态 vs 待办态）」。它否决了「只改文档」的彻底性。
* **为何仍不采纳**：D204（`DESIGN.md:672`）明文锁定 `todo`，`RFC-20261122-07:103` N1 明文「不得改」；改 runtime 需推翻两条已拍板裁决，且 `planning` 与 `todo` 在本状态机里语义等价，改名不产生行为收益。按最小改动与既有裁决优先，反向方案被否。
* **证伪条件**：若检索发现 D204 / N1 已被后续 RFC 明确取代，或 `workflow_plan.py:1137` 的 `todo` 是未发布的误写，则本方向反转。判别命令：

```bash
grep -n "D204\|任务三态" DESIGN.md
grep -n "N1\|不得改 D204" proposals/RFC-20261122-07-executor-recovery-and-test-discipline-absorption.md
```

预期（本方案成立）：两处均为「锁定 `todo`」且无「已解除」表述。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **行为收紧（有意）**：上一发布版 `workflow plan` 写 `todo`；本件让 `todo` 任务进入走查门。此前「`todo` + 有 `atlas-apply.md` + 第 2 问＝是 + 未派生走查」被 SKIP，升级后转 FAIL。这是门恢复咬合，不是回归；changelog 须明示为「走查门覆盖 `todo`」。
* **T3 正面回答（`RFC-20261204-02` §6）**：本件**不新增必填字段 / `_gate_preconditions` 前置**，§6.2 的 T3 静态判据不命中。但必须承认行为面收紧：上一发布版资产中，已派生并确认走查的 `todo` 任务继续通过；不满足的（`todo` + `atlas-apply.md` + 第 2 问＝是 + 未确认走查）升级后转 FAIL。**不立 P2 升级兼容臂**——升级臂只能放行未确认走查，等于重开假绿通道；按 §6.2 在 `duty-review/QUEUE.md` 登记观察行（owner = 维护者，期限 = 下一个 0.x 次版本前），并在 changelog 明示。
* **遗留 `planning`**：仍被扫描并 WARN，不静默出域；无需重新 `atlas init`，无需刷新事实快照。
* **误伤边界**：仅当任务有 `atlas-apply.md` 且第 2 问＝是才进入走查对账；无 apply 记录仍 SKIP（`validate_walkthrough.py:194-197`），不会把未开工任务判红。
* **长期维护成本**：只多一个 `LEGACY_STATUSES` 常量与一条 WARN；词表归一后可在一个发布周期后删除遗留分支。

---

## 3. 改动面清单 (Affected Surface)

- [x] **契约/文档**：§2.1 处置表逐项已改（含 `shared/gates.md:69,136`）
- [x] **代码逻辑**：`validators/validate_walkthrough.py`（`ACTIVE_STATUSES` / `LEGACY_STATUSES` / WARN / docstring）
- [x] **测试防线**：`tests/test_validate_walkthrough.py`（默认 `todo`；新增 legacy WARN / legacy FAIL 两钉）；新增 `tests/test_workflow_state_matrix.py`
- [x] **既有语料（不改，只登记）**：`tests/ablation_corpus/cases.json` 走查案继续成立，M294 为第二咬合点
- [x] **计量锚**：`ledger_snapshot.py --write` 刷 5 处（厂测 122→123、走查用例 20→22、M 上限 →M294）；`refresh_count_anchors.py --write` 刷 3 处 HTML 锚
- [x] **变异钉登记**：M293/M294 已写入 `shared/gates.md:69/:136`
- [x] **观察登记**：`duty-review/QUEUE.md` 观察室一行（owner / 期限 2027-01-05）
- [x] **技能契约测试**：`tests/test_skill_apply.py` 已加正断言 + 删句变红钉
- [x] **慢车道 Tier A**：`atlas eval host --strict`（base `HEAD` → cand `WORKTREE`，host `atlas-playground@baseline-post-t5`）= **pass2pass 5 / pass2fail 0 / new_red 0 / gate_green 14→14**；证据 `atlas-playground/.atlas/runs/eval-host/20261205-task-status-vocab/{summary.md,ledger.json}`
- [x] **留出验证（§4.5）**：单案修复（无留出集）+ 落刀后实跑输出已贴
- [x] **版本装配**：不涉及

---

## 4. 验证与测试结果 (Verification)

```bash
pytest tests/test_validate_walkthrough.py tests/test_workflow_state_matrix.py
pytest tests/
python3 scripts/atlas_check.py --fast
```

* **变异钉**（编号接当前最新 `M292`）：
  * **M293**：从 `ACTIVE_STATUSES` 摘除 `todo` ⇒ 「`todo`+apply+缺走查」用例不再被扫、退回 SKIP ⇒ 用例变红。
  * **M294**：删除 `LEGACY_STATUSES` 分支 ⇒ `planning` 卡退回未知 SKIP、WARN 消失 ⇒ 用例变红。
  * **M295**（可选）：把 `scripts/atlas_workflow.py:269` 的 `("todo", "in_progress")` 收窄为 `("in_progress",)` ⇒ 状态矩阵用例变红。
* **负断言消融**：`planning` 的 WARN 属负断言（「不再静默」），必须先摘守卫实跑确认变红，再还原；证据写入测试注释。
* **测试结果（2026-12-05 实跑）**：改动面三组 `test_validate_walkthrough.py` 22 passed、`test_workflow_state_matrix.py` 7 passed、`test_skill_apply.py` passed；`test_map_anchors.py` + `test_canonical_consistency.py` 全绿；`python3 scripts/atlas_check.py --fast` = OK。全量 `pytest tests/ -q` = **2900 passed / 10 skipped / 14 subtests passed（830.09s，exit 0）**；`test_suite_hygiene.py` 为独立脚本，`python3 tests/test_suite_hygiene.py` = PASS。**Tier A**：`atlas eval host --strict` 于 `atlas-playground` = `pass2pass=5 / pass2fail=0 / new_red=0 / gate_green 14→14`。

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**：(b) 改门 / 校验器判据，diff 落 `validators/` 路径族。原命令输出：
  * `git diff --name-only`（落刀后）预期含 `validators/validate_walkthrough.py`；
  * `python3 scripts/closeout_derive.py` 路径族表手工对照：`validators/` ∈ 门/校验器判据族 ⇒ 触发。
* **留出集（诚实判定：无合格留出集）**：`/tmp` 探针与既有 `tests/test_validate_walkthrough.py` 夹具同构——既有夹具默认 `planning`（`:34`），把 status 改 `todo` 即得，撞独立性③「结构不可达」；同时 M293 会让既有断言与探针一起变红，撞独立性②「既有钉全绿」。因此**不伪造留出集**。
* **pre-fix 现状（应为绿而未被拦）**：`/tmp/atlas-repro` 的 todo 卡在混合输出中为 `SKIP`（`status='todo' 不在已知集…`，整体 `ok=false` 只因同目录 `planning` 卡），隔离看 = 退出码 0、唯一 check 为 `SKIP`——证明门没咬；见 §1.2 输出。
* **post-fix 实跑（应红）**：`/tmp/atlas-heldout`（仅一张 todo 卡）落刀后输出：

```json
{"ok": false, "status": "FAIL", "checks": [
  {"check": "task:T-TODO / demo", "status": "FAIL",
   "detail": "第 2 问＝是，但受影响域级 PRD 不存在：product/prd/demo-prd.md"}]}
```

  混合夹具（todo + 遗留 planning）落刀后：todo 卡 `FAIL`、planning 卡 `WARN`（旧词表）+ `FAIL`（缺走查），退出码 1。
* **反面包（进单测，不计留出）**：`completed` 不扫；`in-progress` 仍可见 SKIP；合法 `planning` 且走查齐全 ⇒ WARN + 其余通过，不误伤。
* **三态结论**：`单案修复（无留出集）`——按 D156 定义，这是「确无可行留出集」的诚实态，**不得宣称闭族**。残留风险 = 遗留 `planning` 分支可能掩盖「`todo` 覆盖是否真生效」；缓解 = M293 四段协议 + §1.2 / 落刀后输出对照。
* **补验义务**：`duty-review/QUEUE.md` 登记一行（owner = 维护者，补验期限 = 2027-01-05，残留风险同上）；升室条件 = 真实采纳仓出现「`todo` + apply + 缺走查」实例，届时用**真实样本**（不得自造）补留出集，再改判 `闭族`。

---

## 5. 明确不做 (Non-goals)

1. 不改 D204 任务三态，不新增第四态。
2. 不给 `atlas workflow dispatch` / `progress` 增加 `planning` 读取别名——存量 `planning` 卡先重跑 `plan` 归一，避免产生第二套读取语义。
3. 不动 `[workflow-state:planning]` 面包屑（D64 执行层挂接标记）。
4. 不引 TLA+/Kani/Lean/Coq 工具链。
5. 不落「评审结论强度分级」条款——候选方案双评已判删除（与 `shared/independent-review.md:227` 重复，且 `proposals/` 落点会造第二真相源）。
