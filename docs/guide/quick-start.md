# 30 秒快速上手

Atlas 采用现代化的一键全局 CLI 机制，内置自建任务执行层（`atlas workflow`），你可以在任何新老项目中以极简命令启动。

---

## 1. 依赖环境准备

在开始之前，请确保你的开发环境满足以下要求：

* **Node.js 18+**（CLI 运行环境）
* **Python 3.10+**（核心校验器与生成引擎）
* **Playwright**（E2E 测试运行器：Node 版，由项目 `node_modules` 提供）

---

## 2. 全局安装 CLI 与项目初始化

在你的终端中执行：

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

首次 `atlas init` 会询问**项目级资产根**（回车 = 默认 `product/`），也可用 `--assets-root` / `--adr-dir` 非交互指定；选择写入项目根 `atlas.config.yaml`（git 跟踪）。`atlas update` 只读该配置，不重新询问或换根。

**`.atlas/` 里哪些要提交**：`atlas init` 会往项目已有的 `.gitignore` 追加一条默认规则——`.atlas/*` 忽略，但放行 `.atlas/tasks/` 与 `.atlas/spec/`。被忽略的是**装配包**（契约、校验器、模板，`atlas update` 会整包刷新，不需要进仓库）；**要提交的是 `.atlas/spec/`（结构事实）和 `.atlas/tasks/`（任务账本）**——它们和资产根下的产品事实一样随项目变化，其中域清单、项目约定和收口证据无法从代码重新生成。不提交的话，同事克隆后会缺这些文件，结构刷新与收尾检查都会按「未开户」跳过。有两种情况 Atlas 不会替你写这条规则：项目没有 `.gitignore`（不首创，只在报告里给出建议行），或你已写过自己的 `.atlas` 规则（以你的为准）——这两种情况请自行确认 `spec/` 与 `tasks/` 没被忽略。

### `atlas init` 会自动为你完成什么？

**四样主件**（atlas 与宿主执行器之间的全部耦合面）：

1. **整包镜像**：把契约、环文档、校验器、模板、适配器整包复制到项目 `.atlas/`（日后所有规则与机器校验的唯一正本；skill 与文档都指回这里，不存第二份）；
2. **下发专用 Skills 瘦桩**：按探测到的平台目录（`.agents/skills/`、`.claude/skills/`、`.codex/skills/`）各装一份轻量入口——`atlas-structure`、`atlas-facts`、`atlas-e2e`、`atlas-apply`、`atlas-grill`、`atlas-design-review`、`atlas-ablate`。桩本身不装规则，第一步就指回 `.atlas/`；
3. **建立执行层骨架**：`.atlas/tasks`、`.atlas/spec/structure`、`.atlas/spec/conventions`；并做项目接线（`AGENTS.md` 指针 / 测试配置 / `.gitignore` / pi 扩展，幂等）；
4. **只读审查 Agent**：*（pi 宿主）*`.pi/` 下落地并登记 `/atlas` 控制台扩展（`/atlas status` 报**开户态**——「装配 ≠ 开户」，非 pi 项目不创建 `.pi/`），并下发 `atlas-reviewer` 只读审查者配置（工具集不含写文件与 bash）。结构事实刷新**无钩子**（D205 退役 `after_archive`）：收口后显式跑 `refresh_structure.py --chain`，finish 时没刷新就退回，拒收没刷新的收口。

**两步卫生件**：清理历史遗留 / 已退役的 skill；建资产根骨架（默认 `product/`；由 `atlas.config.yaml` 解析，已有内容永不覆盖）。

### 升级与更新机制（Update & Upgrade）

Atlas 支持两层解耦的平滑升级机制：

1. **升级全局 CLI（`atlas upgrade`）**：  
   当 Atlas 官方发布了新版本时，`upgrade` 会安装到**当前正在运行的那份**所在的 npm prefix（不是 npm 默认 prefix）：
   ```bash
   atlas upgrade              # 自动升级至 latest 标签（只动正在运行的那份）
   atlas upgrade --tag beta   # 升级至指定标签（如 beta）
   atlas upgrade --dry-run    # 仅预览目标 prefix 与安装命令
   ```
   > 机器上若有两份安装（例如用户 prefix 与 `/usr/local`），它会先打印两份路径、标明生效的那份，只升级生效的那份；目标目录不可写时会退出并给非 sudo 处置——**不要用 `sudo npm install -g`**，那会多出一份系统安装。

2. **刷新项目内工程线束（`atlas update`）**：  
   升级全局 CLI 后，进入你的项目目录，一键安全刷新 `.atlas/` 资产与平台 Skills 瘦桩：
   ```bash
   cd your-project
   atlas update               # 安全刷新当前项目工程线束与平台 Skills
   atlas update --dry-run     # 预览更新改动，不实际写入
   ```
   > 🛡️ **安全保证**：`atlas update` 会刷新 `.atlas/` 核心契约、校验器、模板、项目接线与平台 Skills 瘦桩，并重新对账生成 `.atlas/VERSION` 版本戳；你的业务资产（如 `<资产根>/stack-profile.yaml`（默认 `product/stack-profile.yaml`）、已编写的 E2E 用例与领域规格等）受到严格保护，绝不覆盖。

---

## 3. 核对技术栈画像 (`<资产根>/stack-profile.yaml`，默认 `product/stack-profile.yaml`)

安装完成后，项目根目录会生成一份技术栈画像草稿。**不用你手改**：首跑开户时 Agent 会带着你逐项核对（`origin` / `apps` / `role` / `adapters`）后落盘。出厂草稿含占位符，未替换占位符前 `atlas check` 必有门禁 FAIL —— 这是 fail-closed 的预期行为，不是装坏了：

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

> `apps[]` 的 `name` / `path` / `kind` / `role` 四项为**必填**（缺一即被 `validate_stack_profile` 判 FAIL），`origin` 只有 `greenfield` / `adopt` 两个取值。

---

## 4. 怎么快速使用？（大白话五场景）

Atlas 完全做到了**“日常全自动，低频全靠大白话”**：

### 场景 A：存量老项目首次接入（最常用）
唤起技能（确定性入口）：
```text
/atlas-apply adopt
```
也可以只说一句大白话，让 Agent 自己选模式：
```text
“帮我把这个项目接入 Atlas 工作流”
```
无论哪种入口，Agent 都会扫描现有代码拓扑，建立应然资产起点（不瞎猜老业务用例，只登记基线），并在开户前与你核对画像草稿、把占位符换成真实路径。

> ⚠️ **装配 ≠ 开户**：`atlas init` 只装配线束（`.atlas/`、资产根骨架（默认 `product/`）、AGENTS.md 指针）。**开户产物是 `<资产根>/facts/`（旧仓 `prd/`） 与 `.atlas/spec/structure/` 的内容**——两者为空就是尚未开户。所以「已经装过 atlas」不代表已接入：若 Agent 回你「已接入」或反问「是不是接过了」，直接敲 `/atlas-apply adopt`（开户按产物存在与否断点续跑）。

> 完整流程、为什么存量页面不会把门禁刷红、后端项目的补充配置，见 [存量项目接入指南 (adopt)](/guide/legacy-adoption)。

### 场景 B：全新空白项目立项
唤起技能：
```text
/atlas-apply all
```
或对 Agent 说：
```text
“跑一下三环全量构建，建立应然基线”
```
Agent 全量串行初始化 `structure → facts → e2e`。

### 场景 C：日常迭代提需求（100% 自动无感）
你**无需手工拼装校验流程**，只需先建需求落点再创建任务（如 `atlas workflow requirement --slug opt-01 --text "优化配音列表"` → 置 `**状态**：已确认` → `atlas workflow plan --unit OPT-01 --requirement product/requirements/opt-01`）：
* 工作流在 Phase 1.6 **自动调度 Agent 执行** `atlas-apply <需求ID>` 技能完成应然资产编译；
* 需求要拆成多张**互相独立**的任务卡时，在需求节点写拆分声明 `split.md`（与 `requirement.md` / `items.md` 同目录；表 `| 组 | 条目 | 依赖 | 标题 |`，条目列只写本节点 `items.md` 的条目 ID，依赖列写组 id、空 / `—` 表示独立可并行），再跑 `atlas workflow plan --unit <ID> --requirement <落点>`：≥2 组生成 `<ID>-01..NN` 平级卡、1 组仍是 `<ID>` 单卡，每张卡预填该组 `requirement-items.md` 领取引用行；幽灵 ID / 跨节点 ID / 依赖成环等直接报错（exit 2），条目未被任何组引用只 WARN；AC 写进组标题（`AC-<DOMAIN>-NNN` 且已沉淀产品事实）；重跑 plan 按当前声明重写机器行并保留人工行，改动了已推进卡的依赖、标题或拆分组时命令行会 WARN 提示；不再生成的纯机器骨架子卡默认只报告、不删除，确认后加 `--prune-orphans` 清理；
* 需求写完收口时，显式跑 `refresh_structure.py --chain` 刷新最新代码事实（无钩子，finish 时没刷新就退回，拒收没刷新的收口）；多张卡并行时收口次序固定：全部写完 → 统一暂存 → 逐卡交错 `verify A → finish A → verify B → finish B`（别先全量 verify 再逐个 finish——变更/缺陷节点会被自动暂存的产物判 `scope_stale`），每张卡 verify 审的是**整个暂存区**（`review_scope.files` 含其他卡改动，门不拦，全绿不等于只审过本卡；卡自带 `paths` / 覆盖矩阵才把审查对到本卡）。

任务做到一半想看进度，跑 `atlas workflow progress --unit <任务ID>`（只读探针：聚合派工 / 暂存改动 / 审查轮次 / 覆盖矩阵四格，不写盘不改状态）。注意「命中」只是路径级存在性而非内容级证据，验收结论仍以 `verify` 与审查报告为准。

### 场景 D：一键体检与门禁自检
随时可在终端跑一条命令检查全项目应然资产与门禁状态（`--fast` 为秒级轻量体检，仅跑静态校验器与生成物新鲜度；默认模式还会跑出厂测试与浏览器真跑）：
```bash
atlas check --fast
```

### 场景 E：启动可视化 E2E 控制台
在终端敲入一行命令，立刻拉起本地有头慢动作控制台：
```bash
atlas console
```

### 场景 F：多仓产品（solution，Phase 1）
当产品由多个独立 git 仓组成时，不要在父目录直接 `atlas init`；用 solution 层做只读整合：

```bash
# 在父目录（solution 根）执行；Phase 1 只支持 federated
atlas solution init --name <方案名> --member web=web --member api=api
# 已有成员资产时自动识别
atlas solution adopt --name <方案名>
# 只读查看 / 对账 / 检查 / 锁定
atlas solution status
atlas solution diff
atlas solution check
atlas solution lock --update
```

- 父级 `init` 只建立 `atlas.solution.yaml`、首版锁（成员齐全且不在 detached HEAD 时）与父级产品事实骨架；不迁移成员资产，`unified` 属 Phase 2。

完整的玩法说明（职责矩阵 / 成员开户 / 第一条跨仓需求 walkthrough / 需求路由 / 日常锁维护）见 [多仓接入玩法](./solution.md)。
- solution 根需先 `git init`（成员目录保持 untracked、不 ignore）；`atlas solution check` 在根非 git 时会 WARN。
- 成员仓保持独立、untracked 且不被 ignore；solution 根只跟踪 Atlas 资产、清单与锁。
- Phase 1 不搬移成员产品事实/结构/E2E，不做成员代码提交；`unified` 与成员代码提交属 Phase 2，`import`/`export` 属 Phase 3，多 host / 跨仓图谱等属 Phase 4 可选增强。
- CI 门禁用 `atlas solution check --strict`：锁须随父仓提交，流水线按锁逐成员 clone + checkout 后再跑（命令样例见 `shared/solution.md` §5.1）。
- ⚠️ 成员目录是 untracked：在 solution 根执行 `git clean -ffdx` 会删除整个成员工作区及未提交改动。
- 契约正文见 `shared/solution.md`。

跨仓需求派单（Phase 1 增量）：
```bash
# 在 atlas.solution.yaml 写 requirements[]（requirement_root 引用成员落点，scope 已废弃），并在 solution-facts.md 写 AC
atlas solution requirement create --id REQ-001 --text "父完整需求" --member web=@slice.md --apply
# 成员/父落点置 已确认 后建卡（旧跨仓卡原地 migrate）
atlas solution task create --requirement REQ-001 --apply
atlas solution task status --requirement REQ-001
```
`create` 默认 dry-run；`--apply` 只写成员 `.atlas/tasks`（`--no-start`，不自动领取），任务仍需成员自己 `atlas workflow plan`。
