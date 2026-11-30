# 提案标题：Atlas 仓内设计提案的独立复述审查

> 提案编号：RFC-20261130-01
> 提案作者：@sunwenzhe
> 关联状态：已拍板·已落刀
> 影响范围：Atlas 仓内提案评审流程文档与模板（proposals/） | 对应一致性测试 | 出厂测试计数镜像
> 来源：`ANALYSIS-20261130-01-egm-blind-comprehension-mechanism.md`

## 1. 现象与证据

Atlas 全档提案已采用同一冻结输入、互不可见双评（`proposals/KICKOFF-requirement-protocol.md:41-50`），但评审产物只有 findings 与合流结论，没有审查者用自己的话复述方案的义务。

这留下一个难以发现的口子：审查者与作者都默认了某些未写进文档的前提，审查者因此“没报问题”，作者也误以为方案已能被局外人独立理解。EGM 的 comprehension 阶段要求审查者先复述“方案提议什么”和“文档所说的现有系统如何工作”，无 finding 也保留复述，作者再对照意图（官方 `agents/comprehension.md:35-37,56-57`；`skills/egm-review/SKILL.md:72`）。

本提案只把这条理解证据接入 **Atlas 仓内、完整设计文档、全档双评** 这一个明确场景。

## 2. 决策与权衡

### 2.1 适用范围（严格限缩）

同时满足以下三条才启用：

1. 对象是 Atlas 仓内的 RFC 或高价值设计提案，且有完整设计文档；
2. 已按 `KICKOFF-requirement-protocol.md` 判为全档；
3. 使用并行双评审。

明确不启用：轻档单评、无并行环境降级单评、逐轮推荐复核、采纳项目的设计决策审查、PRD/E2E/实现代码审查、无形文档的主张复核。

本提案不修改 `shared/independent-review.md`、不修改装配 skill、不改变采纳者行为。

### 2.2 先只读文档复述，再读背景材料

每位审查者在同一 fresh context 内按固定顺序执行：

1. **第一阶段只读目标设计文档**：不读 ANALYSIS、历史讨论、推荐结论或其他背景文件；
2. 先写两段独立复述，各 2–5 句：
   - **这份方案提议做什么**：目标、范围、关键选择、明确不做的事；
   - **按这份文档，现有系统如何工作**：只复述文档提供的现状，不补脑内历史；
3. 复述落盘后，才读取其余冻结输入，继续既有双评维度与 findings。

即使没有任何 finding，也保留复述。两位审查者使用同一冻结输入、逐字相同指令；差异只来自独立上下文，不来自不同提示词。

### 2.3 复述对照并入既有 findings，不另建台账

两份评审都返回后，作者对照自己的意图：

- **一致**：不产生 finding；
- **不一致**：必须纳入该 REVIEW 的同一 findings 列表，使用既有 Critical / Major / Minor 分级与编号；
- **审查者误读或审查失败**：在该 finding 的处置中写明，必要时按同一冻结输入重派；不得伪装成文档缺陷；
- **接受歧义**：若对应 finding 仍存在，只能按既有处置闭集记录；Critical 仍只能由 `fixed` 或 `false_positive` 关闭。

复述本身不自动定级。只有能指出具体位置、事实影响与推理路径的文档问题才成为 finding；写不出复述先区分为“文档缺上下文”或“审查失败”，不得仅因复述失败判红。

### 2.4 只审方案，不审实施就绪度

本机制固定为 `scope_mode = proposal`：审目标、范围、非目标、现状、关键取舍与验收口径。

- 不因缺文件清单、API 细节或实施步骤判红；
- 不重新评审已进入实施阶段的任务卡或代码 diff；
- 实施就绪度仍由既有实施审查承担。

报告范围固定写 `实施就绪度：不在本次范围`，不新增 `implementation / both` 模式，也不新增聚合状态。

### 2.5 证据边界按轮次限定

- `rN` 的反驳只能引用 `rN` 冻结输入清单中的证据；
- “这是故意的”“我们之前讨论过”不算证据；
- 只有包外知识才能反驳时，标为 `升级`，交维护者；
- 作者补充文档后进入 `rN+1`，生成新哈希并重新派工；原轮复述与 findings 原样保留；
- 只有同一轮内偷偷追加证据、不重新审查，才视为污染。

### 2.6 软产物，不伪造硬门

独立复述是**评审指令要求的软产物**，不是机器门：

- 缺复述时，合流者在 REVIEW 中记一条流程优化建议，并注明本次理解证据缺失；
- 不改 `review.json` schema、校验器、门册或退出码；
- 不把“文档字符串存在”当成“实际审查已完成”的行为证明；
- 本提案不承诺消除所有漏审，只增加一项可对照的理解证据。

## 3. 唯一正本与改动面

### 3.1 唯一正本

本机制的完整执行规则与报告骨架只写入 `proposals/KICKOFF-requirement-protocol.md` §4。该文件是 Atlas 仓内流程正本，不随装配分发，因此不需要在 skill 中复制一份。

`proposals/TEMPLATE.md` 只在提案头部增加一行评审留痕指针，不复制报告骨架。

### 3.2 改动清单

1. `proposals/KICKOFF-requirement-protocol.md` §4：增加触发条件、两阶段读取、复述产物、软产物语义与轮次证据边界。
2. `proposals/TEMPLATE.md`：头部增加 `评审留痕` 指针，指向对应 REVIEW 与 KICKOFF §4。
3. `tests/test_proposal_protocol.py`：钉住 KICKOFF 的触发条件、两阶段顺序、软产物语义、轮次边界与模板指针。
4. `shared/gates.md`、`docs/map/gates.md`、`docs/map/index.md`、`docs/map/atlas-map.html`：新增测试文件使出厂测试文件数 110 → 111，仅同步计数token，不改判据。

明确不做：shared 契约判据、装配 skill、`review.json`、校验器逻辑、门册判据、PRD/E2E/实现审查、采纳者行为、EGM 五轮流程、README bootstrap、drift 扫描。

## 4. 验证结果

1. 轻档单评、无并行环境降级单评、采纳项目设计决策不会被新规则扩围。
2. 全档完整设计文档的双评指令包含“先只读文档复述，再读背景材料”的固定顺序。
3. 无 finding 的审查仍保留两段复述。
4. 缺复述只产生流程优化建议，不改变现有报告状态或退出码。
5. 复述不一致进入同一 findings 列表，不新建处置台账。
6. 包外证据升级后必须新轮次、新哈希，原轮产物保留。
7. 删除 KICKOFF 中的关键守卫后，对应测试变红。

计划命令：

```bash
pytest tests/test_proposal_protocol.py
pytest tests/
python3 scripts/atlas_check.py --fast
```

实测结果：

- `pytest -q tests/test_proposal_protocol.py`：**7 passed**。
- 负断言变异：打乱“先复述后读背景”顺序 ⇒ 对应测试红；把报告骨架复制进 TEMPLATE ⇒ 唯一正本测试红；两次均恢复原文件后复绿。
- 首轮全量：**3 failed / 2705 passed / 9 skipped**，失败均为新增测试文件后计数镜像仍写 110；同步四处 110 → 111 后，失败项复跑 **10 passed**。
- 第二轮全量：**2708 passed / 9 skipped / 12 subtests passed**。
- `python3 scripts/atlas_check.py --fast`：**OK**。

### 4.5 留出验证与 D156 路径交叉检查

本提案不改机器门、校验器或运行期判据，但新增了仓内评审流程规则。首轮评审指出不能由作者预先豁免 D156，因此：

- 当前已执行 `git diff --name-only` 与 `scripts/closeout_derive.py --diff-base HEAD --root . --json`；原始输出及“锚 → 路径族”判断见 `REVIEW-20261130-01-egm-blind-comprehension.md` §4。
- 实施轮已再次执行 `git diff --name-only` 与 `scripts/closeout_derive.py --diff-base HEAD --root . --json`。本提案 scoped diff = `proposals/KICKOFF-requirement-protocol.md`、`proposals/TEMPLATE.md`、`shared/gates.md`、`docs/map/gates.md`、`docs/map/index.md`、`docs/map/atlas-map.html`；另新增 `tests/test_proposal_protocol.py`。
- 全仓派生器仍计入并行会话未跟踪文件（changed=494），不能用于证明本提案无触发；已按 scoped diff 人工核对：`shared/gates.md` 仅改计数token，未改任何判据；流程正文与测试不进入运行期门。
- 本批不涉及判据族修复，D156 留出集不适用；计数镜像由全量测试直接验证。

## 5. 代价、替代方案与拍板问题

### 5.1 代价

- 每份全档设计提案多两段复述与一次作者对照，阅读成本增加。
- 复述可能流利但错误，因此它不是质量证明，只是理解偏差证据。
- 软产物可能被省略，所以不承诺机器级完整性。

### 5.2 替代方案

- **只加提示词，不改流程正本**：更轻，但没有稳定产物与唯一定点，容易漂移；不推荐。
- **引入 EGM 五轮评审**：与 Atlas 分档、双评、增量复用重复；否决。
- **给所有设计审查加机器 WARN**：需要识别审查实例并扩 schema/校验器，成本远超本机制收益；本提案不做。

### 5.3 拍板记录

2026-11-30 维护者拍板：**A**。按本 RFC 收窄范围落刀；未授权提交、推送或发版。

## 6. 评审记录

- 2026-11-30 首轮并行双评：初稿 SHA-256 `cceddb92355bf914b480d9a052a0a36000770a3984f52665a876bdd96aa81601`。
- 评审 A：PASS WITH FINDINGS（6 Major / 2 Minor）；评审 B：FAIL（7 Major）。
- 已按四分法收窄：仅 Atlas 仓内全档完整设计文档、仅 proposal、软产物、先文档后背景、并入既有 findings、按轮次补证。
- 首轮原始意见与逐项处置：`REVIEW-20261130-01-egm-blind-comprehension.md`。
- 2026-11-30 聚焦复评：A = PASS；B = PASS WITH FINDINGS（仅 ANALYSIS 两处 Minor 表述残留，已同步修正）。首轮 Major 全部关闭，无新 blocker。
- 最终状态：**已拍板·已落刀**。实施与验收结果见 §4；已随本批提交，未推送、未发版。
