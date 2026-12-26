---
title: 跨项目分发设计
description: Atlas 是独立工作流包（Git 仓库）+ 安装器，装进任意项目；核心不认任何框架，框架知识全部下沉到 stack-profile、适配器与语义透镜辅助层。
---

# 跨项目分发设计

> 用户的硬要求：**「我所有的项目都要用这一套工作流」**。因此 Atlas 核心、模板、校验脚本**不得包含任何具体框架名**——框架知识全部下沉到 `stack-profile`、适配器与语义透镜辅助层。
>
> 契约正文位于 `.atlas/shared/`，本页是设计依据。

---

## 一、包结构（独立 Git 仓库）

```text
atlas/
├── DESIGN.md                设计定稿（SSOT）
├── README.md
├── bin/                     npm CLI 入口（atlas init/update/check/...）
├── agents/                  只读审查者配置（atlas-reviewer）
├── extensions/              Pi 宿主扩展（extensions/pi.ts）
├── install.sh / install.py  装配到目标项目（整包装配，可重装、可升级，落 VERSION + MANIFEST）
├── _support/                单源内核支持库（模块加载 / profile 解析 / 用例块解析）
├── shared/                  三环与 apply 共享契约（唯一副本）
├── skills/                  平台装配单元（整目录副本，SKILL.md 自包含）
├── rings/                   各环执行契约：structure / facts / e2e（reference.md）
├── apply/                   跨环增量契约：reference.md（apply + adopt + all）
├── patches/                 装配期锚点补丁（见 §五）
├── scripts/                 执行层与工具脚本（workflow / check / impact_report 等）
├── templates/               stack-profile + prd / 结构 / 用例 / 控制台 / ADR 模板
├── adapters/                各栈事实抽取器与语义透镜辅助层
├── validators/              机器校验脚本
└── tests/                   源包回归测试（不随装配下发）
```

**共享契约 `shared/`（唯一副本）**：

| 文件 | 编码的规则 |
|---|---|
| `global-rules.md` | 无框架名 / 单一真相源 / 幂等 / 占位符 / 取证 / 确认门 / 生命周期 |
| `stack-profile.md` | profile 字段契约（`apps` / `adapters` / `e2e` / `backend_test` / `impl_review`；`graph` 段已移除）+ 适配器契约（名字 → 脚本解析） |
| `single-source.md` | 真相源登记（含迁移史） |
| `layout.md` | `product/` 布局与 role 语义 |
| `gates.md` | **门唯一总账**（对账平面 / 显式盲区 / 验证预算 / 假绿测试取证等级） |
| `closeout.md` | 人侧收口步骤 |
| `independent-review.md` | 独立审查骨架（多实例共用） |
| `solution.md` | 多仓方案层（Phase 1 federated）契约 |
| `frontend-reuse.md` | 实现期前端复用执行期程序契约 |

> `atlas init` 通过安装器 `install.py` 把工具装到目标项目的 `.atlas/`；项目技能按目录复制到宿主可读取的位置。

---

## 二、`stack-profile.yaml`（每项目一份）

核心只读它来认识项目。关键字段：

- `product`：产品名（项目级资产的归属维度）。
- `apps[]`：`name` / `path` / `kind`（frontend | backend | fullstack | mobile）/ **`role`**（`landing` → `structure/current/`；`legacy` → `structure/legacy/`）/ `stack`（自由文本，仅展示）。
- `graph`：**已移除**（外部 AST 图谱引擎 2026-11-19 退役，D202）——解析器不收该段，校验器检测到顶层 `graph:` 段（含 `graph: null`）即 **FAIL** 并提示删除；现行为语义透镜：两级 `cognition.fras` 业务说明反向 1-hop 反查，仅 `adapters/_graph.py` 允许接触。
- `adapters`：`routes` / `api` / `models` / `tests`，`null` = 未提供，该类别降级为 Agent 撰写。
- `e2e`：`runner` 缺省 `node-playwright`，支持 `external` | `hybrid`（非浏览器/外部靶场通道；`python-playwright` 已退役）；`cases_dir` / `index` / `scripts_dir`；`app_base_url`（未就绪 = 生成器报 `not_ready`）；`app_login` 子段；`seed` 子段（含 `mode: enforce | declare` 声明 / 发射解耦开关）；`e2e.external.targets[]`（`runner` 为 `external`/`hybrid` 时必填）。
- `impl_review`：实现代码独立审查配置。

**生成需用户确认**（会影响后续所有环）。

---

## 三、适配器与语义透镜辅助层

- 只做「代码 → 结构化事实」，**输出 JSON、不写文档**；只读、幂等、失败不产半成品。
- **按事实类别命名**（`routes` / `models` / `api` / `tests`），**框架识别收在适配器内部**；`--root` 传项目根、`--app` 传 app 名；域级类别按 app 各调一次，全局类别整项目一次。
- **语义透镜辅助层 `adapters/_graph.py`**：全线**唯一接触两级 `cognition.fras`（另兼容仓根 `aoci.code.txt`）的模块**，只做紧凑行解析与反向 1-hop 单跳反查（path 级、排序去重）；消费者 = `scripts/impact_report.py` 的 `aoci_candidates` 与 `_support/recall.py`。透镜行由采纳仓 AOCI 管线 / 人工增量维护，atlas 只读不产；未维护 ⇒ `impact_report` 退出码 3 `not_ready`。外部 AST 图谱（CGC）已于 D202 退役，cgc 兼容 shim 2026-12-08 删除。
- **契约正文唯一落在 `shared/stack-profile.md`**（含「名字 → 脚本」的解析顺序）。
- 无对应适配器的技术栈 → 该类别由 Agent 撰写，结构基线标注 `maintained_by: agent`。

---

## 四、安装器（装配到目标项目）

**两种等价入口**：CLI `atlas init`（首次装配）/ `atlas update`（安全刷新），或直接跑 `install.sh`。

- 前置检查：Node.js + Python 3.10+；无外部宿主执行器依赖。
- **整包 → `<目标>/.atlas/`**：`shared/` / `rings/` / `apply/` / `templates/` / `adapters/` / `_support/` / `validators/` / `patches/` / `scripts/` / `extensions/`。属包产物，默认刷新；出厂测试目录 `tests/` 自 RFC-20261114-01 起不装配。
- **装配版本戳 `.atlas/VERSION` + 基线 `.atlas/MANIFEST.json`**：装配时基于源包内容 sha256 合成 16 位摘要，落目标项目 `.atlas/VERSION`（含摘要、时间戳、源包绝对路径）与逐文件摘要基线 `MANIFEST.json`；由 `atlas check` 的「装配版本」门配对校验——源包变动或副本漂移后响亮 WARN 提示重新装配，杜绝静默滞后。
- **skill 副本**：每个 `skills/atlas-*/` 以整目录副本装到各平台 skill 目录（`SKILL.md` 为自包含正本，非瘦桩；副本随 `--update` 整体刷新）；并清理源包已无的退役 `atlas-*` 残留。
- **建骨架**：`.atlas/tasks`、`.atlas/spec/structure/{domains,global}`、`.atlas/spec/conventions` + `product/e2e/cases`（**不建** `product/prototype/`）；已有内容**永不覆盖**；`stack-profile.yaml` 已存在则保留。
- **项目接线**（幂等、可重放）：`AGENTS.md` 的 `<!-- ATLAS:START/END -->` 指针段 + extractor 测试配置 + `.gitignore` + pi 宿主扩展。
- 末尾**自检**：各环契约 / apply 契约 / skill 副本 / stack-profile / 执行层骨架 / 接线指针。

---

## 五、装配接线（`patches/`）

任务卡与派工单由 `atlas workflow plan` / `dispatch` 生成，**不再向宿主模板打补丁**。`patches/` 仅保留：

| 补丁 | 作用 |
|---|---|
| `project-wiring/` | `AGENTS.md` 指针段 + extractor 测试配置 + `.gitignore` + pi 宿主扩展（幂等） |

**执行层与跨环编排的分工**：任务卡承载需求 / AC / 范围，派工单承载按改动路径注入的最小上下文（命中 `paths:` 的结构事实、testid 薄桩与约定规范）；两者都**不内嵌** `atlas-apply` 的 apply 指令。跨环资产更新由 Agent 在实现前调用 `atlas-apply` 技能另行承接。

---

## 六、平台适配

至少覆盖 **Claude Code / opencode / Codex / Pi**：

| 平台 | skill 目录 | 备注 |
|---|---|---|
| Claude Code | `.claude/skills/` | |
| opencode | `.agents/skills/` | |
| Codex | `.codex/skills/` | 仅在目标项目已存在 `.codex/skills/` 时兼容同步（默认直接走 `.agents/skills/`）；另有 `.codex/agents/` 放子代理 |
| Pi | `.agents/skills/` | 走 extension + prompts |

- skill frontmatter 只用 `name` + `description`（触发短语写进 description）。
- 命名避开宿主/平台的保留名（`atlas-*` 之外的内置命名空间）。
- **skill 名 = `atlas-<环>`**：一个环一个 skill，各 description 只含本环触发词，**不设单入口 skill**。
- **非环 skill 例外**：`atlas-apply`（跨环编排）、`atlas-change`（需求变更/缺陷回推）、`atlas-grill` / `atlas-design-review`（决策压测与复核）、`atlas-onegate`（协作协议）、`atlas-ablate`（按需消融诊断）、`atlas-issue-fix`（维护者 issue 修复流程）不属于资产环，不受「一环节一 skill」约束；命名与装配方式不变。

---

## 七、需求级挂载（任务卡 + 派工单 + atlas-apply）

从任务卡到实现分三步：

1. `atlas workflow plan --unit <ID> --requirement <已确认的需求落点>` 写任务卡（`.atlas/tasks/<需求ID>/prd.md`：需求 / AC / 范围），不内嵌 `atlas-apply` 步骤；
2. `atlas workflow dispatch` 写 `dispatch.md`，按改动路径注入最小上下文（命中 `paths:` 的结构事实、testid 薄桩与约定规范），**不含** `atlas-apply` 的 apply 指令；
3. 跨环资产更新由 Agent 在实现前调用 `atlas-apply <需求ID>` 技能承接（三问门 → 影响面 → facts/e2e 增量 → 机器校验 → `.atlas/tasks/<需求ID>/atlas-apply.md`）。

理由：任务卡与派工单只承载确定性的需求与最小上下文；`atlas-apply` 是会话技能，不是执行层内嵌步骤。回归测试覆盖 plan / dispatch / 幂等与技能边界。

---

## 八、机器校验与命令面

**校验器（代表性清单）**：`validate_structure` / `validate_stack_profile` / `validate_facts` / `validate_testids` / `validate_e2e_index` / `validate_backend_abi_v2` / `validate_adr` / `validate_walkthrough`。

**脚本侧工具链**：`atlas_check`（项目检查：校验器 / 结构漂移 / 装配版本 / E2E 执行）、`refresh_structure`（事实区刷新）、`gen_e2e_scripts`（脚本派生）、`gen_testid_stub`（testid 薄桩）、`impact_report` / `impact_reconcile`（影响面预测与对账）、`pkg_digest`（装配版本摘要）、`backflow`（回灌助手）、`closeout_derive`（收口步骤派生）、`write_claim`（写面 claim 仲裁）、`mutation_proof`（变异证明）、`e2e_console`（评审控制台）。

**CLI 命令面**（`atlas <command>`）：

| 命令 | 作用 |
|---|---|
| `atlas init` | 一键初始化并装配到当前（或指定）项目 |
| `atlas update` | 安全刷新项目内的 `.atlas/` 工程线束与平台 Skills 副本 |
| `atlas upgrade` | 升级当前正在运行的那份 CLI（按它所在的 npm prefix 安装，不改另一份） |
| `atlas check` | 检查项目资产，在条件满足时运行 E2E；`--fast` 不运行 E2E |
| `atlas workflow` | 执行层调度：requirement / plan / dispatch / context / verify / finish / status / archive / run 等 |
| `atlas review` | 实例⑤实现代码独立审查一键编排 |
| `atlas solution` | 多仓方案层：init / adopt / status / diff / check / lock / requirement / task / e2e / migrate |
| `atlas defer` | 通用后置项账本：add / list / close / drop / report / scan |
| `atlas change` / `atlas bug` | 需求变更 / 缺陷 canonical 落点、diff 回推与查询 |
| `atlas e2e login` | 一次性人工登录入口（写 `.atlas-auth/state.json`） |
| `atlas migrate facts` | 迁移旧产品事实目录（默认预览，`--apply` 写入） |
| `atlas console` | 启动 E2E 用例评审控制台（`127.0.0.1:4190`） |
| `atlas report` | 上报流水线设计冲突或缺陷至云端设计池 |
| `atlas eval` / `atlas trace` | 评测与源仓治理查询（高阶维护者工具） |

> 注意：`apply` 不是终端命令——它是由 AI Coding Agent 在会话中执行的**认知编排技能**，通过 `/atlas-apply <模式>` 或自然语言唤起。
