# REVIEW-20261222-01-b · RFC-20261222-01 r1 独立评审（B 路）

> 轮次：r1 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261222-01-requirement-only-mode.md`（215 行，未跟踪）+ 其引用的仓内文件
> 事实基线：`HEAD = ed9ec5b`
> 结论：**需重大调整**（3 Critical + 11 Major；方向不在本报告重开）

## 独立复述

方案把执行层直填/无 `--requirement` 占位建卡退役，改为每张卡从需求落点领取；新增 `atlas workflow requirement`；活跃无根卡 verify/finish/plan 硬拒。solution 跨仓层拆三层：父完整需求落点、成员 `跨仓子需求` 落点、父清单 `requirement_root` 引用并删 `scope`；父仓 `solution requirement create` 跨仓写成员落点；`task create` 改读成员落点/成员 AC。

## 事实核验（要点）

- `cmd_plan` 落点未命中回退文本/文件（`atlas_workflow.py:325-347`）、无参占位（`:349`）✅
- `write_task_card` `effective_root = requirement_root_rel or prev_root`（`workflow_plan.py:1663-1670`）是第二条「无参保指针」路径 ⚠️
- `verify` 覆盖/落点对账是审查后 WARN（`atlas_workflow.py:1034-1037`）；`requirement_root_findings` 无根 `continue`（`workflow_verify.py:235-236`）✅
- `finish` 仅 `task.get("requirement_root")` 才给 `requirement_closeout`（`workflow_finish.py:1501-1503`）✅
- `solution.py:660-662` scope 必填、`:2064` 写 scope；`solution_task.py:402` 直写无根卡、`:279` 写 scope ✅
- RFC 引用行号：`workflow_plan.py:373-560` 实为 `:373-478`；`write_requirement_items` `:1595-1624`；`workflow_finish.py:961-969` 是 `all_closed` 分支；`tests/test_atlas_workflow.py` `--requirement` 实测 **148 行**（RFC 写 144）❌
- `validate_increment_lineage` 现状已接受任意 base 类型（`:356-360`），无需改代码 ✅
- 归档旧卡「不参与判据」：verify 现状成立，**finish 不成立**（`atlas_workflow.py:1127` `include_archived=True`）⚠️
- `requirements_digest` 只投影五键，不含 `scope/task_slug`，换字段不使存量锁摘要失配 ✅

## Critical

- **C1 自举死锁**：`requirement_root` 必填 + `solution requirement create` 依赖清单已声明成员行 + 落点存在性校验 ⇒ 新仓第一步不可执行；旧清单带 `scope` 时 parse 层直接 `SolutionError`，走不到迁移。建议：parse 只校验形态、存在性归 `solution check`；或 create 支持创建清单行（`--task-slug`）。
- **C2 迁移指引不可达**：`load_manifest` 在 `check_solution` 首行无条件校验，schema 错直接 exit 2，`solution check`/`task status` 无法输出「哪行缺什么、怎么补」。需 CLI 捕获渲染固定迁移指引，或把缺失降为 check FAIL（exit 1）。
- **C3 `requirement_mode_required` `charged=True` + 预算门在前**：旧卡两次 verify 撞 `budget_exceeded` exit 3，重建文案打不出；「清理旧卡目录」= `rm -rf` 丢 `attempts.jsonl`/`review.json`/`deferred.md`，与「不删历史」冲突。建议 `charged=False`；或门前置且不记账；明确 `finish --force` 不绕；旧卡留存给可执行动作（先 `git add`/归档）。

## Major

- **M1 窄写扩张与已登记契约冲突**：`shared/solution.md:3/:176`、`shared/gates.md:73`、`shared/layout.md:127`、`docs/guide/solution.md:15/:28` 均写「只写成员 `.atlas/tasks`、不写成员资产」；RFC 只列 §6。需显式改判并全列。
- **M2 成员卡 acs 换源在单卡模式不过滤方案层 AC**：`decompose_requirement` 单卡分支 `:396-421` 无 `AC_DOMAIN_CARD_RE`/`AC_PLAN_CARD_RE` 过滤；成员切片含 `AC-SOLUTION-001` ⇒ 卡 acs 含方案层 AC、`affected_domains` 反推 `solution` 域；成员 E2E 判据漂移。需钉死成员 AC 口径（过滤后）+ 无合法成员 AC fail-closed。
- **M3 成员资产根硬写 `product/`**：`shared/solution.md:91` 要求读成员自己的 `atlas.config.yaml`；单源在 `_support/solution.py:837 _member_assets_root`；RFC 示例硬写 `product/`。
- **M4 `requirements[].id` 收紧为需求 slug 语法** 是破坏性变更未进升级须知；连带父落点目录名、`meta.requirement`、E2E 索引 `需求` 列、`ac-crosswalk.md` `需求` 列。
- **M5 `(member, task_slug)` 唯一性无判据**：`validate_manifest` 只守 `(id, member)`；两个 id 同 member/task_slug ⇒ 建第二个落点才炸；需增 `(member, task_slug)` 唯一 + `requirement_root` 末段 == `task_slug` 不变式。
- **M6 跨仓两笔提交无原子性 + 成员 dirty ⇒ `solution check --strict` 必红**：成员 `requirements/` 不在忽略面；需固定「落盘 → 成员提交 → 父提交清单 → lock → strict」顺序与 dry-run 输出待提交文件。
- **M7 新 `items.md` 形态未对齐既有解析器**：`_node_items_map` 要含「原文」列表；`_requirement_item_exists` 要 `| ID |` 行；`validate_increment_lineage` 强校 `条目总数`；提取 0 条应 exit 2；ID `R-\d{2,3}`。
- **M8 `跨仓子需求` 不写 `affected_domains`/`fact_snapshot`** 与「字段要求同初始需求」自相矛盾；需写全或给键缺豁免并同步 gates。
- **M9 `REQUIREMENT_FIELD_KEYS` 11→12 连带**：`tests/test_atlas_workflow.py:3869-3870` 硬钉 len==11；两处 docstring + `fact_writeback.py:4`；`_global_fact_snapshot_segment` 终止键集变化。
- **M10 删 `scope` 的 6 处直接索引未列**：`solution.py:660-662/:698/:2064`、`solution_task.py:279/:365/:379`；`--resume` 判据失锚（改「指针含 `requirement_root` 行」等）。
- **M11 漏项清单**：`atlas_bug.py:314-315` + `test_bug_workflow_integration.py:767,777`；新子命令未进 `dispatch_map`/`mutating`（无写锁）；`dispatch` 人读分支 `:646`；`progress:67`；门册 `gates.md:63/:64/:73` 与 M230/M236/M241 钉（M236 语义相反）；`split_source` 闭集含 `unit`；`--prune-orphans` 无根卡守卫；`write_task_card` 保指针第二路径；两套 slug 校验（`_valid_task_slug` 拒 `MM-DD-` 前缀，收紧须保留）；`create_tasks` 改走 decompose 的 `PlanError` 映射；归档旧卡的 `archived` 判定顺序；`run --dry-run` 口径；148 vs 144。

## Minor

- m1 `requirement --requirement <文本>` 与 `plan --requirement <落点>` 同 flag 语义反转，建议 `--text/--from-file`；
- m2 保留名仅拒 `archive`，建议也拒 `changes`/`bugs`；
- m3 `R-\d{2,3}` 上限 999 应显式拒绝更多；
- m4 `跨仓子需求` 是否允许挂 `changes/`/`bugs/` 未表态；
- m5 地图行数锚/符号锚落刀首跑三测试；
- m6 变异钉 M359-M361 编号需复核；
- m7 §3「落刀轮若发现真实采纳仓旧卡样本…」是无 owner 的条件句，按后置三态处理；
- m8 `--direct` 不存在，删掉该句。

## 可逆性 / 验收 / 留出验证

- 数据面不可逆：清理旧卡 = `rm -rf`；`scope` 删除后历史文本只可从 git 找回；未给旧卡数据留存判据。
- §2.2 证伪条件草案阶段不可判定（依赖尚未新增的命令）；应改为落刀轮固定命令序列 + 原始输出。
- **§4.5 缺节**：未按 `proposals/TEMPLATE.md:87-95` 写留出集/pre-fix 红/post-fix 绿/反面包/三态；若选「单案修复（无留出集）」须评审确认 + `duty-review/QUEUE.md` 观察行（owner/补验期限/升室/出室/慢车道）+ 残留风险，且不得宣称闭族；触发 (b) 草案轮 `git diff --name-only` 为空须显式声明落刀轮附原始输出。

## 建议

1. **拆 RFC**（A 执行层 / B solution 跨仓）——独立破坏面与回滚面；B 的 C1/C2 不应拖住 A 的 #114 修复。
2. 最小化 A：只做入口拒绝 + `workflow requirement` + 活跃无根卡拒绝（uncharged），直填旧解析分支降级归档只读另案退役。
3. 最小化 B：`requirement_root` 可选（声明则必须合法）、`scope` 标 deprecated WARN + 迁移指引、成员自建落点、父仓只引用不跨仓写。
