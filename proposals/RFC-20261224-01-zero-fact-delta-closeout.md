# RFC-20261224-01 · 零产品事实 delta 的变更收口：显式声明「无」即机器收口并入 base（issue #120）

- **状态**：**已落刀（2026-12-24，提交 `607a439` + r2 复核补口 `9cb01bb`）**（r1 双评修后通过；r2 findings 处置；r3 = 维护者拍板口径〔A′ + 存量补并 CLI 并入本批〕；r2 复核 A/B 修后通过 → r4 补口落刀）
- **日期**：2026-12-24 · **owner**：@sunwenzhe
- **依据**：issue #120（流水线自感知上报，`design-conflict`）；`_support/fact_writeback.py:1064-1479`；`_support/workflow_verify.py:376-401`；`_support/workflow_finish.py:979-987`；`rings/facts/reference.md` §12.6 / §12.8 / §12.10；`shared/gates.md` 收口写回门行（`:64`）、verify 行（`:63`）、`merge_change_into_base` 行（`:91`）
- **分诊**：路径=慢车道方案｜改动面=慢车道｜依据=issue #120 + 落点在 `_support/`（共享内核）、`scripts/atlas_workflow.py`、`rings/facts/reference.md`、`shared/gates.md`
- **决议记录**：不适用（非门类：既有收口写回门的推进条件补「零事实面」分支 + 既有假收口 WARN 的豁免；不新增门、不将 WARN 升 FAIL）
- **基线**：HEAD `3531889`；工作树干净，无并行在飞件
- **档位 / 车道**：收口写回门判据修正，**慢车道**
- **触发**：维护者 2026-12-24 会话原话「修一下这个问题」（指向 issue #120）
- **双评留痕**：r1 A `proposals/REVIEW-20261224-01-a-zero-fact-delta-closeout.md`（修后通过，0C+3M+7m）／B `proposals/REVIEW-20261224-01-b-zero-fact-delta-closeout.md`（修后通过，0C+5M+6m）；r2 复核 A `proposals/REVIEW-20261224-01-a-r2-zero-fact-delta-closeout.md`（修后通过，0C+1M+4m）／B `proposals/REVIEW-20261224-01-b-r2-zero-fact-delta-closeout.md`（修后通过，0C+2M+6m）

---

## 1. 现象与取证

### 1.1 现场证据（issue #120 原文要点）

- 需求变更的合法形态之一是「不改产品事实」：`affected_domains` 为空、`affects_global_fact=否`、`fact_snapshot` 写明无产品事实 delta。该形态能通过元数据键检查与 `closure_check`（`expected=set()`、`declared=set()`）。
- 收口门 `all_applied` 要求 `bool(domain_results)` ⇒ 空域集合恒假 ⇒ 既不推进「已收口」，也不触发 `merge_change_into_base` 并入 base。
- `_gate_status` 把空 `domain_results` 归为 `conflict` 且 `findings` 为空（无原因可读）。
- `workflow_verify` 的「人工假收口」WARN 以「至少一个域 applied」为机器见证 ⇒ 人工推进的零域变更被误标 WARN。
- 结果：纯运维 / 文档 / 口径类变更只能人工改状态 + 手工并入 base，与「base 唯一最新事实、需求变更收口时机器并入 base」契约冲突。

### 1.2 代码取证（`3531889`）

| 位置 | 现有行为 |
|---|---|
| `_support/fact_writeback.py:1128-1129` | `affected = _parse_domain_list(...)`，键在值空 ⇒ `[]` |
| `:1151-1153` | 预检只看 `affected_domains` / `fact_snapshot` 两键**是否存在**（不看值） |
| `:1155-1166` | `parse_domain_deltas` 只要求 delta 节标题存在；`closure_check({}, [], False)` 零 findings |
| `:1221` | 逐域循环遍历 `sorted(set(affected) ∪ {__global__}?)` ⇒ 零域时零次迭代，`domain_results == {}` |
| `:1385-1387` | `all_applied = (bool(domain_results) and all(...) and not any(skipped))` ⇒ 空集恒假 |
| `:1393`、`:1401` | 并入 base 与状态行推进都以 `all_applied` 为前置 ⇒ 零域变更两者都不发生 |
| `:1465-1479` `_gate_status` | 未推进、无 applied、`domain_results` 为空 ⇒ 落到 `conflict` |
| `:1443` | 索引刷新条件 = `any_applied`（≥1 域 applied 才刷） |
| `_support/workflow_verify.py:384-393` | `_machine_seen` 要求 `(r.get("domains") or {})` 为真且至少一个域 applied ⇒ `domains == {}` 恒无见证 |
| `_support/workflow_finish.py:984-987` | `product_fact_writeback`：缺陷 / 跨仓子需求 = `conditional`（`cmd_finish` 不过门），其余 = `required`（过门）⇒ 本缺陷的作用域 = 初始需求与需求变更 |
| `_support/workflow_plan.py:715-727` | B2 既有语义：`affected_domains` 键缺 ⇒ `null`；键在值空 ⇒ `[]`（已声明空）。键缺才 WARN（`:684-689`），值空不告警 |
| `rings/facts/reference.md:574` | delta 节「已确认态必填：每受影响域一小节」——对零受影响域的写法无规定 |

**历史归属（`git blame`）**：`domain_results` 真值守卫自 `84506ac`（2026-11-29，写回引擎首批）即存在（原形 `if (domain_results and all(...) ...)`）；`e906233`（2026-12-24，issue #119）把它重构成 `all_applied = (bool(domain_results) and ...)`，并把「并入 base」挂到同一条件上。即：#119 没有引入该守卫，但让它从「不推进」升级为「合不回 base」。

### 1.3 复现（2026-12-24 实测，`/tmp` 临时副本，复用出厂夹具 `tests/test_fact_writeback.py::_prepare_gate_fixture`；A 路评审独立重放一致）

已收口 base 下新建需求变更节点：`**affected_domains**：`（空）、`**affects_global_fact**：否`、`**fact_snapshot**：无（本次变更不改产品事实）`、正文 delta 节写「无产品事实 delta」、带 1 条新增条目。

```text
[A] 零域变更过收口门:
    status = conflict | status_advanced = False | skipped_reason = None
    findings = []                 domains = {}
    节点状态 = 已拆               base 已含变更节 = False
    apply-attempts.jsonl 末行 = {"attempt_id": "fw-c73721b7", "started_at": "…", "domains": {}}
[B] 人工置已收口后 verify 的需求落点 findings:
    - 需求落点 …/changes/CHG-20261224-01 状态 = 已收口 但无机器写回 attempt （RFC-20261128-01-B3）：
      疑似人工假收口——按域应用无机器见证，请核对域产品事实是否已按 delta 沉淀
    机器见证表达式 = False
[C] 对照——对已收口 base 重跑门: skipped_reason = already_closed
    merged_files = ['product/requirements/demo-req/requirement.md', 'product/requirements/demo-req/items.md']
    base 已含变更节 = True | 条目已并入 = True
```

三条结论：① 门对零域变更返回无原因的 `conflict`，节点停在已拆；② 人工收口被 verify 误报；③ 存量补并逻辑本身可用，但只能借「对同谱系某节点重跑 finish」间接触发，没有独立入口。

### 1.4 病根归纳

1. **两个态被压成一个**：「期望事实面为空」（评估过为无）与「机器什么都没见证」（元数据没填 / 域全 skipped）在 `domain_results == {}` 上同形。守卫为了拦后者，把前者的 vacuous truth 一并否掉。
2. **契约没有给「评估过为无」机器可读形态**：`affected_domains` 键在值空既可能是「声明空」也可能是「忘了填」；B2 语义只到「键缺 ⇒ WARN」。守卫因此无法区分，只能一刀切不推进。`shared/global-rules.md` §5 已有硬规则「可无项必须显式，空白与评估过为无不得同形」，但 delta 节零域写法没有落这条规则。
3. **并入 base 与状态推进共用同一前置**（#119 的正确设计），使老守卫的后果从「不推进」变成「唯一事实断链」。

---

## 2. 决策

### 2.1 核心定案：零产品事实 delta 必须显式声明；已声明 = 全部事实面已应用

#### 2.1.1 声明判据（单源函数 `_support/fact_writeback.py::no_fact_delta_declared(req_text, affected, affects_global) -> bool`）

三条全满足才为真：

1. **期望事实面为空**：`affected_domains` 键在且值空，`affects_global_fact` ≠ `是`（与 `closure_check` 的 `expected` 集同口径）。
2. **delta 节内有显式声明行**：节体内**围栏外**至少一行，去首尾空白与可选列表符号后为 `无` 或 `不适用`，可带一对括号理由、可带句末句号。机器文法 `^(?:[-*+]\s+)?(?:无|不适用)(?:\s*[（(].*[）)])?[。.．]?$`。自由说明文字（如「无产品事实 delta」「这次不涉及事实」）**不算**声明；括号后还有尾文（如 `无（理由）如下`）不匹配 = fail-closed；`无法确定` / `无误` / `无需写回` 等负例不匹配。**判定以 `splitlines()` 逐行为基面**，不得对 raw 文本施行多行正则（CRLF 安全）。
3. **节体内无残留 delta**（**raw 基面、围栏盲**——与解析器同观；解析器逐行找 `|` 不看围栏，声明判定不得比解析器更宽）：不得有表格行（`lstrip()` 后以 `|` 开头）、不得有域小节行（`DOMAIN_SUB_RE = ^#{2,6}\s+域：(?P<slug>[a-z0-9][a-z0-9-]+|__global__)\s*$`）。围栏内的示例表同样算残留（fail-closed）；节内不要放示例表。**全文须恰有一个「按域变更 delta」节**（多节时解析器只读首节，后节真表会被静默忽略后照常收口——零域声明路径 fail-closed 拒认，r2 复核 A-N1）。

**共用四件（解析器与声明判定同源，不得各写一套）**：

- **delta 节标题定位正则**：`DELTA_HEADING_RE = ^#{1,6}[ \t]+[^\n]*按域变更[^\n]*delta[^\n]*$`（r2 复核 A-m1 纠正：旧内联 `\s+` 可跨行被普通段落冒领、级数 `split(" ")[0]` 对 TAB 标题算错，均改；允许 delta 后带尾文）；**删除死常量 `DOMAIN_HEADING_RE`（`:34`，模式要求 delta 落行尾，语义不同且全仓零引用；既往评审已把「导出该常量当单源」定性为假单源，`proposals/reviews/2026-12-15-issue-87-plan-split-dual-review.md:23`）**。带尾文标题（如 `## 按域变更 delta（本次为空）`）必须继续被解析。
- **节跨度定位**（标题层级 → 下一个同级/更高级标题或 EOF）。
- **`DOMAIN_SUB_RE`**（`:35`）。
- **表格行判定**（`_is_delta_table_row`：`lstrip()` 后以 `|` 开头；r2 复核 B-m3 提公用件）。

**异常契约**：本函数对一切异常输入（delta 节缺失、非 str 等）返回 `False`，**不得抛**——verify 的调用点包在 `except Exception: pass`（`workflow_verify.py:399`）里，抛异常会静默吞掉整段假收口检查（fail-open）。

#### 2.1.2 门的处置（`run_closeout_gate`）

声明判定放在 `closure_check` 通过之后、父子切片门之前：

| 情形 | 处置 |
|---|---|
| 期望面为空 ∧ 已声明 | `no_fact_delta = True`；`all_applied` 按空集取 vacuous true。其后与有域节点同一条路：需求变更先过并入预检 → `merge_change_into_base` → 状态行推进「已收口」→ `sync_closed_changes_into_base` → attempt 记账（`domains: {}`）→ 索引刷新。门回传 `status=applied`、`status_advanced=True`、`no_fact_delta=True` |
| 期望面为空 ∧ 未声明 | `skipped_reason=change_package_incomplete` + 一条可读 finding（指明：保留 delta 节标题、节体内单独写一行 `无`、不要留 delta 表；否则补全 `affected_domains` 与各域小节）；不写盘、不推进、不并入，不落 attempt 行 |
| 期望面为空 ∧ delta 节缺失 / 解析失败（`delta_parse_failed` 分支） | 既有 findings 之外**追加同一句零域写法指针**（缺节与零域是同一缺陷的两种残缺形态，给同等质量的指引） |
| 期望面非空 | 行为逐字节不变（既有 M271–M275、M395 钉全保留） |

不新增门状态值、不改 `_gate_status`：已声明路径下 `status_advanced=True` ⇒ 既有首分支返回 `applied`；未声明路径提前以 `skipped` 返回。`_gate_status` 的「空 `domain_results` ⇒ conflict」分支在**常规路径**不再被触发，但仍有两个残余入口（输出都是 `conflict` + 可读 finding，行为正确，不改）：① 已声明零域变更在并入 base 时落盘失败（`merge_failed=True` ⇒ 不推进）；② 状态行形态异常（`_advance_status_line` 不匹配 ⇒ 不推进）——入口 ② 由 §2.5 的连带修正收掉。

**`all_applied` 的写法**：去掉 `bool(domain_results)`。安全性论证（A 路逐路径核验通过）：逐域循环对期望集的每个 slug 的全部出口——`__global__`（`:1222`）、域文件缺失（`:1228`）、无 delta（`:1234`）、rebase 冲突（`:1260`）、应用冲突（`:1282`）、bump/expiry/readme/差分校验（`:1288-1337`）、applied（`:1338`）——都先写 `domain_results[slug]` 再 `continue`，无一旁路；循环中途异常直接抛出、永不到达该行。故到达该行时 `domain_results == {}` ⇔ 期望集为空 ⇔ 已过 2.1.1 声明判定（未声明者已提前返回）。非空集下新旧表达式逐字等价。

**索引刷新条件**：`if any_applied and not dry_report:` → `if (any_applied or status_advanced) and not dry_report:`。既有路径零副作用（旧表达式下 `status_advanced` ⇒ `all_applied` ⇒ `any_applied`）；零域已声明时状态已推进，派生索引须跟上（`_index.md` 在 `fact_writeback_allowed_files` 授权集内，`:1639-1641`）。

### 2.2 为什么「显式声明」是必要条件而不是仪式

- 这道门据此做两件有后果的事：把确认稿正文与条目写进 base、把节点置「已收口」。在零事实面的场合，机器唯一能见证的就是这份声明本身。
- 仓内已有同源硬规则与先例：`shared/global-rules.md` §5「空白与评估过为无不得同形（先例 D81 / M73）」。本提案是把该规则落到 delta 节零域这一处此前的盲区。
- 代价 = 落点文档多一行 `无`；收益 = 「忘了填域」不会 glide 到「已收口 + 并入 base」——它得到的是一条写明怎么改的 finding。
- **文档面逐字收紧**（与机器面同宽）：契约 §12.6 与 `skills/atlas-change/SKILL.md` 的写法说明必须逐字写明「须整行 `无` 或 `不适用`（可带括号理由），自由句不算；节内不得留 delta 表（含围栏内示例）」。文法不放宽（B-m1 的放宽支不采：负例 `无法确定` 的误报代价高于写法从严的摩擦）。
- 不放宽 `fact_snapshot`：坑三红线（本层对它只看键存在与否，值永不结构化），预检维持只看键。零域节点手写 `**fact_snapshot**：无`；`atlas workflow fact-snapshot` 对零域节点维持 `skipped`（无登记对象），不改。
- 不改 `affected_domains` 值域（不引入 `无` 作为该键取值）：该键在 `validators` / `_support` / `scripts` 共 13 个文件被消费（45 处引用），改值域的爆炸半径远大于本缺陷。

### 2.3 verify 机器见证：已声明的零事实面免报假收口

`_support/workflow_verify.py` 假收口判定（状态 = 已收口 ∧ 元数据两键在 ∧ 无 all-applied attempt）补一支：

- 节点满足 `no_fact_delta_declared`（与门同一函数）⇒ 不报「疑似人工假收口」。理由：该 WARN 防的是「事实写回无机器见证」；零事实面没有写回可见证，机器可复算的见证就是这份显式声明。声明是文档级事实，不依赖 attempt 行，故存量人工收口的零域节点补写声明后即免报。
- 期望面为空但未声明 ⇒ 照报，文案追加一句指引（在 delta 节写一行 `无`）。
- 有域节点：判定不变。类型过滤（缺陷 / 跨仓子需求不报）不变。
- **固有残留面（接受）**：文档级见证使「清空域 + 删既有 delta 表 + 补一行 `无` + 人工翻已收口」的蓄意伪造免报；该路径要求销毁文档内证据（git 历史可追溯），且 WARN 防的是无意假收口，不受影响。不为此新增「已声明 ∧ 无 attempt 行」的低危提示（不新增提示面）。

### 2.4 适用范围：门内判定不分节点类型

- **需求变更**：本缺陷主体。已声明零域 ⇒ 并入 base + 推进。
- **初始需求**：同一规则。契约 §12.6 生效矩阵对初始需求与需求变更的措辞同为「必填」，机器读法同为「键在」；显式声明「无」的初始需求同样 vacuous 推进。不单列类型分支（少一个特例）；若评审或维护者认为初始需求必须至少一个域，收窄只需在 2.1 判定外加一个 `kind` 条件。
- **缺陷 / 跨仓子需求**：`finish` 不对它们跑这道门（`conditional`），verify 也不对它们报假收口——本提案零接触。

### 2.5 连带修正：状态行冒号后带空白时机器永不推进

实测（探针，2026-12-24）：节点写 `**状态**： 已拆`（冒号后一个空格）时，`read_requirement_fields`（`workflow_plan.py:593`）容忍并读得 `已拆` ⇒ 过门入口检查（`:1130`）；`_advance_status_line`（`:1058`，`^(\*\*状态\*\*[：:])(已拆|已确认)\s*$`）不容忍 ⇒ 收口门把域事实写进盘后 `status_advanced=False`、`status=partial`、节点停在已拆，finding 却是「状态行不在 {已拆,已确认}，跳过推进」（误导）；重跑还会撞上已应用的 delta。后果 = 半收口（域事实已改、节点未收口）。

- **修**：`_advance_status_line` 改行基扫描：冒号后 / 行尾容忍任意非换行空白 `[^\S\n]*`（含全角空格 U+3000——r2 复核 B-M-j1：`[ \t]*` 比基线 `\s*` 窄，`**状态**：已拆　` 属回归；冒号后全角空格亦与 reader strip 对齐），跳过围栏内示例状态行（与 `read_requirement_fields` 走 `strip_fences` 同观，A-m3），重写为规范形 `**状态**：已收口`；不动其他状态行消费方。
- 该缺陷由 A 路评审在核验「`_gate_status` 残余入口」时发现；因后果是半收口且修法一行，并入本批，单独列此节以便评审与拍板看清范围增量。

### 2.6 存量补并独立入口（r3：维护者拍板并入本批）

issue 另建议给 `sync_closed_changes_into_base` 一个独立 CLI 触发面（只读预览 + `--apply`）。r1 双评建议拆出独立 RFC（验收面二分）；**维护者 2026-12-24 拍板「并入本批一起做」**——照此并入本批，并按 A-M1 / A-m6 补两条硬接线：

- **子命令**：`atlas workflow sync-changes --requirement <落点> [--apply] [--json]`。解析落点 → 谱系 base（传 base 或其下任一增量节点均可；沿用 `resolve_requirement_argument`）；base 位于 `requirements/archive/` ⇒ 拒绝（归档只读）。
- **默认只读预览**（零写盘）：列出 `changes/` 下需求变更节点三态——`待并入`（已收口 ∧ base 无幂等 marker）/ `已并入`（base 带 `<!-- atlas:merged-change:<CHG-id> -->`）/ `在途`（未收口）；输出计数行（待并入 / 已并入 / 在途）与逐节点行。
- **`--apply`**（`--dry-run` 叠加时按预览处理）：调既有 `sync_closed_changes_into_base` + `git add` 写盘文件 + 把 `owned_files` 中未记账者补进 files（同收口门 `already_closed` 分支的崩溃补齐语义）+ **向 base 的 `apply-attempts.jsonl` 追加记账行**（行形状同 `already_closed` 分支：`attempt_id = merge-<base>` / `merged_files`；台账地址 = base，有意选择，A-m6）；任一 `errors` ⇒ exit 1 并逐条打印。
- **写锁接线（A-M1）**：`main()` 的 mutating 判定对 `sync-changes` 取 `apply ∧ ¬dry-run`（同 `migrate-legacy` 口径），持 `WriteLock(root, holder="workflow-sync-changes")`；锁冲突 exit 2（既有 `WriteLockError` 口径）。`merge_change_into_base` 是非原子读改写，不持锁会与并发 `finish` 交错写出双变更节。
- 两个纯函数承载（`_support/fact_writeback.py`）：`closed_changes_merge_status(root, base_dir) -> list[dict]`（只读三态）、`apply_closed_changes_merge(root, base_dir) -> dict`（sync + git add + 记账）。
- 不改收口门 `already_closed` 分支（既有 M395 与存量补并用例钉住）。

### 2.7 明确不做

- 不新增门状态值；不改 `_gate_status`；不新增硬门或把 WARN 升 FAIL（未声明零域仍是 `skipped` + 人工提示的宽车道）。
- 不解析 `fact_snapshot` 的值（坑三红线）；不改 `register_fact_snapshot`。
- 不改 `affected_domains` 值域；不改 B2 的键缺 WARN。
- 不动 `run_closeout_gate(dry_report=True)` 分支（仓内零调用方）。
- 不改缺陷 / 跨仓子需求的收口路径。
- 不新增 verify 提示面（§2.3 的可选低危提示不做）。
- 不放宽声明文法（§2.2）。
- 不重构收口门 `already_closed` 分支（§2.6 的辅助函数独立承载，门内不改调）。

### 2.8 最强反方与证伪条件

**最强反方**（同时否决了 issue 的方案 B 与「不加声明、直接去守卫」的 A 原形）：

> `rings/facts/reference.md` §12.7 写明「确认后影响行为 / 范围 / AC / 文案的新建增量节点」「无行为 / 范围 / AC / 文案影响的纯澄清在同一节点内追加修订记录」。既然域产品事实只承载能力 / 规则 / AC / 文案规范，一个对这四者零影响的变更按契约本就不该建变更节点。所以正解是方案 B（确认门硬拦零域变更），承认零域等于给「漏填域」开了一条机器收口的旁路。

**回应**：§12.7 的分界对象是「行为 / 范围 / AC / 文案」是否有影响，不是「域产品事实文件是否有行级 delta」。改变交付切片顺序、上线与验收边界、依赖与风险决策，是真实的范围决策变化——需要独立生命周期、独立任务卡与审计记录——却可以不产生任何域事实行级变化。禁掉这类节点只有两条出路：伪造一个域，或回到人工改 base，后者正是 #119 确立的底线要消灭的。方案 B 把「漏填」的风险换成了「伪造或绕开」的必然。而「不加声明的 A 原形」确实如反方所说开旁路，所以本提案以显式声明为前置：漏填者拿到的是 finding，不是已收口。

**证伪条件**（`discriminating_check` 形态）：

- 观测：真实采纳仓出现「已显式声明零域、收口并入 base 后被证明确有域产品事实漏写」的变更。
- 取证命令：对已收口需求变更节点筛出已声明节点——落刀后调 `_support.fact_writeback.no_fact_delta_declared`（与门同源）；未落刀前可用近似 `grep -lE '^(?:[-*+][[:space:]]+)?(?:无|不适用)' <节点>/requirement.md`（小写 `-l`，列**含**声明的文件）——再与该变更的实现 diff 所触域的 `product/facts/<slug>-facts.md` §七修订记录对账。
- 预期差值：0 例 = 方案成立；≥ 1 例证实 = 判本方案错，改走方案 B（确认门硬拦零域变更并给出显式的无事实变更收口路径）。
- 登记位置（落刀时经 `atlas_ledger.py append`）：`duty-review/QUEUE.md` 观察室一行——owner = 维护者；补验期限 = 2027-03-31；升室判据 = 真实采纳仓出现 ≥ 1 例上条证伪样本 ⇒ 改走方案 B；出室判据 = 至 2027-03-31 零实例 ⇒ 归档；车道 = 【慢车道：契约/门禁面】。

**其他备选与否决理由**：

- **issue 方案 A 原形**（元数据齐全 + closure 通过即 vacuous）：未区分「声明空」与「忘了填」，与 `global-rules.md` §5 冲突；且「声明无却残留 delta 表」时会静默丢表。
- **issue 方案 B**（硬性要求至少一个域）：见最强反方的回应。
- **verify 用 attempt 行标记承载豁免**（门在 attempt 行写 `no_fact_delta: true`，verify 认该字段）：存量人工收口的零域节点没有这种行，WARN 会一直报到某个门重跑为止；文档级声明可复算，覆盖前向与存量两种形态，且不新增只有单一消费者的台账字段。
- **用 `strip_fences` 基面判残留表**（比解析器宽）：裸围栏示例表会被放行，而解析器对挂在域小节下的围栏表照单全收——声明判定与解析器不同基会开「声明无、解析出 delta」的分叉；取与解析器同观（raw、围栏盲）fail-closed。
- **放行而非跳过「期望面为空 ∧ 未声明」**：等于 A 原形，漏填无感。

---

## 3. 机器契约与改动面

| 文件 | 改动 |
|---|---|
| `_support/fact_writeback.py` | ① 删除死常量 `DOMAIN_HEADING_RE`（`:34`，零引用）；以解析器内联正则（`:103`）语义提成模块常量，**节标题正则 + 节跨度定位 + `DOMAIN_SUB_RE` + 表格行判定**四件与解析器共用（单源）。② 新增 `no_fact_delta_declared`（§2.1.1；不抛契约）。③ `run_closeout_gate`：`closure_check` 之后加零期望面判定；`delta_parse_failed` 分支在期望面为空时追加零域写法指针；`all_applied` 去 `bool(domain_results)`；索引刷新条件改 `(any_applied or status_advanced) and not dry_report`；回传 `no_fact_delta`。④ `_advance_status_line` 行基 + 跳过围栏 + `[^\S\n]*`（§2.5；r2 补口）。⑤ 新增 `closed_changes_merge_status` / `apply_closed_changes_merge`（§2.6）。⑥（r2 复核补口）`DELTA_HEADING_RE` 分隔符 `[ \t]+` + 级数按行首 `#`（A-m1）；`no_fact_delta_declared` 全文须恰一节（A-N1）；表格行判定提 `_is_delta_table_row` 共用（B-m3） |
| `_support/workflow_verify.py` | `requirement_root_findings` 假收口判定：补已声明豁免与未声明指引文案；调用 `no_fact_delta_declared`（沿用既有延迟导入，不新增异常出口） |
| `scripts/atlas_workflow.py` | `cmd_finish` 文本面：`status_advanced ∧ no_fact_delta` 时打印「★ 无产品事实 delta（delta 节已显式声明「无」）：…落点状态行已推进为「已收口」」（替换「全部域应用成功」那句）；回写提醒对零域落点改述（不再说「按域沉淀」）。新增 `sync-changes` 子命令（§2.6）：argparse 接线 + `dispatch_map` + `cmd_sync_changes` + mutating 判定对 `sync-changes` 取 `apply ∧ ¬dry-run`（持 `WriteLock`，锁冲突 exit 2） |
| `rings/facts/reference.md` | §12.6：delta 节零受影响事实面的写法（逐字：整行 `无` / `不适用`，可带括号理由；自由句不算；节内不得留表含围栏内示例；`**fact_snapshot**：无`）。§12.8 第 2 条：零事实面已声明 = 全部事实面已应用。§12.8 第 4 条机器面末句：verify 假收口 WARN 的已声明豁免。§12.10 第 4 条：收口条件的零域口径 |
| `shared/gates.md` | `:64` 收口写回门行：判据列补零事实面分支与声明文法 + M396–M400；**「不查什么」列同步改述**（「人工回写路径的状态推进（无机器见证 ⇒ verify 假收口 WARN，不硬拦）」→ 注明零事实面已显式声明者除外）；`:63` verify 行：豁免 + M397；`:91`：触发面补零域变更 + `sync-changes`；用例数锚随实测改。**只行内改，保持 215 行**（否则同步 `docs/map/gates.md`） |
| `DESIGN.md` | §12 追加 D236 决策行（按 D231 / D235 先例；被否列 = 方案 A 原形 / 方案 B / attempt 行承载豁免 / 独立 CLI 并入本批） |
| `shared/single-source.md` | `:59` 的 `_support/fact_writeback.py:657` 行号锚校正为 `:1156`（既有漂移，B-Minor-5） |
| `skills/atlas-change/SKILL.md` | 两句：零产品事实 delta 的变更怎么写（逐字）、怎么收口；存量补并入口 `atlas workflow sync-changes --requirement <base>`（默认预览，`--apply` 才写） |
| `docs/map/cli.md` | `:19` 的 `scripts/atlas_workflow.py` 行数锚按实测改，子命令描述行补 `sync-changes`；同行如触其他符号锚按 `tests/test_map_anchors.py` 实测点名改 |
| `docs/map/atlas-map.html` | `:568` 的 `_support/workflow_verify.py` 行数锚（「verify 504 行」）按实测改；`:531` 的符号锚（`:5` / `:115`）不受 376 行之后的改动影响（实测确认） |
| `tests/test_fact_writeback.py` | §4.1 新增用例 1–13 + M396–M400 钉（r2 补口：用例 12 多节拒认 / 用例 13 写锁 `main()` 级；用例 4/8 各补边界断） |
| `tests/platform_skips.json`、`tests/fixtures/platform_collected/{macos,ubuntu-posix,windows-git-bash,windows-native}.json` | 三层联动：两文件已在 `product_path_modules`（分区不动）；四轨 `nodes` 按实时 collected 整体重录（r4 复核后 3210）；`baselines.collected` 同步 |
| `CHANGELOG.md` | `[Unreleased]` 两行（主行 + r2 复核补口行） |
| `duty-review/QUEUE.md` | 已拍待落刀区：维护者原话（已记 `RFC-20261224-01｜已拍 …｜待落`；落刀批收口时追加核销行）；观察室：漏域观察行（§2.8） |

**不触**：`validators/`、`templates/`、`patches/`、`install.py`、`_support/workflow_plan.py`、`_support/workflow_finish.py`、`scripts/atlas_continue.py`（只透传门的 `status` / `written_files`；已声明路径下 = `applied` / base 两文件，均在 `fact_writeback_allowed_files` 内）；`docs/map/e2egen.md`、`docs/map/index.md`（本批不触其载体，实测若无锚漂移则不改）；`tests/test_atlas_workflow.py`（新用例全部落 `tests/test_fact_writeback.py`，用例数锚 214 不动）。

---

## 4. 验收与变异证明

### 4.1 回归断言（新增用例；红必须是断言失败）

全部落 `tests/test_fact_writeback.py`（夹具复用 `_prepare_gate_fixture` + 已收口 base 下的变更节点）：

1. `test_zero_fact_delta_change_attested_closes_and_merges`（**M396**、**M400**）：已声明零域变更 ⇒ `status == applied`、`status_advanced is True`、`no_fact_delta is True`、`domains == {}`；节点状态 = 已收口；base 含 `## 变更 <CHG>` 与 marker，条目并入；`product/facts/demo-facts.md` 逐字节未变；attempt 行 `domains == {}` 且带 `merged_files`；**`requirements/_index.md` 含该节点行且状态列 = 已收口**；重跑 ⇒ `already_closed` 且 base 两文件逐字节不变。
2. `test_zero_fact_delta_without_explicit_declaration_is_skipped`（**M398**）：参数化 delta 节体 = 空 / `无产品事实 delta` / `这次不涉及产品事实` ⇒ `skipped_reason == change_package_incomplete`、finding 含写法指引、`status_advanced is False`、节点状态仍已拆、base 无变更节、不落 attempt 行（零写入）。
3. `test_zero_fact_delta_residual_delta_or_domain_section_not_attested`（**M399**），参数化四形态：
   - 3a 声明行 + 无域小节的裸表（表头 + 数据行）⇒ 解析器不可见 ⇒ 声明判定接住 ⇒ `change_package_incomplete` + 写法 finding；
   - 3b 声明行 + 仅表头的 `### 域：demo` 小节（零数据行）⇒ parse 不报、`deltas` 不含该键 ⇒ 声明判定接住 ⇒ `change_package_incomplete` + 写法 finding；
   - 3c 声明行 + `### 域：demo` 带数据行 ⇒ parse 红（「∉ affected_domains」）⇒ `delta_parse_failed` + 既有 finding + 零域写法指针；
   - 3d 声明行 + 裸围栏示例表（``` 包裹的表）⇒ raw 基面判残留 ⇒ `change_package_incomplete` + 写法 finding。
   四形态共同断言：`status_advanced is False`、节点仍已拆、base 无变更节。
4. `test_no_fact_delta_declared_grammar`：纯函数正反例 + 不抛契约。真：`无` / `无（本次变更不改产品事实）` / `不适用（理由：纯文档）` / `- 无` / `无。` / 半角括号、嵌套括号；标题带尾文（`## 按域变更 delta（本次为空）`）仍成立；CRLF 文本成立；**缺 delta 节 ⇒ False 不抛**。假：`无法确定` / `无误` / `无需写回` / `无产品事实 delta` / `1. 无` / `**无**` / `无（理由）如下` / 围栏内的 `无` 样例行 / 有域 / `affects_global_fact=是`；r2 复核补断：跨行假标题不成立、TAB 分隔标题按真实级数、多节文本 ⇒ False。
5. `test_zero_fact_delta_initial_requirement_closes`：初始需求零域已声明 ⇒ `status_advanced is True`、节点已收口、无并入动作、attempt 行 `domains == {}`。
6. `test_fake_closeout_warn_exempts_declared_zero_fact_delta`（**M397**）：人工置已收口 + 已声明 ⇒ `requirement_root_findings` 无「疑似人工假收口」；同夹具删声明行 ⇒ 有，且文案含写法指引。M275（有域人工收口仍报）不动。
7. `test_zero_fact_delta_change_merge_failure_keeps_split`：monkeypatch `merge_change_into_base` 抛 `RuntimeError` ⇒ `status == conflict`、`status_advanced is False`、finding 含「变更并入 base 失败」、节点仍已拆、base 与域文件逐字节不变。
8. `test_advance_status_line_tolerates_space_after_colon`：`**状态**： 已拆` / `**状态**:\t已确认` ⇒ 推进为规范形 `**状态**：已收口`；门级：`**状态**： 已拆` 的夹具 ⇒ `status_advanced is True`、节点已收口；r2 补断：行尾全角空格 / 冒号后全角空格 / 围栏内示例行不被改写、改写围栏外首个匹配行。
9. `test_finish_text_reports_zero_fact_delta_closeout`：文本模式 `cmd_finish`（照已有 `test_finish_json_runs_writeback_gate` 的 monkeypatch 驱动）输出含「无产品事实 delta」收口行；JSON 的 `writeback_gate.no_fact_delta is True`。
10. `test_closed_changes_merge_status_three_states`（§2.6 预览只读）：base 下三形态节点（已收口未并 / 已收口已并带 marker / 在途）⇒ `closed_changes_merge_status` 分别回 `pending` / `merged` / `open`；调用前后 base 两文件逐字节不变。
11. `test_sync_changes_apply_merges_records_and_is_idempotent`（§2.6）：`apply_closed_changes_merge` ⇒ `merged == [CHG]`、`files` 含 base 两文件、base 两文件含变更节与条目、base 的 `apply-attempts.jsonl` 新增一行含 `merged_files`、`errors == []`；重跑幂等（`merged == []`、`files == []`）；CLI 层（`workflow.cmd_sync_changes`）：预览 rc 0 且输出含「待并入 1」；`--apply` 后 base 含变更节；归档 base ⇒ rc 非 0 且消息含「归档」。
12. `test_zero_fact_delta_multiple_delta_sections_not_attested`（**A-N1**）：声明行 + 第二个 `## 按域变更 delta（实现补充）` 节含 `### 域：demo` 真表 ⇒ `skipped_reason == change_package_incomplete`、不推进、base 无变更节（防多节真表被静默丢）。
13. `test_sync_changes_apply_holds_write_lock`（**A-m2 / B-M-j2**）：`WriteLock` 占位下 `--apply` ⇒ exit 2 且 stderr 含「写链互斥锁冲突」；`--apply --dry-run` ⇒ rc 0 预览（「待并入 1」）且 base 逐字节不变；释锁后 `--apply` ⇒ 并入。

### 4.2 变异证明（四段协议：基线 GREEN → 注入 RED → 逐字节还原 → GREEN；一钉一注入）

| 钉 | 注入 | 必红用例 |
|---|---|---|
| **M396** | `all_applied` 恢复 `bool(domain_results) and …`（零域已声明也不推进） | 用例 1 |
| **M397** | 摘除 verify 的已声明豁免 | 用例 6 |
| **M398** | `no_fact_delta_declared` 对空期望面恒真（跳过声明行判定） | 用例 2 |
| **M399** | 摘除残留判定（表格行 / 域小节 / 围栏表） | 用例 3（3a/3b/3d） |
| **M400** | 索引刷新条件退回 `any_applied` | 用例 1（`_index.md` 行缺失/陈旧） |

### 4.3 留出验证定档

- 触发 (a)：否——单案（issue #120 一报），无 ≥3 条独立审查重复 finding。
- 触发 (b)：命中（改门判据）。落刀时附 `git diff --name-only` 与 `python3 scripts/closeout_derive.py --diff-base <ref>` 原始输出，对照 `bugs.md` 同根归纳段的路径族。预判（r1 双评核对通过）：`duty-review/bugs.md` 现有六段（structure / E2E / 执行层回收 / 安装与装配 / 图谱通道 / 自感知上报）不含需求变更包收口门的路径族 ⇒ 不命中。
- 三态结论：**单案修复（无留出集）**，待独立评审确认（r1 A/B 已确认预判成立）；观察行与残留风险见 §2.8 / §5。

### 4.4 回归命令

```bash
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest \
  tests/test_fact_writeback.py tests/test_platform_skips.py \
  tests/test_map_anchors.py tests/test_canonical_consistency.py -q
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
python3 scripts/atlas_check.py --fast
python3 tests/test_install_selfcheck.py
```

---

## 5. 风险与兼容

- **存量零域节点（停在已确认 / 已拆）**：升级后在 delta 节补一行 `无`，重跑 `finish` ⇒ 机器收口并入 base。不补 ⇒ 得到一条写明怎么改的 finding（此前是无原因的 `conflict`）。
- **存量人工置已收口的零域节点**：verify 是否免报取决于文档有没有显式声明；并入 base 由收口门既有的两处 `sync_closed_changes_into_base` 覆盖（§2.6 的 `atlas workflow sync-changes --apply` 亦可直接补并）。
- **非零域节点**：表达式等价，行为不变；既有钉 M271–M275、M395 全部保留并应保持绿。
- **新增必填前置的旧资产兼容**（`RFC-20261204-02` §6，T3）：本改动不在 `validators/` 或 `atlas_check._gate_preconditions` 新增必填；零域机器收口是新增能力，上一发布版对该形态本就不可机器收口 ⇒ 无回归面。
- **状态行空白形（§2.5）**：本批顺带修掉由「冒号后空白」造成的半收口；已是规范形的节点不受影响。
- **耗时**：判定是对单个文档一节的线性扫描，零外部进程；`sync-changes` 预览纯读、`--apply` 走既有 sync（逐子隔离）。
- **并发（§2.6 CLI）**：`sync-changes --apply` 持 `WriteLock`（`apply ∧ ¬dry-run` 才取 mutating）；默认只读预览零写盘；归档 base 拒绝；记账落 base 台账（与门内 `already_closed` 记账在被重跑节点的台账不同，有意，A-m6）。
- **残留风险**：① 已声明零域但实际漏域（§2.8 证伪条件，观察室跟踪）；② 文档级见证的蓄意伪造面（§2.3，接受，git 可追溯）。

---

## 6. 评审记录

### r1 → r2 处置（2026-12-24）

| 来源 | 编号 | 级别 | 处置 |
|---|---|---|---|
| A | A-M1 | Major | **采纳（r3 维护者拍板并入本批后落地）**：`sync-changes` 进 mutating 判定（`apply ∧ ¬dry-run`）持 `WriteLock`、锁冲突 exit 2——已实现，r4 补 `main()` 级用例 13 |
| A | A-M2 | Major | **采纳**：§2.1.1 / §3① 取解析器内联正则语义提成模块常量、删除零引用死常量 `DOMAIN_HEADING_RE`；用例 4 补「标题带尾文仍成立」 |
| A | A-M3 | Major | **采纳**：§2.1.1 判据 3 定死 raw 基面、围栏盲（与解析器同观）；用例 3d 固化「裸围栏示例表」 |
| A | A-m1 | Minor | **采纳**：§2.1.2 改述「常规路径不再触发；merge 失败 / 状态行异常两路残余且带 finding」；求值路径 ② 由 §2.5 连带修正收掉；用例 7 钉 merge 失败 |
| A | A-m2 | Minor | **采纳**：§2.1.1 判据 2 写明 splitlines 逐行基面（CRLF 安全） |
| A | A-m3 | Minor | **采纳**：用例 3 拆 3a–3d 四形态，3c 断言 `delta_parse_failed` + 指针 |
| A | A-m4 | Minor | **接受为残留风险**（§2.3 / §5）；不做可选低危提示（§2.7） |
| A | A-m5 | Minor | **采纳**：§2.1.1 异常契约 + 用例 4「缺节 ⇒ False 不抛」 |
| A | A-m6 | Minor | **采纳（r3 并入本批后落地）**：`apply_closed_changes_merge` 记账落 base 的 `apply-attempts.jsonl`（docstring 明写台账地址 = base，有意选择） |
| A | A-m7 | Minor | **采纳**：§2.8 取证命令取小写 `grep -l`，并首选函数级判据 |
| B | B-M1 | Major | **采纳（r2 处置）→ r3 维护者拍板改判**：r2 曾按双评建议把 CLI 移出本批；2026-12-24 维护者「并入本批一起做」⇒ 照此并入（§2.6 已回改，A-M1 / A-m6 接线为必备） |
| B | B-M2 | Major | **采纳**：新增 M398（声明行判定）/ M399（残留判定）两钉 |
| B | B-M3 | Major | **采纳**：用例 1 追加 `_index.md` 状态断言；并列 M400 钉索引刷新条件 |
| B | B-M4 | Major | **采纳**：同 A-m1 改述 + 用例 7 |
| B | B-M5 | Major | **采纳**：§3 `:64` 行含「不查什么」列同步改述 |
| B | B-m1 | Minor | **采纳（解法取「文档面逐字收紧」）**：§2.2 / §12.6 / SKILL 写明整行文法、自由句不算；文法不放宽 |
| B | B-m2 | Minor | **采纳**：§2.8 / §2.6 观察行补齐 owner、补验期限、升室/出室判据、车道 |
| B | B-m3 | Minor | **采纳**：§2.1.1 / §3① 列全共用四件（标题正则 + 节跨度 + `DOMAIN_SUB_RE` + 表格行判定）；表格行判定 r4 提为 `_is_delta_table_row` 公用件 |
| B | B-m4 | Minor | **采纳**：`delta_parse_failed` 分支为零期望面追加零域写法指针（§2.1.2 表第 3 行；用例 3c） |
| B | B-m5 | Minor | **采纳**：按 D231 / D235 先例在 §12 补 D236；§3 列明 |
| B | B-m6 | Minor | **采纳**：§3 docs/map 行精确化（`cli.md:19`、`atlas-map.html:568` 实测改；`e2egen.md`/`index.md` 不触；`shared/gates.md` 保持 215 行）；`_support/` 两文件无独立地图锚（实测） |

### r2 → r3（维护者拍板 2026-12-24）

- 维护者原话（已经 `atlas_ledger.py append` 入 `duty-review/QUEUE.md` 已拍待落刀区）：形态「A′：显式声明 + 机器收口」；范围「并入本批一起做」（覆盖 r1 双评 B-M1 / A-M1 的拆分建议，并以 A-M1 / A-m6 的接线为必备）；时机「现在落刀，r2 复核稍后补」。
- 据此：§2.6 改为**并入本批**（含写锁接线 + base 台账记账两条硬接线）；§2.7 增「不重构 `already_closed` 分支」；§3 增 CLI 改动面；§4.1 增用例 10–11；§5 增并发风险条。

### r2 复核（2026-12-24；fresh 评审人，A/B 均「修后通过」）→ r4 补口

- 留痕：A `proposals/REVIEW-20261224-01-a-r2-zero-fact-delta-closeout.md`（0C+1M+4m）／B `proposals/REVIEW-20261224-01-b-r2-zero-fact-delta-closeout.md`（0C+2M+6m）。r1 处置核对：A 路 10 条全部确认；B 路 11 条中 9 条确认、B-M1 / B-m3 为「部分处置（残留文本 / 表格行未提公用件）」。
- 处置（r4 补口提交 `9cb01bb`）：
  - **A-N1（Major）**：多「按域变更 delta」节（后节含真表）被静默忽略后 vacuous 收口 ⇒ `no_fact_delta_declared` 要求全文恰一节；用例 12 + 文法用例补「多节 ⇒ False」。
  - **A-m1**：`DELTA_HEADING_RE` `\s+` → `[ \t]+`、级数按行首 `#` 计数；文法用例补跨行假标题 / TAB 级数两断。
  - **A-m2 / B-M-j2（Major）**：写锁接线补 `main()` 级用例 13（持锁 `--apply` exit 2 / `--apply --dry-run` 预览零写盘 / 释锁后并入）。
  - **B-M-j1（Major）**：`_advance_status_line` `[ \t]*` → `[^\S\n]*`（行尾 / 冒号后全角空格；旧版比基线窄属回归）；用例 8 补三断。
  - **A-m3**：状态行扫描改行基并跳过围栏内示例行；用例 8 补围栏断。
  - **B-Minor-1**：`shared/gates.md:63` 登记 M397（verify 行）；`:64` 补节数与标题分隔符。
  - **B-Minor-2 / B-m3 收尾**：表格行判定提 `_is_delta_table_row` 共用件。
  - **B-Minor-3**：§5 / §6 A-m6 的旧口径残留清理；§2.7 去重。
  - **B-Minor-4**：本节落刀记录补注入 diff / sha256 / 命令原样输出（见下）。
  - **B-Minor-5**：`shared/single-source.md:59` 行号锚 657→1156（本批前已漂）。
  - **B-Minor-6**：契约 §12.6 补「全文只保留一个本节点 + 域小节须为 delta 节的下级标题；全文多节视为声明不成立」。
  - **A-m4（残留）**：文档级见证伪造面（§2.3 / §5），接受。

### 落刀记录（2026-12-24）

- 提交 `607a439`（主落刀，21 文件：代码 / 测试 / 契约 / 门册 / 地图 / D236 / CHANGELOG / 四轨夹具 / 提案与 r1 评审）；`be38b86`（RFC 回填 + QUEUE 核销 / 观察行）；`9cb01bb`（r2 复核补口，11 文件）。
- 验证（`607a439` 上实测）：全量 3198 passed / 10 skipped / 14 subtests；`atlas_check --fast` OK；`test_install_selfcheck.py` PASS；空目录探针 rc=0；`atlas_defer.py report` open 10 / 到期 0 / 临期 0。`9cb01bb` 上：目标子集 106 passed；全量 **3200 passed / 10 skipped**；`atlas_check --fast` OK；`test_fact_writeback.py` 59 `def test_`；四轨夹具 3210 节点 + `baselines.collected` 同步。
- **变异证明 M396–M400（四段协议；`9cb01bb` 上重跑通过：基线 GREEN → 注入 RED（断言失败）→ 逐字节还原 → GREEN）**：

| 钉 | 文件 | 注入（原 → 注入） | sha256[:16]（前 → 注入后） | 必红用例 |
|---|---|---|---|---|
| M396 | `_support/fact_writeback.py` | `all_applied = ((no_fact_delta or bool(domain_results))` → `((bool(domain_results))` | `91ca1de365d25596` → `3c5595e7a9c1c40a` | `test_zero_fact_delta_change_attested_closes_and_merges` |
| M397 | `_support/workflow_verify.py` | `if not no_fact_delta_declared(_doc_text, _affected, _global):` → `if not False:  # M397` | `bb190f479c23abe9` → `6d075edf9adb9f10` | `test_fake_closeout_warn_exempts_declared_zero_fact_delta` |
| M398 | `_support/fact_writeback.py` | `no_fact_delta_declared` 内 `if span is None: return False` 后追加 `return True  # M398` | `91ca1de365d25596` → `eb81394af24e9dbf` | `test_zero_fact_delta_without_explicit_declaration_is_skipped` |
| M399 | `_support/fact_writeback.py` | `if _is_delta_table_row(line) or DOMAIN_SUB_RE.match(line):` → `if False:  # M399` | `91ca1de365d25596` → `6d3503890473df1f` | `test_zero_fact_delta_residual_delta_or_domain_section_not_attested` |
| M400 | `_support/fact_writeback.py` | `if (any_applied or status_advanced) and not dry_report:` → `if any_applied and not dry_report:` | `91ca1de365d25596` → `6254d6a5c5879fff` | `test_zero_fact_delta_change_attested_closes_and_merges` |

- **留出验证定档（§4.3 触发 (b) 取证）**：`git diff --name-only 3531889..607a439` = 21 文件（`CHANGELOG.md`、`DESIGN.md`、`_support/fact_writeback.py`、`_support/workflow_verify.py`、`docs/map/atlas-map.html`、`docs/map/cli.md`、`docs/map/gates.md`、`duty-review/QUEUE.md`、`rings/facts/reference.md`、`scripts/atlas_workflow.py`、`shared/gates.md`、`skills/atlas-change/SKILL.md`、4 轨平台夹具、`tests/platform_skips.json`、`tests/test_fact_writeback.py` + 3 个 `proposals/` 文件）；`python3 scripts/closeout_derive.py --diff-base 3531889` 原样输出："本清单不含语义触发行，正文自查" / "本轮改动 21 个文件（atlas 自有对账面 13 个；业务面 8 个，只计条数）" / `[自动]` 步骤 1、2 / `[人工]` 步骤 3、5、7、13；`duty-review/bugs.md` 六段标题（structure / E2E / 执行层回收 / 安装与装配 / 图谱通道 / 自感知上报）不含收口门路径族 ⇒ 三态 = **单案修复（无留出集）**，待评审确认（r2 两路独立复算一致）。
- QUEUE：`RFC-20261224-01｜已拍 …｜待落` + 核销行已记（`607a439`）；观察室「漏域信号」观察行已登记；漏域证伪条件、owner、期限、升室/出室判据、车道齐全。
- issue #120：已评论修复说明 + 关闭。
