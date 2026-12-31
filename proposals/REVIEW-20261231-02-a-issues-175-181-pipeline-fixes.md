# REVIEW-20261231-02-a · 独立审查 A（正确性 / 不变量 / 边界 / 安全 / 兼容）

- **审查角色**：Reviewer A（fresh-context，只读）
- **审查对象**：`proposals/RFC-20261231-02-issues-175-181-pipeline-fixes.md`（r1）
- **核验基线**：`5a5687b`（`v0.7.0-beta.13`）
- **结论（r1）**：**修后通过**（1 Critical / 3 Major / 5 Minor）

---

## Graded Findings（r1）

### Critical

1. **【子案 E / #179】`_entry_drift` 在 content 变化时短路跳过 `git_mode` 检查，且 `reviewed_worktree_edits` 早于 `worktree_staleness` 比对拦截**
   - 证据：
     - `_support/workflow_finish.py:185-192`：`_entry_drift` 在 `entry["sha256"] != recorded["sha256"]` 时直接返回 `"content"`，不再检查 `git_mode`。若锚后机器写回改变内容**且**权限位被篡改（`100644 -> 100755` 并 `git add`），仅依赖 `_entry_drift != "mode"` 会绕过 `mode_changed` 放行。
     - `_support/workflow_finish.py:572-586`（`check_task_review_passed`）：`reviewed_worktree_edits(root, stale, trees=trees)` 在 `:575-577` 先返回 `review_worktree_stale`，早于 `:582` 的 `change_set.worktree_staleness` 比对。
     - `_support/change_set.py:393-435`：`worktree_staleness` 的 `files[]` 无 `git_mode`，另有 `trees/excluded_prefixes/skipped_unsupported/computed_at`。
   - 建议修复：
     1. `_matches_post_write` 独立校验（不依赖 `_entry_drift`）：普通文件非 symlink、`hash_mode == HASH_SHA256`、拒 `hash_source == "commit"`、显式核对 `recorded_item[GIT_MODE_KEY]` 与当前索引模式、CRLF fallback 同时核验 `_index_content_matches` 且盘上 raw 字节 sha256 严格等于 `expected_post_sha`。
     2. `check_task_review_passed` 同时过滤 `:575-580` 的 `edited` 与 `:582-586` 的 `stale`/`current` 差集（核对 `trees`、`skipped_unsupported`、`excluded_prefixes` 及 `changed`/`dropped`/`added` 全部属于逐字节验真路径且模式未漂移）。
     3. `still_missing` 分支（`:342-360`）放行前同样显式校验 `git_mode` 与 `hash_mode == HASH_SHA256`。

### Major

2. **【子案 F / #180】F-1 会打红 `tests/test_fact_writeback.py` 两条既有测试，且与 `register_fact_snapshot:673` 语义冲突、未防 symlink/目录 `before`**
   - 证据：`tests/test_fact_writeback.py:1165-1208` 与 `:986-1002` 均在未暂存/未提交时调 `run_closeout_gate`；`_support/fact_writeback.py:673` 放行首次未跟踪 `requirement.md`（无 index 且无 HEAD blob）；拟写 `path.read_bytes() if path.is_file() else None` 对 symlink 会跟随读取、对目录/断链会变 `None`。
   - 建议修复：与 `register_fact_snapshot:673` 保持同源判据（或明示更新两测与 `:673`），并在读取 `before` 时拒 symlink 与非普通文件。

3. **【子案 E / #179】`attempt_written_file_hashes` 多域冲突/状态/格式未 fail-closed + `workflow_progress.py` 口径分叉 + `validate_backflow` 交互盲区**
   - 证据：`_support/fact_writeback.py:2389-2390` 多域写同一共享文件须防冲突覆盖；`_support/workflow_progress.py:228-235, 484-488` 明文与 `_scope_matches` 同口径；`_support/workflow_finish.py:1475-1495` 的 `validate_backflow` 先于 `check_task_review_passed` 运行。
   - 建议修复：`attempt_written_file_hashes` 仅收 `status == "applied"`、值匹配 `^[0-9a-f]{64}$`，同 `rel` 跨域哈希不一致时剔除该 `rel`（fail-closed）；明确同步 `workflow_progress.py` 与记录 `validate_backflow` 边界。

4. **【子案 B / #176】`cmd_migrate_legacy` 存量幂等对比影响 + 多行 `extra_fields`（如 `fact_snapshot`）剥离留孤儿续行**
   - 证据：`scripts/atlas_workflow.py:1042-1056` 按逐字节相等判 `doc_ok`；`_support/workflow_plan.py:1357-1360` 的 `fact_snapshot` 为多行块，仅删首行会留孤立续行。
   - 建议修复：明确 `cmd_migrate_legacy` 兼容策略；对多行碰撞键 `fact_snapshot` 连同续行处理或不剥离并 WARN。

### Minor

5. **【子案 A / #175】** `meta.get("requirement_root")` 除控制字符/换行外须拒空白/shell 元字符/前导 `-`/`..`/绝对路径并用 `relative_to(root)` 复核；已删除 base 失败时回退 `<base>` 占位；跨仓 `meta.solution` 可选补提示。
6. **【子案 B / #176】** `scripts/atlas_workflow.py:290` 读文件改 `utf-8-sig` 防 BOM 漏剥 H1；stderr INFO 打印被剥离的原始键/值或旧 H1。
7. **【子案 C / #177】** `docs/notes.md` 单独暂存会撞 `bug_backflow.py:996-1000` 的 `if not impacts` 兜底；修正顶层 base `work/` 注释理由（`fingerprint_excludes` 早已排除 `req_rel`）。
8. **【子案 D / #178】** 消除 `node_dir != base_dir` 与 `base/record.json` 措辞矛盾，二选一并在 M453 断言。
9. **【子案 G / #181】** 27 组句式模拟确认 3 目标句 `True → False`、正例全 `True`；已知保守边界（`不调` 单字不剥）与双重否定边界记入 docstring。

---

## 已核验无误项

- **子案 A**：`atlas_bug.py:645-651` 参数存在；`reference.md:530-531` 一致；`tests/test_atlas_workflow.py:6324` 子串保留。
- **子案 B**：`create_requirement_root:1476` 先提取条目；`cmd_requirement:305` 只序列化固定 5 键不污染 `--json`。
- **子案 C/D**：`test_bug_backflow.py` 零测试依赖 `.md` diff 的 `ac` 提取或无关顶层 base 的 `requirement.md`/`items.md`/`record.json`；M388a/M431/C_H1/M439/M440/M444 不被破坏；`mode == "solution"` 提前返回；`atlas_bug.py:500` 与 `validate_backflow:1497` 均已传 `structural_excl`。
- **子案 E**：`atlas_workflow.py:1369-1375` `_change_task` 含 `requirement_root`；`shared/closeout.md:60` 确无机器门消费。
- **子案 G**：`test_atlas_workflow.py:1340` 确判反；`D247` 与 `M450–M456` 均未占用。

---

## r2 复评记录（只读，基线 `5a5687b`）

- **结论（r2）**：**通过**（r1 的 1 Critical + 3 Major + 5 Minor 全部实质闭环，无回归与绕过漏洞；附 3 条不阻断落刀的 Minor 实现注记）

### r1 问题闭环核验

- **#1 Critical（子案 E / `git_mode` 短路 + `reviewed_worktree_edits` 早退）**：**已闭环**。独立 `_matches_post_write` 与 `check_task_review_passed:575-586` 同时覆盖早退与 `worktree_staleness` 三集合及 `still_missing` 分支。
- **#2 Major（子案 F / 既有未跟踪夹具与 `:673` 对齐 + symlink/目录 `before`）**：**已闭环**。F-1a 与 `register_fact_snapshot:673` 同源并先拒 symlink/非普通文件；`test_fact_writeback.py:986-1002` 与 `:1165-1208` 放行、`:1555` 全集受检；`_stage_with_retry` 还原重试闭环成立；无提交新仓下 `_head_blob_sha256` 返回 `None`。
- **#3 Major（子案 E / `attempt_written_file_hashes` 硬化 + `workflow_progress.py` 同口径 + `validate_backflow` 边界）**：**已闭环**。仅收 `status == "applied"` + 64-hex，跨域哈希冲突剔除；符合 `tests/test_guarded_continuation.py:660-725` 只读 git 白名单。
- **#4 Major（子案 B / `cmd_migrate_legacy` 幂等 + `fact_snapshot` 多行）**：**已闭环**。
- **#5–#9 Minor**：**全部已闭环**。

### r2 实现期 Minor 注记（不阻断）

1. **【子案 B】`fact_snapshot` 多行剥离边界**：续行扫描遇空行、围栏起始、ATX 标题停扫，且仅剥离含 `sha256:` 或 `：` 的快照映射行。
2. **【子案 E】`recorded_item is None`**：`stale["files"]` 路径不在 `review_scope.files` 内时，`_matches_post_write` 安全返回 `False`。
3. **【子案 F】`cwd != repo_toplevel` 时的 `_head_blob_sha256`**：`fact_writeback.py:69-72` 的 `git show HEAD:{rel}` 在子目录 `root` 下按仓根解析，建议改为 `HEAD:./{rel}`。

