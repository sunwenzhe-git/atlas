# REVIEW-20261227-01-a — RFC-20261227-01 评审闭环三小件（r1 · A 路）

- **评审对象**：`proposals/RFC-20261227-01-review-loop-merge-check-conventions-rollback.md` r1 冻结正文
  （`archive/2026-12-27/claude-code-team-code-review/work/frozen-v1.md`，SHA-256 前缀 `91958e4c9286`）
- **基线**：HEAD `ac36e77`
- **评审者**：`tech-proposal-reviewer` 子代理（A 路 = 证据与设计）；只读；86 次工具调用
- **日期**：2026-12-27
- **总裁决**：**修后通过**（2 Blocker / 10 Major / Minor 若干）

> 以下为评审者原文照录；处置见 RFC §7。

## Blocker

**B1 §1.2 件 2 引了已退役机制当现状。** 「机制文档另有更硬的申报判决面（RFC-20261123-01）」在 HEAD 不成立：`558026e` / D234（`DESIGN.md:702`）已整删 `mechanism_undeclared` 与 `mech-declares.md` 申报面，仓内只剩 `tests/test_skill_atlas_ablate.py:436` 一句「已退役」。义务②「约定过时 ⇒ warnings 申报」正是 D234 删掉的申报/WARN 形态。改法：删该句，并写明②为何不是 D234 回潮（申报方是独立审查者而非自证）。

**B2 件 1「建议 rc 3」撞退出码闭集，且 3 是四天前刚退役的码。**
- 闭集 0/1/2/130 单源在 `_support/workflow_causes.py:27-31`，docstring `scripts/atlas_workflow.py:25-27`，钉在 `tests/test_atlas_workflow.py:3333-3343`（「3 随预算门退役」）。
- 旧 `EXIT_BUDGET` = rc3，见 `CHANGELOG.md:114`。
- §5-Q1「若已有闭集则复用」现在就能答：有，按 RFC 自己的规则必须复用。
- 改法：快检红 ⇒ `EXIT_GATE_FAIL`（本就是门红）；合并失败 `:2344` 的裸 `1` 改判 `EXIT_USAGE`（冲突属前置不满足，无测试钉、无 JSON 消费方）。零新码，§4 不用补闭集改动面。

## Major

- **M1 件 1「与 `atlas_verify.py:130-134` 同口径」三处不符。** 它调的是 `--json` 不是 `--fast`（`:134`），JSON 优先解析（`:139-154`），装配副本缺失判 FAIL（`:131-133`）而非跳过退 0。`_parse_rows` 是兜底且门名含空格会截断（`:97-100`），给不出「FAIL 行原文」。改法：`--fast --json` 读 `rows[]`，不动 `atlas_verify.py`。
- **M2 件 1「不回落」在源仓是空转。** 源仓 `.atlas/` 只有 `deferred.json / runs / tasks`，无 `.atlas/scripts/atlas_check.py`，每次合并都是「跳过 + exit 0」。改法：回落 `HERE.parent/scripts/atlas_check.py`，或在 RFC 明写「源仓不受益」。
- **M3 件 1 快检无超时且在写锁内跑。** `worktree` 属 mutating（`scripts/atlas_workflow.py:2518`），子进程卡住即阻塞整条 workflow 写链。改法：复用已 import 的 `run_toolchain_check`（`_support/workflow_verify.py:315-331`，带超时与进程组清理）。
- **M4 件 2 `warnings` 形态未定义，字面实现会被静默丢弃。** `scripts/cli_review_convert.py:166` 只收 dict。改法：写明 `{file,type,message}`，§6 补一条转换后可见的测试。
- **M5 件 2 派工时拿不到「实审文件路径」。** 只有 `scope_candidates`（`scripts/atlas_review.py:1198-1201`），可为空（`:305-308`），且含其他卡的暂存文件。改法：先与 `task_paths` 取交；「候选不可得」与「未命中」分开写。
- **M6 件 2 `conventions/review.md` 有副作用且撞契约。** 它会经 `select_specs` 注入实现者派工单（`_support/workflow_dispatch.py:131`、`_support/workflow_context.py:320-327`）；「nit 上限」撞 `shared/layout.md:108` 禁通用风格，「想表达就写一份」撞 `:105` 禁为单次写规则。改法：换独立落点，或写明与 §4.1 的关系。
- **M7 件 3 车道标错。** 改 `shared/` 按定义是慢车道（`duty-review/README.md:54`），且属永远人工路径（`shared/closeout.md:87`）。
- **M8 件 3「L76(b) 升室」与判据不对应。** L76(b) 说的是审查维度，件 3 是收口申报，「审查维度增列讨论时」并未触发。改法：请维护者对「换形结案」签字，并补 DR2 行与 QUEUE 追加行（`duty-review/README.md:17,29`）。
- **M9 §7 确认门未申报。** 改 `patches/project-wiring/agent-pointer.md` 必须人工确认（`shared/global-rules.md:54`）。另「需求发起人」是新角色词，契约里只有「负责人」（`shared/closeout.md:78`）。
- **M10 联动税漏项。**
  - golden：三件全在装配 golden 内（`proposals/RFC-20261103-04-installer-golden/fresh.json` 含 `closeout.md`、`layout.md`、`independent-review.md`、`atlas_review.py` 的哈希），件 2、3 也要重录。
  - 预算数字：`shared/independent-review.md:243`（§10.4）也写了 N+8，RFC 只列 §10.1。
  - 指南：`docs/guide/quick-start.md:149`「合并，再跑 atlas check --fast」。
  - 行数锚：`docs/map/cli.md:19`（2535）。
  - CHANGELOG 两处、`shared/single-source.md` 登记行。

## Minor

- §1.2「都只打印」过宽：JSON 模式无提醒（`:2308-2310`、`:2329-2332`），无冲突失败分支也无（`:2341-2343`）。
- `load_specs` 是递归（`_support/workflow_context.py:150`），与 RFC 的 `conventions/*.md` 措辞不一致；「按命中数排序」是新逻辑，`select_specs` 按具体度排（`:319`）。
- 显式 `--background` 原样收编，不会注入约定节（`scripts/atlas_review.py:327-335`）。
- 「审查义务两条」会落在契约、派工单、指南三处；比照 `_load_focus_questions_text`（`scripts/atlas_review.py:186-200`）从契约抽。
- 件 3 新条写成 bullet，别写成 `### 步骤 N` 或表行（`scripts/closeout_derive.py:146-154`、`tests/test_closeout_derive.py:234-236`）。

## 逐条实核（RFC §1.2）

| 断言 | 结论 |
|---|---|
| `scripts/atlas_workflow.py:2302-2345` | ✓ 一致（合并块实为 2302-2344） |
| 普通合并 `:2307-2313` | ✓ 一致 |
| 自动并集 `:2326-2336` | ✓ 一致 |
| 三条路径「都只打印」 | ✗ 见 Minor 首条 |
| `agent-pointer.md:21` | ✓ 一致 |
| 合并后无自动检查 | ✓ 一致（`refresh_structure` 只在 init，`:2286-2291`） |
| `_support/workflow_dispatch.py:141` = 注入点 | ✗ 该行是「沉淀」指令；注入在 `:131` + `:134` |
| `shared/layout.md:101-116` | ✓ 一致 |
| `scripts/atlas_review.py:461-482` 无约定指针 | ✓ 一致（全文件无 conventions 接线） |
| `shared/stack-profile.md:102-106` | ✓ 一致 |
| 机制文档申报判决面在 | ✗ 已被 `558026e` 整删（B1） |
| `shared/closeout.md:71-87` 无回滚栏 | ✓ 一致 |
| 观察室 L76(b) | ✓ 一致（`duty-review/QUEUE.md:76`，HEAD 与工作区同） |
| `scripts/atlas_verify.py:130-134` 同口径 | ✗ 见 M1 |

## 极简替代

- **件 1**：快检红透传检查器的 rc 1，合并失败改 2，用 `--fast --json` 加 `run_toolchain_check`。不新造码、不动 `atlas_verify.py`、不改地图「封闭 0/1/2/130」（`docs/map/atlas-map.html:533`）。
- **件 2**：只加指针节（`load_specs` + `hit_path`），义务只写 §10.1 一处、派工单指向它，不新造 `review.md`。
- **件 3**：并进步骤 3 表「审批要求」列一格（「+ 一行回滚方式，审批人确认」），不引新角色、不加新条。

## 未核到

- 采纳仓是否忽略 `.atlas/runs/`（`atlas_check --fast` 会写 `check-events.jsonl` 与 `last-check-error.log`；本仓 `.gitignore:9` 已忽略）。
- `tests/test_atlas_review.py` 的地图行数锚未搜到，件 2 的该项税可能为零。
- 全量测试、`atlas_check --fast`、golden harness 均未跑（按任务约束）。
