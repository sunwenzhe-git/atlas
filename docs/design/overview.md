---
title: 全流程设计总览
description: Atlas 覆盖「立项 → 需求 → 应然资产 → 实现 → 验收 → 收口」的全流程工作流设计总览：三大基础设施、两层正交模型、三环 + apply 闭环，以及贯穿全程的门与机器校验。
---

# 全流程设计总览

> Atlas 是覆盖 **「立项 → 需求 → 应然资产 → 实现 → 验收 → 收口」** 的全流程 AI 编程工作流。它全部活在业务 Git 仓库内、跨项目分发、机器可校验。
>
> 本页是设计的**总纲**：讲清工作流怎么开始、稳态循环长什么样、门位在哪、各环如何分工。三环与 `apply` 的细节见文末导航。

---

## 一、三大基础设施鼎立

Atlas 自带执行层，并在测试引擎之上把它们编织成一条可对账的流水线：

1. **执行层（Atlas 内置）**：`atlas workflow` 承担需求级任务生命周期——`plan` / `dispatch` / `verify` / `finish`、最小上下文注入与 `.atlas/tasks` 台账持久化；步骤由任务卡与派工单生成，不再依赖宿主模板补丁。
2. **Playwright（验收基础设施）**：承担真实靶场的交互验证与端到端回归。浏览器轨已**单轨定型为 Node-Playwright**（`@playwright/test`），`python-playwright` 整体退役；非浏览器 / 外部靶场走 `e2e.runner: external | hybrid` 的外部执行器通道（归一为 `e2e-external-report` v2）。
3. **轻量语义透镜（全局 + 域级 FRAS）**：读两级 `cognition.fras` 业务说明做反向 1-hop 反查，为影响面提供 advisory 候选（`impact_report`；未维护透镜行 ⇒ `not_ready`，退化需求卡声明集）与结构召回；透镜行由采纳仓维护，atlas 只读不产。事实抽取与域聚类**均不走图谱**（域 = 多信号投票，`rings/structure/reference.md` §2.1）——外部 AST 图谱已 D202 退役；impact 对账照常承担。

> 三者在仓库里的落点：任务账本 `.atlas/tasks/`、验收产物 `<资产根>/e2e/`（默认 `product/e2e/`）、结构事实 `.atlas/spec/structure/`。

---

## 二、两层正交：项目级平面与需求级平面

Atlas 的核心结构是**两层正交**（也常被称作**双线束模型**：Agent Harness 与 Project Harness）——两层的职责互不嵌套：

| 平面 | 回答什么 | 内容物 | 归属 |
|---|---|---|---|
| **项目级平面** | 这个产品**是什么**、**长什么样**、**怎么算做对了** | 结构事实 / 项目级产品事实/ E2E 用例与索引 | Atlas |
| **需求级平面** | **这一次**改什么、怎么改、改完怎么验收 | 需求卡（任务卡）、业务代码实现 | `atlas workflow` |

- **项目级**跨需求持久存在，是机器硬门禁的宿主，只定应然、不写业务实现；
- **需求级**随任务归档、上下文重置，只对当前这次修改负责；
- 两层之间由 **`apply` 单向衔接**：需求先落进项目级应然，再进实现（前置而非后补）。

> 想深入理解这套 Harness 概念，见 [双线束模型：Agent Harness 与 Project Harness](/concepts/architecture)。

---

## 三、四个起点：应然资产怎么开起来

入口取决于项目现状，但**都要先跑一次 `atlas init`**（等价于 `install.sh` 装配）。装配的内容在所有项目里完全一致：

- **atlas 包本体 → 项目的 `.atlas/`**：全套契约（每个环的 `reference.md`）、模板、校验脚本、适配器（含语义透镜辅助层 `_graph.py`）、影响面报告器 `impact_report.py`、`_support/` 内核整包复制。这是日后所有规则与机器校验的**唯一正本**，文档都指回这里，不存第二份。装配完成生成 `.atlas/VERSION` 装配版本戳与 `.atlas/MANIFEST.json` 逐文件基线（配对校验）。
- **skill 副本 → 平台 skill 目录**：把 `skills/atlas-*` 整目录副本装到探测到的平台目录（`.agents/skills/` / `.claude/skills/` / `.codex/skills/`）——三环 `atlas-structure` / `atlas-facts` / `atlas-e2e`，外加 `atlas-apply` / `atlas-change` / `atlas-design-review` / `atlas-grill` / `atlas-issue-fix` / `atlas-onegate` / `atlas-ablate`；`SKILL.md` 为自包含正本（非瘦桩），随 `atlas update` 整体刷新。
- **执行层骨架 → `.atlas/tasks` / `.atlas/spec`**：`plan` 建卡、`dispatch` 出派工单，结构事实与 testid 薄桩分别落 `.atlas/spec/structure` 与 `.atlas/spec/conventions`；步骤由执行层生成，不再向宿主模板打补丁。
- **项目接线**：`AGENTS.md` 指针段 + extractor 测试配置 + `.gitignore` + pi 宿主扩展（`patches/project-wiring/`，幂等）。agent 一进场就知道 atlas 在哪、入口是什么、撞到规则不合业务往哪上报。

装完后**唯一要人做的**：填 `<资产根>/stack-profile.yaml`（默认 `product/stack-profile.yaml`）——它是 Atlas 认识这个项目的唯一入口档案，核心只读它，契约与模板里都不写死任何具体框架名。

| 项目形态 | 起点 | 启动顺序 |
|---|---|---|
| **全新（绿地）** | `apply all`（幂等、断点续跑） | stack-profile + 约定类结构 →产品事实骨架 → 空索引 + 页面表 → 开始接需求（事实类随代码由适配器补齐） |
| **重构 / 存量** | `apply adopt` 开户 | 盘点当前实现（`landing`）和只作参考的旧实现（如有，标 `legacy`）→ 建立最小产品事实集 → **不预设 E2E**，按需求增量补充用例 |
| **纯存量自描述** | `apply adopt` 开户 | 结构事实 +产品事实（当前功能条目，开户最小集）→ 同样不预设 E2E → 开始接需求 |
| **已接入项目的日常** | 无独立入口 | 就是下面这条稳态循环 |

---

## 四、稳态循环：一条需求的一生

每提一条需求走一遍；上面四种起点开好户后，最终都汇合到这条循环：

```text
`atlas workflow requirement` 在 product/requirements/<slug>/ 建立初始需求
   ↓ 已有需求的变更和缺陷分别记录在该目录的 changes/ 和 bugs/ 下
   ↓ 确认需求后，`atlas workflow plan --unit <任务ID> --requirement <落点>` 建任务卡
   ↓
① 实现前：Agent 用 `atlas-apply <需求ID>` 技能编译项目级资产（任务卡与派工单不内嵌该指令）
   ↓   三问门分流：有一条「是」⇒ 拉起对应环；全否 ⇒ 走纯加法旁路，直接到 ②
   ↓   影响面识别（agent 语义判断 + 两级 FRAS 反向 1-hop 候选；生成 impact.json 作为预测基准）
   ↓   按需增量：产品事实章节 → E2E 用例分片与索引（新用例先标 red）
   ↓   机器校验全跑（validate_facts / validate_testids / validate_e2e_index）
   ↓   报告 → .atlas/tasks/<需求ID>/atlas-apply.md
   ↓   任一环失败 / 影响面定不下来 ⇒ 停在 todo（未开工态），不得进入实现
   ↓
② 执行层实现（按 `atlas workflow dispatch` 派工单；写码动作由宿主 agent 执行，Atlas 不产需要创造判断的业务实现；实现期机器面三分见 `global-rules.md` §18〔D210〕：内容面契约 + check 行为者 / 过程门 / lint 归项目）
   ↓   需求变更/缺陷：`workflow verify` 在评审前自动回推产品事实/AC/E2E/spec、写 `record.json` 并暂存 exact 产物
   ↓
③ 收口：实例 ⑤ 实现代码审查（统一封存 `review.json.change_backflow`）→ E2E red → green → 验收走查门；finish 自动补跑后必须 reverify
   → 运行态报错现场留底与结构化证据链快照
   → 收口 impact 预测对账（对账 impact.json vs 实际 git diff）
   → 显式回写 current/ 结构事实（`refresh_structure.py --chain`）
   → Harness 自省复盘记录
   → `atlas workflow finish` 收口
   ↓
（反向发现上游资产有缺口 ⇒ 已裁决条目攒批，backfill ≤10 条/批灌回，下游重跑重审）
```

**几种旁路**（都是合法路径，不是绕过）：

- **纯加法**：有需求但三问全否 ⇒ 不拉任何环，报告写明「本需求判定：纯加法 / 不启用三环」+ 依据，直接进实现。
- **只改应然资产**：没有需求、评审期修订产品事实/ 用例 ⇒ 不建需求卡、不建任务，按 `facts → e2e` 跑受影响集合，清单落 `product/reviews/<日期>-<主题>/`。
- **存量开户**：见上一节，只登记基线、不全量重述。

---

## 五、三环一览

| 环 | 一句话职责 | 驱动方式 | 基础设施依托 |
|---|---|---|---|
| **structure 事实抽取环** | 读代码产出**实然**结构事实（路由 / 接口 / 模型），落 `.atlas/spec/structure/`；提议候选域 | 适配器抽取（regex 单轨）+ 基线新鲜度（收口显式刷新） | 适配器 + 语义透镜（FRAS，可选） |
| **facts 产品环** | **应然**业务叙事与验收基准（全局 + 域级）；定稿域边界；AC 用 GWT 三列形态 | Agent 撰写 + 走查单确认门 | 结构事实（`paths:` 索引） |
| **e2e 验收环** | 页面分片用例先行；唯一总索引；testid 锚点先行；真实靶场回归 | 生成器派生脚本 + 控制台走查 | **Node-Playwright**（浏览器轨）+ `external`/`hybrid` 外部执行器 |

三环之上，`apply` 是**唯一的跨环编排件**：把一条需求精确、可重放、带门禁地编译并灌入项目级资产。此外还有 `<资产根>/adr/`（默认 `product/adr/`）承载**架构决策记录**（编号化、由 Agent 自动撰写），把「为什么这么架构」沉淀为可追溯资产。

---

## 六、门与机器校验

全流程门位：`structure`（实然事实）→ `prd`（应然叙事）→ **走查单确认门** → `e2e`（用例先行）→ 实现 → **实例 ⑤ 实现代码审查 + 验收走查门** → **impact 对账门** → 收口。产品事实与实现之间**有门无环**（不加新环、不恢复原型）。

| 门 | 判据 |
|---|---|
| 三问门（需求级） | ① 是否改动既有能力 ② 是否需要人确认应然 UI / 流程 ③ 是否需要可重复验收——定「这一条需求拉起哪些环」；三问全否 ⇒ 只走 structure + 执行层 |
| 环间审查门（硬） | E2E 用例产出后、生成脚本前跑独立审查；有 `Critical` ⇒ 生成器**拒绝写盘** |
| 走查单确认门（硬，人侧） | 改变应然 UI 的需求：域级产品事实末节「用户旅程走查」获用户确认后才进 e2e 环 |
| 完成门（硬 + 显式例外） | 需求相关用例必须在真实应用上全 `green` 且实例 ⑤ 审查无 `Critical`；做不到的标 `blocked` + 原因与去向 |
| 验收走查门（硬，人侧） | E2E 全 green 后、域收口前：用户在评审控制台逐用例执行 + review；不符 ⇒ 登记差异不收口；**不阻塞后续域开发** |
| 装配版本门（硬，机器侧） | `.atlas/VERSION` 内容摘要比对源包；源包变动未重新装配 ⇒ 响亮 WARN |
| impact 对账门（硬/机器侧） | 收口实际 `git diff` 与 `impact.json` 预测触达集双向对账，差集逐文件指名 |
| 用户确认门 | 覆盖既有产物 / 改 `stack-profile` / 改 `AGENTS.md` 指针或装配接线 / 改通用模板与校验脚本 ⇒ 先取确认 |

**机器侧校验器（代表性清单）**：`validate_structure` / `validate_stack_profile` / `validate_facts` / `validate_testids` / `validate_e2e_index` / `validate_backend_abi_v2` / `validate_adr`，外加对账器 `impact_reconcile.py`、版本核验 `pkg_digest.py`、门总览 `atlas_check.py`。

门的**唯一总账**是 `.atlas/shared/gates.md`（含对账平面 / 显式盲区 / 验证预算 / 假绿测试取证等级）——**不在表 = 不存在**；人侧收口步骤 = `.atlas/shared/closeout.md`。运行 `atlas check` 会聚合执行全部登记校验器，逐门一行输出 `ok | FAIL | WARN | SKIP | N/A`，其中 **`SKIP` 是「未就绪」，不是通过**。

---

## 七、手动与自动的分工

人手按键的只有三处：**装包（`atlas init`）、开户（`adopt` / `all`）、backfill 攒批执行**。

日常循环里：`apply` 由 Agent 按任务卡调用 `atlas-apply` 技能（不内嵌于任务卡与派工单），校验器全自动；只有**确认门**（覆盖产物 / 删页 / 改 `stack-profile.yaml`）必须停下来等人。

> 上手指引见 [快速开始](/guide/quick-start)，门禁机制细节见 [门禁系统](/gates/iron-gates)。

---

## 设计文档导航

- [结构环设计](/design/structure-ring)：结构事实、适配器抽取、语义透镜影响面基准（D202）、基线新鲜度、多信号投票候选域
- [产品（产品事实）环设计](/design/facts-ring)：应然两级、AC 契约、走查单确认门
- [E2E 环设计](/design/e2e-ring)：用例分片、总索引、testid 规范与双向校验、状态机与完成门
- [跨项目分发设计](/design/distribution)：包结构、stack-profile、适配器、平台装配、install
