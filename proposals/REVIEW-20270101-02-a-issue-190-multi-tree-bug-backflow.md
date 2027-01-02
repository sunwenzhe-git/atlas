# REVIEW-20270101-02-a · RFC-20270101-02 A 路独立评审（r1）

> 评审对象：`/private/tmp/atlas-issue-190-wt/proposals/RFC-20270101-02-issue-190-multi-tree-bug-backflow.md`（基线 `ad6093da`）  
> 评审维度：A 路（正确性 / 不变式 / 边界 / 安全性）· 只读 fresh context，未修改任何文件。

## 结论：**修后通过**

问题定位与总体方案方向成立（统一树解析、仅多树落盘 `source.trees`/`tree`、逐树核验、仅排除 `<assets_root>/requirements/_index.md` 而不排除 `.atlas/spec/structure/tour.md` 均合理），但正文设计存在 **8 条 `Major`**（未捕获 `ScopeError`、workflow↔bug 树透传分裂、`solution` 模式时序、schema/运行时不变式漏洞、SHA-256 仓断口、路径穿越/中间目录 symlink 风险、`_diff_text`/`DIFF_HEADER_RE` 边界失效、直调 `validate_backflow(..., review_data)` 漏报 `HEAD` 前移与 `seal_bug_anchor` 提前放行）和 **6 条 `Minor`**（含 1 处越界行号取证错误）。须修订 RFC 补齐上述契约与边界后再落刀。

---

## Findings

### A-M1 · Major · `atlas_bug.py` 未捕获 `review_scope_core.ScopeError`，且 `pin_backflow_trees` 会静默丢弃单元素非 `.` 树

- **证据**：
  - `_support/review_scope_core.py:42`：`class ScopeError(Exception):`（不继承 `ValueError`）。
  - `scripts/atlas_bug.py:671`：`except (BackflowError, PlanError, LayoutError, OSError, ValueError) as exc:`（未捕获 `ScopeError`）。
  - RFC §2.2-B：`pin_backflow_trees` 写「若 `len(tree_roots) <= 1`（仅 `["."]`）返回 `None`」。
- **推理/复现链**：
  1. `resolve_backflow_trees` / `pin_backflow_trees` / `split_tree_path` / `validate_scope_trees` 在以下任一场景都会抛 `ScopeError`：坏 `atlas.solution.yaml`、引用了缺失成员、symlink 树根、非 git 仓根、非法 `--tree`、路径不属于任何声明树。若 RFC 未明文规定统一捕获并转译为 `BackflowError`，`atlas_bug.py` 会直接抛出未处理 traceback，破坏 `--json` 输出与退出码契约。
  2. 若直接调用 `pin_backflow_trees(root, ["web"], mode="staged", base=None)`，`len(tree_roots) == 1` 会返回 `None`，静默退回单树父仓 `"."`，而非补齐 `"."` 为 `[".", "web"]` 或报错。
- **建议改法**：
  1. 在 `resolve_backflow_trees`、`pin_backflow_trees`、`_raw_entries_trees`、`index_worktree_findings`、`_diff_text` 的 `scope_core` 调用边界统一 `except scope_core.ScopeError as exc: raise BackflowError(str(exc), cause=...) from exc`（`cause` 归属见 A-m5）。
  2. `pin_backflow_trees` 先归一化去重并强制含 `"."`（仅当归一化结果 `== ["."]` 才返回 `None`），不得用 `len(tree_roots) <= 1` 判单树。

### A-M2 · Major · `atlas_workflow.py` 与 `atlas_bug.py` 树解析/透传断裂（首跑 `verify` 失配 + 显式 `--tree .` 被覆盖）

- **证据**：
  - `scripts/atlas_workflow.py:1743`（`_resolve_verify_trees`）：仅读 `--tree` ＞ `atlas.solution.yaml` ＞ 最新 `review.json` ＞ `["."]`，**不读** `record.source.trees`。
  - `scripts/atlas_workflow.py:1822,1833,1842`：`cmd_verify` 在 `:1833` 先用 `trees` 检查 `_has_staged_changes(root, trees)`，通过后才调 `_verify_change_backflow`。
  - `scripts/atlas_workflow.py:1517,1528`：`build_verify_review_cmd` 对 `trees` 中每一项都显式传 `--tree <tree>`（含单树 `--tree .`）。
  - RFC §2.2-B：`_run_change_backflow` 写「当 `trees` 含 `len > 1` 时透传 `--tree <t>`」。
- **推理/复现链**：
  - **场景 A（首跑 `verify`）**：用户先执行 `atlas change run --from staged --tree . --tree web` 生成多树 `record.json`，尚无 `review.json`，随后不带 `--tree` 运行 `atlas workflow verify --unit U`。`_resolve_verify_trees` 返回 `["."]`：
    - 若仅子仓 `web/` 有暂存改动，`cmd_verify:1833` 直接因 `staged_empty` 暂停，走不到 `_verify_change_backflow`；
    - 若父仓同时暂存了 `_index.md` 或规范，则 `atlas_change.py` 兜底读取 `record.source.trees`（`[".", "web"]`），`_verify_change_backflow` 传 `trees=None` 也因重钉 `record.source.trees` 而通过，但 `cmd_verify` 随后以 `--tree .` 调 `atlas_review.py`（漏审 `web/`），且 `seal_bug_anchor`（`scripts/atlas_review.py:1205-1207`）也放行，直至 `finish` 才以 `实现文件未进入实审集：web/...` 失败。
  - **场景 B（显式收窄 `--tree .`）**：既有 `record.json` 含 `source.trees=[".","web"]`，用户显式执行 `atlas workflow verify --unit U --tree .`。因 `len(trees) == 1`，`_run_change_backflow` 丢弃 `--tree .`，子进程 `atlas_change.py` 收不到 `--tree` 后回落到 `record.source.trees`，**静默推翻用户显式 `--tree .`**，与 `build_verify_review_cmd`（始终透传 `--tree .`）口径分裂。
- **建议改法**：
  1. `_run_change_backflow` 在 `trees` 非 `None` 且非空时**一律**逐项透传 `--tree <t>`（含 `trees == ["."]`），与 `build_verify_review_cmd` 同源。
  2. `_resolve_verify_trees`（或 `cmd_verify`/`_finish_change_backflow` 传入 `prior_scope`）在无显式 `--tree`、无 `atlas.solution.yaml`、无 `review.json` 时，同步支持回退 `record.source.trees`（但注意：若用户已显式传 `--tree .` 则必须以显式值覆盖，不回退）。

### A-M3 · Major · `atlas_bug.py` 中 `mode == "solution"` 判定时序错误

- **证据**：
  - `scripts/atlas_bug.py:488`：`if is_federated_solution_root(root) and req_root.parent.name in INCREMENT_CONTAINERS:` 位于 `_mode_and_base(root, args.from_)`（`:487`）之后。
  - `_support/review_scope_core.py:287`：`resolve_review_trees` 只要看到 `atlas.solution.yaml` 就会枚举并探测成员树（若成员缺席且被 `paths` 引用直接抛 `ScopeError`）。
  - RFC §2.2-B：要求「解析 `tree_roots` 后、判定 `_mode_and_base` 前」调用 `staged_paths(root, trees=...)`。
- **推理/复现链**：
  1. 若在判定 `is_federated_solution_root(root) and req_root.parent.name in INCREMENT_CONTAINERS` **之前**调用 `resolve_backflow_trees`，缺失/损坏/未初始化的成员仓会不必要地阻断仅核对父仓方案层文档的 `solution` 回推。
  2. 若先调用多树 `staged_paths(root, trees=...)`，当 `args.from_` 为空且父仓无暂存、仅成员仓有暂存代码时，`_mode_and_base` 会被误翻为 `("staged", None)`，进而把 `mode="solution"` 静默从 `range` 语义改写成 `base="HEAD", head="WORKTREE"`。
- **建议改法**：在 `atlas_bug.py` 中把 `is_solution_node = is_federated_solution_root(root) and req_root.parent.name in INCREMENT_CONTAINERS` 提前到 `resolve_backflow_trees` 与 `_mode_and_base` 之前：若为 `solution` 节点，先拒止显式非 `.` `--tree`，固定 `tree_roots = ["."]`、`active_trees = None`，再调 `_mode_and_base(root, args.from_)`（仅检查父仓暂存）。

### A-M4 · Major · `source.trees` 与 `implementation_files[].tree` 的 schema/运行时不变式存在多处漏洞

- **证据**：
  - `templates/bug/record.schema.json:143-169`、`_support/bug_record.py:53-54,138-146,483-512`、`_support/review_policy.py:72-73,87,130,153`、`_support/review_scope_core.py:84`。
  - RFC §2.2-A：`source.trees` `minItems: 1`；`base`/`head` 仅限「字符串（允许 `""`）」；「`source.trees` 存在时，每项 `tree` **若存在**须属于 `{t["root"] for t in source["trees"]}`」。
- **具体漏洞**：
  1. **单树与多树语义自相矛盾**：schema 允许 `len(source.trees) == 1`（如 `[{"root": ".", ...}]` 或甚至 `[{"root": "web", ...}]` 缺 `"."`！），而 `validate_backflow`/`pin_backflow_trees` 对单树不写 `trees`、且未要求 `trees[0]["root"] == "."`（对齐 `review_policy.py:173`）和 `len(trees) >= 2`。伪造的 `source.trees = [{"root": "web", ...}]` 可过 schema 与 `validate_record`。
  2. **允许半残记录**：`implementation_files[].tree` 写「**若存在**」而非「必填」，允许 `source.trees` 存在时部分条目带 `tree`、部分缺 `tree`；且 `validate_record` **未校验** `item["tree"] == scope_tree_for_path(item["path"], source["trees"])`（也未拒绝 `path == tree` 或 `path` 含 `..` / `\` / 绝对前缀 / 空段），仅把一致性校验延迟到 `index_worktree_findings`，导致 `validate_bug_ledger.py` 与 `atlas bug show` 放过错归属记录。
  3. **缺 `mode`↔`hash_source` 耦合与 `base`/`head` 格式约束**：
     - 未要求 `source.trees[]` 内所有项 `hash_source` 一致；
     - 未约束 `source.mode == "staged"` ⇒ `hash_source == "index"`、`head == "INDEX"`、`base` 为 `""` 或 40/64-hex OID；`source.mode == "range"` ⇒ `hash_source == "commit"`、`base` 非空（且不以 `-` 开头）；`source.mode == "solution"` ⇒ **禁止**携带 `source.trees`（schema `allOf` + `validate_record`）。
     - 枚举含 `"worktree"` 但 `pin_backflow_trees` 永不产出该值，若不加 `mode` 耦合，`staged` 记录可被写入 `hash_source: "worktree"` 通过校验。
  4. **`normalize_tree_root` 放过 `web//sub`**：实测 `_support/review_scope_core.py:84` 对 `"web//sub"` 原样返回 `"web//sub"`（空段未拒），且静默将 `\` 转为 `/`；而 `review_policy.py:73,153` 会拒绝空段与反斜杠。
  5. **重复 `root`**：JSON Schema `uniqueItems: true` 仅比较完整对象（不同 `base` 的同 `root` 会通过），必须在 `validate_record` 显式判重（RFC 已提，但上述 1–4 同样必须进 `validate_record`）。
- **建议改法**：
  - `source.trees` 若存在：`minItems: 2`（或在 schema 与运行时均要求 `len >= 2` 且 `trees[0]["root"] == "."`，所有项 `root` 唯一且满足 `SCOPE_TREE_ROOT_RE` + 无空段/`.`/`..`/空白，`hash_source` 全项相等且绑定 `source.mode`，`solution` 模式禁止 `trees`）；
  - `source.trees` 存在时 `implementation_files[].tree` **必填**，且运行时必验 `path` 为规范相对路径、`path != tree`、`item["tree"] == review_policy.scope_tree_for_path(item["path"], source["trees"])`；`source.trees` 缺省时禁带 `tree`；
  - 对 `hash_source == "index"` 校 `head == "INDEX"` 且 `base` 匹配 `""` 或 `OID_RE`（40/64-hex）；对 `hash_source == "commit"` 校 `base` 非空。
  - `_raw_entries_trees` / `pin_backflow_trees` 在调用 `normalize_tree_root` 后追加 `bad_seg` / 空段检查，避免把 `web//sub` 写入台账。

### A-M5 · Major · SHA-256 对象格式仓断口（`pin_trees` 仅接受 40-hex，`_raw_entries` 仅读父仓 `object_format`）

- **证据**：
  - `_support/bug_record.py:36`：`OID_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")`；`templates/bug/record.schema.json:251` 同支持 40/64-hex。
  - `_support/bug_backflow.py:310`：`object_format = _git(root, "rev-parse", "--show-object-format").strip()` 只读父仓 `root`。
  - `_support/review_scope_core.py:143`：`if re.fullmatch(r"[0-9a-f]{40}", oid): return oid`（**拒收 64-hex SHA-256 OID**）。
  - `_support/review_policy.py:72`：`SCOPE_TREE_OID_RE = re.compile(r"^[0-9a-f]{40}$")`（同样仅 40-hex）。
- **推理/复现链**：
  - 在 SHA-256 Git 仓（或父 SHA-1 + 子仓 SHA-256 混合布局）中，RFC 的 `pin_backflow_trees(..., mode="staged")` 直接委托 `review_scope_core.pin_trees`，`_resolve_commit` 会在 64-hex commit OID 上抛 `ScopeError("无法解析 ... 为提交")` 硬失败。
  - 即使修通 `_resolve_commit`，`_raw_entries_trees` 若继续共用父仓的 `abbrev`（`_support/bug_backflow.py:307-313`），混用对象格式时应按各 `tree_root` 各自探测 `object_format` 与 `abbrev`。
- **建议改法**：在 RFC 中明确范围：要么同步把 `review_scope_core._resolve_commit` 与 `review_policy.SCOPE_TREE_OID_RE` 扩至 `(?:[0-9a-f]{40}|[0-9a-f]{64})` 并让 `_raw_entries_trees` 逐树取 `abbrev`；要么明确声明多树 `staged` 暂仅支持 SHA-1 对象格式并在 `pin_backflow_trees` 显式报错（推荐前者，与 `bug_record.py` 现有 SHA-256 契约一致；若暂不改 `review_policy`，需在 RFC §2.2-B 写明已知边界并登记对应决策，避免声称兼容 SHA-256）。

### A-M6 · Major · `index_worktree_findings` 与 `_diff_text` 缺少 `validate_scope_trees` 与路径穿越/中间目录 symlink 防护

- **证据**：
  - `_support/review_scope_core.py:95-97`：`tree_abs(root, tree_root)` 直接返回 `(root / tree_root).resolve()`，**不检查** `is_relative_to(root)` 也不检查 symlink。
  - `_support/review_scope_core.py:100-115`：`split_tree_path("web/../../etc/passwd", [{"root": "."}, {"root": "web"}])` 返回 `("web", "../../etc/passwd")`。
  - `_support/bug_backflow.py:684-725`、`728-738`：RFC §2.2-C 仅提到调用 `split_tree_path`、`tree_abs` 和 `path.is_symlink()`，未要求调用 `validate_scope_trees` 或检查 `resolve().is_relative_to(tree_root.resolve())`。
- **推理/复现链**：
  1. 若 `source.trees` 被伪造/篡改（如 `root: "../../etc"` 或 `web` 为指向仓外的 symlink）并直接传入 `index_worktree_findings` / `_diff_text`，`tree_abs` 会解析到仓外并在仓外目录执行 `git` 或读取任意文件。
  2. 若 `implementation_files[].path` 含 `web/../../etc/passwd`（当前 `bug_record.py` 未校 `path` 格式），`split_tree_path` 切出的 `tree_rel` 会逃逸 `tree_root` 和 `root`。
  3. 若子仓内存在**中间目录 symlink**（如 `web/symdir -> /outside`，文件 `web/symdir/secret.py`），仅检查 `path.is_symlink()` 为 `False`，仍会读取仓外文件。
- **建议改法**：
  1. 在 `index_worktree_findings`、`_diff_text` 与 `_raw_entries_trees` 入口调用 `scope_core.validate_scope_trees(root, trees)`（或等价校验，覆盖目录存在/非 symlink/独立 git 仓根/不逃逸 `root`）。
  2. 对每个 `tree_rel` 校验非空、不含 `..` / `\` / 绝对前缀，并用 `scope_core.normalize_rel(tree_root, tree_rel)` 或 `candidate = (tree_root / tree_rel).resolve()` 断言 `candidate.is_relative_to(tree_root.resolve())`（对删除项同样校验父路径不经 symlink 逃逸）。

### A-M7 · Major · `_diff_text` 头行重写方案与 `DIFF_HEADER_RE` 对 `core.quotepath`、`" b/`、尾 `"`、`\n` 及引号态 `---`/`+++` 失效

- **证据**：
  - `_support/bug_backflow.py:56`：`DIFF_HEADER_RE = re.compile(r'^diff --git (?:".*?"|\S+) "?b/(.+?)"?$')`。
  - `_support/bug_backflow.py:728-738`：`_diff_text` 执行 `git diff` 未传 `-c core.quotepath=false`。
  - `_support/bug_backflow.py:763,989`：`_identifiers` 与 `analyze_impact` 均依赖 `DIFF_HEADER_RE.match(line)` 提取 `current_file`。
  - RFC §2.2-C 声称：「`diff --git ...` 行重写为 `diff --git "a/{rel}" "b/{rel}"`（`DIFF_HEADER_RE` 可无损提取含非 ASCII/空格的原始 UTF-8 `rel`）；`--- a/...` / `+++ b/...` 行（非 `/dev/null`）重写为对应 `--- a/{rel}` / `+++ b/{rel}`」。
- **实测验证**（针对现有 `DIFF_HEADER_RE`）：
  - `rel = 'web/src/a" b/c.tsx'` → `match.group(1) == 'c.tsx" "b/web/src/a" b/c.tsx'`（**错解析**，污染 `executable_files` 与 `_identifiers`）。
  - `rel = 'web/src/a\nb.tsx'` → `match == None`（**漏提取**）。
  - `rel = 'web/src/foo.md"'` → 若加引号包裹且未转义，`suffix` 变 `.md"`，误判 `MARKDOWN_DOC_SUFFIXES` / `NON_CODE_DOC_SUFFIXES`。
  - Git 默认 `core.quotepath=true` 下，中文路径实际输出 `--- "a/src/\347\225\214\351\235\242.tsx"` / `+++ "b/..."`（带引号），仅匹配 `--- a/` / `+++ b/` 会漏改。
  - `-U0` diff 的 hunk 内容行中，删除 `-- ` 会产生 `--- ` 行，新增 `++ ` 会产生 `+++ ` 行；RFC 文案「不触碰 `+`/`-`/` ` 内容行」表述不够精确，未显式锚定 `@@ ` 状态位切换。
- **建议改法**：
  1. `_diff_text` 逐文件执行时用 `in_hunk = False` 状态机：仅在 `not in_hunk` 时重写 `diff --git ...`、`--- ...`（非 `--- /dev/null`，兼容 `--- a/` 与 `--- "a/`）、`+++ ...`（非 `+++ /dev/null`，兼容 `+++ b/` 与 `+++ "b/`）；遇到 `@@ `、`Binary files `、`GIT binary patch` 即置 `in_hunk = True`。
  2. `_diff_text` 传 `-c core.quotepath=false`，且更彻底的做法是不要让 `analyze_impact` / `_identifiers` 从拼串后的 `diff --git` 文本反解路径——改为逐文件解析（或对 `rel` 做严格断言/结构化传递 `(rel, file_diff)`，同时保留既有 `_diff_text` 字符串接口兼容），彻底根除特殊字符路径误解析；若保留 `DIFF_HEADER_RE` 路径，须修正 RFC 中「无损提取」表述并明列 `"`/`\n` 限制。

### A-M8 · Major · 直调 `validate_backflow(..., review_data)` 信任陈旧 `review_scope.trees` OID 漏报嵌套 `HEAD` 前移；`seal_bug_anchor` 未拒单树封口多树台账

- **证据**：
  - `_support/bug_backflow.py:1511-1519`、`scripts/atlas_review.py:1205-1207`、`_support/workflow_finish.py:1648,1673`。
  - RFC §2.2-B：「若 `trees is None` 且 `review_data` 含 v2 `review_scope.trees` 且 `record.source.trees` 存在，沿用既有分支取 `review_data["review_scope"]["trees"]`」；且宣称「不改 `scripts/atlas_review.py`」。
- **推理/复现链**：
  1. `workflow_finish.py:1648` 会先跑一次 `validate_backflow(root, task)`（无 `review_data`）重钉，因此 `finish_task` 主链路可拦住子仓 `HEAD` 前移。**但**任何直接调用 `validate_backflow(root, task, review_data)` 且 `trees=None` 的调用方，会直接沿用 `review_data["review_scope"]["trees"]` 中的**旧 `base` OID**；若嵌套子仓新增了一个与暂存文件无关的提交（`HEAD` 前移但 `git diff --cached` 的 `old_oid`/`new_oid` 未变），`snapshot["trees"]` 与 `record.source.trees` 同为旧 OID，`validate_backflow` 会**漏报 `bug_backflow_stale`**。
  2. 当 `record.json` 为多树 `[".", "web"]`，用户直接执行 `atlas_review.py --unit U --staged --tree .` 时，`seal_bug_anchor`（`:1205-1207`）因 `len(trees) == 1` 将 `anchor_trees` 置为 `None`，于是 `validate_backflow(root, task, trees=None)` 反而重钉 `[".", "web"]` 并**放行** `seal_bug_anchor`，封出一个只审了 `"."` 却带 `change_backflow` 锚的 `review.json`（延至 `finish` 才炸）。
- **建议改法**：
  1. `validate_backflow` 在 `trees is None` 且 `record.source.trees` 存在时，**无论是否传 `review_data`**，均应重钉 `record.source.trees` 的树根；若同时有 `review_data` 的 v2 `review_scope.trees`，单独断言其 `(root, hash_source, base, head)` 投影与重钉结果一致（不一致即 `bug_backflow_stale`）。
  2. `seal_bug_anchor` 若检测到 `record.source.trees` 为多树而传入的 `trees` 是显式单树 `[.]`，直接抛 `BackflowError(..., cause="bug_backflow_stale")`（无需等 `finish` 才暴露）；同步更新 RFC 中「不改 `scripts/atlas_review.py`」的陈述。

---

### Minor Findings

- **A-m1 · §1 与正文 `file:line` 取证错误**：
  - RFC 第 7 行引 `duty-review/QUEUE.md:325` 说明 `#153`——实核基线 `ad6093da` 下 `duty-review/QUEUE.md` 全文仅 **321 行**，且全文不含 `#153`（`#153` 实际位于 `proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md:7,50,64`）。
  - 表 #6 `_support/workflow_plan.py:1369-1391`：`1369` 是 `REQUIREMENTS_INDEX_FILE`，`1381-1391` 仅覆盖 `write_requirements_index` 的函数头与 docstring（实现体在 1391 之后）。
  - 表 #7 `_support/bug_backflow.py:548-599`：`598-599` 为空行，`_raw_entries_trees` 结束于 `597`。
  - §2.3 反方 2 引 `tests/test_bug_backflow.py:950`（准确）并泛称 `.atlas/spec/**`：建议注明 `:511` 与 `:950` 测的都是 `.atlas/spec/structure/domains/demo.md`，而非 `tour.md`（取舍结论本身成立）。

- **A-m2 · `other_increment_doc_excludes` 排除 `_index.md` 的 symlink 与 `solution` 模式边界**：
  - `_support/bug_backflow.py:495,507-514` 明确排除集在 `source_snapshot` 非 blob 拒绝**之前**生效。若有人在 `<assets_root>/requirements/_index.md` 暂存一个 symlink，按纯路径排除会静默吞掉 symlink 而不报 `bug_backflow_unsupported_object_type`（尽管 `write_requirements_index` 在 `_support/workflow_plan.py:1398` 拒写 symlink）。建议在 `owned_source_snapshot` 中对 `_index.md` 仅排除 `obj_type == "blob"`（或磁盘非 symlink，兼顾删除态）。
  - `mode == "solution"` 跳过 `other_increment_doc_excludes`（`_support/bug_backflow.py:498`），而 `_solution_doc_entry_allowed`（`:300`）放行整个 `assets_root`，导致联邦方案仓中 `_index.md` 仍会被视作方案层文档变更；建议在 RFC 显式说明是否同样排除。

- **A-m3 · `atlas_bug.py` 的 `prior_scope` 在多拆卡节点下的覆盖缺口**：
  - RFC 写「若 `args.unit` 或 `req_root` 能关联到唯一任务卡（活跃或归档），读取 `latest_review_dir(root, task_id) / "review.json"`」。若节点按 `split.md` 拆出多卡（如 `T-01`/`T-02`）且调用方传 `--unit <req_root>`，会因卡不唯一而跳过 `prior_scope`。另外需显式写出复用 `_support.workflow_finish.latest_review_dir` 以及与 `atlas_bug.py:344,348` 既有 `inherited_task` 的衔接顺序。

- **A-m4 · `source_equivalent` 与 `mode == "range"` 加固**：
  - `_support/bug_backflow.py:531-537`：`source_equivalent` 的 `identity()` 未纳入 `tree`（单树双方均无该键，`item.get("tree", "")` 不破坏兼容性，加上更紧）。
  - `scripts/atlas_bug.py:71`：空 `--from` 回退 `range` 时，`default_base(root)` 只探测父仓（`origin/main`/`main`/`master`），多树下子仓默认分支不同会失败（fail-closed 可接受，建议注明限制）。
  - `_raw_entries` / `_raw_entries_trees` / `_diff_text` 的 `range` 模式未对 `diff_base` 加 `--end-of-options` 或拒绝前导 `-`，存在 Git 选项注入风险（属既有问题，多树下扩散至各子仓）。

- **A-m5 · 错误码对齐、`pin_backflow_trees(mode="range")` 归一化与 schema 测试守恒**：
  - `ScopeError` 转译成 `BackflowError` 时需明确 `cause`：`bug_backflow_invalid`（`_support/workflow_causes.py:55`，exit 1）vs `environment`（`:83`，exit 2，与 `scripts/atlas_workflow.py:1824` 一致），避免同一种坏树根错误在 `atlas change` 与 `atlas workflow verify` 出现不同退出码语义。
  - `pin_backflow_trees` 的 `range` 分支应像 `pin_trees` 一样先对 `tree_roots` 归一化、去重并置 `"."` 首位，并校验 `base` 非空且不以 `-` 开头（或明确留给 `_raw_entries_trees` 报 `bug_backflow_missing`）。
  - `tests/test_bug_record_schema.py:18-33` 当前断言 `schema_keys == records.NESTED_KEYS[runtime_key]`（严格相等）；RFC 引入 `OPTIONAL_NESTED_KEYS` 时须注明同时核验 `schema.required == NESTED_KEYS[k]` 与 `schema.properties == NESTED_KEYS[k] | OPTIONAL_NESTED_KEYS.get(k, set())`，以及 `source.trees[].required/properties` 子对象守恒。

- **A-m6 · `DEF-` 措辞与草稿清理**：
  - RFC 第 103 行「若后续实测证实 `tour.md` 单独造成同样阻断，可另案评估（明确不做——不在本案扩面）」不命中阻塞门 `deferred.GATE_RE`（PASS），但命中 `deferred.UNREGISTERED_RE`（`atlas_defer.py report --unregistered` 会出 WARN，因含「后续」）。建议直接收敛为「明确不做——不在本案扩面」，若确实想持续盯信号则改登记至 `duty-review/QUEUE.md` 观察室。
  - RFC 第 63 行保留了自问自答草稿句（「明确告知还是忽略？……忽略成员代码不可行」），定稿前建议直陈最终决议，减少 `no-negative-echo` 语义噪声。

---

## 已核无误项简表

| 核查点 | 核对证据与结论 |
|---|---|
| §1 大部分 `file:line` 取证 | `scripts/atlas_bug.py:68,495-497,511,555-557,563-565,583-585,644-666`、`scripts/atlas_workflow.py:1427-1429,1472-1504,1822,1842,1959-1980`、`templates/bug/record.schema.json:143-169`、`_support/bug_record.py:53-54,138-146,483-512`、`_support/bug_backflow.py:55,367-372,398-454,507,645-646,653-655,684-725,728-738,892,1414,1511-1519,1526`、`scripts/atlas_review.py:1205-1207,1362-1366`、`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md:155`、`rings/facts/reference.md:525,548` 均与基线 `ad6093da` 吻合 |
| `other_increment_doc_excludes` 路径安全性 | `_support/layout.py:457` 禁止 `assets_root` 为 `.`/`..`/空段，无 `./requirements/_index.md` 畸形；精确匹配不误排 `archive/.../_index.md`、`web/product/requirements/_index.md` 或其它大小写文件；在 `ownership_exclusion` 之前执行，不会误报 `out_of_scope_staged`；旧记录含 `_index.md`（含唯一文件）经 `source_equivalent` 与 `validate_review_anchor` 均可等价放行 |
| 不排除 `.atlas/spec/structure/tour.md` | `refresh_structure.py:2,1131-1133` 用 `merge_preserve` 保留手工区；`validators/validate_structure.py:591-612` 检查 `L1+L2` 预算与 `paths:`；`_support/workflow_context.py:307` 将其作为 `**` 兜底规范；仅排除 `rings/facts/reference.md:525` 明定为派生非权威视图的 `_index.md` 取舍成立 |
| `ownership_exclusion` 多仓 `paths` 匹配 | `_support/bug_backflow.py:457` 使用 `hit_path(path, glob)`（`_support/workflow_context.py:247-258`）匹配根相对协调路径（如 `web/src/App.tsx` 对 `web/` / `web/**` / `./web/`），且先于非 blob 拒绝生效，其它卡在子仓的 symlink 不会连坐本节点 |
| `select_specs` 与 `review_anchor` | `select_specs` 用父仓根相对协调路径匹配 `.atlas/spec/structure/domains/*.md`；`review_anchor`（`_support/bug_backflow.py:1347`）产物均在父仓，`deleted_files` 记录协调路径与 `old_oid`，语义一致 |
| `required_staged_paths` 防遮蔽 | `_support/bug_backflow.py:1538-1539` 仅检查父仓 `staged_paths(root)`，`index_worktree_findings` 的 `artifact_paths` 循环同样限定父仓 `root`，子仓同名文件无法遮蔽父仓产物 |
| `workflow_finish.py` 协同 | `_scope_matches`（`:314`）多树重建与 `extra_card` 根相对前缀安全（子仓 `<member>/.atlas/tasks/` 仍报红）；`check_structure_freshness`（`:1067`）接收 `review_scope.trees`（`:1697`）并豁免成员树根；`finish_task` 先跑无 `review_data` 的 `validate_backflow`（`:1648`）再跑带 `review_data` 锚检（`:1673`）；`declared_artifacts` 零 git 只读返回父仓产物集 |
| gitlink / 三层嵌套 / 重命名 / 删除 | 均使用 `--no-renames`；undeclared gitlink `160000` 判 `obj_type="commit"` 被拒；已声明第三层嵌套仓由 `tree_excluded_prefixes` 与最长前缀 `split_tree_path` 正确隔离；删除判断 `new_oid == "0" * len(...)` 兼容 40/64-hex |
| `applied` 幂等与升级无死锁 | `applied` 多树记录不传 `--tree` 重跑会由 `record.source.trees` 兜底重钉并通过 `fresh` 校验返回 `unchanged: True`；单树 `applied` 记录升级多树时 `source_equivalent` 判 `False`（`None != [...]`），正常重分析并拒绝旧单树决策文件 |

---

## r2 复评

> 复评对象：`/private/tmp/atlas-issue-190-wt/proposals/RFC-20270101-02-issue-190-multi-tree-bug-backflow.md`（r2，176 行，基线 `ad6093da`）  
> 评审维度：A 路（正确性 / 不变式 / 边界 / 安全性）· 只读复核，未修改任何文件。

### 结论：**通过**

r1 的 **8 条 `Major` 与 6 条 `Minor` 已全部准确闭合**；r2 新引入的 `validate_record` 双守、`allOf`、`ScopeError` 分类转译、`_diff_chunks`、`_index.md` 仅 `blob` 排除、`seal_bug_anchor` 拒单树封口、`validate_backflow` 无条件重钉并比对投影、`_resolve_verify_trees` 回退 `record.source.trees`、`solution` 前置判定、SHA-256 显式边界及 `range` 前导 `-` 拒绝均无新的阻断性正确性/不变式/边界/安全缺陷；`deferred.GATE_RE` 与 `deferred.UNREGISTERED_RE` 均零命中，草稿自问自答已清理。仅附 3 条非阻断 `Minor` 实施期收紧提醒（可随落刀一并吸纳）。

### r1 Findings 关闭核对表

| ID | 级别 | 状态 | r2 核对结论 |
|---|---|---|---|
| A-M1 | Major | 已关闭 | §2.2-B 明文在 `resolve_backflow_trees` / `pin_backflow_trees` / `_raw_entries_trees` / `index_worktree_findings` / `_diff_chunks` / `_diff_text` 统一捕获并分类转译 `ScopeError`；`pin_backflow_trees` 先归一化去重并置 `"."` 首位，仅归一化结果 `== ["."]` 返回 `None` |
| A-M2 | Major | 已关闭 | §2.2-B `_run_change_backflow` 在 `trees` 非空时一律逐项透传 `--tree <t>`（含 `["."]`），与 `build_verify_review_cmd` 同源；`_resolve_verify_trees` 支持无 `--tree`/无 `solution`/无 `review.json` 时回退 `record.source.trees`（显式 `--tree .` 必压过） |
| A-M3 | Major | 已关闭 | §2.2-B `is_solution_node` 前置到 `resolve_backflow_trees` 与 `_mode_and_base` 之前；显式非 `.` `--tree` 报错；`atlas_workflow.py` 增 `_is_solution_change_node` 跳过透传，防自我冲突 |
| A-M4 | Major | 已关闭 | §2.2-A `minItems: 2`、`trees[0].root == "."`、`root` 唯一且校 `SCOPE_TREE_ROOT_RE`+无空段/`.`/`..`/空白、`hash_source ∈ {index, commit}` 且全项一致、`mode`↔`hash_source`/`base`/`head` 严格耦合、`solution` 禁 `trees`、`trees`↔`tree` 严格共现、校 `path` 格式 / `path != tree` / `review_policy.scope_tree_for_path`（已核 `review_policy.py` 纯标准库无循环依赖）；`_raw_entries_trees`/`pin_backflow_trees` 补空段与反斜杠强校验 |
| A-M5 | Major | 已关闭 | §2.2-B 明确 SHA-256 多树 `staged` 沿用 40-hex 约束并经 `ScopeError`→`BackflowError` exit 2 响亮失败（不扩改 `review_policy.py`）；§2.2-C `_raw_entries_trees` 逐树取 `object_format`/`abbrev`，兼顾 `range` 异构仓不截断 |
| A-M6 | Major | 已关闭 | §2.2-C `_raw_entries_trees`、`index_worktree_findings`、`_diff_chunks` 均入口调 `validate_scope_trees`；逐项校 `tree_rel` 无 `..`/`\`/绝对前缀/空段及 `resolve().is_relative_to(tree_root.resolve())`（含删除项父目录防 symlink 逃逸） |
| A-M7 | Major | 已关闭 | §2.2-C 新增 `_diff_chunks` 直接返回 `(root_rel, file_diff)`，已核全仓无其他 `_diff_text` 调用方传 `head=`；`analyze_impact` 不再从 `diff --git` 反解路径；`git -c core.quotepath=false`；`_diff_text` 以 `in_hunk` 状态机（遇 `@@ `/`Binary files `/`GIT binary patch` 置 `True`）仅重写头行并兼容引号态 `--- "a/`/`+++ "b/` |
| A-M8 | Major | 已关闭 | §2.2-B `validate_backflow` 仅在 `source.mode == "staged"` 处理 `trees`，且无论 `review_data` 是否为 `None` 均重钉并比对 `review_scope.trees` 投影；`seal_bug_anchor`（`scripts/atlas_review.py:1205-1207`）拒单树/空 `trees` 封口多树台账，改动面清单已同步更新 |
| A-m1 | Minor | 已关闭 | 第 7 行已改引 `proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md:7,50,64`；表 #6 (`workflow_plan.py:1369-1476`)、表 #7 (`bug_backflow.py:310,548-597,653-655`) 及 §2.3 反方 2（明示 `domains/demo.md`）均已修正；新增引用 `bin/atlas.js:121-124,555-568`、`shared/layout.md:42`、`validators/validate_bug_ledger.py:15-16`、`scripts/atlas_workflow.py:1743-1755`、`M480`→`M481–M484` 均实核准确 |
| A-m2 | Minor | 已关闭 | §2.2-D 对 `_index.md` 增加 `obj_type == "blob"` 排除守卫（symlink/gitlink/类型变更仍按 `bug_backflow_unsupported_object_type` 拒止）；明确 `mode == "solution"` 保持现有行为不扩面 |
| A-m3 | Minor | 已关闭 | §2.2-B 明确懒导入 `_support.workflow_finish.latest_review_dir`、先用 `atlas_bug.py:344-351` `inherited_task`、仅唯一命中 1 张卡时读取 `prior_scope`（多拆卡节点返回 `None`） |
| A-m4 | Minor | 已关闭 | `source_equivalent.identity()` 补 `str(item.get("tree", ""))`；`default_base(root)` 限制已明示；`range` 模式拒绝前导 `-` 的 `diff_base` |
| A-m5 | Minor | 已关闭 | `ScopeError` 分类转译（现场树/git 解析→`environment` exit 2；台账损坏/归属越界→`bug_backflow_invalid` exit 1）；`pin_backflow_trees(mode="range")` 先归一化/去重/拒前导 `-`；`test_bug_record_schema.py` 明确同步 `required`/`properties` 与 `source.trees[]` 子对象守恒 |
| A-m6 | Minor | 已关闭 | `deferred.GATE_RE` 与 `deferred.UNREGISTERED_RE` 全文实跑 **0 命中**；原第 63 行自问自答已清理 |

### r2 新增设计与新发现核查（仅 `Minor`，不阻断）

- **A-r2-m1 · Minor · `validate_backflow` 对多树台账配 v1（或无 `review_scope.trees`）`review_data` 的兜底**  
  - §2.2-B 写「若同时收到 `review_data` 且其含 v2 `review_scope.trees`，额外校验投影与重钉结果相等」。若 `record.source.trees` 为多树、子仓变更全部为删除文件（`validate_review_anchor` 在 `_support/bug_backflow.py:1421` 跳过删除文件覆盖检查），且传入一份不含 `review_scope.trees` 的 v1 报告，投影比对会被跳过。建议实现时同步校验：当 `record.source.trees` 为多树且 `review_data is not None` 时，若 `review_scope` 非 v2 或缺 `trees`，直接判 `bug_backflow_stale`。
- **A-r2-m2 · Minor · `seal_bug_anchor` 拒单树封口守卫的判定顺序**  
  - 若 `record.source.mode == "range"` 且带多树 `source.trees`，`seal_bug_anchor` 先判单树封口会返回 `bug_backflow_stale` 而非更精确的 `bug_backflow_mode_not_finish_ready`；实现时在守卫前限定 `source.get("mode") == "staged"`（其余模式交由 `validate_backflow` 返回精确 `cause`）。
- **A-r2-m3 · Minor · 实现细节提示（`allOf` 与 `_raw_entries` 映射确认）**  
  - `templates/bug/record.schema.json` 用 Draft 2020-12 `prefixItems` 校验 `trees[0].root == "."`，用 `if not required: ["trees"]` 配 `items.not.required: ["tree"]` 校验无 `trees` 时禁带 `tree`；`owned_source_snapshot` 对 `_index.md` 的 `obj_type == "blob"` 守卫已天然拦截 `T`（普通文件→symlink，`new_mode == "120000"` 在 `_raw_entries`/`_raw_entries_trees` 已映射为 `obj_type == "symlink"`）。
  - 另确认：`bin/atlas.js:555-568` 的 `atlas bug` 别名入口、`_support/review_policy.py` 纯标准库导入、以及 `range` 态 `source.trees` 与 `review_policy` 的隔离边界均无隐藏断面。

### 附加核查：`no-negative-echo` 与 `DEF-`

- `deferred.GATE_RE`：**0 命中**；`deferred.UNREGISTERED_RE`：**0 命中**。
- `no-negative-echo`：无会话被否方案残留标签/元数据/提交文案，可以进入拍板与落刀阶段。
