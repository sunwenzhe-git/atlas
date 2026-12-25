# 越界信号机算与极简三问门（门准入与退役记录）

> 按 `RFC-20261223-03` 随 `proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md`（r3 精简定案）提交。

## 1. 触发

来自 issue #121（流水线自感知上报，`design-conflict`）：多轮 AI 协作实现中，需求外扩散改动（共享查询语义、共享数据模型、自造接口参数与返回摘要）一路在独立审查拿 `PASS` 直至终审打回。根因在于审查派工既未机器列出超出 `task.paths` 的文件、也未把原始需求口径与确认稿并排且未内联 §10.4 三问，`review.json` 亦无三问锚定字段。

## 2. 决策

**立项（维护者 2026-12-25 拍板：「1和2应该不能不加，选极简的也行啊，其它都按你推荐的来」）**：
1. `scripts/atlas_review.py` 复用 `_support/workflow_progress.py::_classify_staged` 在派工单与背景置顶展示超出 `task.paths` 的文件清单，解析真实 `requirement_root` 并排展示原始口径（`items.md`/`work/`）与确认稿（`requirement.md`），并运行时单源内联 §10.4 三问正文；
2. `cli_review_convert.py` / `validate_review_report.py` / `_support/review_policy.py` 引入极简 3 键 `focus_questions`（`impact_radius` / `responsibility` / `special_cases_legacy` ∈ `{"none", "finding"}`，标 `finding` 须有 `checks[]` 条目；`session` 执行器必填，非 `session` 与历史 `v4` 报告零追溯红）；
3. `agent-pointer.md` 只加 1 行改动边界红线，`dispatch.md` §5 加 1 句执行边界，`skills/atlas-onegate/SKILL.md` §3 加外部评审建议五分拣。

明确**不做**：不造 `owner_confirmed` 自证豁免字段与否定词黑名单；不改 `REQUIREMENT_FIELD_KEYS`（保持 12 键）；不升格 `schema_version` 到 5；不以字面量 `待需求方确认` 拦截确认稿。

## 3. 机器可读块

```yaml
decision: 立项
consumer: 使用 atlas workflow verify/finish 与 atlas review（session 执行器）的维护者与项目开发者；减少终审才暴露需求外共享层与接口扩散改动的返工摩擦
evidence_problem: 既有 §10.4 三问仅路径引用，atlas review 未复用 _classify_staged 提示范围外文件，也未把 items.md/work/ 与 requirement.md 并排对照，导致超范围改动拿 PASS（issue #121 现场实证）
evidence_benefit: 由机器列出客观越界文件清单、并排原始口径与确认稿、内联三问并强制极简 3 键锚定（问题直接进既有 checks[]），零新豁免机制与零 13 键联动税
sample_n: 1
cost_share_pct: 0
budget_cap: 运行时校验纯内存 < 1ms，零额外子进程或外部调用；agent-pointer 增量仅 1 行
falsification: 连续 2 个真实需求实现/变更批次中，出现 focus_questions 全填 none 并获 PASS 但终审仍因需求外改共享模型/公共查询/自造接口参数被打回 >= 1 例；或合法单域/多卡任务因本改动被误阻断 >= 2 次
deadline: 2027-03-31
stop_loss: 命中证伪条件即在下次巡检提交回退或收窄方案：摘除 focus_questions 必填拦截，保留机器 outside 清单与原始口径并排提示
insurance_exemption: 否
rollback: 移除 cli_review_convert.py 与 validate_review_report.py 的 focus_questions 校验，回退 atlas_review.py 的 outside/并排/内联注入及 agent-pointer/dispatch/onegate 文本增量；历史报告零影响
min_generations: 2
reopen_condition: N/A
owner: sunwenzhe
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | issue #121 现场实证 | `gh issue view 121` |
| 2 | 既有 `paths` 内外分类器 | `_support/workflow_progress.py:44-60` |
| 3 | `atlas review` 原仅路径引用且默认指向 `prd.md` | `scripts/atlas_review.py:187-198,281` |
| 4 | 精简定案正文 | `proposals/RFC-20261225-01-scope-boundary-and-three-questions-closure.md` |

## 5. 非目标

- 不改外部 CLI（`executor: cli`）协议、不追溯历史 `v4` 报告。
- 不升格 `review.json` 到 `schema_version=5`。
- 不修改 `REQUIREMENT_FIELD_KEYS` 或需求落点模板。

## 6. 拍板

- 2026-12-25 维护者拍板原话：「1和2应该不能不加，选极简的也行啊，其它都按你推荐的来」（本会话授权落刀实现）。
