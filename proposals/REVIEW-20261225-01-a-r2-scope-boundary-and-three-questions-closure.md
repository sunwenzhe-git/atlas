# REVIEW-20261225-01-a-r2 · 最小实现边界与三问落盘门（A 路 r2 窄复核）

- **对象**：`proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md`（r2）及 `research/decisions/2026-12-25-scope-boundary-and-three-questions-closure.md`
- **结论**：**通过**（0 Critical / 0 Major / 3 条落刀实现精度提示）
- **方式**：只读 fresh-context 窄复核（对照 r1 双评 `REVIEW-20261225-01-a/b`、r2 §5 处置表、6 处核心源码基线，并只读实跑 `decision_record_check.py --json`、`repo_surface.py --root . --json`、`atlas_check.py --fast`、`closeout_derive.py --diff-base HEAD`）。未修改仓内文件。
- **留痕说明**：本文件由主会话按 A 路 r2 评审人返回文本落盘，结论与分级未改。

## r1 Findings 逐条实质解决核验

1. **A-C1 / B-M1**（`owner_confirmed` 否定/占位洗白 + 第 2/3 问自我豁免 + `evidence` 占位词）→ **已实质解决**：`FOCUS_EVIDENCE_PLACEHOLDERS` 与 `OWNER_CONFIRMED_NEGATIONS` 单源定义；第 1 问命中否定/占位仍抬 `warn_floor = True`，第 2/3 问 `answer == "有"` 恒抬 `warn_floor = True`；不与 `tests/test_validators.py:3503` 冲突；§4 补 `M401`/`M402`，§4.5 留出案 1 补对抗与反面包对照。
2. **A-M1 / B-M2**（`atlas_review.py::build_background` 未从 `active_task["requirement_root"]` 解析落点）→ **已实质解决**：复用 `active_task.get("requirement_root")` / `--requirement` 回退解析真实 `req_root`，守住 `tests/test_atlas_review.py:515-521`（不含 `"Given"`），追加原始来源对照指针，§4 补 `M405`。
3. **A-M2 / B-M4**（行内反引号剥除绕过、`已收口`、`solution_task.py`、归档只读、双反引号与 `## 2.` 冲突）→ **已实质解决**：取消行内反引号剥除，仅 `strip_fences` + 跳过固定引用说明行；跳过只读 `requirements/archive/`，非归档覆盖 `{已确认, 已拆, 已收口}` 并复用至 `_support/solution_task.py:495-575`；`render_requirement_doc` 改为缺失时幂等追加无编号节 `## 需求来源与补充假设`；§4 补 `M404`。
4. **A-M3**（`--schema-version 1` 绕过、`null`/非 dict 防御、先校验再建目录、键闭集）→ **已实质解决**：`validate_review_report.py` 独立于 `schema_version` 校验，强制顶层/条目键闭集与 `files` 规范，`focus_questions_warn_floor` 安全返回 `False`；`cli_review_convert.py` 在 `findings.mkdir` 前完成校验；§4 补 `M403`。
5. **B-M3 / A-m1 与其余 Minor** → **已实质解决**：测试清单、13 键同步、`shared/independent-review.md:222`、`shared/closeout.md:151`、M401+ 编号、`docs/map/` 与 T3 过渡边界均已闭环。

## 基线与门工具实跑复核

- `python3 scripts/decision_record_check.py --json`：`ok: true`，`violations: []`。
- `python3 scripts/repo_surface.py --root . --json`：`ok: true`，`duplicates: []`。
- `python3 scripts/atlas_check.py --fast`：exit 0，`后置登记`、`仓库面治理`、`写面残留` 均 `ok`。
- `python3 scripts/closeout_derive.py --diff-base HEAD`：exit 0。

## 落刀实现精度提示（不阻塞通过）

1. `_support/review_policy.py` 占位/否定匹配精度：`<...>` 用整串全匹配 `^<.*>$`；`无`/`否`/`no`/`na`/`n/a`/`none`/`false`/`-`/`—` 用去空白小写整词匹配（防 `"已与 owner 确认，无异议"` 误判），`未确认`/`待确认`/`待需求方确认`/`todo`/`tbd` 兼顾前缀/子串匹配（防 `"未确认，待沟通"` 漏放）。
2. `scripts/cli_review_convert.py`：即使未传 `--require-focus-questions` 且 `executor` 非 `session`，只要 `"focus_questions" in payload`，亦应校验并透传，避免 `validate_review_report.py` 因 `"focus_questions" in data` 判红。
3. `scripts/atlas_review.py`：解析 `--requirement` 传 `.../requirement.md` 文件路径时先取 `.parent` 再进 `resolve_requirement_root`，并捕获 `(LayoutError, OSError)` 以兼容 `tests/test_atlas_review.py:567`（`--requirement custom/req.md`）。
