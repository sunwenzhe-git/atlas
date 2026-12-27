# ANALYSIS-20261227-05 · AWS AI-DLC harness 中立工作流核心（机制拆解）

> **关联 QUEUE 行**：观察室「外部情报·AWS AI-DLC harness 中立工作流核心」（2026-12-27 Trending 周扫）。
> **取证口径**：本备忘初稿基于 README（GitHub 页全文级）+ `core/`、`harness/` 目录清单；**评审轮（tech-proposal-reviewer，2026-12-27）以 blobless 浅克隆实核，HEAD = `0e41b72`（2026-12-26，README badge 2.12.0），副本 `/tmp/aidlc-review.6WVhD6/`**——本版机制事实以该 HEAD 为准（标注「评审实核」处出自评审命令输出）；LICENSE 头逐字核 = **MIT No Attribution（MIT-0）**（`LICENSE:1-3`，评审复核属实）；README 自报数字凡标「评审实核已验」者已对到文件，145-event **未核**；spec PDF 未读；`core/` 子目录文件级内容仅 `harness/claude/manifest.ts` 头 60 行与两份 harness-engineering 文档相关段已读。
> **结论一句话**：判不立项——三层结构（中立源 / 每宿主薄适配面 / 确定性打包器）Atlas 已有同构等价（shared 正本 + 每宿主层 + install.py），差异在宿主面形态（AI-DLC 投影 N 份宿主原生树 vs Atlas 单副本 `.atlas/` + 瘦桩指回），两套守卫与各自布局一一对应、无受益面净改善；多剖面 profiles 与 requirement 单模式**不同轴**不构成冲突；审批门面 Atlas 有子面等价 + 一处在案缺口（DAG 人工门，见 LoopForge 行），AI-DLC 作该行第二份外部样本并注。

## 1. 病灶与 Atlas 对应面对照

| AI-DLC 面（锚 = HEAD `0e41b72`） | Atlas 现状 | 出处 |
|---|---|---|
| core/ = 手写 harness-neutral 方法学与引擎（`README.md:164`「hand-authored, harness-neutral methodology and engine」）；`harness/<name>/` = **手写**宿主适配面（`manifest.ts` + `emit.ts` + hook 适配器 + 瘦 SKILL；`harness/claude/manifest.ts:3-8` 原文「This manifest tells scripts/package.ts how to project the harness-neutral core/ tree into dist/claude/.claude/」）；`scripts/package.ts` 以 core + harness 为输入生成**不入库**的 `dist/<harness>/`（`README.md:171` dist 标 generated；`docs/harness-engineering/00-overview.md:120-123`「generated from `core/` plus a thin `harness/<name>/` surface … never committed」），经发布包 `runtime/<harness>/` 复制进用户项目（`README.md:46`） | `shared/*.md` 契约正本（宿主中立）+ **每宿主层**：`scripts/pkg_digest.py:76-77` `PLATFORM_SKILL_DIRS` / `PLATFORM_AGENT_BASES`（.agents / .claude / .codex）+ 指回 `.atlas/` 的瘦桩（`shared/layout.md:37`）+ pi 宿主扩展（`install.py:34-35`）+ `install.py` 装配进目标仓 | 评审实核（M1）；ECC 行「每宿主只走一条安装路径」（QUEUE 观察室 2026-11-19 行） |
| 守卫：构建期生成确定性——双构建字节对拍（`docs/harness-engineering/09-porting.md:68-71`） | 安装侧前置漂移门（`install.py:42-47`）+ 瘦桩可达自检（`shared/gates.md:117` 装配面 ⇔ 包面 ⇔ 契约面，`tests/test_install_selfcheck.py`）+ 安装器 golden 8 场景（`tests/test_installer_golden.py:4`；`ac36e77` 8/8 PASS） | 评审实核（M1/M2）。注意：四轨 `tests/fixtures/platform_collected/` 是 OS 轨 pytest 收集/跳过基线，**与装配无关**（评审更正，初稿误引） |
| 11 workflow profiles 按请求自动选（classic / express / feature / enterprise / mvp / poc / bugfix / refactor / infra / security-patch / workshop；`docs/guide/workflow-profiles.md:194-203` 引擎选型、`:45-183` 11 标题——评审实核已验） | requirement 模式唯一（所有任务卡必须 `requirement_root`，`RFC-20261222-01:10-11`、`shared/single-source.md:76`）+ split.md 拆分声明（`shared/single-source.md:11`、`:75`）——**不同轴**：模式 = 任务卡需求来源绑定；profile = 按工作类型/深度选流程形状，两者可并存 | 评审实核（M3） |
| 「stops at approval gates」+ 人工审批门带**人工回执**（可授予/撤销自治、回执绑定验证命令、换命令需新回执；`workflow-profiles.md:215-245` 评审实核） | 子面等价：§7 用户确认门是**四类动作确认政策、非阶段推进门**（`shared/global-rules.md:48-57`）；「asks for missing decisions」对应件 = onegate 三类才问人（`skills/atlas-onegate/SKILL.md:48`、`RFC-20261114-07:49-57`）；阶段推进面 = 需求状态门 A（`RFC-20261222-01:13`）+ 检查记录绑定命令（提交 `1682966`，issue #123）；**DAG 内人工门一等的形态 = 在案缺口**（LoopForge 行，QUEUE 观察室 2026-11-27 行） | 评审实核（M4） |
| source-bound review evidence + 145-event audit trail + persistent state / team knowledge / learned rules（README 自述；145-event 未核） | 任务账本 + fact_snapshot + receipt/cause 路由（评审注：对 AI-DLC 逐件直接比对未做，此处为借 Lattice 行/错题本行既有对照的**类推，标推断**）；learned rules 的直接对应件 = `.atlas/spec/conventions/` 沉淀（`shared/layout.md:101-116`） | QUEUE Lattice 行（2026-12-05）+ 错题本行（2026-11-29）；评审实核（M4） |

**病案面**：装配漂移族已有机器面（`RFC-20261205-03` install 侧前置漂移门 + check 侧副本复算 WARN，归档区 2026-12-12 结案行）；无「宿主清单生成」新病案。另注：AI-DLC 的 core 并非完全中立——`docs/harness-engineering/09-porting.md:10-11`「The engine still knows each harness by name, so a port also adds its name in `core/`」+ `core/tools/` 含 `aidlc-claude-*.ts` 等宿主名文件（评审实核，反向佐证 Atlas 单正本更干净）。

## 2. 机制拆解（锚 = HEAD `0e41b72`）

1. **core/harness 两层 + 打包器**：core/ = 方法学与引擎（TypeScript，`aidlc-*.ts` 工具）；harness/<name>/ = 七宿主**手写**适配面（claude / codex / copilot / cursor / kiro-ide / kiro / opencode 七目录；各 9–34 文件，`manifest.ts` 11–18 KB、`harness/codex/emit.ts` 26 KB——评审实核规模）；`scripts/package.ts` 投影生成不入库 `dist/<harness>/`，发布包内落 `runtime/<harness>/` 复制进用户项目。本地 `aidlc` CLI 管配置/doctor（`README.md:204`）；会话内入口 `/aidlc`（Codex `$aidlc`）。宿主发现 = 扫描 `manifest.ts` 自动发现（评审实核）。
2. **core 内部构成**（目录名级 + 评审实核计数）：agents（14 个文件 = 11 领域 + 2 reviewers + 1 adaptive composer，实核）/ aidlc-common（52 文件，**33 stages 在此**：3+9+7+7+7，实核）/ hooks / knowledge / memory / scopes / sensors / skills / templates / tools；5 phases = `docs/reference/04-stages/` 5 文件（实核）。11 profiles = `workflow-profiles.md:45-183`（实核）。145-event 未核。
3. **投影细节**（评审实核，A1 对照件内核）：`{{HARNESS_DIR}}` 令牌替换、逐目录映射、`manifest.ts` 自动发现宿主、**双构建字节对拍**（同 core+harness 两次构建产物逐字节一致，`09-porting.md:68-71`）。
4. **审批门**（评审实核，`workflow-profiles.md:215-245`）：门带人工回执、回执绑定验证命令、换命令需新回执、自治可授予/撤销。
5. **插件面**：`/aidlc plugin sync` 同步可选扩展（README）。

## 3. 可抄件清单

| # | 可抄件 | 迁移形态（若升室） | 现状判断 |
|---|---|---|---|
| A1 | **「清单驱动投影」对照件**（`{{HARNESS_DIR}}` 令牌替换 + 逐目录映射 + manifest 自动发现宿主 + 双构建字节对拍）——注意 harness/<name>/ 是**手写适配源**不是生成物，生成的是 dist | 若 Atlas 装配器做多宿主投影改造时的对照形态（Atlas 现为单副本 `.atlas/` + 瘦桩指回 + 安装侧漂移门，守卫与布局一一对应） | 挂 ECC 行升室判据**并注随行**（不独立起决策行，防同锚重复立项） |
| A2 | core 把 hooks/sensors/scopes/memory/knowledge 全部一等件化 | 概念参照；Atlas 对应件分散在装配/账本/判分面，无收敛压力 | 观察 |

## 4. 不抄件及理由（判据口径 = 现行 G0/G1：受益面说不清才不立项，真实病案是加分项）

1. **11 workflow profiles 多剖面预置**：与 requirement 模式唯一**不同轴**（模式 = 需求来源绑定；profile = 流程形状选择），可并存、不构成路线冲突——不抄的真实依据是**受益面说不清**：Atlas 单 requirement 模式 + split 拆分声明已覆盖「按工作类型走不同流程」的真实诉求，引入剖面预置五轴（省 token / 更顺 / 更快 / 更准 / 更省心）均无净改善。
2. **14 agents / adaptive composer 角色编排**：Atlas 双评审编排（fresh-context 独立审查）更硬；多角色对话 ≠ 协作（Lattice 行④ 同判）。
3. **145-event audit trail / learned rules**：README 自报数字（145-event 未核）；账本面对应件已在位（类推推断标注见 §1）；conventions 沉淀（`shared/layout.md:101-116`）已覆盖 learned rules 子面。
4. **spec PDF 方法学本体**：未读；AI-DLC 阶段法与 Atlas 环门结构是两套组织法，整包吸收 = 重建流程面，受益面说不清。

## 5. RFC 起案建议

**不立**。理由：① 三层结构 Atlas 已有同构等价且两套守卫与各自布局一一对应（评审 M1 实证），受益面无净改善；② 多剖面与 requirement 单模式不同轴、无消费诉求；③ 审批门子面等价 + DAG 人工门在案缺口归 LoopForge 行承载（AI-DLC 已并注该行作第二份外部样本）。升室动作 = **ECC 行升室判据触发时随行并注 A1**（不独立起决策行）。

## 6. 评审记录

**轮 1（2026-12-27，tech-proposal-reviewer 对抗评审，blobless 浅克隆实核 HEAD `0e41b72`）**：**需修改后通过**——1 Critical（C1）+ 4 Major（M1–M4）+ 5 Minor（m1–m5），**全部采纳、零否决、零存疑**。修订明细：
- C1：`harness/<name>/`「生成物」错述五处更正为「手写宿主适配面，生成的是不入库 `dist/<harness>/`」（`README.md:171/173`、`00-overview.md:120-123`、`manifest.ts:3-8` 锚）；
- M1：A1 重写为「清单驱动投影」对照件；补 Atlas 每宿主层（`pkg_digest.py:76-77` / `shared/layout.md:37` / `install.py:34-35`）与「守卫 × 布局一一对应」实证表；补 core 非完全中立反证（`09-porting.md:10-11`）；
- M2：装配守卫证据更正——删「四轨平台夹具」（OS 轨 pytest 收集基线，与装配无关），改引 `tests/test_install_selfcheck.py` + 安装器 golden **8** 场景（初稿误写 9）；
- M3：理由①②重写——多剖面与 requirement 单模式**不同轴**（`RFC-20261222-01:10-11`），不抄依据改「受益面说不清」；QUEUE 行触发词同步改；
- M4：审批门面收窄——§7 是确认政策非阶段门；补需求状态门 A（`RFC-20261222-01:13`）+ `1682966` 两锚；DAG 人工门如实写「在案缺口（LoopForge 行）」，AI-DLC 并注该行；audit trail 对照标「类推/推断」；learned rules 补 conventions 直接对应件；
- m1：升室判据改「ECC 行升室时随行并注，不独立起决策行」；
- m2：判据口径对齐现行 G0/G1（`skills/atlas-ablate/SKILL.md:254-261`，受益面优先）；
- m3：取证 HEAD `0e41b72` 补入（评审克隆实核）；
- m4：`atlas-issue110-111` 不可解析锚改 `shared/single-source.md:11/:75`；
- m5：QUEUE 行车道改【慢车道：门禁/契约面（装配器）】+ owner 改维护者（`duty-review/README.md:50` 外部情报行 owner 缺省 = 维护者、「本会话」跨会话不可解析）。
评审免费升级：14 agents / 5 phases / 33 stages / 11 profiles 四个 README 自报数字已实核属实（145-event 仍未核）。评审未核清单如实保留：harness/<name>/ 各文件正文（仅 manifest.ts 头 60 行）、hooks 内容、spec PDF、145-event、Atlas 状态门 A 代码行。
