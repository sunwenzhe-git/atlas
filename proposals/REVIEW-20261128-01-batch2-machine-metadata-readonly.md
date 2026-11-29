# 评审记录：需求变更包第二批——机器元数据解析与只读软校验

> 评审编号：REVIEW-20261128-01-B2  
> 被评审提案：`proposals/RFC-20261128-01-batch2-machine-metadata-readonly.md`（子案，挂 `RFC-20261128-01`）  
> 评审方式：并行双评（互不可见、只读）+ 修订 + 聚焦复评  
> 当前状态：初稿双评 PASS WITH FINDINGS，findings 全部处置进修订稿；聚焦复评已完成（A/B 侧全 CLOSED），终稿 SHA 49acffe1…d7ca

---

## 1. 冻结输入

- 初稿 SHA-256：`f7048b5aa771e69dddc5441ff1268f9f668b42650398581698debe409f00551b`
- 两位初评评审员（A/B）互不可见，均只读，未修改提案；双方哈希核对均逐字节一致。
- 修订稿 SHA-256：`86b18b2891815f7dcf82c749f33a87c56a02d5173337c56fd10539e866c17afb`
- 终稿 SHA-256（复评后修补 1 P2 + 4 P3 nit，见 §5）：`49acffe1ec482af4adc71bc8ed292273664ba06a6cfb641ba59dc1a1955cd7ca`

---

## 2. 初评结论

| 评审 | 结论 | 主要发现 |
|---|---|---|
| Review A | PASS WITH FINDINGS | P1：finish writeback_plan 逐域快照列违反坑三；P2：值面门控未定义、verify 作用域、解析器盘点错、缺 finish 负断言、`__global__` 终止不确定、索引保鲜矛盾、原子写、指针串漂移 |
| Review B | PASS WITH FINDINGS | 归档回落门控歧义、缺陷豁免吞值面、索引写入面矛盾+symlink、affected_domains 格式缺契约、validate_prd 第四份解析器风险、writeback_plan 边界、gates.md 台账漏行 |

两份评审均确认：四坑拍板推导忠实、硬边界（只读/直填逐字节/存量零阻断/零 FAIL）全守、证据行号零误差（A 仅一处 2062→2063 nit）、无方向性 blocker。

---

## 3. Findings 与处置（合并台账；A/B 编号各自保留原号）

> 四分法处置：本批全部「采纳」（含 A/B 同点合并与修法变体择一）；无否决、无转队列。评审员提出的修法有变体处，择一理由随行注明。

| 台账号 | 命中 | 严重度 | 问题 | 处置 |
|---|---|---|---|---|
| G1 | A-F1 + B-F8 | **P1/P2** | writeback_plan「逐域 fact_snapshot 已登记?」需逐域子键检测——恰是坑三排除的机器语义，假阴性会把未登记报成已登记，而该输出是写回计划的人类输入 | 采纳（修法合并）：降键级——顶层复用既有 `product_fact_writeback` + 每域行（待应用域/全局影响/切片态，无快照列）+ 顶层一行 `fact_snapshot：已声明/未声明` + `slice_disposition` 自声明；并按 B 加消费者边界（人读提示，第三批以 closeout 门重算为准，不以本字段为输入）与缺陷 conditional 空域表语义。提案 §2.1.2 |
| G2 | A-F2 + B-F10 | P2 | 值面四条 WARN 无触发面/状态门控定义；plan 含已拆超出矩阵字面未声明；状态非法值行为隐式 | 采纳：门控总则一句话钉死（同面同门控、状态行缺失或非法 ⇒ 零字段零值面 WARN）；plan 含已拆 = 有意加严显式声明。提案 §2.1.1 |
| G3 | B-F2 | P2 | 门控表「已收口·归档」两读：归档回落实体（状态=已拆）会收到补字段 WARN，催人编辑不可变归档文件 | 采纳：归档实体（resolve 后位于 `requirements/archive/`）一律零 WARN，归档优先于状态；补归档回落+已拆测试格。提案 §2.1.1/§4 |
| G4 | A-F3 | P2 | verify WARN 作用域未定义（§1.2 挂载点像全仓、§2.1.2 摘要按本卡）——全仓扫描会对所有存量已拆落点报警，远超「下次 verify」承诺 | 采纳：钉死为本卡落点（`target_task.requirement_root`）；全仓面留给既有覆盖对账。提案 §2.1.1 |
| G5 | B-F3 | P2 | 缺陷豁免易实现成 skip 全部 findings，连带吞掉「是+缺 `__global__`」（对缺陷恰是真信号）与 slice/parent 值面 | 采纳：豁免仅限两条键缺 WARN，值面对缺陷照常；组合钉进 §3/§4。提案 §2.1.1 |
| G6 | A-F4 | P2 | 解析器/消费方盘点与代码事实不符（`read_requirement_status` 直调第一份非独立；消费方漏 `bug_backflow.py:119` 与 relation findings 双消费进 finish 收口门） | 采纳：坑二段落改为真实盘点；§4 补两条回归（关联需求基线状态解析、relation findings 逐字节）。结论「超集零破坏」不受影响。提案 §2.1.1 坑二/§4 |
| G7 | A-F5 | P2 | 同模块先例（relation findings 双消费）使新 findings 被照抄接进收口门是现实路径；一旦接上，存量已拆缺字段 ⇒ 收口提示永不出现 | 采纳：§2.1.2 加「finish 判定不受新字段影响」负断言（存量已拆落点 `requirement_closeout` 返回值逐键相等），§3 写死「严禁接进 finish 收口门」。提案 §2.1.2/§3/§4 |
| G8 | A-F6 + B-F6 | P2 | `__global__` 有界段落终止定义不确定（键集未钉死、映射行加粗域键会截断段落、「首部结束」无锚、fence 基面未声明） | 采纳（A/B 修法合并）：基面 = `strip_fences` 后文本；终止 = 键闭集内键行 / 首个 ATX 标题行 / EOF 三者最先；映射行任何风格不参与终止。提案 §2.1.1 坑三 |
| G9 | A-F7 + B-F14 | P2 | 「索引随需求推进自动保鲜」与 plan 单触发面矛盾——状态人推进后无 plan 即滞留 | 采纳 A 修法一（修法二「finish 也刷新」**否决**：不扩改动面；索引非真相源、滞后可声明）：删「自动保鲜」，声明行补「状态列可能滞后」+ 机器节内记生成时点。提案 §2.1.3 |
| G10 | A-F8 + B-F4 | P2 | 索引写入面：声明行与追加末尾矛盾、计数判据未定义、symlink 跟随写入越界、无原子写（撕裂写坏标记对 ⇒ 永久停更） | 采纳：新建 = 标题行+标记对（声明行入段内首行）；存量 = 段追加末尾；计数 = begin/end 各恰一且 begin<end；symlink ⇒ WARN 跳过；tmp+`os.replace` 原子写。提案 §2.1.3 |
| G11 | A-F9 + B-F12 | P2 | 指针串与权威正文三处措辞漂移（真源→来源、丢「（转换稿）」、「登记重确认」非原句） | 采纳：语义句逐字取 `shared/single-source.md` §4 措辞；钉子断言改钉「确认稿 = 已确认范围内目标行为的规范」与「登记冲突并重新确认」。提案 §2.1.5 |
| G12 | B-F5 | P2 | `affected_domains` 机器值格式无契约注记（`source_requirement_ids` 有、它没有——不对称）；多行书写时三个消费者空转、索引静默丢域 | 采纳：契约增量补一行（顿号分隔单行；多行书写机器只读首行余文——坑三容忍的契约化）。提案 §3 |
| G13 | B-F7 | P2 | validate_prd 读需求侧元数据若现写正则 = 第四份解析器，直接违反拍板②；LayoutError/archive symlink 无容错会 crash | 采纳：写死 import `read_requirement_fields`（已扩键集）；布局异常 catch ⇒ 本行降级 WARN。提案 §2.1.4 |
| G14 | B-F9 + A-F11 | P2/P3 | 漏 `shared/gates.md:64` 需求落点 WARN 族台账行（判据列扩表 +「不查什么」列与索引生成器共存措辞 + WARN 退役终点的天然契约住址） | 采纳：§3 增 gates.md 行扩表 + 退役终点注记（D79 ⑤ 三处同批回写先例）；第三批提案须同步修订 §12.6 存量行。提案 §2.2/§3 |
| G15 | A-F13 + B-F1 | P3/P2 | verify 成功路径无任何 JSON 载荷，「摘要进 --json payload」没有现成落点 | 采纳「新增成功路径 JSON 行」（--json 显式启用才输出，明示新面）；备选「只挂既有 paused/gate_fail payload」**否决**：父 RFC §3 明文 plan/verify 传递，verify 需要独立传递面。提案 §2.1.2 |
| G16 | B-F13 | P3 | JSON 形态三处未钉（直填键恒缺 vs null、归档标记、值空 [] vs null） | 采纳：直填 ⇒ `requirement` 键恒缺；归档回落 ⇒ `archived: true`；键在值空 ⇒ `[]`；其余缺省 ⇒ `null`。提案 §2.1.2 |
| G17 | B-F17 | P3 | 新键重复行判据未定义（`re.search` 取首现） | 采纳：重复行取首现、不判重复（与现行为一致，零新增 WARN 面）。提案 §2.1.1 |
| G18 | B-F15 | P3 | 索引扫描面细节缺（跳 archive、复用 `_valid_requirement_dir`、缺失单元格渲染） | 采纳：按名排除 archive；复用 `_valid_requirement_dir`；缺失单元格「—」。提案 §2.1.3 |
| G19 | B-F16 | P3 | §3 漏 CHANGELOG.md 行与 `docs/map/cli.md` workflow 行 | 采纳：两项进 §3 文档与登记。提案 §3 |
| G20 | A-F12 | P3 | 索引三歧义（「归档不展开」两读、`__global__` 域节、begin/end 顺序倒置） | 采纳：归档按名排除不入表；`__global__` 不成域节（索引侧拒斥 + validate_prd WARN）；顺序倒置由 G10 计数判据（begin<end）覆盖。提案 §2.1.3 |
| G21 | A-F10 + B-F18 | P3 | 证伪命令管道吞掉 plan 退出码（grep 的 rc 不可观测 plan 拦停） | 采纳：两段式命令（先取 rc 再 grep 计数）。提案 §2.2 |
| G22 | A-F14 | P3 | 采纳仓无 `requirements/` 目录空态未定义 | 采纳：validate_prd 本行 NA（plan/verify 天然不触发——无落点即直填/无卡）。提案 §2.1.4 |
| G23 | A-F15 | P3 | 钉子行号 2062 实为 2063 | 采纳：全文改 :2063。提案 §1.2/§2.1.5 |
| G24 | A 特别核对 e | P2 | validate_prd「独立行」须显式「不并入参数 4 聚合」（:474/:559 自注释明示并入聚合会被升成 FAIL） | 采纳：§2.1.4 显式写明 + §4 断言。提案 §2.1.4 |
| G25 | B-F11 | P3 | 「不 WARN 的项」清单漏「按域 delta 正文节」（矩阵已确认必填项）。初稿合并台账时此条漏记（B 实为 8 P2 + 9 P3 = 17 条），复评 B 抓出 | 采纳：修订稿 §2.1.1 不 WARN 清单已含「按域变更 delta 正文节（归第三批收口门，本批不判任何正文结构，防越坑三）」；台账补行、提案 §6 计数已改 |

---

## 4. 修订要点（变体择一与否决记录）

1. G9：索引保鲜选「声明滞后」而非「finish 也刷新」——索引是非真相源导航视图，为保鲜扩 finish 改动面不值；滞后已显式声明。
2. G15：verify JSON 选「新增成功路径行」而非「只挂既有 payload」——父 RFC §3 第二批明文 plan/verify 传递，verify 需要独立传递面；`--json` 显式启用，成功路径现为零输出，新增一行无破坏面。
3. 其余全部按评审员修法原文采纳，无变体分歧。

---

## 5. 聚焦复评

对修订稿 `86b18b28…7afb` 并行聚焦复评（A/B，互不可见、只读），双方哈希核对均逐字节一致。

| 复评 | 结论 | 关闭核验 | 新发现 |
|---|---|---|---|
| Re-review A | PASS WITH FINDINGS | A 侧 16 条（F1–F15 + G24）全部 CLOSED、无重开；G2/G3 门控与生效矩阵（`rings/prd/reference.md:575-585`）逐列对齐；G11 钉串逐字成立 | 新 P2：缺陷 + `affects_global_fact=是` + `fact_snapshot` **键整缺** ⇒ 零 WARN 盲区（键存在前提与缺陷豁免合夹）；P3：终止键闭集未显式枚举；P3：「逐字取措辞」声明微超实际 |
| Re-review B | PASS WITH FINDINGS | B 侧 17 条可追溯 findings 全部 CLOSED；G9/G15 两处择一经代码事实复核成立（否决理由均成立） | 台账流程 P2：B-F11 漏记 + B 计数错（→G25 补行、提案 §6 改 8 P2 + 9 P3）；P3：键闭集枚举（与 A 同）、指针串丢「时」字、verify 无 `requirement_root` 时 JSON 键形态未镜像 |

提案文本无新 P0/P1 blocker，两侧均明示不要求再过一轮评审。复评发现的 1 条 P2 盲区修补 + 4 条 P3 nit 已直接落进终稿：

1. 值面判据改「`是` ∧（键缺 ∨ 段内无 `__global__`）⇒ WARN」（非缺陷下同根因双提示可接受，缺陷下两种缺法都归值面点火）；
2. 组合钉改两支（键缺 / 键在段内无 `__global__`），§2.1.1/§3/§4 同步；
3. `__global__` 终止键闭集显式枚举为扩展后 `read_requirement_fields` 键元组 11 键；
4. 指针串补「冲突**时**不得静默二选一」，声明改为「钉串逐字、余文压缩适配」；
5. verify JSON 补「目标卡无 `requirement_root` ⇒ `requirement` 键恒缺（与 plan 直填同律）」。

- 终稿 SHA-256：`49acffe1ec482af4adc71bc8ed292273664ba06a6cfb641ba59dc1a1955cd7ca`（相对复评稿仅上述五处修补，无语义面扩大）
- 最终判定：**设计通过；待维护者拍板后进入落地批。**

---

## 6. 维护者拍板

- 2026-11-29 维护者拍板：**批准 B2 进入落地批**（选项「批准，本会话继续落刀」）。
- 落刀记录：`tmp/rfc-20261128-01-b2` worktree 隔离（主树并行窗口在飞改动零触碰），实现批 `ae57014`（14 文件，实现+契约+测试+提案/评审台账入库）+ golden 重录批 `facfd78`（对已提交树录，--check 8/8 一致）。
- 验收：pytest 全量 **2549 passed / 6 skipped**；`atlas_check --fast` OK；锚门 11/11；一致性门 34/34；`git diff --check` 干净；直填/存量零阻断负断言绿。
- 尾巴：`proposals/README.md` RFC 索引登记（该文件被并行窗口占用，待其收口后补登记）；分支收口 = 并行窗口收干净后 `tmp/rfc-20261128-01-b2` rebase/ff 回 main（推前必查 `git log origin/main..main`，绝不 `git add -A`）。
