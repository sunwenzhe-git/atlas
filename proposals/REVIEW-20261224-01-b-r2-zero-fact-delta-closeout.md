# REVIEW-20261224-01-b-r2 · 零产品事实 delta 的变更收口（B 路 r2 复核）

- **对象**：`proposals/RFC-20261224-01-zero-fact-delta-closeout.md`（r3）+ 实现 `607a439`（HEAD `be38b86`）
- **方式**：严格只读；`git show` / `git diff --name-only` / 全量 `--collect-only` 对拍；在 `/tmp` 解包 `git archive be38b86` 跑目标节点、`/tmp` 探针各一次；未跑全量。
- **结论**：**修后通过**（无 Critical；2 Major + 6 Minor；必修项 = M-j1 状态行正则回归、M-j2 写锁接线无钉）。
- **留痕说明**：本文件由主会话按该评审人返回文本落盘，结论与分级未改。

## r1 findings 处置核对

| 编号 | 结论 | 证据 |
|---|---|---|
| **B-M1** | **部分处置**（内容已按 r3 并入；残留矛盾 3 处） | 已一致：RFC §2.6/§3/§4.1 用例 10–11/§6 改判。**残留**：§5「§2.6 的独立入口若拍板另立 RFC 单评」、§6 A-m6「随 §2.5 CLI 移出…独立 RFC 接线」仍写移出口径；§2.7 同一禁项重复两行 |
| **B-M2** | **已处置** | 钉号在 `shared/gates.md:64` 各出现 1 次（M396–M400）；用例 docstring 标钉；§4.2 表与用例实际分支一致（3c 走 `delta_parse_failed`） |
| **B-M3** | **已处置** | 用例 1 有 `_index.md` 断言且断状态列；M400 登记在 `shared/gates.md:64`；注入「索引条件退回 `any_applied`」⇒ 该行陈旧 ⇒ 断言红，因果链成立 |
| **B-M4** | **已处置** | §2.1.2 已改述；用例 7 钉 merge 失败 ⇒ `conflict` + 不推进 + base/items 逐字节不变 |
| **B-M5** | **已处置** | `shared/gates.md:64` 第 5 列（不查什么）含「人工回写路径的状态推进（…不硬拦；零事实面已显式声明者除外）」；§3 已写明该列同步改述 |
| **B-m1** | **已处置** | `rings/facts/reference.md:574` 写明整行文法；`skills/atlas-change/SKILL.md:51` 同口径；文法未放宽 |
| **B-m2** | **已处置** | `duty-review/QUEUE.md:86` 观察行五字段齐：owner=维护者 / 补验期限 2027-03-31 / 升室判据 / 出室判据 / 车道【慢车道：契约/门禁面】；位于观察室段内 |
| **B-m3** | **部分处置** | 四件中三件单源：`DELTA_HEADING_RE`、`DOMAIN_SUB_RE`、节跨度 `_delta_section_span`；**表格行判定仍两处字面重复**（声明判定 `line.strip().startswith("|")` vs 解析器 `line.lstrip().startswith("|")`，判定等价但未提成共用件） |
| **B-m4** | **已处置** | 零域 + 解析失败追加同一句写法指针；用例 3c 断 `delta_parse_failed` 且 finding 含「按域变更 delta」+「无」 |
| **B-m5** | **已处置** | `DESIGN.md:704` D236 存在，被否列含方案 A 原形 / 方案 B / attempt 行承载 / `strip_fences` 基面 / 放宽文法 |
| **B-m6** | **已处置** | `docs/map/cli.md:19` 行数锚 2348 = 实测；`atlas-map.html:568`「verify 518 行」= 实测；`e2egen.md`/`index.md` 不触；`shared/gates.md` 实测 215 行保持 |

## 新问题（Critical / Major）

**Critical**：无。声明判据在 `/tmp` 实测：正例全真、负例全假；缺节、`None`、`123` 均 False 不抛；`all_applied` 新式在非空集下与旧式逐字等价。

**M-j1｜Major｜`_advance_status_line` 新正则在行尾 Unicode 空白方向相对基线收窄 ⇒ 本批引入半收口回归**

- 位置：`_support/fact_writeback.py:1178`（新 `[ \t]*(已拆|已确认)[ \t]*$`；基线 `3531889` 为 `(已拆|已确认)\s*$`）。
- 证据（`/tmp` 直喂文本）：`**状态**：已拆　`（行尾全角空格 U+3000）**新 False / 旧 True**；`read_requirement_fields` 对同形态读得 `已拆` ⇒ reader 容忍、推进拒绝 = 半收口形态换入口复发且是**回归**。`**状态**：　已拆`（冒号后全角空格）：新 False / 旧 False；reader 读得 `已拆` ⇒ §2.5 承诺「与 reader 同口径」未兑现（非回归）。
- 测试盲区：用例 8 仅测半角空格与制表符。
- 建议修法：`[ \t]*` → `[^\S\n]*`（除换行外全部 Unicode 空白），并在用例 8 补「行尾全角空格 / 冒号后全角空格」两断。

**M-j2｜Major｜`sync-changes --apply` 的写锁接线（A-M1 拍板硬要求）无任何测试钉，且 RFC 自述「有用例」失真**

- 位置：实现正确可静态读证（`scripts/atlas_workflow.py:2326-2330` mutating 取 `apply ∧ ¬dry-run`，`:2334-2340` 持 `WriteLock`、`WriteLockError` ⇒ exit 2）；但用例 11 只直调 `cmd_sync_changes`，绕开 `main()` 分支。全仓 grep：`workflow.main(` 零命中、`workflow-sync-changes` 零命中。
- 与自述冲突：RFC 写「已实现并有用例」。按本仓「新增行为一钉」水位，此接线是拍板项却无钉。
- 建议修法：补 `main()` 级用例（`WriteLock` 占位 ⇒ `--apply` exit 2 且 base 逐字节不变；无锁 ⇒ rc0），或校正 RFC 表述。二选一须留痕。

## Minor

1. **`shared/gates.md:63`（verify 行）未登记 M397**：RFC §3 声称「`:63` verify 行：豁免 + M397」，实测 M397 仅出现于 `:64`。建议补钉号或修正 §3 文本。
2. **B-m3 收尾**：表格行判定未提成共用件；建议提 `_is_table_row(line)` 或至少注释互指。
3. **RFC 残留文本清理**：§5 与 §6 A-m6 的「移出本批 / 另立 RFC」口径与 r3 拍板矛盾；§2.7 重复同一禁项。建议随修一并删/改（不影响机器面）。
4. **流程留痕形态欠**：落刀记录只转述「四段协议已跑」「`git diff --name-only` + `closeout_derive` 命中步骤 1/2/3/5/7/13」，未按 `shared/gates.md` §2.5「报告须含注入 diff」贴 M396–M400 注入 diff / sha256，也未按 `proposals/TEMPLATE.md` §4.5 贴原样输出。独立复算内容真、形态欠。
5. **`shared/single-source.md:59` 行号锚既有漂移**：该行写 `_support/fact_writeback.py:657`，实测 `checkout-index` 在 `:1145`（基线 `3531889` 在 `:1030`，本批 +115 行）⇒ 锚在本批前已漂；无机器门校验该表行号。建议顺手改锚或去行号。
6. **节跨度对非常规标题静默截断（既有盲区，被「与解析器同观」继承）**：`无\n\n## 域：demo\n\n表`（域小节与 delta 同级）与 `##\t按域变更 delta`（TAB 分隔 ⇒ level 算成 7）两形态均 `declared=True` 且 `deltas={}` ⇒ 域表被静默丢弃但收口照常推进。基线同逻辑（非本批回归）。建议契约 §12.6 补一句「域小节须为 delta 节的下级标题」，或登记观察室。

## 核验通过的新增点

- **三层联动实测成立**：全量 `--collect-only`（`ATLAS_TEST_ENV=macos`）= 3208，四轨 fixture 节点集与实时集双向差集均为 0，`baselines.collected` 四轨均 3208；两测试文件均在 `product_path_modules`。
- **用例数锚与源一致**：`test_fact_writeback.py` 57 `def test_`（锚 `:64`=57）；`test_atlas_workflow.py` 214（锚 `:63`=214）；`shared/gates.md` 215 行。
- **基线绿可复算**：`git archive be38b86` 解包后跑新增 17 节点全绿。
- **§4.1 断言逐条落地**：用例 1–11 的全部断言与用例实际一致。
- **契约面与机器面逐字一致**：`rings/facts/reference.md:574/:605/:607/:619` 与 `_support/fact_writeback.py:38-42` 文案、`shared/gates.md:64` 判据列、`skills/atlas-change/SKILL.md:51`、`DESIGN.md:704` 一致；字段名 `no_fact_delta` / 函数 `no_fact_delta_declared` / 子命令 `sync-changes` 全仓同构。
- **钉编号与地图**：M396–M400 全仓唯一，M401 未占用；`docs/map/gates.md` 上限 M400；`docs/map/cli.md:19`=2348、`atlas-map.html:568`=518 与实测相等。
- **`sync-changes` 纯函数面**：三态判定、apply（git add + owned_files 补账 + base 台账 `merge-<base>`）逐项被用例 10/11 覆盖，幂等实测重跑 `merged==[] and files==[]`。
- **留出验证定档可复算**：触发 (a) 不成立、触发 (b) 命中且 DR4 段级对照不命中（`bugs.md` 六段实测）；三态「单案修复（无留出集）」+ 观察行字段齐。
- **流程与纪律**：`duty-review/QUEUE.md:115-116` 已拍行 + 核销行（值域「已落」）格式合规；`CHANGELOG.md` [Unreleased] 含 fix/feat/docs 三类 bullet；`docs/guide/changelog.md` 剥 Unreleased 镜像无需改；本批新增文本无后置措辞词表命中；工作树干净，HEAD `be38b86` 仅回填 RFC/QUEUE 两文件。
