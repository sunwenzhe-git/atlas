# REVIEW-20261228-02-b · B 路独立评审报告（RFC-20261228-02 r1）

- **评审对象**：`proposals/RFC-20261228-02-solution-parent-requirement-increment.md`（r1 草案）
- **关联决议**：`research/decisions/2026-12-28-RFC-20261228-02-solution-increment-gate.md`
- **关联 issue**：`sunwenzhe-git/atlas#151`
- **评审视角**：B 路（最小性 / 契约一致性 / 可落地 / 测试与门覆盖，fresh-context 只读）
- **结论**：**修后通过**
- **统计**：Critical 2 / Major 5 / Minor 5（合计 12）

## Findings 汇总

| 编号 | 级别 | 核心问题 | 证据 | 处置状态（r2） |
|---|---|---|---|---|
| C1 | Critical | `_support/bug_backflow.py` 对 `source.mode="solution"` 链路缺口与 YAML 写坏风险 | `_support/bug_backflow.py:278,369,434-435,469,517,547-553,573,656-677,687-702,720-763,1124-1126`、`scripts/atlas_bug.py:52-62` | r2 已修 |
| C2 | Critical | `source.mode="solution"` 防伪造门在 `write_record` 与 `root=None` 上失效，及 `documents[]` 空转判据缺失 | `_support/bug_record.py:196,609-610`、`_support/bug_backflow.py:253` | r2 已修 |
| M1 | Major | 必破 `tests/test_bug_record_schema.py:118-125`，且 Draft 2020-12 `allOf` 片段未定形 | `tests/test_bug_record_schema.py:46,118-125`、`templates/bug/record.schema.json:114-126,134-141` | r2 已修：给出精确 Draft 2020-12 `allOf` 规则片段并列必改测试 |
| M2 | Major | `create_requirement_increment` 与 `bootstrap_defect` 分叉重复，CLI 参数语义冲突 | `_support/bug_backflow.py:194-269`、`validators/validate_increment_lineage.py:272-274`、`_support/bug_record.py:274-279` | r2 已修：薄封装复用 `bootstrap_defect`，固定 `change`/`bug` 子命令与参数契约 |
| M3 | Major | `validate_requirement_layer` 只调 `validate_node` 漏容器 symlink/跨节点查重且缺 `record.json` 双报 | `validators/validate_increment_lineage.py:307-309,319-350,391,404-406,421-449` | r2 已修：抽出 `validate_base(root, base)` 复用 |
| M4 | Major | 与 `RFC-20261228-01` / `fact_writeback.py` 收口推进及 `_parent_closable_ids` 告警衔接缺失 | `scripts/atlas_workflow.py:2009`、`_support/solution.py:4278-4338` | r2 已修：新增 `atlas solution requirement close` 并更新 `_parent_closable_ids` |
| M5 | Major | 未披露 `lock --update` 被新 FAIL 码连带阻断的行为变化 | `scripts/atlas_solution.py:669`、`_support/solution.py:3799-3800` | r2 已修：§2.1 #5 与 §2.3 显式声明 |
| m1 | Minor | 漏列联动文件清单（`bin/atlas.js`、`scripts/atlas_solution.py:1-16`、`shared/layout.md`、`shared/single-source.md`、`shared/gates.md:67-69,75`、`docs/map/*`、`validators/validate_bug_ledger.py`、测试） | 见正文 | r2 已修 |
| m2 | Minor | §3 误引 `install.sh`（实为 `install.py:1318`） | `install.py:1318` | r2 已修 |
| m3 | Minor | CLI 冗余表达及 §2.3 缺「长期维护成本」 | RFC §2.1 #2 / §2.3 | r2 已修 |
| m4 | Minor | 未声明仅校验 `requirements[]` 登记的父需求目录 | `_support/solution.py:4382` | r2 已修 |
| m5 | Minor | §4 验证命令清单未涵盖 `test_validate_increment_lineage.py` / `test_validate_bug_ledger.py` / `test_bug_workflow_integration.py` 等 | RFC §4 | r2 已修 |

## 核验通过项

- 决议记录 `decision_record_check.py` `[PASS]`（0 违规）。
- 无未登记后置措辞、无业务上下文残留。
- 现状取证主要行号与仓库实际一致。
- `tests/test_bug_backflow.py:917` 可原样保持。

---

## r2 聚焦复评结论

- **结论**：**通过**（r1 全部 12 条已闭合；4 条细项注记已合入 r2）
- **细项对齐**：`verify_change_merged_into_base` 跨 RFC 符号一致；`solution_files` 不落盘写入 `record["source"]`；`not_applicable` `:223-232` / `test_bug_record_schema.py:118-125` 行号修正；命名改 `is_federated_solution_root` 避开 `_support/solution_e2e.py:47` 的宽松正则版 `is_solution_root`。
