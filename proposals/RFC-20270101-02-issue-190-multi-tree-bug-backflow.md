# RFC-20270101-02 · 多仓变更回推树列表贯通、派生导航排除与逐树核验（#190）

> 草案 r2 · 2027-01-01 · 慢车道方案 · 已合入 [A 路 r1](REVIEW-20270101-02-a-issue-190-multi-tree-bug-backflow.md)（8 Major / 6 Minor）与 [B 路 r1](REVIEW-20270101-02-b-issue-190-multi-tree-bug-backflow.md)（6 Major / 7 Minor）全部 findings，待 A/B r2 复评与维护者拍板。正文行号基线 `ad6093da`（`origin/main`，`v0.7.0-beta.16` 后 M478 提交）。
> 来源：[单一子仓改动的变更回推只采集父仓暂存区 #190](https://github.com/sunwenzhe-git/atlas/issues/190)（OPEN、0 评论、`kind:tool-semantic` / `pipeline-rfc`）。
> 提案作者：@sunwenzhe-git｜影响范围：共享内核（`_support/bug_backflow.py`、`_support/bug_record.py`）、台账 schema（`templates/bug/record.schema.json`）、脚本入口（`scripts/atlas_bug.py`、`scripts/atlas_workflow.py`、`scripts/atlas_review.py`）、装配载荷 golden（`proposals/RFC-20261103-04-installer-golden/*.json`）、平台夹具与地图锚。
> 决议记录：不适用（非门类——不新增门，不把 WARN 升 FAIL；`validate_record` 仅对新增可选多树字段补对称形态约束，`other_increment_doc_excludes` 仅排除非权威派生导航文件以收窄误收，与 `RFC-20261223-04` 同口径）。
> 与既案关系：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md:155` 当时为 `_raw_entries`/`source_snapshot`/`seal_bug_anchor` 加了 `trees` 参数，但留界未接通 `atlas_bug.py` / `atlas_workflow.py`、`_diff_text`、schema 与派生导航排除；与已结 #153（跨卡暂存归属与旧 open 冲突清理，`proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md:7,50,64`）同面不同病。

## 1. 现象与取证

触发形态（issue #190）：父仓登记需求/变更节点，独立嵌套 Git 子仓变更界面与样式，父仓仅改规范与机器生成的导航索引（`<assets_root>/requirements/_index.md`）。独立审查可通过 `--tree . --tree <member>` 读取多树暂存文件，而变更回推只读父仓暂存区——导致仅在子仓的实现被漏采、`<assets_root>/requirements/_index.md` 被当成唯一变更或得到空 `implementation_files`。

源码逐点取证（基线 `ad6093da`）：

| # | 断口 | 证据（`file:line`） | 实际后果 |
|---|---|---|---|
| 1 | `atlas_bug.py` 无 `--tree` 且未向快照/校验传递 `trees` | `scripts/atlas_bug.py:68,495-497,511,555-557,563-565,583-585,644-666` | `_mode_and_base` 只查父仓 `staged_paths(root)`（子仓独改时会误判为 `range` 模式）；4 处 `owned_source_snapshot` 与 1 处 `validate_backflow` 均未传 `trees` |
| 2 | `atlas_workflow.py` 回推与树解析断链 | `scripts/atlas_workflow.py:1427-1429,1472-1504,1743-1755,1822,1833,1842,1959-1980` | `cmd_verify` 已算出 `trees = _resolve_verify_trees(...)`（`:1822`），但 `_verify_change_backflow` 与 `_run_change_backflow` 未透传；`_finish_change_backflow` 未传；`_resolve_verify_trees` 不读 `record.source.trees` |
| 3 | 台账 schema 与运行时键集拒绝 `source.trees` 与 `implementation_files[].tree` | `templates/bug/record.schema.json:143-169`、`_support/bug_record.py:53-54,138-146,483-512` | `source_snapshot` 在传 `trees` 时会写入 `payload["trees"]` 与 `item["tree"]`（`_support/bug_backflow.py:645-646,653-655`），但 `validate_record` 按严格键集（`additionalProperties: false` / `_keys` 判等）直接拒写 |
| 4 | `_diff_text` 与 `index_worktree_findings` 仅针对父仓 `root` 执行 git | `_support/bug_backflow.py:56,684-725,728-738` | 即使写入子仓路径（如 `web/src/App.tsx`），`index_worktree_findings` 在父仓执行 `git rev-parse :web/src/App.tsx` 恒报「无法读取 index blob」；`_diff_text` 在父仓执行 `git diff` 返回空串，且未传 `-c core.quotepath=false` |
| 5 | `validate_backflow` 未重钉 `record.source.trees`，`seal_bug_anchor` 放行单树封口多树台账 | `_support/bug_backflow.py:1511-1519`、`scripts/atlas_review.py:1205-1207` | 无 `review_data` 时直接退化单树并报 `bug_backflow_stale`；有 `review_data` 时信任旧 `review_scope.trees` OID，漏报嵌套仓 `HEAD` 前移；`seal_bug_anchor` 遇多树记录 + 单树 `--tree .` 会置 `anchor_trees=None` 后放行 |
| 6 | 派生导航索引 `<assets_root>/requirements/_index.md` 未排除出实现指纹 | `_support/bug_backflow.py:55,367-372,398-454`、`_support/workflow_plan.py:1369-1476`、`rings/facts/reference.md:525,548` | `rings/facts/reference.md:525` 明定 `_index.md` 为「派生导航视图，非真相源、不作判据输入」，但 `other_increment_doc_excludes` 未排除它；父仓因 `plan` 刷新并暂存 `_index.md` 后会被收入 `implementation_files` 甚至成为唯一文件 |
| 7 | `_raw_entries_trees` 未归一化 `tree["root"]` 且单树仍写 `payload["trees"]` | `_support/bug_backflow.py:310,548-597,653-655` | 未归一化前缀（如 `./web/`、`web//sub`）导致 `nested_map` 失配；`if trees:` 在 `len(trees) == 1` 时也写入 `trees`；`object_format` 仅探测父仓 `root`；`atlas_bug.py:671` 未捕获 `review_scope_core.ScopeError`（不继承 `ValueError`） |

## 2. 决策与取舍

### 2.1 单一目标

让多树（父仓 + 独立嵌套 Git 子仓）下的 `atlas change` / `atlas bug` / `atlas workflow verify` / `atlas workflow finish` / `atlas review` 共享同一套树解析、规范化前缀、逐树快照与逐树核验口径，并排除派生导航 `<assets_root>/requirements/_index.md`（仅 blob，不吞 symlink）；**单树（`["."]`）与旧格式 `record.json` 保持 100% 字节与行为兼容**。

### 2.2 逐项设计

#### A. Schema 与运行时校验（`templates/bug/record.schema.json`、`_support/bug_record.py`）

- `schema_version` 保持 `1`，不迁移旧记录；保留 `# ATLAS_CHANGE_AUTO_V1` 文件标记（`bin/atlas.js:121-124` 强依赖）。
- `source` 新增**可选**键 `trees`（仅多树产出）：
  - 若存在：`minItems: 2`、`trees[0]["root"] == "."`、数组内 `root` 唯一；每项对象 `additionalProperties: false`，必填键 `{"root", "hash_source", "base", "head"}`：
    - `root`：非空字符串，严格满足 `_support/review_policy.py::SCOPE_TREE_ROOT_RE` 且无空段 / `.` / `..` / 空白（`.` 或不含反斜杠与首尾 `/` 的相对子路径）；
    - `hash_source`：枚举 `["index", "commit"]`（不包含回推从不产出的 `"worktree"`），且同一 `source.trees[]` 内全项相等；
    - `base` / `head`：字符串，受 `source.mode` 严格耦合：
      - `source.mode == "staged"` ⇒ `hash_source == "index"`、`head == "INDEX"`、`base` 为 `""`（unborn `HEAD`）或 `OID_RE`（40/64-hex）；**此态与 `review_scope.trees` 逐字段对齐**（投影键 `{root, hash_source, base, head}`）；
      - `source.mode == "range"` ⇒ `hash_source == "commit"`、`base` 非空且不以 `-` 开头、`head == ""`；**隔离声明：`range` 态 `source.trees` 仅作回推快照记录，不进 `review_policy.validate_scope_trees_shape` / `manifest_digest` / `atlas_review`**；
      - `source.mode == "solution"` ⇒ 禁止携带 `source.trees`（schema `allOf` + `validate_record` 双守）。
- `source.implementation_files[]` 新增**可选**键 `tree`（非空字符串），并与 `source.trees` 严格共现（schema `allOf` + `validate_record` 双守）：
  - `source.trees` **存在**时：每项 `tree` **必填**；`path` 须为规范相对路径（无前导 `/`、无尾 `/`、无 `\`、无空段、无 `..`），`path != item["tree"]`，且复用纯标准库 `_support/review_policy.py::scope_tree_for_path(path, source["trees"])`（无循环依赖）断言最长路径段前缀严格等于 `item["tree"]`；
  - `source.trees` **缺省**时：每项禁止携带 `tree`。
- `_support/bug_record.py`：`_keys` 增 `optional: set[str] | None = None`（必填缺失或出现必填∪可选之外的未知键均报错）；增 `OPTIONAL_NESTED_KEYS`；`tests/test_bug_record_schema.py` 键集守恒同步断言 `schema.required == NESTED_KEYS[k]` 与 `schema.properties == NESTED_KEYS[k] | OPTIONAL_NESTED_KEYS.get(k, set())`，并校验 `source.trees[]` 子对象键集。
- `validators/validate_bug_ledger.py:15-16` 复用 `validate_record`，自动继承全部新约束。

#### B. 共享树解析、固定、错误转译与 `solution` 时序（`_support/bug_backflow.py`、`scripts/atlas_bug.py`、`scripts/atlas_workflow.py`、`scripts/atlas_review.py`）

- **树根规范化校验 helper**：复用 `scope_core.normalize_tree_root` 后，强制检查 `_support/review_policy.py::SCOPE_TREE_ROOT_RE` 与无空段 / `.` / `..` / 空白（修复 `review_scope_core.py:84` 放过 `"web//sub"` 的口子），并拒绝含反斜杠的原始非法输入。
- **`ScopeError` 统一转译**（`review_scope_core.py:42` 不继承 `ValueError`）：在 `resolve_backflow_trees`、`pin_backflow_trees`、`_raw_entries_trees`、`index_worktree_findings`、`_diff_chunks` / `_diff_text` 的 `scope_core` 调用边界统一 `except scope_core.ScopeError as exc: raise BackflowError(str(exc), cause=...) from exc`：
  - 现场树声明/目录/git 解析类错误 ⇒ `cause="environment"`（exit 2，与 `scripts/atlas_workflow.py:1824` 对齐）；
  - 台账损坏或路径归属越界（如 `split_tree_path` 失配）⇒ `cause="bug_backflow_invalid"`（exit 1）。
- **`resolve_backflow_trees(root, explicit=None, *, prior_scope=None, record=None, paths=None) -> list[str]`**：
  - 委托 `review_scope_core.resolve_review_trees`，优先级为：
    1. 显式 `--tree`（`[.] ∪ 规范化显式树`；显式 `--tree .` 必须压过一切下级回退，包括 `record.source.trees`）；
    2. `atlas.solution.yaml` 成员声明（仅非 `solution` 节点场景）；
    3. `prior_scope`（最新 `review.json` 的 `review_scope.trees`）；
    4. `record["source"]["trees"]` 中记录的规范化树根（防未带 `--tree` 复跑 `atlas change` / 首跑 `verify` / `finish` 自动补跑时退回单树）；
    5. `["."]`。
- **`pin_backflow_trees(root, tree_roots, *, mode, base) -> list[dict] | None`**：
  - 先对 `tree_roots` 归一化、强校验（拒空段/`..`/`\`）、去重并强制 `"."` 置首位；仅当归一化结果 `== ["."]` 时返回 `None`（绝不用 `len(tree_roots) <= 1` 判单树，防丢弃单元素非 `.` 树 `["web"]`）。
  - `mode == "staged"`：委托 `review_scope_core.pin_trees(root, normalized, base="HEAD", head="INDEX", hash_source="index")`，与 `scripts/atlas_review.py:1362-1366` 产出逐字段一致。**已知边界**：`review_scope_core.py:143` 与 `review_policy.py:72` 目前限定 40-hex SHA-1 commit OID；多树 `staged` 在 SHA-256 仓上会经 `ScopeError` 响亮失败（`BackflowError` exit 2，不静默截断）。本案不扩改 `review_policy.py` 的全仓 v2 manifest OID 规则。
  - `mode == "range"`：校验 `base` 非空且不以 `-` 开头，调用 `review_scope_core.validate_scope_trees(root, [{"root": r, "hash_source": "commit"} for r in normalized])`，返回 `[{"root": r, "hash_source": "commit", "base": base, "head": ""} for r in normalized]`。
- **`validate_backflow` 统一重钉口径**：
  - 仅在 `record["source"]["mode"] == "staged"` 下处理 `trees`。
  - 只要 `trees is None` 且 `record["source"].get("trees")` 存在（**无论 `review_data` 是否为 `None`**），均从 `record["source"]["trees"]` 提取规范化树根并经 `pin_backflow_trees(..., mode="staged", base=None)` 重钉；若同时收到 `review_data` 且其含 v2 `review_scope.trees`，额外校验 `review_scope.trees` 投影 `{root, hash_source, base, head}` 与重钉结果逐项相等（不等即 `bug_backflow_stale`）。由此直接封堵子仓 `HEAD` 前移（即便无关文件提交未改暂存 blob OID）与陈旧 `review_scope.trees`。
- **`scripts/atlas_review.py:1205-1207` `seal_bug_anchor` 最小守卫**：
  - 若 `record["source"].get("trees")` 为多树而传入的 `trees` 为空或仅 `["."]`，立即抛 `BackflowError("多树变更/缺陷台账不得用单树审查封口；请传与 record.source.trees 一致的 --tree", cause="bug_backflow_stale")`（不在 `review.json` 封出半残单树锚）。其余路径保持不变。
- **`scripts/atlas_bug.py` 时序与改动**：
  - CLI 增加 `--tree`（`action="append"`, `default=None`）。
  - 在 `resolve_backflow_trees` 与 `_mode_and_base` **之前**判定 `is_solution_node = is_federated_solution_root(root) and req_root.parent.name in INCREMENT_CONTAINERS`：
    - 为真时：若用户显式传了含非 `.` 成员的 `--tree`，立即抛 `BackflowError("solution 方案层回推只核对父仓方案层文档，请勿传成员 --tree", cause="bug_backflow_invalid")`；否则跳过 `atlas.solution.yaml` 成员探测，固定 `tree_roots = ["."]`、`active_trees = None`，再调 `_mode_and_base(root, args.from_)`（仅检查父仓暂存，防成员仓代码把 `solution` 模式从 `range` 误翻成 `staged`）。
    - 为假时：收集 `prior_scope`（函数内懒导入 `_support.workflow_finish.latest_review_dir`，防循环依赖；先用 `atlas_bug.py:344-351` 的 `inherited_task`，否则仅在活跃+归档任务卡中 `requirement_root` **唯一命中 1 张卡**时读取，多拆卡节点返回 `None`），调用 `resolve_backflow_trees(root, args.tree, prior_scope=prior_scope, record=record)` 得 `tree_roots`；
      - 当 `args.from_` 为空时，调 `staged_paths(root, trees=[{"root": r} for r in tree_roots])` 判定是否走 `staged` 模式（修复「仅子仓暂存误判 `range`」；注：`default_base(root)` 回退仍只探测父仓分支名，子仓默认分支不同时由 git 响亮报错）；
      - 计算 `active_trees = pin_backflow_trees(root, tree_roots, mode=mode, base=base)`，传入 4 处 `owned_source_snapshot`（`:495,555,563,583`）；
      - `:511` 的 `fresh = validate_backflow(...)` **仅在 `mode == "staged"` 时**传 `trees=active_trees`（`mode == "range"` 时传 `trees=None`，防把 `commit`/区间串 `active_trees` 误喂给 `staged` 校验）。
  - `source_equivalent`（`_support/bug_backflow.py:531-537`）的 `identity()` 补充 `str(item.get("tree", ""))`（单树双方均无该键，向后兼容）。
- **`scripts/atlas_workflow.py` 改动**：
  - `_resolve_verify_trees`（`:1743-1755`）：新增可选 `record_trees: list[dict] | None = None`（或由 `cmd_verify` / `_finish_change_backflow` 读取任务关联 `req_root/record.json` 的 `source.trees` 作为 `prior_scope` 末尾回退——仅在无显式 `--tree`、无 `atlas.solution.yaml`、无最新 `review.json` 时生效；显式 `--tree .` 必压过它），解决首跑 `verify` 在 `:1833` 误报 `staged_empty` 或漏传 `--tree` 的断口。
  - `_is_solution_change_node(root, task)`：判定 `is_federated_solution_root(root)` 且 `req_root.parent.name in INCREMENT_CONTAINERS`；为真时 `_run_change_backflow` / `_verify_change_backflow` / `_finish_change_backflow` 均跳过 `--tree` 透传与 `pin_backflow_trees`（传 `None`），避免与 `atlas_bug.py` 的 `solution` 拒参规则自我冲突。
  - 非 `solution` 节点：`_run_change_backflow(root, task, *, trees=None)` 在 `trees` 非空时**一律逐项透传 `--tree <t>`（含 `["."]`）**，与 `build_verify_review_cmd`（`:1528`）同源，保证显式 `--tree .` 不被子进程回退 `record.source.trees` 推翻；`_verify_change_backflow`（`:1472-1504`）与 `_finish_change_backflow`（`:1959-1980`）向 `validate_backflow` 传入 `pin_backflow_trees(root, trees, mode="staged", base=None)`（单树为 `None`）。

#### C. 逐树快照、逐树 diff 与逐树 index/worktree 校验（`_support/bug_backflow.py`）

- `_raw_entries` / `_raw_entries_trees`：
  - `range` 模式拒绝前导 `-` 的 `diff_base`（防 Git 选项注入，覆盖父仓与子仓）；
  - `_raw_entries_trees` 入口调用 `scope_core.validate_scope_trees(root, trees)`，按强规范化 `tr` 构造 `nested_map` 与 `path` 前缀；逐树探测 `object_format` 与 `abbrev`（避免异构 SHA-1/SHA-256 混用时截断）。
- `source_snapshot`：`:653` 改为 `if trees and len(trees) > 1:` 才写入 `payload["trees"]` 与 `item["tree"]`，并将 `base`/`head` 的 `None` 归一为 `""`。
- `staged_paths(root, trees: Sequence[str | dict] | None = None)`：若传入 `trees`，兼容 `str`（转 `{"root": s}`）与 `dict`，多树时委托 `change_set.staged_files(root, specs)`（过滤 gitlink `160000` 与嵌套树前缀）。`validate_backflow` 核验 `required_staged_paths` 时固定调用 `staged_paths(root)`（防子仓同名路径遮蔽父仓产物）。
- `index_worktree_findings(root, source, artifact_paths)`：
  - 若 `source.get("trees")` 为多树列表：入口调 `scope_core.validate_scope_trees(root, trees)`；每条 `implementation_files` 项校验 `tree_rel` 无 `..` / `\` / 绝对前缀 / 空段、`split_tree_path` 与 `item.get("tree")`（若存在）一致、`(tree_root / tree_rel).resolve().is_relative_to(tree_root.resolve())`（含删除项父目录不经 symlink 逃逸），在 `tree_root` 上执行 `_index_worktree_state(tree_root, tree_rel)` 与回退 `git show :<tree_rel>`。
  - `artifact_paths` 循环维持在父仓 `root` 上核验。
- **`_diff_chunks` 与 `_diff_text`**：
  - 新增内部结构化 helper `_diff_chunks(root, mode, base, implementation_paths, *, trees=None) -> list[tuple[str, str]]`：逐文件执行 `git -c core.quotepath=false diff ...`（多树时先经 `validate_scope_trees` 与 `tree_rel` 安全校验，在 `tree_root` 执行，`range` 校验 `diff_base` 不以 `-` 开头），直接返回 `(root_rel, file_diff_text)` 元组列表。
  - `analyze_impact` 直接消费 `_diff_chunks` 的 `(root_rel, file_diff)`，**不再从拼串后的 `diff --git` 头行反解文件路径**——根除含 `"`、`b/`、尾 `"`、`\n` 或 `core.quotepath` 路径的误解析与后缀误判。
  - `_diff_text(root, mode, base, implementation_paths, *, trees=None)`（移除无消费者的 `head` 形参）保留字符串接口兼容：基于 `_diff_chunks` 组装，且仅在 `not in_hunk`（遇 `@@ ` / `Binary files ` / `GIT binary patch` 置 `True`）时重写 `diff --git `、`--- a/`/`--- "a/`、`+++ b/`/`+++ "b/`（保留 `/dev/null` 不动），避免误改 `-U0` 下以 `--- ` / `+++ ` 开头的 hunk 内容行。

#### D. 排除派生导航文件（`_support/bug_backflow.py`）

- 在 `other_increment_doc_excludes(root, req_root, paths)` 中追加精确路径 `<assets_root>/requirements/_index.md`（由 `load_layout(root_res).assets_root` 与 `_support/workflow_plan.py::REQUIREMENTS_INDEX_FILE` 派生，无循环依赖，不硬编码 `product/`）。
- **symlink 防吞守卫**：`owned_source_snapshot`（`:507`）排除集先于 `source_snapshot` 的非 blob 拒绝执行；对 `<assets_root>/requirements/_index.md`，仅当 `probe` 条目 `obj_type == "blob"`（普通文件或普通删除）时纳入排除集，若被恶意替换为 symlink/gitlink/类型变更（`obj_type != "blob"`）仍按 `bug_backflow_unsupported_object_type` 拒绝。
- 四处复用点（`owned_source_snapshot`、`atlas_bug.py:_same_source`、`validate_review_anchor`、`validate_backflow`）同源生效：新记录不收入 `_index.md`，旧记录曾收入 `_index.md` 则通过 `structural_excluded` 等价放行；不排除 `product/facts/**`、其它 base `work/**` 与 `.atlas/spec/**`。
- `mode == "solution"` 保持现有逻辑不变（本案不扩面调整联邦方案仓允许文档面）。

### 2.3 最强反方与证伪条件

- **最强反方 1**：用户首跑忘了传 `--tree` 时回推依然看不到未声明的嵌套子仓，为何不自动扫描所有嵌套 `.git`？
  - **驳回理由**：自动扫全盘 `.git` 会把测试夹具、缓存、临时克隆、未声明第三方子仓误卷进实现指纹与审查范围，破坏「显式声明树集」边界（与 `RFC-20261223-04` §2.4 同源）。通过 `verify --tree`、已存 `review.json` 与 `record.source.trees`，只需首跑显式声明一次。
- **最强反方 2**：为何不把同为派生视图的 `.atlas/spec/structure/tour.md`（`refresh_structure.py:2`）与 `.atlas/spec/conventions/testid.md`（`shared/layout.md:42`）一并排除？
  - **取舍说明**：`rings/facts/reference.md:525` 明定 `requirements/_index.md` 为「派生导航视图，非真相源、不作判据输入」，而 `tour.md` 与 `testid.md` 属 `.atlas/spec/**` 指针/约定层（`tour.md` 含手工保留区且作 `**` 兜底规范，`validate_structure.py:591-612` 校验其预算与 `paths:`；既有测试 `tests/test_bug_backflow.py:511,950` 验证 `.atlas/spec/structure/domains/demo.md` 的 `spec` 分类）。本案明确不做对 `tour.md` / `testid.md` 的排除扩面。
- **证伪条件**：
  1. 任一现有单树测试因本改动出现行为或哈希漂移；
  2. 「父仓只改 `_index.md` + 规范，子仓改 `.tsx`/`.css`」在多树全链路中漏采子仓文件、收入 `_index.md`、在子仓 `HEAD` 前移或 `review_scope.trees` 陈旧时仍返回 PASS、或用单树 `--tree .` 放行多树 `seal_bug_anchor`；
  3. 旧单树 `record.json` 或曾含 `_index.md` 的旧 `record.json` 无法通过 `validate_record` / `validate_backflow` / `validate_review_anchor`。

### 2.4 变更风险定档与可逆性（`shared/closeout.md` 步骤 3 / `global-rules.md` §7）

- **风险档位**：**高风险**（命中 Always-Human 第 5 条：核心共享内核/模板/校验脚本演进；`global-rules.md` §7 第 4 条：跨项目通用模板/校验脚本/契约变更）。
- **人工确认与可逆性**：落刀前须维护者明确拍板；新字段全部可选且 `schema_version` 仍为 `1`，可一步 `git revert` 撤销本批代码与 golden 提交（仅已写出的多树 `record.json` 须在重装旧版前用原版兼容路径重推或前向修复）。
- **触发 (b) 路径交叉对照**（`duty-review/bugs.md`「工作流 / 审查 / 回推 / 写回」同根归纳）：
  - ① 同一判据多处计算 ⇒ `resolve_backflow_trees` / `pin_backflow_trees` / `other_increment_doc_excludes` / `_diff_chunks` 单源复用，逐项比对 `atlas_bug`、`validate_backflow`、`validate_review_anchor`、`atlas_review`；
  - ② 分步完成中途失败 ⇒ `_index.md` symlink 拒吞、`ScopeError` 转译防 traceback、`seal_bug_anchor` 拒封单树锚；
  - ③ 区分显式声明与举例 ⇒ 树列表只认显式 `--tree` / `atlas.solution.yaml` / `review.json` / `record.source.trees`，不自动猜嵌套 `.git`。

## 3. 改动面清单与兼容性影响

| 文件 | 改动摘要 |
|---|---|
| `templates/bug/record.schema.json` | `source` 增可选 `trees`（`minItems: 2`，`hash_source ∈ {index, commit}`）；`source.implementation_files[]` 增可选 `tree`；`allOf` 守 `solution` 禁 `trees` 及 `trees`↔`tree` 共现；`schema_version` 仍为 `1` |
| `_support/bug_record.py` | `_keys` 增 `optional` 参数；增 `OPTIONAL_NESTED_KEYS`；`validate_record` 严校 `trees[0].root == "."`、根唯一/格式、`mode`↔`hash_source`/`base`/`head` 耦合、`path` 格式、`path != tree` 及 `scope_tree_for_path` 最长前缀匹配 |
| `_support/bug_backflow.py` | 增 `resolve_backflow_trees` / `pin_backflow_trees` / `_diff_chunks`；`ScopeError` 转译；`_raw_entries` 拒前导 `-`；`_raw_entries_trees` 调 `validate_scope_trees` + 强规范化 + 逐树 `abbrev`；`source_snapshot` 仅 `len > 1` 写 `trees`/`tree`；`source_equivalent` 含 `tree`；`staged_paths` 兼容 `str | dict`；`index_worktree_findings` 逐树 + 防逃逸/中间 symlink；`_diff_text` 去掉未用 `head` 并基于状态机重写头行；`validate_backflow` 无论有无 `review_data` 均重钉并比对 `review_scope.trees`；`other_increment_doc_excludes` 排除 `_index.md`（仅 `blob`） |
| `scripts/atlas_bug.py` | 增 `--tree`；先判 `solution`（拒非 `.` `--tree`）再解析树与 `_mode_and_base`；懒导入 `latest_review_dir`（多卡返回 `None`）；4 处 `owned_source_snapshot` 统一传 `active_trees`；`:511` 仅 `mode == "staged"` 传 `trees=active_trees` |
| `scripts/atlas_workflow.py` | `_is_solution_change_node` 跳过透传；`_resolve_verify_trees` 末尾支持回退 `record.source.trees`（显式 `--tree .` 压过）；`_run_change_backflow` 非空一律透传 `--tree`；`_verify_change_backflow` 与 `_finish_change_backflow` 传重钉树 |
| `scripts/atlas_review.py` | `seal_bug_anchor`（`:1205-1207`）：多树 `record.source.trees` 遇单树/空 `trees` 立即抛 `bug_backflow_stale` |
| `skills/atlas-change/SKILL.md` | 增补 1 句多树 `--tree` 入口说明（与 `atlas workflow verify --tree` 同源） |
| `tests/test_bug_record_schema.py` | 键集守恒兼容 `OPTIONAL_NESTED_KEYS`；补 `source.trees` / `tree` 合法与非法用例（含 `solution`、`minItems`、`hash_source`、`path==tree`、错误前缀） |
| `tests/test_bug_backflow.py` | 补多树快照/diff/index 校验、特殊路径（`core.quotepath`、`" b/`、`--- ` 内容行）、`_index.md` 排除与 symlink 拒吞、旧记录兼容、单树字节不变、`range` 隔离与前导 `-` 拒绝、SHA-256 仓响亮失败、子仓 `HEAD` 前移（含直调 `validate_backflow(..., review_data)`）判 stale、仅子仓暂存自动判 `staged`、无任务卡 `atlas change` / `atlas bug` 及 `--decision-file`、无 `--tree` 复跑恢复 `record.source.trees`、变异钉 `M481`–`M484` |
| `tests/test_bug_workflow_integration.py` | 补端到端多树用例：首跑 `verify` 无 `--tree` 回退 `record.source.trees`；显式 `--tree .` 不被推翻；缺失 `review.json` 时 `finish` 自动补跑；父仓只改 `_index.md`+规范、子仓改 `.tsx`/`.css` 全链路通过；`seal_bug_anchor` 拒单树封口多树记录；`solution` 节点不透传成员 `--tree` |
| `tests/fixtures/platform_collected/*.json`、`tests/platform_skips.json`、`docs/map/cli.md`、`shared/gates.md`、`CHANGELOG.md` | `sync_artifacts.py` 对齐三层联动（节点数、地图行数锚、`M481`–`M484` 门册登记、`[Unreleased]` 一行） |
| `proposals/RFC-20261103-04-installer-golden/*.json` | 落实现提交后，在该提交的干净临时 worktree 按 `atlas-issue-fix` §4 用 `harness.py --record` 单独第二批提交重录 |

- **兼容性**：
  - 旧 `record.json`（无 `source.trees` / `tree`）：完全合法，单树 `source.sha256` 与 `review_anchor` 字节零变化。
  - 旧 `record.json`（曾误收 `_index.md`）：经 `other_increment_doc_excludes` 走 `structural_excluded` 等价放行，不强迫重签。
  - 旧装配副本：新版多树 `record.json` 含 `source.trees` 与 `implementation_files[].tree`，旧副本 `validate_record` 会因严格键集拒读；升级须跑 `install.py --update`。

## 4. 验收断言与验证计划

1. **先红测试（Red First）**（新变异钉号预分配 **`M481`–`M484`**，避让当前已占 `M480`）：
   - `M481`：`atlas_bug.py` 传 `trees` + `staged_paths` 多树探测（摘除 ⇒ 仅子仓改动漏采/误判 `range` 红）；
   - `M482`：`other_increment_doc_excludes` 排除 `_index.md` 且仅排除 `blob`（摘除 ⇒ 派生导航污染红；去 `blob` 判断 ⇒ symlink 被吞红）；
   - `M483`：`index_worktree_findings` + `_diff_chunks` 多树分派及防逃逸/中间 symlink（摘除 ⇒ 子仓 blob 不可读/空 diff/逃逸漏拦红）；
   - `M484`：`validate_backflow` 无论有无 `review_data` 均重钉 `record.source.trees` + `seal_bug_anchor` 拒单树封口多树记录（摘除 ⇒ 嵌套 `HEAD` 前移漏报或单树封口放行红）。
2. **覆盖路径**：
   - 无任务卡直调 `atlas change` 与 `atlas bug`（别名入口 `bin/atlas.js:555-568`），含省略 `--from` 仅子仓暂存自动识别 `staged`、以及多树 `--decision-file` 签字重跑（验 `atlas_bug.py:555,563,583` 三处基线一致）；
   - 已有 `record.json(source.trees=[., web])` 后无 `--tree` 复跑 `atlas change`、首跑无 `--tree` 的 `atlas workflow verify`、缺 `review.json` 时的 `finish` 自动补跑；
   - `atlas workflow verify --unit U --tree .` 显式收窄覆盖 `record.source.trees`；`seal_bug_anchor` 拒绝单树封口多树记录；
   - `mode == "solution"` 显式非 `.` `--tree` 报错、`atlas_workflow.py` 对 `solution` 节点不透传成员 `--tree`；
   - `mode == "range"` 区间串与 `staged` 互不串味（`atlas_bug.py:511` 不把 `range` trees 传给 `validate_backflow`）。
3. **联动对齐与回归**：
   - 先跑 `uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py`，再 `--check`；
   - 定向回归（含 B 路点名的既有调用方测试）：
     `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_bug_record_schema.py tests/test_bug_backflow.py tests/test_bug_workflow_integration.py tests/test_multi_repo_review_scope.py tests/test_validate_bug_ledger.py tests/test_windows_portability.py tests/test_requirement_only_mode.py tests/test_solution_requirement_create.py tests/test_atlas_review.py tests/test_atlas_workflow.py tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q`
   - 装配面：`python3 scripts/atlas_check.py --fast`、`python3 tests/test_install_selfcheck.py`、空目录探针；
   - 安装器 golden：独立提交重录后跑 `harness.py --check` 与 `tests/test_installer_golden.py`；
   - 全量：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q`。

## 5. 待拍板点（已收敛）

1. **派生导航范围**：仅排除 `rings/facts/reference.md:525` 明定为派生非权威视图的 `<assets_root>/requirements/_index.md`（且仅 `obj_type == "blob"`），不排除 `.atlas/spec/structure/tour.md` 与 `.atlas/spec/conventions/testid.md`（明确不做）。
2. **`solution` 模式显式传非 `.` `--tree`**：响亮报错（不静默丢参数），且 `atlas_workflow.py` 对 `solution` 节点不透传成员 `--tree`。
3. **SHA-256 多树 `staged`**：维持 `review_scope_core.pin_trees` / `review_policy.SCOPE_TREE_OID_RE` 的 40-hex 约束并响亮失败，本案不扩改 `review_policy.py`。
4. **拍板门**：确认以上三点后，在 `/private/tmp/atlas-issue-190-wt`（分支 `fix/issue-190-bug-backflow-trees`）按本 RFC 落刀实现与验证。
