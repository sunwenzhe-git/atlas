# REVIEW-20261223-04-b-r3 · RFC-20261223-04 r3 复核（B 路）

> 轮次 r3 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（B 路，只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（r3 草案，251 行）
> 事实基线：`HEAD = ae9f6ed`；工作树含未提交的「第一块：单仓删除路径解析」修复与新增测试 + r1/r2 评审留痕

> 注：复核者回传的正文从事实核验表中段（`scope_digest` 调用点行）开始，开头（标题/独立复述/事实核验表前段）未随回传；以下为收到的完整正文原文（未改一字）。

| `scope_digest` 调用点与 `baseline_begin:310`、测试夹具 | ✅ | 全 6 处：`review_scope_core.py:193`（build）、`:310`（`baseline_begin`）、`cli_review_convert.py:326`、`change_set.py:274`、`workflow_progress.py:230`、`tests/test_workflow_progress.py:362`；规则 6 归属与实际一致 |
| `review_policy` 仅 `hashlib`/`re`；`review_scope_core` 依赖 `subprocess`/`os` | ✅ | `review_policy.py:10-11`；`review_scope_core.py:13-20`；拆纯结构/现场两层方向正确，但 `manifest_digest` 归属与导入面未写死（Minor） |
| 只读 git 包装器模板与拒绝面 | ⚠ | 实测 `tests/test_guarded_continuation.py:401-414` 对任何 `-C` 直接 `deny`；白名单仅 `diff --cached --name-only [--no-renames] --diff-filter=ACDMRT -z`、`rev-parse --verify HEAD`、`show <SPEC>`；**无 `--raw`、无 `rev-parse --show-toplevel`**；Windows 冻结分支 `:622-627` 同步硬编码。RFC §2.4 只承诺补 `--raw`，未处理 `validate_scope_trees` 的 `-C ... --show-toplevel`（见 Critical C1） |
| `change_set._run` 使用 `git -C root` | ✅ | `_support/change_set.py:42-44`；progress 若复用该 helper 会触发包装器 `-C` 拒绝，与 `workflow_progress.py:17-18`「只发白名单模板」冲突（见 C1） |
| `baseline_begin` 直接 `entry_for` 无 `base` 且不捕获 `ScopeError` | ✅ | `_support/review_scope_core.py:306-307`；`baseline_check:334-338` 才 try/except；`entry_for` 现返 `status`/`size`，删除走 `status D` 分支不需 `base`（见 M1） |
| `git_status_map` 对根内嵌套仓报 `?? web/`、前端过滤逻辑 | ✅ | `review_scope_core.py:66-105`；`change_set.status_entries:67-96`；r3 `tree_excluded_prefixes` 覆盖 `status_entries`/`staged_files`/`scope_paths`/`_worktree_drift`/`worktree_staleness`/`check_structure_freshness`/`_scope_matches`（M377），r2-B C2 处置成立 |
| `review_scope.py verify` 只读 manifest；`validate_review_report --dir` 无 manifest 只读报告 | ✅ | `scripts/review_scope.py:87-106`；`validate_review_report.py:209-227`（无 manifest 仅 WARN、不读 manifest）；直接决定 `expected_if_false` ② 不可按字面成立（见 M2） |
| `files[]` 实际含 `status`/`size`；`review_round` 由 `atlas_review` 写入并被转换器/策略读取 | ✅ | `entry_for` 返回 `path/status/sha256/size/hash_mode`；`atlas_review.py:928` 写 `review_round`；`cli_review_convert.py:300-317` 按 `review_round` 分本轮/继承；`review_policy.py:431-440` 校验 `review_round`。RFC 规则 4 未列这些键，规则 6 文件行也未签 `review_round`（见 M5） |
| `bug_backflow.source_snapshot/_raw_entries` 根仓枚举 | ✅ | `_support/bug_backflow.py:263-325` 只跑根仓 `git diff --cached --raw`；`:964` staged 调用无树参数；成员仓改动不会进 `implementation_files`（见 M6） |
| 最大变异号 M364；M365–M380 未撞号 | ✅ | `tests/test_solution_requirement_create.py:408`；M365–M380 未占用 |
| `solution._is_git` 以 `--show-toplevel` 等值判成员仓根；`load_manifest_lenient` 只读跳过 validate | ✅ | `_support/solution.py:798-808`、`:3627-3641`；r3 §2.2 第 2/3 条的分层与跳过规则可实现 |
| 旧副本读 v2 精确行为（旧 converter/validator/finish/closure） | ✅ | 旧 converter `:326` scope_digest 不符 FAIL；旧 validator 带 `--scope-manifest` verify_manifest 摘要不符 FAIL、无 manifest WARN；旧 `_scope_matches:158-165` 摘要不符进分类后 FAIL；旧 closure 为 WARN observer；补一句：旧 `review_scope.py verify` 读 v2 manifest 同样因 scope_digest 不符 FAIL（未列，Minor） |
| §2.5 修前红证 `ScopeError: index 中文件不存在：web/src/a.ts` 代码路径成立 | ✅ | `entry_for` 根仓 status_map 只有 `web/` 键、`web/src/a.ts` 判 clean、`show :web/src/a.ts` 失败且 status 非 D ⇒ `:156` 抛出；未改仓复跑（只读约束） |
| `M365–M380` 覆盖 | ✅ | 树分派/删除锚/匹配/漂移/自检/候选/继承/verify/树根/gitlink/validator/closure/change_set/转换器/报告 files/树解析优先级均有点名；缺 `validate_scope_trees` 现场层包装器兼容的钉子（并入 C1） |

## r2 意见处置核验

| r2 编号 | r3 是否处置 | 备注 |
|---|---|---|
| r2-B C1 verify 树解析第三来源/不透传 | ✅ 基本 | §2.2 第 1/3 条单源 `resolve_review_trees`（显式＞solution 声明＞最近报告快照回退＞`.`），verify 把解析树集序列化下传；残留见 M3（显式 `--tree` 聚合语义未写死、solution 有效成员被显式漏掉不 exit 2） |
| r2-B C2 根树 `?? web/` 脏面/前缀污染 | ✅ | §2.2 第 6 条 `tree_excluded_prefixes` 统一剔除声明树根哨兵，覆盖 7 处消费点 + M377 + 嵌套仓/任务 paths `web/` 反例 |
| r2-B M1 `build_manifest` 缺 `pin_refs`、读面重解析 ref | ✅ | 规则 2/8：`pin_refs` 默认 True、消费侧统一 False、生成侧仅 `atlas review` step4/`review_scope.py manifest`；`_scope_matches`/`_scope_drift`/`closure` 明确钉住值 |
| r2-B M2 v1→v2 继承语义自相矛盾 | ✅ 基本 | §2.4 写死 v1 非删除可继承（`tree=="."` 且 sha 相等）、v1 删除不继承必须重审；`prior_round_scopes` 返回 `{sha256, base_sha256: None, tree: "."}`；转换器/closure 同用 `anchor_compatible`。残留：closure 对 v1 删除的判定口径自相矛盾（见 M7） |
| r2-B M3 progress gitlink 与白名单互斥 | ⚠ 部分 | §2.2 第 5 条/§2.4 新增 `diff --cached --raw --no-renames -z` 并同步两处测试模板与 `_P1_SHOW_LINE`，降级写明行为；**但新引入的 `validate_scope_trees` 现场层 `git -C ... --show-toplevel` 与包装器 `-C` 一律 deny + 无模板冲突（Critical C1）** |
| r2-B M4 `review_policy` 复用含 git 校验破坏旧报告不追溯 | ✅ 基本 | 拆 `validate_scope_trees_shape(trees, files)` 纯结构供 `review_policy`；`validate_scope_trees(root, trees)` 只在 `verify_manifest`/消费点/validator 带 `--scope-manifest` 调。残留：`manifest_digest` 放哪个模块、是否保持 `review_policy` 仅 stdlib 导入面未写（Minor） |
| r2-B M5 manifest 侧树根安全/相对实参 root | ✅ 基本 | 规则 7 `load_manifest(path, root=)` 自检 + `validate_scope_trees(root, trees)` + `manifest["root"]==str(root.resolve())`；`verify_manifest` 树根相对实参 root 解析、`manifest["root"]` 仅一致性比对。残留：validator 无独立 `--root` 仍信报告 `root`（Minor） |
| r2-B M6 solution 根默认行为回归 | ✅ 基本 | §2.2 第 3 条：缺失/非 git 成员跳过+WARN（fresh clone 不 exit2）、路径落在跳过成员下 exit2、显式 `--tree` 无效 exit2、`--tree .` 回退、`executor=cli` 多树 exit2；§2.4 升级须知披露。残留见 M3（有效成员被显式 `--tree` 漏掉不 fail-closed） |
| r2-B M7 progress root-only 残留 | ✅ | §2.3 progress 行已写 `_get_staged`/`progress_snapshot`/展示格按报告 trees 并集、`extra_review/extra_other` 逐树产物前缀、v2 `_scope_drift` 忽略外部根仓 staged；M377 |
| r2-B M8 证伪条件 ① 与规则 10 矛盾 | ⚠ 部分 | ① 已改为修前红证 + 修后以 `trees=[...]` 断言（§2.5/§4.5）；**② 仍写成「篡改 manifest/report 任一 ⇒ verify / --scope-manifest / --dir 全须 FAIL（任一 PASS ⇒ 失败）」，各表面只看各自输入，字面不可满足（M2）** |
| r2-B m1–m11 | ✅ 基本 | m1 调用点含 `baseline_begin:310`；m2 前缀归属交叉引用已删；m3 `pin_trees` 分流/`INDEX`/unborn 已写死；m4 `commit` 模式删除已定义；m5 `manifest_digest` 签入 `trees` 并加篡改用例；m6 `_write_worktree_staleness:604`/closure 未暂存并集/`_incremental_breakdown` 已补；m7 锚点基本校正（剩 ±1）；m8 Tier A 改「必须实跑」；m9 未来措辞去除；m10 统一 `hash_source` 已收；m11 M377/M378 已补 |
| r2-A C1 删除 current 侧基线未定/与钉住 OID 冲突 | ✅ 基本 | progress/closure 明确 current 侧 = 当前 `HEAD` blob、输出 `prior_base_sha256`/`current_base_sha256`；同报告复算用钉住 OID；逐轮自身 trees；M376。残留：commit/range 模式 `base_ref` 非 HEAD 时用当前 HEAD 成为错误/无常基线（M4） |
| r2-A C2 verify 树优先级压过声明/new 成员静默失封 | ✅ 基本 | 声明压过旧快照（§2.2 第 1 条），verify 下传解析树集，候选摘要含 `trees`（M380）；残留同 M3（显式 `--tree` 漏声明成员） |
| r2-A M1 report.files 未绑定 | ✅ 基本 | 规则 9 `manifest_digest(report.trees, report.files)==report.sha256` + 带 manifest 时 `trees/files/sha256` 全等；validator/review_policy 补自检；M375/M379。残留：文件行投影不含 `review_round`（M5） |
| r2-A M2 v1 prior 删除继承/闭环语义 | ✅ 基本 | §2.4 + `prior_round_scopes` 完整锚 + 升级须知 + 转换器拒继承 + closure「视为需重审」；但 closure 同句又写「v1 prior 仅比 sha256」，机械上会 skip（M7） |
| r2-A m1–m8 | ✅ 基本 | m1 锚点 ±2 已修（剩 ±1）；m2 `baseline_begin`/测试夹具归属已补；m3 规则 2 例外句已写死；m4 `build_manifest` 消费接口 + `pin_refs` 已写；m5 worktree 无 base 遇删除文案/说明已写（但 §2.1 规则 5 内部措辞互斥，见 Minor）；m6 未来措辞去除；m7 gates 行 54 已入；m8 Tier A 已改必跑，§4.5 触发面原始输出仍留「落刀轮附」（落刀轮必交） |

## Critical

### C1 · v2 现场层校验（含 progress `_scope_drift`）与只读 git 包装器互斥：主链 progress 在既有 P1 闭包下必被拒

- **定位**：RFC §2.2 第 2 条（现场层 `git -C <abs> rev-parse --show-toplevel`）、§2.2 第 5 条（progress 侧 helper）、§2.3 `workflow_progress` 行（`按 scope.trees 逐树枚举暂存面（cwd=tree_root + 白名单模板…）`）、§2.4「只读 git 包装器」（`progress 多树/树过滤调用全部 cwd=tree_root … 不新增 -C/cat-file`）；`tests/test_guarded_continuation.py:401-414`（`-C` 一律 deny；模板仅 `diff --cached --name-only…`、`rev-parse --verify HEAD`、`show`，无 `--raw`、无 `--show-toplevel`）、`:622-627`（Windows 分支硬编码同一模板）；`_support/change_set.py:42-44`（`_run` 用 `git -C`）；`_support/workflow_progress.py:111-123`（只读通道异常码 126 处理范式）。
- **现象与场景**：维护者拍板新报告全 v2，因此 `progress` 对任何新报告都走 v2 分支。§2.2 第 2 条又要求「报告/清单消费入口（… `_scope_drift` …）必须调现场层」，而现场层按现文发 `git -C <abs> rev-parse --show-toplevel`：包装器对 argv 中任何 `-C` 直接在 `:403` deny（不看模板），且 `rev-parse --show-toplevel` 也不在白名单（`:411` 仅放 `rev-parse --verify HEAD`）。§2.4 又承诺 progress「不新增 `-C`」，与 §2.2 第 2 条自相矛盾。若 progress 复用 `change_set` 的 `staged_files_with_mode`，同样命中 `change_set._run` 的 `git -C`。既有 `tests/test_guarded_continuation.py:674-695`（M347 P1 闭包）明确断言 progress 期间无 `rc == 126` 且只用白名单模板。
- **影响**：既有 P1 闭包红；实际带只读包装器的会话里 progress 要么抛 `ScopeError`/rc126 失控，要么被吞成伪降级，多树/成员工作树进度不可信；即使 r3 补齐了 `--raw` 模板也无法覆盖此路径——这是与 r2-B M3 同类的**新引入白名单冲突**，且落在维护者拍板必保的主链上。
- **修改建议**：
  1. 在所有 progress 可达路径去掉 `-C`：`validate_scope_trees` 的现场层改为 `cwd=<abs tree root>` 执行 `git rev-parse --show-toplevel`（说明生成侧可保留 `cwd`，统一不用 `-C`）；`change_set` 树感知 helper 增加 `cwd` 版本（或 progress 专用只读枚举 helper，使用 `cwd=tree_root`）。
  2. 只读白名单新增模板 `'2|rev-parse|--show-toplevel||||'`，同步 `_WRAPPER_TPL`、Windows 冻结分支 `tests/test_guarded_continuation.py:622-627` 与 `_P1_SHOW_LINE` 式闭包钉；把 P1 测试扩到 v2 单树与多树报告（断言零 126、用到新模板）。
  3. 明确定义包装器缺该模板/`--raw` 模板时的降级（路径级保守 + 不把结论导向 `finish`），并加一条旧包装器反向用例。
  4. 同步修正 §2.2 第 2 条与 §2.4 的互斥措辞（「现场层 git 调用全部 `cwd=tree_root`，无 `-C`」）。

## Major

### M1 · `entry_for` 删除语义无 v1/v2 分派：严格 `base_sha256` 要求会击穿 v1 基线/旧清单兼容

- **定位**：RFC §2.1 规则 5（`删除条遇 base=="" 或 blob 不可读 ⇒ ScopeError`、`index 模式…base 必可读…失败 ⇒ ScopeError`、`worktree/范围模式…base=="" 时缺文件 ⇒ 「文件不存在」`）；§2.3 `review_scope_core` 行「v1 分支原样」；`_support/review_scope_core.py:108-159`（现 `entry_for` 无 schema 参数、worktree/index D 状态直接返 `absent`）、`:306-307`（`baseline_begin` 无 `base`、无捕获）、`:334-338`（`baseline_check` 才捕获）。
- **现象与场景**：规则 5 以无条件口吻规定删除必须带 `base_sha256` 否则 `ScopeError`，而工作树已先有的第一块单仓行为是「worktree/index 状态 D ⇒ 返回 `sha256="absent"`，不需要 `base`」。`baseline_begin` 记录脏工作区基线时会对 `sorted(status_map)` 里每个路径调 `entry_for(root, p, status_map)`（无 `base`），其中删除路径在 v2 严格语义下抛 `ScopeError`，直接从「记录脏基线」退化为 `review_scope.py baseline` exit 2；`baseline_check` 吞错后会把删除路径从 current 集丢掉。v1 `verify_manifest`/`build_manifest(trees=None)` 对含删除条目的旧清单（worktree/index、`base=""` 或旧 base）同样会从「再验 absent 一致」变成 `ScopeError` FAIL。规则 5 自己也互斥：worktree 段写「`base==""` 时缺文件 ⇒ 文件不存在（不产生删除条）」，下一句又写「删除条遇 `base==""` ⇒ ScopeError」；当状态是 `D` 时两句给出相反结论。
- **影响**：违反本 RFC 反复宣称的「v1 分支逐字不变」；baseline 命令在含删除的脏工作区回归；旧 v1 带删除清单不可复验；实现者按现文落刀会同时弄坏既有 `tests/test_review_scope.py:159-211` 同族语义。
- **修改建议**：给 `entry_for` 增加显式模式（如 `schema_version`/`require_base`，由 `build_manifest(trees=...)` 传 2、`trees=None` 与 `baseline_begin/check` 传 1 或默认 v1）；v1 保留「状态 D/基线缺失 ⇒ `absent`、无 `base_sha256`、不要求 `base`」原行为，v2 才要求删除必带 64-hex `base_sha256`；把规则 5 拆成 v1/v2 两段，写死「v2 删除条 `base==""` ⇒ `ScopeError`；worktree 缺文件且状态非 D、base=="" ⇒ `文件不存在`」；补三条回归：`baseline` 遇删除脏文件成功、v1 含删除 manifest 的 `verify` 仍一致、v2 worktree 无 base 遇删除报 `ScopeError` 指引。

### M2 · §2.5 `expected_if_false` ② 把不同输入面的校验器并成「任一 PASS ⇒ 失败」，字面不可满足

- **定位**：RFC §2.5 `expected_if_false` ②（`篡改 manifest/report 的 scope_sha256、files[].sha256|tree|hash_mode|base_sha256、trees[].base|head|root 任一 ⇒ review_scope.py verify、validate_review_report --scope-manifest、validate_review_report --dir 必须 FAIL（任一 PASS ⇒ 失败）`）；§2.1 规则 7/9；`scripts/review_scope.py:87-106`（verify 只读 manifest，不读 `review.json`）；`scripts/validate_review_report.py:209-227`（无 `--scope-manifest` 时只读报告、不读 manifest，且按契约只发 WARN）。
- **现象与场景**：篡改**报告**（`review_scope.files/trees/sha256`）而 manifest 不变时，`review_scope.py verify` 根本不读报告，必然 PASS；篡改**manifest**（如 `files[].base_sha256` 同时重算 `scope_sha256`，或只改 `trees[].root`）而报告不变时，`validate_review_report --dir`（不带 `--scope-manifest`）根本不读 manifest，按契约仅 WARN 报告行、退出码 0，必然 PASS。因此「任一篡改 ⇒ 三个命令全须 FAIL」永不可能满足，也与 r3 自己「旧轮/不带 manifest 只 WARN」的兼容条款冲突（与 r2-B M8 同类，但 ① 修了、② 留着）。
- **影响**：验收条件不可判伪，实现者只能写出永远失败或偷偷放水的测试；`discriminating_check{command, expected_if_false}` 形态不闭合（TEMPLATE §2.2 要求可复算命令与预期差值）。
- **修改建议**：按「目标物 × 输入面」拆开写：① 篡改 **manifest** 的 `scope_sha256`/`files[].sha256|tree|hash_mode|base_sha256`/`trees[]` 任一 ⇒ `review_scope.py verify` 与 `validate_review_report --scope-manifest` 必须 FAIL；② 篡改 **report.review_scope** 的 `trees/files/sha256/hash_source`（保持或同步改/不改 sha）任一 ⇒ `validate_review_report --dir` 与 `--scope-manifest` 必须 FAIL；③ 对 **manifest↔report 不一致**（`files`/`trees`/`sha`/版本）⇒ `--scope-manifest` FAIL。每条给一条可复制命令 + 预期输出（含 `--dir` 不带 manifest 仍 WARN 的对照反例），并补对应测试针。

### M3 · 显式 `--tree` 是否恒并 `.` 未写死；显式 `--tree` 漏掉有效 solution 成员不 fail-closed

- **定位**：RFC §2.2 第 1 条（`① --tree <root>（可重复；若给出则覆盖其余来源，含 --tree . 单树回退）`）、§2.2 第 3 条（仅不存在/非 git 成员跳过；`显式 --tree <该成员> 但无效 ⇒ exit 2`）、§2.3 `atlas_workflow` 行（`把解析后的完整非根树集序列化为 --tree <root>`）、§2.1 规则 1（`.` 恒在首位）；`scripts/atlas_workflow.py:1260-1282`。
- **现象与场景**：(a) 规则 1 要求 `trees[]` 非空且 `.` 恒首位，但 §2.2 第 1 条说显式 `--tree` 覆盖其余来源；若字面理解为「显式列表即全集」，`verify` 下传非根树 `--tree web` 会让 `atlas review` 解析成 `trees=[web]`（缺 `.`），当场违反 schema；若理解为「显式列表恒并 `.`」，则应在 §2.2/§2.1 明说（`--tree .` 得 `[.]`，`--tree web` 得 `[., web]`），否则 `verify` 下传「非根树集」的写法依赖未写死语义。(b) 当 `atlas.solution.yaml` 声明成员 `web` 且目录有效，用户按单树回退传 `--tree .` 或只传 `--tree api`：现有规则只在「成员失效/跳过」时 exit 2，有效成员被显式漏掉不报；若任务卡 `paths`/暂存/覆盖落在 `web/`，`tree_excluded_prefixes` 又会把根树 `web/` 哨兵去掉，任务 paths 落不回任何树 ⇒ 根仓同时有其它暂存改动时 `verify`/`review`/`finish` 可以只封根树而 PASS（r2-A C2 建议的「声明成员不全在解析树集内 ⇒ exit 2」未落地）。
- **影响**：多树主链 verify→review 可能因缺 `.` 直接 exit 2，或声明的成员在显式参数下静默失封；与「声明压过旧快照」的 fail-closed 方向不一致。
- **修改建议**：写死 `resolve_review_trees(root, explicit=…)` 的集合运算：显式分支 = `[.] ∪ explicit`（去重、`.` 首位、其余按 root 排序；`--tree .` ⇒ `[.]`）；verify 下传**全部解析树根（含 `.`）**而非「非根树集」；若 `atlas.solution.yaml` 存在且解析树集缺任一有效成员根，而任务卡 paths/`scope_paths`/暂存/覆盖路径与 `member_root` 有交集，则 exit 2 点名成员与路径（无交集可 WARN）；补 `verify --tree .` + 成员有暂存 + 根仓有暂存的反例与「`--tree web` 产 `trees=[".", "web"]`」正例。

### M4 · 删除条目 current 侧基线一律取「当前 HEAD」：commit/range 模式的非 HEAD base 会误判或算错

- **定位**：RFC §2.3 `workflow_progress`/`review_closure` 行（`删除条目 current 侧基线 = 该树当前 HEAD 提交的 blob`）、`current_scope_anchor(root, rel, *, tree_root, hash_source, mode)`（无 `base_ref` 参数）；§2.1 规则 2/6（`base_ref/head_ref` 人读不入摘要）；§2.5 / §2.3 `atlas_review` 范围模式（`range_candidate(..., trees)`，`hash_source="commit"` 路径）；`scripts/review_closure.py:71-78`。
- **现象与场景**：暂存/index 报告 `base_ref="HEAD"`，用当前 HEAD blob 做 current 侧基线成立；但 `atlas review --from main --to feature`（commit 模式、`base_ref="main"`）或 `review_scope.py manifest --hash-source commit --base HEAD~1 --head HEAD` 的 `base_ref` 不是当前 HEAD。若 HEAD 与 base_ref 不同步（分支 review、HEAD 前进、非当前分支），`show HEAD:old.ts` 给出的 blob 与「被审范围基线 `main`」无关：内容相同也会因分支不同/缺失而报漂移，内容变化却可能相等而漏漂；`current_scope_anchor` 签名根本没有接收 `base_ref`/base 的入口。另一方面 `base_ref` 被人为排除在 `manifest_digest` 之外（仅人读），若改用它解析当前基线，篡改 `base_ref` 又不可检出。
- **影响**：跨轮删除锚在 range/commit 报告上误报/漏报；与「完整锚」承诺及 `review_closure` WARN observer 可信度冲突；后续消费者若各自用 `base_ref` 会分叉。
- **修改建议**：把 current 侧基线规则按 `hash_source` 写死：`index`（暂存）⇒ `base_ref` 恒 `"HEAD"`、取当前 HEAD blob；`commit/range` ⇒ 明确二选一并落字：(i) 若做跨时间删除漂移，current 侧取「当前 `base_ref` 解析出的提交」的 blob，并把 `base_ref` 纳入 `manifest_digest` 或单独签名的 `base_ref_anchor`（否则不可篡改）；或 (ii) 声明 commit/range 删除条只做**同报告钉住 OID 复算**、不做跨时间删除漂移（closure 跳过并写明边界）。同时给 `current_scope_anchor` 增加 `base_ref`/`base` 参数并写清 `rel` 是树相对还是清单根相对；补 `--from <非 HEAD ref> --to` 删除场景的 progress/closure 用例。

### M5 · v2 `files[]` 键集与摘要投影漏 `status`/`size`/`review_round`：形状门会拒真清单，继承来源轮可篡改

- **定位**：RFC §2.1 规则 4（files 要求/禁止项，未列 `status`/`size`/`review_round`）、规则 6（v2 文件行仅 `tree\0path\0sha256\0hash_mode[+base_sha256]`）、规则 7（`validate_scope_trees_shape`「键集/类型」）；§2.2 第 2 条纯结构层；`_support/review_scope_core.py:108-159`（实际条目含 `status`、`size`）、`scripts/atlas_review.py:928`（写 `review_round`）、`scripts/cli_review_convert.py:300-317` 与 `_support/review_policy.py:431-440`（按 `review_round` 分本轮/继承并做计数对账）。
- **现象与场景**：(a) 真实清单/报告每个文件条都有 `status` 与 `size`（示例也带），round≥2 清单还有 `review_round`；若「键集/类型」严格按规则 4 只认列出的字段，所有真实 v2 清单/报告都会被纯结构门拒绝；若放行未知键，又等于无约束。(b) `manifest_digest` 投影不包含 `review_round`：同一文件把 `review_round` 从本轮（缺省/round）改成旧轮或反之，`report.sha256`/`manifest.scope_sha256` 自检仍过；转换器/`review_policy` 的「本轮实审集 vs 继承集」计数完全依赖该字段，篡改可把本轮实审文件伪装为前轮继承，或在 `reviewed` 数字配合下绕过覆盖对账（报告顶层 `reviewed/expected` 不在 scope 摘要内）。
- **影响**：v2 形状门要么误杀（主链全红）要么形同虚设；继承 provenance 失去可验证性，与 r2-A M1「report.files 绑定」同一安全面留口。
- **修改建议**：在 §2.1 规则 4/6 写出规范文件条目：必需 `{path, tree, sha256, hash_mode}`，可选 `{status, size, review_round}`，删除条必需/非删除禁止 `base_sha256`；纯结构层按此白名单校验类型/值域（`review_round` 为 `1 ≤ rr ≤ round` 的整数或省略）。摘要投影明确是否含 `review_round`：建议把 `review_round` 纳入 v2 文件行（或另签名一个 `inheritance_digest`），并同步 `manifest_digest`/校验器/示例；补「改 `review_round` 或删 `status`/`size` 被形状/自检拒」用例与变异钉。另把规则 9 的 `report.schema_version==2` 统一写成 `review_scope.schema_version==2`（顶层报告恒 4，避免实现者误按顶层判）。

### M6 · `bug_backflow` 多树变更锚只改对账基座，不改枚举口径：成员实现改动进不了 `implementation_files`

- **定位**：RFC §2.3 `bug_backflow` 行（`路径基座声明 = 清单根相对；review_scope.files[].path 与 implementation_files 同基座比较（成员内实现文件在清单仓任务里记 root-relative web/...）；补多树对账用例，不改 record 结构`）、§3 最后一条（`路径基座 root-relative 对账 + 成员路径用例`）；`_support/bug_backflow.py:263-325`（`_raw_entries`/`source_snapshot` 只跑根仓 `git diff --cached/--raw`）、`:964`（staged 调用无树参数）。
- **现象与场景**：主夹具是「普通清单仓（根仓 git）+ 根内成员 `web/`（独立 git 仓、根仓中 untracked）」。实施成员 `web/src/...` 的变更只存在于 `web` 自己的索引，根仓 `git diff --cached --raw` 只看到 `?? web/`（或空），因此 `source_snapshot(root, "staged", ...)` 产出的 `implementation_files` 不含任何 `web/...` 路径；`validate_review_anchor` 的「实现文件未进入实审集」检查遍历的是这个空/根-only 集合，不会要求 `web` 路径进入 `review_scope.files`；`index_worktree_findings` 也不会检查成员工作树。r3 只写「成员内实现文件在清单仓任务里记 root-relative `web/...`」，但没有哪条数据路径会生成这些条目。
- **影响**：维护者拍板「全链 + 变更锚」在变更/缺陷类任务上对成员仓形同空门（审计记录缺成员实现文件、不校验覆盖）；`bug_backflow` 的多树对账用例只能人工捏造 record，不是真实链路。
- **修改建议**：给 `source_snapshot`/`_raw_entries` 增加 `trees` 参数，复用同一逐树 `diff --cached --raw --no-renames -z` helper（过滤 gitlink + `tree_excluded_prefixes`），产出 root-relative `web/...` 路径；`record` 结构保持兼容（仅路径集合扩大）。若本期不做枚举改造，则应把 §2.3/§2.4/§2.7 的「变更锚全链」措辞降级为仅路径基座对齐，并明确成员实现不入 `implementation_files` 的边界；补「成员 `web/src/x.py` 暂存 + 报告未审 `web` ⇒ `validate_review_anchor` 点名」的真实链路用例与变异钉。

### M7 · closure 的 v1 prior 删除条：同句既写「v1 prior 仅比 sha256」又写「视为需重审」，按前者实现会恒等跳过

- **定位**：RFC §2.3 `review_closure` 行（`漂移比较用 anchor_compatible（v1 prior 仅比 sha256，v1 prior 删除条无锚 ⇒ 不可继承/视为需重审；v2 比完整锚）`）、§2.4「v1→v2 跨轮继承」；`scripts/review_closure.py:416-447`（`:423-433` 取 `old=item["sha256"]`、`current==old` 即 `continue`）。
- **现象与场景**：升级窗口 r1 为 v1 报告且含删除路径（`sha256="absent"`），r2 为 v2 报告。若 closure 按「v1 prior 仅比 `sha256`」执行：`current_scope_hash` 对删除/缺失路径返回 `absent`（`:77-78` 或 v2 anchor 的 `sha256` 侧），`old=="absent"` 相等 ⇒ `:429` 直接 `continue`；即使 r2 没有把该路径（带 `base_sha256`）列回实审集，closure 也不会发 `scope_drift`。这与「v1 prior 删除条不可继承/必须重审」相反，旧删除内容可无告警留在历史里；反之若一律把 v1 删除条判为需重审，又未写「最新轮已审（存在带 `base_sha256` 的 v2 条目）即可消警」的收敛条件，会永久 WARN。
- **影响**：升级窗口里删除锚的闭环对 v1 prior 删除恒静默或永久告警，二者皆错；r2-A M2/r2-B M2 的升级语义在 closure 侧仍未闭合。
- **修改建议**：在 §2.3 closure 行写死算法：对 prior 条目先判 `anchor_compatible`：v1 非删除按 `tree=="."` + `sha256` 等值；v1 删除条（`sha256=="absent"` 且无 `base_sha256`）**视为不兼容**；仅当最新轮 `review_scope` 有同路径 v2 条目且其 current 侧（当前 HEAD/树 base blob）与最新记录一致（即已重审且锚吻合）时才放行，否则发 `scope_drift` 并带 `prior_base_sha256: null` / `current_base_sha256`；补「v1 r1 删除 + v2 r2 未重审 ⇒ WARN；r2 重审且带锚 ⇒ 无告警」两用例与 M376/M378 扩展。

## Minor

- **m1 · 锚点 ±1**：`_support/review_scope_core.py:162-172` 实为 `162-171`；`_support/review_policy.py:394-448` 实为 `393-448`，`review_scope_core.py:162-172`、`review_policy.py:9-12`（import 在 10-11）。落刀时顺手校正。
- **m2 · §2.1 规则 5 worktree 句内互斥**：`base=="" 时缺文件 ⇒ 文件不存在（不产生删除条）` 与 `删除条遇 base=="" ⇒ ScopeError` 未区分状态 `D`/非 `D`；并入 M1 修法写清（v2 下状态 D 且无 base ⇒ ScopeError；状态非 D 且无 base ⇒ 文件不存在；v1 保持旧 absent）。
- **m3 · commit 模式 `head==""` 语义未定义**：规则 1 允许 `head ∈ {"INDEX", 40hex, ""}`，但 `entry_for` 现以 `f"{head}:{rel}"` 拼 spec，`head==""` 会拼成 `:rel`（静默读索引）。请规定 commit/worktree 下 `head==""` ⇒ `ScopeError`（或明确只允许 index `"INDEX"`），并禁止非 index 树出现 `head="INDEX"`。
- **m4 · `manifest_digest` 序列化未写死**：规则 6 只说「排序后树行 + 排序后 v2 文件行，整体 sha256」，缺行连接符（`\n`?）、树排序键（按 `root` 字符串）、是否带 `schema_version`、文件行投影（见 M5）；请给出与 `scope_digest` 同风格的逐字节规范，否则不同实现互不兼容。
- **m5 · 嵌套树根/坐标映射未定义**：`tree_excluded_prefixes(trees)` 说「路径 == 或位于其他声明树根下」，但未说明是否允许 `web` 与 `web/vendor` 嵌套、各树枚举时前缀如何换算到该树相对坐标、`files[].path` 与 `tree_rel` 的映射 helper 是否单源；请补充（建议禁止嵌套树根，校验时拒绝，或明确按清单根坐标投影并统一映射 helper）。
- **m6 · `review_policy` 纯函数与 `manifest_digest` 归属**：`review_policy` 目前只 import `hashlib`/`re`，而 `review_scope_core` 依赖 `subprocess`/`os`/`win_compat`；请明确 `manifest_digest` 是否为独立纯函数模块（如 `review_scope_core` 中纯定义且 `review_policy` 可安全引用，或放入 `review_policy`），避免把 FS/git 依赖带入形态校验器（r2-B M4 残留）。
- **m7 · 纯结构层缺树根词法校验**：§2.2 第 2 条纯结构层未列 `trees[].root` 的绝对路径/`..`/空串检查；`validate_review_report --dir` 对 `root:"../../x"` 可能放行。请在 `validate_scope_trees_shape` 增加无 FS 的词法检查（拒绝绝对、`..`、空、反斜杠），现场层再做 `resolve/is_relative_to/show-toplevel`。
- **m8 · `scope_digest(schema_version=2)` 与 `manifest_digest` 双摘要冗余**：规则 6 两套 v2 摘要并存但调用点归属只列 manifest_digest；若无真实 v2 调用点请删 `scope_digest` 的 v2 分支（保留 v1 参数签名兼容），或写明唯一边界（如 `scope_digest(v2)` 仅作单文件/调试，不作封口），避免实现者错用。
- **m9 · 旧副本清单漏 `review_scope.py verify`**：§2.4「旧副本读 v2」列了 converter/validator/finish/closure，但旧 `review_scope.py verify` 读 v2 manifest 同样因 `scope_digest != manifest_digest` FAIL；补一句让升级须知完整。
- **m10 · `finish` 无报告/`--force` 路径树来源**：§2.3 finish 行只写「`finish_task` 从最新报告 `review_scope.trees` 传入」；`_validate_finish_gates` 在 `--force`（跳过 review 检查）或无报告时无 trees，`check_structure_freshness(root, None)` 仍会把 `web/` 当未跟踪脏面 FAIL（`workflow_finish.py:758,778-784`）。请让 `check_structure_freshness` 在无报告时回退 `resolve_review_trees(root, None, prior_scope=最新报告)`（或 solution 声明），并补 `finish --force` 多树用例。
- **m11 · `validate_review_report --scope-manifest` 无独立 `--root`**：解析现场仍以报告自身 `root` 为根（与 manifest `root` 比对可挡不一致，但恶意报告+恶意 manifest 同时指到根外时无第三方锚）。可按需加可选 `--root`（缺省沿用报告 `root`），或在门册写明信任边界。
- **m12 · D156/车道落刀轮义务**：§4.5 三态「单案修复（无留出集）」+ QUEUE 观察行（owner/补验期限/升室/出室/车道）齐全，Tier A 已改「必须实跑」；但触发面 (b) 的 `git diff --name-only` + `closeout_derive.py` 原始输出仍写「落刀轮附」，且 §2.5 证伪命令形态建议收敛为单条可复制的 `discriminating_check{command, expected_if_false}`（①–⑤ 拆分后逐条对应输出），落刀轮须实贴（按 `closeout.md:89` 与 `proposals/README.md:74`，不得只写结论）。

## 建议（处置）

1. **先修 C1（Critical）**：全链 progress 可达路径去掉 `-C`（`validate_scope_trees` 现场层、`change_set` 枚举 helper 用 `cwd=tree_root`），白名单/两处测试模板加 `rev-parse --show-toplevel`，扩 P1 闭包测试到 v2 单树/多树；删掉 §2.2 第 2 条与 §2.4 的互斥措辞。
2. **兼容核心（M1/M5）**：`entry_for` 增加 v1/v2 模式分派，v1 保留无 base 删除 absent；规范 v2 文件条目键集（`status/size/review_round`）与摘要投影（建议签 `review_round` 或明确边界）；统一 `review_scope.schema_version` 符号，补当前工作树 baseline 删除回归。
3. **验收可判伪（M2/M3）**：重写 §2.5 ② 按输入面拆分；写死 `resolve_review_trees` 显式列表恒并 `.`、verify 下传全部树根、solution 有效成员被显式漏掉且路径相交 ⇒ exit 2；补对应正反用例。
4. **语义收尾（M4/M6/M7）**：commit/range 删除 current 侧基线按 `base_ref` 明确（或声明不做跨时间漂移、签 `base_ref`）；`bug_backflow.source_snapshot` 增树感知枚举（或下调全链承诺）；closure 写死 v1 prior 删除条的漂移/重审算法。
5. **Minor 顺手收口**：锚点 ±1、规则 5 措辞、commit `head==""`、`manifest_digest` 字节规范、嵌套树、纯结构层词法校验、旧副本清单、`finish` 无报告树回退；保留 r3 已做对的单源 helper、`manifest_digest` 签 `trees`、`tree_excluded_prefixes`、`pin_refs`、solution 缺席 WARN、Tier A 必跑与 M365–M380。
6. **落刀轮必交**：全量 pytest（含 `ATLAS_TEST_ENV=macos`）+ `atlas_check --fast` + 三层快检 + `atlas eval host` Tier A 实跑输出；§4.5 贴 `git diff --name-only` 与 `closeout_derive.py` 原始输出；新测试文件入 `tests/platform_skips.json` 分区、四轨夹具按实时 `--collect-only` 重录、`shared/gates.md` 用例数与 `docs/map/*` 锚同批。

## 总体判断

**修后通过（C1 与 M1–M7 修净后可通过；按现文直接落刀不通过）**。r3 对 r2 两路 Critical/Major 的绝大部分已实质处置：单源 `resolve_review_trees` 与 verify 解析树下传、根树嵌套仓 `?? web/` 的 `tree_excluded_prefixes` 统一排除、`pin_refs=False` 读面、`manifest_digest` 签入 `trees`、report↔manifest `files` 绑定、solution 缺席跳过 WARN、progress root-only 残留入面、manifest 侧树根相对实参 root 校验、`commit` 删除语义、Tier A 必跑、M365–M380 续编均成立，维护者三项拍板（全链多树、新报告全 v2、只认 `--tree`/solution 成员不做 `.gitmodules`）被尊重且事实锚点基本准确；但仍残留 1 处会打红既有只读闭包与新 v2 主链的 Critical（现场层 `git -C ... --show-toplevel` 与包装器 `-C` deny/无模板互斥）以及 7 处 Major（`entry_for` v1/v2 删除分派、证伪条件 ② 自相矛盾、显式 `--tree` 聚合语义与漏声明成员、commit/range 删除 current 侧基线、`files[]` 键集与 `review_round` 未签、`bug_backflow` 根-only 枚举、closure v1 删除条口径矛盾），补齐上述条目并附落刀轮证据后可复审通过。