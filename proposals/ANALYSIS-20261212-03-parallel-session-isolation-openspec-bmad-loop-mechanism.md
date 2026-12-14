# ANALYSIS-20261212-03：并行多会话的规划文件与账本隔离——OpenSpec 独立 store checkout 与 bmad-loop 并行派工面机制备忘

> **来源批次**：2026-12-12 Trending 周扫的 WATCHLIST 版本对比产出；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「并行多会话下的规划文件与账本隔离三例」的一行（用标题指代，不用行号——账本行会随归档移动）。
> **仓库一**：[Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec)，取证 HEAD `051247716`（主干，2026-12-12 实测）。
> **仓库二**：[bmad-code-org/bmad-loop](https://github.com/bmad-code-org/bmad-loop)，取证 HEAD `85a98b28b`（主干 main，2026-12-12 实测）。
> **许可证**：两仓均未逐行核 LICENSE，标「未核」。
> **外部数字口径**：外部自报数字（版本发布日期、行为描述）一律「未独立复核，勿直引」。
> **读过 / 未读**：OpenSpec 读过三版发布说明全文（v2.2.0 / v2.3.0 / v2.4.0，来自 releases.atom）、`docs/agent-contract.md:28-38`、`docs/cli.md:53,60,273`；store bind / dedicated checkout 的实现源码（`src/core/store/*.ts`）未逐行读。bmad-loop 读过 12-07 以来全部提交标题、关键六笔的 diff stat、README 前 110 行；并行 coordinator 的 1,000 余行实现只看了 diff 规模与测试文件清单，未逐行读。
> **评审状态**：子代理不可用（Start Plan 余额不足），本备忘**未双评**，只经主会话锚点抽查；详见 §7。
> **引用约定**：不带 `atlas:` 前缀的行号指上述两个外部仓库（段落内标明是哪一仓）；仓内引用写 `atlas:路径:行号`。

## 0. 一句话结论

**判不立项；两件并注、一件可留作升室时的对照。** OpenSpec v2.4.0 的「独立 store checkout」把并行 agent 会话（worktree / clone）的规划文件各放一份，避免同写一处，可给 Atlas 在案的「并行隔离单元 = worktree（未到）」观察行作默认值取舍的先例（共享默认、独立 opt-in）；bmad-loop 主干在 12-08/09 集中落了并行派工面（worker 协调器、bundle 扇出、工作树预检），但关键修复多是它自家内部一致性 bug，带测试钉、无机器门禁形态可搬。Atlas 没有「用 worktree 并行跑 ≥2 张卡」的真实病案，按不预立原则不立 RFC。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| WATCHLIST bmad-loop 行触发器写「release（≥8 个，中频）」 | 订阅源实物：最新 release 仍是 v0.13.2（2026-10-10）；主干 12-07 以来约 30 笔提交。**按行内触发器未命中** | 不 +1 触发次数；但主干有新机制形态，按「老项目出现新形态」纳入深读 |
| bmad-loop 「20 笔提交」（本次落行写的数） | 订阅源 `commits.atom` 只给最近 20 笔（自 12-09 起，可能更多）；克隆后 `git log --since=2026-12-07` 实得约 30 笔（含 merge 与 sweep 记录） | 备忘按实物写「约 30 笔」，落行的「20 笔」已注明是订阅源可见数 |
| OpenSpec 「三版都在上次核查 11-23 之后」 | releases.atom：v2.2.0 11-24、v2.3.0 12-03、v2.4.0 12-11；v2.1.1 11-19 在核查前 | 成立 |
| OpenSpec v2.3.0「lifecycle actions」是否机器门 | 发布说明原文「They are agent instructions, not background jobs or enforced CI checks」 | 判不收（比 Atlas 确定性门弱一档） |
| OpenSpec v2.4.0「dedicated store checkouts」 | 发布说明原文「Worktrees and clones can now each use their own checkout of a store, so agents working in parallel no longer write to the same planning files」「Shared checkouts remain the default」；`docs/agent-contract.md:32-38` 实物确认 `--store <id>` 是 root 选择的最高优先级 | 可引；实现源码未读，标「未逐行核」 |
| 多 checkout 之间的合并对账 | 发布说明未给合并命令；只读到 root 选择优先级与 bind / unbind 的存在（`docs/cli.md:273`） | 明写「未见合并对账机制」，不推断成有 |
| bmad-loop 并行面是否机器门 | 六笔关键提交里，`d97ee1a`（worker re-arm spec 钉在 dispatch base）带 `tests/test_runs.py` +44 行、`f92d55a`（bundle 扇出）带 `tests/test_sweep_coordinator.py` 689 行、`83eff80`（并行 ledger 结算）带 `tests/test_cleanup.py` 与 `tests/test_cli.py`；README:40,42,105 自述 deferred ledger 与 worktree 隔离 | 有测试钉的形态可看；不是 Atlas 可搬的门禁形态 |

## 2. ① 病灶与 Atlas 对应面对照

### 甲 OpenSpec

| 外部机制 | Atlas 对应面 | 关系 |
|---|---|---|
| 并行 worktree / clone 各用一份 store checkout，共享为默认、独立 opt-in；`--store <id>` 在 checkout 内指向该 checkout（v2.4.0 发布说明；OpenSpec `docs/agent-contract.md:32-38`） | 任务账本在 `.atlas/tasks/`（`_support/workflow_plan.py:1134-1146`）；账本写走 O_APPEND 通道（`_support/ledger.py`、`scripts/atlas_ledger.py`）；多分支下的账本可见性与棘轮合并对账在案标「未真跑验证」（`duty-review/QUEUE.md`「四款多 Agent 工作台横评」行③） | **外部同向样本 +1**，且给出默认值取舍先例。Atlas 的 git 工作树天然是一卡一份，OpenSpec 的「独立默认关」是相反的默认；升室时这是第一个要答的问题 |
| 坏 store 配置由静默跳过改出声 + 修复指引（v2.4.0 Fixed） | `RFC-20261129-01` 的对账门静默 SKIP 升档（QUEUE「agent-browser」行）；缺登录态的给出路（`QUEUE.md:19` 案 7） | 同向，Atlas 已有机器面 |
| `update --dry-run --json` 报 asks，脚本只为需要提问的项目开终端（v2.4.0 Improved） | `install.sh --update` 的脏树守卫与 `--force` 出口（`install.py:33-34,427-434`） | 同题的「批量升级可预测性」；Atlas 无 dry-run 问答预告，无病案 |
| lifecycle actions：创建 / 实现 / 归档前后可挂动作，auto 或 suggest 两档，自述是 agent 指令非 CI 门（v2.3.0） | 方法默认生效、不起触发口令（在案原则）；workflow 四步是确定性 CLI；project-wiring 钩子（D110） | **不收**：外部更弱，Atlas 的钩子是确定性执行面 |
| `/openspec` 口令式 skill 路由，一条命令选 12 个 workflow skill（v2.2.0） | Atlas 有意不让方法靠触发口令启动 | **不收** |

### 乙 bmad-loop

| 外部机制（提交锚） | Atlas 对应面 | 关系 |
|---|---|---|
| `119d2cd` 把 worker 协调器抽成可复用 mixin（`src/bmad_loop/coordinator_flow.py` +1,077 行，带 `tests/test_coordinator_flow.py`）；`f92d55a` 经协调器扇出 sweep bundle（+689 行测试） | workflow 派工单与交接包（`_support/workflow_dispatch.py:57-136`）为单会话形态 | 同题不同层：它管「多个 worker 怎么分工」，Atlas 管「一个任务怎么交接」。无病案不照搬 |
| `93b1348`「并行 worker 的 plan 回读绑定到自己的 slug」（`devcontract.py` +29 行、`engine.py` +13 行） | verify 审整个暂存区、不按本卡 `paths` 过滤（`scripts/atlas_workflow.py:506-510`），在案为盲区（`QUEUE.md` 多 Agent 工作台行②） | **外部同向**：另一个项目也遇到「并行 worker 的读回归属」问题；它用 slug 归属解，Atlas 的观测点在 `progress` 暂存格（`_support/workflow_progress.py:32-46`） |
| `d97ee1a`「worker 重派时在其钉住的 dispatch base 上证明 spec」（`runs.py` +24 行、`tests/test_runs.py` +44 行） | 结构事实新鲜度门：baseline ≡ HEAD 才 PASS（`finish` 阶段 `check_structure_freshness`，RFC-20261122-05） | **外部同向**：「钉住的基线 + 重派时复核」同哲学；Atlas 更硬（机器门） |
| `9a948b5`「复盘提交欠账持久化而非从脏文件推断」（`engine.py` +40 行、两个测试文件 +60 行） | 通用后置账本 `.atlas/deferred.json` 与到期门（`AGENTS.md` 项目规则「后置三态」） | 同向，Atlas 已有账本 |
| `83eff80`「并行 bundle 的 ledger 在 lane 与 cycle barrier 两处结算」（+135 行 sweep、测试 cleanup / cli） | 账本 append 通道与「末行生效」核销（`_support/ledger.py`；`QUEUE.md`「账本定点改写原语」行） | 可看的形态：两处结算点；Atlas 的单写者整理另有出处（README §3），无病案 |
| `5a70a99` 工作树预检：目标移动后在已验证候选上预检 bundle | 真跑日 worktree 隔离与七项咬合（`docs/guide/real-run-day.md`）；R7 考场的装配完整性断言（EXPERIMENTS :250-251） | 同向；外部也会「目标变了就不敢直接跑」 |

## 3. ② 机制拆解（文件与行为证据）

**OpenSpec（甲）**：store = 一台机器上注册过的独立 OpenSpec 仓（规划仓 / 合约仓），注册后常规命令可用 `--store <id>` 指过去（`docs/cli.md:273`）。root 选择优先级实物见 `docs/agent-contract.md:32-38`：① `--store <id>` → 注册 store 的 root（`source: "store"`）；② 否则最近的含 `openspec/` 祖先目录；③ 全局 `defaultStore`；④ 无 root 且有注册 store → `no_root_with_registered_stores` 报错；⑤ 无 root 无 store：部分命令把 cwd 当 implicit，`doctor` / `context` / `list` / 批量 `validate` 报 `no_openspec_root`。v2.4.0 在此基础上加 `checkout: dedicated` 配置：worktree / clone 各用一份 checkout，agent 需要时自建并在后续会话复用，`openspec store bind` / `unbind` 手动管理，共享仍是默认；在 checkout 内带 `--store <id>` 用该 checkout 而非注册的另一个。发布说明未给多 checkout 的合并对账命令，实现源码未逐行读。v2.3.0 的 lifecycle actions 配置在 `openspec/config.yaml`，可选 auto 或 suggest，自述「agent instructions, not background jobs or enforced CI checks」。

**bmad-loop（乙）**：12-07 以来实得约 30 笔提交（含 merge 与 sweep 记录），集中在 12-08/09。README `:40` 自述「split-off goals and review findings land in a ledger that `bmad-loop sweep` triages against the code」；`:42`「optional worktree isolation. Each story runs on its own branch and merges back locally」；`:105` 讲 DW-<n> 条目的 sweep 分流。关键提交的测试钉见 §1 核错表末行；`119d2cd` 的协调器抽取是 1,077 行的新文件，说明并行面已成独立模块，但实现细节未逐行读，不推断其内部门控等同于 Atlas 的机器门。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **默认值取舍先例**：共享为默认、独立 checkout 为 opt-in；带 `--store` 的命令在 checkout 内解析到该 checkout | OpenSpec v2.4.0 发布说明；`docs/agent-contract.md:32-38` | 并注「四款多 Agent 工作台横评」行③，升室时把「默认值 = 共享还是独立」列为第一个待答问题；不写代码 | 并注一行，零改动 | 并注，不升 |
| B | **「钉住基线 + 重派时复核」**的形态 | bmad-loop `d97ee1a`，`tests/test_runs.py` +44 行 | 给新鲜度门（RFC-20261122-05）作外部同向旁证；Atlas 已有 baseline≡HEAD 的机器门，不改 | 零改动 | 外部同向 |
| C | **并行 worker 的读回归属用 slug 绑定** | bmad-loop `93b1348`，`devcontract.py:29` 行改动 | 给「暂存面归属」观察行（多 Agent 工作台行②）作外部同向样本；Atlas 的观测点在 `progress` 暂存格，升室时对照「归属标记」做法 | 并注，零改动 | 并注 |
| D | **延后欠账持久化、不从脏文件推断** | bmad-loop `9a948b5`，两个测试文件 +60 行 | Atlas 已有 `.atlas/deferred.json` 与到期门；不搬 | 零改动 | 外部同向 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| OpenSpec 社区目录 / 治理预设生态（extension / preset / bundle / workflow 四类） | 单人仓立社区目录是规模错位（在案判断，`QUEUE.md`「目录化扩展与逐版本条目」行）；Atlas 门册 + 装配版本戳已是等价治理 |
| OpenSpec lifecycle actions 与 `/openspec` 路由 | 发布说明自述是 agent 指令非强制 CI 门；Atlas 方法默认生效、不起触发口令，且钩子是确定性执行面 |
| bmad-loop worker 协调器实现与 sweep 调度细节 | 1,000 行级内部实现，Atlas 无「多个 worker 并行跑卡」的消费面；无病案不预立 |
| bmad-loop 的 Docker 沙盒 / 传输层 / 数据模型 | 沿用 2026-11-22 评估的「不抄」判定；防复读机裁决（归档区 2026-10-18 行） |
| 任何「因为外部有实现就升室」的推论 | 升室判据未变；外部同向只作旁证，不代替 Atlas 仓内真实病案 |

## 6. ⑤ RFC 起案建议

**不立 RFC。** 立项门槛是 Atlas 仓内有真实病案（G1：真实任务 n≥3 或成本份额 >5%，`skills/atlas-ablate/SKILL.md:241` 口径）。两仓的机制都对上 Atlas 在案行，且 Atlas 的机器面多更硬；唯一没被机器承载的是「worktree 并行跑 ≥2 卡的账本合并对账」，在案状态是「未真跑验证」，不是「已出病案」。按不预立原则只并注、不立 RFC。

**前置问题清单**（呈维护者，不代判）：
- 抄件 A 的默认值取舍：Atlas 若真走 worktree 并行，账本是「一卡一份、按 git 合并」还是「共享一份、走 append 通道」——两路矛盾，需病案出现才能定；
- 抄件 C 的「归属标记」是否要在暂存格之外再加一层（现在 `progress` 只报 paths 内外）；
- bmad-loop 行的触发器类型是否要改：行内是 release，而其演进集中在主干 commit，用 release 作触发器会长期漏掉（本次靠「老项目新形态」才没漏）——**建议维护者把该行触发器改为 commit Atom**，本备忘不改 WATCHLIST。

## 7. 评审记录

**未双评（如实标注，不冒充已评审）。** 2026-12-12 本会话派 tech-proposal-reviewer 子代理做对抗评审失败：服务端报「Start Plan 余额不足，请切换模型或订阅 Coding Plan」。本备忘只经主会话锚点抽查，核过这些点且均与实物一致：OpenSpec `docs/agent-contract.md:32-38`（root 选择五级优先级，`--store` 最高）、`docs/cli.md:273`（store 是注册的独立仓）；bmad-loop `git log --since=2026-12-07` 全列与六笔关键提交的 diff stat、`README.md:40,42,105`（deferred ledger、worktree 隔离、sweep 分流）；仓内 `scripts/atlas_workflow.py:506-510`、`_support/workflow_progress.py:32-46`、`_support/ledger.py` 与 `QUEUE.md` 相关观察行。

**留待补评的修订面**：① 核 §2 甲「未见合并对账机制」是否因只读了发布说明与 root 优先级而漏判（实现源码未逐行读）；② 核 §6 的 G1 判定是否漏了「多 Agent 工作台行已有 ≥2 次同类信号」的可能；③ 核 §1 核错表把 12-08/09 约 30 笔提交表述为「并行面集中落地」是否以偏概全（其中不少是 Windows / replay / 收尾修复）。后续任意新会话可贴「补评 ANALYSIS-20261212-03」按上述修订面做一轮独立只读评审，评审结论追加到本节。
