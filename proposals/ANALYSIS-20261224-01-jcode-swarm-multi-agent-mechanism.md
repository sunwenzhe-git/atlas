# ANALYSIS-20261224-01：jcode 同仓多 agent swarm 协作面——机制备忘

> **来源批次**：2026-12-24 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「jcode 同仓多 agent swarm 协作面」的一行（用标题指代，不用行号）。
> **仓库**：[1jehuang/jcode](https://github.com/1jehuang/jcode)。Rust 写的 coding agent harness，主打「Run agents in parallel with one shared background process」（单 daemon 多会话共享后台进程）；YC S26。
> **取证**：master 分支 HEAD ≈ `0a5d1efc`（「Correct local provider failure guidance before retry classification」，2026-12-24T01:59:36Z，commits.atom 首条近似锚，非克隆实核）；取证日期 2026-12-24；只读抓取 README 全文、`docs/HARNESS.md`（前 150 行）；`docs/benchmarks/session-pss-2026-12-20.md` 与原始 CSV **未读**（只核到 README 里的链接与口径声明）；未克隆。
> **许可证**：**未核**（README 头部无 SPDX 徽章，LICENSE 文件未抓到）——升室须补核。
> **外部数字口径**：星数日榜 ★269 / 周榜 ★1,315（榜单快照，**未独立复核**）；RAM/首输入延迟 benches（如 headless 每会话增量 0.67 MiB、首输入 19.1 ms、对照 pi/Claude Code/Codex CLI 的倍数）均为项目自报且**方法文档未读**，**勿直引**。
> **读法**：只用 curl 只读抓取原文，外部仓库一行未运行。
> **引用约定**：下文不带前缀的路径指外部仓库 jcode@master（≈`0a5d1efc`，文档路径相对仓根）；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：已评审（tech-proposal-reviewer 一轮对抗评审，2026-12-24）：修后通过（0 Critical / 2 Major / 3 Minor 全采纳），记录见 §7。

## 0. 一句话结论

**判不立项（G1 无病案；零改动）。** jcode 的五件参考点里：① Swarm「运行中冲突通知 + agent 自主处置」与 ② agent 自主 spawn swarm 是「并行多会话」域（`atlas:duty-review/QUEUE.md` 观察室「外部情报·四款多 Agent 工作台横评」行与「并行多会话下的规划文件与账本隔离三例」行）的另一路解法——Atlas 是**收口侧判红阻断**（`atlas:_support/workflow_causes.py:41`），jcode 是**运行中通知 + agent 自主决定忽略或查 diff**；Atlas 无运行中通知消费面且并行跑卡病案 n=0，升室判据未触发。③ 公开 bench 方法学与 ④ token_usage 口径陷阱是**弹药级**（分别挂 gstack 行①同域与 EXPERIMENTS W1 账本口径），无机制承载面诉求。⑤ self-dev mode 撞在案立场（「自己生成自己验收 ⇒ 真跑成隔离墙」，`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md` 执行层四块裁定〔①双轨 / ②迁出 / ③迁出 / ④保留〕的第①块双轨原则：生成留 Atlas / 执行迁出），只作 rust-anything 行升室时对照件。五件全挂观察级，不立 RFC。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 日榜 ★269 / 周榜 ★1,315 | 2026-12-24 Trending 榜单快照，未独立复核 | 标自报 |
| README benches（RAM 0.67 MiB/会话、首输入 19.1 ms、对照倍数 1.8×/24.1×/51.3×/58.8× 等） | README 自报；自称方法文档 `docs/benchmarks/session-pss-2026-12-20.md` + 原始 CSV 可复现，**两件均未读** | 标自报，勿直引 |
| Swarm 描述「have all conflicts automatically resolved」 | README Swarm 段原文写「all conflicts automatically **resolved**」，但同段机制实为「通知 agent B，B **可以**忽略**或**检查 diff」——是「通知 + 自主处置」，非自动改写解决；README 措辞夸大于机制 | 按机制实义抽取，「automatically resolved」按营销口径不引 |
| 「self-dev」「edit, build, and test its own source code, then reload its own binary」 | README Self-Dev 段原文；实现细节未读 | 机制面按 README 口径，实现未读 |
| YC S26 | README 徽章「Y Combinator - S26」 | 已核徽章存在 |
| 许可证 | README 无 SPDX 徽章；LICENSE 未抓 | **未核**，升室须补 |

## 2. ① 病灶与 Atlas 对应面对照

| jcode 做法（外部锚，README / docs/HARNESS.md） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **Swarm 冲突通知**：agent A 编辑了 agent B 读过的文件（原文「code shifting under its feet」）⇒ server 通知 B；B「can ignore it if it is not relevant, or it can check the diff to make sure that it doesn't conflict」；消息通道三档 = DM 单个 / 广播全部 / 仓内 agent 组（README Swarm 段） | 并行会话域现状：Atlas 是**收口侧**判红——finish 的 v4 内容封口按「实审内容已变」判 `scope_stale`（`atlas:_support/workflow_causes.py:41` cause 词表注释原文）；运行中**无通知面**；issue #112（`atlas:tests/test_atlas_review.py:382`）刚把「前轮已审暂存文件按内容继承进本轮 v4 封口——全暂存区封口不再判 scope_stale」落刀（实现注记 `atlas:scripts/cli_review_convert.py:288`「全工作区会把并行…」明认并行域张力） | **同域不同解法**：Atlas 治理哲学是「判据咬在收口门、异常即红」（不打断运行），jcode 是「运行中通知 + agent 自主处置」（不打断但可感知）。Atlas 无「paths 外暂存被按本卡 AC 审过」实证（并行行升室判据 n=0）⇒ 不立项，挂升室对照 |
| **agent 自主 spawn swarm**：主 agent 有 swarm 工具 spawn teammates 并行干活、自己转 coordinator；「Groups of agents, their messaging channels, their completion statuses, etc are all automatically managed」；可 headless（README Swarm 段） | D204 workflow 派工：plan→dispatch→verify→finish 是 CLI 机械派工（派工包 `atlas:_support/workflow_dispatch.py:57-136`，源自既有行引用锚），派工发起与完成状态管理是**命令面**非 agent 自主面；plannotator 行（观察室）拍板「并行派工/多会话消费形态出现才重开」 | agent-to-agent 变体：jcode 把「拆活 + 派工 + 状态管理」全交给 agent 自主，Atlas 把结构留给 CLI、判据留给门。无消费面病案 |
| **公开 bench 方法学**：对照表带「Method and reproduction steps」文档 + 原始测量 CSV（KiB）+ 口径声明（PSS、中位数、5 轮、脚本化模型回复声明「Five-turn sessions used scripted model replies and real tools」）（README Benches 段） | EXPERIMENTS W1 审查成本账本（`atlas-playground/EXPERIMENTS.md:20-40` W1 两轮 204k→437k + `:44-51` R3 全曲线合计 1.2M，硬数口径）；gstack 行①「公开对照实测 + 删掉输的 skill」（观察室 2026-12-12 行） | 同域**弹药 +1**：jcode 的方法学三件套（方法文档/原始数据/口径声明）比 gstack 行已收形态更细（原始 CSV + 脚本化声明）；Atlas EXPERIMENTS 已有账本但无公开方法文档面——观察级，无承载面诉求 |
| **token_usage 口径陷阱声明**：`docs/HARNESS.md` 明写「token_usage is a snapshot of the latest provider request, not a delta or a running turn total…providers may revise their counts while streaming」「A remote agent may report only its final provider response. Its token_usage can include a valid price for **that response**. It does not cover earlier requests in the remote loop」 | EXPERIMENTS 开头口径行「token = 宿主侧硬数优先（子代理 usage 由宿主回执）」（`atlas-playground/EXPERIMENTS.md:3-4`） | **坑位警示弹药**：若采纳仓宿主是桥接/remote 形态，「宿主回执」本身可能只含最终响应而非全量——Atlas 账本读数偏低风险的外部实证声明；不立机制，EXPERIMENTS 口径行引用时可用 |
| **self-dev mode**：agent 进入 self dev mode 改自身源码，「edit, build, and test its own source code, then reload its own binary and continue work in your (potentially many) sessions」（README Self-Dev 段） | 「自己生成自己验收 ⇒ 真跑成隔离墙」在案立场（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md` 四块裁定：生成留 Atlas / 执行迁出双轨）；rust-anything 行升室判据「Atlas 在制定执行层代码重构/自举迁移协议时」（观察室 2026-11-19 行） | 同题参照：jcode 把「agent 改 harness 自身」产品化且带自证基建；Atlas 立场是隔离墙 + 维护者拍板。rust-anything 行升室时一并对照 |

**病案判断**：并行多会话域**升室判据实证 n=0**（「paths 外暂存被按本卡 AC 审过」无事故实证；维护者/采纳仓 worktree 并行跑 ≥2 张卡未发生——`atlas:duty-review/QUEUE.md` 并行三例行升室判据原文）；**G1 病案口径 n=1**——issue #110（2026-12-21 并注行，`atlas:duty-review/QUEUE.md` 归档区「撤回 issue #110 需求拆分」并注：单仓大需求本可并行却串行，其门禁语义冲突已由 `RFC-20261221-01` 落 A1 提示面三文件——提示面线；账本合并对账线仍在观察，该行自声明「病案数仍 1，G1 要求 n≥3 或成本份额 >5% 未达」）。n=1 < 3 ⇒ G1 不满足，全部挂观察级。另 W1 账本无「宿主回执漏计」实例（EXPERIMENTS 的子代理硬数来自本地 fresh-context 回执，非 remote 桥接形态）。

## 3. ② 机制拆解（文件与行为证据）

- **Swarm 通道**（README Swarm 段）：触发面 = server 检测「A 编辑了 B 读过的文件」（追踪实现落点未写明——「在 daemon 侧」系本备忘推断，README 只写 server 检测）；通知面 = 事件推给 B；处置面 = B 自主（忽略 / 查 diff）；消息面 = DM/广播/仓组三档。**完成状态自动管理**指 swarm 组与通道的登记，非质量判定——README 无「冲突解决正确性判据」表述。
- **swarm 工具**：agent 侧工具调用 spawn；headless 与 headed 双态；README 未给出 spawn 上限、预算门、失败回收语义——**回收面不可见**（未读实现，如实标注）。
- **HARNESS.md 宿主细节**（已读前 150 行）：`turn_outcome` 语义「Losing the transport is not a successful completion」（传输丢失 ≠ 成功，与 Atlas exit code 门同向）；session env overrides 显式声明「ephemeral…not a security sandbox」（自证边界声明，minimax 行⑤同款自证口径）；`set_context_cap`（会话级压缩预算上界，effective budget = min(模型窗口, 会话上界)）——上下文上限是**会话可配置面**而非 harness 强制。
- **bench 基建**：`scripts/bench_headless_memory.py`（README 链接到旧 commit `e168c36c` 的副本）+ 方法文档 + 原始 CSV；旧版对照快照用 `<details>` 折叠并注明「scripted December test compared two jcode builds only」（自曝旧对照是活模型、新对照只对自家两构建——**对照范围收窄声明**，罕见诚实）。

## 4. ③ 可抄件清单（逐件给迁移形态）

| 件 | 迁移形态 | 落点 | 判 |
|---|---|---|---|
| C1 运行中冲突通知 | 并行多会话行升室立项时，对照「通知 + 自主处置」vs Atlas「收口判红」两解法的取舍（首个待答问题 = 通知面会不会变成噪声放大器——Atlas 已有先例：`RFC-20261129-02` §3-N8 在 RFC 内只做另案登记，「无真实摩擦实证前不出声（防提示噪声放大器）」措辞实际出自 `atlas:duty-review/QUEUE.md` 观察室「升级同步出声提示」行的后置理由段） | 决策行对照件 | 挂并行行升室判据 |
| C2 agent 自主 spawn | 无消费面不迁移；若 D204 派工做「agent 发起派工」扩展，参照其「组/通道/状态自动管理」语义 | 无 | 不抄（无消费面） |
| C3 bench 方法学三件套 | EXPERIMENTS 若出公开对照版，补方法文档 + 原始数据 + 口径声明三件套（现账本只有结论表） | `atlas-playground/EXPERIMENTS.md`（仓外，本批不动） | 弹药，待真实需求 |
| C4 token_usage 口径警示 | W1 账本引用宿主回执时补一句口径限定（「回执为宿主快照口径，remote/桥接形态可能只含最终响应」）——**一行提示面，非机制** | EXPERIMENTS 口径行旁注 | 弹药，待 W1 复跑时并注 |
| C5 self-dev 隔离墙参照 | rust-anything 行升室（自举迁移协议）时，对照 jcode「自证基建（build/test/reload 自动链）」形态 | 决策行对照件 | 挂 rust-anything 行升室判据 |

## 5. ④ 不抄件及理由

- **单 daemon 多会话共享进程本体**：宿主架构面，Atlas 是宿主消费方（extensions/pi.ts 接线），不自建 daemon——`atlas:proposals/RFC-20261103-10` 执行层四块裁定已划界。
- **「automatically resolved」营销口径**：README 措辞夸大于机制（核错表已核），不按字面采信。
- **性能对照数字**：自报 + 方法文档未读 + 对照对象版本未声明，勿直引（防 gstack 行「原始记录在另一仓、未读勿直引」同款教训）。
- **视频输入 / KV cache / Hill-climbable measurements**：`docs/HARNESS.md` 仅 README 目录级提及（链接未抓正文），未读不评。

## 6. ⑤ RFC 起案建议

**不起 RFC。** G1 无病案；五件可抄件四件弹药/对照件、一件无消费面。若并行多会话行升室（触发 = paths 外暂存实证或 ≥2 卡并行真跑），届时以本备忘 C1 为对照件起决策行，本备忘即随行引用；W1 复跑若遇宿主回执口径疑点，C4 一行并注即可，不需机制面。

## 7. 评审记录

**轮 1（2026-12-24，tech-proposal-reviewer 一轮对抗评审）：修后通过——0 Critical / 2 Major / 3 Minor，五条全采纳，零否决零存疑。**

- [Major] 1（必修→已修）：§4 C1「噪声放大器」措辞归属错位——原文挂 `RFC-20261129-02` §3-N8 名下，实核该 RFC 无此措辞（评审实核 `proposals/RFC-20261129-02-adopt-onboard-stage.md` §3 N8 条目原文为「另案候选…挂 QUEUE 观察行等另案」），措辞实际出自 `atlas:duty-review/QUEUE.md` 观察室「升级同步出声提示」行后置理由段。已改为双引（RFC 定位 + QUEUE :41 措辞出处）。〔评审注明：RFC-20261129-02 自己的评审记录 M1 就修过同款「引证张冠李戴」，本仓对此零容忍〕
- [Major] 2（必修→已修）：§2 病案判断「病案 n=0」与账本口径冲突——issue #110（2026-12-21 并注行）已把「同工作树多卡并行的门禁语义冲突」计为**病案 1**（且 A1 提示面已按 `RFC-20261221-01` 落刀）；「n=0」仅在升室判据实证口径下成立。已改为双口径分写（升室判据实证 n=0 / G1 病案口径 n=1 未达 n≥3），G1 结论不变。
- [Minor] 3（采纳→已修）：EXPERIMENTS 1.2M 合计在 `:51`（R3 表内），不在原写 `:20-40` 区间。已改为分写（:20-40 W1 两轮 + :44-51 R3 全曲线）。
- [Minor] 4（采纳→已修）：§3「读集/写集追踪在 daemon 侧」是未标注的推断。已加「系本备忘推断，README 只写 server 检测」标注。
- [Minor] 5（采纳→已修）：§0「四块裁定的双轨原则」易误读为四块全双轨（实况 = ①双轨 / ②迁出 / ③迁出 / ④保留，评审实核 `RFC-20261103-10:47-52`）。已改「第①块双轨原则」并括注四块各自裁定。
- **评审顺带发现（记 QUEUE 账）**：QUEUE 观察室 jcode 行原写「issue #112（`15caa3b`，2026-12-23）」为**哈希张冠李戴**——评审实核 issue #112 落刀提交 = `475067c`（2026-12-22「fix(review): 增量复审继承前轮未变化封口条目…」）；`15caa3b`（2026-12-23）是 issue #118 的提交。主会话已用 `git log --all --grep="issue #112"` 复核确认并修正该行。
- **评审未核面**：jcode 外部锚全部未核（未克隆、无网络取证），只做内部一致性检查；备忘已标「未读/勿直引」项按约定不重复要求。

**修后结论：判不立项成立（G1：升室判据实证 n=0、病案口径 n=1 未达 n≥3）；五件全挂观察级，零改动。**
