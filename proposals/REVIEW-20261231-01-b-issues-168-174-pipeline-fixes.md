# REVIEW-20261231-01-b · 独立评审 B 路（RFC-20261231-01，#168–#174）

- **评审角色**：B 路（最小性 / 契约一致性 / 可落地 / 测试与门覆盖 / 仓规对齐，fresh-context 只读）
- **评审对象**：`proposals/RFC-20261231-01-issues-168-174-pipeline-fixes.md`（r1）
- **基线**：`4fdf19f`（`v0.7.0-beta.12`）
- **结论（r1）**：`修后通过`（1 Critical + 5 Major + 3 Minor）

---

## 必做核查结论

| 核查项 | 结果 | 证据 |
|---|---|---|
| 编号与台账（M / D / RFC） | 通过 | `shared/gates.md` 末条 `M443`；`DESIGN.md:713` 末条 `D245`；`RFC-20261231-01` 未占用 |
| 跨项目硬约束（`global-rules.md` §1） | 通过 | 无具体框架/ORM/前端框架名泄漏 |
| `research/decisions/` 门类检查 | 通过 | 对照 `RFC-20261223-03` §2.1(a)，不适用（非门类）成立 |
| `validate_increment_lineage.py` / `atlas_solution.py` | 通过 | 零引用 `change_doc_sha256`、`owned_source_snapshot`、`source_equivalent`、`fingerprint_excludes`、`ownership_exclusion` |

---

## Findings 分级清单（r1）

### Critical

1. **C1（子案 A）**：`NON_CODE_DOC_SUFFIXES` 在 `_identifiers` 跳过 `("api", "error", "field", "field_value")` 将直接打红 4 条既有测试——`tests/test_bug_backflow.py:1227-1265`（**M431**）、`:1267-1293`（回归）、`:1592-1607`（**M439**，依赖 `src/data.txt` 提取 `field_value`）、`:1693-1734`（**M440**）。
   - **修法**：`_identifiers` 仅对 Markdown 后缀（`.md`/`.markdown`/`.mdx`/`.rst`，不含 `.txt`）跳过 **`api`** 正则；`executable_files` 跳过文档后缀。

### Major

2. **M1（子案 C）**：漏列 `staged_candidate` 的另一调用方 `_support/workflow_verify.py:70`（`check_candidate`）以及 `shared/gates.md:59` 同步；补升级重派工提示。
3. **M2（子案 D-1）**：`_support/fact_writeback.py` 无 `WriteLock`；`scripts/atlas_workflow.py:1877` 在 `finish_task` 返回后处于无锁态调用 `run_closeout_gate`，而 `scripts/atlas_continue.py:636`（漏列调用方）在**已持锁**下调用——直接加锁会自锁死。须加 `_lock_held: bool = False`，写盘前校验 `work_sha` 漂移（fail-closed 返回 conflict 要求重试，比只重读单行更安全），并补列 `scripts/atlas_continue.py:636-665`、`scripts/atlas_workflow.py:1960-1985`。
4. **M3（子案 E-1）**：`tests/test_bug_backflow.py:1256` 断言连续子串 `"先不带 --decision-file 重跑一次分析"`，不得被 `--from staged` 打断；`scripts/atlas_bug.py:645` 的 `--from` 当前无 `help`，需显式补齐。
5. **M4（子案 B）**：漏列 `_review_anchor_findings`（`_support/bug_backflow.py:1308-1320`）对存量 `implementation_files` 的排除；漏列 `shared/gates.md:69,93` 契约同步；建议只剥离固定格式回推表格行，避免静默忽略手工业务变更记录。
6. **M5（子案 F）**：`base_merge_unstaged` 退出码口径需与 `bug_backflow_unstaged`（exit 2）对称；`precheck_change_merge` 必须复用 `run_closeout_gate` 的全部前置 `skip` 判断，并在 `finish_task` 中放在 `_validate_finish_gates` 之后、`meta["status"] = "completed"` 之前。

### Minor

7. **m1（子案 A）**：结构性排除勿混入 `ownership_exclusion` 误报「由其它活跃任务卡声明」，守住 `tests/test_bug_backflow.py:423-455`（M388a/M388b，同级顶层目录不排除）。
8. **m2**：细化 `shared/closeout.md:57` 与 `docs/map/*` 锚点及 golden 重录提示。
9. **m3**：修正行号微差（`bug_backflow.py:403`、`fact_writeback.py:2031-2039`）；将 r1 `L104`/`L152` 两处延后措辞改为「明确不做」。

---

## r2 复评记录

- **结论（r2）**：`通过`（全部 r1 Critical / Major / Minor 已闭环，无新引入冲突）。
- **r2-m1（Minor，已吸收）**：剥离固定格式回推表格行时采用与 `_support/bug_backflow.py:979` 同源的宽松标题正则（兼容 `## 七、变更记录`）；剥离新建空节表头保持严格 `^##\s+变更记录\s*$`。已写入 RFC。
- **r2-m2（Minor，已吸收）**：`shared/closeout.md`「完成结论分列」实际在 `:60`（已修正）；`run_closeout_gate` 内显式 `except WriteLockError` 返回中文 `status="error"`（已写入 RFC）。
