# ANALYSIS-20261216-02：google/ax + agent-substrate 声明式 agent 编排与零信任沙箱——机制备忘

> **来源批次**：2026-12-16 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 标题含「google/ax + agent-substrate 声明式 agent 编排与零信任沙箱」的一行（标题指代；该行经 append 通道落于文件尾、整理前按标题找）。
> **仓库**：[google/ax](https://github.com/google/ax) 与 [agent-substrate/substrate](https://github.com/agent-substrate/substrate)（同一栈：AX 自述「It runs on top of Agent Substrate for sandboxed execution」）。
> **取证**：AX HEAD `049b56e`（提交「chore(substrate): bump to v1.1.0 (#871)」，2026-12-15T18:38:04Z）；Substrate HEAD `a66c590`（提交「atenet-egress: raise mitm_listener filter timeout to 5s and retry DNS…」，2026-12-15T23:25:29Z）；取证日期 2026-12-16；只读抓取 AX README、AX `docs/runner.md`（头部）、Substrate README / `docs/security/security.md` / `docs/concepts/architecture.md`；未克隆。未读 = AX `docs/concepts.md`、`manifests.md`、`sandbox.md`、`docs/session.md`、`docs/observability.md`、`AX:DESIGN.md`、`docs/roadmap.md` 等（README 提及但正文未核）；Substrate `docs/security/threat-model.md`、`identity.md`、`extensibility.md` 等。
> **许可证**：均 Apache-2.0（两仓仓根 `LICENSE` 头部已核「Apache License Version 2.0, January 2004」）。
> **状态**：AX README 顶部警告「in heavy development … will likely introduce major breaking changes prior to a stable release」；Substrate README 带 release 徽章（v1.1.0）。
> **外部数字口径**：星数 15,343★（+18/日）/ 9,073★（+27/日）为榜单快照；「10x density」「<500ms resume」「500 activations/s」「millions of agents」等均为项目自报，**未独立复核，勿直引**。
> **读法**：只用 curl 只读抓取原文，外部仓库一行未运行。
> **引用约定**：下文不带前缀的路径指 AX@`049b56e` 或 Substrate@`a66c590`（引用处注明哪个仓）；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：已评审（tech-proposal-reviewer 一轮），记录见 §7。

## 0. 一句话结论

**暂不立项（维持观察；G0 无消费者 + G1 无病案，`atlas:skills/atlas-ablate/SKILL.md:240-241`；执行器迁出已有在案裁定；仓内既有行文亦作「判不立项」）。** AX/Substrate 是本次取证范围内「声明式 agent 工作负载编排 + 零信任沙箱」形态较完整的一份样本（不代表「最完整」）：Task / Workspace / Model / Gateway 四原语、Workspace 预热（git repo/ref + MCP + skill packages）、出网 default-deny + 凭据注入、gVisor/microVM 隔离 + 按 actor 身份 + 空闲挂起恢复，另有可替换的 runner 契约。对 Atlas 只在 **执行器迁出**（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md` 已裁定双轨/迁出/迁出/保留）的选型面有参照价值；Atlas 当前本地 workflow / E2E 真跑不依赖集群，无消费者、无病案，不立 RFC、零改动。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 15,343★ / 9,073★ | 2026-12-16 榜单快照（+18 / +27 日），未独立复核 | 标自报 |
| 「10x higher density」「fast resume operations in less than 500ms」「more than 500 activations per second」「millions of autonomous agent workloads」 | Substrate README / AX README 自报，未运行验证 | 标自报，不作容量证据 |
| 两仓同一栈 | AX README：「It runs on top of [Agent Substrate](https://github.com/agent-substrate/substrate) for sandboxed execution」；AX 提交「bump to v1.1.0 (#871)」 | 已核（README 口径） |
| 许可证 | 两仓仓根 LICENSE 头部逐字核「Apache License Version 2.0」 | 已核 |
| 「heavy development / breaking changes」 | AX README 顶置警告 | 标自述；不作生产就绪假设 |
| 安全原则完成状态 | Substrate `docs/security/security.md` 的 Met / In Progress / Future 表：Delete Guarantee、Worker Capability Reduction（root + `SYS_ADMIN`）、Node Blast Radius、Atespace Separation 等标 In Progress；文档自述 OpenFGA ReBAC 已集成但网络策略/配额未强执 | 按外部自报口径；不把 Future 项当已实现 |
| 「application layer 负责人类→actor 认证、注册表、血缘」 | Substrate `docs/security/security.md` §Security Scope 明示 | 按原文：不是 Substrate 提供的面 |
| `duty-review/QUEUE.md:152`（归档行）引 `install.py:33-34` 作前置漂移门 | 实核 `install.py:33-34` 是 `--update` 触点守卫 docstring；逐文件漂移清单在 `install.py:572-596`（`# RFC-20261205-03 P1` 注释在 572，`:584` 调 `copy_drift`） | 行号漂移：本文改引 `:572-596` |
| AX 各 docs 摘要（README「Documentation」表） | README 一行摘要，正文未读（除 `docs/runner.md` 头部） | 标「README 提及，未核」；未读清单补全 |

## 2. ① 病灶与 Atlas 对应面对照

| AX / Substrate 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **执行器迁出是已裁定方向**：四块裁定 = ①双轨（生成留 Atlas / 执行迁出）、②迁出、③迁出（调度面）、④保留（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md`；`atlas:duty-review/QUEUE.md:172` 归档行；`atlas:proposals/BACKLOG-execution-layer.md` §5） | 迁出目标形态需要一个「外部执行器 / 调度 / 沙箱」参照；AX 的 Task/Workspace/Model/Gateway 四原语 + K8s 调度即候选参照形态 | 参照（非采用）：迁出选型启动时才对照 |
| **Workspace 预接线**（AX README manifest 例：`spec.profile.image` 按 digest 钉；`setup.git` 给 repo+ref；`files` 注入 `AGENTS.md` 内容；`gateway` 限定 setup 可达 host；可选 MCP servers / skill packages） | 派工预热面：dispatch 交接包内联规约（`assemble_curated_context`，`atlas:_support/workflow_dispatch.py:57-137`）；结构事实召回在 `dispatch_task`（`:140-196`）与 `atlas:_support/recall.py:500`（`render_manifest_section`）；装配版本漂移族（`atlas:duty-review/bugs.md:56` v3 靶场安装副本漂移）；手写区过时欠账（`atlas:duty-review/QUEUE.md:74`） | 同题不同层：AX 在调度层把 workspace 预热；Atlas 在装配/派工层预热。Atlas 的病族（预热内容版本漂移）AX 的对策 = 镜像 digest 钉 + repository 快照；外部同向 |
| **Gateway 出网 default-deny + 凭据注入**（AX README：Gateway 决定 agent 能触达哪些 host、注入凭据而 agent 看不到；Substrate 安全文档：egress gateway 在沙箱外注入凭据；default-deny 网络；无凭据在沙箱内） | Atlas 本地执行面无网络隔离/凭据注入面（宿主负责）；「零业务上下文」上报立法（`atlas:shared/global-rules.md:136`）是外传方向的安全纪律 | 不同层：执行器迁出后的安全清单参照；现无消费面 |
| **按 actor 隔离 + 身份 + 空闲挂起恢复**（Substrate：每 actor 独立 gVisor/microVM、SPIFFE 短期证书、默认拒绝网络、空闲挂起/恢复保持 `/workspace` 状态） | Atlas workflow 任务状态纯文件（任务卡/账本/`atlas:shared/closeout.md`）；`atlas:proposals/RFC-20261122-07-executor-recovery-and-test-discipline-absorption.md` 的执行器回收面（预算门 / `paused_reason` / deferred 台账）是同题在**会话内**的回收；Substrate 把回收做进调度层（挂起-恢复） | 同题不同层；外部样本 +1 |
| **镜像 digest 钉 + 声明式 manifest**（AX README「Every Task runs an image pinned by digest」） | 装配摘要 / MANIFEST 逐文件 sha256；install 前置漂移门 + check 副本复算（`atlas:proposals/RFC-20261205-03-assembly-upgrade-safety.md`；`atlas:install.py:572-596` 逐文件漂移清单、`atlas:scripts/atlas_check.py:603,645-669` 副本复算） | 外部同向：声明式 + 摘要钉 = Atlas 已有更硬机器面 |
| **安全原则的 Met / In Progress / Future 诚实状态表**（Substrate `docs/security/security.md`） | Atlas 纪律：没有机器判据的就如实登记为纪律与盲区面，不假装是门（`atlas:duty-review/README.md:62`）；gates 行的「判据强度」列分 `[机器]`/人工 | 同向方法论 |
| **「非任意插件代码的沙箱」边界与「application layer 负责认证/注册/血缘」**（Substrate §Security Scope） | Atlas 边界：判分面与账本面绝不外放；宿主/项目分工 | 外部同向：平台只给基座，业务层责任明示 |

**病案判断**：Atlas 无「集群调度 / 多租户沙箱 / 跨集群执行器」的真实任务与病案；当前 workflow 本地跑、E2E 真跑用本机 Playwright（`atlas:shared/gates.md:103` E2E 真跑行；防复读机裁决 2026-10-18 ②「托管云沙盒不采」，`atlas:duty-review/QUEUE.md:191`；同族在先裁决 = LoopForge 行 `atlas:duty-review/QUEUE.md:77`「其 Docker 沙盒执行面不采（防复读机裁决同族）」——注意 AX/Substrate 是自托管集群，不是托管 SaaS，但同样引入集群依赖，且当前无消费者）。**G0（无消费者）与 G1（无病案）均不满足**（`atlas:skills/atlas-ablate/SKILL.md:240-241`）。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 AX（google/ax@`049b56e`，README）

- **定位**：「Declare an agentic task with workspaces and model specifications. AX sandboxes it, wires up its workspace, and helps running it at scale.」；自述「highly efficient, declarative orchestrator to run millions of autonomous agent workloads in a cluster」，类比 Kubernetes。
- **四原语**（README 表 + manifest 例 `apiVersion: ax.io/v1alpha1`）：
  - `Task`：隔离沙箱 + CPU/内存限额；`spec.goal.text`、`spec.workspace.name`、`spec.debug: true`（支持 `ax ssh`）。
  - `Workspace`：`spec.profile.image`（digest 钉）、`setup.gateway`（setup 只能触达 Gateway 允许的 host）、`setup.git`（repo + ref）、`setup.files`（如写 `AGENTS.md` 约束「Run go test…Do not modify public API」）。
  - `Model`：平台自身用哪个 LLM + 凭据来自 K8s secret。
  - `Gateway`：出网 hostname 白名单 + 凭据注入（agent 看不到）。
- **生命周期**：`ax apply` / `ax resume`（新任务起于 Suspended） / `ax suspend`（checkpoint）/ `ax resume`（在保存的 `/workspace` 上重启）/ `ax ssh` / `ax promote task --to prod`；`ax local start` 在本地 Kind 集群起 Substrate + AX。
- **契约面**（除 runner 外均出自 README「Documentation」表的一行摘要，**正文未读、未核**）：`docs/concepts.md`、`docs/manifests.md`、`docs/session.md`、`docs/observability.md`、`docs/roadmap.md`。
- **runner 契约**（`docs/runner.md` 头部已读，未整篇读）：runner = AX 在任务容器里起的 PID 1 程序；控制面经 `POST /runner/v1alpha1/task` / `/setup` 把 Task/Workspace 推给它，默认 `ax-runner` 随包挂载、可换自建镜像（`spec.profile.ateTemplate`）；runner 须在 80 端口供 `/healthz` `/readyz`、在 loopback 供 `/metadata/v1alpha1/ax/{task,workspace}`；workspace 只准备一次并记标记（`<workspace>/.ax/initialized`），挂起恢复后不重 clone；出网 TLS/凭据经 egress gateway 注入；`spec.commands` 作为子进程受监督。正对 `atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md:50` ②「独立审查执行器迁出」，见 §4-F。
- **状态警告**：README 顶「WARNING: AX and several of its features are in heavy development … major breaking changes prior to a stable release」。

### 3.2 Substrate（agent-substrate/substrate@`a66c590`）

- **定位**：README「Zero-trust sandboxing for millions of agents on Kubernetes」；「low-opinion runtime, not an agent SDK」；在标准 K8s 上（Pods / autoscaling / NetworkPolicies）加 agent 专属调度、快照、身份、网络中介。
- **核心机制**（README + `docs/concepts/architecture.md`）：actor（agent 类工作负载）映射到更小的 warm worker 池；空闲 actor 挂起释放资源、事件到达再恢复（自报 <500ms、>500 激活/秒、10x–30x oversubscription）；actor 生命周期与 worker Pod 解耦；轻量控制面专做高频挂起/恢复；agent-aware 路由拦网络事件触发恢复。
- **安全模型**（`docs/security/security.md`）：
  - 四条边界 = Sandbox（gVisor / microVM，独立网络命名空间与存储）/ Gateways（入站仅 ingress、出站仅 egress，策略 + 凭据注入，沙箱零凭据）/ Control plane（actor 无直连 API/DB/K8s API）/ Storage（沙箱不碰快照存储，控制面按 actor 范围复制/删除）。
  - 身份：每 actor 默认短期 SPIFFE X.509；egress gateway 可按需铸 per-actor JWT；可联邦外部身份系统。
  - 原则表（Met / In Progress / Future 状态）：Always Sandboxed（Met）、Per-Actor Storage Segregation（Met + Future 加密/恢复授权）、Per-Actor Network Isolation（Met）、Delete Guarantee（In Progress）、Worker Capability Reduction（In Progress，仍 root + `SYS_ADMIN`）、Node Blast Radius Containment（In Progress）、Atespace Separation（In-Progress：OpenFGA ReBAC 已集成，网络策略/配额未强执）。
  - 扩展点：入站/出站 gateway 可替换（PEP），可在沙箱外挂自有授权 / DLP / prompt-injection 扫描 / 云 IAM。
  - 责任边界（§Security Scope）：人类→actor 认证授权、agent 注册表、agent 血缘重建归应用层。

### 3.3 与 Atlas 的层次差

Atlas 的机器面是交付物侧的「应然账本 + 门禁 + 真跑 + 真跑证据」（`atlas:shared/gates.md` / `atlas:shared/closeout.md:103` / `atlas:shared/independent-review.md:227`），workflow 执行在本机 CLI（`atlas:scripts/atlas_workflow.py` 族）；AX/Substrate 是**调度与隔离基础设施**，不提供 Atlas 式的判分/收口机器面。两者互补而非同层；Atlas 的迁出裁定（RFC-20261103-10）若要落地，AX/Substrate 是候选基础设施形态之一，而非 Atlas 自身要建的机制。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **Workspace 预热清单形态**（image by digest + repo/ref + MCP + skills + 注入 `AGENTS.md` 片段 + setup 仅可达允许 host） | AX README manifest 例 | 不落机器面；挂执行器迁出选型（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md`）启动时作派工预热面参照；现 workflow 的 dispatch 注入是 `atlas:_support/workflow_dispatch.py:57-137`（规约）+ `:140-196`（结构召回） | 无改动（观察） | 观察（无消费面） |
| B | **Gateway default-deny + 凭据注入**（agent 不持有凭据、按 host 白名单） | AX README；Substrate `docs/security/security.md` §Gateways | 迁出安全清单参照；Atlas 侧现有安全纪律是外传方向（零业务上下文）；无新增 | 无改动（观察） | 观察 |
| C | **镜像 / 内容按 digest 钉 + 声明式 manifest** | AX README「image pinned by digest」 | 外部同向：Atlas 已有 MANIFEST sha256 / 前置漂移门 / 副本复算（`atlas:proposals/RFC-20261205-03-assembly-upgrade-safety.md`；`atlas:duty-review/QUEUE.md:152`）；不新立 | 无改动（观察） | 外部同向 |
| D | **安全原则现状三态表（Met / In Progress / Future）** | Substrate `docs/security/security.md` | 方法论同向（如实声明不假装是门，`atlas:duty-review/README.md:62`）；无动作 | 零改动 | 外部同向 |
| E | **挂起/恢复状态保持的回收语义**（actor checkpoint 与恢复） | Substrate README / `docs/concepts/architecture.md` | 并注执行器回收面（`atlas:proposals/RFC-20261122-07-executor-recovery-and-test-discipline-absorption.md`）的同向样本；Atlas 已有预算门/paused_reason/deferred 台账 | 并注（观察） | 对照件（不落机器面） |
| F | **runner 契约形态**（控制面经 HTTP push Task/Workspace；runner 准备 workspace、起命令、暴露 `/healthz` `/readyz` 与 loopback 元数据面；可换镜像；setup 一次、挂起恢复不重 clone） | AX `docs/runner.md`（头部已读） | 正对 `atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md:50` ②「独立审查执行器迁出」：迁出未启动前只记形态（执行走外部 runner、判据留 Atlas）；现不展开、不改契约 | 无改动（对照件） | 对照（未整篇读） |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| Kubernetes 控制面 / gVisor / microVM / SPIFFE / egress gateway / 挂起恢复多路复用 | 集群基础设施面，Atlas 当前无集群依赖与多租户消费者；**K8s 全套架构不抄已在 `atlas:proposals/ANALYSIS-20261205-07-kubernetes-architecture-transferables.md:9-15` 裁定**（只借两抽象件并已落 `RFC-20261205-03`）；本文只补「agent 工作负载编排原语 + 零信任沙箱」这一新轴，增量 = 迁出选型参照，不重开 K8s 结论；`atlas:shared/gates.md:103` E2E 真跑是本机真栈，防复读机裁决（`atlas:duty-review/QUEUE.md:191`）明示「托管云沙盒不采」，同族 `QUEUE.md:77`（LoopForge Docker 沙盒不采）；自托管集群同样引入基础设施依赖，当前无消费面。**此处的「不抄」指基础设施实现（多路复用 / checkpoint 存储），§4-E 只是把回收语义作对照、不落机器面** |
| AX 的 kubectl 形状 CLI / Studio UI | 产品面；Atlas 判分面在门与退出码，不造调度器。runner 镜像本身不抄（基础设施实现）；runner **契约**已单列 §4-F 作 ② 迁出对照（不落机器面） |
| 把「镜像 digest 钉」做成 Atlas 新门 | 已有 MANIFEST/漂移门等价物，无病案不重开 |
| 「10x density / <500ms」等自报数字 | 未独立复核，勿直引 |
| 「应用层负责认证/注册/血缘」拆分当 Atlas 契约 | 不同层；Atlas 无对应消费面 |

## 6. ⑤ RFC 起案建议

**不立 RFC，暂不立项 / 维持观察（G0 无消费者 + G1 无病案，`atlas:skills/atlas-ablate/SKILL.md:240-241`）。** 执行器迁出方向已在案（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md`），AX/Substrate 只作选型参照；`docs/runner.md` 的 runner 契约是 ②「独立审查执行器迁出」最直接的外部对照（§4-F），待迁出启动时再展开。

**前置问题清单**（呈维护者，不代判）：
- 执行器迁出落地时（若启动），是否要把「沙箱/隔离」作为选型硬条件，还是继续由宿主/本机承担？（对应 RFC-20261103-10 的四块边界）
- 若引入集群执行器，与「项目自足」判据（`atlas:DESIGN.md:560` D101；`atlas:duty-review/QUEUE.md:191` 防复读机裁决）的冲突如何界定——是否只用于 workflow 执行面、不用于 E2E 真跑面？
- Workspace 预热与 Atlas 装配版本漂移病族（`atlas:duty-review/bugs.md:56`）何层负责钉版：调度层 digest 还是 Atlas MANIFEST？——该问题**已在 `bugs.md:56` 挂起待批**（正式解法 = `install.sh --update` 重装配，等你批），本文不另起、仅并引。

## 7. 评审记录

**已评审（2026-12-16 tech-proposal-reviewer 单评审人一轮对抗评审）：需修改后通过（修后通过）。** 1 Critical + 8 Major + 7 Minor，全部处置。Critical = §3.1 对六份 AX docs 的内容描述与「均未读」自相矛盾——已改为「README 提及，未核」并补全未读清单（`session.md`、`observability.md`），另补读 `docs/runner.md` 头部列为 §4-F。Major = M1 RFC 文件名补齐 `-and-test-discipline-absorption`；M2 `install.py:33-34` 行号漂移改 `:572-596`（并记入核错表）；M3 G0 为主引（`SKILL.md:240`）、结论改「暂不立项 / 维持观察」；M4 §4-E 与 §5 的挂起/恢复表述分清（E 是对照件、不抄的是基础设施实现）；M5 runner 契约补为 §4-F（正对 `RFC-20261103-10:50` ② 迁出）；M6 并引 `ANALYSIS-20261205-07`（K8s 不抄在先裁定）；M7 删「最完整」最高级；M8 并引 `bugs.md:56` 在办待批；Minor = 项目自足锚点改 `DESIGN.md:560` / `QUEUE.md:191`、`atlas_check.py:603`、dispatch 注入区间改 `:57-137` + 结构召回 `:140-196` / `recall.py:500`、QUEUE 行落于文件尾待归位、并引 `QUEUE.md:77`、头注更新、`AX:DESIGN.md` 归属。**第二路双评未跑（如实标注）**：成本考虑；如需可另会话贴「补评 ANALYSIS-20261216-02」。
