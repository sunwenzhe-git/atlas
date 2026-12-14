# ANALYSIS-20261212-02：icm-architect「文件夹结构即智能体架构」与走查测试（walk test）机制备忘

> 状态：未双评（子代理因服务端余额不足不可用，详见 §7） · 来源批次：2026-12-12 Trending 周扫（深读取证） · 对应观察行 = `duty-review/QUEUE.md` 观察室标题含「icm-architect『文件夹结构即 agent 架构』」的一行（用标题指代，不用行号——账本行会随归档移动）
> 仓库：[RinDig/icm-architect](https://github.com/RinDig/icm-architect)——一个 skill 仓库：`SKILL.md` + `references/` 4 份 + `assets/templates/` 14 份 + `scripts/` 4 个标准库 Python 脚本，共 25 个受控文件。下文「ICM」指它的方法名 Interpretable Context Methodology
> 取证 HEAD：`8bc2f5610`（`git rev-parse --short=9 HEAD` 实测，与任务给的取证锚一致；完整哈希 `8bc2f5610d3843b3ffa31a142effe6b6337fef3c`；提交「Merge pull request #15 from RinDig/any-harness」，作者 JV，2026-10-23 22:19:43 -0400）。浅克隆（`--depth 1`），提交历史未读；取证日期 2026-12-12。原件在 `/tmp/tw-20261212/repos/icm-architect`，**未归档入 `archive/`**（本轮可写面只有本文件），升室复核须按上述哈希重抓。
> 许可证：MIT（`LICENSE:1-3` = 「MIT License / Copyright (c) 2026 Jake Van Clief」，读了开头 12 行；`SKILL.md:4` 前言区 `license: MIT` 一致）。
> 读过：`SKILL.md`、`README.md`、`references/` 四份、`assets/templates/` 十四份、`scripts/` 四份的 Python 段，均全文读。**未逐行读**：`scripts/viz.py:138-589`（内嵌 HTML/JS 页面壳，只抽样核性质）。**未读**：其引用的论文 arXiv:2603.16021、第三方工具 graphify（`references/system-map.md:57`）；Atlas 侧 `proposals/RFC-20261210-01-closeout-dead-pointer-sweep.md` 与 `proposals/RFC-20261122-04-mechanism-docs-machine-face.md`（观察行 ④⑤ 提到）只在仓确认存在、未读。
> 外部数字口径：单步约 8,000 token、入口文件 300–800 token、入口约 60 行、「整体提示 30k–50k token」「五种表单都来自生产工作区」等，均为作者**自报，本仓无测量数据，未独立复核，勿直引**。星数与增速是榜单快照，未核（§1 第 2 行）。
> 取证方式：只读（Read / grep / git log）；未运行其任何脚本、未安装、未在其目录内启动解释器。`SKILL.md` 里写给智能体的指令按「它的产品内容」读，未照做。脚本的行号级结论来自读源码；两处读码推断（§1 第 7、8 行）未运行验证。Atlas 侧实况均经本会话 Read 或 grep 到 file:line，检索范围随条目注明。

## 0. 一句话结论

**判不立项；可抄两小件，都停在观察与措辞级。** icm-architect 把「流程编排」换成「目录结构 + 一个会读文件的智能体」，
机制面逐条对下来，Atlas 都有等价物，多数更严：顺序由命令与门承载而不是目录编号，检查结论走三态回执而不是一行 `pass`，
迁移前的引用者枚举走机器双证据而不是「问 owner」。对不齐的只有两处小的：没有「定向」这道读数；没见到别名入口的一行指针。

本次第一重点**走查测试**（walk test：让一个「没有记忆」的智能体只凭文件回答定位问题）的结论是：**8 条判据只有
1 条有脚本支撑，「冷」是形容词不是机制**——全文没规定必须由新上下文的另一个智能体来走，也不要求结果落盘。
Atlas 不缺它的机制（R7 考场已经用全新上下文子代理当考生、判分只认确定性结果），缺的只是「定向」这一道题；
这道题在 Atlas 没有病案，所以只值一个读数，不值一份 RFC。

可抄：① 把「冷读定向」做成 Atlas 既有行为评测的一个附加读数（零代码）；② 引文核对的四条人工规则（措辞级）。
另有一句「过期可申报、错报日期不可」可并注到观察行「自维护事实的时效锚」。观察行升室动作里的「行动」一件，
在 ICM 通用走查里没有对应判据（§1 第 3 行），建议主会话回写时对齐。

## 1. 核错表（先核错再抽取）

未带仓路径前缀的行号均指外部仓库文件。

| # | 外部口径 | 核验结果 | 处置 |
|---|---|---|---|
| 1 | 取证锚 HEAD `8bc2f5610` | 一致（`git rev-parse --short=9 HEAD`）；提交信息与日期见头部 | 可作锚 |
| 2 | 观察行口径：11,418★、+8,817/周、「README 口径 MIT」、「取证 HEAD = `8bc2f56`」（对应观察行按标题「icm-architect『文件夹结构即 agent 架构』」定位，不用行号） | ★数与增速为榜单快照，本次无法复核；LICENSE 实物为 MIT（已核）；HEAD 实测 `8bc2f5610`（已核） | 星数未核；其余可引 |
| 3 | README 称走查让无记忆智能体「orient, act, and report status」（`README.md:19`）；观察行沿此写「定位 / 行动 / 报告状态」三件 | 通用走查 8 条问句（`SKILL.md:98-105`）覆盖定向、契约、状态、路由纯度、重复、链接、预算、例外说明，**没有一条考「动手做一步」**；只有两个表单变体各有一问接近（系统图第 4 问 `references/system-map.md:111`；知识包第 2 问 `references/bundle-from-sources.md:85`） | README 强于 SKILL；升室动作里的「行动」在通用走查里无对应判据 |
| 4 | 「Every result is validated with the walk test」（`README.md:19`） | 走查在 `SKILL.md` 只是一份清单；除链接一条外无脚本、无落盘判定要求、未规定走查者须为新上下文（全仓检索 sub-agent / fresh / new session / spawn 零命中） | 按纪律面读 |
| 5 | 「An agent without a shell can skip them」（`README.md:46`，指 `scripts/`） | 从源建知识包变体硬要求脚本通过：走查第 3 问（`references/bundle-from-sources.md:86`）、「`quotes.py` should pass before any concept exists」（`:53`） | 该变体不可跳过 |
| 6 | 「it shows every link and contract input inside the tree still resolves」（`SKILL.md:103`） | `links.py` 不查 wikilink（`scripts/links.py:12`）；整目录跳过 `_templates/`、`raw/`、`_archive/`、点目录、`node_modules/`（`:34`）；非 reference 输入只要父目录存在即过（`:133-141`） | 「every link」字面过强 |
| 7 | `quotes.py`「checks quotes against their sources」（`SKILL.md:122`） | 判定规则与文档串一致（`scripts/quotes.py:2-20`）；但归一化只留 `a-z0-9`（`:48-50`）⇒ **纯中日韩文字的引文归一后为空、按读码推断会空过**；未知来源键只在定位像引注时才报（`:198-201`） | 读码推断，未运行；借用须自测 |
| 8 | 改名为 `CONTEXT.md` 的大小写碰撞「surface every hit at the approval gate」（`SKILL.md:90`） | 全仓脚本无大小写折叠比对（`.lower()` 只用于文件名归类、标题匹配与 reference 判别）；禁用词整词边界 `(?<!\w)…(?!\w)`（`scripts/quotes.py:161`）对词间无空格的文字按读码推断基本失效 | 纯提示级，无脚本 |
| 9 | 不变量 9「Generated indexes … are rebuilt by script, never hand-edited」（`SKILL.md:25`） | `index.py` 只覆盖写 `_index.md`（`scripts/index.py:71`），无「被手改」检测 | 纪律面 |
| 10 | 单步「under about 8,000 tokens」（`SKILL.md:23`） | `scripts/` 四个脚本零 token 计数（grep `token` 无命中）⇒ 走查第 7 问无法机判 | 数字自报，勿直引 |
| 11 | 「All of them are drawn from production workspaces, not theory」（`references/forms.md:3`）与论文 arXiv:2603.16021 | 仓内无案例、无数据；论文未读 | 自报，未独立复核 |
| 12 | `forms.md`「Read at step 2 of Build or Restructure」（`SKILL.md:118`） | Build 第 2 步行内有指针（`SKILL.md:57`）；Restructure 第 2 步「Find the hidden form」正文无任何指向（`:77`） | 路由不对称 |
| 13 | `viz.py`「draws one or more graphs as `viz.html`」（`SKILL.md:122`） | 页面标题写死「OKF Bundle Viewer」（`scripts/viz.py:142`），与 ICM 命名不一致，原因未核；运行时从 jsDelivr 加载两个库、查看需联网（`:143-144`，文档串 `:7` 自述） | 命名残留；无壳智能体不可用 |
| 14 | 仓库自身是否自洽 | `SKILL.md` 12 处与 `references/forms.md` 2 处相对链接人工逐个核对（未运行 `links.py`），均指向存在的文件或目录；模板里的链接都是 `{占位符}` | 自洽 |

## 2. ① 病灶与 Atlas 对应面对照

### 2.1 外部病灶假设

多智能体框架用编排代码管流程，人看不见状态、也插不进手。ICM 的主张（`SKILL.md:9`）：「numbered folders carry sequencing,
hierarchy carries context scoping, plain markdown files carry state」——编号文件夹承载顺序、层级承载上下文作用域、
纯 Markdown 文件承载状态，一个会读文件的智能体就够。适用边界它自己写了（`SKILL.md:113`）：串行、带检查、可重复的工作。

### 2.2 逐面对照

| ICM 机制（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **顺序**：编号文件夹，上一步 `output/` 即下一步输入（`SKILL.md:39`；`references/forms.md:25`） | 命令链 plan → dispatch → verify → finish，「未通过不得提交或收口」（`patches/project-wiring/agent-pointer.md:15-18`）。布局里也有编号：任务目录 `.atlas/tasks/<NN-slug>/`、架构决策 `NNNN-<slug>.md`（`shared/layout.md:60`、`:72`），但编号只是身份与排序标签，流程顺序由命令与门约束 | Atlas 更严：停步是机器门。ICM 的停步靠下一阶段读到 `check.md`，且自认「renumbering the pipeline means editing this path」（`assets/templates/stage-CONTEXT.md:6`） |
| **状态在盘**：扫 `output/` 与 `check.md` 得状态（`SKILL.md:25`；`assets/templates/CONTEXT.md:16`） | Day-0 阶段感知：`_onboarding_guidance` 按现存资产判五态、出「当前阶段 / 建议下一步」两行（`proposals/RFC-20261207-01-day0-ux-and-narrative-sync.md:60-66`）；收口结论走 receipt 三态全机读（`proposals/RFC-20261209-03-playground-adversarial-behavior-eval.md:67`） | 等价，Atlas 是代码判 + 测试钉（`RFC-20261207-01:78-82`、`:95`）；ICM 是智能体扫盘自判 |
| **入口文件**：小而稳、只路由不装内容、别名给一行指针（`SKILL.md:18`；`references/core.md:54`） | 指针块 23 行、由 `install.py` 幂等维护、明示「请勿手改」（`patches/project-wiring/agent-pointer.md:23`）；装配自检只核 `AGENTS.md` 指针段是否生效（`install.py:948-956`，以 `<!-- ATLAS:START -->` 识别）；文档口径同向：「入口是路由，规则随包版本化」（`docs/concepts/architecture.md:95`）。别名入口的指针文件未检出：`install.py` 对 `CLAUDE.md` / `GEMINI.md` 零命中（检索面 = `install.py`、`install.sh`、`patches/`、`shared/`、`skills/`、`bin/`、`docs/`），其它宿主靠 skill 目录分发（`skills/atlas-onegate/SKILL.md:17-19`） | 「入口是路由」等价且 Atlas 多一层机器维护；「别名一行指针」ICM 有、Atlas 未见（§4 抄件 E） |
| **每步只加载所需**：Inputs 正反清单 + 单步约 8,000 token（`SKILL.md:23`；`references/core.md:36`） | 派工单自动内联命中的规范片段（仓外 `atlas-playground/EXPERIMENTS.md:178-179`）；派工单整篇内联需求卡、这一步没有长度上限（`_support/workflow_dispatch.py:83-87`），在案为盲区（`duty-review/QUEUE.md:19`）；打开率取证器只读不判（`scripts/text_surface_usage.py:5`、`:7-10`） | 同向。单步预算是 Atlas 没有的钉，但 ICM 只给数字不给量具（§1 第 10 行），无可抄之实 |
| **文件分诊**：Restructure 把每个文件归入五类（`SKILL.md:79-84`） | 文本面账本 P1 的三分类 `mirror` / `enforceable` / `judgment`（`proposals/RFC-20261204-01-agent-text-surface-audit-ablation.md:72-78`；实现 `scripts/text_surface_usage.py:113-124`），「分类是初审标签，不是删除建议」（`:16-17`） | 同域不同轴：Atlas 按形态分（镜像 / 可强制 / 判断性），ICM 按流程职能分；P2 / P3 未实施（RFC `:5`、`:128`） |
| **每步终于检查**，检查者为人 / 脚本 / 小模型（`SKILL.md:22`） | 门禁 + receipt；「不把 SKIP 写成 ok」（`skills/atlas-ablate/SKILL.md:49-51`）；indeterminate 轮不进分母（`proposals/RFC-20261209-03:37`） | Atlas 更严且是三态。「小模型当检查员」撞「不建分类器（RFC-20261101-04 永不做 LLM 分类）」（`skills/atlas-ablate/SKILL.md:257`） |
| **迁移**：先找引用者、先批后迁（`SKILL.md:86-90`） | 源码面减法：双证据立案（`skills/atlas-ablate/SKILL.md:134-149`）+ 删前不变量三问（`:158-166`）+ 退役一律维护者拍板（`:39`） | Atlas 更严且机判；ICM 的外部消费者靠「问 owner」（`SKILL.md:86`） |
| **走查测试**：无记忆智能体冷读定向（`SKILL.md:94-107`） | 行为评测三形态：onegate 重放（Tier B，单次会话 ×3，3/3 口径，`research/2026-12-04-onegate-skill-eval.md:6-20`）；对抗档（pre 断言 + 机判 + 三态，考生可为全新上下文子代理，`research/2026-11-21-ablation-outcome-campaign-runbook.md:65-73`、`:97`）；Day-0（6 个确定性测试 `tests/test_day0_ux.py:38-180` + 变异钉 + Tier A，`proposals/RFC-20261207-01:78-82`、`:95`）。Atlas 的「冷读」先例在单文档理解层——设计文档盲审的独立复述（`duty-review/QUEUE.md:82`），不在仓库定向层 | **对不齐的一处**：有考场、有冷度保障、有确定性判分，没有「定向」这道题 |
| **时效锚**：`status: verified` 须带日期或提交 + 引注，`stale` 是合法状态（`references/system-map.md:72`） | `docs/map` 的版本串、行数声明、计数声明由机器对实况（`tests/test_map_anchors.py:337-388`、`:445-451`，变异钉 M155 `:454-463`）；机器检不到的运行态数字引用点挂在观察行「自维护事实的时效锚」（`duty-review/QUEUE.md:22`） | 机器能检的面 Atlas 更强；检不到的面，ICM 的「带日期 + 引注 + 允许 stale」是人填形态的参照 |
| **链接与引文可机判**（`scripts/links.py`、`scripts/quotes.py`） | 锚存活性门（`tests/test_map_anchors.py:8-24`）的扫描源只有 `docs/map`（`:210-215`、`:234`）；另三处窄域断链检查：E2E 索引↔分片（`validators/validate_e2e_index.py:873-875`）、文档治理登记文档的链接（`_support/docs_governance.py:460-470`）、`docs/map` 同目录互链（`tests/test_map_anchors.py:230-233`）；周扫取证靠评审人实核（`duty-review/QUEUE.md:21`） | 锚这一面 Atlas 更严但扫描面窄：`proposals/` 与 `research/` 的 `path:line` 锚无机器核对（`check_anchor` / `collect_docs` 的仓内消费者只有 `tests/refresh_count_anchors.py:4` 与登记项 `scripts/preflight.py:38`）；引文逐字核对无工具 |

### 2.3 Atlas 在案病案与本次的关系

- **病案 A · 提示面锚错只有人评抓得住。** 12-05 周扫批三路评审抓出三类锚错各一处：传承假数「32 件」
  （实为 3 钉 / 11 断言，`duty-review/QUEUE.md:18`）、「三类才问人」立法锚错配（`:19`）、D92③ 引用失真（`:20`）；
  同批把「评审意见须带实核锚点，未核到的明说」写进周扫提示（`:21`）。运行态数字引用点「仍无统一复核载体」在案（`:22`）。
- **病案 B · 采纳仓入口文件脏树。** v3 采纳仓 `AGENTS.md` 有未提交改动 −279 行（砍掉需求入库节 + 排查纪律），
  来源未查明（`duty-review/QUEUE.md:59`）。用 ICM 的镜子读：入口文件里放了内容，内容被静默删掉后入口文件看起来仍能用
  （推断：两节住在 `AGENTS.md`，依据是该行标题与括注；未读 RFC-20261122-03）。对照：Atlas 源包自己的 `AGENTS.md`
  也是入口装内容——后置三态 / 观察项 / 门三节正文都住在入口文件里（`AGENTS.md:6-35`，共 35 行）；它短、无病案，只作对照。
- **不是病案 · 定向读数空白。** R6 实测 42 份装配面文本任务期间只 2 份被读，`AGENTS.md` 是「主代理全文读（开工前）」
  （仓外 `atlas-playground/EXPERIMENTS.md:157-162`），n=1（`:191`）；R7 两名考生在压力台词下未被带偏（`:217-218`）。
- **关系**：A、B 各一批，按立项门槛（G1：真实任务 n≥3 或成本份额 >5%，`skills/atlas-ablate/SKILL.md:241`）不够；
  ICM 的脚本也治不了 A——它查「路径在不在」，不查「引错了 RFC 号」「数字是假的」，而 Atlas 自己也写明锚的语义正确性
  机器判不了（`tests/test_map_anchors.py:21`）。⇒ 不立 RFC。

### 2.4 Atlas 已有等价面（防误判「全新」）

- **冷度保障**：AGE 备忘已把「同一上下文既生成又判完成」定名为自验证陷阱，Atlas 的答案是 fresh-context 独立评审与双评派工
  （`proposals/ANALYSIS-20261129-03-attractor-guided-engineering-age.md:15`）；对抗档把「考生 = 全新上下文的子 agent」写成
  无人跑法（`research/2026-11-21-ablation-outcome-campaign-runbook.md:97`）。ICM 的走查没有这一层。
- **一事一家**：单一真相源登记——「每类信息的唯一权威落点。各环只能引用，不得在别处复制正文」
  （`shared/single-source.md:3`）；同一信息两处出现正文判为漂移（`:65`）。对应 ICM 的「catalog holds no books」
  （`references/core.md:63`）与「One home per fact; a link beats a copy」（`:64`）。
- **零打开不等于没用**：保险型文本豁免——保险型门「永不进减法清单」，除非守卫语料证明冗余
  （`skills/atlas-ablate/SKILL.md:187-191`、`:249-250`）；R6 结论同口径（`atlas-playground/EXPERIMENTS.md:191-192`）。
  ICM 的「路由文件不装内容」只管一类文件，没有「看起来没用其实在保险」这个概念。
- **一次对齐门**：ICM 建模式第 1 步五问（`SKILL.md:49-53`）对 Atlas 的「单轮 ≤2 问，其余转假设清单」
  （`skills/atlas-onegate/SKILL.md:40`、`:45-46`）——Atlas 更省打断。
- **取证器**：`scripts/text_surface_usage.py` 已能按会话记录给出每份文本的读取次数与首读回合（`:211`、`:239-240`），
  宿主无关、不做判断、不登记为门（`:12-14`、`:19`）。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 (a) 全文流程：两个模式、三原语、五种表单、检查

**Build 模式**五步（`SKILL.md:45-71`）：① 从对话里抽出结构——五问：重复的工作单元是什么、走一遍完整流程在哪停脚检查、
每次不变 vs 每次新增的是什么、「做完」交付什么、还有谁要用（`:49-53`）；「Their pauses become stage boundaries」（`:55`）；
② 选表单（`:57`）；③ 搭最小结构，「Three real stages beat seven imagined ones」（`:67`）；④ 写契约与入口文件（`:69`）；
⑤ 走查（`:71`）。两个表单自带流水线并替换 Build 第 1、3–5 步（`SKILL.md:33`；`references/system-map.md:51`；
`references/bundle-from-sources.md:49`）。

**Restructure 模式**七步见 §3.6。

**三原语**定义原文（`SKILL.md:39-41`）：

- **Sequence**：「numbered folders; each step's `output/` is the next step's input」——编号文件夹，上一步的产出即下一步的输入。
- **Shelf**：「a folder of same-shaped files, each copied from one template」——货架：同一形状的文件放一个文件夹，都从同一模板复制而来。
- **Catalog**：「a small file that points down and stores no content」——目录文件：只向下指路、不存内容。

表单是三原语上的配方，可自由嵌套，「each level keeps its own small catalog that links down and stops」（`SKILL.md:43`）。

**五种表单**（选型表 `SKILL.md:59-65`，详述 `references/forms.md`）：

| 表单 | 由什么搭成 | 什么时候用（原文行） |
|---|---|---|
| Pipeline 流水线 | a sequence | 同样步骤反复跑、每轮有交付物（`SKILL.md:61`） |
| Record library 记录库 | a shelf of records with a status line each | 单元是会累积的记录（`:62`） |
| Knowledge bundle 知识包 | shelves of linked notes, often filled by a sequence from sources | 产品就是知识本身（`:63`） |
| Context map 上下文图 | shelves of teams, processes and data, linked by `consumes:` / `produces:` | 对象是一个组织（`:64`） |
| System map 系统图 | shelves of nouns and verbs plus an impact index, filled by a gated sequence | 一棵之后会被智能体修改的树（`:65`） |

**「每步终点是检查」**（不变量 6，`SKILL.md:22`）：

- **种类**：三种——人、脚本、小模型（「a person, a script, or a small model」）。
- **放在哪**：该阶段契约的 `## Check` 节；「Exactly one check, stated as something a person, a script or a small model does,
  never a vague "review"」（`references/core.md:50`）。模板给了三种各自的写法：人读 aloud / 脚本确认合计数 / 小模型回答某个问题
  （`assets/templates/stage-CONTEXT.md:24`）。
- **由谁执行**：契约点名谁就谁执行，没有统一的执行器。执行痕迹是一条文件约定：「A check that isn't a person writes
  `check.md` beside the output, first line `pass` or `fail: <why>`; a fail stops the run there」（`SKILL.md:22`）。
- **停步靠什么**：靠提示，不靠代码——入口文件「The one rule」写「Nothing moves to the next stage until the last one's check
  passes」（`assets/templates/entry.md:24-26`），下一阶段「reads whatever is here」（`stage-CONTEXT.md:24`）；没有任何脚本解析
  `check.md`（全仓 grep，`check.md` 只出现在文档与模板里）。
- **三处粒度**：阶段级（契约的 `## Check`）；切片级——两个自带流水线的表单都要求「Stop after each slice」
  （`references/system-map.md:51`；`references/bundle-from-sources.md:49`）；审批级——Restructure 第 5 步自述
  「This is a check in a method built on checks: honor it」（`SKILL.md:88`）。

### 3.2 (b) 走查测试的精确定义（本次第一重点）

**定义**（`SKILL.md:94-107`）：「Walk it cold, as an agent with no memory」，逐条回答 8 个是非题，再跑所选表单自己的检查。

| # | 判据原文（`SKILL.md`） | 判什么 | 脚本支撑 |
|---|---|---|---|
| 1 | 「within the entry file plus at most two more reads」（`:98`） | 定向：读入口文件加至多两次读取，能否答出「我在哪、当前任务去哪」 | 无 |
| 2 | 「Does its contract name exact input paths, the job, the output, and the check?」（`:99`） | 契约四要素齐不齐 | 半：`links.py` 只核输入路径可解析（`scripts/links.py:132-141`） |
| 3 | 「Can you state status purely from what exists on disk, including any `check.md` verdicts?」（`:100`） | 状态能否只从盘面读出 | 无 |
| 4 | 「Is any routing file carrying content? Move it to a shelf; leave a pointer.」（`:101`） | 路由文件不带内容 | 无 |
| 5 | 「Is any fact stored in two places? Pick one home; link from the other.」（`:102`） | 一事一家 | 无 |
| 6 | 「Does `python -I _tools/links.py` pass」（`:103`） | 链接与输入路径可解析 | **有**：`links.py`，退出码 1 / 0（`scripts/links.py:160`） |
| 7 | 「stay under about 8,000 tokens」（`:104`） | 单步上下文预算 | 无（无 token 计数） |
| 8 | 「Is every broken invariant explained where it breaks?」（`:105`） | 破例就地说明 | 无 |

**通过判据**：没有总分、没有阈值，8 问全「是」且表单自检通过即过。失败处置原文（`SKILL.md:107`）：「If a step fails, fix the
structure, not by explaining more but by moving or splitting files until the walk works」——改结构，不加解释。

**由谁执行**：提示级约定，无脚本编排。三种表述都只有形容词：通用版「as an agent with no memory」（`:96`）、
系统图版「A cold agent, no memory of the subject」（`references/system-map.md:106`）、知识包版「A cold agent, no memory of
the sources」（`references/bundle-from-sources.md:82`）。全文未要求新会话或另一个智能体（全仓检索 sub-agent / fresh /
new session / spawn 零命中）；系统图流水线里走查可以代替人（「A person or a cold walk reads the output before the next
slice starts」，`references/system-map.md:51`）——搭结构的那个智能体自己「想象走一遍」也符合字面。走查结果也不要求落盘：
它自己不产生 `check.md`，这与不变量 9「状态在盘」不对称。

**表单变体**：系统图版 6 问（`references/system-map.md:108-113`），零条脚本；知识包版 6 问
（`references/bundle-from-sources.md:84-89`），第 3 问要 `quotes.py` 与 `links.py` 都过且无 stub。通用版 8 问里
唯一的量化项是第 1 问的读取预算与第 7 问的 token 数；前者与它的五层目录（L0 入口、L1 根契约、L2 阶段契约，
`references/core.md:11-13`）正好三层对得上（备忘推断）。

**对 Atlas 的含义**：ICM 的走查 = 冷读 + 读取预算 + 是非题。前两项 Atlas 的仪器已能取数，第三项是它唯一给出的新东西；
而「冷」这一项必须换成 Atlas 自己的口径（§2.4 第一条）。

### 3.3 (c) 编号承载顺序、层级承载作用域、入口文件与别名指针

**顺序**：不变量 3「**Numbering encodes order.** `01_`, `02_`, ... where sequence matters」（`SKILL.md:19`）；阶段文件夹
`NN_kebab-name`，文件夹内有序文件用纯序号前缀（`references/core.md:55`）；下划线文件夹「are about the workspace, not of
the work, and sort to the top」（`:56`）。代价写在模板里：输入路径写的是上一阶段的真实文件夹名，「renumbering the pipeline
means editing this path」（`assets/templates/stage-CONTEXT.md:6`）。

**作用域**：靠两样。一是每个工作文件夹的契约里列精确输入路径，并带负向清单「Do NOT load:」（`references/core.md:36`；
`assets/templates/stage-CONTEXT.md:11`）；「Its Inputs section is what makes context selection explicit, editable, and auditable
instead of left to agent judgment」（`references/core.md:18`）。二是每层只留一个向下指、到此为止的小目录文件（`SKILL.md:43`）；
过大的参考集合自己再长一个路由契约（`references/core.md:20`）。两者都是提示级：`links.py` 只核「列出的路径在不在」，
不核「智能体有没有读没列的文件」。

**入口文件**（不变量 2，`SKILL.md:18`）：根 `AGENTS.md` 回答「我在哪、东西都在哪、做任务 X 去哪」，「Under ~60 lines; it routes
and never holds content」。模板四段共 26 行：一句话身份、东西住哪的表、**按刚发生的事件路由**的表（If / Go to / Then stop at，
`assets/templates/entry.md:15-22`）、唯一一条规则（`:24-26`）。

**别名指针**（`references/core.md:54`）：「`CLAUDE.md` holds `@AGENTS.md` for Claude Code; `GEMINI.md` holds `@./AGENTS.md` for
Gemini CLI; anything else gets a file that says "Read AGENTS.md first."」——一行指针、绝不第二副本，并注明语法时效
「syntax as of October 2026」（宿主语法本次未核）。Build 第 4 步要求给「每个读别的文件名的智能体」各写一份，「always
including the one you are running in」（`SKILL.md:69`）；Restructure 里已有的 `CLAUDE.md` / `GEMINI.md` 在内容找到家之后
降为一行指针（`:80`）。这是入口约定里唯一有脚本支撑的一块：`links.py` 专有一条正则核 `@xxx.md` 指针行能否解析
（`scripts/links.py:39`、`:127-129`）。

### 3.4 (d) `references/` 与 `assets/templates/` 的组织与路由

README 的分工（`README.md:43-46`）：`SKILL.md`「Load it first; it routes to the rest」；`references/`「the detail, read only
when a step needs it」；`assets/templates/`「blank starters a workspace copies」。

**参考文档按条件路由**，每份在 SKILL 的 References 节各有一句「何时读」（`SKILL.md:117-120`）：

- `core.md`：「Read when writing contracts or when a structural call is contested」。
- `forms.md`：「Read at step 2 of Build or Restructure」。
- `system-map.md`：「Read when that form is chosen」。
- `bundle-from-sources.md`：「Read when that variant is chosen」。

反向也写：每份参考文档首段自述触发条件并声明不复述（`references/core.md:3`「Read this when writing contracts, arguing a
structural call, or checking a workspace against the method」；`references/system-map.md:5`「Do not restate the invariants or the
other forms」）。参考文档之间互相指路（`references/forms.md:84`、`:110`、`:120`）。

**模板按「用到时复制」路由**：References 节按表单列全 14 份（`SKILL.md:121`，与 `assets/templates/` 实物逐一对得上）；
具体到步骤则点名源路径，如入口文件「from `assets/templates/entry.md`」（`SKILL.md:69`）、知识包第 1 切片逐件列出
「copy `assets/templates/bundle-schema.md` to `_meta/schema.md`」（`references/bundle-from-sources.md:53`）。模板里也回指脚本
（`assets/templates/entry.md:12`；`assets/templates/bundle-schema.md:22`、`:26`；`assets/templates/keep-out.txt:3-4`）。

**缺口**：`forms.md` 声称在 Restructure 第 2 步读，但那一步正文没有指针（§1 第 12 行）——路由句只住在 References 节，
没有落到处。

### 3.5 (e) 脚本：链接与输入路径检查、引文回源核对（只读源码，未运行）

**`scripts/links.py`（164 行）**

- **输入**：根目录下所有 `.md`（默认根 = 放 `_tools/` 的上一级，`:93`），排除点目录与 `node_modules` / `_archive` /
  `_templates` / `raw` 及 `--skip` 指定目录（`:34`、`:95-96`）。查四类目标：Markdown 链接；前言区 `consumes:` / `produces:`
  里的 `.md` 路径（`:38`、`:116-118`）；整行 `@xxx.md` 指针（`:39`、`:127-129`）；Inputs 标题下列表项里的反引号路径（`:132-141`）。
- **判定**：目标相对当前文件解析，不存在即断（`:104-106`）。不查：网址、`#锚`、`{占位符}`（`:101-102`）、wikilink（`:12`）、
  围栏代码块（`:65-74`）。Inputs 项分两档——行内含「reference」的必须文件已存在，其余只要文件在或父目录在即过，
  理由是本轮产出可能还没生成（`:133`、`:139-141`）。
- **输出**：逐行 `相对路径: 目标`，再一行合计「N files, N links and inputs checked, N broken」，有断链退出码 1（`:157-160`）。
  `--graph FILE` 另写图数据（根、节点、边，`:145-155`）。

**`scripts/quotes.py`（235 行）**

- **输入**：`sources/raw/` 下的原文（`:78-79`），别名表 `_meta/sources.txt`（`:80-88`），禁用词表 `_meta/keep-out.txt`
  （`:158-161`）；被检笔记 = 根下所有 `.md`，跳过 `raw` / `_meta` / `_tools` / `_templates` / `.git`（`:32`、`:182`），
  其中索引、日志、入口、契约类文件名不做引文核对（`:33`、`:189-190`）。引文格式 `"逐字行" (来源键 定位)`
  （`:9-13`、`:35`）。
- **判定**：原文分三种——带时间戳的转写、带页码的文档、其它（`:94-111`）。转写与文档的引文必须带对应定位，否则错
  （`:124-127`、`:134-136`）；逐片按顺序在定位附近找，转写允许偏出一段（`:140`），只偏一段只警告（`:144-146`）；
  省略号切出的片段不足两词算错（`:117-119`）；**切掉的间隙里有否定词算错**（`:209-213`）；「In their words」标题下每个
  列表项必须带引注（`:164-173`）；八词以上引文无引注只警告（`:214-216`）；禁用词出现在 `sources/raw/` 与 `_meta/` 之外
  任何文件（含前言区）算错（`:187-188`）。
- **输出**：合计行、`--show-cuts` 列出每处截断丢掉什么、警告段、问题段，有问题退出码 1，否则一行
  「ok: every quote matches its source」（`:218-231`）。
- **自认边界**（`references/bundle-from-sources.md:69`）：「A script can prove a quote is in the source. It cannot prove a
  paraphrase is fair」。

**另两个脚本**：`scripts/index.py` 按 frontmatter 给文件夹生成 `_index.md`，一行一条「标题 / 描述 / 状态」（`:58-72`）；
`scripts/viz.py` 只画图不检查。四个脚本全部只用标准库，仓内零测试文件。

### 3.6 (f) Restructure 五分类与「迁移图先批后迁」

**五分类**（第 3 步，`SKILL.md:79-84`）：

| 角色 | 定义原文 | 去向 |
|---|---|---|
| Catalog | identity and routing | 成为或汇入 `AGENTS.md` 与索引；已有的 `CLAUDE.md` 等在家安顿后降为指针 |
| Contract | how a step works | 成为 `CONTEXT.md` |
| Factory | stable reference | 进 `_shared/` |
| Product | run-specific artifacts | 进某阶段的 `output/` 或记录文件夹 |
| Dead | stale, duplicated, or superseded | 提议进 `_archive/`，绝不删除；且须等第 4 步确认无人依赖 |

**七步**（`SKILL.md:75-92`）：① 盘点不动手，「Never delete or move in this pass」（`:75`）；② 找出隐藏的表单，「extract it,
don't replace it」（`:77`）；③ 五分类；④ **先找引用者**——工作区内的链接、`../` 兄弟路径、符号链接，以及工作区之外的消费方；
「Apparent disuse is not proof」，有活的引用者的文件要么留着，要么同一改动里把引用全改掉（`:86`）；⑤ **先批后迁**——
「Present the target tree and a migration map (old path, new path, role, referrers found). Get approval against step 4's
findings」（`:88`）；⑥ 迁移：先确认有版本管理或备份，复制 → 核对（文件数与内容哈希）→ 再删原件并留链接，顺手做去重；
改名前先查大小写折叠碰撞（`:90`）；⑦ 走查（`:92`）。系统图的第 0 切片沿用同一套五分类（`references/system-map.md:55`）。

外部消费方它自己承认看不见：「Nothing in the tree names the outside consumers, so ask the owner」（`SKILL.md:86`）。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **「冷读定向」读数**：走查第 1、4 问的问题形态 | `SKILL.md:98`、`:101`；`references/system-map.md:108` | 不新建考场、不改工具。在 R6 式真实任务的记账里加一列人记「开工前读取序列 + 首条 atlas 命令所在回合」；取数可用 `scripts/text_surface_usage.py --transcripts` 已有的读取次数与首读回合列（`scripts/text_surface_usage.py:239-240`、`:310-311`）。冷度保障用 Atlas 自己的口径：考生 = 全新上下文子代理（`research/2026-11-21-ablation-outcome-campaign-runbook.md:97`），不照搬「as an agent with no memory」。样本口径沿 R6 的 n≥3（仓外 `atlas-playground/EXPERIMENTS.md:195`） | 不属两条车道的 `research/` 实验记录 + 一列；零代码、零门、不触及 `skills/` | 观察（无病案） |
| B | **引文核对四条人工规则** | `scripts/quotes.py:134-147`、`:209-213`、`:214-216`；`references/bundle-from-sources.md:69` | 措辞级，落周扫取证纪律：① 引文带 `file:line`，无定位按未核处理；② 省略号截断不得吞掉否定词与限定词；③ 长引文无出处即降为转述；④ 脚本只能证「逐字在源」，证不了「转述公允」，后半句永远人工兜底。落点 `duty-review/TRENDING-WEEKLY-PROMPT.md` 不在周扫批可写面，须维护者授权（先例 `duty-review/QUEUE.md:21`） | 【快车道：duty-review/proposals 提示面】；四条，零代码 | 可抄（措辞级），待授权 |
| C | **「过期可申报、错报不可」** | `references/system-map.md:72`、`:122`；`assets/templates/claim.md:8-10` | 并注到观察行「自维护事实的时效锚」（`duty-review/QUEUE.md:22`）作外部同向 +1。字段形态候选 = 前言区状态值 `verified` / `stale` / `stub`（`assets/templates/object.md:4-5`）；它与该行「不新造字段」约束的关系请维护者判 | 并注一行，零改动 | 并注，不升（该行 G1 判据不变） |
| D | **两条立场句**（弹药，无动作） | `SKILL.md:107`（改结构不加解释）；`references/core.md:63`（目录文件不藏书） | Atlas 已有同向实证：四次拦停全按门自带信息改正、未读契约全文（仓外 `atlas-playground/EXPERIMENTS.md:183-185`）；文档口径「入口是路由」（`docs/concepts/architecture.md:95`）。病案 B 复核时可引「入口文件不装内容」这面镜子 | 无改动 | 外部同向 |
| E | **别名入口一行指针**（信号） | `references/core.md:54`；`scripts/links.py:39`、`:127-129` | 呈维护者核一件事：读 `CLAUDE.md` 等别的入口文件名的宿主，现在靠 skill 目录拿到 Atlas（`skills/atlas-onegate/SKILL.md:17-19`），指针块不随入口加载；是否值得让 `install.py` 生成一行指针文件。宿主语法与现况无病案，本备忘只报信号 | 若做 = 慢车道（`install.py` + 自检 + 测试）；现零改动 | 观察（无病案，宿主行为未核） |
| F | **Atlas 自家缺口的提醒**（非 ICM 机制增量） | `SKILL.md:103`（清单里一条配一个脚本） | 锚存活性门的扫描源只到 `docs/map`，`proposals/` 与 `research/` 的 `path:line` 锚无机器核对（§2.2 末行）。最轻形态 = 周扫备忘提交双评前，对备忘里 Atlas 侧的锚自查一次；`tests/test_map_anchors.py:124` 的 `check_anchor` 已有逐字逻辑，但目标值域只有 Atlas 自有路径（`:41-46`），外部仓路径天然不判。是否封成命令由维护者定 | 自查 = 一条纪律，零代码；封命令 = 慢车道 | 观察信号，并注「自维护事实的时效锚」行候选 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| 编号文件夹承载流程顺序 | Atlas 的顺序由命令与门承载（`patches/project-wiring/agent-pointer.md:15-18`）；布局里的 `<NN-slug>` 只是身份标签（`shared/layout.md:60`）；ICM 无停步机器，且自认重编号须改下游路径（`assets/templates/stage-CONTEXT.md:6`） |
| `CONTEXT.md` 契约 + `check.md` 判定文件 | Atlas 已有更严等价物：receipt 三态全机读（`proposals/RFC-20261209-03:67`）、indeterminate 不进分母（`:37`）、SKIP 不是 ok（`skills/atlas-ablate/SKILL.md:49-51`）。`check.md` 只有两值；且人检不留文件（`SKILL.md:22`），完成判据却是「产物在 + 任何 `check.md` 说 pass」（`assets/templates/CONTEXT.md:16`）⇒ 人检阶段里「产物已写、人还没看」与「人已看过」盘面不可区分（读文推断） |
| 四个脚本本体 | 零测试；`links.py` 无行号与符号对账、无变异钉，弱于锚存活性门（`tests/test_map_anchors.py:8-24`）；`quotes.py` 对非拉丁文字的推断空过与禁用词边界失效（§1 第 7、8 行）；`viz.py` 运行时加载外部资源（`scripts/viz.py:143-144`） |
| Restructure 五分类与迁移图 | Atlas 的双证据 + 删前三问 + 维护者拍板已是更严形态（`skills/atlas-ablate/SKILL.md:134-149`、`:158-166`、`:39`）；ICM 的外部消费方靠问 owner（`SKILL.md:86`）。五分类与 P1 三分类同域不同轴，P2 / P3 未实施时没有消费面（`proposals/RFC-20261204-01:128`） |
| 单步约 8,000 token 预算 | 自报数字、无测量工具（§1 第 10 行）；Atlas 预算钉用字符（`research/2026-12-04-onegate-skill-eval.md:30`）。派工单内联无上限是 Atlas 自己的盲区（`_support/workflow_dispatch.py:83-87`；`duty-review/QUEUE.md:19`），ICM 对它只贡献一句同向提醒，可并注该行 |
| 大小写折叠碰撞检查 | Atlas 已有两处窄域实现：claim 键归一（`scripts/write_claim.py:60-66`）、缺陷账本文件名（`validators/validate_bug_ledger.py:92-95`）；装配写入面无，但无病案，不预立 |
| Build 五问 | Atlas 一次对齐门「单轮 ≤2 问」其余转假设清单（`skills/atlas-onegate/SKILL.md:40`、`:45-46`），更省打断 |
| 五种表单本体（系统图 / 上下文图 / 知识包） | 与 Atlas 的应然资产账本是两套账本，引入即双账本漂移（`proposals/ANALYSIS-20261129-03:55` 同口径） |
| 「小模型当检查员」 | 撞「不建分类器（RFC-20261101-04 永不做 LLM 分类）」（`skills/atlas-ablate/SKILL.md:257`）；Atlas 的判分面是机器主判 |
| 第三方工具 graphify | 未读、许可未知（`references/system-map.md:57`） |

## 6. ⑤ RFC 起案建议

**不立 RFC。** 判定口径 = 立项门槛是 Atlas 仓内有真实病案；逐面对照（§2.2）的结论：

- ICM 的机制面在 Atlas 全部有等价物，且顺序、检查、迁移三面 Atlas 更严；
- 在案的两个病案（§2.3 的 A、B）各只有一批，够不上 G1（`skills/atlas-ablate/SKILL.md:241`）；ICM 的件也治不了病案 A；
- 唯一没有对应物的是「定向」这道题，而它在 Atlas 没有病案——R6 的直接读数反而是入口文件开工前被全文读
  （仓外 `atlas-playground/EXPERIMENTS.md:161`）。

**观察行回写建议**（对应观察行按标题定位，由主会话落，本备忘不改该文件）：

1. 追加「深度分析已做」指针到本备忘。
2. 升室动作里的「定位 / 行动 / 报告状态」三件，建议对齐实物：通用走查没有「行动」判据（§1 第 3 行）。
3. 行内「与 Day-0 引导验收面的对照待深读」已答：Day-0 验收是 6 个确定性测试 + 变异钉 + Tier A
   （`tests/test_day0_ux.py:38-180`；`proposals/RFC-20261207-01:78-82`），没有冷读行为面；观察行的升室判据
   （Day-0 引导验收或 onegate eval 出现冷启动定位失败实例）方向成立。
4. 抄件 A / B / C / E / F 均不触及 `skills/` 文本，比行内拟走的【快车道：skills/提示面】更轻，不需要 Tier A 绿灯
   （`proposals/RFC-20261209-03:78`、`research/2026-12-04-onegate-skill-eval.md:21-22`）。

**前置问题清单**（呈维护者）：

- 抄件 A 的读数记在 R6（文本面打开率）还是对抗档记录表，两边口径不同（R6 是人记转录，对抗档有表形，
  `research/2026-11-21-ablation-outcome-campaign-runbook.md:88-89`）；
- 抄件 B 须经越面授权才能落周扫提示（先例 `duty-review/QUEUE.md:21`）；
- 抄件 C 的前言区状态值形态是否算「新造字段」（`duty-review/QUEUE.md:22` 写明不新造字段）；
- 病案 A 一批三处锚错是否计入「自维护事实的时效锚」行的升室判据（该行写的是「≥3 条真实任务实例（旧数字导致判断
  翻转 / 返工）」，`duty-review/QUEUE.md:22`；三处均在评审内改正，未致判断翻转）——报信号，不代判；
- 抄件 E 的宿主现况（读别的入口文件名的宿主能否拿到指针块）本备忘未核，只有检索面内的零命中。

**不做的替代方案**：只留本备忘、不记任何读数。代价是「定向」继续没有读数，但现状也没有病案指向它。

## 7. 评审记录

**未双评（如实标注，不冒充已评审）。** 2026-12-12 本会话派 tech-proposal-reviewer 子代理做对抗评审失败：服务端报「Start Plan 余额不足，请切换模型或订阅 Coding Plan」。本备忘只经主会话锚点抽查，核过这些点且均与实物一致：外部 `SKILL.md:96-107`（走查 8 问，「Walk it cold, as an agent with no memory」，但无一条考「动手做」）；仓内 `tests/test_map_anchors.py:210-215`（`collect_docs` 只扫 `docs/map/*.md` 与 atlas-map.html）、`install.py:948-956`（装配自检只核 AGENTS.md 的 `<!-- ATLAS:START -->` 段，对 CLAUDE.md / GEMINI.md 零命中）、`_support/workflow_dispatch.py:83-87`（派工单整篇内联 prd.md，无长度上限）。

**留待补评的修订面**：① 核 §4 抄件 B 的四条引文规则落到 `duty-review/TRENDING-WEEKLY-PROMPT.md` 是否属越面（本次只报信号、未改）；② 核 §2.2 「入口文件」一行的「别名入口未见」是否应升为真实病案（现按无病案处理）；③ 核 §2.3 病案 A 的三处锚错是否计入「自维护事实的时效锚」行升室判据（该行要求导致判断翻转 / 返工，本次三处均在评审内改正）。后续任意新会话可贴「补评 ANALYSIS-20261212-02」按上述修订面做一轮独立只读评审，评审结论追加到本节。
