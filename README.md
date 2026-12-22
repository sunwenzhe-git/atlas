# Atlas — 践行 Project Harness 的全流程 AI 编程工作流

<p align="left">
  <img src="https://img.shields.io/badge/version-0.6.0--beta.4-blue.svg" alt="Version" />
  <img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License" />
  <img src="https://img.shields.io/badge/tests-passing-success.svg" alt="Tests" />
  <a href="https://sunwenzhe-git.github.io/atlas/"><img src="https://img.shields.io/badge/docs-VitePress-green.svg" alt="Docs" /></a>
</p>

> 📖 **官方文档与官网**：[https://sunwenzhe-git.github.io/atlas/](https://sunwenzhe-git.github.io/atlas/) · [Project Harness 概念定义](https://sunwenzhe-git.github.io/atlas/concepts/project-harness) · [English](README.en.md)

> **Coding Agent 有 Agent Harness，而项目全生命周期更需要 Project Harness。**  
> 
> **Project Harness（项目级工程线束）是 Atlas 系统定义并工程化为可执行门禁的核心概念。**  
> 在现代 AI 编程中，外部 Agent Harness 关注的是工人（模型）在单次任务中如何调用工具与调用经验；但复杂的真实软件工程，更需要在代码库内部建立一套守护全生命周期的工程线束 —— 即 **Project Harness**。  
> Atlas 为你的项目提供这套线束：先把应然规则记下来、机器严格对账、人机协同终验。

---

## 目录

- [一、为什么需要 Project Harness？（破局 Vibe Coding）](#一为什么需要-project-harness破局-vibe-coding)
  - [1. 行业现实：写得越快，烂尾越彻底（NBER 弱环节假说）](#1-行业现实写得越快烂尾越彻底nber-弱环节假说)
  - [2. 经典体系结构 🆚 AI 时代体系结构映射](#2-经典体系结构--ai-时代体系结构映射)
  - [3. 为什么说 Project Harness 是 AI 时代的 Spring Boot？](#3-为什么说-project-harness-是-ai-时代的-spring-boot)
  - [4. 工人手记 🆚 监理蓝图：为什么有了 Agent 记忆仍需 Project Harness？](#4-工人手记--监理蓝图为什么有了-agent-记忆仍需-project-harness)
- [二、核心架构：两层正交治理体系与三环闭环](#二核心架构两层正交治理体系与三环闭环)
  - [1. 两层正交模型（项目级平面 🆚 需求级平面）](#1-两层正交模型项目级平面--需求级平面)
  - [2. 核心武器库：三环资产体系（Rings）](#2-核心武器库三环资产体系rings)
  - [3. 唯一单向编排件（atlas-apply 会话技能）](#3-唯一单向编排件atlas-apply-会话技能)
- [三、快速开始（Quick Start）](#三快速开始quick-start)
  - [1. 依赖准备](#1-依赖准备)
  - [2. 全局安装 CLI 与项目初始化](#2-全局安装-cli-与项目初始化)
  - [3. 核对技术栈画像 (`stack-profile.yaml`)](#3-核对技术栈画像-stack-profileyaml)
  - [4. 怎么快速使用？（大白话为主，确定性入口兜底）](#4-怎么快速使用大白话为主确定性入口兜底)
- [四、创新设计：E2E 用例评审控制台（人机协同终验）](#四创新设计e2e-用例评审控制台人机协同终验)
- [五、技术纵深：语义透镜（FRAS）—— 仓内语义行替代外部图谱](#五技术纵深语义透镜fras仓内语义行替代外部图谱)
- [六、变异证明（Mutation Proving）](#六变异证明mutation-proving)
- [七、断言规范：抗伪造、累加链与 testid 薄桩](#七断言规范抗伪造累加链与-testid-薄桩)
- [八、门禁系统（Gates）](#八门禁系统gates)
- [九、自带技能生态（Built-in Skills & Agents）](#九自带技能生态built-in-skills--agents)
- [十、贡献与流水线协同（RFC 机制）](#十贡献与流水线协同rfc-机制)
- [十一、社区交流（钉钉群）](#十一社区交流钉钉群)
- [十二、开源协议（License）](#十二开源协议license)
- [十三、出处与署名（Attribution）](#十三出处与署名attribution)

---

## 一、为什么需要 Project Harness？（破局 Vibe Coding）

在纯粹依赖 Agent 自由发挥的 AI 辅助编程（Vibe Coding）中，开发者普遍会遇到难以逾越的工程瓶颈：

1. **上下文截断导致历史失忆**：长周期会话一旦被总结压缩，模型会遗忘上一轮方案为什么这么选，甚至反复推翻既有架构；
2. **“伪完成”幻觉（False Pass）**：模型宣称“功能已全部实现”，实际上只写了前端表单，未落持久化存储；或者仅凭 Toast 弹窗自证成功；
3. **单源事实坍塌**：接口契约、代码实现、测试用例散落在不同角落，修好 A 坏了 B，代码越写越腐败；
4. **形式主义审查**：让生成代码的同一个 Agent 自己审查代码，审查结果永远是”毫无问题”。

### 1. 行业现实：写得越快，烂尾越彻底（NBER 弱环节假说）

**这不是个别人的体感，而是有数据佐证的行业规律。**  
NBER（美国国家经济研究局）2026 年工作论文 35275 追踪了超过 50 万名 GitHub 开发者：自主编码 Agent 把代码提交量推高了约 240%，项目数只涨约 80%，真正发布出去的软件只涨约 30%。

论文把这种现象命名为**「弱环节假说」**——上游代码写得再快，只要卡在评审、集成、发布这些下游环节，多写的代码就变不成交付。模型只加速了「写」，加速不了「判断」——边界怎么定、改动波及谁、验收怎么算对，这些下游判断环节正是 Atlas 用应然资产与机器门禁接管的部分。

### 2. 经典体系结构 🆚 AI 时代体系结构映射

如果从计算机经典体系结构的演进视角来审视当前的 AI 编程生态，各层分工其实一目了然：

| 经典体系结构 | AI 编码时代映射 | 代表角色 / 组件 | 核心职责与分工 |
| :--- | :--- | :--- | :--- |
| **CPU / 算力核心** | **LLM（大语言模型）** | Claude 3.7 / GPT-5 / GLM-5 | 负责纯粹的逻辑推理与自回归计算（纯算力输入与输出） |
| **操作系统 / Runtime (OS)** | **Agent Harness** | Claude Code / Cursor / Pi Agent / OpenCode | **提供系统调用（Syscall）与运行环境**<br>• 文件读写、Bash 执行（工具调用）<br>• 内存与缓存管理（KV Cache 保温、上下文窗口截断）<br>• 多进程调度（Subagent 派生） |
| **工程框架 / 工业级脚手架** | **Project Harness** | **Atlas** | **定义项目物理秩序与全生命周期防线**<br>• 规范与应然资产基线（产品事实/ AC 账本）<br>• 语义透镜影响面反查（advisory 基准；需采纳仓维护业务说明）<br>• 机器物理阻断门禁（防止 AI 敷衍实现与伪造测试） |

### 3. 为什么说 Project Harness 是 AI 时代的 Spring Boot？

“脚手架”常被理解为 `npm create` 或 `vue-cli` 这种生成一次空目录就退场的工具。但 **Project Harness 不是一次性模板，它是像 Spring Boot 一样的全生命周期工程框架（Framework）**：

1. **从“散装手搓”走向“约定优于配置 (Convention over Configuration)”**：  
   在 Spring Boot 诞生前，Java 开发者各凭喜好手搓 XML、配置 Web 容器，团队项目极其混乱脆弱；现在的 AI 编程亦然，大家都在各自的 `.cursorrules` 和 Prompt 里给 AI 打零散补丁。**Atlas 则如同 Spring Boot，为 AI 编程立下了第一套工业级工程规范**：目录组织标准、单源事实资产、两层正交状态机，开箱即用。
2. **从“人肉盯防”走向“框架级拦截防呆 (Poka-Yoke)”**：  
   Spring Boot 依靠分层架构与拦截器（AOP）规范初级程序员的代码；而面对“极具创造力但极其热衷抄近道（写假测试、改宽断言、自报通过）”的 AI，**Atlas 的硬门禁（Iron Gates）、变异证明与 AST 静态审查充当了物理拦截器**。不满足规范的代码，在退出码层面直接阻断（FAIL=1），从机制上堵死漏洞。
3. **自带开箱即用的工程度量 (Actuator)**：  
   如同 Spring Boot Actuator 提供全套健康检查与审计端点，Atlas 提供了四态门禁报告、代码依赖拓扑与 E2E 慢动作可视化控制台，让整个代码库的真实功能健康度时刻机器可度量。

### 4. 工人手记 🆚 监理蓝图：为什么有了 Agent 记忆仍需 Project Harness？

* **Agent Harness 的记忆是“工人的经验手记（模糊且概率性）”**：  
  现代 Coding Agent 确实拥有记忆机制（如 auto-memory、向量检索或会话手记）。但这种记忆本质上是**自然语言的经验总结与概率召回** —— 它无法提供机器确定性。面对大型系统，模型依旧会遗忘边界、漏掉关联依赖、甚至产生假完成幻觉；
* **Project Harness 维护的是“工程蓝图与机器门禁（确定且可证伪）”**：  
  Atlas 系统定义并工程化为门禁的 Project Harness 不依赖模型的“记忆自觉”，而是将应然资产（产品事实验收准则、结构事实、E2E 验收用例）直接固化在代码仓库内，并用双向集合对账门给出硬性的 0/1 判定。**工人的个人手记再丰富，也绝不能替代工地的建筑蓝图与机器监理！**

---

## 二、核心架构：两层正交治理体系与三环闭环

在 AI 编程的实际落地中，Atlas 将整套软件工程纪律清晰划分为**两大正交平面**与**三环资产闭环**：

```
┌─────────────────────────────────────────────────────────────┐
│                 Atlas：全生命周期的 Project Harness            │
│                                                             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │   项目级平面（全局资产与秩序）                        │   │
│   │   结构基线 ──► 项目级产品事实(AC) ──► E2E 验收总索引与分片 │   │
│   └──────────────────────────┬──────────────────────────┘   │
│                              │  单向编排：atlas-apply (Skill) │
│                              ▼                              │
│   ┌─────────────────────────────────────────────────────┐   │
│   │   需求级平面（小需求任务执行，由内置的 atlas workflow 承担）    │   │
│   │   需求卡 (Task) ──► 业务代码编写 ──► 任务归档        │   │
│   └─────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────┘
                               │ 通过路径薄桩与指针段注入给外部 Agent
                               ▼
┌─────────────────────────────────────────────────────────────┐
│   外部 Coding Agent（如 Claude Code / Cursor / Codex 等）    │
│   提供 Agent Harness（模型上下文、工具调用、单次会话）         │
└─────────────────────────────────────────────────────────────┘
```

### 1. 两层正交模型（项目级平面 🆚 需求级平面）
1. **项目级（应然资产层）**：定义“这个系统是什么、长什么样、怎么算做对”。包含**结构事实**（适配器 AST / 正则抽取）、**项目级产品事实**（业务规则单源）、**E2E 验收用例**（真实靶场可证伪用例），以及跨需求生效的**架构决策记录**（`<资产根>/adr/NNNN-<slug>.md`，默认 `product/adr/...`）。
2. **需求级（小需求执行层）**：定义“这次改动改什么、怎么写代码”。由内置的 **`atlas workflow`** 执行层承担，Atlas 本身**不侵入业务代码实现**。
3. **`apply` 单向衔接**：需求在进入实现前，先由 Agent 唤起 `atlas-apply <需求ID>` 技能将需求增量合并入项目级应然资产，坚决杜绝“先写代码、事后补文档”的失控循环。
4. **执行层命令**：`atlas workflow requirement --slug <slug> --text <需求正文>`（建需求落点；或 `--from-file`）→ 置 `**状态**：已确认` → `atlas workflow plan --unit <ID> --requirement <需求落点> [--paths <glob...>]`（建卡；requirement 模式唯一入口；旧活跃无根卡 `atlas workflow migrate-legacy --unit <ID> --apply` 一次性迁移）→ `atlas workflow dispatch [--paths <file...>]`（出派工单 + 按 `paths:` 只注入命中的结构事实与约定规范）→ `atlas workflow verify --unit <ID>`（独立审查）→ `atlas workflow finish --unit <ID>`（收口）；`atlas workflow status` / `atlas workflow run` 负责查账与串联；中途范围变化时用只读的 `atlas workflow context --paths <file...>` 预览命中规范（不写盘、不改状态）。任务账本落 `.atlas/tasks/`；`plan --requirement <落点>` 为唯一模式（从 `requirements/<slug>/` 领取，卡持引用不复制正文；`--requirement` 必填，直填文本/文件退役）；`verify` 另带机制文档提示族（`mechanism-paths` 触及提示）与暂存区审查（`--staged`）。需求变更/缺陷由 verify 在独立评审前自动回推并暂存 exact 产物，finish 发现缺失/过期会自动补跑并强制重新评审；`review.json.change_backflow` 是统一封印锚。`atlas change show/list/link` 提供台账反查与提交后补链，`atlas bug` 保留缺陷兼容别名。

> 一个帮助理解这套循环的概念对照：项目级应然资产层扮演的是**仓库的吸引子**——动力学里指"系统被反复拉回的那个稳定结构"；落到这里，就是需求、AC、结构事实共同定义的"这个项目该收敛成什么样"，它不枚举每个正确实现，只钉住方向。需求级的 `plan → dispatch → verify → finish` 循环与门禁对账，则是把每一次 AI 生成**拉回吸引子的线束**：完成与否不由生成代码的那个上下文自证，而是回到仓库里机器核对"说好的"和"做出来的"是否对得上。先立住方向，核对才有意义——这正是 Atlas 把应然资产放在执行之前的架构理由。

### 2. 核心武器库：三环资产体系（Rings）

Atlas 的核心由 **三环（Rings）** 构筑成不可逾越的应然防线：

| 构件 | 角色 | 产物位置 | 核心机制 |
|---|---|---|---|
| **Ring 1: 结构基线** (`atlas-structure`) | **实然事实** | `.atlas/spec/structure/` | 适配器（AST / 正则）提取代码事实（路由、数据模型、API、测试现状）。事实区由机器刷新，语义区由规范治理，双份维护（`current` / `legacy`）。 |
| **Ring 2: 项目级产品事实** (`atlas-facts`) | **业务应然** | `<资产根>/facts/`（默认 `product/facts/`） | 业务叙事单一真相源（SSOT）。双向强制追踪链：`功能 ──► 业务规则 ──► 验收准则(AC) ──► E2E 用例`。不挂实现状态，保持应然纯粹性。 |
| **Ring 3: 验收用例** (`atlas-e2e`) | **验证应然** | `<资产根>/e2e/`（默认 `product/e2e/`） | 真实应用单段执行（Playwright）。总索引唯一入口，一例一片（页面分片），以 `data-testid` 为唯一硬锚，严禁将瞬时反馈（Toast）当终态。 |

> 原生结构适配器当前覆盖前端路由、Python/TS 模型与 API、测试清单，并已支持 Java Spring API、JPA 模型与 JUnit / Maven-Gradle 测试清单（单 app 多模块可用 `test_dir: .`）；多 backend app 已支持统一 `test_dir` 全局 AC 对账；JPA/MyBatis-Plus 模型、Java Spring、NestJS/Midway 控制器与 Go API/测试/模型结构适配器也已支持（Go AC 门用 `extractor_command` 外部适配器）。

### 3. 唯一单向编排件（atlas-apply 会话技能）

> 💡 **提示**：`apply` 是由 Agent 在会话中执行的认知编排技能（Skill），通过 `/atlas-apply <模式>` 或大白话唤起，终端无独立的 `atlas apply` 命令：
* `atlas-apply <需求ID>`：**需求增量模式**。识别受影响的产品事实与 E2E 页面分片，增量生成用例资产并跑门禁；
* `atlas-apply adopt`：**存量项目开户模式**。面向既有代码库，先抽取结构基线，产品事实开到“开户最小集”，不预设虚拟 E2E，由后续需求逐步长出；
* `atlas-apply all`：**绿地从零立项模式**。按序全量串行初始化 `structure → facts → e2e`，幂等、断点续跑；
* `atlas-apply backfill`：**反向回流模式**。把实现期发现的上游缺口裁决条目攒批（≤10 条/批）灌回产品事实用例并重跑门禁。

---

## 三、快速开始（Quick Start）

### 1. 依赖准备
* **Node.js 18+**（CLI 运行环境）
* **Python 3.10+**（核心校验器与生成引擎）
* **操作系统**：macOS / Linux / **Windows**。装配单源是 `install.py`（Python 3.10+）：Windows 原生 PowerShell/CMD 即可运行（`atlas init` 自动探测 `py -3` / 真实 `python` 路径并校验版本）；Git Bash / WSL2 不再是必要条件
* **Playwright**（E2E 测试运行器：Node 版，由项目 node_modules 提供）

**平台支持矩阵**：

| 环境 | 支持级别 | 前置条件 |
|---|---|---|
| Ubuntu / POSIX（Linux） | 正式支持 | Node.js 18+、Python 3.10+（CI 固定 `ubuntu-22.04` 覆全量） |
| macOS | 正式支持 | Node.js 18+、Python 3.10+（CI 固定 `macos-15` 覆 smoke 与发版全量） |
| Windows 原生（PowerShell / CMD） | 支持（**beta**） | Node.js 18+、Python 3.10+（`py -3` 或真实 `python`；`atlas init` 自动探测并校验版本；CI 固定 `windows-2022` 在隔离 Git Bash 环境下覆全量） |
| Windows + Git Bash | 可用 | 同上；`install.sh` wrapper 自动在 `python3` / `python` 中取可执行者；CI 固定 `windows-2022` 覆全量 |
| Windows + WSL2 | 可用 | 在发行版内安装 Node.js / Python 3 / Atlas（各环境独立，Windows 侧安装不算） |
| 无 Python 的任何环境 | 不支持（fail-closed） | `atlas init` 退出 2 并给出安装指引，不会半装 |

> 发布口径：Windows 原生轨按 **beta 级支持**发布（四轨 GitHub Actions CI：`ubuntu-22.04` / `macos-15` / `windows-2022` Git Bash / `windows-2022` PowerShell 已全部纳入全量验证与发版前门禁；PR 默认跑受控 `tests/ci_smoke.list`）。


### 2. 全局安装 CLI 与项目初始化

```bash
# 全局安装 Atlas CLI
npm install -g atlas-project-harness

# 进入你的项目目录
cd your-project

# 一键初始化并装配 Atlas 工作流（自动探测平台、下发 Skills 与契约）
atlas init

# 如项目已有自己的文档规范（例如产品文档在 docs/），首次装配时指定资产根
atlas init --assets-root docs
```

首次 `atlas init` 会询问**项目级资产根**（直接回车 = 默认 `product/`），也可用 `--assets-root` / `--adr-dir` 非交互指定；选择写入项目根 `atlas.config.yaml`（git 跟踪）。`atlas update` 只读该配置，**不会重新询问或换根**；未配置的存量项目继续按 `product/` 工作。

装配命令将自动完成：
1. 将核心契约、校验器、模板整包镜像至目标项目 `.atlas/`；
2. 为你的 Agent 平台生成专用 Skills 瘦桩（`atlas-structure`, `atlas-facts`, `atlas-e2e`, `atlas-apply`, `atlas-grill`, `atlas-design-review` 等）；
3. 建立执行层骨架（`.atlas/tasks`、`.atlas/spec/structure`、`.atlas/spec/conventions`）与项目接线（`AGENTS.md` 指针、extractor 测试配置、`.gitignore`、pi 宿主另登记 `.pi/` 下的 `/atlas` 控制台扩展）；
4. 部署只读审查专用 Agent：`atlas-reviewer`。
5. *（pi 宿主专有）* 落地 `/atlas` 控制台扩展——`/atlas status` 会报**开户态**（「装配 ≠ 开户」），未开户时直接告诉你去跑 `adopt`。非 pi 项目不创建 `.pi/`。

> 🔄 **升级与更新**：
> - **全局 CLI 自身升级**：运行 `atlas upgrade`（升级**当前正在运行的那份**安装：按它所在的 npm prefix 安装，不会去改系统目录里的另一份；检测到两份时会打印两边路径与生效那份，目标不可写会退出并给非 sudo 处置。支持 `--tag beta` 或 `--dry-run`）。
> - **项目内工程线束刷新**：在项目目录下运行 `atlas update`（安全刷新 `.atlas/` 资产与平台 Skills 瘦桩，版本戳对账更新，业务配置严格保护不覆盖）。

### 3. 核对技术栈画像 (`stack-profile.yaml`，默认在 `product/`)
这份草稿**不用你手改**：首跑开户时 Agent 会带着你逐项核对（`origin` / `apps` / `role` / `adapters`）后落盘。出厂草稿含占位符，未替换真实字段前 `atlas check` 必有门禁 FAIL —— 这是 fail-closed 的预期行为，不是装坏了：
```yaml
product: MyAwesomeApp
origin: greenfield          # greenfield: 全新项目 | adopt: 存量老项目接入

apps:
  - name: web
    path: frontend
    kind: frontend          # frontend | backend | fullstack | mobile
    role: landing           # landing: 当前落地实现 | legacy: 事实来源（重构/存量项目才有）
    stack: React + Vite     # 自由文本，仅作展示，atlas 不据此做任何判断
  - name: api
    path: backend
    kind: backend
    role: landing
    stack: FastAPI

adapters:                   # null = 该类事实降级为 agent 撰写
  routes: null              # 路由 / 页面清单
  api: null                 # 接口清单
  models: null              # 数据模型清单
  tests: null               # 测试现状

e2e:
  runner: node-playwright
  node_modules: frontend/node_modules   # node 运行器的依赖目录（相对项目根）
  app_base_url: http://127.0.0.1:8000
  review: null              # null = 默认使用会话模型；可配置备用模型做交叉审查
```

> 旧版的 `graph:` 段（外置代码图谱）**已移除**（引擎 D202 退役，段面与兼容 shim 已删）：存量声明会被 `validate_stack_profile` 判 FAIL 并提示删除该段；影响分析现走语义透镜（见第五节）。

> `apps[]` 的 `name` / `path` / `kind` / `role` 四项为**必填**（缺一即被 `validate_stack_profile` 判 FAIL），`origin` 只有 `greenfield` / `adopt` 两个取值。

### 4. 怎么快速使用？（大白话为主，确定性入口兜底）

Atlas 完全做到了**“日常全自动，低频全靠大白话”**：

#### 场景 A：存量老项目首次接入（最常用）
唤起技能（确定性入口）：
```text
/atlas-apply adopt
```
也可以只说一句大白话，让 Agent 自己选模式：
```text
“帮我把这个项目接入 Atlas 工作流”
```
无论哪种入口，Agent 都会扫描现有代码拓扑，建立应然资产起点（不瞎猜老业务用例，只登记基线），并在开户前与你核对画像草稿、把占位符换成真实路径。

> ⚠️ **装配 ≠ 开户**：`atlas init` 只装配线束（`.atlas/`、资产根骨架（默认 `product/`）、AGENTS.md 指针）。**开户产物是 `<资产根>/facts/` 与 `.atlas/spec/structure/` 的内容**——两者为空就是尚未开户。所以「已经装过 atlas」不代表已接入：此时若 Agent 回你「已接入」或反问你「是不是接过了」，直接敲 `/atlas-apply adopt` 即可（开户按产物存在与否断点续跑）。

> 完整流程、为什么存量页面不会把门禁刷红、后端项目的补充配置，见 [存量项目接入指南 (adopt)](https://sunwenzhe-git.github.io/atlas/guide/legacy-adoption)。

#### 场景 B：全新空白项目立项
唤起技能：
```text
/atlas-apply all
```
或对 Agent 说：
```text
“跑一下三环全量构建，建立应然基线”
```
Agent 全量串行初始化 `structure → facts → e2e`。

#### 场景 C：日常迭代提需求（100% 自动无感）
你**无需敲任何 Atlas 命令**，像往常一样让 Agent 进入任务（如 `atlas workflow requirement --slug opt --text "优化配音列表"` 后 `atlas workflow plan --unit OPT-01 --requirement product/requirements/opt`）：
* 工作流在 Phase 1.6 **自动调度 Agent 执行** `atlas-apply <需求ID>` 技能完成应然资产编译；
* 需求写完收口时，显式跑 `refresh_structure.py --chain` 刷新最新代码事实（无钩子，finish 时没刷新就退回，拒收没刷新的收口）。

#### 场景 D：一键体检与门禁自检
随时可在终端跑一条命令检查全项目应然资产与门禁状态（`--fast` 为秒级轻量体检，仅跑静态校验器与生成物新鲜度；默认模式还会跑出厂测试与浏览器真跑）：
```bash
atlas check --fast
```

#### 场景 E：多个独立子仓（solution）

前后端已是多个独立 Git 仓时，推荐在各成员仓分别运行 `atlas init`（已有 Atlas 资产的仓跳过），再在父仓运行：

```bash
atlas solution adopt --name <方案名>
atlas solution diff
```

首次检查前，在父仓提交清单、配置、锁和父级资产，保留成员目录为未跟踪状态。父仓已有提交后运行 `atlas solution check` 和 `atlas check --fast`，历史检查才能读取 `HEAD`。

自动识别只查直属子目录中带 Atlas 资产的 Git 仓。也可用 `atlas solution adopt --name <方案名> --member web=web --member api=api` 显式列出全部成员。`--member` 只登记路径；未初始化的成员会持续 WARN，在对应仓运行 `atlas init` 后回父仓复查即可。

- 父级只建立 `atlas.solution.yaml`、锁与父级产品事实骨架，不迁移成员资产。首次填写 `solution-facts.md` 时保留版本号，补齐全局域清单和追溯总表，先提交产品事实，再运行 `atlas solution lock --update` 并提交锁。详见 [跨仓定义源](shared/solution.md#4-父级产品事实)。
- 父仓 `git diff` 看不到成员文件内容，成员改动用 `atlas solution diff` 对账。
- 锁是提交进父仓、可对账的 pin；CI 按锁逐成员 clone + checkout 后跑 `atlas solution check --strict`，版本对不上直接红。
- `unified`（成员不再各自开户、资产收归父级）属 Phase 2，当前不提供。
- 完整玩法说明见 [多仓接入玩法](docs/guide/solution.md)。
- ⚠️ 成员目录是 untracked：在父仓执行 `git clean -ffdx` 会连未提交工作一起删除。

---

## 四、创新设计：E2E 用例评审控制台（人机协同终验）

除了凭借精准的影响面裁剪带来**更快的执行速度与更省的 Token 开销**之外，Atlas 最具价值的突破在于：**它真正增进了人对项目全局的理解，让人重新掌握系统的主导权。**

Atlas 随包自带了一个**纯 Python 标准库编写的本地轻量级可视化服务 —— E2E 用例评审控制台**：

```bash
启动命令：atlas console    # （或直接执行 python3 .atlas/scripts/e2e_console.py）
访问地址：http://127.0.0.1:4190
```

<p align="center">
  <img src="docs/images/e2e-console.png" alt="Atlas E2E 用例评审控制台" width="100%" />
</p>

### 核心人机协同心智：从“机械连点工”到“产品体验导演”

1. **不仅更快、更省 Token，而且更懂项目**：
   * 很多纯黑盒方案虽然追求执行指标，但往往导致代码越写越多，人却越来越看不懂系统长什么样；
   * Atlas 在保持极致的增量速度与 Token 节省的同时，通过 **产品事实层的结构化验收准则（AC）** 与 **E2E 层的真实用例分片**，把系统逻辑重构为人类一眼就能看懂的业务地图与交互旅程。人对代码始终拥有绝对的理解与把控力。
2. **替代人手点一遍，把精力留给“体感”**：
   * 需求实现后，过去需要开发者人肉去机械地重复点 20 次按钮、填 20 次表单，点到最后往往大脑疲劳；
   * 控制台的本质是：**让脚本替代你的人手去做枯燥的机械操作，但在你的眼皮底下慢动作（`500ms Slow-Mo`）完整弹窗回放**。
3. **当场捕获交互别扭感（别不别扭，看着它点当场立改）**：
   * 当你的双手从机械连点中被解放出来后，大脑的全部带宽都能用于审视真实体感：
     * *“这个弹窗关闭的节奏是不是太生硬了？”*
     * *“页面跳转后那个卡片为什么会有轻微的布局跳动？”*
     * *“这个错误提示文案给得是不是太反人类？”*
   * 一条用例慢速跑完，交互顺不顺畅、别不别扭**当场就能看到，当场就能让 Agent 顺手改掉**！
4. **冒烟先行（Smoke First）：几分钟看清产品骨架是否合理**：
   * 实战推荐节奏：新功能实现后，在控制台**先过滤并快速过一遍 smoke（冒烟用例）**；
   * 仅仅花两三分钟，就能立刻感知整个核心流程顺不顺、产品交互大局到底合不合理。核心旅程确认对味后，再深入去跑边界异常用例。
5. **人类确认通过，后续永久沉淀为黑盒无头回归**：
   * 只要当前用例交互顺畅、业务预期达标，人类在控制台打勾并通过；
   * 点击全局「提交」落盘到评审账本后，这条用例就沉淀为永久资产。在日后的日常 CI、提交门禁或迭代中，它就可以放心地交给机器在后台以**纯黑盒方式高速回归**，再也不需要人肉重复点一遍！

### 控制台底层机制与严肃门禁：
1. **真实应用有头执行（Headed Slow-Mo）**：
   * 点击单条用例的「执行」按钮，立刻弹起真实浏览器窗口，逐步慢速点击、输入、交互。人类肉眼看清按钮跳动、样式对齐与跳转逻辑。
2. **“执行通过”才解锁“人工 Review”（状态机锁）**：
   * 只有当 Playwright 脚本在真实应用中跑出绿色通过态，右侧的「人工 Review 通过」复选框才会真正解锁；
   * 杜绝脚本红灯但人类盲目打勾，也杜绝脚本绿灯但界面视觉崩塌的伪通过。
3. **单并发隔离与故障现场保留**：
   * 同时严禁并发执行两条，防止数据相互污染；
   * 跑完后**不自动关闭浏览器窗口**，留足时间给人类检查 DOM 现场；单条失败时，底面板直接输出断言报错日志。
4. **单写者架构与提交落盘（Append-Only Ledger）**：
   * 页面上的每一次执行和打勾先且仅保存在浏览器本地（`localStorage`，刷新不丢）；
   * 只有人类审视完毕、点击全局**「提交」**按钮时，才**一次性原子写入**：
     * 向 `<资产根>/e2e/reviews/console/events.jsonl`（默认 `product/e2e/reviews/console/events.jsonl`）追加一条不可篡改的事件快照；
     * 派生人读的 `ledger.md` 评审账本；
     * 原子回写总索引 `<资产根>/e2e/e2e-index.md`（默认 `product/e2e/e2e-index.md`）的状态列。
5. **评审指纹与陈旧度（内容一变，勾就作废；无关改动不连坐）**：
   * 逐用例快照绑定内容指纹 `prov.fp = {script, block, rest, shared, app}`——**人审的到底是哪一版，账本自己说得出**；
   * 只改一条 test ⇒ 只作废该条；改同文件块外代码 ⇒ 该文件其余用例作废；共享脚本（spec/config/setup/prepare 的静态 import 闭包）或应用代码内容变 ⇒ 全部作废；commit 与提交账本本身不作废评审；
   * 指纹**对运行期产物免疫**（`test-results/`、trace、截图一律不入指纹），不会跑一轮就假漂移；
   * 控制台按当前指纹实时复算 `review_state` 四态：`fresh`（有效）/ `stale`（上述内容已变 ⇒ 标红「需重审」、禁勾、不计已评审）/ `legacy`（旧账本无指纹，不冒充已核验）/ `unreviewed`；
   * 重新执行一条用例会**自动清空它的旧勾选**——杜绝「上次审过」挂在新的执行结果上；
   * 顶栏单列「需重审」计数，「只看未评审」筛选同样把 stale/legacy 一并捞出来。

---

## 五、技术纵深：语义透镜（FRAS）—— 仓内语义行替代外部图谱

跨文件影响分析的经典做法，是外挂一个静态图谱引擎（AST 解析 + 图数据库）。Atlas 走过这条路，然后在真实采纳仓的前后端实测中把它退役了：**AST 调用边在前端与现代后端两条主栈上同时失效**——前端 JSX 组件的渲染引用不产生调用边（改组件报不出「哪些页面在用」），现代 Java 后端被 Spring DI / 泛型 Mapper / 线程池异步 / RPC 四重截断。图谱引擎买来的拓扑，覆盖不了最需要它的地方。

退役之后，影响分析的输入换成了**仓内两级轻量业务说明（Scope-Aware FRAS）**：业务域内 `current/<域>/cognition.fras`，跨切面共享设施 `global/cognition.fras`（axios、auth、hooks、router 等被各域引用的公共件——此前它们是「孤儿」，没有任何域能收编）。每行是 `路径[TAG]: F:功能 | R:依赖 | A:预期 | S:硬约束` 的紧凑业务说明，由采纳仓的评测管线 / 人工增量维护，**atlas 只读不产**。

```
  .atlas/spec/structure/ 两级语义行
    global/cognition.fras        ← 跨切面共享设施（auth / axios / hooks / router）
    current/<域>/cognition.fras  ← 各业务域语义行
       │  F/R/A/S 紧凑行，atlas 只读不产
       ▼  反向 1-hop：谁的 R 边指向本次触达的文件集（adapters/_graph.py）
  impact_report 候选面（aoci_candidates 独立字段，不入传统对账集）
       │
       ▼  收口时
  impact_reconcile 对账门：预测集 ⇔ 实际 diff 双向差集，漏报/多报 WARN 逐文件指名
```

**能力边界照实讲**：一跳就停——多跳传递面归 agent 语义判断，机器只给候选不替人拍板；业务说明漏写 ⇒ 反查漏报，由收口对账门兜底（不得静默对账）；未维护透镜行 ⇒ `not_ready`，影响面基准退化为需求卡声明集——**诚实缺省，不装有**。

### 为什么不是「更好的图谱」

实测结论不是「图谱引擎不够好」，而是「调用边这个抽象在这个问题上是错的」：真正决定「改这里会不会坏那里」的穿透关系（DI 注入、异步投递、渲染引用），恰恰是 AST 静态分析看不见的那部分。与其维护一个昂贵的低覆盖索引，不如把**高价值的少量穿透关系显式写成业务说明**，再配上对账门保证它不说谎——覆盖度人工控，正确性机器审。

退役也不等于删子系统：`adapters/_graph.py` 保留为透镜辅助层（解析 + 反查 + 旧引擎兼容探测），两个消费者（影响面候选面、收口对账）与对账门纪律原样运转——换的是「图的来源」，不是治理面。历史兼容：PATH 上恰好装着 cgc 时 `callers` 仍走旧查询；`stack-profile.yaml` 的 `graph` 段已退役，存量声明会收到退役 `WARN` 提示移除。

---

## 六、变异证明（Mutation Proving）

很多 CI 门禁最大的隐患是：**代码写错了，校验器永远返回 PASS，人以为自己有防线，实际上形同虚设。**

Atlas 坚持**变异证明（Mutation Proving / M 系列钉子测试）**原则：
* **门禁自身必须证明会报红**：编写任何一条新校验规则，必须同步提交故意注入破坏性脏数据的“变异测试用例”（M 系列钉子；编号在各测试文件内自成序列，同一号在不同门含义不同，当前已用到 M200 以上，以 `shared/gates.md` 门总账为准）；
* **自洽门与双向红灯验证**：
  * 变异测试人工制造各种边界事故：字段缺失、双向差集、静默截断、假冒通过、未声明退役；
  * 只有在变异数据下门禁**百分之百报红**，这条规则才被允许合入出厂检验套件（`python3 -m pytest tests/`）；
  * 杜绝任何“永远绿灯的摆设门禁”。

---

## 七、断言规范：抗伪造、累加链与 testid 薄桩

在生成与执行自动化测试方面，Atlas 建立了一整套经实战检验的严格规范：

### 1. 结果断言硬口径（抗瞬时反馈与跨真相源断言）
* **禁止拿瞬时反馈自证成功**：Toast 提示弹窗消失、弹窗关闭、按钮加载状态恢复，**一律不得算作断言通过**（前端可能只写了个假定时器）；
* **写操作必须刷新后复断言**：新建、编辑、删除动作完成后，测试脚本必须**强制重新刷新页面**，从服务端拉取真实持久化数据再次校验；
* **跨真相源断言**：断言必须落在与被操作控件**不同的视图**（如在表单点保存，必须到全局列表或只读详情页断言值变化），防止局部内存假更新。

### 2. 累加链测试与播种解耦（`declare` vs `enforce`）
* **累加链难题**：在长业务流中（创建草稿 ──► 录音 ──► 调优 ──► 导出），传统 E2E 每次重置数据库会瞬间炸毁前序步骤的状态；
* **双模播种解耦**（`seed.mode`）：
  * `enforce`（常规独立模式）：每条用例运行期执行数据库种子重置；
  * `declare`（累加链专属模式）：种子声明仅参与静态数据模型对账（确保字段存在），**不在运行期发射破坏性重置**，完美支持带 Delta 差量断言的链式业务测试。

### 3. `testid` 薄桩机制（Thin Stubs Injection）
* **解决跨目录认知成本**：写前端代码的 Agent 经常因不知道有哪些 `data-testid` 而乱起名字；
* **自动注入上下文**：Atlas 从用例分片中自动提取该页面的全部应然 `testid`，编译为小巧的 `.atlas/spec/conventions/testid.md` 薄桩文件，通过 `atlas workflow dispatch` 直接注入到 Agent 的写代码上下文中，实现两端零心智对齐。

### 4. AC × 覆盖维度矩阵（防「表面用例」）
* **补的是哪个洞**：AC 反向覆盖门只能回答「这条 AC 有没有用例指向」，答不了「这条 AC 的异常流 / 边界 / 权限 / 会话恢复 / 幂等 / 状态转换有没有人验过」——于是 Agent 交上来 30 条看着齐整、真正会炸的一条都没有；
* **闭集**：`C01`–`C14`（正常流 / 异常流 / 边界值 / 权限 / 并发 / 重试 / 审计 / 会话恢复 / 数据一致性 / 依赖容错 / 幂等 / 输入校验 / 状态转换 / 安全）；E2E 通道与后端通道共用同一闭集；
* **怎么写**：域级产品事实验收标准表**可选第 4 列** `适用覆盖维度`（E2E 通道；支持 `C01, C02` 与 `C01-C03` 区间写法），用例分片写 `覆盖维度:` 列表声明这条用例打的是哪个失败面；**可选第 5 列** `后端适用覆盖维度`（后端通道，D153）声明后端义务；
* **怎么判**：已声明但未全覆盖 ⇒ **FAIL** 逐条点名缺口；词表外的疑似写法（如 `C15`）⇒ FAIL 出声，绝不静默吸收；**页未就绪 / 无对象 ⇒ `N/A`「本项未测」**，不许把休眠态写成「全量覆盖」；**没写第 4 列的项目 ⇒ `N/A` 兜底**，不给任何存量项目凭空造红门；
* **后端通道（D153）**：后端测试用 extractor 定义的标记声明 AC / dims（当前内置 pytest、Vitest/Jest、JUnit 5，并支持 `extractor_command` 外部适配器；示例见 `docs/guide/backend-test.md`），`validate_backend_abi_v2.py` 对账；缺维度 / 仅弱证据 / 零测试 ⇒ WARN。第 4 列仍归 E2E，两列各查各的，**不做跨通道并集**；
* **三形态 × 能力矩阵**：纯前端 = testid + E2E 启用、AC 门 `N/A`；纯后端 = testid/E2E `N/A`、AC 门启用（需可用 extractor）；全栈 = 两条通道都启用。没有 extractor 的栈会被报 `[UNVERIFIED]`（advisory WARN / enforce FAIL），不会伪装 PASS；原生 extractor 列表是能力矩阵，不是技术栈上限；
* **刻意不做的两件事**：不新建第 4 张手工对账表（撞 single-source，还会与 AC 唯一性定义门撞行），不强制每条 AC 覆盖 14 维（那只会催生几十条同形式的形式用例）。

### 5. 视觉面：版面结构断言（Layout Skeleton，v0.5.0 beta）

> **治什么病**：页面元素都在、文字都对，但**摆错了位置**——筛选栏跑到表格下面、按钮被挤出屏幕、弹窗盖住表格，传统 E2E 全绿（`visible` 只答「在不在」不答「在哪」；`force:true` 还跳过遮挡检查）。机器对版面完全失明。

* **怎么声明**：页面可写一份骨架（几行中文声明区块与左右/上下/内外关系）：

  ```text
  layout: app-list
    区块: 筛选栏 = app-list-filterbar
    区块: 卡片列表 = app-list-cards
    筛选栏 在 卡片列表 上方
  ```

* **怎么判**：真跑时量每个区块的真实 `boundingBox`，验证声明的关系成立——**摆错就红，且精确指名是哪条关系**；锚点只用既有 `data-testid`，零账本增量。
* **边界**：不判好看 / 间距数值；画布型页面只测外壳；可滚动容器不做「在容器内」断言（`inside` 不适用 `overflow:auto`）；词表封闭、陌生即中止（同 D98 纪律）。
* **三类红口径**：① 判据缺陷（编译中止）② 锚点缺席/溢出 ③ 几何关系不成立——只有③是真红，归因时可分清「页面坏了」还是「声明写错」。
* **契约**：`rings/e2e/reference.md` §13；生成器 `gen_layout_spec.py`；契约/配置细节见 `docs/innovations/visual-skeleton.md`。**（v0.5.0-beta 能力：随 `atlas workflow` 装配后可用，试行中）**

---

## 八、门禁系统（Gates）

在 Atlas 中，“代码写完了”不取决于 Agent 的自述，而取决于**机器对账门禁（Hard Gates）**：

```
                ┌──────────────────────────────────┐
                │ 走查单确认门 (人侧: UI 旅程拍板)   │
                └─────────────────┬────────────────┘
                                  ▼
                ┌──────────────────────────────────┐
                │ 环间独立审查门 (机器: 拦截 Critical)│
                └─────────────────┬────────────────┘
                                  ▼
   [实现阶段] ──► ┌──────────────────────────────────┐
                │ 实例 ⑤ 实现审查门 (只读进程 diff 审查)│
                └─────────────────┬────────────────┘
                                  ▼
                ┌──────────────────────────────────┐
                │ 双向对账门 (testid 实然 ⇔ 应然集合) │
                └─────────────────┬────────────────┘
                                  ▼
                ┌──────────────────────────────────┐
                │ impact 对账门 (预测影响面 ⇔ git diff)│
                └─────────────────┬────────────────┘
                                  ▼
                             [收口归档]
```

> 💡 **核心对账门禁（代表性节选）**：机器侧全量总账见 `.atlas/shared/gates.md`；运行 `atlas check` 时会聚合执行全部登记校验器。

1. **`testid` 双向集合对账门 (`validate_testids.py`)**：
   * **断言**：用例分片中声明的应然 `testid:` 清单，与前端源码中真实扫描出的 `data-testid` **按页面双向集合严格相等**。漏写控件报 FAIL，多写无用埋点报 FAIL。
2. **实例 ⑤：实现代码 ⇔ 应然资产独立审查（防漏审；机制与对账门已定形，执行器 `ocr` 已接入，2026-10-31 真实仓副本 r1/r2 首跑已做；产品需求 diff 首跑待首个 Atlas 域实现，见 shared/gates.md）**：
   * 需求实现后、归档收口前，由独立进程执行只读 diff 审查（Fresh Context 隔离；契约与转换器见 scripts/cli_review_convert.py）；
   * **应审 N / 实审 M 严格对账**：实测表明大模型审查大体积 diff 时会悄悄跳过文件；若实际评审文件数 `M < N`，报告至少 `WARN`（不直接阻断），发现 `Critical` 缺陷一票否决。`M` 取 CLI `manifest.coverage.completed`（无 coverage 才回退 summary）。
   * **delta v3**：差量复审记录 `head_sha` 与 `reviewed_files`（coverage completed；无 coverage 用显式 `--reviewed-files`）；`selected`/target/数量不一致只 `WARN`；v2 delta 缺 `head_sha` 只 `WARN`（兼容）。
   * **跨轮闭环（D5）**：`review_closure.py` 读多轮 `findings/`；prior open Critical/Major 未 `carried`/`resolves` ⇒ `WARN`（观察面，非门）；关闭按上一轮级别从严（Critical 降级不免责）、按该指纹最后一次证据判（中间轮关过不必重贴）、孤儿单元文件也 WARN；<2 轮 SKIP；`--resolves` 落声明、`--emit-skeleton` 出待填骨架。
3. **后端/全栈测试用例 ⇔ AC 跨语言对账门 (`validate_backend_abi_v2.py`)**：
   * 校验后端与全栈测试用例中挂载的验收标记（标记语法由 `adapters/ac/` 的 extractor 解释）与产品事实声明的 AC 集合严格对齐，防止实现测试漏测或假挂载。D153 起另对账测试记录的 `dims` 与产品事实第 5 列 `后端适用覆盖维度`（维度缺口只 WARN，不随 `mode: enforce` 升 FAIL）。
   * 三形态 / 未验证语义：无 backend/fullstack app ⇒ 整门 `N/A`；未注册 extractor / apps 缺失 ⇒ `[UNVERIFIED]`（advisory WARN / enforce FAIL）；零挂载 ⇒ `[ZERO-COVERAGE]`、解析失败 ⇒ `[PARSE]`、扫描面非空 ⇒ `[SCAN]`，均不伪装 PASS。
4. **impact 预测对账门 (`impact_reconcile.py`)**：
   * 在需求规划时预测的影响面集合，与收口时的真实 `git diff` 变更文件列表自动比对差集，持续校准模型的架构感知力。
5. **装配版本完整性门 (`.atlas/VERSION`)**：
   * 目标项目中的装配态与 Atlas 源包内容哈希实时对账，源码更新未重新同步时明确报警。
6. **架构决策记录对账门 (`validate_adr.py`)**：
   * 项目级长效架构决策唯一落 `<资产根>/adr/NNNN-<slug>.md`（默认 `product/adr/NNNN-<slug>.md`）；校验编号唯一、状态枚举合法、演进链闭环（`superseded` 必指有效后继）、核心章节（Context / Decision / Consequences）完整，杜绝决策散落多处或私自改写。
7. **独立审查报告形态与处置门 (`validate_review_report.py` + 单源内核 `_support/review_policy.py`)**：
   * `review.json` v2 契约：finding 级 `fingerprint`（剥掉行号的稳定哈希，同一问题跨轮不得重复刷分）/ `pre_existing`（存量代码缺陷降为 WARN 下限、不阻断本次收口，但仍可见）/ `disposition`（`fixed`、`false_positive` 必须带签字人与取证才生效）/ `verification`；
   * **轮次收敛**：第 4 轮起必须登记 `escalation`（升级到人/架构复议），杜绝「Agent 作者 ⇔ Agent 评审」互相忙到天亮的死循环；
   * **单源三方共用**：状态映射由 `_support/review_policy.py` 一处实现，校验器、CLI 转换器、脚本生成器同口径，杜绝「两门各判各的」；v1 历史报告保持旧「任一 Critical 即 FAIL」语义，且不回扫存量。
8. **人侧收口清单 (`shared/closeout.md`)——机器判不了的那些**：
   * 机器侧 `gates.md` 回答「门还在不在、咬不咬」，人侧 `closeout.md` 回答「还有哪些事没人做」；
   * **步骤 3 风险定档**：低/中/高三档 + **Always-Human 路径**（`auth / permission / routing / CI / package deps / shared contracts` 一律禁止 Agent 代勾）；
   * **步骤 4 缺陷修复验证 7 检查点**：含「先有一条会失败的测试再修」（Red First）与「关闭的证据在哪」；
   * **步骤 11 事故追问**：每个逃逸缺陷必须回答「哪一层本该接住它」，并落成一条 E2E 回归用例或一条 M 系列「用坏数据试门」——事故就此变成评测集。
   * **步骤 12 偏差三岔口**：`结构漂移` 点名的新增键、`testid` 多写、AC 对齐偏差，收口时逐条归因为 `spec_gap` / `spec_amend` / `out_of_scope`（`apply/reference.md` §5.3）；只有 `spec_amend` 回写上游，其余走执行层任务，防止「实现怎么写、规格就怎么改」。

---

## 九、自带技能生态（Built-in Skills & Agents）

Atlas 随包完整分发了一套自洽的高阶开发与评审套件：

### 1. `atlas-apply` — 唯一跨环编排件
* 会话内把一条需求编译进项目级应然资产，四种模式：`<需求ID>` 需求增量 / `adopt` 存量开户 / `all` 三环全量 / `backfill` 反向回流；
* 先过三问门（改动既有能力 / 要人确认 UI / 要可重复验收）；三问全否是合法旁路——只走 structure + 执行层，不硬造空 E2E 用例。

### 2. 三环资产技能 — `atlas-structure` / `atlas-facts` / `atlas-e2e`
* **`atlas-structure`（结构基线 · 实然）**：读代码抽取目录与模块地图、路由与接口清单、数据模型，落 `.atlas/spec/structure/`；
* **`atlas-facts`（业务应然单源）**：全局 + 域级产品事实，含可追溯 AC；
* **`atlas-e2e`（验收应然）**：页面分片 + 总索引用例资产，`data-testid` 应然⇔实然按页双向集合校验。

### 3. `atlas-grill` → `atlas-design-review` — 决策压测与独立复核
* **防选择疲劳**：告别动辄抛出 5 个常识选择题导致用户麻木点击“全选推荐”；
* **单轮严控 1~2 问**：只问真正不可逆、存在尖锐 Trade-off 的关键卡点；
* **代价直陈**：模型给出深思熟虑的主选方案，同时**列出该方案的代价与后续不利影响（Trade-off）**，要求用户明确回答是否接受；
* **代码矛盾核验**：方案与既有代码事实矛盾时直接指出，要求裁决是否推翻既有架构；
* 拍板后由 `atlas-design-review` 独立复核（`atlas-reviewer` 为专用只读 Agent，工具集不含写文件与 bash 权限，fresh context 进程隔离），确保无未登记的隐式假设。

### 4. `atlas-onegate` — 零口令协作协议（需求起手与评审接力）
* **零口令默认生效**：需求开始聊即自动入场——第一回复出三件套（结构化回读 + 假设清单 + 档位声明），不逐条问卷；一次对齐门单轮 ≤2 问，答完即开工；
* **三类才问人**：缺信息 / 缺权限 / 真取舍才打断用户，其余按假设推进留痕；方案细节 review 与代码 review 的意见按四分法处置（自证面直接修 / 判断面回应留痕 / 真取舍升级一次）；
* **全档并行双评审**：同一冻结输入派两个互不可见评审，合流四规则出一份意见单，用户不做传话中枢（留证：`proposals/RFC-20261114-07`）。

> **随包契约（非技能）——产物落笔纪律（零反刍与读者中立）**：所有需求文档、代码注释、Git 提交与 PR 说明按“读者从未看过会话工作过程”书写；会话中被否决的备选方案与反复纠正的过程属于会话控制数据，严禁反刍进交付产物的正文与命名中（契约本体：`.atlas/shared/global-rules.md` §14）。

---

## 十、贡献与流水线协同（RFC 机制）

> **“凡改流水线，必留取证、必记决策、必带测试。”**

当你在真实业务项目中遇到与 Atlas 自身流水线设计相关的问题（门禁误报、契约盲区、规则不合理、新特性诉求）时，请遵循**三位一体 PR 协同机制**：

```
  1. 发现流水线缺陷与客观报错
          │
          ▼
  2. 基于模板记录问题取证与决策权衡
     cp proposals/TEMPLATE.md proposals/RFC-YYYYMMDD-01-主题.md
          │
          ▼
  3. 修改代码并追加测试钉子 (tests/)
          │
          ▼
  4. 发起 PR ──► 维护者一眼看清前因后果，一键审查合并！
```

### 为什么必须三位一体？
* **带取证 (Evidence)**：拒绝无日志、无复现步骤的模糊抱怨，必须附带最小复现代码或终端输出；
* **带决策 (Decision)**：明确写出为什么选择当前解法，以及否决了哪些备选方案（为什么不能简单把报错降级为跳过）；
* **带测试 (Tests)**：任何新规则或 Bug 修复，必须在 `tests/` 补充用例或 M 系列变异证明，保证全量出厂测试（`pytest tests/`）全绿。

详情见 [proposals/README.md](proposals/README.md) 与 [proposals/TEMPLATE.md](proposals/TEMPLATE.md)。

---

## 十一、社区交流（钉钉群）

欢迎加入 **Atlas 官方钉钉交流群**！无论是探讨 AI 编程、Project Harness 架构理念，还是交流工作流落地经验、反馈业务碰撞场景，都欢迎扫码或点击链接入群畅聊：

<p align="center">
  <a href="https://qr.dingtalk.com/action/joingroup?code=v1,k1,wnhPdhM5jGAW/bvbixua4P0eUPQGBoodsrdcpLeOEG1uRVJIwrSsXmL8oFqU5ajJ&_dt_no_comment=1&origin=1" target="_blank">
    <img src="docs/images/atlas-dingtalk-group.png" alt="Atlas 钉钉交流群" width="260" />
  </a>
  <br />
  <sub>📱 钉钉扫码或 <a href="https://qr.dingtalk.com/action/joingroup?code=v1,k1,wnhPdhM5jGAW/bvbixua4P0eUPQGBoodsrdcpLeOEG1uRVJIwrSsXmL8oFqU5ajJ&_dt_no_comment=1&origin=1" target="_blank">点击此处直接加入群聊</a>（二维码永久有效）</sub>
</p>

---

## 十二、开源协议（License）

本项目基于 **[Apache License, Version 2.0](LICENSE)** 协议开源。

- 代码、脚本、模板、校验器：Apache-2.0。分发时请保留 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)，修改过的文件请标注。
- 文档与规范正文（`docs/`、`rings/`、`skills/` 中面向人的说明性文字）：[CC BY 4.0](docs/LICENSE)。复制、改编、商用都需署名并附原文链接。
- 引用本方法论：见 [CITATION.cff](CITATION.cff)（GitHub 仓库页会出现 “Cite this repository”）。

---

## 十三、出处与署名（Attribution）

如果你在项目、文章或产品中采用了 Atlas 的 Project Harness 方法论（契约先行、机器门禁、变异证明、独立审查等），请在 README 或关于页面注明来源：

> 本项目的工程治理思路来自 **Atlas — Project Harness 工作流治理引擎**：<https://github.com/sunwenzhe-git/atlas>

这是一条署名请求，不是许可条款——方法论本身不受著作权保护，无法强制；但“来源可追溯”是这个项目愿意被复用的前提。

`Atlas` 与 `Project Harness` 为项目名称，依 Apache-2.0 第 6 条，本许可不授予商标使用权。

---

<p align="center">
  <b>Atlas</b> — 让 AI 编程拥有真正的工程确定性。<br>
  Built with rigor. Governed by machines.
</p>
