# REVIEW-20261223-04-a-r3 · RFC-20261223-04 r3 复核（A 路）

> 轮次 r3 · scope_mode: `proposal` · 审查者 A 路（只读，fresh context，未改任何文件） · 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（251 行） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交的「第一块：单仓删除路径解析」修复与新增测试
> 仓根：`/Users/sunwenzhe/Desktop/atlas`。下列 `path:line` 均相对此根。

## 独立复述

**（A）方案提议做什么。** r3 在维护者三项 2026-12-23 拍板下（全链多树、新报告一律 scope 契约 v2、树集合只来自显式 `--tree <root>` 或 `atlas.solution.yaml` 的 `members[].path`，不做 `.gitmodules` 自动发现），把 v4 内容封口从「清单根单索引」扩展为逐树模型：`scope-manifest.json` 增加 `trees[]`（每树钉住 40 位 `base`/`head` commit OID 与统一 `hash_source`），`files[]` 每项带 `tree`，删除条目追加删除基线锚 `base_sha256`，摘要按 v1/v2 分派（并声称以 `manifest_digest(trees, files)` 单源）；`load_manifest` v2 强制自检摘要、`verify_manifest` 做四字段 diff，复制报告 `review_scope` 也升 `schema_version: 2` 且带 `trees`。树集合校验分为纯结构层（供 `review_policy`）与现场层（`show-toplevel` 等值、拒绝 symlink 逃逸、`manifest["root"]` 与实参 root 一致性）；消费侧 `atlas_review`、`review_scope.py`、`cli_review_convert`、`validate_review_report`、`atlas_workflow verify`、`workflow_finish`、`workflow_progress`、`review_closure`、`bug_backflow` 全部按报告树/解析树对齐，`executor=cli` 且多树启动前 exit 2。明确不做：清单根外路径、成员仓目录整体消失、gitlink 本体封口、submodule 自动发现、存量 v1 回写、solution 根开放 `workflow plan/run`、不改 E2E/impact 语义。

**（B）按文档现有系统如何工作。** 现行封口内核是单根单树：`_support/review_scope_core.py:66-105` 只跑当前根 `git status`，`:108-159` 只跑当前根 `git show`，`:174-194` 的 manifest 只有一组 `root/base/head/hash_source`，`:162-172` 的 `scope_digest` 只哈希 `path+sha256+hash_mode`，`:217-233` 的 `verify_manifest` 只比 `sha256` 且不自检 manifest 摘要。消费链同构：`scripts/atlas_review.py:345-368,484-579,895-928` 只枚举当前仓暂存/候选/继承，`scripts/atlas_workflow.py:1260-1282,1337-1360,1799-1826` 的 verify 前置与下传无 `--tree`，`_support/workflow_finish.py:138-227` 的 `_scope_matches` 只取根仓 `staged_files(root)`、`:691-707,710` 把根内嵌套仓目录当未跟踪脏面，`_support/workflow_progress.py:134-233,287-292,341-400`、`_support/change_set.py:55-106,176-204,266-279`、`scripts/review_closure.py:71-78,388-447` 全部按根仓枚举；`_support/bug_backflow.py:862-903` 用报告 `review_scope.files[].path` 与 `implementation_files` 对账。工作树已先修单仓删除路径（`--no-renames`、保留非 `??` 状态、`entry_for(base)`、`_inherit_prior_scope` 传 `status_map`、只读包装器白名单同步），本 RFC 在其上叠加多树与删除锚。`shared/solution.md:24,133` 声明成员目录 untracked 且不改变根仓 `git status`，Phase 2 的 baseline/freshness 仍未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| `HEAD = ae9f6ed`、RFC 251 行、工作树含第一块修复与测试（未提交） | ✅ | `git status` 17 改 + 4 未跟踪评审稿；`test_review_scope.py`=13、`test_atlas_review.py`=40 |
| `_support/review_scope_core.py` 锚 `:40-55 / :66-105 / :108-159 / :162-172 / :174-194 / :197-214 / :217-233` | ✅ | 逐一定位；`entry_for` 的 `base` 探测在 `:126-134` |
| `scripts/atlas_review.py` 锚 `:895-928 / :345-368 / :484-497 / :534-579 / :604 / :540 / :582` | ✅ | `_latest_prior_entries:540`、`_inherit_prior_scope:549`、`_incremental_breakdown:582`、`_write_worktree_staleness:604` |
| `scripts/atlas_workflow.py` 锚 `:1260-1282 / :1337-1360 / :1799-1826` | ✅ | 实为 `cmd_verify:1337`、`_has_staged_changes:1799`、`_worktree_drift:1808`、`_staged_files` 约 `:1825`（区间覆盖到 1826，勉强） |
| `_support/workflow_finish.py` 锚 `:138-227 / :691-707 / :710` | ✅ | `_scope_matches:138`、`_worktree_dirty_paths:691`、`check_structure_freshness:710` |
| `_support/change_set.py` 锚 `:67-96 / :99-106 / :176-204 / :266-279` | ✅ | 与工作树现值一致（已含第一块 `--no-renames` 改动） |
| `_support/workflow_progress.py` 锚 `:134-233 / :225-232 / :292 / :385-391` | ✅ | `:292` 是 `_get_staged` 内 `staged_files(root)` 调用行；`_scope_drift` 删除/缺失分支在 `:172-213` |
| `scripts/review_closure.py` 锚 `:71-78 / :388-447` | ✅ | `current_scope_hash:71`；未暂存集合与 `latest_git_scope` 在 `:391-447` |
| `_support/bug_backflow.py:862-903` 用 `review_scope.files[].path` 对账 | ✅ | `:893-900` 确以 `scope["files"]` 的 `path` 集合比 `implementation_files` |
| `review_policy` 纯函数（仅 `hashlib`/`re`），`:394-448` `validate_v4_report_fields` | ✅ | 全文件无内部 import；但 r3 要求它调 `validate_scope_trees_shape` / `manifest_digest`（见 Minor m4） |
| `_support/solution.py::load_manifest_lenient`（`:3627`）与 `_is_git`（`:798`） | ✅ | `load_manifest_lenient` 明确跳过 `validate_manifest`，返回 `members[].path` 可用 |
| `shared/independent-review.md:74`、`:196-207`、`:262`；`shared/gates.md` 54/55/58/59；`shared/solution.md:24,133` | ✅ | 行号与内容吻合（gates 54=`validate_review_report`、55=`review_scope.py`、58=`atlas_review` 派工、59=增量继承） |
| `scope_digest` 调用点（规则 6 列 6 处） | ✅ | 实为 6 处：`review_scope_core.py:193`、`:310`、`cli_review_convert.py:326`、`change_set.py:274`、`workflow_progress.py:230`、`tests/test_workflow_progress.py:362`；均列全（但见 Major M-3 的双 digest 歧义） |
| 当前最大变异编号 M364、M365–M380 不撞号 | ✅ | 实扫最大 M364（`tests/test_solution_requirement_create.py:408`） |
| 只读 git 白名单现状与 §2.2 第 5 条要求 | ⚠ | `tests/test_guarded_continuation.py:404-415` 的 `_WRAPPER_TPL` 无 `--raw`；`_p2.py:417-426` 只有 `--raw ... --abbrev=40/64`（6 参数），**无** 5 参数 `diff --cached --raw --no-renames -z`；且 `_freeze_p1_git` 的 Windows 内嵌 Python 分支 `:618-628` 同样硬编码白名单，§2.4 只写「同步两处测试模板」，需明确含该分支 |
| 修前红证可复算 | ✅ | 按 `entry_for` `:146-156` 路径，当前代码必抛 `index 中文件不存在：web/src/a.ts`（只读约束未另建仓复跑） |
| `shared/closeout.md:154` 手工 `review_scope.py manifest` 是**范围/分支模式**（步骤 2/3 是 `--from main --to <分支>`） | ❌ | §3 给的「完整命令」`--hash-source index --base HEAD --head INDEX` 是 **staged** 口径；该步实际对应 `--hash-source worktree --base main --head <分支>`（与 `atlas_review` 范围模式 `hash_source="worktree"` 一致）。按现文改会把 closeout 手工步骤改错（Minor m1） |
| `_validate_finish_gates`/`preflight_finish` 调 `check_structure_freshness(root)`（`:1069`）无 trees 入参 | ⚠ | §2.3/§3 只说 `finish_task` 从报告传 trees、`check_structure_freshness(root, trees=None)`，未写 `_validate_finish_gates` / `preflight_finish` 的参数穿透；`--force`/无报告路径 trees=None 时 `?? web/` 仍会被判脏（Minor m5） |
| `prior_round_scopes` 返回形状（v1 列写「增加值键但裁出 `sha256` 兼容旧调用」） | ⚠ | 与 v2 列「返回 `{path: {"sha256","base_sha256","tree"}}`」自相矛盾；现有 2 个调用点（`atlas_review.py:543`、`cli_review_convert.py:318`）都按字符串用（Minor m6） |
| 冻结后扫描（`UNREGISTERED_RE`/`GATE_RE`）与未来措辞 | ✅ | 实扫 0 命中（r2-A m6 / r2-B m9 已消） |
| D156 留出三态 + QUEUE 观察行五要素（owner/固定期限/升室/出室/车道） | ✅ | 三态「单案修复（无留出集）」+ 2027-01-31 固定期限 + 【慢车道：契约/门禁面】齐；r1-B M7(2) 的「无可行留出集」本评审亦认可 |
| 维护者三项拍板是否被尊重 | ✅/⚠ | 三项主口径均落字；仅 ③「只认显式指定」多了一条「prior 报告快照回退」（§2.2 #1 ③），见 Minor m10 |

## r2 意见处置核验

| r2 编号 | r3 是否处置 | 备注 |
|---|---|---|
| r2-A C1（删除锚 current 侧未定/与规则 2 冲突） | ⚠ 部分 | §2.3 progress/closure 已把 current 侧写死为「当前 HEAD 提交 blob」，不再违反「消费侧不重解 ref」；但「不可读 ⇒ 漂移」引入新的必然误报（见 Critical C-1） |
| r2-A C2（verify 树解析优先级高于声明、不保证下传） | ⚠ 部分 | 单源 `resolve_review_trees` + 「声明压过历史快照」+ 序列化下传已写；但只传「非根树集」使 `--tree .` 回退在 verify 路径失效（见 Major M-1） |
| r2-A M1 / r2-B M5（report files 绑定、manifest 侧树根安全） | ✅ | 规则 7/9：`load_manifest(path, root=)` 自检 + `verify_manifest` 现场校验 + validator `report.files==manifest.files`、`manifest_digest(report.trees, report.files)==report.sha256`；M375/M379 |
| r2-A M2 / r2-B M2（v1→v2 跨轮继承语义） | ✅ | §2.4 写死 v1 删除条不继承必须重审、非删除按 `tree=="."`+sha；`prior_round_scopes` 返回值结构另有歧义（Minor m6） |
| r2-A m1–m8（锚点/调用点/规则 2 例外/trees 接口/缺省 base/措辞/门册 54/触发面） | ✅ | 锚点大体校正到现值；规则 2 例外句、pin_refs 接口、worktree 删删除指引、`gates.md` 行 54 已补；closeout 命令新引入错位（Minor m1） |
| r2-B C1（verify 树来源与透传） | ✅/⚠ | 同 r2-A C2：主路径「带 `--tree` 或首份报告多树后不带 `--tree` 复跑」已闭；「只传非根」残留 M-1 |
| r2-B C2（根树嵌套仓 `?? web/` 污染） | ✅ | `tree_excluded_prefixes` 覆盖 status/staged/scope_paths/worktree_staleness/freshness/`_scope_matches`；嵌套树根的祖先/后代语义缺陷见 Major M-5 |
| r2-B M1（`pin_refs` 消费侧语义） | ✅/⚠ | 规则 8 补了 `pin_refs` 与消费侧一律 False；但 §2.3 `atlas_review` 生成侧写「`pin_trees` + `build_manifest(..., pin_refs=True)`」自相矛盾/可能双 pin（Major M-4） |
| r2-B M3（progress `--raw` 与白名单冲突） | ✅ | 明确新增模板 + 未含模板退回路径级 + 同步两测试；需补 Windows 内嵌 wrapper 分支（Minor m13） |
| r2-B M4（`review_policy` 纯度） | ✅ | 拆纯结构层 `validate_scope_trees_shape` / 现场层 `validate_scope_trees`；落地路径仍须说明（Minor m4） |
| r2-B M5（manifest 侧树根安全） | ✅ | 规则 7 `verify_manifest` 相对实参 root 解析 + `manifest["root"]` 一致性 |
| r2-B M6（solution 根默认回归） | ⚠ 部分 | 成员缺席跳过 WARN + cli 多树 exit 2 + `--tree .` 出路 + 升级须知已写；但与 §2.2 第 2/7 条和 §2.7 自相矛盾，且范围模式 `--from/--to` 默认回归漏披露（Major M-2、M-6） |
| r2-B M7（progress 残留 root-only） | ✅ | `_get_staged`/展示格/产物前缀/`task_next_action` 不传根仓 staged 均入文；无报告时展示格回退未定义（Minor m8） |
| r2-B M8（证伪条件 ① 与规则 10 矛盾） | ✅ | 改为 post-fix 以 `trees=[...]` 断言，与 `trees=None` 旧行为不冲突 |
| r2-B m1–m11（调用点/交叉引用/pin 分流/commit 删除/摘要绑 trees/位置/未来措辞/Tier A/统一 hash_source/变异缺口） | ✅/⚠ | 基本落点齐；m1 的 `scope_digest` 调用点齐但新增双 v2 摘要（Major M-3）；m5 绑 `trees` via `manifest_digest` 已写但 `scope_digest(...,2)` 未被删；m10 统一 `hash_source` 已写（规则 1 末句） |

## Critical

### C-1 · 删除条目 current 侧「`show HEAD:<tree_rel>` 不可读 ⇒ 漂移」会在已提交删除/范围删除上必然误报，破坏主删除流程

- **定位**：RFC §2.3 `workflow_progress` 行（`:143`「删除条目 current 侧基线 = 该树当前 `HEAD` 提交的 blob（`show HEAD:<tree_rel>`…不可读/不等 ⇒ 漂移…）；`base` 钉值只作 prior 记录侧」）；§2.3 `review_closure` 行（`:144` 同口径「不等/不可读 ⇒ 漂移」）；§2.5 `expected_if_false` ③（`:167`）。现状对应 `_support/workflow_progress.py:155-213`、`scripts/review_closure.py:391-447`。
- **现象与场景**：
  1. **范围审查（`atlas review --from main --to feat`，`hash_source=worktree`）删除文件**：报告 `trees[].base=main 的 OID`、`base_sha256` 记为删除内容；但 `feat` 提交已删除该路径，之后 `show HEAD:<rel>` 在分支 tip 直接失败。按文字「不可读 ⇒ 漂移」，`progress` 永远不再导 `finish`，`review_closure` 对每一轮 prior 删除条目都发 `scope_drift` WARN（旧 v1 口径是 `absent == absent` 不报）。这恰是 §1.1 和 issue #117 的核心形态「多仓同时退役旧功能：删除路径」。
  2. **暂存删除被提交后**（`atlas review --staged` 审完，期间用户提交该删除）：`HEAD` 不再含树内路径，`show HEAD:<rel>` 失败；按现文同样误报漂移并一直要求重审。
  3. 只有「暂存删除仍待提交且 HEAD 内 blob 被换成另一内容」这一情形才是 `expected_if_false` ③ 想抓的；该情形 `show HEAD:<rel>` **成功**且内容不等。
- **影响**：主链路出现确定性假阳性：范围审查的删除条目在 `review_closure` 恒告警、`progress` 恒不导 `finish`；测试若只覆盖「HEAD 有该路径且内容被换」会漏掉该路径，而真实使用里范围删除最常是已提交删除（`feat` 分支内）。属于新增判据自身的逻辑错误，不是措辞问题。
- **修改建议**（写死到 §2.3 两行 + §2.1 规则 5 注释）：
  1. 删除条目 current 侧基线分三态：`show HEAD:<tree_rel>` 成功 → 与 prior `base_sha256` 比（不等 ⇒ 漂移，带 `prior_base_sha256`/`current_base_sha256`）；失败 **且** 当前该路径在对应 hash_source 视角下缺失（worktree 缺文件 / index 缺索引）→ 视为「该删除已在 HEAD 中生效（或 worktree 无此路径）」，current 侧无基线，仅按 `sha256` 比较（`absent==absent` ⇒ 不漂移）；失败且无法区分（如浅克隆/对象缺失但路径本应在）→ 才 `ScopeError`/漂移并点名 `tree/rel/base OID`。
  2. closure 的 latest 覆盖判定同样按此三态，不能仅因 `HEAD:<rel>` 不可读就判 prior 漂移。
  3. 补用例与变异钉：① `atlas review --from main --to feat`（`feat` 已删 `src/old.ts`）→ `progress` 导 `finish`、r2 `review_closure` 无 `scope_drift`；② 暂存删除审后提交 → `progress`/closure 不报漂移；③ 仅当 `HEAD` 仍有该路径且 blob 内容与 prior `base_sha256` 不同才报漂移（M368 扩为此三态对照）。

## Major

### M-1 · `verify` 只下传「非根树集」：显式 `--tree .`（solution/cli 逃生口）在下游被重新解析回多树，逃生出路失效

- **定位**：RFC §2.3 `atlas_workflow` 行（`:140`「把**解析后的完整非根树集**序列化为 `--tree <root>` 逐项传给 `build_verify_review_cmd`」）；§2.2 第 1/3 条（`:120,125` 显式 `--tree .` 覆盖其余来源、`executor=cli` 多树文案点名 `--tree .`）；§2.4（`:157`）；对照 `scripts/atlas_workflow.py:1260-1282`。
- **现象与场景**：solution 根（含 `atlas.solution.yaml` 成员 `web`，`executor=cli`）用户按出路上 `verify --tree .`：`resolve_review_trees` 得 `[.]`，**非根树集为空** → `build_verify_review_cmd` 不追加任何 `--tree` → 子进程 `atlas_review.py` 收到空显式、按 §2.2 第 1 条命中「② solution 声明」→ 解析 `[".","web"]` → `executor=cli` 且树 >1 启动前 exit 2。即使非 cli：verify 的 `_has_staged_changes`/`_worktree_drift` 按 `[.]` 预检，review 按 `[".","web"]` 封口，同一命令前后树集分叉。普通清单仓同理：首份报告 tree 为 `[".","web"]` 后，若本次显式 `--tree .`，verify 传空 → review 命中「③ prior 快照回退」→ 又回到多树。
- **影响**：r2-B C1/r2-A C2 要求解决的下传问题只对「解析结果含非根树」成立；`[.]` 这一专门用于逃生与单树回退的解析结果在下游反转，clau 的 `--tree .` 出路被自己打破，`verify --tree .` 与 `atlas review --tree .` 语义不一致。
- **修改建议**：`build_verify_review_cmd` 一律逐项传**解析结果全集**（含 `--tree .`，即输出 `--tree .` 或 `--tree . --tree web`），或者增加一个等价的显式树集参数，使 `atlas review` 的「显式来源」与 verify 的解析结果严格同集；补两条用例与变异钉（M372 扩展）：① solution 根 `executor=cli` 下 `verify --tree .` 不得 exit 2 且 review 只封根树；② 首份 `[".","web"]` 报告后 `verify --tree .` 不得回捞 `web`。

### M-2 · solution 成员缺席/非 git 的处理在 §2.2 第 2/3/7 条之间自相矛盾，「被跳过成员下路径 ⇒ exit 2」的落地位置也未写

- **定位**：RFC §2.2 第 2 条（`:123`「空成员目录、未初始化 submodule 目录全部 exit 2 点名」）vs 第 3 条（`:125`「不存在的成员目录 / 非 git 仓成员树跳过并 WARN（fresh clone 合法；不 exit 2）；若被审路径/覆盖路径落在这样的跳过成员下 ⇒ exit 2」）vs 第 7 条（`:129`「成员仓目录本身不存在（整个成员目录被删，无仓可读）→ exit 2 指引」）与 §2.7（`:178-179`「不支持…成员仓目录本身消失…若 issue 指的是整个成员仓目录被移除…exit 2 指引」）。
- **现象与场景**：同一输入（solution 声明 `web` 但 `web/` 不存在或为空目录）：
  - 第 2 条现场层：`git -C web rev-parse --show-toplevel` 失败 → exit 2；
  - 第 3 条 solution 解析：跳过并 WARN；
  - 第 7 条/§2.7：整个成员目录被删 → exit 2（而 fresh clone 也是目录不存在，二者在 git 视角不可区分）。
  另外，`resolve_review_trees(..., paths=)` 有 `paths` 入参用于「被审路径落在跳过成员下 ⇒ exit 2 点名」，但 `atlas review` 的树解析发生在读取 `cli.json`/`--reviewed-files`/任务卡 paths 之前（`scripts/atlas_review.py:895-928` 的 step 4 才知道 reviewed 集），正文没有写谁在什么时候把被审/覆盖路径交给这个 helper；`build_manifest`/step 4 遇 `web/...` 只会落到根树报 `index 中文件不存在`，不是承诺的「点名路径与成员」。
- **影响**：实现者必在两种相反行为中选一个：按第 2/7 条，fresh clone 的 solution 根 `atlas review` 直接 exit 2（r2-B M6 的修复回归）；按第 3 条，被删成员的 solution 根静默 WARN 后把 `web` 排除出封口面（§2.7 对 issue #117 的「exit 2 指引」口径不成立）。同时「被审路径落在跳过成员下」的保护无落点。
- **修改建议**：把判据收敛为一条并统一 §2.2 第 2/3/7 条与 §2.7：① 仅当树来自「当前 `atlas.solution.yaml` 声明」且目录不存在/非 git 根、且（该成员没有任何被审/覆盖路径：reviewed 集、coverage、任务卡 paths、prior 树）→ 跳过 + WARN；② 其余（显式 `--tree`、prior 报告 trees、被审/覆盖路径落在该成员下、或该成员曾被 prior 轮用为树）→ exit 2 点名 `tree/root` 与模式；③ 写明 `paths` 检查落点：`resolve_review_trees` 在 `atlas_review` 读 `cli.json`/`--reviewed-files` 之后、step 4 之前复跑一次带 paths（或 step 4 持跳过成员集合再校验），`verify`/`finish` 以任务卡 paths + scope 路径传入；④ 补「fresh clone 成员缺席 review 跳过 WARN 但覆盖路径 ⇒ exit 2」与「成员整体被删（显式/prior/覆盖路径）⇒ exit 2」两条用例与变异钉。

### M-3 · v2 摘要有两套互不等价的定义，且 `manifest_digest` 的字节编码未钉死

- **定位**：RFC §2.1 规则 6（`:105-108`）：`scope_digest(files, *, schema_version=1)` 给 v2 行 `tree\0path\0sha256\0hash_mode`（+`\0base_sha256`），同时又说「v2 manifest/report 的 `scope_sha256` = `manifest_digest(trees, files)`：排序后树行 `tree\0{root}\0{hash_source}\0{base}\0{head}` + 排序后 v2 文件行」；调用点归属 6 处均不用 `scope_digest(..., 2)`（progress 快速路径、converter、verify 全走 `manifest_digest`）；§3（`:186`）同时列 `scope_digest(files, *, schema_version=1)` 与 `manifest_digest`。`manifest_digest` 的排序键（树按 `root` 字典序？）、行分隔符、节间分隔（树行与文件行是否加标签/长度前缀防歧义）未写。
- **现象与场景**：`review_policy`（纯函数、`hashlib`+`re`）、`review_scope_core`、`workflow_progress` 三处实现者各按文字实现 `manifest_digest`：若有人按 `scope_digest(files, schema_version=2)` 算 v2 报告摘要，与 manifest 侧 `manifest_digest` 永不相等（每条 v2 报告在 `verify`/validator 必 FAIL）；若树行/文件行用简单 `\n` 拼接且无节标签或长度前缀，存在两行跨界拼接的歧义面（例如树行字段与文件行字段同以 `{tree}` 开头）。r1-A M6 / r2-A m2 要「单源」，r3 反而留下第二条 v2 摘要规则。
- **影响**：核心契约的规范化字节面无唯一实现，跨模块与跨版本校验随时假红；`scope_digest(..., 2)` 无消费者，是死规则却最容易被误用。
- **修改建议**：删掉 `scope_digest` 的 v2 分支（只留 v1 行为，参数签名可保留但传 2 直接 `ScopeError`/不实现），v2 只保留 `manifest_digest(trees, files)` 一个函数；把编码写死为可落地的字节串（推荐 `json.dumps({"trees": sorted_by_root_normalized, "files": sorted_by_path_normalized}, sort_keys=True, separators=(",", ":"), ensure_ascii=True)` 的 sha256，或明确 `\n` 分节 + 字段排除清单）；给出一个黄金向量（trees+files 固定夹具的 64-hex）同时钉在 `test_review_scope.py` 与 `test_review_report.py`。

### M-4 · 生成侧 `pin_trees` + `build_manifest(..., pin_refs=True)` 双钉矛盾；`_inherit_prior_scope` 的当前锚基准未跟同一钉住树

- **定位**：RFC §2.3 `atlas_review` 行（`:136`「step 4 `pin_trees` + `build_manifest(trees=..., pin_refs=True)` 写 v2」）vs §2.1 规则 8（`:112`「`pin_refs=True` 时先 `pin_trees` 产钉住 trees 再逐树取内容；`pin_refs=False` 时直接消费已钉 trees（不 `rev-parse`）」）；§2.3 `atlas_review` 行只写 `_inherit_prior_scope` 逐树 + `anchor_compatible`，未说它用哪一版钉住的 base 算当前条目的 `base_sha256`（现状 `scripts/atlas_review.py:567-579` 调 `entry_for(root, path, status_map, hash_source=..., head=...)`，无 `base`）。
- **现象与场景**：step 4 既自己调 `pin_trees`，又把结果传 `build_manifest(pin_refs=True)`；按规则 8 后者会再次解析 `base_ref/head_ref`（`HEAD`/`INDEX`/分支名），在两次调用间发生并发提交或 ref 变动时，继承比对的当前 `base_sha256` 与 manifest 落盘的 `trees[].base` 来自不同拍；若实现者按规则 8 把已钉 trees 传给 `pin_refs=True`，还会因已钉 trees 无 `*_ref` 字段或再解析产生报错。删除条目继承比较依赖当前条目 `base_sha256`（v2），`entry_for` 必须收到同一 pinned `base` 才拿得到 `base_sha256`，正文未把这一链路写死。
- **影响**：继承判定与 manifest 基线可能不同源（并发 ref 变动下假继承/假拒），或实现者直接取 `pin_refs=True` 导致删除路径 `entry_for` 无 base 而 `ScopeError`；这是 r2-B M1（Major）的同类残留。
- **修改建议**：把生成侧写死为唯一序列：① `trees = pin_trees(root, specs)` 一次；② `_inherit_prior_scope(..., trees=trees)` 逐树用同一 `trees[i].base` 调 `entry_for(..., base=tree.base)` 得 `base_sha256`；③ `build_manifest(root, reviewed∪inherited, trees=trees, pin_refs=False)`；并在规则 8 明确 `pin_refs=True` 只接受声明 specs、`pin_refs=False` 只接受含 `base/head` 的钉住 trees，拒绝混用；补「并发/HEAD 变动时继承与 manifest 同 base」用例（或至少单测 `pin_trees` 只调一次）。

### M-5 · `tree_excluded_prefixes` 的「其他声明树根」未限定祖先/后代坐标：嵌套树（成员仓内 submodule）会被祖先树根吞掉全部文件

- **定位**：RFC §2.2 第 6 条（`:128`「对每个树枚举时，剔除「路径 == 其他声明树根」或「位于其他声明树根下」的条目（`web` 与 `web/` 形态都抑制）」）与第 5 条（`:127`「已 init 的 submodule 工作树可经显式 `--tree sub` 绑为树…其内部文件正常封口」）、§2.3 `change_set` 行（`:141`「逐树映射 root-relative」）。
- **现象与场景**：`trees = [".", "web", "web/sub"]`（普通清单仓 + 成员 `web` 内的已 init submodule `sub`）：对 `web/sub` 树枚举其文件（root-relative 为 `web/sub/src/x.ts`），「其他声明树根」集合含 `web` → `path.startswith("web/")` 成立 → 该树全部文件被剔除，`web/sub` 等于空树；同时若直接以各树自身相对路径比较，`web/sub` 的 `src/x.ts` 不含 `web/` 前缀，则无法剔除 `web` 树内的 `sub/...`（该剔的没剔）。相反，对 `web` 树也须剔除 `sub`（后代）但不得剔除祖先 `web` 自己的文件。根 `.` 被当作前缀（`.` 或 `./`）时也可能误伤隐藏文件。
- **影响**：合法支持的「已 init submodule 作为树」在嵌套于成员仓时无法封口或把嵌套树内容漏出（fail-closed 变 fail-open：`web` 树把 `sub` 文件当自身文件计、或 `web/sub` 树无文件却不报错）。
- **修改建议**：在 helper 定义写死坐标系：对树 `T`，仅剔除「严格位于 `T` 内部的其他声明树根 `R`」在 `T` 内的相对前缀（即 `R` 以 `T_root + "/"` 开头，切掉 `T_root` 后作为前缀），不得把 `T` 的祖先树根（含 `.`）当排除面；在每个树自己的相对路径空间比较，再映射 root-relative；补 `trees=[".","web","web/sub"]` 的 `status_entries`/`staged`/`scope_paths` 用例（`web/sub` 文件被封、`web` 树不含 `web/sub` 文件、`web` 自身文件不被 `.` 祖先误剔）。

### M-6 · solution 根的 `atlas review --from/--to` 默认多树回归未披露：同名 ref 须在全部成员仓可解析，否则 exit 2

- **定位**：RFC §2.2 第 4 条（`:126`「范围 refs：每棵树各自解析 `--from`/`--to`…失败点名 `tree/ref` exit 2」）；§2.4「solution 契约与默认行为（升级须知）」（`:157` 只列「成员缺席跳过 WARN」与「`executor=cli` 多树 exit 2」两类）；§2.7（`:178-179` 仍宣称 solution 根走 `atlas review` + 转换/校验/闭环）。
- **现象与场景**：既有 solution 根（`atlas.solution.yaml` 有 `web`/`api`，成员各自是独立仓）上跑 `atlas review --from main --to feature-x`（closeout 步骤 2–4 的常规范围审查）：默认树解析=声明多树；`main`/`feature-x` 在根仓与成员仓各自不一定同名/存在（成员锁在具体 commit，通常没有与根同名分支）→ 任一树 `rev-parse --verify <ref>^{commit}` 失败即 exit 2。旧行为（r2 之前）只解析根仓 ref 可正常出报告；升级后默认命令在 solution 根直接红。
- **影响**：r2-B M6 的升级回归只披露了 2 类，页面还宣称 solution 根范围审查跑得通；真实 solution 根（成员没有同名分支）上 `atlas review --from main --to <分支>` 升级即断，唯一出路 `--tree .` 未在 §2.4/§2.7 写明，也未列入升级须知。
- **修改建议**：把该行为写进 §2.4 升级须知与 §2.7 边界：多树范围模式要求同一 `--from/--to` 在每个声明树可解析（工具不支持 per-tree ref 对；失败 exit 2 点名 `tree/ref`），solution 根范围的单树出路=`--tree .`；在 §1.2/§4.5 补一条「solution 根范围审查不带 `--tree` 且成员缺同名分支 ⇒ exit 2；`--tree .` 回到旧行为」的预期与用例/变异钉。

## Minor

- **m1 · `shared/closeout.md:154`（范围模式步骤）的示例命令用了 staged 口径**：§3（`:198`）写「完整命令（`--hash-source index --base HEAD --head INDEX --tree ...`）」，但该步属于 `--from main --to <分支>` 范围审查，`atlas_review` 范围模式是 `hash_source="worktree"`、`base=ref_from`/`head=ref_to`（`scripts/atlas_review.py:915-918`）。请分模式给两条：范围步骤 `--hash-source worktree --base main --head <分支> --tree …`；staged 场景（如任务步骤）`--hash-source index --base HEAD --head INDEX --tree …`，并说明 `--base`/`--head` 的钉 OID 含义。
- **m2 · `current_scope_anchor(root, rel, *, tree_root, hash_source, mode)` 的 `rel` 坐标与删树映射未定义**：是 root-relative 还是 tree-relative、`tree_root` 由 `files[].tree` 传入后如何切前缀、`mode` 取值词表（`worktree`/`index`/`commit`？）未写死；与 §2.4 保留的 `current_scope_hash` 改名/保留关系也需一句（`:149` 写 `current_scope_hash`，`:144`/§3 写 `current_scope_anchor`）。建议统一签名注释与调用点。
- **m3 · closure 行把「继承/重审」语义混进 observer**：`:144`「v1 prior 删除条无锚 ⇒ 不可继承/视为需重审」——closure 是跨轮观察面，不产继承也不强制重审。请写清：v1 prior 删除条在 closure 仅按 `sha256` 比较（`absent==absent` 不告警），「必须重审」归 `cli_review_convert`/`atlas_review` 继承核验；并补一个 v1 prior 删除 + r2 的 closure 回归用例。
- **m4 · `review_policy` 获得 `manifest_digest` / `validate_scope_trees_shape` 的导入方与纯度**：当前 `review_policy` 无任何内部 import（`_support/review_policy.py:11-12` 仅 `hashlib`/`re`），在测试中按 top-level `import review_policy` 调用（`tests/test_review_report.py:502-506`），由 `siblings.load_module` 或脚本注入路径。请指定纯辅助模块（建议把 `manifest_digest`/shape 校验放仅依赖 `hashlib`/`re` 的无副作用模块，或明确 `from _support import review_scope_core` 且接受其导入 `win_compat`），并加「`review_policy` 可独立 import 且 `validate_v4_report_fields` 对 v2 自检」用例，避免两套 digest 实现。
- **m5 · `check_structure_freshness` 调用链穿透缺口**：`_validate_finish_gates`（`_support/workflow_finish.py:1069`）与 `preflight_finish` 调 `check_structure_freshness(root)` 无 trees；无报告/`--force` 时 trees=None，根内未声明成员 `?? web/` 仍会判脏 FAIL。请把 trees 参数穿透到 `_validate_finish_gates`/预检（或在 `check_structure_freshness` 内用同一 `resolve_review_trees` 回退），并写明 trees 缺失时的语义（建议：无树信息时仍报脏，但文案指引 `--tree`/补报告）。
- **m6 · `prior_round_scopes` 返回形状自相矛盾**：§2.3 v2 列写返回 `{round: {path: {"sha256","base_sha256","tree"}}}`，v1 列却写「增加值键但裁出 `sha256` 兼容旧调用」。请二选一写死：改所有 2 个调用点（`scripts/atlas_review.py:543`、`scripts/cli_review_convert.py:318`）与测试读 dict；或保留 `prior_round_scopes` 返回 str 并新增 `prior_round_anchors`。同时明确 v1 条目的 `base_sha256=None` 与 `tree="."` 是否被写进 dict 键。
- **m7 · `change_set.excluded_prefixes` 未树化**：`:141` 只把 `scope_paths`/`worktree_staleness` 做成 trees 感知，但 `excluded_prefixes(root, unit)`（`_support/change_set.py:128-149`）仍只产根相对前缀（`.atlas/runs/`、`.atlas/tasks/<unit>/`、layout 的 `reviews_dir` 等）；成员树内的同名目录（如 `web/.atlas/runs/`、`web/product/reviews/`）未被排除。请写明排除面按树映射（`_review_artifact_prefixes(tree_root)` + 每树 `.atlas/runs/` 等）或显式声明「成员树不做这组排除」。
- **m8 · progress 无报告/树缺失时的展示格与回退未定义**：`:143` 只说「对 v2 报告按报告 trees 逐树并集（展示格 partial 与 finish 一致）」，但 `progress_snapshot`（`_support/workflow_progress.py:341-400`）在无 PASS 报告时仍用 `staged_files(root)`；v2 报告某树不可解析时 progress 是 WARN/退路径级还是 `scope_unavailable` 未写（closure 有写，progress 无）。请为三种状态补一句与对应断言。
- **m9 · validator 的 root 来源与 fresh clone 运营边界**：`validate_review_report --scope-manifest` 需把 `root` 传给 `load_manifest(..., root=)`/`validate_scope_trees`；当前 validator 用报告 `data["root"]`（不可信/可能为旧机器路径）。请写死「root 取报告 `root` 时同时校验其存在且为目录；不可用 ⇒ FAIL 指引」，并在 §2.4 加升级须知：**校验/复算 v2 多树报告要求成员工作树现场可达**（fresh clone 未 clone/init 成员 ⇒ validator 对旧 v2 报告 FAIL，非 v1 回归）。
- **m10 · prior 报告树回退（§2.2 #1 ③）与维护者拍板 ③ 的口径**：拍板 #3 写「只认显式指定 `--tree` 或 solution 成员」。请在正文一句话声明：③ 不是新的发现来源（不扫盘、不扫 `.gitmodules`），只用于「同一 unit 重复运行且无显式/无声明」时延续上轮已声明的树集合，且优先级低于声明；否则易被读成隐式发现。另建议在 fallback 树校验失败时给出区分文案（「上轮树已不可解析：补 `--tree` 或重声明」），避免与 fresh clone skip-WARN 混淆。
- **m11 · gitlink 检测机制与 `range_candidate` 过滤未写**：`:127` 说 `entry_for`/`build_manifest` 遇 gitlink 给明确指引，但未写靠什么判 mode 160000（`ls-files -s`/`diff --raw`），而 progress 白名单无 `ls-files`；另 `range_candidate` 的逐树枚举是否同样过滤 160000 gitlink 只在 §2.3 泛写「过滤 gitlink」，请把「模式感知 helper 同时服务 staged 与 range 候选」写死。
- **m12 · 变异钉与 T3 兼容回答缺项**：M365–M380 已覆盖多树/删除锚/篡改/继承/verify/树根/gitlink/validator/closure/转换器/优先级，但缺：① C-1 三态（已提交删除不误报）与范围删除不误报；② M-1 `verify --tree .` 全量树下传；③ M-2 跳过成员 vs 覆盖路径 exit 2；④ M-5 嵌套树排除；⑤ M-6 solution 根范围 refs。另 §2.4 未显式回答 TEMPLATE §2.3 T3「上一发布版装配的模板/生成物是否满足新前置」（建议一句：`validate_review_report --scope-manifest` 未新增必填参数，旧资产走 v1 分支满足；新报告消费需重跑 `install.py --update`）。
- **m13 · Windows 只读包装器分支未列入同步**：`tests/test_guarded_continuation.py:616-628` 的 `_freeze_p1_git` Python 分支以 `args == [...]` 硬编码白名单，§2.4（`:156`）/§3 只说同步两处测试模板；需把该分支与 `_P1_SHOW_LINE` 一起更新（或显式写明该测试在 Windows skip，故不阻塞）。

## 建议（处置）

1. **先修 C-1**：把「删除 current 侧」写死三态（HEAD blob 可读→比；不可读且路径当前缺失→按 sha 退化为 `absent==absent` 不漂移；仅对象/原理不可判→fail-closed 点名），同步改 `_scope_drift` 与 `current_scope_anchor` 及 §2.5 ③；补「已提交删除/范围删除不误报」三态用例与 M368 扩展。
2. **再修 Major M-1/M-2**：`verify` 下传解析树全集（含 `--tree .`）；solution 成员缺失/非 git 统一成一条判据（声明缺席且无覆盖/非 prior/非显式→跳过 WARN；否则 exit 2），写明 `paths` 检查在 step 4 前/内的落点，并同步 §2.2 第 2/7 条与 §2.7 的 issue #117 口径。
3. **收口核心契约 M-3/M-4/M-5**：删 `scope_digest` v2 分支，只留 `manifest_digest` 并钉死字节编码+黄金向量；生成侧改为 `pin_trees` 一次 + `build_manifest(..., pin_refs=False)`（继承用同一钉住 base）；`tree_excluded_prefixes` 用树内相对坐标、只剔除严格后代树根。
4. **补 M-6 与高危 Minor**：solution 根范围 refs 默认回归写入 §2.4/§2.7 与用例；`closeout.md` 分模式命令、`prior_round_scopes` 形状、`review_policy` 纯辅助导入、fresh clone 验报需成员现场、`worktree_staleness.trees` 形状校验、调用链 trees 穿透（`_validate_finish_gates:1069`）同批写死；更新 `test_guarded_continuation` Windows 分支。
5. **保留**：维护者三项拍板、单源 `resolve_review_trees` 优先级、`--show-toplevel` 等值、纯结构/现场两层校验、`valid_scope_trees` 相对实参 root、gitlink 过滤、白名单新增 `--raw` 模板与路径级回退、M365–M380 与三层测试/夹具/门册同步计划、D156 三态与 QUEUE 观察行——这些方向正确，无须返工。

## 总体判断

**不通过（需 r4 定向修订后复核；不重开维护者拍板与整体架构）**。r3 已实质处置 r2 两路绝大多数 Critical/Major（report files 绑定、v1→v2 继承、双 `pin_refs` 消费侧、progress 白名单与残留、manifest 侧树根安全、证伪 ① 矛盾等），方向与三项拍板一致且事实锚点大体准确；但它新写的「删除 current 侧不可读即漂移」在主删除流程（已提交/范围删除）上必然误报（C-1），且「verify 非根树集下传」、solution 成员缺席三条互斥、v2 双 digest/编码欠定、生成侧 pin 双钉与嵌套树排除五处 Major 使核心契约仍不能按现状落刀。
