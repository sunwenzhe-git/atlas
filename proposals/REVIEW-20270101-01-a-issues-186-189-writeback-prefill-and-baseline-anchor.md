# RFC-20270101-01 · A 路独立评审：正确性、边界与安全

2027-01-01｜对象：[写回门前移、确认稿骨架、结构基线锚与单卡领取预填](RFC-20270101-01-issues-186-189-writeback-prefill-and-baseline-anchor.md)（r3）｜基线 `4403de6c`｜仓 `sunwenzhe-git/atlas`｜角色：独立技术方案评审 A，只读。范围为设计，不是实现验收或维护者授权。

## r1：修后通过

四案的判据错位诊断与取证均与源码相符，A/C 主体与 D 的三场景推演成立；但 B2 的「完整只读预演」前提被源码证伪——`_run_closeout_gate_locked` 存在第五个未被 `dry_report` 守住的写盘点，照 RFC 原样落地会在 plan 时点改写 `requirement.md`。另有锁重入、C1 判定集、D1 摘要豁免面等 P1 需在拍板前钉死。r3 已修入的 D1 早退条件（`refresh_structure.py:982-984` 早退确在写 `:992` 之前）经核为真实且必要。

## 定向问题回答（要点）

- **A**：①成员仓**可**解析但 RFC 未给解析基：`_support/solution_task.py:65-75` 的 `_write_task_card` 不持有 member/root，`:860` 传入的是成员仓相对 `member_root_rel`；照抄「同法 `root / req_rel`」会解析错根，`strict=False` ⇒ 静默回退空骨架，成员仓预填无声失效（正解 = `resolve_requirement_root(member, rel)`，`:494-498` 既有先例）；cmd_plan 侧应复用已解析的 `req_root`（`scripts/atlas_workflow.py:407`）而非重组路径（D211 逻辑引用脆弱）。②矩阵四格全 `UNRESOLVED` ⇒ `matrix_row_findings` 恰**一条**汇总 finding（`_support/workflow_verify.py:540-548`，UNRESOLVED 判定先于值校验，无留空/非法/幽灵项）——RFC 输出形态判断准确。③marker 行本身不被改写（`_support/workflow_plan.py:2640` 只豁免该行），但合并分支随后在 `:2646-2650` 无条件插入第二条 `领取条目数：N` 并回填机器行 ⇒ 「0（不承接）」与「N」并存，自相矛盾；单卡此前从不进合并分支（`:2541-2543`），系本设计首次引入该路径，RFC §3 测试钉「marker 行不被改写」恰好看不出。
- **B**：①`**fact_snapshot**：无` 相容：`_snapshot_span` 只认键行不要求特定值（`_support/fact_writeback.py:537-557`），`refresh_snapshot_block:595-614` 整段替换，登记后首行被替换为「如下」。②HTML 注释是**活注入面**：delta 解析基面为 raw 全文（`fact_writeback.py:2185-2186` 直读，不 `strip_fences`、更不剥注释——`strip_fences` 仅 `card=True` 剥注释，`_support/workflow_plan.py:946`）；多行注释内行首出现 `## 按域变更 delta`（`DELTA_HEADING_RE:37`）即触发 `no_fact_delta_declared` 的「全文须恰一节」拒认，`### 域：slug`（`DOMAIN_SUB_RE:38`）即被当真域小节 ⇒ DeltaParseError ⇒ plan exit 2 拦截合法确认稿。③`**affected_domains**：` 空值被读作「已声明空」而非缺键：`workflow_plan.py:1183-1186` 空值行入 dict，`fact_writeback.py:2180` 按键存在性判——RFC 判断成立。④plan 全程持 `WriteLock(root, holder="workflow-plan")`（`atlas_workflow.py:2836`），`run_closeout_gate` 自取另一把同根锁且不可重入（`fact_writeback.py:2085,2091-2092`）——RFC 未写 `_lock_held=True`，原样落地每次预检必返回锁冲突 error。
- **C**：①只读段输入（fields / `requirement_lineage_base` / `lineage_status`，`fact_writeback.py:2164-2167`）全部读需求落点与谱系目录，不读 task.json；requirement.md 状态行由门自身写盘推进（`:2452+`），归档前后两时点输入一致，前移语义成立。②round≥2 继承只吞「内容未变且已暂存」面（`scripts/atlas_review.py:1106-1122`），确认稿已变 ⇒ 内容锚不等 ⇒ 不继承 ⇒ 落入新实审集，机制成立；旧版报告缺文件模式锚 ⇒ 全量新审（正确但更贵）。③`--staged` 对归档卡可达（`atlas_review.py:1280-1291` 跳锁竞态块、`:1306-1319` active_task=None 跳 requirement_card_gate），但 RFC 未追 active_task=None 时派工面 required_files/AC 的来源。④round 取自 review.json，缺失/损坏/无 round 字段时 N+1 文案行为未定义（注入面小——字段为数字，但未钉兜底）。
- **D**：①HEAD 不动+暂存面变+存量 meta 有 `index_digest`：D2 滤后 dirty 空，r3 修后的早退（commit∧摘要都对齐才退）不吞 ⇒ `:992` 重写摘要，输出 = 仅刷新 `index_digest`，正确。②override+工作树分叉：loud log 后推进，摘要=index 态、事实表=工作树态（RFC 已声明「多一次刷新」）；残余组合 = 分叉文件事后申报 `local_dirty_paths` ⇒ 不算脏也不动摘要，事实表描述的申报本地面不被锚见证，RFC 未点名。③纯暂存+零漂移：`Y==' '` 全滤 ⇒ 推进 ⇒ commit 不改 index 内容 ⇒ 摘要不变 ⇒ finish PASS，R3/R7 解除。④`status_entries(root, strict=True)`（`scripts/refresh_structure.py:949`）加 `--no-renames` ⇒ R/C 双记录分支（`_support/change_set.py:153-154`）永不触发；非严格路径下 from 路径并入单条记录，`Y != ' '` 判据不丢工作树分叉信息，且与 `unstaged_content_paths`（`change_set.py:178-199`）同口径——相容。⑤`.atlas/` 豁免：现状只豁「脏面」，提交 `.atlas/` 文件仍会移动 HEAD 触发重刷；D1 让摘要也不含它 ⇒ 「仅提交 `.atlas/` 内文件」后摘要相等而事实表可能过期——正是 RFC 自列的 D1 证伪输入。

## 缺陷与风险清单

| 编号 | 分级 | 观察与证据（file:line） | 建议 |
|---|---|---|---|
| B-1 | P0 | B2「完整只读预演」不成立：第五写盘点 `if req_text_current is not None: writeback.write(doc, …)`（`_support/fact_writeback.py:2414-2417`）在 `not dry_report` 块（`:2395`）之外；`req_text_current` 由 rebase 路径置值（`:2329-2331`），触发条件 = 快照行存在且与域事实文件 sha 不符（`:2313`）——恰是 plan 预检最常见的漂移输入。照 RFC 落地，plan 会对 stale 快照的确认稿直接改写 requirement.md（未暂存、无 attempt 台账）。 | `:2414` 加 `not dry_report`（或 dry 时跳过 rebase 路径）；B2 测试补「stale 快照 + dry ⇒ requirement.md 逐字节不变」钉。 |
| B-2 | P1 | plan 持锁（`scripts/atlas_workflow.py:2836`）与 `run_closeout_gate` 自取锁（`_support/fact_writeback.py:2091-2092`）不可重入（`:2085` 明示「避免重入自锁死」）；RFC §2.B2 未写 `_lock_held=True` ⇒ 每次预检返回 status=error「收口门写锁冲突」，既非两个拦截码也无 skipped_reason，RFC 未定义该形状 ⇒ B2 按原文不可用。 | B2 写明 `run_closeout_gate(root, req_rel, dry_report=True, _lock_held=True)`，并定义 status=error 的透出行为。 |
| B-3 | P1 | B1 模板 HTML 注释未约束写法，而 delta 解析/零域声明基面为 raw 全文（`fact_writeback.py:2185-2186`；`no_fact_delta_declared` 要求全文恰一个 delta 节）：多行注释内行首的 `## 按域变更 delta` / `### 域：slug` 示例被当真，合法确认稿被 plan exit 2 拦。 | RFC 钉死注释规约：单行内联、行首禁「`#`+按域变更 delta / 域：」模式；或解析器先剥 HTML 注释（`_delta_section_span` 与解析器两处同批）。 |
| A-1 | P1 | 预填默认开启后，RFC 宣称的收窄出口 `领取条目数：0（本卡不承接需求条目）` 在 plan 重跑时被合并分支插入第二条 `领取条目数：N`（`_support/workflow_plan.py:2646-2650`）并回填机器行，0/N 并存语义自毁；单卡此前从不进合并分支（`:2541-2543`）。§3 测试钉「marker 行不被改写」检不出。 | suffix 已含 CLAIM_NONE_MARKER 时跳过计数行插入与机器行回填；测试改断言「全文恰一条计数行且与机器行数一致」。 |
| A-3 | P1 | 回退边界漏了「存量卡有 split 归属、本轮无 split.md」：`workflow_plan.py:2805-2811` 保留 prev `split_entries` 仅入 meta，而 `:2859` 的 `entries` 仍按 `task.get("split_entries")`=None 回退到全节点 `requirement_item_ids` ⇒ 合并分支把窄拆分领取表扩写为全节点集，与 meta 保留的拆分声明矛盾；现行行为是不动领取表。 | 回退条件补「prev 无 split_entries」；或 entries 取保留后的 meta `split_entries`。 |
| C-1 | P1 | C1「承载 `:2157-2208` 只读段」与枚举四项检查不一致：该区间还含状态门（`:2159-2161`）与 `increments_pending`（`:2164-2177`），现行语义为软 skip（增量先收口是合法流）。若照整段实现且「非 None ⇒ FinishError」，合法流被变成 charged 硬失败。 | 钉死 precheck 判定集 = {change_package_incomplete, delta_parse_failed}（可选 facts_layout_conflict），软 skip 原样透传。 |
| C-2 | P1 | C2 只论证了入口三处 skip（`scripts/atlas_review.py:1280-1291`、`:1306-1319`），未追 active_task=None 时 required_files/AC 的来源；若下游取自 task.json，归档卡新轮报告可生成但派工面为空，finish 对账空转。 | RFC 补一条溯源；§3 C2 测试从「finish 取到新报告」加严为「新报告 required_files 非空且覆盖 staged delta」。 |
| D-1 | P1 | D1 摘要沿用 `clean_exempt_prefixes`（`scripts/refresh_structure.py:62-73`）豁免整个 `.atlas/`：「仅提交 `.atlas/` 内文件」后 HEAD 变、摘要不变 ⇒ 新鲜度门 PASS 而事实表对之可能过期——满足 RFC 自列证伪判据「摘要相等而事实表已过期」（适配器读 `.atlas/` 下输入即构造成功）；现状 commit≡HEAD 至少因 HEAD 前移触发重刷，此锚盲区由本设计扩大。 | 摘要豁免收窄到 `.atlas/spec/structure/`（或仅 `_meta.json`，规避摘要自引），或在 RFC 显式声明该盲区与理由。 |
| A-2 | P2 | `_support/solution_task.py:65-75` 无 root 入参、`:860` 为成员仓相对路径；「同法」照抄错根且 strict=False 静默退化；cmd_plan 亦有 D211 逻辑引用风险。 | 成员仓经 `resolve_requirement_root(member, rel)`（`:498` 先例）；cmd_plan 复用 `req_root`（`atlas_workflow.py:407`）。 |
| C-3 | P2 | C2 的 N 取「归档时最新 review.json 的 round」：review.json 缺失/损坏/无 round 字段时 N+1 拼接行为未定义。 | 定义兜底（报告目录序号，或文案退化为不带 round 的人工指引）。 |
| D-2 | P2 | override+工作树分叉+事后申报 local_dirty_paths 组合：申报面不算脏也不进摘要，事实表不被锚见证；RFC「最强反方」未点名该组合。 | `_meta_note` 与 gates.md 改述中声明为有人审豁免（loud log + task.json 留痕）。 |
| D-3 | P2 | `product_index_digest` 须经 `_load_refresh_helpers` 4 元组（`_support/workflow_finish.py:1086-1090`）注入 finish 侧，两处解包须同批改；RFC 改动面清单未列该管道。 | 改动面补 workflow_finish helpers 解包同批更新；另 `:1140` PASS reason「baseline ≡ HEAD」措辞随 D1 同批改。 |

其余定向问题为正面确认（A②、B①③、C①②、D①③④），不另立 finding。

## 处置（r4）

| 编号 | 处置 | 落点 |
|---|---|---|
| B-1 | 采纳 | `fact_writeback.py:2414` 加 `and not dry_report`；B2 钉补「stale 快照 + dry ⇒ `requirement.md` 逐字节不变」 |
| B-2 | 采纳 | B2 透传 `_lock_held`；`status=error` 只 WARN 不拦 |
| B-3 | 采纳（模板侧） | 注释单行内联、不含 `按域变更 delta` / `域：` 行首字面；解析器剥注释不在本批 |
| A-1 | 采纳 | 合并分支遇 `CLAIM_NONE_MARKER` 整文件不动 + WARN；钉改「恰一条计数行」 |
| A-3 | 采纳 | `entries` 取 `task.split_entries` → 保留的 meta `split_entries` → `requirement_item_ids` |
| C-1 | 采纳 | C1 改直调 `run_closeout_gate(dry_report=True, _lock_held=True)`；判定集常量两处共用 |
| C-2 | 采纳（溯源后不成立为阻断） | `--staged` 应审集取暂存面（`atlas_review.py:260`），不依赖 task.json；补钉「required_files 非空且覆盖 staged delta」 |
| D-1 | 采纳（声明） | 保留 `clean_exempt_prefixes`（规避 `_meta.json` 自引、与脏面同口径）；盲区写入 RFC 与 `gates.md:63`「不查什么」 |
| A-2 | 采纳 | 成员仓经 `resolve_requirement_root(member_root, rel)`；包装层拿不到 member root 时留缺省回退并如实声明 |
| C-3 | 采纳 | round 不可读时文案退化为不带具体轮次的指引 |
| D-2 | 采纳 | 声明为人审豁免 |
| D-3 | 采纳 | `_load_refresh_helpers` 扩 5 元组；`:1140` 措辞同批改 |

## r2 增量复核（针对 r4）：修后通过

r1 十二项均已落实且取证成立。但 C1/B2 改为「直调整门 `dry_report=True`」后，「完整只读预演」的前提仍不成立：`_run_closeout_gate_locked` 还有第六个写盘点没被 `dry_report` 守住，后果比 B-1 重——dry 预演往台账写一条假 attempt，随后的真实门沿复用路径跳过写盘却照常推已收口。

| 编号 | 落实情况 | 残留 |
|---|---|---|
| B-1 | 已落实：`:2414` 加 `and not dry_report`，测试钉含 `requirement.md` 与 `git status` 不变 | 同类第六写盘点见 N-1；B-1 钉须加「`apply-attempts.jsonl` 逐字节不变」 |
| B-2 | 已落实：`_lock_held=True` + 持锁测试钉 | 透传规则应写成「除两项拦截码外一律放行」 |
| B-3 | 已落实：单行内联规约 + 正则钉 | 注释位置钉在 delta 节外 |
| A-1 | 已落实：marker ⇒ 整文件不动 + WARN + 逐字节钉 | 守卫同时作用于 split 级；verify 只在零行时认 marker（`_support/workflow_verify.py:458`），零领取出口须写成三步 |
| A-3 | 已落实：三级回退 + 不扩写钉 | 回退链须写死「只认 `is None`」：`[]` 是显式空拆分 |
| C-1 | 已落实：判定集常量 + 软 skip 不拦钉 | 「追加」须嵌套在 `product_fact_writeback=="required"` 分支内（`_support/workflow_finish.py:1770`）；枚举漏 `children_pending`（`:2225`）；dry 预演每域多跑两次校验器（`:1907-1946`） |
| C-2 | 已落实：派工面来源与 `scripts/atlas_review.py:259-268` 口径原文相符 | 无 |
| D-1 | 已落实：盲区进 gates.md「不查什么」 | 接受「声明」：收窄到 `.atlas/spec/structure/` 会把 `.atlas/tasks/`、`product/reviews/` 拉回摘要，R7 换形复发；`product_index_digest(root)` 无 `trees` 参 |
| A-2 | 已落实：cmd_plan 复用 `req_root` | `_support/solution_task.py:860` 调用点持有 `member`，应承诺接线 |
| C-3 | 已落实：兜底文案 + ROUND_CAP + `int` 强转 + 钉 | 无 |
| D-2 | 已落实：如实声明段 | 无 |
| D-3 | 已落实 | `_load_refresh_helpers:1036-1041` 整体 import：混装下 ImportError ⇒ 整门 FAIL；`product_index_digest` 宜单独 try/except |

| 新编号 | 分级 | 观察与证据 | 建议 |
|---|---|---|---|
| N-1 | P0 | `_support/fact_writeback.py:2553-2560` 的 `attempts_append` 不受 `dry_report` 守（`:716-719` 纯追加）。dry 下 `domains_rec` 已是 `applied`，`written_files_sha256` 取自未写盘的原文件（`:2438-2439`）。C1 归档前 dry ⇒ 归档后真实门 `current_attempt`（`:722-725`）取到假 attempt ⇒ `_domain_artifacts_intact`（`:136-152`）原样成立 ⇒ `:2285` 标 `reused`、`:2291` 跳过 ⇒ delta 从未写入域事实，但 `all_applied` 为真、状态行推已收口；`attempt_written_files`（`:769-789`）同时把假 written_files 放进新鲜度门 `allowed_extra`。`:2545-2548` `_stage_with_retry` 同样无守卫 | `:2545-2560` 整段套 `if not dry_report:`；测试钉：dry 前后台账不变，随后真实门无 `reused` 且域事实文件实际被改写 |
| N-2 | P2 | D1 摘要记录 `mode SP oid TAB path` 丢弃 stage 列，未合并索引行为未定义 | 未合并索引直接 FAIL，或记录保留 stage |

### r2 处置（r5）

N-1 采纳并与 B-1 合并为「`dry_report` 封口」（`:2414` + `:2545-2560` 整段）；N-2 采纳（stage 列入摘要，未合并 ⇒ FAIL）。表内残留逐条修入 r5：B-2 改「除两项拦截码外一律放行」；B-3 注释放在 delta 节外；A-1 守卫两分支共用、出口三步；A-3 只认 `is None`；C-1 嵌套 `required` 分支、补 `children_pending`、耗时如实；D-1 `product_index_digest` 带 `trees`；A-2 成员仓承诺接线（包装层加 member root 入参）；D-3 改单独导入回退 commit 判据（不扩 `_load_refresh_helpers` 元组）。

## r3 最终确认（针对 r5）：修后通过

r2 十项残留全部落实，测试钉也对上了。四处新改法里，`dry_report` 封口、D4 双键、B1 缺省行条件没有引入 P0/P1；D1 多树与孤儿骨架判据各留一处 P1。

| 编号 | 分级 | 观察 | r6 处置 |
|---|---|---|---|
| D1-多树 | P1 | 校验侧 `product_index_digest(root, trees)` 聚合、推进侧 `maybe_advance_baseline` 无 `trees` 入参（`:949` root-only）⇒ 多树卡恒不等永久 FAIL | 采纳：两侧都 root-only，与脏面判据排除成员树根同口径，成员仓交 D4；补「多树卡 root-only 推进后 finish PASS」往返钉 |
| 孤儿骨架 | P1 | 新判据只采样数据行，表外人工文本、marker 行、三步出口做到一半的单卡都算纯骨架，`--prune-orphans` 可清掉人工内容 | 采纳：改「整文件等于生成器输出才算骨架」（内存重生成逐字节比对）；补「含 marker 行 / 表外文本仍保护」钉 |
| D1-未合并 | P2 | `product_index_digest` 返回 `None` 时推进侧行为没写，override 后会写 `index_digest: null` | 采纳：摘要为 `None` ⇒ 不推进，与 HEAD 不可得同待遇 |
| D1-盲区 | P2 | 建议加「适配器输入面 ∩ `clean_exempt_prefixes` = ∅」钉 | 不铸钉：适配器输入面由目标项目 `stack-profile.yaml` 决定、机器不可枚举；按 `global-rules.md` §17 登记为纪律面盲区，升格条件 = 首个实例 |
| B1-节检测 | P2 | 「body 已含 delta 节」须用 `DELTA_HEADING_RE` 同一正则，否则松拼写标题漏判 | 采纳：键与节的检测复用同一正则 |


## 提交前独立复验（实现）

基线 `4403de6c`。非作者只读复验：`tests/test_{atlas_workflow,atlas_review,fact_writeback,refresh_facts,atlas_solution}.py` 中本批触发集 18 passed，另在真实临时 Git 仓核对两条链。结论：原触发形态与追加裁决一致，不替代维护者人工审批。

| 案 | 输入与预期 | 实际、边界 |
|---|---|---|
| #186 | 已声明域的坏稿拒绝，旧稿缺域键只提醒；预演不落盘 | 删除 delta 节、域闭包不一致两案均被拦；无新写回台账，确认稿未改。缺域键仍能归档并提示人工回写；未以未跟踪文件隐藏的 git status 证明零写入。 |
| #187 | 末卡坏稿不得归档；历史 blocked 卡复审应包含已修改的确认稿 | 错误返回 `paused/fact_writeback_conflict`，活跃卡状态不变。M477 从提示取出真实参数，进入第二轮派工、转换、封口。没有引入 unarchive 或目录回退。 |
| #188 | 暂存改变需刷新，单纯提交不会破坏摘要 | 暂存后 `structure_baseline_stale`，`--chain` 自进，提交后 PASS，重跑不改 `_meta.json`；工作树再改仍失败。坏摘要或未合并索引不是单纯落后，仍走原失败类。 |
| #189 | 单卡领取与矩阵同序预填，人工标记保留 | 单卡预填、重跑保护与孤儿清理的定向测试通过。既有证据矩阵不重写。 |

环境边界：非 Git 判断按项目根 `.git` 文件或目录；不支持仅由外部 `GIT_DIR` 指定仓库的写回。混装缺摘要函数时有 WARN 且按旧提交号判。显式背书时暂存与盘面分叉仍由脏面门和人工核对共同约束。
