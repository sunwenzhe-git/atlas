# REVIEW-20261225-01-b · 最小实现边界与三问落盘门（B 路 r1）

- **对象**：`proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md`（r1）及 `research/decisions/2026-12-25-scope-boundary-and-three-questions-closure.md`
- **结论**：**修后通过**（0 Critical + 4 Major + 4 Minor）
- **方式**：只读独立评审（fresh context）。核验契约一致性、测试与联动面、重跑 `git diff --name-only` 与 `python3 scripts/closeout_derive.py --diff-base HEAD` 与 `decision_record_check.py --json`。未修改仓内文件。
- **留痕说明**：本文件由主会话按 B 路评审人返回文本落盘，结论与分级未改。

## Critical

无。

## Major

### M-B1：`focus_questions.*.owner_confirmed` 存在「判据可被措辞满足」的反逻辑假绿洞（直接命中 `duty-review/bugs.md:46`）
- **证据**：`proposals/RFC-20261225-01-...md:64-70`；`duty-review/bugs.md:46`；`shared/global-rules.md:43-45`；`scripts/cli_review_convert.py:107-112`。
- **问题**：
  1. 子代理在 `answer: "有"` 时填写 `"owner_confirmed": "无"` / `"未确认"` / `"否"` / `"待确认"` / `"N/A"` / `"TODO"`，均为非空字符串，按原判据 `warn_floor` 会变 `False` 并放行 `PASS`。
  2. `evidence` 未拦截 §5 占位词（`TODO`/`TBD`/`待定`/`无`/`-` 等）。
  3. 第 2 问（`responsibility`）与第 3 问（`special_cases_legacy`）属实现设计缺陷，不应允许子代理自填一句 `owner_confirmed` 即免除 `WARN` 阻断。
- **最小可行建议**：
  1. 在 `_support/review_policy.py` 单源定义否定/占位排除集（含 `无`/`未确认`/`否`/`不适用`/`待确认`/`待需求方确认`/`none`/`false`/`n/a`/`na`/`tbd`/`todo`/`-`/`—` 及 §5 词表）：`owner_confirmed` 命中即视为未确认（抬 `warn_floor = True`）；`evidence` 命中占位词直接判形态非法（转换器 exit 2、校验器 FAIL）。
  2. 只有第 1 问（`impact_radius`）允许凭非否定/非占位 `owner_confirmed` 免除 `warn_floor`；第 2/3 问 `answer == "有"` 一律抬 `WARN` 阻断。
  3. §4.5 留出案 1 补充 `"owner_confirmed": "未确认"` / `"无"` 仍拦截为 `WARN` 的对照用例。

### M-B2：`atlas_review.py::build_background` 默认路径是任务卡而非需求落点，「需求原始来源对照」在 `workflow verify` 主链上会静默扑空
- **证据**：`proposals/RFC-20261225-01-...md:57`；`scripts/atlas_review.py:187-196,807-817`；`scripts/atlas_workflow.py:1265-1285`（`build_verify_review_cmd` 不传 `--requirement`）。
- **问题**：`build_background` 默认查 `.atlas/tasks/<unit>/prd.md` 所在目录，而 `items.md`/`work/`/`变更请求.md`/`缺陷报告.md` 位于 `active_task["requirement_root"]` 指向的需求落点目录，主入口 `verify` 会稳定探测为空。
- **最小可行建议**：从 `active_task["requirement_root"]`（或显式 `--requirement` 回退解析）解析真实需求落点目录 `req_root` 并传入 `build_background` 进行探测。

### M-B3：既有测试受影响面漏列 2 处必红用例与 1 处错误测试文件名，且未按 `proposals/README.md` §2 登记 skill 行为契约测试要求
- **证据**：`tests/test_atlas_workflow.py:3322`（`len(REQUIREMENT_FIELD_KEYS) == 12`）、`:3797-3806`（`_write_cli_json`）；`tests/test_multi_repo_review_scope.py:87-108`；`tests/test_skill_onegate.py:1-163`（非 `test_skill_atlas_onegate.py`）；`proposals/README.md:51`。
- **最小可行建议**：§2.3 与 §3 补列 `tests/test_atlas_workflow.py` 两处与 `tests/test_multi_repo_review_scope.py:96`，并将技能测试更正为 `tests/test_skill_onegate.py`（按 `proposals/README.md:51` 补正断言 + 定向删/移变异且守住 §0/§1/§2 位置锚）。

### M-B4：`_unconfirmed_assumption_lines` 对归档只读需求落点、双反引号及 `render_requirement_doc` 二级标题编号的边界未收口
- **证据**：`_support/workflow_plan.py:666-672,1000-1019,1703-1715`；`rings/facts/reference.md:549`。
- **问题**：
  1. 归档区 `requirements/archive/` 按契约只读不可改，不应拦截在途卡的归档回落；
  2. `` `[^`]*` `` 在双反引号下会错匹配；
  3. 紧接 `## 1.` 追加 `## 2. 需求来源与补充假设` 会与自带 `## 2.` 的 `body` 编号冲突。
- **最小可行建议**：跳过 `requirements/archive/` 只读归档；不要用行内反引号剥除（改用围栏/固定说明行豁免）；追加节改用无编号标题 `## 需求来源与补充假设`（且已存在时不重复追加）。

## Minor

- **m-B1**：`validate_review_report.py` 用 `"focus_questions" in data or data.get("focus_questions_required") is True` 判存在性（防 `null`/`{}` 绕过），并校验 `focus_questions_required` 若存在必须为 `bool`。
- **m-B2**：改 `shared/closeout.md:151` 需守住 `tests/test_atlas_review.py:529-549`（不新增 `--<flag>` token、保留原句）。
- **m-B3**：当前最高变异钉已到 `M400`，新 M 编号从 `M401+` 起编并入 `shared/gates.md`（同步把决议记录 `falsification`/`deadline`/`stop_loss` 落门行）；§3 补点名 `docs/map/review.md` 与 `atlas-map.html` 锚联动。
- **m-B4**：`closeout_derive.py` 在含未跟踪提案文件下计数为 3 个（0 个 atlas 自有对账面）；§2.3 T3 补注「升级前遗留的无 `focus_questions` 待审 `session` `cli.json` 升级后重跑 `verify` 会被新门 exit 2 要求补全/重派，不破坏旧报告」。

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

D156 触发 (a) 与 (b) 均成立；按 M-B1 补齐留出对照后可达 `闭族`。

## 核验通过的点

1. 最小克制与 `v0.7.0-beta.5` 兼容（`schema_version == 4`、外部 CLI、存量报告）成立。
2. `decision_record_check.py --json` 实测通过（`ok: true`, `violations: []`）。
3. `_load_focus_questions_text` 单源抽取、`global-rules.md` §1 无框架名、占位词复用 §5、`test_atlas_review.py:520`/`179` 现有断言兼容均成立。
4. `workflow_causes`（`no_review_report`/`requirement_unconfirmed`）与 `check_task_review_passed`（WARN 阻断 `finish`）语义一致。
