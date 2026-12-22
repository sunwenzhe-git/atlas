# REVIEW-20261222-01-b-r3 · RFC-20261222-02 r3 终审（B 路）

> 轮次：r3 终审 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261222-02-solution-cross-repo-requirement-layer.md`（r3，252 行）+ r2 REVIEW b/a + RFC-01 r3 + 仓内文件
> 事实基线：HEAD = `ed9ec5b`；工作树仅 proposals 文档
> 结论：**修后通过**（无 Critical；10 Major 需落刀前补进正文 + Minor）

## 已核验无冲突

- `REQUIREMENT_TYPES` 四消费点、`REQUIREMENT_FIELD_KEYS` 11 键实测与四处注、`validate_increment_lineage` 接受任意 base、`validate_bug_ledger` 249-250/264-269 两态、`check_e2e_precondition` 行为、父落点进父仓 atlas check 无冲突、`requirements_digest` 五键、`migrate --to 2` 行级补缺、`_acs_blocks`/`fix_acs` 限制、`card_tracking_commands`/`write_requirements_index`/`requirement_pointer_text`/`write_claim_items` 存在性。
- r2 C2' 完全闭合；C1' 三个目标维度已移出 parse；M1-M9 有实质处置。

## 闭合矩阵

- 已闭合：C2'、M3（部分→残留规则见 R4）、M4（部分→残留 R5）、M5（部分→R6）、M7（基本）、M8（基本）、M9（基本）、m1/m2/m3/m5/m6/m8/m9/m12/m13。
- 部分/未闭合：C1'（parse 残留硬校验 + scope_present 数据源）、M1（缺 `scripts/atlas_workflow.py`）、M2（资产根只做一半）、M6（正则 off-by-one）、m4/m7/m10/m11/m14/m15。

## (b) Major

- **R1 C1' 残留**：`validate_manifest` 仍对 `acs` 空/`_AC_TOKEN_RE`/member 不在 members/`case_ids` 文法与重复/`cross_repo_e2e`/选择器互斥/`_validate_name` 抛 `SolutionError`；`requirement create` 前置要求行含 `acs`/`case_ids` ⇒ 新自举死锁；`validate_manifest` 输出 dict 未定义 `requirement_root(_present)`/`scope_present`。建议：`requirement create` 用 `parse_manifest_text` 宽松读（不过 `validate_manifest`），或明确这些结构错手工先改；validate dict 增三键（presence 判 scope 残留）。
- **R2 §3 缺 `scripts/atlas_workflow.py`**（solution 根 plan/run 拒绝、测试）：新增代码面；RFC-01 §3 标注交界。
- **R3 资产根单源只做一半**：`member_onboarding`（`solution.py:867-878`）/`_has_atlas_assets`（`:857-864`）仍走 `_member_assets_root`；父落点路径解析 check 用宽松 `_assets_root` vs 索引 `_requirements_base`；`load_layout` 缺失 config 返回默认不抛（真正抛坏 config/逃逸/非目录）。需统一 `load_layout(member)` 与 `load_layout(root)`，明确 config 缺失/坏值行为。
- **R4 行级回填三规则缺**：块内已有 `requirement_root` + 残留 scope 会写重复键（parse 末值胜、digest 不含 root）；`task_slug:` 0/≥2 无唯一插入点；写后需 `parse_manifest_text` 复解析逐键比对否则回滚；scope 带行内注释/引号处理口径。
- **R5 封条判据位置错**：封条在父仓 `<assets>/reviews/apply/<member>/<task-id>.seal.json`（`SEAL_RE`/`has_apply_seal` 单源），不在成员卡目录；`seal reanchor` 需 `--review REVIEW-... --from-a <sha>`；测试用真封条夹具。
- **R6 半完成无出口**：落点已有合法但内容与本次源不同 + 清单缺 root 仍报错无前进；放宽为「根合法（类型/来源/items）且 `(id,member)` 一致 ⇒ `backfill` 只补清单、不覆写根」，内容不一致给 warning/手工指引；定义"逐字节一致"比较范围。
- **R7 task_slug 正则 off-by-one**：`{0,58}` 允许 59 字符 ⇒ `MM-DD-`+59=65 > `UNIT_RE`64；改 `{0,57}` 或显式 `len<=58`，三处统一，测试 59 拒。
- **R8 落刀顺序矛盾**：三段：① RFC-01 非门原语（`create_requirement_root`/`write_task_card` root+merge）+ RFC-02 `solution_task.py` 适配同批；② RFC-02 生成/迁移/旧卡 migrate/check；③ RFC-01 两门；两文同步。
- **R9 成员 AC 推导源 vs 成员侧门不同源**：`scan_known_acs` rglob layout-aware vs `validate_task_card._prd_ac_tokens` 固定 glob 深度≤2 ⇒ 自定义 assets_root 成员 `atlas check` 报 `card_acceptance_absent` 假杜撰；需改 `validate_task_card._prd_ac_tokens` 与 `scan_known_acs` 同源（`load_layout(root).facts_dir` rglob），补 `tests/test_task_card.py`；或推导侧同口径并前置自检。
- **R10 跨 RFC `meta/assignee` 接口未定**：给出 `write_task_card(..., extra_meta=None)` 或白名单纳入 `meta`/`assignee`，solution_task 改 `atomic_write_json`，`find_task` 可回命中；证伪条件补断言。

## Minor

- R11 `lock --update` 不校验新语义且升级须知 lock 在 check 前：建议 `lock --update` 做只读新校验、FAIL 拒写锁；升级顺序先 `solution check` 非 strict 通过 → lock → commit → strict；明示 digest 五键不含 root/scope。
- R12 父 AC 预检/ac_missing 去留未定：保留（父 AC 服务 crosswalk/父 E2E，不进成员卡）；写明 §2.3。
- R13 status additive 键矛盾：现有 `acs`/`ac_missing` 保留=父 AC；新增 `member_acs`/`requirement_root`/`legacy_missing_root`/`member_onboarding`；不改旧键语义。
- R14 `跨仓来源` 字段顺序未定：钉死放 `fact_snapshot` 之后，创建器唯一字段顺序。
- R15 报告契约未定：给新检查 code 名，声明 FAIL 入 `errors[]`、WARN 入 `warnings[]`，排序约束。
- R16 行号/归属错 4 处：`load_layout` 在 `_support/layout.py:509-531`；`atlas_solution.py:459`（fix-acs `:491`）；`requirement_closeout` 在 `_support/workflow_finish.py:893-1010`（conditional `:966-969`）；`shared/solution.md:130` 属 §5（`## 5.` :121 / `### 5.1` :141）。
- R17 父"归档且 completed"判据未指单源：用成员侧 `is_archived_task_dir`（`workflow_plan.py:1750-1757`）而非 `find_task rglob`。
- R18 `--member` 解析勿复用 `_parse_member`（kind `:` 后缀、@file 路径 `:`）；独立解析只切第一个 `=`。
- R19 migrate 保留非 §1 ⇒ Confirmed 表旧 `验收基准 AC-SOLUTION-*` 行；需声明处置（保留/定向同步）与 `atlas-acceptance:` 在 `<ATLAS>` 机器区内定向更新。
- R20 §4.5 留出集三轴揉一条、无独立性三条论证；RFC-02 无 QUEUE 观察行占位；需拆分并补独立性/观察行说明。
