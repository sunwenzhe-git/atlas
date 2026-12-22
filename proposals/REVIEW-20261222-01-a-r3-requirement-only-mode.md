# REVIEW-20261222-01-a-r3 · RFC-20261222-01 r3 终审（A 路）

> 轮次：r3 终审 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261222-01-requirement-only-mode.md`（r3，227 行）+ r2 REVIEW a/b + RFC-02 r3 + 仓内文件
> 事实基线：HEAD = `ed9ec5b`；工作树仅 proposals 文档
> 结论：**修后通过**（无 Critical；8 Major 口径/顺序/半完成态需在落刀前钉死 + Minor）

## 已核验无误

- 事实引用/H 行号/计数：`cmd_plan:273/:349`、`:381-400` 三类判据、`:528-529` split_source、`:646` dispatch 提示、`:750-755` `_verify_target_requirement_root`、`:878-884` verify 顺序、`:1131-1134` finish dry-run、`:1136-1140` change backflow、`:1540-1624` 子命令表、`:1645-1650` mutating/WriteLock、`write_requirement_items:1595`、`write_claim_items:1466-1594`、`write_task_card:1648-1747`、`workflow_verify.py:116/125-126/195/235`、`workflow_finish.py:893/1337/1385-1404/1501-1503`、`bug_backflow.py:906-924`、`workflow_plan.py:660-661/719`、`atlas_bug.py:311-317`、`atlas_continue.py:425-431/705`、`solution_task.py:46-60/402-415`；
- 148 处 `--requirement`、gates 用例数 247、M358 最大号、D231 最大号；`validate_backflow` 豁免链、零行 claim 表两个 marker、`UNIT_RE` 与需求 slug 同形、`atlas_defer.py scan` 无未登记措辞。

## 闭合矩阵要点

- 已闭合：M-1/M-2/M-3/M-4/M-6/M-7/M-8/M-10 及 11 条 Minor。
- 部分闭合：C-1（plan 位归档回落未定）、C-2（prd.md 重写）、M-5（三类 split 判据不可达）、M-9（WARN 通道未定义 + gates 行号）、M-11（.tmp 命名冲突）、M-12（顺序循环）、M-13（§4.5 独立性/QUEUE）、M-14（coverage 第三态不可达）。

## (b) Major

- **N-M1 plan 位归档回落口径未定义 + `:530` 冲突**：`plan` 应按 status-first，归档回落同样过门 A（已收口 ⇒ exit2）；`:530` 改判「归档回落只服务卡 root 解析与 verify/finish；plan 回落归档实体后仍过门 A」。
- **N-M2 migrate-legacy 半完成重入未定义**：规则 6「卡写失败保留落点 partial 重跑修复」与规则 1「已存在冲突报错不动」矛盾；需补「落点与本次计算逐字节一致 + 卡仍无合法 root ⇒ 只 merge 卡（action=repair）」，内容不一致才报错；JSON 含 partial/repair；测试补收敛。
- **N-M3 prd.md 非 §1 逐字节保留会被 plan 重跑推翻**：`write_task_card` 无条件 `render_prd_markdown` 重置 Confirmed 表；需二选一写死：① 对已有卡 `prd.md` 改「只更新 header/`atlas-acceptance:`/§1，§2/§3/人工节逐字节保留」（与 migrate 共用 helper）或 ② 升级须知明示已迁移卡不重跑 plan；并订正 §2.2 证伪条件为 migrate 键集口径。
- **N-M4 两 RFC 落刀顺序循环**：改成三段——① A 侧原语（`create_requirement_root`、`write_task_card` root/merge 签名，门不启用）+ RFC-02 `solution_task.py` 适配同批；② RFC-02 生成/迁移/旧卡 migrate/check；③ RFC-01 两个门启用；两文同步。
- **N-M5 三类 split 判据在 `--requirement` 必填后不可达**：二选一写死——推荐删除 `if raw_req is None` 块与 `reference.md:538` 第 4 条（无剩余保护价值）并改相关测试；或重新定义「落点变化 ∩ 存在组卡 ⇒ exit2」。r3 括号新判据未定义。
- **N-M6 `requirement_root` 字段在但不可解析（删/越界/归档多命中）处置未定义**：与 §2.1.3「必有 requirement 摘要键」冲突；需写死硬拒 cause（`requirement_root_unresolvable`，uncharged rc2）、归档回落用 `resolve_requirement_root/ref` 不得 `Path.exists()`、`_verify_target_requirement_root` 只在门后调用。
- **N-M7 `defect_intent` 降 WARN 的呈现机制未定义 + gates 行号错**：`validate_backflow` 无 warnings 通道，四调用点只读 findings/applicable；需增 `warnings` 列表 + 四处打印 `WARN（缺陷意图）`；门册改 `gates.md:67`（非 `:65`）；测试两态（报告有/无；record.json 仍 charged FAIL）。
- **N-M8 临时目录命名冲突**：`requirements/.tmp-<slug>-<rand>` 会被 `validate_bug_ledger` 当需求根（只排除 `archive/.tmp`）；复用既有 `requirements/.tmp/<slug>.<rand>` 容器（with `_prune_empty_dir`）或同批改校验器排除清单。

## Minor

- N-m1 `VERIFY_GATE_STATUSES` 扩 `{已确认,已拆}` 连带：`gates.md:63` 措辞、`tests:3883-3894` `test_change_package_plan_gating_table` 需同批反转；兼容声明 verify 侧已确认新增两条 WARN。
- N-m2 `bin/atlas.js` A 侧行号应是 `:27`/`:64`（`:37/:72-80` 属 solution）。
- N-m3 `atlas_review.py:626` 是 `seal_bug_anchor` 内 skip，不是 review 入口；需定义独立 review `main()` 的入口门/cause/退出码（待审 exit2）/卡不存在/归档行为。
- N-m4 attempts 记账：卡不存在不记账（避免 record_attempt mkdir 创建 `.atlas/tasks/<unit>/attempts.jsonl`）；active 无根/unconfirmed/unresolvable 非 dry-run 记 uncharged；dry-run 不记账。
- N-m5 `cmd_finish` 早退前不能 raise FinishError（main 只捕 WriteLockError/PlanError）：cmd_finish 用 `die(code=2)` + JSON paused_reason，finish_task/_validate_finish_gates 才 raise FinishError。
- N-m6 coverage 第三态依赖 `first_table(("原文","来源"))` 对无两词表头返回 None，不可达且会落到零数据行假阳性；需独立探测任意表头行，命中则 WARN 并短路后续矩阵对账；归档卡不可达（verify 只活跃）。
- N-m7 migrate 参数组合：`--unit`+`--slug` 优先级（slug 覆盖）、`--slug` 只配 `--unit`、二者皆缺 exit2、非法 ID 形态报错。
- N-m8 §4.5 需补独立性三条论证（判据翻转/变异增量杀伤/结构不可达）与观察行；建议把「queued 行」改成明确未闭族留出集说明。
- N-m9 「0.8.0 可删迁移工具」属后置未登记；改成「不设内置移除计划，退役另开决策」。
- N-m10 M230 保留前提：路径型引用解析失败仍用「无法解析」文案；直填文本/文件用新文案。
- N-m11 测试迁移面补：8 处无参 plan、`_plan_and_dispatch` 38 处、`finish --force` 族。
- N-m12 prune 无根保护与 plan 门重叠：可留防御但说明；plan 门已覆盖同 ID 形态。
- N-m13 `migrate-legacy` 默认 dry-run 不应拿写锁：仅 `--apply` 接 mutating/WriteLock；`requirement` 写盘默认持锁、`--dry-run` 不持。
