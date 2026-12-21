# REVIEW-20261221-02-r6 · RFC-20261221-02 独立复核（r6）

> 轮次：**r6** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r6，241 行）+ r1 双评 + `-r2-`..`-r5-` + 仓内参考文件 + 用户六条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动）

---

## 0. 结论摘要

r5 三条 Major 中 R5-M2 / R5-M3 实质修复、R5-M1 部分修复；9 条 Minor 6 实质修复、3 部分修复。r6 取证锚值逐条实测无虚报。但新引入三处 Major：① base 卡处置路径声称的 `_reindex_archived_card` 保护不成立（`cmd_archive` 只调 `archive_task`，重开 T7 同 ID 双份卡进树）；② 新增 AC 提取源（items.md 原文列）会把非法词形 AC 带进 `acs`，成员仓判 `card_acceptance_invalid` 且无处置通道；③ 档位口径自相矛盾（「在途旧卡保留」vs「回落缺省 2」）且现码 `write_task_card` 不继承 tier。**结论：需修订**（必须修 R6-M1/M2/M3；建议 R6-m1..m15）。

---

## 1. r5 findings 核对

| r5 编号 | 判定 | 依据 |
|---|---|---|
| R5-M1 | 部分修 → R6-M1 | 节点分流与 mv 约束成立；`_reindex_archived_card` 仅 `finish_task:1474` 调用，`cmd_archive:1141` 只调 `archive_task` |
| R5-M2 | 已修（实质），残留 R6-m1/m2 | 归档 skip 比对 split_group、N==1 exit2、全归档非0、无 --requirement 护栏成立；缺 split_entries 比对、旧 --tasks 归档卡缺 group 迁移死角 |
| R5-M3 | 已修（实质），残留 R6-m6/m9 | 头部对账、sweep 增列三处、指针可达性入 §4.5；锚值小偏与 DESIGN §12 改判方式 |
| R5-m1..m9 | 6 已修、3 部分修 | m3 残留见 R6-M2/m7；m4/m5 已修（m5 残留 R6-m15）；m6 已修；m8 已修；m9 已修（残留 m3/m4） |

---

## 2. r6 新增缺陷与风险

### Major

#### R6-M1 · 变更/缺陷节点 base 卡处置路径声称的 `_reindex_archived_card` 保护不成立（重开 T7）

- **现象**：RFC:81 声称 `atlas workflow archive --unit <ID>` 走 `archive_task` 的「…`_reindex_archived_card` 保护」；实测 `cmd_archive` 只调 `archive_task`（`scripts/atlas_workflow.py:1136-1147`），`_reindex_archived_card` 唯一调用点 `finish_task`（`workflow_finish.py:1474`）。该函数 docstring 记录 T7 缺陷：活跃卡曾被暂存，归档只动工作树，commit 会让同 ID 两份卡进树（eval host 报任务 ID 重复）。`load_tasks:1503` / verify `ledger_invalid:228-233` 后果。
- **建议**：① 改正保护清单（archive 不含索引跟迁）；② 处置路径补索引跟迁：给 `cmd_archive` 在 `archive_task` 成功后补调 `_reindex_archived_card`（与 finish 同款）；或人工 `git rm -r --cached` / `git add -A -- .atlas/tasks`；③ §12.4① 契约与升级须知同步。

#### R6-M2 · items.md 原文列贡献的非法词形 AC 无处置通道

- **现象**：plan 侧 `AC_RE`（`workflow_plan.py:33`，无边界/2–3 位/多段）比校验器宽（校验器只认 `AC_TOKEN_RE:26` / `DOMAIN_AC_TOKEN_RE:30`，否则 `card_acceptance_invalid:331-334`）。facts/prd 里 legacy 形态（`AC-HOME-01`、`AC-HOME-PAGE-001`）被 items.md 原文逐字转录时 plan 会写进 `atlas-acceptance:` ⇒ 成员仓判红。RFC 同时封死补救通道（组标题加不能减、items.md 禁改、prd.md 重写、4 列无排除列）；WARN 只覆盖组标题。
- **建议**（不动提取源口径）：① WARN 扩到两个源（items.md 贡献的合法正则命中但不匹配 `DOMAIN_AC_TOKEN_RE`/`AC_TOKEN_RE` token）；② 明确逃生口与代价（该条目不领承担漏领 WARN，或先把产品事实 AC 编号迁到 3 位单段；存量迁移另案）；③ §4.5 与 CHANGELOG 补词形死路。

#### R6-M3 · 档位口径自相矛盾且「保留」与现码不符

- **现象**：RFC:88「在途旧卡已写 task.json 的 verify_attempts_tier 保留」vs RFC:90/136「在途卡 tier 回落缺省 2」；现码 `write_task_card:1428-1452` 每次重建 meta，prev 继承只 status/created_at/paths，不含 tier ⇒ split 重跑会静默抹掉旧卡 tier。
- **建议**：二选一写死：① 推荐：把 `verify_attempts_tier` 加进 prev 继承清单（与 paths 同款），删掉「回落缺省 2」；② 承认回落并删「保留」+ 对 prev 有 tier 而本轮无打 WARN。D229 与升级须知口径一致。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R6-m1 | 归档 skip 只比对 split_group 未比对 split_entries ⇒ 组 id 未变但条目集变时静默跳过 | RFC:80；`workflow_plan.py:1443-1452` | 同时比对 split_entries：相等静默跳过，不等 WARN 点名（归档不可改，保持跳过）或 exit 2，二选一写死 |
| R6-m2 | `--tasks` 时代归档卡无 split_group ⇒ 永久 PlanError；报错模板引用不存在字段；脱困建议「改用新组 id 段」无效（卡号位置派生） | RFC:80；`atlas_workflow.py:297-317` | 报错按「缺 split_group（旧清单通道产物）」与「组 id 不一致」分两支；脱困建议改为换 `--unit` 或该 unit 不再拆卡；升级须知补 |
| R6-m3 | `run --dry-run` 在 `cmd_run:1286-1288` 短路不经 plan，护栏不生效 | RFC:79 | 写明「`plan --dry-run` 同样拦截；`run --dry-run` 不经 plan，护栏不生效」 |
| R6-m4 | 「产出 0 卡非 0 退出」未给退出码 | RFC:80；`die` 缺省 2 | 写死 exit 2（`PlanError`/前置类） |
| R6-m5 | map 连带面漏 `atlas-map.html:529` `dispatch 199 行`（改 workflow_dispatch.py 会触发 linecount_stale） | RFC:143；html:527/529/571-572 | 补「`dispatch N 行` + `plan N 行`」；确认 index 最大单件不受影响 |
| R6-m6 | 锚值小偏：`card_acceptance_out_of_scope` 实为 `:350`；QUEUE 撤回原话 `:107`、`--tasks` 并注行 `:108`、`:228` | RFC:10,71,138 | 改正三处 |
| R6-m7 | 根集差异漏「扫描正则不同」维：plan `AC_RE` 无边界/2-3 位/多段 vs `\bAC-[A-Z][A-Z0-9_]*-\d{3}\b`（`validate_task_card.py:129`）⇒ `AC-HOME-0012` 截断风险；WARN 探测正则未定义 | RFC:71；`workflow_plan.py:33,69-72` | 补正则口径差异；WARN 探测用更宽 `AC-[A-Za-z0-9_-]*` 族正则并写进 RFC |
| R6-m8 | 孤儿扫描扩到 `^<ID>$` 后，跨需求复用同 unit id 时 `--prune-orphans` 可能删另一需求纯骨架 base 卡（只按 id+守卫，不看 requirement_root） | RFC:81；`atlas_workflow.py:129-165` | 孤儿卡 `task.json.requirement_root` 与本轮落点不同 ⇒ 保护并 WARN |
| R6-m9 | DESIGN.md D221/D225 行内改写 `--tasks` 与 §12「保留原文」自声明冲突；D225 行内锚 `:538` 改写后失效 | RFC:135,138；`test_canonical_consistency.py:181-184` | 保留原文 + 行尾追加改判注；同步 D225 锚行号；sweep 把 DESIGN 改判为历史锚+追加注 |
| R6-m10 | split 依赖列空值合法是对 D221 fail-closed 六形态「保留行无值」的改判，D229 未登记 | RFC:58；DESIGN:688 | D229 补一句改判：split 依赖列空值合法；单卡正文「依赖：」仍 fail-closed |
| R6-m11 | plan 收尾无条件提示在 --json 分支不输出 | RFC:84,130；`atlas_workflow.py:350-366` | 提示统一走 stderr（覆盖 --json）或写明 JSON 不打印 |
| R6-m12 | 机器行判据欠定：同 ID 已有人工行时是否仍补机器行未写（重复 ID 行） | RFC:74；`workflow_verify.py:88-116` | 写死「同 ID 已有人工行 ⇒ 不再补机器行」 |
| R6-m13 | items.md 原文列定位方式未写（需按表头含「原文」定位列索引，缺列 ⇒ PlanError） | RFC:53,69；`workflow_verify.py:57-75,88` | 写明同款定位与缺列 PlanError |
| R6-m14 | 判据⑦偏离替代物可更强：登记一个不在历史镜像里的决策专属否决词（如「旧清单通道」；DESIGN 不扫描，不咬 mirror） | RFC:135,138；`test_canonical_consistency.py:343-373` | 登记「旧清单通道」入 VETO_WORDS，满足 closeout:21 机器钉且不咬 changelog 镜像 |
| R6-m15 | `get_next_runnable_task` 扩归档后，归档区坏卡/重复 ID 会让自动派发从「可用」变 `die`（cmd_dispatch 无 try/except） | RFC:131；`workflow_dispatch.py:30-46`；`atlas_workflow.py:373,405` | 包 try/except PlanError ⇒ 回落活跃集 + stderr WARN，或明确文案提示 `dispatch --unit` |

---

## 3. r6 事实断言核验

r6 锚值与连带面锚值逐条实测成立（`single-source.md:45/:76`、`validate_task_card.py:30`、26 测试、golden 4 夹具、`--fix`/`--write`/`gate`/`--auto`、后置门 0 命中、DEF 字段过 schema、判据⑦扫面、repo_surface 重复正文门）。问题在 R6-M1/M2/M3 与 R6-m1..m15。

---

## 4. 与用户六条拍板 / 单源符合性

六条拍板全部符合；单源方向成立；弱点 = RFC 文本与现码不符（R6-M1/M3）与新提取源失败面未闭环（R6-M2）。

---

## 5. 可行性、可逆性、验收

- 可逆性：split 模式 requirement-items 重写对 in_progress 卡同样执行（已登记）；base 卡手工处置索引面不可逆且无护栏（R6-M1）须先补。
- 验收：§3 测试清单覆盖好；缺 R6-m1（归档 skip split_entries 漂移断言）与 R6-M2（items.md 非法词形断言）；§4.5 落刀轮贴原始输出要求保持。

---

## 6. 最终结论

**需修订（不可直接落刀）**。必须修 R6-M1、R6-M2、R6-M3；建议同批 R6-m1..m15。方向与主体设计成立。
