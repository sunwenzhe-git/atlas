# ANALYSIS-20261227-03 · worktrunk 并行 worktree 工具链（机制拆解）

> **关联 QUEUE 行**：观察室「外部情报·worktrunk 并行 worktree 工具链（回访件）」（2026-12-27 Trending 周扫）。
> **性质**：回访件，**非 DR1 重案**（`duty-review/README.md:28` 口径）。2026-11-07 RFC-20261107-01 §6.2 C3 已对 `wt merge` / `hash_port` 判不采纳，本备忘只评当时未覆盖的新机制形态。旧裁决否定理由两半分记：**机制面**（squash/rebase 改历史与提交纪律冲突、D148 不走 dev server，`proposals/RFC-20261107-01-impl-phase-discipline-and-skill-budget.md:94-95`）；**安装面**（brew 4 次 EPERM，`:281-307`；本轮未复验本机，评审代核 `command -v wt` 无 / `brew list` 无 / Cellar 无，与 11-07 残留痕迹一致）。
> **取证口径**：worktrunk.dev 主页 + `/hook/` + `/merge/` + `/tips-patterns/` 四页 2026-12-27 已读（本会话）；`/step/`、`/config/`、`/list/`、LICENSE-MIT/LICENSE-APACHE 五件由评审轮 2026-12-27 实抓补核（标注「评审实核」处）；源码未读；`wt` 本机未安装，行为均为文档口径；版本 0.85.1、`MIT OR Apache-2.0`（Cargo.toml `:94`/`:101` 评审实核；`/LICENSE` 404 属实，双文件 `LICENSE-MIT`/`LICENSE-APACHE` 各 200）。
> **结论一句话**：判不立项（按现行 G0/G1 口径逐件判，非旧「无病案」门槛）——C1（pre-merge 本地门）**改挂同日待拍板案 21 件 1 作对照件**（件 1 已选「合并后探测器」形态、worktrunk 是「合并前闸」替代形态，F4 病案试点已现）；C5（多 worktree 总览）受益面待真实并发出现；其余挂观察级；旧裁决两半均无翻案证据。

## 1. 病灶与 Atlas 对应面对照

| worktrunk 面 | Atlas 现状（HEAD `d376660` 实核） | 出处 |
|---|---|---|
| worktree 创建/切换/合并一条命令链（`wt switch -c -x` / `wt merge`） | `atlas workflow worktree init\|merge` 已落（2026-12-24 试点产品化），init 带 `.atlas` 装配件拷贝 | `scripts/atlas_workflow.py:23`（命令面）、`:2254-2258`（F1 装配拷贝解法） |
| 多 worktree 状态总览（`wt list`：staged/领先/未推/CI/agent 状态） | `atlas workflow progress` 单卡四格只读探针（paths 内/外暂存分类） | `_support/workflow_progress.py:48-63`（`_classify_staged`；评审实核：`:47` 为空行，`fc39b40`→`d376660` import 区 +3 行推移，本锚按 HEAD 重核） |
| pre-merge hooks = 合并前闸（失败中止合并） | **`worktree merge` 路径无机器检查**（`:2323-2365` 评审实核：无门，仅 `:2333`/`:2356` 打印「请跑 atlas_check --fast」）；**F4 病案试点已现未解**（finish 放行的卡合并后 `atlas_check --fast` 红，3 类 × 2 卡） | `research/2026-12-24-parallel-worktree-pilot.md:28`（F4 记录）、`:50`（「F2/F4 仍指提示面」）；同日案 21 件 1 病灶相同（`proposals/RFC-20261227-01-review-loop-merge-check-conventions-rollback.md:40-43`） |
| 项目级 hook 首跑批准 + 持久化 + 改命令失效（`approvals.toml`；fail-open：拒绝 = 无 hook 继续操作） | 无对应面（`.atlas/` 装配不承载项目可配置任意命令；接线五触点写入的可执行件均为 Atlas 自产固定内容——「接线五触点（project-wiring 补丁）」`docs/map/cli.md:42-44`，非「adopt」命令面，`adopt` = `scripts/atlas_solution.py:222` federated 清单） | OpenWorker 行「一次性批准可升常驻规则」档同域（QUEUE 观察室 2026-12-05 行；m-2 修正：对应该档而非「配置白名单」档） |
| squash 改历史 + `refs/wt-backup/<branch>` 备份 | 「不改历史」为 11-07 裁决口径（非成文条款，`shared/closeout.md:126-130` 步骤 7 无该字样） | `proposals/RFC-20261107-01:94-95` |
| tether 进程组（worktree 移除触发的长驻 server 组拆除） | `proc_group` = **超时触发**的子进程组击杀（`_support/proc_group.py:11-12`、`:54`）——同原语、异触发面；Atlas 无 dev server 生命周期故无该触发面需求（M352/M353 钉在位：`tests/test_atlas_check.py:137`、`tests/test_proc_group.py:99`） | 评审实核（m-4） |
| hash_port / DB-per-worktree / dev server per worktree | D148 真跑日协议不走本地 dev server（「本地 dev server 不是真跑通道」`docs/guide/real-run-day.md:14`；`scripts/adapters/templates/patches` grep `webServer\|dev server` = 0 命中——场景不存在） | 评审实核（m-5）；`proposals/RFC-20261107-01:94-95` |

**病案面对账（评审 M-3）**：12-24 试点 = 维护者自养宿主用 2 个 worktree 跑 2 张卡，但自述「同一会话里先后跑…非两进程并发」（`research/2026-12-24-parallel-worktree-pilot.md:38`）——是否触发并行多会话行升室判据「并行跑 ≥2 张 Atlas 卡」属维护者裁量，本备忘不断言 n=0；可确认的是 **F4 缺陷实例已现**（`:28`）。并行多会话行自 12-12 未回写试点（本批不越权改该行，留维护者/巡检归位）。

## 2. 机制拆解（docs 证据；「评审实核」= 评审轮七页实抓；转述句不加引号）

1. **hooks 十类五操作 × pre-/post- 双档**：switch/create/commit/merge/remove 各有 `pre-*`（失败中止操作）与 `post-*`（后台跑、输出留日志）。管线 = 文档原文「a sequence of [[hook]] blocks」（示例块名 `[[post-start]]`）：块内并发、块间有序、任一步失败中止其余。模板校验逐字（评审 m-1 修）：「Templates are checked before the pipeline starts. One that can't parse… stops the hook before any step from either source runs, and the command exits nonzero」。merge 期间顺序 = pre-commit → pre-merge → pre-remove，post-* 清理后并行。
2. **审批面**：项目级配置 `.config/wt.toml` 首跑须批准，批准存 `~/.config/worktrunk/approvals.toml`。改命令重批逐字（评审 m-1 补全被截限定词）：「If a command changes, new approval is required — user hooks and already-approved project commands included — and continues without them」——**语义 = fail-open：拒绝或未批不拦操作，操作在无 hook 下继续**（非 hard floors 恒人审）。用户级 `~/.config/worktrunk/config.toml` 免批。pre-* 用户钩先于项目钩，用户钩失败跳过项目钩。
3. **改历史带备份锚**：`wt merge` 默认 squash——文档原文「Combines all commits since target into one」；备份逐字（评审 m-1 修）：「Working-tree changes swept into the squash are backed up first to refs/wt-backup/<branch>; see wt step squash for recovery」；`--no-commit` 要求干净树；非快进合并被拒（rebase 后可快进才放行）。
4. **冲突留在源 worktree**（评审 m-1 修，原话无「rebase」字样）：「A conflict stops the merge… with the rebase left open in the worktree, to resolve or abort」——发起调用的 worktree 不被污染。
5. **tether**：`wt step tether -- npm run dev` 把 server 放独立进程组，worktree 移除时整组拆（防孤儿进程）。
6. **per-branch state vars**：`wt config state vars set env=staging`，hook 模板以 `{{ vars.env | default('dev') }}` 消费；`('db-' ~ branch) | hash_port` 盐化哈希避免 db 与 dev server 端口碰撞（hash_port 值域 10000–19999；「fix-auth always gets port 16460, on any machine」整句未逐字核，评审 m-1 注）。
7. **`.worktreeinclude` 双条件复制**：copy-ignored 默认拷全部 gitignored 文件，加 `.worktreeinclude` 后收敛为「必须既 gitignored 又列名」。CoW 细节（APFS/btrfs/XFS）在 `/step/`，评审实抓已核存在性、细则未逐字核。
8. **`wt list` 总览**（评审实核）：列 = Branch / Status(`+` staged, `↑1` ahead) / Remote(`⇡` unpushed) / Commit / Age / Message；`--full` 加 CI 状态与 AI 逐分支摘要；agent 插件可显 🤖（working）/💬（waiting）。

## 3. 可抄件清单（逐件按现行 G0/G1 三值判，非旧「无病案」门槛）

| # | 可抄件 | 三值结论（立项 / 观察 / 暂不立项）+ 重开条件 |
|---|---|---|
| C1 | pre-merge 本地门（merge 前自动测试，失败中止合并） | **挂案 21 件 1 作对照件**——件 1 病灶与 F4 相同（`RFC-20261227-01:40-43`），已选「合并后探测器」形态并自述偏离外部源「合并前闸 → 合并后探测器」（`:102-105`）；worktrunk pre-merge hook = 「合并前闸」替代形态（在源 worktree 先跑快检再 merge）。重开 = 件 1 落刀后 F4 复现或探测器形态实测不足 ⇒ 按 DR2 对照「合并前闸」形态。**不独立立项（防双轨）** |
| C2 | 项目级命令首跑批准 + 改命令重批（fail-open） | 观察——Atlas 装配不承载项目可配置任意命令，无消费面；受益面说不清。重开 = 引入任何「装配外第三方可执行配置」时对照 OpenWorker 行该档 + hard floors 边界 |
| C3 | squash 前备份 `refs/wt-backup/<branch>` | 观察——「改历史前留恢复锚」对照件；Atlas 提交纪律口径不改历史，受益面无 |
| C4 | 冲突留在源 worktree（发起方不污染） | 观察——并行隔离域对照件，与并行多会话行同批复核（多 Agent 工作台行原文升室时与 plannotator、LoopForge 同批） |
| C5 | `wt list` 多 worktree 总览 | 观察（单独判，评审建议采纳）——受益面 = 多 worktree 并发时「更省心」；试点为先后非并发（`:38`），真实并发出现前受益面无法验证。重开 = 维护者裁量试点触发并行多会话行判据，或并发跑 ≥2 卡成为常态 ⇒ 只读小件评估 |
| C6 | tether 进程组 | 暂不立项——同原语异触发面，Atlas 无 dev server 生命周期，无增量 |

## 4. 不抄件及理由

1. **`wt merge` 的 squash/rebase 改历史**：旧裁决机制面理由（改历史与提交纪律冲突，11-07 裁决口径）维持；0.85 的 `refs/wt-backup` 备份锚缓解丢失风险但不改判；Atlas 也不做 git 客户端（更稳的一般性理由）。
2. **hash_port / DB-per-worktree / dev server per worktree**：D148 真跑日协议不走本地 dev server（`docs/guide/real-run-day.md:14`；模板 patches 0 命中），场景不存在（旧裁决机制面理由另一半维持）。
3. **LLM commit message**（`wt step commit` / `wt merge` 自动生成提交信息）：受益面说不清 + 评审建议的更稳边界——Atlas 不做 git 客户端。
4. **tmux/zellij spawn 编排**（`wt switch -x claude`）：宿主终端复用层，执行器自立裁定域外。
5. **CI 状态轮询 / AI 逐分支摘要**（`wt list --full`）：依赖远端 CI API 与 LLM 调用，与探针只读 git 白名单边界（`_support/workflow_progress.py:19-20`）及「永不做 LLM 分类」（`skills/atlas-ablate/SKILL.md:275`）相抵（评审 m-6 修正锚）。

## 5. RFC 起案建议

**不立**（按现行 G0/G1 逐件判如 §3）：C1 归并案 21 件 1（在案承载、防双轨）；C2–C5 受益面说不清或待真实并发；C6 无增量。升室动作 = 本 QUEUE 行升室判据（与件 1 互指 + 与并行多会话行同批复核）。

**顺带记录（非本备忘范围，评审发现，已告知面 = 本备忘 + 最终输出待拍板清单）**：
- `proposals/RFC-20261227-01-review-loop-merge-check-conventions-rollback.md:40-43` 件 1 引的锚 `scripts/atlas_workflow.py:2302-2344` 与 HEAD 不符——merge 块实在 `:2323-2365`（评审实核）；案 21 待拍板，拍板前建议重核该锚。
- QUEUE 多 Agent 工作台行的 `_support/workflow_progress.py:32-46` 同样漂移（现为 `:48-63`），留巡检归位。

## 6. 评审记录

**轮 1（2026-12-27，tech-proposal-reviewer 对抗评审，worktrunk.dev 七页实抓 + 仓内实核）**：**需修改后通过**——2 Critical + 3 Major + 10 Minor，**全部采纳、零否决、零存疑**。修订明细：
- C-1：§5/头部判据从「G1 无病案（n=0）」重写为现行 G0/G1 三值逐件判（`proposals/README.md:93`「合理 + 用户体验即可立项」；`skills/atlas-ablate/SKILL.md:260` 病案是加分项；`ANALYSIS-20261224-03:99` 本域已翻案「可做先试点」）；病案只作加分提及；
- C-2：progress 锚 `:47` → `:48-63`（HEAD `d376660` 实核）；
- M-1：「F1–F5 已有对应解法落刀 / 无消费缺口」更正——F4 未解（pilot `:28`/`:50`），merge 门面由评审代核实为无机器检查（`:2323-2365`），§1 表第 3 行改写；
- M-2：C1 改挂案 21 件 1 对照件（`RFC-20261227-01:40-43`/`:102-105`），QUEUE 行升室判据与件 1 互指防双轨；
- M-3：n=0 断言改试点对账（pilot `:38` 先后非并发，触发与否属维护者裁量）；试点报告路径写实 `research/2026-12-24-parallel-worktree-pilot.md`；
- m-1：§2 三处转述去引号或换逐字原文（模板校验 / squash 备份 / 改命令重批补全「continues without them」限定）；「rebase」多插字修正；16460 整句标注未逐字核；
- m-2：C2 档位映射改「一次性批准可升常驻规则」档 + fail-open 注记（拒批 ≠ 拦操作）；
- m-3：升室动作与 QUEUE 行统一（互指件 1 + 并行多会话行同批；去掉无编号的「判据①」写法）；
- m-4：tether 行改「同原语异触发面」表述（`_support/proc_group.py:11-12`）；
- m-5：D148 锚改 `docs/guide/real-run-day.md:14` + 模板 patches 0 命中实证；
- m-6：CI 轮询边界锚改探针只读白名单 + SKILL.md:275；
- m-7：「禁改历史」标注为 11-07 裁决口径非成文条款；LLM commit message 理由补「Atlas 不做 git 客户端」；
- m-8：「adopt 五触点」改「接线五触点（project-wiring 补丁）」（`docs/map/cli.md:42-44`）+ 可执行件均为自产固定内容表述；
- m-9：旧裁决引用改 `:94-95`；「两半」同词两义消歧（机制面/安装面）；安装面补评审代核一致结论；补「非 DR1 重案」注记；
- m-10：管线块名统一为「`[[hook]]` 块序列（示例 `[[post-start]]`）」。
评审实核通过项（本备忘直接采信）：Cargo.toml 版本/双许可、LICENSE 双文件、hooks 十类、approvals、refs/wt-backup、hash_port 值域、`.worktreeinclude`、`wt list --full` 列语义、`RFC-20261107-01:281-307` 全段、Atlas 三锚（`atlas_workflow.py:23/:1621/:2254-2258`）。
