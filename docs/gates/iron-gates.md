# 门禁系统 (Gates)

在 Atlas 中，“代码写完了”从来不是靠开发者或 Agent 的自述，而是取决于一套**机器对账门禁（Hard Gates）**。

---

## 门禁架构全景图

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

---

## 门禁输出五态与退出码纪律

`atlas check` 逐门一行输出（格式：`ok|FAIL|WARN|SKIP|N/A  <名称>  <一句摘要>`）。**FAIL 是唯一置退出码 1 的失败态**，任一门 FAIL 即阻断流水线；而 `SKIP` 则是防「永久红门」与「静音门」的关键机制——把「还没走到这一步」与「判了不通过」彻底解耦：

| 取值 | 退出码 | 含义 | 关键纪律 |
|---|---|---|---|
| `ok` | 0 | 走到判据且通过 | —— |
| `FAIL` | **1** | 判据硬阻断（如缺少必填字段、用例语法错误、集合不相等） | **任一 FAIL 即流水线阻断退出**，不得掩盖或绕过 |
| `WARN` | 0 | 判据不置红，但必须在总览里显式可见（如结构语义列留空、影响面多报） | 不影响退出码，但不允许被就地静默掉 |
| `SKIP` | 0 | **没走到这一步**（前置未声明，如 `app_base_url` 为空、结构环未跑） | **不是通过、也不是失败**，必须带明细原因 |
| `N/A` | 0 | **整门不适用**（如无 backend app 时的后端维度门） | **不是通过**；子项 N/A 只进 detail，整门不适用才显示此行状态 |

> 💡 **“三态前置”的真实意图**：源码纪律（`3509 §B110`）强调前置未声明时必须给出 `SKIP` + 原因：**未走到这一步**不是通过，也不是失败——既不报假红，也绝不当成绿灯放行。
>
> **子项 N/A（D153）**：行级仍是上表五态；校验器内部 `[N/A ]` 子项只进 detail（例如后端维度门在「当前栈不适用」时），**整门不适用**时 `atlas_check` 行状态显示 `N/A`（退出码 0）。N/A 不是通过，detail 会带原因。

---

## 核心对账门禁详解

> 下列检查在不同环节执行。`atlas check` 汇总项目资产检查；任务审查由 `atlas workflow verify` 发起，收口时由 `atlas workflow finish` 核对证据。完整清单见 `.atlas/shared/gates.md`。

### 1. `testid` 双向集合对账门 (`validate_testids.py`)
* **断言**：用例分片中声明的应然 `testid:` 清单，与前端源码中真实扫描出的 `data-testid` **按页面双向集合严格相等**（`已实现` 页必须相等；`实现中` / `未开始` 页降 `WARN` + 清单）；
* 已实现页前端代码漏写了必要埋点 ──► **FAIL**；
* 已实现页前端代码多写了无用埋点 ──► **FAIL**；
* 如果源码中没有扫描到该页的任何 testid，该页跳过比较，不能据此认定页面已通过验收。见[存量项目接入](/guide/legacy-adoption)。

### 2. 实现代码独立审查

独立审查由外部 CLI 或独立上下文的会话子 Agent 执行。先确认应审文件数 `N` 和实际完成数 `M`：`M ≠ N`、审查只完成一部分或有文件失败时，报告至少为 `WARN`。存在阻断性 `Critical` 时不能收口。

例如，审查工具汇总说检查了 6 个文件，明细却写着 4 个完成、2 个失败，实际完成数就按 4 个计算。报告通过后还要核对显式检查命令的结果，详见[审查与检查结果怎么读](/concepts/review#verification-results)。

### 3. 后端/全栈测试执行结果 ⇔产品事实AC 对账门 (`validate_backend_abi_v2.py`)
* ABI v2.1 接管：`backend_test.targets[]` 声明 extractor 与结果来源；manifest 由 `adapters/ac/` 提取，execution 由 `_support/backend_exec_v2.py` 产出（`result_command` 或 JUnit/JSON/NDJSON 结果文件）。
* AC 挂载只认「manifest 有该 AC + execution=passed + `weak_reasons` 空 + `coverage_complete`」；`skipped` 不计覆盖；`failed/error` ⇒ **FAIL**；waiver 只进 `waived_debt`，不自动解锁覆盖；当前接线以 `debt_policy=true` 调用，waiver 债务只 `WARN`、不阻断（仍不计覆盖）。
* 无主 AC、孤儿 AC 或覆盖缺口在 `enforce` 下为 `FAIL`，在 `advisory` 下为 `WARN`。测试失败与基线净减均为 `FAIL`。缺基线时 `advisory` 报 `WARN`，`enforce` 返回未就绪。详见[后端状态速查](/guide/backend-test)。
* 未迁移到 `targets[]` 的 flat 配置不再由本门接管：显式返回 `3`，不伪装通过。

### 4. `impact` 影响面预测对账门 (`impact_reconcile.py`)
* 在需求规划阶段，`impact_report` 读两级 `cognition.fras` 语义透镜做反向 1-hop 反查，产出候选面（`aoci_candidates` 同时写入 `layers[].files`，随 `predicted` 进入对账集）；模型再结合语义判断预测本次改动的影响面文件集合；
* 在任务收口归档时，将该预测集合与真实的 `git diff --name-only` 产生的文件列表进行自动差集比对；
* 漏报 / 多报逐文件 `WARN` 指名，持续暴露出模型的盲区，防止漏测边缘修改。

### 5. 装配版本完整性门 (`.atlas/VERSION` + `.atlas/MANIFEST.json`)
* `.atlas/VERSION` 记录装配时摘要戳，有 `.atlas/MANIFEST.json` 时逐文件基线 ⇔ 当前源包重算；
* 源包升级、本地改动脱节、源包不可达或手改装配文件时自动亮出 `WARN`，防止跨项目版本漂移。

### 6. 架构决策记录对账门 (`validate_adr.py`)
* 项目级长效架构决策唯一落 `<资产根>/adr/NNNN-<slug>.md`（默认 `product/adr/NNNN-<slug>.md`，ADR 根可由 `atlas.config.yaml` 的 `layout.adr` 覆盖）；校验编号唯一、状态枚举合法、演进链闭环（`superseded` 必指有效后继）、核心章节（Context / Decision / Consequences）完整，杜绝决策散落多处或私自改写。

### 7. 独立审查报告形态与处置门 (`validate_review_report.py` + `_support/review_policy.py`)
* **形态对账**：`review.json` 与 `README.md` 双份留痕、必备键类型、分级闭集、每条 finding 带非空回退环、应审 N / 实审 M 对账；
* **v2 处置语义**（单源内核 `_support/review_policy.py`，校验器 / CLI 转换器 / 脚本生成器三方共用同一实现，杜绝两门各判各的）：
  * `fingerprint`：剥掉行号的稳定哈希——**同一问题跨轮不得重复贴**（行号漂移后指纹必须不变、内容不同指纹必须变，两侧都有钉子）；
  * `pre_existing`：存量代码缺陷**不阻断本次收口**，但状态下限抬为 `WARN`（可见、不静默放行）——实测评审约 59% 的发现落在改动前就存在的代码上；
  * `disposition`：`fixed` / `false_positive` 必须带**签字人 + 取证**才生效，否则照常阻断（防止模型自审一句话就把 Critical 关掉）；
  * **轮次收敛**：第 4 轮起必须登记 `escalation` 升级到人/架构复议——治「Agent 作者 ⇔ Agent 评审」互相忙到天亮的死循环；
  * **CLI coverage 失败面（Batch A，2026-10-31，`RFC-20261031-01`）**：`cli_status=partial|failed` 或 `failed_files` 非空 ⇒ 状态下限 `WARN`（**不降级阻断性 Critical**）；`skipped|unknown` 只记录；`summary.files_reviewed` 与 coverage 冲突以 coverage 为准并进 `cli_warnings`；
  * **delta v3（Batch B，2026-10-31）**：`schema_version=3` 的 delta 必须有 `head_sha` + 非空 `reviewed_files`（completed/显式）；`selected_files` 对账；数量/成员/selected 不一致 ⇒ `WARN`；v2 delta 缺 `head_sha` 只 `WARN`；`reused` 不计 M（2 completed + 1 reused ⇒ M<N WARN，不是 FAIL）；
  * **跨轮闭环（D5，2026-10-31，`RFC-20261031-02`；持久化 `RFC-20261101-02`）**：`review_closure.py` WARN observer；prior open Critical/Major（`pre_existing` 除外）未 carried/resolved ⇒ WARN；关闭按上一轮级别从严（prior Critical 被降级挂 `intentional` 不免责）、按该指纹**最后一次证据**判（中间轮关过即算关，更晚又 open 作废）、`findings/` 有非本 unit 孤儿文件同样 WARN；<2 轮 SKIP；不进 `atlas_check`；不替代形态门。`ocr scan`（整文件补审）不产 coverage ⇒ 转换器点名「M 取自评、可被高估」。
  * **历史兼容**：缺省 `schema_version = 1` 沿用旧「任一 Critical 即 FAIL」语义且**不回扫存量报告**（回扫 = 永久红 = 静音门）；Batch A 新字段均为可选，无 coverage 的 v2 存量报告保持原判。

### 8. AC × 覆盖维度门 (`validate_e2e_index.py` 内的一行)
* 域级产品事实 §五 验收标准表的 `适用覆盖维度` 列声明每条 AC 的适用维度（按表头名定位；`C01`–`C14` E2E 闭集），用例分片 `覆盖维度:` 声明打击面，校验器算差集；
* 缺维度 ⇒ **FAIL** 点名；写了词表外形态（如 `C15`）⇒ **FAIL** 出声（2026-11-11 由 WARN 升档）；**未声明 `适用覆盖维度` 表头 ⇒ `N/A`**，不给存量项目凭空造红门；页未就绪 / 无对象 ⇒ `N/A`「本项未测」；
* **`适用覆盖维度` 列 = E2E 通道；`后端适用覆盖维度` 列不被本门采信（仅在未采信表诊断中标注 `backend_column`）**；后端侧维度由 ABI v2 manifest 的 `acs[].dims` 记录并参与基线净减比对，`validate_backend_abi_v2` 不按产品事实中的该列核对覆盖缺口；
* 它补的是「反向覆盖门」的语义盲区：从「有没有用例」升级到「失败面有没有被覆盖」。

---

## 人侧收口清单（`shared/closeout.md`）：机器判不了的那些

机器侧总账回答「门还在不在、咬不咬」，人侧清单回答「还有哪些事没人做」。两者必须在**同一轮**跑完。

* **步骤 3 变更风险定档**：低 / 中 / 高三档按**改动面而非作者**定档；`auth / permission / routing / CI / package deps / shared contracts` 属 **Always-Human 路径**——无论什么需求类型，一律禁止 Agent 代勾放行；
* **步骤 4 缺陷修复验证 7 检查点**：含 **Red First**（先有一条会失败的测试，再写修复代码）、「最小 diff」、「关闭的证据在哪」；
* **步骤 11 事故追问**：每个逃逸缺陷必须回答「**哪一层本该接住它？为什么没接住？**」，并落成一条 E2E 回归用例或一条 M 系列「用坏数据试门」——事故就此变成永久评测集。
