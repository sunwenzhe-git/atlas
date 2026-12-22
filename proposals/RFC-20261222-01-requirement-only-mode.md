# RFC-20261222-01 · 只保留 requirement 模式（执行层：退役直填 / 无落点建卡，r4）

- **状态**：**r4 实现已落刀工作树（2026-12-22；待维护者指示提交/推送/发版，同批 0.7.0）**
- **日期**：2026-12-22 · **owner**：@sunwenzhe
- **关联 issue**：`sunwenzhe-git/atlas#114`（§15 类别 4 自感知上报 `design-conflict`）
- **关联 RFC**：`proposals/RFC-20261222-02-solution-cross-repo-requirement-layer.md`（solution 跨仓需求分层，B 侧拆出；同批落刀，顺序见 §2.4）
- **评审留痕**：r1 `proposals/REVIEW-20261222-01-a-requirement-only-mode.md` / `-b-…`；r2 `…-a-r2-…` / `…-b-r2-…`；r3 `…-a-r3-…` / `…-b-r3-…`（r3 终审修后通过；意见处置见 §5）
- **档位声明**：**全档**——跨执行层入口/卡形态/收口门/单源登记/facts 确认纪律/门册/装配面
- **演进车道**：**慢车道**（`_support/` / `scripts/` / `shared/` / `rings/facts/reference.md` / `skills/` / `patches/project-wiring/` / `tests/` / `docs/map/`）
- **维护者已拍板（本 RFC 不再重开）**：
  1. **只保留 requirement 模式**：直填文本通道、无 `--requirement` 占位建卡全部退役，所有任务卡必须有 `requirement_root`；
  2. `plan` 一律必须带 `--requirement`（重跑也带，旧「无参重跑沿用已存落点」特例退役）；
  3. **状态门 A（r3 门位分层；r4 归档回落同步）**：`plan` 只放行 `已确认` / `已拆`，`候选` / 缺状态 / 非法 / `已收口` ⇒ exit 2（**归档回落同样过 plan 门 A**，归档实体状态=已收口 ⇒ exit 2）；`verify` / `finish` 只硬拒 `候选` / 缺状态 / 非法，`已收口` 与归档回落实体放行（收口推进是 finish 自身产物；不得诱导改回状态）；`solution task create` 沿用 `plan` 口径（父/成员落点须 `已确认`/`已拆`，见 RFC-02）；
  4. 无父级历史缺陷：自己建一份初始需求落点当自己的父级（不再走直填卡，不建变更/缺陷节点与 `record.json` 台账）；
  5. 存量活跃旧卡：**不保留运行时双轨**；提供一次性迁移工具 `atlas workflow migrate-legacy`（默认 dry-run，`--apply` 才写；不删卡、不丢历史证据）；0.7.0 破坏性升级接受；
  6. solution 跨仓需求分层、成员 AC 进成员卡、`scope` 退役、`跨仓子需求` 类型等属 RFC-20261222-02，本 RFC 不重开。

---

## 1. 现象与取证

### 1.1 触发形态（抽象）

- **规则 / 环节**：`atlas workflow plan` 的 `--requirement` 入参（`scripts/atlas_workflow.py:273-347`）、卡片形态（`_support/workflow_plan.py:373-476,1595-1747`）、`verify`/`finish` 的 requirement 判据（`_support/workflow_verify.py:116-127,235-236`、`_support/workflow_finish.py:893-1010,1501-1503`）
- **触发时机**：多条目 / 跨模块 / 含外部链接的大需求在入口只给 `--requirement <文本或文件>`；或无 `--requirement` 直接 `plan --unit <ID>`
- **具体行为**：直填文本/文件与占位建卡静默产出 `requirement_root=None` 卡；直填四列表与覆盖矩阵直填分支被 verify/finish 跳过；入口无建落点命令；入口 skill/指针无需求落点指引。

### 1.2 客观证据（本仓 HEAD 实测）

```text
scripts/atlas_workflow.py:273-347  cmd_plan：--requirement 同参数解析落点并回退文本/文件
                                    :349 无 --requirement ⇒ req_text = "需求工作单元 <unit>"
scripts/atlas_workflow.py:1543-1623 子命令表无 requirement 建落点入口
_support/workflow_plan.py:373-476   decompose_requirement：无 split 时按文本建单卡
_support/workflow_plan.py:1595-1624 write_requirement_items：直填骨架（| ID | 页码 | 章节 | 原文 |）
_support/workflow_plan.py:1648-1747 write_task_card：effective_root = requirement_root_rel or prev_root（:1663-1670）
_support/workflow_verify.py:116-127 coverage_matrix_findings：表头「原文/来源」双模式（:125-126）
_support/workflow_verify.py:235-236 requirement_root_findings：req_ref is None ⇒ continue
_support/workflow_finish.py:1501-1503 finish 仅 task.get("requirement_root") 才给 requirement_closeout
shared/single-source.md:13,77-80   直填模式保留 / 双词表兼容 / D211 段直填保留
rings/facts/reference.md:530,535-539,588  §12.2 直填保留、§12.3 重跑保指针、§12.6 直填行
patches/project-wiring/agent-pointer.md:15,19  无需求落点指引；无父级缺陷直填
skills/atlas-change/SKILL.md:35-39 无父级缺陷走直填建卡
skills/atlas-structure/references/spec-task-planning.md:18-19 直填示例
docs/guide/quick-start.md:143      示例以 --requirement "<文本>" 直填建卡
tests/test_atlas_workflow.py       148 处 `--requirement` 用法（含落点与直填文本）
DESIGN.md:681                      D215 无父级缺陷直填路由（改判其直填部分）
```

issue #114 现场：8 条目、横切多模块大需求经 `--requirement <文本>` 静默建成直填卡（`requirement_root=None`、`affected_domains=[]`，模板影响业务域「通用」），全流程绿；`product/requirements/` 无此需求，`product/facts/` 未回写。

---

## 2. 决策与权衡

### 2.1 核心定案

**需求模式是唯一模式：每张任务卡都必须从一份需求落点领取；`plan`/`run` 只接受需求落点且状态门 A 在 `plan` 位硬拒；旧活跃无根卡硬拒（uncharged），用一次性迁移工具转换，不保留运行时双轨。**

#### 2.1.1 入口与建落点

- **`plan` / `run`**：
  - `--requirement` **必填**（含重跑）；缺失 ⇒ exit 2，报错给 `atlas workflow requirement` 建落点 / `plan --requirement <落点>` 指引；`run --dry-run` 也先过此校验（不短路吞掉）；
  - `--requirement` 只接受需求落点解析（实体目录 / `requirement.md` 文件 / 逻辑 slug / 裸 `CHG-id` / 裸 `BUG-id` / 归档回落）；普通文本或普通文件（非 `requirement.md`）⇒ exit 2 引导先建落点；**不存在 `--direct` 参数**；
  - 删除无参占位 `req_text = "需求工作单元 <unit>"`、`--requirement` 文本/文件回退分支、`write_task_card` `prev_root` 回落；`split_source` 闭集收窄为 `requirement | split_file`（去掉 `"unit"`）；
  - `write_task_card`：要求 `requirement_root` 参数（无 root 不写新卡）；**改为增量 merge 写**（读旧 `task.json` dict 后更新本卡已知键，保留未知键含 `meta`/`assignee`/治理键 `resolves_incidents`/`doc_ids`/`incident_ids`/`clause_ids`/`topology_refs`/`source_manifest`/`classification_required` 等；新卡写全量）；新增 `extra_meta: dict | None` 入参把 `meta.solution/requirement/member` 与 `assignee` 纳入原子写（供 RFC-02 `solution_task.py` 使用，不再写后回读二次 JSON 写）；`migrate-legacy` 与后续 `plan` 重跑一律走 merge 写，禁止整文件白名单重建；`prd.md` 对**已有卡**改为局部更新（header 机器行 + `<!-- ATLAS:START/END -->` 内 `atlas-acceptance:` 行 + §1 指针/正文；§2 Confirmed 表、§3 与人工新增节逐字节保留），新卡才整文件 `render_prd_markdown`；`solution_task.py:46-60,402-415` 第二调用点列入交界改动面（RFC-02 同步改）；
  - `write_claim_items` 为唯一领取表生成器；无 split 落点模式仍写领取骨架（现状）；`split.md` 流程不变；
  - `--prune-orphans`：卡缺 `requirement_root` 一律保护不删（防御性保留）；`plan` 拒绝面精确为「活跃**无根**卡（`requirement_root` 空/缺失/非字符串）且 ID ∈ `^unit$` ∪ `^unit-\d+$`」⇒ exit 2，先于写卡与 prune；**删除**原 `if raw_req is None:` 三类 split 保护块（`active_children`/`active_base_split`/`archived_group_ids`）与 `rings/facts/reference.md:538` 第 4 条「重跑保指针 + 例外」——`--requirement` 必填后无参重跑恒 exit 2，三类保护已无入口；对应测试改为断言缺 `--requirement` exit 2。
- **需求状态门 A（门位分层，r2 C-1 修订）**：
  - `plan` / `run`：读落点 `**状态**`，只放行 `已确认`、`已拆`；`候选` / 缺状态 / 非法 / `已收口` ⇒ exit 2；**归档回落实体同样过门 A**（归档实体状态通常 `已收口` ⇒ exit 2）；文案：候选「补全确认稿并置 **状态**：已确认」；已收口「已收口节点不再拆卡；已有在途卡按 verify/finish 正常推进，收口由 finish 收口门统一推进」——**不得**要求用户置回 `已确认`；`rings/facts/reference.md:530` 改判为「归档回落只服务卡 `requirement_root` 解析与 verify/finish 状态读取；plan 回落归档实体后仍过门 A」；归档回落必须经 `resolve_requirement_root`/`resolve_requirement_ref` 解析，禁止 `Path.exists()` 直读活跃目录；
  - `verify` / `finish`（活跃卡）：只硬拒 `候选` / 缺状态 / 非法（cause `requirement_unconfirmed`，`charged=False`/uncharged，rc2）；`已收口` 与归档回落**放行**（收口推进是 finish 产物）；归档旧卡跳过；
  - `solution task create` 沿用 `plan` 口径（父/成员落点须 `已确认`/`已拆`，RFC-02）。
  - 原 `requirement_change_package_findings` 状态门控：`PLAN_GATE_STATUSES` 与 `VERIFY_GATE_STATUSES` 均扩为 `("已确认","已拆")`（与门 A 同口径），归档回落仍零输出；
  - 契约同批改判：`rings/facts/reference.md:535`（`≥已确认` 改为 `∈{已确认,已拆}` 并注明 verify/finish 口径）、`:622`（已收口 + 在途卡处置）、`:530`（归档回落只读放行）、`shared/single-source.md:79`。
- **`atlas workflow requirement`（新增子命令）**：
  - 用法：`atlas workflow requirement --slug <slug> (--text <文本> | --from-file <文件>) [--title <标题>] [--dry-run] [--json]`（`--text`/`--from-file` 互斥且必填，避免与 `plan --requirement <落点>` 同 flag 反义；本命令默认写盘，仅 `--dry-run` 预演，无 `--apply`）；
  - 行为：原子创建 `<assets_root>/requirements/<slug>/requirement.md` + `items.md`：
    - `requirement.md`：`**类型**：初始需求`、`**状态**：候选`、标题 + `## 1. 背景与目标` 原文；不预填 `affected_domains`/`fact_snapshot`，确认时按 B2 补（缺则 `plan` WARN 提醒；文档写明）；
    - `items.md`：**严格** `| ID | 页码 | 章节 | 原文 |` 四列表 + 数据行 `R-01..R-NN` + `条目总数：N`（N == 行数，N ≤ 999）；从列表/编号/表格行提取；无结构化行时按正文非标题非空行逐行落进同一张四列表（不写非表形态）；条目原文含未转义 `|` ⇒ 整条拒绝并 exit 2（既有 `first_table`/`_table_rows` 不支持 `\|`；不破坏逐字真源）；多行折叠规则：单行即条目，不跨行；无来源列值写 `—`；提取 0 条或 >999 条 ⇒ exit 2 不写盘；
    - 原子写：临时目录复用既有 `requirements/.tmp/` 容器（`requirements/.tmp/<slug>.<rand>/`，与 `bug_backflow` 同卷约定，已被 `validate_bug_ledger` 排除；不用 `/tmp`；清理空 `.tmp/`）；创建前逐项检查目标/归档碰撞/symlink；写临时目录 → rename 前 `os.path.isdir(destination)` 复检（命中 exit 2）→ `os.rename`；失败清理临时目录；成功后尽力刷新 `requirements/_index.md`（失败 WARN 不阻断）；
    - slug 校验 `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`，保留名 `archive`、`changes`、`bugs` 拒绝；已存在/归档同名/symlink ⇒ exit 2；`--json` 输出 `{status, slug, requirement_root, items, written}`；默认写盘持写锁、`--dry-run` 不持锁（不创建目录/不写 index）。
- **无父级历史缺陷（改判 D215 直填路由，保留「无父级不建台账」结论）**：
  - `atlas change` 无父级报错引导改为：先 `atlas workflow requirement --slug <slug> --text <缺陷应有行为；报告原文可进正文>` 建自身初始需求落点 → 置已确认 → `plan --requirement <落点>`；不建缺陷节点、不建 `record.json`；
  - **报告文件禁令/豁免（r2 M-9 / r3 N-M7）**：无父级缺陷落点不得落 `record.json` 或 `缺陷报告.md`/`变更请求.md`（含 `work/` 同名）——`validate_backflow` 对类型 ∈ {初始需求, 跨仓子需求} 且无 `record.json` 的落点不再置 `applicable=True`/不判 `bug_backflow_invalid`；`validate_backflow` 返回值新增 `warnings: list[str]` 通道，四个调用点（`atlas_workflow.py:811+`、`:1094+`、`workflow_finish.py:1098-1102`、`atlas_review.py:620-641`）统一打印 `WARN（缺陷意图）`；门册改 `shared/gates.md:67`（不是 `:65`；`:65` 为 `validate_bug_ledger` 行，其 `:268-270` 对无 record 的非变更类型已 continue 无需改）；测试补两态（报告有/无；`record.json` 仍按类型非法 charged FAIL）；报告原文只进 `requirement.md` 正文或 `work/` 其它文件名；
  - 同步改 `scripts/atlas_bug.py:311-317`、`skills/atlas-change/SKILL.md`、`patches/project-wiring/agent-pointer.md`、`skills/atlas-structure/references/spec-task-planning.md:18-19` 及 `tests/test_bug_workflow_integration.py:767,777` 钉。

#### 2.1.2 旧活跃直填卡：硬拒 + 一次性迁移工具

- **判定**：活跃（非归档）任务卡 `task.json` 无合法 `requirement_root`（空白/缺失/非字符串）。已归档旧卡只作历史证据，不参与新判据，不删除。
- **硬拒门（新 cause：`requirement_mode_required` 无根/旧卡、`requirement_unconfirmed` 候选/缺失/非法状态、`requirement_root_unresolvable` root 字段在但落点不可解析/越界/归档多命中；均 `charged=False`，uncharged rc2）**：
  - **verify**：在 `cmd_verify` 顶部（`_read_tasks_root` 之后、`staged_empty`/`worktree_dirty`/预算门之前）新增只读卡解析（不复用 governance 块的 `load_tasks`）：卡不存在 ⇒ 交既有 `no_task_card` rc2（**不记账**，不得创建 `.atlas/tasks/<unit>/attempts.jsonl`）；账本损坏 ⇒ `PlanError` 归 `environment`/rc2 不裸崩；先经 `resolve_requirement_root`/`resolve_requirement_ref` 解析 `requirement_root`（归档唯一回落可，越界/多命中/坏归档 ⇒ `requirement_root_unresolvable`）；无根旧卡 ⇒ `requirement_mode_required`；候选/缺状态/非法 ⇒ `requirement_unconfirmed`；`--dry-run` 只读判不记账并给同一 rc2/JSON；非 dry-run 命中记一行 uncharged attempts（卡存在才记）；
  - **finish**：门位前移——`cmd_finish` 在任务解析后、`args.dry_run` 早退与 `_finish_change_backflow` 之前执行只读门（`--dry-run` 同样只读判）；**cmd_finish 早退前命中用 `die(..., code=2)` + JSON `paused_reason`（不得 raise `FinishError`，`main()` 不捕它）**；`finish_task` 在 `_resolve_task_scope` 后、`_run_impact_reconcile`/`extract_deferred_findings` 之前执行同一门（直接 API 不绕、无写盘副作用，此处抛 `FinishError(cause=...)`）；`_validate_finish_gates` 接入同一判据供 `preflight_finish` 与 `atlas_continue.py:425-431` 使用；`atlas_continue.py:705` 的 `fact_writeback_skipped`（无根）保持现状不另改；`--force` 不绕门；归档/已收口放行；JSON `paused_reason`；
  - **plan**：同 unit/unit-NN 活跃无根卡 ⇒ exit2（§2.1.1）；`--prune-orphans` 保护无根卡（防御性保留，plan 门已覆盖同 ID 形态）；`scripts/atlas_review.py` 独立 review 入口（`main()` `--unit` 必填处）同拒活跃无根/不可解析/未确认卡：沿用 review 待审/用法 exit 2，给同 cause/迁移指引；`seal_bug_anchor`（`:620-641`）的无根 skip 保留不误判；卡不存在沿 review 既有行为；错误文案指向 `migrate-legacy`（本地卡）或 RFC-02 的 `atlas solution task create --requirement <REQ> --apply` 迁移（`meta.solution` 卡；**不写不存在的 `solution requirement migrate`**）；
  - `worked next-step` 面：`scripts/atlas_workflow.py:646` dispatch 提示、`_support/workflow_progress.py:67,370`、`scripts/atlas_continue.py` 命令建议、`scripts/atlas_bug.py` 改按 requirement 模式；`atlas_workflow.py:750-755` `_verify_target_requirement_root` docstring/返回语义改为活跃卡必有 root（门后调用，解析失败已被 `requirement_root_unresolvable` 拦），`tests:4112,4204` 钉同批重定义；
- **`atlas workflow migrate-legacy`（一次性迁移工具）**：
  - 用法：`atlas workflow migrate-legacy [--unit <ID> | --all] [--slug <slug>] [--text <文本> | --from-file <文件>] [--apply] [--json]`；默认 dry-run；`--apply` 写（仅 `--apply` 持写锁并进 `mutating`；dry-run 不持锁）；`--unit` 与 `--all` 二选一（二者皆缺/皆给 ⇒ exit 2）；`--slug` 只配 `--unit`（同时给出时 `--slug` 覆盖由 `--unit` 派生的 slug；`--slug` 与 `--all` 同用 ⇒ exit 2）；`--apply` 与全局 `--dry-run` 同传 ⇒ exit 2；非法 `--unit` 形态报错 exit 2；
  - 作用域：活跃本地旧卡（无 `requirement_root` 且无 `meta.solution`）；`meta.solution` 旧卡报错并指 `atlas solution task create --requirement <REQ> --apply`（RFC-02 迁移）；归档卡跳过；`--all` 禁止与 `--slug`/`--text`/`--from-file`/`--unit` 同用（exit2）；`--all --apply` 逐卡独立转换，单卡失败继续其余并逐卡汇总，任一失败最终 exit 2；
  - 转换规则（单卡原子、保留证据）：
    1. 落点 slug = `--slug` 或 `--unit`（见上优先级；UNIT_RE 与需求 slug 同字符集；保留名 `archive/changes/bugs` 拒）；碰撞/已存在检查：若落点已存在且与本次计算**逐字节一致**（`requirement.md` + `items.md` 全字节）+ 卡仍无合法 root ⇒ 只 merge 卡（`action=repair`，不重建落点）；落点已存在且内容不一致 ⇒ 报错不动并给手工指引；`**类型**：初始需求`、`**状态**：候选`；
    2. 正文源 = 旧 `prd.md` 精确标题 `## 1. 任务背景与目标` 下正文（标题缺失/重复/定位失败 ⇒ 该卡报错不写，可用 `--text/--from-file` 覆盖）；空 ⇒ 用 title 兜底，仍空报错；
    3. 条目源 = 旧卡 `requirement-items.md` 直填四列表（表头含「原文」）逐行搬运；原条目 ID 必须匹配 `R-\d{2,3}`，否则该卡报错不猜改；原文含未转义 `|`/列数≠4 ⇒ 报错不写；旧表声明 `条目总数：0（本卡无外部需求原件）` 或 `无外部需求原件` 标记 ⇒ 落点 `items.md` 零行 + `条目总数：0`，卡领取表写 `领取条目数：0（本卡不承接需求条目）`（`CLAIM_NONE_MARKER`），**不伪造 R-01**；无条目表/零行且非豁免 ⇒ 用正文/标题生成一条 `R-01`（原文=正文）并同步矩阵行；`条目总数` 与行数相等；
    4. 卡改写：`task.json` 用 **merge 写**（读旧 dict，只增/改 `requirement_root`；保留 `status/created_at/paths/verify_attempts_tier/acs/affected_domains/split_group/split_entries/meta/assignee/治理键` 全部键；不调 `write_task_card` 重建）；`requirement-items.md` 整文件重写为领取引用表（`| ID | 来源 |` + 行 `ID | <rel>#<ID>` + `领取条目数：N`；**不得复用 `write_claim_items` 保留旧表**）；旧表原文另存 `requirement-items.legacy.md`；`prd.md` 用同一局部更新 helper：只替换 §1 正文为 `requirement_pointer_text(rel)`，其余章节/人工内容逐字节保留；`coverage-matrix.md` 保留原文件（行 ID 不变；缺失按 `write_coverage_matrix` 补骨架）；
    5. 迁移后落点为 `候选` ⇒ 用户补确认稿并置 `**状态**：已确认` 后 `plan`/`verify`/`finish` 生效；
    6. **不删卡、不归档、不改 task 状态、不改 `prd.md` 非 §1 内容**；幂等：已有合法 `requirement_root` 的卡跳过报告；落点一致+卡未改 ⇒ `action=repair`；落点冲突 ⇒ 报错不动；dry-run 全量预检（落点/条目/表头/ID/碰撞）后再 `--apply`；单卡写顺序：建落点临时目录 → rename → merge/局部写卡文件（先留旧字节，失败回滚；至少根落点成功后才改卡；卡写失败保留落点并报告 `partial`，重跑按 repair 幂等收敛）；JSON 结果状态含 `created`/`repaired`/`skipped`/`partial`/`error`。

#### 2.1.3 统一形态、判据与交付面

- **卡形态**：`task.json` `requirement_root` 必填（活跃卡）；`split_group`/`split_entries`/`verify_attempts_tier` 等既有键全部保留；无根卡只允许作为归档历史存在。
- **verify/finish 判据**：
  - 新门置于审查/收口前（§2.1.2 具体位置）；状态门 A 与无根门 cause 见上（uncharged）；attempts 记账：卡不存在不记账（不新建 `.atlas/tasks/<unit>/attempts.jsonl`）；活跃无根/unconfirmed/unresolvable 在非 dry-run 命中记一行 uncharged；`--dry-run` 一律不记账；
  - `coverage_matrix_findings` 三态（r2 M-14 / r3 N-m6）：无 `requirement-items.md` ⇒ 沉默（现状）；先独立探测文件中是否存在任意 markdown 表头行（不依赖 `first_table("原文","来源")`，它对既非原文也非来源的表头返回 None）：若存在表且表头含「来源」⇒ claim 判据；表存在但不含「来源」 ⇒ 一条 WARN「本卡条目表非领取引用表（旧直填格式已退役），请跑 `atlas workflow migrate-legacy`」并**短路**（不再用该表 ID 做矩阵漏覆盖/幽灵行对账）；此态只服务迁移中间态（verify 只作用于活跃卡；归档卡不可达）；
  - `requirement_root_findings`：活跃无根卡出声（WARN），归档无根卡忽略（把 `archived` 判定上移到 `continue` 之前）；该 finding 不进 `all_done`/`ledger_invalid` 判据（all_done 仍只看 relation/cross/duplicate/archived+completed）避免噪声误伤收口；
  - `verify --json` 成功行：活跃 requirement 模式卡必有 `requirement_root` 且已通过解析门，`requirement` 摘要键存在（原「无落点 ⇒ 键恒缺」钉退役，`tests:4112,4204` 改写）；`_verify_target_requirement_root` 只在门通过后调用、语义同步；
  - M230 保留前提：路径型引用解析失败仍保留「无法解析」文案（`tests:2713-2717`）；直填文本/文件拒绝用新的「需求落点/直填退役」文案；
- **测试与计数**：`tests/test_atlas_workflow.py` 148 处 `--requirement` 夹具同批迁移；直填专属用例删除或改为旧卡被拒/migrate 用例；**M230 保留**（路径型引用解析失败用例仍成立）；**M236 / M241 反转**（`普通文件`/`含斜杠文本` 现在必须 exit2，不再要求 rc0）；`tests/test_bug_workflow_integration.py:767,777` 文案钉；`tests/test_project_wiring.py` 指针钉；`tests/test_platform_skips.py` 四轨夹具/`platform_skips.json` baselines、门册用例数占位、地图行数锚/符号锚、变异编号上限、installer golden 重录；新增/改动均同批。

### 2.2 最强反方与证伪条件

- **最强反方**：删直填后无父级历史缺陷与小需求也必须建落点，维护成本上升；状态门 A 在 plan 位硬拒候选/已收口会打红未确认夹具与已收口回落；迁移工具增加一次性维护面；`write_task_card` merge 改造需回归覆盖。
- **证伪条件**（落刀轮实跑命令序列 + 原始输出）：
  1. 无父级缺陷/小需求路径：`atlas workflow requirement --slug x --text "..."; 编辑 requirement.md 置已确认; atlas workflow plan --unit T --requirement product/requirements/x` ⇒ rc0 生成 requirement 模式卡；任一失败即判边界缺口；
  2. 旧卡路径：旧直填卡 `verify --unit` ⇒ rc2 `requirement_mode_required`（uncharged，不扣预算、不撞 `budget_exceeded`）；`migrate-legacy --apply` 后 `task.json` 键集与迁移前相比只多 `requirement_root`（其余键逐键相等）；置 `已确认` 后 verify 正常进入审查；未置确认时 verify rc2 且 `paused_reason=requirement_unconfirmed`（可分辨两道门）；
  3. 候选/已收口门：候选落点 `plan` exit2、不写卡；已收口落点 `plan` exit2，但 `verify`/`finish` 放行（在途卡不被锁死）；
  4. 已有正常卡（有根、已确认/已拆）全流程 verify/finish 不因新门改变（反面包）。
- **被否方案**：
  1. 保留小需求直填 + 阈值 + `--direct`（r1 原案）：否，留下第二模式与逃生口；
  2. 保留无 `--requirement` 占位卡：否，唯一模式矛盾；
  3. 旧卡自动删除/归档同 ID 重建：否，丢证据且归档 ID 不可复用；改迁移工具原地转；
  4. 运行时兼容直填读格式（双轨）：否，0.7.0 大版本只留迁移工具作旧格式唯一读消费者；
  5. 候选态维持 WARN：否，按拍板 A；但门位分层（verify/finish 放行已收口/归档回落）；
  6. `migrate-legacy` 用 `write_task_card` 重建：否，白名单会丢未知键（r2 C-2）；改 merge 写。

### 2.3 刺痛代价与兼容性影响

- **破坏性变更（0.7.0）**：`plan`/`run` 文本/文件直填与无参建卡退役；重跑需带 `--requirement`；`plan` 状态门 A（候选/缺失/非法/已收口 exit2，归档回落同样）；活跃旧直填卡 verify/finish/plan 硬拒（`requirement_mode_required`/`requirement_unconfirmed`/`requirement_root_unresolvable` uncharged）；直填 `requirement-items.md` 四列表不再被 verify 接受（仅 `migrate-legacy` 读）；`split_source` 去 `unit`；`coverage_matrix_findings` 只认领取表；`VERIFY_GATE_STATUSES` 扩 `{已确认,已拆}` ⇒ verify 位对已确认落点新增两条键缺 WARN（`tests:3883-3894` 反转）。
- **升级须知**：① 先升级 0.7.0；② `atlas workflow migrate-legacy --all` dry-run 检查后 `--apply`；③ 每个迁移落点补确认稿并置 `已确认`；④ 之后 `plan`/`verify`/`finish` 一律带 `--requirement <落点>`；⑤ 已归档旧卡保留不动，不作判据；⑥ solution 成员旧卡按 RFC-02 路径迁移。
- **长期维护成本**：净删直填骨架/占位/保指针/双表头（原 `raw_req is None` 三类 split 判据块与 `reference.md:538` 第 4 条同批删除）；增加一次性迁移工具、三个 uncharged 门与 merge 写；迁移工具不设内置版本移除计划（需要退役时另开决策）；判据面更小。
- **新增必填前置兼容（T3）**：卡必须有 `requirement_root`；旧卡由 `migrate-legacy` 迁移，不保留旧解析双轨；模板/夹具/文档同批。

---

## 3. 改动面清单（落刀轮按此实现）

- [ ] **契约 / 文档**
  - `shared/single-source.md`：§1 需求卡行删「直填模式保留」；§4 直填段与 §12 D211 段中「普通文本文件…直填保留」「直填模式不适用」改判；补 `atlas workflow requirement` 与 `migrate-legacy` 一次性转换口径；
  - `rings/facts/reference.md`：§12.2 第 4 条（`:530`）、§12.3（`:535-539`：直填退役、重跑必带 `--requirement`、状态门 A 分层）、§12.6 生效矩阵直填行（`:588`）删除/改写；同步状态 ≥已确认口径；
  - `shared/layout.md`、`shared/gates.md`（`:63-65`：新 cause/状态门/直填退役/migrate、`fact_writeback` 行、M230/M236/M241 反转、双词表描述、11 键联动由 RFC-02；`:67` `defect_intent` WARN 行）、`shared/gates.md:73`（窄写边界见 RFC-02）；
  - `patches/project-wiring/agent-pointer.md`（`:15,:19` 改为需求落点/`requirement` 命令/无父级缺陷自建落点）、`skills/atlas-change/SKILL.md`、`skills/atlas-onegate/SKILL.md`、`skills/atlas-facts/SKILL.md`、`skills/atlas-structure/references/spec-task-planning.md:18-19`；
  - `docs/guide/quick-start.md`、`RUNBOOK.md`、`README.md`、`bin/atlas.js`（A 侧 `:27` workflow 子命令族、`:64` workflow plan 示例；`:37/:72-80` 属 RFC-02 solution 段）、`scripts/atlas_workflow.py` 模块 docstring/argparse help；`docs/guide/solution.md` 由 RFC-02 同批改；
  - `docs/map/{cli,index,gates,atlas-map.html}`：命令族/行数锚/符号锚/用例数/变异编号上限；`DESIGN.md` 新增决定行（D232 号由落刀顺序定）；`CHANGELOG.md` `[Unreleased]`。
- [ ] **代码**
  - `_support/workflow_plan.py`：删 `write_requirement_items`/直填分支；`decompose_requirement` 只落点模式；`write_task_card` 必填 root + 增量 merge 写（保留未知键并回归全部消费点）+ `extra_meta`/`assignee` 原子写入 + 对已有卡 `prd.md` 局部更新 helper（§2.1.1）+ 新卡全量；`write_claim_items` 唯一领取表；新增 `create_requirement_root`（原子写、复用 `requirements/.tmp/` 同卷容器、名称/落点/条目校验、条目总数一致、0/999/`|` 拒绝、保留名、`--text/--from-file` 等价来源；参数支持 `kind`（初始需求/跨仓子需求）、`extra_fields`（跨仓来源）、`status`（候选）供 RFC-02 复用）；`REQUIREMENT_FIELD_KEYS` 不扩（A 侧 11），`REQUIREMENT_TYPES` 扩展属 RFC-02；
  - `scripts/atlas_workflow.py`：
    - `cmd_plan`：`--requirement` 必填、只收落点、文本/文件 exit2、状态门 A（含已收口与归档回落文案）、活跃无根卡拒绝（^unit$∪^unit-\d+$）、`split_source` 收窄、prune 无根保护；**删除**原 `if raw_req is None:` 三类 split 判据块（无参恒 exit2）；删占位/回退/`prev_root` 分支；
    - 新增 `cmd_requirement`（`--slug/--text/--from-file/--title/--dry-run/--json`；加入 `dispatch_map`；非 dry-run 进 `mutating` 持锁，dry-run 不持锁）；
    - 新增 `cmd_migrate_legacy`（`--unit/--all/--slug/--text/--from-file/--apply/--json`；仅 `--apply` 进 `mutating` 持锁；转换规则 §2.1.2）；
    - `cmd_verify`：顶部只读卡解析 + `resolve_requirement_root` 解析 + 无根/unconfirmed/unresolvable 三门（dry-run 只读判，不记账；卡不存在不记账；坏账本 `environment`）；`cmd_finish`：解析后、dry-run 早退与 change backflow 之前只读门（早退前用 `die(code=2)+JSON`，不 raise FinishError）；`finish_task`/`_validate_finish_gates`/`preflight_finish`/`atlas_continue.py:425-431` 接同一判据；`--force` 不绕；
    - `cmd_run` `--dry-run` 先校验 `--requirement`；`_verify_target_requirement_root`/JSON 成功行语义改必有 requirement 摘要（门后解析）；dispatch 提示/状态下一步命令；solution 根 `plan`/`run` 拒绝（与 RFC-02 同批，`atlas.solution.yaml` 探测）；
  - `_support/workflow_verify.py`：`coverage_matrix_findings` 三态（含任意表头探测 + 短路）；`requirement_root_findings` 活跃无根发声、归档忽略（archived 上移）、不进 all_done/ledger；`verification` 状态门辅助与 `requirement_change_package_findings` 状态集；`workflow_verify.py:365-389`/`workflow_finish` 假收口 WARN 对 RFC-02 新类型豁免（联动）；
  - `_support/workflow_finish.py`：接入门（位置/ cause）；`requirement_closeout` 状态门联动；`_validate_finish_gates` 调用点行为；
  - `_support/workflow_causes.py`：新增 `requirement_mode_required`、`requirement_unconfirmed`、`requirement_root_unresolvable`（均 `charged=False`）；`_support/bug_backflow.py:906-924` 增 `warnings` 通道与豁免；
  - `_support/workflow_progress.py:67,370`、`scripts/atlas_continue.py`（命令建议与 `:705` 保持 skipped）、`scripts/atlas_review.py`（`main()` 入口门 + `:620-641` `seal_bug_anchor` 保留 skip）、`scripts/atlas_bug.py:311-317`、`_support/workflow_dispatch.py`（无直填字样，不改）、`_support/solution_task.py` 交界（`write_task_card` `extra_meta`/assignee/merge；RFC-02 主改）、`bin/atlas.js`。
- [ ] **测试防线**
  - `tests/test_atlas_workflow.py`：148 处 `--requirement` 夹具迁移/改写 + 8 处无参 `plan` 调用（`:1145,1597,1599,1604,1690` 等）+ `_plan_and_dispatch` 38 处与 `finish --force` 族改写/反转；删/反转直填专属（M236/M241 反转，M230 保留且断言「无法解析」文案）；新增 `workflow requirement`（文本/文件、四列表、`|` 拒绝、0/999、保留名、碰撞、dry-run/json、`--dry-run` 不持锁）；`plan` 无参/文本/文件/候选/已收口 exit2（含归档回落 plan 仍拒）；活跃无根卡 verify/finish/plan exit2（三 cause uncharged，dry-run 只读不记账，卡不存在不建 attempts，`--force` 不绕，归档忽略/已收口放行，候选 verify 为 `requirement_unconfirmed`，root 不可解析为 `requirement_root_unresolvable`）；`migrate-legacy`（dry/apply、`--apply` 才持锁、键集只增 root、`prd.md` 非 §1 不变、旧表另存、无外部需求豁免、`repair` 半完成收敛、`--all`/参数组合、meta.solution 指引）；merge 写保留未知键/治理键 + `extra_meta`/assignee 原子写 + 已有卡 prd 局部更新保留 §2/§3；`coverage_matrix_findings` 三态（含表头无原文/来源 WARN+短路）；`verify --json` 新语义；`_verify_target_requirement_root` 新语义；`validate_backflow.warnings` 打印； `tests:3883-3894` 状态门控表反转；
  - `tests/test_bug_workflow_integration.py:767,777`、`tests/test_project_wiring.py`、`tests/test_workflow_progress.py`、`tests/test_workflow_state_matrix.py`、`tests/test_solution_task.py`（RFC-02 联动）；
  - 平台四轨 fixture 实时 collected 重写 + `tests/platform_skips.json` baselines；门册用例数、地图行数锚/符号锚、变异编号上限、installer golden 重录；首跑三测试 `pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q`。
- [ ] **落地顺序 / 依赖（三段，与 RFC-02 同批 0.7.0）**
  1. **原语批**：RFC-01 非门原语（`create_requirement_root`、`write_task_card` root/merge/`extra_meta`/已有卡 `prd.md` 局部更新、`atlas workflow requirement` 命令）+ RFC-02 `solution_task.py` 适配同批落；**不启用** A 的两个新门；
  2. **B 批**：RFC-02 父/成员落点生成、清单迁移与行级回填、`solution task create` 输出 `requirement_root`、旧跨仓卡 `action=migrate`、`solution check` 判据、solution 根 `plan`/`run` 拒绝；
  3. **A 门批**：启用本 RFC 的活跃无根/unconfirmed/unresolvable 门与 `plan` 拒绝面/状态门 A（verify/finish/plan）；`migrate-legacy` 对 `meta.solution` 卡报错指向 `atlas solution task create --requirement <REQ> --apply`；若 RFC-02 未落地，A 门不得启用（不得让 solution 成员卡被硬拒）。

---

## 4. 验证与测试结果（落刀轮填写）

- 相关单测：`tests/test_atlas_workflow.py`（248 条）、`tests/test_requirement_only_mode.py`（新增 18 条）、`tests/test_bug_workflow_integration.py`（39 条）、`tests/test_project_wiring.py`、`tests/test_workflow_progress.py`、`tests/test_workflow_state_matrix.py`、`tests/test_solution_task.py`（22 条）等全部通过；
- 全量：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q` ⇒ **3529 passed, 10 skipped, 14 subtests passed in 608.61s**（2026-12-22 实测）；
- 自检：`python3 scripts/atlas_check.py --fast` ⇒ `OK`（`后置登记 ok`）；装配：`python3 tests/test_install_selfcheck.py` ⇒ `PASS`（6 项 ok）；golden：`/opt/homebrew/bin/python3.12 proposals/RFC-20261103-04-installer-golden/harness.py --check` ⇒ `PASS`（8/8 场景一致，改后 `--record` 重录）；
- **变异钉（已写入门册，四段协议逐字节还原复绿；原始证据 `.atlas/runs/mutation-proof/issue-114/M359.txt`～`M361.txt`）**：
  - **M359**（摘 `plan` 唯一入口/状态门守卫）：注入 rc=1（无参/候选/已收口钉红）· 还原 rc=0 · 字节一致=True；
  - **M360**（摘活跃无根卡 verify/finish `requirement_mode_required` 门，含 uncharged/rc2、`--force` 不绕）：注入 rc=1 · 还原 rc=0 · 字节一致=True；
  - **M361**（摘 `migrate-legacy` 转换/merge 键保留/幂等守卫）：注入 rc=1 · 还原 rc=0 · 字节一致=True；
- **结果填写**：见上；留出集与触发面 (b) 原始输出见 §4.5（`.atlas/runs/holdout/issue-114/`）。

### 4.5 留出验证（按 `RFC-20261026-03`）

- **触发面核对**：本 RFC 改门/校验器/契约，触发 §4.5 (b)。当前草案轮 `git diff --name-only` 无代码路径（仅 proposals 文档）；落刀轮必须附 `git diff --name-only` + `scripts/closeout_derive.py --diff-base <ref>` 原始输出与路径族核对。
- **三态结论：未闭族**（不宣称闭族）。留出集与判据：
  - 留出集（落刀轮从真实采纳仓脱敏构造，**不得复用本 RFC 测试夹具**）：① 一份带未知键（`meta`/`assignee`/治理键）的旧活跃直填卡 + 直填四列表含 `条目总数：0（无外部需求原件）` 豁免标记；② 一份带自定义 `layout.assets_root` 的项目（非默认 `product/`）；
  - **独立性三条**：① 判据输出翻转——旧逻辑对①直填卡 verify/finish 放行（rc0），新逻辑 `requirement_mode_required` 拒绝（rc2）且迁移后经确认走 requirement 模式；② 变异增量杀伤——M359/M360/M361 摘门时既有测试钉全绿而留出集红；③ 结构不可达——①取自真实采纳仓旧卡（未知键组合/豁免标记/实际原文字段），不可由既有测试夹具只改日期串/通道/增删行得到；②来自非默认 assets_root，现有夹具默认 `product/` 不可派生；
  - **pre-fix 红**：修复前按 `plan/verify` 旧逻辑，旧直填卡 rc0、目录回落状态门行为与要求不一致；留出集在改造前必须实跑红并留原始输出；
  - **post-fix 绿**：落刀后同一留出集经 `migrate-legacy`/rc2 门/确认/verify 流程按预期转换或拒绝；
  - **反面包**：正常有根已确认/已拆卡全流程不误拦；归档旧卡不作为判据；
  - **残留风险**：旧直填四列表原文的 `|`/畸形表迁移失败需手工介入；`write_task_card` merge 改造回归所有治理键消费点（receipt/governance/continue）。
- **耗时与评审**：r1 双评 + r2 复核 + r3 终审 + 落刀轮全量；结果记本节 + 评审报告；落刀轮在 `duty-review/QUEUE.md` 观察室追加一行（owner @sunwenzhe / 补验期限 2027-03-31 / 升室判据：留出集或迁移/状态门回归 / 出室判据：连续两批无同类病案 / 车道：慢车道），登记前不得宣称闭族。

- **落刀轮实测记录（2026-12-22）**：
  - 触发面 (b) 原始输出落 `.atlas/runs/holdout/issue-114/trigger-b-raw.txt`（`git diff --name-only` + `git status --short` + `python3 scripts/closeout_derive.py --diff-base HEAD`）：路径族覆盖 `_support/` / `shared/` / `rings/facts/reference.md` / `scripts/` / `validators/` / `templates/` / `patches/project-wiring/` / `skills/` / `tests/` / `docs/map/` / `docs/guide/` / `bin/atlas.js` / `DESIGN.md` / `CHANGELOG.md`；派生器命中步骤 1/2/3/5/7/13，另报 1 条既有 WARN `patches/project-wiring/agent-pointer.md` 未命中触发表（触发表覆盖面提示，非本批判据漏检）；无未登记后置措辞。
  - **三态结论：未闭族**（已按 ledger 通道在 `duty-review/QUEUE.md` 观察室登记观察行，owner=@sunwenzhe / 补验期限=2027-03-31 / 升室判据=留出集或迁移/状态门回归 / 出室判据=连续两批无同类病案 / 慢车道）。
  - **留出集两个独立轴实跑**（原始输出 `.atlas/runs/holdout/issue-114/rfc01-a-real-legacy-card.txt`、`rfc01-b-custom-assets-root.txt` 与对应 `*-facts.txt`）：
    - 轴① 真实形态旧活跃直填卡（带 `meta`/`assignee`/`resolves_incidents`/`doc_ids`/custom unknown keys + `条目总数：0（本卡无外部需求原件）` 豁免）：pre-fix 旧包 `verify --dry-run`/`finish --dry-run` 均 rc0、旧 `plan` 无参 rc0（判据翻转）；post-fix 未迁移时 `verify`/`finish --dry-run` rc2 `requirement_mode_required`（JSON `paused_reason`），`plan` 无参/文本直填 exit2；`migrate-legacy --unit HF-OLD --apply` 后 task 键集只多 `requirement_root`（`key_preserved=True`）、§2/§3 逐字节保留（`non_s1_preserved=True`）、豁免零条不伪造 R-01（`zero_items_contains_R01=False`）、旧表另存 `requirement-items.legacy.md`（`legacy_saved=True`）；确认后 `verify`/`finish --dry-run` rc0、归档旧卡 rc0 跳过；反面包正常已拆根卡 `plan`/`verify --dry-run` rc0。
    - 轴② 自定义 `layout.assets_root: docs/product` 工程：pre-fix 旧包 `plan` 无参 rc0 / `verify --dry-run` rc0；post-fix `atlas workflow requirement` 原子写 `docs/product/requirements/hf-custom`（`custom_req_root=True`，默认 `product/requirements` 不存在），确认后 `plan`/`verify --dry-run` rc0；`migrate-legacy --slug` 同样写入自定义根（`legacy_migrate_custom_root=True`）。
  - **残留风险**：旧直填四列表原文含未转义 `|` / 畸形表需人工介入（迁移显式报错不猜改）；`write_task_card` merge 改造回归全部治理键消费点（3529 全绿覆盖 receipt/governance/continue/solution task）；旧 `meta.solution` 卡走 RFC-02 的 `atlas solution task create --requirement <REQ> --apply`。

---

## 5. 评审意见处置表（r1 双评 + r2 复核 + r3 终审）

| 条目 | r4 处置 |
|---|---|
| r3 N-M1 plan 归档回落口径 | 门位 status-first：plan 对归档回落同样过门 A（已收口 ⇒ exit2）；`reference.md:530` 改判；归档回落只服务 root 解析与 verify/finish；用 resolver 不 `Path.exists` |
| r3 N-M2 migrate 半完成重入 | 规则 1/6 增加 `action=repair`：落点与本次逐字节一致 + 卡无 root ⇒ 只 merge 卡；不一致报错；JSON 含 `created/repaired/skipped/partial/error` |
| r3 N-M3 prd 重写推翻保留 | `write_task_card` 对已有卡 `prd.md` 改局部更新（header/`atlas-acceptance:`/§1，保留 §2/§3/人工节）；migrate 共用 helper；证伪条件统一为 migrate 键集只多 root；白名单键按落点重算说明 |
| r3 N-M4 落刀顺序循环 | §3 改三段（原语批含 A 原语 + RFC-02 solution_task 适配 → B 批 → A 门批）；RFC-02 同步 |
| r3 N-M5 三类 split 判据 | 删除 `if raw_req is None` 块与 `reference.md:538` 第 4 条；测试改断言缺 `--requirement` exit2 |
| r3 N-M6 root 不可解析 | 新增 cause `requirement_root_unresolvable`（uncharged rc2）；verify/finish 先 resolver 后状态；`_verify_target_requirement_root` 门后调用，JSON 成功恒有 requirement 键；归档回落用 resolver |
| r3 N-M7 defect_intent WARN | `validate_backflow` 增 `warnings` 通道；四调用点打印 `WARN（缺陷意图）`；门册改 `gates.md:67`；测试两态 |
| r3 N-M8 temp 命名 | 复用既有 `requirements/.tmp/<slug>.<rand>/` 容器（`validate_bug_ledger` 已排除）；清理空 `.tmp/` |
| r3 Minor | `gates:63`/`tests:3883-3894` 状态集反转与兼容声明；`bin/atlas.js` 改 `:27/:64`；review 入口语义明确；attempts 记账规则（卡不存在不记、dry-run 不记）；cmd_finish 早退前 `die(code=2)+JSON` 不 raise；coverage 任意表头探测+短路；migrate 参数组合；§4.5 独立性三条+QUEUE 观察行承诺；删除 0.8.0 移除承诺；M230「无法解析」文案保留；测试迁移面补 8 无参 plan/38 `_plan_and_dispatch`/force 族；prune 防御保留说明；migrate 仅 `--apply` 持锁 |
| r1/r2 全表 | 见 r3 处置（本表上方/§5 原表保留），未列项不变 |

| 条目（r1/r2，沿用 r3 处置） | 处置 |
|---|---|
| r1 A-C3/B-C3 charged/预算/证据 | `requirement_mode_required` + 新增 `requirement_unconfirmed` 均 `charged=False`；门位前置于预算门；`--force` 不绕；`migrate-legacy` 不删卡 |
| r1 A-M2/B-M3 门前置位置/dry-run/归档/JSON | 具体位置修正：verify 顶部新增只读卡解析（`atlas_workflow.py:878-905` 前）、`--dry-run` 只读判不记账；finish 在 `cmd_finish` 解析后/`dry_run` 早退与 backflow 前 + `finish_task` 在 reconcile/deferred 前 + `_validate_finish_gates`/preflight/continue 同判据；归档/已收口放行；JSON `paused_reason` |
| r1 A-M3/B-M11 prune/prev_root/split 判据 | prune 无根卡保护；`write_task_card` 删 `prev_root`；拒绝面 `^unit$∪^unit-\d+$`；原三类 split 判据保留语义；`split_source` 去 `unit` |
| r1 A-M4 旧卡出路 | `migrate-legacy` 原地转换 + 不删卡；旧表另存 `requirement-items.legacy.md`；无外部需求豁免不造条目；不要求 rm -rf |
| r1 A-M5/B-M7 items.md | 四列表 + `条目总数：N` + `R-\d{2,3}` + 0/999 exit2 + `|` 拒绝/单行/— 列；验证 round-trip 测试 |
| r1 A-M9/B-M11 漏改面 | §3 补全：`spec-task-planning.md`、`dispatch:646`、`progress:67,370`、`continue:425-431/705`、`review:626`、`atlas_bug:311-317`、`bin/atlas.js:27/:64`（A 侧；solution 段 `:37/:72-80` 见 RFC-02）、`atlas_workflow.py:8/750-755`、M230 保留/M236/M241 反转；删 `workflow_dispatch` 噪声；`test_bug_workflow_integration:767,777` |
| r1 A-M12/r2 M-13 §4.5 | 独立 `### 4.5` 节：触发面 (b) 原始输出要求、留出集（真实脱敏旧卡 + 自定义 assets_root）、pre/post/反面包、残留风险、三态=未闭族；QUEUE 行在落刀轮按补验情况登记 |
| r1 A-M13 候选态门 | 门位分层：plan 硬拒候选/缺失/非法/已收口；verify/finish 硬拒候选/缺失/非法、放行已收口/归档回落（r2 C-1）；`VERIFY_GATE_STATUSES` 扩 `{已确认,已拆}`（r2 M-10） |
| r1 A-M14 原子性 | temp 在 requirements 同卷、rename 前复检、失败清理、`--dry-run/--apply` 不并存；migrate 先建落点再 merge 卡、幂等重入（语义见 §2.1.2） |
| r2 C-1 已收口锁死 | 门位分层 + 四处契约改判 + 文案删「置回已确认」（§2.1.1/§2.3/§3） |
| r2 C-2 write_task_card 白名单/第二调用点 | `write_task_card` 增量 merge 保留未知键/治理键；`solution_task.py:46-60,402-415` 列为交界；证伪条件补「迁移后重跑 plan 键集只多 root」 |
| r2 M-1 verify 门位不存在 | 明确在 `cmd_verify` 顶部 `_read_tasks_root` 后新增只读卡解析；卡不存在/坏账本/dry-run 行为写死 |
| r2 M-2 finish --dry-run 早退 | dry-run 只读门前置到早退之前（与 verify 对齐） |
| r2 M-3 finish 门副作用 | 门前移至 cmd_finish top 与 finish_task 开头（reconcile/deferred 前），无写盘 |
| r2 M-4 finish 三调用点 | `preflight_finish`/`finish_task`/`atlas_continue:425-431` 行为声明；`:705` 保持 skipped |
| r2 M-5 plan 拒绝面 | 活跃无根卡 ∩ ID 形态；原三类 split 判据改挂新门后保留 |
| r2 M-6/M-7/M-8 迁移细则 | 整文件重写领取表 + 旧表另存；无外部需求零条目 + CLAIM_NONE_MARKER；`|` 拒绝、单行、页码章节 `—` |
| r2 M-9 defect_intent | type ∈ {初始需求, 跨仓子需求} 且无 record.json 时降非阻断 WARN；报告原文仅进 requirement.md 正文或 work/ 其它名；改 gates:65 + 测试 |
| r2 M-10 verify WARN 门控 | 扩 `VERIFY_GATE_STATUSES` 为 `("已确认","已拆")` |
| r2 M-11 原子性残留 | 同卷临时目录、rename 复检、父目录语义、双 flag 冲突 |
| r2 M-12 跨 RFC 依赖/命令名 | 落刀顺序写明；`migrate-legacy` 指向 `atlas solution task create --requirement <REQ> --apply`；RFC-02 未落则 A 门不启用 |
| r2 M-14 coverage 三态 | 缺文件沉默 / 含来源 claim / 表头不符 WARN 指引 |
| r2 Minor | 行号统一 `:273-347`；§5 行号/编号修正；M230 保留；`atlas_continue:705` 说明；`spec-task-planning.md` 纳入；去 workflow_dispatch 噪声；`_verify_target_requirement_root` 纳入；模板不预填字段并在确认时按 B2 补；slug 派生/`--all` 组合/失败汇总写明；迁移候选可分辨断言；`requirement_root_findings` 不进 all_done 判据 |
| r1 B 侧意见 | 全部移交 RFC-02（状态门 A 对父/成员落点口径、窄写边界、资产根、schema 等见 RFC-02 r3 §5） |

---

## 6. 落刀记录

- **2026-12-22**：r4 实现落刀工作树（待维护者指示提交/推送/发版；同批 0.7.0）。改动面按 §3 全量落地；M359–M361 四段变异证据 `.atlas/runs/mutation-proof/issue-114/`；留出集与触发面 (b) 原始输出 `.atlas/runs/holdout/issue-114/`；QUEUE 观察行已登记（owner=@sunwenzhe / 2027-03-31 / 慢车道）。全量：**3529 passed, 10 skipped, 14 subtests passed in 608.61s**；`atlas_check --fast` OK；`test_install_selfcheck.py` PASS；installer golden `--check` 8/8 PASS。
