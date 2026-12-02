# Tasks — issue #79（v2）

> 规格：`spec.md`。只改源包；不做 git 写操作；不碰 v3。

## T1 校验器台账判据

- `validators/validate_bug_ledger.py`
  - 删除需求落点 `bugs/` 非空即 legacy 的分支。
  - 新增 `canonical_ledger`：req_root 下（含归档）非根级 `record.json`（rglob + 直属 symlink 目录）⇒ FAIL。
  - `canonical_landing` 仅保留 `.atlas/bugs`、资产根 `bugs`，判据/文案不变。

## T2 报告路径单源

- `_support/bug_record.py`：`REPORT_PATH_CHOICES` / `ALL_REPORT_PATHS` / `resolve_report_path`；
  `validate_record` 按类型 choices 放宽 + 歧义 FAIL；`dedupe_identity`、`_document_path_findings`、
  `new_record` 同步。

## T3 入口

- `scripts/atlas_bug.py`：类型校验改 `REPORT_PATH_CHOICES`，路径用 `resolve_report_path`。
- `_support/bug_backflow.py`：`defect_intent` 用 `ALL_REPORT_PATHS`；bootstrap 仍写 `work/`。
- `_support/workflow_plan.py`：报告存在性任一 choice；choices 惰性 import。

## T4 schema

- `templates/bug/record.schema.json`：enum 四值；dedupe pattern 与 allOf 条件规则扩四路径。

## T5 测试

- `tests/test_validate_bug_ledger.py`：material dirs PASS、nested record FAIL、扁平落点 PASS、
  并存歧义 FAIL；保留既有 legacy/dedupe/分诊用例。
- `tests/test_bug_record_schema.py`：enum/pattern 断言同步、四路径、resolver 三态、new_record 扁平。

## T6 文档与决策

- `rings/prd/reference.md` §12.1 / §12.5；`shared/single-source.md`；`shared/layout.md`；
  `skills/atlas-change/SKILL.md`；`DESIGN.md` D212 修订 + D217；`CHANGELOG.md` [Unreleased]。

## T7 验证

```bash
python3 -m pytest tests/test_validate_bug_ledger.py tests/test_bug_record_schema.py \
  tests/test_bug_backflow.py tests/test_bug_workflow_integration.py -q
python3 scripts/atlas_check.py --fast
```

不跑全量；不执行 git 写操作。
