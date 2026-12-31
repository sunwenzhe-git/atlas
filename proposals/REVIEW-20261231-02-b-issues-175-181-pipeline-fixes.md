# REVIEW-20261231-02-b · 独立评审 B 路（RFC-20261231-02，#175–#181）

- **评审角色**：B 路（最小性 / 契约一致性 / 可落地 / 测试与门覆盖 / 仓规对齐，fresh-context 只读）
- **评审对象**：`proposals/RFC-20261231-02-issues-175-181-pipeline-fixes.md`（r1）
- **基线**：`5a5687b`（`v0.7.0-beta.13`）
- **结论（r1）**：`修后通过`（1 Critical + 5 Major + 6 Minor）

---

## 必做核查结论

| 核查项 | 结果 | 证据 |
|---|---|---|
| 编号与台账（RFC / M / D） | 通过 | `RFC-20261231-02` 全仓唯一；`shared/gates.md` 与 `tests/` 末条均为 `M449`，`M450–M456` 未占用；`DESIGN.md:714` 末条 `D246`，`D247` 未占用 |
| 门准入纪律（`RFC-20261223-03` §2.1(a)） | 通过（附注 m3） | A–G 均不新增 `atlas_check` 门、不将 WARN 升 FAIL、不扩退出码集合 |
| 跨项目硬约束（`global-rules.md` §1） | 通过 | 无具体框架/ORM/前端框架名泄漏 |
| 占位符禁令（`global-rules.md` §5） | 通过 | `TODO` / `TBD` / `待补充` / `待定` 等零命中 |
| 后置措辞登记（`global-rules.md` §11 / `AGENTS.md`） | 通过 | 无未登记后置措辞 |
| 人工确认门（`global-rules.md` §7） | 通过 | §5 六个拍板点覆盖七子案与实质取舍 |
| DR1 合规（子案 G / #181） | 通过 | 引用旧锚 `DESIGN.md:713`（`D245`）、`RFC-20261230-02` 子案 E（E-1）、`tests/test_atlas_workflow.py:1340`；独立复现 6 条用例与 RFC 一致 |

---

## Findings 分级清单（r1）

### Critical

1. **C1（子案 A / #175）：指引的 `atlas change` 命令缺必填参数**
   - `scripts/atlas_bug.py:345-363` 要求新建增量节点必须传 `--report <path>` 与 `--stage <prod|integration|test>`；RFC 建议命令漏了这两个必填参数，照抄必败。另需注明 `meta.get("requirement_root")` 异常时回退 `<base>`。

### Major

2. **M1（子案 E / #179）**：`reviewed_worktree_edits`（`_support/workflow_finish.py:576-581`）早于 `change_set.worktree_staleness`（`:582`）直接早退；`worktree_staleness` 无 `git_mode` 且 `_staleness_diagnosis` 未算 `added`；多树须用 `scope_core.split_tree_path` 或显式 fail-closed。
3. **M2（子案 E / #179）**：漏列只读镜像 `_support/workflow_progress.py:228-231, 482, 487`（`_scope_drift` 与 `reviewed_worktree_edits`），需同口径或显式声明差异，并同步 `shared/gates.md:55`。
4. **M3（子案 B / #176）**：漏列 `_support/solution.py:4323, 4328` 与 `tests/test_requirement_only_mode.py:632` 调用点；扫描首部不能遇第一个非碰撞元数据行就停（应扫完整个连续前导 `**key**：` 段，仅剔碰撞键），且需处理多行键 `fact_snapshot`。
5. **M4（子案 F / #180）**：漏列 `:683`（`snapshot`）、`:1555`（`sync_closed_changes_into_base`）调用点与 `metadata_files`；`_stage_with_retry` 在失败时会写 `stage_retry` (`pending: True`)，M455 须补「拒收 → 恢复工作区与索引一致 → 重试成功」闭环断言。
6. **M5（契约同步面）**：§3 需精确对位 `shared/gates.md:55, 69, 93, 166` 四行，并注明 `docs/guide/changelog.md` 为生成物、只改根 `CHANGELOG.md`。

### Minor

7. **m1（子案 G / #181）**：`2 + 2 = 4` 笔误修正；§5.6 明示是否顺手在 `D245` 行内（不增减行）补 `(子案 E 括号收窄由 D247 修订)`。备注：`duty-review/QUEUE.md:296` 留有 `RFC-20261230-02` 旧状态注记（范围外）。
8. **m2（行号微差与顶层 base 断言）**：修正 `bug_backflow.py`（`398-427` / `797-821` / `949-955`）、`workflow_finish.py`（`252-389` / `392` / `548-587`）、`fact_writeback.py`（`729-760`）、`test_bug_backflow.py`（`1693-1734` / `1764,1775`）、`atlas_workflow.py`（`284-320`）；M452/M453 补顶层 base 自身断言；注 `slug == "archive"` 属防御性冗余。
9. **m3（子案 F / #180）**：头部「不适用（非门类）」补半句说明 F 为收紧既有 `_check_stage_inputs` 一致性守卫。
10. **m4（验收断言完整性）**：M450 补非 `completed` 负断言；M454 补 `check_task_review_passed`、`mode_changed` 与 CRLF 用例；M452 分开测 `ac` 与 `error` 分支。
11. **m5（三层联动税）**：批末须运行 `sync_artifacts.py` 与 `ATLAS_TEST_ENV=macos` 全量并核对三件套。
12. **m6（子案 G 注释同步）**：`tests/test_atlas_workflow.py:1343` 的 M443 注释一并更新。

---

## r2 复评记录（只读，基线 `5a5687b`）

- **结论（r2）**：`通过`（全部 r1 Critical / Major / Minor 已闭环，零新引入规则违例或契约冲突；附 2 条非阻断实现提示）

### r1 问题逐项核销

- **C1 / M1–M5 / m1–m6**：全部已闭环。`_support/workflow_progress.py` 已导入 `workflow_finish`，`tests/test_guarded_continuation.py` 对 `fact_writeback`/`apply-attempts` 无禁入限制；后置措辞、占位符、框架名均零命中；`shared/gates.md:55,69,93,166`、`shared/closeout.md:60`、`rings/facts/reference.md:541`、`DESIGN.md` `D245`/`D247` 零冲突。

### 非阻断实现提示（落刀时顺手留意）

1. **r2-m1（子案 B）**：多行 `fact_snapshot` 剥离须同时遇空行即停。
2. **r2-m2（行号微差）**：`validate_review_anchor` 调用 `other_increment_doc_excludes` 实为 `_support/bug_backflow.py:1385`；`workflow_progress.py::_scope_drift` 可沿 `declared_review_extras` 先例经 `workflow_finish._attempt_written_hashes(root, task)` 注入。

