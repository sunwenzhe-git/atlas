# REVIEW-20261228-01-a · A 路独立评审报告（RFC-20261228-01 r1）

- **评审对象**：`proposals/RFC-20261228-01-base-requirement-rewrite-merge.md`（r1 草案）
- **关联决议**：`research/decisions/2026-12-28-RFC-20261228-01-base-rewrite-merge.md`
- **关联 issue**：`sunwenzhe-git/atlas#150`
- **评审视角**：A 路（正确性 / 不变式 / 边界 / 安全性，fresh-context 只读）
- **结论**：**修后通过**
- **统计**：Critical 2 / Major 5 / Minor 4（合计 11）

## Findings 汇总

| 编号 | 级别 | 核心问题 | 证据 | 处置状态（r2） |
|---|---|---|---|---|
| A-C1 | Critical | `merge_change_into_base` 返回 `status="conflict"` 与现有异常驱动契约断层，可能导致域已写盘不回滚甚至仍推进 `已收口`；预检未前置到 `:1705-1727`；`sync_closed_changes_into_base` 吞掉冲突 | `_support/fact_writeback.py:1053-1085,1707-1725,1855-1865,1909-1929`、`scripts/atlas_workflow.py:2038-2049` | r2 已修：前置写域前预检返回 `status="conflict"`，写域后纵深复核并 `rollback()`，`sync_closed_changes_into_base` 冲突入 `errors[]` |
| A-C2 | Critical | 多重/冲突/畸形/围栏内 marker 处理未定义，且 git 索引侧 `_indexed_merge_changes` 未核验 `sha256`；未暂存 `base_doc` 提示断裂 | `_support/fact_writeback.py:232-252,1088-1123,1145-1175` | r2 已修：`strip_fences` 后单源解析，多重/畸形 fail-closed，索引 blob 同步校验 `sha256`，预检提前提示 `git add` |
| A-M1 | Major | `change_doc_sha256`「规范化字节」未定义（CRLF 漂移）；缺失映射空哈希掩盖损坏；未明示仅绑定 `requirement.md` | `_support/fact_writeback.py:62-66,130-134,976-990` | r2 已修：冻结精确算法（统一 LF + 剥离 `**状态**`/`**fact_snapshot**` 块），缺失/symlink/非法 UTF-8 fail-closed，显式仅绑定 `requirement.md` |
| A-M2 | Major | AC 提取正则 `AC-[A-Z0-9]+-\d+` 与 `prd_tables.py:21` 单源分裂且无词边界；排除逻辑反转会强留 `retire` 的旧 AC；未剥围栏；比对基面未指明内存态 `new_items_text` | `_support/prd_tables.py:21`、`_support/fact_writeback.py:448-451` | r2 已修：复用 `AC_ID_RE` + 边界 + `strip_fences` + `parse_domain_deltas`；修正 `retire`/替换前排除逻辑；核验内存态 `new_items_text` |
| A-M3 | Major | 新变更借 `## 变更 <CHG-id>` 手工节可跳过 `sha256` 校验；`_change_heading_present` 未剥围栏；存量已收口无节无 marker 节点行为未定义 | `_support/fact_writeback.py:947-948,1949-1964` | r2 已修：手工节自动补裸 marker 仅限存量 `已收口` 回填；`_change_heading_present` 走 `strip_fences`；兄弟节点错误隔离不回滚 |
| A-M4 | Major | `validate_increment_lineage.py` marker 解析应单源复用并剥围栏，明确不复核 `sha256` 的边界 | `validators/validate_increment_lineage.py:27-31,106`、`shared/gates.md:68` | r2 已修：单源导出 `extract_merged_change_markers` 供 validator 导入；明确冲突/畸形不放行，哈希比对归收口/同步门 |
| A-M5 | Major | 与 RFC-20261228-02 存在执行入口衔接缺口（solution 不跑 `finish`） | `_support/fact_writeback.py`、`scripts/atlas_workflow.py:1861-1870` | r2 已修：导出无 git-stage 副作用的 `verify_change_merged_into_base(base_dir, change_dir)` 供 solution `close` 复用；明确 `work/变更请求.md` 不参与 AC 提取 |
| A-m1 | Minor | `_merge_record_plan` 与 `apply-attempts.jsonl` 记账语义（`merged` vs `verified` vs `owned_files`）未明确 | `_support/fact_writeback.py:1021-1027,1126-1142` | r2 已修 |
| A-m2 | Minor | 严格 UTF-8 解码、先内存后写盘顺序、CRLF 策略未显式锁定 | `_support/fact_writeback.py:993-1020`、`tests/test_fact_writeback.py:1941` | r2 已修 |
| A-m3 | Minor | 行号引用偏差及死代码 `_change_body_for_merge`/`_prepare_merged_body`、遗漏 10+ 存量测试与 `shared/gates.md:68` | `_support/fact_writeback.py:803-855,951-1050`、`rings/facts/reference.md:607,622,625`、`tests/test_fact_writeback.py` | r2 已修 |
| A-m4 | Minor | 结构化冲突返回 dict schema 未冻结 | RFC §2.1 #4 | r2 已修 |

## 核验通过项

- 问题真实性与定位正确，不内嵌 LLM、不建第三份建议合并稿、不设 `--legacy-append` 双轨旗标。
- 存量裸 marker 向后兼容，不新增全仓门对旧资产必填前置。
- `_support/workflow_finish.py:1250-1274` 已支持 `status="conflict"` / `change_merge_precheck_failed` 映射。
- 保留 symlink 防护与 `archive` 只读保护。
- 跨 RFC 方向无根本矛盾。

---

## r2 聚焦复评结论

- **结论**：**通过**（r1 全部 11 条已闭合；无阻断性漏洞）
- **残留项（非阻断）**：`MERGED_CHANGE_ANY_RE` 按目标 `<CHG-id>` 局部匹配（已合入 r2）、`change_doc_sha256` 复用 `_snapshot_span`、`required_from_add` 定义已补。
