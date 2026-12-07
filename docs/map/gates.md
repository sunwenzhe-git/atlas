# L1 · 门禁与校验子系统

> 子系统 #8 / 上级地图:[index.md](index.md) / 锚定版本:见 index.md 数字快照(2026-10-24)
> 一句话:**「每道机器门都要真的会咬」的执行体系**——〔数:校验器文件=23〕 个校验器 + 1 个编排器 + 1 本门册总账 + 变异证明协议 + 〔数:出厂测试文件=128〕个出厂测试文件。判据分散在各校验器实现,编排器只聚合不改判。

## 设计三律(门册元规则,`shared/gates.md:3-9`)

1. **注册义务**:不在 `gates.md` 登记表 = 不存在。新增自动门先登记再上线。
2. **假绿测试义务**:每道门必须配「喂坏输入必红」的证明(M 系「用坏数据试门」),补不齐登记为缺口,不得留空装作有。
3. **响亮原则**:坏输入必须显式失败或显式 SKIP + 原因。**静默继续 = 门失效**。

## 文件清单

| 文件 | 角色 |
|---|---|
| `scripts/atlas_check.py`(1591 行) | 统一检查入口 / 编排器(**只聚合,不改判据**) |
| `validators/`(〔数:校验器文件=23〕 器) | 判据本体,每器一行输出 |
| `shared/gates.md`(216 行) | 门登记总账:六列(门 / 对账平面 / 查什么 / **不查什么** / 预算 / 假绿测试等级);§4.1 另有无门约束登记(不参与门计数) |
| `scripts/mutation_proof.py`(155 行) | 变异证明工具:把缺陷放回去看门红不红,还原须逐字节一致 + 报告须含注入 diff |
| `tests/`(105 文件) | 出厂测试套件(`check-all.py --only atlas` 全绿为出厂条件) |

## 编排器 atlas_check 的结构

调用:`python3 .atlas/scripts/atlas_check.py [--root .] [--page <slug>] [--fast] [--json]`。一门一行 `ok|FAIL|WARN|SKIP|N/A <名称> <摘要>`;任一 FAIL ⇒ 退出码 1,WARN 不影响退出码(`scripts/atlas_check.py:1-22`)。

### 四态语义(`3509 §B110`)

`SKIP` = 未走到 / 前置未声明(**不是通过也不是失败**,必须带原因)≠ `WARN`(过期/提醒,不置红)≠ `FAIL`(硬阻断)≠ `ok`。生成物门三态:未就绪(SKIP)≠ 生成物过期(WARN)≠ 生成失败(FAIL)。

### 门行全景(`main()`,`scripts/atlas_check.py:1484`)

| 门行 | 实现 | 一句话判据 |
|---|---|---|
| 〔数:校验器=23〕 个 validate_* | `check_validators` :378 | 逐器调用,一门一行;前置文件缺失 ⇒ SKIP(`scripts/atlas_check.py:87` `_gate_preconditions` 定义 〔数:前置SKIP器=15〕 器的三态前置) |
| 对齐测试(.atlas/tests) | `scripts/atlas_check.py:484` `check_factory` | 装配副本跑 pytest;目录不存在 = 装配未含测试(F53 三形态 SKIP) |
| 生成物最新 | `scripts/atlas_check.py:553` `check_generated` | gen_e2e_scripts 干跑 diff;exit 3 = not_ready SKIP |
| 审查报告形态 | `scripts/atlas_check.py:619` `check_review_report` | 最新 E2E 审查报告复算(validate_review_report 单源) |
| 执行串行 | `scripts/atlas_check.py:523` `check_serial_execution` | 运行器配置必须 `workers: 1` + `fullyParallel: false`(D115) |
| 结构漂移 | `scripts/atlas_check.py:669` `check_drift` | 只读 `.adapter-out/_drift.json` 标记,不做二次判定 |
| 装配版本 | `scripts/atlas_check.py:779` `check_version` | `.atlas/VERSION` 摘要戳 + `.atlas/MANIFEST.json` 逐文件基线 ⇔ 当前源包重算(D145);历史坏戳单列根因级 WARN |
| 写面残留 | `check_write_claims` :612 | glob 未释放 claim ⇒ WARN 指名(提醒面,不是门禁) |
| 消融残留 | `check_ablation_residue` :642 | 项目外 active/marker/manifest ⇔ 当前项目;健康 active=ok+剩余,异常=WARN,永不 FAIL;只读不还原 |
| E2E 真跑 | `check_e2e` :733 | 单段执行:TCP 探活 → e2e.reset → 运行器可解析性判据 → 浏览器就绪探针 → 真跑;结果 JSON 供控制台/失败留证 |
| 后置登记 | `check_deferred_registration` :1033 | 本次新增 proposals/docs 文本 ⇔ 账本;后置措辞无同行 `DEF-` 引用（或 id 不在账本）⇒ FAIL;非 git ⇒ SKIP |

**辅助机制**:失败详情落 `.atlas/runs/last-check-error.log`(全绿轮自动清);每轮观测事件追加 `.atlas/runs/check-events.jsonl`(门名/状态/耗时,**观测面不参与判定**);成功真跑写 `.atlas/runs/e2e-summary.json`(带 git_head/dirty 溯源)。

## 〔数:校验器=23〕 个校验器(判据本体)

| 校验器 | 对账平面 | 核心判据 |
|---|---|---|
| `validate_stack_profile` | 项目声明 ⇔ 共享契约 §2 | 字段契约 / origin 枚举 / graph 段 / app_login 三态 |
| `validate_structure` | structure 产物 ⇔ 环契约 | `_meta.json` 形态 / routes 语义列留空 WARN / D 类接线态 / adapter_gaps 可见化 |
| `validate_prd` | PRD 产物 ⇔ 环契约 | 功能→规则→AC 链路 / 域间依赖 mermaid 实线边对账 / 变更记录 5 列 |
| `validate_testids` | testid 应然(分片)⇔ 实然(源码) | 按页双向集合相等;模板字面量展开;应然落点分档;父仓模式显式 N/A（成员命名空间隔离，`RFC-20261108-02`） |
| `validate_e2e_index` | 索引 ⇔ 分片 ⇔ 契约 | 结构门 + 有意义门 + seed×models + AC 反向覆盖 + AC×覆盖维度（表头名定位，`RFC-20261103-08`；未采信表诊断，`RFC-20261105-01`）+ 文案齐套（`#74`：PRD 文案规范表 ⇄ 分片文案断言差集，漏断言 ⇒ WARN 纪律面）；父仓模式：未初始化 WARN / 已声明 `case_ids` 缺索引 FAIL、`成员依赖` 必填、`关联AC` 按定义行（`RFC-20261108-02`） |
| `validate_e2e_mocks` | 打桩声明 ⇔ mock 契约 | mock 段形态矩阵 |
| `validate_backend_abi_v2` | 后端测试执行结果 ⇔ PRD AC | manifest + execution 契约 / 无主 AC / 覆盖与维度净减 / waiver 债务 / 退出码 0·1·2·3（ABI v2.1） |
| `validate_design_exemptions` | 设计档案豁免 ⇔ 工具配置 | 双向集合相等(单侧漂移 = 半遮蔽) |
| `validate_adr` | ADR ⇔ MADR 契约 | 编号唯一 / 演进链闭环 / 章节完整 |
| `validate_walkthrough` | 走查门声明 ⇔ 凭据 | 三问第 2 问「是」⇒ 域级 PRD 须有 `> 已确认:日期` 行 |
| `validate_increment_lineage` | 增量节点落点 ⇔ 关联 ⇔ 谱系 | 批 1–4 FAIL 闭合：落点/归属/base 状态/ID/items/类型容器/旧顶层清单；候选态 base 挂增量、关联不一致、缺台账、items 计数不符、容器交叉/symlink 均 FAIL；旧顶层节点与旧来源材料仍 WARN（豁免签认只标注不升级） |

**门册 2.1 行的「不查什么」列与判据列同等重要**——每道门的显式盲区都写在那里,讲述时这是「我们知道门守不到哪」的诚信面。

## 变异证明协议(治「假门禁」)

流程四段(治「门会不会咬」):**注入坏输入 ⇒ 门必红 ⇒ 还原逐字节一致 ⇒ 复绿**;报告须含注入 diff(2026-10-17 立:无它则「反向破坏的是不是自述那一处」不可独立复现——M88 夹具教训)。工具 `scripts/mutation_proof.py` 不承载判据,钉子全部登记在门册右列(编号已至 〔数:变异编号上限=M300〕)。

同族的「可执行性判据本体」纪律(D101/DR4):可执行/可用类前置判据必须 ① 真跑一次功能性探针 ② 有反面包(「东西在但用不了」必须红) ③ 失败原因不被吞。同族复发两轮才立此行(#1 恒绿门 / #24 路径存在当充要)。

## 三态前置表 `_gate_preconditions`(`scripts/atlas_check.py:87`)

〔数:前置SKIP器=15〕 个校验器声明了「前置文件缺失 ⇒ SKIP」（清单单源 = `scripts/atlas_check.py` `_gate_preconditions`，AST 实收——散文枚举曾漏 task_card，改派生）：〔数:前置SKIP清单=stack_profile/structure/design_exemptions/e2e_mocks/backend_abi_v2/adr/task_card/migration/incident/docs_governance/runtime_topology/contracts/receipt/calibration/deferred〕。**SKIP 是合法降级不是放行**——文案必须带「未就绪,非失败」与出路。

## 显式盲区

- 判据语义对错(「是」判得对不对、断言异源与否)——归独立审查与人。
- `gates.md` 表格列数完整性曾是零门覆盖(批量改表漏 `|` 无门发现),后补入 `test_canonical_consistency`。
- 契约正文的**语义自洽**机器判不了(代码与契约陈述级分叉,只有人看得到——F32 实例)。

## 演化锚

| 事实 | 内容 |
|---|---|
| `3509 §B68` | 「6 条命令收成一条」——atlas_check 诞生动机 |
| `3509 §B110` | 四态语义定形(SKIP ≠ 通过 ≠ 失败) |
| `3509 §B114` | 取证等级五档(出厂级/待复核/真跑级/从未红过) |
| D79(2026-10-15) | 真跑级逐格纪律:无咬合证据不得预填 |
| D101/D124 | 运行器判据本体(可导入性)/ 浏览器就绪探针 |
| D145(2026-10-23) | MANIFEST 逐文件装配基线(配对校验先行) |
| D211(2026-11-24) | 需求条目三类增量:类型/基线关联/归档回落/跨根冒领拒绝/类型收口(WARN 纪律面) |
| M 系编号 | 已至 〔数:变异编号上限=M300〕,全部登记在门册右列 |

## 讲述时的三个抓手

1. **门会咬是证明出来的,不是宣称出来的**:每道门都有「喂坏输入必红」的「用坏数据试门」,而且证明本身也有纪律(注入 diff + 逐字节还原)。
2. **四态纪律**:永不当绿灯放行——前置没就绪就明说 SKIP 并带原因,真红假红严格分流(靶场不可达 ≠ 用例失败)。
3. **「不查什么」写进总账**:每道门自带显式盲区声明,诚信面与判据面同权重。
