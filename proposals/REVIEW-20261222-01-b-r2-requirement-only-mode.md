# REVIEW-20261222-01-b-r2 · RFC-20261222-02 r2 复核（B 路）

> 轮次：r2 复核 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261222-02-solution-cross-repo-requirement-layer.md`（r2）+ RFC-01 r2 + r1 REVIEW a/b + 仓内文件
> 事实基线：HEAD = `ed9ec5b`；工作树仅 proposals 文档
> 结论：**修后通过**（方向与根因已闭合；剩 2 Critical 残留 + 8 Major + Minor）

## 已核验无误

- 6 处 `scope` 直接索引：`solution.py:660-662/:698/:2064`、`solution_task.py:279/:365/:379`。
- `requirements_digest`（`solution.py:1395-1413`）只投影五键，删 scope/加 root 不使存量锁摘要失配。
- `REQUIREMENT_TYPES` 四消费点、`REQUIREMENT_FIELD_KEYS` 11 键钉（`test_atlas_workflow.py:3869-3870`）、11→12 四处注与终止键行为。
- `requirement_relation_findings` 对 `跨仓子需求` 零代码/须进类型闭集；`validate_increment_lineage:357-361` 任意 base 类型；`bug_backflow.validate_backflow:906-924` + `validate_bug_ledger:249-250` 的 `defect_intent` 风险；`check_e2e_precondition:618-665`；`check --strict` 成员 dirty FAIL；两套 slug 判据现状等价；M359–M364、D232/D233 可用；引用行号准确（除 `bin/atlas.js` 实际 `:37/:72-80`、`solution.md:130` 属 §3.1）。

## Critical（r1 残留）

- **C1' 清单收紧仍走 parse 抛错 ⇒ 迁移指引对 `id`/`task_slug`/唯一性维度不可达**：
  - 依据：§2.2 把 `id` slug、`task_slug` 收紧、`(member,task_slug)` 唯一放 `validate_manifest`；`check_solution:3599` 首行 `load_manifest` 无 try；`scripts/atlas_solution.py:452-454`/`:701-703` 对 `SolutionError` 一律 exit 2 无报告。
  - 建议：把这三项从 `validate_manifest` 降为 `check_solution` 的 FAIL 行 + 迁移指引（与缺 root 同档），parse 只做识别；或 CLI 入口捕获 `SolutionError` 渲染固定迁移指引块（行号+命令）并写进 §3 代码清单。
- **C2' RFC-01 引用的 `atlas solution requirement migrate` 不存在**：
  - 依据：RFC-01:100 指向该命令；RFC-02 只定义 `solution requirement create` 与 `solution task create --apply` 的 `action=migrate`；`scripts/atlas_solution.py:191-319` 无此子命令。
  - 建议：RFC-01 文案改为 `atlas solution task create --requirement <REQ> --apply`（成员落点就绪后原地迁移）；RFC-02 不加 `requirement migrate`。

## Major

- **M1 父完整需求落点生命周期/责任面未定义，与 `shared/solution.md:173`（solution 根不创建 `.atlas/tasks`）冲突**：`requirement_closeout` 只在有任务卡时触发；`solution init` 默认给父仓装 `.atlas`，若父仓跑 `plan` 会造 `.atlas/tasks` 违反 :173；父落点无状态推进机器路径。建议：① 父落点不参与执行层拆卡（`atlas workflow plan` 在 solution 根显式拒绝或明示改约）；② 状态由父仓人工维护（候选→已确认），`solution check` 对候选/缺失给提示，规定合法值集合；③ 明示父落点不跑 verify/finish/B2 WARN/假收口 WARN。
- **M2 成员资产根单源选错**：`_member_assets_root`（`solution.py:837-854`）/`_assets_root`（`:248-258`）是宽松 reader（不校验逃逸/绝对/重复键）；成员侧执行层判据用 `_support/layout.load_layout(member)`（`:509-531`，严格 schema）→ `_requirements_base`（`workflow_plan.py:937-943`）。父仓写路径按宽松值会在成员侧判非法。建议：改为用 `load_layout(member)` 同源解析，`_member_assets_root` 仅 config 缺失兜底且不一致即 exit2；§1.2「单源」表述改成成员侧 `layout.load_layout`。
- **M3 行级保字节回填不能照抄 `fix_acs`**：`fix_acs`（`solution.py:3974-4053`）按 **id** 块定位且要求唯一（`:4001-4005`），只认 `^  - id:` 首键；多成员同 `id` 必然 `FixRefused`；`member` 在 `id` 前/带行内注释也失效。建议：新 helper 按 `(id, member)` 二元组定位；定位不可唯一/scope 行 0 或 ≥2 ⇒ 拒写零变化；写后逐字节比对失败回滚；测试补多成员 id、id 非首键/带注释。
- **M4 旧跨仓卡迁移会整文件重写 `prd.md`**：`write_task_card` 全量 `render_prd_markdown` 覆盖 §1、`atlas-acceptance:`、Confirmed 表；丢人工证据/封条投影失效。建议：迁移只 `task.json` 增 `requirement_root`（保留全部键含 meta/assignee/治理键）、`prd.md` 只替换 §1 为指针（其余逐字节保留）、`atlas-acceptance:` 行定向同步成员 AC，封条存在时拒迁或要求 `seal reanchor`；测试补非 §1 逐字节不变。
- **M5 清单回填失败半完成态不可重入**：①② 落点成功、③ 行级回填失败则落点已存在、重跑撞已存在 exit2。建议：回填行级修改先在内存/临时副本预检（逐字节校验）后才写；或允许幂等补齐：落点内容一致且清单缺 root ⇒ 只回填（action=backfill）；不一致才拒。
- **M6 长 `task_slug` 与卡 id `MM-DD-<slug>` 撞 `UNIT_RE`**：`task_slug` 上限 64 + `MM-DD-` 前缀 6 ⇒ 卡 id 超 64，`finish`/`archive` 判非法任务标识。建议：`task_slug` 上限 58（或 `create_tasks` 过 `UNIT_RE` fail-closed），测试 59 字符拒。
- **M7 跨仓写未装线束/未开户成员**：`check_solution` 对未装线束/未开户成员只 WARN；父仓按默认 `product` 会在未初始化成员建孤儿目录。建议：`solution requirement create` 前置成员 `atlas.config.yaml` 存在且 `load_layout(member)` 成功；`solution task create` 要求 `member_onboarding == done`（或至少资产根/事实可读），否则 exit2 指引 init/adopt。
- **M8 新增 check 对账级别/退出码/缺席降级未钉**：需逐项定：父落点缺失/成员 root 缺失/残留 scope/类型或跨仓来源不符/末段≠task_slug ⇒ 默认 FAIL exit1；成员路径缺席沿用 `member_workspace_absent` 口径（不误判成落点缺失）；写进 `gates.md:73` 判据。
- **M9 §4.5 三态「单案修复」不能确认**：存在装配态（源包 vs `.atlas`）、自定义 assets_root、带注释/多成员旧清单等独立留出轴；需改未闭族给留出集，或逐条论证不可行；不能自带「请评审确认」就算闭合。

## Minor（摘要）

- m1 `fact_writeback.py` 无 `_meta`；B3 门由 `run_closeout_gate:760-822`（缺元数据 skipped）+ `atlas_workflow.py:1187-1202`（仅 required 才跑）驱动；`跨仓子需求` 记 `conditional` 即不触发，无需改 `fact_writeback`（保留 docstring 11→12 注）/删错写豁免项。
- m2 `workflow_verify.py:365-389` 假收口 WARN 未豁免：`kind != 缺陷` + 有字段即触发；需点名豁免 `跨仓子需求`（或禁写两键）。
- m3 `gates.md:63`「扩键集 11 键」措辞需同步；`validators/` 前缀写全。
- m4 `validate_bug_ledger` 未进改动/测试面。
- m5 成员卡与指针 git 跟踪指引缺（`gates.md:78 card_untracked`；复用 `card_tracking_commands`，给 `git add -f .atlas/tasks/<id>/`）。
- m6 成员落点归档交互（归档回落接受/FAIL）未定义。
- m7 落刀顺序编号歧义 + D 号倒挂；建议按实际落刀顺序取号。
- m8 `requirements_digest` 五键口径未钉、禁把 root/scope 计入摘要；`id` 改名改摘要走 lock --update。
- m9 `--member name=文本或文件` 歧义：建议 `@file` 显式语法或判据。
- m10 成员 AC 推导范围（requirement.md 正文 / items 原文列）与 fail 补救指引未钉。
- m11 父条目 ↔ 成员条目无覆盖判据（建议明示不参与，仅 AC crosswalk）。
- m12 父/成员 `_index.md` 刷新未提（建议明示不刷新/尽力）。
- m13 `--update` 刷 `meta` 写法未定义（现状只写 pointer/context）。
- m14 `task status` JSON schema 变化未定义。
- m15 `bin/atlas.js` 实际 `:37/:72-80`；`solution.md:130` 属 §3.1。
