# 双评记录：RFC-20261209-01 进化批次（2026-12-09）

> 派工协议：`skills/atlas-onegate` §4——同一冻结输入（RFC 初稿 + 逐字相同指令），两个互不可见 tech-proposal-reviewer 并行，探索预算 ≤12 文件 / ≤6 命令，意见须带实核锚点。
> 本文件 = 原始意见全文存档 + 合流对照表。修订后 RFC 见 `proposals/RFC-20261209-01-evolvable-batch.md`。

---

## A 路评审（verdict：修后通过）

**一句话摘要**：四子方案方向均过「减法过滤」且守无人在环红线，A/B/C 按意见修订后可落刀；但 D 的机制段存在阻塞性缺陷（档位表找不到承载门），必须重写承载门指认后方可随批落刀——提案自声明四子案独立可拍板，可拆分处置（D 单独退回重写、其余修后通过）。

**意见清单**：

- **[C] D｜预算门承载面错绑（阻塞性）**——定位 §1.4/§2.4/§3。提案把两道不同源的门当成一道：「尝试预算门 rc3」（RFC-20261122-07）是计数制（charged 次数 vs `workflow.max_verify_attempts`），住在 `scripts/atlas_workflow.py`（:22 退出码 3 文档、:582-589 门本体）；1800/2400 是秒级批预算：1800 在 `scripts/atlas_check.py:290`（`run()` 默认）与 `:1105`（Playwright 真跑门），2400 不在 atlas_check.py（grep 零命中），在测试夹具外层（`QUEUE.md:105` 实录 `tests/test_atlas_verify_playground.py:155`）。秒级门是批级 playground verify，读不到单元档位；计数门超限语义是尝试数不是秒。§3 只列 atlas_check.py 做查表，漏 verify 链与夹具镜像文件。极简替代：落刀前指认唯一承载门并把档位传递链写到文件级；指认不出即 D 退回重写。锚：`atlas_workflow.py:22,582-589`；`atlas_check.py:290,1105`；`QUEUE.md:105`。
- **[M] A｜并发原语未闭环，append 路径过度设计**——① append 场景单次 `open('a')`+write 本就内核级原子，快照+CONFLICT+重试为不需要的场景造机制（提案自己的证伪用例恰好证明）；② 定点改写快照校验防不住 check 与 write 间 TOCTOU 窗口；③ flock 以「macOS/NFS 语义不一致」整体否决过于粗暴（账本在本地盘）；④「由调用方重读合并后重试」把最难的合并语义推回调用方，未定义任何合并规则。极简替代：v1 全 append-only；C 核销也改追加行（末行生效）；定点改写移出 v1；确需改写再上 .lock + temp + `os.replace`。锚：RFC §2.1；`QUEUE.md` 纯追加行形态实况。
- **[M] A（兼 D）｜改动面遗漏既有机器写方**——A 宣称 `atlas_ledger.py` 是唯一写入口，但 `deferred.json` 既有维护命令 `scripts/atlas_defer.py`（`:4` 明示账本路径）不在改动面；D 若走秒级档夹具文件同样漏列。锚：`atlas_defer.py:4`；RFC §3。
- **[M] B｜BACKLOG 升格条件错绑，制造无主义务**——`BACKLOG-execution-layer.md:57` 升格条件消费对象是 E2E 运行目录判分载体（results.json/.last-run.json 与 trace 同目录）；bugs.md 注入器与该落点零交集。「不复核不落刀」是无主义务。极简替代：删该条，或写「不适用 + 依据」，升格条件维持开放。锚：`BACKLOG-execution-layer.md:57`（逐字实核）。
- **[M] B｜检索键未操作化**——「按路径族/cause 族检索」缺可执行定义：D154 `族` 是自由文本且明文「只记录不参与判据」（`bugs.md:5`），与执行层 cause 闭集（`shared/gates.md:60`）不同源，映射表不存在；「top≤3」排序键未定。极简替代：不建检索逻辑——按「环」检索（分段即环，闭集约 6 段），只注入各段「同根归纳」行（有界 ≤6 行、零排序）。锚：`bugs.md:5,17-20`；`gates.md:60`。
- **[M] 全局｜后置措辞未按后置三态硬规则落账**——「机器检测面另批评估 hook」「申诉通道 v1 不设」均属「现在不做、以后再做」，三选一硬规则要求落账。极简替代：hook 拦截面挂 QUEUE 观察室一行（升室 = 第二次账本踩踏实证）；申诉通道写「明确不做 + 理由」。锚：`AGENTS.md` 后置三态节；RFC §2.1/:83、§2.4/:131。
- **[M] D/全局｜案 11 引用失实（已结案项被当作可合批收口的开放案）**——案 11 已于 2026-11-27 结案（拍 A，1800/2400 追认为正式基线，`QUEUE.md:105`）。「随案 11 合批收口」指向已结案项；小修 900 是相对现行全局常量的行为变更，必须新开待拍板案独立追认，「不开第二次追认」实为绕开人在环拍板。锚：`QUEUE.md:105`。
- **[m] 全局｜病案证据锚偏差**——病例 ①③ 已实证（`5f1d4a0` 实跑确认、stash@{1}「43 文件」在案）；病例 ② 直接实证未核到——QUEUE AGE 行（:73）内记的是「并行会话曾短暂改写 **README** 后撤回」非 QUEUE 行抹除；「atlas-age-attractor 批收口文档」未定位。1.1-① 是 untracked 运行件互踩非账本文件，「写前快照兜住一层」表述过强应删。锚：`git log -1 5f1d4a0`；`git stash list`；`QUEUE.md:73`。
- **[m] C｜新区缺出室判据与值域封闭**——QUEUE 既有行均带升室/出室判据，C 新区未定义「拍板后批流产/改拍/长期滞留」处置；表头「这里只放两样」（`QUEUE.md:3`）需同步改；「待落/已落」值域未封闭声明。极简替代：状态值域闭集（待落/已落/已撤）+ 滞留判据（>14 天 ⇒ 注过期移归档区）。锚：`QUEUE.md:3,13`。
- **[m] 全局｜形态两处**——四个证伪条件均无 `TEMPLATE.md:42` 要求的 `discriminating_check{command, expected_if_false}` 可执行命令形态；§4「ledger_snapshot + map 数字快照」指代不明——实为 `shared/gates.md` `〔数:用例数.<file>=N〕` 登记行 + 全量计数镜像（先例 `QUEUE.md:102`）。锚：`TEMPLATE.md:42`；`gates.md:54,57,60`。

**已实核通过的关键声明**：`_support/workflow_dispatch.py:83-87` PRD 无上限注入属实（:85 整文注入无截断）；`TRENDING-WEEKLY-PROMPT.md:40-43` 交接链属实；`BACKLOG:57` 定界保留同目录属实；D154 字段制式属实；「零自动落刀」红线与观察室【已拍…】内联注记分域声明与仓内实况一致。**未核到（如实声明）**：`atlas_defer.py` 内部写调用逐行；`tests/test_atlas_verify_playground.py:155` 直读（引 QUEUE.md:105 实录）；1.1-② 收口文档；「atlas-ablate 层 1 成本账本」数据源（D 实测回填前置，落刀时须先验证）。

---

## B 路评审（verdict：修后通过）

**一句话摘要**：四个子方案共享的取证与证伪纪律质量高，A/C 骨架成立；但 B 存在数据流两端断裂（机制闭环不成立）、D 存在预算面锚错（改动面指向错误文件、单位错配），两处 Critical 必须按实核锚点重写定位后才能拍板。若修稿无法闭合 B 的数据流，B 应拆出本批单独退回。

**意见清单**：

- **[Critical] B｜数据流断裂：病案库与 dispatch 引擎不在同一 root**——B 改动面 `_support/workflow_dispatch.py` 是采纳仓装配引擎（root=目标项目，`:57-137` 的 `.atlas/tasks`、`product/prd` 路径语义），数据源却是源仓开发私账 `duty-review/bugs.md`——`install.sh` grep `duty-review` 零命中（不进装配方）；源仓 `.atlas/` 下只有 `deferred.json` 与 `runs/` 无 `tasks/`，源仓从未跑过 workflow dispatch。另一层：bugs.md 段式混排（`:9` 同根归纳、`:21` 已出库锚、`:37` 产品事实、`:19,39` 未解观察、`:70` 指针行），「取最多 3 条病案行」行粒度未定义，朴素按行检索会把出库锚行/产品事实行当教训注入。极简替代：数据源改 root 内解析（采纳仓用产品侧 `atlas bug` 账本）或 v1 只做源仓侧最小只读检索、不进 dispatch 产品引擎；先在 §1.2 补「病 B 在哪个 root 真实发生过」取证。锚：`install.sh`（零命中）；`ls .atlas/`；`_support/workflow_dispatch.py:57-137`；`bugs.md:9-70`。
- **[Critical] D｜预算面锚错：真身是 config.yaml 的尝试次数，不是 atlas_check.py 的超时秒数**——病 D 引「预算常量 1800/2400 写在 atlas_check.py」：实核该文件只有 `run()` 子进程超时 1800s（`:290,1105`），2400 在测试 fixture（`QUEUE.md:105` 归档案 11）；案 11 记录的 `FACTORY_TIMEOUT_S` 常量现已 grep 零命中（已重构）。尝试预算真身 = `.atlas/config.yaml` 键 `workflow.max_verify_attempts`（`_support/workflow_causes.py:175-185`，fail-soft 缺省 2，单位=次数）消费于 `scripts/atlas_workflow.py:578-587`（charged≥limit ⇒ rc3 + budget_exceeded）。三个错位：改动面写错文件；「900/1800/2400」秒数单位套在次数门上不通；病 D 前提「全局常量不可调」不成立（已是 config 项，只是无 unit 粒度）。§1.4 的 -48% 实证是「单轮提示词内探索预算」，与「跨轮 rc3 尝试熔断」是两类预算面，类比失当。极简替代：分档对象改 `max_verify_attempts` 的 unit 级覆盖（plan 判档写 task 卡 → dispatch 下发 → workflow 消费），值域按次数重定，实测回填取采纳仓 runs/receipt 数据。锚：`workflow_causes.py:175-185`；`atlas_workflow.py:578-587,21-22`；`atlas_check.py:290,1105`；`QUEUE.md:105`。
- **[Major] A｜「写侧收敛是代码改动」的核心回应失实**——三个写方里两个是 LLM 会话（巡检器 = prompt 驱动会话，`duty-review/README.md:78`「本节 = 巡检 automation prompt 的仓内裁决面」；开发/收口会话同为会话），QUEUE/bugs 日常写盘由会话执行；唯一可改代码的是 `atlas_defer.py`，提案未点名，主力回应实际落回自己否决的「纯条文方案」。次级：快照校验是读-检-写三步仍存交叠竞窗；否决 flock 的「macOS/NFS」理由对本地 git 仓不成立。极简替代：如实重述收敛面 = `atlas_defer.py` 改走通道（真代码改动）+ 会话侧靠条文引导；append 用 O_APPEND 单次 write，定点改写用本地 flock + os.replace。锚：`README.md:16,78`。
- **[Major] B｜升格条件误援引：「不复核不落刀」是在案义务不存在**——`BACKLOG:57` 语境全部是 E2E 运行目录判分载体（results.json/.last-run.json 与 trace 同目录）的物理迁出/保留复核；bugs.md 注入器不是该载体的消费者，条件未触发，假义务拖落刀流程并污染 BACKLOG 记录。极简替代：删 B-2，或改「主动择期复核（非在案义务）」。锚：`BACKLOG-execution-layer.md:57`。
- **[minor] C｜与「互相独立可单独拍板」矛盾 + 硬边界需显式扩容**——C 登记依赖 A append、核销依赖 A 定点改写；A 不采则 C 退化裸 append/整写回到病 A。README §1（硬）限定巡检器可写区三区闭集（`:16,47`），C 加第四区是协议硬边界修改，修稿须把「README §1+§3 同步扩容」列进改动面并让拍板者知晓。极简替代：§2.0 把 C 标注「建议与 A 同批；A 未采时退化为纪律面」。锚：`README.md:16,47`；RFC §2.3 vs §0.5。
- **[minor] 全局｜两处小的写方/留痕失实**——§1.1 称巡检器是 `deferred.json` 写方之一；README §1 限巡检器只写 QUEUE/bugs 两文件，deferred.json 写方是 `atlas_defer.py`（`README.md:16`）。RFC 头声明的评审留痕文件当时尚不存在——按 `skills/atlas-onegate/SKILL.md:77` 双评意见须落盘该路径后再进「已双评·待拍板」状态。锚：`README.md:16`。

**未核项明示**：§1.1 三个并发病例原始记录未逐一回源（仅凭 QUEUE/bugs 现存引用采信）；`duty-review/families.py` 未读（B 若走族过滤，226 行分类逻辑复用度未核）；`max_verify_attempts` 的 install 模板注释是否已文档化未核。

---

## 合流对照表（合流四规则处置）

| # | 合并后意见 | 终级 | A 路 | B 路 | 合流依据 | 处置（详见 RFC §评审记录表） |
|---|---|---|---|---|---|---|
| 1 | D 预算门承载面错绑（计数族 vs 秒级族；真身 max_verify_attempts） | C | C（阻塞性） | C | 定级一致取 C；双命中独立定位（A：两道门混绑+改动面漏 verify 链；B：单位错配+锚过期）→ 升可信度 | RFC §1.4/§2.4 重写，秒级族列非目标 |
| 2 | B 数据流断裂（bugs.md 不进装配集） | C | 未报 | C | 单命中；本会话按四分法自证面独立实核采纳（install.sh 零命中、.atlas/ 无 tasks/ 均复现） | RFC §1.2 重写，B 收窄源仓自举侧 |
| 3 | B 升格条件错绑（BACKLOG:57 指判分载体） | M | M | M | 双命中独立定位同锚 | RFC §2.2 改「不适用声明」 |
| 4 | A 并发原语未闭环 + 写侧收敛失实（LLM 会话非代码） | M | M | M | 双命中独立理由互补（A：过度设计+TOCTOU+合并语义未定义；B：写方归属失实）→ 升可信度 | RFC §2.1 重写：append-only + defer.py 收编 |
| 5 | B 检索键未操作化（族自由文本 vs cause 闭集不同源） | M | M | 未报（但其行粒度批评同向） | 单命中实锚充分；B 路行粒度批评并入 | RFC §2.2 改按环检索 + 同根归纳行 |
| 6 | 案 11 已结案被当作开放案（绕开人在环） | M | M | 未报 | 单命中实锚 `QUEUE.md:105` | RFC §2.4 改新开待拍板案 |
| 7 | 后置措辞未按三态落账 | M | M | 未报 | 单命中；规则层成立 | hook 面挂观察行；申诉通道明确不做；登记列 §3 |
| 8 | 改动面遗漏 `atlas_defer.py` | M | M | M（写方失实同向） | 双命中同向 | RFC §3 补列 |
| 9 | C 依赖声明 + 三区闭集扩容 + 值域封闭/出室判据 | m | m | m | 双命中互补 | RFC §0.5/§2.0/§2.3 补齐 |
| 10 | 病案证据等级与写方归属修正 | m | m | m | 双命中互补（A：病例②降级+快照表述过强；B：deferred.json 写方归属） | RFC §1.1 重写，证据分档标注 |
| 11 | 证伪条件命令形态 + 计数棘轮精确指认 | m | m | 未报 | 单命中实锚 | RFC §2.1–2.4/§3 补齐 |

**真分歧**：无——两路对 B/D 均给出同向选项（修后可落或拆分退回），合并修订后消解，未触发「升级用户」条件。
**合流结论**：两路均「修后通过」；11 组意见全采纳、零驳回；修订后四子方案 A/B/C/D 全部可随批拍板（D 数值须实测回填 + 新开待拍板案后落刀）。
