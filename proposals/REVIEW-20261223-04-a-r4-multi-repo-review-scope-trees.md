# REVIEW-20261223-04-a-r4 · RFC-20261223-04 r4 复核（A 路）

> 轮次 r4 · scope_mode: `proposal` · 审查者 A 路（只读，fresh context，未改任何文件） · 冻结输入：`proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（258 行） · 事实基线：`HEAD = ae9f6ed` + 工作树未提交的「第一块：单仓删除路径解析」修复与新增测试（核对以工作树为准）
> 仓根：`/Users/sunwenzhe/Desktop/atlas`。下列 `path:line` 均相对于此根。

## 独立复述

**（A）方案提议做什么。** 在维护者 2026-12-23 的三项决定下（全链多树、新报告一律采用 scope 契约 v2、树集合只来自 `--tree` 或 `atlas.solution.yaml` 的 `members[].path`，不做 `.gitmodules` 自动发现），把 v4 内容封口从单根索引扩展为逐树模型：`scope-manifest.json` 升为 `schema_version: 2`，新增 `trees[]`（每棵树固定 40 位 `base`/`head` 提交 OID 和统一 `hash_source`）、`files[]` 增加 `tree`、删除条增加 `base_sha256`，删除语义按 `entry_for(..., schema_version)` 的 v1/v2 分派，v2 摘要统一为纯函数 `manifest_digest(trees, files)`（规范 JSON 字节 + 黄金向量），`load_manifest` 自检、`verify_manifest` 做四字段 diff，报告 `review_scope` 写 `schema_version: 2` 与 `trees/files` 并自检、转换器/校验器要求报告与 manifest 全等。树集合解析收敛到单源 `resolve_review_trees`（显式 `[.]∪explicit` > solution 声明 > prior 快照回退 > `.`），纯结构校验与现场层校验分离，现场层使用 `cwd` 不传 `-C`；`atlas_review`、`review_scope.py`、`cli_review_convert`、`validate_review_report`、`atlas_workflow verify`、`workflow_finish`、`workflow_progress`、`review_closure`、`bug_backflow` 全部按树对齐，index 报告的删除 current 侧使用三态，`executor=cli` 多树启动前 exit 2，并给出升级须知、证伪条件、变异钉 M365–M383 与 D156/QUEUE 观察行。

**（B）按文档现有系统如何工作。** 现行封口内核是单根单树：`_support/review_scope_core.py:66-105` 只跑当前根 `git status`，`:108-159` 只跑当前根 `git show`，`:174-194` 的 manifest 只有一组 `root/base/head/hash_source`，`:162-171` 的 `scope_digest` 只哈希 `path+sha256+hash_mode`，`:197-214` 的 `load_manifest` 无结构自检，`:217-233` 的 `verify_manifest` 只比 `sha256`。消费链同构：`scripts/atlas_review.py:345-368,484-579,895-928` 只枚举当前仓暂存/候选/继承，且在 `:916-922` 先 `build_manifest` 计算摘要、**之后**才对文件条写入 `review_round`；`scripts/cli_review_convert.py:295-326` 读取 manifest 的 `review_round` 并用 `scope_digest` 核对；`scripts/atlas_workflow.py:1260-1282,1337-1360,1799-1826` 的 `verify` 前置与下传无 `--tree`；`_support/workflow_finish.py:138-227,691-707,710,1069` 的封口门/脏面/结构新鲜度只读根仓；`_support/workflow_progress.py:134-233,292,341-400`、`_support/change_set.py:42-44,67-96,128-149,176-204,266-279`、`scripts/review_closure.py:71-78,391-447` 全部按根仓枚举；`_support/bug_backflow.py:263-325,862-903,964` 只跑根仓 `git diff --cached --raw`。工作树已先修单仓删除路径（`--no-renames`、保留非 `??` 状态、`entry_for(base)`、`_inherit_prior_scope` 传 `status_map`）；`shared/solution.md:24,133` 声明成员目录 untracked、Phase 2 的 baseline/freshness 未落地。

## 事实核验（逐条）

| 断言 | 核验 | 备注 |
|---|---|---|
| `HEAD = ae9f6ed`、RFC 258 行、工作树含第一块修复（16 改 + 增测试）与 6 份评审稿 | ✅ | `git status` 17 改 + 6 未跟踪；`wc -l`=258 |
| §1.3 第一块修复内容（`--no-renames`、保留非 `??`、`entry_for` worktree `base`、`_inherit_prior_scope` 传 `status_map`、`workflow_finish.staged_files` `--no-renames`） | ✅ | 工作树 diff 逐项吻合（`review_scope_core.py:122-135`、`:98`、`atlas_review.py:565-574`、`workflow_finish.py:108-110`） |
| `review_scope_core.py` 锚 `:40-55 / :66-105 / :108-159 / :162-171 / :174-194 / :197-214 / :217-233 / :236-274 / :306-307` | ✅ | 逐一定位；`entry_for` 的 `base` 探测在 `:126-134` |
| `atlas_review.py` 锚 `:895-928 / :345-368 / :484-497 / :534-579 / :582 / :604` | ✅ | step 4 起于 `:895`，`build_manifest` `:916`、`review_round` 注入 `:921`、写盘 `:922` |
| `_support/review_policy.py:9-12 / :393-448` 仅 `hashlib`/`re` | ✅ | 全文件无内部 import；`validate_v4_report_fields` 在 `:393` |
| `atlas_workflow.py:1260-1282 / :1337-1360 / :1799-1826` | ✅ | `build_verify_review_cmd`、`cmd_verify`、`_has_staged_changes`/`_worktree_drift` |
| `workflow_finish.py:138-227 / :691-707 / :710 / :1069` | ✅ | `:1069` 为 `check_structure_freshness(root)` 调用；`_validate_finish_gates` 定义于 `:1001` |
| `change_set.py:42-44 / :67-96 / :128-149 / :176-204 / :266-279` | ✅ | `_run` 用 `git -C`，`status_entries`/`excluded_prefixes`/`scope_paths`/`worktree_staleness` 吻合 |
| `workflow_progress.py:111-123 / :134-233 / :225-232 / :292 / :341-400` | ✅ | `:178` 是删除 `absent` 跳过（仅在 `recorded ∩ staged` 内）；`:195` 是 missing 集的 `still_missing.append` |
| `review_closure.py:71-78 / :391-447`；`bug_backflow.py:263-325 / :862-903 / :964` | ✅ | `current_scope_hash:71`；`:964` 调 `source_snapshot(root, "staged", None, ...)` |
| `shared/gates.md` 54/55/58/59；`shared/independent-review.md:74/196-207/262`；`shared/solution.md:24,133`；`shared/closeout.md:154` | ✅ | 行号与内容一致；closeout `:154` 是范围审查手工步骤 4（r4 已按 m1 改分模式命令） |
| `tests/test_guarded_continuation.py` Windows 分支 `:622-627`；p2 模板缺 `--raw --no-renames -z` | ✅ | `_freeze_p1_git` 的 `allow_show`+`ok` 在 `:622-627`；`_p2.py:417-435` 无 5 参 raw、无 `show-toplevel` |
| 当前最大变异编号 M364、M365–M383 不撞号 | ✅ | 实扫最大 M364（`tests/test_solution_requirement_create.py:408`） |
| `prior_round_scopes` 两调用点 `atlas_review.py:540`、`cli_review_convert.py:318` | ⚠ | 实际调用在 `scripts/atlas_review.py:543`（`:540` 是 `latest = {}`）；`cli_review_convert.py:318` 正确 |
| §2.1 规则 4 "`review_round` 仅 `report/继承条目`" | ⚠ | 代码事实：manifest 文件条也带 `review_round`（`atlas_review.py:921` 写入 manifest；`cli_review_convert.py:301` 从 manifest 读） |
| §2.1 规则 7 "`status/size/review_round` 差异由摘要与形态拦" | ⚠ | 规则 6 明确 `status`/`size` 不入摘要，四字段 diff 也不含它们；该句对 `status`/`size` 不成立 |
| 修前红证 `ScopeError: index 中文件不存在：web/src/a.ts` | ✅ | 按 `entry_for` `:146-156`，根仓 status_map 只有 `web/`、`web/src/a.ts` 判 clean、`show :web/src/a.ts` 失败且非 D ⇒ 必抛该错 |
| 维护者三项决定 | ✅ | 全链多树/全 v2/显式 `--tree` + solution 成员均在正文；prior 快照回退已有 §2.2 #1 ③ 的「非发现来源、优先级低于声明」补充声明；不做 `.gitmodules` |
| D156/车道、证伪命令、升级须知、旧副本读 v2 清单 | ✅ | §2.4/§2.5/§4.5 基本齐；`T3` 回答已在 `:166` |

## r3 意见处置核验

| r3 编号 | r4 处置 | 核验结论 |
|---|---|---|
| r3-A C-1（已提交/范围删除误报） | §2.3 progress `:151` + closure `:152` 写 index 报告三态、worktree/commit 不做跨时间删除漂移 | ⚠ 方向已改对（不再「不可读即漂移」），但只在 `recorded ∩ staged` 内描述；删除条提交后落入 `missing` 集（progress `:190-196` / finish `:190-216`）未写，见 Major M1 |
| r3-A M-1（verify 下传非根树集） | §2.3 `atlas_workflow` `:148` 改为下传含 `.` 的完整树集 | ✅ 已实质处置 |
| r3-A M-2（solution 成员缺席三处互斥 + paths 落点） | §2.2 #3 `:129-133` 统一判据并写 paths 落点；#2/#7 对齐 | ✅ 主体成立；fresh clone 与 prior 报告树的交互仍有措辞歧义（Minor m9） |
| r3-A M-3（v2 双摘要） | 规则 6 `:106-108` 删 `scope_digest` v2 分支、只留 `manifest_digest` 规范 JSON + 黄金向量 | ✅ 摘要单源已修复（但由此引入新 Critical，见 C1） |
| r3-A M-4（生成侧双 pin / 继承基准） | 规则 8 `:115-117` + `atlas_review` `:144` 唯一序列 `pin_trees` 一次 → 继承 → `build_manifest(pin_refs=False)` | ✅ 对 step 4 成立；候选指纹也需钉住 trees（`atlas_review.py:839`），未写共用同一次 pin（Minor m5） |
| r3-A M-5（嵌套树排除坐标） | §2.2 #6 `:136` 改为树内相对坐标、仅剔严格后代 | ✅ |
| r3-A M-6（solution 根范围 refs 默认回归） | §2.2 #4 `:134`、§2.4 `:165`、§2.5 ⑦ | ✅ 披露与出路已写；变异钉对「成员缺同名分支」无独立点名（Minor m10） |
| r3-A m1–m13 | closeout 分模式命令、`current_scope_anchor` 签名、closure v1 prior、`review_policy` 纯度、`_validate_finish_gates:1069` 穿透、prior dict、`excluded_prefixes`、progress 无报告回退、validator `--root`、prior 措辞、gitlink 检测、T3、Windows 分支 | ✅ 逐条落文（个别措辞/锚点残留见 Minor） |
| r3-B C1（现场层 `-C`/白名单互斥） | 规则 5 `:105`、§2.2 #2 `:128`、§2.4 `:164`：全部 `cwd`、无 `-C`，白名单加 `--raw --no-renames -z` 与 `rev-parse --show-toplevel` | ✅ 已实质处置 |
| r3-B M1（`entry_for` v1/v2 分派） | 规则 5 `:99-105` 显式分派，v1 保留第一块行为 | ✅ 主体成立；v2 index 对「status 非 D + 索引/HEAD 无路径 + base 有」的已提交删除无定义（并入 Major M1） |
| r3-B M2（证伪 ② 输入面） | §2.5 `:175` 拆为 ②/③/④/⑤ 并按目标物×输入面 | ⚠ ②④⑤已可判伪；③ 写「保持或同步改 sha ⇒ `--dir` 必 FAIL」仍不可满足（Major M2） |
| r3-B M3（显式并 `.` / 漏有效成员） | §2.2 #1 显式=`[.]∪explicit`、#3 交集 exit 2、verify 下传全集 | ✅ |
| r3-B M4（commit/range 删除 current 侧） | §2.3 progress/closure 选 (ii)：仅 index 做跨时间删除漂移，worktree/commit 只比 sha | ✅ 与 `atlas_review.py:916-918` 范围模式 `hash_source="worktree"` 一致 |
| r3-B M5（files 键集 + `review_round` 入签名） | 规则 4 `:98`、规则 6 `:107`、规则 9 `:118` | ❌ 规则本身写出，但与生成/复算链矛盾，见 Critical C1 |
| r3-B M6（`bug_backflow` 枚举） | §2.3 `:153` 增 `trees` 参数逐树 raw + 真实链路用例 | ✅ 主体成立；调用方树来源未写（Minor m7） |
| r3-B M7（closure v1 prior 删除条） | §2.3 `:152` v1 删除条不兼容，最新轮 v2 同路径锚吻合才放行 | ✅ 收敛条件已写 |
| r3-B m1–m12 | 锚点、规则 5 措辞、commit `head=""`、`manifest_digest` 字节、嵌套树、`review_policy` 归属、词法校验、删 v2 digest、旧 `review_scope.py verify`、finish 无报告回退、validator `--root`、D156 | ✅ 基本处置；`prior_round_scopes` 锚点仍错（Minor m1） |

## Critical

### C1 · `review_round` 进 `manifest_digest` 后，生成侧与全部复算侧均无法复现摘要：所有 v2 清单自检失败

- **定位**：RFC §2.1 规则 4（`:98`）、规则 6（`:107`「`review_round` 入摘要防继承来源轮篡改」）、规则 7（`:112` `load_manifest` 自检、`:113` `verify_manifest`「重算 → `manifest_digest == scope_sha256`」）、规则 8（`:115-117` 唯一生成序列）、规则 9（`:118` report 自检）；§2.3 `workflow_finish`（`:150` `_scope_matches` 重建后 `manifest_digest`）。
- **现象与场景**：
  1. **生成侧**：`scripts/atlas_review.py:916-922` 先 `build_manifest(root, paths, ...)`（其内部算 `scope_sha256`），**然后**才 `item["review_round"] = inherited.get(item["path"], args.round)` 再写盘；round=1 时每个条目也都会被写成 `review_round=1`。规则 8 的签名 `build_manifest(root, paths, *, trees=None, base=None, head=None, hash_source="worktree", pin_refs=True, schema_version=None)` 没有 round/来源轮入参，`entry_for`（`_support/review_scope_core.py:108-159`）也从不返回 `review_round`。按规则 6 的投影（有 `review_round` 就入摘要），`build_manifest` 写出的 `scope_sha256` 必然不含 `review_round`，而落盘的 `files[]` 含 `review_round`。
  2. **读侧**：按规则 7，`load_manifest` 自检 `manifest_digest(trees, files) == scope_sha256`（用落盘 files，含 `review_round`）⇒ **每份 `atlas review` 产出的 v2 清单必自检失败**；`cli_review_convert` 的摘要核对同样失败，主链在 round 1 就断。
  3. **复算侧**：`verify_manifest` 用钉住 trees「重算」即 `entry_for` 重建条目（无 `review_round`）再算 `manifest_digest`，与含 `review_round` 的 `scope_sha256` 永不相等；`workflow_finish._scope_matches`（`:150`）同样 `build_manifest(trees=scope.trees, pin_refs=False)` 后比 `manifest_digest`，结论相同。
  4. **测试自相矛盾**：规则 6 `:109` 的黄金向量要求夹具含 `review_round`，但按规则 8 的生成器无法产出该摘要。
- **影响**：v2 契约的**主要产生产出路径**（`atlas review` → manifest → converter → verify/finish）按现文必然失败；实现者只能被迫在规则外自造「写盘后重算摘要」或「重算时从报告偷拷 `review_round`」，而后者按字面又与「摘要把 `review_round` 签进去」冲突。属于核心摘要契约的阻塞性矛盾。
- **修改建议**（写死到规则 4/6/7/8 与 §2.3）：
  1. 给出唯一来源轮传递链：`build_manifest(..., schema_version=2, round_no=None, entry_rounds=None)`：在构造 `files` 后、算 `manifest_digest` **之前**写入每个条目的 `review_round = entry_rounds.get(path, round_no)`；`atlas review` step 4（`atlas_review.py:916-922`）改为把 `args.round` 与 `inherited` 传入 `build_manifest`，删除写盘后的二次注入（或明确 step 4 注入后调用一次 `manifest_digest` 覆盖 `scope_sha256`）。
  2. 复算侧明确口径：`verify_manifest` / `_scope_matches` / `_scope_drift` 先用 `entry_for` 重算内容字段并逐字段比对，再以**清单/报告自身存储且已过形态校验的 `review_round`** 合成 digest（或显式说明 digest 的两类字段来源：内容字段来自重算、`review_round` 来自权威文件并与来源轮核验）；规则 7 改为「`review_round` 由校验器先验值域、再由摘要与 report↔manifest 全等拦」。
  3. 文案对齐：规则 4 的「仅 report/继承条目」改写为「manifest 与 report 的文件条均可携带；值域按所在载体解释」（现状 `atlas_review.py:921` 与 `cli_review_convert.py:301` 都以 manifest 为权威读取）。
  4. 补测试：round=1 清单 `load_manifest(root=)` 自检 PASS；round≥2 含继承条目的清单 `verify_manifest` PASS；改 `review_round` 不重算 sha ⇒ 形态/自检 FAIL；黄金向量固定一份可生成的 manifest（含 round 1 与 round 2 继承两种）。

## Major

### M1 · 删除条提交后落入 `missing` 集：progress/finish 的「已提交删除不误报」无落点，v2 index 也不接受无 `D` 状态的缺失路径

- **定位**：RFC §2.3 `workflow_progress`（`:151` 三态描述）、`workflow_finish`（`:150` `_scope_matches` 的 `missing` 重建）、§2.1 规则 5（`:102` index 删除条件）、§2.5 `expected_if_false` ⑥（`:175`「已提交删除不误报」）。
- **现象与场景**：
  1. **progress**：`_support/workflow_progress.py:174-196` 的删除 `absent` 跳过（`:178`）只在 `recorded ∩ staged` 循环内；一旦暂存删除被 `git commit`（或范围审查的删除本就不在暂存面），该路径从 `staged_set` 消失、进入 `missing`，`:190-196` 的 missing 循环遇 `_reviewed_digest(p)` 返回 `None` 只做 `still_missing.append(p)` ⇒ 报「实审文件未暂存」，与「已提交删除不误报」相反。r4 的「删除三态」写在「删除条目 current 侧」，未写这条路径。
  2. **finish**：`_support/workflow_finish.py:190-216` 的 missing 分支先 `_tracked_unchanged` 再 `build_manifest([p])` 重建。对 index 报告（暂存审后提交）：规则 5（`:102`）index 分支只写「`show :rel` 失败 + 状态 `D` ⇒ 删除」，提交后状态变 clean、索引无路径，重建落入 `ScopeError: index 中文件不存在` ⇒ 判 `still_missing` 而 FAIL。worktree/范围报告的已提交删除在 finish 可以靠 `show <base>:<rel>` 成功重建成删除条，但 progress 仍如上误报。
  3. **verify_manifest**：同理，`review_scope.py verify` 对「审后提交」的 index 清单会因 `entry_for` 拒绝 clean 缺失路径而 FAIL。
- **影响**：r3-A C-1 点名的两类主流程（暂存删除审后提交、范围审查已提交删除）仍会在 progress（两类）与 finish/verify（index 类）出现确定性误报，与 §2.5 ⑥ 直接冲突；属于删除语义未闭合，而非措辞。
- **修改建议**：
  1. 在 §2.3 progress 行与 finish 行各写一句覆盖 **`missing` 集**：记录条为删除条（`sha256=="absent"` 且 `hash_mode=="absent"`）时——若路径仍暂存 `D`，或树索引与当前 `HEAD` 均无该路径，或按所属树 hash_source 视为已生效删除（worktree 缺文件且 base 有）⇒ 归「满足」，只按 `sha256`（`absent==absent`）不报漂移/不归 `still_missing`；仅当 `show HEAD:<tree_rel>` 成功且内容 ≠ `base_sha256` ⇒ 漂移（`prior_base_sha256`/`current_base_sha256`）；对象不可判（浅克隆/对象缺失）⇒ fail-closed 点名 `tree/rel/base OID`。
  2. 规则 5 v2 `index` 分支补：`show :rel` 失败时，若状态为 `D` **或**（状态非 `D` 且 `show <base>:<rel>` 成功）⇒ 删除 + `base_sha256`；两者都不成立才「文件不存在」。这样 `verify_manifest`/`_scope_matches` 对已提交删除与审时暂存删除同判 `absent`。
  3. 补用例：暂存删除审→提交 ⇒ `progress` 不报、`finish`/`verify` PASS；范围审查（`hash_source=worktree`）已提交删除 ⇒ `progress` 不报「未暂存」、`closure` 无 `scope_drift`；`show HEAD` 有内容且换届 ⇒ 必报漂移；M368 扩展为「暂存中 / 已提交 / HEAD 换届」三态加两报告模式（index、worktree）。

### M2 · `expected_if_false` ③「同步改 sha ⇒ `validate_review_report --dir` 必 FAIL」按契约不可满足

- **定位**：RFC §2.5 `:175` ③（「篡改 report.review_scope（`trees/files/sha256/hash_source` 任一，保持或同步改 sha）⇒ `validate_review_report --dir` 与 `--scope-manifest` 必 FAIL」）对照 §2.3 validator 行（`:147`，仅带 `--scope-manifest` 时做现场层与 manifest 全等）及 §2.4（`:159`「旧 `validate_review_report --dir` 不带 manifest 只发 v4 WARN」）。
- **现象与场景**：`scripts/validate_review_report.py:207-227` 只在显式 `--scope-manifest` 时读 manifest；新校验器对 `--dir` 的 v2 自检只能是 `manifest_digest(report.trees, report.files) == report.sha256`。若篡改 `report.review_scope.files` 并同步把 `report.sha256` 改成新的自洽摘要，`--dir`（无 manifest 锚）必然 PASS，这是输入面决定的，与实现无关。与 r3-B M2 已修的 ② 是同一类「把不同输入面并成同一必红断言」残留。
- **影响**：验收条件字面不可判伪，落刀轮只能写绕过的测试或改口径；`discriminating_check` 形态不闭合（`proposals/README.md` 要求可复算命令 + 预期差值）。
- **修改建议**：把 ③ 拆为两条并各给命令与预期输出：③a 篡改 report 且**不改** `sha256` ⇒ `--dir`（自检）与 `--scope-manifest` 均 FAIL；③b 篡改 report 且**同步改** `sha256` ⇒ `--scope-manifest`（manifest 锚全等）必 FAIL；若确要让 `--dir` 也能抓 ③b，则在规则 9 / §2.3 validator 行明确「`--dir` 发现报告目录存在 `review_scope.manifest` 指向的同目录文件时自动加载并做 `trees/files/sha256` 全等」，并同步 §2.4 旧 validator 的行为说明与对应测试。

## Minor

- **m1 · 锚点**：§2.3 `review_scope_core` 行（RFC `:143`）与 §1.2（`:43`）写 `prior_round_scopes` 调用点 `atlas_review.py:540`，实际调用在 `scripts/atlas_review.py:543`（`:540` 是 `latest = {}`）。顺手改为 `:543`。
- **m2 · 规则 7 措辞不实**：`:113`「`status`/`size`/`review_round` 差异由摘要与形态拦」——规则 6（`:107`）明确 `status`/`size` 不入摘要，四字段 diff 也不比它们。请改为「`review_round` 由摘要拦（按 C1 口径）；`status`/`size` 为不签名元数据，仅由形态/报告与清单全等约束，单侧篡改不检出」。
- **m3 · 规则 4 `review_round` 载体**：`:98`「仅 report/继承条目」与代码事实（`atlas_review.py:921` 写入 manifest、`cli_review_convert.py:301` 从 manifest 读）不符，并入 C1 修法一起改。
- **m4 · 纯结构层值域不可判**：规则 4 要求 `review_round` 满足 `1 ≤ rr ≤ 报告 round`，但 `validate_scope_trees_shape(trees, files)`（§2.2 #2 `:127`）不接收报告 round（manifest 侧也无 round 字段）。请写死：shape 层只验正整数，`≤ 报告 round` 只在 report 层由 `validate_v4_report_fields` 验。
- **m5 · 候选指纹的树钉顺序**：规则 8（`:117`）说「step 4 … `pin_refs=True` 只调一次」，但 §2.3 `atlas_review` 行（`:144`）要求 `_candidate_digest` 含「钉住 `trees`」，而候选在 `scripts/atlas_review.py:839`（早于 step 4）计算。请写死：树解析后、候选之前 `pin_trees` 一次，候选 / `_inherit_prior_scope` / `build_manifest` 共用同一 `pinned trees`；补「`pin_trees` 单次调用」或「候选与 manifest 同 base/head」用例。
- **m6 · finish/progress 无 `--tree`**：§2.3 finish 行（`:150`）「文案指引 `--tree`/补报告」——查 `scripts/atlas_workflow.py:1969-1994`，`finish`/`progress` 均无 `--tree` 参数。请改为「指引 `atlas review/verify --tree <root>` 后重跑 verify」或「补报告树」，别让实现者写出不存在的选项。
- **m7 · `bug_backflow` 调用方树来源**：§2.3 `:153` 只给 `source_snapshot`/`_raw_entries` 加 `trees` 参数；现有调用 `scripts/atlas_bug.py:434,492,497`、`_support/bug_backflow.py:964` 无树来源。请写明调用方取「最新报告 `review_scope.trees`，无报告 `resolve_review_trees(root, None, prior_scope=最新报告, paths=任务 paths)`」，并说明首次落盘（trees 由 `[.]` 变为 `[., web]`）时 `record.source.sha256` 随之变化属预期重推。
- **m8 · 证伪 ⑥ 的「H2 换代必报漂移」边界**：§2.5 `:175` ⑥ 把「范围审查已提交删除」与「H2 换代必报漂移」并在一句，但 §2.3 progress/closure（`:151-152`）与 §2.4 又规定 `worktree`/`commit` 报告的删除条**不做**跨时间删除漂移（范围审查 `atlas_review.py:916-918` 正是 `hash_source="worktree"`）。请把「H2 换代必报漂移」限定为 `index` 报告，并对范围报告单列断言「已提交删除不误报、删除内容换代不报（边界）」。
- **m9 · solution 缺席与 prior 报告树**：§2.2 #3（`:130`）把「在 prior 报告树中」一律判 exit 2，但 `product/reviews/` 的 prior v2 报告通常随仓提交；fresh clone 未 clone 成员时，「prior 报告树含 `web`」会使 solution 根首跑即 exit 2，与「fresh clone 合法」易读成冲突。建议写清：「prior 报告树」检查仅在该 prior 是**本轮解析来源**（§2.2 #1 ③）或该成员被本轮 reviewed/覆盖路径命中时触发；否则按声明缺席跳过 + WARN（并接受 §2.4 ④ validator 现场校验对旧 v2 报告 FAIL 的代价）。
- **m10 · 变异钉覆盖**：§3（`:209`）M365–M383 覆盖了大部分 r3 残余，但 solution 根范围 refs（成员缺同名分支 exit 2）无独立点名；建议在 M380 描述补一句该分支，或新增一条对照用例。
- **m11 · 「5 处调用点」数字与清单**：规则 6（`:110`）标「调用点归属（5 处）」却列 4 处 v2 + 2 处 v1，且未列新增的 validator 报告自检、`_scope_matches`、`_scope_drift`、`current_scope_anchor`；请补全或删数字，避免实现者漏改。

## 建议（处置）

1. **先修 C1**：把 `review_round` 的来源轮传递链写死（`build_manifest` 入参或写盘前重算）并统一复算侧 digest 口径；同步改规则 4/6/7/8/9、§2.3 `atlas_review`/`workflow_finish`/`workflow_progress`、黄金向量与 M366/M369/M379 用例。这是唯一阻塞落刀的结构性矛盾。
2. **再修 M1/M2**：删除条在 `missing` 集与 index「clean 缺失」路径的三态写入 progress/finish/规则 5，并补已提交删除/范围删除/H2 三态用例（扩 M368）；重写证伪 ③ 为可按目标物×输入面独立复算的两条（或明确 `--dir` 自动加载同目录 manifest 的语义）。
3. **顺手收 Minor**：锚点 `:543`、规则 7 措辞、`review_round` 载体与值域层归属、候选 pin 顺序、finish/progress 指引文案、`bug_backflow` 树来源、证伪 ⑥ 边界、solution 缺席与 prior 的交互、调用点清单。
4. **保留**：维护者三项决定、单源 `resolve_review_trees`（显式 `[.]∪explicit` > 声明 > prior 回退 > `.`）、verify 下传含 `.` 全集、`manifest_digest` 单一规范 JSON + 黄金向量、`entry_for` v1/v2 分派、现场层全 `cwd` 无 `-C` 与白名单三模板、`tree_excluded_prefixes` 树内相对坐标、`_validate_finish_gates` 穿透、纯结构/现场两层校验、gitlink 过滤、旧副本读 v2 清单、升级须知与「solution 根范围 refs」披露、M365–M383 续编、D156 三态与 QUEUE 观察行。

## 总体判断

**不通过（需 r5 定向修订后复核；不重开维护者决定与整体架构）。** r4 把 r3-A 的 C-1 与 M-1..M-6、r3-B 的 C1 与 M1–M7 几乎逐条做了实质处置，锚点、门册、旧副本清单、白名单模板、树解析优先级与 D156/车道义务基本准确，维护者三项决定被尊重；但为落实 r3-B M5 而把 `review_round` 写进 `manifest_digest` 时，没有打通 `build_manifest`/step 4 写盘/`verify_manifest`/`_scope_matches` 的来源轮传递链，导致所有 v2 清单自检与复算按现文必然失败（Critical C1）；同时删除条提交后的 `missing` 集三态与证伪 ③ 的 `--dir` 输入面仍不可满足（Major M1/M2），需定向修订后再落刀。
