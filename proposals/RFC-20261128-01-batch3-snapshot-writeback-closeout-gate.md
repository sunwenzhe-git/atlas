# 提案标题：需求变更包第三批——事实快照登记、按域写回引擎与收口门（机器代写回）

> 提案编号：`RFC-20261128-01-B3`（子案，挂父提案 `RFC-20261128-01-requirement-as-change-package.md` §3 第三批）  
> 提案作者：@sunwenzhe  
> 关联状态：终稿（初稿双评 FAIL 全采纳修补；聚焦复评 A/B 均 PASS WITH FINDINGS，复评发现 NF1–NF6/NB1/NF-A–NF-E 全部落终稿，处置见 REVIEW 台账；待维护者拍板）  
> 影响范围：新模块 (_support/fact_writeback.py + _support/prd_tables.py) | 收口门 (_support/workflow_finish.py) | 脚本工具 (scripts) | 治理链授权 (scripts/atlas_continue.py 等) | 契约 (rings/shared)  
> 硬边界（父提案已定，本批不可越）：本批是**首个对域产品事实（`product/prd/<slug>-prd.md`）的机器写面**——写回只走 delta 闭集；仍不做：缺陷自动回写（保持 conditional 提示）、机器切片提案、自动补偿 delta（撤销 = 新建补偿型需求变更，人工）、跨文件物理单事务、预览缓存、**`__global__` 全局写回（本批诚实降范围，见 D6 ④/§4 场景 8，复评 B NF-C 校准指针）**。

---

## 0. 大白话（以前 → 以后，治什么病，谁感觉到变化）

* **以前**：需求收口后，「把 FN/规则/AC/文案改回域级 PRD」是**人工回写**——人对照 delta 手改表格行、手 bump 版本、手写变更记录，改漏改错没人咬；`**状态**：已收口` 也是人手推，可能需求没写完就标了已收口。
* **以后**：需求确认时跑一条命令登记事实快照；收口（finish）时机器自动做四件事——**重算快照发现漂移并逐行裁决（每条 delta 的「变更前」与现行行逐字相等才算可证明非重叠，全匹配直接应用 / 任一失配出冲突摘要拦下）→ 按 delta 逐行改域级文件（改行 + bump 版本 + 写变更记录 + 记来源 + 同步追溯总表计数）→ 全部域成功才把落点状态行推进为已收口 → 输出逐域写回报告**。部分域失败就停在已拆，重跑 finish 只补没成功的域。
* **治什么病**：§12.8 契约写了「全部受影响事实面成功后才置 `已收口`」，但机器面为零——「半更新假收口」「人工回写漂移」「多域改一半不知道改到哪」三类病没有承载。本批机器车道治「走机器车道的需求」的假收口；**人工手推状态行仍无机器察觉，本批补一条软校验 WARN（D6 ⑦），假收口病治一大半，剩余面如实声明**。
* **谁感觉到变化**：需求作者（一条命令代替手算 sha256）；收口人（finish 从「提醒人工回写」变「机器写回+报告」，冲突时拿到逐 ID 冲突摘要）；维护者（`_index.md` 索引在收口时刻自动保鲜；治理链（GDR P2）新增授权工具，写回不被判「未授权树变更」）。
* **没变的**：直填模式、缺陷回写（保持 conditional 人工）、存量落点零阻断（宽车道——元数据不齐走现有人工提示，机器写回是「元数据齐全时的加宽车道」不是强制门，**本批不新增任何硬门**）、`__global__` 全局事实（本批只登记快照+解析校验，写回保持人工）。

---

## 1. 现象与取证 (The Problem & Evidence)

> 行号口径 = origin/main 收口树 `1670001`（B2 已 rebase 收口入库、tmp 分支已清理；复评 B-2 NF-C 同批校准，核验锚全部在该树命中）；后续 main 前进可能漂移 ± 数行，落地时按当时收口树复核。

1. **收口回写零机器承载**：`_support/workflow_finish.py:729` `requirement_closeout` 只产出提示（`product_fact_writeback: required/conditional/pending`），`scripts/atlas_workflow.py:756-768` 只打印「回写提醒：①条目按域沉淀回产品事实…②落点状态行推进为已收口」——全部人工。
2. **「半更新假收口」无门**：契约 §12.8「全部受影响事实面应用成功后才置 `已收口`」无机器判定；状态行是人手推的，推早了没人拦；且人工提前手推 `已收口` 同样无机器察觉（本批以 D6 ⑦ 软校验补可见性）。
3. **fact_snapshot 无法人工维护**：§12.6 要求已确认态登记 {事实路径, commit, 内容 sha256}——sha256 人工算不现实，全仓无写面（B2 复核：`fact_snapshot` 仅键存在语义）。
4. **delta 正文节零解析**：「按域变更 delta」节（`rings/prd/reference.md:569` 五列表列契约）无解析器。
5. **写回目标的表结构已定**：域级 §二功能清单 / §四规则表（规则 ID｜规则内容｜所属功能｜…，`validate_prd.py:810` 第 3 列判据）/ §五 AC 表（`AC ID | 回指规则`，:763）/ 文案规范表（场景｜文案，六类场景）——机器行编辑有确定锚；但这些锚目前内联在 `validators/validate_prd.py`，`_support/` 按 `tests/test_shared_kernel.py:256` 棘轮**不得加载 validators**（见 D3 ⑥ 表锚单源化）。
6. **版本口径联动机**：`validate_prd.py:525-556`「版本口径一致」判据 = frontmatter `version` ⇔ 变更记录最新行 ⇔ 表内 semver 字面量，**WARN 档**（首版）——机器写回不同步 bump 版本会咬 WARN（不影响退出码但制造噪声）；另有 **FAIL 档联动**：`参数4 追溯总表计数`（:896-905，`product/prd/README.md` 表记数 ≠ 域文件实际 FN/R/AC 数 ⇒ FAIL）与「不可验清单已到期」（到期版本 ≤ frontmatter version ⇒ FAIL，version bump 可把绿行推到期）——写回引擎必须四联动 + 到期预检，否则机器车道自我否决。
7. **GDR P2 治理链授权面**：Guarded Continuation P2 已把 finish 纳入 Pi 治理链——`_support/guarded_continuation.py:809-846`（B2 树）`authorized_write_set` 按 committed tools 推导允许路径，树差集外路径 ⇒ `unauthorized_tree_change` 失败。写回要写 `product/prd/**`、`requirement.md`（状态行/快照块）、attempt 台账——全部不在现授权集；治理面必须同批扩展（D8），否则写回在治理链下全灭。
8. **B2 铺好的地基**（worktree `/Users/sunwenzhe/Desktop/atlas-b2-landing` 分支 `tmp/rfc-20261128-01-b2` 已核对）：`REQUIREMENT_FIELD_KEYS` 11 键、`_parse_domain_list`（顿号单行）、`requirement_closeout.change_package/writeback_plan`（消费者边界=「第三批以 closeout 门重算为准」）、`write_requirements_index`（滞后声明）、`**source_requirement_ids**` 机器行格式（B2 契约增量）与 `validate_prd` 追溯行（写回后必须过这道）。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

新模块 `_support/fact_writeback.py`（解析 → 对账 → 行编辑 → attempt 状态机）+ `_support/prd_tables.py`（表锚单源，见 D3 ⑥），`scripts/atlas_workflow.py` 两条命令 + finish 门上移，治理链授权注册。以下 D1–D8 为修订后定案（初稿 D1–D7 经双评 P1 修补重写，变更记录见 REVIEW 台账）。

#### D1 快照登记：独立命令，登记前置「工作树已提交」校验

`atlas workflow fact-snapshot --requirement <落点>`（显式人工触发；**须加入 mutating/WriteLock 集合**，`scripts/atlas_workflow.py` 现有 mutating 子命令注册处）：
* **写入面口径**：只写/刷新 `requirement.md` 的 `**fact_snapshot**` 多行块；块外内容逐字节不变，状态行零触碰。全仓对 requirement.md 的机器写入共两处显式入口——本命令与 D4 rebase 的块刷新（收口门内对 requirement.md 的唯一写 = 状态行，见 D6 ④）。
* **插入/刷新两态**（初稿只定义了刷新，评审补）：新建态插入点 = 首部元数据区最后一个 `REQUIREMENT_FIELD_KEYS` 键行之后；无任何键行则插到首个 ATX 标题前。刷新态 = 自 `**fact_snapshot**：` 键行起至下一键行/首个 ATX 标题/EOF 最先者。**边界行号在原文上定位执行替换**（判定用 strip_fences 文本找边界，替换按原文行号映射，围栏内容行不参与且不错位）。
* **状态门**：`候选` 拒绝；`已确认` 刷新自由（确认后人工复核属正常修订流）；`已拆` 态刷新仅限 `--force` 显式旗标且输出漂移 diff——防「重跑静默再基线化，漂移门失效」（评审 F10）。
* **登记前置校验**：每域 `git show <HEAD>:<事实路径>` 的内容 sha256 必须 == 工作树当前内容 sha256，不等 ⇒ **拒绝登记**并提示先提交（治评审 F6 的脏树登记：保证「commit 可回溯」与「哈希所指内容」同一，D3 漂移判定的对照物才成立）。
* **不存在域文件**（affected 域尚无 `<slug>-prd.md`）⇒ 指名该域拒绝登记该行并提示「先建域文件或从 affected_domains 移除」（复评 A NF6）；部分成功后已拆态 `--force` 重基线化 ⇒ 报告显式提示「attempt 幂等键将失配，旧 attempt 作废」。
* 内容 = 每受影响域一行：`<slug>：事实路径 @ <HEAD 短 SHA> sha256:<内容哈希>`；`affects_global_fact=是` 时追加 `__global__` 行（目标 = `prd/prd.md`）。**元数据三元组，不存内容副本**——登记前置校验保证 git 可回溯；后续漂移由 D4 逐行 before 匹配拦（安全方向）。

#### D2 delta 解析器（fail-closed）+ 单元格粒度钉死

`_support/fact_writeback.py::parse_domain_deltas(requirement.md)`：
* 节锚 = 标题匹配 `^#{1,6}\s+.*按域变更.*delta` 的节（至下一个同级或更高级标题）；节内每域小节标题 = `^#{2,6}\s+域：(?P<slug>[a-z0-9][a-z0-9-]+|__global__)$`（**含 `__global__` 特例**，评审 F7）；紧随小节的第一张表 = delta 表，表头须含 `操作`、`目标类型`、`目标 ID` 三列；声明「缺 before/after 列 = 零 delta」时**该表必须无数据行**，有行 ⇒ fail-closed（评审 B-F14②）；**小节内后续表含数据行 ⇒ 整体 fail-closed**（复评 B-2 NF-D：仅首表定义为 delta 表，同小节拆两张表时后续表会被静默忽略丢 delta，而域已入三方闭包集合——防部分写回仍推已收口）。
* 闭集校验：操作 ∈ {add, modify, retire}；目标类型 ∈ {FN, RULE, AC, COPY}；**COPY 目标 ID = 复合锚 `<FN-ID>#<场景名>`**（如 `FN-MIXING-001#空状态`）——文案规范表住在每个功能的六件套第 5 项（`templates/prd/domain.md:84-93`），场景名每功能重复，裸场景名在多功能域必然歧义（评审 F1/F5 双 P1）；行定位限定在该功能的文案规范表内；契约 §12.6 delta 段补一行格式注记。
* **单元格粒度钉死**（评审 B-F2）：`变更前`/`变更后` = **目标行整行内容**，单元格以 ` | ` 原样拼接、单元格内竖线转义 `\|`——modify = 整行替换（不做列选择），before 比对天然整行。正例：`| modify | AC | AC-HOME-001 | AC-HOME-001 \| 属于 FN-HOME-001 \| 回指 R-HOME-002 \| … | AC-HOME-001 \| 属于 FN-HOME-001 \| 回指 R-HOME-009 \| … |`；反例（裸竖线不转义）⇒ fail-closed。
* **三方一致性闭包**（评审 A-F10）：`delta 域集合 == affected_domains ∪ ({__global__} if affects_global_fact=是 else ∅) == 快照域键集合`——任一不等 ⇒ 预检不齐全（走 D6 ① 人工提示，不 fail-closed 阻断）。
* **批内重复目标 fail-closed**（复评 A NF1）：单域 delta 表内 (目标类型, 目标 ID) 重复 ⇒ 整体失败——否则 modify+modify 对账双双匹配同一现行行、顺序应用 last-write-wins，前一条 delta 静默丢失且状态推进已收口。
* 解析器**只校验形态**（闭集/文法/表头/转义），不做目标存在性判断（那是 D3 行定位的事）；任一形态违例 ⇒ 解析整体失败，错误逐条透出。

#### D3 写回引擎：行编辑 + 四联动 + 单文件原子 + 依赖闭包预检

`apply_domain_deltas(root, req_root, deltas, attempt)`，逐域（**域文件不存在 ⇒ `skipped_reason: domain_file_missing` 走人工**——建域文件含六件套属 apply 环语义，本批不碰，评审 A-F15）：
1. **表锚单源化**：新增 `_support/prd_tables.py`——FN→§二功能清单表、RULE→§四规则表（规则 ID 列，第 3 列约束同源）、AC→§五 AC 表（AC ID 列）、COPY→该功能文案规范表（场景列）、§七 变更记录 5 列表头、README 追溯总表计数行——判据从 `validate_prd.py` 内联锚**提炼为 `_support/` 侧单源**（棘轮允许 `_support` 不加载 `validators`、`validators` 可加载 `_support`）；**validate_prd 侧本批不迁移**（避免动门具触发 DR4/留出链），现有内联锚记为待迁移债，漂移防线 = **同口径一致性钉**（每锚一条 fixture 双跑比对钉进测试，评审 A-F13）。行定位按目标 ID 列匹配，不依赖列序号。
2. **比对基面**（评审 A-F14）：before/after 与现行行的比对基面 = **解析后单元格序列**（按 `|` 切列、strip、去 `\|` 转义），不做原文逐字节比对（单元格内空白差异不制造假冲突）；`add` 的 after 行 pre-check：解析后列数 == 目标表头列数，不等 ⇒ fail-closed。
3. **行操作**：`add` = after 行追加表尾（before 须空）；`modify` = before 单元格序列与现行行相等 ⇒ 整行替换为 after，不等 ⇒ 该域 `conflict`（见 D4）；`retire` = **先依赖闭包预检**（判定基面 = **内存成文后的候选文档**——覆盖 modify 解除依赖的合法组合，比「现行 − 批内已 retire」更严准，复评 A NF2 + 复评 B 修订）——预检后仍存在该 AC 在结构类/不可验清单内、该规则仍被 AC 回指、该 FN 仍被规则服务 ⇒ 硬失败出可执行冲突信息「需同批提供依赖行的 retire delta」（评审 A-F2b/B-F4：**域内 dangling 引用 = fail-closed**，不是写后回滚）；预检过 ⇒ 物理删行 + **窄例外**：retire 的 AC 顺带从结构类/不可验清单删行（唯一允许的非四类目标行编辑，显式写进契约）；**跨环清理义务**（E2E 挂靠等）不机器清理 ⇒ 写回报告列清单，由对应环既有门咬红。
4. **四联动**（评审 B-F3/A-F2：初稿三联动漏 README 计数，写后校验必红 ⇒ 机器车道空转）：任何行操作成功的域同批完成——① frontmatter `version` patch+1（**应用前预检 bump 后是否触发「不可验清单已到期」FAIL**，命中 ⇒ 域记 `conflict` 出人工，AC 确实到期该人处理，评审 A-F12）；② §七 变更记录追加 5 列行（版本=新版本/日期=当日/变更内容及原因=`<slug> 按域应用`〔不带 RFC- 前缀，评审 A-F21〕/影响=目标 ID 清单/结论与后续=已收口）；③ `**source_requirement_ids**` 幂等追加（顿号去重；**行不存在时创建**：插入点 = frontmatter 之后，评审 B-F14⑥）；④ **README 追溯总表计数行同步**（该域 FN/R/AC 三数确定性改写；行缺失 ⇒ 域记 failed 指名）。全局文件联动（§十一 4 列行 + version）随 `__global__` 写回降范围一并延后。
5. **原子性与「无回滚」设计**（评审 A §4）：**先内存成文 → 写后校验（见 6）→ 校验过才 tmp + `os.replace` 落盘**——校验红则不落盘，无「写后回滚」需求；落盘粒度 = 单域文件。
6. **写后校验 = 差分归因**（评审 A-F6：CLI 无单域模式，全量跑会毒化）：应用前先跑一次 `validate_prd`（subprocess，`_support` 不 import validators——棘轮）取**基线 FAIL 集合**，内存成文后再跑一次——**候选树物化**：`git checkout-index --all --prefix=<tmp>/` 物化临时树（先例 `workflow_finish.py:836` `_refresh_staged_topology`）+ 内存成文覆盖候选文件 + `--root` 指 tmp（`validate_prd.py:1119` 已支持）；仅「**新增且可归因到被写文件**」的 FAIL 记该域 failed（不落盘）；**WARN 容忍不计红**（版本口径一致是 WARN，after 带外部 semver 字面量不假失败）。评审 A-F13 张力如实声明：prd_tables 是新单源、validate_prd 内联锚是待迁移债（同口径钉防漂移），不是第二份实现。

#### D4 漂移检测与冲突裁决：逐行 before 匹配（重写，评审 A-F1/B-F6）

收口门内逐域重算内容 sha256 对比快照：
* **相等** ⇒ 直接应用（attempt 记 `applied`）。
* **不等** ⇒ **逐 delta 行可证明非重叠判定**（零新增存储，替换初稿不可实现的 ID 集合公式）：每条 delta 的「变更前」单元格序列与当前文件中对应目标行**逐行匹配**——`modify/retire` 的 before 匹配现行行、`add` 的目标 ID 现不存在；**全部 delta 行匹配 ⇒ 可证明非重叠**（本 delta 与漂移改动不重叠）：自动 rebase——新 `application_attempt_id`、快照块原地刷新（新 sha256）、旧 attempt 记 `superseded`（不得复用）、应用；**任一行失配 ⇒ 该域 `conflict`**：冲突摘要逐 ID 列「delta 期望 before vs 现行行内容」⇒ FAIL 保持 `已拆`，要求人工 rebase 或重新确认（§12.8 第 3 条）。语义冲突（内容级）机器不判，归冲突摘要人审。未提交态丢失 ⇒ before 失配 ⇒ conflict 拦下（安全方向成立）。

#### D5 attempt 状态机：按需求寻址 + 生命周期钉死

* **台账落点 = 需求落点根 `requirements/<slug>/apply-attempts.jsonl`**（评审 A-F3/B-F9：初稿放 `.atlas/tasks/<unit>/` 三重错——`.atlas/tasks/` 是 git 入库面非 runs/ 豁免面；写回时刻卡已归档，写卡目录会重建已归档 ID；多卡共落点时按卡寻址 attempt 分散失配）。append-only 单文件、按需求寻址、入库即审计链（与落点根 `record.json`「落点根机器台账唯一」先例同位）；**契约增量登记此文件名**（落点根嵌套门只封 record.json，新文件名须显式合法化，评审 B 核对结论）。
* 行 = `{attempt_id, started_at, superseded_by?, domains: {slug: {status: applied|failed|conflict|pending|skipped, skipped_reason?, written_sha256?, fact_hash, delta_hash, written_files[]}}}`——**skipped 为一等状态**（复评 B-2 NF-A：global_writeback_manual/domain_file_missing 两类域级跳过此前无状态可记，收口推进与 ⑦ WARN 豁免均以此为判据），skipped 必带 skipped_reason；written_sha256 = 该域写入后内容哈希（复评 B-2 NF-E）。
* **幂等键** = `attempt_id + requirement + domain + target_fact_hash + delta_hash`（父 §2.4 原文）；**查表序 = 台账先行**（复评 A NF3）：重跑先查台账 `attempt_id+domain+delta_hash`，命中时**先比当前内容哈希 == attempt 行 `written_sha256`**，相等才零写跳过，不等 ⇒ 该域记 `conflict`（复评 B-2 NF-E：重试窗口内人工手改已 applied 域文件再 `git add`，不可静默放行并推已收口）；`target_fact_hash` 取**应用基面哈希**（快照块登记值）而非当前内容哈希——否则 applied 域重跑永不命中 ⇒ 假 conflict ⇒ 重试载体失效。**attempt_id 生命周期钉死**（评审 B-F12）：首次收口 mint；**无 rebase 的重试复用当前 attempt_id**（幂等键命中，applied 域零写）；仅 D4 rebase 生成新 id 并 superseded 旧 id；all-applied 后 attempt 封闭。
* **重试载体**（评审 A-F3/B-F5：finish_task 对已归档卡早退、closeout 不在早退路径）：**收口门上移 `cmd_finish`**——finish_task 返回后、主路径与 already 早退路径**都**过门（幂等，applied 域零写）；不新增独立子命令（重试 = 重跑 finish）。

#### D6 收口门：宽车道 + 六步门序（元数据齐全走机器，不齐全走现有人工提示，不新增硬门）

`scripts/atlas_workflow.py cmd_finish` 在 finish_task 返回后过门（适用面 = `writeback == "required"` 且 `kind ∈ {初始需求, 需求变更}` 且解析到活跃落点；**缺陷 conditional 不自动写回**，提示逐字不变）：
1. **预检**：变更包完整性（affected_domains/fact_snapshot 键齐、三方闭包、值面闭集，复用 B2 判据函数）——不齐 ⇒ `skipped_reason: change_package_incomplete`，B2 现状人工回写提示原样输出，机器写回跳过；delta 节在但形态坏 ⇒ `skipped_reason: delta_parse_failed` 且逐条透出解析错误（两态分开，评审 A-F9——抄错表头的修法是修 delta 不是人工回写）。
2. **父子切片门**（评审 B-F8）：扫描 `parent_requirement` 反指，存在未收口（且未合法取消/替代）子需求 ⇒ `skipped_reason: children_pending`——机器不亲手违反 §12.9.3。
3. **归档落点跳过**：resolve 后实体位于 `requirements/archive/` ⇒ 零动作（B2 归档回落零 WARN 同律，评审 B-F14⑤）。
4. **按域应用**（D3/D4）：逐域 applied/failed/conflict/skipped；**写回成功后对全部 written_files 执行 `git add`**（评审 B-F11：未暂存改动会让下一次 finish 撞结构新鲜度门的脏路径 FAIL——暂存面不入脏判据，与 verify 暂存 exact 产物纪律同构；报告明示「待提交清单」）。
5. **重试与审查新鲜度门共存（复评 B NB1，落地硬前提）**：写回 `git add` 会把写回文件带进暂存面，重跑 finish 时 `_scope_matches`（`workflow_finish.py:126-194`）将检出 `extra_other` 判 `scope_stale` 硬红 ⇒ FinishError ⇒ 写回门执行不到——标准流程下重试载体必然失效（真实 v4 审查带 review_scope 锚，既有幂等测试用无锚假报告测不出此洞）。**修法定案：重试路径把当前 attempt 台账的 `written_files` 并进 `_scope_matches` 的 `allowed_extra`（与 `bug_artifacts` 同构先例），写回门照常执行幂等补域**；不采用「收口前短路新鲜度门」方案（弱化既有门语义）；§4 场景 6 升级为带 review_scope v4 报告夹具的真锚。
6. **收口推进**：**全部域 `applied`（无 skipped/failed/conflict）** ⇒ **机器单行推进状态行**——现值 ∈ {`已拆`, `已确认`} 时 `**状态**：…` → `**状态**：已收口`（幂等单行替换；现值其他 ⇒ 跳过记 finding，评审 A-F11；落点状态机人工权威不变——机器只推进不回退）。**存在 skipped 域（`global_writeback_manual`/`domain_file_missing`；门级 `children_pending` 天然不推进）⇒ 不推进，保持 `已拆`**，报告列人工义务清单（复评 B-2 NF-A：skipped 域的事实面机器未见证，机器不得代置已收口——与 §12.8「全部受影响事实面应用成功后才置已收口」对齐，堵「全局影响需求被机器永远卡死 vs 被宽松读法违规放行」两难）。
7. **报告与索引**：finish 报告（attempt_id/逐域结果/写入文件与行/退役清理义务/待提交清单）；`write_requirements_index` 刷新**仅在 ≥1 域 applied 时**（评审 B-F13：机器车道 skipped 时不刷，防存量每次 finish 重写索引；B2 生成器声明行文案「刷新只在 plan 落点模式触发」**同批改为「plan 落点模式与收口门应用成功后」**，`workflow_plan.py` 补进 §3）。
8. **人工假收口软校验**（评审 A-F16）：verify 侧新增 WARN——落点 `状态=已收口` ∧ 元数据齐全 ∧ attempt 台账无「**非 skipped 域全部 applied**」记录 ⇒ WARN「疑似人工假收口，机器未见证写回」；**豁免基（复评 B-2 NF-A）**：attempt 存在 ∧ 非 skipped 域全部 applied（skipped 域 = 已列人工义务清单的面）⇒ 不告警——防「存在 skipped 域的需求，人工补完全局回写后合法收口」被每次误报假收口；WARN 词表的 all-applied 统一读作「非 skipped 域全 applied」。不新增硬门。
* **B2 WARN 不退役维持**（初稿改判经双评确认）：宽车道方案下补字段 = 解锁机器车道的提示，持续有价值；`§12.6` 存量行不修订；gates.md B2 行退役注记改写为「第三批选择宽车道方案，WARN 不退役」（随批兑现）。
* `--force` 不绕收口门（force 语义 = 跳过人工审查，非跳过事实面；与 finish_task 现 :950-951 语义一致，复评 B-2 NF-C 行号校准）。

#### D7 目标态预览：只读命令，先对账后渲染

`atlas workflow preview --requirement <落点> [--out work/目标态预览.md]`：**先跑 D4 对账**——漂移 ⇒ 顶部显式警示（评审 A-F20，防静默展示误导）；渲染仅受影响表节的目标行投影（每受影响域一节 before→after），`__global__` 域（无表锚）渲染为原始 delta 行投影、无目标行定位（复评 B-2 NF-A），stdout 默认；`--out` 落盘到落点来源材料区，首行声明「目标态预览=派生投影，非真相源、不进 prd/」；**契约增量在 §12.1 落点结构登记该派生件**（评审 B-F14⑩，防 work/=「来源材料住址」语义被稀释）。不设门、无缓存。

#### D8 治理链授权面（评审 A-F7，初稿完全遗漏——落地硬前提）

Guarded Continuation P2 治理链扩展，三文件补进改动面：
* `_support/guarded_continuation.py`：注册新 committed tool（如 `atlas_workflow_fact_writeback`），**授权集动态推导** = 本次 affected domains 域文件 + requirement.md（状态行/快照块）+ 落点根 apply-attempts.jsonl + README 追溯总表——WAL INTENT 阶段与归档时序对齐；
* `scripts/atlas_continue.py`：新工具的树差集校验接线；
* `extensions/pi.ts`：codemode 子工具注册（与现有 `atlas_workflow_finish_{preflight,deferred,commit,archive}` 同族）。
非 Pi 治理链路径（直接 CLI finish）不受影响。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方**：机器改写 Markdown 表格行是高危写面——四联动跨 5 个文件面（域文件/README/落点/attempt），任何一环判据漂移都会写坏长期资产；且宽车道意味着真实采纳仓前期大多走人工提示，机器车道使用率低。它否决的备选：整文件结构化重写（AST 化再序列化——更重且逐字节漂移风险更大）；只做预览不做写回（契约 §12.8 时序永远无机器承载）；收口门升 FAIL（咬存量，硬边界）；**plan 时落新建标记以区分存量**（评审 B-F14⑪ 显式否决：坑一状态门控已覆盖同一目的，plan 标记是第二个机制做同一件事，且标记本身是新的机器写落点面）。
* **对约束**：行编辑锚定目标 ID 列匹配；modify before 单元格序列比对挡列序漂移（比对不上=conflict 不盲写）；**先内存成文→差分校验→过才落盘**（无写后回滚需求）；写后域文件必须过差分归因校验；四联动含 README 计数（初稿致命洞已补）。使用率低是事实但成本受控（两模块 ~600 行级）。
* **证伪条件**：`discriminating_check`——夹具含 modify delta 且域文件目标行存在，跑收口门：(a) 写回后目标行内容 ≠ delta.after（单元格序列比对）；(b) 写后差分校验出现「新增且归因本文件」的 FAIL；(c) 存在 conflict 域时状态行被推进；(d) add 后 README 追溯总表计数未同步（写后差分应红）——任一出现判本方案错。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **兼容性**：直填/缺陷/无落点卡/元数据不齐零接触（负断言，`skipped_reason` 除外）；`product/prd/**` 首次机器写入 ⇒ 采纳仓 `install.sh --update` 才咬合（不溯及已装副本）；治理链路径需 Pi 侧升级配合。
* **耗时**：写回 = 逐域读写 + 两次 validate_prd subprocess（全量毫秒级），秒级以内。
* **长期维护**：两新模块 ~600 行；attempt 台账随落点入库（审计链即 git 历史）；validate_prd 内联锚是登记在案的待迁移债（同口径钉防漂移，减法纪律的下一个对象）。
* **并行会话卫生**：落刀前置 = B2 分支已收口回 main（workflow_finish/atlas_workflow/test_atlas_workflow/gates/docs-map 均在飞）。

---

## 3. 改动面清单 (Affected Surface)

> 本节为落地批清单；提案当前仅设计稿，不授权实现。**落刀前置 = B2 分支已收口回 main。**

- [ ] **新模块**：`_support/fact_writeback.py`（D2 解析 / D3 应用与四联动 / D4 对账 / D5 attempt 状态机 / 冲突摘要渲染 / 差分校验编排）；`_support/prd_tables.py`（表锚单源：§二/§四/§五/文案表/§七 5 列/README 计数行定位 + 同口径一致性钉夹具）。
- [ ] **收口门**：`scripts/atlas_workflow.py`——**门上移 cmd_finish**（主路径与 already 早退路径都过门，D5 重试载体）；`_support/workflow_finish.py` `_scope_matches` **allowed_extra 扩展**（重试路径并入 attempt 台账 `written_files`，与 bug_artifacts 同构——NB1 修复）+ `fact-snapshot` / `preview` 子命令 + `fact-snapshot` 加进 mutating/WriteLock 集合 + finish 写回报告输出；`_support/workflow_finish.py`——closeout 路径供门消费（closeout 计算扩展至 already 路径）。
- [ ] **治理链**：`_support/guarded_continuation.py`（committed tool 注册 + 动态授权集）+ `scripts/atlas_continue.py`（树差集接线）+ `extensions/pi.ts`（codemode 子工具注册）。
- [ ] **软校验**：`_support/workflow_verify.py` 或 findings 面——人工假收口 WARN（D6 ⑦）。
- [ ] **索引声明**：`_support/workflow_plan.py`——`write_requirements_index` 声明文案改「plan 落点模式与收口门应用成功后触发」，**docstring 与生成产物 `_index.md` 头部两处同改**（:428/:477，复评 B nit）；`bin/atlas.js:38` help 行 workflow 子命令清单同批加 fact-snapshot/preview（复评 B nit）。
- [ ] **契约增量**：`rings/prd/reference.md` §12.8 机器面改判（宽车道语义/状态行机器推进与两处显式快照写入口/retire 物理删行+依赖闭包+清单窄例外/COPY 复合锚 `<FN-ID>#<场景>`/before-after 整行转义粒度/apply-attempts.jsonl 落点根合法化/`__global__` 写回降范围声明）+ §12.1 落点结构登记 `work/目标态预览.md` 派生件 + §12.6 delta 段 COPY 复合锚注记 + gates.md 新增收口门行（判据/不查什么/触发/测试防线 + M271+ 钉）+ B2 行退役注记改写（WARN 不退役）+ CHANGELOG [Unreleased]。
- [ ] **测试防线**：新 `tests/test_fact_writeback.py`（解析 fail-closed 全表含转义正反例/闭包三方/三操作行编辑/四联动含 README 计数/依赖闭包预检/漂移与逐行匹配/attempt 生命周期/差分校验/预览/治理链授权——**新增测试文件 ⇒ 计数棘轮链四处同步已知**）+ `test_atlas_workflow.py` 收口门族（门上移两路径/部分失败重试幂等/直填与缺陷与元数据不齐零接触负断言/状态行推进与不回退/人工假收口 WARN/git add 卫生）+ M271+ 钉。
- [ ] **文档**：`docs/map/cli.md` workflow 行（子命令清单加 fact-snapshot/preview、收口门描述）。
- [ ] **版本装配**：`_support/` 动装配集 ⇒ golden 重录（对已提交树，worktree 纪律同 B2）；采纳仓咬合点 = `install.sh --update` + Pi 侧升级。

---

## 4. 验证场景 (Verification)

落地批至少覆盖（映射父 RFC §4 场景 3/5/6/7/8/11/12 的机器化；评审补格已并入）：

1. 快照登记：已确认落点写入块、幂等重跑、`--check` 预演不写、候选态拒绝、**脏树（HEAD blob ≠ 工作树哈希）拒绝登记**、已拆态无 --force 拒绝刷新、块外逐字节不变（负断言）、状态行未动、插入点两态（无键行插 ATX 前）。
2. delta 解析：合法节全解析；操作/类型闭集外、域 slug ∉ affected_domains 且非 `__global__`、目标 ID 文法非法（含 COPY 复合锚形态）、表头缺列、缺 before/after 列却有数据行、裸竖线未转义、**单域内 (类型, ID) 重复** ⇒ 整体 fail-closed；三方闭包不等 ⇒ 预检不齐；`__global__` 小节解析通过。
3. 漂移与逐行裁决：无漂移直接应用；sha 漂移但全部 before 匹配 ⇒ 自动 rebase（新 attempt + 快照刷新 + 旧 attempt superseded）；任一 before 失配 ⇒ 冲突摘要 + 保持已拆。
4. 行编辑三操作：add 追加（列数 pre-check）/ modify 整行替换（单元格序列比对，空白差异不假冲突）/ retire 删行 + 变更记录登记 + **依赖闭包预检**（AC 在清单 ⇒ 硬失败指名）/ 清单窄例外删行。
5. 四联动：version bump（**到期 FAIL 预检**命中 ⇒ conflict）+ 变更记录行 + source_requirement_ids（行不存在时创建落点）+ **README 追溯总表计数同步**——四项后 `validate_prd` 该域与全量差分零「新增归因 FAIL」。
6. 多域部分失败：域 A applied、域 B conflict ⇒ A 已写且已暂存、状态行未推进、attempt 记录准确、**重跑 finish（already 路径）只补 B 且复用 attempt_id——真锚 = 带 review_scope 的 v4 报告夹具**（复评 B NB1：无锚假报告测不出 scope_stale 相撞；allowed_extra 并入 written_files 后重跑过新鲜度门）；**台账先行查表序**（applied 域按 attempt_id+domain+delta_hash 命中即跳过，不以当前内容哈希构造键——防假 conflict）。
7. 收口推进：全部 applied ⇒ 状态行已收口 + finish 报告齐全（含退役清理义务/待提交清单）+ 重复 finish 幂等（零重复写入、索引重刷不报错）。
8. 零接触负断言：直填卡 / 缺陷 conditional / 无落点 / 元数据不齐（change_package_incomplete）/ delta 形态坏（delta_parse_failed 逐条透出）/ 归档落点 / 域文件缺失 / 子需求未收口（children_pending）⇒ 输出与 B2 后现状逐字节一致（skipped_reason 除外）；`__global__` 域记 `global_writeback_manual`。
9. 治理链：写回路径在 GDR P2 链下授权集覆盖、无 `unauthorized_tree_change`；非治理链 CLI 路径行为不变。
10. B2 WARN 不退役：plan/verify 字段 WARN 照旧（负断言）；人工假收口 WARN 点火与静默两态。
11. 预览：先对账（漂移顶部警示）；stdout 渲染受影响行投影；`--out` 落盘带非真相源声明；零写 prd/。
12. 退役 AC 的 E2E 挂靠 ⇒ 对应环门红（清理义务可见）。

```bash
pytest tests/test_fact_writeback.py tests/test_atlas_workflow.py
pytest tests/
python3 scripts/atlas_check.py --fast
git diff --check
```

### 4.5 留出验证

本提案当前仅设计稿，留出验证不适用；进入实现时按 §3 重跑触发面核对（改门/判据 + 新增 validators 交互面 ⇒ DR4 段级锚路径族检查，附两条命令原始输出）。

---

## 5. 评审关注点

1. **宽车道疗效边界**（D6）：人工回写路径（元数据不齐）状态行仍是人推——假收口病只对机器车道治本，人工面靠 ⑦ WARN 补可见性；「plan 落新建标记 ⇒ 新建硬门」备选已显式否决（§2.2），评审可挑战该否决。
2. **表锚单源化路径**（D3 ⑥）：`_support/prd_tables.py` 新单源 + validate_prd 内联锚待迁移债 + 同口径钉——是否优于「本批直接迁移 validate_prd」（动门具触发 DR4 链，风险换干净）。
3. **差分归因校验**（D3 ⑥）：写前基线 + 写后对比、FAIL 且归因本文件才红、WARN 容忍——归因实现（路径映射）是否够确定。
4. **retire 依赖闭包**（D3 ③）：硬失败要求作者同批提供伴随 delta——对「先收口再补清理」的工作流是否过严；清单窄例外（机器删结构类/不可验清单行）是否越「四类目标」契约。
5. **状态行机器推进**（D6 ⑤）：现值 ∈ {已拆,已确认} 双态接受是否过宽（已确认跳过已拆推进是否该单独 WARN）。
6. **attempt 台账入库面**（D5）：落点根 jsonl 与 record.json「唯一机器台账」门共存（新文件名显式合法化）是否会被未来门误咬。
7. **GDR 授权集动态推导**（D8）：按 affected domains 动态生成 vs 固定白名单——WAL 时序与归档对齐是否有竞态。
8. 三批边界：本批是否有切片机器提案/缺陷自动回写/自动补偿/全局写回越界（`__global__` 已降范围）。

---

## 6. 评审记录

- 2026-11-29 并行双评（Review A / Review B，互不可见、只读），初稿冻结输入 SHA-256：`96fd3e25845a394c927d9165195b715c926a2292c65f3c35f69615be481966a3`。
- **两份初评结论均为 FAIL**（非方向性问题——7 条 P1 结构性空洞，两侧互补：B 抓 COPY 锚/README 计数联动/重试载体/父子切片门，A 抓非重叠数据流/写后校验死锁/GDR P2 授权面/表锚棘轮）；全部 findings 按 REVIEW 台账处置进本修订稿。
- 修订稿哈希与聚焦复评结论见 `proposals/REVIEW-20261128-01-batch3-snapshot-writeback-closeout-gate.md`。
