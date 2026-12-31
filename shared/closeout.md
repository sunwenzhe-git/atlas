# atlas 共享契约 — 收口清单

> **为什么有这份文件**：多轮定形都写过「收口清单加一步」（验证预算的触发物、门自检、独立审查…），但**这份清单本身长期不存在**（canonical 全仓 grep = 0 命中，`3509 §B112`）⇒ 那些「人防」全部悬空。
>
> 本文件 = 人侧的**唯一收口步骤表**；机器侧的**唯一总账** = `shared/gates.md`。两步都要在**同一轮内**做完，不得留到「下次顺手」。

## 0. 开工注入（2026-12-09，`RFC-20261209-01` B/A；落刀 / 深改 / 评审会话开工时）

- **病案注入（B）**：按本批改动面所属环检索 `duty-review/bugs.md`，读命中环段首的「同根归纳」行（该环段内全部归纳行；段 = 分节标题即环，闭集；只注入命中环，不命中不附；条数以 `duty-review/bugs.md` 段首实际 `^- 同根归纳` 行为准，不在此手抄计数）。检索 = `grep -n "同根归纳" duty-review/bugs.md` 后按段读。条款单源 = `duty-review/README.md` §1。
- **账本写通道（A）**：写共享账本（`duty-review/QUEUE.md` / `bugs.md`）一律 `python3 scripts/atlas_ledger.py append --file <账本> --line "<一行>"`（追加新行、末行生效）；整文件覆盖写 = 纪律违例。条款单源 = `duty-review/README.md` §1。

## 1. 触发表（哪些事件要跑哪几步）

> **表是唯一真相源**（2026-10-23，`RFC-20261022-01` M2）：`scripts/closeout_derive.py --diff-base <ref>` **只解析本表**、不复制一张进来；清单打到 stdout（不落派生文件面）。输出首行固定「本清单不含语义触发行，正文自查」——无路径形态的触发行（缺陷修复 / 域收口 / 复盘 / 环退役）仍由人读表。**没人逼模型跑派生器**：触发物仍是纪律，本器只把「查表」的成本降到零。

| 事件 | 必跑步骤 |
|---|---|
| 改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩 | 1 → 2 → 5 → 7 |
| 改共享内核（`_support/`） | 1 → 2 → 5 → 7 |
| 环退役 / 真相源迁移 / 产物改名 | 8（生命周期三件套） |
| 改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称 | **1（含宣称 sweep）**：以该裁决的否决词**全仓 grep** 逐命中判「宣称 or 历史锚」，否决词同批登记进 `tests/test_canonical_consistency.py` 判据⑦黑名单（词表=治标面，随裁决生长；语义自洽终归人——首跑咬合 2026-10-15 四处，`DESIGN.md` D79 ③） |
| 域实现完成 + 该域 E2E 全 green | **9**（域收口验收走查） |
| 域实现完成（E2E 真跑前即可） | **10**（实例 ⑤ 实现代码独立审查） |
| 独立审查报告落盘（①②④⑤ 任一实例） | 1（含 `validate_review_report --dir <报告目录>`，2026-10-06 起） |
| 影响面报告已产出（`.atlas/tasks/<ID>/impact.json` 存在）的收口 | 1（`atlas workflow finish` 入口自动跑唯一 `impact_reconcile`：predicted vs 实际 diff 双向差集 ⇒ WARN（B191-1，2026-10-07 起）；v2 报告绑定预测快照 `prediction_id`、actual 含 untracked、逐文件 known/cold/stale/invalid（RFC-20261127-03 P1，2026-11-30 起）；无实现前快照 ⇒ 显式 SKIP `prediction_missing`，不得用收口 diff 反推预测。**人侧只消费同摘要报告并处置 waiver，不重复执行**；手动 CLI 兼容） |
| 需求变更/缺陷修复类任务 | **4（A 档）** → 1 → 7；verify 在评审前自动回推并暂存产物 → `change_backflow` 锚 → finish；finish 自动补跑后必须 reverify。无任务卡的重复/非缺陷/不修项走 `rings/facts/reference.md` §12.4 分诊关闭，不套本步骤 |
| 实现类任务（feature / refactor，非 bug fix） | **4（B 档）** → 1 → 7（语义触发行，不自动派生；「实现类任务」= 落业务代码的 feature / refactor；bug fix 走上一行，纯文档 / 纯契约改动不算） |
| 改动触及核心业务链路 / 权限 / CI / 依赖 / 契约 | **3**（变更风险定档与人工审批）→ 1 |
| 域 / 里程碑收口且出现 ≥2 次同类纠偏（或用户点名复盘） | **11**（harness 复盘，按需） |
| `atlas_check` 的 `结构漂移` 行点名新增 / 删除键，或 `validate_testids` 报多写，或 `validate_backend_abi_v2` 报 AC 偏差 | **12**（偏差三岔口对账，2026-11-20 补，`RFC-20261120-01`）→ 1 |
| ADR 演进链出现 `adr_cycle_detected` WARN（validate_adr stdout 自带 F36 修复指令） | 1（含 ADR 终审：`superseded_by` 指向**移出环外**的有效编号或撤销现行非终态取代行；validate_adr 复跑复绿——WARN 是终审信号不是失败，`shared/gates.md` §2.1） |

| 任一工作单元收尾 | 1（至少） → 13 |
| 结构环产出 / 刷新**域级文件** | 1（含**域清单确认门对账**：`rings/structure/reference.md` §6 步 4——报告里点名的「未确认」候选域，要么已过用户过目，要么显式登记待确认；域 id 是全链路键，未过目的粒度在产品事实定稿时会整批重排） |

**批次收口 changelog 规则**（`RFC-20261114-04` 阶段 0）：

- **批次** = 未推送提交（默认 `origin/main..HEAD`），或显式 `--range <base>..HEAD`；
- **要求面**：只对触装配面的 `feat` / `fix` 提交要求，纯 `docs` / `test` / `chore` 批豁免；
- **判据**：`CHANGELOG.md` 的 `[Unreleased]` 段内须 ≥1 行新增（**每批一行**；段在、段内零新增同样算漏写）。`docs/guide/changelog.md` 只作发版记录，不参与每批记账（2026-11-17 B 决策）；2026-11-21 起该页由 release.py 从根 `CHANGELOG.md` 生成镜像（`changelog_guard.guide_mirror_text`），不再有人工写入口，镜像等式由出厂测试对账（2026-11-21 复盘 L2）。
- **当前是 shadow 口径**：`scripts/changelog_guard.py` 只报不阻（`--enforce` 已留但未接本清单）；2026-11-14 实测近 30 天按自然日划批有 26/30 会被 would-flag（按原「两份各一行」口径；历史账多按发版补写）——转 `--enforce` 的前提是先改成当日写账。

## 2. 步骤

> **编号口径（硬）**：现行步骤 = **1–5、7–13**；**步骤 6 随「台账 / vault / 知识库」子系统于 2026-10-14 退役而空，号码不回收**（与 `rings/e2e/reference.md` §5.3 用例 ID「删除后不复用」同源纪律）。引用某步必须**指名该步现有内容**——引用一个空号 = 死指针，实例：`shared/gates.md` 曾把「契约语义自洽归人」指向当时尚为空的「步骤 4」。

### 步骤 1 — 门自检

```bash
python3 .atlas/scripts/closeout_derive.py --diff-base <ref>
                                                 # 收口第一步 = 派生本轮必跑步骤（旧装配无此命令 ⇒ 查表照旧）
python3 .atlas/scripts/atlas_check.py            # 一门一行；--fast 只跑校验器 + 生成物
```

- **先派生、再自检**：`closeout_derive` 只回答「本轮必跑哪几步」，不改任何判据；它解析失败 / 触发表引用空号时必须当场停下修表（FAIL 响亮，不得退化成空清单）。派生器需要 git 仓库；非 git 项目 ⇒ 短句拒绝并回到查表（不是坏 ref）。

- **逐行读**，不只看退出码。
- `SKIP` 是**一等结论**（未走到这一步 / 前置未声明），**不是通过**，必须带原因；`FAIL` 必须当场查因，或归入 `duty-review/bugs.md` 对应环段（写通道见 §0；住 Atlas 源仓，采纳仓没有该文件时随本轮收口记录留存）。
- 判据来源：`shared/gates.md` §2 —— 一行一门，查什么 / **不查什么**都在表里。
- **完成结论分列（2026-12-26；2026-12-31 补锚后受控写面）**：`finish` 的 `status=completed` 仅表示任务归档；`delivery.json`/`delivery` 另报 `requirement`（closed/pending/manual/blocked/not_applicable）、`writeback`、`index_permission` 与 `e2e_execution=unverified`（历史存量并入报错另列 `warnings`，锚后由 `run_closeout_gate` 确定性写回的域事实文件列 `post_review_writes`——属锚后受控机器写面，仅当暂存/盘字节逐字匹配 `apply-attempts.jsonl` 中当前 `applied` 域的 `written_files_sha256`（跨域同路径无冲突）且文件模式未漂移时，在 `_scope_matches`、`check_task_review_passed`（含 `worktree_staleness`）及 `workflow_progress._scope_drift` 中豁免，不与 `review_scope.files` 原始 sha256 混比；改 1 字节或权限位仍判 `scope_stale`）。索引 `PASS`、历史 `green`、`blocked` 或普通检查命令均不能推出当前候选已跑 E2E。真实写回冲突 exit 1、环境故障 exit 2，任务归档仍保留并给重跑指令；合法人工旁路/等待其他卡不误作故障。

### 步骤 2 — 装配面核对（改了包内件时）

```bash
python3 tests/test_install_selfcheck.py               # 装配面 ⇔ 包面 ⇔ 契约面（本步命令在 Atlas 源包根目录执行）
rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force   # 空目录探针：期望 exit 0
```

- 副本侧：`ATLAS_ALLOW_OVERWRITE=1 bash install.sh --target <项目根>` ⇒ 再逐目录 `diff -rq`，**期望逐字一致**。
- 平台副本（各平台 skills 与 agent 配置）升级先凭旧清单逐文件核归属，无主同名 / 已登记后本地改 / 链接与类型冲突默认零写入停止，`--force` 不越过无主资产；新 `MANIFEST.platform` 记录目标路径与摘要，按文件同步并保留自建与未选平台。旧版无 `MANIFEST.platform` 的安装：未改 skill 凭旧 `files["skills/…"]` 校验升级，修改过的 skill 与内容不同的旧 agent 按无主同名停止，旧 skill 被删文件不自动清理；核对后备份移走冲突或废弃文件再重跑。
- **为什么必须跑空目录探针**：`install.sh` 有些分支只在「目标已有旧桩」时才走到（实例：退役 skill 清理分支，`3509 §112` 的 `set -u` 事故只在副本重装时暴露）。

### 步骤 3 — 变更风险定档与人工审批（2026-10-21，D131）

> 依据改动路径与语义影响定档，非作者自述；人的注意力按风险倾斜，低风险不过度消耗、高风险绝不漏防。

| 风险档位 | 判定口径（改动面） | 审批要求 |
|---|---|---|
| **低风险** | 纯文档（README / DESIGN / RUNBOOK / 注释）、功能开关背后的纯增量、单点文案调整 | 机器门自动化自检通过（步骤 1）即可放行 |
| **中风险** | 局部 UI 交互、展示样式、错误处理分支补齐、非核心组件改动 | 必须经 ≥1 位人工（负责人）亲测复核；**+ 负责人确认可一步 revert** |
| **高风险** | 核心数据流流转、数据模型持久化变更、外部契约/依赖升级、流水线核心规则变更 | 必须经 ≥2 位人工复核（单人维护团队降级为：1 位人工 + 独立 fresh-context 审查者复核）；**+ 负责人确认可逆性——不能一步 revert 的（如数据迁移、对外契约变更等），由实现方起草撤销步骤、负责人确认，随落主干那笔提交的说明落盘**（RFC-20261227-01 件 3） |

- **永远人工路径（Always-Human Paths，硬纪律）**：
  改动触及以下任一路径，**无论任务类型为何，严禁 Agent 自动代勾放行**，必须由人工在有头真实浏览器或真实终端亲测复核：
  1. 权限与鉴权体系（`auth / login / session / permission / token`）；
  2. 基础路由与页面守卫（`router / guards / layout / navigation`）；
  3. CI/CD 流水线与构建配置（`.github/workflows / build / webpack / rspack / vite`）；
  4. 根级包依赖（`package.json / bun.lock / pnpm-lock / go.mod`）；
  5. atlas / 执行层 核心共享契约（`shared/*.md / rings/*/reference.md`）。
- **审批主体纪律**：Agent 生成的审查通过（即使带 status=PASS）**永远不算人工审批名额**；审查必须由具备最终交付责任的人类开发者执行或确认。
- **系统性修复的留出验证定档（2026-10-27，D156）**：改门 / 校验器 / 契约判据的批次，定档时必须附**触发 (b) 路径交叉检查**结论——`git diff --name-only` + `scripts/closeout_derive.py` 输出 ↔ DR4 段级锚路径族（`bugs.md` 同根归纳段）手工对照，记「锚 → 路径族」映射与误报，并粘贴 `git diff --name-only` 与 `closeout_derive.py` 的原始输出（命令 + 输出，不得只写结论）；命中 ⇒ 该 RFC §4.5 必须走留出验证三态（`闭族` / `未闭族` / `单案修复（无留出集）`）。触发 (a) = RFC §1 引子族锚或 ≥3 条独立审查重复 finding。**盲区明写**：语义映射不可机判，本步是纪律面（触发靠自述、可被逃）；评审侧对称检查 = `shared/independent-review.md` §9，流程门登记 = `shared/gates.md` §2.5。

### 步骤 4 — 实现类与缺陷修复的收口验证（A/B 档，2026-10-21 D131 / 2026-11-07 D186）

**A 档 — 缺陷修复（7 检查点，原 7 条逐字不动）**

> 针对缺陷修复类任务（bug fix），禁止直接改业务代码和声称「已修复」，必须在收口前逐条确认 7 个检查点：

1. **复现路径明确**：具备可稳定复现缺陷的明确输入、环境状态与操作序列；
2. **先失败的测试（Red First）**：在编写业务修复代码之前，**必须先写出一条必定失败（报红）的用例或单测**，现场证明缺陷真实存在；
3. **最小 diff 原则**：修复代码聚焦根因，禁止借修 bug 之名大面积顺手重构无关代码；
4. **边界值核对**：空值、极限长度、特殊字符、网络抖动等边界条件在修复中已妥善兜底；
5. **状态转换完整**：改动未破坏组件生命周期、加载态、禁用态或状态机原有流转；
6. **回归范围界定**：排查上下游调用方，明确受影响的关联页面与组件；
7. **闭环证据留存**：修复后红测试转绿、附带真实执行日志或快照截图，在收口报告中明确指出「关闭依据在哪」。

> 无任务卡的分诊关闭（重复 / 非缺陷 / 不修）不执行 A 档七检查点；按 `rings/facts/reference.md` §12.4 写结论与证据后直接关闭归档，禁止制造假任务卡凑流程。

**B 档 — 实现类任务（feature / refactor，非 bug fix）**

> 4 项只作**证据观察，不判分**、无退出码；结论落收口记录即可。

1. **可追溯性**：本轮改动可追溯到 任务卡 Plan / dispatch.md 中的假设与决策；不另建台账（`global-rules.md` §18）。
2. **纯空白证据命令**：声称「无实质改动」时，给出可复跑的纯空白证据（如 `git diff -w` / `git diff --ignore-all-space`）。
3. **纯后端验证命令**：非视觉 / 后端改动给出可复跑的后端验证命令与输出。
4. **测试反模式**：是否出现「只为通过用例而写的特例」等反模式——**只作证据观察，不判分**。

**Atlas 源仓补充检查**：重报修复和慢车道缺陷修复（纯文案除外）在提交前按 `skills/atlas-issue-fix/SKILL.md` §2 复验触发形态，复用独立复核留痕；不改 A/B 档条数，不适用于采纳仓。

### 步骤 5 — 回灌登记

- **Atlas 源仓开发**：包内件改动的登记 = 本批 git 提交；触装配面的 `feat` / `fix` 批，进步骤 7 前确认 `CHANGELOG.md` `[Unreleased]` 行已写（规则见触发表「批次收口 changelog 规则」；该规则只报告不阻断，本步是它唯一的人侧核对点）。豁免批（`docs` / `test` / `chore`）本步无独立动作，登记由步骤 7 承载。不另设登记文件。
- **副本 → 源包方向**（采纳仓 `.atlas/` 副本侧有本地改动需上移）：先取副本与源包的差异（`diff -rq <源包目录> <项目根>/.atlas`，或完整模式 `atlas check` 的「装配版本」行漂移清单），**取差异前不要跑步骤 2 的副本侧重装**（它会覆盖副本）；改动以向源仓提交 issue / PR 为在途登记，合并前不算回灌完成；上移后跑步骤 2 核对一致，**回灌完成前不算结束**（`global-rules.md` §11 传播义务）。
- **源包 → 副本方向**：跑步骤 2 的一致性核对。
- **源包工作树不是 git 仓**（解压包、`node_modules` 内直改）⇒ 改前先备份。
- 带编号的历史锚（`ATLAS-UPSTREAM #N` / `红线 N`）指向早期采纳仓项目根的登记表（已停更），只作历史出处。

### 步骤 7 — 提交

- 提交前跑收尾检查：工作区装有 `.no-negative-echo/check.sh` 时执行（期望 `PASS`）；未装则按 `global-rules.md` §14 自查产物落笔纪律（读者中立、不反刍被否方案）。后一种是纪律面，没有机器检查。
- **派生件归位**：生成物（`product/e2e/scripts/`、`testid.md` 薄桩）与它的源（用例分片）在各自收口时一起归位；生成器幂等重跑兜底。
- 提交信息写**交付面**（做了什么、判据、取证），不写会话里的被否方案。

### 步骤 8 — 生命周期三件套（环退役 / 迁移 / 改名时）

**已落地为契约**（`shared/global-rules.md` §11 生命周期四态 + 退役三件套；`shared/single-source.md` §3 迁移史）⇒ 按契约执行（`§B115` 已闭环，2026-09-28）：

1. **声明**：删除 / 失义 两档，逐项写明（无冻结档——退役即删，历史归 git）；
2. **迁移与失义清单**：状态标签、输入链、门、校验器、模板、装配项、**以及该环承载的规则**（实例：`data-atlas-panel` 的宿主环消失后要求仍在 ⇒ 已归位到 E2E 环 §4.1；UI 文案纪律 ⇒ 归位到产品事实环 §6）；
3. **传播义务**：回灌 + 副本重装完成前，退役不算结束（防复活属退役本体）。

### 步骤 9 — 域收口验收走查（2026-09-29 补，`3507 AQ` = B124 结论）

- **何时**：该域 E2E 在真实应用全 green 之后、宣布域收口之前（触发表「域实现完成 + 该域 E2E 全 green」行）。
- **动作**：用户按域级产品事实功能清单逐条在真实应用上过一遍；符合性对照物与逐项三值判定、blocked（待验收）语义见 `rings/e2e/reference.md` §5.4 末。
- **留痕（硬）**：结论落 `product/e2e/reviews/<日期>-acceptance-<域>/README.md`；②③ 未清零 ⇒ 域不收口。

### 步骤 10 — 实现代码独立审查（实例 ⑤，2026-09-29 接入）

- **何时**：域实现落码后、域收口前（不依赖真栈，E2E 真跑前即可跑）。
- **默认入口（一键，自动第 2–6 步）**：`atlas review --unit <需求ID> --from main --to <分支>` 自动执行下列第 2–6 步（`--dry-run` 预览命令与 N）；第 1 步的 background 默认由需求卡 / 受影响域产品事实/ 用例目录指针生成，若该域有 `shared/independent-review.md` §10.5 的 `REVIEW-<域>.md` 指引，须用 `--background` 显式追加或人工核对。无 CLI / 会话执行器时首跑以「待审」exit 2 产出派工包，不是一次走全；手工分步只在排障或会话执行器替补时用，判据以本步骤为准。
- **与任务 `verify` 的关系（2026-12-12）**：`atlas workflow verify` 审 `HEAD..INDEX` 暂存面；本步审 `main..<分支>` 分支范围（`shared/independent-review.md` §10 的对象 = 一条需求的 diff）。两者范围不同，**任务 verify 不替代本步**；单任务域也照跑本步，不设自动复用。
- **前置**：`product/stack-profile.yaml` 的 `impl_review` 有可执行 CLI（`cli` + `llm` 非空）⇒ CLI 执行器；否则（段未配置 / `llm` 为 null / 显式 `executor: session`）⇒ **会话执行器**（issue #68；契约依据 `shared/independent-review.md` §10）：`atlas review` 先产 `review-request.md` 派工包并以「待审」退出（**不是通过**），当前会话派 fresh-context 子代理产出 `<报告目录>/cli.json` 后复跑。
- **手工分步（排障 / 会话执行器替补；判据与一键相同）**：
  1. 组 background（Markdown 文件：需求卡摘要 + 范围边界（超出任务 `paths` 的文件清单）+ 真实需求落点原始口径对照 + 受影响域 AC + 相关用例断言 + 内联审查焦点三问（正文唯一真相源 = `shared/independent-review.md` §10.4，运行期动态抽取）；**不喂整仓**）；该域若有按域审查指引（`shared/independent-review.md` §10.5 的 `product/reviews/REVIEW-<域>.md`）⇒ **同样只给指针**；缺该文件 = 合法降级，按 §10.4 三问审即可，不因此报红；
  2. `<cli> review --preview --from main --to <分支>`，记下 **Will review N**（`.md` 等不支持扩展名会被 CLI 排除 ⇒ N 用 preview 数，**不得**用 git diff 全量计数）；
  3. `<cli> review --audience agent --format json --output <报告目录>/cli.json --background-file <bg> --from main --to <分支>`（CLI 名取 `impl_review.cli`）；
  4. 先生成实审集内容清单（v4，`RFC-20261103-01`）：`python3 .atlas/scripts/review_scope.py manifest --root . --tree . --tree <成员树> --reviewed-files <实审集> --out <报告目录>/scope-manifest.json`（实审集 = CLI `manifest.coverage.completed` 或显式 `--reviewed-files`，与 step 2 的 preview N 同集；**不收全工作区**；`--tree` 可重复，树集合 = `[.] ∪ 显式树`，缺省从 `atlas.solution.yaml` 声明或最近报告回退；普通清单仓首跑须显式 `--tree <成员树>`）。再跑转换器：`python3 .atlas/scripts/cli_review_convert.py --input <报告目录>/cli.json --out <报告目录> --unit <需求ID> --round <N> --expected-files <preview 的 Will review 数> --scope-manifest <报告目录>/scope-manifest.json`；差量复审（r2+）追加 `--delta-only --base-sha <r1-head> --head-sha <修复后 head>`；`reviewed_files` 默认取 CLI `manifest.coverage.completed`，无 coverage 时用 `--reviewed-files a,b,c`（v3 delta 缺 `head_sha`/`reviewed_files` 拒绝产出）。评审后内容变化且用户**显式确认放行**时，追加 `--accept-scope-drift <当前 scope_sha256> --accept-by <name> --accept-reason <text> --user-confirmed`（报告标记 `reviewed=false`，不伪装成已复审）；
  5. `python3 .atlas/scripts/validate_review_report.py --dir <报告目录> --scope-manifest <报告目录>/scope-manifest.json`（报告形态 + 应审/实审对账 + v4 内容复算门（v2 多树自检 `manifest_digest` 与逐树现场校验），2026-10-06 起 / v4 2026-11-03；**只对本轮新产出报告带该参数**，旧轮复验不带 ⇒ WARN 不追溯判红；FAIL ⇒ 修复产出侧后重出，不得带病收口）。
  6. `python3 .atlas/scripts/review_closure.py --dir <报告目录> [--emit-skeleton <file>]`（D5 跨轮闭环 observer：prior open Critical/Major 未 carried/resolves ⇒ WARN；关闭按该指纹最后一次证据判，中间轮关过不必重贴；跨轮必须同 `--unit`，否则孤儿文件 WARN；v4 跨轮内容漂移（prior 实审文件变了且未纳入最新实审集）⇒ `scope_drift` WARN，`review_scope_drift` 签字齐全 ⇒ `scope_drift_accepted` 不告警；<2 轮 SKIP；不阻断；不替代步骤 5。待填声明用 `--emit-skeleton` 出骨架，填完经转换器 `--resolves` 落盘）。
- **会话执行器替补（2026-11-20，issue #68）**：无 CLI 时第 2/3 步由派工包替代——`review-request.md` 给 fresh-context 子代理指针清单与 `cli.json` 骨架（含 `manifest.coverage.selected[]`，缺失须显式 `--expected-files`）；子代理只审不改，产物落 `<报告目录>/cli.json` 后复跑 `atlas review`/`atlas workflow verify`，第 4–6 步照旧。复跑只消费与本次 (需求 ID, round, 候选内容) 一致的派工产物（派工登记 `<报告目录>/review-dispatch.json`）：不符或没有登记 ⇒ 旧 `cli.json` 归档 `cli.stale/` 并按当前候选重新派工；`--staged` 派工登记含 `required_files` 快照时，消费前校验 `required_files ⊆ completed[]`，缺失即 exit 2 `review_artifact_incomplete` 原地补审（不消耗 round、不归档 `cli.json`）（判据 `shared/independent-review.md` §10.1/§10.2）。**待审 ≠ 通过**，`finish` 仍只认 `review.json` PASS；显式检查（`--check-cmd`）未通过的候选同样拒绝收口（`verify_command_failed`），须用同一条检查命令重新执行并通过；记录与显示只保有命令摘要，回执丢失时可对照旧摘要通过 `--rebind-check` 显式重绑并留痕（判据 `shared/independent-review.md` §10.4）。外部 `cli` 执行器每轮须产出本轮新回执，否则 `review_executor_error`（同文件 §10.1）。
- **报告落点**：`<资产根>/reviews/<日期>-impl-review-<范围>/`（默认 `product/reviews/`，自定义资产根见 `shared/layout.md` §1.1；`cli.json` 留档为输入侧证据；过期的会话派工产物在 `cli.stale/`）。
- **门禁**：有 `Critical` ⇒ 域不收口，修复回流 执行层 Execute、改完重跑（round +1）；`M < N` ⇒ 查静默跳过；finding 判明「AC / 断言本身错」⇒ 回退环改判 `facts` / `e2e` 入 backfill 队列。

### 步骤 11 — harness 复盘（按需，2026-10-12 补，`3507 BT`，ATLAS-UPSTREAM #201）

- **何时（任一）**：
  1. 域开发中出现 ≥2 次同类人类纠偏（如反复提醒某种代码习惯、工作流边界）；
  2. 用户显式点名复盘（如「复盘一下刚才这轮为什么别扭」）；
  3. 大版本或里程碑集中收口。
  - **反向约束**：日常顺利收口**不得盲目触发**（`global-rules.md §12` 成本预算纪律，无信号不空跑）。
- **输入物（就地取材）**：
  - 会话原文或近几轮讨论纪要（从宿主会话历史恢复）；
  - 本批变更清单（本批 git 提交，`git log <base>..HEAD`）与待决议题（`duty-review/QUEUE.md` 待拍板区与 `DESIGN.md` §14 未决项；两者住 Atlas 源仓，采纳仓没有这些文件时本项为空）；
  - 本地环境若已装配通用 `retro` skill，可直接复用其分析类目。
- **三视角审视**：
  1. **人侧纠偏聚类**：同一类纠偏出现 ≥2 次 ⇒ 指令/提示词存在结构性表达缺口，评估补入契约或规范；
  2. **机器门盲区**：出错若本可通过静态检查/测试拦截 ⇒ 优先建机器门，次选写口头规则（契约 `gates.md`）；
  3. **冗余与摩擦**：排查是否存在白烧 token、无产出价值的 no-op 步骤或过度复杂的汇报仪式。
- **结论三通道分流（严禁凭空造新文件）**：
  - **契约 / 门 / 补丁缺陷** ⇒ 归入 `duty-review/bugs.md` 对应环段（写通道见 §0；要改契约的起 `proposals/` 提案；采纳仓没有这两个目录时走下一行通道），走用户确认门（`global-rules.md §7`）；
  - **未决待观察事项** ⇒ 写入 `duty-review/QUEUE.md` 观察室（写通道见 §0；行带 owner / 补验期限 / 升室 / 出室判据与车道）；采纳仓没有这个目录时，属流水线缺陷的项走下一行通道，其余随本轮收口记录留存；
  - **开发流程/宿主适配摩擦** ⇒ 通过 `atlas report`（`§15`）上报开源池；装配接线问题改 `patches/project-wiring/`。
  - **事故追问与回归闭环（D131）**：出错若为线上或联调逃逸 bug，必追问：“该改动可能出什么错？哪一道检查（E2E、单测、校验门、独立审查）才是接住它的正确位置？为什么这道门当时没接住？”每确认一个此类缺陷，必须同时补齐一条可复现的 E2E 回归用例或 M 系列「用坏数据试门」（连接 `duty-review/bugs.md` 与 gates 总账）。
- **硬边界**：
  - 不做业务代码实现期规范复盘（`BP` 边界，业务代码规范归项目自身 linter/typecheck 机器门；`shared/global-rules.md` §18 的实现期纪律与步骤 4 B 档的测试反模式证据不属于此复盘）；
  - 所有结论必须附带具体文件、会话或提交的**证据链**（`BQ` 同源）。

### 步骤 12 — 偏差三岔口对账（2026-11-20 补，`RFC-20261120-01`）

- **何时**：任一工作单元收口前；本轮出现以下任一信号时必须走（无信号不空跑）：
  1. `atlas_check` 的 `结构漂移` 行点名了新增 / 删除键；
  2. `validate_testids` 报「多写」（实然有、应然无）；
  3. `validate_backend_abi_v2` 报 AC 偏差 / 零挂载。
- **动作**：逐条按 `apply/reference.md` §5.3 归因（`spec_gap` / `spec_amend` / `out_of_scope`），把结论写进本轮报告或回填登记。**不得只写「已知悉」**。
- **边界**：语义判断，**无机器门**（机器侧只提供信号，`结构漂移` 门本身不判该不该加）。
- **约定沉淀时序**：见 `shared/layout.md` §4.1 第 4 条（单源）。

### 步骤 13 — 清账（2026-12-07 补，`RFC-20261207-04`）

```bash
python3 .atlas/scripts/atlas_defer.py report          # 总量 / 到期 / 临期 / 未登记
python3 .atlas/scripts/atlas_defer.py list --open     # 逐条看还欠什么
```

- **判据（硬）**：报告里 `到期 > 0` ⇒ 本轮**不得宣称收口完成**。逐条处置：清偿后 `atlas defer close <id> --ref <sha|REVIEW-...|路径>`（`ref` 必须可解析），或 `atlas defer drop <id> --reason ...` 明确不做。
- `临期`（30 天内）只提醒、不阻断，但要在本轮报告里给出处置计划。
- `--unregistered` 只扫描 `proposals/` 与 `docs/` 里的后置措辞（无 `DEF-YYYYMMDD-NN` 引用），只 WARN 不阻断；登记义务由评审与本步骤承担。
- **机器门**：`atlas_check` 的 `validate_deferred`（账本缺失 ⇒ SKIP「未登记任何后置项」）；源包另有 `tests/test_deferred_ledger.py` 跑真实账本。

## Guidance

**收口时按触发表逐步跑，不得跳步**：机器面（`gates.md`）回答「门还在不在、咬不咬」，人面（本文件）回答「还有哪些事没人做」。**任何一步的结论都要落进仓内可见的记录**（本批提交、产物或对应账本；Atlas 源包开发的账本如 `duty-review/QUEUE.md`、`duty-review/bugs.md`、`.atlas/deferred.json`） —— 只在对话里说过的结论，下一个会话看不到。
