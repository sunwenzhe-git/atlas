# ANALYSIS-20261212-01：gstack 公开对照实测（删输家）与 skill 契约钩子——机制备忘

> **来源批次**：2026-12-12 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「gstack 公开对照实测删输家」的一行（用标题指代，不用行号——账本行会随归档移动）。
> **仓库**：[garrytan/gstack](https://github.com/garrytan/gstack)。
> **取证**：HEAD `dcd1627d9`（`git rev-parse --short=9 HEAD` 实测与取证锚一致），提交时间 2026-12-12 00:52:51 -0800，
> 提交标题「Add active-category eval design and loop practices to /eval plan (#5304)」；取证日期 2026-12-12；
> 克隆方式 `--depth 1`（未查提交史）；克隆落在 `/tmp/tw-20261212/repos/gstack`（临时目录，未归档）。
> **许可证**：MIT（`LICENSE:1`「MIT License」，`LICENSE:3`「Copyright (c) 2026 Garry Tan」；全文 1,066 字节，是标准 MIT 条款）。
> **外部数字口径**：本备忘转述的百分比、分数、成本、样本量、日期、星数，全部是外部仓库**自报，未独立复核，勿直引**。
> **读法**：只用 Read 与只读的 grep / sed 取证，外部仓库一行代码未运行，未执行其中任何安装或脚本指令。
> **引用约定**：下文不带前缀的 `路径:行号` 一律指外部仓库 gstack@`dcd1627d9`；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：子代理不可用（Start Plan 余额不足），本备忘**未双评**，只经主会话锚点抽查；详见 §7。

## 0. 一句话结论

**判不立项，三件观察级可抄。** gstack 把「skill 值不值得留」做成公开对照实测并删掉输家，把「流程有没有走完」做成 Stop 钩子的产物级核对，还把被动上下文成本做成 CI 检查的表——三件都与 Atlas 的减法引擎、判分面和 skill 体积钉同题。逐面对下来，Atlas 已有更硬或同硬的机器面；没有够 G1 的真实病案，所以不立 RFC。最值得记的是它自曝的一件事：纯提示级的评审流程在 66 个会话里 0 个自己跑完专家评审，加上契约钩子拦一次后 24 个自己跑、42 个被拦后才跑（外部自述，原始记录未读）——这是 Atlas「提示级纪律不可靠、要机器门」立场的外部同向证据，不是 Atlas 的缺口。

## 1. 核错表（先核错再抽取）

未带 `atlas:` 前缀的行号指外部仓库。

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| README「Measured」段的百分比与成本（`:13-17`） | 原文列出全部局限：预注册主对照是平手、判官未过校准、11-27 复测不可靠、12-02 改默认值后未复测 | 全部标自报；不把「+36.7 个百分点」当定论 |
| 「42 of 66 gstack sessions ran the specialist reviewers only after the contract hook blocked a premature stop」（`README.md:15`） | 本仓三处转抄一致（`docs/inventory/evidence.json:431`、`docs/inventory.md:71`、`CHANGELOG.md:1948`）；原始记录指向另一仓 gstack-evals，本仓无原件 | 仓内转抄可引；原始记录标未读 |
| 「11-27 复测 20 次评审 0 次跑完整流程」（`README.md:15`） | 本仓仅一处；相关测试注释写的是另一组分母「22 of 22 GEVA-590 sessions」（`test/skill-contract-review-voice.test.ts:37-39`） | 两轮是否同一轮对不上；标仅 README 自述 |
| 删掉 `/investigate`、`/cso` 的实测原件 | `docs/cut-skills.md:9-10` 的结果链接全部指向 gstack-evals；本仓 `docs/evals/` 只有 /ship、/review 的预注册与结果 | 原件未读；只引 cut list 的自述与限界 |
| `--skill-contracts` 被 README 当通用能力介绍（`:101`） | 实际默认关（`docs/skill-routing-and-contracts.md:6`）；全仓 SKILL.md 逐个扫过，只有 `review/SKILL.md:24` 一份声明了契约 | 按实物口径：一份声明、默认关 |
| `/gstack-ship` 面板「caught 78.9% vs 42.2%」 | 规则判分（非模型判官）出的数；预注册的主对照（面板 vs 两遍素读 + 异模型复审）是平手「Neither model met the no-worse bar」（`ship-panel-plain-reads-results.md:18`） | 引数必须同引平手结论，否则失真 |
| PR 回执「自带证据」 | 文档自述「an audit summary backed by the pull request's check record, not a cryptographic proof」（`docs/pr-receipt.md:23`） | 不当防伪机制引；默认关（`:41`） |
| 上下文账单数字 | 离线估算，每文件平均误差 7.4%、最坏 ±40%（`docs/context-bill.md:5`）；另有独立「measured delta ledger」文件 | 标估算，不当实测 |

## 2. ① 病灶与 Atlas 对应面对照

| gstack 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| 公开对照实测、输了的 skill 删掉（`docs/cut-skills.md:3,9-10`；预注册 `docs/evals/ship-panel-plain-reads-prereg.md:5-6,41-48,114-139`） | 减法引擎三层漏斗：层 1 成本账本、层 2 守卫语料、层 3 产出面 A/B（`skills/atlas-ablate/SKILL.md:55-67`）；四护栏与「退役一律维护者拍板」（`:185-187`、`:11`） | 同题，Atlas 更像：有护栏、有拍板、有保险型豁免。可借的是「先锁后跑 / 规则判分先过诱饵 / 判官 kappa 不过线就不计分」这三道测量纪律，Atlas 的 A/B 面没有明写这三道 |
| skill 契约 + Stop 钩子拦一次（`docs/skill-routing-and-contracts.md:128-139,194-200`；`hosts/claude/hooks/skill-contract-stop-hook.ts:94-171`） | skill 行为契约测试是措辞钉——每个改动点一条正断言 + 删关键句必红且命中违规码（`proposals/README.md:48`）；「判据可被形态满足」族（`duty-review/bugs.md:63`）；收口报告须指明「关闭依据在哪」（`shared/closeout.md:103`） | Atlas 的钉在文本层、收口在报告层；gstack 的核对在运行时转录层。形态互补，但 Atlas 无「产物没产出而收口放过」的机器病案（宿主实测的三条是操作者税，`/Users/sunwenzhe/Desktop/atlas-playground/EXPERIMENTS.md:118-121`），不预立 |
| 助手自己的话不算证据，`OUTSIDE_STATUS:` 只认工具输出（`docs/skill-routing-and-contracts.md:139`） | 「声称≠做了」的教训在同源实验记录里（`EXPERIMENTS.md:118-121`）；独立审查判分面以机读为准（`shared/independent-review.md`） | 同向；Atlas 已有立场，缺的只是把它做成 skill 级机器核对，无病案 |
| 上下文账单按包统计 passive frontmatter、被 CI 校验（`docs/context-bill.md:1-8`） | 判据⑧按字符数 `SKILL_BUDGET_CHARS = 20000`（`tests/test_canonical_consistency.py:35,396-423`）；词表钉 `VETO_WORDS`（`:339`）；文本面打开率 n=1 实测（`EXPERIMENTS.md:157-176`） | Atlas 有体积上限、无「每个 skill 被动 token 的常驻表」；R6 的 P2 暂不立项（`EXPERIMENTS.md:194-197`），无病案不预立 |
| 异模型复审默认开、可关，配置不可读即视为关（`docs/privacy.md:84-94`） | 「审查者异族多样性」观察行（`duty-review/QUEUE.md:24`）：认识论已覆盖（同一冻结输入 × 不同模型家族），执行器优先异族只有一段自述 | 外部给了「默认开 + 显式关 + fail-closed 配置」的产品形态；观察行升室时可作旁证 |
| PR 回执把检查记录绑到推送的提交 SHA、默认关（`docs/pr-receipt.md:1-23,41`） | 收口报告写明关闭依据（`shared/closeout.md:103`）、receipt 三态全机读（`proposals/RFC-20261209-03:67`）；ShellBench 行观察项「结论正确但无法指认支撑文件」（`QUEUE.md:89`） | 同向但不同层：Atlas 的证据住任务账本与收口报告，gstack 的住 PR 正文；后者有隐藏 HTML 注释定位自己的行（`:10`）但自述非密码学证明 |

**病案判断**：对照下来没有新增的 Atlas 真实病案。三个候选病面——skill 产物级核对、被动 token 常驻表、PR 侧证据——在 Atlas 分别是操作者教训 n=1、P2 暂不立项、已有收口报告面，都够不上 G1（`skills/atlas-ablate/SKILL.md:241` 口径：真实任务 n≥3 或成本份额 >5%）。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 (a) 「删掉输的 skill」的对照实测方法

**判「输」的口径**：`docs/cut-skills.md:3`「A gstack skill stays only while it beats asking the agent plainly」，同页定义「输」= 素问能找到更多、或同样好但更便宜。已删两个：`/cso`（2026-11-25，`:9`）与 `/investigate`（2026-11-07，`:10`）。同页自限：`/cso` 在 Opus 上「doesn't show a loss on its own」（`:14`）；`/investigate`「could only detect a lift of 10 points or more」（`:15`）。其余 skill 各带证据状态（helps / no difference / hurts / safety / untested），且「Most skills are still untested」（`:24`）。

本仓 `docs/evals/` 可读到的实测设计（以 `ship-panel-plain-reads-prereg.md` 为主，编号 GST-3467）：

| 要素 | 做法 | 出处 |
|---|---|---|
| 先锁后跑 | 「Status: locked at merge, before any paid call.」 | `:5-6` |
| 对照臂 | 四臂：P（面板）、N1（一句素提示词）、N2（读两遍）、N2V（两遍 + 异模型复审）；两模型各一套。N1 ⊂ N2 ⊂ N2V 用来拆出「第二遍」与「异模型」各自增量 | `:41-48,78-79` |
| 臂隔离 | 同 30 用例、同检出目录、同埋入缺陷；素读臂用另一 Unix 用户跑、其主目录无 gstack；每次会话前检查；读到 gstack 的那次记零分 | `:95-102` |
| 埋入缺陷 | 从已修真 bug 取一块 ≤15 行塞回已合并 PR；塞前须证明回归测试在埋入树失败、未埋入树通过 | `:171-176` |
| 冻结输入 | 每用例一个两提交合成仓；删掉 `AGENTS.md` / `CLAUDE.md` 与宿主配置目录；标签文件 SHA-256 在试跑前公开；用例顺序按公开种子洗牌 | `:155,181,183-192` |
| 规则判分 | 发现须点名标签文件路径、行号差 ≤3、含成因词；判分脚本先过 80 诱饵全 0 / 20 正例全 1 的自检才开跑 | `:114-118,256-265,281` |
| 模型判官 | 异族 Gemini，只见打乱的来源字母；120 条盲标先冻结标签再让判官看；kappa ≥ 0.6 才计分，否则「未计分」 | `:104,120-139` |
| 结果复核 | 对外前跑 `results --check`；平局做「Why null?」并 KEEP / FIX-METHOD / CUT-CANDIDATE 三选一；改判据 = 重新预注册 | `:295-301,280` |

实际结果自曝（`ship-panel-plain-reads-results.md`）：判官 kappa 0.51 未过线，额外真问题全部未计分（`:8`）；预注册的主对照是平手（`:18`）；结论 KEEP（`:80`），偏差清单九项含「抓取 github.com 记零分」丢掉 36/180 次 Sol 素读运行（`:21,89`）。另两份可读记录：`ship-conductor-fold-prereg.md` 判官两次没过线（kappa 0.20 → 0.48 / 0.43，`:35-37`）且明写「never lower a bar」（`:277`）；`verdict-line-replay-prereg.md` 的 40 对提示词「byte-identical apart from the two verdict sentences」（`:38`）、运行器六个文件 sha256 钉在文件里（`:88-99`）。

### 3.2 (b) skill 契约与 Stop 钩子

契约写在 `SKILL.md` frontmatter：`contract: { version: 1, items: [...] }`，每项必带 `id` 与 `kind`，至多 20 项（`docs/skill-routing-and-contracts.md:128-132`）。`kind` 四种（`:136-139`）：`report_labels`（最后一条助手消息里每个标签有非空值）、`selected_specialists_dispatched`（点名行 + 对应 Agent 派发）、`agent_dispatch`（派发描述匹配正则）、`outside_voice`（只认工具自己印的 `OUTSIDE_STATUS:` 行）。实物只有 `review/SKILL.md:24-30` 一份声明，四项。

防自证两条：**助手自己的话不算证据**，`Assistant text never counts`，命令自己 `echo` 的状态行也不算（`:139`），文档自限「it is not proof against a model set on faking the line」；**豁免也留痕**，waive 从转录里的 Bash 调用读出，没写理由不算，且「a waived item still counts as a miss for follow」（`:220`）。

Stop 钩子（`hosts/claude/hooks/skill-contract-stop-hook.ts`，188 行）：开关没开直接返回；读写解析超时错误全部 fail-open（`:36-38,55,93`）；等最后一条助手消息落盘（`:112`）；取最近一次加载且声明契约的 skill（`:118`）；只在最终轮判——最后一条有 STATUS 行、会话无人值守、或本轮不以向用户提问收尾（`:129`，`isFinalTurn` 在 `lib/skill-contract.ts:3063-3068`）；Agent 还在跑则放行记 deferred，10 分钟未回按停滞处理（`:131-153`）；要拦时先原子写记录（mode 0600）再输出 block（`:166-171`）。

**「拦一次」**：每次 skill 运行至多拦一次，再停笔未齐则记 miss 放行（`docs/skill-routing-and-contracts.md:196`；`lib/skill-contract.ts:3175-3179`）。`stop_hook_active` 为真时绝不拦（钩子 `:155`）。拦截文案给两种出路（按 `fix` 补齐 / 带理由豁免），末句「This blocks once.」；文案不写关掉开关的办法——「The off switch is for people.」（文档 `:35`）。离线 `gstack-skill-contract check --transcript` 是转录的纯函数（`:208`），逐项打印 met / missing / waived，六个稳定退出码（`:226-264`），不依赖钩子是否开启。另有一个被删的契约项 `check_after_last_edit`，理由「a Stop-hook item for it added no measurable gain」（`:141`）——与 Atlas 减法的「无增益即删」同向。

### 3.3 (c) 「42 of 66」与「0 of 20」的出处

见 §1 第 2、3 条与核错表。仓内叙事是：无契约钩子时 66 个会话 0 个跑专家评审（`docs/inventory/evidence.json:443` 记为更早一轮）；加钩子后 24 个自己跑、42 个被拦后才跑（`:431`）。「0 of 20」仅 README 一处，相关测试注释自述「no_claim=that Opus then complies」（`test/skill-contract-review-voice.test.ts:39`）。**这些是外部自述，原始记录未读，不能当本仓事实引用。**

### 3.4 (d) 上下文账单

`docs/context-bill.md:1-8`：每个顶层 skill 的被动 frontmatter / 被调正文 / full run / 10 轮与 25 轮重读的 token 数，由 `bin/gstack-context-bill --write` 确定性生成，并被 CI 校验。Token 口径是离线估算（按内容类别校准 bytes/token，每文件平均误差 7.4%、偏差 <0.5%、单文件最坏 ±40%）；另有独立的「measured delta ledger」文件记录实测差额。分包汇总：Core 10 个 skill 的被动 frontmatter 8.6 KB（约 2,207 token），Opt-in 55 个约 6,736 token，全目录 65 个约 8,943 token；默认安装 Core + `/gstack-upgrade` 共 11 个顶层 skill，把被动开销砍掉约 75%（README `:100`，自报）。最重的正文是 `/design-review` 约 18,873 token，最重的 full run 是 `/gstack-ship` 约 91,492 token。

对照：Atlas 的判据⑧只是「每个 SKILL.md 字符数 < 20000」（`tests/test_canonical_consistency.py:35,396-423`），没有「按包分别统计被动 token、CI 常驻校验」的表；R6 实测 42 份文本任务期间只有 2 份被打开（`EXPERIMENTS.md:157-176`），P2 暂不立项（`:194-197`）。这是同题的更细量具，但 Atlas 没有病案指向它。

### 3.5 (e) PR 回执

`docs/pr-receipt.md:1-23,41`：opt-in、默认关；`/gstack-ship` 在 PR 末尾追加一行 `[Shipped with gstack](...) (\`1be3d56\`: reviewed, second-model reviewed, tests run) <!-- gstack:pr-receipt-footer -->`。隐藏 HTML 注释用来定位、更新、移除自己的行；短 SHA 是所检查提交的头 7 位。`reviewed` 只在至少一轮完整评审通过时显示；`second-model reviewed` 只在异族复审通过 cross-family 校验时显示；`tests run` 只在该提交的精确 tree 上 CI 全绿时显示。读者可用 `gstack-ship-receipt read --pr` 只读复核（`:26-38`）。文档自己写明这是「audit summary … not a cryptographic proof」（`:23`）。

对照 Atlas：关闭依据须在收口报告里指明（`shared/closeout.md:103`），receipt 三态全机读（`proposals/RFC-20261209-03:67`），ShellBench 行记着「结论正确但无法指认支撑文件」是观察项（`QUEUE.md:89`）。gstack 把同样的东西带到 PR 正文，但默认关且非密码学证明——不可当「证据链Upgrade」照搬。

### 3.6 (f) 异模型复审触发与回退

`docs/privacy.md:84-94`：plan reviews、`/autoplan`、`/review`、`/gstack-ship` 的对抗轮、`/design-review` 等可请第二类模型独立复审（Claude Code 下找 Codex，Codex 下找 Claude Code），使用用户自己的登录；首次发送会告知提供方与账号；`gstack-config set codex_reviews disabled` 可关，关掉后发送的二进制拒绝并报 `not_run` / `consent_missing`，**配置读不到按关处理**（fail-closed）。README `:15` 的自报增量：只把第二评审者加到两遍素读上，Opus +14.4 个百分点（95% 区间 +5.9 到 +23.0）、Sol +10.0（+1.8 到 +18.2）。

对照「审查者异族多样性」观察行（`QUEUE.md:24`）：Atlas 已在 `shared/independent-review.md:142` 写死「一致率高只说明同源，漏报率才是门禁判据」，执行器优先异族只有一段自述。gstack 提供的是产品形态（默认开、显式关、配置 fail-closed）与自报增量数字；观察行升室时可引用，不构成立项证据。

### 3.7 (g) 危险命令守卫

`docs/skill-routing-and-contracts.md:7` 与 `docs/install.md:104`：`destructive_guard` 是 Bash / PowerShell 的 PreToolUse 钩子，默认开；`/careful` 的实现在 `careful/bin/check-careful.sh`（`docs/PROJECT_STRUCTURE.md:77`）。README `:14` 自报：回放 254,322 条 agent 跑过的 Bash 命令，930/948 条破坏性命令被抓（98.1%，95% 区间 97.0–98.8），253,084 条无害命令中 981 条被问或拦（0.39%）；自附局限：98% 的破坏性调用来自 Terminal-Bench 2 容器运维，headless 下确认提示退化成警告，只有硬拦仍有效。

对照执行层审批面：OpenWorker 的 hard floors（不可逆恒人审）已收在 `QUEUE.md:19`，Class Code 钩子平台化已落地；Atlas 的机器面在门与退出码，不在宿主 PreToolUse 层。守卫本体的评测方法（历史命令回放算抓取率 / 误伤率，并有单独的计数更正记录）可作观察行的旁证，不作为 Atlas 缺口。

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 / 改动面 | 判级 |
|---|---|---|---|---|---|
| A | **对照实测的三道测量纪律**：预注册先锁后跑、规则判分先过诱饵自检、判官 kappa 不过线就不计分 | `ship-panel-plain-reads-prereg.md:5-6,114-118,120-139,256-265`；`ship-conductor-fold-prereg.md:277` | 不动 ablate 四护栏。在 `research/2026-11-21-ablation-outcome-campaign-runbook.md` 的层 3 段补三条纪律声明（文字），对应现有 A/B 面；「判官不一致就不计分」若采纳须先答前置问题「谁来当盲标员」 | 不属两条车道的 `research/` 文本；零代码零门 | 观察（无病案；ablate 已有四护栏与变异自证） |
| B | **skill 契约的运行期产物核对**：助手自己的话不算证据、豁免留痕、拦一次 | `docs/skill-routing-and-contracts.md:139,196,220`；`hosts/claude/hooks/skill-contract-stop-hook.ts:94-171` | 只在 observation 层记形态；若立项则落 skill 契约测试集（`proposals/README.md:48` 现为措辞钉）+ 收口报告「关闭依据」（`shared/closeout.md:103`）。前置病案 = 出现「声明产物未产出而收口放过」真实实例 | 【慢车道：契约/门禁面】才需代码；现零改动 | 观察（n=1 操作者教训） |
| C | **按包统计被动 token 的常驻表** | `docs/context-bill.md:1-8` | 只作 R6/P2 重开时的量具候选：在 `scripts/text_surface_usage.py` 的输出旁派生一张被动 frontmatter 表；与 `SKILL_BUDGET_CHARS`（`tests/test_canonical_consistency.py:35`）互补。P2 未重开前不动 | 【快车道：skills/提示面】只在重开时；现零改动 | 观察（P2 暂不立项） |
| D | **异模型复审的产品形态**：默认开 / 显式关 / 配置不可读即关 | `docs/privacy.md:84-94` | 并注「审查者异族多样性」观察行（`QUEUE.md:24`），升室时对照 fail-closed 配置姿态；数字自报，不作证据 | 并注一行，零改动 | 并注，不升 |
| E | **PR 侧证据摘要**（绑提交 SHA + 隐藏注释自定位） | `docs/pr-receipt.md:1-23` | 只记形态；Atlas 证据住收口报告与账本（`shared/closeout.md:103`、`RFC-20261209-03:67`），不搬 PR 正文。ShellBench 行升室时作旁证 | 零改动 | 外部同向 |

## 5. ④ 不抄件及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| 危险命令守卫本体（PreToolUse 层） | Atlas 的机器面在门与退出码，不在宿主的 Bash/PowerShell 钩子层；OpenWorker 的 hard floors 已在案（`QUEUE.md:19`）；历史回放评测的 98% 来自 Terminal-Bench 容器运维，样本外推不成立（README `:14` 自附局限） |
| 「面板比素读多抓 36.7 个百分点」当定论 | 预注册主对照实为平手、判官未过校准（`ship-panel-plain-reads-results.md:8,18`）；引数必须同引这两条，否则就是 Atlas 明禁的「引旧数字当现证」 |
| 把 Stop 钩子默认开 | gstack 自己默认关（契约 `:6`、PR 回执 `:41`），只在 `/review` 一份 skill 有契约；Atlas 的「方法默认生效、不起触发口令」另有落点，不靠宿主钩子 |
| LLM 判官当主判 | Atlas 判分面是机器主判 + 人盲评；gstack 的规则判分先过诱饵自检才可信、判官只是次判（`prereg:114-139`） |
| 截图 / 故事板 / 产品化 UI | 产品面，非机制 |

## 6. ⑤ RFC 起案建议

**不立 RFC。** 立项门槛是 Atlas 仓内有真实病案（G1：真实任务 n≥3 或成本份额 >5%，`skills/atlas-ablate/SKILL.md:241`）。三件候选可抄件 A/B/C 分别落在「ablate 四护栏已覆盖」「操作者教训 n=1」「文本面 P2 暂不立项」三个面上，都不够门槛；异族多样性行与 ShellBench 行已有升室判据，外部样本只作旁证。

**观察行回写建议**（由主会话落，本备忘不改队列）：
1. QUEUE `:114` gstack 行追加「深度分析已做」指针 + 结论；
2. 该行升室判据①「产物级契约检查」的前置病案描述保留，不因外部有实现就提前立项；
3. 该行中「异模型复审 +14.4 / +10.0 个百分点」一处补注「预注册主对照为平手、判官未过线，勿单独直引」。

**前置问题清单**（呈维护者，不代判）：
- 抄件 A 若采纳，盲标员由谁担任（gstack 用外部标注员 + 冻结标签，Atlas 无对应角色）；
- 抄件 B 的真实病案判据「声明产物未产出而收口放过」是否要在收口门加一行申报字段——这属于慢车道，需病案先到；
- 抄件 C 与 R6 P2 重开条件（`EXPERIMENTS.md:194-197`）是否合并，还是各走各的。

## 7. 评审记录

**未双评（如实标注，不冒充已评审）。** 2026-12-12 本会话派 tech-proposal-reviewer 子代理做对抗评审失败：服务端报「Start Plan 余额不足，请切换模型或订阅 Coding Plan」。本备忘只经主会话自检，抽查过这些锚点且均与实物一致：外部 `docs/skill-routing-and-contracts.md:6,128-139,196`（契约默认关、四种 kind、拦一次）、`docs/privacy.md:84-94`（异模型默认开与 fail-closed）、`docs/pr-receipt.md:1-23`（回执字段与非密码学自述）、`docs/context-bill.md:1-8`（离线估算误差口径）；仓内 `tests/test_canonical_consistency.py:35,396-423`（体积钉）、`shared/closeout.md:103`（关闭依据）、`proposals/README.md:48`（skill 契约测试是措辞钉）、`skills/atlas-ablate/SKILL.md:185-187,241`（四护栏与 G1 口径）。

**留待补评的修订面**：① 核 §1 核错表第 5、6 条对「平手 / 判官未过线」的引法是否仍偏正面；② 核 §4 抄件 A 的三道测量纪律是否与 ablate 现行 runbook 已有条款重复（本次未逐行读 runbook §2a/§4.5）；③ 核 §6 的 G1 判定是否漏了「同一族在宿主实验里已复现 ≥3 次」的病案。后续任意新会话可贴「补评 ANALYSIS-20261212-01」按上述修订面做一轮独立只读评审，评审结论追加到本节。
