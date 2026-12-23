# REVIEW-20261223-04-a · RFC-20261223-04 r1 独立评审（A 路）

> 轮次 r1 · scope_mode: `proposal` · 审查者 tech-proposal-reviewer A 路（只读，fresh context） · 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（187 行，未跟踪） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交「第一块：单仓删除路径解析」修复与新测试（17 个修改文件；本评审未改任何文件）

## 独立复述

**(A) 这份方案提议做什么。** 这份 RFC 提出将评审范围内容封口从「单仓 + 单索引」升级为 schema v2 的逐树模型（`trees[]`）：一个清单根下允许绑定多个独立 git 仓树，每条文件记录带 `tree`，删除项追加基线树 `base_sha256` 锚，`base`/`head` 钉成 commit OID，`scope_digest` 扩展为含 `tree` 与 `base_sha256` 的 v2 行格式。树集合由声明决定（`--tree` > `atlas.solution.yaml` 成员 > `.gitmodules` > 仅根 `.`），不做全仓递归扫描；`atlas review`、`review_scope.py`、`cli_review_convert`、校验器、`workflow_finish` / `workflow_progress` / `review_closure` 都按同一 `trees` 模型对齐，v1 报告只读兼容，新报告默认产 v2。明确不做清单根外路径、成员目录整体消失、submodule gitlink 本体、存量 v1 回写迁移、solution 根开放 `workflow plan/run` 与任务卡位置变更，也不改 `worktree_staleness` / `impact` / E2E 面。方案还给出 7 面改动清单、M365–M370 变异钉与留出验证三态（单案修复 + QUEUE 观察行）计划。

**(B) 按文档，现有系统如何工作。** 按文档描述，现行 v4 内容封口只对当前 `root` 一个仓工作：`build_manifest` / `verify_manifest` / `entry_for` 只跑一次当前根的 `git status` 与 `git show :rel`，manifest 与报告只有一组 `root/base/head/hash_source`，删除项只记 `sha256="absent"` 而不记被删内容。因此暂存模式遇到成员仓文件（不在当前仓索引）或删除路径（索引中已不存在）会以「index 中文件不存在」/「文件不存在」失败；`atlas_review` 的候选与暂存枚举、`workflow_finish._scope_matches`、`workflow_progress._scope_drift`、`review_closure.current_scope_hash` 也只枚举当前仓，跨仓条目落入 missing ⇒ `scope_stale`。文档声明本批工作树已先落「第一块：单仓删除路径解析」修复（`--no-renames`、保留非 `??` 状态、`_inherit_prior_scope` 传 `status_map`、worktree 模式支持 `base` 树已提交删除、只读 git 包装器白名单同步），本 RFC 不重开这些单仓修复；solution 契约 §5 还写明成员目录 untracked 且不改变根仓 `git status`，成员 HEAD + dirty 的 baseline/freshness 属 Phase 2 尚未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| 工作树存在「第一块」单仓删除修复（`_support/review_scope_core.py` `--no-renames` + 非 `??` 保留 + `entry_for(base)` worktree 删除；`staged_files` / `_staged_paths` / `_inherit_prior_scope`；测试包装器白名单同步） | ✅ | `git diff` 逐一核实：`_support/review_scope_core.py:66-105,108-135`、`_support/workflow_finish.py:101-112`、`scripts/atlas_review.py:484-500,565-576`、`tests/test_guarded_continuation.py:404-415,592-630` 一致；另有未列在 RFC §3 的 `CHANGELOG.md`、`scripts/atlas_workflow.py`（仅 docstring 更名）、`shared/gates.md` 等已改 |
| `_support/review_scope_core.py:67-105` / `:40-55` / `:108-156` / `:162` / `:174-196` / `:217` 行号与行为 | ✅ | 工作树现状吻合（`entry_for` 现为 `:108-159`，`base` 在 `:126-134`） |
| `scripts/atlas_review.py:895-928` 暂存清单步骤；`_staged_paths:484` / `_staged_candidates:534` / `staged_candidate:345` | ✅ | 行号一致；`build_manifest` 调用在 `:916-919`，已传 `base=base_ref` |
| `_support/workflow_finish.py:138-225` `_scope_matches` 单仓、`staged_files(root)`、`_tracked_unchanged` 跨仓落入 missing | ✅ | `:138-229`，重建在 `:160,178,198`，确为单根且不传 `base` |
| `_support/workflow_progress.py:134-233` `_scope_drift` 单仓重算、白名单下用 `cwd` 跑 `staged_files` / `show` | ✅ | `:134-234`；`:155` 读 `hash_source`、`:160-163` 走 `_blob_digest`、`:230` 快速路径手工重建 entries；白名单模板见 `tests/test_guarded_continuation.py:404-415`（确有 `-C` 拒绝、只认 exact argv） |
| `scripts/review_closure.py:71-78` `current_scope_hash` 单仓 `entry_for` | ✅ | 行号精确；另有 `:411` `change_set.unstaged_content_paths(root_path)` 与 `:400` 全局 `hash_source`，RFC 未纳入改动面（见 Major M7） |
| `shared/solution.md:133` 「成员内部改动不改变 solution 根 `git status`；Phase 2 的 baseline/freshness 必须把成员 HEAD + dirty 纳入」 | ✅ | 原文一致；`:173-176` Phase 2/3/4 边界亦一致；另「`atlas workflow plan`/`run` 在 solution 根显式拒绝」见 `:52` 附近 |
| `_support/solution.load_manifest_lenient` 存在且只读 | ✅ | `_support/solution.py:3627-3648`，直接 `parse_manifest_text`、校验 `solution` 非空与 `members` 非空；返回 `members[].path` 可用；但解析失败/缺 members 的 exit 2 映射 RFC 未点明 |
| `shared/independent-review.md:74` v4 封口段与 `:200-202` §10.1 引用 | ✅ | 行号一致（v4 封口在 `:74`；§10.1 派工绑定/增量覆写约 `:200-202`；跨轮封口 `:262`） |
| `shared/gates.md` 行 55（`review_scope`）/ 58（`atlas_review`）/ 59（issue #112） | ✅ | 三条行号与内容均吻合 |
| `shared/closeout.md` 步骤 10 手工 `review_scope.py manifest` 命令（`:154`）存在 | ✅ | 发现；但 RFC §3 仅「补 `--tree` 说明」不足以覆盖 v2 默认输出、`--base`/`--hash-source` 语义变化（见 Minor m4） |
| `submodule` 变体实测（`git show :sub` 失败、`git status` 只报 `M sub`） | ⚠ | 未在评审中复跑临时夹具；机制上根仓 `git diff --cached` / `git status` 必然列出 gitlink 路径 `sub`，与 RFC §2.2 的「`files[]` 含 gitlink 路径 → exit 2」直接冲突（见 Major M1） |
| 「新报告统一 v2，旧副本脚本读 v2 响亮 FAIL」 | ⚠ | `cli_review_convert`（`:326` 内部摘要不符）与 `workflow_finish`（摘要/归类失败）表现响亮；但旧副本 `validate_review_report --dir` 不带 `--scope-manifest` 时对 v4 只报 WARN、不认 `trees`/`tree`/`base_sha256` 未知字段，不会 FAIL（见 Minor m3） |
| 「当前最大变异编号 M364」 | ✅ | 实扫 `tests/*.py` 最大有效编号 M364（`tests/test_solution_requirement_create.py:408`）；M999 仅 `test_canonical_consistency.py` 注入样例 |
| `check_task_review_passed` 符号存在 | ✅ | `_support/workflow_finish.py` 有该函数；但证伪条件写成函数名而非可执行命令（见 Minor m6） |
| 改动面覆盖全部消费者 | ❌ | 漏 `scripts/atlas_workflow.py`（`verify` 入口，见 Critical C2）、`scripts/cli_review_convert.py:326` 摘要自检、`_support/workflow_progress.py:225-231` 快速路径、`scripts/review_closure.py:411` 未暂存检测、`_support/change_set.py:274`、CLI 执行器分支（见 Major M4/M6/M7/M8） |
| 证伪条件中「篡改 manifest `base_sha256` → `verify` / `validate_review_report` 必 FAIL」按 RFC 描述的校验算法可实现 | ❌ | `verify_manifest` 按钉住 `base` 重算 current、diff 只比 `sha256`，不比对 manifest 记录中的 `base_sha256`/`tree`/`hash_mode`，也不核 manifest 自身 `scope_digest(files) == scope_sha256`；单改 `base_sha256` 会假通过（见 Critical C1） |
| 后置登记门扫描（`UNREGISTERED_RE`/`GATE_RE`） | ✅ | 用 `_support/deferred.py:30-39` 正则实扫 RFC 全文 0 命中；§2.7「明确不做」属第三态，但 RFC 未说明是否需落 `dropped` 账（Minor m10） |
| 平台夹具 / 门册计数 / 地图锚 | ⚠ | RFC §3 已列 `tests/fixtures/platform_collected/*.json` + `tests/platform_skips.json` + `docs/map/*` + `shared/gates.md` 计数同批重录；但新增 `tests/test_multi_repo_review_scope.py` 需同时落入 `product_path_modules`/`non_product_modules` 分区与新用例数（合理，落实时须按 `AGENTS.md` 三层同批） |

## Critical

### C1 · 删除基线锚 `base_sha256` 篡改不可被 RFC 描述的校验路径检出，证伪条件自身不自洽

- **定位**：RFC §2.1 规则 6/8（`:86-91`）、§2.5 证伪条件（`:140`）；`_support/review_scope_core.py:217-233`（`verify_manifest`）、`:197-214`（`load_manifest`）、`scripts/validate_review_report.py:207-229`、`scripts/review_scope.py:88-104`。
- **现象**：现行 `verify_manifest` 用 `build_manifest(root, paths, base=manifest.get("base"), ...)` 重算 `current`，`diffs` 只做 `before[p].sha256 != after[p].sha256` / 缺项比对。v2 删除项的 `base_sha256` 是从 manifest 的 `trees[].base`（原始钉住基线）重算出来的，根本不读取 `files[].base_sha256` 记录值；`scope_digest(files)` 也只在转换器自检（`cli_review_convert.py:326`）调用，`load_manifest`/`verify_manifest` 不检查 manifest 自身 `scope_digest(files) == scope_sha256`。结果是：只把 `scope-manifest.json` 里某条删除项的 `base_sha256` 改掉一个字符，`verify_manifest` 重算出的 `current.scope_sha256` 仍等于原 `scope_sha256`，`diffs` 为空 ⇒ `review_scope.py verify` PASS、`validate_review_report --scope-manifest` PASS；RFC 承诺的证伪条件 2 直接落空。
- **影响**：新引入的「删掉的是哪一份内容」锚实际上不绑定到清单自证；对「证明清单未被篡改」这一核心承诺是安全空洞，同时让验收条件不可判伪。
- **修法**：① `load_manifest`（及 `verify_manifest` 入口）对 v2 强制校验 `scope_digest(files, v2) == scope_sha256`，且 `verify_manifest` 的逐路径 `diffs` 比对扩展到 `tree`、`hash_mode`、`base_sha256`（不仅 `sha256`）；② `scope_digest` 为 v1 原样保留、v2 显式按版本分派（见 M6）；③ 测试对 `files[]` 的 `sha256`/`tree`/`hash_mode`/`base_sha256` 与 `trees[].base` 每个字段逐一篡改，断言 `verify_manifest` / `validate_review_report` / `cli_review_convert` 都 FAIL。

### C2 · 标准入口 `atlas workflow verify` 未纳入改动面，多树流程在主路径不可达

- **定位**：RFC §3（`:159-172`）未出现 `scripts/atlas_workflow.py`；`scripts/atlas_workflow.py:1260-1282`（`build_verify_review_cmd`）、`:1338-1348`（`cmd_verify`）、`:1799-1806`（`_has_staged_changes`）、`:1808-1826`（`_worktree_drift`）、`:1971-1979`（`verify` 参数注册）。
- **现象**：`atlas workflow verify --unit U` 先调 `_has_staged_changes(root)`（root 单仓 `git diff --cached --name-only`），再调 `_worktree_drift`（root 单仓 `change_set.status_entries(root)`），最后用 `build_verify_review_cmd` 拼出 `atlas_review.py --root ... --staged --round ...`，既无 `--tree` 透传，也不在多树上判断暂存/漂移。触发形态是「清单仓 + 成员仓」：若只有成员仓有暂存改动，`verify` 在 `staged_empty` 直接暂停、根本走不到 `atlas review`；即使根仓也有改动，`--tree` 无处传入，普通 manifest 仓（无 `atlas.solution.yaml`、无 `.gitmodules`，即 §1.2 夹具形态）无法绑定成员树，回到 issue #117 原报错。
- **影响**：RFC 的核心消费链（`atlas workflow verify → atlas review → finish`）在标准入口断裂；只在手工跑 `atlas review --staged --tree web` 时能演示，不能兑现 §2.5「消费者全部对齐」。
- **修法**：把 `scripts/atlas_workflow.py` 加入 §3 改动面：`verify` 增可重复 `--tree` 并透传到 `build_verify_review_cmd`；`_has_staged_changes` 与 `_worktree_drift` 按解析后的树集合求并集（各树排除自身产物前缀）；`atlas workflow verify` 的参数/锁存/重试路径同批测试；同时明确 `atlas workflow plan/run` 在 solution 根的拒绝边界不变。

## Major

### M1 · `.gitmodules` / submodule 变体自相矛盾：root 枚举必然产出 gitlink 路径

- **定位**：RFC §2.2 规则 3（`:99`）、明确不支持（`:106`）；`scripts/atlas_review.py:345-368`（`staged_candidate` 逐条输出 `git diff --cached --raw`）、`:484-500`（`_staged_paths`）、`_support/workflow_finish.py:101-117`（`staged_files`）、`_support/review_scope_core.py:66-105`（`git_status_map`）。
- **现象**：声明 `.gitmodules` 后成员路径 `sub` 是一棵树，但根仓 `git diff --cached --raw` / `git status --porcelain` / `git diff --cached --name-only` 会列出 gitlink 路径 `sub` 本身；按 RFC §2.2「`files[]` 含 gitlink 路径 → exit 2」和 §2.3 的「逐树枚举并集 vs 全暂存区封口」，任何一个小的 submodule 指针变动都会在 root 树枚举出 `sub`，或在 `_scope_matches` 里变成 `extra_other` 永久 FAIL，或者触发 exit 2。也就是说，RFC 声称支持的 `.gitmodules` 路径实际不可用。
- **修法**：在树内路径枚举与 `git_status_map` / `staged_files` / `staged_candidate` / `range_candidate` 层显式过滤 gitlink（mode `160000` / `ls-files --stage` 判定），并写进 manifest 规则与测试；若坚持「gitlink 路径拒收」，则必须先从根树候选/暂存集合剔除以避免自撞，或明确 `.gitmodules` 不在本 RFC 支持面（不要保留三个树源中的这一个）。

### M2 · 报告内 `review_scope.trees` 只做形态校验，未复用 `normalize_rel`，树根可逃逸

- **定位**：RFC §2.3 `validate_review_report` 行（`:119`）；`_support/review_policy.py:394-447`；后续消费点 `_support/workflow_finish.py:138-165`、`_support/workflow_progress.py:134-170`、`scripts/review_closure.py`。
- **现象**：RFC 只要求校验 `trees` 非空、各键为字符串、`root` 唯一；manifest 侧有 `normalize_rel` 拒绝绝对路径/`..`/逃逸 symlink（`review_scope_core.py:40-55`），但 `review_scope.trees` 来自报告 JSON，finish / progress / closure 直接以 `root / t["root"]` 派生子进程 `git -C` / `cwd`，没有说明在报告消费侧再做 `normalize_rel` + `is_relative_to(root)` + git 仓存在性校验。恶意或损坏报告可让多树逻辑去读根外仓。
- **修法**：把树根/文件路径安全校验收敛到单源 helper（`normalize_rel` + 落 root 内 + 必须是 git 仓 + 路径段匹配），在 `review_policy` 形态校验、`_scope_matches`、`_scope_drift`、`current_scope_hash` 入口全复用；`files[].tree` 也必须命中已校验 trees；给跨树路径穿越/绝对路径/symlink 逃逸用例。

### M3 · 钉住的 `base` / `head` 未校验 OID，直接拼进 `git show` argv

- **定位**：RFC §2.1 规则 2/5（`:83,86`）、规则 8（`:91`）；`_support/review_scope_core.py:128`、`:148`（`git -C root show f"{base}:{rel}"` / `f"{head}:{rel}"`）；对照 `_support/workflow_progress.py:108-114` 仅有 `spec.startswith("-")` 守卫。
- **现象**：`base`/`head` 来自 manifest / 报告（`manifest.get("base")` / `head`），RFC 规定钉 OID 却未写「`base` 必须匹配 `^[0-9a-f]{40}$`、`head` 必须为 `"INDEX"` 或 40-hex」，`verify_manifest` / `scope_core` 也不做守卫；像 `--output=/tmp/x` 这样的值拼成 `--output=/tmp/x:rel` 会被 `git show` 当选项解析（`git diff/show` 支持 `--output`），存在参数注入面。
- **修法**：`load_manifest` / `build_manifest(trees=)` / `verify_manifest` 对钉住 OID 做严格 hex 格式校验（必要时 `rev-parse --verify` 校验对象类型为 commit），拒绝以 `-` 开头或非 40-hex 的 ref；`entry_for` 内部不接收 raw ref 直接插 argv；补畸形 base/head 用例。

### M4 · v2 manifest 示例缺顶层 `hash_source`，转换器会把 index 报告写成 worktree

- **定位**：RFC §2.1 manifest 示例（`:61-77`）、规则 7（`:90`）；`scripts/cli_review_convert.py:401-404`（`scope_manifest.get("hash_source", "worktree")`）；`_support/workflow_progress.py:155`、`scripts/review_closure.py:400`、`_support/workflow_finish.py:154-156` 均读报告级 `hash_source`。
- **现象**：v2 示例只在 `trees[]` 每项里放 `hash_source`，无顶层 `hash_source`/`base`/`head`；按示例实现时转换器 `get("hash_source","worktree")` 会把 staged 的 index 源报告记成 worktree。随后 `_scope_matches` 的 `head_ref`、`_scope_drift` 的 `_reviewed_digest` 与 closure 的 `latest_git_scope` 全走错分支（或重算失败）。规则 7 只说报告保留「`hash_source`（根树）」，没规定转换器从哪取值。
- **修法**：明确二选一并写入 §2.1/§2.3：要么 v2 manifest 继续保留顶层 `hash_source`（= `trees[0].hash_source`，供旧读面），要么转换器与全部消费点统一改读 `trees[0]` / 按 path 所属树读 `trees[].hash_source`；示例与 `review_policy` 形态校验同步。

### M5 · 「v2 报告」术语与判别方式未定，残留未决问号，和既有报告 `schema_version=2` 撞名

- **定位**：RFC 规则 7（`:90`）、§2.3 校验器行（`:119` 原文「v1 忽略 `trees`（出现即不合法？v1 报告可带也可不带——允许缺省）」）、§2.4（`:127-129`）；`shared/independent-review.md:74` 与 §3 中 `schema_version: 2` 另有既定语义。
- **现象**：RFC 反复称「v1 报告 / v2 报告」，但 `review.json` 的 `schema_version` 仍是 4，v2 只是 scope manifest 的版本；所有消费点靠「有没有 `trees`」嗅探分支，没有显式版本字段。表内还留着一个 `？` 未拍板：v1 报告带 `trees` 是否合法。实现者可能误写 `review.json.schema_version == 2` 判断，或把混合报告放错分支。
- **修法**：① 增加显式 `review_scope.schema_version: 1|2`（或 `scope_schema_version`），并让 `validate_review_report` / `_scope_matches` / `_scope_drift` / closure 按该字段分支，未知值拒收；② 全文改称「scope 契约 v2 / 报告仍为 v4」；③ 对 v1 scope 出现 `trees`/`tree`/`base_sha256` 明确拍板（建议 fail-closed 判形态错），并校验 report scope 版本与 `scope-manifest.json` 的 `schema_version` 一致。

### M6 · `scope_digest` 是单源但 5 处调用，改动面只覆盖核心两处；进度快速路径会丢 `tree`/`base_sha256`

- **定位**：`_support/review_scope_core.py:193,310`、`scripts/cli_review_convert.py:326`、`_support/change_set.py:274`、`_support/workflow_progress.py:225-231`；RFC §3 只写「`scope_digest` v2 行」。
- **现象**：① `change_set.worktree_staleness` 用 `scope_digest(files)` 算陈旧锚，必须继续 v1 行格式；② 转换器 `:326` 校验 manifest 自身摘要，必须切到 v2 规则；③ `_scope_drift` 快速路径从报告 `files` 手工重建 `{path, sha256, hash_mode}` 再 `scope_digest`，v2 下丢了 `tree` 和 `base_sha256`，自洽快速路径必落到「整体摘要不一致」分支（每次都误报/漂移）。RFC 没给 dispatch 规则也没列全调用点。
- **修法**：`scope_digest(files, *, schema_version=1)` 或由条目 `tree` 键显式判定 v2 并提供单源 entry 构造 helper；在 §3 逐一列明 5 个调用点的归属（`change_set` 保持 v1、converter 传 manifest 版本、`_scope_drift` 用同一 helper 重建完整条目），补每处单测与 M 钉（M369 需明确摘哪一段）。

### M7 · `review_closure` 多树改动面不完整：未暂存检测、函数签名与跨轮 v1/v2 语义均遗漏

- **定位**：RFC §2.3 `review_closure` 两行（`:122-123`）；`scripts/review_closure.py:71-78`（`current_scope_hash(root, rel, worktree)` 无 scope/trees 参数）、`:411`（`change_set.unstaged_content_paths(root_path)` 单根）、`:400`（全局 `latest_git_scope`）、`:426,434` 调用点。
- **现象**：多树且报告 `hash_source=index` 时，closure 只检查根仓的未暂存内容，成员仓未暂存改动不会被标 `unstaged`，跨轮 `scope_drift` 会漏判；`current_scope_hash` 需要最新报告树映射但契约没定义接口、路径不属于任何树时的回退也没定义；若 prior 轮是 v1（无 `trees`）而最新轮是 v2，路径→树归属与 `worktree` 标志用什么规则未说明；`change_set.unstaged_content_paths` 也未进 §3 清单。
- **修法**：在 §2.3/§3 明确 `current_scope_hash` 新签名（接收 `trees`/映射）与调用改法；按树遍历 `unstaged_content_paths` 并映射 root-relative；定义 prior v1 ↔ 最新 v2 的跨轮归属（有树用树、未命中回根、缺失树按不可用 fail-closed/WARN）；把这些文件和测试列入改动面。

### M8 · CLI 执行器多树行为未定义，真实消费者会被全暂存区封口永久卡死

- **定位**：`scripts/atlas_review.py:126-146`（`preview_argv` / `review_argv` 只在 root 跑 CLI）、`:216-230`（`_coverage_paths`）、`:760-830`（executor=cli 分支）；RFC §2.3 `atlas_review` 行与 §2.4 未提 `executor=cli`。
- **现象**：`impl_review.executor: cli` 时，preview/review 命令只收到 root 的 `--from/--to`，无任何树参数；CLI 不会审成员仓文件，`coverage.completed` 自然不含成员路径 ⇒ 生成的 v2 manifest 只覆盖根树实审集，而 `_scope_matches` 按「全树暂存区并集」比对，成员暂存文件落入 `extra_other` ⇒ finish 永久 FAIL；同时 `--tree` 也没传给 CLI。RFC 只演示 session/假 CLI coverage，未说明 cli 执行器的支持边界。
- **修法**：明确 v2 多树仅支持 session 执行器，并在 `executor=cli` 且解析出的树 >1 时启动前 exit 2 给指引（fail-fast，不能静默产不完整 manifest）；或规定 CLI 参数/多树审法并把 CLI 产物 coverage 映射回 root-relative；两种都要测试。

### M9 · 验收落点未指名：solution 根无任务卡，`finish` / `progress` 多树分支可能零真实消费者

- **定位**：RFC §2.5 最强反方与回应（`:136-137`）、§4.5（`:180-183`）；`shared/solution.md:52,173-176`（solution 根拒绝 `workflow plan/run`，任务卡归属成员）。
- **现象**：RFC 自己承认「审查报告在 solution 根、任务卡在成员仓」，但回应只有「维护者选 A」与「落刀后多仓 real 样本仍不通过则说明 A 未兑现」，没有点名任何真实消费入口：若根是 solution 根，`.atlas/tasks/<unit>/task.json` 不存在、finish/progress 无卡可跑；若根是成员仓，其他成员仓不在 root 下。最后只剩 §1.2 的临时夹具和手工 `atlas review`，导致 7 面里至少 `workflow_finish` / `workflow_progress` / `review_closure` 三面缺乏可复现验证场景。
- **修法**：在 §1.3/§2.5 明确至少一种真实消费形态（例如「自带成员仓的普通 manifest 仓，任务卡与报告都在清单根」——并把它固化为仓内可复跑 fixture/测试路径），或明确把 RFC 收敛为「仅 `atlas review` / manifest / converter / validator，不含 finish/progress/closure 多树」，再把验收条件②改成对应入口；否则先补消费场景再落刀。

### M10 · 钉住基线对象的可达性要求（shallow clone / GC）未评估

- **定位**：RFC §2.1 规则 5/8（`:86,91`）、§2.6 升级阵痛（`:147`）。
- **现象**：v2 删除项校验/重算依赖 `git show <base>:<rel>` 能读到钉住 `base` 提交的 blob；CI 常见 `fetch-depth: 1` 浅克隆、历史重写或 `git gc --prune` 后 `base` 对象不在本地，`verify_manifest` / `_scope_matches` 一律 `ScopeError`（fail-closed 正确，但会把新 v2 报告在 CI 上判红且报错未点树/base）。原 v1 报告验证不需要 base 对象，属于新引入的运行依赖。
- **修法**：在兼容性/升级阵痛节写明「消费 v2 报告需基线与树内对象可达；浅克隆须足够 fetch depth」，给 `verify`/finish 的错误文案点名 `tree/root` 与 `base OID`，补一个 shallow/缺基线对象用例；也可考虑 `trees[]` 显式记录 `baseline_missing` 不可行时的 fail 指引（不得静默省略）。

## Minor

- **m1 · v2 `trees[]` 字段形态自相矛盾**：RFC 示例给 `base`/`base_ref`/`head`/`head_ref` 全量字符串，§2.3 校验器行要求每项这些键都是字符串，但规则 2/5 又允许「无 base 时省略 `base_sha256`」，手工 `review_scope.py manifest` 缺 `--base` 时 `base` 填什么（null？空串？省略键？）未定。请固定 schema（建议 `base` 允许空串或明确 nullable，校验器与之同源），并补手工 CLI 产 v2 的用例（当前 `shared/closeout.md:154` 示例就未传 `--base`）。
- **m2 · `load_manifest` v2 校验清单不足**：未写 `schema_version` 缺省=1（现状 load 不查该字段）、未拒绝 `files[].path` 重复、未规定 `files[].base_sha256` 必须 64-hex（`review_policy` 也缺该形态）、未检查 `schema_version` 非整数等。请逐项补进 §2.1 规则 8 与 §2.3 校验器。
- **m3 · 「旧副本读 v2 响亮 FAIL」表述过满**：旧 `.atlas/scripts` 的 `validate_review_report --dir`（不带 `--scope-manifest`）只对 v4 发 WARN，且不认识新字段而忽略，不会 FAIL；真正响亮的是 converter 的摘要自检（`cli_review_convert.py:326`）与 finish（`workflow_finish.py:160-230`）。请把升级提示精确到「带 `--scope-manifest` 的校验器/converter/finish 会 FAIL，无 manifest 的形态校验仍 WARN」，并说明是否需要让旧校验器对新字段 Fail-closed（旧脚本无法后补，只能靠升级须知）。
- **m4 · `shared/closeout.md:154` 的更新范围不足**：只「补 `--tree` 说明」不够；v2 默认输出后，staged 手工步骤还需说明 `--hash-source index`、`--base HEAD --head INDEX` 与钉 OID 的要求，否则手工命令产出的 manifest 与 finish 期望不符。建议在 §3/§4.5 里带一条完整示例命令。
- **m5 · 未声明 `shared/solution.md` 不动及边界理由**：新逻辑只读消费 `atlas.solution.yaml` 的 `members[].path`，与 Phase 1「父仓只读整合」不冲突，但契约正文没提 review 可读成员路径；建议在 §2.7 或 §3 明确「不改 solution 契约（只读复用既有字段）」，或在 `solution.md` 加一句指针，防止后续口径漂移。
- **m6 · 证伪条件不是可复算命令**：TEMPLATE §2.2 要求写出具体命令/路径与预期差值；§2.5 `command` 是夹具叙述 + 「假 CLI coverage」+ 函数名 `check_task_review_passed`，没有可直接复制的脚本/测试路径。建议落成仓内固定 fixture（或 pytest 文件路径 + 运行命令），响应里逐条对应 `expected_if_false`。
- **m7 · 树归属「最长前缀命中」缺边界规则**：`web` 与 `web2/...`、`web` 与 `web/packages/a` 嵌套声明、以及 `--tree web` 与 solution 成员重复时的归属/合并规则未写；只写「取最长前缀」会让朴素 `startswith` 误伤。请写成按路径段匹配、禁止重复/重叠树，或明确最深树优先，并补对应边界测试。
- **m8 · `_scope_drift` 只读面缺基线对象、缺 `-` 守卫**：新增 `base_sha256` 复核在只读包装器下需 `git show <baseOID>:<tree_rel>`；若对象不可读应保守判漂移/不导 `finish`（不能像现在 `_blob_digest` 返回 None 那样默默 continue）；另外 `scope_core.entry_for` 的 base 探测（M3）应复用 `_blob_digest` 的 `-` 守卫。请写入 §2.3 `workflow_progress` 行。
- **m9 · 决议记录（非门类）判断可再显式**：`RFC-20261223-03` 要求新增门或 WARN→FAIL 升格附决议记录；本 RFC 不新增门、v1 判据不动，写「不适用（非门类）」可接受，但建议补一句「v2 校验只作用于新产物、无既有资产升格；v1 分支逐字不变」，避免被按新门类误读。
- **m10 · 「明确不做」的账本义务**：§2.7 列了 5 条明确不做（含「Phase 2/3/4 边界不动」），语义上属第三态而非后置回引；机器扫描 0 命中（`GATE_RE` 只抓中文「阶段 2」等，不抓英文 Phase 2），但 `AGENTS.md` 要求「明确不做 = `status=dropped` + reason 留账」。这些多为既有 solution 契约边界而非本 RFC 新承诺，建议 §2.7 加一句「均为既有契约/Phase 边界，非本 RFC 新增后置承诺，故不入账」以免口径争议。

## 建议（处置）

1. **C1 是当前 r1 的阻塞项**：先把 manifest 自证与逐字段比对纳入 `load_manifest`/`verify_manifest`，把 §2.5 证伪条件改成真正可复算的断言（含对 `base_sha256` 篡改的实测输出）。这件事本身很小，但决定整个锚点设计是否成立。
2. **补全改动面的消费清单**：在 §3 中加入 `scripts/atlas_workflow.py`（`verify`/`--tree`/暂存与漂移前置）、`scripts/cli_review_convert.py:326`、`_support/workflow_progress.py:225-231`、`_support/change_set.py:274`、`scripts/review_closure.py:411` 与 `shared/solution.md` 边界说明；对 `executor=cli` 显式 fail-fast 或定义支持面。
3. **安全收口单源**：把树根解析、`normalize_rel`、OID 形态、manifest 自摘要校验集中到 `review_scope_core` 一个已校验的 `resolve_trees`/`load_manifest` 入口，`review_policy` 与所有消费点直接调用，不允许在报告侧自行拼 `root / tree_root`。
4. **schema 决策补齐**：补 `review_scope.schema_version`（或显式版本键）并消除「v2 报告」歧义；固定 `trees[]` 的可空形态；把 §2.3 表中的 `？` 变成拍板结论（建议 v1 出现 v2 字段即形态错）。
5. **验收闭环**：在 §1.3/§2.5 固化一个真实多树夹具（manifest 根持 `.atlas/tasks` 与报告、成员为根内独立 git 仓），明示 `atlas workflow verify --tree ...` / `finish` / `progress` / `review_closure` 各自输入输出；否则建议把本 RFC 缩为「review + manifest + converter + validator」四件套，延后的 finish/progress/closure 走单独 RFC。
6. **测试与变异的同步面**：前述场景各配正反用例；M365–M370 保留，另建议为「篡改 `base_sha256`」「gitlink 过滤」「树根逃逸」「workflow verify 入口」各补一条变异钉；新测试文件按 `AGENTS.md` 三层（平台夹具、地图锚、门册用例计数）同批重录。
7. **文档收尾**：`shared/independent-review.md:74,200-202`、`shared/closeout.md:154`（完整命令示例）、`shared/gates.md:55,58,59`、`CHANGELOG.md` 与 `docs/map/*` 同批更新；`shared/gates.md` 的 `〔数:用例数.*〕` 与 case 数变更按既定三层同步。

## 总体判断

**不通过（r1 需修订后重提 r2）**。方向（维护者已拍板的 A：逐树绑定 + 删除基线锚）可行，事实取证与第一块基线基本准确，但当前文本存在两处阻塞性缺陷（删除锚篡改不可检出导致证伪条件自身落空；标准入口 `atlas workflow verify` 未纳入改动面且无多树暂存/漂移/`--tree` 通道），以及多处 schema 未决问号与消费者遗漏（`hash_source` 来源、`scope_digest` 5 处调用、closure 未暂存检测、gitlink 枚举、CLI 执行器、报告树根校验），按现状落刀会得到「测试可能通过但真实链路/锚点不成立」的实现；修订上述 Critical/Major 并补齐可复算证伪条件后可复审通过。
