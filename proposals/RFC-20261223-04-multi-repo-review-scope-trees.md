# RFC-20261223-04 · 多仓逐树内容封口与基线树删除锚（issue #117，r6）

- **状态**：**已落刀 `15caa3b`（2026-12-23；r1–r5 双评收敛，r6 修补后落刀；全量 3168 passed / 10 skipped，`atlas_check --fast` OK）**
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **关联 issue**：`sunwenzhe-git/atlas#117`（独立审查覆盖跨仓候选与删除路径时，暂存模式要求每个实收文件都在当前仓索引里可读）；**并行协调**：`sunwenzhe-git/atlas#118`（`bug_backflow.analyze_impact` 标识符抽取/冲突 id/`implementation_files` 含任务卡——并行会话修复中；本 RFC 仅扩该模块的逐树枚举，不碰标识符抽取/决策写入，复用 RFC-05 的 `exclude_prefixes` 过滤口径，落刀与 #118 修复批对齐）
- **评审留痕**：r1 A/B `proposals/REVIEW-20261223-04-{a,b}-…`（均不通过）；r2 A（不通过）/B（修后通过）；r3 A（不通过：1C+6M+13m）/B（修后通过：1C+7M+12m）；r4 A `…-a-r4-…`（不通过：1C+2M+11m）/B `…-b-r4-…`（修后通过：1C+1M+9m）；r5 A `…-a-r5-…`（通过：7 非阻塞 Minor）/B `…-b-r5-…`（修后通过：1C+4M+11m）；r6 已按 r5 意见修补；逐条处置见 §5
- **事实基线**：`HEAD = ae9f6ed` + 本批工作树「第一块：单仓删除路径解析」修复（§1.3，未提交）
- **维护者 2026-12-23 拍板（本 RFC 不重开）**：
  1. **范围**：把多仓整条链铺齐——`atlas review` 审查、`atlas workflow verify` 检查、`finish` 收口、`progress` 进度提示（以及转换/校验/闭环/变更锚）都支持多树；
  2. **格式**：新报告**全部走 scope 契约 v2**（单树报告也记删除基线锚 `base_sha256`；v1 只读兼容，不回写）；
  3. **树来源**：只认显式指定——`--tree <root>` 或 `atlas.solution.yaml` 的 `members[].path`（+ 清单根 `.`）；**不做 `.gitmodules` 自动发现**。
- **档位声明**：**全档**——跨 `_support/` 共享内核 / `review_scope` 封口契约 / 审查编排与转换 / 执行层 `verify`/`finish`/`progress`/`closure` / 门册与校验器
- **拟走车道**：**慢车道**（`_support/`、`scripts/`、`shared/`、`tests/`、`docs/map/`）
- **决议记录**：不适用（非门类：不新增门、不做 WARN→FAIL 升格；是**既有 v4 封口判据的 v2 扩展**——v2 校验只作用于新产物，v1 分支逐字不变，无既有资产升格；边界依据写此备案）

---

## 1. 现象与取证

### 1.1 触发形态（抽象）

- **规则 / 环节**：v4 内容封口（`_support/review_scope_core.py` 的 `entry_for` / `build_manifest` / `verify_manifest`）、`scripts/atlas_review.py` 的 `atlas review --staged`、`scripts/atlas_workflow.py` 的 `verify`、`_support/workflow_finish.py` 的 `_scope_matches` / 结构新鲜度、`_support/workflow_progress.py` 的 `_scope_drift`、`scripts/review_closure.py` 的 `current_scope_hash` / 未暂存对账。
- **触发时机**：一个清单仓（solution 根，或自带成员仓目录的普通清单仓）内有多个独立 git 仓（成员目录在根内、自带 `.git`、对根仓 untracked）；多仓同时退役旧功能：独立审查的 `coverage.completed[]` 同时覆盖跨仓文件（`web/src/a.ts`）与删除路径（`web/src/old.ts`）。
- **具体行为**：暂存模式的 v4 覆盖清单要求**每个实审文件都在当前仓根索引里可 `git show :rel`**；跨仓文件不在当前仓索引、删除文件在当前仓索引也已不存在 ⇒ 清单写入失败 `index 中文件不存在`。且收口链（verify/finish/progress/closure）的暂存/漂移/未暂存前置只读根仓，成员仓改动不可见；根仓 `git status` 把根内嵌套仓目录报成 `?? web/`。

### 1.2 客观证据（本仓 HEAD `ae9f6ed` + 工作树修复后实测）

```text
# 临时仓：root 清单仓（git 仓，先提交）；web/ 为根内 untracked 独立 git 仓（后 init）；
# web 内已暂存：删 src/a.ts + 改 src/b.ts。
root_status= {'web/': '??'}
build_manifest_error= ScopeError: index 中文件不存在：web/src/a.ts
```

代码面（工作树现状）：

| 位置 | 现状 |
|---|---|
| `_support/review_scope_core.py:40-55` | `normalize_rel` 拒绝绝对路径与 `..` |
| `_support/review_scope_core.py:66-105`、`:108-159` | `git_status_map` / `entry_for` 只对**当前 root** 跑 `git status` / `git show :rel`；manifest 顶层只有一组 `root/base/head/hash_source` |
| `_support/review_scope_core.py:162-171` | `scope_digest` 只哈希 `path + sha256 + hash_mode`；删除条目 `sha256="absent"`、不记被删内容 |
| `_support/review_scope_core.py:174-194`、`:197-214`、`:217-233`、`:236-274`、`:306-307` | `build_manifest` 单 root；`load_manifest` 无自检；`verify_manifest` 只比 `sha256`；`prior_round_scopes` 只返回 `{path: sha256}`；`baseline_begin` 直接调 `entry_for`（无 `base`） |
| `scripts/atlas_review.py:895-928`、`:345-368`、`:484-497`、`:534-579`、`:543`、`:582`、`:604`、`:976` | staged 审查直接以 `coverage.completed[]` 调 `build_manifest(hash_source="index")`，**之后**（`:921`）才给每条补 `review_round`；`staged_candidate`/`_staged_paths`/`_staged_candidates`/`_inherit_prior_scope` 只枚举当前仓、继承只比 `sha256`；`_latest_prior_entries`/`_incremental_breakdown` 随继承结构改；`_write_worktree_staleness`（调用 `:969`/定义 `:604`）、`seal_bug_anchor`（调用 `:976`/定义 `:625`）单仓 |
| `scripts/atlas_workflow.py:1260-1282`、`:1337-1360`、`:1799-1826` | `verify` 的 `_has_staged_changes` / `_worktree_drift` / `build_verify_review_cmd` 根仓单树、无 `--tree` 透传 |
| `_support/workflow_finish.py:138-227`、`:691-707`、`:710`、`:1069`、`:352-356` | `_scope_matches` 只取当前仓 `staged_files(root)`、重建单根 manifest；`_worktree_dirty_paths` 把成员目录当未跟踪脏面；结构新鲜度（`_validate_finish_gates` 调 `check_structure_freshness(root)`）；陈旧锚复核 |
| `_support/change_set.py:42-44`、`:67-96`、`:99-106`、`:128-149`、`:176-204`、`:266-279` | `_run` 用 `git -C`；`status_entries` 把根内嵌套仓目录记成 `?? web/`；`unstaged_content_paths`/`scope_paths`/`worktree_staleness` 根仓单树；`excluded_prefixes` 根相对 |
| `_support/workflow_progress.py:111-123`、`:134-233`、`:225-232`、`:287-292`、`:341-400` | 只读通道处理 126；`_scope_drift` 单仓、快速路径重建只带 `path/sha256/hash_mode`；`:178` 删除跳过只在 `recorded∩staged`、`:190-196` missing 集直接 `still_missing`；`_get_staged`/`progress_snapshot` 展示格用根仓 `staged_files(root)`；`REVIEW_PREFIXES` 全局根相对 |
| `scripts/review_closure.py:71-78`、`:391-447` | `current_scope_hash` 单仓；未暂存集合只查根仓；跨轮只比 `sha256`；`latest_git_scope` 按报告顶层 `hash_source` |
| `_support/bug_backflow.py:263-325`、`:862-903`、`:964`、`:454-560` | `source_snapshot`/`_raw_entries` 只跑根仓 `git diff --cached --raw`（成员实现不进 `implementation_files`）；`analyze_impact` 标识符抽取/冲突 id 为 issue #118 并行修复面（本 RFC 不碰） |
| `_support/review_policy.py:9-12`、`:393-448` | 纯函数校验器（仅 `hashlib`/`re`），无 `trees`/`tree`/`base_sha256`/`review_round` 摘要形态 |
| `shared/solution.md:24`、`:133` | 成员目录 untracked、不改变 solution 根 `git status`；Phase 2 的 baseline/freshness 属未落地边界——当前无跨仓审查承载面 |

**submodule 变体（实测）**：父仓把成员当 gitlink 时 `git show :sub` 失败（`fatal: bad object :sub`）、`git show :web/src/a.ts` 失败；`git status` 只报 `M  sub`。

### 1.3 本批工作树已先修的单仓删除路径（前置基线）

第一块（单仓）已在工作树修复（未提交，随本批落）：`git_status_map` 加 `--no-renames` 并保留非 `??` 状态（`git rm --cached` 的 `D` 不被 `??` 覆盖）；`atlas_review._staged_paths` / `workflow_finish.staged_files` 补 `--no-renames`；`_inherit_prior_scope` 传 `status_map`（本轮只比 `sha256`，本 RFC §2.3 升级为完整锚）；`entry_for` worktree 模式支持 `base` 树已提交删除（**v1 行为，§2.1 规则 5 保留 v1 模式**）；只读 git 包装器白名单模板同步 `--no-renames`。本 RFC **不重开**这些单仓修复。

---

## 2. 决策与权衡

### 2.1 核心定案：scope 契约 v2（`review_scope` 与 `scope-manifest` 同版本）

> 术语：**scope 契约 v2** = `scope-manifest.json` 与 `review.json.review_scope` 的 `schema_version: 2`；报告本体 `review.json.schema_version` 仍为 **4**。下文不使用「v2 报告」指代 scope 契约。

**manifest v2 形状**（`scope-manifest.json`）：

```json
{
  "schema_version": 2,
  "generated_at": "2026-12-23T15:00:00+08:00",
  "root": "/abs/manifest-root",
  "hash_source": "index",
  "base": "<40-hex commit>",
  "base_ref": "HEAD",
  "head": "INDEX",
  "head_ref": "INDEX",
  "trees": [
    {"root": ".", "hash_source": "index", "base": "<40-hex>", "base_ref": "HEAD", "head": "INDEX", "head_ref": "INDEX"},
    {"root": "web", "hash_source": "index", "base": "<40-hex>", "base_ref": "HEAD", "head": "INDEX", "head_ref": "INDEX"}
  ],
  "files": [
    {"path": "product/keep.md", "tree": ".", "status": "M", "sha256": "<64-hex>", "size": 5, "hash_mode": "sha256", "review_round": 1},
    {"path": "web/src/b.ts", "tree": "web", "status": "M", "sha256": "<64-hex>", "size": 9, "hash_mode": "sha256", "review_round": 2},
    {"path": "web/src/old.ts", "tree": "web", "status": "D", "sha256": "absent", "size": 0,
     "hash_mode": "absent", "base_sha256": "<64-hex>", "review_round": 1}
  ],
  "scope_sha256": "<64-hex>"
}
```

规则（逐条固定）：

1. **`trees[]` 非空、`root` 唯一、`.` 恒在首位**；每项六键全为字符串：`root`（`.` 或清单根内相对路径）；`hash_source`；`base`/`head` 为**钉住的 40 位小写 hex commit OID**（`base ∈ ^[0-9a-f]{40}$ | ""`；`head` 形态随 `hash_source`：`index` 必须 `"INDEX"`；`commit` 必须 40-hex；`worktree` 为 40-hex 或 `""`）；`base_ref`/`head_ref` 人读原 ref（可空）。**同一 manifest 所有树 `hash_source` 必须相同**（顶层 `hash_source` 即该值）；非 index 树 `head="INDEX"`、非 worktree 树 `head=""` 为形态错。
2. **钉 OID（`pin_trees`）**：默认 `pin_refs=True`：`head_ref=="INDEX"` ⇒ `head="INDEX"` 不解析；`base_ref==""` 或 `base_ref=="HEAD"` 且 `rev-parse --verify HEAD^{commit}` 失败且 `rev-parse --symbolic-full-name HEAD` 为符号引用（unborn HEAD）⇒ `base=""`；其余 ref 解析失败 ⇒ exit 2 点名 `tree/ref`；非 git 根树 `.` 仅 `hash_source="worktree"` 允许（`base=head=""`）。`pin_refs=False` 时 trees 必须是已钉值（不重解 `base_ref/head_ref`）；消费侧传声明 specs 拒绝。所有 OID 进 `git show` 前过正则（拒非 hex / `-` 开头）。
3. **顶层 `hash_source`/`base`/`base_ref`/`head`/`head_ref`** = `trees[0]` 副本，供旧读面兼容；逐树权威在 `trees[]`。
4. **`files[]` 规范条目（修复 r4-C1）**：非空、`path` 唯一、按 `path` 排序；**必需** `path`+`tree`（命中 `trees[].root`）+`sha256`+`hash_mode`；**可选** `status`（字符串）、`size`（非负整数）、`review_round`（正整数）；`base_sha256`（64-hex）**仅删除条必需、非删除条禁止**；其余键拒绝。**删除条定义：`sha256=="absent"` 且 `hash_mode=="absent"`（其余组合形态错）**。`path` 归属按最长**路径段**前缀（`web` 只匹配 `web` 或 `web/...`，不匹配 `web2/...`；`.` 兜底）。**`review_round` 载体**：manifest 与 report 的 `files[]` **共用同一列表、同值**（report.files == manifest.files）：继承条目写来源轮（`1 ≤ rr < round`），本轮条目写本轮（可省略，按本轮读）；**shape/manifest 层只验正整数**，`≤ 报告 round` 在 report 层由 `validate_v4_report_fields` 验（r4-A m4）。
5. **删除语义按 `entry_for(..., schema_version)` 分派**：
   - **v1（`schema_version=1`；`build_manifest(trees=None)` / `baseline_begin` / `baseline_check` 默认）**：保留第一块原行为——index/worktree 状态 `D`（或 worktree 缺文件 + `base` 树存在）⇒ `absent` 条目（无 `base_sha256`），`base==""` 不额外报错；`baseline_begin` 含删除脏文件仍成功。
   - **v2（`build_manifest(trees=...)`）**：删除条**必须**带 `base_sha256`（64-hex）：
     - `index`：`show :rel` 成功取内容；失败时——状态 `D` ⇒ 删除 + `base_sha256`（base 空/不可读 ⇒ `ScopeError` 点名 `tree/rel/base OID`）；状态非 `D` 且 `show <base>:<rel>` 成功 ⇒ 删除 + `base_sha256`（覆盖审后已提交删除的复算，修复 r4-A M1）；状态非 `D` 且 `base` 可解析但该路径不在基线树 ⇒ 「文件在索引与基线均不存在：rel」；`base` OID/对象不可读 ⇒ `ScopeError` 点名 `tree/rel/base OID`。
     - `worktree/范围`：缺文件且（状态 `D` 或 `show <base>:<rel>` 成功）⇒ 删除 + `base_sha256`；`base==""` 时：状态 `D` ⇒ `ScopeError` 指引「传 `--base <ref>`」；状态非 `D` ⇒ 「文件不存在」。
     - `commit`：`show <head>:<rel>` 成功取内容；失败且 `show <base>:<rel>` 成功 ⇒ 删除 + `base_sha256`；否则 `ScopeError`。
   - 全部 `cwd=tree_root` 的 `git show`（spec 以 hex 或 `:` 开头）；无 `-C`、无 `cat-file`。
6. **单一 v2 摘要**：`scope_digest(files, *, schema_version=1)` **只保 v1 行** `path\0sha256\0hash_mode`（`schema_version!=1` 抛错）；**v2 manifest/report 的 `scope_sha256` 只由 `manifest_digest(trees, files)` 计算**（纯函数定义在纯标准库 `_support/review_policy.py`；`review_scope_core`/`cli_review_convert`/`workflow_progress`/validator 共用）：
   - 规范投影：`trees` 每项 `{hash_source, root, base, head}`（`base_ref/head_ref` 人读不入摘要），按 `root` 字典序；`files` 每项 `{path, tree, sha256, hash_mode}` + 有则加 `{base_sha256}` + 有则加 `{review_round}`（`status`/`size` 为**不签名元数据**不入摘要；`review_round` 入摘要，未重算摘要的篡改由自检/全等拦；同步重算摘要的 `review_round` 篡改由转换器来源轮核验与 validator `reviewed` 计数对账拦，不声称摘要单独防它）；按 `path` 排序。
   - 字节规范：`json.dumps({"trees": [...], "files": [...]}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)` 的 UTF-8 字节 sha256 hex。
   - 黄金向量：固定 `trees`（`.` + `web`）与 `files` 夹具（含 round 1 清单每条 `review_round=1` 与 round 2 清单两条：继承条 `review_round=1`、本轮条 `review_round=2`；含 `M`/`D+base_sha256`）的 64-hex 钉在 `test_review_scope.py` 与 `test_review_report.py`（两处逐字节一致）。
   - **调用点归属**：v2 `manifest_digest` 用于 `load_manifest` 自检 / `verify_manifest` / `cli_review_convert`（`:326` 改为 `manifest_digest`）/ `workflow_progress` 快速路径（`:225-232`）/ `workflow_finish._scope_matches` 经 `review_scope_core` / `review_policy`/validator 报告自检；v1 `scope_digest` 用于 `review_scope_core` build（`:193`）/`baseline_begin`（`:310`）/`change_set.worktree_staleness`（`:274`）/`workflow_progress.py:230` 的 v1 快速路径（v2 才换 `manifest_digest`，不得连带换掉）/测试夹具（`test_workflow_progress.py`）。
7. **`load_manifest` / `verify_manifest`（修复 r4-C1/M1）**：
   - `load_manifest(path, *, root: Path | None = None)`：接受 `schema_version` 1/2（缺省按 v1 读）。v1 结构校验不变；**`root` 一致性仅 v2 强制**（`manifest["root"] == str(root.resolve())` 不一致 `ScopeError`；v1 旧清单路径别名不误伤，修复 r4-B m9）。v2：`validate_scope_trees_shape(trees, files)`（纯结构，含规则 4 条目白名单/`review_round` 正整数/`base_sha256` 仅删除条）+ **自检 `manifest_digest(trees, files) == scope_sha256`**；给定 `root` 时再调 `validate_scope_trees(root, trees)`（现场层）。其它版本/非整数拒绝。
   - `verify_manifest(root, manifest)`：v2 先 `manifest["root"]` 与实参 root 一致性 + `validate_scope_trees(root, manifest["trees"])`；**按钉住 trees（`pin_refs=False`）用 `entry_for` 重算内容字段**（sha256/tree/hash_mode/base_sha256），**`review_round` 按路径从 manifest 的 `files[]` 携带**（已过形态校验）→ 以「重算内容字段 + 携带的 `review_round`」合成 `manifest_digest` 与 `scope_sha256` 比；逐路径 `diffs` 比对 `sha256`/`hash_mode`/`tree`/`base_sha256` 四字段；`review_round`/`status`/`size` 差异不参与四字段 diff（`review_round` 由摘要+形态+转换器/validator 对账拦；`status`/`size` 为不签名元数据，由形态与 report↔manifest 全等约束，单侧篡改不检出——修复 r4-A m2）。v1 分支逐字保留（`scope_digest` 只比 `sha256`）。
8. **`build_manifest` 签名与生成序列（修复 r4-C1）**：
   `build_manifest(root, paths, *, trees=None, base=None, head=None, hash_source="worktree", pin_refs=True, schema_version=None, review_rounds: dict[str, int] | None = None, round_no: int | None = None)`。
   - `trees=None` → v1 旧输出；`trees=[...]` → v2。`trees` 元素：`pin_refs=True` 时声明 specs（`{"root", "hash_source", "base_ref", "head_ref"}` 或缺省 refs 用 `base`/`head` 实参，或裸 root 字符串）；`pin_refs=False` 时只接受已含合法 `base/head/hash_source` 的钉住 trees（不 `rev-parse`）；混用拒绝。
   - **`review_round` 先在 `manifest_digest` 之前写入条目**：v2 构造 `files` 后、算摘要前，每项：命中 `review_rounds` 写来源轮；未命中且 `round_no` 非 None 写 `round_no`；皆无则省略（不写 null）；随后才 `manifest_digest`。
   - **生成侧唯一顺序（`atlas review` / `review_scope.py manifest`）**：① `resolve_review_trees` → **`pin_trees(root, specs)` 一次（在候选指纹之前）**；② 候选 `staged_candidate`/`range_candidate` 复用同一钉住 trees（`_candidate_digest` 含钉住 `trees`）；③ `_inherit_prior_scope(..., trees=trees)` 用同一 `trees[i].base` 调 `entry_for(..., base=tree.base, schema_version=2)` 算当前锚；④ **`build_manifest(root, reviewed∪inherited, trees=trees, pin_refs=False, review_rounds={p: inherited.get(p, args.round)}, round_no=args.round)`** 一次写完（**删除 step 4 现有 `:919-921` 事后补 `review_round` 的循环**）。消费侧（`verify_manifest`/`_scope_matches`/`_scope_drift`/`current_scope_anchor`/closure）一律 `pin_refs=False`。
9. **`review_scope`（report）**：v2 写 `{"schema_version": 2, "manifest", "sha256", "hash_source": <统一值>, "trees", "files"}`；v1 旧报告无字段按 1 读取。`validate_review_report` v2 校验（用 `review_scope.schema_version` 而非报告顶层）：`review_scope.schema_version==2`、纯结构 `validate_scope_trees_shape(trees, files)`（含 `review_round` 正整数）、**report 层 `review_round ≤ 报告 round`**、`manifest_digest(report.trees, report.files) == report.sha256`、`report.hash_source == 统一值`；带 `--scope-manifest` 时另验 `report.review_scope.schema_version == manifest.schema_version`、`report.trees == manifest.trees`、`report.files == manifest.files`、`report.sha256 == manifest.scope_sha256`、现场层 `validate_scope_trees(root, trees)`；报告 `root` 不存在/非目录/与 manifest 不一致 ⇒ FAIL 指引。v1 报告出现 `trees`/`tree`/`base_sha256` ⇒ 形态错；**`--dir`（无 manifest）只做报告自身自检（`manifest_digest`）**，manifest 对账只在 `--scope-manifest`（修复 r4-A M2）。
10. **常量**：新增 `MANIFEST_SCHEMA_VERSION = 2`；`apply-baseline.json` 的 `SCHEMA_VERSION = 1` 不动。

### 2.2 树集合解析（单源 helper，声明优先）与安全边界

**单源 helper**：`review_scope_core.resolve_review_trees(root, explicit, *, prior_scope=None, paths=None, status_probe=None)`（`atlas_review`/`atlas_workflow.verify`/`review_scope.py`/`finish`/`progress` 共用，禁止各处自写；`solution.py` 的 `load_manifest_lenient`/`_is_git` 在 helper 内**局部懒导入**，避免 `review_scope_core` 的纯标准库自述被破坏与冷启动成本）：

1. **来源优先级**：① `--tree <root>`（可重复；**显式分支 = `[.] ∪ explicit`**：`.` 首位、去重、其余按 root 排序；`--tree .` ⇒ `[.]`，`--tree web` ⇒ `[".", "web"]`；**覆盖**其它来源）＞ ② `<root>/atlas.solution.yaml` **存在时**的 `members[].path`（`load_manifest_lenient` 只读；**文件不存在 ⇒ 视为无声明，回落 ③/④**；文件存在但解析失败/空 members/`members[].path` 非法 → exit 2 点名）＞ ③ `prior_scope.review_scope.trees` 的 root 列表（**仅**「同一 unit 重复运行且无显式/无声明」的延续回退，**优先级低于声明**；逐树过 `validate_scope_trees`；**不是发现来源**——不扫盘、不扫 `.gitmodules`，维护者拍板 #3 补充声明；fallback 树不可解析 ⇒ 文案「上轮树已不可解析：补 `--tree` 或重声明」）＞ ④ `[.]`。声明永远压过历史报告快照；**不做 `.gitmodules` 自动发现**。
2. **校验分层**：
   - `validate_scope_trees_shape(trees, files)`（纯标准库，位于 `review_policy.py`）：键集/类型、`root` 唯一且 `.` 首位且词法合法（拒绝对路径、`..`、空串、反斜杠）、`hash_source` 统一闭集、OID/`head` 形态、**文件条目白名单**（必需/可选/`base_sha256` 仅删除条/`review_round` 正整数）、路径段前缀归属、v1 禁 v2 字段。供 `review_policy.validate_v4_report_fields` 与 `load_manifest`（无 root 时）用。
   - `validate_scope_trees(root, trees)`（现场层）：`normalize_tree_root`（`normalize_rel` + 在 root 内 + 拒 symlink 逃逸）、目录存在、`git rev-parse --show-toplevel`（**`cwd=<abs tree root>`，无 `-C`**）resolve 后必须等于 `<abs>.resolve()`（自己仓根）；失败仅允许「根树 `.` + `hash_source="worktree"`」（非 git 项目）；根树 `.` 在 git 仓内同样必须 `show-toplevel == root`。供 `verify_manifest`、消费点入口、validator 带 `--scope-manifest` 调用。
3. **solution 成员缺席/非 git 的统一判据**：
   - 来源 = 当前 `atlas.solution.yaml` 声明、且目录不存在/非 git 根：**无被审/覆盖/任务 paths 引用、且不是本轮解析来源的 prior 报告树** ⇒ 跳过 + WARN（fresh clone 合法）；
   - 其余任何情况（显式 `--tree`、本轮解析来源的 prior 报告树、被审/覆盖路径落在该成员下）⇒ **exit 2 点名 `tree/root` 与模式**；
   - **`--tree .` 显式覆盖时的保护（修复 r4-B m3）**：若 `atlas.solution.yaml` 声明了有效成员根但被显式解析树集漏掉，且该成员仓**有暂存/未暂存改动** 或 任务 paths/覆盖路径与该成员根有交集 ⇒ **exit 2 点名成员与路径**；无改动且无路径交集 ⇒ WARN 允许（不静默失封）。**未声明成员不可发现（拍板 #3）：普通清单仓首跑须显式 `--tree <member>`，首份 v2 报告后由 prior 回退兜底；`--tree .` 保护只覆盖 `atlas.solution.yaml` 声明成员**。
   - **paths 检查落点**：`atlas_review` 在读取 `cli.json`/`--reviewed-files`/任务卡 paths 之后、step 4 之前带 `paths` 复跑 `resolve_review_trees`（或 step 4 用跳过成员集合校验 `reviewed`）；`verify` 以 `--tree` + 任务 paths + `status_probe`（成员仓 staged/dirty 探测）；`finish`/`progress` 以任务 paths + 报告 `review_scope.files` 路径；`review_scope.py` 以 `--reviewed-files`。
   - `executor=cli` 且解析树数 >1 ⇒ 启动前 exit 2（文案点名 `--tree .` / `executor: session`）。
4. **范围 refs**：每棵树各自解析 `--from`/`--to`（`rev-parse --verify <ref>^{commit}`，按规则 2 例外）；失败点名 `tree/ref` exit 2。**solution 根范围模式默认多树回归（写入升级须知与 §2.7）**：`atlas review --from main --to <分支>` 默认按声明多树，同一 `--from/--to` 须在每棵树可解析（不支持 per-tree ref 对）；成员无同名分支 ⇒ exit 2 点名；单树出路 `--tree .`。staged 模式每树 `base_ref=HEAD`、`head="INDEX"`。
5. **gitlink 策略**：单源模式感知 helper `staged_paths_with_mode(tree_root)` 解析 `git diff --cached --raw --no-renames -z` 的 mode，**过滤 mode 160000**；`range_candidate` 用 `git diff --raw --no-renames base head -z` 同滤；**gitlink 检测手段（修复 r4-B m5）**：`build_manifest`/`verify_manifest` 持有 `tree_path_mode(tree_root, rel)`（非只读上下文的 `git ls-files --stage -z -- rel` 或 `diff --raw` mode 表）判 160000 → `ScopeError` 明确指引（gitlink 本体不进内容封口；指针变更不参与封口——边界写入 `shared/independent-review.md`）；**progress 只读路径不调 `entry_for`/mode 探测**（只消费 `staged_paths_with_mode` 的过滤结果与 `show`）。已 init submodule 工作树可经显式 `--tree sub` 绑为树；路径 `sub` 本体除外。
6. **嵌套树排除**：`tree_excluded_prefixes(trees)` 以**树内相对坐标**：对树 `T`，仅剔除「严格位于 `T` 内部的其它声明树根 `R`」（`R` 以 `T_root + "/"` 开头，切掉后得相对前缀；对根树 `.` 即所有非根声明根的全路径前缀）；不得把祖先树根当排除面。`status_entries`/`staged_paths_with_mode`/`scope_paths`/`_worktree_drift`/`worktree_staleness`/`check_structure_freshness`/`_scope_matches` 产物前缀分类共用该 helper（映射 root-relative）。任务卡 `paths: ["web/"]` + 成员仓干净已暂存 ⇒ `verify` 不得报 `worktree_dirty: web/`；成员仓真实未暂存改动由成员树 `status_entries` 检出。
7. **明确不支持**：清单根外路径；被引用的成员仓目录本身不存在（exit 2 指引；未被引用按上条 WARN 跳过）；gitlink 本体路径封口；submodule 自动发现。

### 2.3 逐面行为（全部消费者对齐）

| 面 | v2 行为（新报告） | v1 分支 |
|---|---|---|
| `review_scope_core` | `normalize_tree_root`/`validate_scope_trees_shape`（纯，`review_policy`）/`validate_scope_trees`（现场，`cwd`）/`pin_trees`/`resolve_review_trees`/`tree_excluded_prefixes`/`manifest_digest`（纯，`review_policy`）/`split_tree_path`（root-relative→`(tree, tree_rel)` 单源）；`scope_digest` 只留 v1；`build_manifest(..., pin_refs=, schema_version=, review_rounds=, round_no=)`（`review_round` 先于摘要写入）；`entry_for(..., schema_version)` 规则 5；`load_manifest(path, root=)`；`verify_manifest`（重算内容字段 + 携带 `review_round` 合成摘要，四字段 diff）；`prior_round_scopes` 返回完整锚 dict `{round: {path: {"sha256": str, "base_sha256": str|None, "tree": str}}}`（v1 条目：`base_sha256=None, tree="."`；调用点 `atlas_review.py:543`、`cli_review_convert.py:318` 同步读 dict） | `build_manifest(trees=None)`/`scope_digest`/`verify_manifest` 旧分支；`entry_for` 默认 `schema_version=1` 保留第一块行为 |
| `scripts/atlas_review.py` | 可重复 `--tree`；`resolve_review_trees`（显式 `[.]∪explicit`＞声明＞最近报告快照回退＞`.`；paths/status 复核）；**`pin_trees` 在候选指纹前一次**；`staged_candidate(root, trees)`/`range_candidate(..., trees)` 逐树枚举（gitlink+树排除+各树产物前缀），`_candidate_digest` 含钉住 `trees` 与 `tree`；`_staged_paths`/`_staged_candidates`/`_latest_prior_entries`/`_incremental_breakdown`/`_inherit_prior_scope` 逐树并集；继承 `anchor_compatible`（v2 完整锚；v1 仅非删除且 `tree=="."`/`sha256` 等；v1 删除不继承必须重审）；**step 4 唯一序列**：`build_manifest(..., trees=trees, pin_refs=False, review_rounds={p: inherited.get(p, args.round)}, round_no=args.round)` 一次算摘要（删除事后 `:919-921` 循环）；`_write_worktree_staleness` 传 trees（函数本体 `:604`）；`seal_bug_anchor`（调用 `:976`、定义 `:625`）传 trees；`--dry-run` 的 `review_scope` 命令（`:907-908`）按解析树逐项拼 `--tree`；`executor=cli` 树 >1 启动前 exit 2 | 单树 CLI 执行器照旧；旧候选不匹配 ⇒ `cli.stale/` 重派 |
| `scripts/review_scope.py` | 可重复 `--tree`；缺省树 `[.]`；**缺省产 v2**；`--hash-source` 统一；`--base`/`--head` 逐树钉 OID（index 缺省 `--base HEAD`，unborn 写 `""`；worktree 无 `--base` 遇删除 `ScopeError` 指引「传 `--base <ref>`」；help 改「基线/树内 ref，参与删除锚与复算」）；`verify` 调 `load_manifest(path, root=root)` + `verify_manifest`（v1 不强制 root 一致） | 可 verify 旧 v1 manifest |
| `scripts/cli_review_convert.py` | `load_manifest(path, root=root)`；`verify_manifest`；`review_scope` 写 `schema_version:2`+`trees`+`files`（含 `review_round`）；摘要 `manifest_digest`；继承 `anchor_compatible` 完整锚（v1 删除拒继承）；prior dict 读取 | v1 manifest 旧分支 |
| `scripts/validate_review_report.py` + `_support/review_policy.py` | `review_policy` 纯标准库持有 `manifest_digest`/`validate_scope_trees_shape`/`anchor_compatible`；`validate_v4_report_fields` v2 形态 + `manifest_digest(report.trees, report.files)==report.sha256` + report 层 `review_round ≤ 报告 round` + `review_scope.schema_version` 判别 + v1 禁新字段；validator `--scope-manifest` 时现场层 `validate_scope_trees(root, trees)`（`--root` 可选缺省报告 `root`；校验 root 存在且为目录）并验 `report.trees/files/sha256` 全等与版本一致；**`--dir` 无 manifest 只做报告自身自检** | v1 形态不变；旧轮不带 manifest 只 WARN |
| `scripts/atlas_workflow.py` | `verify` 可重复 `--tree`；`resolve_review_trees(root, explicit, prior_scope=最新报告, paths=任务卡 paths, status_probe=成员仓状态)`；**下传解析后完整树集（含 `.`）序列化 `--tree` 逐项**（`--tree .` 或 `--tree . --tree web`）；`_has_staged_changes(root, trees)`、`_worktree_drift(root, scope_paths, trees)` 逐树并集（树排除前缀+gitlink 过滤） | 单树路径同现状 |
| `_support/change_set.py` | `_run`/tree helpers 改 `cwd` 无 `-C`；`staged_paths_with_mode(root, trees)`（`--raw --no-renames -z`）；`status_entries(root, trees=)`；`unstaged_content_paths(root, trees=)`；`scope_paths(root, unit, paths, trees=)`；`excluded_prefixes(root, unit, trees=)` 逐树（`.atlas/tasks/<unit>/` 仅根树）；`worktree_staleness(root, unit, paths, trees=)`（payload 记 `trees`；摘要仍 v1 `scope_digest`；`trees` 形状进 `review_policy` 校验）；`trees=None` 原行为 | `trees=None` 原样 |
| `_support/workflow_finish.py` | `_scope_matches` v2：按 `scope.trees` 逐树暂存并集（滤 gitlink+树排除+各树产物前缀）→ 重建内容字段（`build_manifest(trees=scope.trees, pin_refs=False)` 或等价逐树 `entry_for`）+ **按路径从 report `files[]` 携带 `review_round` 合成 `manifest_digest`** + 四字段比对；**`missing` 分支对删除条走四态**（见 progress 行：已提交/已生效删除 ⇒ 满足不报 `still_missing`，路径复活 ⇒ 按内容比较，`HEAD` 内容换届 ⇒ 漂移）；`check_structure_freshness(root, trees=None)`：声明树根豁免；有 v2 报告用报告 trees，报告缺 trees（v1/无报告）时回退 `resolve_review_trees(root, None, prior_scope=最新报告)`（prior 读最新审查目录 `review.json`，同源 `latest_review_dir`）；trees 穿透 `_validate_finish_gates`（`:1069`）/`preflight_finish`；staleness 复核 `:352-356` 用 `change_set.worktree_staleness(..., trees=报告树)` | 无 trees ⇒ 原逻辑逐字 |
| `_support/workflow_progress.py` | `_scope_drift` v2：按 `scope.trees` 逐树枚举暂存面（`cwd=tree_root` + 白名单模板 `diff --cached --raw --no-renames -z` 滤 gitlink；忽略外部根仓 staged；**不调 `build_manifest`（避免 `git status`）与 `ls-files` mode 探测**）、逐文件摘要；**删除条目四态（修复 r3-A C-1 / r4-A M1 / r4-B M1）**：仅 `hash_source=="index"` 报告做跨时间删除漂移——① `show HEAD:<tree_rel>` 成功 ⇒ 与**记录的** `base_sha256` 比（不等 ⇒ 漂移 + `recorded_base_sha256`/`current_base_sha256`）；② 失败且当前路径在树索引/工作树侧存在（删→提交→同路径复活）⇒ 按普通内容条目比 `sha256`（`absent != <new>` ⇒ 漂移/须重审）；③ 失败且索引/HEAD/工作树均无（已生效删除）⇒ 仅比 `sha256`（`absent==absent` 不漂移）；④ 先判 ② 存在性，再按 `git show` 失败原因分类：对象缺失/通道被拒（rc126）⇒ fail-closed 点名 `tree/rel/base OID`（路径不在树内属 ③）；`worktree`/`commit` 报告删除条不做跨时间删除漂移（同报告钉 OID 复算；progress/closure 只比 `sha256`，边界写明）；**`missing` 集**：记录删除条从 staged 消失时——树索引仍为 `D`（若还在暂存面则由 `recorded∩staged` 分支覆盖），或树索引与当前 `HEAD` 均无该路径，或 worktree 已生效删除 ⇒ 视为满足（不报 still_missing）；仅 `HEAD` 同路径有不同内容 ⇒ 按四态①判漂移、路径复活 ⇒ ②、对象通道不可判 ⇒ ④；非删除条按统一 `hash_source`；快速路径 `manifest_digest`（含携带 `review_round`）；`task_next_action`/`progress_snapshot`/`_get_staged`（`:287-292`）按报告 trees（有 v2 报告一律以报告 trees 为准；无报告/报告缺 trees（v1）时才用 `resolve_review_trees`，`prior_scope` 读最新审查目录 `product/reviews/<date>-impl-review-<unit>/review.json`，与 `workflow_finish.latest_review_dir` 同源；树不可解析 ⇒ WARN + `scope_unavailable` fail-closed，不导 `finish`，恢复路径 = 显式 `--tree` 或修 solution 声明后重跑 verify）；逐树产物前缀 helper | 无 `trees` ⇒ 原逻辑 |
| `scripts/review_closure.py` | `current_scope_anchor(root, rel, *, tree, hash_source, head=None, base=None)`（`rel` manifest-root-relative，内部 `split_tree_path` 得 tree_rel；返回 `{sha256, base_sha256}`）；非删除按 hash_source（commit 用钉住 `head`；index `:rel`；worktree 读盘）；**删除四态同 progress**（index 报告 current 侧 HEAD；worktree/commit 删除只比 `sha256`）；`current_scope_hash(root, rel, *, worktree)` 薄包装：`worktree→hash_source="worktree"`、否则 `"index"`、tree=根树 `.`（v1 调用兼容）；每 prior 轮用自身 `review_scope.trees`（v1 无 trees→根树）；未暂存集合 = 所有 prior + 最新轮 trees 并集；漂移判定 `anchor_compatible`（v2 完整锚；v1 非删除只比 `sha256`；**v1 删除条无锚视为不兼容**——仅最新轮同路径 v2 条目 current 锚与最新记录一致时放行，否则 `scope_drift` 带 `recorded_base_sha256: null`/`current_base_sha256`） | v1 路径按根树，现行为不变 |
| `_support/bug_backflow.py` | **与 issue #118（RFC-05）并行协调**：`source_snapshot(root, mode, base, artifact_paths, *, trees=None, exclude_prefixes=None)` / `_raw_entries(..., trees=None)`——HEAD **未**排除 `.atlas/tasks/**`；本 RFC **复用 #118 落地的 `exclude_prefixes`**（含内置 `.atlas/tasks/**` 与落点子树），按树映射过滤，**不另造第二套过滤层**；逐树 `diff --cached --raw --no-renames -z`（或 range `--raw base`）枚举、滤 gitlink + 树排除，产出 root-relative 成员路径（`web/...`）；调用方树来源 = 有 v2 报告用报告 `review_scope.trees`，无报告/报告缺 trees 用 `resolve_review_trees(root, None, prior_scope=最新报告, paths=任务 paths)`；`seal_bug_anchor` 传 trees；`validate_review_anchor` 同基座；首次落盘 trees 由 `[.]`→`[., web]` 时 `record.source.sha256` 变化属预期（两批各重推一次）。**边界（不重划 #118）**：不改 `analyze_impact` 标识符抽取/冲突 id/决策写入/`_diff_text`/`select_specs`；**成员-only 改动在 `analyze_impact` 仍只得 1 条 generic 待签冲突**（成员语义影响面不在本 RFC；成员路径只进 `implementation_files` 与 `validate_review_anchor` 覆盖对账，补断言）；`.atlas/tasks/**` 排除用例归 #118 既有节点，本 RFC 只补「成员暂存 + 报告未审 `web` ⇒ 点名」多树链路用例 | 无 trees 根仓枚举不变 |

### 2.4 兼容性与版本

- **v1 存量**：`load_manifest`/`verify_manifest`/`_scope_matches`/`_scope_drift`/`current_scope_hash`/`review_policy`/`closure` 保留无 `trees` 分支；v1 摘要行逐字节不变、旧报告不回写不追溯；`entry_for` 默认/显式 `schema_version=1` 保留第一块行为（`baseline_begin` 删除脏文件仍成功）。
- **新报告全 v2**（维护者拍板）；`review_scope.py manifest` 缺省 v2。
- **旧副本读 v2（精确）**：旧 `cli_review_convert`（`:326`）、旧 `review_scope.py verify`（`scope_digest` ≠ `manifest_digest`）、带 `--scope-manifest` 的旧 `validate_review_report`、旧 `workflow finish` **响亮 FAIL**；旧 `validate_review_report --dir` 不带 manifest 只发 v4 WARN 且忽略未知字段；旧 `review_closure` 是 WARN observer。升级须知：须 `atlas init` / `install.py --update` 才消费新报告；v1 旧报告继续可读。**回滚** = 重装旧版 + 未消费 v2 报告重审或前向修复，不提供双版本读面。
- **v1→v2 跨轮继承**：v1 非删除条目可继承（当前条 `tree=="."` 且 `sha256` 相等）；**v1 删除条目（`sha256="absent"`、无 `base_sha256`）不继承，必须列入本轮实审**（升级须知）；`prior_round_scopes` 返回完整锚 dict（v1 条目 `base_sha256=None, tree="."`）；转换器/继承/closure 同用 `anchor_compatible`，禁止回退只比 `sha256`。
- **旧 `cli.json`/派工候选**：候选指纹新增 `trees`/`tree` 维度，旧候选不匹配 ⇒ `cli.stale/` 归档重派。
- **unborn HEAD**：`base=""` 合法（无既有文件可删）；`pin_trees` 遇 `base_ref=="HEAD"` 且 unborn 写 `""`，其它坏 ref exit 2；`review_scope.py --hash-source index` 缺省 `--base HEAD` 不可解析写 `""`。
- **基线对象可达性**：v2 删除条（index/commit/worktree）验证/重建依赖 `show <base>:<rel>` 可读；浅克隆 `fetch-depth: 1`、GC/历史重写导致 base 对象缺失 ⇒ 响亮 `ScopeError` 点名 `tree/rel/base OID`；升级须知（CI 浅克隆足够 fetch depth）。
- **只读 git 包装器**：progress 可达路径全部 `cwd=<tree_root>`、无 `-C`；白名单模板 = `diff --cached --name-only --no-renames --diff-filter=ACDMRT -z`、`show <SPEC>` + **新增** `diff --cached --raw --no-renames -z`、`rev-parse --show-toplevel`（同步 `tests/test_guarded_continuation.py` shell 模板、Windows 内嵌 Python 分支 `:622-627`、`test_guarded_continuation_p2.py` 模板与 `_P1_SHOW_LINE` 闭包钉；P1 测试扩到 v2 单树/多树报告，断言零 126）；缺任一模板 ⇒ progress 退回路径级保守建议（不导 `finish`），补旧包装器反例。
- **solution 契约与升级须知**：树解析只读 `atlas.solution.yaml` `members[].path`；不改清单/锁/成员仓；solution 根仍拒绝 `workflow plan/run`；本 RFC 树绑定不是 solution Phase 2 baseline/freshness；不登记新后置项。升级行为：① solution 成员目录缺席且无被审/覆盖/任务/本轮解析来源引用 ⇒ 跳过 + WARN，被引用/显式/本轮来源 ⇒ exit 2；② `executor=cli` 多树 ⇒ exit 2（`--tree .`/`session` 出路）；③ **范围模式 `--from/--to` 默认多树**：同一 ref 须在全部声明树可解析，成员无同名分支 ⇒ exit 2（单树出路 `--tree .`）；④ `--tree .` 漏有效成员（仅 `atlas.solution.yaml` 声明成员；未声明成员不可发现）且其有暂存/脏改动或路径交集 ⇒ exit 2；普通仓首跑须显式 `--tree <member>`；⑤ `validate_review_report --scope-manifest` 现场校验要求报告 `root` 存在且成员树现场可达（fresh clone 未 clone 成员时对旧 v2 报告 FAIL，非 v1 回归）。
- **T3 旧资产兼容回答**：本批不给 `validate_review_report` 新增必填参数（`--scope-manifest` 既有）；旧发布版资产/旧 v1 报告走 v1 分支满足；新报告消费需重跑 `install.py --update`。
- **常量隔离**：`MANIFEST_SCHEMA_VERSION = 2` 独立；`SCHEMA_VERSION = 1`（apply baseline）不动。

### 2.5 最强反方与证伪条件

- **最强反方**：跨 10+ 处消费者 schema 大改；solution Phase 2 原本把成员 HEAD+dirty 划在未落地边界；真实 solution 根无任务卡；浅克隆/历史重写新增验证依赖；`executor=cli` 多树只能拒绝；验收/证伪命令增多使落地成本高。**并行风险**：`_support/bug_backflow.py` 正被 issue #118 修复批修改（`analyze_impact`/`implementation_files`），本 RFC 同文件只加逐树枚举，若两批同时落刀易冲突或重复过滤口径。
- **回应**：维护者 2026-12-23 拍板「全链 + 全 v2 + 显式树来源」；改动加性（v1 分支逐字保留）；树集合只来自显式 `--tree`/solution 声明（历史报告只作无声明时的延续回退）；真实消费形态 = 普通清单仓（`.atlas/tasks` + 根内成员仓）+ solution 根 review/converter/validator/closure；solution 根 `plan/run` 拒绝不变；多树 `executor=cli` fail-fast；浅克隆/对象缺失 fail-closed 且报错点名；**#118 协调**：本 RFC 不碰 `analyze_impact` 标识符抽取/决策写入，多树枚举复用 #118（RFC-05）落地的 `exclude_prefixes`（含内置 `.atlas/tasks/**`）并与 #118 修复批按接口对齐（先合 #118 或同批合流、共享同一过滤 helper），避免冲突 id 复用/漂移放大。若落刀后多树真实样本仍不通过 review/verify/finish，或任一篡改/继承/工作树改写不报红，或任务卡产物进入 `implementation_files`/冲突 id 漂移再现，则判方案失败。
- **证伪条件（`discriminating_check`，按输入面拆分）**：
  - **pre-fix 红证**（当前工作树已实跑，§4.5）：根仓+`web/` 成员仓夹具，`build_manifest(root, ['web/src/a.ts','web/src/b.ts'], base='HEAD', head='INDEX', hash_source='index')` ⇒ `ScopeError: index 中文件不存在：web/src/a.ts`。
  - **post-fix 绿**：`command` = `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_multi_repo_review_scope.py -q`（普通清单仓 root + `.atlas/tasks/U` + `web/` 成员仓）。
  - **`expected_if_false`**：
    ① `build_manifest(root, paths, trees=[{root:'.'},{root:'web'}], base='HEAD', head='INDEX', hash_source='index', pin_refs=True, round_no=1)` 仍报错 / `schema_version!=2` / 删除条缺 64-hex `base_sha256` / round 1 清单每条缺 `review_round=1` ⇒ 失败；
    ② **篡改 manifest（不重算 `scope_sha256`）**：`scope_sha256`、`files[].sha256|tree|hash_mode|base_sha256|review_round`、`trees[].root|hash_source|base|head` 任一 ⇒ `review_scope.py verify` 与 `validate_review_report --scope-manifest` 必 FAIL；**同步重算摘要**改 `review_round` 归属 ⇒ 转换器来源轮核验与 validator `reviewed` 对账必 FAIL（由专门用例覆盖）；
    ③a **篡改 report 且不改 `sha256`** ⇒ `validate_review_report --dir` 与 `--scope-manifest` 必 FAIL；③b **篡改 report 并同步改 `sha256`** ⇒ `validate_review_report --scope-manifest` 必 FAIL（`--dir` 无 manifest 锚不保证）；
    ④ manifest↔report 不一致（`files/trees/sha/版本`）⇒ `--scope-manifest` FAIL；
    ⑤ 旧 v1 报告不带 manifest 走 `--dir` 仍只 WARN（对照）；
    ⑥ **删除四态/`missing` 集**：暂存删除审→提交 ⇒ `progress` 不报、`finish`/`verify` PASS；范围审查已提交删除 ⇒ `progress` 不报「未暂存」、`closure` 无 `scope_drift`、不报删除漂移（边界）；`index` 报告下审时 base 与当前 `HEAD` 同路径内容换届 H1→H2 ⇒ 必报漂移（`recorded_base_sha256`/`current_base_sha256`；提交删除前后均可判）；删→提交→同路径新增暂存 ⇒ 判「内容已变/须重审」非「对象不可判」；对象缺失 ⇒ fail-closed 点名；任一误判 ⇒ 失败；
    ⑦ 首份 v2 报告后不带 `--tree`、根仓与成员仓同时有暂存改动 ⇒ `verify`+`review`+`finish` 不得 PASS 而漏成员路径；`verify --tree .` 必须按 `[.]` 单树（不得回捞成员），若**声明**有效成员有暂存/脏改动或路径交集 ⇒ exit 2（未声明成员不可发现，普通仓首跑须显式 `--tree <member>`）；
    ⑧ v1 旧报告夹具（含删除条）走 `validate`/`_scope_matches`/`_scope_drift`/`baseline_begin` 回归红 ⇒ 失败；
    ⑨ 多树 `bug_backflow` 枚举把 `.atlas/tasks/**`/需求落点产物计入 `implementation_files` 或冲突 id 随任务卡/树变化漂移 ⇒ 失败（与 issue #118 同判据）。

### 2.6 刺痛代价与长期维护成本

- **改动面**：约 10 个模块 + 8 个测试文件；v1/v2 双分支共存。消费者一致性靠 `review_policy` 纯 helper（摘要/形态/锚比较）+ `review_scope_core` helper + `tests/test_multi_repo_review_scope.py` 对拍钉。
- **运行成本**：每树一次 `git status`/`rev-parse` + 每文件一次 `show`/读盘；progress 多树逐树 `--raw` + `show`；`pin_trees` 每树若干 `rev-parse`。
- **升级阵痛**：新报告全 v2 ⇒ 旧 `.atlas` 副本消费新报告响亮失败；外部只读包装器需含三模板（`--no-renames`、`--raw --no-renames -z`、`rev-parse --show-toplevel`）；升级窗口 v1 删除条须重审；solution 根范围审查默认多树 ref 约束（`--tree .` 出路）。
- **并行协调**：`_support/bug_backflow.py` 与 issue #118（RFC-05）修复批同文件——本 RFC 部分只有逐树枚举，**复用 RFC-05 §2.2 的 `exclude_prefixes` + 内置 `.atlas/tasks/**`**（不另造第二套过滤层），不改 `analyze_impact`/冲突 id/决策；先合 #118 再按其接口落本 RFC，或同批合流并双跑 #118 回归用例；两批各重推一次 `source.sha256` 属预期。
- **边界**：只覆盖审查范围内容封口与相关收口链；不改 solution Phase 2 baseline/freshness 语义，也不承诺替代它。

### 2.7 明确不做与 issue #117 口径

- 不做：合并/提交成员仓代码、跨仓影响面/图谱、成员资产迁移（solution Phase 2/3/4 边界不动）；不在 solution 根开放 `workflow plan/run`；不改任务卡归属；不支持清单根外路径、gitlink 本体封口、submodule 自动发现、成员目录整体消失（被引用 exit 2/未引用 WARN）；不回写 v1 存量；不改 E2E/impact 语义；**不改 `bug_backflow.analyze_impact` 标识符抽取/冲突 id/决策写入**（归 #118）。
- **issue #117「整树退役」对账**：成员仓内**整棵子树/一批旧文件被删**（成员仓目录仍在）按逐文件 `D + base_sha256` 正常封口；若指**整个成员仓目录被移除**，不在本 RFC 支持面（被引用 ⇒ exit 2 指引），合并后在 issue 回复说明并保持该情形开放，不宣称全关。
- **成员语义影响面边界**：成员实现路径只进 `implementation_files` 与 `validate_review_anchor` 覆盖对账；成员-only 改动在 `analyze_impact` 仍只得 1 条 generic 待签冲突（成员 `_diff_text`/`select_specs` 语义面不在本 RFC，不重划 #118 边界）。
- **未声明成员**：拍板 #3 禁止自动发现 ⇒ 普通清单仓首跑须显式 `--tree <member>`；首份 v2 报告后由 prior 快照回退延续；`--tree .` 保护只覆盖 `atlas.solution.yaml` 声明成员。
- **solution 根范围审查**：`atlas review --from/--to` 默认多树要求同 ref 全树可解析（成员无同名分支 ⇒ exit 2 点名）；单树出路 `--tree .`；与「solution 根仍走 review+转换/校验/闭环」并存。
- **账本口径**：以上均为既有契约/边界与本 RFC 明确不做，非新增后置承诺，不入 `dropped` 账。

---

## 3. 改动面清单（落刀轮按此实现；与 issue #118 并行修复批协调）

- `_support/review_policy.py`：纯标准库新增 `manifest_digest`/`validate_scope_trees_shape`/`anchor_compatible`；`validate_v4_report_fields` v2 形态 + 摘要自检 + report 层 `review_round ≤ round` + `review_scope.schema_version`。
- `_support/review_scope_core.py`：`MANIFEST_SCHEMA_VERSION=2`；`normalize_tree_root`、`validate_scope_trees`（`cwd` 无 `-C`）、`pin_trees`、`resolve_review_trees`、`tree_excluded_prefixes`、`split_tree_path`、`tree_path_mode`；`scope_digest` 只保 v1；`build_manifest(..., pin_refs=, schema_version=, review_rounds=, round_no=)`；`entry_for(..., schema_version)`（规则 5；index 对已提交删除 `status 非 D + base 有` 也认删除）；`load_manifest(path, root=)`；`verify_manifest`（内容重算 + 携带 `review_round` 合成摘要 + 四字段 diff）；`prior_round_scopes` 完整锚 dict。
- `_support/solution.py`：只读复用 `load_manifest_lenient`/`_is_git` 口径。
- `scripts/atlas_review.py`：`--tree`；`resolve_review_trees`（显式 `[.]∪explicit`＞声明＞prior 回退＞`.`；paths/status 复核）；**`pin_trees` 在候选前一次**；`staged_candidate`/`range_candidate`/`candidate_fingerprint`/`_candidate_digest`/`_candidate_drift` 多树 + gitlink/树排除/产物前缀；`_staged_paths`/`_staged_candidates`/`_latest_prior_entries`/`_incremental_breakdown`/`_inherit_prior_scope`；step 4 唯一序列（`build_manifest(..., pin_refs=False, review_rounds=..., round_no=...)`，删 `:919-921` 事后循环）；`_write_worktree_staleness`/`seal_bug_anchor`（`:976`）传 trees；`executor=cli` 多树 fail-fast。
- `scripts/review_scope.py`：`--tree`；缺省 v2；`--hash-source`/`--base`/`--head` 逐树钉 OID；`load_manifest(root=)`；`verify`；帮助文案。
- `scripts/cli_review_convert.py`：manifest v2 自检/`manifest_digest`；`review_scope.schema_version=2`+`trees`+`files`（含 `review_round`）；继承 `anchor_compatible`；prior dict 读取。
- `scripts/validate_review_report.py`：`load_manifest(root=)`/`verify_manifest`；`report.trees/files/sha256` 与 manifest 全等；`review_scope.schema_version` 一致；`--root` 可选；现场层 `validate_scope_trees`；`--dir` 仅报告自检。
- `scripts/atlas_workflow.py`：`verify --tree`；`resolve_review_trees(prior_scope=最新报告, paths=任务卡 paths, status_probe=成员状态)`；`build_verify_review_cmd` 下传完整树集（含 `.`）；`_has_staged_changes(root, trees)`/`_worktree_drift(root, scope_paths, trees)` 树感知；`progress` 用报告 trees。
- `_support/change_set.py`：`_run`/tree helpers `cwd` 无 `-C`；`staged_paths_with_mode(root, trees)`；`status_entries(root, trees=)`；`unstaged_content_paths(root, trees=)`；`scope_paths(root, unit, paths, trees=)`；`excluded_prefixes(root, unit, trees=)` 逐树；`worktree_staleness(root, unit, paths, trees=)`（payload 记 `trees`；摘要 v1；trees 形状校验）。
- `_support/workflow_finish.py`：`_scope_matches` 多树 + 携带 `review_round` 摘要 + 四字段 + 产物前缀 + 删除条 `missing` 四态；`_tracked_unchanged` 按树；`check_structure_freshness(root, trees=None)` 豁免声明树根 + 报告缺 trees/无报告回退 `resolve_review_trees` + 穿透 `_validate_finish_gates`（`:1069`）/`preflight_finish`；staleness 复核 `:352-356` 传 trees。
- `_support/workflow_progress.py`：`_scope_drift` 多树 + `manifest_digest` 快速路径（含 `review_round`）+ 删除四态（含 `missing` 集/路径复活）+ `recorded_base_sha256`/`current_base_sha256`；`task_next_action`/`progress_snapshot`/`_get_staged` 按报告 trees/解析树；逐树产物前缀；`cwd` 白名单模板。
- `scripts/review_closure.py`：`current_scope_anchor(root, rel, *, tree, hash_source, head=None, base=None)`；`current_scope_hash` v1 薄包装；每轮自身 trees；未暂存并集；`anchor_compatible` + v1 删除重审/放行算法 + 删除四态。
- `_support/bug_backflow.py`（**与 #118 / RFC-05 并行修复批协调，勿动 `analyze_impact`**）：`source_snapshot(root, mode, base, artifact_paths, *, trees=None, exclude_prefixes=None)` / `_raw_entries(..., trees=None)` 增逐树 raw 枚举（滤 gitlink/树排除；**复用 RFC-05 的 `exclude_prefixes` + 内置 `.atlas/tasks/**`，不另造过滤层**）；调用方树来源（有 v2 报告报告 trees；无报告/缺 trees 用 `resolve_review_trees`）；`seal_bug_anchor` 传 trees；`validate_review_anchor` 同基座；本 RFC 只补「成员 `web/src/x.py` 暂存 + 报告未审 `web` ⇒ 点名」多树链路用例 + 「成员-only 改动 → 1 条 generic 待签冲突」断言；`.atlas/tasks/**` 排除用例归 #118 既有节点；落刀前先对齐 #118 的过滤/口径变更。
- 契约/门册：`shared/independent-review.md` v4 段（`:74`）/§10.1（`:196-207`）/跨轮（`:262`）补 scope 契约 v2、多树、删除锚、v1 兼容、删除四态与范围报告边界、gitlink 边界、升级须知；`shared/gates.md` 行 54/55/58/59 补 v2 判据 + 证据 + 用例数占位；`shared/closeout.md:154` 分模式两条完整命令（范围 `--hash-source worktree --base main --head <分支> --tree …`；staged `--hash-source index --base HEAD --head INDEX --tree …`）；`shared/solution.md:133` 边界注记；`docs/map/*` 行数/符号/计数锚刷新；`CHANGELOG.md` `[Unreleased]`。
- 测试：`tests/test_review_scope.py`（v2 多树/删除锚/`manifest_digest` 黄金向量 `round1`+`round2 继承`/篡改全字段+`review_round`/v1 兼容含删除/baseline 删除/worktree 无 base 删除报错/index 已提交删除删除条/嵌套树排除/区间 gitlink 过滤）、`tests/test_atlas_review.py`（多树候选/派工/继承完整锚+v1 删除不继承/CLI 多树拒绝/树解析优先级+显式并 `.`+solution 成员缺席/显式漏成员脏改/范围 refs/pin_trees 单次与候选同 base/seal_bug_anchor trees/已提交删除复算）、`tests/test_cli_review_convert.py`（v2 review_scope/树与 files 对账/继承核验/v1 prior/prior dict）、`tests/test_review_report.py`（trees/v2 形态/`manifest_digest`/report tamper ③a/③b/`--dir` 自检无 manifest 对照/v1 禁新字段/`review_round` 值域与篡改）、`tests/test_workflow_progress.py`（多树 finish↔progress 对拍/删除四态：暂存中/已提交/范围删除不误报/H2 换届/路径复活/对象缺失/`missing` 集/成员工作树改动/仅成员暂存展示格/无报告树解析/`recorded_base_sha256` 字段）、`tests/test_review_closure.py`（多树漂移/完整锚/删除四态/v1 删除 prior/未暂存/current_scope_anchor 参数含 head）、`tests/test_atlas_workflow.py`（`verify --tree .` 全量树下传/解析树集/根仓与成员同时暂存/结构新鲜度+`_validate_finish_gates` 穿透/树根嵌套哨兵/task paths=`web/`/solution 范围 ref exit 2）、`tests/test_guarded_continuation.py`+`_p2.py`（白名单模板加 `--raw --no-renames`、`rev-parse --show-toplevel`，同步 Windows 分支与 `_P1_SHOW_LINE`，P1 扩 v2 单树/多树）、新增 `tests/test_multi_repo_review_scope.py`（普通清单仓 + `web/` 成员仓全链 + 篡改/漂移/树根/嵌套仓/跨轮/solution 根/bug_backflow 成员枚举与成员-only generic 冲突断言）；新测试文件入 `tests/platform_skips.json` 分区、四轨夹具/基线按实时 `--collect-only` 重录、`shared/gates.md` 用例数与地图锚同批；补「无 `atlas.solution.yaml` 普通仓解析 `[.]`」「`review_scope.py manifest` 无 `--tree` 仍输出 `schema_version=2`」「`--dry-run` review_scope 命令按解析树拼 `--tree`」用例。
- **变异钉（落刀轮按现值续编，当前最大 M364）**：M365 `build_manifest` 树分派；M366 删除 `base_sha256` 写入/摘要参与；M367 `_scope_matches` 多树暂存并集/成员工作树保险；M368 `_scope_drift` 删除四态（暂存中/已提交/范围/路径复活/H2 换届）；M369 `verify_manifest`/`load_manifest` 自检与字段级 diff；M370 候选/派工多树枚举；M371 继承完整锚比较；M372 `verify` 树集解析/全量下传（`--tree .`/无 `--tree` 复跑/solution 范围 ref）；M373 树根 `show-toplevel`；M374 gitlink 过滤（staged+range）；M375 validator report↔manifest 对账 / report 摘要自检；M376 closure 完整锚/逐轮 trees/v1 删除放行算法/删除四态；M377 `change_set.worktree_staleness`/树根哨兵/嵌套树相对坐标；M378 转换器继承 `anchor_compatible`；M379 report `files`/`review_round` 自检与来源轮对账；M380 `resolve_review_trees` 单源优先级/显式并 `.`/solution 缺席/漏成员；M381 `entry_for` v1/v2 分派与 index 已提交删除；M382 `bug_backflow` 逐树枚举 + 复用 `exclude_prefixes`；M383 只读白名单新模板；M384 `build_manifest` `review_rounds` 先于摘要（round1/round2 清单自检 PASS）；M385 `missing` 集删除四态（暂存提交/复活）；M386 `--tree .` 漏声明成员且脏改/路径交集 ⇒ exit 2；M380 扩：无 `atlas.solution.yaml` 普通仓回落 `[.]`、`review_scope.py manifest` 无 `--tree` 仍 v2。

---

## 4. 验证与测试结果（落刀轮填写）

- 落刀轮必跑：全量 `ATLAS_TEST_ENV=macos` pytest 全绿；`python3 scripts/atlas_check.py --fast` OK；三层快检；installer golden 8/8（若触装配面）；慢车道按 `proposals/README.md` 附 `atlas eval host`（atlas-playground）Tier A 回归绿灯（必须实跑）；**与 #118 并行批合流后重跑 #118 回归用例 + 本批全量**。

### 4.5 留出验证

- **触发面核对**：落刀轮按 `shared/closeout.md` 步骤 3 附 `git diff --name-only` 与 `scripts/closeout_derive.py --diff-base <base>` 原始输出，逐条对照 DR4 段级锚路径族；拟改动路径见 §3（`_support/`、`scripts/`、`shared/`、`tests/`）；并行 #118 的 `bug_backflow.py` 改动按同批交叉对账。
- **修前红证（当前工作树已实跑，可复算）**：
  ```text
  # 临时目录建 root 清单仓（先 commit）与 web/ 独立 git 仓；web 内 git rm src/a.ts + 改 src/b.ts 并 add；
  # 调 review_scope_core.build_manifest(root, ['web/src/a.ts','web/src/b.ts'], base='HEAD', head='INDEX', hash_source='index')
  root_status= {'web/': '??'}
  build_manifest_error= ScopeError: index 中文件不存在：web/src/a.ts
  ```
- **post-fix 绿**：`tests/test_multi_repo_review_scope.py`（§2.5 command）+ 既有回归输出；落刀轮贴实跑输出。
- **反面包**：v1 旧 manifest/报告夹具（含删除条目）走 `test_review_scope.py`/`test_review_report.py`/`test_review_closure.py`/`test_workflow_progress.py` 全绿（显式反面包）。
- **三态结论**：`单案修复（无留出集）`——新能力扩展（多树 + 删除锚），非既有同根病案族；落刀后 `duty-review/QUEUE.md` 观察室登一行：owner=@维护者，补验期限=2027-01-31，升室判据=真实多仓审查回归或同类 `scope_stale` 误判再发，出室判据=连续两代无同类病案；车道【慢车道：契约/门禁面】。残留风险：真实 solution 根只覆盖 review→converter→validator→closure；`workflow finish/progress` 多树以普通清单仓（自带任务卡+根内成员仓）为验证形态；范围/commit 报告删除条不做跨时间删除漂移。

---

## 5. 评审意见处置表（r1–r5 双评 → r6）

| 轮次/编号 | 意见要点 | r6 处置 |
|---|---|---|
| r4-A/B C1 | `review_round` 入摘要后写入时机/载体/重建链未闭合（每份 v2 清单自检必挂） | 规则 4（manifest/report 共用同值 files；shape 层只验正整数，report 层验 `≤ round`）；规则 6（`review_round` 入摘要；同步重算时由转换器/validator 对账拦）；规则 8（`review_rounds`/`round_no` 入参在摘要前打标；生成序列 `pin_trees` 一次→继承→`build_manifest(pin_refs=False, review_rounds=..., round_no=...)`，删 `:919-921` 循环）；规则 7（verify 重算内容字段 + 携带 `review_round` 合成摘要；`_scope_matches` 同）；黄金向量 round1/round2；M384 |
| r4-A M1 / r4-B M1 | 删除条提交后落 `missing` 集误报；v2 index 不接受 clean 缺失路径；路径复活误判对象不可判 | 规则 5 index 补「非 D 且 base 可读 ⇒ 删除」；progress/finish `missing` 集四态；删除四态（HEAD 可读比；索引/工作树存在复活按内容比；均无已生效删除 sha-only；仅对象通道不可判 fail-closed）；`recorded_base_sha256`/`current_base_sha256`；M368/M385；证伪 ⑥ |
| r4-A M2 | 证伪 ③ 同步改 sha 时 `--dir` 必 FAIL 不可满足 | §2.5 拆 ③a（不重算摘要 ⇒ `--dir`+`--scope-manifest` FAIL）/③b（同步重算 ⇒ `--scope-manifest` FAIL，`--dir` 不保证）；§2.3 validator `--dir` 只报告自检；② 括注不重算摘要 |
| r4-A m1/m2/m3/m4/m5/m6/m7/m8/m9/m10/m11 + r4-B m1–m9 | 锚点 `:543`、规则 7 措辞、review_round 载体、shape 值域层、候选 pin 顺序、finish/progress 指引、bug_backflow 树来源、证伪⑥边界、solution 缺席与 prior 交互、M380、调用点清单、`current_scope_anchor` 签名/包装翻译、`--tree .` 暂存交集、升级须知编号/§2.7、gitlink 检测手段、树参数透传点（`seal_bug_anchor`/staleness 形状）、`prior_base` 术语、`load_manifest(root=)` v1 兼容 | §2.1 规则 4/6/7/8/9；§2.2 #1/#3（`--tree .` 漏成员脏改/路径交集 exit 2）/ #5（`tree_path_mode`）；§2.3 各对应行（`current_scope_anchor` 增 `head/base`、`current_scope_hash` 薄包装、`seal_bug_anchor:976` 传 trees、`worktree_staleness.trees` 形状校验、`recorded_base_sha256` 命名）；§2.4（编号 ①–⑤、范围 ref 写入、v2-only root 一致性）；§2.5（⑥ 按 index/范围分写、② 不重算括注）；§3 M380/M384–M386 |
| r4-A/B 保留项 | 维护者三项拍板、单源 `resolve_review_trees`、verify 全量树下传、`manifest_digest` 单源+黄金向量、v1 分支、`tree_excluded_prefixes`、`-C`/白名单、solution 缺席、range refs、M365–M383、D156 三态与 QUEUE 行 | 全部保留；本轮仅补 C1/M1/M2 与 minors
| issue #118 并行协调（新） | 并行会话修 `bug_backflow.analyze_impact` 标识符抽取/冲突 id/任务卡入 `implementation_files` | §1.2/§2.3 `bug_backflow` 行/§2.5/§2.7/§3：本 RFC 不碰 `analyze_impact`/决策写入/`_diff_text`/`select_specs`；逐树枚举复用 RFC-05 的 `exclude_prefixes`（含内置 `.atlas/tasks/**`），不另造过滤层；成员-only 改动仅得 1 条 generic 待签冲突（语义影响面归 #118）；调用方树来源明确；落刀先合 #118 或按同接口合流并双跑 #118 回归；证伪 ⑨ 与用例同判据 |
| r1–r3 既有处置 | 见 r2/r3/r4 版本 §5 | 全部保留于 §5（不重开）；本轮新增仅 r4→r5 行与 #118 协调行 |
| r5-A 7 Minor | 锚点 `:1005`/`:925-928`、规则 5 index 错误面互斥、删除条判据未钉、finish/progress 树来源互斥、#118 过滤口径未点名 RFC-05 `exclude_prefixes`、`solution.py` 懒导入、证伪⑥措辞 | 锚点改为 `:976`/`:625`/`:919-921`/`:287-292`；§2.1 规则 5 index 四态（D / 非 D+base 可读 / 路径不在基线 / 对象不可读）；规则 4 钉删除条 `sha256=="absent" && hash_mode=="absent"`；finish/progress 行有 v2 报告用报告 trees、无报告/缺 trees 才回退 `resolve_review_trees`；§2.3 bug_backflow/§2.6/§3 点名 RFC-05 `exclude_prefixes`；§2.2 helper 内 `solution.py` 懒导入；证伪⑥ 改「审时 base 与当前 HEAD 内容换届」 |
| r5-B C1 | `resolve_review_trees` 把「无 `atlas.solution.yaml`」当 `SolutionError→exit 2`，普通清单仓主路径全灭 | §2.2 #1 ② 两分：文件不存在 ⇒ 无声明回落 ③/④；仅存在但解析失败/空 members/非法 path ⇒ exit 2；§3 补「无 solution 文件普通仓 → `[.]`」用例；M380 扩 |
| r5-B M1 | 「沿用 `artifact_paths`」与 HEAD 不符且与 #118 双所有权 | §2.3 bug_backflow/§2.6/§3：明说 HEAD 未排除 `.atlas/tasks/**`，复用 RFC-05 `exclude_prefixes`，签 `source_snapshot(...,*,trees=None,exclude_prefixes=None)`；排除用例归 #118 节点，本 RFC 只补成员多树链路用例；两批各重推 `source.sha256` |
| r5-B M2 | 成员路径进 `implementation_files` 后 `analyze_impact` 仍只跑根仓 diff ⇒ 成员-only 改动只得 generic 冲突 | §2.3 bug_backflow + §2.7：明写语义影响面边界（成员路径只进 implementation_files/覆盖对账，成员-only 得 1 条 generic 待签冲突，不扩展 `_diff_text`/`select_specs`），补断言 |
| r5-B M3 | `--tree .` 保护只对声明成员生效，与 ⑦ 表述不符 | §2.2 #3/§2.4④/§2.5⑦/§2.7：保护限 `atlas.solution.yaml` 声明成员；未声明成员不可发现，普通仓首跑显式 `--tree <member>`，首份报告后 prior 回退兜底 |
| r5-B M4 | §2.5 ① 缺 `base/head`，删除条不可复算 | §2.5 ① 补 `base='HEAD', head='INDEX'` |
| r5-B m1–m11 | 锚点、规则 8 `null` 值、黄金向量措辞、progress「不调 entry_for」过宽、missing 措辞、v1 调用点漏 `:230`、四态③/④判别、prior 读面、`scope_unavailable` 恢复、CLI 默认 v2 断言、dry-run 透传、回滚说明 | 全部落 §2.1 规则 6/8、§2.3 progress/finish/atlas_review、§2.4 回滚句、§2.5、§3；M380/M384 补断言 |
| 落刀记录 | 2026-12-23 维护者「按 r6 落刀」 | 代码随 `15caa3b`（并行 #118 同批共享文件合流）合入并推送；新增 `tests/test_multi_repo_review_scope.py` 9 条；四轨 collected 3178；全量 3168 passed / 10 skipped / 14 subtests；`atlas_check --fast` OK。 |
