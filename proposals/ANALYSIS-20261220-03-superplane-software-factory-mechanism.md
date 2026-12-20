# ANALYSIS-20261220-03：superplane「软件工厂」YAML 化工作流与 merge confidence——机制备忘

> **来源批次**：2026-12-20 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md:139`（深度分析注记在 `:143`）。
> **仓库**：[superplanehq/superplane](https://github.com/superplanehq/superplane)。
> **取证**：GitHub API 403 限流，**HEAD 未钉**；只读抓取 `.superplane/super.yml`（**其自用工厂定义全文，已读**）、`.superplane/automations/review-pull-request.yaml`（20,580 B 全文已读）、`docs/contributing/{ai-agents,quality,e2e-tests,pull-requests}.md`；`docs/contributing/agent-tools.md` 与 `commit-sign-off.md` 返回 404（路径不存在）。取证日期 2026-12-20；未克隆、未运行。
> **许可证**：核心引擎 = Apache 2.0（README `:107` 明文「The SuperPlane core engine is available under the Apache License 2.0.」）；Enterprise = K8s 部署选项（README `:85`）需商业许可，**功能边界未读**。LICENSE 文件未逐字读。
> **外部数字口径**：榜单星数未记、未独立复核；README 无性能/效果数字。
> **读法**：只用 curl 只读抓取原文；外部仓库一行未运行。
> **引用约定**：不带前缀的路径指外部仓库 @main；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：**已双评（2026-12-20 tech-proposal-reviewer 单评审人一轮对抗评审，MiniMax-M4）：需重大调整（0 Critical / 5 Major / 9 Minor，全部处置）**。评审推翻了初稿的两条核心理由，明细见 §6。

## 0. 一句话结论

**判不立项（G1 零病案 + G0 无消费面）。可抄 0 条。** 该仓最有价值的机制不是「AI 写代码」，而是**把 agent 工作流本身写成版本化配置、随代码走 PR 审**：`.superplane/super.yml` 里 stage 划分、每 stage 的 automation、agent 指令、模型、`thinking_level`、`timeout`、**以及 `auto_advance`（该阶段是否自动推进）** 全是声明式字段，改流程 = 改 YAML 走 review。

**初稿提的两条「观察级可抄件」经评审后双双撤回**：
- ① `auto_advance` per-stage 声明位——**不是缺口**：Atlas 已有 `.atlas/config.yaml` 的 `workflow.*` per-stage 配置面（`verify_attempts_tiers` / `max_verify_attempts`），且 `cmd_run` 是硬编码全推进 + 一个状态停点，加声明位属**新增能力**而非迁移（详见 §6 M2）。
- ② `reversibility` 审查维度——**已在案承重**：`atlas:shared/independent-review.md:154` §8.1 把「可逆」写成低风险自动通过的**前置判据**，`atlas:shared/global-rules.md:57` 同样写死（详见 §6 M1）。

**本批最有价值的发现不是可抄件，而是一条漏掉的同域强关联**：superplane 的 verify 段**直接封装了 `alibaba/open-code-review`**（`review-pull-request.yaml:172` 下载 release、`:210` 跑 `ocr review`），而那正是 Atlas `duty-review/QUEUE.md:60` 已有观察行、`proposals/ANALYSIS-20261122-01` 已深度分析、且**已拍板 RFC-A 两段式**的项目（详见 §6 M4）。

## 1. 核错表

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 榜单星数 | 未解析出；未独立复核 | 不引数字 |
| 核心引擎许可证 | README `:107` 明文 Apache 2.0 | **已核**（README 口径，LICENSE 未逐字读） |
| Enterprise 分档 | README `:85`：K8s 部署选项，需商业许可；**功能边界未读** | 记存在分档 |
| `docs/contributing/agent-tools.md` / `commit-sign-off.md` | **404**（README 与 ai-agents.md 均引用但文件不存在） | 记外部文档死链一处；不引其内容 |
| merge confidence 五维实际效果 | 配置已读（`super.yml:114-119`：`enabled_checks: [risk, performance, security, correctness, reversibility]` + `agent.model: claude-opus-5-5`）；**判定逻辑与阈值未读** | 只作形态引，不作效果证据 |
| `review_threshold: critical` 语义 | **同族字段已实读**：`review-pull-request.yaml:12-16` `min_severity` `enum: [high, critical]` / `default: high` / description「The lowest severity to publish.」；`:370` 注释「A higher threshold can hide an open finding without removing it.」⇒ **发布/可见性过滤器，非阻断门**。但 `review_threshold` 属**内置** `@superplane/review-request`（`super.yml:132-145`），与仓内 `review-pull-request.yaml` 的 `min_severity` **不是同一 automation、不是同一字段** | 同族旁证已得，内置件语义未直读 |
| 同一 verify stage 有两个阈值 | `review-pull-request.yaml` 默认 `high`（`super.yml:131` 引用未传 `with:`）；`review-request` 的 `review_threshold: critical`（`super.yml:132-145`） | 记「两阈值并存」事实 |
| `.superplane/super.yml` 是「生产用」还是「示例」 | README `:30`「[See the factory we use to build SuperPlane.](./.superplane/super.yml)」⇒ 自用 | 可引为「真实在用」 |

## 2. ① 病灶与 Atlas 对应面对照

| superplane 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **工作流定义住仓库、走 PR 审**（`.superplane/super.yml`） | `atlas:shared/gates.md` 门册（登记表形态、走 PR）；`atlas:AGENTS.md` 项目规则 | **形态同向**：Atlas 的门册也是「住仓库 + 走 review」，但门册是**判据登记表**，不是**流程编排定义** |
| **`auto_advance: false`** 标在 verify stage = 该阶段必须人推 | `atlas:scripts/atlas_workflow.py:1249-1294` `cmd_run` **已无条件自动推进四阶段**，唯一人停点是状态触发（暂存区为空 ⇒ 停在 Dispatch 后 `return 2`，`:1277-1287`）与门红终止（`:1289-1292`）；`.atlas/config.yaml` 已有 `workflow.verify_attempts_tiers` / `workflow.max_verify_attempts` per-stage 配置面（`atlas:_support/workflow_causes.py:200-231`，登记 `atlas:shared/gates.md:61`，钉 `atlas:tests/test_atlas_workflow.py:4203-4257`）；`atlas:apply/reference.md:80` 已有**声明式人工门**（环间两道：走查单确认门 / 验收走查门）、`:257` 环间审查门 | **初稿判错**（评审 M2）：不是「Atlas 由阶段类型隐式决定、无声明位」，而是「编排器硬编码全推进 + 已有 `workflow.*` 配置面 + 契约里已有声明式人工门」。加 `auto_advance` 属**新增能力**，不是迁移 |
| **check 失败回灌 agent**（「route its output back to an agent for correction and another run」） | `atlas:scripts/atlas_workflow.py` verify 失败即终止当前单元（`:1289-1292`「Verify 未通过，工作流终止在当前单元」）；`atlas:shared/closeout.md` 收口步骤 | **已有等价**：Atlas 的门红阻断收口，比 superplane 的「agent 自己再跑一次」更硬 |
| **merge confidence 五维**（risk / performance / security / correctness / reversibility） | `atlas:shared/independent-review.md:13-16` §1 表四实例的**维度列**；`:154` §8.1 把「可逆」写成低风险自动通过的**前置判据**；`atlas:shared/global-rules.md:57` 同样写死；`:33` `other` 兜底出口（可报不计门禁） | **初稿判错**（评审 M1）：可逆性**不是缺口**——它已是承重判据（决定自动通过还是转人工），只是没进 §1 表的「维度列」。属**维度列与既有判据未对齐**的表述问题，不是新增判据的缺口 |
| **`publish_pr_check: false` / `publish_results: false` 默认不往外发** | `atlas:shared/global-rules.md:57`「审查者可以替人『读』，不能替人『签』」；门册不进 `atlas_check` 的独立入口惯例（如 `atlas solution check`） | **同向**：Atlas 也是「内部判据默认不外发」，且更彻底 |
| **agent 指令随 stage 版本化**（`additional_instructions` 写在 YAML 里，含五级 owner 选择优先序） | `atlas:apply/reference.md:31` 手写区填实；`atlas:AGENTS.md` 指针段；`atlas:shared/global-rules.md:54,165` 改指针段须先确认 | **形态不同**：Atlas 的 agent 指令住 AGENTS.md/契约文本（人读面），superplane 住 YAML（机器读面）。Atlas 选「人读优先」，与「判分面在交付物」同向 |
| **「Factory agents must not truncate `AGENTS.md` with `head` or a partial read」** | `atlas:AGENTS.md`「修改本仓前先读」 | **同向**：外部同向证据，无新增机制 |
| **verify 段封装 `alibaba/open-code-review`**（`review-pull-request.yaml:172` 下载 release、`:210` `ocr review --from … --to … --effort medium --timeout 30`） | `atlas:duty-review/QUEUE.md:60` open-code-review 观察行（**已拍板 RFC-A 两段式**：`existing_code` 逐字锚 WARN 测量面，不预设 FAIL 牙齿）；`atlas:proposals/ANALYSIS-20261122-01-open-code-review-mechanism.md` | **初稿完全漏掉**（评审 M4，本轮最有价值发现）：这是**外部真实在用的 OCR 封装形态**，可作 Atlas RFC-A 实施时的对照件。应并入 `:60` 既有行，不新起观察级 |
| **`thinking_level: high` / 逐 stage 指定 model** | Atlas 不指定宿主模型（`atlas:docs/guide/comparison.md` 定位 = 不绑死 Agent 工具） | **不可达/不抄**：宿主层配置 |

**病案判断（修订）**：两条初稿可抄件经实核后均不成立（可逆性已在案承重、per-stage 声明位属新增能力且已有 `workflow.*` 面）。**G1 零病案**成立——Atlas 侧没有「不知道哪一步要人」或「改动回滚代价没被评估」的实证。G0 也无消费方（若加 `auto_advance`，消费者是「读配置的人」，但 Atlas 的四步流程固定、契约里已有声明式人工门）。

## 3. ② 机制拆解

### 3.1 工厂定义（`.superplane/super.yml` 全文已读）

结构：`apiVersion: v2` / `kind: Factory` / `stages[]`，每个 stage 字段：

- `id` / `name`（backlog / implement / verify / done）
- `auto_advance`：`true`（backlog / implement / done）或 **`false`（verify）**
- `run`：可选，implement 段有 `run: implement`（`:68`）
- `automations[]`：每项有 `id` / `name` / `uses`（内置 `@superplane/xxx` 或仓内 `automations/xxx.yaml`）/ `with`（agent 配置、模板开关）

值得记的细节：

1. **verify stage 的 automation 有 8 个**（初稿写 7 个，漏 `cloudflare-security-audit`）：`ci-failure-intake`（`:40`）/ **`cloudflare-security-audit`（`:43`）** / `e2e-pruner`（`:49`）/ `eslint-autofix`（`:52`）/ `import-pull-requests`（`:90`）/ `deploy-to-preview`（`:104`）/ `review-pull-request`（`:131`）/ `resolve-pr-conflicts`（`:148`）。即「验证」不是一个门，是一组并行自动化。
2. **`review-request` 的配置**（`:132-145`）：`fallback_reviewer: lucaspin`（兜底人）、`merge_confidence: {automation: merge-confidence, stage: verify}`（跨 automation 引用）、`publish_pr_check: true`、`publish_review_findings: false`、`review_threshold: critical`。
3. **merge-confidence 的配置**（`:114-119`）：`agent.model: claude-opus-5-5`（**agent 驱动**，初稿误称「是否 LLM 驱动未知」）、`enabled_checks: [risk, performance, security, correctness, reversibility]`、`publish_pr_check: false`、**`publish_results: false`**（`:128`，初稿漏记）。
4. **owner 选择规则写在 `additional_instructions` 里**，五级优先序 + 「只在无 owner 时赋值」+「记录选人理由与依据」。

### 3.2 `review-pull-request.yaml`（20,580 B 全文已读）——封装 open-code-review

- `:12-16` `inputs.min_severity`：`enum: [high, critical]` / `default: high` / description「The lowest severity to publish.」
- `:172` `release="https://github.com/alibaba/open-code-review/releases/download/$version"` —— 下载 OCR 的 release
- `:210` `ocr review --from "$from" --to "$head" --effort medium --timeout 30`
- `:255-259` 过滤逻辑：`const allowed = f => supported(f) && (f.severity === "critical" || minSeverity === "high");`
- `:358` 生成 PR 评论标记 `<!-- open-code-review head=... severity=... -->`
- `:370` 注释：「A higher threshold can hide an open finding without removing it.」

**这是本备忘最有价值的一段**：superplane 把 OCR 当作 verify 段的一个 automation 实跑，且自带「严重度阈值只是可见性过滤、不删除 finding」的自觉。

### 3.3 `docs/contributing/ai-agents.md`（已读）

- 多份 AGENTS.md 分层：根 / `pkg/models/AGENTS.md`（DB 事务与 model API 规则）/ `web_src/AGENTS.md`（前端）。
- 「Factory agents must not truncate `AGENTS.md` with `head` or a partial read.」
- 「If you wrote something manually, think about how we could extend and improve the project to automate this knowledge for the next time.」

### 3.4 `docs/contributing/e2e-tests.md`（已读）

与 Atlas E2E 契约高度同构：narrative 写法、UI 机制藏在 step 方法里、禁裸 selector；反模式两条 = 低层 DOM 操作 + 任意 `p.Sleep(2000)`（**与 `atlas:rings/e2e/reference.md:549` 明禁固定 sleep 同向**）、脆弱 CSS 结构断言（与 Atlas `testid` 纪律同向，机器化版本 = `atlas:duty-review/bugs.md:33` #20 行）。

## 4. ③ 可抄件清单

**可抄 0 条。** 逐件说明：

### C1 per-stage `auto_advance` 声明位（撤回，不是缺口）

- **初稿理由错**：说「Atlas 由阶段类型隐式决定、无声明位」。实核 = `cmd_run`（`atlas:scripts/atlas_workflow.py:1249-1294`）硬编码全推进 + 暂存区为空一个状态停点；且 `.atlas/config.yaml` **已有** `workflow.*` per-stage 配置面（`verify_attempts_tiers` / `max_verify_attempts`）；契约里也**已有**声明式人工门（`atlas:apply/reference.md:80` 环间两道）。
- **初稿反对理由也错**：说「加声明位 = 两处真相、违单一定义源」。实核 = `atlas:shared/global-rules.md:52-55` §7 四条是**签名级动作类**（覆盖产物 / `stack-profile.yaml` / `AGENTS.md` 指针段 / 通用契约变更），**没有一条讲「哪个阶段要人推」**——无条文可搬，不构成第二真相源。
- **可用的反对理由**（替代）：§7 是**签名级**门，把它降格成布尔配置项是**降级**（配置可被改，签名门不可）。加上 G1 零病案，结论不变。

### C2 `reversibility` 审查维度（撤回，已在案承重）

- **初稿理由错**：说「Atlas 审查维度没有把可逆性单列」。实核 = `atlas:shared/independent-review.md:154` §8.1 写死「**低风险**：**可逆**、只影响单个项目的 `product/` 产物、不动通用契约 ⇒ 审查者独立复核一致 ⇒ **自动通过**」；`atlas:shared/global-rules.md:57` 同样写死。即「这个改动好不好回滚」**今天就决定**审查者能否自动通过、还是必须转人工。
- **准确的表述**：§1 表四实例的**维度列**未单列可逆性；但可逆性已在 §8.1 + global-rules §7 注记中作为自动通过的前置判据承重 ⇒ **不是缺口，是维度列与既有判据未对齐的表述问题**。
- **若仍要动**：消费方是「维度列对齐」而非「新增判据」；且 `:33` `other` 兜底出口意味着可逆性问题今天就能被报出（不计门禁）。

### C3（新）并入既有 OCR 观察行（不是新可抄件，是补料）

superplane verify 段封装 `alibaba/open-code-review` 的形态，应并入 `atlas:duty-review/QUEUE.md:60` 既有行（该行已拍板 RFC-A 两段式），作为「外部真实在用的封装形态」参考。**不新起观察级。**

## 5. ④ 不抄件及理由

| 不抄件 | 理由 |
|---|---|
| 工厂平台本体 / 云端 runner | Atlas 不自建执行器（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md` 四块已定界）+ 违项目自足判据（`atlas:duty-review/QUEUE.md:204` 防复读机裁决②「托管云沙盒会话不采」）。**选型问题明确留给另案** |
| 逐 stage 指定 model / `thinking_level` | 宿主层配置；Atlas 明示不绑死 Agent 工具 |
| merge confidence 作为 automation 的完整实现 | **Atlas 不设目标项目 CI 面**（`atlas:shared/independent-review.md:234` 边界：代码规范由目标项目自己的 lint/typecheck/test 机器门承担）；且判定逻辑未读、形态未证。初稿写的「撞判分面定案」是**跨作用域套用**——`atlas:proposals/RFC-20261204-01:86` 的判分面定案作用域是**消融实验**，不是「全仓禁止 LLM 判 PR」；`atlas:proposals/ANALYSIS-20261208-01:44` 明确警告「评判 ≠ 分类，勿混引」 |
| owner 五级选择规则 | GitHub issue 分配场景，Atlas 无对应面 |
| 8 个并行 verify automation | 依赖平台调度能力，Atlas 无 |

## 6. ⑤ RFC 起案建议 + 评审记录

**不起 RFC。** G1（零病案）成立、G0（无消费面）成立。两条初稿可抄件经评审后双双撤回。

### 评审记录

**已双评（2026-12-20 tech-proposal-reviewer 单评审人一轮对抗评审，模型 MiniMax-M4，thoughtLevel xhigh）：需重大调整（0 Critical / 5 Major / 9 Minor，全部处置）。**

> 说明：第一轮派工用 GLM-5.4 因服务端「Start Plan 余额不足」失败、无任何意见；第二轮改用 MiniMax-M4（异族，与主会话的 deepseek-v4.1-flash 不同源）后完成。第二路独立评审未跑，如实标注。

#### Major 处置（5 条全采纳，逐条实核过）

| # | 意见 | 我的实核结果 | 处置 |
|---|---|---|---|
| M1 | C2「可逆性缺口」定性不成立——可逆性已在 `independent-review.md:154` §8.1 与 `global-rules.md:57` 承重 | **成立**：`:154` 原文「低风险：可逆、只影响单个项目的 `product/` 产物、不动通用契约 ⇒ 自动通过」；`:57` 同 | §0/§2/§4 C2 全部重写；撤回「缺口」定性 |
| M2 | C1 头条反对理由不成立（三反证：`cmd_run` 硬编码全推进 / §7 四条无一条讲阶段 / `.atlas/config.yaml` 已有 `workflow.*` per-stage 面） | **成立**：`cmd_run:1249-1294` 确认无条件串跑四阶段，停点只有暂存区空（`:1277-1287`）与门红（`:1289-1292`）；`workflow_causes.py:200-231` 确认 `verify_attempts_tiers` 存在 | 删「两处真相」理由；改用「§7 签名级门降格成布尔配置 = 降级」 |
| M3 | §5「撞判分面定案」跨作用域套用；§5/§6 关于「是否 LLM 驱动」自相矛盾 | **成立**：`RFC-20261204-01:86` 判分面定案作用域是消融实验；`super.yml:114-119` 已写 `agent.model: claude-opus-5-5`，我读过的文件里就有，却称「未知」 | §5 理由改为「Atlas 不设目标项目 CI 面 + 判定逻辑未读」；§6 改为「agent 驱动（已读配置），判定逻辑未读」 |
| M4 | 漏掉最强关联：verify 段直接封装 `alibaba/open-code-review`；automations 数量 8 非 7（漏 `cloudflare-security-audit`）；路径是 `.superplane/automations/` 非仓根 | **成立**：`review-pull-request.yaml:172`/`:210` 实读确认 OCR；`super.yml` 实数为 8 个 | §2 补一行 OCR 关联；§3.1 改 8 个并列名；§4 新增 C3「并入 `QUEUE.md:60` 既有行」 |
| M5 | 去重缺失：C1 与 `QUEUE.md:77`（LoopForge Human gate）是同一机制诉求的两种表述；且违反 superplane 行自己的「勿重复立项」指令 | **成立**：`:77` 参考点① 与 C1 同域同向；`:139` 自己写着「与 LoopForge 行同批复核，勿重复立项」 | §0 与 §4 声明 C1 撤回后此风险消失；三样本（`:77` 节点分型 / `:139` auto_advance / `:220` 执行前审批）在 QUEUE 行内互指 |

#### Minor 处置（9 条全采纳）

m1 `QUEUE.md:199`→`:204`（防复读机裁决实际行号）；m2 `bugs.md:34`→`:33`（#20 实际行号）；m3 `SKILL.md:231-232`→`:230-231`（`:232` 是空行）；m4 `independent-review.md:11-19`→`:11-16`（表本体范围）；m5 `review_threshold` 语义——§3.1 降格为「同族字段 `min_severity` 已实读 = 发布过滤器（`:16`/`:370`）；`review_threshold` 属内置件，语义同族但未直读」，并补记「同一 verify stage 两个阈值并存」；m6 观察行改钉 `atlas:duty-review/QUEUE.md:139`；m7 核错表补「核心引擎 Apache 2.0（README `:107`）/ Enterprise = K8s 部署选项（`:85`）/ 功能边界未读」；m8 §3.1 字段清单补 `run`（`:68`）与 `publish_results`（`:128`）；m9 不抄工厂平台的理由改为「不自建执行器 + 违项目自足判据」，选型留给另案。

### 评审顺带指出的取证纪律问题（已改）

初稿把 `automations/*.yaml` 整块标「未读」，**但按初稿写的路径（仓根 `automations/`）去抓会全部 404**——正确路径是 `.superplane/automations/`。这一次 curl 可解的「未核面」，直接导致漏掉 OCR 这条最强关联。教训：标「未读」前先确认路径本身对不对。
