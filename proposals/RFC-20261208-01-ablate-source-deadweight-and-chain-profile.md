# 提案：atlas-ablate 扩展两面——源码面死重清单 + 链路成本画像

> 提案编号：`RFC-20261208-01`
> 提案作者：@sunwenzhe
> 关联状态：已合并 (Merged)（双评修后通过并落刀，2026-12-08，落刀批 `0100a56`）
> 演进车道：**快车道**（`proposals/README.md` §2.1，触及 `skills/` 行为面）
> 影响范围：skill 操作纪律（`skills/atlas-ablate/SKILL.md`）| 契约措辞钉（`tests/test_skill_atlas_ablate.py`）| 台账（`DESIGN.md` D219）
>
> 评审留痕：`REVIEW-20261208-01-ablate-extensions-{a,b}.md`（双评，按 `KICKOFF-requirement-protocol.md` §4.1 附独立复述）

## 0. 摘要（大白话）

**加什么**：atlas-ablate 的减法清单从「治理附加物（门 + skill + 钩子 + 流程规则）」扩到第二张清单「源包自身死重」（SKILL 新增 §2.5）；同时每代报告固定加一张「链路成本画像」表（§2.6），回答「当前最贵的链路是哪条、贵在哪一步」。

**治什么病**：两条链路一直靠临场起意和散件挂账运转——① 源码死重没有清点机制：`scripts/impact_report.py` 的 `bfs_layers` 自 2026-11-19 AOCI 退役起零引用挂账 19 天，2026-12-08 靠并行会话人肉发现才清（起草时全仓扫描唯一命中 = 定义处零调用方，取证见 §1.2）；② 性能攻击没有画像支撑：T3 审查成本 -48%（2026-11-21）、`RFC-20261207-03` 测试提速都是好成果，但「下一个该攻击哪条链路」没有数据面回答，靠谁疼谁提。

**谁感觉到变化**：维护者拍板减法清单时多一张源码面清单可看；每代 ablate 报告多一张链路表，性能攻击的选题从「临场起意」变成「按画像选最热」。采纳仓装配与运行时零感知；ablate 会话报告产出面按本 RFC 扩两面。执行侧零新门、零运行时代码路径、零定时器（快车道准入的契约措辞钉属 tests/ 面）。

**外部提示词的收编口径**（用户会话注入的两条优化指令，2026-12-08 用户拍板收编）：「删掉 50% 的代码，功能不变」收编为扩展 A，但保留判据从「功能不变」换成**不变量不变**（判据 = §2.5 双证据：零引用实证 + 试摘全量绿），数字配额只许当护栏压力探针；「链路性能提高 800%」收编为扩展 B 的消费动作，倍数只许进五道闸 G2 的证伪预登记当阈值锚，禁止当承诺口径。

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`skills/atlas-ablate/SKILL.md` 前言**目的**段——「Atlas 全部附加物（门 + skill + 钩子 + 流程规则）都是成本项」划定的减法对象面不含源包实现代码；§2 层 1 成本账本的短名单判据（耗时份额 > 5% ∨ 触发 0 次）量的是**门**，不量**链路**端到端成本。
* **触发时机**：每次维护者做减法拍板、或决定发起一轮性能攻击时。
* **具体行为**：源码死重只能靠人肉巡检发现（散件挂账，发现即清、无清单无判据）；性能攻击选题无数据面，先例均由个别痛点直接触发。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
# ① 零引用死代码活标本（2026-12-08 RFC 起草时实跑）
$ grep -rn "bfs_layers" --exclude-dir=.git --exclude-dir=__pycache__ .
scripts/impact_report.py:…def bfs_layers(…         # 全文件类型扫描：唯一命中 = 定义处，零调用方
$ git log -1 --format="%h %ad" --date=short -- scripts/impact_report.py
e9423c3 2026-11-19                                 # 上次提交 19 天前（AOCI 退役批）
$ git diff --stat scripts/impact_report.py         # 同日并行会话手工清理（后已入其暂存批）
56 ++--------                                      # -56 行死重 + docstring 失真修正

# ② 减法对象面 scope 取证（节选）
$ sed -n '15,17p' skills/atlas-ablate/SKILL.md     # 本批落刀前版本
**目的**：Atlas 全部附加物（门 + skill + 钩子 + 流程规则）都是成本项，不是被保护
资产。……

# ③ 链路攻击先例均无画像面支撑（成果真实、选题临场）
research/2026-11-21-ablation-outcome-campaign-runbook.md            # T3 审查预算约束 -48%
proposals/RFC-20261207-03-test-suite-speedup-and-parallel-runner.md # 测试提速批
```

三条证据共同指向：**能力缺口**（清单面与画像面不存在），非缺陷事故。差异化边界：`RFC-20261207-05` 装配减负治理的是**采纳仓消费面**（对下发 `.atlas/scripts/` 减负），本 RFC 治理的是**源包自身死重**，两向正交（且其 `NON_ASSEMBLED_SCRIPTS` 存在性钉恰为本扩展五查之装配面的组成件）；`RFC-20261207-03` 是链路攻击的**执行**先例（其 2.6x 提速即画像表「结构性改进」列的种子数据），本 RFC 为下一次攻击补**选题面**。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

**扩展 A——源码面死重清单（SKILL 新增 §2.5）**

* **对象**：源包 `scripts/`、`adapters/` 中零引用的死代码与退役残留。`tests/` 与契约文本**不在对象内**——它们是治理资产本体，其删除需要「判据冗余实证」这类另一形态的证据，本扩展不预设该结论。
* **立案双证据**（缺一不立案）：
  1. **零引用实证** = 全仓**全文件类型双键扫描**（文件名 + 顶层符号名；排除 `.git`/`__pycache__`/`node_modules`/构建派生镜像；命中清单贴报告）0 命中 ∧ **五查零命中**：装配面（`install.py`/`pkg_digest` 清单）· 调用串面（`.github/workflows/`、`package.json`、`*.sh` 互调、`skills/` 正本与平台副本、`duty-review/`、AGENTS.md/RUNBOOK）· 入口面（import 图含 `importlib` 动态加载边 + CLI 注册）· 契约面（`shared/`）· 文档面（`docs/`、`research/`）。人工运行型工具（无静态消费面）不立案，除非维护者声明该工具已弃用；报告行带「消费 = 人工运行」标记。
  2. **试摘验证** = /tmp 全树副本（SKILL §9 手工 sha256 协议）或 `git worktree add --detach` 摘除后全量绿（`tests/run_parallel.py` + `tests/test_install_selfcheck.py`）。试摘是**验证性动作非执行性摘除**：主树零改动、零提交、不进 `ablation.py` 事务；试摘基线 = 当前工作树（含在飞改动），改用 HEAD 基线须在报告行声明；代预算 ≤ 2 轮全量（按批合并跑），超出挂账下代。
* **执行纪律**：双证据齐 ⇒ 进减法报告「源码面」节呈维护者拍板；执行批按 `shared/global-rules.md` §11 退役语义（删除即退役、历史归 git）；对象命中 `pkg_digest` 装配清单 ⇒ 同批同步清单与对应测试；复归触发器同四护栏之 4（closeout 步骤 11 归因命中被删件 ⇒ 复活评估 + D 行登记）。
* **与既有条文的切割**（双评 C2）：SKILL §1 两句硬边界加辖域括注——「源仓只跑层 1」括注「限任务跑测量面，§2.5 试摘验证与 §2.6 画像表不依赖任务跑信号，不在此限」；「摘除一律走工具」括注「辖机制消融实验，§2.5 源码死重执行批为普通工程批，不进事务」。§3.5「不设第二入口」辖机制面退役，本面不属机制面（其消费入口 = 减法报告呈拍板）。
* **与三层漏斗的关系**：不走 L1/L2/L3。判据是直接验证（静态引用 + 试摘全绿），不依赖采纳仓任务跑；「源仓只跑层 1（测量面无效）」的成因（无任务跑 → 无信号）对本面不成立——无效的是任务跑测量面，静态可达性在源仓直接可测。
* **配额禁令**：数字配额（「删掉 50%」式）永不作为目标；只可当护栏压力探针（若一轮清点轻松达到配额 ⇒ 判据过松的信号；探针结论单独记录，不进清单）。

**扩展 B——链路成本画像（SKILL 新增 §2.6）**

* **四条链路（v1，非闭集，扩链路走五道闸）**：review 管道 ⊂ workflow 四步（plan→dispatch→verify→finish）；全量验证环 ⊂ 发版链路（prep→CI→npm 传播）。包含关系已实证（`scripts/atlas_workflow.py` `build_verify_review_cmd`；`scripts/release.py` `run_test_suite`）。
* **表列（六列，token 列不设）**：链路 | 环境（源仓/采纳仓）| 触发频次/代（注明来源）| wall time（嵌套子链只记增量，防双计）| 近一次结构性改进（D 行/RFC 锚）| 证据源指针。token 列不设的理由：SKILL §5「放弃逐机制归因（同会话交织物理不可分）」论据逐字适用于链路粒度（① 永远嵌在 ② 会话内）；整会话单链路独占的归因实录出现时再议加列。
* **数据源零新代码**：`.atlas/runs/` duration、CI job 时长、真跑日摩擦账。禁遥测纪律不变，不建自动采集器。
* **产出节奏与表锚**：每代随 ablate 报告固定一节「链路成本画像」（节首强制「数据截至 YYYY-MM-DD」戳），绑定报告事件不另设巡检；报告文件经跨代账本登记行可索引。
* **两本账分开**：层 1 在岗矩阵量**门**的耗时份额；本表量**链路**端到端成本。不混排、不互相推导。
* **排序与消费**：「最热」排序只在**同环境**链路内做（SKILL §1「绝对 ms 不跨环境」）；跨环境只比频次与结构性证据。攻击立项一律走 §3.5 五道闸（G0–G4）与 `scripts/decision_record_check.py`，不另设入口；性能倍数只许写进五道闸 G2 的证伪预登记当可判真假的阈值锚，禁止当对外承诺口径。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：ablate 的测量纪律是在采纳仓血泪里立的（源仓 23 机制全 SKIP、绝对 ms 不跨环境、同代才可比）。扩展 A/B 却把清单和画像搬回源仓——这正是当年被判「测量面无效」的同一块地，会不会重蹈覆辙？该反方同时否决了两个备选：备选一「源码死重走 `ablation.py` 事务复用现有工具」——工具的事务语义按门设计，源码摘除会绕过其快照/还原假设；备选二「画像表进层 1 成本账本」——会把门账与链路账混排，破坏短名单判据（耗时份额 > 5%）的语义。
* **回应**：A 的判据是**直接验证**（静态引用 + 试摘全绿），不依赖任务跑样本，「源仓测量面无效」的成因（无任务跑 → 无信号）对它不成立；B 的数据源（CI 时长、pytest 时长、摩擦账）在源仓侧天然存在，且排序只在同环境内做，不产生跨环境绝对值对拍。两扩展都不产生跨代可比的绝对值宣称——排序与立项判据全部复用既有机器（`decision_record_check.py`）。
* **证伪条件**（`discriminating_check{command, expected_if_false}` 形态；观察期限 = 本扩展落刀后 **2 个代际或 6 个月**，以先到者为准）：
  * **A**：任一信号即计 1 起——closeout 步骤 11 harness 复盘归因命中被删件 ∨ CI 红 ∨ 全量 pytest 红且归因指向被删件 ∨ `duty-review/bugs.md` 归因命中 ∨ 针对该删除的 `git revert` 记录。**≥2 起** ⇒ 四/五查判据漏了消费面，扩展 A 判错。取证：`grep -rn "复活评估" DESIGN.md duty-review/bugs.md` 与 CI/pytest 失败归因记录对照。**≥1 起**即触发五查清单复核（不到判错线也须复核）。
  * **B**：画像节缺席 ∨ 连续两代「数据截至」戳相同（零刷新）⇒ 机制空转判错。取证：`grep -L "链路成本画像" <近两代 ablate 报告文件>`（报告文件指针 = 跨代账本登记行）+ 戳比对。判错后处置两段式：先降级为真跑日摩擦账附表；再连续两代无消费证据 ⇒ 废弃（走 SKILL §3 退役语义）。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **兼容性**：无破坏。纯操作纪律文本扩展，不改机器门判据、不改工具行为；采纳仓装配与运行时零感知。
* **执行耗时**：零运行时代码路径。人工成本：每代报告多两节 ≈ 半小时级；试摘按批合并 ≤ 2 轮全量（`tests/run_parallel.py` 实测 ≈ 5–6 分钟/轮，`RFC-20261207-03`）；契约措辞钉维护 = SKILL 关键句重命名时同步（`tests/test_skill_atlas_ablate.py` 29 针，分钟级）；Tier A 评估为本批准入一次性成本（结果见 §4）。
* **存量项目**：`install.sh --update` 常规通道刷新 skill 副本即咬合，无需 `atlas init`。
* **新增必填前置的旧资产兼容**：不适用——`validators/` 与 `atlas_check.py` 的 `_gate_preconditions` 无改动。
* **长期维护成本**：两面随 ablate skill 本体同生命周期（每代报告时维护），不新增独立资产；若 ablate 本身退役（其减法清单清空），两面随报告事件自然停更，无孤儿面。

---

## 3. 改动面清单 (Affected Surface)

- [x] **契约/文档**：`skills/atlas-ablate/SKILL.md`——前言**目的**段范围句扩展；§1 两句硬边界加辖域括注；新增 `## 2.5` / `## 2.6` 两节（顶层同级，仿既有 `## 3.5` 先例）；frontmatter description 触发词扩（死代码/源码减法/链路画像/哪条链路最贵）
- [x] **测试防线**：`tests/test_skill_atlas_ablate.py` 增钉 17 针（§2.5/§2.6 关键句正断言 15 + 删句必红变异 + 移句位置变异，每条命中预期违规码；措辞钉不构成行为证明，README §2.1 口径）——skill 行为面契约测试为 2026-12-04 起强制准入
- [x] **台账**：`DESIGN.md` D219 行
- [x] **留出验证（§4.5）**：触发面核对见 §4.5（不适用 + 原始输出）
- [x] **副本回写**：宿主级手工副本 `~/.agents/skills/atlas-ablate/SKILL.md`（无 install 通道，落刀批 cp 后 diff 核对，逐机执行）；装配/平台副本（各项目 `.agents|.claude|.codex/skills/`）经 `install.sh --update` 常规通道刷新，对账走 closeout 步骤 2
- [ ] **代码逻辑**：无（零新门、零运行时代码路径、零定时器）
- [ ] **版本装配**：不涉及（本批纯 docs 纪律面，无版本串锚改动；`docs/map/*.md` 无 ablate 锚（grep 0 命中），`docs/map/atlas-map.html` 的 ablate 提及为生成物 skills 目录行、非版本串锚定面）
- [ ] **CHANGELOG**：豁免——纯 docs 批（closeout 触发表批次收口规则：只对触装配面的 feat/fix 提交要求）
- [ ] **本 RFC 不执行任何具体删除**：`scripts/impact_report.py` 等死重清理属并行会话工程批（已入其暂存批），不在本批范围
- [x] **并行批次协调说明**：同日并行在飞的 `ANALYSIS-20261208-01`（文本面消融评估，判不立项）与本 RFC 正交（文本面 vs 源码面）；该 ANALYSIS 引用的 SKILL.md 行号锚（`:89-109` / `:126-136` / `:143` / `:153-156` / `:187-188`）在本批插入 §2.5/§2.6 后整体下移约 45 行，其节号引用（§3.5 等）语义不变——该件未落盘定稿，行号锚随其本批落刀时以下移后行号为准刷新

---

## 4. 验证与测试结果 (Verification)

在**本批提交后的独立干净 worktree** 中验证（当前工作树含并行在飞批次 37 文件，直接跑无法归因）：

```bash
git worktree add /tmp/rfc-20261208-01-verify <本批SHA> && cd /tmp/rfc-20261208-01-verify
python3 -m pytest tests/test_skill_atlas_ablate.py -q      # 契约措辞钉 29 针（含既有 11）
python3 tests/run_parallel.py                              # 全量（标准入口，RFC-20261207-03 起）
python3 scripts/atlas_check.py --fast                      # 快速自检（含后置登记门）
rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force   # 空目录探针（本批不改 install 分支，照跑留证）
diff skills/atlas-ablate/SKILL.md ~/.agents/skills/atlas-ablate/SKILL.md                  # 宿主手工副本（提交前已 cp 同步）
atlas eval host --cases <atlas-playground>/eval-cases.json --harness-base f50ab40 \
    --harness-cand <本批SHA> --host-root <atlas-playground>   # Tier A（快车道准入，README §2.1）
python3 scripts/atlas_defer.py report                      # 清账（closeout 步骤 13）
```

* **测试结果**：全量 `run_parallel`（干净 worktree @`0100a56`）：wall 252s，**2983 passed / 10 skipped / 14 subtests passed / 10 failed**——10 failed 集中于 `tests/test_e2e_console.py`、`tests/test_solution_e2e.py`；基线对照 = 父提交 `f50ab40` 同两文件实跑 **10 failed, 62 passed（同形同数）** ⇒ 基线既有红（并行 solution 夹具迁移批在途面），非本批引入。契约钉 `test_skill_atlas_ablate.py` **29 passed**。
* **自检结论**：`atlas_check --fast` **OK**（后置登记门 ok：新增文本无未登记后置措辞）；空目录探针 exit 0。

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**：(a) `bugs.md` 同根归纳引子族锚——本批为能力扩展非缺陷修复，无引子族；≥3 条独立审查重复 finding——双评意见无「同根重复」形态（A/B 各自独立发现，收敛点为事实核验而非缺陷引子）；(b) 改门 / 校验器 / 契约判据且 diff 落 DR4 段级锚路径族——本批 diff = `skills/` + `tests/test_skill_atlas_ablate.py` + `proposals/` + `DESIGN.md`，未触门/校验器/契约判据。
* **原始输出**：`git diff --name-only <base> <本批>` 与 `scripts/closeout_derive.py --diff-base <base>` 落刀批实跑，见 §6。
* **结论**：**不适用**（无门/校验器/契约判据改动）+ 上述原始输出复核。

---

## 6. 评审与落刀记录

**双评**：2026-12-08 两名独立 tech-proposal-reviewer（fresh context、同一输入），总评均**修后通过**（评审人 A：2 Critical / 5 Major / 5 Minor；评审人 B：2 Critical / 5 Major / 7 Minor）。意见四分法处置（全部采纳，无不采纳项）：

| 级别 | 意见（双评收敛标注） | 处置落点 |
|---|---|---|
| C | skill 行为面契约测试 + Tier A + 车道声明缺件（A=C2 / B=C1，收敛） | §3 改动面 + §4 命令 + 头部车道行；tests 增 17 针 |
| C | 消费面四查不闭集 + `--include="*.py"` 示范命令走样（A=C1 / B=M1，收敛） | §2.5 证据① 升级为全文件类型双键扫描 + 五查（新增调用串面、入口面补 `importlib` 动态边、文档面扩 skills/duty-review/AGENTS/RUNBOOK）+ 人工运行型工具标记 |
| C | §1 三句硬边界 blanket 冲突未切割（A=C2 / B=C2，收敛） | §2.5 试摘切割声明（/tmp 副本或 detached worktree、验证性动作、主树零改动）+ §1 两句辖域括注 + §3.5 辖域说明 |
| M | 链路嵌套 + 跨环境对拍撞 §1（A=M1 / B=M4+Minor-1，收敛） | §2.6 环境列、同环境内排序、嵌套记增量、包含关系标注 |
| M | token 列链路粒度不可操作（A=M2 / B=Minor-2，收敛） | 砍 token 列（§2.6 记理由与加列重议条件） |
| M | 证伪条件不齐套（A=M3：期限缺失/取证面窄/锚脆弱；B=M2+Minor-6：零刷新不可判/降级双选） | §2.2 重写：期限 2 代际或 6 个月；A 取证面扩五信号；B 戳机制 + 两段式降级 + 报告锚定 |
| M | 试摘载体与基线定义含混（A=M4 / B=C2③，收敛） | §2.5 证据②：载体钉死 /tmp 副本（§9 协议）或 `worktree add --detach`；基线 = 当前工作树（含在飞改动）须声明 |
| M | `~/.agents` 误归因 install.py 装配语义（B=M3） | §3 副本行拆两层：装配平台副本（install 通道）vs 宿主手工副本（cp+diff） |
| M | §4 验证序列缺装配刷新且未用标准入口（A=M5） | §4 重排：干净 worktree 协议 + run_parallel 标准入口 + 空目录探针 |
| M | `docs/map` 无锚声称字面为假（B=M5） | §3 改动面措辞修正（html 生成物提及，非锚定面） |
| m | §2.5/§2.6 落位歧义、「§0 目的段」指名失准（A=m1） | 顶层同级节（仿 §3.5）；改称「前言**目的**段」 |
| m | 证据② 输出未标节选（A=m2） | §1.2 标「节选」 |
| m | 摘要「golden 逐字节」无正文对应物（A=m3） | §0 收编口径判据改为「§2.5 双证据」 |
| m | `NON_ASSEMBLED_SCRIPTS` 执行耦合未提（A=m4） | §2.5 执行纪律：命中装配清单 ⇒ 同批同步清单与对应测试 |
| m | 试摘 §12 成本未预算（A=§2.3 / B=Minor-3，收敛） | §2.3 补试摘/契约钉/Tier A 耗时 |
| m | 冷读者措辞（B=Minor-5） | §0「外部提示词」加注入来源；「采纳仓零感知」改口 |
| m | 四链路未声明非闭集（B=Minor-7） | §2.6 非闭集声明 |
| 事实纠错 | B 称「tests/ 下无 test_skill_* 文件」——实存 4 份（`test_skill_apply/atlas_ablate/e2e/onegate.py`），本批为**增钉**非首创 | 本表留痕；B 报告该句按此更正 |

**落刀批实测**（2026-12-08 收口回填；全部在 `/tmp/rfc-20261208-01-verify` @`0100a56` 干净树实跑，批提交 = `0100a56`，6 文件 +398/−5）：

* 契约钉：`pytest tests/test_skill_atlas_ablate.py` → **29 passed**（起草当轮即用其咬出「契约针须全文唯一」：§2.6 初稿含「G2 证伪预登记」与 §3.5 原针撞串，变异删首现致 §3.5 针空转——措辞已避开）。
* 全量 / 基线对照 / 自检 / 探针：见 §4 测试结果（10 failed 经 f50ab40 同形对照归因为基线既有红）。
* **Tier A（快车道准入）**：`atlas eval host`（`--harness-base f50ab40 --harness-cand 0100a56`，宿主 = atlas-playground，ledger 落 `atlas-playground/.atlas/runs/eval-host/ledger.json`）→ cases 5，**pass2pass=5 / pass2fail=0 / fail2pass=0 / anchor_missing=0 / new_red=0，gate_green 15→15**。
* **清账**：`atlas_defer.py report` → 总计 2 / open 2 / **到期 0 / 临期 0**（既有账未新增；到期 0 满足收口判据）。
* **留出触发面核对原始输出**：`git diff --name-only f50ab40..0100a56` = 6 文件（`DESIGN.md` / `proposals/` ×3 / `skills/atlas-ablate/SKILL.md` / `tests/test_skill_atlas_ablate.py`，未触门/校验器/契约判据路径族）；`closeout_derive.py --diff-base f50ab40` = 步骤 1（门自检已跑 OK）/ 2（装配面：探针 exit 0 + 副本 diff 逐字一致）/ 5（源包→副本方向，宿主手工副本 cp+diff 完成）/ 7（本提交）/ 13（清账到期 0）。
* **留出结论**：不适用成立。
* 收尾：验证 worktree（`/tmp/rfc-20261208-01-verify`、`/tmp/base-check-f50ab40`）与探针目录已清。
