# REVIEW-20261224-01-a-r2 · 零产品事实 delta 的变更收口（A 路 r2 复核）

- **对象**：`proposals/RFC-20261224-01-zero-fact-delta-closeout.md`（r3）+ 实现 `607a439`（HEAD `be38b86`）
- **结论**：**修后通过**（0 Critical；1 Major + 4 Minor；必修项 = N1）
- **方式**：只读（fresh context；`/tmp` 一次性探针：纯函数全表 + 门级夹具复用 `_prepare_gate_fixture`/`_make_zero_fact_change`；仓库内仅跑测试，`PYTHONDONTWRITEBYTECODE=1`、`-p no:cacheprovider`，未新建/修改任何仓内文件）。
- **留痕说明**：本文件由主会话按该评审人返回文本落盘，结论与分级未改。

## r1 findings 处置核对

| 编号 | 结论 | 证据 |
|---|---|---|
| A-M1 | 已处置（接线到位；测试钉缺口另见 m2） | `scripts/atlas_workflow.py:2317-2333` 的 `sync-changes` 进 mutating（`apply ∧ ¬dry_run`）、`with WriteLock(root, holder="workflow-sync-changes")`、`except WriteLockError → code=2`；RFC §2.6 已写硬接线 |
| A-M2 | 已处置 | `_support/fact_writeback.py:34` 新常量取 `:103` 内联语义；`:99-118` 提为 `_delta_section_span` 单源；`DOMAIN_HEADING_RE` 全仓零引用（仅 docstring 备忘）；带尾文标题用例 `tests/test_fact_writeback.py:1469-1470` |
| A-M3 | 已处置 | 残留判定 raw、围栏盲：`fact_writeback.py:144-145`（无 `in_fence` 条件）；3d 裸围栏示例表用例 `test_fact_writeback.py:1306-1309` |
| A-m1 | 已处置 | §2.1.2 改述「常规路径不再触发，merge 失败 / 状态行异常两残余带 finding」；merge 失败用例 `test_fact_writeback.py:1376-1394` 实测 `status=conflict` + finding；入口②由 §2.5 收掉 |
| A-m2 | 已处置 | `splitlines` 基面 `fact_writeback.py:141`；CRLF 用例 `test_fact_writeback.py:1472`，探针实测 `\r\n` 全文 `declared=True` |
| A-m3 | 已处置 | 3a/3b/3c/3d 四形态参数化 `test_fact_writeback.py:1293-1323`，出口分别 `change_package_incomplete`×3 / `delta_parse_failed`×1，与实现一致 |
| A-m4 | 已处置（按拍板接受为残留） | §2.3/§5 保留残留风险，未加低危提示 `workflow_verify.py:404-412` |
| A-m5 | 已处置 | 函数内 `try/except → False` `fact_writeback.py:131-150`；用例「缺节 / None / int ⇒ False 不抛」`test_fact_writeback.py:1482-1485` |
| A-m6 | 已处置 | `attempts_append(base)` 落 base 台账 `fact_writeback.py:812-841`；docstring 明写「台账地址 = base，有意选择」 |
| A-m7 | 已处置 | §2.8 取证命令改小写 `grep -lE` |

## 新问题（Critical / Major）

**N1（Major）｜零域声明的残留判定只覆盖「首个 delta 节」，后继 delta 节里的真实表被静默丢弃后仍 vacuous 收口并入 base（verify 同源豁免）**

- 位置：`_support/fact_writeback.py:107`（`DELTA_HEADING_RE.search` 只取首个匹配）、`:114-118`（节跨度止于下一个同级/更高级标题）、`:141-148`（残留扫描只在 `lines[start+1:stop]`）。
- 证据（门级实测，`/tmp` 探针）：把零域变更正文写成 `## 按域变更 delta` → `无（本次变更不改产品事实）`，紧接着 `## 按域变更 delta（实现补充）` → `### 域：demo` + 完整 modify 表（FN-DEMO-001），门输出 `status=applied / status_advanced=True / no_fact_delta=True / findings=[] / 域文件逐字节未变 / base 已含 "## 变更 CHG-20261224-01"`。纯函数层同形：`two delta sections span=(4,8) declared=True parse={} closure=[]`。
- 为什么是问题：这正是判据 3 与 M399 要拦的「声明『无』却留 delta 表 = 静默丢 delta」。改动前同形文档因 `bool(domain_results)` 守卫停在 conflict（安全态）；本批把它变成「自动收口 + 并入 base + 事实丢失」，且 `workflow_verify.py:404` 用同一函数豁免假收口 WARN，事后无任何红灯。
- 测试缺口：3a–3d 全是单节形态，M399 注入咬不到该形态。
- 建议修法（二选一，均为一处判据）：① 零域声明路径要求全文恰有 1 个 `DELTA_HEADING_RE` 命中（>1 且期望集为空 ⇒ `change_package_incomplete` + 写法 finding）；② 残留扫描改为遍历全部命中区间。并补 3e 用例（多节残留）+ 扩展 M399 注入覆盖。

## Minor

**m1｜`DELTA_HEADING_RE` 的 `\s+` 可跨行，标题定位可被普通段落冒领（与 N1 同族）**：`fact_writeback.py:34` 的 `^#{1,6}\s+` 的 `\s` 含 `\n`，实测 `##`（空标题）后空行再写一行含「按域变更」「delta」的段落即被当成节标题；且 `:112` 的 `split(" ")[0]` 对 tab 标题会把 level 算成 7。该正则自 `:103` 继承（既有缺陷），但本批把它升格为收口依据，建议 `\s+` → `[ \t]+`、级数改按行首 `#` 计数并加一例钉子（若不动则按三态登记后置）。

**m2｜A-M1 的写锁接线无测试钉**：`test_fact_writeback.py:1513-1567` 全部直调 `cmd_sync_changes`，绕过 `main()`；全仓 grep 无 `workflow-sync-changes` holder / 锁冲突 rc=2 / `--apply --dry-run` 零写盘的断言。把 `sync-changes` 从 mutating 元组删掉不会有任何红灯。建议补 `main()` 级用例：持锁时 `--apply` ⇒ rc 2；`--apply --dry-run` ⇒ 预览且零写盘。

**m3｜`_advance_status_line` 仍会命中围栏内的示例状态行（既有缺陷，本批 §2.5 未覆盖）**：探针 `` ```\n**状态**： 已拆\n```\n**状态**：已拆 `` ⇒ 改写的是围栏内那行，真实状态行不动而门 `status_advanced=True`。`read_requirement_fields` 走 `strip_fences`，两处基面不一致。可登记后置；顺手修则改为 strip_fences 基面。

**m4｜RFC §6 表格排布易误读**：r1 处置长表排在「r2 → r3（维护者拍板）」小节标题之下，「r1 → r2 处置」表只剩 A-M1 一行。建议把长表移回 r1→r2 节或加小标题。

## 核验通过的新增点

1. **声明判定边界全表实测**（18 形态）：正例（`无`/`无（理由）`/`不适用（理由：…）`/`- 无`/`无。`/半角括号/嵌套括号/尾文标题/CRLF/EOF 无尾换行/行尾空白）全真；负例（`无法确定`/`无误`/`无需写回`/`无产品事实 delta`/`1. 无`/`**无**`/`无（理由）如下`/空节/围栏内 `无`/未闭合围栏/引用块 `> 无`/`不适用：纯文档`）全假。
2. **门等价性成立**：逐域循环每条出口均先写 `domain_results[slug]` 再 `continue`；异常直接抛出、无 try 包裹 ⇒ 不存在「`{}` 且未声明」到达 `all_applied` 的路径；`dry_report` 零域已声明仍走同一路径。
3. **早期返回闭合**：layout 冲突 / 落点不可解析 / 归档 / `already_closed` / `state_not_ready` / `increments_pending` / 键缺均在 `zero_expected` 之前；`delta_parse_failed` 零域指针只在 `zero_expected` 分支；未声明零域在写盘/attempt 前 skip，实测零写入。
4. **索引刷新条件等价**：旧表达式下 `status_advanced ⇒ all_applied ⇒ any_applied`，disjunction 仅新增零域已声明一档；用例 1 断言 `_index.md` 状态列 = 已收口。
5. **`_gate_status` 残余入口输出正确**：merge 失败 ⇒ `conflict` + 「变更并入 base 失败」finding、不推进不写盘（用例 7 实测）；状态行形态异常 ⇒ `conflict` + 「状态行不在 {已拆,已确认}」。
6. **`_advance_status_line` 保形**：`**状态**：已拆` / `**状态**： 已拆` / `**状态**:已确认` / `**状态**:\t已确认` / 行尾空白 ⇒ 均推进为规范形；`**状态**：已收口` 不变；门内经 `Path.read_text()` 通用换行归一后可达。
7. **verify 豁免边界**：调用在既有 `try/except Exception: pass` 内；缺失文档 ⇒ 空串 ⇒ False ⇒ 照报；有域 / `affects_global=是` ⇒ 恒 False，M275 语义未削弱；未声明零域文案带「写一行 无」指引。
8. **sync-changes 全链核验**：落点解析/归档拒绝/`do_apply = apply ∧ ¬dry_run`/预览只读/`apply_closed_changes_merge` 的 files（sync files + 未记账 `owned_files`）/`_git_add`/base 台账 `merge-<base>`/重跑幂等/三态判定与零写盘，实测与用例一致。
9. **三层联动实测**：`test_fact_writeback.py` 57 个 `def test_`（+11 函数），四轨夹具与 `baselines.collected 3191→3208` 一致；`test_platform_skips`、`test_map_anchors`、`test_canonical_consistency` 通过；锚点实测：`cli.md:19`=2348、`atlas-map.html:568`=518、`shared/gates.md` 215 行、变异上限 M400。
10. **契约/门册文字与实现一致**：`rings/facts/reference.md` §12.6/§12.8/§12.10、`shared/gates.md` :63/:64/:91、`DESIGN.md` D236、`skills/atlas-change/SKILL.md`、CHANGELOG 升级注意与 QUEUE 观察行齐备。

## 结论理由

r1 的 10 条 A 路 findings 全部按表处置，落刀实现与 RFC r3 口径一致；核心安全性论证（去 `bool(domain_results)` 的逐路径等价、空集只经已声明路径到达、索引刷新/`_gate_status`/下游消费面）经独立复算成立；`sync-changes` 的写锁、归档拒绝、base 台账记账与幂等实测正确；三层联动与契约/门册/地图锚全部实测对齐。唯一 Major（N1）不是设计本体问题，而是「节定位只认首个命中」使 fail-closed 的残留判据存在一个可构造的静默丢 delta 出口，修法局部且可补 3e 用例 + M399 扩展钉死；4 条 Minor 均为测试钉缺口、继承正则瑕疵与文档排布。故判**修后通过**，剩余必修 = N1（m1 建议随 N1 一并处理，m2–m4 可同批或登记后置）。
