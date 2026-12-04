# 提案标题：全链 dogfood 验证面（Phase 0 扩 playground；新仓暂缓）

> 提案编号：RFC-20261204-05
> 提案作者：@sunwenzhe
> 关联状态：Phase 0 完成（Tier A + T7 Tier B 均已跑）· Phase 1 复评维持暂不立项（2026-12-04）
> 影响范围：`atlas-playground` 资产与 eval cases（Phase 0）| 新仓 `atlas-dogfood`（Phase 1，暂不立项）
>
> 评审留痕：§6（r1 双评 FAIL，处置已合流）

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 真实缺口（修正 r1 的错误前提）

r1 曾用「T6 无 AC」证明 playground 覆盖不完整——**不成立**：playground 的 T1–T5 已覆盖
`plan → dispatch → verify → finish`，T5 还跑了 §12 设计审查（三轮，约 2.2–2.88M tokens）
与 E2E 生成（`EXPERIMENTS.md` R5）。T6 选无 AC 重构是任务选择，不是验证面缺口。

真实缺口在**确定性回归面**：

```text
atlas-playground/eval-cases.json 仅 5 条：
  PG-CHECK-FAST / PG-SKILLS-STUB / PG-WORKFLOW-PLAN / PG-WORKFLOW-PLAN-CLEANUP / PG-METRICS-CLI
缺口：
  ① 无 dispatch / verify / finish 的确定性 case（只能靠人跑 + LLM 审查）
  ② 无 requirements/ 变更节点（changes/<CHG>）与缺陷节点（bugs/<BUG>）
  ③ 无归档回落（archive/<YYYY-MM>/<slug>）的解析验证
  ④ playground 无持久化载体（T3 明确不落库），持久化写复断言无从覆盖
```

### 1.2 外部调研

无现成开源「全链 dogfood 仓」可复用：SDD 框架样例（Spec Kit / OpenSpec / BMAD）只覆盖
「规格→任务→实现」；治理单点工具（Scorecard / Allstar / Danger / Reviewdog）只 dogfood
自己那一个检查面。结论：只能自建/就地扩，不能外借。

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 备选

| 方案 | 结论 | 理由 |
|---|---|---|
| A. 拿外部 OSS 仓当宿主 | 否 | 无 Atlas 资产结构；上游不稳定 |
| B. 给源仓自装 `.atlas/` | 否 | 双写/漂移，违 `single-source.md` |
| C. 新建 `atlas-dogfood` 仓 | **Phase 1，暂不立项** | 只有在 Phase 0 证明 playground 装不下时才做 |
| D. 就地扩 playground（Phase 0） | **推荐，立即做** | 不是新机制，是现有验证资产的维护 |

### 2.2 Phase 0（推荐）：扩 playground 的确定性验证面

**原则：不改源包代码、不改任何门；只加资产种子与 eval cases。**

1. **需求种子**（`requirements/`，全部必做，不留「可选」）：
   - `home-app/` 初始需求（已确认）+ `items.md`；
   - `home-app/changes/CHG-001/` 需求变更（带 `record.json`）；
   - `home-app/bugs/BUG-001/` 缺陷（带 `record.json` 与证据）；
   - `requirements/archive/2026-11/home-app/` 归档副本，用于验证 `plan --requirement`
     的逻辑 slug 回落。
2. **持久化载体**：给首页加一个 `localStorage` 计数（刷新后仍在），E2E 用
   `refresh` + 复断言覆盖「持久化写复断言」；**明确不是数据库**，不测事务。
3. **Tier A 确定性 case（新增 4 条）**：
   - `PG-WORKFLOW-DISPATCH`：给定卡 + 路径，断言 dispatch manifest 的注入集与 testid 桩；
   - `PG-WORKFLOW-VERIFY-FIXTURE`：用**冻结的 `review.json` + `dispatch-manifest.json`**
     跑 verify，断言范围对账与退出码（不调 LLM）；
   - `PG-WORKFLOW-FINISH-FIXTURE`：同上跑 finish，断言归档路径与卡移动；
   - `PG-REQUIREMENT-ARCHIVE-FALLBACK`：`plan --requirement <已归档 slug>` 必须回落
     解析到 `archive/<YYYY-MM>/<slug>`，不得退成直填。
4. **Tier B（人工，不进 CI）**：新增 1 个含 AC + E2E 的任务（如 T7「FAQ 折叠区」），
   跑一轮 §12 + E2E 生成，验证 LLM 面仍通；每代 ≤1 分片。
5. **隔离**：Phase 0 资产只落独立分支 `dogfood` 与其 worktree，**不动**
   `baseline-post-t5` 与 playground 主检出；`atlas eval host --host-root` 指向该
   worktree。每轮结束把 `dogfood` 重锚到最新基线，避免与消融实验互相污染。
6. **台账**：`EXPERIMENTS.md` 记 R7，`TASKS.md` 记 T7；基线 tag 只打 playground。

### 2.3 Phase 1（条件触发）：新建 `atlas-dogfood`

只有满足任一条件才启动：① Phase 0 的资产与消融实验互相污染（`eval-cases` 与
`ablate` 抢同一批任务）；② 连续 2 代出现「playground 单仓无法隔离」的 adopt 缺陷。
形态 = Phase 0 的资产种子整体搬出为独立仓，源包只提供 `eval-cases.json` 与基线 tag。

### 2.4 按 §3.5 判定

| 对象 | 判定 | 依据 |
|---|---|---|
| Phase 0（扩 playground） | **不适用立项**，按维护车道走 | 不是新机制，是既有验证资产加 case；只需 fast/slow lane 纪律 |
| Phase 1（新仓） | **暂不立项** | G1 双证据不通过（收益证据 n=1，只有 27 SKIP 与 m4 盲区）；重开条件见 §2.3 |

r1 的「观察期先建最小种子」已撤销：不在非立项态投入新仓。
决策记录：`research/decisions/2026-12-04-dogfood-reference-adopter.md`。

**复评结论（2026-12-04，维护者拍板）**：T7 触发 §2.5 反向升格后复评，Phase 1 **维持暂不立项**
——§2.3 两条重开条件均未命中（4 个缺陷属源包采纳面，不是「单仓无法隔离」问题，且已在
源包修复）；G1 双证据仍为 n=1（T7 单代）。行动 = 扩语料：把缺陷固化为 3 条零 LLM 的
Tier A case（`PG-WORKFLOW-VERIFY-ESCALATE` / `PG-WORKFLOW-FINISH-UNCHANGED` /
`PG-WORKFLOW-ARCHIVE-REINDEX`）；teardown 一项归源包生成器行为钉，不引入 node 运行时依赖。
3 代证伪窗口继续（本代为第 1 代）。

### 2.5 成本上界与证伪

* **Tier A**：新增 4 条 case，CI 增量 ≤ 5 分钟；无 LLM。
* **Tier B**：每代 ≤1 个分片、**≤1M tokens/代**（对齐 `EXPERIMENTS.md` R5 实测单轮
  590k–880k）；人工 ≤1 人日/代。
* **证伪**（owner = 维护者；计数人 = 当轮执行者；期限 = 3 代）：
  连续 3 代内，Phase 0 未发现任何「源包测试漏掉、且 playground 真跑才暴露」的采纳面缺陷
  ⇒ 停止加 case；**3 代窗口内 Phase 1 不启动**，窗口结束后仅在 reopen 条件命中时重开。
* **反向升格**：2 代内抓到 ≥1 个真实采纳面缺陷（装配失败 / 门误判 / 执行器断链）⇒
  扩语料并复评 Phase 1。

### 2.6 最强反方

「加 case 只是把人工步骤脚本化，收益是省几次人跑，不值得维护。」——接受这个反方作为
默认假设，所以本方案把投入压到 3 条 case，并用 §2.5 的 3 代证伪兜底；不达标就停。

## 3. 改动面清单 (Affected Surface)

- [x] **playground 资产**：`requirements/` 种子、`site/index.html`（localStorage 计数）、
  `eval-cases.json`（+3 计划 case + 3 条 T7 缺陷回归 case）、`TASKS.md` / `EXPERIMENTS.md`
- [ ] **源包**：不改代码、不改门；Phase 1 才加 `eval-cases.json` 指针
- [x] **文档**：本 RFC + 决策记录（Phase 1 暂不立项）
- [ ] **测试**：源包不涉及；playground 内用既有 `atlas_check` 与 eval case
- [ ] **留出验证（§4.5）**：不适用（不改门 / 校验器判据）

## 4. 验证与测试结果 (Verification)

```bash
# Phase 0 收口（源包干净时；eval host 会在一次性宿主 worktree 内安装 .atlas）
cd /Users/sunwenzhe/Desktop/atlas
atlas eval host \
  --cases "$HOME/Desktop/atlas-playground-dogfood-wt/eval-cases.json" \
  --harness-root . --harness-base HEAD --harness-cand WORKTREE \
  --allow-noop \
  --host-root "$HOME/Desktop/atlas-playground-dogfood-wt" --host-ref dogfood
# 源包本轮无改动时两臂同摘要，--allow-noop 允许同态重放。
# PG-CHECK-FAST 在安装后的 host-cand 内执行，不依赖工作树自带 .atlas。

# Tier B（人工，每代一次）
atlas workflow plan --unit T7-FAQ --paths <4 个路径>
# → 按 §12 跑一轮设计审查 + 生成 E2E，记 EXPERIMENTS R7
```

## 5. 非目标

不做业务功能、不建新仓（Phase 1 未触发）、不进源包装配、不新增遥测、不测数据库事务、
不改任何门 / 校验器判据。

## 6. 评审记录

r1 双评均 **FAIL**，处置如下：

| 意见 | 处置 |
|---|---|
| 用 T6 代表 playground 覆盖不完整，证据不成立 | 采纳：§1.1 改用 eval-cases 5 条与 requirements 缺口 |
| G1 不通过却要建最小种子，违反「五道闸缺一不立项」 | 采纳：Phase 0 不算立项（维护既有资产）；Phase 1 判「暂不立项」 |
| Tier A 不调 LLM 却声称覆盖 §12 | 采纳：§12 归 Tier B；Tier A 用冻结 review.json 夹具只测范围/退出码 |
| 静态页 + 持久化写复断言矛盾 | 采纳：用 localStorage + refresh 复断言，明示不是 DB |
| 缺归档回落 / 需求变更节点 | 采纳：requirements 种子补 changes / bugs / archive |
| 1 人日、5 分钟无支撑 | 采纳：Tier A/B 分账，Tier B ≤300k tokens/代 |
| 证伪无 owner / 口径 / 期限 | 采纳：§2.5 明确 owner、计数人、3 代期限 |

r2 复审：两份均 PASS WITH FINDINGS，high 项处置：

| 意见 | 处置 |
|---|---|
| §4 两臂同摘要会 die，缺 `--allow-noop` | 采纳：补 `--allow-noop`；finish 夹具在一次性宿主 worktree 内推进结构基线 |
| Tier B 300k 与实测 590k–880k 不符 | 采纳：改 ≤1M tokens/代 |
| 「Phase 1 永不启动」与 reopen 条件矛盾 | 采纳：改「3 代窗口内不启动，窗口后按 reopen」 |
| Phase 0 污染 ablate 宿主基线 | 采纳：资产落 `dogfood` 分支/worktree，不动 `baseline-post-t5`，每轮重锚 |
| 归档回落只写「可选」，无断言 | 采纳：升为必做种子 + 新增 `PG-REQUIREMENT-ARCHIVE-FALLBACK` |

**落地记录（2026-12-04）**：分支 `dogfood`（playground 仓）+ 工作树
`../atlas-playground-dogfood-wt`；`atlas eval host` 实测 cases 10、pass2pass=10、
fail2pass=0、anchor_missing=0、new_red=0、gate_green 13→13；fast 0 FAIL；
Tier B（T7/§12/E2E）未跑。需求种子实际落 `product/requirements/`（`assets_root=product`），
归档副本 `archive/2026-11/home-app/`，CHG-001/BUG-001 为兄弟落点。

**Tier B（T7-FAQ）**：全链 plan → §12.6 E2E 审查 → 实现 → 实现审查 → verify → finish。
Playwright `8 passed`（7 用例 + 零步基线），fast `0 FAIL`；T7 后 Tier A 回归
cases 10 / pass2pass=10 / gate_green 13→13。抓到 4 个采纳面缺陷：① verify 在 round≥4
要求升级登记但自身不暴露 `--escalate-*`；② finish 要求未改动文件进暂存索引；
③ E2E teardown 依赖 cwd=config 目录；④ finish 归档后索引残留活跃卡导致重复 ID。
已按 §2.5 达到「扩语料并复评 Phase 1」触发条件，复评留待下一窗口，不自动立项。

**缺陷处置（2026-12-04，源包）**：4 项已修并补定向回归钉——① `verify` 新增
`--escalate-to/--escalate-reason` 并经 `build_verify_review_cmd` 透传 review；
② `_scope_matches` 对「tracked 且与 HEAD 无差异」的实审文件放行（内容摘要仍须一致）；
③ 发射物 teardown 以 `__dirname`（ESM 仓 `import.meta.url`）定位 config 目录，
不再用执行 cwd 推仓根；④ `finish_task` 归档后 `_reindex_archived_card` 把索引从
活跃卡路径迁到归档路径。定向 pytest：`test_atlas_workflow.py` 208 passed、
`test_gen_e2e_scripts.py` 177 passed。
