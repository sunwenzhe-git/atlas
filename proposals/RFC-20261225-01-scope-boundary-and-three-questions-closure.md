# RFC-20261225-01 · 越界信号机算、三问内联与极简 `focus_questions` 门、原始口径并排与外部评审分拣（r3 精简定案，issue #121）

- **状态**：**已拍板·落刀中（2026-12-25）**（维护者拍板原话：「1和2应该不能不加，选极简的也行啊，其它都按你推荐的来」）
- **日期**：2026-12-25 · **owner**：@sunwenzhe
- **依据**：issue #121（流水线自感知上报，`design-conflict`）；`_support/workflow_progress.py:44-60`（既有 `_classify_staged`）；`scripts/atlas_review.py:187-198,248-306,807-817,1010-1085`；`scripts/cli_review_convert.py:221-265,345-430`；`scripts/validate_review_report.py:114-205`；`_support/review_policy.py:320-336`；`patches/project-wiring/agent-pointer.md:1-28`；`_support/workflow_dispatch.py:124-137`；`skills/atlas-onegate/SKILL.md:57-94`；`shared/independent-review.md:222`；`shared/closeout.md:151`；`duty-review/bugs.md:46`
- **分诊**：路径=慢车道方案｜改动面=慢车道｜依据=issue #121 + 触及 `patches/project-wiring/agent-pointer.md`、`_support/review_policy.py`、`_support/workflow_dispatch.py`、`scripts/atlas_review.py`、`scripts/cli_review_convert.py`、`scripts/validate_review_report.py`、`shared/`、`skills/atlas-onegate/`
- **决议记录**：`research/decisions/2026-12-25-scope-boundary-and-three-questions-closure.md`（按 `RFC-20261223-03` 附出生证与出院证）
- **基线**：HEAD `081dd0d`；工作树另有并行在飞文件 `M duty-review/QUEUE.md`（本批不修改、不暂存）
- **双评留痕**：r1 `REVIEW-20261225-01-a/b`（均修后通过）；r2 `REVIEW-20261225-01-a/b-r2`（均通过）。本 r3 为维护者拍板采纳的精简定案：砍掉可被自伪造的 `owner_confirmed` 豁免字段、否定词黑名单、`REQUIREMENT_FIELD_KEYS` 13 键联动税与 `待需求方确认` 正则门，改用仓库既有 `_classify_staged` 机械差集与既有 `checks[]` 闭环

---

## 1. 现象与根因（issue #121）

多轮 AI 协作实现中，需求外扩散改动（共享查询语义修改、共享数据模型字段/索引修改、自造接口参数与返回摘要抽象）一路拿到独立审查 `PASS`，直到终审才被打回。四处真实断点：

1. `patches/project-wiring/agent-pointer.md` 与 `dispatch.md` §5 未明确「需求未要求时不改共享面/对外契约」边界。
2. `atlas review` 派工与背景只贴 `.atlas/shared/independent-review.md` §10.4 路径指针，既没有内联三问，也没有利用 `task.paths` 算出范围外文件清单（`_support/workflow_progress.py:44` 已有 `_classify_staged` 却未接入审查派工）。
3. `atlas review` 默认只指向 `.atlas/tasks/<unit>/prd.md`，没有从 `active_task["requirement_root"]` 解析真实落点并把原始需求口径（`items.md` + `work/` 或节点报告）与确认稿（`requirement.md`）并排交给独立审查者对照。
4. 外部/自动代码评审建议缺乏筛选协议（未核是否本需求必需、是否触共享/契约、仓库与数据事实是否已核对）。

---

## 2. 精简定案（零新豁免、零 13 键联动税）

核心原则：**不信 AI 自报「我没越界、已确认」；由机器把客观越界证据与原始来源摆在审查员第一屏，命中一律走既有 `checks[]`（`Major`→`WARN` 阻断 `finish`、`Critical`→`FAIL`）与既有签字 `disposition`/`resolves` 闭环。**

1. **机器算越界 + 原始口径并排 + 单源内联三问（`scripts/atlas_review.py`）**
   - **范围外文件清单**：复用 `_support/workflow_progress.py::_classify_staged(candidates, active_task.get("paths"))`（暂存区模式用暂存文件集，`--from..--to` 模式用 `git diff --name-only` 文件集），在 `review-request.md` 与 `background.md` 置顶输出 `## 范围边界（机器核对）`：
     - 有 `paths` 且 `outside` 非空 ⇒ 逐个列出（注：多卡统一暂存时可能含其他在途卡改动，作高信号审查输入，不做盲目自动 FAIL）；
     - 有 `paths` 且 `outside` 为空 ⇒ 一行说明全部落在任务 `paths` 内；
     - 无 `paths` 声明 ⇒ 显式提示「本卡未声明 paths，无法机判范围边界，须重点核对三问与原始需求来源」。
   - **原始需求口径并排**：从 `active_task["requirement_root"]`（或显式 `--requirement`，传入 `.../requirement.md` 时先取 `.parent`，并兜底 `(LayoutError, OSError)`）经 `resolve_requirement_root` 解析真实落点，保留 `## 需求卡` 指向 `.atlas/tasks/<unit>/prd.md`，并在解析成功时追加 `## 需求落点与原始口径对照` 节（`requirement.md`、`items.md` 及存在的 `work/` 或节点根 `变更请求.md`/`缺陷报告.md`）。
   - **运行时单源内联 §10.4 三问**：`_load_focus_questions_text(root)` 从 `.atlas/shared/independent-review.md`（或源仓 `shared/independent-review.md`）动态抽取 §10.4 第 1–3 条正文内联写入 `background.md` 与 `review-request.md`（缺文件时回落 3 行简洁等价文案），不复制静态正文。

2. **极简 `focus_questions` 3 键锚（`_support/review_policy.py`、`scripts/cli_review_convert.py`、`scripts/validate_review_report.py`）**
   - 骨架增加 `"executor": "session-subagent"` 与：
     ```json
     "focus_questions": {
       "impact_radius": "none|finding",
       "responsibility": "none|finding",
       "special_cases_legacy": "none|finding"
     }
     ```
   - 规则（单源在 `_support/review_policy.py::validate_focus_questions`）：
     - 顶层必须为 dict，键集严格等于 `{"impact_radius", "responsibility", "special_cases_legacy"}`；
     - 每个值必须为 `"none"` 或 `"finding"`；
     - 任一题标 `"finding"` 时，`checks[]` 必须至少有 1 条 finding（否则报错：说了命中三问问题却未报 finding）；
     - **不造 `owner_confirmed` 字段、不造否定词/占位词黑名单**：若发现越界改动、职责堆积、特例或确认稿夹带私货，直接写进既有 `checks[]`（至少 `Major`），确需受控保留走既有带签字 `disposition`/`resolves`。
   - 触发与兼容：
     - `atlas_review.py` 在 `session` 执行器调用转换器时传 `--require-focus-questions`（且 `cli.json` 含 `executor in ("session-subagent", "session")` 时同样触发必填）；
     - 必填缺失或形态非法 ⇒ `cli_review_convert.py` 在建输出目录前 `exit 2` 拒绝产出（不留半截产物），落盘时写入 `focus_questions_required: true`；
     - 即使非必填，只要 `"focus_questions" in payload` 即校验并透传；
     - `validate_review_report.py` 独立于 `schema_version` 校验（`"focus_questions" in data or data.get("focus_questions_required") is True`，且 `focus_questions_required` 若存在必须为 `bool`），防 `--schema-version 1` 与 `null` 绕过；
     - 存量历史 `v4` 报告与外部 CLI（`executor=cli`）未带该字段时零追溯红（维持 `schema_version == 4`）。

3. **前置提示面（各归其主，最小增量）**
   - `patches/project-wiring/agent-pointer.md`：只加 **1 行**改动边界红线（需求未明确要求时，不改共享模型、公共查询语义、持久化结构或对外接口契约，也不把外部/自动评审建议直接当需求落码，分拣协议见 `atlas-onegate` §3）。
   - `_support/workflow_dispatch.py`（`dispatch.md` §5）：加 **1 句**执行边界（严格受限于本卡 `paths` / AC 范围，不改需求未要求的共享模型、公共查询语义与对外接口契约）。
   - `skills/atlas-onegate/SKILL.md` §3：补充外部/AI 代码评审建议五分拣（`本需求改动面内事实缺陷 / 判断建议 / 可选非功能优化 / 契约或共享层变更 / 事实待核对`，后三类不自动落码，涉及索引/已有实现的建议先读仓核实）。
   - `shared/independent-review.md:222`、`shared/closeout.md:151`、`shared/gates.md`：极简同步运行期单源内联说明、`focus_questions` 三键口径、守住 `tests/test_atlas_review.py` 的 flag 锁与无复用锁，并登记 `M401+` 与决策记录出院证。

4. **明确不做（相对 r2 砍掉）**
   - 不改 `REQUIREMENT_FIELD_KEYS`（保持 12 键）、不改 `render_requirement_doc`、不新增 `_unconfirmed_assumption_lines`、不改 `_support/solution_task.py`、不改 `shared/global-rules.md` / `shared/single-source.md` / `rings/facts/reference.md`。
   - 不新增 `owner_confirmed` 自证字段与否定词/占位词黑名单。
   - 不升格 `review.json` 到 `schema_version=5`。

---

## 3. 改动面清单

- [x] `patches/project-wiring/agent-pointer.md`（+1 行红线）
- [x] `_support/workflow_dispatch.py`（`dispatch.md` §5 +1 句）
- [x] `skills/atlas-onegate/SKILL.md`（§3 外部评审五分拣）
- [x] `_support/review_policy.py`（`FOCUS_QUESTION_KEYS`、`FOCUS_QUESTION_VALUES`、`validate_focus_questions`）
- [x] `scripts/atlas_review.py`（`outside` 范围差集、`req_root` 原始口径并排、`_load_focus_questions_text` 运行期单源内联、`session` 模式 `--require-focus-questions` 与骨架）
- [x] `scripts/cli_review_convert.py`（写盘前校验 `focus_questions`、`--require-focus-questions`、透传落盘与 `README.md` 摘要行）
- [x] `scripts/validate_review_report.py`（独立于 `schema_version` 校验 `focus_questions` 与 `focus_questions_required`）
- [x] `shared/independent-review.md`、`shared/closeout.md`、`shared/gates.md`（`M401+` 与出院证）
- [x] 测试：`tests/test_project_wiring.py`、`tests/test_skill_onegate.py`、`tests/test_atlas_review.py`、`tests/test_cli_review_convert.py`、`tests/test_review_report.py`、`tests/test_atlas_workflow.py`、`tests/test_multi_repo_review_scope.py`、`tests/test_bug_workflow_integration.py`
- [x] 联动：`scripts/sync_artifacts.py`、installer golden 重录、empty-dir 探针、`atlas_check.py --fast`、`ATLAS_TEST_ENV=macos` 全量 pytest

---

## 4. 验证与留出验证（§4.5）

- **变异钉（`M401`–`M404`）**：
  - `M401`：摘除 `cli_review_convert.py` 的 `--require-focus-questions` 缺失拦截 ⇒ 缺三问用例假 PASS；
  - `M402`：摘除 `review_policy.validate_focus_questions` 的「标 `finding` 须有 `checks[]`」自洽检查 ⇒ 空 `checks` 标 `finding` 放行；
  - `M403`：摘除 `validate_review_report.py` 独立于 `schema_version` 的 `focus_questions` 校验 ⇒ `schema_version=1` 非法 `focus_questions` 放行；
  - `M404`：摘除 `atlas_review.py` 的 `_classify_staged` `outside` 越界清单注入 ⇒ 范围外文件不在派工单首屏出现。
- **留出验证（触发 (a) `bugs.md:46` 与 (b) 改 `cli_review_convert.py`/`validate_review_report.py`）**：落刀时跑独立夹具（pre-fix 红 / post-fix 绿 / 反面包），实测输出附收口报告。
