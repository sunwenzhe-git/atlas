# REVIEW-20261228-02-a · A 路独立评审报告（RFC-20261228-02 r1）

- **评审对象**：`proposals/RFC-20261228-02-solution-parent-requirement-increment.md`（r1 草案）
- **关联决议**：`research/decisions/2026-12-28-RFC-20261228-02-solution-increment-gate.md`
- **关联 issue**：`sunwenzhe-git/atlas#151`
- **评审视角**：A 路（正确性 / 不变式 / 边界 / 安全性，fresh-context 只读）
- **结论**：**修后通过**
- **统计**：Critical 2 / Major 4 / Minor 4（合计 10）

## Findings 汇总

| 编号 | 级别 | 核心问题 | 证据 | 处置状态（r2） |
|---|---|---|---|---|
| A-C1 | Critical | `source.mode="solution"` 快照与执行链路语义未闭合（diff 模式丢失、`implementation_files` 两难、`atlas.solution.yaml` 被追加 Markdown 写坏、`validate_backflow` 拒 `mode != "staged"`、非 blob 检查范围未定） | `templates/bug/record.schema.json:143-169`、`_support/bug_backflow.py:272-283,360-374,412-441,513-522,570-685,720-760,868,1124-1144`、`scripts/atlas_bug.py:52-62,457-467` | r2 已修：冻结 `base`/`head` 编码与 `source.mode="solution"` 全链路语义，YAML 只允许 `action="confirmed"` 且 `_bump_version_and_change` 拒非 Markdown，跳过 `executable_files` 假冲突，前置白名单过滤非 blob，定义 `validate_backflow` 溶液模式行为 |
| A-C2 | Critical | solution 父需求收口与 `RFC-20261228-01` 三处断链（无收口命令、缺 `affected_domains`/`fact_snapshot`、`_parent_closable_ids` 与 `parent_increment_open` 打架） | `scripts/atlas_workflow.py:322-329,2009-2065`、`_support/fact_writeback.py:1579-1658`、`_support/solution.py:4280-4339,4391-4396` | r2 已修：新增 `atlas solution requirement close` 调用 `RFC-20261228-01` 纯核验函数；`_parent_closable_ids` 在存在在途增量时抑制可收口提示 |
| A-M1 | Major | 防伪造 `source.mode="solution"` 存在 `root=None`、`write_record` 与 symlink/空文件绕过口 | `_support/bug_record.py:237,609-614`、`_support/bug_backflow.py:253`、`validators/validate_e2e_index.py:73-84` | r2 已修：单源 `is_solution_root(root)`（拒 symlink 与空/非 federated 文件）；`write_record` 新增 `root` 参数并在 `ready`/`applied` + `mode="solution"` + 空 `implementation_files` 时对 `root is None` fail-closed |
| A-M2 | Major | 漏改 `_support/bug_backflow.py::_safe_document_path`（重复白名单）与 `_doc_files` | `_support/bug_backflow.py:547-559,687-708,816`、`_support/bug_record.py:193-218` | r2 已修：抽出单源白名单 helper（精确等值放行根级 `atlas.solution.yaml`，拒 symlink）供两处共用，`_doc_files` 同步纳入 |
| A-M3 | Major | `atlas solution requirement change|bug` 参数与初始化契约与下游校验器失配（`--related`、`--stage`、`new_record` 签名、`items.md` 口径、`--member-ref` 校验） | `templates/bug/record.schema.json:183-196`、`_support/bug_record.py:276-277,525-558`、`_support/bug_backflow.py:217-223`、`validators/validate_increment_lineage.py:282-294` | r2 已修：改为薄封装复用 `bootstrap_defect` 并列出完整初始化对照表 |
| A-M4 | Major | `solution check` 仅调 `validate_node` 存在容器 symlink 逃逸崩溃、缺 `record.json` 双报、跨节点 `R-NN` 查重盲区、外部 import 路径风险 | `validators/validate_increment_lineage.py:262,319-355,391,425-456` | r2 已修：抽出 `validate_base(root, base)` 含容器/子节点 symlink 检查 + 跨节点查重；错误码去重；跳过 `legacy-material` 的 `record.json` FAIL 并透传 WARN；按 `Path(__file__).resolve().parents[1]` 安全加载 |
| A-m1 | Minor | `record.schema.json:122` 行号错位（实为 `:209`，`allOf` 块 `:202-213`），`shared/solution.md:65`、`bug_record.py:210-212` | 见正文 | r2 已修 |
| A-m2 | Minor | 未点名 `tests/test_bug_record_schema.py:117-124` 断言冲突 | `tests/test_bug_record_schema.py:117-124` | r2 已修 |
| A-m3 | Minor | `REQUIREMENT_LAYER_FAIL_CODES` 当前无消费者，明示 `parent_increment_open` 归属 WARN | `_support/solution.py:3615-3620` | r2 已修 |
| A-m4 | Minor | CLI 双入口措辞收敛为 `change`/`bug`、`validate_bug_ledger.py` 与 `shared/solution.md:179` 遗漏 | `validators/validate_bug_ledger.py:216-218,245`、`shared/solution.md:179` | r2 已修 |

## 核验通过项

- `_solution_root_reject` 继续拒绝 solution 根 `plan`/`run`、父 base 保持 `初始需求`、单仓 `staged`/`range` 仍强制 `implementation_files`。
- `tests/test_bug_backflow.py:917` 与 `tests/test_bug_record_schema.py:46` 机制核验完备。
- `validate_node` 不依赖 `layout`，可直接复用。
- `atlas_change.py` 薄封装 `atlas_bug.py`，改一处覆盖两入口。

---

## r2 聚焦复评结论

- **结论**：**修后通过**（r1 全部 10 条已闭合；新发现 R2-M1 + 3 Minor，已全部合入 r2）
- **R2 处置**：
  - `R2-M1`（Major）：`documents[].after_sha256` 实时磁盘核验仅限跃迁/写回/活跃期执行，静态 `validate_record` 不回溯比对当前磁盘（避免历史 `CHG-01` 被 `CHG-02` 合法修改永久打红）。
  - `R2-m1`（Minor）：明确 `solution_files` 仅作内存哈希计算输入，不落盘写入 `record["source"]`。
  - `R2-m2`（Minor）：明确 `close --apply` 核验通过后调 `merge_change_into_base` 幂等并入 `change/items.md` 新增条目。
  - `R2-m3`（Minor）：`not_applicable` 行号修正为 `:223-232`。
