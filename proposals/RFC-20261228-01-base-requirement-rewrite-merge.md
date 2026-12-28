# RFC-20261228-01 · 需求变更收口并入 base：由追加 delta 节改为显式语义重写 + 来源哈希校验（r2）

> 提案编号：`RFC-20261228-01`（r2，已按 A/B r1 双评修订，待复评与维护者拍板）
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：草案 (Draft) · **已双评 r2 通过（0 Critical / 0 Major）· 待维护者拍板（禁止落实现代码）**
> 关联 issue：`sunwenzhe-git/atlas#150`（`design-conflict`，§15 类别 4）
> 演进车道：**慢车道**（`_support/fact_writeback.py`、`validators/validate_increment_lineage.py`、`rings/facts/reference.md`、`shared/gates.md`、`shared/layout.md`、`shared/single-source.md`、`skills/atlas-change/SKILL.md`、`_support/workflow_plan.py`、`scripts/atlas_workflow.py`、`tests/`）
> 影响范围：核心契约 (`rings`) | 校验器 (`validators`) | 共享内核 (`_support`) | 门册 (`shared`) | 脚本与提示 (`scripts`/`skills`)
> 评审留痕：`proposals/REVIEW-20261228-01-a-base-requirement-rewrite-merge.md` / `proposals/REVIEW-20261228-01-b-base-requirement-rewrite-merge.md`（r1 均「修后通过」，已逐条合入 r2）
> 决议记录：`research/decisions/2026-12-28-RFC-20261228-01-base-rewrite-merge.md`

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）
* **规则 / 环节**：`_support/fact_writeback.py::merge_change_into_base`（由 `run_closeout_gate` 与 `atlas workflow sync-changes --apply` 调度）及 `rings/facts/reference.md` §12.8.2 / §12.10.1 / §12.10.4。
* **触发时机**：多个需求变更节点（`<base>/changes/<CHG-id>/`）依次收口并入同一份 `base/requirement.md` 时。
* **具体行为**：契约声明 `base` 是需求的「唯一最新事实」，但实现只做**机械追加**：把变更确认稿标题降级、将「按域变更 delta」改写为「按域变更 表」，以 `## 变更 <CHG-id>` + `<!-- atlas:merged-change:<CHG-id> -->` 追加到 `base/requirement.md` 末尾。多轮变更后，`base` 变成「初始正文 + 叠加的多段变更节 + 重复修订记录」，不再是可独立通读的最新应然事实；维护者手工重写 `base` 删掉变更流水账时，工具也缺乏来源哈希绑定来核验重写稿是否覆盖了变更内容与最新源稿。

### 1.2 客观证据与日志 (Minimal Evidence)
```text
_support/fact_writeback.py:951-1050   merge_change_into_base：
  :998  if _change_heading_present(base_text, change_dir.name): 只补 bare marker，不重复正文
  :1003 else: change_text = ...
  :1006 block = f"## 变更 {change_dir.name}"
  :1009 block += "\n\n" + marker
  :1010 new_doc = base_text.rstrip("\n") + "\n\n" + block + "\n"
_support/fact_writeback.py:803-855    _change_body_for_merge / _prepare_merged_body：标题降一级 + 中和「按域变更 delta」为「表」
_support/fact_writeback.py:1082-1123  _indexed_merge_changes：只查 bare marker 子串与 items 缺失
_support/fact_writeback.py:1145-1175  closed_changes_merge_status：同上，只查 bare marker
_support/fact_writeback.py:1705-1727  run_closeout_gate 写域前预检（现失败返 status="skipped"）
_support/fact_writeback.py:1851-1856,1894,1932-1935  收口门会原地改写 **fact_snapshot** 与 **状态**
_support/fact_writeback.py:1915-1929  run_closeout_gate 写域后调 merge_change_into_base（仅 except Exception）
validators/validate_increment_lineage.py:106  literal substring f"<!-- atlas:merged-change:{change.name} -->" in text
rings/facts/reference.md:607,622,625  §12.8.2 / §12.10.1 / §12.10.4 声明 base 是唯一最新事实
shared/gates.md:66,68,93              fact_writeback / validate_increment_lineage / merge_change_into_base（M395/M411）
tests/test_fact_writeback.py:603-616  test_change_closeout_merges_into_base_single_fact 断言 `## 变更 CHG-20261202-01`
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)
采用 **方案 A（显式语义重写 + 来源 marker/规范化哈希与条目/AC 覆盖核验）**，彻底移除在 `base/requirement.md` 自动追加 `## 变更 <CHG-id>` 节的路径（不设 `--legacy-append` 双轨旗标，不内嵌 LLM，不生成第三份建议合并稿中间文件）：

1. **历史留档不变**：`changes/<CHG-id>/`（含 `requirement.md`、`items.md`、`record.json`）继续作为不可变历史/delta 证据源，不删除、不改写正文。
2. **移除自动追加路径**：删除 `merge_change_into_base` 拼装 `## 变更 <CHG-id>` 的写盘分支，并清理死代码 `_prepare_merged_body`（及确认无其它调用点后的 `_change_body_for_merge`）。
3. **单源 marker 解析与规范化来源哈希**：
   - 在 `_support/fact_writeback.py` 导出单源常量与函数（由 `validators/validate_increment_lineage.py` 导入复用，禁止双份正则）：
     - `MERGED_CHANGE_MARKER_RE = re.compile(r"<!--\s*atlas:merged-change:(?P<id>[^\s>-]+(?:-[^\s>-]+)*)(?:\s+sha256:(?P<sha>[0-9a-f]{64}))?\s*-->")`
     - `MERGED_CHANGE_ANY_RE`：先经 `strip_fences(text)` 剥离围栏代码块，再按目标 `<CHG-id>` 局部匹配 `<!--\s*atlas:merged-change:<CHG-id>(?=[\s>])[^\n]*?-->`（捕获截断/大写/尾随垃圾等畸形 marker，且避免无关历史变更的畸形注释连坐拦截当前变更）。
     - `extract_merged_change_markers(text: str, change_id: str) -> dict`：返回该 `<CHG-id>` 的解析结果 `{count, bare, sha256, malformed, conflict}`：
       - `count == 0` 且无畸形 ⇒ 尚未写入 marker；
       - 任一畸形参数 ⇒ fail-closed `base_merge_marker_malformed`；
       - `count > 1` ⇒ fail-closed `base_merge_marker_conflict`（防止旧裸 marker 在前绕过新 `sha256:` marker）。
   - **新写入/核验形态**：`<!-- atlas:merged-change:<CHG-id> sha256:<change_doc_sha256> -->`。
   - **存量读兼容形态**：无 `sha256:` 的裸 marker `<!-- atlas:merged-change:<CHG-id> -->` 继续被识别并跳过哈希比对，存量已收口仓不翻红。
   - **规范化来源哈希 `change_doc_sha256(change_doc: Path) -> str`（防跨平台 CRLF 漂移与收口门自死锁）**：
     - 拒绝缺失、symlink 或严格 UTF-8 解码失败（`errors="strict"`）⇒ fail-closed（不再把缺失文件映射为 `e3b0c442...`；仅真实 0 字节文件得 `e3b0c442...`）。
     - 算法：`raw.decode("utf-8", errors="strict")` → 统一 `\r\n`/`\r` 为 `\n` → 剥离**机器收口门会原地改写**的 `**状态**：...` 单行与整个 `**fact_snapshot**` 元数据块（沿用 `_support/fact_writeback.py` 现有块边界识别）→ UTF-8 编码 → SHA-256 hex64。
     - 明确范围：该 `sha256` **仅覆盖 `changes/<CHG-id>/requirement.md`**；`items.md` 由 `_merge_items_text` 另行逐行对账。
     - 因此收口门推进 `**状态**：已拆 → 已收口` 或 rebase 改写 `**fact_snapshot**` 后，`change_doc_sha256` **保持不变**，不会在 `:1952` 或再次重跑时自撞 `base_merge_source_stale`。
4. **收口核验三条件与统一返回/异常契约**：
   - 抽取纯只读核验函数 `verify_change_merged_into_base(root: Path, base_dir: Path, change_dir: Path, *, base_text: str | None = None, allow_legacy_heading: bool = False) -> dict`（零写盘、零 git-stage 副作用，同时供预检、`merge_change_into_base`、`sync_closed_changes_into_base` 与 `RFC-20261228-02` 的 `atlas solution requirement close` 复用）。
   - **条件 ①（重写已落盘且带合法唯一 marker）**：
     - 未含 marker：
       - 若 `allow_legacy_heading=True`（**仅限存量 `状态 == "已收口"` 的回填路径 `sync_closed_changes_into_base`**）且 `strip_fences(base_text)` 命中 `^#{2,6}\s+变更\s+<CHG-id>\b`：仅补裸 marker、记 `manual_detected=True` 并把非阻断提示「建议将该历史变更节语义重写为通顺最新事实」透出到 `gate["findings"]` / `sync-changes` 输出（仍执行条件 ③）。
       - 其他情况（含所有新变更收口 `状态 ∈ {已拆, 已确认}`，关闭通过手工贴标题绕过 `sha256` 的旁路）：fail-closed `base_rewrite_required`。
     - 多重 marker ⇒ `base_merge_marker_conflict`；畸形 marker ⇒ `base_merge_marker_malformed`。
   - **条件 ②（来源哈希未漂移）**：marker 携带 `sha256:<hex64>` 时，必须等于当前 `change_doc_sha256(change_doc)`；否则 fail-closed `base_merge_source_stale`。裸 marker 仅在存量兼容下跳过比对。
   - **条件 ③（条目与 AC 覆盖）**：
     - `items.md`：沿用现有 `_merge_items_text`（变更节点 `items.md` 新增条目仍可确定性并入 `base/items.md` 并同步 `条目总数`；同 ID 异内容、base 无表/缺表头仍 fail-closed）。
     - AC 覆盖：**复用 `_support/prd_tables.py::AC_ID_RE`**（加边界 `rf"(?<![A-Z0-9-]){AC_ID_RE.pattern}(?![A-Z0-9-])"`，完整覆盖多段 ID 如 `AC-AUTH-LOGIN-001`、`AC-SOLUTION-FOO-001`），仅扫描**已 `strip_fences`** 的 `changes/<CHG-id>/requirement.md` 与 `items.md` 新增行（**明确排除 `work/变更请求.md`**）。
     - 结构化集合（复用 `parse_domain_deltas` 拆分五列 `操作 | 目标类型 | 目标 ID | 变更前 | 变更后`）：
       - `retired_or_replaced` = `op == "retire"` 的 `目标 ID` / `变更前` 中 AC ∪ `op == "modify"` 中仅出现在 `变更前` 而未出现在 `变更后` 的 AC；
       - `required_from_add` = `op == "add"` 的 `变更后`（及 `目标类型 == "AC"` 时的 `目标 ID`）中 AC；
       - `required_from_delta` = `op in ("add", "modify")` 的 `变更后`（及 `目标类型 == "AC"` 时的 `目标 ID`）中 AC；
       - `required_from_body` = 非 delta 正文中的 AC；
       - `required_from_items` = `items.md` 新增行中的 AC；
       - `required_acs = (required_from_delta | required_from_body | required_from_items) - (retired_or_replaced - required_from_add)`。
     - 核验目标 = **内存态** `strip_fences(base_text)` ∪ `new_items_text`（写盘前即检验）。缺失任意 `required_acs` ⇒ fail-closed `base_merge_ac_missing`。
   - **冻结结构化诊断 dict schema**：
     ```python
     {
         "status": "ok" | "conflict",
         "code": "" | "base_rewrite_required" | "base_merge_source_stale"
                 | "base_merge_ac_missing" | "base_merge_marker_conflict"
                 | "base_merge_marker_malformed" | "base_merge_unstaged",
         "source_path": str,       # 相对 root
         "source_sha256": str,     # 规范化 sha256
         "expected_marker": str,   # <!-- atlas:merged-change:<CHG-id> sha256:<hex64> -->
         "pending_items": list[str],
         "missing_acs": list[str],
         "warnings": list[str],
         "manual_detected": bool,
     }
     ```
   - **三处调用方契约闭合**：
     1. **`run_closeout_gate` 写域前预检（`:1705-1727`）**：执行 `verify_change_merged_into_base(..., allow_legacy_heading=False)` + `_merge_items_text` 内存校验 + 检查 `base_doc` 是否存在未暂存修改（若未暂存直接返 `base_merge_unstaged` 提示先 `git add`）；任一不通过 ⇒ **零写盘**，直返 `gate["status"] = "conflict"`、`gate["skipped_reason"] = "change_merge_precheck_failed"` 并透传诊断字段（不再返 `skipped`；`_support/workflow_finish.py:1250-1274` 既有映射已支持 `status="conflict"`）。
     2. **`run_closeout_gate` 写域后复核（`:1915-1929`）**：保留为纵深防御；`merge_change_into_base` 发现任何冲突/异常均**显式拦截**（先 `writeback.rollback()` 回滚已写域文件、不推进 `已收口`、不写 `apply-attempts.jsonl`），杜绝静默穿过 `:1931`。
     3. **`sync_closed_changes_into_base`（`:1053-1085`）**：逐子隔离；遇冲突记入 `result["errors"]`（使 `atlas workflow sync-changes --apply` 返回 exit 1），不连坐回滚 `run_closeout_gate` 中已成功收口的无关兄弟节点。存量「已收口 + 无节 + 无 marker」节点在此路径报告 `base_rewrite_required`。
5. **索引侧核验与记账语义**：
   - `_indexed_merge_changes` 对 **git index blob** 复用 `extract_merged_change_markers`：仅在 marker 合法无冲突且（带 `sha256:` 时）哈希等于当前 `change_doc_sha256`、并且 `items.md` 已在工作区和索引双侧并齐时才计入 `complete`。
   - `closed_changes_merge_status`：marker 存在但 `sha256` 失配（工作区或索引）时保持 `state="pending"` 并附 `reason="source_stale"`。
   - `result["merged"]`（本次是否实际写盘）与 `result["verified"]`（本次是否通过核验）分离；`owned_files` 在核验通过后照常记录，**冲突态严禁写入 `apply-attempts.jsonl`**；记账行可选附 `merged_change_sha256`。
6. **非阻断卫生提示与 `validate_increment_lineage` 边界**：
   - 若新并入变更的 `strip_fences(base_text)` 仍含 `^#{2,6}\s+变更\s+<CHG-id>\b`，发非阻断 WARN（不阻断），提示改写为单一最新事实。
   - `validators/validate_increment_lineage.py::_is_merged_duplicate` 导入单源 `extract_merged_change_markers`（剥围栏、拒冲突/畸形 marker）；明确其职责只判谱系条目 ID 唯一性，**`sha256` 值比对归收口/同步门**（同步写明在 `shared/gates.md:68`）。
7. **跨 RFC 协同**：`RFC-20261228-02` 的 `atlas solution requirement close` 直接调用本 RFC 导出的 `verify_change_merged_into_base` 核验父 `requirement.md` 重写稿，零重复实现。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)
* **最强反方论证**：停止自动追加会把「单命令无痛收口」变为「先重写 `base/requirement.md` 并 `git add` 再收口」，多了一步宿主 agent/人工操作；且机器只核验 marker + 规范化 `sha256` + `items.md` + AC 集合，不判定散文语义忠实度。
  - *为何仍否决「继续自动追加」*：多轮变更下自动追加必然产生「初始正文 + 叠加 delta 节 + 冲突/重复叙述」的脏文档，与 `rings/facts/reference.md` §12.10 的契约核心承诺直接矛盾；人工清理流水账时还会撞上 `_indexed_merge_changes` 与 `validate_increment_lineage` 的耦合。
  - *为何否决「内嵌 LLM 自动重写」*：`fact_writeback.py` 是确定性 Python 门，内嵌 LLM 会破坏离线可用性、确定性与可审计性。
  - *为何否决「方案 B：额外落盘建议合并稿文件」*：制造第三份正文拷贝与清理负担；结构化冲突诊断 dict 已足够驱动宿主 agent 一次性完成重写。
* **证伪条件**：
  - `discriminating_check`:
    - `command`: `uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_fact_writeback.py tests/test_validate_increment_lineage.py -q`
    - `expected_if_false`:
      1. 对不含 marker 且无历史 `## 变更 <CHG-id>` 节的 `base/requirement.md` 执行变更收口时，`base/requirement.md` 被追加 `## 变更 <CHG-id>` 或推进为 `已收口`，或域事实文件已写盘未回滚；
      2. 收口门推进 `**状态**` / rebase `**fact_snapshot**` 后重跑，反而误报 `base_merge_source_stale`；
      3. 变更稿正文改动（不含状态/快照）导致 `sha256` 失配，或索引 blob 仍为旧 `sha256`，或存在双 marker/畸形 marker，仍被判 `merged` / `status_advanced=True`；
      4. `retire` 掉的旧 AC 误报缺失，或新增/多段 AC 漏检；
      5. 存量带裸 marker 的已收口仓在 `validate_increment_lineage` 或 `closed_changes_merge_status` 上翻红。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)
* **存量项目兼容**：已收口仓的裸 `<!-- atlas:merged-change:<CHG-id> -->` marker 与存量 `## 变更 <CHG-id>` 手工节（仅 `sync_closed_changes_into_base`）均向后兼容，不翻红。
* **新增必填前置的旧资产兼容（T3）**：不涉及 `validators/` 全仓门对旧资产新增必填前置。**升级注意**：采纳仓升级后，上一版下已处于 `已拆`/`已确认` 尚未收口的在途变更节点执行 `finish` 时，会从「自动追加」变为停在 `conflict (base_rewrite_required)` 并打印重写指引（须同步写入 `CHANGELOG.md` / `docs/guide/changelog.md`）。
* **性能与维护成本**：仅增一次文件规范化 SHA-256、正则 AC 提取与 `strip_fences`（<5ms），无新增外部依赖；长期维护归 `_support/fact_writeback.py` 单源函数，清理掉 `_prepare_merged_body` 死代码后整体复杂度可控。
* **已知盲区（如实登记）**：机器核验 marker + 规范化 `change_doc_sha256` + `items.md` 行 + 新增/变更后 AC 集合，不判定自然语言散文的语义等价性；`validate_increment_lineage` 不比对 `sha256` 值（归收口/同步门）。
* **换行符与编码**：`change_doc` 严格 UTF-8 解码；`manual_detected` 补裸 marker 时保留原文件换行风格（不把 CRLF 静默翻成 LF）；先全量内存校验再写盘顺序保持不变。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **契约 / 门册 / Skill 文档**：
  - `rings/facts/reference.md:514,530,546,576,592,602,607,622,624,625`
  - `shared/layout.md:38`
  - `shared/single-source.md:11,76`
  - `shared/gates.md:66,68,93`（`M411`、`validate_increment_lineage` 剥围栏与 `sha256` 职责边界、`merge_change_into_base` 新语义与 `M395` 更新）
  - `skills/atlas-change/SKILL.md:51`
- [ ] **代码逻辑**：
  - `_support/fact_writeback.py`：单源 `MERGED_CHANGE_MARKER_RE` / `extract_merged_change_markers` / `change_doc_sha256` / `verify_change_merged_into_base`；改造 `merge_change_into_base`、`sync_closed_changes_into_base`、`_indexed_merge_changes`、`closed_changes_merge_status`、`run_closeout_gate`（`:1705-1727` 预检直返 `conflict` + `:1915-1929` 防御回滚 + 透出 `manual_detected` 提示）；`_change_heading_present` 走 `strip_fences`；清理 `_prepare_merged_body`（及确认无调用后的 `_change_body_for_merge`）。
  - `validators/validate_increment_lineage.py`：`_is_merged_duplicate` 导入单源 `extract_merged_change_markers`。
  - `_support/workflow_plan.py:1930,1953`（卡头/提示文案）。
  - `scripts/atlas_workflow.py:604,850,1961,2009-2066,2595,2626-2628`（文案、`sync-changes` 冲突输出与退出码）。
- [ ] **测试防线**（落刀后须同批迁移并补新钉）：
  - `tests/test_fact_writeback.py` 需迁移用例：`:523` `test_change_closeout_merges_into_base_single_fact`（**M395** 改为验证未重写拦截 + 重写带 `sha256:` 通过 + 幂等）、`:650` `test_sync_closed_changes_into_base_backfills_legacy_closed_node`、`:679` `test_already_closed_gate_sync_backfills_and_records_attempt`、`:744` `test_already_closed_gate_recovers_marker_without_attempt`、`:787` `test_merge_detects_manual_heading_without_duplicate_body`、`:817` `test_finish_json_runs_writeback_gate`、`:1510` `test_zero_fact_delta_change_attested_closes_and_merges`、`:1773` `test_closed_changes_merge_status_three_states`、`:1798` `test_sync_changes_apply_merges_records_and_is_idempotent`、`:1881` `test_sync_changes_apply_holds_write_lock`、`:1913` `test_sync_changes_reports_index_failure_and_recovers`、`:2005` `test_sync_changes_keeps_index_on_ignored_new_items`、`:2057` `test_sync_changes_preserves_edit_between_child_merges`、`:2095` `test_sync_changes_recovers_interrupted_merge_on_previously_recorded_path`、`:2159` `test_sync_changes_verifies_index_when_git_add_returns_zero`。
  - 新增断言：未重写 fail-closed 且零域写盘、推进状态/rebase 后 `sha256` 稳定不自撞、正文修改后 `sha256` 失配拦截、索引 blob 旧 `sha256` 不算 `merged`、双 marker/畸形 marker/围栏内 marker、未暂存 `base_doc` 预检、多段 AC / `retire` 不误拦 / 新增 AC 缺失拦截、新变更贴手工节不可绕过 `sha256`、存量裸 marker 兼容、CRLF 保留。
  - `tests/test_validate_increment_lineage.py`：补 `sha256:` marker 放行、双 marker/畸形/围栏内不放行。
  - 按 `shared/global-rules.md` §6 做四段变异证明：更新 **M395**（摘除未重写拦截 ⇒ 假绿必红），保留 **M411**（写域后冲突/失败回滚），新增 `sha256` 失配拦截与 AC 缺失拦截 M 编号。
- [ ] **联动与地图 / Changelog**：`scripts/sync_artifacts.py`（刷新 `tests/fixtures/platform_collected/*`、`tests/platform_skips.json`、`shared/gates.md` `〔数:用例数.*.py=N〕`、`docs/map/atlas-map.html:560`、`docs/map/cli.md:19`、`docs/map/gates.md:58`）；`CHANGELOG.md` / `docs/guide/changelog.md`。
- [ ] **留出验证（§4.5）**：待落刀阶段执行并补齐原始命令输出与三态判定。

---

## 4. 验证与测试结果 (Verification)

> 当前为草案阶段（r2，未落实现代码）。拍板落刀后执行：

```bash
uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_fact_writeback.py tests/test_validate_increment_lineage.py -q
uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py --check
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
python3 scripts/atlas_check.py --fast
python3 tests/test_install_selfcheck.py
```

### 4.5 留出验证
待复评与落刀后补齐；本批改动触 `_support/fact_writeback.py`、`validators/validate_increment_lineage.py` 与 `rings/facts/reference.md`（触发 (b)），须在落刀收口前完成路径交叉检查原始命令输出与三态判定。
