# 评审记录：需求变更包第三批——事实快照登记、按域写回引擎与收口门

> 评审编号：REVIEW-20261128-01-B3  
> 被评审提案：`proposals/RFC-20261128-01-batch3-snapshot-writeback-closeout-gate.md`（子案，挂 `RFC-20261128-01`）  
> 评审方式：并行双评（互不可见、只读）+ 修订 + 聚焦复评  
> 当前状态：初稿双评均 FAIL（结构性空洞，非方向问题）；findings 全部处置进修订稿；聚焦复评待跑

---

## 1. 冻结输入

- 初稿 SHA-256：`96fd3e25845a394c927d9165195b715c926a2292c65f3c35f69615be481966a3`
- 两位初评评审员（A/B）互不可见，均只读，未修改提案；双方哈希核对均逐字节一致。
- 修订稿 SHA-256：`2e58c45ed32eb9aef52c1e1fd76df540c1e7a036cbbe2636405193389208207b`
- 终稿（复评 A NF1–NF6 补丁后）SHA-256：`b051fd44bce4dd2a7d5e3483a0b91c49abf770ebf8fc46ecfa749f3ff68eb49d`

---

## 2. 初评结论

| 评审 | 结论 | 主要发现 |
|---|---|---|
| Review A | **FAIL** | 非重叠判定无数据源（F1）、写后校验与既有 FAIL 门死锁（F2）、重试无载体（F3）、`__global__` 目标语言缺失（F4）、COPY 场景歧义（F5）、写后校验载体缺失（F6）、**GDR P2 写链授权面未扩**（F7）+ 9 P2 |
| Review B | **FAIL** | COPY 复合键缺失（F1）、delta 单元格粒度未定义（F2）、README 计数联动缺失（F3）、retire 自相矛盾（F4）、重试载体断裂（F5）、非重叠数据流断裂（F6）、`__global__` 不可实现（F7）、父子切片门缺失（F8）+ 5 P2 |

两份评审共同确认：六条拍板方向全部忠实、宽车道（不升 FAIL）论证成立、G9 重开成立、B2 语义衔接属实；FAIL 均为「实现者无法从文本唯一还原设计」的规格空洞，修法均可执行、不推翻任何拍板结论。

---

## 3. Findings 与处置（合并台账；A/B 编号各自保留原号）

> 四分法处置：全部「采纳」（含 A/B 同点合并与修法择一）；无否决、无转队列。评审员修法有变体处择一理由随行注明。

| 台账号 | 命中 | 严重度 | 问题 | 处置 |
|---|---|---|---|---|
| G1 | A-F1 + B-F6 | **P1** | 非重叠判定数据流断裂：快照只存三元组无 ID 集合存储；登记未提交内容 git 找不回；字面公式对稳定文件恒为假 ⇒ 自动 rebase 永不触发 | 采纳（A 修法主体 + B 修法吸收）：D4 重写为**逐 delta 行 before 匹配**（modify/retire before 与现行行单元格序列逐字相等、add 目标现不存在；全匹配 ⇒ 可证明非重叠 ⇒ 自动 rebase；任一失配 ⇒ conflict）——零新增存储；D1 新增**登记前置校验**（`git show HEAD:<path>` sha256 == 工作树 sha256，不等拒绝登记——git 可回溯论证成立） |
| G2 | A-F2 + B-F3/B-F4 | **P1** | 写后校验死锁：README 追溯总表计数 FAIL 联动缺失（add/retire 改计数 ⇒ 永久红 ⇒ 回滚死循环）；retire 域内 dangling 引用（清单 ghost/规则无回指/FN 无服务）必触同文件 FAIL | 采纳：三联动升**四联动**（+README 计数行同步，行缺失 ⇒ failed 指名）；retire **依赖闭包预检**（清单内/被回指/被服务 ⇒ 硬失败出可执行冲突信息）；retire AC **顺带删清单行**（窄例外入契约）；**先内存成文→差分校验→过才落盘**（无写后回滚需求） |
| G3 | A-F3 + B-F5/B-F9/B-F12 | **P1/P2** | 重试无载体：finish_task 对已归档卡早退且不含 closeout；attempt 按卡寻址在归档后写入会重建已归档 ID、多卡共落点 attempt 分散；`.atlas/tasks/` 是入库面非 runs/ 豁免面；attempt_id 重试语义未钉 | 采纳（B 落点方案 + A 门上移方案）：台账 = **落点根 `requirements/<slug>/apply-attempts.jsonl`**（按需求寻址、与 record.json 同位、入库即审计，契约显式合法化）；**门上移 cmd_finish**（主路径与 already 早退路径都过门，幂等零写）；attempt_id 生命周期钉死（重试复用当前 id，仅 rebase mint 新 id + superseded） |
| G4 | A-F4 + B-F7 | **P1** | `__global__` 写回三处断裂：小节正则不含下划线必违例；全局 prd.md 无四类表锚；三联动只定义了追加行 | 采纳（**诚实降范围**）：小节正则加 `|__global__` 特例；本批 `__global__` = 快照登记 + 解析校验 + 收口门记 `skipped: global_writeback_manual`（全局回写保持人工，下批再定义全局目标类型）——不带不可实现的合法语法上线 |
| G5 | A-F5 + B-F1 | **P1** | COPY 场景名不是唯一键——文案规范表每个功能一张、六类场景结构性重复，裸场景名多功能域必然歧义 | 采纳：**COPY 目标 ID = 复合锚 `<FN-ID>#<场景名>`**，行定位限定该功能文案表；§12.6 delta 段补格式注记 |
| G6 | B-F8 | **P1** | 门条件无父子切片检查——机器可把子需求未收口的父需求推成已收口（机器版假收口，违反 §12.9.3） | 采纳：门条件追加 **parent_requirement 反指扫描**，存在未收口子需求 ⇒ `skipped_reason: children_pending` |
| G7 | A-F7 | **P1** | GDR P2 治理链授权面未扩——写回路径会被判 `unauthorized_tree_change`，治理链下全灭；三文件漏改动面 | 采纳：新增 **D8**——`guarded_continuation.py` 注册 committed tool + 授权集动态推导（域文件/requirement.md/attempt 台账/README）、`atlas_continue.py` 树差集接线、`extensions/pi.ts` codemode 注册 |
| G8 | A-F6 | **P1** | 写后校验载体缺失：CLI 无单域模式；全量跑会被其他域存量 FAIL 毒化；「红」未定义（版本口径一致是 WARN） | 采纳：**差分归因**——写前基线 FAIL 集 + 写后对比，仅「新增且可归因被写文件」的 FAIL 记 failed；**WARN 容忍**；校验走 subprocess（棘轮） |
| G9 | A-F13 + B-F14⑦ | **P2** | 表锚判据 import 违 `_support/` 不得加载 validators 棘轮；「移植」= 第二份口径 | 采纳：新增 **`_support/prd_tables.py` 表锚单源**（棘轮方向允许 validators 加载 _support，反向禁止）；**validate_prd 本批不迁移**（防触发 DR4 链）记待迁移债，漂移防线 = 同口径一致性钉（每锚 fixture 双跑比对） |
| G10 | B-F10 | **P2** | 已拆态快照幂等刷新会静默再基线化漂移内容，D4 失效 | 采纳：已拆态刷新仅 `--force` 显式 + 输出漂移 diff；已确认态刷新自由 |
| G11 | B-F11 | **P2** | 写回落未暂存改动 ⇒ 下次 finish 撞结构新鲜度门脏路径 FAIL | 采纳：写回后对 written_files 执行 `git add`（与 verify 暂存 exact 产物纪律同构）+ 报告待提交清单 |
| G12 | A-F8 | **P2** | 快照块/`source_requirement_ids` 行的新建态无插入点定义 | 采纳：插入点钉死（最后一个键行之后；无键行插首个 ATX 标题前）；边界行号原文映射执行替换（围栏不错位） |
| G13 | A-F9 | **P2** | malformed delta 与 missing delta 同落「人工回写提示」——抄错表头收到的建议是修 delta 不是人工回写 | 采纳：skipped_reason 拆 `change_package_incomplete` / `delta_parse_failed`（后者逐条透出解析错误），均不阻断 |
| G14 | A-F10 | **P2** | 三方一致性闭包缺失（delta 域 ⇔ affected_domains ⇔ 快照域键；`__global__` 双向闭包） | 采纳：等式钉死 `delta 域集合 == affected_domains ∪ ({__global__} if 是) == 快照域键集合`，不等 ⇒ 预检不齐 |
| G15 | A-F11 + B-F14③ | **P2** | 「requirement.md 唯一机器写入」与 D4 快照刷新矛盾；状态行现值非已拆时行为未定义 | 采纳：口径改为「收口门内唯一写 = 状态行（现值 ∈ {已拆, 已确认} 推进，否则跳过记 finding）；快照块写仅 D1 命令与 D4 rebase 两处显式入口」 |
| G16 | A-F12 | **P2** | version bump 可把不可验清单绿行推到期（FAIL）⇒ 与 delta 无关的红 | 采纳：应用前预检 bump 后到期门，命中 ⇒ 域记 conflict 出人工 |
| G17 | A-F14 + B-F2 | **P2/P1** | delta 单元格粒度未定义（整行装不进单元格/无列选择器）；比对基面未定义（转义/多行单元格假冲突）；add 列数无 pre-check | 采纳：**before/after = 目标行整行内容（单元格 ` | ` 拼接、竖线转义 `\|`），modify = 整行替换**（保持 5 列契约不变）；比对基面 = 解析后单元格序列；add pre-check 列数 == 表头列数；正反例入提案 |
| G18 | A-F15 | **P2** | 目标域文件不存在（增量起步）add 无表可追 | 采纳：`skipped_reason: domain_file_missing` 走人工 |
| G19 | A-F16 | **P2** | 假收口病只治机器车道——人工提前手推已收口无机器察觉 | 采纳：verify 新增软校验 WARN（已收口 ∧ 元数据齐 ∧ 无 all-applied attempt ⇒ 疑似人工假收口）；不新增硬门 |
| G20 | A-F17 + B | **P3** | 行号引用混树（主树 vs B2 树）；`:830/:858` 两树均失准 | 采纳：全文统一 B2 树口径（落地基准树）+ §1 加复核声明；失准行号改正（:810/:763） |
| G21 | A-F18 | **P3** | `fact-snapshot` 写 requirement.md 须进 mutating/WriteLock 集合，§3 漏 | 采纳：§3 补 |
| G22 | A-F19 + B-F14⑨ | **P3** | 索引声明串失真 + docs/map/cli.md 子命令清单漏 | 采纳：§3 补（声明行文案改「plan 落点模式与收口门应用成功后」；cli.md 行加 fact-snapshot/preview） |
| G23 | A-F20 | **P3** | 预览基线歧义：漂移时静默投影误导 | 采纳：预览先跑对账，漂移 ⇒ 顶部警示 |
| G24 | A-F21 | **P3** | 全局 version bump 未声明（随降范围延后）；「RFC-<slug>」措辞不符 | 采纳：措辞改 `<slug> 按域应用`；全局联动随 `__global__` 降范围延后 |
| G25 | A-F22 + B 落地核查 | **P3** | 验证场景缺五格（GDR 授权/already 重试/attempt 混合态/malformed 输出形态/README 联动） | 采纳：§4 场景表补齐 |
| G26 | B-F14⑥ | **P3** | `source_requirement_ids` 行创建落点未定义 | 采纳：frontmatter 之后 |
| G27 | B-F14⑩ | **P3** | 预览件未在 §12.1 登记 | 采纳：契约增量补 |
| G28 | B-F14⑪ | **P3** | 「plan 落新建标记 ⇒ 新建硬门」存量豁免备选未显式否决 | 采纳：§2.2 显式否决（第二个机制做同一件事 + 新写落点面） |
| G29 | B-F14①②④⑤⑧ | **P3** | §1.6「立即红」过强（WARN）；零 delta 须无数据行；状态行现值；归档落点跳过；写锚基面 | 采纳：分别落进 §1.6 措辞 / D2 / D6 ③⑤ / D1 行号映射 |
| G30 | B-F13 | **P3** | 索引刷新条件未定义——机器车道 skipped 的落点每次 finish 都重写 `_index.md`（B2 生成器无条件刷新） | 采纳：D6 ⑦ 仅 ≥1 域 applied 才刷 + `workflow_plan.py` 声明文案 docstring/产物头部两处同改——初稿合并台账时此行漏记（复评 B-2 NF-B 抓出补记） |

---

## 4. 修订要点（变体择一与否决记录）

1. G1 非重叠判定：选 A 的「逐行 before 匹配」而非 B 的「存 ID 清单/HEAD 重构差集」——零新增存储、与「可证明非重叠」语义天然一致、未提交态丢失天然拦截；B 的登记哈希一致性校验吸收进 D1。
2. G3 重试载体：选「门上移 cmd_finish」而非 B 的「扩展早退路径」或「独立子命令」——单一实现点覆盖两路径，不新增命令面。
3. G4 `__global__`：选「诚实降范围」而非 B 的「定义全局表锚」——全局文件无四类表锚，硬定义就是死语法；降范围留待后续批按真实需求定义。
4. G9 表锚：选「新单源 + validate_prd 待迁移债 + 同口径钉」而非「本批直接迁移 validate_prd」——迁移动门具会触发 DR4/留出链，把风险从本批剥离。
5. 其余全部按评审员修法原文采纳，无变体分歧。

---

## 5. 聚焦复评

对修订稿 `2e58c45e…207b` 并行聚焦复评（A/B 互不可见、只读，哈希核对均一致）。

| 复评 | 结论 | 关闭核验 | 新发现 |
|---|---|---|---|
| Re-review A | **PASS WITH FINDINGS** | **A 系 22/22 全部 CLOSED**（证据落 B2 基线树核实）；未引入架构级 blocker | NF1 [P1]：单域 delta 表内 (类型, ID) 重复 ⇒ modify 双双匹配 last-write-wins 静默丢 delta（修法=批内重复 fail-closed）；NF2 [P2] retire 预检批内 netting；NF3 [P2] 幂等键查表序=台账先行、target_fact_hash 取应用基面哈希；NF4 [P2] 差分校验候选树物化（checkout-index 先例）；NF5/NF6 [P3] 治理链路径与行号、登记边角 |
| Re-review B（重派） | **PASS WITH FINDINGS** | **B 系 14/14 中 13 条 CLOSED**（B-F5 判 NOT CLOSED ⇒ NB1）；G4/G9 择一成立、G3 择一方向正确；NF1–NF6 反向确认全部无冲突（NF4「尤其实」） | **NB1 [P1]**：重试载体与 review 新鲜度门相撞——写回 git add 进暂存面 ⇒ 重跑 finish 被 `_scope_matches` 判 scope_stale ⇒ 写回门执行不到（真实 v4 审查带 review_scope 锚，无锚假报告测不出）；失败方向安全（停在已拆）；修复=单点加法（allowed_extra 并入 written_files 与 bug_artifacts 同构 + 真锚测试）。附带 P3 nit 两条（索引声明两处同改、bin/atlas.js help 行） |
| Re-review B-2（接力会话独立重派，被评对象 = 三版 `d48d6545`；与首派 B 互不可见） | **PASS WITH FINDINGS** | **B 系 14/14 全部 CLOSED**（B-F5 在 NB1 修复后的三版上判 CLOSED，与首派 B 在二版上的 NOT CLOSED 各自自洽——NB1 修复被独立确认）；G3/G4/G9 择一全部成立（G3 无异议、G4 择一无异议涟漪留 NF-A、G9 无异议）；NF1–NF6 反向确认 6/6 通过、无语义面扩大 | **NF-A [P1]**：skip 类域 × 收口推进 × ⑦ WARN × attempt schema 交叉面未定义且自相矛盾——global_writeback_manual/domain_file_missing 使「全部 applied」恒假 ⇒ 机器永不推进，人工补齐后 ⑦ 每次合法收口必误报假收口，schema 无 skipped 态无据豁免；NF-B [P3] 台账缺 B-F13 行 ⇒ G30；NF-C [P3] 行号锚漂移（:920-921 实为 :950-951）+ 降范围错指针（见 D4 应为 D6 ④）；NF-D [P3] delta 小节内第二张表被静默忽略丢 delta；NF-E [P3] 台账命中跳过不复核已写域内容 |

**NB1 处置（复评 B 建议「补改动面条目」文本先行，同 NF 系列先例 ⇒ 已直接落进终稿）**：修法定案 = 重试路径把当前 attempt 台账 `written_files` 并进 `_scope_matches` 的 `allowed_extra`（与 bug_artifacts 同构），不采用「收口前短路新鲜度门」；§3 补 `_scope_matches` allowed_extra 扩展条目 + §4 场景 6 升级为带 review_scope v4 夹具的真锚（D6 新增第 5 条）。**NF2 措辞随批修订**：依赖闭包判定基面改为「内存成文后的候选文档」（复评 B：覆盖 modify 解除依赖的合法组合）。**两条 P3 nit 落 §3**：索引声明 docstring+产物头部两处同改；bin/atlas.js help 行。

**NF1–NF6 处置（复评 A 建议随落地批写入，文本先行成本极低 ⇒ 已直接落进终稿）**：NF1 闭集校验追加批内重复 fail-closed（D2 + §4 场景 2）；NF2 预检口径 = 现行依赖 − 批内已 retire 行（D3 ③）；NF3 查表序 = 台账先行 + target_fact_hash := 应用基面哈希（D5 + §4 场景 6）；NF4 候选树物化 = checkout-index 先例 + --root 指 tmp（D3 ⑥）；NF5 治理链路径改 `_support/guarded_continuation.py` + §1.7 行号 B2 树口径；NF6 登记命令不存在域文件报错形态 + --force 重基线化提示（D1）。

**NF-A–NF-E 处置（复评 B-2 判「与 NF1–NF6 同性质文本先行补丁、无需再走全量复评」同 NF 系列先例 ⇒ 已直接落进终稿四版）**：NF-A 三句 = D6 ⑥ 存在 skipped 域不推进保持已拆+报告列人工义务清单（§12.8 对齐）+ D6 ⑧ WARN 豁免基（attempt 存在 ∧ 非 skipped 域全部 applied ⇒ 不告警，all-applied 词表统一读作「非 skipped 域全 applied」）+ D5 schema 补 skipped 一等状态（必带 skipped_reason）与 written_sha256 + D7 preview `__global__` 渲染为原始 delta 行投影；NF-B ⇒ G30 行补记；NF-C ⇒ 行号口径改 1670001 收口树 + :920-921→:950-951 + 降范围指针改 D6 ④/§4 场景 8 + 提案头部关联状态同步终稿态（防 B2 式头部漂移复发）；NF-D ⇒ D2 小节内后续表含数据行整体 fail-closed；NF-E ⇒ 台账命中先比 written_sha256、不等记 conflict（D5）。

- 终稿（二版）SHA-256：`b051fd44bce4dd2a7d5e3483a0b91c49abf770ebf8fc46ecfa749f3ff68eb49d`（相对复评稿仅 NF1–NF6 六处补丁，全部落在已列改动面内，无语义面扩大）
- 终稿（三版，NB1+NF2 修订+nit 落 §3）SHA-256：`d48d6545602119ffcb2626b939c840d80922809efc527032f1e7d6e80ea4aea6`
- 终稿（四版，复评 B-2 NF-A–NF-E 补丁）SHA-256：`b35a27a75e918103429f0cba5331d3bcd2991b7bf3445576bedcaa7f9a774585`（相对三版仅 NF 补丁 + 头部状态行/行号口径校准，全部落在已列改动面内，无语义面扩大）
- 最终判定：**双复评齐 + 二次独立复评——A PASS（22/22）+ B 首派 PASS（13/14 + NB1 已修三版）+ B-2 独立重派 PASS（14/14 确认 NB1 修复 + NF-A–E 已修四版），三重收敛，可呈维护者拍板。**

---

## 6. 维护者拍板

拍板记录：2026-11-29 维护者拍板 **A「B3 落刀」**（QUEUE 案 14，三取舍全按推荐 = 宽车道不升 FAIL / `__global__` 诚实降范围 skipped 一等状态 / 表锚新单源 `_support/prd_tables.py`+validate_prd 待迁移债）。按终稿四版（SHA `b35a27a75e918103429f0cba5331d3bcd2991b7bf3445576bedcaa7f9a774585`）落刀：worktree 隔离（`tmp/rfc-20261128-01-b3` @ origin/main `1670001`，主树并行窗口在飞改动零触碰）。落刀记录与验收数字落刀完成后回写本节。

**落刀回写（2026-11-29，本会话执行实现批）**：实现批 `b8020f3`（19 文件 +2405 行：`_support/fact_writeback.py` + `_support/prd_tables.py` 两新模块、收口门挂 cmd_finish、NB1 allowed_extra、fact-snapshot/preview 命令、治理链三文件、契约增量、测试 26 条 M271–M275、提案/台账入库）。NF-A/NF-D 已按四版文本对齐实现（引擎测试咬出两处偏差并修复：rebase 全量重验改单域行级重锚、skip 键名对齐 schema）。验收：pytest 全量 **2583 passed**（+4 bun 环境病——fresh worktree 无 node_modules，记忆在案；恢复后 41/41 文件级全绿）+ 锚门/一致性 **34/34** + `atlas_check --fast` OK + `git diff --check` 干净。golden 重录随批（对已提交树）。尾巴：proposals/README 登记；发版与 B2 同车积压；本地 main 落后 origin/main（在飞挡 ff），收口时 ff 合入。
