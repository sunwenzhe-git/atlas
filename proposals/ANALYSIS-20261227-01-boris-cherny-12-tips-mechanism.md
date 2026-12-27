# ANALYSIS-20261227-01 — Boris Cherny「我现在怎么用 Claude Code」12 条（公众号三手转述）

> 来源：<https://mp.weixin.qq.com/s/Qa1X5_Iff_uhto1KiwzfsQ>（2026-12-27 用户直送）
> 源链：Boris Cherny（@bcherny）推文 12 条 → Nate Herk 视频逐条拆解 → 公众号中文转述（**三手**）
> 原文与一手核对：`archive/2026-12-27/boris-cherny-12-tips/work/`（`wx_article.txt` + 10 帧推文截图 + `factcheck.md` 逐字转录）
> 一手核对范围：26 帧实看 10 帧，覆盖第 1–10 条原话；第 11/12 条未看帧；第 6 条「Show more」之后未核
> **结论：判不立项（机制零新增、Atlas 零改动、不立 RFC；未双评）**——12 条里 7 条 Atlas 已有等价或更严落点，
> 1 条纯平台选型（第 2 条，另第 1 条的云端半边，已裁不抄），2 条有轻量落点但撑不起机制面，2 条无机制面；
> 剩余价值在维护者**个人用法层**（§3）与一条观察项（§5-A）。

## 0. 去重基线

- `proposals/` 无本文评估。唯一出现过的 Boris 字样 = `ANALYSIS-20261129-02:44,97` 把「Boris 259 PRs/月」
  标为传闻级勿直引——不同文章、不同主张，本文不翻案。
- 观察室既有近邻（均不重评）：L12 harness-audit 减法、L14 OpenWorker 审批阶梯（auto-approve reviewer 模型）、
  L38 错题本七家收敛、L47 多 Agent 工作台（并行隔离单元 = worktree）、L53 Karpathy 编码行为四原则、
  L76 Superplane（云端 runner 不抄）、L103 高耗时门短名单。
- 相邻判例：`ANALYSIS-20261215-01`（Matt Pocock TDD，判不立项，个人纪律归 L1/L2）——本文个人用法件沿用同口径。

## 1. 12 条 × Atlas 对应面对照

| # | Boris 原话要点 | Atlas 现行落点 | 判定 |
|---|---|---|---|
| 1 | 95% 在 Projects、5% 在 Tag；告别「多终端标签 × 多份 checkout」 | `patches/project-wiring/agent-pointer.md:18`（能独立验证的部分拆开并行）、`:21`（一卡一 worktree：`workflow worktree init/merge`）；观察室 L47 | **已有（仓内层）**；云端 Projects 属平台层，同第 2 条 |
| 2 | 全部在云端跑（本机常开 / 清 worktree / 并行 tsc 崩） | 执行器迁出已裁（观察室 L76：云端 runner 不抄，`RFC-20261103-10` 另案） | **不抄**（平台选型，在案裁决） |
| 3 | auto mode：**第二个 Claude** 判每次工具调用该不该放行 | `shared/global-rules.md:48-57` §7：四条一律人工，其余「低风险 + 审查者独立结论一致 ⇒ 自动通过」（`shared/independent-review.md:155`）；观察室 L14 同域 | **已有且更细**（人工门是闭集，不是模型说了算） |
| 4 | `verify` 技能进仓（可嵌套、就近挑、description 写适用范围）；跑真产物并试着弄坏 | `scripts/atlas_workflow.py:15`（`verify --check-cmd`）+ `agent-pointer.md:23` 提交前必过；审查者 fresh context `shared/independent-review.md:106`；「门会咬」四段对拍 `shared/global-rules.md:46` + `scripts/mutation_proof.py`；停止条件 = `shared/closeout.md:195-202` 清账门 | **已有且更严**（verify 是门不是技能；「弄坏」= 变异证明；就近作用域 = 卡级 `paths` / 覆盖矩阵） |
| 5 | routines：死代码 / fuzz / 实验代码内联 / flaky 测试 / CI 提速 / 包体积 / 文档保鲜 | 死代码 = `skills/atlas-ablate/SKILL.md:149` §2.5（**按模型代际手动触发，非定时**）；文档保鲜 = `finish` 新鲜度硬前置（`_support/workflow_finish.py:792`，`RFC-20261122-05`）+ `scripts/sync_artifacts.py` 手动一键对齐；flaky / CI 提速 = 无例程面（观察室 L103 只记高耗时门信号） | **轻缺口**：Atlas 不出例程面（§5-B） |
| 6 | 说要什么、别规定步骤；示例「修掉全部 flaky 的根因，用 CI 数据找」 | requirement 模式唯一（`agent-pointer.md:16`）；onegate「禁止反问可自查现状」（`b7c64f7`）；改动边界 §18（`shared/global-rules.md:161`）；代际减法前提 `skills/atlas-ablate/SKILL.md:4-5` | **已有**；外部同向确认。Atlas 更严一处：`:290` 禁写「模型变强所以 X 无用」，摘脚手架须逐代实测 |
| 7 | 把工具和 MCP 给它；每次判错问「它本来需要什么上下文」 | §15 流水线设计缺陷自感知上报（`shared/global-rules.md:133`）+ `agent-pointer.md:27`（`atlas report`）；观察室 L38 错题本；采纳仓接线触点 | **已有**（Atlas 用「门」保上下文新鲜，Boris 用「接数据」；路径不同、目的同） |
| 8 | `docs/PRODUCT.md` / `DESIGN.md` / `SECURITY.md` 进仓；没有威胁模型模型会按最坏假设过度保守 | `.atlas/spec/conventions/<topic>.md`（`shared/layout.md:101-116` §4.1：dispatch 注入、≤80 行、`paths:` 定向）——**合法落点已有**；缺的只是「威胁模型 / 产品原则归这里」一句指引 | **落点已有**；Boris 自述「刚开始试验」，不立项（§5-A） |
| 9 | 评审 / 守护（修测试构建、消化评审意见直到 PR 可落）/ 审批由 Claude 做 | Atlas 主业：`shared/independent-review.md` 全文 + 暂存面评审 + 发布闸；`shared/global-rules.md:57`「审查者可替人读，不能替人签」 | **已有**；方向一致不冲突（Boris 说的是 Anthropic 内部 PR 审批；Atlas 四条人工门保留）。一手源《How the Claude Code team does code review》**未读** |
| 10 | 用 Claude 优化一切；提示词 = 可测目标 + 循环到位 + 配合 #4 端到端自测 | `skills/atlas-ablate/SKILL.md:4`（质量 × 速度 × token 减法引擎，带量具与台账）；观察室 L103 | **已有**（Atlas 更重）；Boris 的轻量提示词样式可个人借用（§3-P2） |
| 11 | 让 Claude 做讲解视频 / artifacts | `docs/map/` 交互图（已拍板私有） | **不抄**（无机制；Atlas 不是内容生产工具） |
| 12 | 让 Claude 做你觉得太难的事 | 无对应面 | **不抄**（口号，无机制） |

层定位沿用 `docs/guide/comparison.md:37`：第 1/2/6/10/11/12 条的可用部分属 **L1/L2（个人用法 / 会话纪律层）**，
Atlas 本体在 L4，不介入。

## 2. 机制拆解（以截图原话为准）+ 公众号版失真点

原话逐字转录见 `archive/2026-12-27/boris-cherny-12-tips/work/factcheck.md` §一。要点：

1. **auto mode 的本质是「模型判官」**（第 3 条）：不是名单、不是规则，是第二个模型实例逐调用裁决。
   Atlas 的对应物是「独立审查者 + 人工门闭集」——Atlas 多了一层「哪四类永不由审查者签」。
2. **verify 是「可嵌套的就近技能」**（第 4 条）：`You can have as many of these as you want … they can
   even nest. Claude will know to reach for the right one.`；description 同时写**何时用与何时不用**
   （`Use before shipping any change to what the CLI does, but not for docs or tests alone`）。
3. **routines 是「按周跑的维护清单」**（第 5 条），八项里四项与 Atlas 日常同题：flaky 测试、CI 提速、包体积、文档保鲜。
4. **原则文档是试验**（第 8 条）：`I have started experimenting`。核心论断 = 没有威胁模型时模型按最坏假设行事、过度保守。
5. **上下文缺口复盘问句**（第 7 条）：每次判错问 `what is the context Claude would have needed to do this better?`
   ——修法是「接数据 / 给工具」，不是「加规则」。
6. **优化的提示词样式**（第 10 条）：目标可测（`<5 mins` / `<500ms`）+ 不达不弃（`keep iterating and testing till
   you hit that`）+ 前置依赖第 4 条（`so Claude can profile and test its work end to end`）。

公众号版失真 10 处（逐条见 `factcheck.md` §二），要紧的三处：

- **D1**：routines 清单 8 → 3，漏掉的 4 项恰是与 Atlas 最相关的。
- **D3**：auto mode 丢了「第二个 Claude」——机制被降级成泛泛的「自动判断」。
- **D4**：原则文档丢了「刚开始试验」——读起来像定式，原话是试验。
- 另：第 6 条「护栏」与第 7 条「四个 C」都是 Nate 的引申 / 营销框架，不是 Boris 的话（D8 / D9）。

## 3. 可抄件清单

**Atlas 机制面：0 件。** 以下 5 件属**维护者个人用法层**（L1/L2），不进 Atlas 机制、不产生机器门：

| 件 | 来源 | 迁移形态（个人用法） |
|---|---|---|
| P1 放权三件套写进仓规 | 第 3 + 6 + 8 条合并 | auto 档放行 + 目标级提示（要什么 / 为什么 / 绝不允许什么 / 怎样算好）+ **红线与「不用问」清单写进仓库**。本机 harness 的 guarded 档只认危险命令名单、没有模型判官，名单外的红线要靠自己写下来才对所有 agent 生效 |
| P2 优化提示词样式 | 第 10 条 | 「把 <指标> 做到 <阈值>，不达继续迭代并自测，直到达到」——比「优化一下」多三样：可测目标、停止条件、自测手段 |
| P3 判错复盘问句 | 第 7 条 | agent 判错时先问「它本来需要什么上下文」，优先补数据 / 接工具，其次才是加规则 |
| P4 skill 写法两点 | 第 4 条截图 | description 写清「何时用、何时不用」；同类技能可按目录就近放多份 |
| P5 只读维护例程（可选） | 第 5 条 | 仓内周例程候选：全量跑 3 次比对失败集（flaky）+ `sync_artifacts.py --check`（文档漂移），**只登记不落刀**；成本 = 额度，默认不建 |

## 4. 不抄件清单及理由

- **云端 Projects / 全部云端跑**（第 1/2 条）：平台选型；执行器迁出已有在案裁决（观察室 L76，`RFC-20261103-10`）。Atlas 的对应物是 worktree 隔离，已在。
- **模型判官式 auto mode**（第 3 条）：Atlas 已有「低风险 ⇒ 审查者一致自动通过 + 四条一律人工」，且刻意保留人工签；换成一个模型说了算会削弱 `shared/global-rules.md:57`。
- **verify 技能化**（第 4 条）：Atlas 的 verify 是门（未过不得提交 / 收口），比技能更硬；「弄坏」已是变异证明。
- **例程面做成 Atlas 产品功能**（第 5 条）：无采纳仓需求信号；Atlas 定位是需求 → 验收 → 收口治理，不在维护排程。
- **`docs/SECURITY.md` 新开落点**（第 8 条）：`.atlas/spec/conventions/` 已是合法落点，再开一个等于双真相源（`shared/global-rules.md` §2）。
- **PR 审批全交模型**（第 9 条）：与「审查者可替人读、不能替人签」的四条人工门并存即可，不改。
- **四个 C / Herk Loop**（第 7 条公众号版）：Nate 的营销框架，非 Boris 原话，无机制。
- **讲解视频 / artifacts、更有野心**（第 11/12 条）：无机制面。

## 5. RFC 起案建议

**不起案。** 两条观察项，够不上立项判据：

- **A（观察室）原则 / 威胁模型进仓指引**【快车道：skills/提示面】：升室 = 真实采纳仓出现「agent 在安全取舍上按最坏
  假设行事 ⇒ 过度保守 / 返工」≥1 例，或 ≥2 个采纳仓已有 SECURITY / DESIGN 原则文档而 Atlas 注入面没带到 ⇒ 在
  conventions 指引加一句「威胁模型 / 产品原则归这里」（纯文档，零机器门）。前置问题：采纳仓里有没有这类文档（未查）。
- **B（不登记）例程面**：Atlas 不出；仓内只读例程（§3-P5）待维护者点名才建。前置问题：周例程的额度成本（未估）。

**后续线索（不在本备忘范围）**：第 9 条随帖一手源《How the Claude Code team does code review》
（<https://claude.dev/blog/solving-code-review-at-anthropic>，未读）落在 Atlas 评审主业正中心，
建议单独走一遍文章评估流程。

## 附：未独立复核、勿直引

Nate Herk 的全部数字与评论（Skill Loop 92→49 分钟 / $19.18→$8.95 / 7.4→8.0，评分方法未披露）；Lauren Tan
「一个月 2,000 个 PR」；模型号「Opus 4.8」「Opus 5.6」（源文如此）；Boris 第 6 条 Show more 之后全文、第 11/12 条原话；
一手源搜索摘要里的「日变更 2,500 → 30,000+、revert 率降 40%+」。
