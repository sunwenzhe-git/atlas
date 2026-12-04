# 提案标题：智能体文本面的打开率取证与单变量消融

> 提案编号：RFC-20261204-01
> 提案作者：@sunwenzhe
> 关联状态：部分落刀（P0/P1 已实施；P2/P3 按 §3.5 判定「暂不立项」，见 `research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md`）
> 影响范围：脚本工具 (scripts) | 核心契约 (shared，仅登记行) | 消融 skill (skills/atlas-ablate，仅范围声明)
>
> 评审留痕：见 §5（2026-12-04 并行双评合流）

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`atlas-ablate` 的消融范围与 `ablate_all.py` 的盘点口径。
* **触发时机**：维护者执行代际消融（层 1/层 3），或追问「某份契约文本是否值得占上下文」。
* **具体行为**：消融只覆盖「门」，不覆盖「面向智能体的文本」。`scripts/ablate_all.py` 模块 docstring 自述范围 = `atlas_check.py` 的 `VALIDATORS` 全量 + 内联 `check_*` 行函数；`skills/atlas-ablate/SKILL.md` §1–§3 的三层漏斗同样只以「门 / 机制」为单位。结果是：一份 171KB 的 `shared/gates.md`、一份 44KB 的 `shared/independent-review.md`，从来没有被测量过「真实任务里被打开过几次」，也没有任何机制能回答「删掉它会掉分还是只是省字节」。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
# 装配面文本体量（2026-12-04，本仓实测）
shared/ 全部 .md                         359,387 B
  shared/gates.md                        171,660 B
  shared/independent-review.md            44,586 B
  shared/stack-profile.md                 33,960 B
  shared/single-source.md                 27,829 B
  shared/closeout.md                      22,266 B
  shared/global-rules.md                  17,352 B
skills/frontend-design/SKILL.md            36,540 B
skills/atlas-ablate/SKILL.md               11,727 B

# 既有消融面（scripts/ablate_all.py:1-15 docstring 原文）
范围：当前 `atlas_check.py` 的 `VALIDATORS` 全量 + 所有内联门行函数
      （`check_*` 中调用 `rows.add` 的函数，调度器 `check_validators` 除外）。

# 既有装配清单（install.py:788-807 自检项，抽样）
c("共享契约",        .../shared/global-rules.md)
c("门登记表",        .../shared/gates.md)
c("收口清单",        .../shared/closeout.md)
c("独立审查骨架契约", .../shared/independent-review.md)

# 文本面已有一部分机器约束（scripts/ledger_snapshot.py:37）
LINT_GLOBS = ("docs/map/*.md", "shared/*.md")
```

### 1.3 与本仓既有方法论的边界

`skills/atlas-ablate/SKILL.md` §5 已明确：token 靠宿主会话手工转录，**禁止 Atlas 侧遥测**（宿主无关前提），且「机制提示词同会话交织，逐机制 token 归因物理不可分」。本提案**不推翻**该结论：不承诺逐文件 token 归因，只做两件可取证的事——「这份文件在真实会话里有没有被读」与「摘掉它之后质量掉不掉」。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

分四个可独立拍板的阶段，前两阶段零行为改动、后两阶段复用既有消融设施：

**P0 打开率取证（只读取证，不装配、不进 CI）**

新增 `scripts/text_surface_usage.py`，维护者本地运行：

* 输入：宿主导出的会话记录（JSONL）+ 装配清单；
* 输出：每个装配面文件的「被 Read 次数 / 首次读取轮次 / 零读取」三列；
* 装配清单来源 = **读取** `install.py` 自检项（shared 契约 / roles / validators / scripts）+ `skills/*/SKILL.md` + 采纳仓 `AGENTS.md` 的 atlas 指针段；本脚本自身不注册进该清单，避免自指；
* 差异化适配通过 `--read-cmd-pattern` 参数（不同宿主工具名不同），**不内置任何宿主机型判断**；
* 定位为维护者取证工具：不随 `install.py` 装配，不登记为门，不改变退出码。

**P1 文本面账本（盘点 + 三分类，输出留档）**

同一脚本增加 `--inventory`：输出「路径 / 字节 / 注入方式 / 分类 / 最近修改」表，分类只有三个值：

| 分类 | 判定 | 处置 |
|---|---|---|
| `mirror`（装配镜像） | 与源正本逐字节相同或是生成物；判定**直接复用** `ledger_snapshot.py` 的 `DEFAULT_PATHS` / `LINT_GLOBS` 与 `install.py` 装配清单，不自行定义镜像白名单 | 不删；校验收敛 |
| `enforceable`（可强制） | 句子内容是「字段 / 常量 / 路径 / 计数 / 枚举」等可对账事实 | 转检查器后删文字 |
| `judgment`（判断性） | 只剩「为什么这么定 / 何时用哪档 / 取舍理由」 | 只有 P2 通过才保留 |

**P2 单变量文本消融（复用 ablate 设施，不改门逻辑）**

给 `ablate_all.py` 增加 `--surface text`：

* catalog 扩展：`build_catalog()` 新增 `text` 条目类型（路径 / 字节 / 所属装配面），门条目路径不变；`--surface text` 只替换摘除对象，复用既有的隔离副本、sha256 还原与 matrix 输出；
* 比较臂 = **全量 vs 全量−单个文件**（一次只摘一个），不使用 A/B/C 三臂；
* 判分沿用 `research/2026-11-21-ablation-outcome-campaign-runbook.md`：后置门册机器主判 + 人盲评二元最小化 + 质量噪声带；
* 护栏沿用 `SKILL.md` §3：双证据立案、最小持续 2 代、保险型豁免（权限 / 数据丢失 / 契约破坏 / 鉴权 / CI 面文本永不进清单）；
* 预登记（运行前写入 `research/`）：摘除后盲评中位数不低于全量臂，且连续 2 代同向，才进「可删候选」；否则回填观察名单。

**P3 文档-源码漂移对账器（对应 `enforceable` 类）**

新增 `validators/validate_doc_facts.py`（或并入 `validate_docs_governance.py` 族，二选一由实施时按行数定），职责收窄为**值级对账**：

* 只抽取 md 代码块内的文件路径、常量名、schema 字段名，对 `git ls-files` 与源码 AST 做零命中判定；
* **不做**计数镜像对账（`ledger_snapshot.py` 的 `LINT_GLOBS` 已覆盖 `shared/*.md` 与 `docs/map/*.md`）；**不做**机制篇触及提示（`RFC-20261122-04` 的 `mechanism_doc_findings` 已覆盖）；
* 只提示、不改退出码；示例块用行内注解 `<!-- doc-facts: example -->` 豁免，未加注解的虚构值即报 `WARN（文档事实）:`。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：文本面的真实成本是 token，而 `SKILL.md` §5 已论证 token 逐文件不可归因。因此 P2 只能测「质量掉不掉」，测不出「省了多少」。当质量对摘除不敏感时，消融结果为「零 delta」，无法区分「该文件无用」与「本任务集没触发它」——这正是 `SKILL.md` §2 所述「零信号 ≠ 无用」的老坑。若接受该反方，则应**否决**「按 token 收益排序做文本减法」的备选，P2 只在「打开率为零 + 质量不掉」双证据下立案，且只对少数高字节文件做。本提案按此收窄。
* **证伪条件**：若 P0 在 ≥10 个真实会话上测得 `shared/gates.md` 与 `shared/independent-review.md` 的读取率均 ≥80%（每次任务都被打开），则「高字节低打开」的前提不成立，P2 不立项，只保留 P0/P1/P3。命令：`python3 scripts/text_surface_usage.py --transcripts <dir> --inventory`，判据 = 两文件 `read_count / session_count` 均 ≥0.8。
* **其他备选**：①A/B/C 三臂（否决：A→B 同时改变文本量与文本类型，delta 不可归因）；②直接按「复述代码」批量删（否决：会误伤 `mirror` 类与 `ledger_snapshot.py` 钉住的刻意镜像）；③内置跨宿主遥测（否决：违反 `SKILL.md` §5 宿主无关前提）。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **存量采纳仓无历史会话记录**：P0 首轮只能在源包自测（`SKILL.md` §1 已记源仓 23 机制全 SKIP 的教训），采纳仓数据需其维护者导出，不能由 Atlas 侧强取。
* **P2 成本**：单文件 2 臂 × 3 任务 × 2 代 = 12 次任务跑，只能对「高字节 + 零打开」的 3–5 个文件做，不可全库铺开。
* **单变量 vs 捆绑的取舍**：既有层 3 用捆绑摘除，是因为门共享守卫语料、单摘会互相掩盖；文本面各文件无共享语料，单变量才能把 delta 归因到具体文件。两种口径不合并，`--surface text` 显式只做单变量。
* **P3 误报**：md 里的示例值本就是虚构的（如 RFC 里的 `RFC-YYYYMMDD-01`），对账器必须有「示例块豁免」注解约定，否则狼来了。
* **长期维护**：P0/P1 是一次性取证工具，稳定后可降为 `scripts/` 下的低频脚本；P3 若误报率高于 10%，按 `RFC-20261122-04` D7 的既有纪律不升格为门。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **契约/文档**：`shared/single-source.md` 增一行「文本面分类登记」；`skills/atlas-ablate/SKILL.md` §2 增一句「`--surface text` 的范围声明」。
- [ ] **代码逻辑**：新增 `scripts/text_surface_usage.py`；`scripts/ablate_all.py` 增 `--surface text` 分支（不改门摘除路径）。
- [ ] **测试防线**：新增 `tests/test_text_surface_usage.py`（装配清单覆盖 100%、字节数 = `wc -c`、零读取判定、计数镜像不被误判为独立文本）；`tests/test_ablate_all.py` 增 text surface 用例。
- [ ] **P3（可选，单独一批）**：`validators/validate_doc_facts.py` + `tests/test_validate_doc_facts.py`。
- [ ] **版本装配**：`install.py` 自检项若纳入新脚本，同步 `docs/map/index.md` 计数镜像与 `ledger_snapshot` 期望值。

**明确不做**：不删任何装配镜像；不建跨宿主遥测；不改任何门的判据或退出码；不做 LLM 自动改写文档；不把 P2 结论自动落刀（退役仍由维护者拍板）；不新增 A/B/C 三臂模式。

---

## 4. 验证与测试结果 (Verification)

P0/P1 已实施；P2/P3 未实施。

实施面：

* `scripts/text_surface_usage.py`：只读；不装配、不登记为门；退出码仅 0（正常）/ 2（输入不可用）。
* `tests/test_text_surface_usage.py`：7 个用例，覆盖装配清单解析、非文本过滤、字节 × 磁盘一致、`mirror` 分类、代码块占比、读取事件、JSON 字符串参数与退出码。
* 计数镜像：`ledger_snapshot.py --write` 同步 `〔数:出厂测试文件〕` 115→116 共 3 处；`tests/refresh_count_anchors.py --write` 同步 `atlas-map.html` 3 处，写后自检全绿。

实测：

```text
pytest tests/test_text_surface_usage.py                                            7 passed
pytest tests/test_text_surface_usage.py tests/test_ledger_snapshot.py \
       tests/test_map_anchors.py tests/test_canonical_consistency.py                56 passed
python3 scripts/atlas_check.py --fast                                              OK
```

源包首次盘点：装配面文本 26 份、759,082 B；最大三份为 `rings/e2e/reference.md` 184,086 B、`shared/gates.md` 171,660 B、`rings/prd/reference.md` 74,319 B；初审 `judgment` 22 / `mirror` 4 / `enforceable` 0。`enforceable` 为零说明当前 P3 的直接收益面很小——是否立项应等打开率与值级对账的真实数据，不按文档体量推断。

P2/P3 未实施，计划命令与判据：

```bash
python3 scripts/ablate_all.py --root <采纳仓> --surface text --catalog-only
pytest tests/test_validate_doc_facts.py
```

1. 注入一个无任何引用的假文件，P0 报 `read_count=0`；每轮必读的文件报 `read_count=session_count`；
2. P2 摘除一个 `mirror` 类文件，质量 delta 应为 0 且不进候选；
3. P2 摘除 `shared/global-rules.md`，应导致门册出现红集（证明消融臂真的摘到了有效物，不是空跑）；
4. P3 对 RFC 中合法示例值不误报，对虚构路径报 `WARN（文档事实）:`。

---

## 5. 评审记录

2026-12-04 并行双评，同一冻结输入、逐字相同指令、独立上下文；两份总判均为 PASS WITH FINDINGS。按四分法处置：

| 评审意见 | 处置 |
|---|---|
| P2 未说明 `build_catalog()` 如何扩到文本面 | 已采纳：§2.1 P2 补 catalog 扩展句，门条目路径不变 |
| P1 `mirror` 判定与 `ledger_snapshot` 计数镜像冲突 | 已采纳：§2.1 P1 改为复用 `DEFAULT_PATHS` / `LINT_GLOBS`，不自建白名单 |
| P3 与 `mechanism_doc_findings` / 计数 lint 职责重叠 | 已采纳：§2.1 P3 收窄为值级对账，显式不做后两者 |
| 「示例块豁免」无可执行格式 | 已采纳：定为行内注解 `<!-- doc-facts: example -->` |
| 「单变量」与层 3「捆绑摘除」口径冲突 | 已采纳：§2.3 写明两种口径不合并及理由 |
| P0 清单来源与「不装配」表述矛盾 | 已采纳：§2.1 P0 改为「读取自检项、自身不注册」 |
| 「脚本 / 测试不存在 ⇒ Critical」 | 不采纳：本文件为草案，§4 已声明未实施；不得按已实现项验收 |
| 「P0 打开率取证违反禁遥测」 | 不采纳：§2.1 P0 已限定只消费维护者导出的 JSONL、不内置宿主采集 |
| 「P3 误报率无数据」 | 留待实施：按 §2.3 以首周真实误报率决定是否升格，不预填数据 |

---

## 6. T6 实测与 P2 决策（2026-12-04，atlas-playground）

首个真实任务（`HOME-CLEAR`：内联脚本外置，行为等价重构，无新增 AC）全程读数：

* 装配面 42 份 / 798,260 B，任务期间 **Read 触达 2 份**：`AGENTS.md` 2,059 B（全文）、
  `shared/independent-review.md` 44,571 B（审查子代理按派工单只读 §10.3–§10.5 片段）；
* `shared/gates.md`（167,898 B）、`rings/e2e/reference.md`（184,086 B）、
  `rings/prd/reference.md`（68,148 B）、`closeout.md`、`global-rules.md`、
  `single-source.md`、`stack-profile.md` 与 9 份 `atlas-*` skill **零 Read**；
* 四次门禁拦停（task_card、机制篇申报、structure baseline、暂存面≠实审面）全部按
  错误信息修正，未读 `gates.md` / `closeout.md`——门自身携带了最小修复契约；
* `independent-review.md` 的读取是派工单强制，不代表有机需求；E2E reference
  的消费者是「改 E2E」动作，本轮重构刻意规避，故不能据此判其冗余。

**P2 决策：暂不立项。** 证伪条件（两份重点契约读取率均 ≥80%）未触发，但 n=1、
同一操作者、无 AC / 无 E2E 变更，样本不足以立案。后续按 §3 护栏攒 n≥3 同类真实任务
（每代至少一次「含 AC + E2E 变更」的任务，以覆盖被规避的消费面）后再评。
**P3 继续默认不立项**：本轮 `enforceable` 面仍只有 1 份（`templates/e2e/case-shard.md`）。

台账：`atlas-playground/EXPERIMENTS.md` § R6；决策记录：`research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md`（按 `skills/atlas-ablate/SKILL.md` §3.5 五道闸）。
