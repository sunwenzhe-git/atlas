# 落刀后独立代码审查报告（c 路）

- 审查对象：`RFC-20261230-01`（issue #157–#160 四子案 A/B/C/D）落刀后的工作树未提交实现 diff（基线 `HEAD = 5d5d412e834af6d480208e60f3634811d85147d9`，下文 `5d5d412`）。
- 审查输入（冻结核对）：
  - RFC：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md`，627 行，实测 `SHA-256 = 216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837`（与派工单给定一致；开始与结束两次实跑均同值）。
  - A 路评审：`proposals/REVIEW-20261230-01-a-issues-157-160-pipeline-fixes.md`（r3 通过）。
  - B 路评审：`proposals/REVIEW-20261230-01-b-issues-157-160-pipeline-fixes.md`（r3 通过）。
- 审查纪律：本报告是本次唯一写入仓内的文件；未修改任何代码 / 测试 / 契约 / 文档，未执行任何 git 写操作。所有实跑探针落在 `/tmp`，未动并行会话的 6 个 WIP 文件（`.gitignore`、`duty-review/README.md`、`scripts/preflight.py`、`shared/closeout.md`、`tests/ci_smoke.list`、`tests/test_preflight.py`）。
- 审查日期：2026-12-30。

## 1. 结论

**通过**（**2026-12-30 r2 修后复核改判**：原「修后通过」的 2 Major + 5 Minor 全部实质闭合，详见 §10；无新增 Critical / Major。以下 §1 保留 r1 审查时点的原始判定与必修清单，作为留痕，不再生效）。

> r1 原判：**修后通过**（实现、契约、测试主体通过；无 Critical；**2 条 Major 均为提交边界 / 并行 WIP 混入问题，不是四子案实现缺陷**；5 条 Minor）。

必须修（提交前处理，不要求改四子案实现逻辑）：

1. **M1**：`DESIGN.md` 工作树 diff 除 D242 外还混入非本批的 **D243 / D244** 两行，须只暂存 D242 或与并行会话拆分。
2. **M2**：`tests/fixtures/platform_collected/common.json:2219` 与 `tests/platform_skips.json` 的 `collected=3568` 混入了并行 WIP `tests/test_preflight.py` 的新节点；若本批单独提交，干净 HEAD 会因夹具期望节点缺失而在 `test_platform_skips` 红，须等 WIP 先落或在隔离树重算夹具。

四子案（A/B/C/D）实现与 RFC §2/§3、M434–M438 变异定义、DR1/DR4 复核、步骤 4 A 档七检查点均核对通过（Minor 见 §8）。

## 2. 必填字段（判据类审查，`shared/independent-review.md:239-242`）

### 2.1 `真实样本@commit`

> 未用现造夹具充真实样本。旧样本均为以 `5d5d412` 源码装配的真实采纳仓落盘产物（脚本哈希与 `git show 5d5d412:<path>` 逐字节相等）；新样本为我用当前工作树代码在真实临时装配仓实跑命令落盘的文件。

| 子案 | 真实样本 / 路径与哈希 | 版本锚与复跑方式 |
|---|---|---|
| A（#157） | 旧样本（bug 现场）：`/private/tmp/atlas-repro-157-160/product/reviews/2026-12-30-impl-review-TA/review-request.md` `3600ae30dd5e955402375c7d473856fc4bbbf01b93ccff89e04f8938b1622ddb`；`background.md` `ff1f676b757284b6b813eafebacd29168de1f2a2098dcce8720a2d8ff24a121f`；`review.json` `fb3ebbd5734c160e5e5191a29014b121c54bdb260ead08de3e938be993846a57`；`cli.json` `92684863ce900206b74ef3990e6db468271f12a8427276b7ef897c7cff93fc4f` | 该仓 `.atlas/scripts/atlas_review.py` SHA-256 = `abc80604…e9662257`，等于 `git show 5d5d412:scripts/atlas_review.py`，确认是 `@5d5d412` 产物 |
| A（新实现） | 我实跑 `bash install.sh --target /tmp/review-c-sample --force` 后：`/tmp/review-c-sample/product/reviews/2026-12-30-impl-review-TA/review-request.md` `fc9bc6bf057f8ec866efd6d1c0327f43e3d9c8860b106ba1b93c6df82ed2424f`；`background.md` `6e97388742896595b5c009db5b96fba042b1c84294e5eb88f5a1431842ab4f09` | 当前 `scripts/atlas_review.py` `62ca6c3e…`；真实 `verify --unit TA --json` rc=2（PENDING），派工单「审查范围」含两条 `server/a.py`/`server/b.py` 候选与 `- 应审口径：` 正文 |
| B（#158） | 真实 issue 原句经 `atlas workflow requirement` + `plan` 实跑落盘：`/tmp/review-c-sample/product/requirements/req-ref/requirement.md` `d59177632ca8816c4794432067708582bf68b34940954c22986406ce9af2b618`；`.atlas/tasks/T-REF/task.json` `1c83877aeb96e804d11704a5ddd3e6389933a392ca8d0dc7f3959de89e6c3712`；`plan --json` `/tmp/review-c-b-plan.json` `59c06f67cc03fff283a94f9df729ea1af973f5bdf9124a14f8a3a4c3a60ec9d2`；stderr `/tmp/review-c-b-plan.err` `272ab200df33b52375c130d0bfb4aee652c5129c865d02e6334b0dfe03c1a07a` | 当前 `_support/workflow_plan.py` `7d3df540…`；实跑结果 `task.acs == []`、`affected_domains == []`、`skipped_acs == [{"ac":"AC-ITEM-001",…}]`，stderr 含 `WARN（AC 认领）…不变声明/参照声明` |
| C（#159） | 真实复现仓旧样本卡：`/private/tmp/atlas-clean-159/.atlas/tasks/archive/2026-12/OLD1/prd.md` `fcb4d0fc44a0570eae10b8a7a78e27472b084b687a5b4a2ea3afb1fce2aac385`；`task.json` `923e127834885f684431d683511d92433cd4149b259a3e413f6a8c08476f35c1`。新实现真跑仓：`/tmp/review-c-clean`（同一卡文件哈希同 `fcb4d0…`），合并前快检 JSON `/tmp/review-c-clean-pre.json` `8f24ef4df712ec19bfdf353f1dea8e3befb0e8a9e5aeeb3992a92008504ce3fc`；`worktree merge --name side2` 输出 `/tmp/review-c-clean-merge.out` `efddc4cf72354fa8ad8a7d85772879bd58006c63b34f0f2a816bded515cd12ba` | 旧仓 `post_merge_check.py` `6371f7ed…` 等于 `git show 5d5d412:_support/post_merge_check.py`；新跑 rc=0，3 条存量 FAIL 逐条列出、无 `撤销本次合并：git revert`；当前 `post_merge_check.py` `a3159bb1…` |
| D（#160） | 实跑离线文件：`/tmp/review-c-d-root/product/atlas-reports/RFC-20261230-154824-离线样本-含----与引号-标题.md` `99551283cb2426a5ca70b2d28fa974798dc9ee189362d20e015e24fe24c252c7`；其 JSON `/tmp/review-c-d-offline.json` `04c46d45ee1087907bcaff4495fefbfdfc04c44dda1f38522d3c75b17c3966a6`（`--offline` rc=0，首行含 `\u003e` 转义完整标题/kind/trigger）。默认降级真跑（清空三 token 环境变量）：离线文件 `9a210260493d0884f7f41b7d28261f852143c207d25f328520650352c7e3a163`，JSON `a071e9ad4e083ca8fa6091fa628c157457c19b8a38621bd1f79764f92223594b`，stderr `577fe797240536f695a3c62890f8eba3e2c53638ec20c1ad9ffb3cc456d79a01`；`default rc=1`，含 `git credential fill` 探测但 0.45s 内返回（`GIT_TERMINAL_PROMPT=0` 无交互挂起） | 当前 `scripts/atlas_report.py` `58ad0ce2…`；`--offline` 输出 `[OFFLINE-QUEUED]`/`delivery=local_offline`，默认无 token 也落本地队列且退出 1 |

### 2.2 `应判不中的反例`

| 判据 | 必须放过/保持的输入与实测预期 | 测试钉住情况 |
|---|---|---|
| A `--staged` 实审口径 | **少选仍必须 `scope_stale` FAIL**：在 `/tmp/review-c-sample` 写 `cli.json` 仅选 `server/a.py`（`summary.files_reviewed=1`），重跑 `verify --unit TA --json` → rc=1、`paused_reason=scope_stale`、stderr `暂存面多出实审集之外的非审查产物路径：server/b.py`；此时 `review.json` 仍为 `PASS`（`fb72a32f…`），证明只改派工提示不放宽封口 | 既有 `_scope_matches`/scope_stale 测试 + 本次真实样本实跑；不新增机器门（符合 RFC A.5） |
| B AC 认领 | **正认领句仍必须认领**：`修改既有 AC-ITEM-001 的校验规则` 经真 `plan` 落卡 `/tmp/review-c-sample/.atlas/tasks/T-CLAIM/task.json` `0080702b0993ffe935e0f3a9181f42119e4396ddc56dfcd4eee92921f89f11b5` → `task.acs == ["AC-ITEM-001"]`、`skipped_acs == []`；参数表 8 条 CLAIM 例+混合窗口 `修改 AC-ITEM-002，回归基准为既有 AC-ITEM-001` 仍认领/只跳参照 AC | 是：`tests/test_atlas_workflow.py:1344` 参数表 skipped9–16、`:1352` 多 AC 窗口、`:1375` 端到端混合句；M 钉未覆盖守恒但既有 28 例窗口规则全绿 |
| C 合并后快检 | **基线不可信/超时/非 JSON（`rows_parsed=False`）仍 FAIL + 原 revert 提示**；**新引入/加重失败必须 FAIL**；pre 绿 post 红必须 rc=1；纯存量且 `detail` 变（exit 不同）仍 FAIL 且存量行只出现一次；`--no-check`/`--dry-run` 不跑任何快检 | 是：`tests/test_atlas_workflow.py:6099`（M436，混合引入）、`:6147`（基线不可信）、`:6076`（调用 2 次 / `--no-check` 0 次）、`:6040`（M435 纯存量）；`:6134-6144` 纯函数补 detail 变/空 fails 断言；既有两条恒红桩改条件桩仍验 rc=1/FAIL/revert。缺口：非 JSON / unavailable 未单列直测（见 m3） |
| D `atlas report` | **显式 `--offline` 必须 rc=0**（真实样本 rc=0）；**`--dry-run` rc=0 不落盘**；**`--sync-offline` 成功 rc=0 且写 `synced`、二次拒绝 rc=2**；无 token/发送失败 rc=1 且文件保持 `offline_pending`（可安全重试）；回写失败云端已成功仍 rc=0 + `delivery=remote` + `local_mark_synced=false` + 勿重发警示 | 是：`:115`（M437 离线/预览）、`:150`（M438 默认降级 rc=1）、`:180`（补传成功/防重）、`:219`（无 token/回写失败/坏文件/参数错误）、`:299`（`GIT_TERMINAL_PROMPT=0`）；缺口：`--offline + --sync-offline` 互斥与非法 meta `kind`、回写失败后重读 meta 未单断言（见 m2） |

## 3. DR1 / DR4 独立复核（含原始输出）

### 3.1 我实跑的原始输出

```text
$ shasum -a 256 proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md
216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837  proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md

$ git diff --name-only 5d5d412
.gitignore
CHANGELOG.md
DESIGN.md
_support/post_merge_check.py
_support/workflow_finish.py
_support/workflow_plan.py
docs/guide/quick-start.md
docs/innovations/self-reporting.md
docs/map/atlas-map.html
docs/map/cli.md
docs/map/gates.md
duty-review/QUEUE.md
duty-review/README.md
patches/project-wiring/agent-pointer.md
rings/facts/reference.md
scripts/atlas_report.py
scripts/atlas_review.py
scripts/atlas_workflow.py
scripts/preflight.py
shared/closeout.md
shared/gates.md
shared/global-rules.md
shared/independent-review.md
shared/single-source.md
tests/ci_smoke.list
tests/fixtures/platform_collected/common.json
tests/platform_skips.json
tests/test_atlas_report.py
tests/test_atlas_review.py
tests/test_atlas_workflow.py
tests/test_canonical_consistency.py
tests/test_preflight.py

$ git ls-files --others --exclude-standard
proposals/REVIEW-20261230-01-a-issues-157-160-pipeline-fixes.md
proposals/REVIEW-20261230-01-b-issues-157-160-pipeline-fixes.md
proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md

$ python3 scripts/closeout_derive.py --diff-base 5d5d412
本清单不含语义触发行，正文自查
本轮改动 35 个文件（atlas 自有对账面 23 个；业务面 12 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
[WARN] atlas 自有面文件未命中任何触发行：patches/project-wiring/agent-pointer.md（触发表可能漏了一行，或这张表该扩了）
rc=0
```

文件归属区分：本批 26 个 ours 已跟踪文件 + 3 个 proposals 新文件；并行 WIP 6 个文件（`.gitignore`、`duty-review/README.md`、`scripts/preflight.py`、`shared/closeout.md`、`tests/ci_smoke.list`、`tests/test_preflight.py`）仅计入 `closeout_derive` 总 35 文件，不在本次审查逻辑内。另发现 **ours 共享文件内混入非本批行**：`DESIGN.md:711-712`（D243/D244）与 `tests/fixtures/platform_collected/common.json:2219`（WIP preflight 节点）——见 M1/M2。

### 3.2 触发 (a)：不触发

- RFC §1 未引 `bugs.md` 任何同根归纳作引子族锚；r1/r2/r3 的 A/B 两路 findings 是对提案文本/测试规格的评审意见，不是同一运行弱点在真实运行中 ≥3 次复发。
- 四子案对 `bugs.md` 各族根因方向核对均不贴：A 不放宽门（少选仍 `scope_stale`，本次真实样本已证）；B 减少启发式误认领（多认 AC 是强加义务，不是放行坏产物）；C 只收窄 fail-closed 误咬归因且基线不可信仍红；D 把默认假成功 `0` 收紧为 `1` 并加显式离线/预览硬保证。结论：**触发 (a) 不触发**。

### 3.3 触发 (b)：不触发（逐条对照 `bugs.md` 8 条 `- 同根归纳` 行）

`bugs.md` 5 个含归纳行段、8 条行（行号 `9,10,16,17,19,30,37,46`）独立映射（基于我实跑的 35 文件 `git diff --name-only` 与本批 ours 26 文件清单）：

| 段 / 归纳行 | 路径族 | 本批改动面对照 | 结论 |
|---|---|---|---|
| structure `:9` 形态缺口骗过既有闸 | `adapters/`、结构抽取/渲染、`refresh_structure` | 未改适配器、结构抽取/渲染、`refresh_structure`；`rings/facts/reference.md` 只是事实契约文字 | 不命中 |
| structure `:10` 测试替身掩盖真实形态 | 门/守卫本体在测试中被整体 monkeypatch 替换 | 新测试的打桩只在外部边界：D 打桩 `get_token`/`send_github_issue`/一次 `mark_offline_synced`（`main`/`save_offline`/`read_offline_file` 真跑）；B 真调 `_ac_claim_skips` 与 `run(root,"plan",…)` 子进程；A 真调 `write_review_request` 与 `run(root,"--staged")` 端到端；C 走 `run(root,"worktree","merge",…)` 子进程或进程内只 patch 外部 `run_check` 包装（`attribute_baseline` 本体不打桩，C3 另直调本体）。无「门本体被替换」 | 不命中 |
| E2E `:16` 契约与生成器不同步 | `rings/e2e/`、`gen_e2e_scripts.py`、`validate_e2e_*` | 未触 E2E 契约/生成器 | 不命中 |
| E2E `:17` 节拍类门槛 | E2E 动作时序/探针 | 无 E2E 时序改动 | 不命中 |
| E2E `:19` 生成链默认值与真实条件不符 | 生成链默认值/运行环境判据 | 未改生成链默认值 | 不命中 |
| 执行层回收 `:30` 裸 `subprocess.run(timeout=)` 只杀直接子进程 | `proc_group`、门/校验执行器超时进程组回收调用点 | **最接近项**：`_support/workflow_finish.py:1247-1250` 新增 `archive_index_reminder` 的 `subprocess.run(..., capture_output=True, timeout=15)` 未走 `proc_group`。但：① `run_check` 的进程组调用点未改；② 该函数只跑只读本地 `git ls-files` / `git diff --no-ext-diff --name-only`，无写树孙进程、`capture_output` 禁分页、`--no-ext-diff` 禁外部 diff 驱动，且 `gates.md:151` 明示「git 等短命令不起长期孤儿，未强制」属既定接受边界；③ 15s 超时与 fail-soft 返回 None 不改树。**维持不触发**；残余建议（非阻断）：若未来扩展命令面，应迁 `proc_group.run_with_group_kill` 或补 `--no-textconv` | 不命中（边界已审） |
| 安装与装配 `:37` 装配残留物与守卫语义未分层 / 发版口径 | `install.sh`、`install.py`、adopt/update 守卫、发版脚本 | 未改安装器/守卫/发版脚本；`patches/project-wiring/agent-pointer.md` 只是指针文本，`closeout_derive` 的 WARN 属 `gates.md:62` 既定告警宇宙 | 不命中 |
| 自感知上报 `:46` 判据被形态满足（门假绿） | 可执行性判据被文本形态满足而放行坏产物的校验器判据子族（非 report CLI 协议本身） | D 改 `atlas_report` CLI 投递协议/退出码并把默认假成功 `0` 收紧为 `1`，新测试真正跑 `main()` + 落盘文件断言；C 改合并后快检归因（fail-closed 误咬），基线不可信仍 FAIL。异根，不因文件落在同名段标题下算同根 | 不命中 |

**DR4 结论：触发 (a) 不触发；触发 (b) 不触发。** 不改 `bugs.md`、不挂 D156 观察行。`closeout_derive` 原始输出与 RFC §4.5 一致（自动 1/2，人工 3/5/7/13，`patches/project-wiring/agent-pointer.md` WARN 属既定宇宙）。

### 3.4 DR1 复核

- C-2 收窄 `worktree merge` 后 `status="FAIL"`/退出 1/`revert_hint` 触发面，RFC §5 已给旧行号（`RFC-20261227-01:80-82,98-99`、原 `post_merge_check.py:24,141-154`、`agent-pointer.md:21`、`quick-start.md:149`）+ 新证据（真装配仓 `/tmp/atlas-clean-159` 合并 `d72536f` 的 revert 前/后 `validate_task_card` FAIL detail 逐字节不变；`finish` 暂存态下 `git revert` exit 128）+ 维护者四项拍板原话；实现与 D242 一致，`atlas_workflow.py` 退出码仍只用 0/1。
- A/B/D 分别维持 D240/D214、D-2、D241/D228/§15 凭据链，并全在 RFC §5 列明；未发现新推翻既有决策的未登记改动。DR1 无新增缺口。

## 4. 步骤 4 A 档七检查点核对（RFC §4.6.3 ①–⑦）

| # | 检查点 | 核对结果 | 证据 / 缺口 |
|---|---|---|---|
| ① | 复现路径 | **满足** | RFC §1 有 `/tmp/atlas-repro-157-160`（#157 派工/scope_stale）与 `/tmp/atlas-clean-159`（#159 合并 revert 后失败不消）；我实核两目录存在，旧样本脚本哈希分别等于 `5d5d412` 对应脚本；我另用当前包新装配仓重跑 A/B/C/D 全部落盘样本（§2.1） |
| ② | Red First（区分守恒） | **满足** | `/private/tmp/red-baseline-157-160.log`：`31 failed, 12 passed, 408 deselected`；`FAILED` 行 31 条、无一例 `ImportError/SyntaxError/ERROR collecting/AttributeError/TypeError/KeyError/IndexError/FileNotFoundError`；`-v` 日志 12 passed = 4 条既有 `test_staged_*` 守恒 + 8 条 B 参数表 `skipped9`–`skipped16` 正认领守恒，与作者声明一致 |
| ③ | 最小 diff | **部分不满足（M1/M2）** | 26 个 ours 文件与 RFC §3 逐项对应，无实现越界；但 `DESIGN.md:711-712` 混入非本批 D243/D244，且 `common.json/platform_skips.json` 混入并行 WIP 节点/基线；见 §8 M1/M2。另 `atlas_workflow.py:2168` 比 RFC 条件多 `"git_add_reminder"`（m1） |
| ④ | 边界值 | **大体满足，有覆盖缺口（m2/m3）** | D：`-->`/`<tag>`/换行/超长中文标题、CRLF、无尾换行（`bad2`）、回写 `OSError`、无 token/发送失败、`GIT_TERMINAL_PROMPT=0` 均有测试；**缺**离线 meta 非法 `kind`、`--offline + --sync-offline` 互斥。C：空 `fails`、基线 `rows_parsed=False`/超时、`detail` 变（exit 差）、pre 绿 post 红、`--no-check`/`--dry-run` 均覆盖；**缺** `archive_index_reminder` 含空格/中文路径测试、非 JSON 基线单列直测（m3）。B：多 AC 窗口与 8 条动词剥离守恒覆盖完整 |
| ⑤ | 状态转换 | **基本满足（1 处断言缺口 m2）** | `--sync-offline` `offline_pending → synced`、`synced` 拒绝重投 rc2、无 token 保持 pending（未改文件）有测试；回写失败窗口验 `rc=0`/`delivery=remote`/`local_mark_synced=False`/`勿重发`，但**未重读 meta 显式断言仍 `offline_pending`**。合并后快检状态：`ok`（纯存量）、`FAIL`（新引入/混合/基线不可信/detail 变）、`skipped(--no-check)`、`unavailable`/`ok` 既有路径均覆盖 |
| ⑥ | 回归范围 | **满足** | 全量日志 `/private/tmp/full-test-r246.log` 尾部 `3558 passed, 10 skipped, 14 subtests passed in 762.60s`；我实跑目标子集：`test_atlas_review.py + test_atlas_report.py` 75 passed；workflow 本批 -k 30 passed；三件套+gate_registry 44 passed（注：非派工单所称 57，见附录说明）；`atlas_check --fast` rc=0；既有 2 条恒红桩改为条件桩保留原断言（`M419`/`case=="ff"` 等），合理 |
| ⑦ | 闭环证据 | **满足（收口文字待补）** | Red First 日志、M434–M438 四段对拍日志（基线绿→变异红且 AssertionError 且红节点精确→还原 sha256 与当前文件前缀一致→复绿）、全量/门/探针日志、issue `#157`–`#160` 锚与 D242/M 锚齐全。注：RFC §7 仍为占位，按 §4.6 属「步骤 3 负责人亲测确认与可逆性记录」待回填项，不阻断本次代码审查结论，但**实现 commit 前必须补齐** |

## 5. 宣称 sweep 表

| 载体 / 行 | 宣称要点 | 实现/测试证据 | 判定 |
|---|---|---|---|
| `DESIGN.md:710` D242 | 四子案定案、被否项、M434–M438、DR4 复核口径 | 与实现/测试/门册一致；D242 本身准确。但 `:711-712` 混入 D243/D244 | 内容一致；**混入见 M1** |
| `CHANGELOG.md:9` `[Unreleased]` | ① A 派工范围/契约/指针；② B 9 短语+有界正则；③ C 归档提醒+基线归因；④ D 四开关+三态退出码+meta 头；升级注意 | 代码与测试逐项对应；`changelog_guard.py` PASS；无 `docs/guide/changelog.md` 镜像改动（手不手改均一致） | 有证据支撑 |
| `shared/gates.md:161` | report 判据扩投递模式/退出码；`〔数:用例数.test_atlas_report.py=10〕`；M437/M438；不查真实外网/真实钥匙串 | 实际 `def test_` 数=10；M437/M438 变异日志红节点精确；测试以 monkeypatch 替换外部边界、`main()` 真跑 | 一致（`--offline` 成功路径简写见 m5） |
| `shared/gates.md:166` | merge 前基线/合后归因各状态；`--staged` 口径；M434–M436；`revert_hint.hint=None` | 代码 `attribute_baseline`/`cmd_worktree`/`scope_section_lines` 与测试逐项对应；M434/M435/M436 日志 PASS | 一致 |
| `shared/global-rules.md:144-145` | 默认自动投递；`--offline` 不读凭据不联网；`--dry-run` 预览；退出码 0+remote 才算上云；默认 1+`[OFFLINE-QUEUED]`；补传 `--sync-offline` | 真实 D 样本 rc=0 `--offline`、rc=1 默认降级；旧 VETO 词已删且 `test_canonical_consistency -k veto` 绿 | 一致 |
| `docs/guide/quick-start.md:149` | 同树三前提；worktree `--name`；merge 基线差集归因；存量不退出 1 不给建议 | 与 `agent-pointer.md`/代码一致；旧 VETO 词 `红时当场出声并给出撤销提示` 已删 | 一致 |
| `docs/innovations/self-reporting.md:34,71-78` | 向用户说明真实投递结果；四新参数；凭据链+`GIT_TERMINAL_PROMPT=0`；三态退出码；补传防重/回写失败 0+remote；旧文件提示；升级注意 | 与 `atlas_report.py` 及测试一致；`:71` 「退出码 0」/`:73` 「单行 JSON」省略失败/参数错误分支（同文件 `:78` 已写三态） | 基本一致（m5 措辞精度） |
| `shared/independent-review.md:204` | `--staged` 应审口径单源正文 | 实跑脚本比对 `_STAGED_SCOPE_RULE_FALLBACK == 契约 `:204` 正文` 为 `True`；`_load_staged_scope_rule_text` 抽取返回纯正文、测试验证 `- 应审口径：{rule}` | 一致 |
| `shared/single-source.md:33` | 单源登记 `--staged 应审口径` | 行存在、与 §10.1 口径一致；无第二份正文 | 一致 |
| `rings/facts/reference.md:541` | 词表/有界正则/动词表三常量；保留 630 行；无第二处「两闭集」 | 行文本含 `AC_INVARIANT_PHRASES`/`AC_INVARIANT_EXTRA_PATTERNS`/`AC_CLAIM_VERBS`；实测 630 行 | 一致 |
| `patches/project-wiring/agent-pointer.md:19,21,24,27` | 同树三前提；worktree/串行主推荐；merge 归因；归档 `git add` 提醒；report 离线/降级/补传 | 与代码一致；29 行；`逐卡交错`/`整个暂存区` 保留；无旧 VETO 词 | 一致（`closeout_derive` WARN 属既定） |
| `scripts/atlas_workflow.py:24` docstring、`:2632` help | merge 前采基线、按差集归因、纯存量退出 0 不给建议 | 与 `cmd_worktree` 实现一致 | 一致 |
| `docs/map/*` | `workflow_plan.py 2526 行`、`workflow_finish.py 1690 行`、`atlas_workflow.py 2692 行`、变异上限 M438 | 实测行数 2526/1690/2692；`test_map_anchors.py` + `test_gate_registry.py` 绿 | 一致 |

未发现「宣称已落地但实现缺失」或自相矛盾项；Minor 措辞见 m5。

## 6. 逐子案代码审查

### A · `--staged` 派工口径（#157）

- `scripts/atlas_review.py:256-298`：`_STAGED_SCOPE_RULE_FALLBACK` 与 `shared/independent-review.md:204` 正文逐字相等（已实跑比对 True）；`_load_staged_scope_rule_text` 候选路径顺序、`^### 10\.1` 到下一 `^###` 切片、`[ \t]*` 行匹配、`- **--staged 应审口径**…：` 前缀清洗、fallback 均与 RFC §2.1 A.1 一致。未跨行、无叠字。
- `scripts/atlas_review.py:458-489`：`_scope_check_lines` 保留 `not globs` / `unavailable` / `empty` 三个早退在最前；`staged=True` 文案不再出现「疑似超出任务卡」；`staged=False` 文案与基线逐字一致（`paths_txt` 构造等价）。两调用点（`build_background`、`write_review_request`）均传 `staged=bool(getattr(args,"staged",False))`。
- `scripts/atlas_review.py:492-519`、`:677-697`：`scope_section_lines` 轮 1 列全部候选并写全进 `selected[]`/`completed[]`；轮 ≥2 不重列候选、指向**上文**「本轮必审」、明写继承不写 selected/completed；区间模式保持原两行。位置在 `*incremental` 之后、`## 产物` 之前，与现有 `--from..--to` 行为兼容。
- `scripts/atlas_review.py:1041-1044`：`_staged_candidates` 剔除 `review_artifact_prefixes(root) + TASK_CARD_PREFIX`，与 `_scope_matches` 根相对 `.atlas/tasks/` 豁免一致；`candidate_fingerprint` 不受影响。
- `build_background` 在 staged 时追加 `- 应审口径：{rule}` 位于范围边界后，与契约 cli 义务对应。
- 测试质量：A1 直调既有 `write_review_request` 并断言 `## 审查范围` 段；A2 真 `run(--staged --round 2)` 在临时 git 仓断言「本轮必审/不要写入」且无候选列表；A3 真 `stage` 文件 + 纯函数断言；A4 真 `build_background` + 单源抽取一致；A5 真两文件 `--staged` 全链 `review.json PASS` + `_scope_matches`。无把被测函数 monkeypatch 掉；A4 的 `getattr` 放在硬编码断言之后，改前仍为 AssertionError 红（日志已证）。

### B · AC 认领参照/否定词（#158）

- `_support/workflow_plan.py:555-593`：旧 19 项保持原顺序、末尾加 9 项（合计 28，无重复）；`AC_INVARIANT_EXTRA_PATTERNS` 4 条有界正则放最前整段剥离；`AC_CLAIM_VERBS` 与 `_AC_CLAIM_VERB_RE` 未动；docstring 与 `_warn_skipped_acs` 中段为 `不变声明/参照声明`（保留连续 `不变声明`、`未计入本卡 acs`、`WARN（AC 认领）` 与认领单独一行指引）。`_ac_claim_skips` 窗口边界逻辑未改，只扩剥离端。
- `rings/facts/reference.md:541` 三常量名称完整、无旧括号残留；`DESIGN.md:710` 描述一致；未动 `resolve_ac_domains`/`_card_affected_domains`（D-1 保持）。
- 测试质量：B1 17 条参数表（9 SKIP + 8 CLAIM/守恒；含 3 条额外边界）为纯函数直测；B2 用 `_plan_with_body` 真跑 `run(root,"plan",...)` 子进程，夹具真实 AC `AC-AAA-001`/`AC-HOME-001`，断言 `task.acs`、`affected_domains`、`skipped_acs`、stderr WARN，无恒真断言；B3 常量/正则单源断言。实跑真实样本 `req-ref` 得到 `acs=[]`、`skipped_acs=[AC-ITEM-001]`、`affected_domains=[]`；正认领反例 `req-claim` 仍 `acs=[AC-ITEM-001]`。

### C · 归档提醒 + 合并后快检基线归因（#159）

- `_support/workflow_finish.py:1239-1268`：`archive_index_reminder` 入口归一、非 git/空路径返回 None；`git -c core.quotePath=false ... -z`、`diff --no-ext-diff --name-only -z`、`capture_output=True`、`timeout=15`、`except (OSError, subprocess.SubprocessError)` 与非零 rc 返回 None；`files` 合并排序、返回 `{path, files, command}` 无冗余 `count`；只读不自动 `git add`。`cmd_finish` 在 `record_delivery` try/except 之后调用（传仓相对 `archive_dir`），`res["archived"]["git_add_reminder"]` 唯一键路径，文本/`--json` stderr WARN 分开；`cmd_archive` 传 `info["path"]`，JSON 项含可选 `git_add_reminder`，文本追加提醒。**注意 m1**：`:2168` 条件多加了 `"git_add_reminder"`，偏离 RFC 原条件（幂等 `already` + 未跟踪文件会被列入 `moved` 而非「无待归档项」）。
- `_support/post_merge_check.py:87-158`：`run_check` 四个 return 分支均带 `rows_parsed`（unavailable/timeout/非 JSON False，解析成功 True）；`attribute_baseline` 非 FAIL 分支清空两列表、`baseline_ok` 要求 pre/post `rows_parsed is True` 且 pre status ∈ {ok,FAIL}、`introduced` 独立列表推导、纯存量三条件抑制、else 固定 `introduced_fails=list(introduced)` 不 `or`，签名严格不相交；无 `suppressed_revert`。`render_text:180-214` 用 `"introduced_fails" in result` 判键、存量只进 `存量 FAIL`、`not fail_rows` 时输出详情、`status=="ok"` + 存量时输出「不给撤销」原因、`unavailable` 原分支保留。
- `scripts/atlas_workflow.py:2432-2469`：`pre_check` 在 `pre_merge_state` 后、merge 前运行；`--no-check` 两次都不跑（`pre_check=None`）；非 `--no-check` 经 `attribute_baseline`；`revert_hint` 按 FAIL / `pre_existing_fails` / 其它分档（始终 dict、非 FAIL hint None）；退出码仍 `EXIT_GATE_FAIL if status=="FAIL" else 0`。docstring `:24`、help `:2632` 已改，行数 2692 与地图一致。
- 测试质量：C1（M435）真 `run(root,"worktree","merge")` 子进程断言 rc0/`合并后快检：ok`/无 revert/存量行/JSON `pre_existing_fails`/纯函数；C2 真子进程 + 调用计数增量 2 与 `--no-check` 0；C3（M436）两套独立夹具分别测文本与 JSON（避免重跑 no-update 假红），精确列表等值 + 纯函数 detail 变/空 fails 断言；C4 进程内 `cmd_worktree` + 仅 patch `run_check` 外部边界（`attribute_baseline` 真跑），覆盖基线不可信；C5 既有两条恒红桩改条件桩并保留原函数名/M419/断言，合理必要；C6 archive JSON/文本 + finish JSON/stderr + `git add` 后 reminder None + 不存在路径。桩检查器写入 `.atlas/scripts` 并 commit，保持主树干净；调用计数文件放在 root 之外。实测真实样本 `/tmp/review-c-clean` rc=0，3 条存量 FAIL 逐条列出无 revert。

### D · `atlas report` 离线/预览/补传/三态退出码（#160）

- `scripts/atlas_report.py:52-78`：`get_token` 保留环境变量与 `git credential fill`，显式 `env={**os.environ, "GIT_TERMINAL_PROMPT":"0"}`；`--offline`/`--dry-run` 分支在代码路径上不调用 `get_token`。
- `:113-179`：`_format_offline_meta` 对 `<`/`>` 转 `\u003c`/`\u003e`（JSON 转义防 `-->` 提前闭合）；`save_offline` 排他 `x` + 递增、写 `meta + \n + body`；`read_offline_file` 校验头/换行/meta dict/title 非空/kind ∈ KINDS/delivery_status 闭集；`mark_offline_synced` 读原 meta、保权限 best-effort、mkstemp + `os.replace`、`finally` 清残留。**注意 m4**：`main()` `:296-300` 只捕 `OSError`，而 `mark_offline_synced` 会二次 `read_offline_file`（可抛 `ValueError`/`UnicodeError`，TOCTOU 下绕出 traceback）。
- `:225-343`：模式互斥与缺参走 `parser.error`（SystemExit 2）；其余文件/落盘/重复同步错走 `emit_error` 返回 2（`--json` stdout 单行 `{"delivery":"error",...}`，已知 path 附 path）；`--dry-run` 不读 token/不落盘/rc0；`--offline` 落盘失败 rc2、成功 rc0 + `[OFFLINE-QUEUED]` + 补传命令；默认路径 `format_markdown` 只在该三分支计算，`--sync-offline` 用文件 `offline_body`；`--sync-offline` 发送段与回写段独立 try，POST 成功后回写失败仍 rc0 + `delivery=remote` + `local_mark_synced=false` + 双侧勿重发警示；无 token/发送失败 rc1 且文件不改。`--sync-offline` 用 `meta["title"]`（不带 kind 前缀）与 `meta["kind"]`，`send_github_issue` 内拼一次 `[kind]`。文档 `--help` 无禁字 `--context`（既有测试绿）。
- 测试质量：D1（M437）monkeypatch 外部 `get_token`/`send_github_issue` 间谍记录计数列表，真 `main()` + 真落盘文件读首行 meta + 独立 `dry_root` 断言不创建目录；D2（M438）参数化 no_token/http_error 真 `main()`，断言 rc1/JSON/离线文件/显式 `--offline` rc0；D3 补传成功参数（title/kind/body 无 meta 头）、二次 rc2 且发送仍 1 次、无 token rc1、坏文件 rc2、回写失败 rc0 + 勿重发；D4 meta 恶意标题往返、CRLF、POSIX 权限 `from _platform import is_posix`（无裸平台条件）；D5 `fake_run(*args, **kwargs)` 捕获 env 断言 `GIT_TERMINAL_PROMPT == "0"`。既有 `test_offline_reports_keep_distinct_bodies_on_same_second` 改为断言首行 meta title 与 `rest == str(i)`，保留 #146 并发不覆盖原意。真实 D 样本（§2.1）验证离线文件 `\u003e` 转义与默认降级 rc1。

## 7. 测试质量抽查补充

- **真实入口 vs 替身**：A1/A4 直调既有函数是函数级单测；A2/A5 走真实 `run()` 子进程；B2 走真实 `plan` 子进程；C1/C2/C3/C6、C5 走真实 `worktree`/`archive`/`finish` 子进程；C4 是进程内 `cmd_worktree` 只替换外部检查调用 `run_check`（属外部检查器边界，未替换 `attribute_baseline` 本体）；D 全程真 `main()`，只替换网络/凭据/写回失败边界，并真实读写落盘文件。未发现「把门/判据本体 monkeypatch 掉测外层命令」的假绿模式。
- **既有测试改动合理性**：`tests/test_atlas_workflow.py:5885,5900` 两条恒红桩测试改为 `fail_when new.txt` 条件桩并 commit，原函数名/docstring/M419/`rc==1`/`合并后快检：FAIL`/`git revert -m 1`/`case=="ff"|"merge"` 全保留；这是基线归因后的必要更新（恒定失败现在应走 rc0），不是弱化门。其余既有 post_merge 14 条/28 例 AC 窗口/WARN 措辞钉均未删改。
- **锚一致性**：M434 变异注入实为 `lines.extend(...)` → `pass`（不是字面 `for p in []`，语义等价，日志红集恰 1 节点）；M434–M438 日志 restored sha 前缀与当前文件哈希一致（`62ca6c3e`/`a3159bb1`/`58ad0ce2`）；各门册 `〔数:用例数〕` 与地图行数锚通过三件套。

## 8. Findings 清单

### Critical

无。

### Major

#### M1（Major，提交边界）`DESIGN.md:711-712` 混入非本批决策行 D243 / D244

- **问题**：`git diff 5d5d412 -- DESIGN.md` 新增 3 行：D242（本批，RFC §3 要求）与 `D243`、`D244`（月复盘 C6/C7，不在 RFC-20261230-01 范围，且 D244 引用并行 WIP `duty-review/README.md` §3）。`git add DESIGN.md` 会把无关决策并入本批。
- **建议修法**：提交本批时只暂存 D242 行（如 `git add -p DESIGN.md` 选第一行；或在隔离工作树重放 D242 单行），D243/D244 留给其所属会话；不要修改/回退并行会话内容。
- **证据**：`git diff 5d5d412 -- DESIGN.md` 显示 `+| D242 …`、`+| D243 …`、`+| D244 …`；工作树 `wc -l DESIGN.md = 732`。

#### M2（Major，提交后 HEAD 自红风险）平台夹具 / 收集基线混入并行 WIP `tests/test_preflight.py` 新节点

- **问题**：`tests/fixtures/platform_collected/common.json:2219` 新增 `tests/test_preflight.py::test_test_change_also_selects_sync_artifacts_when_present`（不是 RFC §3 测试范围，属并行 WIP 文件 `tests/test_preflight.py`），`tests/platform_skips.json:5,19,33,49` 的 `collected` 由 `3528` 改 `3568`（含该节点）。若本批单独提交（WIP 未入库），干净 HEAD 上实时收集少 1 节点，`tests/test_platform_skips.py`（`ATLAS_TEST_ENV` 下 live collect 校验）与三轨基线会失配；不提交本夹具则本批新增 39 节点又缺基线。两种单边提交都会红。
- **建议修法**：二选一并在收口记录写明：① 等并行 WIP（含 `tests/test_preflight.py`）先落库，再提交含 `3568` 的本批夹具；或 ② 在只含本批改动的干净临时 worktree 跑 `sync_artifacts.py` 重算 `common.json` / 各轨差异 / `baselines.collected`（应为 3567），单独落本批夹具。不得手改 WIP 文件。
- **证据**：`git diff 5d5d412 -- tests/fixtures/platform_collected/common.json` 第 2219 行新增上述节点；`tests/platform_skips.json` 四轨 `collected: 3568`；`git diff --name-only 5d5d412` 同时含 WIP `tests/test_preflight.py`（未提交）。

### Minor

#### m1（Minor，与冻结规格不一致）`scripts/atlas_workflow.py:2168` `cmd_archive` 多加了 `"git_add_reminder"` 进入 moved 条件

- **问题**：RFC §2.1 C-1.2 明确原条件是 `info["status"] == "moved" or any(info.get(k) for k in ("context_updated", "index_updated", "index_warning"))`，且说幂等重跑 `already` 且无变化不进 `moved` 也合理。实现把 `"git_add_reminder"` 加入 `any(...)`，使 `archive --unit` 对已归档且有未跟踪文件的卡再跑时输出为「归档 1 项 / status already」而非「无待归档项」。
- **建议修法**：若无意改该语义，恢复原条件（放在 `moved.append` 前的 `info` 写提醒足够首次归档显示）；若有意扩大，在 RFC §7 记录并补幂等重跑测试。当前无测试覆盖该 already+untracked 分支。
- **证据**：`git diff 5d5d412 -- scripts/atlas_workflow.py` hunk `:2165-2169`；RFC §2.1 C-1.2 原文。

#### m2（Minor，测试覆盖缺口）D 的两个 RFC 边界未钉死 + 回写失败后未重读 meta

- **问题**：`tests/test_atlas_report.py:219-267` 只测了 `--offline --dry-run` 互斥与无 meta 头/无尾换行坏文件，未覆盖 RFC §3 D3/D4 列出的 `--offline + --sync-offline` 互斥与坏 meta `kind`/`title`；回写失败窗口未重读离线文件断言 `delivery_status` 仍为 `offline_pending`（RFC D3 要求）。代码实现已包含对应逻辑，属防回归覆盖缺口。
- **建议修法**：在 `:219` 测试补两组参数（互斥、`kind: "bogus"` meta）与一次 `read_offline_file(path)[0]["delivery_status"] == "offline_pending"` 断言。
- **证据**：`tests/test_atlas_report.py:115-297` 全文；代码 `scripts/atlas_report.py:231-235,155-158` 已覆盖但测试未钉。

#### m3（Minor，测试覆盖缺口）C 的归档提醒路径含空格/中文与非 JSON/unavailable 基线未直测

- **问题**：`tests/test_atlas_workflow.py:6178-6224` 只用纯 ASCII 目录/`notes.txt`，未覆盖 RFC §4.6 ④ 所列「路径含空格中文」；`test_worktree_merge_baseline_untrusted_keeps_fail_and_revert` 只注入 timeout `rows_parsed=False`（`run_check` 的 unavailable/非 JSON 分支仅由既有 `test_post_merge_check_*` 间接覆盖，未断言 `rows_parsed=False` 与 `attribute_baseline` 组合）。代码行为正确（`-z` + `core.quotePath=false`、`baseline_ok` 已检查 `rows_parsed is True`）。
- **建议修法**：在 archive 测试加一个带空格/中文文件名的临时卡/子目录断言 `files` 与 `command`；在 C4 参数化 pre 为 `status=unavailable` / 非 JSON `detail` 分支断言仍 FAIL + revert。
- **证据**：`tests/test_atlas_workflow.py:6178-6240`、`:6147-6176`；代码 `_support/workflow_finish.py:1250-1258`、`_support/post_merge_check.py:129-135`。

#### m4（Minor，并发健壮性）`scripts/atlas_report.py:296-300` 回写段只捕 `OSError`，`mark_offline_synced` 二次读文件可抛 `ValueError` / `UnicodeError`

- **问题**：`--sync-offline` 先 `read_offline_file` 成功再 POST；POST 成功后调 `mark_offline_synced`，其内部 `:164` 再次 `read_offline_file`。若两次读之间文件被外部改坏（TOCTOU），会抛 `ValueError`/`UnicodeError` 而非 `OSError`，绕过 `except OSError` 变成未捕获 traceback + 非 0 退出/无 JSON，违背「云端已投递 ⇒ rc=0 + delivery=remote」不变式。
- **建议修法**：把回写段捕获改为 `except (OSError, ValueError, UnicodeError) as exc`（或让 `mark_offline_synced` 接收已读 meta/body 避免二次校验），仍按 `local_mark_synced=False` + 勿重发警示返回 0。
- **证据**：`scripts/atlas_report.py:293-315,162-179`；RFC §2.1 D.4 第 4–5 步。

#### m5（Minor，文档精度）`docs/innovations/self-reporting.md:71,73` 成功路径措辞省略失败分支

- **问题**：`:71` 写 `--offline`「退出码 0」，实际落盘失败返回 2；`:73` 写 `--json`「stdout 输出单行 JSON」，实际参数错误由 argparse 走 stderr/SystemExit(2) 无 JSON（同文件 `:78` 与实现已写明三态）。不构成行为矛盾，但对外口径可更精确。
- **建议修法**：`:71` 改「成功时退出码 0（落盘失败返回 2）」，`:73` 补「参数错误走 argparse 报错（exit 2）」；由 CHANGELOG/口径一致复核 `gates.md:161` 同类简写。
- **证据**：`docs/innovations/self-reporting.md:71,73,78`；`scripts/atlas_report.py:225-244`；RFC §2.1 D.4。

## 9. 复跑命令与原始输出附录

### 9.1 目标测试子集与三件套（我实跑）

```text
$ uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_atlas_review.py tests/test_atlas_report.py -q
75 passed in 62.25s (0:01:02)

$ uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_atlas_workflow.py -q -k 'ac_reference or ac_claim_reference or reference_declaration or mixed_claim or worktree_merge_pre_existing or worktree_merge_runs_pre or worktree_merge_mixed or worktree_merge_baseline_untrusted or worktree_merge_post_check or worktree_merge_json_reports or archive_json_and_finish_json or finish_json_exposes_git_add'
30 passed, 346 deselected in 12.64s

$ uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py tests/test_gate_registry.py -q
44 passed in 13.15s
```

> 说明：派工单称三件套 57 passed；我实跑上述 4 文件 `--collect-only` 确为 44 tests（逐文件合计 44），结果全绿但数量与 57 不一致，请作者核对是否当时多跑了额外文件（如 `test_platform_skips.py` 之外的文件）——不影响本批结论，仅记录口径差异。

### 9.2 门与账本（我实跑）

```text
$ python3 scripts/atlas_check.py --fast
OK
... 后置登记 新增文本无未登记后置措辞（base=HEAD）；后置账本 open 10｜到期 0｜临期 0
rc=0

$ python3 scripts/atlas_defer.py report
总计 28｜open 10｜到期 0｜临期 0｜done 10｜dropped 8

$ python3 scripts/changelog_guard.py
PASS：range origin/main..HEAD（1 提交）无触装配面的 feat/fix 提交（纯 docs/test/chore 批豁免）
rc=0
```

### 9.3 全量、Red First、变异日志核验（作者留存，我核读取）

```text
$ tail /private/tmp/full-test-r246.log
3558 passed, 10 skipped, 14 subtests passed in 762.60s (0:12:42)

$ grep -c '^FAILED ' /private/tmp/red-baseline-157-160.log        # 31
$ grep -c 'AssertionError' /private/tmp/red-baseline-157-160.log   # 93
$ grep -nE 'ImportError|SyntaxError|ERROR collecting|AttributeError|TypeError|KeyError|IndexError|FileNotFoundError' /private/tmp/red-baseline-157-160.log  # 无命中
# -v 日志中 12 passed = test_staged_mode_runs_successfully / test_staged_mutex_with_from_to /
# test_staged_paths_keeps_both_sides_of_rename / test_staged_review_records_deleted_side_of_rename
# + test_plan_ac_reference_and_negation_skips[skipped9..skipped16]（8 条正认领守恒）

$ cat /private/tmp/m434_m438_run.log  # 摘要
M434 anchor count=1; baseline green; mutated rc=1 hasAssertion=True badErr=False
  red_nodes=['tests/test_atlas_review.py::test_staged_dispatch_lists_all_staged_candidates_for_selection'];
  restored byte-exact=True sha256=62ca6c3ec5d3ab4d; re-green ok
M435 ... restored sha256=a3159bb1dd576ab1 ... PASS
M436 ... restored sha256=a3159bb1dd576ab1 ... PASS
M437 ... restored sha256=58ad0ce28aa09131 ... PASS
M438 ... red_nodes=[no_token, http_error] restored sha256=58ad0ce28aa09131 ... PASS
ALL PASS
```

> 我未重跑变异脚本（遵守审查只读，避免临时改写仓内代码）；已审阅 `/private/tmp/run_m434_m438.py` 的唯一命中/AssertionError/`finally` 字节还原与 sha256 核对逻辑，并核对日志 restored sha 前缀分别等于当前 `scripts/atlas_review.py`（`62ca6c3e…`）、`_support/post_merge_check.py`（`a3159bb1…`）、`scripts/atlas_report.py`（`58ad0ce2…`）的实际哈希。

### 9.4 关键文件哈希（当前工作树）

```text
216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837  proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md
62ca6c3ec5d3ab4d69af16f03dfa5247f2f5f828add58e02666ad62cc3dbf762  scripts/atlas_review.py
58ad0ce28aa091314f05a1dd4859c57aa47919b89d210675cc331b20ea33f228  scripts/atlas_report.py
7d3df5403e242de23413c6c7634f15c386575d2f958fe08679aed2f76101d142  _support/workflow_plan.py
a3159bb1dd576ab1de430929232255b12d73288fb880d93279c5ddccd1fd0f18  _support/post_merge_check.py
d73b6ef4913cbbc49e31eeb2bd2f44c48fb45b18771c20b74507c645b2826b06  _support/workflow_finish.py
23b33b980e4c113d08a171c7227bfd5354db87f74fb4ebbfe782106907e720cf  scripts/atlas_workflow.py
```

### 9.5 实跑真实样本命令摘要（均在 `/tmp`，未写仓内）

- A：`bash install.sh --target /tmp/review-c-sample --force` → `plan --unit TA/TB` → 暂存 `server/a.py`+`server/b.py` → `verify --unit TA --json`（rc2 PENDING，新派工单见 §2.1）→ 改写 `cli.json` 仅 `server/a.py` → `verify --unit TA --json`（rc1 `scope_stale`，`review.json` 仍 PASS）。
- B：`requirement --slug req-ref --text '<#158 原句>'` + 置已确认 → `plan --unit T-REF --requirement product/requirements/req-ref --json`（`acs=[]`, `skipped_acs=[AC-ITEM-001]`）；另 `req-claim` 正认领反例（`acs=[AC-ITEM-001]`）。
- C：`bash install.sh --target /tmp/review-c-clean --force` + git 仓放未跟踪归档卡 `OLD1` → `atlas_check --fast --json` 预检 3 FAIL → `worktree init --name side2` → 分支提交 `s2.txt` → 主树 `main2` 前进 → `worktree merge --name side2`（rc0，`合并后快检：ok…存量 FAIL…不给撤销本次合并建议`）。
- D：`atlas_report.py --root /tmp/review-c-d-root --offline --title '离线样本：含 --> 与引号"标题' --conflict … --kind bug --trigger user --json`（rc0，离线文件首行 meta `\u003e` 转义）+ 默认无 token 降级 `--json`（rc1，0.45s，`delivery=local_offline`, `offline_requested=false`，stderr `WARN: 云端投递未完成…`）。

### 9.6 等待作者收口前补做（非代码 finding）

- RFC §7 落刀批记录仍为占位；按 RFC §4.6 需在实现 commit 前完成：步骤 3 负责人亲测复核与可逆性确认记录、A 档七检查点自查回填、M1/M2 提交边界处理、以及修后逐路径 `git add`（不碰 6 个 WIP 文件）。

## 10. r2 修后复核（2026-12-30，c 路 fresh-context）

### 10.1 基线变化（复核时实核）

- 复核时主仓 `HEAD` 已由并行会话推进至 `c3f2a99c8e920175357c884b100a85d92d4e682f`（`fix(tooling,docs): 月复盘预防实践…`，含 `DESIGN.md` D243/D244、`tests/test_preflight.py` 新节点 `test_test_change_also_selects_sync_artifacts_when_present` 及其夹具基线 3529）。
- 当前可提交面 = `c3f2a99` + 本批 26 个 ours 文件（`git diff --name-only HEAD` 仅此 26 个 + 并行 WIP `.gitignore`）；隔离树 `/private/tmp/atlas-iso-157-160` 实测 `HEAD = c3f2a99`，与主树 26 个 ours 文件逐文件 SHA-256 比对 **0 差异**（`diff main vs iso = []`）。
- RFC 冻结哈希复核：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md` 仍为 `216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837`（未变）。
- 26 文件当前哈希：`atlas_review.py 62ca6c3ec5d3ab4d…`、`atlas_report.py 80f8f40005305987…`、`workflow_plan.py 7d3df5403e242de2…`、`post_merge_check.py a3159bb1dd576ab1…`、`workflow_finish.py d73b6ef4913cbbc4…`、`atlas_workflow.py 2eeefa4d148b69c5…`（与作者所述一致）。

### 10.2 逐条闭合表（每条均以实读 diff / 实跑为准，不只信文字）

| finding | 状态 | 实核证据 |
|---|---|---|
| **M1** `DESIGN.md` 混入 D243/D244 | **已闭合** | D243/D244 已随并行提交 `c3f2a99` 入库（`git show --stat c3f2a99`：`DESIGN.md 2 ++`）。主树 `git diff --numstat HEAD -- DESIGN.md` = **`1 0`**，`git diff HEAD -- DESIGN.md` 仅 `+| D242 …` 一行；`DESIGN.md` 工作树保留原样。`/private/tmp/d242-only.patch` 实测 `git apply --stat` = `DESIGN.md \| 1 +`（1 insertion），与当前相对 HEAD 的差异等价（现已不再必需，直接 `git add DESIGN.md` 只带 D242）。`git diff HEAD -- CHANGELOG.md` 仅追加 1 条 `[Unreleased]` 条目，与并行提交同节并列无冲突；其余 25 个 ours 文件对 HEAD 无并行冲突（两套改动文件集无交叠） |
| **M2** 夹具混入 WIP preflight 节点 / 基线失配 | **已闭合** | 并行提交落库后，主树与隔离树夹具均为 **3570 节点**（= `c3f2a99` 自带 3529 含 preflight 节点 + 本批 41 节点），`tests/platform_skips.json` 四轨 `collected=3570`；`git diff HEAD -- tests/fixtures/platform_collected/common.json` 相对 `c3f2a99` 仅 `+41 / -0`（列出的 41 个全为本批新增节点，不含 preflight 节点）；隔离树 `sync_artifacts.py --check` 实测输出 `联动税同步 @ atlas-iso-157-160（实时 collected 3570 节点）/ 检查结果：全绿` rc=0；主树 `ATLAS_TEST_ENV=macos` 跑 `test_platform_skips.py test_map_anchors.py test_canonical_consistency.py test_gate_registry.py test_atlas_report.py` = **55 passed**（`check_live_collect` 真跑通过）。注：作者所述「隔离树 3569」是并行提交落库前快照，现已随 `c3f2a99` 前置到 3570，仍一致 |
| **m1** `cmd_archive` 条件多 `git_add_reminder` | **已闭合** | `scripts/atlas_workflow.py` 现为 `if info["status"] == "moved" or any(info.get(k) for k in ("context_updated", "index_updated", "index_warning")):`，与 RFC §2.1 C-1.2 原条件逐字一致（`git diff HEAD -- scripts/atlas_workflow.py` 已核） |
| **m2** D 测试缺口（离线 pending / 非法 kind / 空 title / 互斥） | **已闭合** | `tests/test_atlas_report.py:255-280` 新增 `meta_after, _ = mod.read_offline_file(path); assert offline_pending`、`bad3`（`kind="bogus"` → rc2）、`bad4`（`title="  "` → rc2）、`--offline --sync-offline` → SystemExit 2；测试函数数仍 10（`gates.md:161` 计数一致，`test_canonical_consistency` / `test_gate_registry` 绿） |
| **m3** C 测试缺口（中文空格路径 / unavailable / 非 JSON 基线） | **已闭合** | `tests/test_atlas_workflow.py:6147-6171` `test_worktree_merge_baseline_untrusted_keeps_fail_and_revert` 参数化为 `timeout` / `unavailable` / `non_json` 三节点，均断言 rc1、`status=="FAIL"`、`revert_hint.hint` 非空、`introduced_fails == [new-door]`、`pre_existing_fails == []`；`:6235-6240` 新增 `sp_rel = ".atlas/tasks/archive/2026-12/中文 卡"`、`笔记 一.txt` 直调 `archive_index_reminder` 断言 `command` 与 `files`。主树 `-k` 实跑 **28 passed** |
| **m4** 回写段只捕 `OSError` | **已闭合** | `scripts/atlas_report.py:298` 现为 `except (OSError, ValueError, UnicodeError) as exc:`；`main()` 回写失败分支仍 `local_mark_synced=False`、`delivery=remote`、`rc=0` 并双侧警示（实读 `:294-315`） |
| **m5** `self-reporting.md:71,73` 措辞精度 | **已闭合** | `:71` 已改「成功退出码 0，落盘失败返回 2」；`:73` 已补「参数错误由 argparse 走 stderr 报错退出 2、无 JSON」；与 `atlas_report.py:225-244` 及 `:269-283` 行为一致 |

**新增证据核读**：
- Red First 最终测试文件重产：`/private/tmp/red-baseline-157-160.log` 尾部 `33 failed, 12 passed, 408 deselected`；`grep -c '^FAILED '` = 33；`grep -c AssertionError` = 99，`ImportError|SyntaxError|ERROR collecting|AttributeError|TypeError|KeyError|IndexError|FileNotFoundError` 零命中；33 = r1 的 31 条 + m3 参数化新增 2 条（`[unavailable]`/`[non_json]`），扫描清单逐条核对全为预期节点；12 passed 仍为 4 条既存 `test_staged_*` + 8 条 B 正认领守恒参数。
- M434–M438 重跑：`/private/tmp/m434_m438_run.log` 5/5 PASS；restored sha 前缀 `62ca6c3e`（atlas_review）、`a3159bb1`（post_merge_check）、`80f8f400`（atlas_report）均等于当前文件实测哈希。
- 隔离树全量：`/private/tmp/full-test-iso.log` 尾部 `3559 passed, 10 skipped, 14 subtests passed in 987.92s`；`/private/tmp/iso-twin.log` `44 passed`；`/private/tmp/iso-check.log` / `iso-selfcheck.log` / `iso-probe.log` 作者已留，`closeout_derive` 输出与主树一致（自动 1/2、人工 3/5/7/13、WARN `patches/project-wiring/agent-pointer.md` 既定宇宙；隔离树对 `5d5d412` 计 35 文件含并行提交，对 `HEAD` 计 30 文件即本批 26 + 3 proposals + `.gitignore` 外的其余差异，均为预期）。
- DR1 / DR4：本轮修复只动原 26 个 ours 文件内的实现 / 测试 / 文档，无新增路径族；DR4 触发 (a)/(b) 维持**不触发**（m4 的 `except` 放宽是把已上云场景下二次读盘异常归入原 rc=0 + 勿重发不变式，不是放宽门判据；不贴 `bugs.md:46` 族）。

### 10.3 我实跑的命令与原始输出摘录

```text
$ shasum -a 256 proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md
216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837  proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md

$ git rev-parse HEAD && git log --oneline -2
c3f2a99c8e920175357c884b100a85d92d4e682f
c3f2a99 fix(tooling,docs): 月复盘预防实践——联动税预检、计数去手抄与发版/观察室约定
5d5d412 chore(installer): 清偿 guard-untracked 基线包摘要戳欠账（基线 95f7e1a）

$ git diff --numstat HEAD -- DESIGN.md
1	0	DESIGN.md

$ git diff HEAD --stat -- tests/fixtures/platform_collected/common.json tests/platform_skips.json
 tests/fixtures/platform_collected/common.json | 41 +++++++++++++++++++++++++++
 tests/platform_skips.json                     |  8 +++---
（common.json 相对 c3f2a99 增 41 / 删 0，41 个均本批新增节点；四轨 collected=3570）

$ git apply --stat /private/tmp/d242-only.patch
 DESIGN.md |    1 +
 1 file changed, 1 insertion(+)

$ diff(main vs iso, 26 ours files sha256) -> []
（隔离树 HEAD = c3f2a99；26 个本批文件与主树逐字节一致）

$ (iso) uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py --check
联动税同步 @ atlas-iso-157-160（实时 collected 3570 节点）
检查结果：全绿
rc=0

$ (main, ATLAS_TEST_ENV=macos) uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py tests/test_gate_registry.py tests/test_atlas_report.py -q
55 passed in 11.20s

$ (main) uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_atlas_workflow.py -q -p no:cacheprovider -k 'worktree_merge_baseline_untrusted or archive_json_and_finish_json or worktree_merge_pre_existing or worktree_merge_mixed or worktree_merge_runs_pre or ac_reference or reference_declaration or mixed_claim or ac_claim_reference'
28 passed, 350 deselected in 11.21s

$ (main) python3 scripts/atlas_check.py --fast
OK（后置登记：新增文本无未登记后置措辞（base=HEAD）；后置账本 open 10｜到期 0｜临期 0）
rc=0

$ grep -c '^FAILED ' /private/tmp/red-baseline-157-160.log      # 33
$ grep -c 'AssertionError' /private/tmp/red-baseline-157-160.log  # 99（33 条均为断言红；无 ImportError/SyntaxError/收集错）
$ tail -3 /private/tmp/red-baseline-157-160.log
33 failed, 12 passed, 408 deselected in 7.70s

$ tail /private/tmp/full-test-iso.log
3559 passed, 10 skipped, 14 subtests passed in 987.92s (0:16:27)

$ tail /private/tmp/m434_m438_run.log
M434 … restored byte-exact=True sha256=62ca6c3ec5d3ab4d … RESULT M434: PASS
M435 … restored byte-exact=True sha256=a3159bb1dd576ab1 … RESULT M435: PASS
M436 … restored byte-exact=True sha256=a3159bb1dd576ab1 … RESULT M436: PASS
M437 … restored byte-exact=True sha256=80f8f40005305987 … RESULT M437: PASS
M438 … restored byte-exact=True sha256=80f8f40005305987 … RESULT M438: PASS
ALL PASS
```

### 10.4 r2 结论

**通过**。

- 全部 2 Major + 5 Minor 均实质闭合（上表逐条有实读/实跑证据）；无新增 Critical / Major / Minor。
- 残留观察（不阻断，收口时如实记）：
  1. 隔离树全量日志 `/private/tmp/full-test-iso.log`（3559 passed）是对 `c3f2a99` 落库前的 3569 节点快照（`5d5d412` + 本批 41 新节点）跑的；并行提交落库后当前待提交树为 `c3f2a99` + 本批（3570 节点，多出 1 个并行提交自带的 `test_preflight` 节点）。该增量仅来自并行提交自身并已过其提交门；本批在主树重跑的 55 + 28 节点、`atlas_check --fast`、隔离树 `sync_artifacts --check` 全绿。按「不改并行 WIP / 不重复跑 16 分钟全量」的只读纪律未再重跑整仓全量，如维护者要求可在提交前补一次最终树全量。
  2. 提交时排除 `.gitignore`（并行 WIP，仍 `M`）；`.gitignore` 之外的 26 个 ours 文件与 3 个 proposals 文件均属本批。
  3. RFC §7 落刀批记录仍待作者按 §4.6 回填（步骤 3 负责人亲测确认与可逆性记录、A 档自查、提交锚与 golden 重录）。
