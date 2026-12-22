# REVIEW-20261222-01-a-r2 · RFC-20261222-01 r2 复核（A 路）

> 轮次：r2 复核 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261222-01-requirement-only-mode.md`（r2，236 行）+ r1 REVIEW a/b + 仓内文件
> 事实基线：HEAD = `ed9ec5b`；工作树仅 proposals 文档
> 结论：**需重大调整**（方向与七条拍板一致；r1 多数项闭合，但 2 Critical + 12 Major）

## (a) r1 意见闭合要点

- 已闭合/基本闭合：`charged=False`/门前置/`--force` 不绕/迁移不删卡；prune 保护无根卡、`prev_root` 回落删除、`split_source` 去 `unit`；四列表 + `条目总数`；`--text/--from-file`；148 处计数；`--direct` 不存在；保留名 `archive/changes/bugs`；`R-\d{2,3}` 上限；`verify --json` 新语义方向；`REQUIREMENT_FIELD_KEYS` 键集明确在 B 侧。
- 部分/未闭合：`finish`/`preflight_finish`/`continue` 调用点；`verify` 门位置不存在；`finish --dry-run` 早退；`finish` 门在回推/对账/登记之后；`defect_intent` 陷阱；§4.5 结构；`gates` 旧钉 M230 误列退役；漏 `spec-task-planning.md`、`_verify_target_requirement_root` 等。

## (b) Critical

- **C-1 状态门 A 把 `已收口` 硬拒 → 锁死三类合法在途卡**：
  - 依据：`rings/facts/reference.md:535`（状态 ≥ 已确认含已收口）、`:622`（§12.10.3 已收口 base 不回退不重开）、`:530` + D211 ④（`plan --requirement` 可归档回落）、`_support/workflow_plan.py:1234-1250`（唯一归档回落）、`:1326-1349`（卡存逻辑路径）、`_support/fact_writeback.py:753-757`（finish 把已拆/已确认 ⇒ 已收口）。
  - 触发：活跃卡 root 受归档回落（归档实体状态=已收口）⇒ plan/verify/finish 全 exit2 且归档只读不可改；或提前置已收口后仍有在途卡（同落点多卡共担合法）；文案「置回已确认」直接违反 §12.10.3。
  - 建议：**门位分层**——`plan` 保留 A（候选/缺失/非法/已收口 ⇒ exit2）；`verify`/`finish` 只硬拒候选/缺状态/非法，`已收口` 与归档回落一律放行（收口推进是 finish 自身产物）；同批改判 `reference.md:535/622/530`、`single-source.md:79` 文案；删除「置回已确认」。
- **C-2 `migrate-legacy` 保留全部键 ⇄ `write_task_card` 白名单重建**：
  - 依据：`_support/workflow_plan.py:1648-1747` 每次重建 meta，仅回填 status/created_at/paths/verify_attempts_tier/split_group/split_entries，未知键全丢；消费者：`workflow_finish.py:1440-1446`（receipt/governance）、`scripts/atlas_workflow.py:984-1000`、`solution_task.py:402-415`（先 write_task_card 再写 meta/assignee）；`solution_task.py:46-60` 第二调用点传无 root card。
  - 触发：迁移后按升级须知重跑 `plan` ⇒ meta（solution 成员卡）/assignee/治理键被清空；或 A 先落、`solution task create` 因 `write_task_card` 必填 root 崩。r2 §2.2 证伪条件「丢原有键 ⇒ 方案错」必然踩。
  - 建议：迁移/重跑统一「读旧 task.json → 增量改键 → atomic_write_json」merge 写，禁 `write_task_card` 重建；或 `write_task_card(preserve_unknown_keys=True)`；`solution_task.py:46-60,402-415` 列为交界改动面；证伪条件补「迁移后重跑 plan，键集只多 `requirement_root`」。

## (c) Major

- **M-1 verify 门「解析任务卡后、staged_empty 前」位置不存在**：`atlas_workflow.py:878-905` 在 staged_empty/worktree_dirty 前不读任务卡，`:1003-1006` 的 load_tasks 包在 `if not args.dry_run` 且含 governance；需在 cmd_verify 顶部新增只读卡解析，定义卡不存在/坏账本/`--dry-run` 行为。
- **M-2 `finish --dry-run` 早退**：`atlas_workflow.py:1131-1134` 直接 return 0，新门永不生效；二选一并写死（前置只读判或明示仅非 dry-run）。
- **M-3 finish 门不是最前**：`atlas_workflow.py:1136-1140` change backflow 先写/暂存；`finish_task:1399-1406` 先 impact reconcile/deferred 提取；状态门命中前已有副作用；需提到 cmd_finish 顶部或显式接受并给清理口径。
- **M-4 `_validate_finish_gates` 三个调用点**：`preflight_finish:1337`、`finish_task:1402`、`atlas_continue.py:425-431`；r2 只点名 `atlas_continue.py:705`（实为 fact_writeback_skipped 早退）；需声明三调用点行为，`:705` 保持 skipped 无需改。
- **M-5 plan 拒绝面与 RFC-20261221-02 三类例外**：`atlas_workflow.py:381-400`（active_children/active_base_split/archived_group_ids）、`reference.md:538`；r2 统一「活跃无根卡且 ID ∈ ^unit$∪^unit-\d+$ ⇒ exit2」；删除 `raw_req is None` 分支时三类判据需改挂到新门后保留，避免按 ID 形态误拦有根卡。
- **M-6 `migrate-legacy` 若复用 `write_claim_items` 会保留旧直填表**：`workflow_plan.py:1538-1543` 找不到 `| ID | 来源 |` 表头只 WARN 不重写；需整文件重写 `requirement-items.md` 并把旧表另存 `requirement-items.legacy.md` 保证据。
- **M-7 迁移伪造条目破坏「无外部需求原件」豁免**：旧表 `条目总数：0（本卡无外部需求原件）` ⇒ 落点 `items.md` 零行 + `条目总数：0`，卡领取表写 `领取条目数：0（不承接需求条目）`（`CLAIM_NONE_MARKER`），不造 `R-01`，矩阵不动。
- **M-8 `items.md` 写入未定义 `|`/换行/页码章节列**：`first_table`/`_table_rows` 均裸 split 不支持 `\|`；含 `|` 的条目原文 → 拒绝（exit2）或不得写错列；多行折叠/拒绝；无来源列写 `—`；补解析往返测试。
- **M-9 `defect_intent` 陷阱未处置**：`bug_backflow.py:920-926` 非变更类型 root 出现 `record.json`/`缺陷报告.md`/`变更请求.md` 等 ⇒ `bug_backflow_invalid` charged rc1；无父级缺陷路径把报告原文/文件放落点就中招。建议：`validate_backflow` 对类型 ∈ {初始需求, 跨仓子需求} 且无 `record.json` 的落点不判 `defect_intent`（或降非阻断 WARN），并改 `gates.md:65` + 测试。
- **M-10 状态门 A 与 verify 侧变更包 WARN 门控不一致**：`VERIFY_GATE_STATUSES = ("已拆",)`；A 放行 `已确认` verify，但 WARN 仅已拆生效；二选一并写明（建议扩为 `("已确认","已拆")` 同口径或明示保留 {已拆}）。
- **M-11 原子性残留**：tempfile 默认 `/tmp` 跨设备 rename 失败；`mkdir` 后 rename 前 TOCTOU；`requirements/` 父目录是否存在；`--dry-run` 与 `--apply` 同传语义；临时目录放 `<assets_root>/requirements/` 同级、rename 前复检、两 flag 冲突 exit2。
- **M-12 与 RFC-02 落刀顺序依赖未闭合**：A 两个新门会打红所有 solution 成员卡直到 RFC-02 落地；`migrate-legacy` 报错指向不存在的 `atlas solution requirement migrate`；需明确「RFC-02 的生成/迁移先落，A 门后启」、命令名改为 `solution task create --requirement <REQ> --apply` 的 migrate action、缺 RFC-02 时降级文案。
- **M-13 §4.5 非独立节 + QUEUE 行未登记**：模板 `proposals/TEMPLATE.md:87-95` 要求 §4.5；留出验证规程 `RFC-20261026-03` 要求单案修复三条件（评审确认 + QUEUE 行 + 残留风险），并把唯一判定记录放 RFC §4.5 + REVIEW；需独立 §4.5 并本轮登记 QUEUE 行（或改未闭族+留出集）。
- **M-14 `coverage_matrix_findings` 表头不符判据未定义**：缺文件 ⇒ 沉默；表头含来源 ⇒ claim；表头存在但不含来源 ⇒ WARN「旧直填表已退役，请 migrate-legacy」；写死三态。

## (d) Minor（摘要）

1. 行号 `:273-547` vs `:273-347` 不一致；2. §5 处置表「A-C3」编号错位；3. **M230 不必退役**（`tests:2701-2716` 仍成立），仅 M236/M241 反转；4. `atlas_continue.py:705` 引用错位；5. 漏 `skills/atlas-structure/references/spec-task-planning.md:18-19`；6. `workflow_dispatch.py` 无直填字样为噪声；7. 漏 `_verify_target_requirement_root`（`atlas_workflow.py:750-755`）与 `tests:4112,4204` 钉；8. 新命令模板缺变更包字段（`affected_domains`/`fact_snapshot` 置已确认会 WARN）；9. `migrate-legacy` slug 派生/`--all` 组合/失败继续或中止/§1 定位失败未定义；10. 迁移后候选态可分辨断言（未确认 verify 应 rc2 且 paused_reason=状态门非 mode 门）；11. `requirement_root_findings` 出声需明示不进 `all_done`/ledger 判据避免误伤。

## (e) 建议 r3 最小修补

① C-1 门位分层 + 四处契约改判 + 文案；② C-2 merge 写 + solution_task 交界 + 证伪断言；③ M-1..M-4 门位/三调用点；④ M-6/M-7/M-8 迁移与 items 细则；⑤ M-9 报告文件陷阱；⑥ M-12 顺序/降级；⑦ M-13 §4.5 独立 + QUEUE；⑧ Minor 随手修（M230 保留、spec-task-planning、去噪声）。
