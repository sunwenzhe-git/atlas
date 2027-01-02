# 快速开始：从安装到第一条需求

首次使用分三步：**在终端安装工具 → 在 Agent 对话里建立项目基线 → 回到终端检查**。已完成接入？直接看[第一条需求](#first-task)或[升级与更新](#update)。

::: tip 多个独立 Git 仓库？
如果前端、后端分别有自己的 `.git`，请先看[多仓接入](/guide/solution)。不要把父目录当成一个普通应用来初始化。单仓里有多个应用，仍按本页操作。
:::

## 1. 在终端安装 {#install}

准备 **Node.js 18+、Python 3.10+ 和 Git**。Windows 原生 PowerShell / CMD（beta）可用 `py -3` 或 `python`，不要求安装 Git Bash。只有使用内置浏览器运行器时，项目才需要提供 Playwright 和浏览器。

在项目根目录运行：

```bash
npm install -g atlas-project-harness
atlas version
atlas init
```

首次交互安装时，按回车使用默认资产根 `product/`。如果产品文档统一放在 `docs/`，把最后一行**换成** `atlas init --assets-root docs`。选择会写入 `atlas.config.yaml`；下文所有 `product/` 路径都以默认值为例。

看到「装配完成」，说明工具已就位。此时 `product/stack-profile.yaml` 还是草稿，**项目基线尚未建立**。

::: details 安装改了哪些文件？哪些要进 Git？
- `.atlas/` 保存工具、模板、校验器和契约。装配副本可用 `atlas update` 刷新；`.atlas/spec/`（结构和项目约定）与 `.atlas/tasks/`（任务和证据）是项目自己的内容，要随仓库提交。
- `atlas.config.yaml`、资产根里的项目文档和 `AGENTS.md` 中的 Atlas 指引也要随项目保留。安装器按项目情况处理测试配置和 Pi 扩展。
- 项目技能装入已存在的 `.agents/skills/`、`.claude/skills/`、`.codex/skills/`；未找到这些目录时默认创建 `.agents/skills/`。`atlas-reviewer` 是单独的只读审查者配置。
- 若项目没有 `.gitignore`，安装器只提示建议；已有自定义 `.atlas` 规则时也不会替你改写。检查 `git status`，确保没有忽略 `spec/` 和 `tasks/`。默认建议为：

```text
.adapter-out/
.atlas/*
!.atlas/tasks/
!.atlas/spec/
```
:::

## 2. 在 Agent 对话里首次接入 {#adopt}

用支持项目技能的 Coding Agent 打开同一个仓库。下面两个入口**只选一个**。`atlas-apply` 是会话技能，不是终端里的 `atlas apply` 命令。

| 你的项目 | 在对话里输入 | 会得到什么 |
|---|---|---|
| 已经有代码 | `/atlas-apply adopt` | 盘点现有结构，记录各业务域的基本产品事实；不为老页面批量补写历史用例。见[存量项目接入](/guide/legacy-adoption) |
| 从零开始 | `/atlas-apply all` | 依次建立结构事实、产品事实和端到端验收用例（E2E） |

如果宿主不显示斜杠菜单，也可以直接说：「请用项目里的 `atlas-apply` 技能接入这个已有项目。先和我核对技术栈画像，再建立基线。」

核对 `product/stack-profile.yaml` 时，重点看以下几项：

| 字段 | 怎么核对 |
|---|---|
| `origin` | 已有项目用 `adopt`，新项目用 `greenfield` |
| `apps[]` | 每个应用都要有 `name`、相对项目根的 `path`、`kind` 和 `role` |
| `kind` / `role` | 类型为 `frontend`、`backend`、`fullstack` 或 `mobile`。当前实现用 `landing`，只作参考的旧实现用 `legacy`；存量项目不等于 `legacy` |
| `adapters` | 检查路由、接口、模型和测试各自的提取方式。`null` 表示该项没有自动提取，需由 Agent 维护 |
| `e2e` | 要跑浏览器用例时，确认运行器、依赖目录和测试环境地址。纯后端可看[后端测试接入](/guide/backend-test) |

## 3. 回到终端检查 {#check}

```bash
atlas check --fast
```

先看每一行，再看末尾的「当前阶段」和「建议下一步」。`ok` 表示这一项检查通过，`WARN` 提醒你核对，`FAIL` 会让检查以退出码 1 结束。`SKIP` 表示没执行，`N/A` 表示不适用。

| 看到的结果 | 下一步 |
|---|---|
| 「已装配 · 待开户」，`validate_stack_profile` 指出无效的 `kind` / `role` | 回到 Agent 核对画像。若刚安装，出厂占位符还没替换；不必重装 |
| `validate_facts` 提示缺 `product/facts/facts.md` | 检查资产根是否正确，按第 2 步继续建立产品事实。只有空目录不算完成接入 |
| `validate_structure` 跳过，提示缺 `_meta.json` | 检查 `.atlas/spec/structure/` 是否已有结构基线，让 Agent 完成结构盘点 |
| E2E 显示 `N/A` 或 `SKIP` | 看行内原因。存量项目刚接入时可能还没有用例；有验收要求时，必须另查实际执行结果 |

`--fast` 不运行 E2E。要验收浏览器行为，先准备好用例、脚本、依赖和隔离的测试环境，启动应用，再运行 `atlas check`。想看一条用例如何操作，用 `atlas console` 打开[评审控制台](/innovations/e2e-console)。这两种检查都不能替代项目自己的单测或集成测试。

## 4. 跟一条需求走一遍 {#first-task}

日常可以直接告诉 Agent：「按 Atlas 做昵称编辑。验收标准是保存后刷新个人资料页仍显示新昵称。先和我确认本次范围。」以下是底层操作，方便你核对进度或手动接手，**不是一组要连续粘贴执行的命令**。

### 创建候选稿，确认要改的行为

```bash
atlas workflow requirement --slug profile-name --text "修改昵称后，刷新个人资料页仍显示新昵称。"
```

这会在 `product/requirements/profile-name/` 创建确认稿 `requirement.md` 和条目表 `items.md`。`profile-name` 是需求目录名，下面的 `PROFILE-01` 是领取这条需求的任务卡 ID。

1. 和 Agent 核对范围、验收标准、受影响的业务域（`affected_domains`）与「按域变更 delta」（每个域具体改了什么）。先核对已有产品事实，不要把拟议行为当成现状。
   新稿预填零写回：`affected_domains` 留空、`affects_global_fact` 为「否」、`fact_snapshot` 为「无」，「按域变更 delta」节单独一行「无」。核对确无产品事实变更时保留，并跳过第 3 步。有变更时填域名及对应的变更表。旧稿缺 `affected_domains` 时 `plan` 只提醒，必须写回的最后一张卡会在归档前检查。请补齐字段和变更节，暂存后重新 `verify`、`finish`。已有该键但写回字段或变更节不完整，先修稿再建卡。
2. 确认后把 `requirement.md` 中的 `**状态**：候选` 改为 `**状态**：已确认`。候选稿不能建卡。
3. 对本例中受影响的域，确保其产品事实已提交且与 `HEAD` 一致，再登记事实快照。该命令会更新并暂存确认稿，以便收口时判断基线是否变化。

```bash
atlas workflow fact-snapshot --requirement product/requirements/profile-name
```

### 建卡、领取条目、准备实现

```bash
atlas workflow plan --unit PROFILE-01 --requirement product/requirements/profile-name
```

`--requirement` 引用需求落点，不能传一段说明文字。打开 `.atlas/tasks/PROFILE-01/requirement-items.md`，核对从 `items.md` 自动预填的条目（默认单卡全领，拆卡按组领取），例如来源 `product/requirements/profile-name#R-01`，表里只写领取引用，不用手填数量。单卡只领部分条目时，同步调整 `requirement-items.md` 和 `coverage-matrix.md`。无拆分声明时，重跑 `plan` 会保留已有两表；`items.md` 新增的条目也要自行核对归属。再生成派工单：

```bash
atlas workflow dispatch --unit PROFILE-01
```

查看 `.atlas/tasks/PROFILE-01/dispatch.md`。实现前让 Agent 执行 `/atlas-apply PROFILE-01`，核对受影响的规则和用例。这个例子要验证的是刷新后读到的昵称，而非「保存成功」提示是否出现。

### 验证改动，再交给独立审查者

完成实现后，跑项目测试和适用的 E2E，补齐任务卡 `coverage-matrix.md` 中条目与验证证据的对应关系。先用 `git add` 暂存本次实现，再刷新结构事实（Windows 可用 `python` 替代 `python3`）：

```bash
python3 .atlas/scripts/refresh_structure.py --root . --chain
```

核对刷新结果，把要随代码提交的结构事实文件一起暂存。结构基线比对暂存代码，不要求单独提交账本；若有键级漂移，核对后再用 `--chain --advance-baseline` 明确确认。**审查范围是整个暂存区**，先核对清单：

```bash
git diff --cached --stat
atlas workflow verify --unit PROFILE-01
```

- `verify` 默认不跑项目测试。需要把确定的测试命令并入审查时，用 `--check-cmd`，例如项目确实提供 `npm test` 时可加 `--check-cmd "npm test"`。
- 会话执行器首次返回「待审」时，把 `review-request.md` 交给独立的子 Agent，只审不改；按派工包返回 `cli.json` 后复跑 `verify`。详见[独立审查](/concepts/review)。
- 用 `atlas workflow progress --unit PROFILE-01` 查看本卡领取表中不同的条目 ID 数，以及覆盖表的缺行、非法值和待解决项。路径命中、表格填齐均不能证明业务验收通过。`--json` 中 `matrix.columns` 的 `filled` 只统计非空且不含 `UNRESOLVED` 的格子。
- 进行中的任务，`progress` 还会整理证据位置：本卡领取条目原文摘录、卡上验收标准的定义位置与关联用例、已有暂存改动、历史检查和审查报告路径。`--json` 在原有字段之外新增 `evidence`。条目与验收标准不按顺序配对；重复或缺失定义、跨节点或越界引用不会自动匹配；用例索引状态和历史检查不是本次代码的执行结论，本次 E2E 执行固定标为 `unverified`。列表按组限长（每组最多展示 8 项），省略项会单独计数，完整内容仍查原文件。
- 任务完成后，`progress` 分开显示归档状态和本卡上次交付记录。其他任务可能已推进需求，请先核对需求正文；E2E 索引许可不能证明本次实际执行过用例。

::: warning 审查报告是 PASS，但测试失败了？
以这次核验的完整结果为准。比如 `npm test` 失败，先修复问题，核对暂存区，再带上原命令重跑 `atlas workflow verify --unit PROFILE-01 --check-cmd "npm test"`。省略测试命令重跑，不能证明失败的测试已经通过。见[审查与检查结果怎么读](/concepts/review#verification-results)。
:::

核验通过、适用的验收完成后再收口：

```bash
atlas workflow finish --unit PROFILE-01
atlas check --fast
```

收口后核对需求状态和产品事实的写回结果。已收口的需求变更并回原需求目录的确认稿和条目表。

- **审查内容已变化**：未归档卡重新 `verify` 后再 `finish`。卡已归档且需求写回受阻时，暂存修订，按 `verify` 或 `finish` 提示用 `atlas review --unit PROFILE-01 --staged --round <下一轮>` 复审，再 `finish`。不要手动移动归档卡。
- **写回时暂存失败**：用 `git status`、`git diff` 和 `git diff --cached` 区分未暂存内容与已暂存内容。先解决索引冲突，保留重试期间的人工修改，再按错误提示重试。文件出现在工作区不等于已经暂存成功。

::: details 一条需求要拆成多张任务卡怎么办？
在同一需求目录的 `split.md` 中写表 `| 组 | 条目 | 依赖 | 标题 |`。条目引用本节点 `items.md` 的 ID，依赖写组 ID，空或 `—` 表示独立。再运行 `plan`：两组及以上生成 `PROFILE-01-01`、`PROFILE-01-02` 等卡；只有一组仍用原卡 ID。检查未分组条目的警告。

共用暂存区时，先完成所有改动并统一暂存，再按 `verify A → finish A → verify B → finish B` 交错收口（前提：其它卡代码一并暂存；交错期不再改动已暂存文件；每次 verify 按派工单「审查范围」把暂存候选纳入实审，覆盖整个暂存区）。各卡要独立实审或一边推进另一张卡时，用独立工作树：在主工作树用 `atlas workflow worktree init --name profile` 创建独立工作树；分支完成并提交后，回主树用 `atlas workflow worktree merge --name profile` 合并——`merge` 自带合并前基线快检与合并后 `atlas_check --fast`，仅对本次合并新引入或加重的失败退出 1 并给出撤销合并建议；合并前已存在且未变化的存量失败逐条列出但不退出 1、不给撤销建议（`--no-check` 可跳过）。
:::

## 升级与更新 {#update}

| 目的 | 先预览 | 确认后运行 |
|---|---|---|
| 升级当前生效的全局 CLI | `atlas upgrade --dry-run` | `atlas upgrade`，或用 `atlas upgrade --tag beta` 指定标签 |
| 刷新某个项目的工具和技能 | `atlas update --dry-run` | 在该项目根目录运行 `atlas update` |

两步作用范围不同。全局升级不会逐个改写你的项目；项目更新沿用 `atlas.config.yaml` 中的资产根。若机器上有多份 CLI，先看预览列出的实际安装位置，避免用 `sudo` 再装一份。升级前可查[更新日志](/guide/changelog)。
