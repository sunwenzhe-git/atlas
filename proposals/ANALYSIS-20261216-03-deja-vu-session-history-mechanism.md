# ANALYSIS-20261216-03：deja-vu 本地会话历史索引、决策时效与压缩恢复——机制备忘

> **来源批次**：2026-12-16 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「deja-vu 本地会话历史索引 + 决策时效」的一行（用标题指代，不用行号）。
> **仓库**：[vshulcz/deja-vu](https://github.com/vshulcz/deja-vu)。
> **取证**：HEAD `31c7e46`（`commits.atom` 最新条目，提交标题「fix: prune doctor/install store walks and stabilize ingest diagnostic…」，2026-12-16T00:44:54Z）；取证日期 2026-12-16；只读抓取 README、`docs/ARCHITECTURE.md`（头部）、`docs/compaction.md`、`docs/SECURITY-MODEL.md`（头部）；未克隆。未读 = `docs/readme/*`、`docs/guide/*`、源码、benchmark 驱动。
> **许可证**：MIT（LICENSE 头部已核「MIT License」/「Copyright (c) 2026 Vladislav Shulcz」）。
> **外部数字口径**：星数 1,915★（榜单快照，+44/日、+147/周）**未独立复核，勿直引**；benchmark 数字、索引耗时、token 节省、支持 harness 数量均为外部自报（README:368-380 自述驱动随仓，未运行）。另：榜单描述写「53 coding agents」、README 写 55——数目有漂移，按 README 自述记 55，未逐行点数。
> **读法**：只用 curl 只读抓取原文，外部仓库一行未运行。
> **引用约定**：下文不带前缀的路径/行号指外部仓库 deja-vu@`31c7e46`；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：双评状态见 §7。

## 0. 一句话结论

**判不立项（G1 无病案 + 收益证据亦无实测，`atlas:skills/atlas-ablate/SKILL.md:241`）。** deja-vu 把「既有会话日志」就地索引成可检索记忆（0 LLM 调用），并带三件与 Atlas 观察行高度同题的机制：**决策生命周期 + 引用陈旧告警**（挂「自维护事实的时效锚」行 `atlas:duty-review/QUEUE.md:22`）、**/compact 后的有界恢复包**（挂 plannotator 行「压缩存活回注」观察件 `atlas:duty-review/QUEUE.md:61`）、**仓内记忆的 merge=union + 内容哈希行**（挂「并行多会话规划文件与账本隔离」行 `atlas:duty-review/QUEUE.md:119`）。多数是 host 层/产品形态，C/E 是 git/装配机制；Atlas **无索引、无持久化消费面**（仅 `atlas:scripts/text_surface_usage.py:8` 手导只读统计会话读取次数，无索引），也无病案，不立 RFC、零改动。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 1,915★（+44/日、+147/周） | 2026-12-16 榜单快照，未独立复核 | 标自报 |
| 支持 harness 数量 | README 顶部「55 coding agents」/ 榜单描述「53」/ `docs/ARCHITECTURE.md:8`「fifty-five coding agents plus deja's own notes」/ `docs/SECURITY-MODEL.md:88`「fifty-six `deja sources` prints」 | 榜单 53、README 55、仓内 55/56 自漂；一律标自述，不引数目作证据 |
| 许可证 MIT | LICENSE 头部逐字核「MIT License」/「Copyright (c) 2026 Vladislav Shulcz」 | 已核 |
| 「0 LLM calls, $0 API cost」「4% footprint」「~50 ms freshness checks」 | README 自述，未运行验证 | 标自报 |
| 88.9% hit@1 LongMemEval-S / 97.2% R@5 / LoCoMo 71.9% / 58% token reduction / 13.6 s index 19,195 sessions / 0.7–0.8 ms | README:368-380 自报；注明「Reproducible drivers ship in the repository」，本备忘未跑 | 标自报，勿直引 |
| 支持 harness 含 ZCode | `docs/ARCHITECTURE.md` 源解析表列「ZCode | `zcode.go` | JSONL under `~/.zcode/projects`, plus the CLI's `db.sqlite`」 | 已核（文档口径） |
| 许可证 MIT | README badge「MIT License」；LICENSE 全文未逐字读 | 标「README 口径」 |
| 「does not modify the source session stores」 | `docs/SECURITY-MODEL.md` §Data flows 自述；SQLite 经本地 `sqlite3` 读 | 按原文口径 |

## 2. ① 病灶与 Atlas 对应面对照

| deja-vu 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **决策生命周期 + 时效**：`promote --state accepted|rejected|superseded`（被拒做法在后续命中时标记，`--state accepted` 撤销）；搜索时引用的 workspace 文件在会话后变化 ⇒ 告警（README:60、:199）；恢复包比对 repo HEAD/分支/工作区指纹并给出「未变 / 已变（带捕获时 commit）」裁决，**改变 / 部分 / 不可用指纹必须重新验证，不得把旧结论当现况**（`docs/compaction.md` §Automatic compaction recovery） | 「自维护事实的时效锚」观察行（`atlas:duty-review/QUEUE.md:22`：旧数字当现证，候选形态 = 引用前回源 + 「（YYYY-MM-DD 复核）」）；`docs/map/index.md:4`「锚定版本 …（2026-11-19 复核）」；env-reds「最近复验」 | 同题外部实现：把「事实会过期」做成可查的裁决（未变 / 已变 / 不可用），不是口头纪律。Atlas 行处观察期（至 2027-01-05，零实例归档），无病案 |
| **/compact 后恢复包**（`docs/compaction.md`：hook-precompact 捕获目标 / 结论 / 验证命令 / 未决项；keep-until-closed 列表 ≤12 行且 ≤40% 包体；standing instructions ≤8 行 ≤1000 字节；恢复包 4 KiB 上限含 untrusted-history 框；助手结论标「reported claims」；验证命令按 harness 退出码判 passed/failed，未录输出记 unknown；同会话/工作区只给一次） | plannotator 行（`atlas:duty-review/QUEUE.md:61`）——拍板结论「压缩存活回注更正为唯一有远期消费方的观察件；重开判据 = 并行派工/多会话消费形态出现」；宿主层能力（Atlas 不是 host） | 同域外部样本 +1：该观察件从「一段自述」变成「有实物实现」；但消费方在宿主，Atlas 无机器消费面，不改变重开判据 |
| **否决留痕**（`--state rejected` 标记被回退做法，后续命中时可见） | 去重跳过纪律 = `atlas:duty-review/TRENDING-WEEKLY-PROMPT.md:58`「已否决方向引用 QUEUE 归档区对应行径行跳过」；防复读机裁决 = `atlas:duty-review/QUEUE.md:191`（retry/托管沙盒不采）；收窄注记；错题本行（`atlas:duty-review/QUEUE.md:71`） | 同向：外部把「否决/回退」做成可检索状态；Atlas 在 ARCHIVE/QUEUE 行做同样的事（文本纪律），无消费面差异 |
| **仓内记忆 `.deja/memory.jsonl`**：内容哈希排序 JSON 行、写时脱敏（秘密命中即拒绝入档）、`.deja/.gitattributes` `merge=union` 让并行分支追加可干净合并、克隆仓默认以不受信框架加载（`{"activations":{"auto":{"repo":false}}}` 关钩子注入）（README:140-150） | 账本 append 通道（`atlas:duty-review/README.md:17`；`atlas:proposals/RFC-20261209-01-evolvable-batch.md`）；「账本定点改写原语」行（`atlas:duty-review/QUEUE.md:96`，v1 = 追加新行、末行生效、不做定点改写）；「账本写通道机器检测面」行（`:95`） | 同题另一面：Atlas 的 append 通道解的是**同机双进程并发**；deja-vu 的 merge=union 解的是 **git 并行分支合并**。Atlas 若出现账本分支合并冲突实证，这是现成参照；现无病案 |
| **会话→行归因**：`restore`（找回被替换的未提交改动）、`blame <file>:<line>`（哪次会话写了或替换了该行）、`origin`（commit/行回溯源会话）；索引编辑 span、打开文件、带退出码的 shell 命令（README:58；`docs/SECURITY-MODEL.md` §Local reads） | `RFC-20261122-08` 行级锚定 WARN 测量面（`atlas:proposals/RFC-20261122-08-line-anchoring-warn-measurement.md`）；`RFC-20261210-02` 盲评出包仪器 | 同域不同题：Atlas 锚定的是评审引用行号复算，deja-vu 归因的是「谁改了这一行」；外部样本，无消费面 |
| **写侧内容只存哈希**：agent 写入文件的「新文本」按行（≥24 字符）存 64 位哈希，永不存文本——「归因只需相等，不需字节」；`DEJA_INDEX_PATHS/COMMANDS/EDITS/WRITES/TOOL_OUTPUT` 逐项开关；`deja forget` 永久排除；CI `audit --fail-on-secrets`（`docs/SECURITY-MODEL.md`） | 「零业务上下文」硬约束（`atlas:shared/global-rules.md:136`）；上报出站边界 | 外部同向：脱敏/最小化存证的设计先例；Atlas 是出站方向纪律，deja-vu 是本地索引存储面，无冲突 |
| **guidance marked-block 重写**：install 给检测到的 30+ harness 写用户级指引；重跑只重写 deja 自己的 skill 或标记块、不动周围用户内容（README「User-level guidance targets」） | 指针块幂等注入（`atlas:patches/project-wiring/apply-wiring.py:57-58` `ATLAS_START`/`ATLAS_END` 整段替换）；手写区填实纪律（`atlas:apply/reference.md:31`）；升级同步出声提示观察行（`atlas:duty-review/QUEUE.md:74`） | 同向：标记块/托管块的「只改自己拥有的」纪律，与 spec-kit 行的托管块所有权建议同域（`atlas:duty-review/QUEUE.md:122`） |
| **跨 harness handoff packet**：`deja handoff --to codex` 传目标 / 约束 / 触碰文件 / 已过检查 / 未竟事项（README:57、:232） | 任务内派工上下文包 = `assemble_curated_context`（`atlas:_support/workflow_dispatch.py:57-137`）；人工交接文档 = `handoff/` 目录；Atlas **无跨会话 / 跨 harness** 状态传输面 | 形态对照：handoff packet 是宿主侧跨会话搬运，Atlas 的 dispatch 包是同一任务内注入；判不抄（见 §5），仅记形态（对应 QUEUE 行参考点④） |
| **就地索引既有会话日志（0 LLM 调用）** | Atlas 已有**手导只读**消费面 = `atlas:scripts/text_surface_usage.py:8`（`--transcripts <dir|file>` 统计每份文本在宿主导出的会话记录里被读取的次数 / 会话覆盖率 / 首次读取回合）；另有 `:165-171` 解析 user 轮、`:174` 从 tool-call 取读取路径、`:246-248` 算会话覆盖率 | 同题半程：消费面存在但**无索引、无持久化、无被动召回**；deja-vu 的索引机制本身无消费方（G0 降级表述依据） |

**病案判断**：Atlas 无「旧事实被当现证导致返工」「压缩后丢关键上下文」「账本分支合并冲突」「行级归因」四类真实病案；时效锚行与 plannotator 行的升室判据均未触发。G1 不满足。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 索引模型（`docs/ARCHITECTURE.md`、README）

- **就地索引 55 家 harness 的既有会话存储**（JSONL / SQLite / Markdown）：源解析表逐家列输入路径，含 Claude Code（`~/.claude/projects`）、Codex（`~/.codex` rollout JSONL，`.jsonl.zst`）、opencode（SQLite）、Cursor（SQLite state stores）、Gemini CLI、Antigravity、Qwen、pi、Copilot CLI、Cline、Goose、Kimi Code、OpenClaw、DeepSeek Harness、Windsurf、CodeBuddy、TRAE CLI、Muse Code、MiniMax Code、Zed、Devin CLI、Crush、Cherry Studio、Kilo Code、Kiro、Command Code、**ZCode（`~/.zcode/projects` JSONL + CLI `db.sqlite`）**等。
- **索引文件**（`docs/SECURITY-MODEL.md` §Local writes）：`records.bin`（脱敏消息记录）、`buckets/*.bin` + `*.ov` overlays（倒排 postings）、`frictext.bin`/`recoffsets.bin`、`commands-state.bin`、`manifest.gob`/`sessions.gob`（源文件状态、会话元数据、脱敏计数、同步水位、导入去重键等）、`experience.gob`。索引在 `~/.cache/deja/index.db`；增量维护自述 ~50 ms（自报）。
- **入口**：CLI（`deja "jwt refresh token"`、`deja handoff --to codex`、`deja sync ssh devbox`、`deja restore`、`deja blame`、`deja review`、`deja remember` 等，README:44-50、:199-235）、TUI、MCP server、生命周期钩子。`deja bench block` 等基准驱动随仓（未跑）。

### 3.2 压缩恢复包（`docs/compaction.md`）

- **触发**：`hook-precompact` 在宿主压缩会话时读当前会话（Claude Code / Codex / CodeBuddy 用有界 tail reader；其余宿主经源注册表）；无模型调用。
- **提取**：用户目标、助手结论、记录的验证命令、未决/冲突项（按形状识别：`Gap:` / `Осталось:` / `Still open:` 等标签开头）；「Keep until closed」列表（≤12 行：3 awaiting / 4 verdicts / 3 rechecks / 其余 open items，≤包体 40%；新捕获读旧列表并丢弃已被转录关闭的项，两轮未动老化出列）；standing instructions（同会话用户指令句，≤8 行 ≤1000 字节）。
- **交付**：同会话/工作区的下一次 session-start / prompt / tool 钩子返回一次；**4 KiB 上限含 untrusted-history 框**；助手结论标「reported claims」；验证命令按 harness 退出码判 passed/failed（否则按输出规则，未录输出 = unknown）；**比对 repo HEAD / 分支 / 工作区指纹，给「未变 / 已变（带捕获 commit）」裁决；改变 / 部分 / 不可用 ⇒ 必须重新验证**。
- **边界**（§Storage and limits）：每对会话/工作区只留最新包（≤32 对，24 KiB/包）；包不进 sync 导出；读至多 4 MiB 尾 + 64 KiB 头；提取器至多 64 条记录 / 32 KiB 文本；git 子进程共享 750 ms 截止；未跟踪文件哈希止于 4,096 文件 / 1 MiB / 8 MiB；忙碌或不可读存储按 best-effort miss。

### 3.3 决策生命周期与时效（README:60、:199、:232-235）

- `deja promote <id>` 把转录结论提升为策展笔记，`--state accepted|rejected|superseded`，`--repo` 落 `.deja/notes.jsonl`；`deja repo add <id>` 落 `.deja/memory.jsonl`（需人工 `git diff` 后像代码一样提交，不自提交）。
- 「被拒绝做法在后续命中时被标记」「引用的 workspace 文件在会话后变化 ⇒ 搜索告警」；`deja review` 对工作区/差异/修订查历史会话与 `repo:` 决策（README:235）。
- 注意与 Atlas 同名异义：Atlas `duty-review/promotions/schema.json` + `scripts/promotion_readiness.py` 的 promotion 是「证据绑定门禁升档」；deja-vu 的 promote 是「记忆条目的策展提升」。两者只是英文同词，机制不同。

### 3.4 仓内记忆与合并（README:140-150）

- `.deja/memory.jsonl`：写时脱敏（秘密命中拒绝）；排序内容哈希 JSON 行；`.deja/.gitattributes` 配 `merge=union`；`deja repo candidates` 列候选 → 人工 `repo add` → 人工提交。
- 克隆仓把 entries 以 **untrusted framing** 加载：`policy.json` 的 `{"activations":{"auto":{"repo":false}}}` 关闭钩子注入。

### 3.5 安全模型（`docs/SECURITY-MODEL.md`）

- 本地读：解析源存储（SQLite 经本地 `sqlite3`），不改源；索引消息/元数据、工具调用记录、shell 命令、工具输出、编辑替换 span（逐字源，供 `restore` 还给用户）；脱敏与对话文本同一遍；`DEJA_INDEX_*` 逐项关闭；导入自他机的记录也走同一开关。
- 写侧只存哈希（§1 表）；删除保证 = `deja forget` 跨重建排除 + `~/.config/deja/exclude` 过滤项目/整 harness。
- 隐私：本地无远程推理；网络请求仅显式 `update`/`sync ssh`/`doctor` 版本检查/配置的 `embed`/每日版本检查（可 `DEJA_OFFLINE=1` 关）。
- 已知凭据形状（云/服务商 key、bearer、JWT、PEM/PGP、凭据 URL、CLI 密码参数、高熵赋值）索引时替换为 `[redacted:<kind>]`。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **事实时效三件**：`accepted/rejected/superseded` 状态 + 引用文件变动告警 + 指纹裁决（未变 / 已变 / 不可用 ⇒ 必须重验） | README:60、:199；`docs/compaction.md` §Automatic compaction recovery | 并注「自维护事实的时效锚」行（`atlas:duty-review/QUEUE.md:22`）作外部实现参照；Atlas 行仍处观察（至 2027-01-05，零实例归档），不提前立项 | 无改动（观察） | 观察 |
| B | **有界恢复包**（keep-until-closed 列表、standing instructions、claims 标注、exit-status 定 passed/failed、unknown 留 unknown、4 KiB 上限 + untrusted 框） | `docs/compaction.md` | 并注 plannotator 行「压缩存活回注」观察件（`atlas:duty-review/QUEUE.md:61`）作外部样本 +1；消费方在宿主，Atlas 不重开 | 无改动（观察） | 并注 |
| C | **仓内记忆 merge=union + 内容哈希排序行 + 克隆仓 untrusted 默认** | README:140-150 | 挂「并行多会话下的规划文件与账本隔离三例」行（`atlas:duty-review/QUEUE.md:119`，含「多分支下账本合并对账未真跑验证」）；`QUEUE.md:96` 的升室判据只覆盖同机两会话定点改写、不覆盖 git 分支合并，故不挂 `:96` | 无改动（观察） | 观察 |
| D | **写入内容按行哈希（不可读）做归因** | `docs/SECURITY-MODEL.md` §Local reads | 只记形态：脱敏存储设计小样；Atlas 无本地会话索引面 | 零改动 | 不同方向、无冲突 |
| E | **标记块 / 托管块重写**（只重写自己的标记块，不动周围用户内容） | README「User-level guidance targets」 | 已有载体 = 指针块幂等注入（`atlas:patches/project-wiring/apply-wiring.py:57-58`）+ 手写区填实（`atlas:apply/reference.md:31`）；与 spec-kit 行托管块所有权建议同域（`atlas:duty-review/QUEUE.md:122`） | 零改动 | 外部同向 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| 55 家源解析器 / Go 索引引擎 / TUI / MCP server / `sync ssh` | 产品与宿主层形态；Atlas 无索引、无持久化消费面（仅 `atlas:scripts/text_surface_usage.py:8` 手导只读统计） |
| 跨 harness handoff 传输（`deja handoff --to codex`） | Atlas 无跨会话 / 跨 harness 状态搬运面；最近的对应物是同一任务内的 dispatch 上下文包（`atlas:_support/workflow_dispatch.py:57-137`）与人工 `handoff/` 文档；无消费面，判不抄、仅记形态（对应 QUEUE 行参考点④） |
| 「0 LLM 调用」路线 | 与 hindsight 的 LLM 驱动归纳是两条路；Atlas 无跨会话记忆服务（仅单任务召回快照面，见 `ANALYSIS-20261216-04`） |
| 把「promote」术语带进 Atlas | 撞 `atlas:duty-review/promotions/schema.json` 既有「promotion readiness」含义（证据绑定门禁升档），同名异义会制造混乱 |
| benchmark 数字（hit@1 / token 节省 / 索引耗时） | 外部自报未独立复核；只能作形态佐证 |
| `deja restore/blame` 做 Atlas 评审工具 | 消费面不同（会话→行归因 vs 评审行号锚定）；无病案 |

## 6. ⑤ RFC 起案建议

**不立 RFC。** G1 不满足：Atlas 仓内无对应病案；三件可抄件全部挂既有观察行的升室判据（时效锚 / plannotator 压缩回注 / 账本原语），由维护者在各自判据触发时决定是否引用本备忘。

**前置问题清单**（呈维护者，不代判）：
- 抄件 A 是否要等时效锚行的「≥3 实例或成本份额 >5%」触发时，一并对照 deja-vu 的「指纹裁决」形态？
- 抄件 B 的「压缩存活回注」若无并行派工/多会话消费形态，是否只留外部样本、不重开 plannotator 行？
- 抄件 C 是否需要等「账本并行分支合并」真实病案才议 `merge=union`（当前账本 append 通道只解同机并发）？

## 7. 评审记录

**已评审（2026-12-16 tech-proposal-reviewer 单评审人一轮对抗评审）：修后通过（无 Critical）。** 5 Major + 6 Minor，全部处置。Major = M1 引文错配（「已否决方向……跳过」实住 `TRENDING-WEEKLY-PROMPT.md:58`，与 `QUEUE.md:191` 的 retry/沙盒裁决分列）；M2 `single-source.md:81` 是机制叙事文档纪律、不足以证「只改自己块」，改锚 `apply-wiring.py:57-58` + `apply/reference.md:31`；M3 参考点④ handoff packet 漏映射——补 §2 一行 + §5 不抄一行（对应 `workflow_dispatch.py:57-137` 与 `handoff/`）；M4 「无消费面」绝对化——已降为「无索引、无持久化消费面」，并补 `text_surface_usage.py:8` 手导只读消费面；M5 抄件 C 触发面错配——改挂 `QUEUE.md:119`（多分支账本合并对账未验证），并注明 `:96` 只覆盖同机两会话定点改写。Minor = 外部 55/56 自漂补记、抄件 D 关系改「不同方向」、§0 限定「多数是 host 层」、G1 补「收益证据亦无实测」、§7 回填、LICENSE 实核升级为「已核」。**第二路双评未跑（如实标注）**：成本考虑；如需可另会话贴「补评 ANALYSIS-20261216-03」。
