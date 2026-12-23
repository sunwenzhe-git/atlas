# REVIEW-20261223-04-b-r5 · RFC-20261223-04 r5 复核（B 路）

> 轮次 r5 · scope_mode `proposal` · 审查者 B 路（只读，fresh context，未改任何文件） · 冻结输入：[RFC-20261223-04](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261223-04-multi-repo-review-scope-trees.md)（r5 草案，257 行） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交的「第一块：单仓删除路径解析」修复（17 改 + 10 未跟踪）
> 仓根：`/Users/sunwenzhe/Desktop/atlas`；下列 `path:line` 均相对此根，以工作树为准。

## 独立复述

**（A）方案提议做什么。** 在维护者三项拍板（全链多树、新报告全走 scope 契约 v2、树来源只认显式 `--tree` 或 `atlas.solution.yaml` 的 `members[].path`）下，把 v4 内容封口从「单根索引」扩为逐树模型：`scope-manifest.json` 升 `schema_version: 2`，新增 `trees[]`（每树钉 40 位 `base`/`head` OID、统一 `hash_source`），`files[]` 每项带 `tree`，删除条追加 `base_sha256`；v2 摘要收敛为纯函数 `manifest_digest(trees, files)`（`review_round` 入摘要），`build_manifest` 在算摘要前打标，消费侧重建时按路径携带该字段复现摘要。树集合由单源 `resolve_review_trees` 解析（显式 `[.]∪explicit` ＞ solution 声明 ＞ prior 快照回退 ＞ `.`），纯结构/现场两层校验；`atlas_review`/`review_scope.py`/converter/validator/`verify`/`finish`/`progress`/`closure`/`bug_backflow` 全部按树对齐，index 报告的删除 current 侧按四态处理，`executor=cli` 多树启动前 exit 2，并给出升级须知、证伪条件、M365–M386 与 D156/QUEUE 观察行。

**（B）按文档现有系统如何工作。** 现行封口内核是单根单树：[review_scope_core.py](file:///Users/sunwenzhe/Desktop/atlas/_support/review_scope_core.py#L66-L105) 只对当前根跑 `git status`，`:108-159` 只 `git show` 当前根，`:174-194` 清单只有一组 `root/base/head/hash_source`，`:162-171` 摘要只哈希 `path+sha256+hash_mode`，`:197-214` 的 `load_manifest` 无自检，`:217-233` 的 `verify_manifest` 只比 `sha256`。消费链同构：[atlas_review.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_review.py#L895-L928) 先 `build_manifest`、再在 `:919-921` 给每条补 `review_round`（round 1 也写），[cli_review_convert.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/cli_review_convert.py#L300-L327) 从 **manifest** 读该字段并用 `scope_digest` 核摘要；[atlas_workflow.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_workflow.py#L1337-L1360) 的 verify 前置与 `:1260-1282` 下传无 `--tree`；[workflow_finish.py](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L138-L227)、[workflow_progress.py](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_progress.py#L134-L233)、[change_set.py](file:///Users/sunwenzhe/Desktop/atlas/_support/change_set.py#L42-L44)、[review_closure.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/review_closure.py#L391-L447) 全部按根仓枚举；[bug_backflow.py](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L305-L325) 的 `source_snapshot` 只跑根仓 `diff --cached --raw`，且 `artifact_paths`（`:810-818`）不含 `.atlas/tasks/**`。工作树已先修单仓删除路径（`--no-renames`、保留非 `??`、`entry_for` worktree `base`、`_inherit_prior_scope` 传 `status_map`），`shared/solution.md:24,133` 声明成员目录 untracked、Phase 2 baseline/freshness 未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| `HEAD = ae9f6ed`、RFC 257 行、工作树含第一块修复与 8 份评审稿 | ✅ | 17 改 + 10 未跟踪 |
| §1.3 第一块修复逐项 | ✅ | `review_scope_core.py:74-77,98-99,126-134`、`atlas_review.py:484-497`、`workflow_finish.py:101-109` |
| `review_scope_core.py` 锚 `:40-55 / :66-105 / :108-159 / :162-171 / :174-194 / :197-214 / :217-233 / :236-274 / :306-307` | ✅ | 逐条命中 |
| step 4 现状 `build_manifest:916-918` + 事后 `review_round:919-921` + 落盘 `:922` | ⚠ | `:921` 对，但「删 `:925-928` 循环」写错（该处是 detail/继承文案）→ m1 |
| `seal_bug_anchor` 调用 `:1005` | ⚠ | 实际 `:976`（HEAD `:970`）；`_write_worktree_staleness` 定义 `:604`/调用 `:969` 正确 → m1 |
| `_latest_prior_entries`/`prior_round_scopes` 调用 `:543`；converter `:318` | ✅ | r4-A m1 已改对 |
| `workflow_finish.py:138-227 / :691-707 / :710 / :352-356 / :1069` | ✅ | 逐条命中 |
| `workflow_progress.py:111-123 / :134-233 / :225-232 / :292 / :341-400` | ✅/⚠ | `:292` 应写 `_get_staged:287-292` |
| `change_set.py:42-44（git -C）/:67-96 / :128-149 / :176-204 / :266-279` | ✅ | 与拟改点吻合 |
| `review_closure.py:71-78 / :391-447`；`bug_backflow.py:263-325 / :862-903 / :964 / :454-560` | ✅ | `analyze_impact:454` 确为根仓 diff + `select_specs` |
| `artifact_paths` 已覆盖 `.atlas/tasks/**` | ❌ | `:810-818` 仅需求落点 4 项 + documents；`.atlas/tasks/**` 是 RFC-05 §2.2 新增 → M1 |
| `review_policy.py` 纯 stdlib；`validate_v4_report_fields` 按 `1 ≤ rr < round` 判继承 | ✅ | `:433-441` |
| 契约锚 `gates.md` 54/55/58/59、`independent-review.md:74/196-207/262`、`closeout.md:154`、`solution.md:24,133` | ✅ | 逐条命中 |
| 只读包装器现状 | ✅ | `test_guarded_continuation.py:403` deny `-C`；`:408-412` 无 `--raw`/`show-toplevel`；Windows `:622-627`；p2 同缺 |
| 最大变异号 M364；M365–M386 未占用；RFC-05 用 M387–M389 | ✅ | 不撞号 |
| `load_manifest_lenient` 对缺文件的行为 | ⚠ | `solution.py:3627-3636` 文件不存在即 `SolutionError` ⇒ §2.2 #1 ② 字面落刀击穿普通仓 → C1 |
| 修前红证机制 | ✅ | `entry_for:146-156` index 失败且状态非 `D` ⇒ 必抛「index 中文件不存在」 |
| `atlas_review --dry-run` 的 review_scope 命令（`:907-908`）无 `--tree` | ⚠ | 落刀需按解析树透传 → m11 |
| 维护者三项拍板 | ✅ | 全链多树/全 v2/显式树来源；prior 仅延续回退、不扫 `.gitmodules` |
| D156/车道 + QUEUE 观察行 | ✅ | 五要素齐全 |
| #118 协调边界 | ⚠ | 不动 `analyze_impact`/冲突 id/决策写入已写明；「沿用 `artifact_paths`」与 HEAD 不符（M1）、成员路径进回推后的语义面缝隙未写（M2） |

## r4 意见处置核验

| r4 编号 | r5 处置 | 结论 |
|---|---|---|
| r4-A C1 / r4-B C1（`review_round` 链未闭合） | 规则 4/6/7/8/9 全链写死（manifest↔report 同值 files、shape 只验正整数、report 层验 `≤ round`、rr 入摘要、verify 重算内容字段 + 携带 rr 合成摘要、step 4 唯一序列、黄金向量、M384） | ✅ 实质闭合，摘要可达且可复现 |
| r4-A M1（删除条提交后落 `missing` / v2 index 不收 clean 缺失） | 规则 5 index 补「非 D 且 `show <base>` 成功 ⇒ 删除」；progress/finish `missing` 四态；证伪 ⑥；M368/M385 | ✅ 闭合（③/④ 判别手段未写死 → m7） |
| r4-B M1（路径复活误判对象不可判） | 四态 ② 写死「索引/工作树存在 ⇒ 按内容比」；证伪 ⑥ 补「删→提交→同路径新增暂存」 | ✅ |
| r4-A M2（证伪 ③ `--dir` 不可满足） | ③a/③b 拆分；② 括注；validator `--dir` 只报告自检 | ✅ |
| r4-A m1–m11 | `:543` 已改；规则 7 措辞、规则 4 载体、shape 值域层、候选前 `pin_trees`、去掉假 `--tree` 指引、树来源、⑥ 边界、solution 缺席与 prior 交互、M380 补范围 ref、删「5 处」计数 | ✅/⚠ 大部闭合；`:925-928`/`:1005` 锚点仍错（m1）、v1 调用点漏 progress `:230`（m6） |
| r4-B m2–m9 | `current_scope_anchor(head/base)` + `current_scope_hash` 薄包装、`--tree .` 脏改/交集 exit 2、升级须知编号、`tree_path_mode`、`seal_bug_anchor`/staleness 透传、② 括注、术语/计数、`load_manifest(root=)` 仅 v2 强制 | ✅ 全部落字（m3 保护边界 → M3） |
| #118 协调（新增行） | 只扩逐树枚举、不碰 `analyze_impact`；先合 #118 或同批合流；证伪 ⑨ 同判据 | ⚠ 方向对；排除口径事实错 + 用例双归属（M1）、语义面缝隙（M2） |
| r4 保留项（拍板/单源解析/全量下传/单一摘要/v1 分支/树排除/`-C`/白名单/变异钉/D156） | 全部保留 | ✅ |

## Critical

### C1 · `resolve_review_trees` 把「无 `atlas.solution.yaml`」当 `SolutionError → exit 2`，普通清单仓主路径全灭

- **定位**：RFC §2.2 #1 ②（`:126`「`load_manifest_lenient` 只读；`SolutionError`/空 members/非法 path → exit 2」）对照 `_support/solution.py:3627-3636`：文件不存在即抛 `SolutionError("未找到 …")`。
- **现象与场景**：该 helper 是 `atlas_review`/`verify`/`review_scope.py`/`finish`/`progress` 的**无条件入口**；主消费形态恰是「普通清单仓 + 根内成员仓」（§2.5 自述），它没有 `atlas.solution.yaml`。按字面 `try/except SolutionError: die(2)`，每个普通仓的 `review --staged`、`verify`、`review_scope.py manifest` 都 exit 2，多树能力走不到。
- **影响**：主链首跑 100% 阻断，且正打 #117 点名的主流形态；是默认分支，不是边界。
- **修改建议**：写死两分——**文件不存在 ⇒ 视为无声明**，回落 ③/④；**仅文件存在且解析失败/members 空/`members[].path` 非法 ⇒ exit 2 点名**。补用例：无 `atlas.solution.yaml` 的普通仓解析为 `[.]`。

## Major

### M1 · 「沿用 `artifact_paths`（`.atlas/tasks/**`…排除）」与 HEAD 不符，且与 #118 双所有权

- **定位**：RFC §2.3 `bug_backflow` 行（`:155`）、§3（`:220`）；事实 `bug_backflow.py:810-818` 的 `artifact_paths` 不含 `.atlas/tasks/**`；该排除是 RFC-05 §2.2 的 `exclude_prefixes`。
- **影响**：按「沿用」落刀则证伪 ⑨ 自红；自建一套则与 #118 形成双口径分叉。§3 要求的「`.atlas/tasks/**` 不入 `implementation_files`」用例与 RFC-05 §4.1 在同一节点扩断言重复登记。
- **修改建议**：改为「HEAD **未**排除；本 RFC 复用 #118 落地的 `exclude_prefixes`」，合流签名写死 `source_snapshot(root, mode, base, artifact_paths, *, trees=None, exclude_prefixes=None)`；该用例归 #118 既有节点，RFC-04 只补「成员暂存 + 报告未审 `web` ⇒ 点名」多树链路用例；升级须知写明两批各重推一次 `source.sha256`。

### M2 · 成员路径进 `implementation_files` 后 `analyze_impact` 仍只跑根仓 diff：成员-only 改动只得一条 generic 待签冲突

- **定位**：RFC §2.3（`:155` 产出 root-relative 成员路径）、§2.7（`:199` 不改跨仓影响面）；事实 `bug_backflow.py:454-460`：`_diff_text(root, …, implementation_files paths)` + `select_specs(root, paths=…)` 对根仓 `git diff --cached -- web/src/x.py` 为空 ⇒ 落到末尾 `if not impacts: add_pending("改动未命中 spec paths…")`。
- **影响**：可签、非死锁；但文案指错方向，`select_specs`/`_doc_files` 对成员路径语义面为零——等于宣称「已纳入回推」却只做记账；§2.5 ⑨ 未覆盖此形态。
- **修改建议**：明写边界（推荐）：「成员实现 diff 的语义影响面不在本 RFC；成员路径只进 `implementation_files` 与 `validate_review_anchor` 覆盖对账，代价 = 成员-only 改动 1 条 generic 待签冲突」，补断言；不要把 `_diff_text`/`select_specs` 按树扩展（会重划 #118 边界）。

### M3 · `--tree .` 漏成员保护只对声明成员生效，与 §2.5 ⑦「不得静默失封」表述不符

- **定位**：RFC §2.2 #3（`:133`）、§2.5 ⑦（`:185`）。
- **现象**：#117 取证形态是无声明面的普通清单仓，拍板 #3 又禁自动发现 ⇒ ⑦ 的保护在该形态恒不触发；用户 `verify --tree .` 后成员暂存改动不在封口面，正是要防的静默失封。
- **修改建议**：§2.2 #3/§2.5 ⑦/升级须知统一写：「未声明成员不可发现（拍板 #3）；普通仓首跑须显式 `--tree <member>`，首份 v2 报告后由 prior 回退兜底；`--tree .` 保护仅覆盖 `atlas.solution.yaml` 声明成员」，⑦ 断言限定「声明成员」。

### M4 · §2.5 ① 的 post-fix 判据命令缺 `base/head`，删除条不可复算

- **定位**：RFC §2.5 ①（`:179`）`build_manifest(..., hash_source='index', pin_refs=True, round_no=1)` 对照 §4.5 修前红证（`:237` 明确 `base='HEAD', head='INDEX'`）与规则 2/8。
- **现象**：未给 `base/head` 实参且 spec 无 `base_ref/head_ref` ⇒ `base=""`，夹具中暂存删除的 `base_sha256` 不可得，命令要么报错要么产不出断言形态。
- **修改建议**：与 §4.5 对齐补 `base='HEAD', head='INDEX'`；或写死「`pin_trees=True` 且 spec 未带 refs 时 index 缺省 `base_ref=HEAD`/`head_ref=INDEX`」，二选一并同步规则 2。

## Minor

- **m1 · 锚点**：`seal_bug_anchor` 调用应为 `:976`（HEAD `:970`），现文 `:1005` 出现在 §1.2/§2.3/§3/§5；「删 `:925-928` 循环」应为 `:919-921`；`_get_staged` 写 `:287-292`。
- **m2 · 规则 8 公式**：`(review_rounds or {}).get(path, round_no)` 在 `round_no=None` 且 `review_rounds` 给出时会写 `review_round: null`。改为「仅 `round_no` 非 None 时写缺省；命中 `review_rounds` 写来源轮；皆无 ⇒ 省略」。
- **m3 · 黄金向量措辞**：`:109`「round 2 继承两条：一条 `rr=1`、一条 `rr=2`」自相矛盾（`rr==round` 非继承）。改为「round 2 清单两条：继承条 `rr=1`、本轮条 `rr=2`」。
- **m4 · progress「不调 `entry_for`」过宽**：worktree 源仍需逐文件读盘、index 源走 `show`。改为「不调 `build_manifest`（会触发 `git status`）与 `ls-files` mode 探测」。
- **m5 · `missing` 集措辞**：「仍暂存 `D`」与「从 staged 消失」互斥，改为「树索引仍为 `D`（若还在暂存面则由 `recorded∩staged` 分支覆盖），或索引与 `HEAD` 均无，或 worktree 已生效删除 ⇒ 满足」。
- **m6 · 规则 6 v1 调用点**漏 `workflow_progress:230` 的 v1 快速路径——v2 换 `manifest_digest` 时不得连带换掉。
- **m7 · 四态 ③/④ 判别未写**：`git show` 因「路径不在树内」失败 vs 对象缺失/rc126 需分类，否则浅克隆会被 ③ 误判 fail-open。写死「先判 ② 存在性，再按失败原因判 ④」。
- **m8 · ③ 的「最近报告」读面未指定**：`review.json` 与 `findings/<unit>.r*.json` 最新轮可能不同，写死一个。
- **m9 · `scope_unavailable` 恢复路径未写**：补「显式 `--tree` 或修 solution 声明后重跑 verify」。
- **m10 · 缺 CLI 级默认 v2 断言**：`review_scope.py manifest` 漏传 `trees` 会静默产 v1；补「无 `--tree` 输出 `schema_version=2`」。
- **m11 · dry-run 透传**：`atlas_review.py:907-908` 的 review_scope 命令按解析树逐项拼 `--tree`。

## 建议（处置）

1. **先修 C1**（一行口径）：`resolve_review_trees` 区分「无 `atlas.solution.yaml`」与「声明文件坏」，前者回落 ③/④；补普通仓 `[.]` 用例。这是唯一仍在主链首跑阻断的残留。
2. **再收 M1–M4**（均为写死口径/补断言，不返工架构）：`bug_backflow` 排除改为复用 #118 `exclude_prefixes` 并去掉重复用例归属；成员路径语义面边界 + generic 冲突代价写进 §2.3/§2.7；`--tree .` 保护边界限定声明成员并同步 ⑦；§2.5 ① 补 `base/head`。
3. **顺手收 m1–m11**：锚点、规则 8 公式、黄金向量措辞、progress 措辞与 v1 调用点、四态 ③/④ 判别、prior 读面、恢复文案、CLI 默认 v2 断言、dry-run 透传。
4. **可逆性补一句**（升级须知）：新报告产 v2 后旧版副本读它响亮 FAIL；回滚 = 重装旧版 + 未消费 v2 报告重审或前向修复，不提供双版本读面。
5. **保留不动**：维护者三项拍板；单源 `resolve_review_trees` 优先级与不扫 `.gitmodules`；`manifest_digest` 单一规范 JSON + 黄金向量 + rr 入摘要闭链；`entry_for(schema_version)` v1/v2 分派与 v1 逐字保留；`load_manifest` 自检/`verify_manifest` 四字段 + rr 携带；删除四态与 index 已提交删除口径；`tree_excluded_prefixes` 树内相对坐标、全 `cwd` 无 `-C` 与白名单三模板；converter/validator report↔manifest 全等；`current_scope_anchor(head/base)` + 薄包装；M365–M386 与三层测试/夹具/门册同步；D156 三态与 QUEUE 观察行。

## 总体判断

**修后通过（不重开维护者三项拍板与整体架构）。** r4 双评的 C1、M1/M2 与全部 minors 已被 r5 实质处置：`review_round` 的写入时机/载体/重建链闭合（`build_manifest` 先打标、消费侧携带复现、黄金向量、M384）；删除条「提交后落 `missing`」与「路径复活」四态写死；证伪 ③ 按输入面拆分且 `--dir` 边界如实声明。唯余一处阻塞性口径：`resolve_review_trees` 把「无 `atlas.solution.yaml`」当 `SolutionError → exit 2`，会让普通清单仓主路径全灭（C1，一行修净）；另有 4 项 Major（`bug_backflow` 排除口径与 HEAD 不符、成员路径与 `analyze_impact` 的缝隙、`--tree .` 保护边界、证伪 ① 缺 `base/head`）与 11 项 Minor，均可落刀时顺手修或补一句断言。修净 C1 即可落刀。
