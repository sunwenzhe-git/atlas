# RFC-20261231-01 · 自感知上报七案：回推归属与 Markdown 分流 / base 合并与变更记录哈希互锁 / staged 候选豁免 / finish 预检与归档时序（#168–#174，r2）

> 提案编号：`RFC-20261231-01`
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：**已双评（A r2 修后通过·N-1 已修 / B r2 通过）· 待维护者拍板**
> 关联 issue：`sunwenzhe-git/atlas#168`（bug）、`#169`（design-conflict）、`#170`（design-conflict）、`#171`（design-conflict）、`#172`（design-conflict）、`#173`（tool-semantic）、`#174`（design-conflict），均 §15 类别 4（用户显式要求上报）
> 分诊：路径=慢车道方案｜改动面=慢车道（`_support/bug_backflow.py`、`_support/fact_writeback.py`、`_support/workflow_finish.py`、`_support/workflow_causes.py`、`scripts/atlas_review.py`、`scripts/atlas_workflow.py`、`scripts/atlas_continue.py`、`scripts/atlas_bug.py`、`shared/independent-review.md`、`shared/closeout.md`、`shared/gates.md`）｜依据=issue #168–#174 原文及下 §1 `4fdf19f`（`v0.7.0-beta.12`）源码核验
> 演进车道：**慢车道**（七案均触 `_support/` 或 `scripts/` 或 `shared/`）
> 决议记录：**不适用（非门类）**——对照 `proposals/RFC-20261223-03-gate-admission-and-sunset-discipline.md` §2.1(a)，本提案不新增 `atlas_check` 门、不将 WARN 升为 FAIL、不扩退出码集合（复用既有 `0/1/2` 与既有 cause 码）。
> 评审留痕：`proposals/REVIEW-20261231-01-a-issues-168-174-pipeline-fixes.md` / `proposals/REVIEW-20261231-01-b-issues-168-174-pipeline-fixes.md`（r1 完整记录已落盘）
> 基线：`4fdf19f`（`v0.7.0-beta.12`，`origin/main` HEAD）

---

## 0. 一句话（r2 收敛摘要）

七个 issue 均是 `v0.7.0-beta.12` 真实增量变更收口实战中暴露的互相咬合的慢车道缺陷；r2 已吸收 A/B 两路 r1 全部 Critical/Major/Minor（修正了 1 处会打红 **M431/C_H1/M439/M440** 的 Markdown 正则范围冲突、锁定 `lineage_base_doc_excludes` 全链路接口、改仅剥离固定格式回推表格行、补齐多树 `full_rel` 与 `workflow_verify.py:70` 边界、纠正 `WriteLock`/`_lock_held` 与 `atlas_continue.py:636` 并发语义、对齐 `base_merge_unstaged` exit 2 口径并复用前置 `skip` 判定）。

按根因聚类为 **6 个可独立单拍的子案（A–F）**，完整覆盖 `#168–#174`：

- **子案 A（#168 + #172②）**：① 新增独立结构性排除 `other_increment_doc_excludes`（只排除**非本节点**的 `changes/<OTHER>/`、`bugs/<OTHER>/` 容器目录，不依赖 `load_tasks` / `if not own:`，绝不碰同级顶层目录以守 M388a/M388b，不误报「由其它活跃任务卡声明」）；② `_identifiers` **仅对 Markdown 后缀（`.md`/`.markdown`/`.mdx`/`.rst`，不含 `.txt`）跳过 `api` 正则**（保留 `error`/`ac`/`testid`/`e2e` 与既有弱 token，**完整守住 M431/C_H1/M439/M440**）；③ `executable_files` 跳过非代码文档后缀（`.md`/`.markdown`/`.mdx`/`.txt`/`.rst`）。
- **子案 B（#169 + #172①③）**：① 新增精确文件集 helper `lineage_base_doc_excludes(root, req_root)`（子节点模式下返回 `{base/requirement.md, base/items.md}`，`mode == "solution"` 跳过），统一接入 `owned_source_snapshot`、`source_equivalent`、`validate_backflow`、`validate_review_anchor`（过滤存量 `implementation_files`）及 `scripts/atlas_bug.py::_same_source` 与 3 处 `owned_source_snapshot`；② `_normalize_change_doc_for_sha` **仅剥离 `_bump_version_and_change` 自动生成的固定格式回推表格行**（以及若某节全由新建空表头+自动行构成则连该新建表头一并剥离），绝不整节删到下一 `^##\s` 或 EOF；③ `_format_merge_conflict_message` 明确裸 marker 合法及带 `sha256:` marker 口径。
- **子案 C（#170）**：`atlas_review.py::staged_candidate`（单树与多树——多树先拼 `full_rel`）与 `candidate_fingerprint` 透传 `active_task` 共用 `declared_review_extras` 精确路径豁免；显式说明 `_support/workflow_verify.py:70` 的 `check_candidate` 维持全暂存口径；同步 `shared/independent-review.md` §10.1 与 `shared/gates.md:59`。
- **子案 D（#171）**：① **D-1**：给 `run_closeout_gate` 增加 `WriteLock` 与 `_lock_held: bool = False` 透传（保留既有 `dry_report: bool = False`；`scripts/atlas_continue.py:636` 传 `_lock_held=True`；`scripts/atlas_workflow.py:1877` 透传 `_lock_held=lock_held`——因 `main()` `L2677-2679` 已持锁覆括整个 `cmd_finish`，**绝不可传 `False` 否则自锁死**；直调未持锁时默认加锁）；落盘前校验目标 facts 文件磁盘 sha256 与预读 `work_sha` 一致，**漂移则 fail-closed 返回 conflict 要求重试**（不以旧快照覆写并发的 version/规则行/`source_requirement_ids`/变更记录）；`sync_closed_changes_into_base` 的 `errors` 独立写入 `gate["historical_sync_errors"]` 并在 `delivery_summary` / 文本输出层透出说明；② **D-2**：保持 `finish` 验锚后受控写回（**D-2a，推荐**）或前移到 `verify`（**D-2b**）。
- **子案 E（#173）**：**E-1（推荐）**保留 `merge_conflicts`「重新出现则回到 `open`」既有契约（守 `tests/test_bug_backflow.py:1198` 与 `:1295`），保留 `tests/test_bug_backflow.py:1256/1258` 断言的完整连续子串 `"先不带 --decision-file 重跑一次分析"` 并在句末括号补 `--from staged` 对齐说明，在 `scripts/atlas_bug.py:645` 补 `--from` 的 `help`；**E-2（备选）**改 `obsolete` 为粘性终态 + `--reopen-conflicts`。
- **子案 F（#174）**：从 `run_closeout_gate` 抽出复用**全部前置 `skip` 判定**的只读 helper `precheck_change_merge`（含只读 `requirement_closeout(..., assume_completed_unit=t_id)` 防多卡末卡误判），在 `finish_task` 的 `_validate_finish_gates` **之后**、`meta["status"] = "completed"` 与 `archive_task` **之前**执行；`base_merge_unstaged` 归 uncharged **`bug_backflow_unstaged`（exit 2）**，内容级冲突留 **`fact_writeback_conflict`（exit 1）** 并更新 `workflow_causes.py:38` 注释；`_verify_requirement_gate` 校验 `args.unit` 后直接只读扫 `archive/*/args.unit/task.json` 并给出准确指引（禁手工 `mv` 嵌套）。

---

## 1. 现象与取证（核验基线 `4fdf19f` / `v0.7.0-beta.12`）

### 1.1 子案 A（#168 + #172②）

- `_support/bug_backflow.py:364-399`：`fingerprint_excludes` 仅返回 `.atlas/tasks/` 与本节点 `req_rel`；`ownership_exclusion` 仅匹配活跃卡 `task.paths`，未排除其它未入 `paths` 的增量落点 `changes/<OTHER>/work/*.md` 或 `bugs/<OTHER>/work/*.md`；`if not own: return set()` 也会在当前卡未声明 `paths` 时直接跳过。
- `_support/bug_backflow.py:688-719`：`_identifiers` 不区分 `current_file` 后缀；`api` 正则（`L41`）把 Markdown 正文中改写的 `` `/p/` `` → `` `/p/<id>` `` 判为净删除代码 `api` 标识符，产出 `old="/p/"` 在目标文档多次命中、不可文本替换签字的死冲突。
- `_support/bug_backflow.py:892-907`：`executable_files` 无后缀过滤，`.md` 表格行（`|` 开头）进入可执行文件误产 `adapter-proof`。
- **r1 评审修正（既有测试约束）**：
  - `tests/test_bug_backflow.py:1226-1265`（**M431**）、`:1267-1293`（C_H1）、`:1693-1738`（**M440**）均使用 `.md` diff 的 `E_DUP1`/`E_DUP2`/`E_CONFIRM`/`E_KEEP`/`E_DROP`（`error` 正则）；
  - `tests/test_bug_backflow.py:1592-1607`（**M439**）使用 `src/data.txt` 提取 `field_value`；
  - `tests/test_bug_backflow.py:423-455`（M388a/M388b）断言同级顶层 `product/requirements/bug-login-2/work/notes.md` **不**被 `fingerprint_excludes` 排除。

### 1.2 子案 B（#169 + #172①③）

- `_support/fact_writeback.py:2031-2039` 硬判 `base_merge_unstaged` 要求暂存 `base/requirement.md`；但 `owned_source_snapshot`（`_support/bug_backflow.py:403`）未排除 lineage base 文档，暂存即进 `source.implementation_files` → `bug_backflow_stale`。
- `_support/fact_writeback.py:851-868`（`_normalize_change_doc_for_sha`）仅剥离 `**状态**` 与 `**fact_snapshot**`，不剥离 `_bump_version_and_change`（`_support/bug_backflow.py:946-994`）自动追加的固定格式回推表格行。
- `_support/fact_writeback.py:1196-1220`（`_format_merge_conflict_message`）默认指引写入带 `sha256:` 的 `expected_marker`，未说明裸 marker 合法。
- `_support/bug_backflow.py:1266,1308-1320`（`validate_review_anchor`）单独遍历 `record["source"]["implementation_files"]`，若不与 `lineage_base_doc_excludes` 对齐，存量旧记录仍报「实现文件未进入实审集」。

### 1.3 子案 C（#170）

- `scripts/atlas_review.py:1061-1070`：`_staged_candidates` 已通过 `declared_review_extras(root, active_task)` 剔除回推豁免产物。
- `scripts/atlas_review.py:758-806`：`staged_candidate`（单树 `L771` 根相对 `rel`，多树 `L792-800` 树内相对 `rel`）未剔除 `declared_review_extras`；`candidate_fingerprint`（`L901`）未传 `active_task`。
- 另一调用方核实：`_support/workflow_verify.py:70`（`check_candidate`）也调用 `staged_candidate(root, pinned)`，用于 `--check-cmd` 显式检查绑定（`verify-check.json`）。

### 1.4 子案 D（#171）

- `scripts/atlas_workflow.py:2677-2679` 的 `main()` 为整个 `cmd_finish`（含 `L1853` `finish_task` 与 `L1877` `run_closeout_gate`）持有了 `WriteLock` 并置 `args._lock_held = True`（`finish_task` 使用 `nullcontext()`，返回时**并未释放锁**）；另一调用方 `scripts/atlas_continue.py:595,636` 也在 `verify_write_lock_lease` **已持锁**下调用 `run_closeout_gate`。
- `_support/fact_writeback.py` 本身**无 `WriteLock`**，且 `L2131-2169` 在 `_differential_validate` 前即读取 `work_sha` 构造 `candidate` 存入 `written`，落盘时未复核磁盘 `work_sha` 是否已被并发改写；`_WritebackFiles.stage`（`L258-315`）执行整文件 `git add`（预读前已存在的并行未提交 hunk 会被一并暂存——列为明示已知边界）。
- `_support/fact_writeback.py:2280-2295`、`L2348-2361`：当 `sync_closed_changes_into_base` 产生 `errors` 并追加进 `gate["findings"]` 时，`_gate_status` 仍返回 `"applied"`，`delivery_summary`（`_support/workflow_finish.py:1288-1312`）仍返回 `requirement="closed", writeback="applied", cause=null`。

### 1.5 子案 E（#173）

- `tests/test_bug_backflow.py:1198-1207` 与 `:1295-1307` 显式断言「重新出现的 `obsolete` 冲突回到 `open`」。
- `tests/test_bug_backflow.py:1256-1258`（**M431**）显式断言 `out["message"]` 包含连续子串 `"先不带 --decision-file 重跑一次分析"`。
- `scripts/atlas_bug.py:645` 的 `--from` 参数当前无 `help`；`scripts/atlas_change.py` 仅为薄壳转发。
- **已知边界登记**：`scripts/atlas_bug.py:542-572` 存在三套不同的 artifact 排除集（`analysis_source`、`source`、`decision_baseline`），`same = _same_source(source, ownership_excluded)` 直接比较 `final_artifacts` 版 `source` 与上轮落盘 `record["source"]`，两轮间 `confirmed`/`decision_paths` 集合变化时仍可能判 `same=False`。

### 1.6 子案 F（#174）

- `_support/workflow_finish.py:1622-1645`：`finish_task` 先执行 `meta["status"] = "completed"` 与 `archive_task`，返回给 `scripts/atlas_workflow.py:1877` 后才跑 `run_closeout_gate`（其中 `L1915-2045` 含前置 `skip` 检查与 `base_merge_unstaged`）。
- `_support/workflow_causes.py:38`：`"fact_writeback_conflict": True`（charged, exit 1），注释仍写 `# 已归档，但产品事实写回失败或存在内容冲突`；而 `bug_backflow_unstaged` 为 uncharged（exit 2）。
- `scripts/atlas_workflow.py:1546-1550`：`_verify_requirement_gate` 硬编码活跃路径，不查归档区。
- `archive_task`（`_support/workflow_finish.py:1190-1192`）已有目标已存在拒绝检查；实测 `<ID>/<ID>/` 嵌套源于执行者被 `verify` 报错逼迫手工 `mv`。

---

## 2. 决策与取舍

### 2.1 子案 A（#168 + #172②）：独立结构性排除 + Markdown 仅跳过 `api` 正则

1. **独立 helper `other_increment_doc_excludes(root, req_root, paths)`**（`_support/bug_backflow.py`）：
   - 只匹配 `product/requirements/<base>/(changes|bugs)/<OTHER>/...`（复用 `layout.assets_root / "requirements"` 与 `INCREMENT_CONTAINERS`），其中 `<OTHER>` 目录 resolved 后不等于 `req_root.resolve()` 且非 `req_root` 本身（同样跳过 `archive/` 之外不合法符号链接越界）；
   - **严格不匹配同级顶层目录**（如 `product/requirements/bug-login-2/work/notes.md`，完全守住 **M388a/M388b**）；
   - **独立于 `ownership_exclusion` 的 `if not own:` 与 `load_tasks` 异常兜底**（不因本卡 `paths` 为空而失效，也不在 `_warn_out_of_scope` 中误报「由其它活跃任务卡声明」——独立输出「其它增量落点目录已结构性排除」）。
2. **`_identifiers` 仅对 Markdown 跳过 `api` 正则**（`_support/bug_backflow.py:688-719`）：
   - 定义 `MARKDOWN_DOC_SUFFIXES = frozenset((".md", ".markdown", ".mdx", ".rst"))`（**不含 `.txt`**，守 **M439**）；
   - 当 `current_file` 小写后缀命中 `MARKDOWN_DOC_SUFFIXES` 时，跳过 `kind == "api"`；**保留 `error`/`ac`/`testid`/`e2e`/`field`/`field_value`**（完整守 **M431 / C_H1 / M440**）；
   - **明确不做**：不为 Markdown 围栏代码块单独新增 API 抽取解析器（权威资产本就是 Markdown，散文 `api` 正则误报根因大于收益）。
3. **`executable_files` 跳过非代码文档后缀**（`_support/bug_backflow.py:892-907`）：
   - 定义 `NON_CODE_DOC_SUFFIXES = MARKDOWN_DOC_SUFFIXES | frozenset((".txt",))`；命中时跳过 `executable_files` 收集（与 M431/C_H1/M439/M440 全部兼容，消除 `.md` 表格行误触发 `adapter-proof`）。

### 2.2 子案 B（#169 + #172①③）：精确 `lineage_base_doc_excludes` + 仅剥离回推自动行 + marker 清晰化

1. **统一接口 `lineage_base_doc_excludes(root, req_root, *, mode="staged") -> set[str]`**（`_support/bug_backflow.py`）：
   - 当 `mode != "solution"` 且 `requirement_lineage_base(req_root) != Path(req_root).resolve()` 时，返回精确文件集 `{f"{base_rel}/requirement.md", f"{base_rel}/items.md"}`（**绝不用目录前缀**）；否则返回空集。
   - **全链路统一接入**（禁止遗漏任一调用点）：
     - `owned_source_snapshot`（排除集并入 `set(artifact_paths) | ownership_excluded | base_doc_excludes`）；
     - `source_equivalent`（增加关键字参数 `base_doc_excludes: set[str] | None = None`，过滤存量 `recorded`）；
     - `validate_backflow`（计算并传入 `source_equivalent`）；
     - `validate_review_anchor`（`_support/bug_backflow.py:1266,1308-1320`，过滤存量 `implementation_files`）；
     - `scripts/atlas_bug.py::_same_source` 与 3 处 `owned_source_snapshot` 调用。
2. **`_normalize_change_doc_for_sha` 精准剥离固定格式回推表格行**（`_support/fact_writeback.py:851-868`）：
   - **不**整节删到下一 `^##\s` 或 EOF！
   - 仅在围栏掩码（`masked`）的变更/修订记录节内——**剥离回推表格行时**用与 `_bump_version_and_change`（`_support/bug_backflow.py:979`）同源的宽松标题正则 `r"^##\s+[^\n]*(?:变更记录|修订记录)[^\n]*$"`（兼容 `## 七、变更记录` 等编号节名）——剥离匹配固定产出形态的表格行：
     ```python
     _BACKFLOW_TABLE_ROW_RE = re.compile(
         r"^\|\s*[^|]+\|\s*\d{4}-\d{2}-\d{2}\s*\|\s*[^|]+(?:缺陷|需求变更)回推（[^）]*）\s*\|[^|]*\|[^|]*\|\s*$"
     )
     ```
   - 若某**严格字面量** `## 变更记录` 节（`r"^##\s+变更记录\s*$"`，对应 `_bump_version_and_change` `L991` 新建形态）去掉上述回推行与空行后**仅剩**自动新建的固定表头两行（`| 版本 | 日期 | 变更内容及原因 | 影响 | 结论与后续 |` + `|---|---|---|---|---|`），则一并剥离该新建空节标题与表头；若含任何手工行或正文说明，则全部保留参与 sha256！
   - **收益**：`tests/test_fact_writeback.py:623`（`base_merge_source_stale`）、业务同名节、手工变更记录与文末注释/标记全部 100% 保护。
3. **marker 指引清晰化**（`_support/fact_writeback.py:1196-1220`）：
   - 按 §5.2 拍板：推荐默认指引裸 marker（`<!-- atlas:merged-change:<id> -->`），同时兼容带 `sha256:` marker 并说明自动回推表格行不触发漂移。

### 2.3 子案 C（#170）：`staged_candidate` 全分支对齐 `declared_review_extras`

- `scripts/atlas_review.py`：
  - `staged_candidate(root, trees=None, *, active_task=None)`：当 `active_task is not None` 时调用 `declared_review_extras(root, active_task)` 并做 `p.replace("\\", "/")` 归一；
  - 单树分支（`L771`）判定 `rel in extra_exempt`；**多树分支（`L792-800`）先构造 `full_rel = f"{tr}/{rel}" if tr != "." else rel`，再判定 `full_rel in extra_exempt`**；
  - `candidate_fingerprint(root, args, trees=None, *, active_task=None)` 透传 `active_task`；`L1534` 调用处传入 `active_task=active_task`。
- **`_support/workflow_verify.py:70`（`check_candidate`）**：明确维持全暂存口径（不透传 `active_task`），理由 = `--check-cmd` 绑定的是执行检查命令当时的完整暂存状态（检查脚本本身可能读取台账文件），与独立审查「只审代码与非豁免事实文档」职责分离。
- **契约与升级提示**：同步 `shared/independent-review.md` §10.1、`shared/gates.md:59`；在 `CHANGELOG.md` 注明「升版前无豁免的在途 `review-dispatch.json` 若暂存了豁免文件，首次复跑将合法触发一次 `cli.stale/` 归档重派工」。
- **`TASK_CARD_PREFIX`**：明确本批不动（维持最小 diff）。

### 2.4 子案 D（#171）：`run_closeout_gate` 写锁透传 + 写盘前 `work_sha` 漂移 fail-closed + `historical_sync_errors`

1. **D-1（随本批落刀）**：
   - **`WriteLock` 与 `_lock_held: bool = False`**：给 `run_closeout_gate(root, req_root_rel, *, dry_report: bool = False, _lock_held: bool = False)` 增加锁控制（保留既有 `dry_report` 关键字参数，显式 `except WriteLockError` 返回 `status="error"` + 中文锁冲突说明）——`scripts/atlas_continue.py:636` 传入 `_lock_held=True`；`scripts/atlas_workflow.py:1877` **透传 `_lock_held=lock_held`**（防重入自锁死）；仅外层未持锁的直调场景默认 `_lock_held=False` 加锁执行。
   - **写盘前 `work_sha` 漂移保护（fail-closed）**：在落盘每个域 facts 文件前重读盘上字节计算 sha256，若与预读 `work_sha` 不一致（并发改动），**不覆写**并立即回滚本轮未提交写入、将该域置为 `status="conflict"` 提示重跑 `finish`（比「只重读合并单行 `**source_requirement_ids**` 却静默覆写并发 version/规则行/变更记录」更小且更安全）；无漂移时正常写盘并在写盘后计算 `written_files_sha256`。
   - **整文件 `git add` 已知边界**：明示 `_WritebackFiles.stage` 仍对预读**前**已存在于工作树的并行未提交 hunk 整文件暂存（多卡并行推荐各开 worktree；单工作树并行改同一域 facts 属未支持并发形态）。
   - **`historical_sync_errors` 显式透出**：`sync_closed_changes_into_base` 产生 `errors`（或异常）时除写入 `gate["findings"]` 外，单独写入 `gate["historical_sync_errors"]`；`delivery_summary` 保持 `writeback="applied"` 不破外部枚举兼容（或按 §5.3 改枚举），新增 `warnings` 列表并在 `scripts/atlas_workflow.py:1960-1985` 与 `scripts/atlas_continue.py:639-665` 醒目输出。
2. **D-2（验锚后写回时序取舍，待拍板）**：
   - **D-2a（推荐）**：保持 `finish` 验锚后受控机器写回（`run_closeout_gate` 已有 `_differential_validate` + `attempt` + `written_files_sha256` 独立封口），在 `delivery.json` 记录 `post_review_writes`，同步 `shared/closeout.md:57` 明示不把锚后受控写面与 `review_scope.files` 原始 sha256 混比。
   - **D-2b（备选）**：写回前移到 `verify` 阶段（改动面大，须重排 `verify`/`finish` 事务边界）。

### 2.5 子案 E（#173）：守既有回归断言与连续子串

- **E-1（推荐）**：
  - 保留 `merge_conflicts`「重新出现则回到 `open`」既有契约（守 `tests/test_bug_backflow.py:1198` 与 `:1295`），靠子案 A/B 根除假复活噪声源；
  - `scripts/atlas_bug.py:181-183` **完整保留** `"先不带 --decision-file 重跑一次分析"` 连续子串（守 `test_bug_backflow.py:1256/1258` 与 `:1180`），在句末括号追加：`（verify 自动回推固定使用 --from staged，手动预跑请传 --from staged）`；
  - `scripts/atlas_bug.py:645` 的 `--from` 补 `help="diff 来源（staged 或 base..head）；verify 自动回推固定使用 staged"`；
  - **明确不做**：本批不向 `record.json` 新增 `analysis_source_sha256` 字段（不改 `bug_record.py` 严格 schema；三套排除集导致 `same=False` 的已知边界已登记在 §1.5）。
- **E-2（备选）**：`obsolete` 改粘性终态 + `--reopen-conflicts`（须改 `:1198`/`:1295` 与 `bug_record.py` schema）。

### 2.6 子案 F（#174）：复用前置 `skip` 的归档前只读预检 + `verify` 归档态直扫

1. **抽出 `precheck_change_merge(root, req_root_rel, *, assume_completed_unit=None)`**（`_support/fact_writeback.py`）：
   - 完整复用 `run_closeout_gate` 进入 `base_merge_unstaged` 前的全部前置 `skip` 判断（`facts_layout_conflict`、`archived_requirement`、`already_closed`、`state_not_ready`、`increments_pending`、`change_package_incomplete`、`delta_parse_failed`、`children_pending`），只有真正进入「末卡完成后将触发 `需求变更` 并入 base」分支时才执行 `verify_change_merged_into_base` 与 `base_merge_unstaged` 校验！
   - `requirement_closeout` 支持只读参数 `assume_completed_unit: str | None = None`（预演「若本卡完成是否全关」，不写卡）。
   - **调用位置**：`_support/workflow_finish.py` `finish_task` 中位于 `_validate_finish_gates`（`L1623`）**之后**、`meta["status"] = "completed"`（`L1636`）与 `archive_task`（`L1643`）**之前**。
   - **退出码口径对齐**：
     - `base_merge_unstaged` ⇒ 抛 `FinishError(..., cause="bug_backflow_unstaged")`（uncharged，**exit 2**，与既有未暂存前置态一致）；
     - 内容级冲突（`base_rewrite_required`、`base_merge_source_stale`、`base_merge_ac_missing`、`base_merge_marker_*`）⇒ 抛 `FinishError(..., cause="fact_writeback_conflict")`（charged，**exit 1**），同步修正 `_support/workflow_causes.py:38` 注释去掉「已归档」限定。
   - **边界说明**：`_run_impact_reconcile`（`L1615`）与 `extract_deferred_findings`（`L1622`）仍在之前运行（二者幂等、且本就在门失败时落账）。
2. **`_verify_requirement_gate` 直扫归档区**（`scripts/atlas_workflow.py:1546-1550`）：
   - 先校验 `args.unit` 不含路径分隔符/`..`；活跃路径缺失时直接只读扫 `tasks_root / "archive" / "*" / args.unit / "task.json"`（不调 `load_tasks(include_archived=True)`，避开无关损坏卡干扰）；
   - 找到则提示：`任务卡 <ID> 已归档于 <相对路径>（status=<status>），verify 仅面向活跃卡；若因事实写回未完成需重试，请直接重跑 atlas workflow finish --unit <ID>（切勿手工 mv 覆盖已存在目录）`（exit 2）；
   - 活跃与归档都不存在时，原样保留 `test_atlas_workflow.py:5664` 的组号提示。

---

## 3. 改动面清单

| 子案 | 文件 | 改动内容 | 风险 |
|---|---|---|---|
| A (#168/#172②) | `_support/bug_backflow.py` | `other_increment_doc_excludes`（独立于 `ownership_exclusion`，不碰顶层同级）；`MARKDOWN_DOC_SUFFIXES`（不含 `.txt`）仅跳过 `api`；`NON_CODE_DOC_SUFFIXES` 跳过 `executable_files` | 中 |
| B (#169/#172①③) | `_support/bug_backflow.py`、`scripts/atlas_bug.py` | `lineage_base_doc_excludes`（`mode != "solution"`）统一接入 `owned_source_snapshot`、`source_equivalent`、`validate_backflow`、`validate_review_anchor`、`_same_source` 及 3 处调用点 | 中 |
| B (#169/#172①③) | `_support/fact_writeback.py` | `_normalize_change_doc_for_sha` 仅剥离固定格式回推表格行（含全自动空节表头）；`_format_merge_conflict_message` 清晰化 marker 指引 | 低-中 |
| C (#170) | `scripts/atlas_review.py` | `staged_candidate`（单树与多树 `full_rel`）与 `candidate_fingerprint` 透传 `active_task` 共用 `declared_review_extras` | 低 |
| C (#170) | `shared/independent-review.md`、`shared/gates.md:59` | 同步 §10.1 与派工绑定口径；`CHANGELOG.md` 注明升级重派工提示 | 低 |
| D (#171) | `_support/fact_writeback.py`、`_support/workflow_finish.py`、`scripts/atlas_workflow.py:1960-1985`、`scripts/atlas_continue.py:636-665` | `run_closeout_gate` 加 `WriteLock` + `_lock_held`；落盘前 `work_sha` 漂移 fail-closed；`historical_sync_errors` 与 `delivery.warnings` / `post_review_writes` | 中 |
| D (#171) | `shared/closeout.md:60` | D-2a 下明示锚后受控机器写面与 `post_review_writes` | 低 |
| B (#169) | `shared/gates.md:69,93` | 同步回推封印行（lineage base 排除）与 `merge_change_into_base` 行（剥离自动回推表格行） | 低 |
| E (#173) | `scripts/atlas_bug.py:181-183,645` | 保留连续子串并在句末补 `--from staged` 说明；`--from` 补 `help` | 低 |
| F (#174) | `_support/fact_writeback.py`、`_support/workflow_finish.py`、`_support/workflow_causes.py:38`、`scripts/atlas_workflow.py:1546-1550` | `precheck_change_merge`（复用全部前置 `skip`）；`requirement_closeout(..., assume_completed_unit=...)`；`base_merge_unstaged` 归 `bug_backflow_unstaged` (exit 2)；`_verify_requirement_gate` 直扫归档区 | 中 |
| 台账与测试 | `tests/test_bug_backflow.py`、`tests/test_fact_writeback.py`、`tests/test_atlas_review.py`、`tests/test_atlas_workflow.py`、`shared/gates.md`、`DESIGN.md`（预分配 **`D246`**）、`docs/map/*`、`CHANGELOG.md`、installer golden（**独立提交重录**） | 单测 + 变异钉 **`M444–M449`** + `sync_artifacts.py` 三层联动 | 低 |

**明确不碰**：`shared/global-rules.md`、`DESIGN.md` D240/D245、`_support/workflow_verify.py:70`（全暂存口径）、`tests/test_bug_backflow.py` 现有 M388a/M388b/M394/M427/M431/C_H1/M439/M440 及 `:1198`/`:1256`/`:1295`、`tests/test_fact_writeback.py:575-635`。

---

## 4. 验收断言与预分配变异钉（`M444–M449`）

1. **M444（子案 A / #168 + #172②，`tests/test_bug_backflow.py`）**：
   - 断言：另一未入 `task.paths` 的 `changes/CHG-OTHER/work/report.md` 暂存时被排除（即使本卡 `paths` 为空，且不误报「由其它活跃任务卡声明」）；`.md` diff 改写 `` `/p/` `` → `` `/p/<id>` `` 不产 `api` 伪冲突且不入 `executable_files`；同级顶层 `bug-login-2/work/notes.md` 仍不排除（守 M388a）；`.md` `error` 锚（M431/C_H1/M440）与 `.txt` 弱 token（M439）全部 GREEN。
   - 变异注入：去掉 `other_increment_doc_excludes` 或去掉 Markdown `api` 跳过 ⇒ 红。
2. **M445（子案 B / #169 + #172①③，`tests/test_bug_backflow.py` + `tests/test_fact_writeback.py`）**：
   - 断言：回推追加固定格式 `## 变更记录`（含 `## 七、变更记录` 编号节）行后 `change_doc_sha256` 不变；同名业务节/手工变更记录/正文非自动行变动仍报 `base_merge_source_stale`（守 `:623`）；暂存 `base/requirement.md` 与 `base/items.md` 不改变子节点 `source.sha256` 且 `validate_review_anchor` 不报存量旧记录实现文件未审。
   - 变异注入：去掉 `lineage_base_doc_excludes` 或去掉回推行剥离 ⇒ 红。
3. **M446（子案 C / #170，`tests/test_atlas_review.py`）**：
   - 断言：单树与多树下，仅改写 `declared_review_extras` 文件（`record.json`/`requirement.md`）后 `staged_candidate(..., active_task=task)` 摘要不变，不触发 `cli.stale/`；代码文件变化仍触发 `cli.stale/`。
   - 变异注入：去掉多树 `full_rel` 或去掉 `declared_review_extras` 排除 ⇒ 红。
4. **M447（子案 D-1 / #171，`tests/test_fact_writeback.py`）**：
   - 断言：模拟预读后写盘前磁盘 `work_sha` 发生并发变更 → `run_closeout_gate` fail-closed 返回 `conflict` 且**不覆写**并发修改；`atlas workflow finish` 真实持锁路径下 `run_closeout_gate(..., _lock_held=lock_held)` 与 `atlas_continue` 持锁路径下 `_lock_held=True` 均不自锁死，未持锁直调 `_lock_held=False` 正常加锁（冲突时返回中文 `status="error"`）；`sync_closed_changes_into_base` 产 `errors` 时 `gate["historical_sync_errors"]` 非空且 `delivery["warnings"]` 含说明。
   - 变异注入：摘掉写盘前 `work_sha` 复核 ⇒ 并发修改被覆写红。
5. **M448（子案 E-1 / #173，`tests/test_bug_backflow.py`）**：
   - 断言：`:1198` / `:1256` / `:1295` 保持 GREEN；`_decision_replacements` 与 `atlas change run --help` 均含 `--from staged` 口径说明；叠加 A/B 后复现场景无 `obsolete ↔ open` 振荡。
   - 变异注入：删掉 `--from staged` 说明 ⇒ 断言红。
6. **M449（子案 F / #174，`tests/test_atlas_workflow.py` + `tests/test_fact_writeback.py`）**：
   - 断言：变更末卡 `verify` PASS 但 `base/requirement.md` 未暂存 → `finish` 返回 **exit 2（`bug_backflow_unstaged`）**，卡仍在活跃目录、`task.json.status` 未改 `completed`；内容级冲突返回 **exit 1（`fact_writeback_conflict`）**；多卡非末卡不误拦；对已归档卡跑 `verify` 输出归档路径与重试指引（无误导性「任务卡不存在」，保留组号提示）。
   - 变异注入：摘掉 `finish_task` 归档前 `precheck_change_merge` ⇒ 卡被提前归档置 `completed` 红。
7. **总验证与收口**：快检三件套 + `ATLAS_TEST_ENV=macos` 全量 + `atlas_check.py --fast` + `test_install_selfcheck.py` + 空目录探针 + `sync_artifacts.py` + 干净 worktree 重录 installer golden（独立提交）+ `CHANGELOG.md` `[Unreleased]`。

---

## 5. 待维护者拍板点

1. **六子案（A–F）是否全部落刀**（推荐：**全落**，可单拍剔除任意子案）。
2. **子案 B 的默认 marker 指引口径**：
   - （推荐）**默认指引裸 marker**（`<!-- atlas:merged-change:<id> -->`），兼容带 `sha256:` marker 并说明自动回推表格行不触发漂移；
   - 备选：继续默认指引带 `sha256:` marker。
3. **子案 D（#171）的两项取舍**：
   - **D-1 `delivery` 枚举**：（推荐）保持 `writeback="applied"` 不破既有枚举，新增 `warnings` / `historical_sync_errors` 显式透出；备选：新增 `applied_with_warnings` 枚举；
   - **D-2 时序**：（推荐）**D-2a** 保持 `finish` 验锚后受控写回 + `post_review_writes`；备选：**D-2b** 前移到 `verify` 阶段。
4. **子案 E（#173）的 `obsolete` 策略**：
   - （推荐）**E-1** 保留「重新出现则回到 `open`」既有契约（守 `:1198`/`:1256`/`:1295`），靠 A/B 根除噪声 + 对齐 `--from staged` 说明；
   - 备选：**E-2** `obsolete` 改粘性终态 + `--reopen-conflicts`（需改 `:1198`/`:1295` 与 `bug_record.py` schema）。
5. **子案 C（#170）的 `TASK_CARD_PREFIX` 与 `workflow_verify.py:70`**：（推荐）本批维持 `TASK_CARD_PREFIX` 与 `check_candidate` 全暂存口径不动，仅将 `declared_review_extras` 对齐进 `staged_candidate`。
