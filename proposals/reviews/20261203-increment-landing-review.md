# 「需求变更/缺陷下沉到 base 需求」只读代码评审

- 评审对象：`RFC-20261202-01-requirement-change-landing-under-base.md` 对应落地实现
- 评审方式：只读静态评审；未修改任何文件、未跑 git、未运行 `atlas check` / pytest
- 评审日期：2026-12-03
- 编号约定：**B** = 阻断，**S** = 应该修，**N** = 可以缓；每条编号稳定，供修复侧逐条销账

## 总体判断

四批改动的主体（`changes/`、`bugs/` 下沉、`record` 白名单、谱系并集、`validate_increment_lineage`、四份契约文档）基本落地，契约文档与 RFC 对得上。主要风险集中在四处：`Path.name` 截断在三个调用点残留、base 收口没有看谱系在途、`dedupe_findings` 没扩到嵌套节点、bootstrap 可写入归档 base。另有存量兼容与若干假绿用例。

---

## 阻断

### B1. 三个调用点仍用 `Path(...).name` 解析节点，per-base 同编号时静默跳过门或误报

**结论**：RFC §9（L466、L468）明确要求“改为完整节点引用解析，不接 `Path.name`”，但只修了 `validate_backflow` 与 `atlas_bug` 继承任务两处，遗漏三处；后果是同一张卡在不同命令下表现不一致：review 硬失败、verify/finish 静默降级。

**证据位置**：
- [atlas_workflow.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_workflow.py#L421-L432) 的 `_verify_target_requirement_root`（L426）与 `_change_kind`（L432）都做 `Path(str(task["requirement_root"])).name`。
- [atlas_review.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_review.py#L332) 同样 `.name`。
- `.name` 后走 [workflow_plan.py](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L727-L733) 的裸 ID 分支。

**触发读法**：按 RFC §4.2 “NN 在同一 base 内递增”，base A 与 base B 可各自有 `changes/CHG-20261202-01`（或某个 legacy 顶层目录恰好同名）。任务卡 `requirement_root = product/requirements/B/changes/CHG-20261202-01`。`resolve_defect_root(root, "CHG-20261202-01")` → `iter_increment_nodes` 命中 2 → `unique` 长度 2 → 返回 `None`。于是：
- `verify` 的 `requirement` JSON 键与 `requirement_change_package_findings` 被跳过（[atlas_workflow.py L657-L661、L686-L690](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_workflow.py#L657-L690)）；
- `_change_kind` 返 `None`，`_finish_change_backflow` 直接不跑自动回推（L704-L708）；
- `atlas review` 抛“变更/缺陷台账缺失”，而同一张卡的 `validate_backflow`（走完整路径）是通过的。

**建议改法**：三处统一改成 `resolve_defect_root(root, str(task["requirement_root"]))`，或 `normalize_requirement_ref` + `resolve_requirement_root`；不要在解析入口接受 basename。

- **销账（2026-12-03）**：已修。`scripts/atlas_workflow.py::_verify_target_requirement_root` / `_change_kind` 与 `scripts/atlas_review.py::seal_bug_anchor` 三处统一改为 `resolve_defect_root(root, str(task["requirement_root"]))` 完整引用解析；证据：`tests/test_atlas_workflow.py::test_verify_resolves_nested_node_when_same_id_exists_in_other_base`、`tests/test_bug_workflow_integration.py::test_seal_bug_anchor_resolves_qualified_node_with_duplicate_bare_id`。

---

### B2. base 收口没有检查增量在途，会把 `已确认` base 直接写成 `已收口`

**结论**：RFC §6.3（L368）“base 未收口时：所有增量节点必须先收口，base 才能收口”；实现只统计“挂在该节点上的卡”，完全没看 `changes/`、`bugs/`。

**证据位置**：
- [workflow_finish.py](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L808-L816) 的 `all_closed` 只过滤 `requirement_root == 本节点` 的任务；[L853](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L853) 直接给出 `requirement_status_target = 已收口`。
- [fact_writeback.py](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L924-L930) 在门通过后把 `req_dir/requirement.md` 的状态行推进为 `已收口`。
- 该门唯一的相关拦截是“父子切片半门”（[L734-L754](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L734-L754)），只扫直接子目录的 `parent_requirement`，不扫 `changes/`、`bugs/`。

**触发读法**：base `demo-req` 状态 `已确认`，其下 `changes/CHG-20261202-01` 为 `候选`（甚至还没建卡）；base 自己的卡全部 `archived ∧ completed`。`atlas workflow finish --unit <base卡>` → `requirement_closeout` 认为 `all_cards_closed=true` → `run_closeout_gate` 逐域 applied 后把 base 写成 `已收口`。随后 `lineage_status(base)` 会得到“base 已收口 + 有增量在途”，但 `validate_increment_lineage` 的 I5 允许 base=`已收口`，没有任何 gate 变红。`tests/test_bug_workflow_integration.py#L661-L673` 的 M288 只测纯函数，无法发现。

**建议改法**：`run_closeout_gate` 在“收口目标是谱系 base（`requirement_lineage_base(req_dir)==req_dir`）”时，先调 `lineage_status`，`open_changes`/`open_bugs` 非空则 `skipped_reason="increments_pending"` 并给出 finding，不推进状态行；`requirement_closeout` 的 `all_closed` 也应把谱系在途计入。

- **销账（2026-12-03）**：已修。`_support/fact_writeback.py::run_closeout_gate` 对谱系 base 先查 `lineage_status`，在途即 `skipped_reason="increments_pending"` 且不改状态行；`_support/workflow_finish.py::requirement_closeout` 的 `all_closed` 并入谱系在途（写入 findings，`requirement_status_target` 随之为 None）；证据：`tests/test_fact_writeback.py::test_closeout_gate_blocks_base_with_pending_increment`、`tests/test_atlas_workflow.py::test_finish_closeout_counts_lineage_pending_increment`。

---

## 应该修

### S1. `dedupe_findings` 没扩到嵌套节点，`run`/`list` 面看不到嵌套重复

**结论**：RFC §9（L469）明确写“`list` / `dedupe_findings` 才能看到两类嵌套节点”，`_scan_records` 补了 glob，但 `dedupe_findings` 仍是两级。

**证据位置**：[bug_backflow.py](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L927-L952) 只 glob `base/*/record.json` 与 `base/archive/*/*/record.json`；[atlas_bug.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L141-L162) 的 `_scan_records` 已扩到 `*/changes/*/record.json`、`*/bugs/*/record.json` 及归档同构。

**触发读法**：同一 base 下两个变更节点 `changes/CHG-…-01`、`changes/CHG-…-02`，报告同一 digest，但一份记 `work/变更请求.md`、一份记扁平 `变更请求.md`。`dedupe_findings` 完全扫不到嵌套节点；`validate_bug_ledger` 的 `seen_keys`（[L244-L249](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L244-L249)）按 `dedupe_key` 字面比较，路径形态不同 → 也不命中。结果 `atlas change run/list` 报无重复，`atlas_check` 也不报，唯一能兜住的是“字面 key 完全相同”的场景。

**建议改法**：`dedupe_findings` 补 `base/*/changes/*/record.json`、`base/*/bugs/*/record.json` 与归档同构，并复用与 `seen_keys` 同一套 `_dedupe_fingerprint` 归一；或把 `seen_keys` 改成按 fingerprint 判重。

- **销账（2026-12-03）**：已修。`_support/bug_backflow.py::dedupe_findings` 候选集扩到活跃与归档的 `changes/*`、`bugs/*`，仍复用 `same()`/`_dedupe_fingerprint` 归一；证据：`tests/test_validate_bug_ledger.py::test_nested_dedupe_across_increment_nodes`（同 digest、`work/变更请求.md` 与扁平 `变更请求.md` 两种路径形态）。

---

### S2. `bootstrap_defect` 可以写入 `requirements/archive/<YYYY-MM>/<base>/`

**结论**：`bootstrap_defect` 没有“归档 base 只读”守卫；`run_closeout_gate` 却明确跳过归档（`archived_requirement`）。RFC §9.1（L487）/§10.1（L496）要求旧资产只读、归档只是镜像。

**证据位置**：[bug_backflow.py](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L174-L199)（L184 取 `target_base`、L199 `dest_parent.mkdir`）；对照 [fact_writeback.py L705-L707](file:///Users/sunwenzhe/Desktop/atlas/_support/fact_writeback.py#L705-L707)。

**触发读法**：活跃 `product/requirements/demo-req/` 已移到 `product/requirements/archive/2026-12/demo-req/`（测试 `test_archived_increment_node_resolves_and_falls_back` 正是这种形态）。此时 `--requirement demo-req#R-01` 的 `resolve_related_requirement` 会唯一回落到归档 base，`requirement_lineage_base` 返回归档目录，随后在 `archive/2026-12/demo-req/changes/CHG-…` 下建节点。归档目录被写入新工作，且会让将来的活跃同名 base 永久撞“slug 复用”。

**建议改法**：在 `_increment_destination` 或 `bootstrap_defect` 里判断 `base.relative_to(requirements).parts` 含 `archive` 即 `BackflowError`，与 `run_closeout_gate` 保持同一口径。

- **销账（2026-12-03）**：已修。`_support/bug_backflow.py::_increment_destination` 解析 `base.relative_to(requirements)`，parts 含 `archive` 即抛 `BackflowError(cause="bug_backflow_invalid")`；证据：`tests/test_bug_backflow.py::BugBackflowTests::test_bootstrap_rejects_archived_base_write`（归档 base 拒绝且不产生 `changes/`）。

---

### S3. 存量会判红：旧顶层节点缺台账仍 FAIL；旧来源材料里的 `record.json` 被当台账

**结论**：RFC §7.1（L389）与 §10.2（L531）承诺“旧顶层节点/旧来源材料只 WARN，不阻断验证与收口”，但另两段代码仍会把它们判红。

**证据位置**：
- [validate_bug_ledger.py L255-L276](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L255-L276)：顶层 `需求变更/缺陷` 无 `record.json` 且非合法分诊 → FAIL。`tests/test_validate_bug_ledger.py#L176-L191` 已把这个行为钉死。所以 `validate_increment_lineage` 虽只 WARN，整个 `atlas_check` 仍因 ledger 的 FAIL 变红。
- [validate_bug_ledger.py L205-L216](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L205-L216) 无条件把 `requirements/*/changes/*/record.json`、`*/bugs/*/record.json` 收进 `record_paths`，随后 [L228-L253](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L228-L253) 按台账校验。旧语义下 `changes/` 是来源材料容器，若里面有 `changes/<x>/record.json` 这类证据 JSON（不是 ledger），`_nested_ledgers` 的 `_ledger_like` 会放过，但 `record_paths` 仍把它读成台账并 FAIL（`validate_record` 缺键 + `requirement.md` 缺失）。

**触发读法**：`requirements/foo/changes/2026-11/record.json` 内容 `{"schema_version":1,"note":"抓包夹具"}`（只有一个 marker，`_ledger_like` 不命中）→ `canonical_ledger` PASS，但 `record:.../record.json` FAIL。

**建议改法**：`record_paths` 增加“先在白名单位置（`is_increment_node`）或顶层 base 自身”的门槛，再决定是否校验；对旧顶层缺台账按新兼容政策统一 WARN，或明确在文档里撤回“只 WARN”的承诺。

- **销账（2026-12-03）**：已修。`validators/validate_bug_ledger.py` 的嵌套 `record_paths` 先过 `is_increment_node` 白名单；旧顶层节点仅“缺台账/非分诊”降为 WARN，关联缺失、报告歧义等真错仍 FAIL；证据：`test_legacy_material_record_json_is_not_a_ledger`、`test_requirement_change_record_passes_and_missing_record_fails`（缺台账断言改 WARN 且无 FAIL）。**〔边界补正 2026-12-03 二轮〕**：上句“关联缺失、报告歧义等真错仍 FAIL”与 RFC §7.3/§10.2“旧顶层变更/缺陷永久 WARN、不阻断”冲突，按 RFC 收口——旧顶层节点的关联缺失/报告歧义也一律 WARN；仅重复权威字段（本分支）、类型↔容器错配（`validate_increment_lineage`）、真实增量节点内台账 schema 非法（`record_paths` 循环）仍 FAIL。

---

### S4. 节点 `requirement.md` 是 symlink 时只 WARN，不 FAIL

**结论**：RFC §7.1（L389）要求 symlink FAIL；`validate_increment_lineage` 把“节点目录存在但 `requirement.md` 是 symlink”归到“旧来源材料 WARN”，从而跳过 `_check_node`。

**证据位置**：[validate_increment_lineage.py L337-L354](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_increment_lineage.py#L337-L354)，关键在 [L347-L352](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_increment_lineage.py#L347-L352)：`if not doc.is_file() or doc.is_symlink(): … "legacy-material" WARN`。

**触发读法**：`changes/CHG-20261202-01/requirement.md -> /tmp/outside.md`（目标存在或不存在都一样）→ 只出一条 WARN “无 requirement.md：旧来源材料语义”，该目录不再进 `_check_node`，类型/关联/record/items 全部不校验。而容器级 symlink、子目录 symlink 都会 FAIL，边界不一致。

**建议改法**：先按目录名判形态——名字匹配 `CHG-/BUG-` 且 `doc` 为 symlink ⇒ FAIL（与 `_valid_increment_dir` 同口径）；只有“不匹配节点名且无 requirement.md”才走 legacy WARN。

- **销账（2026-12-03）**：已修。`validators/validate_increment_lineage.py` 先判节点名 + `requirement.md` symlink ⇒ FAIL，再回落 legacy WARN；证据：`tests/test_validate_increment_lineage.py::test_node_requirement_symlink_fails`（同时断言无 legacy WARN）。

---

### S5. 覆盖/单源领取：同谱系不同节点也放行，与 finish 口径不一致

**结论**：RFC §12.10 #5（L529）要求“卡内 `来源` 必须与 `requirement_root` 指向同一节点”；`verify` 只校验来源是否属于整个谱系并集。

**证据位置**：[workflow_verify.py L287-L309](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_verify.py#L287-L309)：`lineage_refs` 是 base + 全部节点，`if source_ref not in lineage_refs` 才报冒领，否则 `claimed.add(item_id)`。对照 [workflow_finish.py L800-L806](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_finish.py#L800-L806) 的 finish 口径是 `normalize(source) != req_root_rel`，严格按节点。

**触发读法**：卡 `requirement_root = product/requirements/r-a`（base），领取表来源写 `product/requirements/r-a/changes/CHG-20261202-01#R-09`。`source_ref` 在 `lineage_refs` 内 → `claimed` 记 R-09，零 finding；于是 change 节点的条目被 base 卡“算作已覆盖”。同一张卡到 finish 时才因 `requirement_closeout` 的严格比较被拦，形成 verify 通过、finish 卡死的晚失败。现有 `test_requirement_root_rejects_cross_root_claim`（L1196）只测了跨 base（a vs b），没测同谱系不同节点。

**建议改法**：`group["cross"]` 的判断改为与 `normalize_requirement_ref(card["dir"])`（或 `card["declared"]`）比较；`lineage_refs` 仅用于“来源指向未知路径”的文案。

- **销账（2026-12-03）**：已修。`_support/workflow_verify.py::requirement_root_findings` 先判来源在谱系外（未知路径），再用 `normalize_requirement_ref(card["dir"])` 判是否同一节点，不同即报“同谱系跨节点冒领”；证据：`tests/test_atlas_workflow.py::test_same_lineage_cross_node_claim_is_rejected`（含同节点正控）。

---

### S6. RFC §6.2 要求的 `lineage` 机器读面未实现，`lineage_status` 成死代码

**结论**：RFC §6.2（L346）要求 `atlas change list --target` 与 `atlas workflow verify` 的 JSON 带 `lineage: {base_status, open_changes, open_bugs, lineage_status}`；实际两个输出都没有。

**证据位置**：
- [atlas_bug.py L225-L240](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L225-L240)：`list` 输出 `{"changes": rows, "bugs": rows}`，两份相同的数组，无 `lineage`。
- [atlas_workflow.py L682-L690](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_workflow.py#L682-L690)：verify JSON 只加 `requirement`，无 `lineage`。
- [workflow_plan.py L753-L773](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L753-L773) 的 `lineage_status` 全仓只被 `tests/test_bug_workflow_integration.py#L668` 调用。

**影响**：M288 证明的是一个没有生产消费者的纯函数；`atlas change list` 也无法按 base 给出 `open_changes/open_bugs`。

**建议改法**：在 `list --target <base>` 与 verify JSON 中直接调用 `lineage_status(resolve_requirement_root(...))` 输出；`list` 的 `changes`/`bugs` 应按节点类型分流（`node.parent.name`）而不是同一份 rows。

- **销账（2026-12-03）**：已修。`scripts/atlas_bug.py` 的 `list --target <可解析 base>` 输出 `lineage` 四键，并按 `requirement_type`（父容器 `changes`/`bugs` 兜底）分流 `changes`/`bugs`；`scripts/atlas_workflow.py` verify 成功 JSON 增 `lineage`；证据：`tests/test_validate_increment_lineage.py::test_change_list_target_emits_lineage_and_splits_rows`、`tests/test_atlas_workflow.py::test_verify_json_success_line_requirement_key` 的 lineage 断言。

---

### S7. 门触发面被文档写宽：`validate_increment_lineage` 实际只由 `atlas_check` 触发

**结论**：RFC §7.1（L389）与 [gates.md L65](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L65) 都写触发为“`atlas_check` / `atlas change`、`atlas bug` 落盘后 / `atlas workflow verify`”；代码里只有 [atlas_check.py L76](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L76) 引用它（全仓 grep 只有 `atlas_check` 与测试）。

**触发读法**：`atlas change run` bootstrap 出一个类型与容器交叉、或缺 `基线需求状态` 的节点（只要 `validate_record` 过得去），写入当下不会红；要等下一次 `atlas check`。`atlas workflow verify` 也不会跑它。

**建议改法**：要么在 `atlas_bug.run` 落盘后与 `workflow verify` 里显式跑该 validator，要么把 RFC/gates 的触发列改成“仅 atlas_check”。

- **销账（2026-12-03）**：已修。`scripts/atlas_bug.py` 在 bootstrap 与 apply 落盘后跑 `_assert_increment_lineage`（只取本谱系 FAIL），失败 `BackflowError(cause="increment_lineage_invalid")`；`scripts/atlas_workflow.py::_verify_change_backflow` 在评审/回推前跑同一门并 pause；新增 cause `increment_lineage_invalid`；证据：`tests/test_bug_backflow.py::BugBackflowTests::test_increment_lineage_gate_after_write`、`tests/test_bug_workflow_integration.py::test_verify_runs_increment_lineage_gate`。

---

### S8. 假绿用例：多处只断言 WARN 出现，未断言“不应 FAIL”；M288 不触达写路径

**结论**：测试不足以证明 FAIL/WARN 边界与写集。

**证据位置**：
- [tests/test_validate_increment_lineage.py L103-L107、L120-L124、L126-L130、L197-L203、L213-L217](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_increment_lineage.py#L103-L130)：只 `assertTrue(hits)`，没有断言 `result.status == "WARN"` 或 `!= "FAIL"`；将来同一场景多出一条 FAIL 仍绿。对比 [L205-L211](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_increment_lineage.py#L205-L211) 有 `assertEqual(status, "WARN")`。
- [tests/test_bug_workflow_integration.py L661-L673](file:///Users/sunwenzhe/Desktop/atlas/tests/test_bug_workflow_integration.py#L661-L673)：M288 只是新建 base + 节点后读 `lineage_status`，从未调用任何可能改写 base 的命令，标题“base 状态不被改写”是自证。
- [tests/test_validate_bug_ledger.py L347-L352](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L347-L352) 断言整体 PASS，但 `_increment_node`（[L312-L318](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L312-L318)）没有 `基线需求状态`、没有 `条目总数`，这样的节点跑 `validate_increment_lineage` 必 FAIL；用例只证明了 ledger 白名单，不证明“合法节点”。
- [tests/test_bug_workflow_integration.py L676-L686](file:///Users/sunwenzhe/Desktop/atlas/tests/test_bug_workflow_integration.py#L676-L686) 用 `_make_bug_fixture` 的嵌套节点（由 [make_requirement_root L852-L884](file:///Users/sunwenzhe/Desktop/atlas/tests/test_atlas_workflow.py#L852-L884) 生成，同样缺 `基线需求状态`/`条目总数`）跑 finish，却从不跑新 validator；也就是说“在合法节点上 finish”没有被端到端证明。
- 没有覆盖：嵌套 dedupe、归档 base bootstrap、同谱系跨节点领取、`.name` 歧义。

**建议改法**：WARN 类用例统一加 `assertEqual(result.status, "WARN")`；M288 改成真正跑 finish 的写集断言（或明确降级为纯函数测试并改标题）；给嵌套夹具补 `基线需求状态`/`条目总数`，并在 finish 用例后追加 `lineage.validate(...).status == "PASS"`。

- **销账（2026-12-03）**：已修。WARN 用例加 `status=="WARN"` 与 `!= "FAIL"`；M288 改名为 `test_lineage_rollup_closed_base_with_open_defect` 并注明纯函数面，真实写路径另由 `test_closeout_gate_blocks_base_with_pending_increment` 覆盖；`_increment_node` 与 `make_requirement_root` 补 `基线需求状态`/`条目总数`，嵌套节点条目改 R-03 避免谱系重复；finish 用例追加 `lineage.validate(...).status == "PASS"`；补齐嵌套 dedupe、归档 bootstrap、同谱系跨节点、`.name` 歧义四类用例（见上）。

---

## 可以缓

### N1. `_apply_transaction` 产品文档原地写 + 先写后记账，崩溃会留半截

**证据位置**：[bug_backflow.py L641-L649](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L641-L649)：`path.write_text(simulated[rel])` 之后才 `journal.append(...)`，且 journal 只在内存。进程被杀/磁盘满时既可能截断文档，回滚也不会包含该路径（`atomic_write_bytes` 只在 `except` 回滚时用）。该写法可能是存量，但本次改动让嵌套节点也走这条路径。

**建议改法**：改为 tmp+`os.replace` 原子写，并在写之前把旧字节记入 journal。

- **销账（2026-12-03）**：已修。`_support/bug_backflow.py` 新增 `_atomic_write_text`（tmp+fsync+`os.replace`）；`_apply_transaction` 先 `journal.append` 再原子写，`_bump_version_and_change` 也改原子写；证据：`tests/test_bug_backflow.py::BugBackflowTests::test_version_bump_is_atomic_not_in_place`（注入半截写+异常，目标文件仍完整）。

---

### N2. 写临时目录在容器内、失败可留隐藏目录；`--auto-stage` 失败不可重入

**证据位置**：[bug_backflow.py L199-L200](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L199-L200) 的 `mkdtemp(dir=dest_parent)` 直接在 `changes/`/`bugs/` 下建 `.CHG-…` 临时目录；异常路径有 `rmtree`，但进程崩溃会留下它，`validate_increment_lineage` 会当作“旧来源材料”WARN，`_inventory` 也不会列。另 [atlas_bug.py L279-L288](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L279-L288) 先 bootstrap 再 `--auto-stage`，`git add` 失败（非 git/被 ignore）时节点已落盘，重跑只会得到“落点已存在”。

**建议改法**：临时目录移到 `requirements/.tmp/` 或系统 tmp 但保证同卷；失败时显式清理；auto-stage 失败要么回滚节点要么允许幂等续跑。

- **销账（2026-12-03）**：已修。`bootstrap_defect` 的 `mkdtemp` 改到 `requirements/.tmp/`（同卷 rename，崩溃残留不进 `changes/`/`bugs/`）；`scripts/atlas_bug.py` 在 `--auto-stage` 失败时 `rmtree` 回滚刚建节点再抛出；证据：`tests/test_bug_backflow.py::BugBackflowTests::test_auto_stage_failure_rolls_back_new_node`。

---

### N3. 台账根目录的大小写变体 `Record.json` 逃过两道扫描

**证据位置**：[validate_bug_ledger.py L150-L151](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L150-L151) `if cur == req_root: continue` 跳过根目录所有文件，而 `record_paths`（[L205](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L205)）是大小写敏感的精确 `record.json`。因此 `requirements/<base>/Record.json` 既不在白名单也不被报嵌套。测试只覆盖了嵌套层的 `Bugs/Record.json`（[test_validate_bug_ledger.py L115-L118](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L115-L118)）。

**建议改法**：根目录只允许精确 `record.json`，其余大小写变体按嵌套台账 FAIL。

- **销账（2026-12-03）**：已修。`validators/validate_bug_ledger.py::_nested_ledgers` 在 `cur == req_root` 时扫描 `casefold()` 同名的非精确文件并计入 `found`，`canonical_ledger` FAIL；证据：`tests/test_validate_bug_ledger.py::test_root_case_variant_record_json_fails`。

---

### N4. `inventory` 漏列 `changes/`/`bugs/` 下直接文件；`list` 两类不分流

**证据位置**：[atlas_bug.py L191-L197](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L191-L197) 只收 `child.is_dir()`，而 [validate_increment_lineage.py L343-L346](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_increment_lineage.py#L343-L346) 对直接文件 WARN；RFC §4.4 把“直接放文件”也算旧来源材料。`list` 的 `changes`/`bugs` 返回同一份 rows（[atlas_bug.py L239](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L239)）也容易误读。

**建议改法**：inventory 增加 file 级条目（复用 validator 的分类）；`list` 按节点父目录分流。

- **销账（2026-12-03）**：已修。`scripts/atlas_bug.py::_inventory` 把容器下直接文件与无 `requirement.md` 子目录都记为 `type: unknown` 旧来源材料；`list` 已按节点类型分流（同 S6）；证据：`tests/test_validate_increment_lineage.py::test_inventory_lists_direct_files_under_containers`。

---

### N5. 文档比代码宽的其余两处：`gates.md` ④/⑥

**证据位置**：[gates.md L65](file:///Users/sunwenzhe/Desktop/atlas/shared/gates.md#L65) 写“④ base 内 CHG-id / BUG-id 唯一、不复用”和“⑥ base 冻结后不追加、不改写”。`validate_increment_lineage` 目前只校验“谱系条目 ID 唯一”和“各节点 items 行数=声明总数”，没有基线哈希/节点 ID 复用检测。文件系统天然保证同容器内不重名，所以影响有限，但这两条是文档承诺，不是机器判据。

**建议改法**：要么补判据，要么在 gates 里注明“靠文件系统 + 人工”。

- **销账（2026-12-03）**：已修（文档口径对齐）。`shared/gates.md` ④ 注明同容器重名靠文件系统、跨归档复用靠人工；⑥ 注明 base 冻结后“不追加/不改写”归 git 审计（RFC §7.3 显式盲区），机器只判行数与谱系条目 ID 唯一；证据：`tests/test_validate_increment_lineage.py::test_gates_doc_scope_matches_validator`。

---

## 我没有验证到的部分

- 未实际运行 `atlas_check`、`atlas change`、`atlas workflow verify/finish` 或 pytest，所有触发条件均按代码路径静态推演，未取得真实红绿证据。
- 未验证归档节点在 `validate_increment_lineage` 全链路下的表现；现有测试只覆盖 `resolve_requirement_root` / `logical_requirement_root_ref`（`test_archived_increment_node_resolves_and_falls_back`），没有对归档 nested 节点跑 validator。
- 未验证“活跃 base 与归档 base 同名复用”时，显式 `requirements/archive/<YYYY-MM>/<base>/...` 路径是否还可达（`resolve_requirement_root_by_slug` 会因 collision 返回 None，但没有任何用例覆盖）。
- 未验证并发写（两个 `bootstrap_defect` 同时取 `_next_lineage_item_id`）与进程崩溃下的真实原子性；结论来自代码结构，不是故障注入。
- 未接触真实存量仓库，存量兼容结论来自合成夹具与代码分支；`product/bugs/`、`.atlas/bugs/` 之外是否还有别的旧落点，需要真实仓库取样。
- 未检查 `.atlas/validators` 装配副本是否已包含新增的 `validate_increment_lineage.py`（装配由 install 流程保证；缺文件时 `atlas_check` 会 SKIP 而非 FAIL，这本身是一个值得单独确认的部署面）。

---

## 第二轮销账（2026-12-03，针对二轮复核三条残余 + 两项实机验证）

### 二轮-1（S3 边界补正）：旧顶层关联/歧义降 WARN

- **销账（2026-12-03 二轮）**：已修。[validate_bug_ledger.py](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L280-L297) 对旧顶层变更/缺陷节点：`field_findings`（重复权威字段）仍 FAIL；`relation_findings`（关联缺失/非法）与 `ambiguity`（报告歧义）一律 WARN，不再阻断。真正非法内容仍在别处 FAIL：类型↔容器错配归 `validate_increment_lineage._check_node`，真实增量节点内台账 schema 非法归 `record_paths` 循环。证据：[test_validate_bug_ledger.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L263-L273) `test_standalone_defect_without_related_requirement_warns`、[test_validate_bug_ledger.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L293-L313) `test_flat_report_path_and_ambiguity`（均断言 `status=="WARN"` 且无 FAIL）。

### 二轮-2（`.tmp` 假 FAIL）：扫描排除 + bootstrap 双向清理

- **销账（2026-12-03 二轮）**：已修。[validate_bug_ledger.py](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_bug_ledger.py#L186-L189) 的需求根扫描排除 `.tmp`（与 `archive` 同列），SIGKILL 残留 `.tmp/<node>.<rand>/record.json` 不再被当嵌套台账。[bug_backflow.py](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L184-L192) 新增 `_prune_empty_dir`，[bootstrap_defect](file:///Users/sunwenzhe/Desktop/atlas/_support/bug_backflow.py#L246-L260) 用 `finally` 在成功（rename 后）与异常（rmtree 后）两条路径都清空 `.tmp/`。证据：新增 [test_validate_bug_ledger.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_validate_bug_ledger.py#L388-L402) `test_tmp_crash_residue_is_not_a_ledger`；实机验证见下「验证 A」。

### 二轮-3（S7 连坐 + 预算）：即时门收窄到本节点

- **销账（2026-12-03 二轮）**：已修。[validate_increment_lineage.py](file:///Users/sunwenzhe/Desktop/atlas/validators/validate_increment_lineage.py#L298-L332) 新增 `validate_node(root, node)`，只校验 `req_root` 自身。[atlas_bug.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_bug.py#L85-L92) 与 [atlas_workflow.py](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_workflow.py#L473-L480) 的 `_increment_lineage_failures` 改调 `validate_node`，不再全仓 `validate(root)` 后按 base 过滤 ⇒ 同 base 的历史坏节点不再连坐其它卡；`req_root` 为 base（非增量节点）时返回 SKIP，不阻断。既有 `increment_lineage_invalid`（charged=True）保留：收窄后失败只来自本节点，扣预算可归因。证据：[test_bug_backflow.py](file:///Users/sunwenzhe/Desktop/atlas/tests/test_bug_backflow.py#L308-L323) `test_increment_lineage_gate_scoped_to_node_not_siblings`（同 base 坏兄弟不连坐好节点，坏节点自身仍红）。

### 验证 A：真实 `.tmp` 崩溃残留（SIGKILL）后不 FAIL

构造：子进程内 `bug_backflow.bootstrap_defect` 在 record.json 写满、`os.rename` 前 `SIGKILL` 自身（exit 137），得真实残留：

```
$ find /tmp/atlas-crash-repo/product/requirements -mindepth 1 | sort
.../requirements/.tmp
.../requirements/.tmp/CHG-20261203-01.m__7mwyl/record.json
.../requirements/.tmp/CHG-20261203-01.m__7mwyl/requirement.md
.../requirements/.tmp/CHG-20261203-01.m__7mwyl/items.md
.../requirements/.tmp/CHG-20261203-01.m__7mwyl/work/变更请求.md
.../requirements/baseline/{requirement.md,items.md,changes}
```

据残留跑两级门（真实校验器经 `.atlas/validators/` symlink 挂入）：

```
$ python3.12 validators/validate_bug_ledger.py --root /tmp/atlas-crash-repo
[PASS] canonical_landing —— 未发现 legacy 双变更/缺陷落点
[PASS] canonical_ledger —— 未发现嵌套机器台账
[PASS] defect_records —— 无变更/缺陷台账记录
Final status: PASS   (rc=0)

$ python3.12 scripts/atlas_check.py --root /tmp/atlas-crash-repo --fast
  ok   validate_bug_ledger        Final status: PASS
  ok   validate_increment_lineage 结果：PASS
OK   (rc=0)
```

另验证 bootstrap 清理：正常成功路径与注入 `os.rename` 抛错路径，事后 `requirements/.tmp` 均不存在（`success .tmp exists: False` / `exception .tmp exists: False`）。

### 验证 B：`test_c_reanchor_writer_advances_epoch` 反复失败归因 = 环境配置，非回归

- 连续 5 次单跑：5/5 失败，同一断言 [test_apply_record.py L356](file:///Users/sunwenzhe/Desktop/atlas/tests/test_apply_record.py#L356) `assert git(fresh, "cat-file", "-e", old_a).returncode != 0`（实际 `0 != 0`，`old_a` 在 fresh 克隆中仍存在）。
- 机制：本机 `init.defaultBranch` 未设 ⇒ git 默认 `master`。`init_repo` 用 `git init -q` 建 `master`；`git clone orig rewritten` 后 `git checkout --orphan rewritten` + `git branch -M main` 只重命名当前分支，遗留 `refs/heads/master` 仍指向旧历史（含 `old_a`）；`git clone file://rewritten fresh` 取全部 heads ⇒ `old_a` 被带入。最小复现：`fresh` 的 `for-each-ref` 同时含 `refs/heads/main` 与 `refs/heads/master`。
- 判定：环境（git 默认分支名）问题，非本次改动回归。该用例在 [L356](file:///Users/sunwenzhe/Desktop/atlas/tests/test_apply_record.py#L356) 早于任何被测代码即失败，且只加载 `_support/solution.py` / `_support/solution_seal.py` / `validators/validate_apply_record.py`（本轮均未改动）。
- 反证：注入 `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=init.defaultBranch GIT_CONFIG_VALUE_0=main` 后单跑 `1 passed`。未修改该用例（环境口径问题，不属本轮改动面）。

### 附带收口（本轮改动引发的两处门禁）

- **M254 幽灵钉**：改名 `test_rejects_standalone_defect_without_related_requirement` → `test_standalone_defect_without_related_requirement_warns` 时丢了 `M254` 字面量，`test_pin_implementation_real_repo` 报幽灵钉 `['M254']`。已在 docstring 保留 `M254` 标注（判据随 RFC 收口改为 WARN），复跑通过。
- **docs/map 行数锚**：`docs/map/cli.md` 三处声明因本轮加行而过期（`scripts/atlas_workflow.py` 1270→1264、`_support/bug_backflow.py` 984→996、`validators/validate_bug_ledger.py` 317→324），已按实况同步；`test_map_claims_fresh` 复跑通过。
