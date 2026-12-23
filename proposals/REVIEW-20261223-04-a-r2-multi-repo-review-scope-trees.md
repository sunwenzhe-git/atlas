# REVIEW-20261223-04-a-r2 · RFC-20261223-04 r2 复核（A 路）

> 轮次 r2 · scope_mode: `proposal` · 审查者 A 路（只读，fresh context） · 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（244 行） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交「第一块：单仓删除路径解析」修复与测试 + r1 两份 REVIEW（本评审未改任何文件）

## 独立复述

**(A) 这份方案提议做什么。** r2 保留了维护者 2026-12-23 拍板的三项：全链多树（`atlas review` / `workflow verify` / `finish` / `progress` 以及 converter、validator、closure、bug_backflow 均支持多树）、新产物一律走 scope 契约 v2（`review_scope.schema_version=2`，报告仍为 v4）、树集合只来自显式 `--tree` 或 `atlas.solution.yaml` 的 `members[].path`（加根 `.`），删除 `.gitmodules` 自动发现。核心模型是在 `scope-manifest.json` 顶层加 `trees[]`（每树钉住 40 位 `base`/`head` commit OID，拒绝可变 ref）、`files[]` 每项加 `tree`，删除条目追加 `base_sha256`（从该树钉住 base 提交读被删 blob），`scope_digest` 按 `schema_version` 分派 v1 原样/v2 含 `tree+base_sha256`，`load_manifest` v2 强制自检摘要、`verify_manifest` 做四字段 diff、继承与闭环比较完整锚。明确不做：清单根外路径、成员目录整体消失、gitlink 本体封口、submodule 自动发现、v1 回写、solution 根开放 `workflow plan/run`、不改 E2E/impact 语义。

**(B) 按文档现有系统如何工作。** 现行封口内核只有单根：`_support/review_scope_core.py:66-105,108-159` 只对 `root` 跑一次 `git status`/`git show`，`build_manifest`（`:174-194`）只产一组 `root/base/head/hash_source`，删除条目只记 `sha256="absent"` 不记被删内容，`verify_manifest`（`:217-233`）只比 `sha256`。消费侧 `scripts/atlas_review.py:345-368,484-579,895-928`、`scripts/atlas_workflow.py:1260-1282,1799-1826`、`_support/workflow_finish.py:138-227,691-709`、`_support/change_set.py:99-106,176-204,266-279`、`_support/workflow_progress.py:134-233`、`scripts/review_closure.py:71-79,388-440` 全部按根仓枚举暂存/漂移/未暂存面，跨仓条目落入 missing 或 `index 中文件不存在`；工作树已先修单仓删除路径（`--no-renames`、保留非 `??` 状态、`entry_for(base)`、`_inherit_prior_scope` 传 status_map、白名单模板同步），本 RFC 在其上叠加多树。`shared/solution.md:24,133` 声明成员目录在根仓 untracked 且根仓 `git status` 不可见，Phase 2 的 baseline/freshness 尚未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| RFC 244 行、`HEAD = ae9f6ed`、工作树含「第一块」修复与测试（未提交） | ✅ | `wc -l`=244；`git rev-parse --short HEAD`=ae9f6ed；`git status` 17 改+3 未跟踪（含两份 r1 REVIEW）；工作树 diff 与 §1.3 逐条吻合（`review_scope_core.py:66-105,108-134`、`atlas_review.py:484-497,565-578`、`workflow_finish.py:101-116`、`test_guarded_continuation*.py` 模板） |
| §1.2 行号锚（`review_scope_core.py:40-55,66-105,162-172,217-233`；`atlas_review.py:895-928,345,484,534,549`；`atlas_workflow.py:1260-1282,1337,1799-1826`；`workflow_progress.py:134-233,225-231`；`review_closure.py:71-79,388-440`；`bug_backflow.py:862-906`；`solution.md:24,133`） | ✅ | 逐一定位命中；`_staged_paths:484`、`_staged_candidates:534`、`_inherit_prior_scope:549` 精确 |
| 同表三处尾行锚 `review_scope_core.py:174-196`、`workflow_finish.py:138-229`、`change_set.py:176-205` | ⚠ | 实际尾部为 `174-194`、`138-227`、`176-204`（差 ±2，不影响定性） |
| `_support/solution.py::load_manifest_lenient` 存在且只读，`_is_git` 以 `--show-toplevel` 等值判定 | ✅ | `solution.py:3627-3646`、`:798-808`；`load_manifest_lenient` 跳过 `validate_manifest`，需 RFC §2.2 第 2 条另行 `normalize_tree_root`（已写） |
| `shared/independent-review.md:74`（v4 封口）/§10.1 `:196-207`/跨轮 `:262`；`shared/gates.md` 行 55/58/59；`shared/closeout.md:154` 手工 `review_scope.py manifest` 无 `--base`/`--hash-source`/`--tree` | ✅ | 行号与内容吻合；`review_scope.py:148-149` help 确写「只作人读，不参与 scope_sha256」，与 §2.3 改动一致 |
| 「旧副本读 v2」表述：旧 converter `:326`、带 `--scope-manifest` 的 validator、旧 finish 响亮 FAIL；旧 `validate_review_report --dir` 无 manifest 只 WARN；旧 closure 为 WARN observer | ✅ | 逐段对照 `cli_review_convert.py:326`、`validate_review_report.py:206-227`、`workflow_finish.py:154-227`（v2 摘要在 v1 口径必不等 ⇒ 落到「整体摘要不一致」FAIL）、`review_closure.py:71-78`；表述精确，无过满 |
| `scope_digest`「5 个调用点」 | ⚠ | 实际 6 处：`review_scope_core.py:193`（build）、`:310`（`baseline_begin`，须保持 v1）、`cli_review_convert.py:326`、`change_set.py:274`、`workflow_progress.py:230`、测试 `test_workflow_progress.py:362`；列表漏 `:310`（默认=1 可兜住，但未显式归属） |
| 当前最大变异编号 M364；M365–M376 未撞号 | ✅ | 实扫最大 M364（`test_solution_requirement_create.py:408`），M999 仅夹具；新钉覆盖树分派/删除锚/继承/closure/validator/gitlink/verify/树根，缺 converter 与 `worktree_staleness` 专钉（M367 兼带） |
| §2.5 证伪命令可复算（`pytest tests/test_multi_repo_review_scope.py -q`）、`expected_if_false` 四条；§4.5 修前红证已贴 | ✅ | `_run` 路径/命令形态合规；红证输出与 `review_scope_core.py:146-156` 代码路径一致 |
| 参考帧：门册用例数与工作树现状（`test_review_scope.py=13`、`test_atlas_review.py=40`、`test_cli_review_convert=62`、`test_review_report=54`、`test_review_closure=58`、`test_atlas_workflow=213`） | ✅ | `gates.md` 锚与实时计数一致（工作树已改 10→13/35→40）；新测试文件须入 `platform_skips.json` 分区并在 gates/地图三层同批（§3 已写） |
| 未列入 §3 的参考面：`gates.md` 行 54（`validate_review_report` 行） | ⚠ | v2 形态/report↔manifest 对账直接改该行判据，§3 只写 55/58/59（见 Minor m7） |
| 冻结后扫描（`UNREGISTERED_RE`/`GATE_RE`） | ⚠ | `GATE_RE` 0 命中；`UNREGISTERED_RE` 命中 §2.5:155「划在后续」（反方叙述，非承诺，但会出 WARN，见 Minor m6） |
| issue #117 覆盖口径 | ✅/⚠ | 多仓共同审查已覆盖；「整树退役」若指成员目录整体移除，§2.7 明确不支持、保持 issue 开放不宣称全关——诚实，但合入后是否关 issue 取决于该词义，须按 §2.7 在 issue 回复 |

## r1 意见处置核验

| r1 编号 | r2 是否处置 | 备注 |
|---|---|---|
| A C1（`base_sha256` 篡改不可检出） | ✅ | §2.1 规则 7/8 加 `load_manifest` v2 自检 + `verify_manifest` 四字段 diff；M369；**新引入的 current 侧问题见 r2-C1** |
| A C2（`atlas_workflow verify` 未入面） | ✅ | §2.3/§3 已入 `atlas_workflow.py`：`--tree`、`_has_staged_changes`/`_worktree_drift`/透传；M372；**推断树下传不统一见 r2-C2** |
| A M1（`.gitmodules`/gitlink 自相矛盾） | ✅ | §2.2 第 1/5 条删自动发现、枚举过滤 gitlink、`files[]` 拒收；M374 |
| A M2（report `trees` 未做路径安全校验） | ✅ | §2.2 第 2 条 `validate_scope_trees` 单源，消费点逐一列明；M373 |
| A M3（OID 未校验即拼 `git show`） | ✅ | §2.1 规则 1/2 正则 + 拒 `-` 开头；规则 2 措辞对 `INDEX`/unborn 例外略含混（Minor m3） |
| A M4（示例缺顶层 `hash_source`） | ✅ | §2.1 规则 3 顶层=根树副本、规则 8；示例已补 |
| A M5（「v2 报告」撞名 / v1 带 trees 留问号） | ✅ | 术语改为 scope 契约 v2；规则 8 显式 `review_scope.schema_version`、v1 禁新字段、版本一致 |
| A M6（`scope_digest` 5 调用点 + progress 快速路径丢字段） | ✅ | §2.1 规则 6 分派与调用点归属；§2.3 progress 保 `tree`/`base_sha256`；漏 `baseline_begin:310`（Minor m2） |
| A M7（closure 改面不全） | ✅⚠ | `current_scope_anchor` 签名、逐轮 trees、`unstaged_content_paths(root,trees)` 已写；**删除锚复算用哪个 base 未定 → r2-C1** |
| A M8（CLI 执行器多树未定义） | ✅ | §2.3 `atlas_review` 行：`executor=cli` 且树 >1 启动前 exit 2；§2.5 反方已认边界 |
| A M9（验收落点未指名） | ✅ | §2.5/§4.5/§3 固化「普通清单仓 + 根内成员仓」全链夹具 + 反例 |
| A M10（基线对象可达性/浅克隆） | ✅ | §2.4「基线对象可达性」+ 升级须知 + ScopeError 点名 |
| A m1–m10 | ✅ | m1 形态、m2 load_manifest 清单、m3 旧副本精确化、m4 closeout 命令、m5 solution 边界注记、m6 可复算命令、m7 段前缀归属、m8 progress fail-closed、m9 决议记录边界、m10 账本口径均在对应节落字 |
| B C1（树根校验太弱） | ✅ | §2.2 第 2 条 `--show-toplevel` 等值 + 三类反例 + M373 |
| B C2（verify/finish 前置 root-only、结构新鲜度） | ✅⚠ | §2.3 `workflow_finish` 豁免声明树根、`worktree_staleness` 进 finish；**verify 树集合来源问题见 r2-C2** |
| B C3（删除锚在继承/闭环被洗） | ✅⚠ | 继承完整锚已闭合（且用当前轮 base 与 H1 对比）；**closure 侧按 prior 钉住 base 复算恒等 → r2-C1** |
| B M1（`cat-file` 与白名单互斥） | ✅ | 规则 5 改 `show <base>:<rel>`、无 `cat-file`/`-C`；§2.4 白名单说明 |
| B M2（submodule/gitlink 默认解析拖累） | ✅ | 同 A M1 |
| B M3（`worktree_staleness`/A1/closure 未暂存 root-only） | ✅ | §2.3 `change_set`/`workflow_finish`/`closure` 逐树化；缺口限于「已提交后不再在暂存集」的既有同构弱点（与单树同口径） |
| B M4（unborn HEAD / 手工缺省 base） | ✅ | §2.4 + 规则 5 + `review_scope.py` 行；worktree 模式无 `--base` 遇删除未写（Minor m5） |
| B M5（`bug_backflow`/`review_policy`/report↔manifest/前缀分类） | ✅⚠ | `bug_backflow` 基座声明+用例、validator `report.trees == manifest.trees`、逐树产物前缀均落；**report.files 与 report.sha256 未绑定 → r2-M1** |
| B M6（issue #117 整树退役） | ✅ | §2.7 逐条对账，不宣称全关 |
| B M7（证伪命令/矛盾/D156/车道） | ✅⚠ | 命令可复算、规则 5 矛盾已修、三态+QUEUE 行齐全；触发面 raw output 仍写「落刀轮附」（Minor m7） |
| B m1–m8 | ✅⚠ | m1 锚点（剩 ±2，Minor m1）、m2 `SCHEMA_VERSION` 隔离、m3 文档口径、m4 规则细节（commit 模式删除、前缀分量已补）、m5 错误处理、m6 测试/门册、m7 old copies、m8 决议边界均已处置；**m4 中 commit 模式删除语义仍只字未提（Minor m4）** |
| 维护者三项拍板是否被尊重 | ✅ | 全链多树、新报告全 v2（单树也记 `trees:[.]`+删除锚）、只认 `--tree`/solution 成员不扫 `.gitmodules`，均已落字且未重开；r1-B「默认 v1/多树才 v2」建议被正确以拍板覆盖 |

## Critical

### C1 · 删除基线锚在 progress/closure 的「当前侧」用哪个 base 未定，且与规则 2「一律用钉住 OID 复算」冲突——删除漂移检查会恒等、自证条件不可达

- **定位**：RFC §2.1 规则 2 末句（`:95`「`verify`/`finish`/`progress`/`closure` 一律用钉住的 OID 复算，不重解 ref」）；§2.3 `workflow_progress` 行（`:137`「删除记录用 `show <base>:<tree_rel>` 复核 `base_sha256`（不可读/不等 ⇒ 漂移）」）；`review_closure` 行（`:138`「每 prior 轮用自身 `review_scope.trees` 解释路径」「漂移比较完整锚（`sha256`+`base_sha256`）」）；§2.5 `expected_if_false` 第 3 条（`:159`「r1 删除 H1 → HEAD 变 H2 同路径删除 → … `closure` 报漂移」）。对应代码 `scripts/review_closure.py:71-78,417-438`、`_support/workflow_progress.py:155-184`。
- **现象与场景**：按文字直读，`current_scope_anchor`/`_scope_drift` 的 `base` 取的是 prior 轮 `review_scope.trees[].base`（已钉死的 H1 提交 OID）。那么重算 `show <H1base>:old.ts` 永远返回 H1，恰好等于 prior 记录的 `base_sha256` ⇒ `absent==absent` 且 `base_sha256` 相等 ⇒ 不告警。r1-B C3 的真实换代场景（HEAD 前进到内容 H2 的 `old.ts` 并再次暂存删除）在 closure/progress 仍检出不了。若换用「当前 HEAD/最新轮钉住 base」重算，又直接违逆规则 2 的「closure 一律用钉住 OID 不重解 ref」。两种读法一错一矛盾，按现文落刀会出现「测试写不出来、实现者自行改规则」或「恒绿空洞」。
- **影响**：标题承诺的「删掉的是哪一份内容入签」只在 r2 的继承路径成立，跨轮闭环与进度提示的漂移判据对删除条目恒静默放过（假绿）；并且 §2.5 证伪条件第 3 条依赖的 `closure 报漂移` 在自家规则下不可达，验收条件不自洽（与 r1-A C1 同类）。
- **修改建议**（写死到 §2.1 规则 2/5 与 §2.3 两行）：把「复算」拆成两类并各自指定基线——① **同报告重算**（`verify_manifest`、`_scope_matches`（staged）、继承判据的 current 侧）→ 用本进程/本报告钉住 OID，不重解 ref；② **跨时间漂移检测**（`_scope_drift`、`current_scope_anchor`）→ 删除条目的 **current 侧基线** 取该树**当前 HEAD 提交**（或最新轮钉住 base；二者择一写明），与 prior 记录的 `base_sha256` 比；不可读/不等 ⇒ 漂移（fail-closed），prior 侧仍用 prior 自己的钉住 base 作「历史记录」。`review_closure` 用 `base` 参数在签名注释中明示是 current 侧基线，且在 `current_scope_anchor` 双返回 `{sha256, base_sha256}` 用当前 HEAD 计算。同步把 §2.5 第 3 条写成可执行的断言（H1→H2 后 `review_closure.py` 输出含 `scope_drift` 且带 `prior_base_sha256=H1/current_base_sha256=H2`），加变异钉（摘掉 current 侧重算 ⇒ 该用例红）。

### C2 · `atlas workflow verify` 的树解析优先级高于 solution 声明，且推断出的树集不保证下传 `atlas review`——成员暂存改动可静默落在封口之外（fail-open）

- **定位**：RFC §2.3 `atlas_workflow` 行（`:134`「树解析顺序：`--tree` > 最新报告 `review_scope.trees` > solution members > `[.]`」「`build_verify_review_cmd` 透传 `--tree`」）、§2.2 第 1 条（`:114`，`atlas review` 自身的顺序是 `--tree` > solution members > `[.]`，**不读最新报告**）、§3（`:185` 同）。对应代码 `scripts/atlas_workflow.py:1260-1282`（命令只拼 root/unit/staged/round）、`_support/workflow_finish.py:154-227`（`_scope_matches` 按 `scope.trees` 枚举暂存）。
- **现象与场景**（以 §2.5 的主夹具「普通清单仓 + 根内成员仓 `web`」，无 `atlas.solution.yaml` 为例）：第一轮 `verify --tree web` 产 v2 报告 `trees=[".","web"]`。之后用户按常规不带 `--tree` 复跑 `verify`：verify 从最新报告取 `[".","web"]`，判定 `stage empty` 关通过；若此时**根仓也有暂存改动**，verify 调 `build_verify_review_cmd` 只透传用户 `--tree`（空），`atlas review` 按 §2.2 第 1 条解析得 `[.]` 单树，产出的新报告 `trees=["."]`、候选里没有 `web` 的暂存改动；随后 `finish` 的 `_scope_matches` 按该报告 `trees=["."]` 枚举暂存并集 ⇒ `web/src/a.ts` 不在 `staged` 也不在 `recorded`，三分类为空且摘要自洽 ⇒ **PASS，成员仓已暂存改动从未被审却通过收口**。solution 场景同理：维护者之后在 `atlas.solution.yaml` 新增成员 `api`，因「最新报告 trees」排在 solution members 之前，verify/finish 继续只认旧快照（报告即作用域），新成员改动对封口不可见，直到有人手工加 `--tree api`；若同时根仓有改动，就会以旧树集正常收口。
- **影响**：内容封口门的作用范围服从一份历史报告 JSON 而非当前声明；成员树新增或省略 `--tree` 时出现静默放行（fail-open），与 §2.5「任一篡改/工作树改写不报红则方案失败」的承诺相反，且计划夹具固定传 `--tree web`，这条路径不会被现有测试与 M372 捉到。
- **修改建议**：① 统一单源树解析 helper 给 review 与 verify 共用，优先级改为 **`--tree` > 当前声明（`atlas.solution.yaml` 的 members） > 最新报告 `review_scope.trees`（仅当没有任何显式/声明来源时的回退，且必须逐树过 `validate_scope_trees`） > `[.]`**；② verify 把**解析后的完整树集**（不是仅用户原始 `--tree`）以 `--tree` 逐项下传 `atlas review`，或在 `atlas review` 中间放进同一 helper 的「最新报告回退」分支，二者不得各写一套；③ 增加拓扑变更保险：若 `atlas.solution.yaml` 声明的成员路径不全在解析出的树集内 ⇒ exit 2 点名（fail-closed），不让成员静默失封；④ 测试与变异钉补两条：「首份 v2 报告后不带 `--tree` 且根仓同时有改动、成员仓也有暂存改动 → review 必须覆盖成员路径（或响亮拒绝），finish 不得 PASS」「solution 新增成员后不带 `--tree` 跑 verify → 必须 errok 拒绝或纳入」；M372 扩展为覆盖「推断树集下传」而非只覆盖 `--tree` 参数透传。

## Major

### M1 · report 侧 `review_scope.files` 未与 `sha256`/manifest 绑定：manifest 补了自检，报告没有

- **定位**：RFC §2.1 规则 7（`load_manifest` v2 自检）与规则 8（validator 只校验 `report.schema_version`、`report.trees == manifest.trees`、`report.sha256 == manifest.scope_sha256`）；§2.3 `validate_review_report` 行；对照 `scripts/validate_review_report.py:206-225`、`_support/review_policy.py:393-449`（只验形态/计数，不重算报告自身摘要）。
- **现象**：把 `review.json.review_scope.files[i]` 的 `sha256` / `tree` / `base_sha256` 改掉（或删一条）而保持 `review_scope.sha256` 不变，`validate_review_report --scope-manifest` 仍 PASS：manifest 自洽、`report.sha256 == manifest.scope_sha256` 成立，但报告声明的逐文件锚与 manifest 已脱钩。后续 `_scope_matches`、`_scope_drift`、`review_closure`、继承读的都是报告里的 `files`。
- **影响**：r1-A C1 同类的「锚被篡改而校验全绿」在报告侧仍开口子；报告与清单两套文件锚可以让报告形态门绿灯而实际记录与 manifest 不符（此后面几个门多数会因整体摘要不符 fail-closed，但**validator 这一形态门本身会假 PASS**，且 `review_closure` 只读 findings 文件更无从察觉）。
- **修改建议**：规则 8 与 §2.3 validator 行补一句：v2 报告校验 `scope_digest(report.review_scope.files, schema_version=2) == report.review_scope.sha256`（或在 `--scope-manifest` 时等价断言 `report.files == manifest.files`）；`review_policy.validate_v4_report_fields` 同步；§2.5 篡改用例加一条「改 `review_scope.files[].base_sha256/tree` 保持 `sha256` → 必须 FAIL」，并给 `report.files` 自检加变异钉。

### M2 · v1 prior 轮的删除条目在升级后无法继承/闭环的语义未定义

- **定位**：RFC §2.3 `atlas_review` 行（`:130`「继承比较完整锚（`sha256`+`base_sha256`+`tree`，`prior_round_scopes` 完整锚）」）、`cli_review_convert` 行（`:132`「继承核验比完整锚…缺任一即拒」）、`review_closure` 行（`:138`「v1 prior 只比 `sha256`」）；对应 `_support/review_scope_core.py:236-274`、`scripts/atlas_review.py:549-579`、`scripts/cli_review_convert.py:312-325`。
- **现象**：r1 为 v1 报告（旧格式无 `tree`/`base_sha256`）且审过一个删除路径（`sha256="absent"`）；升级后 r2 走 v2，`_inherit_prior_scope` 拿 v1 prior 锚（`base_sha256` 缺、`tree` 缺）与当前 v2 条目（`base_sha256=<hex>`、`tree="."`）比较必然不匹配 ⇒ 该路径不被继承、须重新列入实审；若操作者没再审，`finish` 会 `scope_stale` 永久点名。RFC 只写了「缺任一即拒」这一种方向，未写明「升级跨越 v1→v2 轮时，未变化的删除路径必须重审」这一行为，也未定 `prior_round_scopes` 对 v1 条目返回什么键值（`base_sha256: None`？）。
- **影响**：升级后的首个 r≥2 轮如果前轮有删除路径，会出现无法解释的必审清单/收口红；实现者若为「兼容」退回只比 `sha256`，又把 r1-B C3（r2 删除内容换代被洗）放回来。
- **修改建议**：在 §2.3/§2.4 写死：`prior_round_scopes` 对 v1 条目返回 `{"sha256": <hex|absent>, "base_sha256": None, "tree": "."}`；v1→v2 继承时 `base_sha256=None` 视为「前轮无删除内容锚」⇒ 不继承（必须重审，fail-closed），并在升级须知写明「升级后首轮若前轮含删除路径需把它列回实审集」；`cli_review_convert` 的继承核验同口径。补一条 v1 删除 prior + v2 current 的回归用例，并明确禁止回退成只比 `sha256`（与 M371 的语义一致）。

## Minor

- **m1 · 三处尾行锚偏 ±2**：`review_scope_core.py:174-196` 实到 `:194`；`workflow_finish.py:138-229` 实到 `:227`；`change_set.py:176-205` 实到 `:204`。落刀时顺手改到实值，避免复核定位漂移。
- **m2 · `scope_digest` 归属列表漏两处**：除 §2.1 规则 6 列的 5 处，还有 `review_scope_core.py:310`（`baseline_begin`，必须保持 v1）与 `tests/test_workflow_progress.py:362`（夹具，v1 默认）。请把前者显式列进「保持 1」，避免实现者为统一而改默认。
- **m3 · 规则 2 与规则 1/5 的例外没写在一句里**：规则 1 允许 `head="INDEX"`、允许 `base=""` 与 §2.4 unborn HEAD 写 `""`，而规则 2 写「解析 `base_ref`/`head_ref` → 40-hex；失败点名 `tree/ref` exit 2」。请改成「`head_ref=="INDEX"` 时 `head` 保持字面 `"INDEX"` 不解析；`base_ref==""` 或 `HEAD` 处于 unborn（`rev-parse --verify HEAD^{commit}` 失败且 `rev-parse --symbolic-full-name HEAD` 为符号引用）时写 `""`；其余解析失败 exit 2」，并给「畸形 base/含 `-` 开头」与「unborn 写 `""` 不 exit 2」两组用例。
- **m4 · `build_manifest` 消费侧固定方式与 `trees` 元素形状未定**：规则 10 只写生成签名，但 `_scope_matches`/`_scope_drift`/`current_scope_anchor` 需要「不 re-pin、直接用 `scope.trees` 的钉住 OID」重建；且 `trees=[...]` 元素是树根字符串还是带 refs 的 dict、`pin_trees` 是否先于 `_inherit_prior_scope` 调用（继承要在当前轮固定 base 之后才能算 `base_sha256`）都没写。补一句接口约定（建议 `pin_trees(root, tree_specs, refs) -> trees` 先产 `trees`，`build_manifest(..., trees=<manifest trees>, pin_refs=False)` 消费侧复用），避免实现者误把消费侧也 `rev-parse` 一遍。
- **m5 · worktree 模式无 `--base` 遇删除的新错**：规则 5「`base==""` 时不产生删除条目；若遇到删除则 `ScopeError`」使 `review_scope.py manifest`（默认 `--hash-source worktree`、不传 `--base`）审删除路径时从「返回 `absent`（第一块行为）」变成 `ScopeError`。请写进 §2.3 `review_scope.py` 行并在报错文案里提示「删除路径请传 `--base <ref>`」；否则判你会被当成「单仓删除修复回退」。
- **m6 · §2.5:155「划在后续」会被后置扫描器报 WARN**：`UNREGISTERED_RE` 命中该行（反方叙述里的既有边界描述，非承诺）；改成「属 Phase 2 未落地」即可消噪，避免落刀轮门账被误判为未登记后置。
- **m7 · `shared/gates.md` 行 54 未列入改动面**：v2 形态与 report↔manifest 对账实际改 `validate_review_report` 门判据（行 54），§3 只写 55/58/59。把行 54 连同 `test_review_report.py` 用例数占位一并列入。
- **m8 · D156 / 触发面仍缺原始输出**：§4.5「三态=单案修复（无留出集）」+ QUEUE 观察行（owner/补验期限/升室/出室/车道）齐全，本评审确认该案为新能力扩展、**确无可行留出集**（成立）；但「触发面核对」仍写「落刀轮附 `git diff --name-only` + `closeout_derive.py` 原始输出」，且 §4 的 `atlas eval host` Tier A 只写「必跑或说明无法跑」。落刀轮必须在 §4.5 实际贴两条命令原始输出与 Tier A 结果（或明确豁免边界），否则 r1-B M7(3) 仍只算部分处置。

## 建议（处置）

1. **先修 C1 与 C2 再进入落刀轮**（两处都是「一小段文」的写死，但它决定锚点是否能被证明）：
   - C1：规则 2 拆「同报告复算（用钉住 OID）」与「跨时间漂移检测（current 侧用当前 HEAD/最新轮 base）」两类，`_scope_drift`/`current_scope_anchor` 的 current 基线与 `review_scope_drift` 记录字段（`prior_base_sha256`/`current_base_sha256`）同批写明；把 §2.5 第 3 条变成可执行断言并补钉。
   - C2：树解析收敛单源 helper 并改优先级（`--tree` > 当前 solution 声明 > 最新报告快照回退 > `[.]`）；verify 把解析后的完整树集下传 review 或共用同一 helper；新增成员不在树集内 ⇒ exit 2；补「不带 `--tree` 根+成员同时有改动」与「新增成员」两条用例/M 钉。
2. **Major 两条补文**：M1 在规则 8/validator 增加 `scope_digest(report.files, v2) == report.sha256`（或 `report.files == manifest.files`）并对 `files` 篡改加用例；M2 写死 v1 prior 删除条目的 `{sha256, base_sha256: None, tree: "."}` 语义与「必须重审」行为，并写进升级须知。
3. **Minor 顺手收口**：锚点 ±2、`scope_digest` 归属补 `baseline_begin:310`、规则 2 例外句、`trees` 接口与 pin 顺序、worktree 无 base 遇删除指引、§2.5:155 措辞、`gates.md` 行 54、落刀轮触发面/Tier A 原始输出。
4. **保留**：维护者三项拍板、v1 只读兼容双分支、`base` 钉 OID 防 ref 漂移、`executor=cli` 多树 fail-fast、`--show-toplevel` 树根等值校验、gitlink 过滤、`validate_scope_trees` 单源、M365–M376 钉子与新旧夹具三层同步计划；这些方向正确，无须返工。

## 总体判断

**不通过（r2 需定向修订后进入 r3 复核）**。r1 的两路 Critical（A-C1/C2、B-C1/C2/C3）与绝大多数 Major/Minor 已被实质处置、维护者三项拍板被尊重、事实锚点基本准确、证伪命令与三态留出已可复算；但 r2 自己新引入两处会破坏核心承诺的设计矛盾：删除基线锚在 progress/closure 的 current 侧 base 未定且与「一律用钉住 OID」冲突，导致删除漂移判据恒等、§2.5 第 3 条不可达（C1）；verify 以历史报告快照压过 solution 声明且不保证把推断树集下传 review，成员暂存改动可在主夹具场景绕过封口（C2）。这两处均为限定句段的写死修复，补齐 M1/M2 与各项 Minor 后可通过。
