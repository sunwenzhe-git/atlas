# REVIEW-20261224-01-b · 零产品事实 delta 的变更收口（B 路 r1）

- **对象**：`proposals/RFC-20261224-01-zero-fact-delta-closeout.md`（r1）
- **结论**：**修后通过**（无 Critical；5 Major + 6 Minor）
- **方式**：只读独立评审（fresh context），与 A 路互不通气。已跑：`gh issue view 120`；对 `_support/fact_writeback.py`（92-224 / 702-728 / 1050-1479 / 1608-1644）、`workflow_verify.py` 340-414、`workflow_finish.py` 950-1010、`workflow_plan.py` 670-773、`atlas_workflow.py` 1555-1700、`atlas_continue.py` 580-660 逐段读源核对行号；grep 核对 M396/M397 占用、`dry_report` 调用方、`affected_domains` 引用计数（13 文件/45 处）、`docs/map/cli.md:19` 行数锚 2267、`shared/gates.md` 215 行锚、用例数锚 46/214 与实际 `def test_` 计数、后置措辞正则命中、`git show e906233/84506ac` 历史归属、HEAD=`3531889` 与工作树仅含本 RFC 未跟踪件。未跑任何写盘命令。
- **留痕说明**：本文件由主会话按 B 路评审人返回的文本落盘，结论与分级未改。

## Critical

无。核心设计（显式声明 → vacuous applied → 并入 base/推进/记账；未声明 → skipped + finding）经代码路径逐条推演成立；承重互补件（§2.3 verify 豁免）没有它机器自己收口的零域节点会被 verify 误报——RFC §2.7 末条对此的论证（文档级声明 vs attempt 行标记）经 `workflow_verify.py:384-393` 推演成立。

## Major

**B-M1**｜RFC §2.5、§3、§4.1 用例 8｜§2.5 存量补并 CLI 与本缺陷无因果耦合，应拆出｜issue #120 本体（零域变更不可机器收口）与「存量补并独立入口」是两件事：RFC §1.3[C] 自证存量补并可经 already_closed 分支间接触发（`fact_writeback.py:1098-1127`），且 §2.5 自身无病案（升室判据「真实采纳仓 ≥1 例」尚未发生）。把它留在本 RFC 使 §3 改动面、§4.1 用例、gates.md `:63` 用例数锚、cli.md 映射四处全部二分（「含 §2.5 时」），双评与拍板被迫评两套验收面｜**建议**：默认按 RFC 自己写好的 fallback 走——§2.5 整段经 `atlas_ledger.py append` 登记 QUEUE 观察室，本 RFC 收窄为缺陷本体；若维护者仍要做，另立独立 RFC 单评。

**B-M2**｜RFC §4.2｜声明判据（提案的 fail-closed 核心）无变异钉｜M396 只钉「恢复守卫 ⇒ 不推进」、M397 只钉 verify 豁免；「期望面为空 ∧ 未声明 ⇒ skipped」与「声明行 + 残留表 ⇒ 判未声明」没有任何注入证明。`global-rules.md` §6 要求「声称门有效必须四段对拍」，`docs/map/gates.md` 设计三律 2 要求每道门配「喂坏输入必红」证明——提案声称的防线正是这两条判据｜**建议**：补两钉（示例：M398 = `no_fact_delta_declared` 对空期望面恒真 ⇒ 用例 2 红；M399 = 摘残留表/域小节检查 ⇒ 用例 3 红），编号经 grep 确认未占用。

**B-M3**｜RFC §2.1 索引刷新条件 vs §4.1 用例 1｜`any_applied → any_applied or status_advanced` 是本 RFC 引入的行为变化，但用例清单无任何 `_index.md` 断言｜用例 1 只断 status/base/attempt/facts；若实现漏改或被回退成 `any_applied`（`fact_writeback.py:1443`），零域节点推进后派生索引陈旧（状态列停已拆），无测试红｜**建议**：用例 1 追加断言——收口后 `requirements/_index.md` 该节点行状态 = 已收口（`fact_writeback_allowed_files` 已把 `_index.md` 纳入授权集，`:1639-1641`，写它合法）。

**B-M4**｜RFC §2.1 末行「`_gate_status` 空 domain_results ⇒ conflict 分支变为不可达」｜与代码事实不符｜已声明零域需求变更若 `merge_change_into_base` 抛异常（`fact_writeback.py:1395-1400`）：`all_applied=True`、`merge_failed=True` ⇒ 不推进 ⇒ `_gate_status({}, False, False)` ⇒ `conflict`（`fact_writeback.py:1465-1479`），分支可达，只是 findings 带可读原因（行为可接受）。宣称「不可达」可能诱导后来者删分支或误以为可达性已被钉死｜**建议**：改述为「该分支仅剩 merge 失败/状态行异常两个残余入口，行为 = conflict + finding，不改」；如要钉死可补一条「零域已声明但并入失败 ⇒ conflict 不推进不写盘」用例。

**B-M5**｜RFC §3 对 `shared/gates.md:64` 的改动描述｜漏了「不查什么」列同步｜`:64` 第 4 列现文「人工回写路径的状态推进（无机器见证 ⇒ verify 假收口 WARN，不硬拦）」——定案后零域已声明节点属于「有机器见证（声明本身）」，该句与判据列的新分支直接矛盾。`docs/map/gates.md` 明言「不查列与判据列同等重要，是诚信面」｜**建议**：§3 的 `:64` 行补「不查列该句同步改述（零域已声明除外）」。

## Minor

**B-m1**｜RFC §2.1 判据 2｜声明文法拒绝自然措辞，文档面未同步收紧说明｜issue 复现与 RFC §1.3 取证自己写的「无产品事实 delta」整行不匹配文法 ⇒ 判未声明；存量节点按 issue 原话写正文会被 finding 要求改成单字 `无`。收紧动机成立（区分说明散文、`无法确定` 负例），finding 有指引可接受｜**建议**：契约 §12.6 写法说明与 `skills/atlas-change/SKILL.md` 那一句必须逐字写明「须整行 `无`/`不适用`，自由句不算」，别让文档面比机器面宽；或将文法放宽为「整行以 无/不适用 开头且不含条件疑问词」二选一，拍板时定死。

**B-m2**｜RFC §2.7 登记位置、§4.3｜QUEUE 观察行字段不全｜单案修复三态要求「QUEUE 观察行 owner/补验期限」（`proposals/TEMPLATE.md` §4.5），QUEUE 观察室行硬性格式 = owner/补验期限/升室判据/出室判据/车道（仓根 `AGENTS.md`、`QUEUE.md` 现行行皆全带）｜**建议**：§2.7 补齐 owner、补验期限、车道（判据内容已够）。

**B-m3**｜RFC §2.1 判据 3、§3 ①｜共用面只提了「标题正则」｜判据 3 文字写 `### 域：<slug>`，实际 `DOMAIN_SUB_RE = ^#{2,6}\s+域：<slug>$`（2-6 级、全角冒号，`fact_writeback.py:35`）；节跨度定位逻辑与表格行 lstrip（`|` 前导空白）也未列入共用清单——三处若另写一套会静默分叉（例如 `## 域：x` 躲过判据 3 又躲过解析器）｜**建议**：§3 ① 明确共用「标题正则 + 节跨度 + `DOMAIN_SUB_RE`」三件。

**B-m4**｜RFC §2.1 处置位置（closure_check 之后）｜零域节点连 delta 节标题都没写时走 `DeltaParseError`（`fact_writeback.py:103-105`）⇒ `delta_parse_failed`，finding 不含「写一行 无」指引——同一缺陷的两种残缺形态得到两种指引质量｜**建议**：缺节 finding 文案补半句零域写法指针，或在 §3 注明接受现状及理由。

**B-m5**｜RFC §3 改动面｜`DESIGN.md` §12 决策行先例不一致且 RFC 未表态｜同类自感知 design-conflict 修复 D231（issue #112）、D235（issue #118）都补了 D 行；直接前作 #119（`e906233`）未补（决策落 gates.md `:91` 流程门行）｜**建议**：§3「不触」清单加一句取舍（按 #119 先例落门册行即可，或按 D231/D235 先例补 D 行），避免落刀时口径临时定。

**B-m6**｜RFC §3 docs/map 行｜改动面过宽且漏了一个真实锚风险｜`e2egen.md` 载体（生成器行数锚）本 RFC 不触，列入「随实现刷新」是虚项；真实机器锚只有 `cli.md:19` 的 `| scripts/atlas_workflow.py | 2267 |`（现值核实相等，改代码必刷）与 `docs/map/gates.md` 的 `shared/gates.md(215 行)`——RFC 的 `shared/gates.md` 改动均为行内改不破坏 215，但落刀时若往 `shared/gates.md` 加了行即炸｜**建议**：§3 精确化（cli.md 必改；e2egen/index.md 视实测；把「`shared/gates.md` 行数保持 215 或同步 `docs/map/gates.md`」写进落刀清单）。

## 核验通过的点

- **行号引用全对**：`:1128/:1151/:1155-1166/:1221/:1385-1387/:1393/:1401/:1443/:1465-1479`、`workflow_verify.py:384-393`、`workflow_finish.py:984-987`、`workflow_plan.py:684-689/:715-727`、`rings/facts/reference.md:574` 逐条与源码一致。
- **契约自洽**：声明词表直接取自 `global-rules.md` §5 单源（`无`（理由可选）/`不适用（理由：…）`）；方案 B 反驳成立——§12.7 三分以「行为/范围/AC/文案」为界，交付切片/验收边界类变更属「影响范围」⇒ 合法增量节点，而域事实只承载 FN/RULE/AC/COPY ⇒ 零行级 delta 形态真实存在，硬拦会逼出伪造域或回人工改 base（违背 gates.md `:91` 底线）。
- **坑三红线遵守**：声明落 delta 节正文（第三批门辖区），不动 `fact_snapshot` 值面（`RFC-20261128-01:75`）、不动 `affected_domains` 值域（13 文件/45 处引用，grep 实测与 RFC 声称逐字一致）。
- **B2 语义不变**：键缺 WARN（`workflow_plan.py:684-689`）与键在值空 ⇒ `[]` 均保留。
- **`dry_report=True` 零调用方属实**（仅 `atlas_workflow.py:1586`、`atlas_continue.py:634` 两处调用，均不传）。
- **`atlas_continue` 不需改**：零域路径写盘集（节点 `requirement.md`/attempts、base 两文件、`_index.md`）全部在 `fact_writeback_allowed_files`（`fact_writeback.py:1608-1644`）内；`written_files = applied_files + merged_files`（`:1457`）取值与 RFC 断言一致。
- **M396/M397 一钉一注入成立**：M396 注入后仅用例 1 红（既有 46 条用例全部有域，非空集下新旧表达式等价）；M397 摘豁免仅用例 6 红；红因均为断言失败。M396/M397 编号 grep 全仓无占用。
- **三层联动已列全**：两文件均已在 `product_path_modules`（分区不动）；用例数锚恰两处（`:64` `test_fact_writeback.py=46`、`:63` `test_atlas_workflow.py=214`，实际 def 计数吻合，各仅出现一次）；「实时 collected 整体重录」口径覆盖参数化节点数漂移（用例 2 三变体）。
- **留出验证定档正确**：触发 (b) 命中（改门判据），预判与 `duty-review/bugs.md` 实际六段核对一致（不含收口门路径族可信）；三态取「单案修复」并明示待评审确认。
- **流程面**：决议记录「不适用（非门类）」成立（无新增门、无 WARN→FAIL，反而是新增 WARN 的豁免；`RFC-20261223-03` §2.1(a) 不命中；`TEMPLATE.md:10` 格式逐字匹配）；RFC 文本零命中后置措辞正则（`_support/deferred.py:30/:33-41`）；QUEUE 节标题真实存在；`tests/test_install_selfcheck.py` 存在；基线声明（HEAD `3531889`、树净）核实；git 历史归属（`84506ac`/`e906233`）核实。
- **命名一致**：`no_fact_delta_declared`/`sync-changes`/`no_fact_delta` 与仓内 snake_case 函数名、kebab-case 子命令（`fact-snapshot`/`migrate-legacy`）、attempt 键族同构。

## 结论理由

定案本身经得起红队推演：显式声明层不是仪式，它是 `global-rules.md` §5 硬规则在 delta 节零域盲区的落地，也是机器在零事实面下唯一可复算的见证，且成功避开了坑三红线与 `affected_domains` 值域两条爆炸半径更大的路；对方案 B 的驳回与既有契约（§12.7、gates.md `:91` 底线）自洽。主要问题集中在三点：§2.5 把一个无病案的附加 CLI 塞进缺陷修复批次，使整份 RFC 的验收面二义（B-M1）；提案自己的核心防线（声明判据）与索引刷新这两个新行为缺变异钉和测试断言，低于仓内「一行为一钉」的既有水位（B-M2/B-M3）；以及一处「不可达」的错误宣称和门册「不查列」漏同步两处文本失真（B-M4/B-M5）。以上全部可在修订版内以文本与用例清单改动收口，不动核心设计，故修后通过。
