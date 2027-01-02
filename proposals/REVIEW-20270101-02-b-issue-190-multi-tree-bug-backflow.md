# REVIEW-20270101-02-b · RFC-20270101-02 B 路独立评审（r1）

- **评审对象**：`/private/tmp/atlas-issue-190-wt/proposals/RFC-20270101-02-issue-190-multi-tree-bug-backflow.md`（issue #190，基线 `ad6093da`）
- **评审维度**：最小性 / 契约一致性 / 可落地 / 测试与门覆盖（只读核验，未改任何文件）
- **结论**：**修后通过**（无 Critical 架构硬伤；方案主干准确、复用了 `review_scope_core` / `change_set` / `workflow_plan.REQUIREMENTS_INDEX_FILE` / `other_increment_doc_excludes`，但存在 **6 条 Major** 与 **7 条 Minor** 须在落刀前补齐修订。）

---

## Findings

### Major（6）

1. **`[Major]` `source.trees` 在 `mode == "range"` 下与 `review_scope.trees` 同名异义，且 `atlas_bug.py:511` 会把 `commit` 态 `active_trees` 误传给只认 `staged` 的 `validate_backflow`**
   - **证据**：
     - RFC §2.2 B 把 `range` 模式的 `source.trees[]` 设为 `{"root": tr, "hash_source": "commit", "base": base or "", "head": ""}`（`base` 存区间串如 `main..HEAD`、`head` 存 `""`）。
     - 对照既有契约 `proposals/RFC-20261223-04-multi-repo-review-scope-trees.md` §2.1 规则 1 及 `_support/review_policy.py:165-177`：`validate_scope_trees_shape` 强制要求 `hash_source == "commit"` 时 `base` 为 40-hex 或 `""`、`head` 必须为 40-hex。`range` 态的 `source.trees` 与之**同名不同语义**，不可传入 `validate_scope_trees_shape` / `manifest_digest` / `atlas_review`。
     - `scripts/atlas_bug.py:511` 在 `if record.get("backflow_status") == "applied" and _same_source(...)` **之前**执行 `fresh = validate_backflow(...)`。若既有 `record.json` 为 `staged`/`applied` 而本次调用带 `--from HEAD~1..HEAD --tree . --tree web`，按 RFC「统一传入 `validate_backflow(..., trees=active_trees)`」，会把 `hash_source="commit"` / `base="HEAD~1..HEAD"` / `head=""` 的 `active_trees` 喂进 `_support/bug_backflow.py:1517` 的 `owned_source_snapshot(..., "staged", ...)`。
   - **建议改法**：
     - `scripts/atlas_bug.py:511` 仅在 `mode == "staged"` 时传入 `trees=active_trees`（或移入 `_same_source` 命中分支内避免无效校验）。
     - RFC §2.2 A/B 明写隔离边界：仅 `mode == "staged"` 的 `source.trees` 与 `review_scope.trees` 逐字段对齐；`mode == "range"` 的 `source.trees` 仅作回推快照记录，不进 `review_policy.validate_scope_trees_shape` / `manifest_digest`。

2. **`[Major]` `mode == "solution"` 拒收成员 `--tree` 与 `scripts/atlas_workflow.py` 无条件透传自相矛盾，且 `atlas_bug.py` 解析顺序有误触风险**
   - **证据**：
     - RFC §2.2 B 要求 `scripts/atlas_bug.py` 在 `mode == "solution"` 下显式传非 `.` `--tree` 时**直接报错**。
     - 同节对 `scripts/atlas_workflow.py` 要求：`_run_change_backflow` 在 `len(trees) > 1` 时透传 `--tree <t>`；`_verify_change_backflow` 与 `_finish_change_backflow` 对 `validate_backflow` 传 `pin_backflow_trees(root, trees, mode="staged", base=None)`。在 `is_federated_solution_root(root)` 且节点位于 `changes/`/`bugs/` 时，`_resolve_verify_trees`（`scripts/atlas_workflow.py:1743-1755`）会读 `atlas.solution.yaml` 返回多树 `[".", member, ...]`，若照此透传将自我触发 `atlas_bug.py` 报错。
     - `scripts/atlas_bug.py:487-492` 当前**先**调 `_mode_and_base(root, args.from_)`，**后**判 `is_federated_solution_root(...)` 切 `mode = "solution"`。若照 RFC 在 `_mode_and_base` 前就调 `resolve_backflow_trees`，会在 `solution` 模式下误读 `atlas.solution.yaml` 成员并可能在缺席/被引用成员上提前抛 `ScopeError`。
   - **建议改法**：
     - `scripts/atlas_bug.py` 在 `resolve_backflow_trees` 与 `_mode_and_base` **之前**判定 `is_solution = is_federated_solution_root(root) and req_root.parent.name in INCREMENT_CONTAINERS`；为真时仅检查显式 `args.tree` 是否含非 `.` 树（拒绝），不读成员声明、不调 `pin_backflow_trees`。
     - `scripts/atlas_workflow.py` 的 `_run_change_backflow` / `_verify_change_backflow` / `_finish_change_backflow` 遇 `solution` 节点时跳过 `--tree` 透传与 `pin_backflow_trees`（传 `None`）。

3. **`[Major]` 改动面清单漏列安装器载荷 golden 重录、平台夹具三层联动及多项受影响测试；且未避让当前已占最大 M 编号（`M480`）**
   - **证据**：
     - 本 RFC 改动 `_support/bug_backflow.py`、`_support/bug_record.py`、`templates/bug/record.schema.json`、`scripts/atlas_bug.py`、`scripts/atlas_workflow.py`、`shared/gates.md`，均属装配载荷；`scripts/release.py:118,1267`、`tests/test_installer_golden.py` 及 `proposals/RFC-20261103-04-installer-golden/*.json` 会因载荷变动而失配。RFC §3 与 §4 **未列** golden 重录与 `harness.py --check`。
     - 按 `AGENTS.md`：新增 `def test_` 必联动三层——`tests/fixtures/platform_collected/*.json` + `tests/platform_skips.json`（`baselines.collected`，当前 3710）、`docs/map/cli.md:21-22` 行数锚（`_support/bug_backflow.py` 1627 / `_support/bug_record.py` 703）、`shared/gates.md` 计数占位（注：目前仅 `test_multi_repo_review_scope.py=12` 挂了 `〔数:用例数.*.py=N〕`，`test_bug_backflow.py`/`test_bug_record_schema.py`/`test_bug_workflow_integration.py` 未挂）。RFC §3 漏列 `tests/fixtures/platform_collected/`、`tests/platform_skips.json`、`docs/map/cli.md`，§4 只写 `--check` 未写先跑 `sync_artifacts.py`。
     - 仓内最新 M 编号已占用到 **`M480`**（`tests/test_atlas_solution.py:3161`，`M477` 在 `tests/test_atlas_review.py:428`，`M478/M479` 在 `tests/test_refresh_facts.py:1686,1766`，`M470` 在 `tests/test_release_gate.py`），而 `shared/gates.md:69` 仅记到 `M453`。RFC §3/§4 只写「M 编号变异钉」未预分配 `M481+`，有撞号风险。
     - 其他直接引用被改符号的测试未列入 §4 回归：`tests/test_windows_portability.py:374`（直调 `index_worktree_findings`）、`tests/test_requirement_only_mode.py:24`（直调 `validate_backflow`）、`tests/test_solution_requirement_create.py:584,690`、`tests/test_atlas_review.py:1479,1553`、`tests/test_atlas_workflow.py:6567`、`tests/test_installer_golden.py`。
     - `skills/atlas-change/SKILL.md:22,40` 与 `shared/single-source.md:12` 描述了 `atlas change` / `atlas bug` 用法，未说明多树 `--tree` 入口，应在 §3 明确「同步补充」或「不改理由」。
   - **建议改法**：在 §3 补列 `proposals/RFC-20261103-04-installer-golden/*.json`、`tests/fixtures/platform_collected/*.json`、`tests/platform_skips.json`、`docs/map/cli.md`（及可选 `skills/atlas-change/SKILL.md`）；在 §4 显式指定新钉号自 `M481` 起、先跑 `sync_artifacts.py` 再 `--check`，并补齐上述受影响测试与 `harness.py --check`。

4. **`[Major]` `validate_record` 对 `implementation_files[].tree` 约束偏弱，且与 `source.trees` / `source_snapshot` 不对称**
   - **证据**：
     - RFC §2.2 A 写：`source.trees` 存在时，每项 `tree`「若存在须属于 `{t["root"] for t in source["trees"]}`」。
     - 但多树下 `source_snapshot`（`_support/bug_backflow.py:645-646,653-655`）必然为每项写入 `item["tree"]`；且 `_support/review_policy.py:208-211` 的 `validate_scope_trees_shape` 强制要求 `tree` **必填**且等于最长路径段前缀（`scope_tree_for_path(path, trees)`）。
     - 若 `validate_record` 仅查「若存在且属于集合」，则「有 `source.trees` 但缺 `tree`」或「`path="web/src/a.tsx"` 错标 `tree="."`」的半残记录会绕过 `validators/validate_bug_ledger.py`（`:16`），直到 `index_worktree_findings` 才暴露；同时 schema 设 `trees.minItems: 1` 而正文仅 `len > 1` 产出，也未声明 `validate_record` 是否拒收 `len(trees) == 1`。
     - 此外 `_support/bug_backflow.py:528-545` 的 `source_equivalent` 按 `("path","old_oid","new_oid","old_mode","new_mode","obj_type")` 比较 `identity()`，不含 `"tree"`（靠 `record_source.get("trees") != snapshot.get("trees")` + `validate_record` 兜底，但若 `validate_record` 不严验前缀归属就会漏口子）。
   - **建议改法**：`validate_record` 复用纯标准库 `_support/review_policy.py::scope_tree_for_path`（无循环依赖），在 `source.trees` 存在时强制每项 `tree` **必填**且匹配最长路径段前缀（并在 `record.schema.json` 的 `allOf` 对称声明 `trees` 与 `tree` 的共现规则）；同时明确 `source.trees` 仅 `minItems: 2`（多树）还是允许 `1`（兼容手构测试）。

5. **`[Major]` `validate_backflow` 带 `review_data` 分支未重钉，以及 `_finish_change_backflow` / `staged_paths` 类型契约 / 验收路径覆盖缺口**
   - **证据**：
     - `_support/bug_backflow.py:1511-1515`：RFC 仅在 `review_data is None` 时从 `record.source.trees` 提取 root 重钉；带 `review_data` 时沿用旧分支直接取 `review_data["review_scope"]["trees"]`（不重钉）。`finish_task`（`_support/workflow_finish.py:1648`）因先跑了一次无 `review_data` 的 `validate_backflow` 暂时能挡住成员 `HEAD` 前移，但任何直接调 `validate_backflow(root, task, review_data)` 的调用方在「`record.source.trees` 与 `review_scope.trees` 都存着旧 `base` OID」时会漏报 `bug_backflow_stale`。
     - RFC §2.2 C 说 `staged_paths(root, trees=None)` 在 `len > 1` 时委托 `_support/change_set.py:123` `staged_files(root, trees)`，但后者要求 `list[dict]`（含 `"root"` 键），而 `resolve_backflow_trees` 返回 `list[str]`。RFC §2.2 B 在 `_mode_and_base` 前调 `staged_paths(root, trees=...)` 未写明须传 `[{"root": t} for t in tree_roots]` 或兼容 `Sequence[str | dict]`。
     - §4 验收计划漏了以下关键路径：① **无任务卡直接调 `atlas change` / `atlas bug`（别名入口 `bin/atlas.js:555-568` + `scripts/atlas_change.py:16-17`）**，含省略 `--from` 且仅子仓暂存时自动识别为 `staged`、以及多树 `--decision-file` 签字重跑（覆盖 `atlas_bug.py:555/563/583` 三处快照一致性）；② 已有 `record.json(source.trees=[., web])` 后**无 `--tree` 复跑 `atlas change`**（验 priority 4）及**缺失 `review.json` 时 `finish` 自动补跑**（`_finish_change_backflow` 依赖 priority 4 恢复多树）；③ 多树 `record.json` 场景下误跑 `atlas review --unit U --staged --tree .` 时 `seal_bug_anchor` 传 `anchor_trees=None` 后由 `validate_backflow` 重钉拦下的负例。
   - **建议改法**：`validate_backflow` 只要 `record.source.trees` 存在且未显式传入 `trees`，无论 `review_data` 是否为 `None`，一律重钉 `record.source.trees` 的 root（与 `review_scope.trees` 的差异交由 `source_equivalent` / `validate_review_anchor` 拦截）；明确 `staged_paths` 的 `trees` 形参类型；在 §4 补入上述 3 类端到端/边界断言。

6. **`[Major]` 契约分层定性（「非门类」）与 `shared/closeout.md` 步骤 3 风险定档、以及 `testid.md` 取舍说明未补全**
   - **证据**：
     - RFC 头部「决议记录：不适用（非门类）」总体**基本成立**（未新增门、未将 WARN 升 FAIL；与 `RFC-20261223-04` 同例），但 `validate_record` 的多树键集约束确实扩充了既有校验器判据面，且 `other_increment_doc_excludes` 排除了 `_index.md`（收窄误收而非升格）。建议在头注一句话点明这两处变化性质以坐实「非门类」免决议记录的依据。
     - 本改动触及 `_support/`、`templates/`、`scripts/`、`shared/`，命中 `shared/closeout.md` 步骤 3 的**高风险**与 Always-Human 第 5 条（共享契约变更）及 `shared/global-rules.md` §7 第 4 条（跨项目通用模板/校验/契约变更），且应附触发 (b) 路径交叉检查（`bugs.md` 同根归纳段），RFC 正文未交代该定档与人工确认/可逆性说明。
     - §2.3「最强反方 2」只区分了 `.atlas/spec/structure/tour.md`，未提同样在 `shared/layout.md:42` 被标为「派生视图」的 `.atlas/spec/conventions/testid.md`（也归属 `.atlas/spec/**` 且触发约定/结构校验）。
   - **建议改法**：头注补一句门判据影响边界说明，新增简短「步骤 3 风险定档（高风险 / 一步 revert 说明 / Always-Human）」小节，并在 §2.3 最强反方 2 顺带点明 `testid.md` 同样不排除的理由。

---

### Minor（7）

1. **行号引用错位：`duty-review/QUEUE.md:325` 不存在** — 该文件实为 **321 行**；#153（`RFC-20261229-01`）相关记录在 `duty-review/QUEUE.md:301-306`（`shared/gates.md:69` 也有登记）。另外 `_support/bug_backflow.py:55` 实为 `DIFF_HEADER_RE` 在 **`:56`**（`:55` 是 `PROCESS_ARTIFACT_PREFIXES`）。
2. **`latest_review_dir` 存在反向依赖，须明确懒导入与多卡歧义处置** — `latest_review_dir` 定义于 `_support/workflow_finish.py:495`，而 `_support/workflow_finish.py:29` 顶层 `from _support.bug_backflow import declared_artifacts, validate_backflow`。若在 `_support/bug_backflow.py` 顶层导入会形成循环依赖；在 `scripts/atlas_bug.py` 函数内懒导入则安全。另外 RFC 称「`args.unit` 或 `req_root` 能关联到唯一任务卡」，应明确多命中（如 split 多卡）时返回 `None` 而非任取其一。（已核实：`_support/bug_backflow.py` 导入 `_support/workflow_plan.py::REQUIREMENTS_INDEX_FILE` **无**循环依赖，因 `:28` 已顶层导入 `workflow_plan` 且 `workflow_plan.py:2407` 对 `bug_record` 使用惰性导入。）
3. **`_raw_entries` 的 `object_format` 仅探测父仓 `root`** — `_support/bug_backflow.py:540-543` 在调用 `_raw_entries_trees` 前只对父仓跑一次 `rev-parse --show-object-format`。若父仓 sha1 而子仓 sha256（罕见异构），`--abbrev=40` 会截断子仓 OID；可按树探测或明写同格式假设。
4. **`_diff_text` 的 `head=None` 参数疑似冗余 & 引号边界** — `analyze_impact`（`_support/bug_backflow.py:892`）未向 `_diff_text` 传 `head`；若无消费方可去掉 `head` 形参以保持最小。另外 `_diff_text` 重写 `diff --git "a/{rel}" "b/{rel}"` 时，因 `{rel}` 来自 `--raw -z` 解码而非 `quotepath`，`_support/bug_backflow.py:56` 的 `DIFF_HEADER_RE` 可无损提取非 ASCII/空格路径，但若文件名本身含双引号 `"`，非贪婪 `".*?"` 会截断，建议备注该边界。
5. **`review_anchor` 的 `trees` 为现有未用形参** — `_support/bug_backflow.py:1347-1365` 函数体内未引用 `trees`；不影响功能，仅作核验备案。
6. **措辞与规范自查（`AGENTS.md` / `global-rules.md` §1、§14）** — 未发现具体框架名（§1 通过，仅出现 `.tsx`/`.css` 文件扩展名）；未触发必带 `DEF-` 的后置措辞（`后续再`/`暂时不`/`阶段 2`/`等条件成熟` 零命中），但第 90 行含「后续实测…另案评估（明确不做——不在本案扩面）」，建议改写为更干净的「明确不做」表述防词扫误报；第 57 行「…忽略成员代码不可行——直接报错提示…」略带自问自答过程腔（§14），定稿直接写正向结论即可。
7. **确认保留 `# ATLAS_CHANGE_AUTO_V1` 标记** — `bin/atlas.js:121-124` 的 `hasAutoChangeKernel` 依赖 `atlas_change.py` / `atlas_bug.py` / `bug_backflow.py` / `bug_record.py` 四文件均带该标记，实施改动时不得误删。

---

## 已核无误项简表

| 核验项 | 核验结论与依据 |
|---|---|
| 调用方全量排查（`git grep` 38 处） | `source_snapshot` / `owned_source_snapshot` / `validate_backflow` / `review_anchor` / `validate_review_anchor` / `staged_paths` / `index_worktree_findings` / `_diff_text` / `other_increment_doc_excludes` / `_run_change_backflow` / `_verify_change_backflow` / `_finish_change_backflow` / `seal_bug_anchor` 在 `_support/`、`scripts/`、`validators/` 的引用与 RFC 改动面一致，无漏调方（`atlas_review.py:1020` 为其自有 `_staged_paths`）。 |
| `scripts/atlas_review.py` 不改 | 成立。`:1205-1207` 的 `seal_bug_anchor` 已按 `trees and len(trees) > 1 and source.get("trees")` 透传，`:1361-1366` 共用 `review_scope_core.pin_trees`，`:1762` 已传 `pinned_trees`。 |
| `validators/validate_bug_ledger.py` 兼容性 | 成立。`:15-16` 复用 `validate_record`、`dedupe_findings`、`strict_requirement_fields`，无直读 `source.trees` 逻辑，随 `bug_record.py` 自动生效（但依赖 Major #4 收紧校验）。 |
| `test_bug_record_schema.py` 键集守恒 | 确认。`:17-34` 按 `required == properties == TOP_KEYS` 与 `properties == NESTED_KEYS` 严格判等，RFC 提出的 `_keys(..., optional=...)` + `OPTIONAL_NESTED_KEYS` + 同步更新键集守恒断言是最小改法。 |
| `other_increment_doc_excludes` 排除 `_index.md` | 与契约完全一致：`rings/facts/reference.md:525,548`、`shared/layout.md:38` 明定 `_index.md` 为派生导航视图、非真相源、不作判据输入；`tests/test_atlas_workflow.py:4732` 与 `tests/test_fact_writeback.py:1588` 仅测刷新/写入内容，不依赖其进入 `implementation_files`；`tests/test_bug_backflow.py:511,950` 保留 `.atlas/spec/**` 行为亦不受影响。 |
| `workflow_plan.REQUIREMENTS_INDEX_FILE` 导入 | 无循环依赖（`_support/bug_backflow.py:28` 已顶层导入 `workflow_plan`；`workflow_plan.py:2407` 对 `bug_record` 为函数内惰性导入）。 |
| `scripts/atlas_workflow.py` 关键行号 | `:1427-1429`、`:1472-1504`、`:1743-1755`、`:1822`、`:1842`、`:1959-1980`、`:2749-2751`（`finish` 无 `--tree`）均逐行核实准确。 |
| `global-rules.md` §1 框架名检查 | 全文零具体框架名命中。 |

---

## r2 复评

- **复评结论**：**通过**（r1 的 6 条 Major 与 7 条 Minor 全部准确闭合；r2 新增设计最小、无循环依赖、无编号冲突，§2.4 风险定档与 §5 待拍板点清晰完整，可直接呈维护者拍板。以下仅附 3 条非阻塞实现期 Minor 备忘。）

### 1. r1 Findings 关闭核对表

| r1 编号 | 级别 | r2 处置与核验结论 |
|---|---|---|
| Major #1 | Major | **已关闭**。§2.2 A/B 明确隔离 `staged`（对齐 `review_scope.trees`）与 `range`（仅作回推快照，不进 `validate_scope_trees_shape`/`manifest_digest`/`atlas_review`）；`scripts/atlas_bug.py:511` 限定仅 `mode == "staged"` 传入 `trees=active_trees`；且 `validate_backflow` 在 `:1499` 已先拦非 `staged` 记录，不会串味。 |
| Major #2 | Major | **已关闭**。`atlas_bug.py` 改为先判 `is_solution_node` 再走树解析与 `_mode_and_base`（拒显式非 `.` `--tree`、不读成员声明）；`atlas_workflow.py` 新增 `_is_solution_change_node` 在 `_run_change_backflow` / `_verify_change_backflow` / `_finish_change_backflow` 跳过透传与重钉，前后一致。 |
| Major #3 | Major | **已关闭**。§3 补齐 `proposals/RFC-20261103-04-installer-golden/*.json`（独立第二批提交重录）、`tests/fixtures/platform_collected/*.json`、`tests/platform_skips.json`、`docs/map/cli.md`、`skills/atlas-change/SKILL.md`；新钉号避让 `M480` 预分配 `M481`–`M484`（已 `git grep` 核实 `M481`–`M489` 全仓零占用）；§4 补齐 `sync_artifacts.py` 先对齐再 `--check` 及全部受影响既有测试与 `harness.py --check`。 |
| Major #4 | Major | **已关闭**。`templates/bug/record.schema.json` 与 `_support/bug_record.py` 改为 `minItems: 2`、`trees[0].root == "."`、`hash_source ∈ {index, commit}`、`mode`↔`hash_source`/`base`/`head` 耦合、`solution` 禁 `trees`、`trees`↔`tree` 严格共现，并复用纯标准库 `SCOPE_TREE_ROOT_RE` 与 `scope_tree_for_path`（无循环依赖）；`source_equivalent` `identity()` 补入 `tree`。 |
| Major #5 | Major | **已关闭**。`validate_backflow` 无论 `review_data` 是否为 `None` 均从 `record.source.trees` 重钉并额外校验 `review_scope.trees` 投影相等；`staged_paths` 显式兼容 `str | dict`；§4 补齐无任务卡 `atlas change`/`atlas bug`（含省略 `--from` 与 `--decision-file`）、无 `--tree` 复跑/首跑 `verify`/缺 `review.json` 时 `finish` 自动补跑、以及 `seal_bug_anchor` 拒单树封口多树记录。 |
| Major #6 | Major | **已关闭**。头注补明「非门类」免决议记录依据；新增 §2.4（高风险 / Always-Human 第 5 条 / `global-rules.md` §7 / 一步 revert 说明 / `bugs.md` 触发 (b) 路径交叉对照）；§2.3 最强反方 2 已并列说明 `tour.md`（`refresh_structure.py:2`、`validate_structure.py:591-612` 已核）与 `testid.md`（`shared/layout.md:42` 已核）均不排除。 |
| Minor #1 | Minor | **已关闭**。改为准确引用 `proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md:7,50,64`（已核实对应 #153 / 子案 B / 子案 C）及 `_support/bug_backflow.py:56`。 |
| Minor #2 | Minor | **已关闭**。已写明 `scripts/atlas_bug.py` 函数内懒导入 `_support.workflow_finish.latest_review_dir`，且多拆卡节点返回 `None`。 |
| Minor #3 | Minor | **已关闭**。`_raw_entries_trees` 改逐树探测 `object_format`/`abbrev`；并明写 `review_scope_core.py:143` / `review_policy.py:72` 对 SHA-256 多树 `staged` 经 `ScopeError` 响亮失败（已核 `:143` 准确）。 |
| Minor #4 | Minor | **已关闭**。`_diff_text` 移除未用 `head` 形参；`analyze_impact` 改为直接消费 `_diff_chunks` 元组，并带 `-c core.quotepath=false` 与 `not in_hunk` 头行重写状态机（零 `git grep` 外部调用方受影响，已核 `_diff_text` 全仓仅 `_support/bug_backflow.py:728,892` 两处）。 |
| Minor #5 | Minor | **已关闭**（备案项，无需改码）。 |
| Minor #6 | Minor | **已关闭**。无框架名、无须绑 `DEF-` 的后置措辞，过程腔已收敛为正向陈述。 |
| Minor #7 | Minor | **已关闭**。§2.2 A 明写保留 `# ATLAS_CHANGE_AUTO_V1` 文件标记。 |

### 2. r2 新增设计专项核验

- **`scripts/atlas_review.py` `seal_bug_anchor`（`:1205-1207`）最小守卫**：最小且安全；`BackflowError` 在 `:1764` 已有捕获并走 `typed_failure`。当多树台账遇单树/空 `trees` 时立即抛 `bug_backflow_stale`；若遇缺树的另一多树子集（如 `[., web]` vs `[., web, api]`），则由 `validate_backflow` 重钉并与 `snapshot["trees"]` 对账拦下，两层无缝闭合。
- **`skills/atlas-change/SKILL.md` 一句说明**：最小合理，与 `atlas workflow verify --tree` 同源。
- **循环依赖**：`_support/bug_record.py` 导入 `_support/review_policy.py`（纯标准库，仅 `hashlib`/`json`/`re`/`pathlib`）零循环；`_support/bug_backflow.py` 导入 `_support/workflow_plan.py::REQUIREMENTS_INDEX_FILE` 零循环；`scripts/atlas_bug.py` 函数内懒导入 `latest_review_dir` 避开 `workflow_finish.py:29` 反向导入。
- **范围与调用方核验**：`_diff_text` 仅在 `_support/bug_backflow.py:728,892` 出现；`scripts/atlas_bug.py:344-351,671` 与 `_support/review_scope_core.py:42,84,143` 行号均已核实准确；`M481`–`M484` 与当前全仓 `M480` 上界无冲突。
- **§2.4 / §3 / §4 / §5**：风险定档、可逆性、改动面（含 golden 分批提交与三层联动）、验收矩阵与待拍板点（收敛为 4 条清晰条目）均已齐备，可呈维护者拍板。

### 3. 新增非阻塞 Minor 备忘（实施时顺手遵守即可，不阻断拍板）

1. **`_identifiers` 保持向后兼容可选形参**：`tests/test_bug_backflow.py:1582,1902` 直接调用 `backflow._identifiers(diff_text, added=...)`（`_support/bug_backflow.py:759`）。`analyze_impact` 切到 `_diff_chunks` 后，建议给 `_identifiers` 增加可选参数 `current_file: str | None = None`（传值时直接用，不传时维持原 `DIFF_HEADER_RE` 扫描），避免改动既有直调单测。
2. **`other_increment_doc_excludes` 签名与 symlink 拒吞落点**：`tests/test_bug_backflow.py:1923,1981` 直接以 `(root, node, list[str])` 调用 `other_increment_doc_excludes`。实施「仅 `obj_type == "blob"` 时排除 `_index.md`」时，保持 `other_increment_doc_excludes` 签名不变，在 `owned_source_snapshot`（`:507`）侧对照 `probe` 剔除 `obj_type != "blob"` 的 `_index.md` 即可（已落盘的 `record.json` 含 `validate_record` 约束，其余三处复用点不受影响）。
3. **schema 正则可移植性**：`templates/bug/record.schema.json` 中 `range` 态 `source.trees[].base` 的「非空且不以 `-` 开头」建议用 `^[^-].*$`（配合 `minLength: 1`）而非前瞻 `^(?!-)`，兼容各类 JSON Schema 正则引擎。
