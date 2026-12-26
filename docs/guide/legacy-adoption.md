# 存量项目接入指南（adopt）

> 面向：已经跑了很久、代码与业务规则都在、文档不全的既有项目。
> 本文只回答一件事：**Atlas 接入存量项目时，要求你做什么、不要求你做什么**。所有结论以 `.atlas/` 契约与校验器源码为准。

**接入先登记基线。** 不必给所有老页面补写历史用例或重命名已有的 testid。本文路径以默认资产根 `product/` 为例。

---

## 1. 接入步骤与 Checklist

### 接入步骤 Checklist

| 序号 | 步骤 | 命令 / 动作 | 核心交付物 / 目的 |
|---|---|---|---|
| 1 | 装配与画像 | `atlas init` + 与 Agent 核对 `product/stack-profile.yaml`（草稿不用手改） | 确认 `origin: adopt` 与技术栈画像 |
| 2 | 一次性开户与结构初始化 | `/atlas-apply adopt` | 抽取结构事实（`_meta.json`、`current/`）与产品事实开户最小集 |
| 3 | 生成实现期薄桩 | `python3 .atlas/scripts/gen_testid_stub.py --root .` | 产出 `.atlas/spec/conventions/testid.md` = 老页面 testid 实然盘点（非硬门前置：缺失会被 `validate_testids` 自动补齐） |
| 4 | 首日静态体检复核 | `atlas check --fast` | 核实各项结果和跳过原因，处理 `FAIL` |
| 5 | 需求增量流转 | `/atlas-apply <需求ID>` | 日常流转，按域增量生长 |

---

### 第 1 步：装配与画像（`atlas init` + `stack-profile.yaml`）

```bash
npm install -g atlas-project-harness
cd your-project
atlas init
```

> ⚠️ **这一步只完成「装配」，不等于已接入**。`atlas init` 落下的是线束与骨架：`.atlas/`、`product/`（含画像草稿与空的 `e2e/cases/`）、AGENTS.md 指针。**开户是第 2 步**——开户产物是 `product/facts/` 与 `.atlas/spec/structure/` 的**内容**（现在都还是空的）。把这两个目录当成「开户进度条」：为空 ⇒ 还没开户，说「接入」时 Agent 应当直接进 `atlas-apply adopt`，**而不是**因为 `.atlas/` 已存在就判「已接入」。

画像草稿不用你手改 —— 第 2 步开户时 Agent 会带着你逐项核对下面三处关键声明（也可以自己先看草稿）：

* **`origin: adopt`** —— 声明存量形态：产品事实走「增量起步」，开户只开最小集；
* **`apps[]`** —— 真正落地的实现标 `role: landing`；被重构替换中的旧代码（作为事实来源）标 `role: legacy`；
* **`adapters`** —— 技术栈命中现有适配器（routes / api / models / tests）就声明；未命中留 `null`，由 agent 阅读代码撰写结构事实。

> 出厂草稿含占位符，未替换前 `atlas check` 必有门禁 `FAIL`——这是 fail-closed 的设计行为，不是安装坏了。

### 第 2 步：一次性开户与结构初始化（`atlas-apply adopt`，只跑这一次）

对 Agent 说一句大白话——「帮我把这个项目接入 Atlas 工作流」（或 `/atlas-apply adopt`）。开户只做两件事：

1. **structure 环全量**：抽取结构事实（路由 / 接口 / 数据模型 / 测试现状），按路由 / 页面簇、模块 / 目录簇、表 / 模型命名簇、接口路径前缀簇聚类出候选域，写入 `_meta.json.domains`。**域 id 是全链路键**——产品事实、E2E、注入给实现任务的结构事实，全部按域对齐；
2. **产品事实开「开户最小集」**：
   * 全局 `facts.md`：只落三件——`范围形态：变更`、`覆盖度`、`基线`；
   * 每个域一份 `<domain>-facts.md`：止于「概述 + 功能清单 + 业务规则 + AC」；状态机、字段校验、六类文案、异常处理等细化件，留到该域真的有需求时再补。

**关键承诺：开户不预设 E2E**——不猜老业务的验收用例、不要求补 testid、不产生历史页面的对账债务。老项目的 UI 与流程已经在代码里，从代码反推产品意图再全量重写产品事实与用例，既不可能也没价值。

### 第 3 步：生成实现期薄桩（`gen_testid_stub.py`，开户交尾）

在结构初始化之后、首日体检之前，显式执行一次薄桩生成：

```bash
python3 .atlas/scripts/gen_testid_stub.py --root .
```

> **为什么建议显式跑一次**：薄桩是**开户交割物之一** —— 生成器扫描既有前端源码，产出**老页面 testid 的实然盘点表**（契约 §4.1）。
> **注意它不是首日的硬门前置**：薄桩缺失时 `validate_testids.py` 会**就地自动补齐并记 `PASS`**（F32 机器兜底，2026-10-15 起；`FAIL` 只留给生成失败的真错）。所以显式跑一次是为了让这份交割物**当场可见、可核对**，而不是躲在某道门的副作用里。

运行首日检查，逐行查看结果：

```bash
atlas check --fast     # 快速检查项目资产和结构漂移，不执行 E2E
```

### 第 4 步：从第一条需求起，按域增量生长（`atlas-apply <需求ID>`）

先[创建并确认需求](/guide/quick-start#first-task)，再用 `atlas workflow plan --unit <ID> --requirement <落点>` 建卡、`dispatch` 派工。实现前由 Agent 在会话里运行 `/atlas-apply <ID>`：

* 过**三问门**（这条需求是否改既有能力？是否需要人确认应然 UI？是否需要可重复的端到端验收？）——决定这条需求拉起哪些环；
* 只更新本次需求涉及的规则和用例。`atlas check --fast` 仍会检查项目中其他已纳入校验的资产；
* 三问全否时，在任务卡的 `atlas-apply.md` 写明判定依据，仅走结构环和执行层。

---

## 2. 为什么存量项目不会「门禁天天红灯」

这是接入前最普遍的担心，逐条对着校验器源码回答：

**机制一：开户不预设 E2E**（见上）——没有历史用例，就没有「开户即红灯」。

**机制二：按需更新。** 三问决定要更新哪些资产，不是给项目检查设置文件过滤器。

**机制三：页状态三档 + SKIP（`validate_testids.py`）**。testid 双向对账（分片应然 ⇔ 前端源码实然）是**分页**对账：只有「既有该页分片、前端又有该页 testid」的页才真正进入比较，强度由索引页面表（`e2e-index.md`）的 `实现状态` 列决定：

| 页面状态 | 判定强度 |
|---|---|
| `已实现` | 该页两集合**双向严格相等**，多一个少一个都 `FAIL` |
| `实现中` / `未开始` | 同形缺口降 `WARN`，附逐页清单 |
| 前端无该页任何 testid | 该页整体 `SKIP`，不算失败；实现落地之日才是对账之时 |

* 前端扫描到 0 个 testid（存量项目常见）⇒ 全部页按未实现 `SKIP` + 一条 `WARN`；
* 前端有页但无对应用例分片 ⇒ `WARN`（列出待补用例清单），不是红；
* 缺状态列 ⇒ 按「`已实现`」严判（fail-closed——不允许漏列静默放宽）；状态词表外的取值 ⇒ `FAIL`。

**排查建议**：看到 testid 差异时先查该页的实现状态和用例分片，再对照源码；不要为了消除报错把已实现的页面改回「实现中」。

**机制四：存量 testid 命名保持现状（`validate_testids.py`）**。契约 §4 承诺「既有实现保持现有 `data-testid`」。存量代码里哪怕存在非常规命名（如 `login_btn`、`loginButton` 等历史驼峰或下划线命名），校验器只记为 `WARN` 并附清单，**不判 FAIL**（不因接入动作强迫重构老代码）。用例分片引用已存在于源码中的既有存量命名同样放行；只有作者在用例分片中新声明了源码中不存在的违规名字时，才会触发 FAIL 严判。

**机制五：后端差量棘轮（`validators/validate_backend_abi_v2.py`）**——与上一次基线比对，覆盖**净减会被拒绝**；基线落 `.atlas/runs/backend-abi-v2-baseline.json`（由 `python3 .atlas/scripts/backend_abi_v2_baseline.py --write` 落盘）。起步用缺省的 `advisory` 模式即可：覆盖缺口以报告形式呈现，不做全量补齐的强制要求；但已经挂上去的对账关系不许悄悄退回。

随时可用一条命令看全貌：

```bash
atlas check --fast     # 快速检查项目资产和结构漂移，不执行 E2E
```

---

## 3. 纯后端 / 全栈项目补充

没有前端应用时，`validate_testids` 可显示 `N/A`。纯接口需求无需编造页面用例；如果已有非浏览器端到端测试，也可以[接入外部运行器](/design/e2e-ring)。

要把后端测试与验收标准（AC）对账，在技术栈画像中声明 `backend_test.targets[]`，为每个测试目标配置提取器和执行结果来源。具体配置、标记写法及跳过规则见[后端测试接入](/guide/backend-test)。

- 接入初期可用 `advisory`：无主 AC 和覆盖缺口报 `WARN`，切到 `enforce` 后这些问题报 `FAIL`。测试失败或相对基线发生覆盖净减，两种模式都会报 `FAIL`。
- `skipped` 不计入通过。缺少可用提取器、执行结果缺失或过期时，校验器返回未就绪，`atlas check` 显示 `SKIP`。完整判据见[后端测试 ABI](/guide/backend-abi-v2)。

---

## 4. 存量页面从「未接管」到「已覆盖」：实操路径

当某条需求第一次触达一张老页面：

1. **盘点**：跑 `python3 .atlas/scripts/gen_testid_stub.py --root .` 生成实现期薄桩（`.atlas/spec/conventions/testid.md`）。它含**两块清单**——① 分片应然（用例声明的）② **前端实然（源码按页扫描）**。对存量项目，第二块就是现成的老页面 testid 盘点表；
2. **触达**：`apply` 增量把本次需求影响的可交互元素写进该页分片（应然清单）。契约口径是「**既有实现保持现有 `data-testid`**」——不为了对齐某种新命名去翻新旧代码，分片照既有实现写；
3. **复核后收紧**：把页面表状态从 `实现中` 改为 `已实现` 之前，先确认该页双向差集为空。状态一改，该页立即进最严双向判定——**这正是防「刷绿」的设计**：想收紧强度，先把债还完；
4. **不要批量改状态**：把没有对过账的页面成批标「已实现」= 立刻红。宁可留 `WARN`，它是待办清单，不是耻辱柱。

---

## 5. 依赖与边界（诚实清单）

| 项 | 现状 |
|---|---|
| 必需依赖 | Node 18+、Python 3.10+（执行层为 Atlas 自带的 `atlas workflow`，不依赖其它宿主插件） |
| E2E 验收 | 浏览器轨 Node + Playwright（`node-playwright`，缺省）；CLI / 移动端 / 嵌入式等非浏览器栈可走 `e2e.runner: external \| hybrid` 外部执行器通道（归一为 `e2e-external-report` v2） |
| 后端验收 | 独立 AC 对账门禁（extractor 可插拔；当前内置 pytest、Vitest/Jest、JUnit 5，并支持外部 extractor 命令） |
| 结构事实 | 无适配器的技术栈由 agent 撰写，质量取决于代码可读性 |
| 成熟度 | Beta：遇到边缘 case 大概率需要读源码或提 Issue |
