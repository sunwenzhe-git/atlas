# ANALYSIS-20261205-06：gortex 证据门控代码智能机制评估

> 状态：**已双评（2026-12-05 tech-proposal-reviewer 一轮对抗评审，修后通过）· 判不立项**
> 来源：[zzet/gortex](https://github.com/zzet/gortex)；取证 = README（GitHub 页预读）+ `docs/contracts.md` + `docs/multi-repo.md`（前 300 行）+ `docs/wire-format.md`（经 7897 代理抓取后本地读）
> 口径：四份文档口径已读（main 分支；抓取时点 HEAD ≈ `467f945`，2026-12-05——近似锚，非逐字节固定）；2,813★（+706/周）为榜单快照未独立复核；README 口径 Apache-2.0，LICENSE 文件未逐字核；代码未读；**−27.4% token 节省为仓内自报 bench，未独立复核勿直引**；**外部原件未归档（本轮可写面限定），升室复核须按上述 HEAD 重抓**
> 初判一句话（v2，按评审实核修订）：**判不立项**（适用门 = G1：现役面无消费缺口）——五件可抄件：C4/C5 已有等价或判不抄；**C1 改判「同病灶半等价旁证」**（『副本内容改变判据归因』面在 Atlas 为**在案开放缺口**〔QUEUE:73；D92③ 原文「不采……留待独立 RFC」〕，gortex 双门 = 该行升室时的外部旁证形态，**不是已落地等价**）；C2/C3 挂观察（**C2 获自家在案实证增强**：bugs.md 图谱通道段「写死 `CALLS` / impact 叶面失真」即「推断当事实」的 Atlas 先例）。本件最高价值 = 「死索引是看起来像成功的失败」病灶命名与三处出声设计。

## 口径与复核声明

| 外部口径 | 核验程度 |
|---|---|
| 8 类契约检测 + canonical ID 归一 | `docs/contracts.md:14-25` 文档口径 |
| Temporal env-helper 白名单 / 归因档位（具名两档）/ fail-soft | `docs/contracts.md:42-72` 文档口径 |
| workspace 归属规则（operator config 单一授权源） | `docs/multi-repo.md:19` 文档口径 |
| 死 watcher 三处出声 + 读工具附 `index_frozen` | `docs/multi-repo.md:286-298` 文档口径 |
| GCX1 −27.4% / 100% round-trip / golden parity | `docs/wire-format.md:7-10,374-380` **自报数字未独立复核** |
| 解析面「tree-sitter / regex / 签名森林」三层 | **README 预读口径，未入本轮取证档案**，不作立论证据 |
| 取证提交锚 | main @ `467f945`（2026-12-05，近似锚：抓取与取 SHA 同日，未逐字节固定）；原件未归档，升室须重抓 |
| 星数 / 增速 | 榜单快照，未独立复核 |

## ① 病灶与 Atlas 对应面对照

### 1.1 外部病灶假设

两条：① 解析产物把推断与事实混装（无归因分档）⇒ 归因分层（inferred visible / speculative hidden 两档，具名以取证档案为准）+ 每条边带 provenance/tier/confidence；② 索引停滞看起来像成功（图还能答、状态还显示 fresh，但答案全部来自停止前进的图）⇒ 死 watcher 三处出声。

### 1.2 Atlas 对应面（评审实核后修订）

- **structure 环适配器闸**历史三案同根 =「形态缺口系统性骗过既有闸」（`duty-review/bugs.md` structure 段段首归纳：#15 路由表漏 / #16 渲染丢行 / #8 落点漂移，均已修出库）。
- **图谱通道已收窄，且留有病案实证**（`duty-review/bugs.md` 图谱通道段）：前端栈近乎零收益（JSX 组件引用零调用边，**atlas 侧写死 `CALLS`**）+ **impact 组件叶面失真**——「无证据断言边类 + 推断进消费面」即 C2 所指病灶的 **Atlas 在案先例**；后端索引库硬约束 D77③；「勿以缺陷重报，重开需 DR1 旧行号 + 新证据」。
- **新鲜度病已立多门**：map 快照/新鲜度门缺席守卫（bugs.md 2026-10-25 合成靶场批行）；`.atlas-run/` 指纹假漂移 #31（`RFC-20261103-09` 出库锚）；装配副本新鲜度**check 面握手**（`RFC-20261129-01` 落刀批 `35e30c2`——升 check 时出声，非读面内联）。
- **装配漂移族在案口径**：`DESIGN.md:553` D92③ 原文 =「**不采**（issue 建议③）：给装配版本门加副本内容抽检……未立案就上判据 ⇒ 回灌批在路即 WARN 风暴，**留待独立 RFC**」——即**可重开的未落地裁决**，不是已落地治理；QUEUE:73 副本侧篡改复算缺口行（2026-11-29 登记）明记该面开放：副本被手改时对账门全程报 ok、完全无声；QUEUE:25 目录化行口径同为「重开 D92③ 需新证据（DR1）」。
- **同域在案行**：Understand-Anything 行（2026-11-30 已深读判不立新 RFC，消费接线挂 `RFC-20261127-03` P1/P2）。本件与其同域，新形态 = 边 provenance 进 wire format + 「repo 自助配置不能改变语义归因」。

## ② 机制拆解（文件与行为证据）

### 2.1 契约规范化与归因档位（contracts.md）

- 8 类契约检测表（:14-23：HTTP / gRPC / GraphQL / 消息主题 / WebSocket / 环境变量 / OpenAPI / Temporal）；canonical ID 归一 `http::GET::/api/users/{id}`（:25）；`contracts check` 找 mismatch/orphan（:10-12）；动态 topic 名抑制（:19 「dynamic topic names suppressed」——不确定的就不建）。
- **Temporal env-helper 白名单**（:42-51）：内建五名（`GetEnvOrDefault` 等）→ `temporal_env_source=allowlist` → **inferred (visible) tier**；名字含 env 的其他 helper → `temporal_env_source=heuristic` → **speculative (hidden) tier**。（归因档位取证档案具名两档；README 另述的「三层解析面」未入档案，不作立论。）
- **repo 自助晋升须双门**（:53-72）：项目本地 `.gortex/temporal-allowlist.yaml`（git-ignore）**且**环境门 `GORTEX_ALLOW_LOCAL_TEMPORAL=1` 同时开才生效；理由原文「because a checked-out repository could otherwise change how the indexer attributes dispatch」（:62-66）——**检出仓的内容不得改变索引器对自身的归因，除非 operator 显式开门**。
- **fail-soft 三连**（:68-72）：门未设 / 文件缺失 / 格式坏 ⇒ 一律「无额外名字」；「you never lose edges by getting this wrong — you only lose the promotion to the visible tier」——配错只失去晋升，不失去边。

### 2.2 workspace 归属与权限面（multi-repo.md）

- workspace slug = 图查询硬边界（:7-9）；**仅 operator config（`~/.gortex/config.yaml`）可把两仓放进同一 workspace**；repo 自报名不能占用他仓已用名；「Nothing is written back to your config」(:19)。
- repo 自带 `cross_workspace_deps` 被**忽略 + 一次警告**（:19）——仓库不能自声明跨 workspace 依赖。
- worktree 认定须 git 自身 back-link（`<common>/worktrees/<name>/gitdir`）：「a hand-written `.git` file cannot join another repository's family」(:19)。
- **agent 会话侧 track 被拒时指名让人跑 CLI**（:76-77）：「The refusal names the `gortex track <path>` command to run from a terminal」——agent 无 force 通道，`force` 参数被拒。
- 根目录拒绝清单（:44-77）：home 祖先 / 系统树 / 隐藏目录；`--force` 只对 operator 通道开放且记录 `allow_broad_root`。

### 2.3 「死索引」三处出声（multi-repo.md）

- 病灶命名原文（:286-289）：「A dead watcher is **the one failure mode that looks like success**: the graph still answers, `gortex repos` still prints `fresh` (it compares indexed SHA against `git rev-parse`, **not against what the watcher is doing**), and every answer comes from a graph that stopped advancing。」
- 三处出声（:290-298）：① 启动时 `daemon: some repositories are not being watched` 具名首个原因；② 健康推送 `degraded` 携 `watch_degraded`；③ **读工具响应内联** `index_frozen` + 原因——「so an agent sees it without polling」。

### 2.4 GCX1 wire format（wire-format.md）

- tab 行式、round-trippable、版本头；median −27.4% tiktoken / 100% round-trip（自报 bench :7-10）；未知版本拒绝 + 透明回退 JSON（:400-404）；字段布局版本内冻结、新增走 GCX2（:405-407）。
- golden fixtures + Go/TS 双实现 byte-for-byte parity：「Any drift between `gcx-go` and `gcx-ts` MUST fail that test before any other CI step」(:374-380)。
- **边 provenance 进 wire format**：`find_usages` 每条边带 `origin`（`lsp_resolved` / `lsp_dispatch` / `ast_resolved` / `ast_inferred` / `text_matched`）+ `tier` + `confidence` 0..1（:190-193）——「推断程度」随数据行走，消费端可判。

## ③ 可抄件清单（逐件给迁移形态；v2 按评审实核修订）

| # | 可抄件 | 外部证据 | 迁移形态 | 处置 |
|---|---|---|---|---|
| C1 | 「repo 自助晋升须 operator 双门 + fail-soft 只失晋升」 | contracts.md:53-72 | **同病灶半等价**：升级通道面已有治理（D92② 干跑闸 + `35e30c2` 分发层握手）；**『副本内容改变判据归因』面为在案开放缺口**——D92③ 原文「不采……留待独立 RFC」（`DESIGN.md:553`）+ QUEUE:73 副本侧篡改复算缺口行开放在案（副本手改 ⇒ 门报 ok 完全无声；`bin/atlas.js:431-433` 副本优先）。gortex 双门 + fail-soft = **QUEUE:73 行升室立案时的外部旁证形态** | 无动作维持；**与 QUEUE:73 / QUEUE:25 互相并注**（同锚别动两次）；:73 行升室时按 DR2 引本件对照 |
| C2 | 边 provenance 随数据行走 | wire-format.md:190-193 | 图谱通道若按 DR1 重开，结构事实边带 provenance 列，防「推断当事实」；**在案实证 = 写死 `CALLS` / impact 叶面失真（bugs.md 图谱通道段）——C2 即该病的机制级解法候选，DR1 重开时的直接对照锚** | 挂本行升室弹药（消费面现被 D77/D78 关闭；重开需 DR1） |
| C3 | 「死索引」病灶命名 + 读面内联新鲜度 | multi-repo.md:286-298 | Atlas 现有等价 = **check 面握手**（`35e30c2`：升 check 时出声）；与读面内联的本质差别 = **出声位置**（每次 check vs 每次读）——Atlas 无常驻读工具面，**banner 不等价于此形态，勿误当等价物** | 挂观察（atlas CLI 读面扩容时对照） |
| C4 | 「agent 无 force 通道，拒时指名让人跑 CLI」 | multi-repo.md:76-77 | D103 先例（WARN 改给出路含命令原型，钉 + 变异 M93；QUEUE 归档案 7 口径） | 已有等价 |
| C5 | GCX1 本体 | wire-format.md 全文 | Atlas 结构事实消费面是 MD 渲染 + docs/map，无 token 密集 MCP 输出面 | 判不抄 |

## ④ 不抄件及理由

- **多仓 workspace / monorepo 索引本体**：Atlas 无跨仓索引需求；图谱通道收窄裁决在案（bugs.md 图谱通道段，重开需 DR1）。
- **daemon 内存调优 / OS 适配 / watcher 工程面**：工程细节，无机制参考。
- **MCP 工具面（README 口径「175 (configurable) tools」，未入取证档案核）**：与 ffmpeg-skill 行 SPEC 同域，且 Atlas 无「工具 schema 平行双维护」病（该行 2026-11-29 已判不立项留弹药）。

## ⑤ RFC 起案建议

**不立**（适用门 = G1：现役面无消费缺口；图谱通道重开需 DR1 新证据，bugs.md 图谱通道段在案）。三件弹药去向：C1 旁证归 QUEUE:73 行（升室时对照）、C2/C3 挂本行。前置问题：图谱通道若重开，provenance 列是否进事实区 schema——届时以本行 + Understand-Anything 行同批复核（同域，同锚别动两次）；证据链升室时按抓取时点 HEAD（`467f945`）重抓复核，行归档后对照锚由本备忘正文承载。

## §评审记录

- **轮次**：2026-12-05 tech-proposal-reviewer 一轮对抗评审（只读；外部行号引文逐条对档实核 + Atlas 侧锚点逐条实核，25 次工具调用）。
- **总评**：需修改后通过；「判不立项」本身成立——五件无一翻案，图谱通道重开的 DR1 闸门引用正确；但 C1 处置依据引用失真（Critical 级）必须修后才能回写。
- **意见四分法处置**：
  - C-1（C1「已有等价治理（D92③）」引用失真：D92③ 实为「不采·留待独立 RFC」的开放裁决，且漏并注 QUEUE:73 开放行）→ **必修，已改**：C1 改判「同病灶半等价旁证」，补 `DESIGN.md:553` / QUEUE:73 / QUEUE:25 三锚，行内升室判据补第三触发「:73 行升室立案时 ⇒ 对照 C1」。
  - M-1（QUEUE 行 ①/③ 机制表述在取证文档零命中——README 预读口径混入行内；② 无处置；④ 缺自报标记）→ **必修，回写时改**：QUEUE 行 ①-④ 按取证已核口径重写，补自报尾注（见 QUEUE 行回写）。
  - M-2（C2 漏并注 bugs.md:58 写死 CALLS / impact 叶面失真在案实证）→ **采纳，已改**：C2 迁移形态补在案实证与「机制级解法候选」定位，§1.2 补引。
  - m-1（「三档」计数无据，两文档口径打架）→ 采纳，已改：归因档位改「具名两档」，README 三层解析面降为「未入档案、不作立论」。
  - m-2（行号差一：:285→:286、:77→:76-77）→ 采纳，已改（DR1 语境行号必须可复算）。
  - m-3（「175」未标口径）→ 采纳，已改：④ 补口径标注。
  - m-4（取证未钉提交）→ 采纳（范围内收窄）：补抓取时点 HEAD 近似锚 `467f945`；原件入 archive 超出本轮可写面，升室须重抓。
  - m-5（§5 未点名 G 门）→ 采纳，已改：补 G1。
  - m-6（C3 精化：出声位置差别）→ 采纳，已改：C3 写明「check 面握手 ≠ 读面内联，banner 勿误当等价物」。
- **修后结论**：判不立项成立。评审净效果 = 一处引用失真被纠正（D92③ 性质）、一条自家在案实证被并入（写死 CALLS / 叶面失真 → C2 增强）、行内机制口径与取证档案对齐（回写时落）。

## §拍板记录

- **拍板（2026-12-05，维护者原话「都按你推荐的来」）**：判不立项成立；观察行维持（升室判据见 QUEUE 行）；无 RFC、零改动。与 §评审记录修后结论一致，本备忘闭环。
