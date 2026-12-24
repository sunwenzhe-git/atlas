# REVIEW-20261224-01-a · 零产品事实 delta 的变更收口（A 路 r1）

- **对象**：`proposals/RFC-20261224-01-zero-fact-delta-closeout.md`（草案 r1，基线 `3531889`）
- **结论**：**修后通过**（无 Critical；3 Major + 7 Minor）
- **方式**：只读独立评审（fresh context），与 B 路互不通气。
- **留痕说明**：本文件由主会话按 A 路评审人返回的文本落盘，结论与分级未改。

## 复现

评审人在 `/tmp` 建一次性 git 仓，以 `PYTHONDONTWRITEBYTECODE=1` 导入源仓 `_support` 复刻 RFC §1.3 全部三步：

- [A] 门返回 `{"status":"conflict","findings":[],"domains":{}}`，落一行 `{"attempt_id":"fw-c73721b7","domains":{}}` 的 attempt，节点停已拆，base 不并；
- [B] 人工置已收口后 verify 报「疑似人工假收口」；
- [C] 对同节点重跑门走 `already_closed` ⇒ base 两文件并入 + marker。

与 RFC §1.3 逐条一致。另对 §2.1 声明文法做了 24 组正反例探针、对解析器围栏盲区做了 2 组探针。

## Critical

无。

## Major

**A-M1**｜RFC §2.5 / §3（`scripts/atlas_workflow.py:2249-2254`；`_support/fact_writeback.py:640-657`）｜`sync-changes --apply` 的并发防护未指明。`merge_change_into_base` 是「读全文 → 判 marker → 改写 → `os.replace`」的非原子读改写；今天它只被 `cmd_finish` / `atlas_continue` 触发，两条路都持 `WriteLock`（`atlas_workflow.py:2254` 的 mutating 元组 + `with WriteLock(...)`；`guarded_continuation.py:191` 跨进程 flock）。新增独立 CLI 入口若不进该 mutating 元组，将与并发 finish 对同一 base 交错，双方都读到「无 marker」⇒ base `requirement.md` 追加两个 `## 变更 <CHG-id>` 节（幂等标记检查不跨进程原子）。证据：`fact_writeback.py:640-657`（marker_present 先读后写）；`atlas_workflow.py:2249` mutating 元组列举 plan/requirement/dispatch/verify/finish/archive/run/fact-snapshot/worktree，无 sync-changes。｜**建议修法**：RFC §2.5/§3 明写两条硬性接线——① 子命令名加入 `:2249` mutating 元组（`--apply` 且非 dry 时持 `WriteLock`）；② 锁失败 exit 2，与既有 `WriteLockError` 口径一致。若维护者取舍为不做 §2.5，本条随段撤销。

**A-M2**｜RFC §2.1 判据 2 / §3 ①（`_support/fact_writeback.py:34` 与 `:103`）｜「delta 节标题正则提成模块常量，解析器与声明判定共用（单源）」存在已被本仓判过的假单源陷阱：仓库现存的模块级常量 `DOMAIN_HEADING_RE`（`:34`，模式 `^#{1,6}\s+.*按域变更.*delta\s*$`，要求 delta 落行尾）是**死常量**，与解析器实际使用的内联正则（`:103`，`[^\n]*按域变更[^\n]*delta[^\n]*$`，允许 delta 后有尾文）语义不同；既往评审已把「导出 `DOMAIN_HEADING_RE` 当单源」定性为假单源并采纳（`proposals/reviews/2026-12-15-issue-87-plan-split-dual-review.md:23`）。实现者若顺手复用该常量，`## 按域变更 delta（本次为空）` 这类带尾文标题将不再被解析 ⇒ 既有节点 fail-closed 报「缺节」，且 §4.1 夹具全用无尾文标题、测不出。｜**建议修法**：RFC §3 ① 改写为「常量取 `:103` 内联模式语义（逐字节等价），删除/替换 `:34` 死常量」；§4.1 test 4 补一例「标题带尾文仍判定成立」。

**A-M3**｜RFC §2.1 判据 3｜残留 delta 判定的围栏口径未定义。判据 2 明写「节体内（围栏外）」，判据 3（不得有表格行 / `### 域：` 小节）未写围栏口径，而两可都自洽且实测有分歧：解析器本体是围栏盲的（`prd_tables.py:82-93` 逐行找 `|`，不看围栏）——实测围栏示例表挂在 `### 域：demo` 下会被当**真 delta** 解析（`affected=[]` 时 parse 即红，文案「∉ affected_domains」，不含「无」写法指引）；不挂域小节的**裸围栏示例表**则完全不可见（`deltas={}`、closure 过），此时声明判定的基面成为唯一闸门：`strip_fences` 基面 ⇒ 放行（宽松），raw 基面 ⇒ 拦下（fail-closed）。§4.1 test 3 只测了「无围栏的残留表」，测不到这个分歧点。｜**建议修法**：RFC §2.1 判据 3 明写基面，建议 = 与解析器同观（raw、围栏盲），理由 = fail-closed +「解析器怎么读」与「声明能不能立」同基；并在 test 3 加「裸围栏示例表」一例固化。若反向拍板 `strip_fences` 基面，也须写明并测试。

## Minor

**A-m1**｜RFC §2.1「`_gate_status` 的『空 domain_results ⇒ conflict』分支变为不可达」｜论证过强。两路仍可达且以 conflict 落地：① 零域已声明 + `merge_change_into_base` 在预检之后失败（如 `_merge_atomic_write` 的 I/O 错误；预检 `:1190-1208` 只覆盖 items 冲突/base 缺失/symlink，不覆盖落盘 I/O）⇒ `merge_failed=True`（`:1398-1400`）⇒ 不推进 ⇒ `_gate_status({}, False, False)` → conflict（但带 findings，可读）；② `_advance_status_line`（`:1058`）要求值紧跟冒号，而 `read_requirement_fields`（`workflow_plan.py:593`）容忍 `**状态**： 已拆`（冒号后空格）——该形态过 `:1130` 入口检查但推进失败 ⇒ 同样落 conflict + finding。结论不受影响（conflict + 可读 findings 恰是这两场景的正确输出，「不改 `_gate_status`」的决策仍成立），但 RFC 的「不可达」应改述为「常规路径不可达；merge 失败 / 状态行形态异常两路仍可达且带 findings」。

**A-m2**｜RFC §2.1 机器文法｜CRLF 落点未写。实测 `无\r\n` 在 raw 文本 + `re.M` 下不匹配 `[。.．]?$`（`$` 只认 `\n`，残留 `\r`），`splitlines` 基面则正常。`parse_domain_deltas` 本身即 `splitlines` 基面。｜**建议修法**：文法条目补一句「判定以 splitlines 逐行为基面，不得对 raw 文本施行多行正则」。

**A-m3**｜RFC §4.1 用例 3｜「残留 delta 表（或 `### 域：` 小节）」在「域小节 + 带数据行」形态下出口在 `closure_check`（finding 文案 =「delta 小节超出声明域：…」，不含「无」写法指引）而非声明判定；断言「同 2（finding 含写法指引）」会错位假红。｜**建议修法**：用例 3 夹具限定为「无域小节的裸表」或「仅表头的域小节」（后者 parse 零数据行不报、deltas 不含该键，实测由声明判定接住），或把断言放宽为 skipped_reason + 状态不推进。

**A-m4**｜RFC §2.3 verify 豁免｜文档级见证使「回溯清空 affected_domains + 删既有 delta 表 + 补一行 `无` + 人工翻已收口」的故意伪造免报。这是任何文档级见证方案的固有面，RFC §5 已登记残留风险且证伪条件可操作；该路径要求销毁文档内证据（git 历史可追溯），WARN 防的「无意假收口」不受影响。可接受。｜**建议（可选）**：对「已声明零域 ∧ 台账无任何 attempt 行」的纯人工收口节点补一条低危提示，与「门收口的零域（有 `domains={}` 的 attempt 行）」区分，成本一行。

**A-m5**｜RFC §2.3 / §3｜`no_fact_delta_declared` 的异常契约未写。verify 调用点包在 `except Exception: pass`（`workflow_verify.py:399`）内，函数若抛（如缺 delta 节、编码异常）会静默吞掉整段假收口检查（fail-open）。｜**建议修法**：§3 表格补一句「本函数对一切异常输入（含 delta 节缺失）一律返回 False，不得抛」；§4.1 test 4 补「缺 delta 节 ⇒ False」反例。

**A-m6**｜RFC §2.5「向 base 的 `apply-attempts.jsonl` 追加一行记账（与收口门 already_closed 分支同形）」｜「同形」指行形状，台账地址不同：门 already_closed 分支记账在**被重跑节点**的台账（`fact_writeback.py:1107,1119` 的 `attempts_load/append(req_dir)`），§2.5 落 base 台账。因判重（recorded）是逐台账的，同一 merged 文件可在多台账重复记账（现状 already_closed 对 base 重跑时已如此），幂等不受影响。｜**建议修法**：§2.5 措辞写明「同形 = 行形状；台账地址 = base（有意新选择）」，避免实现者误解为复用 already_closed 的记账地址。

**A-m7**｜RFC §2.7 证伪条件取证命令｜`grep -L "无" <节点>/requirement.md` 方向反了：`-L` 列**不含**「无」的文件，反查已声明节点应为 `grep -l`（小写）。一字之差，照抄即取错集合。

## 核验通过的点

1. §1.3 三步复现独立重放全部一致（含 attempt_id 形态、`findings=[]`、verify 文案）。
2. **`bool(domain_results)` 去除的等价性论证成立**：逐域循环（`fact_writeback.py:1221-1340`）对期望集每个 slug 的所有路径——GLOBAL_KEY（`:1222`）、域文件缺失（`:1228`）、无 delta（`:1234`）、rebase 冲突（`:1260`）、应用冲突（`:1282`）、bump/expiry/readme/差分校验（`:1288-1337`）、applied（`:1338`）——全部先写 `domain_results[slug]` 再 continue，无一旁路；循环中途异常则直接抛出、永不到达 `all_applied` 行。故「到达该行时 `domain_results == {}` ⇔ 期望集为空」成立，且新判定位于 `closure_check` 之后、逐域循环之前，期望集为空且未声明者已提前返回 ⇒「⇔ 已过声明判定」成立。非空集下新旧表达式逐字等价。
3. 索引刷新条件 `any_applied → any_applied or status_advanced` 对既有路径零副作用：旧表达式下 `status_advanced` ⇒ `all_applied` ⇒ `any_applied`（`:1385/:1401/:1443`），故 disjunction 不改变任何既有取值；仅零域已声明新增一档。已收口重跑幂等亦核验：首次收口的 attempt 行含 `merged_files`，重跑 already_closed 分支的 recorded 判重（`:1107-1111`）使 files 为空 ⇒ 不追记、base 逐字节不变——RFC 用例 1 的重跑断言可达。
4. 下游兼容：`cmd_finish` 文本仅特判 `blocked_env`（`atlas_workflow.py:1659`），`status=applied` + `status_advanced` 走既有「★」分支（RFC §3 已列改文案）；`atlas_continue` 透传 status/written_files（`atlas_continue.py:637-645`），零域已声明时 `written_files` = base 两文件，均在 `fact_writeback_allowed_files` 的谱系 base 段内（`fact_writeback.py:1634-1638`）。
5. `run_closeout_gate(dry_report=True)` 仓内零调用方核实（全仓 grep；tests/cmd_finish/atlas_continue 均只传两参）——「不动 dry_report 分支」成立。注：dry_report 下状态推进/attempt 追加本就不被守卫（`:1401/:1437` 无 dry 检查），属既有瑕疵、零调用方、RFC 明确不碰，可接受；仅提醒索引刷新条件改写时保持 `not dry_report` 挂在整条件上。
6. 崩溃窗口自愈成立：`merge_change_into_base` 单文件原子 + 失败回滚（`:675-694`），marker 幂等 + 条目去重使重跑收敛；推进后、追记前崩溃由 `owned_files` 补账（`:1428-1434`）覆盖，重跑补一行 attempt，base 不重写。
7. `_prepare_merged_body` 把 delta 节标题中和为「按域变更 表」（`:478-497`，实测正则要求标题含「delta」故中和后不再命中）⇒ 声明行随正文并入 base 不会让 base 日后的声明判定误命中——RFC 设计与既有防二次解析机制兼容。
8. 历史归属与数据面准确：`git log -S "bool(domain_results)"` 唯一命中 `e906233`；`84506ac` 原形为 `if (domain_results and all(...))`（逐字节核实）；`affected_domains` 13 文件 / 45 处引用实测相符；gates.md `:63/:64/:91` 行号与 RFC 引用相符；bugs.md 六段确不含收口写回门路径族 ⇒ §4.3 预判成立（留出验证行的评审侧义务已注意，落刀时附证即可）。
9. 声明文法边界压测通过：`无法确定` / `无误` / `无需写回` / `无产品事实 delta` / `1. 无` / `**无**` 均不匹配（无误报）；`无` / `不适用（理由：…）` / `- 无` / `无。` / 全半角括号混排（成对延伸至行尾）均匹配；括号后有尾文（如 `无（理由）如下`）不匹配 = fail-closed，可接受但 RFC 宜知会。
10. 未声明路径不落 attempt 行（提前返回在 `:1437` 之前），且修复了现状「零域冲突也落一行 `domains={}` 的空账」——比现状更干净，与 §4.1 用例 2 一致。
11. M271–M275、M395 判据逐条核查：均不涉零域形态（M275 夹具 `affected_domains="demo"`），「全部保留并应保持绿」可信；M396/M397 两注入与各自必红用例的因果链成立。
12. 元数据侧口径一致：`affected_domains` 值纯空白/纯顿号 ⇒ `[]`（`_parse_domain_list`，`workflow_plan.py:769-773`），与 B2「键在值空 = 已声明空」同口径；「空白与评估过为无」的分离由 delta 节声明行承载，符合 `global-rules.md` §5（`:39`）而非新增第三语义。
13. §2.7 最强反方（§12.7 三分）引用属实；其否定「方案 A 原形」的论据（残留表静默丢）经代码推演成立（裸表在解析器视野外、closure 不报）；issue #120 原文与 §1.1 转述一致（已核对 `gh issue` body）。

## 结论理由

RFC 的病根归纳（两个态被压成一个）与定案（显式声明 = vacuous applied，未声明 = finding）方向正确：核心安全性论证（去 `bool(domain_results)` 的等价性）经逐路径核查成立，门状态/幂等/崩溃补账/下游消费面全部兼容，且 §1.3 证据链已独立复现。三个 Major 都不推翻设计本体：A-M1 只在 §2.5 并入时成立且修法是一行接线；A-M2/A-M3 是「文法单源化」自身的规格钉子——本 RFC 的价值恰恰在于把机器文法定死，这两处不定死就会在实现时分叉。Minor 皆为措辞/夹具级修正。建议：按 A-M1–A-M3 补丁后采纳，§2.5 由维护者拍板时随 A-M1 一并定夺；Minor 项落刀时顺手修，不构成再评门槛。
