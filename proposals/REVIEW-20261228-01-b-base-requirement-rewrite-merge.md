# REVIEW-20261228-01-b · B 路独立评审报告（RFC-20261228-01 r1）

- **评审对象**：`proposals/RFC-20261228-01-base-requirement-rewrite-merge.md`（r1 草案）
- **关联决议**：`research/decisions/2026-12-28-RFC-20261228-01-base-rewrite-merge.md`
- **关联 issue**：`sunwenzhe-git/atlas#150`
- **评审视角**：B 路（最小性 / 契约一致性 / 可落地 / 测试与门覆盖，fresh-context 只读）
- **结论**：**修后通过**
- **统计**：Critical 2 / Major 5 / Minor 5（合计 12）

## Findings 汇总

| 编号 | 级别 | 核心问题 | 证据 | 处置状态（r2） |
|---|---|---|---|---|
| C-1 | Critical | `change_doc_sha256` 未排除收口门原地改写的 `**状态**` / `**fact_snapshot**` 行 ⇒ 每次收口后必然自撞 `base_merge_source_stale` | `_support/fact_writeback.py:1851-1856,1894,1915,1932-1935,1952` | r2 已修：哈希前统一 LF 并剥离 `**状态**` 与 `**fact_snapshot**` 块 |
| C-2 | Critical | `run_closeout_gate` 预检返回 `status="skipped"`、主路径不检查 `status="conflict"`，协议未闭合 | `_support/fact_writeback.py:1705-1727,1915-1929,1930-1940,2012-2025` | r2 已修：预检直返 `status="conflict"` + 结构化字段，主路径防御回滚，`sync_closed_changes_into_base` 冲突入 `errors[]` |
| M-1 | Major | AC 正则分裂且误拦 `retire` 场景，未剥围栏 | `_support/prd_tables.py:20-21`、`rings/facts/reference.md:576` | r2 已修：复用 `AC_ID_RE` + `strip_fences` + `parse_domain_deltas` |
| M-2 | Major | 漏列耦合契约/提示/代码/地图文件（`rings/facts/reference.md` 多处、`shared/layout.md:38`、`shared/single-source.md:11,76`、`shared/gates.md:66,68`、`skills/atlas-change/SKILL.md:51`、`_support/workflow_plan.py:1930,1953`、`scripts/atlas_workflow.py`、`docs/map/*`、死代码清理） | 全仓 grep | r2 已修：全部补入 §3 |
| M-3 | Major | 漏列 10+ 依赖自动追加的 `tests/test_fact_writeback.py` 用例；未明确 M395/M411 演进与 `sync_artifacts.py` 三层联动 | `tests/test_fact_writeback.py:523-2185`、`shared/gates.md:66,93` | r2 已修：完整测试迁移清单 + M395/M411/新钉说明 + `sync_artifacts.py` |
| M-4 | Major | 手工 `## 变更 <CHG-id>` 兼容分支可绕过 `sha256`，且 `manual_detected` 未上抛 `gate["findings"]` | `_support/fact_writeback.py:998-1002,1915-1928` | r2 已修：仅存量 `已收口` 回填生效，提示透出 `gate["findings"]` |
| M-5 | Major | `_indexed_merge_changes` 索引哈希核验与 marker 解析单源化、围栏剥离未写清 | `_support/fact_writeback.py:1104`、`validators/validate_increment_lineage.py:106` | r2 已修 |
| m-1 | Minor | `RFC:52` 含未登记后置措辞 WARN「后续」 | `atlas_defer.py report --unregistered` | r2 已修：改为「建议将该历史变更节语义重写为通顺最新事实」 |
| m-2 | Minor | §1.2 多处行号小偏差 | `_support/fact_writeback.py`、`rings/facts/reference.md` | r2 已修 |
| m-3 | Minor | §2.3 T3 未说明升级后在途变更节点行为变化 | RFC §2.3 | r2 已修 |
| m-4 | Minor | marker 正则 `(?P<id>[^\s>]+)` 边界偏宽可能吞末尾 `--` | RFC §2.1 #3 | r2 已修：收紧为 `(?P<id>[^\s>-]+(?:-[^\s>-]+)*)` |
| m-5 | Minor | §2.2 与 §4 pytest 命令口径不统一 | RFC §2.2 / §4 | r2 已修 |

## 核验通过项

- 决议记录 `decision_record_check.py` `[PASS]`（0 违规）。
- `deferred.scan_added` 门 `hits: []`。
- RFC 模板必备项齐全，无多余抽象与双轨。

---

## r2 聚焦复评结论

- **结论**：**通过**（r1 全部 12 条已实质闭合；0 Critical / 0 Major）
- **残留 Minor（已顺手合入 r2）**：N-1 `required_from_add` 定义已补；N-2 `后续重跑` → `再次重跑` 已改。
