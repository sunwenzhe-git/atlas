# ANALYSIS-20261212-04：beads 哈希 ID、原子认领与单元格级合并——面向编码 agent 的任务账本机制备忘

> **来源批次**：2026-12-12 Trending 周扫（三例并注行的①）；对应观察行 = `atlas:duty-review/QUEUE.md:117`（本备忘不改它）。
> **仓库**：[gastownhall/beads](https://github.com/gastownhall/beads)，取证 HEAD `3a6b78c25`（`git rev-parse --short=9 HEAD` 实测与取证锚一致）。
> **许可证**：未逐行核 LICENSE（README 徽章指向该文件），标「未核」。
> **外部数字口径**：星数（榜单快照 29,593★，+22/日）、性能与采用量外部自报，未独立复核，勿直引。
> **读过 / 未读**：README 前 120 行与 :244、:451、:453；`internal/idgen/hash.go:11-20`、`cmd/bd/doctor/integrity.go:684-696`、`beads.go:374-392`、`claim.go:1-32`、`claim_test.go:10-22`、`claim_roundtrip_test.go:13-16`、`docs/architecture/index.md:133`、`docs/multi-agent/multi-repo-migration.md:402`、`docs/recovery/merge-conflicts.md:3-6`。Dolt 事务实现、状态机与依赖图的完整测试未逐行读。
> **评审状态**：子代理不可用（Start Plan 余额不足），本备忘**未双评**，只经主会话锚点抽查；详见 §7。
> **引用约定**：不带前缀的行号指 beads@`3a6b78c25`；Atlas 仓内写 `atlas:路径:行号`。

## 0. 一句话结论

**判不立项；两件抽象可当外部旁证。** beads 把任务账本做成 agent 原生的依赖图，建在版本化 SQL 库 Dolt 上，用 base36 哈希 ID 躲开多分支合并撞号、用 compare-and-swap 做原子认领、用单元格级合并吸收并发改不同字段的冲突。Atlas 的任务账本是纯文件加命令行，不会引入数据库；可借的只有两件事——**ID 生成策略**（人读顺序号与分布式唯一号分轨）和**归属状态是条件更新而非事后协调**。Atlas 在案的「变异钉编号唯一性缺口」（M307 被两会话各占一颗）是顺序号的病，哈希 ID 是它的另一路解法，但换号牵动在案编号体系，无病案不预立。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| README `:64`「Hash-based IDs (`bd-a1b2`) prevent merge collisions」 | 实物：`internal/idgen/hash.go:11-20` 定义 base36 字母表与 `EncodeBase36`（把字节切片转成定长字符串）；`cmd/bd/doctor/integrity.go:696` 注释「Hash IDs use base36 (0-9, a-z), sequential IDs are purely numeric」 | 机制属实；「prevent」是强口径，实际是降低碰撞概率，不推断为零碰撞 |
| README `:64`「cell-level merge」 | `docs/architecture/index.md:133`「Dolt's cell-level merge handles most conflicts automatically」；`docs/multi-agent/multi-repo-migration.md:402` 同口径；另有 `bd conflicts list / resolve` 人工处理（`docs/CLI_REFERENCE.md:111-113`、`docs/recovery/merge-conflicts.md:6`） | 原文是「most conflicts」，不是全部；需人工兜底的面实存 |
| `bd update <id> --claim` 是原子认领 | `beads.go:382-390` 的 `IssueClaimer` 接口注释明写 compare-and-swap 语义（open ∧ unassigned-or-same-actor），冲突返回 typed `ErrAlreadyClaimed` / `ErrNotClaimable`；`claim_test.go:13-22` 用 wrap 链断言钉住 | 属实且有测试；不是普通「改个字段」 |
| README `:15`「Compaction：语义记忆衰减总结旧关闭任务以省上下文」 | 只在 README 层看到说法；实现与阈值未读 | 标未核，不作立论证据 |
| 源码布局 | Go 项目，`claim.go` / `beads.go` 在根，`internal/idgen/hash.go` 在内部目录；`tests/` 下是目录族（integration / regression / migration 等），根级 `claim_test.go` 与 `claim_roundtrip_test.go` 存在 | 按实物引用，不把 README 的安装说明当机制 |

## 2. ① 病灶与 Atlas 对应面对照

### 2.1 外部病灶假设

多 agent / 多分支同时写一个任务库时，三件事会坏：顺序 ID 撞号、两个人认领同一条、并发改同一条任务的不同字段被误判成冲突。beads 的三件套各治一件：哈希 ID、条件更新认领、单元格级合并（README `:64`；`beads.go:382-390`；`docs/architecture/index.md:133`）。

### 2.2 逐面对照

| beads 机制 | Atlas 对应面 | 关系 |
|---|---|---|
| base36 哈希 ID（`internal/idgen/hash.go:11-20`；`cmd/bd/doctor/integrity.go:696`） | 顺序号体系：D/M/F 决策与变异号、任务卡 `unit-NN`、用例 ID 文法单源（`_support/case_id.py`）；在案病案「变异钉编号唯一性缺口」——M307 被两会话各占一颗，登记检查不查重号（`QUEUE.md` 该行） | **外部另一路解法**：哈希段与顺序号分轨可解撞号，但 Atlas 的顺序号是人读工作流的一部分，换号牵动在案编号；并注作旁证，不预立 |
| `IssueClaimer.ClaimIssue` 的 CAS 认领（`beads.go:382-390`；冲突 typed 错误在 `claim.go:10-27`；测试 `claim_test.go:13-22`） | workflow 是单会话同步形态（`_support/workflow_dispatch.py`）；多 Agent 工作台行②「暂存面归属：verify 审整个暂存区、不按本卡 paths 过滤」（`scripts/atlas_workflow.py:506-510`） | 同题不同层：beads 在库层做归属，Atlas 的问题在暂存面判定。升室时对照「归属是条件写入」这个思路 |
| Dolt 单元格级合并 + 人工冲突命令（`docs/architecture/index.md:133`、`docs/CLI_REFERENCE.md:111-113`） | 账本写走 O_APPEND 追加、核销「追加新行、末行生效」（`_support/ledger.py`、`scripts/atlas_ledger.py`）；定点改写原语在案为「移出 v1」（`QUEUE.md`「账本定点改写原语」行） | **不同哲学**：Atlas 用 append-only 绕开合并，beads 用细粒度合并允许并发改不同字段；Atlas 若引入后者要放弃 append-only 的简单性，无病案不换 |
| 依赖图与 `bd ready`（README `:17-25,69-73`） | `atlas workflow plan` 的 unit-NN 扁平 DAG（D204；`_support/workflow_plan.py`） | 等价，Atlas 已落刀；无新增 |
| 审计轨迹（README `:77` `bd show` 的 audit trail） | 收口报告与账本行（`shared/closeout.md:103`、`duty-review/QUEUE.md`） | 等价 |
| Compaction / 记忆衰减（README `:65`） | `atlas-ablate` 的减法引擎与保险型豁免（`skills/atlas-ablate/SKILL.md:185-187`） | 概念同向但实现未核，不作可抄件 |

### 2.3 病案判断

在案的 M307 撞号是顺序号体系的真实病案（`QUEUE.md` 该行：一次撞号，顺延 M313–M318 清偿），但治法是「登记时查已占用集合」的观察行，尚未立项；beads 的哈希 ID 是另一路，不是对该观察行的修法承诺。除此之外没有新增 Atlas 病案：多 Agent 并行跑卡在案为「未真跑验证」，不是已出缺陷。按 G1 口径（`skills/atlas-ablate/SKILL.md:241`）不立 RFC。

## 3. ② 机制拆解（文件与行为证据）

**哈希 ID**：`internal/idgen/hash.go:11` 定义 `base36Alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"`（0-9 与 a-z），`:14` 的 `EncodeBase36` 把字节切片按定长编码成字符串。`cmd/bd/doctor/integrity.go:684-696` 说明完整性校验为何不能只靠单条 ID 格式——base36 哈希可能全数字，与顺序号要分开判；`:696` 直接写明两者字符集差异。README `:64` 的例子是 `bd-a1b2` 四位哈希，层级 ID 形式为 `bd-a3f8.1` / `bd-a3f8.1.1`（README `:93-99`）。

**原子认领**：`beads.go:382-390` 定义 `IssueClaimer` 接口——`ClaimIssue(ctx, id, actor)` 以 compare-and-swap 语义认领（条件是 open ∧ 未分配或同一 actor），冲突返回包装后的 `ErrAlreadyClaimed` 或 `ErrNotClaimable`；`ClaimReadyIssue` 原子认领第一条可领的 ready 任务，没有则返回 `(nil, nil)`。这些错误哨兵从 Dolt 存储层 re-export（`:374-376`）；`claim.go:10-27` 新增 typed 冲突对象（从输的那一侧直接带出 assignee / status），旧的基于字符串解析的 shim 保留为公共 API；`claim_test.go:13-22` 钉住 wrap 链跨包边界仍可 `errors.Is`；`claim_roundtrip_test.go:13-16` 用真实 Dolt 后端的 claim 做往返。

**合并与冲突兜底**：`docs/architecture/index.md:133` 写「Dolt's cell-level merge handles most conflicts automatically」，即两个分支改同一条任务的不同字段一般自动合；`docs/multi-agent/multi-repo-migration.md:402` 同口径。`docs/recovery/merge-conflicts.md:6` 是人工冲突处理 runbook；`docs/CLI_REFERENCE.md:111-113` 列 `bd conflicts list` 与 `bd conflicts resolve --ours|--theirs`。README `:15` 的「Zero Conflict」是营销口径，实物有人工兜底面。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **人读号与唯一号分轨**：保留 D/M/MB 人读顺序号，只在并行场景（钉号登记、任务卡 unit）加一段哈希后缀；登记时查已占用集合 | `internal/idgen/hash.go:11-20`；`cmd/bd/doctor/integrity.go:684-696`；`QUEUE.md` 变异钉编号唯一性缺口行 | 只作该观察行升室时的方案候选；换号牵动在案编号体系，须维护者拍板。现零改动 | 【慢车道：契约/门禁面】若立项；现零改动 | 观察（旁证） |
| B | **归属是条件写入，不是事后协调** | `beads.go:382-390`（CAS 认领）；`claim.go:10-27`（typed 冲突） | 给多 Agent 工作台行②「暂存面归属」作外部同向样本；Atlas 的观测点在 `progress` 暂存格（`_support/workflow_progress.py:32-46`），升室时对照「谁能改这条」的条件判据 | 并注，零改动 | 并注 |
| C | **并发改不同字段可细粒度合并，但要留人工兜底** | `docs/architecture/index.md:133`、`docs/CLI_REFERENCE.md:111-113` | 给「账本定点改写原语」观察行作另一路形态对照；Atlas 的 append-only 更简单，无病案不换 | 零改动 | 外部同向 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| Dolt（版本化 SQL 库）本体 | Atlas 的立场是账本住仓库纯文件 + CLI 优先（多 Agent 工作台行④的定位判断），引入数据库改变交付形态；本备忘只借抽象 |
| MCP server / HTTP API / TUI 产品面 | 产品面，非机制 |
| Compaction「记忆衰减」 | 实现与阈值未核；Atlas 的减法面由 `atlas-ablate` 承载且更严（四护栏 + 维护者拍板，`skills/atlas-ablate/SKILL.md:185-187`） |
| Graph Links（relates-to / duplicates / supersedes） | 图谱通道已退役（D202 与 2026-12-08 减负批），重开需 DR1 新证据，不借同类形态 |
| `bd ready` 依赖图本体 | Atlas 的 unit-NN 扁平 DAG 已落刀（D204），等价 |

## 6. ⑤ RFC 起案建议

**不立 RFC。** 立项门槛是真实病案（G1：`skills/atlas-ablate/SKILL.md:241`）。在案最接近的病案是 M307 顺序号撞号，但它的观察行已有治法候选（登记查占用集合），且哈希 ID 要改Atlas的人读编号体系；多 Agent 并行跑卡在案是「未真跑验证」，不是病案。按不预立原则只并注、不立 RFC。

**前置问题清单**（呈维护者，不代判）：
- 抄件 A 的「分轨」具体落在哪个号段：钉号（M/MB）还是任务卡 unit，还是两者都要——不同选择牵动的在案文档范围不同；
- 抄件 B 的归属条件写入若在 Atlas 落地，是落在账本层还是暂存面判定层——两层语义不同；
- WATCHLIST 无 beads 行（本周它由 Trending 新星收录，非老项目追踪），后续是否需要加行长期盯其 ID / 认领形态——由维护者定，本备忘不加。

## 7. 评审记录

**未双评（如实标注，不冒充已评审）。** 2026-12-12 本会话派 tech-proposal-reviewer 子代理做对抗评审失败：服务端报「Start Plan 余额不足，请切换模型或订阅 Coding Plan」。本备忘只经主会话锚点抽查，核过这些点且均与实物一致：`internal/idgen/hash.go:11-20`（base36 字母表与编码函数）、`cmd/bd/doctor/integrity.go:684-696`（哈希 ID 可能全数字、需与顺序号分开判）、`beads.go:382-390`（IssueClaimer 的 CAS 语义与 typed 错误）、`claim.go:10-27`、`claim_test.go:13-22`、`docs/architecture/index.md:133`（「most conflicts」）、`docs/CLI_REFERENCE.md:111-113`（人工冲突命令）；仓内 `_support/case_id.py`、`_support/workflow_progress.py:32-46`、`scripts/atlas_ledger.py` 与 `QUEUE.md` 相关观察行。

**留待补评的修订面**：① 核 §2.2 把「哈希 ID 解撞号」写成「另一路解法」是否弱化了「prevent」的外部强口径（实物是降概率，不是零碰撞）；② 核 §4 抄件 A 与在案观察行「登记时查占用集合」是否重复或冲突（本次未逐行读登记检查实现）；③ 核 §6 的 G1 判定是否漏了「M307 撞号已是真实病案、够不够 G1」这一层（本次按观察行已有治法处理）。后续任意新会话可贴「补评 ANALYSIS-20261212-04」按上述修订面做一轮独立只读评审，评审结论追加到本节。
