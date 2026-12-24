# Atlas 流水线改进提案机制 (Pipeline RFCs)

> **“凡改流水线，必留取证、必记决策、必带测试。”**

当你在真实业务项目中遇到 Atlas 自身的设计问题、契约漏洞、校验器误报或新特性需求时，请遵循本机制进行协同。

---

## 为什么要“三位一体（问题 + 决策 + 改动）”？

在常规开源协作中，常见的坏习惯是：
1. **只提代码，不记原因**：发一个 PR 改了两行正则，过两个月谁也想不起为什么改，后来人一重构又改回去了；
2. **只发抱怨，不带取证**：提个 Issue 说“你们的校验器报错了”，没有环境、没有日志、无法复现；
3. **缺少决策权衡**：改动只图自己省事，却暗中破坏了其他项目的兼容性。

Atlas 要求所有对流水线本体的改动，**必须将“问题记录 + 决策记录 + 代码/测试改动”作为一个 PR 一并提交**。

---

## 协同四步法

```
  1. 发现流水线缺陷
          │
          ▼
  2. 拷贝模板并记录取证与决策
     cp proposals/TEMPLATE.md proposals/RFC-YYYYMMDD-01-你的简短主题.md
          │
          ▼
  3. 修改代码并追加测试钉子 (tests/)
          │
          ▼
  4. 提 PR 并在描述中勾选验证结果 ──► 维护者一键审批合并！
```

### 1. 提案命名规范
文件统一放在本目录下，命名格式为：
```text
proposals/RFC-YYYYMMDD-序号-<短横线英文主题>.md
```
示例：`proposals/RFC-20261008-01-nested-router-extraction.md`

### 2. 强测试约束（变异证明）
* 若本次 PR 修复了一个门禁漏洞或新增了一条规则，**必须在 `tests/` 下同步新增测试用例或 M 系列变异钉子**；
* **代码 / 门禁 / 校验器类**改动须证明修复生效；`skills/*/SKILL.md` 行为面改动的生效证据落 `research/` 台账——措辞钉只证改动已落位、不会悄悄被改回，不证模型遵守。
* **负断言消融规则（2026-11-22，`RFC-20261122-07` §3.2.1）**：任何断言「X 被拒/缺席/不出声」的测试，**必须先摘除守卫代码实跑确认变红**后才可信——负断言对「值缺席的所有原因」都放行；摘不红的负断言只证明「该输入路径没走到」，不证明「守卫在」（出处：bmad-loop AGENTS.md Ablation rule，MIT；同认识论先例 = D206 消融口径）。
* **系统性修复的留出验证（2026-10-26，D156；`RFC-20261026-03` Phase 1）**：改门 / 校验器 / 契约判据、且 RFC §1 引子族锚（`bugs.md` 同根归纳）或 ≥3 条独立审查重复 finding、或 diff 落在 DR4 段级锚路径族的，**§4.5 必写留出集 + pre-fix 红证**；三态 `闭族` / `未闭族` / `单案修复（无留出集，须 QUEUE 观察行 owner + 期限）`。**留出独立性三条**（缺一按「同夹具变体」驳回，独立评审当场重放）：①判据输出翻转（verdict / 案数 / 最近日期 / 精确病案数至少一项；仅 WARN 文本 / 日志 / 通道变化不算）；②变异增量杀伤（既有钉全绿而留出案红）；③结构不可达（夹具不可由既有钉夹具只改日期串 / 通道 / 增删行得到）。「只换日期串 / 只换调用通道」不合格。流程门登记 = `shared/gates.md` §2.5。
* **skill 行为契约测试（2026-12-04；§2.1 快车道在 skills 行为面的细化）**：改动 `skills/*/SKILL.md` 的行为面（起手纪律、判据、唯一落点声明）时，**必须同步维护该 skill 的契约测试集** `tests/test_skill_<name>.py`——每个改动点一条正断言，外加逐条「删关键句必红」且**命中预期违规码**的定向变异；关键句重命名须同步测试，靠正断言先红挡住悄悄改措辞。**位置断言须能被「移动句子」变异接住**，仅删句非空不算过。**该测试集是措辞钉（防漂移），不构成行为证明**；行为面证据落 `research/` 台账，未跑行标「未纳入」，不得当 ok，也不得据此宣称收益。纯形态改动（错别字、格式、换行）不强制契约测试，但不豁免 §2.1 的 Tier A。真进 ablate 守卫语料须按 `tests/ablation_corpus/cases.json` 另立 case，本测试集本身不是门行。

* **门准入与退役纪律（2026-12-23，`RFC-20261223-03`）**：新增门 / WARN→FAIL 升格的 RFC 必须附 `research/decisions/<日期>-<主题>.md` 决议记录（出生证 = `evidence_problem`/`sample_n`；出院证 = `falsification`/`deadline`/`stop_loss`；保险型 / 灾难面带 FAIL 出生走 `insurance_exemption` + 维护者拍板 + 保费 + 复核期限）；非门类 RFC 写「决议记录：不适用（非门类）」。每代消融报告须列「到期待复核」三筐（判据已满足 / 零到达零触发 / 流程门无数据）+ 出生证答案索引 + 纪律体检一行。

### 2.1 分层演进车道（全仓库路径覆盖；`RFC-20261126-03`）
本节仅规范 **Atlas 自身 PR/RFC 的准入验收**（不改变 `shared/gates.md` §2.1「`atlas eval` 独立跑分门、不挂业务收口」的定位）。所有车道均**不免除**全量 `pytest tests/` 与 `python3 scripts/atlas_check.py --fast`（含 `test_install_selfcheck` 与 `SKILL_BUDGET_CHARS < 20000`）：

| 车道 | 路径覆盖范围（全仓闭集无盲区） | 必跑验收要求 |
|---|---|---|
| **快车道（行为引导与提示面）** | **仅**触及 `skills/`、`patches/project-wiring/agent-pointer.md`、`docs/`、`duty-review/`、`proposals/`、`README.md`、`DESIGN.md` | 既有一致性/体积单测照跑；当触及 `skills/` 或 `agent-pointer.md` 时，须附 `atlas eval host` 在自养宿主（`atlas-playground`）的 Tier A 回归绿灯（并建议附 Tier B 实效对照，防 Updating ≠ Benefit） |
| **慢车道（门禁、契约与运行时核心）** | 触及 `validators/`、`shared/`、`rings/`、`apply/`、`scripts/`、`_support/`、`adapters/`、`templates/`、`patches/`（除 `agent-pointer.md`）、`install.py`、`install.sh`、`bin/`、`extensions/`、`package.json`、`agents/` | 强制对应单测 + M 系列变异钉 + D156 留出验证（触发时）+ 维护者拍板；涉及校验/装配/工作流运行时须附 `atlas eval host` Tier A 装配绿灯 |
| **纯测试面** | **仅**触及 `tests/` | 对应单测 + 全量 `pytest tests/` |

> **Tier A 与 Tier B 区隔**：`atlas eval gate` 是 **Tier A（确定性检查与工作流烟测）**的硬回归门；Tier B（headless Agent 端到端重放）受模型随机性影响，仅作 `research/` 收益对照与人工/rubric 评审输入，不直接进确定性阻断门。
>
> **规范要求不等于 CI 已执行**（`RFC-20261127-03` §6.2）：本表是 PR/RFC 准入验收规范；CI（`.github/workflows/tests.yml`）当前只跑 preflight，release 不强制 `atlas eval host` Tier A——发布/评审时须由人按本表补跑并留证据。

> **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：慢车道改动若在 `validators/`
> 或 `atlas_check.py` 的 `_gate_preconditions` 新增必填字段 / 必填前置，RFC §2.3 必须回答
> 「上一发布版资产是否满足」；不满足 ⇒ 评估 P2（触发与登记见该 RFC §6）。

### 3. 一键审批体验
当维护者打开你的 PR 时，通过查看 `proposals/` 中的提案记录，可以一秒看懂：
* **前因后果**：你在什么场景下报了什么错；
* **为什么这么解**：否定了哪些不合理的方案；
* **代码与测试**：改动是否克制，全套测试是否全绿。
* **留出验证面（系统性修复触发时，D156）**：留出集是否真独立（三条判据、评审当场重放）、pre-fix 是否真红、post-fix 是否真绿、三态与证据是否一致、触发是否被逃（(b) 路径交叉检查 = `git diff --name-only` + `scripts/closeout_derive.py` 路径族表手工对照；**审查者须自行重跑并粘贴原始输出，不得只引作者 §4.5**）；不得无留出而宣称闭族。
审批通过后一键合入主干，所有人即刻受惠！

---

> **非 RFC 的长期待办**见 [`BACKLOG-execution-layer.md`](BACKLOG-execution-layer.md)：执行层最终自建，Trellis 只是当前插件。该文件只登记能力，不授权实现；落地仍须走本目录的 RFC 流程。

> **编号规则（2026-10-26，D154 批补）**：`RFC-YYYYMMDD-NN` 与 `REVIEW-YYYYMMDD-NN` 两列号**各自独立递增**；并行会话同日撞号（先例：2026-10-26 两个 06）⇒ 保留先落盘者，后到者在文件名主题段加主题后缀区分（当日先例 = `-batch-a-implementation` / `-weakness-family-heldout-validation`），并在实际裁决行点名自己引用哪一份。

> **设计提案独立复述审查（2026-11-30，[`RFC-20261130-01`](RFC-20261130-01-design-doc-blind-comprehension.md)，已拍板 A·已落刀）**：仅 Atlas 仓内完整设计文档的全档双评——审查者先只读目标文档写两段独立复述，再读背景材料；复述是软产物，并入既有 findings，不加机器门。台账 [`REVIEW-20261130-01`](REVIEW-20261130-01-egm-blind-comprehension.md)；来源 [`ANALYSIS-20261130-01`](ANALYSIS-20261130-01-egm-blind-comprehension-mechanism.md)。

> **需求起手与评审接力协议（2026-11-14，`RFC-20261114-07`）**：起案 / 评审会话默认走 [`KICKOFF-requirement-protocol.md`](KICKOFF-requirement-protocol.md)——起手三件套 + 一次对齐门（零口令，用户正常说需求即入场）；全档提案评审**并行双评**（同一冻结输入、合流四规则）、意见**四分法处置**（自证面直接修 / 判断面回应留痕 / 真取舍升级一次 / 回评审按派工）。skill 面 = `skills/atlas-onegate/`（随装配分发）。

> **adopt 开户交尾「手写区填实」（2026-11-29，[`RFC-20261129-02`](RFC-20261129-02-adopt-onboard-stage.md)，已拍板落刀 `1a7d490`）**：AGE onboarding 内核交尾化吸收——契约细则落 `apply/reference.md` §1「开户交尾·手写区填实」段 + `skills/atlas-apply/` 薄桩指针；外部评估底稿 [`ANALYSIS-20261129-03`](ANALYSIS-20261129-03-attractor-guided-engineering-age.md)（`duty-review/QUEUE.md` AGE 行）。

> **需求变更包第二批「机器元数据解析与只读软校验」（2026-11-29，[`RFC-20261128-01-B2`](RFC-20261128-01-batch2-machine-metadata-readonly.md)，已拍板落刀已推 `57af7bd`…`1670001`；父提案 [`RFC-20261128-01`](RFC-20261128-01-requirement-as-change-package.md)）**：`read_requirement_fields` 键集扩 11 键 + 状态门控字段/值面 WARN + `_index.md` 按域派生索引 + validate_prd 追溯行（全 WARN 零 FAIL）+ 指针串对齐权威改判；台账 [`REVIEW-20261128-01-B2`](REVIEW-20261128-01-batch2-machine-metadata-readonly.md)。

> **需求变更包第三批「事实快照登记、按域写回引擎与收口门」（2026-11-29，[`RFC-20261128-01-B3`](RFC-20261128-01-batch3-snapshot-writeback-closeout-gate.md)，已拍板落刀已合入本地 main `84506ac`…`76de3c6`，待推送）**：首个对域产品事实的机器写面——`_support/prd_tables.py` 表锚单源 + `_support/fact_writeback.py` 写回引擎（快照登记/漂移逐行 before 匹配+自动 rebase/按域行编辑四联动/attempt 台账 skipped 一等态/差分校验）+ 收口门宽车道（NB1 allowed_extra）+ `fact-snapshot`/`preview` 命令 + 治理链 D8 + 人工假收口 WARN；台账 [`REVIEW-20261128-01-B3`](REVIEW-20261128-01-batch3-snapshot-writeback-closeout-gate.md)。

> **投入面立项判定（2026-12-04 立，2026-12-24 改判；`atlas-ablate` §3.5，方案 [`RFC-20261204-04`](RFC-20261204-04-decision-intake-protocol.md)）**：新机制值不值得做——**不等真实病案、不设改动大小门槛，合理 + 用户体验更好即可立项**（更省 token / 流程更顺更快 / 更少摩擦返工 / 更准更可靠 / 更省心）。保留判据：G0 受益面 / G1 合理性 / G2 证伪预登记 / G3 复用 §3 两护栏；三值结论（立项 / 观察 / 暂不立项；退役回 §3）。结论落 `research/decisions/<日期>-<主题>.md`（模板 `research/decisions/TEMPLATE.md`），机器只判材料齐套（`scripts/decision_record_check.py`），拍板仍归维护者。

> **层 3 盲评出包仪器与 skill 描述钉（2026-12-10，[`RFC-20261210-02`](RFC-20261210-02-blind-review-instrumentation-and-skill-frontmatter-pin.md)，已拍板落刀·工作树）**：harness² 窄吸收三小件——`scripts/blind_arms.py`（`order`/`pack`/`check`）+ `research/2026-11-21-ablation-rubric-v1.md`（v0 保留）+ runbook §4 不一致处置 + `tests/test_skill_frontmatter.py` 描述非空钉；1+2 绑拍、3 单拍，零 `shared/` 门改动；分析底稿 [`ANALYSIS-20261210-01`](ANALYSIS-20261210-01-harness2-reread-12factor-lens-mechanism.md)。
