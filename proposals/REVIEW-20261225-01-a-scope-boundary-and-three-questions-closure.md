# REVIEW-20261225-01-a · 最小实现边界与三问落盘门（A 路 r1）

- **对象**：`proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md`（r1）及 `research/decisions/2026-12-25-scope-boundary-and-three-questions-closure.md`
- **结论**：**修后通过**（1 Critical + 3 Major + 3 Minor）
- **方式**：只读独立评审（fresh context）。核验源码 `file:line`、`decision_record_check.py`、重跑 `git diff --name-only` 与 `python3 scripts/closeout_derive.py --diff-base HEAD`。未修改仓内文件。
- **留痕说明**：本文件由主会话按 A 路评审人返回文本落盘，结论与分级未改。

## Critical

### C-1. `focus_questions_warn_floor` 将任何非空字符串视为 `owner_confirmed` 已确认——否定词/占位词直接把未确认越界洗白为 `PASS`（命中 `duty-review/bugs.md:46` 病案）
- **证据**：`proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md:69-82`；`_support/review_policy.py:249-256`（`signed_str` 仅检查 `isinstance(value, str) and bool(value.strip())`）。
- **风险与失效路径**：
  1. 子代理诚实发现越界（`answer: "有"`）但尚无确认时，若按自然语言填写 `"owner_confirmed": "无"` / `"否"` / `"未确认"` / `"待确认"` / `"待需求方确认"` / `"N/A"` / `"-"` / `"—"` / `"TODO"`，非空字符串判定反而为 `True`（极性反转），`focus_questions_warn_floor` 判定「已确认」，`calculate_status` 返回 `PASS` 并放行 `atlas workflow finish`。
  2. 同根问题：`validate_focus_questions` 对 `evidence` 仅校验非空字符串时，`"无"` / `"N/A"` / `"-"` / `"TODO"` / `"<核对范围>"` 亦可过形态关。
- **最小可行建议**：
  1. 在 `_support/review_policy.py` 定义占位/否定词拒收集（复用 `shared/global-rules.md` §5 词表并包含 `无`、`否`、`未确认`、`待确认`、`待需求方确认`、`N/A`、`NA`、`-`、`—`、`–` 及 `<...>` 尖括号模板形态，参考 `scripts/decision_record_check.py:38,74-79`）。
  2. `focus_questions_warn_floor` 中，仅当 `owner_confirmed` 为非空字符串且不在上述否定/占位集合内时才视为已确认（写 `"无"`/`"未确认"` 仍抬 `warn_floor = True` 触发 `WARN`）；同时在 `validate_focus_questions` 中拒绝 `evidence` 为空占位/模板尖括号。

## Major

### M-1. `atlas_review.py::build_background` 探测 `items.md` 与 `work/` 的路径绑定错位——标准 `atlas workflow verify` 入口下会静默失效
- **证据**：`scripts/atlas_workflow.py:1265-1285`（`build_verify_review_cmd` 调 `atlas_review.py` 不传 `--requirement`）；`scripts/atlas_review.py:189-192`（默认指向 `.atlas/tasks/<unit>/prd.md`）；`scripts/atlas_review.py:807-817`（已读取 `active_task` 含 `requirement_root` 但未传给 `build_background`）。
- **风险与失效路径**：`atlas workflow verify --unit <ID>` 常规审查中会在 `.atlas/tasks/<ID>/` 下探测 `items.md`/`work/`，必然 0 命中静默跳过，第二层防线空转。
- **最小可行建议**：利用 `active_task.get("requirement_root")` 调用 `resolve_requirement_root(root, ...)` 解析真实需求落点目录 `req_root`（兼容 `--requirement` 目录/`requirement.md`/`prd.md`）并传入 `build_background`，保留 `.atlas/tasks/<unit>/prd.md` 指针的同时额外写入落点的 `requirement.md`、`items.md`、`work/` 或节点根 `变更请求.md` / `缺陷报告.md`。

### M-2. `_unconfirmed_assumption_lines` 全局剥除行内反引号 `` `[^`]*` `` 与模板示范 `` `[待需求方确认]` `` 形成绕过通道，且漏检 `已收口` 态与跨仓父落点
- **证据**：`proposals/RFC-20261225-01-...md:92-95`；`_support/workflow_plan.py:1686-1687,1720-1755`；`_support/solution_task.py:500-518,521-575`；对比 `validators/validate_facts.py:672-684` 与 `validators/validate_structure.py:265-279` 均不剥除行内反引号。
- **风险与失效路径**：
  1. 模板示范 `` `[待需求方确认]` ``，实现方在正文照写 `` - 返回体增加 summary 字段：`[待需求方确认]` `` 会被全局反引号正则整段剥除并绿灯放行。
  2. `requirement_card_gate` 在 `verify`/`finish` 放行 `已收口`，人为置 `已收口` 可绕过检查。
  3. `_support/solution_task.py` 对跨仓父需求独立校验未调用 `requirement_card_gate`。
- **最小可行建议**：
  1. 不全局剥除 `` `[^`]*` ``；在 `render_requirement_doc` 将说明放围栏代码块或固定引用提示行（`> 填写说明：...`），`_unconfirmed_assumption_lines` 仅用 `strip_fences` 剥围栏并跳过该固定说明行，所有正文中无论是否带反引号的 `待需求方确认` 一律拦截。
  2. `requirement_card_gate` 对非归档路径的 `已收口` 态同样执行 `_unconfirmed_assumption_lines` 检查；并在 `_support/solution_task.py` 复用该检查。

### M-3. `validate_review_report.py` 与 `cli_review_convert.py` 对 `focus_questions` 的降级/异常形态边界未闭合
- **证据**：`scripts/validate_review_report.py:114-163`；`scripts/cli_review_convert.py:345-397`；RFC §2.1(2)。
- **风险与失效路径**：
  1. `--schema-version 1` 降级可能跳过 `schema_version >= 2` 校验分支。
  2. `"focus_questions": null` 或非 dict 类型导致漏检或第 153 行未捕获异常。
  3. 在校验前建 `outdir`/`findings/` 留半截产物；条目额外键未闭集。
- **最小可行建议**：
  1. `validate_review_report.py` 独立于 `schema_version` 执行：`"focus_questions" in data or data.get("focus_questions_required") is True` 即校验，且 `focus_questions_required` 若存在必须为 `bool`。
  2. `validate_focus_questions` 强制顶层键闭集与每项键闭集、`files` 恒为无空白 `list[str]`（`answer == "无"` 须为 `[]`）；`focus_questions_warn_floor` 对非法输入安全返回 `False`。
  3. `cli_review_convert.py` 在创建输出目录前完成 `focus_questions` 校验（触发：`--require-focus-questions` 或 `payload.get("executor") in ("session-subagent", "session")`），失败即 exit 2。

## Minor

- **m-1**：`tests/test_atlas_workflow.py:3322` 硬断言 `len(REQUIREMENT_FIELD_KEYS) == 12`（加 `确认记录` 后为 13），`rings/facts/reference.md:628`、`shared/single-source.md:60`、`_support/workflow_plan.py:624` 同步改 `13 键`；补列 `tests/test_multi_repo_review_scope.py:87,96` 与 `tests/test_atlas_workflow.py:3796`（`_write_cli_json`）。
- **m-2**：`render_requirement_doc` 应仅在缺失时幂等追加，避免与自带 `## 2.` 的正文标题编号冲突。
- **m-3**：`确认记录` 占位词完整复用 `shared/global-rules.md:36` §5 词表（含 `无`/`-`/`—`）；同步修改 `shared/independent-review.md:222`；注意跨 `agent-pointer.md` / `global-rules.md` / `atlas-onegate` 不出现 ≥120 字符完全相同段落（`scripts/repo_surface.py:110`）。

## §4.5 触发面路径交叉检查复跑（`shared/independent-review.md` §9 / D156）

```text
$ git diff --name-only
duty-review/QUEUE.md

$ python3 scripts/closeout_derive.py --diff-base HEAD
本清单不含语义触发行，正文自查
本轮改动 3 个文件（atlas 自有对账面 0 个；业务面 3 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 1）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

命中触发 (a)（`duty-review/bugs.md:46`）与触发 (b)（拟改 `cli_review_convert.py`、`validate_review_report.py`、`workflow_plan.py`、`shared/gates.md`），映射至 `自感知上报` 族。结合 C-1 与 M-2 补充留出对照后可达 `闭族`。

## 核验通过的点

1. 全部 15 处 `file:line` 引用核实属实。
2. `schema_version == 4` 兼容架构成立，零追溯破坏外部 CLI 与存量报告。
3. `test_project_wiring.py`、`test_atlas_review.py`（flag/无复用锁）、`test_skill_onegate.py` 锚点及字符上限、全仓 `待需求方确认` 零命中、`decision_record_check.py` 通过均核实成立。
