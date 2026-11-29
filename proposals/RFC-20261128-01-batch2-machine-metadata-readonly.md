# 提案标题：需求变更包第二批——机器元数据解析与只读软校验（WARN，不写回）

> 提案编号：`RFC-20261128-01-B2`（子案，挂父提案 `RFC-20261128-01-requirement-as-change-package.md` §3 第二批）  
> 提案作者：@sunwenzhe  
> 关联状态：修订稿（初稿并行双评 PASS WITH FINDINGS，2026-11-29；处置见 REVIEW 台账）  
> 影响范围：脚本工具 (scripts) | 校验器 (validators) | 派生视图 (requirements/_index.md)  
> 硬边界（父提案已定，本批不可越）：**只读不写回**——本批禁止任何对域/全局产品事实（`product/prd/**`）的机器写入；快照登记、漂移检测、幂等写回、收口门、delta/快照结构校验全部归第三批。

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：父提案第一批（已提交 `735d965`）已把需求变更包契约落进 `rings/prd/reference.md` §12.6–§12.9 与 `shared/single-source.md` §1/§4——元数据字段、delta 闭集、生效矩阵、权威改判全部有契约正本。但机器面仍是零：`atlas workflow plan/verify/finish` 不解析变更包元数据，域产品事实的 `source_requirement_ids` 无机器校验，按域浏览索引无生成器。
* **触发时机**：需求落点状态推进到 `已确认`/`已拆` 后，运行 `atlas workflow plan --requirement <落点>` / `atlas workflow verify --unit <ID>` 时。
* **具体行为**：元数据缺失（`affected_domains` / `fact_snapshot` 等）时机器全程静默——生效矩阵（§12.6）写明这些状态**必填**，但没有任何 WARN 提示补字段；需求变更包的域影响与事实快照信息不进 plan/verify 输出，执行层无从感知；收口提示不含按域待写回计划。契约要求的「下次 plan 时 WARN 提示补字段」「下次 verify 时 WARN 提示补字段」（§12.6 生效矩阵存量行）无机器承载。

### 1.2 客观证据与日志 (Minimal Evidence)

1. `_support/workflow_plan.py:228` `read_requirement_fields` 键集封闭为 `("类型", "关联需求", "状态", "结论", "证据")`——变更包六字段（primary_domain / affected_domains / affects_global_fact / fact_snapshot / parent_requirement / slice_disposition）一个都不解析。
2. `scripts/atlas_workflow.py:130-135` plan 落点模式只对「缺状态行」「候选未确认」打 WARN；字段完整性判据不存在。
3. `scripts/atlas_workflow.py:602` verify 的 `requirement_root_findings`（覆盖性对账 + 状态机一致性）不查变更包字段；该函数全仓仅此一处消费、只打印不门控。
4. `validators/validate_prd.py:426` 已枚举域级文件（`prd/<slug>-prd.md`）并有「域清单↔域级文件」判据（:650-656），但无 `source_requirement_ids` 引用合法性判据；需求侧域 slug 合法性也无判据。
5. `requirements/_index.md` 在契约里登记为「派生导航视图，非真相源、不作判据输入」（`shared/single-source.md` §1），但仓内无任何生成器（`grep -rn "_index.md" _support/ scripts/` 零命中）——按域浏览只能手工维护，随元数据推进必然漂移。
6. `_support/workflow_plan.py:477-485` `requirement_pointer_text` 仍写旧权威语境「按权威源排序（需求原文 > 需求 PRD > 任务 PRD > 设计文档 > 代码惯例）回查落点」——维护者 2026-11-28 已拍板规范权威改判（确认稿 = 已确认范围内目标行为的规范；原文 = 证据与逐字转录来源；冲突不得静默二选一，登记冲突并重新确认；旧「冲突时原文优先」退役，`rings/prd/reference.md` §12.7）。`docs/map` req 节点旧措辞已当场修（`e3a6be5`），本串是遗留尾巴；钉子 `tests/test_atlas_workflow.py:2063`（`test_requirement_pointer_text_mentions_authority_order`）须同批同步。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

**方案总结**：扩 `read_requirement_fields` 键集为超集，plan/verify 按生效矩阵做**状态门控的字段完整性 WARN**（stderr 提示，不拦停、不入记账、不扣预算），plan/verify JSON 透传变更包元数据摘要，finish 只输出按域待写回计划（纯报告），`validate_prd.py` 增加零 FAIL 的 WARN 级追溯判据，plan 落点模式幂等刷新 `_index.md` 按域索引，顺带把指针串对齐权威改判。

**为何这是正解**：生效矩阵的「下次 plan/verify 时 WARN」本来就指定了状态门控的触发面；第二批的全部机器价值（感知域影响、感知快照、索引浏览）都能在**不写回任何产品事实**的前提下兑现，与第三批的写回门形成干净的先后边界。

#### 2.1.1 WARN 判据设计——四坑（用户 2026-11-28 拍板写进提案过双评，评审必看）

**坑一：存量/新建机器不可区分 ⇒ 判据只能状态门控。**
需求落点无时间戳、无迁移标记，机器分不出「存量没填」还是「新建漏填」——因此**不存在也不寻找「存量判据」**。判据统一按状态点火。

**门控总则（字段 WARN 与值面 WARN 同面、同门控）**：
* 触发面 = plan 落点模式（`--requirement` 命中落点）/ verify **本卡落点**（`--unit` 目标卡的 `target_task.requirement_root`；**非全仓扫描**——全仓面留给既有覆盖对账语义）。
* 状态基面 = `read_requirement_status`（`read_requirement_fields().get("状态")`）。**状态行缺失或状态值不在词表（候选/已确认/已拆/已收口）⇒ 零字段 WARN 零值面 WARN**（靠不命中触发集隐式成立的规则显式化，防实现歧义）。
* **归档回落态优先于状态**：resolve 后实体位于 `requirements/archive/` ⇒ 一律零 WARN——归档不可变，不催人编辑归档文件补字段（只读不迁移）。
* plan 门控状态集 = `{已确认, 已拆}`（已拆 = **有意加严**：plan 在已拆态重拆卡是常见路径，超出矩阵存量行字面处如实声明，防后续评审反复）。
* verify 门控状态集 = `{已拆}`（已确认态的提示面归 plan；「已确认 + 有卡」是合法长态，有既有状态机 WARN 兜底）。
* `候选` / `已收口` ⇒ 零字段 WARN 零值面 WARN（候选保持旧行为；已收口只读不迁移）。

**字段 WARN（键缺判据）**：

| 字段 | 判据 | 豁免 |
|---|---|---|
| `affected_domains` | 键缺 ⇒ WARN | `**类型**：缺陷` 豁免 |
| `fact_snapshot` | 键缺 ⇒ WARN | `**类型**：缺陷` 豁免 |

缺陷豁免依据 = 生效矩阵缺陷行「可缺省；需回写时必填」；「需回写」判据归第三批收口门，第二批机器不可判 ⇒ 整体豁免，不做半套。

**值面一致性 WARN（单行可判、键存在前提，与字段 WARN 同面同门控）**：
* `affects_global_fact` 值 ∉ {`是`, `否`} ⇒ WARN（显式非法值不得静默默认，与 `类型` 同纪律）；
* `affects_global_fact` = `是` ∧（`fact_snapshot` 键缺 ∨ 快照映射段无 `__global__` 子键）⇒ WARN（契约 §12.6：`是` ⇒ 必须同时提供 `__global__` 快照；非缺陷下键缺已另有键缺 WARN，同根因双提示可接受，缺陷下两种缺法都归值面点火——复评 A 盲区修补：原「键存在」前提与缺陷豁免合夹会漏掉「缺陷声明 `是` 却连快照键都没有」的真信号）；
* `slice_disposition` 值 ∉ {`active`, `cancelled`, `superseded`} ⇒ WARN；
* `slice_disposition` 键存在 ∧ `parent_requirement` 键缺 ⇒ WARN（§12.9 第 2 条：子需求必须声明父需求）；
* `parent_requirement` 键存在 ∧ 格式非 `<slug>#R-NN` ⇒ WARN。

**缺陷豁免边界（防连带吞掉）**：豁免**仅限上表两条键缺 WARN**；值面一致性 WARN 对缺陷**照常生效**——缺陷声明 `affects_global_fact=是` 而快照缺 `__global__`（或键整缺）恰是「已声明要回写」的真信号。组合钉两支（缺陷 + 是 + 快照键缺 ⇒ WARN；缺陷 + 是 + 键在但段内缺 `__global__` ⇒ WARN）进 §3 测试清单。

**不 WARN 的项**：`primary_domain`（只能由显式 `affected_domains` 推导，非独立必填）；`affects_global_fact` / `parent_requirement` / `slice_disposition` 键缺省（契约无已确认必填义务）；**按域变更 delta 正文节**（归第三批收口门，本批不判任何正文结构，防越坑三）。
**重复行语义**：新键重复行取首现、不判重复（与 `read_requirement_fields` 现行为 `re.search` 一致，零新增 WARN 面）。

**坑二：仓内已有 requirement.md 解析/消费面 ⇒ 只扩 `read_requirement_fields` 键集，勿写第四份、勿顺手统一。**
真实盘点（初评 A 纠正后）：`workflow_plan.py:228 read_requirement_fields`（不判重复，**本批唯一扩展点**）；`workflow_verify.py:77 read_requirement_status` 是它的直接消费者（非独立解析器）；`workflow_plan.py:405+ requirement_relation_findings` 消费关联需求键且**输出双消费**（plan WARN + finish 收口门 `requirement_closeout`）；`bug_backflow.py:87 strict_requirement_fields`（独立解析器，判重复，AUTHORITY_FIELDS，不动）与其 `:119` 关联需求基线状态消费（不动）；`bug_record.py:177 _requirement_metadata`（独立、连围栏都不剥，不动）。本批扩第一份键集为超集——全部既有消费者只 `.get()` 旧键 ⇒ 零破坏；回归面照真实盘点钉（§4 两条回归）。三份统一是范围蔓延，明确不做。

**坑三：`fact_snapshot` 是多行映射，单行正则只抓首行 ⇒ WARN 只判键存在；`affected_domains` 容忍「键在值空」。**
`fact_snapshot` 值域 = 受影响域（或 `__global__`）→ {事实路径, commit·快照位置, 内容 sha256} 的多行映射，单行正则天然只能抓首行——因此本批对它的全部机器语义 = **键存在与否**；映射结构、域键合法、sha256 形态校验一律归第三批。`affected_domains` 同理：键在值空（`**affected_domains**：`后为空）视为「已声明」，不 WARN；slug 值合法性由 `validate_prd.py` 面负责（见 2.1.4）。机器行格式契约增量见 §3（`affected_domains` 顿号分隔单行，多行书写机器只读首行余文）。
`__global__` 子键存在性是唯一例外（子键存在 ≠ 结构校验，不越坑三）——**有界段落判定（初评后钉死）**：判定基面 = `strip_fences` 后文本（与 `read_requirement_fields` 同基，防围栏示例假阳）；段落自 `fact_snapshot` 键行起，终止于三者**最先出现**：①下一个键行（键 = 扩展后 `read_requirement_fields` 键元组全部 **11 键**：类型/关联需求/状态/结论/证据/primary_domain/affected_domains/affects_global_fact/fact_snapshot/parent_requirement/slice_disposition，`^\*\*<键>\*\*[：:]`——映射行任何书写风格不参与终止，防加粗域键行截断段落产生假 WARN）②首个 ATX 标题行（`^#{1,6}\s`）③文件末尾；在该段内 grep `__global__`。

**坑四：WARN 不进 attempts 记账/扣预算；直填卡天然豁免，用测试钉住。**
所有新 WARN 走 stderr 打印（与既有「WARN（需求落点）:」同前缀），不改退出码、不调 `record_attempt`、不触发 pause。直填模式（`--requirement` 为普通文本/文件，无 `requirement_root`）不读元数据、不打任何新 WARN、不触索引——**旧行为逐字节不变**，负断言测试钉住（WARN 场景直填夹具输出与改动前基线逐字节一致 + attempts 零新增）。

#### 2.1.2 plan/verify 元数据透传（RFC §3 第二批第 2 项）

* plan 落点模式：JSON 输出（`--json`）增加 `requirement` 对象 `{slug, status, primary_domain, affected_domains, affects_global_fact, has_fact_snapshot, parent_requirement, slice_disposition, archived}`。形态钉死：**直填模式该键恒缺**（不是 null 值）；归档回落带 `archived: true`；`affected_domains` 键在值空 ⇒ `[]`（已声明空）；其余键缺省 ⇒ `null`。人读输出加一行汇总（键缺省的项不打印，不写「未知」）。卡片 `details` 指针文本不含元数据摘要（防卡面膨胀；元数据唯一住址在落点）。
* verify：人读侧 = 值面/字段 WARN 行（2.1.1 门控）；`--json` 时**成功路径新增一行** `{"unit":…, "status":"ok", "requirement":{…}}`（明示：现 cmd_verify 成功路径无任何 JSON 输出，此为新增面、`--json` 显式启用才输出；paused/gate_fail 既有 payload 不变；目标卡无 `requirement_root` ⇒ `requirement` 键恒缺，与 plan 直填同律）。
* finish：`requirement_closeout`（`_support/workflow_finish.py:728`）返回值扩 `change_package`（元数据摘要）与 `writeback_plan`，**定形（初评 A P1 修正后）**：
  - 顶层复用既有 `product_fact_writeback`（required / conditional / pending）；
  - 每域行 =「待应用域 / affects_global_fact / 切片态」——**无逐域 fact_snapshot 登记列**（逐域子键检测恰是坑三排除的机器语义，且映射 markdown 形态无正本，假阴性会把「未登记」报成「已登记」，比没有更糟）；
  - 顶层一行 `fact_snapshot：已声明/未声明`（键级，坑三红线内；逐域登记核对归第三批）；
  - `slice_disposition` = 子需求自声明值（扩键集不含 `children`/`slice_order`，父需求侧家族态不可见，如实不报）；
  - 文案明示「按域应用与幂等写回归第三批」。
  - **消费者边界**：writeback_plan 是人读提示；第三批机器面以 closeout 门重算为准，**不以本字段为输入**（堵纯报告悄悄变第三批契约的通道）。缺陷 conditional 且无域元数据时的空域表语义 = 「缺陷不要求写回」，与普通需求缺元数据靠 `product_fact_writeback=conditional` 区分。
* **finish 判定不受新字段影响（负断言钉死）**：存量已拆落点（缺全部新字段、关联卡全归档）的 `requirement_closeout` 返回值与改动前**逐键相等**（`writeback` / `requirement_status_target` / `findings`）——仓内先例 `requirement_relation_findings` 是「plan WARN + finish 门」双消费，新 findings 函数必须不被接进收口门，防存量已拆缺字段 ⇒ 收口提示永不出现（踩「存量零阻断」硬边界）。

#### 2.1.3 `_index.md` 按域派生索引（RFC §3 第二批第 4 项）

* 生成面：**plan 落点模式**（`--requirement` 命中落点且非 `--dry-run`）在拆卡成功后刷新。plan 是需求进入执行层的唯一入口，元数据在此被解析，索引随刷成本最低；`--dry-run` 不写。
* 写入面（初评后钉死）：
  - 新建：`# 标题行` + 标记对（声明行进标记对内首行）；
  - 存量无标记对：标记对段**追加文件末尾**（手工登记内容原样保留）；
  - 标记对计数判据 = begin/end 各恰一次**且 begin 行号 < end**（顺序倒置、多对 ⇒ WARN 跳过不写，文案附修复指引——撕裂写坏标记对后不自愈，靠 WARN 可见 + 人工修复）；
  - `_index.md` 自身为 symlink ⇒ WARN 跳过（symlink 纪律与 `read_requirement_fields` / `_valid_requirement_dir` 同族，防越出 `requirements/` 写入）；
  - 写入用 tmp + `os.replace` 原子写（仓内既有原子写先例；防并行两 plan 并发写撕裂标记对）。
  - 机器节标记：`<!-- atlas:requirements-index begin -->` / `<!-- atlas:requirements-index end -->`（复用 #77 指针块三态先例）。
* 内容：总表（slug / 类型 / 状态 / 主域 / 影响域 / 全局 / 切片态）+ `## 域：<slug>` 节（primary 或 affected 命中的需求都列——多对多语义，同一需求可出现在多个域节）。来源 = 扫描活跃 `requirements/<slug>/`：按名排除 `archive`；复用 `_valid_requirement_dir` 有效性判据（symlink 目录/缺 requirement.md 不入表）；缺失单元格渲染固定「—」。**归档落点按名排除、不入表**；`__global__` 不得成为域节（`affected_domains` 含 `__global__` 时索引侧不生成该节，合法性 WARN 由 2.1.4 validate_prd 面负责）。
* 声明行（标记对内首行）：「派生导航视图（机器生成，RFC-20261128-01-B2），非真相源、不作判据输入；权威 = requirement.md；状态列可能滞后（刷新只在 plan 落点模式触发），机器节内记生成时点」——**不声明「自动保鲜」**（状态由人推进后无 plan 即滞留，如实声明）。
* 失败语义：`_index.md` 不可写/扫描 IO 错 ⇒ WARN，plan 正常完成。**反目标**：不创建/不修改任何 `requirement.md`、不创建落点、不动 `items.md`——机器只写 `_index.md` 标记对内内容。

#### 2.1.4 `validate_prd.py` WARN 级追溯判据（RFC §3 第二批第 3 项）

新增**独立行**「需求变更包追溯」（全部 WARN，**零 FAIL 新增**；**显式不并入参数 4 聚合**——该文件自注释（:474/:559）明示并入聚合会被升成 FAIL，这是零 FAIL 红线的实现级地雷）：
1. 域级文件 `**source_requirement_ids**` 行存在 ⇒ 逐个引用 slug（`<slug>` 或 `<slug>#R-NN` 形态）必须可解析为既有需求落点（活跃优先、唯一归档回落，复用 `resolve_requirement_root_by_slug`）；解析失败 ⇒ WARN。行缺省/值空 ⇒ 零输出（存量域文件没有此行是正常态，第一批契约不追溯）。
2. 需求侧域 slug 合法性：活跃落点的 `affected_domains` / `primary_domain` 各 slug 必须 ∈ 域清单或存在 `<slug>-prd.md`；未知 slug ⇒ WARN；`__global__` 永非合法域 slug（仅 `fact_snapshot`/`affects_global_fact` 语境合法）。归档落点不扫（只读不迁移）。
3. **解析器纪律（坑二锚定）**：需求侧元数据一律 import `_support.workflow_plan.read_requirement_fields`（已扩键集），**严禁现写第四份 requirement.md 正则解析器**；`source_requirement_ids` 是 PRD 环文件行、允许独立小解析。`LayoutError` / archive symlink 等布局异常 catch ⇒ 本行降级 WARN，校验器不 crash。
4. 空态：无 `requirements/` 目录 ⇒ 本行 NA；无 PRD 环（`origin=adopt` 未开户）⇒ 随既有门控态 NA。
5. 顺带定义 `source_requirement_ids` 的机器行格式（第一批只立概念）：`**source_requirement_ids**：<slug>#R-NN、<slug>、…`（顿号分隔，与 `affected_domains` 同风格）——契约增量见 §3。

#### 2.1.5 `requirement_pointer_text` 对齐权威改判（顺带改，:477-485）

改为（钉串**逐字取 `shared/single-source.md` §4 措辞**，防两处正文漂移；初评指出三处微偏——「真源」→「来源」、补「（转换稿）」括注、「登记重确认」→「登记冲突并重新确认」——已全部对齐；复评补充声明：连接标点「：→——」与句前缀省略属**压缩适配**而非语义漂移，钉子只钉「确认稿 = 已确认范围内目标行为的规范」与「登记冲突并重新确认」两个逐字子串）：

```text
> 需求正文唯一住址：`{requirement_root_rel}`（requirement.md 确认稿 + 来源材料（`work/` 或落点根报告）；RFC-20261122-03，本卡不复制正文）。
> 本卡领取条目见本卡 `requirement-items.md` 领取引用表（来源 = `<落点路径>#<落点ID>`）。
> 权威源排序 = 需求原文（转换稿） > 需求 PRD（确认稿） > 任务 PRD > 设计文档 > 代码惯例；原文 = 证据与逐字转录来源；确认稿 = 已确认范围内目标行为的规范（未变化行为以当前域产品事实为准，变化行为以已确认需求 delta 为准）；确认稿与原文冲突时不得静默二选一——登记冲突并重新确认，只有纯转录错误可直接回原文裁决（RFC-20261128-01）。
```

钉子同步：`tests/test_atlas_workflow.py:2063` 断言改为钉「确认稿 = 已确认范围内目标行为的规范」与「登记冲突并重新确认」子串（旧断言 `需求原文 > 需求 PRD > 任务 PRD` 因括注插入失效，同批改）。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：这批 WARN 的字段值没有任何机器消费——只是提示；第三批写回门上线后，收口门会用更硬的判据重查同一批字段，plan/verify WARN 将沦为重复噪声，且扩键集让 workflow 层成为元数据的半权威面，三份解析器裂痕反而被合法化。它否决的备选：等第三批一起做（违背生效矩阵「下次 plan 时 WARN」的契约承诺，且第二批只读红线下没有更晚的合理触发面）；在 verify 里做结构校验（越坑三，第三批职责）。
* **对约束**：状态门控保证 WARN 只在「该补而未补」的状态点火，候选/已收口/归档/直填/缺陷键缺全部静默；退役判据显式化——第三批收口门吃掉同判据之日，本批 plan/verify 字段 WARN 按减法纪律退役（`atlas-ablate` 目标函数），契约住址 = `shared/gates.md` 需求落点 WARN 族台账行退役注记（§3），第三批落地提案须同步修订 §12.6 存量行。
* **证伪条件**：`discriminating_check{command, expected_if_false}`——在含 ≥1 条 `已确认` 态无 `affected_domains` 落点的夹具上两段式观测（防管道吞掉 plan 退出码）：

```bash
out=$(python3 scripts/atlas_workflow.py plan --unit X --requirement <落点> 2>&1); rc=$?
echo "$out" | grep -c "WARN（需求落点）"   # 预期 ≥1
echo "$rc"                                # 预期 0（WARN 不拦停）
```

若计数为 0（字段 WARN 未点火）或 rc ≠ 0（WARN 拦停了），判本方案错。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **兼容性**：扩键集是超集，旧落点（只有类型/状态/关联需求）解析行为零变化；直填模式零接触。存量采纳仓拉版后 plan/verify 新增 WARN 仅在已确认/已拆且缺字段时出现——正是生效矩阵承诺的提示，非意外噪声。
* **耗时**：plan 落点模式多一次活跃 requirements 全扫（索引刷新）；采纳仓需求量级 ≤ 百，扫描为元数据首部正则，毫秒级。
* **刷新义务**：不涉及 `atlas init`；采纳仓 `install.sh --update` 装配副本后即咬合。
* **长期维护成本**：新增机器面 = 一个键集超集 + 一组状态门控 WARN + 一个标记对幂等段。寿命终点显式：第三批写回门上线后重估 plan/verify 字段 WARN 退役（住址 = gates.md WARN 族台账行，见 §3）；索引为派生导航视图，滞后已声明，无人工保鲜义务。
* **并行会话卫生**：`_support/workflow_plan.py` / `scripts/atlas_workflow.py` / `tests/test_atlas_workflow.py` 当前是并行窗口在飞文件——落地批若原窗口未收口，走 worktree 隔离落刀（先例 RFC-20261122-04）。

---

## 3. 改动面清单 (Affected Surface)

> 本节为落地批清单；本提案当前仅设计稿，不授权实现。

- [ ] **代码逻辑**：`_support/workflow_plan.py`——`read_requirement_fields` 扩键集（+`fact_snapshot` 键存在捕获）；新函数 `requirement_change_package_findings`（2.1.1 门控总则 + 字段/值面全表；**只挂 plan/verify，严禁接进 finish 收口门**）；`requirement_pointer_text` 改串；新函数 `write_requirements_index`（标记对三态 + symlink 设防 + 原子写）。`scripts/atlas_workflow.py`——cmd_plan 调 WARN 函数 + JSON/人读摘要 + 索引刷新；cmd_verify 本卡落点 WARN + `--json` 成功路径行；cmd_finish 打印待写回计划。`_support/workflow_finish.py`——`requirement_closeout` 返回值扩 `change_package`/`writeback_plan`（纯报告字段，判定输入零变化）。
- [ ] **校验器**：`validators/validate_prd.py`——新独立行「需求变更包追溯」（2.1.4，全 WARN、不并入参数 4 聚合、复用 `read_requirement_fields`）。
- [ ] **契约增量**：`rings/prd/reference.md` §12.6 补 `affected_domains` 机器行格式一行（顿号分隔单行；多行书写机器只读首行余文——坑三容忍的契约化）+ §12.8 补 `source_requirement_ids` 机器行格式一行注记；`shared/gates.md` 需求落点 WARN 族台账行（:64）扩表（新判据列）+「不查什么」列补「`_index.md` 漂移（派生导航，不作判据）」+ WARN 退役终点注记（D79 ⑤ 三处同批回写先例）。
- [ ] **测试防线**（含负断言与直填豁免钉）：`tests/test_atlas_workflow.py`——键集超集兼容 / plan-verify 状态门控全表（候选/已收口/归档回落零 WARN；状态行缺失与非法状态零 WARN）/ 缺陷豁免仅键缺两条 + 组合钉两支（缺陷+是+快照键缺；缺陷+是+键在段内无 `__global__`）/ 直填逐字节不变 + attempts 零新增 / JSON 形态钉（直填键恒缺、归档 `archived:true`、值空⇒`[]`）/ verify 成功路径 JSON 行 / 索引三态 + symlink + 计数≠1 + 原子性 / finish `requirement_closeout` 逐键相等负断言 / 关联需求基线状态解析回归（`bug_backflow.py:119`）/ relation findings 输出逐字节回归 / 指针串钉子同步 / M 系列变异钉（候选态零 WARN、已收口零 WARN、缺陷豁免三支）；validate_prd 对应测试——引用不存在 slug / 未知域 slug / 行缺省零输出 / 无 requirements 空态 NA / adopt 未开户 NA / 本行零 FAIL + 不并入参数 4 聚合断言。
- [ ] **文档与登记**：`CHANGELOG.md` [Unreleased] 行（`735d965` 先例）；`docs/map/cli.md` workflow 行同步（verify WARN 族/JSON 面描述）；`proposals/README.md` RFC 索引补本子案行——该文件正被并行窗口修改，落地批先确认收口再登记。
- [ ] **留出验证（§4.5）**：本批改校验器判据，落地批按模板跑触发面核对（`git diff --name-only` × `closeout_derive.py` 路径族表，附原始输出）。
- [ ] **版本装配**：装配面动了 `_support/`（装配集成员）⇒ 发版前 installer golden 干净 worktree 重录（防烤入并行 WIP，先例 RFC-20261122-04）。

---

## 4. 验证与测试结果 (Verification)

本提案为设计稿，未修改运行时代码。落地批至少覆盖：

1. 键集超集：旧式落点（五键）解析结果与改动前逐键相等；新键重复行取首现。
2. plan 状态门控全表：已确认缺 `affected_domains` ⇒ WARN；缺 `fact_snapshot` ⇒ WARN；候选/已收口 ⇒ 零 WARN；**归档回落 + 已拆 ⇒ 零 WARN**；状态行缺失与非法状态 ⇒ 零 WARN；缺陷类型 ⇒ 两条键缺豁免；rc 恒 0；attempts 零新增。
3. verify：已拆缺字段 ⇒ WARN（本卡落点作用域）；已确认/候选 ⇒ 零 WARN；退出码与记账不变；`--json` 成功路径行形态钉。
4. 值面一致性六支：`affects_global_fact` 非法值 / =是 且快照键缺 ⇒ WARN / =是 且键在但段内无 `__global__` ⇒ WARN / `slice_disposition` 非法值与缺父 / `parent_requirement` 格式非法 / **缺陷 + 是 +（键缺 ∨ 段内无 `__global__`）两支 ⇒ WARN（豁免不吞值面）**。
5. 直填豁免：普通文本/文件引用 ⇒ 输出与改动前逐字节一致（负断言）。
6. JSON 摘要：plan `requirement` 对象键齐全（直填键恒缺、归档 `archived:true`、值空⇒`[]`、缺省⇒null）。
7. 索引：plan 后标记对段含该需求；重跑幂等（二次运行 diff 为空）；无标记对存量 ⇒ 追加末尾且手工内容保留；计数≠1/顺序倒置 ⇒ WARN 跳过；`_index.md` symlink ⇒ WARN 跳过；只读目录 ⇒ WARN 不阻断；缺失单元格「—」；`__global__` 不成域节。
8. validate_prd：引用不存在 slug ⇒ WARN；未知域 slug ⇒ WARN；行缺省 ⇒ 零输出；无 requirements 空态 ⇒ NA；adopt 未开户 ⇒ NA；本行零 FAIL 断言 + 独立行不并入参数 4 聚合。
9. finish：待写回计划只打印（键级 fact_snapshot，无逐域登记列）；`requirement_closeout` 存量已拆逐键相等负断言；断言 `product/prd/**` 零改动（负断言）。
10. 回归两条：关联需求基线状态解析（`bug_backflow.py:119`）、relation findings 输出逐字节。
11. 指针串：新文案钉子绿。

```bash
pytest tests/test_atlas_workflow.py
pytest tests/
python3 scripts/atlas_check.py --fast
git diff --check
```

### 4.5 留出验证

本提案当前仅设计稿，留出验证不适用；进入实现时按 §3 落地批清单重跑触发面核对（改校验器/判据 ⇒ DR4 段级锚路径族检查，附两条命令原始输出）。

---

## 5. 评审关注点

1. 修订稿 2.1.1 门控总则（同面同门控、归档优先于状态、状态非法零 WARN、已拆=有意加严）是否仍有实现者会复错的歧义。
2. `__global__` 有界段落终止三选一（键闭集行 / ATX 标题 / EOF 最先者）是否确定。
3. 索引写入面（新建/追加/计数判据/symlink/原子写）与滞后声明是否闭环。
4. finish `writeback_plan` 键级定形与消费者边界是否堵住「纯报告变第三批契约」通道。
5. `requirement_pointer_text` 与 `shared/single-source.md` §4 是否逐字一致。
6. validate_prd 零 FAIL 红线（独立行 + 不并入参数 4 聚合 + 两条消费通道）是否守得住。
7. 三批边界：本批是否有任何半套写回/结构校验越界进第三批领地。

---

## 6. 评审记录

- 2026-11-29 并行双评（Review A / Review B，互不可见、只读），初稿冻结输入 SHA-256 与全部 Findings 处置：见 `proposals/REVIEW-20261128-01-batch2-machine-metadata-readonly.md`。
- 两份初评结论均为 PASS WITH FINDINGS（A：1 P1 + 8 P2 + 6 P3 = 15 条；B：8 P2 + 9 P3 = 17 条，无 P1）；全部 findings 已按四分法处置进修订稿，无否决方向性设计（初稿合并时 B-F11 一度漏记，台账 G25 已补行）。
- 修订稿哈希与聚焦复评结论见该评审台账，本文不重复维护易漂移的哈希值。
