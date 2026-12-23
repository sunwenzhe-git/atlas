# REVIEW-20261223-04-b · RFC-20261223-04 r1 独立评审（B 路）

> 轮次：r1 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（B 路，只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（187 行；工作树未跟踪）
> 事实基线：`HEAD = ae9f6ed`；工作树含 17 个未提交修改（含「第一块：单仓删除路径解析」修复与新增测试、`CHANGELOG.md:13` 草案登记）+ 1 个未跟踪 RFC；核对以工作树为准

---

## 独立复述

**（A）这份方案提议做什么**：把 v4 内容封口清单升级为 schema v2，在 `scope-manifest.json` 增加 `trees[]`（相对清单根的若干受审 git 树，每树绑定 `hash_source`、钉住的 40 位 `base` commit OID 与 `head`），`files[]` 保持相对清单根路径并新增 `tree` 字段；删除条目从 `sha256="absent"` 升级为再记录 `base_sha256`（从钉住的基线树读取被删 blob 摘要），`scope_digest` 的 v2 条目行纳入 `tree` 与 `base_sha256`。树集合按声明解析：`--tree` > `atlas.solution.yaml` 成员 > `.gitmodules` submodule > `[.]`；`scope_core`、`atlas_review`（候选/派工/暂存/继承）、`review_scope.py`、`cli_review_convert`、`validate_review_report`/`review_policy`、`workflow_finish`、`workflow_progress`、`review_closure` 全部增加 v2 多树分支，v1 分支逐字保留，新报告缺省走 v2。明确不做：不合并成员仓、不做跨仓影响面/图谱、不在 solution 根开放 `workflow plan/run`、不支持清单根外路径、不支持成员目录整体消失、不支持 submodule gitlink 本体路径、不回写 v1 存量、不改 `worktree_staleness`/`impact`/E2E。

**（B）按文档，现有系统如何工作**：现系统只有单根 manifest：`review_scope_core` 的 `git_status_map`/`entry_for` 只对当前 root 跑 `git status`/`git show`，顶层仅一组 `root/base/head/hash_source`；`normalize_rel` 拒绝绝对路径与 `..`；删除项只记 `absent`，`scope_digest` 只哈希 `path+sha256+hash_mode`。`atlas review --staged` 直接以 `coverage.completed[]` 调 `build_manifest(hash_source="index")`，暂存候选/路径只枚举当前仓，跨仓或删除路径会报 `index 中文件不存在`。`workflow_finish._scope_matches` 只取当前仓 `staged_files` 并重建单根 manifest，跨仓条目落 `missing`（`_tracked_unchanged` 查不到）⇒ `scope_stale`；`_scope_drift` 与 `review_closure.current_scope_hash` 同样单仓。submodule 情形下 `git show :sub` 失败、`git status` 只报 `M  sub`；工作树已先修单仓删除路径（`--no-renames`、保留 `D`、`base` 树已提交删除、只读 git 包装器模板同步），本 RFC 不重开。

---

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| §1.3 第一块修复已在工作树 | ✅ | `git diff` 实证：`_support/review_scope_core.py:66-105` 加 `--no-renames` 且非 `??` 状态保留；`:108-134` `entry_for` 支持 `base` 删除；`scripts/atlas_review.py:484-497` 加 `--no-renames`、`:565-578` 传 `status_map`；`_support/workflow_finish.py:101-116` 加 `--no-renames`；`tests/test_guarded_continuation.py:406-413`、`tests/test_guarded_continuation_p2.py:418` 模板同步 |
| `review_scope_core.py` 锚点 `:66-105`、`:40-55`、`:108-156`、`:162`、`:174-196`、`:217` | ⚠ | 行为属实；`git_status_map` 66-105、`entry_for` 108-159、`scope_digest` 162、`build_manifest` 174-194、`verify_manifest` 217-233。行号 `66-105` 未覆盖 `entry_for`，`174-196` 尾部多 2 行 |
| `scripts/atlas_review.py:895-928`、`_staged_paths:484`、`_staged_candidates:534`、`staged_candidate:345` | ✅ | step 4 在 `:895`，`build_manifest` 调用 `:916-918`，写盘 `:922`；函数定义行号均对 |
| `_support/workflow_finish.py:138-225` `_scope_matches` 单仓、跨仓落 `missing` ⇒ `scope_stale` | ⚠ | 行为属实（`:154` `staged_files(root)`，`:160` 单根重建，`:206-213` `_tracked_unchanged` 失败）；函数实际到 `:227` |
| `_support/workflow_progress.py:134-233` `_scope_drift` 单仓；只读包装器下用 `cwd` 跑 `staged_files`/`show` | ✅ | `:104-108` 拒绝码 126、`:111-117` `_blob_digest`、`:129` `_worktree_digest`；与 `tests/test_guarded_continuation.py:395-413` 模板一致 |
| `scripts/review_closure.py:71-78` `current_scope_hash` 单仓 | ✅ | 实为 `:71-79` |
| `shared/solution.md:133`（另 `:24`） | ✅ | `:24` untracked 且不被 ignore；`:133` 原文逐字命中「Phase 2 的 baseline/freshness 必须把成员 HEAD + dirty 纳入」 |
| `shared/independent-review.md:74`、§10.1 `:200-202`；`shared/gates.md:55/58/59`；`shared/closeout.md` 步骤 10 | ✅ | `:74` v4 摘要口径、`:196-207` §10.1、行 55/58/59 落在 review_scope/atlas_review/issue #112 行；`closeout.md:154` 确有 `review_scope.py manifest` 手工条（但无 `--base`/`--hash-source`/`--tree`） |
| 临时仓 `build_manifest(root, ['web/src/a.ts','web/src/b.ts'], hash_source='index') → index 中文件不存在` | ✅ | 按 `:146-156` 代码路径可复现；因只读约束未实跑临时仓 |
| submodule `git show :sub` 报 `fatal: bad object :sub`、`git show :web/src/a.ts` 失败 | ⚠ | 未复跑（只读约束）；gitlink 非 blob、`show :path` 解析父仓索引路径的语义与该行为一致 |
| 旧副本读 v2「响亮 FAIL」 | ⚠ | `cli_review_convert`/`review_scope.py verify`/`finish` 确会 FAIL；但旧 `validate_review_report` **不带 `--scope-manifest` 时只 WARN**（`:206-214`），旧 `review_closure` 只会产生 WARN 而非 FAIL（观察面） |
| 「暂存模式恒有基线」「单仓新报告也获得 `base_sha256` 删除锚」 | ❌ | `scripts/review_scope.py:144-150` 无缺省 `--base`（help 还写「只作人读，不参与 scope_sha256」），`shared/closeout.md:154` 手工配方亦无 `--base`；`git rev-parse --verify HEAD^{commit}` 在无提交（unborn HEAD）的新仓失败，现行为可用、v2 会 exit 2 |
| 「`workflow_progress` 多树不新增 argv 模板 / 包装器白名单不再新增模板」 | ❌ | 与 §2.1 规则 5 的 `git -C tree_root cat-file -e <base>^{commit}` 冲突：`tests/test_guarded_continuation.py:400-413`、`:609-628` 白名单只放 `diff --cached --name-only [--no-renames] …`、`rev-parse --verify HEAD`、`show <SPEC>`，`-C` 被显式 deny、`cat-file` 未放行；`review_scope_core.entry_for:128,148` 用 `git -C`，在包装器下会被拒（rc 126 被当作非零，worktree 分支可能退成「文件不存在」） |
| `_support.solution.load_manifest_lenient` 存在且只读 | ✅ | `_support/solution.py:3627-3641` 仅 `parse_manifest_text`，不写盘、不 lock；但跳过 `validate_manifest`/`_safe_rel`（`:605`），成员路径需另行 `normalize_tree_root`，`SolutionError` 需转 exit 2 |
| 当前最大变异编号 M364 | ✅ | `docs/map/gates.md:64` 与 `tests/test_solution_requirement_create.py:408` 一致 |
| RFC 未列出的关键消费者/前置 | ❌ | `scripts/atlas_workflow.py:1260-1282`（verify 组命令无 `--tree`）、`:1799-1806`（`_has_staged_changes` 只看 root）、`:1808-1824`（`_worktree_drift` root-only）、`:1735` staged cache；`_support/workflow_finish.py:691-707,710`（结构新鲜度把未跟踪成员树判未申报脏面）、`:765`；`_support/change_set.py:99-106,176-193,266`（`unstaged_content_paths`/`scope_paths`/`worktree_staleness` root-only）；`_support/bug_backflow.py:862-906`（`validate_review_anchor` 用 `review_scope.files` 路径集对账 `implementation_files`）；`_support/review_policy.py:394-448`（`validate_v4_report_fields` 只校验 path/sha256/review_round，无 `trees`/`tree`/`base_sha256` 形态） |
| issue #117「整树退役」由本案覆盖 | ⚠ | 无法离线取 issue 原文；RFC §2.2:106 与 §2.7:154 明确排除「成员目录整体消失」与 gitlink 本体，若 issue 的「整树退役」即退役整个成员树，本案只能关一半 |
| RFC 自身「solution 根拒绝 `workflow plan/run`、多树 finish 可能无消费者」 | ✅ | `scripts/atlas_workflow.py:313-316,364,1845` 实证；这正是 C2 的根因之一 |
| 旧候选/派工不匹配 ⇒ `cli.stale/` 重派 | ✅ | `scripts/atlas_review.py:426-463,446-470`，候选摘要含 files 规范 JSON，新增 `tree`/`trees` 即变摘要 |
| 门册/测试计划与三副本义务 | ⚠ | 当前锚点与测试数吻合（`test_review_scope.py=13`、`test_atlas_review.py=40` 等）；但新增 `tests/test_multi_repo_review_scope.py` 未说明落入 `tests/platform_skips.json` 分区、未列对应 `gates.md` 用例数锚；变异钉 M365-M370 未覆盖继承/闭环/校验器/转换器 |

---

## Critical

### C1（P0）树根合法性判据太弱：父仓会“兜底”，可能静默哈希错文件并放行
- **锚点**：RFC §2.1 规则 1（`:82`）、§2.2（`:102`）；对照 `_support/solution.py:798-810`（已有正确范式 `_is_git`：`rev-parse --show-toplevel` 解析后必须等于成员目录）。
- **现象与场景**：`git -C <root>/<tree> rev-parse --git-dir` 对**父仓内的任意普通子目录**都成功（返回父仓 `.git`）。当用户 `--tree web` 而 `web` 只是根仓子目录、或 solution 成员目录是空目录/成员未 clone、或 submodule 未 init 只留空目录时，该检查全部通过。随后 `git -C web show :src/a.ts` 实际按**父仓索引根**解析（`:path` 不随 `cwd` 变），可能取到根仓 `src/a.ts` 的 blob，却记在 `web/src/a.ts` 名下；`verify_manifest`、`_scope_matches` 复算走同一条错路，摘要一致而 PASS。
- **影响**：内容封口静默封错文件，且所有门同判为通过；「树根不存在/不是独立仓 ⇒ exit 2」的承诺失效。
- **修改建议**：树根校验改用 `git -C <tree> rev-parse --show-toplevel` 解析结果与 `tree.resolve()` 相等（复用 `_support/solution.py::_is_git` 口径；必要时同时要求 `--show-prefix` 为空），根树 `.` 可保留原口径；新增反例测试：`--tree <根仓子目录>`、空成员目录、未初始化 submodule 目录。

### C2（P0）宣称的 verify→finish 链仍被 root-only 前置拦死，且 `--tree` 不在主入口透传
- **锚点**：`scripts/atlas_workflow.py:1260-1282`、`:1799-1806`、`:1808-1824`、`:1354`；`_support/workflow_finish.py:691-707`、`:710` 起、`:765`；RFC §2.3 只改 `_scope_matches`/`_scope_drift`，§2.5 证伪命令①直接调 `atlas review`。
- **现象与场景**：目标形态下成员仓先暂存改动而 root 索引为空时，`atlas workflow verify` 的 `_has_staged_changes(root)` 直接判 `staged_empty` 暂停；`build_verify_review_cmd` 根本不传 `--tree`，显式声明的多树只能绕过 workflow 手工跑 `atlas review`；`_worktree_drift` 只看 root status，成员工作树漂移不可见；`finish` 的结构新鲜度用 `git ls-files --others` 把未跟踪成员目录整体报成未申报脏面（solution 契约反而要求成员 untracked 且不 ignore：`shared/solution.md:24,90`），除非逐条写 `structure.local_dirty_paths`。此外 RFC §2.5:136 自认 solution 流程里审查报告在根、任务卡在成员仓，多树 `finish` 消费者本身可能不存在。
- **影响**：方案验收链与真实收口链脱节；按 §2.5 证伪命令实跑也无法证明 `verify` 入口可用。
- **修改建议**：要么把「verify 对多树 staged/worktree 取并集 + 透传 `--tree` + 结构新鲜度对声明树根豁免/要求显式申报 + 成员任务卡/根报告对账」纳入改动面与测试；要么把本轮范围收窄为「直接 `atlas review`（不承诺多树 `workflow verify/finish` 全链）」，删除相关验收断言并写清残留。不能保留「多树 finish 门 + 只改 `_scope_matches`」的半链状态。

### C3（P0）删除基线锚在增量继承与跨轮闭环被绕过，`base_sha256` 可被「洗」成未审内容
- **锚点**：`scripts/atlas_review.py:565-578`（仅比 `current.get("sha256") == sha`）、`_support/review_scope_core.py:265-273`（`prior_round_scopes` 只返回 `path → sha256`）、`scripts/cli_review_convert.py:312-325`（继承只核 `recorded.get(path) != sha`）、`scripts/review_closure.py:399-430`（`absent == absent` 即跳过）、RFC §2.3 表 `_inherit_prior_scope` 行（`:115`）与 §2.3 `review_closure` 行（`:122`）。
- **现象与场景**：r1 审了删除 `old.ts`（基线内容 H1，记 `absent` + `base_sha256=H1`）；随后 HEAD 前进了内容 H2 的 `old.ts` 并再次暂存删除，r2 只审别的文件。`entry_for` 当前条目仍为 `absent`（新 `base_sha256=H2`），继承比较只看 `sha256="absent"` 相等 ⇒ 自动继承并入 r2 manifest，而 `base_sha256` 重算为 H2；跨轮闭环同样因 `absent == absent` 不告警。结果：**从未被审过的 H2 删除被继承进封口**，RFC 标题承诺的「删掉的是哪一份内容入签」在最常见的 r≥2 路径失效。
- **影响**：删除内容封口出现假 PASS；M366/M369 现有钉子接不住该路径。
- **修改建议**：继承比较改为整条内容锚（`sha256` + `base_sha256`，或 `path/tree/sha256/base_sha256`）；`prior_round_scopes` 返回完整锚；`cli_review_convert` 继承核验同口径；`review_closure` 漂移比对补 `base_sha256`（基线树重算）；补 r≥2 删除内容换代用例与对应变异钉。

---

## Major

### M1 规则 5 的 `cat-file -e <base>^{commit}` 与只读 git 白名单互斥（无法按文落地）
- 规则 5（`:86`）要求「路径不存在 vs base 对象不可读」可区分（前者省略字段、后者 `ScopeError`），需要 `cat-file` 或解析 `show` stderr；但 §2.4（`:132`）自称「不新增 `-C` 等模板」，§3（`:171`）要求 `test_guarded_continuation`「白名单不再新增模板」。`tests/test_guarded_continuation.py:400-413` 实测白名单仅 `diff --cached --name-only [--no-renames] …`、`rev-parse --verify HEAD`、`show <SPEC>`，`-C` 直接 deny、`cat-file` 不存在；`entry_for`（`:128,148`）自带 `git -C`，在 `workflow_progress` 封装下无法按预期使用（rc 126 在 worktree 分支被吞成「文件不存在」）。
- 修法：明确二选一并写进行为表：(a) 白名单新增 `cat-file -e <OID>^{commit}` / `cat-file -e <OID>:<path>`（并同步两处测试模板与 `test_p1_readonly_git_closure_covers_progress_index_judgment`）；或 (b) 只允许 `show <SPEC>` 且任何非零一律 fail-closed（此时「基线树缺路径」不能省略，要改为把「不在基线树」写成显式 `base_absent` 标记，避免与对象缺失混淆）。同时明确 `workflow_progress` 不复用 `entry_for` 的 `-C` 分支。

### M2 submodule gitlink / `.gitmodules` 默认解析把正常仓库拖入新失败面
- **锚点**：RFC §1.2:47、§2.2:99,106、§2.4:132；`_support/workflow_finish.py:154-160`；`shared/solution.md:90`（solution 明确禁止 submodule+成员混用）。
- **现象**：(1) 父仓只要 `.gitmodules` 存在，第 3 步自动把未初始化的 submodule 路径列为树；结合 C1 弱检查会误绑父仓，即使修好 C1 也会让**任何**该仓的 `atlas review`（哪怕只审根文件）exit 2——既有项目升级即回归。(2) submodule 指针更新时父仓 `git diff --cached` 必有 gitlink 路径 `sub`；RFC 规定 `files[]` 含 gitlink 路径 → exit 2，但 `_scope_matches` 的多树 staged 并集仍会把 `sub` 送进 `build_manifest`（`git show :sub` 失败 / 变成「暂存区内容无法重算摘要」或 extra_other），导致 `sub` 内部文件已审也收口失败，正常 submodule 更新永远无法通过。§2.2 既说支持「其内部文件经 `sub` 这棵树绑定」，又让父仓 gitlink 无法封口，两处未收敛。
- 修法：为 gitlink 定义一等条目（如 `sha256="gitlink:<oid>"`、`hash_mode="gitlink"`，父树以 commit OID 封口）或明确把父树 gitlink 从暂存面枚举中排除并写清「指针变更封口缺口」；`.gitmodules` 自动发现改为显式 `--tree`（或至少只纳入已 init 且 `--show-toplevel` 匹配的树，缺失仅对涉及路径报错），并补未 init 仓/指针更新用例。

### M3 `worktree_staleness`、A1 与跨轮未暂存检测仍 root-only，成员工作树审后改动可绕过 finish
- **锚点**：RFC §2.7:155「不改 `worktree_staleness`」；`_support/change_set.py:99-106`（`unstaged_content_paths` 根仓 diff/status）、`:176-193`（`scope_paths` 只 `staged_files(root)`）、`:266-274`（`worktree_staleness`）；`_support/workflow_finish.py:352-356`；`scripts/review_closure.py:399-420`。
- **现象**：v2 `index` 报告审完后，成员仓工作树再改而**不 `git add`**：`_scope_matches` 比索引（未变）PASS；`worktree_staleness` 在成员无任务卡时作用域不含成员路径（或 `status_entries(root)` 看不到成员），摘要不变 PASS；`_scope_drift` index 模式只读 blobs 也看不到；`review_closure` 的 `unstaged` 集合同样缺成员。结果「审后工作树变化」的保险丝对成员树失效。
- 修法：把声明树纳入 `scope_paths`/`status_entries`/`worktree_staleness`/`unstaged_content_paths` 的树感知版本，或至少在 v2 finish 对每条实审成员路径校验「工作树内容 == 索引内容」（dirty 即 fail-closed）；补「改成员工作树不暂存 ⇒ finish 必红」与「verify 前置 `_worktree_drift` 检出」用例。

### M4 无提交仓（unborn HEAD）与 `review_scope.py manifest` 缺省无基线：新报告缺 `base_sha256` 且会回归既有可用路径
- **锚点**：RFC §2.1 规则 2/5（`:83,86-88`）、§2.4（`:128`）；`scripts/review_scope.py:144-150`；`scripts/atlas_review.py:911-917`；`_support/review_scope_core.py:146-156`。
- **现象**：(1) 新项目尚无首个提交时，`atlas review --staged` 现可工作（index 模式下 `base="HEAD"` 只是字符串，不解析）；v2 要钉 `git rev-parse --verify HEAD^{commit}` ⇒ 直接 exit 2。(2) 手工 `review_scope.py manifest`（`shared/closeout.md:154`）不带 `--base`，即使 `--hash-source index` 也拿不到基线，删除条目不会写 `base_sha256`，与「暂存模式恒有基线」「单仓新报告也获得删除锚」矛盾。
- 修法：把「base 钉 OID」定义为可选：无 HEAD（unborn）或未传 `--base` 时 `base=""`（且此时不存在可删除的 HEAD 路径，逻辑自洽）；`review_scope.py manifest` 在 `--hash-source index` 下缺省 `--base HEAD`（若 HEAD 存在则钉、否则空）；更新 closeout 配方与测试。

### M5 遗漏消费者与路径基座：`bug_backflow`、`review_policy` 形态、报告 trees 与 manifest trees 对账
- **锚点**：`_support/bug_backflow.py:862-906`（`validate_review_anchor` 用 `review_scope.files` 的 `path` 集合对账 `record["source"]["implementation_files"]`）；`_support/review_policy.py:394-448`；`scripts/validate_review_report.py:215-220`；`scripts/review_closure.py:388-420`。
- **现象**：(1) 多树报告若在根产出、`implementation_files` 为成员仓相对路径（或反之），改名/前缀差异会让变更类任务在 finish 判「实现文件未进入实审集」；RFC 消费者清单未提该消费者，也未声明路径基座对齐规则。(2) validator 只核 `review_scope.sha256 == manifest.scope_sha256` 与 `verify_manifest(manifest)`，**不核报告内 `review_scope.trees` 与 manifest 的 `trees` 一致**，也不校验 `files[].tree`/`base_sha256` 形态（RFC 表 `:119` 只写了 trees 块形态与 v1 的模糊问号「出现即不合法？」）；finish 却用报告的 `trees` 复算。(3) `review_closure` 用**最新轮**的 trees 解释全部 prior 轮路径；树集合变更（增删成员）时 prior 路径解析可能落到根树或报错。(4) `REVIEW_PREFIXES` 在 `_scope_matches:186`/`_scope_drift:186` 是根相对常量，成员内审查产物 root-relative 路径（如 `web/product/reviews/…`）会被误归 `extra_other`。
- 修法：明确 v2 报告 paths 的唯一基座并让 `bug_backflow` 同口径（或显式声明该面暂不适配并 fail-closed 指引）；`validate_v4_report_fields` 增补 `trees`/`tree`/`base_sha256` 形态与「v2 files 必有 tree、base_sha256 仅 deletion」；validator 加 `report.trees == manifest.trees` 对账；closure 按各轮自身 trees 解析；extra 分类用各树映射后的产物前缀。

### M6 issue #117 的「整树退役」未对齐，可能无法关闭 issue
- **锚点**：RFC 标题与 `:5` 引述「多仓共同审查和整树退役」；§2.2:106「成员仓目录本身不存在 → exit 2」；§2.7:154「不支持成员目录整体消失后的树绑定、不支持 submodule gitlink 本体路径封口」。
- **现象**：若「整树退役」指退役/删除整个成员仓或整棵嵌套 git 树（目录连同 `.git` 一起消失），本方案明确不支持；若仅指树内逐文件删除（树仍在），则可表达但需在 issue 里改口，否则合入后仍应保持 issue open。另 solution 成员是 untracked（`shared/solution.md:24`），fresh clone 本身缺成员目录，同样触发 exit 2。
- 修法：与 issue #117 逐条对账并写下「已解决 / 未解决（登记后置或观察）」；如要覆盖整树消失，需要增加「树被移除」的记录形态（例如 `tree: removed` + 基线树 OID + 目录级摘要），不能以 exit 2 收尾就宣称解决。

### M7 验收与格式义务尚不合规：证伪命令不可复算、与规则 5 自相矛盾、D156/车道义务缺项
- **锚点**：RFC §2.5:138-141；§4.5:180-183；§3:170-171；`proposals/TEMPLATE.md` §2.2/§2.3；`proposals/README.md` §2.1（慢车道）；`duty-review/README.md:35`（D156）。
- **现象**：(1) `discriminating_check.command` 是场景叙述（临时夹具 + `atlas review --staged --unit U --expected-files 3` + 假 CLI coverage + 重跑 `check_task_review_passed`/`finish`），不是可复算命令/夹具路径，且步骤①绕过 `workflow verify`（见 C2）。(2) `expected_if_false` 写「把 `base` 改成不含该文件的提交（基线树读不到）→ 必须 FAIL/`ScopeError`」，与规则 5「基线树里不存在该路径 → 省略该字段」矛盾（只有改 manifest 不改摘要或 base 对象缺失才应 FAIL/ScopeError；基线树缺路径且重算摘要时应是 omit + 摘要变化）。(3) §4.5 触发面核对只写「待落刀轮附」，未粘贴原始输出；「单案修复（无留出集）」需评审确认「确无可行留出集」并给残留风险，当前仅一句断言；QUEUE 观察行还是「拟」，且慢车道涉及校验/工作流运行时按 `proposals/README.md:58` 须附 `atlas eval host` Tier A，RFC 未提。(4) :148「若未来 Phase 2 统一…可整块回收 v2 分支」是未来承诺措辞，无 `DEF-YYYYMMDD-NN`（当前扫描器只认中文「阶段 2」，英文 `Phase` 逃逸；按 AGENTS 后置三态仍应登记或改写为明确不做）；且与 `shared/solution.md:133,175` 的 Phase 2 边界表述存在文档冲突，需同步说明「review_scope 的树绑定不是 solution baseline/freshness」。

---

## Minor

1. **锚点小偏差**：`_support/review_scope_core.py:66-105` 未含 `entry_for`（108-159）；`build_manifest` 到 194；`_support/workflow_finish.py:138-225` 实际到 227；`review_closure.py:71-79`。建议落刀时顺手校正，避免 REVIEW 复核无法定位。
2. **`SCHEMA_VERSION` 共享**：`_support/review_scope_core.py:24` 同时被 `apply-baseline.json`（`:308`）使用；不要把全局常量直接改成 2，建议新设 `MANIFEST_SCHEMA_VERSION`，保持 baseline schema_version=1。
3. **文档口径**：`scripts/review_scope.py:148-149` 的 `--base/--head` 仍写「只作人读，不参与 scope_sha256」，与 v2 `base_sha256` 入签矛盾；`shared/independent-review.md:262`（§11 跨轮闭环）、`shared/solution.md:133` 边界说明未在 §3 列出；`docs/map/*` 刷新未列具体锚（新增/改行会推动符号行号）。
4. **规则细节缺失**：v1 报告是否允许带 `trees`（`:119` 留了问号）应二选一；`entry_for` 的 `commit` 模式删除语义（规则 5 只覆盖 staged/range/worktree）；`verify_manifest` 的 `diffs` 只比 `sha256`，`base_sha256` 不同会得到空 diffs 的 FAIL 文案；树前缀归属须按路径分量（`web/` 而非 `web`，否则 `web2/…` 误命中）；`normalize_tree_root` 对 `.` 的处理、symlink 根（建议 `show-toplevel` 比较会自然拒绝指向内/外镜像）。
5. **错误处理**：`load_manifest_lenient` 抛 `SolutionError` 需在 `atlas_review.review_scope.py` 转为 exit 2 人读信息；`members[].path` 空值/非法需 `normalize_rel` 后报错，不得 Traceback。
6. **测试与门册连带**：新增 `tests/test_multi_repo_review_scope.py` 须入 `tests/platform_skips.json` 的 `product_path_modules`/`non_product_modules` 分区并重录四轨夹具；修改的测试文件计数变化需同步 `shared/gates.md` 的 `〔数:用例数.test_review_scope.py=13〕`/`test_atlas_review.py=40` 等锚；变异钉缺 `review_closure` 多树/`_inherit_prior_scope` base 比较/`validate_review_report` trees 形态/`cli_review_convert` 继承核验，建议续编 M371+。
7. **旧副本/升级阵痛表述**：「旧副本读 v2 一律响亮 FAIL」不精确（见核验表）；单树新报告强制 v2 会让所有旧 `.atlas/` 副本在不涉及多树的场景也失配，建议 v2 仅在多树或 `--schema 2`/显式启用时输出，单树默认保留 v1（见下节替代方案）。
8. **决议记录边界**：按 RFC-20261223-03 窄口径「不新增门、无 WARN→FAIL」可写不适用；但本 RFC 实质扩展了 v4 封口门判据（多树 + 删除锚 + 拒绝未知 schema/畸形 trees），建议在决议记录行写明「既有门判据扩展」的边界依据，避免维护者从宽解释时被追责。

---

## 建议（处置）

1. **先修 C1/C2/C3，再谈 r2**：
   - C1：树根校验改为 `--show-toplevel` 相等（复用 `_support/solution.py:798`），补三类反例测试。
   - C2：把 `atlas workflow verify` 的 `_has_staged_changes`/`_worktree_drift`/`build_verify_review_cmd`（`--tree` 透传）/结构新鲜度（声明树根豁免或申报）纳入改动面，或明确本轮只支持直接 `atlas review` 并删除多树 `finish` 验收承诺；两者不能并行含糊。
   - C3：继承与跨轮闭环按完整条目（含 `base_sha256`）比较；扩 `prior_round_scopes` 返回结构与 `cli_review_convert:312-325` 核验；补 r2 删除内容换代用例。
2. **M1-M4 落刀前必须收敛设计决策**（不能留「二选一」给实现）：只读包装器白名单是否允许 `cat-file`、gitlink 一等条目/排除策略与 `.gitmodules` 是否默认开启、成员工作树审后漂移如何 fail-closed、unborn HEAD 与 `review_scope.py` 缺省 base。每一项给出行为表结论 + 钉子。
3. **M5-M7 补面与格式**：把 `bug_backflow`/`review_policy`/closure 路径基座与 trees 对账纳入改动面和测试；issue #117 逐条对账；把 §2.5 改为可复算命令（真实夹具路径 + 单命令 + 预期输出差值）、修正与规则 5 的矛盾；落刀前粘贴触发面输出、补反面包（v1 零回归即反面包需显式命名）、补 `atlas eval host` Tier A 或说明豁免、给 `:148` 加 `DEF-` 或改为明确不做口径。
4. **更小/更懒的替代（强烈建议考虑）**：
   - **分两段落刀**：第一段只做单仓删除基线锚（schema 仅增 `base_sha256`，不动 `trees[]`），用 `workflow_finish`/`review_closure` 现有单仓模型即可闭合 issue #117 中「删除路径」的一半；第二段等真实多仓采纳样本出现（且 solution Phase 2 边界获维护者明确开口）再做多树。
   - **默认 v1、多树才 v2**：`build_manifest`/`review_scope.py manifest` 在 `.` 单树且无删除锚需求时继续输出 v1，只在 `--tree` 多树或显式要求时输出 v2；避免旧副本对全部存量采纳仓失配。
   - **删掉 `.gitmodules` 自动发现**（solution 契约已禁止 submodule 混用，`shared/solution.md:90`），多树只来自显式 `--tree` 或 solution members；减少未 init submodule 引发的全局回归与 gitlink 难题。
   - **或采用逐树子清单 bundle**：每树仍产出 v1 manifest，报告 `review_scope.manifests[]` 引用多份并各自 `verify_manifest`，不改变 v1 manifest 摘要格式与 `load_manifest`/`verify_manifest` 双分支；代价是产物件数增加、`_scope_matches`/`_scope_drift` 需循环多清单，但兼容面与证明面更小。
5. **保留项**：维护者已拍板的 A 方向、v1 存量只读兼容、`base` 钉 OID 防审后 ref 漂移、旧候选摘要不匹配归档 `cli.stale/` 的 fail-closed 设计，思路正确，r2 可保留。

---

## 总体判断

**不通过（r1 需修补关键缺陷后重评）**：方向（A）与 v1 兼容意图成立，但当前 r1 存在会静默封错树的树根校验（C1）、主链路 verify/finish 前置仍 root-only 且证伪命令绕开该链路（C2）、删除锚在 r≥2 继承/闭环被绕过（C3），加上只读包装器、submodule gitlink、成员工作树保险丝、unborn HEAD 与 issue #117「整树退役」口径等多项未收敛设计，改动面被低估、验收闭环尚不成立；按上节「建议」收敛并补齐锚点/格式义务后可进入 r2 复审。
