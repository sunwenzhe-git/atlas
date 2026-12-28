# RFC-20261228-02 · solution 层显式支持父需求增量（`changes/` / `bugs/` + 文档面回推 + 谱系校验，r2）

> 提案编号：`RFC-20261228-02`（r2，已按 A/B r1 双评修订，待复评与维护者拍板）
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：草案 (Draft) · **已双评 r2 收敛（0 Critical；R2-M1 已修）· 待维护者拍板（禁止落实现代码）**
> 关联 issue：`sunwenzhe-git/atlas#151`（`tool-semantic`，§15 类别 4）
> 依赖提案：`RFC-20261228-01`（父需求变更收口复用其 `verify_change_merged_into_base` 纯核验函数）
> 演进车道：**慢车道**（`shared/solution.md`、`shared/layout.md`、`shared/single-source.md`、`shared/gates.md`、`_support/solution.py`、`_support/bug_record.py`、`_support/bug_backflow.py`、`validators/validate_increment_lineage.py`、`scripts/atlas_solution.py`、`scripts/atlas_bug.py`、`templates/bug/record.schema.json`、`bin/atlas.js`、`tests/`）
> 影响范围：核心契约 (`shared`) | 共享内核 (`_support`) | 校验器 (`validators`) | 脚本工具 (`scripts`) | 模板 schema (`templates`)
> 评审留痕：`proposals/REVIEW-20261228-02-a-solution-parent-requirement-increment.md` / `proposals/REVIEW-20261228-02-b-solution-parent-requirement-increment.md`（r1 均「修后通过」，已逐条合入 r2）
> 决议记录：`research/decisions/2026-12-28-RFC-20261228-02-solution-increment-gate.md`

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）
* **规则 / 环节**：`shared/solution.md`、`_support/solution.py::validate_requirement_layer`、`scripts/atlas_workflow.py::_solution_root_reject`、`_support/bug_record.py::validate_record`、`_support/bug_backflow.py`、`templates/bug/record.schema.json`、`scripts/atlas_bug.py`。
* **触发时机**：多仓方案根仓（含 `atlas.solution.yaml`）的父级完整需求 `<solution assets>/requirements/<REQ-id>/` 发生范围、规则或事实变更/缺陷时。
* **具体行为**：`layout` 契约允许 `<base>/changes/<CHG-id>/` 与 `<base>/bugs/<BUG-id>/` 表达需求增量，但 solution 层没有对应的创建/回推/收口命令，也不在 `solution check` 校验父需求增量；`atlas workflow plan`/`run` 在 solution 根直接拒绝（避免在父仓建 `.atlas/tasks`），`record.json` 的 `ready`/`applied` 又无条件要求 `source.implementation_files` 非空（而方案层通常只有 `atlas.solution.yaml` / `product/facts/*` / `product/requirements/*` / `product/e2e/*` 文档 diff，无应用代码 diff）。维护者只能手改父 `requirement.md` 或手拼台账，`changes/`/`bugs/` 落点与 `work/` 失控。

### 1.2 客观证据与日志 (Minimal Evidence)
```text
shared/solution.md:65,179               父仓完整需求落 <solution assets>/requirements/<REQ-id>/（初始需求）；solution 根不建 .atlas/tasks
_support/solution.py:3615-3620          REQUIREMENT_LAYER_FAIL_CODES（当前全仓无消费者）
_support/solution.py:3766-3794          validate_requirement_layer 强制父需求类型为「初始需求」，不检查父落点下 changes/ 与 bugs/
_support/solution.py:4280-4339,4382-4396 _parent_closable_ids 未检查在途增量；check_solution 仅在 requirements 非空时校验
scripts/atlas_solution.py:669           lock --update 调 requirement_layer_errors(root, data)，被所有 FAIL 码阻断
scripts/atlas_workflow.py:322-329       _solution_root_reject 在检测到 atlas.solution.yaml 时拒绝 plan/run（exit 2）
_support/bug_record.py:25,210-212,483-490,609-614  SOURCE_MODES=("staged","range")；白名单无 atlas.solution.yaml；applied 强制 implementation_files；write_record 未传 root
_support/bug_backflow.py:194-269,272-283,360-374,412-441,469,513-522,547-559,570-685,687-708,720-763,1124-1144
                                        bootstrap_defect 已存在；_safe_document_path 重复白名单；二元 staged/range 假设；_bump_version_and_change 向非 MD 追加表格；validate_backflow 硬拒 mode != "staged"
templates/bug/record.schema.json:143-169,202-213  source 闭集键（base/head minLength:1）；allOf 第 :209 行强制 implementation_files.minItems:1
tests/test_bug_record_schema.py:46,118-125  守恒枚举与硬断言 ready["then"]["properties"]["source"]["properties"]["implementation_files"]["minItems"] == 1
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)
保持「solution 根不建 `.atlas/tasks`、父 base 类型仍为 `初始需求`、单仓 `staged`/`range` 仍强制 `implementation_files`」三条边界不动摇，补齐**父需求增量创建 → 方案层文档回推 → 收口（复用 `RFC-20261228-01`） → `solution check` 谱系校验**完整闭环：

1. **边界不变 & 单源判据**：
   - 父完整需求落点 `<solution assets>/requirements/<REQ-id>/` 的 `**类型**` 保持为 `初始需求`。
   - `scripts/atlas_workflow.py::_solution_root_reject` 继续拒绝在 solution 根执行 `plan`/`run`。
   - 抽取单源 `is_federated_solution_root(root: Path) -> bool`（对齐 `validators/validate_e2e_index.py:72-84`，命名避免与 `_support/solution_e2e.py:47` 的宽松正则版 `is_solution_root` 混淆）：检查 `(root / "atlas.solution.yaml").is_file()` **且** `not .is_symlink()` **且** YAML 可解析且 `mode == "federated"`（拒绝空文件、损坏文件与 symlink 伪造）。
   - 抽取单源允许文档面判定 helper（供 `_support/bug_record.py::_document_path_findings` 与 `_support/bug_backflow.py::_safe_document_path` 共用）：在 `is_federated_solution_root(root)` 为真时，额外**精确等值**放行 `candidate == (root / "atlas.solution.yaml").resolve()` 且 `not raw.is_symlink()`（绝不做前缀放行）。
2. **新增父需求增量命令（薄封装复用 `bootstrap_defect` + 补齐收口入口）**：
   收敛为三个清晰子命令（不并行暴露冗余 `--kind bug`）：
   ```bash
   atlas solution requirement change --requirement <REQ-id> --id <CHG-YYYYMMDD-NN> \
       (--text <正文> | --from-file <文件>) --related <REQ-id>#R-NN \
       [--stage {prod,integration,test}] [--member-ref <member>=<ref> ...] [--dry-run | --apply]
   atlas solution requirement bug --requirement <REQ-id> --id <BUG-YYYYMMDD-NN> \
       (--text <正文> | --from-file <文件>) --related <REQ-id>#R-NN \
       [--stage {prod,integration,test}] [--member-ref <member>=<ref> ...] [--dry-run | --apply]
   atlas solution requirement close --requirement <REQ-id> --id <CHG-YYYYMMDD-NN|BUG-YYYYMMDD-NN> \
       [--dry-run | --apply]
   ```
   - 仅允许在 `is_federated_solution_root(root)` 下执行；默认 `--dry-run` 零写盘。
   - **`change` / `bug` 初始化契约表**（扩展并复用 `_support/bug_backflow.py::bootstrap_defect`，增加可选 `source_mode`、`report_appendix`、`dry_run` 参数；禁止在 `_support/solution.py` 复制落盘逻辑）：
     | 字段 / 规则 | 精确值 / 校验 |
     |---|---|
     | 父 base 前置 | 存在、合法、`类型 == "初始需求"`、`状态 ∈ {已确认, 已拆, 已收口}`（候选态拒绝） |
     | `--id` | 符合 `NODE_ID_PATTERNS`（`CHG-YYYYMMDD-NN` / `BUG-YYYYMMDD-NN`），目标目录不存在 |
     | `--related` | **必填**，匹配 `REQUIREMENT_RELATED_RE`，base 段须严格等于 `<REQ-id>`，条目 ID 须存在于父谱系并集内 |
     | `--stage` | 可选，默认 `"prod"`，值域 `("prod", "integration", "test")` |
     | `--member-ref` | 可选，格式 `<member>=<ref>`：`<member>` 须存在于 `atlas.solution.yaml` `members[]`，`<ref>` 非空，写入报告正文「关联成员变更」小节（无值写 `无`） |
     | `items.md` | 与 `bootstrap_defect` 一致：`需求变更` 分配下一 `R-NN` 写 `条目总数：1`；`缺陷` 写 `条目总数：0` |
     | 报告路径 / `dedupe_key` | `change` → `work/变更请求.md`（前缀 `需求变更:`）；`bug` → `work/缺陷报告.md`（前缀 `缺陷:`） |
     | `record.json` | 经 `new_record(..., source_mode="solution")` 初始化：`source.mode = "solution"`、`base = "HEAD"`、`head = "WORKTREE"`、`implementation_files = []` |
   - **`close` 收口闭环**（解决与 `RFC-20261228-01` 的衔接断链，不依赖 `plan`/`run`/`finish` 或 `affected_domains`/`fact_snapshot`）：
     1. 校验目标节点存在、合法、当前状态 `∈ {已确认, 已拆}`（已收口幂等返回）；
     2. 校验 `record.json` 存在、合法且 `backflow_status == "applied"`（无卡分诊缺陷允许 `not_applicable`）；
     3. 若节点为 `需求变更`：先调用 `RFC-20261228-01` 导出的纯核验函数 `verify_change_merged_into_base(root, parent_dir, node_dir)`（校验重写稿 marker、`sha256`、`items.md` 与 AC 覆盖），任一冲突直接 fail-closed 返回结构化提示（不推进状态）；`--apply` 时核验通过后再调 `merge_change_into_base` 幂等并入 `change/items.md` 新增条目（若尚未并齐）并更新 `条目总数`；
     4. 通过后单行推进节点 `**状态**` 为 `已收口`（`--dry-run` 仅输出检查结论）。
3. **扩展 `record.json` 与 `templates/bug/record.schema.json`（Draft 2020-12）**：
   - `SOURCE_MODES = ("staged", "range", "solution")`（保留枚举顺序，对齐 `tests/test_bug_record_schema.py:46`）。
   - `templates/bug/record.schema.json`（`:202-213`）：原 `backflow_status ∈ ["ready","applied"]` 的 `allOf` 块**保留** `root_cause` / `impact` / `documents.minItems:1` / `conflicts` 不变，仅把 `source.implementation_files.minItems: 1` 迁到并列的新 `allOf` 规则：
     ```json
     {
       "if": {
         "required": ["backflow_status", "source"],
         "properties": {
           "backflow_status": {"enum": ["ready", "applied"]},
           "source": {
             "required": ["mode"],
             "properties": {"mode": {"enum": ["staged", "range"]}}
           }
         }
       },
       "then": {
         "properties": {
           "source": {"properties": {"implementation_files": {"minItems": 1}}}
         }
       }
     }
     ```
     （`not_applicable` 规则 `:223-232` 保持不变；`mode="solution"` 时外层已要求 `documents.minItems: 1`。）
   - **防伪造写读闭环**：
     - `write_record(requirement_root, record, *, root: Path | None = None)` 新增可选 `root` 参数并透传至 `validate_record`；全仓写盘入口（`scripts/atlas_bug.py`、`_support/bug_backflow.py`、`_support/solution.py`）必传 `root`。
     - `validate_record` 在 `source.mode == "solution"` 且 `backflow_status in ("ready", "applied")` 且 `implementation_files == []` 时：若 `root is None` 直接 fail-closed；若 `root` 存在但 `not is_federated_solution_root(root)` 直接 fail-closed。**防回溯打红（R2-M1）**：`documents[]` 至少一项指向真实存在文件且 `after_sha256 == 磁盘` 的实时核验**仅**在状态跃迁/写回/活跃期执行（`atlas_bug`、`validate_backflow`、`write_record` 跃迁为 `ready`/`applied` 时）；静态 `validate_record` 只校验路径合法性、`documents` 非空及结构/哈希格式，不对历史已收口记录回溯比对当前磁盘（避免 `CHG-02` 合法修改同文件后永久打红 `CHG-01` 并阻断 `lock --update`）。
     - 注：纯 JSON Schema 校验无法访问文件系统，`test_bug_record_schema.py` 只验结构约束；运行时防伪造由 `validate_record(..., root=root)` / `write_record(..., root=root)` / `validate_bug_ledger.py` / `solution check` 承担。
4. **完整定义 `source.mode = "solution"` 快照与回推链路（`_support/bug_backflow.py` + `scripts/atlas_bug.py`）**：
   - **`base` / `head` 编码与 diff 源判定**：抽取统一 helper `_diff_spec_for_source(source)`：
     - Staged：`base = "HEAD"`、`head = "WORKTREE"`（走 `--cached`）；
     - Range：`base = "<range>"`、`head = "<range>"`（走 `<range>`）。
     - `_raw_entries`、`_raw_entries_trees`、`_diff_text`、`_mode_and_base` 全部复用该 helper，不再假设 `if mode == "staged": ... else: range`。
   - **非 blob 检查与 `implementation_files`**：`source_snapshot` 在 `mode="solution"` 下**先**按允许文档路径白名单过滤（并排除节点自身产物），再执行非 blob 检查（避免无关子模块/symlink 误伤）；`source.implementation_files` 固定为 `[]`，而 `source.sha256` 由 `{mode, base, head, solution_files}` 规范化字节计算（`solution_files` 仅作内存哈希计算输入，**不落盘写入 `record["source"]`**，保持 `additionalProperties: false` 闭集不变）。
   - **`_doc_files` 与 `analyze_impact`**：`_doc_files` 在 `is_federated_solution_root(root)` 时精确纳入 `atlas.solution.yaml`；`analyze_impact` 对 `mode="solution"` 跳过 `executable_files`（adapter-proof）检查，仅按方案层允许文档匹配影响与冲突。
   - **防写坏 YAML**：`atlas.solution.yaml` 在 `documents[]` 中**只允许 `action="confirmed"`**；`_bump_version_and_change` 显式拒绝向非 Markdown 文件（如 `.yaml`/`.yml`/`.json`）追加 `## 变更记录` Markdown 表格（仅记 `version.supported=False` 与前后 `sha256`）。
   - **`index_worktree_findings` 与 `validate_backflow`**：`mode="solution"` 下核验 `documents[]` 对应文档在工作树/索引一致（当 `staged` 模式时）；`validate_backflow` 不再以 `mode != "staged"` 拒绝 `atlas change` 重入幂等路径（`scripts/atlas_bug.py:467`），而是对比允许文档快照与 `documents[]` 哈希。
   - 保留 `# ATLAS_CHANGE_AUTO_V1` 文件首部标记（`bin/atlas.js:116-127` 依赖）。
5. **`solution check`（及 `lock --update`）校验父需求增量谱系与台账**：
   - 从 `validators/validate_increment_lineage.py` 抽出 `validate_base(root: Path, base: Path) -> Result`（含容器目录 `is_symlink()` 检查、子节点 `is_symlink()` 检查、`validate_node`、以及同谱系跨节点 `R-NN` 唯一性查重含 `_is_merged_duplicate`），供全仓 `validate()` 与 `_support/solution.py::validate_requirement_layer` 共用。
   - `_support/solution.py` 按 `Path(__file__).resolve().parents[1]` 安全加载 validator（避免非 CLI 调用 `ModuleNotFoundError`）。
   - 校验范围：仅校验 `atlas.solution.yaml` `requirements[]` 已登记的父需求落点下的 `changes/` / `bugs/`（不扫未登记目录）。
   - 错误码去重与映射：
     - `parent_increment_invalid`（FAIL，入 `REQUIREMENT_LAYER_FAIL_CODES`）：容器/子节点 symlink、目录结构、谱系归属、条目 ID 重复，以及 `record.json` 缺失（不再与 `parent_increment_record_invalid` 双报）；
     - `parent_increment_record_invalid`（FAIL，入 `REQUIREMENT_LAYER_FAIL_CODES`）：仅在 `record.json` **存在**且 `validate_record(..., root=root)` 失败时发射；
     - `legacy-material`（WARN，入 `warnings[]`）：无 `requirement.md` 的旧来源材料子目录透传 WARN，跳过 `record.json` 必填 FAIL；
     - `parent_increment_open`（WARN，入 `warnings[]`，**不入** `REQUIREMENT_LAYER_FAIL_CODES`）：父 base `状态 == 已收口` 且存在未收口增量节点。
   - **连带影响显式披露**：`scripts/atlas_solution.py:669` `lock --update` 调用 `requirement_layer_errors(root, data)`，因此 `parent_increment_invalid` / `parent_increment_record_invalid` **会同步阻断 `atlas solution lock --update`**（预期行为，保持与既有 `requirement_layer_errors` 一致）。
   - **`_parent_closable_ids` 一致性**（`_support/solution.py:4280-4339`）：若父需求存在未收口增量节点，抑制「可人工置父落点状态为已收口」提示（改为提示先收口在途增量）。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)
* **最强反方论证**：给 `record.schema.json` 新增 `source.mode="solution"` 可能被单仓利用来绕过 `implementation_files`；`solution check` 加上增量校验也会连带阻断 `lock --update` 并让已存在违规 `changes/`/`bugs/` 的存量 solution 仓变红。
  - *缓解措施*：`is_solution_root(root)`（非 symlink + `mode: federated`）+ `write_record(..., root=root)` + `root is None` fail-closed + `documents[]` 真实文件与 `after_sha256` 核验四重闭环；存量无 `changes/`/`bugs/` 的 solution 仓零影响；若已手工放了违规节点，暴露它正是 #151 的目标。
  - *为何否决「移除 `_solution_root_reject` 让父仓跑 `plan`/`run`」*：打破 `shared/solution.md` 核心边界（solution 根不建 `.atlas/tasks`）。
  - *为何否决「全局放开 `implementation_files`」*：削弱单仓缺陷/变更回推证据门。
* **证伪条件**：
  - `discriminating_check`:
    - `command`: `uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_bug_record_schema.py tests/test_bug_backflow.py tests/test_solution_requirement_create.py tests/test_validate_increment_lineage.py tests/test_validate_bug_ledger.py -q`
    - `expected_if_false`:
      1. 单仓（无合法 federated `atlas.solution.yaml`、空文件或 symlink）使用 `source.mode="solution"` 或 `staged`/`range` 传空 `implementation_files` 竟然通过 `write_record`/`validate_record`；
      2. `atlas.solution.yaml` 被 `_bump_version_and_change` 追加 Markdown 破坏；
      3. solution 根执行 `atlas workflow plan`/`run` 不再被拒绝；
      4. solution 根下纯文档父变更无法通过 `atlas change` 进入 `applied` 或无法经 `atlas solution requirement close` 收口；
      5. 父需求 `changes/` 存在坏节点、容器 symlink 或缺 `record.json` 时，`solution check` / `lock --update` 仍不阻断。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)
* **存量项目兼容**：无 `changes/`/`bugs/` 的 solution 仓与全部单仓项目零影响；`source.mode` 为 `staged`/`range` 的既有 `record.json` 完全兼容。
* **新增必填前置的旧资产兼容（T3）**：新 FAIL 仅在 `<parent>/changes/` 或 `<parent>/bugs/` 实际存在时触发；上一发布版（v0.7.0-beta.8）装配出的模板与 `solution requirement create` 均不创建 `changes/`/`bugs/`，旧资产 100% 满足。
* **性能影响**：无增量目录的 solution 仓零开销；有增量目录时每节点 <5ms。
* **长期维护成本**：通过复用 `bootstrap_defect`、`validate_base`、`verify_change_merged_into_base` 与单源白名单/判据 helper，不新增第二套创建/校验引擎；生命周期与 `solution` 联邦模式同寿命，若未来 `record.schema.json` 升 v2 可一并重审 `source.mode`。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **契约 / 门册 / 布局 / 单源**：
  - `shared/solution.md:65,179`（补充 `requirement change|bug|close`、`mode="solution"`、`solution check` 新错误码与 `lock --update` 阻断说明）
  - `shared/layout.md:125-133`（`solution 根` 目录树补 `<REQ-id>/{changes,bugs}/`）
  - `shared/single-source.md:11-12`
  - `shared/gates.md:67-69,75`（`validate_bug_ledger` / `validate_increment_lineage` / `verify` 与 `solution check`）
- [ ] **模板 schema**：
  - `templates/bug/record.schema.json:143-169,202-213`（`source.mode` 增 `"solution"`，`allOf` 拆分）
- [ ] **代码逻辑**：
  - `_support/bug_record.py`：`SOURCE_MODES`、单源 `is_federated_solution_root` 与允许文档白名单 helper、`validate_record`（含 `root is None` fail-closed，静态校验不回溯比对当前磁盘 `after_sha256`）、`write_record(..., root=None)`（跃迁 `ready`/`applied` 时核验 `documents[]` 真实文件与 `after_sha256`）、`new_record(..., source_mode="staged")`。
  - `_support/bug_backflow.py`（保留 `# ATLAS_CHANGE_AUTO_V1`）：`bootstrap_defect` 扩展、`source_mode="solution"` 全链路（`_diff_spec_for_source`、`_raw_entries`、`_raw_entries_trees`、`source_snapshot`、`_diff_text`、`_doc_files`、`analyze_impact`、`_safe_document_path`、`_bump_version_and_change` 拒非 Markdown、`index_worktree_findings`、`validate_backflow`）。
  - `validators/validate_increment_lineage.py`：抽出 `validate_base(root, base)` 供共用。
  - `_support/solution.py`：薄封装 `change`/`bug`/`close`（复用 `bootstrap_defect` 与 `RFC-20261228-01::verify_change_merged_into_base`）；`validate_requirement_layer` 调 `validate_base` + `validate_record`（去重码 + 透传 `legacy-material` + `parent_increment_open`）；`REQUIREMENT_LAYER_FAIL_CODES` 登记新码；`_parent_closable_ids` 抑制有在途增量时的可收口提示。
  - `scripts/atlas_solution.py:1-16` 及 `requirement` subparsers（`change` / `bug` / `close`）。
  - `scripts/atlas_bug.py`（保留 `# ATLAS_CHANGE_AUTO_V1`）：`_mode_and_base` 与 `run` 在 `is_federated_solution_root(root)` 下识别父增量走 `mode="solution"`，所有 `write_record` 传 `root=root`。
  - `bin/atlas.js:35,70`（帮助行与示例；保留 `:116-127` 标记检查）。
- [ ] **测试防线**：
  - `tests/test_bug_record_schema.py:118-125`（同步适配新 `allOf` 结构，钉住 `staged`/`range` 与 `solution` 双分支）。
  - `tests/test_bug_backflow.py`（保留 `test_applied_requires_implementation_files`，补 solution 纯文档 `applied`、`atlas.solution.yaml` confirmed-only 防写坏 YAML、非 solution 空文件/symlink 防伪造、`write_record(root=None)` fail-closed）。
  - `tests/test_solution_requirement_create.py`（或新测）：`change`/`bug`/`close` dry-run/apply/候选态拒绝/`--related` 校验/`--member-ref` 校验/`close` 依赖重写核验、`solution check` 坏节点/容器 symlink/跨节点查重/缺 `record.json` 去重/`legacy-material` WARN/`parent_increment_open` WARN/阻断 `lock --update`、`_parent_closable_ids` 抑制。
  - 回归验证：`tests/test_validate_increment_lineage.py`、`tests/test_validate_bug_ledger.py`、`tests/test_bug_workflow_integration.py`、`tests/test_atlas_solution.py`、`tests/test_solution_task.py`。
- [ ] **联动与装配**：
  - `scripts/sync_artifacts.py`（更新平台夹具、`shared/gates.md` 计数、`docs/map/cli.md:20,22`、`docs/map/atlas-map.html:535,572`）。
  - 装配核验：`install.py:1318`（已登记 `templates/bug/record.schema.json`）+ `tests/test_install_selfcheck.py` + 空目录探针。
  - `CHANGELOG.md` / `docs/guide/changelog.md`。
- [ ] **留出验证（§4.5）**：待落刀阶段执行并补齐原始命令输出与三态判定。

---

## 4. 验证与测试结果 (Verification)

> 当前为草案阶段（r2，未落实现代码）。拍板落刀后执行：

```bash
uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_bug_record_schema.py tests/test_bug_backflow.py tests/test_solution_requirement_create.py tests/test_atlas_solution.py tests/test_validate_increment_lineage.py tests/test_validate_bug_ledger.py tests/test_bug_workflow_integration.py tests/test_solution_task.py -q
uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py --check
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
python3 scripts/atlas_check.py --fast
python3 tests/test_install_selfcheck.py
rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force
```

### 4.5 留出验证
待复评与落刀后补齐；本批触 `shared/solution.md`、`_support/solution.py`、`_support/bug_record.py`、`_support/bug_backflow.py`、`validators/validate_increment_lineage.py`、`templates/bug/record.schema.json`（触发 (b)），须在落刀收口前完成路径交叉检查原始命令输出与三态判定。
