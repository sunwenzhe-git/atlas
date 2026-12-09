# L1 · 语义透镜子系统

> 子系统 #4 / 上级地图:[index.md](index.md) / 锚定版本:见 index.md 锚定版本行
> 一句话:**轻量语义透镜(Scope-Aware FRAS)辅助层 + 两个上层消费者(影响面候选面 / 收口对账)**。外部 AST 图谱已退役(D202),`_graph.py` 收敛为「读两级 cognition.fras 业务说明、反向一跳反查」的极简辅助层。

## 它不是什么

- 不依赖任何外部引擎:cgc/FalkorDB 引擎、容器依赖与 cgc 兼容 shim 已全部清除(D202 supersedes D77/D78;shim 段面 2026-12-08 删除),零外部依赖恒成立。
- 不是适配器本体:`_graph.py` 不被 `stack-profile.adapters` 解析;`graph` 段已移除——检测到顶层段即 FAIL + 删除修法(`validators/validate_stack_profile.py:223`),不再有合法声明形态。
- 不做影响面语义判断:反查给的是 R 边单跳候选(advisory 基准),不替代 agent 语义判断;透镜行本身由 AOCI 管线/人工增量维护,atlas 只读不产。

## 文件清单

| 文件 | 行数 | 角色 |
|---|---|---|
| `adapters/_graph.py` | 91 | 透镜辅助层:FRAS 行解析 / 反向一跳 |
| `scripts/impact_report.py` | 183 | 消费者①:aoci_candidates 候选面 + not_ready 三态 |
| `scripts/impact_reconcile.py` | 473 | 消费者②:预测集 ⇔ 实际 diff 双向对账 |

配套契约:`shared/stack-profile.md` §2(`graph` 段移除横幅)与 §3.6(透镜接触面);impact 对账门行见 `shared/gates.md`。落点纪律不变:中间产物落项目根 `.adapter-out/`(运行态,接线第 5 触点自动追加 gitignore)。

## 核心机制

### 1. 两级透镜行(输入,atlas 只读)

`.atlas/spec/structure/global/cognition.fras`(跨切面共享基础设施:axios/auth/hooks/router 等)与 `.atlas/spec/structure/current/<域>/cognition.fras`(业务域内),另兼容仓根 `aoci.code.txt`。紧凑行格式 `路径[TAG]: F:… | R:code:x.py,… | A:… | S:…`,`read_cognition_fras`(`adapters/_graph.py:50`)解析;只 R 边参与反查。生产在 atlas 环外(AOCI 管线/人工增量维护);单源分工:apis/models 维持实体事实,FRAS 专管穿透拓扑(R)与防改崩硬约束(S)。

### 2. 反向 1-hop 反查(唯一的图查询)

`reverse_1hop_callers`(`adapters/_graph.py:64`):扫全部透镜行,收集 R 边指向目标文件集的源文件,排序去重返回。单跳、path 级、无深度展开——「一跳就停」是刻意保守:多跳传递面归 agent 语义判断,机器只给证据不替人拍板。

### 3. 影响面候选面(消费者①)

`main()`(`scripts/impact_report.py:140`)主流程:收种子/触达集 → 反查一跳 → **aoci_candidates 独立字段**(`scripts/impact_report.py:153`),单层 L1,不进 predicted 对账集(gates.md:57 口径)。无透镜 ⇒ exit 3 `not_ready`(`scripts/impact_report.py:158`),影响面基准退化为需求卡声明集;`backend: scope_aware_fras`(`scripts/impact_report.py:163`)如实标记新口径。

### 4. 收口对账(消费者②,不变)

`impact_reconcile.py`:预测集 ⇔ 实际 diff 双向差集,漏报/多报/基准漂移 ⇒ WARN 逐文件指名,不得静默对账;台账 `impact-reconcile.json` 无条件落盘,miss 升 FAIL 观察窗(D79④)。

## 对外接口(谁咬它)

| 消费方 | 触点 |
|---|---|
| apply 影响面推导 | 先读 impact 报告再做语义判断;无透镜 = not_ready 如实记录 |
| `_support/recall.py`(结构召回) | `_graph` 直连消费:`read_cognition_fras(_line)` 解析两级透镜行 |
| validate_stack_profile | `graph` 段退役拒收(声明即 FAIL + 删除修法) |
| atlas_check | 不调透镜;只读 `.adapter-out/` 同址产物 |
| 收口流程 | reconcile 对账门(`shared/gates.md:57`) |

## 显式盲区

- 透镜行的 R 边语义机器不判:漏写 ⇒ 反查漏报,靠 reconcile WARN 兜底;S 约束暂无机器消费面(执行层立项时按消费面反推)。
- 透镜行覆盖度无门:维护多少反查多少,不维护就 not_ready——诚实缺省,不是缺陷。

## 演化锚(为什么长这样)

| 决策/事实 | 内容 |
|---|---|
| 图谱批 0(2026-10-05) | 薄后端厚自有 / 用前现刷 / 只走 CLI / 确定性四大共识(shim 时代遗产) |
| D78(2026-10-15) | 前端 JSX 调用边为零的实测与分通道口径——后成 D202 退役的直接证据 |
| D202(2026-11-19) | cgc/FalkorDB 退役;两级 FRAS 透镜 + aoci_candidates 立项(supersedes D77/D78) |
| 退役收尾(2026-12-08) | cgc 兼容 shim / `graph:` 段面 / routes 双通道与出厂测试存量预算一并删除——退役三件套的文件面收口 |

## 讲述时的三个抓手

1. **退役 ≠ 删子系统**:换的是「图的来源」——从外部 AST 引擎换成仓内业务说明;消费者与对账门原样保留。
2. **诚实三态**:没有透镜行就 not_ready,预测集退化声明集——「不预填、不装有」的又一实例。
3. **一跳就停**:反查只给候选,多跳语义归 agent——机器给证据、人做判断的分工样板。
