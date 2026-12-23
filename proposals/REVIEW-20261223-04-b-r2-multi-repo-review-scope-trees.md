# REVIEW-20261223-04-b-r2 · RFC-20261223-04 r2 复核（B 路）

> 轮次 r2 · scope_mode：`proposal` · 审查者 tech-proposal-reviewer（B 路，只读，fresh context）
> 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（r2 草案，244 行）
> 事实基线：`HEAD = ae9f6ed`；工作树含未提交的「第一块：单仓删除路径解析」修复与新增测试 + r1 评审两份文件

## 独立复述

**（A）方案提议做什么。** 把 v4 内容封口从「单仓单索引」升级为 scope 契约 v2：`scope-manifest.json` 增加 `trees[]`（清单根下若干受审 git 树，每树绑定 `hash_source`、钉住的 40 位 `base` commit OID 与 `head`），`files[]` 带 `tree`，删除条目追加基线树 blob 摘要 `base_sha256`，`scope_digest` 显式按版本分派（v2 行含 `tree` 与 `base_sha256`）。树集合只来自声明：`--tree <root>` 或 `atlas.solution.yaml` 的 `members[].path`，加清单根 `.`；**不做 `.gitmodules` 自动发现**，新报告一律 v2、v1 只读兼容。全链对齐 `atlas review`、`review_scope.py`、`cli_review_convert`、`validate_review_report`/`review_policy`、`workflow verify`、`workflow_finish`、`workflow_progress`、`review_closure`、`bug_backflow`；`executor=cli` 多树启动前 exit 2。明确不做：清单根外路径、成员目录整体消失、submodule gitlink 本体封口、solution 根开放 `workflow plan/run`、存量 v1 回写、跨仓影响面与 E2E 语义。验收含新夹具 `tests/test_multi_repo_review_scope.py`、M365–M376 变异钉、留出验证三态（单案修复 + QUEUE 观察行）。

**（B）按文档现有系统如何工作。** 现行 v4 封口只对当前 `root` 单仓工作：`git_status_map`/`entry_for`/`build_manifest`/`verify_manifest` 只跑当前根的 `git status` 与 `git show`，顶层仅一组 `root/base/head/hash_source`；`normalize_rel` 拒绝绝对路径与 `..`；删除条目只记 `sha256="absent"`，`scope_digest` 只哈希 `path+sha256+hash_mode`，`verify_manifest` 只比 `sha256` 且不核 manifest 自身摘要。`atlas review --staged` 以 `coverage.completed[]` 直接调 `build_manifest(hash_source="index")`，暂存候选/继承只枚举当前仓、继承只比 `sha256`；跨仓文件或删除路径会以 `index 中文件不存在` 失败。`atlas workflow verify` 的 `_has_staged_changes`/`_worktree_drift`/`build_verify_review_cmd` 根仓单树且无 `--tree`；`workflow_finish._scope_matches` 只取根仓 `staged_files` 重建单根 manifest，结构新鲜度把未跟踪成员目录判脏面；`_scope_drift`、`review_closure.current_scope_hash`/未暂存集合、`change_set` 三函数同为根仓单树。工作树已先落第一块单仓删除修复（`--no-renames`、保留非 `??` 状态、`entry_for(base)` worktree 删除、`_staged_paths`/`staged_files`/`_inherit_prior_scope` 传 `status_map`、只读 git 白名单同步），本 RFC 不重开。

---

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| §1.3 第一块单仓删除修复已在工作树 | ✅ | `git diff` 实查：`_support/review_scope_core.py:66-105,108-159`（`--no-renames`、非 `??` 保留、`base` 探测）、`_support/workflow_finish.py:101-112`、`scripts/atlas_review.py:484-497,565-578`、`tests/test_guarded_continuation.py:404-413,622-627`；`CHANGELOG.md`/`shared/gates.md`/`docs/map/atlas-map.html`/四轨夹具同批未提交 |
| `review_scope_core` 单根、digest 三字段、verify 只比 `sha256`、无自检 | ✅ | `:40-55` `normalize_rel`、`:66-105` `git_status_map`、`:108-159` `entry_for`、`:162-171` `scope_digest`、`:174-194` `build_manifest`、`:197-214` `load_manifest`、`:217-233` `verify_manifest` |
| `atlas_review` staged step 4 / 候选 / 继承行号与行为 | ✅ | `:895-928`、`:345-367` `staged_candidate`、`:484` `_staged_paths`、`:534` `_staged_candidates`、`:549-579` `_inherit_prior_scope`（`:577` 只比 `sha256`） |
| `atlas_workflow.verify` 根仓单树、无 `--tree` 透传 | ✅ | `:1260-1282` `build_verify_review_cmd`、`:1337-1360` `cmd_verify`、`:1799-1828` `_has_staged_changes`/`_worktree_drift` |
| `workflow_finish` `_scope_matches` 单根、结构新鲜度把成员目录判脏面 | ⚠ | 行为属实；行号 `:138-227`（RFC 写 229）、`:691-707`（写 709）、`:710` 起 |
| `change_set` 三函数根仓单树 | ✅ | `:99-106`、`:176-204`（RFC 写 205）、`:266-279`（写 280） |
| `workflow_progress._scope_drift` 单仓；快速路径丢新字段 | ✅ | `:134-233`；`:225-232` 手工重建只带 `path/sha256/hash_mode` |
| `review_closure.current_scope_hash` 单仓；`:411` 未暂存只查根仓 | ✅ | `:71-78`（RFC 写 79）、`:388-447`（写 440） |
| `bug_backflow.validate_review_anchor` 路径集对账 | ✅ | `:862-903`（RFC 写 906） |
| `shared/solution.md:24,133`；`load_manifest_lenient` 只读；`_is_git` 范式 | ✅ | `_support/solution.py:3627-3641`、`:798-808` |
| 文档锚点 `independent-review.md:74/196-207/262`、`gates.md:55/58/59`、`closeout.md:154` | ✅ | 行号与内容均吻合 |
| 修前红证 `ScopeError: index 中文件不存在：web/src/a.ts` | ✅ | 按 `entry_for:146-156` 代码路径成立（只读约束未建临时仓实跑） |
| submodule `git show :sub` 报 `fatal: bad object :sub` | ⚠ | 未实跑；gitlink 非 blob、`show :path` 解析父仓索引语义一致 |
| 旧副本读 v2 的表述（converter/带 manifest 校验器/finish FAIL；无 manifest 校验器 WARN；closure 观察面） | ✅ | `cli_review_convert.py:326`、`validate_review_report.py:203-211`、旧 `_scope_matches` 摘要不符均成立 |
| 当前最大变异编号 M364 | ✅ | `tests/test_solution_requirement_create.py:408` |
| `scope_digest` 5 个调用点归属 | ❌ | 实为 5 处：`review_scope_core.py:193`、`:310`（`baseline_begin`，须保持 1）、`change_set.py:274`、`workflow_progress.py:230`、`cli_review_convert.py:326`；RFC 漏 `:310`，却把不调 digest 的 `prior_round_scopes` 列入清单 |
| `review_policy` 是纯函数（仅 `hashlib`/`re`） | ✅ | `_support/review_policy.py:9-12`；§2.2 第 2 条要求其复用含 git/文件系统的 `validate_scope_trees` → 见 M4 |
| 只读 git 包装器白名单 | ⚠ | `tests/test_guarded_continuation.py:410-413,625-627` 只有 `diff --cached --name-only [--no-renames] … -z`、`rev-parse --verify HEAD`、`show <SPEC>`，**无 `--raw`** → 与 §2.2 第 5 条「解析 `--raw` mode 过滤 gitlink」冲突（M3） |
| 根树 status 对未跟踪嵌套仓的形态 | ❌ | git 对根内独立仓 `web/` 报 `?? web/`；RFC 只在 `check_structure_freshness` 豁免声明树根，未处理 `change_set.status_entries`/`scope_paths:197-199`/`_worktree_drift:1815-1822`/`worktree_staleness` → 见 C2 |
| solution 根默认行为 | ❌ | `scripts/atlas_review.py` 无 solution 分支、`atlas_workflow.py:313-319` 只拒 `plan/run`；§2.2 第 1 条默认读 `members[].path` 会改既有 solution 根 `atlas review` 默认行为（M6） |
| progress 其余 root-only 残留 | ❌ | `_support/workflow_progress.py:385,391`（暂存展示格）、`:292`（`_get_staged` 默认根仓）、`:186-187`（`REVIEW_PREFIXES` 全局）未入 RFC progress 行（M7） |
| `_write_worktree_staleness` 位置 | ❌ | 实为 `scripts/atlas_review.py:604`，RFC 记在 `_support/workflow_finish.py` 行（m6） |
| 嵌套仓根树 entry 与 task paths 交互 | ❌ | 见 C2（`web/` 记录会被 `web/` 前缀匹配拉进 scope） |

---

## r1 意见处置核验

| r1 编号 | r2 是否处置 | 备注 |
|---|---|---|
| A-C1 删除锚篡改不可检出 / 无自检 | ✅ | 规则 7/8：v2 `load_manifest` 强制自检 + `verify_manifest` 四字段 diff；§2.5 篡改用例。残留：`scope_sha256` 未绑定 `trees[]`（m5） |
| A-C2 `workflow verify` 未入改动面 | ⚠ 部分 | 已入 §2.3/§3，`--tree` 与树感知前置已写；但 verify 树解析引入「最新报告 trees」第三来源且不向 review 透传（C1）；根树嵌套仓条目未处理（C2） |
| A-M1 `.gitmodules`/gitlink 自相矛盾 | ✅ | 删自动发现；gitlink 从枚举过滤、`files[]` 拒收带指引；残留 progress 白名单冲突（M3） |
| A-M2 报告 `trees` 路径安全 | ✅ | `validate_scope_trees` 单源、消费点复用；残留 review_policy 纯度（M4）与 manifest 侧（M5） |
| A-M3 OID 未校验进 argv | ✅ | 规则 1/2：严格正则、拒 `-` 开头，仅 hex 进 `show` |
| A-M4 v2 示例缺顶层 `hash_source` | ✅ | 规则 3/8：保留顶层副本（根树），逐树权威在 `trees[]` |
| A-M5 「v2 报告」撞名 / v1 带 trees 留问号 | ✅ | 术语 + `review_scope.schema_version` + v1 禁新字段 + 版本一致校验 |
| A-M6 `scope_digest` 5 处归属 / 快速路径丢字段 | ⚠ 基本 | 规则 6 分派与 progress 行齐；但 5 调用点清单漏 `baseline_begin`（m1） |
| A-M7 closure 改面不全 | ✅ | `current_scope_anchor` 签名、逐轮自身 trees、`unstaged_content_paths(root, trees)`；未暂存集合取哪些轮未写明（m6 附注） |
| A-M8 CLI 执行器多树未定义 | ✅ | `executor=cli` 且树 >1 启动前 exit 2；残留 solution 根默认回归（M6） |
| A-M9 验收落点未指名 | ✅ | 普通清单仓（`.atlas/tasks` + 根内成员仓）夹具入 §2.5/§4.5，残留风险写明 |
| A-M10 基线对象可达性 | ✅ | 规则 5 fail-closed 点名 `tree/rel/base OID` + 升级须知 + 浅克隆 fetch depth |
| A-m1–m10 | ⚠ 基本 | m6 证伪条件与规则 10 自相矛盾（M8）；m7 交叉引用错（m2）；其余落点齐 |
| B-C1 树根校验太弱 | ✅ | §2.2 第 2 条 `show-toplevel == tree.resolve()` + 三类反例测试 |
| B-C2 verify/finish 前置 root-only、结构新鲜度判脏 | ⚠ 部分 | 已入改动面与测试；残留 C1/C2/M7 |
| B-C3 删除锚在继承/闭环被洗掉 | ✅ | 继承/转换器/closure 完整锚 + r≥2 换代用例 + M371/M376；残留 v1 prior 口径不一致（M2） |
| B-M1 `cat-file` 与白名单互斥 | ✅ | 改 `show <base>:<rel>`，失败即 ScopeError；`entry_for` 的 `-C` 需按规则 5 改 `cwd` 未在 §3 点名（小） |
| B-M2 `.gitmodules` 拖累普通仓 / submodule 指针 | ✅ | 删自动发现 + gitlink 过滤 + 已知边界；progress 包装器冲突（M3） |
| B-M3 `worktree_staleness`/closure 未暂存 root-only | ✅ | change_set/finish/closure 树感知 + 用例；progress 展示格与 `_get_staged` 残留（M7） |
| B-M4 unborn HEAD 与手工 CLI 缺省 base | ✅ | base `""` 合法、index 缺省 `--base HEAD`；`HEAD` 不可解析 vs 坏 ref 的分流、`head_ref=="INDEX"` 的钉法未写死（m3） |
| B-M5 `bug_backflow`/`review_policy`/report↔manifest/前缀 | ✅ | 路径基座、树对账、逐树产物前缀已写；review_policy 纯度（M4）、manifest 侧（M5） |
| B-M6 issue #117 整树退役口径 | ✅ | §2.7 逐条对账、不宣称全关；残留 fresh clone solution 根回归（M6） |
| B-M7 证伪命令/D156/车道义务 | ⚠ 部分 | 命令落成新 pytest 路径 + Tier A/触发面；① 与规则 10 矛盾（M8）；Tier A 逃生口（m8）；§2.6 仍留未来措辞（m9） |
| B-1–8（锚点/SCHEMA_VERSION/文档/规则细节/错误处理/测试门册/旧副本/决议记录） | ⚠ 基本 | SCHEMA_VERSION 隔离（规则 9）✅、门册三层与变异续编 ✅；锚点 1–3 行漂移（m7）、`commit` 模式删除未定义（m4）、测试/变异缺口（m11） |

---

## Critical

### C1 · `verify` 的树解析引入第三来源且不向 review 透传：与维护者拍板 #3 冲突，verify 与 review 树集合分叉

- **定位**：RFC §2.3 `atlas_workflow` 行（`:134`）；§2.2 第 1 条（`:114`）；维护者拍板 #3（`:11`）；`scripts/atlas_workflow.py:1260-1282`、`:1346-1354`。
- **现象与场景**：r2 写 verify 树解析顺序为 `--tree` > 最新报告 `review_scope.trees` > solution members > `[.]`，但 `build_verify_review_cmd` 只「透传 `--tree`」实参。场景：普通清单仓（无 `atlas.solution.yaml`、任务卡在根、成员 `web/`），r1 用 `verify --tree web` 产 v2 报告；r2 用户按常规跑 `verify --unit U`（不带 `--tree`）——verify 用报告 trees `[., web]` 通过暂存/漂移前置，拼出的 `atlas_review.py --staged` 却无 `--tree`，review 按 §2.2 回退 `[.]`，`build_manifest` 对 `web/src/a.ts` 报 `index 中文件不存在`（§1.2 原病）⇒ 退出 2。反向场景：报告 trees 与 solution members 不同（曾用 `--tree` 覆盖过），verify 用报告树、review 用 solution 树，两者静默审不同树集。且「最新报告 trees」本身不是维护者拍板 #3 允许的树来源（只认 `--tree`/solution 成员），属口径漂移。
- **影响**：多树主链在 r≥2、无 `--tree` 时必断；或 verify 预检与 review 实际封口对象不一致，产生错树封口/假 `scope_stale`。
- **修改建议**：verify 解析出树列表后**显式序列化为 `--tree` 参数透传给 `build_verify_review_cmd`**（每条 `--tree <root>`）；并把 verify 的解析顺序收敛为与 `atlas_review` 同源（只保留 `--tree` > solution members > `[.]`；若确需沿用最新报告 trees，则 `atlas_review` 必须同优先级且 verify 仍透传解析结果）。补「r2 verify 不带 `--tree` 仍全链 PASS」与「报告 trees 与 solution 不一致时两边同集」用例。

### C2 · 根树 status 把未跟踪嵌套仓目录报成 `?? web/`，r2 只在结构新鲜度豁免声明树根：verify 干净工作树也会判脏暂停

- **定位**：RFC §2.3 `change_set`/`workflow_finish`/`atlas_workflow` 行（`:135-136,134`）；`_support/change_set.py:67-96`（`status_entries`）、`:176-204`（`scope_paths`，`:197-199` 前缀匹配 records）、`:266-279`（`worktree_staleness`）；`scripts/atlas_workflow.py:1808-1823`（`_worktree_drift`）；`_support/workflow_finish.py:710` 起（只豁免 `check_structure_freshness`）。
- **现象与场景**：RFC 夹具即「根内 untracked 独立 git 仓 `web/`」（`:29`）。git 对嵌入仓库在 `status --porcelain -z -uall` 报单条 `?? web/`（不展开内部文件，也不是 gitlink 160000，§2.2 第 5 条的 gitlink 过滤接不住）。任务卡在清单仓声明 `paths: ["web/"]`（成员工作的自然写法）时：树感知 `status_entries` 把根树记录 `web/`→`??` 映射进作用域；`scope_paths` 的 `path.startswith("web/")` 命中 `web/` 自身并加入 scope；`_worktree_drift` 见 `??` ⇒ `cmd_verify` 在**工作树干净、成员已暂存**时仍报 `worktree_dirty: web/` 暂停；`worktree_staleness` 还把 `web/` 当 `type:dir` 哨兵入摘要（成员仓改动不会改变该哨兵，属噪声；目录被删/建时反而抖动）。结构新鲜度虽豁免了树根，但 `_worktree_drift`/`scope_paths`/`worktree_staleness` 未豁免，RFC 全文未提。
- **影响**：声明的验收链（verify→review→finish）在 fixture 的自然任务卡写法下直接卡在 verify 前置；「干净工作树」被误报脏面，与 r1-B C2 同族问题只修了一处。
- **修改建议**：树感知 `status_entries` 对根树显式剔除「路径等于声明树根（`web`/`web/`）或落在声明树根下的嵌套仓目录条目」（以声明树根集合为排除面，与树根豁免同源单点 helper）；`scope_paths` 前缀匹配不拉入树根哨兵；`_worktree_drift` 与 `worktree_staleness` 同用该 helper。补反例用例：task paths=`web/` + 成员仓干净已暂存 ⇒ `verify` 不暂停；成员仓未暂存改动 ⇒ 正确报漂移。

## Major

### M1 · `build_manifest(trees=...)` 缺 `pin_refs` 语义，读面复用会被重新解析 ref，与「一律用钉住 OID 复算」冲突

- **定位**：RFC §2.1 规则 2（`:95`）、规则 10（`:108`）；§2.3 `workflow_finish`/`workflow_progress`/`review_closure` 行（`:136-138`）；`_support/review_scope_core.py:174-194`。
- **现象**：规则 2 明确「`verify`/`finish`/`progress`/`closure` 一律用钉住的 OID 复算，不重解 ref」，规则 7 只给 `verify_manifest` 加了 `pin_refs=False`；规则 10 的 `build_manifest(trees=...)` 却写死「→ `pin_trees`」，§2.3 `_scope_matches` 也写 `build_manifest(trees=...)`。若按规则 10 字面实现，`_scope_matches`/`_scope_drift` 会用报告里的 `base_ref/head_ref`（如 `HEAD`）重新 `rev-parse`：审后 HEAD 前进（部分提交/并行提交）时基线 OID 漂移，删除锚 `base_sha256` 从新基线重算 ⇒ 假 `scope_stale`/假漂移（或把未审基线混入封口）。
- **修改建议**：规则 10 签名写死 `build_manifest(root, paths, *, trees=None, base=None, head=None, hash_source="worktree", pin_refs=True)`；`pin_refs=False` 时 `trees[]` 的 `base/head/hash_source` 原样使用、`base_ref/head_ref` 仅人读不解析；§2.3 `_scope_matches`/`_scope_drift`/`_write_worktree_staleness`/`current_scope_anchor`/closure 行统一标 `pin_refs=False`；补「审后 HEAD 前进、暂存内容不变 ⇒ finish 仍按钉住基线复算」用例与 M 钉。

### M2 · v1→v2 跨轮继承语义自相矛盾：转换器「缺任一即拒」vs closure「v1 prior 只比 sha256」

- **定位**：RFC §2.3 `cli_review_convert` 行（`:132`）与 `review_closure` 行（`:138`）；`scripts/cli_review_convert.py:315-325`；`scripts/review_closure.py:417-430`；§2.4（`:143`）。
- **现象**：升级窗口内 r1 报告是 v1（`files[]` 只有 `path/sha256/hash_mode`，无 `base_sha256`/`tree`），r2 产 v2 manifest 并继承未变暂存文件。转换器行要求「比完整锚（`sha256`+`base_sha256`+`tree`，**缺任一即拒**）」⇒ 任何 v1 prior 继承都被拒（伪造继承 exit 2），用户被迫全量重审；而 closure 行明确「v1 prior 只比 `sha256`」。同一升级窗口两个消费点给出相反语义，RFC 未拍板。
- **影响**：存量任务升级后 r≥2 增量复审全部退化为全量重审或直接报错；或实现者按 closure 口径放宽转换器，放过「v1 prior 无 base_sha256」的删除继承。
- **修改建议**：二选一并写进 §2.4：(a) v1 prior 按「根树、无 `base_sha256`」的缺省锚参与比较（`tree="."`，删除条必须 `sha256=="absent"` 一致），转换器与 closure 同口径；或 (b) 明确「v1 prior 的删除条不得继承，非删除条按 `sha256` 继承」，写进升级须知。补「v1 r1 → v2 r2 继承」正反用例。

### M3 · progress 的 gitlink 过滤需要 `diff --cached --raw`，与「不新增 argv 模板」/只读白名单矛盾

- **定位**：RFC §2.2 第 5 条（`:122`）、§2.4（`:149`）、§2.3 `workflow_progress` 行（`:137`）；`tests/test_guarded_continuation.py:410-413,625-627`。
- **现象**：§2.2 第 5 条要求「逐树暂存枚举统一走 `change_set` 新模式感知 helper（解析 `git diff --cached --raw --no-renames -z` 的 mode），过滤 gitlink 路径」；§2.4 却承诺「`workflow_progress` 多树调用全部 `cwd=tree_root` + 既有 argv 模板……不新增 `cat-file`/`-C` 模板」，白名单实测只有 `diff --cached --name-only [--no-renames] --diff-filter=ACDMRT -z` 与 `show <SPEC>`。若 progress 复用该 helper 做 gitlink 过滤，包装器返回 rc 126（`_WRAPPER_DENIAL_RC`），暂存枚举失败或降级；若不复用，则 progress 与 finish 的暂存集不一致（gitlink 路径进 extra_other ⇒ 假漂移）。
- **修改建议**：二选一并写死：(a) progress 侧按「路径 == 声明树根」剔除 gitlink（submodule 路径必为声明树根，无需 mode 调用），与白名单零新增；(b) 若坚持 mode 解析，则白名单与两处测试模板新增 `'6|diff|--cached|--raw|--no-renames|-z|'`（并更新 `_P1_SHOW_LINE` 式闭包钉），删掉「不新增模板」承诺，同时明确 progress 在未更新包装器下的降级行为。补 submodule 指针更新 + `--tree sub` 的 progress/finish 对拍用例。

### M4 · `review_policy` 复用含 git 的 `validate_scope_trees` 会破坏「旧报告不追溯判红」不变量

- **定位**：RFC §2.2 第 2 条（`:119`）、§2.3 `validate_review_report` 行（`:133`）；`scripts/validate_review_report.py:135`（无 `--scope-manifest` 也调 `validate_v4_report_fields`）、`:203-211`（无 manifest 只 WARN）；`_support/review_policy.py:9-12`（纯函数）、`:393-448`；`shared/independent-review.md:74`。
- **现象**：`validate_v4_report_fields` 在**不带** `--scope-manifest` 时也执行（存量/旧轮复验路径）。r2 把 `validate_scope_trees`（含「git 仓根 + 树根在 root 内」文件系统/git 探测）列入 `review_policy` 复用面：旧 v2 报告在 fresh clone（成员目录缺席）或换机复验时会因「树根不是 git 仓」被判形态 FAIL，而契约要求旧轮/存量不带 manifest ⇒ WARN、不追溯判红；且 `review_policy` 从纯函数变为依赖子进程/仓库现场。
- **修改建议**：拆两层——`validate_scope_trees_shape(trees, files, ...)` 纯结构（键/OID 正则/前缀归属/`base_sha256` 规则/`trees` 排序与 `.` 首位）供 `review_policy` 用；`validate_scope_trees(root, trees)`（路径安全 + `show-toplevel` + 树根在 root 内）只在有仓库现场的消费点入口（`verify_manifest`/`_scope_matches`/`_scope_drift`/`current_scope_anchor`/validator 带 `--scope-manifest` 时）调用。§2.2 第 2 条按此改写。

### M5 · manifest 侧树根安全未闭环：`verify_manifest`/`load_manifest` 未列入单源校验，且未规定相对「实参 root」解析

- **定位**：RFC §2.1 规则 1/2/7（`:94-95,103-105`）、§2.2 第 2 条（`:119`）；`_support/review_scope_core.py:197-233`；`scripts/review_scope.py:87-106`（`verify` 不比对 manifest `root` 与 `--root`）。
- **现象**：§2.2 第 2 条列的报告侧消费点是 `review_policy`/`_scope_matches`/`_scope_drift`/`current_scope_anchor`，**不含 `verify_manifest`/`load_manifest`**；规则 7 只说「用 manifest 钉住的 trees 重算」，未说树根相对谁解析。若按 `manifest["root"]` 解析，恶意/损坏 manifest 可令 `root="/"` + `trees[].root="etc"`（`normalize_rel` 对 `/` 合法）或 `root=<repo>` + 符号链接逃逸，让 `verify_manifest`/`review_scope.py verify` 对根外仓库跑 `git show`（读取根外内容）。规则 4 只约束 `files[].path` 字符串前缀，未约束 `trees[].root` 在 `load_manifest` 阶段完成 `normalize_rel` + 落 root 内。
- **修改建议**：`verify_manifest(root, manifest)` 与 `load_manifest`（有 `root` 实参时）首行调用 `validate_scope_trees(Path(root), manifest["trees"])`，**树根一律相对调用方实参 root 解析**，`manifest["root"]` 仅作一致性比对（不一致直接 `ScopeError`）；规则 7 补「v2 校验含 `validate_scope_trees(root, trees)`」；补「`trees[].root` 为 `..`/绝对路径/symlink 逃逸/与实参 root 不一致」反例用例。

### M6 · solution 根默认行为回归：成员自动成为默认树源后，`executor=cli` 与 fresh clone 的 `atlas review` 默认 exit 2

- **定位**：RFC §2.2 第 1/2 条（`:114,116-118`）、§2.3 `atlas_review` 行（`:130`）、§2.5（`:156`）；`scripts/atlas_review.py`（无 solution 分支）、`scripts/atlas_workflow.py:313-319`；`shared/solution.md:21,24,97`（成员 untracked、fresh clone 允许成员工作区缺席）。
- **现象**：任何含 `atlas.solution.yaml` 的仓（solution 根）默认解析出 `[., <members...>]` 多树：① `impl_review.executor: cli` 的既有 solution 根此前可 `atlas review --staged`（根树），升级后按 §2.3「`executor=cli` 且树数 >1 ⇒ 启动前 exit 2」默认报错；② fresh clone 按 solution 契约成员目录缺席（`--lenient` 才容忍），§2.2 第 2/6 条对空成员目录 exit 2，导致 fresh clone 的 solution 根无法跑 §2.5 声称的 review→converter→validator→closure 链。RFC 未在 §2.4 升级须知披露，也没给逃生口。
- **影响**：既有 solution 根升级后默认命令全部变红；与「solution 根仍只走 atlas review + 转换/校验/闭环」的宣称冲突。
- **修改建议**：§2.2 第 1 条注明 `--tree .` 可显式覆盖 solution 成员解析；§2.2 第 2/6 条与 cli fail-fast 文案点名 `--tree .`（单根回退）；或对 solution 根在「成员目录缺席/未 init」时降级为 `[.]` + WARN 而非 exit 2（须与 issue #117 口径协调）；§2.4 升级须知写清两类回归与出路。

### M7 · progress 仍有多处 root-only 未入改动面：暂存展示格、`_get_staged` 默认、全局产物前缀

- **定位**：RFC §2.3 `workflow_progress` 行（`:137`）；`_support/workflow_progress.py:292`（`_get_staged` 回落 `staged_files(root)`）、`:301`（传 `_get_staged()` 进 `_scope_drift`）、`:385,391`（`progress_snapshot` 用根仓 staged 填展示格）、`:186-187`（`extra_review`/`extra_other` 用全局 `REVIEW_PREFIXES`）；`_support/workflow_finish.py:58`。
- **现象**：RFC progress 行只写 `_scope_drift` 与 `task_next_action` 用报告 trees。`progress_snapshot` 在调用 `task_next_action(staged=cur_staged)` 时传入的是根仓 `staged_files(root)`；若 `task_next_action` 仍按 `staged is not None` 优先使用实参（`:290-291`），多树 `_scope_drift` 拿到根仓暂存集 ⇒ 成员实审路径落 `missing`，`_blob_digest(root, "HEAD:web/...")` 在根仓读不到 ⇒ 假漂移或退回路径级；展示格也会在「仅成员暂存」时显示 `empty`，与 finish 结论不一致。成员仓内审查产物（如 `web/product/reviews/...`）会被 `REVIEW_PREFIXES` 归 `extra_other` 而非 `extra_review`。
- **修改建议**：progress 行补全：`_get_staged`/`progress_snapshot` 的暂存枚举按报告 trees 逐树并集（root-relative）；v2 分支 `_scope_drift` 忽略外部传入的根仓 staged、自行按 trees 枚举；`extra_review`/`extra_other` 用逐树映射产物前缀（与 finish 同 helper）；补「仅成员暂存：progress 展示格=partial、next_step=finish 与 finish 一致」用例。

### M8 · 证伪条件 ① 与规则 10 自相矛盾：同一 root-only 调用修后按规则仍报错

- **定位**：RFC §2.5 `expected_if_false` ①（`:160`）、§4.5 修前红证（`:205-210`）、§2.1 规则 10（`:108`）。
- **现象**：① 写「修前 `build_manifest(['web/src/a.ts','web/src/b.ts'], hash_source='index')` 报 `ScopeError: index 中文件不存在：web/src/a.ts`；修后若仍报该错 / manifest 非 `schema_version=2` / 删除条缺 `base_sha256` ⇒ 失败」。但规则 10 规定 `trees=None` 保留旧 v1 行为，修后同一 root-only 调用**必然仍报该错**、且仍输出 `schema_version=1`；按字面复算，① 的 post-fix 判据永远命中「失败」，与「post-fix 绿」冲突。
- **影响**：TEMPLATE §2.2 要求的 `discriminating_check{command, expected_if_false}` 不自洽，验收条件不可判伪（r1-A C1 同类问题回归）。
- **修改建议**：① 明确只作 pre-fix 红证；post-fix 判据改为「`build_manifest(root, paths, trees=[{root:'.'},{root:'web'}], hash_source='index')` 不再报该错、`schema_version==2`、删除条含 64-hex `base_sha256`」；`expected_if_false` 按「命令 → 预期输出」逐条写成可直接复制复算的形态（含 pre-fix 与 post-fix 两侧的预期差值）。

## Minor

- **m1 · `scope_digest` 5 个调用点清单不准**：实为 5 处，含 `_support/review_scope_core.py:310`（`baseline_begin`，必须保持 v1）；RFC 规则 6（`:102`）漏它，却列了不调 digest 的 `prior_round_scopes`。请改为「`baseline_begin` 保持 1；`prior_round_scopes` 不调 digest」。
- **m2 · 交叉引用错**：§2.1 规则 4（`:97`）「按 §2.2 第 4 条最长段前缀归属」——§2.2 第 4 条是「范围 refs」，归属在 §2.2 第 3 条（`:120`）与 §2.1 末段「树归属」（`:110`）。
- **m3 · `pin_trees` 分流未写死**：规则 2（`:95`）说解析 `base_ref`/`head_ref` 失败「exit 2；unborn HEAD 等写 `""`」，但未规定「仅 `base_ref=="HEAD"` 且 `rev-parse --verify HEAD` 失败 ⇒ `""`，其余 ref 失败 exit 2」；`head_ref=="INDEX"` 时应保留字面 `"INDEX"` 不解析；非 git 根 `.` + `worktree` 的 `base/head` 取值与 `validate_scope_trees` 是否同豁免未明。
- **m4 · `commit` 模式删除语义仍未定义**（r1-B Minor 4 未消）：规则 5（`:98`）只覆盖暂存 `D` 与「范围删除蕴含 from 提交有该文件」；`review_scope.py manifest --hash-source commit --base X --head Y` 遇 `head` 已删文件（`show head:rel` 失败、status 非 `D`）如何判删除未写。
- **m5 · v2 `scope_sha256` 不绑定 `trees[]`**：digest 只哈希 `files`，单独改 `trees[].base_ref/head_ref` 或空树的 `base/head` 不被自检发现；§2.5 篡改 `trees[].base` 用例须限定「该树有文件且新 base 内容不同」，否则 `base_sha256` 重算相同会 PASS。建议 v2 自检追加 `trees_sha256` 或把 `trees` 纳入摘要。
- **m6 · 归属/清单小错**：`_write_worktree_staleness` 在 `scripts/atlas_review.py:604`（RFC 记在 workflow_finish 行）；§3 `atlas_review` 未列 `_incremental_breakdown`（`:582`）与 `_latest_prior_entries`（`:540`，随 `prior_round_scopes` 结构变更）；closure 的「未暂存集合 `unstaged_content_paths(root, trees)`」未说明取哪些轮的 trees（建议取所有 prior + 最新轮的并集）。
- **m7 · 锚点漂移 1–3 行**：`workflow_finish.py:138-229`→227、`:691-709`→707；`change_set.py:176-205`→204、`:266-280`→279；`review_closure.py:71-79`→78、`:388-440`→447；`bug_backflow.py:862-906`→903；`workflow_progress.py:225-231`→232；`build_manifest` `:174-196`→194。请按工作树现值校正。
- **m8 · Tier A 逃生口弱于车道义务**：§4（`:199`）「附 `atlas eval host` Tier A 回归结果**或说明无法跑的边界**」弱于 `proposals/README.md:58`「涉及校验/装配/工作流运行时须附 Tier A 装配绿灯」。建议删「或说明」或给出与 README 同源的豁免判据。
- **m9 · 未来措辞仍在**：§5 表 B-M7 称「§2.7 删未来承诺措辞」，但 §2.6:167 保留「若未来 Phase 2 统一成员 baseline/freshness，本 RFC 的 `trees[]` 是其超集前身」。扫描器不咬（英文 Phase/「若未来」），但与 r1-B M7 的改写要求不一致；建议改为「明确不做/边界说明」措辞。
- **m10 · 逐树 `hash_source` 放宽了消费者复杂度**：规则 1 允许各树 `hash_source` 不同，但 `review_closure.py:399` 的 `latest_git_scope` 按报告顶层（根树）读、`_scope_drift:155` 同理。工具只产统一值，建议规则 1 约束「同一 manifest 各树 `hash_source` 必须相同」（校验拒绝混合），省掉消费者逐树分支。
- **m11 · 变异钉缺口**：缺 `change_set.worktree_staleness` 树感知（M367 只覆盖 `_scope_matches`）与转换器继承核验（M371 未点名 `cli_review_convert` 侧）的独立钉子，建议续编 M377/M378。

## 建议（处置）

1. **先修 C1/C2**（两处都会让声明的主链/fixture 直接失败）：verify 把解析后的树显式透传给 review 并收敛树来源（只认 `--tree`/solution，尊重拍板 #3）；树根嵌套仓条目在 `status_entries`/`scope_paths`/`_worktree_drift`/`worktree_staleness` 统一剔除。
2. **M1/M5 收口 manifest 核心契约**：`build_manifest` 增加 `pin_refs` 并让全部读面显式 `pin_refs=False`；`verify_manifest`/`load_manifest` 强制 `validate_scope_trees(实参 root, trees)`，树根相对实参 root 解析、与 `manifest["root"]` 不一致即拒。
3. **M2/M3/M4/M6 补兼容边界决策**：v1→v2 继承口径二选一写进 §2.4；progress gitlink 过滤与只读白名单二选一；`validate_scope_trees` 拆纯结构/现场两层；solution 根默认行为回归写入升级须知并给 `--tree .` 出路。
4. **M7/M8 补齐验收与消费者**：progress 展示格/`_get_staged`/产物前缀按树；证伪条件 ① 改为「pre-fix 红证 + post-fix 以 `trees=[...]` 断言」，按 `discriminating_check` 形态给出可直接复算的命令与预期差值。
5. **M 钉与门册**：现有 M365–M376 保留；补 `change_set.worktree_staleness` 树感知、转换器继承核验、verify 树透传、根树嵌套仓条目四类钉子；`tests/test_multi_repo_review_scope.py` 入 `tests/platform_skips.json` 分区、四轨夹具/基线按实时 `--collect-only` 重录、`shared/gates.md:55/58/59` 用例数与地图锚同批。

## 总体判断

**修后通过（需 r3 复核 C1/C2 与 M1–M8 后落刀）**。r2 对 r1 双评的 Critical 均有实质处置（manifest 自检 + 四字段 diff、`workflow verify` 入改动面、树根 `show-toplevel`、删除锚完整继承/闭环、只认 `--tree`/solution 成员、全 v2 与 v1 只读兼容），方向与维护者三项拍板一致且不过度设计；但仍有两处阻塞性设计漏洞（verify 树来源与透传分叉、根树嵌套仓条目污染脏面/作用域）及 8 处边界未收敛（`pin_refs`、v1→v2 继承口径、progress 白名单冲突、`review_policy` 纯度、manifest 侧树根安全、solution 根默认回归、progress root-only 残留、证伪条件自相矛盾），按现状落刀会在 fixture 主链或升级窗口处失败；补齐上述条目后可复审通过。
