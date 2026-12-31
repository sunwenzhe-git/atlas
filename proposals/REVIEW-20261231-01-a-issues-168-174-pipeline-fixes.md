# REVIEW-20261231-01-a · 独立评审 A 路（RFC-20261231-01，#168–#174）

- **评审角色**：A 路（正确性 / 不变式 / 边界 / 安全性 / 既有测试兼容性，fresh-context 只读）
- **评审对象**：`proposals/RFC-20261231-01-issues-168-174-pipeline-fixes.md`（r1）
- **基线**：`4fdf19f`（`v0.7.0-beta.12`）
- **结论（r1）**：`修后通过`（1 Critical + 5 Major + 4 Minor）

---

## Findings 分级清单（r1）

### Critical

1. **C-1（子案 A）**：`NON_CODE_DOC_SUFFIXES` 含 `.md` 时，`_identifiers` 跳过 `error` 正则会直接打红 3 个既有测试——`tests/test_bug_backflow.py:1226-1265`（**M431**）、`:1267-1293`（C_H1）、`:1693-1738`（**M440**），三者均依赖 `.md` diff 中的 `E_DUP1`/`E_DUP2`/`E_CONFIRM`/`E_KEEP`/`E_DROP`。
   - **修法**：收窄为对 Markdown 后缀仅跳过 `api` 正则（保留 `error`/`ac`/`testid`/`e2e` 与既有弱 token 口径），`executable_files` 跳过文档后缀。

### Major

2. **M-1（子案 B）**：`lineage_base_doc_excludes` 跨多处调用点（`owned_source_snapshot`、`source_equivalent`、`validate_backflow`、`scripts/atlas_bug.py::_same_source` 与 3 处 `owned_source_snapshot`）未锁定唯一参数契约，且漏审 `_review_anchor_findings`（`_support/bug_backflow.py:1308-1320`）对存量 `implementation_files` 的过滤；`mode == "solution"` 须显式跳过。
3. **M-2（子案 B）**：`_normalize_change_doc_for_sha` 按宽泛标题正则整节删至下一 `^##\s` 或 EOF，会误伤 `## 变更记录校验规则` 等业务节，并吞掉文末注释/`###` delta/标记。
   - **修法**：严格限定节名或仅剥离 `_bump_version_and_change` 生成的固定格式回推表格行（新建空表头仅在节内全为自动行时一并剥离）。
4. **M-3（子案 C）**：多树模式下 `staged_candidate`（`scripts/atlas_review.py:792-800`）的 `rel` 为树内相对路径，直接查根相对 `declared_review_extras` 会静默失效；须先拼 `full_rel = f"{tr}/{rel}" if tr != "." else rel` 再匹配（并 `\` → `/` 归一）。
5. **M-4（子案 D-1）**：`_support/fact_writeback.py` 本身**无 `WriteLock`**（外层 `atlas_workflow.py:2677` / `workflow_finish.py:1607` 持有）；写盘前未校验 `work_sha` 漂移会覆写并发正文修改；`_WritebackFiles.stage` 执行整文件 `git add` 对预读前已存在的并行未提交 hunk 有带入风险。
6. **M-5（子案 F）**：`_support/workflow_causes.py:38` 的 `fact_writeback_conflict` 是 charged（exit 1），注释仍写「已归档」；`base_merge_unstaged` 属未暂存前置态，应归 uncharged `bug_backflow_unstaged`（exit 2）；`requirement_closeout` 须支持只读 `assume_completed_unit` 防末卡前误判；并注明 `_run_impact_reconcile`/`extract_deferred_findings` 先于预检运行的行为边界。

### Minor

7. **m-1（子案 A）**：结构性排除其它 `changes/<OTHER>/`、`bugs/<OTHER>/` 须独立于 `if not own:` 与 `load_tasks` 异常捕获。
8. **m-2（子案 E-1）**：`tests/test_bug_backflow.py:1258` 精确断言连续子串 `"先不带 --decision-file 重跑一次分析"`；并登记 `scripts/atlas_bug.py:542-572` 三套排除集 `same=False` 已知限制。
9. **m-3（子案 F）**：`_verify_requirement_gate` 校验 `args.unit` 后直接只读扫 `tasks_root / "archive" / "*" / args.unit / "task.json"`，避开无关损坏卡干扰。
10. **m-4**：核实 `shared/gates.md:166` 末条确为 `M443`、`DESIGN.md:713` 末条确为 `D245`。

---

## r2 复评记录

- **结论（r2）**：`修后通过`（r1 的 C-1、M-1~M-3、M-5、m-1~m-4 全部闭环；M-4 修订新引入 1 条 Critical `N-1` 及 2 条 Minor `n-1`/`n-2`）。
- **N-1（Critical，已修）**：`scripts/atlas_workflow.py:2677-2679` 的 `main()` 已为整个 `cmd_finish`（含 `L1853` 与 `L1877`）持有 `WriteLock` 并置 `args._lock_held = True`，`finish_task` 返回时未释放锁；r2 原写 `L1877` 传 `_lock_held=False` 会重入自锁死。**RFC 已同步修正为 `L1877` 透传 `_lock_held=lock_held`**，并在 M447 补持锁/未持锁双向断言。
- **n-1（Minor，已修）**：真实函数名 `validate_review_anchor`（`_support/bug_backflow.py:1266`），非 `_review_anchor_findings`。已修正。
- **n-2（Minor，已修）**：`run_closeout_gate` 签名保留既有 `dry_report: bool = False`。已修正。
