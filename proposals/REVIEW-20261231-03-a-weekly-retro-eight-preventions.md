# REVIEW-20261231-03-a · 正确性、边界与兼容

独立 Reviewer A，只读。审查 `RFC-20261231-03-weekly-retro-eight-preventions.md` r1（sha256 `931e4f48dbe40af7339a3c7efe7b08ea0b580cd5395b58051dbc31bb4fd31521`），原基线 `5a5687b`，评审时 `3dc3a05c`。以下为主笔整理的分级意见摘要，编号对应原报告；处置见 RFC §6。

**r1：修后通过，3 Critical / 7 Major / 6 Minor；不可按 r1 实施，须复核。**

## Critical

- AC1 F：`tests.yml` 只有 POSIX 定义 PREFLIGHT_BASE；native 使用 pwsh 且隔离 Git Bash。三份 shell 管道会空跑或失败。用 Python 解析事件和 NUL 分隔的 Git 路径；验新增、改名新路径、删除、无匹配、首次 push、PR merge-base，隔离 junit 与 skip 产物。
- AC2 A：`duty-review/families.py:102` 动态解析不等于测试开放；`tests/test_duty_bug_families.py:53,449` 冻结整张字典。同步新段与基线，末尾通过 atlas_ledger 逐行追加，不能整本覆盖。
- AC3 G：临时 worktree 的游离提交不会推进 main，主树残留触发 `release.py::cmd_release` 杂改动守卫；按文件名会混录 runs。`harness.py::compare_split` 已分行为与载荷；`cf01e571` 触及八场景。`tests/test_installer_golden.py` 不跑场景，漏录不会天然让发布失败。需独立验证真实拒发链、清理及并发，不能按 author 推断自动提交。

## Major

- AM1 B：旧窗口 31 条均是报告正文，19 条有离线头，未见模板正文或标签。不能由预填值反推建单客户端；网页模板不是 API 控制点。用精确标题、限定回填范围、无元数据时人工核实，补传走 `--sync-offline`。
- AM2 D：`23406c3` 是字面量写盘与磁盘哈希，不是变量 encode。检查需明确 newline=None/位置参数、先算后写、作用域、别名和去重，说明不支持的变体。主笔补核：`5a5687b^` 用的是 str/bytes 两个字面量，r1 变量规则也漏它；`test_assembly_surface.py:95` 数据无换行。
- AM3 E：每批增一路评审与新报告缺 §12 度量；复验能减少逃逸，不能拿来源比例代替效果。reverify 属来源，不是缺陷类别；`atlas_report.py:141–179,275–290` 旧离线补传保留原正文，无需改旧文件。
- AM4 E：`shared/closeout.md:95–107` 和 `shared/single-source.md` 约定七检查点，不得改成第八条。源仓修复的附加项单列适用范围。
- AM5 H：`workflow_plan.py:461,511–514` 单卡读全文，拆卡读组标题和条目。改共享函数会清空组卡；`rings/facts/reference.md:541` 认领缩小会改变 E2E 阻断范围。核对已有窗口参数、split、`skipped_acs`、下游及契约。
- AM6 H：解析入口应看 `read_requirement_fields`、`REQUIREMENT_FIELD_KEYS`、`_global_fact_snapshot_segment`，不是 `resolve_related_requirement`。界定首部、围栏、空值、重键、未知 ID、方案层、分隔与非交互行为。
- AM7：原例不能当独立留出，未实施不得预判三态。补原始路径输出、独立留出、判据翻转、增量杀伤、反面包与指针；指标要有具体命令、样本窗口、可证伪阈值。

## Minor

Am1 统一子案和章节号、基线与符号锚，8 个名字不是 9 个等价机制；Am2 长短来源文案分开计数；Am3 标题 strip 精确匹配，黄金快照与更正按实际提交分类；Am4 smoke 尾部是一行注释、四个节点；Am5 错误含相对路径、行号及 UTF-8/LF 或 read_bytes 修法；Am6 区分未声明与明确参照，避免告警刷屏。

核验摘要：原窗口 `git log 5a5687b --since='2026-12-24 00:00:00 +0800'` 116 条；#157/#167/#170/#177/#181 为复验线索，40% 需逐单定义；`git log -S` 核对 8 个名字；六组提交间隔 16m49s–30m23s；M450–456 已登记，未见 M457–465 冲突。本评审不替代人工确认。

## r2 设计复核：通过，阻断 0

Reviewer A 复核 RFC `e64d744aa3d0a3f5`，确认 AC1–3、AM1–7、Am1–6 已处置。核验新分节 `(0, '', '案数不足')`、`new_record` 第四参数、Windows 选集、快照不自动提交、旧稿与 split 不缩范围。Minor：明确 injection 的载体并补验收选择器。无实现或新增测试可签。

```text
$ git diff --name-only f7db5236
（无输出）
$ python3 scripts/closeout_derive.py --diff-base f7db5236
本清单不含语义触发行，正文自查
本轮改动 4 个文件（atlas 自有对账面 0 个；业务面 4 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 1）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

`python3 scripts/decision_record_check.py`：9 份记录，0 份有违规。

## r3 增量复核：设计通过，无阻断

A 核对 RFC `b35f7baea7f51415`。`sc_guard_untracked` 在 `ctx.run` 后、`run_scenario` 产出前验证，覆盖检查与录制；`pkg_digest.digest(ctx.pkg)` 可复算，不能把错误值改成标记。双版本实跑及 M462 是启用前置。A 路径映射载体及 injection 验收已对齐。派生与 r2 同，决议 9 份零违规；建议在 YAML 同步撤销和证伪语义。

主笔追加实测（设计探针，非实现）：对临时 `--golden-dir` 录出的 guard-untracked 作内存比对，验真后快照与单行迁移的期望相等；依次注入错摘要、重复、缺行、提示变化、退出码和载荷差异，6/6 拒绝。工作树原基线仍是 7/8，未重录覆盖。
