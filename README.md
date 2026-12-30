# Atlas — AI 编程的 Project Harness

<p align="left">
  <a href="https://www.npmjs.com/package/atlas-project-harness"><img src="https://img.shields.io/badge/version-0.7.0--beta.11-blue.svg" alt="Version" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg" alt="License" /></a>
  <a href="https://github.com/sunwenzhe-git/atlas/actions/workflows/tests.yml"><img src="https://github.com/sunwenzhe-git/atlas/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests on main" /></a>
  <a href="https://sunwenzhe-git.github.io/atlas/"><img src="https://img.shields.io/badge/docs-VitePress-green.svg" alt="Docs" /></a>
</p>

**Agent 写完代码，团队怎么知道需求真的交付了？** Atlas 把需求、验收标准和验证记录放进 Git 仓库，让你能从一条需求追到改了哪些文件、谁审过、哪些行为实际测过。换个 Agent 或开新会话，也能从仓库接着做。

比如，用户改完昵称，看到了「保存成功」。如果刷新后还是旧昵称，这个功能就没交付。用 Atlas，你可以在动手前写清「刷新后仍显示新昵称」，把它关联到真实应用上的测试，再看执行结果和人工评审记录。

[快速开始](#快速开始) · [官网](https://sunwenzhe-git.github.io/atlas/) · [什么是 Project Harness](https://sunwenzhe-git.github.io/atlas/concepts/project-harness) · [更新日志](CHANGELOG.md) · [English](README.en.md)

## 快速开始

需要 **Node.js 18+、Python 3.10+**。在目标 Git 仓库根目录打开终端。只有用内置浏览器运行器做端到端测试（E2E）时，才需要项目提供 Playwright 和浏览器。

```bash
npm install -g atlas-project-harness
atlas init
```

首次交互安装时，回车把产品文档放在 `product/`。如果团队已有 `docs/` 目录，可用 `atlas init --assets-root docs` **代替**上面的 `atlas init`。选择保存在 `atlas.config.yaml`。前后端分属独立 Git 仓库时，先看[多仓接入指南](https://sunwenzhe-git.github.io/atlas/guide/solution)。

**`atlas init` 只把工具装进项目。** 接下来，在能读取项目技能的 Coding Agent **对话里**选一个入口，不要把斜杠命令粘进终端：

| 项目情况 | 对 Agent 说 | 结果 |
|---|---|---|
| 已有代码 | 「帮我把这个项目接入 Atlas」或 `/atlas-apply adopt` | 盘点现有结构，记录各业务域的基本规则，不为旧页面批量补写历史用例 |
| 全新项目 | 「按 Atlas 建立新项目基线」或 `/atlas-apply all` | 依次建立结构、产品事实和验收用例 |

和 Agent 核对 `product/stack-profile.yaml` 中的应用路径、角色和适配器。完成首次接入（开户）后，回到**终端**检查：

```bash
atlas check --fast
```

如果看到「已装配 · 待开户」，先检查画像是否还留着占位符、`product/facts/` 和 `.atlas/spec/structure/` 是否已有内容。**快速检查不运行 E2E**；`SKIP` 表示没执行，`N/A` 表示不适用。详见[首次检查与排错](https://sunwenzhe-git.github.io/atlas/guide/quick-start)。

## 跟一条需求走完流程

在 Agent 里说：「按 Atlas 做昵称编辑。保存后刷新个人资料页，仍要显示新昵称。先和我确认验收标准。」

| 步骤 | 你和 Agent 做什么 | 在哪里看结果（默认路径） |
|---|---|---|
| 1. 确认需求 | `atlas workflow requirement` 创建候选稿，核对范围、验收标准和受影响的业务域后再确认 | `product/requirements/profile-name/requirement.md` 与条目表 `items.md` |
| 2. 建卡与派工 | `plan --requirement` 引用已确认的需求，`dispatch` 按任务路径整理上下文。实现前由 Agent 用 `atlas-apply` 判断哪些规则和用例需要调整 | `.atlas/tasks/PROFILE-01/dispatch.md` |
| 3. 实现与验证 | Agent 编写业务代码。运行项目测试和适用的 E2E，刷新结构事实，暂存本次改动 | 项目测试输出、`product/e2e/e2e-index.md`、`git diff --cached` |
| 4. 独立审查与收口 | `atlas workflow verify` 审查暂存区；处理审查意见后用 `finish` 核对证据、归档任务 | 审查报告、`.atlas/tasks/archive/` 和需求状态 |

**审查通过不等于测试通过。** `verify` 默认不跑项目测试，可用 `--check-cmd` 显式指定。使用会话审查时，首轮「待审」表示已生成派工包，需要独立审查者返回结果后复跑。需求变更收口时，确认稿和新增条目并回原需求，读者不必自己拼接变更历史。

[逐步命令示例](https://sunwenzhe-git.github.io/atlas/guide/quick-start#first-task) · [独立审查](https://sunwenzhe-git.github.io/atlas/concepts/review) · [产物目录与生命周期](https://sunwenzhe-git.github.io/atlas/concepts/layout)

## Atlas 管什么

**Agent Harness** 管模型如何调用工具、使用上下文、执行任务。**Project Harness** 管项目里长期有效的约定和验收证据。Atlas 提供后者：它配合你的 Coding Agent 工作，业务实现由 Agent 和开发者完成，产品取舍和最终体验由人确认。

Atlas 把项目知识分成三类，避免直接把「代码现在怎么做」当成「产品就应该这么做」：

| 问题 | 资产 | 默认位置 |
|---|---|---|
| 代码现在有什么？ | **结构事实**：应用、路由、接口、模型与测试清单 | `.atlas/spec/structure/` |
| 产品应该怎么表现？ | **产品事实**：跨需求长期生效的业务规则与验收标准（AC） | `product/facts/` |
| 如何验证行为？ | **验收用例**：按页面组织的用例、总索引、脚本和评审记录 | `product/e2e/` |

`atlas-apply` 是串联这三类资产的**会话技能**。除首次接入的 `adopt` 和 `all` 外，`/atlas-apply PROFILE-01` 处理单张任务卡，`/atlas-apply backfill` 回填已裁决的修订。纯后端项目可以用[后端测试与 AC 对账](https://sunwenzhe-git.github.io/atlas/guide/backend-test)，无需造一个界面来验收。

### 看一次真实验收

准备好用例和脚本，启动测试环境中的应用，在项目根目录运行 `atlas console`，打开 [本地评审控制台](http://127.0.0.1:4190)。

<p align="center">
  <a href="https://sunwenzhe-git.github.io/atlas/innovations/e2e-console"><img src="docs/images/e2e-console.png" alt="Atlas E2E 用例评审控制台：选择用例、查看执行结果并记录人工评审" width="100%" /></a>
</p>

先看一条核心流程：脚本在可见的浏览器中操作，人观察交互和结果。脚本通过后才能勾选人工评审，点击「提交」才写入评审账本。用例的操作步骤或预期结果变化时，控制台会提示重审。人工评审记录不能替代新代码上的回归测试。

### 检查能告诉你什么

| 你关心的问题 | Atlas 提供的证据 | 边界 |
|---|---|---|
| 「保存成功」能证明写入了吗？ | [结果断言](https://sunwenzhe-git.github.io/atlas/innovations/assertions)检查刷新或重新读取后的业务结果 | 只看到提示、弹窗关闭，不足以证明持久化 |
| 控件都在，位置对吗？ | [版面结构断言](https://sunwenzhe-git.github.io/atlas/innovations/visual-skeleton)测量已声明区块的相对位置 | 不能替人判断页面是否好看、交互是否顺手 |
| 改了公共组件，哪些页面可能受影响？ | [语义透镜（FRAS）](https://sunwenzhe-git.github.io/atlas/innovations/code-graph)从项目维护的 `cognition.fras` 反查一跳依赖 | 未维护时为 `not_ready`，不表示没有影响。旧画像的 `graph:` 会被校验器拒绝 |
| 审查者有没有漏看文件？ | 对照应审和实审清单、检查任务范围外的改动 | 任务审查针对整个暂存区，不能代替分支范围的 `atlas review` |
| 校验规则本身可靠吗？ | [变异证明](https://sunwenzhe-git.github.io/atlas/innovations/mutation-proving)用已知错误验证规则能否发现问题 | 一条规则只覆盖它实际检查的条件 |

## 常用命令

| 终端命令 | 用途 |
|---|---|
| `atlas workflow status` | 查看任务流转状态 |
| `atlas workflow progress --unit PROFILE-01` | 查看一张卡的派工、暂存、审查和覆盖进度 |
| `atlas check --fast` | 快速检查项目资产、结构漂移和装配状态 |
| `atlas check` | 同时按项目配置检查 E2E；使用真实应用时先启动测试环境 |
| `atlas upgrade` | 升级正在运行的全局 CLI；`--tag beta` 指定 beta 标签 |
| `atlas update` | 在每个项目中刷新 `.atlas/` 和技能入口，沿用原资产根 |

`upgrade` 和 `update` 都可先加 `--dry-run` 预览。支持 Linux、macOS 和 Windows（原生 PowerShell / CMD 为 beta，也可用 Git Bash）。[CI](.github/workflows/tests.yml) 覆盖 Ubuntu、Windows Git Bash 和 Windows 原生环境，macOS 由本地全量测试覆盖。

## 深入了解与参与

- **工作原理**：[核心架构](https://sunwenzhe-git.github.io/atlas/concepts/architecture) · [编排技能](https://sunwenzhe-git.github.io/atlas/concepts/apply) · [技能与 Agent](https://sunwenzhe-git.github.io/atlas/ecosystem/skills) · [门禁总览](https://sunwenzhe-git.github.io/atlas/gates/iron-gates)
- **选型与接入**：[框架横评](https://sunwenzhe-git.github.io/atlas/guide/comparison) · [存量项目](https://sunwenzhe-git.github.io/atlas/guide/legacy-adoption) · [多仓协作](https://sunwenzhe-git.github.io/atlas/guide/solution) · [上下文工程](https://sunwenzhe-git.github.io/atlas/guide/token-engineering)
- **为什么关注交付**：[NBER 工作论文 35275](https://www.nber.org/papers/w35275) 分析了超过 50 万名 GitHub 开发者的数据。研究估算，自主编码 Agent 对提交量的累积影响约为 +240%，对实际发布量则约为 +30%。这项研究讨论的是行业现象，不是 Atlas 的效果评估。
- **参与贡献**：[提交问题](https://github.com/sunwenzhe-git/atlas/issues)时附上最小复现和预期结果。文档修正可直接提 PR；流水线、契约和门禁变更请先读[贡献指南](CONTRIBUTING.md)与 [RFC 模板](proposals/TEMPLATE.md)。

### 社区交流

[加入 Atlas 钉钉交流群](https://qr.dingtalk.com/action/joingroup?code=v1,k1,wnhPdhM5jGAW/bvbixua4P0eUPQGBoodsrdcpLeOEG1uRVJIwrSsXmL8oFqU5ajJ&_dt_no_comment=1&origin=1)，交流项目接入、验收用例和工作流实践。

<img src="docs/images/atlas-dingtalk-group.png" alt="Atlas 钉钉交流群二维码" width="220" />

## 许可与署名

- 代码、脚本、模板、校验器：[Apache-2.0](LICENSE)。分发时请保留 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)，修改过的文件请标注。
- 文档与规范正文（`docs/`、`rings/`、`skills/` 中面向人的说明性文字）：[CC BY 4.0](docs/LICENSE)。复制、改编、商用都需署名并附原文链接。
- 引用本项目：见 [CITATION.cff](CITATION.cff)。`Atlas` 与 `Project Harness` 为项目名称，Apache-2.0 第 6 条不授予商标使用权。

如果采用 Atlas 的 Project Harness 方法论，欢迎在 README 或关于页面注明来源。这是署名请求，不是额外的许可条款：

> 本项目的工程治理思路来自 **Atlas — Project Harness 工作流治理引擎**：<https://github.com/sunwenzhe-git/atlas>
