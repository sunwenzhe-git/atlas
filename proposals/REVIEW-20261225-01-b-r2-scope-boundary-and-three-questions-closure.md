# REVIEW-20261225-01-b-r2 · 最小实现边界与三问落盘门（B 路 r2 窄复核）

- **对象**：`proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md`（r2）及 `research/decisions/2026-12-25-scope-boundary-and-three-questions-closure.md`
- **结论**：**通过**（0 Critical / 0 Major / 2 条落刀提示）
- **方式**：只读 fresh-context 窄复核（对照 r1 双评 `REVIEW-20261225-01-a/b`、r2 §5 处置表、指定测试与契约文件，并只读实跑 `decision_record_check.py --json`、`git diff --name-only`、`closeout_derive.py --diff-base HEAD`）。未修改仓内文件。
- **留痕说明**：本文件由主会话按 B 路 r2 评审人返回文本落盘，结论与分级未改。

## r1 全部 Critical / Major / Minor 处置核验

| r1 Finding | 核验结论 | 实证摘要 |
|---|---|---|
| A-C1 / B-M1 | **已实质解决** | `FOCUS_EVIDENCE_PLACEHOLDERS` + `OWNER_CONFIRMED_NEGATIONS` 单源排斥；仅第 1 问允许非否定/非占位 `owner_confirmed`，第 2/3 问恒抬 `warn_floor`；`M401`/`M402` 与留出案 1 补齐 |
| A-M1 / B-M2 | **已实质解决** | 从 `active_task["requirement_root"]`（及 `--requirement` 回退）经 `resolve_requirement_root` 解析真实落点并注入对照指针，保留 `.atlas/tasks/<unit>/prd.md` 守住 `test_atlas_review.py:515`；`M405` 补齐 |
| A-M2 / B-M4 | **已实质解决** | 取消行内反引号剥除（只剥围栏 + 跳过固定引导前缀行）；豁免 `requirements/archive/` 只读区，非归档覆盖 `{已确认, 已拆, 已收口}` 并复用至 `_support/solution_task.py`；`render_requirement_doc` 幂等追加无编号节 `## 需求来源与补充假设` |
| A-M3 / B-m1 | **已实质解决** | `validate_review_report.py` 独立于 `schema_version` 校验（`"focus_questions" in data or data.get("focus_questions_required") is True`），严格键闭集与 `files` 规范，`cli_review_convert.py` 写盘前校验 exit 2；`M403` 补齐 |
| B-M3 / A-m1 | **已实质解决** | 测试列表补齐 `test_atlas_workflow.py:3322,:3797`、`test_multi_repo_review_scope.py:87,96`、`test_bug_workflow_integration.py:589` 及更正 `tests/test_skill_onegate.py`（按 `proposals/README.md:51` 正断言 + 删/移变异）；`13 键` 同步到齐 |
| A-m2 / A-m3 / B-m2 / B-m3 / B-m4 | **已实质解决** | 复用 §5 完整词表、无 `≥120` 字符重复正文、不写框架名、`shared/independent-review.md:222` / `shared/closeout.md:151` 同步守锁、M401+ 编号、`docs/map/` 与 T3 过渡边界补齐 |

## 实测复核

- `python3 scripts/decision_record_check.py --json`：`ok: true`，6 份记录全绿。
- `git diff --name-only` 仅 `duty-review/QUEUE.md`；`python3 scripts/closeout_derive.py --diff-base HEAD` 计 5 个文件（含 4 个未跟踪提案/留痕文件），0 个 atlas 自有对账面，D156 触发 (a)/(b) 与留出验证设计自洽。

## 落刀提示（不阻塞通过）

1. `tests/test_bug_workflow_integration.py:589`（`test_verify_session_binding_survives_backflow_restage`）走 `session` 模式且手写无 `focus_questions` 的 `cli.json`，落刀时同步补全夹具。
2. `scripts/atlas_review.py` 解析显式 `--requirement .../requirement.md` 文件路径时先取 `.parent` 再进 `resolve_requirement_root`。
