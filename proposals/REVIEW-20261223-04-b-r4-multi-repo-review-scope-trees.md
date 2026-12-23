# REVIEW-20261223-04-b-r4 · RFC-20261223-04 r4 复核（B 路）

> 轮次 r4 · scope_mode `proposal` · 审查者 B 路（只读，fresh context，未改任何文件） · 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（r4 草案，258 行） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交的「第一块：单仓删除路径解析」修复与新增测试
> 仓根：`/Users/sunwenzhe/Desktop/atlas`；下列 `path:line` 相对此根，均以工作树为准。

## 独立复述

**（A）方案提议做什么。** 在维护者 2026-12-23 三项拍板下（全链支持多树、新报告一律 scope 契约 v2、树来源只认显式 `--tree` 或 `atlas.solution.yaml` 的 `members[].path`，不做 `.gitmodules` 自动发现），把 v4 内容封口从「清单根单索引」扩为逐树模型：`scope-manifest.json` 增加 `trees[]`（每树钉 40 位 `base`/`head` OID 与统一 `hash_source`），`files[]` 每项带 `tree`，删除条目追加 `base_sha256`；v2 摘要在 `review_policy` 中收敛为单一 `manifest_digest(trees, files)`（规范 JSON 字节，删 `scope_digest` 的 v2 分支）；`build_manifest`/`entry_for` 按 v1/v2 分派，生成侧固定为「`pin_trees` 一次 → 继承 → `build_manifest(pin_refs=False)`」，消费侧一律 `pin_refs=False`。树解析统一到 `resolve_review_trees`（显式 `[.]∪explicit` ＞ solution 声明 ＞ prior 报告快照回退 ＞ `.`），纯结构校验与现场校验分层，删除 current 侧在 progress/closure 写三态（index 报告比 HEAD、已提交删除按 sha、不可判 fail-closed），`atlas review`/`review_scope.py`/converter/validator/`verify`/`finish`/`progress`/`closure`/`bug_backflow` 全部按报告树或解析树对齐，`executor=cli` 多树启动前 exit 2，只读 git 包装器新增 `--raw` 与 `rev-parse --show-toplevel` 模板且 progress 可达路径全部 `cwd` 无 `-C`。

**（B）按文档现有系统如何工作。** 现行封口内核是单根单树：`_support/review_scope_core.py:66-105` 只跑当前根 `git status`，`:108-159` 的 `entry_for` 只跑当前根 `git show`，`:174-194` 的 manifest 只有一组 `root/base/head/hash_source`，`:162-171` 的 `scope_digest` 只哈希 `path+sha256+hash_mode`，`:217-233` 的 `verify_manifest` 只比 `sha256` 且不自检摘要，`load_manifest:197-214` 只查 `files[]` 的 `path`/`sha256` 存在性。消费链同构：`scripts/atlas_review.py:895-928` 的 step 4 用 `build_manifest(hash_source="index")` 后**在 `:925-928` 再给每条 `files[]` 补 `review_round`**，`_inherit_prior_scope:549-579` 只比 `sha256`，`scripts/atlas_workflow.py:1337-1360` 的 verify 前置与 `:1260-1282` 的 `build_verify_review_cmd` 无 `--tree`，`_support/workflow_finish.py:138-227` 的 `_scope_matches` 只取根仓 `staged_files(root)`，`_support/workflow_progress.py:134-233`、`_support/change_set.py`、`scripts/review_closure.py:391-447` 全部按根仓枚举；`scripts/cli_review_convert.py:301` 从 **manifest 的 `files[].review_round`** 判定本轮/继承，`_support/review_policy.py:433-440` 校验其值域。只读包装器（`tests/test_guarded_continuation.py:403`）对所有 `-C` 直接 deny，模板只有 `diff --cached --name-only[--no-renames] --diff-filter=ACDMRT -z`、`rev-parse --verify HEAD`、`show <SPEC>`（`:408-412`），无 `--raw`、无 `--show-toplevel`。`shared/solution.md:24,133` 声明成员目录 untracked 且不改根仓 `git status`，Phase 2 baseline/freshness 仍未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| `HEAD = ae9f6ed`；工作树含第一块修复与测试（未提交） | ✅ | `git status` 17 改 + 7 未跟踪（RFC + 6 份评审稿）；`review_scope_core.py:66-105` 已带 `--no-renames` 与非 `??` 保留、`:126-134` worktree base 删除、`atlas_review.py:489` `_staged_paths` `--no-renames`、`workflow_finish.py:101-109` 同 |
| `_support/review_scope_core.py` 锚 `:40-55 / :66-105 / :108-159 / :162-171 / :174-194 / :197-214 / :217-233 / :236-274 / :306-307` | ✅ | 逐条命中（`scope_digest` 实为 162-171，r4 已采 r3 校正） |
| `scripts/atlas_review.py` 锚 `:895-928 / :345-368 / :484-497 / :534-579 / :540 / :582 / :604` | ✅ | `staged_candidate:345`、`_staged_paths:484`、`_latest_prior_entries:540`、`_write_worktree_staleness:604` |
| `scripts/atlas_workflow.py` 锚 `:1260-1282 / :1337-1360 / :1799-1826` | ✅ | `build_verify_review_cmd:1261`、`cmd_verify:1337`、`_has_staged_changes:1799`、`_worktree_drift:1808` |
| `_support/workflow_finish.py` 锚 `:138-227 / :691-707 / :710 / :1069` | ✅ | `_scope_matches:138`、`_worktree_dirty_paths:691`、`check_structure_freshness:710`、`_validate_finish_gates` 内 `:1069` 调 `check_structure_freshness(root)` 无 trees |
| `_support/change_set.py` 锚 `:42-44 / :67-96 / :99-106 / :128-149 / :176-204 / :266-279` | ✅ | `_run:40-48`、`status_entries:66-96`、`unstaged_content_paths:99-107`、`excluded_prefixes:128-149`、`scope_paths:175-204`、`worktree_staleness:266-280` |
| `_support/workflow_progress.py` 锚 `:111-123 / :134-233 / :225-232 / :292 / :341-400` | ✅ | `_blob_digest:113`、`_scope_drift:134`、快速路径 `:225-232`、`_get_staged:287-292`、`progress_snapshot:341` |
| `scripts/review_closure.py:71-78 / :391-447` | ✅ | `current_scope_hash:71-78`；未暂存集合与 `latest_git_scope` 在 `:391-447` |
| `_support/bug_backflow.py:263-325 / :862-903 / :964` | ✅ | `_raw_entries:263`、`validate_review_anchor:862-903`（`:898-900` 用 `scope["files"].path` 比 `implementation_files`）、`:964` staged 快照无树参数 |
| `_support/review_policy.py:9-12 / :393-448`；纯 stdlib | ✅ | 仅 `hashlib`/`re`（:10-11）；`validate_v4_report_fields:393-448` |
| `scope_digest` 调用点（规则 6 归属） | ✅/⚠ | 实为 6 处：`review_scope_core.py:193`、`:310`、`cli_review_convert.py:326`、`change_set.py:274`、`workflow_progress.py:230`、`tests/test_workflow_progress.py` 夹具；r4「调用点归属（5 处）」计数口径不精确（列 4 处 v2 + 2 处 v1） |
| 修前红证路径（§1.2 / §4.5）成立 | ✅ | `entry_for` index 模式 `show :web/src/a.ts` 失败、status 非 D ⇒ `:156` 抛 `index 中文件不存在`，与输出一致（未另建仓复跑） |
| `shared/independent-review.md:74 / :196-207 / :262`；`shared/gates.md` 54/55/58/59；`shared/closeout.md:154`；`shared/solution.md:24,133` | ✅ | 逐条命中；closeout:154 确为范围审查手工步骤（步骤 2/3 为 `--from main --to 分支`），r4 §3 分模式两命令的修正方向正确 |
| `scripts/review_scope.py` `--base/--head` 现 help「只作人读，不参与 scope_sha256」 | ✅ | 与 r4 拟改 help 对应 |
| 只读包装器现状（r3-B C1 前提） | ✅ | `tests/test_guarded_continuation.py:403` `-C` deny；`:408-412` 无 `--raw`/`--show-toplevel`；Windows 分支 `:624-626` 硬编码 |
| 最大变异号 M364；M365–M383 未撞号 | ✅ | 实扫最大 M364（`tests/test_solution_requirement_create.py:408`），M365+ 未被占用 |
| 冻结后扫描（后置措辞） | ✅ | RFC 内 `后续再/暂时不/阶段 2/等条件成熟` 命中 0（该文件未入 `atlas_defer.py report --unregistered` 输出） |
| D156 留出三态 + QUEUE 观察行五要素 | ✅ | §4.5「单案修复（无留出集）」+ owner/补验期限 2027-01-31/升室/出室/【慢车道：契约/门禁面】齐全；触发面要求落刀轮贴原始输出 |
| **`review_round` 的现状（关键）** | ⚠ | `atlas_review.py:925-928` 在 `build_manifest` **之后**给每条 `files[]` 写 `review_round`（round 1 也写 `1`）；`cli_review_convert.py:301` 从 **manifest** 读 `review_round`；`review_policy.py:433-440` 按 `1 ≤ rr < round`（缺省/==round 记本轮）校验。与 r4 规则 4「仅 report/继承条目」、规则 9「`report.files == manifest.files`」、规则 8 的 step 4 序列冲突（见 C1） |
| 维护者三项拍板是否被尊重 | ✅/⚠ | 三项主口径落字；③ 保留一条「同一 unit 无显式/无声明时 prior 报告树延续回退」并在 §2.2 #1 声明不是发现来源、不扫 `.gitmodules`、优先级低于声明（r3-A m10 要求的形式）；可接受 |

## r3 意见处置核验

| r3 编号 | r4 是否处置 | 核验备注 |
|---|---|---|
| r3-A C-1（删除 current 侧不可读即漂移 ⇒ 已提交/范围删除必然误报） | ✅ 基本 | §2.3 progress/closure 改为 index 报告三态：HEAD blob 可读→比 `base_sha256`；不可读且索引/HEAD 均无（已提交删除）→按 `sha256`（`absent==absent` 不漂移）；不可判→fail-closed 点名 `tree/rel/base OID`；worktree/commit 删除条只比 sha、不做跨时间删除漂移，边界写明；补用例与 M368/M376。**但第三分支对「已提交删除后再在同路径暂存新内容」误判为对象不可判**（M1） |
| r3-A M-1（verify 只传非根树 ⇒ `--tree .` 逃生失效） | ✅ | §2.3 `atlas_workflow`：下传**解析后完整树集（含 `.`）**（`--tree .` 或 `--tree . --tree web`）；§2.2 #1 显式=`[.]∪explicit`；§2.5 ⑦ 与 M372 覆盖 |
| r3-A M-2（solution 成员缺席三处互斥 + paths 检查无落点） | ✅ | §2.2 #3 统一判据（声明来源 + 目录不存在/非 git + 无被审/覆盖/任务/prior 引用→跳过 WARN；其余 exit 2 点名）；paths 落点写清（`atlas_review` 读 cli.json 后、step 4 前复跑；verify/finish/progress/review_scope 各自入参）；§2.2 #7 与 §2.7 同口径 |
| r3-A M-3（双 v2 摘要 + 字节编码欠定） | ✅ | 规则 6：删 `scope_digest` v2 分支（`schema_version!=1` 抛错），v2 唯一 `manifest_digest`（规范 JSON + `sort_keys/separators/ensure_ascii`）+ 黄金向量钉两测试；纯函数放 `review_policy`；调用点归属列明。**但 `review_round` 入摘要带来重建链缺口（C1）** |
| r3-A M-4（生成侧 pin 双钉 / 继承基准） | ✅ 基本 | 规则 8 唯一序列：`pin_trees` 一次 → `_inherit_prior_scope(..., trees=trees)` 用同一 `trees[i].base` → `build_manifest(pin_refs=False)`；消费侧一律 `pin_refs=False`；混用拒绝；生成点只 `atlas review` step 4 / `review_scope.py manifest` |
| r3-A M-5 / r3-B m5（嵌套树排除坐标） | ✅ | §2.2 #6 树内相对坐标、只剔严格后代树根、不得剔祖先；规则 4 最长路径段前缀；`split_tree_path` 单源；嵌套用例 + M377 |
| r3-A M-6（solution 根范围 refs 默认回归未披露） | ✅/⚠ | §2.2 #4 + §2.4 ③ 已披露（同 ref 全树可解析、失败 exit 2 点名、单树出路 `--tree .`）+ 用例。**§5 称写入 §2.7，但 §2.7 正文未出现该条**（Minor m4） |
| r3-A m1–m13 | ✅/⚠ | m1 closeout 分模式两命令（§3）；m2 `current_scope_anchor` 坐标/返回写明、`current_scope_hash` 薄包装，**但签名漏 `head`（commit 报告）/v1 包装翻译**（Minor m2）；m3 closure v1 删除算法写死（不兼容→最新 v2 重审且锚吻合才放行，否则 `scope_drift`）；m4 `review_policy` 归属写明；m5 `_validate_finish_gates:1069`/`preflight_finish` trees 穿透 + 无报告回退写明；m6 `prior_round_scopes` 返回完整锚 dict + 两调用点同步；m7 `excluded_prefixes` 逐树、`.atlas/tasks/<unit>/` 仅根树；m8 progress 无报告回退/不可解析 `scope_unavailable` 写入；m9 validator `--root` 可选 + root 存在为目录 + fresh clone 升级须知；m10 prior 快照口径与文案；m11 gitlink 模式感知 helper（range 同滤）+ 160000；m12 T3 回答补入；m13 Windows 分支与 `_P1_SHOW_LINE` 受同步清单覆盖 |
| r3-B C1（现场层 `-C` / `--show-toplevel` 与只读包装器互斥） | ✅ | 规则 5/§2.2 #2：全部 `cwd=tree_root`、无 `-C`、无 `cat-file`；§2.4 白名单新增 `diff --cached --raw --no-renames -z`、`rev-parse --show-toplevel`，同步 shell/Windows/Python 两模板与 `_P1_SHOW_LINE`，P1 扩 v2 单树/多树、旧包装器反例、缺模板退保守不导 `finish`；`change_set` 树 helper 改 `cwd` |
| r3-B M1（`entry_for` 无 v1/v2 分派击穿 baseline/旧清单） | ✅ | 规则 5 按 `schema_version` 分派：v1 保留第一块（D→absent、无 `base_sha256`、base=="" 不报错）；v2 删除必带 64-hex `base_sha256`，worktree 无 base 遇 D 给 `--base <ref>` 指引；补 baseline 删除/v1 旧清单/worktree 无 base 用例与 M381 |
| r3-B M2（证伪 ② 并表不可满足） | ✅/⚠ | §2.5 拆为 ①–⑧：② 篡改 manifest→`verify`+`--scope-manifest`；③ 篡改 report→`--dir`+`--scope-manifest`；④ 不一致→`--scope-manifest`；⑤ v1 `--dir` 仍 WARN 对照。**② 未定义「篡改」是否含同步重算 `scope_sha256`**（若含，`review_round` 篡改只能靠 converter/validator 对账，verify 无法独立判，见 Minor m7） |
| r3-B M3（显式 `--tree` 聚合 + 有效成员被显式漏掉不 fail-closed） | ✅/⚠ | §2.2 #1 写死 `[.]∪explicit`；§2.2 #3 末句：「任务 paths/覆盖路径与有效成员根有交集且未被解析树集覆盖 ⇒ exit 2」。**漏了「暂存改动落在未覆盖成员根下」一项**（r3-B M3 原文含「暂存」，见 Minor m3） |
| r3-B M4（commit/range 删除当前侧基线） | ✅ | 明确按 `hash_source` 分流：index 做三态跨时间漂移；worktree/commit 只同报告钉 OID 复算、跨时间只比 `sha256`，边界写入；range 报告 hash_source 为 `worktree`（`atlas_review.py:916`）与之一致 |
| r3-B M5（`files[]` 键集 / `review_round` 未签 / `review_scope.schema_version`） | ✅/⚠ | 规则 4 列必需/可选键白名单；规则 6 把 `review_round` 入摘要、`status/size` 排除；规则 9 统一用 `review_scope.schema_version`。**但规则 4「仅 report/继承条目」与规则 9 及转换器读 manifest 的现实冲突，且重建链缺 `review_round` 传递（C1）** |
| r3-B M6（`bug_backflow` 只改对账基座、枚举仍根-only） | ✅ | §2.3 `bug_backflow`：`source_snapshot`/`_raw_entries` 增 `trees`，复用逐树 `diff --cached --raw --no-renames -z` helper（滤 gitlink + 树排除），产出 root-relative；补真实链路用例与 M382。`seal_bug_anchor` 的入参透传未点名（Minor m6） |
| r3-B M7（closure v1 prior 删除条口径矛盾） | ✅ | §2.3 closure：v1 非删除按 `tree=="."`+`sha256`；v1 删除视为不兼容，仅最新 v2 同路径条目且 current 锚与最新记录一致（已重审）才放行，否则发 `scope_drift`（`prior_base_sha256: null` + `current_base_sha256`）；两用例与 M376 |
| r3-B m1–m13 | ✅/⚠ | 锚点校正（m1）、规则 5 互斥消除（m2）、`head==""` 禁非 worktree（m3）、摘要字节规范（m4）、嵌套树坐标（m5）、`review_policy` 纯度与归属（m6）、纯结构词法校验（m7）、删 `scope_digest` v2（m8）、旧 `review_scope.py verify` 列入旧副本清单（m9）、finish 无报告回退（m10）、validator `--root`（m11）、Tier A 必跑 + §4.5 落刀轮原始输出（m12）、只读包装器同步含 Windows/Python 分支（m13） |

## Critical

### C1 · `review_round` 的写入时机、载体与 v2 摘要重建链未闭合：按规则 8「唯一顺序」落刀会让每份 v2 manifest 自检失败

- **定位**：RFC §2.1 规则 4（`:98`「`review_round` … 仅 report/继承条目」）、规则 6（`:107`「有则加 `{review_round}`… 入摘要防继承来源轮篡改」）、规则 7（`:112`「`load_manifest` 自检 `manifest_digest(trees, files) == scope_sha256`」）、规则 8（`:114-117` 唯一序列与 `build_manifest` 签名无 round 入参）、规则 9（`:118`「`report.files == manifest.files`」）；现状 `scripts/atlas_review.py:920-928`（`build_manifest` 之后才执行 `for item in manifest["files"]: item["review_round"] = inherited.get(item["path"], args.round)`，**round 1 也给每条写 `review_round=1`**）、`scripts/cli_review_convert.py:301`（从 **manifest** 读 `review_round`）、`_support/review_policy.py:433-440`（校验值域）。
- **现象与场景**：
  1. **生成侧**：按规则 8 的三步序列与现有 step 4 代码落刀，`build_manifest` 在 `scope_sha256` 算定时 `files[]` 尚无 `review_round`；随后循环补上 `review_round` 并写盘。`load_manifest` v2 自检按规则 7 用含 `review_round` 的 `files` 重算 `manifest_digest` ⇒ **与落盘的 `scope_sha256` 必不相等**。由于 round 1 也写入 `review_round`，**每一份** `atlas review` 产出的 v2 manifest 都会在自己的自检上失败；`cli_review_convert` 读 manifest 后同样失败，`validate_review_report --scope-manifest` 也失败。
  2. **消费侧重建**：规则 7 的 `verify_manifest`「用钉住 trees 重算 → `manifest_digest == scope_sha256`」和 §2.3 `workflow_finish._scope_matches`（`:150`）「`build_manifest(trees=scope.trees, pin_refs=False)` → `manifest_digest` + 全字段」都要在重建后算摘要；`review_round` 是**来源元数据，不能从内容推导**，`build_manifest` 也没有入参能拿到它 ⇒ 重建件无 `review_round`，摘要永不等，快速路径与「全字段」比对都会误红。
  3. **载体自相矛盾**：规则 4 写 `review_round`「仅 report/继承条目」，但规则 9 要求 `report.files == manifest.files`，转换器 `:301` 从 manifest 读 `review_round` 来分本轮/继承，现有清单也实际带该键 ⇒ manifest 必须带 `review_round`，规则 4 的限定词写反。
- **影响**：核心契约（manifest 自检、verify、validator、finish 封口门）按现文落刀会在**每一轮**主链上确定性误红，与「新报告全部走 v2」的维护者拍板直接冲突；实现者只能自行发明 `build_manifest` 的 round 入参与重建时的 provenance 携带规则，正是 r3-B M5 想收死的自由度。
- **修改建议（写死到规则 4 / 规则 6 / 规则 8 / §2.3 `atlas_review`·`finish` 四处）**：
  1. `build_manifest` 签名增加 `review_rounds: dict[str, int] | None = None`；在计算 `manifest_digest` **之前**把 `review_round` 打到对应条目上；规则 8 唯一序列第 ③ 步改为 `build_manifest(root, reviewed∪inherited, trees=trees, pin_refs=False, review_rounds={p: inherited.get(p, round)})`，并删掉 Step 4 现有 `:925-928` 的事后循环（或改写为入参）。
  2. 消费侧：`verify_manifest` / `_scope_matches` 用钉住 trees 重建条目后，**按路径从原 manifest/report 的 `files[]` 携带 `review_round`** 再算 `manifest_digest`；`_scope_matches`「全字段」比对明确排除 `review_round`（provenance 由 digest + 转换器对账承担，不由内容复算承担）。
  3. 规则 4 的「仅 report/继承条目」改为「manifest 与 report 的 `files[]` 共用同一列表；继承条目写来源轮，其余写本轮（或省略按本轮读）；report 与 manifest 必须同值」。
  4. 明确 `review_round` 篡改的拦截面（并同步 §2.5 ② 口径）：未重算摘要 → `load_manifest` 自检拦；**同步重算摘要** → 摘要无法独立检出（与任何字段同理），由转换器的 `prior_round_scopes` 来源轮对账（`cli_review_convert.py:317-330`）与 validator 的 `reviewed` 计数对账（`review_policy.py:442-448`）拦，不要声称摘要「防继承来源轮篡改」。
  5. 补用例与 M379 扩展：「round 1 v2 manifest（每条带 `review_round=1`）经 `load_manifest(root=)` 自检 PASS、`verify_manifest` PASS、`_scope_matches` 快速路径 PASS」；「改 `review_round` 不重算摘要 → 自检红；同步重算摘要 + 改本轮/继承归属 → 转换器/validator 对账红」。

## Major

### M1 · 删除条目 current 侧三态的第三分支把「已提交删除后同路径又新增/恢复暂存内容」误判为「对象不可判」fail-closed

- **定位**：RFC §2.3 `workflow_progress` 行（`:151`「失败且该路径当前在树索引/HEAD 均不存在（已提交删除）⇒ 视为已生效删除，仅比 `sha256`（`absent==absent` ⇒ 不漂移）；失败且对象不可判（对象缺失等）⇒ fail-closed 点名 `tree/rel/base OID`」）、`review_closure` 行（`:152`「同 progress」）。
- **现象与场景**：r1 审查了 `web/src/old.ts` 的暂存删除（`sha256=absent`、`base_sha256=H1`）；随后该删除被提交，r2 又在同路径暂存了一个**新文件**（合法演化）。progress/closure 此刻 `show HEAD:<tree_rel>` 失败（HEAD 已无该路径），而「当前在树索引/HEAD 均不存在」也不成立（索引里是新文件）⇒ 落入第三分支「对象不可判」，报一条点名 `tree/rel/base OID` 的 fail-closed 错误。实际上对象完全可判，正确结论应是：当前 `sha256`（新内容）≠ 记录 `absent` ⇒ 内容已变/须重审（closure 发 `scope_drift`）。
- **影响**：主删除流程的常见后继形态（删了又加）被报成「base 对象不可读」，文案指错方向（会把人引去查浅克隆/GC）；虽然 fail-closed 不会假放行，但 progress 会卡在 `scope_unavailable` 而不指名真正原因（未纳入本轮实审集）。r3-A C-1 的三态只覆盖了「已提交删除」一种，缺「路径复活」分支。
- **修改建议**：把三态写死为四态并统一 progress/closure 文案：① `show HEAD:<tree_rel>` 成功 ⇒ 与 `base_sha256` 比（不等 ⇒ 删除漂移，带 `prior_base_sha256`/`current_base_sha256`）；② 失败且当前该路径在树索引/工作树侧**存在**（已提交删除后又新增/恢复）⇒ 按普通内容条目比 `sha256`（`absent != <new>` ⇒ 漂移/须重审）；③ 失败且索引/HEAD/工作树均无 ⇒ 已生效删除，比 `sha256`（`absent==absent` 不漂移）；④ 只有 `git show` 本身执行失败/对象通道被拒（rc126、对象缺失）才 fail-closed 点名 `tree/rel/base OID`。补一条「删→提交→同路径新增暂存」的 progress/closure 用例并入 M368。

## Minor

- **m1 · 规则 4 `review_round` 限定词与规则 9/转换器现实冲突**（并见 C1）：改为 manifest 与 report 共用同一 `files[]`。
- **m2 · `current_scope_anchor` 签名缺 commit 报告所需 `head`**：`§2.3 review_closure`（`:152`）签名 `(root, rel, *, tree, hash_source)` 无 `head`/`base` 入参；`hash_source=="commit"` 的非删除当前侧摘要取哪棵树/哪个 OID 未写（progress 侧取 `scope.get("head")`，`_support/workflow_progress.py:147`）。同时「`current_scope_hash` 为薄包装（v1 调用兼容）」需写明 v1 旧签名 `(root, rel, *, worktree)` 到新签名的翻译，否则两个调用点改起来是猜的。
- **m3 · `--tree .` 显式漏有效成员、该成员有暂存改动时未定义**（r3-B M3 残余）：§2.2 #3 末句只检查「任务 paths/覆盖路径与有效成员根有交集」，未含「成员仓暂存/未暂存改动落在未被解析树集覆盖的有效成员下」。建议：该情形至少 WARN 点名成员与路径（或 exit 2），否则 `verify --tree .` 会把成员暂存改动当不存在而「不静默失封」承诺不成立。
- **m4 · 两处升级须知编号/落点小错**：§2.4「三类升级行为」下列 ①–④（`:165`）；§5 称范围 refs 写入「§2.4/§2.7」，但 §2.7（`:186`）正文没有该条。
- **m5 · gitlink 在 `entry_for`/`build_manifest` 的检测手段未写**：§2.2 #5（`:135`）说「遇 gitlink 路径 ⇒ `ScopeError` 明确指引」，但未写靠什么判 160000（白名单无 `ls-files --stage`；index/worktree 模式下 `show :sub`/读目录只会得到「索引中不存在」/「不接受目录」）。请指定复用 `staged_paths_with_mode` 的 mode 表或 `diff --raw` 的 `--reviewed-files` 前置过滤（并在白名单内给出可行手段）。
- **m6 · 树参数透传点漏列**：`atlas_review.seal_bug_anchor(root, args.unit, outdir)`（`:1005`）与 `_write_worktree_staleness`（`:604`）的调用处在 step 5/4 之间，§2.3 `atlas_review` 只点 `_write_worktree_staleness` 传 trees，未点 `seal_bug_anchor` 需 trees（否则 `bug_backflow` 多树枚举接不到）。另 `change_set.worktree_staleness` payload 新增 `trees` 未要求形状校验（`review_policy` 现有只校 `worktree_staleness.sha256`）。
- **m7 · §2.5 ②「篡改」口径与摘要声明**：未写清篡改用例是否允许同步重算 `scope_sha256`；若允许，`review_round` 不可能由 `verify` 独立判 FAIL（见 C1 修法 4）。建议在 §2.5 ② 括注「不重算摘要（重算情形由转换器/validator 对账用例覆盖）」。
- **m8 · 计数/术语小误**：规则 6「调用点归属（5 处）」实列 4 处 v2 + 2 处 v1；§2.3 progress 用「prior `base_sha256`」指报告自身记录锚（容易读成跨轮 prior）；§2.3 `finish` 行的 `_write_worktree_staleness` 实为 `atlas_review` 侧函数（`scripts/atlas_review.py:604`），finish 侧复核点是 `_support/workflow_finish.py:352-356`。
- **m9 · `load_manifest(path, root=)` 的 `root` 一致性对 v1 也生效**：§2.3 `review_scope.py` 行「verify 调 `load_manifest(path, root=root)`」对 v1 旧清单也要求 `manifest["root"] == str(root.resolve())`；旧 v1 manifest 在其他路径/符号链接别名下 `verify` 会从 exit 1 变成 exit 2。建议写明 1 仅 v2 强制、或升级须知声明。

## 建议（处置）

1. **先修 C1**：给 `build_manifest` 加 `review_rounds` 入参并在 `manifest_digest` 前打标；改规则 8 第 ③ 步与 step 4 删除事后循环；`verify_manifest`/`_scope_matches` 重建时按路径携带 `review_round`；修规则 4 限定词；补「round 1 带 `review_round` 的 v2 manifest 自洽」用例并扩 M379。
2. **补 M1**：把删除 current 侧写死为四态（含「路径复活」分支），progress/closure 文案统一，扩用例与 M368。
3. **顺手收 Minor**（m1–m9 均为改字/补一句/补一条用例，不返工架构）：尤其 m2 签名、m3 `--tree .` 暂存交集、m5 gitlink 检测手段、m6 trees 透传点。
4. **保留不动**：维护者三项拍板；单源 `resolve_review_trees`（显式 `[.]∪explicit` ＞ 声明 ＞ prior 回退 ＞ `.`，声明压过快照）；纯结构/现场两层校验与 `review_policy` 纯度；`manifest_digest` 单一摘要与黄金向量；v1 分支逐字保留与 `entry_for(schema_version)` 分派；`tree_excluded_prefixes` 树干相对只剔严格后代；`verify` 全量树集下传与 `--tree .` 出路；progress 全 `cwd` 无 `-C` 与新白名单模板/P1 扩展；solution 成员缺席统一判据；范围 refs 升级须知；M365–M383 与三层测试/夹具/门册同步；D156 三态与 QUEUE 观察行。

## 总体判断

**修后通过（C1 修净即可落刀；不重开架构与维护者拍板）**。r4 实质处置了 r3 双评的全部 Critical 与绝大多数 Major：r3-A C-1 的删除 current 侧三态、M-1 的 `verify` 全集下传、M-2 的 solution 成员缺席统一判据、M-3 的单一 `manifest_digest` 与字节规范、M-4 的单次 `pin_trees` 序列、M-5 的嵌套树相对坐标、M-6 的范围 refs 升级须知，以及 r3-B C1 的 `-C`/白名单互斥、M1 的 `entry_for` v1/v2 分派、M2 的证伪拆分、M3 的显式 `[.]∪explicit`、M4 的删除 current 侧按 `hash_source` 分流、M5 的 `files[]` 键集与 `review_round` 入摘要、M6 的 `bug_backflow` 逐树枚举、M7 的 closure v1 删除算法均已落字并带用例/变异钉；事实锚点与工作树一致，维护者三项拍板与 D156/车道义务齐备。但 r4 在把 `review_round` 纳入摘要时留下了未闭合的写入/重建链（C1）：按「step 4 唯一序列」加现有 `atlas_review.py:920-928` 落刀，每份 v2 manifest 在 `load_manifest` 自检即失败，且消费侧重建无法复现 provenance 字段；另有删除三态遗漏「路径复活」分支的 Major（M1）与 9 项非阻塞 Minor。修净 C1（并按建议顺手收 M1 与 Minor）后可复审通过。
