# REVIEW-20261223-04-a-r5 · RFC-20261223-04 r5 复核（A 路）

> 轮次 r5 · scope_mode `proposal` · 审查者 A 路（只读，fresh context，未修改任何文件） · 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（r5 草案，257 行） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交的「第一块：单仓删除路径解析」修复与新增测试（17 改 + 10 未跟踪：8 份 r1–r4 评审稿、RFC-04、RFC-05）
> 仓根 `/Users/sunwenzhe/Desktop/atlas`，下列 `path:line` 均相对此根。并行件：`proposals/RFC-20261223-05-backflow-conflict-stability.md`（issue #118，r1，基线同为 `ae9f6ed`）。

## 独立复述

**（A）方案提议做什么。** 在维护者三项拍板（全链多树、新报告一律 scope 契约 v2、树来源只认显式 `--tree` 或 `atlas.solution.yaml` 的 `members[].path`）下，把 v4 内容封口从「清单根单索引」扩为逐树模型：`scope-manifest.json` 升 `schema_version: 2`，新增 `trees[]`（每树钉 40 位 `base`/`head` OID、统一 `hash_source`）、`files[]` 每项带 `tree`、删除条带 `base_sha256`；v2 摘要在 `review_policy` 收敛为唯一 `manifest_digest(trees, files)`，并把 `review_round` 在摘要前写入条目；生成侧固定「`pin_trees` 一次（候选前）→ 同树继承 → `build_manifest(pin_refs=False, review_rounds=…, round_no=…)`」，消费侧一律 `pin_refs=False` 且重建时按路径携带 `review_round` 合成摘要。`atlas review`/`review_scope.py`/converter/validator/`verify`/`finish`/`progress`/`closure`/`bug_backflow` 按报告树或解析树对齐，删除条按 v1/v2 分派 `entry_for`，index 报告补「已提交删除」复算，progress/finish 的 `missing` 集走删除四态，`executor=cli` 多树启动前 exit 2，并给出升级须知、证伪 ①–⑨、变异钉 M365–M386 与 D156/QUEUE 观察行。

**（B）按文档现有系统如何工作。** 现行封口内核单根单树：`_support/review_scope_core.py:66-105` 只跑当前根 `git status`，`:108-159` 的 `entry_for` 只跑当前根 `git show`，`:174-194` 的 manifest 只有一组 `root/base/head/hash_source`，`:162-171` 的 `scope_digest` 只哈希 `path+sha256+hash_mode`，`:197-214` 的 `load_manifest` 无自检，`:217-233` 的 `verify_manifest` 只比 `sha256`。消费链同构：`scripts/atlas_review.py:916` 先 `build_manifest` 算摘要，`:919-921` 才补 `review_round` 再写盘，`:543` 的 `prior_round_scopes` 只返回 `{path: sha256}`；`scripts/cli_review_convert.py:318,326` 从 manifest 读 `review_round` 并用 `scope_digest` 核对；`scripts/atlas_workflow.py:1261,1337-1360,1799-1826` 的 verify 前置与下传无 `--tree`；`_support/workflow_finish.py:138-227` 的 `_scope_matches`、`:1069` 的结构新鲜度、`_support/workflow_progress.py:134-233` 的 `_scope_drift`（`:178` 删除跳过只在 `recorded∩staged`、`:190-196` missing 集直接 `still_missing`）、`_support/change_set.py`、`scripts/review_closure.py:71-78,391-447`、`_support/bug_backflow.py:305,964` 全部按根仓枚举。工作树已先修单仓删除路径（`--no-renames`、保留非 `??`、`entry_for(base)`、`_inherit_prior_scope` 传 `status_map`）；`shared/solution.md:24,133` 声明成员目录 untracked、Phase 2 baseline/freshness 未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| `HEAD = ae9f6ed`；RFC 257 行；工作树 17 改 + 10 未跟踪 | ✅ | `git log`/`git status`/`wc -l` 实测吻合；r1–r4 双评 8 份齐全 |
| §1.3 第一块修复（`--no-renames`、保留非 `??`、`entry_for` worktree `base`、`_inherit_prior_scope` 传 `status_map`） | ✅ | `review_scope_core.py:66-105,126-134`、`atlas_review.py:568-574`、`change_set.staged_files` 均带 `--no-renames` |
| `review_scope_core.py:40-55 / :66-105 / :108-159 / :162-171 / :174-194 / :197-214 / :217-233 / :236-274 / :306-307` | ✅ | 逐条命中；`prior_round_scopes:236-274` |
| `atlas_review.py:895-928 / :345-368 / :484-497 / :534-579 / :543 / :582 / :604` | ✅ | `:543` 实为 `prior_round_scopes` 调用；`:604` 为 `_write_worktree_staleness` 定义 |
| `atlas_review.py:… :1005`（`seal_bug_anchor` 调用） | ⚠ | 实际调用 `scripts/atlas_review.py:976`、定义 `:625`；`:1005` 是 `failed = any(...)` |
| 「删除 step 4 现有 `:925-928` 事后补 `review_round` 循环」 | ⚠ | 事后循环实际在 `scripts/atlas_review.py:919-921`；`:925-928` 是 `detail` 摘要打印，照字面删会误删展示行 |
| `atlas_workflow.py:1260-1282 / :1337-1360 / :1799-1826` | ✅ | `build_verify_review_cmd:1261`、`cmd_verify:1337`、`_has_staged_changes:1799`/`_worktree_drift:1808`；`verify` CLI 无 `--tree`、`finish`/`progress` 同样无（r5 已不再让 finish/progress 指引不存在的选项） |
| `workflow_finish.py:138-227 / :691-707 / :710 / :1069`；staleness 复核 `:352-356` | ✅ | `_scope_matches:138`、`_worktree_dirty_paths:690`、`check_structure_freshness:710`、`_validate_finish_gates` 内 `:1069` 调用无 trees |
| `change_set.py:42-44 / :67-96 / :99-106 / :128-149 / :176-204 / :266-279` | ✅ | `_run` 仍 `git -C`（r5 改为 `cwd` 属本批改动面）；`worktree_staleness:266-280` 用 `scope_digest:274` |
| `workflow_progress.py:111-123 / :134-233 / :225-232 / :292 / :341-400`；`:178`、`:190-196` | ✅ | `_blob_digest:111`、`_scope_drift:134`、快速路径 `scope_digest:230`、`_get_staged`、`progress_snapshot:341`；`:178` 删除跳过确实只在 `recorded∩staged` |
| `review_closure.py:71-78 / :391-447` | ✅ | `current_scope_hash:71` 单仓；未暂存集合与 `latest_git_scope` 在 `:391-447` |
| `bug_backflow.py:263-325 / :862-903 / :964 / :454-560`；`source_snapshot` 只排除 exact artifacts | ✅ | `source_snapshot:305`、`artifact_paths:810`、`:964` 无树参数；与 RFC-05 §1.2 对 `.atlas/tasks/**` 的现实判断一致（当前会进 `implementation_files`） |
| `review_policy.py:9-12 / :393-448`；`review_round` 值域 `:433-440`、`reviewed` 对账 `:442-448` | ✅ | 纯 `hashlib`/`re`，无内部 import |
| `shared/gates.md` 行 54/55/58/59；`shared/closeout.md:154`；`shared/independent-review.md:74/196-207/262` | ✅ | 54=validator、55=review_scope、58=派工绑定、59=增量继承；后两项沿用 r4 双评核验 |
| 只读包装器：`test_guarded_continuation.py:595` `_P1_SHOW_LINE`、`:622-627` Windows 分支；p2 `:420` | ✅ | shell 模板只允许 `--name-only … --diff-filter=ACDMRT -z` 与 `show`；p2 已有 6 参 `--raw -z --no-renames --abbrev`，r5 新增 5 参 `--raw --no-renames -z` 属新增不撞现有模板 |
| 最大变异号 M364；M365–M386 不撞号；RFC-05 用 M387–M389 | ✅ | 实扫最大 M364（`tests/test_solution_requirement_create.py`）；两批号段无重叠 |
| 维护者三项拍板未重开 | ✅ | 全链/全 v2/显式树来源均在正文；prior 快照回退限定「同 unit、无显式/无声明、非发现来源」，r4 双评已认可，不构成拍板 #3 违反 |
| #118 协调不冲突、不重复踩坑 | ✅/⚠ | RFC-05 r1 只修 `analyze_impact`/指纹排除/adapter 稳定 ID/决策协议，明确「不碰多树」；两批同改 `_support/bug_backflow.py` 与 `shared/gates.md`（不同行），测试面策略互补（RFC-05 不新增 collected 节点避免夹具竞态）；r5 已要求「先合 #118 或同批合流」，但未点名 RFC-05 的 `exclude_prefixes` 口径（见 Minor m5） |
| 删除四态/`missing` 集自洽（index 已提交删除、路径复活、H2 换届、对象缺失） | ✅ | 规则 5 index 的「非 D + base 可读 ⇒ 删除」使 `verify_manifest`/`_scope_matches` 对已提交删除可重建；progress ①–④ 与 `missing`「树索引+HEAD 无路径 ⇒ 满足」闭合，范围报告已提交删除同样不误报 |
| 摘要链自洽（`review_round` 生成→摘要→复算） | ✅ | 规则 8 在摘要前打标；规则 7 用「重算内容字段 + 携带 `review_round`」合成；`_scope_matches` 同；同步重算摘要的 `review_round` 篡改明确交给 converter 来源轮核验与 validator `reviewed` 对账，未再声称摘要单独防它 |
| 证伪命令与 D156/车道义务 | ✅ | post-fix 命令为合法 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest …`；§4.5 三态「单案修复（无留出集）」+ QUEUE 五要素（owner/2027-01-31/升室/出室/慢车道）齐全；中文后置措辞四短语实扫命中 0（`Phase 2` 引用为既有契约边界，§2.7 已声明非新增后置承诺） |
| 修前红证可复算 | ✅ | `entry_for` `:146-156`：根仓 status_map 只有 `web/`、`web/src/a.ts` 判 clean、`show :web/src/a.ts` 失败且非 D ⇒ 必抛 `index 中文件不存在`，与 §1.2/§4.5 输出一致 |

## r4 意见处置核验

| r4 编号 | r5 处置 | 结论 |
|---|---|---|
| r4-A C1 / r4-B C1（`review_round` 写入时机/载体/重建链未闭合） | 规则 4 改为「manifest 与 report 共用同一 `files[]`、同值；继承写来源轮、本轮写本轮可省略」；规则 6 `review_round` 入摘要并明确同步重算时由 converter/validator 对账；规则 7 重建用「重算内容字段 + 携带 `review_round`」；规则 8 `build_manifest(..., review_rounds, round_no)` 摘要前打标 + step 4 单次构建；黄金向量含 round1 每条 `review_round=1` 与 round2 继承两条；M384 | ✅ 实质闭合；生成→自检→verify/finish 复算可逐字节复现 |
| r4-A M1（已提交删除落 `missing` 集误报；v2 index 不接受 clean 缺失路径） | 规则 5 index 补「非 D 且 `show base:rel` 成功 ⇒ 删除 + `base_sha256`」；§2.3 progress/finish `missing` 集四态；删除四态 ①–④；M368/M385；证伪 ⑥ | ✅ 两类主流程（暂存删除审后提交、范围审查已提交删除）均有落点 |
| r4-A M2（证伪 ③ 的 `--dir` 输入面不可满足） | §2.5 拆 ③a（不重算 sha ⇒ `--dir`+`--scope-manifest` 必 FAIL）/③b（同步重算 ⇒ `--scope-manifest` 必 FAIL，`--dir` 不保证）；§2.3 validator `--dir` 只做报告自检 | ✅ 按目标物×输入面可独立判伪 |
| r4-B M1（已提交删除后同路径复活误判「对象不可判」） | 四态 ② 显式补「索引/工作树存在（删→提交→同路径复活）⇒ 按内容比 `sha256`」；④ 仅对象通道不可判才 fail-closed；M368 含路径复活 | ✅ |
| r4-A m1–m5 | `:543` 锚点 ✅；规则 7 措辞改「`status`/`size` 不签名、单侧篡改不检出」✅；`review_round` 载体统一 ✅；值域分层（shape 只验正整数、report 层验 `≤ round`）✅；候选前 `pin_trees` 一次 ✅ | ✅ 全部落文 |
| r4-A m6–m11 | finish/progress 不再指引不存在的 `--tree` ✅；`bug_backflow` 树来源写明「最新报告 trees / resolve 回退」且首次 `[.]→[.,web]` 摘要变化属预期 ✅；证伪 ⑥ 按 index/范围分写 ✅；solution 缺席与 prior 交互按「仅本轮解析来源的 prior 树才 exit 2」收敛 ✅；M372 覆盖范围 refs ✅；调用点「5 处」计数已删 ✅ | ✅ 均有对应文字 |
| r4-B m1–m5 | 载体与规则 9 对齐 ✅；`current_scope_anchor` 增 `head/base`、`current_scope_hash` 薄包装翻译 ✅；`--tree .` 漏成员「暂存/未暂存改动 或 路径交集 ⇒ exit 2」✅；升级须知编号 ①–⑤ 与 §2.7 范围审查段 ✅；`tree_path_mode` 检测 160000 ✅ | ✅ |
| r4-B m6–m9 | `seal_bug_anchor` 传 trees 已写（锚点 `:1005` 错，见 Minor m1）；`worktree_staleness.trees` 形状进 `review_policy` 校验 ✅；② 括注「不重算摘要」✅；`recorded_base_sha256` 命名、finish 复核点 `:352-356` ✅；`load_manifest(root=)` 一致性仅 v2 强制 ✅ | ✅ 实质处置，锚点偏差非阻塞 |

## Critical

无。r4 唯一阻塞项 C1（及两路重复确认）已按 r4 建议的传递链闭合，且规则 4/6/7/8/9 与 §2.3 各消费者行一致，未引入新的摘要自相矛盾。

## Major

无。规则 5 index「已提交删除」与 progress/finish `missing` 四态互补闭合；证伪 ③ 已按输入面拆分；四态含路径复活与 H2 换届，范围报告边界写明（仅比 `sha256`，不做跨时间删除漂移），与 `atlas_review.py:916-918` 范围模式 `hash_source="worktree"` 一致。

## Minor

- **m1 · 两处锚点偏差（改字即可）**：RFC §1.2/§2.3/§3 写 `seal_bug_anchor`（`:1005`），实际调用 `scripts/atlas_review.py:976`、定义 `:625`；规则 8/§3 写「删除 `:925-928` 事后补 `review_round` 循环」，实际循环在 `scripts/atlas_review.py:919-921`（`:925-928` 是 `detail`/摘要打印行，照字面删会误删展示输出）。请改为 `:976`/`:625` 与 `:919-921`。
- **m2 · 规则 5 v2 index 分支两条错误面互斥**（§2.1 规则 5）：同一条里既写「二者皆不成立 ⇒ 『文件不存在』」，又写「`show <base>:<rel>` 失败 ⇒ `ScopeError` 点名 `tree/rel/base OID`」。字面执行会让「索引与基线都从未有过该路径」也报成「base 对象缺失」，把排查引向浅克隆/GC。建议写死三态：状态 `D` ⇒ 删除（base 空/不可读才点名 OID）；状态非 D 且 base 树中该路径存在 ⇒ 删除；base OID 可解析但路径不在其中 ⇒「文件在索引与基线均不存在：rel」；base OID/对象不可读 ⇒ `ScopeError` 点名 OID。
- **m3 · 「删除条」判据未钉**（§2.1 规则 4）：`base_sha256`「仅删除条必需、非删除条禁止」与 `anchor_compatible` 都依赖「删除条」定义。建议写死 `sha256 == "absent" && hash_mode == "absent"`（并声明其余组合形态错）。
- **m4 · `finish`/`progress` 的树来源措辞互斥**（§2.2 #1 vs §2.3）：#1 说 `resolve_review_trees` 由 `finish`/`progress` 共用，§2.3 又说 finish 用 `scope.trees`、progress 用报告 trees。按优先级 ② 声明会压过 ③ prior，等于允许 solution 声明替换已封口报告树。建议写明：`finish`/`progress` 有 v2 报告时一律用报告 `trees`，`resolve_review_trees` 仅作「无报告或报告缺 trees（v1）」的回退；§2.3 finish 行「无报告回退 `resolve_review_trees(…, prior_scope=最新报告)`」自相矛盾（无报告却又取最新报告），改为「报告缺 trees 时以最新报告作 prior_scope」。
- **m5 · #118 过滤口径未点名**：RFC-05 §2.2 的做法是 `source_snapshot(exclude_prefixes=...)` + 内置 `.atlas/tasks/**`，而 r5 §2.3/§3 用「沿用 `artifact_paths` 的树映射排除」描述的是 #118 合入后的状态（当前 `.atlas/tasks/**` 仍会进 `implementation_files`）。建议点名 RFC-05 §2.2 与 `exclude_prefixes` helper，并把证伪 ⑨ 标为「先合 #118」前提，避免两批各自造一套过滤层（即第三次口径）。
- **m6 · `resolve_review_trees` 的模块归属与纯标准库自述**：该 helper 放在 `_support/review_scope_core.py` 且要经 `_support/solution.py:3627 load_manifest_lenient`（`SolutionError:74`、`_is_git:798`）读清单，与模块 docstring「纯标准库」不符（虽已引 `win_compat`，非硬门）。`solution.py` 体量 4000+ 行且内部另有延迟导入，建议在 `review_scope_core` 内局部/懒导入，避免反向依赖成环与冷启动成本。
- **m7 · 证伪 ⑥ 措辞可误读**（§2.5 ⑥）：「index 报告下 HEAD 同路径内容换届 H1→H2（暂存删除前后可判）⇒ 必报漂移」易被读成按暂存时序判；实际判据是「与记录 `base_sha256`（审时 HEAD）比当前 HEAD 同路径内容」。建议改为「审时 base 与当前 HEAD 内容换届 ⇒ 漂移（提交删除前后均可判）」，并保留「仅 index 报告做跨时间删除漂移」。

## 建议（处置）

1. **可落刀，先顺手收 m1/m3（改字/改锚点）与 m2/m4（各补一句三态与树来源规则）**：这四项成本极低，且能避免落刀轮按错锚点改代码、或把「从未存在」误诊成「对象缺失」。
2. **落刀顺序按 r5 既定协调执行**：先合 issue #118（RFC-05）或同批合流，`_support/bug_backflow.py` 逐树枚举直接复用 RFC-05 的 `exclude_prefixes` 口径（不另造过滤层），合流后双跑 #118 回归用例 + 本批全量；把 m5 的点名补进 §2.3/§3 与证伪 ⑨ 前提。
3. **测试与三层同步按 §3 执行**：新文件 `tests/test_multi_repo_review_scope.py` 入 `tests/platform_skips.json` 分区、四轨夹具/基线按实时 `--collect-only` 重录、`shared/gates.md` 用例数与 `docs/map/*` 锚同批；改测试后按 `ATLAS_TEST_ENV=macos` 全量（否则 `check_live_collect` 盲区重现 2026-12-20 的坑）。
4. **保留不动**：维护者三项拍板；单源 `resolve_review_trees`（显式 `[.]∪explicit` ＞ 声明 ＞ prior 回退 ＞ `.`，声明压过快照、不做 `.gitmodules` 发现）；`manifest_digest` 单一规范 JSON + 黄金向量；v1 分支逐字保留与 `entry_for(schema_version)` 分派；`tree_excluded_prefixes` 树内相对只剔严格后代；`pin_trees` 候选前一次与消费侧 `pin_refs=False`；`-C` 禁用的白名单三模板与 P1 零 126 断言；删除四态与 `missing` 集；证伪 ③a/③b；M365–M386 与 D156/QUEUE 行。

## 总体判断

**通过（可落刀；附 7 项非阻塞 Minor，落刀时顺手修）。** r4 双评的 C1/M1/M2 已被实质闭合——`review_round` 的生成、摘要、复算链可复现，删除四态覆盖已提交删除与路径复活，证伪 ③ 按输入面拆分——未引入新的阻塞性矛盾；残余仅为锚点偏差、规则歧义与 #118 口径命名，均不改变实现方向或契约语义。
