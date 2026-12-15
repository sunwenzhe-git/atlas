# ANALYSIS-20261215-01 — Matt Pocock TDD skill 的三条约束（公众号二次解读）

> 来源：<https://mp.weixin.qq.com/s/OpJtOOtcpZXD3oBBXch7Qw>（2026-12-15）
> 原文与一手材料：`archive/2026-12-15/tdd-skill-article-eval/work/`
> 一手对象：`mattpocock/skills@1.3.2`（MIT；2026-12-15 抓取；仓库页 347,721★；main HEAD `4cf254e`）
> **结论：判不立项（机制零新增，建议零改动）**——文章三条约束在 Atlas 均有等价或更严落点；剩余项属 Atlas 明确不介入的代码作者层（L1/L2）。

## 0. 去重基线

- `proposals/` 既有 ANALYSIS/RFC 无本文评估；相邻件 = `ANALYSIS-20261205-01`（Matt Pocock 访谈，证据时效锚）、`ANALYSIS-20261201-01`（移植测试全绿不算行为证据，同类观察位已裁「边际收益低」）。
- 观察室既有近邻：Karpathy 编码行为四原则（2026-12-09，判不立项、零改动）、superpowers 新三大件（TDD 明确归 L2 会话纪律层，本体判不立项）。
- 与在案口径的冲突已逐条标注（§1 表末两行、§3 D 项），未翻案。

## 1. 病灶与 Atlas 对应面对照

文章病灶：LLM 默认「横向铺开」——先一口气写几十个测试，再一次性写实现；测试退化成需求描述的机械翻译；同时失败时分不清是测试错还是实现错。逐条对照 Atlas 现行落点：

| 文章的失败模式 / 机制 | Atlas 现行落点（file:line） | 判定 |
|---|---|---|
| 先红后绿不可见，人只能逐行读码 | `shared/closeout.md:98` A 档 #2「先失败的测试（Red First）」：写修复代码前必须先写一条必定失败的用例，现场证明缺陷存在；`:103` #7「红测试转绿 + 真实执行日志 / 快照，报告指明关闭依据」 | **已有，且是硬检查点**（缺陷修复类） |
| 红→绿作为可观察、难伪造的信号 | `shared/global-rules.md:46`「门会咬」四段对拍：基线 GREEN → 注入反事实 → RED → **逐字节还原** → GREEN；工具 `scripts/mutation_proof.py`（`shared/gates.md:135`） | **更严**：不仅看颜色转换，还要求红因正确、还原逐字节一致 |
| 测试是否真能咬出实现错误（而非自证绿） | `shared/gates.md:170` D175「测试 ⇔ 生产代码变异（变异得分）」**WARN 级观测面**（2026-10-30 拍板：非门、不进 `atlas_check`、不装依赖；按批 `--changed`） | **已有**：考的是测试有效性，不是测试通过 |
| 测试反模式（实现耦合 / 同义反复 / 横向铺开） | `shared/closeout.md:107-114` B 档 #4「测试反模式」——**只作证据观察、不判分**；`shared/independent-review.md:233` 同口径边界 | **已有观察位**；不判分是 D186 的刻意边界 |
| 一次一个测试 / 最小实现 / 不预判后续 | `shared/global-rules.md` §18（写码动作由宿主 agent 执行；lint 级归目标项目）；`:167` 最小实现按名引 `independent-review.md` §10.4 第 2 问 | **Atlas 不介入的层**（L1/L2） |
| 预同意 seam（测试前先确认公共边界） | E2E 面：`validators/validate_testids.py`（testid 应然 ⇔ 实然，`shared/gates.md:46`）+ `validators/validate_e2e_index.py`（AC ⇔ 用例，`:47`）；单元测试级无对应面 | **E2E 面已有机器等价物**（比「人工确认」更硬）；单元级不落 |
| Mock 自证绿 / mock 漂移 | `rings/e2e/reference.md:428`：每份 fixture 必伴生 schema（对象层 `additionalProperties:false`），且**真实响应契约须另以真实响应快照人工核对**；§5.8 证据披露（`[atlas-mock]` + MOCKED 徽标 + 未命中 fail-loud） | **已有**：连 main HEAD 新增的第 4 条反模式 Mock drift 也在覆盖内 |
| 层定位 | `docs/guide/comparison.md:37` 把 TDD 归 **L2 会话纪律层**，Atlas 定位 L4 治理与机器门禁层；`:75` 明说该层 TDD「没有外挂专门针对假测试/空断言的 AST 级抗伪造静态审计」 | Atlas 的答案是变异证明 / 变异得分，不是 TDD 循环本身 |

## 2. 机制拆解（以一手 skill 为准，不以文章转述为准）

一手材料：`skills/engineering/tdd/SKILL.md`（39 行；v1.3.2 与 main 仅差第 4 条反模式）、`tests.md`、`mocking.md`、`docs/engineering/tdd.md`。

实际规则比文章归纳的多：

1. **预同意 seam**（`SKILL.md` §Seams；`docs/engineering/tdd.md:35`）：写任何测试之前，先写下要测的公共边界并等用户确认，**无例外**。这是 skill 里最接近「门」的一条，文章完全没提。
2. **Red before green**：先写失败测试，再只写刚好通过当前测试的代码，不预判后续测试。
3. **One slice at a time**：一个 seam、一个测试、一份最小实现；第一轮是 tracer bullet。
4. **Refactoring is not part of the loop**：重构归 `code-review`；`docs/engineering/tdd.md:31` 明说 2026-06 删除重构相（理由：agent 几乎不做，且实现与审查分会话效果更好）。
5. **三条反模式**：实现耦合 / 同义反复（期望值按实现算法重算）/ 横向铺开；main HEAD 追加第 4 条 **Mock drift**（mock 行为须取自独立真相源：录制响应、依赖文档或类型、契约测试）。
6. **自我定位**（`docs/engineering/tdd.md:5`）：它是 **reference，不是 driver**；会话由 `implement` 或人驱动。这决定它不可能承担 Atlas 的机器门角色。

文章与一手材料的失真点：

- 文章「循环结束后再找重构候选」与 v1.3.2/main 冲突：重构已不在循环内；`red-green-refactor` 只是 issue #589 未修的历史措辞。
- 文章「三条设计决策」漏掉预同意 seam 与四条反模式——恰是 skill 里最像判据的部分。
- 文章「红转绿很难伪造」过强：测试可因导入错误 / 拼写错误而红，再因实现补齐而绿；skill docs 原话要求「watch it fail for the right reason」，并承认 agent 不会 100% 遵守（`docs/engineering/tdd.md:59`）；issue #589/#607/#746 仍开。
- 「90 个测试」来自 Matt 视频转述，**未独立复核，勿直引**；星数已核（347,721，2026-12-15）。

## 3. 可抄件清单（逐件给迁移形态）

| # | 可抄件 | 迁移形态（若要落） | 处置 |
|---|---|---|---|
| A | 先红后绿 | 已由 `shared/closeout.md:98/:103` A 档承载；B 档是观察位 | **已有，零新增** |
| B | 一次一个测试 / 垂直切片 | 只能落**宿主 agent 全局指令或目标项目 `CLAUDE.md`**（skill docs 自己也这样建议浏览器测试的次序）；进 Atlas 契约会撞 §18「写码动作由宿主 agent 执行」与 L2 定位 | **不落 Atlas** |
| C | 预同意 seam | E2E/验收面已有机器等价物（testid 应然⇔实然、AC⇔用例）；单元测试级 seam 确认属代码作者层 | **已有机器等价物；单元级不落** |
| D | 同义反复测试识别 | 可在 `shared/closeout.md:114` B 档示例补一句「期望值按实现算法重算」；零机器门 | **建议不落**：`ANALYSIS-20261201-01:150` 已同类裁决（边际收益低于提示面体积成本）；D175 变异得分可间接咬出 |
| E | Mock drift（main HEAD 新增） | `rings/e2e/reference.md:428` 已有「真实响应契约须另以真实响应快照人工核对」；§5.8 证据披露已硬 | **已有，零新增** |

## 4. 不抄件清单及理由

- **把 TDD 循环做成 Atlas 门 / 契约**：违反层定位（`comparison.md:37` L2 vs L4；§18 写码归宿主 agent）；「一次一个测试」是过程纪律，机器不可观测，只能靠提示词概率遵守——skill docs 自己承认 agent 会说「我读了，但我默认按老习惯来」（`:59`）。Atlas 在此层不设门是 D186/D210 的既定边界，非缺口。
- **以「红→绿」替代 Atlas 的变异证明**：红→绿可被「因错误原因而红」的测试伪造；`global-rules.md:46` 的四段对拍 + `mutation_proof.py` 已要求「红因正确 + 逐字节还原」，强度更高。
- **把 skill 的「It's working if」清单搬进 Atlas 验收**：Atlas 已有 `atlas-onegate` 行为 eval（5 条 3/3）与 skill 预算研究；再搬一层是重复。
- **seam 选择的交互体验**：skill 自己登记为最高频摩擦（issue #607，未修），无迁移价值。
- **文章中的 90 个测试 / 效果声明**：未独立复核，勿直引。

## 5. RFC 起案建议

- **不立 RFC**。改动面预估 = 0（无契约 / 门 / 校验器变更）；无评审轮、无双评对象。
- 若维护者仍要求吸收 D 项，最小改动 = `shared/closeout.md:114` 一行示例（快车道，文档面，无需新增单测）；但按 §3 的裁决建议不做：无 Atlas 侧病案，且 B 档已明确「只观察、不判分」，加例子不改变行为。
- 前置问题：无。

## 6. 附：A-lite 与 #93 测试作者规则试运行（2026-12-15 拍板）

- **A（纵向切片作为仓级流程 / 验收条款）不采纳**：tech-proposal-reviewer 只读评审 0 Critical / 4 Major / 3 Minor；源仓无「一片红」病案、收益不可观测，且 A 防不住 #93（测试替身掩盖真实形态）。
- **A-lite（agent 工作顺序）已写入 `AGENTS.md`「自仓开发工作顺序（工作习惯，非契约）」**：只用于缺陷修复 / 收窗守卫收敛类；红必须是断言失败（排除导入 / 收集 / 夹具错误）；不做逐切片 M 钉，批末按门 / 行为组统一四段对拍；切片内跑目标子集，批末全量 + `atlas_check --fast`；**不作证据、可随时停用**。
- **#93 测试作者规则**（被测守卫 / 门 / 校验器本体不得在测试里整体 monkeypatch；至少一条用例经真实 CLI / 装配入口与真实目录布局运行）试运行两批：
  - `#96 604165d`：测试 diff 中 `monkeypatch|unittest.mock|MagicMock|patch(` 零命中；用例经 `subprocess` 启动真实适配器 CLI + 临时真实目录，提交说明记录三枚变异钉逐字节还原——**正向样本**。
  - trace `2fdf21e`：仅 1 处 `monkeypatch.setattr(at, "_git", fake_git)`，替换的是外部 git 进程边界、不是被测守卫本体；`test_cli_json_is_readonly` 走真实 CLI 入口 + 真实临时目录——**按规则不判违规**。
  - 结论：两批零命中 ⇒ 按预登记「零命中 ⇒ 不成文」处置；规则保留为评审人工检查项，不进契约；再出现「守卫在测试里被整体替换」的逃逸时按同协议重试。
- 详细评审与试运行协议：`archive/2026-12-15/tdd-skill-article-eval/outputs/review-A-and-decision.md`（archive 本地留档，不入库）。

## 评审记录

- 本件判不立项、零改动，按 `atlas-article-to-rfc` 流程第 4 步「判可引才走」跳过 RFC 与双评；未双评的原因是**无双评对象**，不是漏做。
- 对照材料：`docs/guide/comparison.md`、`shared/closeout.md`、`shared/global-rules.md`、`shared/gates.md`、`shared/independent-review.md`、`rings/e2e/reference.md` 均已回代码核对，引用的行号为 2026-12-15 工作树现状。
