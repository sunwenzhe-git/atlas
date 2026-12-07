# REVIEW-20261207-01：Day-0 上手引导与生态文档对齐（RFC-20261207-01）双评留痕

> 审查对象（冻结）：`proposals/RFC-20261207-01-day0-ux-and-narrative-sync.md`（v1）  
> 派工：`skills/atlas-onegate` §4 并行双评——同一文件、逐字相同指令、两名互不可见只读审查者（Proposal Reviewer A / Proposal Reviewer B）。  
> 合流规则：严重度沿用闭集、定级不一致取高、真分歧不做假合流、四分法处置。

## 1. 轮次与结论

| 轮次 | 审查者 A | 审查者 B | 合流处置 |
| :--- | :--- | :--- | :--- |
| R1（RFC v1） | `PASS_WITH_CHANGES`（2 Critical / 4 Major / 1 Minor） | `PASS_WITH_CHANGES`（2 Critical / 2 Major / 1 Minor） | 两路发现全部为可核实的源码契约与守卫事实，无真取舍分歧；逐条合流采纳并修补 RFC v2 后进入实施 |

## 2. 双评合流与四分法处置

| 编号 | 级别（取高） | 来源 | 问题与实核锚点 | 处置类型 | 处置结果 |
|---|---|---|---|---|---|
| F1 | **Critical** | A-C1, B-C1 | `profile_ready_light` 条件在真实仓不可达：`scripts/atlas_check.py:88-144` 未为 `validate_prd`/`validate_e2e_index` 设前置 `SKIP`；无文件时 `validate_e2e_index` 返回 `N/A`（`:454`），`validate_prd` 在 `adopt` 返回 `ok("NA")`（`:462`）、`greenfield` 返回 `FAIL` | 自证面直接修 | 改用真实开户产物存在性（`prd.md`/`*-prd.md`、`.atlas/spec/structure/_meta.json`、`e2e-index.md`）+ `validate_stack_profile` 状态共同判定，并细分 `greenfield` 未建 PRD 提示 |
| F2 | **Critical** | A-C2 | `uninstalled` 判断 `not .atlas.is_dir()` 被 `_write_check_event`（`scripts/atlas_check.py:1357` 在输出前创建 `.atlas/runs/`）与源仓既有 `.atlas/runs/` 击穿 | 自证面直接修 | 改查装配标志件（`.atlas/validators/` 目录或 `.atlas/VERSION` 文件）+ 源仓标识（`docs/governance/repo-surface.json` 与 `install.py`） |
| F3 | **Critical** | A-C2, B-C2 | 遗漏 `shared/gates.md`（测试计数 `124→125`、M 钉登记）与 `docs/map/{index.md,cli.md,gates.md,atlas-map.html}`（精确行数/符号行号锚/`图谱探测`锚），改动必撞红 `test_canonical_consistency.py` 与 `test_map_anchors.py` | 自证面直接修 | §3 改动面清单补齐 `shared/gates.md` 与 `docs/map/*`，§4 验证补齐 `ledger_snapshot.py --write`、`refresh_count_anchors.py --write`、`test_map_anchors.py --fix` |
| F4 | **Major** | A-M4, B-M1 | `tests/test_atlas_check.py:219-223` 断言以 `"  "` 开头的门行数量等于 `len(rows)`；`当前阶段:` / `建议下一步:` 若带两空格缩进必红 | 自证面直接修 | 明文约束 `当前阶段:` 与 `建议下一步:` **第 0 列顶格输出（无前导空格）**，并写入 `tests/test_day0_ux.py` 回归钉 |
| F5 | **Major** | A-M1, B-M1 | `stack-profile.yaml` 占位符检测若扫 raw 文本会误伤模板注释的 `<OAuth2...>`/`<test command>`；已开户项目改坏 profile 不应滑入 `assembled_unonboarded`；未判 `FAIL` 时不应宣称 `fail-closed` 阻断 | 自证面直接修 | 仅在无开户资产时触发 `assembled_unonboarded`；仅通过 `load_layout(root)`（捕获 `LayoutError`）+ `stack_profile.parse_profile` 校验标量值 `<产品名>`/`<app 标识>`/`<相对项目根路径>`；按 `validate_stack_profile` 是否 FAIL 区分文案 |
| F6 | **Major** | A-M2, B-M2 | 触及 `bin/`、`install.py`、`templates/`、`scripts/` 属 `proposals/README.md:56` 慢车道，缺少 M 系列变异钉、`shared/gates.md` 登记及 `atlas eval host` Tier A 声明 | 自证面直接修 | 增补 **M296 / M297** 变异钉并登记于 `shared/gates.md`，§4 补齐 `atlas eval host` Tier A 验收 |
| F7 | **Major** | A-M3 | `scripts/atlas_workflow.py:1176` 要求 `plan --unit <ID>` 必填，直接建议 `atlas workflow plan` 会 exit 2 报错 | 自证面直接修 | 改为 `atlas workflow plan --unit <ID>` |
| F8 | **Minor** | A-m1, B-m1 | `docs/guide/quick-start.md:141` 残留 `"在 执行层 中提需求"`；`install.py:991-1018` 收尾提示未包 `if not DRY_RUN:` 且须守住 `SAY_PY_RE`；`bin/atlas.js` 帮助需明确保留 `"缺陷"` / `incident` / `docs` / `topology` / `migrate`；零反刍遵守 §14 | 自证面直接修 | 全部并入 RFC v2 改动面与约束；`comparison.md` 版本采用与 `package.json` 一致的 `0.4.0-beta.28` 并注明以 `package.json` 为准 |
